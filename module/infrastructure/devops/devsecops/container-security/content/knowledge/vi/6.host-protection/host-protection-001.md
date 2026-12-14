# Lựa chọn hệ điều hành host và giảm dịch vụ không cần thiết

> **Bối cảnh học tập:** Bài thuộc chương **Bảo vệ host** trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt quá trình thiết kế và build image, quét lỗ hổng, lập SBOM, bảo vệ registry, chạy workload với quyền Linux tối thiểu, quản lý secret, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Ở bài này, đối tượng bảo vệ là **hệ điều hành của máy chạy container và các dịch vụ có thể tác động tới nó**.

Container chia sẻ kernel với host. Vì vậy, dù image đã được ký, quét lỗ hổng và chạy non-root, một node thiếu bản vá, có daemon quản trị mở ra mạng ngoài hoặc có quyền truy cập runtime socket quá rộng vẫn tạo ra rủi ro lớn cho nhiều workload cùng lúc. **Lựa chọn host OS** và **giảm dịch vụ không cần thiết** là hai quyết định nền tảng để giảm diện tích tấn công, giới hạn đường đi của kẻ tấn công và đơn giản hóa công tác vận hành.

Không có một hệ điều hành "an toàn nhất" cho mọi môi trường. Một bản Linux tối giản không tự bảo đảm bảo mật nếu thiếu khả năng cập nhật hoặc hỗ trợ driver; một bản Linux phổ thông vẫn có thể đáp ứng tiêu chuẩn cao khi được cấu hình, vá và giám sát đúng. Mục tiêu là **lựa chọn được một nền tảng có thể duy trì an toàn**, thay vì chỉ chọn nền tảng có số lượng package thấp nhất.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt host OS với filesystem của container image và giải thích rủi ro phát sinh vì workload chia sẻ kernel, daemon và tài nguyên node.
2. Xây dựng bộ tiêu chí đánh giá host OS: vòng đời hỗ trợ, cập nhật, tính tương thích Kubernetes/OCI, kernel, bảo vệ truy cập, tính bất biến, khả năng quan sát và phục hồi.
3. So sánh Linux đa dụng được harden, hệ điều hành chuyên chạy container và node do nền tảng Kubernetes quản lý theo **trade-off thực tế**.
4. Kiểm kê dịch vụ, socket, timer, cổng nghe, daemon và đơn vị quản lý cấu hình; phân loại theo nhu cầu nghiệp vụ và phụ thuộc kỹ thuật.
5. Đề xuất cách giảm dịch vụ có kiểm soát: phát hiện, đánh giá, thử nghiệm, triển khai dần, đo hiệu quả và rollback.
6. Liên kết hardening host với IAM, mạng, runtime, Kubernetes admission, giám sát, vá lỗi và ứng phó sự cố.

## 2. Host nằm ở đâu trong mô hình bảo mật container?

Một container không có kernel Linux độc lập. Các tiến trình container sử dụng **kernel của host**, trong khi namespaces, cgroups, Linux capabilities, seccomp, AppArmor/SELinux và runtime tạo các giới hạn cô lập.

~~~mermaid
flowchart TB
    A["Source + Dockerfile + dependencies"] --> B["CI build / image scan / SBOM"]
    B --> C["Registry + chữ ký / provenance"]
    C --> D["Kubernetes admission / Deployment"]
    D --> E["Container runtime trên node"]
    E --> F["Pod A: ứng dụng"]
    E --> G["Pod B: ứng dụng"]
    F --> H["Kernel Linux dùng chung"]
    G --> H
    H --> I["Host OS: kernel, dịch vụ, network, storage, identity, audit"]
    J["Quản trị host / API quản lý / SSH"] --> I
    K["CNI / CSI / kubelet / node agents"] --> I
~~~

**Ba lớp cần phân biệt:**

| Thành phần | Chức năng | Rủi ro nếu suy luận sai |
|---|---|---|
| **Image / filesystem container** | Cung cấp executable, thư viện và file của ứng dụng | Image ít package không làm host kernel hoặc daemon tự được vá |
| **Container runtime** (ví dụ containerd, CRI-O, Docker Engine trong môi trường phù hợp) | Tạo/quản lý container, làm việc với kernel và image | Runtime socket bị lộ có thể cho phép thao tác container vượt quyền ứng dụng |
| **Host OS / node** | Chứa kernel, driver, system services, tài nguyên, network, logging và quyền quản trị | Một sự cố kernel/host có thể ảnh hưởng nhiều Pod cùng node, kể cả image sạch |

Trong Kubernetes, **control plane node** và **worker node** có trách nhiệm khác nhau. Những node control plane tự quản lý thường có các thành phần như API server, controller-manager, scheduler và có thể etcd tùy kiến trúc. Worker node thường chạy kubelet, container runtime, CNI/CSI và các node agent. Mô hình managed Kubernetes có thể ẩn phần control plane khỏi người dùng. Không áp một danh sách "tắt dịch vụ" chung cho mọi vai trò.

### Tình huống mở đầu

Nhóm vận hành ba worker node cho `orders-api`. Image đã quét không có CVE nghiêm trọng, Pod giới hạn quyền và không mount hostPath. Một node vẫn có **web dashboard quản trị thử nghiệm** đang lắng nghe trên mọi giao diện mạng, dùng mật khẩu cũ và không được vá. Nếu dịch vụ đó bị chiếm, kẻ tấn công có thể có chỗ đứng trực tiếp trên host mà không cần khai thác ứng dụng trong Pod.

Vấn đề chính ở đây là **bề mặt tấn công của node**, không phải thuộc tính của image. Bài học sẽ trả lời: làm sao chọn host OS phù hợp để duy trì và giảm những điểm vào không phục vụ chạy workload?

## 3. Mô hình đe dọa đối với host container

Trước khi chọn hệ điều hành, hãy xác định tài sản, ranh giới tin cậy và các con đường ảnh hưởng.

| Tài sản cần bảo vệ | Đường tấn công có thể có | Hậu quả có thể xảy ra | Kiểm soát quan trọng |
|---|---|---|---|
| Kernel, kernel modules, driver | CVE chưa vá, module/driver không cần hoặc quyền kernel quá rộng | Vượt cô lập container, mất tính toàn vẹn node | OS được hỗ trợ, vá kernel, giới hạn module và quyền |
| Kubelet và container runtime | API/Unix socket truy cập không hợp lệ, dịch vụ cấu hình sai | Thao tác container, đọc metadata hoặc truy cập workload trái phép | Giới hạn quyền file/socket, TLS/auth, firewall, audit |
| SSH, tài khoản quản trị và dịch vụ remote | Credential lộ, brute force, daemon không vá | Chiếm quyền host hoặc tài khoản quản trị | IAM/MFA phù hợp, bastion, khóa, log và hạn chế mạng |
| Network stack, firewall, CNI | Port mở thừa, rule không đồng nhất, cấu hình network sai | Truy cập dịch vụ nội bộ hoặc truyền dữ liệu trái phép | Network segmentation, host firewall và policy cluster |
| Storage, CSI, mount và secret | Dịch vụ lưu trữ thừa, mount host path nhạy cảm, phân quyền sai | Đọc/sửa dữ liệu Pod, secret và tài nguyên host | Quản lý volume, DAC/LSM, giới hạn hostPath |
| Hệ thống cập nhật, package repository | Kho không tin cậy, mất hỗ trợ, bản vá không được triển khai | Duy trì lỗ hổng hoặc cung ứng phần mềm bị xâm phạm | Nguồn update tin cậy, phiên bản và bằng chứng triển khai |
| Audit, EDR/eBPF và log collector | Không có log, mất log hoặc agent bị tắt | Phát hiện muộn và điều tra thiếu bằng chứng | Audit trung tâm, kiểm soát quyền, health monitoring |
| Nền tảng provision và tài khoản cloud | Quyền cloud/API quản trị rộng, image node bị thay | Thay node, lấy đĩa/metadata, tác động nhiều host | IAM, secure boot nếu hỗ trợ, node image provenance |

**Giới hạn phạm vi:** Hardening host không thay thế việc kiểm tra image/SBOM, phân quyền Kubernetes và runtime detection. Nó làm giảm điểm vào ở tầng nền tảng và mức ảnh hưởng khi workload bị chiếm.

## 4. Các tiêu chí chọn hệ điều hành host

Một quyết định chọn host OS tốt là **quyết định có thể vận hành và kiểm chứng**, với tiêu chí ưu tiên khác nhau tùy bài toán.

### 4.1. Vòng đời sản phẩm và bản vá

Kiểm tra:

