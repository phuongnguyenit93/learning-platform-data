# Nhận diện giới hạn quota, hạn mức API và cạn tài nguyên cụm

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **quota** (ngân sách tài nguyên được phép sử dụng), **rate limit/throttling** (giới hạn tốc độ gọi API), **capacity exhaustion** (hết năng lực tài nguyên thực tế) và **scheduling constraint** (không thể đặt workload dù có tài nguyên ở nơi khác).
- Xác định nguồn phát lỗi từ **Kubernetes admission, scheduler, kubelet, CNI, CSI, autoscaler, cloud API, gateway hoặc dịch vụ phụ thuộc**, không kết luận chỉ từ HTTP 403/429/503 hay `Pod Pending`.
- Đọc đúng `ResourceQuota`, `LimitRange`, `requests/limits`, `node allocatable`, `FailedScheduling`, `FailedCreate`, `HPA`, PVC, giới hạn Pod/IP và dấu hiệu cạn CPU, RAM, disk hoặc quota cloud.
- Diễn giải cơ chế **HTTP 429 Too Many Requests**, `Retry-After`, giới hạn theo cửa sổ/concurrency, API Priority and Fairness (APF), retry/backoff/jitter và nguy cơ retry storm.
- Tính headroom, mức quota còn lại, năng lực đáp ứng khi mất node/AZ và rủi ro capacity fragmentation bằng ví dụ có đơn vị rõ.
- Chẩn đoán chuỗi sự cố nhiều lớp như **HPA cần scale → quota chặn Pod → autoscaler thiếu node → cloud API bị throttle → lỗi người dùng tăng**.
- Chọn biện pháp giảm thiểu **ít phá hủy và có guardrail**: giảm tải, ưu tiên luồng nghiệp vụ, dùng backpressure, sửa cấu hình tài nguyên hợp lệ, bổ sung capacity/quota theo thẩm quyền, bảo vệ dữ liệu và kiểm soát retry.
- Tổ chức **Incident Command**, chuyển cấp đúng chuyên môn/thẩm quyền, truyền thông trong khẩn cấp, xác minh phục hồi và làm postmortem không đổ lỗi.
- Viết runbook, chính sách giả lập và kịch bản diễn tập để ngăn tái diễn sự cố giới hạn tài nguyên.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu module là xây dựng năng lực quản lý sự cố từ **phát hiện, phân cấp tác động và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**, kết hợp **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Với sự cố capacity/quota, chỉ số hạ tầng tăng đỏ là tín hiệu cần điều tra; **tác động người dùng và tính đúng của dữ liệu** vẫn quyết định mức độ khẩn cấp.

> **Nguyên tắc:** Có đủ quota **không bảo đảm** còn máy hoặc địa chỉ IP để cấp phát. Có CPU đang sử dụng thấp **không bảo đảm** scheduler đặt thêm Pod được. HTTP 429 **không tự chứng minh** ứng dụng quá tải; nó có thể do cloud API, API server hoặc gateway áp hạn mức. Cần tìm **giới hạn đang ràng buộc** trước khi chọn tăng quota, scale hoặc retry.

## 1. Bốn nhóm giới hạn thường bị nhầm

### 1.1. Quota: quyền được tiêu thụ tài nguyên

**Quota** là hạn mức quản trị áp lên một phạm vi như namespace, tài khoản cloud, project, region hoặc loại tài nguyên. Ví dụ:

- Namespace chỉ được có tổng `requests.cpu` đến một ngưỡng.
- Namespace chỉ được có tối đa một số Pod, PVC hoặc Service loại LoadBalancer.
- Tài khoản cloud có giới hạn vCPU theo loại instance, số LB, địa chỉ public IP hoặc dung lượng lưu trữ.
- Dịch vụ SaaS có quota số object hoặc dung lượng trong một gói.

Nếu vượt quota, thao tác **tạo/tăng tài nguyên** có thể bị từ chối dù node hoặc hệ thống còn dung lượng vật lý. Quota còn lại không có nghĩa nơi được phép đặt workload còn đủ capacity.

### 1.2. Hạn mức API: tốc độ và tính công bằng

**Rate limit** kiểm soát tốc độ, số request đồng thời hoặc lượng truy cập trong cửa sổ thời gian; có thể khác nhau theo tài khoản, API, token, method, vùng hoặc mức ưu tiên.

Ví dụ:

- Một provider giới hạn số lần tạo VM hoặc cập nhật LB mỗi khoảng thời gian.
- Kubernetes API server áp cơ chế kiểm soát tải; APF có thể xếp hàng hoặc từ chối request trong điều kiện nhất định.
- Gateway ứng dụng trả HTTP 429 để bảo vệ backend hoặc thực thi hợp đồng khách hàng.
- Một bên thứ ba giới hạn tổng request/phút và số kết nối song song.

**Retry nhanh hơn không làm tăng hạn mức**, thậm chí có thể kéo dài sự cố và gây thêm bão tải.

### 1.3. Capacity exhaustion: tài nguyên thực không đủ

Đây là tình trạng tài nguyên vật lý hoặc logic **không còn khả năng đáp ứng** ở vị trí cần dùng, ví dụ:

- Node không còn CPU/memory allocatable phù hợp requests.
- RAM thực bị pressure, process bị OOM hoặc Pod bị eviction.
- Node hết ephemeral storage, inode, PID, file descriptors hoặc kết nối.
- Subnet/CNI không còn địa chỉ IP cấp cho Pod.
- Storage backend đạt giới hạn IOPS, throughput, volume attachment hoặc latency.
- AZ/instance family hết capacity dù tài khoản còn quota.
- Database connection pool/queue broker hết năng lực nhận thêm request.

### 1.4. Placement/constraint: còn tài nguyên nhưng không dùng được

Một Pod có thể `Pending` dù tổng cluster còn CPU vì:

- Chỉ còn capacity ở node **không đúng zone**.
- `nodeSelector`, taint/toleration, anti-affinity hoặc topology spread cản việc đặt.
- PersistentVolume có node affinity/zone locality.
- Node còn RAM nhưng CPU từng node bị phân mảnh, không node nào đủ cho một Pod lớn.
- ResourceClass, GPU, architecture hoặc runtime capability đặc thù thiếu.

**Số CPU còn trong toàn cluster không thể tự cộng dồn để tạo một Pod cần CPU liên tục trên một node.**

### 1.5. Bảng phân biệt nhanh

| Loại giới hạn | Dấu hiệu gợi ý | Câu hỏi trọng tâm | Owner thường cần |
| --- | --- | --- | --- |
| **ResourceQuota/admission** | `exceeded quota`, `FailedCreate` | Phạm vi quota, `used`/`hard` và object nào bị từ chối? | Namespace/service owner + Platform |
| **Cloud service quota** | Provider từ chối tạo instance/LB/IP | Hạn mức account/region/family nào đã đạt? | Cloud/Platform + người có thẩm quyền |
| **API throttling** | HTTP 429, `Retry-After`, SDK `Throttling` | Ai phát lỗi, hạn mức theo gì, retry có khuếch đại không? | API owner/Platform/Provider |
| **Scheduler capacity** | `FailedScheduling: Insufficient cpu/memory` | Node nào đủ requests, tài nguyên bị phân mảnh không? | Platform/SRE |
| **Node runtime pressure** | `OOMKilled`, `Evicted`, `DiskPressure` | Usage và node condition đã vượt mức an toàn? | Platform + workload owner |
| **Network/IP** | Pod sandbox/CNI fail, thiếu IP | Pool/subnet/ENI/CNI allocation nào hết? | Network/Platform/Cloud |
| **Storage** | Attach/mount lỗi, I/O latency, PVC Pending | Volume count/zone/IOPS/quota nào ràng buộc? | Storage/DB + Platform |
| **Ràng buộc placement** | Affinity/taint/PVC mismatch | Vì sao capacity hiện có không hợp lệ với Pod? | Platform + service/data owner |

## 2. Bản đồ vòng đời mở rộng tài nguyên

Một yêu cầu tăng năng lực ứng dụng có thể đi qua nhiều hệ thống độc lập. Mỗi hệ thống có giới hạn riêng.

~~~mermaid
flowchart TD
    U["Tải người dùng tăng / SLI suy giảm"] --> H["HPA / service owner yêu cầu tăng replica"]
    H --> R{"Admission và namespace ResourceQuota"}
    R -- "Quota chặn" --> X["FailedCreate / vượt quota"]
    R -- "Được" --> S{"Scheduler tìm node phù hợp?"}
    S -- "Không" --> C["FailedScheduling / Pod Pending"]
    C --> A["Node autoscaler / người vận hành đề nghị node"]
    A --> Q{"Cloud quota + API rate limit + AZ capacity"}
    Q -- "Quota / 429 / hết capacity" --> B["Không tạo được node"]
    Q -- "Thành công" --> N["Node mới / CNI IP / CSI volume"]
    N --> S
    S -- "Có" --> P["Pod chạy và đạt readiness"]
    P --> E["Service / EndpointSlice / LB định tuyến"]
    E --> V["Xác minh user SLI, downstream, dữ liệu"]
    X -. "Cần xử lý đúng giới hạn" .-> R
    B -. "Cần quota, cooldown, capacity alternative" .-> Q
~~~

Sơ đồ là **khái niệm**, không bảo đảm mọi cluster dùng HPA hoặc node autoscaler. Một số cloud controller/API tạo node theo cơ chế khác, và API throttle có thể phát sinh ở **bất kỳ bước điều khiển** nào.

### 2.1. Ba câu hỏi tìm nút nghẽn

1. **Object mong muốn có được phép tạo không?** Nếu không, xem admission/`ResourceQuota`, policy, RBAC, provider quota.
2. **Object được tạo nhưng không thể chạy hay không?** Nếu có, xem scheduler, node capacity, CNI, CSI, image, runtime.
3. **Workload đã chạy nhưng khách hàng vẫn lỗi?** Nếu có, xem readiness, Service/LB, saturation, database/queue và API rate limit trên data plane.

Cần phân biệt **điểm hiện triệu chứng** với **giới hạn đầu tiên đang ngăn tiến trình**. Ví dụ Pod Pending sau quota đã được tăng có thể chuyển sang lỗi thiếu IP; không có nghĩa thay đổi quota sai, mà còn một ràng buộc thứ hai.

## 3. Phân cấp tác động và kích hoạt Incident Command

Một quota sắp đạt ngưỡng trong staging có thể là ticket capacity planning. Một quota cloud chặn scale khi Checkout API đang mất giao dịch production có thể cần Sev1 theo ma trận severity đã duyệt.

### 3.1. Xác định tác động thay vì chỉ nhìn phần trăm quota

- Luồng khách hàng nào bị ảnh hưởng: đăng nhập, thanh toán, xử lý queue, ghi dữ liệu?
- SLI về success rate, latency và correctness có suy giảm không?
- Có khả năng request bị **throttle có chủ đích** để bảo vệ dịch vụ hay thực sự mất giao dịch?
- Thời gian còn lại trước khi cạn hoàn toàn capacity là bao nhiêu theo xu hướng có căn cứ?
- Cluster có giữ **N-1 redundancy** hoặc khả năng chịu lỗi AZ tiếp theo không?
- Workload stateful có nguy cơ **mất quorum, không ghi được hoặc duplicate transaction**?
- API throttling có chặn **khôi phục khẩn cấp**, tạo tài nguyên, cập nhật LB hoặc quan sát không?
- Nếu không hành động ngay, ảnh hưởng có tăng nhanh hơn thời gian xử lý thông thường không?

### 3.2. Mức phản ứng minh họa

