# Mô hình đe dọa khi container dùng chung kernel với host

Trong chương **Bảo mật runtime và giảm quyền của container**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một điểm nền tảng của container Linux là các container thông thường dùng chung kernel với host. Mỗi container có thể có filesystem, process view, network stack và giới hạn tài nguyên riêng, nhưng system call của tiến trình vẫn được xử lý bởi kernel đang chạy trên máy chủ.

Mô hình này giúp container khởi động nhanh và dùng tài nguyên hiệu quả, đồng thời tạo ra một ranh giới bảo mật khác với máy ảo có kernel riêng. Nếu kernel có lỗ hổng có thể bị khai thác từ workload, hoặc runtime cấp quyền quá rộng, tác động có thể vượt khỏi một container và ảnh hưởng host hay container khác. Vì vậy, cần đánh giá cả kernel, runtime, cấu hình container, image, dữ liệu, network và quy trình vận hành.

## 1. Container dùng chung kernel có nghĩa là gì?

Container không phải một máy tính nhỏ có kernel độc lập. Với container Linux thông thường, tiến trình chạy trong container là tiến trình Linux trên host, nhưng được đặt trong các namespace và cgroup riêng, đồng thời bị giới hạn bởi các cơ chế bảo mật của kernel.

Các cơ chế chính gồm:

- **Namespaces:** tạo góc nhìn riêng về process ID, network, mount, hostname, IPC, user và một số tài nguyên kernel khác.
- **Cgroups:** nhóm tiến trình và kiểm soát/đo mức sử dụng tài nguyên như CPU, memory, PID và I/O.
- **Linux capabilities:** chia nhỏ một phần quyền đặc biệt vốn tập trung ở root thành các quyền có thể cấp hoặc loại bỏ riêng.
- **Seccomp:** lọc các system call mà tiến trình được phép thực hiện.
- **AppArmor hoặc SELinux:** áp dụng chính sách kiểm soát truy cập bắt buộc (MAC) cho tiến trình và tài nguyên.
- **Filesystem/mount restrictions:** giới hạn những đường dẫn và thiết bị mà container có thể nhìn thấy hoặc ghi.
- **User namespace:** ánh xạ UID/GID bên trong container sang UID/GID khác trên host.

Những lớp này phối hợp để giảm quyền và thu hẹp khả năng một tiến trình ảnh hưởng tới hệ thống. Chúng không biến container thành một kernel độc lập.

~~~mermaid
flowchart TD
    A[Container A: process, filesystem view, network namespace] --> K[Linux kernel dùng chung]
    B[Container B: process, filesystem view, network namespace] --> K
    H[Host services và host users] --> K
    K --> R[CPU, memory, devices, filesystem và NIC]
    A -. cgroups / capabilities / seccomp / LSM .-> K
    B -. cgroups / capabilities / seccomp / LSM .-> K
~~~

Một lỗi trong ứng dụng container thường có thể được giới hạn trong container nếu các ranh giới được cấu hình tốt. Nhưng lỗi trong kernel hoặc quyền truy cập host quá rộng có thể làm ranh giới đó suy yếu.

### Container và máy ảo

| Đặc điểm | Container Linux thông thường | Máy ảo |
| --- | --- | --- |
| Kernel | Dùng kernel của host Linux | Có kernel guest riêng |
| Cô lập | Namespace, cgroup, capabilities, seccomp, LSM và runtime | Hypervisor, phần cứng ảo và kernel guest |
| Khởi động | Thường nhanh, ít overhead hơn | Thường cần khởi động guest OS |
| Mật độ | Có thể chạy nhiều workload nhẹ trên cùng host | Thường có overhead bộ nhớ và OS riêng |
| Lỗ hổng kernel guest | Không có kernel guest riêng trong mô hình này | Có thể giới hạn trong VM nếu hypervisor và host vẫn an toàn |
| Tác động của lỗi kernel host | Có thể ảnh hưởng mọi container dùng kernel đó | Vẫn có thể ảnh hưởng hypervisor/host nếu lỗi ở lớp đó |

Máy ảo cũng không miễn nhiễm lỗ hổng. Hypervisor, thiết bị ảo, guest kernel và cấu hình chia sẻ tài nguyên đều có attack surface. Khác biệt quan trọng là VM tạo thêm ranh giới kernel/hypervisor, còn container Linux thông thường dựa nhiều hơn vào khả năng cô lập của cùng một kernel.

Trên Docker Desktop, Docker Engine Linux thường chạy bên trong một Linux VM trên macOS hoặc Windows. Container Linux chia sẻ kernel của VM đó, không trực tiếp chia sẻ kernel macOS hoặc Windows. Windows containers có các chế độ isolation riêng và có thể dùng kernel host hoặc Hyper-V isolation tùy cấu hình. Khi threat model, cần xác định đúng host kernel thực tế mà container sử dụng.

## 2. Xác định tài sản cần bảo vệ

Threat modeling bắt đầu bằng việc liệt kê tài sản có giá trị. Không chỉ dữ liệu trong container mới cần bảo vệ.

