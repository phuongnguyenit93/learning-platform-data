# Ranh giới trách nhiệm giữa Kubernetes, ứng dụng và các thành phần bổ trợ

> **Chương:** Tổng quan Kubernetes  
> **Phạm vi bài học:** Khi triển khai workload, Kubernetes chịu trách nhiệm điều phối tài nguyên và duy trì trạng thái khai báo; **ứng dụng** chịu trách nhiệm hành vi nghiệp vụ và khả năng vận hành đúng; **các thành phần bổ trợ** cung cấp năng lực kết nối mạng, lưu trữ, quan sát, mở rộng và tự động hóa tùy cách cài đặt. Phân biệt ba nhóm này là điều kiện để thiết kế, cập nhật, giám sát và khắc phục sự cố cluster hiệu quả, an toàn.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích **ranh giới trách nhiệm kỹ thuật** giữa Kubernetes core, các add-on/controller, hạ tầng và đội phát triển ứng dụng.
2. Phân biệt **Kubernetes quản lý đối tượng và vòng đời Pod** với **ứng dụng cung cấp chức năng thực sự cho người dùng**.
3. Nhận biết năng lực nào cần cài đặt/tích hợp thêm: CNI, DNS, Ingress/Gateway controller, CSI, Metrics Server, HPA, node autoscaling, monitoring, cert-manager, backup, GitOps.
4. Giải thích ai chịu trách nhiệm với availability, networking, storage, security, scheduling, scaling, rollout và observability trong một hệ thống thực tế.
5. Sử dụng manifest, lệnh `kubectl` và dấu hiệu sự cố để xác định vấn đề thuộc ranh giới nào trước khi can thiệp.
6. Lập bảng phân công trách nhiệm rõ ràng giữa đội nền tảng và đội ứng dụng, tránh kỳ vọng sai rằng “Kubernetes sẽ tự xử lý mọi thứ”.

---

## 1. Kubernetes điều phối ứng dụng nhưng không hiểu nghiệp vụ của ứng dụng

Kubernetes là nền tảng điều phối container dựa trên mô hình **trạng thái mong muốn** (*desired state*). Người vận hành khai báo ý định qua các đối tượng API như Deployment, Pod, Service, StatefulSet, PersistentVolumeClaim (PVC) hay HorizontalPodAutoscaler (HPA). Các controller, scheduler và kubelet phối hợp để đưa trạng thái thực tế về gần trạng thái mong muốn.

Ví dụ, bạn khai báo:

```yaml
spec:
  replicas: 3
```

với một Deployment, Kubernetes sẽ cố duy trì ba bản sao Pod phù hợp. Kubernetes **không biết** ba bản sao đó có thực sự tính đúng đơn hàng, cập nhật tiền thành công, gửi email một lần duy nhất hoặc phản hồi người dùng dưới 200 ms hay không. Các yêu cầu này thuộc logic và hợp đồng vận hành của ứng dụng.

Hãy tách ba câu hỏi:

| Câu hỏi | Bên chịu trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| **Có bao nhiêu Pod cần tồn tại và chạy ở đâu?** | Kubernetes core và cấu hình workload do đội ứng dụng cung cấp | Deployment yêu cầu 3 replica; scheduler chọn node |
| **Container bên trong Pod phải làm gì để phục vụ nghiệp vụ?** | Đội phát triển/vận hành ứng dụng | API xử lý đơn hàng, transaction, retry, xác thực người dùng |
| **Mạng, bộ nhớ bền vững, certificate, metrics và các đường truy cập được triển khai bằng gì?** | Hạ tầng và thành phần bổ trợ; chủ sở hữu phụ thuộc môi trường | CNI, CSI, Ingress controller, external load balancer, Prometheus |

**Quy tắc quan trọng:** Kubernetes mang đến *cơ chế*; người xây dựng hệ thống phải chọn **chính sách, cấu hình, các bộ điều khiển bổ trợ và cách phối hợp**. Tính sẵn sàng, bảo mật và hiệu năng là kết quả thiết kế toàn hệ thống chứ không phải thuộc tính tự động của việc “đưa container lên Kubernetes”.

### 1.1. Sơ đồ lớp trách nhiệm

```mermaid
flowchart TB
    U["Người dùng / hệ thống bên ngoài"] --> E
    subgraph ADDON["Lớp kết nối và dịch vụ bổ trợ"]
        E["DNS ngoài / Load balancer / Ingress hoặc Gateway"]
        NET["CNI / Service dataplane / DNS cluster"]
        STORE["CSI / storage backend"]
        OBS["Metrics / logging / tracing / alerting"]
    end
    subgraph CORE["Kubernetes core"]
        API["API server / RBAC / admission"]
        CTR["Controllers và scheduler"]
        K["kubelet / container runtime trên node"]
        API <--> CTR
        CTR --> K
    end
    subgraph APP["Lớp ứng dụng"]
        W["Pod và container của ứng dụng"]
        LOGIC["HTTP API / business logic / health endpoints"]
        DATA["Database, cache, broker và dữ liệu nghiệp vụ"]
        W --> LOGIC
        LOGIC --> DATA
    end
    E --> NET
    NET --> W
    K --> W
    STORE --> W
    W -. telemetry .-> OBS
```

Sơ đồ thể hiện **trách nhiệm lô-gic**, không phải đường truyền gói tin hay thứ tự khởi động chính xác. Ví dụ, database có thể chạy trong hoặc ngoài cluster; load balancer có thể do cloud provider cung cấp; một số add-on được triển khai dưới dạng Pod ngay trong Kubernetes.

### 1.2. Phân biệt tài nguyên API, controller và phần mềm chạy thực tế

- **Đối tượng API** là khai báo/trạng thái: `Deployment`, `Service`, `Ingress`, `PVC`, `NetworkPolicy`, `Role`...
- **Controller** quan sát API và hành động theo khai báo: Deployment controller, HPA controller, Ingress controller, CSI external provisioner...
- **Thành phần thực thi/data plane** chuyển quyết định thành hoạt động: `kubelet`, container runtime, CNI plugin, kube-proxy hoặc eBPF-based dataplane, load balancer...
- **Ứng dụng** là process thực thi mã nghiệp vụ bên trong container, sử dụng mạng, storage, biến môi trường và các dịch vụ phụ thuộc.

Do đó, **tạo một tài nguyên API không đảm bảo chức năng bên dưới đã được hiện thực**. Ví dụ, tạo `Ingress` không đủ để tiếp nhận HTTP nếu cluster không có Ingress controller tương ứng; tạo PVC không bảo đảm có volume nếu thiếu StorageClass/provisioner phù hợp; tạo HPA không bảo đảm nhận được CPU metrics.

---

## 2. Kubernetes core cam kết cơ chế gì, và không cam kết điều gì?

### 2.1. Các trách nhiệm của Kubernetes core

| Cơ chế | Kubernetes thực hiện | Giới hạn cần hiểu |
| --- | --- | --- |
| **API và trạng thái khai báo** | Tiếp nhận tài nguyên hợp lệ, cho phép đọc/watch, lưu trạng thái cluster và cung cấp điểm giao tiếp chung | Không kiểm chứng đúng/sai logic nghiệp vụ trong image |
| **Reconciliation** | Các controller đối chiếu `spec` với trạng thái quan sát được và liên tục điều chỉnh | Hội tụ bất đồng bộ; tài nguyên thiếu hoặc cấu hình lỗi có thể ngăn đạt mục tiêu |
| **Scheduling** | Chọn node phù hợp cho Pod dựa trên requests và các ràng buộc | Không tự sinh thêm node trong mọi cluster; không dự đoán chính xác mức tải tương lai |
| **Vòng đời Pod/container** | Kubelet và runtime tạo, chạy, giám sát và xử lý restart container theo khai báo | Không tự sửa lỗi code, deadlock hay phụ thuộc database |
| **Workload controllers** | Deployment/ReplicaSet, StatefulSet, DaemonSet, Job... duy trì kiểu workload tương ứng | Không thay thế thiết kế stateless/stateful đúng của ứng dụng |
| **Service API** | Định nghĩa nhóm backend/địa chỉ truy cập logic và thông tin endpoint | Chuyển tiếp thật phụ thuộc dataplane; Service không bảo đảm ứng dụng phản hồi thành công |
| **Volume API** | Khai báo và điều phối vòng đời, gắn/mount volume phù hợp thông qua các cơ chế tích hợp | Không tự bảo đảm backup, replication, tính nhất quán dữ liệu nghiệp vụ |
| **RBAC cho Kubernetes API** | Cho phép hoặc từ chối thao tác trên tài nguyên Kubernetes | Không phải hệ thống xác thực người dùng cuối của ứng dụng |
| **Probe** | Kubelet gọi endpoint hoặc cơ chế kiểm tra được cấu hình và phản ứng theo kết quả | Probe chỉ đo tín hiệu do ứng dụng định nghĩa; không tự biết tình trạng nghiệp vụ |

