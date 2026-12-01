# Cgroup và cơ chế quản lý tài nguyên của tiến trình

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **control groups (cgroups)** làm gì trong Linux kernel và tại sao Docker cần cgroups để quản lý nhiều container cùng chạy trên một host.
- Phân biệt **giới hạn cứng (hard limit)**, **mức ưu tiên tương đối (weight/share)**, **đặt trước mềm (reservation)** và **ghim vào tập CPU (affinity)**.
- Sử dụng Docker CLI hoặc Compose để đặt giới hạn CPU, bộ nhớ và số lượng tiến trình; hiểu những trường hợp kiểm soát I/O phụ thuộc hệ thống.
- Đọc các chỉ số cgroup, `docker stats` và `docker inspect` để nhận biết CPU throttling, thiếu bộ nhớ (OOM) và cạn giới hạn PIDs.
- Phân biệt cơ chế quản lý tài nguyên của cgroups với cách ly namespace, quyền truy cập và các giới hạn được đặt bằng `ulimit`.

## 1. Tại sao Docker cần cgroups?

Giả sử một máy Linux chạy ba dịch vụ trong các container:

- API phục vụ request của người dùng;
- worker xử lý tác vụ nền;
- công cụ xử lý dữ liệu theo lô.

Nếu worker tăng tải CPU hoặc giữ quá nhiều RAM, API có thể chậm hoặc bị gián đoạn. **Namespace** làm các tiến trình có góc nhìn riêng về tài nguyên, nhưng không tự đặt ngân sách CPU/RAM cho từng nhóm tiến trình. **Cgroups** cho Linux kernel biết các tiến trình thuộc nhóm nào, tài nguyên của nhóm đang tiêu thụ bao nhiêu và chính sách phân phối, giới hạn hoặc kế toán tài nguyên cần áp dụng.

**Control group (cgroup)** là một nhóm tiến trình do Linux kernel quản lý trong cấu trúc phân cấp. Các **controller** của cgroups phụ trách từng loại tài nguyên, chẳng hạn CPU, memory, PIDs và block I/O. Docker Engine chuyển những tùy chọn như `--cpus` và `--memory` thành cấu hình cgroup thông qua container runtime. Kernel mới là thành phần theo dõi và thực thi chính sách khi tiến trình hoạt động.

~~~mermaid
flowchart TD
    A["Docker CLI / Compose<br/>Khai báo giới hạn tài nguyên"] --> B["Docker Engine / container runtime"]
    B --> C["Linux cgroup hierarchy<br/>CPU • Memory • PIDs • I/O"]
    C --> D["Linux kernel<br/>Accounting • Throttling • Reclaim • OOM"]
    D --> E["Tiến trình của container"]
    C --> F["Cgroup counters"]
    F --> G["docker stats / Metrics / Chẩn đoán"]
~~~

Một container vẫn là tập hợp tiến trình Linux. Cgroups quản lý **nhóm tiến trình đó** và cả những tiến trình con mà chúng tạo ra; cgroups **không tạo ra CPU, RAM hoặc Linux kernel riêng**.

## 2. Cơ chế hoạt động: nhóm, phân cấp và controller

### 2.1. Gán tiến trình vào nhóm và kế thừa giới hạn

Cgroups được tổ chức theo dạng cây: nhóm cha có thể chứa nhóm con và chính sách áp đặt ở cấp cha giới hạn khả năng dùng tài nguyên của các nhóm nằm bên dưới. Trong môi trường dùng systemd, Docker có thể tạo cgroup cho container dưới một slice hoặc scope được quản lý bởi systemd.

Ví dụ khái niệm:

~~~text
host
├── system services
└── workloads (giới hạn tổng CPU/RAM)
    ├── container-api     (CPU quota, memory limit)
    │   ├── tiến trình ứng dụng
    │   └── các worker thread/process
    └── container-batch   (CPU quota, memory limit)
        └── tiến trình xử lý nền
~~~

