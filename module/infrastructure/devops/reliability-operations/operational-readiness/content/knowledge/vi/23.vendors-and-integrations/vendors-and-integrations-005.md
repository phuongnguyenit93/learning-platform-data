# Chuẩn bị tình huống phụ thuộc chậm, lỗi hoặc thay đổi giao diện

Một dịch vụ production hiếm khi hoạt động độc lập. Nó có thể gọi API thanh toán, identity provider, dịch vụ gửi email, hệ thống vận chuyển, cloud storage, database dùng chung hoặc một nền tảng nội bộ khác. Khi một dependency phản hồi chậm, trả lỗi hoặc thay đổi giao diện, tác động có thể lan qua nhiều tầng: request chờ lâu, thread và connection bị giữ, retry tăng, queue backlog tích tụ, dữ liệu không đồng bộ hoặc người dùng nhận kết quả không nhất quán.

Sẵn sàng vận hành trước các tình huống này nghĩa là biết dependency nào nằm trên critical path, hiểu contract và giới hạn của nó, thiết kế timeout/retry/fallback có kiểm soát, phát hiện thay đổi tương thích, và xác minh hành trình nghiệp vụ sau khi dependency phục hồi. Đội ngũ cần chuẩn bị cả trường hợp provider ngừng hoàn toàn, chỉ một phần chức năng bị lỗi, latency tăng theo từng đợt, quota bị giới hạn, chứng thư hết hạn, webhook đến trễ hoặc API thay đổi schema/semantics.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đánh giá dependency readiness là một phần của quyết định đưa dịch vụ vào production. Module học đánh giá mức sẵn sàng vận hành từ ownership, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Vì vậy, mỗi tích hợp cần có owner, contract version, timeout budget, retry policy, giới hạn tải, degraded mode, dashboard, alert và quy trình phối hợp với bên cung cấp. Operational Readiness Review (ORR) cần kiểm tra bằng chứng từ code/config, thử nghiệm lỗi và diễn tập phục hồi, thay vì chỉ xác nhận rằng một lần gọi API thử nghiệm đã thành công.

## 1. Nhận diện dependency và failure mode

### 1.1. Phân loại dependency

Dependency có thể là nội bộ hoặc bên ngoài, đồng bộ hoặc bất đồng bộ, bắt buộc hoặc tùy chọn. Phân loại giúp xác định tác động khi nó không sẵn sàng.

| Loại | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Synchronous API | Payment, identity, shipping quote | Request có thể chờ bao lâu? Có fallback an toàn không? |
| Asynchronous integration | Webhook, message broker, event stream | Retry, ordering, duplicate và replay hoạt động thế nào? |
| Data dependency | Database, object storage, search index | Nguồn dữ liệu chuẩn là gì? Có thể phục hồi/rebuild không? |
| Platform dependency | DNS, certificate, secrets, cloud control plane | Failure domain nào có thể làm nhiều service cùng lỗi? |
| Shared internal service | Customer profile, pricing, authorization | Có quota, capacity và owner trực không? |
| External SaaS/provider | Email, fraud detection, tax, analytics | SLA/support entitlement và giới hạn nhà cung cấp ra sao? |

Một dependency có thể có nhiều dạng cùng lúc. Ví dụ payment provider vừa có API đồng bộ để tạo payment intent, vừa gửi webhook bất đồng bộ để thông báo kết quả. Hai đường này có failure mode và cách xác minh khác nhau.

### 1.2. Phân biệt lỗi cục bộ và lỗi dependency

Một request timeout không chứng minh provider đã ngừng hoạt động. Lỗi có thể phát sinh ở DNS, TLS handshake, proxy, connection pool, mạng, gateway, client timeout hoặc xử lý phía provider. Cần phân biệt:

- Không phân giải được hostname.
- Không thiết lập được TCP/TLS connection.
- Connection thành công nhưng response header/body chậm.
- Provider trả lỗi có chủ đích như 429, 401, 403 hoặc 5xx.
- Response không hợp lệ hoặc không tương thích schema.
- Client timeout nhưng provider có thể đã thực hiện side effect.
- Webhook bị chậm, gửi lặp, sai thứ tự hoặc không gửi.
- Provider đã phục hồi nhưng hệ thống nội bộ còn backlog hoặc trạng thái chưa đồng bộ.

Chẩn đoán phải dùng timestamp, request/correlation reference và tín hiệu ở nhiều lớp. Không tự động quy mọi lỗi 5xx của ứng dụng cho nhà cung cấp.

### 1.3. Xác định mức độ quan trọng

Với từng dependency, xác định nó là:

- **Critical synchronous:** không thể hoàn tất hành trình nếu dependency không phản hồi.
- **Critical asynchronous:** hành trình có thể tiếp nhận tạm thời nhưng không thể hoàn tất nếu sự kiện không được xử lý.
- **Degradable:** có thể tắt hoặc thay thế chức năng trong thời gian giới hạn.
- **Optional/best-effort:** có thể trì hoãn hoặc bỏ qua mà không làm sai trạng thái cốt lõi.

Không chỉ dựa vào tên sản phẩm hoặc mức độ quan trọng kỹ thuật. Hỏi business owner: nếu dependency ngừng trong 5 phút, 1 giờ hoặc 1 ngày, người dùng không thể làm gì, dữ liệu nào bị giữ và nghĩa vụ nào bị ảnh hưởng?

### 1.4. Dependency map và blast radius

Vẽ luồng từ user request qua service, adapter, network, provider và callback/event quay về. Đánh dấu:

