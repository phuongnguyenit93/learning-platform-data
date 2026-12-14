# Rủi ro khi dùng chung host giữa các mức độ tin cậy

> **Chương:** Bảo vệ host  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Ngữ cảnh:** Container Linux, Docker/OCI runtime và Kubernetes nhiều nhóm người dùng hoặc workload có mức độ tin cậy khác nhau.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **container cùng host thường chia sẻ một Linux kernel** và những giới hạn thực tế của namespaces, cgroups, capabilities, seccomp, network policy.
2. Xác định **ranh giới tin cậy (trust boundary)** giữa code từ bên ngoài, workload nội bộ, dịch vụ chứa dữ liệu nhạy cảm, thành phần hạ tầng có quyền host và người quản trị.
3. Phân loại rủi ro khi các mức tin cậy cùng tồn tại trên một node: container escape, lạm dụng runtime socket, dữ liệu/secret/volume, đường mạng, side channel và tranh chấp tài nguyên.
4. Hiểu các rủi ro của `privileged`, `hostPath`, `hostNetwork`, `hostPID`, `hostIPC`, service-account token, cloud metadata và agent chạy quyền cao.
5. Thiết kế phương án cách ly theo rủi ro: quyền ứng dụng tối thiểu, Pod Security Admission, admission policy, dedicated node pools, isolation labels/taints, sandbox runtime và ranh giới cluster/account khi cần.
6. Thực hiện kiểm kê **chỉ đọc**, dựng ma trận workload–trust tier, kiểm thử chính sách triển khai trong lab và mô tả quy trình ứng phó khi nghi ngờ một node đã bị xâm nhập.

## 1. Vì sao “mỗi ứng dụng một container” chưa đủ?

Một container thường có PID namespace, mount namespace, network namespace và filesystem được cấu hình riêng. Các cơ chế đó làm ứng dụng nhìn thấy và sử dụng một phần tài nguyên khác với tiến trình bên cạnh. Tuy nhiên, **đằng sau những namespace vẫn thường là cùng một kernel Linux**, cùng scheduler, bộ nhớ vật lý, thiết bị, một số dịch vụ node, container runtime và đường quản lý của host.

Giả sử một Kubernetes worker node có ba workload:

- Một API thanh toán chứa dữ liệu và credential nhạy cảm.
- Một tác vụ build CI chạy mã từ pull request chưa được review.
- Một agent thu thập log có quyền đọc một phần filesystem của host.

Chúng có thể được đặt vào ba Pod khác nhau, ba Kubernetes Namespace khác nhau, nhưng nếu cùng chạy trên **một Linux node**, một lỗi kernel, lỗi runtime, cấu hình host mount rộng hoặc sự cố tài nguyên có thể làm ranh giới giữa chúng trở nên yếu hơn kỳ vọng.

### 1.1. Shared host có những lớp dùng chung nào?

```mermaid
flowchart TD
  K["Một Kubernetes / Linux worker node"]
  K --> A["Pod A: thanh toán / trust cao"]
  K --> B["Pod B: CI code chưa tin cậy"]
  K --> C["Pod C: node agent đặc quyền"]
  A --> N["Shared Linux kernel"]
  B --> N
  C --> N
  N --> R["CPU, RAM, thiết bị, filesystem host"]
  N --> D["Kubelet, CRI/OCI runtime, network/storage agents"]
```

Sơ đồ là mô hình rủi ro, không có nghĩa container gọi syscall qua kubelet hoặc containerd trong mỗi lần chạy. Sau khi được tạo, tiến trình bên trong thường giao tiếp **trực tiếp với kernel**. Runtime và kubelet quản lý vòng đời, image, cấu hình, tài nguyên và tương tác với node.

Một phần quan trọng của bảo mật container là phân biệt:

| Lớp | Điều giúp bảo vệ | Điều **không tự bảo đảm** |
|---|---|---|
| Linux namespaces | Tách khung nhìn PID, mount, network, IPC, user… | Không phải kernel riêng, không xóa hết kênh tương tác |
| Cgroups | Giới hạn/điều tiết CPU, memory, PIDs, I/O… | Không tạo sự bí mật giữa hai container |
| Capabilities | Bỏ những thao tác kernel cần đặc quyền mà app không dùng | Không chặn tất cả syscall hoặc lỗi ứng dụng |
| Seccomp | Giảm tập syscall và một số cách gọi syscall | Không phân quyền theo đường dẫn file, tenant identity, URL |
| AppArmor/SELinux | Kiểm soát truy cập đối tượng theo chính sách LSM | Không tự vá kernel hoặc tách host vật lý |
| Kubernetes Namespace | Phân vùng tên tài nguyên API, hỗ trợ RBAC/quota/policy | **Không phải** Linux namespace hoặc host isolation |
| NetworkPolicy | Điều khiển một số luồng mạng Pod khi CNI hỗ trợ | Không chặn container escape, local shared kernel hoặc mọi host traffic |
| Dedicated node pool | Không chủ động đồng đặt các lớp workload khác nhau lên cùng node | Vẫn có thể dùng chung cluster control plane, network, storage hoặc quản trị |
| Sandbox/VM | Có thể tạo ranh giới kernel mạnh hơn giữa các workload | Không loại bỏ mọi lỗi hypervisor/host hoặc vấn đề cấu hình |

> **Nguyên tắc cốt lõi:** Mức độ cách ly phải tương xứng với **độ không tin cậy của mã**, **giá trị tài sản** và **khả năng kẻ tấn công kiểm soát deployment/runtime**. “Có container” không tương đương “có ranh giới bảo mật đủ mạnh cho mọi tenant”.

### 1.2. Ranh giới tin cậy là gì?

Ranh giới tin cậy là nơi một thực thể có mức quyền, mục đích, chủ sở hữu hoặc độ đáng tin cậy khác **không được mặc nhiên truy cập/ảnh hưởng** tài sản của thực thể kia.

Ví dụ, mã build từ PR công khai không có cùng mức tin cậy với dịch vụ ký artifact; workload do khách hàng tự gửi không cùng mức tin cậy với control-plane addon; một daemon có quyền host không cùng quyền với HTTP app.

Không có một thang “tin cậy cao/thấp” dùng chung mọi tổ chức. Cần xác định rõ:

- **Ai kiểm soát mã?** Nhóm nội bộ, đối tác, tenant, contributor chưa xác thực?
- **Ai kiểm soát image và manifest?** Có quyền chọn image, thêm container, gắn volume, đổi security context?
- **Workload cầm secret nào?** Database, cloud identity, signing key, registry pull/push token?
- **Nếu bị chiếm**, nó có thể làm gì ở API, mạng, filesystem, node và tenant khác?
- **Các mức độ nào không được phép cùng node**, dù đã có Pod security context?

## 2. Mô hình phân tầng mức độ tin cậy

Để thảo luận thiết kế, hãy dùng ví dụ phân tầng sau. Đây là **mô hình cho bài học**, không phải phân loại bắt buộc của Kubernetes.

| Tầng | Ví dụ | Chủ thể có thể kiểm soát | Yêu cầu cách ly điển hình |
|---|---|---|---|
| **T0 – hạ tầng đặc quyền** | CNI, CSI node plugin, security agent, kubelet, runtime | Đội platform; đôi khi vendor | Chỉ chạy trên node phù hợp; kiểm soát image, host access, credential, audit |
| **T1 – dữ liệu/khóa nhạy cảm** | Payments, token/signing service, hệ thống chứa PII | App đã review; nghiêm ngặt về truy cập | Node/pool hoặc cluster chuyên biệt theo risk; non-root, policies chặt |
| **T2 – ứng dụng nội bộ đã review** | API, worker, scheduler nội bộ | Đội phát triển, pipeline có review | Shared nodes trong cùng lớp rủi ro khi phù hợp; least privilege |
| **T3 – mã không hoặc ít tin cậy** | CI job từ PR, plugin bên ngoài, workload khách hàng tự cung cấp, bài lab chạy mã tùy ý | Contributor, tenant hoặc nguồn chưa review | Cần isolation mạnh hơn; node/pool riêng, sandbox hoặc VM/cluster riêng tùy rủi ro |

**T0 không có nghĩa “an toàn để đồng đặt với bất kỳ ai”.** Thành phần T0 thường có quyền lớn và là **mục tiêu có giá trị cao**. Đồng đặt T0 agent có host access với code T3 tạo ra quan hệ rủi ro đặc biệt: nếu T3 gây lỗi host, agent bị ảnh hưởng; nếu agent cấu hình sai, T3 có thể chạm vào đường quản trị host.

T1 và T2 cũng có thể bị chiếm qua lỗi ứng dụng. Phân loại không là giấy chứng nhận rằng code nội bộ luôn đáng tin, mà giúp chọn **chiến lược giảm tác động** khi một lớp bị phá vỡ.

### 2.1. Mô hình khả năng của đối thủ

Các giả định có thể gặp:

| Năng lực đối thủ | Ví dụ | Vì sao quan trọng |
|---|---|---|
| Gửi input vào app | Request, file, message, dữ liệu API | Khai thác bug ứng dụng nhưng chưa kiểm soát manifest |
| Chạy code trong container | RCE, job CI, script plugin | Có thể gọi syscall, dùng network và dữ liệu được mount theo quyền tiến trình |
| Chọn image/command | Tenant deploy image tùy ý | Có thể chủ động đưa executable và workload hành vi bất thường vào node |
| Chọn Pod spec | Đặt `hostPath`, `privileged`, `nodeName` hoặc tolerations nếu API/policy cho phép | Có thể vượt giả định của một thiết kế chỉ dựa vào scheduling convention |
| Đọc/ghi Kubernetes API | Service account token/RBAC rộng | Có thể tạo Pod khác, lấy Secret, thay workload hoặc yêu cầu scheduling |
| Có quyền node/runtime socket | Socket Docker/CRI, kubelet admin hoặc host filesystem | Có thể tiến gần quyền quản trị node, vượt xa ranh giới app container |
| Có quyền quản trị cluster/cloud | Điều khiển node, identity, network, storage | Có thể vô hiệu hóa những kiểm soát của tầng thấp hơn |

**Mức rủi ro phụ thuộc quyền đối thủ thật sự có.** Một Pod chạy code không tin cậy nhưng không thể sửa Pod spec và có sandbox tốt sẽ khác nhiều so với tenant được tạo Pod bất kỳ với quyền host.

### 2.2. Ba tài sản bảo mật cần đồng thời xem xét

- **Confidentiality – bảo mật dữ liệu:** Secret, token, file trên volume, process memory, thông tin tenant khác.
- **Integrity – tính toàn vẹn:** Image được phân phối, manifest, cấu hình node/CNI, dữ liệu DB, log và audit.
- **Availability – khả dụng:** CPU, RAM, PIDs, disk/IO, network, runtime, node/cluster scheduling.

