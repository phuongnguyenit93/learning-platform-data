# Cung cấp bước chẩn đoán theo triệu chứng và bằng chứng

Khi một dịch vụ production có biểu hiện bất thường, người trực thường bắt đầu bằng một triệu chứng: request timeout, tỷ lệ lỗi tăng, queue backlog kéo dài, pod restart liên tục hoặc người dùng không hoàn tất được giao dịch. Triệu chứng cho biết điều gì đang xảy ra với dịch vụ; nó chưa chứng minh nguyên nhân. Nếu runbook chỉ liệt kê một vài lệnh chung chung hoặc nhảy ngay tới hành động khắc phục, người trực có thể bỏ sót phạm vi ảnh hưởng, làm mất bằng chứng hoặc thay đổi hệ thống khi chưa hiểu vấn đề.

Một quy trình chẩn đoán tốt dẫn người vận hành từ triệu chứng tới bằng chứng có thể kiểm tra, sau đó hình thành và kiểm chứng giả thuyết theo từng bước. Mỗi bước cần nói rõ cần quan sát gì, lấy dữ liệu ở đâu, kết quả nào ủng hộ hoặc bác bỏ giả thuyết và khi nào cần chuyển cấp. Quy trình phải giúp người trực xác định mức độ ảnh hưởng, bảo toàn dữ liệu phục vụ điều tra và chọn hành động tiếp theo dựa trên bằng chứng.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc cung cấp các bước chẩn đoán theo triệu chứng và bằng chứng là một phần của bàn giao vận hành. Module tập trung đánh giá mức sẵn sàng production từ ownership, SLI/SLO, năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố; do đó mỗi quy trình chẩn đoán phải gắn với service owner, tín hiệu quan sát, tiêu chí tác động và cách cập nhật incident. Operational Readiness Review (ORR) cần xác nhận người trực có thể dùng runbook để tái hiện một đường chẩn đoán hợp lý mà không phụ thuộc vào trí nhớ của tác giả.

## 1. Nguyên tắc chẩn đoán theo triệu chứng

### 1.1. Phân biệt triệu chứng, nguyên nhân và hành động

- **Triệu chứng (symptom):** biểu hiện quan sát được, ví dụ p95 latency tăng, HTTP 5xx tăng hoặc một nhóm người dùng không đăng nhập được.
- **Nguyên nhân giả định (hypothesis):** lời giải thích cần được kiểm chứng, ví dụ database connection pool cạn hoặc DNS lookup thất bại.
- **Bằng chứng (evidence):** dữ liệu quan sát được có nguồn, thời điểm và phạm vi rõ, ví dụ connection pool utilization đạt 100% cùng thời điểm request timeout tăng.
- **Nguyên nhân gốc (root cause):** yếu tố đã được xác nhận có quan hệ nhân quả với sự cố sau điều tra phù hợp.
- **Hành động (action):** bước chẩn đoán, giảm thiểu hoặc khắc phục được chọn dựa trên bằng chứng và mức rủi ro.

Không ghi “database lỗi” chỉ vì ứng dụng trả về 500. Cần xác định request nào lỗi, thời điểm nào, database có nhận kết nối không, query có chậm không và những dịch vụ nào cùng bị ảnh hưởng. Trong lúc incident đang diễn ra, có thể chưa biết root cause; hãy ghi rõ giả thuyết đang mở thay vì trình bày suy đoán như sự thật.

### 1.2. Bắt đầu từ tác động người dùng và mục tiêu dịch vụ

Trước khi kiểm tra từng pod hoặc host, xác định người dùng đang gặp vấn đề gì và mục tiêu dịch vụ nào bị ảnh hưởng. Ví dụ:

- Không thể đăng nhập hoặc tạo đơn hàng.
- Request thành công nhưng chậm hơn SLO.
- Một nhóm tenant hoặc một khu vực không truy cập được.
- Dữ liệu hiển thị trễ hoặc trạng thái giao dịch không nhất quán.
- Tác vụ nền không hoàn thành trước deadline.

Triệu chứng cần được đối chiếu với SLI/SLO đã xác định. Tỷ lệ lỗi 2% có thể nghiêm trọng với một API thanh toán nhưng có thể có ý nghĩa khác với một endpoint báo cáo không thiết yếu. Mức độ ưu tiên phải dựa trên tác động, phạm vi và cam kết dịch vụ.

### 1.3. Thu thập bằng chứng trước khi thay đổi

Khi an toàn và phù hợp, ghi nhận trạng thái ban đầu trước khi restart, scale, rollback hoặc thay cấu hình. Hành động khắc phục có thể làm mất dấu vết như process memory, connection state, ephemeral pod logs hoặc queue state. Trong tình huống cần giảm thiểu thiệt hại ngay, ưu tiên an toàn dịch vụ theo incident command; ghi lại lý do và dữ liệu còn có thể thu thập sau đó.

### 1.4. Một bước, một câu hỏi

Mỗi bước chẩn đoán nên trả lời một câu hỏi rõ ràng. Ví dụ:

| Câu hỏi | Bằng chứng cần tìm |
|---|---|
| Vấn đề có đang xảy ra không? | SLI, alert, request sample và timestamp |
| Phạm vi nào bị ảnh hưởng? | Route, region, tenant group, version và dependency |
| Bắt đầu từ khi nào? | Timeline, deployment/config change và metric trend |
| Lỗi xảy ra ở lớp nào? | Trace spans, gateway status, application log, network và dependency signal |
| Có dấu hiệu cạn tài nguyên không? | CPU, memory, connection, queue, disk và throttling |
| Giả thuyết có được ủng hộ không? | Một hoặc nhiều tín hiệu độc lập có cùng mốc thời gian |

## 2. Phân loại triệu chứng và mức độ ảnh hưởng

