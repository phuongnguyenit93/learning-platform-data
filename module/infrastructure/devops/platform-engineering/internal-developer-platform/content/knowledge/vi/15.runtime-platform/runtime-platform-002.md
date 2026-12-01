# Ánh xạ nhu cầu ứng dụng với container, máy ảo hoặc dịch vụ được quản lý

Một Internal Developer Platform (IDP) cần giúp nhóm phát triển chọn cách chạy ứng dụng phù hợp mà không buộc họ phải tự giải quyết mọi chi tiết hạ tầng. Một service có thể chạy trong container trên Kubernetes, trong máy ảo (VM), trên nền tảng ứng dụng được quản lý hoặc bằng cách kết hợp nhiều mô hình. Mỗi lựa chọn tạo ra ranh giới bảo mật, cách mở rộng, trách nhiệm vận hành và cấu trúc chi phí khác nhau.

Không có một mô hình runtime tối ưu cho mọi workload. API stateless cần scale nhanh có thể phù hợp với container; ứng dụng cũ phụ thuộc hệ điều hành hoặc kernel riêng có thể cần VM; database, queue hoặc object storage thường phù hợp với dịch vụ được quản lý nếu yêu cầu về dữ liệu, mạng và nhà cung cấp cho phép. Một hệ thống thực tế thường kết hợp các mô hình này.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, platform team nên chuyển các nhu cầu ứng dụng thành những runtime profile có hợp đồng rõ ràng. Developer khai báo đặc tính workload và chọn profile được hỗ trợ; platform áp dụng baseline về bảo mật, mạng, quan sát, backup, triển khai và chi phí. Nhóm ứng dụng vẫn chịu trách nhiệm về mã nguồn, dữ liệu và hành vi nghiệp vụ; platform cung cấp đường chạy được chuẩn hóa và vận hành nhất quán.

## 1. Bắt đầu từ đặc tính workload

Chọn runtime bằng tên công nghệ trước khi hiểu workload thường dẫn đến cấu hình không phù hợp. Cần mô tả ứng dụng theo các thuộc tính ảnh hưởng trực tiếp đến cách triển khai.

Các câu hỏi ban đầu:

- Ứng dụng là API, worker nền, web frontend, batch job, database hay thành phần hạ tầng?
- Process có thể khởi động và dừng nhanh không?
- Ứng dụng có lưu state trên local disk hoặc phụ thuộc vào session trong bộ nhớ không?
- Cần hệ điều hành, kernel, driver hoặc package native đặc biệt không?
- Có yêu cầu quyền quản trị OS hoặc privileged execution không?
- Tải có ổn định, tăng đột biến hay chạy theo lịch?
- Cần scale ngang, scale dọc hay cả hai?
- Dữ liệu có cần lưu bền vững, backup, replication hoặc retention dài hạn không?
- Có yêu cầu latency, throughput, availability hoặc recovery time cụ thể không?
- Dữ liệu có phân loại nhạy cảm, yêu cầu residency hoặc kiểm soát truy cập đặc biệt không?
- Team có đủ năng lực vận hành OS, cluster, database và patching không?
- Có phụ thuộc vào dịch vụ hoặc API riêng của một cloud provider không?

### 1.1. Workload profile

Một workload profile là bản mô tả có cấu trúc để platform quyết định runtime và các guardrail tương ứng.

| Thuộc tính | Ví dụ giá trị | Ảnh hưởng đến runtime |
|---|---|---|
| Workload type | HTTP API, worker, batch, database | Xác định cách chạy, scale và health check |
| Execution duration | ngắn, liên tục, theo lịch | Ảnh hưởng đến container, job hoặc serverless |
| State model | stateless, session, persistent state | Quyết định storage và placement |
| Resource pattern | CPU-bound, memory-bound, IO-bound | Chọn size và scaling signal |
| OS dependency | Linux, Windows, custom kernel | Có thể cần VM hoặc runtime đặc biệt |
| Isolation level | standard, elevated, dedicated | Ảnh hưởng đến node, VM và tenancy |
| Availability | single zone, multi-zone | Quyết định topology và failover |
| Data class | public, internal, confidential, regulated | Quyết định network, encryption và provider |
| Traffic pattern | steady, bursty, scheduled | Chọn autoscaling hoặc scale-to-zero |
| Operations capability | platform-managed, team-managed | Phân chia trách nhiệm vận hành |

Profile cần được xác nhận với owner và kiến trúc ứng dụng. Các giá trị như latency hoặc availability không nên được chọn theo cảm tính; chúng cần xuất phát từ yêu cầu sản phẩm và được chuyển thành cấu hình có thể kiểm tra.

## 2. Ba mô hình runtime chính

### 2.1. Container

Container đóng gói ứng dụng cùng runtime và dependency ở cấp user space, sau đó chạy các process dùng chung kernel của host. Container image tạo ra artifact nhất quán giữa build và runtime, giúp triển khai nhanh và hỗ trợ scale theo workload.

Container phù hợp khi:
- Ứng dụng có thể đóng gói thành image.
- Runtime tương thích với kernel và container engine được platform hỗ trợ.
- Workload có thể được quản lý qua scheduler hoặc container platform.
- Nhóm cần deploy thường xuyên và scale theo replica.
- Các dependency của ứng dụng có thể mô tả trong image hoặc volume/configuration.

Ưu điểm:
- Khởi động nhanh hơn VM trong nhiều trường hợp.
- Mật độ workload cao vì nhiều container chia sẻ kernel.
- Artifact có thể version, scan, ký và promotion giữa môi trường.
- Phù hợp với immutable deployment và autoscaling.
- Tích hợp tốt với orchestration, service discovery và telemetry.

Giới hạn:
- Container thông thường không có kernel riêng; isolation phụ thuộc kernel, namespace, cgroup và runtime configuration.
- Workload cần kernel module, custom driver hoặc quyền OS sâu có thể không phù hợp.
- Stateful workload cần thiết kế storage, backup và recovery rõ ràng.
- Scheduler, cluster, network overlay và container runtime vẫn cần vận hành.
- Một image lớn hoặc process khởi động chậm có thể làm giảm lợi ích scale nhanh.

