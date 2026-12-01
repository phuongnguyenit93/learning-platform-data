# Phân biệt phạm vi triển khai theo instance, vùng sẵn sàng, vùng địa lý và cụm

Khi thiết kế nơi chạy một phiên bản ứng dụng, cần xác định rõ phạm vi triển khai: một instance, nhiều instance trong cùng vùng sẵn sàng (Availability Zone — AZ), nhiều vùng địa lý (region) hay nhiều cụm Kubernetes (cluster). Các phạm vi này đại diện cho những ranh giới vận hành và miền lỗi khác nhau. Chọn sai phạm vi có thể khiến hệ thống vẫn mất dịch vụ khi một AZ gặp sự cố, hoặc làm kiến trúc phức tạp và tốn kém hơn cần thiết.

Bài học này thuộc chương **Triển khai đa vùng** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module giúp người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Nội dung tập trung phân biệt instance, AZ, region và cluster; xác định failure domain; hiểu cách đặt workload, dữ liệu và traffic ở từng phạm vi; đồng thời chọn mô hình triển khai phù hợp với yêu cầu sẵn sàng và phục hồi trên Kubernetes hoặc cloud.

## 1. Bốn phạm vi triển khai cần phân biệt

Một ứng dụng có thể chạy trên nhiều instance, các instance nằm ở một hoặc nhiều AZ, các AZ thuộc một region, và mỗi region có thể chứa một hoặc nhiều cluster. Đây là các khái niệm liên quan nhưng không đồng nghĩa.

| Phạm vi | Ý nghĩa | Ví dụ | Lỗi mà phạm vi này giúp giảm thiểu |
| --- | --- | --- | --- |
| **Instance** | Một đơn vị chạy ứng dụng, chẳng hạn VM, container, Pod hoặc process tùy ngữ cảnh | Ba Pod `checkout-api` cùng phục vụ request | Process/instance bị crash hoặc cần thay thế |
| **Availability Zone (AZ)** | Một vùng hạ tầng độc lập tương đối trong một cloud region, có miền lỗi riêng | Workload chạy ở AZ-a, AZ-b và AZ-c | Sự cố ảnh hưởng một AZ như nguồn điện, mạng hoặc hạ tầng vùng đó |
| **Geographic region** | Một khu vực địa lý của nhà cung cấp cloud, thường gồm nhiều AZ | Region Singapore và region Jakarta | Sự cố diện rộng của một region hoặc yêu cầu phục vụ gần người dùng ở nhiều địa lý |
| **Cluster** | Một miền quản lý Kubernetes gồm control plane và các node/workload thuộc cluster đó | `prod-ap-southeast-1` và `prod-ap-southeast-2` | Sự cố hoặc thay đổi ảnh hưởng tới một cluster, control plane hay cấu hình cluster |

Các khái niệm không tạo thành một cây phân cấp tuyệt đối. Một cluster Kubernetes có thể trải rộng trên nhiều AZ trong cùng region. Một region có thể chứa nhiều cluster. Một instance/Pod chỉ nằm trên một node tại một thời điểm, nhưng node đó có thể được đặt trong một AZ. Cluster là ranh giới quản trị và điều phối; AZ/region là ranh giới hạ tầng và địa lý.

```text
Cloud provider
|
+-- Region A
|   |
|   +-- AZ A1 ---- Nodes ---- Pods / Instances
|   +-- AZ A2 ---- Nodes ---- Pods / Instances
|   +-- AZ A3 ---- Nodes ---- Pods / Instances
|        \________ Kubernetes Cluster A ________/
|
+-- Region B
    |
    +-- AZ B1 ---- Nodes ---- Pods / Instances
    +-- AZ B2 ---- Nodes ---- Pods / Instances
         \________ Kubernetes Cluster B ________/
```

Sơ đồ chỉ minh họa một cách bố trí. Cluster có thể nằm trong một AZ, nhiều AZ hoặc trên hạ tầng khác nhau tùy nền tảng. Không nên suy luận vị trí địa lý chỉ từ tên cluster.

## 2. Triển khai theo instance

Instance là phạm vi nhỏ nhất trong bốn phạm vi đang xét. Trong môi trường cloud, instance có thể là máy ảo; trong Kubernetes, người vận hành thường quan sát Pod như một instance của ứng dụng, dù Pod có thể chứa nhiều container.

