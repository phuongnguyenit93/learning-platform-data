# Đánh giá điểm lỗi tập trung và phạm vi ảnh hưởng của nền tảng

## 1. Vì sao độ tin cậy của IDP không thể chỉ đo bằng uptime portal?

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ cho phép lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua **golden paths**. Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, nền tảng kết nối service catalog, template, self-service API, policy, operation store, workflow engine, CI/CD, IaC, GitOps, Kubernetes, cloud provider và hệ thống danh tính.

Các thành phần này chia sẻ một số nguồn lực: một database cho operation, một queue, một cụm worker, một identity provider, một secret manager, một đường mạng hoặc một tài khoản cloud. Nếu nguồn lực dùng chung gặp sự cố, hàng chục đội phát triển có thể không tạo được môi trường hoặc triển khai, dù ứng dụng nghiệp vụ của họ vẫn đang phục vụ traffic.

Vì vậy, câu hỏi kiến trúc không chỉ là **“IDP có high availability không?”**, mà còn là:

- **Điểm lỗi tập trung (single point of failure, SPOF)** nằm ở đâu?
- Một lỗi có thể ảnh hưởng đến bao nhiêu **team, môi trường, account, cluster và golden path**?
- Sự cố của một thành phần có lan sang thành phần khác qua retry, queue, quyền hoặc dữ liệu dùng chung không?
- Khi control plane của IDP ngừng hoạt động, **application runtime** có còn chạy không?
- Những chức năng nào có thể giảm chất lượng có kiểm soát (*graceful degradation*) và chức năng nào phải dừng an toàn?
- Có thể khôi phục trong **RTO** mong muốn mà không mất quá **RPO** chấp nhận được không?
- Developer có biết chính xác thao tác bị chậm, đã có side effect hay cần hỗ trợ không?

Một IDP có portal và API chạy trên ba replica vẫn có thể có SPOF nếu mọi request cần một database đơn lẻ, một cluster DNS nội bộ, một service account hết hạn cùng lúc hoặc một policy service không có phương án phục hồi. Ngược lại, một thành phần triển khai tập trung **không nhất thiết là SPOF** nếu đã có dự phòng thật sự, khả năng failover được kiểm chứng và phạm vi lỗi được giới hạn.

**Mục tiêu bài học:** xây dựng bản đồ dependency, đánh giá điểm lỗi và đường lan truyền, đo **blast radius**, chọn chiến lược cô lập/phục hồi thích hợp, và thiết kế một IDP vẫn có thể đưa ra trạng thái trung thực cho developer khi một phần hạ tầng gặp sự cố.

## 2. Từ vựng cốt lõi: SPOF, failure domain và blast radius

### 2.1. Single point of failure

**SPOF** là một thành phần hoặc điều kiện mà khi mất chức năng có thể khiến một năng lực quan trọng không còn hoạt động, vì không có đường thay thế hiệu quả trong giới hạn phục hồi được yêu cầu.

Các ví dụ:

- Một operation database không có replica hoặc restore được kiểm chứng.
- Một queue broker đơn lẻ chứa mọi provisioning job.
- Một credential dùng chung cho mọi worker, bị thu hồi là tất cả provider calls thất bại.
- Một DNS resolver dùng chung làm mọi adapter không tìm được endpoint.
- Một pipeline shared library được cập nhật không tương thích khiến mọi golden path mới fail.
- Một administrator/phương án phê duyệt duy nhất làm mọi production deployment chờ vô hạn.

SPOF có thể thuộc **hạ tầng, phần mềm, cấu hình, quy trình vận hành hoặc tổ chức con người**. Thêm replica không xóa được SPOF nếu replicas phụ thuộc cùng database, cùng region, cùng IAM policy hoặc cùng thao tác deploy gây lỗi hàng loạt.

### 2.2. Failure domain

**Failure domain** là nhóm thành phần có thể cùng hỏng do một nguyên nhân chung: node, availability zone, region, VPC, cluster, cloud account, Git organization, tenant, credential, schema database hoặc đội vận hành. Hai thành phần nằm trên máy chủ khác nhau nhưng cùng dùng một secrets backend vẫn có failure domain chung.

Khi thiết kế HA, cần hỏi **“các bản sao có độc lập trước nguyên nhân lỗi mà ta đang muốn chịu được không?”**, thay vì chỉ đếm số instance.

### 2.3. Blast radius

**Blast radius** là phạm vi tác động khi một thành phần hoặc thay đổi thất bại. Với IDP, có thể đo theo:

- Số developer/team không thể hoàn thành self-service action.
- Số golden paths bị ảnh hưởng.
- Số operation đang chạy bị chậm, lỗi hoặc cần khôi phục.
- Số môi trường production/staging/dev bị tác động.
- Số resource, cloud account, project hoặc cluster có thể bị thay đổi sai.
- Thời gian phục hồi và tác động tới tiến độ phát hành.
- Khả năng ứng dụng nghiệp vụ đang chạy bị ảnh hưởng trực tiếp.

Một lỗi chỉ làm chậm trang tìm kiếm catalog có blast radius khác hẳn lỗi làm xóa nhầm tài nguyên production. **Số đối tượng ảnh hưởng, mức độ nghiêm trọng và thời gian** đều quan trọng.

### 2.4. Đừng nhầm SPOF với tải cao

Một thành phần có tải cao có thể là **bottleneck** mà chưa chắc là SPOF; một thành phần rất ít truy cập lại có thể là SPOF nếu nó dùng để phục hồi toàn hệ. Ví dụ backup encryption key hoặc khóa IAM để restore có thể ít được dùng nhưng là dependency sống còn khi disaster recovery.

**Availability**, **capacity**, **security isolation** và **recoverability** cần được đánh giá song song.

## 3. Đặt ranh giới hệ thống: control plane và application runtime

Đánh giá blast radius phải bắt đầu bằng việc xác định ranh giới điều khiển và thực thi.

~~~mermaid
flowchart TD
    Dev["Developer / CLI"] --> Portal["IDP portal"]
    Portal --> API["Self-service API + policy"]
    API --> Op["Operation store"]
    API --> Catalog["Service catalog"]
    Op --> Queue["Workflow queue"]
    Queue --> Workers["Provisioning workers"]
    Workers --> CI["Git / CI-CD / IaC / GitOps"]
    Workers --> Cloud["Cloud / Kubernetes management APIs"]
    CI --> Targets["Desired configuration / resources"]
    Cloud --> Targets
    subgraph Runtime["Application data plane / runtime"]
        Ingress["Customer ingress"] --> Apps["Application workloads"]
        Apps --> DB["Application databases"]
    end
    Targets -. "Tạo / cập nhật / đối soát" .-> Apps
    Targets -. "Cấp tài nguyên" .-> DB
    IAM["Identity provider / secret manager"] --> API
    IAM --> Workers
    Shared["Shared network / DNS / certificates"] --> API
    Shared --> Workers
~~~

Sơ đồ chỉ thể hiện phụ thuộc logic. **Đường phục vụ request khách hàng** thông thường đi qua ingress, ứng dụng và database của chúng; không phải truy cập IDP portal/operation store ở mỗi request.

Điều này dẫn tới một yêu cầu kiến trúc quan trọng:

> **Một sự cố self-service control plane không nên tự động kéo theo sự cố runtime của mọi ứng dụng đã triển khai.**

Ví dụ operation database của IDP mất kết nối có thể làm việc tạo dịch vụ, cấp database mới hoặc deploy bị dừng. Nếu ứng dụng đang chạy phụ thuộc runtime secrets, database và ingress riêng, nó vẫn có thể phục vụ. Tuy nhiên, nếu IDP dùng **cùng secret manager, DNS, cluster control plane, certificate authority hoặc cloud account policy** với runtime, một sự cố chung có thể ảnh hưởng cả hai.

### 3.1. Ma trận tác động control plane so với runtime

