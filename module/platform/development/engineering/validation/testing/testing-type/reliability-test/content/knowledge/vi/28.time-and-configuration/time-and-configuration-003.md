# Phân biệt đồng hồ lịch với đồng hồ đo khoảng thời gian

Một bài kiểm thử độ tin cậy thường phải trả lời hai câu hỏi khác nhau: sự kiện xảy ra vào thời điểm nào và một thao tác đã mất bao lâu. Hai câu hỏi này cần hai loại đồng hồ khác nhau. **Đồng hồ lịch (wall clock)** biểu diễn thời điểm theo ngày, giờ và múi giờ; **đồng hồ đơn điệu (monotonic clock)** đo thời gian trôi qua theo một chiều tăng, phù hợp để tính duration, timeout và deadline trong một miền thực thi.

Nếu dùng đồng hồ lịch để đo khoảng thời gian, việc đồng hồ hệ thống được đồng bộ, chỉnh thủ công hoặc thay đổi cách hiển thị theo múi giờ có thể làm duration âm, ngắn bất thường hoặc dài hơn thực tế. Ngược lại, nếu dùng đồng hồ đơn điệu để ghi thời điểm sự kiện cho log hoặc báo cáo, giá trị đó không thể diễn giải thành ngày giờ lịch.

Bài học này thuộc chương **Thời gian và cấu hình** của module **kiểm thử độ tin cậy**. Mục tiêu là chọn đúng loại đồng hồ cho từng phép đo, xử lý sai lệch thời gian giữa các máy, thiết kế timeout/deadline an toàn và kiểm thử các hành vi phụ thuộc vào thời gian để kết quả reliability có thể tin cậy.

## 1. Hai khái niệm trả lời hai câu hỏi khác nhau

### 1.1. Đồng hồ lịch (wall clock)

Đồng hồ lịch biểu diễn một thời điểm trên trục thời gian mà con người có thể đọc, ví dụ:

- 2026-12-10T09:30:00+07:00
- 2026-12-10T02:30:00Z

Đây là cùng một thời điểm, được hiển thị ở hai múi giờ khác nhau. Đồng hồ lịch thường được hệ điều hành cung cấp dưới dạng thời gian hệ thống, có thể biểu diễn theo UTC hoặc được chuyển sang múi giờ địa phương khi hiển thị.

Đồng hồ lịch phù hợp để:
- Ghi timestamp của log, audit event và transaction.
- Ghi thời điểm bắt đầu/kết thúc incident.
- Lập lịch công việc theo ngày hoặc giờ địa phương.
- Xác định thời điểm hết hạn của chứng chỉ, hợp đồng hoặc token theo quy tắc lịch.
- Đối chiếu sự kiện giữa hệ thống và con người.
- Báo cáo RTO/RPO và timeline vận hành.

Đồng hồ lịch có thể được điều chỉnh. Dịch vụ đồng bộ thời gian, thao tác quản trị, cấu hình máy hoặc thay đổi nguồn thời gian có thể làm giá trị wall clock nhảy tiến hoặc lùi. Múi giờ và quy tắc giờ mùa hè cũng làm thay đổi cách hiển thị thời điểm địa phương.

### 1.2. Đồng hồ đơn điệu (monotonic clock)

Đồng hồ đơn điệu cung cấp giá trị tăng theo thời gian trôi qua. Nó không nhằm biểu diễn ngày hoặc giờ lịch. Mốc gốc thường không có ý nghĩa với người dùng; điều quan trọng là hiệu giữa hai lần đọc trong cùng miền đồng hồ.

Đồng hồ đơn điệu phù hợp để:
- Đo thời gian xử lý request.
- Tính timeout và deadline.
- Đo thời gian retry/backoff.
- Đo thời gian startup, shutdown và failover nội bộ.
- Đo latency của dependency.
- Xác định một thao tác đã chạy bao lâu.
- Đo thời lượng cửa sổ quan sát trong một process.

Đặc tính quan trọng là giá trị không bị lùi do việc chỉnh wall clock. Vì vậy, phép trừ hai lần đọc monotonic phù hợp để đo elapsed time. Tuy nhiên, API và hệ điều hành có thể khác nhau về việc đồng hồ có tính thời gian máy suspend hay không; cần kiểm tra semantics của nền tảng nếu phép đo liên quan đến sleep/hibernate.

### 1.3. Ví dụ trực quan

Giả sử một request bắt đầu lúc 10:00:00. Hệ thống ghi wall clock. Trong lúc request đang chạy, đồng hồ hệ thống được chỉnh lùi 30 giây. Request kết thúc và wall clock hiển thị 09:59:45.

