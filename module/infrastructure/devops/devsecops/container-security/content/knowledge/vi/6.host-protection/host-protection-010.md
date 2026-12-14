# Đối chiếu cấu hình host với hướng dẫn gia cố

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY — bảo mật container xuyên suốt build, phân phối và runtime.  
> **Chương:** Bảo vệ host  
> **Chủ đề:** Đối chiếu cấu hình host với hướng dẫn gia cố.
>
> **Câu hỏi trọng tâm:** Khi một máy chủ chạy Docker/Kubernetes được mô tả là “đã harden”, làm sao chứng minh bằng **bằng chứng cấu hình thực tế**, tiêu chuẩn tham chiếu có phiên bản và kết quả kiểm thử, thay vì chỉ tin vào một danh sách checkbox?

## 1. Mục tiêu học tập

Một container không sở hữu kernel riêng trong mô hình Linux truyền thống. Các Pod/container trên cùng node có thể dùng chung kernel, runtime, networking và hệ thống lưu trữ của host. Vì vậy **bảo vệ container phải bắt đầu từ bảo vệ host**: cấu hình daemon, kernel, hệ thống quản lý tài khoản, network, logging, disk, cập nhật phần mềm và phạm vi đặc quyền.

Tuy nhiên, “gia cố” (hardening) không đơn giản là bật mọi tham số có tên bảo mật. Một host chạy Kubernetes CNI có thể **cần IP forwarding**; một cluster node có runtime socket khác Docker; môi trường rootless và rootful có quyền khác nhau. Áp một khuyến nghị không đúng phạm vi có thể làm dịch vụ ngừng hoạt động mà không cải thiện an ninh.

Sau bài học, người học có thể:

1. Phân biệt **security benchmark/baseline**, **security requirement**, **security control**, **configuration evidence** và **remediation**.
2. Lựa chọn hướng dẫn gia cố phù hợp với **OS/distribution, kernel, Docker/container runtime, Kubernetes, vai trò node và phiên bản**.
3. Thu thập thông tin cấu hình theo nguyên tắc **chỉ đọc**, không tiết lộ private keys, credentials hoặc dữ liệu nhạy cảm.
4. Đối chiếu **yêu cầu → cấu hình mong đợi → cấu hình quan sát → tính áp dụng → bằng chứng → trạng thái**.
5. Đánh giá các nhóm kiểm soát host: bản vá, danh tính, SSH/sudo, daemon/socket, firewall, LSM/seccomp, namespaces/cgroups, audit, storage và backup.
6. Nhận diện **drift**, **false positives**, **not applicable**, **compensating controls** và các ngoại lệ đã duyệt.
7. Xếp hạng khắc phục theo **khả năng khai thác, ảnh hưởng, độ phơi lộ, dependency và tác động vận hành**.
8. Tổ chức thay đổi có thử nghiệm, rollback, đo lại và giám sát liên tục bằng policy-as-code/IaC.
9. Thực hành hoàn thành một báo cáo đối chiếu host hardening có truy vết, không cần triển khai các cấu hình nguy hiểm.
10. Phân biệt trạng thái **“PASS benchmark”** với kết luận rộng hơn về an toàn của workload, image, registry và cluster.

**Phạm vi:** bài này tập trung vào **host/Linux node chạy container** và mối liên hệ với Docker/Kubernetes. Những lệnh trong bài nhằm **quan sát trên lab được phép**, không sửa kernel, daemon hay firewall production.

## 2. Các khái niệm cần phân biệt

### 2.1. Security baseline, benchmark, hardening guide

- **Security benchmark:** tập khuyến nghị/điểm kiểm tra do tổ chức có chuyên môn hoặc nhà cung cấp phát hành, thường chia theo cấu hình và vai trò.
- **Security baseline:** tập quy tắc **được tổ chức chọn áp dụng** cho một nhóm tài sản cụ thể, có version, owner, ngày hiệu lực và ngoại lệ.
- **Hardening guide:** hướng dẫn thực hiện các cấu hình bảo vệ, có thể có ví dụ commands hoặc điều kiện áp dụng.
- **Configuration assessment:** đo hiện trạng, đối chiếu với baseline và đánh giá sai lệch.
- **Remediation:** thay đổi để đưa trạng thái về mức mong đợi, với thử nghiệm và rollback.
- **Continuous compliance:** lặp lại quan sát/so sánh và theo dõi drift sau deploy/patch.

Không nên viết “áp dụng CIS” nếu chưa nêu **CIS benchmark nào, phiên bản nào, profile nào và những controls nào phù hợp**.

### 2.2. Các nguồn tham chiếu thường sử dụng

| Nguồn | Phù hợp với mục tiêu nào? | Hạn chế khi sử dụng |
|---|---|---|
| **CIS Benchmarks** cho OS, Docker hoặc Kubernetes | Khuyến nghị cấu hình có cấu trúc, audit/remediation theo sản phẩm/phiên bản | Nội dung và control IDs thay đổi theo phiên bản; không áp mù quáng |
| **Docker Engine security/hardening docs** | Daemon API/socket, rootless, namespaces, seccomp, storage | Không thay chính sách OS, SSH hoặc Kubernetes |
| **Hướng dẫn bảo mật distro** (RHEL, Ubuntu, Debian...) | SELinux/AppArmor, packages, kernel, SSH, auditing, patch | Cần đúng release và gói backport |
| **Kubernetes docs/PSS** | Pod security, RBAC, kubelet, node security, admission | Không mặc nhiên kiểm tra mọi host kernel/daemon setting |
| **NIST SP 800-190** | Threat model và bảo vệ container toàn vòng đời | Không phải bộ lệnh cấu hình host cho mọi distro |
| **NIST SP 800-53 / 800-123** | Hệ thống controls, quản trị server và trách nhiệm | Cần chuyển thành test cụ thể phù hợp tổ chức |
| **Cloud provider managed-node guidance** | Node pools, AMI/image, IAM, network, upgrade của môi trường managed | Một số mục bị cloud provider quản lý, không được/không cần can thiệp |
| **Tiêu chuẩn nội bộ** | Ràng buộc riêng: SOC, incident response, asset tiers, policy-as-code | Phải có owner, evidence và thời hạn review |

**Lưu ý:** các ví dụ dưới đây **không gán mã control CIS cụ thể** vì mã, diễn giải và khuyến nghị thay đổi theo phiên bản. Khi lập báo cáo thật, trích ID và nội dung chính xác từ baseline đã được tổ chức phê duyệt.

### 2.3. Một yêu cầu có thể có nhiều trạng thái

| Trạng thái | Khi nào dùng? | Có coi là PASS không? |
|---|---|---|
| **PASS** | Đã có bằng chứng đáng tin rằng yêu cầu áp dụng và được đáp ứng | Có cho phép đo tuân thủ theo baseline |
| **FAIL** | Có bằng chứng chính xác rằng yêu cầu áp dụng nhưng chưa đáp ứng | Không; cần xử lý/ngoại lệ |
| **NOT_APPLICABLE (N/A)** | Yêu cầu không áp dụng, có giải thích phạm vi | Không tính như PASS kiểm soát |
| **MANUAL_REVIEW** | Chưa thể tự động xác minh hoặc phải phán đoán theo thiết kế | Không |
| **UNKNOWN** | Thiếu quyền đọc, dữ liệu, đúng host hoặc nguồn thông tin | Không |
| **ACCEPTED_EXCEPTION** | Sai lệch được phê duyệt tạm thời, có biện pháp bù và hạn review | Không coi là PASS kỹ thuật |
| **IN_PROGRESS** | Đang triển khai thay đổi, chưa đo lại | Không |

Không được tô xanh kết quả `UNKNOWN` hoặc `EXCEPTION`. Một tỷ lệ PASS tính cả N/A như PASS có thể tạo cảm giác an toàn sai.

## 3. Xác định chính xác host cần đo

### 3.1. Asset inventory trước khi quét

Mỗi record host tối thiểu cần:

- Hostname/asset ID và owner.
- Linux distribution, version và kernel package/build.
- Host type: bare metal, VM, cloud instance, managed node hoặc Docker Desktop VM.
- Vai trò: Docker standalone host, build runner, Kubernetes worker node, control-plane node, monitoring node.
- Runtime: Docker Engine rootful/rootless, containerd, CRI-O, OCI runtime; phiên bản.
- Nhóm workload: public, internal, production, CI, thử nghiệm, multi-tenant.
- Internet exposure và management network.
- Khu vực/quy định dữ liệu; yêu cầu logging/retention.
- Hệ thống quản lý cấu hình: image, Terraform/Ansible, GitOps, cloud policy.
- Lịch patch/reboot, maintenance window và người phê duyệt thay đổi.

**Nếu host là Docker Desktop:** các lệnh trên máy Windows/macOS không phản ánh toàn bộ Linux kernel/daemon trong VM. **Nếu Docker CLI dùng remote context:** đang đọc workstation hay server? Phải ghi rõ. **Nếu là Kubernetes node:** không mặc định có `dockerd` hoặc `docker.sock` vì node có thể dùng containerd/CRI-O.

### 3.2. Sơ đồ xác định đường đánh giá

```mermaid
flowchart TD
    A["Một tài sản cần đánh giá"] --> B{"Linux host chạy runtime container?"}
    B -->|"Không / VM/managed platform"| C["Xác định kernel/host thực và phần quyền quản trị của tổ chức"]
    B -->|"Có"| D["Inventory OS, kernel, runtime, node role"]
    C --> D
    D --> E["Chọn baseline đúng distro + runtime + version"]
    E --> F["Lọc theo applicability / kiến trúc"]
    F --> G["Thu evidence chỉ đọc"]
    G --> H["Đánh giá PASS/FAIL/N/A/UNKNOWN"]
    H --> I["Xếp rủi ro và remediation"]
    I --> J["Đo lại và theo dõi drift"]
```

