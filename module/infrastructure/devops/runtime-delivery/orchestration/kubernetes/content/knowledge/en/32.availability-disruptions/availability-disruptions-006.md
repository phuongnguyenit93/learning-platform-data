# Ảnh hưởng của node failure, mất vùng và thời gian phát hiện lỗi

## Mục tiêu

Trong chương **Khả dụng và gián đoạn**, một ứng dụng Kubernetes có thể có nhiều replica nhưng vẫn gián đoạn khi một Node hỏng, đường mạng đến Node bị đứt hoặc cả availability zone (AZ, vùng sẵn sàng) ngừng hoạt động. Phần quan trọng của vận hành không chỉ là “Kubernetes sẽ tự tạo Pod khác”, mà còn là **Kubernetes biết sự cố lúc nào, điều gì xảy ra trong khoảng chờ, còn đủ nơi chạy Pod thay thế không và người dùng thực sự được phục vụ lại lúc nào**.

Sau bài học, bạn có thể:

- Phân biệt lỗi một Node, phân vùng mạng Node, mất toàn bộ zone và sự cố control plane.
- Mô tả đường đi của heartbeat từ kubelet qua Node Lease, Node condition, taint và sự hội tụ của workload controller.
- Giải thích vì sao thời gian phát hiện Node lỗi, thời gian ngừng gửi lưu lượng, thời gian eviction và thời gian ứng dụng phục hồi **khác nhau**.
- Đánh giá mức chịu lỗi dựa trên replica, topology spread, PodDisruptionBudget, headroom tài nguyên, storage topology và health check.
- Thực hiện kiểm tra chỉ đọc để đánh giá rủi ro, lập dòng thời gian sự cố và đề xuất cách giảm gián đoạn an toàn.

Nội dung thuộc module Kubernetes vận hành theo **trạng thái mong muốn**: controller cố gắng khôi phục số replica và cấu hình đã khai báo, nhưng sự hội tụ phụ thuộc tình trạng Node, scheduler, storage, networking và bản thân ứng dụng.

## 1. Mô hình lỗi: mất Node không giống mất zone

| Tình huống | Phạm vi bị ảnh hưởng | Khả năng thường gặp | Rủi ro chính |
| --- | --- | --- | --- |
| **Một Node hỏng hoàn toàn** | Các Pod đang nằm trên Node đó | Kubelet dừng gửi heartbeat, Node chuyển NotReady/Unknown, Pod mất sẵn sàng | Mất replica trên Node, Pod thay thế cần Node khác |
| **Node còn chạy nhưng mất kết nối control plane** | Kubelet và API server không trao đổi được; workload trên Node có thể vẫn chạy | Lease không được gia hạn nhưng tiến trình ứng dụng vẫn còn hoạt động cục bộ | Trạng thái thực tế và trạng thái controller nhìn thấy khác nhau; nguy cơ cùng lúc tồn tại hai bản sao với workload stateful |
| **Mất một availability zone** | Nhiều Node, Pod, volume và đôi khi dịch vụ mạng trong cùng zone | Số replica mất cùng lúc lớn, Node trong zone có thể cùng NotReady | Thiếu capacity ở zone còn lại, volume theo zone, đường truy cập và phụ thuộc liên vùng |
| **Control plane/API server lỗi** | Truy cập API, scheduler và controller có thể gián đoạn | Pod đang chạy có thể tiếp tục phục vụ, nhưng rollout/đặt Pod mới bị ảnh hưởng | Không hội tụ được khi cần tạo Pod thay thế, không quan sát được trạng thái cập nhật |
| **Phụ thuộc dùng chung bị lỗi** | Pod ở nhiều Node/zone cùng bị ảnh hưởng | Pod vẫn Running nhưng ứng dụng không Ready hoặc trả lỗi | Nhiều replica không tạo ra khả dụng nếu cùng phụ thuộc lỗi |

Một zone là miền lỗi do nhà cung cấp hạ tầng quy định. Trong cluster, label Node thường dùng để mô tả zone là `topology.kubernetes.io/zone`; không phải cluster nào cũng gán label hoặc có nhiều zone. Hai zone có thể không đồng nghĩa với hai vùng địa lý độc lập hoàn toàn; phải hiểu kiến trúc của nhà cung cấp.

**Giới hạn của replica:** ba Pod đặt trên cùng một Node hoặc cùng một zone không bảo vệ khỏi lỗi của Node/zone đó. Replica chỉ phát huy khả năng chịu lỗi khi các instance được trải trên những miền lỗi độc lập và đủ năng lực phục vụ phần tải còn lại.

## 2. Chuỗi phát hiện và ứng phó khi Node hỏng

