# IPC, UTS và cgroup namespace

## 1. Vì sao cần hiểu ba namespace này?

Một container Linux không sở hữu kernel riêng. Các tiến trình trong container dùng chung kernel với những tiến trình khác trên máy chủ, nhưng kernel có thể cung cấp cho chúng những **góc nhìn khác nhau về tài nguyên hệ thống** thông qua *namespaces*. Nhờ vậy, hai container có thể cùng chạy một ứng dụng mà không nhất thiết nhìn thấy cùng tên máy, cùng đối tượng giao tiếp giữa tiến trình hoặc cùng đường dẫn cgroup.

Trong chương **Cách ly tiến trình** của module **DEVSECOPS_CONTAINER_SECURITY**, ba namespace cần phân biệt là:

- **IPC namespace:** cô lập một số cơ chế giao tiếp giữa các tiến trình.
- **UTS namespace:** cô lập hostname và NIS domain name mà tiến trình nhìn thấy.
- **Cgroup namespace:** cô lập *cách hiển thị đường dẫn và gốc phân cấp cgroup*, không tự cấp hạn mức CPU/RAM.

Hiểu đúng ba cơ chế giúp đội DevSecOps xác định bề mặt tấn công khi thiết kế image, cấu hình runtime/Pod Kubernetes, giới hạn đặc quyền Linux, bảo vệ secrets, giám sát tiến trình và ứng phó sự cố. Chúng là các mảnh ghép bổ sung cho PID, mount, network, user namespace, Linux capabilities, seccomp, AppArmor/SELinux và **cgroups**.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích tài nguyên nào được cô lập bởi IPC, UTS và cgroup namespace.
2. Phân biệt IPC namespace với mount/network namespace, UTS hostname với DNS và cgroup namespace với cgroup controllers.
3. Đọc các liên kết `/proc/<pid>/ns/*`, diễn giải inode namespace và kiểm tra cấu hình Docker.
4. Dùng Docker và Kubernetes để quan sát sự khác biệt giữa container riêng biệt và các container trong cùng Pod.
5. Đề xuất biện pháp giảm rủi ro cho `hostIPC`, chia sẻ UTS, cgroupfs và cấu hình đặc quyền.
6. Chẩn đoán các lỗi thường gặp liên quan đến shared memory, hostname, CPU/memory limits và thông tin cgroup.

## 2. Namespace là ranh giới hiển thị, không phải máy ảo

Linux namespace bọc một loại tài nguyên hệ thống để các tiến trình trong một namespace nhìn thấy một “phiên bản” hoặc phạm vi nhất định của tài nguyên đó. Một tiến trình có thể đồng thời thuộc nhiều namespace khác nhau: IPC, UTS, PID, mount, network, user, cgroup và các loại khác mà kernel hỗ trợ.

~~~mermaid
flowchart TB
    K["Linux kernel dùng chung"]
    K --> P1["Container A: tiến trình"]
    K --> P2["Container B: tiến trình"]
    P1 --> A1["IPC ns A"]
    P1 --> A2["UTS ns A"]
    P1 --> A3["Cgroup ns A"]
    P2 --> B1["IPC ns B"]
    P2 --> B2["UTS ns B"]
    P2 --> B3["Cgroup ns B"]
    P1 --> CG["Cgroups: phân bổ và giới hạn tài nguyên"]
    P2 --> CG
~~~

Sơ đồ là mô hình khái niệm: tùy cấu hình, các container có thể **chia sẻ một hoặc nhiều namespace** thay vì luôn có bộ namespace riêng.

| Cơ chế | Cái gì được tách biệt? | Điều gì **không** được đảm bảo? | Dấu hiệu kiểm tra |
|---|---|---|---|
| IPC namespace | System V shared memory, semaphore, message queue; POSIX message queue | Không tự tách mọi loại IPC như Unix socket qua filesystem hoặc POSIX shared memory qua mount | `/proc/self/ns/ipc`; `/proc/sysvipc/*` |
| UTS namespace | Hostname và NIS domain name | Không tách DNS, địa chỉ IP, port hoặc network namespace | `/proc/self/ns/uts`; `hostname`; `uname -n` |
| Cgroup namespace | Góc nhìn và gốc tương đối của phân cấp cgroup | Không tự áp đặt CPU/memory/PID limit, cũng không mặc định cấp quyền quản trị cgroup | `/proc/self/ns/cgroup`; `/proc/self/cgroup` |
| Cgroups (khác namespace) | Accounting, phân bổ và hạn chế CPU, bộ nhớ, PIDs, I/O… theo controller | Không tự tạo IPC/UTS namespace riêng | Các file controller trong `/sys/fs/cgroup` |

**Quy tắc nhớ:** *namespace định nghĩa tiến trình nhìn thấy gì; cgroups xác định tài nguyên được theo dõi và giới hạn ra sao*. Quyền truy cập thực tế còn phụ thuộc UID/GID, capabilities, mount, chính sách kernel và cấu hình runtime.

### 2.1. Một namespace được tạo, tham gia và nhận diện thế nào?

Ở cấp Linux, những API liên quan gồm:

- `clone(2)` hoặc `clone3(2)` tạo tiến trình và có thể yêu cầu tạo namespace mới.
- `unshare(2)` đưa tiến trình hiện tại vào namespace mới cho những loại hỗ trợ.
- `setns(2)` cho phép tham gia một namespace có sẵn khi đáp ứng các điều kiện quyền.
- `/proc/<pid>/ns/<type>` là liên kết biểu diễn namespace mà tiến trình thuộc về.

Các cờ lần lượt là `CLONE_NEWIPC`, `CLONE_NEWUTS` và `CLONE_NEWCGROUP`. Việc tạo/tham gia namespace thường đòi hỏi đặc quyền thích hợp (chẳng hạn `CAP_SYS_ADMIN` trong user namespace sở hữu namespace), tùy loại namespace và cấu hình kernel. Docker/containerd/CRI-O thường thực hiện công việc tạo namespace thay cho ứng dụng.

Ví dụ đầu ra:

~~~text
$ readlink /proc/self/ns/ipc
ipc:[4026532450]
$ readlink /proc/self/ns/uts
uts:[4026532451]
$ readlink /proc/self/ns/cgroup
cgroup:[4026532452]
~~~

