# Phản hồi quá tải và hướng dẫn client giảm nhịp gửi

## 1. Overload response là một phần của quản lý tài nguyên

Khi request đến nhanh hơn khả năng xử lý, service phải bảo vệ CPU, heap, thread, socket, connection pool và các dependency. Nếu cứ nhận thêm request rồi để chúng chờ trong queue, service có thể giữ ngày càng nhiều object và resource trong khi latency tăng. Cuối cùng, request timeout, retry tiếp tục làm tải tăng và service có thể mất khả năng phục hồi.

Một overload response được thiết kế tốt giúp:

- Từ chối sớm trước khi cấp phát resource đắt đỏ.
- Phân biệt quota của caller với capacity dùng chung của service.
- Cung cấp thời điểm hoặc tín hiệu để client giảm nhịp.
- Ngăn client retry đồng loạt và tạo retry storm.
- Giữ lại capacity cho health check, cleanup và traffic quan trọng.
- Cho phép client kết thúc request có kiểm soát khi không còn đủ deadline.

Overload response không tự tạo thêm capacity. Nó là một phần của admission control và backpressure: server báo rằng request hiện tại chưa thể được nhận, còn client điều chỉnh tốc độ hoặc concurrency để hệ thống trở lại trạng thái ổn định.

## 2. Phân biệt quota của caller và overload của service

Hai tình huống có thể cùng dẫn tới việc từ chối request nhưng cần tín hiệu khác nhau.

| Tình huống | Ví dụ | Tín hiệu HTTP thường dùng | Phạm vi client nên giảm tải |
|---|---|---|---|
| Caller vượt quota | Một API key gửi quá nhiều request trong cửa sổ thời gian | 429 Too Many Requests | API key, tenant, user hoặc route bị giới hạn |
| Service thiếu capacity tạm thời | Worker pool đầy, downstream chậm, service đang shed load | 503 Service Unavailable | Origin/service hoặc workload class liên quan |
| Payload vượt giới hạn | Upload vượt max body size | 413 Content Too Large | Sửa payload; không retry nguyên request |
| Request không hợp lệ | Thiếu field hoặc sai format | 400 Bad Request | Sửa request; retry không giải quyết |
| Không có quyền | Credential thiếu permission | 401/403 | Sửa authentication/authorization; không retry mù |
| Gateway chờ upstream quá lâu | Upstream timeout | 504 Gateway Timeout | Chỉ retry nếu operation an toàn và còn deadline |

Không trả 429 cho mọi trường hợp queue nội bộ đầy nếu caller không vi phạm quota riêng. 429 thường hướng client điều chỉnh tốc độ trong phạm vi identity hoặc quota bị áp dụng. 503 phù hợp hơn khi service không thể nhận thêm tải dùng chung.

Tương tự, không trả 503 để che một request sai payload. Client cần biết lỗi có thể khắc phục bằng cách chờ hay phải sửa input.

## 3. 429 Too Many Requests

429 biểu thị server từ chối request vì client đã gửi quá nhiều request trong một khoảng thời gian hoặc vượt quota được áp dụng.

Quota có thể được tính theo:

- API key hoặc access token.
- User hoặc tenant.
- IP/network identity.
- Endpoint hoặc nhóm endpoint.
- Operation cost class.
- Tổng hợp nhiều dimension, ví dụ tenant và route.

Response nên nói rõ quota scope ở mức không tiết lộ thông tin nhạy cảm. Ví dụ, client có thể biết quota áp dụng cho API key hiện tại hoặc tenant hiện tại, nhưng không cần nhận thông tin về quota của tenant khác.

Khi có thể, trả thêm Retry-After để client biết thời điểm nên thử lại. Client vẫn phải có backoff, jitter và retry budget vì nhiều request có thể cùng nhận một thời điểm reset.

429 không đồng nghĩa request đã được xếp hàng. Nếu API không có hợp đồng queueing/durable acceptance riêng, client nên coi request bị từ chối và chỉ gửi lại khi operation an toàn.

Theo semantics HTTP của 429, response này không được cache. Nếu có proxy hoặc cache tùy chỉnh ở giữa, kiểm tra cấu hình để quota response của một caller không bị phát lại cho caller khác.

## 4. 503 Service Unavailable

503 biểu thị service tạm thời không thể xử lý request. Nguyên nhân có thể là:

- Worker/thread pool đã đạt giới hạn.
- Queue đạt capacity và admission control từ chối.
- Connection pool tới database hoặc downstream đã cạn.
- CPU bị throttling hoặc service đang quá tải.
- Dependency thiết yếu đang unavailable.
- Service đang bảo trì hoặc draining.
- Load shedding được kích hoạt để bảo vệ phần còn lại của hệ thống.