### 3.3. Khả năng áp dụng là bắt buộc

Ví dụ:

| Host | Control minh họa | Áp dụng? | Lý do |
|---|---|---|---|
| Docker Engine rootful Linux | Giới hạn quyền `/var/run/docker.sock` | Thường áp dụng | Rootful Unix socket là giao diện nhạy cảm |
| Docker rootless Linux | Kiểm tra `/var/run/docker.sock` bắt buộc tồn tại | Thường **không** | Socket thường ở runtime dir của user |
| Kubernetes node containerd | Kiểm tra Docker daemon TLS | Có thể N/A | Có thể hoàn toàn không chạy Docker Engine |
| Node CNI yêu cầu IP forwarding | Buộc `net.ipv4.ip_forward=0` | Có thể không phù hợp | Cấu hình cứng có thể phá traffic Pod |
| Managed Kubernetes node | Sửa trực tiếp kubelet/kernel bằng tay | Tùy trách nhiệm | Cloud provider/image lifecycle có thể quản lý |
| Build runner ephemeral | Chính sách SSH interactive access | Tùy kiến trúc | Một số runner không mở SSH; cần bảo vệ API/provisioning khác |

Baseline có giá trị khi phản ánh **mục đích sử dụng và trách nhiệm vận hành thực**.

## 4. Quy trình đối chiếu có thể kiểm toán

### 4.1. Mười bước thực hiện

1. **Định nghĩa scope:** host list, environment, OS/runtime versions, production/non-production.
2. **Chọn benchmark:** tài liệu, phiên bản, profile, ngày hiệu lực, owner.
3. **Tailor baseline:** đánh dấu applicable/N/A, ghi rationale và phụ thuộc vận hành.
4. **Thiết kế phép đo:** câu lệnh read-only, công cụ, quyền đọc, nguồn log, giới hạn.
5. **Thu bằng chứng:** config hiệu lực, package/version, process/runtime state, policy thực thi.
6. **Đối chiếu:** expected vs observed theo từng control, không chỉ grep text.
7. **Xác định nguyên nhân:** cấu hình sai, drift, benchmark không phù hợp, thiếu evidence hay exception.
8. **Ưu tiên xử lý:** phơi lộ, quyền, impact, exploitability, vận hành và dependency.
9. **Khắc phục theo change control:** staging, rollout, rollback, chủ sở hữu.
10. **Xác minh lại và giám sát:** đo control lặp lại, ghi closed findings và cảnh báo drift.

### 4.2. Pipeline đánh giá minh họa

```mermaid
flowchart LR
    I["Inventory"] --> B["Baseline có version"]
    B --> S["Scope / applicability"]
    S --> C["Thu evidence read-only"]
    C --> V["Đối chiếu và xác nhận"]
    V --> R["Risk register / ngoại lệ"]
    R --> M["Remediation / IaC"]
    M --> T["Staging + rollout"]
    T --> C
    C --> D["Drift monitoring / reporting"]
```

### 4.3. Mẫu dòng kiểm soát

| Trường | Nội dung mẫu |
|---|---|
| Control ID | `HOST-DKR-API-01` — ID nội bộ minh họa |
| Baseline source | Docker Engine security + policy nội bộ, version/date |
| Asset | `lab-node-01`, Docker Engine rootful |
| Requirement | Docker Engine API không phơi lộ TCP không xác thực |
| Expected | Unix socket hạn quyền hoặc SSH/mTLS chỉ trên management network |
| Observed | Host có Unix socket, chưa thấy listener TCP của daemon |
| Evidence | `docker context ls`, `ss -ltnp`, daemon config đã review |
| Result | `MANUAL_REVIEW` cho tới khi xác định hết listeners/firewall |
| Impact | API có thể điều khiển host nếu bị phơi lộ |
| Owner/due date | Platform owner / ngày theo quy trình |
| Remediation/test | Xác minh daemon configs, listener, firewall; đo lại |
| Exception | None hoặc ID/tạm thời/được duyệt |

**Mỗi kết luận phải có điều kiện quan sát**, ví dụ “không thấy daemon listener TCP trên node X ở thời điểm Y với quyền Z”, chứ không nói “API chắc chắn an toàn”.

## 5. Nhóm kiểm soát 1 — Hệ điều hành, kernel và bản vá

### 5.1. Những gì cần kiểm chứng

- OS/distribution và version đang được vendor hỗ trợ.
- Kernel **đang chạy** và kernel package đã cài; có reboot hoặc thay node cần thiết để áp bản vá chưa.
- Docker/containerd/CRI-O, runc/OCI runtime và các thành phần networking/storage quan trọng.
- Security advisories của vendor, thời hạn patch và chính sách xử lý CVE có thể khai thác.
- Nguồn packages và độ tin cậy repository; cập nhật qua pipeline/immutable image nếu có.
- Hệ thống quản lý bản vá và lịch restart/reboot có kiểm soát.

### 5.2. Lệnh chỉ đọc cho Linux host

```bash
uname -a
uname -r
cat /etc/os-release
date -u
```

Quan sát runtime nếu có:

```bash
docker version
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'
```

Trên containerd/CRI-O, dùng công cụ node phù hợp nếu được phép và đã có sẵn; không cài tools hay thay service trong bài lab chỉ để làm đẹp report.

### 5.3. Đừng chấm CVE bằng `uname -r` máy móc

Một nhà cung cấp distro có thể **backport** bản sửa CVE vào package kernel vẫn giữ chuỗi version chính cũ. Đồng thời kernel package đã được cập nhật nhưng host chưa reboot có thể vẫn chạy kernel cũ.

Phép đo cần kết hợp:

1. `uname -r` của kernel đang chạy.
2. Package version/build của kernel thực tế, theo distro.
3. Vendor advisory và backport status.
4. Dấu hiệu reboot/replacement node đã áp dụng.
5. Điều kiện CVE: feature enabled, syscall reachable, user namespaces/capabilities/seccomp, exposure.

Tương tự, image scanner quét userspace packages **không thay** host kernel inventory. Trong DevSecOps, bảo mật image/SBOM và host patch management là hai dòng kiểm soát bổ sung.

### 5.4. Trạng thái và cách ưu tiên

Một host thiếu bản vá cho CVE kernel nghiêm trọng với điều kiện khai thác reachable từ container khác với host chạy kernel version cũ nhưng đã backport fix. Đừng chỉ dựa vào số CVE scanner không có context.

| Finding | Cần kiểm tra thêm | Hướng xử lý |
|---|---|---|
| Package kernel có bản vá nhưng đang chạy build cũ | Có reboot/drain chưa? | Rollout node/reboot theo runbook |
| Runtime version có advisory | Distro/vendor đã vá/backport? | Nâng runtime, kiểm thử và đo lại |
| Unsupported OS | Có đường nâng cấp hợp lệ? | Thay node/image hoặc kế hoạch migration |
| Thiếu inventory kernel | Công cụ không có quyền/host không đúng | Bổ sung asset metadata, không đánh giá PASS |

## 6. Nhóm kiểm soát 2 — Định danh host và quyền quản trị

### 6.1. Tài khoản, sudo và quyền Docker

Host chạy container thường có các nhóm quyền mạnh: `root`, `sudo`/`wheel` và nhóm `docker` trong chế độ rootful. Với full Docker Engine API, một user có quyền Unix socket rootful thường có khả năng quản trị host rất cao.

Bài kiểm tra:

- Tài khoản admin có phải danh tính cá nhân/được quản lý riêng hay dùng chung?
- Truy cập đặc quyền có MFA/bastion, phê duyệt và lưu logs không?
- Nhóm `docker` có member không cần thiết không?
- CI/service accounts có sudo hoặc Docker socket ngoài nhiệm vụ không?
- Có vòng đời cấp quyền, revoke và review access định kỳ không?

Lệnh quan sát:

```bash
id
getent group docker
getent group sudo
getent group wheel
```

Không phải distro nào cũng có đủ ba group; output trống **không tự là PASS hay FAIL**. Một số quyền có thể đến qua `sudoers`, policy service hoặc remote API credentials.

### 6.2. SSH và cổng quản trị

Kiểm tra cấu hình có hiệu lực, không chỉ đọc một dòng trong file:

- Truy cập SSH root trực tiếp có thực sự cần không?
- Password authentication có phù hợp threat model và MFA không?
- Host keys/user keys được quản lý/rotate, có kiểm tra server identity không?
- Có hạn chế source network, bastion, jump host và time-bound access không?
- Có log session/authentication để truy vết incident không?

Các tùy chọn như `PermitRootLogin`, `PasswordAuthentication`, `AllowUsers` có thể bị override qua `Include`/`Match` blocks. Vì vậy chỉ chạy `grep` một file config **chưa đủ** xác nhận trạng thái effective. Nếu tổ chức có quyền quản trị, dùng phương pháp đọc effective config phù hợp với phiên bản OpenSSH và điều kiện connection.

**Không** đổi SSH config trên host remote khi chưa có kênh dự phòng: một lỗi nhỏ có thể làm mất quyền quản trị.

## 7. Nhóm kiểm soát 3 — Docker daemon và API quản trị

### 7.1. Endpoint nào có thể bị truy cập?

