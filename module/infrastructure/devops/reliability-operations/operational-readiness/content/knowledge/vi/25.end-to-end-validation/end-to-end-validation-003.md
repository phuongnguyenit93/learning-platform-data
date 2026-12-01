# Kết hợp kiểm thử chức năng với hiệu năng, bảo mật và khả năng phục hồi

Một luồng nghiệp vụ có thể chạy đúng trong môi trường test nhưng vẫn thất bại khi chịu tải production, khi dependency chậm, khi dữ liệu đầu vào không đáng tin cậy hoặc khi một thành phần bị mất kết nối. Kiểm thử chức năng xác nhận hệ thống tạo ra kết quả đúng; kiểm thử hiệu năng đánh giá hệ thống xử lý tải trong giới hạn chấp nhận; kiểm thử bảo mật kiểm tra khả năng chống truy cập và hành vi trái phép; kiểm thử khả năng phục hồi xác nhận dịch vụ tiếp tục hoặc khôi phục hoạt động khi lỗi xảy ra. Nếu các nhóm chỉ kiểm tra từng chiều riêng lẻ, rủi ro tương tác giữa chúng có thể bị bỏ sót.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kiểm chứng end-to-end (E2E) cần chứng minh một hành trình nghiệp vụ hoàn chỉnh hoạt động đúng trong các điều kiện vận hành quan trọng. Nhóm phải kết hợp assertion chức năng với đo lường latency/throughput, kiểm tra quyền và dữ liệu, cùng các tình huống lỗi có kiểm soát. Kết quả phải giúp người ra quyết định biết dịch vụ có đáp ứng yêu cầu vận hành trước production hay còn rủi ro nào cần xử lý.

Một bài E2E đa chiều không có nghĩa mọi test phải chạy cùng lúc hoặc mọi fault injection phải thực hiện trên production. Nó có nghĩa cùng một hành trình nghiệp vụ được kiểm chứng theo các thuộc tính cần thiết, với môi trường, dữ liệu, mức tải và giới hạn an toàn được xác định. ORR cần xem bằng chứng cho thấy các kiểm tra đó bao phủ luồng quan trọng, có tiêu chí pass/fail, có owner và có thể tái lập.

## 1. Mục tiêu và phạm vi kiểm chứng

Mục tiêu của E2E validation là kiểm tra hệ thống như người dùng và các hệ thống tích hợp thực sự sử dụng nó, qua các ranh giới service, data store, message broker, identity provider và vendor.

Một chiến lược E2E cần trả lời:

- Hành trình nghiệp vụ nào phải hoạt động trước khi phát hành?
- Kết quả chức năng nào được xem là đúng?
- Dữ liệu được tạo, cập nhật và truyền qua các hệ thống ra sao?
- Tải dự kiến và tải đỉnh là bao nhiêu?
- Mức latency, throughput và error rate nào được chấp nhận?
- Người dùng và service identity có đúng quyền không?
- Dữ liệu nhạy cảm được bảo vệ trong request, response, log và storage thế nào?
- Khi dependency timeout, node lỗi hoặc region mất kết nối, hành trình phản ứng ra sao?
- Khi hệ thống phục hồi, dữ liệu và side effect có còn đúng không?
- Bằng chứng nào đủ để chấp nhận rủi ro hoặc quyết định go/no-go?

### Phạm vi E2E

E2E có thể bao gồm:

- Client hoặc API gateway đến service đầu tiên.
- Authentication, authorization và policy enforcement.
- Service-to-service call và dependency ngoài.
- Database, cache, object storage và search index.
- Queue, event stream, scheduler và background worker.
- Webhook, callback và vendor integration.
- Logging, metrics, tracing, alerting và audit.
- Backup, recovery, failover và degraded mode.
- Support/on-call path cho các tình huống không tự phục hồi.

Không nhất thiết mọi thành phần phải được kiểm tra bằng một test duy nhất. Có thể chia thành các scenario nhỏ theo domain nhưng phải liên kết được với cùng hành trình nghiệp vụ và cùng tiêu chí readiness.

## 2. Kết hợp bốn chiều kiểm thử

| Chiều kiểm thử | Câu hỏi chính | Bằng chứng điển hình |
|---|---|---|
| Functional | Hệ thống có tạo đúng kết quả và trạng thái nghiệp vụ không? | Assertion, API response, database state, event và business report |
| Performance | Hệ thống có xử lý tải trong giới hạn latency/capacity không? | Throughput, p95/p99 latency, error rate, saturation và resource metrics |
| Security | Chỉ principal được phép mới thực hiện được hành động và dữ liệu được bảo vệ không? | Access control tests, negative tests, scan results, audit events và security findings |
| Resilience | Hệ thống có giới hạn tác động, phục hồi và giữ đúng dữ liệu khi lỗi không? | Fault scenario, failover evidence, recovery time, backlog drain và reconciliation |

Các chiều này tương tác với nhau:

- Retry có thể cải thiện resilience nhưng làm tăng tải và tạo duplicate nếu thiếu idempotency.
- Cache có thể cải thiện latency nhưng gây stale data hoặc bypass authorization nếu key không phân tách principal.
- Rate limiting bảo vệ capacity nhưng có thể từ chối nhầm traffic hợp lệ.
- Failover có thể duy trì availability nhưng tạo split-brain hoặc data loss nếu writer authority không rõ.
- Logging giúp điều tra nhưng có thể làm lộ token hoặc dữ liệu cá nhân.
- Encryption và kiểm tra policy có thể thêm latency; cần đo trong cấu hình production-like.

Vì vậy, không nên coi pass riêng từng bộ test là đủ. Cần có scenario kết hợp để phát hiện tác động chéo.

## 3. Xây dựng ma trận hành trình nghiệp vụ

Chọn các hành trình theo criticality, tần suất, giá trị nghiệp vụ, dữ liệu và dependency. Với mỗi hành trình, mô tả điểm bắt đầu, các bước, trạng thái mong đợi, side effect và điều kiện lỗi.

Ví dụ với hành trình tạo đơn:

1. Client gửi yêu cầu đã xác thực.
2. API kiểm tra quyền và dữ liệu đầu vào.
3. Order service tạo đơn và lưu trạng thái.
4. Payment adapter yêu cầu authorization từ provider.
5. Order service ghi nhận kết quả hoặc trạng thái pending.
6. Event được phát tới message broker.
7. Fulfillment worker nhận event và cập nhật quy trình.
8. Notification được gửi theo policy.
9. Người dùng truy vấn trạng thái đơn.
10. Audit và observability ghi lại các sự kiện cần thiết.

### Mẫu ma trận E2E

| Hành trình | Functional assertion | Performance assertion | Security assertion | Resilience assertion |
|---|---|---|---|---|
| Đăng nhập | Đúng identity và session state | Login latency trong mục tiêu | MFA, token scope, session policy | Identity provider timeout có xử lý phù hợp |
| Tạo đơn | Order state và payment state đúng | p95/p99 và throughput đạt | User không truy cập đơn người khác | Retry không tạo đơn/charge trùng |
| Upload tài liệu | File và metadata liên kết đúng | Upload/download theo giới hạn | Malware/type/size và access control | Storage tạm lỗi có retry hoặc trạng thái pending |
| Xử lý event | Consumer cập nhật đúng state | Lag và drain rate đạt | Principal và payload được xác thực | Redelivery/DLQ/replay không tạo side effect trùng |
| Báo cáo | Tổng số liệu đúng | Thời gian hoàn tất trong ngưỡng | Row-level access và masking | Job retry không nhân đôi kết quả |

### Ưu tiên theo rủi ro

Không cần áp dụng cùng mức kiểm thử cho mọi endpoint. Ưu tiên:

- Hành trình tạo doanh thu hoặc nghĩa vụ tài chính.
- Authentication, authorization và quản lý quyền.
- Ghi dữ liệu, xóa dữ liệu và chuyển trạng thái không thể đảo ngược.
- Tích hợp có rate limit hoặc availability thấp hơn service.
- Luồng có side effect ngoài hệ thống.
- Luồng có dữ liệu nhạy cảm hoặc yêu cầu tuân thủ.
- Recovery, failover và thao tác thủ công quan trọng.

## 4. Xác định oracle và tiêu chí chức năng

Test oracle là cách xác định kết quả đúng. Nếu không có oracle rõ ràng, test có thể pass dù dữ liệu hoặc side effect sai.

Mỗi scenario nên xác định:

- Input và principal.
- Precondition và trạng thái ban đầu.
- Hành động hoặc chuỗi request.
- Expected response/status.
- Expected state trong từng hệ thống có thẩm quyền.
- Event hoặc webhook phải phát sinh.
- Side effect được phép và không được phép.
- Timeout, retry và trạng thái pending.
- Audit record và trace cần có.
- Cleanup hoặc reset test data.

### Assertion nhiều lớp

Một assertion chỉ kiểm tra HTTP 200 là chưa đủ. Ví dụ tạo đơn có thể cần xác nhận:

- API trả order ID hợp lệ.
- Order state chuyển sang trạng thái được định nghĩa.
- Payment state khớp với kết quả provider.
- Chỉ một event có logical identity phù hợp được xử lý.
- Inventory reservation đúng.
- Notification không gửi trước khi trạng thái đủ điều kiện.
- Audit ghi đúng actor và action.
- Người dùng khác không đọc được đơn.

### Tránh phụ thuộc vào implementation detail

Kiểm tra contract và kết quả có ý nghĩa nghiệp vụ. Không nên buộc test E2E phụ thuộc vào tên bảng, thứ tự nội bộ hoặc chi tiết triển khai dễ thay đổi nếu chúng không phải hợp đồng cần bảo vệ.

## 5. Kiểm thử hiệu năng trên cùng hành trình

Performance test cần sử dụng workload đại diện cho cách người dùng và hệ thống tích hợp hoạt động. Chỉ benchmark một endpoint riêng lẻ có thể bỏ qua bottleneck ở database, broker, identity hoặc vendor.

### Các loại kiểm thử

| Loại | Mục tiêu | Câu hỏi |
|---|---|---|
| Baseline | Đo hành vi ở tải bình thường | Latency, throughput và resource usage cơ sở là gì? |
| Load | Kiểm tra tải dự kiến | SLO có đạt ở mức tải thường và peak không? |
| Stress | Tìm giới hạn và cách suy giảm | Khi quá tải, hệ thống từ chối có kiểm soát hay sụp dây chuyền? |
| Spike | Kiểm tra tải tăng đột ngột | Autoscaling, queue và rate limit phản ứng ra sao? |
| Soak | Kiểm tra trong thời gian dài | Có memory leak, connection leak, backlog hoặc degradation không? |
| Capacity | Xác định headroom | Có thể chịu tăng trưởng và failure của một phần capacity không? |

### Thiết kế workload

Workload nên mô tả:

- Số user/virtual user đồng thời.
- Arrival rate và request mix.
- Tỷ lệ đọc/ghi và loại thao tác.
- Payload size và phân bố dữ liệu.
- Tenant, region và user role.
- Think time hoặc nhịp gọi của client.
- Retry behavior và timeout.
- Batch/cron/background activity.
- Peak, burst và seasonal pattern.

Không tạo tải chỉ bằng một request lặp lại nếu production có nhiều loại thao tác và phân bố payload khác nhau.

### Metric cần theo dõi

- Throughput: request/transaction mỗi giây.
- Latency p50, p90, p95, p99 và maximum khi cần.
- Success/error rate theo endpoint và business outcome.
- Saturation: CPU, memory, disk, IOPS, network, thread, connection và queue.
- Dependency latency và error.
- Database query/lock/connection.
- Queue depth, oldest message age và consumer lag.
- Autoscaling delay và replica count.
- Cost hoặc resource per transaction nếu phù hợp.

### Đo end-to-end latency

Đo từ lúc client bắt đầu hành trình đến khi đạt trạng thái nghiệp vụ cần thiết. Với luồng bất đồng bộ, tách thời gian synchronous response và thời gian hoàn tất workflow. Một API trả 202 nhanh không chứng minh đơn hàng đã được xử lý đúng hạn.

### Đặt ngưỡng theo SLO

Ngưỡng test phải dựa trên SLI/SLO và workload được thống nhất. Ghi rõ:

- Test environment và cấu hình.
- Workload profile.
- Warm-up và measurement window.
- Số lần chạy và độ biến thiên.
- Ngưỡng latency/error/throughput.
- Headroom và capacity target.
- Các metric bị bỏ qua hoặc không thu thập được.

Không kết luận pass dựa trên một lần chạy thuận lợi nếu kết quả biến động đáng kể.

## 6. Kiểm thử bảo mật trong hành trình E2E

Security validation cần kiểm tra cả đường đi dữ liệu và ranh giới tin cậy giữa các thành phần. Test chức năng với tài khoản admin không chứng minh người dùng thông thường bị giới hạn đúng.

### Authentication và session

- User hợp lệ đăng nhập và nhận đúng identity.
- User không hợp lệ hoặc bị khóa bị từ chối.
- MFA/step-up authentication được yêu cầu khi policy quy định.
- Token có issuer, audience, expiry và scope phù hợp.
- Token hết hạn, bị revoke hoặc sai audience không được chấp nhận.
- Session logout/expiry có hiệu lực trên các thành phần liên quan.
- Service-to-service identity được xác thực riêng, không dùng user token tùy tiện.

### Authorization

- User chỉ đọc và thay đổi resource thuộc phạm vi được cấp.
- Tenant isolation được kiểm tra bằng dữ liệu của nhiều tenant.
- Role thấp không thực hiện được admin operation.
- Object ID không thể dùng để truy cập tài nguyên của người khác.
- API và background worker áp dụng policy nhất quán.
- Denied request không tạo side effect.

### Input, output và data handling

- Input validation xử lý dữ liệu sai định dạng, quá lớn hoặc ngoài miền.
- Output không để lộ field nhạy cảm ngoài quyền.
- File upload kiểm tra type, size, content và quyền truy cập.
- Log/trace không chứa password, token, private key hoặc PII không cần thiết.
- Dữ liệu được mã hóa theo yêu cầu khi truyền và lưu.
- Secret không nằm trong response, error message hoặc build artifact.
- Data retention và deletion được áp dụng đúng.

### API và dependency security

- Rate limit và abuse protection hoạt động.
- Webhook có xác minh nguồn, chữ ký hoặc cơ chế tương đương.
- Service identity chỉ có quyền cần thiết.
- Dependency credential có thể rotate/revoke.
- Outbound request không thể tùy ý truy cập endpoint không được phép.
- Security header, TLS và certificate validation đúng policy.
- Error path không tiết lộ stack trace hoặc cấu hình nội bộ.

### Security negative test

Một bộ test tốt cần có hành động bị từ chối:

- Không có token.
- Token sai, hết hạn hoặc bị revoke.
- Principal không có role cần thiết.
- Tenant/resource mismatch.
- Payload không hợp lệ hoặc vượt giới hạn.
- Signature webhook sai.
- Request lặp lại khi operation không được phép lặp.
- Truy cập endpoint quản trị từ principal thường.

Assert cả response lẫn trạng thái hệ thống sau request. Một request bị trả 403 nhưng vẫn tạo record hoặc enqueue event là lỗi bảo mật nghiêm trọng.

## 7. Kiểm thử khả năng phục hồi và hành vi khi lỗi

Resilience test kiểm tra cách hệ thống phản ứng khi một phần không hoạt động. Cần mô phỏng các failure mode phù hợp với kiến trúc và mức độ rủi ro.

### Failure mode thường gặp

- Dependency timeout, reset connection hoặc trả 5xx.
- Database unavailable, failover hoặc read-only.
- Message broker unavailable hoặc consumer bị dừng.
- DNS resolution hoặc network path lỗi.
- Identity provider chậm hoặc không cấp token.
- Storage quota hoặc disk đầy.
- Node/pod restart hoặc bị terminate.
- Region hoặc availability zone mất kết nối.
- Vendor rate limit hoặc quota exceeded.
- Certificate hết hạn hoặc secret bị revoke.
- Queue có poison message hoặc payload không tương thích.
- Observability/paging provider không khả dụng.

### Các thuộc tính cần kiểm tra

- Timeout có giới hạn thời gian chờ không?
- Retry có backoff, jitter và budget không?
- Circuit breaker có mở và phục hồi đúng không?
- Bulkhead có ngăn một dependency làm cạn tài nguyên toàn service không?
- Queue có giữ message bền vững không?
- DLQ và replay có owner và audit không?
- Failover có bảo đảm single-writer hoặc fencing không?
- Recovery có đối soát dữ liệu và side effect không?
- Người dùng nhận trạng thái rõ ràng khi workflow pending?
- Alert có phát hiện lỗi và route tới owner đúng không?

### Fault injection an toàn

Fault injection cần giới hạn phạm vi, có owner, thời gian, stop condition và khả năng dừng. Bắt đầu ở local/test/staging hoặc môi trường game day được phê duyệt. Không chèn lỗi vào production chỉ để chứng minh khả năng phục hồi nếu chưa có authorization, blast-radius control và incident coverage.

### Failure test không chỉ kiểm tra availability

Nếu dependency bị ngắt, API vẫn trả 200 nhờ cache nhưng dữ liệu stale hoặc side effect bị mất thì test không pass. Cần xác minh business state, data integrity, pending operation và khả năng reconcile sau phục hồi.

## 8. Scenario kết hợp nhiều chiều

Giá trị của E2E đa chiều nằm ở những tình huống một lỗi tạo ảnh hưởng chéo.

| Scenario | Functional | Performance | Security | Resilience |
|---|---|---|---|---|
| Database chậm | Giao dịch cuối cùng vẫn đúng | Latency và pool không vượt ngưỡng | Query không vượt quyền; log không lộ dữ liệu | Timeout/backpressure; không tạo write trùng |
| Payment provider timeout | Payment chuyển pending/unknown đúng | Retry không tạo tải quá mức | Token và webhook được xác minh | Circuit breaker, query status và reconciliation |
| Broker redelivery | Event cập nhật đúng trạng thái | Backlog drain trong giới hạn | Consumer identity đúng | Idempotency, DLQ và replay an toàn |
| Identity provider outage | Hành vi login được xác định | Không retry storm | Token/session không bị bypass | Degraded mode hoặc fallback theo policy |
| Region failover | Hành trình cốt lõi tiếp tục | Capacity region đích đủ | IAM/secret/certificate đúng | Fencing, replication và data reconciliation |
| Credential revoke | User/service bị ảnh hưởng đúng dự kiến | Authentication latency ổn định | Credential cũ bị từ chối | Rotation và consumer migration không gây outage |
| Upload storage lỗi | File không được báo thành công giả | Timeout và throughput được đo | File access không bị mở rộng | Retry/resume, checksum và cleanup |

