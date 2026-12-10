# Backpressure và tín hiệu trả về cho phía gọi

Khi tốc độ request hoặc công việc đến nhanh hơn khả năng xử lý, hệ thống bắt đầu tích tụ công việc. Nếu tiếp tục nhận mọi request, hàng đợi, connection, bộ nhớ và thời gian chờ sẽ tăng. Những request vốn có thể hoàn tất nhanh dần bị chậm, timeout và retry; tải bổ sung từ retry lại làm hệ thống quá tải hơn. Backpressure là cách truyền tín hiệu về tình trạng thiếu năng lực xử lý để thành phần gửi giảm tốc độ, chờ, điều chỉnh concurrency hoặc từ chối công việc có kiểm soát.

Một cơ chế backpressure chỉ hữu ích khi tín hiệu đến được phía gọi và phía gọi hiểu phải làm gì. Server có thể trả lỗi 429 hoặc 503, stream có thể tạm dừng cấp dữ liệu, broker consumer có thể giảm số message được nhận, hoặc API bất đồng bộ có thể trả trạng thái chưa chấp nhận kèm thời điểm thử lại. Nếu phía gọi bỏ qua tín hiệu và retry ngay lập tức, backpressure biến thành một đợt tải mới.

Trong kiểm thử độ tin cậy, cần xác minh toàn bộ vòng phản hồi: hệ thống nhận biết bão hòa, giới hạn công việc đang chờ, phát tín hiệu phù hợp, caller giảm tải, rồi hệ thống phục hồi mà không mất hoặc xử lý trùng công việc. Bài học này trình bày cách thiết kế backpressure, chọn tín hiệu trả về, điều khiển retry và load shedding, đo tác động lên SLI/SLO, và xây dựng kịch bản kiểm thử từ tải bình thường đến quá tải.

## 1. Backpressure là gì?

Backpressure là cơ chế điều chỉnh tốc độ hoặc lượng công việc đi vào một thành phần dựa trên khả năng xử lý hiện tại của thành phần đó. Khi consumer không theo kịp producer, consumer hoặc lớp trung gian gửi tín hiệu để producer giảm tốc, tạm dừng hoặc chỉ gửi thêm khi có capacity.

Mục tiêu không phải là giữ mọi request bằng mọi giá. Mục tiêu là bảo vệ hệ thống khỏi tích tụ không giới hạn, giữ latency trong giới hạn có thể kiểm soát và dành năng lực cho công việc quan trọng.

Một vòng backpressure cơ bản:

1. Producer gửi request hoặc message.
2. Consumer xử lý và đo mức bận, queue, thời gian chờ hoặc tài nguyên.
3. Khi gần giới hạn, consumer giảm lượng công việc được nhận hoặc phát tín hiệu từ chối/tạm hoãn.
4. Producer giảm tốc, giảm concurrency, chờ hoặc lên lịch lại.
5. Khi capacity phục hồi, hai phía tăng lưu lượng dần theo chính sách.

~~~mermaid
flowchart LR
    P[Producer / Caller] --> A[Admission control]
    A --> Q[Bounded queue]
    Q --> C[Consumer]
    C --> M[Metrics: queue, latency, capacity]
    M --> A
    A -->|Accept| Q
    A -->|Slow down / Reject| P
~~~

Backpressure cần được thiết kế ở đúng ranh giới. Nếu chỉ giới hạn tại gateway nhưng một service nội bộ vẫn tạo hàng đợi không giới hạn, áp lực chỉ bị chuyển sâu hơn vào hệ thống. Nếu chỉ consumer giảm concurrency nhưng producer vẫn giữ hàng nghìn request đang chờ trong memory, hệ thống vẫn có thể cạn tài nguyên.

## 2. Phân biệt backpressure với các cơ chế liên quan

Các cơ chế sau thường phối hợp nhưng giải quyết những vấn đề khác nhau:

| Cơ chế | Mục tiêu | Ví dụ |
|---|---|---|
| Backpressure | Điều chỉnh tốc độ producer theo capacity của consumer | Consumer giảm demand hoặc trả tín hiệu tạm hoãn |
| Rate limiting | Giới hạn tốc độ request theo quota hoặc chính sách | Tối đa 100 request/giây cho một client |
| Concurrency limiting | Giới hạn số công việc đồng thời | Tối đa 40 request đang xử lý |
| Admission control | Quyết định có nhận công việc mới hay không | Chỉ nhận khi queue và pool còn headroom |
| Load shedding | Loại bỏ công việc ít ưu tiên khi quá tải | Từ chối báo cáo nặng để giữ checkout |
| Circuit breaker | Ngừng gọi dependency đang lỗi để tránh khuếch đại | Mở mạch khi tỷ lệ lỗi dependency cao |
| Flow control ở transport | Điều chỉnh lượng dữ liệu truyền trên kết nối | TCP receive window hoặc HTTP/2 stream window |

