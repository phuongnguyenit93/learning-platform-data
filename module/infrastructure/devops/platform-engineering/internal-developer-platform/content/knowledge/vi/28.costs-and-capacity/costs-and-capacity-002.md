# Phân biệt chi phí nền tảng dùng chung với chi phí tài nguyên ứng dụng

Một công ty vận hành hàng trăm services trên một Kubernetes platform chung. Platform team trả tiền cho cluster, ingress, service mesh, observability, CI runners và developer portal. Các application teams cấp thêm database, cache, object storage, queue và compute cho từng service. Khi xem hóa đơn, team checkout cho rằng chi phí của họ chỉ là database và pods; platform team lại ghi toàn bộ cluster vào ngân sách của mình. Finance thấy tổng spend đúng nhưng không thể giải thích service nào tiêu thụ capacity, phần nào là chi phí nền tảng để mọi người cùng hưởng và phần nào phát sinh do một ứng dụng cụ thể.

Đây là bài toán phân biệt **chi phí nền tảng dùng chung (shared platform costs)** với **chi phí tài nguyên ứng dụng (application resource costs)**. Hai nhóm này có quan hệ với nhau nhưng không nên bị gộp hoặc đẩy toàn bộ cho một bên. Nếu tính mọi shared service vào platform overhead, application economics sẽ thấp giả tạo. Nếu chia mọi chi phí nền tảng cho ứng dụng, platform team có thể mất khả năng đầu tư vào năng lực chung. Nếu cộng cả bill node và usage pod như hai khoản riêng, tổ chức có thể double-count cùng một khoản chi phí.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những golden paths. Service catalog, templates, self-service API, guardrails, vận hành nền tảng và đo trải nghiệm developer cần cung cấp một mô hình chi phí dễ hiểu: ai sở hữu năng lực, ai tiêu thụ tài nguyên, phần nào được phân bổ và ai chịu trách nhiệm tối ưu.

Nguyên tắc cốt lõi:

> **Phân loại chi phí theo chức năng và phạm vi tiêu thụ trước khi phân bổ. Chi phí dedicated gắn trực tiếp với ứng dụng hoặc nền tảng sở hữu nó; chi phí shared được giữ thành cost pool có owner và driver rõ ràng; mỗi khoản chỉ được tính một lần trong tổng chi phí.**

## 1. Vì sao cần tách hai nhóm chi phí?

Platform và application teams nhìn cùng một hạ tầng từ hai góc khác nhau:

- **Platform team** xây dựng và vận hành năng lực dùng chung: cluster, networking, identity, CI/CD, service catalog, policy, observability và automation.
- **Application team** phát triển sản phẩm: API, workers, databases, queues, storage, caches và integrations để phục vụ nghiệp vụ.
- **Finance/FinOps** cần biết tổng chi phí, cost center, quy tắc phân bổ, budget và forecast.
- **Engineering leadership** cần biết chi phí nào tạo ra năng lực dùng chung, chi phí nào tăng theo traffic hoặc feature của từng ứng dụng.

Nếu không tách rõ:

1. Platform team có thể bị xem là “đội gây tốn tiền” vì giữ toàn bộ shared cluster bill.
2. Application teams không thấy chi phí thực của shared database, gateway, logs hoặc CI.
3. Tối ưu một ứng dụng có thể chỉ chuyển chi phí sang platform pool mà không giảm tổng spend.
4. Budget và quota không phản ánh đúng ai có thể kiểm soát quyết định tiêu thụ.
5. Các service khó so sánh vì mỗi team tính shared costs theo cách khác nhau.

Mục tiêu là **minh bạch trách nhiệm và cost drivers**, không phải tạo thêm nhiều hóa đơn nội bộ. Showback có thể đủ cho một số tổ chức; chargeback cần mức kiểm soát và độ chính xác cao hơn.

## 2. Phân biệt theo hai trục: chức năng và phạm vi tiêu thụ

Một sai lầm phổ biến là cho rằng “platform cost” đồng nghĩa “shared cost” và “application cost” đồng nghĩa “dedicated cost”. Thực tế có bốn trường hợp:

| Chức năng | Phạm vi tiêu thụ | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **Platform** | Dedicated | Control-plane database riêng, build runner chỉ phục vụ platform team. | Gắn trực tiếp vào platform cost. |
| **Platform** | Shared | Developer portal, policy engine, shared cluster control plane. | Giữ trong platform pool hoặc phân bổ một phần theo policy. |
| **Application** | Dedicated | Database riêng của orders-api, bucket riêng của một service. | Gắn trực tiếp vào application cost. |
| **Application** | Shared | Database cluster dùng chung bởi nhiều application services, shared cache. | Tạo application resource pool và phân bổ theo consumer usage. |

**Platform/application mô tả chức năng và ownership; dedicated/shared mô tả phạm vi tiêu thụ.** Hai trục này phải được lưu riêng trong metadata và cost model.

### Ví dụ

Một managed PostgreSQL cluster do platform team vận hành để cung cấp database-as-a-service là platform-managed capability. Nhưng mỗi database/schema bên trong có thể được một application service sử dụng riêng. Cluster baseline có thể là platform shared cost; compute/storage/query consumption của từng database có thể được phân bổ thành application resource costs.

## 3. Định nghĩa các nhóm chi phí

Có thể dùng taxonomy sau:

| Nhóm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Platform baseline** | Chi phí tối thiểu để cung cấp năng lực nền tảng. | Control plane, portal, minimum cluster capacity. |
| **Platform variable** | Chi phí tăng theo số consumers hoặc mức sử dụng platform capability. | Build minutes, policy requests, log ingestion do platform service tạo. |
| **Application direct** | Resource dành riêng cho một application/environment. | Dedicated DB, bucket, VM, load balancer. |
| **Application shared** | Resource thuộc một application domain hoặc pool nhưng nhiều services cùng tiêu thụ. | Shared database cluster cho một domain. |
| **Shared infrastructure** | Hạ tầng chung của tổ chức, phục vụ nhiều platform/application domains. | Transit network, central DNS, security logging. |
| **Unallocated/unknown** | Chưa xác định được owner, consumer hoặc allocation driver. | Billing line item thiếu resource mapping. |
| **Retained/idle** | Resource vẫn phát sinh chi phí dù ít hoạt động hoặc đang được giữ theo policy. | Snapshot, idle DB, incident evidence store. |

Không nhất thiết phải có đúng bảy cost centers kế toán. Đây là các **cost pools phục vụ phân tích**; mapping sang finance cost centers có thể khác theo tổ chức.

## 4. Ai sở hữu, ai vận hành và ai tiêu thụ?

Ownership không giống consumption. Platform team có thể vận hành database cluster nhưng application team tiêu thụ database. Cloud team có thể sở hữu network account nhưng platform và applications cùng dùng.

| Vai trò | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Resource owner** | Ai có quyền thay đổi/xóa resource? | Platform database team. |
| **Operator** | Ai patch, monitor, backup và xử lý incident? | Database SRE. |
| **Capability owner** | Ai định nghĩa sản phẩm/dịch vụ và SLO? | Internal platform team. |
| **Consumer** | Ai sử dụng capacity hoặc API? | orders-api, catalog-api. |
| **Cost owner** | Ai chịu trách nhiệm ngân sách và variance? | Team/cost center được finance chỉ định. |
| **Data owner** | Ai quyết định retention và xử lý dữ liệu? | Owner của domain dataset. |

Một resource có thể có nhiều consumer nhưng chỉ một resource owner. Một cost pool có thể có central budget owner và các consumer owners chịu trách nhiệm phần được phân bổ.

### Trách nhiệm phải đi cùng quyền kiểm soát

Không nên charge một team theo CPU usage nếu team đó không thể thay đổi workload requests, scale policy hoặc code gây ra usage. Ngược lại, nếu application owner có thể chọn instance tier và retention thì cần hiển thị những quyết định đó trong cost view.

## 5. Mô hình quan hệ chi phí

~~~mermaid
flowchart TB
    ORG["Organization cloud spend"]
    PLATFORM["Platform cost pools"]
    APP["Application resource pools"]
    SHARED["Organization shared infrastructure"]
    PBASE["Platform baseline"]
    PVAR["Platform variable usage"]
    ADIRECT["Application dedicated resources"]
    ASHARED["Application shared resources"]
    ALLOC["Consumer allocation"]
    ORG --> PLATFORM
    ORG --> APP
    ORG --> SHARED
    PLATFORM --> PBASE
    PLATFORM --> PVAR
    APP --> ADIRECT
    APP --> ASHARED
    ASHARED --> ALLOC
    PVAR --> ALLOC
~~~

Sơ đồ mô tả các nhóm phân tích, không hàm ý mọi platform costs đều phải phân bổ cho applications. Một số baseline có thể được giữ ở central platform budget; variable consumption có thể phân bổ theo usage.

### Mô hình chi phí tổng hợp

\[
\text{Organization total}
=\text{Platform retained}
+\text{Application direct}
+\text{Application allocated}
+\text{Org shared retained}
+\text{Unallocated}
\]

Các phần phải loại trừ overlap. Nếu một phần platform variable đã được phân bổ xuống services, nó không được cộng lần nữa trong platform retained total.

## 6. Platform baseline costs

Platform baseline là chi phí cần có để cung cấp một capability ở mức tối thiểu, ngay cả khi usage thấp.

Ví dụ:

- Control plane và developer portal luôn sẵn sàng.
- Minimum nodes hoặc reserved capacity cho shared cluster.
- Policy engine, identity integration và secrets integration.
- Catalog database, metadata store và workflow controllers.
- Baseline observability cho platform components.
- Network endpoints, gateways hoặc shared services có fixed charges.

### Ai chịu baseline?

Có ba mô hình thường gặp:

1. **Central funding:** platform budget giữ baseline vì đây là năng lực chiến lược toàn tổ chức.
2. **Consumer allocation:** chia baseline theo số services, teams, tenants hoặc tier được phục vụ.
3. **Hybrid:** giữ một phần central, phân bổ phần còn lại theo usage/capacity.

Không có mô hình duy nhất đúng. Cần xác định platform có được xem là product nội bộ với budget riêng hay được tính như shared service vào service economics.

## 7. Platform variable costs

Platform variable costs tăng theo mức sử dụng hoặc số consumers:

- CI runner minutes và build cache.
- Artifact registry storage/pulls.
- Developer portal/API requests.
- Provisioning workflow executions.
- Policy evaluations.
- Log/metrics/traces do platform components tạo.
- Shared cluster capacity được workload sử dụng.
- Support integrations hoặc managed service usage.

Nếu một application tạo nhiều builds, log volume hoặc environment provisioning hơn, cost signal có thể gắn một phần với application. Nhưng cần chọn driver phù hợp và tránh tính cùng một usage ở nhiều pools.

### Ví dụ

Một shared build platform có 10.000 runner minutes trong tháng. Team A dùng 4.000 phút, Team B dùng 3.500 phút, phần còn lại dùng cho platform maintenance và internal builds. Có thể phân bổ runner variable cost theo minutes; phần maintenance giữ ở platform baseline/operations pool theo rule công khai.

## 8. Application direct resource costs

Đây là những tài nguyên được cấp riêng cho một service hoặc environment:

- Compute instance/node pool chuyên dụng.
- Managed database instance riêng.
- Dedicated cache/queue/broker.
- Object storage bucket riêng.
- Load balancer, public IP hoặc CDN distribution riêng.
- GPU/accelerator cho một workload.
- Persistent volumes và snapshots thuộc environment.

Direct cost thường dễ attribution khi có provider resource ID và provisioning binding đáng tin cậy.

### Application direct cost formula

\[
\text{Application direct cost}_{s,e}
=\sum_{r\in R(s,e)}\text{Billed cost}_r
\]

Trong đó \(R(s,e)\) là tập resources đã xác minh thuộc service \(s\), environment \(e\) trong kỳ tính phí.

Một resource dedicated vẫn có thể chứa shared data hoặc có retention hold. Direct attribution không đồng nghĩa có quyền xóa hoặc chargeback mà không cần kiểm tra policy.

## 9. Application shared resource costs

Một resource có thể được application domain hoặc một nhóm services cùng quản lý:

- Database cluster chứa nhiều databases của cùng domain.
- Shared cache cho một nhóm services.
- Messaging cluster riêng của một product domain.
- Search cluster phục vụ nhiều services.
- Shared file/object store với namespace hoặc tenant riêng.

Chi phí có thể được chia theo:

- CPU/IO/connection/query usage.
- Storage GB-month.
- Requests/messages/bytes.
- Reserved capacity.
- Tenant-specific provisioned capacity.
- Hybrid base fee + variable usage.

Application shared resource pool khác platform shared pool ở **phạm vi sản phẩm và trách nhiệm vận hành**. Ví dụ database platform toàn công ty là platform capability; một database cluster do domain team tự vận hành cho ba services có thể là application/domain shared resource.

## 10. Shared infrastructure của toàn tổ chức

Một số khoản không thuộc riêng platform hay một application:

- Transit gateway, VPC/VNet backbone, DNS resolver.
- Enterprise identity provider và central secrets/KMS services.
- Security monitoring, audit log archive và vulnerability scanning.
- Corporate network, internet egress và private connectivity.
- Central backup, disaster recovery và compliance services.

Các khoản này có thể:

- Được giữ trong central IT/security budget.
- Phân bổ cho platform domains theo capacity hoặc account usage.
- Phân bổ trực tiếp cho applications nếu có reliable usage drivers.

Không ép mọi khoản shared infrastructure vào platform cost chỉ vì platform team là người tích hợp. Owner và beneficiary cần được xác định riêng.

## 11. Ma trận phân loại thực tế

| Hạng mục | Platform baseline/variable | Application resource | Cách nhìn gợi ý |
| --- | --- | --- | --- |
| Developer portal | Baseline platform | Không | Central platform cost. |
| Provisioning controller | Baseline + executions | Không | Baseline central; executions có thể theo consumer. |
| Shared Kubernetes control plane | Platform baseline | Không | Platform pool. |
| Worker nodes trong shared cluster | Platform-managed capacity | Workload consumption | Split platform overhead và workload allocation. |
| Dedicated application node pool | Platform operates it | Application direct | Direct application cost, operator là platform. |
| Shared database service | Database capability baseline | Per-DB consumption | Hybrid pool + consumer allocation. |
| Dedicated orders DB | Không | Application direct | Direct orders-api cost. |
| Shared ingress gateway | Platform capability | Per-service traffic | Baseline + measured variable. |
| Application-specific load balancer | Không | Application direct | Direct. |
| Central observability | Platform/shared infra | Per-service ingest/retention | Baseline + usage allocation. |
| Application debug logs | Không | Application variable | Theo ingest/retention driver. |
| CI runners | Platform capability | Per-project minutes | Baseline + variable by minutes. |
| Shared NAT gateway | Shared infrastructure | Per-service bytes/flows | Network pool allocation. |

Bảng là ví dụ. Nếu tổ chức có network platform team riêng hoặc database service do product domain quản lý, ownership mapping sẽ thay đổi.

## 12. Shared Kubernetes cluster: tách node bill, workload và overhead

Một cluster có thể được quản lý bởi platform team nhưng phục vụ nhiều applications. Hóa đơn cloud thường tính node/instance, disk, control plane, load balancer và network; nó không tự biết pod nào tiêu thụ bao nhiêu.

### Các thành phần cần tách

1. **Control plane:** chi phí quản lý cluster và control services.
2. **Node capacity:** compute instances, GPUs và attached disks.
3. **Workload consumption:** CPU/memory/GPU requests hoặc actual usage.
4. **System overhead:** daemonsets, networking agents, logging, service mesh, security agents.
5. **Idle capacity:** headroom, fragmentation và unallocated capacity.
6. **Storage/network:** PVCs, load balancers, egress, cross-zone traffic.

### Một cách phân bổ

\[
\text{Node cost}
=\text{Application workload allocation}
+\text{Platform/system overhead}
+\text{Unallocated capacity}
\]

Workload allocation có thể dùng weighted CPU/memory requests, actual usage hoặc hybrid. Phần system overhead và idle capacity phải được giữ/allocate theo policy. Không cộng pod allocation thêm lần nữa vào node bill như một invoice độc lập.

### Requests hay usage?

- **Requests:** phản ánh capacity được reserve; phù hợp khi platform phải giữ capacity theo khai báo.
- **Actual usage:** phản ánh consumption; phù hợp để tìm workload tốn tài nguyên.
- **Hybrid:** base allocation theo requests cộng variable allocation theo usage.

Nên hiển thị cả requests và usage để team thấy over-request, burst và headroom. Một service có CPU usage thấp nhưng memory request rất lớn vẫn chiếm capacity.

## 13. Ví dụ phân bổ shared cluster

