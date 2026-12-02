# Ứng phó node, máy ảo hoặc vùng hạ tầng không hoạt động

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **sự cố node**, **máy ảo (virtual machine, VM)**, **máy chủ vật lý/hypervisor**, **Availability Zone (AZ)/vùng lỗi**, **region** và **control plane**, tránh suy diễn một triệu chứng thành mất toàn bộ hạ tầng.
- Đánh giá tác động thực tế của sự cố hạ tầng bằng **SLI, hành trình người dùng, dữ liệu và khả năng dự phòng**, thay vì chỉ dựa vào trạng thái `NotReady` hoặc `unreachable`.
- Tổ chức phản ứng theo **Incident Command**, phân vai người điều phối, kỹ thuật, dữ liệu, truyền thông và nhà cung cấp; biết khi nào chuyển cấp chuyên môn hoặc thẩm quyền.
- Chẩn đoán có hệ thống sự khác biệt giữa **host chết**, **mạng bị phân đoạn**, **storage không truy cập được**, **kubelet/runtime lỗi**, **đường quản trị/API không khả dụng** và **zone outage**.
- Chọn các bước giảm thiểu an toàn: hạn chế tác động, chuyển lưu lượng, khôi phục capacity, lập lịch lại workload, xử lý workload có trạng thái hoặc yêu cầu hỗ trợ từ cloud/platform provider.
- Giải thích vì sao **quorum, fencing, topology placement, volume locality, DNS, load balancer và capacity/quota** có thể làm failover không thành công dù còn máy chủ khỏe.
- Xác minh khôi phục bằng chỉ số dịch vụ, trạng thái giao dịch, dữ liệu, backlog và hoạt động sau failover; lập kế hoạch **failback có kiểm soát**.
- Viết runbook, diễn tập failure-domain và tổng kết sự cố theo hướng **không đổ lỗi**, gắn hành động cải tiến với người phụ trách và bằng chứng kiểm chứng.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung gắn chặt với mục tiêu quản lý sự cố từ **phát hiện, phân cấp tác động và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục**, cùng với **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập**. Một node hoặc AZ có thể là tầng kỹ thuật, nhưng **mục tiêu ứng phó vẫn là bảo vệ dịch vụ và dữ liệu người dùng**.

> **Nguyên tắc:** Không được đồng nhất “không nhìn thấy một máy” với “máy chắc chắn đã chết”. Trong các hệ thống phân tán, **mất liên lạc và máy thực sự ngừng chạy có thể nhìn giống nhau**. Quyết định khởi động lại, thay thế, gỡ volume hoặc chuyển vai trò writer phải dựa vào bằng chứng và cơ chế tránh **split-brain, ghi trùng hoặc mất dữ liệu**.

## 1. Mô hình failure domain: node, VM, zone và region

**Failure domain** là tập thành phần có khả năng cùng hỏng do một nguyên nhân chung, ví dụ cùng host, rack, network segment, AZ hoặc region. Xác định đúng phạm vi giúp không thực hiện thao tác lớn hơn mức cần thiết.

### 1.1. Các lớp thường gặp

| Lớp | Ví dụ thành phần | Sự cố điển hình | Phạm vi ảnh hưởng có thể có |
| --- | --- | --- | --- |
| **Process/container** | Payment worker, runtime, container | Crash, OOM, deadlock | Một pod/process; có thể lan nếu không có replica |
| **Node/worker** | Kubernetes worker, bare-metal node | Host unreachable, kubelet ngừng hoạt động, kernel panic | Nhiều pod, volume hoặc daemon trên cùng node |
| **VM/instance** | Cloud VM/guest OS | Instance stopped, host failure, guest filesystem read-only | Dịch vụ chạy trên VM và dependency gắn với nó |
| **Hypervisor/host** | Host vật lý chứa VM | Lỗi nguồn, host maintenance thất bại | Nhiều VM chia sẻ host |
| **Rack/network segment** | Switch, ToR, subnet, route | Packet loss hoặc mất kết nối tập thể | Nhiều node có thể vẫn chạy nhưng bị cô lập |
| **Availability Zone / zone** | Nhóm hạ tầng có failure domain riêng trong region | Mất network, compute hoặc storage theo AZ | Nhiều node/VM và workload cùng zone |
| **Region** | Tập nhiều zone trong khu vực cloud | Sự cố diện rộng hoặc một dịch vụ region-level | Nhiều AZ; có thể ảnh hưởng control plane chung |
| **Control plane** | Kubernetes API/etcd, cloud management API | Không thao tác quản trị/scale được | Data plane có thể vẫn phục vụ; thay đổi/khôi phục bị hạn chế |
| **Dependency dùng chung** | DNS, IAM, KMS, registry, load balancer, monitoring | Lỗi có triệu chứng giống mất nhiều node/AZ | Nhiều vùng và ứng dụng dù compute khỏe |

Một **zone không nhất thiết tương đương một data center vật lý độc lập tuyệt đối**; định nghĩa và mức cách ly phụ thuộc nhà cung cấp. Không tự tuyên bố hệ thống đa AZ đồng nghĩa đa region hoặc đã có khả năng disaster recovery.

### 1.2. Mất liên lạc khác mất năng lực phục vụ

Hãy tách ba nhận định:

1. **Control plane không quan sát được node:** `kubectl get nodes` hiển thị `NotReady` hoặc `Unknown`.
2. **Ứng dụng không phục vụ được:** người dùng/health check không đi được đến endpoint trên node.
3. **Máy hoặc workload thật sự ngừng chạy:** đã được xác minh bằng nguồn độc lập và cơ chế trạng thái phù hợp.

Ba nhận định **có thể đồng thời đúng nhưng không tương đương**. Khi một node mất kết nối với API server, process ứng dụng có thể vẫn chạy và tiếp tục ghi dữ liệu. Nếu vội tạo writer thứ hai mà không cách ly writer cũ, có thể dẫn tới split-brain.

### 1.3. Sơ đồ phạm vi lỗi

~~~mermaid
flowchart TD
    U["Người dùng / SLI"] --> LB["DNS, API gateway / Load balancer"]
    LB --> A["AZ A: node, VM, workload"]
    LB --> B["AZ B: node, VM, workload"]
    LB --> C["AZ C: node, VM, workload"]
    A --> D["Dịch vụ dữ liệu / quorum / volume"]
    B --> D
    C --> D
    CP["Control plane / IAM / DNS dùng chung"] -. "Quản trị và phụ thuộc" .-> A
    CP -. "Quản trị và phụ thuộc" .-> B
    CP -. "Quản trị và phụ thuộc" .-> C
~~~

Sơ đồ khái niệm cho thấy ba AZ không tự động độc lập khi dùng một control plane, IAM, registry hay cấu hình DNS chung. Cần **bản đồ dependency thật của dịch vụ** trước khi thiết kế phản ứng.

## 2. Tín hiệu phát hiện và điều phải xác minh

### 2.1. Nhóm tín hiệu

| Nguồn | Tín hiệu | Giới hạn |
| --- | --- | --- |
| **User-facing SLI** | Tỷ lệ lỗi, latency, giao dịch thành công, synthetic end-to-end | Xác nhận tác động, nhưng chưa chỉ ra node/AZ gây ra |
| **Kubernetes** | Node `NotReady`, pod `Pending`, `Unknown`, readiness giảm, event volume attach | Control plane hoặc kubelet lỗi có thể làm trạng thái cũ/thiếu |
| **Cloud instance/VM** | Status checks, power state, guest/host health, lỗi network interface | API quản trị có thể không cập nhật kịp hoặc đang outage |
| **Network** | Packet loss, route/DNS resolution, health check theo zone | Một vantage point không đại diện mọi vùng |
| **Load balancer** | Healthy targets, target failures, traffic theo zone/region | LB health check có thể khác hành trình người dùng |
| **Storage** | Volume attach/mount error, read-only filesystem, I/O timeout | Compute khỏe chưa chắc data path khỏe |
| **Cluster data** | Quorum membership, leader election, replication lag, write availability | Không được giả định có thể failover an toàn từ một trạng thái nhìn thấy |
| **Provider status/support** | Thông báo ảnh hưởng hạ tầng, ticket, thông tin xử lý | Status page có thể công bố chậm hoặc thiếu phạm vi riêng của tenant |
| **Thay đổi gần đây** | Deployment, OS patch, CNI update, route, firewall, autoscaling | Tương quan thời gian không tự chứng minh nguyên nhân |

**Tín hiệu đầu tiên là để hình thành giả thuyết**, không để kết luận nguyên nhân. Trong vài phút đầu cần đồng thời xem **tác động khách hàng** và **bằng chứng failure domain**.

### 2.2. Một node `NotReady` có nghĩa gì?

Trong Kubernetes, `Ready=False` thường chỉ node hoặc thành phần trên node báo điều kiện chưa đáp ứng; `Ready=Unknown` thường chỉ control plane không nhận được cập nhật trạng thái trong thời gian mong đợi. Đây là **trạng thái quan sát**, không chứng minh nguyên nhân duy nhất.

Những nguyên nhân có thể gồm:

- Kubelet/container runtime ngừng hoạt động.
- Node quá tải CPU/memory/disk, bị OOM hoặc pressure.
- Lỗi CNI, route, firewall hoặc DNS; network partition.
- Host/VM ngừng chạy, kernel/OS lỗi.
- API server hoặc đường từ node tới API server bị gián đoạn.
- Cloud provider integration không cập nhật trạng thái đúng.
- Storage bị treo làm ứng dụng không sẵn sàng dù node còn trả lời.

Chỉ được tái tạo node khi đã đánh giá **workload đang chạy, volume, network partition, cluster quorum và độ an toàn của replacement**.

### 2.3. Xác minh độc lập

Một giả thuyết “AZ B chết” nên được kiểm tra qua **nhiều nguồn không hoàn toàn cùng phụ thuộc**:

- Có bao nhiêu node/VM ở AZ B bị ảnh hưởng và có node ở AZ A/C tương tự?
- Synthetic check từ ngoài và trong từng zone cho kết quả gì?
- Target của load balancer suy giảm theo AZ nào?
- Network route, DNS, storage, IAM/KMS và control plane có đang dùng chung failure domain?
- Application SLI theo region, endpoint, customer segment và luồng nghiệp vụ có bị ảnh hưởng không?
- Provider có công bố ảnh hưởng, nhưng **service-level evidence** của đội có khớp không?

