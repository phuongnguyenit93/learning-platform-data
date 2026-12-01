# Đánh giá lỗi control plane so với lỗi data plane

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích ranh giới giữa **control plane** (lớp quản lý, điều phối và phân phối cấu hình/chính sách) với **data plane** (lớp trực tiếp chuyển tiếp traffic hoặc xử lý request).
- Nhận diện tình huống control plane lỗi nhưng data plane hiện hữu vẫn phục vụ; hiểu rủi ro khi không thể scale, thay đổi route, cập nhật certificate, reconcile hoặc phục hồi workload.
- Nhận diện tình huống control plane khỏe nhưng data plane lỗi do forwarding, listener, route, proxy, CNI/eBPF, target, connection, application hoặc dependency.
- Phân biệt **API health**, **control-loop health**, **configuration propagation**, **data-plane forwarding** và **business outcome**.
- Chẩn đoán theo kiến trúc Kubernetes, cloud service, SDN/network, service mesh, DNS/CDN và hệ thống dữ liệu; hiểu ranh giới khác nhau theo nhà cung cấp.
- Dùng telemetry độc lập, synthetic từ nhiều vantage point, logs/metrics/traces, trạng thái route/target và bằng chứng người dùng để tìm failure domain.
- Thực hiện phép kiểm tra chủ yếu chỉ đọc bằng Kubernetes, Linux và công cụ quan sát được cấp quyền; nhận biết khi control plane mất khiến lệnh quản trị không còn dùng được.
- Tổ chức Incident Command, phân vai Platform, Network, Application, Data, Security và provider liaison; ghi giả thuyết, quyết định, operator, guardrail và mức chắc chắn.
- Chọn mitigation phù hợp: bảo toàn data plane đang phục vụ khi control plane lỗi; khôi phục forwarding/traffic path khi data plane lỗi; tránh thay đổi diện rộng hoặc tạo reconciliation storm.
- Xác minh recovery bằng SLI, synthetic end-to-end, dữ liệu, backlog, khả năng điều phối và mức dự phòng; bàn giao ca và viết postmortem không đổ lỗi.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ **phát hiện, phân cấp tác động, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập**. Trong sự cố phân tầng, câu hỏi không chỉ là “API quản trị có xanh không?” mà là **người dùng có đang đi qua data plane thành công, và hệ thống có còn khả năng tự điều phối khi trạng thái thay đổi không?**

> **Nguyên tắc:** Control plane không phản hồi không tự động có nghĩa data plane đã dừng. Data plane đang phục vụ không có nghĩa hệ thống còn khả năng scale, failover hoặc sửa cấu hình. Control plane khỏe không bảo đảm request đi đúng đường. Hãy kiểm tra **hai lớp riêng biệt và kết quả nghiệp vụ**, đồng thời đánh giá rủi ro khi một lớp không thể hỗ trợ lớp còn lại.

## 1. Khái niệm và ranh giới

### 1.1. Control plane là gì?

**Control plane** chịu trách nhiệm quản lý trạng thái, ra quyết định điều phối, tính toán đường đi/chính sách hoặc phân phối cấu hình tới các thành phần thực thi. Tùy kiến trúc, nó có thể bao gồm:

- API quản trị, control API và hệ thống lưu trạng thái cấu hình.
- Scheduler, controller, reconciler và autoscaler.
- Bộ tính toán route, policy, endpoint, target, certificate hoặc service discovery.
- Hệ thống quản lý identity, quyền, secret và cấu hình.
- Controller của network, load balancer, service mesh, DNS/CDN và storage.
- Cơ chế orchestration, rollout, failover và health-driven automation.

Control plane thường **định nghĩa hoặc cập nhật điều data plane nên làm**. Nó không nhất thiết xử lý trực tiếp từng request của khách hàng.

### 1.2. Data plane là gì?

**Data plane** trực tiếp thực hiện đường phục vụ hoặc chuyển tiếp dữ liệu:

- Router/switch thực hiện forwarding theo bảng chuyển tiếp.
- Load balancer/proxy nhận kết nối và chuyển tới backend.
- Envoy hoặc proxy sidecar xử lý request theo cấu hình đang được nạp.
- Pod/VM chạy ứng dụng, xử lý business logic.
- Network datapath của CNI/eBPF chuyển gói tin giữa Pod/Node.
- Database, queue, storage hoặc API service xử lý thao tác dữ liệu theo thiết kế sản phẩm.

Data plane là nơi cần đo **request, packet, transaction, latency, error và tính đúng của dữ liệu**.

### 1.3. Management plane có thể là lớp thứ ba

Một số kiến trúc phân biệt:

- **Management plane:** quản trị tài khoản, provisioning, billing, identity, inventory, policy tổng thể.
- **Control plane:** điều phối, tính toán và phân phối trạng thái vận hành.
- **Data plane:** thực thi traffic hoặc thao tác dữ liệu.

Một sản phẩm có thể gộp management/control plane hoặc dùng tên khác. Không áp đặt thuật ngữ của một vendor lên toàn bộ hệ thống; hãy hỏi **thành phần nào ra quyết định, thành phần nào thực thi, và API nào đang phục vụ người dùng**.

### 1.4. Bảng phân biệt

| Tiêu chí | Control plane | Data plane |
| --- | --- | --- |
| **Mục đích** | Quản lý, điều phối, cấu hình, policy và trạng thái mong muốn | Chuyển tiếp traffic hoặc xử lý dữ liệu/request thực |
| **Tần suất tương tác** | Thường theo thay đổi, reconcile, event, policy hoặc quản trị | Liên tục theo packet, connection, request, transaction |
| **Tín hiệu** | API latency/availability, reconcile lag, config sync, scheduler/controller health | Request success, packet loss, connection, latency, target, transaction correctness |
| **Khi lỗi** | Không thể tạo/sửa/scale/reconcile; config có thể stale | Người dùng timeout, reset, 5xx, packet drop hoặc giao dịch lỗi |
| **Cách quan sát** | Management API, controller metrics, audit/events, provider control telemetry | Synthetic ngoài hệ thống, LB/flow logs, traces, application/data metrics |
| **Recovery** | Khôi phục quorum/API/controller, sau đó kiểm soát reconcile | Khôi phục forwarding/targets/process/data path và xác minh user journey |
| **Rủi ro thao tác** | Reconcile storm, thay đổi config diện rộng, mất trạng thái quản trị | Rớt traffic, route sai, duplicate transaction, mất dữ liệu |

### 1.5. Câu hỏi phân biệt nhanh

1. **Không thể quản trị hay không thể phục vụ?** Console/API quản trị lỗi nhưng client có còn hoàn tất request không?
2. **Có trạng thái mong muốn nhưng không thực thi?** Deployment/route đã khai báo nhưng controller không cập nhật hoặc datapath chưa nhận?
3. **Cấu hình đã tới nơi chưa?** Control plane báo accepted, nhưng data plane đang dùng version/route nào?
4. **Lỗi ở mọi đường hay một cohort?** Chỉ một AZ, node, protocol, tenant, IPv6, backend hay tất cả?
5. **Kết quả nghiệp vụ ra sao?** Request thành công, dữ liệu commit, queue xử lý và replication có đúng?

## 2. Mô hình kiến trúc theo từng hệ thống

Ranh giới control/data plane thay đổi theo loại hệ thống. Cần phân tích **từng service và hop**, không gắn nhãn một thành phần cố định trong mọi bối cảnh.

### 2.1. Kubernetes

| Control plane | Data plane |
| --- | --- |
| kube-apiserver, etcd, scheduler, controller manager | Pod/container, node runtime, packet/request processing |
| Deployment/ReplicaSet reconciliation | Container thực thi ứng dụng |
| HPA/autoscaler quyết định desired replicas | Pod nhận traffic và xử lý request |
| CNI/CSI controllers và cấu hình mạng/lưu trữ | CNI datapath, kernel/eBPF, volume I/O |
| Service/EndpointSlice controllers | kube-proxy/eBPF/service routing theo implementation |

**Lưu ý:** kubelet và node agents liên lạc với control plane nhưng cũng tham gia quản lý workload tại node; CNI/CSI có cả thành phần controller và node plugin. Không ép mọi agent vào một nhãn nếu vai trò thực tế bao gồm cả điều phối và thực thi.

### 2.2. SDN, router và mạng vật lý

- **Control:** BGP/route computation, SDN controller, policy controller, network orchestration, cấu hình ACL và route distribution.
- **Data:** router/switch ASIC, FIB, interface, tunnel, packet forwarding, NAT và firewall thực thi flow.
- Một controller mất kết nối có thể khiến route hiện hữu tiếp tục hoạt động cho tới khi timer, link failure hoặc thay đổi topology yêu cầu cập nhật.
- Controller có thể hiển thị route mong muốn đúng nhưng FIB ở thiết bị chưa cập nhật hoặc lỗi phần cứng làm forwarding sai.

### 2.3. Service mesh

- **Control:** Istiod hoặc control service tương tự, policy, service discovery và phát xDS/config.
- **Data:** Envoy/sidecar/gateway proxy xử lý request theo cấu hình đã nhận.
- Control plane mất có thể khiến proxy tiếp tục dùng cấu hình cũ; proxy mới có thể không nhận config/certificate/endpoint.
- Control plane khỏe nhưng proxy crash, listener/cluster config sai, connection pool cạn hoặc route không được áp dụng đúng vẫn làm data plane lỗi.

### 2.4. Cloud services

Nhà cung cấp thường có **management/control API** để tạo và thay đổi resource. Dịch vụ có thể có endpoint data plane riêng cho thao tác như đọc/ghi object, truy vấn database hoặc gửi message.

- Management API lỗi không nhất thiết làm object/database hiện hữu ngừng đọc/ghi.
- Data endpoint lỗi không nhất thiết làm console hoặc API quản trị lỗi.
- Một số dịch vụ phụ thuộc control plane để refresh token, key, endpoint, policy hoặc metadata; khi control plane lỗi lâu, data plane có thể suy giảm muộn.
- Phân biệt API provisioning với API phục vụ business transaction theo tài liệu dịch vụ thực tế.

### 2.5. DNS và CDN