Các nhóm con cạnh tranh tài nguyên khả dụng bên trong giới hạn của nhóm cha. Nếu nhóm cha bị giới hạn 1 GiB RAM, đặt 1 GiB cho **mỗi** nhóm con không làm xuất hiện 2 GiB RAM dùng được đồng thời. Một tiến trình được gắn vào cgroup theo cấu trúc và quy tắc của phiên bản cgroup đang sử dụng; runtime đảm nhiệm việc gán và tổ chức nhóm khi tạo container.

### 2.2. Các controller quan trọng

| Controller | Tài nguyên và tín hiệu chính | Câu hỏi vận hành |
| --- | --- | --- |
| **CPU** | Thời gian CPU, mức ưu tiên tương đối, quota và throttling | Container có đang dùng vượt ngân sách CPU hoặc bị điều tiết không? |
| **Memory** | Bộ nhớ được hạch toán, áp lực reclaim, giới hạn và sự kiện OOM | Vì sao tiến trình bị kill hoặc độ trễ tăng khi RAM thiếu? |
| **PIDs** | Số tác vụ (gồm các thread được kernel đếm) trong nhóm | Vì sao ứng dụng không tạo thêm process/thread? |
| **I/O** | Băng thông/IOPS hoặc trọng số thiết bị khối ở hệ thống hỗ trợ | Vì sao đọc/ghi dữ liệu chậm dù CPU chưa cao? |
| **Cpuset** | Tập CPU logic và nút NUMA được phép sử dụng | Nhóm được chạy trên những CPU nào? |

Không phải controller và tùy chọn nào cũng khả dụng trong mọi cài đặt. Các yếu tố quyết định gồm **cgroup v1/v2**, phiên bản kernel, quyền runtime, chế độ rootless, hệ thống quản lý cgroup và backend lưu trữ.

### 2.3. Cgroup v1 và cgroup v2

Hai thế hệ cgroup thường gặp:

| Khía cạnh | Cgroup v1 | Cgroup v2 |
| --- | --- | --- |
| Tổ chức | Nhiều hierarchy riêng theo controller hoặc nhóm controller. | Một hierarchy thống nhất, cách áp chính sách nhất quán hơn. |
| Điểm quan sát | Các thư mục như `/sys/fs/cgroup/memory`, `/sys/fs/cgroup/cpu`, tùy cách mount. | Cây `/sys/fs/cgroup`; các tệp như `cpu.max`, `memory.max`, `pids.max`. |
| Ví dụ giới hạn CPU | `cpu.cfs_quota_us` và `cpu.cfs_period_us`. | `cpu.max` chứa quota và period. |
| Ví dụ giới hạn bộ nhớ | `memory.limit_in_bytes`. | `memory.max`, thêm các ngưỡng như `memory.high`. |
| Đặc điểm | Lịch sử dài, vẫn có trên nhiều hệ thống. | Mô hình hiện đại, hỗ trợ phân cấp và theo dõi tài nguyên hợp nhất tốt hơn. |

Kiểm tra từ máy có thể gọi Docker CLI:

~~~bash
docker info --format 'Cgroup version={{.CgroupVersion}}; driver={{.CgroupDriver}}'
~~~

`CgroupVersion` cho biết Docker Engine đang làm việc với v1 hay v2; `CgroupDriver` thường thể hiện cách quản lý cgroup như `systemd` hoặc `cgroupfs`. Trên Docker Desktop, đây là thông tin **của môi trường Linux nơi Docker Engine thực sự chạy**, không nhất thiết là cấu hình của hệ điều hành Windows/macOS bên ngoài.

Khi thấy `/proc/self/cgroup` bên trong container, đường dẫn cgroup có thể được hiển thị theo **cgroup namespace** của tiến trình. Không nên suy ra toàn bộ cấu trúc phân cấp của host chỉ từ đường dẫn bên trong container.

## 3. Quản lý CPU: quota, trọng số và tập CPU

Ba kiểu kiểm soát CPU cần phân biệt:

**Quota: giới hạn thời gian chạy CPU theo chu kỳ.** Với Docker:

~~~bash
docker run --rm --cpus=0.5 alpine:3.21 sh -c 'echo "CPU quota configured"'
~~~

