# Giới hạn số tiến trình bằng pids limit và phòng ngừa cạn PID

## 1. Mục tiêu và phạm vi

Một container có thể tiêu thụ CPU và bộ nhớ trong giới hạn nhưng vẫn làm hệ thống gặp sự cố nếu tạo quá nhiều tiến trình hoặc luồng. Vòng lặp sinh worker, thread pool không giới hạn, tiến trình con không được thu hồi hoặc lỗi tạo process liên tục có thể làm cạn tài nguyên PID. Khi đó, ứng dụng có thể không tạo được worker mới, không mở được tiến trình phụ, healthcheck thất bại hoặc không thể thực hiện thao tác quản trị trong container.

Linux cung cấp pids controller trong cgroups để giới hạn số task thuộc một cgroup. Docker đưa khả năng này ra giao diện cấu hình bằng tùy chọn --pids-limit; Docker Compose có thuộc tính pids_limit. Giới hạn này giúp ngăn một container tạo số lượng tiến trình/luồng vượt quá ngân sách được cấp.

Cần phân biệt giới hạn PID với PID namespace. PID namespace cô lập cách tiến trình nhìn thấy và đánh số PID; pids controller giới hạn số task được tạo trong một cgroup. Hai cơ chế giải quyết hai vấn đề khác nhau và thường được dùng đồng thời.

Bài học thuộc chương **Giới hạn tài nguyên và đọc hành vi của cgroups** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Giới hạn số task là một phần của quản lý tài nguyên và phòng ngừa một workload làm ảnh hưởng đến host hoặc container khác.

Sau bài học, người học có thể:

- Phân biệt PID namespace, process ID và pids cgroup controller.
- Giải thích vì sao giới hạn pids tính cả thread và ảnh hưởng đến khả năng tạo task.
- Thiết lập giới hạn bằng Docker CLI và Docker Compose.
- Đọc các chỉ số pids.current, pids.max và pids.events.
- Nhận diện lỗi EAGAIN, process/thread exhaustion và zombie process.
- Chọn giới hạn phù hợp với tải thực tế, đồng thời theo dõi headroom.
- Phòng ngừa cạn PID bằng kiểm soát concurrency, vòng đời tiến trình và chính sách bảo mật.

## 2. PID, process, thread và task trong Linux

### 2.1. PID là định danh tiến trình

PID (Process ID) là số định danh mà kernel cấp cho một tiến trình trong một PID namespace. Lệnh ps hoặc top thường hiển thị PID để người quản trị nhận biết và gửi tín hiệu đến tiến trình.

Trong Linux, cách mô hình hóa process và thread ở mức kernel có điểm khác với cách gọi thông thường. Kernel quản lý các thực thể thực thi gọi là task. Một process có thể có một hoặc nhiều thread; mỗi thread là một task có định danh riêng ở cấp kernel (TID), trong khi các thread trong cùng process chia sẻ một số tài nguyên như address space và file descriptor table.

Vì vậy, khi đo số task để áp dụng pids limit, không thể chỉ đếm số dòng process leader mà bỏ qua thread.

### 2.2. Thread cũng tiêu thụ ngân sách pids

Ví dụ một ứng dụng có:

- 1 process chính.
- 20 thread xử lý request.
- 10 thread cho scheduler và background work.
- 5 process con để chạy tác vụ phụ.

Số task kernel mà pids controller theo dõi có thể xấp xỉ 36, không chỉ là 6 process leader. Số thực tế cần được quan sát trên workload vì runtime, thư viện native, garbage collector và connection pool có thể tự tạo thread.

Khi tăng thread pool từ 20 lên 200, ứng dụng có thể chạm pids limit dù số process nhìn thấy bằng ps -ef thay đổi rất ít.

### 2.3. PID namespace không phải giới hạn số task

PID namespace tạo không gian PID riêng. Một tiến trình có thể có PID khác nhau khi được nhìn từ host và từ bên trong container. Tiến trình đầu tiên trong namespace thường nhận PID 1.

PID namespace giúp cô lập góc nhìn và quản lý vòng đời tiến trình trong container. Nó không tự đặt giới hạn số process/thread mà container được phép tạo. Để giới hạn số task, cần dùng pids controller hoặc cơ chế quản lý tương ứng.

