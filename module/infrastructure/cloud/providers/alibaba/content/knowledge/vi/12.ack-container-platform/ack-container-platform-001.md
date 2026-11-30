# Kiến trúc ACK và trách nhiệm quản lý control plane trên Alibaba Cloud

Khi triển khai 20 dịch vụ container bằng Kubernetes, đội vận hành phải duy trì một nơi nhận lệnh triển khai, lưu trạng thái mong muốn, đặt Pod lên node và khôi phục Pod khi có lỗi. Nơi đó là **Kubernetes control plane**. Tự dựng cụm Kubernetes đồng nghĩa tự vận hành các thành phần này. **Container Service for Kubernetes (ACK)** cung cấp lựa chọn **managed control plane**, để đội ứng dụng tập trung hơn vào workload và tài nguyên xử lý thực tế.

Bài thuộc chương **Nền tảng container ACK** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Người học sẽ liên hệ kiến trúc Kubernetes với ECS, VPC, RAM, OSS, RDS, load balancing, logging, bảo mật, co giãn và kiểm soát chi phí khi xây dựng hệ thống Alibaba Cloud. Mục tiêu không chỉ là tạo cluster được, mà là biết **cái gì do Alibaba Cloud chịu trách nhiệm**, **cái gì khách hàng phải quản trị**, và **điều gì xảy ra khi một phần kiến trúc gặp sự cố**.

> **Phạm vi:** chủ yếu xét **ACK Managed Pro/Basic** và các worker ECS; đề cập ACK Auto Mode, ACS, ECI và ACK Dedicated để làm rõ ranh giới trách nhiệm. Thông tin kỹ thuật dựa trên tài liệu Alibaba Cloud được công bố đến tháng 11/2026. Các giá trị CIDR, namespace, tên resource và kích thước cụm trong ví dụ đều là giả định; region, phiên bản Kubernetes, edition, quota và tính năng phải được xác minh trước khi sử dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chỉ ra hai mặt phẳng của Kubernetes: **control plane** và **data/worker plane**, cùng các dịch vụ Alibaba Cloud bao quanh cluster.
2. Mô tả đúng vai trò **kube-apiserver, etcd, kube-scheduler, kube-controller-manager và cloud-controller-manager**.
3. Trình bày quá trình **kubectl apply → API Server → etcd/controller → scheduler → kubelet → Pod Ready** mà không nhầm mục tiêu mong muốn với trạng thái thực tế.
4. Phân biệt **ACK Managed Pro, Managed Basic, ACK Dedicated, ACK Auto Mode**, cùng quan hệ với ECI/ACS.
5. Lập ma trận trách nhiệm giữa Alibaba Cloud và khách hàng cho control plane, worker nodes, CNI/CSI, dữ liệu, RBAC, chứng thư, backup và nâng cấp.
6. Xây dựng kết nối API Server và phân quyền **RAM + Kubernetes RBAC + ServiceAccount** theo nguyên tắc tối thiểu.
7. Thiết kế khả dụng nhiều zone, kiểm tra control plane và data plane, hiểu phạm vi SLA và giới hạn của cơ chế managed.
8. Lập kế hoạch kiểm thử, nâng cấp, giám sát, backup ứng dụng, phân tích sự cố và dự toán chi phí cluster.

## 2. ACK Managed giải quyết vấn đề nào?

Kubernetes cần một **hệ thống điều khiển** để nhận yêu cầu người dùng, lưu trạng thái và thực hiện vòng lặp điều hòa (*reconciliation*). Máy chủ chạy ứng dụng thực tế chỉ là một phần của hệ thống.

Trong **ACK Managed**, Alibaba Cloud triển khai, giám sát và duy trì **control plane**. Khách hàng xây dựng/cấu hình cluster, lựa chọn **worker capacity**, triển khai Pod và chịu trách nhiệm về ứng dụng, dữ liệu, quyền truy cập, network policies và các tài nguyên liên quan. ACK Managed không có nghĩa toàn bộ node, ứng dụng và dữ liệu đều được nhà cung cấp bảo trì miễn phí.

### 2.1 Kiến trúc tham chiếu

~~~mermaid
flowchart TB
    ADMIN["Platform team: kubectl, GitOps, ACK Console"] --> APICLB["ACK API Server endpoint: Private CLB"]
    subgraph CP["CONTROL PLANE — ACK Managed"]
      APICLB --> API["kube-apiserver: REST/API gateway"]
      API <--> ETCD[("etcd: desired/observed cluster state")]
      SCHED["kube-scheduler"] <--> API
      CM["kube-controller-manager"] <--> API
      CCM["cloud-controller-manager"] <--> API
    end
    subgraph DP["DATA PLANE — worker resources trong VPC"]
      subgraph ZA["Zone A"]
        KA["ECS Node A: kubelet + containerd"]
        PA["orders-api Pod A"]
        KA --> PA
      end
      subgraph ZB["Zone B"]
        KB["ECS Node B: kubelet + containerd"]
        PB["orders-api Pod B"]
        KB --> PB
      end
      CNI["CNI / kube-proxy / networking"]
      CSI["CSI / persistent volumes"]
      DNS["CoreDNS"]
    end
    API <-- "HTTPS: watch/status/update" --> KA
    API <-- "HTTPS: watch/status/update" --> KB
    CCM --> CLOUD["Alibaba Cloud ECS/VPC/SLB cloud APIs"]
    USER["Client"] --> ALB["ALB / Ingress"]
    ALB --> PA
    ALB --> PB
    PA --> RDS["RDS / Redis / OSS"]
    PB --> RDS
~~~

Đây là **sơ đồ logic**, không phải hình mạng chính xác về từng packet. Các thành phần control plane hoạt động trong hạ tầng do ACK quản lý; trong khi các thành phần như **CoreDNS, CNI, CSI, Ingress controller** có thể chạy dạng add-on/Pod liên quan tới data plane và có trách nhiệm vận hành riêng. Việc chúng được cài tự động **không đồng nghĩa có cùng ranh giới trách nhiệm như etcd hoặc kube-apiserver**.

### 2.2 Control plane và data plane khác nhau như thế nào?

| Khía cạnh | Control plane | Data/worker plane |
| --- | --- | --- |
| Nhiệm vụ | Tiếp nhận, xác thực, lưu trạng thái, điều phối và ra quyết định | Chạy containers, nhận traffic, mount storage, gọi dependencies |
| Thành phần điển hình | API Server, etcd, scheduler, controller-manager, CCM | ECS worker, kubelet, containerd, CNI, kube-proxy, Pods |
| Tiếp nhận lưu lượng gì? | Lệnh kubectl, API watch, controller reconciliation | HTTP/RPC, queue jobs, traffic tới RDS/OSS |
| Quản lý trong ACK Managed | ACK vận hành phần lõi | Khách hàng quản lý workload/node pools, một phần được tự động hóa |
| Khi mất kết nối | Không thể tạo/sửa/schedule tài nguyên bình thường | Pod đang chạy **có thể** tiếp tục phục vụ, nhưng còn phụ thuộc network, node và dependencies |
| Giám sát | API latency/5xx, etcd, scheduler, controller queue | Node Ready, Pod Ready, restart/OOM, p95 HTTP, storage/egress |

**Một nhầm lẫn thường gặp:** nếu API Server tạm không truy cập được, các Pod đã chạy **không đồng loạt tắt ngay**. Kubernetes data plane có thể còn phục vụ traffic trên node đang khỏe, nhưng **deploy mới, scale theo scheduler, cập nhật endpoint và thao tác điều khiển** có thể bị gián đoạn. Không được suy ngược rằng dịch vụ chắc chắn hoạt động bình thường trong suốt sự cố control plane; điều đó còn phụ thuộc DNS/Ingress/controller, node và ứng dụng.