Container chia sẻ kernel của host nên mặc định không tạo ranh giới kernel riêng như VM. Cần giới hạn capabilities, chạy non-root, dùng seccomp/AppArmor hoặc cơ chế tương đương, tránh privileged container, quản lý secret và cô lập node cho workload có mức tin cậy khác nhau. Với workload cần boundary mạnh hơn nhưng vẫn muốn giữ image interface, có thể đánh giá dedicated node, sandboxed container runtime hoặc VM-backed container; mỗi lựa chọn cần kiểm tra compatibility và overhead.

### 2.2. Máy ảo (VM)

VM mô phỏng hoặc ảo hóa phần cứng để chạy một hệ điều hành khách riêng. Hypervisor phân chia CPU, memory, storage và network giữa các VM. Mỗi VM có kernel riêng và ranh giới isolation khác với container chia sẻ kernel.

VM phù hợp khi:
- Ứng dụng cần OS hoặc kernel cụ thể.
- Có dependency legacy khó đóng gói thành container.
- Cần cài agent, driver hoặc phần mềm cấp hệ điều hành.
- Workload yêu cầu quyền quản trị OS.
- Có yêu cầu tenancy hoặc isolation phù hợp với VM boundary.
- Phần mềm thương mại được cấp phép theo host, core hoặc instance.

Ưu điểm:
- Hỗ trợ hệ điều hành và runtime đa dạng.
- Kernel guest tách biệt với workload khác.
- Có thể chạy ứng dụng legacy mà không cần tái cấu trúc ngay.
- Cho phép kiểm soát OS package, service và cấu hình cấp máy.
- Có thể dùng image chuẩn để tạo VM nhất quán.

Giới hạn:
- Thời gian boot và scale thường dài hơn container.
- Mỗi VM có overhead cho OS và agent.
- Cần patch, hardening, backup và theo dõi hệ điều hành.
- Quản lý image, network, disk và capacity có thể phức tạp.
- Mật độ workload thường thấp hơn khi so với container trên cùng hạ tầng.

VM vẫn có thể chạy container bên trong. Mô hình này hữu ích khi tổ chức muốn ranh giới VM giữa tenant hoặc workload nhưng vẫn muốn dùng container để đóng gói ứng dụng. Tuy nhiên, cần tính cả lớp vận hành VM lẫn lớp orchestration container.

Kernel riêng tạo một ranh giới isolation khác với container chia sẻ kernel, nhưng không bảo đảm an toàn tuyệt đối. Hypervisor, host management plane, firmware, network và cấu hình guest vẫn cần được harden, cập nhật và giám sát.

### 2.3. Dịch vụ được quản lý

Dịch vụ được quản lý (managed service) là năng lực hạ tầng mà provider hoặc platform operator vận hành phần lớn control plane và một phần hoặc toàn bộ data plane. Ví dụ gồm managed database, message queue, object storage, cache, search, identity, secrets và managed application runtime.

Managed service phù hợp khi:
- Chức năng đó là năng lực phổ biến, có dịch vụ đáng tin cậy để cung cấp.
- Nhóm không cần kiểm soát sâu hệ điều hành hoặc tiến trình bên dưới.
- Provider đáp ứng yêu cầu dữ liệu, mạng, region, availability và compliance.
- Chi phí dịch vụ phù hợp với tải và mức sử dụng.
- Có API, automation và observability đủ để tích hợp vào IDP.

Ưu điểm:
- Giảm công việc cài đặt, patch và vận hành phần hạ tầng mà provider đảm nhiệm.
- Có thể tích hợp sẵn backup, replication, failover hoặc scaling.
- Cung cấp API và control plane để self-service.
- Giúp nhóm tập trung vào dữ liệu và hành vi ứng dụng.
- Có thể rút ngắn thời gian đưa capability vào sử dụng.

Giới hạn:
- Control và khả năng tùy chỉnh thấp hơn tự vận hành.
- Có thể phụ thuộc API, semantics, pricing và region của provider.
- Quota, giới hạn kết nối, throughput hoặc maintenance window cần được hiểu rõ.
- Provider vẫn có thể yêu cầu khách hàng cấu hình backup, encryption, network, identity và retention.
- Chi phí có thể tăng nhanh khi vượt ngưỡng request, storage, throughput hoặc data transfer.

Managed không có nghĩa là provider chịu mọi trách nhiệm. Mô hình trách nhiệm chia sẻ cần được đọc theo từng dịch vụ. Platform vẫn phải cấu hình identity, network, data protection, backup retention, alert, quota và quyền truy cập theo yêu cầu tổ chức.

## 3. So sánh container, VM và managed service

| Tiêu chí | Container | VM | Managed service |
|---|---|---|---|
| Đơn vị triển khai | Image và process/container | VM image và guest OS | Resource/service instance qua API |
| Kernel | Dùng kernel host | Kernel guest riêng | Provider quyết định |
| Isolation | OS-level isolation, phụ thuộc cấu hình | Ranh giới VM/hypervisor | Theo semantics của dịch vụ và provider |
| Startup | Thường nhanh | Thường chậm hơn | Phụ thuộc provisioning API |
| Scale | Replica, pod, task hoặc instance | VM instance/scale set | API/service tier/partition |
| OS control | Hạn chế | Cao | Thấp |
| Operational burden | Cluster/runtime và app | OS, VM và app | Cấu hình dịch vụ và trách nhiệm phía khách hàng |
| Portability | Tương đối cao nếu image và dependency portable | Có thể di chuyển image nhưng phụ thuộc hypervisor/OS | Thường phụ thuộc API và semantics provider |
| State | Cần external storage hoặc volume | Có thể dùng disk, nhưng vẫn cần backup | Provider cung cấp cơ chế lưu trữ theo dịch vụ |
| Cost model | Node capacity, resource request và platform cost | VM size, disk, license và operations | Instance/tier, request, storage, I/O và transfer |
| Phù hợp điển hình | API, worker, web app, microservice | Legacy, custom OS, agent đặc biệt | Database, queue, cache, object storage |