~~~mermaid
flowchart TD
    H["Host PID namespace"] --> C["Container PID namespace"]
    C --> P1["PID 1: ứng dụng/init"]
    C --> P2["Process worker"]
    P2 --> T1["Thread A"]
    P2 --> T2["Thread B"]
    G["Cgroup pids controller"] -. "Đếm task và áp giới hạn" .-> C
~~~

PID namespace kiểm soát PID được nhìn thấy; cgroup pids controller kiểm soát số task thuộc nhóm. Một container có PID namespace riêng vẫn có thể làm tăng tổng số task trên host nếu không được giới hạn phù hợp.

## 3. Pids controller trong cgroups

### 3.1. Controller làm gì?

Pids controller là một controller của cgroups, cho phép đặt mức tối đa số task thuộc một cgroup và các cgroup con theo quan hệ phân cấp. Khi một thao tác tạo task mới làm vượt giới hạn, kernel từ chối thao tác tạo task đó.

Các thao tác tạo process hoặc thread như fork(), clone() hoặc việc runtime tạo thread có thể thất bại khi pids limit bị chạm. Ứng dụng thường nhận lỗi tương ứng với EAGAIN (resource temporarily unavailable), dù biểu hiện cụ thể tùy runtime và thư viện.

Pids controller là giới hạn cứng cho việc tạo task. Nó không tự động giết các task đang chạy khi đặt giới hạn thấp hơn số task hiện có. Trong trường hợp số task hiện tại cao hơn giới hạn mới, các task cũ vẫn tồn tại; thao tác tạo task mới bị từ chối cho đến khi số lượng giảm xuống dưới ngưỡng.

### 3.2. Các file quan trọng trên cgroup v2

Trên hệ thống sử dụng cgroup v2, pids controller cung cấp một số file trong thư mục cgroup:

| File | Ý nghĩa |
|---|---|
| pids.current | Số task hiện tại thuộc cgroup và các nhóm con theo ngữ nghĩa phân cấp |
| pids.max | Giới hạn tối đa task; giá trị max biểu thị không đặt giới hạn ở cgroup đó |
| pids.events | Bộ đếm sự kiện khi giới hạn ngăn thao tác tạo task |
| pids.peak | Mức task cao nhất đã ghi nhận trên kernel hỗ trợ file này |

pids.events thường có trường max, tăng khi một thao tác tạo task bị chặn bởi giới hạn. Đây là tín hiệu hữu ích để phát hiện workload đã chạm ngưỡng, kể cả khi hiện tại số task đã giảm.

Tên file và khả năng hiển thị phụ thuộc phiên bản kernel, cgroup version, runtime và cách mount cgroup namespace. Trên cgroup v1, controller có các file tương tự trong hierarchy pids, chẳng hạn pids.current và pids.max.

### 3.3. Giới hạn có tính phân cấp

Cgroups có cấu trúc cha-con. Một container có thể có giới hạn riêng nhưng vẫn chịu giới hạn của cgroup cha, chẳng hạn slice hoặc nhóm workload của systemd. Giới hạn khả dụng thực tế bị ràng buộc bởi các ancestor có pids.max thấp hơn.

Ví dụ:

- Cgroup cha có giới hạn 500 task.
- Container A có giới hạn 200 task.
- Container B có giới hạn 200 task.

Hai container không thể cùng sử dụng 200 task mỗi container nếu cgroup cha chỉ còn ngân sách 250 task. Một nhóm khác trong cùng cgroup cha cũng có thể tiêu thụ phần ngân sách còn lại.

Đặt giới hạn container không thay thế việc quản lý giới hạn tổng trên host. Cần xem cả giới hạn cục bộ lẫn giới hạn ở cấp slice, service hoặc parent cgroup.

## 4. Điều gì xảy ra khi chạm pids limit?

### 4.1. Kernel từ chối tạo task mới

Khi pids.current đạt pids.max, một thao tác tạo process hoặc thread mới có thể thất bại. Ứng dụng có thể ghi nhận lỗi như:

~~~text
fork: Resource temporarily unavailable
pthread_create failed: Resource temporarily unavailable
EAGAIN
~~~

Thông báo chính xác phụ thuộc chương trình. Các hệ quả thường gặp:

- Server không tạo được worker hoặc thread để xử lý request mới.
- Runtime không tạo được thread cho garbage collection, scheduler hoặc I/O.
- Shell không khởi chạy được tiến trình con khi người vận hành chạy lệnh.
- Healthcheck hoặc script phụ thất bại do không tạo được process.
- Tác vụ backup, log rotation hoặc agent bên trong container không thể khởi chạy.
- Ứng dụng có thể giảm throughput hoặc chuyển sang trạng thái lỗi dù CPU và RAM chưa đầy.

Không phải mọi lỗi EAGAIN đều do pids limit. Giới hạn RLIMIT_NPROC, thiếu tài nguyên kernel hoặc các giới hạn hệ thống khác cũng có thể gây lỗi tương tự. Cần đối chiếu pids.events, pids.current và cấu hình process limit để xác định nguyên nhân.

### 4.2. Không phải CPU hoặc memory limit

Pids limit quản lý số task, không quản lý thời gian CPU hoặc dung lượng RAM. Một workload có thể dùng ít CPU và memory nhưng tạo quá nhiều thread. Ngược lại, một process duy nhất có thể tiêu thụ nhiều RAM mà không chạm pids limit.

Các giới hạn cần được thiết kế riêng:

| Tài nguyên | Cơ chế thường dùng | Rủi ro khi chạm giới hạn |
|---|---|---|
| CPU | CPU quota/weight | Bị throttling, tăng latency |
| Memory | memory limit | Allocation thất bại hoặc bị OOM kill |
| PID/task | pids controller | Không tạo được process/thread mới |
| File descriptor | RLIMIT_NOFILE | Không mở được file/socket mới |
| Disk/inode | Filesystem quota hoặc storage policy | Không ghi được dữ liệu/file mới |

Một cấu hình tài nguyên đầy đủ cần xem xét đồng thời các giới hạn này theo hành vi thực tế của ứng dụng.

## 5. Đặt pids limit bằng Docker CLI

### 5.1. Giới hạn khi tạo container

Docker hỗ trợ tùy chọn --pids-limit:

~~~bash
docker run -d \
  --name api \
  --pids-limit 200 \
  registry.example.com/team/api:1.0
~~~

Container api được cấu hình giới hạn 200 task theo pids controller. Con số 200 chỉ là ví dụ; cần đo workload và dự phòng headroom trước khi chọn giá trị production.

Trong Docker CLI, giá trị -1 biểu thị không đặt giới hạn pids qua tùy chọn này. Nếu không cấu hình giới hạn, hành vi mặc định thường là không giới hạn riêng ở mức container, nhưng cgroup cha hoặc giới hạn hệ thống vẫn có thể áp dụng.

### 5.2. Kết hợp với CPU và memory

~~~bash
docker run -d \
  --name api \
  --cpus 1.5 \
  --memory 1g \
  --pids-limit 200 \
  registry.example.com/team/api:1.0
~~~

Các giới hạn CPU, memory và pids giải quyết những loại tài nguyên khác nhau. Không nên suy ra rằng 1 GB RAM tương ứng với một số process cố định; mức tiêu thụ phụ thuộc stack size, heap, thư viện, workload và cách runtime quản lý thread.

### 5.3. Xem cấu hình sau khi tạo

~~~bash
docker inspect \
  --format '{{.HostConfig.PidsLimit}}' \
  api
~~~

Kết quả cho biết cấu hình pids limit mà Docker ghi nhận trong HostConfig. Có thể kiểm tra cấu hình cùng trạng thái container:

~~~bash
docker inspect \
  --format '{{.State.Status}} {{.HostConfig.PidsLimit}}' \
  api
~~~

Inspect cho biết cấu hình khai báo. Để xác minh hành vi thực tế, cần quan sát số task hiện tại và sự kiện của pids controller.

### 5.4. Thay đổi giới hạn của container hiện hữu

--pids-limit là tùy chọn khi tạo container. Để thay đổi cấu hình workload hiện hữu theo cách dễ tái lập, cập nhật cấu hình triển khai rồi tạo lại container theo quy trình phù hợp. Một số phiên bản Docker/runtime có khả năng cập nhật tài nguyên qua API hoặc lệnh update, nhưng phải kiểm tra hỗ trợ của phiên bản đang dùng và không giả định mọi cấu hình đều thay đổi được an toàn khi container đang chạy.

## 6. Đặt pids limit trong Docker Compose

### 6.1. Thuộc tính pids_limit