Rate limit có thể cố định theo quota dù service còn capacity. Backpressure thường phản ánh năng lực xử lý động. Concurrency limit bảo vệ số việc đang chạy; rate limit bảo vệ tốc độ đến. Admission control dùng một hoặc nhiều tín hiệu để chấp nhận hoặc từ chối. Load shedding là hành động giảm tải khi đã cần ưu tiên một phần công việc.

Không nên dùng các tên gọi thay thế cho nhau trong dashboard hoặc hợp đồng API. Người vận hành cần biết request bị từ chối vì quota của caller, vì service đang bão hòa hay vì dependency đang không sẵn sàng.

## 3. Vì sao hàng đợi phải có giới hạn?

Hàng đợi hấp thụ biến động ngắn hạn, nhưng không tạo thêm năng lực xử lý. Nếu tốc độ đến dài hạn cao hơn tốc độ hoàn tất, backlog sẽ tăng cho đến khi chạm giới hạn tài nguyên hoặc thời hạn nghiệp vụ.

Gọi:

- \(\lambda\): tốc độ công việc đến.
- \(\mu\): tốc độ công việc được hoàn tất.
- \(Q\): số công việc đang chờ.

Tốc độ tăng backlog gần đúng:

\[
\text{Net queue growth} = \lambda - \mu
\]

Nếu producer gửi 180 message/giây và consumer hoàn tất 150 message/giây, backlog tăng ròng khoảng 30 message/giây. Một queue không giới hạn sẽ biến phần chênh lệch này thành thời gian chờ và memory tiêu thụ ngày càng lớn.

Định luật Little liên hệ số công việc trung bình trong hệ thống với tốc độ đến và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó L là số công việc trung bình trong hệ thống, λ là tốc độ đến trung bình và W là thời gian trung bình một công việc ở trong hệ thống. Khi thời gian chờ tăng, số request đang tồn tại cũng tăng nếu tốc độ đến giữ nguyên. Vì vậy, giới hạn queue và concurrency là biện pháp bảo vệ tài nguyên, không chỉ là cách làm giảm một con số dashboard.

### 3.1. Chọn giới hạn queue

Giới hạn queue cần dựa trên:

- Bộ nhớ trung bình và tối đa mỗi request/message.
- Thời hạn nghiệp vụ và latency budget.
- Tốc độ xử lý ở mức capacity an toàn.
- Mức burst cần hấp thụ.
- Số consumer và khả năng scale.
- Số lượng queue/partition và tổng memory có thể dùng.

Queue chứa 10.000 message nhỏ có thể khác rất xa queue chứa 10.000 payload lớn. Nên giới hạn cả số lượng và byte khi hệ thống hỗ trợ. Đối với công việc có deadline, cũng nên giới hạn tuổi tối đa; một message đã quá hạn có thể không còn giá trị dù queue vẫn còn chỗ.

### 3.2. Queue đầy phải có chính sách rõ

Khi queue đạt giới hạn, hệ thống có thể:

- Từ chối công việc mới ngay.
- Tạm dừng producer hoặc consumer intake.
- Chờ một khoảng ngắn trong giới hạn deadline.
- Ghi công việc vào storage bền vững có quota riêng.
- Loại bỏ công việc ít ưu tiên theo chính sách được công bố.

Không nên âm thầm loại bỏ công việc quan trọng. Nếu chọn drop, cần xác định loại công việc nào được phép bỏ, ghi nhận metric và có cơ chế thông báo hoặc xử lý bù.

## 4. Admission control ở đâu?

Admission control quyết định một công việc có được đi vào phần xử lý đắt đỏ hay không. Nó có thể đặt ở nhiều lớp:

| Vị trí | Tín hiệu có thể dùng | Hành động |
|---|---|---|
| API gateway | Quota, request rate, tenant, upstream health | 429, 503, giới hạn concurrency |
| Application server | In-flight count, thread pool, memory, deadline | Từ chối sớm hoặc xếp hàng có giới hạn |
| Service nội bộ | Dependency latency, pool wait, queue age | Giảm concurrency hoặc từ chối lời gọi mới |
| Message producer | Broker quota, partition pressure, ack latency | Pause, giảm batch hoặc chờ xác nhận |
| Consumer | Queue lag, processing time, downstream capacity | Giảm poll, pause partition hoặc giảm demand |
| Database access layer | Connection pool, lock wait, query queue | Giới hạn truy vấn và từ chối sớm |

Admission control càng gần nguồn tạo công việc càng có thể tránh tiêu thụ tài nguyên không cần thiết ở các lớp phía trước. Tuy nhiên, gateway không phải lúc nào cũng biết capacity thực của database hoặc từng partition. Có thể cần tín hiệu tổng hợp từ các lớp bên trong, nhưng tránh tạo một control loop quá nhạy hoặc phụ thuộc vào metric trễ.

### 4.1. Chấp nhận có điều kiện