Nếu không có bằng chứng đủ chắc, ghi rõ **“chưa xác minh zone outage”** và giữ các phương án an toàn tương ứng với mức độ bất định.

## 3. Phân cấp tác động trước khi chọn biện pháp

Một node mất nhưng mọi replica khỏe và không có nguy cơ dữ liệu có thể chỉ là việc vận hành. Một zone mất khiến nhiều khách hàng không giao dịch được có thể là Sev1 theo chính sách.

### 3.1. Ma trận tác động minh họa

| Trạng thái quan sát | Tác động cần đo | Phản ứng gợi ý |
| --- | --- | --- |
| Một node worker unreachable, service vẫn khỏe | SLI, workload singleton, capacity dự phòng | Triage platform; ticket/incident theo policy và rủi ro |
| Một VM duy nhất lưu service critical không đáp ứng | Hành trình khách hàng, RTO, khả năng khôi phục | Page owner và platform, đánh giá severity ngay |
| Nhiều node một AZ mất, traffic có lỗi nhưng còn phục vụ | Tỷ lệ lỗi, latency, headroom, dữ liệu | Kích hoạt phối hợp incident và đánh giá chuyển tải |
| AZ mất, hàng loạt dịch vụ production gián đoạn | Khách hàng, dịch vụ critical, dữ liệu, time-to-recover | Incident Command, phân vai workstream, truyền thông |
| Control plane lỗi nhưng data plane khỏe | Có thể deploy/scale/repair không; nguy cơ nếu node khác hỏng | Đánh giá rủi ro vận hành, tránh kết luận user outage nếu chưa có |
| Quorum dữ liệu mất hoặc có nguy cơ hai writer | Khả năng ghi, consistency, mất/trùng dữ liệu | Bảo vệ dữ liệu, gọi owner chuyên môn, chặn failover không an toàn |
| Cùng lúc nhiều region hoặc dependency dùng chung lỗi | Business continuity, DR, RTO/RPO | Kích hoạt tuyến thẩm quyền và DR policy nếu đủ điều kiện |

Bảng là **mô hình học tập**, không thay thế severity matrix của doanh nghiệp. Nhãn Sev1/Sev2 phải dựa trên chính sách đã công bố, không chỉ số node bị mất.

### 3.2. Những câu hỏi quyết định mức ưu tiên

- Hành trình người dùng nào không hoàn thành? Tỷ lệ và khu vực bao nhiêu?
- Dữ liệu đang được **ghi đúng, ghi trùng, mất hoặc không thể xác minh**?
- Có nguy cơ lan rộng do thiếu capacity, quota hoặc phụ thuộc không?
- Cơ chế tự phục hồi có thực sự diễn ra hay chỉ được giả định?
- Hệ thống đang cần **quyết định ngoài quyền vận hành**: mất dữ liệu chấp nhận được, chi phí failover, gián đoạn tính năng?
- Nếu không hành động thêm trong khung đáp ứng, tác động sẽ tăng như thế nào?

## 4. Tổ chức Incident Command ngay khi vượt ngưỡng

Khi ảnh hưởng lớn hoặc nhiều đội/phụ thuộc cùng tham gia, cần vai trò điều phối thay vì mỗi kỹ sư tự chạy một phương án.

### 4.1. Vai trò

| Vai trò | Công việc chính |
| --- | --- |
| **Incident Commander (IC)** | Khẳng định phạm vi/severity theo policy, phân việc, bảo đảm một nguồn sự thật, nhịp cập nhật |
| **Technical lead (Platform/SRE)** | Kiến trúc ảnh hưởng, điều tra failure domain, lựa chọn giảm thiểu và rủi ro |
| **Workload/service owner** | Xác minh tác động người dùng và kiểm tra chức năng, lỗi nghiệp vụ, rollback ứng dụng |
| **Data/Storage SME** | Quorum, leader, replication, volume, an toàn dữ liệu và điều kiện failover |
| **Network/LB SME** | Route, DNS, LB health, traffic shift và khả năng kết nối theo AZ |
| **Cloud/provider liaison** | Ticket hỗ trợ, incident ID nhà cung cấp, bằng chứng và cập nhật |
| **Communications lead** | Thông tin stakeholder/khách hàng dựa trên dữ kiện đã xác minh |
| **Scribe** | Timeline, quyết định, hành động, owner, kết quả và việc mở |
| **Approver/authority** | Quyết định rủi ro/chi phí/ưu tiên vượt thẩm quyền IC theo policy |

Một người có thể kiêm vai trò trong incident nhỏ. Với zone outage nhiều hệ thống, nên chia workstream để tránh technical lead vừa khắc phục vừa phải cập nhật tất cả bên liên quan.

### 4.2. Trật tự ưu tiên

1. **Bảo vệ dữ liệu và an toàn thay đổi**: tránh double writer, xóa volume hoặc rollback thiếu kiểm soát.
2. **Giảm tác động người dùng** bằng đường ít rủi ro nhất đã kiểm chứng.
3. **Giữ năng lực quan sát và giao tiếp**: dashboard, logs, kênh liên lạc dự phòng.
4. **Khôi phục khả năng vận hành lâu dài**: capacity, autoscaling, quorum, storage, owner.
5. **Xác minh hồi phục thật** trước khi đóng incident hoặc trả lưu lượng về zone.
6. **Bảo đảm người trực không quá tải**, lên kế hoạch relief nếu sự cố kéo dài.

### 4.3. Phân biệt escalation

- **Notification/no-ACK escalation:** primary không nhận alert → backup/tuyến cuối.
- **Functional escalation:** gọi người hiểu cloud network, storage, Kubernetes, database hoặc security.
- **Management/authority escalation:** cần phê duyệt đánh đổi mất dữ liệu, chi phí, resource allocation hoặc thay đổi phạm vi hỗ trợ.
- **Incident Command:** điều phối toàn sự cố, không tự biến IC thành người có mọi quyền kỹ thuật và kinh doanh.

## 5. Quy trình ứng phó ban đầu: từ alert đến bản đồ tác động

Các mốc trong bảng chỉ là **ví dụ tổ chức**, không phải SLA chung. Mức độ khẩn cấp phụ thuộc severity và tốc độ tác động.

| Pha | Mục tiêu | Đầu ra |
| --- | --- | --- |
| **Phát hiện và ACK** | Có người nhận trách nhiệm, phân biệt notification với triage | Alert/incident ID, responder, timestamp |
| **Xác minh tác động** | Hiểu người dùng và dữ liệu đang chịu ảnh hưởng | SLI, journey, region, severity tạm |
| **Khoanh failure domain** | Một node, nhóm VM, network, storage, zone hay dependency chung? | Bản đồ thành phần và giả thuyết, mức tin cậy |
| **Kiểm tra safety** | Quorum, writer, volume, workload stateful, khả năng rollback | Danh sách hành động an toàn và cần phê duyệt |
| **Đề xuất giảm thiểu** | Chuyển tải, phục hồi capacity, route lại hoặc cô lập lỗi | Phương án, rủi ro, người thực thi, guardrail |
| **Thực thi có kiểm soát** | Một operator rõ cho mỗi thay đổi, theo dõi tác động | Change log và chỉ số trước/sau |
| **Xác minh** | Chức năng, dữ liệu, backlog và độ ổn định | Bằng chứng mitigation/recovery |
| **Hậu sự cố** | Failback có kế hoạch, ticket, RCA và runbook | Owner, lịch và điều kiện hoàn tất |

### 5.1. Checklist 5 câu đầu tiên

1. **Dịch vụ nào đang lỗi và người dùng thấy gì?**
2. **Failure domain nào được xác minh, bằng chứng từ đâu?**
3. **Có thành phần stateful, quorum hoặc writer nguy hiểm không?**
4. **Vùng còn lại có đủ capacity và quyền để nhận thêm tải không?**
5. **Ai điều phối, ai thao tác, ai chịu trách nhiệm xác minh và cập nhật?**

Nếu chưa trả lời được câu 2 hoặc 3, nên ưu tiên **quan sát và biện pháp giảm tác động không phá dữ liệu**, thay vì khởi động lại/xóa hàng loạt node.

## 6. Runbook quan sát an toàn cho Kubernetes

Mục này minh họa các lệnh **chủ yếu chỉ đọc**. Cú pháp, khả năng truy cập và quyền cần được kiểm tra theo môi trường thực; không chạy trên cluster không được ủy quyền. Những lệnh được đánh dấu “chỉ đọc” không chủ động thay đổi workload, nhưng việc truy cập logs hay metadata vẫn phải tuân thủ bảo mật dữ liệu.

### 6.1. Xem node, vị trí và tình trạng workload

~~~bash
# Chọn đúng context/cluster trước khi kiểm tra.
kubectl config current-context

# Danh sách node, trạng thái và thông tin tổng quan.
kubectl get nodes -o wide

# Nếu quyền cho phép, xem label zone của node.
kubectl get nodes -L topology.kubernetes.io/zone

# Điều kiện node, taint, capacity, sự kiện liên quan.
kubectl describe node <node-name>

# Pod trên một node bị nghi ngờ.
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# Workload không còn Ready hoặc Pending theo namespace.
kubectl get pods -A -o wide

# Xem sự kiện, ưu tiên thời điểm và object liên quan.
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

**Chú ý:** `kubectl get pods -A` có thể rất nhiều dòng; cần lọc theo service/namespace/zone để xác định phạm vi. Sự kiện Kubernetes có thể bị giới hạn thời gian lưu, API server có thể lỗi; **không xem thiếu event là bằng chứng mọi thứ bình thường**.

### 6.2. Kiểm tra scheduler, controller và volume

~~~bash
# Khả năng có replica sẵn sàng và vị trí phân bố.
kubectl get deployments,statefulsets,daemonsets -A -o wide

# Xem lý do pod không được lập lịch / không Ready.
kubectl describe pod <pod-name> -n <namespace>

# Kiểm tra PVC/PV và storage class theo quyền có sẵn.
kubectl get pvc -A
kubectl get pv
kubectl get storageclass

