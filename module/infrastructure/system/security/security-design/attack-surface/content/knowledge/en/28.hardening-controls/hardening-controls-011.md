# Rate limiting: kiểm soát tốc độ truy cập để bảo vệ dịch vụ và tài nguyên

**Rate limiting** là cơ chế giới hạn số lượng request, operation hoặc mức tiêu thụ tài nguyên trong một khoảng thời gian hoặc theo một ngân sách xác định. Mục tiêu là giảm abuse, credential attack, scraping, spam, resource exhaustion và chi phí ngoài dự kiến; đồng thời giữ công bằng giữa người dùng, tenant và dịch vụ.

Rate limiting là một phần của bề mặt tấn công vì policy, counter, identity key, gateway, API, queue và storage đều có thể bị lạm dụng hoặc cấu hình sai. Giới hạn quá rộng có thể cho phép một principal làm cạn tài nguyên; giới hạn quá chặt có thể gây từ chối dịch vụ cho người dùng hợp lệ. Một hệ thống chỉ giới hạn theo IP có thể bị bypass qua proxy hoặc gây ảnh hưởng nhiều người dùng cùng NAT. Một hệ thống chỉ giới hạn ở gateway có thể bỏ sót đường gọi trực tiếp vào backend hoặc job nội bộ.

Bài học này tập trung vào cách xác định tài nguyên cần bảo vệ, chọn dimension và thuật toán, triển khai enforcement nhiều lớp, xử lý distributed environment, chống bypass, đo lường và kiểm thử rate limiting.

## 1. Rate limiting trong bề mặt tấn công

Rate limiting kiểm soát tốc độ hoặc khối lượng thao tác. Nó có thể áp dụng cho:

- HTTP request theo IP, user, API key, token, tenant hoặc route.
- Login, password reset, MFA challenge và token issuance.
- API operation tốn tài nguyên như search, export, report hoặc upload.
- Database query, cache miss, external API call và background job.
- Message publish/consume và event processing.
- Email, SMS, notification và webhook delivery.
- File conversion, image processing, archive extraction và AI inference.
- Administrative action, bulk operation và resource provisioning.
- Chi phí cloud, compute, storage, bandwidth hoặc third-party service.

Một policy rate limit cần xác định:

- **Subject:** ai hoặc thành phần nào bị giới hạn?
- **Action:** request/operation nào được tính?
- **Resource:** tài nguyên hoặc dịch vụ nào cần bảo vệ?
- **Budget:** bao nhiêu request/cost được phép?
- **Window:** trong khoảng thời gian nào?
- **Burst:** có cho phép tăng đột biến ngắn hạn không?
- **Scope:** giới hạn theo user, tenant, route, region hay toàn hệ thống?
- **Enforcement:** thành phần nào thực thi và xử lý khi counter lỗi?
- **Feedback:** client nhận thông tin retry/limit thế nào?

### 1.1. Rate limiting khác với quota và concurrency limit

| Cơ chế | Mục đích | Ví dụ |
|---|---|---|
| Rate limit | Giới hạn tốc độ theo thời gian | 100 request/phút |
| Quota | Giới hạn tổng ngân sách trong chu kỳ | 50.000 API call/tháng |
| Concurrency limit | Giới hạn tác vụ đang chạy đồng thời | 10 export/job cùng lúc |
| Payload limit | Giới hạn kích thước mỗi request | 10 MB/request |
| Timeout | Giới hạn thời gian xử lý | 5 giây/request |
| Circuit breaker | Ngừng gọi dependency đang lỗi | Tạm dừng external API |
| Queue bound | Giới hạn công việc chờ | 1.000 message |

Các cơ chế bổ sung cho nhau. Rate limit không thay thế payload size limit, timeout, concurrency control hoặc quota. Một request duy nhất có thể tiêu tốn rất nhiều CPU/memory; nhiều request nhỏ có thể gây chi phí lớn khi mỗi request kích hoạt external API hoặc truy vấn đắt.

### 1.2. Vì sao rate limiting là security control?

Rate limiting có thể giảm:

- Brute force và credential stuffing.
- Password reset/MFA abuse.
- Enumeration và scraping.
- API flooding và denial of service ở tầng ứng dụng.
- Spam, email/SMS abuse và webhook flooding.
- Resource exhaustion qua query hoặc file processing.
- Chi phí tăng bất thường do automation hoặc compromised key.
- Một tenant chiếm hết capacity của hệ thống dùng chung.

Rate limit không ngăn mọi DDoS ở network layer. Cần kết hợp upstream DDoS protection, WAF, network filtering, caching, autoscaling, queue, admission control và incident response.

## 2. Xác định tài nguyên và mục tiêu bảo vệ

Không bắt đầu bằng một con số request/phút chung cho mọi endpoint. Xác định bottleneck và business impact trước.

