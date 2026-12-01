# Xác minh quyền thực thi, kết nối, hạn mức và tài nguyên dự phòng

## 1. Chuẩn bị triển khai là một cổng quyết định

Trước khi phát hành một phiên bản, đội vận hành cần chứng minh rằng pipeline và workload có đủ quyền để thực hiện thay đổi, các thành phần phụ thuộc có thể kết nối, nền tảng còn đủ hạn mức và cluster/cloud có tài nguyên để duy trì dịch vụ trong lúc chuyển đổi. Đây là **preflight deployment**: tập hợp kiểm tra trước khi cho phép bắt đầu rollout hoặc chuyển traffic.

Một image đã build thành công chưa chứng minh hệ thống sẵn sàng triển khai. Ví dụ, Deployment có thể được cập nhật nhưng Pod không kéo được image do thiếu quyền registry; Pod có thể ở trạng thái Running nhưng readiness probe không truy cập được database do NetworkPolicy; Rolling Update có thể bị kẹt vì cluster không đủ CPU cho Pod surge; Blue-Green có thể tạo được nhóm mới nhưng load balancer không đủ quota để tạo target hoặc listener mới.

Có thể xem quyết định phát hành là bốn cổng cần cùng đạt:

| Cổng kiểm tra | Câu hỏi cần trả lời | Bằng chứng nên lưu |
| --- | --- | --- |
| **Quyền thực thi** | Đúng danh tính nào được phép thay Deployment, route, cấu hình, schema và secret? | Identity, RBAC/IAM policy, kết quả kiểm tra quyền, phạm vi namespace/project |
| **Kết nối** | Pipeline, Pod và người dùng có đi được tới registry, API, database, queue, gateway và hệ thống quan sát không? | DNS/TLS/connectivity test, endpoint, NetworkPolicy/firewall, smoke test |
| **Hạn mức** | Quota API, IP, load balancer, storage, CPU, memory và số tài nguyên có đủ không? | ResourceQuota, cloud quota, limit, mức sử dụng và ngưỡng cảnh báo |
| **Tài nguyên dự phòng** | Có đủ capacity để chạy đồng thời các nhóm phiên bản, giữ replica sẵn sàng và chịu tải khi chuyển traffic không? | Ước tính surge/overlap, node allocatable, requests, HPA, PDB, kế hoạch capacity |

Chỉ chuyển sang triển khai khi cả bốn cổng đạt hoặc có ngoại lệ được người chịu trách nhiệm chấp thuận, ghi rõ phạm vi và phương án xử lý. Không dùng trạng thái “Pod Running” hay “pipeline xanh” thay cho toàn bộ đánh giá.

## 2. Xác định phạm vi và danh tính thực thi

### 2.1. Lập danh sách những gì bản phát hành sẽ chạm tới

Trước tiên, xác định chính xác:

- Cluster, cloud account/project/subscription, region, namespace và môi trường đích.
- Deployment/StatefulSet, Service, Ingress/Gateway, service mesh route và autoscaler liên quan.
- Registry, image digest, ConfigMap, Secret và service account mà workload sử dụng.
- Database/schema migration, queue/topic, cache, object storage và dịch vụ bên ngoài.
- Dashboard, alert, log, trace, synthetic check và người có quyền quyết định dừng/tiếp tục.

Mỗi thay đổi cần có chủ sở hữu và cách xác minh sau khi áp dụng. Điều này giúp phát hiện các quyền hoặc kết nối bị bỏ quên, đặc biệt khi Blue-Green/Canary thêm route hoặc khi migration chạy bằng một identity riêng với identity triển khai ứng dụng.

### 2.2. Kiểm tra quyền theo đúng identity sẽ chạy

Phân biệt ba loại danh tính:

1. **Người vận hành:** tài khoản của người phê duyệt hoặc thao tác khẩn cấp.
2. **Pipeline/deployer:** service account, workload identity hoặc cloud role dùng để cập nhật tài nguyên.
3. **Workload runtime:** Kubernetes ServiceAccount hoặc cloud identity mà Pod dùng khi truy cập database, queue, secret và dịch vụ khác.

Ba danh tính này có quyền khác nhau. Việc kỹ sư chạy được lệnh cập nhật bằng tài khoản cá nhân không chứng minh pipeline có cùng quyền. Tương tự, deployer có quyền tạo Deployment không có nghĩa Pod được phép đọc Secret hay gọi cloud API.

Kiểm tra tối thiểu:

- **Phạm vi:** quyền chỉ áp dụng cho cluster, project, namespace và tài nguyên cần thiết.
- **Hành động:** chỉ cấp các verb cần thiết như get/list/watch, create/update/patch hoặc quyền quản lý route khi chiến lược yêu cầu.
- **Tài nguyên nhạy cảm:** đọc Secret, đổi IAM, tạo credential, sửa policy mạng và chạy migration cần được tách quyền, kiểm soát và audit phù hợp.
- **Admission/policy:** kiểm tra quy tắc ký image, image registry được phép, Pod Security, policy về resource request/limit, label và security context.
- **Quyền gián tiếp:** service account của Pod, quyền kéo image của kubelet/node, quyền truy cập registry và cloud role gắn với workload.

Với Kubernetes, các lệnh đọc sau giúp kiểm tra context và RBAC:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments -n prod
kubectl auth can-i patch deployments -n prod
kubectl auth can-i get services -n prod
kubectl auth can-i patch services -n prod
kubectl auth can-i get secrets -n prod
kubectl auth can-i --list -n prod
~~~

Chạy kiểm tra bằng đúng kubeconfig/identity của pipeline hoặc một danh tính được ủy quyền tương đương. Các câu hỏi can-i chỉ kiểm tra quyết định RBAC tại thời điểm đó; chúng không bảo đảm admission webhook, quota, API server hay cloud API sẽ chấp nhận thao tác thực tế. Nếu cần kiểm tra quyền của một ServiceAccount cụ thể, có thể dùng cờ impersonate với danh tính dạng system:serviceaccount:prod:deployer khi người gọi có quyền impersonate; không tự ý mượn hoặc mở rộng quyền để làm phép thử.

Với cloud, xác nhận account/project/subscription và role đang hoạt động bằng công cụ của nhà cung cấp, sau đó kiểm tra policy ở đúng scope. Ví dụ:

~~~bash
# AWS
aws sts get-caller-identity

# Google Cloud
gcloud auth list
gcloud config get-value project

# Azure
az account show
~~~

Các lệnh này nhận diện context; chúng không tự chứng minh toàn bộ quyền. Tiếp tục đối chiếu role assignment/policy và quyền trên tài nguyên cụ thể như cluster, load balancer, registry, database, secret store và network.

### 2.3. Quyền cần có thay đổi theo chiến lược triển khai

| Chiến lược | Thao tác điều phối chính | Điểm quyền cần xác minh |
| --- | --- | --- |
| **Recreate** | Cập nhật workload để thay nhóm Pod cũ bằng nhóm mới | Deployer được cập nhật workload; workload runtime mới có quyền dùng secret, registry và dịch vụ phụ thuộc |
| **Rolling Update** | Cập nhật Pod template và theo dõi rollout | Quyền patch/update Deployment hoặc workload tương ứng; đọc trạng thái Pod/ReplicaSet/event để quan sát |
| **Blue-Green** | Tạo nhóm mới, kiểm tra rồi chuyển Service selector hoặc gateway route | Quyền tạo/cập nhật nhóm workload và quyền đổi Service, Ingress, Gateway hoặc load balancer route |
| **Canary** | Tạo nhóm canary và điều chỉnh trọng số traffic qua ingress/mesh/cloud LB | Quyền quản lý subset/route/weight; đọc metrics và quyền rollback route về stable |

Quyền chạy migration database nên được xem là một quyền riêng. Không cấp quyền DDL rộng cho mọi Pod chỉ vì pipeline cần triển khai ứng dụng. Có thể dùng một job migration có identity, thời điểm chạy, log và kiểm soát riêng; xác minh migration hoàn tất trước khi mở tính năng phụ thuộc vào schema mới.

## 3. Xác minh kết nối từ đúng vị trí chạy

### 3.1. Vẽ đường đi của request và đường đi của deployment

Có ít nhất hai luồng cần kiểm tra:

**Luồng triển khai:** CI/CD runner → cloud/Kubernetes API → registry → admission/controller → node kéo image → Pod khởi động.

**Luồng phục vụ:** client → DNS → CDN/WAF/load balancer/Ingress/Gateway → Service/mesh → Pod → database, queue, cache và dịch vụ phụ thuộc.

Ngoài ra còn có luồng quan sát: Pod/agent → metrics, logs, traces, alert manager. Nếu thiếu luồng này, bản mới có thể phục vụ traffic nhưng đội vận hành không nhận ra lỗi.

### 3.2. Kiểm tra theo lớp

