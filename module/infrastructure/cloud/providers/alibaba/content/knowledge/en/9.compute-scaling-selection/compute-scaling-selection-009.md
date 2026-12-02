# Lựa chọn ECS, ECI, ACK và serverless theo loại workload trên Alibaba Cloud

Một hệ thống có thể chạy bằng nhiều cách trên Alibaba Cloud: **Elastic Compute Service (ECS)** cung cấp máy chủ ảo, **Elastic Container Instance (ECI)** cung cấp môi trường container không phải quản trị máy chủ, **Container Service for Kubernetes (ACK)** điều phối nhiều container, còn **Function Compute (FC)** thực thi code theo request hoặc sự kiện. Các lựa chọn **không thay thế nhau một-một**: ACK là lớp điều phối, ECS/ECI/ACS là các hình thức cấp compute, còn Function Compute là mô hình lập trình và vận hành theo sự kiện.

Bài thuộc chương **Co giãn và lựa chọn compute**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Các phương án có thể phục vụ API Spring Boot, xử lý tệp OSS, batch/ETL, dịch vụ ECS/RDS, container microservices, serverless, AI và ứng dụng tích hợp sự kiện. Tiêu chí chọn là **đặc tính workload, thời gian phản hồi, độ sẵn sàng, mức tự quản trị, bảo mật và tổng chi phí vận hành**.

> **Bối cảnh đến tháng 11/2026:** Alibaba Cloud đã thông báo từ **17/02/2025** người dùng mới không được tạo **ACK Serverless cluster kiểu cũ**. Dự án mới cần Kubernetes không quản trị node nên đánh giá **Container Compute Service (ACS)** hoặc **ACK Managed Pro tích hợp ECI/ACS**. Những cluster ACK Serverless hiện hữu có quy tắc tiếp tục sử dụng theo tài liệu. Khả năng cung cấp sản phẩm, instance family và giá phụ thuộc region, account và phiên bản dịch vụ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt VM/IaaS, serverless container, Kubernetes orchestration và event-driven function.
2. Chọn ECS, ECI, ACK, ACS hoặc FC cho workload 24/7, batch, job theo lịch, microservices, AI, legacy hoặc xử lý sự kiện.
3. Giải thích cách **Auto Scaling ECS**, **HPA/node autoscaler Kubernetes**, **virtual node ECI/ACS** và **FC concurrency scaling** hoạt động khác nhau.
4. So sánh CPU/memory provisioning, cold start, network, storage, IAM, quota, observability, tính bền vững của dữ liệu và HA.
5. Lập mô hình chi phí theo **giờ VM**, **vCPU-memory-second container**, **phí quản lý ACK** và **CU/invocation của FC**, có xét các dịch vụ đi kèm.
6. Thực hiện PoC định lượng trước khi ra quyết định cho production.

## 2. Xác định đúng đơn vị được quản lý

| Nền tảng | Đơn vị triển khai | Người dùng quản lý | Nhà cung cấp quản lý | Dùng khi |
| --- | --- | --- | --- | --- |
| **ECS** | VM và guest OS | OS/patching, app, middleware, backup, network policies | Hạ tầng vật lý và hypervisor | Cần quyền OS, phần mềm legacy, VM dài hạn |
| **ECI** | Container group (ECI instance) | Container image, runtime config, CPU/memory, ứng dụng | Server/OS nền, môi trường thực thi container | Job/container độc lập, burst, không muốn quản lý host |
| **ACK Managed** | Cluster, Deployment, Pod, Job, node pool | Workload K8s, RBAC/network/storage, worker ECS nodes | Managed Kubernetes control plane | Hệ thống nhiều container cần K8s |
| **ACS** | Kubernetes-compliant Pod/serverless cluster | Workload, Kubernetes manifests, tài nguyên/identity | Cluster/node infrastructure theo mô hình ACS | K8s serverless cho dự án mới |
| **Function Compute 3.0** | Function, trigger, code/custom container | Code, config, events, timeout, auth, retry | Compute capacity/runtime nền | Logic theo sự kiện/request, tải thưa hoặc biến động |

**Serverless không có nghĩa “không có server”**. Nó nghĩa là người dùng không tự cấp và vá server nền trực tiếp. Người dùng vẫn quản lý **quyền truy cập, latency, phiên bản ứng dụng, chi phí, retry và dữ liệu**. ECI/ACS **cũng là serverless**, không chỉ FC.

### 2.1 Cây quyết định ban đầu

~~~mermaid
flowchart TD
  W["Workload cần triển khai"] --> OS{"Cần admin OS hoặc kernel/driver đặc thù?"}
  OS -->|Có| ECS["ECS"]
  OS -->|Không| K8S{"Cần Kubernetes API, Helm, controllers?"}
  K8S -->|Có| NODE{"Muốn quản trị ECS worker nodes?"}
  NODE -->|Có| ACK["ACK Managed + ECS nodes"]
  NODE -->|Không| ACS["ACS hoặc ACK Pro + virtual ECI/ACS"]
  K8S -->|Không| EVENT{"Event/request độc lập, runtime có giới hạn?"}
  EVENT -->|Có| FC["Function Compute 3.0"]
  EVENT -->|Không| IMG{"Có container image và vòng đời job?"}
  IMG -->|Có| ECI["ECI"]
  IMG -->|Không| POC["Kiểm thử ECS/FC/ECI hoặc dịch vụ managed khác"]
~~~

Sơ đồ chỉ để **sàng lọc ứng viên**. FC có hỗ trợ container/web function; ECS có thể cài Docker; ECI có thể chạy trong K8s qua virtual node; không áp dụng máy móc.

## 3. Bốn câu hỏi quyết định quan trọng hơn tên sản phẩm