503 nên được trả sớm khi server biết request không thể được nhận trong thời gian phù hợp. Không giữ request trên một thread chỉ để chờ capacity không rõ thời điểm.

Nếu có ước lượng phục hồi, server có thể gửi Retry-After. Nếu chưa biết khi nào capacity trở lại, vẫn có thể trả 503 mà không hứa một thời điểm cụ thể. Client phải dùng backoff có giới hạn và dừng retry khi deadline hoặc retry budget hết.

Không để health endpoint và shutdown/control endpoint bị chặn sau hàng đợi business request. Một service cần giữ đủ capacity cho các thao tác giúp nó phục hồi và được điều phối.

## 5. Retry-After: hướng dẫn thời điểm thử lại

Retry-After là response header có thể biểu diễn:

- Delay tính bằng giây.
- Một HTTP-date chỉ thời điểm thử lại.

Ví dụ delay:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
~~~

Ví dụ HTTP-date:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 04 Dec 2026 12:30:00 GMT
~~~

Header này thường hữu ích với 429 và 503. Client cần đọc cả hai dạng, xử lý header sai hoặc thiếu một cách an toàn và không retry sớm hơn thời điểm server yêu cầu.

Retry-After là hướng dẫn tối thiểu về thời gian chờ, không phải cam kết rằng request chắc chắn thành công sau thời điểm đó. Service vẫn có thể quá tải hoặc quota có thể tiếp tục bị vượt.

Nếu thời điểm Retry-After nằm sau request deadline, client nên kết thúc hoặc trả kết quả pending theo contract. Không kéo dài deadline vô hạn chỉ để tuân theo một lần retry.

### 5.1. Xử lý HTTP-date và clock skew

HTTP-date dựa trên wall clock. Client có thể lệch giờ so với server. Khi parse:

- Dùng thư viện HTTP-date chuẩn thay vì tự parse chuỗi.
- Nếu response có Date header, có thể dùng nó để ước lượng chênh lệch clock khi cần.
- Chuyển thành duration chờ một lần, sau đó dùng monotonic clock cho việc đếm thời gian.
- Clamp giá trị âm về zero và áp dụng giới hạn policy.
- Nếu header không parse được, dùng backoff cục bộ có giới hạn.

Không dùng System.currentTimeMillis() liên tục để đếm thời gian chờ vì wall clock có thể bị điều chỉnh trong lúc request đang chờ.

### 5.2. Kết hợp Retry-After với jitter

Nếu hàng nghìn client cùng nhận Retry-After: 30, tất cả có thể retry gần như cùng lúc sau 30 giây. Thêm jitter sau mốc server yêu cầu để phân tán lần retry:

- Server báo thời điểm sớm nhất được thử lại.
- Client không gửi trước thời điểm đó.
- Client thêm một khoảng random nhỏ sau mốc đó.
- Khoảng jitter nằm trong retry budget và request deadline.
- Nếu không còn đủ thời gian, client dừng retry.

Không thêm jitter âm làm request gửi sớm hơn Retry-After. Không clamp một Retry-After dài xuống thấp hơn giá trị server đã yêu cầu.

## 6. Rate limit headers và quota feedback

Một API có thể công bố thêm quota metadata bằng các RateLimit fields chuẩn hóa trong RFC 9331:

- RateLimit-Limit: giới hạn áp dụng trong policy hiện tại.
- RateLimit-Remaining: lượng quota còn lại được server báo.
- RateLimit-Reset: thời gian còn lại trước khi quota window reset.

Các header này giúp client chủ động giảm tốc độ trước khi nhận 429. Chúng chỉ hữu ích khi server định nghĩa rõ scope, đơn vị, cửa sổ và semantics.

Client cần lưu ý:

- Quota có thể dùng chung giữa nhiều process/client.
- Một response có thể đã cũ khi nhận được vì request khác tiêu thụ quota.
- Remaining không phải reservation cho request kế tiếp.
- Reset không bảo đảm toàn bộ quota sẽ khả dụng nếu có policy khác.
- Header có thể bị proxy loại bỏ hoặc thay đổi.
- Không suy luận quota của identity khác từ response hiện tại.

Nếu API không công bố quota metadata, client vẫn có thể thích nghi dựa trên 429, 503, Retry-After và latency. Không tự giả định một header riêng có semantics chuẩn nếu API chưa định nghĩa.

## 7. Body của overload response

Response body nên có cấu trúc ổn định để client và operator xử lý được. Có thể dùng Problem Details hoặc một schema lỗi nhất quán của API.

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
Cache-Control: no-store
X-Request-Id: req-8f21
~~~