Docker Engine thường có Unix socket local, nhưng còn có thể cấu hình Docker context SSH, TCP không TLS, TCP/TLS hoặc TLS/mTLS. Trên Docker Desktop, Linux daemon có thể nằm trong VM; trên Kubernetes có thể không tồn tại Docker daemon.

Quan sát:

```bash
docker context ls
docker context show
docker version
ls -l /var/run/docker.sock
ss -ltnp
```

Các lệnh chỉ mang tính **quan sát trên Linux host được phép**. Nếu Docker CLI trỏ daemon remote, `ss` trên workstation không mô tả listener của daemon remote.

### 7.2. Những yêu cầu cần đánh giá

| Kiểm soát | Mong đợi theo nhiều baseline | Caveat |
|---|---|---|
| Socket quyền hạn chế | Chỉ user/group/agent được duyệt truy cập API | Full API trên rootful thường là quyền rất cao |
| TCP remote API | Không phơi lộ nếu không cần; nếu cần phải có SSH hoặc TLS/mTLS + network restriction | TLS bảo vệ kênh/identity, không tự giới hạn API action |
| Không mount Docker socket vào web app | Loại bỏ đường tới daemon API từ workload nghiệp vụ | `:ro` trên socket mount không biến API thành read-only |
| Không dùng `--privileged` mặc định | Giảm quyền kernel/host của container | Ngoại lệ agent cần owner và review |
| Daemon config được quản lý | IaC/version, quyền file và rollback | `daemon.json` có thể xung đột flags `-H` của systemd |
| Audit và update daemon | Có evidence version/lifecycle và sự kiện | `docker events` không nhất thiết nêu principal API |
| Rootless khi thích hợp | Giảm quyền daemon/process đối với host | Kernel chung, tài nguyên của user vẫn cần bảo vệ |

### 7.3. Rootful, rootless, userns-remap

- **Rootful:** daemon có quyền cao, nên mọi access tới socket/API cần xét như quyền quản trị mạnh.
- **Rootless:** daemon vận hành dưới user không đặc quyền, giảm một số tác động host; API vẫn quản lý dữ liệu/workloads thuộc daemon đó.
- **Userns-remap:** ánh xạ UID/GID container, nhưng daemon vẫn có thể rootful; không làm Docker socket tự có RBAC.

Một container chạy với `--user 10001` **không đồng nghĩa** daemon rootless.

### 7.4. Sai lầm trong đối chiếu

Nếu `docker context ls` cho thấy SSH remote, không nên đánh dấu FAIL vì không thấy `docker.sock` trên máy client; phải kiểm tra host chạy daemon. Ngược lại, không thấy TCP 2375 **không đủ** cho PASS “Docker API không phơi lộ”: daemon có thể dùng port khác, reverse proxy hoặc socket quyền quá rộng.

## 8. Nhóm kiểm soát 4 — Linux kernel controls và LSM

### 8.1. Những lớp phòng thủ cần xét

| Cơ chế | Vai trò | Bằng chứng/thử nghiệm |
|---|---|---|
| PID/mount/network/user namespaces | Phân tách góc nhìn và phạm vi tài nguyên | `/proc/<pid>/ns/*`, runtime/Pod config |
| Cgroups v1/v2 | Quản lý tài nguyên CPU, memory, pids, I/O | Runtime resources/cgroup status |
| Linux capabilities | Giới hạn thao tác kernel đặc biệt | `CapEff`, Pod capabilities, Docker inspect |
| `no_new_privs` | Ngăn nhận đặc quyền mới qua `execve()` | `NoNewPrivs`, `allowPrivilegeEscalation` |
| Seccomp | Lọc system calls | `Seccomp`, RuntimeDefault/profile đang áp |
| AppArmor/SELinux | Mandatory Access Control | Loaded/enforcing state, process profile/context |
| Read-only rootfs | Giới hạn ghi lên root filesystem container | Docker HostConfig, Pod securityContext |
| User namespace/rootless | Ánh xạ danh tính/giảm quyền daemon | UID map, engine config/rootless status |
| Runtime patch | Vá lỗi OCI/runtime/kernel | Version, advisory, rollout status |

Cần kiểm chứng **đã áp dụng vào đúng process/workload**, không chỉ thấy package đã cài trên host.

### 8.2. Lệnh kiểm tra an toàn

```bash
# Trên Linux host hoặc process lab phù hợp
grep -E '^(CapEff|CapBnd|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/uid_map
readlink /proc/self/ns/pid
readlink /proc/self/ns/user
```

Đầu ra là trạng thái **của process thực hiện lệnh**, không phải tất cả container. Khi cần đánh giá workload khác, phải quan sát đúng process/namespace với quyền truy cập đã được cho phép.

Host SELinux/AppArmor:

```bash
getenforce
sestatus
aa-status
```

Đừng coi lỗi “command not found” là chứng cứ host không bảo vệ: một distro có thể dùng LSM khác hoặc công cụ không được cài. Ngược lại, công cụ tồn tại không chứng minh policy đang **enforcing** hoặc áp đúng workload.

### 8.3. Kernel sysctl cần đọc theo use case

Một số tham số thường được xem khi hardening Linux:

| Tham số | Ý nghĩa thường gặp | Điều cần tránh |
|---|---|---|
| `kernel.kptr_restrict` | Giảm khả năng lộ địa chỉ kernel pointers trong một số giao diện | Không suy ra chặn mọi kernel information leak |
| `kernel.dmesg_restrict` | Giới hạn đọc kernel ring buffer theo quyền | Đừng chặn observability hợp lệ không có phương án |
| `kernel.yama.ptrace_scope` | Hạn chế ptrace theo policy Yama nếu LSM có | Không phải mọi distro bật Yama |
| `kernel.unprivileged_bpf_disabled` | Kiểm soát khả năng dùng eBPF không đặc quyền theo kernel | Tên/giá trị hợp lệ và semantics phụ thuộc kernel |
| `net.ipv4.ip_forward` | Chuyển tiếp IPv4 packets qua host | **Không tự đặt 0** trên container bridge/CNI node |
| `net.ipv4.conf.all.accept_redirects` | Chấp nhận ICMP redirects theo stack/config | Cần xét routing use case, namespace và IPv4 |
| `fs.protected_symlinks` | Giảm một số kiểu tấn công qua symlink trong thư mục sticky | Không thay file permissions/LSM |

Quan sát **không thay đổi**:

```bash
sysctl kernel.kptr_restrict
sysctl kernel.dmesg_restrict
sysctl kernel.yama.ptrace_scope
sysctl kernel.unprivileged_bpf_disabled
sysctl net.ipv4.ip_forward
```

Một số khóa sẽ báo “cannot stat” trên host/kernel/namespace không hỗ trợ; ghi `N/A` hoặc `UNKNOWN` theo đúng nguyên nhân. **Không hardcode giá trị “an toàn” duy nhất** nếu điều đó xung đột CNI, monitoring eBPF hoặc kernel/vendor guidance.

## 9. Nhóm kiểm soát 5 — Network và management plane

### 9.1. Những thứ cần tách riêng

- **Docker API / SSH / kubelet management endpoints**: phải bị giới hạn tới network quản trị.
- **Container published ports**: ứng dụng có thể được expose qua `-p` hoặc Service/Ingress; không nên đồng nhất với API daemon.
- **Host firewall**: iptables/nftables và cloud security groups có thể cùng quyết định reachability.
- **Container networking**: Docker bridge/CNI thường cần IP forwarding, masquerade hoặc routing rules.
- **Egress**: image pull, registry, DNS, telemetry, cloud APIs và kết nối ngoài cần đánh giá.
- **Kubernetes NetworkPolicy**: chặn một số traffic Pod theo CNI; không tự bảo vệ Docker Unix socket được mount.

### 9.2. Quan sát có kiểm soát

```bash
ip -brief address
ip route show
ss -ltnp
```

Không chạy quét cổng công khai hoặc thử kết nối tới host ngoài phạm vi. Đối với firewall:

- Trên môi trường được phép, quản trị viên có thể đọc ruleset bằng công cụ `nft`/`iptables`, có thể cần quyền.
- Nội dung ruleset chứa topology/địa chỉ nội bộ nhạy cảm, cần redaction trước khi chia sẻ.
- Kết luận reachability phải xét **network path**, host firewall, cloud security groups, reverse proxy và local socket forwarding.

### 9.3. Vì sao một số “hardening tweaks” gây outage?

Ví dụ `net.ipv4.ip_forward=0` có thể phù hợp một host không cần routing, nhưng node Docker bridge/Kubernetes CNI có thể **cần IP forwarding**. Áp khuyến nghị thiếu applicability có thể làm Pod không liên lạc hoặc image registry không đến được. Vậy khi đánh giá:

1. Ghi vai trò network của node.
2. Xác minh dependency của CNI/iptables/nftables.
3. Đối chiếu baseline cho chính node role đó.
4. Dự kiến test connectivity và rollback.
5. Chỉ thay đổi trong change window.

**Hardening đúng nghĩa là giảm rủi ro có mục tiêu, không phải tối đa hóa số cờ bị tắt.**

## 10. Nhóm kiểm soát 6 — Filesystem, volumes và dữ liệu host

### 10.1. Tài sản cần kiểm soát

- Docker data root hoặc container runtime data directories.
- Daemon socket, service config, SSH host/user keys, registry pull credentials.
- Volume paths, hostPath và bind mounts được cấp cho container.
- Secrets stores và backups.
- Filesystem mount flags, ownership và ACL.
- SELinux file labels nếu host dùng SELinux.

### 10.2. Kiểm tra read-only minh họa