| Tài sản | Ví dụ | Hậu quả nếu bị xâm phạm |
| --- | --- | --- |
| Host kernel | Kernel code, module, kernel memory | Escape, chiếm quyền host, ảnh hưởng mọi workload |
| Runtime và daemon | Docker Engine, containerd, runc/crun, API socket | Tạo container đặc quyền, mount filesystem host, điều khiển workload |
| Host filesystem | /etc, /var, SSH keys, service configs | Đọc/sửa cấu hình, cài persistence, lấy credential |
| Secrets | DB password, API token, signing key | Truy cập dịch vụ, giả mạo danh tính, đánh cắp dữ liệu |
| Persistent data | Database volume, file upload, backup | Mất dữ liệu, sửa dữ liệu, ransomware |
| Network | Service endpoints, internal network, metadata endpoint | Di chuyển ngang, đánh cắp dữ liệu, truy cập dịch vụ nội bộ |
| Compute và storage | CPU, memory, PID, disk, I/O | Denial of service, ảnh hưởng availability |
| Image và build pipeline | Base image, registry, CI credentials | Đưa mã độc vào nhiều môi trường triển khai |
| Audit và telemetry | Logs, events, runtime metadata | Mất khả năng phát hiện và điều tra sự cố |

Cần xác định tài sản nào thuộc host, thuộc từng workload, thuộc control plane và thuộc hệ thống bên ngoài. Ví dụ, credential đọc Docker socket có thể nguy hiểm hơn quyền root bên trong một container không có quyền đặc biệt, vì socket có thể cho phép điều khiển daemon quản lý toàn host.

## 3. Xác định tác nhân và giả định tin cậy

Một mô hình đe dọa nên xem xét nhiều nguồn rủi ro:

- **Ứng dụng bị khai thác:** attacker điều khiển request hoặc file đầu vào để thực thi mã trong process của ứng dụng.
- **Workload độc hại:** người dùng có quyền chạy image không đáng tin cậy hoặc code do bên ngoài cung cấp.
- **Tenant khác:** một workload tìm cách truy cập dữ liệu, process hoặc tài nguyên của tenant khác.
- **Image hoặc dependency bị xâm phạm:** image có mã độc, package độc hại hoặc cấu hình nguy hiểm.
- **Operator cấu hình sai:** triển khai privileged container, mount host path rộng hoặc chia sẻ socket quản trị.
- **Host user bị xâm phạm:** tài khoản trên host hoặc tài khoản có quyền quản trị runtime bị chiếm.
- **Lỗi kernel/runtime:** lỗ hổng trong syscall, filesystem, network stack, runtime hoặc daemon.

Các câu hỏi quan trọng:

1. Ai có quyền push image vào registry?
2. Ai có quyền triển khai workload?
3. Workload có chạy code do người dùng tải lên không?
4. Có container nào cần truy cập Docker/containerd socket không?
5. Container có mount host path, device hoặc namespace của host không?
6. Các container có cùng mức tin cậy hay thuộc tenant khác nhau?
7. Host có chạy workload nhạy cảm hoặc lưu secret dùng chung không?
8. Nếu một container bị chiếm, attacker có thể làm gì tiếp theo?

Không nên coi mọi image trong cùng cluster hoặc trên cùng host là đáng tin như nhau chỉ vì chúng do cùng một orchestrator khởi chạy.

## 4. Các ranh giới tin cậy trong kiến trúc container

Một host container thường có nhiều ranh giới:

~~~mermaid
flowchart TB
    subgraph Control["Control plane và quản trị"]
        U[Operator / CI/CD]
        D[Docker API / daemon]
        U --> D
    end
    subgraph Host["Host OS"]
        K[Kernel]
        R[containerd / OCI runtime]
        D --> R
        R --> K
        subgraph Workloads["Workloads"]
            A[Container A]
            B[Container B]
        end
        A --> K
        B --> K
    end
    S[Registry / image supply chain] --> R
    V[Volumes / external storage] <--> A
    V <--> B
    N[External networks] <--> A
~~~

Các ranh giới cần đánh giá:

- **Container process ↔ kernel:** system call, capabilities, seccomp và LSM kiểm soát hoạt động của tiến trình.
- **Container ↔ host filesystem:** mount namespace, bind mount, volume, file permission và mount propagation.
- **Container ↔ container:** namespace, network policy, shared volumes, IPC và quyền truy cập tài nguyên.
- **Operator/CI ↔ daemon/runtime:** API socket, credential và quyền triển khai.
- **Image producer ↔ runtime:** registry, chữ ký, provenance, base image và dependency.
- **Container ↔ external service:** network egress, secret, identity và policy phía dịch vụ.

Ranh giới nào được chia sẻ thì cần đánh giá như một điểm tin cậy chung. Ví dụ, hai container có thể có PID namespace riêng nhưng vẫn cùng đọc/ghi một volume; cô lập process không tự bảo vệ dữ liệu volume khỏi một container được cấp quyền mount volume đó.

## 5. Attack surface do dùng chung kernel

Mọi container Linux thông thường đều gọi system call tới cùng kernel. Attack surface vì vậy gồm nhiều thành phần của kernel:

- System call và các đường xử lý syscall.
- Filesystem, VFS, overlay filesystem và filesystem driver.
- Network stack, packet filtering và socket.
- IPC, shared memory và các cơ chế đồng bộ.
- Device driver và interface thiết bị.
- Kernel module, eBPF và các tính năng kernel được bật.
- Cgroup, namespace và các đường xử lý tài nguyên.