Bảng này chỉ nêu xu hướng. Một container có thể cần node riêng; VM có thể được cung cấp như managed VM service; managed Kubernetes có thể chuyển một phần control-plane operations cho provider. Cần xem hợp đồng dịch vụ thực tế thay vì suy ra trách nhiệm chỉ từ tên công nghệ.

## 4. Ma trận quyết định theo đặc tính ứng dụng

Một quy trình lựa chọn nên đánh giá yêu cầu bắt buộc trước, sau đó mới so sánh chi phí và sự thuận tiện.

| Nhu cầu hoặc ràng buộc | Hướng lựa chọn ban đầu | Điều cần xác minh |
|---|---|---|
| HTTP API stateless, deploy thường xuyên | Container platform hoặc managed application runtime | Startup, autoscaling, ingress, health checks |
| Worker chạy liên tục | Container hoặc VM | Concurrency, graceful shutdown, queue semantics |
| Batch ngắn theo lịch | Container job hoặc serverless job | Timeout, retry, startup overhead và cost |
| Cần custom kernel/driver | VM | Image, patching, license và host compatibility |
| Ứng dụng Windows legacy | VM hoặc managed Windows runtime | License, domain integration và patch policy |
| Database quan hệ phổ biến | Managed database | Extension, version, backup, failover và data residency |
| Queue/pub-sub | Managed messaging service | Ordering, delivery semantics, retention và quota |
| Cache có thể tái tạo | Managed cache hoặc containerized cache | Persistence, eviction, network và failover |
| Object/file storage | Managed storage service | Encryption, lifecycle, consistency và access policy |
| Workload cần isolation cao | Dedicated VM/node hoặc managed isolated tier | Threat model, tenancy và cost |
| Phần mềm appliance/vendor đóng gói | VM hoặc vendor-managed service | Support matrix, license và update path |
| Workload chưa rõ đặc tính | Sandbox/pilot profile | Đo tải, failure mode và vận hành trước khi chuẩn hóa |

Ma trận không thay thế đánh giá kiến trúc. Nếu một ràng buộc là bắt buộc, ví dụ custom kernel hoặc data residency, nó có thể loại một số lựa chọn trước khi tính chi phí.

### 4.1. Cây quyết định tham khảo

~~~mermaid
flowchart TD
    START[Describe workload] --> OS{Needs custom OS, kernel or driver?}
    OS -->|Yes| VM[Evaluate VM runtime]
    OS -->|No| PROC{Can package as an image/process?}
    PROC -->|Yes| ISO{Needs dedicated isolation or OS boundary?}
    PROC -->|No| MANAGED{Suitable managed capability exists?}
    ISO -->|No| CONT[Evaluate container platform]
    ISO -->|Yes| DED[Dedicated VM or isolated node]
    MANAGED -->|Yes| MS[Evaluate managed service]
    MANAGED -->|No| VM
    CONT --> CHECK[Validate security, state, scale and cost]
    VM --> CHECK
    DED --> CHECK
    MS --> CHECK
    CHECK --> PILOT[Run representative pilot]
    PILOT --> APPROVE[Publish supported runtime profile]
~~~

Cây này giúp định hướng cuộc trao đổi. Kết quả cuối cùng vẫn cần pilot trên tải đại diện và xác nhận trách nhiệm vận hành.

## 5. Phân biệt runtime cho ứng dụng và managed data services

Một ứng dụng thường không cần cùng một mô hình runtime cho tất cả thành phần. Web API có thể chạy trong container, database dùng managed database, file lưu trong object storage và event đi qua managed queue.

~~~mermaid
flowchart LR
    DEV[Developer] --> IDP[Developer portal]
    IDP --> PROFILE[Runtime profile]
    PROFILE --> APP[Container or VM workload]
    APP --> DB[Managed database]
    APP --> QUEUE[Managed queue]
    APP --> OBJ[Managed object storage]
    APP --> OBS[Logging and telemetry]
    APP --> ID[Workload identity]
    ID --> DB
    ID --> QUEUE
    ID --> OBJ
~~~

Cách phân tách này giúp platform áp dụng guardrail phù hợp cho từng loại resource. Application runtime xử lý process và traffic; data service chịu trách nhiệm lưu trữ, consistency và durability; identity cấp quyền giao tiếp giữa các thành phần.

### 5.1. Không đóng gói mọi thứ vào một container

Đưa database, queue và ứng dụng vào cùng một container thường làm vòng đời, backup, scaling và failure isolation khó quản lý. Container của ứng dụng nên tập trung vào process ứng dụng; state bền vững cần một dịch vụ hoặc storage được thiết kế riêng.

Có thể chạy database trong container cho development, test hoặc một số workload đặc thù, nhưng cần có storage, backup, upgrade và recovery rõ ràng. Không nên xem container restart là cơ chế backup hoặc durability.

## 6. Chọn container platform phù hợp

Container có thể chạy trên Kubernetes, managed container service, application platform hoặc một scheduler khác. IDP không nhất thiết phải yêu cầu mọi team dùng Kubernetes trực tiếp.

### 6.1. Kubernetes

Kubernetes phù hợp khi tổ chức cần orchestration đa dạng, scheduling, service discovery, rollout, autoscaling, policy và hệ sinh thái controller phong phú.

Những năng lực cần platform quản lý:
- Cluster lifecycle và version upgrades.
- Node pools, capacity và workload isolation.
- Namespace, quota và network policy.
- Ingress/gateway, service discovery và certificate.
- Storage class và persistent volume.
- Admission policy, RBAC và workload identity.
- Observability, backup cho control-plane configuration và recovery.
- Upgrade compatibility của operator và CRD.

