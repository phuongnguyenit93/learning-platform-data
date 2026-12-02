# Tiến trình Linux, cây tiến trình và mối liên hệ với container

Trong chương **Cơ chế cô lập bằng Linux namespaces và cgroups**, bài học này giải thích cách Linux tạo, quản lý và liên kết các tiến trình, sau đó kết nối những khái niệm đó với cách container hoạt động. Container không phải một máy tính nhỏ có kernel riêng. Về bản chất, nó là một hoặc nhiều tiến trình Linux chạy trên kernel của host, được cung cấp góc nhìn cô lập bằng namespaces và được quản lý tài nguyên bằng cgroups.

Đây là nền tảng của module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS`: người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành build, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Muốn hiểu container thực sự làm gì, trước hết cần hiểu tiến trình mà kernel đang quản lý.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích tiến trình Linux, PID, PPID, thread và cây tiến trình.
- Mô tả vòng đời cơ bản của tiến trình từ khi được tạo đến khi kết thúc và được thu hồi trạng thái.
- Phân biệt tiến trình mồ côi (orphan) với tiến trình zombie.
- Giải thích PID namespace tạo góc nhìn PID riêng cho container như thế nào.
- Nhận diện vai trò đặc biệt của tiến trình PID 1 trong container và tác động đến signal, child process.
- Liên hệ container runtime, namespaces và cgroups với tiến trình ứng dụng thực tế.
- Dùng các lệnh Linux để quan sát tiến trình trên host và bên trong container.

## 1. Tiến trình Linux là gì?

Tiến trình (process) là một thực thể chương trình đang được kernel quản lý để thực thi. Một tiến trình có không gian địa chỉ ảo, trạng thái thực thi, thông tin định danh, quyền truy cập, các file descriptor đang mở và những tài nguyên liên quan khác. Kernel lập lịch cho các luồng thực thi của tiến trình trên CPU và quản lý việc truy cập bộ nhớ, thiết bị, filesystem cũng như các dịch vụ hệ thống.

Khi một chương trình được khởi chạy, hệ điều hành tạo một tiến trình với PID (Process ID). PID là số định danh tiến trình trong một PID namespace. Trên hệ thống Linux thông thường, người dùng thường quan sát PID trong PID namespace ban đầu của host.

Một số thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa |
|---|---|
| PID | Định danh tiến trình trong PID namespace đang quan sát |
| PPID | PID của tiến trình cha trong cùng góc nhìn namespace |
| UID/GID | Danh tính user và group dùng để kiểm soát quyền |
| State | Trạng thái hiện tại như running, sleeping, stopped hoặc zombie |
| Command | Chương trình và các đối số được dùng để khởi chạy |
| File descriptors | Các tham chiếu đến file, socket, pipe và tài nguyên I/O đang mở |
| Namespaces | Các góc nhìn cô lập về PID, network, mount, user và các tài nguyên khác |
| Cgroups | Nhóm và kiểm soát việc sử dụng tài nguyên như CPU, memory và I/O |

PID không phải định danh toàn cục vĩnh viễn. Sau khi tiến trình kết thúc và được thu hồi, PID có thể được tái sử dụng. Vì vậy, khi điều tra sự cố, cần kết hợp PID với thời điểm, command, parent, container hoặc cgroup liên quan.

## 2. Chương trình, tiến trình và thread

**Chương trình (program)** là mã và dữ liệu được lưu trong filesystem, ví dụ `/usr/bin/nginx`. **Tiến trình** là một lần thực thi chương trình với trạng thái và tài nguyên riêng. Một file thực thi có thể được chạy nhiều lần để tạo nhiều tiến trình khác nhau.

Một tiến trình có thể gồm một hoặc nhiều **thread** (luồng). Các thread trong cùng một tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên tiến trình, nhưng mỗi thread có ngăn xếp, trạng thái CPU và định danh task riêng. Trong Linux, kernel quản lý các thực thể thực thi thông qua task; thread được tạo với các cờ `clone()` để chia sẻ một số tài nguyên với thread khác.

Ví dụ, một web server có thể chạy một tiến trình chính và tạo nhiều thread để xử lý request. Công cụ quan sát có thể hiển thị thread như các dòng riêng, tùy tùy chọn. Vì vậy số dòng trong `ps` không phải lúc nào cũng bằng số ứng dụng hay số container.

Một số lệnh hữu ích:

```bash
# Liệt kê tiến trình theo định dạng đầy đủ
ps -ef