`--cpus=0.5` yêu cầu ngân sách tương đương khoảng **0,5 CPU logic**. Nếu một container luôn có việc cần CPU, kernel có thể **throttle** (tạm ngăn nhóm chạy tiếp) khi dùng hết quota của chu kỳ, rồi cho chạy ở chu kỳ tiếp theo.

Với Linux CFS, một ví dụ tương đương về mặt nguyên lý là quota **50.000 microgiây** trong period **100.000 microgiây**:

\[
\text{Số CPU tương đương} = \frac{\text{CPU quota}}{\text{CPU period}} = \frac{50.000}{100.000}=0{,}5
\]

`--cpus` là cách khai báo thuận tiện. Docker cũng có các tùy chọn mức thấp như `--cpu-period` và `--cpu-quota` trên hệ thống hỗ trợ. Container không được “cấp riêng nửa lõi vật lý”: các tiến trình vẫn được kernel lập lịch trên CPU thực tế.

**Shares/weight: mức ưu tiên tương đối khi tranh chấp.** Ví dụ:

~~~bash
docker run --rm --cpu-shares=512 alpine:3.21 true
docker run --rm --cpu-shares=1024 alpine:3.21 true
~~~

Khi hai nhóm cùng cần CPU và cạnh tranh tài nguyên, nhóm thứ hai có thể được ưu tiên thời gian CPU tương đối cao hơn nhóm thứ nhất, theo chính sách scheduler và cấu hình thực tế. Đây **không phải giới hạn cứng** và cũng không bảo đảm container thứ hai luôn nhận chính xác gấp đôi CPU. Trên cgroup v2, Docker/runtime có thể chuyển giá trị shares thành trọng số thích hợp của controller CPU.

**Cpuset: chỉ cho phép chạy trên tập CPU nhất định.** Ví dụ:

~~~bash
docker run --rm --cpuset-cpus="0,1" alpine:3.21 true
~~~

Container được phép chạy trên CPU logic 0 và 1 nếu chúng tồn tại và được cho phép bởi các nhóm cha. `--cpuset-cpus` **không tự áp hạn mức 2 CPU**: nếu có công việc và lịch CPU cho phép, nhóm có thể khai thác cả hai CPU; có thể phối hợp cpuset với quota.

### Dấu hiệu CPU throttling

Một service có thời gian đáp ứng tăng, nhưng số CPU đang sử dụng không đạt kỳ vọng. Hãy kiểm tra:

- `docker stats`: CPU sử dụng thực tế của container.
- Trên cgroup v2, `cpu.stat`: đặc biệt `nr_throttled` và `throttled_usec`.
- Số core logic, quota, cpuset, giới hạn nhóm cha và tải CPU của các container khác.

Nếu `nr_throttled` tăng nhanh trong lúc service chậm, quota quá nhỏ **có thể** là nguyên nhân; vẫn cần đối chiếu workload và các chỉ số khác. Trên cgroup v1, tên đơn vị và trường của thống kê CPU có thể khác.

## 4. Quản lý bộ nhớ: giới hạn cứng, áp lực RAM và OOM

Bộ nhớ có một điểm quan trọng khác CPU: Linux không thể chỉ “tạm dừng sử dụng RAM” rồi lấy lại ngay toàn bộ bộ nhớ ứng dụng đã giữ. Kernel phải reclaim cache, thực hiện swap (nếu được phép) hoặc đối mặt với tình trạng hết bộ nhớ.

### 4.1. Giới hạn cứng và giới hạn mềm

~~~bash
docker run --rm \
  --memory=256m \
  --memory-reservation=128m \
  alpine:3.21 sh -c 'echo "Memory settings configured"'
~~~

- `--memory=256m` đặt **hard limit** khoảng 256 MiB. Khi nhóm không thể giữ mức sử dụng trong giới hạn sau các nỗ lực reclaim phù hợp, kernel có thể kích hoạt **cgroup OOM** và kill một hay nhiều tiến trình.
- `--memory-reservation=128m` cung cấp **ngưỡng mềm/hướng ưu tiên** khi hệ thống chịu áp lực bộ nhớ. Nó không phải phần RAM 128 MiB được cấp vật lý riêng, không có nghĩa Docker cam kết chừa sẵn 128 MiB, và không tự làm OOM tại mốc 128 MiB.
- Bộ nhớ được cgroup hạch toán có thể gồm các thành phần ngoài heap ứng dụng, ví dụ các trang cache do nhóm sử dụng. Vì thế số đo từ `docker stats` không nhất thiết trùng chỉ số RSS của một tiến trình.