- Bản phân phối, kernel và node image có **thời hạn hỗ trợ** rõ ràng không?
- Nhà cung cấp có công bố security advisory và bản sửa CVE kịp thời không? Có SLA/đường xử lý bản vá khẩn cấp không?
- Có quy trình nâng cấp node theo phiên bản và tương thích Kubernetes/CRI/CNI/CSI không?
- Có khả năng rollback hoặc thay node khi bản cập nhật gây lỗi không? Cần xác định rõ rollback **image/OS** khác với rollback **dữ liệu**.
- Ai chịu trách nhiệm patch: tổ chức, dịch vụ Kubernetes managed, vendor của node OS hay từng lớp riêng?

Một bản OS đã **end of life (EOL)** không nên dùng cho workload mới. Việc OS vẫn khởi động được và đang chạy container bình thường không chứng minh nó còn nhận bản vá. Đừng chọn một distro chỉ vì quen thuộc mà không có kế hoạch cập nhật trong vòng đời vận hành.

### 4.2. Tương thích kernel, runtime và hệ sinh thái

Nhu cầu công nghệ cần kiểm tra trên **phiên bản thực**, không chỉ theo tên distro:

| Nhóm khả năng | Điều cần xác nhận |
|---|---|
| Kiến trúc CPU | AMD64, ARM64 hoặc kiến trúc cụ thể mà node/container image hỗ trợ |
| Kernel và OCI runtime | Runtime được hỗ trợ, phiên bản kernel, namespaces, capabilities và syscall cần thiết |
| Cgroups | Cgroup v2 hoặc cấu hình đúng cho kubelet/runtime, kế toán và giới hạn tài nguyên |
| Filesystem/overlay | OverlayFS hoặc filesystem phù hợp image snapshotter, mount option, inode/dung lượng và storage encryption |
| LSM | Có AppArmor hoặc SELinux hỗ trợ ở chế độ bảo vệ đúng theo policy và nền tảng |
| Seccomp | Kernel/runtime hỗ trợ cấu hình phù hợp, profile mặc định và profile tùy chỉnh nếu cần |
| Networking | CNI plugin, eBPF/BPF, IPVS/iptables/nftables khi được sử dụng, kernel module, IPv4/IPv6 và cấu hình DNS |
| Storage | CSI driver, NVMe/NFS/iSCSI nếu cần, encryption, multipath, filesystem hỗ trợ fsGroup |
| Kubelet/CRI | OS/node image tương thích version Kubernetes, plugin và yêu cầu của nhà cung cấp |
| Quan sát | Audit/journald, logs, metrics, tracing và công cụ điều tra phù hợp chính sách host |

**Ví dụ:** OS tối giản loại bỏ shell, package manager hoặc một số driver. Đây có thể là lợi ích khi chạy workload ổn định, nhưng nếu CNI hoặc CSI driver cần module không được cung cấp, triển khai sẽ không đạt yêu cầu. Không nên bỏ kiểm tra tích hợp chỉ vì OS có ít package.

### 4.3. Tính tối giản và tính bất biến

Một host OS hướng container có thể áp dụng **image-based update**, filesystem hệ thống chỉ đọc hoặc những cơ chế ngăn thay đổi trực tiếp. Lợi ích:

- Giảm phần mềm có thể bị khai thác và hạn chế drift cấu hình.
- Tạo node đồng nhất, dễ thay mới và đối chiếu trạng thái.
- Dễ quản lý theo một version/image thay vì gói phần mềm thay đổi rời rạc.

Đổi lại:

- Khả năng debug trên node có thể khác Linux đa dụng; thiếu shell/package manager có thể gây khó cho đội vận hành chưa chuẩn bị công cụ.
- Driver, module, agent bảo mật và custom tooling phải được **hỗ trợ chính thức**.
- Việc thay cấu hình thường đi qua API/manifest hoặc quy trình rebuild node, không qua chỉnh file trực tiếp.
- Cập nhật/rollback có giới hạn riêng và cần thử nghiệm tương thích cẩn thận.

**Tối giản chỉ là một yếu tố.** Một bản distro tối giản không được vá đều đặn có thể nguy hiểm hơn bản phổ thông được quản lý chặt chẽ.

### 4.4. Khả năng điều tra và giám sát

Hãy hỏi: khi phát hiện hành vi lạ, đội vận hành có thể thu thập **audit, node logs, trạng thái process, sự kiện network và metadata image** theo quy trình được phê duyệt không? Một OS ít công cụ có thể vẫn rất phù hợp nếu tổ chức có telemetry tập trung, công cụ debug tách biệt và playbook khôi phục rõ ràng.

Không nên mở SSH hoặc cài tiện ích quản trị rộng rãi lên mọi node chỉ để “tiện debug”; có thể dùng console/break-glass có kiểm toán hoặc node debug theo quy trình của nền tảng.

### 4.5. Nguồn gốc và tính toàn vẹn của host OS

Đánh giá:

1. Node image được tạo và phân phối bởi bên nào? Có kiểm chứng checksum, chữ ký hoặc attestation phù hợp không?
2. Boot chain có Secure Boot, measured boot, TPM/integrity checks hoặc biện pháp tương đương được hỗ trợ không?
3. Có quy trình phát hiện node image bị sửa khác bản được duyệt không?
4. Lựa chọn OS có cho phép cập nhật bảo mật kernel/microcode khi cần và thay node theo vùng lỗi không?
5. Có chính sách nguồn repository/module/driver không?

Secure Boot hoặc chữ ký image giúp **xác minh tính toàn vẹn ở một số giai đoạn**, không chứng minh OS không có lỗ hổng hoặc không thể bị xâm phạm khi chạy.

### 4.6. Tác động đến vận hành

Không chỉ tính bảo mật trên giấy, cần đo:

- Thời gian đưa node mới vào cluster và thay node lỗi.
- Thời gian triển khai bản vá khẩn, tổng tỷ lệ node được vá.
- Khả năng drain node, PodDisruptionBudget, đủ capacity khi rolling update.
- Chi phí quản trị, đào tạo, hỗ trợ vendor, tool và quy trình break-glass.
- Khả năng khôi phục khi mất node, mất registry hoặc control plane bị gián đoạn.

## 5. So sánh các hướng lựa chọn host OS

| Nhóm lựa chọn | Đặc điểm | Phù hợp khi | Trade-off chính |
|---|---|---|---|
| **Linux đa dụng được harden** (ví dụ Ubuntu Server LTS, RHEL hoặc distro được doanh nghiệp hỗ trợ) | Hệ sinh thái package, driver, công cụ vận hành rộng; kiểm soát cấu hình ở host | Tự quản lý hạ tầng, cần driver/agent đặc thù, đội có khả năng patch và harden | Cần quản trị package, service, drift và reboot bài bản |
| **OS chuyên cho container** (ví dụ Bottlerocket, Talos Linux, Flatcar Container Linux, Fedora CoreOS) | Thiên về cấu hình khai báo, bề mặt package nhỏ hoặc atomic/image-based update; tùy nền tảng | Node workload container tiêu chuẩn, ưu tiên tính đồng nhất và thay node | Cần kiểm tra mức hỗ trợ kernel/CNI/CSI, debug và quy trình vận hành riêng |
| **Node OS do managed Kubernetes cung cấp** (ví dụ node image dành riêng cho GKE/AKS/EKS) | Nhà cung cấp tích hợp image với cluster, node lifecycle và cấu hình bảo mật | Tổ chức muốn giảm gánh quản trị node; tuân theo nền tảng cloud | Quyền tùy chỉnh và trách nhiệm được chia theo mô hình shared responsibility |
| **OS cho edge/on-prem chuyên dụng** | Có thể cần phần cứng, driver, mạng offline hoặc bảo trì lâu dài | Edge, nhà máy, mạng hạn chế kết nối | Patch/rollback, log tập trung và quản trị fleet có thể phức tạp |

Các tên sản phẩm chỉ là **ví dụ nhóm kiến trúc**, không phải xếp hạng hoặc khẳng định mọi phiên bản đều được hỗ trợ trong mọi môi trường. Kiểm tra tài liệu và ma trận tương thích hiện hành của vendor/cloud trước khi chọn.

### 5.1. Quy tắc chấm điểm minh họa

Nhóm có thể dùng trọng số để thảo luận thay vì chọn theo thương hiệu:

| Tiêu chí | Trọng số ví dụ | OS A: Linux đa dụng được quản lý | OS B: chuyên container | OS C: managed node |
|---|---:|---|---|---|
| Bản vá và vòng đời hỗ trợ | 25% | Đánh giá bằng quy trình nội bộ | Đánh giá cập nhật image/rollback | Đánh giá SLA và node upgrade |
| Tương thích CNI/CSI/runtime | 20% | Driver/agent rộng | Cần proof of concept | Theo ma trận vendor |
| Bảo vệ kernel, LSM và integrity | 20% | Tự cấu hình và xác minh | Có thể tích hợp sâu | Theo tính năng nền tảng |
| Diện tích tấn công/dịch vụ | 15% | Cần harden kỹ | Thường tối giản hơn | Phụ thuộc node image |
| Vận hành và phục hồi | 10% | Đội tự quản lý | Cần quy trình riêng | Vendor hỗ trợ một phần |
| Observability và kiểm toán | 10% | Dễ tùy chỉnh | Cần tool phù hợp | Phụ thuộc dịch vụ |

**Cách chấm:** Thay những nhận định trên bằng điểm 1–5 **có bằng chứng thử nghiệm** trên node thực và nhân trọng số. Không tự cho điểm cao vì OS có tên “hardened”, không mặc định managed node có thể được tùy chỉnh tùy ý.

## 6. Kiến trúc host tối thiểu theo vai trò

Mục tiêu không phải "host chạy đúng một process" mà là **chỉ chạy những thành phần cần thiết để node làm đúng vai trò**.

### 6.1. Thành phần thường cần cho worker Kubernetes

Tùy distro và kiến trúc, node có thể cần:

- **System init / service manager** và dịch vụ nền thiết yếu cho boot, cgroups, hostname, time sync.
- **Kubelet** để quản lý Pod và trạng thái node.
- **Container runtime** tương thích CRI để tạo container và quản lý image.
- **Network services** cùng CNI agent/kernel modules/route/firewall cần cho Pod networking.
- **Storage/CSI agent** khi cluster dùng volume và driver tương ứng.
- **Log/monitoring/audit/EDR** được phê duyệt để duy trì khả năng quan sát.
- **Node provisioning/update/identity** theo nền tảng cloud hoặc on-prem.

Không giả định tên systemd unit luôn là `kubelet.service`, `containerd.service` hay `crio.service`. Một số OS dùng service manager hoặc mô hình đóng gói khác. Dịch vụ của CNI/CSI có thể chạy dưới **DaemonSet**, không xuất hiện như systemd service rõ ràng.

### 6.2. Control plane có tập dịch vụ khác

Trong cluster tự quản lý, control plane cần API server và các thành phần điều khiển, có thể dùng etcd cục bộ hoặc bên ngoài. Việc tắt nhầm dịch vụ etcd, quản lý chứng chỉ hoặc mạng API sẽ ảnh hưởng toàn cluster. Trên managed Kubernetes, đội vận hành có thể không có quyền hoặc không cần can thiệp control plane OS.

**Nguyên tắc quyết định:** Thiết kế baseline theo **vai trò + môi trường + công nghệ triển khai**, không dùng một file hardening chung xóa/tắt hàng loạt unit.

## 7. Giảm dịch vụ không cần thiết: hiểu đúng bề mặt tấn công

Một dịch vụ có thể tăng rủi ro vì nhận kết nối mạng, có quyền cao, xử lý dữ liệu không đáng tin hoặc cung cấp khả năng quản trị từ xa. Tuy nhiên, **không phải mọi service chạy nền đều lắng nghe trên mạng**; cũng không phải mọi cổng mở đều do một systemd service trực tiếp quản lý.

### 7.1. Những gì cần kiểm kê

| Đối tượng | Ví dụ | Vì sao cần xem |
|---|---|---|
| Systemd **service** | `sshd`, kubelet, runtime, agent | Chương trình nền, quyền chạy và dependency |
| Systemd **socket** | `*.socket` mở TCP/Unix socket và kích hoạt service khi cần | Service có thể không chạy nhưng socket vẫn nhận kết nối |
| Systemd **timer** | `*.timer` kích hoạt job định kỳ | Job không có process thường trực vẫn chạy theo lịch |
| Cron/job scheduler | Cron, system maintenance scripts | Dùng credential và quyền vào thời điểm định kỳ |
| Network listener | TCP/UDP/Unix socket | Điểm vào hoặc API nội bộ đang tiếp nhận kết nối |
| Kernel/module | Driver mạng, filesystem, bridge, BPF | Mở rộng kernel attack surface hoặc là dependency của container |
| DaemonSet/Pod đặc quyền | CNI, CSI, logging, security agents | Có thể tiếp xúc host filesystem, process và API |
| Cloud guest agent | Metadata/identity/update/VM guest tools | Có thể cần cho provisioning, chứng chỉ, mạng và phục hồi |
| Local account và quyền sudo | Quản trị viên, automation, break-glass | Có quyền sửa cấu hình host hoặc điều khiển runtime |

Một số dịch vụ như mDNS, web server demo, printer daemon, file sharing hoặc FTP server **có thể** thừa trên node chuyên chạy container. Tuy nhiên, không tắt theo tên trước khi xác nhận dependency; ví dụ NFS/iSCSI có thể cần cho CSI storage, DNS resolver/time sync có thể thiết yếu, SSH có thể là kênh break-glass đã được kiểm soát.

### 7.2. Phân loại theo nhu cầu và mức phơi lộ

Đề xuất bốn nhóm:

1. **Bắt buộc cho vai trò node:** Không tắt; cần harden, theo dõi và vá.
2. **Bắt buộc có điều kiện:** Chỉ bật ở node pool/scope có nhu cầu, chẳng hạn NFS client, storage plugin hoặc GPU service.
3. **Có thể thay thế bằng giải pháp an toàn hơn:** Ví dụ quản trị qua SSM/bastion/console thay vì mở SSH trên mọi node, tùy nền tảng và kế hoạch phục hồi.
4. **Không dùng và không có phụ thuộc:** Có thể **disable/remove** theo quy trình sau khi kiểm thử và có rollback.

**Giảm dịch vụ** bao gồm cả giảm quyền, giới hạn interface bind, firewall, xác thực, scope tài khoản, tài nguyên và tần suất chạy. Đôi khi không thể tắt dịch vụ quan trọng, nhưng có thể giới hạn chỉ cho subnet quản lý truy cập.

## 8. Kiểm kê host Linux dùng systemd (chỉ đọc)

Các ví dụ dành cho **host Linux lab được phép kiểm tra** có `systemd` và các tiện ích GNU phổ biến. Chạy lệnh kiểm kê, **không tự tắt dịch vụ trong production**. Distro tối giản hoặc OS bất biến có thể dùng công cụ/API khác.

### 8.1. Xác định OS/kernel và trạng thái cơ bản

~~~bash
cat /etc/os-release
uname -r
uname -m
hostnamectl
timedatectl status
~~~

Ghi tên OS, phiên bản, kiến trúc, kernel, thời điểm và vai trò node. `/etc/os-release` mô tả image OS; từ đó vẫn cần kiểm tra **thời hạn hỗ trợ và lịch cập nhật** theo vendor.

### 8.2. Liệt kê service đang chạy và service được bật

~~~bash
# Trạng thái service hiện đang chạy.
systemctl list-units --type=service --state=running --no-pager

# Các unit file đã được enable.
systemctl list-unit-files --type=service --state=enabled --no-pager

# Tìm unit lỗi ở thời điểm kiểm tra.
systemctl --failed --no-pager
~~~

**Chú ý khác biệt:**

- **Running**: đang hoạt động tại thời điểm đọc.
- **Enabled**: cấu hình để có thể tự kích hoạt theo quan hệ unit; không bảo đảm service đang chạy.
- **Disabled**: không tự bật theo cách enable thông thường nhưng **vẫn có thể được khởi động bởi dependency, socket, timer hoặc thao tác trực tiếp**.
- **Static**: không có cơ chế enable trực tiếp theo cách thông thường, nhưng có thể được kích hoạt bởi unit khác.
- **Masked**: liên kết tới `/dev/null` để ngăn khởi động theo đường systemd thông thường; dùng rất thận trọng vì có thể phá dependency.

Không suy ra "dịch vụ không tồn tại" chỉ vì không xuất hiện trong danh sách `running`. Cần kiểm tra socket/timer, container, process, cron và network listener.

### 8.3. Kiểm tra socket, timer và cổng đang nghe

~~~bash
systemctl list-sockets --all --no-pager
systemctl list-timers --all --no-pager

# TCP/UDP listeners và process, có thể cần quyền phù hợp để thấy PID.
sudo ss -lntup

# Unix domain sockets; hữu ích khi xem runtime socket.
sudo ss -xlpn
~~~

