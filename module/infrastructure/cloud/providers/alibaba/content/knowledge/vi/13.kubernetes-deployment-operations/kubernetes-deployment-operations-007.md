# Đánh giá ACK Serverless và compute theo Pod trên Alibaba Cloud

## 1. Bối cảnh, phạm vi và mục tiêu

Một hệ thống bán hàng có **Spring Boot API** phục vụ khách hàng liên tục, một **CronJob** tổng hợp doanh thu cuối ngày và hàng nghìn tác vụ xử lý ảnh chạy theo đợt. Với mô hình Kubernetes truyền thống, đội vận hành phải tạo các ECS worker node có đủ CPU/RAM, duy trì node pool, cập nhật OS và điều chỉnh capacity. Nếu workload dao động mạnh, nhiều node có thể rảnh lúc ít tải; nếu lưu lượng tăng đột biến, việc tạo node mới có thể đến chậm hơn việc cần tạo Pod.

**ACK Serverless** và các loại **compute theo Pod** cho phép chuyển một phần trách nhiệm quản lý node sang Alibaba Cloud. Thay vì mua sẵn nhiều VM, người dùng khai báo workload Kubernetes; dịch vụ cấp tài nguyên thực thi cho từng Pod hoặc đơn vị tương đương. Tuy nhiên, **không quản lý node không đồng nghĩa không cần vận hành**: vẫn phải quyết định cách autoscale, requests/limits, IAM, VPC, storage, image pull, SLA và kiểm soát ngân sách.

Bài này thuộc chương **Triển khai và vận hành Kubernetes**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung liên kết với phần kiến thức của mô-đun về ECS, VPC, RAM, ACK, ACR, OSS, RDS, workload serverless, giám sát và kiểm soát chi phí. Trọng tâm là **đánh giá kiến trúc và lựa chọn đúng loại compute cho Pod**, không phải chỉ làm theo các bước tạo cluster.

Sau khi học, bạn có thể:

1. Phân biệt **ACK Serverless cluster**, **ACK Managed/Pro với node ECS**, **ECI Pod trên virtual node** và **Container Compute Service (ACS)**.
2. Nhận diện thay đổi quan trọng trong vòng đời ACK Serverless từ **17/02/2025**, tránh xây thiết kế mới trên luồng tạo cluster đã bị hạn chế.
3. Giải thích cách một Pod dùng compute theo yêu cầu và mối quan hệ giữa **Pod, ECI instance, virtual node, namespace và control plane**.
4. Chọn nền tảng theo workload **stateless API, CronJob, batch, burst traffic, stateful service, GPU** và yêu cầu node-level access.
5. Cấu hình và kiểm tra **CPU/memory requests/limits, ECI compute specification, ACS compute class/QoS**, tránh ước tính sai hóa đơn.
6. Triển khai ví dụ Kubernetes **Deployment/Job/HPA** có health check, giới hạn tài nguyên và chiến lược quay lui.
7. Thiết kế network, storage, secret, image registry, quyền truy cập, multi-zone và khả năng phục hồi phù hợp.
8. Ước lượng chi phí theo **vCPU/GiB × thời gian Pod được tính phí**, so sánh với ECS node pool trong kịch bản có thể đo.
9. Phân tích **Pending, ErrImagePull, thiếu quota, OOM, chậm khởi động** và triển khai một lab có cleanup.

## 2. Lưu ý vòng đời sản phẩm: ACK Serverless không mở tạo mới cho mọi khách hàng

**Thông tin có hiệu lực tại thời điểm viết (29/11/2026):** theo thông báo của Alibaba Cloud, kể từ **17/02/2025**, tài khoản **chưa từng tạo ACK Serverless cluster** không còn được dùng giao diện tạo mới loại cluster này. Tài khoản đã là khách hàng ACK Serverless trước đó vẫn có thể sử dụng cluster hiện có và tạo thêm cluster trong hạn mức mặc định theo điều kiện sản phẩm.

Với dự án mới, hai đường đi chính thức được khuyến nghị:

- **Container Compute Service (ACS) cluster:** serverless Kubernetes không phải tự quản trị worker node, có phân loại compute và QoS riêng.
- **ACK Managed Cluster Pro Edition + serverless compute:** chạy phần ổn định trên node pool ECS, dùng **virtual node/ECI hoặc ACS Pod** theo khả năng hỗ trợ để hấp thụ đỉnh tải và chạy batch.

Nếu một tổ chức đã có **ACK Serverless cluster** hợp lệ, bài học vẫn áp dụng cho vận hành loại cluster này. Nếu tài khoản chưa từng tạo, **không bắt đầu lab bằng giả định có thể bấm Create ACK Serverless**; chọn ACS cluster hoặc ACK Pro có virtual node trong môi trường được cấp. Trường hợp đặc biệt muốn tạo ACK Serverless cần hỏi hỗ trợ Alibaba Cloud, không xem ngoại lệ là quyền mặc định.

**Không nhầm tên:** tài liệu cũ có thể gọi ACK Serverless là **ASK (Serverless Kubernetes)**. **ECI** là tài nguyên compute container, **ACS** là sản phẩm serverless container mới hơn, còn **ACK** là nền tảng quản lý Kubernetes. Các tên này liên quan nhưng không thay thế nhau về control plane, API, giá và feature.

## 3. Những khái niệm kiến trúc cần phân biệt

| Khái niệm | Vai trò | Ai quản lý node vật lý/VM? |
|---|---|---|
| Kubernetes control plane | API server, scheduler, controllers và trạng thái cluster | Alibaba Cloud quản lý trong ACK/ACS managed |
| ACK Managed Pro | Cluster Kubernetes dùng ECS worker nodes và có thể dùng virtual nodes | Người dùng quản trị ECS node pools; cloud quản lý control plane |
| ACK Serverless (cluster cũ) | Kubernetes cluster không cần ECS worker pool cho ứng dụng; dùng ECI Pods | Alibaba Cloud cấp compute cho mỗi Pod |
| ECI (Elastic Container Instance) | Đơn vị chạy container serverless cô lập, có thể tương ứng một Pod | Alibaba Cloud quản lý compute underlying |
| Virtual node / Virtual Kubelet | Biểu diễn năng lực ECI/ACS thành node ảo để Kubernetes schedule Pods | Cloud quản lý máy thực phía sau |
| ACS cluster | Serverless Kubernetes control plane và compute Pods theo class/QoS | Alibaba Cloud |
| ACS Pod trong ACK Pro | Compute do ACS cung cấp nhưng điều phối từ một ACK cluster hỗn hợp | Cloud quản lý runtime ACS, người dùng quản lý các node ECS khác |
| Kubernetes Deployment | Khai báo số Pod replicas, rollout và tự khôi phục | Người dùng cấu hình manifest |
| HPA / CronHPA / VPA | Điều chỉnh replicas hoặc resource specifications theo chính sách | Người dùng chịu trách nhiệm về signal và giới hạn |
| ACR / OSS / RDS | Registry, object storage, database | Dịch vụ quản lý độc lập; phí và IAM riêng |

### 3.1. Kiến trúc ACK truyền thống và ACK Serverless

~~~mermaid
flowchart TB
    subgraph N["ACK Managed Pro - worker ECS"]
        CN["ACK control plane"] --> SCH["Scheduler"]
        SCH --> E1["ECS Node A\nPod shop-api-1 + sidecars"]
        SCH --> E2["ECS Node B\nPod shop-api-2 + workloads"]
        SCALE["Node pool autoscaler"] -. "Tăng/giảm ECS" .-> E2
    end
    subgraph S["ACK Serverless - Pods dùng ECI"]
        CP["Managed Kubernetes control plane"] --> VK["Serverless scheduling/virtual nodes"]
        VK --> P1["ECI instance = Pod A"]
        VK --> P2["ECI instance = Pod B"]
        VK --> P3["ECI instance = Job Pod"]
    end
~~~

Ở **ACK với node ECS**, nhiều Pods có thể dùng chung một node; node luôn tồn tại và thường tính phí theo đời sống instance dù Pods ít chạy. Trong mô hình **ECI**, một ECI instance cung cấp runtime cho **một Pod**, có thể gồm nhiều containers (app + sidecar). Không phải **mỗi container = một ECI instance**.

Lưu ý: node ảo nhìn giống đối tượng Node của Kubernetes nhưng **không phải một máy Linux mà bạn SSH vào để cài agent, kernel module hay chạy DaemonSet**. Khả năng debug/giám sát/storage phải dựa vào các thành phần dịch vụ hỗ trợ.

### 3.2. Mô hình lai: chọn Pod nào chạy trên ECS, ECI hoặc ACS

~~~mermaid
flowchart LR
    USER["Người dùng"] --> ALB["ALB / Ingress"]
    ALB --> API1["shop-api: ECS node pool ổn định"]
    ALB --> API2["shop-api burst: ECI hoặc ACS Pod"]
    Q["Queue / EventBridge"] --> JOB["Job pod: ECI hoặc ACS"]
    API1 --> RDS["RDS private"]
    API2 --> RDS
    JOB --> OSS["OSS input/output"]
    API1 --> OSS
~~~

Mô hình lai có ý nghĩa khi cần **giữ phần tải nền trên ECS có giá/capacity đã tối ưu**, còn workload tăng đột ngột hoặc ngắn hạn chạy trên compute theo Pod. Để hoạt động, phải có **virtual node, scheduling policy, đủ quota, VPC/vSwitch, registry access và application readiness**; việc gắn nhãn sai có thể khiến Pod không vào đúng nơi.

### 3.3. Phân biệt scale workload và scale compute

- **HPA/replicas** trả lời: ứng dụng cần bao nhiêu Pods để xử lý tải?
- **Node autoscaler** trả lời: ACK dùng ECS nodes cần thêm bao nhiêu máy để schedule được Pods?
- **ECI/ACS serverless compute** trả lời: Pod được cấp tài nguyên thực thi theo yêu cầu mà không cần tạo node ECS dành riêng?
- **VPA/rightsizing** trả lời: CPU/RAM nên đặt bao nhiêu trên mỗi Pod?
- **Scale-to-zero** trả lời: có thể không chạy Pod nào khi không có request/job hay không? Cần cơ chế như Knative/KEDA hoặc controller phù hợp; HPA thông thường **không tự động scale Deployment từ 1 về 0**.

Không dùng thuật ngữ “autoscaling vô hạn”. Kubernetes control plane, scheduler, network IP, quota, region/zone capacity và backend RDS đều có giới hạn.

## 4. So sánh các lựa chọn triển khai cuối năm 2026