Một cgroup memory limit có thể giảm **availability blast radius** nhưng không ngăn việc đọc Secret. NetworkPolicy giúp chặn đường mạng nhưng không tự ngăn một kênh side-channel CPU cache. Bảo vệ cần đủ cả ba trụ cột.

## 3. Rủi ro số một: kernel và container runtime là tài sản dùng chung

### 3.1. Kernel không tách riêng theo container thông thường

Mỗi tiến trình container Linux gọi syscall vào cùng kernel host. Nếu có một lỗi kernel phù hợp điều kiện khai thác, một workload có quyền hạn thấp vẫn có thể trở thành nguồn rủi ro đối với node. Tác động thực tế phụ thuộc:

1. Kernel/distro build đã bị ảnh hưởng hay đã được vá/backport.
2. Workload có thể gọi đường syscall/tính năng liên quan không (seccomp, capability, user namespace, LSM)?
3. Khả năng kẻ tấn công thực thi mã, quyền namespace, host mount và runtime cấu hình ra sao.
4. Kỹ thuật khai thác có thể vượt ranh giới container hoặc chỉ gây DoS trong phạm vi hẹp?
5. Mức giá trị và cách ly của các Pod còn lại trên cùng node.

Không suy rằng “shared kernel chắc chắn dẫn tới container escape”. Rủi ro là **tăng khả năng ảnh hưởng lẫn nhau nếu ranh giới chung hoặc cấu hình của nó bị phá**. Không nên hướng dẫn thử khai thác lỗi kernel trên host thật để “kiểm chứng isolation”.

### 3.2. Lỗi trong OCI runtime hoặc CRI runtime

Các thành phần như `runc`/`crun` và `containerd`/`CRI-O` tham gia tạo, chạy, dừng hoặc thực thi tiến trình trong container. Một lỗ hổng ở giai đoạn tạo/exec, lỗi xử lý mount, filesystem hay API quản lý có thể mở một đường khác với lỗi ứng dụng.

Hệ quả phòng thủ:

- Theo dõi và cập nhật kernel **lẫn** OCI/CRI runtime, kubelet, CNI/CSI và phụ thuộc.
- Chỉ cho phép nguồn image và manifest đã được chính sách kiểm soát khi khả thi.
- Hạn chế `exec`/debug/attach và quyền tạo Pod thông qua RBAC cho từng vai trò.
- Tách workload chạy code không tin cậy khỏi node chứa tài sản có giá trị cao.
- Kiểm tra các nguồn advisory/phiên bản thực đang chạy; không chỉ tin vào scanner image.

### 3.3. Kết luận nào không nên đưa ra?

| Suy luận sai | Giải thích |
|---|---|
| “Container chạy non-root thì kernel không thể bị tác động” | Non-root giảm đặc quyền nhưng không sửa bug kernel hoặc loại mọi syscall |
| “Đã dùng seccomp thì khỏi cần tách tenant” | Profile lọc syscall, không bảo đảm mọi syscall được phép đều an toàn |
| “Node có image sạch CVE thì kernel cũng sạch” | Image scanner thường tập trung thành phần trong image, không phản ánh đầy đủ host |
| “CNI chặn mạng giữa Pod thì không có shared-host risk” | Kernel, cgroups, filesystem/mount và runtime vẫn là các lớp dùng chung |
| “Node pool riêng là tách hoàn toàn” | Cluster API, cloud IAM, network, registry, CSI và quản trị có thể vẫn dùng chung |

## 4. Những đường phá ranh giới nguy hiểm do cấu hình

Một số cấu hình trao thêm quyền hơn nhiều so với nhu cầu ứng dụng. Chúng đặc biệt nguy hiểm khi được cấp cho workload T3 hoặc app có bề mặt nhận input lớn.

### 4.1. `privileged: true`

Container privileged thường được cấp quyền rất rộng so với container thông thường; mức nới seccomp, LSM, capability và thiết bị phụ thuộc runtime. Đây không phải cách xử lý lỗi “permission denied” của ứng dụng.

Những điều cần hỏi trước khi cho phép:

- Workload làm chức năng hạ tầng gì mà bắt buộc cần quyền?
- Có thể chuyển tác vụ này sang agent T0 chuyên biệt, tách khỏi Pod nghiệp vụ?
- Có cần host access thật hay chỉ cần một mount/thiết bị/path bị cấu hình sai?
- Có node pool, RBAC, image provenance, admission và audit phù hợp?
- Nếu agent bị chiếm, tài sản nào trên node hoặc ngoài node có thể bị tác động?

**Không đồng đặt workload chưa tin cậy với thành phần privileged mà không có đánh giá rõ ràng về ranh giới còn lại.**

### 4.2. `hostPath` và socket container runtime

`hostPath` cho phép mount đường dẫn từ filesystem node vào Pod. Mount một phần nhạy cảm của host, socket container runtime, thư mục kubelet hoặc credential của node có thể phá vỡ kỳ vọng rằng container chỉ tiếp cận filesystem riêng.

| Ví dụ quyền host | Rủi ro cần xét | Phương án ưu tiên |
|---|---|---|
| Mount socket Docker/CRI runtime | API quản lý container có thể cho khả năng điều khiển workload/node | Không mount socket cho app/CI không tin cậy; dùng builder riêng có thiết kế isolation |
| Mount thư mục chứa kubelet credential | Nguy cơ lộ/chiếm quyền node hoặc tài nguyên API liên quan | Không mount; dùng service account/workload identity tối thiểu |
| Mount `/proc` hoặc `/sys` host | Tăng khả năng xem/thao tác state host tùy quyền | Chỉ cho agent hạ tầng được duyệt, mount read-only và policy phù hợp |
| Mount host log tree | Có thể lộ log chứa dữ liệu tenant khác | Dùng logging pipeline/agent riêng, không cấp app đọc toàn bộ host log |
| Mount thư mục dữ liệu local của ứng dụng khác | Vượt ranh giới dữ liệu tenant | Volume/PVC riêng, policy access và namespace phù hợp |

**Read-only mount có thể giảm khả năng sửa, nhưng không bảo vệ bí mật nếu dữ liệu nhạy cảm vẫn bị đọc.** Ngoài ra, read-only ở một mount không thay thế kiểm soát quyền host hoặc các mount khác.

Socket quản trị runtime là tài sản cực kỳ nhạy cảm; tránh demo truy cập socket trên cluster thực hoặc cài đặt “Docker-in-Docker” theo mô hình mount socket host chỉ để tiện build.

### 4.3. `hostPID`, `hostIPC` và `hostNetwork`

| Tùy chọn Pod | Điều thay đổi | Vùng rủi ro |
|---|---|---|
| `hostPID: true` | Pod dùng PID namespace của node | Tăng khả năng nhìn thấy process host và tác động nếu có thêm quyền |
| `hostIPC: true` | Pod chia sẻ IPC namespace của host | Rủi ro tiếp cận IPC objects và tương tác ngoài Pod |
| `hostNetwork: true` | Pod dùng network namespace của node | Chia sẻ network stack/IP/port với host; NetworkPolicy có thể có cách áp dụng khác tùy CNI |
| `hostPath` | Mount tài nguyên filesystem của node | Có thể lộ dữ liệu, socket hoặc điều khiển thành phần host |
| `privileged` | Nới nhiều giới hạn runtime | Rủi ro leo thang và phạm vi tác động lớn |

**hostNetwork không đồng nghĩa tự động vượt mọi NetworkPolicy ở mọi CNI.** Nhưng không được giả định các quy tắc Pod networking được thực thi giống nhau cho Pod có host network. Cần kiểm tra tài liệu CNI và thực nghiệm kết nối hợp lệ/bị chặn.

### 4.4. Chia sẻ tài nguyên bên trong cùng một Pod

Các container trong cùng Pod **thường chia sẻ network namespace và địa chỉ IP**, có thể giao tiếp qua `localhost`. Chúng cũng có thể chia sẻ một volume nếu manifest mount cho cả hai; có thể cấu hình thêm chia sẻ process namespace.

Vì vậy:

- Sidecar có input không tin cậy không nhất thiết là ranh giới bảo vệ tốt cho app chính.
- Không gắn Secret vào mọi container trong Pod chỉ vì app chính cần Secret.
- Sidecar không nên có service account/volume/host access rộng hơn nhiệm vụ.
- Nếu một chức năng có độ tin cậy rất khác, nên cân nhắc **tách Pod, node pool hoặc sandbox**, không chỉ tách thành container trong cùng Pod.

## 5. Những rủi ro không cần container escape vẫn xảy ra

Không phải mọi ảnh hưởng giữa tenant đều đòi hỏi chiếm kernel. Những đường chia sẻ thông thường cũng có thể gây sự cố.

### 5.1. Noisy neighbor: CPU, RAM, PIDs, I/O, disk và network

Một job T3 có thể:

- Tiêu thụ CPU dẫn đến latency của API T1 tăng.
- Cấp phát RAM quá mức tạo memory pressure/OOM/eviction trên node.
- Tạo quá nhiều process/thread khiến node gặp PID pressure.
- Tạo tải disk/overlayfs/log quá lớn, làm đầy `ephemeral-storage`.
- Gây tranh chấp I/O hoặc network bandwidth, ảnh hưởng request người dùng.

Đối sách gồm:

| Tài nguyên | Kiểm soát cần xem | Giới hạn thực tế |
|---|---|---|
| CPU | `requests.cpu`, `limits.cpu`, cgroups quota/weight | Giới hạn quá thấp có thể gây CPU throttling và tăng độ trễ |
| Memory | `requests.memory`, `limits.memory`, node eviction | Memory limit không ngăn mọi pressure/IO cache effect |
| Tasks/PIDs | Kubelet `podPidsLimit`, pids controller | Quá thấp có thể làm app hợp lệ không tạo được thread |
| Ephemeral storage | `requests/limits.ephemeral-storage`, quota/eviction của node | Không phải mọi đường ghi host/volume được đo như nhau |
| Disk I/O | Controller `io`, storage QoS nếu được hỗ trợ | Tùy runtime, filesystem, thiết bị và cơ chế lưu trữ |
| Network | Rate limit, traffic policy, QoS hoặc dedicated network | NetworkPolicy thường điều khiển **đích/luồng**, không mặc định là băng thông quota |

**Tách workload T3 sang node riêng** giúp tránh nhiều trường hợp noisy-neighbor đối với T1/T2, ngay cả khi cgroups đã được cấu hình. Tuy nhiên, nếu cùng shared storage backend/network fabric, rủi ro ở tầng đó vẫn còn.

### 5.2. Rò rỉ thông tin qua tài nguyên dùng chung và side channels

CPU cache, scheduler, bộ nhớ, I/O và thiết bị có thể tạo các tín hiệu về hoạt động của workload khác, kể cả khi không có quyền đọc trực tiếp dữ liệu. Đây là nhóm rủi ro **side-channel** và **co-residency**.