| Lớp | Điều cần xác minh | Dấu hiệu lỗi thường gặp |
| --- | --- | --- |
| DNS | Tên dịch vụ nội bộ và hostname ngoài phân giải đúng ở môi trường đích | NXDOMAIN, phân giải sai IP, cache DNS cũ |
| Routing | Route, subnet, peering, NAT, ingress/egress và security group/firewall đúng | Timeout, route blackhole, không tới được endpoint |
| NetworkPolicy | Namespace/Pod được phép nói chuyện với DNS, registry proxy, database, queue và telemetry | Pod chạy nhưng kết nối bị drop |
| TCP/TLS | Port mở, chứng chỉ hợp lệ, hostname/SNI và CA trust đúng | Connection refused, handshake error, certificate expired |
| Identity | Workload identity, token audience, IAM và quyền dịch vụ phụ thuộc đúng | 401/403, token không hợp lệ, permission denied |
| Ứng dụng | API, schema, protocol, timeout, retry và connection pool tương thích | 4xx/5xx, timeout, retry storm, lỗi parse dữ liệu |
| Quan sát | Metrics/log/trace được gửi và gắn nhãn release | Không thấy dữ liệu hoặc không phân biệt được stable/canary |

Kiểm tra từ đúng network namespace hoặc một Pod kiểm thử được phê duyệt trong namespace đích. Kiểm tra từ laptop có thể đi qua VPN, proxy và quyền khác nên không đại diện cho đường đi của Pod. Tránh đưa token, password, connection string đầy đủ hoặc nội dung Secret vào log và kết quả terminal.

Ví dụ các phép thử cơ bản từ một môi trường đã có công cụ phù hợp:

~~~bash
# Kiểm tra DNS
nslookup orders-db.prod.svc.cluster.local

# Kiểm tra TCP tới port dịch vụ
nc -vz orders-db.prod.svc.cluster.local 5432

# Kiểm tra TLS/HTTP của endpoint health
curl -fsS https://orders.internal.example/health/ready
~~~

Tên host và port chỉ là ví dụ. Chọn endpoint thực tế, dùng chứng thư/identity đúng, không bỏ qua xác minh TLS để làm cho phép thử “xanh”. Một kết nối TCP thành công chỉ chứng minh bắt tay mạng; nó chưa chứng minh xác thực, quyền truy cập schema, tính đúng của truy vấn hoặc khả năng chịu tải.

### 3.3. Những kết nối đặc biệt cần chú ý khi rollout

- **Registry:** node có thể kéo đúng image digest và xác thực registry; kiểm tra cả image pull secret hoặc quyền registry của node/workload.
- **Kubernetes API và admission:** pipeline tới đúng cluster/context; webhook và policy controller sẵn sàng; API version trong manifest còn được hỗ trợ.
- **Ingress/Gateway/service mesh:** controller đang hoạt động, route được nhận cấu hình, certificate và backend health hợp lệ.
- **Database:** cả v1 và v2 truy cập được schema trong giai đoạn chồng lấn; connection pool và giới hạn kết nối chịu được hai nhóm Pod.
- **Queue/event bus:** producer và consumer cùng hiểu contract; ACL, topic và consumer group sẵn sàng.
- **Secret store:** workload lấy được secret mới; cơ chế rotation không thu hồi credential mà Pod cũ vẫn cần trong cửa sổ rollback.
- **Telemetry:** metrics, log và trace có nhãn version/release/config revision; dashboard có thể so sánh stable và phiên bản mới.

Blue-Green cần đường kết nối và health check cho cả hai nhóm trước khi chuyển traffic. Canary cần route có trọng số hoạt động thật và telemetry tách được canary. Rolling Update cần bảo đảm phiên bản cũ và mới có thể cùng kết nối các dependency trong thời gian rollout.

## 4. Kiểm tra quota và tài nguyên dự phòng

### 4.1. Phân biệt quota, limit và capacity

- **Quota** là hạn mức được nền tảng cho phép sử dụng, ví dụ số LoadBalancer, số IP, số volume, CPU/memory quota theo project hoặc ResourceQuota trong namespace.
- **Limit** là giới hạn áp lên một container, Pod hoặc workload, ví dụ CPU/memory limit, storage limit hay số kết nối.
- **Capacity** là tài nguyên thực sự còn có thể cấp phát ở thời điểm lập lịch: CPU/memory allocatable trên node, IP trong subnet, dung lượng storage và khả năng phục vụ của dependency.

Một namespace còn ResourceQuota không có nghĩa cluster còn node capacity. Cluster có CPU trống nhưng cloud account hết quota IP hoặc load balancer cũng không tạo được endpoint mới. Cần kiểm tra cả ba lớp.