| Tiêu chí | ACK Managed Pro + ECS | ACK Serverless hiện hữu | ACS cluster (mới) | ACK Pro + ECI/ACS virtual node |
|---|---|---|---|---|
| Trạng thái phù hợp | Dự án mới, production | Khách đã có cluster/đủ điều kiện | **Ưu tiên đánh giá cho serverless cluster mới** | Dự án mới hoặc ACK đang dùng |
| Worker nodes | Do team quản lý ECS node pool | Không quản trị node ECS của workload | Không quản trị node | Có ECS cho base load, serverless cho selected pods |
| Đơn vị tính phí compute | ECS theo instance/uplink time và tài nguyên | ECI Pod theo cấu hình và thời gian | ACS Pod theo compute class/QoS, vCPU/RAM/GPU | Kết hợp ECS + ECI/ACS |
| Phù hợp tải ổn định | Tốt nếu packing cao, reserved/savings | Tùy chi phí requests | Tùy giá Pod và cam kết | Baseline ECS, burst Pods |
| Tải ngắn/burst/batch | Cần node headroom/autoscaling | Phù hợp | Phù hợp | Rất phù hợp cho selected workloads |
| DaemonSet/host access | Hỗ trợ tùy chính sách cluster | **Hạn chế quan trọng** | Phải kiểm tra feature/limitation ACS | Chỉ trên node ECS; không áp dụng như node thực lên ECI |
| Tối ưu capacity | Bin-packing nhiều Pods/node | Pod-based resource allocation | Theo Pod specification/class | Vừa bin-packing vừa Pod-based |
| Hoạt động vận hành | OS/node image, pool, upgrades, capacity | Network/storage/observability/Pod policies | Network/storage/observability/Pod policies | Hai lớp scheduling và cost management |
| Rủi ro chính | Node idle, scale-out chậm, node failures | Khả dụng vùng, quota, supported features | QoS/class/round-up, supported features | Tính đúng đắn của placement và đồng bộ chính sách |

**Đề xuất sơ bộ:** nếu công ty mới bắt đầu mà cần Kubernetes hoàn toàn serverless, **nghiên cứu ACS cluster trước** vì điều kiện tạo mới ACK Serverless đã thay đổi. Nếu đã có ACK Pro và muốn xử lý burst, đánh giá **virtual node** trước khi tạo thêm một cluster. Nếu workload phụ thuộc hostNetwork, privileged container hay DaemonSet bắt buộc, có thể giữ node ECS.

## 5. Phân tích workload để quyết định có nên dùng compute theo Pod

Đừng bắt đầu bằng câu hỏi “serverless có rẻ không?”. Hãy định nghĩa tải và ràng buộc:

| Workload | Lợi ích serverless Pod | Rủi ro/điều kiện |
|---|---|---|
| Web/API có lượng truy cập tăng giảm đột ngột | Tăng replicas mà không giữ ECS nodes dự phòng quá nhiều | Startup, readiness, minimum replicas, DB connection storm |
| API chạy 24/7 gần như tải phẳng | Giảm bảo trì node nhưng không chắc rẻ hơn node pool được lấp đầy | Phí pod liên tục, requests cao, sidecar overhead |
| CronJob tổng hợp dữ liệu đêm | Tạo Pod khi chạy, kết thúc thì ngừng compute billing | Job cleanup, retries, quyền OSS/RDS, deadline |
| Queue worker | Scale theo backlog, Pod giải phóng khi queue rỗng | At-least-once, idempotency, acknowledgement |
| CI runner tạm thời | Pod cô lập cho mỗi build/test | Privileged Docker-in-Docker, cache build, registry/network |
| GPU batch/inference | Có thể cấp type GPU cho Pod | SKU theo region, driver, tính tương thích và GPU-hour |
| Stateful database tự quản trị | Không quản node thuận tiện nhưng volume/zone/IO quan trọng | PVC, dữ liệu, failover, storage attach semantics |
| Node monitoring agent/mesh CNI | Khó nếu phụ thuộc host namespaces/DaemonSet | Không phải tất cả DaemonSet/hostPath được hỗ trợ |
| Latency cực thấp, cần kernel tuning | Có thể không phù hợp runtime cô lập | Không truy cập host/kernel tùy ý, phải benchmark |
| Hệ thống nhiều dịch vụ nền 24/7 | O&M giảm nhưng tổng giá/giờ Pod có thể cao | So sánh với ECS packing, savings plans, SLA |

### 5.1. Bộ số liệu tối thiểu trước khi quyết định

Thu thập ít nhất 7–14 ngày metric nếu workload đã có:

- **RPS/QPS**, tỷ lệ lỗi, latency p50/p95/p99, peak theo giờ và ngày.
- CPU/memory **usage, requests, limits** mỗi container; tỷ lệ CPU throttling, OOM.
- Số replicas thực tế, thời gian idle, thời gian Pod ở **Pending**, thời gian ready.
- Dung lượng image, image pull latency, số lần restart/pull và registry.
- Dependency: RDS connections, Redis, OSS QPS, storage throughput, network latency.
- Số Pod tạo/xóa/ngày, Job runtimes, retries, sidecars/init containers.
- Hiện trạng chi phí ECS, ACK management, SLB/ALB, NAT/EIP, NAS/OSS, logging, image registry.

**Tiêu chí ra quyết định phải đo được**: ví dụ “burst từ 5 lên 80 replicas trong khoảng thời gian chấp nhận được, p95 latency dưới SLO, chi phí tháng không vượt budget và không dùng node feature bị cấm”.
## 6. Compute theo Pod: requests/limits, đơn vị cấp phát và hóa đơn

Trong Kubernetes, **requests** là mức tài nguyên scheduler dùng để sắp xếp Pod, còn **limits** giới hạn sử dụng tài nguyên (CPU có thể bị throttle, memory vượt giới hạn có thể bị OOMKilled). Với serverless runtime, chúng còn ảnh hưởng **cấu hình Pod được cấp và mức phí thực trả**.

### 6.1. Một Pod nhiều containers có tài nguyên thế nào?

Giả sử Pod chạy **Spring Boot API** và **sidecar log processor**:

| Container | CPU request/limit | Memory request/limit |
|---|---|---|
| app | 1 vCPU | 2 GiB |
| sidecar | 0,5 vCPU | 1 GiB |
| Tổng chạy đồng thời | 1,5 vCPU | 3 GiB |

Một **ECI instance tương ứng một Pod**, có thể gồm app + sidecar, không phải một instance cho mỗi container. Khi tính cấu hình Pod phải tính **mọi container**; init containers và Pod overhead có quy tắc riêng. Đừng chỉ tính CPU/RAM của app container mà quên sidecar hoặc init step.

ECI hỗ trợ hai cách chọn cấu hình:

1. **Theo vCPU và memory:** khai báo qua resources hoặc annotation. Nếu kích cỡ không được hỗ trợ, hệ thống có thể **làm tròn lên**. Ví dụ theo tài liệu ECI trong region phù hợp, yêu cầu 7 vCPU/13 GiB có thể trở thành 8 vCPU/14 GiB; hóa đơn theo cấu hình cấp.
2. **Theo ECS instance type:** chọn SKU cụ thể nếu cần GPU/local disk, với đơn giá tương ứng type được cấp.

Do đó không kết luận Pod 1,5 vCPU/3 GiB sẽ được tính chính xác ở mức này. Kiểm tra danh sách spec hợp lệ, cách tính tài nguyên của init containers và **spec thực tế**.

### 6.2. ECI không tính phí theo CPU usage trung bình

**ECI được tính phí theo vCPU/GiB đã cấp hoặc instance type, và thời gian được tính phí**, không theo CPU thực tế chỉ dùng 10% hay 90%. Theo tài liệu billing 2026, thời gian tính phí tính theo giây, đối soát theo giờ, bắt đầu từ lúc runtime bắt đầu tải image ở trạng thái **Pending** và dừng theo vòng đời ECI khi thực thi kết thúc.

Hệ quả:

- Cấp 4 vCPU nhưng Pod trung bình chỉ dùng 0,3 vCPU là lý do nên **right-size**, không phải mức tiết kiệm tự động.
- Image lớn, registry chậm và thời gian image pull lâu có thể tăng chi phí startup.
- Job hoàn tất có thể ngừng compute billing, nhưng **NAT, EIP, disk, cache, SLS, NAS hoặc ALB** vẫn có phí riêng.
- Deployment hai replicas hoạt động 24/7 có **hai Pod chạy và phát sinh phí liên tục**; “compute theo Pod” không tự động có nghĩa scale-to-zero.

### 6.3. ECI annotation và cách xác minh spec

Trong ACK Pro có virtual node, Pod template có thể chứa:

~~~yaml
metadata:
  labels:
    alibabacloud.com/eci: "true"
  annotations:
    k8s.aliyun.com/eci-use-specs: "2-4Gi"
~~~

Label **alibabacloud.com/eci: "true"** chọn ECI trong **ACK Managed hỗn hợp**. Trong ACK Serverless cũ, workload mặc định dùng ECI, không phải cài thêm virtual node giống cluster ACK Pro. Annotation **k8s.aliyun.com/eci-use-specs** cho phép chỉ định spec, có thể liệt kê tối đa năm spec theo thứ tự thử đã tài liệu hóa.

Sau khi tạo Pod, kiểm tra spec thực cấp:

~~~bash
kubectl -n shop-lab get pods -o wide
kubectl -n shop-lab get pod <POD_NAME> -o yaml
~~~

Tìm annotation **k8s.aliyun.com/eci-instance-spec** và ECI instance ID trong Pod metadata. Spec được cấp thực tế mới là cơ sở kiểm tra billing, không chỉ là yêu cầu ban đầu.

### 6.4. ACS compute class và QoS

**ACS (Container Compute Service)** có các nhóm compute như **general-purpose**, **performance-enhanced** và **GPU** theo region/khả năng hỗ trợ, cùng QoS **default** và **best-effort**. Theo tài liệu ACS Pod, phí tính từ tổng **CPU/memory limits** của các containers rồi làm tròn lên spec được hỗ trợ. Một số giao diện/controller có thể điều chỉnh requests bằng limits; không dùng công thức ECI thay cho ACS.

Ví dụ labels:

~~~yaml
metadata:
  labels:
    alibabacloud.com/acs: "true"
    alibabacloud.com/compute-class: "general-purpose"
    alibabacloud.com/compute-qos: "default"
~~~

Khi schedule ACS trên **ACK Pro virtual node**, nhãn **alibabacloud.com/acs: "true"** là lựa chọn compute. Trong **ACS cluster thuần**, ACS là nguồn compute mặc định; sử dụng class/QoS phù hợp theo tài liệu cluster.

- **Default QoS** phù hợp service cần độ ổn định hơn, nhưng không thay SLA ứng dụng.
- **Best-effort QoS** phù hợp batch có thể retry, cần hiểu điều kiện eviction/preemption.
- **GPU ACS** có thể yêu cầu quyền dùng thử/enablement riêng; kiểm tra quota/region và ngày triển khai.

