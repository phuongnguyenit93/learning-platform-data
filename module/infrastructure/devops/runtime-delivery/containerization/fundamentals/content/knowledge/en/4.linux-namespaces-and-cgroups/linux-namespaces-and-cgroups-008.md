# Cgroup namespace và cách quan sát cây phân cấp tài nguyên

Trong chương **Cơ chế cô lập bằng Linux namespaces và cgroups**, cgroup namespace và cây phân cấp cgroups giúp giải thích cách Linux hiển thị, nhóm và kiểm soát tài nguyên của tiến trình. Đây là phần quan trọng của **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**: container sử dụng namespaces để cô lập góc nhìn về hệ thống, còn cgroups để theo dõi và giới hạn tài nguyên như CPU, bộ nhớ, số lượng tiến trình và I/O.

Khi chạy một container, người dùng có thể thấy một đường dẫn cgroup ngắn hoặc chỉ thấy dấu gạch chéo ở đầu cây, trong khi trên host tiến trình đó nằm sâu trong một nhánh như systemd slice hoặc thư mục do container runtime quản lý. Hiểu cgroup namespace giúp giải thích sự khác nhau giữa góc nhìn bên trong container và cấu trúc thật trên host, đồng thời tránh nhầm lẫn rằng việc ẩn đường dẫn cha đồng nghĩa với việc thoát khỏi giới hạn tài nguyên của cha.

## 1. Cgroups và cây phân cấp tài nguyên

Control groups, thường gọi là **cgroups**, là cơ chế của Linux để tổ chức tiến trình thành các nhóm và áp dụng chính sách tài nguyên cho từng nhóm. Kernel có thể ghi nhận mức sử dụng, giới hạn hoặc phân phối tài nguyên dựa trên các controller được bật.

Các controller thường gặp:

- **CPU:** giới hạn thời gian CPU hoặc đặt trọng số tương đối giữa các nhóm.
- **Memory:** theo dõi bộ nhớ đang dùng, đặt ngưỡng và giới hạn bộ nhớ.
- **PIDs:** giới hạn số lượng task mà một nhóm có thể tạo.
- **I/O:** theo dõi hoặc điều tiết hoạt động đọc ghi thiết bị block, tùy controller và loại storage.
- **CPU accounting và pressure:** cung cấp số liệu về thời gian CPU và áp lực tài nguyên để phục vụ quan sát.

Cgroups tổ chức các nhóm theo dạng cây. Mỗi nhóm có thể có nhóm con; chính sách ở nhóm cha có thể ảnh hưởng đến toàn bộ nhánh bên dưới. Tiến trình được gắn vào một cgroup tại một vị trí trong cây, và các tiến trình con thường kế thừa membership của tiến trình tạo ra chúng, trừ khi được chuyển nhóm bằng cơ chế có quyền phù hợp.

Ví dụ một cây tài nguyên trên host:

~~~text
/
└── system.slice
    ├── ssh.service
    ├── docker.service
    └── container-runtime.slice
        ├── container-a.scope
        │   ├── app process
        │   └── worker process
        └── container-b.scope
            └── web process
~~~

Tên và cấu trúc thực tế phụ thuộc vào init system, cgroup driver, runtime và cách phân phối Linux. Với systemd, workload có thể xuất hiện dưới các slice, service hoặc scope. Với cgroupfs driver, đường dẫn có thể có cấu trúc khác. Không nên dựa vào một tên thư mục cố định để nhận diện container trên mọi máy.

### 1.1. Vì sao cgroups có tính phân cấp?

Giả sử một máy có một nhóm cha dành cho toàn bộ workload ứng dụng. Nhóm cha có giới hạn bộ nhớ 4 GiB. Bên dưới nó có hai nhóm con, một nhóm cho API và một nhóm cho worker. Dù mỗi nhóm con có thể được cấu hình giới hạn riêng, tổng mức tiêu thụ của cả hai vẫn chịu ảnh hưởng bởi giới hạn ở nhóm cha.

~~~text
application.slice
  memory.max = 4 GiB
  |
  +-- api.service
  |     memory.max = 3 GiB
  |
  +-- worker.service
        memory.max = 2 GiB
~~~

Hai giá trị giới hạn của nhóm con không tạo ra 5 GiB bộ nhớ mới. Nhóm API và worker cạnh tranh trong ngân sách mà nhóm cha được phép sử dụng. Nếu nhóm cha đạt giới hạn, workload bên dưới có thể chịu áp lực hoặc bị kernel xử lý theo chính sách memory của nhóm.