```bash
# Trên Linux host được cấp quyền đọc:
ls -ld /var/lib/docker
ls -l /var/run/docker.sock
stat -c '%a %U:%G %n' /var/run/docker.sock

# Kiểm tra mount table, không thay đổi:
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS
```

`/var/lib/docker` có thể không tồn tại nếu dùng rootless/remote daemon hoặc data-root khác. Nếu permission bị chặn, ghi nhận `UNKNOWN` và đề nghị hệ thống inventory phù hợp; **không sửa chmod/chown** để lấy evidence.

### 10.3. Volumes, bind mounts và runtime socket

| Cấu hình | Rủi ro | Kiểm soát |
|---|---|---|
| HostPath/bind mount cả `/` hoặc `/etc` | Lộ/sửa host filesystem | Cấm hoặc ngoại lệ cực hẹp; ưu tiên volume phạm vi nhỏ |
| Bind mount writable cho app | App bị RCE có thể sửa dữ liệu host được cấp | Non-root, read-only khi có thể, ACL/SELinux |
| Docker socket mount | App có thể gọi API daemon nếu được quyền | Không mount vào app nghiệp vụ; agent/control-plane riêng |
| Secrets trong image/ENV | Credential dễ lộ trong image, process metadata | Secrets manager, build secrets, rotation |
| Backup không mã hóa/quyền rộng | Sao chép volume/keys nhạy cảm | Encryption, access control, retention, test restore |
| Rootfs writable không cần | Persistence/tampering trong writable layer | `readOnlyRootFilesystem`/`--read-only` khi phù hợp |

Đừng nhầm `:ro` trên Unix socket với **API read-only**. Nó không tự hạn chế HTTP methods hoặc operations mà daemon chấp nhận.

## 11. Nhóm kiểm soát 7 — Logging, audit, monitoring và phản ứng

### 11.1. Mục tiêu không phải chỉ “có log”

Cần xác định:

- Có logs về host login, sudo/SSH, daemon startup/config changes không?
- Có Docker events và audit container lifecycle phù hợp không?
- Có quan sát được process exec, runtime socket access, network flow và bất thường kernel không?
- Có liên kết event với **host, time, user identity, container ID, Pod UID, image digest** không?
- Log lưu trữ ở đâu, ai sửa/xóa được, retention bao lâu?
- Có cảnh báo và runbook để hành động khi phát hiện drift hoặc IOC không?

### 11.2. Lệnh đọc trạng thái

```bash
# Phụ thuộc distro/service manager:
systemctl status docker --no-pager
systemctl status auditd --no-pager
journalctl -u docker --since "1 hour ago" --no-pager
```

Không phải mọi host dùng systemd hoặc auditd. Docker Desktop/remote context và agent logs có đường khác; báo đúng khả năng quan sát. **Không chia sẻ nguyên log** nếu có token, hostname/IP nội bộ, registry credentials hoặc dữ liệu nhạy cảm.

### 11.3. Giới hạn Docker events