Compose hỗ trợ pids_limit ở cấp service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    pids_limit: 200
    cpus: 1.5
    mem_limit: 1g

  worker:
    image: registry.example.com/team/worker:1.0
    pids_limit: 80
~~~

API có ngân sách task lớn hơn worker vì giả định API cần nhiều thread phục vụ request đồng thời. Đây chỉ là cấu hình minh họa; giới hạn thực tế phải dựa trên phép đo và tải dự kiến.

### 6.2. Kiểm tra cấu hình Compose đã phân giải

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker inspect --format '{{.HostConfig.PidsLimit}}' "$(docker compose ps -q api)"
~~~

docker compose config hiển thị cấu hình Compose đã được hợp nhất và nội suy. Sau khi service được tạo, inspect container để xác nhận runtime nhận giới hạn mong muốn.

### 6.3. Cân nhắc profile và môi trường

Môi trường development có thể cần thêm process phục vụ debug hoặc hot reload. Production thường cần giới hạn rõ hơn và cấu hình sát tải. Không nên để profile development vô tình được dùng trong production nếu nó có pids limit hoặc số worker khác biệt.

Nếu dùng file Compose override, hãy kiểm tra kết quả cuối cùng bằng docker compose config; giá trị ở file khác có thể ghi đè cấu hình mà người vận hành tưởng đang áp dụng.

## 7. Đọc pids controller trên host và trong container

### 7.1. Xem số task qua docker stats

~~~bash
docker stats --no-stream api
~~~

Cột PIDS hiển thị số process và thread mà Docker thống kê cho container. Đây là chỉ số quan sát nhanh để phát hiện container có số task tăng bất thường.

Chỉ số hiển thị có thể chịu ảnh hưởng của runtime và cách đếm trên nền tảng. Khi cần điều tra chính xác, đối chiếu với cgroup files và process/thread list.

### 7.2. Kiểm tra cgroup v2

Trong môi trường Linux dùng cgroup v2 và mount cgroup phù hợp, có thể xem:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

Nếu cgroup namespace hoặc mount layout làm đường dẫn trên không đại diện đúng cgroup của container, cần xác định cgroup path từ host và đọc file tương ứng. Không phải mọi image/container đều được cấp quyền hoặc nhìn thấy đầy đủ cgroup filesystem.

Một kết quả minh họa:

~~~text
pids.current: 74
pids.max: 200
pids.events:
max 3
~~~

Điều này cho biết hiện có 74 task, giới hạn là 200 và đã có 3 lần thao tác tạo task bị chặn trong khoảng thời gian mà bộ đếm ghi nhận. Dù hiện tại còn headroom, max 3 cho thấy workload từng chạm ngưỡng.

### 7.3. Kiểm tra cgroup v1

Trên host dùng cgroup v1, pids controller thường được mount trong hierarchy riêng. Đường dẫn có thể có dạng:

~~~text
/sys/fs/cgroup/pids/<path-to-container-cgroup>/
~~~

Các file quan trọng vẫn là pids.current, pids.max và pids.events. Đường dẫn container cụ thể phụ thuộc Docker, cgroup driver (systemd hoặc cgroupfs), runtime và cách host mount hierarchy.

Không nên hardcode đường dẫn cgroup của một host vào script dùng cho mọi máy. Dùng công cụ runtime, inspect hoặc hệ thống monitoring đã biết cgroup path để tránh đọc nhầm cgroup cha hoặc container khác.

### 7.4. Xem process và thread

Trong container có công cụ phù hợp:

~~~bash
ps -eLf
ps -e -o pid,ppid,nlwp,stat,comm
~~~

NLWP thường biểu thị số thread của process. Có thể dùng top -H để quan sát thread nếu phiên bản công cụ hỗ trợ.

Từ host, docker top api hiển thị tiến trình của container theo khả năng của runtime. Để điều tra thread, dùng công cụ host có thể đọc /proc và quyền phù hợp. Image tối giản có thể không chứa ps, top hoặc shell; khi đó quan sát từ host hoặc dùng công cụ chẩn đoán riêng.

## 8. Phân biệt pids limit với RLIMIT_NPROC và pid_max

### 8.1. RLIMIT_NPROC và ulimit -u

ulimit -u thường hiển thị giới hạn RLIMIT_NPROC cho user thực của tiến trình. Giới hạn này kiểm soát số process/task thuộc một user theo semantics của hệ điều hành, không phải ranh giới tài nguyên riêng của container.