Nếu lấy hiệu hai wall-clock timestamp, thời gian xử lý là âm 15 giây, điều không thể xảy ra trong thực tế. Nếu đo bằng monotonic clock, duration vẫn có thể là 15 giây đúng theo thời gian trôi qua, bất kể wall clock hiển thị thay đổi thế nào.

Ngược lại, nếu log chỉ ghi giá trị monotonic như 812345.67, người điều tra không thể biết sự kiện xảy ra vào ngày nào. Vì vậy, hệ thống quan sát thường cần cả hai: wall-clock timestamp để xác định thời điểm và monotonic duration để đo khoảng thời gian.

## 2. So sánh wall clock và monotonic clock

| Thuộc tính | Wall clock | Monotonic clock |
|---|---|---|
| Biểu diễn ngày/giờ lịch | Có | Không |
| Phù hợp ghi timestamp sự kiện | Có | Không |
| Phù hợp đo duration | Không nên dùng trực tiếp | Có |
| Có thể bị chỉnh tiến/lùi | Có | Không lùi do chỉnh wall clock |
| Bị ảnh hưởng bởi timezone khi hiển thị | Có | Không |
| Có mốc gốc có ý nghĩa lịch | Có, thường quy về epoch/UTC | Không có mốc lịch có ý nghĩa |
| So sánh giữa các host | Có thể, nếu đồng hồ được đồng bộ và xét sai số | Không thể so trực tiếp giá trị giữa host |
| Dùng cho timeout/deadline nội bộ | Không nên dùng để tính elapsed time | Phù hợp |
| Dùng cho lịch chạy lúc 09:00 mỗi ngày | Có, cùng timezone và quy tắc lịch | Không |
| Dùng cho thời gian xử lý một request | Không nên | Có |

Một số API cung cấp nhiều loại đồng hồ hơn hai loại trên, ví dụ đồng hồ monotonic thô, đồng hồ tính cả thời gian suspend hoặc đồng hồ có độ phân giải cao. Cần chọn theo semantics của phép đo, không chỉ theo tên hàm.

## 3. Vì sao wall clock có thể thay đổi?

Wall clock thường được duy trì bằng đồng hồ phần cứng và cơ chế của hệ điều hành, sau đó được đồng bộ với nguồn thời gian. Giá trị có thể thay đổi vì:

- **NTP/time synchronization:** hệ thống điều chỉnh đồng hồ để gần với nguồn thời gian tham chiếu.
- **Manual adjustment:** quản trị viên hoặc phần mềm thay đổi thời gian hệ thống.
- **VM/container environment:** máy ảo hoặc môi trường ảo hóa có thể chịu ảnh hưởng từ host hoặc cấu hình time service.
- **Timezone configuration:** thay đổi múi giờ làm thời gian địa phương hiển thị khác đi.
- **Daylight Saving Time (DST):** một số khu vực chuyển giờ theo mùa, làm giờ địa phương tiến hoặc lùi.
- **Clock drift:** đồng hồ phần cứng chạy nhanh hoặc chậm hơn thời gian tham chiếu.
- **Leap second handling:** hệ thống có thể xử lý giây nhuận bằng step, smear hoặc quy tắc riêng của nền tảng.

### 3.1. Đồng bộ thời gian bằng NTP

Network Time Protocol (NTP) giúp các máy đồng bộ thời gian với nguồn tham chiếu. Tùy implementation và mức sai lệch, hệ thống có thể điều chỉnh dần (slew) hoặc điều chỉnh bước (step). Slew thay đổi tốc độ đồng hồ trong một khoảng thời gian; step thay đổi giá trị wall clock trực tiếp.

Điều này có ý nghĩa với phép đo:
- Wall clock có thể chạy nhanh/chậm hơn bình thường trong giai đoạn slew.
- Step lùi có thể làm hai timestamp liên tiếp đảo thứ tự.
- Step tiến có thể làm duration tính bằng wall clock dài bất thường.
- Log từ hai host có thể lệch nhau dù cả hai đều đang đồng bộ.

NTP giảm sai lệch nhưng không bảo đảm mọi host có timestamp giống hệt nhau. Hãy theo dõi clock offset, trạng thái đồng bộ và nguồn thời gian, đặc biệt trong bài test phân tán.

### 3.2. Clock offset và clock drift