| Tình trạng | Hướng phản ứng theo policy | Lưu ý |
| --- | --- | --- |
| Namespace đạt 80% quota nhưng tăng trưởng chậm, không ảnh hưởng service | Capacity ticket với owner/hạn | Không tự đánh thức on-call nếu chưa có nguy cơ gần |
| Deployment không tạo được Pod mới khi traffic còn dư capacity | Triage platform + service owner | Xem rủi ro redundancy và tiến độ release |
| HPA không scale được, SLI checkout giảm mạnh | Incident, có thể Sev1 nếu đủ tiêu chí | Giảm tác động song song với xử lý quota |
| API provider 429 khiến không tạo được VM cứu dịch vụ | Platform/cloud escalation, IC nếu tác động đáng kể | Retry theo policy, có phương án khác |
| Hết IP Pod ở AZ đang phục vụ traffic critical | Incident đa đội | Network/CNI, quota và subnet cùng tham gia |
| Storage hết năng lực ghi, dữ liệu có nguy cơ sai/trùng | Incident critical theo ảnh hưởng dữ liệu | Gọi DB/Storage SME; tránh thao tác phá trạng thái |

Đây là **ví dụ giảng dạy**, không phải severity matrix của một doanh nghiệp cụ thể.

### 3.3. Vai trò cần phân công

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Phân loại tác động, chia việc, công bố quyết định/owner, duy trì timeline và truyền thông |
| **Technical lead / SRE** | Xác định bottleneck, cân nhắc phương án và rủi ro thay đổi |
| **Service owner** | User-facing SLI, hành trình nghiệp vụ, degraded mode, retry/idempotency |
| **Kubernetes/Platform SME** | Quota/LimitRange, scheduler, HPA, autoscaler, node pressure, topology |
| **Cloud provider liaison** | Service quota, API rate limit, capacity region/AZ, support request |
| **Network/CNI SME** | Subnet IP, Pod address allocation, LB/DNS và route |
| **Storage/Database SME** | PVC, CSI, volume/IOPS, quorum và transaction correctness |
| **Communications lead** | Thông tin cho stakeholder/khách hàng, tách điều biết và chưa biết |
| **Authority/manager** | Quyết định ngân sách, quota increase, thay ưu tiên hoặc đánh đổi kinh doanh vượt thẩm quyền |
| **Scribe** | Bằng chứng, thay đổi trạng thái, operator, tác động và việc còn mở |

IC không tự nhiên có quyền **mở rộng ngân sách cloud, bỏ giới hạn bảo mật hay chấp nhận mất dữ liệu**. Khi cần quyết định ngoài quyền, áp dụng management/authority escalation đồng thời với functional escalation.

## 4. Chẩn đoán dựa trên nguồn phát lỗi

Những mã lỗi hay thấy có **nhiều ý nghĩa tùy nguồn**. Muốn hành động đúng phải xác định **API/endpoint nào phát ra lỗi** và request tương ứng là tạo tài nguyên hay phục vụ khách hàng.

### 4.1. Bảng dấu hiệu và cách xác minh

| Dấu hiệu | Nguồn khả dĩ | Cần đọc gì | Không được suy ra |
| --- | --- | --- | --- |
| **HTTP 429** | Gateway, API cloud, Kubernetes API server, vendor | Response headers/body, endpoint, API method, identity, rate policy | Mọi 429 là ứng dụng quá tải |
| **HTTP 403** | RBAC/IAM, admission, quota hoặc policy | Message/code chi tiết, audit, `used`/`hard` nếu liên quan | Tất cả 403 là quota |
| **HTTP 503** | App, gateway, LB, provider | Nơi phát status, healthy backends, SLI/downstream | CPU luôn là nguyên nhân |
| **Timeout** | Network, API queue, DB, app, provider | Connect/read timeout, trace, server latency và retry | “Tăng timeout” chắc chắn chữa lỗi |
| **Too many requests** | Rate limiter hay số request đồng thời | Caller, threshold/cửa sổ và retry/backoff | Nên retry ngay vô hạn |
| **Exceeded quota** | Admission Kubernetes hoặc cloud service quota | Resource type, scope, account/namespace | Quota tăng là đủ capacity vật lý |
| **Insufficient cpu/memory** | Scheduler | Requests và allocatable từng node | Quota namespace đã bị vượt |
| **FailedCreate** | ReplicaSet/Job/controller khi tạo object bị reject | Controller events, admission error | App Pod bị crash |
| **Pod Pending** | Scheduler/PVC và placement | Pod conditions/events, quota, CSI | Scheduler bị hỏng |
| **OOMKilled / Evicted** | Container/node memory/disk/PID pressure | Pod last state, node pressure, usage | Cần tăng replica bằng mọi giá |
| **IP allocation failed** | CNI/subnet/network controller | Pod sandbox events, CNI logs, subnet/IP metrics | Cluster còn CPU thì phải tạo được Pod |
| **Volume attach limit** | CSI/node/cloud block storage | CSI events, attachment count, PV zone | PVC Bound đồng nghĩa mount được |

### 4.2. Đừng nhìn mã HTTP khi thiếu thông điệp

Một lỗi `Forbidden` có thể là **RBAC từ chối**. Quota Kubernetes cũng có thể khiến create request nhận phản hồi cấm kèm thông điệp `exceeded quota`. Quyết định khác nhau:

- **RBAC:** đúng người cần được cấp quyền hợp lệ; không chỉnh quota.
- **ResourceQuota:** cần phân tích mức `used`/`hard` và chủ sở hữu namespace.
- **Admission policy:** policy engine/chính sách bảo mật chặn cấu hình; không bỏ qua để chạy nhanh.
- **API 429:** cần tiết chế request và kiểm tra cơ chế giới hạn/phục hồi; không tăng quota CPU vì nhầm tên.

Ghi lại **request ID, resource/object, namespace, principal, timestamp, error code và message được phép lưu**; bảo vệ token và thông tin nhạy cảm.

## 5. Quy trình 10 phút đầu: an toàn và đủ dữ kiện

Các mốc thời gian sau chỉ là **khung thực hành**, không phải SLA chung.

| Khoảng minh họa | Câu hỏi | Kết quả |
| --- | --- | --- |
| **0–2 phút** | Ai ACK, customer SLI/data đang ảnh hưởng thế nào? | Incident ID, severity tạm, người điều phối |
| **2–4 phút** | Lỗi đến từ admission, scheduler, kubelet, network, storage hay API cloud? | Error source và một vài giả thuyết ưu tiên |
| **4–6 phút** | Quota nào có `used/hard` sát ngưỡng, request/allocatable, node/IP/PVC ra sao? | Bản đồ bottleneck/khả năng khôi phục |
| **6–8 phút** | Có thay đổi gần đây, HPA/autoscaler đang muốn tăng bao nhiêu? | Timeline và nguyên nhân có thể kiểm chứng |
| **8–10 phút** | Giảm tác động thế nào mà không tạo outage thứ cấp? Ai phê duyệt? | Phương án, owner, guardrail, nhịp cập nhật |

Khi đang Sev1, các workstream có thể chạy song song và IC chọn phương án an toàn sớm; **không chờ đủ 10 phút** mới bắt đầu giảm tác động nếu đã có hành động hợp lệ.

### 5.1. Checklist chuẩn bị trước lệnh

- Xác minh **cluster/context, namespace, account/region/AZ và service** chính xác.
- Kiểm tra quyền, không dùng tài khoản hay token của người khác.
- Phân biệt **lệnh đọc** và lệnh thay đổi trạng thái.
- Không copy thông tin bí mật, số tài khoản, dữ liệu khách hàng vào chat rộng quyền.
- Ghi snapshot và timestamp trước khi scale/tuning/thay route.
- Không phá workload đang phục vụ khỏe chỉ để thử một giả thuyết.

## 6. Kubernetes ResourceQuota: dùng và giới hạn từng namespace

`ResourceQuota` là cơ chế kiểm soát tổng lượng tài nguyên/object mà namespace có thể tiêu thụ theo các resource được cấu hình. Nó thường được thực thi khi thao tác tạo/cập nhật object qua API được admission xử lý.

### 6.1. Kiểm tra chỉ đọc

~~~bash
# Xác nhận cluster trước khi quan sát.
kubectl config current-context

# Chỉ đọc ResourceQuota hiện có trong namespace.
kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>

# Có thể xem cấu hình chi tiết nếu có quyền phù hợp.
kubectl get resourcequota -n <namespace> -o yaml

# Đối chiếu workload và sự kiện của controller.
kubectl get deployments,replicasets,pods -n <namespace> -o wide
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

`kubectl get` và `describe` là truy vấn đọc; vẫn cần quyền RBAC. Output `-o yaml` có thể chứa annotation/metadata nội bộ, chỉ chia sẻ qua kênh phù hợp.

### 6.2. Ý nghĩa `hard` và `used`

- **Hard:** giới hạn được cấu hình cho một loại tài nguyên/object.
- **Used:** lượng đã được hạch toán theo cơ chế quota.
- **Remaining:** phép trừ `hard - used` **theo từng đơn vị quota**, không tự chuyển thành Pod có thể chạy.
- Các quota có thể áp cho `requests.cpu`, `requests.memory`, `limits.cpu`, `persistentvolumeclaims`, `pods`, `services.loadbalancers` và những mục khác tùy cấu hình/API.

ResourceQuota không tự đo CPU sử dụng tức thời để ra quyết định `requests.cpu`. Hai Pod đều chạy 5% CPU vẫn có thể chiếm lượng requests đã khai báo.

### 6.3. Ví dụ quota từ output giả lập

~~~text
Namespace: payments
ResourceQuota: compute-budget

Resource           Used       Hard
requests.cpu       7         8
requests.memory    14Gi      16Gi
pods               18        20
~~~

Giả sử mỗi Pod mới yêu cầu `500m CPU` và `512Mi memory`:

- CPU quota còn: `8 - 7 = 1 CPU` → tối đa **hai Pod 500m** xét riêng CPU quota.
- Memory quota còn: `16Gi - 14Gi = 2Gi` → tối đa **bốn Pod 512Mi** xét riêng memory quota.
- Pod-count quota còn: `20 - 18 = 2 Pod` → tối đa **hai Pod** xét riêng số object.
- Giới hạn gộp ở tầng **quota**: tối đa **hai Pod** nếu tất cả điều kiện khác không thay đổi.

**Chưa thể kết luận hai Pod sẽ Running.** Scheduler, node allocatable, zone affinity, CNI IP, CSI volume, admission policy và image pull vẫn có thể chặn.

### 6.4. `ResourceQuota` khác `LimitRange`

| Cơ chế | Phạm vi | Tác động |
| --- | --- | --- |
| **ResourceQuota** | Tổng ngân sách của namespace theo resource/object | Admission có thể từ chối object/update khiến tổng vượt quota |
| **LimitRange** | Quy tắc requests/limits min/max/default/ratio cho container, Pod hoặc PVC tùy loại | Có thể mặc định hoặc từ chối request không hợp lệ |
| **Resource request** | Nhu cầu được khai báo của Pod/container | Scheduling và hạch toán quota/resource |
| **Resource limit** | Giới hạn CPU/memory/khác theo cơ chế runtime | CPU throttling, OOM và rủi ro runtime |
| **Node allocatable** | Phần tài nguyên node dùng được cho Pod | Scheduler xét khi đặt workload |

### 6.5. Các lỗi thường bị đọc sai

- `exceeded quota` trong event của **ReplicaSet** có thể là lý do **không tạo được Pod**, khác với Pod đã tạo và đang `Pending` do scheduler.
- Nếu quota yêu cầu requests/limits rõ mà Pod không khai báo tương ứng hoặc thiếu default từ LimitRange, admission có thể từ chối.
- Pod cũ chưa biến mất khỏi trạng thái/quota có thể giữ lại ngân sách trong lúc rollout surge.
- Khi nhiều namespace chia chung cluster, một namespace còn quota **không chứng minh cluster còn CPU**.
- Quota object/requests đạt trần chưa chắc service đang lỗi; xem user impact và redundancy.

