# Tránh thử lại hàng loạt làm khuếch đại tắc nghẽn

> **Chương:** Điều tiết tải  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Nhận diện retry storm và vòng phản hồi gây quá tải, phân biệt lỗi có thể thử lại với lỗi dữ liệu, thiết kế exponential backoff có jitter, retry budget, timeout/deadline, giới hạn đồng thời, backpressure và circuit breaker; bảo toàn tính đúng của pipeline batch, streaming và phân tán khi công việc bị retry hoặc khôi phục.

Một pipeline thanh toán nhận các sự kiện từ broker, chuẩn hóa dữ liệu rồi ghi xuống database. Database đột nhiên chậm. Mỗi worker nhận timeout và **thử lại ngay lập tức**, trong khi những worker khác vẫn tiếp tục đọc sự kiện mới. Database vốn đang nghẽn lại phải tiếp nhận nhiều truy vấn hơn. Thời gian phản hồi tăng, thêm request bị timeout, rồi lại sinh thêm retry.

Đây là **retry storm**: việc cố gắng khôi phục lỗi tạm thời vô tình tạo thêm tải, kéo dài lỗi và có thể làm hệ thống không phục hồi được dù sự cố gốc đã giảm bớt.

Không phải bỏ hết retry là giải pháp. Retry cần thiết khi nguồn/sink gặp lỗi mạng ngắn hạn, leader chuyển đổi hoặc request bị giới hạn tốc độ. Vấn đề là **điều phối số lần thử, thời điểm thử và ranh giới tác động** theo khả năng phục hồi thật của hệ thống.

## 1. Retry storm hình thành như thế nào?

~~~mermaid
flowchart TD
    A["Nguồn tiếp tục tạo dữ liệu"] --> B["Workers gửi yêu cầu xuống sink"]
    B --> C["Sink vượt năng lực xử lý"]
    C --> D["Latency tăng; 429/503/timeout"]
    D --> E["Workers retry ngay hoặc cùng lúc"]
    E --> F["Số request đến sink tiếp tục tăng"]
    F --> C
    C --> G["Queue và tài nguyên cạn dần"]
    G --> H["Thêm timeout, checkpoint chậm, lag tăng"]
    H --> E
~~~

Vòng khuếch đại có ba nguồn tải:

1. **Tải chính:** Event mới do producer gửi tới.
2. **Tải do thử lại:** Event/tác vụ cũ thất bại và được gửi lần nữa.
3. **Tải gián tiếp:** Kết nối bị giữ lâu hơn, transaction rollback, replication chậm, checkpoint lớn hơn, CPU cho serialization/logging và retry timer.

Nếu retry theo một lịch cố định, nhiều client phát sinh lỗi cùng lúc sẽ **đồng bộ pha**: cùng đợi 1 giây rồi đồng loạt gửi đợt mới. Đây là *thundering herd*. Tăng backoff nhưng không thêm jitter có thể chỉ làm các đợt tấn công sink giãn cách hơn, chứ không phá được sự đồng bộ.

### Retry không làm năng lực sink tăng

Khi sink chỉ xử lý được 800 thao tác/giây, thêm 200 lần thử lại/giây không giúp nó hoàn thành 1.000 thao tác/giây. Tải càng cao thường kéo theo tail latency, timeout và mất khả năng tự hồi phục.

**Nguyên tắc:** Khi thấy lỗi do quá tải, phải làm **ít việc mới hơn trong một khoảng thời gian**, không chỉ làm lại cùng việc nhanh hơn.

## 2. Phân biệt traffic logic, attempts và tác động thành công

Một *logical operation* là một thay đổi cần xảy ra đúng một lần về ngữ nghĩa, ví dụ ghi một thanh toán có eventId E01. Nó có thể được gửi tới sink qua nhiều **attempts**.

| Khái niệm | Ví dụ | Chỉ số cần ghi |
| --- | --- | --- |
| Logical event | Thanh toán E01 | Một identity bền vững |
| Primary attempt | Gửi E01 lần thứ nhất | Một lời gọi sink |
| Retry attempt | Gửi lại E01 sau lỗi | Thêm một lời gọi sink |
| Successful delivery | Sink xác nhận thao tác | Có thể đã được ghi trước khi ACK bị mất |
| Idempotent business effect | E01 được tính một lần | Kết quả cuối đúng theo eventId |
| Deferred operation | E01 chưa xong, đã lưu để xử lý sau | Không được tuyên bố hoàn tất |
| Dead-letter/quarantine | Input lỗi dữ liệu hoặc hết chính sách xử lý | Có reason và nơi lưu bền vững |

Trong một khoảng quan sát:

\[
A_{\mathrm{total}}=A_{\mathrm{primary}}+A_{\mathrm{retry}}.
\]

**Retry amplification ratio**:

\[
R=\frac{A_{\mathrm{total}}}{A_{\mathrm{primary}}}
=1+\frac{A_{\mathrm{retry}}}{A_{\mathrm{primary}}}.
\]

Ví dụ 1.000 lượt xử lý mới tạo 240 retry thì R = **1,24**. Đây là số lượng yêu cầu gửi đến sink, **không** phải số event logic đã xử lý thành công.

### Mô hình số học đơn giản

Giả sử:

- Có **1.000** logical operations mới mỗi giây trong trạng thái ổn định.
- Mỗi attempt lỗi độc lập với xác suất \(p=0{,}20\), chỉ là giả định để minh họa.
- Mỗi operation có tối đa **3 attempts**: một primary và hai retry.
- Không có retry budget; các retry cuối cùng sẽ diễn ra nếu trước đó lỗi.

Số attempts kỳ vọng cho mỗi logical operation:

\[
E[A]=1+p+p^2=1+0{,}2+0{,}04=1{,}24.
\]

Vì vậy tải trung bình gửi xuống sink xấp xỉ **1.240 attempts/giây**. Nếu sink chỉ chịu được **1.100 attempts/giây**, tải vượt năng lực khoảng **140 attempts/giây**, dù khi bỏ retry, 1.000 primary attempts/giây vẫn dưới ngưỡng.

Giả định \(p=0{,}2\) cố định thường **quá lạc quan**: khi sink nghẽn, xác suất lỗi có thể tăng; sự cố kích thêm retry và tạo phản hồi dương. Số liệu trên là mô hình kỳ vọng, không phải dự báo một hệ cụ thể.

### Tốc độ trung bình khác đỉnh tải

Trong một cohort 1.000 operations, có thể có khoảng 200 retry đầu tiên và 40 retry thứ hai. Nếu mọi client retry đúng tại giây thứ 1 và thứ 2, chúng dồn thành **các đợt**, làm peak QPS cao hơn trung bình. Backoff có jitter phân tán các attempt theo thời gian, nhưng **không tự giảm tổng 240 retry**. Để giảm tải tổng thể, cần giới hạn retries, admission control hoặc giảm workload.

## 3. Chẩn đoán retry storm trước khi tăng giới hạn tài nguyên

Các dấu hiệu thường xuất hiện cùng nhau:

| Dấu hiệu | Cách đọc đúng |
| --- | --- |
| Retry attempts tăng mạnh | Thêm yêu cầu được gửi nhưng chưa chắc thêm logical operations |
| Tỷ lệ 429/503/timeout tăng | Sink hoặc hệ trung gian đang quá tải/không sẵn sàng; cần phân loại |
| p95/p99 sink latency tăng | Thời gian chờ dài làm nhiều request inflight |
| Queue depth và source lag tăng | Pipeline không theo kịp tốc độ nhập |
| Active connections và DB locks tăng | Retry đang giữ thêm tài nguyên |
| Checkpoint/commit duration tăng | State/sink khó hoàn tất ranh giới bền vững |
| Số successful logical operations không tăng | Retry nhiều không cải thiện kết quả |
| Các spike QPS có chu kỳ | Có thể nhiều client cùng lịch retry không jitter |
| Thông điệp được giao lại nhiều | At-least-once delivery khi ACK/source commit thất bại |

**Không kết luận mọi HTTP 503 là do quá tải.** Lỗi 503 cũng có thể do bảo trì hoặc dependency khác. Tương tự, timeout có thể xuất hiện **sau khi sink đã commit** nhưng ACK bị mất. Phân loại đúng giúp quyết định nên retry, chuyển circuit breaker sang OPEN hay đối soát một operation đã có hiệu lực.

### Dùng bốn câu hỏi để định vị nguyên nhân

