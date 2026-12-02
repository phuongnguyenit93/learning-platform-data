# Đánh giá lỗi tương quan do dùng chung nút, vùng, mạng hoặc lưu trữ

Chạy nhiều bản sao của một ứng dụng thường giúp tăng khả năng phục vụ khi một Pod hoặc một node gặp lỗi. Tuy nhiên, số lượng replica không tự động tạo ra tính sẵn sàng cao. Nếu tất cả Pod cùng nằm trên một node, cùng một zone, cùng đi qua một đường mạng hoặc cùng ghi vào một backend lưu trữ duy nhất, một sự cố ở thành phần dùng chung có thể làm hỏng tất cả bản sao cùng lúc.

Đây là **lỗi tương quan** (correlated failure): nhiều thành phần tưởng như độc lập lại bị ảnh hưởng bởi cùng một nguyên nhân hoặc cùng một failure domain. Thiết kế availability cần nhận diện những điểm phụ thuộc chung, phân bố workload qua các miền lỗi phù hợp và kiểm chứng rằng dịch vụ vẫn hoạt động khi một miền bị mất.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes scheduling, discovery, lưu trữ, tự phục hồi và quản lý vòng đời workload trên cluster. Bài học này tập trung vào cách đánh giá lỗi tương quan do dùng chung node, zone, network hoặc storage, từ đó xác định mức dự phòng thực tế và giới hạn của từng phương án.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích lỗi tương quan và phân biệt nó với lỗi độc lập của một Pod hoặc node.
- Xác định các failure domain trong kiến trúc Kubernetes và hạ tầng bên dưới.
- Phân tích rủi ro khi các replica cùng phụ thuộc một node, zone, đường mạng hoặc backend lưu trữ.
- Dùng topology spread constraints và pod anti-affinity để phân tán workload.
- Đánh giá ảnh hưởng của storage topology, DNS, load balancer và dependency dùng chung.
- Xây dựng kịch bản kiểm thử mất một node hoặc zone và xác minh dịch vụ vẫn phục vụ.

## 1. Lỗi tương quan là gì?

Giả sử một Deployment có ba replica. Nếu một Pod bị lỗi do process crash, hai Pod còn lại có thể tiếp tục phục vụ. Đây là trường hợp lỗi riêng lẻ, trong đó các bản sao còn lại không bị ảnh hưởng trực tiếp.

Nhưng nếu cả ba Pod nằm trên cùng node và node đó mất điện, cả ba bản sao cùng mất khả năng phục vụ. Nếu chúng nằm trên ba node khác nhau nhưng cả ba node thuộc cùng một zone đang mất kết nối mạng, dịch vụ vẫn có thể ngừng hoạt động. Nếu Pod được phân tán qua nhiều zone nhưng cùng dùng một database không có dự phòng, database lỗi vẫn có thể làm mọi replica không xử lý được request.

Một lỗi tương quan thường có ba đặc điểm:

- **Có thành phần hoặc điều kiện dùng chung:** cùng node, zone, switch, route, DNS, storage backend, control plane, credential hoặc cấu hình.
- **Một nguyên nhân ảnh hưởng nhiều bản sao:** sự cố có thể làm nhiều Pod mất kết nối, mất dữ liệu hoặc không thể khởi động cùng lúc.
- **Dự phòng danh nghĩa cao hơn dự phòng thực tế:** số replica lớn nhưng các replica không độc lập trước nguyên nhân đang xét.

### Failure domain

Failure domain là phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một sự cố. Trong một hệ thống Kubernetes, các miền lỗi có thể lồng nhau:

| Miền lỗi | Ví dụ nguyên nhân | Phạm vi có thể bị ảnh hưởng |
|---|---|---|
| Container/process | Bug, deadlock, OOM, image lỗi | Một hoặc nhiều container dùng cùng image/cấu hình |
| Pod | Pod sandbox lỗi, volume mount lỗi | Một Pod |
| Node | Mất điện, kernel panic, kubelet/runtime hỏng | Các Pod trên cùng node |
| Rack hoặc nhóm máy | Lỗi nguồn điện, top-of-rack switch | Nhiều node trong cùng khu vực vật lý |
| Zone | Mất điện, mạng hoặc dịch vụ hạ tầng của một availability zone | Nhiều node và storage trong zone |
| Region | Sự cố mạng, control plane hoặc dịch vụ vùng | Nhiều zone trong một region |
| Network path | Router, firewall, NAT, DNS hoặc load balancer dùng chung | Các workload phụ thuộc đường đi đó |
| Storage backend | Cluster lưu trữ, control plane CSI hoặc pool dữ liệu lỗi | Nhiều PVC/Pod dùng chung backend |
| Control plane | API server, etcd hoặc dịch vụ quản lý cluster lỗi | Scheduling, reconciliation và thao tác quản trị |
| Cấu hình/credential | Secret sai, chứng thư hết hạn, policy lỗi | Mọi replica cùng dùng cấu hình hoặc danh tính đó |

Các miền lỗi thực tế phụ thuộc nhà cung cấp cloud, nền tảng ảo hóa và kiến trúc cluster. Hai node khác tên không nhất thiết thuộc hai failure domain độc lập; chúng có thể cùng rack, cùng switch hoặc cùng zone.

## 2. Vì sao số replica không đủ để bảo đảm availability?

Khi các replica độc lập và dịch vụ chỉ cần ít nhất một replica hoạt động, khả năng tất cả replica cùng lỗi có thể giảm nhanh khi tăng số lượng bản sao. Với giả định các replica có availability bằng nhau và lỗi độc lập:

\[
A_{\text{replicas}} = 1 - (1-A_{\text{replica}})^n
\]

Ví dụ, mỗi replica có availability 99,9%. Hai replica độc lập về mặt lỗi ứng dụng có availability lý thuyết:

\[
1-(1-0.999)^2 = 0.999999
\]

Tương đương khoảng 99,9999% cho riêng lớp replica trong mô hình đơn giản. Nhưng giả định độc lập thường không đúng nếu các bản sao dùng chung hạ tầng.

Một dịch vụ còn cần network, storage, database, DNS và đường vào. Nếu các thành phần đó là điều kiện bắt buộc, availability tổng thể bị giới hạn bởi các dependency chung. Với mô hình minh họa trong đó hai replica độc lập có availability 99,9% nhưng cùng phụ thuộc một database có availability 99,9%:

\[
A_{\text{service}} \approx
0.999 \times [1-(1-0.999)^2]
\]

Kết quả xấp xỉ 99,8999%, giả định database và lớp replica độc lập với nhau. Hai replica không làm database dùng chung sẵn sàng hơn. Nếu database là điểm lỗi duy nhất, việc tăng replica ứng dụng không loại bỏ được điểm lỗi đó.

Các công thức availability chỉ có ý nghĩa khi mô hình dependency và giả định độc lập được nêu rõ. Không nên nhân hoặc cộng các tỷ lệ một cách máy móc khi có lỗi tương quan, failover phụ thuộc cùng control plane hoặc các thành phần cùng chịu ảnh hưởng bởi một sự kiện.

## 3. Lỗi tương quan do dùng chung node

Đặt nhiều replica trên cùng node tạo ra một điểm lỗi chung. Khi node bị mất điện, kernel panic, hết tài nguyên hoặc kubelet/runtime ngừng hoạt động, tất cả Pod trên node có thể cùng mất khả năng phục vụ.

### Các tình huống thường gặp

- Deployment có ba replica nhưng scheduler đặt cả ba trên một node vì không có ràng buộc phân bố.
- Node gặp MemoryPressure hoặc DiskPressure khiến nhiều Pod cùng bị evict hoặc restart.
- Container runtime lỗi làm các container trên node không thể khởi chạy hoặc bị ảnh hưởng.
- CNI hoặc interface mạng của node lỗi khiến các Pod trên node mất kết nối dù process vẫn chạy.
- Node được drain để bảo trì, nhưng cluster không có đủ headroom để đặt Pod sang node khác.