## 7. LimitRange, requests/limits và tác động tới scheduling

### 7.1. Lệnh quan sát

~~~bash
kubectl get limitrange -n <namespace>
kubectl describe limitrange -n <namespace>

kubectl describe pod <pod-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>

kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>
~~~

### 7.2. Vì sao requests quan trọng?

Scheduler so `requests` với tài nguyên `allocatable` và các yêu cầu placement. Mức sử dụng CPU hiện tại không phải bằng chứng một Pod mới fit.

Ví dụ:

- Node có `allocatable.cpu = 4`.
- Tổng CPU requests của các Pod hiện có là `3.5 CPU`.
- Còn `0.5 CPU` theo requests; Pod yêu cầu `1 CPU` không được đặt ở node này dù `kubectl top` đang báo CPU usage thấp.

Đó là sự khác biệt giữa **công suất đã được hứa** và **công suất đang sử dụng**. Giảm requests một cách tùy tiện chỉ để scheduler nhận Pod có thể làm hệ thống oversubscribe, gây latency hoặc OOM dưới peak.

### 7.3. Memory requests và memory limits

- **Memory request** góp phần vào scheduling và QoS/eviction behavior theo cấu hình.
- **Memory limit** có thể khiến container bị OOM kill khi vượt giới hạn.
- Node `MemoryPressure` có thể dẫn tới eviction theo cơ chế kubelet, không chỉ OOM một container.
- Mức memory trung bình thấp không bảo đảm peak, cache, heap hoặc batch load an toàn.

Đừng tăng memory limit hoặc hạ requests bừa vì “Pod Pending”; cần kiểm tra **node allocatable, usage trong peak và yêu cầu ứng dụng**.

## 8. Cạn CPU/RAM của node và hiện tượng phân mảnh tài nguyên

### 8.1. Những nguồn phải đối chiếu

~~~bash
# Trạng thái, allocatable, taints và allocated requests.
kubectl get nodes -o wide
kubectl describe node <node-name>

# Metrics sử dụng nếu Metrics API hoạt động.
kubectl top nodes
kubectl top pods -n <namespace>

# Pod placement theo node.
kubectl get pods -A -o wide \
  --field-selector spec.nodeName=<node-name>
~~~

`kubectl top` phụ thuộc Metrics API. Nếu lệnh lỗi, không suy ra node “khỏe vì không có số liệu”; cần dùng agent/provider metrics khác nếu có.

### 8.2. Capacity của từng node khác capacity toàn cụm

Giả sử ba node A/B/C, mỗi node còn `500m CPU` và `1Gi memory` xét theo requests. Một Pod mới cần `1 CPU` và `512Mi`.

~~~text
CPU còn tổng 3 node = 0.5 + 0.5 + 0.5 = 1.5 CPU
CPU Pod mới cần    = 1.0 CPU

Tổng CPU có vẻ đủ, nhưng:
  A chỉ còn 0.5
  B chỉ còn 0.5
  C chỉ còn 0.5

=> Không có node đơn lẻ đáp ứng request 1 CPU.
~~~

Đây là **resource fragmentation**; scheduler không ghép CPU từ nhiều node vào một Pod thường. Thêm một node phù hợp hoặc tối ưu packing/requests theo policy có thể giải quyết; tăng namespace quota **không tạo node mới**.

### 8.3. Tài nguyên đáng theo dõi

| Tài nguyên | Triệu chứng cạn | Tác động |
| --- | --- | --- |
| **CPU** | Throttling, latency, scheduler Insufficient cpu | Request chậm, Pod không được đặt |
| **Memory** | OOMKilled, MemoryPressure, eviction | Crash/restart, giảm số Pod phục vụ |
| **Ephemeral storage** | DiskPressure, Evicted, filesystem đầy | Logs/cache/tmp không ghi được, Pod bị evict |
| **PID/process** | PIDPressure, process không tạo được | Pod/app không fork/start được |
| **File descriptors/sockets** | `too many open files`, connect failures | App/gateway không mở kết nối |
| **Conntrack/NAT** | Connection drops, timeouts dưới peak | Có thể trông như network hoặc app lỗi |
| **Pod slots/node** | Node đạt số Pod cho phép | Scheduler không thể đặt dù CPU/RAM còn |
| **GPU/extended resource** | Không đủ đúng resource/architecture | Workload đặc thù Pending |

Không phải mọi tài nguyên này được đo bằng một metric hoặc một lệnh `kubectl top`. Cần observability theo OS, runtime, cloud và ứng dụng.

## 9. Pod density, CNI, subnet và cạn địa chỉ IP

Một Pod cần tài nguyên tính toán nhưng còn phụ thuộc **khả năng thiết lập network sandbox và cấp địa chỉ**.

### 9.1. Phân biệt ba giới hạn IP/Pod

1. **Pod capacity của node:** cấu hình/khả năng thực thi số Pod tối đa, không chỉ CPU.
2. **CNI allocation:** số địa chỉ hoặc giao diện mà plugin có thể cấp theo thiết kế.
3. **Subnet/overlay address pool:** IP còn sử dụng được trong vùng/subnet tương ứng.

Một node có CPU/memory rảnh vẫn không tạo thêm Pod nếu giới hạn Pod hoặc CNI/IP đã đạt. Cách tính IP khả dụng và giới hạn mỗi NIC/instance phụ thuộc **provider, CNI mode, mạng underlay/overlay và cấu hình cluster**, không có một con số áp dụng chung.

### 9.2. Dấu hiệu điển hình

| Triệu chứng | Lớp cần xem | Điểm phân biệt |
| --- | --- | --- |
| `FailedScheduling: Too many pods` | Scheduler/node pod capacity | Pod chưa được gán vì node đạt giới hạn |
| `FailedCreatePodSandBox` | Kubelet/CNI/runtime | Pod có thể đã gán node nhưng network sandbox không tạo được |
| Không cấp được IP cho Pod | CNI, subnet, IPAM, cloud network | CPU còn không giúp nếu IP pool hết |
| Chỉ một AZ tạo Pod thất bại | Subnet hoặc node group theo zone | Không tổng quát lỗi toàn cluster |
| LB target đăng ký thiếu | Controller/network/LB quota | Pod đã Ready chưa chắc có đường lưu lượng |
| Nhiều Pod khởi tạo làm hết IP tạm | Rollout surge/scale burst | Cần xem capacity cho surge và thời gian giải phóng IP |

### 9.3. Chẩn đoán có bằng chứng

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>

# Event Pod thường ghi lỗi sandbox/CNI khi phát sinh.
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

Đối chiếu **CNI logs/metrics, subnet free addresses, ENI/IPAM allocation và cloud service quota** theo quyền của nhóm Platform/Network. Không mở rộng CIDR hoặc thay CNI giữa incident chỉ vì đoán là thiếu IP: thay đổi có thể tác động route, policy và cluster rộng hơn.

## 10. Hết ephemeral storage, inode, PID và tài nguyên hệ điều hành

**DiskPressure** có thể xuất hiện khi node hết ephemeral storage hoặc vượt ngưỡng eviction theo cấu hình, nhưng nguyên nhân cụ thể cần xem node condition và metrics.

### 10.1. Triệu chứng và chẩn đoán

- Pod `Evicted` do thiếu `ephemeral-storage`.
- Container không ghi logs, tmp hoặc cache; filesystem read-only.
- Image garbage collection không giải phóng đủ dung lượng.
- PIDPressure khiến không khởi tạo process/container.
- `too many open files` hoặc socket exhaustion từ ứng dụng.
- Log storm trong incident làm disk đầy nhanh hơn.
- Runtime storage bị đầy dù PersistentVolume của ứng dụng còn dung lượng.

### 10.2. Lệnh quan sát OS/Linux khi có quyền

~~~bash
# Chỉ quan sát trên host/VM đã được ủy quyền.
date -Is
df -h
df -i
free -h
uptime

# Tùy runtime/systemd và quyền truy cập.
journalctl -k --since "30 minutes ago" --no-pager
systemctl status kubelet --no-pager
~~~

`df -h` đo dung lượng, `df -i` đo inode. Hai loại cạn có thể xảy ra độc lập. Không chạy dọn dẹp/xóa logs, image, volume hoặc thư mục runtime bằng lệnh tự phát; có thể xóa dữ liệu điều tra hoặc phá container đang chạy.

### 10.3. Bảo vệ bằng guardrail

- Xác định **đường dẫn/chủ sở hữu mức sử dụng tăng**, phân biệt file tạm với dữ liệu quan trọng.
- Giảm sinh logs/churn theo cấu hình đã duyệt khi hợp lý, nhưng **không xóa bằng chứng sự cố**.
- Dùng log retention/rotation, image GC và node maintenance theo runbook.
- Nếu cần thay node, kiểm tra stateful volume/leader và khả năng chịu tải vùng còn lại.
- Đặt alert dẫn báo dựa trên tốc độ cạn tài nguyên và thời gian có thể xử lý, không chỉ ngưỡng % tùy ý.

## 11. PVC, CSI, volume count và giới hạn throughput/IOPS

Storage có **quota cấp phát**, **giới hạn số volume gắn**, **topology** và **năng lực I/O** riêng. Chúng không thể thay thế cho nhau.

### 11.1. Những lớp cần tách

| Lớp | Ví dụ giới hạn | Triệu chứng |
| --- | --- | --- |
| **Namespace PVC quota** | Số PVC hoặc tổng `requests.storage` | Tạo PVC mới bị admission từ chối |
| **StorageClass/provisioner** | Loại volume, binding mode, backend quota | PVC Pending, provision failed |
| **PV topology** | Volume phải ở AZ/node phù hợp | Pod không schedule/mount ở nơi còn capacity |
| **Volume attach limit** | Node/VM hoặc provider giới hạn số disk | AttachVolume error, Pod stuck |
| **Storage IOPS/throughput** | Giới hạn đọc ghi/độ trễ | DB latency, fsync chậm, queue backlog |
| **Filesystem** | Cạn dung lượng/inode hoặc read-only | Process không ghi được dù Pod Running |
| **Distributed storage quorum** | Không đủ voting members hoặc replica | Write path unavailable, risk consistency |

### 11.2. Lệnh kiểm tra

~~~bash
kubectl get pvc -A
kubectl get pv
kubectl get storageclass

kubectl describe pvc <pvc-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>

kubectl get statefulsets -n <namespace> -o wide
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

`PVC Bound` chỉ chứng minh claim đã được gắn với PV theo cơ chế binding; nó không chứng minh I/O hoạt động hay transaction đã commit. Với volume ở node cô lập, không dùng `force-detach` hoặc `force-delete` khi chưa đánh giá **fencing, writer/quorum và consistency**.

### 11.3. Tăng disk chưa chắc tăng throughput

Một loại volume có thể giới hạn IOPS/throughput độc lập với dung lượng. Tăng từ 100 GiB lên 200 GiB **không tự bảo đảm** throughput tăng gấp đôi; phụ thuộc dịch vụ và cấu hình provider. Cần xem metric I/O latency, throttling, queue depth, giới hạn provisioned throughput và khả năng ứng dụng.

## 12. Hạn mức cloud: quota, API và capacity vùng

### 12.1. Các hạn mức thường gặp

- Số vCPU/instance theo family, region hoặc loại tài khoản.
- Số node/VM, node pool, autoscaling group, resource group.
- Public IP, network interfaces, subnet addresses, route/NAT resources.
- Load balancer/listener/target groups và số target.
- Block volumes, snapshots, provisioned IOPS hoặc storage service capacity.
- Managed database/queue request rate hoặc connection limits.
- Số operation trên cloud API; giới hạn request/burst và concurrency.
- Số resource được tạo trong một project/tenant, policy ngân sách hoặc chi phí.
- Giới hạn tài nguyên theo AZ/instance type mà provider có thể cấp thực tế.

