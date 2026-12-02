# Phân biệt cụm nhiều vùng sẵn sàng với hệ thống triển khai qua nhiều cụm

Một ứng dụng có sáu Pod chạy trên ba Availability Zone (AZ) có thể tiếp tục phục vụ khi một zone gặp sự cố. Tuy nhiên, nếu **toàn bộ control plane của cluster** hoặc cả **region** gặp vấn đề, việc phân tán Pod theo zone chưa chắc giúp hệ thống tiếp tục triển khai, điều phối và phục hồi. Ở chiều ngược lại, chạy ứng dụng trên hai cluster chưa tự động tạo ra khả năng chuyển vùng: cả hai cluster có thể cùng phụ thuộc vào một database, một bộ DNS, cùng cấu hình sai hoặc thậm chí cùng một vùng hạ tầng.

Trong chương **Khả dụng và gián đoạn** của module Kubernetes, ta sẽ phân biệt rõ hai mô hình:

- **Một cluster trải trên nhiều vùng sẵn sàng (multi-AZ cluster):** một miền quản lý Kubernetes, với Node/workload được phân bố qua các AZ; control plane và lưu trữ của nó phải được thiết kế tương ứng.
- **Một ứng dụng được triển khai trên nhiều cluster (multi-cluster deployment):** hai hay nhiều miền quản lý Kubernetes độc lập, có thể nằm cùng một region, khác AZ hoặc khác region; cần cơ chế riêng để triển khai, định tuyến và quản lý dữ liệu giữa các cluster.

Mục tiêu không phải chọn mô hình có tên gọi “cao cấp” hơn, mà xác định **loại sự cố cần chịu đựng, mức độ gián đoạn chấp nhận được, mục tiêu RTO/RPO, các thành phần phụ thuộc và chi phí vận hành**. Các ví dụ liên hệ đến Pod, Deployment, Service, scheduling, lưu trữ, RBAC, autoscaling và cách Kubernetes duy trì trạng thái mong muốn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **AZ, region, Node pool, cluster, control plane và workload** theo phạm vi lỗi.
2. Giải thích khả năng chịu lỗi của một cluster trải nhiều zone, kể cả giới hạn của control plane, etcd, storage và năng lực Node.
3. Mô tả multi-cluster **active-passive** và **active-active**, cùng yêu cầu về traffic steering, dữ liệu và cơ chế failover.
4. Chọn `topologySpreadConstraints`, anti-affinity, PodDisruptionBudget và cấu hình storage phù hợp cho workload chạy multi-AZ.
5. Đọc đúng triệu chứng khi một zone, cluster, region hoặc dịch vụ dùng chung gặp lỗi; không đánh đồng số replica với khả năng phục vụ.
6. Lập runbook diễn tập chuyển vùng/cluster có kiểm chứng, nêu được RTO, RPO, giới hạn và đường hoàn tác.

## 2. Trước hết: AZ, region và cluster là ba khái niệm khác nhau

| Khái niệm | Phạm vi | Điều cần hiểu |
|---|---|---|
| **Node** | Máy ảo hoặc máy vật lý chạy kubelet, Pod và container runtime | Hỏng Node có thể làm mất các Pod trên Node đó |
| **Availability Zone (AZ)** | Miền hạ tầng tương đối độc lập trong một region, thường có nguồn điện/mạng/cụm cơ sở vật chất riêng | Các AZ giảm rủi ro lỗi hạ tầng cục bộ nhưng vẫn có những phụ thuộc cấp region |
| **Region** | Khu vực địa lý của hạ tầng đám mây | Một sự cố cấp region có thể ảnh hưởng đồng thời nhiều AZ |
| **Kubernetes cluster** | Miền quản lý có API Server, điều phối, chính sách, đối tượng và vòng đời riêng | Một cluster có thể trải qua nhiều AZ, nhưng không vì thế trở thành nhiều cluster |
| **Control plane** | API Server, scheduler, controller manager và storage/trạng thái quản trị tương ứng | Quyết định khả năng tiếp nhận thay đổi và reconcile trạng thái mong muốn |
| **Workload** | Deployment, StatefulSet, DaemonSet, Job, Service và các đối tượng phục vụ ứng dụng | Nhiều replica chưa chắc phân tán đúng failure domain hoặc truy cập được dữ liệu |

Một Kubernetes cluster bình thường có **một miền API và các tài nguyên quản lý thống nhất**. Các Node có thể mang nhãn `topology.kubernetes.io/zone` khác nhau, nhưng mọi Pod vẫn chịu sự điều phối của cùng tập controller/scheduler và cùng namespace tài nguyên thuộc cluster đó.

Nhãn zone là tín hiệu để scheduler áp dụng ràng buộc. **Chỉ gắn nhãn zone hoặc tạo Node ở nhiều AZ chưa chứng minh cluster chịu lỗi AZ.** Cần kiểm tra control plane có sẵn sàng cao, Node pool có đủ năng lực dự phòng, ứng dụng thực sự được phân bố, load balancer có đường vào các AZ và dữ liệu có thể được phục vụ ở zone còn sống.

Ở **managed Kubernetes**, cấu trúc control plane và etcd phụ thuộc nhà cung cấp và loại cluster; không thể suy ra mức HA của control plane chỉ từ danh sách zone của worker Node. Với **self-managed Kubernetes**, nhóm vận hành phải tự thiết kế số lượng control-plane/etcd member, placement, quorum, certificate và đường mạng. Ví dụ một cụm etcd có ba voting member trải ba zone thường chịu được việc mất một member/zone nếu hai member còn lại vẫn liên lạc được; đặt ba worker zone nhưng toàn bộ etcd ở một máy thì không có bảo đảm tương ứng.

## 3. Hai kiến trúc nhìn từ control plane và ranh giới lỗi

### 3.1. Một cluster trải trên ba AZ

```mermaid
flowchart TB
    Client["Người dùng / traffic"] --> LB["Regional Load Balancer / Ingress"]
    subgraph Region["Region R1"]
      CP["MỘT Kubernetes cluster<br/>Một miền API / control plane"]
      subgraph Z1["AZ-a"]
        A["Node pool a<br/>Pod web-1 / web-2"]
      end
      subgraph Z2["AZ-b"]
        B["Node pool b<br/>Pod web-3 / web-4"]
      end
      subgraph Z3["AZ-c"]
        C["Node pool c<br/>Pod web-5 / web-6"]
      end
      CP --- A
      CP --- B
      CP --- C
      LB --> A
      LB --> B
      LB --> C
    end
```

Các Pod có thể nằm ở ba zone, nhưng **Deployment, HPA, Service, RBAC và đối tượng Kubernetes vẫn thuộc cùng cluster**. Service/Ingress nội bộ cluster cung cấp kết nối đến các endpoint sẵn sàng; việc định tuyến từ internet phụ thuộc ingress/load balancer được cấu hình. Nếu AZ-a mất, replica ở AZ-b và AZ-c có thể tiếp tục nhận traffic, với điều kiện đường mạng, ứng dụng, dữ liệu và capacity đủ tốt.