Trên cgroup v2, một số tệp hữu ích:

| Tệp | Ý nghĩa |
| --- | --- |
| `memory.current` | Mức bộ nhớ cgroup đang được hạch toán. |
| `memory.max` | Giới hạn cứng; giá trị `max` nếu không đặt giới hạn ở cấp đó. |
| `memory.high` | Ngưỡng gây áp lực reclaim/throttle, không đồng nghĩa hard OOM limit. |
| `memory.events` | Bộ đếm sự kiện, ví dụ `high`, `max`, `oom` và `oom_kill`. |
| `memory.stat` | Phân rã việc sử dụng bộ nhớ theo các loại do kernel báo cáo. |

Các tệp trên phụ thuộc cgroup v2 và controller tương ứng có được bật hay không. Không phải mọi lựa chọn Docker đều ánh xạ một-một vào một tệp duy nhất trên mọi phiên bản hệ thống.

### 4.2. RAM, swap và rủi ro cấu hình

Docker cung cấp `--memory-swap` để cấu hình tổng ngân sách **RAM + swap** trong trường hợp host hỗ trợ swap accounting. Ví dụ:

~~~bash
docker run --rm --memory=256m --memory-swap=512m alpine:3.21 true
~~~

Trong điều kiện swap được hỗ trợ và có sẵn, cấu hình này cho phép tổng mức RAM + swap tối đa khoảng 512 MiB, trong đó giới hạn RAM là 256 MiB. Nếu đặt `--memory-swap=256m` cùng `--memory=256m`, Docker yêu cầu không cho nhóm dùng thêm swap. Trên cgroup v2, kernel quản lý lượng swap bổ sung bằng cơ chế như `memory.swap.max`; con số trong tệp kernel không nhất thiết giống trực tiếp đối số `--memory-swap` của Docker.

Đừng phụ thuộc vào giá trị swap mặc định giữa những môi trường Docker khác nhau. Kiểm tra cả Docker Engine, cgroup và trạng thái swap của host. Dùng swap quá nhiều có thể giảm nguy cơ kill ngay lập tức nhưng tăng độ trễ nghiêm trọng, đặc biệt với dịch vụ nhạy độ trễ.

### 4.3. Khi container bị OOM

Một chuỗi sự kiện có thể xảy ra:

1. Ứng dụng cấp phát hoặc giữ ngày càng nhiều bộ nhớ.
2. Usage của cgroup tăng; kernel thử reclaim các trang có thể thu hồi.
3. Nếu vẫn không đáp ứng được ràng buộc hard limit, OOM trong cgroup có thể xảy ra.
4. Kernel kill tiến trình được chọn; nếu tiến trình chính chết, container thường kết thúc. Với hệ thống có restart policy, container có thể được khởi động lại.

Kiểm tra sau khi container dừng:

~~~bash
docker inspect --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}' ten-container
docker logs --tail 100 ten-container
docker events --filter container=ten-container
~~~

Lệnh `docker events` ở ví dụ trên theo dõi sự kiện liên tục; kết thúc bằng **Ctrl+C** sau khi đã quan sát đủ. Cờ `OOMKilled=true` là tín hiệu mạnh về OOM mà Docker đã nhận biết; mã thoát `137` có thể xuất hiện khi tiến trình nhận SIGKILL, nhưng **không chứng minh riêng lẻ** rằng OOM là nguyên nhân. Để kết luận cần kiểm tra thời điểm, log và sự kiện từ kernel/container runtime.

Không nên tắt OOM killer như một cách “sửa” lỗi thiếu RAM. Hãy đo đạc bộ nhớ thật, giảm số worker đồng thời, sửa memory leak, điều chỉnh limit và đánh giá swap trước.