**Phạm vi giới hạn rất quan trọng:** cùng một loại quota có thể áp theo **account, region, project, resource family hoặc API operation**. Không suy từ một region sang region khác khi chưa đối chiếu chính sách provider.

### 12.2. Quota còn không có nghĩa tài nguyên sẵn

Ví dụ:

- Tài khoản còn ngân sách **20 vCPU** theo quota.
- Nhưng AZ A đang không còn instance type phù hợp hoặc subnet không đủ IP.
- Node autoscaler gọi cloud API tạo VM nhưng bị trả lỗi **insufficient capacity**, không phải exceeded vCPU quota.

Tăng vCPU quota sẽ không giải quyết AZ thiếu nguồn vật lý hoặc ràng buộc instance type. Có thể cần **instance type khác, zone khác, reservation đã chuẩn bị** hoặc giảm tải có kiểm soát, với điều kiện kiến trúc và dữ liệu phù hợp.

### 12.3. Khi nào xin tăng quota?

Tăng quota hợp lý nếu:

1. Quota được xác minh là nút nghẽn thực sự bằng error code và usage.
2. Có capacity thực tế, subnet, storage, network và downstream đủ đáp ứng.
3. Chi phí, giới hạn ngân sách, quyền và bảo mật được phê duyệt.
4. Có mốc hiệu lực dự kiến/giới hạn thời gian và phương án nếu provider chưa xử lý.
5. Sau tăng quota có test tạo resource hợp lệ và kiểm tra SLI.

Không mặc định provider xử lý yêu cầu tăng quota **ngay tức thì**. Trong Sev1, cần biện pháp giảm tải/alternate capacity được duyệt song song.

## 13. API rate limit và HTTP 429: đọc đúng nguyên nhân

### 13.1. Ai có thể trả 429?

| Nơi phát | Đối tượng | Hướng xử lý |
| --- | --- | --- |
| **Public API Gateway** | Client/tenant vượt rate policy | Khách hàng và API owner xem request rate, contract, `Retry-After` |
| **Ứng dụng** | Giới hạn user, endpoint, tenant, concurrency | Backpressure, ưu tiên tải, kiểm tra fairness |
| **Cloud Management API** | Thao tác tạo VM/LB/network bị throttle | Giảm concurrency, retry theo SDK/provider guidance, alternate plan |
| **Kubernetes API server** | Request bị từ chối khi cơ chế fairness/queue bão hòa | Xem APF, request sources, controllers, giảm loop/API pressure |
| **Third-party/vendor API** | Vượt giới hạn hợp đồng dịch vụ ngoài | Hạn chế retry, cache/batch khi phù hợp, gọi vendor |
| **Service mesh/proxy** | Rate limiting ở tầng mạng dịch vụ | Xác định proxy phát code, policy và quota phù hợp |

**429 là response status, không phải bằng chứng duy nhất của throughput limit.** Một số SDK/provider có mã lỗi riêng cho throttle; một số backend khi quá tải trả 503 hoặc timeout. Cần đọc response body, request ID, headers và docs/contract của provider liên quan.

### 13.2. `Retry-After` và giới hạn cửa sổ

HTTP `Retry-After`, nếu được trả, có thể biểu diễn:

- **Số giây chờ** (delay-seconds).
- **Ngày giờ HTTP-date** mà client nên thử lại sau đó.

Không tự hiểu mọi `Retry-After` là số mili-giây. Và **không phải mọi HTTP 429 đều kèm header**. Khi thiếu, sử dụng **backoff policy có giới hạn** đã định nghĩa cho client/API, không gửi lại ngay trong vòng lặp.

### 13.3. Rate, burst và concurrency

Một API có thể giới hạn đồng thời:

- **Tốc độ trung bình** request/phút.
- **Burst** trong khoảng ngắn hoặc token bucket.
- **Số request đồng thời** hoặc connection/in-flight.
- **Mức ưu tiên** của một số loại thao tác.
- **Giới hạn theo tenant/token** và tổng tổ chức.

Do đó một client gửi 1.000 request cùng một giây có thể bị từ chối ngay cả khi tổng request trong phút chưa vượt quota, tùy cơ chế limiter. Không thiết kế retry dựa trên suy luận “vẫn còn quota mỗi phút” nếu chưa biết cơ chế.

## 14. Kubernetes API Priority and Fairness (APF)

Kubernetes API có cơ chế **API Priority and Fairness** trong những phiên bản/cấu hình hỗ trợ, giúp phân loại và quản lý request khi control plane chịu tải. Dưới áp lực, request có thể bị **queue** hoặc **reject**, và một số trường hợp trả HTTP 429.

### 14.1. Tín hiệu thường cần quan sát

- Kubernetes API request latency tăng, nhiều client timeout.
- Controller, CI/CD pipeline hoặc agent liên tục `list/watch`, `get` hoặc update resources.
- `kubectl` truy vấn chậm dù data plane cũ vẫn phục vụ.
- Event/metric về APF queue, rejected requests hoặc concurrency tăng.
- Retry loops từ operator/automation khuếch đại tải.
- `watch` connection reset/thay đổi lifecycle làm client đồng loạt reconnect.
- API server/etcd/storage backend quá tải hoặc thiếu quota/IOPS.

**Các tên metric cụ thể và khả năng đọc flow-schema/priority-level** phụ thuộc Kubernetes version, RBAC và cấu hình monitoring; không mặc định tất cả cluster có cùng metric.

### 14.2. Lệnh chỉ đọc khi có quyền

~~~bash
kubectl config current-context

# Kiểm tra độ đáp ứng API qua endpoint chỉ đọc, nếu được phép.
kubectl get --raw /readyz

# Đọc các resource APF nếu cluster hỗ trợ và có quyền.
kubectl get flowschemas
kubectl get prioritylevelconfigurations

# Kiểm tra xem có nhiều controller/Pod bất thường
# hoặc sự kiện tạo Pod liên tục hay không.
kubectl get deployments -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

Nếu `/readyz` lỗi, cần đối chiếu status HTTP, quyền, mạng đến API server và các health endpoints; một lỗi truy vấn không chứng minh mọi Pod/data plane đã dừng. Không ép thay APF policy trong Sev1 khi chưa hiểu blast radius: có thể làm starve các request điều khiển quan trọng.

### 14.3. Cách giảm tải API an toàn

- Tìm **caller/controller tạo request nhiều bất thường** từ API audit/metrics, không đoán theo tên Pod.
- Sửa reconcile loop/retry không có giới hạn theo owner.
- Dùng watch/cache/list có phân trang hoặc API client được khuyến nghị thay vì polling quá dày.
- Giảm concurrency và áp backoff/jitter có budget phù hợp.
- Ưu tiên request incident-critical theo **policy đã duyệt**, không tự nâng quyền hoặc chiếm ưu tiên của các luồng hệ thống.
- Nếu nghi control plane capacity/storage exhaustion, chuyển Platform SME; tăng tài nguyên control plane chỉ theo kiến trúc/provider và quyền phù hợp.

## 15. Retry, exponential backoff và idempotency

Khi gặp throttle, lỗi phổ biến là **retry ngay hàng loạt**. Ví dụ 500 client cùng bị 429, tất cả retry sau đúng một giây sẽ tạo một đỉnh tải mới.

### 15.1. Nguyên tắc thiết kế client

1. Xác định **lỗi có thể retry** theo tài liệu API.
2. Tôn trọng `Retry-After` khi có và hợp lệ.
3. Nếu không có, áp **exponential backoff với jitter**, có giới hạn thời gian/số lần thử.
4. Dùng **retry budget** để không biến một lỗi thành quá nhiều request.
5. Giới hạn concurrency và dùng queue/backpressure.
6. Phân biệt lỗi không thể retry như sai quyền, thiếu quota cố định hoặc validation error.
7. Tránh retry thao tác **không idempotent** nếu không có khóa/dấu trạng thái chống lặp.
8. Bảo vệ timeout tổng end-to-end và biết khi nào phải báo thất bại có kiểm soát.

### 15.2. Pseudocode minh họa

~~~text
function call_with_bounded_retry(operation, idempotency_key):
    max_attempts = value_from_approved_policy

    for attempt in 1..max_attempts:
        response = operation.execute(idempotency_key)

        if response.success:
            return response

        if not response.retryable:
            return classified_error(response)

        delay = parse_valid_retry_after(response.headers)
        if delay is absent:
            delay = capped_exponential_backoff_with_jitter(attempt)

        if retry_deadline_or_budget_would_be_exceeded(delay):
            return retry_budget_exhausted

        wait(delay)

    return retry_budget_exhausted
~~~

Đây là pseudocode học tập, **không triển khai trực tiếp**. Client thực cần xử lý cancellation, context deadline, concurrent request budget, observability và idempotency semantics đúng với API.

### 15.3. Tại sao retry có thể làm dữ liệu sai?

Một request thanh toán timeout có thể đã **commit ở backend** nhưng client không nhận được response. Nếu gửi lại một thao tác thanh toán không idempotent, có thể tạo **giao dịch trùng**. Với API tạo VM/LB, retry có thể tạo resource kép nếu operation không có cơ chế token/idempotency. Cần:

- Dùng idempotency key/client token theo hợp đồng của provider.
- Tra cứu trạng thái thao tác trước khi retry không an toàn.
- Lưu request/operation ID để đối soát.
- Không dùng `HTTP timeout` làm chứng cứ operation chắc chắn chưa xảy ra.

## 16. Ví dụ định lượng: API limit, quota và headroom

### 16.1. Namespace quota

Một namespace có:

~~~text
requests.cpu hard = 8 CPU
requests.cpu used = 7 CPU

Mỗi Pod cần = 0.5 CPU

CPU budget còn = 8 - 7 = 1 CPU
=> tối đa 1 / 0.5 = 2 Pod mới theo quota CPU
~~~

Nếu HPA mong tạo **bốn Pod mới**, hai Pod có thể bị admission chặn vì quota, ngay cả khi cluster đủ CPU. Ngược lại, nếu namespace quota được tăng lên 10 CPU nhưng không node nào còn `0.5 CPU` theo requests, cả bốn Pod vẫn có thể Pending.

### 16.2. Capacity còn lại sau khi mất AZ

Giả sử ba AZ, mỗi AZ xử lý ổn định **350 request/giây** ở latency/SLO chấp nhận; traffic hiện tại **900 request/giây**.

~~~text
Capacity trước sự cố = 3 × 350 = 1.050 req/s
Traffic hiện tại     = 900 req/s

Nếu một AZ mất:
Capacity còn         = 2 × 350 = 700 req/s
Thiếu                = 900 - 700 = 200 req/s
Tỷ lệ thiếu theo tải = 200 / 900 ≈ 22,2%
~~~

Nếu chuyển toàn bộ 900 req/s sang hai AZ mà không tăng capacity/throttle có kiểm soát, nguy cơ cascade failure tăng. Các con số là **ví dụ lý tưởng hóa**, chưa xét CPU pool, database, cache warm-up, network, retry và quota scaling.

### 16.3. API rate limit

Một provider giả định giới hạn **600 request/phút** ở scope đang xét; các controller đột ngột gửi **1.200 request/phút**.

~~~text
Offered load       = 1.200 request/phút
Configured limit   = 600 request/phút
Offered / limit    = 2,0 lần

Không thể kết luận chính xác 600 request còn lại sẽ thành công,
vì limiter còn có burst, concurrency, priority và request mix.
~~~

Nếu tất cả request bị throttle được retry ngay, offered load có thể tăng **trên 1.200/phút**. Phương án phù hợp là xác định caller, loại request, giới hạn đồng thời, giảm polling/retry và dùng backoff. **Không tăng số replica của controller vô hạn** để “thắng rate limit”.