### Phân tán theo hostname

Pod topology spread constraint có thể yêu cầu phân bố replica qua các node bằng topology key **kubernetes.io/hostname**. Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: catalog
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
~~~

Với ba node đủ điều kiện và ba replica, cấu hình này khuyến khích phân bố cân bằng theo hostname. **maxSkew: 1** giới hạn chênh lệch số Pod giữa các topology domain được xét; **DoNotSchedule** khiến scheduler giữ Pod ở Pending nếu không thể đáp ứng ràng buộc.

Một lựa chọn khác là pod anti-affinity, yêu cầu Pod cùng nhãn không được đặt trên cùng hostname. Anti-affinity dạng required có thể làm workload không schedule được nếu số node đủ điều kiện ít hơn số replica. Soft preference linh hoạt hơn nhưng không bảo đảm phân tán trong mọi tình huống.

Phân tán theo node giúp chịu lỗi một node, nhưng chưa bảo vệ khỏi lỗi rack, switch hoặc zone nếu các node vẫn dùng chung hạ tầng bên dưới.

## 4. Lỗi tương quan do dùng chung zone

Một availability zone thường là một miền hạ tầng riêng trong region, có thể có nguồn điện, mạng và tài nguyên tính toán riêng. Nếu tất cả replica chạy trong cùng zone, sự cố zone có thể làm dịch vụ mất toàn bộ bản sao dù mỗi Pod nằm trên node khác nhau.

### Phân tán qua nhiều zone

Khi cluster có node ở nhiều zone, có thể dùng topology spread constraint với key **topology.kubernetes.io/zone**:

~~~yaml
spec:
  replicas: 6
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: catalog
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
~~~

Nếu có ba zone đủ điều kiện, sáu replica có thể được phân bố gần như hai Pod mỗi zone. Khi một zone mất, các replica ở zone còn lại có thể tiếp tục phục vụ nếu network, dependency, capacity và storage cho phép.

**topology.kubernetes.io/zone** phải được node gắn đúng theo hạ tầng. Không nên tự gán nhãn giả để tạo cảm giác có nhiều zone. Nếu các node thực tế cùng nằm trong một zone nhưng được gắn nhãn khác nhau, scheduler có thể phân bố theo nhãn mà không tạo được độc lập vật lý.

### Ràng buộc phân tán và khả năng schedule

Ràng buộc **DoNotSchedule** có thể làm Pod Pending khi một zone mất hoặc không còn đủ node. Đây có thể là hành vi an toàn nếu không muốn dồn mọi replica vào một miền lỗi còn lại; nhưng cũng có thể làm giảm capacity trong sự cố. **ScheduleAnyway** cho phép scheduler ưu tiên giảm skew nhưng vẫn đặt Pod khi không đạt phân bố lý tưởng.

Hãy chọn hành vi dựa trên mục tiêu:

- Nếu ưu tiên tránh tập trung replica, chấp nhận một số Pod Pending khi topology không đủ.
- Nếu ưu tiên duy trì số replica, cho phép scheduler đặt lệch khi một zone không khả dụng, nhưng cần đánh giá rủi ro tập trung.
- Với workload quan trọng, nên kết hợp phân tán zone với headroom đủ lớn ở các zone còn lại.

### Chịu lỗi zone cần nhiều hơn Pod spread

Để chịu được mất một zone, cần xác minh:

- Có đủ CPU và memory ở các zone còn lại để chạy workload quan trọng.
- Load balancer hoặc gateway có thể gửi traffic đến các zone còn hoạt động.
- DNS, NAT, firewall, route và kết nối liên zone không phụ thuộc zone bị lỗi.
- Storage và database có bản sao hoặc phương án truy cập dữ liệu ở zone còn lại.
- Các dependency như broker, cache, identity và secret manager không bị giới hạn ở zone đó.
- Quy trình failover không cần thao tác thủ công phụ thuộc control plane đang bị ảnh hưởng.