| Thành phần gặp lỗi | Tạo service mới | Thay đổi/deploy | Ứng dụng đã chạy | Nhận xét |
| --- | --- | --- | --- | --- |
| Portal frontend | Mất UI, CLI/API có thể vẫn dùng | Qua UI bị ảnh hưởng | Thường không ảnh hưởng trực tiếp | UX outage, không nhất thiết backend outage |
| Self-service API | Không nhận request mới | Không kích hoạt action mới | Thường vẫn chạy | Workflow đã được nhận có thể tiếp tục nếu độc lập |
| Operation database | Không ghi/truy vấn operation đáng tin | Có thể ngừng/treo | Thường vẫn chạy | Rủi ro mất checkpoint/khôi phục |
| Workflow queue | Job mới không đến worker | Provisioning/deploy bị chậm | Thường vẫn chạy | Cần phân biệt backlog với mất message |
| Git/CI/CD | Tạo repo/build/deploy bị gián đoạn | Release bị kẹt | Image đang chạy thường vẫn hoạt động | Nếu registry cần pull image khi scale có thể ảnh hưởng |
| GitOps controller | Desired state khó hội tụ | Rollout chậm | Workload hiện có có thể tiếp tục; self-healing giảm | Hỏng node về sau có thể làm mức phục hồi suy yếu |
| Shared secrets backend | Có thể lỗi mọi operation | Có thể lỗi deploy | Có thể ảnh hưởng ứng dụng khi đọc/rotate secret | Rủi ro phụ thuộc chung |
| Cluster DNS / mạng dùng chung | Có thể mất giao tiếp provider | Có thể lỗi CD/GitOps | Có thể ảnh hưởng trực tiếp runtime | Blast radius vượt ranh giới IDP |
| Cloud management API | Không cấp tài nguyên mới | Cập nhật bị gián đoạn | Nhiều resource hiện hữu có thể vẫn chạy | Phụ thuộc đặc tính từng dịch vụ provider |
| Policy service | Action nhạy cảm cần dừng | Deploy/approval có thể bị chặn | Không nhất thiết ảnh hưởng traffic | Không nên tự động fail-open |
| Catalog search index | Khó tìm service | Workflow có thể còn chạy | Không ảnh hưởng trực tiếp | Có thể phục vụ stale read có nhãn |

Các dòng trên mang tính **điển hình**, không phải lời hứa tuyệt đối. Một hệ thống riêng có thể tích hợp khác; phải xác minh bằng **dependency graph và fault-injection test** thực tế.

## 4. Vẽ dependency graph trước khi tuyên bố high availability

### 4.1. Liệt kê dependency trực tiếp và bắc cầu

Một self-service API có thể trực tiếp gọi directory, policy, catalog và operation database. Nhưng catalog có thể lại phụ thuộc Git, policy phụ thuộc directory, database cần DNS và storage, còn worker cần queue, secret manager và API provider. Đó là **phụ thuộc bắc cầu**.

Hãy trả lời cho mỗi năng lực:

1. Các request/read/write nào không thể hoàn tất nếu dependency mất?
2. Dependency nào là **bắt buộc tại request time**, dependency nào chỉ cần trong background job?
3. Dependency nào có cache hoặc bản sao có thể chấp nhận để đọc?
4. Dependency nào cùng cloud account, region, cluster hoặc secret store?
5. Khi dependency mất, có đường thay thế an toàn và đã thử nghiệm không?
6. Thời gian phục hồi của dependency có đáp ứng kỳ vọng sản phẩm?
7. Sự cố có tạo side effect không rõ kết quả hoặc mất dữ liệu không?

### 4.2. Bản đồ phụ thuộc theo capability

| Capability IDP | Dependency bắt buộc | Có thể suy giảm có kiểm soát? | Lưu ý |
| --- | --- | --- | --- |
| Tìm service | Read model/search index | Có thể dùng cache/snapshot nếu quyền cho phép | Hiển thị độ mới |
| Xem operation mới tạo | Operation source/read API | Không nên dựa hoàn toàn search projection | Read-your-writes |
| Gửi request tạo database | AuthN/AuthZ, policy, durable operation, quota | Có thể từ chối/chờ khi authority lỗi | Không cấp phát nếu không kiểm chứng được quyền |
| Tạo repository | Git API, identity của adapter | Có thể đưa job vào queue để chờ Git phục hồi | Đảm bảo timeout/retry không tạo trùng |
| Deploy staging | CI artifact, CD/GitOps, target API | Có thể chờ hoặc dừng riêng hành động | Không coi accepted là Ready |
| Quan sát health | Kubernetes/metrics | Có thể hiển thị Unknown/Stale | Không giữ nhãn Healthy vô hạn |
| Production approval | Approval authority, policy, identity | Thường dừng an toàn khi không xác minh được | Có thể có break-glass có audit riêng |
| Dọn preview TTL | Scheduler/controller, state, provider | Có thể trễ có cảnh báo | Quota/cost có thể tăng nếu backlog |

### 4.3. Sơ đồ đường lan truyền lỗi

~~~mermaid
flowchart LR
    DNS["Shared DNS outage"] --> IDPAPI["IDP API cannot resolve services"]
    DNS --> QueueClient["Queue client fails"]
    DNS --> Secret["Secrets access fails"]
    IDPAPI --> Intake["New requests fail"]
    QueueClient --> Backlog["Jobs wait / backlog grows"]
    Secret --> Workers["Workers cannot authenticate"]
    Workers --> Backlog
    Backlog --> Retries["Retries surge after recovery"]
    Retries --> Provider["Provider throttling"]
    Provider --> Long["Submit-to-ready increases"]
    Secret --> Runtime["Runtime may fail if same dependency is shared"]
~~~

Trong ví dụ này, gốc lỗi là DNS nhưng người dùng có thể chỉ thấy “cấp database chậm” hoặc “deploy thất bại”. **Phân tích nguyên nhân gốc cần đi ngược dependency graph**, không dừng ở step đầu tiên phát hiện lỗi.

## 5. Phân tích SPOF theo từng lớp của IDP

### 5.1. Portal và API ingress

Một portal chạy nhiều pod nhưng phụ thuộc **một ingress controller hoặc một certificate** vẫn có thể mất khả năng truy cập. Một reverse proxy dùng chung cho mọi môi trường có thể làm mọi team mất self-service.

Các biện pháp:

- Replica/zone distribution có kiểm soát, health/readiness probes và routing đúng.
- Tách thành phần tĩnh hoặc read-only khỏi luồng tạo resource để giảm áp lực.
- Giới hạn dependency chặn request; không gọi các provider chậm trong handler đồng bộ.
- Có CLI/API path và kịch bản hỗ trợ khi UI không khả dụng, nhưng **không coi việc có CLI là HA** nếu cả hai dùng chung API chết.
- Kiểm tra certificate rotation, DNS/ingress routing và failover thực tế.

### 5.2. Operation store

Operation store chứa **ý định và tiến trình của các thao tác có side effect**. Nếu store lỗi, worker có thể không biết job nào đã chạy, tài nguyên nào đã tạo và có thể retry an toàn hay không.

Cần đánh giá:

- HA database theo failure domain nào: instance, AZ hay region?
- Replication là đồng bộ hay bất đồng bộ; mất dữ liệu tối đa có thể xảy ra?
- Backup có point-in-time recovery không, và **đã thử restore** chưa?
- Schema migration có thể khiến toàn bộ worker/API cùng lỗi không?
- Connection pool hoặc lock contention có khiến DB tưởng như hỏng dù vẫn online?
- Có cách rebuild operation state không nếu provider đã tạo resource nhưng checkpoint mất?
- Secret dùng để restore có nằm trong cùng failure domain với database không?

**Replicated database không bảo đảm RPO bằng không**; phải biết cơ chế commit, failover và những transaction đã xác nhận nhưng chưa tới replica. Với provisioning operation, mất vài giây dữ liệu có thể dẫn tới **duplicate resource hoặc orphan** nếu thiết kế idempotency và resource binding yếu.

### 5.3. Queue và orchestrator

Một queue tập trung có thể làm mọi golden path đứng lại, đặc biệt nếu toàn bộ job được đưa vào cùng một hàng và một nhóm worker dùng chung.

Rủi ro:

- Broker outage hoặc queue không có durability.
- Một job độc hại/poison message gây retry liên tục.
- Một golden path tạo quá nhiều job khiến những action khác không được xử lý.
- Dead-letter queue tăng nhưng không có owner.
- Queue giữ job nhưng worker thiếu quyền do secret rotation.
- Job được giao trùng, hai worker cùng cấp tài nguyên.

Cần queue persistence, visibility timeout/lease, idempotency và checkpoint; phân loại job theo **provider, environment, độ ưu tiên hoặc team** khi có lý do cô lập tải. Tuy nhiên, chỉ tách queue logic trên cùng broker chưa tạo ra failure domain độc lập nếu broker là SPOF.

### 5.4. Identity, policy và quota

Một identity provider tập trung thường là dependency quan trọng cho mọi request mới. Khi hệ danh tính lỗi, có thể cho phép **một số read-only operation sử dụng phiên đăng nhập/token chưa hết hạn và được xác minh** theo policy, nhưng **không tự động cho phép cấp production resource khi không thể kiểm tra quyền hiện tại**.

Policy service, quota ledger và approval service cũng có thể là SPOF cho writes. Phải phân biệt:

- *Fail closed:* từ chối hoặc giữ yêu cầu ở trạng thái chờ khi không chứng minh được quyền/điều kiện an toàn.
- *Fail open:* cho qua dù không đánh giá được policy — có thể không chấp nhận cho action nhạy cảm.
- *Degraded read-only:* vẫn cho tìm service hoặc xem kết quả an toàn, đồng thời chặn side effect mới.
- *Break-glass:* đường khẩn cấp có người được ủy quyền, thời hạn, audit và hậu kiểm; không phải bypass ẩn trong code.

Một quota service với cache chưa được đồng bộ nguyên tử có thể không offline nhưng vẫn **sai về correctness** vì hai operation cùng chiếm suất cuối. **Consistency failure** cũng có thể tạo blast radius tài chính hoặc bảo mật.

### 5.5. Catalog, template và search

Catalog search hỏng thường ảnh hưởng khám phá, không nhất thiết ảnh hưởng hệ chạy. Tuy nhiên, nếu workflow bắt buộc gọi search index để kiểm tra ownership, một lỗi tìm kiếm có thể làm **toàn bộ provisioning bị chặn** hoặc tạo resource trùng.

Cần tách:

- **Authoritative metadata/identity:** dùng cho ownership và hành động nhạy cảm.
- **Search/read projection:** tối ưu UX, có thể rebuild hoặc phục vụ stale có nhãn.
- **Template registry/versioned source:** dùng phiên bản đã pin theo operation; tránh template branch mới thay đổi giữa lúc workflow chạy.

Một template chung hoặc IaC module chung khi bị sửa lỗi có thể làm **hàng loạt golden paths** thất bại, dù API, DB và queue đều khỏe. Đây là **SPOF do thay đổi chung (*change-induced common mode failure*)**.

### 5.6. Provider adapter, CI/CD, IaC và GitOps

Các tích hợp bên dưới có failure domains riêng:

- Một CI runner pool duy nhất có thể chặn build của mọi team.
- Một artifact registry dùng chung có thể khiến scale-out không kéo được image dù pod cũ vẫn chạy.
- Một IaC runner với state/backend khóa chung có thể làm mọi apply chờ.
- Một GitOps controller có cluster-admin trên tất cả môi trường có **blast radius quyền rất lớn** khi lỗi hoặc bị khai thác.
- Một cloud API/account có quota toàn tổ chức khiến staging và production cạnh tranh tài nguyên.
- Một shared network egress/NAT gây kết nối tới nhiều provider cùng thất bại.

Nên dùng **adapter với quyền và timeout riêng**, resource scope tách biệt, backoff, giới hạn concurrency và circuit breaker theo provider. Tuy nhiên, đừng đặt controller mới hoặc worker pool mới khi chưa xác định **failure domain mục tiêu** và chi phí vận hành.

## 6. Phạm vi lỗi vật lý, logic và tổ chức

Một số nguồn lỗi tập trung không nhìn thấy qua sơ đồ pod/VM.

| Failure domain | Ví dụ | Cách giới hạn |
| --- | --- | --- |
| Process/instance | Một worker crash | Replica, restart, checkpoint, retry idempotent |
| Node | Một node mất điện hoặc disk | Scheduling đa node, persistent state đúng |
| Availability zone | AZ outage | Phân tán replicas và dependencies đa AZ |
| Region | Sự cố control plane/network toàn region | Regional recovery hoặc multi-region theo nhu cầu |
| Cluster | Kubernetes API hoặc DNS cluster lỗi | Scope controller và môi trường theo cluster |
| Cloud account/project | IAM deny, quota, billing lock | Account isolation theo environment/team/tier |
| Shared database schema | Migration lỗi, lock hoặc ghi đè | Versioned migration, lock discipline, blast-radius rollout |
| Shared queue/broker | Broker outage hoặc poison message | Durable HA broker, partition/bulkhead theo tải |
| Git organization / registry | Token bị thu hồi, org bị khóa | Credential separation, restore/runbook |
| Credential / CA | Một secret dùng mọi worker hết hạn | Phân quyền/scope, rotation staged, cảnh báo expiry |
| Configuration | Feature flag/policy/module lỗi diện rộng | Canary, version pin, rollback, schema validation |
| Organization / approval | Một người duy nhất có quyền approve/restore | Escalation, ủy quyền, tabletop, runbook |
| Third party | Cloud/SaaS outage hoặc thay API | Provider isolation, retry budget, giới hạn mục tiêu |
| Security | Tài khoản automation bị xâm nhập | Least privilege, segregation of duties, audit |

### 6.1. High availability khác disaster recovery

- **High availability (HA):** tiếp tục hoạt động qua lỗi thường gặp trong một failure domain đã xác định, ví dụ mất một instance hoặc một AZ.
- **Disaster recovery (DR):** khôi phục sau sự cố lớn hoặc mất dữ liệu, thường cần restore/failover có quy trình.
- **Fault tolerance:** tiếp tục cung cấp hành vi theo hợp đồng dù một số lỗi xảy ra, phụ thuộc thiết kế cụ thể.
- **Graceful degradation:** giảm chức năng một cách minh bạch và an toàn, không nhất thiết giữ mọi action hoạt động.

Triển khai ba replica trong một region không có nghĩa chịu được mất region. Chạy hai region không bảo đảm khôi phục nếu cả hai dùng **cùng global IAM policy, cùng deploy pipeline, cùng encryption key hoặc cùng sai cấu hình**.

### 6.2. Common-mode failure

Một **common-mode failure** xảy ra khi nhiều thành phần cùng lỗi vì chung nguyên nhân. Ví dụ:

- Cùng phiên bản SDK sai được rollout vào mọi adapter.
- Cùng policy release làm staging và production bị từ chối.
- Cùng registry bị xóa image, ảnh hưởng nhiều cluster.
- Cùng token rotation hết hạn trên mọi worker.
- Cùng cloud quota ở account mẹ hoặc cùng DNS provider.
- Cùng admin script có quyền xóa tài nguyên nhiều môi trường.

**Nhiều bản sao vật lý không cứu được lỗi logic triển khai đồng thời.** Cần version pinning, canary rollout, pause/rollback và separation of duties.

## 7. Đo blast radius bằng bản đồ ảnh hưởng

Một bản đồ ảnh hưởng thực tế phải liên kết **dependency → capability → đối tượng chịu ảnh hưởng → mức nghiêm trọng**.

Ví dụ trong một IDP có 20 team, hai môi trường và ba golden paths:

| Dependency mất | Capability bị ảnh hưởng | Đối tượng chịu ảnh hưởng | Có thể tiếp tục gì? | Ưu tiên |
| --- | --- | --- | --- | --- |
| Search index | Tìm service, tag filtering | Tất cả team khi khám phá | Operation hiện hữu và runtime có thể còn | Trung bình nếu có fallback |
| Operation DB | Nhận/theo dõi provisioning | Tất cả thao tác write phụ thuộc store | Read-only catalog, runtime độc lập | Cao |
| Queue cho staging | Tạo/staging deploy | Nhóm dùng staging | Production runtime, action read-only | Theo SLA staging |
| Shared CI runner | Build/test mới | Mọi team dùng pool | Artifact đã build, ứng dụng đang chạy | Cao theo release nhu cầu |
| GitOps controller production | Rollout, drift correction prod | Các service do controller quản lý | Workload có thể tiếp tục trước mắt | Cao; nguy cơ tăng theo thời gian |
| Quota ledger | Cấp resource có quota | Các team yêu cầu resource | Read-only và task không cần quota | Cao cho action write |
| Cloud account production | Provision/config runtime prod | Các workload/resource trong account | Staging account riêng nếu có | Rất cao |
| Secret manager chung cho runtime | Secret fetch/rotation | Runtime và IDP cùng phụ thuộc | Không thể giả định ứng dụng còn hoạt động | Rất cao |

**Đừng chỉ đếm số service.** Một dependency ảnh hưởng hai service thanh toán production có thể nghiêm trọng hơn một dependency ảnh hưởng mười dịch vụ thử nghiệm.

### 7.1. Cách lượng hóa định tính

Một cách lập **risk register** là chấm ba yếu tố theo thang 1–5:

- **Likelihood (L):** xác suất/khả năng gặp lỗi theo hiểu biết và dữ liệu.
- **Impact (I):** mức độ ảnh hưởng đến developer, production, dữ liệu, bảo mật và chi phí.
- **Detectability (D):** khó phát hiện trước khi gây tác hại (1 dễ phát hiện, 5 khó phát hiện).

Có thể dùng chỉ số sàng lọc:

**RPN = L × I × D**

Ví dụ: L=3, I=5, D=4 cho RPN=60. Đây là **chỉ số thứ tự tương đối để ưu tiên phân tích**, không phải xác suất rủi ro thật, không đủ để so sánh tuyệt đối giữa các tổ chức. Với rủi ro an toàn dữ liệu hoặc tác động production nghiêm trọng, **mức Impact cao có thể cần xử lý dù L thấp**.

### 7.2. Thêm các yếu tố khiến blast radius thay đổi

- **Reachability:** đường nào thực sự có thể gọi dependency đó?
- **Privilege:** nếu thành phần bị lỗi hoặc bị xâm nhập, nó có quyền sửa bao nhiêu resource?
- **Coupling:** các thành phần còn lại có cần dependency này đồng bộ không?
- **Propagation:** retry, queue backlog, cache stampede, resource contention có khuếch đại không?
- **Duration:** có thể phục hồi nhanh, hay cần restore/migration thủ công?
- **Observability:** phát hiện được lỗi trước khi developer bị ảnh hưởng không?
- **Reversibility:** có thể khôi phục trạng thái cũ không, hay đã mất dữ liệu/side effect?

Một blast radius map nên được cập nhật khi thêm cloud account, golden path, template hoặc phụ thuộc mới; không chỉ làm một lần khi khởi tạo IDP.

## 8. Phương pháp FMEA cho một golden path

**Failure Mode and Effects Analysis (FMEA)** là cách phân tích có cấu trúc: lấy từng bước trong luồng, giả định nó thất bại, xác định tác động, bằng chứng, cách phát hiện và phương án giảm thiểu.

### 8.1. Quy trình thực hiện

1. Chọn một **user journey**: tạo service, deploy production, cấp PostgreSQL hoặc xóa preview.
2. Vẽ dependency graph và ghi rõ step nào có side effect.
3. Liệt kê failure modes: unavailable, timeout, partial success, stale data, permission denied, duplicate message, corrupt state, misconfiguration.
4. Đánh giá mức ảnh hưởng theo scope team/environment, tài nguyên và thời gian.
5. Ghi **biện pháp hiện có** và khoảng trống.
6. Chấm mức ưu tiên và chọn mitigation có thể kiểm chứng.
7. Xác định test/chaos drill để chứng minh mitigation.
8. Ghi owner và trạng thái hành động giảm rủi ro, theo dõi định kỳ.

### 8.2. FMEA minh họa cho tạo database staging

| Thành phần / bước | Failure mode | Hậu quả | Phát hiện | Cô lập / phục hồi |
| --- | --- | --- | --- | --- |
| Identity directory | Không trả membership | Không thể xác minh người yêu cầu | Auth timeout, directory health | Không cấp phát khi không đủ bằng chứng quyền; read-only có kiểm soát |
| Quota ledger | Hai reservation cùng thành công sai | Vượt quota, tăng chi phí | Đối soát quota, concurrency test | Reservation nguyên tử, consistency constraint |
| Operation DB | Không commit operation | Mất khả năng theo dõi/retry | Write errors, DB SLO | Trả lỗi trước side effect; HA/restore |
| Outbox/queue | Event không tới worker | Operation PENDING quá lâu | Queue age, pending age | Outbox dispatcher, dead-letter và replay |
| Cloud API | Timeout sau create | Không biết đã tạo DB chưa | Remote job lookup, unknown outcome | Idempotency token, observe-before-create |
| Provider quota | 429/limit exceeded | Backlog và retry storm | 429 rate, provider quota | Backoff, per-provider limiter, capacity forecast |
| Secret manager | Không cấp runtime secret | DB có nhưng app không kết nối | Secret binding status | Retry độc lập, không xóa DB bừa |
| Catalog importer | Không thấy resource mới | Developer nghĩ action thất bại | Index lag, missing entity | Status từ operation, replay projection |
| Cleanup worker | Không dọn DB khi thất bại | Orphan và chi phí | Orphan inventory, cleanup lag | Retry có kiểm soát, runbook, owner |

Bảng không chỉ nói “có lỗi”; nó nói rõ **đường ảnh hưởng** và **điều kiện chặn tác hại**. Ví dụ provider timeout chưa đủ để retry create; phải xác minh trước, nếu không mitigation lại tạo rủi ro mới.

## 9. Cô lập bằng cell, tenant, môi trường và account

Một kỹ thuật giới hạn blast radius là **phân ô (cell-based architecture)**: chia worker, queue, storage hoặc account theo những nhóm có thể hoạt động tương đối độc lập.

~~~mermaid
flowchart TB
    UX["Developer portal / API routing"] --> C1["Cell A: staging teams"]
    UX --> C2["Cell B: production services"]
    UX --> C3["Cell C: sandbox / preview"]
    C1 --> Q1["Queue + workers A"]
    Q1 --> Acc1["Staging account / cluster"]
    C2 --> Q2["Queue + workers B"]
    Q2 --> Acc2["Production account / cluster"]
    C3 --> Q3["Queue + workers C"]
    Q3 --> Acc3["Sandbox account / cluster"]
    Shared["Shared identity / catalog / policy"] --> UX
    Shared -. "Rủi ro dependency chung" .-> C1
    Shared -. "Rủi ro dependency chung" .-> C2
    Shared -. "Rủi ro dependency chung" .-> C3
~~~

Sơ đồ nhấn mạnh hai điều:

- **Cell isolation** có thể giúp một job flood ở sandbox không chiếm worker/queue của production, và credential staging không có quyền production.
- **Các dependency chung** như identity, policy hoặc API routing vẫn có thể là common-mode SPOF. Cell isolation không giải quyết mọi lỗi nếu lớp điều khiển phía trên vẫn dùng chung.

### 9.1. Các chiều phân vùng thường dùng

| Chiều | Khi có ích | Cái giá phải trả |
| --- | --- | --- |
| Dev/staging/production | Giới hạn quyền và rủi ro của thử nghiệm so với production | Nhiều policy, account và pipeline cần quản lý |
| Team/tenant | Ngăn noisy neighbor, phân quyền và quota | Tăng số lượng phân vùng, phức tạp vận hành |
| Cloud account/project | Cô lập IAM, billing, quota và tài nguyên | Quản trị account, network peering, governance |
| Provider | Một cloud bị rate limit không chặn cloud khác | Thêm adapters và capacity planning |
| Region | Khả năng chịu lỗi vị trí và data residency | Chi phí replication, latency, consistency |
| Golden-path class | Job ngắn không bị job provisioning dài chiếm worker | Cần route và điều phối ưu tiên |
| Security tier | Production-sensitive action tách khỏi sandbox | Phức tạp approval, audit và on-call |

