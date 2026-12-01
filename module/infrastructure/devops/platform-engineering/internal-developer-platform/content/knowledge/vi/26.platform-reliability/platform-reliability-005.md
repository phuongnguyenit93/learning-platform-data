# Giới hạn lỗi lan truyền khi một tích hợp hoặc nhà cung cấp ngừng hoạt động

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để cung cấp các năng lực này, nền tảng thường gọi nhiều hệ thống bên ngoài hoặc dịch vụ dùng chung: cloud provider, source control, CI/CD, artifact registry, secret manager, identity provider, DNS, database, observability backend và hệ thống phê duyệt.

Khi một tích hợp hoặc nhà cung cấp gặp sự cố, lỗi có thể lan qua nhiều thành phần. Một API của cloud provider phản hồi chậm có thể giữ worker, làm queue tăng, khiến request cấp phát môi trường bị tồn đọng và cuối cùng làm cạn connection pool của platform API. Nếu mọi workflow tiếp tục retry, một sự cố cục bộ có thể biến thành outage diện rộng. Nếu một provider dùng chung bị gọi bởi nhiều team, một nhóm có lưu lượng lớn còn có thể chiếm hết năng lực xử lý của nhóm khác.

Giới hạn lỗi lan truyền (failure containment) là thiết kế hệ thống để sự cố ở một dependency không làm mất khả năng hoạt động của những phần không phụ thuộc vào nó. IDP cần đặt timeout, circuit breaker, retry budget, bulkhead, rate limit, backpressure, queue isolation và graceful degradation ở đúng ranh giới. Nền tảng cũng cần xác định hành động nào có thể tiếp tục, hành động nào phải chờ, cách phục hồi và cách thông báo cho người dùng.

## 1. Hiểu failure propagation trong IDP

Failure propagation xảy ra khi một lỗi ở thành phần này làm thành phần khác chậm, quá tải hoặc thất bại theo dây chuyền. Lỗi ban đầu có thể nhỏ, nhưng cách hệ thống xử lý lỗi khiến tác động mở rộng.

Ví dụ, Git provider bị chậm trong 30 giây:

1. Developer gửi yêu cầu tạo repository.
2. Platform API gọi Git provider và chờ không giới hạn.
3. Request thread và connection bị giữ lâu.
4. Nhiều request khác cũng bị giữ theo.
5. Worker và queue tăng backlog.
6. Portal hiển thị request timeout, người dùng gửi lại.
7. Retry tạo thêm request trùng và tăng tải provider.
8. Platform API, queue và provider cùng bị quá tải.

Một sự cố của dependency đã lan sang các thành phần không nhất thiết phải dừng hoạt động. Service catalog có thể vẫn đọc được; người dùng có thể xem trạng thái các môi trường đang chạy; pipeline không liên quan tới Git provider có thể tiếp tục. Thiết kế tốt cần giữ các khả năng đó hoạt động.

Các dạng lan truyền thường gặp:

- **Latency propagation:** dependency chậm làm caller giữ thread, connection hoặc worker lâu hơn.
- **Retry amplification:** nhiều caller retry cùng lúc làm tăng tải lên dependency đang lỗi.
- **Resource exhaustion:** pool, queue, memory hoặc file descriptor bị chiếm hết.
- **Failure coupling:** các capability không liên quan dùng chung một pool hoặc worker.
- **Cascading timeout:** timeout ở tầng ngoài dài hơn hoặc không nhất quán với tầng trong.
- **Shared quota exhaustion:** một team tiêu thụ hết quota provider dùng chung.
- **Control-plane dependency:** một dịch vụ quản trị bị lỗi khiến cả thao tác vận hành và trạng thái hiển thị ngừng cập nhật.

## 2. Phân biệt lỗi dependency và lỗi của chính platform

Trước khi áp dụng cơ chế phục hồi, cần phân biệt lỗi đến từ đâu. Một request thất bại có thể do input sai, policy từ chối, platform bug, network, provider outage hoặc trạng thái resource không hợp lệ.

| Nhóm lỗi | Ví dụ | Hành vi phù hợp |
|---|---|---|
| Validation | Region không được hỗ trợ | Từ chối rõ ràng, không retry |
| Authorization | Caller thiếu quyền | Từ chối và ghi audit |
| Business conflict | Resource đã tồn tại hoặc operation không hợp lệ | Trả conflict hoặc yêu cầu xử lý |
| Transient dependency error | HTTP 503, throttling, network reset | Retry có giới hạn nếu an toàn |
| Dependency timeout | Provider không phản hồi đúng hạn | Dừng chờ, kiểm tra trạng thái operation |
| Permanent dependency error | API version không hỗ trợ, credential bị revoke | Chặn và yêu cầu sửa cấu hình |
| Platform defect | Bug trong adapter hoặc workflow | Ghi nhận, cô lập và xử lý theo incident |