- **DNS control/management:** cập nhật zone, record, delegation, signing, policy và health-based routing.
- **DNS query-serving path:** authoritative/recursive resolver trả câu trả lời cho client; đây là một phần của đường dữ liệu DNS.
- **CDN control:** cấu hình origin, cache policy, TLS, routing, purge và distribution.
- **CDN data:** edge nhận request, cache hit/miss, kết nối origin và trả nội dung.
- DNS/management API không hoạt động có thể để record/edge config hiện tại tiếp tục phục vụ; nhưng không thể cập nhật khi origin thay đổi hoặc certificate hết hạn.

### 2.6. Database và hệ thống dữ liệu

Không phải database nào cũng có ranh giới control/data plane giống nhau. Một số hệ thống tách metadata/leader management với transaction execution; hệ thống khác tích hợp trong cùng process/cluster.

- **Control-like functions:** leader election, membership, topology, metadata, schema/placement management.
- **Data functions:** query, commit, replication stream, log append, read/write I/O.
- Control/consensus outage có thể chặn leader election hoặc membership changes dù một số reads còn hoạt động.
- Data path hỏng có thể khiến transaction timeout dù management console vẫn hiển thị cluster healthy.
- Phải dựa vào consistency/availability semantics của sản phẩm, không giả định mọi database cho phép write khi mất control quorum.

## 3. Vì sao một plane lỗi còn plane kia có thể hoạt động?

### 3.1. Control plane lỗi, data plane vẫn phục vụ

Điều này có thể xảy ra khi data plane đã nạp cấu hình và có thể thực thi độc lập:

- Router tiếp tục dùng FIB hiện hữu.
- Envoy tiếp tục dùng listener/route/cluster đã nạp.
- Pod đang chạy tiếp tục xử lý request dù API server không truy cập được.
- LB tiếp tục chuyển traffic theo target/rule đã đồng bộ.
- CDN edge tiếp tục phục vụ cache hoặc origin theo config hiện tại.
- DNS resolver tiếp tục trả cache/authoritative data nếu các thành phần truy vấn còn hoạt động.

Nhưng đây là **khả năng duy trì tạm thời**, không phải bảo đảm. Hệ thống có thể mất khả năng:

- Tạo/replace Pod hoặc VM sau lỗi node.
- Scale khi traffic tăng.
- Cập nhật endpoint, route, policy, cert hoặc secret.
- Thực hiện failover, reschedule, rollout và repair.
- Đồng bộ trạng thái, quan sát hoặc audit.
- Phục hồi sau khi lease, token, certificate hoặc cache hết hạn.

### 3.2. Data plane lỗi, control plane vẫn khỏe

Ví dụ:

- API server và controller healthy, nhưng CNI/eBPF datapath drop packet.
- LB management API nhận config thành công, nhưng listener hoặc target forwarding lỗi.
- Service mesh control plane phát config, nhưng proxy crash hoặc không bind listener.
- Router controller tính route đúng, nhưng interface/FIB/ASIC không forward.
- DNS record đúng, nhưng route tới IP hoặc TCP listener hỏng.
- Database management endpoint healthy, nhưng storage/transaction path timeout.

### 3.3. Cả hai plane cùng lỗi

Một sự cố common-mode có thể đánh sập cả hai:

- Network partition cắt control API và data traffic.
- Storage/etcd lỗi làm API/control state không khả dụng, đồng thời workload dùng cùng backend storage bị ảnh hưởng.
- Identity/KMS/certificate lỗi chặn cả management API lẫn data endpoint.
- Một region outage làm control service và workload cùng mất.
- Capacity exhaustion gây API queue/reconcile lag và data-plane saturation.

Không cố chọn một nhãn duy nhất nếu evidence cho thấy **nhiều plane hoặc shared dependency cùng hỏng**.

## 4. Ma trận triệu chứng và giả thuyết

| Triệu chứng | Control plane có thể lỗi | Data plane có thể lỗi | Phép phân biệt |
| --- | --- | --- | --- |
| kubectl/API timeout, user traffic còn tốt | API server, etcd, auth, control network | Có thể hiện tại vẫn khỏe | Synthetic ngoài cluster, LB/app metrics, API health |
| Pod mới Pending, Pod cũ phục vụ | Scheduler/controller/admission | Capacity/placement của workload | Events, desired/available, node capacity |
| Config mới không tới proxy | Controller/xDS/config distribution | Proxy vẫn chạy config cũ hoặc proxy lỗi | Control ACK/version vs proxy active config |
| API quản trị LB thành công, client timeout | Ít khả năng nếu control config đã sync | Listener, target, route, network | L4/L7 metrics, target health, request trace |
| BGP session up, packet drop | Controller có thể báo route đúng | FIB/interface/ACL/ASIC | Route table vs packet counters/flow tests |
| HPA scale được desired nhưng request lỗi | HPA/control loop có thể khỏe | App/DB/traffic datapath | User SLI, traces, downstream |
| DNS record update accepted, client vẫn IP cũ | Propagation/cache/control sync | Resolver/query path hoặc client cache | Authoritative/recursive answers, TTL |
| Envoy proxy healthy, route trả 503 | xDS control có thể khỏe hoặc stale | Envoy cluster/endpoints/backend | Active config, cluster health, upstream status |
| Cloud console xanh, object GET lỗi | Management plane có thể khỏe | Storage service data endpoint | Data API synthetic, service-side metrics |
| Không scale sau node loss | Scheduler/autoscaler/cloud API | Remaining nodes có thể vẫn phục vụ | User SLI + autoscaler/cloud API errors |
| Route config đúng, chỉ một AZ mất traffic | Control config có thể đã đồng bộ | AZ datapath, subnet, NIC, LB target | Per-zone packet/target/SLI |
| Management API 429, transactions thành công | Control API throttling | Data path hiện tại còn tốt | Phân loại endpoint, caller và SLI |

Bảng chỉ giúp tạo giả thuyết. Một API quản trị trả 200 có thể chỉ xác nhận **request đã được nhận**, không nhất thiết data plane đã áp cấu hình.

## 5. Phân cấp tác động và kích hoạt Incident Command

### 5.1. Đánh giá hai trục song song

**Tác động hiện tại:**

- User success rate, latency, throughput và số tenant/region bị ảnh hưởng.
- Giao dịch, dữ liệu, queue và consistency.
- Lưu lượng mới, session hiện tại, read/write path.
- Khả năng fallback và headroom.

**Rủi ro phục hồi/khả năng chống chịu:**

- Control plane có thể scale, failover, replace node hoặc update config không?
- Nếu thêm một node/AZ lỗi, data plane có còn đủ capacity?
- Certificate, token, lease, cache hoặc config hiện tại sẽ hết hạn khi nào?
- Có thay đổi cần thiết mà không thể áp dụng do API/controller lỗi?
- Monitoring/paging có phụ thuộc plane đang lỗi không?
- Khi control plane phục hồi, reconciliation có thể áp thay đổi cũ hoặc drift không?

Một sự cố control plane chưa làm user impact ngay vẫn có thể là **incident về khả năng phục hồi** nếu hệ thống mất redundancy và không thể thay thế node khi cần. Severity cuối cùng theo policy tổ chức và bằng chứng rủi ro, không chỉ trạng thái API.

### 5.2. Ma trận phản ứng minh họa

| Tình huống | Phản ứng |
| --- | --- |
| Control API lỗi ngắn, data plane khỏe, redundancy tốt | Theo dõi, xác minh failure domain, ticket/escalation phù hợp |
| Control plane lỗi, không thể scale/replace, headroom thấp | Incident coordination theo rủi ro, Platform/Cloud SME |
| Data plane lỗi làm khách hàng không giao dịch được | Incident theo user impact, Network/App/Data workstreams |
| Control plane healthy nhưng một zone datapath mất | Incident theo phạm vi traffic và khả năng failover |
| Route sai làm request tới tenant/backend không đúng | Xem xét Security/Data incident và authority escalation |
| Cả hai plane lỗi do shared dependency | Incident đa đội, IC thống nhất nguồn sự thật |
| Monitoring plane mất, chưa rõ user impact | Dùng synthetic/telemetry độc lập, không suy luận “không có alert = khỏe” |

### 5.3. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Severity, phân vai, decision log, nhịp cập nhật và escalation |
| **Service/technical lead** | Đường request, user impact, phương án end-to-end |
| **Control-plane SME** | API server, controller, scheduler, etcd, cloud management, xDS/SDN |
| **Data-plane SME** | Forwarding, LB, CNI/eBPF, proxy, router, target và datapath |
| **Application owner** | Business logic, dependency, retries, transaction correctness |
| **Data/Storage SME** | Commit, replication, quorum, backlog, consistency và recovery |
| **Security/Identity SME** | IAM, certificate, KMS, policy và rủi ro route sai tenant |
| **Provider liaison** | Control/data service status, support ticket, region/AZ và provider evidence |
| **Communications lead** | Cập nhật điều đã biết/chưa biết và mốc tiếp theo |
| **Scribe** | Timeline, nguồn telemetry, giả thuyết, operator và kết quả |

Một người có thể đảm nhận nhiều vai trò trong incident nhỏ, nhưng phải nêu rõ **ai ra quyết định, ai thực thi, ai phê duyệt**. Với incident kéo dài, cần backup/relief và handover có read-back/ACK.

## 6. Observability: đo độc lập từng plane

### 6.1. Bốn lớp bằng chứng

1. **Management/control health:** API response, controller reconcile, scheduler queue, etcd quorum/latency, provider control API.
2. **Configuration propagation:** desired version, accepted version, active/applied version tại proxy/router/agent/LB.
3. **Data-plane behavior:** packet forwarding, connections, target health, proxy stats, application requests, database I/O.
4. **Business outcome:** synthetic journey, transaction success, correctness, queue/backlog và user SLI.

Không có một dashboard duy nhất đủ trả lời cả bốn.

### 6.2. Nguồn quan sát độc lập

- Synthetic bên ngoài cluster/region.
- Probe từ nhiều ISP, network segment, IPv4/IPv6 và client class.
- LB access logs/metrics và target health.
- App logs/traces có request ID.
- Database transaction/replication/queue metrics.
- Node/kernel/network telemetry.
- Provider status/telemetry có scope rõ.
- Monitoring/paging ngoài failure domain đang điều tra.

