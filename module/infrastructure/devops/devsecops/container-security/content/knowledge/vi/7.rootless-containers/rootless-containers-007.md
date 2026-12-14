# Giới hạn tài nguyên và tích hợp dịch vụ hệ thống

> **Bối cảnh học tập:** Bài thuộc chương **Chạy rootless** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun phát triển tư duy bảo mật container từ thiết kế/build image, quét lỗ hổng, SBOM, bảo vệ registry đến giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này giải thích cách **container rootless tiêu thụ tài nguyên của host**, cách **cgroup v2 và systemd** áp giới hạn, và cách đưa workload rootless vào vòng đời dịch vụ có kiểm toán.

**Thông điệp trung tâm:** Rootless giảm đặc quyền host của engine/container trong những cấu hình được hỗ trợ, **không tự tạo giới hạn CPU, RAM, số tiến trình, dung lượng đĩa hay lưu lượng mạng**. Một workload chạy UID không đặc quyền vẫn có thể dùng hết tài nguyên mà tài khoản host hoặc node được phép sử dụng. Muốn quản trị production, phải xác nhận cả **tính hiệu lực của resource limit** lẫn **khả năng khởi động, tự phục hồi, ghi log và dừng dịch vụ an toàn**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt giới hạn tài nguyên ở **container**, **cgroup cha của tài khoản người dùng**, **dịch vụ systemd**, **máy host** và **quota ở nền tảng điều phối**.
2. Giải thích cách cgroup v2 biểu diễn CPU, memory, PIDs và I/O; phân biệt quota cứng, mức ưu tiên tương đối, thống kê quan sát và quyền delegation.
3. Kiểm tra liệu Docker/Podman rootless có hỗ trợ và thực sự áp dụng các giới hạn `--memory`, `--cpus`, `--pids-limit` trên môi trường cụ thể hay không.
4. Tổ chức rootless engine hoặc rootless container thành **dịch vụ của người dùng qua systemd**, hiểu user manager, `XDG_RUNTIME_DIR`, service restart, login session và `linger`.
5. Viết và đọc một cấu hình **Podman Quadlet** cơ bản hoặc kế hoạch tích hợp tương đương, bảo vệ socket, dữ liệu, registry credential và log.
6. Thiết kế bộ kiểm tra khởi động sau reboot, ngừng có kiểm soát, OOM, thiếu dung lượng, giám sát và rollback mà không mở quyền host rộng hơn.

## 2. Tình huống mở đầu: rootless nhưng làm cả runner ngừng hoạt động

Nhóm DevSecOps chạy test container bằng Docker rootless trên một máy CI có 8 CPU, 16 GiB RAM và nhiều job dùng chung tài khoản host `ci-runner`. Một job có vòng lặp tạo hàng nghìn tiến trình con; job thứ hai tạo lượng lớn dữ liệu tạm; job thứ ba được cấu hình `--memory=512m` nhưng vì thiếu cgroup delegation, hạn mức chưa có hiệu lực theo kỳ vọng.

Kết quả có thể là host bị áp lực bộ nhớ, log tràn đĩa, hệ thống xử lý chậm và hàng loạt job thất bại. Daemon rootless không chạy với host UID 0, nhưng **vẫn được phép tiêu thụ tài nguyên** thuộc phạm vi tài khoản và các cgroup mà nó được đặt vào.

Đội vận hành phát hiện thêm: daemon rootless do nhân viên khởi động trong một phiên login, vì thế khi người đó logout, container đang chạy có thể mất dịch vụ; dashboard giám sát chỉ đọc `docker inspect` nên báo rằng giới hạn bộ nhớ đã được “cấu hình”, không kiểm tra kernel thực sự cưỡng chế.

**Ba câu hỏi cần giải:**

1. **Ai có quyền sử dụng tài nguyên?** Container, tài khoản host, user manager hay hệ thống điều phối?
2. **Kernel có thực sự thực thi giới hạn không?** Hay chỉ có tham số CLI/manifest?
3. **Ai quản lý vòng đời dịch vụ?** Khi reboot, logout, crash, OOM hoặc update, ai khởi động/dừng/ghi log và khôi phục?

## 3. Rootless không phải resource isolation hoàn chỉnh

### 3.1. Rootless và non-root giải quyết mục tiêu nào?

| Kiểm soát | Mục tiêu chính | Không tự bảo đảm |
|---|---|---|
| Dockerfile `USER 10001` / Docker `--user` | Ứng dụng chạy với UID/GID không đặc quyền trong container | Daemon host đã rootless; có memory/cpu quota |
| Docker/Podman **rootless** | Giảm đặc quyền host của quá trình tạo/quản lý container | Kernel không có lỗi; container không dùng cạn RAM/PIDs |
| User namespace | Ánh xạ UID/GID giữa namespace container và namespace cha | Giới hạn tài nguyên CPU/memory |
| Linux capabilities/seccomp/LSM | Giới hạn quyền và hành vi kernel | Công bằng tài nguyên, disk quota, khả năng phục hồi |
| **cgroups** | Kế toán/điều khiển tài nguyên cho nhóm tiến trình | Tính bí mật secret hoặc danh tính rootless |
| **systemd user service** | Quản lý startup/shutdown/restart/log và một số limit của dịch vụ | Không tự quyết định policy image, registry hay workload isolation |
| Quota/limit của CI/Kubernetes | Phân phối tài nguyên ở tầng điều phối | Chắc chắn host cgroup đã được cấu hình đúng nếu runtime không hỗ trợ |

Tổ hợp phù hợp cho workload bình thường có thể là **rootless engine + ứng dụng non-root + cgroup v2 limits + service manager + giới hạn disk/network + policy credential**. Mỗi lớp cần bằng chứng riêng.

### 3.2. Giới hạn cứng và quyền ưu tiên tương đối

- **Hard limit**: một mức trần, ví dụ memory tối đa hoặc PIDs tối đa; khi chạm trần sẽ có hành vi từ chối, làm chậm hoặc OOM tùy controller.
- **Relative weight/share**: độ ưu tiên tương đối khi các cgroup cạnh tranh tài nguyên; không nhất thiết là mức trần.
- **Reservation/soft protection**: mục tiêu hoặc cơ chế ưu tiên thu hồi tài nguyên; không đồng nghĩa một phần RAM/CPU vật lý được cấp phát vĩnh viễn.
- **Quota ở cấp nền tảng**: giới hạn ngân sách trên nhiều job/Pod, có thể kết hợp hoặc khác với hạn mức kernel.

Ví dụ, `--cpus=1` thường thể hiện CPU quota xấp xỉ một lõi CPU theo chu kỳ, **không đồng nghĩa pin tiến trình vào CPU số 1**. Trong khi đó CPU weight quyết định mức chia sẻ tương đối khi có tranh chấp chứ không đặt trần tuyệt đối.

## 4. Mô hình cgroup v2 cho rootless workload

### 4.1. Cgroup là gì?

Linux control groups (**cgroups**) giúp tổ chức tiến trình theo cây và áp các bộ điều khiển tài nguyên. Với **cgroup v2**, hệ thống có một mô hình phân cấp thống nhất; các controller như `cpu`, `memory`, `pids` hoặc `io` được phân quyền trên các nhánh theo quy tắc kernel.

~~~mermaid
flowchart TD
    H["Host kernel / cgroup v2 tree"] --> U["user.slice: nhóm tài khoản người dùng"]
    U --> A["user-1001.slice / user@1001.service (minh họa)"]
    A --> S["systemd --user manager / app.slice"]
    S --> E["Rootless engine hoặc user service"]
    E --> C1["Container A cgroup"]
    E --> C2["Container B cgroup"]
    C1 --> P1["PID/process A"]
    C2 --> P2["PID/process B"]
~~~

**Sơ đồ chỉ mang tính khái niệm.** Đường cgroup thực tế khác theo distro, systemd, Docker/Podman, cgroup manager và cách tạo service/scope. Docker rootless có thể đặt container trong những nhánh khác với suy đoán dựa trên tên `docker.service`; luôn xem **ControlGroup và `/proc/<pid>/cgroup` của đúng tiến trình**.

### 4.2. Giới hạn của cgroup cha tác động lên cgroup con

Nếu một tài khoản host có ngân sách 4 GiB RAM và bên trong có hai container cùng đặt `--memory=3g`, chúng không có quyền đảm bảo sử dụng tổng 6 GiB. **Ràng buộc ở cấp cha** cũng có hiệu lực; mức trần hiệu dụng phụ thuộc cả cây cgroup.

Tương tự, các container có quota CPU riêng không thể vượt giới hạn CPU của cgroup cha trong trường hợp tài nguyên bị hạn chế. Khi container A “đủ cấu hình” mà vẫn bị throttling hoặc OOM, cần xem **nhánh cha**, các workload cạnh tranh và memory/CPU pressure của host.

### 4.3. Delegation: user thường có được quản lý cgroup con không?

Tài khoản host không đặc quyền không được tùy ý ghi vào mọi file của cgroup v2. Khi một hệ thống dùng systemd, **delegation** trao quyền quản lý nhánh cgroup phù hợp cho một đơn vị/dịch vụ, trong phạm vi kernel và system manager cho phép.

Rootless engine cần cơ chế này để tạo các cgroup con và sử dụng controller được phân quyền. **Có cgroup v2 chưa chắc đã có delegation cho user service**, còn có delegation cũng không có nghĩa mọi controller (đặc biệt I/O/cpuset) đều khả dụng.

Phân biệt:

1. Kernel/hệ thống có cgroup v2 không?
2. Controller cần dùng có xuất hiện và có thể enable dưới nhánh phù hợp không?
3. System manager đã delegate nhánh/permission cho rootless engine chưa?
4. Runtime có cgroup driver hỗ trợ không?
5. Hạn mức tạo ra có được kernel áp vào **đúng process** không?