Cần phân biệt:

- **Giới hạn ở nhóm cha:** ràng buộc tổng thể cho nhánh.
- **Giới hạn ở nhóm con:** ràng buộc riêng cho workload đó.
- **Mức sử dụng hiện tại:** số liệu kernel ghi nhận tại thời điểm quan sát.
- **Trọng số hoặc quota:** cách phân chia tài nguyên khi có cạnh tranh hoặc cách giới hạn tốc độ sử dụng.

Một nhóm có giới hạn riêng không thể tự nâng giới hạn vượt quá khả năng mà các nhóm cha cho phép.

## 2. Cgroup namespace là gì?

**Cgroup namespace** là một Linux namespace giới hạn góc nhìn của tiến trình đối với đường dẫn trong cây cgroups. Khi tiến trình ở trong cgroup namespace, kernel trình bày cgroup hiện tại của namespace như gốc của cây mà tiến trình nhìn thấy. Các đường dẫn cgroup được hiển thị qua một số giao diện như **/proc/<pid>/cgroup** được biểu diễn tương đối với gốc đó.

Ví dụ, trên host một tiến trình container có thể thuộc đường dẫn:

~~~text
/system.slice/docker-abc123.scope
~~~

Khi container dùng cgroup namespace riêng, tiến trình bên trong có thể nhìn thấy đường dẫn tương đối:

~~~text
/
~~~

hoặc một đường dẫn ngắn hơn bắt đầu từ gốc namespace, tùy cách runtime tổ chức cgroup và mount. Host vẫn có thể quan sát đường dẫn đầy đủ trong cây của host.

Cgroup namespace được đưa vào Linux để cung cấp góc nhìn phù hợp cho container. Nó giúp tiến trình bên trong không cần thấy toàn bộ cấu trúc quản lý workload của host. Tuy nhiên, cgroup namespace chỉ thay đổi cách nhìn về cây cgroups; nó không tạo ra một kernel riêng và cũng không tạo ra một ngân sách CPU hay memory độc lập.

### 2.1. Cgroup namespace không xóa giới hạn của nhóm cha

Giả sử container nằm trong nhóm cgroup của host có giới hạn bộ nhớ 512 MiB. Container có cgroup namespace riêng và chỉ nhìn thấy một cây bắt đầu từ dấu gạch chéo. Tiến trình trong container vẫn chịu giới hạn 512 MiB do nhóm cha hoặc nhóm chứa nó áp dụng.

Cgroup namespace không cho phép container:

- Thoát khỏi giới hạn CPU hoặc memory của nhóm cha.
- Tự tăng quota tài nguyên của host.
- Nhìn thấy hoặc điều khiển mọi nhóm cgroup khác trên host.
- Tạo ra một hệ thống cgroup độc lập có tài nguyên riêng mà không có quyền và cấu hình phù hợp.
- Bỏ qua các chính sách do runtime hoặc hệ điều hành host thiết lập.

Muốn thay đổi giới hạn cgroup, tiến trình phải có quyền phù hợp và controller tương ứng phải được cấu hình. Trong môi trường container thông thường, quyền ghi các file điều khiển cgroup thường bị giới hạn.

### 2.2. Phân biệt cgroup namespace với các namespace khác

Các Linux namespaces cô lập những góc nhìn khác nhau:

| Namespace | Góc nhìn được cô lập |
|---|---|
| PID | ID tiến trình và cây tiến trình mà tiến trình nhìn thấy |
| Network | Network devices, routes, sockets và network stack |
| Mount | Cây mount và filesystem được gắn |
| UTS | Hostname và domain name |
| IPC | Một số tài nguyên giao tiếp liên tiến trình |
| User | UID/GID và ánh xạ quyền người dùng |
| Cgroup | Đường dẫn và gốc nhìn thấy của cây cgroups |
| Time | Một số đồng hồ và độ lệch thời gian được hỗ trợ bởi kernel |

PID namespace giúp container có góc nhìn tiến trình riêng. Cgroup namespace giúp container có góc nhìn riêng về vị trí trong cây quản lý tài nguyên. Cgroups vẫn là cơ chế thực thi chính sách tài nguyên; namespace không thay thế controller.

## 3. Cgroup v1 và cgroup v2

