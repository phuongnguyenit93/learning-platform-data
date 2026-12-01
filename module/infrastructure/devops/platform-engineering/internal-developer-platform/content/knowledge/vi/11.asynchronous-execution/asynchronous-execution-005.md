# Thiết lập thử lại, thời gian chờ và giãn khoảng cách có giới hạn

Trong Internal Developer Platform (IDP), một yêu cầu tạo dịch vụ có thể đi qua API gateway, workflow engine, queue worker, controller và nhiều hệ thống phụ thuộc như Git provider, cloud API, Kubernetes hoặc secret manager. Một thành phần tạm thời không phản hồi không nhất thiết có nghĩa toàn bộ yêu cầu thất bại. Retry giúp hệ thống vượt qua lỗi thoáng qua, nhưng retry thiếu giới hạn có thể khuếch đại tải, kéo dài hàng đợi và biến một sự cố nhỏ thành sự cố diện rộng.

Thiết kế đáng tin cậy cần phối hợp ba cơ chế: **timeout** để giới hạn thời gian chờ, **retry có điều kiện và có giới hạn** để thử lại khi còn cơ hội thành công, và **backoff có jitter** để phân tán các lần thử theo thời gian. Các cơ chế này cần nằm trong một ngân sách thời gian và ngân sách retry rõ ràng, đi cùng idempotency, kiểm soát tải và khả năng quan sát.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, các chính sách này ảnh hưởng trực tiếp đến trải nghiệm self-service. Developer cần biết yêu cầu đang chờ, đang thử lại, đã hoàn tất hay đã hết thời gian. Đội nền tảng cần bảo vệ dependency khỏi retry storm, đồng thời bảo đảm những thao tác như tạo repository, cấp database hoặc triển khai không bị thực hiện trùng khi response bị mất.

## Vì sao retry cần được thiết kế có giới hạn?

Một lỗi mạng ngắn hoặc một dịch vụ phụ thuộc đang khởi động lại có thể khiến một request thất bại dù thao tác sẽ thành công nếu được thử lại sau đó. Nếu không có retry, người dùng phải tự gửi lại yêu cầu và có thể tạo nhiều request giống nhau.

Tuy nhiên, retry không phải giải pháp cho mọi lỗi. Nếu một request sai schema được gửi lại mười lần, dữ liệu vẫn sai. Nếu caller không có quyền, retry liên tục chỉ tạo thêm tải và log. Nếu database đang quá tải, hàng nghìn client cùng retry ngay lập tức có thể làm tình hình tệ hơn.

Một chính sách retry cần trả lời:

- Lỗi nào có thể thử lại?
- Lỗi nào cần sửa dữ liệu, quyền hoặc cấu hình trước?
- Một lần thử được phép chờ bao lâu?
- Toàn bộ operation có deadline nào?
- Tối đa bao nhiêu lần thử và tổng thời gian retry?
- Khoảng nghỉ giữa các lần thử tăng như thế nào?
- Nhiều tầng trong hệ thống có đang cùng retry một request không?
- Làm sao tránh lặp side effect khi kết quả lần trước chưa rõ?
- Khi hết ngân sách, operation được báo lỗi, đưa vào DLQ hay chuyển sang xử lý thủ công?

Retry là một cơ chế phục hồi có điều kiện. Nó cần có điểm dừng và kết quả cuối rõ ràng.

## Phân biệt timeout, deadline và thời gian xử lý

Các khái niệm thời gian thường bị dùng thay thế cho nhau, dẫn đến chính sách khó dự đoán.

- **Timeout của lần gọi (attempt timeout):** giới hạn thời gian một request hoặc một activity được phép chờ.
- **Connection timeout:** giới hạn thời gian thiết lập kết nối.
- **Read/response timeout:** giới hạn thời gian chờ dữ liệu phản hồi sau khi kết nối.
- **Operation deadline:** thời điểm muộn nhất mà toàn bộ công việc còn được phép tiếp tục.
- **Queue wait time:** thời gian message chờ trước khi worker nhận xử lý.
- **Execution time:** thời gian worker thực sự thực hiện một lần xử lý.
- **Retry delay:** thời gian nghỉ trước lần thử tiếp theo.