Không nên retry mọi lỗi chỉ vì request thất bại. Retry lỗi validation, authorization hoặc lỗi cấu hình thường không giúp ích và có thể che giấu nguyên nhân. Ngược lại, không nên coi mọi timeout là thất bại chắc chắn: provider có thể đã thực hiện thao tác nhưng response bị mất. Trường hợp này cần kiểm tra trạng thái trước khi gửi lại lệnh.

## 3. Lập bản đồ dependency và failure domain

Failure containment bắt đầu từ việc biết thành phần nào phụ thuộc vào thành phần nào và chúng chia sẻ tài nguyên gì.

IDP nên lập dependency graph cho từng capability:

- Portal phụ thuộc platform API và identity provider.
- Platform API phụ thuộc service catalog, policy engine và workflow engine.
- Workflow engine phụ thuộc queue, worker và operation store.
- Worker phụ thuộc cloud API, Git provider, registry hoặc secret manager.
- Deployment workflow phụ thuộc artifact registry, cluster API và observability.
- Các capability có thể cùng dùng database, cache, network hoặc credential service.

Cần xác định failure domain: vùng mà một sự cố có thể tác động đồng thời. Failure domain có thể là process, node, cluster, region, account, provider, queue, database, network hoặc credential boundary.

~~~mermaid
flowchart TD
    PORTAL[IDP Portal] --> API[Platform API]
    API --> POLICY[Policy Service]
    API --> CATALOG[Service Catalog]
    API --> QUEUE[Workflow Queue]
    QUEUE --> WORKER[Provisioning Worker]
    WORKER --> CLOUD[Cloud Provider]
    WORKER --> GIT[Source Control Provider]
    WORKER --> SECRETS[Secret Manager]
    WORKER --> REGISTRY[Artifact Registry]
~~~

Nếu cloud provider ngừng hoạt động, workflow tạo hạ tầng có thể bị ảnh hưởng; đọc service catalog hoặc xem trạng thái operation không nhất thiết phải bị ảnh hưởng. Nếu queue chung bị đầy, tất cả workflow có thể bị chậm dù provider vẫn khỏe. Vì vậy, graph cần thể hiện cả dependency logic và shared resource như worker pool, database, queue, rate limit và network egress.

### Quan hệ trực tiếp và gián tiếp

Một service có thể không gọi provider trực tiếp nhưng vẫn phụ thuộc vào nó thông qua workflow engine hoặc adapter. Impact analysis cần đi theo cả dependency gián tiếp. Ví dụ, portal gọi Platform API, API tạo operation, worker gọi cloud provider; người dùng nhìn thấy request bị pending dù portal và API vẫn hoạt động.

## 4. Phân loại capability theo mức độ phụ thuộc

Không phải mọi capability của IDP cần hoạt động giống nhau khi một provider lỗi. Nên phân loại:

- **Read-only capability:** xem catalog, tài liệu, trạng thái và lịch sử operation.
- **New write operation:** tạo repository, cấp môi trường hoặc triển khai.
- **Existing workload operation:** theo dõi, điều khiển hoặc thu hồi tài nguyên đang chạy.
- **Security-critical operation:** thu hồi credential, khóa truy cập hoặc xử lý incident.
- **Background maintenance:** đồng bộ catalog, scan artifact hoặc cleanup.
- **Optional integration:** tính năng nâng cao có thể tạm ngừng mà không ảnh hưởng core platform.

| Capability | Dependency | Khi dependency lỗi |
|---|---|---|
| Xem service catalog | Catalog database/cache | Dùng read replica hoặc cache có giới hạn |
| Tạo repository | Git provider | Đưa request vào trạng thái chờ hoặc từ chối tạm thời |
| Cấp môi trường | Cloud provider | Giữ operation pending, không tạo trùng |
| Xem trạng thái deployment | Runtime API/observability | Hiển thị dữ liệu gần nhất cùng timestamp |
| Rotate secret khẩn cấp | Secret manager/identity | Ưu tiên quy trình incident và provider recovery |
| Tạo dashboard | Observability backend | Cho phép deployment nếu policy không yêu cầu dashboard như precondition |
| Thu hồi quyền | Identity provider | Dùng cơ chế khẩn cấp được phê duyệt hoặc chờ; không giả vờ đã revoke |

Phân loại giúp tránh việc một tích hợp tùy chọn làm ngừng toàn bộ portal. Đồng thời, những thao tác bảo mật hoặc dữ liệu quan trọng cần fail closed khi không thể xác minh điều kiện bắt buộc.