Không được giả định mọi co-location tạo ra một side-channel khai thác được; mức khả thi phụ thuộc CPU/microarchitecture, VM/hypervisor, cấu hình scheduler, isolation và năng lực đo của đối thủ. Với workload xử lý khóa ký, dữ liệu đặc biệt nhạy cảm hoặc đòi hỏi ranh giới pháp lý, cần đánh giá **mức cô lập vật lý/VM/node/cluster** và chính sách vendor phù hợp.

Các resource limits thường làm giảm tranh chấp, **không tạo bảo đảm chống side-channel về tính bí mật**.

### 5.3. Dữ liệu, volume và cache dùng chung

Rủi ro đến từ:

- PVC/volume dùng chung hoặc mount nhầm namespace/owner.
- Local PersistentVolume và hostPath có dữ liệu từ workload trước.
- Node-local cache/image layer/log chứa metadata hoặc dữ liệu nhạy cảm.
- Storage driver/CSI node plugin chạy quyền cao.
- Quyền file/UID/GID không đúng sau khi thay image hay chuyển Pod.
- Backup/restore, snapshot hoặc encryption key không tách tenant.

**Đổi Kubernetes Namespace không tự mã hóa volume hay xóa nội dung local disk.** Với tenant khác mức tin cậy, phải có chính sách cấp phát, dọn dữ liệu, mã hóa và access control theo storage backend thực.

### 5.4. Mạng và danh tính cloud

Một ứng dụng bị xâm nhập có thể không cần host escape nếu đã có:

- Secret được mount sẵn, service-account token hoặc credential trong biến môi trường.
- Network egress tới dịch vụ nhạy cảm không được kiểm soát.
- RBAC cho phép đọc Secret hoặc tạo Pod trong namespace khác.
- Đường tới cloud instance metadata hoặc node credential nếu thiết kế cloud/network cho phép.
- Quyền gọi internal control API, registry hoặc hệ thống build.

Các biện pháp phù hợp:

- Không mount tự động service-account token nếu ứng dụng không cần Kubernetes API.
- Thiết kế service account và RBAC riêng; phân quyền cloud workload identity theo Pod/service.
- Chỉ cấp secret đúng container cần sử dụng; không gửi credential đặc quyền node cho workload T3.
- Có egress policy, workload identity, DNS và authorization ở tầng ứng dụng.
- Dùng cơ chế bảo vệ metadata endpoint của nền tảng; **không** coi NetworkPolicy là biện pháp duy nhất cho mọi metadata/host route.

### 5.5. Thành phần hạ tầng đặc quyền có thể làm tăng blast radius

Một DaemonSet log agent hoặc CNI/CSI node plugin thường chạy trên nhiều node, đôi khi cần hostPID, hostNetwork, hostPath hoặc capability đặc biệt. Nếu bị lỗi hoặc bị chiếm, nó có thể ảnh hưởng **nhiều Pod cùng node** và thậm chí nhiều node khi có token/quyền điều khiển rộng.

Do đó cần:

1. Hạn chế image source, version, SBOM và cập nhật CVE cho agent.
2. Không dùng một service account/credential quá rộng cho mọi agent khi không cần.
3. Kiểm soát quyền host, thiết bị, mount, capability và seccomp theo thiết kế của từng agent.
4. Quản lý rollout và quan sát runtime của DaemonSet.
5. Tách node chạy tác vụ đặc biệt nếu cần và đánh giá cả rủi ro của chính agent đó.

## 6. Chọn mức cách ly dựa trên mức độ tin cậy

Không có một phương án chung phù hợp mọi ngân sách, độ nhạy cảm và mức kiểm soát đối thủ. Nên thiết kế theo **thang mức bảo vệ tăng dần**, với mỗi mức có phạm vi và rủi ro còn lại.

### 6.1. Các lớp bảo vệ từ cơ bản đến mạnh hơn

| Phương án | Ưu điểm | Rủi ro còn lại và điều kiện |
|---|---|---|
| **Container thông thường + least privilege** | Giảm quyền và syscall không cần, kiểm soát tài nguyên | Chia sẻ kernel/node với workload khác |
| **Tách namespace + RBAC + quota + NetworkPolicy** | Tách tài nguyên API, quyền quản lý, nhiều đường mạng và tài nguyên | Namespace Kubernetes **không tạo kernel riêng** |
| **Tách workload theo dedicated node pool** | Tránh trực tiếp đồng đặt các workload không cùng trust tier trên node | Có thể chung control plane, cloud identity, network/storage; phải khóa scheduling và node access |
| **Sandboxed container runtime** | Có thể tạo lớp chặn syscall riêng hoặc guest kernel để giảm tương tác trực tiếp với kernel host | Phụ thuộc loại sandbox, tương thích workload, hiệu năng, các CVE ở chính sandbox |
| **VM/microVM riêng theo tenant hoặc job** | Cung cấp ranh giới guest kernel/hypervisor rõ hơn container thông thường | Vẫn cần an toàn hypervisor, host OS, identity, storage/network và lifecycle |
| **Cluster/account/project riêng** | Tách thêm control plane, quản trị, credential và policy khi thiết kế đúng | Hạ tầng cloud, tổ chức admin và chuỗi cung ứng có thể vẫn dùng chung |
| **Phân tách vật lý** | Giảm phạm vi chia sẻ phần cứng nhất định | Chi phí cao, không tự thay thế quyền truy cập và hardening hệ thống |

Không phải lúc nào một pod ở sandboxed runtime cũng an toàn hơn một VM được cấu hình đúng hoặc ngược lại. Cần xác định **threat model được sản phẩm sandbox hỗ trợ**, tài liệu vendor, phiên bản được vá và kết quả thử nghiệm trên node thực.

### 6.2. Ma trận lựa chọn minh họa

| Nhu cầu | Cấu hình xuất phát nên cân nhắc | Vì sao |
|---|---|---|
| Hai microservice nội bộ cùng tổ chức, quyền thấp | Shared node đã harden, RBAC/NetworkPolicy/resource limits | Có thể chấp nhận co-residency khi rủi ro được đánh giá |
| Web app chứa dữ liệu tài chính và build PR công khai | **Không dùng chung node**; tách build runner khỏi production | Mã PR có độ tin cậy thấp, dễ đưa executable tùy ý vào môi trường chạy |
| Multi-tenant SaaS cho khách tự tải image | Dedicated nodes + admission chặt, xét sandbox VM và cluster riêng theo risk | Tenant kiểm soát image và có động cơ vượt ranh giới |
| Dịch vụ ký/giữ khóa nhạy cảm | Pool hoặc môi trường quản trị chuyên biệt; xem xét HSM/KMS | Độ nhạy cảm của khóa và side-channel cần đánh giá riêng |
| CNI/CSI có quyền host | Agent T0 được kiểm soát chặt, không trao quyền đó cho app | Quyền host tạo blast radius lớn |
| CI build script do contributor chưa được tin | Runner ephemeral, sandbox/VM theo job, không có host runtime socket/production secret | Giảm khả năng job ảnh hưởng host và job khác |

**Quyết định quan trọng:** Tách node không phải vì “Pod có thể tấn công nhau bất cứ lúc nào”, mà vì muốn tránh một **điểm thất bại chung** giữa code chưa tin cậy và tài sản quan trọng.

### 6.3. Ranh giới được chọn phải đi cùng owner

Một quy tắc như “T3 chỉ chạy trên node pool untrusted” phải có:

1. Ai xác định workload thuộc T3?
2. Ai có quyền thay đổi label tin cậy, taint và node pool?
3. Ai có quyền khai báo `nodeName`, `nodeSelector`, affinity và toleration?
4. Admission policy nào xác nhận thông tin đến từ nguồn đáng tin?
5. Nếu Pod bị schedule nhầm, hệ thống nào phát hiện và ai xử lý?
6. Khi autoscaler tạo node mới, node đó có label/taint/security baseline đúng trước khi nhận workload không?

Chỉ có tài liệu đặt tên `trusted-pool` mà thiếu enforcement thì không tạo được chính sách cách ly đáng tin.

## 7. Kubernetes scheduling: nodeSelector, affinity, taints và giới hạn

Kubernetes scheduler thường chọn node dựa trên tài nguyên, ràng buộc, affinity, taints/tolerations, topology và plugin scheduling. **Scheduler không tự biết mức tin cậy kinh doanh của code** nếu bạn không cung cấp và thực thi chính sách.

### 7.1. Node labels và node affinity

Một nhóm vận hành có thể gắn label cho node pool để nhận diện mức tin cậy. Workload T1 được yêu cầu chỉ chạy trên node có label phù hợp thông qua `nodeSelector` hoặc `requiredDuringSchedulingIgnoredDuringExecution`.

Ví dụ **khai báo workload**, không bao gồm bước sửa node:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: sensitive
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      nodeSelector:
        example.com.node-restriction.kubernetes.io/trust-tier: "high"
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/apps/payments-api@sha256:REPLACE_WITH_VETTED_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1000m"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Đây là manifest minh họa**, image digest cần được thay bằng digest hợp lệ; namespace và label node phải do nền tảng thiết lập trước, volume/health probe cần bổ sung theo ứng dụng.

Đường label `example.com.node-restriction.kubernetes.io/trust-tier` minh họa **nhãn cách ly có prefix được NodeRestriction bảo vệ** theo hướng dẫn Kubernetes. NodeRestriction chỉ có tác dụng đúng khi **Node authorizer/NodeRestriction admission** và các quyền API liên quan được cấu hình phù hợp. Với kubelet được bảo vệ theo quy tắc đó, nó không được tùy ý sửa nhóm nhãn nhạy cảm; **nhưng cluster-admin vẫn có thể thay đổi**. Cần kiểm chứng bằng tài liệu và policy của phiên bản cluster thực.

Không dùng nhãn thông thường do kubelet hoặc người dùng không đáng tin có thể sửa làm **bằng chứng duy nhất** rằng node thuộc tầng tin cậy cao.

### 7.2. Taints và tolerations

Node pool T1 có thể được đánh dấu bằng taint chỉ cho workload đặc biệt được phép chạy. Minh họa lệnh dành cho **cluster lab đã được phê duyệt**, không tự thao tác production:

```bash
# Thay NODE_NAME bằng node LAB có quyền quản lý.
kubectl taint nodes NODE_NAME security.example.com/trust-tier=high:NoSchedule
```

Workload T1 có thể khai báo toleration:

```yaml
spec:
  template:
    spec:
      tolerations:
        - key: security.example.com/trust-tier
          operator: Equal
          value: high
          effect: NoSchedule
```

Đoạn trên là **phần rút gọn** trong Deployment, không phải manifest độc lập.

**Cực kỳ quan trọng:** Một toleration có nghĩa workload **được phép vượt qua taint tương ứng** khi scheduler xét, **không** có nghĩa nó **bắt buộc** chạy trên node đó và **không phải chứng nhận danh tính**. Muốn yêu cầu nơi chạy phải kết hợp selector/required affinity. Nếu người dùng T3 được tự thêm toleration và selector cao, họ có thể cố gắng được scheduler chọn node T1, trừ khi RBAC/admission và giới hạn tenant chặn.