### 3.2. Ứng dụng triển khai ở hai cluster

```mermaid
flowchart TB
    User["Người dùng / client"] --> Router["Global traffic manager<br/>DNS / LB / gateway + health checks"]
    Router -->|"Route A"| InA["Ingress / LB của cluster A"]
    Router -->|"Route B"| InB["Ingress / LB của cluster B"]
    subgraph R1["Region R1"]
      subgraph CA["Cluster A: API + controller + scheduler riêng"]
        InA --> PodsA["Deployment web, Service,<br/>Pod và Node riêng"]
      end
      DataA["Database / data service A"]
      PodsA --> DataA
    end
    subgraph R2["Region R2"]
      subgraph CB["Cluster B: API + controller + scheduler riêng"]
        InB --> PodsB["Deployment web, Service,<br/>Pod và Node riêng"]
      end
      DataB["Database / data service B"]
      PodsB --> DataB
    end
    DataA <-->|"Replication theo thiết kế"| DataB
```

Mỗi cluster có endpoint API, controller, chính sách RBAC, Service, HPA và vòng đời upgrade riêng. **Kubernetes Service chỉ cung cấp khả năng định tuyến theo phạm vi cluster** trong trường hợp thông thường; nó không tự biến hai Service cùng tên ở hai cluster thành một dịch vụ toàn cầu. Cần cơ chế traffic manager, discovery, health check và chính sách dữ liệu ngoài Kubernetes hoặc từ một giải pháp multi-cluster cụ thể.

Sơ đồ dùng hai **region** để minh họa khả năng phục hồi trước lỗi cả region. Multi-cluster cũng có thể được triển khai **trong cùng region** nhằm cách ly lỗi cấu hình, nâng cấp hoặc control plane, nhưng khi đó không nên tuyên bố chịu được sự cố toàn region.

## 4. Bảng đối chiếu thiết kế

| Tiêu chí | **Một cluster multi-AZ** | **Nhiều cluster** |
|---|---|---|
 Miền Kubernetes API | Một miền quản lý và tập controller/scheduler | Mỗi cluster có API và controller riêng |
 Failure domain chính | Phân tán hạ tầng Node/workload theo zone | Cách ly thêm lỗi cấp cluster; có thể cách ly cả region |
 Chịu lỗi một Node/AZ | Có thể đạt nếu placement, capacity và storage đúng | Tùy cách mỗi cluster bố trí AZ và traffic |
 Chịu lỗi control plane của một cluster | Các Pod hiện hữu có thể còn phục vụ, nhưng điều phối/rollout có thể bị ảnh hưởng | Cluster còn lại có thể độc lập tiếp nhận workload/traffic |
 Chịu lỗi toàn region | Thường không đạt nếu toàn bộ cluster chỉ ở region đó | Có thể đạt khi cluster khác region, traffic và dữ liệu đều sẵn sàng |
 Phân phối traffic | Service/Ingress/LB trong cùng cluster | Cần thêm định tuyến, failover và health check liên cluster |
 Lưu trữ dữ liệu | Vẫn cần chiến lược volume, replication và topology theo zone | Cần cả replication, consistency, backup và failover xuyên cluster/region |
 Deployment/config | Một tập tài nguyên và chính sách điều phối | Phải đồng bộ có kiểm soát nhiều tập tài nguyên; dễ drift |
 Mở rộng và nâng cấp | Đơn giản hơn về điều phối, một chu kỳ nâng cấp cluster | Có thể nâng cấp/triển khai lần lượt nhưng cần quản lý tương thích liên cluster |
 Quan sát sự cố | Nhìn theo zone, Node, Pod, Service | Nhìn theo cluster + region + zone + trải nghiệm người dùng |
 Chi phí/độ phức tạp | Thường thấp hơn multi-cluster, vẫn có chi phí cross-AZ | Thêm control plane, năng lực dự phòng, traffic layer, dữ liệu, on-call |
 Ranh giới bảo mật | Một miền RBAC/admission/control plane | Chính sách và identity riêng theo cluster; vẫn có thể có phụ thuộc bảo mật dùng chung |

Không phải mọi lựa chọn đều tuyệt đối. Chẳng hạn một cluster managed regional có thể tự có control plane HA qua nhiều zone; một hệ thống multi-cluster vẫn có thể cùng dùng một kho dữ liệu và một identity provider, tạo điểm lỗi chung. Phân loại theo **ranh giới thực tế đã được kiểm chứng**, không chỉ theo tên dịch vụ.

## 5. Phân tích theo kịch bản gián đoạn

| Sự cố | Cluster multi-AZ một region | Nhiều cluster ở hai region |
|---|---|---|
 **Một Pod crash** | Deployment có thể tạo lại Pod; readiness loại Pod hỏng khỏi endpoint | Cơ chế tương tự tại mỗi cluster |
 **Một Node hỏng** | Replica trên Node khác tiếp tục; scheduler/cluster autoscaler khôi phục nếu có Node phù hợp | Mỗi cluster xử lý độc lập, traffic global có thể chuyển nếu sức chứa đủ |
 **Một AZ mất** | Có thể còn replica ở zone khác; cần capacity, routing, storage và control plane hoạt động | Cluster thuộc AZ/region khác có thể phục vụ nếu traffic manager và dữ liệu sẵn sàng |
 **API/control plane một cluster mất khả dụng** | Pod/Service đang chạy có thể tiếp tục một thời gian, nhưng rollout, scaling và reconcile bị hạn chế | Cluster khác có API độc lập; chuyển traffic hoặc quản trị bên đó nếu không có phụ thuộc chung |
 **Một region mất** | Một cluster chỉ ở region đó thường không bảo đảm tồn tại | Cluster ở region khác là ứng viên failover, **nếu** data/dependencies/traffic không nằm chung region hỏng |
 **Cấu hình sai được triển khai đồng loạt** | Có thể ảnh hưởng toàn bộ cluster | Cả hai cluster vẫn có thể hỏng nếu cùng phát hành lỗi; cần progressive delivery |
 **Database dùng chung bị hỏng** | Chạy nhiều AZ chưa chắc giải quyết | Hai cluster cũng không giải quyết nếu cùng phụ thuộc một DB không có HA/DR |
 **Sai cấu hình DNS/identity/registry dùng chung** | Có thể làm mất truy cập hoặc cản trở phục hồi | Có thể ảnh hưởng đồng thời nhiều cluster, dù các control plane độc lập |

**Control plane không hoạt động không đồng nghĩa tất cả request nghiệp vụ lập tức dừng.** Các Pod đang chạy, kube-proxy, CNI và tuyến load balancer hiện hữu có thể còn phục vụ trong một khoảng thời gian. Tuy nhiên, việc tạo Pod mới, thay đổi EndpointSlice, controller reconciliation hoặc HPA có thể bị đình trệ. Khả năng duy trì traffic phụ thuộc trạng thái Node, mạng và các thành phần cụ thể; không nên coi đây là một chiến lược HA thay thế.