## 5. PIDs: giới hạn số tác vụ do container tạo ra

Ứng dụng có thể tạo nhiều process hoặc thread: web server mở worker, JVM tạo nhiều thread, tác vụ nền spawn subprocess. **PIDs controller** cho phép đặt giới hạn tổng số tác vụ được đếm trong cgroup, giảm rủi ro một nhóm sinh quá nhiều tiến trình làm cạn tài nguyên chung.

~~~bash
docker run --rm --pids-limit=64 alpine:3.21 sh -c 'echo "PIDs limit configured"'
~~~

Trong cgroup v2:

- `pids.current`: số tác vụ đang được đếm.
- `pids.max`: trần số tác vụ; `max` nếu không đặt trần ở cấp này.
- `pids.events`: các sự kiện chạm giới hạn, ví dụ `max`.

Khi đạt ngưỡng, lệnh tạo tiến trình/thread mới có thể thất bại, thường gây lỗi như “Resource temporarily unavailable”. Đây không nhất thiết là lỗi ứng dụng “không còn PID số”; cần kiểm tra `pids.current`, `pids.max`, cấu hình thread pool và các giới hạn từ cgroup cha.

**Lưu ý:** PIDs controller thường đếm cả các thread ở mức kernel. `--pids-limit=64` không nhất thiết cho phép một ứng dụng tạo 64 process *và* vô hạn thread.

## 6. I/O, mạng, dung lượng đĩa: phạm vi của cgroups

### Block I/O

Cgroups có thể giới hạn hoặc điều phối hoạt động đọc/ghi thiết bị khối. Trên cgroup v2, các tệp như `io.max`, `io.weight` và `io.stat` được dùng khi controller và thiết bị tương ứng hỗ trợ. Docker có một số tùy chọn như `--device-read-bps`, `--device-write-bps`, `--blkio-weight` để đặt chính sách I/O.

Ví dụ cú pháp (cần thay đường dẫn bằng **thiết bị khối thật** và xác minh runtime hỗ trợ):

~~~bash
docker run --rm \
  --device-read-bps=/dev/THIET_BI:10mb \
  alpine:3.21 true
~~~

`/dev/THIET_BI` chỉ là chỗ giữ vị trí minh họa, **không phải lệnh có thể chạy nguyên xi**. Cần xác định đúng thiết bị và xét filesystem, storage driver, kernel và cách Docker ghi dữ liệu. Kiểm soát I/O ở cgroup không đồng nghĩa mọi thao tác lên bind mount, volume, filesystem mạng hoặc tầng storage ảo hóa đều có cùng hiệu lực.

### Những thứ cgroup không tự giải quyết

- **Băng thông mạng:** network namespace tách giao diện và ngăn xếp mạng; hạn chế tốc độ truyền thường cần cơ chế mạng như traffic control (`tc`), policy của CNI hoặc hạ tầng ngoài Docker.
- **Dung lượng lưu trữ:** cgroup I/O điều tiết tốc độ/ưu tiên đọc ghi, không mặc nhiên đặt quota số GiB cho filesystem hay volume. Dung lượng cần cơ chế quota/storage riêng.
- **Số file descriptor:** `--ulimit nofile=...` áp dụng giới hạn tài nguyên mức tiến trình (`RLIMIT_NOFILE`), không phải một controller cgroup.
- **Quyền truy cập host:** cgroups quản lý mức dùng tài nguyên, không thay thế user namespace, capabilities, seccomp, AppArmor/SELinux hay phân quyền filesystem.

Mỗi hệ thống có nhiều tầng tài nguyên; đặt giới hạn đúng tầng sẽ giúp tránh chẩn đoán sai khi ứng dụng chậm hoặc không cấp phát được tài nguyên.

## 7. Thực hành: đặt giới hạn và quan sát một container đang chạy

Các lệnh bên dưới giả định bạn có Docker Engine hoạt động, đang chạy **Linux containers** và image `alpine:3.21` có thể được tải. Ví dụ sử dụng cú pháp Bash/terminal Linux. Với PowerShell, hãy viết các lệnh Docker dài trên một dòng hoặc đổi ký tự nối dòng sang cú pháp PowerShell.