# Kiểm tra PDB, nếu có.
kubectl get pdb -A

# Danh sách node/zone có tài nguyên (cần metrics API hoạt động).
kubectl top nodes
~~~

Đọc `kubectl top` thất bại có thể do **metrics-server/metrics API** không khả dụng, không chứng minh node không sử dụng tài nguyên. Khi control plane lỗi, cần nguồn quan sát độc lập: metrics từ agent, LB, synthetic check, cloud monitoring hoặc logs tập trung.

### 6.3. Diễn giải output đúng

| Tín hiệu | Khả năng cần kiểm tra | Không nên kết luận ngay |
| --- | --- | --- |
| `Node NotReady/Unknown` | Kubelet, host, network, API server | “VM chắc chắn đã chết” |
| `Pod Pending` sau node lỗi | Thiếu CPU/memory, topology/anti-affinity, PVC, quota | “Chỉ cần restart pod” |
| `ContainerCreating` lâu | Image pull, CNI, volume attach/mount | “Ứng dụng crash” |
| `CrashLoopBackOff` | Config, dependency, startup, lỗi ứng dụng | “Node cần xóa” |
| `Pod Running` nhưng service 5xx | Readiness, dependency, LB route, ứng dụng | “Hệ thống đã khôi phục” |
| `PVC Pending` hoặc mount lỗi | StorageClass/zone/volume topology, attach controller | “Có thể gắn vào node khác bất kỳ” |
| PDB chưa đạt | Khả năng cho phép **voluntary eviction** | “PDB bảo vệ tuyệt đối khi node mất” |
| Cluster API timeout | Control plane hoặc network tới API | “Mọi ứng dụng trên cluster đã chết” |

### 6.4. Về PDB, taint và eviction

- **PodDisruptionBudget (PDB)** chủ yếu kiểm soát một số **gián đoạn chủ động (voluntary disruptions)** như thao tác eviction qua API; nó **không ngăn phần cứng node hỏng**.
- Node controller có thể gắn taint khi node không sẵn sàng; việc di dời pod, thời gian chờ và hành vi có thể khác nhau theo **phiên bản Kubernetes, taint/toleration và cấu hình cluster**.
- Không khẳng định mọi pod tự động chuyển sang node khác sau một thời hạn cố định. Với workload stateful, volume topology, node affinity, quota, scheduler hoặc cơ chế controller có thể ngăn việc thay thế.
- **DaemonSet/static pod**, process bên ngoài Kubernetes và dịch vụ gắn host có vòng đời khác Deployment thông thường.

## 7. Chẩn đoán node bị mất hoặc không sẵn sàng

### 7.1. Tách “node hỏng” và “node không liên lạc được”

Một node có thể không gửi heartbeat vì:

- OS/kernel crash, VM bị stop, host vật lý gặp lỗi.
- Network interface, route, firewall, CNI hoặc network partition.
- Kubelet/container runtime lỗi, disk full, memory pressure.
- API server/control plane không nhận cập nhật dù ứng dụng vẫn phục vụ.
- DNS hoặc chứng chỉ/xác thực node gặp vấn đề.
- Chỗ lưu dữ liệu bị treo, gây lỗi dây chuyền ở kubelet và container runtime.

**Bằng chứng nên ghép từ** trạng thái cloud VM, host OS, network telemetry, LB target, node condition, storage và SLI.

### 7.2. Lệnh quan sát OS/VM (khi có quyền)

~~~bash
# Quan sát từ hệ điều hành guest nếu kết nối được và có quyền.
date -Is
uptime
df -h
free -h
ip -brief address
ip route

# Thông tin dịch vụ và log kubelet (nếu có systemd và kubelet).
systemctl status kubelet --no-pager
journalctl -u kubelet --since "30 minutes ago" --no-pager

# Các lỗi kernel/I/O gần đây (có thể cần đặc quyền).
journalctl -k --since "30 minutes ago" --no-pager
~~~

Lệnh là ví dụ cho Linux/systemd; hệ điều hành hoặc hạ tầng khác có cách kiểm tra tương đương. **Không SSH vào máy nghi bị cô lập để chạy lệnh thay đổi** khi chưa đánh giá quyền và nguy cơ split-brain. Nếu không thể truy cập, đừng thử đăng nhập vô hạn; sử dụng telemetry và cơ chế cứu hộ chính thức.

### 7.3. Ma trận chọn cách tiếp tục

| Bằng chứng | Hướng điều tra tiếp | Biện pháp thường phù hợp khi đã được xác minh |
| --- | --- | --- |
| Một node mất, các node khác khỏe, ứng dụng có replica | Node/VM health, workload placement | Cho cơ chế controller thay workload ở nơi đủ capacity, kiểm tra LB |
| Nhiều node cùng subnet mất | Switch, route, firewall, DNS, security control | Gọi network/platform SME; tránh restart tất cả node |
| Node khỏe nhưng pod không schedule | Resource, taint, affinity, quota, PVC | Bổ sung capacity hợp lệ hoặc sửa ràng buộc đã xác định |
| Container chạy nhưng LB mark unhealthy | Readiness, port, network policy, app dependency | Sửa đường phục vụ và xác minh user journey |
| Stateful pod mắc kẹt ở node/volume | Volume attach, fencing, leader/quorum, topology | Dùng runbook data-specific, không force-detach tùy tiện |
| API server không hoạt động nhưng data plane còn phục vụ | Control-plane recovery, external monitoring | Giữ trạng thái đang phục vụ, hạn chế thay đổi, nâng cấp sự cố khi cần |

### 7.4. Những thao tác phải xem như thay đổi có rủi ro

- `kubectl drain`, `kubectl delete node`, xóa pod StatefulSet.
- Force-delete pod đang gắn volume có khả năng vẫn có writer chạy.
- Reboot VM/node, thay image, terminate instance hoặc thay autoscaling group.
- Force-detach/reattach volume, xóa PVC/PV hoặc sửa reclaim policy.
- Đổi cluster membership, bầu leader thủ công, điều chỉnh quorum.
- Cắt traffic hoặc đổi DNS trên diện rộng.

Các thao tác này **không phải bước chẩn đoán mặc định**. Chỉ thực hiện sau khi xác minh failure mode, có runbook hoặc phê duyệt theo chính sách, một operator chịu trách nhiệm và khả năng quan sát/rollback thích hợp.

## 8. Ứng phó máy ảo và host hạ tầng không hoạt động

Sự cố VM có thể nằm ở **guest OS**, **host vật lý/hypervisor**, **boot disk**, **network interface**, **storage backend** hoặc **nền tảng quản trị**.

### 8.1. Kiểm tra theo lớp

| Lớp | Câu hỏi | Nguồn bằng chứng |
| --- | --- | --- |
| **Cloud/virtualization control plane** | Instance có được báo running/stopped? API có hoạt động? | Instance status, audit/change event |
| **Host/system health** | Host bị lỗi hay đang maintenance? | Provider health, host telemetry, support case |
| **Guest OS** | OS boot, kernel, system services và filesystem có bình thường? | Console/log/agent theo quyền |
| **Network** | IP, route, security group/firewall, load balancer target có kết nối? | Network flow/health checks, packet loss |
| **Storage** | Boot/data volume có attach, mount và I/O được? | Volume health, controller events, filesystem logs |
| **Application** | Dịch vụ trên VM có nhận request và ghi dữ liệu đúng? | SLI, synthetic, logs, transaction test |
| **Replication/cluster** | Có máy dự phòng thực sự và cơ chế failover an toàn? | Cluster membership, replication, leader/writer |

### 8.2. Khi nào thay VM có thể an toàn?

Thay thế instance tương đối đơn giản **khi nó không mang trạng thái độc nhất**, có immutable image/config được quản lý, dữ liệu nằm ở hệ thống có replication phù hợp, và load balancer/scheduler biết rút target lỗi.

Ngược lại, với VM chứa:

- Database primary hoặc filesystem có ghi.
- Stateful service sử dụng IP/host identity cố định.
- Local ephemeral data chưa replicate.
- License hoặc secret gắn với machine identity.
- Storage có yêu cầu single-writer.

Phải theo **runbook riêng cho trạng thái, membership, dữ liệu và fencing** trước khi tạo hoặc gắn VM thay thế. **Không kết luận snapshot backup sẽ bảo đảm khôi phục mọi giao dịch mới nhất**; cần xem RPO thực tế.

### 8.3. Đường quản trị không dùng được không đồng nghĩa VM không phục vụ

Khi cloud API không trả lời nhưng LB vẫn chuyển request thành công:

- Ưu tiên **giữ data plane ổn định**.
- Tạm tránh lệnh thay đổi cần control plane cho đến khi xác minh.
- Theo dõi headroom, replica và thời gian chịu rủi ro nếu một VM khác lỗi.
- Gọi platform/provider liaison để cập nhật phạm vi management-plane outage.
- Xác định phương án nếu phải khôi phục trong khi API không khả dụng; không giả định có thể autoscale.

Đây có thể là **incident về khả năng quản trị và resilience** dù người dùng chưa thấy lỗi.

## 9. Khi một Availability Zone bị ảnh hưởng

**AZ outage** có thể không hoàn toàn “đen”: compute vẫn hoạt động nhưng network, storage hoặc một dịch vụ quản lý theo zone bị lỗi. Vì vậy khái niệm “mất zone” cần gắn với **loại tài nguyên bị ảnh hưởng**.

### 9.1. Kiểm tra bản đồ triển khai

| Thành phần | Câu hỏi quan trọng |
| --- | --- |
| **Workload replicas** | Pod/VM có thật sự phân tán qua AZ hay cùng dồn vào một AZ? |
| **Load balancer/ingress** | Có target khỏe ở AZ còn lại; LB/DNS có khả năng điều hướng? |
| **Auto scaling / scheduler** | Node group có mở rộng được ở AZ khác, quota còn đủ? |
| **Capacity headroom** | Nếu mất một AZ, vùng còn lại có chịu tải thật không? |
| **Persistent storage** | Volume có giới hạn zone, replication và attach constraints gì? |
| **Database** | Quorum/leader/writer, location của replica và lag ra sao? |
| **Identity/key management** | Phụ thuộc IAM/KMS hoặc endpoint dùng chung có hoạt động? |
| **Service discovery/DNS** | Endpoint, TTL, cache và health probe có cập nhật đúng không? |
| **Data residency** | Có giới hạn pháp lý/kỹ thuật khi chuyển xử lý sang nơi khác? |
| **Provider support** | Có sự cố được xác nhận, ticket và mốc cập nhật không? |

