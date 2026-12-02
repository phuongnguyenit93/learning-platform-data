# Phân bố bản sao qua các miền lỗi độc lập

Tăng số replica chỉ cải thiện tính sẵn sàng khi các bản sao không cùng phụ thuộc vào một điểm có thể hỏng đồng thời. Nếu ba Pod của một ứng dụng đều chạy trên cùng node, một lần node mất kết nối có thể làm cả ba Pod ngừng phục vụ. Nếu các Pod nằm trên những node khác nhau nhưng cùng một availability zone, sự cố toàn zone vẫn có thể loại bỏ toàn bộ bản sao. Vì vậy, cần phân bố workload qua các **miền lỗi độc lập** (failure domains) phù hợp với loại sự cố mà hệ thống cần chịu được.

Trong Kubernetes, scheduler có thể phân bố Pod theo node, zone, region hoặc nhãn topology do nền tảng cung cấp. Hai cơ chế thường dùng là **topology spread constraints** để cân bằng số Pod giữa các miền và **pod anti-affinity** để tránh đặt các Pod phù hợp trong cùng một miền. Những cơ chế này kiểm soát vị trí workload; chúng không tự sao chép dữ liệu, tạo thêm capacity hay bảo đảm mọi dependency đều độc lập.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách chọn miền lỗi, đặt ràng buộc scheduling, tính năng lực còn lại khi mất một miền, và xác minh các replica thực sự được phân bố như thiết kế.

## 1. Miền lỗi là gì?

Miền lỗi là một nhóm tài nguyên có thể cùng bị ảnh hưởng bởi một nguyên nhân hoặc sự kiện. Mục tiêu của việc phân bố replica là giảm khả năng một sự cố đơn lẻ làm mất tất cả bản sao cùng lúc.

Các miền lỗi thường gặp:

| Miền lỗi | Ví dụ sự cố | Mục tiêu phân bố |
|---|---|---|
| Container | Process crash, runtime lỗi | Nhiều Pod/container instance |
| Node | Máy chủ, kernel, kubelet hoặc NIC hỏng | Các Pod trên những node khác nhau |
| Rack hoặc nhóm phần cứng | Mất nguồn, switch hoặc rack network | Các node ở rack khác nhau |
| Availability zone | Mất điện, mạng hoặc storage trong một zone | Các replica ở nhiều zone |
| Region | Sự cố diện rộng, mất kết nối liên vùng | Các replica hoặc hệ thống dự phòng ở nhiều region |
| Nhà cung cấp/dịch vụ phụ thuộc | Cloud API, DNS, database hoặc control plane gặp sự cố | Các dependency có phương án độc lập hoặc dự phòng riêng |

Kubernetes scheduler chỉ có thể sử dụng thông tin topology mà cluster công bố. Nó không tự biết hai node dùng chung một rack, UPS hoặc switch nếu các thông tin đó không được biểu diễn bằng label hoặc policy. Các label chuẩn thường gặp:

- **topology.kubernetes.io/region:** region của node.
- **topology.kubernetes.io/zone:** zone của node.
- **kubernetes.io/hostname:** định danh hostname của node.
- Label tùy chỉnh như **topology.example.com/rack:** rack hoặc miền lỗi do nền tảng tự định nghĩa.

Các label phải được gán nhất quán. Nếu một node thiếu label zone, hoặc hai zone thực tế bị gán cùng một giá trị, scheduler có thể đưa ra quyết định khác với ý định thiết kế.

~~~mermaid
flowchart TD
    R["Region"] --> Z1["Zone A"]
    R --> Z2["Zone B"]
    R --> Z3["Zone C"]
    Z1 --> N1["Node A1"]
    Z1 --> N2["Node A2"]
    Z2 --> N3["Node B1"]
    Z2 --> N4["Node B2"]
    Z3 --> N5["Node C1"]
    Z3 --> N6["Node C2"]
    N1 --> P1["Replica 1"]
    N3 --> P2["Replica 2"]
    N5 --> P3["Replica 3"]
~~~