### 4.2. Kiểm tra quota và tình trạng cluster

~~~bash
kubectl -n prod get resourcequota
kubectl -n prod describe resourcequota
kubectl -n prod get limitrange
kubectl get nodes
kubectl describe nodes
kubectl top nodes
kubectl -n prod get pods -o wide
kubectl -n prod get pdb
kubectl -n prod get hpa
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

kubectl top cần Metrics Server hoặc nguồn metrics tương ứng. Số liệu CPU/memory đang sử dụng chỉ là một phần của đánh giá; scheduler đặt Pod dựa trên resource **requests** và allocatable còn lại, không đơn thuần dựa vào mức sử dụng trung bình nhìn thấy trên dashboard.

Kiểm tra thêm:

- Tổng requests của Pod hiện có và Pod dự kiến; node allocatable còn lại theo từng loại node.
- Taints/tolerations, node selector, affinity/anti-affinity, topology spread và zone capacity.
- HPA có thể tăng replicas cùng lúc với rollout; PDB có thể giới hạn số Pod được phép gián đoạn.
- Ephemeral storage, inode, volume attach limit, CSI capacity, IP address, conntrack và giới hạn process/file descriptor nếu phù hợp.
- Cloud quota của load balancer, target group/backend, listener, reserved IP, disk/volume, instance, managed database, NAT gateway và API rate limit.
- Capacity của database/queue/dịch vụ ngoài: connection, throughput, partition, consumer, IOPS và giới hạn request.

Quota cần được kiểm tra tại đúng account/region/cluster. Một môi trường staging còn quota không chứng minh production còn quota.

### 4.3. Tính trước phần tài nguyên tăng thêm

Với một Deployment có **N** replica hiện tại, mỗi Pod yêu cầu **CPU = c** và **memory = m**:

- Rolling Update với **maxSurge = S** có thể cần tối đa khoảng **N + S** Pod trong giai đoạn cập nhật; phần request tăng thêm tối thiểu theo kế hoạch là **S × c CPU** và **S × m memory**.
- Nếu **maxUnavailable = U**, số Pod available tối thiểu theo cấu hình rollout có thể giảm tới **N − U** trong quá trình cập nhật. Cần đánh giá xem mức này có đáp ứng tải và SLO không.
- Blue-Green thường cần capacity cho hai nhóm gần bằng nhau; nếu nhóm cũ có N Pod và nhóm mới có N Pod thì phần capacity bổ sung xấp xỉ **N × c CPU** và **N × m memory**, chưa tính hệ thống phụ trợ.
- Canary cần capacity cho nhóm canary và mức tải nó nhận. Không mặc định 5% traffic tương đương 5% tài nguyên: traffic có thể lệch theo key/session, request canary có thể nặng hơn hoặc Pod mới có hiệu năng thấp hơn.
- Recreate thường không cần chạy đồng thời hai nhóm ứng dụng, nhưng vẫn cần capacity để tạo lại nhóm mới sau khi nhóm cũ dừng. Chiến lược này đánh đổi khoảng downtime và không có nhóm cũ để phục vụ trong lúc khởi động.

**Ví dụ:** Deployment orders đang có 6 replica; mỗi Pod requests 500m CPU và 1 GiB memory. Rolling Update đặt **maxSurge: 2**, **maxUnavailable: 0**. Kế hoạch cần khả năng cấp thêm khoảng 1 CPU và 2 GiB memory cho hai Pod surge, ngoài requests đang được cấp cho workload. Nếu chọn Blue-Green với 6 Pod mới chạy song song, phần capacity ứng dụng mới xấp xỉ 3 CPU và 6 GiB memory. Các con số này chưa bao gồm daemonset, sidecar, overhead hệ thống, HPA, cache warm-up, job migration, tải tăng đột biến và các giới hạn theo node/zone.

Không chỉ cộng tổng CPU/memory toàn cluster. Một Pod có thể không schedule được dù tổng tài nguyên còn đủ nếu requests không khớp node, thiếu node ở zone yêu cầu, vướng taint/affinity, thiếu IP hoặc volume không attach được. Nên tính theo từng node pool, zone và nhóm workload.

### 4.4. PDB, HPA và headroom có thể làm thay đổi kết quả