Triển khai theo instance tập trung vào số bản chạy và cách thay thế từng bản:

- Một instance phù hợp với môi trường phát triển, công cụ nội bộ hoặc dịch vụ có thể chấp nhận ngừng hoạt động khi instance lỗi.
- Nhiều instance phía sau load balancer giúp duy trì phục vụ khi một instance bị crash hoặc bảo trì.
- Replica cần được phân bố trên node và AZ phù hợp nếu muốn tránh cùng chịu một miền lỗi.
- Health check, readiness, graceful shutdown và capacity quyết định khả năng chuyển request khỏi instance lỗi.

Ví dụ một Deployment có ba replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
```

Ba replica không tự động có nghĩa là ba miền lỗi độc lập. Nếu cả ba Pod được lập lịch trên cùng một node hoặc cùng một AZ, một sự cố ở miền đó vẫn có thể làm cả ba không khả dụng. Cần xem node placement và topology khi đánh giá tính sẵn sàng.

## 3. Triển khai trong nhiều Availability Zone

AZ là vùng hạ tầng có miền lỗi riêng trong cùng một region. Chạy ứng dụng ở nhiều AZ giúp giảm nguy cơ một sự cố cục bộ làm ngừng toàn bộ dịch vụ. Các AZ trong cùng region thường có kết nối độ trễ thấp hơn so với kết nối liên region, nhưng chi tiết và mức độc lập phụ thuộc nhà cung cấp.

Một kiến trúc multi-AZ thường có:

- Nhiều node/instance hoặc Pod được phân bố ở các AZ khác nhau.
- Load balancer có khả năng gửi traffic tới backend healthy ở các AZ.
- Database hoặc storage hỗ trợ triển khai multi-AZ/replication theo yêu cầu.
- Capacity dự phòng để các AZ còn lại chịu được tải khi một AZ mất.
- Cơ chế kiểm tra health và loại endpoint ở AZ bị lỗi.

```text
Clients
   |
   v
Regional Load Balancer
   |
   +-------------------+-------------------+
   |                   |                   |
   v                   v                   v
AZ A1               AZ A2               AZ A3
node pool           node pool           node pool
   |                   |                   |
   v                   v                   v