```mermaid
flowchart TD
    F["Node lỗi hoặc mất kết nối"] --> H["Kubelet ngừng gửi<br/>Lease / Node heartbeat đáng tin cậy"]
    H --> NC["Node controller phát hiện<br/>Node không còn phản hồi"]
    NC --> CO["Node Ready có thể thành Unknown<br/>và phát sinh taint liên quan"]
    CO --> EP["Trạng thái Pod/EndpointSlice cập nhật<br/>backend không Ready thường bị loại khỏi định tuyến"]
    CO --> EV["Taint NoExecute / thời gian toleration<br/>quyết định xử lý Pod bị ảnh hưởng"]
    EV --> RC["Controller quản lý workload<br/>tái tạo Pod khi đối tượng cũ được xử lý"]
    RC --> SC["Scheduler tìm Node đáp ứng<br/>capacity / topology / volume"]
    SC --> ST["Pull image, mount volume,<br/>init và startup"]
    ST --> RD["Readiness đạt, endpoint cập nhật"]
    RD --> OK["Client được phục vụ lại<br/>sau khi đường đi traffic hội tụ"]
```

Đây là **trình tự khái niệm**, không phải cam kết tất cả bước xảy ra tuần tự hay đúng một lần. Một số hành động chạy song song và thời điểm cụ thể phụ thuộc cấu hình Kubernetes, taint/toleration, controller, môi trường cloud, health check và việc kết nối trở lại.

### 2.1. Heartbeat gồm Node status và Node Lease

Kubelet có thể gửi cập nhật trạng thái Node và gia hạn đối tượng `Lease` có tên theo Node trong namespace `kube-node-lease`. Lease thường được gia hạn thường xuyên để control plane theo dõi sự hiện diện của Node.

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

# Đọc renewTime nếu có quyền xem Lease
kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.lastTransitionTime}{"\n"}{end}'
```

Khi Node không báo trạng thái đáng tin cậy quá khoảng thời gian theo cấu hình giám sát, Node controller có thể đánh dấu `Ready=Unknown`. Nếu kubelet vẫn gửi heartbeat nhưng phát hiện runtime hoặc mạng không sẵn sàng, `Ready=False` có thể phù hợp hơn.

**Không suy ra mất heartbeat chỉ từ `lastHeartbeatTime` của Node status**: Lease có thể được gia hạn với nhịp khác. Cần đối chiếu `renewTime`, Node condition, Event, thời gian hiện tại và đồng hồ hệ thống.

### 2.2. Taint, toleration và thời gian xử lý Pod

Khi Node `NotReady` hoặc `Unreachable`, control plane có thể áp các taint:

- `node.kubernetes.io/not-ready`
- `node.kubernetes.io/unreachable`

Các taint có thể mang effect `NoSchedule` và `NoExecute` tùy tình trạng và cơ chế của cluster. `NoSchedule` hạn chế đặt Pod mới; `NoExecute` còn tác động đến Pod đang chạy nếu không có toleration phù hợp.

Trong cấu hình Kubernetes phổ biến, Pod không tự khai báo có thể được admission thêm toleration `NoExecute` cho `not-ready` và `unreachable` với thời gian khoảng **300 giây**. Đây là giá trị mặc định thường gặp, **không phải bảo đảm** của mọi cluster và không đồng nghĩa Node được đánh dấu lỗi sau 300 giây. Pod có toleration khác, controller có thể xử lý khác; DaemonSet thường có các toleration đặc biệt cho tình trạng Node.

```bash
# Xem taint trên Node
kubectl get node <node-name> \
  -o jsonpath='{range .spec.taints[*]}{.key}{":"}{.effect}{"\t"}{.value}{"\n"}{end}'