Linux có hai thế hệ tổ chức cgroups phổ biến.

**Cgroup v1** cho phép các controller được gắn vào nhiều hierarchy riêng. Ví dụ CPU và memory có thể nằm trên các mount khác nhau, với cấu trúc và tên file điều khiển khác nhau.

**Cgroup v2** sử dụng một unified hierarchy, trong đó các controller được quản lý dưới một cây thống nhất. Cách tổ chức này giúp mô hình phân cấp nhất quán hơn và cung cấp bộ giao diện điều khiển thống nhất.

| Nội dung | Cgroup v1 | Cgroup v2 |
|---|---|---|
| Cấu trúc | Nhiều hierarchy theo controller hoặc nhóm controller | Một unified hierarchy |
| Mount | Có thể có nhiều mount cgroup | Thường dùng một mount cgroup2 |
| Tên file | Thay đổi theo controller | Giao diện thống nhất hơn |
| CPU quota | Thường dùng cpu.cfs_quota_us và cpu.cfs_period_us | Dùng cpu.max |
| Memory limit | Thường dùng memory.limit_in_bytes | Dùng memory.max |
| Quan sát | Cần xác định mount và hierarchy của controller | Có thể bắt đầu từ /sys/fs/cgroup |
| Quản lý controller | Cấu hình theo từng hierarchy | Controller được bật cho nhánh con qua subtree_control |

Không nên giả định mọi máy Linux đều dùng cgroup v2. Hãy xác định phiên bản trước khi diễn giải tên file hoặc số liệu. Một số hệ thống cũ hoặc cấu hình tương thích vẫn dùng v1; hệ thống mới thường ưu tiên v2.

Có thể kiểm tra loại filesystem được mount tại vị trí cgroup bằng:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

Kết quả thường là **cgroup2fs** nếu dùng cgroup v2. Với v1, có thể thấy các mount cgroup riêng hoặc filesystem được nhận diện là cgroup.

Trên máy có systemd, có thể xem thông tin cgroup của Docker:

~~~bash
docker info --format '{{.CgroupDriver}}'
docker info --format '{{.CgroupVersion}}'
~~~

Các lệnh này giúp xác định cgroup driver và phiên bản mà Docker Engine báo cáo. Nếu đang dùng Docker Desktop, thông tin phản ánh backend Linux của Docker Desktop; không nhất thiết là cấu hình cgroup của Windows host.

## 4. Các file quan trọng trong cgroup v2

Khi cgroup v2 được mount, cây thống nhất thường xuất hiện tại **/sys/fs/cgroup**. Các thư mục con đại diện cho nhóm cgroup, còn các file bên trong biểu diễn controller, số liệu hoặc chính sách.

Một số file thường gặp:

| File | Ý nghĩa |
|---|---|
| cgroup.controllers | Controller có sẵn cho nhóm hiện tại |
| cgroup.subtree_control | Controller được bật để áp dụng cho nhóm con |
| cgroup.procs | Danh sách process ID thuộc nhóm |
| cgroup.events | Trạng thái của nhóm, ví dụ populated |
| cpu.max | Quota và chu kỳ CPU |
| cpu.weight | Trọng số CPU tương đối |
| cpu.stat | Thống kê sử dụng CPU |
| memory.current | Bộ nhớ hiện đang được tính cho nhóm |
| memory.max | Giới hạn bộ nhớ tối đa |
| memory.high | Ngưỡng gây áp lực reclaim/throttle bộ nhớ |
| memory.stat | Các thành phần thống kê bộ nhớ |
| memory.events | Số sự kiện liên quan đến giới hạn và OOM |
| pids.current | Số task hiện tại được tính trong nhóm |
| pids.max | Giới hạn số task |
| io.stat | Thống kê I/O theo thiết bị, khi controller được hỗ trợ |

Một số file chỉ xuất hiện khi controller được bật hoặc kernel và cấu hình hỗ trợ. Quyền đọc/ghi cũng có thể khác nhau tùy người dùng và môi trường container.

### 4.1. Đọc giới hạn CPU

Trong cgroup v2, file **cpu.max** có hai giá trị: quota và period, thường tính bằng microsecond. Ví dụ:

~~~text
50000 100000
~~~

Nghĩa là nhóm có thể sử dụng tối đa 50.000 microsecond CPU trong mỗi chu kỳ 100.000 microsecond, tương đương giới hạn trung bình khoảng 0,5 CPU trong chu kỳ đó. Giá trị:

~~~text
max 100000
~~~

biểu thị không đặt quota CPU ở file này.

**cpu.weight** biểu thị trọng số tương đối khi nhiều nhóm cạnh tranh CPU. Trọng số cao hơn có thể nhận phần CPU lớn hơn so với nhóm có trọng số thấp hơn trong cùng điều kiện cạnh tranh; nó không phải là một số lượng CPU cố định.

### 4.2. Đọc giới hạn memory

Ví dụ file **memory.max** chứa:

~~~text
268435456
~~~

Giá trị này tương đương 256 MiB. Nếu file chứa **max**, nhóm không có giới hạn memory tối đa tại chính file đó, nhưng vẫn có thể chịu giới hạn từ nhóm cha hoặc áp lực tài nguyên khác.

Các file hữu ích:

- **memory.current:** mức sử dụng bộ nhớ hiện tại được tính cho cgroup.
- **memory.max:** giới hạn tối đa.
- **memory.high:** ngưỡng áp lực để kernel thực hiện reclaim hoặc điều tiết.
- **memory.events:** số lần chạm các ngưỡng và sự kiện liên quan.
- **memory.stat:** chi tiết thành phần bộ nhớ được kernel thống kê.

Khi memory vượt giới hạn và kernel không thể thu hồi đủ bộ nhớ, các tiến trình có thể bị xử lý bởi cơ chế OOM. Vì vậy, cần đọc cả giới hạn, mức dùng và sự kiện thay vì chỉ nhìn một con số.

### 4.3. Đọc giới hạn PIDs

Controller PIDs giới hạn số task được tạo trong một cgroup. Trong Linux, khái niệm task bao gồm các luồng thực thi; vì vậy không nên diễn giải **pids.current** đơn giản là số ứng dụng hoặc số container.

Ví dụ:

~~~text
pids.current = 42
pids.max = 100
~~~

Nhóm hiện có 42 task và giới hạn là 100. Nếu tiến trình cố tạo thêm task vượt giới hạn, thao tác tạo task có thể thất bại. Đây là cách bảo vệ host khỏi workload tạo quá nhiều process hoặc thread.

## 5. Quan sát cgroup từ bên trong container

Trong container Linux, có thể kiểm tra cgroup của tiến trình hiện tại qua **/proc/self/cgroup**:

~~~bash
cat /proc/self/cgroup
~~~

Trên cgroup v2, dòng thường có dạng:

~~~text
0::/
~~~

hoặc một đường dẫn tương đối khác tùy cgroup namespace và vị trí tiến trình. Cấu trúc v1 thường có dạng gồm hierarchy ID, danh sách controller và đường dẫn:

~~~text
5:memory:/docker/example
4:cpu,cpuacct:/docker/example
~~~

Đây là ví dụ minh họa định dạng; không phải mọi máy đều có cùng ID, controller hoặc đường dẫn.

Để xem cách cgroup filesystem được mount:

~~~bash
cat /proc/self/mountinfo | grep cgroup
~~~

Hoặc:

~~~bash
findmnt -t cgroup,cgroup2
~~~

Trên cgroup v2, kiểm tra các file tại mount point, thường là:

~~~bash
ls -la /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.procs
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Nếu **/sys/fs/cgroup** không tồn tại hoặc không có các file mong đợi, hãy kiểm tra mount namespace, quyền truy cập, loại cgroup và cách runtime mount filesystem cho container. Một container tối giản có thể không cài các công cụ như findmnt hoặc grep; khi đó dùng công cụ sẵn có hoặc kiểm tra từ host.

### 5.1. Vì sao đường dẫn bên trong container khác host?

Giả sử host hiển thị tiến trình container ở đường dẫn:

~~~text
/system.slice/docker-abc123.scope
~~~

Trong khi container chỉ thấy:

~~~text
0::/
~~~

Sự khác biệt có thể đến từ cgroup namespace và cách mount cgroup filesystem. Bên trong container, gốc namespace được trình bày như root của cây nhìn thấy. Trên host, tiến trình vẫn thuộc nhánh đầy đủ do systemd hoặc runtime quản lý.

Đường dẫn bên trong container không đủ để xác định duy nhất vị trí trên host. Muốn đối chiếu, cần lấy PID host của container, đọc cgroup của PID đó từ góc nhìn host và kiểm tra cấu trúc cgroup tương ứng.

