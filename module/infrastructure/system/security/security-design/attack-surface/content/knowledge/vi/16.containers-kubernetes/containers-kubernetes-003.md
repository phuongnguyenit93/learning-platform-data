# Container runtime

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích kiến trúc container runtime và mối quan hệ giữa OCI, CRI, container manager và kernel.
- Xác định ranh giới tin cậy giữa container, runtime, node, control plane và workload khác.
- Đánh giá mức cô lập dựa trên Linux namespaces, cgroups, user namespace, capabilities và cơ chế kernel.
- Nhận diện rủi ro từ privileged container, host namespace, hostPath, device, runtime socket và quyền quản trị node.
- Thiết kế workload theo least privilege với non-root, read-only filesystem, seccomp, AppArmor/SELinux và resource limits.
- Quản lý runtime, image, secret, plugin và cấu hình theo vòng đời an toàn.
- Áp dụng kiểm soát phù hợp trong Docker, containerd, CRI-O và Kubernetes.
- Giám sát hành vi runtime, điều tra dấu hiệu container escape và kiểm thử cấu hình trong phạm vi được phê duyệt.

## 1. Container runtime là gì?

**Container runtime** là thành phần tạo, khởi chạy, quản lý và dừng container trên một máy chủ. Runtime phối hợp với hệ điều hành để chuẩn bị filesystem, namespace, giới hạn tài nguyên, network và tiến trình của container.

Container không phải một máy ảo đầy đủ. Container thường chia sẻ kernel của host nhưng có các ranh giới cô lập do kernel và runtime thiết lập. Vì vậy, một lỗi trong kernel, runtime, cấu hình quyền hoặc mount có thể làm ảnh hưởng tới node và workload khác.

Các thành phần thường gặp:

- **Container image:** gói filesystem và metadata cần để tạo container.
- **Container manager/daemon:** quản lý image, network, volume và vòng đời container.
- **Low-level runtime:** tạo container theo cấu hình OCI và tương tác với kernel.
- **Kernel:** cung cấp namespaces, cgroups, filesystem, capabilities và các cơ chế cô lập.
- **Orchestrator:** lập lịch workload và yêu cầu runtime tạo hoặc xóa container.
- **Runtime interface:** giao thức để orchestrator giao tiếp với runtime.

Một số ví dụ:
- Docker Engine thường dùng containerd và một OCI runtime như runc.
- Kubernetes giao tiếp với runtime thông qua Container Runtime Interface (CRI).
- containerd và CRI-O có thể cung cấp CRI cho Kubernetes.
- runc và crun là các OCI runtime cấp thấp thường được dùng để tạo container.

Tên thành phần và kiến trúc có thể thay đổi theo phiên bản, nền tảng và cách triển khai. Khi kiểm kê, cần ghi nhận cấu hình thực tế trên node thay vì giả định mọi cluster dùng cùng một runtime.

## 2. Container runtime thuộc attack surface như thế nào?

Runtime nằm ở ranh giới giữa workload và host. Nó nhận image, cấu hình container, mount, credential và yêu cầu từ orchestrator, sau đó yêu cầu kernel tạo tiến trình và tài nguyên.

Những điểm có thể mở rộng attack surface:

- Runtime daemon và API socket.
- CRI endpoint mà kubelet sử dụng.
- OCI runtime binary và cấu hình.
- Kernel syscall và cơ chế cô lập.
- Container image và entrypoint.
- Host volume, device và filesystem mount.
- Quyền Linux capabilities và user mapping.
- Secret, service account token và runtime credential.
- Plugin, hook, network và storage driver.
- Control plane và node agent.
- Telemetry, log và công cụ debug có quyền cao.

Một container bị chiếm quyền có thể tìm cách truy cập tài nguyên host, lấy credential, tác động container khác hoặc duy trì hoạt động trên node nếu ranh giới được cấu hình yếu.

### 2.1. Sơ đồ ranh giới tin cậy

~~~mermaid
flowchart TD
    A[Image registry] --> B[Orchestrator / kubelet]
    B --> C[CRI endpoint]
    C --> D[Container manager]
    D --> E[OCI runtime]
    E --> F[Host kernel]
    F --> G[Container process]
    G --> H[Mounted volumes / devices]
    G --> I[Container network]
    F --> J[Host filesystem and node resources]
    D --> K[Runtime socket and plugins]
    B --> L[Node identity and secrets]
~~~

Sơ đồ thể hiện các thành phần chính. Một triển khai có thể có nhiều daemon, shim, proxy hoặc sandbox runtime. Cần ghi rõ thành phần nào có quyền root trên host và thành phần nào nhận input từ workload.

### 2.2. Câu hỏi lập bản đồ

- Runtime nào đang chạy trên node và phiên bản nào?
- Ai có thể truy cập Docker socket, containerd socket hoặc CRI endpoint?
- Container chạy bằng UID/GID nào trên host?
- Có bật user namespace hoặc rootless mode không?
- Container có dùng hostPID, hostNetwork, hostIPC hoặc privileged không?
- Những hostPath, volume và device nào được mount?
- Capabilities nào được cấp và syscall nào được phép?
- Seccomp, AppArmor hoặc SELinux có đang enforce không?
- Image đến từ registry nào và được xác minh ra sao?
- Runtime event, audit và node telemetry có được thu thập không?

## 3. Kiến trúc OCI, CRI và runtime

### 3.1. Open Container Initiative (OCI)

OCI định nghĩa các đặc tả phổ biến cho image format, runtime và distribution. OCI Runtime Specification mô tả cấu hình cần thiết để tạo và chạy container, bao gồm process, root filesystem, mount, namespace, capabilities và resource constraints.

OCI giúp các công cụ tương thích với nhau, nhưng một cấu hình OCI hợp lệ không mặc nhiên an toàn. Quyền và giới hạn được khai báo trong cấu hình vẫn cần được review.

### 3.2. Container Runtime Interface (CRI)

CRI là giao diện giữa Kubernetes kubelet và container runtime. Kubelet gửi yêu cầu tạo, khởi động, dừng và quản lý container/pod sandbox tới runtime hỗ trợ CRI.