## 6. Thiết kế một cluster multi-AZ cho workload stateless

### 6.1. Bố trí Node và năng lực dự phòng

Trước khi chỉnh manifest, cần xác nhận:

- Node thật sự thuộc **nhiều AZ** và có nhãn topology đúng.
- Node pool/group ở mỗi zone có khả năng mở rộng và còn quota/capacity dự phòng; không giả định autoscaler chắc chắn tạo được Node lúc sự cố.
- Các zone còn sống đủ CPU, memory, network và quota để chạy **mức replica tối thiểu phục vụ khách hàng**.
- Ingress/load balancer có backend/endpoint ở các zone còn sống.
- Registry, image pull, secret/config, DNS và các dependency quan trọng vẫn truy cập được sau khi một zone mất.

Lệnh kiểm tra không thay đổi trạng thái:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get nodes --show-labels
kubectl get pods -A -o wide
```

Lệnh `kubectl get pods -A` có thể tốn tải trên cluster lớn; trong sự cố control plane quá tải, nên giới hạn theo namespace và label. Quyền xem Node hoặc toàn cluster cũng không mặc định được cấp cho mọi người dùng.

### 6.2. Phân tán replica bằng topology spread constraints

Ví dụ Deployment **minh họa** để chạy sáu replica web trên các Node có nhãn zone. Nó giả định cluster có ít nhất ba AZ phù hợp, mỗi zone đủ sức chứa và có image `nginx:1.27` truy cập được.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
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
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
```

`topologyKey: topology.kubernetes.io/zone` bảo scheduler xét phân bố theo zone. `maxSkew: 1` giới hạn chênh lệch số Pod phù hợp giữa các topology domain đủ điều kiện khi áp dụng `DoNotSchedule`. `labelSelector` phải khớp với nhãn Pod muốn đếm; sai selector có thể tạo kết quả phân bố không như dự định. `replicas: 6` **không tự hứa** mỗi zone luôn có đúng hai Pod: còn phụ thuộc Node/zone đủ điều kiện, resource requests, taints, affinity, điều kiện scheduling và thời điểm rollout.

So sánh:

- `whenUnsatisfiable: DoNotSchedule` ưu tiên tuân thủ ràng buộc skew; có thể khiến Pod **Pending** khi không tìm được Node hợp lệ, kể cả lúc đang khắc phục sự cố AZ.
- `whenUnsatisfiable: ScheduleAnyway` dùng mục tiêu phân bố như **ưu tiên**, cho phép scheduler đặt Pod vào Node có thể chạy dù skew chưa đạt; có thể nâng tính linh hoạt khi mất zone nhưng phân bố kém đều hơn.
- `minDomains`, nếu được khai báo trong các phiên bản hỗ trợ, còn ảnh hưởng cách tính độ lệch khi số domain đủ điều kiện giảm; đặt mức bắt buộc cao mà không tính failover có thể cản việc khôi phục.

Khi dịch vụ quan trọng hơn tính cân bằng tuyệt đối, cần cân nhắc sử dụng soft constraint hoặc điều chỉnh chính sách để không vô tình tự khóa năng lực phục hồi. **Không** bỏ ràng buộc cứng khi chưa hiểu yêu cầu chống lỗi, vùng dữ liệu và bảo mật.

### 6.3. PodDisruptionBudget (PDB) không chống được lỗi cả zone

