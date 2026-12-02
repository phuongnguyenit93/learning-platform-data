# So sánh Kubernetes, Docker Swarm và Nomad ở mức mô hình điều phối

Kubernetes, Docker Swarm và Nomad đều giúp triển khai workload trên một nhóm máy, theo dõi trạng thái mong muốn và xử lý một phần công việc vận hành như scheduling, restart, rollout và service discovery. Tuy nhiên, chúng khác nhau ở mô hình tài nguyên, mức độ tích hợp, hệ sinh thái và lượng thành phần mà đội vận hành cần tự lựa chọn.

Kubernetes cung cấp một nền tảng điều khiển ứng dụng có khả năng mở rộng rất rộng thông qua API objects, controllers và extensions. Docker Swarm tập trung vào mô hình service/task tích hợp trong Docker Engine, với cách khai báo và vận hành tương đối gọn. Nomad là scheduler/orchestrator đa loại workload, dùng job/group/task/allocation và thường được kết hợp với các công cụ như Consul và Vault khi cần discovery, service networking hoặc secrets workflow nâng cao.

Không có nền tảng tốt nhất cho mọi tổ chức. Cần chọn dựa trên loại workload, quy mô, yêu cầu vận hành, mức độ phức tạp chấp nhận được, kỹ năng đội ngũ và các hệ thống đã có.

## 1. Điều phối workload giải quyết vấn đề gì?

Khi chạy một container trực tiếp trên một máy, người vận hành phải tự chọn máy, khởi động container, kiểm tra sức khỏe, nối mạng, cấp lưu trữ và khởi động lại khi lỗi. Khi số máy và số workload tăng, các thao tác này cần được tự động hóa.

Một hệ thống điều phối thường phải giải quyết các việc:

- **Khai báo trạng thái mong muốn:** ứng dụng nào cần chạy, bao nhiêu bản sao, tài nguyên bao nhiêu và ràng buộc placement nào.
- **Scheduling:** chọn node phù hợp dựa trên CPU, memory, thiết bị, nhãn, topology và các ràng buộc.
- **Reconciliation:** so sánh trạng thái thực tế với trạng thái mong muốn rồi tạo, thay thế hoặc dừng workload.
- **Health và self-healing:** phát hiện container hoặc node có vấn đề, restart task hoặc tạo bản sao thay thế.
- **Rollout và rollback:** thay phiên bản có kiểm soát, theo dõi khả năng sẵn sàng và quay lại khi triển khai thất bại.
- **Service discovery và networking:** giúp client tìm endpoint của workload và chuyển traffic tới endpoint phù hợp.
- **Storage:** gắn volume và quản lý vòng đời dữ liệu khi workload được chuyển node hoặc khởi động lại.
- **Security và governance:** xác thực, phân quyền, giới hạn tài nguyên và kiểm soát cấu hình workload.
- **Observability:** cung cấp trạng thái, sự kiện, log và metric để người vận hành chẩn đoán.

Ba nền tảng đều xử lý phần lớn các nhu cầu này, nhưng không nhất thiết bằng cùng một thành phần hoặc cùng một mức tích hợp.

## 2. Ba mô hình kiến trúc

### Kubernetes: API objects và controllers

Kubernetes dùng API server làm cổng quản lý cluster. Người dùng khai báo các object như Pod, Deployment, StatefulSet, Job và Service. Các controller liên tục quan sát API và so sánh trạng thái thực tế với trạng thái mong muốn. Scheduler gán Pod chưa có node vào node phù hợp. Kubelet trên mỗi node nhận Pod được giao và yêu cầu container runtime chạy container.

Mô hình khái quát:

~~~mermaid
flowchart TB
    U[User / GitOps] --> API[Kubernetes API Server]
    API <--> ETCD[(etcd)]
    API --> CTRL[Controllers]
    API --> SCH[Scheduler]
    CTRL <--> API
    SCH --> API
    API <--> KL[Kubelet trên node]
    KL --> CR[Container Runtime]
    CR --> POD[Pod]
~~~

Điểm nổi bật là mô hình API có thể mở rộng: CRD cho phép bổ sung loại tài nguyên; controller tùy biến có thể tự động hóa một quy trình riêng; admission policy kiểm tra object trước khi được lưu. Cùng với đó là nhiều khái niệm và thành phần cần học, cấu hình và vận hành.

### Docker Swarm: service và task

Docker Swarm mode được tích hợp trong Docker Engine. Một cluster có manager và worker. Manager duy trì trạng thái cluster, nhận khai báo service, lập lịch task và phân phối task tới node. Manager sử dụng cơ chế consensus dựa trên Raft để duy trì trạng thái quản trị; worker thực thi task được giao. Manager cũng có thể chạy workload nếu cấu hình cho phép.

Người vận hành khai báo service với số replica, image, port, network, volume và chính sách update. Một service được manager chuyển thành các task cụ thể trên node. Nếu task hoặc node gặp lỗi, Swarm cố gắng đưa số task đang chạy trở lại trạng thái mong muốn.