## 6. Quan sát cây cgroups từ host

Trên một Linux host có quyền phù hợp, có thể xem cgroup của tiến trình bằng PID của nó:

~~~bash
cat /proc/<PID>/cgroup
~~~

Trên cgroup v2, dòng có dạng:

~~~text
0::/system.slice/container-runtime.slice/container-a.scope
~~~

Đường dẫn cụ thể phụ thuộc systemd, container runtime và cgroup driver. Với Docker, PID host của container có thể lấy qua:

~~~bash
docker inspect --format '{{.State.Pid}}' web-limited
~~~

Sau đó dùng PID vừa nhận được trong lệnh đọc **/proc/<PID>/cgroup** trên chính host đang chạy Docker Engine:

~~~bash
cat /proc/<PID>/cgroup
~~~

Nếu dùng Docker Desktop trên Windows, Docker Engine thường chạy trong backend Linux do Docker Desktop quản lý. PID này thuộc môi trường backend; không thể mặc định dùng nó như PID của Windows hoặc PID có thể đọc từ bất kỳ distro WSL nào. Hãy thực hiện kiểm tra host-side trong đúng Linux environment có quyền quan sát backend.

### 6.1. Dùng systemd-cgls và systemd-cgtop

Trên Linux host dùng systemd, hai công cụ hữu ích là:

~~~bash
systemd-cgls --all
systemd-cgtop
~~~

**systemd-cgls** hiển thị cây cgroup theo cấu trúc systemd. Công cụ này giúp nhìn quan hệ cha-con giữa slice, service, scope và các nhóm con.

**systemd-cgtop** hiển thị mức tiêu thụ tài nguyên theo cgroup theo thời gian. Các cột và số liệu phụ thuộc phiên bản systemd, controller và cấu hình kernel.

Có thể kết hợp các công cụ này với PID từ **docker inspect**, **/proc/<PID>/cgroup** và **docker stats** để liên hệ workload trong Docker với nhánh tài nguyên trên host.

Nếu hệ thống không dùng systemd, các công cụ này có thể không có sẵn. Khi đó có thể duyệt cây thư mục cgroup đã mount, kiểm tra **/proc** và dùng công cụ quan sát của runtime.

## 7. Quan sát giới hạn từ Docker

Docker cung cấp giao diện để đặt giới hạn tài nguyên khi tạo container. Ví dụ:

~~~bash
docker run -d \
  --name web-limited \
  --memory=256m \
  --cpus=0.5 \
  --pids-limit=100 \
  nginx
~~~

Ví dụ đặt giới hạn memory 256 MiB, CPU tương đương tối đa khoảng 0,5 CPU theo quota và giới hạn 100 task. Giá trị thực thi phụ thuộc khả năng controller của kernel và cấu hình Docker Engine.

Có thể xem cấu hình container:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' web-limited
docker inspect --format '{{.HostConfig.NanoCpus}}' web-limited
docker inspect --format '{{.HostConfig.PidsLimit}}' web-limited
docker inspect --format '{{.HostConfig.CgroupnsMode}}' web-limited
~~~

Các giá trị memory thường được biểu diễn bằng byte; NanoCpus là đơn vị nano-CPU; PidsLimit là giới hạn task. Cgroup namespace mode cho biết cấu hình namespace mà Docker ghi nhận, ví dụ private hoặc host.

Theo dõi mức sử dụng trực tiếp:

~~~bash
docker stats web-limited
~~~

**docker stats** hiển thị mức dùng CPU, memory, network I/O và block I/O theo khả năng của runtime. Đây là góc nhìn tiện lợi cho vận hành, nhưng không thay thế việc kiểm tra các file cgroup khi cần hiểu quota, sự kiện hoặc quan hệ cha-con.

### 7.1. So sánh cgroup namespace private và host

Docker có thể cho phép chọn chế độ cgroup namespace khi tạo container:

~~~bash
docker run --rm --cgroupns=private alpine cat /proc/self/cgroup
docker run --rm --cgroupns=host alpine cat /proc/self/cgroup
~~~

Trong chế độ private, tiến trình container có góc nhìn cgroup namespace riêng. Trong chế độ host, container chia sẻ cgroup namespace của host và có thể nhìn thấy đường dẫn rộng hơn, tùy mount và quyền được cấp.