- **PodDisruptionBudget (PDB)** kiểm soát gián đoạn tự nguyện như drain node; nó không phải cơ chế thay thế **maxUnavailable** của Deployment và không bảo đảm Pod mới sẽ schedule được.
- **HPA** có thể thay đổi replica count trong lúc rollout. Dự báo tài nguyên cần dùng mức replicas có thể đạt trong cửa sổ triển khai, không chỉ số replicas hiện tại.
- **Node autoscaler** có thể bổ sung node nhưng cần thời gian, quota cloud, subnet IP và khả năng khởi động node. Không xem autoscaling là capacity tức thời nếu chưa đo thời gian đáp ứng.
- **Topology spread/anti-affinity** có thể yêu cầu Pod mới nằm ở zone hoặc node khác. Headroom chỉ nằm ở một zone không đủ nếu chính sách yêu cầu phân tán.
- **Readiness và minReadySeconds** ảnh hưởng thời điểm Pod được xem là available; Pod đã tạo nhưng chưa ready vẫn tiêu thụ tài nguyên mà chưa giúp duy trì traffic.

Đặt một ngưỡng headroom vận hành theo tải, thời gian mở rộng node và mức rủi ro chấp nhận. Ngưỡng phải có số liệu và người sở hữu; không dùng một tỷ lệ dự phòng cố định cho mọi cluster.

## 5. Dùng kết quả preflight để chọn chiến lược triển khai

| Chiến lược | Downtime dự kiến | Nhu cầu overlap/capacity | Điều kiện preflight quan trọng | Rủi ro khi điều kiện thiếu |
| --- | --- | --- | --- | --- |
| **Recreate** | Có gián đoạn khi nhóm cũ dừng và nhóm mới khởi động, kiểm tra | Thấp hơn vì không cần duy trì hai nhóm ứng dụng cùng lúc | Quyền cập nhật workload; image/config/dependency mới sẵn sàng; downtime được chấp nhận; có kiểm tra health trước khi mở traffic | Dịch vụ không có backend phục vụ; nếu bản mới lỗi, thời gian khôi phục kéo dài |
| **Rolling Update** | Có thể rất thấp nếu đủ replica, readiness, capacity và graceful shutdown | Cần headroom theo maxSurge; v1/v2 cùng chạy | Quyền cập nhật Deployment; registry/network/DB dùng được cho hai phiên bản; đủ requests và Pod IP | Rollout bị kẹt, thiếu Pod available, lỗi tương thích chỉ xuất hiện ở một phần request |
| **Blue-Green** | Thường rất thấp khi route chuyển thành công; có thể có gián đoạn ngắn do kết nối/session | Cao, thường gần gấp đôi capacity ứng dụng trong thời gian overlap | Quyền tạo nhóm mới và đổi Service/gateway/LB; đủ quota route/target/IP; cả hai nhóm healthy; schema tương thích | Không tạo được nhóm mới hoặc route; chuyển traffic đồng loạt sang nhóm chưa đủ capacity |
| **Canary** | Thường rất thấp khi chuyển traffic theo tỷ trọng và có thể đưa về stable | Cần capacity canary cộng headroom cho stable; có thể cần thêm gateway/mesh resource | Quyền chỉnh weighted route; telemetry phân biệt version; dependency chịu tải thử nghiệm; cơ chế tăng/giảm weight hoạt động | Không quan sát được lỗi theo phiên bản; canary quá tải hoặc side effect ghi dữ liệu ảnh hưởng toàn hệ thống |

Chọn chiến lược theo SLO downtime, mức tài nguyên dự phòng, khả năng điều phối traffic và mức chấp nhận rủi ro. Nếu quota hoặc capacity không đủ cho Blue-Green, cần bổ sung capacity, giảm quy mô nhóm mới có kiểm soát hoặc chọn chiến lược khác sau khi đánh giá downtime. Không giảm requests tùy tiện để ép Pod schedule vì có thể gây throttling/OOM và làm mất mục tiêu an toàn.

## 6. Xác minh health trước khi chuyển traffic

### 6.1. Phân biệt các phép kiểm tra

- **Startup probe:** cho phép ứng dụng có đủ thời gian khởi động; trong thời gian startup chưa thành công, Kubernetes chưa chạy liveness/readiness theo cách thông thường.
- **Readiness probe:** xác định Pod có đủ điều kiện nhận traffic hay chưa. Pod chưa ready sẽ không được đưa vào endpoint phục vụ thông thường của Service.
- **Liveness probe:** xác định tiến trình có cần khởi động lại hay không. Probe quá nhạy hoặc kiểm tra dependency ngoài có thể gây restart dây chuyền.
- **Smoke test:** gửi một số request nghiệp vụ có kiểm soát qua đường truy cập dự kiến để kiểm tra tích hợp thực tế.
- **Synthetic/telemetry gate:** đo lỗi, latency và tín hiệu nghiệp vụ trong một cửa sổ đủ mẫu trước khi tăng tỷ trọng traffic.