Một lỗ hổng kernel có thể cho phép tiến trình vượt qua quyền hoặc ranh giới namespace, gây crash kernel hoặc truy cập bộ nhớ/tài nguyên ngoài phạm vi dự kiến. Nếu khai thác thành công, attacker có thể ảnh hưởng host và các container khác dùng cùng kernel.

Không phải mọi lỗi kernel đều có thể khai thác từ container. Khả năng khai thác phụ thuộc syscall được phép, capability, seccomp, LSM, kernel version, kiến trúc và cấu hình. Tuy nhiên, việc dùng chung kernel khiến cập nhật và hardening host trở thành một phần thiết yếu của bảo mật container.

### Kernel attack surface và quyền tiến trình

Một tiến trình không đặc quyền vẫn có thể gọi nhiều system call. Việc chạy bằng UID khác 0 giảm một số khả năng nhưng không loại bỏ mọi lỗ hổng kernel có thể tiếp cận bởi user thông thường.

Seccomp giúp giảm số syscall có thể gọi; LSM giới hạn thao tác trên tài nguyên; capabilities loại bỏ quyền đặc biệt không cần thiết. Các biện pháp này giảm attack surface nhưng không thể thay thế cập nhật kernel.

## 6. Các kịch bản đe dọa điển hình

| Kịch bản | Điểm khởi đầu | Tác động có thể xảy ra |
| --- | --- | --- |
| Kernel escape | Lỗ hổng kernel tiếp cận được từ syscall | Vượt ranh giới container, ảnh hưởng host |
| Runtime/daemon compromise | API socket hoặc lỗ hổng runtime | Tạo workload có quyền cao, mount host path |
| Privileged container abuse | Container được cấp quyền quá rộng | Truy cập thiết bị, kernel interface hoặc tài nguyên host |
| Host filesystem exposure | Bind mount nhạy cảm ở chế độ ghi | Đọc/sửa file cấu hình, credential hoặc dữ liệu host |
| Credential theft | Secret đặt trong image, environment hoặc file dễ đọc | Truy cập database, cloud API hoặc hệ thống nội bộ |
| Cross-container access | Network/volume/IPC dùng chung thiếu kiểm soát | Di chuyển ngang và truy cập dữ liệu workload khác |
| Resource exhaustion | Fork bomb, memory growth, log hoặc disk fill | Host và container khác bị ảnh hưởng availability |
| Supply-chain compromise | Base image hoặc dependency bị xâm phạm | Mã độc chạy trong mọi môi trường dùng image |
| Information leakage | Shared resource, log hoặc metadata | Lộ thông tin workload hoặc tenant khác |

Các kịch bản này có thể kết hợp. Ví dụ, attacker khai thác ứng dụng để lấy secret, dùng secret truy cập Docker API, rồi tạo container mới với mount host filesystem. Threat model cần xem cả chuỗi hành động, không chỉ một lỗ hổng riêng lẻ.

## 7. Container escape và quyền truy cập host

Container escape là tình huống tiến trình hoặc attacker từ trong container vượt qua ranh giới cô lập để tác động tới host hoặc workload khác. Có nhiều con đường có thể dẫn tới rủi ro này:

- Lỗ hổng kernel hoặc runtime.
- Container chạy privileged hoặc được cấp capabilities không cần thiết.
- Mount host path nhạy cảm ở chế độ ghi.
- Chia sẻ namespace của host như PID, network hoặc mount.
- Truy cập Docker/containerd socket.
- Truy cập device node hoặc kernel interface không cần thiết.
- Lỗi cấu hình user namespace hoặc LSM.

Không nên coi việc process chạy trong container là bằng chứng rằng nó không thể tác động host. Hãy kiểm tra cấu hình thực tế của từng workload và các quyền mà runtime đã cấp.

### Root trong container có phải root của host?

UID 0 bên trong container không tự động đồng nghĩa với quyền root không giới hạn trên host. Capabilities, namespaces, seccomp, LSM và user namespace có thể giới hạn quyền. Tuy nhiên, trên cấu hình rootful không bật user namespace remapping, UID 0 trong container thường ánh xạ tới UID 0 của host namespace. Nếu container còn được cấp capability hoặc mount nhạy cảm, rủi ro tăng đáng kể.

User namespace remapping hoặc rootless container giúp ánh xạ user trong container sang UID không đặc quyền trên host. Điều này giảm tác động của một số lỗi, nhưng không loại bỏ lỗ hổng kernel hay rủi ro từ daemon/socket được cấp quyền quá rộng.

### Docker socket là quyền quản trị rất nhạy cảm

Mount /var/run/docker.sock vào container thường cho phép process trong container gửi lệnh tới Docker daemon. Nếu daemon chạy với quyền root, khả năng điều khiển daemon có thể tương đương quyền quản trị host. Container có thể yêu cầu daemon tạo workload khác, mount host path hoặc thay đổi cấu hình runtime.

Không mount Docker socket vào ứng dụng thông thường. Nếu một automation cần điều khiển container, hãy dùng API gateway có xác thực và authorization giới hạn hành động, hoặc tách control plane khỏi workload ứng dụng.

## 8. Namespace cô lập góc nhìn, không tạo kernel riêng

Namespaces giúp container có góc nhìn riêng:

| Namespace | Phạm vi được cô lập | Ví dụ rủi ro nếu chia sẻ hoặc cấu hình sai |
| --- | --- | --- |
| PID | Process ID và process tree | hostPID có thể làm lộ process host và mở rộng khả năng quan sát/điều khiển |
| Network | Interface, route, socket, port | hostNetwork làm container dùng network namespace của host |
| Mount | Mount table và filesystem view | Bind mount host path nhạy cảm làm lộ dữ liệu host |
| User | UID/GID mapping và user identity | Thiếu remapping làm root trong container gần với root host hơn |
| IPC | IPC objects như shared memory, semaphore | Chia sẻ IPC có thể mở rộng tương tác giữa workload |
| UTS | Hostname và domain name | Chia sẻ UTS làm mất một phần tách biệt nhận diện host |
| Cgroup | Góc nhìn hierarchy cgroup | Chia sẻ hoặc expose hierarchy có thể làm lộ thông tin/ảnh hưởng quản lý tài nguyên |

Namespace không phải ranh giới bảo mật độc lập tuyệt đối. Chúng thay đổi góc nhìn của tiến trình; kernel vẫn là thành phần xử lý các namespace đó.

## 9. Cgroups chủ yếu quản lý tài nguyên, không thay thế security policy

Cgroups giúp đo lường và giới hạn tài nguyên:

- CPU quota/weight/shares.
- Memory limit và memory accounting.
- PID limit.
- I/O bandwidth hoặc weight tùy controller và storage.
- Một số tài nguyên khác tùy kernel/controller.

Cgroups giúp giảm rủi ro denial of service do một workload tiêu thụ quá nhiều tài nguyên. Nhưng cgroups không thay thế capabilities, seccomp, LSM, filesystem permissions hoặc network policy.

Ví dụ, PID limit có thể hạn chế fork bomb; memory limit có thể ngăn một container dùng hết RAM host. Nhưng nếu container có quyền ghi vào một thư mục host, cgroup không ngăn được việc sửa file trong thư mục đó.

Một cấu hình Docker có thể đặt giới hạn:

~~~bash
docker run -d \
  --name api \
  --memory 512m \
  --cpus 1.5 \
  --pids-limit 256 \
  example/api:1.0
~~~

Các giá trị cần chọn theo tải thực tế. Giới hạn quá thấp có thể gây OOM kill, throttling hoặc lỗi ứng dụng. Giới hạn quá cao có thể không bảo vệ host khi workload lỗi hoặc độc hại.

## 10. Capabilities: giảm quyền đặc biệt của tiến trình

Linux capabilities chia nhỏ quyền quản trị. Container thường chỉ nhận một tập capability mặc định thay vì toàn bộ quyền root. Một số capability nhạy cảm:

| Capability | Quyền tổng quát | Vì sao cần thận trọng |
| --- | --- | --- |
| CAP_SYS_ADMIN | Nhóm thao tác quản trị hệ thống rất rộng | Có thể mở rộng đáng kể khả năng tác động kernel và mount |
| CAP_NET_ADMIN | Quản trị network interface, route và firewall trong phạm vi quyền | Có thể thay đổi cấu hình mạng |
| CAP_SYS_MODULE | Nạp/gỡ kernel module | Có thể tác động trực tiếp kernel host |
| CAP_SYS_PTRACE | Truy vết/kiểm soát process | Có thể làm lộ dữ liệu hoặc điều khiển process khác trong phạm vi cho phép |
| CAP_MKNOD | Tạo device node | Có thể tạo điểm truy cập thiết bị nếu kết hợp cấu hình device phù hợp |
| CAP_DAC_OVERRIDE | Bỏ qua một số kiểm tra DAC | Có thể đọc/ghi file mà user thông thường không được phép |

Nguyên tắc là chỉ cấp capability thực sự cần. Có thể bỏ toàn bộ rồi thêm lại một quyền cụ thể nếu ứng dụng yêu cầu:

~~~bash
docker run -d \
  --name app \
  --cap-drop ALL \
  --cap-add NET_BIND_SERVICE \
  example/app:1.0
~~~

Ví dụ chỉ phù hợp nếu ứng dụng thực sự cần bind cổng đặc quyền và không cần capability khác. Không thêm CAP_SYS_ADMIN như một cách chữa lỗi quyền chung; hãy xác định chính xác thao tác nào bị từ chối và tìm quyền tối thiểu.

## 11. Seccomp và lọc system call

Seccomp cho phép giới hạn system call mà process có thể gọi. Docker cung cấp profile seccomp mặc định nhằm chặn hoặc hạn chế một số syscall không cần thiết cho workload thông thường.

Một số nguyên tắc:

- Giữ profile mặc định nếu ứng dụng hoạt động bình thường.
- Chỉ tùy chỉnh khi có yêu cầu cụ thể và hiểu syscall cần thiết.
- Tránh chạy với seccomp unconfined chỉ để làm một lỗi biến mất.
- Kiểm tra audit/log khi syscall bị chặn.
- Kiểm thử profile trên đúng kernel và runtime triển khai.

Có thể dùng tùy chọn tương ứng để áp dụng profile riêng:

~~~bash
docker run --security-opt seccomp=./profiles/app-seccomp.json example/app:1.0
~~~

File profile cần được chuẩn bị và kiểm soát trong deployment. Ví dụ chỉ mô tả cách tham chiếu profile; nội dung profile phải được thiết kế theo syscall thực sự cần của ứng dụng.