Không bỏ qua các bước (3)–(5) vì CLI chấp nhận một flag.

### 4.4. Những file cgroup v2 nên hiểu

| File phổ biến | Điều phản ánh | Cách dùng khi kiểm chứng |
|---|---|---|
| `cgroup.controllers` | Controller khả dụng tại một node cgroup | Kiểm tra khả năng host/controller, không suy ra controller đã delegate |
| `cgroup.subtree_control` | Controller được kích hoạt cho các nhóm con theo quy tắc kernel | Giải thích vì sao container không nhận controller dự kiến |
| `cgroup.procs` | Các PID thuộc một cgroup | Đối chiếu process thực với nhánh đang áp policy |
| `cpu.max` | CPU quota và chu kỳ theo đơn vị microsecond, hoặc `max` | Phân biệt trần CPU với chỉ số sử dụng |
| `cpu.weight` | Weight chia sẻ CPU tương đối | Không hiểu là hard limit |
| `cpu.stat` | Thống kê sử dụng và throttling (có trường phụ thuộc kernel/controller) | Kiểm tra hiệu quả quota và áp lực CPU |
| `memory.max` | Mức trần memory cứng hoặc `max` | Kiểm tra cấu hình memory thực ở kernel |
| `memory.high` | Ngưỡng gây reclaim/throttling memory theo cơ chế kernel | Không đồng nghĩa hard limit |
| `memory.current` | Memory đang được tính cho cgroup | Quan sát mức dùng hiện thời |
| `memory.events` | Sự kiện như `high`, `max`, `oom`, `oom_kill` | Phát hiện pressure/OOM trong phạm vi cgroup |
| `pids.max` / `pids.current` | Trần và số task/PID được tính | Giám sát fork/thread storm |
| `io.max` / `io.stat` | Giới hạn/thống kê I/O khi controller và backing device hỗ trợ | Không nhầm với quota dung lượng đĩa |

Không phải mọi file có trong mọi cgroup/namespace hoặc hỗ trợ mọi chức năng. Một container có thể được mount `/sys/fs/cgroup` dạng read-only; việc **đọc** file vẫn có thể khả dụng, nhưng sửa giới hạn từ container không nên là cách quản trị. Một số số liệu không tính mọi thành phần như người học kỳ vọng do kernel/version/accounting và placement.

## 5. Các loại giới hạn tài nguyên cần thiết

### 5.1. CPU: quota không phải pinning

Giả sử rootless engine chạy hai job:

- Job A cần tối đa tương đương **1 CPU**.
- Job B cần tối đa tương đương **0,5 CPU**.

Các tham số như `--cpus=1` hoặc `--cpus=0.5` trong Docker/Podman yêu cầu runtime thiết lập CPU quota khi được hỗ trợ. Với cgroup v2, `cpu.max` có thể thể hiện quota và chu kỳ:

~~~text
# Ví dụ một CPU tương đương trong chu kỳ 100000 microsecond:
100000 100000

# Ví dụ không có hard CPU quota tại nhánh quan sát:
max 100000
~~~

Điều cần đo:

1. Tham số CLI yêu cầu bao nhiêu CPU?
2. `cpu.max` trong cgroup thực của container có đúng không?
3. `cpu.stat` có phản ánh thời gian bị throttle khi có tải không?
4. Parent cgroup có giới hạn chặt hơn không?
5. App có bị tăng độ trễ do CPU limit quá thấp không?

**Không suy ra** có CPU limit chỉ vì container chạy rootless hoặc vì lệnh `docker inspect` cho thấy `NanoCpus` đã có giá trị.

### 5.2. RAM: memory.max, OOM và tác động nghiệp vụ

`--memory=512m` thường yêu cầu hard memory limit khoảng 512 MiB theo cách Docker diễn giải hậu tố, phụ thuộc runtime và cấu hình. Nếu tiến trình vượt giới hạn và không thể thu hồi bộ nhớ, cgroup OOM có thể giết process; app trả lỗi hoặc container bị restart theo chính sách.

**Cần phân biệt:**

- `memory.current` là memory được hạch toán tại thời điểm đọc, không phải mức RAM đã được bảo đảm.
- `memory.max` là trần, có thể là `max` nếu chưa có limit ở nhánh ấy.
- `memory.high` gây áp lực reclaim trước hard limit; thích hợp trong một số thiết kế điều tiết, không thay thế hard limit.
- Một số cơ chế swap có controller/flag riêng; cấu hình swap tùy kernel/runtime/version và chính sách host.
- File cache và memory accounting ảnh hưởng chỉ số; không so máy móc một số metric duy nhất với RSS của một process.

Một memory limit quá thấp có thể gây OOM liên tục, lỗi request và mất dữ liệu đang xử lý. Hãy chọn mức dựa trên workload profiling, mức tăng đột biến, concurrency và khả năng phục hồi.

### 5.3. PIDs: ngăn fork storm, không phải giới hạn kết nối

`--pids-limit=128` yêu cầu giới hạn số task/PID trong cgroup theo khả năng runtime. Đây là lớp bảo vệ hữu ích khi ứng dụng tạo process/thread bất thường.

Lưu ý:

- Bộ điều khiển PIDs theo Linux tính **task**, bao gồm thread theo ngữ nghĩa kernel, không chỉ số tên process xuất hiện trong một danh sách đơn giản.
- `pids.max` có thể là `max` khi không được áp limit.
- Giới hạn thấp có thể làm app Java, Python worker pool, web server, agent hoặc runtime không tạo được thread hợp lệ.
- `--ulimit nproc`/`RLIMIT_NPROC` có hành vi theo user và môi trường; **không đồng nhất** với cgroup PIDs controller.

Kiểm thử số worker/thread cao nhất hợp lệ, graceful shutdown và trường hợp process không thể fork. **Không chạy fork bomb** để kiểm thử limit, kể cả trên host chung.

### 5.4. I/O: throughput, độ trễ và giới hạn phụ thuộc storage

Cgroup v2 có I/O controller như `io.max` hoặc `io.weight` trong những điều kiện thiết bị/filesystem hỗ trợ. Tuy nhiên:

- Không phải rootless engine nào cũng có quyền điều khiển `io` trong cgroup đã delegate.
- Bind mount, remote filesystem, overlay, loopback và image storage có cách hạch toán phức tạp.
- I/O weight là mức ưu tiên tương đối, không phải trần tuyệt đối.
- I/O bandwidth có thể giới hạn trên **thiết bị cụ thể**, không đồng nghĩa giới hạn mọi luồng vào object storage/network.

Vì vậy nếu mục tiêu là bảo vệ database hoặc volume bền vững, cần test với **loại storage đang triển khai**, đo latency/IOPS thực và kết hợp workload-level rate limiting.

### 5.5. Disk: cgroup không thay quota dung lượng

Một job rootless có thể làm đầy filesystem của user bằng image layers, build cache, volumes, log hoặc file tạm. **Giới hạn CPU/memory/PIDs không ngăn hết đĩa**; `io.max` giới hạn tốc độ I/O chứ không giới hạn số GiB được lưu.

Thiết kế disk budget nên có:

1. Filesystem quota/project quota hoặc cơ chế quota được OS/storage hỗ trợ.
2. Giới hạn workspace, image cache và retention rõ ràng.
3. Log rotation/retention; không để stdout/stderr chứa secret và tăng vô hạn.
4. Kiểm tra inode bên cạnh dung lượng byte.
5. Cleanup bằng API/command runtime được hỗ trợ và có phân biệt data volume quan trọng.
6. Giám sát disk pressure ở user data root, mount tạm và filesystem host.

Không thực hiện `rm -rf` lên rootless engine data directory đang hoạt động chỉ để “giải quyết ENOSPC”. Việc xóa thủ công có thể phá metadata và mất volume.

### 5.6. Network: giới hạn kết nối ở lớp khác

Cgroup CPU/memory không cung cấp một giới hạn “chỉ được gửi 10 Mbit/s” một cách phổ quát cho mọi rootless engine. Rootless networking còn phụ thuộc RootlessKit, slirp4netns, pasta hoặc backend khác theo phiên bản.

Nếu cần giới hạn network throughput, egress hoặc kết nối backend:

- Dùng chính sách firewall/egress, reverse proxy hoặc network traffic shaping được nền tảng hỗ trợ.
- Giới hạn tốc độ ở application/API gateway khi phù hợp.
- Kiểm tra rootless port publishing, địa chỉ bind và tác động latency/MTU.
- Đặt alert theo lưu lượng bất thường; rootless không chặn exfiltration qua đường egress hợp lệ.

**Không đồng nhất** Kubernetes NetworkPolicy với bandwidth quota; NetworkPolicy chủ yếu mô tả luồng được phép, còn traffic shaping dùng cơ chế khác.

## 6. Kiểm tra điều kiện host: rootless + cgroup v2 + systemd

### 6.1. Kiểm tra nền tảng bằng lệnh chỉ đọc

Trên máy Linux lab được cấp quyền:

~~~bash
# Danh tính người thực thi (host, không phải container).
id

# Kernel và PID 1 để biết hệ thống khởi động.
uname -r
ps -p 1 -o pid,comm,args

# Cgroup của shell hiện tại; trên cgroup v2 thường có dòng 0::...
cat /proc/self/cgroup

# Mount và controller cgroup; chỉ đọc.
findmnt -T /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers

# Trạng thái user manager nếu OS dùng systemd.
systemctl --user status
~~~