Sơ đồ thể hiện ba replica ở ba zone khác nhau. Nếu một node hỏng, hai replica còn lại vẫn có thể phục vụ. Nếu cả Zone B mất, replica ở Zone A và Zone C vẫn còn, với điều kiện các thành phần còn lại đủ năng lực và độc lập với sự cố đó.

## 2. Vì sao đặt replica ở nhiều node chưa đủ?

Phân bố theo hostname giúp tránh việc mọi replica cùng nằm trên một node. Tuy nhiên, nhiều node có thể vẫn cùng thuộc một zone, rack hoặc miền nguồn điện. Khi đó chúng có thể cùng chịu ảnh hưởng của một sự cố lớn hơn.

Ví dụ cluster có sáu node, mỗi zone có hai node. Ba replica được scheduler đặt lần lượt trên ba node khác nhau nhưng cả ba node đều nằm trong Zone A. Node-level spread đã đạt, nhưng zone-level resilience chưa đạt.

| Cách đặt ba replica | Sự cố node | Sự cố zone |
|---|---|---|
| Cùng một node | Có thể mất cả ba | Có thể mất cả ba |
| Ba node trong cùng một zone | Có thể mất một hoặc nhiều Pod tùy node | Có thể mất cả ba |
| Ba node ở hai zone | Giảm rủi ro node; vẫn có thể mất hai replica nếu zone chứa chúng gặp sự cố | Có thể còn ít nhất một replica nếu zone còn lại hoạt động |
| Ba node ở ba zone độc lập | Giảm rủi ro node | Có thể còn hai replica khi một zone mất |

Không phải lúc nào ba zone cũng khả dụng hoặc cần thiết. Thiết kế phải dựa trên mục tiêu availability, chi phí liên vùng, latency và capacity. Với dịch vụ nội bộ ít quan trọng, phân bố qua node có thể đủ. Với API quan trọng, database hoặc control workload phục vụ nhiều người dùng, phân bố qua zone thường đáng cân nhắc.

## 3. Topology spread constraints: cân bằng số Pod giữa các miền

Topology spread constraints cho scheduler biết cần cân bằng Pod giữa các topology domain. Mỗi constraint xác định:

- **maxSkew:** độ lệch tối đa cho phép giữa domain có nhiều Pod và domain có ít Pod theo selector.
- **topologyKey:** label của node dùng để chia domain, ví dụ zone hoặc hostname.
- **whenUnsatisfiable:** hành vi khi không thể đáp ứng mức phân bố.
- **labelSelector:** nhóm Pod được đếm khi tính độ lệch.

Hai giá trị quan trọng của **whenUnsatisfiable**:

- **DoNotSchedule:** ràng buộc cứng. Nếu đặt Pod mới làm độ lệch vượt maxSkew, scheduler không đặt Pod vào node đó; Pod có thể ở Pending.
- **ScheduleAnyway:** ràng buộc mềm. Scheduler vẫn có thể đặt Pod nhưng ưu tiên node giúp cải thiện phân bố.

### 3.1. Ví dụ phân bố theo zone và node

Deployment dưới đây có ba replica và đặt hai ràng buộc: cân bằng theo zone và cân bằng theo hostname.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: orders-api
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: api
          image: example/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
~~~

Với constraint theo zone, scheduler cố gắng giữ chênh lệch số Pod giữa các zone đủ điều kiện không quá 1. Constraint hostname là mềm: nếu có node phù hợp, scheduler ưu tiên tránh dồn Pod vào cùng node, nhưng vẫn có thể đặt Pod khi không thể cân bằng hoàn hảo.

Giả sử có ba zone A, B, C và ba replica. Kết quả lý tưởng là một Pod mỗi zone. Khi tăng lên bốn replica, phân bố hợp lệ có thể là 2/1/1. Mục tiêu của maxSkew là cân bằng tương đối giữa các domain, không phải bắt buộc mọi domain luôn có đúng cùng số Pod.

### 3.2. labelSelector phải khớp với workload

Scheduler đếm Pod dựa trên selector. Nếu selector không khớp label trong Pod template, constraint có thể không tính đúng các replica của workload. Nếu selector quá rộng, Pod của ứng dụng khác có thể bị tính vào cùng nhóm và làm lệch quyết định.