### 16.4. Mẫu tổng hợp số liệu

| Dữ liệu | Giá trị giả định | Diễn giải |
| --- | ---: | --- |
| HPA desired replicas | 18 | Mục tiêu từ controller, không phải số Pod Running |
| Deployment available replicas | 10 | Độ sẵn sàng theo condition, chưa phải SLI |
| CPU quota namespace còn | 1 CPU | Giới hạn admission tối đa hai Pod 500m theo ví dụ |
| Scheduler node CPU còn theo requests | 1,5 CPU tổng nhưng phân mảnh | Có thể không đặt Pod yêu cầu 1 CPU |
| Subnet Pod IP free | 0 ở AZ B | Cản CNI ở AZ B dù có node |
| Cloud VM quota free | 20 vCPU | Không bảo đảm AZ B có instance type |
| Cloud API 429 | 30% trong cửa sổ đo | Có retry/throttle phải phân tích |
| User checkout success | 78% | Tác động nghiệp vụ cần ưu tiên theo severity |

Các số liệu ghép là **tình huống luyện suy luận**, không mô tả telemetry một hệ thống có thật.

## 17. Chẩn đoán chuỗi HPA → scheduler → autoscaler → cloud API

### 17.1. Câu chuyện nhiều tầng

Trong giờ cao điểm:

1. Checkout API có traffic tăng, latency và 5xx xấu đi.
2. HPA đề xuất tăng số replica.
3. Deployment/ReplicaSet cố tạo Pod mới, nhưng **ResourceQuota** từ chối một phần vì `requests.cpu` sắp cạn.
4. Những Pod tạo được lại **Pending** vì node không đủ requests hoặc topology.
5. Node autoscaler cần VM mới, nhưng cloud API trả **429** hoặc provider báo **instance quota/capacity** không đủ.
6. Tải người dùng tiếp tục tập trung vào các Pod cũ; retry làm database/connections bão hòa.
7. Cluster nhìn có nhiều lỗi riêng: `FailedCreate`, `FailedScheduling`, `Throttling`, 5xx. Không có một nút “restart” sửa hết.

### 17.2. Chẩn đoán đúng nguồn

| Sự kiện | Bằng chứng | Nút nghẽn | Cần làm |
| --- | --- | --- | --- |
| HPA tăng desired | HPA status/events | Nhu cầu scale | Xác minh HPA target và user impact |
| ReplicaSet không tạo Pod | `FailedCreate exceeded quota` | Admission quota | Review `used/hard`, owner và quyền tăng |
| Pod tạo rồi Pending | `FailedScheduling` | Scheduling/capacity | Node allocatable/topology/quota/volume |
| Autoscaler muốn node | Autoscaler logs/metrics | Nhu cầu infrastructure | Kiểm tra node pool, subnet, instance type |
| Provider trả 429 | API response/request ID | Rate limit của API quản trị | Backoff, concurrency, ticket provider |
| Provider trả quota exceeded | Service quota scope | Quyền cấp phát resource | Tăng quota theo thẩm quyền hoặc phương án khác |
| Pod Running nhưng API còn 5xx | SLI/traces/DB metrics | Data plane/downstream | Kiểm tra route, readiness, saturation |
| HTTP 429 tới khách hàng | Gateway/app response | Contract rate limit hoặc overload protection | Phân tích source và ảnh hưởng business |

### 17.3. Sửa theo thứ tự nào?

Không có thứ tự cứng trong Sev1; các nhóm làm song song. Nhưng IC phải giữ **thứ tự logic an toàn**:

1. **Giảm tác động khách hàng** bằng phương án đã duyệt, ví dụ shed load/backpressure cho việc có thể hoãn.
2. **Giữ các replica/zone đang khỏe**, tránh rollout hoặc drain mới.
3. **Khôi phục khả năng tạo Pod** khi quota thật sự ràng buộc, có kiểm tra capacity.
4. **Khôi phục node/IP/volume** theo failure domain và cloud resource limits.
5. **Giảm bão API/retry**, không làm control plane nghẽn thêm.
6. **Xác minh SLI, dữ liệu, backlog và redundancy**, rồi mới trả traffic đầy đủ hoặc tuyên bố recovered.

## 18. Runbook điều tra tổng hợp bằng lệnh chỉ đọc

Các lệnh dưới đây cần môi trường và quyền hợp lệ. Cú pháp `<namespace>`, `<pod-name>` là placeholder; thay bằng giá trị thực đã xác minh. Không được xem chúng là script khắc phục tự động.

### 18.1. Xác minh bối cảnh và quota

~~~bash
kubectl config current-context

kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>

kubectl get limitrange -n <namespace>
kubectl describe limitrange -n <namespace>

kubectl get deployments,replicasets,pods -n <namespace> -o wide
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

### 18.2. Xác minh controller và HPA

~~~bash
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>

kubectl describe deployment <deployment-name> -n <namespace>
kubectl get replicasets -n <namespace> -o wide

kubectl describe pod <pod-name> -n <namespace>
~~~

Tách **HPA muốn tăng replica** khỏi **ReplicaSet tạo Pod thành công** và **scheduler gán Pod vào node**. Một HPA `desiredReplicas=18` không chứng minh 18 Pod đã tạo.

### 18.3. Xác minh node, placement và metrics

~~~bash
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl describe node <node-name>

kubectl get pods -A -o wide \
  --field-selector spec.nodeName=<node-name>

# Khi Metrics API có sẵn:
kubectl top nodes
kubectl top pods -n <namespace>
~~~

Đọc events `FailedScheduling`, resource requests, taints, node selectors, affinity, topology và PVC. Không dùng `kubectl top` như nguồn duy nhất về scheduling.

### 18.4. Xác minh storage, service và đường người dùng

~~~bash
kubectl get pvc -n <namespace>
kubectl get pv
kubectl get storageclass

kubectl get services -n <namespace>
kubectl get endpointslices -n <namespace>

# Nếu có Ingress theo thiết kế cluster.
kubectl get ingress -n <namespace>
~~~

Kiểm tra thêm provider/API quota, IPAM/subnet, CSI/backend health, LB, DNS, request tracing và SLI từ những hệ quan sát được phê duyệt. **Không có lệnh kubectl chung** thể hiện đầy đủ quota và capacity của mọi cloud provider.

### 18.5. Những lệnh không nằm trong phần quan sát

Các lệnh như `kubectl scale`, `kubectl patch/edit`, `kubectl rollout undo`, `kubectl delete`, `kubectl drain`, thay quota cloud, đổi subnet/CNI hoặc force-detach volume **thay đổi trạng thái hệ thống**. Chỉ thực hiện khi có **runbook, người có quyền, người phê duyệt, operator, guardrail và rollback** phù hợp.

## 19. Ma trận quyết định giảm thiểu theo nút nghẽn

| Nút nghẽn đã xác minh | Giải pháp có thể cân nhắc | Guardrail bắt buộc |
| --- | --- | --- |
| **Namespace quota cạn** | Giải phóng resource đã hết nhu cầu hoặc tăng quota hợp lệ | Không xóa workload/data đang cần; kiểm tra cluster capacity và owner |
| **LimitRange cấu hình không phù hợp** | Chỉnh requests/limits/default có review | Kiểm tra QoS, OOM, compatibility và workload khác |
| **Node CPU/memory requests hết** | Bổ sung node hoặc tối ưu placement/requests dựa bằng chứng | Quota, AZ, blast radius, saturation thực |
| **Runtime CPU throttling** | Tối ưu concurrency, CPU limits/requests hoặc scale khi hợp lý | Không làm downstream bão hòa |
| **Node memory/disk pressure** | Giảm tải, điều phối lại, phục hồi node an toàn | Không xóa dữ liệu quan trọng hoặc force-move stateful |
| **IP/Subnet/CNI hết** | Bổ sung capacity mạng/zone hoặc dùng thiết kế thay thế được duyệt | CIDR overlap, route, security policy, IP capacity |
| **Volume attach/IOPS giới hạn** | Dùng storage class/volume topology hoặc scale I/O hợp lệ | Quorum, fencing, data RPO, không force-detach |
| **Cloud vCPU quota** | Xin tăng hạn mức hoặc instance family/region được phê duyệt | Chi phí, IAM, capacity thực và downtime |
| **Cloud AZ hết capacity** | Dùng AZ/type khác hoặc điều tiết tải, theo kiến trúc | Data locality, latency, cross-AZ traffic, RPO |
| **Provider API throttle** | Bounded retry, backoff/jitter, giảm concurrency/loop | Không làm chậm thao tác incident-critical vì thay đổi mù |
| **Kubernetes API overload/APF reject** | Tìm client gây load, sửa polling, ưu tiên theo policy | Không starve controller/health-critical traffic |
| **App/gateway 429** | Làm rõ rate contract, cache, queue/backpressure, chính sách khách hàng | Không bỏ xác thực/rate protection bừa |
| **Database connection cap** | Giảm kết nối/retry, tối ưu pool, mở rộng theo runbook | Transaction correctness và downstream IOPS |
| **Quá nhiều sự cố đồng thời** | Huy động backup/SME, chia workstream và relief | Coverage alert critical mới, không để một người gánh mọi việc |

### 19.1. Những việc đặc biệt dễ làm sai

- Tăng `ResourceQuota` trong namespace trong khi node pool không còn IP hoặc CPU.
- Giảm CPU requests quá mức để Pod được schedule nhưng peak gây CPU throttling/latency.
- Tăng `limits.memory` mà không kiểm tra node memory pressure.
- Scale ứng dụng tăng 3 lần khi database đã hết connection pool.
- Gửi lại cloud API request liên tục sau HTTP 429.
- Cho phép vô hạn retry thanh toán không idempotent.
- Xóa Pod/PVC stateful để lấy lại “pod-count quota”.
- Chuyển traffic toàn bộ sang AZ còn lại chưa đủ headroom.
- Tắt rate limiter hoặc APF toàn cục để có thêm throughput tức thời.
- Xóa logs/event hoặc làm hỏng bằng chứng chỉ để “giảm disk usage”.

## 20. Cấu hình giả lập và các guardrail

Ví dụ sau là **pseudo-YAML cho mục đích đào tạo**, không phải cú pháp triển khai trực tiếp trên Kubernetes, Alertmanager, cloud hoặc gateway.

~~~yaml
# PSEUDO-POLICY ONLY — KHÔNG áp dụng trực tiếp production.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
support: "24x7"

detection:
  user_sli: [transaction_success, p95_latency, correctness]
  platform_signals:
    - namespace_resourcequota_used_hard
    - controller_failedcreate_and_admission_reject
    - pod_failedscheduling_by_reason
    - node_allocatable_requests_and_runtime_pressure
    - pod_ip_pool_and_node_pod_limit
    - pvc_and_volume_attach_health
    - hpa_desired_vs_available_replicas
    - cloud_quota_vs_zone_capacity
    - cloud_and_kubernetes_api_429_and_latency
  distinguish_source_of_http_error: true

escalation:
  route_to_qualified_primary_and_backup: true
  no_ack_follows_approved_timer: true
  functional_routes: [platform, cloud, network, storage, service_owner]
  authority_approval_for: [quota_expansion_cost, dr_risk, data_loss_tradeoff]
  activate_incident_command_by_impact: true

diagnostics:
  confirm_cluster_namespace_account_region: true
  prefer_read_only_evidence: true
  use_time_zoned_event_and_request_ids: true
  record_conflicting_hypotheses: true

mitigation:
  bounded_retry_and_jitter: true
  preserve_idempotency_for_mutating_operations: true
  avoid_uncontrolled_mass_scale_or_restart: true
  verify_capacity_in_surviving_zones: true
  protect_quorum_fencing_and_volume_writer: true
  require_operator_approval_stop_condition_rollback: true