## 5. Lỗi tương quan do dùng chung network

Pod có thể chạy trên nhiều node và nhiều zone nhưng vẫn không giao tiếp được nếu đường mạng chung bị lỗi. Network failure có thể nằm ở nhiều lớp:

- CNI plugin hoặc dataplane trên node.
- Overlay network, routing hoặc tunnel giữa các node.
- Switch, router, firewall hoặc route table dùng chung.
- NAT gateway hoặc egress gateway mà nhiều workload cùng đi qua.
- DNS resolver hoặc service discovery.
- Load balancer, ingress controller hoặc gateway nhận traffic từ bên ngoài.
- Network policy hoặc security rule được triển khai sai trên diện rộng.

### Ví dụ về một điểm lỗi mạng chung

Giả sử các Pod ứng dụng được phân bố ở ba zone nhưng mọi request ra database ở một mạng riêng đều đi qua một firewall cluster duy nhất. Nếu firewall đó mất kết nối hoặc rule bị cập nhật sai, cả ba zone đều không truy cập được database. Replica ứng dụng vẫn Running và Ready nếu readiness không kiểm tra dependency, nhưng request nghiệp vụ thất bại.

### Cách giảm lỗi tương quan mạng

- Tránh một NAT, firewall hoặc gateway đơn lẻ làm điểm nghẽn cho toàn bộ zone nếu yêu cầu availability cao.
- Dùng nhiều instance hoặc nhiều đường đi theo khả năng của nền tảng; kiểm tra chúng có thực sự độc lập hay cùng dùng control plane/backend.
- Triển khai DNS resolver có redundancy và kiểm tra cả đường phân giải nội bộ lẫn bên ngoài.
- Phân bố ingress/gateway qua nhiều node và zone; cấu hình health check để loại instance lỗi.
- Theo dõi packet loss, retransmission, connection errors, DNS latency, conntrack usage và network throughput.
- Kiểm thử đường đi từ client đến Service, giữa Pod với Pod và từ Pod đến dependency bên ngoài.

NetworkPolicy hoặc cấu hình CNI có thể áp dụng đồng loạt trên nhiều Pod. Một thay đổi policy sai có thể tạo lỗi tương quan dù các thành phần vật lý vẫn khỏe. Vì vậy, cần rollout policy có kiểm soát và có cách kiểm tra kết nối trước/sau thay đổi.

## 6. Lỗi tương quan do dùng chung storage

Nhiều Pod có thể cùng phụ thuộc một storage backend. Khi backend, storage controller hoặc network storage gặp sự cố, nhiều workload cùng mất khả năng đọc/ghi.

Các tình huống thường gặp:

- Nhiều PVC nằm trên cùng một storage pool hoặc appliance.
- Database và backup cùng ghi vào một backend làm backend quá tải.
- Storage controller hoặc CSI control plane không thể provision/attach volume.
- Network path đến NFS hoặc storage array bị đứt.
- Volume có zone affinity nên Pod không thể chuyển sang zone khác.
- Một lỗi firmware hoặc thao tác vận hành ảnh hưởng đồng thời nhiều volume trong cùng hệ thống.

### PVC Bound không chứng minh storage độc lập

PVC **Bound** chỉ cho biết claim đã được bind với PV. Nó không cho biết volume có backend độc lập, hiệu năng đủ, replication liên zone hay khả năng phục hồi khi storage system gặp lỗi. Nhiều PV có thể chỉ là các volume logic khác nhau trên cùng một storage pool.

Access mode cũng không tạo bản sao dữ liệu. **ReadWriteOnce** hoặc **ReadWriteMany** mô tả cách volume được mount theo khả năng backend; chúng không tự cung cấp replication, backup hoặc consistency group.

### Storage topology và failover