Nếu nhiều container chạy bằng cùng UID trên host hoặc chia sẻ user namespace theo cách nhất định, giới hạn theo user có thể tạo tác động ngoài dự kiến. Tài khoản có đặc quyền cũng có thể có cách xử lý khác đối với RLIMIT_NPROC.

Pids cgroup phù hợp hơn để áp giới hạn theo workload/cgroup, vì nó gom task theo nhóm tài nguyên thay vì chỉ theo user ID.

### 8.2. kernel.pid_max

kernel.pid_max là giới hạn không gian PID của kernel/host, không phải ngân sách process cho một container. Khi host cạn PID toàn cục, nhiều workload có thể bị ảnh hưởng.

Một container có PID namespace riêng vẫn dùng tài nguyên task của kernel host. Giới hạn cgroup giúp kiểm soát phần task mà container có thể tạo và giảm khả năng một workload chiếm hết tài nguyên PID toàn hệ thống.

### 8.3. Bảng phân biệt

| Cơ chế | Phạm vi | Mục đích |
|---|---|---|
| PID namespace | Không gian nhìn thấy và đánh số PID | Cô lập PID và góc nhìn process |
| pids cgroup controller | Cgroup và các cgroup con | Giới hạn số task được tạo |
| RLIMIT_NPROC | User thực theo giới hạn tiến trình | Giới hạn process/task theo user |
| kernel.pid_max | Toàn kernel/host | Giới hạn không gian số PID của host |
| systemd TasksMax | Unit/slice theo cgroup | Đặt giới hạn task cho service hoặc nhóm service |

Các giới hạn có thể cùng tồn tại. Lỗi tạo process cần được chẩn đoán theo toàn bộ chuỗi giới hạn, không chỉ kiểm tra --pids-limit.

## 9. Chọn giới hạn phù hợp

### 9.1. Đo workload trước khi đặt ngưỡng

Không có một giá trị pids limit phù hợp cho mọi container. Cần đo số task trong các trạng thái:

- Khởi động bình thường.
- Khởi động đồng thời nhiều service.
- Tải bình thường và tải cao điểm.
- Tăng số request hoặc consumer.
- Chạy migration, backup hoặc tác vụ nền.
- Dependency chậm khiến request và thread chờ lâu.
- Rolling update khi nhiều phiên bản cùng tồn tại.
- Điều tra lỗi và chạy công cụ vận hành.

Nếu chỉ đo lúc idle, giới hạn có thể quá thấp khi ứng dụng đạt tải thật.

### 9.2. Ước lượng ngân sách

Có thể phân tích theo nhóm:

| Thành phần | Cách ước lượng |
|---|---|
| Process chính | Số process leader do ứng dụng và init chạy |
| Worker process | Số worker nhân với số process mỗi worker |
| Thread pool | Tổng thread của request, I/O, scheduler và background |
| Runtime | GC, compiler/JIT, signal, housekeeping hoặc internal worker |
| Process phụ | Script, exporter, agent, migration và tác vụ con |
| Dự phòng | Headroom cho burst, deploy, reconnect và thao tác vận hành |

Giới hạn nên cao hơn peak quan sát được với một khoảng dự phòng có chủ đích. Headroom phải đủ để workload phục hồi và vận hành nhưng không quá lớn đến mức mất tác dụng bảo vệ host.

### 9.3. Tránh nhân đôi ngân sách theo replica

Nếu một service có 8 replica và mỗi container được phép 300 task, tổng ngân sách lý thuyết có thể lên đến 2.400 task, chưa tính service khác. Cần tính cả cấp container, cấp service và giới hạn cgroup cha.

Khi tăng replica, tổng số connection pool, worker và thread cũng có thể tăng. Giới hạn pids per-container không tự bảo đảm host còn đủ PID nếu số replica không được kiểm soát.

### 9.4. Tránh đặt ngưỡng quá sát

Nếu peak thực tế là 90 task, đặt limit 95 có thể khiến một đợt tăng tải nhỏ làm ứng dụng không tạo được thread. Cần xem phân vị cao, peak trong deploy và nhu cầu vận hành, rồi chọn ngưỡng có headroom. Theo dõi số lần chạm limit để điều chỉnh thay vì tăng limit tùy tiện mỗi khi có lỗi.

## 10. Phòng ngừa cạn PID trong ứng dụng