**Không nhầm ACS Compute QoS với Kubernetes QoS class Guaranteed/Burstable/BestEffort** (cơ chế native theo requests/limits).

### 6.5. Bảng kiểm sizing

| Dấu hiệu | Rủi ro | Cách sửa |
|---|---|---|
| Memory limit thấp | OOMKilled, restart loop | Đo peak RSS/JVM heap/off-heap và tăng phù hợp |
| CPU request cao | Phí cao dù Pod idle | Right-size dựa trên p95 và load test |
| CPU limit quá thấp | Throttling, latency tăng | Đo throttled time và điều chỉnh |
| ECI spec không hợp lệ | Round-up hoặc Pending | Đọc danh sách spec/actual instance spec |
| Init container lớn | Effective Pod resources tăng | Tối ưu init, tách thành Job |
| Sidecar luôn chạy | Tăng phí và phức tạp lifecycle | Chỉ dùng nếu cần, hoặc managed logging |
| GPU không khớp SKU | Không cấp Pod hoặc lãng phí GPU | Chọn type hợp lệ và đo VRAM/throughput |
| Không có quota/budget | HPA tăng Pod vượt dự toán | Namespace ResourceQuota, max replicas, alerts |

## 7. Placement trong cluster hỗn hợp: ECS node hay virtual node?

Cluster ACK Pro có ECS node pools và virtual node phải xác định **workload nào dùng compute truyền thống, workload nào dùng serverless**. Không phải chỉ là một bài toán cân bằng CPU ngẫu nhiên giữa các node.

### 7.1. Chọn trực tiếp bằng labels

- Gắn **alibabacloud.com/eci: "true"** trong Pod template nếu muốn chạy trên ECI.
- Gắn **alibabacloud.com/acs: "true"** và compute-class/QoS nếu cluster được bật ACS qua virtual node.
- Có thể dùng namespace labels, **eci-profile** hoặc scheduler được ACK hỗ trợ để quản lý tập trung.

Theo tài liệu ACK, label ECI trực tiếp có ưu tiên cao, trong một số cấu hình có thể **ghi đè ý định native nodeSelector/affinity/topology spread**. Vì vậy phải kiểm tra node thật sự sau khi deploy thay vì chỉ dựa vào manifest.

### 7.2. eci-profile ở cấp platform

**eci-profile** là ConfigMap trong **kube-system**, được ACK virtual node dùng để chọn Pod theo namespace/labels và thêm annotation về spec, image cache, network hoặc các chức năng ECI. Quy tắc mới ảnh hưởng **Pod mới**; Pod đã chạy thường cần rollout/recreate để nhận thay đổi.

Chỉ platform admin nên quản lý eci-profile bằng change review. **Không áp một ConfigMap mẫu chưa kiểm thử lên kube-system production** vì có thể làm thay đổi placement của nhiều ứng dụng.

### 7.3. Chiến lược ECS-first, ECI-burst

Một mô hình ví dụ:

- ECS pool cung cấp 4 Pods shop-api ổn định ở giờ thấp điểm.
- Khi tải tăng, HPA cần 16 Pods; cơ chế scheduling hỗn hợp được cấu hình để có thể tạo **12 Pods dư trên ECI**.
- Khi tải giảm, HPA giảm replicas theo stabilization policy và Pod ECI dư được release.

Điều kiện thành công: đủ **ALB healthy targets, network IP ở vSwitch, quota ECI/ACS, RDS connection capacity**, image pull và HPA metrics. Muốn ECS-first fallback đúng, sử dụng solution scheduling chính thức của **ACK Pro**; nếu gắn ECI label cứng trên mọi Pod thì chúng **luôn chọn ECI**, không phải chỉ burst khi ECS đầy.
## 8. Mẫu Deployment ECI trong ACK Managed Pro

**Giả định:** ACK Managed Pro đã cài **ACK Virtual Node**, dịch vụ ECI được kích hoạt, namespace **shop-lab** tồn tại, vSwitch/Security Group đã cấu hình, registry ACR có image và quyền pull thích hợp.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api-eci
  namespace: shop-lab
  labels:
    app: shop-api-eci
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: shop-api-eci
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: shop-api-eci
        alibabacloud.com/eci: "true"
      annotations:
        k8s.aliyun.com/eci-use-specs: "2-4Gi"
    spec:
      # Xóa khối này nếu dùng credential helper với cách cấu hình khác.
      imagePullSecrets:
        - name: acr-pull
      containers:
        - name: shop-api
          # Thay bằng registry/image thật trước khi apply.
          image: REGISTRY_HOST/shop/shop-api:lab-001
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "2"
              memory: "4Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
~~~

Manifest này **chỉ là ví dụ để thiết kế**, không deploy ngay nếu chưa thay **REGISTRY_HOST**, image, credentials, app probes, quota hoặc instance specs. Trong sản phẩm thật, pin image bằng **digest** sau khi CI kiểm tra artifact; nếu dùng **aliyun-acr-credential-helper**, tuân thủ yêu cầu addon thay vì tự đặt Secret trái hướng dẫn.

Với Spring Boot, cần kiểm tra JVM heap/off-heap, Metaspace, stack threads, TLS, sidecar memory và overhead. Có thể cần **startupProbe** để liveness không giết Pod trước khi ứng dụng khởi động xong.

### 8.1. Triển khai và xác minh

~~~bash
# Chỉ tạo namespace trong cluster lab được giao.
kubectl create namespace shop-lab

# Đã chuẩn bị registry credentials và network phù hợp.
kubectl apply -f shop-api-eci.yaml

kubectl -n shop-lab rollout status deployment/shop-api-eci --timeout=300s
kubectl -n shop-lab get pods -l app=shop-api-eci -o wide
kubectl -n shop-lab describe pod <POD_NAME>
kubectl -n shop-lab get pod <POD_NAME> -o yaml
~~~

Xác minh **NODE** là virtual node mong muốn; metadata có **eci-instance-spec** và ECI instance ID; Pod **Ready=True**, app thực sự kết nối được RDS/OSS, không có lỗi ImagePullBackOff hoặc quota. Nếu Pod Pending, đọc **Events** trước khi thử thay tất cả resources hoặc IAM.

## 9. Mẫu Deployment ACS Pod trong ACK Pro

Khi ACK Pro và addon đã hỗ trợ **ACS compute**, Pod có thể chọn ACS runtime:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker-acs
  namespace: shop-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: report-worker-acs
  template:
    metadata:
      labels:
        app: report-worker-acs
        alibabacloud.com/acs: "true"
        alibabacloud.com/compute-class: "general-purpose"
        alibabacloud.com/compute-qos: "default"
    spec:
      containers:
        - name: worker
          image: REGISTRY_HOST/shop/report-worker:lab-001
          imagePullPolicy: IfNotPresent
          resources:
            requests:
              cpu: "1"
              memory: "2Gi"
            limits:
              cpu: "1"
              memory: "2Gi"
~~~

Trong **ACS cluster thuần**, không cần gắn nhãn chuyển Pod sang ACS vì đó là nguồn compute mặc định; cách gắn compute-class/QoS phải theo tài liệu đúng loại cluster. Không giả định Pod ACS được billed theo ECI đơn giá hoặc theo usage. Với ACS, tổng limits và quy tắc làm tròn cấu hình là yếu tố quan trọng.

### 9.1. Phân biệt request của Pod và resource được tính phí

Trước khi quyết định chi phí, đối chiếu:

1. **Resource requests/limits trong Pod manifest**.
2. **Spec và compute class thực được cấp** trong metadata/API của sản phẩm.
3. **Số giây billed** từ record của ECI/ACS; không dùng chỉ timestamp của ứng dụng.
4. **Tỷ lệ retry và thời gian pull image** nếu job ngắn.
5. **Phí ancillary resources** như NAT, ALB, data transfer, snapshot và log.

Một Pod có memory limit 4Gi nhưng app chỉ dùng 300Mi vẫn có thể bị tính theo tài nguyên 4Gi; đổi cấu hình theo performance profile thật để tránh overprovisioning.

## 10. HPA, CronHPA, VPA và hành vi scale-to-zero

### 10.1. HPA điều chỉnh số replicas

Ví dụ HPA cho **shop-api-eci**:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: shop-api-eci-hpa
  namespace: shop-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: shop-api-eci
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
    scaleUp:
      stabilizationWindowSeconds: 30
~~~

HPA đòi hỏi **metrics pipeline hoạt động**, CPU utilization được tính theo CPU request; đặt request sai có thể khiến HPA tăng/giảm bất ổn. Với Java API, CPU thấp nhưng request queue latency cao có thể cần custom metrics **RPS/QPS, p95 response latency hoặc queue depth** thay vì chỉ CPU.

### 10.2. Khi nào dùng công cụ nào?

| Công cụ | Thay đổi | Ví dụ |
|---|---|---|
| HPA | Số lượng replicas | Từ 2 lên 20 Pods khi tải tăng |
| CronHPA | Replicas theo giờ/lịch | Tăng sớm trước giờ flash sale |
| VPA | Đề xuất/đổi requests và limits mỗi Pod | Điều chỉnh app từ 2Gi lên 3Gi memory |
| Knative/KEDA khi hỗ trợ | Autoscale theo request/event, có thể về 0 | Worker queue chỉ chạy khi có message |
| CronJob | Tạo các Job theo lịch | Đối soát đơn hàng 01:00 hàng ngày |
| Node autoscaler | Số ECS worker nodes trong ACK node pool | Thêm VM khi Pods không xếp được |
| ECI/ACS virtual node | Cấp Pod compute on-demand | Thực thi burst mà không thêm VM trước |

VPA có thể gây **Pod recreate** khi thay resources; không nên cho VPA và HPA cùng điều chỉnh CPU/memory mà chưa giải quyết xung đột policy. **HPA mặc định không đưa một Deployment đang phục vụ từ một replica về zero**; muốn scale-to-zero cần controller có hỗ trợ và thay đổi ứng dụng để xử lý cold start.

### 10.3. CronJob: runtime có thể giải phóng sau khi hoàn tất

Ví dụ CronJob minh họa cho báo cáo:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-report
  namespace: shop-lab
spec:
  schedule: "0 1 * * *"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      ttlSecondsAfterFinished: 86400
      activeDeadlineSeconds: 3600
      template:
        metadata:
          labels:
            app: report-job
            alibabacloud.com/eci: "true"
          annotations:
            k8s.aliyun.com/eci-use-specs: "1-2Gi"
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: REGISTRY_HOST/shop/daily-report:lab-001
              args: ["--report-date", "previous-day"]
              resources:
                requests:
                  cpu: "1"
                  memory: "2Gi"
                limits:
                  cpu: "1"
                  memory: "2Gi"
~~~