- Critical path và optional path.
- Timeout/retry ở từng tầng.
- Shared credentials, DNS, proxy và network path.
- Quota/rate limit và giới hạn concurrency.
- Nguồn dữ liệu chuẩn và nơi lưu idempotency reference.
- Owner nội bộ, contact provider và escalation path.
- Failure domain dùng chung giữa nhiều service.

Một provider duy nhất có thể là dependency chung của nhiều sản phẩm. Nếu tất cả service dùng cùng credential, region hoặc endpoint, blast radius có thể lớn hơn một tích hợp riêng lẻ.

## 2. Xác định contract và kỳ vọng tích hợp

### 2.1. Contract không chỉ là schema

API contract bao gồm cấu trúc request/response, kiểu dữ liệu, trường bắt buộc, mã lỗi, authentication, pagination, idempotency, rate limit, timeout semantics, ordering, retryability và quy tắc thay đổi. Một response có cùng JSON schema nhưng ý nghĩa trường hoặc hành vi side effect thay đổi vẫn có thể phá tích hợp.

Với mỗi dependency, lưu:

- Base URL/endpoint theo môi trường và cách quản lý DNS.
- API/version và schema/event version.
- Authentication method, credential owner và rotation process.
- Request/response examples đã làm sạch.
- Timeout, rate limit, quota và concurrency limit.
- Error codes và cách phân loại retryable/permanent.
- Idempotency semantics và thời gian lưu key phía provider.
- Webhook signature, retry schedule và delivery semantics.
- Deprecation policy, notice period và change communication channel.

Không lưu secret hoặc token thật trong tài liệu contract. Chỉ tham chiếu tới secret manager và owner có quyền quản lý.

### 2.2. Versioning và compatibility

Thay đổi API có thể là additive hoặc breaking. Ví dụ thêm trường optional thường dễ tương thích hơn việc đổi tên trường, thay kiểu dữ liệu, đổi enum hoặc thay semantics của status. Tuy nhiên, thêm enum value cũng có thể làm consumer cũ lỗi nếu code giả định danh sách đóng.

Đánh giá thay đổi theo cả hai hướng:

- **Backward compatibility:** consumer hiện tại có tiếp tục hoạt động với provider version mới không?
- **Forward compatibility:** consumer mới có thể nhận payload từ provider cũ hoặc event đã lưu trước đó không?

Không giả định versioning theo URL luôn đủ. Provider có thể thay đổi behavior trong cùng version hoặc thay response header, authentication, quota và webhook policy. Contract review cần bao phủ các yếu tố này.

### 2.3. Consumer-driven contract tests

Consumer-driven contract test mô tả kỳ vọng cụ thể của consumer đối với provider. Test nên kiểm tra request shape, response fields được sử dụng, error mapping và semantics quan trọng. Có thể dùng provider sandbox, mock có kiểm soát hoặc contract verification pipeline.

Contract test không thay thế integration test thật. Mock có thể không phản ánh rate limit, TLS, eventual consistency hoặc behavior khi timeout. Kết hợp:

- Schema/contract validation trong CI.
- Provider compatibility verification khi có release mới.
- Integration test trên sandbox/test tenant.
- Canary/synthetic check sau rollout.
- Monitoring để phát hiện drift ở production.

### 2.4. Unknown fields và enum mở

Consumer thường nên xử lý an toàn trường mới nếu contract cho phép, nhưng không được âm thầm bỏ qua trường có ý nghĩa bắt buộc. Với enum, xác định rõ cách xử lý giá trị chưa biết: reject, map sang `UNKNOWN`, giữ raw value trong log đã bảo vệ hay chuyển manual review.

Không chuyển một status mới của provider thành success chỉ vì parser không nhận diện. Các trạng thái như `PENDING`, `REQUIRES_ACTION`, `REVERSED` hoặc `UNKNOWN` cần được xử lý theo business state machine.

### 2.5. Contract change và deprecation calendar

Theo dõi version đang dùng, ngày provider ngừng hỗ trợ, ngày hết hạn chứng thư, thay đổi endpoint, giới hạn quota và lịch bảo trì. Mỗi thay đổi cần owner nội bộ, đánh giá ảnh hưởng, test plan, rollout/rollback plan và ngày hoàn tất trước deadline của provider.

Thông báo thay đổi từ provider là một input cần xử lý như change request. Không chờ tới khi endpoint cũ ngừng hoạt động mới bắt đầu tìm hiểu phiên bản mới.

## 3. Thiết kế timeout budget đầu-cuối

### 3.1. Timeout phải dựa trên deadline của request

Timeout ở từng tầng cần nằm trong ngân sách thời gian tổng thể. Nếu API gateway có deadline 3 giây, ứng dụng không nên gọi provider với timeout 10 giây rồi giữ request thread quá hạn. Chia budget cho:

- Queue/wait trước khi xử lý.
- DNS lookup và connection establishment.
- TLS handshake.
- Provider processing/response.
- Retry attempts nếu còn đủ thời gian.
- Serialization, database commit và response trả về client.

Ví dụ minh họa: tổng request budget 2.5 giây có thể dành tối đa 200 ms cho kết nối, 1.2 giây cho provider call, 500 ms cho xử lý nội bộ và phần còn lại làm buffer. Con số thực tế phải dựa trên SLO, latency distribution và contract provider.

### 3.2. Connect timeout và response timeout

Connect timeout giới hạn thời gian thiết lập kết nối; response/read timeout giới hạn thời gian chờ phản hồi sau khi kết nối. Một client có thể cần thêm deadline toàn request để bao gồm mọi lần retry và xử lý nội bộ.