~~~json
{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Request rate limit exceeded",
  "status": 429,
  "detail": "The current API key has reached its request quota.",
  "code": "RATE_LIMITED",
  "retryable": true,
  "scope": "api-key"
}
~~~

Các trường hữu ích:

- Stable machine-readable code.
- HTTP status.
- Request/correlation ID.
- Retryable hint nếu API có contract rõ.
- Scope của quota hoặc overload ở mức an toàn.
- Retry-After trong header, không chỉ trong body.

Không đưa stack trace, hostname nội bộ, tên pool, thread dump, database address hoặc secret vào response. Những chi tiết đó thuộc log/trace nội bộ.

Client không nên quyết định retry chỉ từ chuỗi detail dành cho con người. Dùng status, header và machine-readable code.

## 8. Từ chối sớm trước khi giữ resource

Server nên kiểm tra capacity ở điểm admission trước khi tạo nhiều object hoặc chiếm resource downstream.

Ví dụ thứ tự:

1. Parse phần header nhỏ cần thiết.
2. Xác thực caller và xác định quota scope.
3. Kiểm tra payload size và request deadline.
4. Kiểm tra rate/concurrency/queue budget.
5. Chỉ sau khi được nhận mới cấp phát buffer lớn, lấy connection hoặc submit task.
6. Nếu bước sau thất bại, release reservation và trả response phù hợp.

Không đọc toàn bộ upload vào heap rồi mới trả 413 hoặc 429. Với streaming request, kiểm tra declared Content-Length khi có, nhưng vẫn phải đếm byte thực tế vì header có thể thiếu hoặc không đáng tin.

Admission reservation phải được release nếu request không được enqueue hoặc processing không bắt đầu. Nếu reservation leak, service có thể từ chối request dù capacity thực tế đã được giải phóng.

## 9. Tín hiệu overload nên phản ánh resource bị nghẽn

Không nên dùng một ngưỡng duy nhất cho mọi nguyên nhân. Các tín hiệu có thể gồm:

| Tín hiệu | Điều nó gợi ý | Phản hồi có thể phù hợp |
|---|---|---|
| Per-key request rate vượt quota | Caller gửi quá nhanh | 429 |
| Concurrent request limit đạt ngưỡng | Capacity theo identity/workload đã đầy | 429 hoặc 503 tùy scope |
| Queue full | Worker không theo kịp producer | 503 hoặc reject nội bộ |
| Database pool exhausted | Downstream capacity cạn | 503 |
| CPU throttling kéo dài | Container không có đủ CPU budget | 503/load shedding |
| Heap gần ngưỡng hoặc GC pressure cao | Nhận thêm request có thể gây memory failure | Shed load sớm, thường 503 |
| File descriptor/socket gần giới hạn | Resource native sắp cạn | 503 hoặc đóng admission liên quan |
| Payload vượt giới hạn | Request tự vượt bound | 413 |

Status code phải phản ánh lý do và semantics của API, không chỉ phản ánh metric nào vừa vượt ngưỡng. Một ngưỡng heap cao không tự nói caller nào vượt quota.

## 10. Server-side load shedding và recovery

Load shedding từ chối một phần request để giữ service sống và cho các request đang xử lý có cơ hội hoàn tất.

Các policy thường dùng:

- Từ chối request mới khi queue đạt high-water mark.
- Giảm admission theo concurrency permit.
- Từ chối workload best-effort trước workload critical.
- Giới hạn payload hoặc operation cost cao.
- Giữ capacity riêng cho control/health traffic.
- Mở lại admission từ từ sau khi resource trở lại vùng an toàn.

Dùng hysteresis: ngưỡng đóng admission và ngưỡng mở lại không nhất thiết giống nhau. Nếu bật/tắt quanh cùng một ngưỡng, service có thể dao động liên tục giữa nhận và từ chối.

Recovery nên có gradual ramp-up. Sau khi CPU/heap/connection pool phục hồi, tăng admission từng bước và quan sát latency, error rate, queue age. Mở toàn bộ traffic cùng lúc có thể tạo một đợt overload mới.

Load shedding không thay thế bounded queue, timeout, cancellation và cleanup. Nó giúp ngăn nhận thêm việc; các task đã nhận vẫn cần được xử lý theo lifecycle.

## 11. Backpressure phải truyền ngược tới producer

Nếu server trả 429/503 nhưng client bỏ qua và tiếp tục gửi cùng tốc độ, overload không giảm. Backpressure có hiệu lực khi tín hiệu được truyền qua các tầng:

- Server trả response có status và Retry-After phù hợp.
- HTTP client giảm request rate hoặc concurrency.
- Gateway không tự retry vô hạn.
- Consumer pause fetch khi downstream không còn capacity.
- Producer nội bộ chờ bounded permit hoặc nhận rejection.
- Queue giữa các service có giới hạn và tuổi tối đa.
- Retry scheduler phân tán thời điểm gửi lại.

Một tầng trung gian không nên biến 429/503 thành retry tức thì. Nếu gateway, SDK và application đều có retry policy riêng, một request có thể nhân thành nhiều lần gọi downstream.

Chọn một tầng sở hữu retry chính hoặc chia rõ trách nhiệm, rồi đặt tổng retry budget end-to-end.

## 12. Exponential backoff

Exponential backoff tăng khoảng chờ sau mỗi lần thất bại để giảm áp lực lên dependency.

Một policy điển hình:

- Lần đầu chờ ngắn.
- Mỗi lần tiếp theo tăng delay theo hệ số.
- Giới hạn bởi maximum backoff.
- Dừng khi hết attempt budget hoặc deadline.
- Kết hợp jitter để client không retry đồng loạt.

Ví dụ một dãy delay cơ sở có thể là 200 ms, 400 ms, 800 ms, 1.6 s rồi dừng tăng ở một cap. Giá trị thực tế phải dựa trên latency và recovery behavior của dependency.

Không retry theo vòng lặp busy hoặc sleep cố định rất ngắn. Không để một lỗi kéo dài giữ thread trong thời gian chờ nếu có thể dùng scheduler hoặc asynchronous delay.

Retry chỉ nên xảy ra khi lỗi có khả năng tạm thời và operation an toàn để gửi lại. Một response 400 hoặc 403 thường không được khắc phục bằng backoff.

## 13. Jitter cho retry

Jitter thêm độ ngẫu nhiên vào thời gian chờ để các client không đồng bộ retry.

Các dạng thường gặp:

- Full jitter: chọn delay ngẫu nhiên từ 0 tới exponential backoff cap.
- Equal jitter: giữ một phần delay cơ sở rồi cộng phần ngẫu nhiên.
- Decorrelated jitter: delay mới phụ thuộc delay trước nhưng vẫn nằm trong giới hạn.

Với Retry-After, thời điểm server đưa ra là mốc sớm nhất. Có thể thêm positive jitter sau mốc đó; không dùng full jitter có khả năng chọn thời gian nhỏ hơn Retry-After.

Không dùng một seed cố định giống nhau cho toàn fleet nếu nó khiến các client có pattern retry giống nhau. Randomness nên đủ phân tán nhưng vẫn phải có cap và deadline.

## 14. Chỉ retry lỗi có khả năng tạm thời

Retry policy cần xét status, operation semantics và lỗi ở tầng transport.

| Kết quả | Hướng xử lý thường gặp |
|---|---|
| 429 | Chờ theo Retry-After nếu có, giảm rate/concurrency trong quota scope |
| 503 | Backoff, giảm concurrency tới origin và thử lại trong retry budget |
| 502/504 | Có thể retry nếu operation an toàn và còn deadline |
| 408 | Có thể retry request an toàn; kiểm tra server có thể đã nhận một phần request hay chưa |
| 500 | Chỉ retry theo policy của API và loại operation |
| 400/401/403/404/413 | Thường không retry nguyên request; sửa input, credential hoặc route |
| 501/505 | Thường không retry vì lỗi capability/protocol |
| Connection reset/timeout | Kết quả có thể không rõ; chỉ retry nếu operation chịu được duplicate |

Không coi mọi 5xx là retryable. Một lỗi cấu hình hoặc lỗi schema phía server có thể lặp lại vô hạn nếu client cứ retry.

Không retry một response đã được xác định là permanent chỉ vì client còn attempt budget.

## 15. Idempotency và nguy cơ gửi lặp

Một request timeout không chứng minh server chưa thực hiện side effect. Server có thể đã commit database nhưng response bị mất trên đường về. Nếu client gửi lại một lệnh thanh toán hoặc tạo đơn hàng, side effect có thể xảy ra hai lần.

Các nguyên tắc:

- GET, HEAD và các operation idempotent theo contract thường dễ retry hơn.
- PUT và DELETE được định nghĩa idempotent về hiệu ứng dự kiến, nhưng ứng dụng vẫn cần bảo đảm implementation đúng semantics.
- POST thường không idempotent nếu API không cung cấp cơ chế riêng.
- Dùng Idempotency-Key ổn định cho operation tạo side effect khi API hỗ trợ.
- Server lưu kết quả gắn với key và trả lại kết quả phù hợp cho lần gửi lặp.
- Không tạo key mới cho mỗi lần retry của cùng một logical operation.

