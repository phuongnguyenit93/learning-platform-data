# Quyền với thiết bị, nhóm người dùng và Docker socket

Một tiến trình container không chỉ có quyền đọc/ghi file thông thường. Nó còn có thể tương tác với **thiết bị** dưới `/dev`, thuộc một hoặc nhiều **nhóm người dùng Linux** và đôi khi được cấp quyền tới **Unix socket điều khiển container runtime**. Ba khả năng này có thể là nhu cầu vận hành hợp lệ, nhưng cũng tạo đường tác động từ ứng dụng lên kernel, thiết bị thật hoặc các workload khác trên cùng host.

Bài học thuộc chương **Đặc quyền Linux** của học phần **DEVSECOPS_CONTAINER_SECURITY**. Học phần hướng tới bảo mật container qua toàn bộ vòng đời build, phân phối và chạy workload, gồm thiết kế image, vulnerability scanning, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trong bài này, trọng tâm là **xác định và giới hạn quyền với thiết bị, nhóm và Docker socket** ở runtime; từ đó xây dựng mô hình đe dọa và các kiểm soát có thể kiểm chứng.

**Nguyên tắc dẫn đường:** chỉ cấp cho workload các thiết bị, nhóm và API điều khiển mà chức năng thật sự cần. Việc container chạy dưới UID không phải root hoặc có mount namespace riêng **không tự bảo đảm** rằng Docker socket, thiết bị hay dữ liệu host đã được cách ly.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích device node, số major/minor, quyền trên `/dev` và khác biệt giữa sự hiện diện của file thiết bị với khả năng sử dụng thiết bị.
2. Phân biệt quyền truy cập theo UID/GID, supplementary groups, Linux capabilities, device cgroup, LSM (SELinux/AppArmor), seccomp, mount và user namespace.
3. Đánh giá tác động của `--device`, `--device-cgroup-rule`, `--privileged`, `--group-add` và các cấu hình liên quan trong Docker.
4. Hiểu quyền đối với `/var/run/docker.sock`, ý nghĩa của nhóm `docker` và vì sao mount socket vào container có thể trao quyền quản lý host.
5. Thiết kế Pod/Kubernetes theo least privilege cho nhóm, volume và thiết bị; phân biệt device plugin với hostPath và Docker socket.
6. Thực hiện quan sát **chỉ đọc** để lập bảng quyền và ranh giới tin cậy; ưu tiên biện pháp ngăn ngừa, giám sát và ứng phó phù hợp.

## 1. Mô hình đe dọa: ba đường mở rộng quyền quan trọng

Xét ứng dụng `media-worker` chạy trong container. Nó cần xử lý file video, đôi khi dùng GPU và ghi kết quả vào volume dùng chung. Nhóm triển khai muốn “cho nó chạy được” nên có thể cân nhắc cấp thêm group ID, gắn một thiết bị, hoặc mount Docker socket để tự quản lý container con. Ba quyết định này có **mức ảnh hưởng rất khác nhau**:

| Quyền được cấp | Workload có thể làm gì? | Ranh giới có thể bị vượt | Câu hỏi trước khi cấp |
| --- | --- | --- | --- |
| Một supplementary group | Truy cập các file/thiết bị mà group đó được phép | Từ danh tính process sang dữ liệu hoặc giao diện chung | Group đó sở hữu **những tài sản nào khác**? |
| Một device node cụ thể | Gọi các thao tác với driver/thiết bị theo quyền và policy | Container → giao diện kernel hoặc phần cứng | Có thể giới hạn chính xác thiết bị và thao tác không? |
| Docker daemon socket | Gửi API request tới Docker daemon nếu socket và API cho phép | Container/process → quyền của daemon quản lý host | Có thực sự cần toàn bộ API quản lý container không? |

Quyền được cấp cho ứng dụng phải được đánh giá theo **phạm vi sử dụng thực tế**. Một group dành cho volume dữ liệu thử nghiệm có thể ít nhạy cảm; group có quyền viết vào socket của daemon quản trị host lại có thể dẫn đến quyền rất lớn.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Device node** | File đặc biệt trong filesystem làm điểm vào driver kernel | `/dev/null`, `/dev/tty`, `/dev/fuse` |
| **DAC (discretionary access control)** | Kiểm soát quyền file theo owner, group, mode/ACL | Node `crw-rw---- root video` |
| **Device cgroup** | Chính sách kernel cho phép hoặc từ chối một số thao tác trên thiết bị theo major/minor/type | Container chỉ được phép mở thiết bị đã cấp |
| **Linux capability** | Một phần quyền đặc biệt của process đối với kernel | `CAP_MKNOD`, `CAP_SYS_ADMIN` |
| **Supplementary groups** | Các GID bổ sung của process ngoài primary GID | Process là thành viên group `video` |
| **Unix domain socket** | Điểm IPC cục bộ để tiến trình gửi/nhận thông điệp | `/var/run/docker.sock` |
| **Container daemon/API** | Dịch vụ quản lý image, container, network, mount | Docker Engine API |
| **Ranh giới tin cậy** | Điểm thay đổi phạm vi quyền hoặc chủ thể quản trị | Ứng dụng → Docker daemon → host |

### 1.2. Đường đi tổng quát

~~~mermaid
flowchart LR
    APP["Process trong container"]
    ID["UID/GID + supplementary groups"]
    DEV["Device node: /dev/..."]
    KERNEL["Kernel driver / thiết bị"]
    SOCK["Unix socket Docker"]
    DAEMON["Docker daemon trên host"]
    HOST["Host filesystem, containers, networks"]
    APP --> ID
    ID -->|"DAC + ACL"| DEV
    DEV -->|"device cgroup + LSM + driver"| KERNEL
    APP -->|"socket permission"| SOCK
    SOCK -->|"Docker API"| DAEMON
    DAEMON -->|"quyền dịch vụ quản lý"| HOST
~~~

Sơ đồ biểu diễn **những điều kiện cần xem**, không khẳng định mọi process đều có đường truy cập. Ví dụ, thấy đường `/var/run/docker.sock` là chưa đủ nếu process không có quyền kết nối; ngược lại, quyền kết nối tới daemon rootful không nên được đánh giá là “chỉ được ghi vào một file”.

## 2. Thiết bị Linux dưới `/dev`

Trên Linux, nhiều thiết bị được biểu diễn bằng **special files** nằm trong `/dev`. Khi ứng dụng mở một device node, kernel liên kết thao tác tới driver hoặc phần hỗ trợ thiết bị tương ứng; đó không phải file dữ liệu thông thường.

### 2.1. Character device, block device và major/minor

- **Character device** (ký tự `c` trong `ls -l`): đọc/ghi hoặc trao đổi với giao diện thiết bị theo luồng hay ioctl, ví dụ terminal, pseudo-device, một số giao diện GPU.
- **Block device** (ký tự `b`): giao diện thiết bị khối, thường gắn với đĩa hoặc partition; quyền ghi trực tiếp có thể ảnh hưởng toàn vẹn dữ liệu.
- **Major number:** định danh lớp driver hoặc thiết bị do kernel quản lý.
- **Minor number:** phân biệt đối tượng con/instance theo driver.

Ví dụ **minh họa**, không coi là output giống trên mọi máy:

~~~text
crw-rw-rw- 1 root root  1, 3 /dev/null
crw-rw---- 1 root video 81, 0 /dev/video0
brw-rw---- 1 root disk   8, 0 /dev/sda
~~~

Cột đầu `c`/`b` cho biết loại node; `1, 3` hoặc `81, 0` là cặp major/minor; owner và group tham gia kiểm tra DAC. Trên môi trường container/kubernetes, device node thực tế, owner và mode có thể khác. Không mặc định thiết bị video hay block disk tồn tại trên node lab.

### 2.2. Các thiết bị có ý nghĩa bảo mật khác nhau

| Đường/nhóm thiết bị | Mục đích điển hình | Điều cần lưu ý |
| --- | --- | --- |
| `/dev/null`, `/dev/zero`, `/dev/random`, `/dev/urandom` | Giao diện tiêu chuẩn phục vụ tiến trình | Thường được runtime cung cấp; vẫn xem xét thiết lập mount và giới hạn runtime |
| `/dev/tty`, `/dev/pts/*` | Terminal/PTY | Truy cập terminal/phiên tương tác có thể nhạy cảm theo quyền, namespace và thiết lập TTY |
| `/dev/video*`, `/dev/snd/*` | Camera, video/audio | Có thể đọc dữ liệu cảm biến; chỉ cấp cho workload cần thiết |
| `/dev/dri/*`, thiết bị GPU vendor | Tăng tốc GPU, tác vụ đồ họa/ML | Có thể dùng chung phần cứng/driver; cần xem isolation, device plugin và driver |
| `/dev/fuse` | Userspace filesystem | Cần quyền và cấu hình runtime phù hợp; có thêm bề mặt kernel/filesystem |
| `/dev/net/tun` | Giao diện TUN/TAP | Có thể dùng cho ứng dụng mạng chuyên dụng; cần xem capability và network policy |
| `/dev/kvm` | Hỗ trợ ảo hóa phần cứng | Mở giao diện KVM; chỉ cấp cho workload ảo hóa/sandbox đã được đánh giá |
| `/dev/sd*`, `/dev/nvme*`, `/dev/mapper/*` | Lưu trữ khối | Quyền ghi raw block có thể gây mất dữ liệu hoặc tác động workload khác |
| Device node của node agent/driver riêng | Quản lý hạ tầng | Quyền tác động có thể vượt xa một ứng dụng thường |

Danh sách trên là **mẫu kiểm kê**, không phải khuyến nghị mount tất cả vào container. Với thiết bị thật, cần xác định chủ sở hữu, dữ liệu có thể đọc/ghi, yêu cầu concurrency, khả năng chia sẻ thiết bị, bảo mật driver và quy trình thu hồi.

### 2.3. Có file node không đồng nghĩa sử dụng được thiết bị