CRI là một ranh giới đặc quyền quan trọng. Người có quyền gọi CRI endpoint có thể có khả năng điều khiển workload trên node hoặc tạo container với cấu hình nguy hiểm, tùy quyền và cấu hình runtime.

### 3.3. High-level và low-level runtime

| Thành phần | Vai trò |
|---|---|
| Docker Engine | API và quản lý vòng đời container theo hệ sinh thái Docker |
| containerd | Quản lý image, snapshot, task và runtime integration |
| CRI-O | Runtime triển khai CRI tập trung cho Kubernetes |
| runc | OCI runtime cấp thấp, tạo container theo cấu hình OCI |
| crun | OCI runtime cấp thấp khác, có thể dùng thay runc |
| kubelet | Node agent yêu cầu runtime thực hiện workload |
| Runtime shim | Giữ task/container hoạt động và kết nối runtime manager với tiến trình |

Không nên đánh đồng Docker CLI, Docker daemon, containerd và runc. Mỗi thành phần có quyền, API, phiên bản và ranh giới tấn công riêng.

### 3.4. Runtime socket

Unix socket thường được dùng để quản lý runtime cục bộ. Quyền đọc/ghi socket có thể tương đương quyền điều khiển container, thậm chí quyền cao trên host.

Không mount socket runtime vào container ứng dụng. Chỉ cấp quyền truy cập cho service account hoặc nhóm quản trị thực sự cần thiết; kiểm soát owner, group, mode và audit.

## 4. Container chia sẻ kernel với host

Container cô lập tiến trình và tài nguyên bằng các cơ chế của kernel, nhưng không mang kernel riêng như VM.

Điều này có nghĩa:
- Kernel host là một phần của trusted computing base.
- Lỗ hổng kernel có thể phá vỡ ranh giới container.
- Container có quyền cao hoặc syscall rộng có thể tăng tác động của lỗi kernel.
- Cập nhật kernel và reboot node là một phần của quản lý bảo mật container.
- Multi-tenant workload có yêu cầu cô lập cao có thể cần sandbox runtime hoặc VM boundary.

### 4.1. Container và virtual machine

| Đặc điểm | Container | Virtual machine |
|---|---|---|
| Kernel | Thường chia sẻ kernel host | Có kernel guest riêng |
| Khởi động | Thường nhanh | Thường chậm hơn |
| Cô lập | Dựa nhiều vào kernel và runtime | Có hypervisor boundary |
| Tài nguyên | Nhẹ, chia sẻ kernel | Có overhead guest OS |
| Rủi ro chính | Kernel/runtime/configuration escape | Hypervisor, guest và cấu hình VM |
| Phù hợp | Workload đóng gói, mật độ cao | Boundary mạnh hơn hoặc OS riêng |

VM không tự động an toàn; hypervisor, guest OS và network vẫn cần bảo vệ. Container cũng có thể được dùng an toàn khi cấu hình đúng và threat model phù hợp.

### 4.2. Threat model

Đánh giá xem attacker có thể:
- Chỉ điều khiển input ứng dụng.
- Thực thi code trong container.
- Có quyền root bên trong container.
- Truy cập socket hoặc host mount.
- Điều khiển image hoặc registry.
- Truy cập node agent hoặc control plane.
- Tác động workload cùng node.

Mức quyền ban đầu và ranh giới bị vượt qua quyết định tác động thực tế.

## 5. Linux namespaces

Namespaces tạo các góc nhìn cô lập cho nhóm tiến trình. Container runtime thường tạo một hoặc nhiều namespace để tiến trình trong container thấy tài nguyên riêng.

| Namespace | Phạm vi cô lập |
|---|---|
| PID | Process ID và cây tiến trình |
| Mount | Mount point và góc nhìn filesystem |
| Network | Network interface, route, port và network stack |
| IPC | System V IPC và POSIX message queue |
| UTS | Hostname và domain name |
| User | UID/GID mapping và quyền user namespace |
| Cgroup | Góc nhìn cgroup hierarchy |

### 5.1. PID namespace

PID namespace giúp tiến trình trong container có process ID riêng. Nếu dùng hostPID, workload có thể nhìn thấy tiến trình host và làm tăng nguy cơ quan sát hoặc tác động tới tiến trình khác.

Chỉ bật hostPID khi có nhu cầu node agent rõ ràng và policy kiểm soát.

### 5.2. Mount namespace

Mount namespace tạo góc nhìn mount riêng. Tuy vậy, mount hostPath hoặc bind mount từ host có thể đưa tài nguyên nhạy cảm vào container.

Cần review từng mount, source path, read/write mode và propagation. Mount namespace không biến hostPath thành vùng an toàn.

### 5.3. Network namespace

Network namespace tách network stack. hostNetwork làm container dùng network namespace của host, có thể khiến port, interface và traffic host lộ hoặc bị tác động.

### 5.4. User namespace

User namespace ánh xạ UID/GID bên trong container sang UID/GID khác trên host. Đây là một lớp giảm tác động của root trong container khi được cấu hình đúng.

Không phải runtime hoặc workload nào cũng hỗ trợ cùng cách mapping. Cần kiểm tra cấu hình thực tế và tương thích volume, filesystem, device.

## 6. Cgroups và giới hạn tài nguyên

Control groups (cgroups) quản lý và giới hạn tài nguyên của tiến trình. Runtime có thể đặt quota và accounting cho CPU, memory, process count, I/O và các tài nguyên khác.

### 6.1. Memory limit

Giới hạn memory giúp ngăn workload tiêu thụ toàn bộ RAM của node. Cần đặt request/limit phù hợp và hiểu hành vi OOM kill. Giới hạn quá thấp có thể gây crash; không giới hạn có thể gây ảnh hưởng node.

### 6.2. CPU limit

CPU quota giúp điều tiết mức CPU mà workload có thể sử dụng. Cần quan sát throttling và latency để tránh đặt limit gây ảnh hưởng dịch vụ.

### 6.3. PID limit

Giới hạn số tiến trình giảm rủi ro fork bomb hoặc tạo quá nhiều thread/process. Đặt pids limit theo nhu cầu ứng dụng.

### 6.4. I/O và storage