Seccomp giảm attack surface nhưng không bảo đảm kernel không có lỗi trong syscall còn được phép. Kết hợp seccomp với non-root, capabilities tối thiểu và LSM tạo nhiều lớp kiểm soát hơn.

## 12. AppArmor, SELinux và chính sách MAC

AppArmor và SELinux cung cấp mandatory access control. Chúng có thể giới hạn process được đọc, ghi, thực thi hoặc truy cập loại tài nguyên nào, kể cả khi Unix permission thông thường cho phép.

Với Docker, có thể chỉ định AppArmor profile hoặc SELinux label theo nền tảng và cấu hình:

~~~bash
docker run --security-opt apparmor=docker-default example/app:1.0
~~~

Với SELinux, Docker có thể gắn label cho container và volume. Tùy chọn :z hoặc :Z trong bind mount/volume context có ý nghĩa khác nhau về chia sẻ label; chỉ dùng sau khi hiểu tác động tới các container cùng truy cập dữ liệu.

Không tắt SELinux/AppArmor trên toàn host chỉ để chạy một container. Hãy đọc audit log, điều chỉnh profile/label tối thiểu và kiểm tra lại quyền truy cập.

## 13. Filesystem, mount và device là ranh giới quan trọng

Một container có thể bị giới hạn process nhưng vẫn được cấp quyền đọc/ghi dữ liệu host qua bind mount.

Ví dụ cấu hình có rủi ro:

~~~bash
docker run -v /:/host example/debug:1.0
~~~

Mount toàn bộ root filesystem host vào container ở chế độ ghi mở ra phạm vi truy cập rất rộng. Nếu ứng dụng bị chiếm, attacker có thể tìm credential, sửa cấu hình hoặc thay đổi file trên host trong phạm vi quyền mount và LSM cho phép.

Biện pháp giảm rủi ro:

- Không mount / của host vào workload ứng dụng.
- Chỉ mount đúng thư mục cần thiết.
- Dùng read-only mount cho cấu hình hoặc dữ liệu chỉ cần đọc.
- Không mount thư mục chứa credential host nếu không cần.
- Hạn chế mount propagation và kiểm tra shared/slave/private semantics.
- Không cấp device node nếu ứng dụng không cần.
- Dùng read-only root filesystem khi ứng dụng hỗ trợ.

Ví dụ root filesystem chỉ đọc và cấp thư mục tạm riêng:

~~~bash
docker run -d \
  --name web \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=volume,src=web-data,dst=/var/lib/web \
  example/web:1.0
~~~

Ứng dụng vẫn có thể ghi vào volume và tmpfs được cấp. Trước khi bật read-only, hãy xác định mọi đường dẫn ghi như cache, PID, socket và temporary file.

## 14. Privileged mode và host namespace

Tùy chọn privileged cấp quyền rộng cho container và làm suy yếu nhiều cơ chế bảo vệ mặc định. Một container privileged có thể nhận thêm capabilities, truy cập device và thay đổi một số cấu hình kernel tùy môi trường.

Các tùy chọn cần xem xét cẩn thận:

- --privileged.
- --pid=host.
- --network=host.
- --ipc=host.
- --userns=host.
- Mount host /proc, /sys hoặc /dev.
- Thêm device node.
- --cap-add với quyền nhạy cảm.
- --security-opt seccomp=unconfined hoặc tắt LSM.

Không phải mọi tùy chọn trên đều đồng nghĩa với escape, nhưng chúng mở rộng phạm vi tương tác với host và giảm số lớp cô lập. Nếu workload cần một quyền đặc biệt, hãy xác định chính xác mục đích và cấp phạm vi nhỏ nhất.

## 15. Runtime và daemon là một phần của trust boundary

Container runtime tạo và quản lý container, thiết lập namespace/cgroup, mount filesystem và cấu hình bảo mật. Các thành phần có thể gồm Docker daemon, containerd, shim và OCI runtime như runc hoặc crun.

Một lỗi trong runtime hoặc quyền điều khiển daemon có thể ảnh hưởng nhiều workload. Vì vậy:

- Giới hạn ai có quyền truy cập Docker API/socket.
- Bảo vệ containerd socket và runtime endpoint.
- Không mount socket quản trị vào ứng dụng.
- Cập nhật Docker Engine, containerd, runc/crun và kernel theo lịch.
- Dùng phiên bản được hỗ trợ và theo dõi security advisory.
- Ghi log các thao tác tạo, exec, update và xóa container.
- Tách quyền triển khai khỏi quyền truy cập dữ liệu production.
- Không chạy daemon với quyền rộng hơn yêu cầu nếu có mô hình rootless phù hợp.

Người có quyền điều khiển daemon rootful thường có thể yêu cầu daemon thực hiện thao tác ở mức host. Do đó, nhóm có quyền Docker group hoặc API access cần được coi là nhóm quản trị có đặc quyền cao.

## 16. Supply chain và image không đáng tin cậy

Vì container chạy trên kernel host, image độc hại có thể chủ động khai thác syscall, tìm kiếm secret được mount, dò network hoặc tiêu thụ tài nguyên. Image không an toàn là đầu vào trực tiếp của runtime.

Kiểm soát image:

1. Dùng base image tối thiểu và được duy trì.
2. Pin version hoặc digest theo quy trình phát hành.
3. Quét package và dependency để phát hiện lỗ hổng đã biết.
4. Tạo SBOM để biết thành phần trong image.
5. Xác minh chữ ký và provenance nếu pipeline hỗ trợ.
6. Hạn chế registry được phép pull.
7. Không đưa secret vào layer image hoặc build argument.
8. Chạy process bằng user không đặc quyền.
9. Rebuild và redeploy khi base image có bản vá.
10. Loại bỏ công cụ debug không cần thiết khỏi production image.

Digest xác định nội dung image nhưng không tự chứng minh image an toàn. Chữ ký/provenance giúp kiểm tra nguồn gốc, còn vulnerability scanning và policy giúp đánh giá thành phần.

## 17. Rủi ro cross-container và multi-tenant

Hai container cùng host có thể bị ảnh hưởng lẫn nhau qua các tài nguyên được chia sẻ hoặc cấu hình thiếu chặt chẽ:

- Cùng mount một volume có dữ liệu nhạy cảm.
- Cùng network mà không có policy giới hạn kết nối.
- Chia sẻ IPC, PID hoặc namespace host.
- Cùng truy cập Docker socket hoặc secret store.
- Tranh chấp CPU, memory, PID, disk và I/O.
- Cùng sử dụng kernel có lỗ hổng.

Đối với workload nhiều tenant hoặc code không đáng tin cậy, nên tăng mức cô lập. Có thể dùng user namespace, rootless runtime, LSM profile riêng, network segmentation và storage tách biệt. Với workload có mức tin cậy rất thấp hoặc yêu cầu isolation mạnh, cân nhắc VM hoặc sandbox runtime dựa trên VM/microVM.

Không nên đặt workload đối kháng trên cùng host chỉ vì chúng đều chạy được trong container. Quyết định đặt chung host cần dựa trên mức tin cậy, tác động sự cố, yêu cầu compliance và khả năng giới hạn tài nguyên.

## 18. Denial of service và cạn kiệt tài nguyên

Container dùng chung CPU, memory, kernel objects, disk và network của host. Một workload lỗi hoặc độc hại có thể làm cạn tài nguyên, ảnh hưởng các workload khác.

Các dạng phổ biến:

- **CPU exhaustion:** vòng lặp vô hạn hoặc số thread quá lớn.
- **Memory exhaustion:** cấp phát liên tục, memory leak hoặc cache không giới hạn.
- **PID exhaustion:** tạo process/thread quá nhiều.
- **Disk exhaustion:** log, file tạm, upload hoặc writable layer tăng không giới hạn.
- **I/O saturation:** nhiều tác vụ đọc/ghi làm chậm database và service khác.
- **Network exhaustion:** connection flood hoặc gửi lưu lượng quá mức.

Biện pháp:

- Đặt memory limit, CPU quota hoặc weight phù hợp.
- Đặt pids-limit để giới hạn số process.
- Dùng log rotation và giới hạn dung lượng.
- Quản lý ephemeral storage và volume quota ở tầng storage nếu có.
- Giám sát CPU throttling, memory events, OOM và disk usage.
- Đặt network rate limit hoặc policy ở lớp phù hợp.
- Kiểm thử tải và đặt alert trước khi host cạn tài nguyên.

Cgroups giảm nguy cơ một container chiếm toàn bộ tài nguyên nhưng không thay thế capacity planning. Một giới hạn không hợp lý có thể gây OOM hoặc làm ứng dụng không đáp ứng tải bình thường.

## 19. Bộ cấu hình giảm quyền cơ bản

Ví dụ dưới đây minh họa một workload web không cần quyền quản trị host:

~~~bash
docker run -d \
  --name web \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --memory 512m \
  --cpus 1.0 \
  --pids-limit 128 \
  --publish 127.0.0.1:8080:8080 \
  example/web:1.0
~~~

Ý nghĩa:

- Chạy process bằng UID/GID không đặc quyền.
- Loại bỏ Linux capabilities không cần.
- Ngăn process tăng quyền qua cơ chế setuid/setgid hoặc file capability trong phạm vi được hỗ trợ.
- Root filesystem chỉ đọc.
- Cấp tmpfs riêng cho file tạm.
- Giới hạn memory, CPU và số process.
- Chỉ publish cổng trên loopback host.

Đây là baseline để bắt đầu, không phải cấu hình dùng chung cho mọi ứng dụng. Có thể cần thêm volume ghi dữ liệu, secret mount, healthcheck hoặc capability cụ thể. Hãy kiểm thử chức năng và xem log trước khi áp dụng production.

## 20. Rootless container và user namespace

Rootless mode chạy daemon/runtime và container dưới tài khoản người dùng không đặc quyền, thay vì yêu cầu daemon rootful cho toàn bộ thao tác. User namespace ánh xạ UID/GID bên trong container sang dải ID khác trên host.

Lợi ích:

- Giảm tác động nếu process container đạt UID 0 bên trong namespace.
- Hạn chế một số thao tác quản trị host.
- Giảm nhu cầu daemon rootful trong môi trường phù hợp.

Giới hạn:

- Một số tính năng network, storage, device và cgroup có thể khác hoặc bị giới hạn.
- Không loại bỏ lỗ hổng kernel.
- Process vẫn dùng kernel host/VM.
- Quyền truy cập file bind mount và UID/GID mapping cần được hiểu rõ.
- Nếu user chạy rootless daemon bị xâm phạm, tài nguyên và dữ liệu mà user đó truy cập vẫn có thể bị ảnh hưởng.