Nếu lệnh báo không tồn tại hoặc không có quyền, ghi nhận điều đó và chọn cách kiểm tra đúng distro. **Không tự bật unprivileged user namespace hoặc thay cấu hình cgroup trên host production** để chạy theo ví dụ.

### 6.2. Kiểm tra Docker engine thực sự đang dùng

~~~bash
docker context ls
docker context show

# Hỏi server hiện được chọn, không chỉ hỏi Docker client.
docker info --format \
  'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}} SecurityOptions={{json .SecurityOptions}}'
~~~

Các field template dựa trên Docker CLI/Engine có hỗ trợ ở phiên bản thích hợp; nếu lệnh lỗi, kiểm tra help/version của engine. Một Docker client có thể trỏ đến **remote rootful daemon** dù CLI chạy dưới user không đặc quyền.

Theo hướng dẫn Docker rootless, các cgroup-related flags như `--cpus`, `--memory` và `--pids-limit` cần cgroup v2 + systemd để hoạt động trong môi trường được hỗ trợ. Nếu engine báo `CgroupDriver=none`, **đừng coi limit CLI là đang được cưỡng chế**; một số phiên bản có thể bỏ qua hoặc không thực thi như mong đợi. Phải kiểm tra kernel và telemetry thực tế.

### 6.3. Kiểm tra systemd user manager

~~~bash
# Thuộc tính và tình trạng user manager hiện tại.
systemctl --user list-units --type=service --no-pager

# Xem service rootless Docker nếu nó tồn tại dưới user manager.
systemctl --user status docker.service --no-pager

# Các tham số cgroup của unit được systemd nhận biết.
systemctl --user show docker.service \
  -p ControlGroup -p Delegate -p MemoryMax -p TasksMax
~~~

Unit `docker.service` có thể không tồn tại nếu user dùng Podman, Docker rootful hoặc rootless được quản lý theo cơ chế khác. Khi đó không tạo unit này bằng cách copy một file từ Internet; cần xác định **runtime và service manager thực tế**.

**Phân biệt:** `Delegate=yes` là điều kiện quản lý cgroup ở phạm vi unit phù hợp; nó **không tự khẳng định** controller `memory`/`cpu`/`pids` đã được delegate cho con hoặc container thực được đặt dưới unit đó.

### 6.4. Kiểm tra controller trong nhánh cgroup thực

Để đánh giá chính xác, lấy đường cgroup của **đúng PID** thuộc engine/container và so controller ở nhánh cha. Trong lab có PID đã xác minh:

~~~bash
# Chỉ đọc, thay PID_LAB bằng PID của process được cho phép kiểm tra.
cat /proc/PID_LAB/cgroup

# Đọc cấu hình qua /sys/fs/cgroup của môi trường đã xác định.
# Không đoán và ghi vào cgroup.procs hoặc cgroup.subtree_control.
~~~

Một container có thể sử dụng cgroup namespace, khiến `/proc/self/cgroup` và mount `/sys/fs/cgroup` hiển thị **góc nhìn đã được ảo hóa**. Kết hợp thông tin bên trong container và thông tin của host để định vị chính xác nhánh tương ứng. Đừng dùng số UID của user để tự dựng đường cgroup giả định.

## 7. Kiểm chứng giới hạn: khai báo CLI khác hiệu lực kernel

### 7.1. Ví dụ Docker rootless trong VM lab

Giả sử đã có image `orders:lab` đáng tin, có lệnh `id`, đã được tải vào engine rootless:

~~~bash
# Chọn đúng rootless Docker context đã xác minh.
# orders:lab phải tồn tại trong engine được chọn, không tự pull image lạ.
docker --context rootless run --rm --pull=never \
  --user 10001:10001 \
  --memory=512m \
  --cpus=1 \
  --pids-limit=128 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  orders:lab id
~~~

Đây là một **ví dụ cú pháp và kiểm tra UID**, chưa đủ để chứng minh giới hạn có hiệu lực vì container `id` kết thúc ngay. Với ứng dụng lab chạy lâu hơn, cần thêm `inspect`/metrics và so với kernel cgroup **khi container còn chạy**, trong môi trường kiểm thử có khả năng quan sát.

Không chạy benchmark cố tình tiêu thụ hết RAM hoặc tạo vô hạn process trên host dùng chung. Có thể kiểm tra bằng metadata controller và test tải **có giới hạn, được cho phép** trong môi trường cô lập.

### 7.2. Ba tầng xác minh

| Tầng | Bằng chứng | Hạn chế |
|---|---|---|
| **Ý định cấu hình** | CLI `--memory`, `--cpus`, `--pids-limit` hoặc file Quadlet | Chỉ là yêu cầu; runtime có thể không hỗ trợ |
| **Thông số runtime** | `docker inspect`/`podman inspect` và log daemon | Cho biết engine đã nhận gì, chưa chắc kernel áp ở đúng nhánh |
| **Hiệu lực kernel** | `memory.max`, `cpu.max`, `pids.max`, controller ở nhánh container/cha, events/throttling | Cần đo đúng PID/namespace, đủ quyền đọc và đặt trong bối cảnh tải |

**Điểm mấu chốt:** Một dashboard chỉ hiển thị `Memory=536870912` từ inspect **không chứng minh** process đã chịu limit 512 MiB. Cần xác nhận cgroup v2, delegation và dữ liệu thực thi.

### 7.3. Đọc cgroup v2 từ container được phép kiểm tra

Với image lab có shell và procfs/cgroupfs được mount để đọc:

~~~bash
for f in \
  cpu.max cpu.stat \
  memory.max memory.high memory.current memory.events \
  pids.max pids.current pids.events \
  io.max io.stat
do
  path="/sys/fs/cgroup/$f"
  if [ -r "$path" ]; then
    printf '\n%s:\n' "$f"
    cat "$path"
  fi
done
~~~

Đường dẫn hiển thị phụ thuộc cgroup namespace, runtime và mount. Nếu file thiếu, không có nghĩa kernel không hỗ trợ gì; có thể controller chưa được enable/delegate hoặc đường hiện tại khác. Nếu `memory.max` là `max` nhưng parent cgroup có hard limit, workload vẫn có thể chịu áp lực ở cấp cha.

### 7.4. Kết quả mong đợi và các loại sai lệch

| Hiện tượng | Khả năng giải thích | Việc cần làm |
|---|---|---|
| `CgroupDriver=none` | Rootless engine không quản lý cgroups theo cách hỗ trợ các flags | Đánh giá điều kiện cgroup v2/systemd/delegation; không khẳng định đã có quota |
| `memory.max=max` | Nhánh đang quan sát không có hard memory limit | Xác minh đúng PID/nhánh và parent; kiểm tra engine logs |
| `cpu.max=max ...` | Không có CPU quota tại nhánh đang xem | Kiểm tra runtime request, controller và phân cấp cha |
| `pids.max=max` | Chưa có giới hạn PIDs ở nhánh ấy | Kiểm tra PIDs controller và engine capability |
| `memory.events` tăng `oom_kill` | Đã có OOM kill theo accounting của cgroup | Điều tra mức limit, tải, process, parent và service restart |
| `cpu.stat` tăng throttling | CPU quota có thể đang làm chậm workload | Đối chiếu latency, capacity và điều kiện tải |
| Limit của từng container đúng nhưng user bị OOM | Parent cgroup hoặc toàn host chịu áp lực | Xem user.slice/user service và node capacity |

Không dùng một chỉ số riêng lẻ để kết luận "chính sách an toàn"; CPU/memory limit sai có thể gây mất availability, còn limit quá rộng không bảo vệ host khỏi một job bất thường.

## 8. Podman rootless: resource control trong user namespace

Podman rootless có thể tạo container dưới tài khoản user host. Khả năng cgroup resource flags phụ thuộc **cgroup manager, cgroup v2, delegation và OCI runtime**.

### 8.1. Xác minh host và cgroup manager

~~~bash
id
podman info --format '{{.Host.Security.Rootless}}'

# Cú pháp thông tin cgroup có thể khác theo phiên bản Podman.
podman info --format '{{.Host.CgroupVersion}} {{.Host.CgroupManager}}'
~~~

Nếu các field/template không khả dụng, xem `podman info` ở chế độ hiển thị hợp lệ với phiên bản đang dùng và tránh xuất thông tin nhạy cảm. Kết quả `rootless=true` **không tự xác nhận** mọi resource controller đã được delegate.

### 8.2. Ví dụ container giới hạn tài nguyên

Giả sử image lab tồn tại và có `id`:

~~~bash
podman run --rm --pull=never \
  --user 10001:10001 \
  --memory=512m \
  --cpus=1 \
  --pids-limit=128 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  orders:lab id
~~~

Nếu Podman báo lỗi `permission denied` đối với cgroup, `cannot set cgroup config` hoặc flag không hỗ trợ, **đó là vấn đề cần đánh giá**, không phải lý do tự bật privileged hoặc mở quyền `/sys/fs/cgroup` cho mọi user. Hãy kiểm tra cgroup v2/systemd manager, controller và hướng dẫn phù hợp distro.

### 8.3. Đọc kiểm soát qua hệ thống thay vì đoán

Podman có thể chạy container trong **systemd scope hoặc service được tạo**. Sử dụng inspect, process PID, `/proc/<pid>/cgroup` và thuộc tính systemd tương ứng để xác minh. Khi cần giám sát dài hạn, nên gắn workload vào unit có tên ổn định (ví dụ Quadlet) thay vì khởi chạy ngẫu hứng từ một terminal rồi khó tìm owner.

## 9. systemd là gì trong môi trường rootless?

### 9.1. System manager và user manager

Trong hệ Linux dùng systemd:

- **System manager** (thường PID 1) quản lý các dịch vụ hệ thống, user.slice, node-wide unit và chính sách cấp quyền.
- **User manager** (`systemd --user`) quản lý dịch vụ của **một tài khoản host**, chạy dưới quyền và phạm vi tài nguyên của tài khoản đó.

Một rootless engine có thể được chạy như user service thay vì một lệnh được gõ trực tiếp trong terminal. Điều này giúp chuẩn hóa startup, restart, logs, dependencies và nhận diện owner, nhưng **không tự cấp quyền host root** cho service user.

### 9.2. `XDG_RUNTIME_DIR` và socket của rootless engine

Một user session đúng cách thường có `XDG_RUNTIME_DIR`, ví dụ `/run/user/1001`. Docker rootless và các rootless services có thể dùng thư mục này cho socket/PID/runtime data.

~~~bash
id
printf 'HOME=%s\nXDG_RUNTIME_DIR=%s\n' "$HOME" "$XDG_RUNTIME_DIR"

# Chỉ kiểm tra socket khi path này tồn tại và thuộc môi trường lab.
stat -c '%F %a %u:%g %n' "$XDG_RUNTIME_DIR/docker.sock"
~~~

**Đừng tự tạo** `/run/user/1001` bằng `mkdir` hoặc đặt mode `0777` để chữa lỗi. Thư mục runtime user thường do login manager/service manager cấp phát và quản lý vòng đời; sửa thủ công có thể gây rủi ro socket hoặc permission. Nếu môi trường không dùng systemd/logind, tìm cơ chế được runtime/OS hỗ trợ.

### 9.3. Login/logout, lingering và reboot

Theo cấu hình hệ thống, dịch vụ của user có thể dừng khi user manager kết thúc hoặc khi không còn session. **Linger** là cơ chế của systemd-logind cho phép user manager được quản lý ngoài phiên đăng nhập, có thể hỗ trợ user service khởi chạy sau boot.

Lệnh **chỉ quan sát**:

~~~bash
loginctl show-user "$USER" -p Linger -p State -p RuntimePath
systemctl --user list-units --type=service --no-pager
~~~

Lệnh quản trị như `loginctl enable-linger ci-runner` **thay đổi chính sách host**; chỉ thực hiện bởi admin trên host được phép sau khi xác nhận user, owner, service lifecycle và cách giám sát. Không bật linger cho tài khoản cá nhân nhiều credential để chạy job không tin cậy suốt ngày đêm.

**Phân biệt hai ý:**

- Rootless daemon **đang chạy sau logout** là chuyện quản lý user manager/service.
- Một container **tự restart sau daemon crash/reboot** còn phụ thuộc runtime, restart policy, dữ liệu bền vững và thứ tự khởi động.

Không mặc định bật linger là đủ để mọi container tự chạy lại sau một lần mất điện.

## 10. Quản lý rootless Docker daemon bằng user service

Khi Docker rootless được cài đặt theo phương pháp chính thức trên hệ dùng systemd, công cụ setup thường cung cấp **user unit** để quản lý daemon. Các lệnh quan sát (trên máy đã cấu hình):

~~~bash
systemctl --user status docker.service --no-pager
systemctl --user is-enabled docker.service
systemctl --user show docker.service \
  -p MainPID -p ControlGroup -p Delegate -p MemoryMax -p TasksMax
journalctl --user -u docker.service -n 100 --no-pager
~~~

Các lệnh trạng thái có thể không thành công nếu Docker rootless daemon không chạy theo systemd hoặc user manager chưa hoạt động. Không tự suy luận Docker rootful đã chuyển sang rootless chỉ vì xuất hiện `docker.service`: **system unit** và **user unit** khác nhau.

### 10.1. Khởi động lại và xử lý sự cố

Người vận hành có thể dùng `systemctl --user start/stop/restart docker.service` theo quy trình được phê duyệt. Trong production, **restart daemon** có thể ảnh hưởng container, networking, socket và luồng phục vụ; hành vi phụ thuộc cách cấu hình, không bảo đảm mọi container vẫn chạy nguyên vẹn.

Sau thay đổi:

1. Xác minh user manager và đúng rootless daemon/socket.
2. Xem journal startup và lỗi cgroup/network/storage.
3. Kiểm tra các container ứng dụng mong đợi có khởi động, healthcheck và dữ liệu đúng.
4. Kiểm tra giới hạn tài nguyên và process cgroups sau lần restart.
5. Ghi nhận ảnh hưởng tới CI jobs đang chạy và khả năng rollback.

### 10.2. Quyền điều khiển socket vẫn quan trọng

Socket rootless Docker thường nằm trong user runtime directory, chẳng hạn `/run/user/1001/docker.sock`. Người hoặc process có quyền kết nối socket có thể điều khiển các container/volume/images thuộc phạm vi rootless daemon và **đọc/ghi tài sản mà user host có quyền**.

Không mount socket này vào job không tin cậy một cách tùy tiện; không dùng `chmod 666` trên socket; không chia sẻ một service user có quyền registry/cloud rộng cho nhiều nhóm có mức tin cậy khác nhau.

### 10.3. Khi nào nên giới hạn cả daemon user service?

Systemd có các thuộc tính `MemoryMax=`, `CPUQuota=`, `TasksMax=` và nhiều resource-control settings có thể áp cho unit/user slice khi controller hỗ trợ. Tuy nhiên, **đừng coi việc đặt limit trên `docker.service` là đã giới hạn mọi container** nếu chúng được đặt ở cgroup khác hoặc bị cấp nhánh delegated riêng.

Để thiết kế chính xác:

- Đọc `ControlGroup` và `Delegate` của daemon unit.
- Xác minh từng container nằm trong nhánh nào.
- Kiểm tra cgroup cha của cả daemon và containers.
- Đặt **ngân sách ở đúng tầng** (user.slice, app slice hoặc container) theo tổ chức quản trị.
- Thử tải thực và OOM; một mức `MemoryMax` quá thấp có thể giết **daemon** thay vì chỉ giới hạn container, gây gián đoạn nhiều job.

Không copy một drop-in có `MemoryMax=256M` vào daemon production đang chạy nhiều container rồi kỳ vọng chỉ một job bị ảnh hưởng.

## 11. Podman Quadlet: tích hợp container rootless với systemd

### 11.1. Quadlet giải quyết bài toán nào?

Podman hỗ trợ **Quadlet** trên những phiên bản/nền tảng phù hợp, cho phép khai báo container qua file như `.container`, từ đó systemd generator tạo unit để user manager quản lý. Đó là cách tổ chức **container như dịch vụ**, gắn startup, restart, dependencies, logs và quy trình thay đổi, thay vì một lệnh `podman run` thủ công không có owner.

Các tùy chọn Quadlet phụ thuộc phiên bản Podman và systemd. Ví dụ dưới đây chỉ là **mẫu để học cấu trúc**; cần thay image digest, tạo volume và xác nhận option/semantics theo bản cài thật.

### 11.2. File dịch vụ minh họa

Đường dẫn user-level Quadlet thường được hỗ trợ:

~~~text
~/.config/containers/systemd/orders-api.container
~~~

Nội dung ví dụ:

~~~ini
[Unit]
Description=Orders API - rootless Podman lab

[Container]
# Thay bằng digest thật đã được ký/quét và phê duyệt.
Image=registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_APPROVED_DIGEST
ContainerName=orders-api
PublishPort=127.0.0.1:18080:8080
Volume=orders-state:/var/lib/orders
ReadOnly=true
User=10001:10001
PodmanArgs=--memory=512m --cpus=1 --pids-limit=128 --cap-drop=ALL --security-opt=no-new-privileges

[Service]
Restart=on-failure
RestartSec=10s
TimeoutStopSec=60s

[Install]
WantedBy=default.target
~~~

**Giải thích từng phần:**

- `[Container]` định nghĩa image và cách chạy workload; image chỉ là placeholder, không thể chạy nguyên văn.
- `PublishPort=127.0.0.1:18080:8080` dự định chỉ publish cổng host trên IPv4 loopback, tùy backend rootless. Reverse proxy/ingress có thể đứng trước nếu ứng dụng cần được truy cập từ ngoài.
- `Volume=orders-state:/var/lib/orders` minh họa named volume bền vững; **cần chuẩn bị quyền ghi đúng cho UID 10001** trong user namespace và kiểm tra lifecycle backup.
- `ReadOnly=true` hạn chế ghi vào root filesystem container; app phải có thư mục tạm/volume ghi phù hợp.
- `User=10001:10001` đặt danh tính ứng dụng trong container, **không phải** UID của Podman service user trên host.
- `PodmanArgs` minh họa các giới hạn/quyền chạy; chỉ áp dụng khi **Quadlet/Podman version hỗ trợ** và cgroup controllers có hiệu lực.
- `Restart=on-failure` yêu cầu restart theo chính sách systemd khi tiến trình service được xem là thất bại; cần hiểu cách Podman service báo trạng thái và exit code.
- `WantedBy=default.target` dành cho quá trình generator liên kết unit vào user session. Không đồng nhất file generated unit với file `.service` được cài thủ công.

**Lưu ý về option:** Không phải mọi phiên bản Quadlet xử lý mọi option giống nhau; `PodmanArgs` có thể được sử dụng để truyền tham số Podman chưa có key Quadlet chuyên biệt. Trước production, kiểm tra `podman-systemd.unit(5)` và validate **unit được generator tạo**, thay vì giả định file `.container` đẹp là hợp lệ.

### 11.3. Khởi chạy và kiểm chứng Quadlet

Sau khi file đã được tạo **trong lab được cấp quyền** và image/volume đã chuẩn bị:

~~~bash
# Yêu cầu user manager đọc lại các file Quadlet.
systemctl --user daemon-reload