checkout-api        checkout-api        checkout-api
replicas            replicas            replicas
```

Load balancer phân phối request tới backend healthy ở các AZ. Cần xác minh health check, capacity và chính sách loại endpoint khi một AZ không khỏe.

### Multi-AZ không tự bảo đảm khả năng chịu lỗi

Nếu mỗi AZ chỉ có một replica và tổng capacity vừa đủ cho tải bình thường, khi một AZ mất, các AZ còn lại có thể quá tải. Nếu database chỉ có một primary trong một AZ mà không có failover đã kiểm thử, nhiều Pod ứng dụng ở các AZ khác vẫn không thể phục vụ thao tác cần database.

Hãy kiểm tra:

1. **Replica placement:** Pod/VM có thật sự phân bố trên nhiều AZ không?
2. **Capacity after failure:** các AZ còn lại có đủ CPU, RAM, connection và network để nhận tải không?
3. **Load balancer:** health check có phát hiện và loại backend lỗi không?
4. **Database:** primary/standby, quorum, replication và failover được đặt ở đâu?
5. **Storage:** volume có thể attach từ AZ khác không, hay bị giới hạn trong AZ nguồn?
6. **Dependency:** cache, queue, DNS, secret manager và service discovery có còn hoạt động không?
7. **Operations:** đội vận hành có thể nhận biết AZ lỗi và phục hồi theo runbook không?

Multi-AZ thường là bước đầu hợp lý để tăng khả năng sẵn sàng trong một region mà không cần vận hành nhiều control plane độc lập.

## 4. Triển khai đa region địa lý

Region là phạm vi địa lý lớn hơn AZ. Các region thường có hạ tầng, mạng, dịch vụ và miền sự cố tách biệt. Multi-region có thể phục vụ yêu cầu giảm latency cho người dùng ở nhiều quốc gia, duy trì dịch vụ khi một region mất hoặc đáp ứng yêu cầu lưu trú dữ liệu.

Các mô hình phổ biến:

| Mô hình | Cách hoạt động | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Single-region, multi-AZ** | Một region, workload và dữ liệu phân bố qua nhiều AZ | Đơn giản hơn, latency nội vùng thấp, dễ vận hành | Không bảo vệ đầy đủ trước sự cố toàn region |
| **Multi-region active-passive** | Một region chính phục vụ; region dự phòng được duy trì ở trạng thái standby hoặc năng lực thấp hơn | Luồng ghi dữ liệu và vận hành thường đơn giản hơn active-active | Failover có thể cần thời gian; standby phải được kiểm thử và có capacity |
| **Multi-region active-active** | Nhiều region cùng nhận traffic và phục vụ request | Có thể giảm latency địa lý và tiếp tục phục vụ khi một region lỗi | Phức tạp về ghi dữ liệu, xung đột, routing, consistency và vận hành |
| **Multi-region read replica** | Một region nhận ghi chính; region khác phục vụ một phần đọc từ replica | Giảm latency đọc và tải lên primary | Replica lag; thao tác ghi vẫn phụ thuộc region chính |

Multi-region không chỉ là chạy thêm Pod ở một khu vực khác. Cần xác định traffic được định tuyến ra sao, dữ liệu được sao chép thế nào, nơi nào có quyền ghi, cách failover và cách tránh hai region cùng nhận vai trò primary ngoài dự kiến.

### Active-passive

Trong active-passive, region chính xử lý traffic production. Region dự phòng có thể chạy đầy đủ workload nhưng không nhận request thông thường, hoặc chỉ giữ một phần năng lực và scale lên khi failover.

Ưu điểm là thường chỉ có một nơi ghi dữ liệu chính, giảm xung đột và đơn giản hóa nghiệp vụ. Đổi lại, thời gian khôi phục phụ thuộc vào việc phát hiện lỗi, chuyển traffic, nâng capacity, promote database và xác minh dịch vụ.

### Active-active

Trong active-active, nhiều region cùng nhận traffic. Cách này có thể giảm latency cho người dùng ở nhiều địa lý và không cần chờ khởi động một region standby. Nhưng ứng dụng phải xử lý dữ liệu cập nhật đồng thời, thứ tự event, conflict, idempotency và chính sách định tuyến khi một region mất.

Nếu database không hỗ trợ ghi đa vùng theo semantics phù hợp, có thể dùng phân vùng dữ liệu theo tenant/region hoặc giữ một writer authority cho mỗi partition. Không nên bật ghi active-active chỉ vì có hai cluster đang chạy.

## 5. Triển khai theo cluster Kubernetes

Cluster là miền quản lý của Kubernetes: có control plane, node, API resources, scheduler, controllers và các chính sách cấu hình. Một cluster có thể trải trên nhiều AZ trong một region, nhưng các cluster riêng thường được dùng để tách môi trường, region, tenant hoặc miền vận hành.

| Phạm vi cluster | Cách bố trí | Trường hợp phù hợp |
| --- | --- | --- |
| Một cluster, một AZ | Control plane và node/workload trong một AZ | Dev/test hoặc dịch vụ chấp nhận rủi ro AZ |
| Một cluster, multi-AZ | Node pool ở nhiều AZ trong cùng region | Production cần chịu lỗi AZ với một control plane quản lý chung |
| Nhiều cluster trong một region | Các cluster độc lập cùng region, có thể chia workload hoặc tách miền quản trị | Tách team/tenant, nâng cấp cluster độc lập hoặc giới hạn blast radius control plane |
| Nhiều cluster, nhiều region | Mỗi region có cluster riêng; traffic và dữ liệu được điều phối liên vùng | Disaster recovery, latency địa lý hoặc yêu cầu vận hành đa vùng |

### Một cluster trải trên nhiều AZ

Mô hình này thường có một control plane logic quản lý node ở nhiều AZ. Scheduler cần được cung cấp thông tin topology; workload có thể dùng topology spread constraints hoặc anti-affinity để tránh dồn tất cả replica vào cùng AZ.

Ưu điểm là Service discovery và quản lý workload tương đối thống nhất. Tuy nhiên, cần hiểu giới hạn của storage, network, control plane và dịch vụ managed Kubernetes đang dùng. Một số dịch vụ cloud cung cấp control plane được quản lý và node pool multi-AZ; cấu hình cụ thể phụ thuộc nhà cung cấp.

### Nhiều cluster độc lập

Hai cluster độc lập có API server, node, namespace, Service và tài nguyên riêng. Việc triển khai một release lên cluster A không tự cập nhật cluster B. Cần có pipeline, GitOps hoặc release orchestrator quản lý image digest, manifest, cấu hình và thứ tự rollout ở từng cluster.

Nhiều cluster giúp tách miền lỗi và quyền quản trị, nhưng tạo thêm việc vận hành: quản lý credential, policy, observability, certificate, service discovery, network connectivity, version skew và nâng cấp control plane. Nếu cần multi-region, nhiều cluster độc lập thường dễ kiểm soát ranh giới region hơn một cluster stretched qua khoảng cách địa lý lớn.

Không nên mặc định kéo một Kubernetes cluster qua nhiều region địa lý. Độ trễ mạng và sự cố liên vùng có thể ảnh hưởng control plane, etcd quorum, node heartbeat và hoạt động điều phối. Thiết kế multi-region thường dùng cluster riêng theo region và một lớp routing/management ở phía trên.

## 6. Phân biệt AZ, region và cluster qua ví dụ

Giả sử một công ty chạy `checkout-api` trên cloud:

- Có ba Pod trong một node: nhiều instance nhưng chưa chắc có dự phòng node.
- Có ba Pod trên ba node trong AZ-a: chịu được một số lỗi instance/node, nhưng vẫn cùng failure domain AZ.
- Có Pod trên node thuộc AZ-a, AZ-b và AZ-c: multi-AZ trong một region.
- Có cluster `checkout-prod-sg` và `checkout-prod-jp`: multi-cluster, có thể là multi-region nếu hai cluster nằm ở hai region địa lý khác nhau.
- Có một database primary ở Singapore và read replica ở region khác: multi-region compute nhưng dữ liệu ghi vẫn phụ thuộc region primary.

| Thiết kế | Phạm vi thực tế | Sự cố còn có thể làm ngừng dịch vụ |
| --- | --- | --- |
| 3 Pod trên cùng node | Multi-instance | Node, AZ hoặc region lỗi |
| 3 node cùng AZ | Multi-instance, single-AZ | AZ hoặc region lỗi |
| 3 AZ trong một region | Multi-AZ | Region, control plane/dịch vụ dùng chung hoặc dữ liệu lỗi |
| 2 cluster trong cùng region | Multi-cluster, single-region | Region hoặc dependency dùng chung lỗi |
| 2 cluster ở hai region | Multi-cluster, multi-region | Lỗi toàn cầu, control plane quản lý chung, DNS/global routing hoặc dữ liệu chung lỗi |

Tên gọi “multi-region” cần được xác minh bằng vị trí cloud region thực tế, không phải chỉ dựa vào số cluster. Hai cluster trong cùng region vẫn là multi-cluster nhưng không phải multi-region.

## 7. Phân bố Pod qua AZ bằng topology spread constraints

Trong Kubernetes, topology spread constraints giúp scheduler phân bố Pod qua các miền topology như zone hoặc hostname. Ví dụ dưới đây yêu cầu ba replica được phân bố tương đối đều giữa các zone có node phù hợp:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
```