```bash
docker events --since 10m --until 1s \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

Đây là timeline sự kiện API/runtime có ích nhưng **không luôn xác định principal** đã gọi Docker Engine API. Cần liên kết với SSH/TLS identity, proxy logs, host audit, CI job records, change management và registry audit.

### 11.4. Phản ứng nếu baseline control thất bại

Một finding `FAIL` có thể là:

- **Configuration drift** sau thay đổi ngoài IaC.
- **Regression** sau nâng runtime/OS/image.
- **Exception** chưa được cập nhật.
- **Compromise indicator** (ví dụ Docker API listener mới ở public interface).
- **False positive** vì scanner đọc không đúng host hoặc không hiểu backport.

Phân loại theo mức độ khẩn và rủi ro; không tự sửa production bằng một lệnh shell từ benchmark thiếu review.

## 12. Lập ma trận host hardening có khả năng kiểm chứng

### 12.1. Bộ kiểm soát minh họa

Bảng dưới đây là **baseline ví dụ** cho một Linux Docker host rootful production, không phải bản sao một benchmark có version cụ thể. Đội platform/security phải chỉnh theo OS và use case.

| Control | Mong đợi | Evidence | Rủi ro nếu không đạt |
|---|---|---|---|
| HOST-01 | OS/kernel/runtime còn hỗ trợ và được cập nhật đúng SLA | Vendor advisory + package/kernel runtime | Lỗi kernel/runtime còn khai thác được |
| HOST-02 | Quyền quản trị root/sudo/docker group chỉ cấp người/agent được duyệt | Identity inventory, group/policy | Full host/API access trái phép |
| HOST-03 | SSH/kênh quản trị có xác thực và network restriction | Effective SSH settings, auth/network logs | Unauthorized management |
| HOST-04 | Docker API không phơi lộ TCP không bảo vệ | Daemon config, listeners, firewall | Điều khiển host qua API |
| HOST-05 | Unix socket owner/group/mode đúng chuẩn nội bộ | `stat`, ACL/policy | Client bất hợp lệ gọi daemon |
| HOST-06 | Không mount runtime socket vào app nghiệp vụ | Deployment manifests và runtime mounts | Vượt ranh giới qua daemon API |
| HOST-07 | SELinux/AppArmor/seccomp phù hợp và có hiệu lực | LSM state, process profiles, audit | Runtime isolation yếu |
| HOST-08 | Không cấp privileged/host mounts rộng mặc định | Container/Pod inspect, admission | Lộ host filesystem/kernel |
| HOST-09 | Resource limits và theo dõi cgroups theo workload | Deployment config, cgroup metrics | Host resource exhaustion |
| HOST-10 | Management network và ingress/egress có kiểm soát | Listeners, firewall/CNI, network tests | Lateral movement/exposure |
| HOST-11 | Logs/audit bất biến tương đối và retention phù hợp | Log pipeline, IAM, alerts, audit sample | Khó phát hiện và điều tra |
| HOST-12 | Docker data root, secrets, registry credentials được bảo vệ | Ownership/ACL, secret store audit | Rò rỉ image/volumes/keys |
| HOST-13 | Bản sao dự phòng và phục hồi được kiểm thử | Backup records, restore evidence | Không thể khôi phục sau sự cố |
| HOST-14 | Configuration drift được giám sát và ngoại lệ có hạn | IaC commit, scanner diff, exception register | Sai lệch kéo dài ngoài kế hoạch |

### 12.2. Ma trận trạng thái minh họa

| Control | Expected | Observed giả định | Result | Nhận xét |
|---|---|---|---|---|
| HOST-01 | Kernel nằm trong SLA | Package đã cập nhật, kernel đang chạy chưa thay | **FAIL** | Cần rollout/reboot và đo lại |
| HOST-02 | Docker group có đúng người | Có CI service account không còn dùng | **FAIL** | Review quyền và tài sản liên quan |
| HOST-04 | Không có TCP API không TLS | Không thấy 2375 nhưng chưa xem daemon flags | **MANUAL_REVIEW** | Chưa đủ bằng chứng |
| HOST-05 | Socket hạn quyền | Owner/group/mode đúng policy | **PASS** | Cần bổ sung ACL nếu policy yêu cầu |
| HOST-06 | Không mount socket vào app | Runtime inventory thấy socket trong dashboard | **FAIL** | Ưu tiên vì có đường quản trị host |
| HOST-07 | SELinux enforcing hoặc LSM theo baseline | Ubuntu AppArmor active, không có SELinux | **N/A** cho SELinux cụ thể | Đánh giá AppArmor theo baseline Ubuntu |
| HOST-11 | Logs đẩy về trung tâm | Chưa có quyền xem collector | **UNKNOWN** | Không tự coi là FAIL nếu thiếu evidence |
| HOST-13 | Restore được kiểm thử | Có bản backup nhưng chưa có test restore | **FAIL** nếu yêu cầu test restore | Phải thử theo runbook |

Khi tính compliance score, chỉ tính PASS trên những controls **applicable và đã được đánh giá**; báo riêng UNKNOWN, N/A và exceptions để tránh che giấu độ bao phủ.

### 12.3. Evidence quality

Chất lượng một kết luận phụ thuộc:

- **Đúng tài sản:** host của daemon chứ không phải workstation khác.
- **Đúng thời điểm:** sau khi thay đổi/rollout, có timestamp UTC.
- **Đúng nguồn:** cấu hình hiệu lực và state thực, không chỉ expected YAML.
- **Đủ phạm vi:** mọi listeners, mounts, containers, node pools, identities liên quan.
- **Có thể tái lập:** lệnh/collector version, policy version và cách diễn giải.
- **An toàn:** đã redaction secrets, hạn chế quyền và lưu evidence đúng nơi.
- **Không bị thao túng:** đánh giá mức tin cậy của telemetry trong trường hợp nghi host compromise.

Kết luận “PASS” từ một lệnh `grep` trong file cấu hình bị override bởi flags runtime là bằng chứng kém.

## 13. Phân loại sai lệch và tránh kết luận sai

### 13.1. Configuration drift là gì?

**Configuration drift** là sự sai khác giữa cấu hình host đang chạy và trạng thái đã phê duyệt. Ví dụ:

- Một kỹ sư tạm cho phép SSH password login để xử lý sự cố nhưng không khôi phục policy.
- Một script CI thay nhóm chủ sở hữu Docker socket hoặc thêm service account vào `docker`.
- Khi nâng phiên bản runtime, systemd drop-in cũ khiến daemon xuất hiện listener TCP không dự định.
- Node mới được dựng từ image chưa cập nhật agent audit, dù IaC hiện tại đã có policy.
- Một người vận hành đổi `sysctl` bằng lệnh trực tiếp; lần reboot sau giá trị khác config mong đợi.

Drift không phải lúc nào là sự cố an ninh: có thể là thay đổi vận hành hợp lệ nhưng chưa được cập nhật vào IaC. Dù vậy, **cần bằng chứng và change approval** để phân biệt.

### 13.2. False positive, false negative và missing evidence

| Tình huống | Lỗi đánh giá | Phương án |
|---|---|---|
| Scanner thấy kernel version cũ, không nhận ra vendor backport | False positive | Đối chiếu distro advisory và package build |
| Scanner thấy kernel package đã cài, không nhìn kernel đang chạy | False negative | Xác minh runtime kernel và reboot status |
| Đọc `docker.sock` trên workstation trong khi Docker context dùng remote SSH | Wrong asset | Đọc đúng daemon host |
| Không có lệnh `getenforce` trên Ubuntu/AppArmor | N/A hoặc UNKNOWN bị nhầm FAIL | Xác nhận LSM và baseline đúng distro |
| Không thấy port 2375 | False negative nếu API listen port khác | Kiểm tra daemon configuration, mọi listener, proxy/firewall |
| `docker inspect` không có resource limit nhưng host có policy khác | Cần review | Xem runtime/cgroup/orchestrator policy thật |
| File `daemon.json` không chứa `hosts` nhưng systemd `-H` có TCP | False negative | Kiểm tra effective flags/unit/drop-ins |
| Có logs ở host nhưng agent không ship về trung tâm | False positive “audit đủ” | Test retention/collection và alert pipeline |
| AppArmor package cài nhưng profile của workload unconfined | False positive “LSM bảo vệ” | Kiểm tra profile đang áp vào process |

### 13.3. Vì sao không dùng điểm số làm kết luận duy nhất?

Một host có 95% PASS nhưng chứa **một Docker API không xác thực phơi lộ tới mạng không tin cậy** có thể rủi ro cao hơn host 85% PASS nhưng các sai lệch chỉ nằm ở những kiểm soát ít ảnh hưởng.

Chỉ số compliance hữu ích cho theo dõi, nhưng ưu tiên an ninh cần thêm:

- Mức độ phơi lộ thực tế.
- Tài sản trên host (production secrets, workloads khác, registry credentials).
- Quyền của principal có thể khai thác.
- Khả năng khai thác hiện tại và các biện pháp bù.
- Số node và mức độ lặp lại của sai lệch.
- Khả năng phát hiện, cô lập và hồi phục.

**Kết luận an toàn cần dựa vào đường tấn công và bằng chứng, không chỉ tỷ lệ checkbox.**

## 14. Ưu tiên khắc phục theo rủi ro và tác động vận hành

### 14.1. Mô hình xếp hạng đơn giản

Một nhóm có thể dùng mô hình định tính:

- **Exposure (E):** endpoint/tài nguyên có thể tới được bởi ai?
- **Privilege/impact (I):** quyền bị lộ có thể tác động tới host/cluster mức nào?
- **Likelihood (L):** tiền đề khai thác có thực tế không?
- **Compensating controls (C):** có firewall, mTLS, policy khác đang hoạt động không?
- **Operational dependency (D):** thay đổi có thể làm đứt workload/khóa admin không?

Có thể dùng điểm **Priority = E × I × L** với các mức 1–5 để sắp hàng **tham khảo**, rồi đọc cả C/D và ưu tiên quản trị. Không trình bày con số này là CVSS hoặc công thức chuẩn CIS/NIST.

| Finding giả định | E | I | L | Tích | Khuyến nghị |
|---|---:|---:|---:|---:|---|
| Docker API TCP không auth trong management network chung | 5 | 5 | 4 | 100 | Ưu tiên cao, chặn exposure và xác minh compromise |
| Container web được mount Docker socket rootful | 4 | 5 | 4 | 80 | Ưu tiên cao, thiết kế lại thay vì chỉ `:ro` |
| Kernel runtime thiếu bản vá có CVE reachable | 4 | 5 | 3 | 60 | Đánh giá advisory/exploitability, thay node/patch sớm |
| Một sysctl chưa theo baseline nhưng feature không dùng | 1 | 2 | 1 | 2 | Review applicability trước khi thay |
| File backup có permission rộng nhưng không chứa sensitive data | 2 | 2 | 2 | 8 | Thu hẹp permission, xác minh loại dữ liệu |

Giá trị E/I/L là **minh họa**, không mô tả máy cụ thể. Một finding rủi ro rất cao có thể cần containment ngay, không nhất thiết đợi kỳ patch.

### 14.2. Ma trận thay đổi và kiểm thử

| Loại remediation | Điều kiện phụ thuộc | Kiểm thử trước rollout | Rollback |
|---|---|---|---|
| Thu hồi Docker group membership | User/runner nào đang dùng socket | Chạy job với quyền nhỏ hơn; kiểm tra login và build | Khôi phục quyền được duyệt tạm thời nếu thực sự cần |
| Đóng Docker API listener TCP | Remote admin clients hiện có | Xác minh kênh SSH/mTLS thay thế; firewall | Kênh quản trị dự phòng được phê duyệt |
| Bật SELinux/AppArmor policy chặt hơn | App filesystem/network/process behavior | Smoke/integration + audit denials | Khôi phục profile/policy đã ký duyệt |
| Đổi sysctl networking | Docker bridge/CNI/load balancer | DNS, Pod-to-Pod, ingress/egress, node routing | Revert version-controlled config |
| Cập nhật kernel/runtime | Workloads, device/CNI/storage, downtime | Node canary, drain, restart, health checks | Thay node/image theo release plan |
| Chuyển sang rootless | Storage, network, ports, cgroups, volume access | Functional/regression/performance | Quay về runtime design cũ có kiểm soát |
| Giảm host mounts/privileged | Ứng dụng/agent cần filesystem/capability | Feature test và security policy test | Exception tạm với owner/time limit |

Đặc biệt, **cần rollback khỏi một thay đổi hardening gây outage** mà không quay về cấu hình nguy hiểm vô thời hạn. Ngoại lệ chỉ mang tính tạm thời và phải có theo dõi.

## 15. Baseline-as-code, IaC và kiểm soát thay đổi

### 15.1. Từ tài liệu sang cấu hình có thể kiểm chứng

Baseline nên được triển khai và kiểm tra qua code khi phù hợp:

- **Golden image** hoặc immutable node image đã áp cấu hình bảo mật.
- Terraform/Ansible/cloud-init hoặc công cụ quản lý cấu hình dùng version control.
- Policy-as-code cho Docker/Kubernetes deployment specs.
- CI kiểm tra IaC manifests, secrets và daemon/socket exposures.
- Trên node: collector đọc trạng thái và gửi report có timestamp.
- Alerts khi có drift, đặc biệt với control quan trọng.
- Chủ sở hữu các ngoại lệ và expiration được theo dõi tự động nếu hệ thống hỗ trợ.

Không nên làm “đánh giá hardening” bằng script tự động **sửa mọi thứ theo benchmark** trên production mà không biết tác động tới kubelet, network, storage và quyền vận hành.

### 15.2. Dữ liệu report có thể tự động xử lý

Ví dụ cấu trúc YAML báo cáo **minh họa**, không phải schema chuẩn bắt buộc:

```yaml
assessment:
  asset_id: lab-node-01
  environment: lab
  assessed_at_utc: "2026-12-14T00:00:00Z"
  baseline:
    name: "Organization Linux Container Host Baseline"
    version: "1.2.0"
    source_reference: "Approved CIS/vendor mappings"
  collector:
    mode: "read-only"
    scope: "host-and-docker-engine"
controls:
  - id: HOST-API-01
    applicability: applicable
    requirement: "Do not expose unauthenticated Docker Engine API"
    expected: "Only approved Unix socket/SSH/mTLS endpoint"
    observed: "Unix socket found; TCP ownership pending review"
    evidence_ref: "evidence/host-api-01-redacted"
    result: MANUAL_REVIEW
    owner: platform
    next_action: "Validate daemon flags, network policy, listeners"
  - id: HOST-PATCH-01
    applicability: applicable
    requirement: "Running kernel within approved patch SLA"
    expected: "Vendor patched kernel running"
    observed: "New kernel package installed; running kernel not yet replaced"
    evidence_ref: "evidence/kernel-status-redacted"
    result: FAIL
    owner: platform
    next_action: "Schedule node replacement and re-assessment"