Tài nguyên cần bảo vệ:

- CPU, memory và worker thread.
- Connection pool và database query capacity.
- Cache, storage IOPS và object operation.
- Network bandwidth và outbound connection.
- Third-party API quota và per-call cost.
- Queue depth và consumer throughput.
- Email/SMS provider quota.
- Expensive search, report, export và conversion.
- Authentication backend và identity provider.
- Human operator capacity và support workflow.

Mỗi route/action nên có profile:

| Thuộc tính | Câu hỏi |
|---|---|
| Cost per request | Request tiêu tốn bao nhiêu tài nguyên? |
| Peak capacity | Service chịu được throughput nào? |
| Latency budget | Thời gian xử lý mục tiêu? |
| Concurrency | Bao nhiêu operation đồng thời an toàn? |
| Dependency | Có database hoặc vendor quota không? |
| Abuse impact | Lạm dụng có thể gây hậu quả gì? |
| User expectation | Client hợp lệ cần burst bao nhiêu? |
| Recovery | Có thể giảm limit hoặc queue khi quá tải không? |

### 2.1. Cost-based limiting

Không phải request nào cũng có chi phí như nhau. Một API search đơn giản có thể rẻ, trong khi export report hoặc query phức tạp có thể tốn nhiều CPU, memory và storage.

Có thể dùng cost unit thay cho request count:

- Read đơn giản: 1 unit.
- Search nhiều điều kiện: 5 units.
- Report generation: 20 units.
- Bulk export: 50 units.
- File conversion: theo kích thước hoặc thời gian xử lý.

Cost phải được ước lượng bảo thủ và không cho client tự khai báo cost. Server xác định weight dựa trên operation, resource size, query complexity và policy.

### 2.2. Capacity và safety margin

Giới hạn cần thấp hơn hoặc bằng capacity an toàn của dependency. Để lại margin cho traffic nền, retry, background job và burst hợp lệ. Không lấy throughput tối đa trong load test làm rate limit production nếu chưa tính variance, autoscaling delay và failure mode.

## 3. Chọn dimension để áp dụng giới hạn

Dimension là khóa dùng để nhóm request và đếm usage. Chọn sai dimension có thể gây bypass hoặc ảnh hưởng nhầm người dùng.

Các dimension thường dùng:

- Source IP hoặc subnet.
- Authenticated user/principal.
- API key hoặc client application.
- Access token subject và audience.
- Tenant/account/project.
- Resource ID hoặc owner.
- Route, HTTP method hoặc operation type.
- Region, environment hoặc service.
- Device/session hoặc credential identifier.
- Cost center hoặc billing plan.

### 3.1. IP-based limit

IP limit hữu ích ở edge khi request chưa xác thực. Tuy nhiên, IP có thể thay đổi, bị chia sẻ qua NAT, proxy hoặc mobile carrier. IPv6 privacy address có thể làm một user xuất hiện dưới nhiều địa chỉ.

Kiểm soát:

- Chỉ tin forwarded IP header từ proxy được quản lý.
- Không cho client tự gửi X-Forwarded-For quyết định identity.
- Xác định cách normalize IPv4/IPv6 và subnet.
- Tránh limit quá thấp cho shared NAT.
- Kết hợp IP với identity hoặc route risk.
- Giám sát phân phối traffic theo IP/subnet.

### 3.2. User và principal-based limit

Sau authentication, giới hạn theo stable subject ID hoặc account ID. Không dùng username/email raw làm key nếu có thể thay đổi hoặc chứa dữ liệu cá nhân.

Khi account chưa xác thực, có thể kết hợp IP, device signal, normalized account identifier và challenge policy. Không để attacker đổi header hoặc query parameter để tạo key mới.

### 3.3. API key và client application

API key có thể đại diện một ứng dụng hoặc integration. Giới hạn theo key giúp kiểm soát partner và automation. Cần xử lý key rotation, multiple keys cho cùng customer, key revocation và key sharing.

Không coi API key là identity cá nhân nếu nhiều người dùng chung key. Cần thêm tenant/client dimension hoặc principal xác thực riêng.

### 3.4. Tenant-based limit

Tenant limit bảo vệ fairness và chi phí trong hệ thống multi-tenant. Một tenant không nên chiếm toàn bộ capacity dùng chung.

Có thể kết hợp:

- Per-user limit.
- Per-tenant aggregate limit.
- Per-route cost budget.
- Per-tenant concurrency limit.
- Global service limit.

Không chỉ giới hạn từng user vì tenant có thể tạo nhiều user hoặc credential để chia nhỏ usage.

### 3.5. Resource-based limit

Một resource nhạy cảm có thể cần limit riêng: gửi OTP cho một phone number, reset password cho một account, tạo webhook cho một destination hoặc export một dataset. Dùng stable resource reference và bảo vệ privacy của key.