Ví dụ PDB cho Deployment ở trên:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: web
```

PDB yêu cầu duy trì ít nhất bốn Pod khả dụng **khi thực hiện các voluntary disruptions qua Eviction API**, chẳng hạn drain Node theo quy trình. PDB **không thể ngăn** sự cố mất điện/mạng của cả AZ, OOM, hỏng Node hoặc các trường hợp involuntary disruption; đồng thời Deployment rollout dùng quy tắc `maxUnavailable`/strategy của chính controller, không dựa vào PDB như hàng rào tổng quát cho mọi thay đổi.

Nếu sáu Pod phân bố đều, mất một trong ba zone sẽ làm mất khoảng hai Pod, để lại bốn Pod. Điều đó **không chứng minh đủ capacity phục vụ**: traffic có thể tăng đột ngột trên bốn Pod còn lại, DB có thể quá tải, và việc tạo hai Pod thay thế vẫn cần Node hợp lệ. Tính số replica cần thiết dựa trên tải, giới hạn mỗi Pod và SLO của hệ thống, thay vì chỉ dựa trên tỷ lệ `2/3`.

Kiểm tra kết quả:

```bash
kubectl -n demo get deployment web
kubectl -n demo get pods -l app=web -o wide
kubectl -n demo get pdb web-pdb
kubectl -n demo describe deployment web
kubectl -n demo get events --sort-by=.lastTimestamp
```

## 7. Scheduling, networking và lưu trữ trong multi-AZ

### 7.1. Scheduler không tự hiểu yêu cầu liên vùng của ứng dụng

Scheduler dùng Node labels, taints/tolerations, resource requests, affinity/anti-affinity và topology spread để chọn Node. Những gì scheduler **không tự suy ra** gồm dữ liệu nào còn nhất quán ở vùng còn lại, liệu một phiên người dùng có thể tiếp tục hay không, hoặc ứng dụng có đủ throughput để chịu phần traffic của zone hỏng.

Các lựa chọn:

| Tình huống | Cơ chế thường dùng | Rủi ro |
|---|---|---|
 Chia stateless replica trên nhiều zone | Topology spread theo `topology.kubernetes.io/zone` | Không đủ Node trong zone; ràng buộc cứng làm Pod Pending |
 Muốn Pod không cùng Node | Pod anti-affinity theo `kubernetes.io/hostname` | Quá ít Node hợp lệ hoặc quá ít capacity |
 Buộc workload tại zone chứa dữ liệu | Node affinity required và volume topology | Khi zone mất, Pod không thể chạy nơi khác nếu dữ liệu chưa di chuyển |
 Ưu tiên locality để giảm độ trễ/chi phí | Preferred affinity hoặc traffic policy phù hợp | Lệch tải nếu một zone/endpoint gặp lỗi |

**Service load balancing không thay thế placement.** Service thường chọn endpoint có thể phục vụ trong cluster, nhưng không bảo đảm client luôn đi đến backend cùng AZ. Các tính năng topology-aware routing/traffic distribution, khi dùng và được hỗ trợ, cần kiểm tra hành vi khi endpoint của một zone hết sẵn sàng; trong sự cố, khả năng failover quan trọng hơn mong muốn giữ locality bằng mọi giá.

### 7.2. PVC có thể khóa Pod vào một zone

Đối với nhiều loại block storage đám mây, volume là tài nguyên **theo zone**. PersistentVolume có thể có `nodeAffinity` cố định và không thể gắn trực tiếp sang Node ở zone khác. Khi AZ chứa volume hỏng, scheduler có thể báo `volume node affinity conflict` hoặc Pod không hoàn thành attach/mount.

Kiểm tra:

```bash
kubectl -n demo get pvc
kubectl -n demo describe pvc <claim-name>
kubectl get pv
kubectl get storageclass
kubectl get storageclass <storage-class-name> -o yaml
```

StorageClass có `volumeBindingMode: WaitForFirstConsumer` giúp chọn/provision volume gắn với topology của Node khi tạo workload mới, nhưng **không tự biến một volume đã chứa dữ liệu thành dữ liệu đa zone**. Volume `ReadWriteOnce` của một Node/zone cũng không tự cho phép nhiều Pod ở những zone khác ghi đồng thời.

Đối với StatefulSet/database, cần thiết kế **replication ở tầng dữ liệu** hoặc dùng dịch vụ storage/database thực sự hỗ trợ HA đa zone. Cần xét leader election, replica lag, quorum, fencing, backup và thủ tục phục hồi. **Không xóa PVC/PV hay đổi reclaim policy để “chuyển zone” khi chưa đánh giá nguy cơ mất dữ liệu.**

### 7.3. Thành phần khác cũng phải vượt qua sự cố zone

- **Ingress/load balancer:** nhiều backend ở các zone còn sống; health check phải phản ánh ứng dụng thật sự phục vụ.
- **DNS/CoreDNS và CNI:** số replica và placement hợp lý; không để tất cả Pod của dịch vụ hạ tầng quan trọng ở một Node/zone.
- **HPA/Node autoscaling:** HPA tăng Pod mong muốn, còn Node autoscaler (nếu có) mới tăng capacity Node. Autoscaler không bảo đảm có thể bổ sung Node nếu zone thiếu quota, địa chỉ IP, VM capacity hoặc vướng affinity/taints.
- **Network và quota:** phân tán AZ có thể tạo độ trễ, băng thông và phí truyền dữ liệu liên zone; tính năng HA cũng phải nằm trong ngân sách.
- **Registry, secrets và chứng chỉ:** Pod tạo lại trong zone khác phải pull image, nhận config/secret và truy cập dependency thành công.

## 8. Multi-cluster: chọn active-passive hay active-active

Multi-cluster không định nghĩa sẵn cách ứng dụng sử dụng các cluster. Hai chiến lược phổ biến:

| Mô hình | Cách phục vụ | Điểm mạnh | Thách thức |
|---|---|---|---|
 **Active-passive / primary-standby** | Cluster chính nhận traffic; cluster phụ chuẩn bị sẵn để chuyển sang khi cần | Đơn giản hơn về ghi dữ liệu, chuyển đổi có thể được kiểm soát | Cần warm capacity, health check, diễn tập failover, đảm bảo standby thực sự chạy được |
 **Active-active** | Nhiều cluster cùng nhận traffic; traffic manager phân phối theo locality, trọng số hoặc health | Có thể phục vụ đa region, giảm latency khách hàng và tăng tính linh hoạt khi một cluster giảm tải | Phức tạp về consistency, session, giao dịch, ghi dữ liệu, phân vùng và tránh split-brain |

### 8.1. Active-passive thực tế cần những gì?

Một standby cluster chỉ có YAML Deployment giống primary nhưng không có image, secret, quota, hạ tầng mạng hoặc bản sao dữ liệu sẵn sàng thì **chưa phải phương án DR đã kiểm chứng**.

Cần xác định:

1. **Standby nóng hay ấm?** Có bao nhiêu Pod/Node chạy thường trực, thời gian scale lên đủ công suất là bao lâu?
2. **Traffic chuyển thế nào?** DNS failover, global load balancer hay API gateway; phụ thuộc health check, cache DNS, TTL và connection hiện hữu.
3. **Dữ liệu có sẵn không?** Replication lag, khả năng đọc/ghi, service endpoints, secret và certificate.
4. **Quyền vận hành:** ai được kích hoạt failover, quyền RBAC/IAM ở cluster phụ có đủ và được kiểm tra định kỳ không?
5. **Đường trở về:** khi primary hồi phục, làm sao tránh ghi hai nơi, đồng bộ dữ liệu và thực hiện failback an toàn?

Một chiến lược **cold standby** (gần như chưa chạy) tiết kiệm chi phí hơn nhưng RTO có thể lớn vì cần provision cluster/Node, registry, networking và workload; không nên dùng RTO “vài phút” khi chưa diễn tập đo thực tế.

### 8.2. Active-active không chỉ là nhân đôi Deployment

Khi cả hai cluster đều nhận request ghi:

- Hai backend có thể xử lý cùng một giao dịch sau retry/failover; cần **idempotency key**, ràng buộc uniqueness và quy tắc de-duplicate.
- Giao dịch, session, cart, token và cache có thể cần storage chung hoặc replication; một user chuyển region có thể mất phiên nếu state chỉ ở local memory.
- Nếu hai region cùng nhận write nhưng mất kết nối, cần chính sách **consistency vs availability**: cho phép ghi ở cả hai nơi có thể phát sinh xung đột dữ liệu.
- Để tránh **split-brain**, cần cơ chế leader/fencing hoặc ownership rõ ràng khi một primary cũ hồi phục.
- Database, queue và các hệ thống có trạng thái phải hỗ trợ topology dự định; Kubernetes không tự cung cấp consensus cho dữ liệu nghiệp vụ.

Active-active phù hợp khi cả **ứng dụng và dữ liệu** được thiết kế cho nó. Không nên chỉ nhân đôi manifest của một StatefulSet hoặc database single-primary rồi cho hai cluster cùng ghi vào một tài nguyên.

## 9. Traffic steering và khám sức khỏe dịch vụ

Đối với multi-cluster, đặt cùng tên `Service` và `Ingress` trong hai cluster chỉ tạo **hai tập endpoint độc lập**. Cần một lớp điều hướng traffic:

```text
Client
   |
Global DNS / GSLB / global load balancer / gateway
   |                                     |
   | kiểm tra health của ứng dụng         | chính sách failover/weight
   v                                     v
Ingress/LB cluster A                 Ingress/LB cluster B
   |                                     |