### Bước 1 — Kiểm tra cgroup của Docker Engine

~~~bash
docker info --format 'Cgroup={{.CgroupVersion}}, driver={{.CgroupDriver}}'
~~~

Ghi lại cgroup v1 hay v2 và driver. Nếu Docker chạy trên Desktop, hãy nhớ thông số mô tả Linux VM/backend của Docker.

### Bước 2 — Chạy CPU workload có giới hạn

~~~bash
docker run -d \
  --name cgroup-lab \
  --cpus=0.5 \
  --memory=256m \
  --memory-reservation=128m \
  --pids-limit=64 \
  alpine:3.21 \
  sh -c 'while :; do :; done'
~~~

Vòng lặp shell này cố tình tạo CPU workload liên tục để dễ quan sát throttle. Chỉ dùng trong môi trường thực hành, sau đó xóa bằng lệnh ở Bước 5.

### Bước 3 — Kiểm tra cấu hình Docker đã nhận

~~~bash
docker inspect \
  --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  cgroup-lab

docker stats --no-stream cgroup-lab
~~~

`HostConfig.Memory` thể hiện bộ nhớ tính theo byte; `NanoCpus` biểu diễn hạn mức theo nano-CPU, nên `--cpus=0.5` thường tương ứng `500000000`. Khi vòng lặp bận, `docker stats` có thể hiển thị mức dùng xấp xỉ 50% một CPU logic, nhưng kết quả thay đổi theo cách Docker tính CPU%, chu kỳ đo, phần cứng và mức tải host.

### Bước 4 — Đọc trực tiếp cgroup từ bên trong container

~~~bash
docker exec cgroup-lab sh -c 'cat /proc/self/cgroup'
docker exec cgroup-lab sh -c 'if [ -f /sys/fs/cgroup/cgroup.controllers ]; then echo "cgroup v2"; cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/pids.max; else echo "Not a visible cgroup v2 unified mount"; fi'
~~~

Ở hệ thống dùng cgroup v2 và có các tệp cần thiết, bạn thường thấy:

- `cpu.max` có quota/period phù hợp với khoảng 0,5 CPU, chẳng hạn `50000 100000`.
- `cpu.stat` có bộ đếm throttling tăng khi workload liên tục vượt quota.
- `memory.max` gần `268435456` byte (256 MiB).
- `pids.max` bằng `64`.

Giá trị thực tế có thể khác theo cấu hình backend, phiên bản kernel, cgroup namespace và giới hạn cha. Trong môi trường cgroup v1, dùng các đường dẫn và tệp tương ứng của v1; **không suy ra Docker đã bỏ qua limit chỉ vì tệp v2 không tồn tại**.

### Bước 5 — Dọn dẹp

~~~bash
docker rm -f cgroup-lab
~~~

Lệnh này dừng và xóa container thực hành. Không dùng `--rm` ở Bước 2 vì trong thực tế bạn thường muốn giữ metadata của một container đã kết thúc để chẩn đoán sự cố.

## 8. Áp dụng giới hạn với Docker Compose

Khi khai báo nhiều dịch vụ bằng Compose, các giới hạn có thể được đặt ngay trong cấu hình service:

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 300"]
    cpus: 1.0
    mem_limit: 512m
    mem_reservation: 256m
    pids_limit: 128

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 300"]
    cpus: 0.5
    mem_limit: 256m
    pids_limit: 64
~~~

Giả sử nội dung này được lưu thành `compose.yaml`, có thể thực hành:

~~~bash
docker compose up -d
docker compose ps
docker stats --no-stream
docker compose down
~~~

Các khóa `cpus`, `mem_limit`, `mem_reservation` và `pids_limit` dành cho service phải được phiên bản Docker Compose và backend hiện tại hỗ trợ. Compose còn có `deploy.resources`, nhưng phạm vi thực thi các tùy chọn `deploy` phụ thuộc chế độ triển khai và công cụ Compose; cần xác nhận bằng `docker inspect` sau khi chạy, đặc biệt khi chuyển giữa Compose cục bộ và Docker Swarm.