Đặt timeout quá dài giữ tài nguyên và làm sự cố lan rộng. Đặt quá ngắn làm tăng lỗi giả khi latency bình thường có tail cao. Dùng phân phối latency thực tế, mục tiêu người dùng và failure test để chọn giá trị.

### 3.3. Deadline propagation

Truyền deadline hoặc remaining budget qua các service để tầng downstream biết thời gian còn lại. Không để mỗi tầng tự đặt timeout dài hơn tầng gọi nó. Khi deadline gần hết, dừng retry hoặc chuyển sang chế độ xử lý phù hợp.

Với async job, deadline nghiệp vụ có thể dài hơn request timeout. Producer có thể trả accepted, nhưng consumer vẫn phải theo dõi deadline hoàn tất và queue age. Không nhầm timeout của API tiếp nhận với thời hạn cuối của công việc.

### 3.4. Connection pool và resource exhaustion

Timeout dài kết hợp concurrency cao có thể giữ connection, thread, socket và memory. Đặt giới hạn pool/concurrency, queue length và per-dependency bulkhead. Theo dõi pending acquisition, active connection, request in-flight và timeout count.

Một pool riêng cho dependency chậm giúp ngăn nó chiếm toàn bộ tài nguyên của service. Tuy nhiên, pool quá nhỏ có thể tạo bottleneck; cần kiểm thử dưới tải và có alert cho saturation.

## 4. Retry có kiểm soát

### 4.1. Phân loại lỗi trước khi retry

| Kết quả | Xử lý thường phù hợp |
|---|---|
| DNS/connect reset tạm thời | Retry có giới hạn nếu deadline còn đủ |
| Timeout với side effect không rõ | Tra operation/idempotency status trước khi retry |
| HTTP 429 hoặc quota exceeded | Tôn trọng `Retry-After`, giảm tốc và áp dụng rate limit |
| HTTP 5xx transient | Retry có backoff nếu thao tác idempotent hoặc có key |
| HTTP 400/validation | Không retry nguyên trạng; sửa dữ liệu hoặc đưa vào xử lý lỗi |
| HTTP 401/403 | Kiểm tra credential/scope; không retry dồn dập |
| Schema/contract mismatch | Dừng rollout hoặc quarantine; chuyển owner tích hợp xử lý |
| Business rejection | Xử lý theo nghiệp vụ; không coi là lỗi hạ tầng |

Error code của từng provider có thể khác. Mapping phải dựa trên tài liệu contract và test, không chỉ dựa vào status class.

### 4.2. Exponential backoff và jitter

Retry ngay lập tức có thể làm provider quá tải hơn. Exponential backoff tăng thời gian chờ theo attempt; jitter phân tán thời điểm retry giữa nhiều client.

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Đặt `max_attempts`, `max_delay` và tổng retry budget. Nếu provider trả `Retry-After`, policy cần tôn trọng giá trị đó trong giới hạn deadline và contract. Không retry vô hạn.

### 4.3. Tránh retry amplification

Nếu gateway, service, SDK và worker đều retry, một request ban đầu có thể tạo nhiều lời gọi tới provider. Phân công một tầng chịu trách nhiệm retry chính hoặc chia rõ retry budget giữa các tầng. Theo dõi attempts per operation và tổng retry rate.

### 4.4. Idempotency khi retry side effect

Với thao tác tạo payment, tạo shipment hoặc cấp tài nguyên, timeout không chứng minh provider chưa thực hiện. Dùng idempotency key ổn định theo business operation; giữ key qua mọi retry. Lưu provider operation reference và trạng thái gần nhất.

Nếu provider không hỗ trợ idempotency, cần tra cứu trạng thái trước retry hoặc chuyển unknown outcome sang reconciliation/manual review. Không tạo key mới cho cùng một ý định sau mỗi timeout.

### 4.5. Retry queue và dead-letter

Với tích hợp bất đồng bộ, retry có thể dùng delayed queue hoặc retry topic. Xác định ordering implications, TTL, max delivery attempts và DLQ. Poison message hoặc lỗi contract không nên retry vô hạn.

DLQ cần owner, alert, retention, reason code và redrive procedure. Trước khi replay, kiểm tra schema, idempotency, deadline và side effect đã xảy ra hay chưa.

## 5. Circuit breaker, bulkhead và rate limiting

### 5.1. Circuit breaker

Circuit breaker theo dõi lỗi/timeout của dependency và ngăn tiếp tục gọi khi dependency có dấu hiệu không khỏe. Các trạng thái thường gặp:

- **Closed:** request được phép đi qua; breaker theo dõi kết quả.
- **Open:** tạm chặn request để tránh làm cạn tài nguyên hoặc tăng tải cho provider.
- **Half-open:** cho phép một số probe giới hạn để xác định dependency đã phục hồi chưa.

Thiết kế cần xác định failure threshold, rolling window, open duration, half-open probe count và cách phân loại lỗi. Không tính mọi business rejection là dependency failure. Circuit breaker nên được cấu hình theo dependency/operation phù hợp, tránh một lỗi của endpoint phụ làm chặn toàn bộ provider.

### 5.2. Bulkhead

Bulkhead tách tài nguyên cho từng dependency hoặc nhóm công việc. Có thể dùng thread pool, connection pool, concurrency limit hoặc queue riêng. Khi payment provider chậm, nó không nên chiếm hết worker phục vụ API đọc catalog.

Giới hạn phải đi kèm queue capacity và rejection behavior. Nếu chỉ tách thread pool nhưng queue vô hạn, backlog vẫn có thể tăng đến khi cạn memory.

### 5.3. Rate limit và concurrency limit