Một hệ thống có thể chấp nhận request nhẹ nhưng từ chối request nặng khi capacity giảm. Ví dụ, vẫn phục vụ tra cứu trạng thái đơn hàng nhưng tạm từ chối export báo cáo lớn. Điều này cần phân loại operation và xác định priority trước khi quá tải xảy ra.

### 4.2. Deadline-aware admission

Nếu thời gian chờ dự kiến cộng thời gian xử lý vượt deadline của request, nhận request vào queue chỉ làm lãng phí tài nguyên. Admission control có thể từ chối sớm với tín hiệu retry phù hợp hoặc chuyển sang xử lý bất đồng bộ nếu hợp đồng hỗ trợ.

Không hứa thời điểm hoàn tất nếu hệ thống không có cơ sở dự báo đáng tin cậy. Nếu trả accepted cho job bất đồng bộ, phải lưu job bền vững trước khi xác nhận.

## 5. Các cách tạo backpressure

### 5.1. Bounded queue

Giới hạn số lượng hoặc byte được phép chờ. Khi đầy, producer phải chờ hoặc nhận kết quả từ chối. Cách này ngăn backlog chiếm hết memory.

### 5.2. Pull-based consumption

Consumer chủ động lấy công việc khi có capacity. Ví dụ, worker chỉ poll thêm message khi số việc đang xử lý thấp hơn concurrency limit. Pull-based không tự động giải quyết mọi vấn đề nếu consumer prefetch quá nhiều hoặc broker/client buffer không giới hạn.

### 5.3. Demand signaling

Trong mô hình reactive stream, consumer yêu cầu một lượng phần tử cụ thể. Producer chỉ phát trong phạm vi demand. Khi consumer giảm demand về 0, producer tạm dừng phát dữ liệu cho đến khi có yêu cầu mới.

### 5.4. Pause/resume

Consumer có thể pause partition hoặc subscription khi downstream bão hòa rồi resume khi capacity phục hồi. Cần theo dõi lag trong thời gian pause và bảo đảm không vượt retention hoặc deadline của message.

### 5.5. Blocking có giới hạn

Producer có thể chờ queue có chỗ trống trong một khoảng ngắn. Chờ phải có deadline và không giữ thread/connection quá lâu. Nếu hết thời gian, trả tín hiệu từ chối hoặc lên lịch lại theo hợp đồng.

### 5.6. Từ chối sớm

Khi không có capacity hoặc request không thể hoàn tất trong deadline, từ chối trước khi thực hiện công việc đắt đỏ. Từ chối sớm thường bảo vệ hệ thống tốt hơn việc nhận rồi để request timeout sau một thời gian dài.

## 6. Giới hạn concurrency và connection

Giới hạn concurrency bảo vệ tài nguyên đang được sử dụng đồng thời. Một service có thể đặt giới hạn riêng cho:

- Request tổng thể.
- Request theo route hoặc loại operation.
- Lời gọi đến từng dependency.
- Connection database.
- Worker hoặc message handler.
- Job nặng và tác vụ nền.

Giới hạn cần dựa trên benchmark và headroom, không chỉ số thread hoặc số connection tối đa cấu hình được. Tăng concurrency quá cao có thể làm database lock, memory và context switching tăng, khiến throughput thực giảm.

### 6.1. Bulkhead

Bulkhead chia tài nguyên thành các pool hoặc quota riêng để một nhóm công việc không chiếm hết capacity của nhóm khác. Ví dụ, checkout có pool riêng với báo cáo; tenant lớn có quota riêng; dependency chậm không được giữ toàn bộ worker của service.

### 6.2. Chọn giới hạn theo dependency

Một API có thể xử lý 500 request đồng thời nhưng database chỉ chịu được 80 query đồng thời ở latency mục tiêu. Giới hạn tổng request không đủ; cần giới hạn concurrency ở đường gọi database và có queue nhỏ, hữu hạn phía trước.

### 6.3. Tránh giữ tài nguyên khi chờ

Nếu request chờ slot trong pool trong thời gian dài, nó vẫn có thể giữ connection HTTP, memory, context hoặc lock. Admission control nên diễn ra trước khi chiếm các tài nguyên đắt đỏ nếu có thể.

## 7. Rate limit, token bucket và leaky bucket

Rate limiting đặt giới hạn tốc độ phát request. Hai thuật toán phổ biến:

### 7.1. Token bucket

Bucket tích lũy token theo tốc độ xác định đến một mức tối đa. Mỗi request tiêu thụ token; nếu không còn token, request phải chờ hoặc bị từ chối. Cơ chế này cho phép burst ngắn trong giới hạn bucket nhưng kiểm soát tốc độ trung bình.

Ví dụ, bucket có dung lượng 60 token và nạp 10 token/giây có thể cho phép burst tối đa 60 request nếu bucket đầy, sau đó duy trì khoảng 10 request/giây về dài hạn.

### 7.2. Leaky bucket