Giới hạn I/O hoặc ephemeral storage khi nền tảng hỗ trợ. Theo dõi log, temporary file và writable layer để tránh đầy disk node.

### 6.5. Cgroups không phải security boundary hoàn chỉnh

Cgroups chủ yếu quản lý tài nguyên và accounting. Chúng không thay thế namespace, authorization, seccomp, LSM hoặc kernel patching.

## 7. UID/GID, root và user namespace

### 7.1. Root trong container

Tiến trình chạy UID 0 bên trong container thường được xem là root trong user namespace tương ứng. Nếu không có user namespace mapping hoặc cơ chế rootless phù hợp, UID 0 có thể ánh xạ trực tiếp tới root host.

Quyền thực tế còn phụ thuộc capabilities, seccomp, LSM, mount và kernel. Không nên kết luận container root luôn tương đương host root, cũng không nên giả định container root hoàn toàn vô hại.

### 7.2. Chạy non-root

Ưu tiên user không đặc quyền. Chỉ cấp quyền ghi vào thư mục ứng dụng thực sự cần. Đảm bảo file, directory và volume có owner/group phù hợp.

Ví dụ Dockerfile:

~~~dockerfile
FROM example-base:stable
WORKDIR /app
COPY --chown=10001:10001 ./app /app
USER 10001:10001
ENTRYPOINT ["/app/service"]
~~~

Image và tag trong ví dụ chỉ minh họa. Trong pipeline thật, cần dùng base image được phê duyệt và quản lý phiên bản hoặc digest.

### 7.3. User namespace remapping

User namespace remapping có thể ánh xạ UID 0 trong container sang UID không đặc quyền trên host. Điều này giảm quyền host trực tiếp nhưng cần đánh giá quyền trên volume, filesystem và tương thích ứng dụng.

### 7.4. Rootless container

Rootless mode chạy daemon hoặc container trong user namespace mà không cần daemon có quyền root trên host theo cách truyền thống. Nó giảm một số rủi ro của daemon đặc quyền nhưng có giới hạn về network, port, storage và device.

Rootless không thay thế authorization, resource limits, seccomp, LSM hoặc patching.

## 8. Linux capabilities

Linux capabilities chia một số quyền đặc biệt của root thành các quyền nhỏ hơn. Container runtime có thể cấp hoặc loại bỏ từng capability.

| Capability | Tác động khái quát |
|---|---|
| CAP_SYS_ADMIN | Quyền rất rộng liên quan nhiều thao tác hệ thống |
| CAP_NET_ADMIN | Thay đổi cấu hình network |
| CAP_SYS_PTRACE | Quan sát hoặc debug tiến trình theo điều kiện kernel |
| CAP_SYS_MODULE | Nạp hoặc gỡ kernel module |
| CAP_DAC_OVERRIDE | Bỏ qua một số kiểm tra quyền file |
| CAP_NET_RAW | Dùng raw/packet socket |
| CAP_SYS_CHROOT | Thay đổi root directory theo cơ chế chroot |

### 8.1. Drop capability mặc định

Ứng dụng thông thường nên loại bỏ capabilities không cần thiết và chỉ bổ sung từng capability có lý do rõ ràng. CAP_SYS_ADMIN đặc biệt rộng và thường là dấu hiệu cần review sâu.

### 8.2. Capability không thay thế user identity

Một tiến trình non-root vẫn có thể có capability mạnh. Ngược lại, tiến trình root bị giới hạn capabilities vẫn có quyền khác tùy môi trường. Cần đánh giá đồng thời UID/GID, capability set và các cơ chế khác.

### 8.3. Ví dụ Docker

~~~bash
docker run --rm --user 10001:10001 --cap-drop=ALL --security-opt=no-new-privileges --read-only --pids-limit=128 --memory=512m example-app@sha256:REPLACE_WITH_APPROVED_DIGEST
~~~

Ví dụ minh họa baseline hardening. Ứng dụng cần ghi dữ liệu phải được cấp writable volume riêng; resource limit và user cần được điều chỉnh theo workload. Không bỏ qua việc kiểm tra seccomp/LSM và network policy.

## 9. Seccomp và syscall filtering

Seccomp hạn chế các system call mà tiến trình được phép thực hiện. Runtime có thể áp dụng profile mặc định hoặc profile riêng.

### 9.1. Default profile

Profile mặc định của runtime thường chặn một số syscall nguy hiểm hoặc không cần thiết. Cần xác minh profile có thực sự được áp dụng cho container.

### 9.2. Custom profile

Nếu cần profile riêng:
- Bắt đầu từ nhu cầu syscall quan sát được trong môi trường test.
- Chỉ cho phép syscall cần thiết.
- Review syscall có tác động tới kernel, namespace, mount, keyring hoặc tracing.
- Kiểm thử ứng dụng và dependency.
- Version hóa profile và review thay đổi.
- Không dùng unconfined chỉ để giải quyết lỗi tương thích kéo dài.

### 9.3. Seccomp không thay thế patching

Seccomp giảm bề mặt syscall nhưng không loại bỏ lỗ hổng trong syscall được phép, kernel hoặc runtime. Kết hợp với kernel update, capabilities, LSM và least privilege.

## 10. AppArmor, SELinux và Linux Security Modules

Linux Security Modules (LSM) cung cấp cơ chế kiểm soát bổ sung như AppArmor và SELinux.

### 10.1. AppArmor

AppArmor áp dụng profile theo đường dẫn và hành vi được phép của tiến trình. Profile có thể giới hạn file, capability, network và thao tác cụ thể.

### 10.2. SELinux

SELinux sử dụng label và policy để kiểm soát tương tác giữa process, file và object. Cấu hình label không đúng hoặc chạy permissive có thể làm giảm hiệu quả bảo vệ.

### 10.3. Enforce và observe

Chế độ enforce từ chối thao tác vi phạm policy. Chế độ complain/permissive chủ yếu ghi nhận và không chặn tương ứng. Cần kiểm tra trạng thái thực tế thay vì chỉ thấy profile được khai báo.

### 10.4. Kết hợp cơ chế

Seccomp, AppArmor và SELinux bảo vệ các khía cạnh khác nhau. Có thể áp dụng đồng thời khi nền tảng hỗ trợ. Không xem một cơ chế là thay thế hoàn toàn cho cơ chế còn lại.