Idempotency-Key phải được giữ nguyên qua các lần retry của cùng operation. Key mới ở mỗi lần thử sẽ vô hiệu hóa deduplication.

Nếu API không hỗ trợ idempotency và operation có side effect không thể lặp an toàn, client không nên tự retry sau một kết quả mơ hồ. Cần truy vấn trạng thái operation hoặc yêu cầu reconciliation.

### 15.1. Body phải có thể gửi lại

Một request streaming có thể đã tiêu thụ một phần InputStream khi connection bị reset. Client không thể giả định stream đó có thể rewind.

Trước khi bật retry cho upload hoặc streaming request, xác định cách replay:

- Body nhỏ có thể được buffer trong giới hạn memory.
- Body lớn có thể spool vào file tạm có quota và cleanup.
- Producer body có thể hỗ trợ tạo stream mới cho mỗi attempt.
- Nếu không thể tạo lại body, đánh dấu request non-retryable sau khi bắt đầu gửi.

Không buffer vô hạn để hỗ trợ retry; retry support không được làm tăng heap hoặc disk usage vượt ngân sách.

## 16. Retry budget và giới hạn tổng số lần thử

Retry budget giới hạn phần tải bổ sung do retry tạo ra. Có thể áp dụng ở nhiều cấp:

- Max attempts cho mỗi logical request.
- Max retry duration.
- Retry ratio tối đa so với request gốc trong một cửa sổ.
- Token bucket riêng cho retry traffic.
- Budget theo dependency hoặc tenant.
- Budget end-to-end qua toàn bộ service chain.

Ví dụ, client có thể cho phép tối đa hai lần retry cho một request, nhưng vẫn phải dừng sớm nếu deadline không đủ. Giá trị cụ thể cần dựa trên SLA và latency của dependency.

Không để mỗi tầng tự retry nhiều lần mà không tính tổng. Nếu ba tầng đều thử lại ba lần, một request ban đầu có thể tạo nhiều lần gọi downstream hơn dự kiến.

Retry traffic nên có giới hạn riêng để không lấn át request mới khi service vừa phục hồi. Trong một số hệ thống, ưu tiên request mới và giảm retry traffic giúp tránh backlog cũ chiếm toàn bộ capacity.

## 17. Deadline end-to-end

Một request nên có deadline tổng bao gồm:

- Thời gian chờ admission hoặc queue.
- Thời gian xử lý server.
- Network transit.
- Các lần retry.
- Backoff delay.
- Thời gian parse và xử lý response.

Trước mỗi lần retry, client tính thời gian còn lại. Nếu thời gian còn lại không đủ cho backoff cộng với một attempt có ích, dừng retry.

Propagate deadline hoặc timeout budget tới downstream thay vì để mỗi service tự đặt timeout dài độc lập. Một service không nên tiếp tục làm việc sau khi caller đã bỏ request nếu operation có thể hủy an toàn.

Retry-After có thể dài hơn deadline. Khi đó client kết thúc hoặc trả trạng thái pending theo contract; không được lặng lẽ bỏ qua deadline.

Dùng monotonic clock cho elapsed time và remaining budget. Wall clock chỉ cần thiết khi chuyển HTTP-date thành duration.

## 18. Giảm concurrency khi nhận overload

Rate và concurrency là hai giới hạn khác nhau:

- Rate giới hạn số request được bắt đầu trong một đơn vị thời gian.
- Concurrency giới hạn số request đang đồng thời chiếm worker, connection hoặc resource.
- Queue limit giới hạn số request đang chờ được xử lý.

Một client có thể gửi rate thấp nhưng vẫn giữ nhiều request in-flight nếu latency rất dài. Ngược lại, một client có thể có concurrency nhỏ nhưng gửi burst ngắn vượt rate quota.

Khi nhận 429, giảm tốc độ hoặc concurrency trong quota scope được báo. Khi nhận 503, giảm concurrency tới origin/service và tăng lại từ từ sau khi latency/error rate ổn định.

Một chiến lược đơn giản là additive increase, multiplicative decrease:

- Khi liên tục thành công và latency ổn định, tăng concurrency từng bước nhỏ.
- Khi nhận overload hoặc latency vượt ngưỡng, giảm concurrency theo tỷ lệ.
- Đặt min/max concurrency.
- Dùng cửa sổ quan sát và cooldown để tránh phản ứng theo một mẫu nhiễu.
- Không tăng trở lại ngay sau một response 200 đơn lẻ.