Với block storage gắn với zone, volume có thể chỉ attach được vào node trong zone đó. Khi zone mất, Pod thay thế ở zone khác có thể Pending vì volume không thể di chuyển. **WaitForFirstConsumer** giúp scheduler và provisioner phối hợp chọn topology phù hợp khi cấp volume mới, nhưng không biến volume zone-bound hiện có thành volume đa zone.

Để chịu lỗi storage/zone, cần xác định backend có replication đồng bộ hay bất đồng bộ, cơ chế failover, thời gian attach lại, RPO/RTO và cách ứng dụng phục hồi sau khi volume được gắn. Snapshot trong cùng backend không phải phương án bảo vệ độc lập trước lỗi backend đó.

### Giảm điểm lỗi chung ở storage

- Dùng storage class và backend có mức redundancy phù hợp với mức quan trọng của dữ liệu.
- Phân biệt volume dữ liệu chính, replica, snapshot và backup ở các failure domain.
- Với database, dùng replication và failover native đã được kiểm thử; không chỉ dựa vào StatefulSet.
- Tách tải backup/analytics khỏi backend giao dịch nếu chúng có thể gây tranh chấp I/O.
- Theo dõi latency, IOPS, throughput, queue depth, capacity, backend health và CSI events.
- Diễn tập mất một storage path hoặc failover backend trong môi trường có kiểm soát.

## 7. Lỗi tương quan do cấu hình, image và dependency dùng chung

Không phải mọi lỗi tương quan đều đến từ phần cứng. Một bản phát hành có thể tạo lỗi đồng loạt nếu tất cả replica dùng cùng image lỗi, ConfigMap sai, Secret hết hạn hoặc policy không tương thích.

Ví dụ:

- Một image mới có bug làm process crash ở mọi Pod.
- ConfigMap production đổi endpoint database sang địa chỉ sai.
- Secret dùng chung bị rotate nhưng ứng dụng chưa reload.
- Chứng thư TLS hết hạn khiến mọi kết nối đến dependency bị từ chối.
- Một thay đổi RBAC làm controller không còn quyền cập nhật resource.
- Một NetworkPolicy mới chặn traffic từ tất cả replica đến broker.

Các cách giảm rủi ro:

- Phát hành theo canary hoặc rolling update có giới hạn, kiểm tra readiness và SLO trước khi mở rộng.
- Giữ image digest và phiên bản cấu hình có thể truy vết; có đường rollback.
- Tách credential theo môi trường và workload; kiểm soát rotation và thời hạn.
- Kiểm tra policy và manifest trong pipeline trước khi apply.
- Tránh để mọi replica cùng phụ thuộc vào một credential hoặc một endpoint không có phương án dự phòng.
- Có circuit breaker, retry với backoff và timeout để ngăn lỗi dependency lan rộng.

Tăng replica không giúp nếu tất cả replica chạy cùng lỗi logic hoặc cùng dùng cấu hình sai. Khi nguyên nhân là software/configuration common-mode, cần rollback hoặc sửa nguyên nhân chung.

## 8. Phân tích dependency graph và điểm lỗi chung

Một cách hiệu quả để tìm lỗi tương quan là vẽ dependency graph của dịch vụ. Bắt đầu từ request của người dùng, lần theo các thành phần bắt buộc để hoàn tất một giao dịch:

~~~text
Client
  |
  v
External Load Balancer
  |
  v
Ingress / Gateway
  |
  v
Service -> EndpointSlice -> Catalog Pods
                           |       |
                           v       v
                        Database  Cache
                           |
                           v
                      Persistent Storage
~~~

Sau đó hỏi với từng thành phần:

1. Có bao nhiêu instance hoặc đường đi độc lập?
2. Các instance có cùng node, zone, rack, network path hoặc backend không?
3. Nếu thành phần này mất, request có thể tiếp tục bằng đường nào?
4. Failover có tự động không, hay cần thao tác thủ công?
5. Thời gian phát hiện và phục hồi có nằm trong SLO không?
6. Cấu hình, credential hoặc control plane nào có thể làm nhiều instance cùng lỗi?