~~~mermaid
flowchart TB
    U[Docker CLI / Stack file] --> M[Swarm Managers]
    M <--> R[(Raft state)]
    M --> W1[Worker node 1]
    M --> W2[Worker node 2]
    M --> W3[Worker node 3]
    W1 --> T1[Service tasks]
    W2 --> T2[Service tasks]
    W3 --> T3[Service tasks]
~~~

Swarm có mô hình service/task dễ tiếp cận với đội đã quen Docker. Số khái niệm nền tảng ít hơn Kubernetes, nhưng khả năng mở rộng API và hệ sinh thái controller/operator nhỏ hơn.

### Nomad: job, task group và allocation

Nomad có server và client. Server duy trì trạng thái cluster, nhận job specification, đánh giá yêu cầu và chọn client phù hợp. Client thực thi allocation được giao. Nomad dùng Raft giữa các server để duy trì trạng thái điều phối và có thể chạy nhiều loại workload thông qua task driver, không chỉ container.

Job là đơn vị khai báo cấp cao. Job chứa một hoặc nhiều task group; mỗi group mô tả các task được triển khai cùng nhau và số lượng instance cần chạy. Allocation là lần phân bổ một task group lên một client. Scheduler đánh giá tài nguyên và constraint rồi tạo hoặc thay thế allocation để tiến gần trạng thái mong muốn.

~~~mermaid
flowchart TB
    U[Job specification] --> S[Nomad Servers]
    S <--> R[(Raft state)]
    S --> C1[Nomad Client 1]
    S --> C2[Nomad Client 2]
    S --> C3[Nomad Client 3]
    C1 --> A1[Allocation]
    C2 --> A2[Allocation]
    C3 --> A3[Allocation]
    A1 --> T1[Tasks / Drivers]
    A2 --> T2[Tasks / Drivers]
    A3 --> T3[Tasks / Drivers]
~~~

Nomad thường được dùng cùng các thành phần khác trong hệ sinh thái HashiCorp. Consul có thể cung cấp service catalog, health checks và service mesh; Vault có thể cấp secrets. Nomad cũng có khả năng service discovery riêng; việc dùng Consul hay Vault là quyết định kiến trúc, không phải mọi cluster Nomad đều bắt buộc phải có hai dịch vụ này.

## 3. So sánh nhanh

| Tiêu chí | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Đơn vị khai báo chính | Pod, Deployment, StatefulSet, Job, Service và API objects | Service, task, stack | Job, task group, task, allocation |
| Control plane | API server, etcd, scheduler và nhiều controllers | Swarm managers và Raft state | Nomad servers, scheduler và Raft state |
| Agent trên node | Kubelet và container runtime | Docker Engine/Swarm worker | Nomad client và task drivers |
| Mô hình điều khiển | Declarative API và nhiều controller chuyên trách | Desired state của service được manager duy trì | Job specification được scheduler và client thực thi |
| Scheduling | Nhiều loại constraint, affinity, taint/toleration, topology và resource request | Replica placement, resource availability, constraints và preferences | Constraint, affinity, binpack/spread, resource và device scheduling |
| Workload | Container là trọng tâm; mở rộng qua API và operator | Docker services/tasks | Container và nhiều loại workload qua task drivers |
| Service discovery | Service, EndpointSlice và DNS tích hợp | DNS service discovery, VIP hoặc DNSRR | Discovery tích hợp và/hoặc Consul |
| Networking | CNI cho Pod network; Service dataplane và ingress/gateway thường cần thành phần triển khai | Overlay network, VIP/DNSRR và routing mesh | Host/bridge/CNI networking; discovery và ingress thường ghép với thành phần khác |
| Storage | PV/PVC và CSI | Docker volumes và volume plugins | CSI volumes và tích hợp storage plugin |
| Rollout | Deployment strategies, StatefulSet update policy và controller | Service rolling update và rollback | Update stanza, canary/progressive patterns tùy job và tích hợp |
| Self-healing | Kubelet và controllers | Manager duy trì task count, restart policy | Client/servers duy trì allocation và restart/reschedule policy |
| Security model | RBAC, ServiceAccount, admission, Pod Security, NetworkPolicy tùy CNI | Mutual TLS giữa node, manager/worker roles, secrets và configs | ACL, TLS, namespaces/policies tùy edition, tích hợp Vault |
| Mở rộng | CRD, operators, admission, scheduler/controller extensions | Tập trung vào API service/task có sẵn | Task drivers, plugins, Consul/Vault và hệ sinh thái tích hợp |
| Độ rộng hệ sinh thái | Rất lớn | Nhỏ hơn, tập trung Docker | Hệ sinh thái vừa, thường ghép các công cụ HashiCorp |
| Độ phức tạp vận hành | Cao hơn, nhiều thành phần và lựa chọn | Tương đối thấp với nhu cầu đơn giản | Trung bình; phụ thuộc số tích hợp và loại workload |

Các hàng trong bảng mô tả mô hình phổ biến. Tính năng cụ thể, giới hạn và mức hỗ trợ phụ thuộc phiên bản, bản phân phối, plugin, edition và cách triển khai.