Giả sử chi phí node pool trong tháng là 12.000 USD. Theo model đã thống nhất:

- 70% được phân bổ cho application workloads theo weighted requests.
- 20% giữ cho platform/system overhead.
- 10% là unallocated/idle capacity.

| Cost pool | Tỷ lệ | Chi phí |
| --- | ---: | ---: |
| Application workloads | 70% | 8.400 USD |
| Platform/system overhead | 20% | 2.400 USD |
| Idle/unallocated capacity | 10% | 1.200 USD |
| **Tổng** | **100%** | **12.000 USD** |

Trong 8.400 USD application allocation, giả sử orders-api chiếm 40%, catalog-api 35%, profile-api 25%:

| Service | Share trong workload pool | Chi phí |
| --- | ---: | ---: |
| orders-api | 40% | 3.360 USD |
| catalog-api | 35% | 2.940 USD |
| profile-api | 25% | 2.100 USD |

Đây là số liệu minh họa. Tỷ lệ 70/20/10 phải đến từ telemetry và allocation policy, không phải số cố định áp dụng mọi cluster. Tổng allocated + platform + idle vẫn phải khớp 12.000 USD.

## 14. Database-as-a-Service: platform capability và application consumption

Platform team có thể cung cấp database-as-a-service với:

- Control plane và provisioning automation.
- Shared database cluster hoặc managed instance pools.
- Backup, patching, monitoring và security baselines.
- Connection proxy, credentials và secret integration.
- Self-service database creation và deletion.

Application consumers có thể tạo database/schema và chọn tier. Cần tách:

| Cost component | Phân loại gợi ý |
| --- | --- |
| Database control plane/automation | Platform baseline |
| Minimum cluster capacity | Platform baseline hoặc shared DB pool |
| Database CPU/IO attributed to tenant | Application shared allocation |
| Dedicated instance/tier | Application direct |
| Per-database storage | Application direct/allocated |
| Central backup tooling | Platform baseline |
| Backup storage per database | Application allocation |
| Shared monitoring/maintenance | Platform overhead hoặc hybrid allocation |

Nếu database service dùng shared cluster, application teams cần thấy storage, I/O, connections và capacity share. Nếu dùng dedicated instance, direct cost có thể rõ hơn nhưng tổng utilization của fleet có thể thấp hơn.

## 15. Ingress, service mesh và network platform

Một gateway/service mesh có thể gồm:

- Gateway control plane/configuration.
- Data plane proxies.
- Shared load balancers.
- Certificates và identity integration.
- Cross-zone traffic và egress.
- Logs/traces/metrics.

Baseline control plane thường là platform cost. Data plane capacity và traffic có thể phân bổ theo requests, bytes, connections hoặc provisioned throughput. Nếu application tự tạo load balancer riêng, đó là application direct resource cost dù platform cung cấp module IaC.

Network allocation cần tránh dùng request count cho mọi loại traffic. Một request có payload 1 KB và một request stream 1 GB có cost rất khác nhau.

## 16. Observability: platform service và app-generated volume

Observability platform là shared capability, nhưng lượng logs/metrics/traces thường do từng application tạo ra.

### Phân tách cost pools

- Platform ingestion/control plane baseline.
- Shared storage/indexing capacity.
- Application log ingest GB.
- Metrics series/samples theo service.
- Trace spans/bytes và retention.
- Query volume nếu provider tính phí theo query.
- Retention extension hoặc archive per service.

Application owner cần thấy volume và retention của chính service. Platform owner chịu trách nhiệm tối ưu shared storage/indexing architecture, tiering và platform overhead.

Không nên charge application theo raw log bytes nếu platform đang ingest dữ liệu trùng lặp hoặc có overhead do collector. Cần xác định điểm đo và policy cho system-generated telemetry.

## 17. CI/CD và developer productivity platform

CI/CD là ví dụ rõ về platform baseline cộng variable consumption:

| Thành phần | Cost pool |
| --- | --- |
| CI control plane/license | Platform baseline |
| Runner fleet minimum capacity | Platform baseline |
| Build minutes theo repository/team | Application/project variable |
| Artifact storage theo project | Application/project allocation |
| Shared cache | Shared platform; chia theo storage/traffic |
| Platform maintenance builds | Platform operations |
| Deployment controller | Platform baseline |
| Per-service deployment executions | Có thể phân bổ theo execution count hoặc workload |

Không nên charge theo số pipeline đơn thuần nếu thời lượng/runner size khác nhau. Runner minutes có thể cần weight theo vCPU/RAM/GPU class.

## 18. Chọn allocation driver theo cost causation

Một driver tốt có quan hệ với nguyên nhân tạo chi phí.

| Cost pool | Driver có thể phù hợp |
| --- | --- |
| Compute/node pool | CPU/memory requests, usage, GPU-hours, pod-hours |
| Database | CPU/IO, storage GB-month, provisioned tier, connections |
| Object storage | GB-month, object requests, retrieval, replication |
| Network egress | Bytes theo source/destination/service |
| Logs | Ingested GB, indexed GB, retention days |
| Metrics | Active series, samples, retention |
| Traces | Spans/bytes, sampling volume |
| CI runners | Weighted runner minutes |
| Artifact registry | Stored GB, pulls, replication |
| Developer portal/API | Requests, active tenants, baseline capacity |
| Policy engine | Evaluations/requests hoặc central baseline |

Nếu không có telemetry đáng tin cậy, có thể dùng fixed percentage hoặc equal split tạm thời, nhưng phải ghi assumption, owner và ngày review. Không biến fallback thành quy tắc vĩnh viễn.

## 19. Fixed baseline, reserved capacity và variable consumption

Shared services thường có cả fixed và variable costs:

- Fixed baseline: minimum nodes, control plane, license, standby capacity.
- Reserved capacity: capacity được giữ cho SLO, failover hoặc burst.
- Variable consumption: requests, bytes, compute usage, storage growth.
- Idle/unallocated: capacity đã trả tiền nhưng chưa có consumer.

### Hybrid allocation

\[
\text{Consumer cost}_i
=\text{Base share}_i
+\text{Variable usage cost}_i
\]

Base share có thể theo service tier, số tenants hoặc reserved capacity. Variable cost theo usage driver. Phần idle/unallocated được hiển thị riêng hoặc giữ ở platform pool theo policy.

### Ví dụ

Shared API gateway có baseline 500 USD/tháng và variable metering 200 USD/tháng. Ba services có base share 40/30/30 và variable traffic share 50/30/20.

| Service | Base allocation | Variable allocation | Tổng |
| --- | ---: | ---: | ---: |
| orders-api | 200 | 100 | 300 USD |
| catalog-api | 150 | 60 | 210 USD |
| profile-api | 150 | 40 | 190 USD |
| **Tổng** | **500** | **200** | **700 USD** |

Đây là ví dụ. Nếu baseline được central funding, không phân bổ 500 USD xuống applications; nhưng dashboard vẫn có thể hiển thị consumer benefit mà không charge.

## 20. Tránh double counting giữa platform và application

Double counting xảy ra khi một khoản bill được đưa vào nhiều cost pools như thể là những khoản chi riêng.

Ví dụ sai:

- Cloud invoice ghi node pool 10.000 USD.
- Cost pipeline tạo thêm 7.000 USD pod usage và cộng vào tổng organization spend.
- Platform dashboard vẫn giữ 10.000 USD node cost.
- Application dashboards cộng 7.000 USD pod cost.

Pod usage là **driver phân bổ** của 10.000 USD node bill, không phải bill mới. Tổng tổ chức vẫn là 10.000 USD (cộng các khoản khác), được phân chia thành app allocations và platform/idle remainder.

### Quy tắc bảo toàn

\[
\text{Source pool cost}
=\sum \text{Consumer allocations}
+\text{Platform retained}
+\text{Unallocated remainder}
\]

Mỗi billing line item phải có một accounting treatment duy nhất trong consolidated total. Các dashboard theo persona có thể trình bày cùng một khoản ở nhiều góc nhìn, nhưng không được cộng các góc nhìn đó với nhau.

## 21. Tính application cost đầy đủ

Một service cost view nên tách:

1. Direct application resources.
2. Application shared resources.
3. Allocated platform variable costs.
4. Allocated shared infrastructure costs (nếu policy yêu cầu).
5. Unallocated/excluded amounts hiển thị riêng.

Một công thức minh họa:

\[
\begin{aligned}
\text{Application TCO}_s ={}&
\text{Direct resources}_s\\
&+\text{Shared app resources allocated}_s\\
&+\text{Platform variable allocation}_s\\
&+\text{Org shared allocation}_s
\end{aligned}
\]

Platform baseline central-funded có thể không nằm trong application TCO dùng cho chargeback, nhưng vẫn có thể được thể hiện như “platform cost supported” hoặc “fully loaded view”. Cần đặt tên view rõ ràng để không so sánh hai service dùng hai cost bases khác nhau.

## 22. Platform cost view

Platform team cần dashboard riêng để quản lý:

- Baseline cost theo capability.
- Variable cost theo consumer/service.
- Shared cluster overhead và idle capacity.
- Cost của control plane, automation, CI/CD và observability.
- Platform SLO và capacity headroom.
- Forecast và commitments.
- Unallocated cost và mapping quality.

Platform team có thể chịu trách nhiệm tối ưu node utilization, shared cache, logging pipeline và control plane. Application teams chịu trách nhiệm workload requests, log volume, DB tier và data retention của service. **Một cost pool có thể có operator và consumer khác nhau; dashboard cần phản ánh cả hai.**

## 23. Chi phí temporary environments và lifecycle

Preview/staging environments có thể tạo application direct resources và shared platform consumption:

- Dedicated DB/storage/load balancer: application direct.
- Shared cluster CPU/memory: application allocation theo workload.
- Shared ingress/observability/CI: variable allocation theo traffic/minutes/volume.
- Platform control plane: baseline platform.
- Snapshot sau cleanup: retained cost với owner/expiry.

Mỗi environment nên có owner, purpose, TTL, profile, resource inventory và cost estimate. Khi hết hạn, lifecycle controller cleanup đúng dedicated resources và gỡ bindings; shared parent resources vẫn tồn tại. Chi phí retained snapshots hoặc logs cần tiếp tục được gắn owner/cost center.

### Cost theo environment-hour

\[
\text{Environment-hour cost}
=\frac{\text{Direct + allocated costs trong kỳ}}
{\text{Số environment-hours}}
\]

Chỉ số này hữu ích khi so sánh preview profiles, nhưng cần nói rõ có bao gồm retained storage và shared baseline hay không.

## 24. Capacity planning: ai quyết định headroom?

Capacity dư không nhất thiết là waste. Platform cần headroom cho:

- Failover và node disruption.
- Autoscaling burst.
- Rolling deployments.
- Peak traffic và release events.
- Security/observability agents.
- Tenant onboarding và growth.

### Trách nhiệm

- Platform team quyết định shared pool size, resilience margin và scaling policy.
- Application team cung cấp demand forecast, requests, SLO và workload profile.
- Finance/FinOps cung cấp budget/commitment constraints.
- Engineering leadership quyết định trade-off reliability/cost.

Không nên charge toàn bộ idle headroom cho một application nếu headroom được giữ để đáp ứng platform SLO cho nhiều consumers. Có thể giữ trong platform baseline hoặc phân bổ theo reserved capacity tiers.