Service -> ready Pods                Service -> ready Pods
```

Ba cấp độ health khác nhau:

1. **Control plane health:** API Server có đáp ứng yêu cầu quản trị không?
2. **Cluster/workload health:** Pod Ready, Service có endpoint và Ingress còn nhận traffic không?
3. **End-to-end service health:** request thực sự đi qua auth, backend, database và hoàn thành chức năng người dùng cần không?

Không nên chỉ chuyển traffic dựa trên `kubectl get pods` hoặc HTTP 200 của một trang tĩnh nếu phần lớn API đã mất database. Health check end-to-end phải đủ đại diện nhưng **không gây tác động ghi dữ liệu** hoặc tải quá lớn.

### DNS failover không tức thời

DNS TTL chỉ là một phần của thời gian chuyển đổi; resolver cache, connection pooling, client giữ kết nối cũ, proxy và load balancer có thể kéo dài quá trình. Global load balancer có cơ chế chuyển tuyến nhanh hơn trong một số kiến trúc, nhưng vẫn phụ thuộc health-check interval, threshold, backend readiness, TLS/certificate và mạng.

Khi tính RTO, phải cộng cả thời gian phát hiện lỗi, quyết định kích hoạt, chuyển hướng, khởi động thêm Pod/Node, phục hồi dữ liệu và kiểm chứng ứng dụng. **Một record DNS trỏ sang cluster B không chứng minh DR hoàn tất.**

## 10. Dữ liệu quyết định RPO và nhiều khi quyết định cả RTO

Hai chỉ tiêu cần phân biệt:

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để phục hồi dịch vụ sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian tối đa chấp nhận, ví dụ có thể phải chấp nhận mất các giao dịch chưa replicate trong một khoảng thời gian.

Đây là **mục tiêu thiết kế và kiểm chứng**, không phải thuộc tính có sẵn của `Deployment`, `Service` hay `topologySpreadConstraints`.

Ví dụ yêu cầu hệ thống đặt hàng:

| Điều kiện | Mục tiêu mẫu | Điều phải kiểm chứng |
|---|---|---|
 Một zone mất | Dịch vụ còn hoạt động với công suất tối thiểu | Replica/DB còn sống, latency và lỗi request trong SLO |
 Một region mất | Phục hồi qua region dự phòng theo RTO của nghiệp vụ | Route, standby capacity, DNS/LB, cert, secret, DB failover |
 Mất giao dịch sau failover | RPO theo hợp đồng nghiệp vụ | Replication lag, cơ chế acknowledge write, snapshot/log recovery |
 Primary hồi phục | Không nhân đôi giao dịch hoặc ghi hai primary | Fencing, idempotency, thứ tự failback và data reconciliation |

Một cơ chế **replication bất đồng bộ** thường có độ trễ và có thể mất các write chưa chuyển sang nơi dự phòng khi primary mất; RPO thực tế phụ thuộc lag và thời điểm sự cố. **Replication đồng bộ** có thể giảm nguy cơ mất dữ liệu đã xác nhận nhưng tăng độ trễ/chi phí và có thể ảnh hưởng khả dụng khi liên kết mạng bị phân vùng. Không tuyên bố `RPO = 0` trừ khi đã xác minh toàn bộ đường ghi và semantics của database/queue.

Backup và replication có mục đích khác nhau: replication có thể **sao chép cả thao tác xóa nhầm hoặc dữ liệu bị hỏng**. Vẫn cần snapshot/backup được kiểm tra restore, retention phù hợp và quy trình khôi phục bản sao sạch.

## 11. Multi-cluster làm tăng độ phức tạp vận hành

### 11.1. Đồng bộ cấu hình nhưng tránh lỗi lan đồng loạt

Sử dụng GitOps/IaC hoặc pipeline thống nhất để khai báo version, manifests, admission policy, CRD, storage class và quota theo từng cluster. Tuy vậy, **triển khai cùng một thay đổi lỗi lên tất cả cluster trong cùng thời điểm** có thể phá vỡ giá trị cách ly của multi-cluster.

Một chuỗi phát hành an toàn có thể là:

1. Kiểm tra manifest/schema và quyền trên môi trường staging.
2. Cập nhật cluster A hoặc một tỷ lệ traffic nhỏ, quan sát metric lỗi, độ trễ, sức khỏe Pod/Ingress.
3. Giữ cửa sổ quan sát có tiêu chí dừng rõ ràng trước khi cập nhật cluster B.
4. Khi mọi điều kiện đạt, tăng traffic hoặc triển khai phiên bản mới ở cluster còn lại.
5. Giữ khả năng rollback độc lập; với schema database, thiết kế tương thích giữa phiên bản cũ và mới trong thời gian chuyển đổi.

Nên phân biệt **config chung** (mẫu deployment, policy bắt buộc) và **config riêng** (cluster name, vùng, replica, storage class, endpoint, credentials). Đồng bộ phải có kiểm soát để tránh drift, nhưng một phần biệt lập là chủ đích để giảm blast radius.

### 11.2. Security và identity

Mỗi cluster có RBAC, Admission, namespace, service account và audit pipeline riêng. Danh tính người dùng hoặc workload identity từ nhà cung cấp có thể được quản lý chung, tạo ra **shared dependency**. Cần:

- Phân quyền truy cập API theo cluster, namespace và vai trò; có tài khoản break-glass được quản trị.
- Không sao chép thẳng cluster-admin token hoặc kubeconfig vào mọi pipeline.
- Quản lý secret/certificate ở từng region/cluster, kiểm tra khả năng phục hồi khi secret manager chính gặp sự cố.
- Xác minh NetworkPolicy, egress, private endpoint và CNI không tạo đường nối ngoài ý muốn giữa các miền.
- Có audit log và lịch thay đổi để biết ai chuyển traffic, thay policy hay scale workload.

### 11.3. Network và các phụ thuộc dùng chung

Trước khi tuyên bố hai cluster độc lập, liệt kê dependency:

| Phụ thuộc | Câu hỏi cần trả lời |
|---|---|
 Database / message broker | Cả hai cluster có cùng phụ thuộc một region/endpoint không? |
 Registry và artifact | Region dự phòng có pull được đúng image/tag/digest nếu nơi chính hỏng không? |
 DNS / global traffic manager | Bản thân traffic manager có HA và được kiểm tra failover không? |
 Secrets / identity / KMS | Region hoặc cluster dự phòng có giải mã/đăng nhập được khi dịch vụ chính mất không? |
 Observability / incident response | Khi cluster A hỏng, vẫn nhìn thấy log/metric của A và B qua kênh độc lập không? |
 CI/CD / GitOps | Có thể triển khai hotfix lên cluster B nếu cluster A hoặc pipeline chính mất không? |
 External APIs / payments / notifications | Hai cluster có dùng cùng endpoint/định danh/rate limit hoặc cùng nơi lưu state không? |

Multi-cluster có ý nghĩa khi các **điểm lỗi chung quan trọng đã được quản lý**, không chỉ vì có nhiều API endpoint.

## 12. Observability: phải gắn thêm nhãn cluster, region và zone

Ở một cluster multi-AZ, giám sát nên tách theo zone và Node: `Ready` Node, số Pod Ready/Available, `Pending` do scheduler, CPU/memory requests so với allocatable, HPA target, network error, PVC và storage. Ở nhiều cluster, cần nhìn thêm **tổng sức khỏe dịch vụ xuyên cluster**, cùng các phép đo riêng cho từng cluster để phát hiện bất cân xứng.

Metric từ kube-state-metrics phản ánh trạng thái Kubernetes; Metrics Server phục vụ usage gần hiện tại; Prometheus/TSDB giữ lịch sử để cảnh báo. Nhãn `cluster` và `region` trong dữ liệu tập trung **không nhất thiết là nhãn mặc định của mọi exporter**: collector/scrape/remote-write phải gắn nhãn nhất quán để tránh trộn metric của hai cluster có namespace/Pod cùng tên.

### Dashboard nên có

| Câu hỏi | Chỉ số hoặc phép đo |
|---|---|
 Người dùng có còn được phục vụ? | Success rate, HTTP 5xx, p95/p99 latency, throughput theo cluster và tổng thể |
 Cluster nào đang thực sự nhận traffic? | Request rate, backend health, global LB/DNS routing |
 Replica có phân bố qua nhiều zone? | Pod Ready/Available theo cluster, region, zone; Node topology |
 Một zone đã mất chưa? | Node Ready, EndpointSlice, Pod phase, số endpoint còn sẵn sàng |
 Có thể scale lại workload không? | Allocatable/requests, Unschedulable Pods, autoscaler errors, quota |
 Failover dữ liệu đến đâu? | Replication lag, leader/quorum, write availability, DB error |
 Control plane có cho phép khôi phục? | API latency/error, scheduler/controller health, admission webhook |
 Disaster recovery có đúng mục tiêu? | Thời gian detect, redirect, warm-up, recovery, RPO thực tế |

Ví dụ ý tưởng PromQL, **chỉ dùng khi pipeline đã gắn nhãn `cluster` và thu kube-state-metrics tương ứng**:

```promql
# Replica Available của từng Deployment trong mỗi cluster.
sum by (cluster, namespace, deployment) (
  kube_deployment_status_replicas_available{namespace="demo"}
)
```

```promql
# Chênh lệch desired / available cho Deployment web theo cluster.
sum by (cluster, namespace, deployment) (
  kube_deployment_spec_replicas{namespace="demo", deployment="web"}
)
-
sum by (cluster, namespace, deployment) (
  kube_deployment_status_replicas_available{namespace="demo", deployment="web"}
)
```

Nếu hai cluster cùng sử dụng nhãn `namespace="demo", deployment="web"` nhưng pipeline **không có nhãn cluster**, việc aggregate có thể che đi cluster bị lỗi. Nếu metrics biến mất do Prometheus target xuống, đừng coi giá trị thiếu là số replica bằng 0; thiết kế cảnh báo cho cả **mất dữ liệu giám sát**.

Với người dùng cuối, một cluster Healthy nhưng global LB không định tuyến traffic đến nó vẫn có thể làm dịch vụ gián đoạn. Theo dõi SLO từ ngoài và thực hiện synthetic check với luồng nghiệp vụ đủ đại diện.

## 13. Khi nào nên chọn mô hình nào?

Không có công thức “HA = luôn multi-cluster”. Chọn theo **blast radius cần giảm** và năng lực vận hành.

| Nhu cầu | Điểm khởi đầu hợp lý | Điều kiện bổ sung |
|---|---|---|
 Chịu mất một Node hoặc AZ trong một region | **Multi-AZ cluster** với placement, PDB, capacity và data HA | Control plane HA, LB, storage/DB nhiều AZ |
 Cô lập nâng cấp control plane, admission policy hoặc sai cấu hình cluster | **Multi-cluster**, có thể cùng region nếu mục tiêu chỉ cấp cluster | Deployment theo từng đợt và traffic steering |
 Phục hồi khi toàn region mất | **Multi-cluster xuyên region** hoặc một kiến trúc DR tương đương | Replication dữ liệu, routing, dependencies, RTO/RPO được đo |
 Phục vụ người dùng đa khu vực với latency thấp | **Multi-region**, thường nhiều cluster | Dữ liệu locality, conflict resolution và chi phí mạng |
 Ứng dụng nhỏ, stateless, SLO vừa phải | Thường bắt đầu với **một cluster multi-AZ** | Tránh chi phí và gánh nặng chưa cần thiết của nhiều cluster |
 Nghiệp vụ quan trọng, cần nhiều miền cách ly | Cân nhắc **multi-AZ bên trong từng cluster + multi-cluster** | Diễn tập cả zone failure, cluster failure và region failure |

Thực tế, hai mô hình thường **bổ sung nhau**: cluster A ở region 1 có nhiều AZ, cluster B ở region 2 cũng có nhiều AZ. Multi-AZ giúp mỗi cluster chịu lỗi Node/zone; multi-cluster giúp tạo ranh giới để chuyển vùng hoặc tách tác động của thay đổi quản trị. Hai mô hình cũng bổ sung **chi phí và rủi ro phức tạp**, nên phải gắn trực tiếp với yêu cầu nghiệp vụ.

## 14. Thực hành: khảo sát an toàn trước khi thiết kế failover

Các lệnh sau **chỉ đọc** trạng thái và phù hợp để khảo sát trong namespace được phép. Dùng tên context/namespace thực tế; ví dụ `cluster-a`, `cluster-b` không phải mặc định Kubernetes.

### Bài A — một cluster đã multi-AZ chưa?

```bash
kubectl config current-context