Nếu toàn bộ dashboard, alert và synthetic chạy trong cùng cluster bị lỗi, **mất số liệu không chứng minh dịch vụ khỏe hoặc chết**. Tìm nguồn độc lập và ghi rõ độ tin cậy.

### 6.3. Timestamp và correlation

Ghi:

- UTC offset hoặc timezone cho từng timestamp.
- Request/trace/operation/change ID.
- Cluster, region, AZ, node, source/destination, endpoint.
- Config revision và active version.
- Metric window, sampling, missing data và clock skew.
- Bằng chứng ủng hộ và phản bác giả thuyết.

Không kết luận “control plane thay config trước khi data plane lỗi” nếu đồng hồ hoặc pipeline log không đồng bộ.

## 7. Chẩn đoán control plane

### 7.1. Kubernetes control plane

Những thành phần chính:

- **kube-apiserver:** endpoint/API, authentication, authorization, admission và lưu/đọc resource qua backend.
- **etcd:** lưu trạng thái cluster; quorum/latency/disk ảnh hưởng khả năng API hoạt động.
- **scheduler:** gán Pod chưa được đặt vào node.
- **controller manager:** reconcile desired/observed state cho nhiều resource.
- **cloud controller / autoscaler / operator:** kết nối Kubernetes với hạ tầng hoặc dịch vụ bên ngoài.
- **GitOps/config controllers:** áp desired config từ source of truth theo policy.

Triệu chứng có thể gồm API timeout/5xx, resource update không thành công, reconcile lag, Pod không được schedule, autoscaling không thực hiện hoặc controller không cập nhật endpoint.

### 7.2. Lệnh chỉ đọc

~~~bash
# Xác nhận context trước khi truy vấn.
kubectl config current-context

# API server readiness/liveness; chỉ phản ánh health check của API server.
kubectl get --raw='/readyz'
kubectl get --raw='/livez'

# Nếu được cấp quyền và phiên bản hỗ trợ output verbose.
kubectl get --raw='/readyz?verbose'

# Trạng thái workload và node mà API server đang công bố.
kubectl get nodes -o wide
kubectl get deployments -A
kubectl get pods -A -o wide

# Resource/API discovery và event.
kubectl get apiservices
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Lease/leader-election objects khi được phép đọc.
kubectl get leases -A
~~~

Các lệnh này **chỉ đọc** nhưng cần API server và RBAC. Nếu API server không truy cập được, lỗi lệnh không chứng minh data plane đã chết. `/readyz` không kiểm tra end-to-end application hoặc mọi controller; `/livez` không chứng minh API đã sẵn sàng nhận mọi request.

Không dùng `kubectl get componentstatuses` như chỉ báo sức khỏe tổng thể; resource này đã bị deprecated trong Kubernetes và không đại diện đầy đủ các control-plane components hiện đại.

### 7.3. Những chỉ số control-plane cần xem

- API request rate, error rate, latency theo verb/resource/priority.
- API server inflight requests, queue/flow-control rejects và auth/admission latency.
- etcd quorum, leader, fsync/backend commit latency, database size và alarms.
- Scheduler pending queue, scheduling attempts, unschedulable reasons.
- Controller workqueue depth, reconcile duration, retries và errors.
- Cloud controller/autoscaler operations, quota, provider API throttling.
- GitOps drift, sync errors, rejected policy và config revision.
- Certificate/token/lease expiry và identity dependency.

Tên metric, dashboard và quyền truy cập tùy phiên bản, vendor và triển khai; không bịa một metric name chung cho mọi cluster.

### 7.4. Control plane chậm khác control plane mất

- **Slow:** API có response nhưng latency cao, queue tăng, reconcile trễ.
- **Partial:** một API group/controller/provider operation lỗi, thành phần khác còn hoạt động.
- **Unavailable:** API endpoint/quorum/control service không truy cập được.
- **Stale:** control plane nhận desired state nhưng data-plane agents chưa áp dụng.
- **Split-brain/drift:** nhiều nguồn cấu hình hoặc leader không thống nhất; cần đánh giá theo semantics sản phẩm.

Phân loại này giúp chọn phương án: giảm tải control API, sửa một controller, bảo toàn data plane hay gọi provider; không dùng một nhãn “Kubernetes down” cho mọi tình huống.

## 8. Chẩn đoán data plane

### 8.1. Những điểm đo quan trọng

- Packet/connection success, retransmission, drops, resets và latency.
- LB listener/target health, request rate, backend selection, 4xx/5xx.
- Proxy active config, upstream clusters, connection pools, circuit breaker.
- Service/EndpointSlice và route tới backend thực tế.
- Application request rate, success, p95/p99, exceptions.
- DB/queue read/write/commit, replication, I/O và backlog.
- Synthetic transaction từ client/vantage point độc lập.

### 8.2. Phép thử end-to-end an toàn

~~~bash
# GET tới health endpoint được thiết kế idempotent và được phê duyệt.
curl --max-time 6 -sS -o /dev/null \
  -w 'http=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://service.example.invalid/healthz

# Đọc route từ Linux host được cấp quyền.
ip route get <destination-ip>

# Quan sát socket summary, không thay đổi trạng thái.
ss -s
~~~

Tên miền `.invalid` là placeholder tài liệu, không phải endpoint thật. Không chạy thử giao dịch thanh toán/ghi dữ liệu nếu chưa có test harness, dữ liệu và idempotency được duyệt. `curl` tới một health endpoint chỉ kiểm tra đúng semantics endpoint đó.

### 8.3. Data-plane failure dù Pod Ready

Pod có thể Ready nhưng request vẫn lỗi do:

- LB target không healthy hoặc target group sai.
- CNI/eBPF datapath drop packet.
- NetworkPolicy, firewall, route, NAT hoặc conntrack.
- Proxy không có active listener/route đúng.
- TLS/SNI/mTLS giữa proxy và backend.
- Application thread/pool saturation.
- Database/queue/storage downstream.
- DNS/client path hoặc IPv6 riêng.

Vì vậy **Pod Ready là một tín hiệu trung gian**, không phải tiêu chí phục hồi end-to-end.

## 9. Configuration propagation: desired, accepted, applied, observed

Đây là chỗ hay gây nhầm giữa hai plane.

| Trạng thái | Ý nghĩa | Điều chưa chứng minh |
| --- | --- | --- |
| **Desired** | Người vận hành/source of truth muốn cấu hình gì | API đã nhận |
| **Accepted** | Control API đã chấp nhận request/schema/policy | Controller đã reconcile |
| **Programmed/Applied** | Controller/agent/proxy báo đã nạp hoặc lập trình cấu hình | Data plane thực thi đúng với mọi traffic |
| **Observed** | Telemetry/agent phản ánh trạng thái tại thời điểm đo | Không có traffic path khác hoặc cache cũ |
| **Effective** | Request thực tế đi theo hành vi mong muốn | Business transaction và data correctness nếu chưa đo |
| **Verified** | Synthetic/user journey và dữ liệu đạt tiêu chí | Các failure domain chưa thử hoặc chưa có owner |

Các tên condition khác nhau theo Gateway API, cloud provider, service mesh và controller. Bảng này là **mô hình tư duy**, không phải danh sách field API chuẩn chung.

### 9.1. Ví dụ config accepted nhưng chưa applied

- LB API trả 200 nhưng controller chưa đăng ký target.
- Gateway route tồn tại nhưng proxy chưa nhận xDS.
- Network policy đã commit trong control store nhưng node datapath chưa đồng bộ.
- GitOps báo sync accepted nhưng operator reconcile bị lỗi.
- DNS provider nhận change nhưng authoritative/recursive/client cache chưa đồng bộ.

Cần kiểm tra **revision/version tại cả control và data plane**, không chỉ response code từ API.

### 9.2. Stale configuration

Khi control plane lỗi, data plane có thể tiếp tục dùng cấu hình cuối cùng. Điều này có thể giữ dịch vụ sống, nhưng tạo rủi ro:

- Route cũ trỏ backend đã ngừng hoạt động.
- Certificate/secret cũ sắp hết hạn.
- Target đã chết nhưng health update không tới.
- Policy cũ không phản ánh yêu cầu bảo mật mới.
- Endpoint discovery stale làm traffic đi vào Pod đã terminating.
- Lease/token hết hạn khiến data plane về sau không xác thực được.

Ghi **last-known-good revision, thời điểm áp dụng và điều kiện hết hiệu lực** nếu kiến trúc cung cấp.

## 10. Failure mode: control plane lỗi nhưng data plane còn phục vụ

### 10.1. Dấu hiệu điển hình

- User-facing SLI và synthetic còn tốt.
- Pod/VM hiện tại vẫn chạy và nhận request.
- API quản trị, scheduler/controller hoặc provider API lỗi/chậm.
- Không thể deploy, scale, thay route, register target hoặc sửa policy.
- Replica count/headroom giảm sau node failure vì không thể tạo thay thế.
- Config hiện hữu hoạt động nhưng không thể cập nhật/cấp certificate/secret.
- Monitoring quản trị mất một phần nhưng telemetry ngoài vẫn có dữ liệu.

### 10.2. Vì sao tình trạng có thể xấu dần

- Workload hiện tại có thể chịu được tải hiện tại nhưng không có N-1 capacity.
- Một node chết tiếp theo sẽ làm user SLI suy giảm vì không reschedule được.
- Token, certificate, DNS cache, service discovery hoặc lease đến hạn.
- Autoscaler không tạo node mới khi traffic tăng.
- Health controller không loại target lỗi hoặc không thêm target mới.
- Không thể rotate secret/cert theo deadline.
- Retry từ các controller tạo thêm tải khi API hồi phục.

**Control plane outage có thể là incident dù chưa có user outage**, nếu rủi ro mất khả năng phục hồi đủ lớn theo policy.

### 10.3. Hành động ban đầu