# Xem unit đã được generator tạo hay chưa.
systemctl --user cat orders-api.service

# Kiểm tra trạng thái sau khi chủ động start theo quy trình lab.
systemctl --user status orders-api.service --no-pager

# Xem log của user service.
journalctl --user -u orders-api.service -n 80 --no-pager
~~~

Lệnh `daemon-reload` chỉ làm systemd **nạp lại định nghĩa**, không tự chứng minh container đã chạy. Trên phiên bản dùng generator, `systemctl --user enable orders-api.service` có thể không phù hợp vì generated unit không phải unit file thông thường; sử dụng `[Install]` trong Quadlet, quy trình systemd generator và tài liệu version tương ứng.

Trên host production, hãy dùng configuration management để quản lý file Quadlet, kiểm tra digest, quyền file, provisioning volume và rollback; không sửa trực tiếp file người dùng rồi ngầm coi đó là triển khai đã được review.

### 11.4. Service có thể restart nhưng app vẫn không sẵn sàng

Một unit có trạng thái `active` **không tự chứng minh** API trả request hợp lệ, database reachable, schema đúng hoặc secret còn hiệu lực. Với API, nên kiểm tra readiness/health ở lớp ứng dụng và bảo đảm traffic chỉ đi vào instance hoạt động.

Phải tránh **restart loop** khi app không khởi động vì thiếu permission, cert hoặc data volume; dùng giới hạn tần suất restart, alert và runbook. Nếu process chết vì OOM, restart liên tục có thể gây áp lực thêm lên toàn host.

## 12. Thiết kế vòng đời: boot, login, dependency, shutdown

### 12.1. Ma trận sự kiện

| Sự kiện | Điều cần xảy ra | Bằng chứng cần quan sát |
|---|---|---|
| Host reboot | User manager và rootless service khởi động theo chính sách, không cần người đăng nhập thủ công nếu thiết kế chạy nền | `Linger`, service enable/install, journal boot mới |
| User logout | Workload cần chạy liên tục không bị kết thúc chỉ vì phiên SSH đóng | Trạng thái user manager, daemon và app sau logout trong lab |
| Network chưa sẵn sàng lúc boot | App có retry/backoff, không lộ secret qua log | Startup logs, connectivity checks, thời gian readiness |
| Registry không truy cập được | Nếu image đã cache, service xử lý đúng theo policy; nếu phải pull, báo lỗi rõ | Image digest, registry auth, retry và alert |
| Volume mount/permission lỗi | App báo fail rõ, không tự chuyển sang ghi rootfs hoặc chmod rộng | Exit code, errno, mount/ACL, log |
| App crash | User service restart theo giới hạn đã định, thu log để điều tra | Restart count, exit status, timestamp |
| Container OOM | Phân biệt OOM của container, parent user cgroup hoặc host | `memory.events`, journald/kernel logs, state |
| Daemon rootless crash | Có cơ chế recovery rõ và kiểm chứng lại container state | Daemon journal, runtime events, healthcheck |
| Deploy phiên bản mới | Có kiểm tra image, migrate dữ liệu, kiểm tra quyền và rollback | Image digest, change ticket, metrics |
| Shutdown/reboot có kiểm soát | Service nhận tín hiệu dừng, có thời hạn flush dữ liệu; không mất state ngoài cam kết | Stop timeout, app logs, data integrity |

### 12.2. Dependency trong user systemd manager

`After=` sắp thứ tự khởi động khi các unit liên quan được kích hoạt; `Wants=` hoặc `Requires=` tạo quan hệ kích hoạt/phụ thuộc theo semantics systemd. **Không có nghĩa** một kết nối network hoặc database chắc chắn sẵn sàng sau khi unit được start.

Trong user manager, một số system unit như `network-online.target` **không tự có cùng ngữ nghĩa như trong system manager**. Đừng copy nguyên dependency từ system-level service sang user-level service rồi tin rằng mạng đã sẵn sàng. Ưu tiên app có retry/backoff và healthcheck, đồng thời xác minh unit được hệ thống hỗ trợ.

### 12.3. Stop/restart policy và tính nhất quán dữ liệu

Trước khi áp `Restart=always` hoặc `Restart=on-failure`:

1. Xác nhận tiến trình chính, exit code, SIGTERM handling và stop timeout.
2. Kiểm tra nếu container restart khi migration đang chạy có thể làm hỏng state hay không.
3. Giới hạn số lần restart trong một khoảng thời gian, tránh crash loop.
4. Tách volume bền vững khỏi rootfs/container lifecycle.
5. Khi service mất database/secret, nên fail rõ thay vì tự chuyển sang cấu hình kém an toàn.

Trong systemd, các tùy chọn thuộc `[Service]` như `Restart=`/`RestartSec=` và các giới hạn start rate ở `[Unit]` có thể hỗ trợ; cách áp cụ thể cần theo phiên bản systemd/runtime và kiểu generated unit.

## 13. Cấp ngân sách ở đâu: container, user service hay user.slice?

### 13.1. Ba tầng ngân sách

| Tầng | Ví dụ | Chức năng | Điểm cần kiểm tra |
|---|---|---|---|
| **Container** | `--memory=512m --cpus=1 --pids-limit=128` | Giới hạn một workload cụ thể | Engine có hỗ trợ? File cgroup thực có đúng không? |
| **User service/slice** | `MemoryMax=4G` hoặc `TasksMax=1024` trên unit/slice phù hợp | Ngân sách cho một user service/nhóm service | Containers nằm trong nhánh con không? Controller được delegate? |
| **Host/VM/CI pool** | 16 GiB RAM, 8 CPU, disk quota, scheduling | Giới hạn tổng khả dụng và phân phối workload | Có đủ headroom cho kernel, runtime, logging và job khác? |

Nếu 10 container mỗi container có memory limit 1 GiB nhưng host chỉ có 8 GiB, **không thể mặc định mọi container cùng đạt trần 1 GiB**. Quản lý số job song song, capacity và memory pressure cũng quan trọng như limit đơn lẻ.

### 13.2. Đặt limit systemd có điều kiện

Ví dụ trích một **unit thử nghiệm của ứng dụng**, không phải bản chỉnh trực tiếp vào daemon rootless đang phục vụ:

~~~ini
[Service]
# Ví dụ giới hạn ở cgroup của unit và các descendants thuộc nó.
MemoryHigh=768M
MemoryMax=1G
CPUQuota=150%
TasksMax=256
Restart=on-failure
RestartSec=10s
~~~

Điều kiện:

- Các thuộc tính phải được systemd/user manager, kernel và controller tương ứng hỗ trợ.
- `CPUQuota=150%` tương đương quota 1,5 CPU trong cách diễn giải systemd đối với multi-core; không phải “chiếm 150% toàn bộ host”.
- `MemoryHigh` ưu tiên điều tiết/thrashing, `MemoryMax` là hard bound; nên đo latency và OOM.
- `TasksMax` giới hạn task ở unit, có thể ảnh hưởng shell/helper khi giá trị quá thấp.
- Nếu workload được runtime đặt **ngoài** cgroup của unit, các limit này không tự áp vào workload đó.

### 13.3. Một chiến lược lập budget dễ kiểm chứng

Giả sử host lab 16 GiB RAM, dự kiến giữ 4 GiB cho OS/runtime/agents và áp budget tối đa 10 GiB cho nhóm jobs, còn headroom cho biến động. Với 4 job song song, mỗi job chỉ được cấp tối đa 2 GiB:

~~~text
Host physical memory:            16 GiB
Budget nhóm job (định hướng):    10 GiB
Max 4 job x 2 GiB:                8 GiB
Phần còn lại:                     2 GiB trong budget, cộng headroom host
~~~

Đây là **ví dụ tính toán sơ bộ**, không phải bảo đảm tài nguyên thật: memory của daemon, kernel, file cache, CI controller, workload khác và chi phí cgroup/accounting vẫn cần đo. Disk/CPU/I/O cũng có budget riêng.

**Câu hỏi để đánh giá:** Job có memory.max đúng nhưng host vẫn OOM vì những process không nằm trong budget ấy không? Có ai được phép chạy thêm job ngoài scheduler không? Ai sở hữu quyền sửa cgroup cha?

## 14. Giám sát, logging và cảnh báo cho rootless service

### 14.1. Các nguồn quan sát cần ghép

| Lớp | Thông tin | Điều muốn phát hiện |
|---|---|---|
| Host/kernel | Memory pressure, disk pressure, OOM, kernel log | Node cạn tài nguyên, lỗi ngoài container |
| cgroup v2 | `memory.events`, `cpu.stat`, `pids.events`, usage/limits | Limit thực đã kích hoạt/throttle/OOM chưa |
| systemd user manager | Unit state, restart count, exit code, cgroup, user session | Service mất sau logout, restart loop, error startup |
| Docker/Podman runtime | Container state, inspect/config, events, disk usage | Engine không nhận limit, crash, image/volume issue |
| Ứng dụng | Latency, queue depth, request errors, saturation | Hạn mức quá thấp gây lỗi nghiệp vụ |
| CI/job orchestrator | Queue time, concurrency, timeouts, artifact size | Quota chưa phù hợp với lịch chạy |
| Audit/IAM | Socket access, service unit changes, registry login | Quyền điều khiển runtime hoặc credential bị lạm dụng |

Không chỉ đo **tổng memory usage của host**. Với rootless nhiều job, cần phân biệt **per-container, parent user slice và các process không thuộc container** để tìm nguyên nhân thật.

### 14.2. Lệnh quan sát nhật ký systemd

~~~bash
# Khi rootless daemon do user manager quản lý:
journalctl --user -u docker.service --since "1 hour ago" --no-pager

