# Đặt thời gian chờ và hạn mức cho từng công đoạn

> **Điều tiết tải · DATA_PROCESSING** — Một pipeline dữ liệu thường đi qua nhiều công đoạn: đọc nguồn, chuẩn hóa, xác thực, lọc, làm giàu bằng phép join, gom nhóm/tổng hợp và ghi kết quả. Nếu một công đoạn đọc chậm, dịch vụ tham chiếu bị nghẽn hoặc sink ngừng phản hồi, số lượng tác vụ đang chờ có thể tăng đến mức cạn thread, kết nối, RAM và state. Cách khắc phục không phải đặt **một timeout thật lớn cho cả chương trình**. Cần thiết kế **thời gian chờ, thời gian thực thi, deadline, số việc đồng thời, kích thước hàng đợi và hạn mức tốc độ** theo từng công đoạn, đồng thời bảo đảm lỗi và retry không làm sai kết quả. Bài học thuộc module **DATA_PROCESSING**: thiết kế pipeline chuẩn hóa, lọc, biến đổi, join và tổng hợp với Java Collections/Stream API, phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **queue wait timeout**, **execution timeout**, **end-to-end deadline**, **idle timeout**, **concurrency limit**, **rate limit**, **buffer limit** và **retry budget**.
2. Xây dựng **ngân sách thời gian từ đầu tới cuối** rồi phân bổ ngưỡng chờ/thực thi cho các công đoạn mà không vô tình tạo thời gian chờ vô hạn.
3. Giải thích tại sao tăng số thread, queue hoặc timeout có thể **làm tình hình quá tải xấu hơn** nếu upstream tiếp tục gửi nhanh hơn năng lực downstream.
4. Thiết kế **bulkhead**, bounded queue, admission control, token bucket và backpressure với chính sách xử lý bản ghi bị từ chối được công bố rõ.
5. Sử dụng Java 17 để diễn đạt cấu hình giới hạn theo stage; xây dựng mô phỏng xác định cho nhiều bản ghi đến cùng lúc và đối soát các nhánh thành công/thất bại.
6. Biết giới hạn của `Future.get(timeout)`, `CompletableFuture.orTimeout(...)`, HTTP request timeout và `cancel(true)`; không đánh đồng hết thời gian chờ với việc tác vụ thật đã dừng.
7. Phối hợp timeout với **retry, idempotency, transaction, checkpoint, queue lag và circuit breaker** mà không gây retry storm hoặc cộng trùng kết quả.
8. Đặt hạn mức phù hợp cho batch, streaming, window state và hệ thống phân tán; theo dõi metric để điều chỉnh dựa trên dữ liệu thực tế.

## 2. Tình huống: một công đoạn chậm làm nghẽn cả pipeline

Xét pipeline doanh thu:

```mermaid
flowchart LR
    S["Nguồn event / file"] --> V["Parse + normalize<br/>+ validate"]
    V --> D["Dedup + filter"]
    D --> E["Enrich / join<br/>thông tin khách"]
    E --> A["Group / aggregate<br/>theo ngày + vùng"]
    A --> W["Ghi sink / công bố"]
```

Bình thường:

- Chuẩn hóa và validate mất vài mili giây mỗi bản.
- Làm giàu từ cache hoặc dịch vụ khách hàng mất hàng chục mili giây.
- Gom nhóm trong bộ nhớ mất ít thời gian.
- Ghi database hoặc broker mất vài chục mili giây.

Nhưng dịch vụ enrich có thể treo 20 giây, sink bị khóa hoặc nguồn đột ngột gửi gấp mười lần.

Nếu pipeline tạo **một thread mới cho mỗi sự kiện** và chờ enrich vô hạn, thread và connection bị chiếm. Các sự kiện sau phải xếp hàng, bộ nhớ tăng, checkpoint kéo dài; đến một ngưỡng, chính worker xử lý cũng có thể ngừng phục vụ. Timeout không được thiết kế đúng còn gây hiệu ứng dây chuyền:

```text
Downstream chậm
  → in-flight tăng
  → queue lớn, chờ lâu
  → client tự timeout
  → retry hàng loạt
  → downstream càng quá tải
  → bản ghi bị gửi lặp hoặc bị mất khả năng đối soát
```

**Mục tiêu của điều tiết tải:** giữ hệ thống trong miền tài nguyên có thể vận hành, báo lỗi rõ ràng khi không thể đáp ứng SLA và bảo toàn tính đúng dữ liệu dù phải trì hoãn, chạy lại hoặc chuyển sang cơ chế bù.

## 3. Bảy loại giới hạn không được đánh đồng

| Giới hạn | Câu hỏi trả lời | Đơn vị thường gặp | Khi vượt |
|---|---|---|---|
| **Queue wait timeout** | Được phép đợi slot xử lý bao lâu? | ms, s | Từ chối hoặc chuyển sang chờ bền vững |
| **Execution timeout** | Một lần gọi/tiến trình của stage chạy tối đa bao lâu? | ms, s | Timeout, yêu cầu dừng/hủy và giải phóng tài nguyên |
| **End-to-end deadline** | Toàn bộ sự kiện/request được phép hoàn tất trước mốc nào? | Mốc thời gian, ngân sách còn lại | Dừng các bước chưa cần thiết, báo hết deadline |
| **Max in-flight / concurrency** | Có nhiều nhất bao nhiêu việc đang thực thi trong một stage? | Số request/task | Chờ trong queue có giới hạn hoặc reject |
| **Rate limit** | Mỗi đơn vị thời gian được nhận/phát bao nhiêu việc? | records/s, requests/s | Làm chậm, giữ queue hay reject có chính sách |
| **Buffer/batch/memory limit** | Được phép giữ bao nhiêu việc/byte/state? | phần tử, byte, MiB | Backpressure, spill, chia batch, reject |
| **Retry budget** | Một bản lỗi được thử lại bao nhiêu lần trong ngân sách còn lại? | số lần, thời gian, tỷ lệ | Dừng retry, ghi lỗi và điều phối khôi phục |

Ngoài ra:

- **Connection timeout:** giới hạn thời gian thiết lập kết nối, khác thời gian thực hiện toàn bộ HTTP request.
- **Read/idle timeout:** giới hạn khoảng không có dữ liệu/tiến triển; không nhất thiết là **deadline tuyệt đối**.
- **Circuit breaker:** tạm ngừng gửi tới thành phần đang lỗi theo ngưỡng thống kê; khác rate limiter và timeout.
- **Bulkhead:** cô lập số slot/kết nối giữa các loại công việc để một thành phần chậm không hút cạn mọi tài nguyên.

Một pipeline tốt dùng **nhiều loại giới hạn phối hợp**, không thay tất cả bằng một tham số `timeoutMs` duy nhất.

### 3.1. Phân biệt timeout và deadline

- **Timeout:** ví dụ “gọi enrich được phép chạy tối đa 100 ms” tính từ một mốc xác định của lần gọi.
- **Deadline:** ví dụ “bản ghi này phải hoàn thành toàn pipeline trước mốc tuyệt đối D”.

Nếu một bản ghi đã chờ 70 ms tại công đoạn trước và deadline còn 40 ms, thì gọi enrich với timeout cố định 100 ms **không được phép kéo dài pipeline thêm 100 ms**. Ngân sách khả dụng là phần nhỏ hơn giữa timeout riêng và **thời gian còn lại tới D**.

### 3.2. Chờ slot khác với đang thực thi

Một enrich request có thể:

```text
12 ms nằm trong queue chờ slot
70 ms gọi dịch vụ thực tế
15 ms chờ ghi kết quả ở sink
20 ms ghi sink
```

Nếu chỉ đo 70 ms ở enrich, vẫn bỏ sót 47 ms chờ/ghi khác. Cần đo riêng **queue wait**, **active execution**, **end-to-end latency**, vì giải pháp tối ưu cho chúng khác nhau.

## 4. Chốt deadline đầu-cuối trước khi chọn từng timeout

Giả sử mục tiêu vận hành là xử lý một sự kiện trong **180 ms** nếu đủ tài nguyên và downstream khỏe. Đặt:

\[
D = t_{\mathrm{arrival}} + 180\ \mathrm{ms}.
\]

Khi stage bắt đầu tại `t`, ngân sách còn lại:

\[
B_{\mathrm{remaining}}=\max(0,D-t).
\]

Giới hạn thực thi khả dụng cho stage:

\[
B_{\mathrm{stage}}=
\min(B_{\mathrm{remaining}},T_{\mathrm{stage}}).
\]

Nếu `B_remaining == 0`, không bắt đầu thao tác mới dù timeout riêng của stage vẫn còn.

### 4.1. Bảng chính sách minh họa