1. **Workload liên tục hay ngắt quãng?** Chạy 24/7 với CPU ổn định khác với 20 phút mỗi đêm hoặc 3 lần/ngày.
2. **Chương trình cần môi trường gì?** Cần truy cập OS, privileged process, custom driver, GPU/local disk, hay chỉ cần image OCI/JAR/code?
3. **Ứng dụng có state không?** Session, checkpoint, file upload, database và dữ liệu nghiệp vụ phải nằm ở đâu khi một VM/Pod/function bị thay thế?
4. **SLO và đội vận hành ra sao?** RTO/RPO, p95/p99 latency, khả năng chịu cold start, khả năng dùng Kubernetes, bảo mật và monitoring.

### 3.1 Ma trận yêu cầu

| Ràng buộc | Nghiêng về lựa chọn | Điều cần đo thêm |
| --- | --- | --- |
| Cần root/SSH, cài package OS hoặc license theo host | **ECS** | Chính sách patch, backup, bảo mật, instance type |
| Đã có nhiều microservices và quy trình Helm/K8s | **ACK** | Cluster/node cost, kỹ năng SRE, Pod scheduling |
| Chỉ có một container batch, chạy rồi kết thúc | **ECI** | Image pull time, resource quota, storage |
| Tệp OSS đến thì chạy một hàm vài giây | **FC** | Event retries, timeout, cold start, idempotency |
| Kubernetes nhưng không muốn vận hành node | **ACS** hoặc ACK Pro với virtual compute | Tương thích Pod, vùng, giới hạn feature |
| GPU/model lớn cần giữ warm 24/7 | **ECS GPU/ACK GPU** | Model loading, GPU utilization, network, VRAM |
| Tải thưa, gần như bằng 0 nhiều giờ | **FC** hoặc ECI job theo đợt | Chi phí min instances, startup delay |
| Tải đều cả tháng, utilization cao | **ECS** hoặc ACK trên ECS | Subscription/commitment vs PAYG, ops cost |

## 4. ECS: compute dưới dạng máy chủ ảo

Một **ECS instance** có **instance type**, **image**, **storage** và **network**; trong VPC nó gắn vSwitch/zone, ENI/private IP, security group, disk và có thể gắn **RAM instance role**.

**Ưu điểm:**

- Toàn quyền quản trị guest OS, cấu hình JVM, middleware, hệ thống file và dịch vụ nền.
- Nhiều instance family cho CPU/memory/GPU, tối ưu băng thông và IOPS theo workload.
- Có phương thức thanh toán **Subscription**, **Pay-as-you-go**, **Spot**, các công cụ savings plan/commitment theo chính sách.
- Có thể kết hợp **ALB + Auto Scaling** để thêm, thay hoặc giảm ECS theo metric và launch template/image.

**Hạn chế:**

- Tự xử lý OS patching, hardening, log agent, backup, cập nhật phần mềm và quản trị SSH/RDP.
- VM chạy thường xuyên vẫn có chi phí compute khi ứng dụng không có request; dừng ở **Standard Mode** không đồng nghĩa không tính phí.
- Scale-out cần thời gian cấp VM, boot image, cloud-init, đăng ký ALB và readiness.
- Dữ liệu lưu trên system/local disk của một ECS không tự có bản sao nghiệp vụ hoặc disaster recovery.

### Kiến trúc ECS phù hợp API chạy liên tục

~~~mermaid
flowchart TB
  USER["Client"] --> ALB["Public ALB"]
  subgraph VPC["VPC Singapore"]
    ALB --> A["ECS A Zone 1"]
    ALB --> B["ECS B Zone 2"]
    AS["Auto Scaling + Image"] -.-> A
    AS -.-> B
    A --> DB["RDS HA"]
    B --> DB
  end
~~~

**Ví dụ:** API Spring Boot có tải ổn định, cần JVM luôn warm, quản trị tùy biến OS và nhóm có năng lực vận hành VM. ECS + ALB + hai zone + Auto Scaling là ứng viên hợp lý, nhưng phải đặt session/data ngoài máy. Nếu chỉ một ECS, trạng thái Running không có nghĩa kiến trúc HA.

## 5. ECI: container không cần quản lý ECS worker

**Elastic Container Instance** chạy một **container group** gồm một hoặc nhiều container chia sẻ tài nguyên. Người dùng chọn container image, CPU/memory, storage, security group và network; Alibaba Cloud cung cấp compute nền.

### 5.1 Khi ECI hữu ích

- Job xử lý ảnh/video, ETL, kiểm thử tích hợp, công việc CI/CD có điểm kết thúc.
- Container chạy độc lập không đáng duy trì cả một Kubernetes cluster.
- Tải đột biến cần tăng năng lực container trong hệ thống Kubernetes sẵn có thông qua virtual node.
- Workload có thư viện/phần mềm được đóng gói bằng image OCI và không yêu cầu quản trị host OS.

### 5.2 Vòng đời và billing ECI

| ECI state | Ý nghĩa | Tính phí compute theo tài liệu? |
| --- | --- | --- |
| **Scheduling** | Đang tìm/cấp compute | Không |
| **Pending** | Đã cấp compute, bắt đầu tải image/khởi tạo container | **Có** |
| **Running** | Có container đang chạy | **Có** |
| **Restarting/Updating/Terminating** | Chuyển tiếp | Có, theo quy tắc tương ứng |
| **Succeeded/Failed/Expired** | Terminal, job hoàn tất hoặc thất bại/thu hồi | Không tính tiếp compute |
| **ScheduleFailed** | Không tạo được ECI | Không |

ECI tính **pay-as-you-go theo giây** cho tài nguyên đã cấp, thường **vCPU + memory** hoặc **ECS instance type** chọn cụ thể; tài liệu ghi nhận nếu cấu hình vCPU/memory không khớp specification hỗ trợ, hệ thống **làm tròn lên** và tính tiền theo cấu hình thực tế. Ngoài ra có thể có phí **image/data cache, temporary storage mở rộng, EIP/NAT, OSS/NAS/disk và log**.