Một dependency được gọi là điểm lỗi chung khi nhiều nhánh của graph đều cần nó và không có đường thay thế khả dụng. Ví dụ, ba replica ứng dụng ở ba zone nhưng tất cả cần cùng một database primary không có failover thì database vẫn là điểm lỗi chung.

### Fault tree đơn giản

Có thể biểu diễn điều kiện mất dịch vụ bằng cây lỗi:

~~~text
Service unavailable
  OR
  +-- All application replicas unavailable
  |     OR
  |     +-- Shared node failure
  |     +-- Zone failure removes all replicas
  |     +-- Common bad release/configuration
  |
  +-- Required database unavailable
  |     OR
  |     +-- Storage backend failure
  |     +-- Database quorum lost
  |     +-- Shared network path failure
  |
  +-- Traffic cannot reach healthy replicas
        OR
        +-- Shared load balancer failure
        +-- DNS failure
        +-- Network policy/routing error
~~~

Sơ đồ này giúp nhìn thấy rằng availability không chỉ phụ thuộc số Pod. Mỗi nhánh cần được phân tích theo xác suất, thời gian phục hồi và biện pháp giảm thiểu riêng.

## 9. Thiết kế phân tán replica qua nhiều failure domain

Một thiết kế phổ biến cho dịch vụ quan trọng là chạy nhiều replica, phân bố qua nhiều node và nhiều zone, đồng thời duy trì capacity dự phòng ở các zone còn lại.

Ví dụ với ba zone:

| Zone | Node | Replica ứng dụng | Dependency |
|---|---|---:|---|
| zone-a | node-a1, node-a2 | 2 | Một phần database replica |
| zone-b | node-b1, node-b2 | 2 | Một phần database replica |
| zone-c | node-c1, node-c2 | 2 | Một phần database replica |

Đây chỉ là cách bố trí minh họa. Để thiết kế chịu lỗi zone, database phải có cơ chế replication/quorum phù hợp; load balancer phải loại zone lỗi; storage và network phải hỗ trợ failover; các zone còn lại phải có capacity đủ tiếp nhận workload.

### Topology spread constraints

Topology spread constraints cho phép khai báo mức chênh lệch Pod giữa các domain. Có thể kết hợp hai constraint: một theo zone và một theo hostname để giảm tập trung cả ở cấp zone lẫn node.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: catalog
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: catalog
~~~

Constraint zone ở ví dụ ưu tiên phân bố cân bằng và có thể giữ Pod Pending khi không thể đáp ứng. Constraint hostname cho phép scheduler linh hoạt hơn nếu số node hạn chế. Tùy cluster và phiên bản, cần xác minh node labels, eligible domains, **minDomains** nếu sử dụng và hành vi khi một zone không có node phù hợp.

### Pod anti-affinity

Pod anti-affinity có thể yêu cầu không đặt hai Pod cùng nhãn trên cùng hostname hoặc zone. Dạng required tạo ràng buộc cứng; dạng preferred chỉ là ưu tiên. Anti-affinity hữu ích khi cần tránh đặt replica cạnh nhau nhưng có thể làm giảm khả năng schedule trong cluster nhỏ.

Không nên bật đồng thời nhiều ràng buộc cứng mà không tính số node/zone, taint, resource requests và capacity khi một miền bị mất. Một cấu hình phân tán lý tưởng nhưng khiến Pod thay thế không thể schedule sẽ không đạt mục tiêu phục hồi.

## 10. Kiểm tra khả năng chịu lỗi bằng kịch bản cụ thể

Đánh giá thiết kế bằng cách đặt câu hỏi “điều gì xảy ra nếu…?” và xác định kết quả mong đợi.