Tùy chọn này ảnh hưởng đến góc nhìn namespace. Nó không tự thay đổi giới hạn memory, CPU hoặc PIDs đã cấu hình cho container. Các tùy chọn có thể phụ thuộc phiên bản Docker Engine, kernel và môi trường; nếu runtime không hỗ trợ, lệnh có thể báo lỗi.

Không nên bật chế độ host chỉ để thuận tiện quan sát trong môi trường production. Chia sẻ namespace có thể làm lộ thêm thông tin về cấu trúc workload của host; hãy cấp quyền theo nhu cầu tối thiểu.

## 8. Đọc cây phân cấp và truy tìm giới hạn hiệu lực

Khi một container bị giới hạn tài nguyên, hãy lần theo cả nhánh của nó thay vì chỉ đọc file tại thư mục nhìn thấy bên trong container.

Một quy trình quan sát:

1. Xác định container và lấy PID host bằng **docker inspect**.
2. Trên host chạy Docker Engine, đọc **/proc/<PID>/cgroup** để xác định đường dẫn cgroup.
3. Xác định cgroup v1 hay v2 và mount tương ứng.
4. Đọc file giới hạn và số liệu ở cgroup của container.
5. Kiểm tra các nhóm cha để biết có giới hạn tổng thể nào ảnh hưởng tới container.
6. Đối chiếu với **docker inspect** và **docker stats**.
7. Nếu có hiện tượng thiếu tài nguyên, đọc thêm số liệu pressure, sự kiện memory và thống kê CPU/I/O.

Ví dụ một cây v2:

~~~text
/sys/fs/cgroup
└── system.slice
    └── docker.service
        └── container-runtime.slice
            └── container-a.scope
                ├── cgroup.procs
                ├── cpu.max
                ├── cpu.stat
                ├── memory.current
                ├── memory.max
                ├── memory.events
                ├── pids.current
                └── pids.max
~~~

Để đánh giá giới hạn hiệu lực, cần xem file tương ứng tại nhóm container và các nhóm cha. Ví dụ, container có **memory.max** là **max** nhưng nhóm cha chỉ cho phép 1 GiB, thì container vẫn chịu ràng buộc tổng thể của nhóm cha. Không thể kết luận container không giới hạn chỉ từ một file ở cấp con.

Với CPU, quota ở các cấp cha-con cũng có thể cùng ràng buộc mức CPU mà workload thực tế sử dụng. Với CPU weight, cần xem các nhóm cùng cấp đang cạnh tranh vì trọng số là quan hệ tương đối. Với memory, cần quan sát mức sử dụng và sự kiện ở cả cấp container lẫn cấp cha để tìm nguyên nhân.

## 9. Một số lưu ý khi đọc số liệu

**Không đồng nhất CPU quota với CPU weight.** Quota đặt mức sử dụng tối đa theo chu kỳ. Weight điều chỉnh tỷ lệ tương đối khi có cạnh tranh. Một workload có weight cao vẫn có thể bị quota giới hạn.

**Không đồng nhất memory.current với RSS của một tiến trình.** Cgroup memory accounting có thể tính nhiều loại bộ nhớ, bao gồm page cache và các khoản khác theo kernel. Số liệu cgroup có thể khác với số liệu của một công cụ quan sát tiến trình.

**Không đồng nhất pids.current với số ứng dụng.** Controller PIDs theo dõi task, bao gồm các luồng thực thi. Ứng dụng tạo nhiều thread cũng có thể làm giá trị tăng.

**Không suy ra đường dẫn host từ đường dẫn namespace.** Cgroup namespace có thể làm đường dẫn trong container tương đối với root namespace. Cần kiểm tra từ host để thấy nhánh đầy đủ.

**Không giả định file controller luôn tồn tại.** Controller có thể chưa được bật, kernel không hỗ trợ, cgroup v1 có giao diện khác hoặc container không được mount cgroup filesystem.

**Không coi quyền đọc file là quyền quản lý cgroup.** Container có thể đọc một số số liệu nhưng không được ghi file giới hạn. Quyền quản trị cgroup phụ thuộc user namespace, capability, mount và cấu hình runtime.

**Không coi namespace private là ranh giới bảo mật tuyệt đối.** Cgroup namespace thu hẹp góc nhìn, nhưng các giới hạn tài nguyên vẫn được quyết định bởi cây cgroup và quyền của tiến trình.

## 10. Bài thực hành: quan sát cgroup của một container