1. **Nguồn có tăng logical event rate không?** Nếu không, QPS tăng có thể đến từ retries.
2. **Năng lực xử lý của sink có giảm không?** Theo dõi goodput, latency, queue và connection pool.
3. **Mỗi event đang tạo bao nhiêu attempts?** Phân biệt initial attempt, retry và redelivery từ broker.
4. **Tác động đã commit là bao nhiêu?** Đối soát eventId unique, số row UPSERT và số version/correction; không dùng attempts làm throughput nghiệp vụ.

## 4. Khi nào được retry, khi nào phải dừng?

Retry chỉ hợp lý với lỗi **có khả năng tự khôi phục và operation có giao thức an toàn khi phát lại**.

| Tình huống | Chính sách gợi ý | Vì sao |
| --- | --- | --- |
| HTTP 429/rate limit | Retry sau Retry-After nếu có, thêm jitter và quota | Server đã báo cần giảm nhịp |
| HTTP 503 tạm thời | Backoff + jitter, giới hạn attempts/deadline | Có thể phục hồi nhưng đang thiếu năng lực |
| Kết nối bị reset | Retry nếu operation an toàn/idempotent; tra kết quả khi ACK mơ hồ | Không biết chắc phía nhận đã xử lý |
| HTTP 408 hoặc timeout | Xem ngữ nghĩa request và deadline, retry idempotent | Timeout ở client không chứng minh thất bại ở server |
| HTTP 400 do schema sai | Không retry cùng payload/config | Lỗi dữ liệu ổn định |
| HTTP 401/403 do quyền | Khắc phục xác thực/quyền theo quy trình; không quay vòng retry | Retry lặp không giải quyết thiếu quyền |
| EventId conflict payload | Quarantine/điều tra | Không tự chọn một trong hai thay đổi |
| Dữ liệu thiếu dimension bắt buộc | Chờ dữ liệu phụ thuộc hoặc giữ pending theo policy | Không coi null là giá trị nghiệp vụ đúng |
| Worker bị cancel/shutdown | Dừng retry, truyền cancellation | Không tiếp tục tạo tải sau khi bị thu hồi quyền |
| Input quá lớn vượt contract | Quarantine hoặc xử lý đặc biệt | Không gửi vô hạn cùng payload sai |
| Sink đã commit nhưng ACK mất | Tra bằng idempotency key hoặc retry idempotent | Ngăn double effect |

Một số API có mã lỗi đặc thù hoặc hợp đồng không giống HTTP chuẩn; phải đọc error contract của dependency. Không xây logic kiểu “bất cứ exception nào cũng thử lại ba lần” vì vừa gây storm vừa che lỗi dữ liệu.

### Retry-After không phải lời mời gửi đồng loạt

Nếu server trả Retry-After: 10 giây cho 5.000 clients, không nên tất cả gửi lại đúng sau 10 giây. Coi Retry-After là **thời điểm tối thiểu trước khi thử lại**; có thể cộng jitter sau mốc ấy, đồng thời vẫn tuân theo deadline và retry budget.

Nếu thời gian chờ yêu cầu lớn hơn deadline còn lại, **defer/fail theo policy** thay vì giữ một thread chờ và gọi khi kết quả không còn hữu ích.

## 5. Exponential backoff có giới hạn và jitter

Một lịch exponential backoff có thể dùng:

\[
b_k=\min(b_{\mathrm{max}},b_{\mathrm{base}}\times2^{k-1}),
\]

trong đó \(k=1\) là retry đầu tiên, \(b_{\mathrm{base}}\) là độ trễ cơ sở và \(b_{\mathrm{max}}\) là trần cho thành phần backoff.

Ví dụ base=200 ms, cap=3.200 ms:

| Số retry k | Backoff trần b_k | Nếu không jitter |
| ---: | ---: | --- |
| 1 | 200 ms | Mọi client retry cùng mốc |
| 2 | 400 ms | Cùng nhịp |
| 3 | 800 ms | Cùng nhịp |
| 4 | 1.600 ms | Cùng nhịp |
| 5 | 3.200 ms | Cùng nhịp |
| 6 | 3.200 ms | Đã đạt cap |

**Full jitter** chọn:

\[
d_k\sim U(0,b_k)
\]

(thực thi số nguyên có thể chọn khoảng [0,b_k] mili giây). Nhờ đó nhiều client có lịch khác nhau. Các biến thể equal jitter/decorrelated jitter cũng tồn tại; cần chọn và đo trên tải thật.

### Những điều backoff không tự giải quyết

- Không giảm được lượng retry nếu **mọi operation vẫn phải thử đủ số lần**.
- Không xử lý duplicate business effect khi ACK bị mất.
- Không thay được admission control hoặc quota của sink.
- Không đảm bảo chờ dừng nếu request đang treo mà không có I/O timeout.
- Không sửa được bug parse dữ liệu hoặc conflict.
- Không giải phóng kết nối nếu mỗi attempt tạo connection nhưng không close.

**Phải có max attempts, deadline, retry budget, cancellation và idempotency**, không chỉ một hàm tính delay.

### Tránh tràn số khi tính backoff

Không nhân 2 liên tục vào long mà không kiểm tra; với số retry lớn có thể overflow thành số âm. Nên cap trước khi dịch bit, dùng giới hạn số retry nhỏ hoặc phép toán có kiểm tra. Mã Java phía sau tính cap theo số vòng lặp có giới hạn, không cho delay vượt mức đã định.

## 6. Retry budget: Phân biệt ưu tiên việc mới với việc đã lỗi

**Retry budget** hạn chế lượng thử lại so với khối lượng công việc chính. Ví dụ chính sách cho phép tổng số retry không vượt **5% primary attempts** trên một khoảng đo có kiểm soát.

Nếu có 1.000 primary attempts/giây thì budget tương ứng khoảng **50 retries/giây**. Khi request mới vẫn ở mức ấy, tổng attempts được budget cho phép khoảng **1.050/giây**, dưới năng lực giả định 1.100/giây ở phần 2. Đây chỉ là phép minh họa theo lưu lượng ổn định; không có nghĩa mọi event sẽ thành công, và phải xét độ trễ, burst capacity và tài nguyên khác.

### Token bucket cho retries

Một thiết kế phổ biến:

- Token được **nạp có giới hạn** theo tốc độ cho phép, ví dụ tỷ lệ với primary attempts hoặc thành công có xác thực.
- Mỗi retry **tiêu thụ một token**.
- Bucket có **trần capacity**, nên không tích lũy một lượng retry khổng lồ qua thời gian yên ắng.
- Khi hết token, thao tác được **defer** vào hàng đợi bền vững, bị từ chối hoặc được chuyển sang failure policy; không tự tạo thêm threads chờ vô hạn.
- Token bucket áp dụng ở **phạm vi đủ rộng** để kiểm soát tổng tải xuống dependency. Budget cục bộ mỗi worker có thể không đủ nếu số worker tăng gấp mười.

Một budget cố định cho một batch là cách minh họa dễ kiểm tra; production cần cơ chế refill theo thời gian và giới hạn toàn cụm hoặc phân bổ công bằng để không nhân tải theo số worker.

### Hai điều không được nhầm

1. **Retry budget exhausted** không có nghĩa event nghiệp vụ không hợp lệ. Nó có nghĩa pipeline chưa có năng lực/thời gian để thử thêm. Cần đưa vào trạng thái RETRY_DEFERRED hoặc failure có thể phục hồi.
2. **Bỏ retry không được bỏ dữ liệu.** Nếu nguồn yêu cầu xử lý ít nhất một lần, không commit cursor qua event chưa hoàn tất trừ khi việc chuyển nó vào retry queue bền vững đã được commit an toàn theo hợp đồng.

## 7. Deadline, timeout và concurrency limit là ba rào chắn khác nhau

| Rào chắn | Ngăn điều gì? | Ví dụ |
| --- | --- | --- |
| Per-attempt I/O timeout | Một request treo quá lâu | Một lần ghi chờ tối đa 800 ms |
| Overall operation deadline | Cả chuỗi thử không còn giá trị nếu quá hạn | Hoàn tất trong 3 giây |
| Max attempts | Một event được thử quá nhiều lần | Tối đa 3 attempts |
| Retry budget | Nhiều event đồng loạt tạo retry | 5% primary rate |
| Concurrency limit | Quá nhiều request cùng inflight | Tối đa 64 calls tới sink |
| Bounded queue | RAM tăng không giới hạn | Tối đa 10.000 events hoặc byte cap |
| Circuit breaker | Tiếp tục gửi xuống dependency rõ ràng đang lỗi | OPEN trong một khoảng kiểm tra |
| Load shedding/admission | Nhận thêm việc vượt năng lực hệ thống | Chặn công việc mới theo ưu tiên hợp đồng |