### 2.1. Nhóm triệu chứng phổ biến

| Nhóm | Triệu chứng điển hình | Tín hiệu ban đầu |
|---|---|---|
| Availability | Service không truy cập được, health check fail | Uptime, success rate, probe, load balancer target health |
| Errors | HTTP 5xx, exception hoặc business operation thất bại | Error rate theo route/version, exception category |
| Latency | Request chậm, timeout, p95/p99 tăng | Latency histogram, trace duration, queue wait |
| Saturation | CPU, memory, disk, thread hoặc connection cạn | Resource utilization, throttling, pool usage, pressure |
| Dependency | Database, cache, broker hoặc API ngoài lỗi | Dependency latency, connection error, provider status |
| Data correctness | Dữ liệu thiếu, trùng, lệch hoặc cập nhật trễ | Reconciliation, invariant, duplicate/conflict count |
| Asynchronous work | Backlog, oldest message age hoặc DLQ tăng | Queue depth, consumer lag, retry và processing rate |
| Security/access | Login bất thường, permission denied hoặc secret exposure | IAM audit, authentication events, security alert |
| Capacity trend | Tăng trưởng tải vượt dự báo, hết quota | Traffic trend, headroom, quota và saturation forecast |

### 2.2. Đánh giá mức độ và phạm vi

Ghi lại tối thiểu:

- Dịch vụ, môi trường, region/zone và component liên quan.
- Nhóm người dùng, tenant hoặc business flow bị ảnh hưởng.
- Tỷ lệ request/giao dịch lỗi và số lượng ước tính.
- Thời điểm bắt đầu, diễn biến và thời gian kéo dài.
- SLI/SLO bị vi phạm hoặc có nguy cơ vi phạm.
- Có ảnh hưởng dữ liệu, bảo mật, tài chính hoặc nghĩa vụ bên ngoài không.
- Có workaround an toàn cho người dùng hoặc đội hỗ trợ không.

Không suy rộng từ một request lỗi thành outage toàn dịch vụ. Cũng không đánh giá thấp sự cố chỉ vì tổng error rate nhỏ nếu một nhóm người dùng quan trọng bị ảnh hưởng hoàn toàn.

### 2.3. Chọn ưu tiên chẩn đoán

Ưu tiên những câu hỏi có thể xác định nhanh mức độ và ngăn thiệt hại tăng: dịch vụ có còn phục vụ traffic không, có nguy cơ mất dữ liệu không, có lỗi bảo mật đang diễn ra không và sự cố có lan sang dependency khác không. Sau đó mới đi sâu vào một component hoặc một request cụ thể.

Nếu có nguy cơ mất dữ liệu, truy cập trái phép hoặc tác động lan rộng, kích hoạt quy trình incident/security tương ứng ngay. Không chờ hoàn thành toàn bộ cây chẩn đoán mới thông báo người chịu trách nhiệm.

## 3. Chuẩn bị bằng chứng có thể kiểm chứng

### 3.1. Metrics

Metrics cho thấy xu hướng và mức độ thay đổi theo thời gian. Các tín hiệu thường cần có:

- Request rate, success/error rate và latency p50/p95/p99.
- Saturation của CPU, memory, disk, network và thread pool.
- Connection pool usage, queue wait và timeout count.
- Queue depth, oldest message age, consumer lag và DLQ count.
- Dependency latency/error rate và retry rate.
- SLI/SLO burn rate hoặc error budget consumption.

Khi so sánh, dùng cùng khoảng thời gian và độ phân giải. Xem cả baseline trước sự cố, thời điểm bắt đầu và diễn biến sau thay đổi. Một giá trị hiện tại đơn lẻ thường không đủ để xác định nguyên nhân.

### 3.2. Logs

Logs cung cấp sự kiện chi tiết. Tìm theo thời gian, service, version, severity, error code và correlation ID. Ưu tiên message có cấu trúc và mã lỗi chuẩn hóa.

Trước khi sao chép log vào ticket hoặc chia sẻ, kiểm tra dữ liệu nhạy cảm. Không đưa password, token, cookie, private key, dữ liệu thanh toán hoặc payload cá nhân không cần thiết vào báo cáo. Ghi lại truy vấn hoặc bộ lọc đã dùng và khoảng thời gian tìm kiếm để người khác có thể tái hiện.

### 3.3. Traces

Distributed trace giúp xác định thời gian nằm ở service nào hoặc dependency nào. Kiểm tra:

- Trace ID và request/operation tương quan.
- Span duration và thứ tự gọi dependency.
- Error status, retry và timeout ở từng span.
- Queue publish/consume delay nếu có.
- Khác biệt giữa request thành công và thất bại.

Không kết luận dependency là nguyên nhân chỉ vì span của nó dài. Kiểm tra parent/child relationship, retry, connection acquisition và thời gian chờ trước khi gọi dependency.

### 3.4. Events và thay đổi gần thời điểm sự cố

Đối chiếu timeline với:

- Deployment, rollout, rollback và restart.
- Config, feature flag, secret hoặc certificate rotation.
- IAM/policy, network rule và DNS change.
- Database migration, index change hoặc batch job.
- Traffic shift, autoscaling, quota hoặc provider maintenance.
- Thay đổi ở hệ thống phụ thuộc hoặc nhà cung cấp.

Thay đổi gần thời điểm sự cố là một manh mối, không tự động là nguyên nhân. Cần so sánh với component, version và phạm vi bị ảnh hưởng.

### 3.5. Ghi nguồn và độ tin cậy của bằng chứng

Mỗi bằng chứng quan trọng cần có nguồn, timestamp/timezone, phạm vi, bộ lọc và người thu thập. Phân biệt dữ liệu trực tiếp từ hệ thống với nhận định của người báo cáo. Nếu dashboard có sampling, aggregation hoặc ingestion delay, ghi chú giới hạn đó.