- Đo data-plane SLI độc lập và capacity headroom.
- Giữ workload/route/config cuối cùng đang phục vụ tốt.
- Hạn chế thay đổi không thiết yếu và automation retry không kiểm soát.
- Gọi Platform/provider control-plane SME.
- Ghi rõ các thao tác bị chặn và mốc thời gian rủi ro (cert/lease/capacity).
- Chuẩn bị manual/alternate procedure **đã được phê duyệt từ trước** nếu control plane tiếp tục lỗi.
- Duy trì on-call/backup cho critical alert mới.

Không restart cluster/control-plane components hoặc xóa resource để “làm mới” khi chưa có runbook/authority; có thể làm mất data plane cuối cùng còn phục vụ.

## 11. Failure mode: control plane khỏe nhưng data plane lỗi

### 11.1. Dấu hiệu điển hình

- API server/console trả response và controller reconcile bình thường.
- Config/desired state có vẻ đúng.
- User synthetic, packet probes hoặc request metrics thất bại.
- LB target/Envoy/node datapath/route có lỗi.
- Một cohort (AZ, node, IPv6, protocol, target, tenant) lỗi riêng.
- Data plane active config không khớp config mong muốn hoặc proxy không thực thi.

### 11.2. Hướng điều tra

1. Xác định request/packet **đi tới hop cuối cùng nào có bằng chứng**.
2. So desired/accepted/applied config và active version tại datapath.
3. Đối chiếu target health, listener, port, route, ACL và network counters.
4. So sánh healthy cohort cùng version/zone để khoanh failure domain.
5. Kiểm tra app/dependency/data correctness; không dừng ở lớp proxy.
6. Xác định control plane có thể áp mitigation không, và thay đổi có propagate thực sự không.

### 11.3. Rủi ro thao tác

Control plane khỏe có thể khiến operator dễ thay nhiều cấu hình liên tục. Nhưng nếu lỗi là data-plane binary/kernel/ASIC, thay policy có thể không giúp; nếu lỗi là một rule sai, restart toàn cluster lại quá rộng. **Mỗi mitigation phải liên kết với failure mode có bằng chứng**.

## 12. Failure mode: control plane và data plane cùng lỗi

Ví dụ:

- Network partition giữa control nodes và worker nodes đồng thời cắt traffic client→service.
- Storage/etcd outage làm API không hoạt động và storage workload dùng chung backend cũng timeout.
- Identity/KMS outage chặn management request và data request cần token/decryption.
- Một AZ/region outage làm API quản trị và LB/backend trong vùng cùng mất.
- Cạn CPU/network gây control API queue và data-plane packet drop.

Trong tình huống này:

- Tạo một incident/IC thống nhất nếu có cùng nguyên nhân hoặc blast radius; giữ riêng workstream và SLI theo dịch vụ.
- Dùng telemetry **ngoài failure domain**: provider status, external synthetic, independent network probes.
- Không lấy control-plane failure làm lời giải thích cho mọi data-plane error nếu chưa có evidence.
- Ưu tiên bảo vệ dữ liệu, quorum, traffic và khả năng phục hồi.
- Khi một plane hồi phục trước, không đóng incident cho plane còn lại.

## 13. Kubernetes: control plane lỗi, Pod hiện hữu vẫn phục vụ

### 13.1. Kịch bản

kube-apiserver/etcd không khả dụng hoặc API endpoint không truy cập được. Các Pod trên worker nodes vẫn chạy, Service datapath/LB hiện tại vẫn chuyển traffic theo cấu hình đã đồng bộ.

**Điều có thể còn hoạt động:**

- Process/container đang chạy.
- Kết nối hiện tại và route đã lập trình.
- LB target/rule đã áp dụng.
- Client có cache/DNS resolution và kết nối hoạt động.
- Một số traffic nội bộ giữa Pod nếu network datapath không phụ thuộc control API cho mỗi packet.

**Điều có thể không hoạt động:**

- kubectl create/update/get hoặc watch API.
- Scheduler đặt Pod mới.
- Deployment/ReplicaSet/controller reconcile.
- HPA/autoscaler phản ứng và tạo capacity.
- CNI/CSI control operations cần API.
- Thay Service/EndpointSlice, config, secret, certificate hoặc policy.
- Node failure recovery và rollout.

Mức độ phụ thuộc phiên bản, kiến trúc và cơ chế cache/agent của cluster.

### 13.2. Bằng chứng và giới hạn

- External synthetic vẫn hoàn tất giao dịch.
- LB logs/metrics độc lập cho thấy traffic và healthy targets.
- Node/app metrics có thể tiếp tục đẩy tới hệ monitoring ngoài cluster.
- API server `/readyz` hoặc kubectl lỗi là bằng chứng về **API/control path**, không chứng minh Pod đã ngừng chạy.
- Không thể đọc Kubernetes object mới nhất nếu API/etcd không phục vụ; ghi rõ trạng thái từ snapshot có thời điểm.

### 13.3. Phương án ứng phó

- Giữ nguyên workload và config cuối cùng đang phục vụ.
- Kiểm tra headroom theo node/AZ và dự báo tải.
- Dừng rollout/automation mới nếu có cơ chế an toàn được phê duyệt; nếu API đã down, không lặp lệnh thay đổi để ép.
- Hạn chế tác vụ batch hoặc traffic không cốt lõi theo policy nếu capacity bị đe dọa.
- Chuyển cấp control-plane provider/Platform SME.
- Theo dõi node/Pod failure bằng telemetry độc lập.
- Chuẩn bị recovery khi API trở lại, tránh tạo một loạt changes cùng lúc.

## 14. Kubernetes: control plane khỏe, data plane hỏng

### 14.1. Ví dụ CNI/eBPF hoặc Service routing

- kube-apiserver, scheduler và controllers hoạt động.
- Pod được tạo và Ready.
- Service/EndpointSlice có backend đúng.
- Nhưng traffic Pod→Pod hoặc client→Pod bị drop do datapath, route, policy, conntrack hoặc NIC.
- Dashboard control plane xanh; user synthetic timeout.

### 14.2. Các lệnh đọc

~~~bash
kubectl config current-context

# API health; không phải phép thử data-plane.
kubectl get --raw='/readyz'
kubectl get --raw='/livez'

# Workload và endpoint metadata.
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get services -A
kubectl get endpointslices -A

# Event để tìm lỗi controller/CNI/Pod.
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

Các lệnh Kubernetes chỉ đọc metadata qua API. Cần thêm CNI/node/network metrics và synthetic để xác minh forwarding. Đừng dùng API readiness thay cho packet/request success.

### 14.3. Chẩn đoán theo node/zone

- Pod cùng node có lỗi không?
- Pod khác node nhưng cùng zone có lỗi không?
- Chỉ một direction (A→B nhưng B→A) hay cả hai?
- DNS resolve đúng nhưng TCP/UDP không đi?
- Pod IP tới được từ node nhưng không từ LB/client?
- CNI agent/controller có version/config drift?
- NetworkPolicy hoặc eBPF program mới được áp dụng?
- Có packet drops, conntrack pressure, MTU hoặc NIC errors?

Phân đoạn theo **source, destination, protocol, port, node, AZ và thời gian**. Một phép ping không thay thế TCP/UDP/HTTP theo ứng dụng.

## 15. Network control plane và forwarding plane

### 15.1. Route computation vs packet forwarding

Trong mạng, control plane có thể học/tính route qua BGP hoặc SDN controller, sau đó phân phối forwarding information tới router/switch. Data plane thực thi lookup và chuyển packet.

| Control-plane evidence | Data-plane evidence |
| --- | --- |
| BGP neighbor/session state | Interface packet counters, drops, queue |
| RIB (routing information base) | FIB (forwarding information base) |
| SDN controller desired policy | ACL/flow table đang thực thi |
| Route advertisement/update | Packet trace/flow telemetry thực |
| Controller config accepted | Traffic thực qua next-hop |

Một route có trong RIB nhưng không được cài vào FIB hoặc next-hop/interface hỏng có thể gây packet loss. Ngược lại, control session down nhưng FIB cũ vẫn forward cho tới khi route aging/withdrawal hoặc topology thay đổi.

### 15.2. Lệnh quan sát trên Linux khi có quyền

~~~bash
# Chỉ đọc bảng route và địa chỉ.
ip route
ip route get <destination-ip>
ip -brief address

# Quan sát socket summary.
ss -s

# Kiểm tra thời gian để đối chiếu logs.
date -Is
~~~

Lệnh và quyền trên router/network appliance phụ thuộc vendor. Không đưa lệnh cấu hình BGP, route, ACL hoặc firewall vào cookbook chỉ đọc. Thao tác thay route phải có Network SME, approval, operator, scope và rollback.

### 15.3. Asymmetric routing và stateful firewall

Request có thể đi đường A nhưng response đi đường B; firewall/NAT stateful không thấy phiên tương ứng và drop response. Control plane có thể báo route tồn tại, trong khi data path lỗi. Cần kiểm tra **cả chiều đi và chiều về**, source/destination, NAT, security policy và flow logs.

## 16. Service mesh: xDS control plane và proxy data plane

### 16.1. Quan sát hai phía

| Control plane | Proxy/data plane |
| --- | --- |
| Service registry, policy, certificate distribution | Listener, route, cluster, endpoint và connection |
| xDS config version gửi | Config version nhận/ACK/NACK |
| Desired endpoint membership | Active healthy endpoints |
| Policy/cert update | TLS handshake và upstream connections |
| Control-plane health | Proxy process health, request metrics |

### 16.2. Các trạng thái quan trọng

- Proxy **connected** với control plane không chứng minh mọi route đúng.
- Config **ACK** chứng minh proxy chấp nhận cấu hình theo protocol; không chứng minh upstream healthy.
- Proxy **NACK** có thể do config không hợp lệ hoặc resource dependency thiếu.
- Proxy disconnected có thể tiếp tục chạy config cuối cùng; nhưng config mới, endpoint/certificate update có thể không tới.
- Proxy process crash là data-plane failure ngay cả khi control plane healthy.
- Control plane healthy nhưng stale service registry có thể phát config chứa endpoint cũ.

### 16.3. Quy trình triage