| Kịch bản | Tác động cần quan sát | Tiêu chí phục hồi |
|---|---|---|
| Một Pod bị xóa | ReplicaSet/Deployment tạo Pod mới | Số replica và endpoint trở lại mục tiêu |
| Một node mất kết nối | Pod trên node bị ảnh hưởng, workload thay thế được schedule | Dịch vụ còn endpoint khỏe và đạt SLO |
| Một zone không khả dụng | Mất node, network và có thể cả storage trong zone | Traffic chuyển sang zone còn lại, dependency vẫn hoạt động |
| Một network path lỗi | Một số hoặc toàn bộ client mất kết nối | Có route/instance dự phòng và error rate trở lại bình thường |
| Một storage backend lỗi | Nhiều PVC có thể mất truy cập | Failover hoặc restore đạt RPO/RTO |
| DNS lỗi | Client không phân giải được Service/dependency | Resolver dự phòng và cache hoạt động theo thiết kế |
| Cấu hình hoặc image lỗi | Nhiều replica cùng lỗi sau rollout | Canary phát hiện, rollback hoàn tất |

### Đo kết quả chứ không chỉ kiểm tra Pod

Trong mỗi bài kiểm thử, ghi lại:

- Thời gian phát hiện sự cố.
- Thời gian bắt đầu failover hoặc tạo Pod thay thế.
- Thời gian endpoint cập nhật.
- Số request lỗi và mức tăng latency.
- Số replica còn phục vụ trong suốt sự cố.
- RPO/RTO nếu dữ liệu bị ảnh hưởng.
- Thời điểm dịch vụ trở lại và duy trì SLO.

Một Pod mới ở trạng thái Ready không chứng minh ứng dụng đã phục hồi nếu database chưa failover hoặc client vẫn không truy cập được. Cần kiểm tra request từ góc nhìn người dùng hoặc một synthetic client đại diện.

## 11. Quan sát dấu hiệu lỗi tương quan

Các dấu hiệu sau có thể cho thấy nhiều bản sao đang chịu cùng một nguyên nhân:

- Nhiều Pod ở các node khác nhau cùng chuyển NotReady trong một khoảng thời gian.
- Error rate tăng đồng thời ở nhiều replica hoặc nhiều dịch vụ.
- Nhiều PVC cùng có lỗi attach/mount hoặc latency tăng.
- DNS lookup, kết nối database hoặc egress lỗi trên nhiều zone.
- Nhiều node cùng báo NetworkUnavailable, DiskPressure hoặc mất heartbeat.
- Một bản phát hành hoặc thay đổi policy làm lỗi xuất hiện đồng loạt.
- Tất cả replica Ready nhưng request lỗi ở cùng một dependency.

Nên gắn metric/log/trace với các nhãn như zone, node, workload version, endpoint và dependency. Khi sự cố xảy ra, có thể so sánh theo topology để xác định phạm vi ảnh hưởng. Tránh chỉ xem số liệu tổng toàn cluster vì nó có thể che khuất một zone hoặc một nhóm node đang lỗi.

Một số lệnh kiểm tra Kubernetes:

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -l app=catalog -o wide
kubectl get pods -l app=catalog -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,READY:.status.containerStatuses[*].ready
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o yaml
kubectl get pvc -A
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe node <node-name>
~~~

Các lệnh này giúp xem phân bố và trạng thái resource. Để xác minh network, storage backend và database replication, cần thêm metric/log của CNI, CSI, cloud provider và ứng dụng.

## 12. Những hiểu lầm thường gặp

**Ba replica nghĩa là chịu được hai lỗi.** Chỉ đúng trong một số mô hình độc lập và khi ứng dụng có thể tiếp tục với một replica. Nếu cả ba cùng node hoặc cùng zone, một lỗi chung có thể làm mất cả ba.

**Ba node nghĩa là ba failure domain.** Các node có thể cùng rack, switch, nguồn điện hoặc zone. Cần xác minh topology thực tế từ hạ tầng.

**Ba zone nghĩa là ứng dụng chịu được mất một zone.** Chỉ khi network, storage, database, load balancer, identity và capacity cũng hỗ trợ kịch bản đó.