## 5. Đặt timeout ở mọi ranh giới mạng

Timeout giới hạn thời gian một thành phần chờ dependency. Nếu không đặt timeout, một request có thể giữ tài nguyên vô thời hạn. Nếu timeout quá dài, nhiều request đồng thời có thể làm cạn pool; nếu quá ngắn, thao tác hợp lệ bị hủy trước khi provider hoàn tất.

Cần đặt timeout cho DNS resolution, kết nối, TCP/TLS handshake, HTTP connect/response/total request, database query, queue publish/consume, secret manager, identity provider, provider operation polling, worker job và toàn bộ workflow.

Timeout cần được thiết kế theo ngân sách thời gian end-to-end. Ví dụ, nếu API có deadline 10 giây, nó không nên chờ provider 15 giây rồi mới trả lỗi. Các tầng trong nên có timeout ngắn hơn tầng ngoài và dành thời gian cho xử lý lỗi, ghi trạng thái và trả response.

~~~text
Portal request deadline:       12 s
Platform API dependency call:  4 s
Provider HTTP attempt:         2 s
Local validation and response: 2 s
Remaining safety margin:       4 s
~~~

Đây là số liệu minh họa. Timeout thực tế cần dựa trên latency distribution, loại operation và SLO. Tác vụ provisioning kéo dài nên được chuyển thành operation bất đồng bộ; API chỉ tiếp nhận request và trả operation ID, không giữ kết nối HTTP mở trong toàn bộ thời gian provider tạo tài nguyên.

### Phân biệt timeout và cancellation

Client timeout không có nghĩa operation ở server đã dừng. Nếu client đóng kết nối, workflow có thể vẫn đang chạy. API cần lưu operation state và cung cấp endpoint tra cứu. Hủy operation phải là hành động riêng có semantics rõ ràng, không suy luận từ việc client hết chờ.

## 6. Dùng circuit breaker để ngừng gọi dependency đang lỗi

Circuit breaker ngăn caller tiếp tục gửi request tới dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng. Nó giúp hệ thống fail fast, giảm tải và dành tài nguyên cho những phần còn hoạt động.

Circuit breaker thường có ba trạng thái:

- **Closed:** request được phép đi qua; hệ thống theo dõi lỗi và latency.
- **Open:** request bị chặn ngay hoặc chuyển sang fallback; không gọi dependency trong thời gian chờ.
- **Half-open:** cho phép một số probe giới hạn để kiểm tra dependency đã phục hồi chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error threshold exceeded
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

Cần cấu hình số request/cửa sổ đánh giá, tỷ lệ lỗi kích hoạt, số lỗi tối thiểu, thời gian open, số probe half-open và loại lỗi được tính vào breaker. Không nên tính mọi lỗi nghiệp vụ là lỗi dependency. HTTP 400 do input sai không nên làm mở breaker của provider. HTTP 429 hoặc 503 có thể là tín hiệu quá tải; cần phân biệt theo contract provider.

Circuit breaker nên có phạm vi đủ hẹp. Một breaker duy nhất cho toàn bộ cloud provider có thể chặn cả những API khỏe khi chỉ một endpoint gặp sự cố. Có thể chia theo provider, region hoặc operation class, nhưng không nên chia quá nhỏ khiến mỗi breaker thiếu dữ liệu đánh giá.

## 7. Thiết kế retry có giới hạn và có jitter

Retry hữu ích khi lỗi tạm thời có khả năng tự phục hồi. Tuy nhiên, retry làm tăng tải và có thể tạo retry storm nếu nhiều worker cùng thực hiện.

Một retry policy cần xác định lỗi nào có thể retry, số lần thử tối đa, tổng thời gian retry, backoff, jitter, retry budget, idempotency requirement và điều kiện dừng khi deadline hoặc cancellation tới hạn.

Exponential backoff thường tăng thời gian chờ sau mỗi lần thất bại:

~~~text
delay_n = min(maxDelay, baseDelay * 2^n) + jitter
~~~

Jitter ngẫu nhiên giúp tránh việc nhiều worker retry cùng một thời điểm. Có thể dùng full jitter hoặc equal jitter tùy thư viện và yêu cầu.

| Lần thử | Delay cơ sở | Hành vi |
|---|---:|---|
| 1 | 0 | Gửi lần đầu |
| 2 | 0,5 s | Retry lỗi transient |
| 3 | 1 s | Retry nếu còn budget |
| 4 | 2 s | Retry nếu còn deadline |
| Sau đó | — | Dừng, đánh dấu operation cần xử lý |

Không nên retry vô hạn. Retry cần dừng khi hết attempt, hết deadline, breaker mở hoặc lỗi được phân loại là permanent.