# Có Node ở bao nhiêu zone? Không dựa vào tên Node để suy đoán.
kubectl get nodes -L topology.kubernetes.io/zone

# Các Pod của ứng dụng nằm ở Node nào?
kubectl -n demo get pods -l app=web -o wide

# Deployment muốn bao nhiêu replica và sẵn sàng bao nhiêu?
kubectl -n demo get deployment web -o wide
kubectl -n demo describe deployment web

# Kiểm tra PDB và tình trạng storage.
kubectl -n demo get pdb
kubectl -n demo get pvc
kubectl get storageclass
```

Ghi vào bảng khảo sát: tên zone, số Node Ready, số replica Ready, resources còn có thể phân bổ, PDB, PV/PVC topology và đường vào từ load balancer. Sau đó đặt giả định “AZ-a biến mất”: còn bao nhiêu Pod có thể phục vụ **ngay lập tức**, bao nhiêu Pod cần được scheduling lại và phải đáp ứng điều kiện nào?

### Bài B — hai cluster có thật sự độc lập?

```bash
# Liệt kê context đã cấu hình cục bộ.
kubectl config get-contexts -o name

# Đọc từng cluster; chỉ dùng khi có quyền và context tồn tại.
kubectl --context cluster-a get nodes -L topology.kubernetes.io/zone
kubectl --context cluster-b get nodes -L topology.kubernetes.io/zone

kubectl --context cluster-a -n demo get deployment web
kubectl --context cluster-b -n demo get deployment web

kubectl --context cluster-a -n demo get pods -l app=web -o wide
kubectl --context cluster-b -n demo get pods -l app=web -o wide