## 25. Showback và chargeback giữa platform và application teams

### Showback

Cho developer và service owner thấy:

- Direct resource cost.
- Shared application resource allocation.
- Platform variable allocation.
- Platform baseline được central funding.
- Unallocated/unknown cost.
- Cost drivers, usage và optimization actions.

### Chargeback

Trước khi chargeback, cần thống nhất:

- Cost basis (net, amortized, gross).
- Cost pools nào được phân bổ.
- Driver, fallback và rounding.
- Ai chịu platform baseline.
- Effective dates và owner changes.
- Dispute/appeal process.
- Finance close/reconciliation.

Chargeback không có nghĩa mọi platform cost phải chuyển sang application teams. Central funding có thể là quyết định chiến lược để khuyến khích adoption và giảm friction.

## 26. Budget và guardrails theo loại chi phí

Budget có thể tách:

- Platform baseline budget.
- Platform variable budget.
- Application direct budgets.
- Application shared pool budgets.
- Organization shared infrastructure budget.
- Unallocated remediation reserve.

IDP có thể áp dụng guardrails:

- Chọn profile theo cost tier.
- Giới hạn số preview đồng thời.
- TTL cho temporary resources.
- Approval cho GPU/large DB/long retention.
- Cảnh báo khi service variable cost vượt forecast.
- Chặn tạo resource không có owner/cost center.

Không tự động dừng production chỉ vì một budget alert. Cost guardrail phải xét SLO, incident state, business criticality và quyền của người quyết định.

## 27. Service catalog và metadata cho cost ownership

Catalog nên lưu:

- Service ID, owner team và cost center.
- Environment profiles và lifecycle policies.
- Platform capabilities consumed.
- Resource bindings và ownership class.
- Direct/shared cost treatment.
- Allocation rule IDs/versions.
- Budget owner, escalation và cost dashboard link.

Catalog là nguồn ownership/service relationships. Nó không thay thế billing system hoặc provider inventory. Nếu owner mapping stale, dashboard phải hiển thị trạng thái stale/unknown và thời điểm đồng bộ.

### Resource metadata contract

~~~yaml
serviceId: orders-api
environmentId: orders-staging
ownerTeamId: team-checkout
costCenterId: CC-042
resource:
  providerResourceId: db-628
  resourceType: managed-database
  function: application
  consumptionScope: dedicated
  operatorTeamId: team-platform-db
  costTreatment: direct
  allocationRuleRef: null
~~~

Ví dụ cho thấy application có thể do platform team vận hành nhưng chi phí resource được attribution trực tiếp cho application. Schema cần được kiểm tra ở backend; client không được tự gán costTreatment để thay đổi chargeback.

## 28. Self-service API và cost explanation

Khi developer tạo environment, IDP có thể:

1. Đọc service owner/cost center từ catalog.
2. Đọc profile và resource tiers.
3. Ước lượng direct resources.
4. Ước lượng shared platform consumption theo historical usage.
5. Hiển thị phần central-funded baseline và variable allocation.
6. Kiểm tra quota/budget.
7. Provision resources với tags/bindings.
8. Publish actual costs khi billing data được cập nhật.

### Cost estimate cần nói rõ assumptions

Một estimate nên nêu:

- Profile/tier và expected lifetime.
- Direct resources included.
- Shared cost assumptions/driver.
- Currency, cost basis và pricing snapshot date.
- Những khoản chưa tính (tax, egress, credits, retained snapshots).
- Data freshness và confidence.

Estimate là công cụ quyết định trước khi tạo resource, không phải cam kết giá cuối cùng.

## 29. Unit economics cho platform và application

Platform có thể đo:

- Cost per active service onboarded.
- Cost per successful provisioning.
- Cost per deployment.
- Cost per CI runner minute.
- Cost per environment-hour.
- Cost per developer/team supported.

Application có thể đo:

- Cost per 1.000 requests.
- Cost per successful order.
- Cost per active user.
- Cost per GB processed.
- Cost per transaction/job.

### Ví dụ

Platform team chi 18.000 USD/tháng cho capability provisioning, portal và shared automation. Trong tháng tạo thành công 600 environments.

\[
\text{Provisioning cost per environment}
=\frac{18{,}000}{600}=30\text{ USD}
\]

Đây là ví dụ minh họa và chỉ hợp lệ nếu scope 18.000 USD thực sự thuộc capability provisioning và 600 environments là denominator nhất quán. Nếu chi phí còn gồm portal, security hoặc shared cluster baseline, cần phân tách trước khi gọi đây là unit cost của provisioning.

## 30. Governance: quyết định nào thuộc platform, app và finance?

| Quyết định | Platform team | Application owner | Finance/FinOps |
| --- | --- | --- | --- |
| Shared platform architecture | Accountable | Consulted | Informed |
| Resource profile/golden path | Accountable | Consulted | Consulted |
| Application DB tier | Guardrails/operator | Accountable | Budget policy |
| Workload requests/limits | Policy/enablement | Accountable | Showback |
| Shared allocation driver | Propose/measure | Consulted | Approve financial treatment |
| Cost center mapping | Consume | Validate owner | Accountable |
| Platform baseline funding | Propose | Consulted | Approve |
| Production capacity trade-off | Joint decision | Joint decision | Budget input |
| Chargeback dispute | Evidence | Explain usage | Resolve policy |

RACI cụ thể tùy tổ chức. Bảng nhấn mạnh cần có **decision owner** cho từng loại cost pool, tránh để platform team tự đặt chargeback rules mà không có finance approval hoặc để finance tự đoán workload usage.

## 31. Chất lượng dữ liệu và reconciliation