**Không nhầm “container chạy CPU 2 phút” với “ECI được tính tiền đúng 2 phút”**: Pending image pull và một số trạng thái chuyển tiếp vẫn nằm trong thời gian tính phí. Cũng không giả định ECI tự lặp lại job đã Succeeded; cần scheduler/controller bên ngoài hoặc Kubernetes Job/CronJob.

### 5.3 Cách dùng ECI với Kubernetes

ECI hỗ trợ tích hợp **ACK** thông qua **virtual kubelet/virtual node**: scheduler đặt một số Pods lên năng lực ECI, không cần tăng tương ứng số ECS worker nodes. Tính năng này giúp giảm node nhàn rỗi, nhưng:

- Không phải mọi tính năng host-level (privileged, hostPath, daemonset, host networking, local disk) đều giống ECS node.
- Phải kiểm tra image registry, network path, IP quota, container limits và tài nguyên tại region.
- Pod cần dữ liệu bền vững phải dùng **OSS, NAS, managed disk hoặc data service phù hợp**, không phụ thuộc filesystem tạm.

### 5.4 Ví dụ thiết kế job ECI

~~~yaml
# PSEUDO CONFIG: bản thiết kế, không phải payload ECI OpenAPI.
job_name: thumbnail-batch
container_image: "registry.example.com/media/worker:1.3.0"
resource:
  vcpu: 2
  memory_gib: 4
region: ap-southeast-1
network:
  vpc: "<vpc-id>"
  vswitch: "<vsw-id>"
  security_group: "<sg-id>"
input: "OSS input prefix"
output: "OSS output prefix"
retry_policy: "Bounded, idempotent"
credentials: "Least-privilege runtime identity; no baked-in AccessKey"
~~~

**Kết quả thực hành:** chạy job, xác nhận log/exit code, quan sát thời gian Pending/Running, lưu output vào OSS, kiểm tra billable resource quantity và dọn ECI sau khi hoàn thành.

## 6. ACK: Kubernetes orchestration không đồng nghĩa một loại compute

**ACK Managed** cung cấp Kubernetes control plane do Alibaba Cloud vận hành. Nhóm ứng dụng quản lý **Deployments, Jobs/CronJobs, StatefulSets, HPA, RBAC, networking, storage** và lựa chọn năng lực compute cho Pods.

### 6.1 Các kiểu triển khai cần phân biệt

| Mô hình | Compute cho Pod | Thích hợp |
| --- | --- | --- |
| **ACK Managed Pro + ECS node pool** | ECS worker nodes do đội vận hành lựa chọn/quản lý | Production microservices, Kubernetes ecosystem, nodes 24/7 |
| **ACK Managed Basic + ECS** | ECS workers, cấp quản lý cluster khác | Lab/quy mô nhỏ khi phù hợp chính sách và SLA |
| **ACK Pro + ECI virtual node** | ECI Pods được cấp khi cần | Burst Jobs, giảm node nhàn rỗi |
| **ACK Pro + ACS compute** | Serverless Pod compute ACS theo tính năng tích hợp | Thêm năng lực Kubernetes serverless |
| **ACS cluster** | Serverless Kubernetes-compliant Pods; không cần quản trị ECS nodes | Dự án mới muốn Kubernetes serverless |
| **ACK Serverless cluster cũ** | Serverless container capacity | Không dùng làm phương án tạo cluster mới cho khách hàng chưa từng sử dụng từ 17/02/2025 |

Theo tài liệu, loại **ACK Dedicated** (tự vận hành cả control plane) không cho tạo mới rộng rãi từ **21/08/2024**, ngoại lệ CloudBox; không nên chọn mặc định cho dự án mới.

### 6.2 HPA, node autoscaler và virtual node

~~~mermaid
flowchart TD
  M["CPU/RPS metrics"] --> HPA["HPA thay đổi replicas"]
  HPA --> POD["Pods mới"]
  POD -->|Node còn capacity| ECS["ECS worker"]
  POD -->|Thiếu node| CA["Node autoscaler"]
  CA --> ECS
  POD -->|Virtual node được cấu hình| VIRT["ECI / ACS serverless Pod"]
  ECS --> READY["Readiness / Service / Ingress"]
  VIRT --> READY
~~~

- **HPA** thay đổi **số Pod** khi metric vượt ngưỡng; không tự tạo thêm máy tính vật lý.
- **Node autoscaling** thêm/giảm **ECS nodes** để đáp ứng các Pod thiếu capacity, nhưng phải có quota, inventory, vSwitch, disk và thời gian boot.
- **Virtual node ECI/ACS** cung cấp **Pod compute** theo nhu cầu, hạn chế số ECS nodes phải luôn chạy.
- Kubernetes **Deployment Running** không thay thế readiness, NetworkPolicy, PodDisruptionBudget, persistent storage và kế hoạch backup của dữ liệu.

### 6.3 Manifest minh họa workload K8s

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
      containers:
        - name: orders-api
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
            periodSeconds: 10
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

Đoạn trên là **manifest Kubernetes phổ thông**, không tự tạo cluster và không bảo đảm chạy nếu thiếu metrics-server, registry credentials, CNI, node capacity hoặc Service/Ingress. HPA dùng CPU cần metrics hoạt động và Pod có khai báo resource requests.

### 6.4 Chi phí và vận hành ACK

ACK Managed Pro có **phí quản lý cluster** ngoài phí ECS workers; cloud resources như NAT, ALB/CLB, EIP, disk, SLS và các Pod ECI/ACS được thanh toán theo dịch vụ tương ứng. Với Managed Basic, cấu trúc phí quản lý khác; vẫn có chi phí tài nguyên. Khi chọn ACK phải tính cả nhân lực quản trị Kubernetes upgrade, node pools, add-ons, security policies, network/CNI và storage/CSI.

**Không tạo cluster chỉ để chạy một cron job nhỏ** nếu không cần các năng lực K8s; ngược lại một tổ chức có hàng chục microservices, Helm, HPA, job controller và SRE có thể giảm công sức vận hành ứng dụng bằng ACK dù cluster có phí.