recovery:
  verify_user_transaction_and_data_correctness: true
  verify_replica_capacity_and_critical_alerting: true
  reconcile_open_queue_and_cloud_operations: true
  require_owner_for_followup: true
~~~

### 20.1. Decision logic ở mức khái niệm

~~~text
if customer_impact_is_significant:
    activate incident coordination per severity policy

identify rejected_or_stalled_step:
    admission? -> inspect quota, LimitRange, RBAC, policy
    scheduler? -> inspect per-node requests, affinity, topology, PVC
    runtime? -> inspect memory/disk/PID, CNI, CSI, logs
    cloud provisioning? -> inspect quota, rate limit, AZ capacity
    data plane? -> inspect LB, application, DB, retries, SLI

for each candidate mitigation:
    confirm owner, authority, blast radius, guardrail and rollback
    verify no stateful writer or data correctness hazard
    record baseline and perform scoped change if authorized
    observe user SLI and downstream effects

before declaring recovered:
    verify end-to-end journey, data, backlog, redundancy and capacity
    preserve owners for remaining work
~~~

Pseudocode này không thay thế **runbook sản phẩm, severity policy hoặc cơ chế quản trị thay đổi**.

## 21. Case study: Checkout API cao điểm, nhiều giới hạn cùng phát tác

**Bối cảnh giả định:** Checkout API production phục vụ ba AZ. Vào một đợt tăng tải, HPA tăng `desiredReplicas` để đáp ứng lưu lượng. Cluster Kubernetes và cloud provider dùng quota/resource pools riêng. Các giá trị thời gian, tên và số liệu đều **hư cấu để giảng dạy**.

### 21.1. Timeline

| Giờ ICT | Sự kiện quan sát | Nhận định và hướng xử lý |
| --- | --- | --- |
| **14:05** | Checkout success giảm, latency tăng | Page primary, xác minh khách hàng và severity |
| **14:07** | HPA muốn tăng từ 10 lên 18 replicas | Nhu cầu scale được controller nhận diện, chưa chứng minh có capacity |
| **14:09** | ReplicaSet event `FailedCreate: exceeded quota requests.cpu` | Platform kiểm tra namespace quota và owner |
| **14:11** | Một số Pod đã tạo Pending với `Insufficient cpu` | Scheduler thiếu requests/placement trên node hợp lệ |
| **14:13** | Node autoscaler cố tạo VM mới ở AZ B | Đối chiếu node group, subnet, quota, AZ capacity |
| **14:15** | Cloud API có nhiều HTTP 429 trong thao tác tạo resource | Giảm loop/concurrency, SDK retry có giới hạn; chưa kết luận cloud vCPU quota |
| **14:18** | Subnet AZ B gần hết IP; CNI cấp IP không thành công cho một số Pod | Gọi Network/Platform, kiểm tra IPAM |
| **14:21** | IC phân workstream Platform, Cloud, Network, Service/Data | Một nguồn sự thật, quyết định theo tác động |
| **14:25** | App retry khi checkout timeout làm DB connection tăng | Service/Data owner chuẩn bị backpressure và idempotency |
| **14:30** | Điều chỉnh traffic/workload không thiết yếu theo policy, giảm áp lực tạm | Theo dõi SLI, queue, transaction correctness |
| **14:38** | Quota được xử lý theo phê duyệt; node/capacity hợp lệ ở vùng phù hợp | Không coi quota increase là đã giải quyết tất cả |
| **14:45** | Replica đủ capacity qua các tầng; SLI cải thiện | Mitigated, tiếp tục quan sát data/backlog |
| **15:15** | Đối soát transaction, queue và capacity đạt tiêu chí giả định | IC cân nhắc recovered theo policy |
| **Sau sự cố** | Review quota, HPA, IPAM, API retry và runbook | Action items có owner, deadline và drill |

### 21.2. Những nút nghẽn độc lập

1. **ResourceQuota:** không cho tạo đủ object mới.
2. **Node allocatable:** những Pod được tạo không có node thích hợp.
3. **IPAM/subnet:** node tạo được vẫn có thể không cấp IP cho Pod.
4. **Cloud API rate:** thao tác tăng tài nguyên bị chặn/giãn tiến độ.
5. **Downstream DB:** retry từ ứng dụng tăng connection demand.

Nếu chỉ tăng quota mà **không xử lý IP/CNI hoặc rate limit**, Pod mới có thể vẫn không Ready. Nếu chỉ giảm retry mà không phục hồi capacity, checkout vẫn có nguy cơ latency cao.

### 21.3. Ma trận công việc

| Workstream | Owner | Bằng chứng cần đưa lại cho IC |
| --- | --- | --- |
| **User impact / application** | Checkout owner | SLI, transaction success, retry, business risk |
| **Kubernetes quota/scheduler** | Platform SRE | `used/hard`, `FailedCreate`, `FailedScheduling`, placement |
| **Cloud capacity/API** | Cloud liaison | Provider error code, quota scope, rate, AZ alternative |
| **Network/IPAM** | Network SME | Free subnet IP, CNI errors, IP allocation, route |
| **Database/queue** | Data SME | Connection pool, I/O, queue, idempotency, duplicates |
| **Command/communications** | IC + comms | Quyết định, timeline, stakeholder update, owner sau ca |

### 21.4. Nhánh A: 429 đến từ public API gateway

Nếu HTTP 429 là **phản hồi dành cho khách hàng** do rate limit, không được giả định cloud API quản trị bị throttle. Cần xem rate policy theo tenant, request IDs, mức ảnh hưởng kinh doanh và khả năng điều tiết. Thay đổi throttling ở gateway phải bảo vệ **fairness và downstream**, không tắt chặn toàn cục.

### 21.5. Nhánh B: quota cloud còn nhưng AZ hết capacity

Nếu API trả `insufficient capacity` ở AZ B, tăng service quota có thể **không tạo được instance**. Đội có thể đề xuất dùng node group ở AZ A/C hoặc instance type tương đương **chỉ khi** subnet, storage locality, data residency, saturation và chi phí cho phép.

### 21.6. Nhánh C: HPA metric xấu nhưng hiệu quả scale thấp

HPA tăng replica có thể không giải quyết bottleneck ở database, connection pool hoặc storage IOPS. Nếu mỗi Pod mới tạo thêm nhiều DB connections, **scale-out làm downstream xấu hơn**. Phải đo p95 latency, DB errors và throughput trước/sau, chọn phương án giới hạn concurrency/tối ưu truy vấn nếu phù hợp.

### 21.7. Nhánh D: quota và capacity hồi phục nhưng dữ liệu chưa đúng

Một số client đã retry thao tác thanh toán sau timeout. HTTP success được khôi phục **không chứng minh** không phát sinh giao dịch trùng hoặc hàng đợi mất trạng thái. Data owner phải kiểm chứng idempotency keys, transaction status và backlog trước khi IC tuyên bố recovery đầy đủ.

## 22. Truyền thông, escalation và bàn giao khi sự cố kéo dài

### 22.1. Mẫu thông báo nội bộ

> **[INC-EXAMPLE-420 | ảnh hưởng Checkout API | 14:22 ICT]** Tỷ lệ checkout thành công đang thấp hơn mức mong đợi. Đội đã xác minh một số lần tạo Pod bị giới hạn namespace quota; đồng thời scheduler thiếu capacity tại các node phù hợp và cloud API đang xuất hiện 429. Chưa xác nhận đây là nguyên nhân duy nhất của tác động. IC đã phân công Platform kiểm tra quota/scheduling, Cloud kiểm tra API và capacity, Network kiểm tra IPAM, Service/Data theo dõi giao dịch và retry. Các biện pháp giảm tải đang được đánh giá theo guardrail. Cập nhật tiếp theo tại mốc do IC công bố.

### 22.2. Mẫu đề nghị phê duyệt quota/chi phí

> **[Yêu cầu authority escalation]** Checkout API đang có tác động được xác minh; namespace `payments` hiện sử dụng 7/8 CPU quota và HPA cần thêm replicas. Đề xuất tăng quota có giới hạn **chỉ khi** đủ node/IP/downstream capacity và ngân sách/phân quyền hợp lệ. Lợi ích dự kiến: cho phép controller tạo thêm Pod; **không bảo đảm** scheduler hoặc cloud sẽ cấp được node. Rủi ro: tăng chi phí/saturation, cần mốc review và rollback/change plan. Người đề xuất: technical lead; quyết định: đầu mối được ủy quyền theo policy.

### 22.3. Mẫu bàn giao ca

Người nhận cần có:

- Incident ID, severity, mốc tác động và trạng thái hiện tại của SLI.
- Các giới hạn đã xác minh: quota `used/hard`, nodes/requests, IPAM, cloud API 429 và storage.
- Các giả thuyết **chưa được xác minh** và phép thử kế tiếp.
- Những thay đổi đã phê duyệt/thực hiện, operator, guardrail và stop condition.
- Tình trạng retry, queue/backlog, transaction correctness.
- Primary/backup cho alert mới và người phụ trách mỗi workstream.
- Provider/support case, mốc phê duyệt quota và giờ cập nhật kế tiếp.
- Người nhận **read-back/ACK nhiệm vụ**, người cũ được giải phóng đúng phạm vi.

Không tự chuyển IC hay technical lead chỉ vì schedule primary đổi ca. Hai trách nhiệm phải có bàn giao và người nhận xác nhận.

## 23. Runbook mẫu: quota, API rate và capacity exhaustion

~~~markdown
# Capacity and quota incident runbook — <service/environment>

## A. Incident và impact
- Alert/incident ID, severity, start/snapshot timestamp:
- User-facing SLI, traffic, hành trình lỗi, data risk:
- IC, technical lead, primary/backup, communication channel:
- Điều đã xác minh và chưa xác minh:

## B. Bối cảnh và nguồn sự kiện
- Cluster/context/namespace, account/region/AZ:
- Controller, workload, rollout/HPA:
- Request/operation ID, error code/body từ API:
- Timeline thay đổi và rate/burst traffic:

## C. Kiểm tra namespace admission
- ResourceQuota: tên, hard/used theo resource:
- LimitRange: defaults/min/max/ratio:
- ReplicaSet/Deployment FailedCreate events:
- RBAC/admission khác nếu quota không phải nguyên nhân:

## D. Kiểm tra scheduler/runtime
- Desired vs created vs scheduled vs ready replicas:
- FailedScheduling reason, node allocatable/requests:
- Taint/affinity/topology, quota/PVC:
- Node CPU/memory/disk/PID pressure, Pod slots:
- CNI IPAM/subnet, CSI volume/attach/IOPS:

## E. Kiểm tra cloud/API
- Service quota theo account, region, family:
- AZ actual capacity, subnet/LB/storage limits:
- API provider 429/Throttle, Retry-After, SDK policy:
- Kubernetes API/APF và callers tạo request lớn:
- Phân biệt 403 IAM, admission quota, 429 và 503:

## F. Quyết định giảm thiểu
- Candidate options, user impact và rủi ro:
- Capacity/DB/queue/idempotency guardrail:
- Approval/authority và operator cho từng change:
- Stop condition, rollback, communication cadence:

## G. Xác minh khôi phục
- HPA desired, Pods scheduled/ready, endpoints/LB:
- User SLI, synthetic, transaction correctness:
- Retry, dead-letter, backlog, replication, capacity:
- Quota headroom, API rejection, N-1 redundancy:
- Open work, owner, deadline và failback:

## H. Review sau sự cố
- Failure mode / source evidence / contributing factors:
- Alert/runbook/quotas/autoscaling improvements:
- Drill IDs, người sửa, retest và ngày review:
~~~