Trong **ACK Serverless cluster cũ** không cần label ECI như ACK Pro; trong **ACS cluster** dùng compute class/QoS và cấu hình đặc thù của ACS. Cần chú ý **timezone của cluster/CronJob**, deadline, retry và dữ liệu báo cáo. Một Job báo Succeeded chưa chứng minh kết quả đã đủ hoặc được commit: dùng **OSS object, DB transaction hoặc manifest** để xác minh và idempotency.

Nếu worker chạy bằng ECI, khi Job kết thúc compute thường ngừng bị tính phí theo vòng đời ECI; nhưng **Job object** có thể vẫn còn cho tới khi TTL cleanup và các resource phụ trợ/đầu ra OSS vẫn còn tính phí. Đừng coi “delete Job” là cách xóa dữ liệu nghiệp vụ.
## 11. Mạng cho Pod serverless: VPC, vSwitch, Security Group và Ingress

Không quản lý node không có nghĩa Pod đứng ngoài VPC. ECI/ACS runtime phải kết nối với **ACR để kéo image**, với **RDS/Redis/OSS** theo đường được phép, và nhận traffic từ Service/Ingress. Đây thường là lớp làm deployment Pending hoặc application không Ready khi chuyển từ ECS sang compute theo Pod.

### 11.1. Mô hình mạng

~~~mermaid
flowchart LR
    B["Browser"] --> ALB["Public ALB\nIngress / HTTPS"]
    ALB --> SVC["Kubernetes Service"]
    SVC --> P1["Pod ECI / ACS\nIP từ vSwitch"]
    SVC --> P2["Pod ECI / ACS\nAZ khác"]
    P1 --> RDS["RDS private"]
    P2 --> RDS
    P1 --> OSS["OSS endpoint phù hợp"]
    P2 --> OSS
    P1 --> ACR["ACR private registry"]
    P2 --> ACR
    P1 -. "Outbound nếu cần" .-> NAT["NAT Gateway / EIP"]
~~~

Kiểm tra từng chiều kết nối:

| Kết nối | Cần gì? | Dấu hiệu lỗi |
|---|---|---|
| Pod → ACR private | VPC endpoint/DNS, quyền pull, Security Group/route | ErrImagePull, timeout, unauthorized |
| Pod → public image/Internet | NAT Gateway/EIP hoặc network phù hợp | Image pull timeout, DNS/connect lỗi |
| Pod → RDS/Redis | VPC route, SG/whitelist, DNS và credentials | Readiness fail, connection timeout |
| Pod → OSS | Endpoint, RAM role/STS, network | 403 AccessDenied hoặc timeout |
| Client → application | Ingress, ALB, Service, targets, TLS | 502/503 hoặc không route |
| Pod → SLS/metrics | Addon/service endpoints và quyền | Thiếu log/metric mặc dù Pod Running |
| ECI/ACS control plane → VPC | vSwitch còn IP, quota và policy | Pod Pending hoặc cấp instance thất bại |

**Không đặt public IP cho mỗi Pod** chỉ để tải image hoặc kết nối RDS. Với ACR private, ưu tiên endpoint truy cập nội bộ; với Internet outbound, dùng NAT theo yêu cầu và kiểm soát egress. Khi backend RDS áp dụng whitelist, kiểm tra **địa chỉ nguồn thực và Security Group** của serverless Pods thay vì giả định chúng dùng cùng IP với ECS node cũ.

### 11.2. VSwitch và đa vùng khả dụng

Khi cấu hình ECI profile hoặc cluster, có thể chọn vSwitches thuộc nhiều **Availability Zones** trong cùng region để tăng lựa chọn capacity và tính sẵn sàng. Nhưng:

- Mỗi Pod dùng IP/network resources; **hết IP trong vSwitch** khiến tạo Pod mới thất bại dù quota CPU còn.
- Mọi zone không nhất thiết cung cấp mọi ECI type hoặc ACS class.
- Data disk có ràng buộc zone và attach; không dùng PVC vốn gắn tại zone A như một shared disk ở zone B mà không kiểm tra.
- RDS, NAS, ALB/Ingress và policy cần cho phép kết nối từ các zone được chọn.
- Một Deployment replicas=2 không đảm bảo hai Pod ở hai zone khác nhau nếu không có placement/rules phù hợp và được serverless scheduler hỗ trợ.

Khi thiết kế đa zone, kiểm chứng **thực tế** bằng Pod metadata, zone labels/tài nguyên được cấp và fault-injection an toàn, không coi cấu hình nhiều vSwitch là HA tự động cho mọi thành phần.

### 11.3. Service và Ingress

Trong ACK Serverless, **Service ClusterIP** được hỗ trợ theo khả năng cụ thể. Với ứng dụng HTTP, thường dùng **Ingress/ALB** hoặc Service type **LoadBalancer** có controller và quyền phù hợp. Các giới hạn quan trọng của ACK Serverless cũ: **NodePort Service và sessionAffinity không được hỗ trợ** theo tài liệu sản phẩm. Không thiết kế một API phụ thuộc NodePort trên Pod serverless.

Nếu ứng dụng cần sticky sessions, nên đưa trạng thái sang Redis/session store và dùng cookie/token được thiết kế an toàn thay vì mặc định có thể bật sessionAffinity như trên node ECS. Với ALB, cân nhắc health checks, connection draining và tốc độ thêm/bớt targets khi HPA thay replicas.

## 12. Storage: Pod kết thúc không được làm mất dữ liệu quan trọng

**Filesystem layer của container và emptyDir mang tính tạm thời.** Khi ECI Pod/instance kết thúc, dữ liệu chưa ghi ra storage bền vững có thể biến mất. Với batch, mất node giữa công việc có thể khiến checkpoint/output đang nằm trong container mất hết.

| Storage | Dùng cho | Lưu ý |
|---|---|---|
| Container writable layer / emptyDir | File tạm, cache trong phiên chạy | Không phải backup; mất khi Pod bị xóa |
| Cloud disk PV/PVC | Block storage, dữ liệu cần IOPS thấp latency | Attach, zone, access mode, CSI và vòng đời disk |
| NAS | Nhiều Pods chia sẻ dữ liệu, file cần tồn tại lâu | NFS, mount permissions, capacity và chi phí |
| OSS | Input/output batch, ảnh, log, artifact bền vững | Object semantics; không thay POSIX filesystem trực tiếp |
| RDS/Redis | Transactional state, session, metadata | Quyền, connection limit, consistency và backup |
| Managed SLS | Log và tìm kiếm theo request/Pod | Chính sách retention và phát sinh phí |

### 12.1. CSI hỗ trợ theo loại storage

Tài liệu ACK Serverless CSI liệt kê:

- **Cloud disk**: static và dynamic provisioning được hỗ trợ trong điều kiện plugin/cluster.
- **NAS**: static/dynamic theo khả năng CSI và cấu hình được hỗ trợ.
- **OSS**: thường **static PV/PVC**, không hỗ trợ dynamic provisioning như disk trong tài liệu ACK Serverless.
- Dynamic disk cần **CSI provisioner** phù hợp; không mặc định cluster nào cũng được cài đầy đủ mọi component.

**OSS mount qua ossfs/FUSE không có semantics giống một POSIX filesystem đầy đủ.** Với dữ liệu cần random writes, mmap phức tạp hoặc database, phải chọn block disk/NAS hoặc dịch vụ database chuyên dụng; nếu chỉ lưu output object, dùng SDK PUT/GET OSS trực tiếp có thể đơn giản và đáng tin hơn mount.

### 12.2. StatefulSet có chạy trên ECI/ACS không?

ECI hỗ trợ các loại controller Kubernetes phổ biến, trong đó có **StatefulSet** theo tài liệu tích hợp, nhưng chạy được API controller **không đủ để khẳng định hệ thống stateful production phù hợp**. Cần kiểm tra:

- PVC/StorageClass và loại disk/zone có thể gắn qua quá trình recreate Pod.
- Multi-AZ failover, quyền mount và thời gian attach/detach.
- Pod identity, service discovery và các thành phần cần local disks.
- Yêu cầu IOPS, WAL/fsync/consistency, backup/restore.
- Stateful application có chấp nhận Pod bị preempt, restart hoặc chuyển zone không?

Với database nghiệp vụ thông thường, cân nhắc **ApsaraDB RDS** hoặc giải pháp quản lý thay vì tự chạy database trên ephemeral serverless Pods khi chưa có yêu cầu đặc biệt.

## 13. Giới hạn Kubernetes cần kiểm tra trước khi chuyển workload

ACK Serverless được giới thiệu là tương thích Kubernetes, nhưng tính năng cần truy cập sâu vào host có thể không được hỗ trợ:

| Tính năng/yêu cầu | ACK Serverless dựa ECI | Hướng xử lý |
|---|---|---|
| **DaemonSet** | Không hỗ trợ theo tài liệu ACK Serverless | Dùng sidecar/logging managed hoặc giữ ECS node |
| **hostPath** | Không cho khai báo | Dùng PVC/NAS/OSS, không phụ thuộc host filesystem |
| **hostNetwork** | Không hỗ trợ | Dùng Pod networking và Service |
| **privileged containers** | Không hỗ trợ mặc định; có thử nghiệm có điều kiện | Bỏ quyền đặc biệt, cấu hình capabilities hợp lệ |
| **NodePort Service** | Không hỗ trợ | LoadBalancer/Ingress/ALB |
| **sessionAffinity** | Không hỗ trợ | External session store, ứng dụng stateless |
| **SSH/agent vào host** | Không có quyền như ECS node | Kubectl, logs, managed telemetry |
| **Tùy chỉnh CNI, kernel module** | Hạn chế mạnh theo runtime managed | Giữ workload trên ECS nodes |
| **GPU/local disk/Arm** | Cần instance type/feature phù hợp, không phải mọi region | Chọn spec được hỗ trợ và benchmark |
| **Dynamic OSS PVC** | Không như disk/NAS trong ACK Serverless CSI | Static PV hoặc OSS SDK |
| **Image pull private ACR** | Cần quyền/credential helper và network | Giữ private repo, kiểm tra từ runtime |

**Phân biệt giới hạn theo sản phẩm:** bảng chỉ phản ánh các hạn chế được nêu cho **ACK Serverless/ECI**; **ACS cluster** có capability matrix riêng và có thể khác theo phiên bản/compute class. Không kết luận ACS không hỗ trợ một tính năng chỉ vì ACK Serverless cũ không hỗ trợ. Nhưng trước migration luôn kiểm tra thật những workload dùng privileged, hostPath, DaemonSet, storage plugins và ingress controllers.

### 13.1. PDB, rollout và Pod readiness

Một Deployment có replicas=3 và readinessProbe phù hợp giúp controller tránh đưa request tới Pod chưa sẵn sàng; nhưng không bảo đảm zero downtime khi quota ECI/ACS hết hoặc image không pull được.