Một mô hình chi phí cần đảm bảo:

1. Billing source total khớp invoice theo cost basis đã chọn.
2. Mỗi resource mapping có provider/account/region identity.
3. Platform/app function và dedicated/shared scope được lưu độc lập.
4. Shared allocation có driver, version và effective date.
5. Tổng consumer allocations + retained pool + unallocated bằng source pool.
6. Không có khoản bị tính hai lần giữa node bill và pod usage.
7. Owner/cost center changes được xử lý theo thời gian hiệu lực.
8. Billing corrections/credits được ghi lại.
9. Unknown/conflict có owner và remediation SLA.

### Trạng thái mapping

| Trạng thái | Ý nghĩa |
| --- | --- |
| Verified direct | Resource và owner được xác minh, gắn trực tiếp. |
| Verified shared | Consumer/usage và allocation rule được xác minh. |
| Estimated | Driver hoặc usage được ước lượng. |
| Central-funded | Chi phí được giữ ở platform/central budget theo policy. |
| Unallocated | Chưa có owner/consumer mapping. |
| Conflict | Nguồn dữ liệu mâu thuẫn. |
| Excluded | Loại theo policy có lý do và approver. |

Không đưa estimated/shared allocations vào verified direct metrics. Dashboard nên hiển thị mapping quality và freshness.

## 32. Tình huống thực tế: phân bổ chi phí shared Kubernetes và platform services

Một công ty có 12 application teams và một IDP. Platform team vận hành:

- Một Kubernetes cluster shared.
- Shared ingress và service mesh.
- Central logging/metrics/tracing.
- CI runner fleet và artifact registry.
- Developer portal, catalog và provisioning controllers.
- Một shared database service.

Application teams tạo databases, buckets, queues và workloads. Tháng này:

- Kubernetes node bill là 30.000 USD; control plane và system overhead là 4.000 USD.
- Workload weighted requests chiếm 75% node pool; phần còn lại là idle/headroom.
- Ingress có baseline 2.000 USD và traffic variable 1.000 USD.
- Logs platform có baseline 1.500 USD; application ingestion là 6.500 USD.
- CI runner fleet có baseline 1.000 USD và 4.000 USD runner minutes.
- orders-api có dedicated DB 1.200 USD và shared database usage 300 USD.
- Một bucket preview 150 USD vẫn tồn tại sau khi PR đóng.
- Finance muốn biết platform team giữ bao nhiêu chi phí và application teams chịu bao nhiêu.

### Nhiệm vụ

1. Phân loại mỗi cost pool theo function và consumption scope.
2. Tách Kubernetes node bill, control plane/system overhead, workload allocation và idle/headroom.
3. Chọn driver cho ingress baseline/traffic, logs baseline/ingest, CI baseline/runner minutes.
4. Phân biệt dedicated DB và shared DB usage của orders-api.
5. Xác định bucket preview thuộc application direct hay retained/idle và lifecycle owner.
6. Xây công thức bảo toàn tổng chi phí, không double-count.
7. Xác định platform baseline central-funded và variable costs có thể showback.
8. Định nghĩa budget owners và guardrails.
9. Chọn metrics về platform unit cost, app unit cost, allocation coverage và DX.

### Một hướng giải quyết tham khảo

Kubernetes node bill 30.000 USD là một source pool. Nếu 75% weighted requests được phân bổ cho applications, workload pool là 22.500 USD; phần còn lại 7.500 USD phải được phân tích thành system overhead và idle/headroom theo telemetry, không tự động cộng thêm 4.000 USD control plane nếu khoản đó đã nằm trong 30.000 USD. Ingress baseline 2.000 USD có thể central-funded hoặc chia theo service tier; 1.000 USD traffic variable phân bổ theo bytes/requests phù hợp. Logs baseline 1.500 USD giữ ở platform; 6.500 USD ingest phân bổ theo service volume/retention. CI baseline 1.000 USD giữ ở platform; 4.000 USD runner variable phân bổ theo weighted runner minutes. Dedicated DB 1.200 USD gắn trực tiếp orders-api; shared DB usage 300 USD là application shared allocation. Bucket preview 150 USD gắn owner orders-api nhưng cần kiểm tra TTL/retention và cleanup. Dashboard hiển thị direct, shared allocated, platform variable và central-funded baseline riêng.

**Không thể cộng mọi số liệu thành một tổng nếu chưa biết 4.000 USD control plane/system overhead có nằm trong 30.000 USD node bill hay là một line item độc lập.** Trước tiên phải xác định billing source và loại trừ overlap.

## 33. Lộ trình triển khai

### Giai đoạn 1 — Xác định taxonomy và owners

- Thống nhất platform/application/shared infrastructure cost pools.
- Phân biệt function với dedicated/shared scope.
- Xác định resource owner, operator, consumer và cost owner.
- Gắn service/team/cost-center IDs.

### Giai đoạn 2 — Direct attribution

- Ingest billing và resource inventory.
- Liên kết provider IDs với provisioning records/service catalog.
- Gắn direct application resources và platform dedicated resources.
- Tạo unallocated queue.

### Giai đoạn 3 — Shared allocation

- Chọn shared pools: Kubernetes, DB, network, observability, CI.
- Chọn driver phù hợp và đo usage.
- Tách baseline, reserved capacity, variable và idle.
- Version rules, bảo toàn tổng source cost và hiển thị confidence.

### Giai đoạn 4 — Developer-facing showback

- Hiển thị direct/shared/platform variable/central-funded costs.
- Cost estimate trong profile selection.
- Budget/quota và lifecycle alerts.
- Links tới resource inventory và allocation explanations.

### Giai đoạn 5 — Governance và tối ưu