### 23.1. Điều kiện dừng khi làm mitigations

Tổ chức cần xác định trước:

- SLI hoặc downstream xấu đi đáng kể sau scale/traffic shift.
- Rủi ro dữ liệu, transaction duplicate hoặc mất quorum xuất hiện.
- Node/zone lành vượt capacity/IOPS hoặc connection pool.
- Cloud operation không có trạng thái xác nhận, nguy cơ tạo resource kép.
- Chi phí/quota vượt thẩm quyền hay vi phạm policy bảo mật.
- Người thực hiện không còn quyền hoặc không có observability đủ để kiểm soát.

Nếu trigger dừng xuất hiện, **dừng/rollback theo runbook** và cập nhật IC; không tiếp tục tăng resource vì “đã gần xong”.

## 24. Ma trận diễn tập và bài test phân biệt giới hạn

Thực hiện trong **staging/sandbox, tabletop hoặc môi trường được phê duyệt**, không tạo resource cloud thật vượt ngân sách hay ép cluster production quá tải để thử.

| ID | Kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| **QT01** | Namespace vượt `requests.cpu` quota khi rollout | Nhận đúng `FailedCreate` và `used/hard`, không nhầm FailedScheduling |
| **QT02** | `pods` object quota đầy | Nhận ra Pod không được tạo dù node còn CPU |
| **QT03** | `LimitRange` áp default request làm vượt quota | Đọc giá trị sau admission và hiểu tác động |
| **QT04** | Thao tác tạo Pod trả 403 do RBAC | Không tăng quota; chuyển quyền đúng tuyến |
| **QT05** | Resource bị admission policy từ chối | Không tắt policy để bỏ qua guardrail |
| **QT06** | Scheduler `Insufficient cpu` | Phân biệt requests/allocatable với utilization |
| **QT07** | Tổng CPU rảnh đủ nhưng phân mảnh theo node | Tính được không node nào phù hợp |
| **QT08** | Hard node affinity thiếu node hợp lệ | Phát hiện constraint, không tăng quota mù quáng |
| **QT09** | Pod có PVC ở AZ không khả dụng | Phát hiện volume topology, không force-detach |
| **QT10** | Node đạt max Pods | Đọc đúng pod-slot limit thay vì CPU |
| **QT11** | CNI không cấp IP cho Pod mới | Xác minh IPAM/subnet theo AZ |
| **QT12** | Node MemoryPressure và OOMKilled | Phân biệt node pressure với per-container limit |
| **QT13** | Node DiskPressure do ephemeral storage | Không xóa nhầm PV/log bằng chứng |
| **QT14** | Inode đầy nhưng `df -h` còn dung lượng | Kiểm tra `df -i` và chính sách cleanup |
| **QT15** | CSI attach limit đạt | Phát hiện giới hạn volume count/driver |
| **QT16** | PVC Bound nhưng I/O bị throttle | Kiểm tra storage latency/IOPS, không coi Bound là khỏe |
| **QT17** | Cloud vCPU quota bị vượt | Xác định account/region/family, approval tăng quota |
| **QT18** | Provider quota còn nhưng AZ hết VM capacity | Không nhầm quota với available inventory |
| **QT19** | Cloud API trả HTTP 429 | Xác minh caller/Retry-After, bounded retry có jitter |
| **QT20** | Cloud API trả 403 IAM | Không kết luận throttle hoặc quota |
| **QT21** | Retry ngay làm 429 nhiều hơn | Retry budget/backpressure ngăn amplification |
| **QT22** | `Retry-After` là HTTP-date | Client diễn giải đúng định dạng, không hiểu nhầm mili-giây |
| **QT23** | `Retry-After` thiếu | Bounded backoff policy hoạt động, không spam |
| **QT24** | K8s API 429 do APF/control-plane pressure | Phân biệt với business API 429 |
| **QT25** | Operator polling liên tục vào K8s API | Xác định request source, sửa loop và kiểm chứng |
| **QT26** | HPA desired tăng nhưng ReplicaSet FailedCreate | Không nhầm desired với Pod thực |
| **QT27** | Pod mới Pending do quota đã được sửa nhưng node thiếu | Tìm nút nghẽn tiếp theo, không báo recovered sớm |
| **QT28** | Autoscaler không thể tạo node do subnet IP cạn | Kiểm tra CNI/cloud network/capacity |
| **QT29** | Một AZ mất làm zone còn lại quá tải | Tính N-1 headroom và giảm tải có guardrail |
| **QT30** | Tăng app Pod khiến database connection bão hòa | Theo dõi downstream, dừng scale nếu xấu |
| **QT31** | Client retry thanh toán sau timeout đã commit | Idempotency và đối soát ngăn trùng giao dịch |
| **QT32** | Cloud create VM timeout nhưng thao tác đã thành công | Kiểm tra operation ID, tránh tạo VM kép |
| **QT33** | Quota tăng nhưng cluster SLI không cải thiện | Đánh giá scheduler/network/data plane, không đóng sớm |
| **QT34** | Hai Sev1 đồng thời, primary đang bận | Backup nhận alert mới, IC phân tải |
| **QT35** | Incident kéo dài qua ca trực | Bàn giao quota/operation/ticket với ACK, giữ coverage |
| **QT36** | Monitoring trong cluster hết capacity | Sử dụng synthetic ngoài failure domain |
| **QT37** | API route trả 429 do policy theo tenant | Không gỡ bảo vệ chống lạm dụng toàn cục |
| **QT38** | Alert resource 90% nhưng còn nhiều ngày xử lý | Chuyển đúng kênh/ticket theo impact và trend |
| **QT39** | HTTP 5xx giảm nhưng queue retry chưa đối soát | Chỉ ghi mitigated, recovery còn data work |
| **QT40** | Rollback/change làm SLI xấu hơn | Guardrail dừng hành động, ghi timeline và review |

### 24.1. Điều phải lưu từ diễn tập

- Kịch bản, môi trường, scope và quy tắc **không làm hỏng production**.
- Timestamp, alert/incident ID, caller/operation ID (đã ẩn dữ liệu nhạy cảm).
- Dữ kiện quota, scheduler, node, IP, storage và cloud API.
- Vị trí phát HTTP 429/403/503; request method, response và retry policy.
- Người nhận alert, IC, workstream owners, vai trò phê duyệt.
- Giả thuyết, phép đối chứng, hành động và guardrail.
- Đo SLI/data/backlog trước và sau.
- Kết quả PASS/FAIL/BLOCKED, ticket sửa, owner và thời điểm retest.

## 25. Chỉ số giám sát và cảnh báo dẫn báo

### 25.1. Bộ chỉ số cân bằng

| Chỉ số | Mục đích | Hạn chế |
| --- | --- | --- |
| **Quota used/hard theo resource** | Thấy namespace/object đang gần giới hạn | % cao chưa chắc cần page ngoài giờ |
| **FailedCreate/quota rejection rate** | Thấy admission từ chối resource | Phải phân biệt quota với RBAC/policy |
| **FailedScheduling theo lý do** | Thấy thiếu CPU/memory/placement | Pod Pending có thể do nguyên nhân khác |
| **Node allocatable - requested** | Đánh giá khả năng đặt workload | Tổng cluster dễ che phân mảnh |
| **Node memory/disk/PID pressure** | Phát hiện evictions/OOM | Không chỉ đo CPU |
| **Pod slots/IP free theo AZ** | Ngăn cạn network capacity | Cần provider/CNI-specific telemetry |
| **PVC/volume attach/IOPS headroom** | Ngăn lỗi dữ liệu/lắp volume | PV Bound không đại diện I/O |
| **HPA desired vs available** | Phát hiện scale không hoàn tất | Desired không phải healthy traffic |
| **Autoscaler unschedulable/scale failures** | Chẩn đoán node provisioning | Đọc cả quota, subnet và API |
| **Cloud service quota remaining** | Lập kế hoạch giới hạn tạo resource | Quota không bằng AZ inventory |
| **API 429 by caller/operation** | Thấy throttle và retry amplification | 429 từ gateway khác 429 provider |
| **APF request queue/rejection** | Đánh giá control-plane overload | Metric names/permission tùy phiên bản |
| **Retry amplification / in-flight requests** | Phát hiện tự tạo bão tải | Cần request ID/idempotency |
| **N-1 service capacity** | Khả năng chịu lỗi một node/AZ | Phải kiểm tra downstream thực tế |
| **User success/latency/correctness** | Đánh giá tác động cuối cùng | Không được thay thế bằng quota % |
| **Time to mitigation/recovery** | Đo hiệu quả incident response | Phân biệt giảm tác động và xác minh dữ liệu |

### 25.2. Alert nên phản ánh thời gian còn lại trước khi cạn

Một tài nguyên dùng 85% nhưng chỉ tăng 1% mỗi tháng khác hoàn toàn tài nguyên tăng 10% mỗi giờ. Cần xem:

- Tốc độ thay đổi trong cửa sổ phù hợp.
- Phần trăm và **đơn vị tuyệt đối còn lại**.
- Thời gian cần xin tăng quota, tạo node, mở subnet hoặc sửa kiến trúc.
- Giờ hỗ trợ và khả năng nguy cơ lan rộng khi một AZ/node mất.
- Tác động người dùng và rủi ro dữ liệu.

Không tự phát page 24×7 chỉ vì một quota đạt ngưỡng % tùy ý, nhưng cũng không đợi hết hẳn capacity mới gọi khi thời gian xin quota có thể dài.

### 25.3. Công thức dẫn báo minh họa

~~~text
quota_remaining = quota_hard - quota_used

estimated_time_to_exhaustion =
    remaining / observed_positive_growth_rate

Chỉ dùng khi:
  - rate > 0 và được đo ở cửa sổ phù hợp,
  - quota scope và đơn vị thống nhất,
  - giả định về tốc độ tăng đủ hợp lý.

N-1 effective capacity =
    total_effective_capacity - capacity_of_selected_failure_domain

N-1 headroom =
    N-1 effective capacity - current_or_forecast_load
~~~

Đây là **ước lượng vận hành**, không phải bảo đảm tương lai. Khi có release hoặc traffic spike, tốc độ thay đổi không tuyến tính; cần kịch bản cao điểm và alert trên **thời gian hành động thực tế**.

## 26. Postmortem không đổ lỗi và hành động cải tiến

### 26.1. Chuỗi nhân quả nên được dựng như thế nào?

Ví dụ:

~~~mermaid
flowchart LR
    A["Traffic tăng / thay đổi hành vi"] --> B["HPA cần nhiều Pod hơn"]
    B --> C["Quota namespace gần trần"]
    C --> D["Một phần Pod không tạo được"]
    D --> E["Node còn lại bị quá tải"]
    E --> F["User SLI và retry xấu đi"]
    F --> G["Cloud/API calls và DB load tăng"]
    G --> E
    H["Thiếu rehearsal/quota headroom"] -. "Điều kiện khuếch đại" .-> C
    I["Retry không có budget"] -. "Điều kiện khuếch đại" .-> G
~~~

Một postmortem tốt không ghi “kỹ sư quên tăng quota”. Thay vào đó hỏi:

1. Vì sao giới hạn quota không được nhìn thấy trước khi traffic tăng?
2. Có alert **time-to-exhaustion** hoặc health check cho cloud quota/IP pool không?
3. Capacity model có kiểm tra peak traffic và mất một AZ?
4. Quota/requests được đặt theo cơ sở nào, có owner và lịch review?
5. Provider API retry có backoff/jitter, idempotency và request budget không?
6. Runbook có phân biệt `FailedCreate`, `FailedScheduling` và 429 không?
7. Có cơ chế giảm tải an toàn và chăm sóc giao dịch đã timeout không?
8. Primary/backup/SME được route đúng, có đủ quyền và thời gian nghỉ không?
9. Những thay đổi nào làm giảm ảnh hưởng hoặc tạo rủi ro, và vì sao quyết định khi đó có vẻ hợp lý?
10. Có thể tự động kiểm thử những failure mode này trước peak/release thế nào?