| Công đoạn | Slot song song tối đa | Chờ queue tối đa | Chạy tối đa mỗi lần | Tài nguyên có thể nghẽn |
|---|---:|---:|---:|---|
| Validate/normalize | 2 | 10 ms | 30 ms | CPU và thread |
| Enrich/join dữ liệu khách | 2 | 35 ms | 100 ms | HTTP/DB connection |
| Group/aggregate cục bộ | 1 | 15 ms | 30 ms | CPU/state lock |
| Ghi sink | 1 | 25 ms | 75 ms | Connection, transaction, I/O |
| **Toàn bộ pipeline** | — | Bao gồm mọi hàng chờ | **Deadline 180 ms** | SLA cuối–cuối |

**Các ngưỡng riêng là trần tối đa, không phải thời gian được cấp chắc chắn**. Tổng trần thực thi 30+100+30+75 = 235 ms đã lớn hơn deadline 180 ms, chưa kể queue. Điều đó **không mâu thuẫn**: một request chỉ được tiêu phần còn lại của deadline ở mỗi stage. Trên đường xử lý thực tế, request không thể dùng tối đa mọi trần cùng lúc mà vẫn đạt deadline.

Nếu muốn một chuỗi stage **luôn** hoàn tất dưới deadline trong các giả định tài nguyên rõ ràng, phải chọn các ngân sách đảm bảo được tổng giới hạn chờ + chạy + overhead phù hợp; hệ thống thực tế thường điều chỉnh theo phân phối latency và chấp nhận fail-fast khi không còn ngân sách.

### 4.2. Đừng khởi động lại toàn bộ deadline tại mỗi stage

**Sai:**

```text
validate  → timeout 180 ms
enrich    → timeout 180 ms
aggregate → timeout 180 ms
sink      → timeout 180 ms

Tổng có thể lên tới 720 ms + thời gian chờ!
```

**Đúng về nguyên tắc:**

```text
on ingress:
    deadline = arrival + 180 ms

before every stage:
    remaining = deadline - now
    if remaining <= 0 → DEADLINE
    effectiveStageTimeout = min(configuredStageTimeout, remaining)
```

Không phải cứ chia deadline đều bốn phần là tối ưu. Stage CPU cục bộ, external join và sink có phân phối độ trễ, hậu quả lỗi và khả năng retry rất khác nhau.

### 4.3. Chọn trục đo thời gian

- Để đo **thời gian trôi trong một JVM**, `System.nanoTime()` phù hợp cho elapsed time vì không bị dùng như đồng hồ lịch.
- `Instant.now()` phù hợp cho log/metadata và các mốc lịch; đồng hồ wall-clock có thể bị điều chỉnh.
- Khi truyền deadline giữa **nhiều máy**, phải xét sai lệch đồng hồ, thời gian mạng và semantics của giao thức. Có thể truyền ngân sách còn lại cùng metadata, rồi dùng đồng hồ monotonic cục bộ để cưỡng chế.
- **Event time (`occurredAt`)** là thời gian nghiệp vụ, **không** phải đồng hồ dùng đo execution timeout.

Không lấy event time của một giao dịch tuần trước làm gốc cho timeout của worker đang chạy hôm nay.

## 5. Concurrency limit và queue wait limit: ngăn hàng chờ vô hạn

Giả sử enrich có **2 slot đồng thời**. Trong một thời điểm, 5 request đến cùng lúc:

```text
Slot 1: E01 đang chạy
Slot 2: E02 đang chạy
Queue: E03, E04, E05 đang chờ
```

Nếu số request chờ không bị giới hạn, một đợt spike có thể tích lũy hàng triệu phần tử. Ngay cả khi mỗi request cuối cùng được chạy, thời gian chờ của những request ở cuối queue có thể **vượt SLA trước khi bắt đầu xử lý**.

Cần phối hợp:

1. **Max in-flight:** số yêu cầu đang giữ tài nguyên đắt đỏ.
2. **Queue capacity:** số phần tử tối đa được chờ.
3. **Queue wait timeout:** phần tử phải vào slot trước hạn chờ.
4. **End-to-end deadline:** kể cả được nhận vào queue, request vẫn phải còn thời gian xử lý hữu ích.
5. **Rejection policy:** dữ liệu bị từ chối được đưa về đâu và có thể retry không.

**Queue wait timeout khác queue capacity.** Một queue rất dài có thể còn chỗ nhưng phần tử mới dự kiến phải đợi quá lâu; một queue rất ngắn có thể đầy dù thời gian chờ thực tế chỉ vài mili giây.

### 5.1. Little's Law để ước lượng, không phải bảo đảm SLA

Trong hệ thống tương đối ổn định, một quan hệ thường dùng là:

\[
L \approx \lambda W,
\]

trong đó `L` là số việc trung bình trong hệ thống, `λ` là throughput trung bình, `W` là thời gian lưu lại trung bình. Ví dụ tại 100 yêu cầu/giây, nếu mỗi request ở hệ thống trung bình 0,2 giây, có thể có khoảng **20 request đồng thời** đang trong hệ thống.

Đây là **ước lượng ở trạng thái ổn định** với phạm vi đo nhất quán. Nó không tự xác định p99, giới hạn hàng đợi hay mức chịu tải khi burst. Để đặt slot cần thêm latency distribution, CPU/I/O ratio, quota downstream, số connection và mức biến động tải.

### 5.2. Từ chối sớm có thể an toàn hơn chờ vô hạn

Khi downstream đã bão hòa:

- **Thời gian chờ tăng** làm request còn ít deadline khi tới lượt.
- **Số retry tăng** nếu client tưởng request đã mất.
- **Tài nguyên bị chiếm** bởi các việc đã quá hạn và không còn giá trị.
- **SLA của việc quan trọng** bị ảnh hưởng bởi việc ít quan trọng.

Vì vậy fail-fast với mã lỗi phân loại rõ có thể tốt hơn “nhận tất cả để rồi rớt hàng loạt”. Với sự kiện nghiệp vụ không được phép mất, **fail-fast không đồng nghĩa bỏ dữ liệu**: cần giữ bản gốc ở broker/queue bền vững, không ack khi chưa commit, hoặc đưa sang một luồng retry/DLQ có chính sách.

## 6. Hạn mức tốc độ và số việc đồng thời là hai cơ chế khác nhau

### 6.1. Giới hạn tốc độ (*rate limit*)

Ví dụ dịch vụ khách hàng cho phép **200 request/giây**. Dù worker có 50 slot rảnh, gửi đồng loạt 1.000 yêu cầu có thể vượt quota của dịch vụ. Rate limiter giới hạn **số lần được bắt đầu** trong một khoảng hoặc tốc độ trung bình/burst.

Các lựa chọn phổ biến:

- **Token bucket:** token được bổ sung theo tốc độ; có dung lượng bucket để cho phép burst giới hạn.
- **Leaky bucket:** điều tiết dòng ra đều hơn trong một số biến thể triển khai.
- **Fixed/sliding window counter:** đếm request trong khoảng thời gian và từ chối khi vượt hạn.
- **Adaptive limiter:** điều chỉnh theo latency, lỗi hoặc tín hiệu tải của downstream.

Rate limit cần định nghĩa **theo đối tượng nào**: một JVM, một tenant, một API key hay toàn cụm. Limit 200 req/s trên mỗi worker **không tương đương** limit 200 req/s của một dịch vụ nếu có 10 worker.

### 6.2. Giới hạn đồng thời (*bulkhead*)

Ví dụ cho tối đa **8 HTTP request enrich đang chạy**. Nó ràng buộc số request **đang sử dụng tài nguyên**, không trực tiếp giới hạn request/giây.

Nếu mỗi request tốn 20 ms, 8 slot có thể đạt throughput khác hẳn khi mỗi request tốn 2 giây. Vì vậy cần cả **rate limit** lẫn **concurrency limit** khi downstream có quota và giới hạn kết nối.

### 6.3. Giới hạn kích thước batch và bộ nhớ

Các hạn mức thường cần thêm:

- `maxRecordsPerBatch`: tránh một batch làm tràn RAM.
- `maxBytesPerBatch`: số dòng ít nhưng payload rất lớn vẫn gây áp lực bộ nhớ.
- `maxPendingFutures`: giới hạn tác vụ đang đợi kết quả.
- `maxOpenConnections`: giới hạn kết nối DB/HTTP.
- `maxStateEntries` hoặc `maxStateBytes`: giới hạn keyed/window/dedup state.
- `maxJoinMatchesPerKey` hoặc cảnh báo fan-out: tránh join 1:N biến một record thành hàng nghìn dòng.
- `maxRetries` và tổng thời gian retry: không nhân yêu cầu khi nguồn đang lỗi.

**Hạn mức nên bảo vệ tài nguyên thực sự khan hiếm**. Chỉ giới hạn số lượng event mà không tính payload bytes hoặc fan-out có thể vẫn quá tải.

## 7. Áp dụng hạn mức tại đúng ranh giới giữa các stage

Một thiết kế minh họa:

```mermaid
flowchart TB
    I["Nguồn / broker"] --> Q1{"Ingress admission<br/>rate + buffer"}
    Q1 -->|Đủ ngân sách| V["Validate/normalize<br/>2 slots, queue 10ms"]
    Q1 -->|Quá tải| R["Nack / chờ bền vững<br/>hoặc DLQ có lý do"]
    V --> D["Dedup + filter"]
    D --> Q2{"Bulkhead enrich<br/>2 slots, queue 35ms"}
    Q2 -->|Được nhận| E["Enrich/join<br/>exec ≤100ms"]
    Q2 -->|Quá giới hạn| R
    E --> A["Aggregate/state<br/>1 slot, queue 15ms"]
    A --> Q3{"Sink admission<br/>1 slot, queue 25ms"}
    Q3 -->|Đủ ngân sách| W["Sink/commit<br/>exec ≤75ms"]
    Q3 -->|Vượt hạn| R
    W --> C["Ack/checkpoint theo<br/>ngữ nghĩa commit"]
```

**Không coi các con số trên là cấu hình production khuyến nghị**. Chúng chỉ giúp hiểu cơ chế; giá trị thật phải được đo từ SLA, latency, traffic và quota của từng thành phần.

### 7.1. Khi một stage reject, hệ thống ghi nhận gì?

Ví dụ:

```text
eventId: E08
failureStage: ENRICH
failureReason: QUEUE_LIMIT
attempt: 1
sourcePosition: topic-2/partition-1/offset-390
remainingDeadlineMs: 145
retryable: true (theo chính sách)
```

Metadata phải giúp trả lời: **bản ghi có mất không**, **đã được ghi vào sink chưa**, **có thể retry mà không cộng trùng không**, và **nguyên nhân là lỗi dữ liệu hay quá tải**.

Không nên dùng một nhánh chung `catch (Exception) { return null; }` khiến cả dữ liệu sai, queue đầy, timeout và lỗi transaction đều biến thành một “dòng bị lọc”.

## 8. Retry budget: không để lỗi tạo bão lưu lượng

Một retry đơn giản có thể trông vô hại:

```text
gọi enrich lỗi → retry ngay
gọi enrich lỗi → retry ngay
gọi enrich lỗi → retry ngay
...
```

Nhưng khi 1.000 request cùng lỗi do downstream quá tải, mỗi request thử lại năm lần ngay lập tức sẽ tạo thêm lưu lượng, làm downstream khó phục hồi hơn.

Quy tắc hữu ích:

1. **Chỉ retry lỗi có khả năng tạm thời**: timeout network, 429/503 theo hợp đồng; không retry vô hạn một amount không parse được.
2. **Giới hạn số lần** và **tổng thời gian**; tính cả thời gian backoff, queue và call.
3. **Exponential backoff + jitter** để giảm đồng bộ làn sóng retry.
4. **Tôn trọng Retry-After** nếu downstream có cung cấp và còn thời gian trong deadline.
5. **Không retry nếu ngân sách còn lại không đủ** cho một lần thử có ý nghĩa.
6. **Idempotency key** hoặc sink unique constraint để request đã thực hiện nhưng client timeout không làm ghi lặp.
7. **Circuit breaker** khi lỗi tập trung, tránh mọi event đều tiếp tục gọi vào một thành phần đã tê liệt.
8. **Quản lý retry ở một tầng thống nhất** nếu có thể, tránh nhiều tầng tự retry tạo tích số request.

### 8.1. Deadline đi xuyên qua retry

```text
Deadline toàn pipeline: 180ms

Enrich attempt 1: 80ms → timeout
Backoff:          20ms
Các stage trước:  25ms

Thời gian còn lại tối đa: 180 - 80 - 20 - 25 = 55ms
```

Lần thử thứ hai **không được nhận nguyên timeout 100ms mới** nếu như vậy vượt deadline. Thậm chí còn phải dành ngân sách cho aggregate và sink. Vì vậy có thể hợp lý hơn khi trả lỗi sớm/đưa sang xử lý bền vững.

### 8.2. Cancellation không đồng nghĩa tác vụ đã dừng

Khi một `Future` bị timeout, thread xử lý hoặc request mạng bên dưới **có thể vẫn tiếp tục**:

- `Future.get(timeout)` chỉ giới hạn thời gian **thread đang chờ kết quả**.
- `future.cancel(true)` **yêu cầu** ngắt nếu tác vụ hỗ trợ interruption; không cưỡng chế dừng mọi I/O hoặc side effect.
- `CompletableFuture.orTimeout` làm future kết thúc ngoại lệ theo timeout; **không bảo đảm** RPC bên dưới bị hủy.
- Một HTTP server đã nhận yêu cầu có thể tiếp tục xử lý và commit sau khi client timeout.

Do đó phải kiểm soát tài nguyên thật tại thư viện/downstream và bảo đảm ghi **idempotent/transactional**. Hết timeout ở client không có nghĩa giao dịch ở server chắc chắn chưa xảy ra.

## 9. Java 17: mô phỏng deadline và hạn mức theo từng công đoạn

Bài thực hành dùng **đồng hồ ảo** để quan sát một pipeline có nhiều job đến cùng lúc mà **không phụ thuộc scheduler thật hoặc lệnh `Thread.sleep`**. Mô phỏng có thể tái lập được số liệu và minh họa ranh giới, nhưng **không triển khai thread pool, HTTP client, hệ thống queue hay cưỡng chế hủy I/O thật**.

Pipeline:

```text
VALIDATE (10ms mỗi bản ghi)
    → parse/normalize, filter, dedup
ENRICH (thời gian phụ thuộc từng bản)
    → join snapshot customerId → region
AGGREGATE (8ms mỗi bản)
    → chuẩn bị một đóng góp theo (ngày, vùng)
SINK (thời gian phụ thuộc từng bản)
    → chỉ khi commit thành công mới đưa vào tập included
```

Chính sách trần được dùng:

| Stage | Concurrency | Queue wait limit | Execution limit |
|---|---:|---:|---:|
| VALIDATE | 2 | 10 ms | 30 ms |
| ENRICH | 2 | 35 ms | 100 ms |
| AGGREGATE | 1 | 15 ms | 30 ms |
| SINK | 1 | 25 ms | 75 ms |
| **End-to-end** | — | Đã tính chung | **180 ms** |

Một phần tử có thể bị:

- `QUEUE_LIMIT` nếu slot sớm nhất chỉ rảnh **sau** ngưỡng đợi.
- `STAGE_TIMEOUT` nếu công việc được giả định cần nhiều thời gian hơn trần thực thi riêng.
- `DEADLINE` nếu còn quá ít thời gian để hoàn thành dù không vượt trần riêng.
- `INVALID` do dữ liệu nguồn sai, `FILTERED` do không thuộc KPI, `UNMATCHED` do thiếu tham chiếu, hoặc `DUPLICATE`.
- `COMMITTED` nếu qua đủ các bước trong ngân sách.

### 9.1. Dữ liệu mẫu

Mọi mốc `arrivalMs` là mili giây **tương đối với một đồng hồ ảo**, không phải `eventTime` của giao dịch.

| Event | arrivalMs | enrichCostMs | sinkCostMs | Ý định kiểm thử |
|---|---:|---:|---:|---|
| E01 | 0 | 40 | 20 | Thành công, Bắc |
| E02 | 0 | 40 | 20 | Thành công, Nam |
| E03 | 0 | 40 | 20 | Thành công, đợi slot enrich có giới hạn |
| E04 | 0 | **160** | 20 | ENRICH quá trần 100ms |
| E05 | 0 | 40 | 20 | VALIDATE queue vượt 10ms |
| E06 | 120 | 80 | 20 | Thành công, Nam |
| E07 | 120 | 80 | 20 | Thành công, Bắc |
| E08 | 120 | 40 | 20 | ENRICH queue vượt 35ms |
| E09 | 120 | 40 | 20 | ENRICH queue vượt 35ms |
| E10 | 300 | 40 | 20 | Amount `"bad"` → INVALID |
| E11 | 300 | 40 | 20 | CANCELLED → FILTERED |
| E12 | 300 | 40 | 20 | C99 không có khu vực → UNMATCHED |
| E13 | 300 | 40 | 20 | Replay E01 → DUPLICATE |
| E14 | 700 | 40 | **90** | SINK quá trần 75ms |
| E15 | 900 | **95** | **75** | SINK còn ít hơn 75ms trước deadline |
| E16 | 1100 | 40 | 20 | Thành công, Nam |

Đơn vị giá trị doanh thu là **VND nguyên**. Những bản thành công trong ví dụ: E01=100000 (Bắc), E02=80000 (Nam), E03=50000 (Bắc), E06=70000 (Nam), E07=30000 (Bắc), E16=120000 (Nam). Tổng hiện hành sẽ là **450000 VND**, gồm **6 sự kiện hợp lệ và đã commit**.

### 9.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.*;
import java.util.stream.Collectors;