Một bảng evidence đơn giản:

| ID | Thời điểm | Nguồn | Quan sát | Phạm vi | Ý nghĩa hiện tại |
|---|---|---|---|---|---|
| E1 | 10:05 UTC | API SLI dashboard | 5xx tăng từ 0,2% lên 8% | `/orders` production | Xác nhận triệu chứng |
| E2 | 10:06 UTC | Trace search | DB connection acquisition chiếm phần lớn latency | order-api, region-a | Ủng hộ giả thuyết pool/DB wait |
| E3 | 10:07 UTC | Deployment events | Rollout revision mới lúc 10:02 | region-a | Manh mối cần đối chiếu |

Các giá trị trong bảng chỉ là ví dụ minh họa. Báo cáo incident thực tế phải dùng timestamp và nguồn của hệ thống đang điều tra.

## 4. Quy trình chẩn đoán chuẩn

### Bước 1: Xác nhận triệu chứng

Mở dashboard hoặc truy vấn SLI liên quan. Kiểm tra cảnh báo có đang firing, dữ liệu có mới và phạm vi metric có đúng service/environment không. Nếu cảnh báo không còn firing, xác định vấn đề đã phục hồi hay tín hiệu bị mất.

**Kết quả cần ghi:** triệu chứng, thời điểm, SLI liên quan, giá trị hiện tại và baseline.

### Bước 2: Xác định phạm vi ảnh hưởng

Phân tách theo route, region, tenant group, deployment version, request type và dependency. Kiểm tra có một thành phần hoặc một phân vùng bị ảnh hưởng riêng không.

**Kết quả cần ghi:** thành phần/nhóm người dùng bị ảnh hưởng, thành phần vẫn hoạt động và phạm vi chưa xác định.

### Bước 3: Lập timeline

Đối chiếu thời điểm triệu chứng bắt đầu với deployment, config, traffic change, provider event và maintenance. Chọn một mốc thời gian chuẩn và quy đổi timezone nhất quán.

**Kết quả cần ghi:** thời điểm bắt đầu ước tính, thay đổi gần đó và mức độ tương quan.

### Bước 4: Kiểm tra tín hiệu tổng quan

Quan sát availability, errors, latency và saturation. Nếu nhiều tín hiệu cùng thay đổi, xác định chúng xuất hiện theo thứ tự nào. Ví dụ CPU tăng trước latency có thể gợi ý saturation; latency tăng trước CPU có thể chỉ ra dependency wait hoặc queueing.

**Kết quả cần ghi:** tín hiệu bất thường, tín hiệu bình thường và dữ liệu còn thiếu.

### Bước 5: Lần theo request hoặc tác vụ đại diện

Chọn một request/operation đã được bảo vệ định danh. Dùng trace để xác định thời gian ở gateway, application, database, broker và dependency. So sánh với một request thành công cùng loại nếu có.

**Kết quả cần ghi:** span hoặc bước chậm/lỗi, retry, timeout và dependency liên quan.

### Bước 6: Hình thành giả thuyết có thể kiểm chứng

Viết giả thuyết theo dạng: “Nếu nguyên nhân là X, ta kỳ vọng quan sát thấy Y trong nguồn Z ở khoảng thời gian T”. Mỗi giả thuyết cần một phép kiểm tra phân biệt nó với các khả năng khác.

Ví dụ: “Nếu connection pool cạn, active connections sẽ gần max, pending acquisition tăng và trace có thời gian chờ lấy connection”.

### Bước 7: Kiểm tra giả thuyết bằng dữ liệu độc lập

Kiểm tra metric, log, trace hoặc event ở nguồn khác. Một giả thuyết được ủng hộ khi có nhiều tín hiệu nhất quán và không có bằng chứng mạnh mâu thuẫn. Nếu kết quả không khớp, hạ mức tin cậy và chuyển sang giả thuyết khác.

### Bước 8: Chọn hành động hoặc chuyển cấp

Phân biệt bước quan sát, bước giảm thiểu và bước thay đổi trạng thái. Hành động có rủi ro cần owner/incident commander phê duyệt theo runbook. Nếu thiếu bằng chứng, vượt phạm vi quyền hoặc có nguy cơ làm tình hình xấu hơn, dừng và chuyển cấp.

### Bước 9: Xác minh kết quả

Sau hành động, đo lại cùng SLI và cùng phạm vi, kiểm tra business flow, dependency và dữ liệu. Một alert chuyển xanh chưa đủ chứng minh sự cố đã hết nếu queue backlog, data mismatch hoặc retry vẫn tăng.

### Bước 10: Ghi nhận và bàn giao

Ghi timeline, evidence ID, giả thuyết đã thử, kết quả, hành động, người quyết định và công việc còn mở. Nếu chuyển ca, người nhận phải biết triệu chứng hiện tại, phạm vi, điều đã loại trừ và bước tiếp theo.

## 5. Chẩn đoán theo từng nhóm triệu chứng

### 5.1. Availability giảm hoặc service không truy cập được

**Triệu chứng:** health check fail, target bị loại khỏi load balancer, connection refused hoặc người dùng không truy cập được.

**Các bước chẩn đoán:**

1. Kiểm tra service-level success rate và probe từ nhiều vị trí.
2. Xác định lỗi xảy ra ở DNS, TLS, gateway, load balancer hay application.
3. Kiểm tra target health, replica/pod readiness và deployment state.
4. Đối chiếu restart, crash, OOM, node pressure và recent rollout.
5. Kiểm tra dependency bắt buộc và đường truy cập mạng.

**Bằng chứng cần có:** probe result, DNS/TLS error, gateway status, target health, pod/process state, restart reason và application startup log.