### 26.2. Hành động cải tiến có kiểm chứng

| Phát hiện | Hành động | Bài test xác minh |
| --- | --- | --- |
| Quota gần trần nhưng không ai theo dõi | Dashboard/alert quota used/hard và review capacity | QT01 + test time-to-exhaustion |
| Rollout surge cần Pod nhưng không có headroom | Tính quota + scheduler capacity trước deploy | QT15/rollout thiếu capacity |
| CNI hết IP chỉ ở một AZ | Báo IP free theo subnet/zone, kiểm tra node group scale | QT11/QT28 |
| Provider API bị retry loop | Backoff/jitter + retry budget + idempotency | QT19–QT23/QT32 |
| HPA scale làm DB bão hòa | Rà soát pool/limits, load test end-to-end | QT30 |
| Quota increase cần phê duyệt quá chậm | Chuẩn hóa authority escalation và capacity buffer | Tabletop Sev1 xin quota |
| Nhiều alert khác nhau nhưng không rõ nguyên nhân | Correlate HPA, ReplicaSet, scheduler và cloud events | QT26–QT27 |
| Không ai theo dõi đối soát timeout | Rõ data owner, runbook idempotency và queue reconciliation | QT31/QT39 |

## 27. Bài thực hành tổng hợp: tìm nút nghẽn chính và nút nghẽn thứ cấp

### 27.1. Dữ liệu giả định

Checkout API production gặp peak traffic. Thông tin sau được ghi cùng thời điểm:

| Trường | Giá trị |
| --- | --- |
| HPA desired replicas | 18 |
| Deployment available replicas | 10 |
| Namespace CPU quota | `used 7 / hard 8 CPU` |
| Pod request | `500m CPU, 512Mi RAM` |
| Namespace `pods` quota | `used 18 / hard 20` |
| Pod mới Pending | 3 Pod với `FailedScheduling: Insufficient cpu` |
| ReplicaSet FailedCreate | Có sự kiện `exceeded quota` |
| AZ B Pod IP pool | 0 IP còn |
| Cloud VM quota | Còn 20 vCPU được phép cấp |
| Cloud API | HTTP 429 cho một số operations tạo VM |
| Backend DB | Connection pool gần giới hạn; retry tăng |
| User-facing SLI | Checkout success 78%; giao dịch retry cần đối soát |

### 27.2. Câu hỏi

1. Có thể tạo thêm tối đa mấy Pod theo **CPU quota**, nếu không đổi bất kỳ object nào?
2. Có thể tạo thêm tối đa mấy Pod theo **pods object quota**?
3. Từ hai quota trên, suy ra có bao nhiêu Pod mới **chắc chắn Running** được không?
4. Vì sao `FailedCreate` và `FailedScheduling` không phải cùng một lỗi?
5. Khi namespace CPU quota được tăng nhưng Pod vẫn Pending, kiểm tra tầng nào?
6. Vì sao AZ B hết IP khiến Pod không chạy dù có node và CPU?
7. Cloud còn 20 vCPU quota nghĩa là có thể tạo ngay 20 vCPU ở AZ B không?
8. HTTP 429 của cloud API cần xử lý khác gì HTTP 429 của Checkout gateway?
9. Vì sao tăng từ 10 lên 18 Pod có thể khiến database **xấu hơn**?
10. Đề xuất ba cách giảm tác động với guardrail.
11. Ai có quyền tăng quota/cloud chi phí và ai theo dõi dữ liệu giao dịch?
12. Khi checkout success phục hồi, cần xác minh gì trước khi kết luận recovered?
13. Viết một thông điệp cập nhật stakeholder tách rõ điều biết/chưa biết.
14. Nếu xảy ra Sev1 độc lập khi primary đang ứng phó, ai nhận alert?
15. Đề xuất tối thiểu bốn test case để giảm khả năng lặp sự cố.

### 27.3. Gợi ý lời giải

**Câu 1:** CPU quota còn 1 CPU; một Pod request 0,5 CPU → **tối đa 2 Pod** theo CPU quota.

**Câu 2:** `20 - 18 = 2 Pod` theo object quota.

**Câu 3:** Không. Tối đa **hai Pod được admission** theo hai giới hạn này nếu điều kiện khác không thay đổi; các Pod còn có thể bị scheduler/CNI/CSI/image/readiness chặn.

**Câu 4:** `FailedCreate` do admission từ chối object, còn `FailedScheduling` là Pod đã tồn tại nhưng chưa tìm được node đáp ứng.

**Câu 5:** Kiểm tra node allocatable theo requests, node pressure, taints/affinity/topology, quotas khác, storage/PVC, IPAM và autoscaler.

**Câu 6:** Pod cần network sandbox/IP theo CNI; hết địa chỉ IP hoặc giới hạn IP/node có thể chặn dù CPU còn. Đọc CNI events và subnet telemetry theo AZ.

**Câu 7:** Không. Quota là quyền sử dụng; AZ có thể hết instance capacity, subnet/IP hoặc cloud API bị rate-limit.

**Câu 8:** Phải xác định endpoint và caller. Cloud management 429 ảnh hưởng provisioning và cần bounded retry/concurrency theo provider; Checkout gateway 429 ảnh hưởng client và contract/fairness, cần kiểm tra chính sách traffic/ứng dụng.

**Câu 9:** Mỗi replica có thể mở pool DB, tăng retry/connections; nếu database đã quá tải thì scale front-end làm I/O/concurrency xấu hơn.

**Câu 10:** Giảm tải không cốt lõi theo policy, áp backpressure/retry budget, điều phối node/traffic sang vùng đủ capacity, tăng quota đúng quyền khi đã xác minh. Mọi giải pháp phải bảo vệ idempotency, dữ liệu và SLI.

**Câu 11:** Người được ủy quyền theo quy định quản trị chi phí/quota; IC điều phối, technical lead lập phương án; Data/Payment owner kiểm tra transaction và backlog.

**Câu 12:** SLI success/latency, synthetic end-to-end, retry idempotency, giao dịch trùng/mất, queue, capacity dự phòng, routing và các operation cloud còn dở. Việc tồn có owner.

**Câu 13:** “Checkout API đang có tỷ lệ thành công thấp hơn mức mong đợi. Đã xác minh thiếu năng lực tạo/đặt Pod và xuất hiện giới hạn quota; chúng tôi đang kiểm tra đồng thời IPAM, cloud API và database. Chưa xác định tất cả là cùng một nguyên nhân. Đội đang giảm tác động có kiểm soát; cập nhật tiếp theo theo lịch IC.”

**Câu 14:** Backup hoặc responder bổ sung theo lịch/tuyến khẩn cấp nhận và ACK luồng mới; IC điều phối nguồn lực, không suppress critical mới.

**Câu 15:** Chọn QT01/02/06/11/17/19/26/30/31/39 hoặc tương đương: phải bao gồm cả **admission, scheduling, IP/API rate và dữ liệu**.

### 27.4. Tiêu chí đạt

- Phân biệt đúng **quota được cấp, API rate và capacity thật**.
- Tính đúng giới hạn theo đơn vị, nhưng không suy ra Pod Running từ quota.
- Phân tách `FailedCreate` và `FailedScheduling`.
- Nhận ra giới hạn theo AZ/network/storage và bottleneck thứ cấp.
- Có mitigation với operator, quyền, guardrail và rollback.
- Không retry không giới hạn hoặc phá idempotency/dữ liệu.
- Giữ IC/escalation/backup và xác minh phục hồi người dùng.

## 28. Checklist trực vận hành khi gặp quota/API/capacity incident

### Nhận diện và định vị lỗi

- [ ] Có alert/incident ID, người ACK, severity, snapshot timestamp.
- [ ] SLI, hành trình người dùng, dữ liệu và phạm vi ảnh hưởng đã được xác minh.
- [ ] Xác định đúng cluster/context, namespace, cloud account/project, region/AZ.
- [ ] Biết **nguồn phát** của 403/429/503/timeout và request ID.
- [ ] Đã phân biệt quota admission, scheduler, node pressure, IP, storage và cloud API.
- [ ] Đã xem `ResourceQuota used/hard` và `LimitRange`, không nhầm quota với utilization.
- [ ] Đã đối chiếu HPA desired, ReplicaSet FailedCreate, Pod Pending và available replicas.
- [ ] Có dữ liệu requests, allocatable theo node và constraints/fragmentation.
- [ ] Đã kiểm tra Pod slots, IP/CNI, PVC/CSI, disk/PID và zone capacity.
- [ ] Đã kiểm tra cloud quota **và** khả năng cấp phát AZ thực tế.
- [ ] Đã phân tích `Retry-After`, rate/burst/concurrency và retry amplification.

### Điều phối và an toàn

- [ ] IC, service owner, Platform/Cloud/Network/Storage SMEs có vai trò rõ khi incident yêu cầu.
- [ ] Quota/chi phí/rủi ro vượt quyền được chuyển đúng authority.
- [ ] Không tăng quota/scale không kiểm soát trước khi kiểm tra downstream.
- [ ] Retry/backoff/jitter có budget; operation thay đổi trạng thái có idempotency.
- [ ] Không hạ requests/giới hạn bảo mật hoặc tắt rate limiter toàn cục khi chưa đánh giá.
- [ ] Không force-delete stateful Pod/volume để “giải phóng quota”.
- [ ] Mỗi thay đổi có một operator, approval, guardrail, stop condition và rollback.
- [ ] Không đánh thức quá nhiều người vì alert trùng nhưng vẫn giữ đường Sev1 và no-ACK.
- [ ] Nếu kéo dài qua ca, có handover/read-back và relief theo chính sách.

### Xác minh khôi phục và cải tiến

- [ ] Pod được admission, schedule, tạo network/volume, Ready **và** route đúng.
- [ ] SLI, synthetic, latency và correctness của giao dịch đạt tiêu chí.
- [ ] Database/queue/backlog và retry trùng/mất đã được đối soát.
- [ ] Headroom quota, node, IP, storage và API request đủ cho tình huống tiếp theo.
- [ ] Không còn cloud operation chưa biết thành công/thất bại.
- [ ] Người có thẩm quyền xác nhận recovery; open work có owner/hạn.
- [ ] Alert dẫn báo/forecast, test quota exhaustion và runbook được cập nhật.
- [ ] Postmortem ghi điều kiện hệ thống và bài học, không đổ lỗi cá nhân.

## Tổng kết

Giới hạn quota, hạn mức API và cạn tài nguyên cụm là **ba nhóm vấn đề liên quan nhưng không tương đương**. Quota quyết định một phạm vi được phép tiêu thụ bao nhiêu; API rate limiting kiểm soát tốc độ hoặc độ đồng thời của thao tác; còn capacity thực tế phụ thuộc từng node, AZ, subnet, network, storage và backend. Một workload có thể đi qua nhiều nút nghẽn nối tiếp, từ **admission → scheduler → CNI/CSI → cloud API → data plane**.

Ứng phó đáng tin cậy là **đo tác động → tìm đúng nguồn lỗi và hạn mức đang ràng buộc → kiểm tra dữ liệu/quyền/khả năng chịu tải → điều phối Incident Command → giảm thiểu có guardrail và retry an toàn → xác minh SLI, transaction, backlog và redundancy → cập nhật runbook/postmortem không đổ lỗi**. Khi luyện các kịch bản quota đầy, API 429, scheduler thiếu capacity và cạn IP/volume, đội vận hành sẽ nhận diện bottleneck nhanh hơn mà không làm sự cố nghiêm trọng thêm bởi những thao tác scale hoặc retry sai tầng.