Rate limit giới hạn request theo thời gian; concurrency limit giới hạn số request đang xử lý. Cả hai cần phối hợp với quota provider, traffic burst và retry. Khi bị throttling, giảm tốc độ phát sinh thay vì tiếp tục gửi request với tốc độ cũ.

Với shared provider, phân bổ budget theo service/tenant/operation để một nhóm không chiếm toàn bộ quota. Theo dõi 429, remaining quota nếu có, request rate và queue age.

### 5.4. Load shedding và backpressure

Khi không thể phục vụ mọi request, ưu tiên traffic quan trọng và từ chối sớm các yêu cầu best-effort theo policy. Backpressure giúp producer giảm tốc khi consumer hoặc dependency không theo kịp. Trả lỗi có thể retry được chỉ khi client có hướng dẫn retry an toàn; nếu không, có thể tạo retry storm.

Không drop âm thầm các giao dịch quan trọng. Nếu từ chối hoặc trì hoãn, ghi nhận trạng thái rõ và cung cấp cách tra cứu.

## 6. Fallback và degraded mode

### 6.1. Xác định hành vi khi dependency không sẵn sàng

Với mỗi dependency, ghi rõ hành vi khi timeout, lỗi, quota exhaustion hoặc contract mismatch:

- Fail closed: từ chối thao tác khi không thể bảo đảm tính đúng đắn/bảo mật.
- Fail open: tiếp tục với giới hạn khi rủi ro được chấp nhận rõ.
- Serve stale: dùng dữ liệu cache cũ trong giới hạn tuổi và semantics.
- Queue for later: lưu yêu cầu bền vững và xử lý sau.
- Disable optional feature: tắt chức năng phụ, giữ core journey.
- Switch provider/region: chuyển sang endpoint hoặc provider dự phòng đã kiểm thử.
- Manual review: giữ trạng thái unknown và chuyển người có thẩm quyền.

Không chọn fallback chỉ vì nó giúp API trả response nhanh. Fallback phải giữ invariant nghiệp vụ và không tạo dữ liệu sai.

### 6.2. Fail open và fail closed

Đối với authentication, authorization, fraud control hoặc kiểm tra tuân thủ, fail open có thể cho phép hành động không được phép. Fail closed bảo vệ an toàn nhưng có thể làm gián đoạn chức năng. Quyết định phải dựa trên risk assessment, business owner và policy, không phải một default chung cho mọi dependency.

### 6.3. Cache và stale data

Cache có thể giảm phụ thuộc vào provider nhưng cần xác định freshness, TTL, invalidation và mức độ chấp nhận dữ liệu cũ. Không dùng stale authorization, pricing hoặc payment state nếu có thể gây vi phạm nghiệp vụ. Dashboard phải thể hiện khi đang dùng dữ liệu stale.

### 6.4. Queue for later

Nếu có thể tiếp nhận yêu cầu nhưng provider đang lỗi, lưu command vào durable queue/outbox với idempotency key, deadline, schema version và trạng thái dễ tra cứu. Xác định capacity, retention, retry và cách thông báo người dùng rằng xử lý đang chờ.

Không queue một yêu cầu nếu nó sẽ mất hiệu lực trước khi provider phục hồi hoặc nếu việc thực hiện muộn có thể gây side effect không mong muốn.

### 6.5. Provider fallback và active-active

Chuyển sang provider dự phòng cần đánh giá contract, semantics, dữ liệu, credential, quota, pricing, latency và khả năng đồng bộ. Hai provider không nhất thiết xử lý cùng một request giống nhau. Tránh gửi song song cùng side effect tới hai provider trừ khi có cơ chế idempotency và reconciliation đã được chứng minh.

Failback về provider chính cũng cần điều kiện ổn định, kiểm tra dữ liệu và ramp traffic. Không tự động chuyển qua lại liên tục khi health signal dao động.

### 6.6. Điều kiện thoát degraded mode

Định nghĩa trước điều kiện quay về full operation: provider khỏe ổn định trong cửa sổ, error/latency dưới ngưỡng, quota đủ, contract tương thích, backlog có kế hoạch drain và unknown outcomes được xử lý. Ghi người phê duyệt, cách ramp traffic và điều kiện abort.

## 7. Chuẩn bị khi API hoặc schema thay đổi

### 7.1. Phân loại thay đổi

| Thay đổi | Rủi ro thường gặp | Kiểm soát |
|---|---|---|
| Thêm trường optional | Parser strict hoặc validator từ chối field mới | Test unknown fields và schema compatibility |
| Thêm enum value | Consumer cũ không xử lý giá trị mới | Enum mở, default/unknown state và test |
| Đổi tên/xóa trường | Consumer mất dữ liệu hoặc parse fail | Versioning, dual-read/write và migration window |
| Đổi kiểu dữ liệu | Runtime/type error, rounding hoặc serialization issue | Contract test và compatibility gate |
| Đổi semantics status | State machine chuyển sai trạng thái | Business contract review và scenario tests |
| Đổi auth/signature | Request bị 401/403 hoặc webhook reject | Credential/certificate rotation exercise |
| Đổi rate limit/quota | Throttling tăng khi tải cao | Load test và budget update |
| Đổi webhook retry/order | Duplicate hoặc out-of-order events | Idempotency, sequence/version và replay test |
| Ngừng endpoint/version | Outage khi cutover | Deprecation calendar, canary và rollback |

### 7.2. Expand-and-contract migration

Khi thay schema có breaking change, có thể dùng chiến lược expand-and-contract:

1. Mở rộng schema để hỗ trợ cả format cũ và mới.
2. Deploy consumer có thể đọc cả hai format.
3. Chuyển producer/provider sang format mới theo giai đoạn.
4. Theo dõi consumer errors và dữ liệu.
5. Chỉ loại bỏ format cũ khi không còn consumer sử dụng và có bằng chứng.

Với provider ngoài, tổ chức có thể không kiểm soát rollout. Khi đó cần adapter/version translation, contract tests và kế hoạch chuyển đổi trước deprecation deadline.

### 7.3. Adapter boundary

Đặt logic riêng của provider trong adapter để phần nghiệp vụ không phụ thuộc trực tiếp vào payload hoặc error code cụ thể. Adapter chuyển đổi request/response thành model nội bộ ổn định, chuẩn hóa lỗi và áp dụng timeout/retry policy.

Không để abstraction che giấu khác biệt nghiệp vụ quan trọng giữa providers. Ví dụ payment provider A hỗ trợ authorization/capture riêng, provider B chỉ hỗ trợ charge ngay; adapter phải thể hiện rõ capability thay vì giả lập semantics sai.

### 7.4. Contract test và release gate

Mỗi thay đổi adapter hoặc provider version cần chạy:

- Schema validation và serialization tests.
- Consumer contract tests.
- Error mapping và unknown enum tests.
- Timeout/retry/idempotency tests.
- Webhook signature, duplicate và ordering tests.
- Sandbox integration tests.
- Canary/synthetic checks và rollback verification.

Nếu provider có sandbox không đầy đủ, ghi rõ phần không thể kiểm chứng và bổ sung production monitoring có giới hạn rủi ro. Không tuyên bố compatibility đã được xác minh nếu chỉ chạy unit test trên mock.

## 8. Webhook và event integration

### 8.1. Xác thực webhook

Webhook endpoint cần xác minh signature theo cơ chế provider, timestamp/tolerance để chống replay, secret rotation và TLS. Không tin payload chỉ vì request đến từ internet hoặc IP được cho là của provider.

Lưu ý raw body có thể cần cho signature verification; sau xác minh, xử lý và lưu theo data policy. Không log secret/signature material hoặc payload nhạy cảm không cần thiết.

### 8.2. Duplicate và delivery semantics

Webhook thường có thể được gửi lại khi provider không nhận acknowledgement. Consumer cần event ID ổn định, idempotency record và xử lý nguyên tử giữa ghi nhận event với thay đổi nghiệp vụ nội bộ khi có thể.

Ack chỉ sau khi event được lưu bền vững theo semantics đã chọn. Nếu xử lý lâu, nhận event vào durable inbox rồi xử lý async để tránh provider timeout và gửi lặp.

### 8.3. Out-of-order và event version

Không giả định webhook đến đúng thứ tự. Dùng sequence/version hoặc truy vấn trạng thái chuẩn từ provider khi cần. Một event `payment.updated` cũ không nên ghi đè trạng thái mới hơn. Với event không thể bỏ qua, buffer hoặc reconciliation theo business key.

### 8.4. Webhook retry, DLQ và replay

Xác định provider retry schedule, thời gian giữ event, response code được coi là acknowledgement và cách yêu cầu redelivery. Nội bộ cần metric delivery failures, signature failures, duplicate suppression, processing lag và DLQ.

Trước replay, xác minh signature/evidence gốc nếu cần, schema version, idempotency key và trạng thái side effect. Giới hạn tốc độ replay để tránh tạo tải đột biến.

## 9. Credential, certificate và trust boundary

### 9.1. Credential lifecycle

Mỗi tích hợp cần owner cho API key, OAuth client, certificate hoặc workload identity. Credential phải được lưu trong secret manager, có scope tối thiểu, rotation schedule và quy trình revoke khi nghi ngờ lộ.

Không để secret trong source code, image, log, ticket hoặc tài liệu runbook. Tránh credential dùng chung cho nhiều service nếu có thể tách theo workload để giảm blast radius.

### 9.2. Rotation không gián đoạn

Nếu provider hỗ trợ hai key cùng tồn tại, dùng overlap window: tạo key mới, cập nhật secret, xác minh request, chuyển toàn bộ workload, sau đó revoke key cũ. Theo dõi lỗi authentication trong suốt quá trình.

Nếu không có overlap, cần kế hoạch phối hợp và maintenance/mitigation phù hợp. Không rotate đồng loạt khi chưa biết service nào đang dùng credential.

### 9.3. Certificate và TLS

Theo dõi expiry, chain, hostname, trust store và thời điểm provider thay certificate. Alert đủ sớm để xử lý rotation. Không tắt TLS verification để chữa cháy. Nếu certificate provider thay đổi, kiểm tra chain trên môi trường thử nghiệm và canary trước khi mở rộng.

### 9.4. Least privilege và network controls

Credential chỉ nên có scope cần thiết; network egress chỉ tới endpoint cần dùng nếu kiến trúc hỗ trợ. Webhook ingress cần xác minh chữ ký và giới hạn request. Tách sandbox/test credentials khỏi production credentials.

## 10. Quan sát dependency và phát hiện suy giảm

### 10.1. Metrics tối thiểu

Theo dõi theo provider/operation với label set hữu hạn:

- Request rate và in-flight concurrency.
- Success/error rate theo error category/status class.
- Connect latency, response latency và end-to-end duration.
- Timeout, connection failure, DNS/TLS failure.
- 429/throttling và quota utilization nếu có.
- Retry attempts, retry success và retry exhaustion.
- Circuit breaker state và fallback activation.
- Queue age, webhook delivery lag, DLQ và replay count.
- Idempotency conflict/duplicate suppression.
- Credential/certificate expiry horizon.