Request được xếp vào hàng và xử lý với tốc độ đều. Nếu hàng đầy, request mới bị từ chối hoặc chờ theo chính sách. Cơ chế này làm phẳng burst nhưng cần giới hạn queue và deadline.

### 7.3. Rate limit theo quota và theo capacity

Quota cố định có thể áp dụng theo API key, tenant, user hoặc loại plan. Backpressure theo capacity có thể thay đổi theo trạng thái service. Nếu gộp hai loại, tín hiệu trả về cần nói rõ caller bị giới hạn quota hay service đang tạm quá tải.

Không chỉ rate limit ở gateway nếu một tenant có thể tạo nhiều loại request với chi phí rất khác nhau. Có thể dùng cost unit hoặc quota riêng theo operation, nhưng phải giải thích được cho caller và đo được trong hệ thống.

## 8. Adaptive concurrency và tín hiệu độ trễ

Một số hệ thống điều chỉnh concurrency dựa trên latency hoặc tín hiệu queue. Khi latency của dependency tăng, giảm số lời gọi đồng thời có thể ngăn việc tạo thêm request chờ. Khi latency ổn định, giới hạn có thể tăng dần.

Một bộ điều khiển thích ứng cần:

- Tín hiệu đủ mới và có độ phân giải phù hợp.
- Giới hạn tối thiểu và tối đa.
- Tốc độ tăng/giảm có kiểm soát.
- Cửa sổ quan sát và hysteresis để tránh dao động.
- Phân tách theo dependency hoặc loại request khi chi phí khác nhau.
- Cơ chế fallback khi metric bị thiếu.

Không nên điều chỉnh concurrency quá nhanh theo một spike đơn lẻ. Nếu giới hạn giảm sâu rồi tăng mạnh liên tục, throughput và latency có thể dao động. Kiểm thử cần tạo latency biến động, lỗi telemetry và dependency phục hồi chậm để xem bộ điều khiển có ổn định không.

## 9. Load shedding và ưu tiên công việc

Khi hệ thống không thể xử lý mọi request, load shedding loại bỏ hoặc trì hoãn một phần công việc để bảo vệ chức năng quan trọng.

Có thể phân loại:

- Critical: thao tác cốt lõi cần giữ, ví dụ xác nhận giao dịch hoặc cập nhật trạng thái quan trọng.
- Important: thao tác cần thiết nhưng có thể chậm, ví dụ tra cứu lịch sử.
- Best effort: recommendation, analytics hoặc tác vụ có thể chạy lại.
- Background: báo cáo, tổng hợp hoặc công việc batch có thể trì hoãn.

Ưu tiên cần được xác định trước, có giới hạn và tránh starvation. Nếu mọi tenant đều gắn request là critical, cơ chế ưu tiên không còn ý nghĩa. Cũng cần bảo đảm thao tác best effort bị từ chối có thể được lên lịch lại nếu nghiệp vụ yêu cầu.

### 9.1. Graceful degradation

Khi thiếu capacity, hệ thống có thể bỏ tính năng tùy chọn nhưng vẫn duy trì luồng chính. Ví dụ, checkout tiếp tục hoạt động nhưng tạm không hiển thị recommendation; tra cứu trạng thái vẫn hoạt động nhưng export bị hoãn.

Phản hồi cho caller phải thể hiện phần nào đã hoàn tất, phần nào bị bỏ hoặc đang chờ. Không trả success chung nếu một phần quan trọng của nghiệp vụ chưa xảy ra.

### 9.2. Không drop tùy tiện

Đối với thanh toán, đơn hàng, event đã commit hoặc dữ liệu cần audit, drop âm thầm có thể gây mất nghiệp vụ. Cần lưu durable intent, trả job ID hoặc đưa vào dead-letter có quy trình xử lý. Load shedding chỉ loại công việc được phép loại theo hợp đồng.

## 10. Tín hiệu trả về cho phía gọi

Một tín hiệu backpressure cần cho caller biết:

1. Request có được chấp nhận hay chưa.
2. Nếu bị từ chối, nguyên nhân thuộc quota, service overload hay dependency unavailable.
3. Có thể retry hay không.
4. Nên chờ bao lâu hoặc theo chính sách nào.
5. Retry cần giữ operation ID hoặc idempotency key nào.
6. Có endpoint tra cứu trạng thái nếu kết quả chưa rõ hay không.

Thông điệp nên ổn định, có mã lỗi máy đọc được và hướng dẫn cho người vận hành. Không chỉ dựa vào nội dung văn bản tự do.

### 10.1. HTTP 429 và 503

- **429 Too Many Requests:** thường dùng khi caller vượt giới hạn request hoặc quota áp dụng cho caller.
- **503 Service Unavailable:** dùng khi service tạm thời không thể phục vụ, chẳng hạn đang quá tải hoặc không sẵn sàng.
- **Retry-After:** có thể chỉ ra thời gian chờ theo số giây hoặc thời điểm HTTP-date khi server có cơ sở đưa ra hướng dẫn.