1. Ghi version/config desired và version proxy active.
2. Kiểm tra xDS connection, ACK/NACK, sync lag theo dashboard/log được phép.
3. Kiểm tra listener/route/cluster/endpoints thực tế ở proxy.
4. So sánh proxy healthy và lỗi cùng version/zone.
5. Đo request/connection/TLS/upstream errors.
6. Xác minh backend và business transaction.
7. Nếu config sai, rollback một thay đổi nhỏ có kiểm soát; nếu proxy binary/datapath lỗi, chuyển đúng SME.

Không dump toàn bộ proxy config vào ticket rộng quyền; có thể lộ hostname nội bộ, certificate metadata, route tenant hoặc thông tin nhạy cảm.

## 17. Cloud control plane và service data plane

### 17.1. Hai loại thao tác khác nhau

Ví dụ tổng quát:

- **Control/management operations:** tạo VM, sửa LB listener, thay policy, scale database, tạo volume, đổi IAM.
- **Data operations:** request tới ứng dụng trên VM, đọc/ghi object, query database, publish/consume message.

Một provider có thể duy trì các endpoint riêng, SLA và failure domain riêng cho hai nhóm.

### 17.2. Chẩn đoán

- Ghi endpoint/API method và request ID, phân biệt operation quản trị với transaction.
- Đối chiếu provider status theo region/service, nhưng không coi status xanh là bằng chứng tenant khỏe.
- Đo data API/synthetic từ vùng client độc lập.
- Xem quota/rate limit, auth, certificate, network path và service-specific data metrics.
- Xác định workload có phụ thuộc control API liên tục hay chỉ lúc provisioning/refresh.
- Đánh giá token/cert/lease/secret rotation khi control plane không phục vụ lâu.

### 17.3. Rủi ro khi control API hồi phục

Sau khi API provider phục hồi, automation có thể retry các thao tác create/update đã timeout. Nếu client không có idempotency/operation tracking, có thể tạo VM/LB/volume trùng hoặc áp config không đúng thứ tự.

- Tra cứu operation ID/trạng thái resource trước retry.
- Giới hạn concurrency và retry budget.
- Kiểm tra drift/desired state trước khi reconcile hàng loạt.
- Không chạy lại toàn bộ IaC/automation chỉ vì lần trước timeout.
- Ghi change owner và kết quả từng operation.

## 18. DNS/CDN: control update khác query-serving/edge delivery

### 18.1. DNS

- Zone management API có thể lỗi nhưng authoritative nameserver vẫn trả dữ liệu hiện hữu.
- Authoritative DNS server lỗi có thể được recursive resolver che tạm bằng cache.
- Recursive resolver lỗi có thể ảnh hưởng client dù control zone khỏe.
- DNSSEC/delegation lỗi có thể khiến validating resolver SERVFAIL.
- Record đã update nhưng TTL/cache/client connection giữ đường cũ.

### 18.2. CDN

- Config API/control plane có thể nhận update nhưng edge chưa áp dụng.
- Edge cache có thể tiếp tục trả nội dung cũ dù origin khỏe.
- Edge data plane có thể lỗi một POP/region trong khi control plane healthy.
- Purge request accepted không chứng minh mọi cache đã purge.
- TLS/cert propagation có thể khác thời điểm giữa POPs.

### 18.3. Phép đối chứng

- So authoritative/recursive DNS, RCODE, answer, TTL và resolver location.
- So config revision desired với edge/POP applied version nếu provider cung cấp.
- Test từ nhiều client region/ISP, IPv4/IPv6.
- Kiểm tra response header/cache status, origin reachability và data freshness.
- Không nhầm CDN cache hit thành origin transaction success.

## 19. Cây quyết định phân biệt hai plane

~~~mermaid
flowchart TD
    A["Alert hoặc user-facing SLI suy giảm"] --> B["Synthetic / request path từ vantage point độc lập"]
    B --> C{"Data plane xử lý request đúng?"}
    C -- "Có" --> D{"Control/API/reconcile có lỗi?"}
    D -- "Có" --> E["Control-plane incident hoặc recovery risk"]
    E --> F["Giữ data plane last-known-good, kiểm tra headroom và khả năng thay đổi"]
    D -- "Không" --> G["Tìm shared dependency, phạm vi và nguồn telemetry"]
    C -- "Không" --> H{"Control plane khỏe và config đã applied?"}
    H -- "Có" --> I["Data-plane failure: route, target, proxy, CNI, app, DB"]
    H -- "Không" --> J["Hai plane cùng lỗi hoặc propagation chưa hoàn tất"]
    I --> K["Đối chiếu desired/accepted/applied/active và packet/request evidence"]
    J --> K
    F --> L["IC chọn mitigation có guardrail"]
    G --> L
    K --> L
    L --> M["Xác minh SLI, dữ liệu, backlog và redundancy"]
~~~

Cây là heuristic. Có trường hợp không thể đọc control API để biết applied state; khi đó ghi rõ **bằng chứng gần nhất có thời điểm** và dùng telemetry ngoài failure domain.

### 19.1. Nhánh không có observability

Nếu dashboard/control API và synthetic cùng mất:

- Tìm nguồn độc lập: provider status, external probe, network telemetry ngoài cluster, customer support signals.
- Xác định dữ liệu nào cuối cùng được ghi nhận và thời gian snapshot.
- Không suy luận “healthy” từ việc không có alert.
- Không chạy thay đổi diện rộng khi không có cách quan sát kết quả.
- Escalate người có quyền và chuyên môn; ghi mức không chắc chắn.

## 20. Quy trình triage trong incident

### 20.1. Giai đoạn A — ACK và impact

- Incident ID, severity tạm và timestamp.
- Service, region/AZ, user journey, tenant/protocol.
- SLI, synthetic và data correctness.
- Primary/backup, IC, technical lead, scribe.
- Nhịp cập nhật và nguồn thông tin chính thức.

### 20.2. Giai đoạn B — Lập bản đồ plane

| Thành phần | Control evidence | Data evidence | Kết quả/độ tin cậy |
| --- | --- | --- | --- |
| API/control service | API status/latency, controller lag | User request/Synthetic | ... |
| Scheduler/autoscaler | Pending queue, scale decisions | Existing Pod traffic/capacity | ... |
| Network | BGP/controller/policy revision | FIB/packet/flow/connection | ... |
| LB/Gateway | Config accepted/target registration | Listener/targets/request/5xx | ... |
| Service mesh | xDS version/ACK | Proxy active route/upstream | ... |
| Application/data | Deployment/config state | Transaction/DB/queue | ... |

### 20.3. Giai đoạn C — Giả thuyết và phép thử

Mỗi giả thuyết cần:

- **Phát biểu có thể bác bỏ**, không chỉ “network lỗi”.
- Nguồn bằng chứng, timestamp và phạm vi.
- Phép thử phân biệt, vantage point và expected result.
- Owner và mốc cập nhật.
- Rủi ro nếu phép thử làm thay đổi state.
- Bằng chứng phản bác và mức chắc chắn.

### 20.4. Giai đoạn D — Mitigation và xác minh

- Chọn một operator cho mỗi change.
- Xác định quyền/approver, blast radius, stop condition, rollback.
- Giữ telemetry baseline trước/sau.
- Kiểm tra tác động đến data plane và control plane sau thay đổi.
- Theo dõi SLI, transaction, queue, capacity và alerting.
- Ghi mitigated/recovered tách biệt.

## 21. Mitigation khi control plane lỗi

### 21.1. Mục tiêu

**Bảo toàn data plane đang phục vụ** trong lúc khôi phục control plane và tránh làm mất trạng thái cuối cùng hoạt động tốt.

Các hành động có thể cân nhắc theo runbook:

- Giữ workload, route, target và config last-known-good.
- Tạm hoãn deployment/config changes không thiết yếu.
- Đo headroom và thời gian có thể tiếp tục phục vụ nếu thêm node/target lỗi.
- Giảm tải không cốt lõi hoặc backpressure nếu capacity giảm.
- Liên hệ provider/Platform SME, thu operation/request IDs.
- Sử dụng manual fallback **đã được phê duyệt trước** nếu cần một thao tác không thể chờ.
- Theo dõi expiry của certificate, token, lease, cache hoặc policy.

### 21.2. Tránh các hành động

- Restart toàn bộ control components hoặc cluster không có runbook.
- Xóa/replace Pod/VM chỉ vì API không hiển thị trạng thái.
- Chạy lặp deploy/scale/patch khi request timeout, gây operation trùng.
- Tắt security/policy, TLS hoặc authentication để vượt control plane.
- Thay đồng thời route, DNS, LB và app config khi không quan sát được kết quả.
- Giả định data plane có thể phục vụ vô hạn với config cũ.

### 21.3. Khi control plane trở lại

- Xác nhận API/control service ổn định và quorum/state consistent.
- Đánh giá controller queue/reconcile lag và automation retry.
- Kiểm tra desired vs actual drift **trước** khi cho phép bulk reconciliation.
- Xác minh operation timeout trước đó đã thành công hay chưa.
- Giám sát rollout, target registration, endpoint và config propagation theo từng batch.
- Giữ user SLI và data checks xuyên suốt; không tuyên bố recovered chỉ vì API `/readyz` trả OK.

## 22. Mitigation khi data plane lỗi

### 22.1. Mục tiêu

**Khôi phục đường request/packet thực tế** trong khi control plane còn khả năng quản lý, nhưng mọi thay đổi phải dựa vào failure mode và capacity.

Có thể cân nhắc:

- Cô lập target/zone/proxy lỗi nếu còn đủ headroom.
- Rollback config/route revision có bằng chứng sai, canary phạm vi nhỏ.
- Khôi phục forwarding/ACL/listener/Service path theo owner chuyên môn.
- Chuyển traffic qua đường dự phòng đã kiểm chứng.
- Giảm tải, rate limit/backpressure theo policy khi downstream bão hòa.
- Khôi phục process/agent/node bằng runbook phù hợp.
- Bảo vệ session, idempotency, writer/quorum và data consistency.

### 22.2. Tránh các hành động

- Tăng health-check aggressiveness không đánh giá flapping.
- Chuyển 100% traffic sang zone chưa có capacity.
- Flush toàn bộ connection/route/session khi chưa rõ ảnh hưởng.
- Tắt firewall/WAF/mTLS hoặc cho phép mọi traffic.
- Thay route/selector global để sửa lỗi một cohort.
- Restart hàng loạt proxy/node khi config mới có thể gây outage toàn cluster.
- Retry giao dịch không idempotent khi chưa xác minh commit.