Client không thể suy ra capacity tuyệt đối từ một response. Adaptive concurrency là feedback controller cần metric, smoothing và giới hạn an toàn.

## 19. Client-side queue và giới hạn waiter

Client có thể tự tạo overload nếu nhận response chậm nhưng vẫn tiếp tục tạo request mới. Queue phía client cũng tiêu thụ memory và giữ request context.

Giới hạn client-side queue theo:

- Số request đang chờ.
- Tổng payload byte được giữ.
- Tuổi request lớn nhất.
- Deadline còn lại.
- Per-tenant hoặc per-destination quota.
- Số waiter đang chờ một connection/concurrency permit.

Khi queue đầy, trả overload cho caller hoặc reject sớm. Không giữ request quá deadline chỉ vì client có thể xếp hàng. Với request đã hết hạn, bỏ khỏi queue và release body/buffer/context.

Không để mỗi tầng tạo thêm một queue không giới hạn. Nếu client, gateway, service ingress và worker đều queue, tổng queueing latency có thể vượt deadline mà không tầng nào nhìn thấy toàn bộ.

## 20. Circuit breaker không thay thế rate limit

Circuit breaker và rate limiter giải quyết các vấn đề khác nhau:

| Cơ chế | Mục tiêu | Khi kích hoạt |
|---|---|---|
| Rate limiter | Giới hạn tốc độ bắt đầu request | Theo quota/window/token budget |
| Concurrency limiter | Giới hạn request đang in-flight | Khi đạt số permit tối đa |
| Bounded queue | Giới hạn công việc đang chờ | Khi queue đạt capacity |
| Circuit breaker | Ngăn gọi dependency liên tục khi đang lỗi | Sau ngưỡng failure/slow call |
| Retry | Thử lại lỗi tạm thời | Khi operation an toàn và còn budget |
| Load shedding | Bảo vệ service bằng cách từ chối tải | Khi resource/capacity chạm ngưỡng |

Circuit breaker thường có ba trạng thái:

- Closed: request được phép đi qua và failure được ghi nhận.
- Open: fail fast trong một khoảng cooldown.
- Half-open: cho một số probe giới hạn để kiểm tra dependency đã phục hồi chưa.

Không retry liên tục khi breaker đang open. Không dùng breaker như quota theo API key; quota cần rate limit riêng. Một dependency có thể khỏe nhưng client vẫn vượt quota, hoặc dependency có thể lỗi dù caller đang gửi rất ít request.

## 21. Ví dụ thuật toán client xử lý 429/503

Một client retry loop nên phối hợp status, Retry-After, backoff, idempotency và deadline:

~~~text
deadline = monotonic_now + request_budget
attempt = 0

while attempt <= max_retries:
    if remaining(deadline) <= 0:
        return deadline_exceeded

    response = send_request_with_same_idempotency_key()

    if response is success:
        return response

    if response is not retryable:
        return response

    if operation is not safe_to_replay:
        return response_or_reconciliation_required

    local_delay = capped_exponential_backoff(attempt)
    server_delay = parse_retry_after(response) or zero

    base_delay = max(local_delay, server_delay)
    delay = base_delay + positive_random_jitter()

    if delay + minimum_attempt_budget > remaining(deadline):
        return retry_budget_exhausted

    reduce_rate_or_concurrency(response)
    wait_without_blocking_worker(delay)
    attempt = attempt + 1

return retry_budget_exhausted
~~~

Đây là pseudocode mô tả policy, không phải implementation hoàn chỉnh. Trong code thật:

- Parse Retry-After ở cả dạng delta-seconds và HTTP-date.
- Giữ cùng idempotency key cho cùng logical operation.
- Không retry body không thể replay.
- Dùng monotonic time để kiểm tra deadline.
- Delay có jitter không được nhỏ hơn Retry-After.
- Không giữ platform thread trong lúc chờ nếu client có scheduler/async runtime.
- Ghi metric cho mỗi lần retry và lý do dừng.

Nếu server trả 429, điều chỉnh limiter trong quota scope. Nếu server trả 503, điều chỉnh concurrency/rate tới origin. Không dùng cùng một feedback scope cho mọi response.

## 22. Ví dụ phản hồi HTTP và hành vi client

### 22.1. Quota của caller đã hết

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 20
Content-Type: application/problem+json
~~~

Client nên tạm dừng hoặc giảm request rate trong quota scope liên quan, chờ ít nhất thời gian server hướng dẫn và thêm positive jitter. Các request không liên quan tới quota đó có thể tiếp tục nếu API xác định scope riêng.

### 22.2. Service đang quá tải

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json
~~~