Kubernetes có nhiều capability nhưng cũng có chi phí học và vận hành. Developer portal nên đưa ra template và profile để team không cần tự cấu hình cluster primitives cho mỗi service.

### 6.2. Managed container service hoặc application platform

Một managed container runtime có thể giảm công việc vận hành cluster và node. Developer thường cung cấp image, CPU/memory, port, scaling rule và identity; provider hoặc platform quản lý scheduler và host.

Mô hình này phù hợp khi workload tương đối chuẩn và tổ chức muốn giảm operational surface. Cần kiểm tra giới hạn networking, sidecar, storage, startup, scale-to-zero, deployment strategy và observability.

### 6.3. Serverless execution

Function hoặc serverless container có thể phù hợp với event-driven task, API tải không đều hoặc job ngắn. Mô hình tính phí theo invocation, duration hoặc resource usage có thể hiệu quả khi utilization thấp.

Cần đánh giá:
- Cold start và latency tail.
- Maximum execution duration.
- Concurrency và throttling.
- Retry, duplicate delivery và idempotency.
- VPC/network access.
- Local disk và state persistence.
- Giới hạn runtime, package size và execution model.
- Khả năng debug và local development.

Serverless là một kiểu runtime managed; nó không loại bỏ trách nhiệm thiết kế retry, identity, data handling và observability.

## 7. Khi nào nên chọn VM?

VM phù hợp với workload cần quyền kiểm soát OS hoặc có dependency khó chuyển sang container. Một số ứng dụng enterprise cũ cần cài đặt agent, service Windows, driver hoặc phần mềm vendor có support matrix cố định.

VM profile của IDP nên chuẩn hóa:
- Approved base image và image version.
- OS hardening và patch cadence.
- Instance family và sizing range.
- Disk encryption, disk type và backup policy.
- Network segment, firewall và inbound access.
- Workload identity hoặc machine identity.
- Endpoint protection và vulnerability scanning.
- Monitoring agent, log forwarding và time synchronization.
- Configuration management và drift detection.
- Decommission và image retirement.

### 7.1. Golden image và image lifecycle

Golden image là image VM đã được kiểm tra, harden và cấu hình baseline. Image cần có owner, version, build provenance, scan result và support window. Không nên dùng một image mutable không biết thời điểm cập nhật cho mọi production workload.

Khi image mới được phát hành, platform cần có quy trình rollout: test image, tạo VM canary, kiểm tra compatibility, mở rộng theo nhóm và rollback khi cần. Image cũ cần được deprecate với thời hạn rõ ràng để tránh duy trì vô hạn các OS dễ bị tổn thương.

### 7.2. Không biến VM thành máy chủ thủ công không thể tái tạo

Nếu kỹ sư cài package hoặc sửa file trực tiếp trên VM mà không cập nhật image hoặc configuration source, môi trường trở nên khó tái tạo. Dùng image build pipeline và configuration management; ghi lại mọi thay đổi cần giữ vào nguồn khai báo. SSH/RDP nên được giới hạn, audit và cấp theo thời gian khi có nhu cầu.

## 8. Khi nào nên chọn managed service?

Managed service thường có giá trị cao với capability phổ biến mà việc tự vận hành đòi hỏi chuyên môn và trực ca riêng, ví dụ database, queue, cache, object storage và identity provider.

### 8.1. Database

Managed database có thể cung cấp provisioning, patch, backup, replication và failover. Tuy nhiên, nhóm ứng dụng vẫn cần:
- Chọn engine và version tương thích.
- Thiết kế schema, index và query.
- Quản lý connection pool và connection limit.
- Chọn backup retention và kiểm thử restore.
- Định nghĩa encryption và key management.
- Chọn network/private endpoint.
- Theo dõi storage growth, replication lag và query latency.
- Xây migration và rollback plan.

Một database managed chưa chắc tự động đáp ứng RPO/RTO mong muốn. Cần đọc semantics backup, point-in-time recovery, failover và restore của đúng service tier.

### 8.2. Messaging

Managed queue hoặc event broker giúp giảm công việc vận hành broker cluster. Nhưng application vẫn cần hiểu delivery semantics, ordering, retention, visibility timeout, dead-letter, retry và idempotency.

Không nên chọn queue chỉ theo throughput danh nghĩa. Hãy kiểm tra message size, ordering key, consumer concurrency, retention, replay và khả năng xử lý poison message.

### 8.3. Cache

Cache managed giảm việc vận hành cluster cache, nhưng ứng dụng vẫn phải chịu được eviction, failover và cache miss. Không nên lưu dữ liệu duy nhất trong cache nếu dịch vụ được cấu hình theo mô hình volatile.

### 8.4. Object storage

Object storage managed phù hợp với artifact, upload và backup. Cần xác định lifecycle, versioning, encryption, access policy, replication và data egress. Public access nên bị chặn theo mặc định trừ khi use case được phê duyệt.

## 9. Bảo mật và isolation

Runtime lựa chọn ảnh hưởng đến threat model, nhưng không thay thế các kiểm soát ở cấp ứng dụng và dữ liệu.

### 9.1. Container security

- Dùng image từ registry được phê duyệt.
- Pin image digest cho workload cần tính tái lập.
- Scan image và dependency.
- Chạy non-root và bỏ Linux capabilities không cần thiết.
- Không dùng privileged mode nếu không có ngoại lệ được phê duyệt.
- Dùng read-only root filesystem khi ứng dụng hỗ trợ.
- Giới hạn CPU, memory, process và ephemeral storage.
- Dùng seccomp, AppArmor hoặc cơ chế tương đương.
- Cô lập workload theo node pool hoặc cluster khi trust boundary yêu cầu.
- Quản lý secret qua secret manager hoặc workload identity.

### 9.2. VM security