## 4. Khác nhau trong cách khai báo workload

Giả sử cần chạy một dịch vụ web stateless với ba bản sao, image có phiên bản cụ thể và cổng ứng dụng 8080. Mỗi nền tảng có một cách diễn đạt riêng.

### Kubernetes: Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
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
      containers:
        - name: web
          image: example.com/web:1.4.2
          ports:
            - containerPort: 8080
~~~

Deployment controller duy trì số replica thông qua ReplicaSet và Pod. Service thường được khai báo riêng để tạo endpoint ổn định cho client. Các chính sách probe, resource, security, rollout và placement được thể hiện trong Pod template hoặc object liên quan.

### Docker Swarm: service trong stack file

~~~yaml
version: "3.8"
services:
  web:
    image: example.com/web:1.4.2
    ports:
      - target: 8080
        published: 8080
        protocol: tcp
        mode: ingress
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
      update_config:
        parallelism: 1
        order: start-first
        failure_action: rollback
~~~

Swarm service mô tả số task mong muốn và cách cập nhật. Stack file nhóm nhiều service thành ứng dụng. Một số trường trong Compose/stack phụ thuộc phiên bản Docker và cách deploy; cần xác minh khả năng hỗ trợ thay vì giả định mọi Compose specification đều có cùng ngữ nghĩa khi triển khai bằng Swarm.

### Nomad: job và task group

~~~hcl
job "web" {
  datacenters = ["dc1"]
  type = "service"

  group "web" {
    count = 3

    network {
      mode = "bridge"
      port "http" {
        to = 8080
      }
    }

    task "web" {
      driver = "docker"

      config {
        image = "example.com/web:1.4.2"
        ports = ["http"]
      }

      resources {
        cpu    = 500
        memory = 256
      }
    }
  }
}
~~~

Nomad job mô tả datacenter, loại job, task group, số instance, network, driver và tài nguyên. Ví dụ dùng bridge mode, do đó client cần được cấu hình CNI và bridge plugin tương ứng. Service registration, health check, secrets và ingress có thể được bổ sung qua các stanza hoặc tích hợp phù hợp với kiến trúc triển khai. Trong production, nên dùng image digest hoặc quy trình bảo đảm tag bất biến để tránh cùng một job specification kéo về image khác nhau theo thời gian.

Ba ví dụ đều mô tả ba bản sao, nhưng không thể so sánh chỉ bằng số dòng YAML/HCL. Để có hành vi production tương đương, còn phải cấu hình probe/health check, resource limits, network exposure, secret handling, persistent data, placement, rollout và monitoring.

## 5. Scheduling và placement

Scheduler quyết định workload chạy ở đâu. Một workload có thể không được schedule nếu cluster thiếu tài nguyên hoặc không có node thỏa các ràng buộc.

### Kubernetes

Kubernetes scheduler xét resource requests, node selectors, node affinity/anti-affinity, taints/tolerations, topology spread constraints, volume topology và các plugin scheduling. Có thể mở rộng scheduler hoặc dùng scheduler profile cho nhu cầu đặc thù.

Điều này phù hợp khi cần kiểm soát placement chi tiết: tách workload theo zone, tránh đặt replica trên cùng node, chọn node có GPU hoặc giới hạn workload vào node pool chuyên dụng. Đổi lại, cấu hình placement có thể phức tạp và khó chẩn đoán nếu nhiều ràng buộc xung đột.

### Docker Swarm

Swarm manager phân phối service task tới node dựa trên khả năng đáp ứng và các placement constraints/preferences. Có thể giới hạn task vào node có label, dùng chế độ replicated hoặc global, và chỉ định tài nguyên cần thiết.

Mô hình đủ dùng cho nhiều service container thông thường. Các yêu cầu placement nâng cao, policy theo topology hoặc scheduling chuyên biệt có ít điểm mở rộng hơn Kubernetes.

### Nomad

Nomad scheduler đánh giá job dựa trên resource, constraint, affinity và loại workload. Các chiến lược như binpack hoặc spread giúp ưu tiên đóng gói workload hoặc phân tán workload trên client. Task driver cho phép chạy các loại workload khác nhau, còn device plugin hỗ trợ một số tài nguyên chuyên dụng.

Nomad phù hợp khi cần một scheduler cho container và các workload không đóng gói container. Cần xem kỹ task driver, plugin và tích hợp có sẵn trong môi trường cụ thể.

### Ví dụ chọn node

Một dịch vụ cần ba replica và muốn phân bố qua ba zone:

- Kubernetes có thể dùng topology spread constraints hoặc anti-affinity.
- Swarm có thể dùng node labels và placement constraints; mức kiểm soát topology tùy cấu hình.
- Nomad có thể dùng node metadata, constraints và spread placement.

Nếu yêu cầu là “không bao giờ đặt hai replica cùng một zone”, cần xác minh scheduler có biểu đạt và enforce được điều kiện đó trong cấu hình đang dùng. Không nên suy ra khả năng chỉ từ việc nền tảng hỗ trợ node labels.