# Hiển thị cây tiến trình
pstree -p

# Xem PID, PPID, trạng thái và command
ps -eo pid,ppid,stat,user,comm,args --sort=ppid

# Hiển thị thread của một tiến trình
ps -T -p 1234

# Xem thông tin tiến trình từ procfs
cat /proc/1234/status
```

Trong các ví dụ, thay `1234` bằng PID thực tế. `pstree` có thể cần cài thêm gói tiện ích trên một số bản phân phối.

## 3. Cách Linux tạo và kết thúc tiến trình

Trên Unix-like systems, tiến trình mới thường được tạo bằng họ system call như `fork()`, `vfork()` hoặc `clone()`. Tiến trình con ban đầu kế thừa hoặc chia sẻ một số trạng thái với tiến trình cha theo cơ chế được dùng. Sau đó, tiến trình thường gọi `execve()` để thay chương trình đang chạy bằng một executable mới.

Mô hình phổ biến trong shell:

1. Shell đang chạy với một PID.
2. Khi người dùng gõ lệnh, shell tạo tiến trình con.
3. Tiến trình con gọi `execve()` để chạy chương trình được yêu cầu.
4. Shell có thể chờ tiến trình con kết thúc bằng `wait()` hoặc `waitpid()`, hoặc trả prompt ngay nếu lệnh chạy nền.
5. Khi tiến trình con kết thúc, kernel lưu trạng thái kết thúc cho đến khi tiến trình cha thu hồi bằng thao tác wait.

```mermaid
flowchart TD
    A[Shell process] -->|fork/clone| B[Child process]
    B -->|execve| C[Program running]
    C -->|exit/_exit| D[Exited child state]
    D -->|wait/waitpid| E[Status collected]
    A -->|wait/waitpid| E
```

`fork()` tạo tiến trình con dựa trên tiến trình gọi; `execve()` thay thế image chương trình của tiến trình hiện tại, không tạo PID mới. Đây là điểm quan trọng: khi shell chạy một lệnh, tiến trình con thường giữ PID được tạo lúc fork dù chương trình thực thi đã thay đổi.

Tiến trình kết thúc có thể trả về exit status. Giá trị này giúp tiến trình cha hoặc shell biết kết quả thực thi. Theo quy ước shell, exit code `0` thường biểu thị thành công, còn giá trị khác `0` thường biểu thị lỗi hoặc một trạng thái đặc biệt do chương trình định nghĩa.

## 4. Cây tiến trình và quan hệ cha-con

Các tiến trình Linux có quan hệ cha-con. Tiến trình tạo ra tiến trình khác được gọi là parent; tiến trình được tạo là child. Quan hệ này hình thành cây tiến trình, với các tiến trình hệ thống ở gốc và các tiến trình ứng dụng ở các nhánh bên dưới.

Trên hệ thống Linux, tiến trình khởi tạo userspace thường là PID 1 trong PID namespace ban đầu. Tùy bản phân phối và cách khởi động, PID 1 có thể là `systemd`, `init` hoặc một chương trình init khác. Nó khởi chạy hoặc quản lý các dịch vụ và có vai trò tiếp nhận những tiến trình mồ côi cần được reparent.

Ví dụ minh họa:

```text
PID 1  systemd
  ├─ PID 700  sshd
  │    └─ PID 910  sshd: user session
  │         └─ PID 940  bash
  │              └─ PID 1010 sleep 300
  ├─ PID 820  containerd
  │    └─ PID 860 container-shim
  │         └─ PID 900 app
  └─ PID 1000 cron