### 9.2. Tách pool chưa đủ nếu chung dữ liệu nền

Ví dụ có ba worker pools nhưng chung một DB operation với max connections thấp. Khi preview tạo nhiều job, cả ba pool có thể hết connection. Cần kiểm tra **dependency budgets**: connection quotas, queue partitions, pool limits, provider request rate và lock contention. Cô lập phải được đo bằng test, không chỉ bằng tên namespace.

## 10. Ngăn lan truyền lỗi qua timeout, retry và backpressure

Một dependency lỗi nhỏ có thể biến thành outage toàn nền tảng do **retry storm**:

1. Cloud provider tăng latency.
2. Workers giữ kết nối lâu hơn, queue backlog tăng.
3. Mỗi step timeout và retry cùng lúc.
4. Provider bị gọi nhiều hơn, trả 429.
5. Queue age tiếp tục tăng; những golden paths không liên quan bị chậm.
6. Khi cloud hồi phục, hàng nghìn retry đồng loạt gây quá tải lần nữa.

### 10.1. Cơ chế chống khuếch đại

- **Per-attempt timeout:** hạn chế thời gian một lần gọi.
- **Deadline/retry budget:** giới hạn tổng thời gian hoặc số lần, không retry vô hạn.
- **Exponential backoff có jitter:** tránh synchronized retry.
- **Rate limiting theo provider/account:** không để một tenant chiếm hết quota.
- **Bulkhead:** giới hạn worker/connections cho từng dependency hoặc loại job.
- **Circuit breaker:** tạm ngừng gọi dependency liên tục lỗi, có half-open probe cẩn thận.
- **Backpressure:** từ chối/giãn nhận job khi queue quá tải, trả trạng thái trung thực cho developer.
- **Queue prioritization:** bảo đảm hoạt động khẩn cấp không bị nghẽn vì job thử nghiệm, theo quy tắc đã duyệt.
- **Dead-letter/needs-attention:** chuyển job có lỗi không khôi phục sang tuyến xử lý rõ owner.

### 10.2. Retry phải phù hợp loại side effect

| Hành động | Có thể retry ngay? | Điều kiện an toàn |
| --- | --- | --- |
| Đọc catalog metadata | Thường có | Giới hạn thời gian/tải, có cache khi phù hợp |
| Đọc cloud resource status | Có với backoff | Phân biệt 404 transient và not found thật |
| Gửi create database | Không nếu kết quả trước chưa rõ | Idempotency token, logical ID, remote lookup |
| Gửi delete database | Rất thận trọng | Ownership, retention, state và chính sách xóa |
| Ghi operation DB | Có thể retry transaction | Unique key, idempotency và concurrency |
| Publish event | Có thể phát lặp | Outbox/inbox, dedup consumer |
| Áp GitOps desired spec | Có thể reconcile | Field ownership và stable revision |
| Gửi thông báo | Có thể retry | Dedup để tránh spam/nhầm trạng thái |

**Timeout không có nghĩa provider chưa làm gì.** Sau lỗi mạng, quan sát tài nguyên và checkpoint trước khi thực hiện lệnh có side effect lần nữa.

### 10.3. Sơ đồ lan truyền và cô lập

~~~mermaid
flowchart LR
    A["Cloud provider degraded"] --> B["Timeouts"]
    B --> C["Retries"]
    C --> D["Provider throttling"]
    D --> B
    B --> E["Shared worker exhaustion"]
    E --> F["All golden paths delayed"]
    Guard["Per-provider bulkhead"] -. "Hạn chế" .-> E
    Limit["Backoff + retry budget"] -. "Giảm" .-> C
    Status["Queue age + circuit-open alert"] -. "Phát hiện" .-> F
~~~

Không nên **xây mọi cơ chế đồng thời mà không đo**; ví dụ circuit breaker mở ở API read-only khác với circuit breaker khi workflow có side effect chưa rõ. Mỗi cơ chế cần contract vận hành và test riêng.

## 11. Graceful degradation: giữ sản phẩm hữu ích và an toàn

Khi một dependency hỏng, IDP không nhất thiết phải trả 500 cho tất cả chức năng. Nhưng khả năng suy giảm phải phù hợp với rủi ro và phải được truyền đạt rõ.

| Dependency gặp sự cố | Có thể cho phép | Phải tránh |
| --- | --- | --- |
| Search index | Xem snapshot/cached service list kèm thời điểm | Dùng snapshot stale để cấp quyền xóa production |
| Catalog importer | Xem operation/repo links đã có; đánh dấu đang đồng bộ | Tạo lại tài nguyên vì catalog chưa thấy |
| CI/CD | Xem service status và tài liệu; queue release có giới hạn | Báo build/deploy đã hoàn tất khi mới nhận job |
| Cloud provider | Cho xem operation hiện tại, giữ job chờ an toàn | Retry create mù quáng hoặc fallback trái region policy |
| Observability | Báo Unknown/Stale cho health | Duy trì badge Healthy vô hạn |
| Identity provider | Một số phiên/token đã xác minh có thể dùng cho read theo policy | Cấp quyền nhạy cảm khi membership không kiểm chứng |
| Policy/quota authority | Read-only với dữ liệu đã được phép; action write chờ | Fail-open âm thầm cho production |
| Operation store | Catalog read-only nếu độc lập; thông báo outage write | Trả 202 khi chưa commit được operation |
| Queue | Tiếp nhận job **chỉ nếu** có durable outbox/bounds | Nhận vô hạn rồi làm mất job hoặc đầy storage |
| Provider callback | Poll authoritative API với budget phù hợp | Coi thiếu callback là resource chắc chắn thất bại |

### 11.1. Suy giảm phải có hợp đồng sản phẩm

Một banner “Một số chức năng đang chậm” là chưa đủ. Giao diện và API nên làm rõ:

- Action nào bị ảnh hưởng và môi trường nào.
- Request mới có được chấp nhận bền vững hay đang bị từ chối.
- Operation đang chạy có tiếp tục không; user có nên retry không.
- Dữ liệu nào có thể cũ và thời điểm quan sát cuối.
- Khi nào cần liên hệ platform on-call hoặc theo dõi status page.
- Những resource nào đã được tạo nhưng chưa được xác minh.

Khi recovery, UI nên **đọc lại trạng thái authoritative** thay vì dùng giá trị cuối từ một projection cũ.

### 11.2. Fail closed và break-glass

Đối với hành động có rủi ro cao — xóa tài nguyên production, cấp quyền IAM, thay đổi database nhạy cảm — **không có quyết định policy** thường không nên được hiểu thành “được phép”. Có thể thiết kế **break-glass** cho tình huống cần khẩn cấp, nhưng đó phải là tuyến riêng với quyền hạn giới hạn, người phê duyệt, thời hạn, audit và kiểm tra sau sự cố. Không dùng một feature flag ẩn bỏ qua mọi guardrail.

## 12. HA và DR cho operation state: sự thật phải sống sót sau lỗi

**Operation state** khác logs: nó là bằng chứng giúp IDP biết một resource đã được tạo hay chưa và có thể tiếp tục step nào an toàn. Khi mất dữ liệu này, recovery có nguy cơ tạo trùng hoặc bỏ lại tài nguyên.

### 12.1. Thiết kế độ bền theo tầng

1. **Ghi operation trước khi phản hồi 202:** API chỉ công bố accepted khi dữ liệu được commit theo durability contract.
2. **Transactional outbox:** tránh mất thông báo work giữa operation DB và queue.
3. **Checkpoint theo step:** lưu external ID và trạng thái có thể tiếp tục, không chỉ “RUNNING”.
4. **Idempotency keys:** request lặp cùng intent không tạo operation/resource trùng.
5. **Provider reconciliation:** dùng logical ID/owner/account để tìm tài nguyên đã tồn tại nếu checkpoint thất lạc.
6. **Backup và point-in-time restore:** theo mức RPO cho phép.
7. **Restore drill:** thử phục hồi DB, queue state và chạy lại workflow mà không tạo side effect sai.
8. **Audit/event history:** lưu bằng chứng phục vụ điều tra và sửa sai trong giới hạn retention.