## 11. Privileged container và host namespace

Privileged container có thể nhận quyền và thiết bị rộng hơn đáng kể so với container thông thường. Tùy runtime, chế độ này có thể nới lỏng capabilities, device access và một số lớp cô lập.

Rủi ro tăng khi kết hợp:
- Chạy UID 0.
- hostPID, hostNetwork hoặc hostIPC.
- HostPath read/write.
- Mount root filesystem, /proc, /sys hoặc thư mục quản trị host.
- Truy cập runtime socket.
- Device host hoặc kernel interface.
- Seccomp/LSM bị tắt hoặc nới lỏng.

### 11.1. Khi nào cần privileged?

Một số node agent, storage driver hoặc network plugin có thể cần quyền đặc biệt. Khi đó:
- Ghi rõ lý do và owner.
- Giới hạn node, namespace và workload.
- Dùng image tin cậy và ký/xác minh image.
- Giảm capabilities và device access tới mức nhỏ nhất có thể.
- Tách workload khỏi tenant không tin cậy.
- Giám sát hành vi và thay đổi.
- Đặt lịch review và kế hoạch loại bỏ quyền đặc biệt.

### 11.2. Host namespace

hostPID, hostNetwork và hostIPC làm giảm mức cô lập của workload với node. Chỉ bật khi kiến trúc yêu cầu và có kiểm soát bù trừ.

### 11.3. Tránh privileged để sửa lỗi nhanh

Nếu ứng dụng lỗi do thiếu quyền file hoặc network, xác định quyền cụ thể cần thiết và cấp đúng phạm vi. Không dùng privileged làm giải pháp mặc định.

## 12. HostPath, volume mount và thiết bị

Mount từ host có thể đưa tài nguyên nhạy cảm vào container.

Các vị trí cần review:
- /var/run/docker.sock hoặc socket runtime khác.
- Thư mục kubelet, kubeconfig hoặc credential node.
- /etc, /root, /home hoặc thư mục cấu hình host.
- /proc, /sys, /dev.
- Thư mục log và dữ liệu ứng dụng khác.
- Device block, character hoặc GPU.

### 12.1. Read-only mount

Nếu chỉ cần đọc, dùng read-only mount. Tuy vậy, read-only không loại bỏ rủi ro đọc secret hoặc dữ liệu nhạy cảm.

### 12.2. Writable mount

Giới hạn writable mount vào thư mục riêng. Không mount host root hoặc thư mục hệ thống với quyền ghi cho workload không tin cậy.

### 12.3. Mount propagation

Mount propagation có thể làm thay đổi cách mount được chia sẻ giữa host và container. Chỉ dùng chế độ cần thiết và review tác động trên host.

### 12.4. Device access

Không cấp toàn bộ thiết bị host khi chỉ cần một device cụ thể. Kiểm tra device cgroup policy, quyền node và driver.

### 12.5. Temporary filesystem

Dùng tmpfs hoặc ephemeral volume cho dữ liệu tạm nếu phù hợp. Giới hạn kích thước và quyền; không giả định dữ liệu trong memory không thể bị truy cập bởi process có quyền cao.

## 13. Runtime socket và API quản trị

Runtime socket là đường điều khiển container và có thể trở thành đường leo thang quyền trên host.

### 13.1. Docker socket

Quyền truy cập Docker daemon thường có tác động rất lớn vì daemon có thể tạo container, mount filesystem host và điều khiển workload. Không mount Docker socket vào container ứng dụng chỉ để tiện triển khai hoặc debug.

### 13.2. containerd và CRI socket

Bảo vệ socket containerd, CRI-O và kubelet theo quyền hệ điều hành. Chỉ kubelet hoặc công cụ quản trị được phê duyệt nên truy cập endpoint tương ứng.

### 13.3. TCP API

Nếu runtime API được expose qua TCP, phải có authentication, authorization và transport protection phù hợp. Không mở API quản trị không xác thực ra mạng.

### 13.4. Quyền filesystem

Kiểm tra owner, group, mode và process có thể truy cập socket. Thành viên nhóm quản trị container cần được xem là principal có quyền cao.

## 14. Filesystem, root filesystem và writable layer

Container image thường cung cấp root filesystem ban đầu. Runtime có thể tạo writable layer hoặc mount volume để lưu thay đổi.

### 14.1. Read-only root filesystem

Nếu ứng dụng không cần thay đổi root filesystem, đặt root filesystem read-only. Cấp tmpfs hoặc volume riêng cho các thư mục cần ghi.

### 14.2. Writable layer

Writable layer có thể chứa file tạm, cache hoặc dữ liệu nhạy cảm. Cần giới hạn dung lượng, cleanup và tránh dựa vào writable layer làm nơi lưu dữ liệu lâu dài.

### 14.3. File permission

Đặt owner và permission phù hợp cho binary, config và data directory. Tránh binary hoặc script có quyền ghi cho user không tin cậy nếu chúng được thực thi bởi tiến trình có quyền cao.

### 14.4. Mount flags

Tùy filesystem và runtime, cân nhắc nosuid, nodev và noexec cho volume tạm hoặc dữ liệu không cần thực thi. Kiểm thử tương thích ứng dụng và hiểu rõ giới hạn của từng flag.

## 15. Container image và supply chain

Runtime chạy những gì image cung cấp. Image không tin cậy hoặc bị thay đổi có thể đưa mã độc, credential hoặc cấu hình yếu vào workload.

### 15.1. Nguồn image

- Chỉ dùng registry được phê duyệt.
- Xác minh publisher và quy trình build.
- Ưu tiên image chính thức hoặc image nội bộ đã kiểm soát.
- Hạn chế image từ tài khoản cá nhân hoặc nguồn không xác định.

### 15.2. Tag và digest

Tag có thể thay đổi để trỏ tới image khác. Với workload nhạy cảm, pin image bằng digest và quản lý việc nâng cấp qua pipeline.

### 15.3. Image scanning

Quét package, OS dependency, thư viện ứng dụng và cấu hình. Xem xét khả năng khai thác, phiên bản fix và đường sử dụng thực tế; không chỉ đếm số CVE.