Phân tích kết quả `ss`:

| Trường quan sát | Ý nghĩa | Câu hỏi tiếp theo |
|---|---|---|
| `127.0.0.1:PORT` | Lắng nghe trên loopback IPv4 | Ai trên host/container network có thể đến được? Có proxy hay forwarding không? |
| `0.0.0.0:PORT` | Lắng nghe trên mọi interface IPv4 hiện có theo socket | Firewall, mạng quản lý và cloud security group có chặn từ ngoài không? |
| `[::]:PORT` | Lắng nghe IPv6 all-address; dual-stack phụ thuộc socket option | Có rule IPv6 phù hợp hay bị bỏ quên? |
| Unix socket `/run/...` | API qua filesystem socket | Owner, group, mode và quyền mount tới Pod như thế nào? |
| Không có TCP listener | Không có socket TCP lắng nghe trong phạm vi quan sát | UDP, Unix socket, timer, outbound agent và host-network Pod vẫn cần kiểm tra |

Không giả định firewall mặc định chặn tất cả cổng có `0.0.0.0`; cũng không giả định cổng mở từ Internet chỉ vì bind mọi địa chỉ. Cần đánh giá cùng routing, ACL, NAT và bảo mật cloud.

### 8.4. Xem cấu hình và phụ thuộc của một unit

Ví dụ với một unit có tên `<unit>.service` đã xác nhận tồn tại:

~~~bash
systemctl status <unit>.service --no-pager
systemctl cat <unit>.service
systemctl show <unit>.service -p User -p Group -p ExecStart -p FragmentPath
systemctl list-dependencies <unit>.service --all --no-pager
systemctl list-dependencies --reverse <unit>.service --all --no-pager
~~~

**Không dán các placeholder `<unit>` trực tiếp vào shell**; thay bằng tên unit thực tế đã kiểm tra. `systemctl cat` hiển thị unit và drop-in nếu có. Khi có sự khác biệt giữa cấu hình trên đĩa và trạng thái process hiện tại, cần xem thêm trạng thái systemd và các thay đổi đang chờ reload/restart.

### 8.5. Kiểm tra package và tiến trình ngoài systemd

Trên distro có công cụ tương ứng:

~~~bash
ps -eo pid,ppid,user,group,comm,args --sort=pid

# Debian/Ubuntu:
dpkg-query -W

# RHEL/Fedora và các hệ có RPM:
rpm -qa
~~~

**Không chạy cả hai truy vấn package rồi coi lỗi của công cụ không tồn tại là sự cố.** OS tối giản có thể không có `dpkg`/`rpm`; một số package do image-based update quản lý. Cần lựa chọn công cụ inventory đúng nền tảng.

Ngoài package host, xem danh sách Pod đặc quyền/hostNetwork/hostPath theo quyền Kubernetes được cấp. Một daemon chạy trong Pod có `hostNetwork: true` có thể mở cổng **trên node** mà kiểm kê systemd không thấy.

## 9. Nhận diện dịch vụ nên giữ, giới hạn hoặc cân nhắc loại bỏ

Không có danh sách "service thừa" áp dụng nguyên xi cho mọi host. Bảng là **gợi ý phân tích cho worker node**, phải xác minh với thiết kế cluster.

| Dịch vụ/nhóm | Trạng thái thường mong muốn | Vì sao |
|---|---|---|
| Kubelet, CRI/runtime, network/CNI thiết yếu | **Giữ và harden** | Điều khiển Pod, nối mạng, quản lý lifecycle |
| Time sync (ví dụ chronyd/systemd-timesyncd) | **Giữ một giải pháp phù hợp** | Lỗi thời gian ảnh hưởng TLS, chứng chỉ, logs và điều tra |
| Log/audit/security agent đã phê duyệt | **Giữ và giám sát** | Cần phát hiện, truy vết và ứng phó |
| DNS/network manager theo node OS | **Giữ khi là dependency** | Hỏng resolver/network có thể làm node mất kết nối cluster |
| CSI/NFS/iSCSI/multipath/GPU agents | **Có điều kiện** | Chỉ cần trên node pool có workload/storage tương ứng |
| SSH daemon | **Theo chính sách quản trị** | Có thể tắt nếu có phương án khẩn cấp tương đương; nếu giữ phải giới hạn người/mạng/quyền |
| CUPS/printer service | **Cân nhắc loại bỏ** trên node không dùng in ấn | Tránh listener, package và quyền không có nhu cầu |
| mDNS/Avahi discovery | **Cân nhắc loại bỏ** nếu không có discovery cần thiết | Giảm giao thức/daemon phát hiện thiết bị không phục vụ node |
| FTP/telnet/web dashboard thử nghiệm | **Ưu tiên loại bỏ hoặc thay bằng cơ chế an toàn** nếu không dùng | Tránh dịch vụ legacy và điểm quản trị mở |
| SMB/Samba/NFS server | **Chỉ giữ khi node chủ động cung cấp dịch vụ này** | Không đồng nhất NFS **client** dùng bởi CSI với NFS **server** không cần |
| Cron/timer jobs | **Kiểm từng job** | Một job bị bỏ quên có thể chạy với quyền cao hoặc credential cũ |
| Cloud guest agent/provisioner | **Theo nền tảng** | Có thể cần để gắn mạng/đĩa, nhận lệnh quản trị hoặc phục hồi |

**Hai ngộ nhận:**

- Tắt `sshd` không tự bảo vệ host nếu container runtime socket hay API quản trị cloud vẫn được truy cập trái phép.
- Tắt `auditd`/log collector để giảm số dịch vụ có thể **làm giảm khả năng phát hiện** và không phải một quyết định hardening tốt nếu tổ chức cần kiểm toán.

## 10. Kết nối dịch vụ với firewall và cổng Kubernetes

### 10.1. Không xử lý cổng bằng cách tắt nhầm thành phần

Trên Kubernetes node có thể xuất hiện các cổng của kubelet, API server, etcd, kube-proxy, CNI và ứng dụng/NodePort. Các cổng phổ biến như `10250` cho kubelet API hoặc `6443` cho Kubernetes API server phụ thuộc **vai trò và kiến trúc cluster**; việc dùng chúng không đồng nghĩa cho phép truy cập từ bất kỳ mạng nào.

Trên nền tảng cụ thể, cần lấy **port matrix chính thức của phiên bản và CNI**. Sau đó đặt quy tắc:

- Chỉ các nguồn quản trị/control plane cần thiết được kết nối tới API kubelet hoặc dịch vụ quản trị.
- Không phơi runtime API/socket sang mạng ngoài nếu không có thiết kế được phê duyệt và xác thực mạnh.
- Giới hạn inbound và outbound theo chức năng node; xem cả IPv4 lẫn IPv6.
- Không gỡ/tắt rule CNI, kube-proxy hoặc cloud networking chỉ vì thấy chúng tạo nhiều dòng firewall.

### 10.2. Host firewall, cloud security group và NetworkPolicy

| Lớp | Phạm vi | Câu hỏi |
|---|---|---|
| Cloud network ACL / security group | Luồng tới NIC/instance theo khả năng cloud | Kết nối từ Internet hoặc subnet nào tới node? |
| Host firewall (nftables/iptables/firewalld/ufw tùy môi trường) | Luồng vào/ra/forward trên Linux host | Có tương thích với CNI, proxy và runtime hiện dùng không? |
| CNI/Kubernetes NetworkPolicy | Luồng Pod theo khả năng plugin | Workload nào được kết nối tới workload/đích nào? |
| Application/service authentication | Người dùng/danh tính được phép gọi API | Có bảo vệ API dù packet đi qua firewall hợp lệ? |

Ví dụ Docker Engine có thể tự quản lý rule iptables/nftables để hỗ trợ NAT và published ports; các bản Docker/cấu hình host firewall có tương tác đặc thù. Đừng tắt tùy chọn `iptables` của Docker hoặc xóa những chain do runtime/CNI quản lý như một "hardening shortcut". Hãy dùng **cơ chế firewall được nhà cung cấp runtime hỗ trợ** và thử lưu lượng vào/ra sau thay đổi.

### 10.3. Phân biệt listener với khả năng truy cập thật

Một port nghe trên `0.0.0.0` cần được xem xét kỹ, nhưng quyết định rủi ro phải dựa trên **đường mạng thực tế**: route, NAT, host firewall, cloud ACL, authentication và người có thể kết nối. Ngược lại, một Unix socket chỉ có file permission yếu cũng là bề mặt tấn công dù không xuất hiện trong kết quả scan port TCP.