- Dùng image đã harden và còn support.
- Bật disk encryption và secure boot nếu nền tảng hỗ trợ.
- Hạn chế SSH/RDP, dùng bastion hoặc access broker.
- Áp dụng patch management và vulnerability scanning.
- Dùng host firewall và network segmentation.
- Tách machine identity theo workload.
- Theo dõi drift và cấu hình OS.
- Thu hồi key, certificate và machine identity khi retire.

### 9.3. Managed service security

- Dùng private endpoint hoặc network policy khi phù hợp.
- Bật encryption at rest và in transit.
- Quản lý key và rotation theo policy.
- Dùng identity-based access thay credential dùng chung.
- Giới hạn database role, bucket policy và queue permission.
- Cấu hình backup, retention và deletion protection.
- Theo dõi audit log và administrative access.
- Kiểm tra region, data residency và subprocessors theo yêu cầu tổ chức.

### 9.4. Workload identity

Mỗi workload nên có identity riêng để truy cập database, queue hoặc storage. Tránh nhúng static cloud key vào image hoặc repository. Dùng federation hoặc workload identity để cấp credential ngắn hạn và giới hạn scope.

Ví dụ, checkout-api chỉ cần quyền đọc/ghi một schema và publish vào một queue cụ thể; nó không cần quyền quản trị toàn bộ database account hoặc cloud project.

## 10. Networking và service connectivity

Runtime phải phù hợp với topology mạng của ứng dụng và data services.

Các yếu tố cần xác định:
- Inbound traffic: public, private, internal-only hoặc qua gateway.
- Outbound traffic: internet, private service, partner network.
- Service discovery và DNS.
- TLS termination và certificate lifecycle.
- Network segmentation giữa tenant, environment và service.
- Egress control và data exfiltration risk.
- Private connectivity đến managed services.
- Cross-zone hoặc cross-region traffic.
- Load balancing và health checks.

Container platform có thể cung cấp service mesh hoặc network policy; VM có thể dùng subnet, security group và host firewall; managed service có private endpoint và service-specific access policy. IDP cần biến các lựa chọn này thành profile dễ hiểu, ví dụ internal-api, public-web hoặc restricted-data.

Không nên cấp public IP hoặc public endpoint mặc định cho mọi service. Public exposure cần được khai báo, policy kiểm tra và có owner.

## 11. State, storage và durability

Runtime và storage là hai quyết định liên quan nhưng không nên bị gộp thành một.

Container có thể chạy process stateless trong khi dữ liệu nằm ở managed database hoặc object storage. VM có thể dùng block disk nhưng vẫn cần backup và replication. Managed database có durability do provider cung cấp theo tier, nhưng ứng dụng vẫn phải xử lý transaction, consistency và restore.

Cần xác định:
- Dữ liệu nào có thể tái tạo?
- Dữ liệu nào phải tồn tại sau restart hoặc reschedule?
- Có cần shared filesystem không?
- Backup frequency và retention là gì?
- RPO/RTO yêu cầu bao nhiêu?
- Restore có được kiểm thử định kỳ không?
- Có yêu cầu immutable backup hoặc cross-region copy không?
- Khi xóa environment, dữ liệu nào bị xóa và dữ liệu nào được giữ?

Không dùng local container filesystem làm nơi lưu dữ liệu cần durability. Với VM, không giả định disk tồn tại vĩnh viễn hoặc có backup chỉ vì nó gắn với instance.

## 12. Availability, scaling và failure handling

Runtime phải đáp ứng cách ứng dụng chịu lỗi và mở rộng.

### 12.1. Container scaling

Container orchestrator có thể scale replica theo CPU, memory, request rate, queue depth hoặc custom metric. Cần cấu hình readiness/liveness/startup probes, resource requests/limits, disruption budget và graceful termination.

Autoscaling không tự giải quyết capacity. Node pool phải có đủ headroom; nếu mọi workload scale cùng lúc, cluster có thể hết capacity hoặc provider quota.

### 12.2. VM scaling

VM workload thường scale theo instance group hoặc scale set. Thời gian boot, image pull, application startup và warm-up ảnh hưởng đến khả năng đáp ứng burst. Cần health check, rolling replacement, capacity buffer và patch strategy.

### 12.3. Managed service scaling

Managed database có thể scale compute, storage hoặc read replicas theo khả năng service. Queue có thể scale throughput hoặc partition. Nhưng mỗi service có giới hạn riêng và thay đổi tier có thể gây restart, failover hoặc chi phí tăng.

### 12.4. Failure domain

Một deployment có nhiều replica nhưng tất cả nằm cùng zone vẫn có thể mất toàn bộ khi zone gặp sự cố. Availability cần được đánh giá theo failure domain: process, node, zone, region và provider dependency.

Không mặc định multi-region luôn cần thiết. Nó tăng chi phí và độ phức tạp consistency, failover và data replication. Chọn topology theo SLO, RTO/RPO và impact của outage.

## 13. Hiệu năng và sizing

Sizing nên bắt đầu bằng quan sát tải đại diện và benchmark, sau đó điều chỉnh theo production telemetry.

Các chỉ số quan trọng:
- CPU utilization và throttling.
- Memory working set, OOM và garbage collection.
- Disk IOPS, throughput và latency.
- Network throughput, packet loss và connection count.
- Request rate, latency percentile và error rate.
- Queue depth, consumer lag và processing time.
- Database connection, query latency, lock và replication lag.

Container resource request giúp scheduler đặt workload; limit có thể gây throttling hoặc OOM nếu đặt quá thấp. VM size thường gắn với một tập vCPU/memory cố định. Managed service có thể dùng tier, provisioned IOPS, throughput unit hoặc serverless capacity.

Không chọn size chỉ dựa trên CPU trung bình. Cần xem peak, burst, tail latency, warm-up và failure mode. Dùng load test và capacity test cho workload quan trọng.

## 14. Chi phí và hiệu quả sử dụng

Mỗi mô hình có cost driver khác nhau.