Trong ví dụ, Pod template có label **app: orders-api**, và cả hai constraint dùng cùng selector. Khi thay đổi label ứng dụng hoặc triển khai nhiều phiên bản song song, cần xem xét selector có đang đếm đúng nhóm Pod cần phân bố hay không.

### 3.3. minDomains khi cần tối thiểu số miền lỗi

Trên các phiên bản Kubernetes hỗ trợ, trường **minDomains** có thể yêu cầu scheduler chỉ xem việc phân bố là đủ khi có tối thiểu một số topology domain. Trường này chỉ dùng cùng **DoNotSchedule**. Nếu số domain đủ điều kiện ít hơn minDomains, global minimum được tính là 0 cho việc đánh giá maxSkew.

Ví dụ, nếu mục tiêu là phân bố qua ít nhất ba zone, có thể dùng minDomains: 3 cùng DoNotSchedule. Khi cluster chỉ còn hai zone đủ điều kiện, scheduler có thể giữ Pod mới ở Pending thay vì dồn thêm replica vào hai zone còn lại. Đây là lựa chọn chính sách: bảo vệ yêu cầu phân bố tối thiểu có thể làm giảm khả năng đặt Pod trong sự cố.

Chỉ dùng minDomains khi phiên bản cluster hỗ trợ và đội vận hành hiểu hành vi khi zone bị mất hoặc node bị đánh dấu không khả dụng. Nếu ưu tiên duy trì số replica trong điều kiện suy giảm, có thể không đặt minDomains và cho phép phân bố lại trên các domain còn hoạt động.

## 4. Pod anti-affinity: tránh đặt các Pod gần nhau

Pod anti-affinity diễn đạt quy tắc không muốn hoặc không cho phép các Pod có label nhất định cùng nằm trong một topology domain.

Có hai mức:

- **requiredDuringSchedulingIgnoredDuringExecution:** quy tắc cứng khi scheduling. Pod không được đặt vào domain đã có Pod khớp selector.
- **preferredDuringSchedulingIgnoredDuringExecution:** quy tắc mềm. Scheduler ưu tiên vị trí không vi phạm nhưng vẫn có thể đặt Pod nếu không còn lựa chọn tốt hơn.

Ví dụ anti-affinity cứng theo hostname:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: orders-api
        topologyKey: kubernetes.io/hostname
~~~

Với quy tắc này, hai Pod khớp label **app: orders-api** không được đặt trên cùng hostname. Nếu workload có năm replica nhưng chỉ có bốn node đủ điều kiện, ít nhất một Pod sẽ Pending cho đến khi có node khác hoặc điều kiện thay đổi.

Nếu topologyKey là **topology.kubernetes.io/zone**, các Pod khớp selector không thể cùng nằm trong một zone. Với ba replica và chỉ hai zone, replica thứ ba không có domain hợp lệ. Đây là ràng buộc rất chặt và có thể làm workload thiếu replica khi cluster suy giảm.

### 4.1. Anti-affinity khác topology spread

| Tiêu chí | Topology spread constraints | Pod anti-affinity |
|---|---|---|
| Mục tiêu | Cân bằng số Pod giữa các domain. | Tránh đặt Pod khớp selector trong cùng domain. |
| Diễn đạt | Cho phép nhiều Pod trong một domain nhưng giới hạn độ lệch. | Có thể cấm hoàn toàn việc cùng domain nếu dùng required. |
| Khi replica nhiều hơn số domain | Có thể tiếp tục đặt theo maxSkew. | Required anti-affinity theo domain có thể khiến Pod dư Pending. |
| Mức mềm/cứng | DoNotSchedule hoặc ScheduleAnyway. | Required hoặc preferred. |
| Phù hợp | Cân bằng theo zone, node hoặc rack. | Cô lập replica hoặc tránh cùng node/zone theo yêu cầu nghiêm ngặt. |