### 10.1. Giới hạn concurrency

- Đặt số worker process rõ ràng.
- Giới hạn thread pool thay vì tạo thread cho mỗi request không kiểm soát.
- Dùng queue có giới hạn và backpressure.
- Giới hạn số consumer và tác vụ song song.
- Hạn chế spawn process con cho mỗi request nếu có thể dùng pool.
- Có timeout và cancellation cho tác vụ chờ lâu.

Giới hạn concurrency ở ứng dụng làm giảm số task được tạo và thường giúp kiểm soát cả CPU, memory, connection pool và latency.

### 10.2. Thu hồi process và xử lý zombie

Process cha cần thu hồi trạng thái process con đã kết thúc bằng thao tác wait phù hợp. Nếu process con kết thúc nhưng chưa được thu hồi, nó có thể trở thành zombie và giữ entry trong bảng process cho đến khi được reaped.

Zombie không còn thực thi và không tiêu thụ thread như process đang chạy, nhưng vẫn giữ một process table entry và PID. Nhiều zombie có thể làm cạn PID hoặc làm tăng số task được tính theo cgroup.

Một init process phù hợp trong container có thể nhận và reap orphan process. Có thể dùng --init khi chạy Docker nếu ứng dụng không tự xử lý việc này:

~~~bash
docker run -d \
  --init \
  --pids-limit 200 \
  --name worker \
  registry.example.com/team/worker:1.0
~~~

--init thêm một init process nhỏ để xử lý việc reap process con và chuyển tiếp tín hiệu theo hành vi của init được Docker dùng. Nó không thay thế việc sửa ứng dụng sinh process không giới hạn.

### 10.3. Xử lý signal và shutdown

Khi nhận SIGTERM, ứng dụng nên ngừng nhận việc mới, dừng tạo worker mới, chờ tác vụ đang chạy theo deadline và thu hồi process con. Nếu ứng dụng không chuyển tiếp signal hoặc shell wrapper không exec tiến trình chính, shutdown có thể không diễn ra đúng.

Kết hợp init process, exec-form ENTRYPOINT/CMD và logic shutdown rõ ràng giúp giảm process mồ côi và zombie.

## 11. Bảo mật và cô lập workload

Pids limit là một lớp bảo vệ chống fork bomb hoặc lỗi tạo task quá mức. Nó không thay thế các biện pháp bảo mật khác.

Nên kết hợp:

- Chạy ứng dụng bằng user không đặc quyền khi phù hợp.
- Tránh cấp --privileged nếu không có yêu cầu cụ thể.
- Giữ seccomp profile và capability ở mức tối thiểu.
- Dùng pids limit cho workload không tin cậy hoặc có khả năng spawn process.
- Đặt CPU/memory limit để kiểm soát các tài nguyên liên quan.
- Giới hạn concurrency và kích thước queue trong ứng dụng.
- Giám sát pids.events và cảnh báo khi gần ngưỡng.
- Phân tách workload theo cgroup/slice để tránh một service chiếm ngân sách của service khác.

Một pids limit thấp có thể làm ứng dụng không hoạt động, nhưng một pids limit quá cao hoặc không giới hạn làm giảm khả năng ngăn workload tạo task hàng loạt. Cần chọn ngưỡng dựa trên hành vi thực tế và mức độ tin cậy của workload.

## 12. Áp dụng trong Kubernetes và systemd

### 12.1. Kubernetes Pod PID limit

Kubernetes có thể giới hạn số process của Pod thông qua cấu hình kubelet podPidsLimit. Đây là cấu hình ở node/kubelet, không phải trường resources.limits thông thường mà người dùng khai báo cho từng container trong PodSpec.

Giới hạn Pod được áp dụng qua cgroup của Pod theo cách triển khai của runtime và kubelet. Các container trong cùng Pod có thể cùng tiêu thụ ngân sách PID của Pod. Do đó, một sidecar tạo nhiều thread có thể ảnh hưởng đến container ứng dụng trong cùng Pod.

Cần phối hợp với quản trị cluster để biết:

- podPidsLimit đang được cấu hình hay không.
- Cgroup driver và runtime đang dùng.
- Giới hạn cấp Pod và cgroup cha.
- Cách monitoring hiển thị PID/task theo Pod và container.
- Chính sách node để tránh tổng task của các Pod làm cạn tài nguyên host.