## 11. Quy trình giảm dịch vụ an toàn, có thể khôi phục

~~~mermaid
flowchart LR
    A["Inventory OS / unit / socket / port"] --> B["Xác nhận owner và phụ thuộc"]
    B --> C["Phân loại: cần / có điều kiện / thừa"]
    C --> D["Thiết kế thay đổi + rollback"]
    D --> E["Thử ở lab / canary node"]
    E --> F["Kiểm tra network, Pod, storage, log"]
    F --> G{"Đạt tiêu chí?"}
    G -->|"Có"| H["Rollout theo node pool"]
    G -->|"Không"| I["Rollback / phân tích lỗi"]
    I --> D
    H --> J["Theo dõi drift và kiểm kê định kỳ"]
~~~

### Bước 1 — Lập bản ghi trạng thái ban đầu

Với mỗi node/nhóm node, ghi:

~~~yaml
# Ví dụ schema inventory để lưu trong hệ thống quản trị cấu hình,
# không phải cú pháp bắt buộc của systemd hay Kubernetes.
node_role: worker
host_os: "<ten-va-version-da-xac-minh>"
kernel: "<kernel-thuc-te>"
container_runtime: "<runtime-va-version>"
kubernetes_version: "<version-thuc-te>"
network_plugin: "<ten-version-cni>"
storage_drivers: ["<driver-da-xac-minh>"]
service:
  unit: "<ten-unit-thuc-te>"
  process_owner: "<uid-gid-neu-co>"
  listener: "<protocol-dia-chi-port-neu-co>"
  dependency_owner: "<nhom-phu-trach>"
  business_justification: "<ly-do-can-hoac-khong-can>"
  decision: "retain|restrict|disable|remove"
  validation: "<duong-dan-bang-chung>"
~~~

Không dùng placeholder làm dữ liệu đầu vào thật. Phải ghi ngày kiểm tra và nguồn thông tin, vì service/Pod có thể thay đổi sau lần quét.

### Bước 2 — Xác định chủ sở hữu và phụ thuộc

Trước khi đề xuất loại bỏ:

1. Unit/service do **package, cloud provider, CNI, CSI, runtime hay nhóm ứng dụng** cài?
2. Service có listener mạng, timer, socket activation, local API hoặc cron không?
3. Kubelet, CRI, CNI, storage, DNS, log, health check, security agent có phụ thuộc nó không?
4. Khi service ngừng, node còn tham gia cluster? Pod có pull image, mount volume, resolve DNS và gửi log không?
5. Service là tùy chọn hay chỉ cần tại node pool đặc biệt?
6. Có phương án rollback và quyền khôi phục khi mất SSH/network không?

**Không xem đơn vị `disabled` là an toàn tuyệt đối** nếu socket vẫn mở; kiểm tra service/socket/timer/dependency cùng nhau.

### Bước 3 — Chọn biện pháp nhỏ nhất đáp ứng mục tiêu

| Biện pháp | Khi nào phù hợp | Rủi ro/vấn đề cần thử |
|---|---|---|
| Không cài package/service từ đầu | Node mới không cần tính năng | Cần xác nhận các dependency và node bootstrap |
| Giới hạn địa chỉ bind/listener | Dịch vụ vẫn cần chạy nhưng chỉ phục vụ local/management network | Application config, IPv6, forwarding |
| Firewall/ACL + auth | API phải tồn tại nhưng chỉ cho phép đúng nguồn và danh tính | Mất kết nối control plane nếu rule sai |
| `disable` hoặc không enable unit | Service không còn cần khởi động tự động | Socket/timer/dependency vẫn có thể khởi chạy |
| `stop` | Ngừng một phiên hoạt động trong lab/canary | Tác động ngay tới service phụ thuộc |
| `mask` | Muốn chặn khởi động qua systemd vì policy rõ ràng | Có thể chặn cả recovery/dependency; không dùng đại trà |
| Gỡ package | Service không dùng, cần loại mã khỏi host | Có thể gỡ thư viện/driver phụ thuộc; khó rollback nếu OS immutable |
| Thay node image | OS image-based, immutable hoặc managed lifecycle | Cần drain, test boot, rollout và khả năng trở lại image trước |

### Bước 4 — Thử trong lab hoặc node canary

Một số thao tác **minh họa cú pháp** với unit thử nghiệm `demo-discovery.service` do bạn tự tạo/quản lý trong **lab**. Không chạy nguyên văn nếu unit chưa tồn tại hoặc nếu đó là node production:

~~~bash
# Quan sát trước khi thay đổi.
systemctl status demo-discovery.service --no-pager
systemctl list-dependencies --reverse demo-discovery.service --all --no-pager

# Chỉ sau khi xác nhận không còn phụ thuộc, trong lab/canary.
sudo systemctl disable --now demo-discovery.service

# Xác minh cả trạng thái unit và listener.
systemctl is-enabled demo-discovery.service
systemctl is-active demo-discovery.service
sudo ss -lntup

# Rollback trong lab nếu chức năng bị ảnh hưởng.
sudo systemctl enable --now demo-discovery.service
~~~

`disable --now` tác động đến cả trạng thái enable và process đang chạy. **Lệnh đó không gỡ package**, cũng không bảo đảm socket hoặc dependency khác không khởi chạy unit. Nếu unit dùng socket activation, cần xem cả `.socket` liên quan; mọi thay đổi phải có owner và rollback đã được kiểm chứng.

Với OS bất biến hoặc managed node, **không cố gắng dùng systemctl/chroot như đường quản trị chính** nếu vendor đã cung cấp cơ chế cấu hình node image/update. Áp thay đổi vào image/manifest quản trị, thử ở node pool riêng và thay node theo quy trình.

### Bước 5 — Kiểm tra chức năng sau thay đổi

Tối thiểu:

- Kubelet báo node `Ready` và trạng thái không có điều kiện bất thường.
- Pod ứng dụng khởi tạo, restart, DNS resolve, kết nối backend và cập nhật readiness bình thường.
- Container runtime có thể pull image bằng digest; garbage collection không bị hỏng.
- CNI hỗ trợ kết nối và chính sách mạng mong đợi; có kiểm thử IPv4/IPv6 nếu dùng.
- CSI/PVC có thể attach/mount/unmount, volume permission hoạt động.
- Audit, log collector, metrics/security agent vẫn phát dữ liệu đúng.
- Đường quản trị và phục hồi khẩn vẫn hoạt động theo thiết kế.
- Không còn listener, package hoặc quyền thừa đã xác định là mục tiêu thay đổi.

### Bước 6 — Thay đổi theo từng node

Trong cluster có HA và đủ capacity, thường:

1. Xác nhận PodDisruptionBudget, capacity, workload có state và phụ thuộc local storage.
2. Cordon/drain node theo playbook Kubernetes, kiểm tra các DaemonSet, mirror Pod, Pod dùng local storage và các trường hợp không drain được.
3. Áp image/config đã kiểm chứng hoặc thay node; chờ Ready và health checks.
4. Cho node phục vụ workload theo quy trình, theo dõi lỗi và rollout dần qua nhóm node.
5. Nếu check không đạt, rollback theo playbook đã thử; không tiếp tục rollout chỉ vì "node đã boot".

Lệnh `kubectl drain` có các lựa chọn tác động đến Pod/data; bài này **không** cung cấp một lệnh drain dùng cho mọi cluster vì hành vi phụ thuộc workload. Chỉ thực hiện theo quy trình quản trị cụ thể với quyền được phê duyệt.

## 12. Quản lý danh tính và đường quản trị host

Giảm service phải đi cùng giảm **quyền điều khiển host**.

### 12.1. SSH và break-glass

Nếu dùng SSH:

- Giới hạn nguồn truy cập qua mạng quản trị/bastion và kiểm soát IAM.
- Ưu tiên xác thực bằng khóa/chứng chỉ theo chính sách, loại bỏ mật khẩu yếu và tài khoản không dùng.
- Tách tài khoản cá nhân/automation; log truy cập và leo quyền `sudo`.
- Quản lý phiên, quyền sao chép khóa, thu hồi khi thay người hoặc lộ credential.
- Cập nhật daemon SSH và thử khôi phục trước khi thay cấu hình.

Nếu chọn mô hình không SSH, cần **đường khôi phục tin cậy** như console/host management API được kiểm soát, khả năng reprovision node, log tập trung và playbook khi mất mạng.

### 12.2. Docker group và runtime socket