Không dùng 429 cho mọi lỗi quá tải nội bộ nếu caller không vi phạm quota; 503 có thể diễn đạt tình trạng service tạm thời không có capacity tốt hơn. Cách chọn status cần nhất quán với API contract và gateway.

Ví dụ response minh họa:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://api.example.test/problems/temporary-overload",
  "title": "Service temporarily overloaded",
  "status": 503,
  "code": "TEMPORARY_OVERLOAD",
  "retryable": true,
  "requestId": "req-7f21",
  "operationId": "op-91a2"
}
~~~

Đây là ví dụ hợp đồng. Không đặt Retry-After tùy tiện nếu server không thể ước lượng thời điểm capacity phục hồi. Nếu không có ước lượng, caller vẫn có thể dùng exponential backoff với jitter theo tài liệu API.

### 10.2. gRPC

gRPC có thể dùng RESOURCE_EXHAUSTED cho giới hạn tài nguyên hoặc quota, và UNAVAILABLE cho service tạm thời không sẵn sàng. Retry policy có thể dùng metadata hoặc retry information theo nền tảng. Caller cần phân biệt lỗi có thể retry với lỗi không nên retry và tuân thủ deadline.

### 10.3. Message broker

Với message processing, backpressure có thể thể hiện qua pause/resume, giảm prefetch, giảm consumer concurrency hoặc không ack cho đến khi xử lý xong. Broker-specific flow control và redelivery cần được kiểm thử theo hợp đồng của broker.

Không ack message chỉ để làm queue depth giảm nếu side effect chưa commit. Nếu consumer cần từ chối message, xác định rõ nack/requeue, dead-letter và retry limit.

### 10.4. Streaming và reactive protocols

Trong stream, consumer có thể yêu cầu số phần tử hoặc byte tiếp theo. Producer cần tôn trọng demand và dừng phát khi không còn capacity. Với HTTP/2, TCP hoặc stream API, flow control ở tầng transport giới hạn buffer truyền dữ liệu nhưng không thay thế admission control cho công việc nghiệp vụ.

## 11. Caller phải phản ứng thế nào?

Server phát tín hiệu nhưng caller phải thực hiện chính sách tương ứng. Một caller tốt:

- Phân loại lỗi theo status/code, không chỉ theo exception chung.
- Tôn trọng Retry-After khi có.
- Dùng exponential backoff và jitter khi retry.
- Giữ idempotency key cho cùng thao tác logic.
- Giới hạn số lần retry và tổng deadline.
- Giảm concurrency khi nhận tín hiệu overload lặp lại.
- Không retry lỗi validation hoặc lỗi nghiệp vụ không thể tự phục hồi.
- Dùng circuit breaker hoặc tạm ngừng gọi dependency khi cần.
- Ghi nhận request ID và trạng thái để hỗ trợ đối soát.

Ví dụ backoff minh họa:

\[
\text{delay}_n = \min(\text{maxDelay},\text{baseDelay}\times 2^n) + \text{jitter}
\]

Jitter cần được giới hạn để tổng delay không vượt deadline. Nếu server trả Retry-After, caller cần kết hợp hướng dẫn đó với retry budget và deadline; không tạo retry đồng bộ cho hàng nghìn client cùng một thời điểm.

### 11.1. Không retry mù thao tác có side effect

Nếu caller nhận timeout hoặc 503 sau khi server có thể đã commit, retry cùng key hoặc tra cứu operation ID trước khi tạo thao tác mới. Tín hiệu overload không tự chứng minh request chưa được thực hiện.

### 11.2. Retry budget

Đặt ngân sách retry theo operation, dependency hoặc client. Khi hết budget, trả lỗi cuối hoặc chuyển sang quy trình bất đồng bộ. Theo dõi tỷ lệ attempt gốc so với attempt retry; nếu retry chiếm phần lớn traffic, hệ thống có thể đang tự khuếch đại quá tải.

### 11.3. Giảm concurrency

Caller có thể giảm số request đồng thời sau nhiều tín hiệu backpressure, rồi tăng dần khi thành công ổn định. Tăng lại quá nhanh có thể tạo dao động. Cần quy định tốc độ phục hồi và cách xử lý nhiều caller cùng lúc.

## 12. Backpressure trong chuỗi nhiều service

Một request có thể đi qua gateway, service A, service B, database và broker. Nếu B chậm, A có thể tích tụ request chờ B. Nếu A vẫn nhận traffic từ gateway, queue nội bộ tăng; gateway chỉ thấy A còn trả lời nên không biết áp lực đang dồn sâu bên trong.

Backpressure cần truyền ngược theo chuỗi:

1. B báo A rằng capacity giảm hoặc từ chối lời gọi mới.
2. A giảm concurrency gọi B và giới hạn queue chờ B.
3. A trả tín hiệu phù hợp cho gateway hoặc caller.
4. Gateway/caller giảm tốc hoặc trả lỗi có hướng dẫn.
5. Khi B phục hồi, A tăng lưu lượng dần theo giới hạn.

~~~mermaid
flowchart LR
    U[Caller] --> G[Gateway]
    G --> A[Service A]
    A --> B[Service B]
    B --> D[(Database)]
    D -. pressure .-> B
    B -. backpressure .-> A
    A -. backpressure .-> G
    G -. 429 / 503 / retry guidance .-> U
~~~

Không để mọi service retry độc lập. Retry tại nhiều lớp có thể nhân số request theo cấp số nhân. Xác định lớp chịu trách nhiệm retry và truyền deadline, correlation ID, idempotency key xuyên suốt.

### 12.1. Timeout budget

Deadline tổng thể của caller cần được truyền xuống các service. Mỗi bước chỉ dùng một phần budget và không tiếp tục công việc nếu deadline đã hết, trừ khi công việc đã được chấp nhận bền vững để xử lý bất đồng bộ.

### 12.2. Backpressure và circuit breaker

Backpressure điều chỉnh lượng công việc; circuit breaker ngăn tiếp tục gọi dependency đang thất bại. Khi dependency phục hồi, half-open probe có thể kiểm tra trước khi tăng traffic. Hai cơ chế nên phối hợp để tránh vừa gửi nhiều request vào dependency chưa khỏe vừa giữ queue nội bộ quá lớn.

## 13. Ưu tiên và công bằng giữa caller

Nếu một caller chiếm phần lớn capacity, các caller khác có thể bị starvation. Có thể áp dụng quota hoặc concurrency riêng theo tenant, client, operation class hoặc priority.

Một chính sách công bằng cần:

- Giới hạn tối đa theo caller hoặc nhóm.
- Bảo đảm phần capacity tối thiểu cho luồng quan trọng.
- Không cho một tenant tạo queue không giới hạn.
- Có cơ chế ưu tiên nhưng không để nhóm thấp ưu tiên bị đói vô thời hạn.
- Theo dõi tỷ lệ từ chối và latency theo nhóm.

Không đưa ID tùy ý của từng người dùng vào metric label nếu tạo cardinality quá cao. Dùng nhóm tenant hoặc tier có tập giá trị hữu hạn, còn ID cụ thể đặt trong log/trace có kiểm soát.

## 14. Thiết kế tín hiệu API nhất quán

Một API contract tốt nên định nghĩa:

| Trường | Ý nghĩa |
|---|---|
| HTTP/gRPC status | Nhóm kết quả ở tầng giao thức |
| Error code | Mã ổn định để client phân loại |
| Retryable | Có được phép thử lại theo hợp đồng không |
| Retry guidance | Retry-After hoặc chính sách backoff |
| Request ID | Tra cứu log và trace |
| Operation ID | Tra cứu trạng thái thao tác logic |
| Idempotency key | Nhận diện retry của cùng thao tác |
| Scope | Quota, tenant, route, dependency hoặc service overload |
| Detail | Giải thích an toàn, không lộ thông tin nội bộ nhạy cảm |

Không trả thông tin nội bộ như hostname private, stack trace, topology hoặc trạng thái bảo mật cho caller không có quyền. Mã lỗi cần ổn định qua các phiên bản để client không phụ thuộc vào câu chữ.

### 14.1. Accepted không đồng nghĩa completed

API bất đồng bộ có thể trả accepted khi đã lưu job bền vững. Response cần job/operation ID và cách truy vấn. Nếu queue đầy và job chưa được lưu, không trả accepted rồi âm thầm bỏ việc.

### 14.2. Retry guidance không phải cam kết tuyệt đối

Retry-After là hướng dẫn về thời điểm thử lại, không bảo đảm service chắc chắn khỏe tại thời điểm đó. Caller vẫn cần deadline, retry budget và xử lý lỗi tiếp theo.

## 15. Quan sát backpressure

Cần đo cả áp lực ở phía nhận và phản ứng ở phía gửi.

### 15.1. Chỉ số phía service nhận

- Queue depth, queue bytes và oldest item age.
- Ingress rate, completion rate và net growth.
- In-flight request và active concurrency.
- Admission accepted/rejected/deferred count.
- Tỷ lệ 429, 503 hoặc RESOURCE_EXHAUSTED theo error code.
- Thời gian chờ admission và queue wait.
- Thread pool, connection pool, memory, CPU và throttling.
- Retry từ downstream và số attempt trên một operation.
- Load shedding theo priority và tenant group.

### 15.2. Chỉ số phía caller

- Số tín hiệu backpressure nhận được.
- Retry rate và retry budget consumed.
- Thời gian chờ theo Retry-After/backoff.
- Concurrency hiện tại và tốc độ điều chỉnh.
- Số request cuối cùng thành công/thất bại.
- Số operation pending hoặc unknown.