public class StageBudgetsDemo {
    enum Decision {
        COMMITTED, INVALID, FILTERED, DUPLICATE, CONFLICT,
        UNMATCHED, QUEUE_LIMIT, STAGE_TIMEOUT, DEADLINE
    }
    enum StageCode { OK, QUEUE_LIMIT, STAGE_TIMEOUT, DEADLINE }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText,
        long arrivalMs, long enrichCostMs, long sinkCostMs
    ) {}

    record Event(
        String eventId, String orderId, String customerId,
        String status, BigDecimal amount, Instant occurredAt
    ) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal amount) {
        static Totals combine(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.amount().add(b.amount()));
        }
    }
    record Included(Event event, String region) {}
    record RowResult(Decision decision, String stage) {}
    record StageResult(StageCode code, String stage, long finishedAtMs) {}

    static final class VirtualStage {
        final String name;
        final long maxQueueWaitMs;
        final long maxExecutionMs;
        final long[] availableAtMs;

        VirtualStage(
            String name, int maxInFlight,
            long maxQueueWaitMs, long maxExecutionMs
        ) {
            if (maxInFlight <= 0 || maxQueueWaitMs < 0 ||
                    maxExecutionMs <= 0) {
                throw new IllegalArgumentException("INVALID_LIMIT");
            }
            this.name = name;
            this.maxQueueWaitMs = maxQueueWaitMs;
            this.maxExecutionMs = maxExecutionMs;
            this.availableAtMs = new long[maxInFlight];
        }

        // Mô phỏng đặt lịch theo slot rảnh sớm nhất.
        StageResult call(long readyAt, long costMs, long deadline) {
            if (costMs < 0) {
                throw new IllegalArgumentException("NEGATIVE_COST");
            }

            int slot = 0;
            for (int i = 1; i < availableAtMs.length; i++) {
                if (availableAtMs[i] < availableAtMs[slot]) {
                    slot = i;
                }
            }

            long start = Math.max(readyAt, availableAtMs[slot]);
            long queueWait = start - readyAt;

            if (queueWait > maxQueueWaitMs) {
                return new StageResult(
                    StageCode.QUEUE_LIMIT, name, readyAt);
            }
            if (start >= deadline) {
                return new StageResult(
                    StageCode.DEADLINE, name, start);
            }

            long remaining = deadline - start;
            long permittedRun = Math.min(maxExecutionMs, remaining);

            if (costMs > permittedRun) {
                // Đồng hồ ảo giả định slot được thu hồi khi hết budget.
                // Với I/O thật, cancellation có thể KHÔNG dừng task.
                availableAtMs[slot] = start + permittedRun;

                StageCode why =
                    maxExecutionMs <= remaining
                        ? StageCode.STAGE_TIMEOUT
                        : StageCode.DEADLINE;
                return new StageResult(
                    why, name, start + permittedRun);
            }

            long end = start + costMs;
            availableAtMs[slot] = end;
            return new StageResult(StageCode.OK, name, end);
        }
    }

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static Event parse(RawEvent raw) {
        String id = normalize(raw.eventId());
        String order = normalize(raw.orderId());
        String customer = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank() ||
                order == null || order.isBlank() ||
                customer == null || customer.isBlank()) {
            throw new IllegalArgumentException("MISSING_KEY");
        }
        if (!"PAID".equals(status) && !"CANCELLED".equals(status)) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(raw.amountText().strip());
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }

        Instant time;
        try {
            time = Instant.parse(raw.occurredAtText());
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_TIME", ex);
        }
        return new Event(id, order, customer, status, amount, time);
    }

    static RowResult fail(StageResult result) {
        Decision decision = switch (result.code()) {
            case QUEUE_LIMIT -> Decision.QUEUE_LIMIT;
            case STAGE_TIMEOUT -> Decision.STAGE_TIMEOUT;
            case DEADLINE -> Decision.DEADLINE;
            case OK -> throw new IllegalArgumentException(
                "NOT_A_FAILURE");
        };
        return new RowResult(decision, result.stage());
    }

    static final class Pipeline {
        private static final long E2E_BUDGET_MS = 180L;

        private final VirtualStage validate =
            new VirtualStage("VALIDATE", 2, 10L, 30L);
        private final VirtualStage enrich =
            new VirtualStage("ENRICH", 2, 35L, 100L);
        private final VirtualStage aggregate =
            new VirtualStage("AGGREGATE", 1, 15L, 30L);
        private final VirtualStage sink =
            new VirtualStage("SINK", 1, 25L, 75L);

        private final Map<String, String> regions =
            Map.of("C01", "Bắc", "C02", "Nam");

        // "Đã commit" khác "đã thử đọc": thất bại có thể retry.
        private final Map<String, Event> committedByEvent =
            new HashMap<>();
        private final List<Included> included = new ArrayList<>();

        RowResult process(RawEvent raw) {
            long deadline = Math.addExact(
                raw.arrivalMs(), E2E_BUDGET_MS);

            StageResult checked = validate.call(
                raw.arrivalMs(), 10L, deadline);
            if (checked.code() != StageCode.OK) {
                return fail(checked);
            }

            Event event;
            try {
                event = parse(raw);
            } catch (IllegalArgumentException ex) {
                return new RowResult(
                    Decision.INVALID, "PARSE");
            }

            if (!"PAID".equals(event.status())) {
                return new RowResult(
                    Decision.FILTERED, "BUSINESS_FILTER");
            }

            Event previous = committedByEvent.get(event.eventId());
            if (previous != null) {
                return new RowResult(
                    previous.equals(event)
                        ? Decision.DUPLICATE : Decision.CONFLICT,
                    "DEDUP");
            }

            StageResult joined = enrich.call(
                checked.finishedAtMs(), raw.enrichCostMs(),
                deadline);
            if (joined.code() != StageCode.OK) {
                return fail(joined);
            }

            String region = regions.get(event.customerId());
            if (region == null) {
                return new RowResult(
                    Decision.UNMATCHED, "REFERENCE_JOIN");
            }

            StageResult calculated = aggregate.call(
                joined.finishedAtMs(), 8L, deadline);
            if (calculated.code() != StageCode.OK) {
                return fail(calculated);
            }

            StageResult written = sink.call(
                calculated.finishedAtMs(),
                raw.sinkCostMs(), deadline);
            if (written.code() != StageCode.OK) {
                return fail(written);
            }

            // Trong demo chỉ thêm vào state khi SINK thành công.
            // Production cần transaction / outbox / idempotent sink.
            committedByEvent.put(event.eventId(), event);
            included.add(new Included(event, region));
            return new RowResult(Decision.COMMITTED, "SINK");
        }

        Map<GroupKey, Totals> report() {
            ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
            return included.stream().collect(Collectors.toMap(
                row -> new GroupKey(
                    row.event().occurredAt()
                        .atZone(zone).toLocalDate(),
                    row.region()),
                row -> new Totals(
                    1L, row.event().amount()),
                Totals::combine,
                TreeMapByKey::newMap
            ));
        }

        int committedCount() {
            return committedByEvent.size();
        }
    }

    static final class TreeMapByKey {
        static Map<GroupKey, Totals> newMap() {
            return new TreeMap<>(
                Comparator.comparing(GroupKey::day)
                    .thenComparing(GroupKey::region));
        }
    }

    static RawEvent row(
        String id, String order, String customer,
        String status, String amount, long arrival,
        long enrichMs, long sinkMs
    ) {
        return new RawEvent(
            id, order, customer, status, amount,
            "2026-11-01T09:00:00Z", arrival, enrichMs, sinkMs);
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                0, 40, 20),
            row("E02", "O102", "C02", "PAID", "80000",
                0, 40, 20),
            row("E03", "O103", "C01", "PAID", "50000",
                0, 40, 20),
            row("E04", "O104", "C02", "PAID", "150000",
                0, 160, 20),
            row("E05", "O105", "C01", "PAID", "20000",
                0, 40, 20),

            row("E06", "O106", "C02", "PAID", "70000",
                120, 80, 20),
            row("E07", "O107", "C01", "PAID", "30000",
                120, 80, 20),
            row("E08", "O108", "C01", "PAID", "25000",
                120, 40, 20),
            row("E09", "O109", "C02", "PAID", "15000",
                120, 40, 20),

            row("E10", "O110", "C01", "PAID", "bad",
                300, 40, 20),
            row("E11", "O111", "C02", "CANCELLED", "60000",
                300, 40, 20),
            row("E12", "O112", "C99", "PAID", "40000",
                300, 40, 20),
            row(" e01 ", "O101", "C01", " paid ", "100000",
                300, 40, 20),

            row("E14", "O114", "C01", "PAID", "45000",
                700, 40, 90),
            row("E15", "O115", "C02", "PAID", "65000",
                900, 95, 75),
            row("E16", "O116", "C02", "PAID", "120000",
                1100, 40, 20)
        );

        Pipeline pipeline = new Pipeline();
        EnumMap<Decision, Long> counts =
            new EnumMap<>(Decision.class);
        for (Decision d : Decision.values()) {
            counts.put(d, 0L);
        }

        Map<String, Long> stageFailures = new TreeMap<>();
        for (RawEvent raw : input) {
            RowResult result = pipeline.process(raw);
            counts.merge(result.decision(), 1L, Long::sum);
            if (result.decision() == Decision.QUEUE_LIMIT ||
                    result.decision() == Decision.STAGE_TIMEOUT ||
                    result.decision() == Decision.DEADLINE) {
                String key = result.decision() + "@"
                    + result.stage();
                stageFailures.merge(key, 1L, Long::sum);
            }
        }

        Map<GroupKey, Totals> report = pipeline.report();
        long reportCount = report.values().stream()
            .mapToLong(Totals::count)
            .sum();
        BigDecimal reportRevenue = report.values().stream()
            .map(Totals::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "input=%d committed=%d invalid=%d filtered=%d " +
            "duplicate=%d conflict=%d unmatched=%d " +
            "queueLimit=%d stageTimeout=%d deadline=%d%n",
            input.size(), counts.get(Decision.COMMITTED),
            counts.get(Decision.INVALID),
            counts.get(Decision.FILTERED),
            counts.get(Decision.DUPLICATE),
            counts.get(Decision.CONFLICT),
            counts.get(Decision.UNMATCHED),
            counts.get(Decision.QUEUE_LIMIT),
            counts.get(Decision.STAGE_TIMEOUT),
            counts.get(Decision.DEADLINE));

        stageFailures.forEach((reason, count) ->
            System.out.println(reason + "=" + count));

        report.forEach((key, totals) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                key.day(), key.region(), totals.count(),
                totals.amount().toPlainString()));

        System.out.printf(
            "reportCount=%d reportRevenue=%s " +
            "committedIds=%d%n",
            reportCount, reportRevenue.toPlainString(),
            pipeline.committedCount());

        long explained = counts.values().stream()
            .mapToLong(Long::longValue).sum();
        if (explained != input.size() ||
                reportCount != counts.get(Decision.COMMITTED) ||
                reportRevenue.compareTo(
                    new BigDecimal("450000")) != 0) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }
    }
}
```

### 9.3. Kết quả kỳ vọng

```text
input=16 committed=6 invalid=1 filtered=1 duplicate=1 conflict=0 unmatched=1 queueLimit=3 stageTimeout=2 deadline=1
DEADLINE@SINK=1
QUEUE_LIMIT@ENRICH=2
QUEUE_LIMIT@VALIDATE=1
STAGE_TIMEOUT@ENRICH=1
STAGE_TIMEOUT@SINK=1
2026-11-01 | Bắc | count=3 | revenue=180000
2026-11-01 | Nam | count=3 | revenue=270000
reportCount=6 reportRevenue=450000 committedIds=6
```

### 9.4. Giải thích từng nhánh kết quả

- **E01, E02, E03:** ba sự kiện đầu vào có thể qua validation, enrich, aggregate và sink. E03 phải đợi một slot enrich nhưng vẫn trong queue wait limit.
- **E04:** việc enrich cần 160 ms, vượt trần 100 ms → `STAGE_TIMEOUT@ENRICH`.
- **E05:** năm sự kiện đến tại thời gian ảo 0 với chỉ hai slot validate; khi tới E05, slot sớm nhất cần chờ hơn 10 ms → `QUEUE_LIMIT@VALIDATE`.
- **E06, E07:** đến ở mốc 120 ms, đi qua enrich với thời gian chạy 80 ms và vẫn còn đủ deadline để commit.
- **E08, E09:** còn phải đợi slot enrich trên 35 ms → `QUEUE_LIMIT@ENRICH`.
- **E10:** amount sai → `INVALID`, không gọi enrich.
- **E11:** `CANCELLED` hợp lệ nhưng KPI chỉ tính `PAID` → `FILTERED`.
- **E12:** enrich hoàn thành nhưng không có customer C99 trong snapshot → `UNMATCHED`.
- **E13:** bản gửi lại của E01, khác cách viết ID/status nhưng cùng payload chuẩn hóa → `DUPLICATE`, không ghi sink lần hai.
- **E14:** sink cần 90 ms, vượt trần riêng 75 ms → `STAGE_TIMEOUT@SINK`.
- **E15:** enrich 95 ms vẫn trong trần 100 ms, nhưng sau validate + aggregate, sink chỉ còn 67 ms tới deadline; yêu cầu 75 ms → `DEADLINE@SINK`.
- **E16:** sự kiện đến sau khi tải đã giảm, xử lý thành công.

**Cần lưu ý:** mô phỏng trả slot lại ở thời điểm ngân sách cho phép hết hạn. Trong hệ thống thật, một lời gọi I/O không phản hồi ngắt có thể **vẫn giữ connection hoặc thread sau khi caller timeout**. Vì vậy không được dùng kết quả mô phỏng để khẳng định cancellation hay throughput thật.

### 9.5. Đối soát đầu vào và doanh thu

```text
16 input
 = 6 committed
 + 1 invalid
 + 1 filtered
 + 1 duplicate
 + 0 conflict
 + 1 unmatched
 + 3 queue limit
 + 2 stage timeout
 + 1 deadline