# Khi Podman Quadlet sinh unit ứng dụng:
journalctl --user -u orders-api.service --since "1 hour ago" --no-pager

# Trạng thái unit:
systemctl --user status orders-api.service --no-pager
~~~

**Không giả định tất cả log container đều được ghi trong user journal**. Podman/Docker logging driver và cấu hình log có thể gửi output tới journald, file hoặc backend khác. Thu log đủ để điều tra, nhưng không đưa private key, bearer token, registry password hoặc dữ liệu khách hàng vào log.

### 14.3. Alert minh họa

| Alert | Ngưỡng gợi ý để thử nghiệm | Kết luận không nên vội đưa ra |
|---|---|---|
| Rootless engine service không active ngoài maintenance window | Theo SLO của CI | Chưa biết daemon crash hay bị dừng có chủ đích |
| `memory.events:oom_kill` tăng | Bất kỳ lần OOM không dự kiến | Không tự suy ra mã độc; có thể app memory spike |
| CPU throttling tăng kèm latency | Theo baseline workload | Không tự cho rằng CPU limit sai; có thể job burst hợp lệ |
| `pids.current` gần `pids.max` | Ví dụ hơn 80% sustained | Không kết luận fork bomb; worker pool có thể tăng hợp lệ |
| Disk/inodes user data root gần đầy | Theo capacity và thời gian phản ứng | Chưa chắc do image cache, có thể log hoặc volume |
| Docker cgroup driver đổi từ `systemd` sang `none` | Bất kỳ thay đổi ngoài rollout | Cần kiểm tra context/daemon và nguyên nhân |
| Rootless socket owner/mode thay đổi | Bất kỳ thay đổi ngoài policy | Cần xác minh service manager/rotation hợp lệ |
| Container image digest thay ngoài pipeline | Theo baseline digest | Có thể rollout đã duyệt nhưng chưa đồng bộ inventory |

Ngưỡng cần tuning theo workload, profile tài nguyên, lịch CI và khả năng xử lý. Không dùng một tỷ lệ chung cho mọi ứng dụng và không coi alert đơn lẻ là bằng chứng xâm nhập.

## 15. Bảo vệ tài khoản rootless và tích hợp secret/registry

Một service chạy rootless vẫn thuộc **một principal host**, ví dụ `ci-runner` hoặc `orders-svc`. Đặc quyền của user này quyết định phạm vi file, socket, registry token và cloud credential mà workload hoặc daemon có thể tác động tới.

### 15.1. Nguyên tắc tài khoản dịch vụ riêng

- Dùng user riêng cho workload/runner có mức tin cậy khác nhau khi thiết kế yêu cầu.
- Không dùng user cá nhân có SSH keys, thư mục home và credential rộng để chạy image không tin cậy lâu dài.
- Hạn chế đọc/ghi rootless data root, socket và các volumes của user khác.
- Quản lý login/linger và service ownership như phần của baseline host.
- Tách quyền người triển khai, người đọc log và người có thể gọi runtime API.
- Không thêm user vào nhóm `docker` của daemon rootful chỉ để vượt lỗi truy cập engine rootless.

### 15.2. Cấu hình và credential không nên nhúng vào unit

Không đặt password/token trong `ExecStart=`, `Environment=` hoặc `PodmanArgs` nếu những giá trị đó có thể xuất hiện trong unit file, process argv, metadata hoặc log. Với secret thật:

1. Chọn secret manager/credential helper hoặc cơ chế cấp phát ngắn hạn được nền tảng hỗ trợ.
2. Giới hạn file mode, owner và lifetime của secret được cung cấp cho user service.
3. Xác định khả năng reload/rotation mà không phải restart toàn bộ host.
4. Không in token trong debug logs/CI output; áp redaction.
5. Đánh giá quyền gọi registry/cloud: chỉ read/pull khi job không cần push.

`~/.docker/config.json` hoặc các vị trí Podman auth theo XDG có thể liên quan credential; chúng có thể bị ảnh hưởng khi dùng một user home chung. Khi lưu artifact/debug bundle, không sao chép toàn bộ home/runtime dir nếu chưa phân loại.

### 15.3. Socket API là ranh giới tin cậy

Nếu nhiều job độc lập có quyền truy cập **một rootless daemon socket**, chúng có thể ảnh hưởng container, image, volume và file do **cùng host user** sở hữu. Rootless giảm đặc quyền so với daemon rootful, nhưng **không tự tạo cách ly tenant mạnh giữa các job cùng user**.

Với CI chạy mã của bên không tin cậy, có thể cần thêm **ephemeral VM/node**, host service user riêng theo job hoặc runtime có sandboxing được hỗ trợ. Đánh giá mức cô lập mong muốn thay vì chỉ kiểm tra flag rootless.

## 16. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần thu | Hướng giải quyết |
|---|---|---|---|
| Docker rootless `--memory` không có hiệu lực | Cgroup driver none, cgroup v1, thiếu delegation/controller | `docker info`, `memory.max` và parent, daemon logs | Khắc phục hỗ trợ cgroup v2/systemd theo vendor; không khẳng định limit đã bật |
| Podman báo lỗi set cgroup | User manager không delegate hoặc driver/OCI runtime không hỗ trợ | `podman info`, PID cgroup, audit/syslog | Sử dụng cgroup manager/hạ tầng hỗ trợ hoặc điều chỉnh thiết kế |
| Container OOM dù memory limit lớn hơn RSS | Memory accounting/cache, parent cgroup hoặc workload burst | `memory.events`, current/max, kernel journal, app metrics | Đo đúng cgroup, profile memory và điều chỉnh budget |
| CPU latency tăng sau hạn mức | Quota thấp, CPU throttling hoặc host overload | `cpu.stat`, throughput, parent cgroup | Tinh chỉnh quota, giới hạn concurrency hoặc mở rộng capacity |
| App không tạo được thread/process | `pids.max`/`TasksMax` quá thấp | `pids.current`, `pids.events`, error logs | Tính peak thread thực và điều chỉnh limit tối thiểu đủ dùng |
| Host báo ENOSPC mặc dù memory chưa đầy | Image cache, logs, build layer, volume, inode/quota | `df -h`, `df -i`, runtime disk usage | Quota/retention/cleanup qua công cụ hỗ trợ, không xóa state bừa |
| Rootless socket biến mất sau logout | User manager/session lifecycle, lingering chưa phù hợp | `loginctl show-user`, journal, socket path | Thiết kế service user/linger đúng policy; không chmod socket |
| `systemctl --user` báo không kết nối được bus | User manager/session/DBus/XDG runtime env không sẵn | `id`, `XDG_RUNTIME_DIR`, login/session | Truy cập user session chính thức, không tự tạo thư mục runtime `0777` |
| Quadlet không sinh unit | Sai vị trí file, syntax, thiếu version/generator hoặc reload | `systemctl --user cat`, generator logs, Podman docs | Sửa cấu hình theo version, dùng user manager thật |
| Unit active nhưng API lỗi | App chưa ready, DB unavailable, permission volume | App logs, healthcheck, socket/port, errno | Bổ sung readiness/retry và sửa quyền đúng scope |
| Rootless port 80 không publish được | Quyền bind low port, backend network, firewall | Runtime logs, port config, kernel policy | Dùng cổng cao + proxy/ingress; không mở quyền host đại trà |
| Container mất sau host reboot | Restart/service install, volumes, image cache, user lingering | Boot journal, user service, Podman/Docker state | Quản lý unit/restore theo quy trình, test reboot lab |
| Rootless data volume không ghi được | UID mapping, mode/ACL, mount read-only, LSM | `id`, `uid_map`, `stat`, `findmnt` | Provision owner/ACL hoặc volume phù hợp, không `chmod 777` |
| Disk quota đã đặt nhưng image cache tiếp tục lớn | Quota áp sai filesystem, storage driver hoặc nhánh user | Device/mount/driver, quota report, runtime data path | Kiểm chứng quota trên dữ liệu thực và lịch GC |

### 16.1. Điều tra cgroup theo phương pháp 5 bước

1. **Tái hiện chính xác bối cảnh:** Container nào, engine context nào, PID nào, host user nào?
2. **Đọc ý định:** CLI, Quadlet/user unit, CI scheduler, image và runtime version.
3. **Đọc hiệu lực:** cgroup v2 files ở container/host, controller delegation và parent limits.
4. **Đọc tác động:** latency, OOM/throttling/PIDs events, disk và logs.
5. **Khắc phục có kiểm soát:** Đổi policy/limit trên môi trường lab, xác minh lại hành vi hợp lệ và rollback nếu không đạt.

**Không chữa lỗi bằng đặc quyền rộng hơn** trước khi xác định vấn đề. Việc chuyển engine rootless về rootful hay dùng `--privileged` có thể làm mất lớp phòng vệ mà không xử lý nguyên nhân cgroup/volume.

## 17. Thực hành an toàn: kiểm tra và thiết kế resource policy

Các bài tập hướng đến **quan sát và phân tích**, sử dụng VM lab được cấp quyền. Không thực hiện thử nghiệm cố tình làm cạn RAM, fork bomb hoặc xóa runtime storage trên host chia sẻ/production.

### Lab A — Phân biệt cgroup v2 với resource limit có hiệu lực

Cho kết quả giả định:

~~~text
Host kernel: cgroup v2
Docker engine: rootless=true
Docker CgroupDriver: none
docker run CLI: --memory=512m --cpus=1 --pids-limit=128
Container cgroup memory.max: max
Container cgroup cpu.max: max 100000
Container cgroup pids.max: max
~~~

**Câu hỏi:** Đã giới hạn RAM, CPU, PIDs thành công chưa? Cần xác minh thêm gì?