Quyền truy cập một thiết bị là giao điểm của nhiều kiểm tra:

1. **Đường dẫn/mount:** device node có xuất hiện trong mount namespace không? Nó là thiết bị thực, bind mount hay file giả/không tồn tại?
2. **DAC/ACL:** UID, primary GID, supplementary groups và ACL có cho phép open/read/write không?
3. **Device access policy:** controller thiết bị của cgroup và cách runtime đặt whitelist/deny có cho phép loại/major/minor và thao tác liên quan không?
4. **Capabilities và kernel:** một số thao tác `ioctl`/quản trị thiết bị có thể yêu cầu capability hoặc điều kiện riêng của driver.
5. **LSM/seccomp:** SELinux, AppArmor, seccomp hoặc lớp an toàn khác có thể hạn chế quyền, syscall hay context.
6. **Driver và môi trường:** thiết bị có sẵn, hỗ trợ, đang hoạt động và được cấp đúng tài nguyên hay không?

Ví dụ process thuộc group `video` chưa chắc đọc được `/dev/video0` nếu container không có device node, device policy từ chối, hoặc driver áp dụng kiểm tra bổ sung. Ngược lại, cấp quyền device cgroup không tự động làm file xuất hiện dưới `/dev` hoặc vượt qua kiểm tra DAC.

### 2.4. Quyền tạo node khác quyền dùng node

`mknod` hoặc syscall tương ứng tạo một **tên device node** theo loại và major/minor, nếu kernel và policy cho phép. `CAP_MKNOD` liên quan khả năng tạo node, nhưng **tạo được node không đồng nghĩa truy cập driver thành công**: device cgroup, mode, LSM, driver và user namespace vẫn có thể ngăn sử dụng. `CAP_SYS_ADMIN` là capability có phạm vi rất rộng, liên quan nhiều thao tác quản trị kernel, mount và những tính năng khác; không cấp chỉ để “sửa lỗi quyền thiết bị” khi chưa hiểu nguyên nhân.

**Quy tắc điều tra:** lỗi “permission denied” khi mở `/dev/...` không nên được xử lý tự động bằng `--privileged` hoặc `chmod 666`. Cần xác định **lớp nào từ chối** trước.

## 3. Device cgroups, đặc quyền và giới hạn thực tế

### 3.1. Device controller trong cgroup v1 và v2

Trên cgroup v1, **devices controller** có các giao diện như `devices.list`, `devices.allow`, `devices.deny` để thực thi chính sách truy cập device theo loại và major/minor. Cụm `a`, `b`, `c` biểu thị các loại, còn `r`/`w`/`m` thể hiện đọc/ghi/tạo node trong chính sách. Cách quyền thực sự áp dụng cần xét hierarchy và runtime.

Trên cgroup v2, việc quản lý quyền thiết bị thường sử dụng chương trình **cgroup device BPF** (`BPF_CGROUP_DEVICE`) gắn với cgroup, thay vì trông chờ những file `devices.allow`/`devices.deny` giống v1. Người vận hành không nên kết luận “v2 không có device policy” chỉ vì các file v1 không xuất hiện. Cách quan sát và điều khiển phụ thuộc kernel, runtime, quyền BPF và công cụ của node.

**Không nhầm cgroup namespace với device cgroup:** cgroup namespace ảnh hưởng góc nhìn đường cgroup, còn chính sách thiết bị là kiểm soát do kernel thực thi đối với các thao tác phù hợp.

### 3.2. `--device` trong Docker

Tùy chọn Docker `--device=<host-device>[:<container-device>][:<permissions>]` dùng để cấp một thiết bị cho container; `permissions` thường gồm `r`, `w`, `m` theo chức năng runtime hỗ trợ. Khi khai báo, Docker thường thiết lập device node/mapping cùng device policy tương ứng.

Ví dụ **chỉ để giải thích cấu hình**, cần thiết bị camera thực, quyền vận hành và ứng dụng phù hợp mới có thể chạy:

~~~bash
docker run --rm \
  --device=/dev/video0:/dev/video0:r \
  --cap-drop=ALL \
  example.invalid/training/camera-reader:demo
~~~

Ví dụ chỉ cấp mục tiêu là thiết bị camera được nêu, không cấp mọi device trên host. Tên image thuộc miền giả lập, không phải một image có thể pull trực tiếp. Với thiết bị cụ thể, hành vi đọc/ghi và `ioctl` có thể cần quyền khác; `r` trong device rule không thay thế mọi kiểm tra ở driver, và một số thao tác có thể thất bại. Hãy dùng nguồn image đã xác minh khi thực hành thật.

**Nguyên tắc:** cấp theo **device path hoặc danh tính thiết bị được quản lý**, tránh mount toàn bộ `/dev`; đặt quyền tối thiểu phù hợp chức năng, đồng thời xem DAC, group và LSM.

### 3.3. `--device-cgroup-rule`

Tùy chọn `--device-cgroup-rule` cho phép khai báo quy tắc device access ở mức loại/major/minor và chế độ truy cập để hỗ trợ những trường hợp động; quy tắc này **không tự tạo device node hoặc bind mount thiết bị vào container**. Thiết bị thực tế vẫn phải được cung cấp/quan sát đúng cách. Chỉ sử dụng khi quản lý hotplug hoặc có yêu cầu rõ ràng và có owner theo dõi việc gắn thiết bị.

Một rule quá rộng như cho phép nhiều major/minor và quyền `rwm` có thể mở rộng đáng kể bề mặt, dù container hiện chưa thấy mọi node. Khi cấu hình hoặc host thay đổi, quyền đã cấp có thể trở nên có tác dụng ở vị trí không dự kiến.

### 3.4. `--privileged` thay đổi nhiều hơn quyền thiết bị

Trong Docker rootful, `--privileged` không đơn thuần là “cho GPU hoạt động”. Nó mở rộng mạnh quyền của container, thường cấp mọi capabilities, mở rộng truy cập thiết bị và nới lỏng một số bảo vệ runtime/LSM theo cách phụ thuộc engine và nền tảng. Vì thế nó có thể xóa bỏ nhiều giả định cô lập của container và tăng rủi ro ảnh hưởng node.

Với workload cần một thiết bị cụ thể, nên điều tra:

- Có thể cấp thiết bị bằng `--device` hoặc cơ chế runtime/orchestrator phù hợp không?
- Có thể cấp một nhóm hoặc quyền file vừa đủ thay vì root/privileged không?
- Có thể dùng device plugin hoặc driver/container toolkit được duy trì và kiểm soát không?
- Có thể chọn profile seccomp/AppArmor/SELinux tương thích mà vẫn hạn chế quyền không?
- Có thể đặt workload trên node pool chuyên biệt khi thiết bị/driver có bề mặt lớn không?

Không nên mặc định “không bật privileged” đồng nghĩa hoàn toàn an toàn: mount socket runtime, device node nhạy cảm, capabilities đặc biệt hoặc credential mạnh vẫn có thể mở rộng quyền.

## 4. Các lớp kiểm soát quyền: UID/GID, capability, LSM và user namespace

Một tiến trình có nhiều thuộc tính danh tính khác nhau. Để phân tích quyền, cần nhìn **UID/GID hiệu lực**, **nhóm bổ sung**, **capabilities**, **user namespace mapping** và policy áp dụng cho thiết bị/tài nguyên, thay vì chỉ nhìn lệnh `id` hoặc tên người dùng.

| Lớp | Kiểm soát | Giới hạn của nó |
| --- | --- | --- |
| **UID/GID + DAC** | Quyền file/socket/device dựa trên owner, group, mode bits và ACL | Không chặn mọi thao tác của process có quyền khác hoặc qua API được cấp |
| **Supplementary groups** | Bổ sung các GID để đáp ứng kiểm tra group của file/socket | Một GID có thể cấp quyền tới nhiều file ngoài mục tiêu dự định |
| **Linux capabilities** | Quyền đặc biệt của process theo từng khả năng kernel | Một capability rộng như `CAP_SYS_ADMIN` có thể có tác động lớn; không được cấp theo thói quen |
| **User namespace** | Ánh xạ UID/GID giữa container và bên ngoài | Không tự bảo vệ daemon socket/API đã trao quyền hoặc dữ liệu từ mount |
| **Device cgroup** | Kiểm tra loại/major/minor và thao tác thiết bị | Không thay phân quyền file, quyền driver hoặc API ngoài thiết bị |
| **SELinux/AppArmor** | Kiểm soát truy cập bắt buộc theo nhãn/profile | Phải có cấu hình được thực thi đúng; không thay resource isolation |
| **Seccomp** | Hạn chế system calls | Không tự giới hạn quyền của những syscall còn được phép hoặc API qua socket |
| **Mount namespace & read-only** | Góc nhìn mount và quyền ghi qua một số đường | Một bind mount hoặc socket vẫn có thể dẫn tới tài nguyên host |

### 4.1. Một container non-root vẫn có thể truy cập thiết bị

Giả sử process chạy UID `10001`, primary GID `10001` và supplementary GID `44`, còn device node có owner `root`, group GID `44`, mode `0660`. Process **có thể vượt qua kiểm tra group DAC** cho đọc/ghi, nếu không bị hạn chế bởi device cgroup, LSM hoặc driver.

Điều này là chủ đích hợp lệ khi ứng dụng cần thiết bị. Tuy nhiên, nếu GID 44 còn gắn với nhiều node khác trên host hoặc volume được mount, supplementary group có thể mở rộng phạm vi truy cập nhiều hơn người triển khai dự kiến.

### 4.2. Nhận diện bằng **số GID**, không chỉ tên nhóm

Tên `video`, `render`, `dialout`, `docker` không có một GID duy nhất bảo đảm giống nhau trên mọi host/image. Kernel chủ yếu kiểm tra **numeric IDs** và các quyền liên quan, không so sánh tên nhóm dạng chuỗi.

Ví dụ:

- Host có socket thuộc group numeric GID `998` với tên `docker`.
- Image/container lại dùng tên `docker` cho GID `999`.
- Chỉ thêm tên nhóm `docker` trong container có thể **không khớp GID của socket được mount**.

Ngược lại, thêm một numeric GID khớp socket **có thể vô tình trao toàn bộ quyền của daemon**, dù tên nhóm trong container khác. Cần xem **group của file thật được mount** và tác động của quyền đó trước khi sửa cấu hình.

## 5. Nhóm người dùng: primary group, supplementary groups và quyền ngầm

Trong Linux, mỗi process có real/effective/saved UID và GID cùng danh sách **supplementary groups**. Các kiểm tra quyền đối với filesystem dùng danh tính hiệu lực và nhóm liên quan theo semantics của kernel. Thông tin trong `/etc/passwd` và `/etc/group` giúp con người gán tên cho các số ID; kernel không cần hai file đó để biết process có UID/GID gì.

### 5.1. Ví dụ về kết quả `id`

Đây là đầu ra **giả định**:

~~~text
uid=10001(app) gid=10001(app) groups=10001(app),44(video),2000(data)
~~~

Giải thích:

- UID `10001` là danh tính user của tiến trình theo góc nhìn hiện tại.
- GID `10001` là primary group.
- GID `44` và `2000` là những nhóm bổ sung (đồng thời output `id` có thể lặp primary group trong danh sách `groups`).
- Quyền vào một device node có group `44` có thể được kiểm tra theo GID này; vẫn cần kiểm soát cgroup/LSM.
- Quyền ghi volume thuộc GID `2000` có thể được cấp nếu file/directory mode/ACL cho phép; chỉ có GID khớp **không** biến một thư mục mode `0755` thành thư mục ghi được theo group.

**Cần tách mục đích nhóm:** group `data` chỉ nên cấp quyền dữ liệu dự kiến; đừng gán group điều khiển Docker daemon hoặc group `disk` cho ứng dụng chỉ cần ghi báo cáo.

### 5.2. Cách Docker chọn group cho process

Các tham số và cấu hình có liên quan:

| Docker | Tác dụng | Điều cần kiểm chứng |
| --- | --- | --- |
| `USER` trong Dockerfile | UID/GID mặc định của tiến trình trong image | Trị số/sự ánh xạ khi chạy và quyền filesystem |
| `docker run --user UID:GID` | Chọn UID/primary GID khi khởi chạy | Có cần supplementary groups cho dữ liệu được mount không? |
| `docker run --group-add GID` | Bổ sung một GID cho process trong container | GID có đúng nguồn mount/device và có mở rộng quyền ngoài ý muốn không? |
| `--userns` hoặc daemon userns remapping | Điều chỉnh ánh xạ danh tính giữa container và host | Tác động lên quyền bind mount/device và tính tương thích |
| Rootless Docker | Daemon và các thành phần chạy dưới tài khoản người dùng không có quyền root host | Vẫn có quyền với dữ liệu/tài nguyên mà người dùng đó sở hữu |

Ví dụ **cấu hình nhóm cho volume chia sẻ trong lab**, không cấp quyền tới runtime socket:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 2000 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,src=/srv/lab-reports,dst=/reports,readonly \
  alpine:3.21 \
  id
~~~

Đây là **lệnh minh họa**; `/srv/lab-reports` cần tồn tại, được phép dùng, và image phải từ nguồn tin cậy. Vì mount đang read-only, ví dụ chỉ kiểm tra danh tính và phạm vi đọc, không chứng minh quyền ghi. Nếu group GID `2000` không tồn tại tên trong `/etc/group` của image, process vẫn có thể mang numeric GID đó. Không sửa chmod hoặc nhóm của thư mục host để chạy thử trên dữ liệu thật.

### 5.3. Kubernetes: `runAsGroup`, `supplementalGroups` và `fsGroup`

Kubernetes cung cấp một số trường security context ở cấp Pod và container:

- **`runAsUser`:** UID của process trong container; **`runAsNonRoot`** yêu cầu không chạy root theo cơ chế kiểm tra của Kubernetes/runtime.
- **`runAsGroup`:** primary GID của process khi được cấu hình, thay vì để mặc định theo image/runtime.
- **`supplementalGroups`:** các GID bổ sung mà Pod/container được phép nhận theo cơ chế Kubernetes.
- **`fsGroup`:** nhóm bổ sung liên quan quyền truy cập filesystem của một số volume; kubelet/CSI có thể xử lý ownership hoặc mode tùy loại volume và khả năng hỗ trợ.
- **`fsGroupChangePolicy`:** điều chỉnh một số điều kiện thay đổi ownership/permission trên volume được hỗ trợ; không áp dụng giống nhau với mọi loại volume/CSI.
- **`supplementalGroupsPolicy`:** khi cluster hỗ trợ, có thể chọn chính sách như `Strict` để tránh hợp nhất các group ngoài ý muốn từ `/etc/group` trong image; phải kiểm tra phiên bản, feature support và node/runtime thực tế.

**Điểm dễ bỏ sót:** trong một số cấu hình Kubernetes, supplementary groups của process có thể gồm group được khai báo trong `/etc/group` của image theo cách merge mặc định. Điều đó có thể tạo quyền truy cập volume ngoài dự kiến nếu trên volume có file thuộc cùng numeric GID. Khi ranh giới dữ liệu đòi hỏi chặt chẽ, kiểm tra ID thực tế trong process và cân nhắc chính sách nhóm nghiêm ngặt được cluster hỗ trợ.

### 5.4. User namespace thay đổi cách nhìn UID/GID

Một process có `uid=0` bên trong container **không nhất thiết** là UID 0 trên host khi user namespace ánh xạ root container sang UID không đặc quyền ở host. Kiểm tra bằng `/proc/self/uid_map` và `gid_map`. Tuy nhiên:

1. Quyền vào file/device bind mount có thể phụ thuộc ID thực tế được ánh xạ và mode/ACL nguồn.
2. Việc thuộc nhóm bổ sung trong container không tự suy ra có cùng quyền nhóm ở mọi host device.
3. User namespace không biến Docker daemon API rootful thành API chỉ có quyền user namespace; quyền của daemon phục vụ request vẫn là vấn đề riêng.
4. Một workload rootless vẫn có thể gây hại đến file hoặc secret mà user chạy daemon có quyền truy cập.

**Quy tắc:** không dùng `chmod 777` hoặc `chmod 666` cho socket/device để “bỏ qua chuyện ID”; hãy thiết kế owner/group, remapping, device allocation và policy rõ ràng.

## 6. Docker socket: từ quyền truy cập IPC tới quyền quản lý host

Docker Engine thường cung cấp **Unix domain socket** `/var/run/docker.sock` trên Linux khi daemon được cấu hình sử dụng endpoint đó. Socket nhận HTTP API requests qua Unix socket, ví dụ các thao tác liệt kê container, quản lý image, tạo container, mount volume hoặc cấu hình network. Đường socket có thể là symlink đến vị trí khác như `/run/docker.sock` tùy hệ thống.

### 6.1. Unix socket không phải file dữ liệu thông thường

Docker socket có thể có metadata tương tự:

~~~text
srw-rw---- 1 root docker 0 ... /var/run/docker.sock
~~~

Chữ `s` biểu thị socket. Trên Linux, việc **kết nối** tới pathname Unix stream socket thường chịu kiểm tra quyền ghi trên inode socket và quyền traverse của thư mục cha, cùng các kiểm soát LSM/ACL áp dụng. Quyền `rw` ở mode của socket không có ý nghĩa như phân quyền “chỉ đọc Docker API” và “được sửa Docker API”.

Điều quan trọng: **một kết nối được chấp nhận có thể gửi nhiều loại HTTP requests tới Docker daemon**. Chính Docker API/daemon hoặc tầng authorization bổ sung mới quyết định request nào được chấp nhận.

### 6.2. Vì sao nhóm `docker` có mức rủi ro cao?

Trên **Docker daemon rootful tiêu chuẩn**, người có thể truy cập Docker API thường có khả năng điều khiển những tính năng daemon thực thi với quyền cao trên host. Vì Docker có thể quản lý containers, mounts và tài nguyên host, việc thuộc nhóm có quyền truy cập socket thường được xem là **quyền quản trị host ở mức rất cao, trên thực tế có thể tương đương root**.

Điều này không có nghĩa **mỗi lệnh Docker CLI đều dùng quyền root ngay lập tức**, mà nghĩa là người có thể gửi các request quản trị mạnh tới daemon thường có đường ảnh hưởng đến host nếu không có chính sách hạn chế riêng.

Những bối cảnh cần phân biệt:

| Bối cảnh | Quyền có thể nhận được khi truy cập socket/API | Lưu ý |
| --- | --- | --- |
| **Docker daemon rootful** | Quản lý tài nguyên do daemon rootful điều khiển; thường rất rộng | Membership group `docker` hoặc API access phải được coi như quyền cao |
| **Docker daemon rootless** | Daemon chạy dưới tài khoản không có quyền root host; tác động bị ràng buộc bởi quyền tài khoản và cơ chế rootless | Vẫn có thể đọc/sửa dữ liệu người dùng và ảnh hưởng workload cùng daemon |
| **Remote Docker daemon qua SSH/TLS** | Quyền phụ thuộc daemon đích và xác thực/authorization | Kênh mã hóa **không** tự làm API có quyền tối thiểu |
| **API proxy/authorization plugin** | Có thể lọc endpoint/method theo chính sách đã thực thi | Cần xác minh đầy đủ API, bypass, thông tin xác thực và phạm vi admin |
| **Container truy cập socket host** | Có thể tác động daemon host dù process container non-root | Ranh giới container → daemon khác biệt với quyền file thông thường |

### 6.3. Read-only bind mount socket không làm API thành read-only