## 6. Reconciliation, self-healing và health

Self-healing không có nghĩa nền tảng tự sửa mọi lỗi ứng dụng. Nó chỉ có thể thực hiện hành động mà trạng thái mong muốn, health signal và policy cho phép.

| Tình huống | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Process trong container thoát | Kubelet xử lý restart policy; controller có thể tạo Pod thay thế khi Pod không còn đáp ứng replica | Task được restart hoặc thay thế theo restart policy và desired task count | Task restart theo restart policy; allocation có thể được reschedule theo policy |
| Node mất liên lạc | Node controller cập nhật condition/taint; Pod eviction phụ thuộc toleration và controller | Manager phát hiện node unavailable và có thể đặt task thay thế | Server phát hiện client/heartbeat mất và xử lý allocation theo policy |
| Ứng dụng không sẵn sàng | Readiness probe có thể loại Pod khỏi endpoint; liveness có thể restart container | Health check và trạng thái task hỗ trợ xác định task không khỏe; hành vi thay thế phụ thuộc cấu hình | Service check/health integration và task status hỗ trợ phát hiện; reschedule phụ thuộc job policy |
| Replica thiếu | Deployment/ReplicaSet controller tạo Pod mới | Manager tạo task để đạt số replica | Scheduler tạo allocation để đạt count |

### Cần phân biệt restart và reschedule

Restart khởi động lại container/task trên cùng node hoặc trong allocation hiện tại. Reschedule tạo task/Pod/ allocation mới ở vị trí khác. Hai hành động có tác động khác nhau tới volume, IP, cache cục bộ và dữ liệu tạm.

Ví dụ, nếu container web lỗi nhưng node vẫn khỏe, restart có thể đủ. Nếu node bị mất, cần reschedule sang node khác và bảo đảm storage/network có thể phục hồi. Với database, reschedule thiếu fencing và kiểm soát single-writer có thể làm hỏng dữ liệu.

### Health check không thay thế health của dependency

Một endpoint health chỉ kiểm tra process sống có thể trả OK dù database đã mất kết nối. Cần phân biệt:

- Liveness: process còn hoạt động hay cần restart?
- Readiness/service health: instance có thể nhận traffic không?
- Dependency health: database, queue, DNS hoặc API bên ngoài có đáp ứng không?
- Node health: máy và runtime có đủ điều kiện tiếp tục chạy workload không?

Mỗi nền tảng có cách gắn health signal khác nhau. Khi so sánh, cần kiểm tra probe semantics, thời gian phát hiện, cách rút endpoint, restart/reschedule policy và tác động khi dependency lỗi.

## 7. Rollout, canary và rollback

Triển khai phiên bản mới cần kiểm soát số instance thay đổi đồng thời, điều kiện bắt đầu task mới, điều kiện dừng rollout và cách quay lại phiên bản trước.

| Khả năng | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Rolling update cơ bản | Deployment rolling update; StatefulSet có update policy riêng | Service update configuration | Job update stanza |
| Điều chỉnh tốc độ | maxSurge/maxUnavailable và các tham số liên quan | parallelism, delay, order và failure action | canary, max_parallel, stagger và health check tùy job |
| Rollback | Rollout history và undo cho Deployment; GitOps có thể quản lý rollback | Có thể cấu hình rollback khi update thất bại và cập nhật service về spec trước | Có thể revert job specification/version và dùng update strategy phù hợp |
| Canary/progressive delivery | Thường dùng thêm controller hoặc công cụ như Argo Rollouts/Flagger và traffic layer | Thường cần pipeline hoặc routing layer hỗ trợ | Có thể dùng canary allocations và tích hợp traffic/service discovery; progressive delivery nâng cao thường cần thêm công cụ |

Tên tính năng giống nhau không bảo đảm hành vi giống nhau. Hãy kiểm tra điều kiện health, cách tính task healthy, thời gian chờ, xử lý migration database và cách rollback khi phiên bản mới đã thay đổi schema hoặc dữ liệu.

## 8. Service discovery và networking

Một ứng dụng phân tán cần địa chỉ ổn định để tìm service và đường mạng để kết nối tới instance đang khỏe.

### Kubernetes

Service cung cấp tên và địa chỉ logic ổn định. EndpointSlice lưu tập endpoint phía sau Service. Cluster DNS thường cho phép workload phân giải tên service. Pod network được cung cấp bởi CNI; Service routing do kube-proxy hoặc dataplane tương đương đảm nhiệm. Ingress/Gateway và load balancer thường cần controller hoặc implementation bổ sung.

Ưu điểm là mô hình discovery tích hợp sâu với API và workload. Nhược điểm là người vận hành phải chọn và vận hành CNI, ingress/gateway, DNS và các policy phù hợp.

### Docker Swarm

Swarm có overlay network cho service giao tiếp qua nhiều node. Service discovery qua DNS hỗ trợ tên service; VIP mode cung cấp địa chỉ ảo cho service, còn DNSRR trả về địa chỉ task. Routing mesh có thể nhận kết nối trên published port của các node và chuyển tới task phù hợp.