Health check nên phản ánh khả năng phục vụ của ứng dụng, không chỉ việc process còn sống. Đồng thời không nên biến mọi dependency tùy chọn thành điều kiện readiness cứng; một dịch vụ phân tích không thiết yếu bị lỗi không nhất thiết phải rút toàn bộ API đơn hàng khỏi traffic.

### 6.2. Kiểm tra trạng thái và endpoint Kubernetes

~~~bash
kubectl -n prod rollout status deployment/orders --timeout=5m
kubectl -n prod get deployment orders
kubectl -n prod get pods -l app=orders
kubectl -n prod describe pods -l app=orders
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Đọc Ready, Available, restart count, probe failure, image digest, scheduling event và endpoint thực tế. Không chuyển traffic chỉ vì Deployment đã cập nhật observedGeneration; cần xác nhận replica mới ready, endpoint được publish và request qua gateway thành công.

### 6.3. Tiêu chí health gate

Trước khi bắt đầu, xác định ngưỡng cho:

- Tỷ lệ Pod ready và số replica available.
- HTTP 5xx, timeout, error rate và p95/p99 latency.
- Tỷ lệ nghiệp vụ thành công, đơn trùng, giao dịch thất bại hoặc message vào dead-letter.
- Database connection, lock, slow query, CPU/IOPS và migration progress.
- Queue lag, retry, circuit breaker và lỗi dịch vụ phụ thuộc.
- CPU/memory, throttling, OOMKilled, restart và autoscaler activity.

Ví dụ nhóm triển khai đặt yêu cầu: toàn bộ Pod canary phải ready, smoke test tạo/đọc đơn thành công, tỷ lệ 5xx không vượt ngưỡng SLO và p95 không tăng đáng kể so với stable trong một cửa sổ đủ mẫu. Ngưỡng số cụ thể phải được chọn theo baseline và SLO của dịch vụ; không sao chép máy móc một con số từ hệ thống khác.

## 7. Diễn tập chuyển traffic và đường rollback

### 7.1. Rolling Update

Rolling Update dùng Deployment controller để thay Pod theo từng đợt. Ví dụ cấu hình:

~~~yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Preflight phải chứng minh cluster đủ requests cho Pod surge, các dependency chấp nhận v1/v2 cùng lúc và readiness probe đúng. Trong rollout, theo dõi rollout status, số Pod available, endpoint và telemetry. Nếu Pod mới không ready, dừng tiến trình, tìm nguyên nhân ở image/config/permission/network/capacity trước khi quyết định rollback.

### 7.2. Blue-Green

Blue-Green duy trì nhóm blue đang phục vụ và nhóm green mới. Trước khi chuyển route:

1. Xác minh green đủ replica, đúng image digest và config revision.
2. Chạy health check và smoke test vào green bằng một đường truy cập chỉ dành cho kiểm tra.
3. Xác minh quota/capacity đủ cho tải dự kiến khi green nhận toàn bộ traffic.
4. Kiểm tra Service selector, gateway hoặc load balancer target có thể chuyển và quan sát trạng thái sau chuyển.
5. Giữ blue sẵn sàng trong cửa sổ rollback, miễn là schema và dữ liệu vẫn tương thích.

Với Kubernetes, chuyển selector Service là một cách điều phối đơn giản; với cloud có thể chuyển target group hoặc backend pool. Cần xác nhận connection draining, session affinity, DNS/cache và kết nối lâu dài vì không phải request đang mở nào cũng chuyển ngay lập tức.

### 7.3. Canary

Canary đưa một phần traffic đến nhóm mới, ví dụ 5%, rồi tăng dần khi health gate đạt. Kubernetes Service selector thông thường không chia tỷ trọng chính xác; cần ingress controller, service mesh hoặc cloud load balancer có weighted routing. Preflight phải xác minh quyền sửa route, controller hoạt động, hai backend healthy, metrics phân biệt stable/canary và capacity đáp ứng khi tỷ trọng thay đổi.

Không tăng traffic theo lịch cố định nếu tín hiệu chưa đạt. Khi lỗi vượt ngưỡng, giảm weight về 0 hoặc route về stable, xác nhận traffic thực sự rời canary rồi mới phân tích. Canary giảm phạm vi request, nhưng không cô lập hoàn toàn side effect nếu cả hai phiên bản dùng chung database, queue hoặc dịch vụ ngoài.