Đây là sai lầm rất phổ biến. Nếu mount `/var/run/docker.sock` vào container với tùy chọn `:ro` hoặc `readOnly: true`, cơ chế mount read-only hạn chế thao tác ghi vào filesystem qua mount nhưng **không biến giao thức Docker API thành giao thức chỉ đọc**. Nếu process có quyền kết nối socket, nó vẫn có thể gửi request điều khiển mà daemon/API chấp nhận.

Vì vậy, nhận định:

> “Socket Docker được mount `:ro`, nên ứng dụng chỉ xem được container.”

là **không đúng** với Docker daemon rootful tiêu chuẩn. Muốn hạn chế quyền API phải dùng cơ chế authorization/proxy có kiểm chứng hoặc tốt hơn là **không cấp quyền truy cập daemon** nếu ứng dụng không cần.

### 6.4. Đường tấn công có điều kiện

~~~mermaid
flowchart TD
    A["Ứng dụng/container bị chiếm quyền"]
    B{"Socket/API Docker có thể truy cập?"}
    C["Không có đường tới daemon"]
    D{"Daemon chấp nhận quyền quản trị?"}
    E["API từ chối hành động ngoài quyền"]
    F["Có thể thao tác tài nguyên do daemon quản lý"]
    G["Ảnh hưởng containers, mounts, host hoặc dữ liệu"]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F --> G
~~~

Những điều kiện cần chứng minh trong hệ thống thật: socket có được mount không; process mang UID/GID/ACL nào; daemon rootful hay rootless; network/IPC path cho phép kết nối không; authorization có ràng buộc lệnh không; và daemon quản lý tài sản gì. **Không cần thực hiện thao tác gây hại để đánh giá mức rủi ro**: cấu hình, quyền và tài liệu API đủ để xác định đường có thể tồn tại.

### 6.5. Docker socket ở CI/CD

Một pipeline build container thường cần build/push image, nên các hệ thống CI có lúc được cấp Docker daemon socket. Nếu pipeline chạy mã từ pull request không tin cậy và có quyền gọi daemon rootful, đây là ranh giới rủi ro đặc biệt: mã build có thể nhận được quyền vượt quá quyền “build một image”.

Hãy kiểm kê:

- Ai được sửa workflow và script thực thi trong runner?
- Runner dùng chung lâu dài hay tạo riêng từng job? Có phân tách build không tin cậy và pipeline phát hành không?
- Token registry, khóa ký, cloud credentials và dữ liệu các job khác có cùng môi trường không?
- Runner có được mount Docker socket host, cấp privileged hoặc nối vào daemon rootful từ xa không?
- CI có cần tất cả endpoint Docker API, hay chỉ cần dịch vụ build có quyền tối thiểu?
- Artifact được tạo có SBOM/provenance, scan và quy trình xác minh trước khi triển khai không?

**Giảm bề mặt ưu tiên:** tách runner và quyền phát hành; sử dụng hệ thống build trong môi trường cô lập có chính sách rõ ràng; ưu tiên cơ chế build không đòi hỏi mount socket host nếu phù hợp; cấp token registry ngắn hạn và theo repository; hạn chế luồng PR không tin cậy; ghi lại nguồn gốc artifact, kiểm chứng ở bước deploy.

### 6.6. TCP Docker API và client credentials

Docker daemon có thể được cấu hình mở endpoint TCP hoặc truy cập từ xa qua SSH/TLS. Endpoint TCP không được bảo vệ/không xác thực là rủi ro nghiêm trọng vì cho phép tiếp cận API quản trị. Ngược lại, **TLS/mTLS bảo vệ kênh và xác thực client** nhưng không tự phân quyền theo endpoint; chứng chỉ client hợp lệ có thể vẫn mang quyền quản lý daemon rộng.

Nên dùng giao thức được bảo vệ, kiểm soát mạng/ACL và tập trung vào **quyền thực tế của daemon API**. Không public Docker daemon trực tiếp ra Internet, không dùng socket proxy không được kiểm thử, không đưa client private key hoặc biến xác thực vào image, log hay SBOM được chia sẻ.

### 6.7. Tránh những “cách sửa quyền” nguy hiểm

| Thao tác thường được đề xuất | Vì sao rủi ro | Thay thế cần xem xét |
| --- | --- | --- |
| `chmod 666 /var/run/docker.sock` | Mở quyền kết nối daemon cho mọi local user phù hợp đường truy cập | Xác minh nhu cầu, nhóm quản trị hẹp, không cấp socket cho app |
| Thêm mọi user vào group `docker` | Trao API quản lý daemon cho nhiều principal | Quản lý danh tính quản trị chuyên biệt, kiểm toán thay đổi |
| Mount socket vào mọi CI job | Mã job có thể điều khiển daemon và tài sản host | Tách runner, cô lập job, dùng build service giới hạn chức năng |
| Đặt `:ro` rồi coi là an toàn | Socket vẫn nhận requests quản trị qua protocol | Loại bỏ socket hoặc policy authorization thực sự |
| Chạy `--privileged` vì lỗi group/device | Mở rộng nhiều đặc quyền ngoài nhu cầu | Xác định đúng DAC, device cgroup, driver, capability |
| Đưa user Docker hoặc token host vào image | Quyền phát hành/quản trị có thể bị sao chép qua registry | Cấp identity theo runtime với vòng đời ngắn, tránh đóng gói |

## 7. Phương án thay Docker socket cho ứng dụng và CI

Để quyết định có cần socket hay không, hãy xuất phát từ **tác vụ thực sự**:

| Nhu cầu | Cách tiếp cận ưu tiên | Phạm vi cần kiểm soát |
| --- | --- | --- |
| Ứng dụng cần biết tình trạng **chính Pod của mình** | Health endpoints, downward API, telemetry chuyên dụng | Không cần toàn quyền Docker daemon |
| Operator cần tạo/đổi Kubernetes workload | Kubernetes API với ServiceAccount/RBAC tối thiểu và admission policy | Quyền theo resource, verb, namespace và controller |
| CI cần build image | Dịch vụ builder tách biệt, có cơ chế isolation/rootless khi phù hợp | Quyền runner, build secrets, cache, registry push |
| CI cần đẩy image | Registry token chỉ `push` vào repository cần thiết | Quyền của token, expiry, audit và chính sách tag |
| App cần GPU/camera | Device plugin, CDI hoặc cấp device có quản lý theo môi trường | Device identity, quyền file, driver, node pool |
| Container cần đọc một phần metadata của Docker | API trung gian đã được thiết kế và kiểm chứng authorization | Chặn endpoint nguy hiểm; xác minh mọi đường API |
| Agent hệ thống thực sự cần quản lý Docker | Chạy như thành phần quản trị hạ tầng trên node chuyên biệt, theo chính sách | Phê duyệt, audit, giới hạn đặc quyền và kế hoạch ứng phó |

Không có một công nghệ duy nhất phù hợp mọi môi trường. Ví dụ **rootless Docker** giảm một phần quyền của daemon đối với host, nhưng một ứng dụng không đáng tin cậy vẫn không nên có quyền thay đổi container thuộc cùng daemon nếu nó chỉ cần đọc tình trạng của chính mình.

Trong cluster dùng containerd hoặc CRI-O, Kubernetes không cần Docker socket để chạy workload. **Không giả định socket `/var/run/docker.sock` tồn tại trên mọi node Kubernetes**. Ngược lại, các socket CRI/runtime khác (chẳng hạn endpoint quản lý containerd) cũng có thể mang quyền rất rộng, cần được bảo vệ theo cùng tư duy ranh giới tin cậy.

## 8. Thiết kế quyền thiết bị và nhóm trong Kubernetes

Kubernetes có nhiều cơ chế cấp tài nguyên cho Pod: khai báo `securityContext`, mount volume, dùng device plugin hoặc tích hợp quản lý thiết bị, cấp ServiceAccount và đặt policy tại admission. Mỗi cơ chế giải quyết một vấn đề khác nhau. **Docker CLI options không chuyển trực tiếp từng cờ sang YAML một-một.**

### 8.1. Quyền của Pod khác với quyền của node

Trong Kubernetes, một Pod không thường được phép gọi Docker Engine API để tự tạo container. Kubelet giao tiếp với container runtime thông qua CRI theo mô hình quản trị của node. Người có quyền tạo/sửa Pod hoặc DaemonSet có thể ảnh hưởng gián tiếp tới việc runtime cấp tài nguyên; vì vậy phải đánh giá **RBAC + admission + cấu hình workload** song song với quyền process trong container.

**Ba câu hỏi trọng tâm:**

1. **Đối tượng nào** có thể đề nghị một Pod dùng thiết bị, hostPath, host namespace hoặc chạy privileged?
2. **Cơ chế nào** ngăn yêu cầu ngoài chính sách trước khi được tạo (Pod Security Admission/policy engine và giới hạn node)?
3. **Node nào** thực thi và cung cấp quyền đó (device driver, runtime, device plugin, UID/GID mapping, SELinux/AppArmor)?

Namespace Kubernetes là đơn vị tổ chức/quản lý API, không tự bảo đảm rằng một Pod được phép mount host socket hoặc block device sẽ không ảnh hưởng node khác.

### 8.2. Device plugin và cơ chế phân bổ thiết bị

Đối với GPU và những thiết bị chuyên dụng, Kubernetes có **device plugin framework** cho phép nhà cung cấp/đơn vị vận hành đăng ký thiết bị với kubelet và công bố tài nguyên có tên mở rộng (extended resources), ví dụ `nvidia.com/gpu` khi đã cài plugin tương ứng. Scheduler dùng resource request để quyết định đặt Pod; kubelet/driver/runtime hỗ trợ cấp thiết bị cho container. Các cơ chế như CDI (Container Device Interface) hoặc Dynamic Resource Allocation có thể xuất hiện tùy phiên bản Kubernetes, plugin và cấu hình.