Ví dụ này giả định các node có label `topology.kubernetes.io/zone` đúng và có capacity ở các zone cần dùng. `maxSkew: 1` giới hạn chênh lệch số Pod giữa các topology domain đủ điều kiện theo semantics của scheduler. `DoNotSchedule` có thể khiến Pod Pending nếu không thể đáp ứng ràng buộc; đó là hành vi cần cân nhắc khi một AZ mất hoặc thiếu capacity.

Để quan sát vị trí Pod:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe pod <pod-name> -n checkout
```

Không chỉ kiểm tra số replica mong muốn. Hãy xác minh Pod đang chạy thực tế ở các zone nào và kiểm tra event nếu scheduler không thể phân bố. Có thể kết hợp pod anti-affinity, node affinity, taint/toleration và nhiều node pool; lựa chọn phụ thuộc topology và yêu cầu capacity.

### Khi một AZ không khả dụng

Nếu `DoNotSchedule` yêu cầu cân bằng trên ba zone nhưng một zone mất, scheduler có thể không đặt được Pod mới theo điều kiện hiện tại. Nhóm vận hành cần có kế hoạch cho tình huống này: nới constraint có kiểm soát, cho phép dồn Pod vào các AZ còn lại, hoặc dùng cấu hình khác theo mức ưu tiên availability. Cần bảo đảm AZ còn lại đủ capacity và không tạo tình trạng tất cả replica bị dồn vào một miền lỗi.

## 8. Load balancing và định tuyến giữa các phạm vi

Khi ứng dụng chạy ở nhiều AZ hoặc region, phải có cơ chế chọn backend. Lớp định tuyến có thể ở trong cluster, ở regional load balancer hoặc ở global traffic manager.

| Lớp định tuyến | Phạm vi thường điều khiển | Ví dụ chức năng |
| --- | --- | --- |
| Kubernetes Service | Pod endpoint trong cluster | Chọn Pod Ready theo selector |
| Ingress/Gateway | Route tới Service hoặc backend trong một cluster/edge | Host/path/header routing, TLS termination |
| Regional load balancer | Backend trong một region hoặc nhiều AZ | Health check, zone balancing và connection draining |
| Global load balancer / traffic manager | Chọn region hoặc endpoint địa lý | Latency-based, weighted, geolocation hoặc failover routing |
| DNS | Trả địa chỉ endpoint theo record và policy | Weighted/latency/failover DNS tùy provider |

Global routing có thể dựa trên health check, latency, địa lý hoặc trọng số. Tuy nhiên, health check cần kiểm tra đúng khả năng phục vụ; một endpoint `/healthz` trả 200 trong khi database đã mất kết nối có thể khiến traffic tiếp tục được gửi vào region không thể xử lý nghiệp vụ.

DNS-based failover chịu ảnh hưởng của TTL, resolver cache và kết nối đang mở. Nếu yêu cầu chuyển vùng nhanh, cần hiểu thời gian hội tụ thực tế và cân nhắc global load balancer có health-aware routing. Dù dùng cơ chế nào, phải kiểm tra traffic đã chuyển thực sự và kết nối tới region cũ đã được drain.

## 9. Dữ liệu và trạng thái trong multi-AZ / multi-region

Ứng dụng có thể stateless, nhưng hệ thống thường phụ thuộc database, cache, object storage, queue hoặc session. Khả năng phục hồi của compute không có ý nghĩa nếu dữ liệu không thể truy cập.

### Multi-AZ data layer

Trong một region, database managed có thể cung cấp standby hoặc synchronous replication qua AZ theo loại dịch vụ. Cần xem rõ:

- Replica đồng bộ hay bất đồng bộ.
- Failover tự động hay cần thao tác thủ công.
- Endpoint database có giữ nguyên sau failover không.
- Ứng dụng xử lý reconnect và transaction đang mở thế nào.
- Có thể mất giao dịch đã xác nhận trong một số kiểu failover không.

Không suy ra database đã multi-AZ chỉ vì application Pod ở nhiều AZ. Kiểm tra topology database riêng.

### Multi-region data layer

Replication liên vùng thường có độ trễ và có thể bất đồng bộ. Nếu region nguồn gặp sự cố trước khi replica nhận hết log, có thể mất một phần giao dịch đã được ghi nhận ở region nguồn. Active-active còn cần quy tắc giải quyết xung đột khi hai nơi cùng ghi cùng một dữ liệu.

Trước khi chọn mô hình dữ liệu, xác định:

- **RPO:** lượng dữ liệu tối đa có thể chấp nhận mất.
- **RTO:** thời gian mục tiêu để khôi phục dịch vụ.
- **Consistency:** đọc sau ghi có cần thấy ngay dữ liệu mới ở mọi region không?
- **Write authority:** region nào có quyền ghi một bản ghi/tenant/partition?
- **Conflict resolution:** xử lý thế nào khi hai region cập nhật cùng dữ liệu?
- **Failback:** sau khi region cũ phục hồi, đồng bộ và đưa nó trở lại vai trò phục vụ ra sao?

### Stateless và stateful workload

| Loại workload | Khả năng di chuyển | Điều cần chuẩn bị |
| --- | --- | --- |
| API stateless | Có thể chạy nhiều replica/region nếu dependency sẵn sàng | Identity, routing, config, secret và dependency access |
| Worker stateless | Có thể chạy ở nhiều region nếu điều phối queue đúng | Consumer group, idempotency, ownership và tránh xử lý trùng |
| Database | Không thể chỉ nhân bản Pod như API | Replication, backup, failover, consistency và fencing |
| StatefulSet/Persistent Volume | Phụ thuộc storage topology và cơ chế replication | Volume attachment, snapshot, restore và đồng bộ dữ liệu |
| Cache | Có thể tái tạo hoặc replication tùy dữ liệu | Cache warm-up, consistency và tránh stampede |
| Scheduler/cron | Có thể chạy nhiều bản nhưng cần một owner logic | Leader election, distributed lock hoặc phân vùng lịch |

Không đặt một StatefulSet có volume cục bộ ở nhiều region rồi giả định dữ liệu tự đồng bộ. Cần giải pháp storage/database được thiết kế cho replication và phục hồi tương ứng.

## 10. Lựa chọn chiến lược triển khai theo phạm vi

Phạm vi hạ tầng và chiến lược cập nhật ứng dụng là hai quyết định liên quan nhưng khác nhau. Một hệ thống multi-AZ vẫn có thể dùng Rolling Update. Một hệ thống multi-region có thể dùng Blue-Green riêng trong từng region và Canary khi mở traffic toàn cầu.

| Phạm vi | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Một instance | Có thể gây downtime toàn instance | Không có ý nghĩa nếu chỉ có một replica, trừ khi có backend khác | Có thể cần hai instance | Có thể chia request nếu có router và backend khác |
| Nhiều instance cùng AZ | Có thể ngừng toàn bộ nhóm trong lúc thay | Thay từng replica, nhưng AZ vẫn là miền lỗi chung | Cần thêm capacity cho môi trường Green | Chia traffic tới một phần instance mới |
| Multi-AZ trong một region | Có thể vẫn gián đoạn nếu toàn bộ replica bị dừng | Có thể duy trì phục vụ nếu placement/capacity/probe đúng | Có thể chuyển giữa hai nhóm workload phân bố qua AZ | Có thể mở dần theo request hoặc cohort trong region |
| Multi-region, multi-cluster | Cần điều phối từng region; tránh dừng đồng thời tất cả | Có thể rollout lần lượt từng cluster/region | Có thể chuyển traffic từng region sang Green | Có thể mở Canary theo region/cohort/weight |

Không có chiến lược nào tự cung cấp disaster recovery. Rolling Update giảm rủi ro thay Pod nhưng không cứu được region bị mất. Blue-Green có backend dự phòng nhưng nếu cả hai dùng chung database lỗi thì chuyển traffic không khôi phục dịch vụ. Canary giới hạn phạm vi phát hành nhưng không bảo vệ khỏi lỗi hạ tầng toàn vùng.

## 11. Trình tự rollout khi có nhiều cluster hoặc region

Khi có nhiều cluster/region, cần chọn thứ tự phát hành để giảm nguy cơ một lỗi chung lan ra toàn hệ thống.

Một trình tự tham khảo:

1. Kiểm tra artifact, manifest, cấu hình, migration và khả năng tương thích.
2. Triển khai vào cluster/region nội bộ hoặc staging có topology gần production.
3. Triển khai vào một cluster hoặc một region production có phạm vi giới hạn.
4. Quan sát SLO, dữ liệu, replication lag, traffic và dependency.
5. Nếu đạt, triển khai sang region/cluster tiếp theo theo thứ tự đã định.
6. Chỉ mở rộng toàn bộ sau khi mỗi miền đã qua promotion gate.
7. Sau phát hành, xác minh traffic và dữ liệu ở mọi region; cập nhật release record.

Tránh triển khai đồng thời tất cả region nếu mục tiêu là giới hạn blast radius. Tuy nhiên, thứ tự phải tính đến schema dùng chung. Nếu migration không tương thích giữa các phiên bản, một region được nâng cấp trước có thể làm region còn lại lỗi. Hãy dùng expand–migrate–contract và kiểm thử tương thích trước rollout đa vùng.

### Ví dụ lịch rollout

| Chặng | Phạm vi | Điều kiện đi tiếp |
| --- | --- | --- |
| 0 | Staging multi-AZ | Smoke test, migration và failover test đạt |
| 1 | Region A, một cluster | Health, latency, data correctness và rollback đạt |
| 2 | Phần còn lại của Region A | SLO ổn định ở tải cao hơn |
| 3 | Region B, một cluster | Replication, routing và dependency đạt |
| 4 | Các cluster/region còn lại | Không có lỗi liên vùng; capacity và data lag trong ngưỡng |

Đây là ví dụ; hệ thống có thể chọn region ít traffic trước hoặc region đại diện nhất tùy mục tiêu. Không nên chọn region đầu chỉ vì nó ít người dùng nếu nó không đại diện cho topology hoặc dependency chính.

## 12. Kiểm thử sự cố theo từng failure domain

Để biết phạm vi triển khai có thực sự tạo dự phòng, cần diễn tập sự cố theo từng miền. Chỉ xem sơ đồ kiến trúc hoặc trạng thái replica không đủ chứng minh khả năng phục hồi.

| Kịch bản | Câu hỏi kiểm thử | Bằng chứng |
| --- | --- | --- |
| Một Pod/instance crash | Service có loại endpoint và duy trì request không? | Error rate, restart, endpoint và thời gian phục hồi |
| Một node mất | Pod có được scheduler tạo lại ở node khác không? | Pod placement, event và capacity |
| Một AZ mất | Các AZ còn lại có đủ capacity và database còn phục vụ không? | Failover time, SLO, load và DB topology |
| Một cluster lỗi | Cluster khác có nhận traffic và có đủ dependency không? | Global routing, health check, access và workload state |
| Một region mất | Traffic/data có chuyển sang region khác theo RTO/RPO không? | Thời gian phát hiện, failover, dữ liệu mất/lag và smoke test |
| Link liên vùng bị partition | Hệ thống tránh split-brain và ghi xung đột ra sao? | Quorum, write fencing, conflict handling và audit |
| Control plane/global service lỗi | Dịch vụ đang chạy có tiếp tục phục vụ không? | Hành vi data plane, DNS, identity, secret và pipeline |

Diễn tập cần có phạm vi và điều kiện dừng rõ ràng. Với production, thực hiện theo kế hoạch được duyệt và có người điều phối. Có thể bắt đầu bằng môi trường staging hoặc fault injection giới hạn trước khi diễn tập sự cố diện rộng.

## 13. Các lỗi thiết kế multi-AZ và multi-region thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Gọi nhiều replica là multi-AZ dù tất cả ở cùng AZ | Một sự cố AZ làm toàn bộ replica mất | Xác minh node/Pod placement theo topology label |
| Chạy nhiều AZ nhưng thiếu capacity dự phòng | Các AZ còn lại quá tải khi một AZ mất | Load test kịch bản mất một AZ và giữ headroom phù hợp |
| Chỉ nhân bản application, quên database | API vẫn lỗi khi DB hoặc storage mất | Lập bản đồ và kiểm thử mọi dependency stateful |
| Gọi hai cluster cùng region là multi-region | Không chịu được sự cố toàn region | Kiểm tra region thực tế của cluster và data plane |
| Dùng một cluster kéo dài qua nhiều region | Latency/partition ảnh hưởng control plane và quorum | Dùng cluster riêng theo region khi cần đa vùng địa lý |
| Active-active nhưng không có conflict policy | Dữ liệu ghi đồng thời bị mất hoặc ghi đè | Xác định write authority, partition và conflict resolution |
| Failover chỉ đổi DNS | Client vẫn cache endpoint cũ | Đo TTL/cache, dùng global routing phù hợp và kiểm tra traffic thực |
| Không diễn tập failback | Region cũ quay lại gây split-brain hoặc dữ liệu lệch | Có runbook đồng bộ, fencing và xác minh trước khi nhận ghi |
| Rollout đồng thời mọi region | Lỗi release lan rộng, khó xác định nguyên nhân | Triển khai tuần tự theo ring/region với promotion gate |

## 14. Thực hành: thiết kế phạm vi triển khai cho Checkout API

**Bối cảnh:** `checkout-api` phục vụ khách hàng ở Đông Nam Á. Nhóm hiện chạy ba replica trong một Kubernetes cluster và muốn tăng khả năng chịu lỗi. Có yêu cầu tiếp tục phục vụ khi một AZ gặp sự cố; trong tương lai cần phương án phục hồi nếu một region không khả dụng.

### Phần A — Xác định phạm vi hiện tại

1. Liệt kê số Pod, node, node pool, AZ và region của cluster.
2. Kiểm tra database, cache, queue, object storage, ingress và secret manager đang nằm ở đâu.
3. Vẽ request path từ client qua global/regional load balancer tới Service và Pod.
4. Phân biệt rõ phần nào là multi-instance, multi-AZ, multi-cluster hoặc multi-region.

### Phần B — Thiết kế multi-AZ

1. Chọn node pool ở ít nhất hai AZ theo khả năng của nền tảng.
2. Cấu hình topology spread constraints hoặc anti-affinity để phân bố replica.
3. Xác nhận load balancer và database có khả năng chịu lỗi AZ.
4. Tính capacity khi một AZ mất; kiểm tra Pod có thể được lập lịch ở AZ còn lại.
5. Diễn tập dừng một node hoặc mô phỏng một AZ không khả dụng trong môi trường phù hợp.

### Phần C — Thiết kế multi-region

1. Chọn active-passive hoặc active-active dựa trên RTO, RPO và yêu cầu latency.
2. Tạo cluster riêng ở region dự phòng; pin cùng release/artifact và cấu hình tương ứng.
3. Xác định replication database, write authority, queue và storage.
4. Cấu hình global traffic routing và health check có kiểm tra khả năng phục vụ nghiệp vụ.
5. Diễn tập failover và failback, đo thời gian chuyển traffic và độ lệch dữ liệu.

### Phần D — Lập kế hoạch rollout theo region

1. Chọn region/cluster đầu tiên có phạm vi phù hợp.
2. Triển khai phiên bản mới, kiểm tra SLO và dữ liệu.
3. Chỉ mở region tiếp theo khi promotion gate đạt.
4. Thử rollback một cluster và đánh giá ảnh hưởng của schema dùng chung.
5. Cập nhật sơ đồ topology, runbook và release record.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Instance scope | Replica, Pod/VM, node placement và health |
| AZ scope | AZ ID/zone label, số replica mỗi AZ và capacity sau khi mất một AZ |
| Region scope | Region của compute, database, storage và routing |
| Cluster scope | Cluster ID, control plane, node pool và cách triển khai release |
| Data topology | Primary/replica, replication mode/lag, write authority và RPO |
| Traffic | Regional/global routing, health check, DNS TTL và thời gian hội tụ |
| Failover | Kịch bản, thời gian phát hiện/chuyển, lỗi và dữ liệu bị ảnh hưởng |
| Failback | Cách đồng bộ lại, xác nhận consistency và thời điểm nhận traffic trở lại |
| Rollout | Thứ tự region/cluster, promotion gate và kết quả từng chặng |

## 15. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt instance, AZ, geographic region và Kubernetes cluster.
2. Giải thích vì sao nhiều replica không tự động tạo multi-AZ hoặc multi-region.
3. Nhận diện cluster multi-AZ, nhiều cluster trong một region và nhiều cluster ở nhiều region.
4. Chọn mô hình single-region, multi-AZ, active-passive hoặc active-active theo RTO/RPO và yêu cầu người dùng.
5. Phân bố Pod bằng topology spread constraints và xác minh placement thực tế.
6. Thiết kế routing và health check ở lớp Service, regional load balancer và global traffic manager.
7. Đánh giá database, storage, queue, session và worker theo failure domain.
8. Lập kế hoạch rollout tuần tự theo cluster/region và kiểm thử failover/failback.
9. Giải thích các giới hạn còn lại và bằng chứng cần có để khẳng định khả năng phục hồi.

Phạm vi triển khai phải được mô tả bằng miền lỗi mà nó thực sự bao phủ. Nhiều instance giúp chịu lỗi process; nhiều AZ giúp chịu lỗi một vùng hạ tầng trong region; nhiều region giúp chuẩn bị cho sự cố địa lý rộng hơn; nhiều cluster tạo các miền quản trị Kubernetes độc lập. Chỉ khi compute, traffic, dữ liệu và quy trình vận hành cùng được thiết kế theo phạm vi đó, hệ thống mới có khả năng phục hồi tương ứng.