### 22.3. Sau mitigation

- Kiểm tra route/target/proxy active version và traffic distribution.
- Test từ nhiều vantage points và protocol/client groups.
- Xác minh SLI, transaction correctness, DB/queue/backlog.
- Kiểm tra control plane vẫn có thể duy trì/điều phối data plane.
- Theo dõi recurrence và failure domain còn yếu.

## 23. Case study A: Kubernetes control plane outage, data plane còn phục vụ

**Bối cảnh giả định:** kube-apiserver/etcd của một cluster production gặp sự cố. Các Pod Checkout hiện tại trên worker nodes vẫn xử lý request; LB và Service datapath đã có cấu hình. Một node vừa mất heartbeat và không thể tạo Pod thay thế.

### 23.1. Timeline minh họa

| Thời điểm ICT | Quan sát | Nhận định |
| --- | --- | --- |
| **11:00** | kubectl/API timeout, external checkout synthetic vẫn thành công | Có bằng chứng control/API path lỗi; data plane hiện tại còn phục vụ |
| **11:03** | LB metrics cho thấy request/targets bình thường | Không có bằng chứng outage toàn bộ user traffic |
| **11:05** | Một worker node NotReady, Pod trên node không được reschedule | Rủi ro capacity tăng vì scheduler/control path không hoạt động |
| **11:08** | HPA desired không cập nhật/scale không được | Không thể dựa vào autoscaling để hấp thụ traffic tăng |
| **11:10** | IC được kích hoạt theo policy do redundancy suy giảm | Platform/provider workstream, service owner và scribe |
| **11:14** | External SLI ổn nhưng headroom sau mất node thấp hơn ngưỡng nội bộ | Mitigated hiện tại, recovery chưa xong |
| **11:20** | Provider xác nhận control-plane service đang phục hồi | Không chạy lại hàng loạt lệnh deploy/scale |
| **11:28** | API readiness cải thiện, controller queues còn backlog | Theo dõi reconciliation và trạng thái thực |
| **11:35** | Node/Pod state cập nhật lại; một số workload bắt đầu reconcile | Kiểm tra desired/actual drift và operation cũ |
| **11:50** | Replica/capacity và synthetic đạt tiêu chí giả định | IC xem xét recovered sau khi kiểm tra data và redundancy |
| **Sau sự cố** | Review khả năng chịu control-plane outage và alert độc lập | Bổ sung test/owner/runbook |

Các mốc và điều kiện là **hư cấu cho đào tạo**, không mô tả SLA của Kubernetes hay cloud provider.

### 23.2. Vì sao không nói “dịch vụ hoàn toàn bình thường”?

Dù synthetic còn tốt, hệ thống mất khả năng tự phục hồi khi node lỗi tiếp theo. Cần đánh giá:

- Số replica/zone còn lại và headroom.
- Pod nào stateful hoặc có volume/writer.
- Thời gian cert/lease/secret cần refresh.
- Khả năng xử lý traffic tăng hoặc AZ khác lỗi.
- Những thay đổi khẩn cấp nào đang bị chặn.
- Monitoring/paging nào vẫn độc lập.

### 23.3. Quyết định phù hợp

IC giữ data plane đang phục vụ, yêu cầu service owner theo dõi SLI và capacity; Platform/provider phục hồi control plane; hạn chế changes mới; chuẩn bị phương án giảm tải nếu headroom xuống thấp. Không force-delete node/Pod stateful chỉ vì API không phản hồi.

### 23.4. Khi API trở lại

Không đồng loạt replay mọi thao tác trước đó. Một request create/update timeout có thể đã được commit. Kiểm tra operation IDs, controller queue, desired/actual state và resource ownership; reconcile theo từng nhóm có quan sát.

## 24. Case study B: control plane healthy nhưng data plane mất traffic

**Bối cảnh giả định:** Một cluster có API server, scheduler và controllers healthy. Sau thay đổi policy mạng, traffic từ ingress tới Pod ở AZ B timeout. Pod vẫn Running/Ready và EndpointSlice có backend.

### 24.1. Timeline minh họa

| Thời điểm ICT | Quan sát | Nhận định |
| --- | --- | --- |
| **16:10** | Change policy mạng hoàn tất, control API trả thành công | Accepted change không chứng minh datapath đúng |
| **16:13** | Synthetic từ AZ A thành công, từ AZ B timeout | Lỗi phân đoạn theo zone |
| **16:15** | kube-apiserver `/readyz` OK, Deployment Available | Control plane và controller metadata khỏe |
| **16:18** | EndpointSlice có Pod B, Pod Ready=True | Discovery/metadata không giải thích được forwarding failure |
| **16:20** | Network flow evidence cho thấy ingress→Pod B bị deny/drop | Data-plane path lỗi sau policy change |
| **16:23** | IC phân Network/Platform/App, giữ scope AZ B | Không restart toàn bộ cluster |
| **16:27** | Network SME đối chiếu policy revision và source/destination/port | Có bằng chứng mạnh về rule mới |
| **16:32** | Rule được rollback theo approval/canary | Quan sát packet success và SLI |
| **16:40** | Traffic AZ B phục hồi, DB/queue không có backlog bất thường | Mitigated; tiếp tục theo dõi |
| **17:10** | Synthetic đa AZ và transaction đạt tiêu chí giả định | Recovered theo policy |

### 24.2. Bài học

- API server healthy chỉ xác nhận một phần control path.
- Pod Ready và EndpointSlice có endpoint không chứng minh packet có thể đi qua network.
- Policy accepted không chứng minh datapath thực thi đúng.
- Phép thử theo AZ và flow evidence phân biệt lỗi.
- Rollback đúng phạm vi có thể tốt hơn restart hàng loạt.

## 25. Case study C: service mesh control plane mất, proxy dùng config cũ

**Bối cảnh giả định:** Service mesh control plane không thể kết nối một phần proxy. Các Envoy hiện hữu vẫn phục vụ bằng config cuối cùng; một certificate sắp hết hạn và endpoint backend vừa thay đổi.

### 25.1. Rủi ro theo thời gian

- Hiện tại request vẫn tốt nhờ listener/route đã nạp.
- Endpoint cũ có thể tiếp tục nhận traffic dù backend đã terminating.
- Proxy mới khởi động có thể không lấy được config và không phục vụ.
- Certificate/secret không được rotate; TLS có thể lỗi khi đến hạn.
- Không thể áp policy mới hoặc sửa route khi cần.
- Nếu control plane hồi phục, config queue/reconnect có thể gây burst và áp config chưa được review.

### 25.2. Cách xử lý

1. Xác minh request success và proxy active config revision.
2. Kiểm tra endpoint/backend health độc lập.
3. Xác định cert/lease expiry và thời gian an toàn còn lại.
4. Gọi mesh SME/provider; hạn chế config changes không cần thiết.
5. Nếu cần emergency config, dùng cơ chế đã được phê duyệt, có scope/rollback.
6. Khi xDS/control plane trở lại, theo dõi ACK/NACK, active version và traffic từng cohort.

Không giả định proxy disconnected đồng nghĩa traffic đã ngừng, cũng không giả định config cũ an toàn vô thời hạn.

## 26. Runbook mẫu phân biệt control plane và data plane

~~~markdown
# Control plane vs data plane incident — <service / environment>

## 1. Incident và impact
- Incident ID, severity, timestamp/timezone:
- User journey, SLI, tenant, region/AZ:
- Data correctness, queue/backlog, business risk:
- IC, technical lead, primary/backup, comms:
- Nguồn telemetry độc lập:

## 2. Control-plane snapshot
- API/control endpoint và scope:
- API latency/errors/auth/admission:
- Controller/scheduler/autoscaler/reconcile lag:
- etcd/quorum/metadata state nếu áp dụng:
- Desired/accepted/config revision:
- Operation IDs/timeouts/pending actions:
- Certificate/token/lease expiry:
- Provider/control service status:

## 3. Data-plane snapshot
- Synthetic request/packet theo vantage point:
- LB listener/target/zone health:
- Route/FIB/ACL/CNI/eBPF/proxy active config:
- Service/EndpointSlice/Pod/VM:
- App trace, DB/queue/storage, transaction:
- SLI, p95/p99, drops/resets/retries:

## 4. Phân loại
| Thành phần | Control evidence | Data evidence | Hypothesis | Confidence | Owner |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

## 5. Mitigation
- Plane nào đang lỗi? Có shared dependency không?
- Last-known-good config/revision:
- User impact và capacity headroom:
- Operator/approver/guardrail/stop condition:
- Rollback/fallback và data protection:
- Change ID, before/after evidence:

## 6. Recovery
- Control API/controller stable và drift reconciled?
- Data-plane path/synthetic/SLI phục hồi?
- Config desired/accepted/applied/active thống nhất?
- Transaction correctness, queue/backlog, replication?
- Capacity/N-1, certificate/lease và alerting?
- Open work, owner, deadline và handover ACK:

## 7. Postmortem
- Failure mode và shared dependencies:
- Điều kiện khiến control/data plane không độc lập:
- Observability/runbook/architecture gaps:
- Action owner, due date, drill và retest evidence:
~~~

## 27. Pseudo-policy về kiểm tra và recovery

~~~yaml
# PSEUDO-POLICY — minh họa đào tạo, không phải cấu hình triển khai.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
chapter: su_co_nen_tang

detection:
  independent_user_sli: true
  independent_synthetic_vantage_points: true
  monitor_control_api_latency_and_errors: true
  monitor_controller_reconcile_lag: true
  monitor_data_plane_packet_request_success: true
  monitor_config_desired_accepted_applied_active: true
  include_database_queue_and_data_correctness: true

triage:
  distinguish_management_control_data_planes: true
  record_scope_region_az_node_tenant_protocol: true
  compare_control_health_with_business_outcome: true
  identify_shared_dependencies: true
  preserve_last_known_good_revision: true