# Xem toleration thực tế trên Pod
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{range .spec.tolerations[*]}{.key}{"\t"}{.operator}{"\t"}{.effect}{"\t"}{.tolerationSeconds}{"\n"}{end}'
```

**Phân biệt hai mốc:** Node được **phát hiện lỗi** khi hết cửa sổ giám sát heartbeat; Pod được **xử lý vì taint NoExecute** sau khoảng toleration thích hợp. Nếu tổng hợp hai khoảng này thành một con số “Kubernetes tự phục hồi trong X giây”, kết quả sẽ thiếu chính xác.

Ở các bản triển khai khác nhau, cơ chế taint-based eviction có thể do controller chuyên trách hoặc cấu hình control plane điều khiển; việc Pod bị xóa, bị đánh dấu Terminating và thời điểm controller tạo Pod thay thế còn phụ thuộc trạng thái API và các ràng buộc khác.

### 2.3. Điều gì xảy ra với Pod và Service?

Khi Node hỏng:

1. Pod trên Node có thể không còn được báo `Ready`; việc cập nhật trạng thái có độ trễ do Node controller và kubelet.
2. EndpointSlice liên quan có thể cập nhật condition `ready=false`. Service thông thường ngừng chọn backend chưa sẵn sàng, nhưng thời gian thực tế của dataplane, proxy và load balancer có thể khác.
3. Pod cũ có thể vẫn hiển thị `Running` hoặc `Terminating` từ phía API trong một thời gian, trong khi Node không phản hồi. `Running` trong đối tượng API không chứng minh tiến trình còn chạy.
4. Sau khi Pod cũ được xử lý phù hợp, controller có thể tạo Pod thay thế. Scheduler chỉ đặt được Pod nếu Node khác đủ capacity, thỏa ràng buộc topology, security và volume.
5. Pod thay thế phải hoàn thành image pull, mount, init/startup và readiness trước khi trở thành backend phục vụ traffic.

**Cảnh báo cho stateful workload:** nếu Node bị cô lập mạng nhưng tiến trình cũ vẫn chạy, việc ép xóa Pod có thể khiến controller khởi tạo bản sao mới trong khi bản cũ chưa chắc dừng. Với volume chỉ cho phép một writer, cần có quy trình xác nhận shutdown/fencing và detach/attach an toàn. Không dùng `--force --grace-period=0` như cách khắc phục mặc định.

## 3. “Thời gian phát hiện” khác “thời gian phục hồi”

Một hệ thống có nhiều đồng hồ độc lập:

| Ký hiệu | Mốc | Nguồn quan sát |
| --- | --- | --- |
| `t0` | Sự cố Node/zone thực sự bắt đầu | Hệ thống hạ tầng, heartbeat/metrics, incident timeline |
| `t_detect` | Control plane nhận biết Node không còn sẵn sàng | Node `Ready` transition, Node Event |
| `t_traffic` | Lưu lượng ngừng được gửi đến endpoint lỗi hoặc được chuyển hướng | EndpointSlice, Service/LB health check, metrics client |
| `t_reconcile` | Pod cũ được xử lý và controller/scheduler có thể bắt đầu thay thế | Pod deletion/toleration, ReplicaSet/StatefulSet, Events |
| `t_ready` | Pod thay thế đạt Ready và endpoint mới sẵn sàng | Pod condition, EndpointSlice, rollout status |
| `t_user` | Người dùng thực sự nhận phản hồi đạt SLO trở lại | Synthetic check, error rate, latency, external LB |

Từ các mốc đó:

- **Detection latency** = `t_detect - t0`.
- **Traffic failover latency** có thể được ước lượng qua `t_traffic - t0`; mốc này không nhất thiết chờ eviction hoàn thành.
- **Replacement readiness latency** = `t_ready - t0`.
- **User-visible recovery time** = `t_user - t0`; đây mới là chỉ số gần với tác động thực tế lên người dùng.

Không nên đồng nhất các công thức này vì hệ thống có thể tiếp tục phục vụ với các replica còn lại **trước khi Pod thay thế sẵn sàng**. Ngược lại, mọi Pod mới đều Ready nhưng tầng mạng hoặc database vẫn lỗi thì người dùng chưa phục hồi.

### 3.1. Các yếu tố tạo độ trễ

```mermaid
flowchart LR
    A["Node/zone failure"] --> B["Heartbeat grace period<br/>và Node controller"]
    B --> C["Taint/toleration<br/>và xử lý Pod"]
    C --> D["Scheduler + capacity<br/>và volume"]
    D --> E["Pull image + init/startup<br/>+ readiness"]
    E --> F["EndpointSlice + dataplane<br/>+ client/LB health checks"]
    F --> G["Phục hồi quan sát bởi người dùng"]