### 12.2. RTO và RPO được xác định theo capability

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục capability sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa được phép mất, thường biểu diễn bằng khoảng thời gian tính từ bản ghi cuối được bảo vệ.

Ví dụ định nghĩa theo sản phẩm, **không phải giá trị chuẩn bắt buộc**:

| Capability | RTO mục tiêu ví dụ | RPO mục tiêu ví dụ | Điểm cần bảo vệ |
| --- | --- | --- | --- |
| Catalog search | 1 giờ | Có thể rebuild từ metadata source | Index và đường tìm kiếm |
| Operation acceptance | 20 phút | Gần 0 theo durability đã chọn | Operation và idempotency records |
| Workflow progress | 45 phút | Checkpoints theo step | Queue/outbox, state và resource bindings |
| Golden path staging provisioning | 2 giờ | Không mất ý định đã accepted | Resume sau provider outage |
| Production deployment control | 30 phút | Ghi nhận chính xác approval/intent | Quyền, release checkpoints, audit |

Các con số là **minh họa để học cách đặt mục tiêu**. Đánh giá RTO/RPO phải dựa trên tác động kinh doanh, khả năng kỹ thuật, ngân sách và kết quả diễn tập. RTO 20 phút không có nghĩa có thể hoàn tất toàn bộ provisioning đang chờ trong 20 phút nếu nhà cung cấp ngoài vẫn outage.

### 12.3. Backup không đồng nghĩa recovery

Một bản backup có thể tồn tại nhưng không restore được vì key nằm ở region đã hỏng, schema migration không tương thích, thiếu runner credential hoặc chưa ghi được resource bindings. Checklist restore cần kiểm tra:

- Dữ liệu, schema, indexes, role/permissions.
- Encryption keys, secret references và restore identities.
- Queue/outbox processing sau restore.
- Những operation đang RUNNING ở snapshot nhưng provider đã tạo resource sau thời điểm snapshot.
- Chống duplicate qua idempotency và lookup external state.
- Khả năng kiểm tra integrity và reconciliation inventory sau phục hồi.

**Một RPO cho operation store không thể đánh giá chỉ bằng số byte DB đã sao lưu; phải chứng minh rằng side effects bên ngoài có thể được đối soát an toàn.**

## 13. Chọn triển khai đa AZ, đa cluster hay đa region

Số bản sao và địa lý triển khai nên xuất phát từ **failure domain cần chịu được**, không từ khẩu hiệu “mọi thứ phải multi-region”.

| Chiến lược | Chịu được dạng lỗi nào | Không giải quyết mặc định |
| --- | --- | --- |
| Nhiều process/node | Instance crash, node failure | AZ/region, DB chung, sai release |
| Nhiều AZ | Một AZ mất trong phạm vi kiến trúc hỗ trợ | Region outage, global policy/config |
| Nhiều cluster | Cluster-specific outage nếu dependency độc lập | Shared DB, DNS, Git, secrets |
| Active-passive region | Region loss khi restore/failover thành công | RPO, stale state, điều phối failover |
| Active-active region | Một số lỗi khu vực với routing phù hợp | Split-brain, consistency, cross-region write conflict |
| Cell-by-tenant/account | Noisy neighbor và phạm vi quyền | Common shared layer và global credentials |

### 13.1. Multi-region có thể làm consistency khó hơn

Nếu hai region cùng nhận thao tác tạo cùng logical resource, có thể xảy ra:

- Hai operation được accepted cho một service/resource.
- Quota reservation được cấp hai lần.
- Hai worker tạo hai database ở hai region.
- Policy/template version khác nhau giữa các vùng.
- Người dùng nhận link tới region không khớp source of truth.

Cần **phân vùng ownership**, định tuyến write theo home region, fencing/leader lease, unique keys có scope thích hợp và cơ chế chống split-brain. Đôi khi **active-passive với restore/runbook tốt** là lựa chọn an toàn và kinh tế hơn active-active cho control plane có nhiều side effects.

### 13.2. Chi phí và sản phẩm

IDP phục vụ lập trình viên; không phải mọi capability cần mức availability như checkout production. Có thể ưu tiên bảo vệ **runtime apps** trước, giữ **đường deploy khẩn cấp** rõ ràng, sau đó đầu tư HA/DR cho provisioning theo mức tác động. Tuy nhiên, nếu không deploy được kéo dài làm chậm việc khắc phục incident production, **deployment control** có thể là capability rất quan trọng.

Đánh giá **cost of outage, cost of redundancy và cost of complexity** cùng nhau; không mua thêm region/cluster trước khi đo điểm lỗi thật.

## 14. Sai cấu hình và thay đổi tập trung: blast radius không chỉ do downtime

Một lỗi hệ thống có thể là **hành động sai được nhân rộng**, không phải dịch vụ offline. Trong IDP, một thay đổi template, policy hoặc adapter có thể áp dụng đồng loạt cho nhiều golden paths.

### 14.1. Các ví dụ

- Cập nhật template mặc định khiến mọi service mới được tạo với thiếu network policy.
- Đổi IaC module version, vô tình thay resource gây downtime.
- Thay policy cho mọi environment làm production deployment bị từ chối.
- Chỉnh GitOps path hoặc revision, khiến controller gỡ tài nguyên ngoài dự kiến.
- Shared automation identity được cấp quá nhiều quyền, dẫn đến blast radius security lớn.
- Một plugin portal thêm truy vấn nặng khiến API connection pool hết.

### 14.2. Kiểm soát thay đổi giảm blast radius

1. **Version pinning:** operation lưu template/module/adapter/policy version; không chạy từ “latest” thay đổi trong lúc job đang xử lý.
2. **Canary rollout:** thử một nhóm/cluster/cell trước khi mở rộng.
3. **Progressive exposure:** feature flag hoặc routing giới hạn theo team, environment, golden path.
4. **Preflight/dry-run:** IaC plan, policy evaluation và diff trước side effect.
5. **Approval cho thay đổi nguy hiểm:** đặc biệt với IAM, database destroy và production config.
6. **Automated health gates:** dừng rollout nếu error/submit-to-ready xấu.
7. **Rollback có điều kiện:** có thể đảo version code/template, nhưng không luôn đảo resource mutation có dữ liệu.
8. **Audit và owner:** ai phê duyệt thay đổi platform-wide, tiêu chí dừng/rollback là gì.

**Thay đổi global phải được coi như một rủi ro production** ngay cả khi nó chỉ nằm trong “công cụ dành cho developer”.

## 15. Phân biệt outage, data corruption và security incident

Một chiến lược resilience tốt không gộp mọi sự cố thành “dịch vụ không trả lời”.

| Loại sự cố | Ví dụ | Rủi ro | Cần làm ưu tiên |
| --- | --- | --- | --- |
| Availability | API, DB, queue không truy cập được | Không nhận/xử lý requests | Cô lập, failover, phục hồi khả dụng |
| Performance/capacity | Queue backlog, DB lock, 429 | Time-to-ready tăng, timeout dây chuyền | Backpressure, rate limit, tăng capacity có kiểm soát |
| Consistency | Quota duplicate, stale permission, missing checkpoint | Side effects trái policy | Dừng writes nhạy cảm, reconcile và sửa invariant |
| Data integrity | Operation records corrupt, resource binding sai | Không biết resource nào thuộc ai | Preserve evidence, restore/rebuild, verify ownership |
| Security | Token admin lộ, controller bị chiếm | Có thể sửa/xóa phạm vi rất lớn | Thu hồi quyền, containment, incident response |
| Change failure | Template/IaC module lỗi diện rộng | Tạo cấu hình sai hàng loạt | Pause rollout, rollback, kiểm kê tài nguyên bị ảnh hưởng |
| External provider failure | Cloud/SaaS outage | Chậm hoặc không thể cấp tài nguyên | Isolate dependency, queue safely, support escalation |