| Cost driver | Container | VM | Managed service |
|---|---|---|---|
| Compute | Node capacity, requests, utilization | Instance size và uptime | Tier, vCPU, memory hoặc execution time |
| Idle capacity | Node không dùng hết | VM chạy nhàn rỗi | Minimum tier/capacity |
| Storage | Volume, image registry, ephemeral disk | OS/data disk và snapshot | Storage, backup và I/O |
| Network | Load balancer, egress, overlay | IP, bandwidth và egress | Request, endpoint và egress |
| Operations | Cluster, platform team, on-call | OS patch, image và host ops | Service config, monitoring và support |
| License | Runtime/software license | OS hoặc commercial software license | License bundled hoặc usage based |

So sánh TCO (total cost of ownership), không chỉ hóa đơn compute. Một VM có thể có giá thuê cao hơn container nhưng cần ít thay đổi ứng dụng; managed database có thể đắt hơn tự vận hành về instance price nhưng giảm trực ca, patch và failover work.

IDP nên cung cấp:
- Cost estimate trước khi tạo resource.
- Quota theo team, service và environment.
- Tagging và allocation theo owner.
- Budget alert và anomaly detection.
- Hướng dẫn rightsizing.
- Report tài nguyên idle và orphan.
- Chi phí của platform shared services được phân bổ minh bạch.

## 15. Phân chia trách nhiệm vận hành

Runtime profile phải nói rõ ai chịu trách nhiệm với từng lớp.

| Hoạt động | Container platform | VM platform | Managed service |
|---|---|---|---|
| Host/hypervisor | Platform/provider | Provider/platform | Provider |
| OS/runtime nền | OS của node do platform quản lý; user-space image do app team quản lý | Guest OS do platform hoặc VM owner quản lý | Provider |
| Application runtime | Application team với baseline platform | Application team | Application team |
| Image/package | Platform cung cấp baseline, app team build app image | Platform cung cấp golden image, owner quản lý app | Provider quản lý service software |
| Network policy | Platform cung cấp guardrail; app team khai báo nhu cầu | Platform/network team và VM owner | Provider config + platform policy |
| Data/schema | Application/data owner | Application/data owner | Application/data owner |
| Backup/restore | Tùy storage và platform profile | VM/data owner theo policy | Provider capability + customer configuration |
| Monitoring | Platform telemetry và app instrumentation | Host + app monitoring | Provider metrics + app monitoring |
| Patching | Node platform và app image pipeline | OS owner và app owner | Provider patch service; customer kiểm tra compatibility |
| Incident response | Platform và app team theo layer | VM/platform/app owners | Provider và customer theo shared responsibility |

Bảng này là điểm khởi đầu. RACI cụ thể phải được công bố cho từng runtime profile và managed service.

## 16. Runtime profile trong Internal Developer Platform

Developer không nên phải chọn hàng chục tham số cloud để chạy một service. IDP có thể cung cấp một tập profile được hỗ trợ, mỗi profile đại diện cho một hợp đồng runtime.

Ví dụ:
- standard-container: API hoặc worker stateless chạy container.
- isolated-container: container trên node pool riêng hoặc cluster boundary phù hợp.
- windows-vm: ứng dụng phụ thuộc Windows hoặc OS agent.
- linux-vm: workload cần OS-level control.
- managed-postgres: database quan hệ được quản lý.
- managed-queue: hàng đợi hoặc messaging.
- managed-object-storage: bucket với encryption và lifecycle.
- scheduled-job: batch hoặc task chạy theo lịch.
- event-function: xử lý event ngắn theo serverless model.

Một profile cần công bố:
- Workload type và use case.
- Input schema và default.
- Resource range và quota.
- Network exposure.
- Identity model.
- Storage/data policy.
- Observability baseline.
- Backup/retention nếu có state.
- Scaling và availability behavior.
- Support level và owner.
- Cost estimate.
- Version và deprecation policy.

### 16.1. Profile là hợp đồng có version

Profile thay đổi có thể làm thay đổi runtime, network, scaling hoặc security behavior. Mỗi profile cần version, changelog và compatibility rule. Dự án nên ghi profile version trong manifest hoặc catalog để biết môi trường được tạo theo baseline nào.

Không nên âm thầm thay đổi profile đang được production sử dụng. Có thể phát hành profile mới, mở migration window và tạo pull request nâng cấp cho consumer.

### 16.2. Ví dụ khai báo workload

~~~yaml
apiVersion: platform.example.internal/v1
kind: Workload
metadata:
  service: checkout-api
  owner: commerce
spec:
  runtime:
    profile: standard-container
    version: 2
  image:
    repository: registry.example.internal/commerce/checkout-api
    digest: sha256:<approved-image-digest>
  resources:
    cpu: 500m
    memory: 1Gi
  scaling:
    minReplicas: 2
    maxReplicas: 8
    metric: cpu
    targetUtilization: 65
  network:
    exposure: internal
  identity:
    mode: workload
  dependencies:
    database: managed-postgres
    queue: managed-queue
~~~

Đây là ví dụ minh họa cho platform API; schema thực tế cần validate enum, range, ownership và policy. Người dùng khai báo nhu cầu, còn platform profile chuyển các giá trị này thành cấu hình của container platform, VM hoặc provider service.

## 17. Ánh xạ yêu cầu sang cấu hình thực thi

IDP cần một lớp adapter hoặc controller để chuyển workload specification thành resource tương ứng.

Ví dụ:
- standard-container tạo deployment/service/ingress hoặc container app.
- linux-vm chọn golden image, instance family, disk và network.
- managed-postgres tạo database instance, subnet attachment, parameter group, secret reference và backup policy.
- managed-queue tạo queue/topic, retention, encryption và consumer permission.
- scheduled-job tạo cron/schedule, execution identity và retry policy.