## 3. Các thành phần cốt lõi của control plane

### 3.1 kube-apiserver: cổng vào của Kubernetes

**kube-apiserver** cung cấp Kubernetes REST API cho kubectl, CI/CD, controller, kubelet và các operator. Đây là nơi:

- Kiểm tra **authentication** của request.
- Kiểm tra **authorization** qua RBAC và các cơ chế được cấu hình.
- Thực hiện **admission control**, kiểm tra schema, validation và admission webhooks.
- Lưu/đọc các tài nguyên Kubernetes thông qua lớp lưu trữ etcd.
- Cung cấp watch/list để controllers và kubelet theo dõi các thay đổi.

Một request **kubectl apply** thành công có nghĩa API đã **chấp nhận/cập nhật đối tượng mong muốn**; không có nghĩa Pod đã start hoặc ứng dụng đã Ready. API latency cao có thể làm controller phản hồi chậm, ảnh hưởng deploy, HPA và các thành phần theo dõi trạng thái.

**Trong ACK Managed:** Alibaba Cloud vận hành, harden, theo dõi và nâng cấp các API Server replicas. Người dùng kiểm soát **ai được gọi API**, endpoint được mở ở đâu, RBAC, admission webhook và payload/tần suất request của chính ứng dụng.

### 3.2 etcd: kho trạng thái nhất quán của cluster

**etcd** là hệ thống key-value phân tán lưu dữ liệu trạng thái Kubernetes: Deployments, Pods, Services, Secrets dưới dạng cấu hình đối tượng, node metadata và metadata của các resource mở rộng. etcd không lưu toàn bộ container image hoặc nội dung file trên PVC/RDS.

- Khi người dùng cập nhật Deployment, API Server ghi trạng thái mong muốn vào etcd.
- Controllers đọc thay đổi và điều hòa thực tế theo trạng thái mong muốn.
- Thiếu dung lượng hoặc độ trễ cao ở etcd ảnh hưởng API responsiveness và tốc độ điều phối.
- Secret là tài nguyên Kubernetes có thể được lưu trong etcd; người dùng phải cấu hình quyền, cơ chế mã hóa/secret management theo yêu cầu, **không coi etcd managed đồng nghĩa mọi Secret đã được bảo vệ đủ**.

**Trong ACK Managed:** Alibaba Cloud vận hành etcd, các bản sao và phục hồi hạ tầng control plane theo chế độ dịch vụ. **Khách hàng vẫn phải backup Kubernetes application manifests, cấu hình nghiệp vụ và dữ liệu trên PVC/RDS/OSS.** Không có quyền truy cập trực tiếp tới etcd managed như khi SSH vào cụm tự dựng.

### 3.3 kube-scheduler: chọn node cho Pod mới

Scheduler xem các **Pod chưa được gán node**, đánh giá tài nguyên còn trống, requests/limits, topology, taints/tolerations, affinity/anti-affinity và các chính sách scheduling khác, rồi đưa ra quyết định **binding Pod tới node**.

Ví dụ Pod cần **2 vCPU/4 GiB** nhưng chỉ còn node với 1 vCPU khả dụng thì Pod có thể **Pending**, dù cluster vẫn có nhiều node trạng thái Ready. Scheduler không tạo tài nguyên compute từ hư không; phải có **node autoscaler** hoặc **ECI/ACS virtual capacity** phù hợp để đáp ứng.

**Trong ACK Managed:** ACK vận hành scheduler lõi. Người dùng xác định **requests/limits, placement rules, autoscaling policy, quota và cấu hình node pools**. Nếu người dùng viết node affinity chỉ cho một zone hết hàng, đó là vấn đề cấu hình workload, không được giải quyết chỉ nhờ control plane managed.

### 3.4 kube-controller-manager: vòng lặp điều hòa

Controller-manager chứa các Kubernetes controllers theo dõi trạng thái và sửa chênh lệch:

~~~text
Deployment spec: replicas = 3
Observed state:   2 Pods Ready
Controller:       tạo/điều phối Pod còn thiếu
Scheduler:        chọn node còn sức chứa
Kubelet:          khởi tạo container trên node đó
Observed state:   đạt 3 Pods Ready nếu image, network, app đều khỏe
~~~

Các controllers không bảo đảm có đủ compute, không tự sửa lỗi image pull, không tạo dữ liệu RDS bị mất. Nếu một Pod liên tục crash, controller có thể tiếp tục thay/restart; đó là **tín hiệu cần điều tra**, không phải thành công của HA.

### 3.5 cloud-controller-manager (CCM): cầu nối với tài nguyên đám mây

CCM và các thành phần tích hợp cloud cho phép Kubernetes tương tác với tài nguyên Alibaba Cloud, tùy cấu hình:

- Nhận dạng node và thông tin topology cloud.
- Hỗ trợ xử lý một số cloud load balancer/Service và vòng đời liên quan.
- Đồng bộ route/network hoặc metadata cloud theo tích hợp hiện hành.
- Tương tác với quyền dịch vụ và API trên cloud.

**Không chỉnh trực tiếp tài nguyên CLB/ECS/VPC do ACK quản lý** chỉ vì chúng hiển thị trong ECS/SLB console: thay đổi ngoài ACK có thể gây **configuration drift**, làm lỗi API Server, mạng Pod hoặc cloud controller và bị reconciler ghi đè. Khi cần sửa, sử dụng **ACK console/OpenAPI, Kubernetes resource hoặc quy trình được tài liệu ACK hỗ trợ**.

### 3.6 Admission webhooks: mở rộng control plane nhưng có rủi ro

Mutating/Validating admission webhook có thể do chính khách hàng triển khai để kiểm tra image policy, labels, quota, security settings, v.v. Chúng nằm trên **đường xử lý API request**, không đơn thuần là một ứng dụng độc lập:

- Nếu webhook mất kết nối và **failurePolicy=Fail**, các request khớp rule có thể bị từ chối.
- Nếu **failurePolicy=Ignore**, khả năng sẵn sàng tăng nhưng một số kiểm tra policy có thể bị bỏ qua.
- Webhook quá chậm làm tăng latency API Server, ảnh hưởng rollout và controller.

Với webhook production, phải có replica/health/timeout, phạm vi match tối thiểu, policy kiểm thử và phương án rollback. Alibaba Cloud quản lý API Server **không chịu trách nhiệm sửa logic webhook do khách hàng viết**.

## 4. Điều gì xảy ra khi triển khai một Deployment?

~~~mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer / CI
    participant API as ACK kube-apiserver
    participant DB as Managed etcd
    participant C as Deployment controller
    participant S as kube-scheduler
    participant K as kubelet on ECS node
    participant A as Application readiness
    Dev->>API: kubectl apply -f deployment.yaml
    API->>API: AuthN + RBAC + admission
    API->>DB: Lưu desired state
    API-->>Dev: Resource accepted
    C->>API: Watch Deployment state
    C->>API: Create ReplicaSet / Pod objects
    S->>API: Watch unscheduled Pods
    S->>API: Bind Pod to node
    K->>API: Watch assigned Pods
    K->>K: Pull image, mount volumes, start container
    K->>API: Report Pod status
    A-->>K: Readiness probe succeeds
    K->>API: Pod Ready
~~~

Từ chuỗi trên rút ra ba điều:

1. **API request accepted ≠ Pod Running ≠ Pod Ready ≠ giao dịch người dùng thành công.**
2. ACK chịu trách nhiệm **sức khỏe hệ thống điều khiển**, nhưng khách hàng chịu trách nhiệm **image, registry credentials, requests/limits, health checks, app logs, DNS, service connectivity**.
3. Nếu Kubernetes resource bị sai (sai label selector, quota, image, Pod security rule), managed control plane vẫn vận hành đúng nhưng ứng dụng có thể **không được triển khai**.

### Một tập lệnh chỉ đọc để quan sát chuỗi này

~~~bash
# Chỉ chạy trên cluster đã được cấp quyền, không thay đổi tài nguyên.
kubectl version --client
kubectl config current-context
kubectl get nodes -o wide
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get --raw='/readyz?verbose'
~~~

Lệnh cuối gọi endpoint **readyz** của API Server, cần quyền kết nối/phê duyệt tương ứng và có thể cho kết quả khác khi cluster bị hạn chế truy cập. Hãy kiểm tra **current-context** trước khi dùng kubectl; gửi nhầm lệnh đến production là lỗi vận hành nghiêm trọng.

## 5. Các loại cluster và ranh giới control plane

| Lựa chọn | Ai vận hành control plane? | Ai vận hành worker/node? | Phù hợp |
| --- | --- | --- | --- |
| **ACK Managed Basic** | Alibaba Cloud | Khách hàng với ECS node pools; có tùy chọn managed nodes | Học tập, kiểm thử, workload nhỏ; hạn mức/SLA theo edition |
| **ACK Managed Pro** | Alibaba Cloud, kèm tính năng và SLA nâng cao | Khách hàng hoặc managed node pools theo lựa chọn | Production, nhiều ứng dụng, yêu cầu kiểm soát bảo mật/HA |
| **ACK Managed Pro XL/2XL/4XL** | Alibaba Cloud, có **reserved/preset control plane capacity** | Như Managed Pro | Cụm quy mô lớn, API throughput và scheduling được dự trù |
| **ACK Auto Mode** | Alibaba Cloud tự động hóa nhiều hoạt động control plane và add-ons | Alibaba Cloud tự động hóa node lifecycle theo cấu hình; khách hàng vẫn quản lý workload | Muốn giảm vận hành cluster/node, vẫn dùng Kubernetes API |
| **ACK Dedicated (legacy)** | **Khách hàng** quản lý master nodes, API Server, etcd, scheduler | Khách hàng | Cluster cũ; **không còn tạo mới đại trà từ 21/08/2024**, ngoại lệ CloudBox |
| **ECI/ACS serverless compute** | Không phải một control plane ACK độc lập trong mọi kiểu tích hợp | Alibaba Cloud quản lý compute nền của Pod | Chạy Pod mà không tự vận hành ECS workers |

### 5.1 Managed Pro so với Basic

**Cả hai đều dùng managed control plane**. Khác biệt là tính năng, giới hạn quy mô, khả năng dự trù hiệu năng, bảo mật, SLA và phí. **Pro** hướng production; **Basic** phù hợp học tập và quy mô nhỏ khi không cần các cam kết Pro. Không khẳng định Basic luôn có cùng SLA, thông số API throughput hoặc mọi chức năng của Pro.

**ACK Pro preset control plane** có các mức Pro XL/2XL/4XL để **đặt trước tài nguyên** phục vụ API concurrency và tốc độ scheduling theo gói. Nó không tự tăng số Pods phục vụ request ứng dụng nếu worker capacity, readiness hoặc RDS vẫn nghẽn.

### 5.2 Auto Mode là managed sâu hơn, nhưng không xóa trách nhiệm khách hàng

Theo tài liệu ACK Auto Mode công bố năm 2026, chế độ này tự động hóa **một phần lớn node lifecycle, add-ons, control-plane upgrades và khả năng scale** theo cấu hình. Tuy nhiên khách hàng vẫn quyết định **VPC/network planning, RAM/RBAC, workload manifests, số replicas, PDB, graceful shutdown, dữ liệu, image security và SLO**. Khi chọn Auto Mode, cần kiểm tra khả năng tương thích tính năng, region và chi phí của chế độ.

### 5.3 ACK Dedicated và sản phẩm khác

- ACK Dedicated yêu cầu quản trị master/etcd trực tiếp; chỉ cần xét khi duy trì cluster legacy. **Không đề xuất dựng mới ngoài kịch bản ngoại lệ được sản phẩm hỗ trợ**.
- **ACK Serverless cluster kiểu cũ** không còn cho người dùng mới tạo từ **17/02/2025** theo thông báo sản phẩm; đánh giá **ACS** hoặc ACK Managed kết hợp serverless compute cho dự án mới.
- **ACK Edge** có điều kiện node/đường truyền riêng; không áp dụng toàn bộ quy tắc network/HA của cluster cloud thông thường mà không đọc hướng dẫn Edge.

## 6. Ma trận trách nhiệm chia sẻ: ai thực sự phải làm gì?

| Hạng mục | Alibaba Cloud trong ACK Managed | Khách hàng / Platform team |
| --- | --- | --- |
| Hạ tầng control plane | Cấp/duy trì compute, storage, networking cho API Server/etcd/controllers | Chọn edition/SLA, cấu hình cluster, quan sát mức dịch vụ |
| API Server, scheduler, controller-manager, etcd | Triển khai, hardening, monitoring, lifecycle, patches và chứng thư lõi | Không sửa trực tiếp component runtime; dùng API/config được hỗ trợ |
| Availability của control plane | Multi-replica và triển khai theo zone khả dụng | Chọn region/edition; quản lý API load, webhook và automation gây quá tải |
| Control-plane upgrades | Cung cấp quy trình, precheck và thực thi nâng cấp theo gói | Lập lịch, sửa deprecated APIs, quyết định nâng cấp, kiểm thử workloads |
| Worker ECS nodes | Cung cấp dịch vụ ECS và công cụ node pool | Chọn type/image/zone, quota, network, OS/kubelet lifecycle theo node-pool mode |
| Managed node pool | Tự động hóa vá OS/kubelet theo cấu hình hỗ trợ | Cấu hình policy, image, maintenance, kiểm tra rollout; custom OS image cần quản lý patch thủ công |
| CNI, CSI, CoreDNS, Ingress và add-ons | Cung cấp phiên bản/tích hợp theo sản phẩm; hỗ trợ O&M cho loại managed add-on phù hợp | Bật/tắt, cấu hình, sizing, network/storage policy, phiên bản và health |
| RBAC, kubeconfig, ServiceAccount, RAM | Cung cấp cơ chế xác thực/ủy quyền và công cụ thu hồi | Cấp đúng quyền, xoay/thu hồi credentials, xét namespace và audit |
| Container images và supply chain | ACR/registry/tooling theo sản phẩm lựa chọn | Quét image, ký/ghim digest, kiểm tra dependencies, secrets và quyền image pull |
| Workload, readiness, HPA, PDB | Cung cấp Kubernetes APIs | Viết manifest và cấu hình, min replicas, graceful shutdown, autoscaling |
| Dữ liệu ứng dụng | RDS/OSS/NAS/cloud disk theo SLA dịch vụ tương ứng | Schema, consistency, backup, retention, restore, RPO/RTO |
| Quan sát/audit | ACK tích hợp SLS/Managed Prometheus/CloudMonitor | Bật dịch vụ, retention, cảnh báo, ứng phó sự cố và chi phí |
| DR đa region | Cung cấp VPC/CEN/DNS/LB và các dịch vụ cần thiết | Thiết kế replication, failover, recovery tests và data residency |