Ví dụ, một lần gọi cloud API có timeout 5 giây. Operation tạo môi trường có deadline 3 phút. Nếu đã chờ queue 2 phút 50 giây, hệ thống không nên bắt đầu một lần gọi mới với timeout 5 giây rồi tiếp tục chạy thêm nhiều phút. Nó cần tính thời gian còn lại và quyết định có đủ ngân sách cho lần thử hay không.

### Deadline theo ngân sách thời gian còn lại

Deadline nên được xác định ở ranh giới tiếp nhận yêu cầu hoặc workflow, sau đó truyền qua các bước phụ thuộc. Mỗi bước tính thời gian còn lại:

\[
T_{remaining} = T_{deadline} - T_{now}
\]

Timeout của một lần thử không được vượt quá thời gian còn lại:

\[
T_{attempt} = \min(T_{configured}, T_{remaining})
\]

Nếu thời gian còn lại nhỏ hơn mức tối thiểu cần thiết để thực hiện an toàn, không bắt đầu lần thử mới. Hệ thống nên kết thúc theo deadline hoặc chuyển sang trạng thái chờ/điều tra theo hợp đồng nghiệp vụ.

Dùng monotonic clock để đo khoảng thời gian trong cùng tiến trình, vì đồng hồ hệ thống có thể được điều chỉnh. Khi truyền deadline giữa các dịch vụ, cần dùng định dạng và quy tắc rõ ràng; dịch vụ nhận nên tính lại thời gian còn lại, không giả định đồng hồ các máy đồng bộ tuyệt đối.

Không nên để client tùy ý đặt deadline dài vô hạn. API có thể chấp nhận deadline trong giới hạn policy, áp dụng giá trị mặc định và giới hạn tối đa theo loại operation.

### Chọn timeout theo đặc tính dependency

Timeout quá ngắn làm tăng lỗi giả và retry không cần thiết. Timeout quá dài giữ connection, worker hoặc slot xử lý trong khi dependency có thể đã không còn khả năng phục hồi.

Khi đặt timeout, cần xem:

- Phân bố latency thực tế, đặc biệt các phân vị cao như P95 và P99.
- Thời gian kết nối, TLS handshake và thời gian xử lý phía server.
- Loại thao tác: đọc nhanh, tạo tài nguyên, upload artifact hay chờ operation.
- Giới hạn của client, gateway, broker, load balancer và provider.
- Deadline của operation cấp trên.
- Khả năng hủy request ở dependency khi caller timeout.

Timeout nên dựa trên dữ liệu quan sát và mục tiêu trải nghiệm. Không nên chỉ chọn một con số giống nhau cho mọi API.

## Phân loại lỗi trước khi retry

Điều kiện quan trọng nhất là chỉ retry lỗi có khả năng tự phục hồi mà không cần thay đổi đầu vào hoặc quyết định nghiệp vụ.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi tạm thời | Connection reset, DNS tạm thời, service unavailable | Retry có backoff nếu còn deadline |
| Quá tải hoặc giới hạn tốc độ | HTTP 429, 503 kèm Retry-After | Tôn trọng thời gian server yêu cầu và giới hạn retry |
| Timeout với kết quả chưa rõ | Request tạo database timeout sau khi provider có thể đã tạo | Tra cứu trạng thái hoặc dùng idempotency key trước khi retry |
| Lỗi dữ liệu | HTTP 400, 422, schema không hợp lệ | Dừng; sửa request hoặc template |
| Lỗi xác thực/phân quyền | HTTP 401, 403 | Làm mới credential một lần nếu phù hợp; kiểm tra quyền, không retry vô hạn |
| Xung đột trạng thái | HTTP 409, 412 do version thay đổi | Đọc lại trạng thái, hợp nhất hoặc yêu cầu caller quyết định |
| Tài nguyên không tồn tại | HTTP 404 | Kiểm tra ID, quyền và quan hệ phụ thuộc; không mặc định retry |
| Lỗi nghiệp vụ không thể tự phục hồi | Quota bị từ chối, policy không cho phép production | Dừng hoặc chuyển approval/quy trình xử lý phù hợp |