### 15.4. Image signing và provenance

Xác minh chữ ký, provenance hoặc attestation theo policy. Bảo vệ signing key và pipeline tạo artifact. Không tin chỉ vì image nằm trong registry nội bộ.

### 15.5. Minimal image

Giảm package, shell, compiler và công cụ debug không cần thiết. Image nhỏ hơn có thể giảm attack surface, nhưng vẫn cần runtime hardening và cập nhật.

### 15.6. Secret trong image

Không đưa password, token, private key hoặc file cấu hình bí mật vào Dockerfile, build argument hay image layer. Xóa file ở layer sau không nhất thiết xóa nội dung khỏi layer trước.

## 16. Secret và credential trong runtime

Container có thể nhận secret qua environment variable, file mount, secret manager hoặc workload identity.

Rủi ro:
- Secret nằm trong image hoặc build log.
- Environment variable xuất hiện trong inspect, dump hoặc diagnostic output.
- File secret được mount quá rộng.
- Nhiều container dùng chung một credential.
- Service account token được mount tự động dù workload không cần gọi API.
- Secret không được rotation sau khi workload hoặc node bị xâm phạm.

Biện pháp:
- Dùng secret manager hoặc cơ chế orchestration được phê duyệt.
- Cấp credential ngắn hạn hoặc workload identity khi phù hợp.
- Chỉ mount secret vào container cần dùng.
- Hạn chế quyền đọc file secret và log.
- Tắt service account token mount nếu workload không cần Kubernetes API.
- Rotation và thu hồi credential theo vòng đời.
- Không ghi secret trong runtime event hoặc crash report.

## 17. Network và runtime isolation

Network namespace cung cấp network stack riêng nhưng không thay thế network policy và authorization.

Cần kiểm tra:
- Container có dùng hostNetwork không?
- Port nào được publish ra host?
- Có service nào lắng nghe trên mọi interface không?
- Network policy có giới hạn east-west traffic không?
- DNS và egress có bị giới hạn theo nhu cầu không?
- Runtime bridge hoặc CNI plugin có được cập nhật không?
- Có quyền NET_ADMIN hoặc NET_RAW không?
- Host firewall có kiểm soát đường vào node không?

### 17.1. Egress control

Giới hạn outbound traffic có thể giảm khả năng tải công cụ, gửi dữ liệu ra ngoài hoặc truy cập metadata service khi workload bị xâm nhập. Thiết kế policy theo dependency thực tế và tránh chặn các luồng cần thiết.

### 17.2. Host network

Workload dùng hostNetwork có thể bỏ qua một số ranh giới network namespace. Cần review port conflict, binding và traffic visibility.

### 17.3. DNS và service discovery

DNS có thể tiết lộ tên service và hỗ trợ lateral movement. Giới hạn quyền truy cập service theo namespace, identity và network policy.

## 18. Runtime trong Kubernetes

Kubernetes dùng kubelet để giao tiếp với container runtime qua CRI. Runtime tạo container trong Pod sandbox theo cấu hình Pod và node.

Các đối tượng liên quan:
- Pod và container spec.
- Kubelet và CRI endpoint.
- containerd hoặc CRI-O.
- OCI runtime như runc.
- RuntimeClass và sandbox runtime.
- Pod Security Standards và admission policy.
- ServiceAccount, volume và securityContext.

### 18.1. securityContext

Các thuộc tính thường cần review:
- runAsNonRoot và runAsUser.
- runAsGroup và fsGroup.
- allowPrivilegeEscalation.
- readOnlyRootFilesystem.
- capabilities.
- seccompProfile.
- seLinuxOptions hoặc AppArmor profile theo nền tảng.
- privileged.
- host namespace và hostPath.

### 18.2. Ví dụ Pod hardening

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-example
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.test/app@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
~~~

Đây là ví dụ minh họa. Cần điều chỉnh image, UID, volume và resource theo ứng dụng. Một số trường có thể yêu cầu phiên bản Kubernetes hoặc runtime hỗ trợ tương ứng.

### 18.3. Pod Security Standards

Kubernetes Pod Security Standards cung cấp các mức policy như Privileged, Baseline và Restricted. Admission enforcement giúp ngăn workload vi phạm policy được tạo trong namespace.

Cần xác định namespace nào áp dụng mức nào, có exemption nào và exemption có owner/thời hạn không.

### 18.4. RuntimeClass và sandbox runtime

RuntimeClass có thể chọn runtime handler khác nhau. Các lựa chọn như gVisor hoặc Kata Containers có thể tăng mức cô lập cho workload không tin cậy hoặc multi-tenant tùy kiến trúc.

Sandbox runtime có chi phí và giới hạn tương thích. Cần đánh giá kernel boundary, device support, network, storage và vận hành trước khi áp dụng.

### 18.5. Kubelet và node credential

Kubelet có quyền cao trên node và có credential tới control plane. Bảo vệ kubelet endpoint, certificate, config, read-only port và node filesystem. Không mount kubelet credential hoặc config vào workload thông thường.

## 19. Runtime configuration và daemon hardening

Rà soát cấu hình daemon và runtime:

- Phiên bản được hỗ trợ và cập nhật bản vá.
- Unix socket và quyền truy cập.
- TCP listener và authentication.
- Default seccomp profile.
- User namespace hoặc rootless mode.
- Default capabilities và device policy.
- Logging và event retention.
- Registry allowlist và image verification.
- Snapshotter/storage driver.
- Plugin và runtime hook.
- Network và volume driver.
- Cgroup version và resource controls.

### 19.1. Runtime hook và plugin

OCI hook hoặc plugin có thể chạy code trong ngữ cảnh đặc quyền hoặc tác động tới vòng đời container. Chỉ cài thành phần từ nguồn tin cậy, review cấu hình và theo dõi thay đổi.

### 19.2. Debug mode

Debug endpoint, daemon API, profiling và verbose log có thể tiết lộ thông tin hoặc mở thêm cổng quản trị. Chỉ bật trong thời gian cần thiết, giới hạn truy cập và tắt sau khi hoàn tất.

### 19.3. Node patching