Mô hình mạng tích hợp giúp triển khai service đơn giản. Cần hiểu sự khác nhau giữa ingress routing mesh và host publish mode, đồng thời kiểm tra firewall, port exposure và overlay network encryption theo yêu cầu.

### Nomad

Nomad hỗ trợ network mode như host, bridge và CNI tùy task driver/runtime. Service có thể được đăng ký qua cơ chế discovery của Nomad hoặc tích hợp Consul để có catalog, health checks và service mesh. Ingress, gateway và policy mạng thường được triển khai bằng các thành phần phù hợp trong kiến trúc.

Điểm cần lưu ý là Nomad không đồng nghĩa với một bộ network/ingress tích hợp giống hệt Kubernetes hoặc Swarm. Cần xác định rõ thành phần nào cấp IP, đăng ký endpoint, kiểm tra health và định tuyến traffic.

### Những câu hỏi cần kiểm tra

- Client gọi service bằng DNS name, VIP, task IP hay endpoint từ service catalog?
- Endpoint bị loại khỏi discovery sau bao lâu khi instance unhealthy?
- Traffic east-west có được mã hóa và xác thực danh tính không?
- Network policy được enforce ở đâu: CNI, host firewall, overlay, service mesh hay firewall ngoài cluster?
- Ingress/gateway có HA, TLS termination, rate limit và access log không?
- Khi discovery control plane tạm ngừng, client có cache endpoint và retry hợp lý không?

## 9. Storage và workload stateful

Điều phối container stateless thường dễ hơn workload giữ dữ liệu. Khi task chuyển node, volume phải được gắn lại đúng cách và ứng dụng phải xử lý việc dừng/khởi động an toàn.

### Kubernetes

PersistentVolume (PV) đại diện tài nguyên lưu trữ; PersistentVolumeClaim (PVC) là yêu cầu storage của workload. CSI driver kết nối Kubernetes với backend storage. StorageClass có thể hỗ trợ provisioning động. StatefulSet cung cấp định danh Pod ổn định và volume claim template, nhưng không tự bảo đảm database có replication hoặc consistency đúng.

### Docker Swarm

Swarm hỗ trợ mount volume và volume plugins. Volume local gắn với node cụ thể không tự di chuyển dữ liệu khi task được reschedule sang node khác. Muốn dữ liệu sẵn có trên nhiều node cần storage backend hoặc plugin có semantics phù hợp, cùng quy trình backup/restore.

### Nomad

Nomad hỗ trợ CSI volume integration để quản lý volume lifecycle và gắn volume cho allocation, tùy driver/backend. Các volume cục bộ và CSI volume có giới hạn về topology, access mode và khả năng attach. Cần kiểm tra CSI plugin, node capability và recovery behavior khi client mất kết nối.

### Bảng lựa chọn storage

| Nhu cầu | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Volume local trên node | Local PV hoặc hostPath có kiểm soát; cần placement phù hợp | Local Docker volume; task phải được đặt đúng node | Host/local volume; cần constraint placement |
| Storage mạng | CSI và StorageClass | Volume plugin hoặc storage bên ngoài | CSI plugin và storage backend |
| Stateful identity | StatefulSet và stable network identity | Service task identity có thể thay đổi; ứng dụng tự quản lý membership | Stateful job/group patterns và service discovery hỗ trợ |
| Backup/restore | Công cụ storage/database và quy trình riêng | Công cụ storage/database và quy trình riêng | Công cụ storage/database và quy trình riêng |

Không nền tảng nào tự thay thế backup, replication, quorum hoặc consistency logic của database. Cần kiểm tra RPO/RTO, snapshot consistency, single-writer, fencing, failover và data locality.

## 10. Security và multi-tenancy

### Kubernetes

Kubernetes có các lớp kiểm soát như authentication, RBAC, ServiceAccount, admission control, Pod Security Standards, resource quota và NetworkPolicy. NetworkPolicy cần CNI hỗ trợ enforcement. Có thể tổ chức nhóm bằng Namespace, nhưng Namespace không phải ranh giới kernel hoặc VM; node và kernel vẫn có thể được chia sẻ.

Độ linh hoạt lớn đồng nghĩa cần thiết kế identity, quyền, admission và network segmentation cẩn thận. Một cluster nhiều tenant cần xác định threat model và có thể cần node pool hoặc cluster riêng cho tenant có mức tin cậy khác biệt.

### Docker Swarm

Swarm dùng mutual TLS để bảo vệ giao tiếp giữa các node và có vai trò manager/worker. Secrets và configs giúp phân phối cấu hình cho service; manager quorum bảo vệ trạng thái điều phối. Tuy nhiên, mô hình authorization và multi-tenancy tích hợp ít chi tiết hơn Kubernetes. Nếu nhiều nhóm không tin cậy cùng dùng một cluster, cần kiểm soát quyền Docker daemon, quyền manager, host access và network separation rất chặt.

### Nomad