Một timeout **quá ngắn** làm request hợp lệ thường bị cắt, tăng retry giả. Một timeout **quá dài** giữ kết nối/threads, tăng tail latency và queue. Cần đo phân phối p95/p99 latency cùng SLO, không đặt thời gian theo cảm tính.

### Little's Law để suy luận inflight

Ở trạng thái ổn định, với lưu lượng hoàn thành \(\lambda\) requests/giây và thời gian trung bình \(W\) giây:

\[
L\approx\lambda W,
\]

trong đó L là số request trung bình ở hệ (đang chờ/đang xử lý tùy ranh giới đo). Nếu một hệ thực sự hoàn thành 800 req/s với latency trung bình 0,2 s, số inflight trung bình khoảng **160**. Khi latency tăng lên 1 s mà vẫn muốn giữ 800 req/s, nhu cầu inflight sẽ khoảng **800**, có thể vượt connection pool.

Little's Law mô tả **quan hệ trong trạng thái ổn định** chứ không khẳng định tăng concurrency sẽ làm throughput tăng. Khi sink đã nghẽn, tăng inflight thường chỉ làm thời gian chờ và số timeout xấu hơn.

### Không retry bằng cách tạo thread mới mỗi lần

Một anti-pattern:

~~~java
// Không sử dụng cho production:
while (failed) {
    new Thread(() -> callRemoteSinkAgain()).start();
}
~~~

Nó tạo ra số lượng thread vô hạn trong lúc dependency không sẵn sàng. Thay vào đó dùng bounded executor/scheduler, queue có giới hạn, deadline và retry budget; không blocking worker vô thời hạn để chờ retry.
## 8. Fixture: Thử lại có giới hạn mà không mất dấu sự kiện

Giả sử nguồn có **7 thông điệp** sau, eventId ổn định qua redelivery. Worker cần chuẩn hóa và chỉ ghi các thanh toán PAID hợp lệ, với sink lưu **tối đa một effect cho mỗi eventId**.

| Thứ tự | eventId | status | amountText | Tình huống khi ghi sink |
| ---: | --- | --- | ---: | --- |
| 1 | E01 | PAID | 100.00 | Sink trả lỗi tạm thời 2 lần rồi thành công |
| 2 | E02 | PAID | 40.00 | Sink luôn trả 429 trong fixture; cần hoãn |
| 3 | E03 | PAID | abc | Lỗi parse, không thử lại cùng input |
| 4 | E04 | PENDING | 80.00 | Dữ liệu hợp lệ nhưng bị lọc theo nghiệp vụ |
| 5 | E05 | PAID | 50.00 | Ghi thành công ngay |
| 6 | E01 | PAID | 100.00 | Replay E01, sink nhận diện đã ghi |
| 7 | E06 | PAID | 25.00 | Ghi thành công ngay |

Chọn một chính sách **cho demo**:

- Mỗi event có tối đa 3 lần gọi sink.
- Có **3 retry tokens cho toàn bộ batch minh họa**, không refill.
- Delay mỗi retry có exponential backoff cap + full jitter; HTTP 429 có mốc Retry-After tối thiểu.
- Deadline mỗi logical operation là 2 giây.
- Với event chưa ghi được vì hết budget: trả **DEFERRED**, không tự coi INVALID hoặc SUCCESS.
- Với event đã ghi: upsert có khóa eventId để không cộng lại khi replay.

Lịch thử sink cuối cùng, không phụ thuộc các khoảng sleep ngẫu nhiên:

| Event xử lý | Sink calls | Retry tokens tiêu thụ | Outcome |
| --- | ---: | ---: | --- |
| E01 lần đầu | 3 | 2 | COMMITTED |
| E02 | 2 | 1 | DEFERRED do hết budget |
| E03 | 0 | 0 | INVALID |
| E04 | 0 | 0 | FILTERED |
| E05 | 1 | 0 | COMMITTED |
| E01 replay | 1 | 0 | REPLAY / ALREADY_APPLIED |
| E06 | 1 | 0 | COMMITTED |
| **Tổng** | **8 calls** | **3 retries** | **7 quyết định** |

Đối soát:

\[
7\ \mathrm{messages}
=3\ \mathrm{committedNew}+1\ \mathrm{replay}
 +1\ \mathrm{deferred}+1\ \mathrm{invalid}+1\ \mathrm{filtered}.
\]

Sink có ba khoản unique đã commit E01, E05, E06:

\[
100+50+25=175{,}00\ \mathrm{USD}.
\]

E02=40.00 đang **DEFERRED** nên chưa thuộc 175.00. Nếu lần sau E02 được ghi thành công, tổng của bốn thanh toán PAID unique sẽ là **215.00 USD**, nhưng fixture này **không** tuyên bố đã đạt kết quả sau phục hồi.

**Cảnh báo về tiến độ nguồn:** Demo xử lý tiếp E03–E06 sau khi E02 bị defer để minh họa các outcome. Một consumer dùng cursor tuyến tính **không được commit qua E02** trừ khi việc chuyển E02 vào retry/deferred queue **bền vững và nguyên tử với quyết định tiến độ**. Trong ví dụ chưa có retry queue thật, nên các outcome chỉ là tính toán trong RAM, không phải bằng chứng safe commit.

## 9. Java 17: Retry có jitter, budget và tác động idempotent

Chương trình dưới đây là ví dụ **tự chứa** trên Java 17, dùng Collections và Stream API để tổng hợp các quyết định sau khi xử lý.

- **normalize** là bước stateless theo từng message; lỗi parse không retry.
- **DemoSink** mô phỏng lỗi 503, 429 và lưu kết quả bằng eventId.
- **RetryBudget** giới hạn tổng số retry của cả lô (chỉ một mô hình thu nhỏ của budget toàn cụm).
- **RetryingWriter** thực hiện tối đa 3 attempts, exponential backoff có jitter, tôn trọng Retry-After và operation deadline.
- **DEFERRED** được trả khi không thể thử thêm; nó không phải một commit thành công.
- **Bộ nhớ DemoSink không bền vững**: chương trình chỉ minh họa idempotency trong một lần chạy, chưa chứng minh phục hồi sau crash.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;

public class RetryStormProtectionDemo {
    enum Outcome {
        COMMITTED, REPLAY, FILTERED, INVALID, DEFERRED
    }

    record Raw(
        String eventId, String status,
        String productId, String amountText
    ) {}

    record Payment(
        String eventId, String productId,
        BigDecimal amount
    ) {}

    static Payment normalize(Raw raw) {
        Objects.requireNonNull(raw);
        String id = Objects.requireNonNull(raw.eventId()).trim();
        String product =
            Objects.requireNonNull(raw.productId()).trim();
        String status = Objects.requireNonNull(
            raw.status()
        ).trim().toUpperCase(Locale.ROOT);

        if (id.isEmpty() || product.isEmpty()
                || !Set.of("PAID", "PENDING").contains(status)) {
            throw new IllegalArgumentException(
                "Invalid identity or status"
            );
        }

        // Validate amount even for PENDING before applying filter.
        BigDecimal amount = new BigDecimal(
            Objects.requireNonNull(raw.amountText()).trim()
        ).setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }

        return new Payment(id, product, amount);
    }

    static boolean isPaid(Raw raw) {
        return "PAID".equalsIgnoreCase(
            Objects.requireNonNull(raw.status()).trim()
        );
    }

    static final class RetryableSinkException
            extends Exception {
        private final long retryAfterMs;

        RetryableSinkException(
                String message, long retryAfterMs) {
            super(message);
            this.retryAfterMs = retryAfterMs;
        }

        long retryAfterMs() {
            return retryAfterMs;
        }
    }

    interface Sink {
        // true = mới ghi; false = bản giống hệt đã có.
        boolean upsert(Payment payment)
                throws RetryableSinkException;
    }

    static final class DemoSink implements Sink {
        private final Map<String, Payment> committed =
            new LinkedHashMap<>();
        private final Map<String, Integer> calls =
            new HashMap<>();

        @Override
        public synchronized boolean upsert(Payment payment)
                throws RetryableSinkException {
            int call = calls.merge(
                payment.eventId(), 1, Integer::sum
            );

            // E01 tạm lỗi hai lần, sau đó có thể ghi.
            if (payment.eventId().equals("E01")
                    && call <= 2) {
                throw new RetryableSinkException(
                    "503 temporary unavailable", 0L
                );
            }

            // E02 vẫn bị rate limit trong fixture.
            if (payment.eventId().equals("E02")) {
                throw new RetryableSinkException(
                    "429 rate limited", 10L
                );
            }

            Payment previous = committed.putIfAbsent(
                payment.eventId(), payment
            );

            if (previous != null
                    && !previous.equals(payment)) {
                throw new IllegalStateException(
                    "Conflicting eventId: "
                    + payment.eventId()
                );
            }
            return previous == null;
        }

        synchronized int totalCalls() {
            return calls.values().stream()
                .mapToInt(Integer::intValue)
                .sum();
        }

        synchronized Map<String, Payment> snapshot() {
            return Map.copyOf(committed);
        }
    }

    static final class RetryBudget {
        private int tokens;

        RetryBudget(int initialTokens) {
            if (initialTokens < 0) {
                throw new IllegalArgumentException(
                    "Negative retry tokens"
                );
            }
            tokens = initialTokens;
        }

        synchronized boolean tryTake() {
            if (tokens == 0) {
                return false;
            }
            tokens--;
            return true;
        }

        synchronized int remaining() {
            return tokens;
        }
    }

    static final class RetryingWriter {
        private final Sink sink;
        private final RetryBudget budget;
        private final AtomicInteger retries =
            new AtomicInteger();

        RetryingWriter(Sink sink, RetryBudget budget) {
            this.sink = sink;
            this.budget = budget;
        }

        Outcome write(Payment payment)
                throws InterruptedException {
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(2);

            for (int attempt = 1; attempt <= 3; attempt++) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Cancelled before sink attempt"
                    );
                }

                try {
                    boolean inserted = sink.upsert(payment);
                    return inserted
                        ? Outcome.COMMITTED : Outcome.REPLAY;
                } catch (RetryableSinkException ex) {
                    if (attempt == 3) {
                        return Outcome.DEFERRED;
                    }

                    // Backoff cap: 10 ms, 20 ms.
                    long capMs = Math.min(
                        80L, 10L << (attempt - 1)
                    );
                    long jitterMs =
                        ThreadLocalRandom.current()
                            .nextLong(capMs + 1);

                    // Retry-After là thời gian tối thiểu:
                    // cộng jitter để tránh đồng loạt thử lại.
                    long waitMs = Math.addExact(
                        ex.retryAfterMs(), jitterMs
                    );

                    long remainingMs =
                        TimeUnit.NANOSECONDS.toMillis(
                            deadline - System.nanoTime()
                        );
                    if (remainingMs <= waitMs) {
                        return Outcome.DEFERRED;
                    }

                    // Không tiêu thụ token nếu không có budget.
                    if (!budget.tryTake()) {
                        return Outcome.DEFERRED;
                    }

                    Thread.sleep(waitMs);
                    retries.incrementAndGet();
                }
            }
            throw new AssertionError("Unreachable");
        }

        int retryCount() {
            return retries.get();
        }
    }

    static Outcome handle(
            Raw raw, RetryingWriter writer)
            throws InterruptedException {
        Payment payment;
        try {
            payment = normalize(raw);
        } catch (IllegalArgumentException
                 | ArithmeticException ex) {
            return Outcome.INVALID;
        }

        if (!isPaid(raw)) {
            return Outcome.FILTERED;
        }
        return writer.write(payment);
    }

    static Raw row(
            String id, String status,
            String product, String amount) {
        return new Raw(id, status, product, amount);
    }

    public static void main(String[] args)
            throws InterruptedException {
        List<Raw> source = List.of(
            row("E01", "PAID", "A", "100.00"),
            row("E02", "PAID", "B", "40.00"),
            row("E03", "PAID", "A", "abc"),
            row("E04", "PENDING", "B", "80.00"),
            row("E05", "PAID", "A", "50.00"),
            row("E01", "PAID", "A", "100.00"),
            row("E06", "PAID", "B", "25.00")
        );

        RetryBudget budget = new RetryBudget(3);
        DemoSink sink = new DemoSink();
        RetryingWriter writer = new RetryingWriter(
            sink, budget
        );

        List<Outcome> decisions = new ArrayList<>();
        for (Raw raw : source) {
            decisions.add(handle(raw, writer));
        }

        Map<Outcome, Long> counts =
            decisions.stream().collect(
                Collectors.groupingBy(
                    value -> value,
                    () -> new EnumMap<Outcome, Long>(
                        Outcome.class
                    ),
                    Collectors.counting()
                )
            );

        Map<String, BigDecimal> amounts =
            new TreeMap<>();
        sink.snapshot().forEach(
            (eventId, payment) ->
                amounts.put(eventId, payment.amount())
        );

        BigDecimal total = amounts.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (decisions.size() != 7
                || counts.get(Outcome.COMMITTED) != 3
                || counts.get(Outcome.REPLAY) != 1
                || counts.get(Outcome.FILTERED) != 1
                || counts.get(Outcome.INVALID) != 1
                || counts.get(Outcome.DEFERRED) != 1
                || writer.retryCount() != 3
                || budget.remaining() != 0
                || sink.totalCalls() != 8
                || total.compareTo(
                    new BigDecimal("175.00")
                ) != 0) {
            throw new AssertionError(
                "Retry or reconciliation failed"
            );
        }

        System.out.println("raw=" + source.size());
        System.out.println("decisions=" + counts);
        System.out.println(
            "sinkCalls=" + sink.totalCalls()
            + ", retries=" + writer.retryCount()
            + ", budgetLeft=" + budget.remaining()
        );
        System.out.println("stored=" + amounts);
        System.out.println("committedTotal=" + total);
    }
}
~~~

Đầu ra chính được kỳ vọng:

~~~text
raw=7
decisions={COMMITTED=3, REPLAY=1, FILTERED=1, INVALID=1, DEFERRED=1}
sinkCalls=8, retries=3, budgetLeft=0
stored={E01=100.00, E05=50.00, E06=25.00}
committedTotal=175.00
~~~

### Vì sao ví dụ không tạo retry storm?

- Có trần **3 attempts** cho mỗi event, không retry vô hạn.
- Retry toàn batch chỉ có **3 tokens**; E02 bị hoãn sau khi tiêu thụ token cuối cùng.
- Delay có jitter, E02 còn có khoảng chờ tối thiểu theo tín hiệu 429.
- Deadline và kiểm tra interrupt ngăn tiếp tục sinh request khi task đã hết hạn/hủy.
- E03 là lỗi dữ liệu nên không hề được gửi xuống sink.
- E04 là PENDING hợp lệ nhưng ngoài metric PAID; cũng không được gửi tới sink.
- E01 xuất hiện hai lần nhưng chỉ được ghi **một logical effect** nhờ khóa eventId.
- Các kết quả được đếm bằng Stream API trên collection hữu hạn, không dùng số attempts để tính tiền.

### Các giới hạn không được bỏ qua

1. **Budget 3 token là ví dụ cố định.** Production cần bucket refill, giám sát công bằng giữa worker/tenant, và giới hạn toàn dependency.
2. **DemoSink ở RAM** không bền vững khi crash; production cần DB unique constraint/upsert, sink idempotency key hoặc giao thức giao hàng thích hợp.
3. **Thread.sleep đang giữ thread** trong lúc chờ; với hàng nghìn event nên dùng scheduler/timer hoặc retry queue, không dùng nhiều sleeping workers vô giới hạn.
4. **Một lần gọi sink trong demo là tức thời.** Request thật vẫn cần connect/read timeout và thường cần khả năng cancel I/O.
5. **DEFERRED chưa được ghi bền vững:** Nếu coordinator commit cursor qua E02 thì demo không còn là at-least-once an toàn. Hãy giữ source offset chưa commit hoặc chuyển event vào retry queue trong một giao thức có bảo đảm.
6. **Mỗi eventId dùng làm key duy nhất toàn nguồn minh họa.** Với nhiều tenant/source, key có thể phải là (sourceId, tenantId, eventId).
7. **Kết quả 175 USD là phần đã commit, không phải kết quả hoàn chỉnh của 7 messages.** Có một khoản E02 còn pending; dashboard/report yêu cầu completeness phải thể hiện rõ.

## 10. Cách vận hành retry queue thay vì giữ hàng nghìn thread ngủ

Một worker không nên giữ connection và thread cho mỗi event đang chờ backoff. Một mô hình tách rời:

~~~mermaid
flowchart TD
    A["Main event intake"] --> B["Validate / normalize"]
    B --> C["Admission + concurrency gate"]
    C --> D["Attempt sink write"]
    D -->|"Success / idempotent replay"| E["Commit decision + safe progress"]
    D -->|"Retryable, còn budget"| F["Schedule durable retry task"]
    F --> G["Due-time queue with bounded workers"]
    G --> C
    D -->|"Budget/deadline exhausted"| H["Deferred or failure policy"]
    B -->|"Invalid data"| I["Durable quarantine decision"]
    H --> J["Keep source uncommitted OR persist handoff"]
~~~

Một retry task có thể chứa:

~~~text
logicalOperationKey
sourceName / partition / sourceOffset
inputSnapshotId hoặc immutablePayloadReference
algorithmVersion / schemaVersion
attemptCount
firstAttemptAt
deadlineAt
nextEligibleAt
lastFailureCode
idempotencyKey
taskStatus: PENDING | IN_FLIGHT | COMMITTED | DEFERRED | FAILED
~~~

Nếu dùng retry queue bền vững, cần tránh **ghi queue xong nhưng ack nguồn trước khi queue thật sự commit**. Cơ chế handoff phải có transaction/inbox/outbox hoặc mẫu at-least-once + idempotency cho phép tái phát an toàn.

### Scheduler cần giới hạn số việc đến hạn

Ngay cả khi nextEligibleAt trải đều, sau một outage dài có thể hàng triệu retries cùng đủ điều kiện. Scheduler nên:

- Giới hạn số retries được lấy/giây theo dependency và priority.
- Áp concurrency limit và cân bằng giữa primary/retry traffic.
- Dùng fair scheduling hoặc quota theo tenant để một khách hàng không chiếm hết sink.
- Không vượt deadline nghiệp vụ: việc quá cũ có thể cần correction/batch backfill thay vì gọi API trực tiếp.
- Khi circuit OPEN, không dequeue ồ ạt các request sẽ bị từ chối ngay.
- Theo dõi retry backlog age và số deferred operations chứ không chỉ attempts.

**Không biến retry queue thành nơi chôn dữ liệu im lặng.** Mọi task tồn tại lâu phải có trạng thái, chủ sở hữu, deadline, metric backlog và tuyến xử lý khi không thể hoàn tất.

## 11. Circuit breaker, load shedding và admission control

Một dependency trả lỗi liên tục có thể không kịp phục hồi nếu worker vẫn gửi cả primary và retry traffic. **Circuit breaker** giới hạn những request mới khi bằng chứng lỗi vượt ngưỡng.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error rate / latency vượt ngưỡng
    OPEN --> HALF_OPEN: Cooldown kết thúc
    HALF_OPEN --> CLOSED: Probe đủ và khỏe
    HALF_OPEN --> OPEN: Probe thất bại
~~~

- **CLOSED:** Cho request đi qua; đo tỷ lệ lỗi và độ trễ.
- **OPEN:** Không gọi dependency một thời gian; defer hoặc fail fast theo hợp đồng.
- **HALF_OPEN:** Chỉ cho một lượng nhỏ probe để kiểm tra phục hồi.
- **CLOSED trở lại:** Sau khi probe đủ tin cậy, tăng tải dần chứ không xả toàn bộ backlog.

| Cơ chế | Mục đích |
| --- | --- |
| Retry budget | Giới hạn tổng attempts tăng thêm |
| Circuit breaker | Tránh gọi dependency rõ ràng đang lỗi |
| Concurrency limiter | Giới hạn request inflight |
| Rate limiter | Kiểm soát số yêu cầu trong một khoảng |
| Bounded queue | Giới hạn số việc chờ trong RAM |
| Backpressure | Báo upstream giảm nhịp |
| Load shedding | Từ chối theo chính sách khi quá tải |
| Bulkhead | Cách ly tài nguyên giữa các workload |

Không nên chỉ dùng circuit breaker mà bỏ qua nguồn dữ liệu. Với payment event, việc breaker OPEN không cho phép xóa sự kiện đã ack khỏi nguồn. Cần giữ trong broker/queue bền vững hoặc thực hiện handoff an toàn sang retry queue.

### Half-open không được mở cửa toàn bộ trong một lần

Nếu breaker giữ OPEN trong 60 giây, có thể đã tích lũy hàng triệu sự kiện pending. Khi hết 60 giây, cho tất cả gửi ngay là một đợt *thundering herd* mới. HALF_OPEN cần giới hạn probes, xác nhận latency/goodput, rồi ramp-up quota dần theo trạng thái thật của sink.

**Load shedding phụ thuộc tính quan trọng của dữ liệu.** Telemetry lấy mẫu có thể giảm bớt theo hợp đồng; giao dịch đã xác nhận nguồn thì không được bỏ âm thầm. Dashboard có thể hiển thị stale/provisional có nhãn, còn báo cáo cuối ngày phải giữ publish gate cho tới khi đạt đầy đủ.

## 12. Batch: Retry chunk thay vì thử lại toàn bộ file

Một job gồm bốn chunk:

| Chunk | Source range [start,end) | Status |
| --- | --- | --- |
| C0 | [0,500) | COMMITTED |
| C1 | [500,1000) | RETRY_DEFERRED |
| C2 | [1000,1500) | COMMITTED |
| C3 | [1500,2000) | STAGED |

Nếu chỉ lấy **max end=1500** làm committed cursor, hệ thống có thể bỏ sót C1. **Contiguous commit frontier** vẫn là **500**, dù C2 đã commit và có thể được reuse. C3 mới STAGED chưa chứng minh đã qua validation/publish.

### Những ranh giới phải giữ

1. Pin input snapshot/checksum, schemaVersion và ruleVersion.
2. Định danh chunk logic bằng (snapshotId, start, end, ruleVersion), không theo attemptId.
3. Lưu task state riêng: PLANNED, IN_FLIGHT, RETRY_DEFERRED, COMMITTED, FAILED.
4. Retry với jitter, budget và deadline; không khởi động toàn bộ chunk lỗi cùng một lúc.
5. Ghi staging idempotent theo output key, tránh append lại kết quả của chunk đã ghi.
6. Chỉ publish report toàn batch khi các chunk bắt buộc đủ và validation PASS.
7. Quarantine dữ liệu sai theo contract; không retry poison records vô hạn.
8. Đối soát số raw, accepted, duplicate, invalid, deferred theo cùng snapshot.

### Chunk quá lớn cũng có thể tăng retry storm

Nếu mỗi chunk có 100.000 rows và chỉ một lỗi gần cuối làm transaction rollback, retry cả chunk gây nhiều CPU/I/O thừa. Có thể chia thành chunk nhỏ hoặc subtransaction kèm commit metadata, **nhưng không phá ranh giới nguyên tử của nghiệp vụ**.

Ngược lại, chunk quá nhỏ có nhiều commit/network round trips. Chọn kích thước theo throughput đã commit, p95/p99 commit latency, memory, lock/WAL và cost of replay, không dựa riêng số lần gọi.

**Không retry toàn bộ job mỗi khi một chunk thất bại.** Dù sink có idempotency, retry thừa vẫn tiêu thụ capacity và kéo dài outage.

## 13. Streaming: Backpressure trước, retry sau, offset cuối cùng

~~~mermaid
flowchart LR
    A["Broker / CDC source"] --> B["Bounded intake"]
    B --> C["Normalize + validate"]
    C --> D["Dedup / keyed state"]
    D --> E["Rate + concurrency gate"]
    E --> F["Idempotent sink"]
    F --> G["Safe checkpoint/ack"]
    E --> H["Durable retry scheduler"]
    H --> E
    C --> I["Durable invalid side output"]
~~~

Một streaming source có thể giữ các messages chưa ack trong broker. Không cần giữ mọi event đang chờ retry bằng một thread ngủ trong RAM của consumer. Khi sink nghẽn, giảm polling hoặc số inflight và dựa vào cơ chế lưu bền vững của nguồn theo retention/capacity được bảo đảm.

### Fetched, processed và committed là ba mức khác nhau

- **Fetched:** Đã nhận bản tin vào bộ nhớ.
- **Processed:** Đã chạy validate/map/aggregate, có thể chưa bền vững.
- **Committed:** State/side effects bắt buộc và source progress được xác nhận theo một giao thức an toàn.

Nếu E02 gặp rate limit và được trả **DEFERRED**, không thể tự commit nextOffset vượt qua E02 trừ khi việc chuyển E02 vào retry queue đã được lưu bền vững, có thể replay và được phối hợp với cursor.

**Timeout không chứng minh sink chưa ghi.** Có trường hợp database đã commit nhưng ACK mất; retry phải dùng stable idempotency key, transactional inbox/outbox hoặc một giao thức xử lý mơ hồ tương ứng.