Cập nhật runtime, shim, kernel, CNI, CSI và package liên quan. Theo dõi advisory bảo mật và kiểm thử compatibility trước rollout. Có kế hoạch thay node hoặc reboot khi bản vá kernel yêu cầu.

## 20. Container escape và đường tấn công

**Container escape** là tình huống tiến trình hoặc attacker trong container vượt ranh giới cô lập để tác động tài nguyên host hoặc môi trường ngoài container.

Đường tấn công có thể kết hợp:
- Lỗ hổng kernel hoặc runtime.
- Privileged container.
- Capability nguy hiểm.
- HostPath hoặc runtime socket.
- Namespace dùng chung với host.
- Device hoặc mount không an toàn.
- Seccomp/LSM bị tắt.
- Credential node hoặc cloud bị lộ.
- Runtime daemon API có quyền quá rộng.

### 20.1. Không có một dấu hiệu đơn lẻ

Một container chạy root không tự động chứng minh có escape. Một hostPath mount cũng không tự động chứng minh attacker đã truy cập host. Cần xem kết hợp quyền, mount, capability, process behavior và bằng chứng thực tế.

### 20.2. Attack path review

Lập đường đi từ input hoặc workload compromise tới tài nguyên có giá trị:
1. Entry point: image, app, API, registry hoặc control plane.
2. Initial execution: tiến trình trong container.
3. Privilege: UID, capability, syscall và LSM.
4. Boundary crossing: mount, socket, kernel hoặc namespace.
5. Target: host credential, node, container khác hoặc control plane.
6. Impact: đọc, sửa, xóa, persistence hoặc lateral movement.

### 20.3. Giảm blast radius

- Tách workload theo độ tin cậy và tenant.
- Hạn chế node pool cho workload đặc quyền.
- Không chạy workload không tin cậy chung node với control-plane component.
- Dùng sandbox runtime khi threat model yêu cầu.
- Hạn chế host mount, device và credential.
- Giới hạn egress và service account.
- Áp dụng resource limits và runtime monitoring.

## 21. Runtime observability và phát hiện hành vi bất thường

Cần kết hợp log runtime, audit host, orchestrator event và telemetry tiến trình.

### 21.1. Sự kiện cần thu thập

- Container create/start/stop/exec.
- Image digest, registry và signature result.
- UID/GID và capability set.
- Namespace, mount và security profile.
- Privileged flag và host namespace.
- Runtime socket access.
- HostPath và device mount.
- Process execution và syscall anomaly.
- File integrity và thay đổi cấu hình.
- Network connection và DNS.
- OOM, resource exhaustion và restart loop.
- Admission decision và policy exception.

### 21.2. Tín hiệu đáng chú ý

- Container mới chạy privileged ngoài baseline.
- Process trong container truy cập đường dẫn host không cần thiết.
- Workload mở shell hoặc công cụ quản trị không thuộc image baseline.
- Container cố truy cập runtime socket.
- Thay đổi capability, seccomp hoặc LSM profile.
- Image digest thay đổi ngoài deployment pipeline.
- Kết nối outbound tới đích chưa biết.
- Container đọc service account token hoặc metadata credential ngoài nhu cầu.
- Nhiều lần restart, OOM hoặc tạo process bất thường.

### 21.3. eBPF và runtime security agent

eBPF-based sensor hoặc agent có thể quan sát process, syscall, file và network event. Cần kiểm tra quyền agent, overhead, coverage kernel, dữ liệu thu thập và cách bảo vệ telemetry.

Không cài agent có quyền cao từ nguồn không tin cậy hoặc để telemetry chứa secret không được bảo vệ.

## 22. Logging và bảo vệ bằng chứng

Log runtime có thể chứa command line, environment, path, image name, user identity và thông tin nhạy cảm.

Nguyên tắc:
- Dùng log có cấu trúc và correlation ID.
- Mask token, password, private key và URL có chữ ký.
- Giới hạn quyền đọc log và audit record.
- Đồng bộ thời gian node.
- Giữ log đủ lâu theo policy và yêu cầu điều tra.
- Bảo vệ log khỏi sửa/xóa bởi workload bị xâm nhập.
- Phân biệt event của runtime, kubelet, kernel và ứng dụng.

Không bật debug logging vô thời hạn. Khi cần điều tra, thu thập có kiểm soát và tắt sau khi hoàn tất.

## 23. Ứng phó sự cố container runtime

Khi nghi ngờ container escape, runtime compromise hoặc node bị xâm nhập:

### Bước 1: Xác nhận phạm vi

Ghi cluster, node, namespace, Pod/container ID, image digest, runtime version, thời điểm và alert liên quan.

### Bước 2: Bảo toàn bằng chứng

Thu thập runtime event, kubelet log, kernel audit, process/network telemetry, image metadata và node configuration. Hạn chế thay đổi hoặc xóa workload trước khi xác định yêu cầu bảo toàn.

### Bước 3: Containment

Theo incident commander:
- Cô lập node khỏi traffic hoặc scheduling khi phù hợp.
- Ngăn workload mới được lập lịch lên node bị nghi ngờ.
- Thu hồi credential hoặc token có khả năng bị lộ.
- Hạn chế egress và quyền truy cập control plane.
- Cô lập workload liên quan.
- Không xóa image, container hoặc log nếu cần bảo toàn bằng chứng.

### Bước 4: Đánh giá tác động

Xác định attacker có thể truy cập host filesystem, runtime socket, node credential, secret, workload khác hoặc control plane không. Kiểm tra dấu hiệu persistence và lateral movement.

### Bước 5: Khắc phục

- Vá kernel, runtime và package liên quan.
- Sửa privileged, capabilities, mount và security profile.
- Xoay credential và key bị ảnh hưởng.
- Thay node từ image nền sạch khi cần.
- Xác minh image registry và pipeline.
- Thêm policy ngăn tái diễn.

### Bước 6: Phục hồi và theo dõi

Chỉ đưa node trở lại sau khi xác minh trạng thái tin cậy. Theo dõi runtime event, image digest, credential use và network behavior sau phục hồi.

### Bước 7: Rút kinh nghiệm