Một số status code có thể mang nhiều ý nghĩa tùy API. Ví dụ, 404 có thể chỉ là tài nguyên chưa được tạo xong trong một quy trình eventual consistency, nhưng cũng có thể là ID sai. API cần có mã lỗi nghiệp vụ và contract rõ để client không suy đoán chỉ từ HTTP status.

Với 401, một client có thể làm mới access token rồi thử lại một lần. Nếu vẫn thất bại, cần dừng và xử lý identity. Với 409, retry cùng payload ngay lập tức thường không giải quyết được xung đột; client cần đọc trạng thái hiện tại. Với 429, tôn trọng Retry-After nếu có.

### Kết quả không xác định cần được xử lý riêng

Timeout không chứng minh thao tác chưa xảy ra. Ví dụ, API cloud đã tạo database nhưng response bị mất. Đây là *unknown outcome*.

Không nên lập tức gửi một lệnh tạo mới với định danh mới. Trước tiên cần:

1. Dùng cùng idempotency key nếu provider hỗ trợ.
2. Truy vấn tài nguyên bằng business key hoặc resource name ổn định.
3. Kiểm tra operation ID hoặc request ID phía provider nếu có.
4. Đối soát trạng thái thực tế với trạng thái mong muốn.
5. Chỉ gửi lệnh mới nếu xác định thao tác trước chưa tạo side effect.

Phân loại này đặc biệt quan trọng với các thao tác tạo repository, database, namespace, cloud resource và deployment.

## Số lần thử tối đa và retry budget

Một policy cần định nghĩa rõ số lần thử. Hãy phân biệt tổng số attempts với số retries bổ sung. Ví dụ, maxAttempts = 4 nghĩa là tối đa một lần ban đầu và ba lần thử lại.

Không nên retry vô hạn. Mỗi lần thử tiêu thụ CPU, connection, worker slot, quota và năng lực của dependency. Khi hệ thống đang quá tải, retry có thể chiếm tài nguyên của các request mới và kéo dài sự cố.

Có thể giới hạn bằng nhiều cách:

- **Max attempts:** số lần thực hiện tối đa cho một operation hoặc một activity.
- **Max elapsed time:** tổng thời gian từ lần đầu đến khi dừng retry.
- **Operation deadline:** thời điểm muộn nhất cho toàn bộ hành trình.
- **Retry budget:** hạn mức retry tổng thể trong một khoảng thời gian cho service hoặc dependency.
- **Concurrency limit:** số lần thử đồng thời tối đa.
- **Per-tenant quota:** giới hạn mức sử dụng để một nhóm không chiếm hết năng lực nền tảng.

Retry budget có thể được triển khai như một token bucket. Hệ thống cấp một số token cho các lần retry trong một cửa sổ; mỗi retry tiêu thụ một token. Khi hết token, request mới vẫn có thể được thử lần đầu theo policy, nhưng các lần retry bổ sung bị giới hạn hoặc chuyển sang xử lý khác. Cách cụ thể cần bảo đảm không làm mất công việc đã được tiếp nhận.

Ví dụ policy minh họa:

~~~yaml
retryPolicy:
  maxAttempts: 4
  maxElapsed: 90s
  perAttemptTimeout: 8s
  initialBackoff: 500ms
  maxBackoff: 15s
  multiplier: 2
  jitter: full
  retryable:
    - CONNECTION_RESET
    - SERVICE_UNAVAILABLE
    - RATE_LIMITED
  stopOn:
    - INVALID_REQUEST
    - POLICY_DENIED
    - AUTHORIZATION_FAILED
~~~

Đây là cấu hình minh họa. Tên trường và cách tính maxElapsed cần được chuẩn hóa trong nền tảng. Chính sách thực tế phải tính cả queue wait, deadline cấp trên và thời gian xử lý của dependency.

## Exponential backoff và giới hạn khoảng nghỉ