### Retry trong cửa sổ event time

Giả sử window W0 đang có sum=100.00; event E09=20.00 được xử lý nhưng sink ghi revision bị timeout. Khi event được phát lại, không được cộng thêm 20.00 vào state lần nữa rồi tạo W0=140.00.

Cần dedup theo eventId, checkpoint state và source positions nhất quán, cùng sink dùng windowKey/revision hoặc operationId đúng semantics. Nếu event đến sau watermark/finality, nó đi late side output hoặc correction/backfill theo policy, **không phải do backoff thành công mà tự mở lại window**.

### Poison message không phải transient failure

Bản amount=abc không được gửi lại hàng nghìn lần mong parser tự sửa. Quarantine có source identity/reason và chỉ advance progress khi quyết định ấy đã được ghi bền vững theo contract; hoặc dừng shard nếu không được phép bỏ bản ghi.

## 14. Phân tán: Giới hạn retry phải được phối hợp toàn hệ

Giả sử mỗi worker tự cấp 100 retries/giây. Khi scale từ 5 lên 50 workers, tổng giới hạn cục bộ có thể tăng từ **500 lên 5.000 retries/giây**, dù năng lực sink không đổi.

| Phạm vi | Mục đích | Rủi ro nếu đứng một mình |
| --- | --- | --- |
| Per-operation | Max attempts/deadline | Hàng triệu operations vẫn cùng retry |
| Per-worker | Giới hạn CPU/connection local | Tổng tải tăng theo số workers |
| Per-tenant | Công bằng giữa khách hàng | Không bảo vệ global sink cap |
| Per-dependency | Bảo vệ DB/API chung | Cần cấp quota phối hợp |
| Global retry budget | Giới hạn amplification toàn hệ | Phải có cách chịu lỗi và phân bổ |

Có thể kết hợp **quota tổng theo dependency**, **concurrency cap cục bộ**, retry tokens và fair scheduling theo tenant. Không nhất thiết mỗi event gọi một limiter tập trung đồng bộ, vì limiter cũng có thể thành nút thắt: có thể cấp token leases theo epoch với giới hạn tổng và thời gian hết hạn.

### Retry lồng nhau ở nhiều tầng

Một logical request đi qua nhiều tầng:

~~~text
Client -> Service A -> Service B -> Database
~~~

Nếu **ba tầng** đều có tối đa 3 attempts và mỗi attempt ở tầng trên kích hoạt lại toàn bộ các tầng dưới, mô hình xấu nhất có thể có:

\[
3\times3\times3=27
\]

lần chạm database từ một logical request. Đây là giới hạn minh họa của **ba vòng retry lồng nhau**, không phải tải trung bình thực tế.

**Đừng để mọi tầng tự retry cùng một lỗi.** Chọn tầng có đủ thông tin/quyền sở hữu, truyền deadline và retry budget xuyên các tầng, để cả cây lời gọi có giới hạn chứ không nhân attempts theo số lớp.

### Hai workers cùng retry một task

Worker A có chunk K nhưng mất heartbeat. Coordinator giao K cho B, rồi A bất ngờ có mạng trở lại. Nếu cả A/B cùng ghi, có thể tạo duplicate hoặc ghi đè revision mới.

- **Logical task key K:** Ổn định qua attempts.
- **AttemptId:** Phân biệt các lần thử.
- **Lease/epoch/fencing token:** Worker hiện có quyền ghi.
- **Sink/state store:** Kiểm tra epoch hoặc dùng unique/upsert/version compare để chặn stale writers.
- **Cancellation:** Giảm tài nguyên worker cũ, nhưng không thay thế fencing.
- **Checkpoint:** Source progress và operator state phải khôi phục từ cùng snapshot nhất quán.

Backoff chỉ làm thay đổi **thời điểm retry**, không thể tự sửa race ownership.

## 15. Chính sách ưu tiên và tránh deferred backlog bị bỏ quên

| Workload | Khi quá tải | Điều phải giữ |
| --- | --- | --- |
| Payment events | Giữ nguồn chưa ack hoặc durable queue | Không làm mất thanh toán |
| Batch báo cáo cuối ngày | Giữ staging, chặn final publish | Đủ chunks và validation |
| Dashboard | Hiển thị stale/provisional có nhãn | Không gọi số cũ là realtime |
| Telemetry sampling | Giảm mẫu theo contract | Ghi coverage |
| Enrichment tùy chọn | Hoãn nhánh phụ, ghi metadata | Không bịa kết quả lookup |
| Backfill nền | Hạ quota khi traffic chính cao | Có lịch catch-up và không starvation |

### Ưu tiên traffic mới hay retries?

Thông thường cần bảo vệ primary throughput để retries không chiếm hết sink. Nhưng một số tác vụ cần xử lý những transaction pending trước khi nhận thêm công việc mới để giữ bất biến nghiệp vụ.

Scheduler cần chính sách về:

- Quota tối thiểu cho primary/retry, tránh bên nào chiếm toàn bộ.
- Độ tuổi pending và remaining deadline.
- Mức ưu tiên theo nghiệp vụ và tenant fairness.
- Chi phí công việc lớn/nhỏ và số attempts đã dùng.
- Chuyển công việc quá hạn sang correction/backfill thay vì gọi API không còn giá trị.
- Tăng quota retries từ từ khi breaker khỏe trở lại.

Nếu chỉ ưu tiên primary vĩnh viễn, E02 có thể **DEFERRED mãi** dù sink đã phục hồi. Nếu chỉ ưu tiên retries, event mới có thể timeout và tạo vòng lỗi mới. Cần đo cả throughput logical mới và **oldest deferred age**.

### Capacity planning vẫn là điều kiện cần

Nếu lưu lượng nguồn dài hạn vượt năng lực xử lý bền vững, backlog vẫn tăng với mọi giá trị backoff. Cần thêm capacity, tối ưu normalize/filter/join/bulk write, giảm việc dư theo hợp đồng hoặc điều tiết ingress.

Tăng số worker giúp khi CPU thiếu, nhưng có thể hại nếu DB đã nghẽn. Tăng batch size giảm overhead nhưng có thể giữ lock lâu hơn và tăng rollback cost. Hãy đo **end-to-end committed goodput** và tail latency, không chỉ số events đọc mỗi giây.

## 16. Lỗi sau commit và tác động idempotent

Tình huống khó:

1. Worker gửi payment E01 vào database.
2. Database **commit thành công**.
3. Kết nối mất trước khi ACK về client.
4. Worker thấy timeout và retry.

Nếu mã chỉ thực hiện:

~~~sql
UPDATE daily_summary
SET total_amount = total_amount + 100.00
WHERE summary_date = :day;
~~~

thì E01 có thể bị cộng hai lần. **Exponential backoff và jitter không sửa được lỗi đúng một lần**; cần idempotency.

### Ghi fact theo danh tính logic

Một giao thức có thể dùng:

~~~text
BEGIN TRANSACTION
  check/insert canonical payment by stable event identity
  if identical event already exists:
      confirm replay; do not apply second effect
  if same event identity but different payload:
      record conflict; do not silently overwrite
  if event is new:
      apply derived aggregate or record outbox event
  record durable source decision/progress where feasible
COMMIT
~~~

Đây là pseudocode; cú pháp, transaction scope và uniqueness phụ thuộc DB. Với correction/update/delete, cần business version, delta/retraction và lịch sử, không coi mọi cập nhật là replay.

Có thể lưu immutable facts theo eventId rồi rebuild/merge aggregates từ facts unique, thay vì trực tiếp tăng tổng nhiều lần. Stateful streaming cần thêm checkpoint và output revision an toàn.

### Transactional outbox

Khi ghi DB và cần phát một message downstream, có thể ghi **outbox row trong cùng transaction**. Publisher độc lập gửi outbox với budget/jitter và ghi nhận giao hàng.

Publisher có thể gửi thành công rồi mất ACK, dẫn đến gửi lại; consumer phải idempotent theo operationId. **Đừng giữ DB transaction mở trong lúc retry HTTP** vì connection và lock dài có thể làm chính hệ thống thêm nghẽn.

Idempotency key phải giữ nguyên qua attempts, có phạm vi nguồn/tenant và operation rõ ràng; không sinh UUID mới cho mỗi retry hoặc dùng riêng amount làm key vì hai khoản hợp lệ có thể bằng tiền nhau.

## 17. Metrics, cảnh báo và điều chỉnh chính sách retry

Một hệ thống có thể báo “retry thành công 90%” nhưng sink vẫn bị nghẽn: còn phải biết đã gửi bao nhiêu attempts, bao nhiêu logical operations thực sự hoàn tất, và độ trễ tăng ra sao.