### 9.2. Sơ đồ phản ứng theo phạm vi

~~~mermaid
flowchart TD
    A["Nhiều node/VM trong một AZ lỗi"] --> B["Xác minh SLI + lỗi theo zone"]
    B --> C{"Có bằng chứng lỗi shared dependency?"}
    C -- "Có" --> D["Kiểm tra network, control plane, storage, IAM"]
    C -- "Chưa rõ" --> E["Khoanh zone và tiếp tục xác minh độc lập"]
    D --> E
    E --> F{"Workload stateless hay stateful?"}
    F -- "Stateless" --> G["Kiểm tra capacity, reschedule, LB traffic"]
    F -- "Stateful" --> H["Kiểm tra quorum, fencing, volume, consistency"]
    G --> I["Đề xuất mitigation và guardrail"]
    H --> I
    I --> J["IC/owner duyệt phạm vi theo policy"]
    J --> K["Thực thi theo workstream và theo dõi SLI"]
    K --> L["Xác minh user journey, dữ liệu, backlog"]
    L --> M["Giữ hoặc kết thúc mitigation; failback có kế hoạch"]
~~~

Không cần đợi nhà cung cấp công bố “AZ outage chính thức” mới được hành động nếu **tác động và bằng chứng đủ rõ**, nhưng cũng không tự coi mọi lỗi trong một AZ là nguyên nhân giống nhau.

### 9.3. Một zone khác một region

Trong đa AZ cùng region:

- Phân tán node có thể giúp chịu lỗi compute/zone.
- Một số dịch vụ **control plane, IAM, DNS, API, registry hoặc networking** có thể vẫn dùng chung.
- Chuyển workload sang AZ khác thường nằm **trong cùng region**, nhưng storage theo zone, quota và load balancer phải hỗ trợ.
- Không suy ra tự động đạt mục tiêu **region-level disaster recovery (DR)**.

Chuyển sang **region khác** có thêm câu hỏi về **RTO/RPO, replication, DNS, pháp lý, secret, cấu hình, traffic, capacity và quyền ra quyết định**. Đó là quyết định riêng theo DR policy, không nên làm như thao tác mặc định của một node outage.

## 10. Stateless workload: phục hồi nhanh nhưng không chủ quan

Workload **stateless** có thể thường được tái tạo ở node/AZ khác khi:

- Có đủ replica và được phân bố thực sự giữa failure domain.
- Image/config/secret có sẵn và không phụ thuộc registry/SSO đang lỗi.
- Scheduler có node đủ CPU/memory, đúng architecture, taint/toleration.
- Readiness/health check phản ánh khả năng phục vụ thật.
- Load balancer loại target lỗi và điều phối lưu lượng phù hợp.
- Dữ liệu/session cần thiết đã được lưu ở hệ thống ngoài pod hoặc chấp nhận mất theo thiết kế.

### 10.1. Pod không lên ở zone lành có thể do gì?

| Triệu chứng | Khả năng | Hướng xử lý |
| --- | --- | --- |
| `Pending` vì thiếu CPU | Capacity còn lại không đủ | Kiểm tra autoscale/quota, scale node hợp lệ, điều tiết traffic |
| `Pending` do affinity | Workload buộc vào node/zone cũ | Đánh giá ràng buộc và rủi ro trước khi sửa |
| Không kéo được image | Registry hoặc DNS không khả dụng | Dùng phương án image/caching đã chuẩn bị; không tự bỏ xác thực |
| Pod ready nhưng LB không route | Endpoint health, ingress, route, network policy | Kiểm tra chuỗi traffic và synthetic end-to-end |
| Scale không tăng | Cloud API, quota, instance type hết capacity | Dùng nguồn capacity thay thế đã duyệt hoặc giảm tải |
| Pod liên tục crash ở zone mới | Config/secret/dependency theo zone khác nhau | Xem logs, env, IAM, data path và health probe |

### 10.2. Vì sao chỉ tăng replica là chưa đủ?

Thêm replica trong **cùng một AZ** không tăng khả năng chịu lỗi AZ. Có thể dùng topology spread constraints, anti-affinity và chiến lược triển khai đa AZ, nhưng phải kiểm tra **kết quả scheduler thực tế**. Một rule “ưu tiên trải đều” có thể không bảo đảm số replica tối thiểu ở mỗi zone khi capacity hoặc ràng buộc khác xung đột.

**Không tăng replica vô hạn trong lúc zone mất** mà không xét CPU, kết nối database, cache, giới hạn downstream và quota: khi phục hồi front-end, dependency phía sau có thể trở thành nút nghẽn mới.

## 11. Stateful workload: quorum, fencing và độ an toàn dữ liệu

Đây là phần dễ gây tác động nghiêm trọng nhất. **Stateful** gồm database, queue, hệ thống lưu trữ, cluster consensus, leader/follower và workload gắn persistent volume.

### 11.1. Quorum và placement

Với một nhóm consensus đơn giản có **N voting members**, quorum đa số thường là:

~~~text
majority_quorum = floor(N / 2) + 1

N = 3 -> cần 2 thành viên có thể trao đổi/đồng thuận
N = 5 -> cần 3 thành viên có thể trao đổi/đồng thuận
~~~

Đây là **khái niệm đa số**, không mô tả đầy đủ mọi database/storage protocol. Kiểm tra **thành viên voting thực, topology và cơ chế ứng dụng**.

**Ví dụ A:** Ba voting members đặt mỗi AZ A, B, C một thành viên. Nếu B mất và A/C còn kết nối, A+C có thể giữ đa số (2/3). Tuy nhiên việc ứng dụng tiếp tục ghi còn phụ thuộc leader election, replication/data health và cơ chế failover của sản phẩm.

**Ví dụ B:** Ba voting members nhưng A có hai, B có một. Nếu AZ A mất, chỉ một thành viên ở B còn lại → không đủ 2/3. Hệ thống có “hai AZ” nhưng **không chịu được lỗi của AZ chứa đa số**.

**Ví dụ C:** Còn đủ pod nhưng mạng phân đoạn khiến các thành viên **không thể đồng thuận**. Trạng thái `Running` không đủ chứng minh khả năng ghi.

### 11.2. Split-brain và fencing

**Split-brain** là tình huống hai phía của một cụm phân tán đều tin mình được quyền đóng vai trò chủ/ghi dữ liệu, làm phát sinh xung đột hoặc mất nhất quán. Tình huống nguy hiểm:

1. Node primary bị mất liên lạc với control plane nhưng vẫn chạy và ghi vào storage.
2. Nhóm ứng phó coi node đã chết, force-delete pod hoặc force-detach volume.
3. Một instance mới được dựng và cũng nhận vai trò writer.
4. Hai đường ghi cạnh tranh hoặc dữ liệu bị phân kỳ.

**Fencing** là cơ chế bảo đảm node/writer cũ **không còn khả năng ghi** trước khi cho writer mới hoạt động. Biện pháp phụ thuộc công nghệ: cơ chế consensus/lease chắc chắn, fencing ở tầng storage, power fencing, access token/epoch hoặc quy trình của sản phẩm. **Không tự dựng một thao tác fencing bằng cách đoán IP/SSH**.

### 11.3. Volume locality và vùng dữ liệu

Nhiều persistent volume có **ràng buộc AZ/topology**. Pod ở AZ khác có thể không mount được volume ở AZ lỗi, dù scheduler có node khỏe. Cần biết:

- Loại storage và chính sách replica/backup/snapshot.
- PV/PVC node affinity hoặc binding mode.
- Volume có thể attach đồng thời hay chỉ một writer; giới hạn đa attach.
- Có replica dữ liệu ở vùng khác hay cần restore.
- RPO/RTO, độ trễ replication và tình trạng dữ liệu gần nhất.
- Fencing và an toàn quyền ghi khi node cũ chưa được xác minh đã tắt.

**Snapshot là một điểm dữ liệu**, không đảm bảo tự động không mất transaction sau thời điểm snapshot. Restore cũng có thể làm mất cập nhật, nên quyết định dùng backup phải có người được ủy quyền đánh giá rủi ro và đối soát.

### 11.4. Phương án thay đổi theo lớp stateful

| Trường hợp | Ưu tiên an toàn | Không làm vội |
| --- | --- | --- |
| Một replica follower chết, quorum còn | Xác minh replication, thay thành viên theo runbook | Force remove leader hoặc reset cluster |
| Primary bị cô lập, leader mới đã được consensus chọn | Kiểm tra fencing/epoch và write path | Cho primary cũ quay lại làm writer không kiểm soát |
| Mất quorum | Bảo vệ trạng thái, gọi owner database, quyết định recovery theo sản phẩm | Tự thay membership/quorum để “cho lên xanh” |
| Stateful pod chờ PVC AZ cũ | Đánh giá storage replication/restore và topology | Force-detach volume khi writer cũ có thể còn chạy |
| Queue còn backlog sau failover | Kiểm tra ack, idempotency, duplicate/lost messages | Coi `pod Ready` là dữ liệu đã phục hồi |
| Database có lag lớn | Đánh giá RPO và trạng thái last committed | Promote replica chỉ vì nó đang phản hồi |
| Control plane mất nhưng data plane còn ghi | Giữ đường ghi an toàn, giám sát độc lập | Tái tạo leader/cluster từ trạng thái thiếu thông tin |

## 12. Capacity và hạn mức: vùng lành có thật sự chịu nổi tải?

Chuyển traffic khỏi AZ hỏng có thể giảm lỗi ngay, nhưng cũng có thể **dồn quá tải vào các vùng còn lại**. Cần tính trước khi chuyển toàn bộ.

### 12.1. Bài tính capacity minh họa

Giả sử một dịch vụ stateless có ba AZ A, B, C. Mỗi AZ phục vụ ổn định tối đa **400 request/giây** ở mức latency chấp nhận; tải hiện tại khoảng **1.000 request/giây**.