## 7. Serverless ứng dụng: Function Compute 3.0

**Function Compute (FC)** là dịch vụ **event-driven fully managed**. Code/runtime hoặc image được gọi khi có **HTTP request**, **OSS event**, message queue, log hoặc scheduled timer theo loại trigger được hỗ trợ.

### 7.1 Các trường hợp sử dụng

- OSS upload → tạo thumbnail, đọc metadata hoặc gắn nhãn ảnh.
- Webhook HTTP có xác thực; xử lý JSON và lưu kết quả vào RDS/Tablestore.
- Consumer xử lý event đơn hàng hoặc log/message với retry, DLQ và idempotency.
- Tác vụ ngắn theo lịch khi không cần duy trì VM 24/7.
- Web function/AI inference theo request nếu latency, GPU, memory và timeout phù hợp.

### 7.2 Scale-to-zero, concurrency và cold start

- FC tự cấp compute theo invocation; khi **minimum instance = 0** và không có request, theo billing mặc định có thể không phát sinh compute charges cho function không hoạt động.
- Nếu cấu hình **minimum instance > 0** hoặc reserved/resident capacity, instance idle vẫn có thể tính phí. Vì thế không nói “FC luôn miễn phí khi không có request”.
- **Concurrency** là số request đồng thời một instance xử lý; cấu hình phù hợp giúp tận dụng tài nguyên nhưng tăng rủi ro nghẽn CPU/memory trên một instance nếu vượt khả năng code.
- Cold start phụ thuộc runtime, image, network, dependencies và khởi tạo kết nối DB. Với Spring Boot/JVM lớn hoặc model AI, cần **đo p95/p99 cold start** thay vì giả định chỉ vài mili giây.
- FC có **giới hạn instance burst, tốc độ scale, thời gian chạy, request size và quota**; phải đối chiếu tài liệu theo region và chế độ.

### 7.3 HTTP trigger và event trigger

~~~mermaid
flowchart LR
  HTTP["HTTP Client"] --> H["FC HTTP Trigger"]
  OSS["OSS ObjectCreated"] --> E["FC Event Trigger"]
  MQ["Message Queue"] --> E
  H --> F["Function logic"]
  E --> F
  F --> DATA["OSS / RDS / Tablestore"]
  F --> LOG["SLS / monitoring"]
~~~

Với **HTTP trigger**, bật xác thực phù hợp (chữ ký/JWT/bearer hoặc lớp auth khác), giới hạn public endpoint khi cần và sử dụng custom domain/HTTPS. Mở **No Authentication** cho hàm xử lý dữ liệu riêng tư tạo lỗ hổng truy cập.

Với **event trigger**, một sự kiện có thể được xử lý lại; dùng **idempotency key**, cơ chế retry có giới hạn, DLQ, poison-message handling và tách side effect khỏi bước commit. FC không tự sao lưu trạng thái nghiệp vụ; dùng OSS/RDS hoặc dịch vụ ngoài function.

### 7.4 So sánh FC và ECI

| Khía cạnh | FC | ECI |
| --- | --- | --- |
| Đơn vị logic | Function hoặc web function | Container group |
| Đầu vào thường gặp | Trigger/event/HTTP invocation | Container job/API/Kubernetes Pod |
| Quản lý image | Runtime code hoặc custom container | Container image là trung tâm |
| Vòng đời ngắn | Phù hợp nếu timeout/resource limits đáp ứng | Hợp với job/container dài và nhiều binary |
| Cấp tài nguyên | Theo scaling/concurrency policy của FC | Tạo ECI theo spec vCPU/memory hoặc instance type |
| Billing | CU, active/idle/min capacity/invocations | vCPU-memory/instance type × thời gian billable |
| Tác vụ cần giữ state | Dùng dịch vụ ngoài | Dùng dịch vụ ngoài |

**Ví dụ:** hàm xử lý 1 ảnh trong 1 giây do OSS event kích hoạt → thử FC trước; một container ffmpeg nhiều thư viện, xử lý mỗi video 30 phút, cần disk tạm lớn → thử ECI/ACK Job trước. Luôn kiểm tra timeout, startup, quota, chi phí và giới hạn tạm lưu.

## 8. Bảng chọn workload thực tế

| Workload | Đặc trưng | Ứng viên ưu tiên | Lưu ý |
| --- | --- | --- | --- |
| Legacy Windows/Linux application | Cài OS service, kernel/driver, license | **ECS** | Patch, backup, SG, network |
| Spring Boot API 24/7, vài service | Tải đều, JVM cần warm | **ECS + ALB + Auto Scaling** | Cũng có thể ACK nếu đã có K8s |
| Nhiều microservices theo K8s | Helm, HPA, namespaces, rollout | **ACK Managed Pro** | Kỹ năng SRE, node pool và phí control plane |
| Container burst/Job độc lập | OCI image, có kết thúc, tải ngắt quãng | **ECI** | Quota, Pending billing, image pull |
| Job trên Kubernetes có sẵn | CronJob/Job, cần K8s scheduling | **ACK Job trên ECS/ECI/ACS** | Network/storage/Pod lifecycle |
| Kubernetes mới nhưng không muốn node | K8s API, serverless Pods | **ACS** | Kiểm tra tương thích/vùng; tránh luồng ACK Serverless cũ |
| OSS ObjectCreated → thumbnail | Xử lý ngắn theo event | **FC** | Idempotency và retry |
| Scheduled report vài phút/ngày | Chạy ngắn, không thường trực | **FC timer** hoặc **ECI Job** | Timeout, image/dependencies |
| Streaming consumer luôn kết nối | Chạy liên tục, state/offset | **ECS hoặc ACK** | Backpressure, offset checkpoint |
| GPU training nhiều giờ | Compute lớn, checkpoint | **ECS GPU / ACK GPU** | Quota GPU, disk/network |
| GPU inference thưa | Theo request, model phù hợp | **FC GPU hoặc ECI GPU** | Cold start/VRAM/warm policy |
| Hệ thống database chính | Stateful, HA/backup | **RDS/PolarDB managed** trước | Không nên tự host DB nếu không cần |
| Traffic rất thưa | 0 phần lớn thời gian | **FC** hoặc **ECI/ACS theo job** | Warm capacity có phí |
| Tải ổn định và utilization cao | Dùng compute cả tháng | **ECS/ACK với ECS nodes** | Subscription/savings plan vs opex |