- **Clock offset:** chênh lệch tức thời giữa đồng hồ của một máy và nguồn tham chiếu hoặc máy khác.
- **Clock drift:** tốc độ đồng hồ lệch dần theo thời gian do đặc tính oscillator hoặc điều kiện môi trường.
- **Clock skew:** thuật ngữ thường dùng để mô tả sự khác biệt giữa các đồng hồ; cách dùng có thể bao gồm offset hoặc drift tùy ngữ cảnh.

Ví dụ, nếu node A nhanh hơn UTC 80 ms và node B chậm hơn UTC 120 ms, timestamp giữa A và B có thể lệch nhau khoảng 200 ms. Một event ở B có thể xảy ra sau event ở A nhưng log lại hiển thị trước.

Khi phân tích sự kiện gần nhau hơn mức sai số đồng hồ, không thể chỉ dựa vào thứ tự timestamp để suy ra quan hệ nhân quả. Cần đối chiếu trace parent/child, request ID, acknowledgement, sequence number hoặc audit event.

## 4. Múi giờ, UTC và giờ mùa hè

Timezone là quy tắc chuyển một thời điểm tuyệt đối sang cách hiển thị lịch địa phương. UTC là chuẩn thuận tiện để lưu và trao đổi timestamp giữa các hệ thống.

Nên:
- Lưu timestamp sự kiện ở UTC hoặc ISO 8601 có offset rõ ràng.
- Dùng timezone ID cụ thể, ví dụ Asia/Ho_Chi_Minh, cho lịch nghiệp vụ địa phương.
- Chuyển đổi sang giờ địa phương ở lớp hiển thị.
- Không lưu thời điểm dưới dạng chuỗi không có timezone nếu nó cần được so sánh giữa hệ thống.
- Không tự cộng/trừ một offset cố định để mô phỏng timezone trong mọi ngày.

DST tạo ra hai tình huống đặc biệt ở một số khu vực:
- Có giờ địa phương không tồn tại khi đồng hồ nhảy tiến.
- Có giờ địa phương xuất hiện hai lần khi đồng hồ lùi.

Một lịch “chạy lúc 01:30” trong ngày chuyển DST có thể mơ hồ hoặc không thể xảy ra. Hệ thống scheduler cần có chính sách rõ: bỏ qua, chạy một lần, chạy hai lần hay chuyển sang thời điểm gần nhất. Dùng timezone database và timezone ID giúp áp dụng quy tắc lịch chính xác.

Múi giờ địa phương không nên được dùng làm đồng hồ đo duration. Một request bắt đầu trước thời điểm đổi DST và kết thúc sau đó có thể có timestamp địa phương gây nhầm lẫn dù elapsed time thực tế bình thường.

## 5. Chọn loại đồng hồ theo mục đích

| Nhu cầu | Loại đồng hồ nên dùng | Lý do |
|---|---|---|
| Ghi thời điểm request đến | Wall clock UTC | Cần đối chiếu log giữa hệ thống |
| Đo request latency | Monotonic | Không bị wall clock step làm sai duration |
| Timeout khi gọi dependency | Monotonic | Deadline không bị kéo dài/rút ngắn do chỉnh giờ |
| Retry backoff | Monotonic timer | Đo thời gian chờ thực tế |
| Lập lịch backup lúc 02:00 địa phương | Wall clock + timezone ID | Lịch gắn với giờ địa phương |
| Đo thời gian startup process | Monotonic | Cần elapsed time |
| Ghi thời điểm commit/audit | Wall clock UTC, có thể kèm sequence | Cần timestamp nghiệp vụ |
| Xác định token/chứng chỉ hết hạn | Wall clock UTC theo chuẩn giao thức | Hạn được biểu diễn như thời điểm tuyệt đối |
| Đo thời gian failover trong một agent | Monotonic duration + event timestamps | Vừa cần duration chính xác vừa cần timeline |
| So sánh event giữa nhiều host | Wall clock đã đồng bộ + quan hệ nhân quả | Monotonic clock không so trực tiếp giữa host |

Quy tắc thực tế: dùng wall clock cho “khi nào”, dùng monotonic cho “mất bao lâu”. Nếu cần cả hai, ghi cả hai thay vì cố dùng một loại đồng hồ cho mọi mục đích.

## 6. Đo duration đúng cách

Mẫu chung là đọc monotonic clock ở đầu và cuối thao tác:

\[
Duration = M_{\text{end}} - M_{\text{start}}
\]

Trong đó \(M\) là giá trị monotonic. Đơn vị có thể là nanosecond, microsecond hoặc second tùy API.

Ví dụ Python:

~~~python
import time

started_at_utc = time.time()
started_monotonic = time.monotonic()

perform_operation()

finished_monotonic = time.monotonic()
finished_at_utc = time.time()