**Mô hình trách nhiệm là theo từng lớp**, không phải chia đều một nửa. ACK quản lý thành phần hạ tầng không thay cho **SRE of application**, IAM administrator hoặc DBA.

### 6.1 Managed node pool có thay trách nhiệm OS không?

Với **managed node pools**, Alibaba Cloud có thể tự động hóa vá lỗ hổng OS và nâng cấp kubelet theo **policy do người dùng chọn**, kết hợp Security Center. Tuy nhiên:

- Node-pool policy không đảm bảo mọi lần maintenance không ảnh hưởng ứng dụng.
- Ứng dụng cần **nhiều replica, PDB, drain/terminationGracePeriod, readiness/liveness probes** để chịu việc node được thay/vá.
- **Custom OS image** có thể yêu cầu người dùng tự vá OS; không giả định gói managed lo toàn bộ software do mình cài.
- Người vận hành vẫn phải theo dõi lỗi patch, version skew, node Ready, disk pressure và cloud quota.

## 7. Tính sẵn sàng cao: control plane HA không phải application HA

### 7.1 Control plane do ACK Managed bố trí

Tài liệu kiến trúc HA của Alibaba Cloud cho biết các thành phần lõi managed có **ít nhất hai API Server replicas và ba etcd replicas**. Ở vùng hỗ trợ nhiều zone, chúng được bố trí **multi-AZ**; ở nơi chỉ có một zone, hệ thống dựa trên các node/replicas riêng. ACK chịu trách nhiệm health monitoring và cơ chế vận hành của những bản sao này.

Điều đó tăng khả năng chịu lỗi của **Kubernetes API** nhưng không có nghĩa:

- Mọi yêu cầu kubectl không bao giờ bị timeout hoặc rate limited.
- Một cluster/region không thể gặp sự cố diện rộng.
- Pod trên ECS ở **một zone duy nhất** vẫn phục vụ được khi zone đó hỏng.
- Data backend như RDS/OSS/Redis có cùng bản sao và recovery policy.

### 7.2 Data plane phải được thiết kế độc lập

Đối với ứng dụng orders-api:

~~~mermaid
flowchart TB
  USER["Client"] --> LB["ALB"]
  subgraph VPC["VPC tại một region"]
    subgraph AZ1["Zone A"]
      A["ECS Node A"] --> PA["orders-api Pod A"]
    end
    subgraph AZ2["Zone B"]
      B["ECS Node B"] --> PB["orders-api Pod B"]
    end
  end
  LB --> PA
  LB --> PB
  PA --> DB["RDS High Availability"]
  PB --> DB
  CP["ACK Managed control plane: multi-replica"] -. "Desired state / scheduling" .-> A
  CP -. "Desired state / scheduling" .-> B
~~~

Các điều kiện workload phải đáp ứng:

1. **ReplicaCount ≥ 2** cho thành phần cần HA, phân bố giữa các node/zone theo topology spread hoặc pod anti-affinity.
2. **PodDisruptionBudget (PDB)** để hạn chế số replica bị ngắt đồng thời trong drain/upgrade tự nguyện; PDB không ngăn tất cả sự cố bất ngờ.
3. **Readiness probe** phản ánh khả năng phục vụ thật; **liveness probe** dùng để khôi phục process treo, tránh cấu hình quá nhạy gây restart liên tục.
4. **Graceful shutdown** để hoàn tất request/commit offset và drain kết nối.
5. **Cluster autoscaler/virtual node** được cấu hình đủ công suất; HPA tăng replicas nhưng vẫn Pending nếu không có node đủ CPU/RAM.
6. **Database/storage HA và backup** phù hợp RPO/RTO; node HA không thay thế dữ liệu HA.

### 7.3 Kịch bản lỗi và hậu quả

| Sự cố | Control plane | Pod/traffic | Hướng xử lý |
| --- | --- | --- | --- |
| Một API Server replica lỗi | ACK tự phục hồi theo HA design | Thường không cần dừng toàn workload; có thể có API latency | Theo dõi API error/health |
| API Server endpoint không truy cập | kubectl, controller/scheduler có thể gián đoạn | Một số Pods cũ có thể tiếp tục chạy | Kiểm tra CLB, DNS, ACL, VPC, auth |
| Một worker ECS mất | Control plane còn khỏe | Pods trên node mất; controllers reschedule nếu có capacity | Node pool + zone spread + replicas |
| VPC/vSwitch route sai | API/node kết nối bị ảnh hưởng | Pod network, image pull, RDS có thể lỗi | Kiểm tra SG/route/CNI/PrivateZone |
| RDS outage | Control plane có thể hoàn toàn khỏe | API trả lỗi nếu dependency thiết yếu không sẵn sàng | Database HA/DR, app retry/circuit breaker |
| Admission webhook lỗi | API request tạo/sửa resource có thể bị deny/timeout | Các Pod hiện có có thể tiếp tục | Webhook HA, timeout, failure policy |
| Region outage | Control/data plane cùng region có thể không sẵn sàng | Dịch vụ mất nếu không có DR | Multi-region replication, GTM/DNS failover, backup/restore |

## 8. Kết nối tới API Server: private CLB, public endpoint và DNS

### 8.1 Private API endpoint

Khi tạo ACK Managed cluster, dịch vụ tạo một **private-facing Classic Load Balancer (CLB)** dành cho **Kubernetes API Server**. Kubelet, kube-proxy và các công cụ trong VPC kết nối tới địa chỉ/API Server endpoint thích hợp. Đây là **cổng quản trị Kubernetes**, không phải ALB phục vụ HTTP của ứng dụng.

**Không xóa, tắt hoặc đổi listener của CLB dành cho API Server bằng ECS/SLB console**: đây là thành phần do ACK sử dụng, xóa sai có thể khiến cluster không truy cập được và rất khó khôi phục. Tài liệu ACK cảnh báo rõ không sửa tài nguyên cloud được quản lý trực tiếp khi chưa có quy trình hỗ trợ.

### 8.2 Public API endpoint

Khi cần kubectl từ Internet, có thể mở **public API endpoint** thông qua EIP gắn với CLB của API Server, nếu cluster/region cho phép. Hạn chế:

- Ưu tiên **private access** qua VPN/Express Connect/bastion có kiểm soát thay vì mở API công khai.
- Nếu bật public, giới hạn **IP nguồn**, yêu cầu credentials phù hợp và bật audit.
- API Server dùng **port 6443** trong tài liệu ACK.
- **Quan trọng:** public và private endpoint chia sẻ **cùng CLB**; ACL cấu hình ở listener có thể áp dụng **đồng thời lên cả hai đường**, không thể đặt hai ACL độc lập trên cùng CLB theo cơ chế này.
- Một ACL whitelist chỉ chứa IP của laptop cá nhân mà bỏ IP/node CIDR có thể vô tình **chặn kubelet/kube-proxy nội bộ**, làm node **NotReady**.

Không áp dụng rule security/ACL chỉ dựa trên thử nghiệm kubectl từ máy mình mà không kiểm tra đường điều khiển của nodes.

### 8.3 API Server hostname và PrivateZone

Theo thông báo sản phẩm năm 2026, các ACK Managed Basic/Pro cluster mới từ **11/2024** và Kubernetes **1.20+** dùng domain cho kết nối **node → API Server** thay vì chỉ dùng static IP. Dạng domain:

~~~text
apiserver.<cluster-id>.<region-id>.cs.aliyuncs.com
~~~

ACK giải quyết tên này nội bộ qua **PrivateZone** trong VPC. Nếu chỉnh DNS của ECS worker qua DHCP option sets hoặc custom DNS, cần **forward/resolution** cho domain trên qua DNS nội bộ được chỉ định trong tài liệu, nếu không node có thể mất kết nối control plane.

**Điểm thực hành:** khi một loạt node bất ngờ NotReady sau thay DNS, hãy kiểm tra **name resolution từ node** trước khi restart cả cluster. Không cố thay API Server hostname do ACK cấp.

## 9. Xác thực và phân quyền: RAM, RBAC, ServiceAccount

ACK có **ít nhất hai lớp phân quyền** cần phân biệt:

1. **Alibaba Cloud RAM**: ai được quản lý tài nguyên cluster qua ACK console/OpenAPI và cloud resources liên quan.
2. **Kubernetes RBAC**: người dùng/service account được đọc, tạo, sửa, xóa resource nào bên trong cluster hoặc namespace.

Một người có RAM permission xem cluster **không tự có quyền sửa mọi Deployment** nếu RBAC không cấp. Ngược lại, một kubeconfig với RBAC quá rộng bị lộ có thể nguy hiểm ngay cả khi người sở hữu gốc không còn dùng RAM account.

### 9.1 Quyền điều hành theo vai trò

| Persona | RAM quyền nên có | Kubernetes RBAC nên có |
| --- | --- | --- |
| Platform administrator | Quản trị ACK cluster/node pool trong phạm vi cần thiết | cluster-admin hoặc quyền hẹp theo tác vụ, được kiểm toán |
| Developer team A | Xem cluster/được phép truy cập cần thiết | CRUD Deployment/Pod/ConfigMap trong **namespace team-a**, không cấp quản trị cluster |
| CI/CD deployer | Chỉ truy cập cluster cụ thể theo pipeline | Apply/rollout trong namespace đúng, không sửa ClusterRoleBinding |
| Auditor/Security | Đọc cấu hình, audit logs | get/list/watch các tài nguyên phù hợp, tránh đọc Secrets nếu không cần |
| Application Pod | Runtime identity theo workload | ServiceAccount rất hẹp; Cloud API dùng RRSA/STS phù hợp |

**RBAC không có rule Deny giống RAM policies**: Role/ClusterRole chủ yếu liệt kê quyền được Allow; không được cấp thì không có quyền. Hãy chọn **Role/RoleBinding** trong namespace khi có thể, tránh **ClusterRoleBinding tới cluster-admin** vì tiện.

### 9.2 Ví dụ Kubernetes Role và RoleBinding

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-maintainer
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-maintainer-binding
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: deployer
    namespace: team-a
roleRef:
  kind: Role
  name: deployment-maintainer
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deployer
  namespace: team-a
~~~

Manifest minh họa **Kubernetes RBAC thuần** và chỉ grant đối tượng **ServiceAccount deployer**, **không trực tiếp cấp quyền cho RAM user**. Việc ánh xạ RAM user/role sang Kubernetes identities cần dùng cơ chế ACK **Authorizations** được hỗ trợ. Cũng không gắn ServiceAccount deployer vào mọi Pod ứng dụng; workload runtime nên dùng ServiceAccount khác có ít quyền hơn.

### 9.3 Kubeconfig là credential nhạy cảm

- File **kubeconfig** chứa endpoint, chứng thư/token hoặc thông tin xác thực; không commit lên Git, log CI hoặc gửi qua chat.
- Thu hồi credential ngay khi có nghi ngờ lộ; phân quyền theo namespace/service ownership.
- **Xóa RAM user/role không tự động thu hồi mọi quyền trong kubeconfig cũ** theo tài liệu ACK. Khi offboarding, phải **revoke kubeconfig và dọn RBAC bindings** liên quan theo quy trình.
- Kubernetes ServiceAccount token và RAM STS role cho Pod là hai loại danh tính khác nhau. Nếu Pod cần OSS/RDS/API Alibaba Cloud, cân nhắc **RRSA/workload identity** theo sản phẩm, tránh gắn AccessKey dài hạn trong ConfigMap/Secret hoặc image.

### 9.4 Admission + namespace quota

Khách hàng nên thiết lập **ResourceQuota, LimitRange, Pod security/admission policies và namespace separation** để tránh một nhóm dùng hết năng lực. Chúng hoạt động ở lớp Kubernetes API/control plane, nhưng **không được Alibaba Cloud tự thiết kế đúng cho ứng dụng của bạn**. Admission webhook do tổ chức viết cần có HA và kiểm thử vì lỗi webhook có thể chặn request.

## 10. Chuẩn bị tạo ACK Managed cluster an toàn

### 10.1 Kế hoạch trước khi tạo

| Quyết định | Ví dụ minh họa | Lý do |
| --- | --- | --- |
| Region | Singapore (ap-southeast-1) | Data residency, latency, giá, vùng hỗ trợ |
| Edition | ACK Managed Pro | Production cần SLA và khả năng quan sát/control-plane capacity |
| Kubernetes version | Phiên bản đang được ACK hỗ trợ | CNI/CSI/Helm, API compatibility, security patches |
| VPC | 10.40.0.0/16 | Ranh giới mạng, kết nối RDS/OSS/private endpoint |
| vSwitch | Zone A 10.40.1.0/24; Zone B 10.40.2.0/24 | Worker HA, đủ IP cho ENI/Pod |
| CNI | Terway hoặc Flannel theo nhu cầu | Pod IPAM, NetworkPolicy, hiệu năng/vận hành |
| Service CIDR / Pod CIDR | Dải tách biệt với VPC/on-prem | Tránh overlap và route blackhole |
| API endpoint | Private; public tắt nếu không cần | Giảm bề mặt tấn công |
| Node pool | Ít nhất hai zone, instance type phù hợp | Tính sẵn sàng và capacity |
| RAM roles/RBAC | Platform, developer, CI/CD tách quyền | Least privilege |
| Add-ons | CoreDNS, ingress, CSI, logging, CNI | Nền ứng dụng thực tế |
| Backup & observability | SLS, Prometheus, RDS/OSS backup | Giám sát/restore, phát hiện drift |
| Cost tags | project=orders, env=lab/prod, owner=platform | Cost allocation, inventory |

Lưu ý: với **Terway**, Pod IP có thể tiêu thụ dải địa chỉ VPC/vSwitch theo mode; với **Flannel** và các CNI khác, cách cấp IP/route khác. Không cấp vSwitch quá nhỏ nếu nhóm dự định chạy nhiều Pods/ENIs; kiểm tra CIDR cả các môi trường hybrid liên vùng.

### 10.2 Quy trình khởi tạo ở mức khái niệm

1. Chuẩn bị VPC, vSwitch nhiều zone, security group, NAT/egress theo yêu cầu, RAM service-linked roles.
2. Trong **ACK Console → Clusters → Create Cluster**, chọn **ACK Managed** và edition/version được hỗ trợ.
3. Chọn VPC/vSwitch, CNI, Service CIDR, endpoint API Server và các tùy chọn bảo mật.
4. Tạo/node pools hoặc chọn managed nodes theo yêu cầu; chọn image, instance types, labels/taints, zone distribution.
5. Bật các add-ons cần thiết; xác minh chúng đã khỏe và có thể kéo image.
6. Cấu hình RAM/RBAC, kubeconfig phù hợp; kiểm tra API Server private endpoint và audit.
7. Triển khai một workload stateless lab, kiểm tra Pod Ready/Service/Ingress từ cả hai zone.
8. Xác nhận CloudMonitor/Prometheus/SLS, cost tags và backup policy trước production.