```

Một cách lập **ngân sách thời gian sơ bộ** là cộng các thành phần trên đường phụ thuộc chính: phát hiện + chờ xử lý Pod + scheduling + startup/readiness + cập nhật routing. Đây chỉ là ước tính thô: có bước song song, có bước bị chặn, có bước phải lặp lại và có thành phần mạng độc lập với việc tạo Pod.

Các thông số cần kiểm tra theo **phiên bản và cấu hình cụm thực tế** gồm nhịp cập nhật Lease/kubelet, khoảng giám sát Node, toleration của Pod, probe period/threshold, `minReadySeconds`, `progressDeadlineSeconds`, health check của load balancer và thời gian gắn volume. Không tự kết luận toàn bộ cụm dùng một bộ giá trị mặc định bất biến.

### 3.2. Ví dụ timeline minh họa

Giả sử một Node mất liên lạc lúc **10:00:00 UTC**. Đây là dữ liệu **giả lập để tính toán**, không phải mặc định Kubernetes:

| Thời điểm | Quan sát |
| --- | --- |
| 10:00:00 | Node không còn liên lạc được |
| 10:00:45 | Node controller chuyển `Ready=Unknown` |
| 10:01:05 | Endpoint lỗi không còn nhận phần lớn traffic mới |
| 10:05:45 | Taint toleration kết thúc và Pod cũ được xử lý |
| 10:06:10 | Pod mới được scheduler đặt lên Node còn khỏe |
| 10:07:00 | Image, volume, startup hoàn tất; Pod mới `Ready=True` |
| 10:07:20 | Đường truy cập client đã phục hồi đầy đủ |

Trong ví dụ, detection latency ≈ **45 giây**, nhưng user-visible recovery ≈ **7 phút 20 giây** nếu người dùng phụ thuộc Pod thay thế. Nếu còn replica đủ capacity và routing đã bỏ Pod lỗi lúc 10:01:05, phần lớn người dùng có thể được phục vụ sớm hơn nhiều. Nếu không còn Node/zone phù hợp để schedule, thời gian phục hồi có thể kéo dài vô hạn cho đến khi capacity hoặc phụ thuộc được khôi phục.

### 3.3. RTO, RPO, SLO và mục tiêu kiểm tra

- **RTO** (Recovery Time Objective): thời gian gián đoạn tối đa có thể chấp nhận ở mức dịch vụ.
- **RPO** (Recovery Point Objective): lượng dữ liệu có thể mất tính theo thời gian; đặc biệt quan trọng với database và các hệ thống stateful.
- **SLO**: mục tiêu định lượng cho độ sẵn sàng, latency hoặc tỷ lệ lỗi của dịch vụ trong cửa sổ đánh giá.

Tăng tốc tạo Pod không tự cải thiện RPO; nhân bản Pod không bảo vệ dữ liệu nếu storage/replication vẫn tập trung ở zone lỗi. Để đo RTO đáng tin cậy, cần quan sát **từ phía client** và xác định rõ mức phục vụ tối thiểu chấp nhận được, thay vì lấy thời điểm Node `Ready=True` làm kết luận.

## 4. Khi cả availability zone biến mất

Mất zone là sự cố miền lỗi đồng thời, phức tạp hơn mất một Node riêng lẻ.

```mermaid
flowchart TB
    F["Zone A bị gián đoạn"] --> N["Node A1, A2 ... không khả dụng"]
    N --> P["Pod/endpoint trong A bị ảnh hưởng"]
    N --> V["Volume zonal trong A<br/>có thể không attach ở B/C"]
    P --> S["Replica ở zone B/C<br/>tiếp tục phục vụ nếu đủ capacity"]
    P --> R["Controller tạo Pod mới<br/>khi đủ điều kiện"]
    R --> Q{"B/C còn capacity,<br/>quy tắc scheduling,<br/>storage phù hợp?"}
    Q -- "Có" --> K["Pod mới Ready,<br/>Service routing hội tụ"]
    Q -- "Không" --> W["Pending / ContainerCreating<br/>phải sửa ràng buộc hoặc bổ sung hạ tầng"]
```

### 4.1. Phân bố replica phải dựa trên zone thực tế

Kiểm tra label zone của Node:

```bash
kubectl get nodes -L topology.kubernetes.io/zone

# Xem nơi các Pod của workload được đặt
kubectl get pods -n shop -l app=checkout -o wide
```

Từ cột NODE, đối chiếu với zone của Node. Một Deployment có ba replica nhưng tất cả đang nằm ở zone A vẫn có thể mất toàn bộ khả năng phục vụ khi A gặp sự cố.

Pod anti-affinity hoặc **topology spread constraints** có thể giúp dàn đều replica. Ví dụ Deployment minh họa:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 3
```

Khi có **ba zone đủ điều kiện** và capacity phù hợp, ba replica có thể được trải đều. Tuy nhiên:

- `maxSkew: 1` giới hạn độ lệch số Pod theo miền topology mà scheduler xét; nó **không bảo đảm mỗi zone luôn có đúng một Pod** trong mọi điều kiện.
- `DoNotSchedule` có thể giữ Pod ở `Pending` nếu không thể đáp ứng ràng buộc, nhất là khi thiếu Node/zone phù hợp.
- Khi một zone biến mất, scheduler có thể đưa Pod mới sang zone còn lại nếu chính sách cho phép; ứng dụng có thể khôi phục replica nhưng mức phân tán qua zone giảm.
- `minDomains` (nếu dùng và cluster hỗ trợ) có thể thay đổi cách tính độ lệch khi còn ít miền đủ điều kiện; cấu hình phải cân nhắc giữa “giữ nguyên phân tán” và “phục hồi số replica”.
- Auto scaler, Node affinity, taints và Pod resources có thể khiến phân bố thực tế khác kỳ vọng.

Kiểm tra luôn **số zone có thể dùng**, không chỉ nhãn trên manifest. Với hai zone, một ứng dụng muốn chịu mất bất kỳ một zone nào cần có đủ replica/capacity ở zone còn lại để duy trì mức phục vụ tối thiểu; việc dàn đều đơn thuần không tự tạo thêm năng lực.

### 4.2. Capacity dự phòng ở zone sống sót

Giả sử lưu lượng cần tối thiểu **6 đơn vị capacity** và cluster có hai zone, mỗi zone hiện phục vụ **3 đơn vị**. Nếu mất một zone, zone còn lại chỉ còn 3 đơn vị. Dù controller có tạo Pod mới, scheduler cần Node, IP, CPU/RAM, volume và quota phù hợp để chạy chúng. Ngay cả khi autoscaler có thể mở rộng, việc cấp máy, join cluster và pull image vẫn tốn thời gian.