**Không có câu trả lời “ACK luôn tốt hơn ECS” hoặc “serverless luôn tiết kiệm”.** Nền tảng đúng là nền tảng đáp ứng workload với chi phí và rủi ro vận hành chấp nhận được.

## 9. Ước lượng capacity trước khi chọn nền tảng

Một so sánh công bằng phải bắt đầu từ **số request, thời gian xử lý, concurrency, CPU/memory và thời gian chờ** — không bắt đầu từ giá niêm yết một VM.

### 9.1 API HTTP: số kết nối đồng thời và replica

Theo định luật Little, với hệ thống ổn định và cùng phạm vi đo:

~~~text
Concurrency trung bình ≈ RPS trung bình × Response_time_trung_bình_giây

Ví dụ:
  RPS = 400
  Thời gian phản hồi trung bình = 0,20 s
  In-flight requests trung bình ≈ 400 × 0,20 = 80
~~~

Đừng thay thời gian trung bình bằng p95/p99 trong công thức trên; p95/p99 dùng làm **tiêu chí latency/SLO** nhưng không tự là kỳ vọng toán học. **80 in-flight requests không đồng nghĩa cần 80 vCPU**, vì một request có thể chờ I/O hoặc truy vấn DB.

Giả sử load test đo một replica **an toàn ở 100 RPS** mà vẫn đạt p95/p99 latency, error rate và giới hạn RDS:

~~~text
Min replicas = ceil(400 RPS / 100 RPS/replica) = 4

Target với headroom 25% = ceil(4 × 1,25) = 5 replicas
~~~

Nếu chạy 5 Pods trên ACK nhưng node pool chỉ đủ tài nguyên cho 3 Pods, HPA tăng replica sẽ khiến Pod **Pending** chứ không cấp phép màu 2 Pods mới. Nếu FC có concurrency quota thấp hơn peak, hệ thống vẫn có thể bị throttle. Nếu dùng ECS, phải có ít nhất 5 instance phù hợp (hoặc nhiều replica được kiểm thử trên cùng VM) và dự phòng nhiều zone.

### 9.2 Job theo đợt: tổng vCPU-giờ

Giả sử **300 job** mỗi job dùng **2 vCPU trong 4 phút**:

~~~text
Tổng CPU = 300 job × 2 vCPU × 4 phút
         = 2.400 vCPU-phút = 40 vCPU-giờ

Muốn hoàn tất trong 30 phút (0,5 giờ):
  cần tối thiểu 40 / 0,5 = 80 vCPU hiệu dụng
~~~

80 vCPU chỉ là **cận lý thuyết** nếu mọi job song song, CPU sử dụng đủ 100% và không có overhead. Phải tính thêm **memory, data fetch từ OSS, queue throughput, startup, retries và giới hạn kết nối RDS**. Với batch theo đợt, ECI/ACS hoặc ACK kết hợp virtual node đáng đánh giá nếu quota đáp ứng; với job chạy liên tục cả ngày, ECS/ACK có thể kinh tế hơn.

### 9.3 FC: rate/concurrency và retry

Nhóm ứng dụng cần đo **function invocation duration, configured vCPU/memory/disk/GPU, concurrency per instance, on-demand/provisioned mode và error/retry**. Khi traffic tăng từ 100 lên 10.000 events/phút, câu hỏi không chỉ là “FC có tự scale không?” mà còn:

- Maximum burst và growth rate tại region có đủ?
- RDS connection pool sẽ chịu được bao nhiêu connection từ nhiều function instances?
- Nếu event bị retry ba lần, có sinh ba đơn hàng hoặc ba thumbnail trùng không?
- Queue cần bao lâu để drain backlog sau sự cố?
- Cold start p99 có thỏa giới hạn?

Đối với stream liên tục, một consumer ổn định trên ACK/ECS có thể thích hợp hơn các lời gọi function mới từng message; nhưng FC vẫn cần được PoC nếu event integration mang lại lợi ích rõ.

## 10. Đo và so sánh tổng chi phí

### 10.1 Các dòng phí không được bỏ sót

| Nền tảng | Compute meter | Các khoản khác thường bị bỏ quên |
| --- | --- | --- |
| ECS | Instance type × thời gian tài nguyên còn được giữ theo billing method | Cloud disk, snapshot, public network, EIP, ALB, NAT, image license |
| ECI | vCPU/memory đã yêu cầu hoặc instance type × giây billable; Pending được tính | Image/data cache, temporary storage, registry egress, NAT/EIP, OSS/NAS |
| ACK Pro trên ECS | Cluster management fee + ECS worker node hours | ALB/CLB, NAT, EIP, disk/PVC, monitoring, logs, scaling burst |
| ACK trên virtual ECI/ACS | Cluster management nếu có + serverless Pod compute | Container storage/network, quotas và billing của dịch vụ gốc |
| ACS | Pod resource specification × thời gian, có thể làm tròn cấu hình | VPC, ALB, log, storage, registry |
| FC 3.0 | CU/resource usage theo vCPU, memory, disk, invocation, GPU nếu dùng | Minimum/resident idle fees, OSS/RDS/MQ, NAT, log, bandwidth |

**ECI không chỉ tính CPU thực dùng:** tài liệu tính theo số **vCPU và memory đã yêu cầu** hoặc ECS instance type, có thể làm tròn specification. **ACS** có mô hình Pod compute dựa trên resource limits theo quy tắc riêng. **FC 3.0** quy đổi resource usage ra **Compute Unit (CU)**, có phân biệt elastic active/idle/minimum count và resident. **ACK Pro** có **phí quản lý cluster** ngoài chi phí ECS nodes và cloud services liên quan.