**Phạm vi của desired state:** `spec` là **yêu cầu**, `status` phản ánh **quan sát**, `conditions` và `events` hỗ trợ giải thích vì sao hai trạng thái chưa khớp. Kubernetes cố gắng hội tụ trong những điều kiện hệ thống cho phép, không bảo đảm tức thời.

### 2.2. Những kỳ vọng thường vượt quá ranh giới Kubernetes

| Kỳ vọng sai | Ranh giới thực tế |
| --- | --- |
| “Có Deployment 3 replicas thì ứng dụng luôn sẵn sàng.” | Pod có thể `Pending`, chưa `Ready`, thiếu node/volume hoặc đang crash; ứng dụng cần thiết kế HA và kiểm tra end-to-end |
| “Có Service thì tự public lên Internet.” | `ClusterIP` mặc định là dịch vụ nội bộ; truy cập ngoài cần gateway/ingress/load balancer/networking phù hợp |
| “Có HPA là cluster tự có node mới.” | HPA điều chỉnh replicas; node autoscaler/cơ chế provisioning là năng lực riêng khi được cài và cấu hình |
| “Gắn PVC là dữ liệu đã được backup an toàn.” | PVC cung cấp abstraction lưu trữ; backup/restore, khả năng phục hồi và tính nhất quán thuộc thiết kế storage/ứng dụng |
| “RBAC đã bảo vệ endpoint đăng nhập người dùng.” | RBAC áp dụng cho Kubernetes API; API của ứng dụng cần authentication/authorization riêng |
| “Pod `Running` tức là hệ thống nghiệp vụ khỏe.” | `Running` là pha Pod; readiness, logic và dependency có thể vẫn lỗi |
| “Kubernetes tự phát hiện bug và rollback.” | Rollout có thể phát hiện một số tình trạng không đạt tiến độ; rollback thường cần người vận hành hoặc controller bổ trợ đã cấu hình |
| “Có Kubernetes là có logs, traces và cảnh báo tập trung.” | Metrics/log collection, lưu giữ dữ liệu, alerting, tracing cần stack và quy trình riêng |

Tư duy đúng là đặt câu hỏi: **API nào đang khai báo mong muốn; controller nào hiện thực; thành phần nào thực thi; ứng dụng có cung cấp tín hiệu và hành vi cần thiết không?**

---

## 3. Trách nhiệm của ứng dụng: Kubernetes không thể viết thay logic nghiệp vụ

Kubernetes có thể khởi chạy container và thay thế Pod lỗi, nhưng không thể quyết định kết quả thanh toán có đúng, dữ liệu có nhất quán, API có tuân thủ hợp đồng hay không.

### 3.1. Xây dựng image và cấu hình phiên bản

Đội ứng dụng cần bảo đảm:

- Mã nguồn được build/test đúng; image có thể chạy trong môi trường container và chứa dependencies cần thiết.
- Image có phiên bản rõ ràng; trong production nên cân nhắc **pin bằng digest** để tránh tag trỏ đến nội dung khác.
- Ứng dụng xử lý tín hiệu dừng (`SIGTERM`), đóng kết nối và hoàn tất/từ chối công việc đang xử lý an toàn.
- Không ghi dữ liệu nghiệp vụ quan trọng vào filesystem tạm của container nếu dữ liệu cần sống sót sau khi Pod bị thay thế.
- Sử dụng ConfigMap, Secret và cấu hình môi trường có kiểm soát; không nhúng credential thật vào image hoặc repository.

Kubernetes đưa biến môi trường, volume, lệnh khởi chạy đến container theo khai báo. **Chính ứng dụng** phải đọc cấu hình đúng và kiểm tra tính hợp lệ của nó.

### 3.2. Định nghĩa tín hiệu sức khỏe có ý nghĩa

Kubelet cung cấp ba loại probe thường dùng:

| Probe | Câu hỏi được kiểm tra | Phản ứng của Kubernetes |
| --- | --- | --- |
| `startupProbe` | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Khi còn thất bại, trì hoãn liveness/readiness; quá ngưỡng có thể restart container |
| `readinessProbe` | Pod hiện có thể nhận lưu lượng qua cơ chế Service bình thường chưa? | Ghi trạng thái `Ready`, từ đó ảnh hưởng khả năng endpoint được sử dụng |
| `livenessProbe` | Container còn đủ khỏe để tiếp tục chạy mà không cần restart? | Khi vượt ngưỡng thất bại, kubelet restart container theo quy tắc vòng đời |

Kubernetes **chỉ thực hiện phép đo bạn mô tả**. Một endpoint `/healthz` trả HTTP 200 dù ứng dụng đang không xử lý được yêu cầu vẫn có thể khiến probe thành công sai. Ngược lại, biến liveness thành kiểm tra quá nhiều dependency có thể kích hoạt restart hàng loạt khi database gián đoạn ngắn.

Ví dụ phân tầng probe cho API:

```text
/startup   → cấu hình và máy chủ đã khởi động xong
/live      → tiến trình và luồng xử lý chính còn hoạt động
/ready     → API có thể nhận request mới một cách hợp lý
/checkout  → hành vi nghiệp vụ; cần kiểm tra tổng hợp riêng qua SLI/SLO
```

Đây là **thiết kế minh họa**; mỗi ứng dụng phải quyết định tiêu chí `/ready` phù hợp. Readiness có thể cần xét một số phụ thuộc quan trọng, nhưng nên tránh gây hiệu ứng dây chuyền do kiểm tra quá nhạy.

### 3.3. Kiến trúc stateless, stateful và khả năng phục hồi

- **Stateless:** phiên làm việc, file upload hoặc dữ liệu phiên cần nằm ở kho dùng chung hoặc cơ chế thích hợp; nếu dữ liệu chỉ nằm trên Pod, Pod thay thế có thể làm mất trạng thái.
- **Stateful:** ứng dụng/database phải tự có chiến lược tính nhất quán, replication, leadership/failover, migration và phục hồi. StatefulSet cho danh tính Pod ổn định và hỗ trợ volume phù hợp; nó **không tự thực hiện replication dữ liệu của database**.
- **Retry/idempotency:** client hoặc worker phải dùng timeout, retry có backoff và tính idempotent để tránh tính tiền/gửi thông báo nhiều lần. Kubernetes không biết yêu cầu nào an toàn để chạy lại.
- **Shutdown:** trong rolling update hoặc scale down, ứng dụng cần dừng nhận request mới, hoàn thành công việc đang xử lý trong thời gian hợp lý và giải phóng tài nguyên. Kubernetes có `terminationGracePeriodSeconds`; ứng dụng phải thực sự phối hợp.

Ví dụ, nếu một worker xử lý message từ queue bị dừng giữa chừng, khả năng xử lý lại hoặc tránh xử lý trùng thuộc **thiết kế consumer, message broker và giao thức xác nhận**, không phải tự động do Deployment giải quyết.