Nếu nhiều client retry theo một khoảng cố định, chúng có thể cùng gửi request lại tại những thời điểm giống nhau. Điều này tạo thành các đợt tải đột biến (thundering herd).

Exponential backoff tăng thời gian nghỉ theo số lần thử. Một công thức cơ bản:

\[
d_n = \min(d_{max}, d_0 \times m^{n-1})
\]

Trong đó:

- \(d_n\): khoảng nghỉ cơ sở trước lần retry thứ n.
- \(d_0\): khoảng nghỉ ban đầu.
- \(m\): hệ số nhân, thường lớn hơn 1.
- \(d_{max}\): giới hạn trên của khoảng nghỉ.

Ví dụ với d0 = 500 ms, m = 2 và dmax = 8 s, các khoảng nghỉ cơ sở lần lượt là 0,5 giây, 1 giây, 2 giây, 4 giây và 8 giây. Sau đó, khoảng nghỉ không tăng vượt quá 8 giây.

Giới hạn trên rất quan trọng. Nếu không có cap, thời gian chờ có thể tăng đến mức vượt deadline của operation và giữ message quá lâu.

### Jitter để phân tán thời điểm retry

Backoff đơn thuần vẫn có thể khiến nhiều client cùng retry sau 1, 2 hoặc 4 giây. Jitter thêm độ ngẫu nhiên vào khoảng nghỉ.

Một số biến thể:

- **Full jitter:** chọn ngẫu nhiên từ 0 đến khoảng backoff đã tính.
- **Equal jitter:** giữ một nửa khoảng backoff và chọn ngẫu nhiên trong nửa còn lại.
- **Decorrelated jitter:** khoảng nghỉ tiếp theo phụ thuộc khoảng nghỉ trước, trong một miền có giới hạn.

Ví dụ full jitter:

\[
d_{actual} \sim U(0, d_n)
\]

Nếu khoảng backoff là 4 giây, mỗi client chọn một thời gian nghỉ ngẫu nhiên trong khoảng 0 đến 4 giây. Các request được phân tán thay vì dồn vào một thời điểm.

Nên chọn một biến thể nhất quán cho từng loại client và đo kết quả. Jitter không thay thế giới hạn số lần thử hoặc retry budget; nó chỉ phân tán thời điểm retry.

### Tôn trọng Retry-After

Khi server trả 429 hoặc 503, nó có thể gửi header Retry-After để chỉ định thời điểm client nên thử lại. Giá trị có thể là số giây hoặc HTTP date tùy chuẩn.

Client cần:

- Đọc và xác thực giá trị header.
- Không retry sớm hơn thời điểm server yêu cầu.
- Kết hợp với deadline và retry budget.
- Thêm jitter nhỏ nếu nhiều client có thể cùng thức dậy ở thời điểm đó, nhưng không được vi phạm thời gian tối thiểu server yêu cầu.
- Nếu Retry-After vượt deadline, kết thúc theo policy thay vì giữ request chờ vô hạn.

Không nên bỏ qua Retry-After rồi áp dụng backoff riêng ngắn hơn. Điều đó làm mất tín hiệu điều tiết tải từ dependency.

## Phối hợp retry với idempotency

Retry an toàn chỉ khi việc thực hiện lại không tạo side effect ngoài ý muốn. Với các thao tác đọc, điều này thường đơn giản hơn. Với POST tạo tài nguyên hoặc thao tác triển khai, cần idempotency.

Ví dụ, client gửi yêu cầu tạo database với idempotency key:

~~~http
POST /v1/services/orders-api/databases
Idempotency-Key: create-orders-db-2026-12
Content-Type: application/json
~~~

~~~json
{
  "engine": "postgres",
  "size": "small",
  "environment": "development"
}
~~~

Nếu client timeout và retry cùng ý định, nó gửi lại cùng key. Server lưu kết quả hoặc operation ID gắn với key, và trả lại kết quả đã ghi nhận thay vì tạo database mới.

Các quy tắc cần định nghĩa:

- Key có phạm vi duy nhất theo caller, tenant, endpoint hay operation type?
- Thời hạn lưu idempotency record là bao lâu?
- Cùng key nhưng payload khác được xử lý như thế nào?
- Response ban đầu và response khi replay có cùng semantics không?
- Provider bên ngoài có hỗ trợ idempotency key không?
- Nếu provider không hỗ trợ, nền tảng đối soát resource identity ra sao?

Idempotency key cần ổn định qua các lần retry của cùng một ý định, nhưng phải khác khi người dùng thực sự muốn tạo một tài nguyên mới. Không dùng một key cố định cho mọi lần chạy pipeline.

## Tránh retry storm do nhiều tầng cùng thử lại

Một hệ thống IDP có thể có retry ở nhiều tầng: SDK, API gateway, self-service API, workflow engine, queue worker và client cloud SDK. Nếu tất cả cùng cấu hình ba retries, số lần gọi thực tế có thể tăng theo cấp số nhân.

Ví dụ, bốn tầng độc lập, mỗi tầng cho phép tối đa 3 retries ngoài lần đầu, có thể tạo tối đa:

\[
(1 + 3)^4 = 256
\]

lần gọi ở tầng sâu nhất trong tình huống xấu nhất.

Cần xác định tầng nào chịu trách nhiệm retry cho từng dependency. Một số nguyên tắc:

- Chọn một tầng chính điều phối retry cho mỗi thao tác.
- Tầng thấp hơn chỉ retry các lỗi rất cục bộ và trong ngân sách nhỏ.
- Truyền deadline và retry context xuống các tầng.
- Không reset toàn bộ retry budget khi request đi qua service khác.
- Phân biệt attempt của operation với attempt của từng network call.
- Ghi lại retry reason để nhận biết retry amplification.

Workflow engine có thể retry activity; khi đó SDK bên trong activity không nên tự retry nhiều lần với timeout dài. Nếu SDK vẫn cần retry cho lỗi kết nối ngắn, số lần và thời gian phải nằm trong deadline của activity.

## Circuit breaker, bulkhead và rate limit

Backoff giảm tốc độ retry, nhưng nếu dependency đã mất khả năng phục vụ, tiếp tục thử lại vẫn tiêu tốn tài nguyên. Cần kết hợp các cơ chế bảo vệ.

### Circuit breaker

Circuit breaker theo dõi lỗi và tạm ngừng gửi request đến dependency khi tỷ lệ lỗi vượt ngưỡng.

Ba trạng thái thường gặp:

- **Closed:** request được phép đi qua; hệ thống theo dõi tỷ lệ lỗi.
- **Open:** từ chối nhanh hoặc trả lỗi tạm thời mà không gọi dependency.
- **Half-open:** cho phép một số request thử để kiểm tra dependency đã phục hồi chưa.

Khi circuit đang open, không nên để từng request tiếp tục retry vào dependency. Caller có thể nhận lỗi có thể retry sau hoặc operation được đưa vào hàng đợi chờ theo policy. Half-open cần giới hạn số probe để tránh tạo tải mới quá lớn.

Circuit breaker bảo vệ một dependency khỏi các request khi nó đang lỗi. Nó không thay thế retry policy: khi circuit đóng lại, các thao tác đủ điều kiện vẫn có thể thử lại trong ngân sách.

### Bulkhead

Bulkhead giới hạn số request đồng thời hoặc số worker dành cho từng dependency/tenant. Nếu cloud API chậm, nó không nên chiếm toàn bộ thread pool khiến API catalog hoặc service registration cũng bị treo.

Có thể dùng:

- Thread pool hoặc worker pool riêng.
- Semaphore giới hạn concurrency.
- Queue riêng cho nhóm công việc.
- Quota theo tenant hoặc loại tài nguyên.
- Timeout khi chờ slot xử lý.

Bulkhead cô lập tác động; nó không tự quyết định request có nên retry hay không.

### Rate limit

Rate limit giới hạn tốc độ request trong một khoảng thời gian. Khi vượt ngưỡng, server trả 429 và có thể cung cấp Retry-After. Cần phối hợp rate limit với retry để client không liên tục tạo tải vượt ngưỡng.