### 15.3. Chỉ số end-to-end

- SLI thành công và latency đầu cuối.
- p50/p95/p99 theo operation.
- Thời gian queue-to-completion.
- Error budget burn rate.
- Backlog drain time sau khi tải giảm.
- Dữ liệu bị mất, duplicate hoặc hết hạn.

Tỷ lệ từ chối tăng không nhất thiết là lỗi nếu hệ thống đang bảo vệ chức năng cốt lõi và caller nhận tín hiệu đúng. Cần đánh giá cùng SLI, tính công bằng, thời gian phục hồi và số công việc bị bỏ.

## 16. Thiết kế kịch bản kiểm thử backpressure

Mỗi kịch bản cần có giả thuyết, workload, giới hạn capacity, tín hiệu mong đợi, hành vi caller và tiêu chí kết thúc.

| Kịch bản | Cách thực hiện | Điều cần xác minh |
|---|---|---|
| Burst ngắn | Tăng arrival rate vượt capacity trong thời gian ngắn | Queue bị giới hạn, burst được hấp thụ hoặc từ chối có kiểm soát |
| Quá tải kéo dài | Giữ arrival rate cao hơn completion rate | Backlog không tăng vô hạn, caller giảm tốc hoặc nhận tín hiệu |
| Dependency chậm | Tăng latency của database hoặc provider | Concurrency và queue phía gọi bị giới hạn |
| Consumer dừng | Tạm dừng worker trong khi producer tiếp tục | Pause/reject, queue limit và redelivery |
| Caller bỏ qua tín hiệu | Cấu hình client retry ngay sau 503/429 | Phát hiện retry storm và chứng minh budget bảo vệ |
| Nhiều tenant | Một tenant phát burst lớn | Quota/fairness bảo vệ tenant khác |
| Ưu tiên công việc | Trộn critical và best-effort workload | Critical path được bảo vệ, best effort bị trì hoãn rõ |
| Telemetry chậm/mất | Làm trễ metric dùng cho adaptive control | Bộ điều khiển có fallback an toàn |
| Capacity phục hồi | Khôi phục dependency và tăng completion rate | Caller tăng tải dần, queue drain trong mục tiêu |
| Retry đồng loạt | Nhiều caller cùng nhận tín hiệu và thử lại | Jitter phân tán retry, không tạo spike thứ hai |

### 16.1. Baseline

Ghi request rate, completion rate, latency, queue, in-flight, pool usage và error rate ở tải đại diện. Xác định capacity an toàn và headroom trước khi tạo quá tải.

### 16.2. Tạo áp lực có kiểm soát

Tăng arrival rate theo từng bậc hoặc làm chậm một dependency. Xác nhận queue và concurrency chạm ngưỡng dự kiến, sau đó quan sát admission control. Không tăng tải vô hạn; đặt ngưỡng dừng theo memory, disk, queue age và SLI.

### 16.3. Kiểm tra phản ứng caller

Caller phải phân loại tín hiệu, tuân thủ Retry-After hoặc backoff, giữ idempotency key và giảm concurrency theo chính sách. Ghi offered load so với achieved load để biết caller có thực sự giảm tốc.

### 16.4. Phục hồi

Khôi phục dependency hoặc tăng capacity theo từng bước. Theo dõi queue drain, oldest age, retry rate và SLI. Nếu tất cả caller cùng tăng concurrency ngay khi một request thành công, có thể xuất hiện dao động tải; kiểm tra khả năng tăng dần và hysteresis.

## 17. Tiêu chí đạt

Tiêu chí cần được đặt trước và phù hợp với SLO của dịch vụ:

- Queue và buffer có giới hạn theo số lượng hoặc byte.
- Admission control từ chối hoặc trì hoãn trước khi tài nguyên cạn.
- Caller nhận được status/code và retry guidance nhất quán.
- Caller không retry lỗi không thể phục hồi hoặc vượt retry budget.
- Retry cùng thao tác giữ idempotency key và không tạo side effect trùng.
- Concurrency và connection pool không vượt ngưỡng an toàn.
- Luồng critical vẫn đáp ứng SLI trong khi best-effort bị giảm tải.
- Backlog không tăng vô hạn và được drain trong thời hạn.
- Khi capacity phục hồi, caller tăng tải dần và không tạo retry storm.
- Không có công việc được xác nhận accepted nhưng bị mất.
- Metrics, logs và traces đủ để giải thích quyết định admission và phản ứng caller.

Không yêu cầu error rate bằng 0 trong mọi thử nghiệm overload. Một hệ thống có thể từ chối có kiểm soát và vẫn đạt mục tiêu độ tin cậy nếu chức năng quan trọng được bảo vệ, caller hiểu tín hiệu và công việc có thể retry hoặc xử lý lại an toàn.

## 18. Ví dụ hoàn chỉnh: checkout và báo cáo cùng dùng một dependency