| Metric | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| primary_attempts_total | Lần gửi đầu của mỗi delivery/operation theo định nghĩa | Không nhầm với unique business events |
| retry_attempts_total | Số attempts phát sinh thêm | Không nhầm với successful retries |
| retry_amplification_ratio | (primary+retry)/primary | Không dùng khi mẫu số bằng 0 |
| retry_budget_tokens_available | Số tokens còn dùng được | Chỉ số per-worker có thể không phản ánh global |
| retry_budget_rejected_total | Lần muốn retry nhưng hết quota | Không coi là input invalid |
| retry_queue_depth | Số tasks pending/deferred | Cần thêm oldest age |
| retry_oldest_age_seconds | Event lâu nhất chưa giải quyết | Phát hiện starvation |
| dependency_request_rate | Số requests/giây tới sink | Phân biệt primary/retry |
| dependency_goodput | Logical operations đã commit/giây | Khác QPS attempts |
| dependency_error_rate{reason} | 429, 503, timeout, conflict... | Reason phải có cardinality hữu hạn |
| dependency_latency_seconds | p50/p95/p99 request latency | Phân biệt queue và service time |
| dependency_inflight_requests | Số calls đang chờ/đang xử lý | Tránh tăng không giới hạn |
| circuit_breaker_state | CLOSED/OPEN/HALF_OPEN | Không dùng làm trạng thái nghiệp vụ |
| concurrency_limit / queue_capacity | Những giới hạn đang áp | Cần so với nhu cầu/tải |
| source_lag / committed_next_offset | Tiến độ nguồn | Không đo chỉ bằng fetched offset |
| checkpoint_duration_seconds | Thời gian snapshot state/progress | Tăng cao có thể góp phần nghẽn |
| outbox_pending_count | Side effects đã commit nhưng chưa giao | Phải retry có kiểm soát |
| dead_letter_total{reason} | Dữ liệu không xử lý được theo policy | Phải truy vết và có tuyến sửa |
| deferred_operations_total | Sự kiện chưa hoàn tất vì budget/deadline | Không tuyên bố job hoàn thành |

### Đối soát số attempts trong fixture

Trên 7 thông điệp phần 8:

- Có **5** deliveries hợp lệ trạng thái PAID được gửi ít nhất một lần tới sink (E01 đầu tiên, E02, E05, E01 replay, E06).
- Có **3 retries** thực sự gọi sink.
- Tổng calls = **5 + 3 = 8**, nên retry amplification ratio của riêng fixture:

\[
R=\frac{8}{5}=1{,}6.
\]

- Có **4 business payment IDs** hợp lệ thuộc PAID (E01, E02, E05, E06), nhưng chỉ **3** đã ghi mới thành công tại cuối mô phỏng; E02 vẫn pending.
- Có 1 replay đã xác nhận tại sink; logical effect từ E01 không được cộng lại.

Đây là cách tách **traffic attempts**, **message deliveries** và **business effects**. Con số 8/5 của fixture không phải một mục tiêu tốt: nó cho thấy retry có giới hạn vẫn làm tăng calls, còn pending event chưa được phép coi là thành công.

### Khi nào nên cảnh báo?

Cảnh báo không nên chỉ dựa trên retry_count vượt một ngưỡng tĩnh. Một nhóm tín hiệu đáng chú ý:

1. Error rate/429/503 tăng **và** committed goodput giảm.
2. Retry amplification ratio tăng **và** latency/queue tăng.
3. Circuit OPEN kéo dài hoặc HALF_OPEN probe thất bại liên tiếp.
4. Deferred backlog age vượt SLA, dù primary throughput đã phục hồi.
5. Source lag tăng nhanh vì sink chậm.
6. Connection pool bị chiếm hết, checkpoint duration tăng và số timeout kéo dài.

Khi cảnh báo, cần kiểm tra upstream arrival rate, sink capacity và cách retry đang làm thay đổi total QPS trước khi chỉ tăng số worker hoặc mở rộng pool.

### Cardinality và privacy

Không dùng eventId, orderId, customerId hoặc raw payload làm nhãn metric dẫn đến cardinality cao và rủi ro lộ dữ liệu. Có thể ghi chi tiết theo logicalOperationKey trong log/audit có phân quyền; metric dùng reasonCode, dependency, stage, tenant tier hoặc partition phù hợp.

## 18. Bộ kiểm thử tránh khuếch đại tắc nghẽn

### 18.1. Test dữ liệu và chính sách retry

| Test case | Tác động giả lập | Kết quả cần có |
| --- | --- | --- |
| E01 fail hai lần rồi thành công | 503, 503, OK | 3 calls; 2 retries; 1 effect |
| E02 luôn trả 429 | Có Retry-After | Dùng budget/deadline; DEFERRED khi không thể retry |
| E03 amount=abc | Lỗi parse ổn định | INVALID, 0 sink calls |
| E04 PENDING | Bản hợp lệ ngoài metric | FILTERED, 0 sink calls |
| E01 replay giống hệt | Cùng eventId và payload | REPLAY, không ghi thêm payment |
| E01 cùng eventId khác amount | Conflict ở sink/inbox | Báo conflict, không tự coi duplicate |
| Max attempts=3 | Sink luôn trả 503 | Không có attempt thứ 4 |
| Budget=0 | Primary fail một lần | Không thêm retry, nhưng không mất event |
| Retry-After vượt deadline | 429 yêu cầu đợi lâu | Defer, không giữ thread đến khi quá hạn |
| Retry-After cùng nhau cho nhiều clients | 10.000 clients bị rate limit | Có jitter/rate limiter, không cùng dội một đợt |
| Request timeout sau DB commit | Mất ACK | Retry idempotent, một logical effect |
| HTTP 400 schema lỗi | Cùng payload | Không retry cùng lỗi vô hạn |
| Source event redelivery | Ack bị mất | Dedup/unique key, không double count |
| Quarantine sink lỗi | Lỗi lưu bản INVALID | Không ack như đã lưu thành công |
| Input snapshot đổi | Retry chunk cũ | Chặn hoặc lên kế hoạch mới theo version |
| Worker bị interrupt trong wait | Cancel/shutdown | Không tiếp tục attempt, giữ safe progress |
| Circuit OPEN | Dependency unhealthy | Không gửi calls không cần thiết, giữ deferred |
| HALF_OPEN có 1 probe | Dependency mới phục hồi | Không xả toàn bộ backlog ngay |
| Scale workers 5→50 | Per-worker budgets cũ | Global rate không tăng gấp mười ngoài quota |
| Retry lồng 3 tầng | Mỗi tầng 3 attempts | Có kiểm soát budget xuyên cây gọi |
| Hai worker có cùng taskKey | Lease chuyển owner | Stale epoch bị fence |
| Batch C1 lỗi, C2 commit | Commit ranges không liền nhau | Frontier không vượt qua C1 |
| Late event sau window final | Retry thành công nhưng eventTime cũ | Late side output/correction, không tự cộng vào window |
| Sink phục hồi nhưng deferred backlog lớn | Hàng triệu tasks đến hạn | Throttled drain, quota và fairness |
| Dead-letter có event lỗi | Poison message | Không bị gửi vòng lặp vô hạn vào sink |

### 18.2. Fault injection theo giai đoạn

Để kiểm chứng kết quả sau crash:

1. Crash trước khi gửi sink attempt đầu tiên.
2. Crash sau khi sink đã ghi một phần dữ liệu nhưng chưa commit transaction.
3. Crash sau COMMIT nhưng trước ACK.
4. Crash sau khi ghi retry queue nhưng trước khi xác nhận cursor nguồn.
5. Crash sau khi xác nhận cursor nhưng trước khi ghi retry queue trong một thiết kế lỗi: test phải **phát hiện nguy cơ mất event**.
6. Crash khi worker đang sleep backoff.
7. Timeout khi circuit đang HALF_OPEN.
8. Rebalance khiến task cũ và mới cùng chạy.
9. Sink có lỗi 503 liên tục rồi phục hồi.
10. Replay cùng input snapshot và kiểm tra logical results trước/sau.

### 18.3. Bất biến số lượng và tiền

Với fixture:

\[
N_{\mathrm{raw}} =
N_{\mathrm{committedNew}}+
N_{\mathrm{replay}}+
N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+
N_{\mathrm{deferred}}
=3+1+1+1+1=7.
\]

\[
N_{\mathrm{sinkCalls}}
=
N_{\mathrm{primarySinkCalls}}+
N_{\mathrm{retrySinkCalls}}
=5+3=8.
\]