duration_seconds = finished_monotonic - started_monotonic

print({
    "started_at_epoch": started_at_utc,
    "finished_at_epoch": finished_at_utc,
    "duration_seconds": duration_seconds,
})
~~~

time.time() cung cấp wall-clock timestamp theo epoch; time.monotonic() dùng để đo elapsed time. Không lấy hiệu hai giá trị này vì chúng thuộc hai miền đồng hồ khác nhau.

Ví dụ Java:

~~~java
long startedAtMillis = System.currentTimeMillis();
long startedAtNanos = System.nanoTime();

performOperation();

long finishedAtNanos = System.nanoTime();
long finishedAtMillis = System.currentTimeMillis();

long durationNanos = finishedAtNanos - startedAtNanos;
long durationMillis = durationNanos / 1_000_000L;
~~~

Trong Java, System.currentTimeMillis() phù hợp ghi thời điểm lịch; System.nanoTime() phù hợp đo khoảng thời gian. Giá trị nanoTime() không phải timestamp Unix và không được chuyển thành ngày giờ.

### 6.1. Không trộn đơn vị hoặc miền đồng hồ

Các lỗi phổ biến:
- Trừ epoch milliseconds cho monotonic nanoseconds.
- So sánh giá trị monotonic giữa hai host.
- Lưu monotonic timestamp vào database rồi dùng nó sau reboot.
- Chia nanoseconds cho 1.000 nhưng tưởng kết quả là milliseconds.
- Dùng timestamp làm tròn đến giây để đo request chỉ mất vài millisecond.

Mỗi trường dữ liệu nên có tên và đơn vị rõ ràng, ví dụ started_at_utc, duration_ms, deadline_remaining_ms. Tránh trường tên chung như time hoặc timestamp mà không định nghĩa semantics.

## 7. Timeout và deadline phải dựa trên elapsed time

Timeout là giới hạn thời gian chờ cho một thao tác. Deadline là thời điểm muộn nhất mà một thao tác hoặc chuỗi thao tác được phép hoàn tất. Khi triển khai trong một process, nên tính deadline bằng monotonic clock.

Ví dụ pseudocode:

~~~python
deadline = monotonic_now() + timeout_budget

while not operation_complete():
    remaining = deadline - monotonic_now()

    if remaining <= 0:
        raise TimeoutError()

    wait_for_progress(timeout=remaining)
~~~

Nếu dùng wall clock cho phép trừ deadline - now, việc đồng hồ bị chỉnh có thể làm remaining time âm hoặc tăng lên ngoài dự kiến. Với monotonic clock, elapsed budget tiếp tục tiến theo thời gian thực thi.

### 7.1. Không reset toàn bộ timeout ở mỗi retry

Giả sử một request có deadline 2 giây và gọi ba dependency tuần tự. Nếu mỗi dependency được cấp timeout mới 2 giây, tổng thời gian có thể vượt 6 giây. Cách tốt hơn là dùng một deadline tổng:

1. Tạo deadline monotonic khi nhận request.
2. Trước mỗi lần gọi dependency, tính remaining budget.
3. Chỉ cấp cho dependency thời gian còn lại.
4. Retry cũng tiêu thụ cùng budget.
5. Khi budget hết, dừng retry và trả kết quả timeout theo hợp đồng API.

Điều này giúp timeout đầu cuối có ý nghĩa. Cần tính thêm overhead xử lý, serialization và truyền mạng nếu yêu cầu nghiêm ngặt.

### 7.2. Truyền timeout giữa các service

Monotonic timestamp của service A không có ý nghĩa trực tiếp trên service B. Không gửi một giá trị monotonic tuyệt đối từ host A để host B so sánh với đồng hồ của mình.

Thay vào đó, có thể truyền:
- Remaining timeout budget/duration.
- Deadline wall-clock UTC kèm chính sách xét clock skew, nếu giao thức yêu cầu.
- Trace context và metadata để quan sát thời gian.

Service nhận nên tạo deadline monotonic cục bộ dựa trên budget còn lại. Nếu dùng absolute wall-clock deadline giữa nhiều host, phải tính sai số đồng hồ và tránh để clock skew làm một service nhận budget dài hơn dự kiến.

## 8. Retry, backoff và timer

Retry policy thường có exponential backoff, jitter và giới hạn số lần thử. Thời gian chờ giữa các lần retry nên được điều khiển bằng monotonic timer để không bị wall clock step.

Ví dụ:
- Lần retry 1 chờ 100 ms.
- Lần retry 2 chờ 200 ms.
- Lần retry 3 chờ 400 ms.
- Có jitter và tổng thời gian không vượt deadline.