Việc đặt giới hạn cho từng service **không tự bảo đảm tổng tài nguyên luôn đủ**. Ví dụ, nếu host/VM chỉ có 2 GiB RAM nhưng bạn cho phép tám container cùng dùng 512 MiB, về lý thuyết tổng ngưỡng có thể vượt RAM host khi tất cả cùng tăng tải. Cần tính đến tổng mức sử dụng, mức dư địa cho kernel/runtime, cơ chế scheduling và thời gian cao điểm.

## 9. Chẩn đoán vấn đề tài nguyên theo triệu chứng

| Triệu chứng | Cần kiểm tra | Cách diễn giải và hướng xử lý |
| --- | --- | --- |
| API chậm khi CPU cao, latency tăng có chu kỳ | CPU quota, `cpu.stat`, `docker stats`, giới hạn cgroup cha | Nếu `nr_throttled` tăng nhanh, thử xác định quota có quá thấp so với workload không; xem xét tối ưu hoặc nâng hạn mức. |
| Container thoát đột ngột với mã 137 | `State.OOMKilled`, `memory.events`, log ứng dụng/kernel, lệnh stop/kill | 137 cho biết SIGKILL, có thể do OOM hoặc tác động khác; đối chiếu thêm bằng chứng trước khi kết luận. |
| Tạo thread/process thất bại dù RAM còn | `pids.current`, `pids.max`, `pids.events`, ulimit | Kiểm tra số thread/process đang mở, rò rỉ worker và giới hạn PIDs. |
| CPU thấp nhưng đọc ghi dữ liệu chậm | `io.stat`, device metrics, storage driver, filesystem, swap | Có thể bị điều tiết I/O hoặc nghẽn ở lớp lưu trữ; CPU thấp không loại trừ nghẽn I/O. |
| Container có limit cao nhưng không dùng được như kỳ vọng | Cgroup parent, cpuset, cấu hình rootless/systemd, Docker Desktop VM | Giới hạn cha hoặc backend có thể tạo trần thực tế nhỏ hơn trần được khai báo ở service. |
| `docker stats` và công cụ trong container báo RAM khác nhau | Page cache, memory accounting, cách hiển thị working set, RSS từng process | Hai công cụ có thể đo các đại lượng khác nhau; thống nhất metric trước khi so sánh. |

Quy trình xử lý thực tế:

1. **Xác nhận cấu hình** của container đang chạy bằng `docker inspect`.
2. **Đối chiếu số đo thực tế** với `docker stats` và metrics từ cgroup hoặc hệ thống theo dõi.
3. **Đọc log/sự kiện** và xác định triệu chứng ở CPU, memory, PIDs hay I/O.
4. **Kiểm tra giới hạn cấp trên**: VM, cgroup cha, tài nguyên host, orchestrator.
5. **Thử thay đổi có kiểm soát**, đo lại latency, throughput và tài nguyên; cập nhật cấu hình triển khai tương ứng.

Lưu ý cgroups cung cấp **accounting + enforcement** nhưng không tự giải quyết vấn đề tối ưu mã nguồn. Thêm CPU sẽ ít tác dụng nếu nghẽn nằm ở truy vấn cơ sở dữ liệu; thêm RAM không chữa được memory leak.

## 10. Rootless, systemd và bảo mật tài nguyên

Trên nhiều Linux host hiện đại, **systemd** quản lý cây cgroup và giao cho Docker/container runtime những vùng phù hợp. Docker có thể sử dụng driver `systemd` hoặc `cgroupfs`. Với **rootless Docker**, quyền cấu hình controller phụ thuộc việc cgroup được *delegate* cho người dùng và cấu hình host; một số limit có thể không hoạt động đầy đủ. Kiểm tra cảnh báo từ `docker info` và số liệu cgroup thực tế.

Trên **Docker Desktop**, các container Linux sử dụng tài nguyên nằm trong môi trường Linux ảo hóa. Một limit 512 MiB của container là giới hạn bên trong môi trường đó; toàn bộ Docker Desktop còn chịu ngân sách tài nguyên của Linux VM/backend. Điều chỉnh giới hạn ở một cấp không xóa được trần ở cấp khác.