### Retry budget

Retry budget giới hạn tổng lượng request phát sinh thêm do retry trong một khoảng thời gian. Ví dụ, hệ thống có thể chỉ cho phép một tỷ lệ nhỏ retry so với request gốc. Khi budget cạn, caller fail fast hoặc đưa operation vào trạng thái chờ.

Retry budget giúp ngăn một dependency lỗi làm toàn hệ thống gửi thêm nhiều lần request hơn lưu lượng bình thường.

## 8. Idempotency và xử lý kết quả không xác định

Một timeout có thể xảy ra sau khi provider đã tạo resource nhưng trước khi response quay về. Nếu worker retry create request mà không có idempotency, có thể tạo hai resource.

Các thao tác có side effect cần idempotency key hoặc cơ chế tra cứu trạng thái. Key nên gắn với operation ID và action scope, không chỉ với nội dung request tùy ý.

Một quy trình an toàn:

1. Tạo operation ID duy nhất khi nhận request.
2. Ghi intent và idempotency key vào operation store.
3. Gửi request tới provider kèm key nếu provider hỗ trợ.
4. Nếu timeout, truy vấn provider theo external request ID hoặc resource identity.
5. Nếu resource đã được tạo, ghi nhận kết quả thay vì tạo lại.
6. Nếu không xác định được, chuyển operation sang trạng thái reconciliation.
7. Chỉ retry khi có bằng chứng thao tác chưa hoàn tất hoặc provider hỗ trợ idempotent retry.

Nếu provider không hỗ trợ idempotency, adapter cần có chiến lược tìm resource theo tag, name, operation ID hoặc external correlation ID. Không nên dựa vào tên đơn lẻ nếu tên có thể được tái sử dụng.

## 9. Bulkhead để cô lập tài nguyên và luồng công việc

Bulkhead chia tài nguyên thành các pool hoặc quota độc lập để một dependency hoặc nhóm request không chiếm hết năng lực của toàn hệ thống.

Trong IDP, có thể cô lập theo provider, loại operation, environment, tenant/team, region/account, queue và worker pool hoặc connection pool tới database/HTTP client.

Ví dụ, Git provider đang chậm không nên chiếm hết worker xử lý secret rotation hoặc xem trạng thái deployment. Có thể dùng queue và worker pool riêng cho Git integration, với concurrency cap và timeout riêng.

Bulkhead có thể triển khai bằng semaphore, bounded thread pool, connection pool riêng, queue riêng hoặc giới hạn concurrency ở workflow engine. Cần theo dõi queue depth và thời gian chờ để phát hiện pool bị nghẽn.

Chia pool quá nhiều có thể gây lãng phí tài nguyên và làm hệ thống khó vận hành. Cần chọn ranh giới dựa trên failure domain, mức criticality và pattern tải.

## 10. Rate limit và quota để bảo vệ provider

Provider thường áp dụng API quota hoặc rate limit theo account, token, project, region hoặc endpoint. Nếu nhiều worker không phối hợp, mỗi worker có thể nằm dưới giới hạn riêng nhưng tổng thể vẫn vượt quota.

IDP nên có rate limiter tập trung hoặc cơ chế chia quota theo provider. Cần xét quota theo provider/account/region, rate limit theo endpoint, burst allowance, Retry-After, phân bổ quota giữa tenant/team, ưu tiên thao tác khẩn cấp và cách giảm concurrency khi provider trả 429.

Rate limit bảo vệ cả provider và nền tảng. Khi quota gần cạn, workflow có thể trì hoãn operation ít ưu tiên và giữ capacity cho thao tác phục hồi hoặc security-critical theo policy.

Không nên để một team dùng hết quota chung khiến các team khác không thể triển khai. Có thể dùng per-tenant quota, weighted fair queue hoặc reserved capacity cho các operation quan trọng.

## 11. Backpressure và quản lý queue backlog

Backpressure là cơ chế giảm tốc hoặc từ chối nhận thêm công việc khi downstream không đủ năng lực xử lý. Nếu API tiếp tục nhận request vô hạn trong khi provider đang lỗi, queue sẽ tăng và tạo thêm áp lực lên database, broker và worker.

Các biện pháp gồm queue có giới hạn dung lượng hoặc theo tenant, từ chối/trì hoãn request khi vượt ngưỡng, trả operation ID khi đã nhận, trả 429 hoặc 503 khi không thể tiếp nhận, giảm producer rate khi consumer lag tăng, dead-letter queue cho message lỗi, expiry cho request hết giá trị và ưu tiên operation theo criticality.