Một đánh giá trước sự cố cần trả lời:

1. Nếu mất zone lớn nhất, còn bao nhiêu **replica Ready và capacity thực tế**?
2. Tài nguyên còn lại có chịu được **traffic tăng đột ngột** trước khi scale out?
3. Node autoscaler có thể tạo máy ở những zone khác không, và cần bao lâu?
4. Requests/limits, topology constraints, taints, IPAM, ResourceQuota hoặc PodDisruptionBudget có chặn quá trình thay thế?
5. Có phụ thuộc chung nào (database, DNS, registry, gateway, storage, identity) chỉ tồn tại ở zone bị mất không?

**Năng lực chịu lỗi phải đo bằng khả năng xử lý tải**, không chỉ bằng số replica hiển thị.

### 4.3. Lưu trữ và thành phần stateful

Nhiều PersistentVolume có ràng buộc topology, đặc biệt volume block trong cloud thường gắn với một zone. Pod mới được scheduler sang zone khác có thể không mount được volume của zone lỗi.

```bash
kubectl get pvc -n shop
kubectl describe pvc <pvc-name> -n shop

kubectl get pv <pv-name> -o yaml
kubectl get storageclasses
```

Xem `PV.spec.nodeAffinity`, StorageClass `volumeBindingMode` và Event liên quan `FailedMount`, `FailedAttachVolume` hoặc scheduling. `WaitForFirstConsumer` có thể giúp chọn topology phù hợp **khi cấp volume mới**, nhưng không biến một volume zonal đã tồn tại thành dữ liệu đa zone.

Với StatefulSet, định danh Pod và PVC gắn với ordinal khiến phương án tạo bản sao thay thế khác Deployment stateless. Cần đánh giá replication/quorum ở tầng ứng dụng hoặc database, volume snapshot/restore và khả năng fencing trước khi chuyển writer.

### 4.4. Control plane, mạng và cân bằng tải

Thiết kế multi-zone cho worker không tự bảo đảm control plane, DNS, Ingress/Gateway, load balancer, service mesh hay đường ra ngoài đều đa zone. Một số dịch vụ managed tự cung cấp control plane HA, nhưng vẫn cần xác nhận SLA, cấu hình và giới hạn thực tế. Nếu API server/scheduler không sẵn sàng, các Pod còn sống có thể tiếp tục chạy trong khi thay thế Pod bị đình trệ.

Kiểm tra kiến trúc phụ thuộc ngoài Kubernetes, nhất là đường health-check của load balancer và nơi đặt database; một zone bị mất có thể ảnh hưởng dịch vụ theo nhiều đường hơn số Pod trong zone đó.

## 5. PodDisruptionBudget (PDB) giúp ở đâu?

PDB giới hạn số Pod có thể bị gián đoạn **tự nguyện** qua Eviction API trong những thao tác như `kubectl drain`, tùy tình trạng workload và cơ chế thực thi. PDB có thể bảo vệ mức sẵn sàng trong bảo trì có kế hoạch, nhưng **không ngăn Node/zone hỏng vật lý** và không tạo thêm capacity.

Ví dụ ứng dụng ba replica:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web
```

```bash
kubectl get pdb -n shop
kubectl describe pdb web-pdb -n shop
```

Nếu cả ba Pod khỏe và đáp ứng selector, PDB có thể cho phép một eviction tự nguyện tại một thời điểm, tùy trạng thái Disruption Controller. Nhưng nếu lỗi zone bất ngờ lấy đi hai Pod, PDB không ngăn được sự mất mát đó; `disruptionsAllowed=0` còn có thể khiến bảo trì chủ động bị chặn khi dịch vụ đã suy giảm.

**PDB không áp dụng cho mọi kiểu xóa Pod**, và không thể cam kết không mất Pod do OOM, máy hỏng hoặc phân vùng mạng. Tránh coi PDB là giải pháp duy nhất cho High Availability. Cần kết hợp topology spread, capacity, health check, rollout strategy, kiểm soát phụ thuộc và quan sát thực tế.

## 6. Readiness, EndpointSlice và thời gian bỏ backend lỗi

Một replica chỉ có ích khi ứng dụng sẵn sàng phục vụ. Với Service có selector, EndpointSlice thể hiện địa chỉ và điều kiện endpoint của Pod được chọn.

```bash
kubectl get svc -n shop
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=web -o yaml