### Kết hợp retry và idempotency

Một test chỉ kiểm tra retry thành công có thể bỏ qua duplicate. Hãy mô phỏng response bị mất sau khi provider đã thực hiện side effect; client retry cùng operation ID. Kết quả cần chứng minh hệ thống tra cứu hoặc deduplicate đúng, không tạo giao dịch thứ hai.

### Kết hợp authorization và cache

Một test chỉ kiểm tra user A đọc được dữ liệu của mình có thể bỏ qua cache key thiếu tenant/user context. Gọi cùng resource qua nhiều principal và xác minh cache không trả dữ liệu chéo.

### Kết hợp load và dependency failure

Khi dependency chậm, retry có thể khuếch đại tải. Chạy load có giới hạn cùng fault injection để kiểm tra backpressure, circuit breaker và khả năng phục hồi sau khi dependency trở lại.

## 9. Môi trường và dữ liệu kiểm thử

E2E chỉ đáng tin khi môi trường và dữ liệu đủ gần production ở những thuộc tính có ảnh hưởng đến kết quả.

### Môi trường

- Cùng loại runtime, topology và network policy.
- Cùng phiên bản database/broker hoặc compatibility được xác minh.
- Cấu hình TLS, IAM, secret và authorization tương đương.
- Capacity đủ để test workload mục tiêu hoặc được scale theo kế hoạch.
- Observability và alert pipeline hoạt động.
- Dependency sandbox hoặc provider test environment có semantics rõ.
- Có thể tạo fault có kiểm soát và reset môi trường.

Ghi lại mọi khác biệt giữa test và production. Nếu test dùng mock thay cho provider thật, nêu rõ phần nào chưa được xác minh với dependency thực.

### Test data

- Dùng synthetic hoặc masked data theo policy.
- Tạo dữ liệu đa tenant, role, size và trạng thái.
- Có case hợp lệ, biên, sai định dạng và dữ liệu nhạy cảm.
- Có record lớn, nhiều quan hệ và lịch sử.
- Có dữ liệu cho duplicate, out-of-order và retry.
- Có dataset đủ lớn để kiểm tra query/index/capacity.
- Có cơ chế reset và cleanup an toàn.

Không sao chép production PII hoặc credential vào test environment nếu không có cơ chế phê duyệt, masking và kiểm soát truy cập phù hợp.

### Tính cô lập

Test không được gửi email, SMS, payment thật hoặc webhook tới hệ thống khách hàng. Dùng sandbox, sink hoặc synthetic endpoint. Nếu một side effect thật là bắt buộc để xác minh, cần phê duyệt riêng và có giới hạn rõ.

## 10. Thiết kế test suite theo tầng

E2E có chi phí chạy và bảo trì cao hơn unit hoặc component test. Không nên dồn toàn bộ assertion vào một suite E2E lớn.

| Tầng | Mục tiêu | Tốc độ/phạm vi |
|---|---|---|
| Unit | Logic nhỏ và validation | Nhanh, cô lập |
| Component/contract | Hợp đồng service và dependency adapter | Nhanh-vừa, ranh giới rõ |
| Integration | Database, broker, identity, storage và provider sandbox | Vừa, kiểm tra tích hợp thực |
| E2E functional | Hành trình nghiệp vụ qua nhiều thành phần | Chậm hơn, số lượng có chọn lọc |
| E2E non-functional | Load, security scenario và resilience | Có kiểm soát, cần môi trường phù hợp |
| Operational/game day | Alert, on-call, failover, restore và handoff | Theo kế hoạch, có người điều phối |

### Chia suite theo mục đích

- Smoke: xác nhận service và hành trình tối thiểu hoạt động sau deploy.
- Critical journey: kiểm tra luồng nghiệp vụ quan trọng.
- Regression: bảo vệ behavior đã có.
- Performance: đo tải và headroom.
- Security: kiểm tra authentication, authorization, data protection và abuse control.
- Resilience: kiểm tra timeout, retry, failover và recovery.
- Operational: kiểm tra alert, runbook, escalation và evidence.

Các suite có thể dùng chung test fixture và correlation ID nhưng cần báo cáo kết quả theo chiều để xác định nguyên nhân fail.

## 11. Thứ tự thực thi và điều kiện vào test

Thứ tự hợp lý giúp phát hiện lỗi cơ bản sớm và tránh chạy test nặng trên build không ổn định.

1. Kiểm tra build, config, schema và deployment health.
2. Chạy smoke và contract tests.
3. Chạy functional integration và critical journey.
4. Chạy security negative tests trong môi trường được phép.
5. Chạy baseline/load/performance.
6. Chạy resilience/fault scenario sau khi baseline ổn định.
7. Chạy recovery, reconciliation và operational drill.
8. Tổng hợp evidence, defect và go/no-go.

Thứ tự có thể thay đổi theo rủi ro. Ví dụ security scan có thể chạy sớm trong pipeline; fault injection chỉ chạy khi environment và người trực đã sẵn sàng.

### Entry criteria

- Build/artifact và source revision xác định.
- Environment và dependency testable.
- Test data và account được chuẩn bị.
- Test plan, expected result và threshold được review.
- Observability và log có thể truy cập.
- Test owner và người xử lý defect được chỉ định.
- Fault test có approval, blast-radius limit và stop condition.
- Không có blocker đã biết khiến kết quả test không có ý nghĩa.

### Exit criteria

- Critical journey đạt assertion.
- Performance đạt SLO/test threshold ở workload yêu cầu.
- Security blocker không còn hoặc có risk acceptance hợp lệ.
- Resilience scenario có hành vi và recovery đúng.
- Data integrity/reconciliation đạt.
- Monitoring/alert/on-call evidence đầy đủ.
- Defect còn lại có severity, owner, deadline và quyết định.
- Kết quả có thể truy vết về build, config và test run.