Giả sử checkout và báo cáo cùng gọi database. Khi báo cáo lớn chạy đồng thời, connection pool và I/O database tăng cao, làm checkout chậm.

### 18.1. Thiết kế

- Checkout được xếp priority cao.
- Báo cáo là best effort và có thể trì hoãn.
- Có concurrency limit riêng cho query báo cáo.
- Queue báo cáo có giới hạn và job ID.
- API checkout có admission control theo pool wait và latency.
- Caller báo cáo hiểu 429/503 hoặc trạng thái deferred theo hợp đồng.

### 18.2. Tạo áp lực

1. Chạy workload checkout ở mức đại diện.
2. Tăng số job báo cáo và độ phức tạp truy vấn.
3. Theo dõi pool wait, database latency, checkout p95/p99 và queue báo cáo.
4. Khi đạt ngưỡng, giới hạn concurrency báo cáo và từ chối/hoãn job mới.
5. Xác minh checkout vẫn nằm trong SLO.
6. Khôi phục database capacity và cho queue báo cáo xử lý dần.

### 18.3. Tiêu chí đạt minh họa

- Checkout không bị starvation do báo cáo.
- Queue báo cáo không tăng vượt giới hạn.
- Caller báo cáo nhận job ID hoặc tín hiệu từ chối rõ ràng.
- Retry không tạo job trùng.
- Database pool wait và latency trở lại baseline.
- Job được chấp nhận cuối cùng hoàn tất hoặc có trạng thái lỗi rõ.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Queue không giới hạn | Memory và latency tăng đến khi hệ thống sụp | Giới hạn số lượng, byte và tuổi công việc |
| Chỉ rate limit ở gateway | Áp lực tích tụ ở service nội bộ | Backpressure xuyên suốt chuỗi dependency |
| Trả 503 nhưng caller retry ngay | Retry storm | Retry-After, backoff, jitter và budget |
| Dùng 429 cho mọi overload | Caller hiểu sai quota và phản ứng sai | Phân biệt quota với service capacity |
| Ack message trước commit | Mất công việc khi consumer dừng | Ack sau commit hoặc transaction phù hợp |
| Chờ trong queue lâu hơn deadline | Tốn tài nguyên cho request không thể hoàn tất | Deadline-aware admission |
| Tăng concurrency để xử lý backlog | Tạo thêm contention và làm throughput giảm | Đo capacity và tăng có kiểm soát |
| Load shedding không theo priority | Tác vụ quan trọng có thể bị loại | Phân loại nghiệp vụ và kiểm tra fairness |
| Retry ở nhiều lớp | Số attempt nhân lên | Chính sách retry thống nhất |
| Không đo phản ứng caller | Chỉ biết server đã từ chối | Theo dõi offered/achieved load và retry |
| Tăng tải lại ngay khi phục hồi | Hệ thống dao động và quá tải lần nữa | Hysteresis và gradual ramp-up |

## 20. Checklist trước khi kết luận

- [ ] Đã xác định producer, consumer và ranh giới backpressure.
- [ ] Queue/buffer có giới hạn số lượng, byte và tuổi phù hợp.
- [ ] Admission control dùng tín hiệu capacity có ý nghĩa.
- [ ] Concurrency và connection được giới hạn theo dependency.
- [ ] Có quota hoặc fairness theo caller/tenant khi cần.
- [ ] Load shedding chỉ áp dụng cho loại công việc được phép.
- [ ] HTTP/gRPC/message signal có mã và ý nghĩa ổn định.
- [ ] Retry-After hoặc backoff policy được tài liệu hóa.
- [ ] Caller dùng jitter, retry budget, deadline và idempotency.
- [ ] Không ack hoặc báo accepted trước khi công việc được lưu bền vững.
- [ ] Backpressure truyền ngược qua các service, không chỉ ở gateway.
- [ ] Circuit breaker, bulkhead và backpressure phối hợp đúng.
- [ ] Metrics đo cả phía nhận, phía gọi và kết quả end-to-end.
- [ ] Đã thử burst, overload kéo dài, dependency chậm và caller retry sai.
- [ ] Sau phục hồi, backlog drain và caller tăng tải dần.
- [ ] Công việc quan trọng không mất, không duplicate và SLI/SLO được khôi phục.

Backpressure giúp hệ thống điều chỉnh lượng công việc theo năng lực xử lý thực tế. Queue hữu hạn, admission control, concurrency limit và load shedding bảo vệ tài nguyên; tín hiệu trả về cho caller cho biết nên chờ, giảm tốc, retry hay tra cứu trạng thái. Cơ chế chỉ hoàn chỉnh khi caller tuân thủ tín hiệu, retry có giới hạn và side effect an toàn. Kiểm thử cần quan sát cả hai phía, đo backlog và SLI/SLO trong lúc quá tải, rồi xác minh hệ thống phục hồi mà không mất hoặc nhân đôi công việc.