Trên Docker Engine rootful, người có quyền điều khiển Docker daemon thường có khả năng mạnh tương đương quản trị host. **Thành viên nhóm `docker` không nên được coi là user ít đặc quyền** chỉ vì không cần gõ `sudo` để chạy Docker. Cần kiểm tra mode/owner của Docker socket và cấm mount socket vào Pod thường.

Với Kubernetes, container runtime có thể dùng Unix socket để kubelet giao tiếp. Nếu một Pod được cấp `hostPath` tới socket runtime hoặc thư mục cha, nó có thể tăng đáng kể khả năng điều khiển container/node; vì vậy nên giới hạn quyền truy cập socket trên host và chặn mount không được phê duyệt ở admission.

`Rootless Docker` có thể giảm quyền của daemon và container bằng user namespaces khi môi trường hỗ trợ, nhưng **không thay thế kiểm tra tính tương thích, host hardening và IAM**. Trên Kubernetes, runtime/OS phải được lựa chọn theo hỗ trợ chính thức của cluster, không tự chuyển rootless cho node production khi chưa đánh giá.

### 12.3. Tài khoản dịch vụ và cloud identity

Kiểm kê:

- Tài khoản local có shell/sudo, `sudoers`/polkit, SSH authorized keys.
- Tài khoản automation và agent có thể chạy lệnh trên node.
- Node identity hoặc cloud instance role được cấp quyền gì để gọi API cloud.
- Credential kubelet/client cert, token bootstrap/rotation và secret trên đĩa.
- Quyền đọc log, chứng chỉ, kubeconfig, runtime socket, image cache và storage.

**Least privilege** áp dụng tới cả danh tính host và danh tính cloud. Không để vai trò node có quyền tạo/xóa rộng các tài nguyên cloud nếu kubelet/CNI/CSI chỉ cần một số thao tác cụ thể.

## 13. Bảo vệ kernel và cấu hình nền tảng

Chọn OS không thể tách khỏi cấu hình kernel thực chạy.

### 13.1. Kernel patch và reboot

Việc vá package người dùng không tự khắc phục CVE ở kernel đang chạy. Sau khi triển khai kernel mới, cần xác định **kernel thực chạy** bằng `uname -r` và chính sách reboot/live patch hợp lệ. Không coi "package manager báo đã cập nhật" là bằng chứng kernel đã nhận bản vá.

Với node image-based, nên có quy trình cập nhật image version, reboot/replace node và đối chiếu kernel sau update. Với live patch, phải kiểm tra phạm vi lỗ hổng và tình trạng vá theo vendor, không mặc định thay thế hoàn toàn reboot/nâng phiên bản.

### 13.2. LSM, seccomp và capabilities

- **SELinux/AppArmor**: đặt chính sách MAC khi được distro/runtime hỗ trợ; kiểm tra chế độ enforce và các profile/label thật.
- **Seccomp**: hạn chế syscall của container; áp `RuntimeDefault` hoặc profile đã kiểm thử, không đồng nhất với host firewall.
- **Linux capabilities**: tránh cấp `privileged`/`CAP_SYS_ADMIN` rộng cho ứng dụng; kiểm soát node agent đặc quyền.
- **Namespaces/cgroups**: đảm bảo kubelet/CRI tương thích; không bật/tắt tùy chọn kernel chỉ từ một checklist chung.

Host OS và runtime quyết định những khả năng này **có sẵn hay không**. Tuy nhiên Pod securityContext/admission mới quyết định workload yêu cầu chúng theo cách nào; phải kiểm tra cả hai đầu.

### 13.3. Kernel modules và sysctl

Module kernel bổ sung chức năng nhưng cũng mở thêm bề mặt mã chạy trong kernel. Có thể đặt policy module signing/allowlist hoặc vô hiệu hóa module không sử dụng **sau khi** hiểu yêu cầu CNI/CSI, overlayfs, bridge/netfilter, driver storage/GPU và môi trường.

Các khóa cấu hình `sysctl` liên quan network stack, hardening và kernel behavior rất đa dạng. Một giá trị "được CIS khuyên" có thể cần được điều chỉnh khi chạy eBPF, IPv6, routing, kube-proxy hoặc một CNI cụ thể. Không chép bộ `sysctl.conf` từ Internet vào host cluster. Hãy dùng baseline được vendor/cluster hỗ trợ và kiểm thử workload, network, DNS, storage theo từng thay đổi.

### 13.4. Firmware và secure boot

Trên hạ tầng có hỗ trợ:

- Cập nhật firmware/microcode và kiểm soát cấu hình boot.
- Dùng secure/measured boot, TPM hoặc cơ chế integrity theo nền tảng.
- Giới hạn ai có thể thay node image, boot configuration và disk.
- Lưu trạng thái boot/integrity theo cách kiểm toán được.

Những biện pháp này tăng tin cậy của chuỗi khởi động, **không phải lá chắn trước mọi lỗ hổng kernel hoặc ứng dụng**.

## 14. Vòng đời host OS và mô hình cập nhật

### 14.1. Mutable host và immutable/image-based host

| Đặc điểm | Host quản lý package trực tiếp | Host image-based / bất biến |
|---|---|---|
| Đường cập nhật | Package manager + config management + reboot | Image/OS version được triển khai theo chiến lược nền tảng |
| Drift | Dễ xuất hiện khi sửa tay hoặc package ngoài quản lý | Thường dễ giới hạn drift ở lớp hệ thống; vẫn có state/runtime |
| Debug | Có thể có shell, package manager và công cụ quen thuộc | Có thể cần API/tool/debug node riêng |
| Khôi phục | Có thể rollback package hoặc reprovision theo image | Thường thay/rollback boot image hoặc node version nếu hỗ trợ |
| Rủi ro | Tồn tại thay đổi lẻ khó theo dõi | Phụ thuộc update pipeline, image provenance và khả năng rollback |
| Phù hợp | Môi trường nhiều tùy chỉnh, agent/driver đặc thù | Môi trường cluster chuẩn hóa, ưu tiên đồng nhất |

**Bất biến không đồng nghĩa không thể bị chiếm.** Attacker vẫn có thể khai thác kernel hoặc lạm dụng runtime/credential. Tính bất biến giúp giảm drift và hỗ trợ khôi phục khi triển khai đúng.

### 14.2. Quy trình cập nhật mong muốn

~~~mermaid
flowchart LR
    A["Security advisory / CVE / version mới"] --> B["Xác định node image + kernel ảnh hưởng"]
    B --> C["Build/nhận image tin cậy và xác minh"]
    C --> D["Kiểm thử CNI/CSI/CRI, bảo mật và ứng dụng"]
    D --> E["Canary node pool"]
    E --> F["Rolling update + thay node"]
    F --> G["Đối chiếu version thực chạy + telemetry"]
    G --> H["Ghi bằng chứng / theo dõi drift"]
    E -. "Không đạt" .-> I["Rollback có kiểm soát"]
~~~

Nên ghi **mã node image**, kernel hiện chạy, runtime version, kết quả test và ngày rollout để chứng minh bản vá thực sự triển khai. Với managed Kubernetes, cần phân biệt **control plane version**, **node OS image** và **kubelet/runtime version**; các lớp không nhất thiết cập nhật đồng thời.

### 14.3. Quản lý ngoại lệ khi không thể cập nhật ngay

Nếu chưa thể vá vì driver/CNI/CSI không tương thích:

1. Xác nhận CVE/ảnh hưởng theo **vendor advisory** của OS đang sử dụng (kể cả backport).
2. Đánh giá mức phơi lộ của node, workload và khả năng khai thác thực tế.
3. Cô lập mạng quản trị, giảm quyền/mount/agent không cần và hạn chế ingress/egress khi phù hợp.
4. Ghi owner, phạm vi node, thời hạn, biện pháp bù trừ và tiêu chí kết thúc ngoại lệ.
5. Có thử nghiệm nâng cấp/replace node theo kế hoạch, không trì hoãn vô thời hạn.

**Một báo cáo image scan xanh không chứng minh host OS đã được vá.** Quét image ứng dụng và quản lý CVE cho host là hai tập bằng chứng khác nhau.

## 15. Phát hiện drift, đánh giá baseline và kiểm toán liên tục

### 15.1. Baseline là trạng thái được duyệt và có phiên bản

Baseline nên định nghĩa:

- OS image/version, kernel, runtime và kubelet được phép.
- Danh sách dịch vụ/unit/socket/timer **được phép theo node role**.
- Danh sách cổng/protocol và đường mạng quản lý được phép.
- Kernel module, LSM, seccomp, sysctl và firewall được duyệt.
- Tài khoản quản trị/automation, phương thức truy cập và thời hạn credential.
- Audit/monitoring agents, logging retention và cơ chế bảo toàn bằng chứng.
- Quy trình cập nhật/rollback và sự kiện phát hiện ngoại lệ.