```

Các giá trị, ngày và hostname là ví dụ. Trong môi trường thật, lưu evidence bằng đường tham chiếu hoặc hệ thống lưu trữ phù hợp, **không nhúng raw secrets vào YAML report**.

### 15.3. Version mọi thứ liên quan

Một phép đánh giá có ý nghĩa nếu biết:

- Version baseline/benchmark và từng exception.
- Version collector/script và tham số thực thi.
- OS/kernel/runtime version trên host lúc quan sát.
- Commit/image digest của IaC hoặc golden image.
- Timestamp UTC, node ID và môi trường.
- Identity của người/công cụ thu thập.
- Kết quả kiểm chứng sau remediation.

Điều này giúp biết finding thay đổi do **host drift** hay do **benchmark được nâng cấp**.

## 16. Ngoại lệ và biện pháp bù

### 16.1. Không phải mọi FAIL đều sửa ngay bằng cách giống nhau

Một số controls có thể xung đột yêu cầu kỹ thuật:

- Network node phải bật IP forwarding cho CNI.
- Một agent giám sát thực sự cần capability đặc biệt hoặc host namespaces.
- Node pool do cloud provider quản lý không cho sửa file service trực tiếp.
- Ứng dụng cũ cần tính năng không tương thích với rootless.
- Logging có thể chứa dữ liệu nhạy cảm, phải giữ retention theo quy định riêng.

Không nên dùng `N/A` để che đi một control có thể áp dụng nhưng khó sửa. Thay vào đó ghi **ACCEPTED_EXCEPTION** hoặc remediation plan với risk owner, biện pháp bù và thời hạn.

### 16.2. Mẫu hồ sơ ngoại lệ

```text
Exception ID:     EX-HOST-2026-017
Control:          HOST-07 - SELinux/AppArmor confinement
Asset/Scope:      one approved legacy node pool
Reason:           specific driver compatibility limitation
Risk:             broader filesystem/process access than baseline
Compensating:     isolated node pool, strict ingress/egress, reduced privileges
Evidence:         driver logs, policy denials, feature tests
Owner:            platform/security approvers
Approved until:   <explicit expiry date>
Review trigger:   runtime/kernel/driver upgrade or any security incident
Exit criteria:    driver and workload pass confinement tests
```

Đây là mẫu minh họa. **Ngoại lệ không biến finding thành PASS**. Nó cho thấy tổ chức biết rủi ro và đang quản trị rủi ro đó có thời hạn.

### 16.3. Những kiểm soát bù không tương đương hoàn toàn

Ví dụ:

- Firewall hạn chế Docker TCP API giúp giảm exposure nhưng **không** thay TLS authentication khi client từ vùng được phép bị xâm nhập.
- Rootless daemon giảm quyền host nhưng **không** thay API authorization hoặc bảo vệ secrets.
- Seccomp giảm một số syscall nhưng **không** bảo đảm không có lỗi kernel.
- Node pool riêng giảm blast radius nhưng không sửa bản thân ứng dụng RCE.
- Immutable image tăng khả năng phục hồi nhưng không thay monitoring/incident response.

Trong báo cáo, ghi **rủi ro còn lại** sau khi áp bù, thay vì nói control bù “giải quyết hoàn toàn”.

## 17. Bài lab 1 — Lập hồ sơ host và xác định baseline áp dụng

### 17.1. Điều kiện an toàn

Thực hiện trên máy Linux lab hoặc tài sản nội bộ bạn **được phép xem cấu hình**. Lệnh dùng để **đọc**, không sửa OS, daemon, service, sysctl hay firewall.

Trước khi bắt đầu, xác nhận bạn đang ở **host của daemon**, không chỉ workstation có Docker CLI. Khi dùng Docker Desktop, ghi rõ kernel Linux VM và hạn chế quyền xem node nội bộ.

### 17.2. Thu thập inventory

```bash
hostname
date -u
uname -r
cat /etc/os-release
id
docker context show
docker version
```

Nếu Docker CLI/daemon không tồn tại, ghi `N/A` cho phần Docker-specific và tìm runtime thực theo phạm vi được giao; không cài Docker chỉ để chạy benchmark.

### 17.3. Bài tập

Điền bảng:

| Trường | Giá trị lab cần điền |
|---|---|
| Asset ID / host role | ... |
| OS/distro release | ... |
| Kernel đang chạy | ... |
| Runtime/engine | ... |
| Rootful/rootless evidence | ... |
| Network zone | ... |
| Baseline phù hợp | ... |
| Baseline version/profile | ... |
| Ai chịu trách nhiệm node? | ... |
| Nhóm controls N/A có lý do | ... |

**Câu hỏi:** nếu Docker CLI kết nối một remote daemon qua SSH, kernel của workstation và kernel của Docker host khác nhau, kernel nào phải so với baseline Docker host? Vì sao?

**Tiêu chí đạt:** giải thích chính xác host được đánh giá và không gộp thông tin client/server.

## 18. Bài lab 2 — Đối chiếu daemon API và quyền socket (read-only)

### 18.1. Quan sát

Trên host Linux lab dùng Docker rootful, hoặc điều chỉnh theo cách runtime hoạt động:

```bash
docker context ls
docker context show
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'

ls -l /var/run/docker.sock
stat -c '%A %U:%G %n' /var/run/docker.sock
getent group docker
ss -ltnp
```

Các lệnh có thể báo lỗi do platform/permission — ghi kết quả thực, **không** mở socket hoặc sửa mode. Nếu Docker context trỏ daemon remote, `ss` và `stat` local không thay evidence server; cần xem đúng host theo quyền được cấp.

### 18.2. Tự đánh giá ba controls

| Control | Requirement | Evidence cần điền |
|---|---|---|
| HOST-API-01 | Không có Docker TCP API không xác thực reachable | Listener/config/firewall trên daemon host |
| HOST-API-02 | Quyền Docker socket giới hạn trong principals được duyệt | Mode, group, ACL, membership |
| HOST-API-03 | Không mount runtime socket vào ứng dụng không cần | Deployment/Compose manifests, runtime mounts |

Đối với HOST-API-01, **chỉ thiếu port 2375 chưa đủ cho PASS**. Cần đối chiếu daemon flags, listener ownership, network reachability và các endpoint/proxy khác.

### 18.3. Trường hợp diễn giải

Một host có socket `root:docker` mode `0660`, nhưng nhóm `docker` chứa một tài khoản CI cũ. HOST-API-02 có thể **FAIL** dù mode file nhìn đúng, vì baseline đòi **membership được phê duyệt**. Hành động đúng là điều tra phụ thuộc CI và thu hồi theo quy trình, không đổi socket thành world-writable.

## 19. Bài lab 3 — Kernel controls, LSM và resource isolation

### 19.1. Lệnh read-only

```bash
uname -r
sysctl kernel.kptr_restrict
sysctl kernel.dmesg_restrict
sysctl kernel.yama.ptrace_scope
sysctl net.ipv4.ip_forward

grep -E '^(CapEff|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/uid_map
```

Nếu hệ thống có SELinux/AppArmor tools:

```bash
getenforce
sestatus
aa-status
```

Dựa vào distro, một số lệnh không tồn tại hoặc khóa sysctl không được hỗ trợ. Ghi **đúng** điều đó, không biến khoảng trống thành PASS/FAIL.

### 19.2. Bài tập đối chiếu

| Quan sát | Phân tích cần làm |
|---|---|
| `kernel.dmesg_restrict` có một giá trị | Giá trị có đúng baseline cho kernel/distro này? Có tác động agent monitoring? |
| `kernel.yama.ptrace_scope` không tồn tại | Host có Yama LSM không? Control có applicable? |
| `net.ipv4.ip_forward=1` | Host có làm routing/CNI? Không tự đánh FAIL nếu cần forwarding |
| `NoNewPrivs: 0` trong shell host | Trạng thái của shell đang đọc; không suy ra containers đều thiếu NNP |
| SELinux Disabled nhưng AppArmor active | Baseline distro yêu cầu LSM nào? Kiểm tra profile thực của workload |
| `uid_map` là identity mapping | Process có dùng user namespace riêng không? Có phải đúng process cần đánh giá? |

**Câu hỏi:** vì sao đọc `/proc/self/status` trong shell host không chứng minh Pod production có seccomp RuntimeDefault? Trả lời bằng khái niệm **process scope và runtime context**.

## 20. Bài lab 4 — Review container runtime hardening

### 20.1. Chạy container lab giới hạn quyền

Trên Docker Engine **lab** được phép tạo container, có thể dùng BusyBox để xem trạng thái cơ bản:

```bash
docker run --rm \
  --name host-hardening-review \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 \
  sh -c 'id; uname -r; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

Lệnh chạy một process ngắn không mở port, không mount socket, không chạy privileged. Chỉ chạy trên lab; nó không thay host security settings.

### 20.2. Phân biệt host và workload

| Kiểm tra | Lớp áp dụng |
|---|---|
| Docker `--user 10001` | Process identity trong container |
| `--cap-drop ALL` | Container capability sets |
| `no-new-privileges` | Ngăn tăng quyền qua exec của process |
| `--pids-limit` | PIDs cgroup resource limit |
| `--read-only` | Writable rootfs của container |
| `--network none` | Network namespace/lab network |
| `uname -r` | Kernel Linux của daemon host |
| Docker Engine version/daemon config | Host/runtime control plane |
| Host patch advisories | Kernel/runtime vulnerability management |

**Câu hỏi:** nếu mọi container flags đều đúng nhưng host có Docker API TCP không xác thực, hardening đã đủ chưa? Không: API control plane nằm ngoài phạm vi các flags process đó.

## 21. Bài lab 5 — Viết báo cáo đối chiếu với ngoại lệ

### 21.1. Tình huống giả định

Một host production chạy Docker rootful có các quan sát:

- Kernel package đã cập nhật nhưng node chưa reboot.
- Docker socket owner/group/mode đúng, nhưng một tài khoản không còn dùng vẫn ở nhóm `docker`.
- Không thấy listener TCP 2375, chưa có evidence systemd flags và firewall.
- Một monitoring container có mount Docker socket để thu events.
- SELinux enforcing và audit agent đang chạy, nhưng chưa kiểm chứng chúng áp lên container monitoring.
- Backup được ghi hằng ngày, chưa có test restore trong quý gần nhất.

### 21.2. Nhiệm vụ

Đánh giá ít nhất sáu dòng bằng bảng:

| Control | Expected | Observed | Applicability | Result | Evidence gap | Risk | Next action |
|---|---|---|---|---|---|---|---|
| Host kernel patched | Running patched kernel | Package mới, kernel chưa restart | Yes | FAIL | Runtime version/advisory | Cao tùy CVE | Thay node/reboot theo runbook |
| Docker group least privilege | Approved members only | Account cũ còn trong group | Yes | FAIL | Ownership của account/job | Cao | Thu hồi và rà soát logs |
| Docker API exposure | No unauthorized API path | Không thấy 2375 | Yes | MANUAL_REVIEW | Full listeners/config/network | Cao nếu public | Kiểm tra đủ endpoint |
| Socket mount policy | Không cấp full API cho app | Monitoring container có socket | Yes | MANUAL_REVIEW/FAIL | Need + AuthZ/architecture | Cao | Chuyển telemetry hoặc kiểm soát agent |
| LSM effective | Policy áp đúng workload | SELinux enforcing ở host | Yes | MANUAL_REVIEW | Process context/profile/audit | Trung bình | Đo process context |
| Recovery test | Restore test gần đây | Chưa thử trong quý | Yes | FAIL nếu baseline yêu cầu | Recovery record | Cao cho availability | Tổ chức restore test |

Đây chỉ là dữ liệu huấn luyện. **Không** coi trạng thái ví dụ là tình trạng của host thật.

### 21.3. Giao nộp giả định

Người học viết một báo cáo gồm:

1. Host identity và baseline version/profile.
2. Bảng controls, expected/observed/applicability/status.
3. Ít nhất một control `UNKNOWN` hoặc `MANUAL_REVIEW` có nêu evidence gap.
4. Ba findings ưu tiên cao nhất và lý do.
5. Remediation owners, khả năng rollback và kiểm thử.
6. Một mẫu exception nếu có thay đổi không thể thực hiện ngay.
7. Kế hoạch đo lại và chỉ số drift.

**Tiêu chí đạt:** người đọc khác có thể dựa vào evidence và assumptions để kiểm tra lại kết luận; không chỉ nhìn màu xanh/đỏ.

## 22. Bài lab 6 — Phân tích kế hoạch thay đổi gia cố mà không gây outage

### 22.1. Anti-pattern để review trên giấy

Một script hardening được đề xuất với nội dung sau:

```bash
# KHÔNG CHẠY: ví dụ anti-pattern có thể làm gián đoạn node.
sysctl -w net.ipv4.ip_forward=0
systemctl stop docker
chmod 666 /var/run/docker.sock
```

Đây là các lệnh minh họa **cấu hình có rủi ro**, không phải hướng dẫn thực thi. Chúng có thể vô hiệu network forwarding, dừng Docker daemon và mở quyền socket quá rộng.

### 22.2. Câu hỏi

1. Với Docker bridge/Kubernetes CNI, thay `ip_forward` có thể làm hỏng hoạt động gì?
2. `systemctl stop docker` có phù hợp như một thao tác “hardening mặc định” không?
3. Vì sao `chmod 666` đi ngược mục tiêu bảo vệ Docker API?
4. Phải có những kiểm thử nào trước và sau khi thay một sysctl network?
5. Cách triển khai an toàn hơn là gì nếu chuẩn yêu cầu chỉnh một kernel parameter?

### 22.3. Đáp án gợi ý

- `ip_forward` có thể cần thiết cho routing qua network namespaces; không áp 0 nếu không xét đường traffic.
- Dừng daemon có thể gián đoạn hoạt động quản lý hoặc container lifecycle, tùy cấu hình; không làm theo checklist không ngữ cảnh.
- Socket world-writable cho nhiều process thêm quyền tới Docker API; trên daemon rootful hậu quả lớn.
- Cần test DNS, pod-to-pod, ingress/egress, registry/image pull, node readiness, firewall policies và rollback.
- Dùng IaC/golden image có peer review, canary rollout, staging tests, rollback, đo lại — không thay trực tiếp tất cả nodes cùng lúc.

## 23. Bảng phân biệt “tuân thủ” và “an toàn thực tế”

| Mệnh đề | Kết luận phù hợp |
|---|---|
| “Scanner báo 100% PASS.” | Các rules được scanner đánh giá tại thời điểm đó đạt; còn giới hạn scope/evidence. |
| “Docker socket mode là 0660.” | Mode nhìn phù hợp với nhiều baseline; vẫn phải review group membership/ACL và socket exposure. |
| “Đã bật SELinux enforcing.” | Host policy đang enforce theo trạng thái được quan sát; còn phải xem process domain/labels và ngoại lệ. |
| “Có seccomp RuntimeDefault.” | Một lớp syscall filtering đã được yêu cầu/áp; không chặn mọi lỗi kernel và API misuse. |
| “Không có CVE kernel theo image scan.” | Không đủ dữ liệu về host kernel; phải kiểm tra node/advisory riêng. |
| “Đã vá package kernel.” | Phải xác minh đang chạy kernel được vá và trạng thái reboot/node replacement. |
| “Chỉ dùng Docker qua SSH.” | Kênh quản trị có SSH, nhưng quyền Docker socket của account từ xa vẫn quan trọng. |
| “Không mở port 2375.” | Chưa khẳng định API không có listener khác hoặc socket bị mount. |
| “Node pool được quản lý bởi cloud provider.” | Cần xác định phần shared responsibility, OS/image lifecycle và controls mà tổ chức kiểm soát. |
| “Có bản backup.” | Chưa chứng minh restore hoạt động; cần test được audit và RPO/RTO thực. |
| “Một control không áp dụng.” | Ghi N/A với lý do có thể kiểm chứng; không cộng thành PASS một cách che giấu. |
| “Có exception được duyệt.” | Đã quản trị rủi ro có thời hạn; finding kỹ thuật vẫn là sai lệch. |

## 24. Theo dõi liên tục và đánh giá lại sau thay đổi

### 24.1. Khi nào cần chạy lại assessment?

Một cadence hữu ích có thể dựa vào:

- **Khi tạo host/node mới** hoặc trước khi image được đưa vào node pool.
- **Sau thay đổi kernel/runtime** và khi reboot/replace node.
- **Sau sửa daemon config, socket permissions, firewall hoặc SSH**.
- **Sau thay deployment policy**, đặc biệt privileged containers và host mounts.
- **Sau thay đổi CI runner/registry/secret provisioning**.
- **Theo chu kỳ tổ chức** đối với controls cần kiểm toán.
- **Khi có advisory bảo mật khẩn cấp** hoặc nghi incident/config drift.

Không có chu kỳ duy nhất đúng cho mọi hệ thống; đặt tần suất theo mức rủi ro, độ động của hạ tầng và khả năng collector.

### 24.2. Những chỉ số giúp quản trị

- **Coverage:** % host trong scope được đo đủ controls áp dụng.
- **Known gaps:** số `FAIL`, `UNKNOWN`, `MANUAL_REVIEW` và exceptions riêng.
- **Critical exposure count:** số daemon/API/management endpoints có rủi ro cao đã xác minh.
- **Patch compliance:** % nodes chạy kernel/runtime đạt SLA vendor.
- **Mean time to remediate:** thời gian xử lý findings theo mức nghiêm trọng.
- **Exception age:** số ngoại lệ quá hạn hoặc không có owner.
- **Drift recurrence:** số findings tái xuất hiện sau rollout.
- **Recovery assurance:** tỷ lệ backup/restore test đạt theo kế hoạch.
- **Evidence freshness:** bằng chứng gần nhất có còn đại diện cấu hình production không?

Không đánh đổi tính đúng đắn để cải thiện dashboard metric: một tỷ lệ PASS cao nhưng nhiều UNKNOWN/NA không kiểm chứng vẫn không đáng tin.

### 24.3. Quy trình phản ứng khi có drift nghiêm trọng

```mermaid
flowchart TD
    A["Collector phát hiện drift/vi phạm baseline"] --> B["Định danh asset, thời điểm, baseline version"]
    B --> C["Xác minh evidence và tính áp dụng"]
    C --> D{"Đây là exposure/compromise đáng nghi?"}
    D -->|"Không chắc"| E["Đối chiếu IaC/change record và đo lại"]
    D -->|"Có / rủi ro cao"| F["Báo Security/SRE, hạn chế exposure theo IR runbook"]
    E --> G["Tạo finding + owner + risk rank"]
    F --> G
    G --> H["Staging/canary fix, rollback plan"]
    H --> I["Rollout có kiểm soát"]
    I --> J["Thu evidence mới và xác nhận close"]
    J --> K["Cập nhật baseline/IaC/exception và detection"]
```

### 24.4. Điều gì cần xảy ra sau một sự cố?

Nếu một host có dấu hiệu Docker API bị lạm dụng hoặc kernel/node bị chiếm, không chỉ áp lại cấu hình rồi tuyên bố an toàn. Cần đánh giá:

- Độ tin cậy của logs/config trên host nghi compromised.
- Mọi containers/volumes và credentials trên cùng daemon/node.
- Thay đổi tới image, registry, CI/CD hoặc other hosts qua credential.
- Phạm vi secrets và yêu cầu rotate.
- Nhu cầu **reimage node từ nguồn tin cậy**.
- Những chỗ baseline/scanner đã bỏ sót và cần cập nhật detection.

Assessment là một **nguồn bằng chứng**, không phải công cụ thay cho điều tra và khôi phục hệ thống.

## 25. Những ngộ nhận phổ biến