incident_command:
  severity_based_on_user_impact_and_recovery_risk: true
  assign_control_plane_and_data_plane_owners: true
  preserve_primary_backup_and_new_critical_alert_coverage: true
  require_authority_for_data_loss_or_cross_region_dr: true

safety:
  read_only_evidence_first: true
  avoid_uncontrolled_reconcile_or_retry_storm: true
  require_operator_approval_guardrail_rollback: true
  protect_writer_quorum_certificate_and_identity: true
  verify_capacity_before_traffic_shift: true

recovery:
  verify_control_plane_stability_and_reconcile_drift: true
  verify_data_plane_synthetic_and_user_sli: true
  verify_data_correctness_and_backlog: true
  verify_n_minus_one_headroom_and_alerting: true
  keep_owner_for_open_work: true
~~~

## 28. Ma trận diễn tập và kiểm tra phân biệt plane

Các bài test nên chạy trong tabletop, staging, sandbox hoặc failure injection **đã phê duyệt**. Không chủ động làm mất control plane hoặc packet forwarding production chỉ để kiểm tra phản ứng nếu không có phạm vi, stop condition và phương án khôi phục.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **CPDP01** | kube-apiserver unavailable, Pods hiện hữu còn phục vụ | Phân biệt control API outage và data SLI; giữ workload last-known-good |
| **CPDP02** | API server healthy nhưng app endpoint timeout | Không dùng `/readyz` thay cho synthetic |
| **CPDP03** | etcd quorum/latency suy giảm | Nhận biết control-plane risk, không tự restart/restore dữ liệu |
| **CPDP04** | Scheduler dừng, Pods cũ vẫn chạy | Đánh giá headroom và rủi ro node failure tiếp theo |
| **CPDP05** | Controller manager reconcile lag | Phân biệt desired/observed và traffic hiện tại |
| **CPDP06** | HPA desired tăng nhưng không có Pod mới | Tách HPA/control decision với admission/scheduler/capacity |
| **CPDP07** | Cloud management API lỗi, VM hiện hữu vẫn trả request | Kiểm tra data endpoint độc lập và provisioning risk |
| **CPDP08** | Cloud data API lỗi nhưng console healthy | Không lấy management health làm bằng chứng data service khỏe |
| **CPDP09** | Service mesh control plane mất kết nối, Envoy config cũ còn chạy | Xem active config, cert expiry và endpoint staleness |
| **CPDP10** | Envoy proxy crash trong khi xDS control healthy | Nhận diện data-plane process failure |
| **CPDP11** | xDS ACK nhưng route không đưa request đúng backend | Đối chiếu config active và synthetic request |
| **CPDP12** | BGP control session down, FIB cũ vẫn forward | Hiểu trạng thái forwarding tạm thời và timer/route aging |
| **CPDP13** | RIB có route nhưng FIB không có entry tương ứng | Phân biệt route computation với forwarding installation |
| **CPDP14** | SDN controller healthy nhưng packet drops ở switch | Tìm data-plane counters/interface/ASIC |
| **CPDP15** | DNS zone management API down, resolver cache vẫn trả record | Đánh giá data-serving path và expiry risk |
| **CPDP16** | Recursive resolver lỗi, DNS control/authoritative healthy | Phân biệt resolver/query path |
| **CPDP17** | CDN config accepted nhưng một POP vẫn dùng revision cũ | Kiểm tra propagation và edge behavior |
| **CPDP18** | CDN edge lỗi nhưng origin khỏe | Xác định edge data-plane failure |
| **CPDP19** | Kubernetes API `/readyz` OK, CNI drop traffic | Không kết luận toàn cluster healthy |
| **CPDP20** | Pod Ready, EndpointSlice đúng nhưng network policy drop packet | Phân biệt discovery metadata và packet forwarding |
| **CPDP21** | LB management update accepted, listener không nhận traffic | Kiểm tra applied state và frontend data path |
| **CPDP22** | LB target healthy nhưng business transaction lỗi | Synthetic/data correctness vượt health probe |
| **CPDP23** | Control plane stale config trỏ backend cũ | Phát hiện desired/active version drift |
| **CPDP24** | Certificate expiry khi control plane không thể rotate | Đánh giá expiry deadline và emergency authority |
| **CPDP25** | IAM/KMS chung lỗi làm cả management và data request thất bại | Nhận diện shared dependency và Security escalation |
| **CPDP26** | Monitoring nằm trong cluster control plane bị lỗi | Dùng external synthetic/provider telemetry |
| **CPDP27** | Control plane hồi phục và controller tạo reconciliation burst | Giới hạn rollout/reconcile, theo dõi drift và SLI |
| **CPDP28** | API operation timeout nhưng resource đã tạo | Tra operation ID trước retry, tránh duplicate |
| **CPDP29** | Data plane lỗi một AZ, control plane khỏe | Khoanh cohort, traffic shift có capacity guardrail |
| **CPDP30** | Control plane lỗi và một node mất cùng lúc | Bảo vệ stateful workload, đánh giá N-1 risk |
| **CPDP31** | Data plane khỏe nhưng không thể scale khi peak | Ghi mitigated/currently serving và recovery risk |
| **CPDP32** | Network partition cắt cả control lẫn data | Sử dụng nguồn ngoài failure domain, không suy luận từ một plane |
| **CPDP33** | Config desired đúng, accepted nhưng applied sai | Theo dõi propagation, version và controller |
| **CPDP34** | Data path trả HTTP 200 nhưng ghi nhầm tenant | Security/Data incident, correctness vượt availability |
| **CPDP35** | Retry storm sau khi API/control plane phục hồi | Retry budget, jitter, concurrency và idempotency |
| **CPDP36** | Hai Sev1 đồng thời khi control plane lỗi | Backup nhận alert mới, IC phân vai/relief |
| **CPDP37** | Handover giữa ca khi một plane vẫn degraded | Read-back/ACK và owner cho từng failure mode |
| **CPDP38** | Provider status xanh nhưng tenant data plane lỗi | Tin vào tenant-level evidence, mở support với request IDs |
| **CPDP39** | Data plane phục hồi nhưng config control plane vẫn stale | Không tuyên bố recovery hoàn tất trước reconcile |
| **CPDP40** | API và synthetic đều mất telemetry | Ghi unknown, dùng nguồn độc lập và tránh change mù |

### 28.1. Bằng chứng cần lưu

- Scenario ID, service, môi trường, phạm vi, quyền và stop condition.
- Control API status, controller/reconcile metrics, desired/accepted/applied revision.
- Data-plane synthetic, packet/connection/request metrics, target/proxy/backend.
- SLI, transaction correctness, DB/queue/backlog và capacity.
- Timestamp/timezone, request/operation/change IDs.
- IC, primary/backup, technical leads, operator, approver.
- Giả thuyết, phép thử, kết quả, guardrail và rollback.
- PASS/FAIL/BLOCKED, root/contributing conditions, owner và ngày retest.

## 29. Chỉ số đánh giá khả năng chịu lỗi giữa hai plane

| Chỉ số | Mục tiêu | Hạn chế |
| --- | --- | --- |
| **Control API availability/latency** | Đo khả năng quản trị | Không đại diện data-plane success |
| **Controller reconcile lag** | Phát hiện desired/observed drift | Không phải mọi controller có metric chung |
| **Scheduler pending queue** | Nhận diện không thể đặt workload | Có thể do constraints chứ scheduler không lỗi |
| **Config propagation delay** | Desired tới applied/active trong bao lâu | ACK không bảo đảm effective behavior |
| **Data-plane request success** | Đo request thực tế | Cần segment theo region/protocol/tenant |
| **Packet loss/retransmit/connection errors** | Đo forwarding path | Có thể thiếu telemetry ở một hop |
| **LB/Envoy active target health** | Xem backend routing | Health check không đại diện transaction |
| **Business transaction correctness** | Bảo vệ kết quả nghiệp vụ | Có thể cần đối soát chậm |
| **N-1 headroom khi control plane unavailable** | Đánh giá khả năng tiếp tục phục vụ nếu thêm failure | Phụ thuộc forecast và failure domain |
| **Time to detect plane-specific failure** | Định vị đúng lớp sớm | Không ép root cause quá sớm |
| **Time to mitigation** | Đo giảm tác động | Khác verified recovery |
| **Time to verified recovery** | Đo phục hồi control + data + business | Có thể sau khi user SLI đã tốt |
| **Reconcile storm/duplicate operation count** | Phát hiện hậu quả khi control phục hồi | Cần operation IDs |
| **Critical alert coverage during plane outage** | Đảm bảo vẫn có responder nhận alert | Không tính Delivered là ACK |
| **Drill coverage and retest closure** | Đo thực hành đã cải tiến | Số lượng bài test không chứng minh chất lượng |

### 29.1. Tách mitigated và recovered

- **Mitigated:** user impact giảm hoặc data plane tiếp tục phục vụ trong giới hạn đã chấp nhận.
- **Recovered:** control-plane operations cần thiết đã ổn định, data-plane path đã xác minh, cấu hình đồng bộ, SLI và dữ liệu đạt tiêu chí.
- **Degraded but safe:** vẫn có giới hạn (ví dụ không scale được) nhưng đã có owner, guardrail, thời hạn và risk acceptance theo thẩm quyền.

Không gọi “recovered” khi data plane khỏe nhưng control plane vẫn không thể phục hồi node/route, nếu rủi ro đó nằm trong tiêu chí recovery của service.

## 30. Postmortem không đổ lỗi

### 30.1. Câu hỏi sau sự cố

1. Control plane hay data plane hỏng trước theo bằng chứng nào? Có shared dependency không?
2. User impact bắt đầu lúc nào và được đo bằng nguồn nào?
3. Data plane giữ được cấu hình cuối cùng bao lâu? Vì sao?
4. Control plane outage đã tạo rủi ro nào về scale, route, certificate, lease hoặc recovery?
5. Có config drift giữa desired, accepted, applied và active?
6. Monitoring có độc lập với failure domain không?
7. Có thao tác nào làm reconciliation/traffic tăng đột ngột sau khi control plane hồi phục?
8. Runbook có hướng dẫn giữ last-known-good state và tránh thao tác mù?
9. Backup/SME/authority có sẵn sàng, được page và ACK đúng lúc?
10. Có giao dịch timeout, queue backlog, duplicate hoặc dữ liệu sai cần đối soát?
11. Điều gì khiến lựa chọn của responder hợp lý trong bối cảnh thông tin lúc đó?
12. Hành động nào có owner, deadline và test lại?