### 15.2. Khi nào cần kiểm tra lại?

- Sau tạo node mới hoặc auto scaling.
- Sau nâng OS/kernel, kubelet/runtime/CNI/CSI.
- Sau thay network/firewall, storage driver, agent quản trị hoặc chính sách IAM.
- Theo chu kỳ kiểm toán và khi có advisory mới.
- Khi runtime monitoring báo port/process mới, thay đổi unit, auth bất thường hoặc dấu hiệu host compromise.

### 15.3. Phát hiện gì?

| Tín hiệu | Cách diễn giải ban đầu | Việc xác minh |
|---|---|---|
| Xuất hiện listener mới trên mọi interface | Có thể mở điểm vào mới | Xác định process, owner, config, auth và firewall |
| Systemd unit mới được enable | Có thay đổi lifecycle daemon | Xác định package/actor, ticket, dependency |
| Kubelet/CRI/SSH chạy phiên bản ngoài baseline | Có thể thiếu bản vá hoặc drift | Đối chiếu node image, vendor advisory và kế hoạch cập nhật |
| Audit/log agent đột ngột ngừng gửi dữ liệu | Mất khả năng quan sát hoặc lỗi hạ tầng | Kiểm tra service, storage/log pipeline và sự kiện xâm nhập |
| Cấu hình firewall/route thay đổi bất thường | Có thể ảnh hưởng cô lập node/Pod | Kiểm tra CNI, update hợp lệ, cloud ACL và network flow |
| Thay quyền runtime socket/nhóm docker | Tăng khả năng điều khiển container | Xác minh actor, group membership và hostPath mount |
| Kernel module ngoài allowlist được load | Có thay đổi attack surface hoặc driver mới | Đối chiếu workload, phần cứng, image update và chữ ký module |

**Cẩn trọng với false positive:** Tự động cập nhật node, CNI reconciliation hoặc agent nâng cấp có thể thay đổi listener/rule hợp lệ. Alert nên gắn với **thay đổi được phép** và danh tính thao tác, không tự khẳng định sự cố từ một chỉ dấu.

### 15.4. Công cụ benchmark không thay thế bằng chứng vận hành

CIS Benchmarks, tài liệu NIST, hướng dẫn vendor/cloud và scanner cấu hình host là các nguồn chuẩn đối chiếu hữu ích. Một check hardening có thể không áp dụng cho OS bất biến, managed service hoặc CNI đặc thù. Do đó cần:

1. Chọn benchmark và profile phù hợp **OS/cluster version và vai trò node**.
2. Kiểm tra mục kiểm soát nào do cloud/provider chịu trách nhiệm.
3. Đánh dấu ngoại lệ có lý do, kiểm soát tương đương và chủ sở hữu.
4. Đối chiếu scanner với trạng thái thật: process, unit, cổng, kernel, audit và quyền truy cập.
5. Thử nghiệm thay đổi; điểm benchmark cao mà cluster không chạy ổn định **không đạt mục tiêu bảo mật vận hành**.

## 16. Thực hành: kiểm kê và chọn một dịch vụ để loại bỏ trong lab

Lab giả định môi trường Linux dùng systemd, Docker hoặc Kubernetes node lab **do người học sở hữu hoặc được cấp quyền**. Các thao tác ban đầu đều **chỉ đọc**. Việc dừng service chỉ thực hiện với unit thử nghiệm do nhóm tự tạo, có rollback và không ảnh hưởng workload thật.

### Lab A — Lập bảng dịch vụ và cổng

Chạy:

~~~bash
cat /etc/os-release
uname -r
systemctl list-units --type=service --state=running --no-pager
systemctl list-unit-files --type=service --state=enabled --no-pager
systemctl list-sockets --all --no-pager
systemctl list-timers --all --no-pager
sudo ss -lntup
sudo ss -xlpn
~~~

Lập bảng:

| Unit/process | PID/UID | Protocol và bind address | Vai trò | Owner | Quyết định và bằng chứng |
|---|---|---|---|---|---|
| `<service-A>` | `<PID/UID>` | `<TCP/UDP/Unix socket>` | `<vì sao cần>` | `<nhóm>` | Giữ/hạn chế/loại bỏ; lý do |
| `<service-B>` | `<PID/UID>` | `<...>` | `<...>` | `<...>` | Giữ/hạn chế/loại bỏ; lý do |

Điểm cần nêu: danh sách `running` và `enabled` khác gì, listener thuộc socket nào, có DaemonSet/Pod tạo listener không, có nguồn log theo dõi không.

### Lab B — Phân tích phụ thuộc mà không tắt dịch vụ

Giả sử phát hiện service `avahi-daemon.service` trên một worker thử nghiệm, nhưng **chưa biết có nhu cầu mDNS hay không**. Hãy:

1. Kiểm tra package/unit, process, listener và log của service.
2. Hỏi đội network/ứng dụng xem mDNS discovery có được sử dụng không.
3. Xem dependency thuận/ngược và service/socket liên quan.
4. Dự đoán ảnh hưởng nếu tắt trên node có workload nhạy cảm.
5. Viết kế hoạch canary, tiêu chí pass/fail và rollback.

**Gợi ý:** Nếu node hoàn toàn không dùng mDNS và không có dependency, đây có thể là ứng viên để disable/remove **theo quy trình**. Nếu một môi trường edge thực sự dùng discovery, không nên áp kết luận này.

### Lab C — So sánh hai node OS giả định

| Thuộc tính | Node A | Node B |
|---|---|---|
| OS | Linux đa dụng đang còn hỗ trợ | OS tối giản chuyên container |
| Kernel | Được vá theo lịch nhưng có thời gian chờ reboot | Cập nhật theo image/reboot tự động |
| CNI/CSI | Tất cả driver cần thiết được hỗ trợ | Một CSI driver quan trọng chưa xác minh |
| Dịch vụ | Có nhiều unit, đã kiểm kê và giới hạn listener | Ít service mặc định |
| Logging | Audit và EDR đầy đủ | Audit tập trung khả dụng nhưng công cụ debug host hạn chế |
| Khả năng thay node | Rolling update trong 1 nhóm | Có A/B image update và node replacement |

**Câu hỏi:**

1. Có nên chọn Node B chỉ vì có ít dịch vụ hơn? Vì sao?
2. Bạn cần thử nghiệm CNI/CSI, rollback và telemetry nào trước quyết định?
3. Nếu Node A có daemon không dùng được tắt nhưng Node B không hỗ trợ storage bắt buộc, ưu tiên nào phù hợp với yêu cầu vận hành?
4. Điều kiện nào biến Node B thành lựa chọn tốt hơn trong tương lai?

**Gợi ý:** Khả năng hỗ trợ workload, vá và phục hồi là điều kiện tiên quyết. Không chấm điểm bảo mật chỉ bằng số dịch vụ. Node B cần xác minh CSI hoặc thay kiến trúc storage; Node A cần duy trì kiểm soát dịch vụ, patch và tính đồng nhất.

### Lab D — Tình huống diễn tập: cổng quản trị ngoài baseline

Thông tin giả lập:

~~~text
09:00 node-2: danh sách listener chỉ có các cổng đã được phê duyệt
09:25 node-2: xuất hiện TCP listener trên 0.0.0.0:9099
09:27 node-2: service dashboard-test.service được start bởi một tài khoản quản trị
09:30 kubelet và workload vẫn báo Healthy
09:35 log collector ghi login thất bại vào dashboard-test
~~~

Hãy trả lời:

1. Dữ kiện nào **đã được quan sát**, điểm nào chỉ là giả thuyết bị xâm nhập?
2. Cần kiểm tra service owner, deployment ticket, thông tin listener và đường mạng nào?
3. Nếu đây là dashboard thử nghiệm bị bỏ quên, biện pháp ngắn hạn và dài hạn nào?
4. Tại sao node vẫn `Ready` không chứng minh host an toàn?
5. Log nào cần lưu trước khi ngừng dịch vụ hoặc thay node?

**Gợi ý:** Một listener mới và login thất bại là tín hiệu điều tra, không tự xác nhận xâm nhập. Cần process/unit hash, log đăng nhập, firewall, cloud security group, IAM và lịch thay đổi. Có thể cô lập đường truy cập theo playbook, sau đó remove/disable qua baseline đã kiểm thử; giữ bằng chứng để truy vết.

### Lab E — Xây checklist xác nhận sau thay đổi