### 3.4. Sizing và chỉ tiêu chất lượng

Đội ứng dụng cần đo CPU/RAM thực tế để chọn `resources.requests` và `resources.limits` hợp lý. Scheduler dùng **requests** khi xét sức chứa node; giới hạn CPU có thể gây throttling, vượt giới hạn bộ nhớ có thể dẫn đến `OOMKilled`. Số replica phải dựa trên năng lực phục vụ thực tế, mục tiêu độ trễ, peak load và các giới hạn dependency.

Tương tự, Kubernetes không tự định nghĩa:

- **SLI:** tỷ lệ request thành công, p95/p99 latency, backlog của queue.
- **SLO:** ngưỡng dịch vụ cam kết và cửa sổ tính.
- **Business metrics:** đơn hàng hợp lệ, thanh toán trùng, giao dịch lỗi.
- **Dữ liệu và khả năng khôi phục:** RPO/RTO, retention, tính nhất quán khi backup.

Platform có thể cung cấp công cụ quan sát chung, nhưng đội sở hữu ứng dụng phải quyết định **tín hiệu nào phản ánh trải nghiệm người dùng**.

---

## 4. Thành phần bổ trợ: nơi Kubernetes cần sự hiện thực từ hệ sinh thái

Các add-on thường dùng Kubernetes API, chạy thành Pod/DaemonSet hoặc làm việc với hệ thống ngoài cluster. **Không phải mọi cluster đều cài mọi add-on**, và triển khai managed có thể che giấu một phần chi tiết.

| Thành phần | Giải quyết vấn đề | Không tự bảo đảm |
| --- | --- | --- |
| **CNI/network plugin** | Cấp kết nối mạng Pod, routing/overlay và đôi khi NetworkPolicy | Ứng dụng mở đúng cổng, DNS ngoài đúng, mọi plugin đều hỗ trợ policy |
| **Service dataplane** (`kube-proxy` hoặc giải pháp thay thế) | Chuyển lưu lượng của Service đến backend | HTTP/TLS, logic nghiệp vụ, xác thực API |
| **CoreDNS hoặc DNS tương đương** | Phân giải tên Service/Pod theo DNS cluster | Endpoint đích có thể truy cập và ứng dụng đang khỏe |
| **Ingress/Gateway controller** | Biến khai báo routing HTTP/TCP theo API được hỗ trợ thành cấu hình proxy/gateway | Controller có sẵn, DNS public, certificate hợp lệ nếu chưa được tích hợp |
| **External Load Balancer / cloud controller / MetalLB** | Cấp đường vào từ bên ngoài tùy hạ tầng | WAF, rate limiting, domain ownership hay bảo mật ứng dụng |
| **CSI driver / provisioner / snapshotter** | Cấp phát, gắn, mount, snapshot volume tùy storage hỗ trợ | Consistent application backup, phục hồi đã được kiểm thử |
| **Metrics Server / metrics adapter** | Cung cấp resource hoặc custom metrics cho các cơ chế thích hợp | APM, long-term metrics, log aggregation, business SLO |
| **Prometheus / log stack / tracing** | Thu thập, lưu, truy vấn tín hiệu hệ thống và ứng dụng | Tự biết alert nào phản ánh lỗi nghiệp vụ, không cần instrumentation |
| **Cluster Autoscaler / node provisioning** | Điều chỉnh năng lực node khi tích hợp phù hợp | Vô hạn capacity, không phụ thuộc quota/giá/instance availability |
| **cert-manager / external secrets integration** | Tự động hóa vòng đời certificate hoặc lấy secret từ nơi quản lý ngoài | Tự thiết kế xác thực API, cấp quyền đúng, kiểm thử xoay vòng |
| **GitOps controller / CI-CD** | Đưa manifest từ nguồn được quản lý vào Kubernetes | Chất lượng artifact, migration an toàn, rollout thành công về nghiệp vụ |
| **Policy engine / admission webhook** | Áp dụng chính sách kiểm soát tài nguyên | Thay thế code review, kiểm thử hoặc bảo mật toàn diện của ứng dụng |
| **Service mesh (nếu dùng)** | Một số cơ chế quản lý giao tiếp giữa dịch vụ như mTLS/traffic policy | Tự động sửa bug API, chính xác dữ liệu hoặc mọi loại lưu lượng ngoài mesh |

### 4.1. Ranh giới mạng: Service, Ingress và DNS

Giả sử nhóm ứng dụng tạo:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  type: ClusterIP
  selector:
    app: checkout-api
  ports:
    - port: 80
      targetPort: 8080
```

Trách nhiệm theo từng bước:

1. **Đội ứng dụng** khai báo đúng selector và đảm bảo container thực sự lắng nghe cổng `8080`.
2. **Kubernetes** lưu đối tượng Service, controller cập nhật EndpointSlice theo các backend phù hợp và trạng thái endpoint.
3. **Dataplane** của cluster chuyển tiếp đến địa chỉ Pod phù hợp.
4. **DNS cluster** thường cho phép client tìm Service bằng tên.
5. **Ingress/Gateway controller và hạ tầng ngoài**, nếu cấu hình, tạo đường truy cập HTTP từ bên ngoài cluster.
6. **Ứng dụng** xác thực người dùng, thực thi nghiệp vụ và gửi HTTP response đúng.

`Service.type: LoadBalancer` thể hiện yêu cầu có cân bằng tải bên ngoài, **không có nghĩa mọi môi trường đều cấp được địa chỉ public**. Trong cluster bare-metal thường phải có cơ chế tích hợp bổ sung; trong cloud thì kết quả phụ thuộc provider, quyền, quota và cấu hình.

Tương tự, đối tượng `NetworkPolicy` chỉ có hiệu lực nếu **network plugin thực thi chính sách đó**. Một manifest policy hợp lệ nhưng CNI không hỗ trợ có thể tạo cảm giác an toàn sai.

### 4.2. Ranh giới storage: PVC là yêu cầu tài nguyên, không phải bản sao lưu

Xét manifest:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
  # storageClassName: <ten-storage-class-co-san>
```

- **Ứng dụng/workload** yêu cầu volume, mount đúng đường dẫn, biết định dạng dữ liệu và xử lý lỗi I/O.
- **Kubernetes và CSI/storage controller** ghép hoặc cấp phát PV nếu có StorageClass và provisioner phù hợp.
- **Hạ tầng lưu trữ** chịu trách nhiệm hiện thực dữ liệu bền vững theo đặc tính dịch vụ: availability zone, throughput, failure domain và chính sách xóa.
- **Đội dữ liệu/ứng dụng** thiết kế backup, restore, transaction log, RPO/RTO và kiểm tra bản phục hồi.

`ReadWriteOnce` mô tả kiểu truy cập được hỗ trợ của volume theo node, **không đồng nghĩa volume chỉ có một Pod sử dụng trong mọi tình huống**. Khả năng mount thực tế còn tùy driver, topology và cấu hình. Kể cả CSI có `VolumeSnapshot`, snapshot ở tầng lưu trữ cũng không đương nhiên là bản backup nhất quán với transaction ứng dụng.

### 4.3. Ranh giới scaling: HPA, scheduler và node autoscaler

```mermaid
flowchart LR
    M["Metrics hợp lệ"] --> H["HPA controller"]
    H --> D["Cập nhật replicas của Deployment"]
    D --> R["ReplicaSet tạo Pod"]
    R --> S["Scheduler tìm node phù hợp"]
    S -->|Đủ tài nguyên| K["Kubelet chạy Pod"]
    S -->|Thiếu capacity| P["Pod Pending"]
    P -. "Nếu đã cài và hỗ trợ" .-> N["Node autoscaler"]
    N -. "Cấp thêm node khi có thể" .-> S
    K --> A["Ứng dụng phục vụ traffic nếu Ready"]
```

Ở đây có **ba loại quyết định riêng**:

1. **Có cần thêm Pod?** HPA hoặc người vận hành đưa ra replica mục tiêu. HPA cần nguồn metrics phù hợp; CPU-based HPA thường cần `requests.cpu` có ý nghĩa.
2. **Pod sẽ nằm ở node nào?** Scheduler chọn trong số node đủ điều kiện.
3. **Có đủ node và đủ năng lực backend chưa?** Node provisioning nếu có xử lý phần capacity; ứng dụng/backend chịu trách nhiệm throughput, connection limits và giới hạn downstream.

Ví dụ HPA yêu cầu từ 2 lên 10 replica không bảo đảm 10 Pod đồng thời `Ready`. Nếu cluster chỉ còn chỗ cho 4 Pod, các Pod khác có thể `Pending`; nếu database chỉ chịu được 100 kết nối, nhiều replica cũng có thể làm database nghẽn.

---

## 5. Trách nhiệm bảo mật được chia theo tầng

Nói “Kubernetes đã có RBAC và Secret” là **chưa đủ** để xác định hệ thống an toàn.

| Tầng | Kiểm soát ví dụ | Bên thường chịu trách nhiệm |
| --- | --- | --- |
| **Hạ tầng/node** | Vá OS và runtime, bảo vệ mạng quản trị, phân đoạn node, mã hóa đĩa | Đội platform/hạ tầng hoặc nhà cung cấp managed theo hợp đồng |
| **Kubernetes API** | Xác thực, RBAC, admission, audit, cấu hình control plane, quyền ServiceAccount | Đội platform; đội ứng dụng đề xuất quyền cần dùng |
| **Workload/Pod** | Non-root, capabilities, seccomp, read-only root filesystem nếu phù hợp, image provenance | Đội ứng dụng phối hợp với policy của platform |
| **Mạng Pod** | NetworkPolicy/mesh policy, ingress, egress, TLS giữa dịch vụ theo thiết kế | Platform cung cấp cơ chế; ứng dụng xác định luồng cần thiết |
| **Thông tin bí mật** | Secret access, encryption at rest, external secret store, rotation, không log credential | Trách nhiệm chung; ứng dụng biết cách sử dụng và xoay vòng |
| **Giao diện nghiệp vụ** | User auth, session, token, authorization theo tài nguyên, rate limiting, validation | Đội ứng dụng |
| **Dữ liệu nghiệp vụ** | Quyền truy cập database, bảo vệ PII, backup/restore, retention | Đội ứng dụng, database/data platform và security |

### 5.1. RBAC chỉ bảo vệ thao tác trên Kubernetes API

Một quyền như:

```bash
kubectl auth can-i get secrets -n payments
```

kiểm tra chủ thể hiện tại có quyền gọi Kubernetes API để đọc Secret trong namespace đó hay không. Nó **không** kiểm tra người dùng cuối có được hoàn tiền hay xem thông tin khách hàng qua `POST /refunds` hay không. Các quyền nghiệp vụ đó phải được ứng dụng kiểm tra.

Một ServiceAccount cấp quyền quá rộng hoặc token bị lộ có thể giúp kẻ tấn công gọi API ngoài ý muốn. Áp dụng đặc quyền tối thiểu cho workload là trách nhiệm thiết kế cả của ứng dụng lẫn platform.

### 5.2. Secret là đối tượng cấu hình nhạy cảm, không phải kho bí mật tự hoàn chỉnh

Kubernetes Secret giúp phân phối dữ liệu nhạy cảm đến Pod với cơ chế kiểm soát qua API. Dữ liệu trong manifest dạng Base64 **không phải được mã hóa chỉ vì có Base64**. Phải xem xét:

- Quyền đọc Secret của user và ServiceAccount.
- Encryption at rest của etcd theo cấu hình cluster.
- Quy trình quản lý Secret từ bên ngoài, rotation, audit và thu hồi.
- Ứng dụng có đọc lại Secret đã thay đổi hay cần rollout/restart; biến môi trường từ Secret thường không tự cập nhật trong tiến trình đang chạy.

Không đưa token/mật khẩu thật vào bài thực hành hoặc vào log. Kiểm tra hoạt động đổi khóa trong ứng dụng vì Kubernetes không thể bảo đảm một tiến trình đang chạy tự thay credential.

### 5.3. NetworkPolicy không thay thế xác thực ứng dụng

NetworkPolicy có thể giới hạn luồng TCP/UDP giữa Pod hoặc ra/vào cluster theo khả năng của plugin. Nó giúp thu hẹp phạm vi giao tiếp, nhưng không biết nội dung yêu cầu HTTP là hợp lệ hay người dùng có quyền thao tác. TLS, JWT/OIDC, kiểm tra permission và chống lạm dụng API vẫn cần đặt ở các lớp phù hợp.

Một ứng dụng có NetworkPolicy chặt chẽ nhưng endpoint `DELETE /users/:id` thiếu kiểm tra quyền vẫn là lỗ hổng nghiệp vụ.

---

## 6. Trách nhiệm vận hành khi dùng managed Kubernetes và self-managed Kubernetes

**Kubernetes core, ứng dụng và add-on** là ranh giới kỹ thuật; **ai vận hành từng lớp** lại phụ thuộc mô hình tổ chức và dịch vụ đang sử dụng.

### 6.1. So sánh cách phân chia thường gặp

| Hạng mục | Cluster tự quản lý | Managed Kubernetes | Đội ứng dụng vẫn cần làm |
| --- | --- | --- | --- |
| Control plane và `etcd` | Đội platform cài đặt, nâng cấp, sao lưu và bảo vệ | Nhà cung cấp thường vận hành một phần lớn; phạm vi SLA khác nhau | Dùng API đúng, quản lý manifest và hiểu hạn chế |
| Worker node và runtime | Đội platform quản lý | Có thể do người dùng, node pool quản lý hoặc chế độ serverless tùy dịch vụ | Cấp requests/limits phù hợp, tránh giả định về node |
| CNI, DNS và routing Service | Platform chọn/cài/duy trì | Provider có thể cung cấp một phần hoặc cần cài thêm | Khai báo Service/NetworkPolicy đúng và test connectivity |
| Ingress, certificate, WAF | Platform triển khai theo kiến trúc | Có thể tích hợp cloud LB hoặc cần controller riêng | Chọn host/path, TLS requirements, API auth và test |
| CSI, StorageClass, backup | Platform/storage team | Provider có thể cung cấp CSI/storage service | Hiểu access mode, durability, backup/restore ứng dụng |
| Quan sát và cảnh báo | Platform dựng stack chung | Provider có dịch vụ tùy chọn hoặc trả phí | Instrumentation, dashboard nghiệp vụ, SLI/SLO, alert đúng |
| Build, release, migration | Platform có thể cung cấp pipeline | Managed cluster không thay thế pipeline ứng dụng | Kiểm thử, xác thực artifact, rollout và database migration |

**Không mặc định** managed Kubernetes có tính năng X chỉ vì tên dịch vụ có từ “managed”. Kiểm tra tài liệu và cấu hình thực tế: control plane, worker, version policy, load balancer, network policy, storage, addon, backup và giới hạn quota có thể thuộc những gói trách nhiệm khác nhau.

### 6.2. Bảng phân công trách nhiệm mẫu giữa các nhóm

Để tránh sự cố bị chuyển qua lại giữa các nhóm, hãy định nghĩa ai là **chủ trì** và ai **phối hợp**, sau đó điều chỉnh cho môi trường thực tế.