Cập nhật inventory, threat model, baseline, exception owner, patch process và kiểm thử hồi quy.

## 24. Quy trình kiểm thử container runtime có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi cluster/node, runtime, namespace, workload, tài khoản test, quyền được phép và điều kiện dừng. Không kiểm thử escape hoặc privilege escalation trên node production.

### Bước 2: Thu thập cấu hình

Ghi runtime/version, CRI endpoint, securityContext, namespace, cgroup, mount, capability, seccomp, LSM, image digest và node policy.

### Bước 3: Kiểm tra quyền quản trị

Xác định principal nào có thể truy cập runtime socket, CRI endpoint, kubelet và node filesystem. Dùng quyền read-only để kiểm tra ACL/config khi có thể.

### Bước 4: Kiểm tra container baseline

Xác nhận workload chạy non-root nếu phù hợp, không privileged, không dùng host namespace, drop capability không cần thiết, không có quyền escalation và root filesystem read-only nếu ứng dụng hỗ trợ.

### Bước 5: Kiểm tra mount và device

Review từng hostPath, volume và device. Xác nhận mount chỉ đọc khi có thể, source path được phê duyệt và không expose socket/credential host.

### Bước 6: Kiểm tra runtime profile

Xác nhận seccomp, AppArmor/SELinux đang enforce và profile phù hợp. Không chuyển sang unconfined để làm bài kiểm tra.

### Bước 7: Kiểm tra resource limit

Xác minh CPU, memory, PID và ephemeral storage limit. Dùng workload fixture có tải nhỏ, không tạo resource exhaustion.

### Bước 8: Kiểm tra image và provenance

Xác minh registry, digest, signature, scan result, base image và secret trong layer. Không pull hoặc chạy image không rõ nguồn trên node nhạy cảm.

### Bước 9: Kiểm tra telemetry

Xác nhận event create/exec, image, process, mount và policy violation được ghi. Kiểm tra cảnh báo với fixture vô hại.

### Bước 10: Ghi bằng chứng và hồi quy

Ghi node, Pod, image digest, runtime version, policy và kết quả. Che token, environment secret và credential. Sau khắc phục, xác minh workload hợp lệ vẫn chạy.

## 25. Ví dụ lệnh kiểm tra read-only

Các lệnh sau minh họa việc xem thông tin runtime và workload trong môi trường được phê duyệt. Output có thể chứa hostname, path, image hoặc biến môi trường; cần che dữ liệu nhạy cảm trước khi lưu báo cáo.

Xem thông tin Docker Engine:

~~~bash
docker info
~~~

Liệt kê container đang chạy:

~~~bash
docker ps --no-trunc
~~~

Xem cấu hình bảo mật của một container fixture:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' test-container
~~~

Xem thông tin CRI:

~~~bash
crictl info
~~~

Liệt kê Pod trong namespace được phép kiểm tra:

~~~bash
kubectl get pods -n test-namespace -o wide
~~~

Xem security context của Pod test:

~~~bash
kubectl get pod test-pod -n test-namespace -o yaml
~~~

Các lệnh trên chủ yếu đọc trạng thái. Quyền cần thiết tùy môi trường; không truy cập socket hoặc namespace ngoài phạm vi. docker inspect hoặc YAML Pod có thể tiết lộ cấu hình và environment, vì vậy cần kiểm soát output.

## 26. Ví dụ thực tế: hardening một API worker trong Kubernetes

Một nhóm chạy API worker trong Kubernetes. Worker đọc message từ queue, xử lý file và ghi kết quả vào object storage. Worker không cần quản trị node hoặc gọi Kubernetes API.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định image, registry, Pod, node, containerd, volume, service account và storage credential.
2. **Identity:** chạy non-root với UID riêng; tắt service account token automount nếu worker không cần gọi Kubernetes API.
3. **Filesystem:** dùng read-only root filesystem; cấp writable volume riêng cho thư mục tạm.
4. **Capabilities:** drop ALL và chỉ bổ sung capability nếu có yêu cầu được chứng minh.
5. **Syscall:** áp dụng seccomp RuntimeDefault và LSM profile theo node.
6. **Privilege:** allowPrivilegeEscalation false; không dùng privileged, hostPID hoặc hostNetwork.
7. **Mount:** không mount runtime socket, kubelet directory hoặc host filesystem.
8. **Resources:** đặt CPU, memory, PID và ephemeral storage limit theo tải đã đo.
9. **Network:** chỉ cho phép queue, storage endpoint, DNS và dịch vụ cần thiết.
10. **Image:** pin digest, xác minh provenance và scan dependency; không chứa secret trong layer.
11. **Monitoring:** ghi image digest, process event, restart, egress và policy violation.
12. **Kiểm thử:** chạy test workload với file fixture, xác nhận quyền storage đúng và Pod không cần đặc quyền node.

Kết quả mong muốn là worker chỉ có quyền đọc queue, xử lý dữ liệu và ghi kết quả cần thiết. Một lỗi ứng dụng không dễ biến thành quyền quản trị node hoặc truy cập workload khác.

## 27. Mẫu inventory cho container runtime

Ví dụ metadata minh họa:

~~~yaml
runtime_asset_id: K8S-NODEPOOL-APP-01
environment: production
orchestrator: kubernetes
runtime:
  manager: containerd
  oci_runtime: runc
  cri_enabled: true
  version: approved-version
node:
  owner: platform-engineering
  pool: application-workers
  kernel_patch_baseline: current
security:
  user_namespace: enabled_if_supported
  rootless: evaluated
  default_seccomp: enforced
  lsm: apparmor_or_selinux_enforced
  privileged_workloads: exception_only
  host_namespaces: restricted
  runtime_socket_mounts: prohibited
  hostpath_mounts: allowlisted
workload_baseline:
  run_as_non_root: true
  allow_privilege_escalation: false
  read_only_root_filesystem: required_where_supported
  capabilities_drop_all: true
  resource_limits: required
supply_chain:
  approved_registries: enforced
  image_digest_pinning: required
  signature_verification: required
  vulnerability_scanning: enabled
monitoring:
  runtime_events: enabled
  process_telemetry: enabled
  node_audit: enabled