- Finance phê duyệt chargeback policy khi data quality đủ.
- Theo dõi unit economics và capacity headroom.
- Tối ưu golden paths, profiles và shared platform architecture.
- Đo DX, reliability và actual cost savings cùng nhau.

~~~mermaid
flowchart LR
    TAX["Cost taxonomy + ownership"]
    DATA["Billing + inventory + usage"]
    DIRECT["Direct platform/app resources"]
    POOLS["Shared cost pools"]
    RULES["Baseline + variable allocation rules"]
    SHOW["Showback + budget + estimates"]
    IMPROVE["Optimize platform and application"]
    TAX --> DATA --> DIRECT --> POOLS --> RULES --> SHOW --> IMPROVE
    IMPROVE -. "review cost model" .-> TAX
~~~

## 34. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Platform cost = mọi shared cost.** | Không phân biệt network/database/application shared resources. | Phân loại theo function và consumption scope. |
| **Application cost = chỉ resource dedicated.** | Bỏ sót shared DB, cluster, logs và gateway consumption. | Phân bổ shared application/platform variable costs. |
| **Platform team trả toàn bộ cluster bill.** | App teams không thấy usage/capacity decisions. | Showback workload allocation và overhead riêng. |
| **Chia đều mọi shared costs.** | Không phản ánh cost causation. | Driver theo CPU, bytes, GB-month, runner minutes. |
| **Charge hết idle capacity cho applications.** | Phạt teams vì headroom do platform giữ cho resilience. | Tách platform reserve, workload allocation và idle. |
| **Cộng pod usage vào node bill lần nữa.** | Double counting. | Pod usage là allocation driver của node bill. |
| **Không hiển thị platform baseline.** | App TCO có vẻ thấp và thiếu bối cảnh. | Hiển thị central-funded baseline riêng. |
| **Phân bổ mọi baseline xuống teams.** | Tăng friction và có thể làm giảm adoption. | Chọn central/hybrid/consumer model có chủ đích. |
| **Operator cũng mặc định là cost owner.** | Gán sai trách nhiệm cho team vận hành. | Tách resource owner, operator, consumer và cost owner. |
| **Không xử lý retained/idle resources.** | Chi phí tồn tại sau khi workload kết thúc. | Lifecycle owner, TTL và retention accounting. |
| **Trộn estimated và verified allocations.** | Dashboard tạo cảm giác chính xác giả. | Mapping status/confidence và source lineage. |
| **Chargeback khi chưa thống nhất policy.** | Tranh chấp và mất niềm tin. | Showback trước, governance và reconciliation. |

## 35. Checklist vận hành

### Phân loại và ownership

- [ ] Platform/application/shared infrastructure được phân loại theo function.
- [ ] Dedicated/shared/retained/unallocated được phân loại độc lập.
- [ ] Resource owner, operator, consumer và cost owner được ghi rõ.
- [ ] Service, environment, team và cost center có stable IDs.
- [ ] Ownership changes có effective dates.

### Cost pools và allocation

- [ ] Platform baseline, platform variable và app direct/shared được tách.
- [ ] Kubernetes node bill, workload, system overhead và idle capacity không double-count.
- [ ] Database, network, observability và CI có drivers phù hợp.
- [ ] Shared rules có owner, version, fallback và review date.
- [ ] Tổng allocations + retained + unallocated khớp source cost.
- [ ] Central-funded baseline được hiển thị riêng.

### Developer experience và governance

- [ ] Portal giải thích direct/shared/platform variable/central-funded costs.
- [ ] Estimate, actual và forecast được phân biệt.
- [ ] Budget/quota có reason codes và exception path.
- [ ] Finance/engineering thống nhất cost basis và chargeback policy.
- [ ] Metrics theo dõi unit economics, capacity, allocation quality và DX.

## 36. Ghi nhớ

- **Platform cost và application cost mô tả chức năng/ownership; shared và dedicated mô tả phạm vi tiêu thụ.** Không gộp hai trục thành một.
- **Platform baseline** giữ năng lực tối thiểu của IDP; **platform variable** tăng theo consumers/usage.
- **Application direct resources** gắn trực tiếp với service/environment; **application shared resources** cần allocation theo usage hoặc capacity.
- **Shared infrastructure toàn tổ chức** có thể do central IT/security sở hữu, không mặc định thuộc platform team.
- **Resource owner, operator, capability owner, consumer và cost owner** có thể là các nhóm khác nhau.
- **Shared allocation cần driver theo cost causation**, rule version và fallback minh bạch.
- **Kubernetes node bill phải được phân chia thành workload, platform overhead và idle/headroom**; không cộng pod allocation như invoice mới.
- **Application TCO có thể gồm direct resources, shared app resources và platform variable allocations.** Central-funded baseline nên hiển thị riêng nếu không chargeback.
- **Tổng phân bổ phải bảo toàn source cost**, không double-count giữa các dashboard/cost pools.
- **Budget và capacity decisions phải cân bằng cost, reliability, SLO, security và DX.**
- **IDP là sản phẩm nội bộ:** cost model phải đi vào catalog, templates, self-service API, guardrails và developer workflows.

**Câu hỏi tự ôn tập:** Một tổ chức vận hành shared Kubernetes, database-as-a-service, ingress, observability và CI runners; mỗi application cũng có database, bucket và workload riêng. Hãy thiết kế **taxonomy platform baseline/variable, application direct/shared, shared infrastructure và unallocated; ownership matrix; allocation drivers; công thức Kubernetes/database/logging/CI; central-funded vs chargeback; quy tắc tránh double counting và dashboard cho developer/platform/finance**. Làm thế nào chứng minh mọi cost pool được tính đúng một lần và team có thể hành động trên phần chi phí họ kiểm soát?