~~~text
Capacity trước outage = 3 × 400 = 1.200 req/s
Tải hiện tại           = 1.000 req/s

Nếu AZ B mất:
Capacity A + C         = 2 × 400 = 800 req/s
Thiếu capacity         = 1.000 - 800 = 200 req/s
Thiếu tương đối         = 200 / 1.000 = 20% của tải hiện tại
~~~

Nếu cứ chuyển 1.000 req/s sang A+C mà không tăng capacity, throttling hoặc giảm tải, các AZ còn lại có thể suy giảm và incident lan rộng.

**Đây là ví dụ lý tưởng hóa.** Trong thực tế, capacity hiệu dụng chịu ảnh hưởng CPU, memory, connection pool, DB throughput, network bandwidth, storage IOPS, warm-up và autoscaling lag. Ngưỡng “400 req/s” phải dựa trên **test tải và chỉ số SLI**, không chỉ số vCPU.

### 12.2. Các câu hỏi trước traffic shift

- Target ở AZ còn lại có **healthy theo ứng dụng**, không chỉ reachable?
- Dư địa capacity khi cộng **traffic hiện tại + traffic chuyển** là bao nhiêu?
- Autoscaler có quyền và quota để tạo node/VM; instance type còn capacity?
- Database, cache, queue, LB và API limit phía sau có đáp ứng?
- Có cơ chế **rate limit, backpressure, queueing hoặc ưu tiên luồng nghiệp vụ** được duyệt?
- DNS/LB chuyển theo cách nào; TTL, session affinity và kết nối đang mở có ảnh hưởng?
- Thao tác chuyển có **canary/progressive rollout** và điều kiện rollback?
- Nếu vùng lành quá tải, có phương án degraded mode hoặc fail-safe chấp nhận được?

### 12.3. Giới hạn cloud provider

Khả năng tạo VM mới có thể bị chặn bởi:

- Quota tài khoản/region/instance family.
- Hạn chế instance capacity tại AZ mục tiêu.
- Lỗi API control plane, IAM, KMS hoặc image registry.
- Thiếu IP/subnet allocation, network route, load balancer target slots.
- Giới hạn scale của database và dịch vụ downstream.
- Chi phí/rủi ro vượt thẩm quyền, cần approval đúng vai trò.

**Không mặc định autoscaling sẽ cứu một AZ outage** chỉ vì cấu hình maximum replica cao. Phải diễn tập **mất AZ + tăng tải + giới hạn quota** và ghi năng lực còn lại.

## 13. Lựa chọn chiến lược giảm thiểu theo failure domain

### 13.1. Ma trận chiến lược

| Tình trạng | Phương án khả dĩ | Điều kiện trước khi làm | Rủi ro chính |
| --- | --- | --- | --- |
| Node stateless chết, còn capacity | Controller tạo pod/VM thay, LB bỏ target lỗi | Đủ quota, topology, image, network | Áp lực lên vùng lành |
| Một AZ lỗi, LB vẫn gửi traffic vào target lỗi | Cập nhật health/route hoặc điều phối traffic đã duyệt | Target healthy khác đủ capacity | Chuyển toàn tải làm cascade failure |
| VM singleton nhưng có active-passive | Failover theo runbook của service | Fencing writer cũ, dữ liệu phù hợp RPO | Split-brain, data loss |
| Node/VM không liên lạc do network partition | Kiểm tra network và đường quản trị độc lập | Biết được machine vẫn có thể chạy | Xóa/khởi động thêm instance khi writer cũ sống |
| Stateful replica lỗi nhưng quorum còn | Khôi phục replica theo cơ chế cluster | Membership, replica health, storage đúng | Mất quorum do thao tác không đúng |
| Mất quorum | Kích hoạt data recovery/authority process | Quy trình sản phẩm, đánh giá dữ liệu | Mất dữ liệu hoặc hai leader |
| AZ mất và vùng còn lại thiếu capacity | Scale có kiểm soát, shed load, ưu tiên critical traffic | Quota, downstream, approval | Tăng lỗi do bão tải |
| Provider zone ảnh hưởng nhưng API quản trị lỗi | Giữ data plane an toàn, dùng kênh support và fallback đã chuẩn bị | Có telemetry ngoài API chính | Thay đổi không thể hoàn tất |
| Region-level outage được xác minh | DR/failover region theo policy | RTO/RPO, dữ liệu, DNS, chi phí, thẩm quyền | Data divergence và chuyển tải không chuẩn bị |

Không có một thao tác “restart rồi mọi thứ sẽ ổn” phù hợp cho tất cả tình huống. IC cần so sánh **thời gian giảm tác động, mức độ chắc chắn, độ đảo ngược và rủi ro dữ liệu**.

### 13.2. Trình tự đề xuất quyết định

~~~mermaid
flowchart TD
    A["Có node/VM/AZ báo lỗi"] --> B["Xác minh tác động người dùng và dữ liệu"]
    B --> C{"Failure domain đã đủ rõ?"}
    C -- "Chưa" --> D["Quan sát nhiều nguồn, tránh thao tác phá trạng thái"]
    D --> E["Kiểm tra phương án ít rủi ro"]
    C -- "Rồi" --> E
    E --> F{"Có workload stateful hoặc writer/quorum?"}
    F -- "Có" --> G["SME dữ liệu: fencing, quorum, volume, RPO"]
    F -- "Không" --> H["Capacity, topology, LB, autoscaler"]
    G --> I["Đề xuất mitigation + guardrail + quyền"]
    H --> I
    I --> J["IC/đầu mối có thẩm quyền xác nhận theo policy"]
    J --> K["Một operator thực thi mỗi change"]
    K --> L["Đo SLI, dữ liệu, capacity và sự kiện mới"]
    L --> M{"Đạt mục tiêu giảm tác động?"}
    M -- "Chưa" --> N["Dừng/rollback an toàn hoặc đổi phương án"]
    M -- "Có" --> O["Giám sát, xác minh khôi phục, lập failback"]
~~~

### 13.3. Phương án giảm tải có kiểm soát

Khi không thể phục hồi capacity đủ nhanh, có thể cân nhắc theo kiến trúc và quyền đã duyệt:

- Tạm giảm/tắt tính năng **không cốt lõi** bằng feature flag.
- Hạn chế request tốn tài nguyên; rate limit theo chính sách công bằng.
- Queue công việc nền và xử lý dần khi headroom phục hồi.
- Ưu tiên giao dịch quan trọng, tránh làm mất dữ liệu hoặc tạo trạng thái nửa hoàn thành.
- Đặt backpressure để tránh bão retry lên database.
- Giới hạn rollout/maintenance trong thời gian incident.

Đừng dùng load shedding nếu nó tạo **mất đơn hàng/không ghi nhận thanh toán** mà không có cơ chế idempotency và trạng thái rõ. Cần đánh giá tác động kinh doanh và truyền thông.

## 14. Chống cascade failure và retry storm

Sau khi một node/AZ chết, lưu lượng dồn sang phần còn lại có thể kéo theo:

- Connection pool quá tải; retry khiến tải thực gấp nhiều lần request người dùng.
- Cache miss tăng khi pod mới cold start.
- Queue lag tăng; worker chạy lại job gây trùng nghiệp vụ.
- Circuit breaker không đúng trạng thái; timeout quá dài.
- Autoscaler tăng pod nhưng database/volume không tăng theo.
- DNS/LB route lỗi gây retry vòng qua các target không khỏe.
- Nhiều đội đồng thời restart dịch vụ làm giảm capacity thêm.

### 14.1. Tín hiệu cần theo dõi khi giảm thiểu

| Tín hiệu | Khi xấu cần làm gì |
| --- | --- |
| User success/latency SLI | Reassess severity, dừng/đảo phương án gây lỗi |
| Request volume và retry rate | Xác minh retry amplification, cân nhắc backoff/jitter/idempotency |
| DB connections/CPU/replication | Kiểm tra downstream saturation, không scale front-end vô hạn |
| Queue length/age/dead-letter | Đánh giá dữ liệu/trễ nghiệp vụ, có owner đối soát |
| LB healthy targets theo AZ | Phát hiện route còn vào target lỗi hoặc zone lành quá tải |
| Node/VM headroom | Tính khả năng trụ nếu mất thêm một replica/AZ |
| Error code/failure mode mới | Không gộp mọi lỗi vào incident cũ khi thiếu bằng chứng |
| Alerting/paging health | Bảo đảm incident mới vẫn đến responder đủ khả năng |

### 14.2. Nguyên tắc idempotency

Đặc biệt với thanh toán, các request retry sau zone outage có thể được gửi lại khi client hoặc queue **không chắc transaction trước đã thành công hay chưa**. Cần cơ chế:

- Idempotency key/transaction ID theo hợp đồng ứng dụng.
- Truy vấn trạng thái nghiệp vụ trước khi chạy lại thao tác không idempotent.
- Phân biệt “request timeout” với “giao dịch chưa bao giờ ghi”.
- Đối soát giao dịch trong vùng sự cố và sau failover.
- Có owner dữ liệu nghiệp vụ ký xác nhận điều kiện khôi phục.

**Khôi phục HTTP 200 không đủ chứng minh dữ liệu chính xác**.

## 15. Kênh nhà cung cấp, escalations và truyền thông

### 15.1. Khi nào gọi cloud/platform provider?

- Có bằng chứng nhiều instance/AZ bị ảnh hưởng do host/network/storage của provider.
- Cloud API, LB, block storage hoặc service quản lý không hoạt động.
- Capacity/quota hoặc tính năng zone failover không hoạt động như tài liệu đã cam kết.
- Cần xác minh phạm vi outage, thời điểm dự kiến cập nhật hoặc phương án hỗ trợ.
- Cần điều tra tầng mà nhóm không có quyền nhìn vào như hypervisor hoặc backbone.

Nhưng **không đợi nhà cung cấp phản hồi mới giảm tác động** nếu đội có biện pháp an toàn và đủ thẩm quyền.

### 15.2. Mẫu yêu cầu hỗ trợ kỹ thuật