```

Đây chỉ là ví dụ rút gọn; PID thực tế và cấu trúc tiến trình phụ thuộc hệ thống. Trên máy dùng systemd, có thể xem cây tiến trình bằng `systemd-cgls` để hiểu thêm cách systemd nhóm dịch vụ theo cgroup.

Quan hệ parent-child có ý nghĩa trong việc quản lý vòng đời. Parent có thể chờ child kết thúc và thu hồi trạng thái. Nếu parent kết thúc trước child, child trở thành orphan và cần được gán cho một tiến trình có trách nhiệm nhận nuôi.

### Tiến trình mồ côi (orphan)

Orphan là tiến trình còn chạy nhưng tiến trình cha đã kết thúc. Kernel sẽ gán lại tiến trình mồ côi cho một tiến trình phù hợp để nó có thể được quản lý và thu hồi trạng thái khi kết thúc. Thông thường đó là tiến trình init của PID namespace tương ứng; nếu có một child subreaper được đăng ký trong cây tiến trình, tiến trình đó có thể nhận nuôi trước.

Orphan không nhất thiết là lỗi. Một số chương trình daemon hóa hoặc mô hình supervisor có thể tạo tiến trình con tồn tại lâu hơn parent ban đầu. Điều quan trọng là trong mỗi cây tiến trình phải có tiến trình có trách nhiệm thu hồi trạng thái kết thúc của child.

### Tiến trình zombie

Zombie là tiến trình đã kết thúc nhưng parent chưa gọi `wait()` hoặc `waitpid()` để thu hồi trạng thái kết thúc. Tiến trình zombie không còn thực thi mã và không tiếp tục tiêu thụ CPU như một tiến trình đang chạy, nhưng vẫn giữ một entry trong bảng tiến trình cùng một ít thông tin để parent đọc exit status.

Zombie thường hiển thị trạng thái `Z` trong `ps`. Nếu parent không thu hồi trạng thái, zombie có thể tồn tại lâu và làm cạn PID hoặc giới hạn số process trong trường hợp có nhiều zombie. Cách xử lý đúng thường là sửa parent để gọi wait, gửi tín hiệu phù hợp hoặc khởi động lại supervisor theo quy trình. Gửi `SIGKILL` trực tiếp đến zombie không giải quyết được vì tiến trình đó đã kết thúc; cần xử lý parent đang giữ trạng thái của nó.

## 5. PID namespace tạo góc nhìn PID riêng cho container

Linux namespace là cơ chế cô lập góc nhìn của tiến trình đối với một số tài nguyên hệ thống. PID namespace tạo không gian định danh tiến trình riêng. Một tiến trình có thể có PID khác nhau khi được quan sát từ các PID namespace lồng nhau.

Ví dụ:

```text
Host PID namespace
  PID 1      systemd
  PID 2400   container runtime shim
  PID 2410   container init / app
  PID 2411   worker process

Container PID namespace
  PID 1      app
  PID 2      worker process
```

Tiến trình `app` có thể có PID `2410` khi được quan sát từ host, nhưng có PID `1` bên trong PID namespace của container. Tiến trình worker có thể có PID `2411` trên host và PID `2` bên trong container. Đây là cùng các tiến trình, được nhìn qua hai namespace khác nhau.

PID namespace có tính phân cấp. Tiến trình trong namespace con vẫn có thể được quan sát từ namespace cha theo PID mà namespace cha gán. Ngược lại, tiến trình trong namespace con thường không nhìn thấy các tiến trình chỉ tồn tại trong namespace cha hoặc namespace ngang hàng. Namespace cha có thể gửi tín hiệu đến tiến trình trong namespace con theo các quy tắc quyền và signal của Linux.

Một tiến trình có thể thuộc nhiều PID namespace lồng nhau theo một danh tính PID ở mỗi cấp. Trường `NSpid` trong `/proc/PID/status` giúp quan sát dãy PID theo các namespace từ góc nhìn phù hợp. Ví dụ:

```bash
grep -E '^(Name|Pid|PPid|NSpid):' /proc/2410/status
```

`NSpid` có thể hiển thị nhiều giá trị, từ PID trong namespace quan sát hiện tại đến PID ở namespace con sâu nhất. Kết quả cụ thể phụ thuộc vị trí namespace mà lệnh đang đọc `/proc`.

## 6. PID 1 bên trong container có vai trò đặc biệt

Trong PID namespace mới, tiến trình đầu tiên được tạo thường nhận PID 1 và đóng vai trò init của namespace đó. Trong container, tiến trình chính được cấu hình qua `ENTRYPOINT` và `CMD` của image hoặc lệnh override khi chạy container thường trở thành PID 1 trong namespace container.

Ví dụ Dockerfile:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
CMD ["sh", "-c", "while true; do sleep 30; done"]
```

Khi chạy image này, shell được khởi chạy có thể là tiến trình PID 1 trong container. Nếu shell sinh `sleep` làm child, shell có trách nhiệm thu hồi trạng thái của child khi nó kết thúc.