Với phần lớn workload cần cân bằng, topology spread constraints thường diễn đạt ý định rõ hơn. Anti-affinity phù hợp khi thực sự cần cấm hai replica cùng một miền, ví dụ một workload yêu cầu một member trên mỗi node.

Có thể kết hợp hai cơ chế, nhưng cần tránh các ràng buộc cứng chồng lấn khiến Pod không còn vị trí hợp lệ.

## 5. Chọn miền lỗi theo mục tiêu availability

Không phải mọi workload đều cần phân bố đến cùng một cấp độ. Hãy chọn miền lỗi dựa trên sự cố cần chịu được.

| Mục tiêu | Ràng buộc thường cân nhắc | Câu hỏi cần trả lời |
|---|---|---|
| Chịu lỗi một container | Restart policy, probe và nhiều Pod replica | Ứng dụng có tự phục hồi khi một tiến trình lỗi không? |
| Chịu lỗi một node | Spread/anti-affinity theo hostname | Nếu node mất, các replica khác có đủ capacity không? |
| Chịu lỗi một zone | Spread theo topology.kubernetes.io/zone | Còn đủ replica và storage/network khi một zone mất không? |
| Chịu lỗi một rack | Label rack do nền tảng cung cấp | Các node có thực sự độc lập về nguồn điện và network không? |
| Chịu lỗi một region | Kiến trúc multi-region và replication riêng | DNS, traffic routing, database và control plane có failover được không? |

Scheduler thông thường lập lịch Pod trong một cluster. Phân bố qua nhiều region thường cần nhiều cluster, hệ thống quản lý fleet, global load balancer hoặc kiến trúc multi-cluster. Không nên giả định chỉ cần thêm topology spread constraint là có thể triển khai một workload xuyên region.

Một số dịch vụ có thể đặt replica ứng dụng ở nhiều zone nhưng vẫn phụ thuộc vào một database duy nhất trong một zone. Khi zone đó mất, các API Pod còn lại vẫn chạy nhưng không thể xử lý nghiệp vụ. Availability cần đánh giá toàn bộ dependency chain, không chỉ vị trí Pod.

## 6. Tính năng lực khi mất một miền lỗi

Phân bố replica chỉ hữu ích nếu các miền còn lại đủ tài nguyên để tiếp tục phục vụ. Capacity planning cần kiểm tra cả trạng thái bình thường và trạng thái suy giảm.

Ví dụ cluster có ba zone, mỗi zone có hai node. Mỗi node có 8 CPU allocatable và 32Gi memory allocatable. Tổng năng lực danh nghĩa là:

| Phạm vi | CPU allocatable | Memory allocatable |
|---|---:|---:|
| Mỗi zone (2 node) | 16 CPU | 64Gi |
| Ba zone | 48 CPU | 192Gi |
| Còn lại khi mất một zone | 32 CPU | 128Gi |

Nếu tổng request của workload trên cluster là 30 CPU và 110Gi memory, workload có thể vừa khi cả ba zone hoạt động nhưng không thể được đặt lại đầy đủ khi mất một zone vì phần còn lại chỉ có 32 CPU và 128Gi trước khi tính workload nền, DaemonSet và headroom.

Cần tính:

- Tổng requests của workload ở số replica tối đa.
- DaemonSet và hệ thống chạy trên từng node.
- maxSurge trong quá trình rollout.
- HPA maxReplicas.
- Workload khác có thể được reschedule sau node/zone failure.
- CPU/memory/ephemeral storage và extended resources.
- Quota namespace và giới hạn node pool.
- Headroom cần thiết để chịu burst và quá trình phục hồi.

### 6.1. N+1 và khả năng chịu mất zone

N+1 nghĩa là hệ thống có đủ năng lực để tiếp tục hoạt động sau khi mất một thành phần hoặc miền được xác định. Với cluster ba zone, cần tính lại capacity trên hai zone còn lại, không lấy tổng capacity ban đầu làm căn cứ.