**Cần chuyển cấp khi:** nhiều region/zone cùng mất truy cập, có nguy cơ mất dữ liệu, control plane không khả dụng hoặc không thể xác định ranh giới lỗi.

### 5.2. Error rate tăng

**Triệu chứng:** HTTP 5xx, exception hoặc business operation thất bại tăng.

**Các bước chẩn đoán:**

1. Phân tách lỗi theo route, status class, service version và dependency.
2. Xác định lỗi có xảy ra ở mọi request hay chỉ một loại payload/operation.
3. Tìm error code và exception category theo cùng time window.
4. Dùng trace xác định lỗi phát sinh ở service hiện tại hay dependency.
5. Đối chiếu deployment/config/schema change và retry pattern.

**Bằng chứng cần có:** error rate theo route/version, sample trace, error category, dependency response và change timeline.

**Cần chuyển cấp khi:** lỗi ảnh hưởng giao dịch tài chính/dữ liệu quan trọng, có dấu hiệu security hoặc error budget burn vượt ngưỡng incident.

### 5.3. Latency hoặc timeout tăng

**Triệu chứng:** p95/p99 tăng, request timeout hoặc queue wait dài.

**Các bước chẩn đoán:**

1. Xác nhận latency là end-to-end hay chỉ ở một span.
2. So sánh p50, p95, p99 để biết toàn bộ traffic chậm hay chỉ tail latency.
3. Kiểm tra thời gian chờ thread, connection pool, lock và queue.
4. Phân tích trace để xác định dependency hoặc bước nội bộ chiếm thời gian.
5. Kiểm tra retry amplification, request size và traffic mix.

**Bằng chứng cần có:** histogram, trace waterfall, pool wait, queue age, timeout count và dependency latency.

**Cần chuyển cấp khi:** latency có nguy cơ làm vi phạm SLO trên diện rộng, request tích tụ gây saturation hoặc có nguy cơ timeout dây chuyền.

### 5.4. Saturation hoặc tài nguyên cạn

**Triệu chứng:** CPU throttling, memory pressure, OOM, disk đầy, connection/thread pool đạt giới hạn.

**Các bước chẩn đoán:**

1. Xem utilization cùng limit/request và lịch sử tăng trưởng.
2. Kiểm tra workload hoặc process nào tiêu thụ tài nguyên.
3. Đối chiếu traffic, batch, GC, memory allocation và restart.
4. Kiểm tra disk/inode, file descriptor, connection và queue.
5. Xác định bottleneck nằm ở một instance, một node hay toàn service.

**Bằng chứng cần có:** resource metrics, container/process state, OOM/restart event, GC hoặc runtime metrics và workload change.

**Cần chuyển cấp khi:** node/control plane mất ổn định, disk có nguy cơ làm hỏng dữ liệu hoặc capacity không đủ để duy trì workload thiết yếu.

### 5.5. Dependency lỗi

**Triệu chứng:** một dịch vụ phụ thuộc trả lỗi, chậm hoặc không thể kết nối.

**Các bước chẩn đoán:**

1. Xác định dependency cụ thể từ trace hoặc client error.
2. So sánh lỗi ở nhiều consumer để biết sự cố cục bộ hay diện rộng.
3. Kiểm tra DNS, route, TLS/certificate, authentication và connection pool.
4. Xem provider status, quota, rate limit và maintenance event.
5. Kiểm tra retry, circuit breaker và fallback đang hoạt động như thiết kế không.

**Bằng chứng cần có:** dependency span, connection error, provider status, certificate expiry, quota/429 và circuit breaker state.

**Cần chuyển cấp khi:** dependency là nguồn dữ liệu chuẩn hoặc xử lý thanh toán/định danh, có nguy cơ dữ liệu bất nhất hoặc cần phối hợp nhà cung cấp.

### 5.6. Queue backlog hoặc tác vụ nền trễ

**Triệu chứng:** queue depth/consumer lag tăng, oldest message age vượt mục tiêu, DLQ phát sinh.

**Các bước chẩn đoán:**

1. So sánh publish rate với processing rate.
2. Kiểm tra oldest eligible message age và phân bố theo partition/queue.
3. Xem consumer count, worker health, concurrency và restart.
4. Phân loại retry, poison message, throttling và dependency wait.
5. Kiểm tra ordering key nóng hoặc một partition bị kẹt.

**Bằng chứng cần có:** queue depth, lag, age, publish/consume rate, retry/DLQ count và consumer logs.

**Cần chuyển cấp khi:** tác vụ hết deadline, giao dịch bị bỏ sót, backlog không thể drain trong cửa sổ cho phép hoặc redrive có thể tạo side effect lặp.

### 5.7. Dữ liệu sai lệch hoặc không nhất quán

**Triệu chứng:** số liệu giữa các hệ thống không khớp, bản ghi trùng/thiếu hoặc trạng thái nghiệp vụ không hợp lệ.

**Các bước chẩn đoán:**

1. Xác định nguồn dữ liệu chuẩn và khoảng thời gian/partition bị ảnh hưởng.
2. Kiểm tra operation ID, event ID, version, retry và checkpoint.
3. Đối chiếu count, key set, aggregate và invariant nghiệp vụ.
4. Kiểm tra event outbox, consumer lag, dead-letter và side effect ngoài database.
5. Xác định thao tác nào đã commit và kết quả nào chưa rõ.

**Bằng chứng cần có:** reconciliation report, audit trail, source/target reference, version và message processing state.

**Cần chuyển cấp khi:** có giao dịch tài chính, mất dữ liệu, thay đổi không thể đảo ngược hoặc cần quyết định compensation của owner nghiệp vụ.

## 6. Ma trận giả thuyết và phép kiểm tra