QUEUE_LIMIT = 1 VALIDATE + 2 ENRICH = 3
STAGE_TIMEOUT = 1 ENRICH + 1 SINK = 2

Bắc:
 E01 100000 + E03 50000 + E07 30000
 = 180000 (3 event)

Nam:
 E02 80000 + E06 70000 + E16 120000
 = 270000 (3 event)

SUM(report.count) = 3+3 = 6
SUM(report.revenue) = 180000+270000 = 450000 VND
```

**Đây là đối soát trong mô hình:** chỉ các bản đã qua SINK thành công được đưa vào tập `included`. Production phải dùng transaction/outbox và ràng buộc idempotency bền vững; không thể đơn giản coi “client không nhận lỗi” là bằng chứng chắc chắn một commit độc nhất đã xảy ra.

### 9.6. Giới hạn của ví dụ cần nhớ

1. `VirtualStage` chỉ dùng **slot time ảo** và giả định tổng thời gian xử lý mỗi stage đã biết. Nó không tạo queue thật, không đo latency thực và không mô phỏng scheduler đa máy.
2. Input được xếp theo `arrivalMs` và theo thứ tự trong `List`; mô hình không có reorder/partition concurrency thực tế.
3. Queue limit minh họa **admission theo slot rảnh dự kiến** chứ không phải tác vụ chờ thật trong queue có điều khiển timer.
4. State trong `Pipeline` sống trong RAM; không có checkpoint, source offset, TTL hoặc recovery.
5. Dedup theo `committedByEvent` chỉ lưu các sự kiện đã “commit” trong giả lập. Nếu bản chưa commit retry, nó có thể được xử lý lại. Hệ thống thật cần journal/transaction để phát hiện **cùng eventId nhưng payload khác** xuyên các lần thử, kể cả khi lần trước chưa công bố.
6. Mô phỏng không tính retry, DLQ, circuit breaker hay token bucket. Đó là các cơ chế bổ sung phải thiết kế ở production.
7. `aggregate` trong ví dụ dùng chi phí CPU ảo, còn phép `Collectors.toMap` được thực hiện sau mô phỏng; mục đích là kiểm tra các bản được phép đóng góp và phép tổng hợp theo nhóm, không mô tả thời điểm database thực sự tính tổng.
8. Ngày báo cáo lấy từ **event time** theo `Asia/Ho_Chi_Minh`; deadline được đo từ **thời điểm nhận vào pipeline**, không phải event time. Hai trục thời gian này không được đánh đồng.
9. Nếu nguồn phát **nhiều phiên bản của cùng đơn**, cần xử lý business version và retraction; ví dụ chỉ có các thanh toán độc lập, không phải sổ cái tài chính đầy đủ.
10. Mã trình bày về logic trong phạm vi STEP 4; việc compile, chạy tải thực và QA chuyên môn thuộc các bước kiểm chứng sau.

## 10. Java 17 trong production: timeout thật và bounded executor

Ví dụ mô phỏng không thay thế cấu hình thực. Dưới đây là các mẫu API để biết **đặt giới hạn ở đâu**.

### 10.1. Bounded thread pool với chính sách từ chối rõ

```java
import java.util.concurrent.*;

ThreadPoolExecutor enrichExecutor = new ThreadPoolExecutor(
    4,                        // corePoolSize
    4,                        // maximumPoolSize
    30L, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(100),  // queue có giới hạn
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    enrichExecutor.execute(() -> {
        // Gọi enrich có timeout và idempotency policy riêng.
    });
} catch (RejectedExecutionException rejected) {
    // Ghi ENRICH_QUEUE_FULL, không ack event nếu chưa commit.
}
```

Mẫu này đặt **số worker** và **số phần tử chờ tối đa**, nhưng **chưa tự áp dụng queue wait timeout**. Muốn một task bị từ chối khi đã chờ hơn 35 ms, cần lưu mốc enqueue, kiểm tra trước khi chạy hoặc dùng semaphore/admission controller phù hợp.

Một task có thể bị loại vì queue đầy **ngay lúc submit** mà không hề chờ 35 ms. Đây là hai điều kiện khác nhau.

### 10.2. `Future.get(timeout)` chỉ giới hạn thời gian chờ caller

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
Future<Customer> future = pool.submit(
    () -> customerClient.fetch(customerId));

try {
    Customer customer = future.get(
        100, TimeUnit.MILLISECONDS);
    useCustomer(customer);
} catch (TimeoutException timeout) {
    future.cancel(true);  // yêu cầu ngắt, không bảo đảm đã dừng
    // Chuyển về timeout/circuit-breaker/retry path.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    future.cancel(true);
    // Dừng luồng điều phối theo chính sách.
} catch (ExecutionException failed) {
    // Phân loại lỗi của call thật (cần xem failed.getCause()).
}
```