## 4. Thuật toán rate limiting

Không có thuật toán tốt nhất cho mọi workload. Lựa chọn phụ thuộc burst, fairness, phân tán và yêu cầu chính xác.

### 4.1. Fixed window counter

Fixed window chia thời gian thành các bucket cố định, ví dụ mỗi phút. Counter tăng khi request đến và reset khi sang window mới.

Ưu điểm:

- Đơn giản, ít bộ nhớ.
- Dễ triển khai bằng atomic counter và TTL.
- Phù hợp quota thô và traffic ổn định.

Nhược điểm:

- Boundary burst: client có thể gửi gần hết quota ở cuối window và lại gửi quota mới ngay đầu window tiếp theo.
- Không phản ánh đều tốc độ trong một window.
- Clock skew hoặc key expiry sai có thể ảnh hưởng kết quả.

Ví dụ: 100 request/phút có thể cho phép gần 200 request trong vài giây quanh ranh giới hai window.

### 4.2. Sliding window log

Lưu timestamp từng request trong khoảng thời gian gần nhất. Trước khi cho phép, loại timestamp đã hết hạn và đếm số request còn lại.

Ưu điểm:

- Chính xác theo rolling window.
- Tránh boundary burst của fixed window.

Nhược điểm:

- Tốn bộ nhớ theo số request.
- Nhiều thao tác đọc/xóa/ghi.
- Có thể đắt khi throughput cao.

Phù hợp endpoint nhạy cảm có volume vừa phải như password reset hoặc operation có cost cao.

### 4.3. Sliding window counter

Kết hợp counter của window hiện tại và window trước, có trọng số theo phần thời gian đã trôi qua. Giảm memory so với timestamp log và mượt hơn fixed window.

Kết quả là ước lượng; cần xác định độ chính xác phù hợp với risk. Có thể dùng cho API throughput thông thường.

### 4.4. Token bucket

Bucket chứa token. Request tiêu thụ token theo cost; token được bổ sung đều theo thời gian đến một capacity tối đa. Capacity cho phép burst ngắn hạn, refill rate kiểm soát tốc độ dài hạn.

Ưu điểm:

- Hỗ trợ burst có giới hạn.
- Dễ kết hợp request cost.
- Phù hợp API và traffic không đều.

Nhược điểm:

- Cần atomic update để tránh vượt quota đồng thời.
- Distributed state cần đồng bộ.
- Clock và refill calculation phải ổn định.

### 4.5. Leaky bucket

Request được đưa vào hàng đợi hoặc được xử lý theo tốc độ cố định. Burst được làm phẳng, giúp bảo vệ downstream.

Ưu điểm:

- Throughput ổn định.
- Giảm burst đến database hoặc external service.

Nhược điểm:

- Tăng latency và queueing.
- Cần giới hạn queue và xử lý overflow.
- Không phù hợp mọi interactive API.

### 4.6. Concurrency limit

Giới hạn số operation đang chạy cùng lúc. Đây là cơ chế quan trọng với request dài hoặc cost cao.

Ví dụ:

- Tối đa 10 report generation đồng thời cho mỗi tenant.
- Tối đa 50 file conversion trên một worker pool.
- Tối đa 20 database export toàn hệ thống.

Concurrency limit nên có timeout, cancellation và lease expiry để tránh slot bị giữ mãi khi worker chết.

## 5. Chọn thuật toán theo use case

| Use case | Cơ chế phù hợp | Lưu ý |
|---|---|---|
| Login/password reset | Sliding window hoặc token bucket nhỏ | Kết hợp account, IP và risk signal |
| Public API | Token bucket/sliding counter | Per-key và global limit |
| Expensive report/export | Cost-based token bucket + concurrency | Queue và job status |
| External API call | Leaky bucket/queue + quota | Tôn trọng vendor quota |
| Tenant fairness | Per-tenant token bucket + global cap | Aggregate usage |
| Bulk operation | Concurrency + cost budget | Payload và result size limit |
| Message consumer | Queue bound + consumer concurrency | Backpressure và DLQ |
| DDoS edge | Upstream protection + coarse IP/subnet | Không thay thế network defense |

Có thể kết hợp nhiều thuật toán ở các lớp khác nhau. Ví dụ, gateway dùng coarse IP limit; application dùng per-user/tenant token bucket; worker dùng concurrency limit; outbound client dùng vendor quota.

## 6. Thiết kế key và counter an toàn

Rate-limit key quyết định request nào chia sẻ cùng budget. Key phải ổn định, khó giả mạo và có scope rõ.

Một key có thể gồm:

~~~text
service | environment | route_class | tenant_id | principal_id
~~~

Không đưa raw token hoặc secret vào key. Dùng stable identifier đã xác minh hoặc keyed hash khi cần giảm lộ dữ liệu. Tránh key từ header tùy ý, query parameter hoặc client-supplied tenant ID chưa được authorization.