Runbook có thể chuẩn bị trước các giả thuyết thường gặp để người trực không bắt đầu từ con số không. Bảng dưới đây chỉ là hướng dẫn; kết luận cuối cùng cần dựa trên dữ liệu thực tế.

| Giả thuyết | Dấu hiệu ủng hộ | Dấu hiệu làm giảm khả năng | Bước kiểm tra tiếp |
|---|---|---|---|
| Connection pool cạn | Active gần max, pending acquisition tăng, trace chờ connection | Pool còn nhiều slot và acquisition nhanh | Kiểm tra leak, query duration và concurrency |
| Database chậm | Query latency/lock wait tăng ở nhiều caller | Chỉ một route lỗi, DB metrics bình thường | Xem query fingerprint, lock và database event |
| Deployment gây regression | Lỗi tập trung ở revision mới, bắt đầu sau rollout | Revision cũ và mới lỗi như nhau | So sánh config, traffic split và application errors |
| DNS/TLS issue | Lookup/handshake fail, nhiều service cùng dependency lỗi | Kết nối tới endpoint khác vẫn bình thường | Kiểm tra resolver, certificate chain và network path |
| Queue consumer thiếu capacity | Publish rate lớn hơn consume rate, worker saturation | Consumer khỏe và processing rate đủ | Xem partition skew, dependency latency và worker count |
| Poison message | Một message/partition retry lặp, DLQ tăng | Lỗi phân bố đều trên mọi message | Xem error category và schema của message đã bảo vệ |
| Memory leak hoặc pressure | Memory tăng theo thời gian, OOM/restart lặp | Memory ổn định và lỗi chỉ xảy ra khi dependency chậm | Xem heap/runtime profile theo quy trình được phê duyệt |
| Quota/rate limit | 429/throttle hoặc quota exhaustion cùng thời điểm | Provider không báo throttling, usage dưới quota | Kiểm tra quota scope, burst và client retry |

Một giả thuyết có thể đúng một phần. Ví dụ, database chậm có thể là hậu quả của retry storm từ ứng dụng. Cần tìm chuỗi sự kiện theo thời gian để phân biệt nguyên nhân khởi phát với yếu tố khuếch đại.

## 7. Cây quyết định chẩn đoán ban đầu

```mermaid
flowchart TD
    A[Nhận triệu chứng hoặc alert] --> B{Có tác động production đang diễn ra?}
    B -- Không rõ --> C[Xác minh SLI, probe và timestamp]
    C --> B
    B -- Có --> D{Có nguy cơ mất dữ liệu hoặc sự cố bảo mật?}
    D -- Có --> E[Kích hoạt incident/security lead và bảo toàn evidence]
    D -- Không --> F[Xác định phạm vi: route, region, version, tenant]
    E --> F
    F --> G{Availability, errors, latency hay saturation?}
    G -- Availability --> H[Kiểm tra DNS, TLS, gateway, target và process]
    G -- Errors --> I[Phân loại status/exception và lần theo trace]
    G -- Latency --> J[Phân tích span, queue wait, pool và dependency]
    G -- Saturation --> K[Kiểm tra CPU, memory, disk, connection và capacity]
    G -- Queue/data --> L[Kiểm tra lag, retry, DLQ và reconciliation]
    H --> M[Hình thành giả thuyết]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N{Bằng chứng đủ và hành động nằm trong runbook?}
    N -- Có --> O[Thực hiện có kiểm soát và xác minh SLI]
    N -- Không --> P[Thu thập thêm evidence hoặc chuyển cấp]
    O --> Q[Ghi timeline, kết quả và bàn giao]
    P --> Q
```

## 8. Ví dụ lệnh chẩn đoán an toàn

Các lệnh dưới đây là ví dụ chỉ đọc. Thay placeholder bằng namespace, pod, service hoặc thời gian thực tế. Chỉ chạy trong môi trường và với quyền đã được cấp. Output có thể chứa thông tin nhạy cảm; kiểm tra trước khi chia sẻ. Không chạy lệnh thay đổi trạng thái chỉ vì runbook có ví dụ.

### 8.1. Kubernetes

```bash
# Xem pod và trạng thái tổng quan trong namespace đã xác định
kubectl get pods -n <namespace> -o wide

# Xem sự kiện của pod để tìm restart, scheduling hoặc probe failure
kubectl describe pod <pod-name> -n <namespace>

# Xem log gần đây; giới hạn thời gian và số dòng
kubectl logs <pod-name> -n <namespace> --since=15m --tail=300

# Xem mức sử dụng tài nguyên nếu metrics API được bật
kubectl top pods -n <namespace>

# Xem event mới nhất trong namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Nếu pod đã restart, kiểm tra previous container logs khi cần và được phép. Không dump toàn bộ secret, environment variables hoặc volume chứa dữ liệu nhạy cảm để chẩn đoán thông thường.

### 8.2. Linux/systemd

```bash
# Trạng thái service
systemctl status <service-name>

# Log trong khoảng thời gian xác định
journalctl -u <service-name> --since "15 minutes ago" --no-pager

# Dung lượng filesystem
df -h

# Dung lượng inode
df -i

# Tóm tắt socket đang mở (chỉ đọc)
ss -s
```

Lệnh có thể hiển thị hostname, path hoặc định danh nội bộ. Giữ output trong kênh vận hành được phê duyệt và chỉ chia sẻ phần cần thiết.

### 8.3. HTTP endpoint

```bash
# Đo thời gian phản hồi mà không in body ra terminal
curl -sS -o /dev/null \
  -w 'http_code=%{http_code} total_seconds=%{time_total}\n' \
  https://<approved-health-endpoint>