Không đưa request ID, payment ID, email hoặc raw URL vào metric label. Dùng correlation ID trong logs/traces có kiểm soát.

### 10.2. Phân biệt provider health và consumer experience

Provider status page có thể xanh trong khi một region, tenant, operation hoặc credential cụ thể của bạn lỗi. Ngược lại, provider có incident nhưng chức năng bạn dùng vẫn hoạt động. Kết hợp provider status, synthetic transaction, client-side metrics và business journey SLI.

### 10.3. Alert theo triệu chứng và tác động

Alert nên dựa trên tỷ lệ lỗi/latency so với baseline, deadline miss, retry amplification, circuit open duration, queue age và business completion. Tách cảnh báo cho:

- Dependency degraded nhưng fallback đang giữ được journey.
- Dependency outage làm critical path không hoàn tất.
- Credential/certificate sắp hết hạn.
- Contract/schema mismatch tăng sau rollout.
- Webhook backlog hoặc DLQ vượt ngưỡng.
- Quota gần cạn hoặc provider throttling.

Mỗi alert cần owner, severity, runbook và escalation. Tránh paging liên tục cho lỗi đã được circuit breaker cô lập mà không có user impact; vẫn cần theo dõi và xử lý nguyên nhân.

### 10.4. Dashboard dependency

Dashboard nên cho phép so sánh latency/error theo operation, region, version và provider; hiển thị retry, circuit state, quota, queue age, fallback usage và business SLI. Gắn link tới provider status, contract version và runbook.

## 11. Quy trình ứng phó khi dependency chậm hoặc lỗi

### Bước 1: Xác nhận triệu chứng và impact

Kiểm tra request/error/latency theo operation, region và service. Xác định journey nào bị ảnh hưởng, mức độ và thời điểm bắt đầu. Không chỉ dựa vào provider status page.

### Bước 2: Xác định lớp lỗi

Phân biệt DNS, TLS, connect, timeout, provider response, quota, schema, auth hoặc webhook delivery. Dùng trace/log và client metrics để tìm ranh giới lỗi.

### Bước 3: Kiểm tra thay đổi gần đây

Đối chiếu deployment, config, credential rotation, certificate, endpoint/version, provider notice và traffic pattern. Ghi giả thuyết và evidence.

### Bước 4: Kích hoạt bảo vệ

Xác minh timeout, retry budget, circuit breaker, bulkhead, rate limit và backpressure đang hoạt động. Nếu chưa có guardrail, phối hợp IC/owner trước khi thay đổi production.

### Bước 5: Chọn degraded mode

Quyết định fail closed/open, queue for later, stale read, disable optional feature hoặc chuyển provider. Xác nhận business invariant, thông báo và giới hạn thời gian.

### Bước 6: Phối hợp provider

Mở case qua kênh hỗ trợ được phê duyệt. Cung cấp timestamp, region, operation, request reference đã làm sạch, error code và impact. Không gửi secret hoặc dữ liệu khách hàng không cần thiết.

### Bước 7: Theo dõi phục hồi và xử lý backlog

Không tắt circuit breaker hoặc mở full traffic ngay khi một probe thành công. Dùng half-open/synthetic test, ramp traffic và quan sát latency/error. Replay queue theo tốc độ giới hạn, kiểm tra idempotency và deadline.

### Bước 8: Xác minh business journey

Kiểm tra completion rate, trạng thái giao dịch, webhook, reconciliation và unknown outcomes. Component/provider healthy chưa đủ để đóng incident.

### Bước 9: Khôi phục cấu hình bình thường

Chỉ thoát degraded mode khi điều kiện ổn định đạt, backlog có kế hoạch và owner phê duyệt. Gỡ temporary workaround, đóng case phù hợp và ghi timeline.

### Bước 10: Post-incident review

Đánh giá timeout/retry/circuit policy, provider communication, contract tests, alerting và runbook. Giao action item có owner, deadline và cách xác minh.

## 12. Ví dụ: Payment API chậm và thay đổi enum trạng thái

Giả sử Order API gọi payment provider để tạo payment intent. Provider bắt đầu phản hồi chậm; một số request timeout sau khi provider có thể đã tạo intent. Sau đó provider phát hành một trạng thái mới `REQUIRES_ACTION`, trong khi consumer hiện tại chỉ biết `AUTHORIZED`, `DECLINED` và `PENDING`.

### 12.1. Phản ứng với latency

Dashboard cho thấy response latency tăng và timeout rate tăng. Client áp dụng deadline, connect/read timeout, retry có giới hạn và circuit breaker. Các request tạo payment dùng idempotency key ổn định theo payment attempt. Khi timeout không rõ kết quả, service tra operation reference trước khi retry để tránh tạo intent hoặc charge trùng.

### 12.2. Giữ hành trình ở trạng thái an toàn

Order không tự đánh dấu payment thất bại chỉ vì timeout. Nó lưu trạng thái `PAYMENT_UNKNOWN` hoặc trạng thái tương đương, thông báo cho người dùng theo policy và đưa giao dịch vào reconciliation. Các chức năng không phụ thuộc payment có thể tiếp tục nếu business owner chấp nhận degraded mode.

### 12.3. Xử lý contract change

Contract monitoring hoặc provider notice phát hiện enum mới. Consumer không map `REQUIRES_ACTION` thành success hay decline. Adapter chuyển trạng thái mới thành state nội bộ rõ ràng, yêu cầu hành động tiếp theo hoặc manual review tùy semantics. Contract test được bổ sung trước khi rollout rộng.