### 6.1. Key cardinality

Attacker có thể tạo vô hạn key bằng cách thay user-agent, header, query hoặc fake client ID. Điều này làm counter store tăng memory và storage.

Kiểm soát:

- Chỉ dùng dimension đã xác minh.
- Giới hạn số key mới mỗi source/tenant.
- TTL cho counter.
- Giới hạn key length và format.
- Không tạo bucket riêng cho mỗi arbitrary request value.
- Theo dõi cardinality và counter-store memory.

### 6.2. Atomicity

Nhiều request đồng thời có thể đọc cùng counter rồi cùng được chấp nhận, vượt limit. Dùng atomic increment/compare-and-set, transaction hoặc script server-side phù hợp datastore. Kiểm thử concurrency và race condition.

### 6.3. TTL và cleanup

Counter cần TTL đúng với window và retry behavior. TTL quá ngắn có thể reset sớm; TTL quá dài làm rác key tích tụ. Với token bucket, lưu state đủ để tính refill và cleanup bucket không hoạt động.

## 7. Distributed rate limiting

Trong hệ thống nhiều instance/region, mỗi node có counter local có thể khiến tổng limit vượt nhiều lần.

Ví dụ, 10 instance mỗi instance cho phép 100 request/phút có thể cho tổng 1.000 request/phút nếu không chia sẻ state.

Các mô hình:

- Shared central counter store.
- Distributed cache có atomic operation.
- Consistent hashing để route key về một shard.
- Local token bucket được cấp quota từ global allocator.
- Hierarchical limit: global, region, tenant, user.
- Approximate limit cho traffic lớn khi chấp nhận sai số.

### 7.1. Centralized counter

Ưu điểm là policy và counter nhất quán. Nhược điểm là latency, network dependency và central store có thể thành bottleneck hoặc single point of failure.

Bảo vệ counter service bằng authentication, network isolation, capacity planning, replication và monitoring riêng.

### 7.2. Local quota allocation

Global controller cấp một phần token cho từng instance. Node có thể enforce local mà không gọi central store cho mỗi request. Cần xử lý quota chưa dùng, node restart, scale-out và quota revocation.

### 7.3. Multi-region

Clock skew, replication delay và network partition có thể làm quota không chính xác. Chọn consistency theo risk: login abuse có thể cần giới hạn chặt; public read API có thể chấp nhận approximate budget. Ghi rõ sai số và hành vi khi region mất kết nối.

## 8. Enforcement nhiều lớp

Rate limiting nên được áp dụng tại nơi có context phù hợp:

- CDN/WAF/edge: chặn flood và coarse IP abuse.
- API gateway: route, client ID, API key và token scope.
- Application: user, tenant, resource và business operation.
- Worker/queue: concurrency, job cost và backlog.
- Outbound client: vendor quota và retry budget.
- Database: connection/query limit và resource governor.
- Identity service: login, MFA, reset và token issuance.

Gateway không thể thay application authorization. Backend cần bảo vệ nếu có direct route, internal caller hoặc queue path bỏ qua gateway.

### 8.1. Trusted proxy chain

Nếu dùng forwarded IP, xác định chính xác proxy được tin cậy. Chỉ đọc header do trusted proxy ghi đè; xóa header do client gửi. Nếu không, attacker có thể đổi IP key và bypass limit.

### 8.2. Internal traffic

Internal service cũng có thể bị lỗi hoặc compromise. Đặt rate limit hoặc quota cho service-to-service call theo workload identity, tenant và operation cost. Không miễn trừ mọi internal request.

### 8.3. Global safety limit

Ngoài per-user/tenant limit, cần global cap bảo vệ capacity của toàn service. Khi traffic vượt capacity, admission control có thể reject hoặc queue request theo priority.

## 9. Authentication abuse và enumeration

Authentication endpoint cần limit riêng vì một request có thể gây lookup, hash password, gửi SMS/email hoặc kích hoạt recovery flow.

Kiểm soát cho login:

- Per-account và per-IP/subnet budget.
- Progressive delay hoặc challenge theo risk.
- Không khóa account vĩnh viễn chỉ vì attacker gửi nhiều request.
- Thông báo lỗi không tiết lộ account tồn tại.
- Giới hạn password reset và MFA challenge.
- Theo dõi credential stuffing pattern.
- Bảo vệ token issuance và refresh endpoint.
- Audit reset factor và recovery action.

### 9.1. Tránh account lockout denial of service

Nếu limit hoặc lockout chỉ theo username, attacker có thể khóa tài khoản của nạn nhân bằng cách gửi nhiều lần. Kết hợp account, source risk, device và progressive challenge; cung cấp recovery an toàn.