```

Chỉ kiểm tra endpoint đã được phê duyệt. Không gửi request thử nghiệm tới endpoint tạo giao dịch hoặc gây side effect. Nếu cần xác thực, dùng cơ chế credential an toàn được tổ chức cho phép; không đặt token trực tiếp trong command history.

### 8.4. Database

```sql
-- Ví dụ truy vấn tổng hợp chỉ đọc; điều chỉnh theo schema và quyền thực tế.
SELECT status, COUNT(*) AS record_count
FROM <approved_read_view>
WHERE created_at >= :start_time
  AND created_at < :end_time
GROUP BY status
ORDER BY record_count DESC;
```

Ưu tiên read replica hoặc view dành cho vận hành nếu phù hợp. Đặt time range và giới hạn dữ liệu; tránh truy vấn full scan trên bảng nóng trong incident. Không chạy UPDATE/DELETE hoặc sửa dữ liệu trong bước chẩn đoán.

## 9. Phân tích theo lớp của request

Một request production có thể đi qua nhiều lớp. Quy trình chẩn đoán nên lần theo đường đi theo thứ tự, nhưng có thể bắt đầu ở lớp đang có bằng chứng mạnh nhất.

| Lớp | Câu hỏi | Bằng chứng điển hình |
|---|---|---|
| Client | Chỉ một client hay nhiều người dùng gặp lỗi? | Client error, region, SDK/version và request timing |
| DNS | Tên miền có phân giải đúng và ổn định? | Lookup result, resolver error, TTL và DNS change |
| Network | Có route, packet loss hoặc connection reset? | Network telemetry, flow logs và connection metrics |
| TLS/Identity | Handshake, certificate hoặc authentication có lỗi? | TLS error, certificate expiry, auth status và IAM audit |
| Gateway/Ingress | Request có tới backend và đúng target? | Access log đã lọc, upstream status, target health |
| Application | Route, thread, runtime hoặc code path có lỗi? | Application metrics, error category, trace và deployment |
| Data layer | Query, lock, pool hoặc replication có vấn đề? | DB metrics, query fingerprint, lock wait và replica lag |
| Messaging | Publish/consume, ordering hoặc retry có vấn đề? | Queue lag, message age, retry/DLQ và consumer state |
| External dependency | Provider, quota hoặc API ngoài có bất thường? | Dependency trace, provider status và rate-limit response |

Nếu trace cho thấy request dừng trước application, không nên bắt đầu bằng cách restart worker ứng dụng. Nếu gateway trả 502 nhưng application không có request tương ứng, kiểm tra kết nối gateway-to-backend trước khi kết luận code lỗi.

## 10. Bảo toàn và chia sẻ bằng chứng

### 10.1. Timeline thống nhất

Ghi các mốc: alert fired, người dùng báo lỗi, deployment/config change, hành động giảm thiểu, phục hồi và xác minh. Dùng UTC hoặc ghi rõ timezone; không trộn timestamp từ nhiều nguồn mà không quy đổi.

### 10.2. Correlation ID và dữ liệu nhạy cảm

Correlation ID, trace ID và request ID giúp nối log với trace. Tuy nhiên, không dùng token, session cookie, email hoặc thông tin định danh trực tiếp làm correlation key. Nếu cần định danh nghiệp vụ, dùng reference được bảo vệ theo chính sách dữ liệu.

### 10.3. Bảo toàn evidence

Với incident nghiêm trọng hoặc security-related, làm theo hướng dẫn của incident/security lead về snapshot, export log, audit và chain of custody. Không chỉnh sửa bản gốc hoặc xóa dữ liệu chỉ để làm dashboard sạch. Ghi ai thu thập, thời điểm, nguồn và nơi lưu evidence.

### 10.4. Chia sẻ vừa đủ

Ticket và incident channel cần chứa kết luận, evidence reference, truy vấn/bộ lọc và đoạn trích đã làm sạch. Không dán toàn bộ log, database row hoặc payload khách hàng vào kênh nhiều người. Đảm bảo người nhận có quyền truy cập nguồn evidence nếu cần xem sâu hơn.

## 11. Khi nào dừng và chuyển cấp

Chuyển cấp theo runbook hoặc incident command khi:

- Tác động vượt service boundary hoặc ảnh hưởng nhiều region/tenant.
- Có nguy cơ mất dữ liệu, sai lệch giao dịch hoặc vi phạm invariant nghiệp vụ.
- Có dấu hiệu truy cập trái phép, credential exposure hoặc thay đổi audit trái phép.
- Cần quyền đặc biệt, thao tác phá hủy hoặc thay đổi không nằm trong runbook.
- Không có đủ bằng chứng để chọn hành động an toàn.
- Dependency hoặc nhà cung cấp cần phối hợp ngoài quyền của đội trực.
- SLI/SLO burn rate hoặc thời gian gián đoạn vượt ngưỡng escalation.
- Hành động thử nghiệm có thể làm tăng blast radius hoặc phá hủy evidence.

Khi chuyển cấp, cung cấp triệu chứng, phạm vi, timeline, evidence, giả thuyết đã kiểm tra, kết quả và câu hỏi cần quyết định. Không chỉ gửi “service đang lỗi, nhờ hỗ trợ”.

## 12. Ví dụ thực tế: Order API tăng 5xx và latency

Giả sử dashboard cho thấy tỷ lệ HTTP 5xx của Order API tăng từ mức nền 0,2% lên 7%, p95 latency tăng từ 250 ms lên 2,4 giây ở region-a. Region-b gần như bình thường. Alert bắt đầu lúc 10:05 UTC; một rollout mới hoàn tất lúc 10:02 UTC.

### 12.1. Xác nhận và khoanh vùng

Người trực kiểm tra SLI theo region và route. Lỗi tập trung ở `POST /orders` trong region-a; `GET /orders` và region-b gần bình thường. Điều này thu hẹp phạm vi vào write path ở một region, nhưng chưa chứng minh rollout là nguyên nhân.

### 12.2. Lần theo trace

Trace của request lỗi cho thấy phần lớn thời gian nằm ở bước lấy database connection; các span query sau đó rất ngắn. Metrics cho thấy active connection gần giới hạn, pending acquisition tăng và timeout xuất hiện cùng thời điểm. Đây là bằng chứng ủng hộ giả thuyết connection pool bị cạn hoặc connection bị giữ lâu.

### 12.3. Đối chiếu thay đổi

Deployment diff cho thấy revision mới thêm một nhánh xử lý gọi database trong transaction dài hơn. Tuy nhiên cần kiểm tra thêm số connection, transaction duration và lock wait để phân biệt pool leak, transaction dài hay database slowdown.

### 12.4. Kiểm chứng giả thuyết

Người trực so sánh revision cũ/mới, xem connection acquisition time, active/idle/pending và transaction duration. Nếu chỉ revision mới có pending acquisition cao trong khi database query latency bình thường, giả thuyết về thay đổi code được củng cố. Nếu mọi revision cùng chậm và database lock wait tăng, cần mở rộng điều tra sang database.

### 12.5. Hành động và xác minh

Incident commander và service owner quyết định bước giảm thiểu theo deployment runbook. Sau hành động, người trực theo dõi cùng SLI theo region/route, connection pool, error rate và p95/p99. Đồng thời kiểm tra request thành công, trạng thái order và queue/event downstream để chắc chắn không tạo giao dịch thiếu hoặc trùng.

### 12.6. Bàn giao

Incident update ghi rõ: triệu chứng, phạm vi, timeline, evidence E1–E3, giả thuyết đang được ủng hộ, hành động đã thực hiện, kết quả SLI và phần cần tiếp tục điều tra. Chỉ đóng incident khi dịch vụ ổn định đủ lâu theo tiêu chí, dữ liệu được xác minh và owner chấp nhận các follow-up còn lại.

## 13. Mẫu runbook chẩn đoán theo triệu chứng

Mẫu sau giúp chuẩn hóa một nhánh chẩn đoán. Thay nội dung placeholder bằng dữ liệu của dịch vụ và xác minh mọi lệnh trước khi đưa vào production.

```yaml
diagnostic_runbook:
  id: <runbook-id>
  service: <service-name>
  symptom: <observable-symptom>
  severity_guidance: <impact-based-guidance>
  owner: <service-owner>
  signals:
    sli: <dashboard-or-query>
    alerts: <alert-rules>
    baseline_window: <comparison-window>
  scope_checks:
    - <route-region-version-tenant-scope>
  evidence_steps:
    - id: E1
      question: <what-this-step-proves>
      source: <metric-log-trace-event>
      query_or_command: <approved-read-only-reference>
      expected_observation: <supporting-or-refuting-signal>
      interpretation: <how-to-interpret-result>
  hypotheses:
    - name: <hypothesis>
      supporting_evidence: <evidence-ids>
      refuting_evidence: <evidence-ids>
      next_check: <next-step>
  stop_conditions:
    - <data-loss-security-or-blast-radius-condition>
  escalation:
    role: <incident-commander-or-domain-owner>
    when: <threshold-or-condition>
  verification:
    sli_recovery: <success-and-latency-criteria>
    business_invariant: <post-check>
  handoff:
    required_fields: [timeline, scope, evidence, hypotheses, actions, open_questions]