Bài thực hành sau minh họa cách tạo container có giới hạn, đọc số liệu bên trong và đối chiếu từ Docker. Chạy trên máy có Docker Engine hỗ trợ các tùy chọn cgroup được dùng.

Tạo container:

~~~bash
docker run -d \
  --name cgroup-lab \
  --memory=256m \
  --cpus=0.5 \
  --pids-limit=80 \
  nginx
~~~

Xác nhận container đang chạy và xem mức sử dụng:

~~~bash
docker ps --filter name=cgroup-lab
docker stats --no-stream cgroup-lab
~~~

Đọc cấu hình mà Docker lưu:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' cgroup-lab
docker inspect --format '{{.HostConfig.NanoCpus}}' cgroup-lab
docker inspect --format '{{.HostConfig.PidsLimit}}' cgroup-lab
docker inspect --format '{{.HostConfig.CgroupnsMode}}' cgroup-lab
~~~

Đọc thông tin cgroup từ trong container:

~~~bash
docker exec cgroup-lab sh -c 'cat /proc/self/cgroup'
docker exec cgroup-lab sh -c 'cat /proc/self/mountinfo | grep cgroup'
docker exec cgroup-lab sh -c 'ls -la /sys/fs/cgroup'
~~~

Nếu container có cgroup v2 mount và quyền đọc phù hợp, tiếp tục:

~~~bash
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/cpu.max'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/memory.current'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/memory.max'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/pids.current'
docker exec cgroup-lab sh -c 'cat /sys/fs/cgroup/pids.max'
~~~

Trên Linux host có quyền truy cập Docker Engine, lấy PID và đối chiếu:

~~~bash
docker inspect --format '{{.State.Pid}}' cgroup-lab
cat /proc/<PID>/cgroup
systemd-cgls --all
~~~

Thay **<PID>** bằng số PID nhận được. Nếu dùng Docker Desktop trên Windows, thực hiện phần host-side trong môi trường Linux backend phù hợp; distro WSL của người dùng không nhất thiết có quyền hoặc nhìn thấy PID của backend.

Cuối cùng, xóa container thử nghiệm:

~~~bash
docker rm -f cgroup-lab
~~~

Việc xóa container kết thúc workload thử nghiệm. Bài thực hành không tạo named volume nên không có dữ liệu ứng dụng cần giữ lại.

## 11. Checklist khi điều tra vấn đề tài nguyên

Khi một container bị chậm, bị OOM hoặc không tạo được tiến trình mới, hãy kiểm tra lần lượt:

- [ ] Xác định container, PID và trạng thái hiện tại.
- [ ] Xác định cgroup v1 hay v2.
- [ ] Đọc **/proc/<PID>/cgroup** từ host và **/proc/self/cgroup** từ container.
- [ ] Xác định cgroup namespace mode và mount cgroup filesystem.
- [ ] Đọc quota, weight, memory limit, PIDs limit và số liệu sử dụng.
- [ ] Kiểm tra các nhóm cha để tìm giới hạn tổng thể.
- [ ] Đối chiếu số liệu cgroup với Docker inspect và Docker stats.
- [ ] Kiểm tra sự kiện memory, CPU pressure, I/O và log của ứng dụng.
- [ ] Chỉ điều chỉnh giới hạn sau khi hiểu nhu cầu workload và ngân sách tài nguyên của host.

## 12. Kết luận

Cgroups tạo cây phân cấp để kernel theo dõi và kiểm soát tài nguyên của các nhóm tiến trình. Cgroup namespace thay đổi gốc nhìn thấy của tiến trình đối với cây đó, giúp container không cần thấy toàn bộ cấu trúc cgroup của host. Hai cơ chế giải quyết hai vấn đề khác nhau: cgroups thực thi chính sách tài nguyên, còn cgroup namespace giới hạn góc nhìn về vị trí trong cây.

Để quan sát chính xác, hãy kết hợp **/proc/<PID>/cgroup**, mount information, các file controller trong **/sys/fs/cgroup**, công cụ systemd và lệnh Docker. Luôn xác định phiên bản cgroup, kiểm tra cả nhóm cha lẫn nhóm con và phân biệt góc nhìn trong container với cấu trúc trên host. Nhờ vậy, người vận hành có thể giải thích đúng giới hạn CPU, memory, PIDs và I/O, đồng thời tìm nguyên nhân của sự cố tài nguyên trong môi trường container.