| Công việc | Platform/SRE | Đội ứng dụng | Đội dữ liệu/bảo mật (nếu có) |
| --- | --- | --- | --- |
| Nâng cấp control plane, CNI, node pool | Chủ trì | Kiểm thử tương thích workload | Tư vấn thay đổi có rủi ro |
| Tạo Deployment, Service, probe và resources | Cung cấp template/policy | **Chủ trì** | Tư vấn hạn mức, kiểm soát |
| Cấu hình Ingress controller, DNS nền tảng | **Chủ trì** | Chỉ định domain, route, test API | Tham gia TLS/security |
| Thiết kế retry, timeout, idempotency | Tư vấn tiêu chuẩn | **Chủ trì** | Tham gia khi xử lý transaction |
| Sizing HPA và capacity | Cung cấp metrics/node autoscaling | **Chủ trì thông số ứng dụng** | Tư vấn chi phí và giới hạn |
| Backup database và khôi phục nghiệp vụ | Cung cấp công cụ/infrastructure | Phối hợp kiểm thử khôi phục | **Chủ trì** nếu có data team sở hữu DB |
| Incident giao dịch sai hoặc lỗi nghiệp vụ | Hỗ trợ hạ tầng/log/trace | **Chủ trì** | Phối hợp dữ liệu và bảo mật |
| Incident cluster API/worker/CNI hỏng | **Chủ trì** | Xác định ảnh hưởng người dùng | Hỗ trợ khi cần |

Trong tổ chức nhỏ, một người hoặc một đội có thể sở hữu nhiều cột. Điều quan trọng là có **đầu mối rõ ràng, tín hiệu phát hiện và quyền thực hiện** chứ không phải số lượng nhóm.

---

## 7. Ranh giới trách nhiệm trong các tình huống khó

### 7.1. Availability: nhiều replica chưa đủ để có dịch vụ khả dụng

Giả sử Deployment có `replicas: 3`. Kubernetes sẽ cố tạo/duy trì ba Pod. Nhưng ba Pod có thể:

- Bị đặt trên cùng node hoặc cùng failure domain nếu không có chính sách phân bố.
- `Running` nhưng chưa `Ready`.
- Đều phụ thuộc vào cùng database single point of failure.
- Cùng lỗi vì image hoặc cấu hình vừa phát hành.
- Đang thiếu tài nguyên hoặc bị giới hạn upstream.

Đội ứng dụng/platform phối hợp cần thiết kế topology spread/affinity, readiness, disruption budget, rolling update, capacity và dependency HA. **PodDisruptionBudget (PDB)** giúp giới hạn gián đoạn chủ động qua Eviction API theo điều kiện của nó; PDB **không ngăn** mọi lỗi node hoặc bảo đảm tránh downtime trong mọi tình huống.

**Ví dụ:** ba replica của API đều gọi cùng database đang unavailable. Kubernetes có thể thấy cả ba Pod `Ready` nếu readiness không kiểm tra phụ thuộc; dịch vụ vẫn trả lỗi 500. Đây là lỗi thuộc dependency hoặc hành vi ứng dụng, không phải controller “quên tạo Pod”.

### 7.2. Rollout: Kubernetes thay Pod, ứng dụng phải tương thích phiên bản

Khi thay image của Deployment:

1. Deployment controller điều phối ReplicaSet và tiến độ rolling update theo strategy.
2. Scheduler/kubelet khởi chạy Pod mới; readiness quyết định khi nào endpoint sẵn sàng.
3. Service và dataplane điều hướng traffic đến backend phù hợp.
4. Ứng dụng phải bảo đảm API contract, session, schema database, consumer và giao thức giữa bản cũ/bản mới tương thích trong thời gian chuyển tiếp.
5. CI/CD, GitOps hoặc người vận hành phải xác nhận chất lượng phát hành và quyết định rollback khi cần.

`kubectl rollout status` giúp theo dõi tiến độ Deployment theo điều kiện rollout; **không phải test end-to-end** cho tác vụ thanh toán/đặt hàng. Một phiên bản vẫn có thể pass probe nhưng gây lỗi nghiệp vụ.

Thiết kế migration an toàn thường dùng chiến lược **expand → migrate → contract** cho database: đưa schema tương thích trước, chạy phiên bản mới, di chuyển dữ liệu rồi mới loại bỏ schema cũ khi chắc chắn không còn client sử dụng.

### 7.3. Scheduling: khả năng có tài nguyên khác với ứng dụng có nhu cầu phù hợp

Ví dụ Pod `Pending` kèm `Insufficient cpu`:

- Kubernetes scheduler thông báo **không thể đặt Pod** dựa trên requests và ràng buộc hiện có.
- Platform xem node allocatable, quotas, khả năng thêm node và policy.
- Đội ứng dụng kiểm tra requests có hợp lý không, có thay đổi node affinity/taint/toleration hay tách workload được không.

Nếu bạn chỉnh requests quá thấp để Pod được schedule, ứng dụng có thể thiếu CPU/RAM khi chịu tải. Cần cân bằng dữ liệu đo thực tế và capacity, không chỉ làm Pod hết `Pending`.

### 7.4. Storage: mount thành công không đồng nghĩa dữ liệu an toàn

Ví dụ StatefulSet có PVC `Bound` và Pod `Running`, nhưng database bị hỏng sau power loss.

- Kubernetes/CSI thực hiện volume lifecycle theo đặc tính storage.
- Hệ thống storage chịu trách nhiệm durability đã cam kết.
- Database quản lý WAL, transaction, crash recovery và replication.
- Đội vận hành dữ liệu thiết kế backup, xác thực restore, kiểm tra RPO/RTO.

Việc PV tồn tại không phải bằng chứng rằng bản backup có thể phục hồi hoặc dữ liệu trước khi lỗi đều nhất quán.

### 7.5. Observability: hệ thống có metric chưa chắc đã có cảnh báo đúng

- Kubernetes cung cấp status, Events và một số endpoint metrics; `kubectl logs` có thể đọc log container qua node theo cơ chế cluster.
- Metrics Server, Prometheus, OpenTelemetry Collector, Loki/Elastic và các dịch vụ tương tự phải được cài đặt, cấu hình và vận hành nếu cần.
- Đội ứng dụng phải phát metrics/traces có ngữ nghĩa, correlation ID, log không lộ dữ liệu nhạy cảm; thiết kế alert dựa trên lỗi người dùng.
- SRE xác định dashboard, SLO, triage và runbook phù hợp với rủi ro sản phẩm.

Một alert `CPU > 80%` có thể chỉ báo tải cao, nhưng chưa đủ kết luận request người dùng lỗi. Ngược lại, tỷ lệ thanh toán thất bại tăng có thể xảy ra dù CPU/RAM toàn cluster bình thường.

---

## 8. Thực hành: kiểm chứng ranh giới trong một hệ thống nhỏ

Bài thực hành sử dụng **namespace riêng trên cluster thử nghiệm**. Bạn cần quyền tạo Namespace, Deployment, Service và Pod thử nghiệm. Ví dụ NGINX chỉ minh họa ranh giới điều phối và truy cập; NGINX trả trang mặc định **không chứng minh** tính đúng của một ứng dụng nghiệp vụ.

### 8.1. Tạo manifest

Lưu thành `boundary-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: boundary-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend
  namespace: boundary-demo
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: frontend
  namespace: boundary-demo
spec:
  type: ClusterIP
  selector:
    app: frontend
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Ai sở hữu phần nào trong manifest?**

| Trường | Vì sao tồn tại | Ranh giới |
| --- | --- | --- |
| `replicas: 2` | Yêu cầu hai bản sao | Ứng dụng chọn số replica, controller duy trì |
| `selector`, labels | Liên kết Deployment/Pod và Service/backend | Ứng dụng khai báo, Kubernetes/controller quan sát |
| `resources.requests` | Cung cấp dữ liệu để scheduler chọn node | Ứng dụng ước tính; scheduler dùng |
| `resources.limits` | Cấu hình giới hạn runtime | Ứng dụng chọn, kubelet/runtime/OS thực thi |
| `readinessProbe` | Xác định khả năng nhận traffic | Ứng dụng cung cấp tín hiệu; kubelet kiểm tra |
| `livenessProbe` | Phát hiện tình huống cần restart | Ứng dụng chọn điều kiện; kubelet phản ứng |
| `Service.type: ClusterIP` | Đường truy cập nội bộ ổn định | Kubernetes API, EndpointSlice controller và dataplane |
| `image` | Chỉ định phần mềm chạy trong container | Ứng dụng cung cấp image; kubelet/runtime kéo và chạy |

Trong ví dụ này, `nginx:stable-alpine` là tag có thể thay đổi theo thời gian. Khi triển khai thực tế, thay bằng bản build được kiểm thử và pin bằng digest phù hợp quy trình phát hành của hệ thống.

### 8.2. Triển khai và quan sát ai đang làm gì

```bash
# Kiểm tra cluster/context trước khi thao tác
kubectl config current-context