Về an toàn vận hành, cgroups hỗ trợ giảm tác động của workload chạy quá mức, kể cả lỗi tạo hàng loạt process hoặc tiêu thụ RAM tăng không kiểm soát. Nhưng cgroups **không phải hàng rào bảo mật tuyệt đối**: nó không chặn mọi lỗi kernel, không bảo vệ secret hay file mount và không thay thế chính sách quyền tối thiểu.

Đặc biệt thận trọng với cấu hình `--privileged`, quyền truy cập Docker socket hoặc cấp các mount nhạy cảm: những quyền này có thể cho ứng dụng ảnh hưởng đến host vượt ra ngoài giới hạn tài nguyên mà quản trị viên mong đợi. Hạn mức CPU/RAM là công cụ **quản lý tài nguyên**, không phải sự cho phép chạy tùy ý mã độc.

## 11. Bài tập kiểm tra hiểu biết

**Câu 1.** Container A chạy với `--cpus=0.5`, container B với `--cpu-shares=1024` nhưng không đặt quota. Khi host nhàn rỗi, B có bị chặn ở “1 CPU” vì shares không?

*Gợi ý:* Không. Shares/weight là ưu tiên tương đối khi có cạnh tranh; không tự tạo hạn mức cứng. A mới có quota khoảng 0,5 CPU.

**Câu 2.** Trong một host dùng cgroup v2, container có `memory.max=268435456` và `memory.current` tăng gần mức đó. Vì sao ứng dụng có thể bị OOM dù `free` trong container cho thấy hệ thống còn nhiều RAM?

*Gợi ý:* Lệnh `free` có thể hiển thị thông tin bộ nhớ host/VM hoặc dữ liệu không phản ánh đúng giới hạn nhóm. Kernel thực thi hard limit **ở cgroup**, nên nhóm vẫn có thể OOM khi host chưa hết RAM.

**Câu 3.** Cấu hình `--pids-limit=64`, nhưng ứng dụng mới chỉ có 8 process và đã không thể tạo thread mới. Có thể xảy ra không?

*Gợi ý:* Có. PIDs controller còn tính các tác vụ/thread; số process do `ps` hiển thị không nhất thiết đại diện tổng số tác vụ được tính vào giới hạn.

**Câu 4.** Một nhóm cha bị giới hạn 1 CPU và chứa hai container con, mỗi container có `--cpus=1`. Chúng có thể đồng thời duy trì tổng 2 CPU không?

*Gợi ý:* Không, nếu cả hai thực sự nằm dưới giới hạn cấp cha 1 CPU. Quy tắc phân cấp khiến tổng mức sử dụng của nhóm con phải chịu giới hạn của nhóm cha.

**Câu 5.** Vì sao tăng `--memory` không chắc sửa được ứng dụng bị lỗi “too many open files”?

*Gợi ý:* Số file descriptor thường do `RLIMIT_NOFILE` và các yếu tố khác chi phối; đây là vấn đề khác với hard limit bộ nhớ cgroup.

## 12. Tóm lược kiến thức để vận hành Docker

Khi triển khai container, có thể dùng ba câu hỏi để thiết kế giới hạn:

1. **Tiến trình được thấy và truy cập cái gì?** Namespace, mount, mạng, quyền truy cập.
2. **Nhóm tiến trình được dùng và cạnh tranh tài nguyên ra sao?** Cgroups với quota, weight, memory limit, PIDs và I/O.
3. **Số liệu nào chứng minh cấu hình đang phát huy tác dụng?** Docker metadata, cgroup counters, metrics host và triệu chứng thực tế.

Cgroups là thành phần **Linux kernel** giúp Docker áp chính sách tài nguyên lên tiến trình container. Hiểu sự khác biệt giữa hard limit, ưu tiên tương đối và tài nguyên đang sử dụng giúp bạn đặt quota hợp lý, giải thích CPU throttling/OOM và phát hiện nguyên nhân khi ứng dụng chạy chậm trong môi trường Docker, Compose hay hạ tầng lớn hơn.