| Ngộ nhận | Diễn giải đúng |
|---|---|
| “Cứ áp toàn bộ CIS benchmark là an toàn.” | Phải chọn đúng phiên bản, profile, asset role và xác minh applicability. |
| “Compliance 100% đồng nghĩa không bị tấn công được.” | Chỉ cho thấy các controls được kiểm tra đã đạt trong scope đó. |
| “Không đọc được một control nghĩa là FAIL.” | Có thể UNKNOWN do quyền, tool hoặc nhầm host. |
| “N/A có nghĩa PASS.” | N/A là không áp dụng có lý do; nên báo riêng. |
| “Kernel package đã nâng là kernel đang chạy đã vá.” | Có thể cần reboot/replacement node; phải kiểm tra running kernel. |
| “Image scanner phát hiện mọi kernel CVE.” | Image scan và host kernel inventory là hai lớp khác nhau. |
| “Rootless daemon không cần bảo vệ API.” | API vẫn điều khiển tài nguyên user/daemon, có thể chứa secrets. |
| “Docker group bình thường như các group khác.” | Full rootful daemon API access thường mang quyền host rất cao. |
| “`docker.sock:ro` nghĩa chỉ được gọi API GET.” | Read-only filesystem mount không giới hạn thông điệp API gửi qua socket. |
| “Không thấy 2375 là Docker API an toàn.” | Có thể còn listener khác, remote proxy hoặc Unix socket sai quyền. |
| “Bật AppArmor/SELinux là mọi container được confined đúng.” | Cần kiểm tra profile/domain thực tế và policy áp trên process. |
| “Tất cả nodes đều nên tắt IP forwarding.” | Docker networking/Kubernetes CNI có thể cần nó. |
| “Host có systemd nên mọi lệnh `systemctl` đều áp dụng.” | Rootless, Desktop, immutable nodes và distro khác có thể dùng service manager khác. |
| “Chỉ cần một script tự khắc phục không qua review.” | Các thay đổi kernel/network/daemon có thể gây outage, cần test/rollback. |
| “Có backup là có khả năng phục hồi.” | Phải thử restore theo workload, RPO/RTO và phụ thuộc storage. |
| “Đã có ngoại lệ thì finding coi như đóng.” | Ngoại lệ có thời hạn, owner và residual risk; không biến FAIL thành PASS. |
| “Một host không có Docker tức không cần bảo vệ runtime.” | Containerd/CRI-O/kubelet vẫn có APIs, sockets và policy nhạy cảm. |

## 26. Checklist tự đánh giá

Đánh dấu khi có thể **đưa bằng chứng và diễn giải phù hợp**:

- [ ] Tôi phân biệt benchmark tham chiếu với baseline đã được tổ chức lựa chọn.
- [ ] Tôi biết ghi benchmark version/profile, OS/kernel/runtime version và host role.
- [ ] Tôi xác định đúng Docker host thay vì nhầm với máy chạy CLI.
- [ ] Tôi phân biệt PASS, FAIL, N/A, UNKNOWN, MANUAL_REVIEW và ACCEPTED_EXCEPTION.
- [ ] Tôi hiểu vì sao kiểm tra version kernel phải xét vendor backport và running kernel.
- [ ] Tôi xem quyền root/sudo/docker group như phần của management-plane hardening.
- [ ] Tôi biết cách kiểm kê Docker socket/listeners mà không làm thay đổi daemon.
- [ ] Tôi không xem socket mount `:ro` là Docker API read-only.
- [ ] Tôi biết SELinux/AppArmor/seccomp/capabilities phải kiểm tra trạng thái thực của process.
- [ ] Tôi không đặt mọi sysctl theo một cấu hình chung mà bỏ qua CNI/network role.
- [ ] Tôi biết rootless, userns-remap và non-root container giải quyết các vấn đề khác nhau.
- [ ] Tôi hiểu bảo vệ storage, backups và image/registry credentials là phần của host security.
- [ ] Tôi có thể lập bảng requirement/expected/observed/evidence/result/owner.
- [ ] Tôi phân tích được rủi ro và false positive của scanner.
- [ ] Tôi nêu được ba điều kiện trước khi đổi kernel/daemon/network setting trên production.
- [ ] Tôi giải thích được ngoại lệ, owner, expiry và compensating control.
- [ ] Tôi hoàn thành ít nhất hai bài lab, ghi lệnh và kết quả thực.
- [ ] Tôi biết cách theo dõi drift và xác minh lại sau remediation.
- [ ] Tôi phân biệt đạt benchmark với bảo đảm an toàn toàn bộ DevSecOps lifecycle.

### Câu hỏi ôn tập có đáp án ngắn

1. **Baseline khác benchmark ở đâu?** Benchmark là tài liệu tham chiếu; baseline là tập kiểm soát tổ chức chọn và tùy chỉnh cho tài sản cụ thể.
2. **Vì sao phải biết host role?** Vì yêu cầu kernel/network/daemon khác nhau giữa Docker host, CI runner, managed Kubernetes node và workstation.
3. **Không thấy `/var/run/docker.sock` thì đã an toàn?** Chưa; có thể là rootless/remote daemon hoặc runtime khác.
4. **Khi nào N/A hợp lệ?** Control không áp dụng theo kiến trúc thật, có bằng chứng và rationale.
5. **Tại sao UNKNOWN không được tính PASS?** Chưa đủ bằng chứng xác nhận yêu cầu đạt.
6. **Kernel version cũ có chắc thiếu vá?** Không; vendor có thể backport fix, cần advisory và package build.
7. **Package kernel mới đã cài thì node đã vá?** Không chắc; đang chạy kernel nào và đã reboot/replace chưa?
8. **`net.ipv4.ip_forward=1` có luôn FAIL?** Không; CNI/bridge routing có thể cần, phải xét baseline đúng role.
9. **`docker.sock` mode 0660 có đủ?** Chưa; xem group membership, ACL, daemon rights và socket mounts.
10. **Có mTLS Docker API thì không cần authorization?** Sai; AuthN/transport không thay quyền theo API operation.
11. **Rootless có làm kernel container riêng?** Không với container Linux truyền thống; giảm quyền daemon, kernel vẫn chung.
12. **Tại sao một report chỉ có PASS percentage là thiếu?** Không cho biết asset coverage, UNKNOWN, ngoại lệ và exposure quan trọng.
13. **Vì sao một change hardening cần rollback?** Cấu hình sysctl/daemon/LSM có thể làm workload mất kết nối hoặc không khởi động.
14. **Có auditd package nghĩa có host auditing tốt?** Chưa; cần xem service, rules, pipeline, retention và khả năng truy vết.
15. **Một host đã PASS rồi có cần đánh giá lại?** Có; runtime upgrades, patch, config drift, CI changes và incident làm state thay đổi.

## 27. Tài liệu tham khảo và hướng học tiếp

Để triển khai thực tế, luôn chọn **bản hướng dẫn đúng OS/distro, Docker Engine/runtime, Kubernetes version và thời điểm đánh giá**. Danh sách dưới đây là các nguồn gốc có thể dùng để lập mapping; không mặc định nội dung của chúng tạo một bộ baseline hợp lệ cho mọi host.

- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — benchmark theo sản phẩm, OS và phiên bản; đối chiếu profile và control ID từ bản được sử dụng thực tế.
- [CIS Docker Benchmark — Docker Bench Security](https://github.com/docker/docker-bench-security) — công cụ kiểm tra tham khảo; cần xác nhận hỗ trợ phiên bản engine và kiểm duyệt findings.
- [Docker Engine security](https://docs.docker.com/engine/security/) — kiến trúc bảo mật daemon/container và quyền host.
- [Docker daemon configuration](https://docs.docker.com/engine/daemon/) — nguồn cấu hình Docker Engine.
- [Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/) — quyền truy cập Unix socket/SSH/TLS.
- [Docker Rootless mode](https://docs.docker.com/engine/security/rootless/) — kiến trúc và giới hạn của daemon rootless.
- [Docker Seccomp profiles](https://docs.docker.com/engine/security/seccomp/) — lọc syscalls và kiểm soát runtime.
- [Linux kernel documentation — sysctl](https://docs.kernel.org/admin-guide/sysctl/index.html) — tham số kernel và ý nghĩa.
- [Linux kernel documentation — cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — giới hạn tài nguyên và accounting.
- [Kubernetes — Security checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — các khu vực bảo vệ cluster/node/workloads.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — cấu hình Pod tối thiểu.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — bằng chứng từ Kubernetes API audit.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — threat model theo vòng đời container.
- [NIST SP 800-123 — Guide to General Server Security](https://csrc.nist.gov/pubs/sp/800/123/final) — hướng dẫn bảo mật máy chủ.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — catalog controls phục vụ quản trị rủi ro, cần chuyển thành bài kiểm tra cụ thể.
- [Red Hat Enterprise Linux Security Hardening](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/security_hardening/index) — tham chiếu theo distro/version cho host dùng RHEL.
- [Ubuntu Security Documentation](https://documentation.ubuntu.com/security/) — tham khảo host hardening và security updates trên Ubuntu.

**Kết luận:** đối chiếu cấu hình host với hướng dẫn gia cố là một **quy trình dựa trên tài sản, phiên bản, bằng chứng và rủi ro**, không phải chạy một script “chấm điểm” rồi tin kết quả. Với mỗi finding, hãy lần lượt hỏi: **đây là host nào → control có áp dụng không → benchmark nào/phiên bản nào → expected là gì → observed lấy từ đâu → kết luận có đáng tin không → cần ưu tiên và thay đổi thế nào → ai chịu trách nhiệm → đo lại bằng chứng nào**. Làm được điều đó sẽ kết nối chặt chẽ bảo mật host với image/SBOM, Docker/registry, Linux privileges, secrets, Kubernetes admission, runtime monitoring và incident response trong DEVSECOPS_CONTAINER_SECURITY.