PID 1 có một số hành vi đặc biệt trong Linux:

- Nó là tiến trình init của PID namespace và có trách nhiệm nhận nuôi orphan trong namespace khi không có subreaper phù hợp khác.
- Cần xử lý signal một cách có chủ đích. PID 1 không nhất thiết tuân theo hành vi mặc định kết thúc của một số signal giống tiến trình thông thường; ứng dụng nên cài signal handler hoặc dùng init nhỏ làm tiến trình trung gian.
- Nó cần thu hồi child đã kết thúc bằng `wait()`/`waitpid()` để tránh zombie tích tụ.
- Khi tiến trình PID 1 của PID namespace kết thúc, kernel sẽ chấm dứt các tiến trình còn lại trong namespace đó; container thường được xem là đã dừng.

Vì thế, chạy trực tiếp một ứng dụng làm PID 1 có thể phù hợp nếu ứng dụng xử lý signal và child process đúng cách. Nếu ứng dụng không làm việc đó, có thể dùng init nhỏ như `tini` hoặc tùy chọn `--init` của Docker để chuyển tiếp signal và thu hồi zombie.

### Signal và lệnh dừng container

Khi thực hiện `docker stop`, Docker gửi signal dừng (mặc định thường là `SIGTERM`, có thể thay đổi theo cấu hình image hoặc tùy chọn) đến tiến trình chính của container, sau đó chờ khoảng grace period. Nếu tiến trình vẫn chưa dừng, Docker gửi `SIGKILL` để kết thúc. Podman có cơ chế dừng tương tự với tùy chọn signal và thời gian chờ.

Ứng dụng chạy ở PID 1 nên bắt signal dừng, hoàn tất công việc cần thiết, đóng kết nối và kết thúc trong thời gian cho phép. Nếu image dùng shell wrapper, shell cần chuyển tiếp signal đến tiến trình ứng dụng. Dùng dạng exec của `ENTRYPOINT`/`CMD` thường giúp tiến trình ứng dụng trở thành tiến trình chính trực tiếp.

Ví dụ:

```dockerfile
# Ưu tiên dạng exec để tiến trình ứng dụng nhận signal trực tiếp
ENTRYPOINT ["/usr/local/bin/server"]
```

Nếu cần shell để xử lý logic khởi động, hãy dùng `exec` để thay shell bằng chương trình chính sau khi hoàn tất:

```sh
#!/bin/sh
set -e

prepare-config
exec /usr/local/bin/server
```

## 7. Runtime biến image thành tiến trình container

Image là mẫu filesystem và metadata bất biến được dùng để tạo container. Container runtime nhận cấu hình chạy, chuẩn bị filesystem, namespace, cgroup, network, mount và các giới hạn bảo mật rồi khởi chạy tiến trình ban đầu.

Một luồng khái quát:

```mermaid
flowchart TD
    A[Container image va config] --> B[Container engine]
    B --> C[Chuan bi root filesystem]
    C --> D[Tao namespaces]
    D --> E[Gan cgroup va gioi han tai nguyen]
    E --> F[Thiet lap mount, network va security]
    F --> G[Khoi chay process dau tien]
    G --> H[PID 1 trong container namespace]
    H --> I[Child process va thread]
```

Trên Linux, runtime mức thấp như `runc` thường thực thi cấu hình theo OCI Runtime Specification. Engine hoặc runtime mức cao như containerd quản lý vòng đời, image và phối hợp việc gọi runtime mức thấp. Chi tiết thứ tự và thành phần phụ thuộc engine, runtime và cấu hình hệ thống.

Container có thể chứa nhiều tiến trình. Ví dụ, tiến trình chính có thể khởi chạy worker, helper hoặc subprocess. Các tiến trình này chia sẻ một số namespace và cgroup của container theo cấu hình, nhưng vẫn có PID và trạng thái riêng. Một container thường được quản lý như một đơn vị vòng đời; khi tiến trình chính kết thúc, engine thường xem container đã dừng và xử lý các tiến trình còn lại theo cơ chế runtime.

### Container không phải một tiến trình duy nhất

Một số ví dụ đơn giản chỉ chạy một tiến trình trong container, nhưng điều đó không phải giới hạn kỹ thuật. Container có thể chạy nhiều process và thread. Điều quan trọng là thiết kế container nên làm rõ tiến trình chính, cách quản lý child process, signal, log và shutdown.