**Đáp án gợi ý:** Chưa đủ bằng chứng giới hạn có hiệu lực; các file tại nhánh quan sát đều biểu diễn không có hard limit. Kiểm tra đúng PID/nhánh, parent cgroup, user manager/delegation và runtime logs. Vì driver là `none`, không nên khẳng định các flags đang được áp. Phải xử lý môi trường hỗ trợ cgroup theo vendor hoặc chạy job trong một ranh giới tài nguyên khác được kiểm soát.

### Lab B — Đọc CPU quota từ `cpu.max`

Cho ba giá trị ở cùng chu kỳ:

~~~text
Container A:  100000 100000
Container B:   50000 100000
Container C:     max 100000
~~~

1. A có quota tương đương bao nhiêu CPU?
2. B có quota tương đương bao nhiêu CPU?
3. C có hard CPU quota tại nhánh được quan sát không?
4. Nếu cgroup cha chỉ cho phép tối đa 1 CPU và cả A/B cùng chạy, có thể bảo đảm A dùng 1 CPU và B dùng 0,5 CPU đồng thời không?

**Đáp án:** A khoảng 1 CPU, B khoảng 0,5 CPU, C không có hard quota tại nhánh ấy. Nếu parent chỉ có tối đa 1 CPU thì tổng sử dụng của nhánh con bị giới hạn bởi parent; không thể suy ra A+B luôn đồng thời đạt 1,5 CPU. CPU sharing/competition và throttling ảnh hưởng kết quả.

### Lab C — Đọc thống kê OOM và khả năng tự phục hồi

Giả sử một service có:

~~~text
memory.max:      536870912
memory.current:  420000000
memory.events:
  low 0
  high 0
  max 15
  oom 2
  oom_kill 1

systemd service: active
restart count:   3
application error rate: tăng sau deploy
~~~

Phân tích:

1. Có bằng chứng OOM trong cgroup không?
2. Vì sao `active` không có nghĩa hệ thống khỏe?
3. Giới hạn hard có thể quá thấp, app memory leak hay parent pressure? Cần dữ liệu nào để phân biệt?
4. Có nên nâng limit ngay lên toàn bộ RAM host không?

**Gợi ý:** `oom_kill` tăng cho thấy OOM kill đã xảy ra theo số liệu của cgroup. Service có thể được restart và đang active, nhưng nghiệp vụ vẫn bị lỗi. Cần so deploy, request concurrency, memory profile, parent events, host capacity, restart logs và thời điểm metric thay đổi. Điều chỉnh limit theo capacity và test, không cấp toàn host cho một job.

### Lab D — Xem xét thiết kế Quadlet

Cho đoạn cấu hình rút gọn:

~~~ini
[Container]
Image=registry.example.invalid/team/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
PublishPort=0.0.0.0:8080:8080
PodmanArgs=--memory=512m --cpus=1 --pids-limit=16

[Service]
Restart=always
RestartSec=1s
~~~

**Câu hỏi:**

1. Có nguy cơ nào khi publish ra mọi IPv4 interface, trong khi API chỉ cần reverse proxy local?
2. `--pids-limit=16` có phù hợp mọi web server không?
3. `Restart=always` kết hợp `RestartSec=1s` có nguy cơ gì khi app chết do OOM/misconfig?
4. Vì sao chưa thể tuyên bố resource limit hoạt động?
5. Cần thêm những kiểm soát nào về user, caps, rootfs, secret và volume?

**Gợi ý:** Cân nhắc bind `127.0.0.1`; đo thread/process peak trước khi chọn PIDs limit; dùng restart backoff và alert; xác minh cgroup controller; dùng UID non-root, capability tối thiểu, secret provisioning, image digest thật đã duyệt và data volume đúng quyền.

### Lab E — Thiết kế budget cho runner nhiều job

Host lab có 12 GiB RAM, dự kiến dành 3 GiB cho OS/daemon/agents, còn 9 GiB cho jobs và đệm. Có tối đa 3 jobs chạy đồng thời, mỗi job có memory limit 2 GiB.

**Câu hỏi:**

1. Tổng trần lý thuyết của ba jobs là bao nhiêu?
2. Khoảng 9 GiB dành cho jobs/đệm có đủ trong ví dụ không?
3. Nếu một job gây disk pressure, memory limit có chặn được không?
4. Nếu service user cgroup cha chỉ 4 GiB, ba job có thể đồng thời dùng 6 GiB không?
5. Nên thêm các loại limit/monitoring nào?

**Đáp án:** Tổng trần là 6 GiB; trong budget 9 GiB còn 3 GiB dành cho đệm/chi phí được tính trong phạm vi thiết kế, nhưng vẫn cần đo thực. Memory limit không thay disk quota. Parent 4 GiB có thể làm tổng usage bị bó trước trần riêng. Cần disk/inode quota, PIDs, CPU, I/O theo khả năng, concurrency limit, log rotation và cảnh báo.

### Lab F — Kiểm tra vòng đời dịch vụ qua bảng sự kiện

Một rootless service chỉ chạy khi admin đăng nhập; sau reboot host, log trống và API không hoạt động dù container có `Restart=always`.

Xác định **điểm kiểm tra theo thứ tự**:

1. User manager có được kích hoạt sau boot theo chính sách không?
2. `Linger` và user unit/Quadlet install policy được cấu hình ra sao?
3. Rootless daemon/socket có tồn tại và owner/mode đúng không?
4. Image/volume có hiện diện, key/registry auth còn hiệu lực và network đã sẵn sàng chưa?
5. Application service có start không, exit code/healthcheck thế nào?
6. Cgroup limits có được áp lại sau reboot không?

**Gợi ý:** Một restart policy của container không thay thế systemd user service lifecycle. Sửa bằng provisioning và kiểm thử boot theo vendor; tránh dùng rootful daemon hoặc mở socket ra mạng để “làm job tự chạy”.

## 18. Tình huống nghiệp vụ: ứng dụng API rootless trên một VM

### 18.1. Yêu cầu đề bài

Nhóm chạy `orders-api` qua Podman rootless trên một VM Linux. Ứng dụng nhận HTTP qua reverse proxy host, đọc secret từ cơ chế được duyệt, ghi state vào volume riêng. Kỳ vọng:

- Không cần host root cho container app hoặc engine.
- RAM tối đa mục tiêu 512 MiB, CPU khoảng 1 CPU, tối đa 128 task.
- Chỉ mở cổng loopback cho reverse proxy; không publish trực tiếp vào Internet.
- Có startup sau reboot, restart có backoff và logs tập trung.
- Mọi image được pin theo digest đã xác minh; có SBOM và hồ sơ lỗ hổng.

### 18.2. Thiết kế theo lớp

| Lớp | Lựa chọn | Bằng chứng phải có |
|---|---|---|
| Host OS | Kernel cgroup v2, systemd user manager, user namespace rootless được hỗ trợ | `/proc/self/cgroup`, `podman info`, host docs |
| Tài khoản | `orders-svc` không có quyền host admin/cloud rộng | UID/GID, ACL/socket, IAM inventory |
| Container | `User=10001:10001`, drop capabilities, no-new-privileges, read-only rootfs | Inspect/process identity, policy |
| Resource | Memory 512 MiB, CPU 1, PIDs 128 | `memory.max`, `cpu.max`, `pids.max` tại đúng cgroup |
| Network | Publish loopback, reverse proxy + TLS | Socket listener, firewall, request test |
| Storage | Volume state riêng và quota; rootfs không ghi được | DAC/ACL, mount, quota, app write test |
| Secret | Đúng secret scope và phương thức cung cấp | Quyền đọc, rotation test, không lộ log |
| Vòng đời | Quadlet user service + linger theo policy | Boot/reboot test, journal, restart count |
| Monitoring | OOM/throttling/PIDs, disk, app latency, runtime events | Dashboards, alert test, retention |
| Supply chain | Digest đã verify, SBOM/scan, registry IAM | Provenance/admission, image metadata |

### 18.3. Phép thử chấp nhận

**Chức năng:**

1. Reboot VM lab; API khởi động mà không cần login tương tác và chỉ trả lời qua reverse proxy.
2. App ghi state vào volume cho phép; không ghi được vào rootfs ngoài vùng được mở.
3. Secret được cấp đúng theo chính sách, không xuất hiện trong log.
4. Sau lần restart có kiểm soát, không mất dữ liệu đã commit.

**Bảo mật:**

1. Runtime thực sự rootless; tài khoản host và socket không có quyền rộng.
2. Process ứng dụng trong container non-root; không dùng privileged hoặc capability không cần.
3. Memory/CPU/PIDs có file cgroup giới hạn đúng ở kernel và nằm trong parent budget.
4. Host chỉ lắng nghe trên địa chỉ dự kiến; egress được kiểm soát theo nhu cầu.
5. Job ở tài khoản khác không truy cập được container/volume/secret/socket này.

**Vận hành:**

1. Có log chỉ rõ nguyên nhân khi service fail do permission hoặc registry outage.
2. Restart policy không tạo crash loop vô hạn.
3. Alert phát hiện OOM, disk/inode pressure và service không active.
4. Có quy trình rollback bản image/config mà không mất state.

Nếu một trong những phép thử quan trọng không đạt, không ghi “rootless deployment thành công” chỉ vì lệnh `podman run` trả về container ID.

## 19. Ứng phó sự cố khi limit hoặc service lifecycle thất bại

### 19.1. Tình huống A — Job làm cạn RAM của host

1. Ghi thời điểm, host/user/process, runtime context, cgroup placement, memory usage, OOM events và ứng dụng liên quan.
2. Xác định `--memory` đã được yêu cầu hay chưa, có được áp vào kernel không, controller và parent limit thế nào.
3. Nếu có job tiếp tục gây áp lực, cô lập/stop theo playbook được phép; tránh giết bừa daemon chứa nhiều job.
4. Xem lại CI concurrency, memory profile và limit của user slice/job.
5. Khắc phục trong staging, kiểm tra OOM/latency rồi triển khai theo canary.