### 7.4. Rollback là một bài kiểm tra preflight

Trước khi phát hành, cần trả lời:

- Có thể đưa traffic về phiên bản cũ bằng thao tác nào và identity nào được quyền thực hiện?
- Image, cấu hình, secret và route cũ có còn sẵn sàng không?
- Phiên bản cũ có chạy được với schema và dữ liệu do phiên bản mới tạo ra không?
- Credential, certificate, API contract hoặc topic cũ có bị thu hồi trong cửa sổ rollback không?
- Nếu migration không thể đảo, ai quyết định roll forward và có phương án sửa dữ liệu nào?
- Bản sao lưu/PITR có được kiểm tra khả năng phục hồi và thời gian phục hồi không?

Lệnh rollback Deployment chỉ khôi phục Pod template revision của Deployment khi revision còn trong lịch sử. Nó không hoàn tác database migration, message đã phát, dữ liệu đã ghi hay thay đổi cloud route/config độc lập. Với dữ liệu đã thay đổi không tương thích, roll forward có thể an toàn hơn rollback ứng dụng. Dùng mô hình Expand–Migrate–Contract: mở rộng schema tương thích trước, chuyển đổi dữ liệu có kiểm soát, chỉ loại bỏ cấu trúc cũ sau khi hết nhu cầu chạy phiên bản cũ.

## 8. Quy trình Go/No-Go có bằng chứng

Một preflight thực tế có thể tổ chức thành các bước sau:

| Giai đoạn | Việc thực hiện | Điều kiện PASS |
| --- | --- | --- |
| 1. Chốt release | Ghi image digest, config revision, migration, namespace/cluster và chiến lược | Tất cả thành phần và owner được định danh |
| 2. Kiểm tra quyền | Xác nhận pipeline identity, runtime identity và quyền route/migration | Không thiếu quyền cần thiết; scope đúng |
| 3. Kiểm tra kết nối | Kiểm tra registry, API, DNS, TLS, DB, queue, gateway, telemetry | Các đường đi bắt buộc hoạt động từ đúng môi trường |
| 4. Kiểm tra quota | Đối chiếu namespace quota, cloud quota, IP/LB/storage và API limit | Còn hạn mức cho tài nguyên dự kiến và phần dự phòng |
| 5. Kiểm tra capacity | Tính surge/overlap, requests, node/zone placement, HPA/PDB | Pod mới có thể schedule mà vẫn giữ SLO |
| 6. Kiểm tra dữ liệu | Xác nhận migration và tương thích v1/v2, backup/restore, side effect | Có đường rollback hoặc roll forward khả thi |
| 7. Kiểm tra health/traffic | Probe, smoke test, route weight và dashboard | Có thể xác minh phiên bản mới trước và sau khi nhận traffic |
| 8. Quyết định | Ghi PASS/FAIL, ngoại lệ, người chịu trách nhiệm và thời điểm | Người có thẩm quyền chấp thuận bắt đầu phát hành |

**NO-GO** khi thiếu quyền bắt buộc, không tới được dependency thiết yếu, quota/capacity không đủ, Pod không thể schedule, health gate không đo được hoặc chưa có đường xử lý dữ liệu khi rollback. Ghi lại bằng chứng và owner khắc phục; không tiếp tục chỉ vì cửa sổ phát hành sắp kết thúc.

## 9. Bài thực hành: preflight cho dịch vụ orders

**Bối cảnh:** dịch vụ orders chạy 4 replica trong namespace prod. Nhóm chuẩn bị phát hành v2, cân nhắc Rolling Update, Blue-Green hoặc Canary. v2 dùng ConfigMap mới, cần truy cập database và queue; đội vận hành có dashboard theo version.

### Phần A – Kiểm tra identity và quyền

1. Xác nhận kube context và namespace đích.
2. Chạy kubectl auth can-i bằng identity deployer để kiểm tra quyền đọc/patch Deployment và quyền cập nhật Service hoặc route nếu chọn Blue-Green/Canary.
3. Xác minh runtime ServiceAccount của Pod đọc được secret cần thiết và workload identity có quyền gọi dependency.
4. Lập bảng ai được chạy migration và ai được chuyển traffic.

**Kết quả cần ghi:** identity, scope, quyền đạt/thiếu, bằng chứng và người chịu trách nhiệm.

### Phần B – Kiểm tra kết nối