Nomad hỗ trợ TLS, ACL policies và token để kiểm soát quyền API. Khả năng namespace và policy nâng cao phụ thuộc edition và cấu hình. Vault có thể cấp secrets động hoặc quản lý credential; Consul có thể hỗ trợ service identity và service mesh. Các tích hợp này cần được triển khai và vận hành riêng.

### Câu hỏi bảo mật khi chọn nền tảng

- Ai được tạo, sửa, xóa job/service và ai được quản lý cluster?
- Có thể tách quyền giữa các team và namespace/workspace không?
- Secrets được lưu, truyền, mount, rotate và audit như thế nào?
- Có network segmentation giữa workload không tin cậy không?
- Có thể enforce image provenance, non-root, capabilities và resource limits không?
- Có audit log đủ để truy vết người thay đổi workload không?
- Workload có thể truy cập host filesystem, runtime socket hoặc metadata endpoint không?

Nếu yêu cầu multi-tenancy là nghiêm ngặt, hãy đánh giá bằng một threat model và bài kiểm thử quyền thực tế. Số lượng khái niệm ít hơn không đồng nghĩa mức cô lập mặc định tốt hơn.

## 11. Mở rộng và hệ sinh thái

### Kubernetes

Kubernetes có hệ sinh thái rộng cho networking, storage, policy, observability, GitOps, autoscaling, secrets, service mesh và progressive delivery. CRD và controller cho phép xây dựng API cho các dịch vụ nội bộ. Nhiều nhà cung cấp cloud có dịch vụ Kubernetes managed.

Lợi thế là nhiều tích hợp, kỹ năng và công cụ dùng chung. Chi phí là nhiều lựa chọn, nhiều lớp abstraction, nâng cấp phức tạp và nguy cơ cấu hình chồng chéo.

### Docker Swarm

Swarm có trải nghiệm gần với Docker Engine và Compose/stack, phù hợp cho service container tương đối đơn giản. Hệ sinh thái extension, policy, storage/network integrations và tooling orchestration chuyên sâu nhỏ hơn Kubernetes. Cần đánh giá khả năng hỗ trợ lâu dài, nhu cầu mở rộng và chiến lược vận hành trước khi chọn cho nền tảng mới.

### Nomad

Nomad có thể điều phối nhiều loại workload qua task drivers và ghép với Consul, Vault cùng các công cụ hạ tầng khác. Cách tiếp cận này hữu ích khi muốn một scheduler tương đối gọn cho workload hỗn hợp. Tuy nhiên, đội vận hành phải thiết kế tích hợp, discovery, secrets, ingress, policy và observability sao cho các thành phần phối hợp nhất quán.

## 12. Chi phí vận hành và độ phức tạp

Không nên đo độ phức tạp chỉ bằng số tiến trình control plane. Cần tính toàn bộ nền tảng production: network, storage, identity, secrets, ingress, monitoring, backup, upgrade, policy và on-call.

| Khía cạnh | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Khởi đầu cho một service đơn giản | Cần hiểu nhiều object và thành phần | Thường nhanh nếu đã dùng Docker | Khai báo job tương đối trực tiếp |
| Nền tảng lớn và nhiều team | Có nhiều primitive và công cụ hỗ trợ governance | Có thể cần bổ sung nhiều hệ thống ngoài | Có thể phù hợp với tổ chức dùng hệ sinh thái HashiCorp; cần thiết kế tenancy |
| Nâng cấp control plane | Cần lập kế hoạch phiên bản, API deprecation, add-on và node upgrade | Quản lý manager/worker Docker Engine và tương thích phiên bản | Quản lý server/client version, plugin và tích hợp |
| Networking/storage | Cần chọn CNI/CSI và vận hành add-on | Overlay/volume tích hợp cơ bản, mở rộng qua plugin | Network mode/CSI và các tích hợp tùy chọn |
| Troubleshooting | Nhiều lớp object/controller/plugin | Mô hình service/task tương đối gọn | Phân tích job, allocation, client, server và tích hợp |
| Ecosystem | Rộng | Hẹp hơn | Vừa, mạnh khi ghép với công cụ liên quan |

Tổng chi phí sở hữu còn phụ thuộc kỹ năng đội ngũ, mức managed service, quy mô cluster, số workload và yêu cầu compliance. Một nền tảng dễ cài đặt có thể trở nên tốn kém nếu thiếu các tính năng governance cần thiết và phải tự xây nhiều thành phần xung quanh.

## 13. Chọn nền tảng theo tình huống

### Khi Kubernetes thường phù hợp

- Có nhiều microservice và nhiều team cùng triển khai trên cluster.
- Cần API extensibility, operator hoặc controller tùy biến.
- Cần ecosystem rộng cho policy, ingress, storage, autoscaling và GitOps.
- Cần các primitive rõ cho StatefulSet, Job, Service, RBAC, quota và network policy.
- Tổ chức có hoặc sẵn sàng đầu tư kỹ năng vận hành Kubernetes.

Kubernetes phù hợp với nhu cầu nền tảng ứng dụng đa dạng, nhưng phải đầu tư chuẩn hóa cluster baseline, network/storage add-on, security policy và quy trình upgrade.