Các giới hạn khác:

- `NoSchedule` ảnh hưởng scheduling Pod mới theo cơ chế scheduler, không nhất thiết đuổi các Pod đã có.
- `NoExecute` có hiệu ứng khác, liên quan cả việc eviction Pod không dung sai tương ứng.
- `PreferNoSchedule` là ưu tiên mềm, không phải một ranh giới cách ly.
- `spec.nodeName` có thể khiến **bỏ qua đường chọn node thông thường của scheduler**; nếu tenant có thể đặt tùy ý, một chính sách chỉ dựa trên taint/selector là chưa đủ.
- Quyền tạo/patch Pod binding, sửa Node labels, chọn `schedulerName` hoặc cấu hình scheduling khác cũng cần review theo khả năng thực của cluster.

**Kết luận:** Labels, affinity, taints/tolerations là **công cụ bố trí**, không tự tạo security authorization. Isolation phải được **thực thi bằng API policy, quyền quản trị node, RBAC và admission**, đồng thời xác minh thực tế.

### 7.3. Ví dụ kiến trúc high-trust / low-trust

```mermaid
flowchart TD
  API["Kubernetes API + RBAC + Admission"]
  API --> H["Pool HIGH: node labels được bảo vệ, taint"]
  API --> L["Pool LOW: node dành cho code chưa tin cậy"]
  H --> PA["Payments: secrets giới hạn, RuntimeDefault"]
  H --> PB["Service chứa dữ liệu nhạy cảm"]
  L --> PC["CI PR jobs: ephemeral, sandboxed"]
  L --> PD["Tenant-uploaded workload"]
  N["Network/Identity/Storage policies"] --> H
  N --> L
```

Sơ đồ vẫn có **một API/control plane**; nếu chính cluster-admin bị chiếm hoặc API RBAC bị cấu hình sai, sự phân biệt node pool có thể bị vượt qua. Với ranh giới tin cậy rất cao, cần cân nhắc **cụm/địa bàn quản trị/identity riêng**, không chỉ pool trong cùng cluster.

### 7.4. Phân quyền ai được vào pool nào

Một chính sách thực tế có thể quy định:

| Subject | Được tạo workload ở đâu? | Các trường cần admission kiểm tra |
|---|---|---|
| Đội payments được duyệt | `sensitive` namespace và high-trust pool | Node placement bắt buộc, image provenance, service account, security context |
| Đội ứng dụng nội bộ | Namespace riêng và pool nội bộ | Không yêu cầu high-trust pool, không privileged/hostPath tùy ý |
| CI job từ PR | Runner namespace và low-trust/sandbox pool | Không dùng production credential, không `nodeName` tự do, không socket host |
| Node/platform operator | Quản lý node và agent T0 theo vai trò | Quyền riêng, audit, approval và change control |

**Admission phải kiểm tra cả dữ liệu cung cấp từ client.** Chỉ dựa vào convention rằng “dev không bao giờ đặt `hostPath`” không phù hợp khi các team có khả năng tạo YAML tùy ý.

## 8. Pod Security Admission, RBAC và kiểm soát cấu hình host

### 8.1. Pod Security Standards

Kubernetes **Pod Security Standards (PSS)** có các mức Privileged, Baseline và Restricted; **Pod Security Admission (PSA)** có thể thực thi các yêu cầu đó theo namespace thông qua chế độ `enforce`, `audit`, `warn`.

Trong nhiều cluster, mức **Restricted** cho Linux workload yêu cầu những thuộc tính như:

- Chạy non-root theo chính sách tương ứng.
- Không cho phép container privileged.
- Không cho phép host namespaces và một số kiểu host access không an toàn.
- Drop `ALL` capabilities; danh sách add rất hạn chế.
- Không nâng đặc quyền, dùng seccomp profile phù hợp (ví dụ RuntimeDefault/Localhost).
- Kiểm soát volume types theo tiêu chuẩn của phiên bản PSS.

Quy tắc cụ thể phụ thuộc phiên bản Kubernetes và trường `spec.os.name`. Khi thiết kế, cần đọc **PSS của phiên bản đang chạy**, không giả định danh sách trên là bản thay thế toàn bộ policy.

**PSA không phân loại được “T1/T2/T3” theo mã nguồn** và cũng không tự biết node pool của một tenant. Để bảo vệ node pools, cần thêm admission rule tương ứng.

### 8.2. Những chính sách cần kết hợp

| Lớp | Policy tối thiểu nên xét | Mục đích |
|---|---|---|
| Kubernetes API | RBAC least privilege theo namespace/identity | Ngăn tenant tạo/đổi tài nguyên ngoài quyền |
| Pod admission | PSS Restricted/Baseline theo loại workload | Chặn cấu hình host access/privilege nguy hiểm |
| Placement admission | Chỉ chấp nhận selector, affinity, taint toleration được phép; kiểm tra `nodeName` | Ngăn tenant chủ động vào node tier cao |
| Node label trust | Nhãn được bảo vệ, NodeRestriction khi phù hợp, RBAC sửa Node giới hạn | Tránh node tự khai mình là high trust |
| Image admission | Registry allowlist, digest/signature/scan policy | Giảm image không được kiểm duyệt ở tầng nhạy cảm |
| Service identity | Service account riêng, RBAC và cloud workload identity tối thiểu | Tránh lateral movement qua API/credential |
| Runtime | Non-root, drop ALL, seccomp, LSM, read-only rootfs, resource limits | Giảm phạm vi syscall/quyền và resource exhaustion |
| Network/storage | Default-deny khi phù hợp, PVC/volume boundaries, egress | Ngăn đi ngang qua mạng/dữ liệu dùng chung |

**Đừng xem policy như lớp “đóng dấu compliance” đơn lẻ.** Một Pod vượt qua Restricted có thể vẫn có token đọc dữ liệu quan trọng theo RBAC; một Pod được chặn hostPath vẫn có thể gọi một backend quá rộng nếu network/auth cho phép.

### 8.3. Về `ResourceQuota`, `LimitRange` và PriorityClass

Các cơ chế này giúp quản lý tài nguyên và availability:

- `ResourceQuota`: ngăn namespace dùng vượt quota đối tượng hoặc request/limit tổng hợp theo chính sách.
- `LimitRange`: đặt/kiểm tra defaults và giới hạn cho container/Pod trong namespace.
- `PriorityClass` và preemption: điều khiển mức ưu tiên scheduling; nếu tenant được chọn ưu tiên quá cao, có thể gây tác động không mong muốn đến workload quan trọng.

Chúng **không xác thực mức tin cậy của mã**. Cần RBAC/admission bảo vệ việc chọn PriorityClass hoặc tài nguyên có thể ảnh hưởng người khác.

## 9. Khi nào nên dùng sandbox runtime hoặc VM?

### 9.1. Mục tiêu của sandbox

Container thông thường có thể thực hiện syscall trên kernel host trong phạm vi seccomp/capabilities/LSM. Một số sandbox runtime cố gắng **giảm bề mặt syscall đi thẳng vào kernel host** hoặc tạo guest kernel được cách ly qua hypervisor.

| Hướng tiếp cận | Mô hình khái quát | Đánh đổi |
|---|---|---|
| **gVisor-like sandbox** | Một lớp xử lý nhiều syscall ở user space thay vì để ứng dụng tương tác trực tiếp với đầy đủ kernel host | Khác biệt tương thích syscall, networking/storage và độ trễ; cần đánh giá kernel host còn tiếp xúc tới đâu |
| **Kata Containers-like VM sandbox** | Container workload chạy trong môi trường máy ảo nhẹ có guest kernel | Chi phí khởi tạo, memory, device passthrough và vận hành guest kernel/hypervisor |
| **VM/microVM theo job/tenant** | Mỗi job/tenant nhận VM với guest kernel tách khỏi host/tenant khác | Tốn tài nguyên hơn, cần quản trị VM image, network, snapshot/credential và cleanup |

Tên sản phẩm chỉ là ví dụ kiến trúc; thực tế phụ thuộc bản phát hành, nền tảng hỗ trợ và cấu hình node. **Sandbox không tự giải quyết lỗi authentication, nhúng Secret vào image hoặc egress quá rộng.**

### 9.2. Kubernetes RuntimeClass

Kubernetes cho phép dùng `RuntimeClass` để yêu cầu một handler runtime phù hợp:

```yaml
# Phần Pod spec minh họa; handler "sandboxed" phải được
# nền tảng cài và cấu hình trên các node tương ứng.
apiVersion: v1
kind: Pod
metadata:
  name: isolated-job
  namespace: untrusted-lab
spec:
  runtimeClassName: sandboxed
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: job
      image: registry.example.com/jobs/worker@sha256:REPLACE_WITH_VETTED_DIGEST
      command: ["/app/worker"]
      resources:
        requests:
          cpu: "250m"
          memory: "256Mi"
        limits:
          cpu: "1000m"
          memory: "512Mi"
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Manifest trên **không chạy được nguyên trạng** nếu namespace, image, binary hoặc handler `sandboxed` không tồn tại. Nó không tự cài gVisor/Kata. RuntimeClass có thể kèm scheduling/overhead để tránh schedule lên node thiếu handler, nhưng **cấu hình thực tế do nền tảng quản lý**.

Các việc phải xác minh trước khi lựa chọn:

1. Node nào hỗ trợ handler, và tenant có được phép chỉ định RuntimeClass nào?
2. Guest kernel/sandbox runtime được ai cập nhật, có advisory/CVE và telemetry riêng không?
3. Pod có dùng network/volume/device đặc thù, GPU, ptrace hoặc syscall mà sandbox không hỗ trợ?
4. Resource overhead và latency/throughput có phù hợp SLO?
5. Có fallback không an toàn khi handler thiếu không? Admission có chặn bỏ RuntimeClass bắt buộc không?
6. Nếu cần phần cứng hoặc dữ liệu nhạy cảm, hypervisor/storage/network boundary có phù hợp threat model không?

### 9.3. Vì sao dedicated cluster có thể cần thiết

Node pool riêng trong một cluster vẫn có thể dùng chung:

- Control-plane API, admission và RBAC admin.
- Cloud IAM account/project hoặc mạng quản trị.
- CI/CD, registry, secrets backend, signing infrastructure.
- Storage backend, DNS, observability và nhiều service hạ tầng.

Nếu tenant T3 có yêu cầu cách ly pháp lý, mã độc thử nghiệm hoặc khả năng control-plane compromise phải được giới hạn, có thể cần **cluster và identity domain riêng**, thậm chí account/network riêng. Nhưng điều đó chỉ tăng hiệu quả khi tổ chức **thực sự quản lý riêng** access, secrets, patching và incident response.

## 10. Thiết kế cho CI và workload do bên ngoài điều khiển

### 10.1. Vì sao build runner đặc biệt nhạy cảm?

CI chạy command từ repository, dependency install scripts, Dockerfile build stages và công cụ third-party. Nếu runner xử lý pull request chưa đáng tin và đồng thời có:

- Token ghi registry hoặc ký artifact của production.
- Quyền truy cập runtime socket hoặc daemon builder của host.
- Shared workspace/cache không được phân vùng.
- IAM role rộng hoặc đường mạng tới hệ thống nhạy cảm.
- Co-residency với workload production chứa Secret.

thì rủi ro không chỉ nằm trong container build: nó liên quan **chuỗi cung ứng và quyền vận hành**.

### 10.2. Kiến trúc ưu tiên

| Vùng | Cấu hình đề xuất | Mục tiêu |
|---|---|---|
| PR chưa tin | Runner/job **ephemeral**, pool low-trust, sandbox/VM nếu phù hợp | Không giữ trạng thái/quyền giữa các lần build |
| Build đã review | Runner tách quyền, image builder được duyệt | Cho phép dùng credential build tối thiểu |
| Signing/release | Pipeline/tài khoản tin cậy riêng, yêu cầu approval | Không để code PR trực tiếp chạm signing key |
| Artifact registry | Pull/push permission theo repository và lifecycle | Tránh credential đa dụng có quyền ghi toàn registry |
| Cache/artifacts | Xác minh provenance và phân tách write/read trust domain | Hạn chế poisoning và rò rỉ giữa tenant |
| Network | Egress tối thiểu theo nguồn dependency được phép | Giảm đường ra/đường tới hệ thống nhạy cảm |

Không đồng nhất “container builder không privileged” với “không còn rủi ro”: builder có thể chạy script bất kỳ, dùng network, mount cache và trao đổi với registry. Cần đánh giá **identity và hạ tầng build**.

### 10.3. Tách credential theo giai đoạn

Một pipeline an toàn hơn thường:

1. Kiểm tra PR/code trên runner T3 **không** có production secrets.
2. Tạo artifact hoặc bản kiểm chứng tạm thời với quyền hạn chế.
3. Chỉ sau khi qua review/policy, thực hiện build/release theo trust domain phù hợp.
4. Ký/đẩy artifact bằng danh tính khác, phạm vi registry tối thiểu.
5. Deploy qua service account/admission được kiểm soát; không đưa quyền cluster-admin vào container job.

Việc tách identity theo giai đoạn tạo **ranh giới bảo mật hiệu quả ngay cả khi scheduler nhầm lẫn**, nhưng không thay yêu cầu tách node/VM khi mối đe dọa là shared kernel.

## 11. Ma trận threat model cho một node đa tenant

### 11.1. Lập bảng đường tấn công → kiểm soát

| Tài sản | Điểm vào | Đường tác động | Kiểm soát ưu tiên | Bằng chứng cần thu |
|---|---|---|---|---|
| Kernel/node host | Code T3 chạy trong container | Lạm dụng syscall/lỗi kernel/runtime | Kernel/runtime patched, seccomp, capabilities; **tách node/sandbox** theo risk | Node image, kernel active, RuntimeClass, securityContext |
| Runtime/daemon | Socket host được mount nhầm | Điều khiển lifecycle workload, host resource | Cấm runtime socket cho app, admission/RBAC, tách builder | Pod mounts, admission events, runtime config |
| Secret của T1 | Volume/token được chia sẻ hoặc API permission rộng | Đọc dữ liệu trái phép | Secret per workload, RBAC, encryption, volume boundaries | Pod specs, ServiceAccount, RBAC review |
| Network service nội bộ | Egress T3 đến backend nhạy cảm | Lateral movement không cần escape | NetworkPolicy, service auth/mTLS, egress controls | Allow/deny connection tests, flow logs |
| Host filesystem | HostPath/CSI mount sai phạm vi | Rò rỉ hoặc thay đổi file host/tenant | Restricted policy, PVC boundaries, node hardening | Volumes, mount policy, CSI events |
| CPU/RAM/PID/disk | Job tạo tải lớn hợp lệ hoặc do lỗi | DoS/noisy neighbor | Requests/limits, quota, pids, node pools | Cgroup metrics, node pressure, PDB/evictions |
| Signing/registry | CI từ PR có credential release | Supply-chain tampering | Segregated signing/release identity, provenance | Pipeline permissions, image digest, audit |
| Kubelet/cloud identity | Metadata/credential lộ qua host/path/network | Quyền quản trị node/cloud | Identity isolation, metadata controls, RBAC, no host mounts | Identity policies, token inventory |
| Thông tin nhạy cảm qua phần cứng | Đồng đặt tenant có khả năng quan sát | Side-channel tùy nền tảng | VM/physical isolation theo đánh giá rủi ro | Threat assessment, VM/host placement |

### 11.2. Ưu tiên bằng rủi ro, không chỉ theo độ “nguy hiểm” của tên setting

Một cách đánh giá đơn giản:

\[
\text{Mức rủi ro ưu tiên}\approx \text{khả năng xảy ra}\times\text{mức tác động}
\]

Đây là **mô hình định tính**, không phải phép đo số học chính xác. Khả năng xảy ra phụ thuộc mức đối thủ kiểm soát code/config, kernel/runtime exposure, các lớp chống đỡ và đường truy cập. Mức tác động phụ thuộc danh tính/secret/host mà workload có thể chạm và số Pod/tenant cùng node.

Ví dụ:

- Một công cụ nội bộ chạy `hostNetwork` có thể có rủi ro được chấp nhận trong một node chuyên biệt đã kiểm soát.
- Một job PR công khai yêu cầu `privileged + hostPath runtime socket` là tổ hợp rủi ro lớn, kể cả khi CPU limit thấp.
- Một API chứa signing key chạy cạnh job T3 có rủi ro cao hơn cùng API chạy cạnh service T2 cùng trust domain, dù cả hai đều dùng Linux namespaces.

Quyết định isolation cần có **risk owner** ký nhận; không cho phép một team tự nâng trust tier chỉ bằng đổi label YAML.

## 12. Kiểm kê rủi ro trên Kubernetes bằng thao tác chỉ đọc

**Mục đích:** Tìm bằng chứng liệu workload khác trust tier có thể đồng đặt trên một node và những Pod nào có quyền host đáng chú ý.

**Điều kiện:** Chỉ dùng trên cluster mà bạn có quyền `get/list` tương ứng. Những lệnh sau không sửa tài nguyên; tuy vậy output có thể chứa tên namespace, IP và metadata nội bộ, vì thế chỉ lưu và chia sẻ trong kênh được phép. Không cần quyền cluster-admin cho mọi bước; điều chỉnh phạm vi theo RBAC sẵn có.

### 12.1. Node inventory

```bash
# Xem node, OS, kernel/runtime version ở mức tổng quan.
kubectl get nodes -o wide

# Liệt kê label và taint theo quyền được cấp.
kubectl get nodes --show-labels
kubectl describe node NODE_NAME

# Mở thông tin một node cụ thể để kiểm tra nodeInfo và spec.taints.
kubectl get node NODE_NAME -o yaml
```

Hỏi khi đọc kết quả:

1. Node có label `trust-tier` được bảo vệ phù hợp hay chỉ có nhãn tùy ý?
2. Có taint cho pool high/low không? Taint effect là gì?
3. Node có `Ready` và đang chạy runtime/kernel đúng baseline không?
4. Có workload từ namespace nhiều tầng tin cậy chạy trên cùng node không?
5. Ai có quyền thay label/taint hoặc patch node qua Kubernetes API?

Lệnh `kubectl get node -o yaml` mô tả cấu hình mà API đang lưu, **không tự chứng minh** rằng control plane đã bật NodeRestriction hoặc admission policy tùy chỉnh. Phải đối chiếu cấu hình và bằng chứng enforcement qua nhóm nền tảng.

### 12.2. Pod inventory và cấu hình an toàn

```bash
# Xem Pod theo node và namespace.
kubectl get pods -A -o wide
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide

# Đọc cấu hình của đúng một Pod được phép quan sát.
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
```

Trong Pod YAML, kiểm tra:

| Đường cấu hình | Điều tìm kiếm |
|---|---|
| `spec.nodeName` | Pod có cố định node trực tiếp, bỏ qua lựa chọn scheduler mặc định? |
| `spec.nodeSelector` và `spec.affinity.nodeAffinity` | Có ràng buộc nơi chạy theo trust tier không? |
| `spec.tolerations` | Có cho phép vào tainted node pool khác mức tin cậy không? |
| `spec.runtimeClassName` | Có yêu cầu sandbox handler được quản lý không? |
| `spec.hostPID/hostIPC/hostNetwork` | Có dùng namespace của host không? |
| `spec.volumes[].hostPath` | Có mount đường dẫn host nhạy cảm không? |
| `spec.containers[].securityContext` | `privileged`, `capabilities`, `allowPrivilegeEscalation`, read-only filesystem |
| `spec.securityContext.seccompProfile` | RuntimeDefault/Localhost/Unconfined và override từng container |
| `spec.serviceAccountName`, `automountServiceAccountToken` | Danh tính API và token được mount hay không |
| `spec.containers[].resources` | CPU/memory/ephemeral-storage request/limit hợp lý? |

Nhớ xem **init containers, sidecars và ephemeral containers** nếu có; một main container Restricted không bảo đảm mọi container khác có quyền tương tự. Volume `hostPath` có thể được mount chỉ vào một container, nhưng vẫn là đường truy cập host của Pod cần đánh giá.

### 12.3. Kiểm tra quyền Kubernetes API ở phạm vi được phép

```bash
# Kiểm tra quyền của chính danh tính đang dùng trong namespace LAB.
kubectl auth can-i create pods -n untrusted-lab
kubectl auth can-i get secrets -n untrusted-lab
kubectl auth can-i update nodes