### 10.2 Ví dụ giả định: job 2 giờ mỗi ngày

Một job chạy 2 giờ/ngày, 30 ngày, cần 2 vCPU/4 GiB trong thời gian xử lý.

~~~text
Giờ job trong tháng = 2 × 30 = 60 giờ
Giờ VM 24/7 trong tháng = 24 × 30 = 720 giờ

Giả định đơn giá (không phải bảng giá Alibaba Cloud):
  ECS VM = 0,10 USD/giờ
  ECI container = 0,12 USD/giờ

Giữ ECS chạy 24/7:
  720 × 0,10 = 72,00 USD compute/tháng

Tạo ECI chỉ khi chạy job, giả định billable đúng 60 giờ:
  60 × 0,12 = 7,20 USD compute/tháng

Chênh lệch compute giả định: 64,80 USD/tháng
~~~

Không kết luận ECI luôn tiết kiệm 90% từ phép tính này: phải cộng thời gian **Pending/image pull**, disk/cache, network, lỗi/retry. ECS có thể dùng **Stop Economical Mode** nếu đủ điều kiện, Spot, savings plan hoặc dùng chung một VM để chạy nhiều job; nếu job chiếm tải gần 24/7, kết quả có thể đảo chiều.

### 10.3 Total Cost of Ownership (TCO)

~~~text
TCO_tháng =
    Compute_fee
  + Cluster_management_fee
  + Disk_snapshot_and_backup
  + ALB_NAT_EIP_Internet_egress
  + Data_services_RDS_OSS_MQ
  + Monitoring_logs_security
  + Operations_labor_and_incident_risk
~~~

Ngân sách kỹ thuật phải so sánh **cùng region, cùng workload, cùng SLO, cùng thời gian quan sát và cùng cấu hình dữ liệu**, tính cả thời gian triển khai, cập nhật và khắc phục sự cố. Một lựa chọn có compute rẻ hơn nhưng gây downtime dài hoặc đòi đội vận hành chuyên biệt có thể có TCO cao hơn.

## 11. Security, network và dữ liệu trên từng nền tảng

### 11.1 Network path quan trọng không kém compute

- **ECS:** VPC/vSwitch, private IP, security group, route; dùng ALB hoặc EIP khi cần public access.
- **ECI:** VPC/vSwitch/security group, container registry/image pull; nếu cần Internet egress có thể phải cấp EIP/NAT, tùy topology.
- **ACK:** phải cấu hình CNI, Kubernetes Service/Ingress, network policy/security group, node và virtual-node egress. Pod Running không chứng minh có route tới RDS.
- **FC:** nếu cần truy cập resource private, dùng VPC integration khi phù hợp; HTTP trigger công khai cần authentication, custom domain và kiểm soát traffic.

Đọc OSS từ cùng region nên xét **internal endpoint**; truy cập Internet qua NAT/EIP có thể tính phí truyền và xử lý traffic. Không coi public networking là mặc định miễn phí khi chọn nền tảng serverless.

### 11.2 Identity và secrets

| Nền tảng | Cách cấp quyền ưu tiên | Tránh |
| --- | --- | --- |
| ECS | RAM instance role với STS temporary credentials | AccessKey dài hạn trong image/cloud-init |
| ECI | Runtime role hoặc cơ chế cấp quyền/secret được ECI hỗ trợ | Token hardcode trong Docker image |
| ACK | RRSA/Workload Identity cho Pods khi phù hợp; node role tách biệt | Dùng quyền admin của node cho mọi Pod |
| FC | Function execution role chỉ cấp quyền tài nguyên cần thiết | Cho mọi function quyền AdministratorAccess |

Ví dụ API chỉ cần đọc một prefix OSS, giới hạn quyền đọc đúng bucket/prefix, không cấp quyền xóa hay quản trị RAM. Nếu workload có nhiều service/namespace, không dùng một credentials dùng chung cho tất cả; kiểm toán bằng ActionTrail và log truy cập liên quan.

### 11.3 Stateful workload và backup

**Stateful không đồng nghĩa buộc phải chạy ECS.** Có thể dùng StatefulSet/PVC trên ACK hoặc truy cập RDS/OSS/NAS từ ECI/FC, nhưng phải thiết kế **data lifecycle và restore**. Đừng dùng filesystem tạm của container/function làm nơi giữ dữ liệu nghiệp vụ.

- Dữ liệu giao dịch: managed RDS/PolarDB với backup/HA theo gói phù hợp.
- Object: OSS, versioning/lifecycle khi cần.
- Session/cache: Redis/managed service nếu cần đa replica.
- Job dài: checkpoint/durable queue để retry không làm lại từ đầu hoặc ghi trùng.
- Disaster recovery: ghi rõ **RPO/RTO**; nhiều Pods/instances không tự biến database thành HA.

## 12. Hiệu năng, mở rộng và quan sát

| Tín hiệu quan sát | ECS | ECI | ACK | FC |
| --- | --- | --- | --- | --- |
| Capacity | CPU/memory/disk, network, instance type | Spec vCPU-memory, vCPU quota | Node allocatable, Pod requests, HPA | Configured CPU/memory, concurrency, quota |
| Startup | VM boot, cloud-init | Image pull, container start | Pod schedule + image/node start | Runtime init/cold start |
| Health | ECS health, OS/app readiness, ALB | Pod status, exit code, app logs | Node Ready, Pod readiness, controller health | Error, timeout, successful invocation |
| Scaling | Auto Scaling activities | ECI creation/termination | HPA, node autoscaler, virtual nodes | Instances, burst/growth limits |
| Latency | ALB p95/p99, network | Job duration, container init | Pod p95/p99, scheduling queue | Duration, cold-start p99 |
| Cost | VM hours/disk/egress | vCPU-memory seconds, Pending | Cluster/node/Pod/network | CU/invocations, idle/min |