Lệnh `docker exec` tạo thêm một tiến trình bên trong container đang chạy. Tiến trình exec không thay thế tiến trình chính và không trở thành PID 1. Nó thường được tạo trong các namespace và cgroup liên quan đến container, theo cấu hình engine.

## 8. PID namespace và cgroups giải quyết hai bài toán khác nhau

PID namespace kiểm soát góc nhìn định danh và khả năng quan sát tiến trình. Cgroups nhóm tiến trình để theo dõi, phân bổ hoặc giới hạn tài nguyên. Hai cơ chế thường được dùng cùng nhau trong container nhưng có mục đích khác nhau.

| Cơ chế | Trả lời câu hỏi | Ví dụ tác động |
|---|---|---|
| PID namespace | Tiến trình thấy PID nào và có thể nhìn thấy tiến trình nào? | Ứng dụng nhìn thấy chính nó là PID 1 trong container |
| Mount namespace | Tiến trình nhìn thấy cây mount nào? | Container có root filesystem và mount point riêng |
| Network namespace | Tiến trình thấy network interface, route và port nào? | Container có network interface và địa chỉ IP riêng |
| User namespace | UID/GID được ánh xạ như thế nào? | UID 0 trong container có thể ánh xạ sang UID không đặc quyền trên host |
| Cgroups | Nhóm tiến trình được dùng bao nhiêu tài nguyên? | Giới hạn CPU và memory của container |

Cgroups không tạo PID riêng và không che giấu tiến trình khỏi `ps`. Ngược lại, PID namespace không tự giới hạn CPU hoặc memory. Một container có thể có PID namespace riêng nhưng vẫn cần cgroup để áp dụng giới hạn tài nguyên.

Linux cgroups v1 và v2 có mô hình tổ chức khác nhau. Cgroups v2 dùng một hierarchy thống nhất và các controller được bật theo cấu hình kernel. Runtime ghi tiến trình container vào cgroup phù hợp để theo dõi hoặc giới hạn CPU, memory, I/O và số lượng process. Cấu hình thực tế phụ thuộc systemd, kernel, runtime và quyền của host.

## 9. Quan sát tiến trình từ host và bên trong container

### Trên host

Các lệnh sau giúp quan sát tiến trình và quan hệ cha-con:

```bash
# Cây tiến trình toàn host
pstree -ap

# Tiến trình cùng PID và PPID
ps -eo pid,ppid,stat,user,comm,args --forest

# Xem các namespace của một tiến trình
ls -l /proc/2410/ns

# Xem PID theo namespace
grep -E '^(Pid|PPid|NSpid):' /proc/2410/status

# Xem cgroup của tiến trình
cat /proc/2410/cgroup
```

Thay `2410` bằng PID host của tiến trình cần kiểm tra. Symlink trong `/proc/PID/ns` có thể cho biết namespace ID; hai tiến trình có cùng inode namespace ở một loại namespace thường chia sẻ namespace đó.

### Bên trong container

Có thể chạy shell hoặc lệnh quan sát bên trong container:

```bash
docker exec -it web sh
ps -ef
cat /proc/1/status
```

Image tối giản có thể không cài `ps`, `pstree` hoặc shell. Trong trường hợp đó, dùng `docker top` từ host hoặc công cụ debug phù hợp:

```bash
docker top web
docker inspect --format '{{.State.Pid}}' web
```

`docker inspect` trả về PID của tiến trình chính trong góc nhìn host (trên môi trường Linux phù hợp). Sau đó có thể kiểm tra `/proc/PID/status` hoặc namespace của PID đó trên host.

Với Podman, các lệnh tương đương thường là:

```bash
podman top web
podman inspect --format '{{.State.Pid}}' web
podman exec -it web sh
```

Kết quả hiển thị phụ thuộc công cụ, quyền truy cập và môi trường rootless/rootful. Nếu dùng Docker Desktop trên macOS hoặc Windows, PID host của container Linux thuộc môi trường Linux do Desktop quản lý, không nhất thiết là PID có thể tra trực tiếp trong `/proc` của hệ điều hành desktop.

## 10. Ví dụ: theo dõi cây tiến trình trong container

Giả sử ứng dụng web khởi chạy tiến trình server, và server tạo hai worker:

```text
Host view
PID 1       systemd
  └─ PID 3100 containerd-shim
       └─ PID 3110 server
            ├─ PID 3111 worker-1
            └─ PID 3112 worker-2

Container PID namespace view
PID 1       server
  ├─ PID 2 worker-1
  └─ PID 3 worker-2
```

Người vận hành có thể nhìn thấy PID host `3110`, `3111`, `3112`, trong khi ứng dụng trong container thấy `1`, `2`, `3`. Khi chạy:

```bash
docker exec web ps -ef
```

lệnh `ps` được chạy như một tiến trình mới trong container. Nó có thể xuất hiện với PID khác bên trong namespace, và có parent phù hợp với cách engine tạo exec process. Nó không thay thế server đang là PID 1.

Nếu server kết thúc, container thường chuyển sang trạng thái stopped. Nếu server tạo worker nhưng không thu hồi worker đã kết thúc, zombie có thể xuất hiện trong namespace container. Nếu server kết thúc trước worker, worker có thể được nhận nuôi bởi PID 1 của namespace hoặc subreaper phù hợp. Điều này cho thấy thiết kế tiến trình chính ảnh hưởng trực tiếp đến khả năng shutdown sạch của container.

## 11. Những nhầm lẫn thường gặp

### Container là một máy ảo có PID 1 riêng

PID 1 riêng chỉ là góc nhìn do PID namespace tạo ra. Container vẫn chia sẻ kernel của host; tiến trình container được kernel host lập lịch và quản lý.

### Mỗi container chỉ có đúng một tiến trình

Container thường được tổ chức quanh một tiến trình chính, nhưng tiến trình đó có thể tạo nhiều child process và thread. `docker exec` cũng tạo tiến trình bổ sung trong container đang chạy.

### PID bên trong container giống PID trên host

PID namespace cho phép cùng một tiến trình có PID khác nhau ở các namespace lồng nhau. Dùng `/proc/PID/status`, trường `NSpid`, `docker top` hoặc `docker inspect` để đối chiếu.

### Zombie là tiến trình vẫn chạy và cần gửi SIGKILL

Zombie đã kết thúc và không còn thực thi. Parent cần gọi wait để thu hồi trạng thái. Gửi SIGKILL đến zombie không giải quyết nguyên nhân.

### Tiến trình mồ côi và zombie là một

Orphan vẫn đang chạy nhưng mất parent ban đầu; zombie đã kết thúc nhưng chưa được parent thu hồi. Hai trạng thái có nguyên nhân và cách xử lý khác nhau.

### PID 1 trong container luôn xử lý signal giống tiến trình thông thường

PID 1 có quy tắc đặc biệt trong Linux. Ứng dụng chính cần xử lý signal và thu hồi child đúng cách; nếu không, nên dùng init nhỏ hoặc wrapper có chuyển tiếp signal.

### PID namespace cũng giới hạn CPU và bộ nhớ

PID namespace cô lập góc nhìn tiến trình. Cgroups mới là cơ chế nhóm, đo lường và giới hạn tài nguyên. Container thường cần cả hai cơ chế.

## Tự kiểm tra

1. Khi shell chạy một lệnh bên ngoài, vai trò của `fork()`, `execve()` và `waitpid()` là gì?
2. Điểm khác nhau giữa orphan và zombie là gì? Thành phần nào có trách nhiệm nhận nuôi hoặc thu hồi trạng thái?
3. Vì sao một tiến trình có thể là PID 1 trong container nhưng có PID lớn hơn trên host?
4. Điều gì có thể xảy ra nếu tiến trình PID 1 trong container không chuyển tiếp signal hoặc không thu hồi child process?
5. `docker exec` tạo tiến trình mới như thế nào và vì sao tiến trình đó không thay thế PID 1?
6. PID namespace và cgroups giải quyết hai vấn đề khác nhau nào?
7. Khi một tiến trình container gặp sự cố, cần dùng những công cụ nào để đối chiếu PID, PPID, namespace và cgroup từ host?

Khi hiểu cây tiến trình, PID namespace và vai trò của PID 1, người học có thể giải thích container đang chạy những tiến trình nào, kernel nhìn nhận chúng ra sao và vì sao runtime cần phối hợp namespaces với cgroups để tạo môi trường thực thi có kiểm soát.