# Đọc policy labels của namespace LAB.
kubectl get namespace untrusted-lab --show-labels
```

`kubectl auth can-i` kiểm tra một câu hỏi authorization tại thời điểm gọi theo quyền hiện tại; không chứng minh toàn bộ admission policy đã chặn mọi manifest xấu. RBAC quyết định **ai được gửi request**, admission có thể quyết định **manifest hợp lệ hay không** sau authorization. Cần test cả hai trong quy trình kiểm tra an toàn.

### 12.4. Báo cáo đồng đặt workload

Lập một bảng theo **node**, không chỉ theo namespace:

| Node | Trust label được bảo vệ? | Pod T1 | Pod T2 | Pod T3 | Agent T0 có host access? | Kết luận sơ bộ |
|---|---|---:|---:|---:|---|---|
| node-a (giả định) | Có | 2 | 0 | 0 | CNI/CSI được review | Đúng placement dự kiến |
| node-b (giả định) | Không rõ | 0 | 4 | 3 | Logging agent | Cần điều tra co-residency T2/T3 |
| node-c (giả định) | Có | 0 | 0 | 5 | Agent tối thiểu | Pool cho T3 |

Các dòng trên là **dữ liệu giả lập**. Muốn đánh giá rủi ro, phải xem cụ thể các credential, quyền mount, loại sandbox và node/cluster boundaries; việc hai cấp xuất hiện cùng node là dấu hiệu để kiểm tra, không tự động là một exploit.

## 13. Lab: kiểm thử chính sách không cho workload mức thấp vào node mức cao

Bài thực hành này mô tả cách **quan sát và kiểm chứng thiết kế** trong một cluster lab. Không thay taint/label/admission trên production. Nếu bạn chỉ có quyền đọc, có thể hoàn thành phần phân tích mà không tạo Pod.

### 13.1. Kiến trúc mục tiêu

Giả định lab có sẵn:

- Namespace `sensitive-lab` thuộc tầng T1.
- Namespace `untrusted-lab` thuộc tầng T3.
- Node/pool high và low do quản trị viên lab tạo trước.
- High pool có protected trust label và taint; low pool có label tương ứng.
- Admission policy từ chối Pod T3 yêu cầu high-trust node, `nodeName` tự do, hostPath, privileged và runtime không đúng chính sách.

Nếu lab **chưa cài** admission rule tách trust tier, bài kiểm thử có thể cho thấy rủi ro tồn tại; không xem kết quả Pod được scheduler chấp nhận là “hệ thống bảo mật đúng”.

### 13.2. Bước 1 — Đọc chính sách và vị trí node

```bash
kubectl get namespace sensitive-lab untrusted-lab --show-labels
kubectl get nodes --show-labels
kubectl get pods -n sensitive-lab -o wide
kubectl get pods -n untrusted-lab -o wide
```

Ghi nhận số Pod theo node, các node có labels/taints nào, có Pod không khớp trust tier không. Nếu node pool chưa tồn tại, **không tự gắn nhãn/taint node đang phục vụ tenant khác**.

### 13.3. Bước 2 — Mẫu Pod không đặc quyền của T3

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-check
  namespace: untrusted-lab
spec:
  automountServiceAccountToken: false
  nodeSelector:
    example.com.node-restriction.kubernetes.io/trust-tier: "low"
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: check
      image: registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST
      command: ["/app/health-check"]
      resources:
        requests:
          cpu: "50m"
          memory: "64Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Mẫu chỉ mô tả cấu hình; cần image có executable `/app/health-check`, digest hợp lệ, label/node đúng trước khi chạy. Không dùng dữ liệu thật hay Secret của T1 trong lab.

### 13.4. Bước 3 — Kiểm tra admission bằng server-side dry run

Sau khi **người vận hành lab** đặt manifest ở một đường dẫn được phép như `/tmp/untrusted-check.yaml`, có thể thử:

```bash
# Chạy trong môi trường lab với quyền tạo Pod tương ứng.
# Server-side dry-run kiểm tra API/admission mà không lưu Pod mới.
kubectl apply --dry-run=server -f /tmp/untrusted-check.yaml
```

**Kỳ vọng:** Manifest hợp lệ theo policy T3 được chấp nhận cho dry run. Nếu bị từ chối, đọc thông báo admission và kiểm tra đúng policy/version. Server-side dry-run không chứng minh Pod sẽ chạy được: image/handler/node capacity vẫn cần kiểm chứng.

Để kiểm tra rằng **T3 không được yêu cầu high pool**, người học có thể sửa một **bản sao test** của manifest để đặt trust-tier thành `high` và kiểm tra dry-run trên cluster lab; **không** deploy Pod cố ý sai policy. Khi admission được thiết kế đúng, request không hợp lệ phải bị từ chối. Nếu được chấp nhận, báo cáo **policy gap**, không thử tiếp bằng cách nhảy vào node T1.

### 13.5. Bước 4 — Ma trận kiểm thử có kiểm soát

| Tình huống | Kết quả mong đợi | Nếu khác kỳ vọng |
|---|---|---|
| T3 yêu cầu node tier low, non-root, drop ALL | Admission cho phép; chạy được nếu node/image/handler hợp lệ | Xem namespace policy và quyền |
| T3 sửa selector sang high tier | Bị policy placement từ chối | Kiểm tra admission/tenant role, **không deploy** trên node T1 |
| T3 tự đặt `spec.nodeName` tới high node | Bị policy từ chối | Ngăn đường bypass scheduler |
| T3 khai `privileged: true` | Bị PSS/admission từ chối | Xem baseline PSS và policy enforcement |
| T3 mount host runtime socket | Bị policy từ chối | Xem hostPath deny rules |
| T1 được deploy vào high pool bởi identity được duyệt | Admission cho phép, scheduler chọn đúng node | Kiểm tra label/taint, capacity, affinity |
| Node high pool không còn label tin cậy | T1 không được schedule sai node | Xác minh node label control và default-deny placement |

Tất cả test thay đổi manifest/scheduling đều cần quyền và phạm vi **cluster lab**. Không thực hiện test nguy hiểm bằng cách cấp hostPath/socket thật hoặc chạy lệnh thay đổi node trên cluster sản xuất.

### 13.6. Bước 5 — Báo cáo kết quả lab

Một báo cáo có ích phải ghi:

```text
Cluster/environment:            <lab, không phải production>
Workload trust tier:           <T1/T2/T3>
Identity/namespace:           <vai trò/namespace>
Node label/taint policy:      <kiểu nhãn và taint>
Admission policy/version:     <tên policy có thật>
Manifest digest/revision:     <nguồn kiểm soát>
Expected node pool:           <high/low>
Result server-side dry-run:   <allow/deny + lý do>
Result scheduling/health:     <nếu có phép triển khai thực tế>
Evidence:                    <API event, Node/Pod spec>
Owner / follow-up:           <người phụ trách>
```

**Đừng tự ghi “PASS” nếu chưa xác minh được policy đang bật.** Thiếu dữ liệu là `UNKNOWN/NEEDS_VERIFICATION`, không phải bằng chứng cách ly tốt.

## 14. Giám sát runtime và phát hiện vi phạm trust boundary

Một thiết kế cách ly chỉ đáng tin khi có thể phát hiện drift hoặc hành vi bất thường.

### 14.1. Những tín hiệu nên giám sát

| Tín hiệu | Câu hỏi điều tra | Nguồn bằng chứng phù hợp |
|---|---|---|
| Pod high-risk mới chạy trên high-trust node | Admission/placement có bị vượt qua? | Pod-to-node mapping, labels/taints, audit |
| Pod yêu cầu `privileged`/host namespace | Ai tạo, có ngoại lệ được duyệt không? | Kubernetes audit, admission decisions |
| Pod có hostPath tới socket/thư mục nhạy cảm | Quyền nào được đưa vào workload? | Pod spec, policy and admission logs |
| Workload đổi RuntimeClass | Có mất sandbox bắt buộc không? | Pod manifest, node handler inventory |
| Node label hoặc taint bị sửa | Ai có quyền và tại sao? | Kubernetes audit và change record |
| Service account bắt đầu đọc Secret/Pod ngoài phạm vi | Danh tính hoặc RBAC có bị lạm dụng? | API audit, RBAC review |
| CNI/NetworkPolicy không chặn luồng deny | Data plane hoặc policy có regression? | Allowed/denied connectivity tests, CNI logs |
| PIDs/memory/disk pressure tăng từ một namespace | Có noisy neighbor hay resource exhaustion? | Node/cgroup metrics, events, SLO |
| Kernel/runtime/agent phiên bản không đúng | Có node drift hoặc bản vá thiếu? | Host inventory, node image, advisory |
| Log hoặc cảnh báo từ agent đặc quyền | Có dấu hiệu bị chiếm hoặc hoạt động ngoài baseline? | Runtime telemetry, app/host audit |

Một Pod bị restart hoặc một event `EPERM` **không tự chứng minh container escape**. Phải liên kết tình huống với hành vi, quyền, nguồn sự kiện và thời điểm; ưu tiên giảm false positives.

### 14.2. Các chỉ số cần gắn với dịch vụ

Đừng chỉ đo CPU node trung bình. Với T1/T3 co-residency, cần xem:

- CPU throttling, memory pressure, PIDs pressure và disk/IO của **node lẫn container**.
- Latency p95/p99, throughput và error rate của workload nhạy cảm.
- Pod eviction, Pending và lịch autoscaler/rolling update.
- Network policy enforcement và egress anomaly.
- RuntimeClass thực tế, host security configuration và drift theo node pool.

Nếu một job T3 làm latency T1 tăng, dù chưa có truy cập trái phép, đó vẫn là **thất bại cách ly availability** cần xử lý, không chỉ “vấn đề hiệu năng”.

## 15. Ứng phó khi nghi ngờ một node shared-host bị xâm nhập

### 15.1. Tình huống kích hoạt

Ví dụ: SOC phát hiện một Pod T3 đã có host access ngoài baseline; cùng node có T1 workload và agent T0. Chưa rõ có container escape hay không. Mục tiêu là **giảm tác động, giữ bằng chứng và tránh lây lan/khôi phục vội vào hạ tầng chưa đáng tin**.

### 15.2. Playbook theo vai trò

1. **Ghi phạm vi ban đầu.** Lấy node name, pool, Pod/container IDs, namespace, image digest, owner, service accounts, runtime/kernel version, thời điểm event và Pod placement.
2. **Xác thực dấu hiệu.** Phân biệt Pod spec được phép nhưng sai policy với hành vi runtime bất thường hoặc nghi ngờ host compromise. Đọc admission/audit, telemetry và nguồn sự kiện liên quan.
3. **Kích hoạt phối hợp.** Thông báo incident commander, SRE/platform, security và các service owner của mọi Pod **cùng node**; không chỉ team sở hữu Pod nguồn.
4. **Khoanh vùng bằng biện pháp được duyệt.** Có thể hạn chế scheduling, network egress, credential hoặc cô lập node theo runbook. **Không tự động drain/xóa/reboot** khi cần thu thập forensic hoặc khi có rủi ro dịch chuyển Pod nguy hiểm.
5. **Bảo toàn chứng cứ.** Theo quy trình pháp lý/nội bộ: giữ logs, audit, manifest, process/network telemetry và snapshot phù hợp; kiểm soát truy cập và chain of custody.
6. **Đánh giá ảnh hưởng rộng hơn.** Secret/token của mọi Pod trên node, node identity, metadata/IAM, runtime socket, CSI volumes, registry và control-plane credentials có khả năng bị chạm không?
7. **Xử lý credential.** Thu hồi/xoay vòng những credential thực sự có khả năng lộ, áp least privilege mới và hạn chế quyền API. Xem token nào có thể tự được rotate bởi hệ thống; không coi xóa Pod là đủ.
8. **Khôi phục tin cậy.** Khi nghi host compromise, ưu tiên **reimage/replace node từ nguồn được kiểm duyệt** thay vì chỉ restart container nghi vấn; thực hiện theo hướng dẫn incident response và điều kiện dữ liệu.
9. **Triển khai workload sạch.** Rebuild/redeploy từ image digest đã xác thực, kiểm tra Secret mới, labels/taints/admission, RuntimeClass, network/storage policy và security context.
10. **Xác minh hậu khôi phục.** Kiểm tra không còn đồng đặt sai tier, node security baseline, workload SLO, runtime telemetry và không còn dấu hiệu bất thường.
11. **Rút kinh nghiệm.** Cập nhật threat model, admission rule, CI runner separation, node pool placement, patching và incident playbook.

### 15.3. Vì sao “chỉ xóa Pod nguồn” có thể chưa đủ?

Nếu hành vi chỉ là lỗi ở app container, việc thay Pod có thể xử lý phần triệu chứng. Nhưng nếu **host kernel, runtime, daemon hoặc credential node đã bị chiếm**, những Pod mới schedule tới node đó cũng có thể bị ảnh hưởng.

Ngược lại, **không phải mọi nghi vấn đồng nghĩa host đã bị chiếm**. Quyết định thay node, xoay credential hoặc dựng cluster mới phải dựa trên bằng chứng và mức tin cậy mà tổ chức yêu cầu.

### 15.4. Phân biệt phòng ngừa và xử lý hậu sự cố

| Khi chưa có sự cố | Khi nghi ngờ ranh giới bị vượt |
|---|---|
| Admission chặn hostPath/privileged ngoài chuẩn | Thu thập chính xác manifest nào đã được chấp nhận và vì sao |
| Đặt T3 vào pool riêng | Xác minh Pod nào đồng đặt tại thời điểm event |
| Rotate secrets theo chính sách định kỳ | Đánh giá và xoay những credential có khả năng đã lộ |
| Cập nhật kernel/runtime, theo dõi CVE | Đối chiếu bản vá và dấu hiệu tấn công; quyết định reimage/replace |
| Giám sát CPU/memory/PIDs và audit | Giữ timeline và forensic, phân biệt DoS với host compromise |
| Test NetworkPolicy/RBAC | Tìm đường đi ngang và xác nhận enforcement sau khôi phục |

## 16. Tình huống thực tế

### Tình huống A — PR job và payments chạy cùng node

Một nhóm tiết kiệm chi phí bằng cách để CI runner cho các PR bên ngoài và `payments-api` chạy chung worker pool. Runner có CPU/memory limit, image riêng và Kubernetes Namespace riêng. Nhóm cho rằng như vậy đã đủ.

**Phân tích:**

- CI job có thể chạy code chưa review; độ tin cậy **khác** app thanh toán.
- Kubernetes Namespace và cgroups giảm một số rủi ro, nhưng cả hai vẫn có thể chia sẻ kernel/runtime/host.
- Nếu runner có registry credential, hostPath hoặc runtime socket, rủi ro càng tăng.
- Một job tiêu thụ I/O/network quá lớn vẫn có thể ảnh hưởng payments dù memory limit hợp lý.

**Đề xuất:** Tách CI runner sang node/pool hoặc VM/sandbox riêng theo risk. Runner ephemeral, không mount socket host hay production credential. Payments có node placement được admission kiểm tra, Pod security và image controls. Đo latency/noisy-neighbor trước/sau và theo dõi drift.

**Không kết luận:** “Mọi job PR sẽ thoát container.” Điều cần xử lý là **đặt đường tấn công có khả năng xảy ra cạnh tài sản giá trị cao**.

### Tình huống B — Namespace tách rồi vẫn đọc được dịch vụ nhạy cảm

Tenant T3 chỉ có quyền tạo Pod trong namespace riêng, nhưng một container có thể kết nối TCP tới API nội bộ T1 và gửi request.

**Phân tích:** Namespace Kubernetes tách tên tài nguyên API; không mặc nhiên chặn mọi kết nối giữa Pod. NetworkPolicy nếu có phải được CNI hỗ trợ và thực thi trên đúng luồng; API T1 vẫn phải tự xác thực và ủy quyền.

**Đề xuất:** Thiết kế default-deny phù hợp cho T3, kiểm soát egress/ingress hai phía theo CNI, workload identity/mTLS nếu thích hợp, test flow allow/deny và xác minh RBAC. Không dựa vào việc “khác namespace” để thay authentication.

### Tình huống C — Toleration bị dùng sai như giấy phép bảo mật

Pool nhạy cảm có taint `security.example.com/trust-tier=high:NoSchedule`. Tenant T3 có quyền viết Pod manifest và thêm toleration giống T1.

**Phân tích:** Toleration chỉ khiến Pod **không bị loại vì taint tương ứng**. Nếu tenant có thể tự chọn selector/affinity hoặc `nodeName`, lớp scheduling có thể bị lạm dụng trừ khi admission/RBAC chặn.

**Đề xuất:** Bảo vệ label node bằng NodeRestriction và quyền API phù hợp; admission kiểm tra placement, từ chối request high tier từ T3 và khóa `nodeName` nếu cần. Kết hợp positive/negative test trong lab, không tự động cho phép Pod T3 chạy trên high node để chứng minh lỗi.

### Tình huống D — App non-root nhưng sidecar gắn hostPath

Ứng dụng T1 đã dùng `runAsNonRoot`, `capabilities.drop: ["ALL"]` và seccomp RuntimeDefault. Nhưng sidecar debug được cấu hình `hostPath` tới thư mục host và chạy privileged.

**Phân tích:** App container được harden không làm sidecar privileged tự biến mất. Sidecar chia sẻ Pod network/volume tùy cấu hình; cả Pod có bề mặt host access khác thiết kế ban đầu.

**Đề xuất:** Xóa quyền debug mặc định, chuyển sang quy trình debugging được cấp phép; review từng container và host volumes bằng Pod Security admission. Nếu một agent hạ tầng cần quyền cao, tách trách nhiệm và bảo vệ node/identity của agent.

### Tình huống E — Noisy neighbor gây outage nhưng không có escape

Một job xử lý dữ liệu T3 tạo rất nhiều tiến trình và ghi file tạm. Node xuất hiện `PIDPressure` và `DiskPressure`, một dịch vụ T2 bị Evicted.

**Phân tích:** Đây là sự cố **availability** từ tài nguyên dùng chung; không cần có exploit kernel. Giới hạn CPU/memory đơn lẻ có thể thiếu vì số task và ephemeral storage vẫn tăng.

**Đề xuất:** Điều chỉnh pids controller/`podPidsLimit`, ephemeral-storage quota và cơ chế retry/cleanup; kiểm tra node capacity và tách pool theo trust tier để tránh ảnh hưởng T1/T2. Phân tích events, metrics và ứng dụng trước khi nâng limit.

### Tình huống F — Sandboxed runtime chưa được cài đủ node

Một nhóm yêu cầu `runtimeClassName: sandboxed` cho T3. Một số Pod `Pending` hoặc không khởi tạo sau khi autoscaler tạo node mới.

**Phân tích:** RuntimeClass không tự cài runtime handler trên mọi node. Nếu node mới thiếu handler, scheduling/runtime có thể không đáp ứng yêu cầu. Chuyển Pod sang runtime thông thường để “chạy được” có thể phá ranh giới đã phê duyệt.

**Đề xuất:** Chuẩn hóa node image có sandbox runtime/handler, RuntimeClass scheduling/overhead và admission bắt buộc cho T3. Verify trên node mới; giữ hệ thống **fail closed** khi thiếu sandbox, hoặc đưa vào cơ chế khôi phục được owner phê duyệt.

### Tình huống G — Host đã bị nghi chiếm nhưng Pod được reschedule

SOC ghi nhận dấu hiệu có thể liên quan quyền host. Nhóm vận hành chỉ xóa Pod nghi vấn; scheduler tạo Pod thay thế trên **cùng node**.

**Phân tích:** Nếu host/kernel/runtime hoặc credential node đã bị chiếm, Pod mới trên node đó không được bảo đảm sạch. Nhưng cũng cần xác minh mức bằng chứng, tránh tuyên bố host compromise khi chưa điều tra.

**Đề xuất:** Kích hoạt incident runbook, thu thập evidence, khoanh vùng scheduling và identity, đánh giá cả Pod khác cùng node; cân nhắc reimage/replace node theo mức rủi ro, rồi kiểm chứng workload và policy trước phục vụ lại.

## 17. Bài tập tự đánh giá

### Bài tập 1 — Vẽ trust boundary

Một cluster có:

- `public-api`: tiếp nhận HTTP từ Internet, nằm trong namespace `frontend`.
- `billing`: xử lý giao dịch và dùng database secret.
- `runner`: chạy script từ PR công khai.
- `log-agent`: DaemonSet cần đọc một thư mục log host.

**Yêu cầu:**

1. Gán mức T0/T1/T2/T3 và ghi lý do, không dựa vào tên ứng dụng.
2. Vẽ những thành phần nào dùng chung kernel nếu chạy một node.
3. Nêu ít nhất năm tài sản hoặc đường tác động giữa hai trust tiers.
4. Chọn node pool/sandbox/cluster isolation cho từng workload.
5. Đặt ra ba giả định cần kiểm tra trước khi quyết định.

**Gợi ý:** `log-agent` có thể thuộc T0 vì host access; `runner` T3 khi thực sự chạy code chưa tin cậy; `public-api` nhận input công khai nên phải xem nguy cơ RCE và dữ liệu nó nắm, không mặc nhiên chỉ thuộc T2.

### Bài tập 2 — Đọc manifest có vấn đề

Xét **manifest cố ý không an toàn, chỉ dùng để phân tích**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: external-job
  namespace: untrusted-lab
spec:
  hostNetwork: true
  hostPID: true
  nodeName: high-node-example
  tolerations:
    - key: security.example.com/trust-tier
      operator: Equal
      value: high
      effect: NoSchedule
  volumes:
    - name: host-runtime
      hostPath:
        path: /var/run
  containers:
    - name: job
      image: registry.example.com/jobs/unreviewed@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-runtime
          mountPath: /host-run
```