### 12.4. Xác minh sau phục hồi

Khi provider latency trở lại bình thường, circuit breaker chuyển half-open rồi closed sau các probe đạt. Nhóm xử lý giao dịch unknown bằng provider reference, kiểm tra webhook đến trễ/lặp và đối soát order/payment. Chỉ sau khi business state nhất quán mới kết thúc degraded mode.

### 12.5. Bài học vận hành

Incident không chỉ là “payment API timeout”. Nó kết hợp latency, unknown side effect, contract evolution và event delivery. Readiness cần kiểm tra cả bốn: timeout/retry policy, idempotency, unknown enum behavior và reconciliation.

## 13. Runbook và mẫu cấu hình tích hợp

### 13.1. Mẫu runbook dependency degradation

```yaml
dependency_runbook:
  service: <service-name>
  dependency: <provider-or-service>
  owner: <internal-owner>
  provider_contact: <approved-support-channel>
  operations:
    - <operation-name>
  contract_version: <version>
  symptoms:
    - <timeout-or-error-signal>
  checks:
    - question: <what-to-confirm>
      source: <dashboard-log-trace-provider-status>
      expected: <normal-or-abnormal-signal>
  protections:
    timeout_budget: <duration>
    retry_limit: <count>
    circuit_breaker: <policy-reference>
    concurrency_limit: <limit>
  degraded_mode:
    behavior: <fail-closed-queue-stale-disable-fallback>
    max_duration: <duration>
    exit_condition: <verified-condition>
  validation:
    business_sli: <journey-metric>
    reconciliation: <procedure-reference>
  escalation:
    trigger: <impact-or-duration>
    role: <incident-commander-or-owner>
```

### 13.2. Mẫu contract inventory

```yaml
integration:
  name: <dependency-name>
  owner: <team-or-role>
  provider: <provider-name>
  environment_endpoints:
    sandbox: <endpoint-reference>
    production: <endpoint-reference>
  api_version: <version>
  auth_method: <workload-identity-oauth-mtls>
  timeout:
    connect: <duration>
    response: <duration>
    overall_deadline: <duration>
  retry:
    max_attempts: <count>
    backoff: <policy-reference>
    idempotency: <key-strategy>
  limits:
    requests_per_second: <agreed-limit>
    max_concurrency: <limit>
  contract_tests: <pipeline-reference>
  deprecation_date: <date-or-none>
  runbook: <runbook-reference>
```

Đây là cấu trúc tham khảo. Không điền credential, secret hoặc URL nội bộ nhạy cảm vào tài liệu chia sẻ rộng; dùng reference được quản lý theo policy.

## 14. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Dependency inventory | Dependency map, criticality, owner và failure domain | Tabletop dependency outage và xác định blast radius |
| Contract | API/schema version, error semantics, auth, quota và deprecation | Contract review và compatibility test |
| Timeout | End-to-end deadline budget và connect/response timeout | Latency test, timeout injection và resource observation |
| Retry/idempotency | Retry classification, backoff, stable key và unknown outcome policy | Mô phỏng timeout sau side effect và xác minh không duplicate |
| Circuit/bulkhead | Threshold, open/half-open, pool/queue/concurrency limit | Fault injection và kiểm tra isolation |
| Rate limit | Quota, 429 handling, Retry-After và traffic shaping | Load test tới ngưỡng và xác minh backpressure |
| Degraded mode | Fail-open/closed, queue/stale/fallback và exit condition | Diễn tập provider outage và business validation |
| Contract evolution | Consumer contract test, schema compatibility và deprecation plan | Test enum/field/type change trước rollout |
| Webhook/event | Signature, duplicate, ordering, retry, DLQ và replay | Gửi duplicate/out-of-order/invalid signature test |
| Credential/trust | Secret owner, rotation, certificate expiry và least privilege | Rotation exercise và authentication monitoring |
| Observability | Latency/error/retry/quota/circuit/queue/business SLI | Dashboard và alert exercise |
| Incident response | Runbook, provider contact, escalation và evidence packet | Tabletop với provider chậm/lỗi/contract change |
| Recovery | Backlog drain, reconciliation và return-to-normal criteria | End-to-end recovery drill |

### 14.1. Tiêu chí sẵn sàng

Một tích hợp có thể được xem là sẵn sàng khi:

- Dependency, owner, criticality, blast radius và support path được xác định.
- Contract/version, error semantics, quota và deprecation được quản lý.
- Timeout nằm trong deadline tổng và không làm cạn tài nguyên service.
- Retry có phân loại lỗi, backoff/jitter, giới hạn và idempotency phù hợp.
- Circuit breaker, bulkhead, rate limit và backpressure được kiểm thử khi cần.
- Degraded/fallback mode giữ invariant nghiệp vụ và có exit condition.
- Contract/schema changes được kiểm tra trước rollout và có kế hoạch migration.
- Webhook/event có signature validation, duplicate/out-of-order handling và replay control.
- Credential/certificate có owner, rotation và expiry monitoring.
- Dashboard/alert phản ánh dependency health lẫn business journey impact.
- Runbook, escalation và provider contact có thể dùng được ngoài giờ.
- Đã diễn tập dependency outage, latency, contract change và phục hồi/backlog.

Nếu một dependency quan trọng chỉ được kiểm thử trong trạng thái bình thường, chưa có bằng chứng rằng tích hợp có thể chịu lỗi hoặc thay đổi của provider.

## 15. Checklist trước production

### Dependency và contract