### 9.2. OTP và SMS abuse

Giới hạn theo account, destination phone/email, IP, device và global provider quota. Thêm cooldown và xác minh mục đích. Không để mỗi lần retry tạo một SMS mới vô hạn.

### 9.3. Enumeration

Giữ response và timing đủ đồng nhất để tránh tiết lộ account, tenant hoặc resource tồn tại. Rate limit có thể giảm enumeration nhưng không thay thế response design và authorization.

## 10. API abuse, scraping và bulk operation

API có thể bị lạm dụng để scrape dữ liệu, enumerate identifier, gửi bulk mutation hoặc gọi query tốn kém.

Kiểm soát:

- Per-principal và per-tenant limit.
- Cost-based limit theo query complexity.
- Pagination và maximum page size.
- Bulk operation size limit.
- Export quota và concurrency cap.
- Search depth/filter allowlist.
- Cache và deduplication cho request lặp.
- Rate limit theo resource nhạy cảm.
- Audit bulk action và export.

Không dựa trên User-Agent hoặc client-side delay để kiểm soát abuse. Những giá trị này dễ giả mạo.

### 10.1. GraphQL và query complexity

Một request GraphQL có thể chứa nhiều resolver hoặc nested query. Giới hạn depth, complexity, alias count, batch size và execution time. Có thể tính cost theo field/resolver và từ chối query vượt budget.

### 10.2. Bulk API

Bulk endpoint cần limit theo số record, tổng byte, cost và concurrency. Xử lý bất đồng bộ qua queue nếu phù hợp; kiểm soát job creation và status polling để không chuyển abuse từ API sang worker.

## 11. Fairness và multi-tenant isolation

Rate limiting cần cân bằng giữa bảo vệ hệ thống và trải nghiệm người dùng. Một tenant không nên chiếm capacity của tenant khác; một shared NAT không nên làm hàng trăm user bị block.

Mô hình hierarchical:

1. Global service budget.
2. Region/cluster budget.
3. Tenant quota.
4. User/client budget.
5. Resource/operation budget.

Có thể phân bổ baseline và burst capacity theo plan hoặc service tier. Không để một tenant mua quota vượt capacity tổng hoặc ảnh hưởng security-critical operation.

### 11.1. Weighted fairness

Request có cost khác nhau. Dùng weighted token cost hoặc fair queueing để phân bổ capacity. Tác vụ nặng không nên chiếm toàn bộ worker pool và làm request nhỏ bị starvation.

### 11.2. Priority class

Có thể phân loại critical, interactive, background và best-effort. Dành capacity cho authentication, health/recovery hoặc security event khi phù hợp. Tuy nhiên, không để attacker giả mạo priority header; priority phải do server xác định.

## 12. Response khi vượt limit

HTTP API thường trả status 429 Too Many Requests khi client vượt rate limit. Có thể kèm:

- Retry-After.
- RateLimit-Limit.
- RateLimit-Remaining.
- RateLimit-Reset.
- Error code ổn định và hướng dẫn retry.

Không tiết lộ internal threshold hoặc anti-abuse signal chi tiết nếu điều đó giúp attacker điều chỉnh hành vi.

### 12.1. Retry-After

Client nên tôn trọng Retry-After và dùng exponential backoff với jitter. Không retry ngay liên tục vì sẽ làm tình trạng quá tải nặng hơn.

### 12.2. Retry budget

Giới hạn số lần retry và tổng thời gian retry. Retry storm có thể nhân request nhiều lần giữa các service. Dùng idempotency key cho operation có side effect và không retry non-idempotent action tùy tiện.

### 12.3. Error response

Response cần đủ rõ cho client hợp lệ nhưng không tiết lộ account enumeration, quota của người khác hoặc internal implementation. Với authentication abuse, cân nhắc generic response.

## 13. Queue, backpressure và overload handling

Rate limiting ở request edge có thể chưa đủ nếu request được đưa vào queue hoặc background worker. Queue cũng cần giới hạn.

Kiểm soát:

- Max queue depth và max message size.
- Per-tenant enqueue budget.
- Consumer concurrency và processing rate.
- Backpressure đến producer.
- Retry limit và dead-letter queue.
- Message expiry và deduplication.
- Priority và fairness.
- Alert backlog age và processing lag.
- Circuit breaker cho dependency chậm.

Không chỉ giới hạn tốc độ enqueue nếu worker không thể xử lý kịp. Khi queue đầy, xác định rõ reject, shed load, persist hoặc defer behavior.

### 13.1. Backpressure

Backpressure báo cho upstream giảm tốc độ khi downstream gần quá tải. Dùng bounded queue và phản hồi có kiểm soát. Tránh buffer vô hạn vì có thể làm cạn memory hoặc disk.

### 13.2. Load shedding