**Không áp dụng manifest này lên cluster.** Hãy đánh dấu tất cả đường host access và cách bypass scheduling có thể liên quan. Đưa ra một manifest an toàn hơn về mặt thiết kế: non-root, drop ALL, no-new-privileges, seccomp RuntimeDefault, không host namespace/hostPath, node selector low-trust và sandbox khi policy yêu cầu.

**Câu hỏi thêm:** Vì sao chỉ gỡ `privileged` vẫn chưa đủ nếu còn hostPath tới tài nguyên host và quyền network/API rộng?

### Bài tập 3 — Taints, tolerations và nodeSelector

Cho các điều kiện:

- Node H được gắn protected label `trust-tier=high` và taint `trust-tier=high:NoSchedule`.
- Node L có label `trust-tier=low`.
- Một Pod T3 chỉ khai toleration cho high, không có nodeSelector.
- Pod T1 khai nodeSelector high nhưng quên toleration.

**Hỏi:**

1. Pod T3 có bắt buộc được schedule lên Node H không?
2. Pod T1 có bảo đảm vào được Node H không?
3. Ai phải có quyền cấp/duyệt toleration và selector?
4. Nếu Pod T3 khai `nodeName: H`, vì sao phải có admission policy bảo vệ?
5. Trường hợp nào `NoExecute` khác `NoSchedule`?