kubectl --context cluster-a -n demo get services,endpointslices
kubectl --context cluster-b -n demo get services,endpointslices
```

Xác minh hai context trỏ đến **hai API Server/cluster riêng**, không chỉ là hai namespace hoặc hai user trên cùng cluster. Khả năng phân biệt bằng endpoint API cần đối chiếu với cấu hình/ID cluster đáng tin cậy; hai endpoint có thể đi qua cùng một load balancer và một cluster. Tiếp tục hỏi: mỗi cluster có DNS/LB nào, nơi lưu dữ liệu nào, dùng chung IAM/KMS/registry không, ai có quyền kích hoạt failover, và bao lâu có thể xử lý traffic thực?

### Bài C — lập một bản kiểm thử chuyển vùng

Không cần thực sự làm tắt AZ để rút ra thiết kế ban đầu. Trong staging, có thể diễn tập có kiểm soát như drain **một Node thử nghiệm** hoặc tạm ngừng nhận traffic ở một backend đã được chuẩn bị. Nhưng drain một Node **không tương đương** mất cả AZ, và tắt traffic một endpoint **không chứng minh** region failover đã hoàn thiện.

Một bản diễn tập thực chất cần ghi:

| Mốc | Cần đo/ghi |
|---|---|
 `T0` – bắt đầu sự cố giả lập | Hình thức sự cố, zone/cluster/region được mô phỏng |
 Phát hiện lỗi | Mất bao lâu để health check/alert phát hiện |
 Quyết định failover | Manual hay automatic; cơ chế chống flapping |
 Chuyển traffic | Route được thay đổi ra sao, bao lâu đến người dùng |
 Khôi phục capacity | Pod/Node/DB ở nơi dự phòng có đủ công suất không |
 Xác minh dữ liệu | RPO đo được, giao dịch có thất lạc/trùng lặp không |
 Phục hồi dịch vụ | End-to-end success rate/latency ổn định lúc nào |
 Failback | Điều kiện an toàn để quay lại, cách chống split-brain |

Nếu không có khả năng thử destructive fault trong staging, có thể diễn tập read-only tabletop với các metric/sự cố lịch sử và cập nhật runbook. Đừng tự tạo sự cố trên cluster sản xuất chỉ để kiểm chứng một manifest.

## 15. Runbook phản ứng khi mất một AZ so với mất một cluster

### 15.1. Khi nghi ngờ mất một Availability Zone

1. **Xác định ảnh hưởng người dùng:** kiểm tra error rate, latency và backend health; không chỉ dựa vào `kubectl get nodes`.
2. **Kiểm tra Node/zone:** Node `NotReady`, Pod Pending, Event scheduling, số Available replicas theo zone; đối chiếu cloud status nếu có.
3. **Đánh giá capacity còn lại:** phần traffic dồn sang các zone khỏe, request/limit, queue và DB capacity; kiểm tra HPA và Node autoscaler.
4. **Kiểm tra dữ liệu:** volume có bị khóa zone không, replica DB/quorum còn đủ không, storage failover có sẵn không.
5. **Đánh giá hướng xử lý:** nếu còn đủ khả năng phục vụ thì ổn định và theo dõi; nếu thiếu, mở rộng pool ở zone phù hợp hoặc chuyển workload/traffic theo kế hoạch đã phê duyệt.
6. **Xác minh hồi phục:** số endpoint Ready, SLO và giao dịch thực tế. Tránh scale xuống hoặc xóa PVC chỉ để xóa trạng thái Pending.

### 15.2. Khi một cluster hoặc cả region không còn phục vụ

1. **Phân biệt API outage và data-plane outage:** API của cluster A có thể lỗi nhưng các Pod còn phục vụ; quyết định failover dựa vào khả năng phục vụ và rủi ro, không phải một probe đơn độc.
2. **Xác minh cluster B độc lập và khỏe:** API, Ingress, endpoint Ready, capacity, dependency, secret và đường vào từ bên ngoài.
3. **Đánh giá trạng thái dữ liệu:** replication lag, RPO dự kiến, primary ownership, fencing và khả năng viết an toàn.
4. **Kích hoạt traffic failover** theo runbook/approval cần thiết; theo dõi health check, thời gian propagation, traffic thực nhận và tỷ lệ lỗi.
5. **Bảo đảm capacity và giám sát:** tăng replica/Node trong giới hạn được phép nếu cần; theo dõi tải database/queue và các request retry.
6. **Không tự động failback** khi cluster A vừa hồi phục: kiểm tra dữ liệu, drift, phiên bản ứng dụng và nguy cơ hai primary cùng nhận write.
7. **Ghi lại RTO/RPO thực tế**, sự cố shared dependency và cập nhật diễn tập.

Không xóa cluster, PV hoặc DB của primary khi chưa có chiến lược phục hồi dữ liệu. Một thao tác failover có thể gây **mất hoặc trùng giao dịch** nếu routing và data ownership không được thiết kế chặt chẽ.

## 16. Tình huống phân tích

### Tình huống A — sáu Pod, ba zone, nhưng ứng dụng vẫn ngừng

Một Deployment có sáu Pod chia đều ba AZ. Khi AZ-a mất, bốn Pod còn lại Running nhưng request đặt hàng trả HTTP 500.

**Vì sao có thể xảy ra?** Database primary nằm trong AZ-a mà không có replication/failover phù hợp; hoặc Service backend chính đang phụ thuộc một hệ thống trong zone đã hỏng. Kubernetes phân tán **web Pod** thành công nhưng chưa phân tán **dữ liệu và dependency**. Cần đo giao dịch end-to-end, kiểm tra DB/queue, hệ thống mạng và replication. **Thêm web Pod không tự sửa một database đang mất khả dụng.**

### Tình huống B — hai cluster nhưng cùng một region

Cluster A và B đều ở region R1, mỗi cluster có API Server và controller riêng. Cluster A gặp lỗi admission webhook, không thể tạo/sửa Deployment. Cluster B vẫn triển khai bình thường.

**Nhận xét:** Thiết kế đã cách ly một số rủi ro **cấp cluster**; có thể chuyển phần traffic nếu backend/data đáp ứng. Nhưng khi cả R1 bị lỗi, **cả A và B đều có thể mất**. Để đáp ứng region-DR phải có thực thể hoạt động ở region độc lập và các dependency không còn tập trung hoàn toàn tại R1.

### Tình huống C — hai region nhưng chung một database

Web Pod ở region R1 và R2 đều khỏe. Global load balancer chuyển toàn bộ traffic sang R2 khi R1 mất. Tuy vậy, cả hai cụm đều dùng database duy nhất ở R1.

**Nhận xét:** R2 thiếu dữ liệu để phục vụ write, nên **RTO theo nghiệp vụ không đạt**, dù Ingress trả 200 ở endpoint `/health`. Cần database HA/DR, replication, chính sách leader và health check có ý nghĩa nghiệp vụ.

### Tình huống D — active-active và sự cố mạng phân vùng

Hai cluster ở hai region cùng nhận request ghi. Liên kết replication mất trong khi cả hai Ingress vẫn hoạt động.

**Nguy cơ:** Cùng một đơn hàng có thể được xử lý hai lần, hoặc dữ liệu ghi ở hai nơi xung đột. Cần quyết định quyền ghi khi phân vùng: leader/fencing, consistent routing, idempotency, xử lý conflict và cách reconciliation sau kết nối phục hồi. **Không thể giải quyết bài toán nhất quán chỉ bằng Service hoặc HPA.**

### Tình huống E — zone mất nhưng Pod không được tái schedule

Zone-a mất; các Pod vốn chạy ở đây bị thay thế bằng Pod Pending. Scheduler báo `volume node affinity conflict` hoặc `didn't match Pod's topology spread constraints`.

**Nhận xét:** Nút thắt có thể là volume gắn zone hoặc constraint cứng khi số domain còn lại giảm; cần xem `describe pod`, PV nodeAffinity, StorageClass, Node labels, `topologySpreadConstraints` và capacity của zone sống. Không nên giảm requests hoặc xóa volume khi Event đã chỉ rõ nguyên nhân khác.

## 17. Hiểu lầm cần tránh

| Nhận định | Sửa lại cho đúng |
|---|---|
 “Có ba AZ tức là có ba cluster.” | Không. Một cluster có thể trải ba AZ và vẫn dùng một miền API/controller. |
 “Hai cluster luôn chống được lỗi region.” | Chỉ khi được bố trí ở các miền lỗi độc lập và traffic/data/dependency có phương án failover tương ứng. |
 “Sáu replica chạy đủ ba zone là HA hoàn chỉnh.” | Còn cần capacity, Service/LB, readiness, storage, database và các dependency. |
 “PDB ngăn Pod chết khi một AZ mất.” | PDB chủ yếu điều tiết voluntary disruption qua eviction; không ngăn lỗi hạ tầng. |
 “Topology spread luôn bảo đảm mỗi zone đúng bằng nhau.” | Scheduler còn xét capacity, constraint, eligibility; `DoNotSchedule` có thể làm Pod Pending. |
 “PVC có WaitForFirstConsumer thì dữ liệu tự di chuyển qua AZ.” | Binding mode giúp chọn volume/Node lúc provision; không tự replicate dữ liệu hiện có. |
 “Thêm cluster B là tự có global Kubernetes Service.” | Cần thiết kế multi-cluster discovery/traffic steering; Service mặc định có phạm vi cluster. |
 “DNS failover đổi record là xong.” | Resolver cache, kết nối cũ, health, dữ liệu và warm capacity quyết định RTO thực. |
 “Active-active chỉ cần chạy cùng manifest ở hai cluster.” | Cần giải quyết nhất quán, transaction, split-brain và data locality. |
 “RPO bằng 0 vì có replication.” | Phải kiểm chứng semantics của write acknowledgement, replication, failover và khôi phục. |
 “Một control plane hỏng thì mọi Pod đang chạy ngừng ngay.” | Data plane hiện hữu có thể còn hoạt động; nhưng reconciliation/scaling bị ảnh hưởng. |
 “Nếu cả hai cluster Healthy thì dịch vụ chắc chắn Healthy.” | Shared DB, DNS, KMS, identity và lỗi cấu hình đồng loạt vẫn có thể ngắt dịch vụ. |

## 18. Tự kiểm tra

**1.** Cluster có Node ở ba AZ, nhưng API Server/etcd tự quản lý chỉ nằm trên một Node của AZ-a. Có thể gọi thiết kế này là đã chống lỗi AZ cho toàn cluster không?  
**Đáp án:** Không. Worker Pod có thể phân tán, nhưng control plane/storage quản trị còn là điểm lỗi đơn. Phải xác minh HA control plane và quorum, không chỉ đếm Node zone.

**2.** Deployment sáu replica được chia đều ba zone; mất một zone còn bốn Pod Ready. Có thể kết luận dịch vụ đạt SLO?  
**Đáp án:** Chưa. Phải xác minh khả năng chịu tải, LB/Service routing, database, queue và error rate/latency end-to-end.

**3.** Hai cluster độc lập chạy trong một region. Lợi ích chính và giới hạn là gì?  
**Đáp án:** Tăng cách ly lỗi cấp cluster như upgrade/admission/config; vẫn có thể cùng mất trong sự cố cấp region.

**4.** Khi Pod dùng PVC gắn vùng A bị thay thế ở zone B, Event `volume node affinity conflict`. Thêm CPU cho Node zone B có giúp không?  
**Đáp án:** Không giải quyết ràng buộc topology của volume. Cần thiết kế dữ liệu/volume có thể phục vụ ở vùng phù hợp hoặc phương án khôi phục/migrate được kiểm soát.

**5.** Vì sao PDB `minAvailable: 4` không bảo đảm zone failure luôn còn ít nhất bốn Pod?  
**Đáp án:** PDB không ngăn các sự cố involuntary như mất zone. Số Pod còn lại còn phụ thuộc phân bố thực tế và mức độ lỗi.

**6.** Active-passive có RTO mục tiêu 10 phút nhưng standby cluster chưa có Node và replica dữ liệu cần 25 phút để khôi phục. Thiết kế có đạt mục tiêu không?  
**Đáp án:** Không theo thông tin hiện có. Phải tăng mức chuẩn bị ở standby, cải thiện data recovery/traffic và diễn tập để đo RTO thực.

**7.** Khi cả hai cluster cùng dùng một hệ thống quản lý secret trong region chính, multi-cluster có loại bỏ hoàn toàn rủi ro region outage không?  
**Đáp án:** Không. Secret/identity là shared dependency; cần thiết kế và kiểm chứng khả năng hoạt động tại region phụ khi nơi chính không khả dụng.

**8.** Một team muốn active-active cho hệ thống thanh toán có thao tác ghi. Hai câu hỏi bắt buộc trước khi triển khai?  
**Gợi ý:** Quyền ghi và consistency khi liên kết region bị phân vùng được giải quyết thế nào? Làm sao chống retry trùng giao dịch, xử lý conflict và failback an toàn?

## 19. Ghi nhớ khi vận hành

- **Multi-AZ** giải quyết chủ yếu failure domain của Node/zone trong **một cluster**; cần xác minh HA control plane, placement, storage, ingress và năng lực dự phòng.
- **Multi-cluster** tạo các miền API/điều phối độc lập; chỉ trở thành **multi-region DR** khi bố trí các cluster ở region tách biệt và có traffic, dữ liệu, dependency cùng runbook tương ứng.
- **Không có HA từ manifest đơn lẻ.** `replicas`, `topologySpreadConstraints`, PDB, HPA và autoscaler đều cần điều kiện hạ tầng thực tế để phát huy tác dụng.
- **Sự cố dữ liệu thường chi phối kết quả**: RTO/RPO, quorum, volume topology, replication, transaction và split-brain phải được thiết kế theo nghiệp vụ.
- **Chỉ diễn tập mới chứng minh khả năng phục hồi**: theo dõi SLO người dùng, đo thời gian chuyển traffic, khôi phục capacity, mất dữ liệu và quy trình failback.

### Tài liệu tham khảo

- [Kubernetes — Running in Multiple Zones](https://kubernetes.io/docs/setup/best-practices/multiple-zones/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Configure Pod Disruption Budget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