~~~mermaid
flowchart TD
    SPEC[Workload specification] --> VALIDATE[Schema and policy validation]
    VALIDATE --> PROFILE[Resolve runtime profile and version]
    PROFILE --> PLAN[Build resource plan]
    PLAN --> APPROVAL{Approval required?}
    APPROVAL -->|Yes| REVIEW[Owner or platform approval]
    APPROVAL -->|No| APPLY[Provision through adapter]
    REVIEW --> APPLY
    APPLY --> VERIFY[Post-provision verification]
    VERIFY --> CATALOG[Register resources and dependencies]
    CATALOG --> READY[Publish runtime endpoint and status]
~~~

Adapter nên idempotent, có state bền vững và kiểm tra resource ownership trước khi update hoặc delete. Nếu provider API timeout, cần truy vấn operation status hoặc resource identity trước khi tạo lại.

### 17.1. Không để platform API phụ thuộc vào một provider cụ thể

Workload specification nên mô tả ý định ở mức có ý nghĩa với developer, ví dụ internal exposure, backup retention hoặc memory range. Adapter ánh xạ sang provider-specific setting.

Tuy nhiên, abstraction không nên che mất những khác biệt quan trọng như consistency model, failover semantics, connection limit hoặc data residency. Khi một profile không thể đáp ứng yêu cầu, IDP cần báo rõ giới hạn và hướng chọn profile khác.

## 18. Portability và mức độ phụ thuộc nhà cung cấp

Container image thường dễ di chuyển giữa môi trường hơn VM image hoặc managed service configuration, nhưng portability không tự động. Ứng dụng có thể phụ thuộc vào cloud identity, load balancer annotation, storage class, DNS, managed database extension hoặc provider-specific API.

Nên phân biệt:
- **Artifact portability:** có thể chạy cùng image hoặc binary ở nơi khác.
- **Configuration portability:** có thể chuyển cấu hình mà không viết lại nhiều.
- **Data portability:** có thể export/import dữ liệu với chi phí và downtime chấp nhận được.
- **Operational portability:** đội ngũ có thể triển khai, quan sát và xử lý sự cố ở môi trường khác.
- **Contract portability:** semantics của queue, database, identity hoặc storage tương đương.

Portability cần được đánh giá theo nhu cầu thực tế. Một dịch vụ managed có thể tạo giá trị lớn hơn chi phí lock-in; quan trọng là biết dependency nào đang được chấp nhận và có kế hoạch thoát khi cần.

### 18.1. Giảm lock-in ở ranh giới phù hợp

- Dùng adapter và interface ở những capability có nhiều provider khả thi.
- Giữ business logic độc lập với API provider khi chi phí hợp lý.
- Chuẩn hóa telemetry và identity contract.
- Dùng export/backup format có thể khôi phục.
- Ghi rõ provider-specific feature trong service catalog.
- Kiểm thử migration định kỳ cho dữ liệu quan trọng.
- Không xây abstraction quá rộng khiến mất khả năng sử dụng feature có giá trị.

## 19. Migration giữa runtime

Ứng dụng có thể bắt đầu trên VM rồi chuyển sang container; database tự vận hành có thể chuyển sang managed service; một worker có thể chuyển từ container thường sang event-driven runtime.

Migration cần đánh giá:
- Runtime dependency và OS-specific behavior.
- State và data migration.
- Network, DNS và identity.
- Observability và alert continuity.
- Performance baseline.
- Deployment/rollback strategy.
- Cost và operational ownership.
- Downtime, RPO và RTO.
- Compatibility của client, protocol và version.

### 19.1. Ví dụ chuyển VM sang container

1. Kiểm kê package, daemon, filesystem, port và OS dependency.
2. Tách cấu hình khỏi VM và chuyển sang environment/configuration source.
3. Tách persistent data khỏi local disk.
4. Đóng gói ứng dụng thành image và scan.
5. Tạo container runtime profile.
6. Kiểm thử startup, health, graceful shutdown và resource limit.
7. Chạy song song trên môi trường thử nghiệm.
8. So sánh latency, throughput và error rate.
9. Chuyển traffic theo canary hoặc weighted routing.
10. Giữ VM rollback path trong thời gian xác nhận.
11. Thu hồi VM sau khi xác minh dữ liệu và traffic đã chuyển.

Không nên containerize chỉ để chạy theo xu hướng. Nếu ứng dụng phụ thuộc sâu vào OS hoặc lợi ích vận hành không bù được chi phí thay đổi, giữ VM với golden image và patch lifecycle tốt có thể là lựa chọn hợp lý.

### 19.2. Ví dụ chuyển database tự vận hành sang managed database

Cần kiểm tra engine/version, extension, collation, replication, backup, encryption, network, authentication, connection pool và maintenance window. Chọn phương án migration như dump/restore, replication hoặc logical migration theo quy mô dữ liệu và downtime cho phép. Chạy kiểm thử consistency, cutover và rollback trước khi thực hiện production.

## 20. Kiểm thử runtime profile trước khi công bố

Một profile chỉ nên được công bố khi đã được thử trên workload đại diện và có người chịu trách nhiệm.

Kiểm tra:
- Provisioning time và time-to-ready.
- Startup/shutdown behavior.
- Resource limit và autoscaling.
- Network reachability và isolation.
- Identity và permission.
- Secret delivery và rotation.
- Logs, metrics và traces.
- Backup/restore nếu có state.
- Failure injection và recovery.
- Quota, cost estimate và billing tags.
- Upgrade, deprecation và rollback.
- Developer onboarding và documentation.

Dùng một ứng dụng mẫu để kiểm tra end-to-end: tạo service, deploy artifact, gọi dependency, xem telemetry, rotate credential, nâng version profile và retire environment. Các bài kiểm tra này cần phản ánh hành vi thực tế của profile, không chỉ kiểm tra API tạo resource trả về thành công.

## 21. Anti-patterns khi chọn runtime

### 21.1. Chọn container cho mọi workload