Nếu nghi resource binding bị sai hoặc automation account bị xâm nhập, **không tiếp tục tự động retry/provision** như sự cố mạng thông thường. Cần dừng tác động, giữ audit và thực hiện quy trình security/data-integrity tương ứng.

## 16. SLO và error budget theo năng lực, không chỉ theo host

Đặt **service-level objectives (SLO)** giúp đánh giá resilience như một đặc tính sản phẩm, nhưng một chỉ số “portal uptime 99,9%” không đủ.

### 16.1. Các SLI quan trọng

| Capability | Service Level Indicator (SLI) | Cách diễn giải |
| --- | --- | --- |
| Catalog discovery | Tỷ lệ query hợp lệ thành công + latency | Developer có tìm được service không? |
| API acceptance | Tỷ lệ request hợp lệ được ghi operation bền vững | Hệ thống có nhận ý định đúng không? |
| Workflow execution | Tỷ lệ operation hoàn tất đúng hợp đồng | Golden path có thực thi được không? |
| Provisioning timeliness | Submit-to-ready percentile | Developer chờ bao lâu để dùng resource |
| Policy correctness | Tỷ lệ action trái quyền/quota bị ngăn | Bảo vệ có đúng không; không chỉ availability |
| Reconciliation | Convergence lag theo desired revision | Resource có hội tụ đúng phiên bản không? |
| Recovery | Thời gian khôi phục capability trong game day/incident | RTO có đạt không? |
| Data durability | Mất operation/checkpoint sau sự cố | RPO có đạt không? |
| Fault isolation | Tỷ lệ cell/tenant không bị ảnh hưởng | Blast radius thực có được hạn chế? |
| Developer experience | Time-to-first-deploy, ticket rate, phản hồi | Sự cố nền tảng có gây việc thủ công không? |

### 16.2. Phân biệt từ chối policy và lỗi hệ thống

Nếu developer không có quyền tạo database production, API trả deny đúng là **hành vi bảo vệ**, không nên tự động tính là hệ thống availability failure. Nhưng nếu policy service lỗi khiến mọi request hợp lệ bị từ chối, đó là vấn đề khác.

Trong báo cáo, phân nhóm:

- **Valid policy denial**: đúng theo quyền/quota.
- **System rejection**: lỗi auth/policy/DB khiến request hợp lệ không được xét.
- **Accepted but not completed**: operation đã vào queue nhưng không đạt Ready.
- **Completed with external degradation**: operation kết thúc, runtime health suy giảm sau đó.

### 16.3. Đo phạm vi ảnh hưởng

Có thể đo tỷ lệ ảnh hưởng theo team trong một thời gian:

**Affected-team ratio = số team không thể hoàn thành capability / số team có nhu cầu dùng capability trong kỳ**

Hoặc theo operation:

**Affected-operation ratio = số operation chịu lỗi dependency / tổng operation cùng loại trong kỳ**

Hai công thức chỉ là mô hình chỉ số, không tự biểu đạt mức độ nghiêm trọng. Phải bổ sung **environment severity, business criticality và thời lượng**. Tránh báo tỷ lệ đẹp nhờ mẫu số có nhiều team không dùng sản phẩm trong sự cố.

## 17. Runbook xử lý sự cố IDP theo blast radius

Một runbook tốt hướng dẫn xác định phạm vi lỗi trước khi “restart tất cả”.

### 17.1. Chuỗi điều tra

1. **Xác nhận symptom:** user báo không deploy được, timeout API, job stuck hay resource sai?
2. **Khoanh capability:** catalog read, operation accept, workflow processing, provider integration hay runtime?
3. **Đếm blast radius:** team, environment, cell, account, golden path và operation IDs.
4. **Kiểm tra dependency gần nhất:** queue age, DB errors, policy evaluation, provider status, DNS, credentials.
5. **Tìm common cause:** thay đổi mới, shared service, credentials rotation, region/network outage.
6. **Chặn lan truyền:** pause affected golden path, mở circuit breaker, giới hạn retries và không làm mất queue.
7. **Bảo toàn state:** giữ operation, checkpoints, resource bindings, provider request IDs và audit.
8. **Phục hồi có điều kiện:** failover, rollback config, restore hoặc chờ provider; xác minh side effects trước retry.
9. **Kiểm tra tiêu chí trở lại:** operation mới accepted, queue giảm, một golden path canary Ready và không còn tạo trùng.
10. **Giao tiếp:** cập nhật status theo phạm vi, nêu tác động và hành động an toàn cho developer.
11. **Hậu kiểm:** timeline, nguyên nhân, biện pháp giảm blast radius, owner và deadline.

### 17.2. Bảng quyết định trong incident

| Phát hiện | Hành động trước mắt | Việc không nên làm |
| --- | --- | --- |
| Cloud provider 429 diện rộng | Giảm concurrency, backoff, giữ queue | Tăng retry đồng thời |
| Operation DB không commit | Không trả accepted mới, phục hồi DB | Trả 202 khi không lưu state |
| Một cell preview flood queue | Throttle cell, tách worker/queue | Reset toàn hệ nếu không cần |
| Nghi credential admin bị lộ | Thu hồi/cô lập identity, bảo toàn bằng chứng | Tiếp tục chạy workflow với credential đó |
| GitOps lỗi rollout production | Pause thay đổi mới, kiểm tra desired/observed | Xóa hàng loạt resource do suy đoán |
| Catalog index hỏng | Chuyển read-only/cached có nhãn, rebuild | Dùng index lỗi để cấp/quyết định quyền |
| Provider create trả unknown outcome | Query remote resource theo logical ID | Retry create không kiểm tra |
| Quota ledger bất nhất | Tạm dừng provisioning bị ảnh hưởng, reconcile | Fail-open quota mặc định |

**Khôi phục traffic/user experience** và **khôi phục tính đúng của state** có thể là hai giai đoạn khác nhau. Sau khi API trở lại, vẫn cần đối soát các operation RUNNING/PENDING trong thời gian outage.

## 18. Game day và chaos engineering có kiểm soát

Nhận định “đã có HA” nên được kiểm chứng bằng thử nghiệm trong phạm vi an toàn. **Game day** giả lập một sự cố đã định để đo detection, isolation và recovery; **chaos experiment** tiêm lỗi vào hệ theo giả thuyết rõ và có điều kiện dừng.

### 18.1. Thiết kế một bài thử nghiệm

Mỗi thử nghiệm cần:

- **Giả thuyết:** “Mất một worker pool staging không làm chậm production deployment.”
- **Phạm vi:** test account, một cell hoặc môi trường sandbox; tránh tác động dữ liệu production khi chưa có kiểm soát.
- **Điều kiện tiên quyết:** owner, rollback/kill switch, telemetry, resource cleanup.
- **Tín hiệu quan sát:** error rate, queue age, operation state, retries, runtime health.
- **Ngưỡng dừng:** ảnh hưởng vượt cell, phát hiện nguy cơ data loss, security hoặc chi phí bất thường.
- **Khôi phục:** xác nhận không mất operation, không tạo trùng tài nguyên, backlog giảm.
- **Kết quả:** bằng chứng pass/fail, khoảng trống và hành động follow-up.

### 18.2. Ma trận kịch bản game day

| Lỗi mô phỏng | Giả thuyết cần kiểm chứng | Bằng chứng pass |
| --- | --- | --- |
| Kill một portal replica | UI còn phục vụ | Traffic phân phối qua replica khỏe |
| Ngắt worker staging | Production không nghẽn | Queue production và SLO không suy giảm đáng kể |
| Queue giao event trùng | Không tạo duplicate database | Idempotency và resource binding giữ một logical resource |
| Cloud API trả 429 | Không có retry storm | Rate limiter, queue age, backoff hoạt động |
| Provider create timeout sau side effect | Không create resource thứ hai | Observe-before-create tìm đúng external ID |
| Catalog search unavailable | Read-only UX có degrade rõ | Không dùng stale index để cấp quyền |
| Identity provider không phản hồi | Write nhạy cảm dừng an toàn | Không có operation trái quyền được thực thi |
| Mất callback GitOps | Observer/resync vẫn cập nhật | Workflow hội tụ hoặc báo chờ có lý do |
| Operation worker restart | Job tiếp tục từ checkpoint | Không mất job, không tạo duplicate |
| Backup restore trong sandbox | Đạt RTO/RPO thử nghiệm | Reconcile được operation và provider state |
| Rollout template lỗi trong canary | Không lan sang cell khác | Feature flag/pin version giới hạn phạm vi |
| Cert dùng chung gần hết hạn | Cảnh báo trước sự cố | Rotation staging, expiry alert và runbook |