Thiết kế 10 kiểm tra gồm ít nhất:

- OS/kernel version, patch và trạng thái reboot.
- Node role, kubelet/runtime readiness.
- DNS/CNI và Pod-to-Pod network connectivity.
- CSI mount/unmount.
- Audit/log forwarding và EDR health.
- Listener mới/cũ và khả năng kết nối theo subnet.
- Quyền SSH/runtime socket/node credential.
- Pod Security Admission và cấu hình không privileged.
- Rollback/replace node.
- Theo dõi alert và ngoại lệ đã phê duyệt.

Với mỗi kiểm tra, ghi cách đo, kết quả kỳ vọng, owner và thao tác rollback khi không đạt.

## 17. Những sai lầm thường gặp

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Container có filesystem riêng nên host OS ít quan trọng.” | Workload chia sẻ kernel và phụ thuộc runtime/driver/node; host bị xâm phạm có thể ảnh hưởng nhiều Pod. |
| “Distro ít package nhất luôn an toàn nhất.” | Phải xét bản vá, tương thích, nguồn gốc, audit, recovery và vận hành. |
| “Chỉ cần quét CVE của image ứng dụng.” | Host kernel/OS/runtime có vòng đời và rủi ro riêng; cần đánh giá độc lập. |
| “Tắt tất cả service không nhận ra là hardening.” | Có thể tắt kubelet/CNI/CSI/time sync/audit hoặc cloud agent thiết yếu, dẫn đến sự cố. |
| “Service không running tức là không có bề mặt tấn công.” | Socket/timer/dependency có thể kích hoạt; container khác cũng có thể mở listener. |
| “Disabled nghĩa là không thể chạy.” | Unit vẫn có thể được start thủ công hoặc bởi dependency/socket tùy cấu hình. |
| “Không có cổng TCP mở nghĩa là host không có điểm quản trị.” | Unix socket, UDP, outbound agent, cloud API và quyền local vẫn có thể đáng kể. |
| “`0.0.0.0` chắc chắn truy cập được từ Internet.” | Cần đối chiếu routing, firewall, NAT, ACL, auth và security group. |
| “Bật ufw/firewalld là sẽ kiểm soát đúng mọi port Docker/Pod.” | Runtime/CNI có thể quản lý iptables/nftables; phải xác minh đường mạng thực tế. |
| “Thêm user vào nhóm `docker` vẫn là non-root an toàn.” | Quyền điều khiển Docker daemon rootful có khả năng rất mạnh với host. |
| “Managed Kubernetes bảo vệ mọi cấu hình node thay tổ chức.” | Trách nhiệm chia sẻ tùy dịch vụ; vẫn phải quản lý node pool, workload, IAM, update và chính sách. |
| “OS immutable không cần giám sát vì không thể sửa file.” | Credential, runtime, kernel, volume và network vẫn có thể bị lạm dụng. |
| “Cập nhật package kernel nghĩa là đã chạy kernel mới.” | Phải xác minh kernel chạy, reboot/livepatch và tình trạng node thực tế. |
| “CIS score cao chứng minh node hoàn toàn an toàn.” | Benchmark là tập kiểm soát có phạm vi; cần đánh giá tương thích và bằng chứng vận hành. |

## 18. Checklist lựa chọn và vận hành host bảo mật

- [ ] Host OS/kernel còn thời hạn hỗ trợ và có kế hoạch vá, nâng phiên bản, thay node.
- [ ] Có bằng chứng nguồn gốc node image, chính sách repository/package và firmware/boot integrity phù hợp.
- [ ] Runtime/CRI, kubelet, cgroup, CNI, CSI, filesystem, kiến trúc CPU và phần cứng tương thích.
- [ ] AppArmor/SELinux, seccomp, capabilities và cơ chế kernel hardening cần thiết được hỗ trợ và kiểm chứng.
- [ ] Có baseline riêng cho worker/control plane/edge và cho mỗi node pool chuyên biệt.
- [ ] Đã kiểm kê service, socket, timer, cron, network listener, kernel module và Pod/DaemonSet có quyền host.
- [ ] Mỗi dịch vụ có owner, lý do tồn tại và mức phơi lộ; dịch vụ thừa được disable/remove theo quy trình.
- [ ] Không tắt kubelet, runtime, CNI/CSI, DNS, time sync, audit hoặc cloud agent khi chưa xác minh dependency.
- [ ] SSH/console/API quản trị và quyền local/sudo/cloud IAM được giới hạn, có break-glass và audit.
- [ ] Runtime socket/daemon API được bảo vệ; chặn mount hostPath/privileged Pod không được phép.
- [ ] Firewall/cloud ACL/NetworkPolicy phân tách đúng luồng; kiểm tra published ports và IPv6.
- [ ] Có cập nhật/rollback node image được thử nghiệm với workload thực, PodDisruptionBudget và capacity.
- [ ] Node mới/auto-scaling không được tham gia phục vụ trước khi hoàn tất cấu hình và kiểm tra sức khỏe.
- [ ] Monitoring phát hiện service/port/config drift, thiếu log, credential bất thường và node OS ngoài baseline.
- [ ] Ngoại lệ hardening có owner, lý do, biện pháp giảm thiểu và ngày rà soát.
- [ ] Có playbook cô lập node, bảo toàn chứng cứ, thu hồi credential và tái tạo node sạch sau sự cố.

## 19. Tổng kết

**Chọn host OS** là chọn một nền tảng có thể duy trì tính toàn vẹn, tương thích và cập nhật suốt vòng đời vận hành. **Giảm dịch vụ không cần thiết** là loại bỏ hoặc giới hạn những thành phần không phục vụ vai trò node, sau khi hiểu rõ phụ thuộc của kubelet, runtime, mạng, storage, logging và đường phục hồi.

Trong **DEVSECOPS_CONTAINER_SECURITY**, lựa chọn này kết nối trực tiếp tới bảo mật image, SBOM/registry, giới hạn UID/GID/capabilities, chính sách Pod/Kubernetes, secret, runtime monitoring và ứng phó sự cố. Dù bảo vệ tốt image hay giảm đặc quyền trong Pod, tổ chức vẫn cần **host OS được vá, cấu hình nhất quán, quyền quản trị được giới hạn và có bằng chứng kiểm chứng thực chạy**. Bảo mật host là một quy trình liên tục, đặc biệt khi node được thay mới, nâng phiên bản và scale tự động.

## Tài liệu tham khảo để đối chiếu khi triển khai

1. [Kubernetes — Securing a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/securing-a-cluster/): kiểm soát node, đặc quyền workload, audit và bảo mật cluster.
2. [Kubernetes — API Server Bypass Risks](https://kubernetes.io/docs/concepts/security/api-server-bypass-risks/): rủi ro runtime socket, hostPath và những đường đi vòng API.
3. [Kubernetes — Node](https://kubernetes.io/docs/concepts/architecture/nodes/): vai trò node, kubelet và quản lý trạng thái.
4. [Docker Engine — Security](https://docs.docker.com/engine/security/): daemon attack surface, quyền host và cơ chế bảo vệ.
5. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): user namespaces, daemon không root và điều kiện hỗ trợ.
6. [Docker — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): tương tác runtime với iptables/nftables và published ports.
7. [CISA/NSA — Kubernetes Hardening Guidance (PDF)](https://media.defense.gov/2022/Aug/29/2003066362/-1/-1/0/CTR_KUBERNETES_HARDENING_GUIDANCE_1.2_20220829.PDF): kiểm soát host, Pod, mạng và quản trị cluster. Khi áp dụng, ưu tiên đối chiếu hướng dẫn kỹ thuật mới hơn từ nhà cung cấp nền tảng.
8. [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks): chuẩn kiểm soát hardening theo nền tảng và phiên bản.
9. [K3s — CIS Hardening Guide](https://docs.k3s.io/security/hardening-guide): ví dụ về phân chia trách nhiệm hardening host và các thành phần Kubernetes.
10. [systemd — systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): các trạng thái unit, socket, timer và thao tác quản trị dịch vụ.
11. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): quản trị rủi ro host, image, registry và runtime.

> **Giới hạn áp dụng:** Các lệnh `systemctl`/`ss` và ví dụ policy ở đây mô tả Linux host thông dụng. Tên unit, phiên bản kernel, mô hình cập nhật, firewall, runtime và trách nhiệm node control plane/worker khác nhau giữa distro, cloud và OS chuyên container. Chỉ triển khai thay đổi sau khi xác minh cấu hình của môi trường cụ thể, có quyền quản trị phù hợp và rollback đã được thử nghiệm.