Workload cần kernel, driver hoặc quyền OS đặc biệt có thể khó chạy an toàn trong container chuẩn. Hãy cung cấp VM profile hoặc isolated runtime có owner rõ.

### 21.2. Dùng VM cho mọi ứng dụng vì quen thuộc

VM cho từng service có thể làm tăng chi phí OS patching, idle capacity và quản lý image. Với workload stateless có thể đóng gói, container platform thường hỗ trợ mật độ và rollout tốt hơn.

### 21.3. Tự vận hành database mà không có năng lực trực ca

Database cần backup, patch, failover, tuning, restore test và incident response. Nếu không có lý do kỹ thuật rõ, managed database có thể giảm gánh nặng vận hành.

### 21.4. Chọn managed service chỉ theo giá niêm yết

Cần tính storage, I/O, backup, data transfer, request, support tier, quota và chi phí migration. So sánh TCO theo tải đại diện.

### 21.5. Coi container là security boundary hoàn chỉnh

Container dùng chung kernel host. Cần runtime hardening, node isolation, least privilege và network policy theo threat model.

### 21.6. Đưa provider-specific detail vào mọi repository

Nếu mỗi team tự viết cấu hình cloud, platform khó nâng cấp baseline và kiểm soát drift. Dùng profile và adapter, nhưng vẫn công bố giới hạn và provider-specific behavior quan trọng.

### 21.7. Không tính storage và state

Ứng dụng có thể chạy tốt trong container nhưng mất dữ liệu khi pod reschedule nếu ghi vào local filesystem. Thiết kế storage, backup và recovery cùng lúc với runtime.

### 21.8. Chỉ kiểm tra happy path

Runtime profile cần được kiểm thử khi node mất, provider timeout, credential hết hạn, autoscaling và cleanup. Nếu không, developer sẽ phát hiện giới hạn đầu tiên trong production.

## 22. Lộ trình xây dựng runtime catalog cho IDP

1. **Kiểm kê workload:** phân loại API, worker, batch, legacy, data service và workload đặc biệt.
2. **Thu thập yêu cầu:** runtime, OS, isolation, state, scaling, availability, security và compliance.
3. **Định nghĩa profile ban đầu:** chọn một container profile chuẩn, một VM profile cần thiết và các managed service phổ biến.
4. **Công bố hợp đồng:** schema, defaults, resource range, identity, network, observability, owner và support level.
5. **Xây adapter:** ánh xạ workload spec sang provider resources với idempotency và state tracking.
6. **Tạo golden path:** template, sample app, CI/CD workflow và service catalog integration.
7. **Pilot:** triển khai trên workload đại diện, đo time-to-ready, reliability, performance và cost.
8. **Đưa guardrail vào policy:** kiểm tra resource, public exposure, data class, quota và approval.
9. **Vận hành lifecycle:** upgrade profile, patch, backup, renewal, deprecation và cleanup.
10. **Mở rộng có kiểm soát:** thêm profile khi có nhu cầu lặp lại và owner đủ năng lực hỗ trợ.

Không cần hỗ trợ mọi loại runtime ngay từ đầu. Một tập profile nhỏ, được vận hành tốt, thường tạo trải nghiệm tốt hơn một catalog nhiều lựa chọn nhưng thiếu tài liệu và ownership.

## 23. Checklist chọn runtime cho một service

- [ ] Đã mô tả workload type, execution duration và traffic pattern.
- [ ] Đã xác định state, storage, backup và recovery requirements.
- [ ] Đã kiểm tra OS, kernel, driver và license dependencies.
- [ ] Đã đánh giá isolation và threat model.
- [ ] Đã xác định network exposure, identity và secret handling.
- [ ] Đã chọn scaling signal và failure domain.
- [ ] Đã xác định SLO, RPO và RTO cần thiết.
- [ ] Đã so sánh operational responsibility và support model.
- [ ] Đã tính TCO gồm compute, storage, network, license và operations.
- [ ] Đã đánh giá provider dependency và data portability.
- [ ] Đã thử nghiệm profile trên tải đại diện.
- [ ] Đã ghi runtime profile/version vào service catalog.
- [ ] Đã có owner và quy trình upgrade, rollback, deprecation.

## 24. Nguyên tắc thực hành

- Bắt đầu từ đặc tính workload và ràng buộc vận hành trước khi chọn công nghệ.
- Dùng container cho ứng dụng có thể đóng gói và hưởng lợi từ orchestration, rollout và scale.
- Dùng VM khi cần OS/kernel control, legacy compatibility hoặc isolation phù hợp.
- Dùng managed service cho capability phổ biến khi semantics, data policy và cost phù hợp.
- Kết hợp nhiều runtime trong một hệ thống khi mỗi thành phần có yêu cầu khác nhau.
- Không xem container là security boundary hoàn chỉnh hoặc managed service là dịch vụ không cần quản trị.
- Tách application runtime khỏi stateful data service khi điều đó cải thiện durability và lifecycle.
- Công bố runtime profile có version, schema, defaults, quota, identity, network và support owner.
- Dùng adapter để chuyển workload intent thành provider resource, nhưng không che các khác biệt quan trọng.
- Đo TCO và operational burden, không chỉ giá compute.
- Kiểm thử failure, backup/restore, scaling, patching và cleanup trước khi đưa profile vào catalog.
- Ghi nhận dependency và migration path để quản lý portability và lock-in có chủ đích.

Ánh xạ đúng nhu cầu ứng dụng với container, VM hoặc managed service giúp IDP cung cấp lựa chọn runtime rõ ràng và có thể vận hành. Developer mô tả workload theo một hợp đồng nhất quán; platform chuyển hợp đồng đó thành cấu hình thực thi, identity, network, storage và telemetry; service owner hiểu phần trách nhiệm của mình. Khi profile được kiểm thử, version hóa và gắn với chi phí cùng support model, tổ chức có thể mở rộng self-service mà vẫn giữ được bảo mật, độ tin cậy và quyền tự chủ của nhóm phát triển.