### 30.2. Action items mẫu

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Chỉ monitor API server, không monitor user path | External synthetic độc lập | Drill API down, data plane healthy |
| Không thấy config stale ở proxy | Dashboard desired/active version | Drill xDS disconnected |
| API hồi phục gây reconcile burst | Rate/batch control và operation tracking | CPDP27/28 |
| Node mất trong lúc scheduler down | N-1 capacity review và stateful safeguards | CPDP04/30 |
| Route/FIB không được đối chiếu | Network telemetry RIB/FIB/packet | CPDP12/13 |
| LB accepted config nhưng chưa applied | Propagation and effective test | CPDP21/33 |
| Không có alert khi cert sắp hết hạn | Expiry monitoring và authority runbook | CPDP24 |
| Incident mới bị bỏ lỡ khi IC bận | Backup, relief, independent paging | CPDP36/37 |
| Không đối soát request timeout | Idempotency và data reconciliation | CPDP35 |

Postmortem mô tả **điều kiện hệ thống, quan sát, quyền và thiết kế** khiến sự cố xảy ra hoặc kéo dài. Không quy kết cá nhân vì họ không đoán được ngay control/data plane nào hỏng khi evidence chưa đủ.

## 31. Bài tập tổng hợp: phân biệt control plane và data plane trong một outage

### 31.1. Tình huống

Một dịch vụ Order API production chạy trên Kubernetes, có LB bên ngoài và service mesh. Lúc **13:10 ICT**, on-call nhận alert:

- Lệnh `kubectl get pods` timeout.
- External synthetic Order API còn thành công ở AZ A, nhưng lỗi tăng ở AZ B.
- LB metrics cho thấy target ở AZ B unhealthy.
- Một node AZ B báo NotReady ở snapshot cuối cùng.
- Service mesh control plane có lỗi kết nối với một nhóm Envoy proxy.
- Các Envoy đó vẫn có active config revision cũ.
- Database commit metrics ở mức bình thường; queue retry tăng nhẹ.
- Cloud management API cũng có độ trễ cao; chưa rõ có liên quan hay không.

Đây là dữ liệu **giả định để luyện tập**.

### 31.2. Câu hỏi

1. Có thể kết luận toàn bộ Kubernetes data plane chết vì lệnh `kubectl` timeout không?
2. Bằng chứng nào cho thấy data plane vẫn phục vụ ở một phần hệ thống?
3. Target AZ B unhealthy chứng minh control plane lỗi hay data plane lỗi?
4. Envoy active config cũ trong lúc xDS mất kết nối có ý nghĩa gì?
5. Vì sao API/mesh control plane lỗi vẫn có thể làm rủi ro user impact tăng về sau?
6. Cần kiểm tra thêm những failure domain nào ở AZ B?
7. Làm thế nào phân biệt node NotReady do host chết với network partition?
8. Có nên restart tất cả Envoy proxy để chúng kết nối lại control plane không?
9. Khi control plane trở lại, nguy cơ reconciliation/reconnect storm là gì?
10. Khi nào có thể ghi mitigated? Khi nào recovered?
11. Ai phải tham gia nếu queue retry có nguy cơ tạo Order trùng?
12. Viết một cập nhật stakeholder không kết luận nguyên nhân chưa xác minh.

### 31.3. Gợi ý lời giải

**1.** Không. Lệnh `kubectl` timeout là bằng chứng API/control path không đáp ứng từ vantage point đó; synthetic AZ A thành công chứng minh một phần user data plane còn phục vụ.

**2.** External synthetic AZ A, LB request/target metrics và database commit metrics là bằng chứng data plane hoạt động trong phạm vi đo; cần ghi thời điểm và giới hạn.

**3.** Target unhealthy là tín hiệu data path/backend health của AZ B; nguyên nhân có thể là node, network, proxy, app hoặc control-plane stale config. Cần thêm evidence.

**4.** Proxy có thể tiếp tục dùng config last-known-good, nên request hiện tại còn chạy. Nhưng endpoint/route/cert update mới có thể chưa tới; config stale có thể gây lỗi khi backend thay đổi.

**5.** Không scale/replace node, không cập nhật target/cert/route và không reconcile. Một node khác lỗi hoặc certificate/lease hết hạn có thể biến degraded risk thành outage.

**6.** Node/host state, CNI/eBPF, route/flow, LB target, Envoy upstream cluster, endpoint membership, AZ subnet/IP và application logs.

**7.** So cloud/host telemetry, heartbeat/API network path, hypervisor status, node out-of-band monitoring và packet path; không force-delete stateful workload chỉ dựa vào NotReady.

**8.** Không. Restart proxy có thể làm mất config cuối cùng đang phục vụ hoặc không khởi động được khi control plane chưa có; chỉ làm theo runbook với canary/guardrail.

**9.** Proxy reconnect, controller reconcile backlog, retry operation và resource updates có thể tạo burst; kiểm tra operation IDs, desired/actual drift, batch và capacity.

**10.** Mitigated khi user impact giảm/traffic còn phục vụ theo giới hạn được chấp nhận. Recovered khi control plane ổn, data plane config/path đúng, SLI, queue và transaction đạt tiêu chí.

**11.** Order/Application owner và Data/Database SME kiểm tra idempotency, commit status, queue/backlog và đối soát.

**12.** Ví dụ: “Order API hiện vẫn xử lý thành công từ một số điểm đo, trong khi traffic ở AZ B có tỷ lệ lỗi cao hơn. Chúng tôi đã xác minh Kubernetes API và một nhóm service-mesh control connections đang chậm/không ổn định; các proxy hiện hữu vẫn dùng cấu hình đã nạp trước đó. Đội đang kiểm tra node, network path và LB targets, đồng thời theo dõi dữ liệu/queue. Chưa xác minh nguyên nhân duy nhất. IC sẽ cập nhật tiếp theo tại mốc đã công bố.”

### 31.4. Tiêu chí đạt

- Tách control-plane API health, control-loop health, config propagation và data-plane behavior.
- Không kết luận từ lệnh `kubectl` timeout, Pod phase hoặc LB target đơn lẻ.
- Dùng telemetry độc lập và phạm vi quan sát rõ.
- Nhận ra rủi ro tiềm ẩn khi data plane tiếp tục chạy với config cũ.
- Có IC, owner, authority, operator và guardrail.
- Xác minh transaction/data/backlog trước khi tuyên bố recovery.

## 32. Checklist trực vận hành

### Tác động và phạm vi

- [ ] Có Incident ID, timestamp/timezone, severity và responder ACK.
- [ ] Đã đo user-facing SLI, synthetic và transaction correctness.
- [ ] Xác định region/AZ/node/tenant/protocol/client segment.
- [ ] Có IC, technical lead, scribe và backup khi mức tác động yêu cầu.
- [ ] Phân biệt current impact với risk do mất khả năng phục hồi.

### Control plane

- [ ] API/management endpoint, auth, latency và errors đã được phân loại.
- [ ] Scheduler/controller/autoscaler/reconcile lag được xem nếu áp dụng.
- [ ] etcd/quorum/metadata health được xem qua nguồn có quyền.
- [ ] Desired/accepted/applied/active config revision được đối chiếu.
- [ ] Provider operation IDs và retry state được ghi.
- [ ] Certificate/token/lease/secret expiry được đánh giá.
- [ ] Control telemetry không bị nhầm với data-plane health.

### Data plane

- [ ] External synthetic/packet/request path được kiểm tra từ nhiều vantage.
- [ ] LB listener/target, route/FIB, CNI/eBPF, proxy và backend được đối chiếu.
- [ ] Service/EndpointSlice/Pod readiness được dùng như evidence trung gian.
- [ ] App/DB/queue/storage và transaction correctness được xác minh.
- [ ] Packet drops, resets, latency, retries và traffic distribution có dữ liệu.
- [ ] Có kiểm tra active config và stale route/certificate nếu control plane lỗi.

### Mitigation và recovery

- [ ] Chọn mitigation theo plane/failure mode có bằng chứng.
- [ ] Bảo toàn last-known-good state nếu data plane còn phục vụ.
- [ ] Không restart/reconcile/replace diện rộng khi chưa có runbook.
- [ ] Một operator cho mỗi change, approval/authority, guardrail và rollback rõ.
- [ ] Capacity và downstream được kiểm tra trước traffic shift/scale.
- [ ] Khi control plane hồi phục, xử lý drift/queue/operation theo batch có quan sát.
- [ ] SLI, synthetic, transaction, data/backlog, redundancy và alerting đạt tiêu chí.
- [ ] Mitigated, recovered và degraded-but-safe được ghi đúng trạng thái.
- [ ] Handover có read-back/ACK; critical alert mới vẫn có backup.
- [ ] Postmortem có action owner, deadline, drill và bằng chứng retest.

## Tổng kết

Đánh giá lỗi control plane so với data plane đòi hỏi nhìn **khả năng quản trị/điều phối** tách biệt với **khả năng chuyển tiếp và xử lý traffic thực**. Control plane có thể ngừng phản hồi trong khi router, proxy, LB và Pod vẫn chạy bằng cấu hình đã nạp; nhưng hệ thống mất khả năng scale, cập nhật, failover hoặc sửa trạng thái. Data plane có thể mất traffic trong khi API và controller vẫn khỏe; khi đó cần điều tra forwarding, target, proxy, network, application và dữ liệu.

Quy trình ứng phó đáng tin cậy là **đo user impact từ nguồn độc lập → xác minh control API/control loops → kiểm tra config desired/accepted/applied/active → đo data-plane packet/request/transaction → phân loại shared dependency và failure domain → Incident Command chọn mitigation có guardrail → xác minh SLI, dữ liệu, backlog, redundancy và khả năng điều phối → bàn giao/failback → postmortem và diễn tập**. Không dùng một API xanh, một Pod Ready hoặc một dashboard mất dữ liệu để thay thế bằng chứng end-to-end.