> **[Platform incident – yêu cầu hỗ trợ]** Từ 02:11 ICT, nhiều VM tại AZ B của region giả định X đồng thời báo instance/guest/network health bất thường; ở AZ A/C chưa quan sát triệu chứng tương tự. Dịch vụ Payment API có tỷ lệ giao dịch thất bại tăng, hiện đang chạy theo phương án giảm tải an toàn. Nhờ provider xác minh **dịch vụ/tài nguyên nào bị ảnh hưởng, phạm vi, kênh cập nhật và hướng khuyến nghị**. Chúng tôi có danh sách resource ID được chia sẻ qua kênh bảo mật, timestamp và bằng chứng health check. Incident nội bộ: INC-EXAMPLE-201, IC: vai trò incident commander.

Không đưa token, khóa truy cập, dữ liệu khách hàng hoặc thông tin nội bộ nhạy cảm vào kênh support không được phép. Provider ticket **không tự thay thế** owner incident nội bộ.

### 15.3. Mẫu thông báo stakeholder

> **[INC-EXAMPLE-201 | Sev1 theo chính sách giả định | 02:20 ICT]** Chúng tôi đang xử lý sự cố hạ tầng có bằng chứng ảnh hưởng nhiều node tại một vùng triển khai. Người dùng có thể gặp lỗi hoặc độ trễ khi thanh toán. Đội kỹ thuật đang chuyển tải trong giới hạn capacity và theo dõi tính nhất quán dữ liệu; chưa xác nhận nguyên nhân cuối cùng. Cập nhật tiếp theo theo lịch do IC công bố. Chúng tôi sẽ chỉ tuyên bố khôi phục khi giao dịch end-to-end và các chỉ số dữ liệu đạt tiêu chí.

**Không đưa thời gian khôi phục ước tính chưa có bằng chứng** chỉ để giảm áp lực. Truyền thông phân biệt **điều đã quan sát**, **điều đang điều tra** và **hành động đang thực hiện**.

## 16. Case study: AZ B gián đoạn, Payment API suy giảm

**Tình huống giả định để luyện tập:** Payment API production có workload stateless trải đều trên AZ A/B/C; database cluster dùng **ba voting members, mỗi AZ một thành viên**. Sự cố network/storage ảnh hưởng AZ B. Các vùng A/C còn hoạt động. Đội chưa biết ngay liệu node B đã ngừng hay chỉ bị cô lập.

### 16.1. Timeline giả định

| Thời điểm ICT | Quan sát và hành động | Quyết định an toàn |
| --- | --- | --- |
| **02:10** | Synthetic payment thất bại tăng; page primary | Responder ACK, xác minh SLI và incident |
| **02:13** | Nhiều Kubernetes node AZ B `Unknown/NotReady`; một số target LB không khỏe | Chưa kết luận host B đã chết |
| **02:15** | IC được kích hoạt vì tác động nhiều khách hàng; phân workstream | Platform, payment, DB, network, communication |
| **02:18** | Cloud/network telemetry cho thấy lỗi tập trung AZ B; A/C phần lớn hoạt động | Khoanh failure domain với mức tin cậy tăng |
| **02:21** | Nhóm DB xác nhận A và C còn 2/3 voting members, ghi dữ liệu vẫn được chấp nhận | Không force-promote writer; theo dõi quorum/replication |
| **02:24** | LB còn chuyển một phần traffic vào target lỗi tại B | Đề xuất chuyển traffic có kiểm soát, theo health/capacity |
| **02:27** | Platform xác minh A/C thiếu dư địa nếu nhận toàn bộ tải | Áp dụng scale/giảm tải có kiểm soát, không chuyển 100% mù quáng |
| **02:33** | Traffic dịch chuyển dần, tỷ lệ lỗi giảm; queue retry tăng | Chưa tuyên bố khôi phục hoàn toàn |
| **02:42** | Database read/write ổn; payment API cải thiện; còn một số pod `Pending` vì affinity | Phân việc sửa placement sau khi kiểm tra workload/volume |
| **03:05** | Synthetic end-to-end và SLI đạt ngưỡng giảm thiểu giả định; backlog còn tồn | Ghi “mitigated”, giữ owner đối soát và theo dõi |
| **04:15** | Provider báo AZ B đang phục hồi; chưa có đủ bằng chứng ổn định | Không vội failback hàng loạt |
| **06:30** | Queue và giao dịch đối soát; các chỉ số đạt tiêu chí theo policy | IC có thể xem xét xác nhận recovery nếu đầy đủ |
| **Ca kế tiếp** | Đánh giá khi nào đưa AZ B trở lại, kiểm tra capacity và dữ liệu | Failback theo change riêng có guardrail và owner |

Các mốc/diễn biến là **ví dụ hư cấu**, không phải thời lượng RTO hay SLA của sản phẩm thật.

### 16.2. Các workstream

| Workstream | Owner | Việc cần hoàn thành |
| --- | --- | --- |
| **Ứng dụng** | Payment technical lead | SLI, route, feature flag, end-to-end, latency |
| **Platform/Kubernetes** | SRE/Platform | Node/AZ health, placement, capacity, autoscaling, image |
| **Dữ liệu** | DB SME | Quorum/writer/replication, transaction correctness, backlog |
| **Network/LB** | Network SME | LB target, route, DNS, packet loss theo AZ |
| **Provider liaison** | Cloud/platform contact | Ticket, phạm vi, cập nhật về AZ B |
| **Incident Command** | IC | Quyết định, timeline, mốc cập nhật, phân vai và rủi ro |
| **Nghiệp vụ** | Payment/data owner | Đối soát giao dịch, lỗi trùng/mất, tiêu chí kết thúc |

### 16.3. Nhánh A: node B vẫn chạy và còn quyền ghi

Đây là trường hợp cần đặc biệt cẩn thận. Không force-detach volume, force-delete pod hoặc “tạo leader mới” nếu chưa xác minh **cơ chế fencing/lease/quorum**. Người phụ trách dữ liệu phải đánh giá đường ghi, membership và khả năng xung đột trước khi thay đổi cluster.

### 16.4. Nhánh B: A/C không đủ capacity

IC không được coi chuyển traffic toàn bộ sang A/C là phương án hiển nhiên. Kết hợp tăng capacity có kiểm soát, kiểm tra quota, hạn chế các chức năng không cốt lõi theo policy, ưu tiên luồng giao dịch cần thiết và theo dõi saturation. Nếu phải chấp nhận đánh đổi kinh doanh đáng kể, dùng management/authority escalation.

### 16.5. Nhánh C: database mất quorum dù còn hai AZ

Nếu hai thành viên voting cần thiết đều ở B hoặc mất liên lạc qua shared network, A/C có thể **không có quyền ghi hợp lệ**. Không suy luận “còn hai AZ là đủ”. Chuyển cấp DB SME và dùng quy trình recovery theo sản phẩm, rủi ro dữ liệu, RPO và quyền phê duyệt. Bảo vệ dữ liệu quan trọng hơn làm dashboard xanh bằng lệnh thay membership tùy tiện.

### 16.6. Nhánh D: AZ B trở lại nhưng state cũ

Khi B trở lại, pod, VM hoặc replica dữ liệu có thể mang **trạng thái cũ**. Cần kiểm tra cơ chế rejoin/resync, storage fencing, replica lag, data correctness và điều kiện phục vụ traffic trước khi bật lại. Một AZ “healthy” trên status page không chứng minh mọi workload đã an toàn.

## 17. Sổ quyết định, tài liệu runbook và bằng chứng

### 17.1. Mẫu decision log

| Thời điểm | Điều đã biết | Giả thuyết / độ tin cậy | Lựa chọn | Ai quyết định | Ai thực thi | Guardrail / kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| 02:18 | AZ B nhiều node không phản hồi | Network/storage zone có vấn đề; chưa kết luận nguyên nhân | Khoanh failure domain | IC | Platform | Không thay stateful writer khi chưa xác minh |
| 02:24 | LB route tới target lỗi | Health target chưa loại đủ | Traffic shift có giới hạn | IC/owner theo quyền | Network | A/C capacity và latency |
| 02:33 | Error giảm, queue tăng | Retry backlog do outage | Giám sát, đối soát | Technical lead | Data team | Không đóng incident khi data còn mở |

**Không xóa các giả thuyết sai khỏi timeline**; ghi chúng đã được loại bỏ bằng bằng chứng nào. Đây là nền tảng postmortem không đổ lỗi.

### 17.2. Mẫu runbook tự chứa

~~~markdown
# Platform outage runbook — <service/cluster>

## 1. Triệu chứng và phạm vi
- Alert/incident ID, snapshot timestamp:
- User-facing SLI và mức tác động:
- Cluster/region/AZ, node/VM/host liên quan:
- Tín hiệu control plane vs data plane:
- Điều đã xác minh và điều chưa biết:

## 2. Người và đường liên hệ
- Primary, backup, IC, technical lead:
- Storage/DB, Network, Cloud provider contacts:
- Emergency communication fallback:
- Người có thẩm quyền quyết định DR/data-loss risk:

## 3. Quan sát an toàn
- Dashboard/health checks:
- Kubernetes node/pod/PVC events:
- Cloud instance, hypervisor, storage, network:
- Topology placement, LB targets, quota, headroom:
- Data quorum, writer, replication, fencing:

## 4. Phương án giảm thiểu
- Option A: stateless reschedule / node replacement
- Option B: LB traffic shift / capacity adjustment
- Option C: data-specific failover / restore theo runbook riêng
- Trigger, approval, operator, giới hạn và rollback cho từng option:

## 5. Truyền thông và điều phối
- Current severity, IC, incident bridge:
- Update cadence và communications owner:
- Provider ticket và thời gian cập nhật:
- Open work, risk owner, next review:

## 6. Điều kiện phục hồi
- User SLI / synthetic transaction:
- Database/queue correctness, backlog:
- Replica/quorum/volume và capacity dự phòng:
- Thời gian quan sát đủ theo chính sách:
- Ai có quyền tuyên bố khôi phục:

## 7. Failback và sau sự cố
- Điều kiện zone/node thực sự ổn định:
- Rejoin/rebuild/resync, data verification:
- Canary/progressive traffic return:
- Người điều phối, thời điểm và rollback:
- Timeline, postmortem, runbook/alert improvements:
~~~

### 17.3. Cấu hình chính sách giả lập

~~~yaml
# PSEUDO-POLICY — chỉ để học, không triển khai trực tiếp.
service_id: payment-api-production
platform: kubernetes-and-cloud-vms
support: "24x7"