Đoạn mã là **mẫu minh họa** giả định `Customer`, `customerClient`, `customerId` và `useCustomer` đã được định nghĩa. Nó không phải chương trình độc lập.

Quan trọng: nếu task chờ trong queue 90 ms rồi chạy 10 ms, `future.get(100ms)` có thể timeout theo thời điểm caller bắt đầu chờ; bản thân code bên trong không biết deadline còn bao nhiêu. Muốn giới hạn **thời gian từ enqueue và active execution riêng**, phải thiết kế hai mốc/kiểm tra khác nhau.

### 10.3. `CompletableFuture.orTimeout` không tự hủy RPC

```java
CompletableFuture<Customer> fetch = fetchCustomerAsync(customerId);

CompletableFuture<Customer> bounded = fetch.orTimeout(
    100, TimeUnit.MILLISECONDS
);
```

`orTimeout` hoàn tất future bằng lỗi timeout nếu chưa có kết quả, nhưng **không bảo đảm một cuộc gọi mạng ở dưới được hủy và giải phóng tài nguyên**. Cần kiểm tra API HTTP/DB client, cancellation token, interrupt support và các giới hạn connection/request tương ứng.

### 10.4. Timeout của Java HTTP Client

```java
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://example.invalid/customers/C01"))
    .timeout(Duration.ofMillis(800))
    .GET()
    .build();
```

- `connectTimeout` giới hạn **quá trình thiết lập kết nối mới** theo semantics của client; không phải trần toàn bộ request.
- `HttpRequest.timeout` là **timeout riêng của request**; không thay cho deadline toàn pipeline.
- Hai con số 300/800 ms là **minh họa API**, không liên quan cấu hình deadline 180 ms của mô phỏng.
- Trong hệ thống thực, hãy tính `min(requestTimeoutConfig,remainingDeadline)` và xét lại toàn bộ bước trước/sau. Kết nối tái sử dụng hoặc một request có nhiều giai đoạn có thể có semantics timeout cụ thể, cần đọc tài liệu phiên bản client đang dùng.

`example.invalid` là tên miền minh họa, **không phải endpoint thực được yêu cầu gọi**.

### 10.5. Bulkhead dùng `Semaphore`

```java
import java.util.concurrent.*;

Semaphore externalSlots = new Semaphore(8);

boolean admitted = externalSlots.tryAcquire(
    20, TimeUnit.MILLISECONDS);
if (!admitted) {
    // ENRICH_SLOT_WAIT_TIMEOUT
} else {
    try {
        // Gọi external client với execution timeout riêng
        // và ngân sách deadline còn lại.
    } finally {
        externalSlots.release();
    }
}
```

`Semaphore` có thể giới hạn **số lời gọi đồng thời**, nhưng phải bảo đảm permit gắn với **thời gian thực sự tài nguyên đang được sử dụng**. Nếu trả permit ngay khi caller timeout trong khi RPC vẫn đang chạy dưới nền, số RPC thực tế có thể vượt hạn mức. Giới hạn cần được đặt tại đúng tầng sở hữu tài nguyên hoặc chờ cancellation/cleanup hoàn tất.

## 11. Điều tiết tải giữa batch, micro-batch và streaming

### 11.1. Batch hữu hạn: điều phối số phần việc

Batch có manifest gồm nhiều file, có thể đặt:

```text
maxFilesInFlight = 8
maxRecordsPerChunk = 10000
maxBytesPerChunk = 16 MiB
maxRetriesPerPartition = 3
stageTimeouts = ...
runDeadline = ...
```

Các số chỉ minh họa. Nếu một partition quá lớn, có thể chia chunk hoặc spill xuống disk; phải giữ ranh giới, eventId và source snapshot để retry không đọc thêm hoặc bỏ file.

Khi task hết deadline:

- Không tuyên bố lô **COMPLETED** chỉ vì các worker khác thành công.
- Lưu `partitionId`, attempt, lý do và source position.
- Chạy lại đúng phạm vi theo manifest; không tự nhân kết quả partial.
- Chỉ publish khi đủ các partition theo hợp đồng và đối soát.

Một batch có thể xử lý rất lâu, nên **run deadline** khác với deadline một record hoặc một HTTP call. Không nên dùng cùng con số 180 ms cho mọi cấp độ.

### 11.2. Micro-batch: đợt nào cũng có quota nhưng state tiếp diễn

Micro-batch là nhiều đoạn dữ liệu hữu hạn liên tục nối tiếp. Cần giới hạn:

- Kích thước input mỗi đợt và thời gian thực thi.
- Số partition/task được chạy đồng thời.
- Thời gian xử lý cho phép trước khi đợt kế tiếp tới.
- State/store, checkpoint và sink commit xuyên các đợt.
- Số event đang chờ tiếp nhận sau khi một micro-batch lỗi.

Không được để **timeout của một micro-batch** làm mất offset hoặc khiến phần aggregate đã commit bị cộng lại khi retry. Với sự kiện update/cancel, chỉ cộng partial mới không đủ; phải biết đóng góp cũ.

### 11.3. Streaming: backpressure tới nguồn có thể quan trọng hơn timeout

Trong streaming, nguồn tiếp tục phát sự kiện ngay cả khi worker chậm. Nếu tốc độ đến là `5000 event/s` và xử lý được `3000 event/s` trong 10 phút, backlog lý tưởng hóa tăng:

\[
(5000-3000)\times600=1\,200\,000\ \text{event}.
\]

Nếu mọi event có payload trung bình 1 KiB, riêng phần **payload thô** của backlog là khoảng 1,2 GB theo đơn vị thập phân, chưa kể metadata/overhead/retries. Đây là ước lượng, không phải dung lượng bộ nhớ chính xác; lưu thực tế phụ thuộc nén, cấu trúc queue và storage.

Chiến lược thường là để nguồn/broker giữ thông điệp bền vững, consumer giảm tốc/pause poll theo API, hạn chế in-flight, tối ưu/state spill hoặc tăng tài nguyên khi có thể. Nếu retention broker nhỏ hơn thời gian cần bắt kịp, sự kiện có thể bị mất trước khi consumer kịp đọc; phải giám sát **lag so với retention**.

### 11.4. Dữ liệu đến muộn và window state

Timeout xử lý **không phải** watermark. Nếu event time là `09:02` nhưng worker xử lý lúc `09:20` vì queue backlog, event thuộc cửa sổ event time `[09:00,09:05)`. Việc nó có được cộng vào kết quả đã phát hay không phụ thuộc watermark, allowed lateness và chính sách correction, **không** chỉ vì nó đã chờ trong queue 18 phút.

Một pipeline có thể xử lý sự kiện late bằng:

- Upsert/retraction kết quả đã công bố nếu còn state và hợp đồng cho phép.
- Side output để backfill.
- Chạy lại generation lịch sử từ raw event log/snapshot.
- Bút toán điều chỉnh kỳ sau theo nghiệp vụ.

Đừng lấy processing time thay event time để “né” sự kiện muộn do backlog.

## 12. Đặc biệt với join và group state

### 12.1. Join với dịch vụ ngoài

Mỗi event cần tra `customerId → region`. Nếu dịch vụ tham chiếu chậm:

- **Cache** có thể giảm request, nhưng phải version hóa/TTL theo hợp đồng tham chiếu.
- **Bulkhead và request rate limit** bảo vệ cả upstream/downstream.
- **Circuit breaker** tránh gọi liên tục khi dịch vụ đã lỗi.
- **Timeout** kiểm soát mỗi lần gọi.
- **Fallback** chỉ hợp lệ khi không làm sai ngữ nghĩa. Ví dụ gán mọi khách không tra được thành “Bắc” để giữ throughput là sai.

Một cache fallback có thể tạo dữ liệu **STALE_REFERENCE**. Nếu KPI yêu cầu reference snapshot chính xác, phải cách ly hoặc chạy bù theo đúng version, không im lặng chấp nhận dữ liệu cũ.

### 12.2. Stream–stream join

Khi join hai luồng, một phía có thể đến trước và phải chờ phía kia:

```text
OrderCreated(O1, eventTime=09:00)
PaymentCaptured(O1, eventTime=09:03)
```

Ở đây có ít nhất hai loại giới hạn:

1. **Thời gian chờ đáp ứng theo event time** của nghiệp vụ, ví dụ thanh toán trong vòng 10 phút sau tạo đơn.
2. **Thời gian giữ state/timer** để đợi sự kiện đối ứng đến, bao gồm late policy.

Không nhầm “timeout HTTP 100 ms” với “join window 10 phút”. Việc dọn state join quá sớm có thể khiến payment hợp lệ trở thành unmatched dù hệ thống không còn overload.