```

Một runbook hoàn chỉnh nên có link trực tiếp tới dashboard, truy vấn đã kiểm tra và contact/ownership phù hợp. Không đưa secret, password hoặc dữ liệu production nhạy cảm vào file runbook.

## 14. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Symptom catalog | Danh sách triệu chứng quan trọng theo service | Chọn một triệu chứng và tìm được nhánh runbook tương ứng |
| SLI/SLO | Dashboard, alert, baseline và escalation threshold | Diễn tập alert và xác nhận phạm vi/tác động |
| Evidence sources | Metrics, logs, traces, events và change history | Kiểm tra người trực có quyền và truy vấn được nguồn |
| Diagnostic steps | Câu hỏi, nguồn dữ liệu, expected result và interpretation | Một người trực khác làm theo mà không cần tác giả hướng dẫn |
| Hypothesis testing | Ma trận giả thuyết và bằng chứng ủng hộ/bác bỏ | Tabletop với ít nhất hai nguyên nhân có biểu hiện tương tự |
| Safe commands | Lệnh read-only đã review, scope và output handling | Thử trong môi trường đại diện và kiểm tra không có side effect |
| Escalation | Role, contact path, stop condition và severity mapping | Mô phỏng chuyển cấp và kiểm tra thông tin bàn giao |
| Evidence handling | Quy tắc redaction, retention, access và incident evidence | Kiểm tra mẫu báo cáo không chứa secret/payload nhạy cảm |
| Recovery verification | SLI recovery, business invariant và dependency checks | Diễn tập sau một hành động giảm thiểu |
| Ownership | Service owner, runbook owner và lịch review | Xác nhận owner và người thay thế |

### 14.1. Tiêu chí sẵn sàng

Quy trình chẩn đoán có thể được xem là sẵn sàng khi:

- Các triệu chứng quan trọng và mức tác động đã được định nghĩa.
- Mỗi nhánh có câu hỏi, nguồn bằng chứng và cách diễn giải kết quả.
- Có bước xác định phạm vi và timeline trước khi kết luận nguyên nhân.
- Metrics, logs, traces và change events đủ để kiểm tra giả thuyết chính.
- Lệnh chẩn đoán được review, có phạm vi rõ và không tạo side effect ngoài dự kiến.
- Có stop condition và escalation path cho data/security/blast-radius risk.
- Bằng chứng được ghi nguồn, timestamp, phạm vi và xử lý dữ liệu nhạy cảm.
- Có tiêu chí xác minh sau hành động dựa trên SLI và invariant nghiệp vụ.
- Người trực khác có thể thực hiện runbook trong tabletop hoặc diễn tập.
- Runbook có owner, phiên bản và lịch rà soát.

Nếu runbook chỉ có danh sách lệnh mà không nêu kết quả nào cần tìm hoặc bước tiếp theo khi kết quả khác dự kiến, quy trình chưa đủ để bàn giao độc lập.

## 15. Checklist trước khi bàn giao

### Nội dung và phạm vi

- [ ] Triệu chứng được mô tả bằng biểu hiện quan sát được.
- [ ] Có hướng dẫn đánh giá tác động người dùng và SLI/SLO.
- [ ] Có cách phân tách theo route, region, version và dependency.
- [ ] Có mốc thời gian và baseline để so sánh.

### Bằng chứng và giả thuyết

- [ ] Có link tới metrics, logs, traces, events và change history.
- [ ] Mỗi bước nêu câu hỏi, nguồn dữ liệu và cách diễn giải.
- [ ] Có giả thuyết phổ biến cùng bằng chứng ủng hộ/bác bỏ.
- [ ] Có lưu ý về sampling, ingestion delay và giới hạn quan sát.
- [ ] Evidence được ghi nguồn, thời gian, phạm vi và correlation reference.

### An toàn và escalation

- [ ] Lệnh được review và chỉ đọc khi dùng cho chẩn đoán.
- [ ] Không yêu cầu chia sẻ secret hoặc payload nhạy cảm.
- [ ] Có stop condition cho data loss, security và blast radius.
- [ ] Có role/contact và thông tin cần cung cấp khi chuyển cấp.
- [ ] Hành động thay đổi trạng thái được tách khỏi bước quan sát và theo approval policy.

### Xác minh và quản trị

- [ ] Có tiêu chí phục hồi theo SLI/SLO và business invariant.
- [ ] Có mẫu timeline, incident update và handoff.
- [ ] Có owner, version và lịch review.
- [ ] Đã diễn tập bởi người không phải tác giả.
- [ ] Bằng chứng ORR và follow-up được lưu ở nơi được phê duyệt.

## 16. Những sai lầm thường gặp

**Coi alert là nguyên nhân.** Alert chỉ chỉ ra tín hiệu vượt điều kiện. Xác định triệu chứng, phạm vi và bằng chứng trước khi kết luận.

**Chỉ nhìn một dashboard hoặc một thời điểm.** Dữ liệu có thể trễ, bị aggregate hoặc chỉ đại diện một region. So sánh baseline, nhiều nguồn và cùng time window.

**Restart trước khi thu thập evidence.** Restart có thể xóa trạng thái process hoặc log tạm. Thu thập bằng chứng an toàn trước nếu không làm chậm hành động giảm thiểu cần thiết.

**Tìm root cause quá sớm.** Một thay đổi gần thời điểm sự cố có thể chỉ trùng hợp. Viết giả thuyết và kiểm tra bằng tín hiệu độc lập.

**Chạy lệnh không rõ tác động.** Lệnh có thể thay đổi resource, xóa dữ liệu hoặc làm tăng tải. Phân loại read-only và state-changing, review trước khi đưa vào runbook.

**Thu thập quá nhiều log.** Payload hoặc credential có thể bị sao chép vào ticket. Dùng bộ lọc, correlation ID và redaction.

**Bỏ qua phạm vi người dùng.** Tổng error rate thấp có thể che một tenant/region bị outage hoàn toàn. Phân tách theo nhóm có ý nghĩa và cardinality được kiểm soát.

**Không xác minh sau khắc phục.** Alert xanh không chứng minh dữ liệu và downstream đã nhất quán. Kiểm tra SLI, business flow, queue và reconciliation.

**Bàn giao bằng câu “đã kiểm tra”.** Người nhận không biết đã kiểm tra gì và điều gì chưa biết. Ghi evidence, giả thuyết, kết quả và câu hỏi còn mở.

## 17. Duy trì chất lượng quy trình chẩn đoán

Runbook cần được cập nhật khi kiến trúc, SLI/SLO, dashboard, alert, dependency, quyền truy cập hoặc công cụ vận hành thay đổi. Sau mỗi incident, xem bước nào hữu ích, bước nào không có dữ liệu, lệnh nào đã lỗi thời và giả thuyết nào thường bị bỏ sót. Cập nhật dựa trên evidence và thử lại với người trực khác.

Định kỳ diễn tập các triệu chứng có tác động cao: availability loss, latency spike, dependency outage, queue backlog, data inconsistency và security/access issue. Tabletop nên đưa ra bằng chứng từng phần theo thời gian để người trực phải lựa chọn bước kiểm tra, giải thích kết quả và quyết định khi nào chuyển cấp.

Service owner chịu trách nhiệm xác định tác động và tiêu chí SLI/SLO; đội phát triển duy trì telemetry và hiểu biết component; platform/observability owner bảo đảm dashboard, logs, traces và quyền truy cập; đội vận hành duy trì runbook và thực hành chuyển ca; incident commander điều phối khi vượt ngưỡng sự cố. Các vai trò này cần được ghi trong hồ sơ dịch vụ để người trực biết ai có thể quyết định.

Một quy trình chẩn đoán tốt giúp người vận hành trả lời được: điều gì đang xảy ra, ai bị ảnh hưởng, bằng chứng nào hỗ trợ nhận định, giả thuyết nào đã bị loại trừ, hành động nào an toàn tiếp theo và ai cần tham gia. Khi từng bước có mục đích, nguồn dữ liệu và tiêu chí diễn giải rõ ràng, việc xử lý sự cố trở nên nhất quán, có thể kiểm tra và có thể bàn giao giữa các ca trực.