### Khi Docker Swarm thường phù hợp

- Workload chủ yếu là Docker service stateless, mô hình triển khai đơn giản.
- Đội ngũ đã quen Docker và muốn mô hình service/task gọn.
- Không cần hệ sinh thái controller/operator rộng hoặc multi-tenancy phức tạp.
- Có thể chấp nhận tự bổ sung một số năng lực policy, observability, storage và ingress.

Swarm có thể là lựa chọn hợp lý cho môi trường nhỏ hoặc hệ thống hiện hữu cần ít khái niệm điều phối. Trước khi chọn cho hệ thống mới có vòng đời dài, cần xác minh lộ trình hỗ trợ, khả năng mở rộng và nhu cầu tích hợp trong tương lai.

### Khi Nomad thường phù hợp

- Cần điều phối cả container và workload không đóng gói container.
- Muốn scheduler tập trung vào job/task với mô hình vận hành tương đối gọn.
- Đã sử dụng hoặc sẵn sàng vận hành Consul/Vault và các tích hợp liên quan.
- Cần đặt workload trên nhiều loại client hoặc hạ tầng khác nhau.
- Đội ngũ muốn kiểm soát thành phần discovery, secrets, networking và ingress theo kiến trúc riêng.

Nomad phù hợp khi yêu cầu workload hỗn hợp và cách tiếp cận scheduler của nó đáp ứng nhu cầu. Cần đánh giá riêng khả năng multi-tenancy, policy, CSI và service networking theo edition và plugin đang dùng.

## 14. Ma trận quyết định

Có thể dùng ma trận sau làm điểm bắt đầu. Đây là định hướng định tính; trọng số cần điều chỉnh theo yêu cầu thật của tổ chức.

| Yêu cầu ưu tiên | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Ecosystem container/cloud-native rộng | Rất phù hợp | Hạn chế hơn | Phù hợp qua integrations |
| Đơn giản cho Docker service nhỏ | Có thể quá nhiều thành phần | Rất phù hợp | Phù hợp |
| API extensibility và custom controllers | Rất phù hợp | Hạn chế | Có plugins/integrations, mô hình khác |
| Container và workload không phải container | Chủ yếu container; mở rộng tùy giải pháp | Chủ yếu container service | Rất phù hợp nhờ task drivers |
| Tích hợp sâu với Consul/Vault | Có thể tích hợp | Có thể tích hợp ngoài | Tự nhiên trong hệ sinh thái |
| Multi-team governance ở cấp cluster | Nhiều primitive tích hợp | Cần bổ sung kiểm soát | Tùy edition, ACL và kiến trúc |
| Stateful workload với CSI ecosystem rộng | Rất phù hợp | Phụ thuộc volume plugin/backend | Phù hợp qua CSI và backend |
| Đội ngũ nhỏ muốn ít khái niệm | Có thể cần đầu tư nhiều | Thường dễ tiếp cận | Tương đối gọn, tùy tích hợp |

### Quy trình ra quyết định

1. Liệt kê workload: stateless, stateful, batch, daemon, VM/binary hoặc workload đặc thù.
2. Ghi rõ yêu cầu availability, scale, rollout, recovery, network và storage.
3. Xác định ranh giới tenant, compliance, identity và audit.
4. Kiểm tra hệ thống sẵn có: cloud, registry, storage, network, secrets, monitoring và GitOps.
5. Ước lượng kỹ năng và chi phí on-call, upgrade, backup, incident response.
6. Chạy proof of concept với workload đại diện, bao gồm cả lỗi node, rollout thất bại và storage recovery.
7. Chọn nền tảng có tổng chi phí và rủi ro vận hành phù hợp trong thời hạn sử dụng dự kiến.

## 15. Proof of concept nên kiểm tra điều gì?

Một demo chỉ triển khai thành công một container chưa đủ để đánh giá nền tảng. Hãy kiểm tra cùng một bộ tình huống trên từng lựa chọn:

| Bài thử | Điều cần quan sát |
| --- | --- |
| Deploy ba replica | Khai báo có rõ ràng không, task phân bố trên node ra sao |
| Một container bị crash | Restart hay reschedule, mất bao lâu để phục hồi |
| Một node bị ngắt mạng | Control plane nhận biết thế nào, có nguy cơ chạy trùng workload không |
| Rolling update image | Số instance bị gián đoạn, health gate và rollback |
| Pod/task không khỏe | Endpoint bị loại khỏi discovery trong bao lâu |
| Scale từ 3 lên 10 rồi về 2 | Scheduling, resource placement và scale latency |
| Workload cần persistent volume | Attach/detach, placement, recovery và data consistency |
| Secret rotation | Credential mới đến workload thế nào, credential cũ hết hiệu lực ra sao |
| Tenant không được phép truy cập workload khác | RBAC/ACL, network isolation và audit |
| Control plane tạm mất kết nối | Workload đang chạy có tiếp tục phục vụ không, điều gì bị stale |
| Upgrade node/manager/server | Rolling upgrade, quorum safety và rollback |