### 12.3. Group/aggregation state

Một phép tổng hợp `SUM`/`COUNT` có thể giữ state gọn theo `(windowStart,region)`. Nhưng nếu có hàng triệu khóa hoặc `COUNT DISTINCT` chính xác, state có thể tăng mạnh.

Cần hạn mức theo:

- Cardinality khóa và số cửa sổ đang mở.
- Bộ nhớ/storage của state backend.
- TTL phù hợp allowed lateness, source replay và yêu cầu correction.
- Kích thước/checkpoint duration.
- Phân vùng key bị nóng (*hot key*) và mức contention.

**Cắt state khi vượt quota** có thể làm sai kết quả nếu mất dữ liệu cần thiết. Giải pháp không được chỉ là evict ngẫu nhiên; cần spill/scale/side output/rebuild hoặc chọn phép xấp xỉ có hợp đồng độ sai số.

## 13. Phân tán: quota toàn cụm và quota từng worker

Giả sử dịch vụ enrich chỉ cho phép tổng cộng **200 request/giây**, còn cụm có **10 worker**. Nếu mỗi worker tự thiết lập `rateLimit=200/s`, lý thuyết tổng lưu lượng có thể lên tới **2000/s** và vượt quota thật.

Một số lựa chọn:

- **Quota tập trung/phân tán:** dùng coordinator/token service với chính sách nhất quán và failover.
- **Phân bổ quota theo partition/tenant:** mỗi worker có phần quota và điều chỉnh khi rescale.
- **Adaptive concurrency:** điều chỉnh dựa trên latency/lỗi từ downstream, có ngưỡng an toàn.
- **Centralized bulkhead** nếu tài nguyên chung không thể kiểm soát tại từng process.

Đổi số worker mà không cập nhật quota có thể gây quá tải dù mỗi worker “tuân thủ cấu hình của mình”.

### 13.1. Deadline xuyên RPC và clock skew

Nếu gửi một deadline tuyệt đối giữa hai máy:

```text
Worker A: đồng hồ đi trước 200ms
Worker B: đồng hồ đi sau 300ms
```

thì hai máy có thể tính **ngân sách còn lại khác nhau** cho cùng timestamp. Cần đồng bộ clock, sử dụng cơ chế truyền deadline do giao thức hỗ trợ, giảm ngân sách bằng thời gian vận chuyển/overhead và ràng buộc local monotonic elapsed time. Không coi đồng hồ của mọi máy là hoàn toàn giống nhau.

### 13.2. Hủy một công đoạn có thể chưa hủy các side effect

Ví dụ request ghi sink timeout ở client nhưng database **đã commit**. Retry từ worker khác có thể nhân doanh thu nếu viết dạng `INSERT` không có khóa duy nhất. Cần:

- `eventId`/`mutationId` ổn định.
- Unique key/conditional upsert, transaction hoặc outbox.
- Changelog/aggregate delta được áp dụng idempotent.
- Cơ chế fencing theo worker epoch khi thay chủ sở hữu state.
- Kiểm tra trạng thái commit khi retry, thay vì suy “timeout nghĩa là chưa ghi”.

### 13.3. Thứ tự xử lý và giới hạn in-flight theo key

Nếu cùng `orderId` có version 1, 2, 3, xử lý song song có thể hoàn thành **v3 trước v1**. Nếu sink chỉ dùng last-write-wins theo **thời điểm hoàn thành**, state bị lùi phiên bản.

Cần kiểm tra business version/sequence tại sink hoặc phân vùng tuần tự theo `orderId`, không coi timeout/thứ tự worker hoàn thành là thứ tự nghiệp vụ.

## 14. Bộ metric để chọn timeout và hạn mức

### 14.1. Theo công đoạn

| Metric | Mục đích |
|---|---|
| `stage_active_tasks` | Số công việc đang giữ slot |
| `stage_queue_depth` | Độ sâu queue |
| `stage_queue_wait_ms_p50/p95/p99` | Xem worker chậm do chờ hay chạy |
| `stage_execution_ms_p50/p95/p99` | Phân phối thời gian thực thi |
| `stage_admission_rejected_total{reason}` | Phân biệt queue full, wait limit, rate limit, deadline |
| `stage_timeout_total{stage}` | Tìm stage gây mất SLA |
| `stage_inflight_limit_usage` | Mức dùng slot so với trần |
| `stage_rate_limited_total` | Tốc độ bị throttling |
| `stage_retry_total` | Phát hiện retry storm |
| `stage_cancellation_pending` | Task chưa dừng dù caller timeout |
| `stage_open_connections` | Theo dõi tài nguyên thực ở HTTP/DB client |
| `stage_state_bytes` | Bộ nhớ/đĩa của state |
| `sink_commit_conflict_total` | Tình huống commit cạnh tranh/version |
| `event_end_to_end_ms_p99` | Đánh giá SLA toàn pipeline |

Không gộp tất cả lỗi vào `timeout_total`: **queue reject**, **stage timeout**, **deadline**, **invalid data** và **missing reference** cần nguyên nhân khác nhau.

### 14.2. Theo nguồn và kết quả

- `source_input_total`, `committed_total`, `invalid_total`, `filtered_total`, `duplicate_total`, `unmatched_total`.
- `retry_pending_total` và số phần tử DLQ/quarantine.
- `consumer_lag` và thời gian còn lại trước khi dữ liệu vượt broker retention.
- `watermark_lag`, `late_accepted_total`, `too_late_total`.
- `checkpoint_duration_ms`, `checkpoint_failures_total`.
- `aggregate_count` và `aggregate_amount` theo `(metric,window,region)`.
- `result_generation` và `sink_result_version` để phát hiện output cũ ghi đè.

Giám sát theo **tenant/partition/stage**, nhưng tránh dùng eventId làm nhãn metric cardinality cao. EventId nên nằm trong log/trace có giới hạn lưu và quy định bảo mật, không trở thành label Prometheus cho hàng triệu chuỗi.

### 14.3. Chọn tham số dựa trên đo đạc, không chỉ p99

Giả sử enrich p99 là 90 ms, đặt timeout 90 ms **không chắc** cho tỷ lệ thành công 99% nếu queue wait chưa được tính, có retries, latency thay đổi theo traffic hoặc SLA cuối-cuối nhỏ hơn.

Một vòng điều chỉnh có thể là:

1. Đo phân phối **queue wait** và **execution time** của từng stage.
2. Xác định SLA toàn pipeline, độ ưu tiên, quota downstream và khả năng retry.
3. Chọn trần time, slot, queue và rate tương thích **ngân sách toàn cục**.
4. Load test với burst, latency tail, lỗi mạng và sink chậm.
5. Kiểm tra không mất event và không nhân bản kết quả khi timeout/retry.
6. Quan sát tỷ lệ reject, p95/p99, consumer lag, checkpoint, state và chi phí.
7. Điều chỉnh bằng canary hoặc rollout có rollback, thay vì tăng tất cả timeout đồng loạt.

## 15. Kiểm thử bắt buộc trước vận hành

| Kịch bản | Cách tạo | Điều cần xác nhận |
|---|---|---|
| Queue đầy | Gửi burst lớn hơn slot + queue | Reject/backpressure có lý do, không OOM |
| Chờ slot quá lâu | Giữ tất cả slot bận | `QUEUE_LIMIT` được phân loại riêng |
| Stage timeout | Downstream chậm vượt trần stage | Dừng chờ và có cleanup/cancellation hợp lệ |
| E2E deadline | Nhiều stage gần giới hạn nhưng tổng vượt deadline | Không chạy stage còn lại vượt thời hạn |
| Client timeout nhưng server commit | Bỏ phản hồi ACK sau commit | Retry không ghi cùng mutation hai lần |
| Retry storm | Cho downstream đồng loạt 503/429 | Backoff, jitter, retry budget và circuit breaker |
| Cancel không dừng I/O | Dùng request không hỗ trợ interrupt | Permit/connection không bị phát vượt quota |
| Rate limit nhiều worker | Thay số worker/partition | Tổng request/s không vượt quota cụm |
| Invalid payload | Amount/time sai | Reject dữ liệu, không gửi retry như lỗi tạm thời |
| Duplicate/replay | Cùng eventId/payload đến lại | Không cộng trùng |
| Conflict cùng ID | Cùng ID khác payload | Chặn/cách ly, không chọn ngẫu nhiên |
| Join chưa có tham chiếu | C99 chưa tồn tại | Không gán vùng bừa, ghi unmatched |
| Sink chậm | Giảm database throughput | Backpressure lan truyền, không bỏ event âm thầm |
| Crash sau side effect | Kill worker ở điểm gần commit | Khôi phục offset/state/sink nhất quán |
| Late event sau watermark | Gửi event time cũ sau delay | Chính sách late/correction rõ |
| State TTL đã hết | Replay sự kiện rất cũ | Chống trùng/correction theo hợp đồng |
| Batch retry | Partition đã commit partial được chạy lại | Coordinator chỉ nhận một partial hợp lệ |
| Scaling | Tăng/giảm worker | Không nhân quota và không sai thứ tự key |
| Hot key | Phần lớn dữ liệu vào một order/region | Phát hiện skew, state/latency không vượt giới hạn |
| Performance regression | Tăng payload size, join fan-out | Quota theo byte/state vẫn bảo vệ hệ thống |