Ví dụ **một đoạn Pod giả định**, chỉ hoạt động nếu node đã được cài plugin/driver tương ứng và cluster hỗ trợ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-worker-example
  namespace: lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.test/training/gpu-worker:demo
      resources:
        limits:
          nvidia.com/gpu: 1
          cpu: "1"
          memory: 1Gi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Lưu ý:** đây là ví dụ về **cách khai báo tài nguyên**, không phải manifest đủ để chạy sản xuất. GPU allocation có thể yêu cầu cấu hình runtime, driver và đôi khi điều chỉnh security context/profile; không mặc định `capabilities.drop: ["ALL"]` tương thích với mọi stack GPU. Hãy kiểm tra **thiết bị nào thật sự được cấp**, tính tương thích với rootless/userns, chính sách bảo vệ workload, chia sẻ GPU và dữ liệu nhạy cảm được xử lý.

So với mount toàn bộ `/dev` hoặc sử dụng `privileged: true`, cơ chế thiết bị có quản lý giúp giới hạn và theo dõi tài nguyên cấp phát rõ hơn. **Device plugin không tự chứng minh driver hoặc firmware không có lỗ hổng**; vẫn cần quản lý node, bản vá và phân tách workload theo độ tin cậy.

### 8.3. Một Pod bình thường cần nhóm dữ liệu, không cần Docker socket

Manifest sau minh họa một workload đọc/ghi dữ liệu tạm qua `emptyDir` với UID/GID xác định. **Image, namespace là giả lập**; cần thay bằng artifact tin cậy và xác minh quyền trên volume thật khi triển khai.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker-example
  namespace: lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    supplementalGroups:
      - 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.test/training/report-worker:demo
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: work
      emptyDir: {}
~~~

Ý nghĩa:

- Process chạy theo UID/GID có chủ đích; GID `2000` chỉ phục vụ dữ liệu được chủ sở hữu cho phép. Nếu ứng dụng không cần group này, hãy loại bỏ cả `supplementalGroups` và `fsGroup`.
- `fsGroup` có thể hỗ trợ quyền trên volume theo semantics loại volume, driver và chính sách áp dụng. **Không khẳng định** mọi volume hoặc mọi file tự trở nên writable bởi UID 10001; cần kiểm tra owner/mode/ACL thực tế.
- Rootfs chỉ đọc nhưng `/work` là mount có khả năng ghi theo quyền; giới hạn resource không biến volume thành kho dữ liệu bảo mật.
- **Không có** hostPath, Docker socket, privileged mode hoặc host namespace trong mẫu.
- Tách quyền API của Pod: `automountServiceAccountToken: false` phù hợp khi app không cần gọi Kubernetes API; không thay thế kiểm soát secrets khác nếu chúng được mount riêng.

**Điểm cần xác minh trước production:** image tồn tại và có digest được duyệt; ứng dụng có yêu cầu ghi tại đường khác không; `fsGroup` hoạt động với storage đã chọn không; Pod Security Standards có cho phép toàn bộ thông số không; data retention và log có chứa PII không.

### 8.4. Anti-pattern: hostPath Docker socket trong Pod

Đoạn YAML sau chỉ nhằm **nhận diện một cấu hình rủi ro khi review**, không phải cấu hình đề xuất triển khai:

~~~yaml
# ANTI-PATTERN — ví dụ để phân tích khi kiểm tra manifest.
volumes:
  - name: docker-engine
    hostPath:
      path: /var/run/docker.sock
      type: Socket
containers:
  - name: untrusted-app
    image: registry.example.test/training/app:demo
    volumeMounts:
      - name: docker-engine
        mountPath: /var/run/docker.sock
        readOnly: true
~~~

Vấn đề: nếu socket tồn tại trên node, Pod được admission cho phép và process có quyền kết nối, ứng dụng có thể gửi Docker API requests tới daemon. Tùy daemon và authorization, hậu quả có thể vượt khỏi Pod; `readOnly: true` **không hạn chế HTTP methods trong socket**.

Thêm group ID để process kết nối socket càng làm rõ khả năng được trao quyền. Thay vì “làm cho lệnh Docker chạy được”, hãy hỏi ứng dụng thực sự cần thao tác gì và có thể tách thành controller/API quyền hẹp hơn hay không. Với Kubernetes dùng containerd/CRI-O, socket Docker có thể không tồn tại, nhưng điều đó không khiến việc mount socket runtime khác trở nên an toàn.

### 8.5. Pod Security Standards, admission và RBAC

Kubernetes Pod Security Standards gồm các mức như *Privileged*, *Baseline* và *Restricted*. Với workload ứng dụng phổ thông, lựa chọn policy nghiêm ngặt có thể hạn chế `privileged`, các quyền kernel, host namespace hoặc hostPath tùy mức và phiên bản tiêu chuẩn. Nhiều nhu cầu đặc biệt, chẳng hạn agent quản lý node, phải có **ngoại lệ được phê duyệt**, được giới hạn theo node pool và có giám sát.

Đối với kiến trúc dùng nhiều nhóm/tenant, nên kiểm soát đồng thời:

1. **RBAC:** ai được tạo/sửa Pod, Deployment, DaemonSet, privileged workload và admission configuration.
2. **Admission:** chặn hostPath/socket mount ngoài danh sách cho phép, hạn chế privileged, thiết bị và capabilities bất thường; bảo đảm chính sách áp dụng ở namespace/workload mục tiêu.
3. **Device assignment:** quản lý thiết bị qua plugin/driver đã được duyệt, giữ inventory tài nguyên ở node.
4. **Workload identity:** giới hạn ServiceAccount, ngăn Pod dùng token/cấu hình đòi quyền cao ngoài nhu cầu.
5. **Node isolation:** cách ly node pool dành cho workload tin cậy/thiết bị có đặc quyền, tránh đặt workload đối kháng chung phạm vi ảnh hưởng rộng.
6. **Audit:** lưu sự kiện thay đổi hostPath, resource requests thiết bị, supplementary groups, privileged và exception policy.

**Giới hạn:** Pod Security Admission không tự động bảo vệ mọi socket, mọi dạng group mapping hay toàn bộ chính sách người vận hành mong muốn; cần có thêm policy và kiểm chứng enforcement thật. Không coi một nhãn namespace hoặc bản YAML “đã review” là bằng chứng đủ.

## 9. Quan sát quyền thực tế mà không tạo quyền mới

Bài thực hành ưu tiên **đọc thông tin hiện có**. Không cần thử thao tác trên Docker daemon, không mount thiết bị vào một Pod mới, không thay quyền file hoặc chạy lệnh tác động host.

### 9.1. Kiểm tra danh tính của process trong container

Trong một container lab có shell và tiện ích cơ bản:

~~~sh
# UID/GID và supplementary groups theo góc nhìn hiện tại.
id

# Dữ liệu từ kernel về UIDs, GIDs, nhóm và capabilities.
grep -E '^(Name|Pid|Uid|Gid|Groups|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' \
  /proc/self/status

# Ánh xạ UID/GID khi user namespace được hỗ trợ.
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

**Cách đọc:** `id` thường liệt kê tên nhóm nếu `/etc/group` có mapping; `Groups:` trong `/proc/self/status` cho các numeric GID của process đang kiểm tra. `CapEff` ở dạng bitmask, phải giải mã theo định nghĩa capabilities/kernel tương ứng. `NoNewPrivs: 1` không xóa quyền đã có; `Seccomp: 2` chỉ cho biết filter mode, chưa biết profile chặn syscall nào.

Với ứng dụng thật, `/proc/self` mô tả **process chạy lệnh quan sát**, có thể khác process chính của ứng dụng. Để biết process chính, cân nhắc `/proc/1/status` nếu đúng PID 1 của workload và đã được phép đọc. Đừng dùng output của một debug container rồi tự coi đó là quyền của app container.

### 9.2. Nhìn metadata device node, không mở thiết bị nhạy cảm

~~~sh
# Liệt kê một số node tiêu chuẩn thường có trong container Linux.
ls -l /dev/null /dev/zero /dev/urandom 2>/dev/null

# Hiển thị loại, mode, owner và số major/minor (hex) nếu stat hỗ trợ.
stat -c '%F | mode=%a | owner=%u:%g | major=%t minor=%T | %n' \
  /dev/null /dev/urandom 2>/dev/null

# Chỉ đọc danh sách một vài entry trong /dev, không mở để gửi ioctl.
ls -l /dev 2>/dev/null
~~~

Không cần có GPU/camera/disk thật để học cách phân tích quyền. Nếu `stat` không hỗ trợ `-c` (ví dụ BusyBox phiên bản khác), dùng `ls -l` hoặc một công cụ tương đương; ghi chú giới hạn thay vì cài bộ tiện ích đặc quyền vào workload production. **Metadata có thể tiết lộ tên thiết bị**; lưu trong khu vực có quyền truy cập phù hợp.

Mẫu ghi nhận:

| Device | Loại | Major:minor | Owner:GID | Mode/ACL | Cần cho app? | Policy ngoài DAC |
| --- | --- | --- | --- | --- | --- | --- |
| `/dev/null` | char | Theo host/kernel | Theo kết quả thực | Theo kết quả thực | Thường có | Runtime/device policy |
| `/dev/video0` | char nếu hiện diện | Theo thiết bị | Theo kết quả thực | Theo kết quả thực | Chỉ camera workload | Device cgroup, LSM, driver |
| `/dev/dri/renderD*` | char nếu hiện diện | Theo driver | Theo kết quả thực | Theo kết quả thực | Chỉ GPU workload | Device plugin/toolkit, cgroup |

Không tự điền dữ liệu giả thành kết quả khảo sát. Ghi `không hiện diện` nếu không có node tương ứng.

### 9.3. Quan sát socket Docker trên máy lab

Trên **máy Linux có Docker** mà người học được phép xem metadata:

~~~sh
# Chỉ xem loại file và quyền, không kết nối daemon.
if [ -S /var/run/docker.sock ]; then
  ls -l /var/run/docker.sock
  stat -c 'mode=%a owner=%u group=%g type=%F' /var/run/docker.sock