kubectl apply -f boundary-demo.yaml
kubectl -n boundary-demo rollout status deployment/frontend
kubectl -n boundary-demo get deployment,replicaset,pod,service -o wide
kubectl -n boundary-demo get pods -o wide
kubectl -n boundary-demo get endpointslices \
  -l kubernetes.io/service-name=frontend
```

Diễn giải kết quả:

1. **Deployment controller và ReplicaSet controller** tạo Pod để đáp ứng hai replica.
2. **Scheduler** ghi node đã chọn vào đối tượng Pod; quan sát cột `NODE`.
3. **Kubelet/runtime** tạo container NGINX và báo trạng thái.
4. **Probe** khiến Pod chuyển `Ready` khi kiểm tra thành công.
5. **EndpointSlice controller** duy trì các endpoint liên quan đến Service.
6. **Dataplane và CNI/DNS** phối hợp để client nội bộ gọi được Service khi mạng vận hành đúng.

Đường đi này là bất đồng bộ. Nếu thiếu capacity hoặc có lỗi image/network, Kubernetes ghi nhận trạng thái và Events; không thể giả định tất cả bước hoàn tất ngay khi `kubectl apply` trả thành công.

### 8.3. Kiểm tra Service trong cluster

```bash
kubectl -n boundary-demo run http-check \
  --rm -it --restart=Never \
  --image=curlimages/curl -- \
  curl -fsS http://frontend
```

Nếu không dùng được Pod tương tác trong môi trường, có thể thử qua port-forward từ máy có quyền:

```bash
kubectl -n boundary-demo port-forward service/frontend 8080:80
# Trên terminal khác:
curl -fsS http://localhost:8080/
```

Kết quả HTTP 200 trang NGINX cho thấy **đường giao tiếp cơ bản** hoạt động. Nó chưa chứng minh Ingress public, TLS, autoscaling, database, bảo mật người dùng hay nghiệp vụ của ứng dụng thực tế.

### 8.4. Quan sát một thay đổi mong muốn

```bash
kubectl -n boundary-demo scale deployment/frontend --replicas=3
kubectl -n boundary-demo rollout status deployment/frontend
kubectl -n boundary-demo get pods -o wide
kubectl -n boundary-demo describe deployment frontend
```

Bây giờ Kubernetes cố tạo thêm Pod. Nếu một Pod `Pending`, dùng:

```bash
kubectl -n boundary-demo get pods
kubectl -n boundary-demo get events --sort-by=.lastTimestamp
kubectl get nodes
```

Kết luận chỉ sau khi xem thông báo cụ thể: có thể thiếu tài nguyên, quota, node không thỏa ràng buộc hoặc vấn đề khác. **Tăng replicas** không tự làm node có thêm CPU hoặc memory.

### 8.5. Kiểm tra add-on có tồn tại trước khi dựa vào nó

Các lệnh sau chủ yếu là **đọc**, nhưng tùy quyền RBAC:

```bash
# Lớp ingress/gateway và storage (nếu có)
kubectl get ingressclass
kubectl get storageclass

# Dấu hiệu có metrics API cho HPA CPU/memory
kubectl get apiservices v1beta1.metrics.k8s.io

# Xem các tài nguyên mạng và chính sách đã khai báo
kubectl -n boundary-demo get service,endpointslice,networkpolicy

# Xem quyền của chủ thể hiện tại
kubectl auth can-i create deployments -n boundary-demo
```

- Có `IngressClass` chưa đủ kết luận controller, DNS và TLS đang hoạt động đúng.
- Có `StorageClass` chưa đủ kết luận PVC chắc chắn được provision; cần kiểm tra storage driver và volume thực tế.
- Có APIService metrics chưa đủ chứng minh metrics đã khả dụng; cần kiểm tra trạng thái và dữ liệu trả về.
- Không có `NetworkPolicy` trong namespace chưa chứng minh toàn bộ luồng mạng không bị hạn chế bởi các tầng khác.

### 8.6. Một ví dụ khai báo cần controller bổ trợ

**Ví dụ minh họa, không áp dụng nguyên xi** nếu cluster chưa có Ingress controller:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: frontend
  namespace: boundary-demo
spec:
  ingressClassName: nginx
  rules:
    - host: demo.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: frontend
                port:
                  number: 80
```

Đối tượng Ingress chỉ mô tả mong muốn định tuyến. Để request từ máy người dùng đến được ứng dụng cần: Ingress controller hỗ trợ class `nginx`, endpoint/load balancer tiếp nhận traffic, DNS phân giải `demo.example.test` đến địa chỉ phù hợp, mạng/firewall cho phép và các yêu cầu TLS nếu hệ thống cần HTTPS. Đây là ranh giới rõ ràng giữa **Kubernetes API** và **năng lực hạ tầng/add-on**.

### 8.7. Dọn tài nguyên thử nghiệm

Sau khi xác nhận context và namespace `boundary-demo` chỉ chứa tài nguyên của bài thực hành:

```bash
kubectl delete namespace boundary-demo
```

Xóa namespace sẽ xóa các tài nguyên trong namespace. Không dùng lệnh này trên namespace chung hoặc namespace chứa dữ liệu cần giữ lại.

---

## 9. Chẩn đoán sự cố theo ranh giới trách nhiệm

Quy trình xử lý nên đi **từ tín hiệu cụ thể tới thành phần sở hữu**. Một lỗi trải nghiệm người dùng có thể đi qua nhiều lớp, nhưng bắt đầu đúng điểm sẽ tránh sửa nhầm controller, Pod hoặc cấu hình mạng.

| Triệu chứng | Đầu mối chính cần kiểm tra | Đối tượng/lệnh gợi ý | Nhầm lẫn cần tránh |
| --- | --- | --- | --- |
| `kubectl apply` trả `Forbidden` | Kubernetes API, RBAC và quyền hiện tại | `kubectl auth can-i`, thông báo API | Sửa code ứng dụng không giải quyết lỗi RBAC |
| Deployment tồn tại nhưng replica chưa đủ | Controller, quota, scheduler, node capacity | `get deploy,rs,pod`, `describe`, Events | Không kết luận ứng dụng có bug trước khi thấy Pod chạy |
| Pod `Pending`, `FailedScheduling` | Scheduler, requests, taints/affinity, capacity | `describe pod`, `get nodes` | Service không quyết định Pod đặt ở đâu |
| `ImagePullBackOff` | Image, registry, credential, runtime/network node | Pod Events, image reference | Không phải lỗi DNS Service của ứng dụng trong mọi trường hợp |
| `CrashLoopBackOff` | Ứng dụng, config, probe, runtime | `logs --previous`, Events, exit code | Restart nhiều lần không tự sửa bug |
| Pod `Running` nhưng chưa `Ready` | Readiness probe, cổng/health endpoint, dependency | `describe pod`, logs | Không mặc định NetworkPolicy là nguyên nhân |
| Service có selector nhưng không có endpoint dùng được | Label, readiness, EndpointSlice controller | `get svc,pod,endpointslice` | Service không tự tạo Pod |
| Có endpoint nhưng client timeout | CNI/dataplane/NetworkPolicy/cổng ứng dụng | DNS test, connectivity test, policy | RBAC Kubernetes không lọc request TCP/HTTP app |
| Ingress không truy cập được qua domain | Controller, LB, DNS, TLS, route, app | `get ingress`, logs controller, DNS | Object Ingress tồn tại không đủ chứng minh đường public |
| PVC `Pending` hoặc mount lỗi | StorageClass, CSI, topology, quota, node | `get pvc,pv,sc`, Pod Events | Không thể buộc database hoạt động chỉ bằng restart Pod |
| HPA tăng replicas, Pod mới vẫn `Pending` | Scheduler và capacity/node provisioning | `describe hpa`, `describe pod` | HPA không tự cấp thêm worker node |
| HPA báo thiếu metrics | Metrics Server/adapter, API metrics, requests | `describe hpa`, APIService, metrics | Không nhất thiết là lỗi mã ứng dụng |
| HTTP 200 nhưng nghiệp vụ sai | Ứng dụng, database, message broker, dependency | Traces, business logs/metrics, synthetic test | Probe thành công không bảo đảm logic đúng |
| Sau rollout mất dữ liệu hoặc giao dịch trùng | Ứng dụng, state management, migrations, retry | Logs, DB audit, queue offsets, release history | Kubernetes không hiểu giao dịch kinh doanh |