**Không coi nhấn Create thành công là production ready.** Một cluster có control plane khỏe vẫn có thể không có worker capacity, CNI lỗi, thiếu NAT cho image pull hoặc RDS không cho kết nối từ Pod.

### 10.3 Ví dụ deployment stateless có các probe

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: team-a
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
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/orders/api:1.8.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 20
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: team-a
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

**Cảnh báo:** registry.example.com là placeholder; manifest trên cần **namespace team-a**, image/credentials có thật, node capacity và readiness path do ứng dụng cung cấp. **PDB minAvailable=2** giúp hạn chế gián đoạn tự nguyện khi có ba Pods khỏe, nhưng **không bảo vệ** khỏi lỗi đồng thời của hai node, node preemption hoặc outage vùng. Muốn phân bố zone, bổ sung **topologySpreadConstraints/anti-affinity** với labels/zone topology có thật.

## 11. Nâng cấp control plane và worker nodes

Kubernetes có vòng đời phiên bản và các API bị deprecate. Mặc dù Alibaba Cloud **thực hiện** việc nâng cấp control plane trong ACK Managed, khách hàng vẫn phải chuẩn bị và quyết định thời điểm nâng cấp theo khả năng ứng dụng.

### 11.1 Quy trình đúng

1. Xác nhận phiên bản Kubernetes hiện tại, ngày hết hỗ trợ và **đích upgrade** được ACK cung cấp.
2. Chạy **ACK upgrade precheck**: deprecated APIs, component compatibility, cloud resources, node OS/runtime, storage/network.
3. Sao lưu **application configuration và persistent data**; xuất manifests/GitOps state và thử restore theo yêu cầu RPO/RTO.
4. Kiểm tra availability: Pod replicas, PDB, autoscaling headroom, các zone, ALB backend health, SLS/Prometheus.
5. **Nâng cấp control plane qua ACK console/OpenAPI** được hỗ trợ; theo dõi sự kiện/API latency.
6. **Nâng cấp node pools** theo batch, drain/pause theo chính sách và kiểm tra ứng dụng sau mỗi đợt.
7. Xác nhận controller/CSI/CNI/CoreDNS/Ingress compatibility; đo end-to-end SLO và sửa workload nếu dùng API không tương thích.

### 11.2 Phân biệt hành vi control plane và node upgrade

| Công việc | Alibaba Cloud | Người dùng |
| --- | --- | --- |
| Nâng phiên bản kube-apiserver, scheduler, etcd components | Thực thi theo lộ trình ACK | Chọn/đặt lịch, precheck, theo dõi tác động API |
| Nâng cấp kubelet/container runtime | ACK tooling/managed node pool hỗ trợ | Chọn policy, giám sát drain/replacement, xử lý custom images |
| Deprecated Kubernetes APIs | Cảnh báo qua precheck/docs | **Sửa manifests, Helm charts, operators, admission webhooks** |
| Đảm bảo Pods chịu node drain | Không tự sửa app | Replicas, readiness, PDB, lifecycle hooks, graceful shutdown |
| Backup dữ liệu ứng dụng | Công cụ ACK/Cloud Backup/OSS có thể hỗ trợ | Quyết định dữ liệu nào cần backup, retention, test restore |
| Rollback Kubernetes version | **Không mặc định được đảm bảo** | Xây dựng contingency/cluster migration/DR trước nâng cấp |

**Chính sách version skew cập nhật từ 07/07/2026:** đối với ACK Managed cluster **Kubernetes 1.30 trở lên**, tài liệu cho phép **control plane trước kubelet thấp nhất tối đa hai minor versions** trong quá trình nâng cấp theo điều kiện hỗ trợ; node pool có thể nâng trực tiếp tới phiên bản control plane. Không áp dụng cơ học quy tắc này cho bản Kubernetes cũ hoặc khác edition. Chỉ làm theo đích upgrade và precheck hiện tại của ACK.

**Rủi ro khi thay đổi control plane parameters:** Pro edition có giao diện cấu hình một số tham số kube-apiserver/scheduler/controller. Chỉnh sai có thể **restart control plane** và gây downtime API. Không tự truy cập/patch manifest control plane hay thay đổi tham số IaaS ngoài giao diện ACK được hỗ trợ.

## 12. Giám sát control plane, data plane và application

### 12.1 Ba lớp telemetry

| Lớp | Chỉ số & dấu hiệu | Công cụ/dữ liệu tham khảo |
| --- | --- | --- |
| **Control plane** | API latency, request rate, 4xx/5xx, etcd health/size/latency, scheduler throughput, controller queue | ACK Managed Pro control-plane dashboards, Managed Service for Prometheus, SLS |
| **Data plane** | Node Ready/NotReady, CPU/memory/disk pressure, kubelet, CNI, CoreDNS, CSI, image pulls | CloudMonitor, ack-node-problem-detector, Kubernetes events, Prometheus |
| **Ứng dụng** | Pod Ready, restarts/OOMKilled, HTTP 5xx, p95/p99, queue backlog, DB errors | ALB metrics, SLS application logs, tracing/APM, synthetic probes |

**Không lấy một metric duy nhất làm bằng chứng cluster khỏe**: API Server 200 nhưng Pods CrashLoopBackOff vẫn là outage; Pods Running nhưng CoreDNS lỗi có thể không gọi được RDS; ALB healthy nhưng database hỏng có thể khiến mọi request trả 500.

### 12.2 Cluster auditing

ACK có **API Server audit logs**, có thể đưa vào **Simple Log Service (SLS)**:

- Ai tạo/xóa Deployment, RoleBinding, Secret hoặc thay đổi quyền.
- Lệnh/đối tượng nào bị từ chối hoặc gây lỗi admission.
- Các API request bất thường và dấu vết khi sự cố thay đổi cấu hình.

SLS có **phí dữ liệu và retention**. Khi bật auditing, cần lọc thông tin nhạy cảm, hạn chế quyền đọc log, chọn thời gian giữ và cảnh báo những hành vi rủi ro như **tạo ClusterRoleBinding cluster-admin**, xóa namespace hoặc tắt auditing.

**ActionTrail** ghi nhận thao tác Alibaba Cloud control plane (ACK/OpenAPI, RAM, ECS/SLB) và **Kubernetes API audit** ghi nhận request tới kube-apiserver; đây là **hai nguồn audit khác nhau**, dùng cùng nhau để xác định ai đổi cấu hình.

### 12.3 Các câu lệnh chẩn đoán không sửa cluster

~~~bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get deploy -A
kubectl get pdb -A
kubectl get --raw='/readyz'
kubectl get --raw='/livez'
~~~

Những lệnh này chỉ đọc và cần kubeconfig/RBAC phù hợp. Trên production, tránh **kubectl get --all-namespaces -o yaml** vào terminal chia sẻ vì có thể lộ thông tin nhạy cảm của cấu hình.

## 13. Sự cố điển hình và cách phân tầng điều tra