### 12.1 Thử tải có kiểm soát

1. **Baseline:** chạy cùng dữ liệu và code/image trên các ứng viên.
2. **Steady load:** đo p50/p95/p99, error rate, CPU/memory, số lượng instance/Pod, request cost.
3. **Burst 5–10 lần:** xem thời gian đạt capacity mới, queue backlog, throttling và DB connections.
4. **Cold scenario:** scale về 0/idle khi có thể, sau đó đo startup cho request đầu tiên và nhóm request tiếp theo.
5. **Failure:** làm lỗi một Pod/VM/container trong lab; chứng minh retry hoặc replacement không mất dữ liệu.
6. **Scale-in:** kiểm tra graceful shutdown, drain connections, queue acknowledgement và xử lý task đang chạy.
7. **Billing:** đối chiếu consumption theo sản phẩm, lưu lượng Internet, các disk/logs tách rời.

**Running không đồng nghĩa ứng dụng sẵn sàng**: ECS cần OS/app health; K8s cần readiness; ECI cần biết process/exit state; FC cần đo response nghiệp vụ. So sánh trên **transaction thành công và latency SLO**, không chỉ số instance đã tạo.

## 13. Kiến trúc kết hợp nhiều mô hình compute

Không nhất thiết chọn duy nhất một hình thức cho cả hệ thống:

~~~mermaid
flowchart TB
  USER["Mobile / Web"] --> LB["ALB hoặc API ingress"]
  LB --> API["orders-api: ECS / ACK"]
  API --> DB["RDS"]
  API --> MQ["Message Queue"]
  MQ --> FC["FC: xử lý event ngắn"]
  MQ --> JOB["ECI / ACK Job: xử lý nặng"]
  OSS["OSS ObjectCreated"] --> FC2["FC: metadata / thumbnail"]
  JOB --> OSS
  FC --> DB
  FC2 --> OSS
~~~

Gợi ý: API 24/7 cần warm replicas, FC xử lý webhook/OSS events, ECI xử lý batch nặng, dữ liệu nghiệp vụ nằm ở RDS/OSS. Nhưng kiến trúc lai cũng tăng số công nghệ vận hành. Với nhóm nhỏ, chỉ nên tách khi có lợi ích đo được về **chi phí, độ trễ, năng lực scale hoặc mô hình ownership**.

## 14. Quy trình ra quyết định có thể kiểm toán

### Bước 1 — Viết workload profile

~~~yaml
# Phiếu đánh giá giả định, KHÔNG phải payload ECS/ECI/FC OpenAPI.
workload: orders-thumbnail-worker
region: ap-southeast-1
artifact: "OCI container image"
duration_seconds:
  average: 45
  max: 300
jobs_per_day: 10000
peak_concurrency: 150
resources:
  vcpu: 2
  memory_gib: 4
data:
  input: OSS
  output: "OSS + RDS"
quality:
  cold_start_tolerance_seconds: 8
  queue_drain_deadline_minutes: 15
  retryable: true
  idempotent: true
team:
  kubernetes_required: false
  os_admin_required: false
~~~

### Bước 2 — Chọn hai phương án khả thi

Với profile ví dụ, thử **FC** nếu một invocation đáp ứng runtime/memory/timeout và concurrency; thử **ECI** nếu code đã đóng gói OCI image, job dài hoặc cần thư viện native nặng. **ACK** chỉ có lợi nếu hệ thống đã dùng Kubernetes hoặc cần K8s orchestration cho cả pipeline; xây cluster mới chỉ cho một job nhỏ cần được giải trình.

### Bước 3 — PoC trên cùng tập dữ liệu

Đo đủ ba mức: **tải bình thường, peak và lỗi/retry**. Thu:

- Cold start/Pending/boot → readiness.
- Job duration và queue delay p50/p95/p99.
- Tỷ lệ lỗi, timeout, số duplicate business effects.
- Số worker/POD/instance, CPU/memory peak và quota utilization.
- Cost trên **1.000 transaction/object** với đầy đủ network/storage/logging.

### Bước 4 — Quy tắc chấp nhận

~~~text
PASS nếu tất cả điều kiện nghiệp vụ được duyệt đều đạt:
  Successful jobs >= 99,9%
  Không tạo output trùng khi retry
  p95 job_duration <= SLO thỏa thuận
  Peak queue drain <= 15 phút
  Cost per 1.000 objects <= ngân sách mục tiêu
  Không dùng credential dài hạn
  Có log, alert và rollback
~~~

Đây là **ngưỡng minh họa do doanh nghiệp đặt**, không phải SLA do Alibaba Cloud cam kết.

### Bước 5 — Chuyển production theo giai đoạn

Chuẩn bị RAM role và VPC/network policies, pin artifact version/digest, triển khai canary, bật CloudMonitor/SLS/ActionTrail và ngân sách Cost Management, sau đó mở tải từng đợt. Có kế hoạch rollback nếu image update, scale policy hoặc ingress làm sai số lượng instance hoặc lỗi ứng dụng.

## 15. Các ngộ nhận thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “ACK là máy chủ ảo giống ECS.” | ACK là Kubernetes orchestration; worker thường là ECS hoặc serverless Pod capacity |
| “Serverless chỉ có FC.” | ECI và ACS cũng cung cấp compute serverless cho container |
| “ECI chỉ tính CPU thực dùng.” | Tính theo spec vCPU-memory/instance type trong thời gian billable |
| “FC luôn miễn phí khi idle.” | Min/provisioned/resident configurations có phí theo chế độ |
| “ACK tự tăng CPU ngay khi HPA tạo Pod.” | Cần node autoscaler hoặc virtual compute capacity; Pod có thể Pending |
| “ACK Serverless tạo cluster mới bình thường.” | Người dùng mới bị hạn chế từ 17/02/2025; đánh giá ACS/ACK Pro |
| “FC không có cold start và quota.” | Có runtime init, execution limits, burst/concurrency quotas |
| “Một Pod Running là HA.” | Cần replicas, zone distribution, liveness/readiness và DB HA |
| “Dữ liệu trong /tmp của function/ECI an toàn lâu dài.” | Dữ liệu quan trọng phải đưa ra storage bền vững |
| “Kubernetes miễn phí vì control plane managed.” | ACK Pro có phí cluster và phí nodes, network, storage |
| “Chọn Spot cho mọi production workload.” | Spot có thể bị reclaim, cần fallback và dữ liệu/checkpoint |