kubectl get pods -n shop -l app=web -o wide
kubectl describe pod <pod-name> -n shop
```

Đọc các trường `endpoints[].conditions.ready`, `serving` và `terminating` (nếu có). Khi Node lỗi, backend có thể được đánh dấu không sẵn sàng sau một khoảng giám sát; điều này là một phần của quá trình giảm traffic đến Node lỗi.

Cần phân biệt:

| Mốc | Đơn vị quyết định | Điều cần nhớ |
| --- | --- | --- |
| Pod readiness đổi | Kubelet/Node controller và các cơ chế status liên quan | Có thể trễ sau lỗi thật |
| EndpointSlice cập nhật | EndpointSlice controller | Nguồn dữ liệu mà dataplane có thể dựa vào để định tuyến |
| Service/dataplane cập nhật | kube-proxy, eBPF dataplane hoặc hệ thống mạng tương ứng | Có độ trễ hội tụ, phụ thuộc cluster |
| External LB ngừng gửi | Health check, target group, controller tích hợp | Có thể trễ hoặc độc lập với thời điểm Pod Ready đổi |
| Client ngừng lỗi | Retry, connection reuse, DNS, timeout, session behavior | Là thước đo ảnh hưởng thực tế |

Các kết nối đã tồn tại, client giữ session hoặc không có retry phù hợp có thể vẫn gặp lỗi dù backend hỏng đã bị bỏ khỏi tập endpoint cho kết nối mới. Ngược lại, một phiên client đang được phục vụ ở Node còn sống có thể không bị gián đoạn trong lúc controller tạo replica thay thế.

Không coi `Pod Ready=True` là bảo đảm request thành công: còn phải xem ứng dụng, capacity, Service, gateway, database và toàn bộ đường đi traffic.

## 7. Các đòn bẩy cải thiện khả dụng và đánh đổi

| Biện pháp | Lợi ích | Đánh đổi/cảnh báo |
| --- | --- | --- |
| Nhiều replica, trải qua Node/zone | Giảm mất khả dụng khi một miền lỗi hỏng | Tăng tài nguyên; cần kiểm chứng phân bố thực tế |
| Topology spread / anti-affinity | Hạn chế dồn replica vào một miền lỗi | Ràng buộc quá chặt có thể làm Pod Pending |
| Dự phòng CPU/RAM/IP/node capacity | Giúp scheduler đặt Pod thay thế nhanh | Chi phí; headroom phải tính theo tải thực và zone còn lại |
| Image có sẵn / startup nhanh / readiness chuẩn | Giảm thời gian khởi động Pod thay thế | Probe quá nhạy có thể gây chuyển trạng thái liên tục |
| Cluster autoscaler hoặc node provisioning | Thêm máy ở zone còn sống | Provision không tức thời, phụ thuộc quota/instance availability |
| PDB và rollout strategy | Giảm gián đoạn tự nguyện | Không chống được mất Node/zone không tự nguyện |
| Storage/DB replication đa zone | Giảm mất dữ liệu và phụ thuộc một zone | Đòi hỏi thiết kế nhất quán, quorum, fencing và chi phí |
| External LB health check + retry phù hợp | Giảm lỗi client khi endpoint chết | Retry thiếu giới hạn có thể làm quá tải replica còn sống |
| Giám sát Lease/Node/POD + synthetic tests | Thấy cả trạng thái hạ tầng và trải nghiệm người dùng | Alert quá nhạy có thể nhiễu khi Node chỉ gián đoạn ngắn |

### Có nên giảm thật thấp thời gian phát hiện/eviction?

Giảm grace period hoặc toleration đôi khi giảm thời gian chờ tạo Pod mới. Tuy nhiên, một network hiccup ngắn có thể làm Node bị đánh dấu lỗi và kích hoạt di chuyển Pod không cần thiết. Với stateful workloads, thao tác thay thế quá nhanh khi Node cũ chưa xác minh dừng có thể làm tăng nguy cơ hai writer.

Trước khi điều chỉnh tham số global hoặc `tolerationSeconds` của ứng dụng, hãy đo failure mode cụ thể, ảnh hưởng lên quorum, storage, startup và độ ổn định của mạng. Một giá trị “nhanh nhất” không nhất thiết là giá trị an toàn nhất.

## 8. Quy trình điều tra gián đoạn thực tế

### Bước 1 — Xác nhận sự cố hạ tầng hay ứng dụng

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

Nếu API server không phản hồi, chuyển sang các công cụ giám sát hạ tầng/control plane được tổ chức cho phép; việc `kubectl` lỗi chưa chứng minh tất cả Pod đều ngừng phục vụ.

### Bước 2 — Xác nhận miền lỗi và timeline

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl describe node <node-name>

kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'
```

Ghi rõ Node nào bị ảnh hưởng và zone của chúng, `Ready`/`lastTransitionTime`, `Lease.renewTime` và thời điểm alert của hạ tầng. Nếu nhiều Node cùng zone lỗi đồng thời, ưu tiên giả thuyết sự cố vùng hoặc phụ thuộc chung.

### Bước 3 — Xác định workload/replica bị ảnh hưởng

```bash
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl get deployment -n shop
kubectl describe deployment web -n shop

kubectl get pods -n shop -l app=web -o wide
```

Đối chiếu `spec.replicas`, `readyReplicas`, `availableReplicas` và các ReplicaSet. Không giả định mọi Pod trên Node lỗi được thay ngay: trạng thái Pod, taint/toleration và sự hội tụ của controller quyết định chu kỳ thay thế.