### 9.1. Bộ lệnh quan sát nền tảng

```bash
# Đối tượng Kubernetes và tiến độ controller
kubectl -n <namespace> get deployments,replicasets,pods,services
kubectl -n <namespace> describe deployment <deployment-name>
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> get events --sort-by=.lastTimestamp

# Log container (dữ liệu --previous chỉ có khi có container trước đó)
kubectl -n <namespace> logs <pod-name> -c <container-name> --tail=100
kubectl -n <namespace> logs <pod-name> -c <container-name> --previous --tail=100

# Đường dẫn Service và storage
kubectl -n <namespace> get endpointslices
kubectl -n <namespace> get pvc

# Node và tài nguyên (cần quyền tương ứng)
kubectl get nodes -o wide
kubectl top nodes
kubectl top pods -n <namespace>
```

`kubectl top` cần Metrics API khả dụng. Một số Events có thời hạn lưu giữ ngắn, và quyền truy cập logs/metrics khác nhau giữa cluster; hãy kết hợp dấu vết ứng dụng, metrics bên ngoài và thông báo API khi cần.

### 9.2. Cách đọc sự cố theo chuỗi phụ thuộc

```mermaid
flowchart TD
    S["Người dùng báo lỗi"] --> A{"Request đến endpoint/app chưa?"}
    A -->|Chưa| N["DNS ngoài, LB, ingress, CNI, Service, NetworkPolicy"]
    A -->|Rồi| B{"Pod đã Ready?"}
    B -->|Chưa| P["Deployment, scheduler, kubelet, image, probes, volumes"]
    B -->|Rồi| C{"Ứng dụng trả lỗi hay chậm?"}
    C -->|Có| D["App logs, traces, database, cache, broker, SLO"]
    C -->|Không| E["Kiểm tra đường đi client, auth và dữ liệu nghiệp vụ"]
```

Sơ đồ là **thứ tự khoanh vùng**, không phải kết luận lỗi cố định. Một lỗi network vẫn có thể khiến readiness fail; một lỗi ứng dụng vẫn có thể hiển thị là HTTP timeout. Dữ liệu thực tế quyết định bước tiếp theo.

---

## 10. Tình huống tổng hợp: triển khai hệ thống đặt hàng

Giả sử sản phẩm cần một API `orders` và một worker xử lý giao dịch qua message queue. Dự kiến có ba replica API, worker có thể scale theo backlog, dữ liệu đơn hàng lưu tại database.

### 10.1. Phân chia công việc trước khi release

**Đội ứng dụng** phải:

1. Thiết kế endpoint, authentication, authorization, validation và hợp đồng lỗi.
2. Build image đã kiểm thử; quyết định phiên bản và rollback/migration tương thích.
3. Cấu hình readiness/liveness/startup, `requests`/`limits`, graceful shutdown và idempotency cho worker.
4. Instrument metrics như tỷ lệ đơn hàng thành công, thời gian hoàn tất đơn hàng và backlog queue.
5. Định nghĩa timeout, retry/backoff, cơ chế tránh trùng giao dịch, giới hạn kết nối database.
6. Kiểm thử phục hồi sau khi Pod bị thay thế và khi một dependency tạm thời mất kết nối.

**Đội platform** cần:

1. Cung cấp cluster, node pool, CNI, DNS, dataplane, API/RBAC và chính sách vận hành.
2. Cài đặt/tích hợp Ingress/Gateway, TLS, certificate, external DNS/LB theo thiết kế; bảo đảm routing và network policy phù hợp.
3. Cung cấp storage hoặc kết nối database managed theo hợp đồng, metrics/logging/tracing, quy tắc cảnh báo chung.
4. Cung cấp cơ chế autoscaling node nếu cần, quota/capacity và runbook nâng cấp/khôi phục cluster.
5. Cấp quyền và Secret theo cách phù hợp, tránh cấp toàn quyền cluster cho service account của ứng dụng.

**Đội dữ liệu/bảo mật** (nếu tách riêng) cần xác nhận chính sách backup/restore, data retention, access controls và kiểm thử khôi phục giao dịch.

### 10.2. Bốn sự cố minh họa

**Sự cố A — API tăng từ 3 lên 8 Pod nhưng vẫn latency cao.**  
HPA hoặc người vận hành đã thay đổi replica, controller tạo Pod, scheduler/kubelet thực thi. Nếu database đang chạm giới hạn connection pool, thêm Pod có thể khiến database nặng hơn. Cần đo bottleneck và giới hạn downstream; không quy toàn bộ trách nhiệm cho autoscaler.

**Sự cố B — Deploy thành công, người dùng vẫn nhận 500.**  
Rollout có thể đã hoàn thành theo readiness probe. Nhưng phiên bản API mới gửi truy vấn không tương thích với schema database hoặc sai logic nghiệp vụ. Đội ứng dụng phải điều tra traces, logs và kiểm thử end-to-end; rollback/migration phải xem xét khả năng tương thích dữ liệu.

**Sự cố C — Node hỏng, worker xử lý lại một message và tạo hai giao dịch.**  
Kubernetes có thể tạo Pod mới theo controller; thông điệp được broker gửi lại theo cơ chế tiêu thụ. Việc xử lý lại an toàn phụ thuộc idempotency key, transaction và ack semantics của worker/broker. **Tự phục hồi Pod không tương đương exactly-once processing.**

**Sự cố D — Kubernetes báo Pod `Ready`, nhưng khách hàng không vào được domain.**  
Điều tra theo đường request: DNS ngoài, Load Balancer, Ingress/Gateway controller, TLS, NetworkPolicy, Service, endpoint và container. `Ready` chỉ chứng minh điều kiện health được khai báo, không chứng minh toàn bộ đường truy cập bên ngoài hoạt động.

### 10.3. “Definition of Ready” trước khi vận hành production

Danh sách kiểm tra hữu ích cho hai đội:

- **Workload:** image có nguồn và phiên bản kiểm soát; probe phản ánh trạng thái thực; requests/limits đo từ tải; graceful shutdown; rollout có khả năng kiểm soát.
- **Capacity và HA:** replica phù hợp với failure domain, scheduling/topology; capacity và autoscaler hoạt động trong giới hạn quota, có phương án khi hết tài nguyên.
- **Networking:** Service selector, ports, DNS, TLS, ingress/egress và policy được kiểm thử từ đúng vị trí client.
- **Security:** quyền ServiceAccount tối thiểu, ứng dụng kiểm tra quyền người dùng cuối, credential được quản lý/rotation, container security context phù hợp.
- **Storage/dữ liệu:** StorageClass/CSI đã xác nhận, backup & restore được kiểm thử, RPO/RTO đã thỏa thuận, migration an toàn.
- **Observability:** dashboard, SLI/SLO, tracing/log có correlation ID, cảnh báo có người nhận, runbook có thao tác kiểm tra.
- **Release:** smoke test sau rollout, tiêu chí rollback, tương thích schema/protocol, hạn chế rủi ro mất hoặc xử lý trùng dữ liệu.