Không nên nhầm Pod PID limit với CPU/memory requests và limits. Các trường CPU/memory chuẩn không tự đặt giới hạn PID tương ứng.

### 12.2. systemd TasksMax

Trên host dùng systemd, thuộc tính TasksMax có thể giới hạn số task cho service hoặc slice. Đây là cơ chế quản lý cgroup ở cấp systemd.

Ví dụ cấu hình service:

~~~ini
[Service]
TasksMax=500
~~~

Giá trị trên chỉ là minh họa. Cần xác định ngân sách cho service, các unit con và giới hạn ở slice cha. Khi Docker dùng systemd cgroup driver, container có thể nằm dưới các unit/slice do systemd quản lý; giới hạn ở ancestor có thể tác động đến container.

## 13. Chẩn đoán lỗi cạn PID

### 13.1. Dấu hiệu nhận biết

Các dấu hiệu có thể gồm:

- Log có fork: Resource temporarily unavailable.
- Runtime không tạo được thread hoặc báo pthread_create thất bại.
- Ứng dụng giảm throughput khi số worker đã đạt trần.
- Lệnh docker exec không khởi chạy được shell hoặc command.
- Healthcheck tạo process mới và thất bại.
- PIDS trong docker stats tiến sát giới hạn.
- pids.events tăng bộ đếm max.
- Số zombie hoặc thread tăng liên tục.

### 13.2. Quy trình điều tra

1. Xác định container hoặc service bị lỗi.
2. Xem số task bằng docker stats --no-stream.
3. Xem cấu hình bằng docker inspect và HostConfig.PidsLimit.
4. Kiểm tra pids.current, pids.max và pids.events ở đúng cgroup.
5. Liệt kê process/thread từ host hoặc container nếu còn khả năng chạy công cụ.
6. Phân loại task: worker, thread pool, child process, zombie hay agent.
7. Kiểm tra giới hạn ở cgroup cha, RLIMIT_NPROC và kernel.pid_max.
8. Xác định nguyên nhân tăng task và sửa concurrency/lifecycle.
9. Điều chỉnh pids limit có headroom sau khi đã hiểu nhu cầu.
10. Theo dõi lại sau deploy để xác nhận số task và bộ đếm sự kiện ổn định.

### 13.3. Ví dụ các lệnh kiểm tra

~~~bash
# Số process/thread mà Docker thống kê
docker stats --no-stream api

# Giới hạn khai báo cho container
docker inspect --format '{{.HostConfig.PidsLimit}}' api

# Process trong container (nếu image có ps)
docker exec api ps -eLf

# Cấu hình và log container
docker inspect api
docker logs --tail=200 api
~~~

Nếu docker exec thất bại vì pids limit đã cạn, không nên liên tục thử mở shell mới vì thao tác đó cũng cần tạo process. Dùng host-side inspection, Docker stats, cgroup files hoặc dừng workload theo quy trình để giải phóng task.

## 14. Bài thực hành: giới hạn và quan sát số task

Bài thực hành dưới đây dùng một container lab. Chỉ chạy trên môi trường thử nghiệm.

### Bước 1: chạy container với giới hạn nhỏ

~~~bash
docker run -d \
  --name pids-lab \
  --pids-limit 40 \
  alpine:3.21 \
  sh -c 'while true; do sleep 30 & wait; done'
~~~

Container chạy một shell và tạo tiến trình sleep theo vòng lặp. Giới hạn 40 là giá trị lab để quan sát; workload thực tế cần được đo trước khi đặt ngưỡng.

### Bước 2: quan sát số task

~~~bash
docker stats --no-stream pids-lab
docker inspect --format '{{.HostConfig.PidsLimit}}' pids-lab
~~~

Quan sát cột PIDS và xác nhận cấu hình limit.

### Bước 3: xem pids controller

Nếu cgroup files được mount và nhìn thấy trong container:

~~~bash
docker exec pids-lab sh -c 'cat /sys/fs/cgroup/pids.current; cat /sys/fs/cgroup/pids.max; cat /sys/fs/cgroup/pids.events'
~~~

Đường dẫn có thể khác giữa cgroup v1/v2, Docker Desktop, rootless mode và cgroup namespace. Nếu lệnh không hoạt động, thực hiện kiểm tra từ host theo cgroup path thực tế.

### Bước 4: quan sát lỗi khi chạm ngưỡng