## 16. Bài tập tình huống và gợi ý

### A. API orders 24/7

Ứng dụng Spring Boot nhận **600 RPS** giờ cao điểm; response trung bình **0,15 giây**, yêu cầu p99 ổn định, có ALB và RDS. Nhóm SRE chưa vận hành Kubernetes.

1. Chọn hai ứng viên, giải thích vì sao **ECS + ALB + Auto Scaling** có thể có chi phí vận hành thấp hơn xây một ACK cluster mới.
2. Tính concurrency trung bình theo Little's Law.
3. Một ECS chịu an toàn **120 RPS** ở SLO đã kiểm thử; tính số máy tối thiểu và thêm 20% headroom.
4. Nêu phương án zone HA, RAM, SG, backup RDS và giám sát ứng dụng.
5. Khi nào nên chuyển sang ACK?

**Gợi ý:** concurrency ≈ **600 × 0,15 = 90**; cần tối thiểu **ceil(600/120) = 5 ECS**, thêm 20% headroom → **6 ECS**. Kiểm tra thêm giới hạn RDS/network và phân bố zone.

### B. Tạo thumbnail từ OSS

Có 20.000 ảnh mỗi ngày, mỗi ảnh xử lý **10 giây CPU đơn luồng**; workload ngắt quãng và có duplicate events.

1. So sánh FC OSS trigger và ECI container job.
2. Tổng compute đơn luồng trước parallelism = **200.000 giây ≈ 55,6 giờ/ngày**; giải thích cách chọn concurrency.
3. Thiết kế idempotency key và retry/DLQ.
4. Chỉ ra quyền OSS read/write tối thiểu và cách tránh AccessKey dài hạn.
5. Nếu mỗi job tăng lên **15 phút** và cần 20 GiB disk tạm, phải kiểm tra giới hạn nào?

### C. Microservices và livestream burst

Có 35 service container với Helm/HPA/namespace, tải nền ổn định nhưng burst CPU 6 lần trong 15 phút.

1. Phân biệt HPA, cluster/node autoscaling và ECI/ACS virtual compute.
2. Đề xuất ACK Managed Pro trên ECS baseline kết hợp burst capacity nếu tương thích.
3. Giải thích nguyên nhân Pod Pending dù HPA tăng replicas.
4. Liệt kê phí cluster, nodes, Pod serverless, ALB, NAT, disk và logs.
5. Vì sao không lấy ACK Serverless kiểu cũ làm lựa chọn tạo mới mặc định?

### D. Báo cáo cuối ngày

Job cần 2 vCPU, 4 GiB RAM, chạy **90 phút/ngày**, có thể chờ cấp máy.

1. Tính **45 giờ/tháng** (30 ngày) và so sánh ECS chạy 24/7 với ECI theo thời gian billable.
2. Nếu ECS dùng Stop Economical Mode ngoài giờ, lưu ý gì về khả năng Start và phí disk?
3. Khi đã dùng K8s, điều kiện nào khiến ACK CronJob trên ECI/ACS hợp lý?
4. Nêu checkpoint/timeout/retry để job thất bại không làm ghi trùng dữ liệu.

**Kết luận tự đánh giá:** đáp án tốt không chỉ nêu tên sản phẩm mà có **lý do workload, tính toán tài nguyên, mô hình phí, bảo mật, phụ thuộc dữ liệu, failure mode và phép đo xác nhận**.

## 17. Tài liệu Alibaba Cloud chính thức

Các tài liệu sau được đối chiếu theo trạng thái công bố đến **11/2026**. Cần kiểm tra giá, quota và khả năng triển khai ở đúng account/region khi đưa vào production.

- [ECS — What is ECS?](https://www.alibabacloud.com/help/en/ecs/user-guide/what-is-ecs), [Instance overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52) và [Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview) — VM architecture, instance families, tính phí.
- [ECI — What is Elastic Container Instance?](https://www.alibabacloud.com/help/en/eci/product-overview/what-is-elastic-container-instance) — ECI container model và use cases.
- [ECI — Billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances), [Billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview) và [Pod lifecycle](https://www.alibabacloud.com/help/en/eci/user-guide/lifecycle-of-an-elastic-container-instance-2) — vCPU-memory, thời gian Pending/Running, phí.
- [ECI — Integrate ACK with ECI](https://www.alibabacloud.com/help/en/eci/user-guide/connection-overview) — Kubernetes virtual node.
- [ACK — What is ACK?](https://www.alibabacloud.com/help/en/ack/product-overview/product-introduction), [ACK Managed overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/what-is-ack) và [Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) — cluster, controllers, node/pod scaling.
- [ACK — Billing for managed clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) và [Cloud resource costs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/billing-of-cloud-services) — management fee và tài nguyên worker.
- [ACK Serverless — New-user creation restrictions](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/create-an-ask-cluster-2) — thông báo hạn chế từ 17/02/2025.
- [ACS — Product overview](https://www.alibabacloud.com/help/en/cs/product-overview/product-introduction) và [ACS billing](https://www.alibabacloud.com/help/en/cs/product-overview/product-billing-rules) — Kubernetes-compatible serverless container compute.
- [Function Compute — What is FC?](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute) và [FC billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc) — event-driven, CU, active/idle.
- [Function Compute — Scaling limits](https://www.alibabacloud.com/help/en/functioncompute/instance-scaling-restrictions-and-rules), [HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview) và [Trigger management](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers) — concurrency, timeout, HTTP/event integration.