Với những kịch bản nguy hiểm như region failover, production secret revocation hoặc database restore, nên ưu tiên **tabletop và môi trường thử nghiệm biệt lập** trước. Game day không được tạo tác động vượt phạm vi đã phê duyệt.

## 19. Bài tập tình huống: đánh giá một IDP “chạy nhiều replica”

**Bối cảnh giả định:** công ty có 30 team. IDP chạy ba API replicas, hai worker replicas, một PostgreSQL operation database, một queue broker, một Git provider, một secrets service, một IaC runner pool và một GitOps controller quản lý cả staging lẫn production. Mọi thành phần đặt trong một region; staging và production dùng chung cloud account và service account có quyền rộng. Portal hiển thị 99,9% uptime theo HTTP health.

Một ngày, secrets service hết hạn certificate khiến workers không lấy được credentials. Các bước create database timeout rồi retry; queue backlog tăng. Một số operation được provider nhận trước lúc kết nối mất nhưng worker chưa ghi external ID. Developer bấm lại nút tạo vì giao diện không hiển thị rõ trạng thái.

### 19.1. Các câu hỏi phải giải quyết

1. Chỉ ra **ít nhất tám điểm lỗi tập trung** hoặc shared failure domains, kể cả SPOF do cấu hình/quyền/con người.
2. Vẽ dependency graph và mô tả đường lan truyền từ lỗi secrets tới queue, provider rate limit và developer experience.
3. Đánh giá **blast radius** theo team, golden path, environment, số operation và nguy cơ runtime.
4. Vì sao ba API replicas không đủ để kết luận IDP có HA?
5. Những cơ chế nào cần áp dụng để không có **duplicate databases** sau timeout và user retry?
6. Đề xuất phân vùng theo staging/production và resource account để giảm rủi ro, kèm chi phí/độ phức tạp.
7. Nêu read-only capabilities nào có thể tiếp tục khi policy/secrets/operation DB không sẵn sàng; hành động nào phải dừng?
8. Đặt RTO/RPO giả định cho operation acceptance và workflow progress; giải thích cách kiểm chứng bằng restore drill.
9. Chọn SLO/SLI có thể phát hiện tình trạng provisioning stuck dù HTTP health vẫn xanh.
10. Viết một game day có giả thuyết, phạm vi an toàn, metric, điểm dừng và bằng chứng pass.
11. Đề xuất canary và version pinning cho một thay đổi shared template/IaC module.
12. Viết thông báo sự cố cho developer không khiến họ gửi lại action có side effect không rõ kết quả.

### 19.2. Một lời giải tham khảo

**Những shared risks:** operation DB đơn, queue broker đơn, secrets service/certificate chung, region duy nhất, cloud account dùng chung, service account quyền rộng, GitOps controller chung, IaC runner pool chung, template/policy global, cùng phương án rotation/restore.

**Đường lỗi:** secret access thất bại → workers không có credentials → step timeout/retry → queue backlog → các golden path chậm → developer retry → nguy cơ tạo trùng → tăng provider calls/quota/cost. Nếu runtime apps cũng dùng secrets service cho mỗi startup hoặc rotation, ảnh hưởng có thể lan tới ứng dụng đang chạy.

**Cô lập:** tách worker/queue quotas theo staging/production, provider rate limits và credential scopes; dùng account/cluster boundaries khi hợp lý; giữ API read-only có kiểm soát khi dependency write lỗi.

**Idempotency:** API key scoped theo actor/target/action, operation store bền vững, step checkpoints, logical ID + external ID/provider idempotency; khi kết quả không rõ phải **observe trước khi create lần nữa**.

**Recovery:** sửa certificate/identity trong quy trình đã phê duyệt, giảm retries, kiểm tra provider resource inventory, resume operation từ checkpoints, đối soát orphan resources và chỉ nhận thêm job khi capacity ổn. Nếu restore operation DB, phải xác minh side effects đã xảy ra sau snapshot.

**Đo lường:** queue oldest age, stuck operations, submit-to-ready, provider 429/timeout, unknown-outcome count, duplicate logical IDs và affected-team ratio. Không coi HTTP 200 ở portal là toàn bộ SLO.

**Game day:** ngắt quyền truy cập test secret backend cho **staging worker cell** trong cửa sổ ngắn; kỳ vọng production worker unaffected, API không trả success giả, staging jobs có status chờ rõ và sau recovery không tạo trùng; dừng nếu production metrics suy giảm hoặc có dấu hiệu sai lệch dữ liệu.

## 20. Checklist review trước khi mở rộng IDP

1. **Ranh giới:** phân biệt IDP control plane, provider management plane và application data plane chưa?
2. **Dependency graph:** có danh sách phụ thuộc trực tiếp/bắc cầu và shared failure domains không?
3. **SPOF:** kiểm tra cả database, queue, DNS, IAM, secrets, config, human approval, CI/CD, GitOps và backup keys?
4. **Blast radius:** biết một lỗi ảnh hưởng những team, môi trường, account, cluster và action nào?
5. **HA/DR:** replicas thực sự độc lập trước failure domain đã chọn? Failover/restore đã thử?
6. **RTO/RPO:** đã xác định theo capability và side-effect correctness, không chỉ uptime?
7. **Operation durability:** API chỉ trả accepted sau commit, có outbox/checkpoint và idempotency?
8. **Concurrency:** quota, provider ensure và workflow claim tránh race condition?
9. **Fault isolation:** per-provider/tenant/environment limits, bulkheads, circuit breakers và backpressure?
10. **Retry safety:** timeout/unknown outcome có observe-before-retry, không tạo trùng?
11. **Policy:** không fail-open writes nhạy cảm khi authority lỗi, có break-glass được kiểm soát?
12. **Runtime independence:** một lỗi IDP có làm ứng dụng đang chạy mất traffic/secret/DNS không?
13. **Common-mode change:** template, IaC module, GitOps controller và global config có canary/rollback không?
14. **Monitoring:** có SLO submit-to-ready, queue age, stuck operations, drift và blast-radius metrics?
15. **Incident response:** biết owner/on-call, đường chặn lan truyền và cách cập nhật status cho developer?
16. **Game day:** đã tiêm lỗi trong môi trường an toàn và chứng minh không mất/nhân đôi tài nguyên?
17. **Data integrity:** khi backup restore, có phương pháp reconcile với provider side effects thực tế?
18. **Cost:** đầu tư HA/cell/multi-region dựa trên mức tác động và độ phức tạp vận hành?

## 21. Tổng kết

Đánh giá độ tin cậy của **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** phải bắt đầu từ **các điểm lỗi tập trung và phạm vi ảnh hưởng**, không chỉ số replica hay uptime portal. Một IDP là mạng lưới của service catalog, template, self-service API, policy, operation state, workflow và các hệ tích hợp; mỗi dependency có thể gây lỗi trực tiếp hoặc khuếch đại qua queue, retry và quyền dùng chung.

Một quy trình thiết kế thực dụng là: **xác định capability cần bảo vệ → vẽ dependency graph → tìm SPOF và shared failure domains → phân tích blast radius/FMEA → cô lập theo môi trường, tenant, account hoặc cell → thiết kế graceful degradation, idempotency và HA/DR → đo SLO/RTO/RPO → kiểm chứng bằng game day**.

Khi làm tốt, nền tảng không chỉ có khả năng sống sót sau sự cố: nó còn **ngăn lỗi staging lan sang production, giữ cho ứng dụng đang chạy độc lập với control plane khi có thể, không tạo tài nguyên trùng sau timeout và giúp developer biết chính xác điều gì đã hỏng, điều gì vẫn an toàn và bước tiếp theo cần làm**.