Rate limit thường áp dụng theo caller, token, tenant, API hoặc dependency. Cần tránh một tenant gây cạn năng lực dùng chung.

## Áp dụng policy trong queue, workflow và controller

Retry có giới hạn cần được triển khai phù hợp với mô hình thực thi.

### Queue worker

Với queue, cần kiểm soát số lần delivery, visibility timeout hoặc lease, delayed retry và DLQ.

- Worker chỉ ACK sau khi công việc đã được commit bền vững.
- Visibility timeout phải đủ dài hoặc có cơ chế gia hạn khi xử lý lâu.
- Message retry có thể được chuyển sang delay queue hoặc cơ chế scheduling có backoff.
- Lỗi vĩnh viễn hoặc hết retry budget được chuyển vào DLQ.
- DLQ giữ nguyên event ID, correlation ID, payload version và lỗi cuối.
- Redrive cần có policy, audit và idempotency.

Không nên giữ worker thread ngủ trong thời gian backoff dài nếu queue hỗ trợ delayed delivery. Chuyển message sang lịch giao lại giúp giải phóng worker cho công việc khác.

### Workflow activity

Workflow engine nên quản lý retry policy ở cấp activity hoặc step, gồm max attempts, timeout, backoff, jitter và deadline.

- Lưu checkpoint sau khi một bước hoàn thành.
- Chỉ retry activity có thể chạy lại an toàn.
- Không retry toàn bộ workflow nếu một bước độc lập đã thành công và không cần chạy lại.
- Với unknown outcome, truy vấn trạng thái side effect trước.
- Approval, chờ người dùng và timer không nên bị tính như lỗi retry thông thường.
- Hết ngân sách cần chuyển workflow sang trạng thái Failed, TimedOut hoặc NeedsIntervention theo contract.

### Reconciliation controller

Controller thường được đánh thức bởi watch event hoặc requeue. Khi dependency lỗi, controller có thể dùng exponential backoff theo từng resource key để tránh reconcile nóng.

- Một resource lỗi không nên làm chậm toàn bộ resource khác.
- Lỗi tạm thời có thể requeue với delay tăng dần.
- Lỗi cấu hình hoặc policy cần ghi condition rõ và chờ thay đổi spec hoặc policy.
- Periodic resync vẫn cần thiết để phát hiện drift, nhưng không nên quá dày.
- Khi spec thay đổi, controller cần tính lại policy và trạng thái mong muốn.
- Metrics cần phân biệt reconcile retry do dependency với reconcile do người dùng cập nhật spec.

## Ví dụ: retry khi cấp database cho service

Giả sử developer gửi yêu cầu tạo database development cho orders-api. Self-service API tiếp nhận yêu cầu, tạo operation và workflow gọi cloud provider.

Policy minh họa:

- Deadline của operation: 3 phút kể từ lúc được tiếp nhận.
- Mỗi lần gọi provider tối đa 8 giây.
- Tối đa 4 attempts cho activity.
- Backoff cơ sở 500 ms, nhân đôi mỗi lần, cap 10 giây và full jitter.
- 429/503 tôn trọng Retry-After.
- 400/403 dừng ngay.
- Timeout với kết quả chưa rõ phải tra cứu resource theo business key trước khi tạo lại.
- Cùng operation dùng một idempotency key.
- Khi hết deadline hoặc budget, workflow chuyển sang trạng thái cần xử lý hoặc thất bại có lý do.

Luồng:

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant API as Self-service API
    participant WF as Workflow
    participant Cloud as Cloud API
    participant DB as Operation store

    Dev->>API: Request database
    API->>DB: Create operation + idempotency record
    API-->>Dev: 202 Accepted + operationId
    API->>WF: Start provisioning activity
    WF->>Cloud: Create DB (stable idempotency key)
    Cloud--xWF: Timeout / response unknown
    WF->>Cloud: Query by business key
    Cloud-->>WF: Resource exists
    WF->>DB: Record provider resource ID
    WF->>DB: Mark operation SUCCEEDED
    Dev->>API: GET operation
    API-->>Dev: SUCCEEDED + resource reference