Trong môi trường lab riêng, có thể dùng một chương trình thử tạo nhiều process hoặc thread để quan sát lỗi tạo task. Không chạy fork bomb trên máy làm việc hoặc host dùng chung. Theo dõi pids.events và xác nhận bộ đếm max tăng khi kernel từ chối thao tác tạo task.

### Bước 5: dọn dẹp

~~~bash
docker rm -f pids-lab
~~~

Xác nhận container đã dừng và xóa. Không cần xóa image Alpine dùng cho bài lab.

## 15. Những lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ứng dụng lỗi khi startup | Limit thấp hơn số task cần tạo lúc khởi động | Đo startup peak và tăng headroom |
| CPU/RAM thấp nhưng không tạo được thread | Pids limit đã chạm | Kiểm tra pids.current, pids.max và pids.events |
| ps báo ít process nhưng PIDS cao | Một số process có nhiều thread | Kiểm tra thread count bằng ps -L hoặc công cụ host |
| Tăng pids limit nhưng vẫn lỗi | Cgroup cha, RLIMIT_NPROC hoặc pid_max đang giới hạn | Kiểm tra toàn bộ chuỗi giới hạn |
| Docker exec không chạy được | Container không còn ngân sách task để tạo process mới | Dùng host-side diagnostics và giải phóng task |
| PIDS tăng liên tục | Leak thread/process, queue không giới hạn hoặc zombie | Tìm nguồn tạo task và sửa lifecycle/concurrency |
| Chạm limit trong rolling update | Nhiều worker hoặc tác vụ deploy cùng tồn tại | Tính peak lúc deploy và phân bổ ngân sách |
| Container A ảnh hưởng container B | Cả hai chia sẻ cgroup cha có giới hạn thấp | Tách slice hoặc điều chỉnh ngân sách parent |
| Healthcheck liên tục thất bại | Healthcheck cần tạo process nhưng cgroup đã cạn | Dùng monitoring ngoài container và điều tra task exhaustion |

## 16. Checklist triển khai pids limit

Trước khi phát hành workload, hãy xác nhận:

- Đã phân biệt PID namespace với pids cgroup controller.
- Đã tính cả thread trong ngân sách task.
- Đã đo startup, peak load, deploy và tác vụ nền.
- Đã đặt --pids-limit hoặc pids_limit phù hợp.
- Đã kiểm tra HostConfig.PidsLimit sau khi tạo container.
- Đã theo dõi PIDS, pids.current, pids.max và pids.events.
- Đã xem giới hạn ở cgroup cha, systemd TasksMax và RLIMIT_NPROC.
- Worker pool, thread pool và queue có giới hạn.
- Process con được wait/reap và shutdown đúng cách.
- Có init process phù hợp nếu ứng dụng cần xử lý orphan process.
- Workload không được cấp privileged hoặc capability vượt nhu cầu.
- Đã kiểm thử hành vi khi chạm ngưỡng trong môi trường lab.
- Có headroom cho rolling update, reconnect và thao tác vận hành.
- Có cảnh báo khi task count tiến sát ngưỡng hoặc pids.events tăng.

## 17. Kết luận

PID namespace cô lập cách tiến trình nhìn thấy và đánh số PID; pids cgroup controller giới hạn số task mà workload được phép tạo. Controller tính cả thread, nên một ứng dụng có ít process nhưng thread pool lớn vẫn có thể chạm giới hạn. Khi vượt ngưỡng, kernel từ chối tạo task mới và ứng dụng thường gặp lỗi như EAGAIN hoặc Resource temporarily unavailable.

Docker cung cấp --pids-limit, còn Docker Compose có pids_limit. Trên cgroup v2, pids.current, pids.max và pids.events giúp theo dõi số task, giới hạn và số lần tạo task bị chặn. Cần xem cả giới hạn ở cgroup cha, RLIMIT_NPROC và kernel.pid_max để chẩn đoán đầy đủ.

Giới hạn pids hiệu quả khi được đặt dựa trên số task đo được ở startup, tải cao điểm và lúc triển khai, có headroom phù hợp và được giám sát liên tục. Kết hợp giới hạn này với concurrency có kiểm soát, process reaping, shutdown đúng cách và quyền container tối thiểu sẽ giảm nguy cơ một workload làm cạn tài nguyên PID của chính nó hoặc của host.