- **RollingUpdate maxSurge/maxUnavailable** quyết định mức độ nhân bản khi đổi image.
- **PodDisruptionBudget** bảo vệ trước một số voluntary disruptions, không ngăn mọi pod loss/preemption hoặc lỗi runtime.
- **readinessProbe** cần kiểm tra khả năng nhận request thật; không chỉ TCP port open.
- **livenessProbe** không nên kiểm tra dependency ngắn hạn khiến mọi Pod tự restart đồng loạt.
- **terminationGracePeriodSeconds** và graceful shutdown cần phù hợp connection draining của ALB và thời gian xử lý request.

Trong ACK Serverless, Pod mới có thể cần startup do image pull và provisioning, do đó maxUnavailable=0 có thể giúp giảm gián đoạn nhưng cần **đủ quota và ngân sách cho maxSurge**.

## 14. Tốc độ tạo Pod: vì sao “scale trong vài giây” không phải SLO mặc định?

Thời gian một Pod serverless sẵn sàng phục vụ gồm nhiều bước:

\[
T_{\mathrm{ready}} =
T_{\mathrm{schedule}} +
T_{\mathrm{provision}} +
T_{\mathrm{image}} +
T_{\mathrm{init}} +
T_{\mathrm{application}} +
T_{\mathrm{probe}}
\]

- **Schedule:** Kubernetes quyết định placement và cấp tài nguyên.
- **Provision:** ECI/ACS chuẩn bị sandbox, network/IP, volume.
- **Image:** kéo OCI layers hoặc gắn ImageCache.
- **Init:** init containers/bootstrap và secrets.
- **Application:** start JVM, load config, RDS connections, warm cache.
- **Probe:** readiness check nhận thành công và Service/ALB cập nhật targets.

Dịch vụ có thể cấp nhiều Pods nhanh, nhưng **image 2 GiB trên ACR chậm hoặc JVM cần 90 giây warm-up** thì request mới vẫn phải đợi. SLO phải đo **Pod creation → Ready → serving traffic**, không chỉ từ tạo API đến Pending/Running.

### 14.1. ImageCache của ECI

**ImageCache** lưu sẵn OCI image layers trong snapshot dùng lại khi tạo ECI Pod. Theo tài liệu 2026:

- Tự động match/create image cache được hỗ trợ; có thể dùng annotation phù hợp.
- Có thể tạo ImageCache thủ công và pin theo ID khi cần cải thiện warm start của nhiều Pods.
- Annotation chỉ tác động tới **Pod được tạo mới**; sửa trên Pod hiện tại không làm tải image lại.
- ImageCache tạo thủ công có thể có **phí tạo snapshot/temp resource và lưu giữ**, tự động tạo có chính sách phí khác.
- **ImageCache không làm ứng dụng Java warm-up nhanh hơn** nếu phần chậm nằm ở JVM hoặc DB.

Ví dụ annotation tùy tính năng đã được bật:

~~~yaml
metadata:
  annotations:
    k8s.aliyun.com/eci-auto-imc: "true"
~~~

Kiểm tra addon/CRD, trạng thái cache, chính sách chi phí và khả năng ACR authorization trước khi kích hoạt ở production. Không tạo hàng nghìn image caches lớn mà không có retention plan.

### 14.2. Startup benchmarking

Để đánh giá serverless, đo trên **Pod mới không có cache** và **Pod có image cache**:

| Giai đoạn | Dấu mốc |
|---|---|
| Submit deployment/scale | Timestamp request |
| Scheduled | PodScheduled condition |
| Image pull started/completed | Kubernetes Events/container runtime |
| Containers started | ContainerStarted |
| Ready | Readiness condition |
| ALB target healthy | LB health status |
| Client request thành công | End-to-end HTTP smoke test |

Lặp ở giờ thường và đỉnh tải; so sánh p50/p95, số Pods tạo đồng thời, network/ACR limits và khả năng multi-zone. Không dùng một kết quả lab để khẳng định mọi peak đều scale trong số giây giống nhau.

## 15. An toàn, quyền và phân tách trách nhiệm

Serverless giảm việc patch host OS nhưng không loại bỏ trách nhiệm ứng dụng, Kubernetes RBAC và quản lý secret.

### 15.1. Bốn lớp IAM và network

1. **Alibaba Cloud RAM/service-linked roles:** ACK/ECI/ACS được cấp quyền cần thiết để tạo compute, sử dụng VPC, pull ACR, truy cập cloud service theo cơ chế được hỗ trợ.
2. **Kubernetes RBAC:** developer/operator được tạo/sửa Pods, Deployments, HPA, ConfigMap/Secret theo namespace.
3. **Workload identity (RAM role for Pod/ServiceAccount):** chỉ cấp GetObject/PutObject hoặc quyền RDS/cloud service đúng workload; ưu tiên cơ chế RRSA/STS khi được hỗ trợ thay vì AccessKey lâu dài.
4. **Network policies/Security Groups:** giới hạn East-West, egress, Pod → RDS/OSS/ACR, bảo đảm service chỉ mở cổng cần thiết.

Một Pod được schedule thành công **không chứng minh** ứng dụng có quyền OSS. Ngược lại, một Pod có RAM role đúng vẫn không thể gọi RDS nếu Security Group hoặc route chặn.

### 15.2. Bảo vệ image và secrets

- Dùng **ACR private repositories**, ký/scan image, ghi digest trong manifest thay vì phụ thuộc latest.
- **imagePullSecrets** chỉ là cơ chế kéo registry; nếu dùng helper phải tuân thủ điều kiện hỗ trợ và cách cấu hình.
- Không nhúng credential vào image layers, Dockerfile, public ConfigMap hoặc biến môi trường trong bài nộp.
- Với Kubernetes Secret, base64 chỉ là encoding, không phải bảo vệ mã hóa; quản lý RBAC, at-rest encryption/KMS nếu được hỗ trợ.
- Không cấp privileged container hoặc hostPath chỉ để cài logging; dùng **SLS/sidecar** theo mô hình serverless.

### 15.3. Quota và chống tăng chi phí ngoài ý muốn

Thiết kế:

- **ResourceQuota/LimitRange** ở namespace để kiểm soát số Pods và tổng CPU/memory.
- **HPA maxReplicas**, CronJob concurrencyPolicy và activeDeadlineSeconds.
- ECI/ACS **account/region quotas**, vSwitch available IPs và instance type stock.
- **Budget alerts**, tag/labels owner/cost-center, billing export per product.
- Đặt cảnh báo khi queue có retry storm hoặc workload tạo Pod mới liên tục mà không hoàn tất.
- Không để job dev dùng imagePullPolicy, retries hoặc vòng lặp CrashLoop tạo ra request/log/chi phí lớn không cần thiết.

Một giới hạn tổng CPU ở Kubernetes chưa tự bảo vệ khỏi **mọi loại chi phí NAT, data transfer, load balancer, image cache và storage**; kiểm soát các resource này bằng quota/alerts riêng.
## 16. Mô hình chi phí: Pod theo giây so với ECS node pool

Việc không phải dự trữ ECS node capacity làm compute theo Pod hấp dẫn với tải dao động, nhưng **trả theo Pod có thể không rẻ với tải nền rất ổn định**. Để đánh giá đúng, cần tách **chi phí compute, control plane, network, storage, registry, log và công vận hành**.

### 16.1. Công thức tham chiếu

Với ECI Pod tính theo vCPU/memory:

\[
C_{\mathrm{ECI\ compute}}
=\sum_i \left(v_i \cdot P_v+m_i \cdot P_m\right)t_i
\]

Trong đó:

- \(v_i\): số vCPU thực được cấp cho Pod i.
- \(m_i\): GiB RAM thực được cấp.
- \(P_v\), \(P_m\): đơn giá theo giây trong vùng và gói thanh toán tương ứng.
- \(t_i\): thời gian Pod i bị tính phí, gồm thời gian trạng thái được tính theo quy tắc ECI.
- Nếu chọn **ECS instance type** cụ thể, thay công thức bằng **đơn giá type × thời gian**, không cộng đơn giá generic lần nữa.

Với ECS node pool:

\[
C_{\mathrm{ECS\ compute}}
=\sum_j P_{\mathrm{node},j}\times T_{\mathrm{billed},j}
\]

Với ACS Pod, cần dùng **đơn giá ACS theo compute class/QoS và cấu hình limits đã làm tròn**. Không thay \(P_v,P_m\) của ECI bằng giá ACS một cách máy móc nếu sản phẩm tính các class và QoS khác nhau.

Tổng chi phí phải cộng những thành phần có thể tồn tại độc lập:

\[
C_{\mathrm{overall}}=C_{\mathrm{compute}}+
C_{\mathrm{cluster}}+
C_{\mathrm{SLB/ALB}}+
C_{\mathrm{NAT/EIP/data}}+
C_{\mathrm{NAS/OSS/disk}}+
C_{\mathrm{SLS/monitoring/cache}}
\]

### 16.2. Ví dụ định lượng (hoàn toàn giả định)

Giả sử app có **20 Pods**, mỗi Pod tương đương 0,5 vCPU/1 GiB, và một pool ECS gồm **4 nodes** đã benchmark có thể phục vụ đủ 20 Pods cùng lúc với overhead Kubernetes. Đặt giá minh họa:

- Một Pod serverless đã chọn: **0,02 USD/giờ**.
- Một ECS node: **0,09 USD/giờ**.
- Một tháng quy ước 30 ngày; **bỏ qua** control plane, storage, network, discounts và vận hành để so riêng compute.

| Kịch bản | Serverless Pod compute | ECS pool giữ 4 nodes | Nhận xét |
|---|---:|---:|---|
| 20 Pods chạy 1 giờ/ngày | 20 × 0,02 × 1 = **0,40 USD/ngày** | 4 × 0,09 × 24 = **8,64 USD/ngày** | Theo Pod có lợi mạnh nếu không cần nền |
| 20 Pods chạy 12 giờ/ngày | **4,80 USD/ngày** | **8,64 USD/ngày** | Theo Pod còn lợi nếu số Pod thật giảm về 0 khi không dùng |
| 20 Pods chạy 24 giờ/ngày | **9,60 USD/ngày** | **8,64 USD/ngày** | ECS có thể rẻ hơn về compute nếu packing đạt |
| 20 Pods chạy 1 giờ/ngày trong 30 ngày | **12,00 USD/tháng** | **259,20 USD/tháng** | Chưa tính hạng mục cloud service khác |
| 20 Pods chạy 24 giờ/ngày trong 30 ngày | **288,00 USD/tháng** | **259,20 USD/tháng** | Phải cộng quản trị node, control plane, chi phí khác |

**Đây là dữ liệu bài tập, không phải bảng giá Alibaba Cloud.** Bảng giả định serverless Pods thực sự kết thúc/được scale về 0 khi không dùng, ECS pool vẫn luôn bật, mọi Pods có cùng cấu hình và không có capacity loss. Nếu cần baseline replicas cả ngày, phí đó vẫn tồn tại; nếu ECS có cluster autoscaler tắt nodes lúc idle, so sánh phải tính lại.