1. Từ namespace đích, kiểm tra DNS và TLS tới endpoint database/queue.
2. Kiểm tra image v2 được node kéo từ registry.
3. Xác minh Ingress/Gateway/service mesh route và certificate.
4. Gửi smoke test vào backend mới mà không mở traffic người dùng.
5. Xác nhận metrics/log/trace xuất hiện với nhãn version v2.

**Kết quả cần ghi:** endpoint, phương thức kiểm tra, kết quả, lỗi và hướng khắc phục; không lưu secret/token vào báo cáo.

### Phần C – Tính quota và capacity

1. Thu thập requests CPU/memory của Pod và allocatable theo node/zone.
2. Kiểm tra ResourceQuota, LimitRange, PDB, HPA và events.
3. Với Rolling Update maxSurge bằng 1, ước tính headroom cho một Pod.
4. Với Blue-Green 4 Pod mới, ước tính capacity nhóm green chạy song song.
5. Với Canary 1 Pod, kiểm tra khả năng nhận tải thử nghiệm và khả năng tăng lên tỷ trọng kế tiếp.
6. Xác minh cloud quota/IP/LB/storage và capacity database/queue.

**Kết quả cần ghi:** số liệu hiện tại, nhu cầu phát sinh, phần dự phòng, ràng buộc scheduling và kết luận PASS/FAIL.

### Phần D – Diễn tập chuyển traffic và rollback

1. Triển khai v2 trong môi trường lab hoặc nhóm không nhận traffic người dùng.
2. Chờ startup/readiness, chạy smoke test và so sánh telemetry.
3. Chuyển một phần traffic bằng weighted route nếu hạ tầng hỗ trợ; xác minh tỷ trọng quan sát được.
4. Mô phỏng lỗi v2, giảm traffic về stable và xác nhận request thành công trở lại.
5. Kiểm tra dữ liệu v2 đã ghi và xác định rollback ứng dụng có còn tương thích không.
6. Ghi thời gian phát hiện, thời gian chuyển route, thời gian phục hồi và điểm cần cải thiện.

**Tiêu chí hoàn thành:** người học đưa ra được quyết định Go/No-Go có bằng chứng; giải thích quyền, kết nối, quota và headroom cần cho từng chiến lược; chứng minh health gate và traffic shift hoạt động; nêu được giới hạn của rollback khi dữ liệu đã thay đổi.

## 10. Checklist trước khi bấm Deploy

### Quyền

- [ ] Đã xác nhận đúng cluster/account/project/namespace.
- [ ] Pipeline identity có đúng quyền cập nhật workload và đọc trạng thái rollout.
- [ ] Đã kiểm tra quyền đổi Service/Ingress/Gateway/weighted route theo chiến lược.
- [ ] Workload identity, registry pull và secret access đã được xác minh.
- [ ] Quyền migration được tách riêng, có owner và audit.

### Kết nối

- [ ] DNS, routing, firewall/security group và NetworkPolicy phù hợp.
- [ ] Registry và Kubernetes/cloud API truy cập được từ pipeline/node.
- [ ] Database, queue, cache và dịch vụ phụ thuộc kết nối được từ Pod đích.
- [ ] TLS/certificate, token và IAM hoạt động đúng.
- [ ] Health endpoint, gateway/route và telemetry có thể quan sát.

### Quota và tài nguyên

- [ ] ResourceQuota, LimitRange và cloud quota còn đủ.
- [ ] Requests/allocatable đã được tính theo node pool và zone.
- [ ] Đã tính maxSurge hoặc phần overlap Blue-Green/Canary.
- [ ] HPA, PDB, topology spread, IP, volume và autoscaler đã được xem xét.
- [ ] Database/queue và dependency còn capacity cho tải tăng trong rollout.

### Health và khôi phục

- [ ] Startup/readiness/liveness probe có ngữ nghĩa đúng.
- [ ] Smoke test và tiêu chí dừng/tăng traffic đã xác định.
- [ ] Dashboard so sánh được stable và release mới.
- [ ] Schema và dữ liệu tương thích trong cửa sổ rollback.
- [ ] Đã xác định thao tác rollback/roll forward, người thực hiện và điều kiện kích hoạt.

**Ghi nhớ:** quyền cho phép hành động, kết nối cho phép hành động đi tới đúng đích, quota cho phép tạo tài nguyên và capacity cho phép hệ thống vận hành trong giai đoạn chuyển tiếp. Cả bốn điều kiện phải được kiểm chứng trước khi chọn và thực hiện Recreate, Rolling Update, Blue-Green hay Canary. Chuẩn bị triển khai tốt biến một lần phát hành thành chuỗi bước có thể đo, có thể dừng và có thể khôi phục.