Khi hệ thống gần quá tải, loại bỏ request ít ưu tiên hoặc cost cao trước khi toàn bộ service mất khả năng phục vụ. Quy tắc cần dựa trên server-side classification, không tin client tự khai báo.

## 14. Retry, circuit breaker và dependency protection

Rate limit có thể gây retry; dependency lỗi có thể khiến client và service retry đồng thời. Điều này tạo retry amplification.

Kiểm soát:

- Exponential backoff và jitter.
- Retry budget theo request chain.
- Idempotency và deduplication.
- Circuit breaker theo dependency.
- Timeout và concurrency limit.
- Per-destination quota cho external API.
- Không retry lỗi permanent như authorization denied.
- Không retry vô hạn khi nhận 429 hoặc 503.
- Ghi retry count và reason.

Circuit breaker và rate limiting khác nhau: rate limit bảo vệ budget; circuit breaker ngừng gọi dependency khi health xấu. Dùng cả hai khi cần.

## 15. Bypass và lỗi thiết kế thường gặp

Các cách bypass thường gặp:

- Thay IP bằng proxy, IPv6 hoặc botnet.
- Giả mạo forwarded header.
- Tạo nhiều API key/user/tenant.
- Đổi case, encoding, route alias hoặc HTTP method.
- Gọi backend trực tiếp bỏ qua gateway.
- Dùng nhiều region/instance có counter local.
- Thay arbitrary header/query làm phát sinh key mới.
- Chuyển operation sang queue hoặc alternate endpoint.
- Dùng credential khác cho cùng account/resource.
- Tận dụng retry hoặc race condition.

Biện pháp:

- Dùng authenticated principal và canonical resource key.
- Enforce ở nhiều lớp.
- Dùng shared/distributed budget cho limit toàn cục.
- Giới hạn key cardinality.
- Normalize route và identity.
- Bảo vệ direct backend exposure.
- Kiểm thử concurrency và failover.
- Correlate activity giữa các identity liên quan.
- Giữ global safety cap.

### 15.1. Fail-open và fail-closed

Nếu counter store lỗi, hệ thống phải có policy rõ:

- **Fail-open:** cho request đi qua để duy trì availability; phù hợp một số low-risk read operation nhưng có thể mở đường abuse.
- **Fail-closed:** từ chối hoặc defer request; phù hợp high-risk operation nhưng có thể ảnh hưởng availability.
- **Degraded mode:** dùng local conservative limit hoặc queue tạm.

Chọn theo operation, risk và business criticality. Không áp một behavior chung cho toàn bộ API.

### 15.2. Counter store compromise

Rate-limit store là security-relevant dependency. Bảo vệ network, identity, ACL, data integrity, key cardinality và administrative access. Nếu attacker sửa counter hoặc policy, họ có thể bypass limit hoặc block người dùng hợp lệ.

## 16. Adaptive và risk-based rate limiting

Adaptive limit thay đổi theo tín hiệu risk, capacity hoặc hành vi. Có thể dùng:

- Login failure ratio.
- New device/IP/ASN signal.
- Request velocity và burst pattern.
- Account age và session assurance.
- Tenant history và baseline.
- Endpoint cost và current load.
- Bot/automation score.
- Abuse report hoặc fraud signal.

Adaptive policy cần minh bạch nội bộ, có fallback khi risk engine lỗi và tránh false positive quá mức. Không để client tự gửi risk score. Mọi thay đổi threshold cần versioning và audit.

### 16.1. Progressive friction

Có thể tăng dần friction: delay, CAPTCHA/challenge, MFA step-up hoặc manual review. Chọn challenge theo risk và business impact. Challenge không thay thế hard limit cho resource exhaustion.

### 16.2. Dynamic capacity

Autoscaling không đồng nghĩa có thể bỏ rate limit. Scaling có giới hạn và có thể tăng chi phí. Dùng capacity-aware admission control, global budget và cost ceiling.

## 17. Observability và alert

Metrics nên bao gồm:

- Request allowed/rejected theo route và reason.
- Usage theo principal, tenant, client và source.
- Remaining budget và reset time.
- Burst size và token refill.
- Concurrency, queue depth và backlog age.
- 429/503 rate và Retry-After behavior.
- Counter store latency/error.
- Key cardinality và memory usage.
- Dependency quota/cost.
- False positive và support ticket.
- Fail-open/fail-closed event.
- Policy/config change.

Log nên ghi identity reference, route, cost, decision, policy version và correlation ID. Tránh ghi token, password hoặc raw personal identifier vào counter key/log.

### 17.1. Alert

Alert khi:

- 429 tăng đột biến.
- Một tenant hoặc principal tiêu thụ phần lớn capacity.
- Login/reset/OTP vượt baseline.
- Counter store chậm hoặc lỗi.
- Global budget gần cạn.
- Queue backlog tăng liên tục.
- Rate-limit policy bị sửa hoặc disable.
- Một route bị gọi qua direct backend path.
- Chi phí external API tăng bất thường.