**Pod anti-affinity giải quyết mọi lỗi tương quan.** Nó chỉ điều khiển vị trí Pod theo topology key; không tạo redundancy cho network, storage, DNS hay dependency.

**PVC khác nhau nghĩa là storage độc lập.** Nhiều PV/PVC có thể cùng nằm trên một backend hoặc pool.

**Replication là backup.** Replication có thể truyền cả dữ liệu sai hoặc thao tác xóa; backup cần điểm khôi phục theo thời gian và bản sao độc lập.

**PDB ngăn mọi Pod bị mất cùng lúc.** PDB chủ yếu điều tiết voluntary disruption qua Eviction API; không ngăn node crash, zone outage hoặc lỗi ngoài ý muốn.

**Pod Ready nghĩa là dịch vụ sẵn sàng toàn diện.** Readiness là tín hiệu của Pod; dịch vụ còn phụ thuộc đường mạng, gateway, dependency và hành vi nghiệp vụ.

## 13. Checklist đánh giá lỗi tương quan

| Lớp | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Pod/node | Replica có nằm trên các node khác nhau không? | Pod placement, hostname labels |
| Zone/rack | Node có thực sự thuộc các failure domain độc lập không? | Zone/rack topology từ hạ tầng |
| Capacity | Khi mất một node/zone, phần còn lại có đủ tài nguyên không? | Allocatable, requests, headroom |
| Network | Có router, firewall, NAT, DNS hoặc gateway đơn lẻ không? | Network topology, route, metrics, failover test |
| Storage | PVC có cùng backend/pool hoặc cùng zone không? | StorageClass, PV topology, CSI/backend architecture |
| Database | Có quorum, replication và failover không? | Replication lag, leader state, failover test |
| Config/image | Một thay đổi có thể làm mọi replica lỗi cùng lúc không? | Release strategy, version/digest, config history |
| Identity | Credential, certificate hoặc secret có phải điểm dùng chung không? | Rotation policy, expiry, identity architecture |
| Traffic entry | Load balancer/gateway có redundancy theo zone không? | Backend health, listener and failover checks |
| Recovery | Có thể phục hồi trong SLO/RTO không? | Drill results, error budget, recovery timeline |

Checklist cần được áp dụng cho từng dịch vụ quan trọng. Không phải mọi ứng dụng đều cần multi-region; mức độ dự phòng phải phù hợp với tác động kinh doanh, SLO, RPO/RTO và chi phí.

## 14. Nguyên tắc vận hành

- **Xác định failure domain thật:** node, rack, zone, region, network, storage và control plane có thể có miền lỗi khác nhau.
- **Phân tán replica theo topology:** dùng topology spread constraints hoặc anti-affinity ở cấp node/zone phù hợp.
- **Tính capacity khi mất một miền:** các zone còn lại phải đủ tài nguyên để nhận workload cần thiết.
- **Loại bỏ dependency đơn lẻ:** xem xét DNS, gateway, firewall, NAT, database, storage và identity.
- **Thiết kế storage theo dữ liệu:** phân biệt volume, replication, snapshot và backup; kiểm tra zone affinity và RPO/RTO.
- **Kiểm soát thay đổi chung:** canary, rollout có giới hạn, version hóa cấu hình và có rollback.
- **Quan sát theo topology:** phân tích lỗi theo node, zone, backend và dependency thay vì chỉ xem metric tổng.
- **Diễn tập failure domain:** thử mất node, network path, zone hoặc storage theo kế hoạch và đo thời gian phục hồi.

Nhiều replica chỉ tăng availability khi các bản sao có đủ mức độc lập trước nguyên nhân gây lỗi. Đánh giá lỗi tương quan đòi hỏi nhìn xuyên qua Pod đến node, zone, network, storage, dependency và cấu hình dùng chung. Khi phân tán đúng failure domain, giữ đủ capacity và kiểm thử failover thực tế, người vận hành mới có bằng chứng rằng cluster có thể tiếp tục phục vụ khi một phần hạ tầng gặp sự cố.