Client nên giảm concurrency tới service, ngừng tạo burst mới và retry các operation an toàn sau thời gian chờ có jitter. Nếu 503 kéo dài, retry budget và circuit breaker sẽ ngăn client tiếp tục tạo tải.

### 22.3. Payload quá lớn

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
~~~

Client cần giảm payload, chia chunk theo contract hoặc dùng upload protocol phù hợp. Retry nguyên payload không giải quyết giới hạn kích thước.

### 22.4. Retry-After không có

Nếu 429/503 không có Retry-After, client dùng backoff cục bộ với jitter, max delay, max attempts và deadline. Không suy ra rằng có thể retry ngay.

## 23. Observability cho overload và retry

Server nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| http_requests_total{status} | Số request theo status |
| overload_rejected_total{reason} | Request bị từ chối theo nguyên nhân |
| rate_limit_rejected_total{scope} | Request bị quota reject theo scope đã giới hạn cardinality |
| admission_in_flight | Request đang chiếm concurrency permit |
| admission_queue_depth | Số request đang chờ admission/worker |
| admission_wait_duration | Thời gian chờ admission |
| retry_after_seconds | Giá trị Retry-After server đã phát |
| load_shed_total{class} | Số request bị shed theo workload class |
| dependency_pool_pending | Waiter đang chờ connection hoặc resource |
| resource_pressure | CPU, heap, GC, file descriptor và pool utilization |

Client nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| client_response_total{status} | Response theo status |
| client_retry_total{reason} | Số lần retry theo nguyên nhân |
| client_retry_delay | Delay trước retry |
| client_retry_exhausted_total | Request hết retry budget |
| client_retry_after_seconds | Retry-After đã parse |
| client_in_flight | Request đang chạy |
| client_queue_depth | Request đang chờ ở client |
| client_deadline_exceeded_total | Request hết deadline |
| client_circuit_state | Trạng thái circuit breaker |
| client_effective_concurrency | Concurrency hiện tại của limiter |

Không dùng API key, user ID, request ID hoặc URL chứa query không giới hạn làm metric label. Dùng route template, quota class, destination và reason code có cardinality được kiểm soát.

### 23.1. Đọc metric cùng nhau

- 429 tăng, quota remaining bằng zero: caller hoặc SDK có thể chưa tôn trọng quota.
- 503 tăng cùng queue age và in-flight cao: service thiếu capacity hoặc downstream chậm.
- Retry count tăng nhanh hơn request gốc: retry storm đang khuếch đại tải.
- 503 giảm nhưng latency p99 vẫn cao: service có thể vẫn gần giới hạn và đang queue quá lâu.
- Client concurrency giảm nhưng request rate vẫn cao: nhiều request ngắn có thể vẫn vượt rate quota.
- Retry budget exhausted tăng: dependency phục hồi chậm hơn policy client cho phép.
- Heap/GC pressure tăng cùng client queue depth: client có thể đang giữ quá nhiều request trong memory.

Không chỉ alert theo tỷ lệ 429/503. Cần xem absolute request volume, latency, queue age, retry amplification và resource saturation.

## 24. Runbook khi 429 hoặc 503 tăng

Khi tỷ lệ overload response tăng:

1. Phân biệt 429 theo quota với 503 theo service capacity.
2. Xác định route, tenant class hoặc dependency bị ảnh hưởng bằng metric có cardinality giới hạn.
3. Kiểm tra Retry-After và quota metadata server đang phát.
4. Kiểm tra client có retry sớm, bỏ jitter hoặc retry qua nhiều tầng không.
5. Kiểm tra queue depth, oldest age, in-flight và rejection count.
6. Kiểm tra CPU throttling, heap/GC, thread pool và connection pool.
7. Nếu downstream nghẽn, giảm admission/concurrency trước khi tăng worker.
8. Kiểm tra retry budget và circuit breaker có hoạt động đúng không.
9. Khi capacity phục hồi, mở admission từng bước và theo dõi latency/error rate.
10. Xác minh retry traffic giảm và request mới có tiến triển.

Không tăng rate limit hoặc worker count một cách tự động chỉ vì 429/503 tăng. Nếu bottleneck nằm ở database pool hoặc CPU quota, tăng concurrency có thể làm tình hình xấu hơn.

## 25. Kiểm thử overload response và client feedback

Các ca cần kiểm tra:

- Caller vượt quota nhận 429 với scope đúng.
- Shared service overload nhận 503.
- Retry-After dạng delta-seconds được parse.
- Retry-After dạng HTTP-date được parse.
- Header sai hoặc thiếu chuyển sang local backoff có giới hạn.
- Client không retry trước Retry-After.
- Positive jitter phân tán thời điểm retry.
- Retry-After dài hơn deadline khiến client dừng.
- 400/401/403/413 không bị retry mù.
- 502/503/504 chỉ retry khi policy và operation cho phép.
- POST không idempotent không bị gửi lại sau kết quả mơ hồ.
- Idempotency key giữ nguyên qua các attempt.
- Streaming body không replayable không bị retry sau khi đã tiêu thụ.
- Retry budget ngăn retry amplification.
- Adaptive concurrency giảm khi overload và tăng lại từ từ.
- Circuit breaker open khiến client fail fast.
- Client queue đầy trả overload và release buffer/context.
- Server từ chối sớm trước khi cấp phát buffer hoặc lấy connection.
- Load shedding có hysteresis và không dao động liên tục.

Dùng fake clock, deterministic random source và mock HTTP server để test thời gian, jitter và số attempt. Không dùng sleep dài trong unit test. Với integration test, xác minh cả status/header, số lần server nhận request và side effect được thực hiện đúng một lần.

## 26. Những sai lầm thường gặp

- **Dùng 429 cho mọi overload:** client giảm quota scope sai trong khi service đang thiếu capacity dùng chung.
- **Dùng 503 cho lỗi input:** client có thể retry vô ích.
- **Không gửi Retry-After:** client phải tự đoán thời gian chờ.
- **Retry ngay khi nhận 429/503:** tạo retry storm.
- **Jitter có thể âm so với Retry-After:** client gửi sớm hơn server hướng dẫn.
- **Retry vô hạn:** request cũ chiếm capacity và kéo dài outage.
- **Retry POST không idempotent:** side effect có thể lặp.
- **Tạo Idempotency-Key mới mỗi attempt:** deduplication không còn hiệu lực.
- **Retry body stream đã tiêu thụ:** request mới có payload thiếu hoặc sai.
- **Mỗi tầng có retry độc lập:** số lần gọi downstream bị nhân lên.
- **Queue client không giới hạn:** client tự giữ heap và request context.
- **Chỉ giảm rate mà không giảm concurrency:** request chậm vẫn chiếm resource quá lâu.
- **Mở lại admission ngay khi một metric giảm:** service dao động và overload lặp lại.
- **Dùng circuit breaker thay rate limiter:** không xử lý quota theo caller.
- **Đưa chi tiết nội bộ vào error body:** lộ thông tin và tăng coupling.
- **Không quan sát retry amplification:** tưởng service chỉ nhận tải gốc trong khi retry đang nhân tải.

## 27. Checklist triển khai overload feedback

- [ ] Phân biệt quota violation với shared service overload.
- [ ] Dùng 429 cho quota của caller và 503 cho capacity tạm thời theo semantics API.
- [ ] Dùng 413 cho payload vượt giới hạn.
- [ ] Trả Retry-After khi có thời điểm thử lại hữu ích.
- [ ] Parse cả delta-seconds và HTTP-date ở client.
- [ ] Không retry trước Retry-After; thêm positive jitter.
- [ ] Công bố quota metadata khi API có contract rõ.
- [ ] Dùng machine-readable error code và request ID.
- [ ] Từ chối sớm trước khi cấp phát resource đắt đỏ.
- [ ] Giữ bounded queue và bounded waiter ở server lẫn client.
- [ ] Giới hạn attempts, retry duration và retry ratio.
- [ ] Dùng idempotency cho operation có side effect.
- [ ] Chỉ retry body có thể replay an toàn.
- [ ] Propagate deadline và timeout budget end-to-end.
- [ ] Giảm rate/concurrency theo đúng quota scope hoặc origin.
- [ ] Phân biệt rate limiter, concurrency limiter và circuit breaker.
- [ ] Dùng hysteresis và gradual ramp-up khi recovery.
- [ ] Theo dõi 429/503, retry amplification, queue age và resource pressure.
- [ ] Kiểm thử duplicate, clock skew, Retry-After, jitter và deadline.
- [ ] Không log secret hoặc dùng identity không giới hạn làm metric label.

## 28. Nguyên tắc áp dụng

Một overload response hữu ích phải cho client biết request bị từ chối theo quota riêng hay do service thiếu capacity, đồng thời đưa ra tín hiệu để client giảm nhịp. 429 và 503 có semantics khác nhau; Retry-After, quota metadata, backoff và jitter giúp hai phía phối hợp thay vì tạo thêm burst.

Client cần retry có giới hạn, deadline, idempotency và body replay an toàn. Server cần admission control, bounded queue, load shedding và resource cleanup. Chỉ khi cả hai phía thực hiện đúng feedback loop, overload mới giảm mà không biến retry thành một nguồn tải mới.