review:
  owner: platform-engineering
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thực tế cần phản ánh runtime, kernel, policy, exception và workload đã được xác minh.

## 28. Những sai lầm thường gặp

**Coi container như VM:** container thường chia sẻ kernel host; cần quản lý kernel và runtime như thành phần quan trọng.

**Cho rằng root trong container luôn an toàn:** UID mapping, capabilities, mount và kernel quyết định quyền thực tế.

**Dùng privileged để sửa lỗi:** chế độ này mở rộng quyền và có thể làm suy yếu nhiều lớp cô lập.

**Mount Docker hoặc containerd socket vào ứng dụng:** socket có thể trao quyền điều khiển runtime và host.

**Dùng hostPath rộng:** có thể lộ credential, kubelet config, log hoặc filesystem host.

**Không giới hạn capability:** capability dư thừa làm tăng khả năng tác động tới kernel và network.

**Tắt seccomp hoặc LSM để tương thích:** cần xác định syscall hoặc thao tác cụ thể và điều chỉnh profile có kiểm soát.

**Không đặt resource limit:** workload lỗi có thể làm cạn CPU, memory, PID hoặc disk của node.

**Tin image trong registry nội bộ:** image vẫn có thể bị thay đổi, lỗi thời hoặc chứa secret.

**Dùng tag mutable cho workload nhạy cảm:** tag có thể trỏ tới nội dung khác; cần digest và quy trình xác minh.

**Đưa secret vào image hoặc build argument:** secret có thể còn trong layer hoặc build metadata.

**Không bảo vệ CRI/kubelet endpoint:** principal truy cập có thể điều khiển workload trên node.

**Không giám sát runtime event:** thay đổi image, mount hoặc process bất thường có thể không được phát hiện.

**Giả định sandbox runtime giải quyết mọi vấn đề:** vẫn cần policy, patching, identity, network và resource controls.

## 29. Checklist rà soát container runtime

- [ ] Đã kiểm kê runtime manager, OCI runtime, CRI endpoint và phiên bản.
- [ ] Runtime, shim, kernel, CNI và package được cập nhật theo policy.
- [ ] Docker/containerd/CRI socket chỉ principal được phép truy cập.
- [ ] TCP management API không bị expose không xác thực.
- [ ] Container chạy non-root khi ứng dụng hỗ trợ.
- [ ] User namespace hoặc rootless mode được đánh giá và bật phù hợp.
- [ ] Capabilities được drop và chỉ cấp lại theo nhu cầu.
- [ ] Privileged container là exception có owner và review.
- [ ] hostPID, hostNetwork và hostIPC bị hạn chế.
- [ ] HostPath, device và mount propagation được allowlist.
- [ ] Không mount runtime socket hoặc kubelet credential vào workload thường.
- [ ] Root filesystem read-only khi phù hợp.
- [ ] Seccomp profile được áp dụng và không unconfined ngoài exception.
- [ ] AppArmor/SELinux đang enforce theo policy.
- [ ] allowPrivilegeEscalation bị tắt khi không cần.
- [ ] CPU, memory, PID và ephemeral storage có giới hạn.
- [ ] Image đến từ registry được phê duyệt và pin bằng digest.
- [ ] Signature/provenance và vulnerability scan được kiểm tra.
- [ ] Secret không nằm trong image layer hoặc log.
- [ ] Service account token chỉ mount khi cần.
- [ ] Network egress và east-west traffic được giới hạn.
- [ ] Kubernetes Pod Security Standards/admission policy được áp dụng.
- [ ] RuntimeClass/sandbox được đánh giá cho workload không tin cậy.
- [ ] Runtime event, node audit và process telemetry được thu thập.
- [ ] Có cảnh báo cho privileged, socket access, host mount và image drift.
- [ ] Có quy trình ứng phó khi nghi ngờ container escape.
- [ ] Có owner, evidence, exception expiry và lịch review.

## 30. Kết luận

Container runtime là lớp thực thi nối image và workload với kernel của node. Attack surface gồm runtime daemon, CRI/OCI interface, kernel, namespace, cgroups, capabilities, syscall, LSM, mount, device, secret và các thành phần quản trị. Container không tạo một kernel boundary riêng như VM, vì vậy cấu hình quyền và bảo vệ host có ảnh hưởng trực tiếp tới mức cô lập.

Thiết kế an toàn cần chạy workload với quyền tối thiểu, non-root, capabilities nhỏ, seccomp/LSM được enforce, filesystem và mount giới hạn, resource limit rõ ràng và runtime socket được bảo vệ. Kết hợp image provenance, secret management, network policy, node patching và runtime telemetry giúp giảm khả năng container compromise trở thành sự cố trên host hoặc toàn cluster.

## Thuật ngữ cần nhớ

- **Container runtime:** thành phần tạo và quản lý vòng đời container.
- **OCI:** Open Container Initiative, bộ đặc tả image và runtime container.
- **CRI:** Container Runtime Interface, giao diện giữa kubelet và runtime.
- **containerd:** container manager quản lý image và task.
- **runc:** OCI runtime cấp thấp tạo container.
- **Namespace:** cơ chế cô lập góc nhìn tài nguyên của tiến trình.
- **Cgroups:** cơ chế quản lý và giới hạn tài nguyên tiến trình.
- **User namespace:** cơ chế ánh xạ UID/GID và quyền user.
- **Linux capabilities:** tập quyền đặc biệt được tách khỏi quyền root tổng thể.
- **Seccomp:** cơ chế lọc system call.
- **LSM:** Linux Security Modules, framework kiểm soát truy cập như AppArmor và SELinux.
- **Rootless container:** container/daemon chạy trong ngữ cảnh user không đặc quyền.
- **Privileged container:** container được cấp quyền hoặc thiết bị rộng hơn thông thường.
- **HostPath:** volume mount một đường dẫn trên node vào container.
- **Container escape:** vượt ranh giới cô lập để tác động host hoặc môi trường bên ngoài.
- **RuntimeClass:** cấu hình Kubernetes chọn runtime handler cho Pod.
- **Image digest:** định danh nội dung image bất biến theo digest.
- **Runtime telemetry:** dữ liệu sự kiện và hành vi của container/runtime dùng cho giám sát.