Những con số chỉ là ví dụ. Hai tiến trình trên **cùng một kernel** có cùng định danh namespace của một loại khi các liên kết tương ứng trỏ đến cùng đối tượng namespace. Mỗi loại được so sánh độc lập. Không suy ra “container hoàn toàn cô lập” chỉ vì ba inode khác nhau: chúng vẫn có thể chia sẻ network, mount, volume hoặc quyền host.

## 3. IPC namespace: phạm vi giao tiếp giữa tiến trình

**Inter-Process Communication (IPC)** là tập các cơ chế mà tiến trình dùng để trao đổi dữ liệu và đồng bộ. Linux IPC namespace cô lập **System V IPC** và **POSIX message queues**.

### 3.1. Những đối tượng được cô lập

| Cơ chế | API khái niệm | Vai trò | IPC namespace tác động thế nào? |
|---|---|---|---|
| System V shared memory | `shmget`, `shmat`, `shmctl` | Nhiều tiến trình gắn một vùng bộ nhớ chung | Segment/identifier được quản lý trong từng IPC namespace |
| System V semaphore | `semget`, `semop`, `semctl` | Phối hợp truy cập tài nguyên chung | Bộ semaphore và key thuộc phạm vi IPC namespace |
| System V message queue | `msgget`, `msgsnd`, `msgrcv` | Trao đổi thông điệp qua queue | Queue/identifier chỉ hiển thị trong IPC namespace tương ứng |
| POSIX message queue | `mq_open`, `mq_send`, `mq_receive` | Queue có tên, mức ưu tiên và thuộc tính | Queue gắn với IPC namespace; view `/dev/mqueue` cần mount thích hợp |

Hai tiến trình **cùng IPC namespace** có thể tìm thấy cùng các đối tượng IPC kiểu này nếu có key/name tương ứng và **được cấp quyền truy cập**. Hai tiến trình ở hai IPC namespace khác nhau không dùng chung các đối tượng đó chỉ nhờ trùng key.

Các thông tin sau cũng mang tính IPC namespace:

- `/proc/sysvipc/shm`, `/proc/sysvipc/sem` và `/proc/sysvipc/msg`.
- Một số tham số System V IPC ở `/proc/sys/kernel`, ví dụ `shmmax`, `shmmni`, `msgmax` và `sem`.
- Các tham số POSIX message queue ở `/proc/sys/fs/mqueue`.

Khi một IPC namespace thực sự bị hủy, các đối tượng IPC nằm trong phạm vi đó được dọn theo cơ chế kernel. Trong thực tế, namespace có thể còn tồn tại khi có tham chiếu giữ nó sống, nên không nên dùng giả định “container dừng là mọi dữ liệu IPC lập tức được xóa” để thiết kế bảo mật dữ liệu.

### 3.2. Những cơ chế dễ nhầm với IPC namespace

Tên gọi IPC bao quát nhiều kỹ thuật giao tiếp, nhưng **IPC namespace không cô lập toàn bộ kỹ thuật IPC của Linux**:

- **POSIX shared memory** tạo bằng `shm_open` thường hiện diện trong filesystem dạng tmpfs ở `/dev/shm`. Phạm vi nhìn thấy của tên/tệp phụ thuộc **mount namespace, mount và quyền filesystem**, không chỉ IPC namespace.
- **POSIX named semaphores** trên Linux thường dựa vào đối tượng ở `/dev/shm`; vì vậy phải xem cả mount isolation.
- **Unix domain socket theo pathname** phụ thuộc đường dẫn và quyền trong filesystem/mount namespace; Unix socket thuộc **abstract socket namespace** lại liên quan đến network namespace.
- **TCP/UDP sockets** do network namespace và chính sách mạng điều chỉnh, không do IPC namespace.
- **Signals và quan sát PID** cần xét PID/user namespace và quyền; IPC namespace không tự ẩn tất cả tiến trình.

Ví dụ hai container có IPC namespace khác nhau nhưng cùng bind-mount một thư mục chứa socket file: chúng vẫn có thể giao tiếp nếu các namespace/cơ chế quyền khác cho phép. Vì thế, “`--ipc=private`” không đồng nghĩa “không thể có kênh giao tiếp nào giữa hai container”.

### 3.3. IPC namespace và bộ nhớ chia sẻ

Docker thường tạo mount `/dev/shm` riêng, dung lượng mặc định phổ biến là **64 MiB**, có thể điều chỉnh bằng `--shm-size`. Đây là kích thước vùng tmpfs dùng cho shared memory kiểu filesystem, **không phải** dung lượng tổng của IPC namespace và cũng không phải memory limit toàn container.

Ví dụ:

~~~bash
docker run --rm --ipc=private --shm-size=128m alpine:3.20 \
  sh -c 'df -h /dev/shm; readlink /proc/self/ns/ipc'
~~~

Ba câu hỏi khác nhau:

1. `--ipc=private`: tiến trình nằm trong IPC namespace riêng hay không?
2. `--shm-size=128m`: tmpfs `/dev/shm` được cấp kích thước tối đa bao nhiêu?
3. `--memory=256m`: container được giới hạn sử dụng bộ nhớ bằng cgroup ra sao?

Một hệ thống có thể dùng **cả ba cấu hình**, tùy nhu cầu. Tăng kích thước `/dev/shm` để sửa lỗi ứng dụng không tự tăng memory limit và không sửa tất cả lỗi liên quan đến shared memory.

### 3.4. Rủi ro khi chia sẻ IPC với host

Docker hỗ trợ các chế độ IPC như `private`, `shareable`, `container:<id>`, `host`; chế độ mặc định phụ thuộc daemon. Nếu cấu hình `--ipc=host`, tiến trình trong container tham gia IPC namespace của host. Trên Kubernetes, `spec.hostIPC: true` cho phép Pod chia sẻ IPC namespace của node.

Tác động có thể gồm:

- Tiến trình container nhìn thấy các đối tượng IPC của host thuộc cơ chế được namespace kiểm soát.
- Tên/key đối tượng có thể va chạm hoặc việc cấp tài nguyên IPC có thể ảnh hưởng workload khác.
- Quyền đọc/ghi vẫn chịu sự kiểm soát UID/GID, mode, capabilities và các cơ chế kernel khác; **chia sẻ namespace không tự động vượt mọi kiểm tra quyền**.
- Khi container bị chiếm quyền và có đặc quyền rộng, việc dùng chung IPC làm tăng phạm vi dữ liệu/tài nguyên có thể bị tác động.

Chỉ cho phép host IPC khi có lý do kỹ thuật đã được đánh giá, đã giới hạn quyền và có cơ chế kiểm soát cụ thể. Trong đa số workload ứng dụng thông thường, nên giữ IPC riêng.

## 4. UTS namespace: tên máy theo góc nhìn của tiến trình

UTS là viết tắt lịch sử từ **UNIX Time-Sharing System**. UTS namespace cô lập:

1. **Hostname** (tên node) được trả về bởi các API như `gethostname(2)`, `uname(2)`.
2. **NIS domain name** được thao tác qua `getdomainname(2)` và `setdomainname(2)`.

Khi tạo UTS namespace mới, ban đầu kernel sao chép giá trị hostname/domain name từ namespace tạo ra nó; thay đổi sau đó trong một namespace không tự lan sang namespace khác.

### 4.1. Hostname, domain name và DNS không phải một

| Khái niệm | Ví dụ | Cơ chế chi phối |
|---|---|---|
| Kernel hostname | `checkout-api-1` | UTS namespace |
| Kernel NIS domain name | Tên miền NIS lịch sử | UTS namespace |
| DNS name/FQDN | `checkout.default.svc.cluster.local` | DNS records, resolver, chính sách mạng và cấu hình Kubernetes |
| Địa chỉ IP/route | `10.244.1.20`, default route | Network namespace và mạng thực tế |
| `/etc/hosts`, `/etc/resolv.conf` | Ánh xạ tên và resolver config | File/mount do runtime/Kubernetes cung cấp |

Đổi hostname bằng UTS namespace **không** tự đổi địa chỉ IP, DNS records, quyền truy cập cluster, danh tính TLS certificate hay network policy. Lệnh như `hostname -d` có thể lấy thông tin liên quan đến DNS domain trong FQDN; đừng nhầm nó với NIS domain name mà UTS namespace cô lập.

Trong Kubernetes, hostname mà tiến trình bên trong Pod thấy thường được dẫn xuất từ tên Pod, hoặc từ `spec.hostname` nếu được đặt. `subdomain` và cấu hình DNS có thể tạo tên đầy đủ khi thỏa các điều kiện của cluster. Đây không phải bằng chứng về cách ly mạng.

### 4.2. Phạm vi bảo vệ và giới hạn

UTS namespace hữu ích để:

- Cho phép workload nhìn thấy hostname riêng để ghi log, đặt tên node nội bộ hoặc đáp ứng ứng dụng cũ.
- Giảm nguy cơ một tiến trình có quyền thay đổi hostname của host.
- Tách danh tính hostname nhìn thấy bên trong môi trường container.

Nhưng nó không:

- Cô lập network, filesystem hay tiến trình.
- Bảo vệ secret, certificate hoặc môi trường xác thực.
- Ngăn DNS poisoning, spoofing ở mạng hay kết nối đến dịch vụ bên ngoài.
- Tự áp đặt quyền gọi `sethostname`; khả năng thay đổi hostname còn phụ thuộc quyền/capabilities trong user namespace liên quan.

Docker mặc định sử dụng UTS namespace riêng cho container Linux; `--hostname` đặt tên cho container. Tùy cấu hình đặc quyền, chế độ `--uts=host` làm container dùng UTS namespace của host, tăng mức độ chia sẻ. Docker không cho kết hợp `--hostname` và `--uts=host`.

### 4.3. Ví dụ chẩn đoán hostname

~~~bash
docker run --rm --hostname app-a alpine:3.20 \
  sh -c 'hostname; uname -n; readlink /proc/self/ns/uts'
~~~

Kết quả `hostname` và `uname -n` thường đều là `app-a`; chuỗi UTS namespace inode thay đổi tùy lần chạy. Sự khác biệt về hostname giữa các container là bằng chứng về góc nhìn UTS, **không** chứng minh rằng hai container không thể giao tiếp qua mạng.

## 5. Cgroup namespace: ảo hóa đường dẫn phân cấp tài nguyên

Đây là phần dễ nhầm nhất: **cgroup namespace** và **cgroups** có tên giống nhau, nhưng thực hiện hai công việc khác nhau.

### 5.1. Cgroups là gì?

Control groups (**cgroups**) là cơ chế kernel dùng để tổ chức tiến trình thành nhóm, đo đạc và thực thi các chính sách quản lý tài nguyên. Tùy cgroup v1/v2 và cấu hình kernel/runtime, các controller hỗ trợ CPU, bộ nhớ, PIDs, I/O và những loại tài nguyên khác.

Ví dụ ý nghĩa của một số thiết lập Docker:

| Tùy chọn | Tác động thực tế | Phụ thuộc vào |
|---|---|---|
| `--cpus=0.5` | Đặt CPU quota tương đương khoảng nửa CPU theo chu kỳ | CPU controller |
| `--memory=128m` | Đặt mức tối đa bộ nhớ container sử dụng | Memory controller |
| `--pids-limit=64` | Giới hạn số task/PID trong cgroup của container | PIDs controller |
| `--cgroupns=private` | Cho container góc nhìn đường dẫn cgroup riêng | Cgroup namespace |

**Ba tùy chọn đầu là chính sách tài nguyên; tùy chọn cuối là chính sách về góc nhìn cgroup**. Bật cgroup namespace riêng mà không đặt limit không tự hạn chế CPU hoặc RAM.

### 5.2. Cgroup namespace ảo hóa điều gì?

Theo cơ chế Linux, một cgroup namespace tạo **gốc cgroup tương đối** cho tiến trình thành viên. Khi tiến trình đọc:

- `/proc/<pid>/cgroup`: đường dẫn membership được hiển thị tương đối với gốc của cgroup namespace nơi tiến trình đọc.
- `/proc/<pid>/mountinfo`: một số thông tin mount liên quan đến cgroup chịu ảnh hưởng của namespace.
- Các mount **mới** của cgroup filesystem có thể nhận gốc tương ứng với cgroup namespace.

Ví dụ minh họa với hệ thống **cgroup v2**:

~~~text
# Góc nhìn từ máy chủ (minh họa, đường dẫn phụ thuộc runtime):
0::/system.slice/docker-abcdef.scope

# Góc nhìn từ tiến trình nằm trong cgroup namespace riêng:
0::/
~~~

Trong cgroup v2, tiền tố `0::` biểu thị unified hierarchy và đường dẫn membership đứng sau dấu hai chấm. Trên cgroup v1, `/proc/self/cgroup` có thể có nhiều dòng dạng `hierarchy-ID:controllers:path`, nên **không** mặc định mọi hệ thống đều hiển thị `0::/`.

Các giá trị trên cho thấy *đường dẫn được ảo hóa*. Giới hạn tài nguyên thật vẫn do cgroup controllers và quyền ghi trên cgroupfs quyết định.

### 5.3. Vì sao cách ly góc nhìn cgroup có ích?

- **Hạn chế lộ cấu trúc host:** tiến trình không cần thấy tên đường dẫn cgroup tổ tiên hay bố cục runtime của node.
- **Đơn giản hóa môi trường container:** phần mềm bên trong nhìn thấy gốc cgroup nhất quán hơn khi chuyển giữa các host.
- **Hỗ trợ cô lập khi có mount và quyền phù hợp:** cgroupfs được mount/ủy quyền đúng có thể khiến tiến trình không truy cập được thư mục cgroup tổ tiên ngoài phạm vi cho phép.

Điểm quan trọng: cgroup namespace **không phải quyền root giả lập**, không tự cấp quyền ghi `/sys/fs/cgroup` và không thể thay chính sách giới hạn tài nguyên ở node. Quyền mount, capabilities, cgroup delegation và các mount có thể ghi đều ảnh hưởng mức bảo vệ thực tế.

### 5.4. Cgroup v1 và v2: đọc thông tin cho đúng

| Đặc điểm | Cgroup v1 | Cgroup v2 |
|---|---|---|
| Phân cấp | Có thể có nhiều hierarchy/controller | Unified hierarchy |
| `/proc/self/cgroup` | Nhiều dòng gắn controller và path | Thường có dòng `0::/path` |
| File CPU quota | Thường có `cpu.cfs_quota_us`, `cpu.cfs_period_us` | `cpu.max` |
| File memory limit | Thường có `memory.limit_in_bytes` | `memory.max` |
| File giới hạn PIDs | `pids.max` khi controller được mount | `pids.max` |

Trên cgroup v2, ví dụ:

~~~text
# cat /sys/fs/cgroup/cpu.max
50000 100000
# cat /sys/fs/cgroup/memory.max
134217728
# cat /sys/fs/cgroup/pids.max
64
~~~

`50000 100000` có nghĩa quota CPU 50.000 microsecond mỗi chu kỳ 100.000 microsecond, xấp xỉ **0,5 CPU** khi có tải; `134217728` byte là **128 MiB**. Một số file có thể hiển thị `max`, tức không có giới hạn tương ứng ở cấp cgroup đó. Đường dẫn và giá trị thực tế phụ thuộc cgroup v1/v2, runtime, hệ thống cgroup phân cấp và chính sách tài nguyên.

Nếu `/sys/fs/cgroup/cpu.max` không tồn tại, đừng vội kết luận container không có CPU limit. Hãy kiểm tra cgroup version, mount và đường dẫn controller được sử dụng.

## 6. Đặt ba namespace cạnh những cơ chế còn lại

~~~mermaid
flowchart LR
    R["Ứng dụng trong container"] --> IPC["IPC namespace<br/>System V IPC / POSIX mqueue"]
    R --> UTS["UTS namespace<br/>hostname / NIS domain"]
    R --> CGNS["Cgroup namespace<br/>đường dẫn cgroup tương đối"]
    R --> MNT["Mount namespace<br/>mount /dev/shm / cgroupfs"]
    R --> NET["Network namespace<br/>IP / route / socket network"]
    R --> PID["PID namespace<br/>góc nhìn PID"]
    R --> UID["User namespace + capabilities<br/>danh tính / quyền đặc biệt"]
    CGNS --> CG["Cgroup controllers<br/>CPU / RAM / PIDs / I/O"]
    MNT --> CG
~~~

Phân tích tình huống **“container A không thấy shared memory của container B”** phải hỏi cả:

1. Dữ liệu dùng System V shared memory hay POSIX shared memory ở `/dev/shm`?
2. IPC namespace có riêng không?
3. `/dev/shm` có mount riêng hay được bind-mount từ vùng chia sẻ?
4. Quyền UID/GID, mode file/IPC object và capabilities ra sao?
5. Các container thuộc cùng Pod hay Pod khác, có cấu hình host IPC không?

Tương tự, nếu một container nhìn thấy `0::/` thì mới chỉ biết nó nhìn đường dẫn cgroup theo một gốc nhất định, **chưa chứng minh** CPU của nó được giới hạn.

## 7. Thực hành A: quan sát ba namespace bằng Docker

### 7.1. Chuẩn bị

Yêu cầu Docker Engine chạy **Linux containers**, có thể là Linux host hoặc Docker Desktop sử dụng Linux VM. Hai container lab chỉ chạy `sleep`, không mở cổng mạng và không ghi dữ liệu lên root filesystem.