else
  echo "Khong thay Unix socket tai duong /var/run/docker.sock"
fi

# Danh tính của user hiện tại; không thêm user vào docker group.
id
~~~

Từ output, đối chiếu GID của socket với nhóm của user/process. **Không kết nối thử hoặc tạo container để chứng minh quyền quản lý**. Nếu socket không tồn tại, nguyên nhân có thể là daemon không chạy, dùng endpoint khác, rootless Docker, containerd/CRI-O hoặc môi trường Docker Desktop khác. Không kết luận “không có rủi ro runtime socket” nếu chưa biết endpoint quản trị thực.

Nếu đang quan sát Docker chạy dưới user khác hoặc qua remote host, việc xác minh quyền daemon thực tế đòi hỏi thông tin về `DOCKER_HOST`, Docker context và chính sách endpoint; không in client private keys, tokens hoặc file cấu hình chứa secrets vào bài nộp.

### 9.4. Docker inspect: chỉ chọn trường cần thiết

Với một container lab mà người học **đã có quyền đọc Docker daemon**, có thể kiểm tra các trường cụ thể thay vì in toàn bộ `docker inspect`:

~~~sh
# Thay ten container lab theo môi trường được cấp quyền.
docker inspect CONTAINER_LAB \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'

docker inspect CONTAINER_LAB \
  --format 'GroupAdd={{json .HostConfig.GroupAdd}}'

docker inspect CONTAINER_LAB \
  --format 'Devices={{json .HostConfig.Devices}}'

docker inspect CONTAINER_LAB \
  --format 'DeviceRequests={{json .HostConfig.DeviceRequests}}'
~~~

Các lệnh trên là **read-only đối với trạng thái daemon**, nhưng quyền kết nối daemon bản thân nó có thể rất cao. Nếu user không được cấp quyền, **không tự thêm mình vào nhóm `docker` hoặc dùng `sudo` chỉ để hoàn thành bài**. Nhờ người vận hành được ủy quyền cung cấp metadata đã loại thông tin nhạy cảm hoặc thực hành trên máy lab riêng.

`docker inspect` toàn bộ có thể chứa environment variables, mount paths và cấu hình nhạy cảm. Chỉ lấy trường cần thiết và lọc metadata theo quy định khi chia sẻ.

### 9.5. Kubernetes: kiểm tra metadata Pod được phép xem

Trên namespace `lab` có quyền đọc resource:

~~~sh
# Xem tên Pod, node và container image trước khi chọn mục tiêu.
kubectl -n lab get pods -o wide

# Trường group/UID ở cấp Pod của một Pod đã tồn tại.
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\n"}{.spec.securityContext.runAsGroup}{"\n"}{.spec.securityContext.supplementalGroups}{"\n"}{.spec.securityContext.fsGroup}{"\n"}'

# Các volume: chỉ liệt kê tên và kiểu hostPath (nếu có).
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.hostPath.path}{"\n"}{end}'

# Kiểm tra một số flags về quyền (trường rỗng không tự có nghĩa false).
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{range .spec.containers[*]}{.name}{" privileged="}{.securityContext.privileged}{" allowEscalation="}{.securityContext.allowPrivilegeEscalation}{"\n"}{end}'
~~~

`POD_LAB` là placeholder, phải thay bằng tên Pod thật được phép xem. Kết quả chỉ thể hiện trường được khai báo **trên resource đang chạy/đã được admission chấp nhận**, chưa chứng minh ID, nhóm, thiết bị cấp qua plugin hay quyền file thực tế. Khi cần, đối chiếu thông tin runtime/kernel từ agent/monitoring đã được cấp quyền; không tìm cách vượt RBAC.

Đối với container không có shell hoặc công cụ `id`, không nên đổi image production chỉ để quan sát; có thể dùng thông tin từ CRI/kubelet, metrics, sự kiện, hoặc dựng một Pod lab tương đương theo quy trình.

## 10. Bốn kịch bản đe dọa xuyên qua quyền thiết bị, nhóm và socket

Các kịch bản bên dưới là **giả thuyết có điều kiện** phục vụ threat modeling. Chúng không mô tả một hệ thống đã bị xâm nhập và không yêu cầu người học thực hiện hành động tấn công. Với mỗi kịch bản, phải xác minh cả **điểm vào, điều kiện, quyền, tài sản và cách giảm thiểu**.

### 10.1. Kịch bản A — Workload được bổ sung group điều khiển daemon

**Bối cảnh:** ứng dụng xử lý báo cáo chạy non-root. Để “sửa permission denied” trên socket, một người triển khai thêm supplementary GID trùng với group sở hữu `/var/run/docker.sock`, đồng thời mount socket vào container.

- **Điểm vào:** lỗi ứng dụng hoặc dependency có thể khiến bên không có quyền điều khiển tiến trình.
- **Điều kiện cần:** socket host tồn tại, được mount vào container, process có quyền kết nối và daemon chấp nhận những request có quyền cao.
- **Tài sản bị tác động:** Docker daemon, image/container/network, mount và dữ liệu mà daemon rootful có thể quản lý trên host.
- **Bằng chứng cần kiểm tra:** Pod spec/Docker config, numeric GID trong process, socket owner/mode/ACL, endpoint daemon, chế độ rootful/rootless và authorization.
- **Kiểm soát ưu tiên:** **loại bỏ mount socket** khỏi ứng dụng; dùng API chuyên biệt hoặc controller với quyền hẹp; giới hạn nhóm theo nhu cầu dữ liệu; giám sát thay đổi Pod/CI.

Ở đây, chạy non-root là một kiểm soát hữu ích nhưng **không làm mất quyền API được cấp qua socket**. Nguyên nhân gốc là phân quyền không đúng ranh giới tin cậy.

### 10.2. Kịch bản B — Thiết bị khối được cấp quá rộng

**Bối cảnh:** một công cụ sao lưu cần truy cập dữ liệu qua storage API nhưng Pod lại được cấp raw block device của node cùng quyền ghi; group file phù hợp và policy cho phép thao tác thiết bị.

- **Điểm vào:** process sao lưu bị lỗi hoặc tài khoản của người vận hành bị dùng trái phép.
- **Điều kiện:** được cấp đúng device node, quyền ghi/driver, và dữ liệu trên thiết bị không được cô lập khỏi workload khác.
- **Hậu quả:** thay đổi dữ liệu raw block, làm hỏng filesystem hoặc ảnh hưởng dữ liệu ngoài phạm vi ứng dụng.
- **Bằng chứng:** Pod spec, `volumeDevices`/device assignment, device major/minor, mode/ACL, controller policy, thiết bị thực tế và owner dữ liệu.
- **Kiểm soát:** thay bằng volume/backup API với quyền tối thiểu khi có thể, kiểm soát read-only ở đúng tầng, phân vùng thiết bị/node, phê duyệt ngoại lệ và giám sát I/O bất thường.

**Không kết luận** mọi block device đều gây sự cố. Rủi ro phụ thuộc tài sản nằm trên thiết bị, phạm vi quyền và đường dữ liệu thực tế.

### 10.3. Kịch bản C — GPU workload dùng nhiều nhóm/thiết bị hơn cần thiết

**Bối cảnh:** dịch vụ suy luận cần một GPU. Để triển khai nhanh, cấu hình ban đầu mount cả `/dev` hoặc chạy `privileged` thay vì chỉ cấp thiết bị GPU qua cơ chế quản lý.

- **Điểm vào:** API suy luận nhận dữ liệu không tin cậy hoặc code xử lý model có lỗi.
- **Điều kiện:** quyền thiết bị ngoài GPU được mở rộng, driver/kernel có bề mặt tương ứng, process có khả năng sử dụng.
- **Hậu quả:** vượt khỏi phạm vi tài nguyên GPU dự định, ảnh hưởng node hoặc thiết bị khác theo quyền được cấp.
- **Bằng chứng:** resource requests, device plugin, thông tin `/dev`, GIDs, capabilities, cgroup device policy, security context và bản vá driver.
- **Kiểm soát:** cấp đúng GPU, xác minh plugin/toolkit, tách node pool, bỏ privileged/nhóm không cần thiết, hardening runtime, theo dõi process/thiết bị.

GPU có thể yêu cầu stack runtime phức tạp. Đừng “bỏ quyền” một cách máy móc làm workload không chạy; cần kiểm thử driver và policy trên node lab trước khi áp dụng production.

### 10.4. Kịch bản D — CI runner gắn Docker socket và nhận mã không tin cậy

**Bối cảnh:** CI runner dùng chung mount Docker socket rootful để build image. Pull request từ nhiều nguồn có thể kích hoạt script build trong cùng môi trường có quyền daemon.

- **Điểm vào:** mã/script build từ nguồn chưa được phê duyệt.
- **Điều kiện:** job có thể thực thi mã, kết nối Docker daemon và daemon có quyền truy cập tài sản của runner/host hoặc job khác.
- **Hậu quả:** tác động môi trường build, credential phát hành, artifact và nguồn cung ứng phần mềm.
- **Bằng chứng:** quyền trigger workflow, runner isolation, mount/socket, token scope, job permissions, nhật ký daemon và các bước phát hành.
- **Kiểm soát:** tách build không tin cậy khỏi phát hành, runner dùng một lần/cô lập phù hợp, builder quyền hẹp, registry token tối thiểu, ký/kiểm chứng image, audit.

Kịch bản này kết nối quyền Linux với **bảo mật chuỗi cung ứng**: quyền quá rộng ở build có thể dẫn tới image/registry đáng ngờ, sau đó tác động runtime nếu pipeline triển khai tin artifact.

## 11. Đánh giá mức độ ưu tiên theo ranh giới và phạm vi ảnh hưởng