Ví dụ ba replica API được phân bố một Pod mỗi zone. Khi một zone mất, hai Pod còn lại có thể tiếp tục phục vụ. Nhưng nếu mỗi Pod chỉ đủ xử lý một phần ba tải bình thường, hệ thống sẽ quá tải dù còn replica Ready. Cần chọn request, limit, autoscaling và số replica sao cho năng lực còn lại đáp ứng được tải quan trọng sau sự cố.

Autoscaler có thể thêm node vào zone còn hoạt động nếu node pool và quota cho phép. Tuy nhiên, việc tạo node mới mất thời gian và không giải quyết được mọi loại ràng buộc. Workload cần có đủ capacity dự phòng cho thời gian autoscaler phản ứng.

## 7. Availability không chỉ phụ thuộc số replica

Một dịch vụ thường có nhiều lớp:

- Replica ứng dụng.
- Service và network dataplane.
- DNS và ingress/load balancer.
- Database hoặc storage.
- Message broker và cache.
- Identity provider và secret manager.
- Node, zone, region và control plane.

Nếu một thành phần dùng chung là điểm lỗi đơn, nhiều replica ứng dụng không loại bỏ được rủi ro đó. Ví dụ, năm Pod API ở ba zone vẫn có thể ngừng phục vụ nếu tất cả chỉ gọi một database primary không có failover.

Một mô hình xác suất đơn giản có thể giúp hiểu lợi ích của độc lập lỗi. Nếu mỗi domain có xác suất hỏng p trong một khoảng thời gian và các sự cố thật sự độc lập, xác suất tất cả ba domain cùng hỏng trong khoảng đó là p³. Nhưng trong thực tế, lỗi có thể tương quan do chung control plane, network backbone, storage backend, cấu hình hoặc nhà cung cấp. Không dùng công thức này làm dự báo availability nếu chưa xác minh giả định độc lập.

Để giảm lỗi tương quan:

- Phân bố replica qua các zone và node pool độc lập khi có thể.
- Tránh dùng cùng một node pool bị giới hạn bởi một loại phần cứng duy nhất.
- Kiểm tra dependency có multi-zone hoặc failover thực sự.
- Đặt monitoring và alerting ngoài miền lỗi đang được giám sát khi có thể.
- Kiểm thử sự cố node/zone trong môi trường phù hợp.
- Có runbook và quyền vận hành để chuyển traffic hoặc phục hồi dependency.

## 8. Readiness, Service và phân bố traffic

Topology spread quyết định vị trí Pod khi scheduler đặt workload. Readiness quyết định Pod có được xem là sẵn sàng nhận traffic hay không. Service và dataplane phân phối kết nối đến endpoint phù hợp theo implementation.

Một workload có thể được phân bố đúng một Pod mỗi zone nhưng chỉ một Pod Ready. Khi đó traffic thực tế không được phân bố đều giữa ba zone. Ngược lại, ba Pod Ready có thể đều nằm trong một zone nếu không có constraint hoặc constraint không áp dụng như mong đợi.

Kiểm tra cả hai khía cạnh:

1. Pod có được đặt ở các domain mong muốn không?
2. Endpoint Ready có phân bố tương ứng và có phục vụ traffic không?

Service ClusterIP thường cân bằng ở mức kết nối/flow tùy dataplane, không đảm bảo mỗi request được chia đều theo zone. Nếu cần điều hướng traffic theo topology hoặc ưu tiên endpoint gần client, cần xem cơ chế traffic distribution/topology-aware routing của phiên bản cluster và network implementation. Đừng giả định topology spread tự cấu hình cách Service định tuyến traffic.

## 9. PodDisruptionBudget bảo vệ gián đoạn tự nguyện

PodDisruptionBudget (PDB) đặt giới hạn số Pod có thể bị gián đoạn cùng lúc thông qua các thao tác eviction tự nguyện. Ví dụ:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

Với ba replica, minAvailable: 2 yêu cầu ít nhất hai Pod phù hợp còn available trong quá trình disruption được PDB bảo vệ. Khi drain node, Eviction API có thể từ chối hoặc trì hoãn eviction nếu làm số Pod available thấp hơn ngưỡng.

PDB không:

- Đặt Pod ở các zone khác nhau.
- Tạo thêm replica hoặc node.
- Ngăn node hỏng đột ngột hoặc zone mất điện.
- Ngăn liveness probe restart container.
- Bảo vệ mọi thao tác xóa Pod trực tiếp bằng DELETE.
- Thay thế chiến lược rolling update của Deployment.

Deployment rollout được điều khiển bởi maxSurge và maxUnavailable của rolling update. Deployment và StatefulSet controller không dùng PDB để điều tiết các Pod bị thay trong chính rollout của chúng; PDB chủ yếu bảo vệ eviction tự nguyện qua Eviction API, chẳng hạn thao tác drain node. Vì vậy, PDB không thay thế hai tham số rollout. Cần thiết kế topology spread, replica count, PDB và rollout strategy cùng nhau để bảo trì không làm mất quá nhiều năng lực phục vụ.

## 10. Stateful workload: Pod ở nhiều zone chưa chắc storage cũng sẵn sàng

Với workload stateless, Pod mới có thể được tạo trên node khác và nạp lại trạng thái từ dịch vụ bên ngoài. Với StatefulSet, mỗi Pod có thể gắn PVC riêng. Storage backend có thể bị giới hạn theo zone hoặc node.

Ví dụ, PVC được provision trong Zone A và PV có node affinity tới Zone A. Nếu Zone A mất, Pod StatefulSet tương ứng có thể không mount được volume ở Zone B. Topology spread không thể di chuyển block volume sang zone khác nếu storage backend không hỗ trợ.

Cần đánh giá:

- StorageClass có provision volume theo zone nào?
- volumeBindingMode có dùng WaitForFirstConsumer không?
- PV có topology/node affinity ra sao?
- CSI driver có hỗ trợ multi-zone attach hoặc volume replication không?
- Database có replica dữ liệu ở zone khác không?
- Failover có thể promote member còn dữ liệu đầy đủ không?
- Snapshot/backup có nằm ngoài miền lỗi không?

Một database cluster có ba Pod ở ba zone và PVC riêng có thể đạt phân bố workload tốt, nhưng dữ liệu chỉ được bảo vệ nếu database replication hoặc storage replication được cấu hình và kiểm chứng. Kubernetes không sao chép dữ liệu giữa các PVC chỉ vì Pod nằm ở các zone khác nhau.

Với database có primary/replica, cần kết hợp topology placement với quorum, replication lag, fencing và failover. Không đặt mọi member có quyền bầu leader trong cùng một zone nếu mục tiêu là chịu lỗi zone; đồng thời cần bảo đảm quorum vẫn tồn tại khi một zone mất.

## 11. Rollout, scale và sự cố có thể làm thay đổi phân bố

Phân bố Pod không phải trạng thái cố định. Số replica, node capacity và topology domain có thể thay đổi khi:

- Deployment rollout tạo Pod mới.
- HPA tăng hoặc giảm replica.
- Node bị drain hoặc cordon.
- Node hoặc zone mất khả năng scheduling.
- Cluster Autoscaler thêm hoặc xóa node.
- Pod bị eviction do node pressure.
- Node label hoặc taint thay đổi.

Topology spread constraints được áp dụng khi Pod được lập lịch. Chúng không tự di chuyển các Pod đang chạy chỉ vì phân bố hiện tại trở nên lệch. Nếu một node mới được thêm vào hoặc label thay đổi, các Pod hiện hữu không tự động được xếp lại chỉ để cân bằng. Muốn tái cân bằng có thể cần rollout hoặc thao tác có kiểm soát; cần đánh giá disruption trước khi thực hiện.

Với DoNotSchedule, Pod mới có thể Pending khi không có domain đủ điều kiện. Với ScheduleAnyway, scheduler ưu tiên cải thiện phân bố nhưng có thể chọn node khiến skew lớn hơn nếu các ràng buộc khác và scoring dẫn đến lựa chọn đó. Khi cluster suy giảm, phải kiểm tra events thay vì giả định scheduler sẽ tự tạo capacity.

## 12. Xác minh phân bố thực tế trên cluster

Sau khi triển khai, cần kiểm tra Pod và node labels để biết phân bố có đạt mục tiêu không.