~~~

Nếu provider trả 503 và không có kết quả side effect, activity có thể retry sau backoff. Nếu provider trả 403, workflow dừng và báo lỗi quyền. Nếu provider timeout nhưng resource đã tồn tại, workflow ghi nhận resource đó và tiếp tục thay vì gửi lệnh tạo mới.

API có thể trả các trạng thái như PENDING, RUNNING, RETRYING, SUCCEEDED, FAILED, TIMED_OUT hoặc NEEDS_INTERVENTION. Contract cần nêu rõ trạng thái nào là tạm thời, trạng thái nào kết thúc và người dùng có thể làm gì tiếp theo.

## Quan sát và đo lường retry

Nếu chỉ đếm request thành công, đội nền tảng có thể bỏ qua việc hệ thống đang phải retry rất nhiều để đạt cùng kết quả. Cần đo cả mức độ khuếch đại tải và ngân sách bị tiêu thụ.

| Chỉ số | Ý nghĩa |
|---|---|
| Attempts per operation | Số lần thử trung bình và phân bố theo operation |
| Retry rate | Tỷ lệ request hoặc activity phải retry |
| Retry amplification | Tổng số lần gọi downstream trên mỗi ý định nghiệp vụ |
| Timeout rate | Tỷ lệ lần gọi vượt timeout |
| Deadline exceeded | Số operation không hoàn tất trước deadline |
| Retry budget exhaustion | Số lần dừng retry vì hết budget |
| Backoff wait time | Tổng thời gian chờ giữa các lần thử |
| Circuit breaker state | Thời gian circuit ở trạng thái open/half-open |
| Rate limit response | Số lần nhận 429 và thời gian chờ Retry-After |
| Queue age and lag | Thời gian message chờ và độ trễ consumer |
| DLQ count and age | Số message lỗi và thời gian tồn tại trong DLQ |
| Success after retry | Tỷ lệ operation cuối cùng thành công sau retry |

Log cần có operation ID, dependency, attempt number, timeout, deadline còn lại, retry reason, backoff delay, idempotency key reference và kết quả. Không ghi secret hoặc token.

Cần theo dõi theo dependency và tenant để biết một dịch vụ cloud cụ thể đang gây lỗi hay một nhóm người dùng tạo tải bất thường. Retry rate tăng nhưng success-after-retry cao có thể là tín hiệu phục hồi tốt; retry rate tăng đồng thời deadline exceeded và DLQ tăng thường báo hiệu sự cố nghiêm trọng hơn.

## Kiểm thử timeout và retry policy

Không chỉ kiểm thử trường hợp dependency trả lỗi ngay. Cần mô phỏng nhiều điểm thất bại và kiểm tra tổng ngân sách.

| Kịch bản | Điều cần xác minh |
|---|---|
| Dependency timeout một lần rồi phục hồi | Retry thành công trong deadline |
| Dependency liên tục trả 503 | Dừng đúng max attempts hoặc deadline |
| Dependency trả 429 với Retry-After | Không retry sớm hơn thời gian server yêu cầu |
| Request trả 400 hoặc 403 | Không retry vô ích |
| Provider đã tạo resource nhưng response bị mất | Tra cứu hoặc idempotency ngăn tạo trùng |
| Nhiều client lỗi cùng lúc | Jitter phân tán retry, không tạo burst đồng loạt |
| Retry budget cạn | Hệ thống dừng retry bổ sung và ghi trạng thái rõ |
| Circuit breaker mở | Request bị fail fast hoặc chờ theo policy |
| Queue worker xử lý lâu | Lease được gia hạn hoặc message không bị giao đồng thời ngoài ý muốn |
| Deadline hết trong backoff | Không bắt đầu attempt mới sau deadline |
| Nhiều tầng cùng có retry | Tổng số downstream attempts vẫn nằm trong giới hạn dự kiến |
| Workflow restart | Retry count, checkpoint và deadline không bị reset ngoài ý muốn |