Không nên dùng **một nhãn “rủi ro cao” cho mọi mount/device**. Hãy xét điều kiện cụ thể:

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Tính tiếp cận** | Endpoint ứng dụng/CI có nhận input từ Internet, nhà cung cấp hoặc người chưa được phê duyệt không? |
| **Mức đặc quyền** | Chỉ đọc một device/file, hay được thao tác API quản lý container/host? |
| **Phạm vi** | Có ảnh hưởng một tiến trình, một volume, nhiều Pod, toàn node hoặc registry/CI production không? |
| **Cơ chế hạn chế** | DAC, supplementary GID, device cgroup, LSM, seccomp và authorization đã được kiểm chứng chưa? |
| **Giám sát/khôi phục** | Có audit kết nối/thay đổi daemon, thay đổi Pod, quyền group và thiết bị không? Có phương án thay node/rotate credential không? |
| **Mức tin cậy của nguồn** | Image và dependency được tạo/phát hành bởi ai? Có SBOM, scanning, provenance và release approval phù hợp không? |

Ví dụ xếp mức **minh họa**:

| Tình huống | Ưu tiên rà soát | Lý do |
| --- | --- | --- |
| Pod phục vụ API công khai có quyền tới Docker socket rootful | **Cấp thiết** | Có thể nối lỗ hổng ứng dụng với quyền quản lý host |
| CI nhận mã không tin cậy và có Docker daemon token/quyền mạnh | **Cấp thiết** | Quyền build có thể trở thành quyền thay đổi hệ thống và artifact phát hành |
| Pod có raw block device read-write ngoài nhu cầu | **Cao** | Có thể ảnh hưởng dữ liệu/thiết bị host nếu quyền truy cập đúng điều kiện |
| GPU workload chỉ có device plugin và group cần thiết, node pool chuyên biệt | **Theo bối cảnh** | Vẫn cần xem driver và threat model, nhưng phạm vi đã được thu hẹp |
| App chỉ có group riêng để đọc volume dữ liệu công khai | **Theo dõi** | Có thể hợp lý; cần xác minh dữ liệu/ACL và owner |

Mức ưu tiên thực tế còn phụ thuộc phân loại dữ liệu, môi trường, khả năng bị khai thác và chính sách tổ chức. Một quyền device ở node thử nghiệm tách biệt không đương nhiên có hậu quả giống quyền đó trên node chứa nhiều workload production.

## 12. Giám sát runtime và xử lý sự cố liên quan thiết bị/socket

### 12.1. Những sự kiện đáng theo dõi

- Pod/DaemonSet/Job mới mount đường `/var/run/docker.sock` hoặc một socket CRI/runtime, nhất là ở namespace ứng dụng.
- Image/Deployment đột ngột bổ sung `privileged: true`, `hostPath`, device mount hoặc nhiều supplementary groups.
- Một runner build có quyền quản lý daemon được dùng bởi workflow ngoài danh sách cho phép.
- Docker daemon hoặc runtime có những lần tạo/xóa container, thay mounts, đổi network hoặc thao tác quản trị không khớp pipeline được duyệt.
- Process ứng dụng bất thường mở device nhạy cảm, thay đổi mô hình truy cập thiết bị hoặc hoạt động GPU/driver khác baseline.
- Thay đổi mode, owner/GID hoặc ACL của Docker socket, device node; đặc biệt khi thay quyền sang chế độ cho nhiều user.
- Những sự kiện RBAC/admission nhằm vượt ngoại lệ Pod Security hoặc tạo Pod trên node pool đặc quyền.
- Dấu hiệu data exfiltration hoặc truy cập secret không đúng chức năng kết hợp với đường truy cập thiết bị/API.

**Giới hạn phát hiện:** sự kiện mở socket hay thao tác `ioctl` không tự là tấn công; nhiều agent quản trị, CSI/GPU plugin và workload hợp lệ cần giao diện đặc biệt. Cần đối chiếu **owner, workload identity, image digest, node, thời điểm, change ticket và hành động API**.

### 12.2. Quy trình ứng phó theo mức ảnh hưởng

1. **Khoanh phạm vi:** xác định workload, namespace/node, socket hoặc thiết bị, daemon mode (rootful/rootless), quyền nhóm/process và tài sản daemon/driver quản lý.
2. **Bảo toàn bằng chứng:** lưu manifest đã triển khai, admission/audit logs, sự kiện CI/registry, log daemon/runtime, telemetry process/file/network theo chính sách; hạn chế xuất thông tin bí mật.
3. **Chặn mở rộng quyền:** phối hợp vận hành để ngừng cấp socket/device không cần thiết, hạn chế quyền CI/token, cô lập node/workload khi có dấu hiệu đáng tin và tác động dịch vụ cho phép.
4. **Đánh giá tác động:** xem có image/container/volume nào bị thay đổi, credential nào có thể bị tiếp cận, Pod khác hoặc hệ thống CI nào cùng nằm trong phạm vi daemon.
5. **Khôi phục:** xoay vòng/thu hồi credential khi cần, triển khai image đã kiểm chứng, xây lại runner hoặc node nếu mức tin cậy đã mất, kiểm tra toàn vẹn dữ liệu/registry và phục hồi theo runbook.
6. **Xác minh phòng ngừa:** chính sách admission từ chối mount socket trái phép, runtime không còn được cấp thiết bị thừa, audit ghi nhận đúng và CI không có đường quyền cao ngoài quy trình.
7. **Cập nhật threat model:** ghi rõ nguyên nhân cấp quyền, nhóm chịu trách nhiệm, bài học và điều kiện tự động kiểm tra để tránh tái diễn.

**Tránh thao tác vội:** không tùy tiện chmod Docker socket, gỡ thiết bị đang phục vụ workload thật, xóa container/volume, thay node không có phương án dữ liệu hoặc xoá log khi chưa lập kế hoạch. Những hành động đó có thể làm gián đoạn dịch vụ hoặc phá hủy bằng chứng.

### 12.3. Vì sao thu hồi một nhóm có thể chưa đủ?

Nếu process đã có một file descriptor hoặc kết nối socket được mở trước khi quyền thay đổi, thay mode/group về sau **không tự bảo đảm kết nối hiện hữu lập tức bị thu hồi**. Tương tự, bỏ socket mount khỏi một manifest mới không chứng minh các container cũ đã được thay thế.

Khi phản ứng sự cố, cần xác minh **trạng thái đang chạy và các phiên/kết nối hiện có**, phối hợp dừng/triển khai lại workload hoặc thay runtime/node theo quy trình. Với credential đã lộ, phải xử lý cả vòng đời khóa/token, không chỉ sửa group ID.

## 13. Bài tập tình huống: review quyền của một dịch vụ xử lý video

**Bối cảnh giả định:** nhóm DevSecOps cần review workload `media-worker` ở namespace `lab`. Ứng dụng nhận file video, xử lý GPU và ghi kết quả lên volume. CI build image và đẩy tới registry. Người vận hành đưa ra bốn đề xuất dưới đây vì muốn giải quyết lỗi quyền nhanh:

| Đề xuất | Ý định ban đầu | Điều cần kiểm tra |
| --- | --- | --- |
| **A.** Thêm `privileged: true` cho Pod | Driver GPU hoạt động ngay | Có cần tất cả quyền kernel/device không; driver/plugin đang thiếu gì? |
| **B.** Mount `/var/run/docker.sock` với `readOnly: true` | App tự “kiểm tra container” | Vì sao app phải gọi Docker daemon; API có quyền cao không? |
| **C.** Thêm supplementary GID `2000` | Cho app ghi volume báo cáo | GID có khớp owner/ACL thật không; còn tài nguyên nào cùng group? |
| **D.** Yêu cầu một GPU qua resource của device plugin, dùng UID/GID tối thiểu | Chỉ cấp thiết bị mà app cần | Plugin/node được kiểm chứng và policy có tương thích không? |

### 13.1. Nhiệm vụ

1. **Phân loại:** đề xuất nào trao quyền kernel/device rộng, đề xuất nào trao API daemon, đề xuất nào chỉ là thêm một numeric group, đề xuất nào sử dụng cơ chế phân bổ thiết bị có quản lý?
2. **Đặt giả thuyết:** viết hai phát biểu theo mẫu *“Nếu [điều kiện A] và [điều kiện B], thì [hậu quả đối với tài sản]”*.
3. **Thu thập bằng chứng:** chọn tối thiểu sáu trường: Pod security context, group IDs của process, owner/mode volume, device requests thực tế, loại daemon và quyền socket, policy admission/exception.
4. **Đề xuất thiết kế:** giữ những quyền thực sự cần cho GPU và volume; tránh gắn daemon socket vào ứng dụng nếu có thể.
5. **Bàn giao:** viết một bảng quyền có owner và cách kiểm chứng sau thay đổi.

### 13.2. Mẫu bảng kiểm kê quyền

| ID | Tài sản/giao diện | Principal | Quyền hiện tại | Nhu cầu hợp lệ | Ranh giới & hậu quả | Kiểm soát/bằng chứng |
| --- | --- | --- | --- | --- | --- | --- |
| PL-01 | Device GPU | `media-worker` | Chưa xác minh | Một GPU để xử lý video | Container → driver/node | Device plugin, node inventory, runtime metadata |
| PL-02 | Volume `/reports` | UID `10001`, GID `2000` | Chưa xác minh | Ghi kết quả | Pod → storage backend | Owner/ACL, `fsGroup`, audit |
| PL-03 | Docker daemon socket | `media-worker` | Không nên cấp khi không cần | Chưa chứng minh nhu cầu | Pod → host daemon | Không mount socket; review YAML |
| PL-04 | Quyền CI build | Pipeline identity | Chưa xác minh | Build/push image | CI → registry/runtime | Runner isolation, quyền registry, provenance |
| PL-05 | Pod creation privilege | Nhóm vận hành | Chưa xác minh | Deploy và cập nhật app | Kubernetes API → node | RBAC/admission và audit |

Không điền “đã an toàn” chỉ từ việc manifest đặt `runAsNonRoot: true`. Phải nhìn **group bổ sung, device assignment, socket, đặc quyền, CNI và dữ liệu ứng dụng** theo kiến trúc thật.