## 12. Quản lý test execution và tính lặp lại

Mỗi lần chạy cần ghi:

- Test run ID và thời điểm.
- Source revision, build ID và artifact digest.
- Environment, region và config version.
- Dependency/provider version hoặc sandbox.
- Test suite, scenario và dữ liệu sử dụng.
- Workload profile và duration.
- Fault injection, thời điểm và phạm vi.
- Metric, log, trace và screenshot/report reference.
- Kết quả, lỗi, retry và flaky test.
- Người chạy, người review và quyết định.

### Correlation và traceability

Dùng correlation ID/trace ID để nối request, service log, event và provider reference. Không dùng ID có thể chứa PII hoặc secret. Khi test async, lưu message ID, partition/offset hoặc workflow ID để xác minh trạng thái cuối.

### Flaky test

Flaky test là test cho kết quả không ổn định trong cùng điều kiện. Không được tự động retry đến khi pass rồi coi suite đạt. Ghi lần chạy đầu, số lần retry, nguyên nhân và quyết định quarantine. Nếu flaky test bao phủ luồng critical, readiness có thể chưa đủ bằng chứng.

### Cleanup

Cleanup phải an toàn và có thể tái lập:

- Xóa test record theo namespace/test tenant.
- Hủy subscription/webhook test.
- Dừng load generator và fault injection.
- Thu hồi credential test.
- Dọn queue và object tạm.
- Xác minh không còn side effect tới hệ thống ngoài.

## 13. Triage lỗi và phân loại kết quả

Khi test fail, phân biệt lỗi sản phẩm, môi trường, test data, test harness và dependency. Không đánh dấu pass bằng cách bỏ qua assertion mà chưa có lý do.

### Phân loại defect

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| Functional | Sai trạng thái đơn, duplicate event, thiếu record | Sửa logic/contract và chạy regression |
| Performance | p99 vượt ngưỡng, saturation, throughput thấp | Tìm bottleneck và đo lại với workload tương đương |
| Security | Unauthorized access, secret leak, policy bypass | Xử lý theo security process, đánh giá impact |
| Resilience | Retry storm, mất dữ liệu, failover không an toàn | Sửa failure handling và kiểm tra recovery |
| Environment | Sai config, quota, network hoặc version | Sửa environment và chạy lại test bị ảnh hưởng |
| Test quality | Race condition, assertion yếu, dữ liệu không deterministic | Sửa test harness và xác minh oracle |
| Dependency/provider | Sandbox lỗi, rate limit hoặc provider incident | Ghi giới hạn, mở case nếu cần và xác định test thay thế |

### Severity và readiness impact

Defect cần được đánh giá theo:

- Tác động tới customer/business journey.
- Data loss/corruption và khả năng đảo ngược.
- Security/privacy impact.
- Tần suất và khả năng tái hiện.
- Blast radius.
- Có workaround an toàn không.
- Có bằng chứng test bị ảnh hưởng hay không.

Một lỗi security hoặc data integrity có thể là blocker dù chỉ xuất hiện ở một scenario. Không dùng tổng số test pass để che lấp một failure nghiêm trọng.

## 14. Quality gate và go/no-go

Quality gate là tập điều kiện cần đạt trước khi tiến tới phát hành hoặc mở rộng traffic. Gate phải được xác định trước test để tránh thay đổi tiêu chí sau khi thấy kết quả.

### Gate tham khảo

| Gate | Điều kiện | Quyết định khi không đạt |
|---|---|---|
| Functional | Critical journey và data assertions đạt | Chặn phát hành hoặc giới hạn feature |
| Performance | Latency, throughput, error và capacity đạt mục tiêu | Tối ưu hoặc giảm phạm vi/tải |
| Security | Không còn blocker theo policy; exception có phê duyệt | Chặn release hoặc áp dụng mitigation được duyệt |
| Resilience | Failure/recovery scenario đạt và không có data corruption | Chặn cutover hoặc giảm blast radius |
| Operations | Alert, runbook, on-call và escalation đã kiểm chứng | Chưa bàn giao production |
| Evidence | Test run có build/config/data/owner và report | Không ra quyết định khi thiếu evidence |

### Go/no-go

Go/no-go cần có:

- Kết quả từng gate.
- Defect mở và mức độ.
- Residual risk và người chấp nhận.
- Test limitation và phần chưa xác minh.
- Monitoring/rollback plan.
- Owner chịu trách nhiệm sau deploy.
- Thời điểm xem xét lại hoặc điều kiện dừng.

Không dùng một tỷ lệ pass chung làm tiêu chí duy nhất. Một suite 99% pass vẫn có thể không đạt nếu test quan trọng nhất thất bại.

## 15. Báo cáo kết quả có thể kiểm toán

Report cần cho người review biết test đã kiểm tra gì, trong điều kiện nào, kết quả ra sao và giới hạn ở đâu.

Nội dung:

- Service, version, build và environment.
- Phạm vi hành trình và risk coverage.
- Test dimension và scenario.
- Workload, duration và threshold.
- Security controls và negative cases.
- Fault scenario và recovery result.
- Functional/data assertions.
- Metric và trend.
- Defect, exception và owner.
- Evidence link/reference.
- Test limitation và assumption.
- Go/no-go recommendation và approver.

### Bảng kết quả ví dụ

| Scenario | Functional | Performance | Security | Resilience | Kết quả |
|---|---|---|---|---|---|
| Create order baseline | Pass | Pass | Pass | N/A | Pass |
| Payment timeout/retry | Pass | Pass | Pass | Pass | Pass |
| Cross-tenant access | Pass | N/A | Fail | N/A | Blocker |
| Broker redelivery | Pass | Pass | Pass | Pass | Pass |
| Region failover | Pass | Partial | Pass | Fail | Blocker |

Ví dụ cho thấy một hành trình có thể đạt chức năng và hiệu năng nhưng vẫn không đạt readiness do lỗi authorization hoặc failover.

## 16. Ví dụ E2E kết hợp: tạo đơn và thanh toán

### Mục tiêu

Xác minh hành trình tạo đơn qua API, database, payment provider, message broker và fulfillment worker trong điều kiện bình thường, tải cao và dependency failure.