~~~bash
# Xem Pod và node đang chạy
kubectl get pods -n production -l app=orders-api -o wide

# Xem node cùng zone và region
kubectl get nodes \
  -L topology.kubernetes.io/region,topology.kubernetes.io/zone

# Xem constraint trong Pod template
kubectl get deployment orders-api -n production -o yaml

# Xem lý do Pod chưa được lập lịch
kubectl describe pod <pending-pod> -n production

# Xem events scheduling gần nhất
kubectl get events -n production --sort-by=.lastTimestamp

# Kiểm tra số Pod Ready và rollout
kubectl get deployment orders-api -n production
kubectl rollout status deployment/orders-api -n production

# Kiểm tra PDB
kubectl get pdb -n production
kubectl describe pdb orders-api-pdb -n production
~~~

Khi đọc kết quả:

- Lấy nodeName của từng Pod từ **kubectl get pods -o wide**.
- Đối chiếu nodeName với label zone/region từ **kubectl get nodes**.
- Đếm số Pod theo từng domain; không chỉ nhìn tên Pod hoặc thứ tự hiển thị.
- Kiểm tra Pod Ready, không chỉ Pod phase Running.
- Đọc events nếu Pod Pending do topology spread, anti-affinity, taint hoặc thiếu tài nguyên.
- Kiểm tra EndpointSlice nếu cần xác nhận backend thực sự được Service dùng.

Một Pod có thể Pending vì topology constraint quá chặt dù cluster còn CPU và memory. Thông báo FailedScheduling thường cho biết domain nào hoặc bao nhiêu node không đáp ứng. Khi điều tra, kiểm tra cả label của node và selector của Pod.

## 13. Tình huống thực tế: mất một zone

Một API có sáu replica, được phân bố đều qua ba zone, hai Pod mỗi zone. Deployment có readiness probe và Service chọn các Pod Ready. PDB đặt minAvailable: 4.

Khi Zone B mất:

1. Hai Pod trong Zone B không còn phục vụ.
2. EndpointSlice cập nhật trạng thái endpoint theo Pod readiness và node conditions.
3. Bốn Pod ở Zone A và C tiếp tục nhận traffic nếu vẫn Ready.
4. PDB không ngăn sự cố zone; nó chỉ ảnh hưởng các eviction tự nguyện.
5. Deployment/ReplicaSet vẫn muốn duy trì sáu replica, nhưng Pod thay thế cần được lập lịch ở các zone còn hoạt động.
6. Nếu hard topology constraint hoặc minDomains yêu cầu đủ ba zone, Pod mới có thể Pending.
7. Nếu capacity ở Zone A và C đủ và constraint cho phép phân bố trên domain còn lại, Pod mới có thể được đặt để khôi phục replica count.
8. Nếu database hoặc storage chỉ có ở Zone B, API có thể vẫn không hoạt động dù Pod ở hai zone còn lại Ready.

Sau sự cố, đội vận hành cần xác định mục tiêu ưu tiên: giữ phân bố ba zone nghiêm ngặt hay duy trì đủ replica trong hai zone còn sống. Hai mục tiêu có thể xung đột. Constraint, minDomains, anti-affinity và capacity phải phản ánh quyết định đã được thống nhất trước sự cố.

## 14. Checklist thiết kế và vận hành

Trước khi triển khai workload quan trọng, hãy kiểm tra:

- [ ] Xác định sự cố cần chịu được: node, rack, zone hay region.
- [ ] Xác minh node labels phản ánh đúng các miền lỗi vật lý.
- [ ] Chọn số replica phù hợp với số domain và mục tiêu availability.
- [ ] Dùng topology spread constraints để cân bằng theo zone và hostname.
- [ ] Chỉ dùng required anti-affinity khi thực sự muốn cấm cùng domain.
- [ ] Chọn DoNotSchedule hay ScheduleAnyway dựa trên ưu tiên giữa placement và khả năng schedule.
- [ ] Xem xét minDomains và hành vi mong muốn khi một zone mất.
- [ ] Tính capacity còn lại khi mất một domain, bao gồm HPA maxReplicas và rollout maxSurge.
- [ ] Kiểm tra PDB, maxUnavailable và maxSurge như các cơ chế bổ sung.
- [ ] Kiểm tra database, PVC, CSI và storage topology độc lập với Pod placement.
- [ ] Xác nhận readiness và EndpointSlice phản ánh đúng endpoint phục vụ.
- [ ] Thử nghiệm node/zone failure trong môi trường được kiểm soát.
- [ ] Lưu runbook phục hồi và tiêu chí xác nhận dịch vụ đã hoạt động trở lại.