Queue không phải kho lưu vô hạn. Cần đặt retention, max message size, concurrency và cảnh báo backlog. Khi provider phục hồi, không nên mở toàn bộ queue backlog cùng lúc; cần ramp-up để tránh tạo đợt quá tải thứ hai.

## 12. Graceful degradation: giữ phần còn hoạt động

Graceful degradation cho phép IDP tiếp tục cung cấp một phần chức năng khi dependency không khả dụng. Mục tiêu là giữ trải nghiệm và khả năng vận hành ở mức phù hợp thay vì biến một lỗi cục bộ thành toàn bộ portal unavailable.

Ví dụ:

- Catalog có thể hiển thị dữ liệu cache gần nhất cùng timestamp nếu database đọc tạm thời lỗi.
- Người dùng có thể xem operation history dù provider cấp phát đang ngừng hoạt động.
- Workflow mới có thể được nhận và xếp hàng nếu chính sách cho phép, nhưng không báo đã tạo resource.
- Dashboard có thể hiển thị telemetry gần nhất và trạng thái dữ liệu stale.
- Tích hợp tùy chọn như tạo dashboard có thể tạm ngừng mà không chặn deploy nếu không phải precondition.
- API read-only có thể tiếp tục trong khi write operation bị giới hạn.

Cần phân biệt rõ trạng thái degraded, pending, blocked và failed. Không được hiển thị operation thành công nếu provider chưa xác nhận. UI nên nêu dependency đang ảnh hưởng, thời điểm dữ liệu gần nhất và hành động nào hiện có thể thực hiện.

Graceful degradation không được bỏ qua authorization, policy hoặc kiểm tra dữ liệu. Nếu identity provider không khả dụng, thao tác nhạy cảm có thể cần fail closed. Nếu secret manager không thể cấp credential, không nên triển khai workload bằng credential cũ hết hiệu lực chỉ để giữ availability.

## 13. Fallback và cache có giới hạn

Fallback cung cấp phương án thay thế khi dependency chính lỗi. Cache có thể giúp duy trì một phần chức năng đọc, nhưng dữ liệu cache có thể stale.

Cần xác định dữ liệu nào có thể dùng stale, tuổi tối đa, có thể dùng stale cho read-only hay cả quyết định ghi, cách invalidation, timestamp và điều kiện quay lại nguồn chính.

Ví dụ, service catalog có thể hiển thị snapshot gần nhất để người dùng tra cứu owner và tài liệu. Nhưng không nên dùng dữ liệu cache cũ để quyết định quyền xóa resource hoặc cấp quyền production nếu membership đã thay đổi.

Fallback sang provider thứ hai chỉ an toàn khi hai provider có contract, identity, data consistency và ownership tương thích. Không nên tự động gửi cùng một lệnh tạo resource tới provider khác chỉ vì provider đầu timeout; có thể tạo hai resource ở hai nơi hoặc vi phạm policy residency.

## 14. Cô lập tích hợp bằng adapter và workflow riêng

Mỗi provider nên được truy cập qua adapter có contract rõ ràng. Adapter chuẩn hóa lỗi, timeout, retry, idempotency và trạng thái operation. Workflow không nên biết quá nhiều chi tiết riêng của provider, nhưng cũng không nên che giấu các khác biệt quan trọng.

Một adapter nên cung cấp operation/resource types được hỗ trợ, timeout và retry policy, error classification, idempotency hoặc reconciliation, rate limit/quota metadata, health status, provider request ID, cách query trạng thái, cancel hoặc compensate nếu được hỗ trợ.

Không nên dùng một client HTTP hoặc connection pool chung cho mọi provider nếu một provider lỗi có thể chiếm hết pool. Có thể tách pool, semaphore và breaker theo integration. Credential cũng nên được tách theo provider và scope.

## 15. Xử lý operation bất đồng bộ và trạng thái không chắc chắn

Các thao tác provisioning hoặc deployment thường kéo dài. API nên nhận request, tạo operation record và trả operation ID; worker xử lý sau. Khi dependency lỗi, trạng thái operation phải phản ánh điều gì đã biết và điều gì chưa chắc chắn.

| Trạng thái | Ý nghĩa |
|---|---|
| Accepted | Request hợp lệ và được ghi nhận |
| Queued | Đang chờ worker/capacity |
| Running | Đang thực hiện bước hiện tại |
| WaitingDependency | Dependency tạm thời không khả dụng |
| RetryScheduled | Đã lên lịch thử lại |
| ReconciliationRequired | Không rõ provider đã thực hiện side effect chưa |
| Blocked | Điều kiện policy hoặc dependency chưa đạt |
| PartiallyCompleted | Một số bước đã xong, bước khác chưa |
| Succeeded | Postcondition được xác minh |
| Failed | Không thể tiếp tục theo policy |
| Cancelled | Đã hủy theo semantics được hỗ trợ |