Timer cần được kiểm tra khi:
- Process bị pause hoặc máy suspend.
- Event loop hoặc scheduler bị quá tải.
- Timer callback được thực thi trễ.
- Wall clock thay đổi trong lúc chờ.
- Nhiều retry cùng thức dậy tạo burst.

Cần phân biệt thời gian timer được yêu cầu với thời gian callback thực sự chạy. Nếu đặt sleep 100 ms nhưng scheduler chỉ chạy lại sau 500 ms, elapsed wait là 500 ms. Log cả scheduled delay và actual elapsed duration nếu điều đó quan trọng cho phân tích.

## 9. Đồng hồ trong hệ thống phân tán

Các node không có một đồng hồ vật lý chung hoàn hảo. Dù được đồng bộ, mỗi node vẫn có offset và sai số. Vì vậy, timestamp wall clock hữu ích cho timeline nhưng không luôn đủ để xác định thứ tự nhân quả.

### 9.1. Timestamp không chứng minh quan hệ nhân quả

Giả sử:
- Node A ghi event lúc 10:00:00.100.
- Node B ghi event lúc 10:00:00.080.

Không thể kết luận event B xảy ra trước event A nếu chưa biết clock offset. Có thể A nhanh hơn B 50 ms.

Để xác định quan hệ nhân quả, sử dụng thêm:
- Trace parent/child và span relationship.
- Correlation ID hoặc request ID.
- Sequence number hoặc log index.
- Message offset và acknowledgement.
- Version/term/epoch.
- Logical clock hoặc hybrid logical clock khi kiến trúc cần.

Wall clock vẫn hữu ích để đặt các sự kiện gần nhau trên timeline; quan hệ nhân quả cần được xác minh bằng protocol hoặc metadata.

### 9.2. Logical clock và hybrid logical clock

Logical clock biểu diễn thứ tự sự kiện theo quan hệ nhân quả thay vì cố gắng mô tả giờ lịch chính xác. Lamport clock có thể bảo đảm nếu A xảy ra trước B theo quan hệ nhân quả thì timestamp logic của A nhỏ hơn B; chiều ngược lại không nhất thiết đúng.

Hybrid Logical Clock (HLC) kết hợp thành phần thời gian vật lý với bộ đếm logic để hỗ trợ thứ tự sự kiện trong hệ thống phân tán. Một số database phân tán sử dụng biến thể của khái niệm này.

Không cần tự xây logical clock cho mọi ứng dụng. Chỉ dùng khi mô hình dữ liệu hoặc giao thức cần thứ tự phân tán rõ. Với phần lớn bài kiểm thử, trace context, sequence, audit log và timestamp đồng bộ đã giúp điều tra tốt hơn.

### 9.3. Monotonic clock chỉ có miền so sánh giới hạn

Giá trị monotonic được dùng để tính duration trong cùng clock domain. Không:
- So sánh trực tiếp monotonic_now() của hai host.
- Gửi monotonic timestamp qua message để consumer khác tính elapsed.
- Dùng monotonic value như timestamp database lâu dài.
- Kỳ vọng giá trị còn ý nghĩa sau reboot hoặc migrate sang host khác.

Nếu cần đo thời gian message nằm trong queue, ghi wall-clock event time ở producer và consumer, đồng thời xét clock skew; hoặc dùng broker timestamp/offset và cơ chế đo latency được nền tảng hỗ trợ. Không dùng monotonic value của producer để trừ monotonic value của consumer.

## 10. Lease, expiry và thời gian có quyền sở hữu

Lease thường cấp quyền sử dụng tài nguyên trong một khoảng thời gian. Token, session hoặc certificate có thể hết hạn tại một thời điểm tuyệt đối. Các trường hợp này cần phân biệt thời gian lịch với duration.

- Một chứng chỉ hết hạn tại một thời điểm UTC là điều kiện wall-clock.
- Một process chờ lease renewal sau 5 giây là duration phù hợp với monotonic timer.
- Một distributed lock cần nguồn cấp quyền nhất quán, thời hạn được kiểm tra đúng và cơ chế fencing để node cũ không tiếp tục ghi sau khi mất quyền.

Không nên chỉ dựa vào wall clock cục bộ của từng node để quyết định độc quyền. Nếu node A nhanh hơn node B, A có thể nghĩ lease đã hết trong khi B nghĩ lease vẫn còn, hoặc ngược lại. Với tài nguyên quan trọng, dùng authority cấp lease và fencing token/epoch được kiểm tra tại nơi side effect xảy ra.