Ghi nhận kết quả bằng thời gian phục hồi, số request lỗi, số task/Pod bị ảnh hưởng, thao tác thủ công cần thiết và độ rõ của log/sự kiện. So sánh cả trải nghiệm của developer lẫn công việc của platform/on-call team.

## 16. Những nhầm lẫn thường gặp

- **Cả ba nền tảng chỉ khác cú pháp YAML/HCL:** không đúng. Chúng khác mô hình API, scheduler, networking, storage và hệ sinh thái.
- **Có desired state nghĩa là mọi lỗi đều tự phục hồi:** không đúng. Phục hồi phụ thuộc health signal, controller, scheduler, storage và policy.
- **Restart container tương đương reschedule task:** không đúng. Restart có thể giữ nguyên node; reschedule tạo allocation/task mới và có thể đổi node.
- **Swarm không có service discovery:** không đúng. Swarm có DNS-based discovery, VIP và DNSRR.
- **Nomad bắt buộc phải có Consul và Vault:** không đúng. Đây là các tích hợp phổ biến nhưng có thể chọn cơ chế discovery/secrets khác; cần xác định nhu cầu.
- **Kubernetes tự cung cấp mọi network và storage:** không đúng. CNI, CSI, ingress/gateway và backend thường cần triển khai riêng.
- **StatefulSet tự bảo đảm database an toàn:** không đúng. StatefulSet hỗ trợ identity và volume association; database vẫn cần quorum, replication, fencing và backup.
- **Số replica cao luôn bảo đảm availability:** không đúng nếu replica cùng node/zone, cùng dependency hoặc không đủ tài nguyên.
- **Ít thành phần hơn luôn có tổng chi phí thấp hơn:** không đúng nếu phải tự xây policy, audit, storage hoặc observability còn thiếu.
- **Managed control plane loại bỏ trách nhiệm vận hành:** không đúng. Đội ứng dụng vẫn chịu trách nhiệm workload, network policy, storage, secrets, backup và khả năng phục hồi.

## Tự kiểm tra

**Tình huống 1:** Một tổ chức có 40 microservice, 8 nhóm phát triển, cần RBAC theo namespace, policy bảo mật và GitOps. Những đặc điểm nào khiến Kubernetes đáng được đánh giá trước?

**Tình huống 2:** Một đội nhỏ chạy 6 Docker service stateless trên vài máy, không cần custom controller hoặc multi-tenant governance. Vì sao Swarm có thể phù hợp? Những giới hạn dài hạn nào cần kiểm tra?

**Tình huống 3:** Một tổ chức cần chạy container, binary legacy và workload batch trên cùng scheduler, đồng thời đã vận hành Consul và Vault. Nomad có lợi thế nào trong tình huống này?

**Tình huống 4:** Một service có ba replica. Một node mất kết nối control plane nhưng vẫn truy cập database. Điều gì có thể xảy ra nếu scheduler tạo bản sao thay thế trên node khác? Cần kiểm tra cơ chế nào?

**Tình huống 5:** Một workload dùng persistent volume local. Vì sao không thể giả định task sẽ chạy lại ở node khác và tiếp tục dùng cùng dữ liệu sau khi node lỗi?

**Tình huống 6:** Ba nền tảng đều triển khai được một image thành công. Hãy đề xuất ít nhất năm bài thử để đánh giá khả năng production.

Gợi ý trả lời:

1. Kubernetes có API objects, Namespace, RBAC, admission, quota, ecosystem GitOps và policy phong phú. Cần đánh giá năng lực đội ngũ và chi phí vận hành control plane/add-ons.
2. Swarm có service/task và overlay/discovery tích hợp, mô hình gọn cho Docker service. Cần kiểm tra lộ trình hỗ trợ, multi-tenancy, policy, storage, observability và nhu cầu mở rộng.
3. Nomad có task drivers và job model cho nhiều loại workload; Consul/Vault có thể tích hợp service discovery, health, mesh và secrets.
4. Hai bản sao có thể cùng chạy trong network partition. Cần fencing, quorum/leader election của ứng dụng, storage single-writer và cách xác nhận node cũ đã dừng ghi.
5. Local volume gắn với node; reschedule sang node khác không tự chuyển dữ liệu. Cần storage backend chia sẻ/replication, placement constraint hoặc quy trình restore.
6. Có thể thử node failure, crash/restart, rollout/rollback, service discovery khi unhealthy, scale, persistent storage recovery, secret rotation, tenant isolation và control plane outage.

Chọn nền tảng điều phối bằng cách so sánh mô hình workload, control loop, scheduling, networking, storage, security và chi phí vận hành trên cùng một kịch bản. Kubernetes phù hợp với nền tảng ứng dụng mở rộng và hệ sinh thái lớn; Swarm phù hợp với service Docker tương đối đơn giản; Nomad nổi bật khi cần scheduler cho workload hỗn hợp và tích hợp hệ sinh thái HashiCorp. Quyết định cuối cùng nên dựa trên proof of concept có cả tình huống lỗi và phục hồi, không chỉ một lần deploy thành công.