### Chuẩn bị

- Test tenant và user role phù hợp.
- Payment sandbox và webhook test endpoint.
- Database/broker test environment gần production.
- Synthetic order/payment data.
- Dashboard cho API, database, broker và provider.
- Trace/correlation ID và audit access.
- Load profile và giới hạn request.
- Fault scenario có stop condition.

### Scenario A: luồng bình thường

1. User có quyền gửi create-order.
2. API validate input và authorization.
3. Order được lưu với trạng thái ban đầu.
4. Payment provider trả authorization success.
5. Order chuyển sang trạng thái đã xác nhận theo domain rule.
6. Event được phát và consumer xử lý.
7. Fulfillment nhận đúng một logical order.
8. User truy vấn thấy trạng thái đúng.

Kiểm tra response, database state, payment reference, event, consumer state và audit. Đo end-to-end completion time.

### Scenario B: tải dự kiến và spike

Tạo workload mix gồm create order, read status và query history. Tăng tải theo các mức đã định. Theo dõi throughput, p95/p99, error, database pool, broker lag, provider quota và cost. Khi spike kết thúc, kiểm tra backlog có drain và hệ thống trở lại baseline.

### Scenario C: payment timeout sau side effect

Giả lập provider đã nhận yêu cầu nhưng response bị mất. Client/service retry cùng idempotency key. Hệ thống phải tra cứu trạng thái hoặc deduplicate để không tạo charge thứ hai. Nếu kết quả chưa rõ, payment chuyển pending/unknown và được reconciliation theo operation ID.

### Scenario D: authorization negative test

User của tenant A thử đọc order của tenant B. API phải từ chối và không để lộ dữ liệu trong body, log hoặc cache. Kiểm tra database và event store không có side effect từ request bị từ chối.

### Scenario E: broker unavailable

Ngắt broker trong môi trường test có kiểm soát. API phải phản hồi theo contract: giữ trạng thái pending/durable hoặc từ chối có thể retry, không báo hoàn tất giả. Khi broker phục hồi, event được xử lý đúng một lần về mặt nghiệp vụ; duplicate delivery không tạo duplicate fulfillment.

### Scenario F: database failover

Thực hiện failover theo game day đã duyệt. Đo thời gian gián đoạn, connection recovery, transaction outcome, replication state và error rate. Xác minh không có dual writer, lost order hoặc payment state mismatch. Chạy reconciliation sau phục hồi.

### Điều kiện kết thúc

- Không có order/payment/fulfillment mismatch chưa được giải thích.
- Không có cross-tenant data exposure.
- Latency và throughput đạt ngưỡng trong workload mục tiêu.
- Retry và duplicate không tạo side effect trùng.
- Dependency failure được giới hạn và phục hồi.
- Alert và runbook phát hiện đúng scenario.
- Evidence liên kết được với build, config và test run.

## 17. Ví dụ E2E kết hợp: upload và xử lý tài liệu

Một hành trình upload tài liệu có thể đi qua API gateway, object storage, malware scanning, metadata database, asynchronous worker và notification service.

Kiểm thử cần xác minh:

- User chỉ upload vào vùng dữ liệu được phép.
- File type, size và content validation hoạt động.
- Malware scanning hoàn tất trước khi file được công bố.
- Metadata và object reference nhất quán.
- File lớn không làm cạn memory hoặc connection.
- Upload timeout có thể resume hoặc trả trạng thái rõ.
- Storage outage không tạo metadata trỏ tới object không tồn tại.
- Worker retry không scan hoặc notify trùng.
- File không bị truy cập qua URL của tenant khác.
- Log không ghi nội dung file hoặc thông tin nhạy cảm.
- Sau recovery, object checksum và metadata được đối chiếu.

Test hiệu năng nên dùng phân bố kích thước file gần thực tế. Test resilience cần bao gồm storage timeout, scanner unavailable và worker restart. Security test phải xác minh cả direct object access và signed URL expiry.

## 18. Kiểm tra observability và khả năng vận hành trong E2E

Một hệ thống có thể vượt qua test chức năng nhưng khó vận hành nếu không thể phát hiện hoặc điều tra lỗi.

Kiểm tra:

- Request có correlation/trace ID xuyên suốt service không?
- Metric có thể phân biệt success nghiệp vụ và HTTP success không?
- Dashboard có thể xác định dependency chậm hoặc lỗi không?
- Alert có trigger trong scenario đã mô phỏng không?
- Alert có route tới owner đúng và có runbook không?
- Log có đủ ngữ cảnh nhưng không chứa secret/PII không?
- Async workflow có message ID, offset hoặc workflow state không?
- Có thể biết backlog, oldest age và retry count không?
- Recovery và reconciliation có metric/evidence không?
- Paging và incident channel có hoạt động trong diễn tập không?

### Kiểm tra alert bằng scenario

Khi fault injection tạo database timeout, xác minh alert tương ứng phát hiện đúng service và dependency. Không chỉ xác nhận alert đã fire; kiểm tra severity, owner, notification, deduplication và runbook link.

### Observability không thay thế correctness

Dashboard xanh không chứng minh dữ liệu đúng. Kết hợp metric với business assertions, reconciliation và audit.

## 19. An toàn khi chạy performance, security và resilience test

Test đa chiều có thể tạo tải, thay đổi dữ liệu hoặc làm gián đoạn dependency. Cần có giới hạn và người chịu trách nhiệm.

### Guardrail trước test

- Xác định environment và target chính xác.
- Xác minh không route traffic tới khách hàng thật.
- Thiết lập rate, concurrency và duration limit.
- Có kill switch và người có quyền dừng.
- Theo dõi shared dependency và blast radius.
- Chuẩn bị data cleanup và recovery.
- Thông báo nhóm on-call liên quan.
- Ghi rõ test window và escalation contact.

### Khi nào phải dừng

- Tải vượt giới hạn hoặc ảnh hưởng service dùng chung.
- Có dữ liệu thật hoặc tenant ngoài phạm vi bị tác động.
- Fault lan ra ngoài target.
- Security test phát hiện nguy cơ compromise hoặc data exposure.
- Test làm mất observability hoặc khả năng dừng.
- Error/latency vượt stop threshold đã duyệt.
- Test harness tạo side effect không kiểm soát.