Có thể dùng fault injection để tạo latency, packet loss, connection reset, 429 và 503. Khi kiểm thử, xác minh cả kết quả nghiệp vụ lẫn số lần side effect thực tế, vì một operation báo thành công vẫn có thể đã tạo tài nguyên trùng.

## Những sai lầm thường gặp

- **Retry mọi lỗi:** lỗi dữ liệu, quyền và policy không tự biến mất sau một khoảng nghỉ.
- **Không có timeout:** connection hoặc worker có thể bị giữ vô hạn.
- **Timeout mỗi attempt nhưng không có deadline toàn operation:** công việc kéo dài không giới hạn qua nhiều lần retry.
- **Backoff không có cap:** khoảng nghỉ có thể vượt deadline và làm operation không thể hoàn tất.
- **Không có jitter:** nhiều client cùng retry theo nhịp và gây thundering herd.
- **Retry ở mọi tầng:** số lần gọi downstream bị nhân lên nhiều lần.
- **Không có idempotency:** timeout không rõ kết quả dẫn đến tạo tài nguyên hoặc triển khai trùng.
- **Bỏ qua Retry-After:** client làm tăng tải khi server đã yêu cầu giảm tốc độ.
- **Dùng retry thay cho circuit breaker:** dependency đang hỏng vẫn nhận thêm request.
- **Không giới hạn concurrency:** retry chiếm hết worker và connection pool.
- **Giữ worker ngủ trong backoff dài:** giảm throughput và làm cạn worker pool.
- **Không có trạng thái khi hết retry:** người dùng không biết operation thất bại, hết hạn hay cần can thiệp.
- **Không đo retry amplification:** tải downstream tăng mà dashboard chỉ cho thấy số request nghiệp vụ.

## Checklist thiết kế timeout và retry

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Timeout | Có connection, response và per-attempt timeout phù hợp không? |
| Deadline | Toàn operation có deadline và cách truyền qua các dependency không? |
| Classification | Lỗi retryable, permanent và unknown outcome được phân biệt thế nào? |
| Attempts | Max attempts có tính rõ lần đầu và số retry bổ sung không? |
| Backoff | Có exponential backoff, multiplier và cap không? |
| Jitter | Có jitter để tránh retry đồng loạt không? |
| Retry-After | Client có tôn trọng tín hiệu điều tiết tải của server không? |
| Budget | Có max elapsed, retry budget và concurrency limit không? |
| Idempotency | Side effect có thể chạy lại an toàn hoặc được tra cứu trước khi retry không? |
| Layering | Đã xác định tầng chịu trách nhiệm retry và tránh nhân retry qua nhiều tầng chưa? |
| Protection | Có circuit breaker, bulkhead và rate limit khi dependency quá tải không? |
| Async state | Operation có trạng thái RETRYING, FAILED, TIMED_OUT hoặc NEEDS_INTERVENTION rõ không? |
| Queue/workflow | Lease, delayed retry, checkpoint và DLQ có được cấu hình phù hợp không? |
| Observability | Có attempt count, retry reason, budget exhaustion, deadline và retry amplification không? |
| Testing | Đã kiểm thử timeout, unknown outcome, burst retry, hết deadline và side effect trùng chưa? |

## Kết luận

Retry giúp IDP phục hồi trước lỗi tạm thời, nhưng chỉ hiệu quả khi được giới hạn bởi timeout, deadline, max attempts và retry budget. Exponential backoff cùng jitter phân tán tải; phân loại lỗi ngăn thử lại những request cần sửa dữ liệu hoặc quyền; idempotency bảo vệ side effect khi kết quả lần trước chưa rõ.

Đội platform engineering cần phối hợp retry với Retry-After, circuit breaker, bulkhead, rate limit và concurrency control. Queue worker, workflow activity và reconciliation controller có thể dùng cùng nguyên tắc nhưng cần policy phù hợp với vòng đời công việc. Khi mỗi operation có deadline, trạng thái và telemetry rõ ràng, developer biết yêu cầu đang được xử lý đến đâu và nền tảng có thể phục hồi mà không khuếch đại sự cố.