### 17.2. Dashboard và review

Dashboard cần phân biệt abuse, traffic campaign, client bug và policy quá chặt. Review false positive và false negative định kỳ; điều chỉnh limit theo dữ liệu production và business event.

## 18. Quản lý policy và thay đổi

Mỗi policy cần:

- Owner và purpose.
- Scope (route, principal, tenant, resource).
- Algorithm và parameter.
- Effective time và expiry.
- Default/fallback behavior.
- Exception và approval.
- Test evidence.
- Monitoring và alert.
- Version và rollback.

Tách quyền author, approve và publish cho policy ảnh hưởng nhiều tenant hoặc authentication. Không để application code tự tăng limit hoặc tắt policy trong runtime mà không audit.

## 19. Kiểm thử rate limiting có phạm vi

Kiểm thử cần xác định route, identity, tenant, environment, threshold, algorithm, expected response và hành vi khi dependency lỗi.

Các bước:

1. Xác minh rate-limit key dùng identity đã xác thực.
2. Kiểm tra threshold và window cho từng route/action.
3. Thử burst hợp lệ và burst vượt limit.
4. Kiểm tra fixed-window boundary hoặc token refill.
5. Thử request đồng thời để phát hiện race condition.
6. Xác minh shared budget giữa nhiều instance.
7. Kiểm tra per-user, per-tenant và global limit.
8. Thử forwarded header giả mạo và direct backend path trong scope.
9. Kiểm tra key cardinality khi thay header/query.
10. Xác minh 429 và Retry-After.
11. Kiểm tra retry budget và idempotency.
12. Mô phỏng counter store timeout/partition.
13. Kiểm tra queue bound và backpressure.
14. Xác minh authentication endpoint không gây account lockout DoS.
15. Kiểm tra fairness giữa tenant và shared NAT.
16. Theo dõi metrics, alert và audit policy change.

Dùng test identity, synthetic traffic và staging. Không tạo flood production hoặc làm ảnh hưởng user ngoài change window được duyệt.

### 19.1. Load và soak test

Load test xác định capacity ở mức tải tăng dần; soak test tìm memory leak, counter accumulation và drift theo thời gian. Test cả traffic bình thường, burst, retry, dependency slowdown và autoscaling event.

### 19.2. Negative test

Chứng minh request vượt budget bị từ chối; một tenant không thể thay key để có quota mới; client không thể giả forwarded IP; direct backend không bỏ qua enforcement; và counter store failure tuân theo fallback policy.

## 20. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động |
|---|---|---|
| Login endpoint | Không limit theo account/source | Credential stuffing hoặc brute force |
| OTP send | Chỉ limit theo IP | SMS/email abuse và chi phí |
| API key bị lộ | Không per-key quota | Scraping hoặc bulk data extraction |
| Shared tenant service | Chỉ per-user limit | Tạo nhiều user để chiếm capacity |
| Gateway bypass | Backend không enforce | Bỏ qua rate limit edge |
| Forwarded IP spoof | Tin header từ client | Thay IP key để bypass |
| Distributed deployment | Counter local mỗi node | Tổng throughput vượt global budget |
| Expensive report API | Chỉ request count chung | Resource exhaustion bằng operation nặng |
| Queue producer | Không enqueue limit | Queue growth và worker starvation |
| Retry storm | Không retry budget | Khuếch đại traffic và dependency outage |
| Counter key injection | Arbitrary key dimension | Memory/cardinality exhaustion |
| Fail-open policy | Counter store lỗi | Abuse không bị giới hạn |

## 21. Ưu tiên remediation

| Phát hiện | Tác động tiềm tàng | Hướng xử lý |
|---|---|---|
| Login/reset không có limit | Credential attack | Per-account/IP risk limit và progressive challenge |
| Chỉ limit theo IP | NAT false positive hoặc proxy bypass | Kết hợp principal, tenant và source |
| Không có global cap | Service-wide exhaustion | Global budget và admission control |
| Expensive operation cùng limit read API | Resource abuse | Cost-based policy và concurrency |
| Counter không atomic | Vượt limit khi concurrent | Atomic update và race test |
| Counter local trên nhiều node | Limit tổng không chính xác | Shared/distributed budget |
| Retry không giới hạn | Retry amplification | Retry budget, backoff và idempotency |
| Queue không bounded | Memory/disk exhaustion | Backpressure và queue cap |
| Fail-open mặc định | Bypass khi store lỗi | Risk-based degraded/fail-closed policy |
| Key từ header không tin cậy | Bypass/cardinality attack | Authenticated stable key và normalization |

Ưu tiên theo business impact, resource cost, exposure, identity assurance và khả năng bypass. Authentication, OTP, export, expensive query và external API cần policy riêng.