### Bước 4 — Kiểm tra scheduling và storage của Pod mới

```bash
kubectl get events -n shop \
  --sort-by=.metadata.creationTimestamp

kubectl describe pod <replacement-pod> -n shop

kubectl get pvc -n shop
```

Các Event như `FailedScheduling`, `FailedAttachVolume`, `FailedMount`, `FailedCreatePodSandBox` hoặc `ImagePullBackOff` cho biết nút thắt sau khi controller muốn khôi phục replica. Xác nhận tồn tại zone/Node mới có thể gắn volume và cấp network/CPU/RAM phù hợp.

### Bước 5 — Quan sát đường đi traffic và phục hồi người dùng

```bash
kubectl get service web -n shop -o yaml

kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=web -o yaml

kubectl rollout status deployment/web -n shop --timeout=90s
```

So sánh thời điểm EndpointSlice bỏ backend lỗi, thời điểm Pod thay thế đạt Ready và thời điểm synthetic check hoặc metric client hết lỗi. Nếu Pod mới Ready nhưng người dùng còn gián đoạn, tiếp tục kiểm tra gateway, external LB, DNS, NetworkPolicy và phụ thuộc.

### Bước 6 — Chọn hành động phục hồi an toàn

- **Một Node tạm mất kết nối:** xác minh hệ thống VM/kubelet/network và khả năng Node cũ còn chạy trước khi can thiệp Pod.
- **Thiếu capacity ở zone còn lại:** ưu tiên mở rộng Node group, xử lý quota/IP/taint hoặc điều chỉnh topology theo chiến lược đã duyệt.
- **Volume không gắn được:** kiểm tra ràng buộc PV/StorageClass, tình trạng attachment và quy trình DR dữ liệu. Không xóa PVC/PV để “dọn lỗi” khi chưa xác minh an toàn.
- **Ứng dụng không chịu được traffic dồn:** giảm tải, điều chỉnh autoscaling/requests hoặc dùng traffic shaping/retry có kiểm soát; không chỉ tăng replica trên giấy.
- **Stateful single-writer:** phải xác minh fencing, quyền sở hữu volume, tính nhất quán trước khi kích hoạt writer khác.

Khi thực hiện thay đổi trên production, ghi lại giả thuyết, tác động dự kiến và cách xác minh; ưu tiên sửa tại manifest nguồn/cluster management có khả năng reconcile.

## 9. Bài thực hành không gây gián đoạn: đánh giá khả năng chịu mất zone

Bài lab chỉ dùng lệnh **đọc** trên cluster bạn được phép quan sát. Không shutdown Node, không cordon/drain, không xóa Pod và không tạo network partition.

### 9.1. Tập hợp dữ liệu

Giả định namespace `shop`, Deployment `web`, Service `web`:

```bash
# Số zone và phân bố Node
kubectl get nodes -L topology.kubernetes.io/zone

# Phân bố replica theo Node
kubectl get deployment web -n shop
kubectl get pods -n shop -l app=web -o wide

# Cấu hình spread / affinity / tolerations / probes
kubectl get deployment web -n shop -o yaml

# PDB và endpoint phục vụ
kubectl get pdb -n shop
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=web -o yaml

# Capacity / requests trên từng Node liên quan
kubectl describe node <node-name>
```

Nếu không có quyền đọc Node/Lease/EndpointSlice, ghi rõ giới hạn RBAC. Nếu cluster có một zone duy nhất hoặc zone labels trống, kết luận phạm vi bảo vệ theo những gì dữ liệu chứng minh được, không tự suy ra có HA đa zone.

### 9.2. Lập ma trận ảnh hưởng giả định

Điền kết quả thực tế vào bảng dưới, sau đó chọn **zone có nhiều Pod nhất** làm tình huống giả định bị mất:

| Zone | Số Node | Replica web Ready | Capacity còn dự phòng | PV/Dependency quan trọng |
| --- | ---: | ---: | --- | --- |
| zone-a | 2 | 2 | Cần đo | Ví dụ DB primary |
| zone-b | 2 | 2 | Cần đo | Ví dụ DB replica |
| zone-c | 2 | 2 | Cần đo | Ví dụ stateless |
| **Nếu mất zone-a** | 4 Node còn sống | 4 replica ban đầu | Có đủ xử lý toàn tải không? | DB còn đạt quorum không? |

Các số trong bảng là **giả định**, không phải quan sát từ cluster thực. Trong tình huống ví dụ, sáu replica phân bố đều ba zone, mất một zone còn bốn replica. Nếu mỗi replica chịu tải giống nhau, bốn replica phải xử lý phần tải trước đây do sáu replica phục vụ; tức mức tải bình quân mỗi replica có thể tăng khoảng **50%** nếu tổng traffic không đổi. Đây là ước lượng tuyến tính, chỉ dùng để đặt câu hỏi capacity; hiệu năng thực tế phụ thuộc nhiều yếu tố.