Đây là bản phân công công việc chung; mỗi tổ chức cần điều chỉnh theo rủi ro sản phẩm, compliance và năng lực platform.

---

## 11. Những nhầm lẫn cần sửa ngay

**“Kubernetes có health check nên ứng dụng không cần giám sát.”**  
Probe chỉ cung cấp tín hiệu để kubelet và Service phản ứng. User-facing latency, error budget, business KPIs và các tình trạng dữ liệu sai cần telemetry riêng.

**“Kubernetes có restart, ứng dụng không cần retry.”**  
Restart không xử lý kết nối đã lỗi hoặc request đang dang dở. Timeout, retry hợp lý, backoff, circuit breaker và idempotency phải được thiết kế ở các bên tham gia giao tiếp.

**“Có StatefulSet là database đã HA.”**  
StatefulSet giúp danh tính, thứ tự và volume được quản lý theo kiểu stateful. Replication, leader election, failover và tính nhất quán của database phụ thuộc phần mềm database/operator cùng cấu hình đúng.

**“Có Secret nghĩa là thông tin nhạy cảm luôn được mã hóa và xoay vòng.”**  
Secret là đối tượng Kubernetes có quyền truy cập; encryption at rest, external secret manager, rotation và cách ứng dụng nạp credential là các trách nhiệm bổ sung.

**“Kubernetes tự chọn nơi đặt Pod tối ưu cho business latency.”**  
Scheduler xét ràng buộc và tài nguyên mà bạn khai báo, cùng các chính sách đã cấu hình. Nó không tự biết người dùng ở đâu, data locality hay chi phí truy vấn database nếu không có thông tin/ràng buộc tương ứng.

**“Có Ingress manifest thì mọi mạng đều truy cập được.”**  
Cần controller hỗ trợ, endpoint thực, DNS, TLS, routing, firewall và ứng dụng nghe đúng cổng. Ingress API là khai báo, controller và hạ tầng mới hiện thực.

**“NetworkPolicy đã khóa mạng nên app không cần authorization.”**  
Policy điều tiết kết nối ở lớp mạng theo CNI; app authorization quyết định ai được thực hiện hành động nghiệp vụ. Hai tầng bổ trợ nhau.

**“Sao lưu PVC là đủ để khôi phục hệ thống.”**  
Ứng dụng có thể cần transaction-consistent backup, logs, khóa mã hóa, schema, cấu hình và quy trình restore đã kiểm chứng. Mục tiêu là phục hồi dịch vụ và dữ liệu theo RPO/RTO thực tế.

---

## 12. Câu hỏi tự đánh giá và đáp án định hướng

**1. Nếu một Deployment yêu cầu 3 replica, nhưng cả ba Pod đều báo `Ready` và người dùng vẫn không thể thanh toán, trách nhiệm nằm ở đâu?**

`Ready` chỉ phản ánh probe; cần tìm nguyên nhân ở đường truy cập hoặc logic nghiệp vụ, database, payment gateway và phụ thuộc khác. Dùng HTTP metrics, traces, business logs và thử nghiệm end-to-end để xác định; đừng mặc định lỗi control plane.

**2. Vì sao cài HPA chưa đủ để autoscale khi traffic tăng?**

HPA cần metrics hợp lệ và giới hạn min/max hợp lý. Deployment/ReplicaSet tạo Pod, scheduler cần node đủ capacity; nếu không có node autoscaling hoặc bị quota chặn, Pod có thể `Pending`. Ứng dụng và backend cũng phải chịu được tải.

**3. Khi tạo một Ingress hợp lệ nhưng domain không truy cập được, cần kiểm tra gì?**

Kiểm tra có controller hỗ trợ class, route/Service/backend đúng, DNS trỏ đúng, load balancer/network được mở và TLS/certificate đúng; sau đó kiểm tra app response.

**4. Một PVC đã `Bound` có thể coi là chiến lược backup của database không?**

Không. PVC/PV cung cấp volume theo cơ chế storage; backup, restore, consistency, RPO/RTO và kiểm thử phục hồi cần được thiết kế riêng.

**5. RBAC và quyền nghiệp vụ của người dùng cuối khác nhau thế nào?**

RBAC quyết định chủ thể được gọi Kubernetes API để thao tác tài nguyên nào. Ứng dụng phải tự kiểm tra quyền người dùng đối với tài nguyên và hành động nghiệp vụ qua API của mình.

**6. Tại sao probe thành công vẫn có thể gây sự cố khi phát hành phiên bản mới?**

Probe chỉ kiểm tra điều kiện cấu hình. Nó có thể không bao phủ contract, schema migration, performance, request path quan trọng hoặc hành vi phụ thuộc. Cần thêm smoke test và metrics nghiệp vụ sau release.

**7. Pod có thể được Kubernetes tạo lại, vậy worker xử lý queue có cần idempotency không?**

Có. Việc Pod bị thay thế và broker gửi lại message là những sự kiện có thể dẫn đến xử lý trùng. Worker phải xác định cách xác nhận và xử lý trùng an toàn bằng transaction/idempotency.

---

## 13. Ghi nhớ mô hình phân định trách nhiệm

| Khi hỏi “ai chịu trách nhiệm?” | Câu trả lời ngắn |
| --- | --- |
| **Ai duy trì số Pod và điều phối chúng?** | Các controller, scheduler, kubelet và runtime của Kubernetes, dựa trên khai báo |
| **Ai xác định Pod có đủ khả năng phục vụ nghiệp vụ?** | Đội ứng dụng định nghĩa health semantics, instrumentation và kiểm thử; Kubernetes sử dụng probe |
| **Ai đưa lưu lượng tới Service?** | Kubernetes API/EndpointSlice cùng CNI, DNS, dataplane và add-on mạng |
| **Ai cung cấp HTTPS từ Internet?** | Ingress/Gateway controller, certificate/DNS/LB và hạ tầng đã tích hợp; ứng dụng chịu trách nhiệm route và bảo mật nghiệp vụ |
| **Ai mở rộng khi quá tải?** | Metrics/HPA quyết định replica; scheduler và node autoscaler/hạ tầng cung cấp capacity; app và backend thực sự xử lý tải |
| **Ai bảo đảm dữ liệu không bị mất hoặc sai?** | Ứng dụng/database/storage/backup cùng quy trình phục hồi đã kiểm thử |
| **Ai xác thực và phân quyền thao tác trên API ứng dụng?** | Bản thân ứng dụng hoặc hệ thống identity/gateway được tích hợp theo kiến trúc |
| **Ai chịu trách nhiệm khi incident đi qua nhiều tầng?** | Nhóm vận hành được phân công chủ trì, phối hợp với nhóm sở hữu từng lớp và dùng bằng chứng để khoanh vùng |

**Nguyên tắc cốt lõi:** Kubernetes quản lý **nơi và cách workload được điều phối** theo khai báo; ứng dụng quản lý **hành vi đúng, dữ liệu và trải nghiệm người dùng**; thành phần bổ trợ và hạ tầng hiện thực **những năng lực vận hành mà Kubernetes core không tự cung cấp trọn vẹn**. Thiết kế production tốt cần kiểm tra hợp đồng giữa các lớp, có người sở hữu rõ ràng và xác minh từng mắt xích bằng tín hiệu thực tế.

### Tài liệu tham khảo

- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) — Vai trò các thành phần cluster và add-on.
- [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/) — Vòng reconciliation và trạng thái mong muốn.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Quản lý rollout và replica.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service API, endpoint và các kiểu truy cập.
- [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — Khai báo đường vào và yêu cầu có controller.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC và abstraction storage.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — Scaling workload theo metrics.
- [Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Startup, liveness và readiness.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Phân quyền trên Kubernetes API.