Một điểm hòa vốn trong mô hình giá giả định, khi so theo một giờ có 20 Pods chạy đồng thời:

\[
\text{Mức thời gian Pod hoạt động hòa vốn}
\approx \frac{4\times 0{,}09}{20\times 0{,}02}=90\%
\]

Đây chỉ là break-even **compute cost** theo giả định pack đủ Pods trên 4 ECS nodes, không phải ngưỡng phổ quát.

### 16.3. Giá và billing thực cần xác minh

Theo tài liệu Alibaba Cloud 2026:

- **ECI**: billed per second, thường dựa trên vCPU/RAM đã cấp hoặc ECS instance type; billing settlement theo giờ.
- **ACK Serverless Basic**: có phí từ các cloud services dùng, theo chính sách hiện hành.
- **ACK Serverless Pro**: cluster management fee được mô tả **miễn phí trong public preview** tại thời điểm tài liệu 03/2026; không suy luận nó sẽ miễn phí mãi mãi.
- **ACS**: không có cluster management fee theo giới thiệu sản phẩm hiện hành, Pod compute theo giây và compute class/QoS.
- **ACK Managed Pro**: có phí quản lý cluster và phí ECS nodes/cloud services theo chính sách đang áp dụng.

Mức giá/discount, quota và giới hạn region có thể đổi. Quyết định production cần lấy bảng giá từ **Billing/Cost Center và cấu hình chính xác của account**, không dùng đơn giá từ kịch bản giả định.

### 16.4. Tính cost theo kết quả nghiệp vụ

Trong batch, chỉ tối ưu số giây billed chưa chắc tốt nếu có nhiều lần chạy lại:

\[
C_{\mathrm{per\ success}}=
\frac{C_{\mathrm{compute}}+C_{\mathrm{network/storage}}+C_{\mathrm{retry}}}{N_{\mathrm{jobs\ succeeded\ and\ verified}}}
\]

Ví dụ Job giảm cost/Pod 30% nhưng tăng retry do BestEffort eviction 50% có thể không đạt mục tiêu. Với API, giá trị cần theo dõi là **cost per 1.000 successful requests** dưới yêu cầu latency SLO, không chỉ cost/Pod.

## 17. Monitoring và vận hành Pods serverless

### 17.1. Các chỉ số cần quan sát

| Lớp | Metric/sự kiện | Khi nào có vấn đề? |
|---|---|---|
| Control plane | Pending Pods, scheduler latency, API errors | Pod không được xếp hoặc tạo hàng loạt thất bại |
| ECI/ACS runtime | Allocated specs, instance create/start, quota failures | Thiếu resource, type/region unsupported |
| Lifecycle | Pending→Running→Ready duration, restarts | Startup chậm, readiness fail |
| CPU/memory | usage vs limits, throttle, OOMKilled | Over/under-sizing |
| Autoscaling | HPA desired/current replicas, metrics missing | Không scale theo tải hoặc scale quá mức |
| Network | vSwitch free IP, SG/VPC DNS, EIP/NAT | Pod không có IP hoặc không tới DB/image |
| Registry | ACR pull success, image cache hit/miss | Thời gian startup tăng, ErrImagePull |
| Storage | PVC Pending/attach latency, NAS IOPS | Pod không mount, job mất dữ liệu |
| Business | RPS, p95/p99, queue age, success/failure | SLO và deadline có nguy cơ vi phạm |
| Cost | Pod billed seconds, actual spec, ancillary cloud fees | Chi phí tăng khác dự báo |

Dùng **CloudMonitor, SLS, Managed Service for Prometheus/ARMS** khi cluster/tier hỗ trợ, kết hợp Kubernetes Events và app metrics. Không giả định mọi metric node exporter hoạt động như trên ECS worker node: ECI/ACS là managed runtime, hình thức thu metric khác nhau.

### 17.2. Lệnh đọc trạng thái khi gặp lỗi

~~~bash
# Chỉ đọc, trên đúng cluster và namespace được cấp.
kubectl config current-context
kubectl -n shop-lab get deploy,hpa,job,cronjob,pods -o wide
kubectl -n shop-lab get events --sort-by=.lastTimestamp
kubectl -n shop-lab describe pod <POD_NAME>
kubectl -n shop-lab logs <POD_NAME> -c shop-api --tail=100
kubectl -n shop-lab get pod <POD_NAME> -o yaml
kubectl -n shop-lab describe hpa shop-api-eci-hpa
~~~

Khi Pod đang Pending và chưa có container chạy, **kubectl logs** có thể chưa có gì; sử dụng **Events/describe** và thông tin ECI/ACS instance để tìm nguyên nhân. Một Pod ở trạng thái Running vẫn có thể không Ready; dùng điều kiện readiness, health checks và client smoke test.

### 17.3. Ma trận xử lý sự cố

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Pod Pending, không có instance ECI | Chưa kích hoạt ECI, addon virtual node hoặc quyền RAM | Xác minh cluster type, addon, service activation và role |
| Pod Pending vì capacity | ECI/ACS quota, type không còn hàng, region/zone | Xem Events, spec thực yêu cầu, fallback type/zone được phép |
| Pod Pending do network | vSwitch hết IP, cấu hình subnet/SG/VPC | Kiểm tra available IP, routes và eci-profile |
| ErrImagePull/ImagePullBackOff | ACR hostname, credential, registry ACL, NAT | Kiểm tra exact image ref, IAM, DNS và curl node/endpoint |
| FailedMount/PVC Pending | StorageClass, CSI provisioner, disk zone, NAS permission | Đọc PVC/PV Events và phụ thuộc storage |
| Running nhưng Readiness=False | App chưa ready, DB/OSS unreachable, cấu hình secrets | Kiểm tra probes, app logs, network dependency |
| OOMKilled | Memory limits quá nhỏ hoặc JVM cache/heap lớn | Đo peak, điều chỉnh resource và JVM flags |
| HPA không tăng Pods | Metrics API thiếu, CPU request sai, quota/limit | Describe HPA, metrics, maxReplicas, quota |
| HPA desired tăng nhưng Ready không tăng | Image pull, ECI capacity, warm-up, ALB targets | Đo từng bước tạo Pod; image cache nếu phù hợp |
| Job hoàn thành nhưng output thiếu | Worker ACK sớm, retry race, object chưa commit | Đối chiếu manifest/checksum/idempotency |
| Scale-in làm rơi request | Chưa graceful shutdown/connection drain | Readiness, preStop, termination grace, ALB delay |
| 503 khi flash sale | Không đủ ready replicas hoặc RDS bị bão connection | Giữ baseline, warm-up, limit DB pool, scale có ngưỡng |
| Chi phí cao dù tải thấp | Requests/limits quá cao, minReplicas, sidecars, retries | Right-size, inspect billed specs, giảm số Pod tồn tại |
| Phí vẫn còn khi Pods=0 | NAT/ALB/NAS/SLS/registry/disk/cluster | Đối chiếu hóa đơn từng dịch vụ |
| Lỗi khi gắn daemon agent | Serverless runtime không hỗ trợ DaemonSet/host access | Dùng sidecar/managed logging hoặc chuyển phần đó về ECS |

### 17.4. Điều tra theo thứ tự

1. Xác nhận **cluster type** (ACK Serverless, ACK Pro, ACS), region, namespace và ownership.
2. Kiểm tra **desired spec, labels, annotations, Virtual Node status**.
3. Xem Kubernetes **Events và Pod lifecycle**, đối chiếu ECI/ACS allocated specs, quota và VPC.
4. Kiểm tra **image, credentials, DNS**, rồi **volume mounts**.
5. Kiểm tra **application logs, readiness/liveness, RDS/OSS**.
6. So sánh **request rate, HPA metrics, Healthy backend count**.
7. Xem **billable seconds, Pod size, NAT/ALB/storage** nếu vấn đề là chi phí.
8. Sửa một nguyên nhân, tạo lại Pod nếu cần rồi đo lại; không sửa IAM, resource và network đồng thời nếu chưa biết lỗi thực.

## 18. Runbook vận hành và migration giữa các mô hình

### 18.1. Đánh giá trước migration

Trước khi chuyển một ứng dụng đang chạy trên node ECS sang ACS/ECI:

| Câu hỏi | Bằng chứng cần |
|---|---|
| Có cần hostNetwork, privileged, hostPath hay DaemonSet không? | Pod manifests, DaemonSet inventory, securityContext |
| Storage có giữ dữ liệu ngoài Pod không? | PVC/CSI/NAS/OSS/RDS và restore test |
| Runtime x86/Arm, GPU và image được hỗ trợ? | Image architecture, GPU type, driver |
| Mạng VPC có đủ địa chỉ và quy tắc? | vSwitch IP, SG, NAT, ACR/RDS connectivity |
| Pod requests/limits đã đo đúng chưa? | p95 usage, OOM, load test |
| Có biết startup latency end-to-end không? | Cold/warm Pod timing |
| Có cơ chế graceful shutdown và idempotency? | Integration tests và runbook |
| IAM/registry credential có theo Pod không? | RAM role, RBAC, ACR pull test |
| Budget, quota, controls được duyệt? | Cost estimate, max replicas, ResourceQuota |
| Khả năng rollback? | Known-good digest, ECS node capacity, DB migration |

### 18.2. Ba chiến lược chuyển đổi

**A. Đang có ACK Serverless cluster cũ:** tiếp tục vận hành theo hợp đồng/giới hạn, cập nhật Kubernetes components theo hướng dẫn và đánh giá lộ trình **ACS cluster** khi cần khả năng mới. Không xóa cluster cũ trước khi đã di chuyển storage, ingress, secrets, service discovery và workload.

**B. Đang dùng ACK Pro ECS node pool:** cài **ACK Virtual Node**, xác minh network/ECI activation/quota, tạo một workload canary chạy ECI/ACS, so metric và chi phí trước khi chuyển batch/burst lớn hơn. Giữ một baseline ECS ổn định nếu phù hợp.

**C. Tạo cluster serverless mới:** tạo **ACS cluster** với VPC/ACL/observability, triển khai staging, kiểm tra compute class/QoS/limits, ALB/Ingress, CSI, IAM và backup trước production. Chỉ dùng ACK Serverless cũ nếu account đủ điều kiện theo thông báo.

### 18.3. Canary và rollback