### Phân biệt test và incident thật

Gắn test run ID, label và maintenance/exercise marker theo policy để người trực nhận biết. Tuy nhiên, không suppress mọi alert chỉ vì đang test; cần giữ các alert quan trọng để xác minh khả năng phát hiện. Có một người điều phối exercise và một người có quyền dừng.

## 20. Tích hợp kiểm thử vào CI/CD

Pipeline nên chạy những test phù hợp ở từng giai đoạn và lưu kết quả gắn với artifact.

### Pull request

- Unit và static checks.
- Contract/schema compatibility.
- SAST và secret scanning.
- Dependency/license policy.

### Build và integration

- Component/integration tests.
- DAST hoặc API security checks trong môi trường phù hợp.
- Container/image scan.
- Smoke và data migration validation.

### Pre-production

- Critical E2E journeys.
- Performance/load test theo lịch hoặc thay đổi rủi ro.
- Security negative tests.
- Resilience scenario trong environment được kiểm soát.
- Backup/restore hoặc failover rehearsal theo kế hoạch.

### Release và post-deploy

- Smoke test và synthetic transaction.
- Canary metric và business SLI.
- Alert verification.
- Rollback/stop condition.
- Post-deploy validation.

Không nên chạy fault injection nặng trên mọi pull request. Dùng risk-based schedule, nhưng bảo đảm các scenario quan trọng được chạy lại khi thay đổi ảnh hưởng tới dependency, data path, security boundary hoặc runtime.

### Artifact và evidence traceability

Mỗi report phải liên kết:

- Source commit.
- Build ID và artifact digest.
- Config/schema version.
- Environment.
- Test suite/version.
- Test run ID.
- Result và approver.

Không tái sử dụng kết quả cũ cho artifact mới nếu code, config, dependency hoặc environment đã thay đổi theo cách có thể ảnh hưởng kết quả.

## 21. Quản lý giới hạn kiểm thử và residual risk

Không phải mọi điều kiện production đều có thể tái tạo. Điều quan trọng là nêu rõ phần chưa kiểm chứng và ảnh hưởng tới quyết định.

Ví dụ giới hạn:

- Vendor sandbox không có cùng quota hoặc failure behavior production.
- Không thể mô phỏng outage toàn region.
- Dataset test nhỏ hơn dữ liệu thực.
- Load generator không mô phỏng đủ phân bố client.
- Không có quyền kiểm tra một số control plane.
- Security assessment chưa bao gồm penetration test độc lập.
- Restore test chỉ thực hiện ở một data domain.

Với mỗi limitation, ghi:

- Điều gì chưa được kiểm chứng?
- Vì sao không thể kiểm chứng?
- Rủi ro có thể phát sinh?
- Biện pháp thay thế hoặc compensating control?
- Owner và deadline để thu hẹp khoảng trống?
- Ai có quyền chấp nhận residual risk?

Không ghi “not tested” mà không đánh giá tác động. Một limitation có thể là blocker nếu liên quan data integrity, security hoặc recovery objective.

## 22. Mẫu E2E validation plan

~~~yaml
e2e_validation:
  service: "order-platform"
  release:
    source_revision: "[commit SHA]"
    artifact_digest: "[image digest]"
    config_version: "[config reference]"
  scope:
    journeys:
      - "create-order"
      - "authorize-payment"
      - "fulfill-order"
    dimensions:
      - "functional"
      - "performance"
      - "security"
      - "resilience"
  environment:
    name: "pre-production"
    region: "[region]"
    dependency_mode: "provider-sandbox"
    data_set: "[synthetic dataset reference]"
  performance:
    workload_profile: "[workload reference]"
    duration_minutes: "[duration]"
    thresholds:
      p95_latency_ms: "[approved threshold]"
      p99_latency_ms: "[approved threshold]"
      error_rate_percent: "[approved threshold]"
      throughput_rps: "[target]"
  security:
    negative_cases:
      - "cross-tenant-read"
      - "expired-token"
      - "invalid-webhook-signature"
    secret_scan: "required"
  resilience:
    scenarios:
      - "payment-timeout-after-side-effect"
      - "broker-unavailable"
      - "database-failover"
    stop_conditions: "[approved guardrails]"
  evidence:
    test_run_id: "[run ID]"
    dashboard: "[dashboard reference]"
    report: "[report reference]"
  approval:
    test_owner: "[owner]"
    service_owner: "[owner]"
    security_reviewer: "[reviewer]"
    operations_reviewer: "[reviewer]"
    go_no_go: "pending"
~~~

## 23. Mẫu test result và defect record

~~~yaml
e2e_test_result:
  test_run_id: "E2E-2026-042"
  scenario: "payment-timeout-after-side-effect"
  build:
    source_revision: "[commit SHA]"
    artifact_digest: "[digest]"
  dimensions:
    functional:
      status: "passed"
      evidence: "[assertion report]"
    performance:
      status: "passed"
      p95_latency_ms: "[measured value]"
      p99_latency_ms: "[measured value]"
      error_rate_percent: "[measured value]"
    security:
      status: "passed"
      evidence: "[security test report]"
    resilience:
      status: "failed"
      evidence: "[fault scenario report]"
  outcome:
    duplicate_payment: false
    payment_state: "unknown"
    reconciliation_required: true
  defect:
    id: "DEF-2026-091"
    severity: "high"
    owner: "[accountable owner]"
    due_date: "[date]"
  decision:
    release_gate: "blocked"
    approver: "[decision authority]"
~~~

Các mẫu trên chỉ mô tả cấu trúc evidence. Dùng số đo thực tế và reference có kiểm soát quyền; không điền ngưỡng giả định thành cam kết production.