Không đổ lỗi ngay cho “rootless kém an toàn”; nguyên nhân có thể là thiếu cgroup delegation, thiếu quota hoặc lập budget chưa phù hợp.

### 19.2. Tình huống B — Docker socket mở quyền sai

1. Lưu socket owner/mode/ACL và đường dẫn thực tế trước khi sửa.
2. Kiểm tra tài khoản/process nào có quyền truy cập và hoạt động runtime tương ứng.
3. Khôi phục cấu hình socket/user service theo vendor và chính sách; không chỉ chmod tạm mà bỏ quên nguồn tạo socket.
4. Đánh giá container, volumes và registry/cloud credentials trong phạm vi user host.
5. Kiểm soát quyền truy cập, giám sát và thay credential nếu có bằng chứng hoặc nghi vấn hợp lý.

### 19.3. Tình huống C — Service không khởi động sau reboot

1. Xác minh user manager/linger và user unit/Quadlet; dùng journal ở boot mới.
2. Kiểm tra runtime socket và daemon, network readiness, image digest, volume, secret và cgroup constraints.
3. Phân biệt engine fail, generated unit fail, app fail hay healthcheck fail.
4. Sửa cơ chế provisioning/lifecycle đã kiểm soát; test thêm reboot/logout.
5. Cập nhật runbook và alert để giảm thời gian phát hiện.

### 19.4. Thu thập chứng cứ mà không làm nặng thêm sự cố

Không chạy stress tool không giới hạn trong thời điểm host đang OOM. Ưu tiên metadata, logs được phân quyền, metrics/cgroup counters, bản cấu hình đã redacted và timeline. Với sự cố có dấu hiệu mã độc, bảo toàn image digest, audit và credential scope theo quy trình incident response; **resource limit chỉ là một lớp giảm tác động**, không thay điều tra nguồn xâm nhập.

## 20. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Rootless Docker đã bật thì RAM tự giới hạn.” | Rootless giảm quyền host, còn RAM cần cgroup/controller limit được áp thật. |
| “Có cgroup v2 nghĩa là mọi user đều được điều khiển mọi controller.” | Cần delegation và quyền trên nhánh cgroup phù hợp. |
| “CLI nhận `--memory=512m` nghĩa là kernel đã enforce.” | Phải xem runtime/cgroup và parent, đặc biệt nếu rootless driver là `none`. |
| “`--cpus=1` khóa tiến trình vào CPU số 1.” | Nó thường là quota tương đương một CPU, không phải CPU affinity. |
| “CPU weight là trần CPU.” | Weight phân phối tương đối khi tranh chấp; hard quota là cơ chế khác. |
| “`memory.current` thấp thì app không thể OOM.” | Memory có thể tăng đột ngột, parent limit hoặc memory pressure khác tác động. |
| “`pids-limit` chỉ đếm số chương trình chính.” | PIDs controller tính task, bao gồm threads theo ngữ nghĩa kernel. |
| “Disk đầy có thể khắc phục bằng tăng memory limit.” | Disk quota, cache, volumes/log retention là vấn đề khác. |
| “I/O limit tự hạn chế dung lượng image cache.” | Throttling I/O không thay filesystem quota. |
| “Có `Restart=always` thì container tự lên sau mọi reboot.” | Cần user manager/daemon startup, service install, linger, storage/network và runtime đúng. |
| “Unit systemd `active` thì API chắc chắn healthy.” | Cần readiness/healthcheck và kiểm tra nghiệp vụ. |
| “Đặt MemoryMax trên daemon sẽ chia đều RAM cho các container.” | Cần xem cgroup hierarchy và placement; quá thấp có thể giết daemon. |
| “Tài khoản rootless có thể dùng chung cho mọi job không tin cậy.” | Cùng user/socket/volume là ranh giới chia sẻ; có thể cần tách VM/node. |
| “Socket rootless không cần bảo vệ vì daemon không root.” | Quyền socket vẫn điều khiển tài sản của host user. |
| “Linger là lệnh vô hại chỉ để sửa logout.” | Thay đổi vòng đời user service trên host; cần chính sách và audit. |
| “Dùng `--privileged` sẽ làm cgroup rootless hoạt động ổn.” | Có thể suy yếu ranh giới khác mà không giải quyết delegation. |
| “Container chạy Rootless nên không cần SBOM/registry scan.” | Supply chain và runtime resources là hai lớp rủi ro khác nhau. |
| “Mọi Quadlet có cú pháp giống nhau qua các phiên bản.” | Cần validate generator/systemd/Podman version và unit thực tạo. |

## 21. Checklist nghiệm thu rootless service có giới hạn tài nguyên

- [ ] Ghi rõ host user, engine/runtime, Docker context/Podman mode và phiên bản OS/kernel.
- [ ] Xác minh engine rootless **thật**, không suy ra chỉ từ `USER` của image hoặc UID của Docker client.
- [ ] Host hỗ trợ cgroup v2; controller, systemd delegation và cgroup manager phù hợp.
- [ ] Từng container có CPU/memory/PIDs limit đúng theo nhu cầu và đã được đọc lại **trong kernel cgroup đúng nhánh**.
- [ ] Parent user slice/service budget, số job song song và host headroom được tính toán/giám sát.
- [ ] Có disk quota/inode quota hoặc cơ chế giới hạn storage cùng log rotation/cache retention thích hợp.
- [ ] I/O và network controls được xác minh theo filesystem/network backend, không nhầm với memory/cgroup flags.
- [ ] Dịch vụ rootless chạy dưới tài khoản riêng có quyền tối thiểu, không dùng user cá nhân quyền rộng.
- [ ] Unix socket runtime có owner/mode/ACL đúng, không mount vào workload không tin cậy.
- [ ] User manager, `XDG_RUNTIME_DIR`, service install/enable policy và lingering được quản trị chính thức.
- [ ] Có thử nghiệm reboot, logout, crash, stop và restart; bảo toàn data volume và readiness.
- [ ] Với Quadlet, file nguồn được version/review, generator tạo đúng unit, log và options đúng phiên bản.
- [ ] App chạy non-root nếu phù hợp; drop capabilities, no-new-privileges, rootfs read-only và mount quyền tối thiểu.
- [ ] Secret/registry token không nằm trong unit/argv/log; có scope, rotation và quyền host phù hợp.
- [ ] Monitoring xem OOM, CPU throttling, PIDs, disk, service state, crash loop và application health.
- [ ] Incident response/rollback không cần mở socket `0777`, chạy rootful hoặc cấp privileged đại trà.
- [ ] Image được pin digest, có SBOM/quét CVE, provenance/chữ ký và quy trình phát hành bảo mật.
- [ ] Có owner, tài liệu phiên bản OS/runtime/systemd và bằng chứng nghiệm thu thực tế.

## 22. Tổng kết

**Rootless runtime giải quyết đặc quyền của engine/container đối với host; cgroups giải quyết kế toán và giới hạn tài nguyên; systemd user services giải quyết vòng đời, khởi động, restart và log.** Các cơ chế này kết hợp nhưng không thay thế nhau. Một service có thể rootless mà không được giới hạn RAM; một container có thể khai báo RAM limit mà kernel chưa áp; một Quadlet unit có thể `active` trong khi API vẫn chưa healthy.

Đối với mô-đun **DEVSECOPS_CONTAINER_SECURITY**, hardening hiệu quả cần đi từ **artifact tin cậy → workload non-root/rootless phù hợp → giới hạn CPU/RAM/PIDs/disk có hiệu lực → socket và secret được bảo vệ → service lifecycle có kiểm soát → runtime monitoring và khả năng khôi phục**. Cấu hình đạt yêu cầu chỉ khi nó vừa **giảm được quyền không cần thiết**, vừa **chịu được tải hợp lệ**, vừa có **bằng chứng kernel/runtime/ứng dụng**, không chỉ là vài flag trên CLI.

## Tài liệu tham khảo

1. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): yêu cầu cgroup v2/systemd, cgroup driver, daemon user service, socket và các giới hạn rootless.
2. [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): giới hạn CPU, memory, swap và các tham số container.
3. [Podman Documentation](https://docs.podman.io/): chạy rootless, cgroups, inspect, volume và networking theo phiên bản.
4. [Podman — Quadlet/systemd unit documentation](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html): `.container`, `PodmanArgs`, user unit và systemd generator.
5. [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): cây cgroup, delegation, CPU/memory/PIDs/I/O controllers và event counters.
6. [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): `MemoryMax`, `MemoryHigh`, `CPUQuota`, `TasksMax` và tổ chức cgroups.
7. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): môi trường thực thi, tài nguyên và sandbox của service.
8. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): restart, stop, timeout và trạng thái của service.
9. [loginctl](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html): user session và lingering của user manager.
10. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): resource requests/limits tại tầng điều phối, đối chiếu với kiểm soát cgroup.
11. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): phòng vệ container nhiều lớp, từ image/registry đến host và runtime.

> **Lưu ý áp dụng:** Tên controller, đường cgroup, khả năng delegation, rootless networking, lifecycle của user manager và cú pháp Quadlet phụ thuộc kernel, distro, systemd, Docker/Podman, OCI runtime và phiên bản của chúng. Các lệnh minh họa chủ yếu là **kiểm tra chỉ đọc**; mọi thay đổi service, linger hoặc resource limit trên host thật phải được triển khai theo quy trình có thẩm quyền, canary, theo dõi ảnh hưởng và phương án rollback.