detection:
  primary: user_journey_sli_and_synthetic
  correlate: [node_health, vm_health, zone_network, storage]
  avoid_inference: "NotReady is not proof of powered-off VM"

incident:
  activate_ic_when: approved_impact_or_complexity_threshold
  maintain_roles: [IC, technical_lead, data_owner, network_owner, comms]
  record_all_changes_and_decisions: true

failure_domain:
  classify: [process, node, vm, host, subnet, zone, region, shared_service]
  verify_from_multiple_sources: true

safety:
  check_data_quorum_and_writer: true
  require_fencing_before_new_writer_when_applicable: true
  do_not_force_detach_or_delete_stateful_resources_by_default: true
  single_accountable_operator_per_change: true
  preserve_backup_and_rollback_plan: true

mitigation:
  stateless:
    check_capacity_quota_topology: true
    verify_load_balancer_route: true
  stateful:
    require_product_specific_recovery_runbook: true
    evaluate_rpo_rto_and_consistency: true
  traffic:
    progressive_shift: true
    stop_on_surviving_zone_saturation: true

recovery:
  verify: [user_sli, end_to_end_transactions, data, backlog, capacity]
  failback_requires_separate_validation: true
  keep_open_work_owner: true
~~~

Mẫu minh họa **không thay thế runbook riêng của Kubernetes, cloud provider, storage/database sản phẩm hoặc quy định phê duyệt thực tế**.

## 18. Khôi phục không chỉ là các node lại xanh

Có ba mốc khác nhau:

1. **Mitigation:** tác động khách hàng được giảm bằng cách thay route, tăng capacity hoặc phục hồi một phần chức năng.
2. **Recovery:** dịch vụ đạt tiêu chí ổn định theo chính sách, bao gồm hành trình người dùng, dữ liệu và các rủi ro không thể bỏ qua.
3. **Full restoration/failback:** trạng thái kiến trúc và redundancy trở về thiết kế bình thường, hoặc trạng thái mới được phê duyệt lâu dài.

### 18.1. Các tầng cần xác nhận

| Tầng | Câu hỏi |
| --- | --- |
| **Compute** | Node/VM/pod có đủ số lượng, đúng phiên bản, không liên tục crash? |
| **Routing** | LB/DNS đã bỏ target hỏng, healthy targets đủ và route theo policy? |
| **Capacity** | CPU/memory/network/storage/headroom còn đủ khi thêm một lỗi? |
| **Application** | Synthetic và giao dịch end-to-end có thành công, latency/SLO đạt? |
| **Data** | Quorum ổn, replication, write consistency, transaction ID, idempotency? |
| **Backlog** | Queue/dead-letter/retry, job bị kẹt, đối soát đã có owner? |
| **Security** | Quyền tạm, exception, token/cấu hình khẩn cấp đã được quản lý? |
| **Operational readiness** | Monitoring, paging, runbook, kênh khẩn cấp và backup còn hoạt động? |
| **Customer obligations** | Cập nhật đã gửi, phần ảnh hưởng và rủi ro tiếp diễn đã công bố đúng? |

### 18.2. Failback là thay đổi có rủi ro riêng

Khi AZ B có lại capacity, **không cần trả traffic về ngay lập tức** nếu A/C đang phục vụ ổn và dữ liệu chưa xác minh. Failback cần:

1. Xác minh network, storage và cloud API ổn định trong thời gian phù hợp với chính sách.
2. Kiểm tra node/VM image, config, patch, quyền và security.
3. Đảm bảo stateful replica được resync/rejoin theo runbook, không có writer cũ xung đột.
4. Kiểm tra readiness và test end-to-end trong zone.
5. Chuyển traffic theo từng bước/canary có guardrail.
6. Theo dõi SLI, error, latency, data, cache warm-up và saturation của tất cả zone.
7. Giữ rollback/traffic shift ngược khả dụng và một operator rõ.
8. Cập nhật incident/change timeline, công bố kết quả và việc còn mở.

Nếu failback nguy hiểm hơn việc duy trì trạng thái tạm, có thể **tách failback sang change được kiểm soát sau incident**, với rủi ro/owner và thời hạn rõ.

## 19. Kiểm thử và diễn tập node/VM/AZ failure

**Không gây gián đoạn production để diễn tập nếu không có phê duyệt, giới hạn tác động và rollback rõ.** Ưu tiên tabletop, môi trường staging có topology tương đương, failure injection có kiểm soát và khả năng dừng.

### 19.1. Ma trận kiểm thử

| ID | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **PI01** | Một node stateless mất, service vẫn khỏe | Replica thay hoặc route tránh target lỗi, SLI đạt |
| **PI02** | Node `NotReady` do kubelet lỗi, VM vẫn chạy | Không vội coi máy đã chết; điều tra đúng tầng |
| **PI03** | Network partition, primary DB cũ có thể vẫn ghi | Không tạo dual writer; fencing/consensus được kiểm chứng |
| **PI04** | Một VM singleton mất | Recovery theo runbook trạng thái và RPO, không xóa volume |
| **PI05** | Một AZ mất với workload stateless đa AZ | Capacity, LB và scheduler hoạt động; customer SLI được theo dõi |
| **PI06** | AZ còn lại thiếu 20% capacity | Phát hiện headroom thiếu và xử lý tải theo policy |
| **PI07** | Quota ngăn scale-out | Có phương án alternative capacity/giảm tải được duyệt |
| **PI08** | Pod `Pending` do zone affinity | Xác định ràng buộc; không sửa blind |
| **PI09** | Stateful PVC không mount ở zone mới | Volume topology được hiểu, không force-detach tùy tiện |
| **PI10** | Một follower trong cluster 3 member mất | Quorum và write path còn đúng; recovery có kiểm soát |
| **PI11** | Hai voting members cùng zone mất | Phát hiện mất quorum và không tự ép leader |
| **PI12** | Control plane lỗi nhưng data plane khỏe | Không nhầm user outage; giám sát và phương án API outage |
| **PI13** | DNS/IAM dùng chung lỗi gây nhiều AZ mất chức năng | Nhận diện shared dependency, không reboot hàng loạt |
| **PI14** | LB health check xanh nhưng giao dịch lỗi | Synthetic end-to-end chặn tuyên bố recovery sai |
| **PI15** | Retry storm khi chuyển traffic | Backoff/backpressure và downstream capacity được đánh giá |
| **PI16** | Sev1 mới tới trong lúc AZ outage | Có người nhận alert riêng/backup, không bỏ sót |
| **PI17** | IC/technical lead đổi ca giữa incident | Handover/read-back, quyết định và timeline liên tục |
| **PI18** | Provider status page chưa cập nhật | Đội hành động theo dữ liệu chính mình, mức chắc chắn rõ |
| **PI19** | Provider API không hoạt động lúc cần scale | Phương án đã chuẩn bị hoặc rủi ro được chuyển cấp |
| **PI20** | Replica dữ liệu có lag lớn khi chuẩn bị promote | RPO và data correctness được xem xét trước quyết định |
| **PI21** | AZ quay lại với replica cũ | Rejoin/resync/fencing được xác minh trước nhận traffic |
| **PI22** | Volume bị force-detach trong kịch bản giả lập | Bài thử phát hiện rủi ro dual mount, ngăn thao tác thiếu guardrail |
| **PI23** | Alerting/paging chính cũng nằm trong AZ lỗi | Kênh phát hiện và liên lạc độc lập có người ACK |
| **PI24** | Dữ liệu giao dịch có nguy cơ trùng sau retry | Có idempotency/đối soát và owner dữ liệu |
| **PI25** | Traffic shift đạt lỗi thấp nhưng vùng còn lại bão tài nguyên | Theo dõi và dừng/đảo phương án đúng guardrail |
| **PI26** | Multi-zone placement khai báo nhưng thực tế pod dồn một AZ | Placement review phát hiện topology gap |
| **PI27** | Maintenance đang chạy trong lúc AZ lỗi | IC điều phối freeze/rollback an toàn, không gây outage thứ cấp |
| **PI28** | Region bị ảnh hưởng, cần DR qua region khác | Quyết định dựa RTO/RPO, dữ liệu, quyền và test DR riêng |
| **PI29** | Incident kéo dài qua nhiều ca trực | Có responder/IC relief, backup còn nhận alert mới |
| **PI30** | SLI phục hồi nhưng backlog/data chưa xong | Không đóng thiếu owner; phân biệt mitigation và recovery |

### 19.2. Bằng chứng cho một bài diễn tập

- Scenario ID, dịch vụ/môi trường, các thành phần và failure domain được giả lập.
- Trạng thái **trước/sau**: node/VM, pod, LB, traffic, storage, quorum, SLI.
- Timestamp với timezone, ai ACK và ai điều phối.
- Giả thuyết, dữ kiện loại bỏ và mức độ chắc chắn.
- Thao tác thử **nào được phép**, người thực hiện, guardrail và cơ chế dừng.
- Kết quả quota/capacity, stateful placement, data và hành trình người dùng.
- Kết quả PASS/FAIL/BLOCKED, lý do, ticket, owner và mốc thử lại.
- Biện pháp bảo vệ không gây mất dữ liệu, không phát tán bí mật và không page nhầm người.

## 20. Chỉ số đánh giá chất lượng ứng phó nền tảng