Không nên chuyển operation sang Failed ngay khi một HTTP request timeout nếu provider có thể đã tạo resource. Trạng thái ReconciliationRequired cho phép worker tra cứu resource và xác định kết quả.

Khi dependency phục hồi, workflow tiếp tục từ checkpoint an toàn thay vì chạy lại toàn bộ từ đầu. Những bước đã hoàn tất cần idempotency hoặc được đánh dấu để không lặp side effect.

## 16. Phục hồi mà không tạo đợt quá tải mới

Khi provider phục hồi, nhiều worker có thể cùng mở retry hoặc breaker chuyển half-open đồng loạt. Điều này tạo recovery storm.

Cần stagger thời điểm probe và retry, giới hạn số request half-open, tăng concurrency từ từ, drain backlog theo rate limit, ưu tiên operation theo deadline và criticality, giữ retry budget sau khi provider vừa phục hồi, theo dõi latency/429/5xx/queue lag và chỉ mở rộng worker khi dependency còn capacity.

Circuit breaker không nên chuyển tất cả instance về closed cùng một thời điểm. Có thể dùng jitter cho cooldown và probe để phân tán tải.

## 17. Công bằng giữa tenant khi dùng chung provider

Một provider có thể được nhiều team sử dụng. Nếu một tenant tạo quá nhiều request hoặc retry, các tenant khác có thể bị ảnh hưởng dù họ không gây ra sự cố.

Nền tảng nên áp dụng quota và concurrency limit theo tenant, weighted fair queue, reserved capacity cho operation quan trọng, per-tenant retry budget, isolation cho workload có mức rủi ro khác nhau và visibility về quota consumption.

Khi provider áp quota theo account dùng chung, cần phân bổ quota nội bộ trước khi provider trả 429. Nếu provider quota thay đổi, limiter cần cập nhật hoặc giảm tải theo response. Không nên để một tenant chiếm hết rate limit chỉ vì họ gửi request sớm hơn.

## 18. Health check và dependency health

Health check cần phản ánh trạng thái phù hợp với mục đích sử dụng. Một API có thể vẫn phục vụ read-only dù provider cấp phát lỗi; nếu readiness phụ thuộc tất cả integration, toàn bộ API có thể bị loại khỏi load balancer không cần thiết.

Nên phân biệt:

- **Liveness:** process có còn hoạt động và cần restart không.
- **Readiness:** instance có thể nhận loại request được phục vụ không.
- **Dependency health:** từng integration có đang hoạt động không.
- **Capability health:** chức năng cụ thể của IDP có degraded hay không.
- **Synthetic check:** hành trình mẫu từ portal tới provider có hoạt động không.

Không nên đưa mọi dependency vào readiness tổng thể. Một dependency tùy chọn bị lỗi không nên làm API read-only ngừng nhận traffic. Thay vào đó, health endpoint có thể trả trạng thái từng capability để routing và portal quyết định hành vi phù hợp.

## 19. Quan sát failure containment

Cần có telemetry để biết cơ chế bảo vệ đang hoạt động hay chính nó đang gây ra vấn đề.

Các tín hiệu nên theo dõi:

- Dependency request rate, latency và error rate.
- Timeout count theo provider và operation.
- Circuit breaker state và transition.
- Retry count, retry budget usage và exhausted budget.
- Bulkhead active/rejected/waiting tasks.
- Connection pool utilization.
- Rate limit response và quota remaining.
- Queue depth, oldest message age và consumer lag.
- Dead-letter count và reconciliation backlog.
- Operation state theo dependency.
- Cache age và stale response count.
- Fallback activation và degraded capability.
- Worker saturation, CPU, memory và restart.

Các metric nên gắn service identity, provider, operation type, environment và region. Tránh đưa request ID hoặc resource ID có cardinality cao vào metric label; những định danh này phù hợp hơn với log và trace.

Khi một operation bị chậm, trace có thể cho thấy thời gian chờ provider; metric cho thấy breaker mở và retry tăng; log cung cấp provider request ID và lỗi cụ thể. Cả ba cần được liên kết qua trace ID, operation ID và provider correlation ID. Không ghi credential hoặc payload nhạy cảm trong log.

## 20. Định nghĩa SLO cho dependency và capability

SLO nên được xác định ở cả cấp platform capability và dependency. Một provider có thể có SLA riêng, nhưng IDP cần đo trải nghiệm thực tế của người dùng.

Ví dụ SLI:

- Tỷ lệ request catalog read thành công.
- Tỷ lệ operation được tiếp nhận hợp lệ.
- Tỷ lệ provisioning hoàn tất trong thời gian mục tiêu.
- Tỷ lệ operation bị chặn do dependency unavailable.
- Thời gian queue chờ trước khi worker bắt đầu.
- Tỷ lệ operation cần reconciliation.
- Tỷ lệ lỗi do platform so với provider.
- Thời gian phục hồi capability sau dependency outage.

Không nên đánh giá toàn bộ IDP bằng availability của provider. Nếu Git provider lỗi nhưng catalog và deployment vẫn hoạt động, cần đo riêng các capability. SLO theo capability giúp xác định phạm vi ảnh hưởng và ưu tiên cải thiện.

Error budget có thể dùng để điều chỉnh tốc độ phát hành thay đổi platform hoặc mức chấp nhận rủi ro. Khi capability vượt ngưỡng lỗi, đội nền tảng có thể ưu tiên reliability work thay vì thêm tính năng mới.

## 21. Kiểm thử khả năng cô lập lỗi

Failure containment cần được kiểm tra có chủ đích. Unit test của circuit breaker hoặc retry policy không đủ để chứng minh toàn bộ hệ thống chịu được provider outage.

Các loại kiểm thử:

- **Fault injection:** tạo timeout, connection reset, 429, 5xx và response chậm.
- **Dependency outage simulation:** làm một provider unavailable trong môi trường kiểm thử.
- **Latency injection:** tăng latency để quan sát pool và queue.
- **Quota exhaustion:** mô phỏng provider rate limit.
- **Queue saturation:** tăng backlog hoặc dừng consumer.
- **Partial failure:** provider nhận request nhưng response bị mất.
- **Recovery test:** phục hồi provider và kiểm tra ramp-up.
- **Noisy neighbor test:** một tenant tạo tải lớn trong khi tenant khác chạy operation.
- **Failover test:** chuyển provider/region nếu kiến trúc hỗ trợ.
- **Chaos experiment:** ngắt một dependency trong phạm vi được phê duyệt để kiểm tra blast radius.

Mỗi test cần có hypothesis, blast radius, guardrail, abort condition, owner và kết quả mong đợi. Không nên thử nghiệm trực tiếp trên production nếu chưa có kiểm soát, phê duyệt và kế hoạch dừng.

Một test có thể xác nhận API trả response trong deadline, worker pool không bị cạn, circuit breaker mở đúng điều kiện, retry nằm trong budget, queue không tăng vô hạn, operation không tạo resource trùng, capability không liên quan vẫn hoạt động, portal hiển thị degraded rõ ràng và provider phục hồi không gây recovery storm.

## 22. Quy trình ứng phó khi provider ngừng hoạt động

Khi dependency outage được xác nhận, đội vận hành cần xử lý theo một quy trình rõ ràng:

1. Xác định provider, region, API hoặc operation đang lỗi.
2. Xác định capability và tenant bị ảnh hưởng.
3. Kích hoạt incident hoặc trạng thái degraded phù hợp.
4. Giảm concurrency, mở circuit breaker hoặc áp rate limit.
5. Dừng retry không an toàn và phân loại operation đang chạy.
6. Bảo toàn operation state và provider correlation ID.
7. Thông báo người dùng về chức năng bị ảnh hưởng và cách tiếp tục.
8. Giữ các capability không liên quan hoạt động.
9. Theo dõi provider status và điều kiện phục hồi.
10. Probe có giới hạn khi provider hồi phục.
11. Drain backlog theo tốc độ an toàn.
12. Reconcile operation chưa rõ kết quả.
13. Xác minh postcondition và đóng incident.
14. Ghi lại nguyên nhân, phạm vi và cải tiến cần thiết.

Không nên thông báo toàn bộ IDP unavailable nếu chỉ một capability bị ảnh hưởng. Status page và portal nên chỉ rõ chức năng nào đang degraded, thao tác nào bị trì hoãn và dữ liệu nào vẫn có thể truy cập.

## 23. Ví dụ: cloud provider API bị throttling khi cấp môi trường

Giả sử workflow tạo môi trường gọi cloud provider để tạo network, compute và storage. Provider bắt đầu trả 429 và 503 trong một region.

Thiết kế có failure containment:

1. Adapter phân loại 429 là throttling và đọc Retry-After nếu có.
2. Rate limiter giảm tốc các request mới tới provider/region.
3. Circuit breaker mở khi timeout/5xx vượt ngưỡng, probe bị giới hạn.
4. Provisioning worker pool riêng cho provider không chiếm worker xử lý catalog hoặc secret rotation.
5. API vẫn tiếp nhận hoặc từ chối request mới theo queue capacity và policy.
6. Operation đã được nhận chuyển sang WaitingDependency hoặc RetryScheduled.
7. Mỗi bước create resource có operation ID và idempotency/reconciliation.
8. Portal hiển thị trạng thái degraded cùng thời điểm cập nhật.
9. Khi provider phục hồi, worker ramp-up theo concurrency cap.
10. Workflow truy vấn trạng thái resource trước khi retry bước timeout.
11. Operation hoàn tất và xác minh postcondition.
12. Dashboard ghi lại outage duration, queue delay, retry và số operation cần reconcile.

Trong thời gian đó, người dùng vẫn có thể xem service catalog, đọc runbook và theo dõi workload đang chạy nếu các dependency tương ứng khỏe. Nền tảng không tạo lại resource mù quáng chỉ vì response đầu tiên bị timeout.

## 24. Những sai lầm cần tránh

- **Không đặt timeout:** request giữ worker và connection vô thời hạn.
- **Retry mọi lỗi:** lỗi vĩnh viễn hoặc authorization không thể tự hết.
- **Retry vô hạn hoặc đồng loạt:** tạo retry storm và làm provider khó phục hồi.
- **Không dùng idempotency:** timeout có thể dẫn tới tạo resource trùng.
- **Dùng pool chung cho mọi integration:** một provider lỗi có thể chiếm toàn bộ capacity.
- **Không có backpressure:** queue và storage tăng không giới hạn.
- **Mở circuit breaker quá rộng:** một endpoint lỗi chặn cả provider khỏe.
- **Đóng breaker đồng loạt:** recovery storm khi provider vừa phục hồi.
- **Fallback bằng cache stale cho quyết định nhạy cảm:** có thể dùng quyền hoặc trạng thái resource cũ.
- **Failover provider mà không kiểm tra consistency:** có thể tạo resource trùng hoặc vi phạm policy.
- **Đưa mọi dependency vào readiness:** lỗi của integration tùy chọn làm toàn bộ API bị loại.
- **Coi client timeout là operation đã hủy:** worker có thể vẫn thực hiện side effect.
- **Không phân biệt degraded và failed:** portal báo sai trạng thái và người dùng retry không cần thiết.
- **Không đo queue age và reconciliation backlog:** sự cố có thể tiếp tục sau khi provider đã hồi phục.
- **Không kiểm thử recovery:** hệ thống có thể chịu được outage nhưng sụp khi backlog được giải phóng.

## 25. Tiêu chí của một IDP có failure containment đáng tin cậy

Một nền tảng có khả năng giới hạn lỗi lan truyền thường đáp ứng các tiêu chí sau:

- Dependency graph và failure domain được xác định, có owner và trạng thái cập nhật.
- Capability được phân loại theo mức phụ thuộc và hành vi degraded.
- Mọi lời gọi mạng có timeout và deadline phù hợp.
- Circuit breaker có phạm vi, ngưỡng, half-open probe và fallback rõ.
- Retry có giới hạn, backoff, jitter, budget và điều kiện lỗi được phép.
- Side effect có idempotency và reconciliation khi kết quả không chắc chắn.
- Bulkhead cô lập worker, connection pool, queue và tenant.
- Rate limit/quota bảo vệ provider và phân bổ công bằng.
- Backpressure ngăn queue và tài nguyên tăng vô hạn.
- Graceful degradation giữ read-only và capability không liên quan hoạt động.
- Cache stale chỉ được dùng trong phạm vi an toàn, có timestamp.
- Provider adapter chuẩn hóa lỗi, quota, timeout và operation state.
- Workflow bất đồng bộ có checkpoint, pause/resume và trạng thái rõ.
- Recovery ramp-up có giới hạn, không tạo retry storm.
- Health check tách liveness, readiness và dependency health.
- Observability theo dõi breaker, retry, queue, fallback và reconciliation.
- SLO được xác định theo capability và trải nghiệm người dùng.
- Fault injection và chaos test có guardrail, owner và abort condition.
- Incident runbook mô tả containment, communication và recovery.

Khi IDP giới hạn lỗi tại đúng ranh giới, sự cố của một tích hợp hoặc nhà cung cấp không nhất thiết làm toàn bộ nền tảng ngừng hoạt động. Người dùng vẫn có thể truy cập những capability còn khỏe; operation phụ thuộc được giữ ở trạng thái có thể theo dõi và tiếp tục; worker và queue không bị chiếm vô hạn; khi provider phục hồi, hệ thống xử lý backlog và đối chiếu kết quả theo tốc độ an toàn. Điều đó giúp nền tảng duy trì độ tin cậy ngay cả khi các dependency bên ngoài không thể luôn sẵn sàng.