- [ ] Có dependency map, criticality, owner và blast radius.
- [ ] Biết endpoint/version và môi trường sandbox/production.
- [ ] Contract bao gồm schema, error semantics, auth, quota và webhook.
- [ ] Có lịch deprecation, certificate expiry và provider change notice.
- [ ] Có consumer contract/integration tests và release gate.

### Resilience

- [ ] Timeout budget phù hợp deadline đầu-cuối.
- [ ] Retry phân loại lỗi, có backoff/jitter và giới hạn.
- [ ] Side effect có idempotency hoặc unknown outcome handling.
- [ ] Có circuit breaker/bulkhead/rate limit khi phù hợp.
- [ ] Có backpressure/load shedding và queue capacity giới hạn.
- [ ] Degraded mode có giới hạn, thông báo và exit condition.

### Event, security và dữ liệu

- [ ] Webhook signature và replay protection được xác minh.
- [ ] Duplicate/out-of-order event có policy.
- [ ] DLQ/replay có owner, retention và kiểm soát tốc độ.
- [ ] Secret/certificate có owner, rotation và expiry alert.
- [ ] Sandbox credential được tách khỏi production.
- [ ] Có reconciliation cho unknown outcome và side effect ngoài.

### Vận hành và ORR

- [ ] Dashboard dependency và business SLI có dữ liệu.
- [ ] Alert có owner, severity và runbook.
- [ ] Provider support contact và entitlement được xác nhận.
- [ ] Có runbook khi provider chậm, lỗi, throttling hoặc đổi contract.
- [ ] Đã diễn tập timeout, outage, contract change và phục hồi.
- [ ] Backlog, reconciliation và return-to-normal có tiêu chí xác minh.
- [ ] Findings có owner, deadline và bằng chứng đóng.

## 16. Những sai lầm thường gặp

**Chỉ kiểm tra happy path.** Một request thành công không chứng minh tích hợp chịu được latency, outage, quota hoặc schema change. Thử các failure mode đại diện.

**Timeout dài hơn deadline của caller.** Request vẫn chờ khi người dùng đã timeout, giữ tài nguyên và tăng tải. Chia timeout budget từ đầu-cuối.

**Retry mọi lỗi.** Retry validation, auth hoặc business rejection không giúp phục hồi và có thể tạo tải. Phân loại error semantics theo provider.

**Retry không có idempotency.** Timeout có thể xảy ra sau side effect. Tra trạng thái hoặc dùng stable key trước khi gửi lại.

**Circuit breaker dùng chung cho mọi operation.** Một endpoint phụ có thể làm ngắt cả provider. Tách breaker theo operation/failure domain phù hợp.

**Fallback trả success giả.** Người dùng tưởng giao dịch hoàn tất dù dependency chưa thực hiện. Biểu diễn trạng thái pending/degraded rõ và có cách tra cứu.

**Dùng mock làm bằng chứng duy nhất.** Mock không phản ánh quota, TLS, eventual consistency hoặc provider retry. Bổ sung sandbox, canary và fault test.

**Bỏ qua enum hoặc field mới.** Parser có thể chạy nhưng state machine xử lý sai. Kiểm thử unknown values và business semantics.

**Không quản lý deprecation.** Provider có thể ngừng endpoint trước khi đội tích hợp hoàn thành migration. Duy trì calendar và owner.

**Tắt TLS hoặc signature verification để khắc phục nhanh.** Mất trust boundary và mở đường cho request giả mạo. Dùng quy trình certificate/secret recovery.

**Mở full traffic ngay khi provider status xanh.** Latency, quota hoặc backlog có thể chưa ổn định. Probe, half-open, ramp traffic và xác minh business SLI.

## 17. Duy trì khả năng chống lỗi tích hợp

Dependency thay đổi theo thời gian: provider thêm version, đổi quota, certificate, endpoint, retry schedule hoặc semantics; service nội bộ thay đổi schema và traffic. Mỗi thay đổi cần được xử lý qua quy trình change management với owner, impact assessment, test evidence, rollout plan và rollback/degraded strategy.

Định kỳ xem lại timeout distribution, retry amplification, circuit open duration, quota utilization, webhook lag, DLQ, unknown outcomes và business completion. So sánh với SLO và chi phí vận hành; điều chỉnh timeout, concurrency và rate limit dựa trên tải thực tế. Rà soát deprecation calendar, credential/certificate expiry và contact provider trước khi có incident.

Sau incident, phân biệt lỗi khởi phát từ provider với lỗi bị khuếch đại bởi client behavior. Một provider chậm có thể bình thường hóa sau vài phút, nhưng retry storm, pool exhaustion hoặc queue backlog nội bộ vẫn kéo dài outage. Cập nhật policy và diễn tập lại để bảo đảm guardrail hoạt động.

Service owner chịu trách nhiệm tác động hành trình; integration owner quản lý adapter/contract; platform/operations owner quản lý timeout, pool, network và observability; security owner quản lý trust, credential và webhook verification; provider relationship owner duy trì support path và change notices; incident commander điều phối khi dependency gây sự cố. Các vai trò cần được ghi trong service catalog/runbook và có người thay thế.

Một tích hợp sẵn sàng production không chỉ có thể gọi provider khi mọi thứ bình thường. Nó phải giới hạn được tác động khi provider chậm, bảo vệ tài nguyên khi provider lỗi, giữ trạng thái nghiệp vụ an toàn khi kết quả không rõ và thích nghi có kiểm soát khi contract thay đổi. Khi các tình huống này được thiết kế, quan sát và diễn tập trước, đội ngũ có thể duy trì dịch vụ ổn định hơn và đưa ra quyết định phục hồi dựa trên bằng chứng.