### 13.3. Gợi ý phân tích

- **Đề xuất A:** cần được xem như yêu cầu quyền rất rộng. Nếu có device plugin phù hợp, đây thường không phải cách ưu tiên. Kiểm tra nguyên nhân lỗi driver trước.
- **Đề xuất B:** không đạt mục tiêu “read-only API” trên Docker socket. Nếu cần quan sát trạng thái, nên sử dụng health/metrics hoặc API giới hạn được kiểm chứng; tránh cấp socket host.
- **Đề xuất C:** có thể hợp lý nếu thực sự chỉ cần volume; phải xác minh GID bằng số, volume ownership, mapping và tài sản khác cùng group. Việc cấp GID không bảo đảm mode/ACL cho phép ghi.
- **Đề xuất D:** là hướng nên đánh giá ưu tiên khi plugin, driver, policy và loại thiết bị hỗ trợ; cần thử trên node lab và quan sát quyền thực tế, không chỉ dựa vào YAML.

**Tiêu chí đạt:** phân biệt được quyền file, quyền device, quyền Docker API; nêu ít nhất một điều kiện khiến mỗi đường rủi ro khả thi; không đề xuất thay đổi host permission hàng loạt; có bằng chứng xác minh control và owner thực hiện.

## 14. Sai lầm thường gặp

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “Container non-root thì không thể ảnh hưởng host.” | Quyền có thể đến từ group, mount socket, device, ServiceAccount, API hoặc sai cấu hình khác. |
| “Chỉ cần `chmod 666` trên device/socket để giải quyết lỗi.” | Mở rộng quyền tới nhiều process; cần tìm lớp từ chối và cấp quyền tối thiểu. |
| “Trong image có group `docker` nên container có quyền Docker host.” | Cần numeric GID, quyền kết nối socket/API và endpoint thực; tên nhóm không tự cấp quyền. |
| “Mount Docker socket `:ro` giúp client chỉ liệt kê container.” | Read-only mount không chặn HTTP API calls qua socket. |
| “`CAP_MKNOD` giúp truy cập mọi thiết bị.” | Tạo node khác với quyền sử dụng driver; device cgroup/DAC/LSM vẫn có thể từ chối. |
| “Trên cgroup v2 không thấy `devices.allow` thì device policy không tồn tại.” | v2 có thể thực thi device access qua cgroup device BPF. |
| “`--privileged` chỉ bật một thiết bị.” | Nó thường mở rộng capabilities, device access và các bảo vệ runtime khác. |
| “Cấp group `video` là đủ cho camera.” | Cần đúng numeric GID và device node, policy, driver, mount và quyền process. |
| “`fsGroup` luôn làm mọi volume ghi được.” | Khả năng xử lý ownership khác nhau theo loại volume/CSI, mode và policy. |
| “Có device plugin nên driver không có rủi ro.” | Plugin quản lý cấp phát; driver/kernel/firmware vẫn cần hardening và giám sát. |
| “Rootless Docker tương đương không còn rủi ro.” | Nó giảm một phần quyền host của daemon nhưng API vẫn có thể điều khiển tài sản của user chạy daemon. |
| “Host không có Docker socket nên không có runtime socket nguy hiểm.” | containerd/CRI-O hoặc dịch vụ quản trị khác có endpoint riêng. |
| “Pod Security Admission chắc chắn kiểm tra mọi group và mọi API.” | Phạm vi policy phụ thuộc mức/phiên bản; có thể cần admission bổ sung và kiểm tra runtime. |
| “Chỉ cần quét image là phát hiện quyền nhóm/socket quá rộng.” | Image scan không thay thế kiểm tra cấu hình runtime, Pod, host mounts và quyền API. |

## 15. Câu hỏi tự kiểm tra có giải thích

**1. Vì sao device node được hiển thị trong `/dev` chưa chứng minh process sử dụng được thiết bị?**  
Vì còn quyền DAC/ACL theo UID/GID, device cgroup, LSM, capability, driver và trạng thái thiết bị. Mount namespace chỉ quyết định đường dẫn xuất hiện ở đâu.

**2. Major/minor number dùng để làm gì?**  
Chúng giúp kernel nhận diện loại driver/instance thiết bị tương ứng với một device node; không phải cấp quyền cho process.

**3. Một tiến trình UID 10001 có supplementary GID trùng GID của device node mode `0660`. Nó đã có đủ điều kiện mở thiết bị chưa?**  
Nó có thể vượt kiểm tra group DAC, nhưng còn phải đáp ứng policy device cgroup, LSM, quyền/kết quả của driver và việc device node thực sự được cấp.

**4. Điểm khác nhau giữa `--device` và `--privileged`?**  
`--device` nhắm tới thiết bị cụ thể và quyền tương ứng; `--privileged` mở rộng rất nhiều quyền và cơ chế bảo vệ, có phạm vi lớn hơn nhiều.

**5. Tại sao thêm user vào nhóm `docker` thường được coi như cấp quyền root trên host Docker rootful?**  
Vì Docker daemon rootful chấp nhận các request quản lý containers, mounts và tài nguyên host; client có quyền API rộng có thể điều khiển daemon vượt quá quyền process ứng dụng thông thường.

**6. Socket Docker được bind mount `readOnly: true`. Client có thể gửi request tạo container không?**  
Có thể, nếu nó kết nối được và daemon/authorization cho phép. Tùy chọn read-only của mount không thay thế phân quyền HTTP methods.

**7. Có thể suy GID của socket chỉ từ tên group `docker` trong `/etc/group` của image không?**  
Không. Cần kiểm tra numeric GID trên file/socket thật cùng danh sách group của process và ánh xạ ID nếu có user namespace.

**8. `fsGroup: 2000` có bảo đảm mọi PVC ghi được không?**  
Không. Tùy driver/storage, chính sách volume ownership, mode/ACL và quyền thực tế; phải xác minh trên volume được cấp.

**9. Điều gì cần ưu tiên khi ứng dụng cần GPU?**  
Xác minh yêu cầu thiết bị thực tế, driver/plugin, phân quyền/định danh, node placement và khả năng dùng cơ chế cấp thiết bị có quản lý; tránh privileged/hostPath toàn bộ nếu không cần.

**10. Vì sao CI có Docker socket cần mô hình đe dọa cả image và registry?**  
Mã build không tin cậy có thể nhận quyền daemon/runner rộng, ảnh hưởng bí mật phát hành hoặc artifact; nếu artifact được triển khai không kiểm chứng, rủi ro có thể chuyển từ build sang runtime.

**11. Sau khi đổi mode Docker socket về chặt hơn, có thể khẳng định mọi client đang kết nối đã mất quyền ngay không?**  
Không. Kết nối/file descriptor hiện hữu có thể tiếp tục tồn tại; cần kiểm tra phiên, container đang chạy và biện pháp thu hồi theo quy trình.

**12. Hai container ở namespace khác nhau có thể cùng dùng GPU hoặc cùng truy cập một volume không?**  
Có thể, nếu được cấp cùng thiết bị/nguồn dữ liệu qua runtime và policy. Namespace khác nhau không tự tạo bản sao độc lập của thiết bị hoặc volume.

## 16. Checklist áp dụng vào DevSecOps container security

Trước khi cho một workload chạy hoặc chấp nhận thay đổi quyền, xác minh:

- **Tài sản và nhu cầu:** liệt kê device, volume, API runtime và dữ liệu cần dùng; có owner và giải thích chức năng.
- **Danh tính thực tế:** biết UID, primary GID, supplementary groups, user namespace mapping và những group có quyền tới tài nguyên ngoài phạm vi app.
- **Quyền thiết bị:** ghi device type/major/minor, mode, ACL, đường mount, device cgroup policy, driver và capabilities liên quan.
- **Đặc quyền:** workload không nhận `privileged` hay `CAP_SYS_ADMIN` theo thói quen; các ngoại lệ có phê duyệt và thời hạn.
- **Docker socket:** không mount socket host vào app/CI không tin cậy; không dùng quyền group `docker` như một giải pháp chung cho lỗi phân quyền.
- **Daemon/rootless:** xác định daemon rootful/rootless, endpoint, authorization, remote TLS/SSH và phạm vi tài sản có thể quản lý.
- **Kubernetes:** dùng device plugin/driver có quản lý khi phù hợp; kiểm tra Pod spec, admission, RBAC, node pool và quyền volume thực tế.
- **Chuỗi cung ứng:** CI runner được cách ly phù hợp, quyền push registry tối thiểu, image có provenance/SBOM/scan và kiểm chứng trước khi deploy.
- **Quan sát:** theo dõi thay đổi group, socket/hostPath, privileged, device request, hành vi daemon và runtime; bảo vệ log khỏi ghi secret.
- **Khôi phục:** có runbook xác định phạm vi daemon/node, thu hồi credential, xác minh image/container/volume và triển khai lại môi trường tin cậy.
- **Chứng cứ:** các kết luận dựa trên cấu hình đang chạy, dữ liệu kernel/daemon và policy được thực thi; phân biệt quan sát với giả định.

### Ghi nhớ cốt lõi

**Nhóm người dùng quyết định một phần quyền với file, thiết bị và socket; device cgroup/driver cùng các kiểm soát kernel quyết định một phần quyền với thiết bị; Docker socket có thể là cổng vào API quản trị host.** Ba yếu tố này tác động lên những ranh giới khác nhau nên phải đánh giá cùng nhau.

Khi gặp lỗi `permission denied`, câu hỏi đúng không phải “bật privileged bằng cách nào?”, mà là: *“Process đang thiếu đúng quyền gì, tài sản được cấp là gì, quyền đó cho phép thêm những hành động nào, và có cách giảm phạm vi không?”* Trả lời bằng metadata, policy và kiểm thử trong môi trường được phép sẽ giúp nhóm DevSecOps giữ được chức năng ứng dụng mà không mở rộng không cần thiết bề mặt tấn công của container, registry, runtime và host.