| Triệu chứng | Lớp nghi ngờ | Kiểm tra trước |
| --- | --- | --- |
| kubectl timeout toàn cluster | API endpoint/CLB/route/DNS/control plane | Private endpoint, CLB/ACL, VPC, API health, ACK status |
| Laptop không kết nối được, node vẫn Ready | Public endpoint, EIP, IP whitelist, kubeconfig | Kết nối private/public, port 6443 và ACL |
| Node đột ngột NotReady hàng loạt sau đổi DNS | Node → API Server FQDN resolution | PrivateZone, node DNS/DHCP, đúng cluster VPC |
| kubectl 403 Forbidden | Kubernetes RBAC hoặc RAM access chain | Caller identity, kubectl auth can-i, Authorizations |
| kubectl apply thành công nhưng Pod Pending | Scheduler/requests/taints/quota/stock | kubectl describe pod, node allocatable, node autoscaler |
| Pod Running nhưng Service không trả response | App readiness, labels, endpoints, CNI, SG | Pod Ready, Service selector, logs, NetworkPolicy |
| Deployment rollout mắc kẹt | ImagePullBackOff, CrashLoopBackOff, quota, PDB | Events, image registry permissions, readiness |
| HPA tăng replicas nhưng không có capacity | Worker pool/ECI/ACS resource limits | Pending reasons, vSwitch IP, ECS stock, quotas |
| Upgrade precheck thất bại | Deprecated API, component, OS/runtime | ACK precheck chi tiết và kế hoạch sửa manifests |
| Control plane khỏe nhưng toàn bộ API người dùng lỗi | RDS/OSS/ALB/network/app | Application/ALB metrics, dependency health, DB connection |
| SLS không có audit log | Tính năng audit chưa bật/quota/retention | ACK auditing, SLS project/logstore và permissions |
| Chi phí còn tăng sau khi scale workload về 0 | Cluster Pro management fee, ECS nodes, CLB/NAT/EIP/disk | Bills theo từng sản phẩm, cluster lifecycle và node pools |

**Đường điều tra:** xác định **Region/ClusterId/edition** → **ACK cluster status** → **API Server reachability và auth** → **nodes/CNI/CSI/CoreDNS** → **Pod readiness và workload errors** → **cloud resources và chi phí**. Không chạy các lệnh xóa/khởi động lại CLB/ECS do ACK quản lý khi chưa hiểu nguyên nhân.

## 14. Backup, khôi phục và DR: managed etcd không thay thế backup ứng dụng

Phải phân biệt **HA của etcd/control plane** với **khôi phục Kubernetes workloads và dữ liệu**:

| Loại dữ liệu | Nằm ở đâu? | Chủ sở hữu kế hoạch backup |
| --- | --- | --- |
| API objects Kubernetes | etcd managed (theo ACK Managed) | Alibaba Cloud vận hành hạ tầng etcd; khách hàng duy trì manifests/GitOps state có thể tái lập |
| Kubernetes Secrets | Kubernetes API/etcd hoặc secret integration | Khách hàng kiểm soát quyền, encryption policy, vòng đời credential |
| PersistentVolume | Cloud disk/NAS/CSI tùy cấu hình | Khách hàng đặt snapshot/backup, test restore |
| Database nghiệp vụ | RDS/PolarDB hoặc DB tự quản | DBA/application owner chọn HA/backup và consistency |
| Container image | Alibaba Cloud Container Registry (ACR) hoặc registry khác | Nhóm ứng dụng giữ version/digest và quyền image |
| Application configuration | Git/Helm/ConfigMap/Secret store | Platform/application owner versioning và recovery |
| Audit logs | SLS/ActionTrail | Security/Platform owner thiết lập retention và quyền |

ACK cung cấp công cụ **migrate-controller/backup applications** và có thể kết hợp cloud disk snapshot/Cloud Backup. Tuy nhiên **backup ứng dụng có giới hạn**, ví dụ resource đang bị xóa khi backup hoặc plugin CSI không tương thích. Cần kiểm tra điều kiện và **diễn tập restore sang một cluster khác** thay vì chỉ tin rằng etcd có nhiều replicas.

**Disaster Recovery nhiều region** là thiết kế độc lập: tạo cluster ở region thứ hai, nhân bản dữ liệu ứng dụng, đồng bộ manifests/secrets theo chính sách, chọn network/DNS failover (như Global Traffic Manager), xác định RPO/RTO và diễn tập chuyển vùng.

## 15. Chi phí ACK: control plane managed có thể vẫn phát sinh phí

### 15.1 Những thành phần phải tính

| Hạng mục | ACK Managed Pro | ACK Managed Basic |
| --- | --- | --- |
| **Cluster management fee** | **Có**, tính theo giờ và edition, bao gồm Pro XL tiers khi chọn | **Không thu management fee** theo billing hiện hành |
| **Worker ECS compute** | Có phí ECS + disk riêng | Có phí ECS + disk riêng |
| **API Server CLB** | Phí cloud resource riêng | Phí cloud resource riêng |
| **Public API EIP/NAT** | Theo tài nguyên được cấp/sử dụng | Tương tự |
| **ALB/CLB/NLB phục vụ ứng dụng** | Theo sản phẩm và traffic | Tương tự |
| **CNI/VPC egress, storage, backup** | Có thể có phí NAT, EIP, cloud disk, NAS, OSS | Tương tự |
| **SLS/Prometheus/APM/ACR** | Tùy dịch vụ bật, retention và usage | Tương tự |

**ACK Managed control plane không đồng nghĩa free.** Với Pro, khách hàng trả **cluster management fee**, còn hạ tầng master của Managed không được tính như các ECS master do khách hàng tự vận hành. Trong mô hình Dedicated legacy, các master nodes là ECS của khách hàng và có phí compute.

### 15.2 Công thức dự toán

~~~text
TCO_ACK_30_days =
    Cluster_management_fee_per_hour × billable_hours
  + Sum(ECS_worker_instance_hourly_price × worker_hours)
  + Cloud_disk_snapshot_NAS_OSS
  + API_Server_CLB_EIP_NAT
  + ALB_and_public_network
  + SLS_Prometheus_ACR_and_monitoring
  + Managed_database_and_other_dependencies

Không tính phí bằng cách chỉ nhân số Pods với giá ECS.
~~~

Ví dụ **hoàn toàn giả định**, 30 ngày = 720 giờ, một cluster Pro có phí quản lý **0,08 USD/giờ**, ba worker ECS giá **0,10 USD/giờ/worker**:

~~~text
Management: 720 × 0,08 = 57,60 USD/tháng
ECS workers: 3 × 720 × 0,10 = 216,00 USD/tháng
Tổng hai khoản trên = 273,60 USD/tháng
Chưa gồm CLB, disk, NAT, ALB, Internet egress, SLS và các sản phẩm khác.
~~~

**Không coi số USD minh họa là bảng giá hiện hành.** Dùng **Alibaba Cloud Pricing Calculator**, **Cost Insights** và trang **Expenses and Costs** để kiểm tra đúng edition, region, loại worker và billing method. Khi tắt/xóa workload, các worker nodes, CLB, NAT, EIP, logs hoặc disk còn tồn tại **vẫn có thể phát sinh phí**. Xóa cluster phải kiểm tra tài nguyên phụ trợ và dữ liệu cần giữ lại.

## 16. Bài thực hành: xác định ranh giới quản lý cho orders-api

**Bối cảnh lab:** nhóm xây hệ thống orders-api trên Alibaba Cloud Singapore, có ACK Managed Pro, hai vSwitch ở hai zone, ALB public, RDS managed, OSS cho file và ba Pods stateless.

### 16.1 Nhiệm vụ