Rootless là một lớp giảm quyền, không phải ranh giới thay thế VM cho mọi workload không đáng tin cậy.

## 21. Kiểm tra cấu hình runtime và bề mặt quyền

Một số lệnh hữu ích để kiểm tra container:

~~~bash
docker inspect web --format '{{json .HostConfig}}'
docker inspect web --format '{{json .Mounts}}'
docker inspect web --format '{{.HostConfig.Privileged}}'
docker inspect web --format '{{json .HostConfig.CapAdd}}'
docker inspect web --format '{{json .HostConfig.CapDrop}}'
docker inspect web --format '{{.HostConfig.ReadonlyRootfs}}'
docker inspect web --format '{{.HostConfig.PidMode}} {{.HostConfig.NetworkMode}}'
~~~

Kiểm tra process identity và capabilities bên trong container nếu image có công cụ phù hợp:

~~~bash
docker exec web id
docker exec web sh -c 'grep -E "^(CapInh|CapPrm|CapEff|NoNewPrivs|Seccomp):" /proc/1/status'
~~~

Không phải mọi image tối giản đều có shell hoặc tiện ích chẩn đoán. Có thể dùng công cụ trên host, runtime inspection hoặc container chẩn đoán được kiểm soát. Không cài thêm công cụ vào production container chỉ để kiểm tra nhất thời nếu có cách quan sát ngoài container.

Trên host Linux, kiểm tra cgroup và kernel:

~~~bash
uname -r
docker info
stat -fc %T /sys/fs/cgroup
~~~

Ghi nhận kernel version, cgroup version, security options, rootless state và runtime version trong hồ sơ vận hành.

## 22. Quy trình xây dựng threat model cho một workload

Có thể áp dụng quy trình ngắn sau cho từng service:

### Bước 1: Mô tả workload

Ghi rõ image, entrypoint, user, cổng mạng, volume, secret, device, dependency và môi trường triển khai.

### Bước 2: Xác định dữ liệu và quyền

Liệt kê dữ liệu đọc/ghi, secret, API được gọi, quyền Linux cần và thao tác quản trị nào thực sự cần thiết.

### Bước 3: Vẽ trust boundary

Xác định ranh giới container-host, container-container, workload-control plane, registry-runtime và workload-storage.

### Bước 4: Liệt kê threat scenario

Ví dụ: ứng dụng bị RCE, image độc hại, lộ Docker socket, mount host path bị ghi, kernel vulnerability, resource exhaustion hoặc truy cập ngang qua network.

### Bước 5: Đánh giá tác động và khả năng

Xem attacker cần quyền gì, syscall nào có thể tiếp cận, dữ liệu nào có thể đọc, container khác nào có thể bị ảnh hưởng và khả năng phát hiện ra sao.

### Bước 6: Chọn kiểm soát

Áp dụng non-root, user namespace/rootless, drop capabilities, seccomp, AppArmor/SELinux, read-only filesystem, mount tối thiểu, network segmentation, resource limits và image verification.

### Bước 7: Kiểm tra và cập nhật

Kiểm thử cấu hình, rà soát quyền, theo dõi advisory, cập nhật kernel/runtime và diễn tập phản ứng sự cố.

## 23. Ma trận rủi ro và biện pháp giảm thiểu

| Threat | Tài sản bị ảnh hưởng | Biện pháp chính |
| --- | --- | --- |
| Kernel vulnerability | Host và mọi container cùng kernel | Vá kernel, giảm syscall, LSM, seccomp, cân nhắc VM/sandbox |
| Privileged workload | Kernel, device và host resources | Tránh privileged, drop capabilities, không expose device không cần |
| Docker socket exposure | Docker daemon và host | Không mount socket; giới hạn API và quyền operator |
| Host path write access | Host filesystem | Mount tối thiểu, read-only, kiểm soát owner/label |
| Container chạy root | Filesystem và kernel attack surface | Non-root, user namespace hoặc rootless |
| Image compromise | Application data và secrets | Registry control, signature, provenance, SBOM, scan |
| Cross-container network | Service và dữ liệu nội bộ | Network segmentation, authn/authz, egress policy |
| Shared volume misuse | Persistent data | Tách volume, read-only khi có thể, quyền file tối thiểu |
| Resource exhaustion | Availability host/workload | CPU, memory, PID, I/O và log limits |
| Secret leakage | Credentials và external systems | Secret manager, mount hạn chế, rotate và audit |

Không có một kiểm soát đơn lẻ nào xử lý mọi threat. Cần chọn nhiều lớp phù hợp với workload và đánh giá phần rủi ro còn lại.

## 24. Phản ứng khi nghi ngờ container bị xâm phạm

Nếu có dấu hiệu container bị khai thác, cần bảo vệ host và giữ bằng chứng:

1. Cô lập network của workload theo quy trình vận hành để ngăn di chuyển ngang.
2. Xác định container, image digest, host, node, thời điểm và tài khoản triển khai.
3. Thu thập log runtime, audit, kernel, application và network theo chính sách.
4. Kiểm tra container có privileged, host namespace, socket, device hoặc host mount không.
5. Kiểm tra process lạ, file thay đổi, kết nối outbound và volume bị truy cập.
6. Rotate secret/token có khả năng đã bị lộ.
7. Đánh giá liệu host kernel hoặc daemon có dấu hiệu bị ảnh hưởng hay không.
8. Nếu có khả năng host compromise, xử lý host như một hệ thống có thể đã bị xâm phạm; không chỉ xóa container rồi tiếp tục dùng host.
9. Rebuild image từ nguồn sạch, vá kernel/runtime và triển khai lại sau khi xác định phạm vi.
10. Ghi nhận nguyên nhân gốc, đường xâm nhập và kiểm soát cần bổ sung.

Không xóa container, volume hoặc log ngay khi phát hiện sự cố nếu chúng còn cần cho điều tra và việc giữ lại không làm tăng nguy cơ đang diễn ra. Thực hiện containment theo quy trình incident response của tổ chức.

## Những ngộ nhận thường gặp

**“Container có namespace riêng nên có kernel riêng.”** Namespace tạo góc nhìn tài nguyên riêng; các container Linux thông thường vẫn gọi vào cùng kernel host.

**“Chạy bằng root trong container luôn là root host không giới hạn.”** Capabilities, user namespace, seccomp và LSM có thể giới hạn quyền. Tuy nhiên, rootful container không remap vẫn cần được xem xét thận trọng, nhất là khi có mount hoặc quyền đặc biệt.

**“Cgroups bảo vệ container khỏi mọi tấn công.”** Cgroups chủ yếu quản lý và đo tài nguyên. Chúng không thay thế filesystem permission, network policy, seccomp hay LSM.

**“Privileged chỉ cần thiết để ứng dụng chạy nhanh hơn.”** Privileged mở rộng quyền rất lớn và không phải tối ưu hiệu năng. Hãy tìm quyền cụ thể cần thiết thay vì cấp toàn bộ.

**“Không có Docker socket thì container chắc chắn không thể ảnh hưởng host.”** Kernel vulnerability, host mount, device hoặc cấu hình namespace/capability vẫn có thể tạo đường tác động khác.

**“VM cũng dùng chung kernel với host.”** VM thông thường có kernel guest riêng; container Linux thông thường dùng kernel của host Linux hoặc Linux VM đang chạy runtime.

**“Image đã pin digest là an toàn.”** Digest cố định nội dung tham chiếu, không xác nhận nội dung không có mã độc hay lỗ hổng. Cần kiểm tra chữ ký, provenance và thành phần.

**“Rootless loại bỏ mọi rủi ro kernel.”** Rootless giảm quyền host nhưng workload vẫn dùng kernel chung và có thể tiếp cận syscall được phép.

## Checklist bảo mật container dùng chung kernel

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| Kernel | Kernel host/VM có còn được hỗ trợ và cập nhật bản vá không? |
| Runtime | Docker Engine, containerd, runc/crun có phiên bản được hỗ trợ không? |
| User | Process có chạy non-root không? User namespace/rootless có phù hợp không? |
| Capabilities | Đã drop các capability không cần thiết chưa? |
| Seccomp | Có giữ profile mặc định hoặc profile giới hạn phù hợp không? |
| LSM | AppArmor/SELinux có đang enforce policy không? |
| Privileged | Có container nào chạy privileged hoặc thêm quyền nhạy cảm không? |
| Namespace | Có chia sẻ PID/network/IPC/host namespace không cần thiết không? |
| Filesystem | Bind mount có tối thiểu và read-only khi có thể không? |
| Socket/device | Có mount daemon socket hoặc expose device không cần thiết không? |
| Secrets | Secret có nằm trong image/layer/log không? |
| Network | Workload có network segmentation và egress control phù hợp không? |
| Resources | CPU, memory, PID, disk/log có giới hạn và giám sát không? |
| Image | Image có nguồn gốc, scan, SBOM và quy trình cập nhật không? |
| Monitoring | Có audit, log và cảnh báo hành vi bất thường không? |
| Isolation tier | Workload không đáng tin có cần VM hoặc sandbox mạnh hơn không? |

## Kết luận

Container Linux thông thường dùng chung kernel với host, trong khi namespaces, cgroups, capabilities, seccomp, LSM và filesystem restrictions tạo ra các lớp cô lập và giới hạn quyền. Mô hình này hiệu quả nhưng khiến kernel, runtime, daemon và cấu hình host trở thành các thành phần trọng yếu trong threat model. Lỗ hổng kernel, privileged mode, Docker socket, host mount hoặc quyền quá rộng có thể khiến tác động vượt khỏi một container.

Hãy bắt đầu bằng việc xác định tài sản, tác nhân, trust boundary và các đường tấn công có thể tiếp cận. Sau đó giảm quyền bằng non-root, user namespace/rootless, drop capabilities, seccomp, AppArmor/SELinux, read-only filesystem, mount tối thiểu, network segmentation và resource limits. Duy trì kernel/runtime được vá, kiểm soát image supply chain, bảo vệ daemon socket và giám sát hoạt động. Với workload nhiều tenant hoặc code không đáng tin cậy cần ranh giới mạnh hơn, cân nhắc VM hoặc sandbox runtime. Bảo mật container hiệu quả đến từ nhiều lớp kiểm soát được cấu hình, kiểm chứng và duy trì trong suốt vòng đời triển khai.