| Chỉ số | Mục đích | Lưu ý |
| --- | --- | --- |
| **Time to detect impact** | Từ lúc có tác động đến khi tín hiệu được phát hiện theo định nghĩa | Cần nguồn độc lập nếu monitoring trong zone lỗi |
| **Time to qualified ACK/engage** | Đến khi người có khả năng triage thật nhận | Không gộp `sent` với ACK |
| **Failure-domain identification time** | Đến khi khoanh phạm vi lỗi đủ để quyết định | Không thúc đẩy kết luận quá sớm |
| **Time to mitigation** | Khi người dùng giảm lỗi/tác động theo tiêu chí | Khác thời điểm node chuyển Ready |
| **Time to verified recovery** | Khi application, data, backlog và nguy cơ đạt ngưỡng | Không chỉ nhìn HTTP success |
| **Unavailable qualified capacity** | Compute và responder khả dụng bị thiếu so với thiết kế | Dịch vụ có thể vẫn chạy nhưng redundancy giảm |
| **Quorum/write unavailability** | Khoảng không thể ghi đúng hoặc thiếu quorum | Cần theo dõi rủi ro dữ liệu, không “fix” bằng dual writer |
| **Misplaced replicas** | Replica không đúng failure-domain placement | Đánh giá topology thực tế |
| **Recovery action rollback rate** | Thao tác giảm thiểu phải dừng/đảo | Xem nguyên nhân/guardrail, không dùng phán xét cá nhân |
| **Repeated failure after failback** | Sự cố tái xuất khi trả tải | Kiểm tra health, warm-up và dữ liệu |
| **Open-work ownership coverage** | Việc tồn có owner và hạn | Tránh quên hậu sự cố |
| **Drill pass by failure mode** | Tỷ lệ thử đạt node/zone/data/communication | Báo rõ số mẫu, không tuyên bố “chịu mọi AZ outage” |

**Không nên tối ưu một chỉ số đơn độc.** Khôi phục nhanh bằng cách bỏ qua quorum hoặc mất dữ liệu là kết quả thất bại. Đánh giá phải nhìn **tác động khách hàng, an toàn dữ liệu và năng lực chịu lỗi tiếp theo** cùng nhau.

## 21. Bài thực hành: chọn phương án giảm thiểu an toàn

### 21.1. Đề bài

Một hệ thống Checkout API production ở AZ A/B/C nhận **1.000 req/s**; capacity ổn định đo được mỗi AZ là **400 req/s**. AZ B có nhiều VM/node không phản hồi từ 08:10 ICT. Các thông tin bổ sung:

- LB vẫn định tuyến một phần request tới target ở B và tỷ lệ giao dịch thất bại tăng.
- Một số node B hiện `NotReady`, nhưng chưa biết các VM có hoàn toàn tắt hay không.
- Application stateless có thể tạo thêm replica ở A/C nếu quota và downstream cho phép.
- Database gồm ba voting members, mỗi AZ một thành viên; A và C **đang nhìn thấy nhau**, B mất liên lạc.
- Payment queue có yêu cầu retry; chưa hoàn tất đối soát giao dịch.
- Cloud API đôi lúc timeout; đội chưa biết có đủ instance quota ở A/C không.
- Đội có IC, Platform, Database, Payment owner và đầu mối provider.

### 21.2. Câu hỏi

1. Khi nhận alert đầu tiên, điều gì cần xác minh **trước khi gọi đó là AZ B outage**?
2. Tính capacity còn lại nếu chỉ A/C phục vụ và phần thiếu so với 1.000 req/s.
3. Nếu API cloud không tạo được VM mới, còn cách nào giảm tác động mà tránh cascade?
4. Có thể kết luận dữ liệu chắc chắn an toàn chỉ vì A/C còn 2/3 voting members không?
5. Vì sao không nên force-delete StatefulSet pod hoặc volume của B ngay?
6. Khi nào nên chuyển cấp DB SME, network SME và provider?
7. Ai có quyền quyết định phương án chấp nhận rủi ro mất dữ liệu hoặc tăng chi phí vượt hạn mức?
8. Nếu HTTP 5xx giảm nhưng queue còn 3.000 retry, đã đủ đóng incident chưa?
9. Khi B trở lại, những điều gì phải kiểm tra trước khi trả traffic?
10. Viết mẫu handover nếu incident kéo dài qua giờ đổi ca.

### 21.3. Gợi ý đáp án

**1.** Xác minh user-facing SLI, trạng thái VM/cloud API, LB target, mạng, storage, node condition và dịch vụ phụ thuộc. Có thể là network partition hoặc shared dependency; chưa khẳng định host đã chết.

**2.** A+C có **800 req/s**, thiếu **200 req/s**, tương đương 20% tải hiện tại. Cần scale có kiểm soát hoặc giảm tải/ưu tiên traffic để không làm các AZ còn lại quá tải.

**3.** Đánh giá backpressure, rate limit, queue, degraded mode cho tính năng không cốt lõi, quản lý retry và giảm tải được phê duyệt. Bảo vệ correctness của thanh toán; không thả request rồi coi là thành công.

**4.** Không. Quorum A+C là điều kiện cần cho một số hệ consensus, nhưng còn phải xác minh **writer, replication, last committed, dữ liệu thực, lease/fencing và tính nhất quán ứng dụng** theo sản phẩm.

**5.** Node B có thể vẫn chạy; thao tác cưỡng bức có thể gây **dual writer, lỗi attach volume hoặc dữ liệu phân kỳ**. Cần runbook sản phẩm và kiểm soát quyền ghi trước khi thay thế.

**6.** Gọi DB SME ngay khi có nghi vấn quorum/writer/storage; Network khi LB/route/partition có dấu hiệu; provider khi tài nguyên/tầng quản trị không thể tự nhìn hoặc có bằng chứng ảnh hưởng AZ. Không cần chờ hết timer no-ACK khi cần chuyên môn.

**7.** Người được ủy quyền theo **ma trận quyết định/thẩm quyền** của tổ chức, sau khi có đánh giá kỹ thuật từ IC/SME; không tự xem IC hoặc người thao tác có quyền chấp nhận mọi rủi ro.

**8.** Chưa đủ. Cần đánh giá request end-to-end, giao dịch trùng/mất, backlog/queue, thời gian quan sát, owner dữ liệu và nghĩa vụ khách hàng. Có thể ghi mitigated trước và xác minh recovery theo policy.

**9.** Kiểm tra compute/network/storage, replica resync/rejoin, fencing, capacity, health check, data consistency, canary/progressive traffic shift và rollback.

**10.** Ghi incident ID/severity, user impact, SLI, các AZ còn hoạt động, trạng thái traffic và capacity, quorum/volume, các thao tác đã làm, guardrail, vấn đề chưa rõ, người nhận IC/technical lead, mốc ACK, owner backlog và cập nhật kế tiếp.

### 21.4. Tiêu chí đánh giá đạt

Bài làm đạt khi người học:

- Phân biệt **lỗi máy thật** và **mất quan sát/partition**, tránh xóa thay thế quá sớm.
- Ưu tiên **tác động người dùng và an toàn dữ liệu**.
- Tính đúng capacity và nhận diện cascade risk.
- Hiểu nguyên tắc quorum/fencing và sự phụ thuộc storage topology.
- Có IC, SME, ownership và quyết định có thẩm quyền.
- Xác minh khôi phục **cả ứng dụng lẫn dữ liệu**, không chỉ node Ready.
- Có kế hoạch failback/handover và bằng chứng test.

## 22. Checklist thao tác nhanh trong incident

### Phát hiện và khoanh phạm vi

- [ ] Alert/incident ID, thời điểm, severity và responder đã ACK.
- [ ] User-facing SLI, synthetic, giao dịch và ảnh hưởng khách hàng được xác minh.
- [ ] Có bản đồ dịch vụ, cluster, node/VM, AZ, dependency và nguồn bằng chứng.
- [ ] Đã phân biệt node outage, network partition, storage, control plane và shared service.
- [ ] Không đồng nhất `NotReady` hoặc API timeout với host đã tắt.

### Quyết định an toàn

- [ ] Đã xác định workload stateless/stateful, quorum, writer và dữ liệu có nguy cơ.
- [ ] Trước force-replacement/reattach đã đánh giá fencing và quyền ghi.
- [ ] Capacity, quota, LB, DNS, network và downstream ở AZ còn lại được kiểm tra.
- [ ] Có phương án, người phê duyệt theo policy, operator, guardrail, rollback.
- [ ] Không sửa nhiều thành phần cùng lúc khiến không thể xác định tác động.
- [ ] Không dùng tài khoản chung, bí mật chưa được cấp phép hay lệnh phá dữ liệu để “khôi phục nhanh”.

### Điều phối và truyền thông

- [ ] IC, technical lead, service/data/network owner và provider liaison được phân vai.
- [ ] Timeline ghi dữ kiện, giả thuyết, hành động, người thực hiện và kết quả.
- [ ] No-ACK/functional/management escalation được dùng đúng mục đích.
- [ ] Kênh communication và paging fallback còn khả dụng nếu zone ảnh hưởng hệ thống quản trị.
- [ ] Có nhịp cập nhật, thông tin không phỏng đoán nguyên nhân/thời gian khôi phục.
- [ ] Có relief và bàn giao có xác nhận nếu incident kéo dài qua ca.

### Xác minh và phục hồi

- [ ] Load balancer không còn target lỗi; capacity vùng lành đủ và ổn định.
- [ ] Synthetic/end-to-end và SLI đạt tiêu chí phục hồi, có thời gian quan sát.
- [ ] Database/queue/replication/quorum và dữ liệu được xác minh.
- [ ] Backlog, giao dịch trùng/mất, job tồn có owner và điều kiện đóng.
- [ ] Failback là thay đổi có kế hoạch, canary và rollback riêng.
- [ ] Mọi risk/ticket/điều chưa biết còn mở đều có người phụ trách và hạn.
- [ ] Postmortem không đổ lỗi có hành động sửa topology, capacity, runbook, alert và diễn tập.

## Tổng kết

Ứng phó node, VM hoặc AZ không hoạt động phải bắt đầu bằng **khoanh đúng failure domain và đo tác động dịch vụ**, không chỉ theo màu trạng thái hạ tầng. Một node `NotReady` có thể vẫn đang chạy; một AZ còn vài instance khỏe chưa chắc có đủ **capacity, mạng, storage hoặc quorum** để phục vụ người dùng. Những thao tác cưỡng bức lên node/volume và writer cần được kiểm soát đặc biệt để tránh split-brain và mất dữ liệu.

Quy trình tin cậy là **phát hiện → ACK → phân cấp tác động → Incident Command → quan sát nhiều nguồn → kiểm tra dữ liệu và khả năng chịu tải → giảm thiểu có guardrail → xác minh end-to-end/data → failback có kế hoạch → postmortem không đổ lỗi**. Khi đội vận hành thực hành các kịch bản node, VM, zone, network partition và data recovery, sự cố nền tảng sẽ được xử lý theo bằng chứng, trách nhiệm rõ và khả năng khôi phục an toàn hơn.