### 9.3. Thiết kế timeline và tiêu chí pass

Không cần làm hỏng Node để hoàn thành bài; hãy xây dựng một bản đánh giá dựa trên thông số thực tế hoặc dữ liệu sự cố đã có:

1. Ghi cấu hình giám sát heartbeat, toleration, startup/readiness và LB health check nếu được cấp quyền biết các thông số này.
2. Tính khoảng thời gian tối thiểu dự kiến để nhận biết Node/zone lỗi, và khoảng thời gian có thể chờ eviction trước khi thay Pod.
3. Xem nếu một zone biến mất, các Pod còn lại có đủ phục vụ mục tiêu SLO/RTO trong khi chờ scale out không.
4. Kiểm tra các constraint có khiến Pod mới `Pending` hoặc volume không thể gắn ở zone khác không.
5. Định nghĩa **PASS** ở mức người dùng: tỷ lệ request thành công, latency, dữ liệu/quorum an toàn, replica/capacity tối thiểu sau lỗi và thời gian phục hồi nhỏ hơn RTO đã đặt.

Nếu tổ chức có môi trường chaos engineering được phê duyệt, có thể mở rộng từ bài đọc sang thử nghiệm lỗi Node/zone ở đó, với tiêu chí dừng và phương án rollback. Bài này không yêu cầu thao tác gây gián đoạn.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Node NotReady thì Pod mới được tạo ngay” | Còn các giai đoạn Node detection, taint/toleration, xử lý Pod và sự hội tụ controller |
| “Ready=Unknown chứng minh máy đã tắt” | Có thể là partition mạng hoặc kubelet/API connectivity, tiến trình trên Node có thể còn chạy |
| “Toleration 300 giây là thời gian Kubernetes phát hiện Node chết” | Toleration liên quan thời gian Pod chịu taint, khác cửa sổ phát hiện Node không phản hồi |
| “Ba replicas nghĩa là chịu mất một zone” | Cần kiểm tra replica thực phân bố thế nào, capacity còn lại và phụ thuộc |
| “PDB bảo vệ khỏi Node/zone failure” | PDB giới hạn gián đoạn tự nguyện qua Eviction API, không chặn hỏng hạ tầng |
| “Thêm `topologySpreadConstraints` luôn giúp Pod chạy” | Constraint cứng có thể ngăn scheduling nếu zone/capacity không đủ |
| “Pod ở zone khác luôn mount được PVC cũ” | PersistentVolume có thể ràng buộc một zone; cần kiến trúc storage/replication phù hợp |
| “EndpointSlice đã cập nhật là client chắc chắn hết lỗi” | Còn dataplane, LB, session/connection, timeout và dependency |
| “Node Ready=True nghĩa là dịch vụ phục hồi” | Phải xác minh đủ replica, endpoint, traffic, latency/error rate và dữ liệu |
| “Giảm mọi timeout về tối thiểu sẽ tăng HA” | Quá nhạy có thể gây eviction/di chuyển không cần thiết và rủi ro cho stateful workloads |

## 11. Ghi nhớ nhanh

| Câu hỏi vận hành | Công cụ/đối tượng |
| --- | --- |
| Node nào lỗi, ở zone nào? | `kubectl get nodes -L topology.kubernetes.io/zone` |
| Node còn gửi heartbeat? | `kubectl get lease <node> -n kube-node-lease` và Node conditions |
| Pod trên Node lỗi là những Pod nào? | `kubectl get pods -A --field-selector spec.nodeName=<node>` |
| Vì sao Pod chưa được thay hoặc còn Pending? | Taint/toleration, workload controller, `kubectl describe pod`, Events |
| Zone sống sót còn phục vụ đủ tải? | Replica Ready theo zone, requests/allocatable, application metrics |
| Volume có cho phép chạy ở zone khác? | PVC/PV, `nodeAffinity`, StorageClass, CSI/DB replication |
| Backend lỗi đã rời tuyến traffic? | EndpointSlice, LB health checks, client metrics |
| Thời gian phục hồi được đo bằng gì? | Mốc lỗi thực, Node detection, Pod Ready, synthetic check và SLO/RTO |

Nguyên tắc vận hành: **đọc đúng chuỗi thời gian từ lỗi hạ tầng đến ảnh hưởng người dùng**, kiểm tra mức phân tán và năng lực thực tế của các zone còn lại, rồi điều chỉnh chính sách scheduling, capacity và dữ liệu theo rủi ro chấp nhận được. Khả dụng cao là thuộc tính của **toàn bộ đường phục vụ**, không chỉ của số replica trong Deployment.

### Tài liệu tham khảo Kubernetes

- [Nodes — Node status, heartbeats và quản lý Node](https://kubernetes.io/docs/concepts/architecture/nodes/)
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Storage Classes — Volume Binding Mode](https://kubernetes.io/docs/concepts/storage/storage-classes/#volume-binding-mode)
- [Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