Lệnh trong ví dụ dùng cú pháp Docker CLI; các lệnh có dòng nối `\` thích hợp với shell Unix. Nếu dùng PowerShell, thực thi mỗi lệnh `docker run` trên **một dòng** hoặc dùng ký tự nối dòng của PowerShell.

Trước khi chạy, hãy hiểu:

- Mỗi container có IPC namespace riêng bằng `--ipc=private`.
- Mỗi container có cgroup namespace riêng bằng `--cgroupns=private`.
- Docker dùng UTS namespace riêng mặc định; `--hostname` cung cấp hostname khác nhau.
- `--network=none` bỏ kết nối mạng của container trong lab.
- `--memory`, `--cpus` và `--pids-limit` là giới hạn cgroups **khác** với cgroup namespace.

### 7.2. Tạo hai container tách biệt

~~~bash
docker run -d --rm --name ns-lab-a \
  --hostname lab-a \
  --ipc=private --cgroupns=private \
  --network=none --read-only --cap-drop=ALL \
  --security-opt no-new-privileges \
  --memory=128m --cpus=0.5 --pids-limit=64 \
  alpine:3.20 sleep 300

docker run -d --rm --name ns-lab-b \
  --hostname lab-b \
  --ipc=private --cgroupns=private \
  --network=none --read-only --cap-drop=ALL \
  --security-opt no-new-privileges \
  --memory=128m --cpus=0.5 --pids-limit=64 \
  alpine:3.20 sleep 300
~~~

Docker có thể cần tải image từ registry trước khi tạo container. Container `--network=none` không có mạng ứng dụng sau khi khởi chạy; thao tác pull image do Docker daemon xử lý. Hãy quan sát trước khi `sleep 300` kết thúc; nếu container đã dừng, khởi chạy lại từ các lệnh trên.

### 7.3. Đọc hostname và namespace inode

~~~bash
docker exec ns-lab-a sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts; readlink /proc/self/ns/cgroup'

docker exec ns-lab-b sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts; readlink /proc/self/ns/cgroup'
~~~

**Kết quả cần nhận diện:**

- Hostname trong A là `lab-a`, trong B là `lab-b`.
- Namespace inode của IPC, UTS, cgroup trong A khác B đối với từng loại namespace riêng.
- Các inode số được kernel cấp phát tại thời điểm chạy; không chép số cụ thể vào tài liệu cấu hình hay chính sách.

Hai container có định danh namespace khác nhau là bằng chứng chúng không thuộc cùng namespace của loại tương ứng. Điều đó chưa xác minh chính sách quyền, mount, volume hay tài nguyên.

### 7.4. Kiểm tra SysV IPC và cgroup paths

~~~bash
docker exec ns-lab-a sh -c 'cat /proc/sysvipc/shm; cat /proc/self/cgroup'
docker exec ns-lab-b sh -c 'cat /proc/sysvipc/shm; cat /proc/self/cgroup'
~~~

`/proc/sysvipc/shm` có thể chỉ có dòng tiêu đề nếu chưa tạo System V shared memory object. Không thấy đối tượng trong cả hai container **không tự chứng minh** rằng một đối tượng ở A vô hình với B; việc so sánh namespace inode ở bước trước mới chứng minh hai tiến trình ở hai IPC namespace khác nhau.

Trên cgroup v2 với private cgroup namespace, `/proc/self/cgroup` thường hiển thị `0::/`. Trên cgroup v1 hoặc môi trường mount khác, cách hiển thị có thể khác. Không dùng đường dẫn đó làm thước đo CPU limit.

### 7.5. Quan sát các giới hạn cgroups thực sự

Nếu Docker host dùng **cgroup v2**, đọc:

~~~bash
docker exec ns-lab-a sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/pids.max'
~~~

Theo các flags ở bước tạo container, bạn có thể thấy CPU quota tương đương 0,5 CPU, memory max khoảng 128 MiB và PIDs max là 64. Nếu file không tồn tại, kiểm tra phiên bản cgroups và cách runtime mount controllers; không sửa cgroupfs của host để ép kết quả lab.

### 7.6. Kiểm tra cấu hình Docker và dọn lab

~~~bash
docker inspect ns-lab-a --format '{{json .HostConfig.IpcMode}}'
docker inspect ns-lab-a --format '{{json .HostConfig.CgroupnsMode}}'
docker inspect ns-lab-a --format '{{json .HostConfig.Memory}}'

docker stop ns-lab-a ns-lab-b
~~~

`--rm` giúp Docker xóa container sau khi dừng. Nếu container đã tự dừng vì hết 300 giây, lệnh `docker stop` có thể trả về lỗi không tìm thấy; điều này không có nghĩa namespace đã bị chia sẻ hoặc bài thực hành thất bại.

## 8. Thực hành B: chia sẻ IPC có chủ đích giữa hai container

Để quan sát sự khác biệt giữa **private** và **shared**, ta có thể cho container thứ hai tham gia IPC namespace của container thứ nhất. Chỉ sử dụng tên container lab, **không dùng `--ipc=host`**.

~~~bash
docker run -d --rm --name ipc-lab-primary \
  --ipc=shareable --network=none --read-only --cap-drop=ALL \
  alpine:3.20 sleep 180

docker exec ipc-lab-primary readlink /proc/self/ns/ipc

docker run --rm --ipc=container:ipc-lab-primary \
  --network=none --read-only --cap-drop=ALL \
  alpine:3.20 readlink /proc/self/ns/ipc

docker stop ipc-lab-primary
~~~

Hai lệnh `readlink` của ví dụ phải trỏ đến cùng **IPC namespace inode** khi container chính còn hoạt động. Container thứ hai vẫn có thể ở UTS, PID, network và cgroup namespace khác. Chia sẻ IPC không đồng nghĩa chia sẻ tất cả đặc tính container.

**Bài học bảo mật:** nếu hai container có cùng IPC namespace, System V IPC/POSIX message queues của chúng có thể thuộc chung không gian định danh. Chia sẻ có thể có lý do nghiệp vụ, nhưng cần xét quyền IPC objects, secret, vòng đời và khả năng một container không tin cậy tác động container còn lại.

## 9. Kubernetes: khác biệt giữa Pod và container

### 9.1. Các namespace thường được chia sẻ trong Pod

Kubernetes dùng **Pod** làm đơn vị triển khai. Các container trong **cùng một Pod** cùng tham gia môi trường mạng của Pod và có thể giao tiếp bằng các cơ chế IPC như System V semaphore hoặc POSIX shared memory theo các điều kiện mount/quyền phù hợp. Chúng cũng quan sát hostname của Pod theo cấu hình runtime.

Vì vậy:

- Hai container trong cùng Pod có thể dùng chung phạm vi IPC để phối hợp.
- Hai Pod khác nhau thông thường không có chung OS-level IPC nếu không có cấu hình đặc biệt.
- PID namespace **không mặc nhiên luôn được chia sẻ** giữa các container trong Pod; `shareProcessNamespace` là một cấu hình riêng.
- Cgroup namespace là cấu hình phụ thuộc kubelet/runtime/node; không nên suy luận cgroup namespace giống hoặc khác nhau chỉ từ việc hai container thuộc cùng Pod.

Khi cần cách ly mạnh giữa các thành phần có mức độ tin cậy khác nhau, **đặt chúng vào các Pod khác nhau và áp quyền, mạng, tài nguyên thích hợp** thường rõ ràng hơn là cố dùng chung một Pod rồi kỳ vọng mọi cơ chế IPC đã được cô lập.

### 9.2. Ví dụ Pod hai container cùng hostname và IPC

Ví dụ sau tạo Pod trong namespace lab. Các image/version minh họa cần được thay bằng image được tổ chức phê duyệt và pin digest ở môi trường triển khai thật.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: namespace-demo
  namespace: isolation-lab
spec:
  hostIPC: false
  hostname: demo-host
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: first
      image: alpine:3.20
      command: ["sh", "-c", "sleep 600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: "50m", memory: "16Mi"}
        limits: {cpu: "200m", memory: "64Mi"}
    - name: second
      image: alpine:3.20
      command: ["sh", "-c", "sleep 600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: "50m", memory: "16Mi"}
        limits: {cpu: "200m", memory: "64Mi"}
~~~

Lưu manifest thành `namespace-demo.yaml` trong **máy thực hành**. Đây là tệp lab mà học viên tự tạo trong môi trường riêng; nội dung bài học đang được biên soạn không tạo tệp nào khác.

~~~bash
kubectl create namespace isolation-lab
kubectl apply -f namespace-demo.yaml
kubectl -n isolation-lab wait --for=condition=Ready pod/namespace-demo --timeout=90s

kubectl -n isolation-lab exec namespace-demo -c first -- sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts'
kubectl -n isolation-lab exec namespace-demo -c second -- sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts'
~~~

Quan sát:

1. Hai container nhìn thấy `demo-host` là hostname của Pod.
2. Trên cấu hình Pod/runtime thông thường, hai container trong cùng Pod chia sẻ IPC và UTS theo phạm vi Pod; so sánh inode để xác nhận thực tế ở cluster bạn.
3. Dù cùng IPC, mỗi container vẫn có security context, resource requests/limits và vòng đời tiến trình riêng.

Sau khi hoàn tất, xóa Pod và namespace **chỉ nếu namespace này được tạo riêng cho bài lab**:

~~~bash
kubectl delete -f namespace-demo.yaml
kubectl delete namespace isolation-lab
~~~

Nếu namespace đã tồn tại trước lab và chứa workload khác, **không chạy lệnh xóa namespace**. Điều chỉnh tên namespace phù hợp và dọn đúng những đối tượng tự tạo.

### 9.3. Cấu hình Kubernetes nào liên quan?

| Trường/cơ chế | Ý nghĩa | Cần tránh nhầm |
|---|---|---|
| `spec.hostIPC` | Nếu true, Pod dùng IPC namespace của host; mặc định thông thường là false | Không phải tùy chọn cấu hình hostname |
| `spec.hostname` | Đặt hostname bên trong Pod | Không tạo DNS record một cách vô điều kiện |
| `spec.subdomain` | Phối hợp với DNS/service theo quy tắc Kubernetes | Không phải NIS domain name |
| `spec.hostNetwork` | Cho Pod dùng network namespace của host | Không đồng nghĩa tự bật host IPC/UTS |
| `spec.shareProcessNamespace` | Chia sẻ PID namespace giữa container trong Pod | Không phải IPC namespace |
| `securityContext` | User, quyền, seccomp và các bảo vệ container/Pod | Không thay cho cgroup limit |
| `resources.requests/limits` | Scheduling và quản lý CPU, memory, v.v. | Không phải “cgroup namespace configuration” |
| Runtime/kubelet cgroup settings | Xác định cgroup layout và cách runtime tạo namespace | Không có một trường PodSpec tiêu chuẩn phổ quát tên `cgroupNamespace` để đặt như `hostIPC` |

Pod Security Standards ở mức **Baseline/Restricted** hạn chế các chia sẻ host namespace nguy hiểm, bao gồm `hostIPC: true`. Tổ chức có thể thực thi chúng qua Pod Security Admission và/hoặc admission policy khác.

## 10. Mô hình đe dọa cho IPC, UTS và cgroup namespace

### 10.1. Các tài sản và ranh giới quan trọng

| Tài sản | Ranh giới cần bảo vệ | Hậu quả nếu cấu hình sai |
|---|---|---|
| Dữ liệu/chốt đồng bộ System V IPC | Container/Pod ↔ host hoặc workload khác | Lộ dữ liệu theo quyền, nhiễu đồng bộ, va chạm key/identifier |
| Shared memory filesystem | Mount riêng ↔ shared volume | Đọc/ghi trái phép qua mount dùng chung |
| Hostname host | UTS namespace riêng ↔ UTS host | Ứng dụng có quyền có thể tác động hostname của host |
| Cấu trúc cgroup host | Cgroup namespace + mount cgroupfs | Lộ đường dẫn tổ tiên hoặc tăng khả năng tác động cgroup ngoài phạm vi |
| CPU/RAM/PIDs của node | Cgroup controllers / chính sách quota | Noisy neighbor, cạn tài nguyên, OOM hoặc từ chối dịch vụ |
| Danh tính/kết nối mạng | Network namespace, DNS, quyền | Tên máy riêng gây hiểu nhầm về mạng hoặc xác thực |

### 10.2. Kịch bản 1: Pod bị cấp hostIPC không cần thiết

Một Pod phân tích dữ liệu vốn chỉ cần IPC trong Pod được cấu hình `hostIPC: true`. Khi ứng dụng bị khai thác, kẻ tấn công có thêm khả năng quan sát hoặc tương tác với các System V IPC objects trên host **nếu quyền của tiến trình cho phép**. Một workload lỗi cũng có thể gây va chạm key hoặc làm cạn quota đối tượng IPC dùng chung.

**Kiểm soát:** bắt buộc `hostIPC: false` theo chính sách, review ngoại lệ, giới hạn UID/GID và capabilities, dùng AppArmor/SELinux và các chính sách runtime phù hợp. Tránh thiết kế kênh chia sẻ dữ liệu nhạy cảm dựa vào quyền rộng của host IPC.

### 10.3. Kịch bản 2: hostname riêng bị hiểu nhầm là “máy riêng”

Đội vận hành nhìn thấy `api-prod` trong container và kết luận nó được cô lập khỏi mạng/host. Nhưng Pod có thể vẫn mount hostPath nhạy cảm, chạy privileged hoặc dùng network namespace của host. Hostname riêng chỉ thể hiện **góc nhìn UTS**.

**Kiểm soát:** xác định đầy đủ namespace, mount, quyền kernel, network, user/service account. Không dùng hostname làm bằng chứng xác thực hoặc chứng minh ranh giới an toàn của workload.

### 10.4. Kịch bản 3: cgroup namespace riêng nhưng không có limits

Một container có `--cgroupns=private` và nhìn thấy `0::/`. Nhóm vận hành cho rằng container đã bị giới hạn CPU/RAM. Trong thực tế, nếu thiếu quota thích hợp, tiến trình có thể tiêu thụ tài nguyên quá mức và ảnh hưởng node.

**Kiểm soát:** cấu hình requests/limits, namespace quota, theo dõi CPU throttling/OOM/PID pressure, xác minh file controller thật. Cgroup namespace không tự thực thi resource limit.

### 10.5. Kịch bản 4: cgroupfs được mount có thể ghi với quyền quá rộng

Một container được cấp quyền cao và nhìn thấy cgroupfs host có thể ghi. Việc dùng cgroup namespace riêng **không bảo đảm** nó không tác động đến cgroup ngoài phạm vi, nhất là khi mount, quyền sở hữu hoặc delegation sai.

**Kiểm soát:** không bind-mount cgroupfs host theo chế độ ghi cho workload thông thường, tránh privileged/`CAP_SYS_ADMIN` không cần thiết, sử dụng cơ chế delegation chính thức khi có yêu cầu hợp pháp, và duy trì các giới hạn theo phân cấp cgroup.

### 10.6. Ma trận phòng thủ theo giai đoạn DevSecOps

| Giai đoạn | Kiểm soát | Bằng chứng |
|---|---|---|
| Build image | Không nhúng secret, base image đã đánh giá, giảm package/đặc quyền mặc định | Kết quả scan, SBOM, provenance, image digest |
| Registry | Quyền push/pull tối thiểu, tag protection, chữ ký và quy tắc xác minh | Audit registry, chữ ký/attestation |
| Admission Kubernetes | Cấm hostIPC trừ ngoại lệ, kiểm soát privileged/hostPath, resources, user | Pod Security Admission/admission logs |
| Runtime | IPC/UTS/cgroup namespaces phù hợp, cgroups limits, seccomp, capabilities | Docker inspect, Pod spec, container/runtime metadata |
| Vận hành | Cảnh báo IPC object bất thường, sửa hostname không được phép, CPU/PID/OOM pressure | Audit, events, metrics, runtime alerts |
| Ứng phó | Cô lập workload, thu hồi token, điều tra mount/namespace và triển khai image sạch | Timeline, Pod UID, container ID, image digest |

Một security control chỉ có ý nghĩa khi **được áp và được xác minh**. Chẳng hạn, thiết kế nói “cấm hostIPC” nhưng không có admission policy hoặc quy trình kiểm tra thì vẫn có thể bị cấu hình sai lúc deploy.

## 11. Những lỗi và cách chẩn đoán

| Triệu chứng | Câu hỏi chẩn đoán | Lệnh/bằng chứng |
|---|---|---|
| Hai container không trao đổi được System V shared memory | Chúng có cùng IPC namespace và đúng quyền IPC object không? | `readlink /proc/self/ns/ipc`, `/proc/sysvipc/shm`, UID/GID |
| Ứng dụng báo “No space left on device” khi dùng shared memory | `/dev/shm` có đủ dung lượng/inode không; đang dùng mount nào? | `df -h /dev/shm`, `df -i /dev/shm`, mounts, `--shm-size` |
| Hostname trong container không đúng mong muốn | UTS namespace riêng hay đang dùng hostname do runtime/Pod đặt? | `hostname`, `uname -n`, Docker inspect / Pod YAML |
| DNS truy vấn lỗi dù hostname đã đặt | Resolver và network có đúng không? | `/etc/resolv.conf`, DNS logs, Service/EndpointSlice, network policy |
| Container thấy đường dẫn cgroup host | Cgroup namespace đang ở chế độ host; mount cgroupfs có đúng không? | `readlink /proc/self/ns/cgroup`, `/proc/self/cgroup`, inspect runtime |
| Container dùng quá nhiều CPU dù cgroup namespace riêng | CPU quota/controller có được cấu hình không? | `cpu.max` hoặc file cgroup v1, CPU usage/throttling |
| Container bị OOMKilled | Memory limit, working set và exit reason là gì? | `kubectl describe pod`, events, `memory.max`, metrics |
| Pod bị từ chối khi yêu cầu hostIPC | Admission hoặc Pod Security Standard nào đang áp? | API error, namespace policy, admission audit |

### Cảnh báo về cách đọc inode namespace

Namespace inode chỉ có ý nghĩa khi so sánh các tiến trình sống **trên cùng kernel tại thời điểm quan sát**. Docker Desktop trên Windows/macOS dùng Linux VM nên không thể so sánh trực tiếp inode namespace trong container với namespace của hệ điều hành desktop. Khi namespace bị hủy, inode number có thể được kernel tái sử dụng; không dùng nó làm định danh nghiệp vụ lâu dài.

## 12. Tình huống tự kiểm tra

**Tình huống 1.** Hai container có IPC namespace khác nhau, nhưng vẫn trao đổi dữ liệu qua Unix socket ở một thư mục bind-mount chung. Có mâu thuẫn với IPC isolation không?

**Gợi ý:** Không. IPC namespace chỉ cô lập những cơ chế IPC được định nghĩa cho nó; socket theo pathname phụ thuộc filesystem/mount và quyền, còn abstract Unix sockets phụ thuộc network namespace.

**Tình huống 2.** Một Pod có hai container. Cả hai in cùng hostname và dùng được cùng System V semaphore. Có phải chúng đã dùng chung toàn bộ PID namespace và CPU quota?

**Gợi ý:** Không. Pod có thể chia sẻ IPC/UTS, nhưng PID namespace và các resource limits có phạm vi/cấu hình riêng. Phải đọc `shareProcessNamespace` và resource settings.

**Tình huống 3.** Container nhìn thấy `0::/` khi đọc `/proc/self/cgroup`. Người quản trị khẳng định container bị giới hạn 1 CPU. Cần thêm bằng chứng gì?

**Gợi ý:** Kiểm tra CPU controller và quota thực tế (ví dụ `cpu.max` trên cgroup v2), Docker `HostConfig` hoặc Kubernetes limits; `0::/` chỉ mô tả membership path.

**Tình huống 4.** Ứng dụng ML báo không đủ shared memory. Team tăng `--memory` từ 512 MiB lên 1 GiB nhưng lỗi vẫn còn. Điều gì có thể bị bỏ sót?

**Gợi ý:** Vùng tmpfs `/dev/shm` có thể vẫn nhỏ; cần xem `--shm-size`, mounts, inode và cách ứng dụng sử dụng IPC/POSIX shared memory.

**Tình huống 5.** Một Pod không dùng Kubernetes API nhưng có `hostIPC: true`, service account được mount tự động và quyền Linux rộng. Hãy đề xuất ba thay đổi giảm rủi ro.

**Gợi ý:** Không chia sẻ IPC host; đặt `automountServiceAccountToken: false`; chạy non-root, giảm capabilities, `allowPrivilegeEscalation: false` và seccomp; bổ sung policy/admission để duy trì cấu hình.

**Tình huống 6.** Một tiến trình đổi được hostname bên trong container nhưng hostname node không đổi. Điều đó minh họa điều gì? Có chứng minh container không thể đọc secret qua hostPath không?

**Gợi ý:** UTS namespace tách hostname. Không chứng minh an toàn cho hostPath hoặc secret; cần đánh giá mount và quyền riêng.

## 13. Checklist trước khi triển khai

- [ ] Xác định lý do thực sự cần chia sẻ System V IPC/POSIX mqueue giữa các tiến trình hoặc container.
- [ ] Kiểm tra Docker IPC mode hoặc Kubernetes `hostIPC`; không dùng host IPC khi không có ngoại lệ được phê duyệt.
- [ ] Xác định nơi dùng POSIX shared memory `/dev/shm` và thiết kế mount, quyền cùng kích thước phù hợp.
- [ ] Kiểm tra UTS mode/hostname và phân biệt hostname với DNS/service discovery.
- [ ] Không suy luận mức cô lập của network/PID/mount từ hostname riêng.
- [ ] Kiểm tra cgroup namespace thực tế của runtime; tránh lộ không cần thiết đường dẫn cgroup host.
- [ ] Áp CPU/memory/PID và ephemeral-storage limits/requests theo dữ liệu vận hành; không dùng cgroup namespace thay limits.
- [ ] Tránh privileged/`CAP_SYS_ADMIN`, hostPath và mount cgroupfs có thể ghi nếu workload không cần.
- [ ] Dùng non-root, seccomp, drop capabilities và các chính sách AppArmor/SELinux phù hợp.
- [ ] Giới hạn service account/RBAC, secret và egress; cấu hình Pod Security Admission/admission policy.
- [ ] Giám sát CPU/memory/OOM/PID, IPC objects, sự kiện Pod và thay đổi bất thường của tiến trình.
- [ ] Khi có sự cố, truy vết Pod UID/container ID, image digest, runtime configuration, namespace và tài nguyên thực tế.

## 14. Tài liệu tham khảo

Các nguồn tài liệu gốc hữu ích để đối chiếu phiên bản kernel, Docker và Kubernetes:

1. Linux man-pages — [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): các loại namespace và API liên quan.
2. Linux man-pages — [ipc_namespaces(7)](https://man7.org/linux/man-pages/man7/ipc_namespaces.7.html): phạm vi System V IPC và POSIX message queues.
3. Linux man-pages — [uts_namespaces(7)](https://man7.org/linux/man-pages/man7/uts_namespaces.7.html): hostname và NIS domain name.
4. Linux man-pages — [cgroup_namespaces(7)](https://man7.org/linux/man-pages/man7/cgroup_namespaces.7.html): ảo hóa gốc và đường dẫn cgroup.
5. Docker Docs — [docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--ipc`, `--uts`, `--cgroupns` và giới hạn tài nguyên.
6. Kubernetes Docs — [Pods](https://kubernetes.io/docs/concepts/workloads/pods/): mô hình chia sẻ tài nguyên giữa các container trong Pod.
7. Kubernetes Docs — [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): hạn chế chia sẻ host namespaces và cấu hình rủi ro.
8. Linux kernel documentation — [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): semantics của các cgroup controllers và file giao diện.

## 15. Ghi nhớ

**IPC namespace** xác định phạm vi các đối tượng System V IPC/POSIX message queues; **UTS namespace** xác định hostname và NIS domain name được nhìn thấy; **cgroup namespace** xác định góc nhìn tương đối về phân cấp cgroup. **Cgroups** mới là cơ chế kế toán và giới hạn CPU/RAM/PID/I/O. Tách biệt những khái niệm này giúp đọc đúng cấu hình, chọn đúng giải pháp cho lỗi ứng dụng và tránh tin nhầm rằng một namespace riêng tự động bảo vệ mọi tài nguyên.

Trong DevSecOps container security, bảo mật không dừng ở việc bật ba namespace. Hãy đánh giá toàn bộ ranh giới **image → registry → Pod/runtime → kernel → workload đang chạy**, kiểm soát đặc quyền, mount, secrets và quyền Kubernetes, đặt giới hạn tài nguyên, giám sát hành vi và lưu đủ bằng chứng để ứng phó khi một lớp bị vượt qua.