1. Vẽ sơ đồ có **kube-apiserver, etcd, scheduler, controller-manager, CCM, CLB API**, hai ECS nodes, kubelet/containerd, CNI, CoreDNS, CSI, ALB và RDS/OSS.
2. Lập bảng phân công **Alibaba Cloud / Platform / Developer / Security / DBA** cho 10 thành phần bất kỳ; ghi rõ ai sửa tham số và ai được quyền xem log.
3. Giải thích vì sao **kubectl apply thành công** nhưng hai Pods có thể **Pending** vì node thiếu CPU.
4. Mô tả điều xảy ra khi **API Server tạm mất kết nối**: phần nào có thể vẫn chạy, phần nào khó cập nhật? Không trả lời “cluster chắc chắn dừng”.
5. Đề xuất cấu hình **private API endpoint**, RAM/RBAC theo namespace, kubeconfig rotation và audit để không phải mở public 6443 cho mọi IP.
6. Chọn PDB/replica/topology phù hợp để khi một ECS node cần maintenance, API vẫn phục vụ.
7. Lập kế hoạch **control-plane upgrade + node-pool upgrade** có precheck, rollback/DR plan và kiểm tra deprecated API.
8. Đưa ra dashboard gồm **API 5xx/p99, etcd latency, Pending Pods, Node Ready, ALB 5xx, RDS connections, SLS audit và hourly cost**.
9. Thiết kế backup/restore **manifests + RDS data + PVC nếu có**, thử phục hồi ở môi trường khác.
10. Tính TCO minh họa mục 15; giải thích tại sao **control plane managed** không làm phí ALB/NAT/ECS/disks biến mất.

### 16.2 Kiểm thử chỉ đọc

Nhóm lab có quyền phù hợp có thể dùng:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get ns
kubectl get pods -n team-a -o wide
kubectl get deploy -n team-a
kubectl get events -n team-a --sort-by=.metadata.creationTimestamp
kubectl get pdb -n team-a
kubectl auth can-i list pods -n team-a
kubectl auth can-i create clusterrolebindings
~~~

Phần **kubectl auth can-i** chỉ đánh giá quyền của **identity đang dùng**, không sửa cluster. Những lệnh này không đủ để xác nhận lưu lượng Internet hay backup phục hồi thành công; cần thêm **application probes**, audit và drill trong lab. Không chạy lệnh **drain/delete node, delete namespace hoặc sửa CLB** khi chưa có phê duyệt rõ.

### 16.3 Đáp án gợi ý

- **ACK Managed phụ trách control plane**, khách hàng phụ trách workload và hầu hết quyết định node/network/security; managed node pools chỉ tự động hóa phần được cấu hình.
- **API Server** xác thực/ủy quyền và nhận resources; **etcd** lưu trạng thái, **scheduler** chọn node, **kubelet** khởi động containers. API accepted không đảm bảo Pods Ready.
- **Control plane HA** có các replicas managed, nhưng **HA của ứng dụng** cần nhiều Pods/nodes/zones, readiness/PDB, load balancer và data backend khỏe.
- **RAM + RBAC** là hai lớp; ServiceAccount được cấp quyền riêng theo workload. Kubeconfig bị lộ phải thu hồi, không chỉ xóa RAM user.
- **CLB API Server** không phải ALB ứng dụng; thay đổi ACL sai có thể chặn cả private và public endpoints.
- **Cluster upgrade** phải đi qua ACK, có precheck và các bước node upgrade được kiểm soát. Deprecated API trong manifests/webhooks thuộc nhóm phát triển khắc phục.
- **etcd managed không sao lưu được dữ liệu hóa đơn trên RDS/PVC**; vẫn cần ứng dụng/data backup, RPO/RTO và restore drill.

## 17. Các lỗi tư duy cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| “Managed nghĩa là Alibaba Cloud sửa mọi Pod lỗi.” | Khách hàng chịu trách nhiệm image, config, readiness và logic ứng dụng |
| “Control plane và worker nodes là cùng một lớp.” | API/etcd/scheduler quản lý trạng thái; workers chạy containers |
| “ACK Managed miễn phí toàn bộ Kubernetes.” | Pro có cluster management fee và cả Basic/Pro đều có phí cloud resources |
| “Xóa CLB của API Server sẽ không sao vì ACK tự cấp lại.” | Tài liệu cảnh báo có thể mất API Server và khó/không thể khôi phục |
| “Kubernetes HPA tự tạo node.” | HPA tăng Pods; node pool/virtual capacity phải đáp ứng |
| “API Server private thì mọi dữ liệu ứng dụng đã private.” | Ingress, Services, RDS/OSS và worker egress có network/permissions riêng |
| “Running Pod chứng minh ứng dụng khỏe.” | Cần readiness, application metrics và synthetic transactions |
| “3 etcd replicas là backup dữ liệu ứng dụng.” | etcd HA cho cluster state, không thay thế backup PVC/RDS/OSS |
| “Xóa RAM user xong thì kubeconfig cũ mất quyền.” | Cần thu hồi kubeconfig và dọn RBAC bindings |
| “Pro Auto Mode nghĩa là không cần SRE.” | Khách hàng vẫn quản lý workloads, network, IAM, DR và incident response |
| “Nâng cấp control plane sẽ tự sửa mọi chart deprecated.” | Nhóm ứng dụng phải kiểm tra API compatibility và rollout |

## 18. Tài liệu Alibaba Cloud chính thức

Những trang sau là nguồn tra cứu phù hợp cho bài học, theo các tài liệu công bố đến tháng 11/2026. Trước production cần xác minh edition, phiên bản Kubernetes, region, hạn mức, lịch nâng cấp và phí hiện hành:

- [ACK — What is Container Service for Kubernetes?](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/what-is-ack) — kiến trúc ACK Managed, các thành phần control plane, Pro/Basic/Dedicated.
- [ACK — Compare cluster types](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/ack-cluster-overview/) — managed/dedicated, SLA, reserved control plane.
- [ACK — Shared responsibility model](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/shared-responsibility-model) — hạ tầng, nodes, applications, supply-chain và kubeconfig.
- [ACK — High availability architecture](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration) — API Server/etcd replicas và data-plane HA.
- [ACK — Security architecture overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/security-system-overview) — TLS/certificates, RBAC và runtime security.
- [ACK — Configure API Server access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-network-acls-for-the-api-server-of-an-ack-cluster) — private CLB, public EIP, port 6443 và shared ACL.
- [ACK — API Server node connection by domain name](https://www.alibabacloud.com/help/en/ack/product-overview/announcement-of-link-switching-for-node-access-to-the-control-plane-in-ack-managed-clusters) — PrivateZone và node DNS requirements.
- [ACK — Grant RAM/RBAC permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles) — xác thực hai lớp.
- [ACK — Revoke kubeconfig](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/revoke-a-kubeconfig-credential) — offboarding, xử lý credential lộ.
- [ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/) — precheck, control plane/node pools.
- [ACK — Version-skew update 2026](https://www.alibabacloud.com/help/en/ack/product-overview/product-announcement-announcement-changes-on-optimization-of-ack-cluster-upgrade-strategy) — quy tắc từ 07/07/2026.
- [ACK — Best practices for container observability](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/observability-best-practices) — control/data/application metrics và Prometheus/SLS.
- [ACK — Cluster audit logs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/work-with-cluster-auditing) — API audit và chi phí lưu log.
- [ACK — Back up and restore applications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster) — app resources/PVC backup.
- [ACK — Billing for ACK managed clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) — Pro management fee và cloud resources.
- [ACK — ACK Pro reserved control plane](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/ack-pro-provisioned-control-plane) — Pro XL/2XL/4XL.
- [ACK — Auto Mode overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-mode-overview/) — tự động hóa node và control plane theo mô hình mới.