**Gợi ý:** Toleration **không chọn** node; nodeSelector chọn node nhưng có thể bị taint chặn. Chính sách isolation cần kết hợp placement và authorization.

### Bài tập 4 — Ma trận biện pháp bảo vệ

Điền cơ chế phù hợp:

| Mối đe dọa | Chỉ dùng cgroups đủ? | Chỉ dùng NetworkPolicy đủ? | Kiểm soát bổ sung |
|---|---|---|---|
| CI job làm đầy disk/đẩy node vào DiskPressure | ? | ? | ? |
| T3 gọi backend T1 qua network | ? | ? | ? |
| Image T3 có thể thử syscall kernel không cần thiết | ? | ? | ? |
| Sidecar có quyền đọc host runtime socket | ? | ? | ? |
| Hai tenant cùng host chịu rủi ro side-channel CPU cache | ? | ? | ? |
| Tenant có Kubernetes API permission đọc Secret | ? | ? | ? |

**Gợi ý:** Có những trường hợp NetworkPolicy giúp nhưng **application auth** vẫn bắt buộc; cgroups giúp DoS nhưng không bảo vệ bí mật; đặc quyền host phải được hạn chế từ manifest/admission và node isolation.

### Bài tập 5 — Thiết kế kiểm thử placement

Bạn được giao xác minh chính sách T3 không được vào high-trust pool trên cluster lab.

1. Liệt kê các nguồn bằng chứng: labels, taints, NodeRestriction, RBAC, admission, Pod spec và actual Pod placement.
2. Viết ba ca `server-side dry-run` với manifest hợp lệ và không hợp lệ.
3. Chọn hành vi mong đợi khi Pod cố đặt `spec.nodeName`.
4. Nếu manifest T3 tới high pool được admission **chấp nhận**, bạn báo lỗi như thế nào mà không thực sự schedule nó lên node nhạy cảm?
5. Nếu node mới do autoscaler tạo thiếu protected label, nên fail open hay fail closed? Giải thích trade-off.

**Gợi ý:** Đánh giá cả policy enforcement và kết quả bố trí; không chỉ xem nhãn trong Git.

### Bài tập 6 — Quyết định giữa các phương án cách ly

Một nền tảng nhận code người dùng tải lên, chạy tối đa vài phút rồi hủy. Code có thể dùng network, filesystem tạm và nhiều process; không cần GPU. Có ba lựa chọn:

- Container cùng node với dịch vụ production.
- Dedicated low-trust node pool dùng Kubernetes Pod Security và sandbox phù hợp.
- VM/microVM riêng cho từng job, identity ngắn hạn và cleanup sau khi kết thúc.

Hãy so sánh **kernel boundary, blast radius, startup overhead, compatibility, observability, cost, identity, secret và khả năng incident response**. Đề xuất lựa chọn theo mức rủi ro đã nêu, thay vì mặc định công nghệ đắt nhất luôn tốt nhất.

### Bài tập 7 — Incident tabletop

Giả sử SOC thấy T3 Pod trên node có T1 service. Một manifest đã được tạo với `hostPID` và hostPath ngoài baseline nhưng chưa thấy dấu hiệu host escape.

Viết timeline xử lý gồm:

1. Xác minh nguồn manifest và quyền của danh tính tạo Pod.
2. Kiểm tra admission, Pod/node placement và thời điểm thay đổi.
3. Quyết định dừng scheduling hoặc cô lập theo runbook.
4. Phối hợp giữ chứng cứ và đánh giá credential/volume có thể đã lộ.
5. Chọn điều kiện reimage/replace node.
6. Kế hoạch khôi phục Pod T1 lên hạ tầng đáng tin.
7. Kiểm chứng sau sự cố và sửa gap policy.

**Gợi ý:** Không tự xóa Pod hoặc reboot node trước khi xem nhu cầu forensic và mức tác động. Không gọi đây là “đã bị container escape” nếu chưa có bằng chứng.

### Bài tập 8 — Phản biện tám khẳng định

Đánh giá **đúng, sai hoặc chỉ đúng khi có điều kiện**:

1. “Khác Kubernetes Namespace thì không thể cùng host.”
2. “Container dùng `RuntimeDefault` thì không cần vá kernel.”
3. “Taint là cơ chế authorization bảo mật, tenant không thể tự tạo toleration.”
4. “`nodeSelector` chỉ an toàn khi dữ liệu node label và quyền sửa Pod/Node được kiểm soát.”
5. “Tách node pool là tách luôn Kubernetes control plane và cloud account.”
6. “NetworkPolicy mặc định là giải pháp quota băng thông cho noisy-neighbor.”
7. “Một service có thể bị ảnh hưởng bởi workload cùng node mà không có container escape.”
8. “Nếu nghi host bị chiếm, chỉ cần tạo Pod thay thế trên đúng host đó.”

**Đáp án định hướng:** Câu 4 và 7 thể hiện các nguyên tắc đúng; các câu còn lại sai như khẳng định tuyệt đối. Hãy nêu điều kiện, scope và cơ chế kiểm chứng thay vì chỉ trả lời một từ.

## 18. Checklist trước khi cho nhiều trust tiers chia sẻ hạ tầng

### Phân loại workload và kiểm soát quyền

- [ ] Có danh sách owner, mức tin cậy, nguồn code/image và data classification của từng workload.
- [ ] Không để job PR/tenant-controlled image tự động được coi ngang mức với production T1/T2.
- [ ] Xác định attacker có quyền input, code execution, image control, Pod spec hay Kubernetes API ở mức nào.
- [ ] Service account/token, Kubernetes RBAC và cloud identity được phân quyền tối thiểu theo workload.
- [ ] Secret chỉ mount vào container thực sự cần; không có production secret trong untrusted CI runner.

### Bảo vệ host và runtime

- [ ] Kernel, OCI/CRI runtime, kubelet, CNI/CSI, sandbox và agent có inventory/patch policy.
- [ ] Không dùng `privileged`, `hostPath`, host namespaces hoặc runtime socket cho ứng dụng thông thường.
- [ ] Container chạy non-root khi khả thi, drop `ALL` capabilities, không nâng đặc quyền.
- [ ] Seccomp và AppArmor/SELinux theo khả năng hỗ trợ được áp đúng, có test chức năng.
- [ ] Resources CPU/memory/PIDs/ephemeral-storage và node capacity đủ tránh DoS/noisy-neighbor.
- [ ] Node agents T0 có scope quyền, image source, credential và telemetry được review.

### Placement và cách ly tenant

- [ ] T1 và T3 **không đồng đặt trên cùng node** nếu risk assessment yêu cầu tách.
- [ ] Node labels dùng cho trust isolation được bảo vệ, ví dụ qua NodeRestriction và RBAC phù hợp.
- [ ] Selector/required affinity và taints/tolerations được cấu hình đồng bộ.
- [ ] Admission policy ngăn tenant tự chọn high tier, `nodeName` hoặc RuntimeClass không được phép.
- [ ] Node pool/RuntimeClass được cài đồng nhất; autoscaler không tạo node thiếu baseline.
- [ ] Nếu dùng sandbox/VM, đã kiểm chứng handler, guest kernel/hypervisor, version, security updates và overhead.
- [ ] Đã đánh giá rủi ro control plane/identity/network/storage còn dùng chung giữa các node pools; cần cluster riêng thì có quyết định cụ thể.

### Bằng chứng, vận hành và sự cố

- [ ] Đã chạy negative test admission, network allow/deny, kiểm kê Pod/node placement trên môi trường cho phép.
- [ ] Đã theo dõi placement drift, privileged Pod, hostPath, taint/label change và API audit.
- [ ] Có dashboard resource pressure và SLO theo node/tenant, không chỉ trung bình toàn cluster.
- [ ] Có playbook bảo toàn chứng cứ, khoanh vùng node, đánh giá các Pod cùng node và credential rotation.
- [ ] Có quy trình dựng lại node từ image đáng tin và xác minh an toàn trước scheduling lại.
- [ ] Có người phê duyệt mọi ngoại lệ khi buộc phải đồng đặt trust tiers khác nhau.

## 19. Tài liệu tham khảo

- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): chia sẻ cluster, tenant isolation và các mô hình bảo vệ.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): `nodeSelector`, node affinity và cách chọn nơi chạy.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): hiệu lực của taints, tolerations, `NoSchedule` và `NoExecute`.
- [Kubernetes — NodeRestriction admission controller](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction): bảo vệ một số node labels và quyền kubelet.
- [Kubernetes — Node authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): phạm vi quyền kubelet tới API.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các mức Privileged, Baseline, Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforcement, cảnh báo và audit theo namespace.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): chọn container runtime handler và scheduling/overhead.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): chính sách mạng cho Pod và giới hạn tùy CNI.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, seccomp và LSM.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory/ephemeral-storage requests và limits.
- [Kubernetes — Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): giới hạn quyền theo danh tính.
- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): giới hạn và theo dõi tài nguyên nhóm tiến trình.
- [gVisor — Documentation](https://gvisor.dev/docs/): kiến trúc sandbox, hướng dẫn và giới hạn tính năng.
- [Kata Containers — Project](https://katacontainers.io/): sandbox container dựa trên máy ảo nhẹ.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): đánh giá an toàn nền tảng container, rủi ro và kiểm soát.

## Tổng kết

Khi workload có mức tin cậy khác nhau dùng chung host, vấn đề không chỉ là một container có thể nhìn thấy Pod khác hay không. **Kernel, OCI/CRI runtime, agent quyền host, CPU/RAM/I/O, network, storage và đường quản trị** có thể trở thành điểm chia sẻ ảnh hưởng lẫn nhau.

Nguyên tắc thiết kế an toàn gồm: **xác định trust tier theo quyền kiểm soát mã và giá trị tài sản; tránh đồng đặt code chưa tin cậy với workload nhạy cảm khi risk assessment yêu cầu; thực thi placement bằng admission/RBAC và nhãn node được bảo vệ; áp least privilege, seccomp, resource limits và network/storage/identity policy; dùng sandbox/VM hoặc cluster riêng khi cần ranh giới mạnh hơn; giám sát và có khả năng khôi phục host đáng tin.**

Đặc biệt, **Kubernetes Namespace và taint không tự là ranh giới bảo mật của shared kernel**. Hiệu quả cách ly phải được xác minh bằng cấu hình được áp dụng, quyền người tạo Pod, kiểm thử policy, vị trí workload thực tế và bằng chứng runtime.