## 24. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh kiểm thử đã bao phủ các hành trình quan trọng và các chiều chức năng, hiệu năng, bảo mật, phục hồi được kết hợp có chủ đích.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Journey scope | Journey map, criticality và dependency map | Có chọn đúng luồng nghiệp vụ quan trọng không? |
| Functional oracle | Preconditions, assertions, state/event checks | Kết quả đúng được định nghĩa rõ không? |
| Performance | Workload profile, p95/p99, throughput, saturation | Tải mục tiêu và headroom đã được kiểm tra chưa? |
| Security | Authentication/authorization negative tests, scan và audit | Quyền và dữ liệu được bảo vệ qua toàn luồng không? |
| Resilience | Fault scenario, timeout/retry/failover và recovery report | Hệ thống phản ứng và phục hồi đúng không? |
| Cross-dimension | Scenario kết hợp retry/load/security/failure | Tác động chéo đã được kiểm tra chưa? |
| Data integrity | Database/event/provider reconciliation | Side effect và trạng thái cuối có đúng không? |
| Environment/data | Config diff, synthetic data, sandbox limitations | Kết quả có đại diện cho production không? |
| Observability | Dashboard, trace, alert delivery và runbook | Có phát hiện và điều tra được lỗi không? |
| Safety | Test approval, rate limit, stop condition và cleanup | Test có giới hạn blast radius không? |
| CI/CD traceability | Commit, build, digest, config và test run ID | Evidence gắn với đúng artifact không? |
| Defect/risk | Defect list, exception, owner và deadline | Rủi ro còn lại có người chịu trách nhiệm không? |
| Decision | Quality gate, go/no-go và approver | Quyết định dựa trên tiêu chí đã định trước không? |
| Rehearsal | Game day, failover, restore và operational drill | Runbook và người trực đã được kiểm chứng chưa? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi phát hành hoặc bàn giao production, cần chứng minh:

- Các hành trình nghiệp vụ trọng yếu và expected outcome được định nghĩa.
- Functional assertions xác minh cả response, state, event và side effect.
- Performance test dùng workload phù hợp và đạt SLO/capacity threshold.
- Security test bao gồm negative authorization, tenant isolation và data handling.
- Resilience test bao gồm dependency failure, retry, recovery và data integrity.
- Có scenario kết hợp để kiểm tra retry storm, duplicate, cache isolation hoặc failover.
- Test environment, data và provider limitation được ghi rõ.
- Observability, alert và runbook được xác minh trong scenario.
- Test execution liên kết với build, artifact, config và test run.
- Defect blocker được xử lý; residual risk có approver và deadline.
- Quality gate, stop condition và go/no-go authority được xác định.
- Test cleanup và side effect được kiểm tra.

Nếu critical journey chỉ pass chức năng nhưng chưa có bằng chứng hiệu năng, bảo mật hoặc phục hồi phù hợp với rủi ro, chưa đủ cơ sở kết luận dịch vụ sẵn sàng vận hành.

## 25. Những sai lầm thường gặp

**Chỉ kiểm tra HTTP status.** Response thành công không chứng minh trạng thái nghiệp vụ, event và side effect đúng. Kiểm tra toàn bộ state cần thiết.

**Chạy performance trên một endpoint.** Bottleneck có thể nằm ở database, broker hoặc vendor. Dùng workload theo hành trình.

**Chạy security test bằng admin.** Quyền quá rộng che giấu lỗi authorization. Dùng nhiều role và negative case.

**Chỉ test lỗi riêng lẻ.** Retry, cache và failover có thể tạo lỗi tương tác. Kết hợp các chiều theo scenario rủi ro.

**Retry test tới khi pass.** Có thể che flaky test hoặc lỗi ngẫu nhiên. Lưu lần chạy đầu và điều tra nguyên nhân.

**Dùng dữ liệu production không kiểm soát.** Có thể làm lộ PII hoặc tạo side effect thật. Dùng synthetic/masked data và sandbox.

**Fault injection không có stop condition.** Có thể ảnh hưởng service dùng chung. Giới hạn blast radius và có người điều phối.

**Đánh giá resilience chỉ bằng uptime.** Dịch vụ có thể trả response nhưng dữ liệu sai hoặc backlog không được xử lý. Kiểm tra integrity và reconciliation.

**Không kiểm tra sau phục hồi.** Dependency trở lại có thể kích hoạt retry storm hoặc duplicate. Theo dõi drain và ổn định.

**Không ghi test limitation.** Người review có thể hiểu nhầm coverage đầy đủ. Nêu rõ phần chưa xác minh và residual risk.

**Quality gate chỉ dựa vào tỷ lệ pass.** Một security/data blocker có thể bị che bởi nhiều test nhỏ pass. Xếp gate theo mức độ quan trọng.

**Không gắn report với artifact.** Evidence cũ có thể bị dùng cho build mới. Liên kết commit, digest, config và run ID.

## 26. Checklist kết thúc đánh giá

Trước khi ORR xác nhận E2E validation đã đủ bằng chứng, hãy kiểm tra:

- Journey map bao phủ các luồng cốt lõi và dependency quan trọng.
- Expected business state, event và side effect được định nghĩa.
- Functional assertions kiểm tra cả positive và negative path.
- Performance workload đại diện cho traffic, payload và concurrency thực tế.
- Latency, throughput, error, saturation và headroom có ngưỡng rõ.
- Security test xác minh identity, authorization, tenant isolation và data handling.
- Resilience test xác minh timeout, retry, circuit breaker, failover và recovery.
- Cross-dimension scenario kiểm tra tác động chéo.
- Reconciliation xác minh dữ liệu và side effect sau lỗi.
- Environment, test data, sandbox và limitation được ghi.
- Observability, alert, paging và runbook được kiểm tra.
- Test có approval, blast-radius limit, stop condition và cleanup.
- Report liên kết source revision, artifact digest, config và test run.
- Defect, exception và residual risk có owner/deadline.
- Quality gate và go/no-go authority được phê duyệt.
- Bằng chứng được lưu và có thể tái lập trong phạm vi phù hợp.

Kiểm chứng end-to-end đa chiều giúp xác nhận dịch vụ vừa làm đúng việc, vừa xử lý được tải, bảo vệ dữ liệu và phản ứng an toàn khi thành phần gặp lỗi. Khi nhóm gắn các assertion chức năng với metric hiệu năng, security negative test, fault scenario và reconciliation trên cùng hành trình, kết quả phản ánh sát hơn cách dịch vụ sẽ hoạt động trong production. Một quyết định readiness đáng tin cần nêu rõ điều đã kiểm chứng, điều chưa kiểm chứng, rủi ro còn lại và người có thẩm quyền chấp nhận.