Khi kiểm thử lease:
- Tạo clock skew có kiểm soát giữa client và authority.
- Kiểm tra renew khi network delay.
- Pause process lâu hơn lease duration rồi cho chạy lại.
- Xác minh node cũ không thể ghi bằng token cũ.
- Kiểm tra token mới và trạng thái resource sau failover.
- Ghi rõ clock source và sai số.

## 11. Thời gian lịch cho scheduler, expiry và nghiệp vụ

Một số hành vi cần gắn với lịch dân sự thay vì elapsed duration:

- Chạy báo cáo vào 09:00 mỗi ngày theo timezone của khách hàng.
- Đóng sổ vào cuối ngày làm việc.
- Hết hạn subscription vào một ngày cụ thể.
- Xử lý chứng chỉ theo notBefore và notAfter.
- Gửi thông báo vào thời điểm đã hẹn.
- Tính thời gian lưu trữ hoặc retention theo chính sách.

Các tác vụ này cần wall clock và timezone policy. Nếu yêu cầu là “sau 24 giờ kể từ lúc tạo”, cần xác định đó là 24 giờ elapsed hay đến cùng giờ lịch ngày hôm sau. Hai cách có thể khác nhau khi có DST hoặc quy tắc lịch đặc biệt.

Ví dụ:
- “Hết hạn sau 86.400 giây” là duration.
- “Hết hạn lúc 00:00 ngày 1 tháng 1 tại múi giờ của khách hàng” là thời điểm lịch.
- “Chạy mỗi 24 giờ” có thể là chu kỳ elapsed.
- “Chạy lúc 09:00 mỗi ngày” là lịch địa phương.

Định nghĩa rõ yêu cầu để chọn đúng clock và tránh lỗi ranh giới ngày/tháng.

## 12. Ứng dụng vào kiểm thử độ tin cậy

### 12.1. Đo latency và timeout

Dùng monotonic clock ở client hoặc service để đo:
- End-to-end request duration.
- Dependency call duration.
- Queue wait và processing duration trong cùng tiến trình.
- Retry delay và deadline exhaustion.
- Startup, shutdown và health-check duration.

Ghi wall-clock timestamp song song để ghép kết quả với deployment, alert và incident timeline.

### 12.2. Đo failover và recovery

Một thí nghiệm failover nên lưu:
- fault_applied_at_utc
- leader_elected_at_utc
- first_successful_request_at_utc
- service_restored_at_utc
- Duration nội bộ đo bằng monotonic clock ở agent hoặc orchestrator.
- Clock offset của các node liên quan.
- Run ID, trace ID và transaction ID.

RTO thường được báo cáo như thời gian từ impact/disaster start đến khi hành trình nghiệp vụ phục hồi ổn định. Các timestamp wall clock giúp liên kết sự kiện; monotonic duration tại một nguồn đo giúp tính khoảng thời gian chính xác hơn. Cần ghi rõ nguồn và điểm bắt đầu/kết thúc của phép đo.

RPO cần kiểm tra dữ liệu có thể khôi phục được đến đâu, không chỉ đo duration. Wall-clock commit timestamp, database log sequence, replication offset hoặc transaction ID có thể giúp xác định điểm dữ liệu phục hồi; cần xét clock skew nếu so sánh timestamp giữa host.

### 12.3. Soak test và lịch tác vụ

Trong long-running test, wall clock dùng để xác định các mốc lịch như backup, token expiry hoặc cron job. Monotonic clock dùng để đo thời lượng test, latency, khoảng chờ và timeout. Khi một tác vụ định kỳ chạy, ghi cả scheduled wall-clock time và actual start/end duration để phát hiện scheduler drift hoặc backlog.

## 13. Kiểm thử hành vi khi đồng hồ thay đổi

Một bài test tốt không chỉ xác minh clock API trả về giá trị đúng trong điều kiện bình thường. Cần kiểm tra ứng dụng có chịu được thay đổi wall clock mà không làm sai timeout, thứ tự sự kiện hoặc lịch nghiệp vụ không.

Các kịch bản có thể gồm:

| Kịch bản | Cách mô phỏng | Hành vi cần xác minh |
|---|---|---|
| Wall clock nhảy tiến | Fake clock hoặc môi trường thử điều chỉnh thời gian | Timeout duration không bị rút ngắn bất thường; expiry lịch được xử lý theo quy tắc |
| Wall clock nhảy lùi | Fake clock hoặc clock test harness | Duration không âm; log timestamp có thể lùi nhưng không phá logic |
| Clock slew | Mô phỏng đồng hồ chạy nhanh/chậm trong một khoảng | Timeout dựa trên monotonic vẫn theo elapsed time |
| Clock skew giữa node | Mỗi node dùng clock offset giả lập | Không dựa timestamp đơn thuần để quyết định quyền ghi hoặc thứ tự nhân quả |
| DST transition | Chạy scheduler qua giờ địa phương bị bỏ qua/lặp lại | Tác vụ lịch chạy theo policy đã định |
| Process pause/resume | Pause worker lâu hơn timeout hoặc lease | Deadline, lease và fencing được xử lý an toàn |
| Host suspend/resume | Sleep/hibernate hoặc môi trường mô phỏng | Xác minh semantics monotonic clock và timer trên nền tảng |
| Clock sync mất kết nối | Tạm làm nguồn NTP không khả dụng trong môi trường thử | Cảnh báo clock offset và giới hạn kết luận timestamp |
| Timestamp ingestion delay | Buffer log rồi gửi muộn | Event time và ingestion time không bị nhầm |

Không điều chỉnh đồng hồ của máy dùng chung hoặc môi trường production để thử. Dùng fake clock, clock abstraction, container/VM cô lập hoặc test harness chuyên biệt; đặt điều kiện dừng và cách khôi phục trước khi chạy.

## 14. Dùng fake clock để kiểm thử logic thời gian

Fake clock (đồng hồ giả lập) cho phép test điều khiển thời gian mà không phải chờ thật. Đây là cách hiệu quả để kiểm tra timeout, expiry, retry, scheduler và logic phụ thuộc ngày giờ.

Một thiết kế tốt tiêm clock dependency thay vì gọi trực tiếp system clock ở khắp nơi:

~~~python
class Clock:
    def wall_time(self):
        raise NotImplementedError

    def monotonic(self):
        raise NotImplementedError


class RetryController:
    def __init__(self, clock):
        self.clock = clock

    def elapsed(self, started):
        return self.clock.monotonic() - started
~~~

Trong unit test, fake clock có thể:
- Tăng monotonic 500 ms mà không đổi wall clock.
- Đẩy wall clock tiến một giờ nhưng giữ monotonic.
- Đẩy wall clock lùi 30 giây.
- Mô phỏng thời điểm hết hạn.
- Tiến qua DST transition theo timezone database.
- Kiểm tra retry không vượt tổng deadline.

Không nên fake monotonic clock bằng cách cho nó lùi hoặc đứng yên nếu đang kiểm tra contract của monotonic API. Có thể mô phỏng timer bị trễ riêng, nhưng cần phân biệt hành vi của clock với scheduler.

### 14.1. Các kiểm tra unit/integration

- Duration luôn không âm khi monotonic clock hoạt động đúng.
- Wall-clock jump không làm thay đổi elapsed timeout.
- Retry dùng chung deadline thay vì reset budget.
- Expiry lịch được tính theo timezone và policy đã chọn.
- DST không làm một lịch chạy hai lần ngoài chủ đích.
- Lease cũ không được chấp nhận sau khi quyền mới đã cấp.
- Timestamp log có timezone và không bị diễn giải sai.
- Event time và ingestion time được lưu tách biệt.

## 15. Đọc kết quả và chẩn đoán sai lệch thời gian

Nếu thấy duration âm, latency cực lớn hoặc event xuất hiện sai thứ tự, hãy kiểm tra:

1. Phép đo dùng wall clock hay monotonic?
2. Hai timestamp có cùng clock domain không?
3. Đơn vị có giống nhau không?
4. Host có clock offset hoặc step event không?
5. Timestamp là event time hay ingestion time?
6. Có DST hoặc timezone conversion sai không?
7. Process có pause/suspend và clock API có tính thời gian đó không?
8. Timer callback có bị scheduler trễ không?
9. Có sử dụng monotonic value sau reboot hoặc trên host khác không?
10. Trace, sequence, acknowledgement hoặc audit có xác nhận quan hệ sự kiện không?

Một lỗi quan trọng là dùng wall-clock duration để đo latency rồi thấy request có thời lượng âm sau NTP step. Cách khắc phục nằm ở nơi thực hiện phép đo: chuyển sang monotonic clock. Chỉ chỉnh dashboard hoặc loại bỏ điểm âm sẽ che giấu lỗi đo.

## 16. Mẫu ghi nhận sự kiện và duration

Có thể lưu wall-clock timestamp và duration riêng trong một record:

~~~yaml
experiment_id: REL-CLOCK-003
run_id: REL-CLOCK-003-R01
operation: dependency-timeout-test