## 15. Những hiểu lầm thường gặp

- **“Ba replica đồng nghĩa chịu được mọi lỗi.”** Nếu cả ba ở cùng node hoặc zone, một sự cố chung vẫn có thể làm mất toàn bộ replica.
- **“Đặt trên ba node là đủ.”** Ba node có thể cùng nằm trong một rack hoặc zone.
- **“Topology spread tự di chuyển Pod cũ khi phân bố lệch.”** Constraint ảnh hưởng đến quyết định scheduling; Pod đang chạy không tự bị di chuyển chỉ để cân bằng.
- **“DoNotSchedule luôn tốt hơn ScheduleAnyway.”** Ràng buộc cứng bảo vệ placement nhưng có thể khiến Pod Pending khi cluster suy giảm.
- **“Anti-affinity và topology spread giống nhau.”** Spread cân bằng số lượng; anti-affinity có thể cấm Pod cùng selector ở chung domain.
- **“PDB ngăn Pod mất khi zone hỏng.”** PDB bảo vệ một số voluntary disruption, không ngăn sự cố hạ tầng bất ngờ.
- **“Pod phân bố nhiều zone nghĩa là dữ liệu cũng nhiều zone.”** Storage và database replication cần được thiết kế riêng.
- **“Service tự cân bằng traffic đều theo zone.”** Placement và traffic routing là hai lớp khác nhau; cần xác minh dataplane và chính sách traffic.
- **“Mất một zone thì scheduler luôn đặt lại được Pod.”** Capacity, topology constraint, quota, storage affinity và node pool có thể làm Pod Pending.
- **“Có ba zone nghĩa là ba miền lỗi độc lập hoàn toàn.”** Các zone vẫn có thể chia sẻ control plane, network, identity, DNS hoặc dịch vụ nền tảng.

## 16. Câu hỏi tự kiểm tra

1. Failure domain là gì và vì sao ba Pod trên ba node cùng zone vẫn có thể mất đồng thời?
2. Những label topology nào thường dùng để phân bố theo region, zone và hostname?
3. maxSkew và whenUnsatisfiable điều khiển quyết định scheduling như thế nào?
4. Khi nào nên dùng DoNotSchedule và khi nào ScheduleAnyway phù hợp hơn?
5. Topology spread constraints khác pod anti-affinity ở mục tiêu và hành vi khi replica nhiều hơn số domain như thế nào?
6. minDomains ảnh hưởng ra sao khi một zone không còn đủ điều kiện scheduling?
7. Vì sao cần tính capacity trên các zone còn lại trước khi tuyên bố hệ thống chịu được mất một zone?
8. PDB bảo vệ loại gián đoạn nào và không bảo vệ loại nào?
9. Vì sao PVC theo zone có thể khiến StatefulSet không khởi động lại được ở zone khác?
10. Cần kiểm tra những dữ liệu nào để chứng minh Pod thực sự phân bố đúng và endpoint vẫn phục vụ traffic?

Phân bố bản sao qua các miền lỗi độc lập là một quyết định về vị trí workload, capacity và phạm vi sự cố mà hệ thống có thể chịu được. Topology spread giúp cân bằng replica, anti-affinity giúp tránh đặt chung domain, còn PDB và rollout policy hỗ trợ bảo trì có kiểm soát. Để availability thực sự được cải thiện, các miền phải độc lập đủ mức, capacity còn lại phải đáp ứng tải, và database, storage, network cùng các dependency phải có chiến lược phục hồi tương ứng.