## 22. Ví dụ rate-limit policy

Ví dụ YAML dưới đây mô tả policy minh họa cho API đa tenant.

~~~yaml
rate_limit_policy:
  service: customer-api
  owner_team: platform-security
  version: 4

  global:
    algorithm: token_bucket
    refill_per_second: 500
    burst_capacity: 1000
    action_on_exhaustion: reject

  dimensions:
    - authenticated_principal
    - tenant_id
    - route_class

  routes:
    - name: read-profile
      method: GET
      cost: 1
      per_user_per_minute: 120
      per_tenant_per_minute: 3000

    - name: password-reset
      method: POST
      cost: 5
      per_account_per_hour: 3
      per_source_per_minute: 20
      challenge_after_threshold: true

    - name: report-export
      method: POST
      cost: 25
      per_tenant_per_hour: 10
      concurrency_per_tenant: 2
      queue_limit: 50

  distributed:
    shared_counter: required
    atomic_update: required
    counter_ttl: policy-defined

  response:
    status_code: 429
    retry_after: required

  failure:
    counter_store_unavailable: degraded
    high_risk_action: fail_closed
    low_risk_read: conservative_local_limit

  audit:
    record_policy_version: true
    record_limit_decision: true
    raw_token_logging: prohibited
~~~

Policy khai báo không tự chứng minh enforcement. Cần xác minh gateway, application, counter store, worker và backend đều áp dụng đúng scope.

## 23. Ví dụ response khi vượt limit

Ví dụ response HTTP:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 30

{
  "error": "rate_limit_exceeded",
  "message": "Request limit reached. Retry later."
}
~~~

Các header và schema cụ thể cần thống nhất với API contract. Không trả chi tiết nội bộ về counter key hoặc threshold của principal khác.

## 24. Vòng đời quản lý rate limit

1. **Inventory:** xác định route, action, resource và dependency.
2. **Classify:** đánh giá cost, abuse case và business criticality.
3. **Design:** chọn dimension, algorithm, window và burst.
4. **Implement:** enforce ở edge/application/worker phù hợp.
5. **Test:** kiểm tra concurrency, distributed state và failure mode.
6. **Deploy:** rollout theo stage và theo dõi false positive.
7. **Monitor:** đo usage, reject, cost, queue và counter health.
8. **Tune:** điều chỉnh theo workload và abuse signal.
9. **Review:** rà soát policy, exception và owner định kỳ.
10. **Retire:** xóa policy cũ và counter không còn dùng.

## 25. Checklist Rate limiting

- [ ] Đã xác định resource và dependency cần bảo vệ.
- [ ] Đã phân biệt rate limit, quota, concurrency, payload và timeout.
- [ ] Dimension dùng identity/tenant đã xác minh.
- [ ] Không tin forwarded header hoặc arbitrary client key.
- [ ] Có per-user, per-tenant và global limit phù hợp.
- [ ] Operation cost khác nhau được tính theo weight.
- [ ] Thuật toán phù hợp burst và workload.
- [ ] Counter update atomic và TTL đúng.
- [ ] Distributed deployment có shared hoặc allocated budget.
- [ ] Có key cardinality và memory protection.
- [ ] Authentication/reset/OTP có policy riêng.
- [ ] Bulk/export/search có cost và concurrency limit.
- [ ] Queue có bound, backpressure và retry limit.
- [ ] 429 và Retry-After được định nghĩa.
- [ ] Client retry có backoff, jitter và budget.
- [ ] Fail-open/fail-closed được chọn theo risk.
- [ ] Backend không thể bị bypass qua direct route.
- [ ] Policy change có owner, approval, version và audit.
- [ ] Metrics/alert theo dõi reject, cost, abuse và counter health.
- [ ] Có load, soak, concurrency và negative test.
- [ ] Có runbook khi counter store hoặc dependency lỗi.
- [ ] Có review false positive và fairness định kỳ.

## Kết luận

Rate limiting bảo vệ dịch vụ bằng cách giới hạn tốc độ, chi phí hoặc concurrency của request và operation. Thiết kế hiệu quả cần xác định tài nguyên, identity và tenant đáng tin cậy; chọn thuật toán phù hợp; kết hợp per-user, per-tenant và global budget; triển khai enforcement ở edge, application, worker và dependency; xử lý distributed state, retry và failure mode; đồng thời giám sát fairness và abuse signal. Một limit chỉ dựa trên IP hoặc chỉ đặt ở gateway có thể bị bypass hoặc ảnh hưởng nhầm người dùng. Khi policy có owner, scope, evidence và được kiểm thử cả trường hợp bình thường lẫn lỗi, rate limiting giúp duy trì availability, kiểm soát chi phí và giảm nguy cơ lạm dụng API.