timestamps:
  started_at_utc: "2026-12-10T02:00:00.000Z"
  finished_at_utc: "2026-12-10T02:00:02.350Z"
  clock_source: system-wall-clock
  timezone: UTC

duration:
  value: 2.347
  unit: seconds
  source: monotonic-clock
  clock_domain: test-runner-process

deadline:
  budget_ms: 2500
  remaining_at_dependency_call_ms: 1800
  timeout_triggered: false

clock_health:
  time_sync_status: synchronized
  estimated_offset_ms: 3.2
  timestamp_quality: measured

evidence:
  trace_id: trace-example-001
  request_id: request-example-001
  metrics_run_id: REL-CLOCK-003-R01
~~~

Mẫu này minh họa cách tách timestamp tuyệt đối và duration. clock_domain giúp biết monotonic value được đo ở đâu; không lưu giá trị monotonic thô như thể nó là thời điểm UTC. Các giá trị offset và timestamp chỉ là ví dụ.

## 17. Những sai lầm thường gặp

- **Dùng wall clock để đo latency:** NTP step hoặc chỉnh giờ có thể làm duration âm hoặc sai.
- **Dùng monotonic clock để ghi thời điểm sự kiện:** không thể chuyển giá trị monotonic thành ngày giờ lịch.
- **So sánh monotonic timestamp giữa hai host:** mỗi clock domain có mốc gốc riêng.
- **Trộn wall-clock deadline và monotonic now:** hai giá trị không cùng miền nên phép trừ vô nghĩa.
- **Reset timeout ở mỗi retry:** tổng thời gian vượt deadline nghiệp vụ.
- **Dùng timezone địa phương để lưu event phân tán:** DST và cấu hình timezone làm việc đối chiếu khó hơn.
- **Giả định NTP làm mọi đồng hồ giống hệt nhau:** vẫn có offset, drift và ingestion delay.
- **Dùng timestamp để suy ra nhân quả:** clock skew có thể đảo thứ tự hiển thị.
- **Bỏ qua semantics của suspend/resume:** timer có thể tính thời gian sleep khác nhau tùy API/nền tảng.
- **Coi scheduled time là actual start:** scheduler có thể chạy trễ do tải hoặc backlog.
- **Lưu monotonic value lâu dài:** sau restart hoặc chuyển host, giá trị không còn ý nghĩa so sánh.
- **Chỉ sửa dashboard khi duration sai:** cần sửa clock source tại nơi thực hiện phép đo.

## 18. Checklist chọn và kiểm thử đồng hồ

- [ ] Đã xác định yêu cầu là thời điểm lịch hay elapsed duration.
- [ ] Timestamp log/audit dùng UTC hoặc timezone offset rõ ràng.
- [ ] Lịch địa phương dùng timezone ID và policy DST xác định.
- [ ] Latency, timeout, retry và duration dùng monotonic clock.
- [ ] Wall-clock và monotonic value không bị trộn hoặc trừ chéo.
- [ ] Monotonic values chỉ được so sánh trong clock domain phù hợp.
- [ ] Clock offset, drift và time-sync status được theo dõi khi cần.
- [ ] Event time và ingestion time được phân biệt.
- [ ] Timeout/deadline được truyền dưới dạng remaining budget hoặc giao thức có xét clock skew.
- [ ] Retry dùng chung deadline đầu cuối.
- [ ] Lease/expiry có authority và fencing phù hợp, không chỉ dựa wall clock cục bộ.
- [ ] Scheduler xử lý DST và giờ địa phương theo policy.
- [ ] Có test wall-clock jump tiến/lùi, slew, skew và pause/resume.
- [ ] Fake clock được dùng để kiểm tra logic thời gian có thể tái lập.
- [ ] Báo cáo ghi nguồn đồng hồ, đơn vị, clock domain và sai số có liên quan.

## 19. Ghi nhớ

Wall clock trả lời **sự kiện xảy ra khi nào**; monotonic clock trả lời **đã mất bao lâu**. Dùng UTC và timezone rõ ràng để ghi thời điểm, dùng monotonic clock để đo latency, timeout, retry, startup, shutdown và failover duration. Không so sánh monotonic value giữa host hoặc trộn nó với timestamp lịch.

Trong hệ thống phân tán, đồng hồ có thể lệch và timestamp không tự chứng minh quan hệ nhân quả. Kết hợp time synchronization, trace, sequence, acknowledgement và audit evidence. Kiểm thử cả wall-clock jump, clock skew, DST, pause/resume và fake clock để bảo đảm logic thời gian không làm sai SLI/SLO, timeout, lease, failover hoặc kết luận RTO/RPO.