\[
\mathrm{committedValueUSD}=100+50+25=175.
\]

Nếu sau đó E02 được giao thành công **một lần logic**, kết quả mục tiêu trên các payments PAID unique được xác nhận là:

\[
\mathrm{reconciledValueUSD}=175+40=215.
\]

**Không so output 175 trong mô phỏng hiện tại với oracle 215 rồi gọi đó là lỗi tính toán**: khác biệt 40 được giải thích bởi DEFERRED. Nhưng cũng **không đánh dấu báo cáo đầy đủ** khi E02 còn pending.

### 18.4. Kiểm thử hiệu năng dưới tải

Một test tải có thể dùng các pha:

| Pha | Điều khiển | Đo |
| --- | --- | --- |
| Baseline | Sink khỏe, ít lỗi | Goodput, p95, queue |
| Degradation | Giảm capacity sink, tăng 429/503 | Retry ratio, breaker, deadline |
| Sustained outage | Sink không sẵn sàng | Bounded memory, budget, source lag |
| Partial recovery | Sink phục hồi 30% capacity | HALF_OPEN probes và ramp-up |
| Full recovery | Capacity ban đầu quay lại | Thời gian drain, fairness, oldest deferred |
| Fault injection | ACK mất, worker crash, duplicate task | Không mất/double count |
| Capacity overload dài hạn | Arrival > sustainable goodput | Backpressure và admission, không tuyên bố đã xử lý đủ |

Một hệ an toàn có thể cố ý giảm throughput ngắn hạn để bảo vệ sink và tiến độ nguồn. **Điều kiện thành công không phải attempts lớn nhất**, mà là logical committed goodput, latency/SLO và tính đúng sau khi hồi phục.

## 19. Bài thực hành từ mô hình tới triển khai

### Bài 1 — Tính amplification

Cho 1.000 logical operations/giây, tỷ lệ lỗi attempt độc lập 20% và tối đa 3 attempts. Tính expected total attempts và so với sink capacity 1.100 attempts/giây.

**Đạt khi:** Nêu được 1.240 attempts/giây, tải thừa 140, và biết mô hình tỷ lệ lỗi cố định chưa mô tả feedback khi quá tải.

### Bài 2 — So sánh backoff có và không jitter

Cho 100 clients cùng nhận 503. Chọn base 200 ms, cap 3.200 ms và mô phỏng lịch retry 5 lượt. So distribution thời điểm gửi lại khi không jitter và full jitter.

**Đạt khi:** Giải thích tại sao jitter giảm peak đồng bộ nhưng không tự giảm tổng số attempts.

### Bài 3 — Chạy Java 17 fixture

Chạy RetryStormProtectionDemo với ba retry tokens. Tăng budget lên 4 rồi quan sát E02 (vẫn trả 429) có nhiều attempts hơn nhưng vẫn không được tính như COMMITTED.

**Đạt khi:** Tách outcome, attempts và logical effects; không sửa amount tổng theo số lần gọi sink.

### Bài 4 — Đổi retryable thành permanent

Sửa sink để E02 trả INVALID_SCHEMA thay vì 429. Điều chỉnh API phân loại lỗi để không thử lại với payload cũ.

**Đạt khi:** Retry count giảm, event được quarantine hoặc báo lỗi terminal đúng nghĩa, không chỉ DEFERRED vì hết tokens.

### Bài 5 — Deadline và Retry-After

Cho Retry-After=10 giây nhưng operation deadline còn 2 giây. Thiết kế nhánh DEFERRED và durable retry queue để tránh ngủ 10 giây trong request đang không còn hữu ích.

**Đạt khi:** Không tiêu thụ retry token cho attempt không thể xảy ra trước deadline; không ack nguồn khi handoff chưa bền vững.

### Bài 6 — Batch có chunk lỗi ở giữa

Cho chunk C0, C2 đã COMMITTED; C1 DEFERRED, C3 STAGED. Tính contiguous frontier và thiết kế retry plan không chạy lại mọi chunk đã hợp lệ.

**Đạt khi:** Frontier là 500, không bỏ C1 hay publish report thiếu dữ liệu.

### Bài 7 — Streaming và late event

Một event amount=20 thuộc cửa sổ W0 đến trước final nhưng sink timeout nhiều lần. Khi retry thành công sau final, thiết kế late handling/correction cùng checkpoint và idempotent output.

**Đạt khi:** Không tự cộng event hai lần và không bỏ qua chính sách event time.

### Bài 8 — Distributed budget và circuit breaker

Triển khai mô hình 20 workers chia sẻ một dependency cap, với per-worker semaphore, retry budget toàn dependency và breaker HALF_OPEN có rất ít probes. Gây outage rồi phục hồi.

**Đạt khi:** Khi scale số worker tăng, tổng retry QPS không nhân theo số worker; deferred backlog giảm có kiểm soát mà không starvation.

### Bài 9 — ACK mất sau commit

Giả lập DB ghi thành công E01 rồi client nhận timeout. Cho retry cùng idempotency key và kiểm tra unique constraint/transaction. Thử cùng ID nhưng amount khác.

**Đạt khi:** Replay giống hệt không cộng tiền thêm, conflict payload khác được phát hiện.

## 20. Checklist tránh retry storm trong DATA_PROCESSING

- [ ] Phân biệt logical operations, primary attempts, retry attempts và committed effects.
- [ ] Phân loại lỗi retryable, permanent, business rejection, cancel và unknown outcome.
- [ ] Không retry vô hạn dữ liệu lỗi schema/poison messages.
- [ ] Có max attempts cho từng operation và deadline tổng.
- [ ] Connect/read/request timeout tương thích với deadline còn lại.
- [ ] Dùng exponential backoff **có cap và jitter**.
- [ ] Tôn trọng Retry-After như mốc tối thiểu, tránh clients cùng dội tại một thời điểm.
- [ ] Có retry budget để giới hạn tổng tải tăng thêm.
- [ ] Budget áp dụng đủ rộng theo dependency, không tăng vô hạn khi scale workers.
- [ ] Có concurrency limit, bounded queues và backpressure.
- [ ] Có circuit breaker OPEN/HALF_OPEN/CLOSED, probe hạn chế và ramp-up dần.
- [ ] Không mở cùng lúc toàn bộ backlog khi dependency phục hồi.
- [ ] Có fair scheduling, quota cho primary/retry và chính sách chống starvation.
- [ ] Retry queue/deferred tasks có trạng thái, deadline, aging và storage bền vững.
- [ ] Không commit source progress qua event DEFERRED nếu handoff chưa an toàn.
- [ ] Quarantine các input sai có reason/source identity bền vững.
- [ ] Sử dụng stable eventId/taskKey/idempotency key qua mọi lần thử.
- [ ] Sink/upsert/transaction xử lý ACK mất mà không double count.
- [ ] Thay worker có lease/epoch/fencing, chặn stale writers.
- [ ] Batch retry theo chunk/range, không tự chạy lại toàn job đã commit một phần.
- [ ] Streaming checkpoint state và source positions nhất quán với sink.
- [ ] Late event, watermark, window finality và correction được xử lý theo policy.
- [ ] Không giữ transaction/lock/connection qua nhiều lần sleep retry không cần thiết.
- [ ] Cancellation/interrupt dừng thêm attempts và đóng tài nguyên đúng owner.
- [ ] Đo retry amplification, goodput, latency, backlog age, 429/503 và circuit state.
- [ ] Test outage, recovery, timeout sau commit, worker rebalance và source replay.
- [ ] Có reconciliation theo eventId và output revision, không chỉ đếm số lần xử lý.
- [ ] Khi arrival rate dài hạn vượt capacity, có capacity planning/admission thay vì kỳ vọng retry cứu hệ thống.

**Điểm cốt lõi:** Retry là công cụ phục hồi **một lỗi tạm**, nhưng retry không kiểm soát có thể biến sự cố nhỏ thành **vòng khuếch đại tắc nghẽn**. Trong DATA_PROCESSING, cần phối hợp **backoff có jitter, retry budget, deadline, circuit breaker, bounded concurrency, backpressure và retry queue bền vững**, đồng thời giữ **event identity, checkpoint, source progress và idempotent sink** để việc giảm tải không làm mất dữ liệu hay tạo double count. Một pipeline tốt không tối đa hóa số attempts; nó tối đa hóa **kết quả nghiệp vụ được commit đúng** với độ trễ, tính đầy đủ và khả năng phục hồi có thể đo và kiểm chứng.