~~~mermaid
flowchart TD
    BASE["Baseline ECS/ACK\nđang khỏe"] --> VERIFY["Kiểm tra IAM, image,\nnetwork, storage, cost"]
    VERIFY --> CANARY["Một phần workload lên ECI/ACS"]
    CANARY --> CHECK{"Ready, latency, error,\nchi phí & data đạt?"}
    CHECK -->|Không| ROLL["Đưa traffic về ECS/ACK baseline\nvà điều tra"]
    CHECK -->|Có| GROW["Tăng tỷ lệ serverless có kiểm soát"]
    GROW --> MON["Giám sát ít nhất một chu kỳ đỉnh tải"]
    MON --> DECISION{"Đạt SLO & ngân sách?"}
    DECISION -->|Không| ROLL
    DECISION -->|Có| ACCEPT["Chấp nhận kiến trúc\nvà cập nhật runbook"]
~~~

**Rollback không chỉ là kubectl rollout undo** khi đổi cluster/runtime. Phải có cách đưa traffic về backend cũ, phục hồi endpoint, giữ dữ liệu và trạng thái DB tương thích, image/digest còn pull được. Nếu migration thay storage hoặc schema, lập kế hoạch consistency/dual-write/cutover riêng.

### 18.4. Khi nào nên giữ ECS nodes?

Giữ ECS nodes có thể hợp lý khi:

- Workload ổn định 24/7 và chi phí Pod-based cao hơn sau khi đã tính O&M.
- Cần DaemonSet/privileged/host networking hoặc driver chuyên dụng.
- Có yêu cầu topology, GPU/local disk/instance family mà serverless không hỗ trợ.
- Cần kiểm soát node-level security, custom kernel, device plugins.
- Hệ thống multi-tenant có capacity planning và node packing đã tối ưu.
- Vùng/zone không có đủ ECI/ACS quota hay class phù hợp.

Kết luận chọn lựa không phải “càng nhiều serverless càng tốt”: mục tiêu là **đạt SLO, đúng quyền và rẻ/đơn giản hơn về tổng thể**.
## 19. Ma trận quyết định và tình huống ứng dụng Alibaba Cloud

### 19.1. Ma trận chấm điểm

Một nhóm platform có thể chấm từng phương án theo 5 tiêu chí (thang 1–5, điểm cao là tốt hơn):

| Tiêu chí | Trọng số gợi ý | Cần chứng minh bằng gì? |
|---|---:|---|
| Đáp ứng SLA/SLO và availability | 30% | SLO p95, recovery test, replica placement |
| Total cost | 25% | Giá resource thật, uptime, duty cycle, ancillary fees |
| Khả năng vận hành và chuyển đổi | 20% | Số thành phần cần quản trị, runbook, on-call capacity |
| Phù hợp Kubernetes features và security | 15% | Ma trận workload capability, least privilege, secret management |
| Hiệu năng tạo Pod và elasticity | 10% | Load test cold/warm, quota và scale-out latency |

Ví dụ một phương án serverless có cost score 5 nhưng security/compatibility score 1 do cần hostPath sẽ không đủ điều kiện đi tiếp, dù điểm trung bình có vẻ cao. Nên đặt **hard gates** cho bảo mật, dữ liệu, SLA, region và resource features **trước khi** cộng điểm. Bảng chỉ là công cụ quyết định nội bộ, không phải tiêu chuẩn chính thức của Alibaba Cloud.

### 19.2. Case A — API Spring Boot luôn chạy

**Bối cảnh:** ba microservices Spring Boot vận hành 24/7, peak traffic gấp 2 lần tải trung bình, RDS giữ dữ liệu. Mỗi service có replicas tối thiểu để đạt availability.

Phương án đáng so:

- **ACK Pro + ECS node pools**: tối ưu packing, savings plans và quản trị node có kinh nghiệm.
- **ACS cluster**: giảm O&M, mỗi Pod có size/class phù hợp; kiểm tra giá khi giữ replicas 24/7.
- **ACK Pro + ECI burst**: baseline trên ECS; khi flash sale, tăng ECI Pods với HPA và quota.

Kết quả được chọn dựa trên **p95 latency, scaling readiness, cost/1.000 successful requests và khả năng phục hồi**, không dựa vào số node ít hơn.

### 19.3. Case B — Xử lý ảnh từ OSS theo đợt

**Bối cảnh:** 50.000 ảnh tải vào OSS mỗi đêm, worker chạy khoảng một giờ rồi kết thúc, không cần daemon agent tùy chỉnh.

Cấu hình khả thi:

1. Manifest chứa object keys, version/checksum và job ID.
2. Kubernetes Jobs hoặc hệ thống workflow phân shard.
3. Chạy Pods trên **ECI/ACS**, cấu hình requests/limits sau benchmark.
4. Chỉ ACK task khi output vào OSS được verify; retry/idempotency khi Pod mất.
5. Dùng quota/max parallelism để không tạo quá nhiều Pods gây bão OSS GET/PUT.
6. Khi Job hoàn tất, dừng compute; giữ output và logs đúng retention.

Đây là tình huống **compute theo Pod thường rất hợp lý** do không cần node chạy cả đêm. Nhưng nếu image pull 4 phút và một task chạy 10 giây, startup overhead sẽ lớn; nên **đóng gói shard lớn hơn hoặc dùng image cache**.

### 19.4. Case C — Workload phụ thuộc DaemonSet

**Bối cảnh:** nhóm cần một kernel-level security agent trên mọi worker và lưu file vào hostPath. Trong ACK Serverless ECI, các tính năng này không được hỗ trợ thông thường.

Các hướng:

- Chạy workload trên **ACK Pro/ECS nodes** có đủ khả năng.
- Thay security/telemetry daemon bằng **managed service hoặc sidecar** nếu đáp ứng chính sách.
- Nếu muốn dùng ACS, kiểm tra capability matrix của ACS mới nhất, không suy diễn từ ECI cũ.
- Không tắt agent hoặc cho phép privileged tùy tiện chỉ để giảm chi phí.

### 19.5. Case D — Đa zone và phục hồi khi mất một zone

**Bối cảnh:** ứng dụng cần duy trì tối thiểu hai backend healthy khi một zone mất kết nối.

Đánh giá:

- Có nhiều vSwitch ở các zone khác nhau với **available IP** và ECI/ACS capacity?
- Bộ điều phối có thực sự phân Pod ra nhiều zone theo cơ chế được hỗ trợ?
- ALB/Ingress có health checks và routes tới backend còn sống?
- Storage/data layer có multi-zone khả dụng và nhất quán không?
- HPA có tạo Pod thay thế đủ nhanh sau sự cố?
- Budget có chấp nhận giữ **baseline replicas** và surge capacity?

**Kết luận:** serverless không loại bỏ nhu cầu HA ở tầng database/network. Dùng multi-zone infrastructure và kịch bản diễn tập có số đo để xác nhận RTO/RPO.

## 20. Bài thực hành: đánh giá ECI/ACS Pod trong môi trường lab

**Mục tiêu:** so sánh việc triển khai một ứng dụng mẫu trên node ECS với compute theo Pod, ghi nhận hành vi scheduling, autoscaling, startup, tài nguyên và hóa đơn. Lab này **không bắt buộc tạo ACK Serverless cũ**, do hạn chế tạo cluster mới từ 17/02/2025.

### 20.1. Điều kiện và phương án lab

Chọn một trong hai nhánh có sẵn:

- **Nhánh A — ACK Managed Pro hiện hữu:** platform admin cho phép cài/đã cài **ACK Virtual Node** và ECI (hoặc ACS) compute, có namespace lab và ngân sách.
- **Nhánh B — ACS cluster được phép tạo:** dùng cluster ACS với lớp compute general-purpose và QoS default theo tài liệu; chỉnh labels và manifest phù hợp với loại cluster.
- Nếu chưa có tài khoản/permission/budget, làm **lab thiết kế trên giấy** với YAML và số liệu giả định; **không mua máy hoặc cluster để minh họa**.

Không dùng production account chứa dữ liệu thật. Chỉ thao tác resources thuộc **namespace của bài học** và được người phụ trách cho phép; không sửa eci-profile của toàn cluster nếu không có nhiệm vụ riêng.

### Phần A — Kiểm kê cluster và nền tảng

1. Xác nhận loại cluster, version, region, owner, quyền, budget và thông báo có áp dụng hạn chế tạo ACK Serverless hay không.
2. Kiểm tra compute hiện có: ECS node pools, virtual node addon, ECI/ACS activation, allowed vSwitches, available IPs.
3. Ghi repository ACR đã được cấp và phương pháp pull: imagePullSecrets hoặc credential helper hợp lệ.
4. Kiểm tra network từ Pod tới endpoint ACR/RDS/OSS thử nghiệm, và chính sách Security Group.
5. Tạo namespace lab, đặt ResourceQuota để hạn chế tổng CPU, RAM và Pods.

Ví dụ ResourceQuota **minh họa**, chỉ áp dụng trong lab:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-compute-quota
  namespace: shop-lab
spec:
  hard:
    requests.cpu: "20"
    requests.memory: "40Gi"
    limits.cpu: "20"
    limits.memory: "40Gi"
    pods: "20"
~~~

Trong thực tế, quota của Kubernetes không thay thế **quota ECI/ACS và IP VPC**; chọn mức thấp phù hợp ngân sách. Cần tạo namespace trước rồi mới apply ResourceQuota.

### Phần B — Deploy hai phương án

1. **Baseline ECS:** chạy một Deployment mẫu trên node pool ECS được chỉ định, hai replicas và requests/limits đã đo.
2. **ECI variant:** dùng mẫu mục 8 nếu cluster ACK Pro/ECI hỗ trợ; giữ image, code, resource requests và probes tương đương.
3. **ACS variant:** nếu được cấp ACS runtime, dùng mẫu mục 9 và các class/QoS phù hợp; không so sánh hai mức tài nguyên khác nhau mà gọi là benchmark công bằng.
4. Đọc Pod node, Pod annotations, resource spec thực cấp, thời điểm Pending/Ready.
5. Chạy smoke test HTTP/logic và xác nhận dependency RDS/OSS.

Lệnh kiểm tra chỉ đọc:

~~~bash
kubectl config current-context
kubectl -n shop-lab get pods -o wide
kubectl -n shop-lab describe deploy shop-api-eci
kubectl -n shop-lab get events --sort-by=.lastTimestamp
kubectl -n shop-lab get pod <POD_NAME> -o yaml
~~~

**Bằng chứng:** bản YAML đã che thông tin nhạy cảm, ECI/ACS allocated spec, time-to-ready và danh sách điều kiện Ready/NotReady. Không nộp kubeconfig, RAM AccessKey, registry password hoặc full environment secrets.

### Phần C — Kiểm tra scaling

1. Đặt HPA tối đa một mức nhỏ trong ngân sách (ví dụ **min 2, max 5**).
2. Tạo tải HTTP trong sandbox vào endpoint thử nghiệm; không tấn công domain production.
3. Ghi thời điểm desiredReplicas tăng, Pod mới xuất hiện, Pending→Ready và ALB target healthy.
4. Dừng tải, quan sát HPA giảm Pods theo stabilization window.
5. Xem tổng vCPU/GiB đã cấp của cả Pod base và Pods surge; đối chiếu quota.
6. Nếu HPA không scale, kiểm tra metrics availability và CPU requests trước khi đổi tài nguyên.