### 15.1. Đối soát dữ liệu khi có reject/timeout

Với ví dụ Java:

```text
input = committed
      + invalid + filtered + duplicate + conflict + unmatched
      + queueLimit + stageTimeout + deadline

16 = 6 + 1 + 1 + 1 + 0 + 1 + 3 + 2 + 1

SUM(report.count) = 6
SUM(report.revenue) = 450000
```

**Đừng gộp “không được commit vì timeout” vào số bản đã lọc nghiệp vụ.** Với nguồn bền vững, các bản lỗi hạ tầng thường vẫn đang **chờ xử lý lại**. Đối soát lâu dài cần thêm:

```text
sourceSeen
 = committed + permanentlyRejected + pendingRetry
   + deferred + otherMutuallyExclusiveOutcomes
```

Các tập phải được định nghĩa và loại trừ nhau; metric `lateAccepted` hoặc `retried` thường là **nhãn/tập con** của một nhánh, không tự cộng thêm vào số bản gốc.

## 16. Những sai lầm thường gặp

1. **“Timeout 10 giây cho mọi stage là an toàn.”** Tổng thời gian có thể vượt SLA nhiều lần.
2. **“Timeout của future chắc chắn đã dừng task.”** I/O hoặc server có thể vẫn chạy/commit.
3. **“Queue càng lớn càng tốt.”** Queue lớn có thể làm latency, RAM và retry tăng.
4. **“Tăng thread sẽ giải quyết downstream chậm.”** Có thể vượt connection pool và quota API.
5. **“Rate limit 200/s mỗi worker nghĩa là cụm có 200/s.”** Tổng quota bị nhân theo worker.
6. **“Chờ queue và chạy stage là một timeout.”** Không biết nghẽn ở đâu, khó điều chỉnh.
7. **“Chỉ cần retry khi timeout.”** Retry lặp tức thì có thể tạo bão tải.
8. **“Bản timeout chắc chắn chưa ghi database.”** Side effect có thể đã commit.
9. **“Giảm số event bằng cách bỏ bản cũ theo event time.”** Có thể làm sai báo cáo lịch sử.
10. **“Khi HTTP enrich lỗi cứ trả region mặc định.”** Fallback có thể làm sai phân nhóm.
11. **“Dedup ở RAM đủ chống replay sau restart.”** State không bền vững có thể bị mất.
12. **“Chỉ hạn mức số dòng, không cần byte/size.”** Một dòng lớn có thể chiếm nhiều RAM.
13. **“Có bounded thread pool là có queue wait timeout.”** Queue capacity và timeout khác nhau.
14. **“Timeout == watermark.”** Deadline xử lý khác tiến triển event time.
15. **“Mỗi partition thành công thì cả batch thành công.”** Cần đối soát đầy đủ phạm vi.
16. **“Tất cả exception đều retry được.”** Lỗi dữ liệu vĩnh viễn và lỗi hạ tầng có cách xử lý khác.
17. **“Một `AtomicLong` là đủ làm parallel pipeline đúng.”** Không giải quyết dedup, version và transaction.
18. **“Chỉ xem latency trung bình.”** Tail latency, queue wait và saturation mới phản ánh nghẽn.
19. **“Chỉ đo số event thành công.”** Thiếu thống kê reject, timeout, pending và tiền bị ảnh hưởng.
20. **“Tăng thời gian chờ để không thấy lỗi.”** Có thể chỉ che sự cố và làm giảm throughput.

## 17. Bài tập vận dụng

1. Giải thích sự khác nhau giữa `queueWaitTimeout=20ms`, `executionTimeout=100ms` và `endToEndDeadline=180ms`; một tác vụ đã chờ 90ms còn được chạy 100ms không?
2. Một công đoạn có 2 slot, mỗi request chạy 80ms, 5 request đến cùng lúc. Hãy vẽ timeline chờ và xác định tác vụ nào vượt queueWaitLimit 35ms.
3. Vì sao tổng các timeout riêng có thể lớn hơn deadline toàn pipeline? Cơ chế bảo vệ nào ngăn thực sự vượt deadline?
4. Một client timeout sau 100ms nhưng server đã ghi database vào giây thứ 0,12. Retry cần ràng buộc gì để không ghi lặp?
5. Với tốc độ đến 5000/s và xử lý 3000/s trong 10 phút, tính backlog tăng lý tưởng hóa và chỉ ra những giả định của phép tính.
6. Phân biệt rate limiting theo request/s với concurrency limit theo số in-flight. Khi nào cần cả hai?
7. Dịch vụ ngoài cho quota 200 request/s toàn cụm, đang có 10 worker. Thiết kế cách quản lý quota không bị nhân lên khi scale-out.
8. Trong chương trình Java, vì sao E05 bị từ chối tại VALIDATE nhưng E08/E09 bị từ chối tại ENRICH?
9. Vì sao E15 mang `DEADLINE@SINK` dù `sinkCostMs=75` không vượt trần riêng của sink?
10. Hãy tính lại doanh thu Bắc/Nam từ sáu event được commit. Những sự kiện nào có thể retry vì lỗi hạ tầng nhưng chưa có đóng góp vào báo cáo?
11. Nếu thay chính sách `maxQueueWaitMs=35` của ENRICH bằng 15ms, kết quả commit có thể thay đổi ra sao? Hãy lập lại timeline.
12. Nếu E14 có sink timeout nhưng database thật đã commit, vì sao việc không đưa E14 vào `included` của simulation không phản ánh đủ trạng thái production?
13. Phân loại `INVALID_AMOUNT`, `QUEUE_LIMIT`, `STAGE_TIMEOUT`, `UNMATCHED_REFERENCE` theo retryable/permanent/deferred và giải thích vì sao có ngoại lệ theo hợp đồng nguồn.
14. Đề xuất hạn mức theo số dòng, byte, key cardinality và fan-out cho pipeline join bảng đơn–item–promotion.
15. Viết pseudocode dùng một deadline xuyên `validate→enrich→aggregate→sink`, đảm bảo mỗi request chỉ nhận `min(stageLimit,remaining)`.
16. Thiết kế metric phân biệt queue wait p99 và active execution p99, chỉ ra biện pháp khi mỗi metric cao.
17. Khi một `Future` timeout, `cancel(true)` có thể thất bại trong việc dừng HTTP request thế nào? Có được trả semaphore permit trước khi RPC thật kết thúc không?
18. Một batch có 20 partition nhưng 1 partition timeout và 19 partition đã ghi partial. Cần làm gì trước khi publish báo cáo?
19. Một stream nhận late event có event time cũ nhưng processing time hiện tại. Nó có bị loại theo timeout pipeline hay theo watermark? Hai điều kiện này được tính trên trục thời gian nào?
20. Hãy thiết kế test áp lực có burst 10x, lỗi 503, sink chậm, retry và failover. Những metric/bất biến nào chứng minh hệ thống không OOM, không mất hoặc nhân event?
21. Nếu giới hạn dedup state TTL là 24 giờ nhưng backfill có thể chạy lại sau 7 ngày, cần thêm cơ chế nào để bảo toàn tính idempotent?
22. Một hot key gây nghẽn một partition dù cụm còn nhiều CPU rảnh. Vì sao chỉ tăng thread toàn cục chưa chắc giúp được? Có chiến lược nào giữ đúng state/key?
23. Hãy viết bảng chính sách cho bốn stage: trần queue, trần execution, max in-flight, retry budget, failure action và metric.
24. Nếu một job dùng `ZoneId.systemDefault()` để group doanh thu, việc chuyển worker sang máy có time zone khác ảnh hưởng đối soát như thế nào?
25. Tại sao ràng buộc timeout, queue và rate chỉ giải quyết **khả năng vận hành**, còn kết quả dữ liệu đúng cần thêm dedup, join cardinality, retraction, checkpoint và versioned sink?

**Ghi nhớ:** **Đặt thời gian chờ và hạn mức cho từng công đoạn** nghĩa là quản lý riêng thời gian đợi slot, thời gian thực thi, số việc đồng thời, tốc độ nhận, buffer/state và retry; tất cả phải tuân theo **deadline xuyên suốt pipeline**. Timeout của caller không chứng minh tác vụ hay side effect đã dừng, vì vậy cần cancellation thực, idempotency và cơ chế commit nhất quán. Trong **DATA_PROCESSING**, từ Java Collections/Stream API tới batch, streaming và phân tán, hãy giới hạn tải ở đúng ranh giới, truyền backpressure khi cần, giữ event time và window semantics riêng với processing deadline, phân loại lỗi minh bạch và đối soát **số bản nguồn, bản chờ xử lý lại, bản đã commit và số liệu tổng hợp được công bố**.