**Không sử dụng lệnh stress vô hạn** hoặc tự động tạo vài nghìn Pods. Một phép đo 2→5 Pods đủ để giải thích cơ chế, chưa đủ khẳng định quy mô production.

### Phần D — Chạy batch Job ngắn

1. Dùng một batch Job xử lý vài trăm object giả trong OSS lab hoặc tính toán mô phỏng.
2. Ghi **time-to-ready**, runtime của container và thời điểm Job Succeeded.
3. Xác minh output được lưu ở OSS và có checksum/số lượng đúng.
4. Retry một task trong môi trường kiểm soát để chứng minh idempotency.
5. Xem Pod sau khi hoàn tất và billing period của ECI/ACS (nếu dữ liệu có sẵn).
6. Nếu Có image cache, đo một lần cold và một lần warm; ghi chi phí cache nếu dùng.

### Phần E — Kiểm thử âm tính an toàn

| Tình huống lab | Mong đợi | Bằng chứng |
|---|---|---|
| Image tag sai | ErrImagePull/manifest not found | Pod Events |
| Image private không có quyền | 401/403, ImagePullBackOff | Auth failure, không mở repo public |
| HPA không có metrics | Không scale theo dự kiến | Describe HPA/metrics API |
| Memory limit nhỏ | OOMKilled hoặc app failed | Container status, logs |
| PVC không đúng class/zone | Pending/FailedMount | PVC Events |
| Quota Pods thấp hơn desired | Một số Pods Pending/rejected | ResourceQuota và Event |
| Startup probe sai | Pod Running nhưng NotReady | Readiness/liveness events |

Không thực hiện cố ý lỗi trên shared/production workloads. Sau từng test, **khôi phục cấu hình** và kiểm tra Pod/Service khỏe trước khi tiếp tục.

### Phần F — Cost và cleanup

1. Ghi Pod count, allocated specs, billed seconds và giá thực theo region nếu Console có bill.
2. Ghi riêng phí ACK/ACS/ECI và các hạng mục ALB, NAT/EIP, ACR, OSS, NAS và SLS.
3. Lập bảng cost/1.000 HTTP requests hoặc cost/100 successful batch outputs.
4. Scale Deployment lab về 0, ngừng load test, xóa Job/HPA/Deployment thuộc lab.
5. Gỡ Service/Ingress/ALB chỉ được tạo riêng cho lab; không xóa shared load balancer.
6. Xóa dữ liệu thử nghiệm theo retention, PVC/disk/cache mà lab sở hữu và không còn dùng.
7. Chỉ xóa namespace khi đã chắc chắn không có resources của người khác. Nếu cluster là tài nguyên chung, **không xóa cluster, eci-profile, virtual node hoặc RAM role của tổ chức**.
8. Đối soát hóa đơn khi settlement hoàn tất, ghi những resource vẫn còn tính phí.

**Tiêu chí đạt:** có bảng so sánh ECI/ACS/ECS trên cùng workload và spec, giải thích được vì sao Pod được schedule đúng runtime, đo time-to-ready, quan sát HPA/Job, báo cáo cost model và có cleanup checklist.

## 21. Câu hỏi tự đánh giá

1. ACK Serverless cluster và ACK Managed Pro dùng ECS nodes khác nhau ở trách nhiệm quản trị gì?
2. Từ 17/02/2025, người dùng chưa từng tạo ACK Serverless cluster nên chọn hướng mới nào?
3. ECI instance quan hệ thế nào với một Pod có hai containers?
4. Virtual node là ECS node thật hay lớp tích hợp compute managed vào Kubernetes?
5. HPA điều chỉnh thứ gì? Node autoscaler điều chỉnh thứ gì?
6. Vì sao CPU usage 10% không làm hóa đơn ECI tự giảm xuống 10%?
7. ECI hỗ trợ hai mô hình lựa chọn/billing specification chính nào?
8. Vì sao cần xem annotation **eci-instance-spec** sau khi tạo Pod?
9. ACS tính resource theo khái niệm nào và vì sao phải xem cả limits/QoS?
10. Vì sao gắn label ECI cố định lên mọi Pod không phải ECS-first fallback?
11. Những điều kiện nào có thể làm ECI Pod Pending dù Pod YAML hợp lệ?
12. Pod serverless có thể dùng DaemonSet/hostNetwork/hostPath tương tự ECS node không?
13. Dùng OSS mount có thể thay thế database block storage trong mọi tình huống không?
14. Tại sao nhiều vSwitch không tự đảm bảo Pod replicas ở nhiều zone?
15. ImageCache tối ưu phần nào trong thời gian Pod readiness?
16. Scale-to-zero có tự xảy ra khi dùng HPA standard không?
17. Điều gì xảy ra khi một Job chạy xong nhưng output còn nằm trong emptyDir?
18. Tại sao error 503 có thể xảy ra dù HPA desiredReplicas tăng?
19. Những khoản phí nào vẫn tồn tại khi ECI Pods đã được xóa hết?
20. Khi workload cần DaemonSet/privileged, kiến trúc nào nên được xem xét?
21. Với hệ thống 24/7, tại sao ECS node pool có thể rẻ hơn compute theo Pod?
22. Cần làm gì khi ứng dụng muốn rollback từ ACS/ECI về ECS baseline?

**Gợi ý đáp án:** (1) ECS nodes do đội vận hành sizing/patch/scale, serverless không cần quản node; (2) ACS cluster hoặc ACK Managed Pro kết hợp serverless; (3) một Pod ECI instance có thể chứa nhiều containers; (4) lớp virtual Kubelet/runtime; (5) replicas so với số ECS nodes; (6) billed allocated spec/time; (7) vCPU/memory hoặc instance type; (8) có thể làm tròn hoặc cấp spec khác; (9) ACS compute class/QoS và tổng limits được làm tròn; (10) Pod bị ép lên ECI; (11) quota, IP/vSwitch, unsupported type/region, IAM, network; (12) không trên ACK Serverless ECI theo giới hạn tài liệu; (13) không, object semantics khác block POSIX; (14) còn phụ thuộc scheduler/zone affinity và storage; (15) image pull/layers; (16) không, cần controller được hỗ trợ; (17) dữ liệu mất khi Pod bị xóa; (18) Pod chưa Ready, warm-up, registry hoặc RDS quá tải; (19) NAT, ALB, disk, SLS, OSS, registry; (20) ACK Pro ECS node pool hoặc thay agent phù hợp; (21) packing/savings plans và chạy liên tục; (22) giữ known-good deployment, dữ liệu tương thích, traffic switch và runbook.

## 22. Tài liệu Alibaba Cloud chính thức

Các nguồn dưới đây là tham khảo cho chức năng, giới hạn và giá **theo phiên bản sản phẩm năm 2026**. Nên kiểm tra lại region, account eligibility, supported Kubernetes version, pricing và Console trước khi triển khai production.

- [ACK Serverless overview](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ask-overview): kiến trúc, vai trò ECI, lợi ích và giới hạn Kubernetes.
- [Announcement: ACK Serverless cluster creation for new users](https://www.alibabacloud.com/help/en/ack/product-overview/product-change-announcement-on-deprecation-of-cluster-creation-interface-for-ack-serverless-clusters): hạn chế từ 17/02/2025, ACS/ACK Pro alternatives.
- [Create an ACK Serverless cluster (eligible existing users)](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/create-an-ask-cluster-2): hướng dẫn và điều kiện tạo cluster.
- [Container Compute Service (ACS) overview](https://www.alibabacloud.com/help/en/cs/product-overview/product-introduction): serverless Kubernetes mới, compute classes và QoS.
- [ACS Pod overview](https://www.alibabacloud.com/help/en/cs/user-guide/acs-pod-instance-overview): Pod resources, networking, image pull và storage.
- [ACS billing](https://www.alibabacloud.com/help/en/cs/product-overview/product-billing-rules): limits, làm tròn specs và chi phí theo class.
- [Use ACS compute in ACK Pro](https://www.alibabacloud.com/help/en/cs/user-guide/access-acs-computing-power-in-an-ack-cluster): các nhãn ACS trong ACK.
- [Integrate ACK with ECI](https://www.alibabacloud.com/help/en/eci/user-guide/connection-overview): virtual node và runtime ECI Pod.
- [Schedule Pods on ECI with ACK virtual nodes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/deploy-the-virtual-node-controller-and-use-it-to-create-elastic-container-instance-based-pods): addon, ECI label và xác minh.
- [Configure eci-profile](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-an-eci-profile): scheduling selectors, injected annotations và phạm vi thay đổi.
- [ECI compute specification annotations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-an-eci-pod): eci-use-specs, kiểm tra allocated spec, GPU type.
- [ECI instance billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances): phí theo vCPU/GiB hoặc instance type, thời gian tính phí.
- [ECI billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview): cache, storage và các phụ phí.
- [ACK Serverless cluster billing](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ack-serverless-cluster-billing-instructions): Basic/Pro và các cloud service fees.
- [ACK Serverless CSI overview](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/csi-overview): disk, NAS, OSS PV/PVC và giới hạn dynamic provisioning.
- [ECI volume overview](https://www.alibabacloud.com/help/en/eci/user-guide/overview-of-volumes): ephemeral, disk, NAS và ossfs.
- [Use ECI ImageCache for Pods](https://www.alibabacloud.com/help/en/eci/user-guide/use-imagecache-to-accelerate-the-creation-of-pods-2): tăng tốc image pull bằng cache.
- [ImageCache billing](https://www.alibabacloud.com/help/en/eci/product-overview/image-caches): giá manual/automatic cache.
- [ACK Serverless auto scaling overview](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/auto-scaling-overview): HPA, CronHPA, VPA, AHPA.
- [ACK virtual node scheduling solutions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-and-introduction-of-virtual-node-scheduling-scheme-ack/): ECS-first fallback và nhãn trực tiếp.
- [ACK quotas and limits](https://www.alibabacloud.com/help/en/ack/product-overview/limits): giới hạn cluster, Pod, quota center và quy mô.

**Kết luận:** ACK Serverless và compute theo Pod giúp giảm gánh quản trị node, đặc biệt hữu ích cho batch/burst workloads, nhưng **không phải mặc định rẻ, không có giới hạn hay tương thích mọi tính năng Kubernetes**. Trong thiết kế mới năm 2026, cần xem **ACS cluster** hoặc **ACK Pro kết hợp ECI/ACS virtual node** theo điều kiện sản phẩm. Quyết định đúng phải được chứng minh bằng **khả năng schedule, Pod readiness, độ bền dữ liệu, IAM/VPC, SLO và tổng chi phí thực tế** — không chỉ bằng số lượng node đã loại bỏ.
