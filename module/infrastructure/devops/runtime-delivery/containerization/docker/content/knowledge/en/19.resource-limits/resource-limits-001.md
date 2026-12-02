# Cgroup giới hạn tài nguyên nhưng không thay đổi tài nguyên vật lý của máy

Một máy chủ có 16 CPU logic và 32 GiB RAM. Bạn chạy một container bằng `docker run --cpus=1 --memory=512m`. Câu hỏi: **máy chủ có còn 1 CPU và 512 MiB RAM không?** Không. Phần cứng không bị thu nhỏ: máy vẫn có các CPU, DIMM RAM và thiết bị I/O vật lý ban đầu. Docker chỉ yêu cầu hệ điều hành **giới hạn mức tài nguyên mà nhóm tiến trình của container được sử dụng**.

Trên Linux, cơ chế cốt lõi thực thi những giới hạn này là **control groups (cgroups)**. Cgroup giúp kernel kiểm soát thời gian CPU, bộ nhớ, số process/thread và một số hoạt động I/O của tập tiến trình, chứ **không tự thay đổi phần cứng**, không tạo thêm CPU/RAM và không bảo đảm mỗi container được cấp sẵn một phần tài nguyên vật lý riêng.

Bài thuộc chương **Giới hạn tài nguyên** của module Docker về Docker Engine, image, container, mạng, volume, Dockerfile, BuildKit, Compose và vận hành. Sau bài, bạn cần giải thích được sự khác nhau giữa **capacity của host**, **hạn mức cgroup**, **sử dụng thực tế**, **reservation/weight** và **cô lập tài nguyên**, sử dụng Docker CLI/Compose để cấu hình, quan sát bằng `docker stats` và file cgroup, nhận diện CPU throttling hoặc OOM, đồng thời tránh nhầm limit với tài nguyên vật lý thực sự có sẵn.

## 1. Mô hình đúng: cgroup giới hạn hành vi, không biến đổi phần cứng

### 1.1. Ba con số phải tách biệt

Hãy tưởng tượng một Docker Engine chạy trên Linux host hoặc trong VM của Docker Desktop:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Tài nguyên vật lý / khả dụng của Engine host** | Host/VM có 8 CPU logic, 16 GiB RAM | Năng lực phần cứng và dung lượng OS có thể phân phối tại thời điểm đó |
| **Hạn mức của một cgroup/container** | CPU quota tương đương 1.5 CPU; memory max 512 MiB | Mức sử dụng được **phép** trong phạm vi luật kernel áp dụng |
| **Tài nguyên thực tế đang sử dụng** | 0.2 CPU, 80 MiB RAM | Mức tiến trình thực sự tiêu thụ, biến động theo công việc |

Giới hạn `--cpus=1.5` **không tạo 1,5 CPU vật lý riêng**. Nó hạn chế tổng lượng **CPU time** mà cgroup có thể tiêu thụ trên một khoảng điều tiết, không nhất thiết buộc mọi thread chỉ chạy trên một hoặc hai CPU cố định.

Giới hạn `--memory=512m` **không cấp phát trước 512 MiB RAM cho container**. Nó đặt một ngưỡng quản lý sử dụng bộ nhớ; kernel vẫn sử dụng bộ nhớ vật lý của host/VM và có thể thu hồi cache, swap hoặc kích hoạt OOM khi giới hạn bị vượt tùy cấu hình.

### 1.2. Sơ đồ trách nhiệm

~~~mermaid
flowchart TB
    HW["Phần cứng vật lý<br/>CPU cores, RAM, thiết bị I/O"] --> OS["Linux kernel của Docker Engine host<br/>scheduler, memory manager, block I/O"]
    OS --> CG["Hệ thống cgroup phân cấp"]
    CG --> A["Cgroup container A<br/>CPU quota 1; memory.max 512 MiB"]
    CG --> B["Cgroup container B<br/>CPU quota 2; memory.max 1 GiB"]
    CG --> O["Các cgroup/process khác<br/>host và container khác"]
    A --> P1["Process và thread A"]
    B --> P2["Process và thread B"]
    O --> P3["Process ngoài hai container"]
~~~

Cả hai container và tiến trình host đều **chia sẻ tài nguyên thực**. Nếu host quá tải, có nhiều cgroup tranh CPU/bộ nhớ, hoặc một giới hạn ở cgroup cha thấp hơn, khả năng thực tế còn có thể thấp hơn con số bạn đặt.

**Câu nhớ nhanh:** *Limit là luật kiểm soát tiêu thụ; capacity là những gì máy có; usage là những gì tiến trình đang dùng.* Ba khái niệm liên hệ với nhau nhưng không đồng nhất.

### 1.3. Cgroup có “giữ chỗ” tài nguyên không?

Không nên hiểu một CPU quota là “đặt chỗ” một CPU. CPU quota là **trần tiêu thụ theo thời gian**. Container nhàn rỗi không cần nhận đủ trần đó, và các tiến trình khác vẫn có thể được scheduler sử dụng CPU rảnh.

Tương tự, memory limit là **trần/hành vi xử lý khi áp lực bộ nhớ**; không phải bảo đảm luôn có đúng lượng RAM ấy. Muốn bảo đảm hiệu năng còn cần lập kế hoạch dung lượng host, reservation/priority phù hợp, giới hạn cgroup cha, cơ chế điều phối và đo lường tải thực tế.

## 2. Cgroup là gì và vì sao Docker cần nó?

### 2.1. Control group gắn với tập process

Cgroup là một cơ chế của **Linux kernel** để tổ chức tiến trình thành nhóm phân cấp và áp dụng cơ chế **theo dõi, giới hạn hoặc điều tiết tài nguyên**. Docker Engine và container runtime đặt các process của container vào những cgroup tương ứng. Kernel mới là thành phần thực thi các bộ điều khiển; Docker CLI chỉ là giao diện cấu hình.

Ví dụ các controller thường gặp:

| Controller | Kiểm soát chính | Ví dụ quan sát/cấu hình |
|---|---|---|
| `cpu` | CPU bandwidth, trọng số chia CPU khi tranh chấp | `cpu.max`, `cpu.weight` trong cgroup v2 |
| `cpuset` | Tập CPU và memory node mà task được phép sử dụng | `cpuset.cpus.effective` |
| `memory` | Mức sử dụng bộ nhớ, thu hồi, giới hạn/OOM, một số đặc tính swap | `memory.current`, `memory.max`, `memory.events` |
| `pids` | Số task (process/thread) có thể tạo trong cgroup | `pids.current`, `pids.max` |
| `io` | Chính sách/giới hạn I/O theo thiết bị khi kernel/driver hỗ trợ | `io.stat`, `io.max`, `io.weight` |

Không phải mọi controller đều sẵn có hoặc có cùng chức năng ở tất cả host. Kernel, cgroup mode, quyền delegation, rootless Docker, container runtime, storage driver, Docker Desktop/WSL và trình điều phối ảnh hưởng khả năng cấu hình.

### 2.2. Cgroup v1 và v2

Có hai họ giao diện quan trọng:

- **Cgroup v1:** các controller có hierarchy/giao diện riêng, ví dụ `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes`, `pids.max`.
- **Cgroup v2:** một mô hình hierarchy thống nhất, các file như `cpu.max`, `cpu.stat`, `memory.max`, `memory.current`, `memory.events` và `pids.max`.

Cgroup v2 ngày càng phổ biến trên các Linux distro hiện đại; không nên viết hướng dẫn mặc định rằng mọi host đều có một đường dẫn v1. Trước khi đọc file, hãy **phát hiện mode** trong container hoặc host.

Một cách kiểm tra đơn giản khi container được gắn cgroup filesystem:

~~~sh
if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
  echo "cgroup v2"
else
  echo "cgroup v1 or another mount layout"
fi
~~~

Kiểm tra trên chỉ là dấu hiệu thực hành. Trong các môi trường cgroup namespace/mount hạn chế, đường dẫn có thể khác, không được mount đầy đủ hoặc bị quyền truy cập chặn.

### 2.3. Cgroup namespace không phải tài nguyên riêng

Docker có thể sử dụng **cgroup namespace** khiến tiến trình trong container nhìn thấy một cách trình bày khác của đường dẫn cgroup. Điều này không tạo thêm RAM/CPU vật lý; nó thay đổi **phạm vi hiển thị cấu trúc cgroup**, trong khi kernel vẫn áp dụng giới hạn đối với process.

Cũng cần phân biệt:

- **Namespace** (PID, network, mount, user...): phân tách góc nhìn/định danh và một số đối tượng của hệ thống.
- **Cgroup**: đo và điều tiết tài nguyên của nhóm process.
- **Seccomp, capabilities, AppArmor/SELinux**: hạn chế hành vi và quyền, không phải thay thế CPU/memory limits.
- **VM**: ảo hóa phần cứng/OS với ranh giới khác; bên trong VM vẫn có thể dùng cgroup.

Một container có cgroup không đồng nghĩa có riêng một kernel, một CPU vật lý hoặc một thanh RAM.

## 3. CPU: quota, weight và cpuset là ba cách điều khiển khác nhau

### 3.1. `--cpus` giới hạn CPU time, không đổi số lõi

Ví dụ:

~~~bash
docker run --rm --cpus=0.5 alpine:3.21 \
  sh -c 'echo "container started"; sleep 2'
~~~

`--cpus=0.5` đặt một trần CPU bandwidth tương đương **nửa thời gian của một CPU logic trên khoảng điều tiết**, theo cơ chế CPU quota/period. Nó không làm hệ điều hành host mất đi một nửa CPU.

Trong cgroup v2, cơ chế này thường được thể hiện bằng `cpu.max`:

~~~text
50000 100000
~~~

Hai số trên minh họa **quota 50.000 microsecond trên period 100.000 microsecond**, tức 0,5 CPU về mặt CPU time bình quân theo chu kỳ. Đơn vị và giá trị thực nên được đọc từ cgroup; không giả định mọi thiết lập có period mặc định giống nhau.

Đối với `--cpus=2` trên host 8 CPU, các thread có thể được lịch chạy trên nhiều CPU, nhưng tổng CPU time dài hạn bị điều tiết ở mức tương đương 2 CPU (khi quota được áp dụng). Không nên nói “Docker chỉ còn nhìn thấy 2 CPU vật lý”.

### 3.2. CPU throttling là gì?

Khi các process muốn dùng CPU nhiều hơn quota cho phép trong một period, kernel có thể **throttle** cgroup cho đến khi period kế tiếp. Hậu quả thực tế:

- Throughput xử lý tác vụ CPU-bound giảm.
- Độ trễ một số request có thể tăng.
- Metrics CPU trên host chưa chắc đạt 100% mà container vẫn có hiện tượng throttling.
- Bản thân RAM của host và tốc độ xung CPU vật lý không bị Docker giảm chỉ vì quota.

Trên cgroup v2, `cpu.stat` thường cung cấp các số như `nr_periods`, `nr_throttled` và `throttled_usec`. Không dùng một counter tích lũy đơn lẻ để kết luận đang bị throttle nghiêm trọng: cần đo **mức thay đổi theo thời gian** cùng với latency/CPU usage.

### 3.3. `--cpu-shares` / CPU weight chỉ là ưu tiên tương đối

Ví dụ:

~~~bash
docker run --rm --cpu-shares=512 alpine:3.21 sleep 2
~~~

CPU shares **không đặt trần cứng “tối đa 512 CPU”** và không tương đương `--cpus=0.5`. Nó tạo **trọng số tương đối khi các nhóm cùng cạnh tranh CPU**; nếu host rảnh, container có thể sử dụng nhiều CPU hơn một tỷ lệ tưởng tượng từ weight.

Trong cgroup v2, Docker/runtime có thể chuyển thông số shares sang `cpu.weight` (thang và quy tắc quy đổi khác v1). Không so sánh trực tiếp trị số `--cpu-shares` với `cpu.weight` mà không biết cơ chế chuyển đổi.

Ví dụ hai container có trọng số khác nhau chỉ có ý nghĩa rõ khi chúng **cùng tranh CPU** và các điều kiện giới hạn/ancestor cgroup thích hợp. Weight không bảo đảm độ trễ hay lượng CPU tuyệt đối.

### 3.4. `--cpuset-cpus` giới hạn tập CPU được phép chạy

~~~bash
# Chỉ dùng khi host/Engine thực sự có CPU logic 0 và 1
docker run --rm --cpuset-cpus="0-1" alpine:3.21 sleep 2
~~~

`--cpuset-cpus` hạn chế **CPU affinity/cpuset**: tiến trình chỉ được lập lịch trên những CPU được phép. Đây là cơ chế **khác** quota:

| Giới hạn | Câu hỏi nó trả lời | Có phải giữ riêng CPU vật lý? |
|---|---|---|
| `--cpus=1.5` | Cgroup được tiêu thụ bao nhiêu CPU time? | Không |
| `--cpu-shares=512` | Khi tranh chấp, nhóm có trọng số tương đối thế nào? | Không |
| `--cpuset-cpus="0-1"` | Task được phép chạy trên CPU logic nào? | Không; tiến trình khác vẫn có thể dùng cùng CPU |
| Không đặt giới hạn CPU | Cgroup được dùng bao nhiêu khi host còn năng lực? | Phụ thuộc host, cha cgroup và tác vụ khác |

Muốn cô lập CPU vật lý nghiêm ngặt cho workload cần khả năng/thiết kế scheduling và CPU isolation ở cấp host phù hợp, không chỉ một option Docker.

## 4. Memory: hạn mức RAM không phải vùng RAM được cấp trước

### 4.1. `--memory` là ràng buộc bộ nhớ của cgroup

Ví dụ:

~~~bash
docker run --rm --memory=128m alpine:3.21 \
  sh -c 'echo "memory-limited-container"; sleep 2'
~~~

Docker yêu cầu memory controller đặt giới hạn cứng ở mức tương ứng **128 MiB**. Với cgroup v2, file `memory.max` thường thể hiện:

~~~text
134217728
~~~

Con số là byte (`128 × 1024 × 1024`). **Không có thao tác tạo thêm 128 MiB RAM**, cũng không có đảm bảo 128 MiB RAM vật lý được khóa dành riêng cho container.

Thực tế memory controller tính nhiều loại sử dụng như anonymous memory và page cache được charge cho cgroup theo quy tắc kernel; **không chỉ là heap của ứng dụng**. Một ứng dụng Java có heap giới hạn còn có metaspace, thread stacks, JIT code cache và native allocations.

### 4.2. Khi tiến sát memory limit

Một tiến trình có thể tạo thêm allocation hoặc truy cập dữ liệu khiến memory usage tăng. Khi cgroup gặp áp lực:

1. Kernel có thể thu hồi page cache hoặc những trang có thể reclaim.
2. Nếu chính sách và host cho phép, một số dữ liệu có thể bị swap, tùy giới hạn/cấu hình.
3. Nếu không thể đáp ứng allocation trong giới hạn, có thể xảy ra **cgroup OOM** và kernel chọn task để kill.

**Không phải mọi tình huống vượt hạn mức đều ngay lập tức kết thúc container**, vì kernel có thể reclaim/swap hoặc tiến trình bị dừng/giới hạn theo các cơ chế khác. Ngược lại, toàn bộ hệ thống có thể gặp **host-level OOM** ngay cả khi từng container đều đã có limit.

Khi điều tra, hãy tìm:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}}'
docker stats --no-stream CONTAINER_NAME
~~~

Nếu container bị OOM kill, bạn thường thấy `.State.OOMKilled=true` với trạng thái phù hợp. **Exit code 137 một mình không chứng minh OOM**, vì tiến trình cũng có thể nhận `SIGKILL` từ nguyên nhân khác.

### 4.3. Memory reservation không phải hard cap

Các thông số như `--memory-reservation` là **soft limit / tín hiệu điều tiết dưới áp lực** theo semantics Docker và kernel, không phải `--memory`. Cách ánh xạ sang các file cgroup có thể khác giữa v1/v2.

Nếu bạn cấu hình reservation 256 MiB và hard limit 512 MiB, không nên diễn giải rằng Docker đã **đặt sẵn 256 MiB RAM vật lý** để container luôn dùng. Host vẫn có giới hạn chung, kernel có thể reclaim/throttle theo chính sách và nhiều container có thể cùng tranh tài nguyên.

### 4.4. Memory swap có thể làm kết quả khác mong đợi

Ví dụ khái niệm:

~~~bash
docker run --rm --memory=256m --memory-swap=512m \
  alpine:3.21 sleep 2
~~~

Trong Docker CLI, `--memory-swap` đặt **tổng giới hạn memory + swap** theo semantics tùy cấu hình, **không chỉ riêng dung lượng swap bổ sung**. Ở ví dụ trên, tổng 512 MiB có thể tương ứng tối đa 256 MiB swap bổ sung cho 256 MiB memory nếu host hỗ trợ và cho phép swap. Nếu `--memory-swap` bằng `--memory`, thông thường không cho sử dụng swap vượt phần memory đã cấp.

**Không mặc định mọi môi trường có swap**: kernel, cgroup v2, rootless, Docker Desktop/VM và cấu hình host có thể làm tùy chọn không hoạt động như kỳ vọng hoặc có cảnh báo. Trong bài lab chính, ta không thay swap để tránh làm thí nghiệm phụ thuộc host.

### 4.5. Vì sao `docker stats` và `memory.current` có thể khác nhau?

`docker stats` cung cấp cách hiển thị tiện dùng về usage/limit và CPU I/O. Với các nền tảng Docker CLI nhất định, số **MEM USAGE** được điều chỉnh để loại trừ một phần reclaimable/inactive page cache so với con số memory charge thô trong cgroup.

Vì vậy:

- `memory.current` (cgroup v2) cho thấy mức memory charge theo bộ đếm của kernel.
- `docker stats` là góc nhìn tổng hợp của Docker, có thể xử lý số liệu cache trước khi hiển thị.
- `free -m` hoặc `/proc/meminfo` trong container **có thể phản ánh host/VM**, không phải memory.max của cgroup.
- Trạng thái OOM và áp lực bộ nhớ nên được xác minh bằng nhiều bằng chứng, không chỉ một lệnh `free`.

## 5. Giới hạn tiến trình và I/O: không chỉ CPU, RAM

### 5.1. PIDs controller giới hạn process/thread

~~~bash
docker run --rm --pids-limit=64 alpine:3.21 sleep 2
~~~

Giới hạn này nhắm vào số task được cgroup phép tạo. Trên Linux, một số công cụ hiển thị tiến trình theo PID nhưng kernel/cgroup PID controller tính các **task**, có thể bao gồm thread. Vì vậy `--pids-limit=64` **không có nghĩa chắc chắn tạo được 64 process với mỗi process hàng trăm thread**.

Nếu gần ngưỡng, các lệnh tạo process/thread mới có thể thất bại với thông báo kiểu `Resource temporarily unavailable`. Điều này giúp giới hạn tác động của vòng lặp sinh process không kiểm soát, nhưng không thay thế bảo mật ứng dụng hay giới hạn ulimit/user.

Cgroup v2 thường có `pids.current` và `pids.max`. Trong các container ứng dụng Java/Node.js, cần tính cả thread pool, worker processes và process phụ khi đặt hạn mức.

### 5.2. I/O: giới hạn hiệu năng truy cập thiết bị, không thu nhỏ đĩa

Docker/Linux có thể hỗ trợ các tùy chọn liên quan block I/O như **I/O weight** hoặc **giới hạn băng thông/IOPS theo thiết bị**. Khả năng phụ thuộc controller `io`/`blkio`, filesystem, driver và thiết bị thực.

Ví dụ cú pháp mang tính minh họa (không chạy với thiết bị bất kỳ):

~~~bash
# MẪU: chỉ dùng sau khi xác định đúng block device thuộc Engine host.
docker run --rm \
  --device-read-bps=/dev/DEVICE:1mb \
  alpine:3.21 sleep 2
~~~

`/dev/DEVICE` phải được thay bằng thiết bị thật phù hợp và hợp lệ trên host Linux; tùy chọn có thể không được hỗ trợ với Docker Desktop/backend nhất định. **Không dùng tùy tiện trên storage production**.

Giới hạn I/O:

- **Không thay đổi dung lượng vật lý của ổ đĩa**.
- Không tự giới hạn tổng số byte được lưu trong named volume hoặc writable layer như một disk quota.
- Có thể hạn chế throughput/IOPS đối với truy cập thiết bị tương ứng nếu bộ điều khiển hỗ trợ.
- Không đảm bảo hiệu năng I/O tuyệt đối dưới contention, cache hit hoặc thiết bị mạng.

Nếu mục tiêu là giới hạn **dung lượng lưu trữ** (disk quota), cần cơ chế storage driver/filesystem quota, volume backend hoặc chính sách riêng. Đừng gọi `--memory=512m` hay I/O weight là “giới hạn disk size”.

### 5.3. Bảng các giới hạn phổ biến

| Nhu cầu vận hành | Docker CLI | Tác động chính | Không có nghĩa là |
|---|---|---|---|
| Trần CPU time | `--cpus=1.5` | CPU bandwidth quota | Có 1,5 CPU vật lý riêng |
| Trọng số CPU | `--cpu-shares=512` | Ưu tiên tương đối khi cạnh tranh | Hard cap 50% CPU |
| Tập CPU được phép | `--cpuset-cpus="0-1"` | Affinity/cpuset CPU | Không ai khác được dùng CPU 0,1 |
| Trần memory | `--memory=512m` | Hạn mức memory controller | Container được cấp sẵn 512 MiB RAM |
| Memory dưới áp lực | `--memory-reservation=256m` | Soft guidance/điều tiết | Dành riêng 256 MiB RAM vật lý |
| Chính sách swap | `--memory-swap=1g` cùng `--memory` | Tổng memory + swap tùy host | Tạo thêm swap/RAM vật lý |
| Trần tasks | `--pids-limit=128` | Số task có thể tạo | Cấu hình mọi ulimit/thread pool |
| I/O thiết bị | `--device-read-bps=...` | Giới hạn đọc thiết bị khi hỗ trợ | Giảm dung lượng đĩa |
| Network bandwidth | Không có một `--cpus` tương đương chung | Cần cơ chế network shaping/policy riêng | Cgroup CPU tự giới hạn băng thông mạng |

## 6. Hai điều dễ nhầm: host capacity và thông tin kernel trong container

### 6.1. Vì sao `nproc` vẫn có thể cho kết quả lớn hơn CPU quota?

Ví dụ host có 8 CPU logic, container đặt `--cpus=1`. Khi chạy `nproc`, `lscpu` hoặc xem `/proc/cpuinfo`, bạn **không nên mặc định** những công cụ này sẽ báo “chỉ còn một CPU”. Chúng có thể phản ánh số CPU online, CPU trong affinity mask hoặc môi trường namespace/cgroup tùy công cụ và kernel.

CPU quota **giới hạn thời gian CPU**, không nhất thiết thay đổi số processor mà hệ điều hành báo hay mask CPU. Muốn biết quota, hãy đọc `cpu.max` (v2) hoặc các file quota v1 và thông số Docker inspect.

Một runtime như JVM hoặc thư viện quản lý thread có thể **tự nhận biết giới hạn cgroup** để điều chỉnh parallelism/heap. Nhưng không được giả định mọi phiên bản ngôn ngữ hay mọi thư viện đều có cùng cơ chế nhận biết container.

### 6.2. Vì sao `free` có thể hiển thị nhiều hơn memory limit?

Lệnh:

~~~bash
docker run --rm --memory=128m alpine:3.21 cat /proc/meminfo
~~~

có thể cho thấy số liệu **về RAM của Linux kernel host/VM**, chứ không phải `128 MiB`. Điều này **không chứng minh limit bị bỏ qua**.

Để kiểm tra hạn mức thật, đọc:

~~~bash
# Ví dụ cgroup v2; chỉ đúng nếu giao diện này có mặt trong container.
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
~~~

Với Docker Desktop, “host” của Linux container thường là VM/WSL, nên số liệu `/proc/meminfo` có thể phản ánh RAM cấp cho VM, **không nhất thiết tổng RAM vật lý của laptop**.

### 6.3. Ví dụ số học không thể cộng hạn mức để ra tài nguyên mới

Giả sử Docker Engine host có 4 CPU và 8 GiB RAM, còn ba container được cấu hình:

| Container | CPU quota | Memory hard limit |
|---|---:|---:|
| A | 2 CPU | 4 GiB |
| B | 2 CPU | 4 GiB |
| C | 2 CPU | 4 GiB |
| **Tổng mức trần khai báo** | **6 CPU** | **12 GiB** |

Tổng các trần **lớn hơn tài nguyên host** vẫn không làm host xuất hiện 6 CPU/12 GiB. Nếu cả ba container cùng đòi mức tối đa, chúng sẽ tranh các tài nguyên thực, có thể chịu throttling, memory pressure, swap và OOM.

Cgroup giúp **hạn chế và phân phối**, không “nhân bản phần cứng”. Lập kế hoạch workload cần xét tổng nhu cầu thực tế, mức burst, headroom cho host/daemon, page cache, sidecars và các tình huống lỗi.

## 7. Docker CLI: đặt giới hạn tại lúc tạo container

Ví dụ kết hợp:

~~~bash
docker run -d \
  --name cgroup-demo \
  --cpus=0.50 \
  --memory=128m \
  --pids-limit=64 \
  alpine:3.21 sleep 600
~~~

Lệnh tạo một container ngủ, tiêu thụ tài nguyên rất thấp, nhưng có các **hạn mức** rõ ràng. Mục đích là kiểm tra cấu hình; không cố tình làm host thiếu RAM hay chạy stress kéo dài.

Đọc cấu hình đã yêu cầu:

~~~bash
docker inspect cgroup-demo \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
~~~

Các số ở inspect thường theo đơn vị **byte**, **NanoCpus** và số lượng task cho từng trường. Ví dụ `NanoCpus` tương ứng 0,5 CPU thường là `500000000`. Cần hiểu field là **cấu hình Docker đã ghi nhận**, còn việc kernel thực thi phải được xác minh thêm ở cgroup và thông tin warning/support của host.

Xem hoạt động thực tế:

~~~bash
docker stats --no-stream cgroup-demo
~~~

Vì lệnh container chỉ là `sleep`, CPU usage và memory usage sẽ thấp hơn rất nhiều so với giới hạn. Đây là điều bình thường và là **minh chứng limit không có nghĩa đã tiêu thụ hay được cấp phát toàn bộ**.

### 7.1. Chỉnh limit cho container đang tồn tại

Docker CLI hỗ trợ `docker update` cho một số giới hạn, tùy môi trường:

~~~bash
docker update --cpus=0.75 --memory=192m cgroup-demo
docker inspect cgroup-demo \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}'
~~~

Đây là ví dụ cho container lab còn đang tồn tại. Một số giới hạn không thể cập nhật theo cùng cách, hoặc cần xử lý có điều kiện theo driver/kernel; giảm memory limit dưới mức đang sử dụng có thể gây áp lực/OOM. **Không thay limit production trực tiếp** trước khi đo usage và chuẩn bị rollback.

Với Docker Compose, cấu hình giới hạn nên nằm trong **file khai báo có kiểm soát** để các lần recreate giữ hành vi nhất quán. Thay đổi tay bằng `docker update` không thay thế việc cập nhật cấu hình nguồn của deployment.

### 7.2. Resource limits không nằm trong Dockerfile như ENTRYPOINT

Dockerfile quyết định cách tạo **image**: base image, chương trình, libraries, entrypoint, runtime defaults... CPU/memory limits là chính sách được áp dụng khi **tạo container** hoặc triển khai service.

Không thể coi:

~~~dockerfile
FROM alpine:3.21
CMD ["sleep", "600"]
~~~

là một Dockerfile đã đặt hard memory limit chỉ vì chương trình chạy rất nhẹ. Limits cần cấu hình bằng `docker run`, Compose, Kubernetes, Swarm hoặc một trình điều phối thích hợp; các cơ chế này có phạm vi và ngữ nghĩa cụ thể.

## 8. Lab A — Quan sát trực tiếp cgroup mà không cần stress

Lab này cho thấy Docker đã **cấu hình giới hạn** trong kernel, nhưng container không tự tiêu thụ mức giới hạn ấy.

**Điều kiện:** Docker Engine đang chạy Linux containers, hỗ trợ các tùy chọn CPU/memory/PIDs, có thể tải `alpine:3.21` nếu chưa có. Trên Docker Desktop, cgroup nằm trong Linux VM/WSL; không thay cấu hình host và không cần quyền privileged.

### 8.1. Tạo container với limit nhỏ và an toàn

~~~bash
docker run -d \
  --name cgroup-demo \
  --cpus=0.50 \
  --memory=128m \
  --pids-limit=64 \
  alpine:3.21 sleep 600
~~~

Nếu bạn đã chạy lệnh tương tự ở mục 7, **tái sử dụng container `cgroup-demo`**, không tạo hai container cùng tên. Xác minh:

~~~bash
docker ps --filter name=cgroup-demo
docker inspect cgroup-demo \
  --format '{{json .HostConfig}}'
docker stats --no-stream cgroup-demo
~~~

Lệnh inspect có thể in nhiều trường JSON; tránh xuất toàn bộ dữ liệu inspect của hệ thống production vào log công khai vì có thể chứa cấu hình nhạy cảm. Bài lab không cấp credential.

### 8.2. Kiểm tra cgroup v2 từ bên trong container

~~~bash
docker exec cgroup-demo sh -c '
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    echo "mode=cgroup-v2"
    printf "cpu.max="; cat /sys/fs/cgroup/cpu.max
    printf "memory.max="; cat /sys/fs/cgroup/memory.max
    printf "memory.current="; cat /sys/fs/cgroup/memory.current
    printf "pids.max="; cat /sys/fs/cgroup/pids.max
    printf "pids.current="; cat /sys/fs/cgroup/pids.current
  else
    echo "mode=not-unified-v2; inspect v1 layout separately"
  fi
'
~~~

Với cgroup v2 và cấu hình được áp dụng như dự kiến:

- `cpu.max` thường gần `50000 100000`, biểu diễn 0,5 CPU về quota/period.
- `memory.max` thường là `134217728` byte, tương đương 128 MiB.
- `pids.max` thường là `64`.
- `memory.current` là mức sử dụng **hiện tại**, thấp hơn hạn mức với container chỉ ngủ.
- `pids.current` phản ánh số task đang tồn tại, thường ít hơn 64 rất nhiều.

Các file có thể không có hoặc bị giới hạn quyền tùy cgroup mode, namespace, rootless và runtime. Nếu container không hiển thị đầy đủ file controller, hãy xem `docker info`, `docker inspect` và báo cáo cấu hình host thay vì dùng `--privileged` để sửa lab.

### 8.3. Với cgroup v1 thì tìm ở đâu?

Trong những hệ thống cgroup v1, đường dẫn mount thường có dạng:

~~~text
/sys/fs/cgroup/cpu/cpu.cfs_quota_us
/sys/fs/cgroup/cpu/cpu.cfs_period_us
/sys/fs/cgroup/memory/memory.limit_in_bytes
/sys/fs/cgroup/memory/memory.usage_in_bytes
/sys/fs/cgroup/pids/pids.max
~~~

Nhưng mount layout có thể khác, ví dụ controller được gộp hoặc tiến trình nhìn thấy hierarchy riêng. Không copy nguyên các đường dẫn rồi kết luận limit “không tồn tại” khi một file không đọc được. `docker info` thường báo phiên bản cgroup và warning về controller/capabilities mà Engine sử dụng.

### 8.4. Đối chiếu quan sát của host và container

Trên host của Docker Engine/VM, **người có quyền** có thể xem năng lực host bằng công cụ hệ điều hành. Từ phía Docker CLI:

~~~bash
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker stats --no-stream cgroup-demo
~~~

`docker info` thể hiện tổng tài nguyên mà Docker Engine báo cho môi trường nó đang chạy, không nhất thiết là toàn bộ phần cứng của máy desktop nếu Engine nằm trong VM. Đối chiếu với `cpu.max`/`memory.max` để thấy:

- Engine có khả năng dùng nhiều CPU/RAM hơn giới hạn container.
- Container đang ngủ không tiêu thụ hết limit.
- Giới hạn container không thay đổi con số `.NCPU` hoặc `.MemTotal` của Docker Engine.

### 8.5. Dọn container lab

~~~bash
docker rm -f cgroup-demo
~~~

Chỉ xóa khi bạn xác nhận đây là container do lab tạo. Lệnh trên sẽ dừng container `sleep` và xóa nó. Không dùng `docker system prune` để dọn một container.

## 9. Lab B — CPU quota có thể gây throttling nhưng không giảm CPU host

Thí nghiệm này **tùy chọn** vì nó tạo CPU load ngắn. Chỉ thực hiện trên máy cá nhân hoặc môi trường đã được phép, không chạy trên host production hoặc CI runner dùng chung.

Để tạo workload ngắn (khoảng vài giây) bằng Python, giữ quota thấp:

~~~bash
docker run --rm \
  --cpus=0.50 \
  --memory=128m \
  python:3.12-alpine \
  python -c 'import time; end=time.monotonic()+3; n=0
while time.monotonic()<end:
    n+=1
print("cpu-workload-finished", n)'
~~~

Chương trình **không kiểm tra hiệu năng tuyệt đối**: số vòng lặp phụ thuộc CPU, nền tảng, container startup, tải của host và quota. Nó chỉ cung cấp một công việc CPU-bound có giới hạn thời gian, không phải benchmark chuẩn.

Để thấy counter throttling, chạy một container có tên ở trạng thái hoạt động rồi đọc `cpu.stat` trước và sau một giai đoạn tải (nếu có cgroup v2 và môi trường hỗ trợ). Không kết luận chỉ từ một số `nr_throttled` tuyệt đối vì counter có thể đã tích lũy từ trước.

### 9.1. CPU percent thường được hiểu sai

`docker stats` có thể báo CPU% cao hơn 100% khi một container sử dụng nhiều CPU logic trên hệ nhiều core (theo cách tính của Docker). `--cpus=0.5` không đồng nghĩa “host luôn hiển thị 50% tổng CPU” trên host 16 CPU. Nó là mức tương đương **0,5 CPU logic** theo quota; tỷ lệ so với **tổng CPU vật lý của host** là một cách đo khác.

CPU quota không bắt buộc process chỉ chạy trên một core cụ thể. Muốn quan sát nơi thread được scheduling, cần dữ liệu affinity/cpuset/scheduler của host; quota và affinity vẫn là hai chính sách khác nhau.

### 9.2. Latency có thể xấu dù host CPU còn rảnh

Nếu app bị quota 0,5 CPU, có thể bị throttle trong khi CPU của host còn tài nguyên trống. Điều đó phản ánh **hạn mức do chính bạn đặt** chứ không chứng minh host thiếu CPU vật lý.

Khi tối ưu dịch vụ web/worker, theo dõi **request latency**, queue length, CPU throttling, số worker và GC. Đừng tăng quota chỉ vì thấy một request chậm khi nguyên nhân là I/O, lock hoặc network.

## 10. Lab C — Giới hạn memory và tránh gây OOM không cần thiết

Không cần cố làm container OOM để chứng minh memory controller tồn tại. Ta có thể chạy một ứng dụng tiêu thụ bộ nhớ nhỏ, dưới mức hạn chế của lab:

~~~bash
docker run --rm \
  --memory=128m \
  python:3.12-alpine \
  python -c 'data=bytearray(16*1024*1024); data[0]=7; print("allocated-bytes=",len(data))'
~~~

Đây là ví dụ allocation 16 MiB, không buộc host phải thực hiện memory pressure cực lớn. Python interpreter và runtime có overhead, vì vậy mức sử dụng thực **lớn hơn 16 MiB**; điều này bình thường. Nếu host/Engine cực kỳ thiếu tài nguyên, ứng dụng vẫn có thể lỗi; không coi đây là phép đo lượng RAM host.

Trong môi trường production, điều quan trọng không phải cố làm OOM để “test”, mà là **đặt limit phù hợp với đo đạc peak usage và headroom**, cấu hình alert, restart/rollout policy và kiểm tra đường xử lý khi OOM.

### 10.1. OOM kill, exit code và điều tra sau sự cố

Khi một container đã dừng bất thường:

~~~bash
docker ps -a --filter name=YOUR_CONTAINER
docker inspect YOUR_CONTAINER \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} status={{.State.Status}}'
docker logs --tail 100 YOUR_CONTAINER
~~~

Thay `YOUR_CONTAINER` bằng container có thật. Nếu container bị `--rm` xóa ngay sau khi chết, bạn không còn đối tượng inspect; với sự cố cần chẩn đoán, giữ container hoặc thu thập metrics/log trước.

Một số dấu hiệu:

| Dấu hiệu | Có thể chỉ ra | Không được kết luận |
|---|---|---|
| `OOMKilled=true` | Kernel/Docker ghi nhận OOM kill với container | Mọi lỗi memory đều là OOM kill |
| `ExitCode=137` | Tiến trình chết do SIGKILL hoặc nguyên nhân tương ứng | Chắc chắn do vượt `--memory` |
| `memory.events: oom_kill` tăng (v2) | Có task trong cgroup bị OOM kill | Không cần đối chiếu thời gian/process |
| `docker stats` memory gần limit | Áp lực memory có thể tăng | Lần sau chắc chắn OOM ở đúng số hiển thị |
| Host còn RAM free | Host chưa hết RAM theo một thước đo | Cgroup không thể bị OOM/throttle |
| `free -m` trong container hiển thị RAM host | Procfs có góc nhìn host/VM | Container được phép sử dụng hết lượng RAM ấy |

**Cgroup OOM có thể xảy ra ngay cả khi host còn RAM trống**, vì hard limit của container là ràng buộc độc lập. Ngược lại, host-level OOM cũng có thể xảy ra khi tổng áp lực từ nhiều process vượt năng lực host.

## 11. Docker Compose: đặt giới hạn ở cấu hình triển khai

Compose giúp khai báo chính sách tài nguyên nhất quán qua các lần tạo/recreate service. Ví dụ một API đơn giản:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
    ports:
      - "127.0.0.1:18080:8080"
    cpus: 0.50
    mem_limit: 128m
    mem_reservation: 64m
    pids_limit: 64
    restart: unless-stopped
~~~

Các trường trên minh họa:

- `cpus: 0.50`: hạn mức CPU time tương đương 0,5 CPU khi Engine hỗ trợ.
- `mem_limit: 128m`: hard memory limit.
- `mem_reservation: 64m`: yêu cầu memory reservation/soft policy, **không phải cấp sẵn 64 MiB RAM**.
- `pids_limit: 64`: trần task của service container.
- `ports`: publish trên IPv4 loopback host cho lab, không tự mở cổng ra Internet.
- `restart: unless-stopped`: chính sách khởi động lại khi container dừng; **không sửa được lỗi memory limit quá thấp** và có thể gây vòng lặp restart nếu app liên tục OOM.

Chạy trong thư mục riêng chứa `compose.yaml`:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 30 api
docker stats --no-stream
~~~

Kiểm tra limit thực:

~~~bash
docker compose ps -q api
docker inspect CONTAINER_ID \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
~~~

Thay `CONTAINER_ID` bằng ID trả về từ lệnh trước. Đừng giả định mọi phiên bản Compose/Engine áp dụng các trường theo cùng cách; đối chiếu với `docker inspect` và file cgroup ở runtime.

Dọn đúng dự án lab:

~~~bash
docker compose down
~~~

Lệnh này không đồng nghĩa xóa image, named volume hoặc build cache. Không thêm `--volumes` nếu chưa kiểm tra dữ liệu.

### 11.1. Trường `deploy.resources` khác gì?

Bạn có thể gặp cấu hình Compose/Swarm với `deploy.resources.limits` và `deploy.resources.reservations`. Đây là **lớp khai báo deployment**; cách nó được áp dụng phụ thuộc chế độ triển khai, Compose implementation, orchestrator và phiên bản.

Không coi `reservations.cpus: '1'` là tạo **một CPU vật lý chuyên dụng**, hay `reservations.memory` là tự cấp RAM cứng trong Linux kernel. Trong Swarm/scheduler, reservation còn phục vụ **lập lịch và quyết định placement**. Hard limit và reservation có ngữ nghĩa khác nhau.

Để tránh mơ hồ trong lab `docker compose up` đơn host, dùng các trường service-level được hỗ trợ và **xác minh bằng inspect/cgroup**. Nếu dự án dùng cả service-level fields lẫn `deploy.resources`, chúng cần nhất quán theo tài liệu của phiên bản Compose đang triển khai.

### 11.2. Docker Compose recreate và giới hạn mới

Khi thay `cpus`, `mem_limit` hoặc `pids_limit` trong file Compose, hãy áp dụng qua quy trình cập nhật/recreate service, rồi kiểm chứng container thực tế. `docker compose restart` chỉ restart container cũ và **không phải cơ chế đảm bảo tái tạo HostConfig** khi file Compose thay đổi.

Khi thay memory limit xuống thấp, cần so sánh với mức sử dụng/peak và cấu hình ứng dụng để tránh tạo sự cố OOM ngay sau rollout. Có kế hoạch rollback nếu hệ thống bắt đầu throttle hoặc thiếu RAM.

## 12. Cgroup, giới hạn build và ứng dụng đa ngôn ngữ

### 12.1. BuildKit cũng tiêu thụ tài nguyên của Engine/host

Khi chạy `docker build`, việc biên dịch, giải quyết dependency và nén layer cần CPU, RAM và I/O thật. Cgroup limit của một **container runtime** không tự điều chỉnh tất cả tài nguyên của **BuildKit builder** hay những container build khác.

Với Buildx `docker-container` driver, builder có thể chạy như container riêng, có chính sách resource do driver/host áp dụng. Với driver khác, cách cô lập/cấp tài nguyên có thể khác. Muốn tối ưu hiệu năng build, cần đo tài nguyên của builder và host, cache, concurrency và storage.

Không suy rằng `docker run --cpus=1` của ứng dụng đã giới hạn CPU của toàn bộ Docker Engine hay mọi `docker build` tương lai.

### 12.2. JVM, Node.js, Python đọc resource limits ra sao?

- **Java/JVM** trên những bản hiện đại có thể nhận biết cgroup để đưa ra quyết định về heap và số CPU hiệu dụng. Nhưng cấu hình `-Xmx`, thread pools, native memory, metaspace và version/runtime vẫn ảnh hưởng.
- **Node.js** có event loop và worker threads; library/worker pool có thể dựa trên số CPU nhìn thấy hoặc thông tin khác. Không mặc định quota 0,5 sẽ làm mọi worker pool tự thu nhỏ.
- **Python** và nhiều thư viện tính toán có thể tạo thread/process theo cấu hình, số CPU hoặc API hệ điều hành. CPU quota không bảo đảm chúng tự chọn đúng số worker.

Ví dụ Java có `-Xmx400m` trong container `--memory=512m` không còn 112 MiB “được đảm bảo” cho mọi phần khác: JVM còn native memory, thread stacks, page cache và thư viện native. Luôn đo thực tế.

### 12.3. Container có hai network hoặc nhiều volume không làm RAM tăng

Network/volume liên quan đến kết nối và lưu trữ, không làm thay đổi phần cứng. Một named volume có thể được gắn vào container cần dữ liệu, nhưng giới hạn `--memory` vẫn áp dụng cho memory usage của tiến trình/cgroup theo quy tắc kernel; page cache và tmpfs có thể góp phần vào memory accounting.

Đặc biệt, **tmpfs** thường dùng memory-backed filesystem: lưu nhiều dữ liệu vào tmpfs có thể tăng áp lực memory của container/host. Tmpfs không phải “ổ RAM miễn phí ngoài memory limit”.

## 13. Chẩn đoán có hệ thống: giới hạn, usage hay host thật sự thiếu tài nguyên?

### 13.1. Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Container CPU chậm dù host còn CPU rảnh | CPU quota thấp, throttling, cpuset hạn chế hoặc workload block | `cpu.max`, `cpu.stat`, `docker stats`, latency, affinity |
| `nproc` hiển thị nhiều CPU hơn `--cpus` | CPU quota không nhất thiết giảm số processor nhìn thấy | So sánh `cpu.max`/inspect với `nproc`/`/proc/cpuinfo` |
| `free -m` báo RAM lớn dù `--memory=128m` | `/proc/meminfo` phản ánh host/VM | `memory.max`, `memory.current`, inspect |
| Container chết với 137 | OOM kill, SIGKILL hoặc nguyên nhân khác | `.State.OOMKilled`, events, logs, host kernel log nếu có quyền |
| Container OOM nhưng host còn RAM | Cgroup hard limit thấp hơn nhu cầu | `memory.events`, `memory.max`, peak usage, heap/native memory |
| Memory reservation không “giữ” đủ RAM | Reservation không phải preallocation/guarantee | Phân biệt soft policy với hard limit và node capacity |
| `--memory-swap` không như dự tính | Host không có swap, policy cgroup/kernel khác nhau | `docker info` warning, memory/swap settings, host swap |
| Không tạo được worker/thread | `pids.max`/ulimit hoặc process limit khác quá thấp | `pids.current`, `pids.max`, error logs |
| Disk đầy dù memory còn | Disk capacity, volume/log/build cache, không phải RAM limit | `docker system df -v`, host filesystem capacity |
| I/O bị chậm khi quota CPU không đầy | Storage contention, device I/O limit, page cache, network volume | I/O metrics, `io.stat`, host device metrics |
| Compose đổi `mem_limit` mà container vẫn limit cũ | Chưa recreate/áp dụng cấu hình, triển khai khác context | `docker compose config`, `inspect HostConfig`, cgroup |
| `docker stats` khác file cgroup | Cache accounting/sampling/driver khác | So sánh field nguồn và thời điểm đo |
| Docker Desktop báo RAM thấp hơn RAM laptop | Linux Engine chạy trong VM/WSL với capacity riêng | Cấu hình Desktop/WSL, `docker info`, host metrics |
| Resource limit không được áp dụng trong rootless | Controller không được delegate hoặc kernel/backend không hỗ trợ | `docker info` warnings, cgroup mode, quyền delegation |
| Nhiều container có tổng memory limits vượt RAM host | Limit là các trần riêng, không phải RAM được tạo thêm | Capacity planning, host pressure, memory events và OOM |

### 13.2. Quy trình điều tra đề xuất

1. **Xác định host/Engine:** `docker context show`, `docker info`; Docker Desktop/WSL và Linux host không nhất thiết có cùng capacity.
2. **Xác định container và chính sách:** `docker inspect` đọc `HostConfig.Memory`, `NanoCpus`, `PidsLimit`, các tham số liên quan.
3. **Xác minh bộ điều khiển thực tế:** cgroup v1/v2, `cpu.max`, `memory.max`, `pids.max` và cảnh báo kernel.
4. **Quan sát usage theo thời gian:** `docker stats`, CPU throttling, memory events, latency, throughput, CPU/host pressure.
5. **So sánh với nhu cầu ứng dụng:** heap/native memory, thread count, request bursts, cache, I/O và số worker.
6. **Phân biệt OOM cgroup với host OOM:** inspect `OOMKilled`, event counters, logs của Engine/kernel nếu có quyền.
7. **Đối chiếu cgroup cha và host capacity:** limits lồng nhau và contention có thể làm giảm năng lực thực tế.
8. **Chỉnh cấu hình có kiểm soát:** tăng/giảm limit hoặc hiệu chỉnh ứng dụng, dùng staging/canary và đo lại.
9. **Cập nhật Compose/orchestrator source:** tránh drift giữa lệnh `docker update` và cấu hình deployment.
10. **Ghi rõ lý do chọn limit:** target latency, peak memory, SLO, headroom, ngưỡng alert và phương án rollback.

### 13.3. Các lệnh quan sát ít rủi ro

~~~bash
docker context show
docker info --format 'cpus={{.NCPU}} memory={{.MemTotal}}'
docker ps -a
docker stats --no-stream
docker inspect CONTAINER_NAME \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}} oom={{.State.OOMKilled}}'
~~~

Thay `CONTAINER_NAME` bằng tên thực tế. Với `docker stats` trên nhiều container, tránh suy từ một snapshot duy nhất về peak usage; cần metrics theo thời gian.

Nếu máy đang dùng cgroup v2, người vận hành có thể xem thêm `memory.events` và `cpu.stat` của đúng cgroup; không đọc số liệu của cgroup cha rồi gán cho một container con.

## 14. An toàn vận hành, bảo mật và giới hạn của cgroup

Cgroup giúp hạn chế tác động của một workload sử dụng quá nhiều tài nguyên, nhưng **không phải ranh giới bảo mật hoàn chỉnh**.

- **Không dùng unlimited mặc định cho workload không đáng tin** nếu môi trường yêu cầu chống resource exhaustion; đánh giá CPU, memory, PIDs và I/O theo mức thực tế.
- **Giữ headroom cho host**: Docker daemon, kernel, logging, filesystem cache và dịch vụ giám sát vẫn cần CPU/RAM. Đặt tổng yêu cầu quá cao có thể gây host pressure.
- **Không coi giới hạn tài nguyên là QoS bảo đảm**: quota có thể giảm tối đa CPU time, nhưng không bảo đảm hiệu năng nếu host có contention hoặc I/O/network bị nghẽn.
- **Không hạ memory quá sát heap**: tính thêm native allocations, buffers, thread stacks, cache và độ lớn request.
- **Theo dõi memory OOM/throttling** thay vì chỉ tăng restart policy; restart loop có thể che lỗi cấu hình và gây gián đoạn.
- **Kiểm soát quyền Docker API:** quyền thay limit, tạo container, mount filesystem hoặc bật privileged có thể ảnh hưởng host; không cấp quá rộng chỉ để thử cgroup.
- **Không chỉnh trực tiếp file cgroup production bằng tay** nếu hệ thống được Docker/Compose/orchestrator quản lý; dùng API/cấu hình deployment để tránh xung đột/drift.
- **Đảm bảo bảo mật supply chain:** image từ Dockerfile/BuildKit phải được xác minh, dependency được quản lý và registry đáng tin; resource limit không phát hiện mã độc hoặc lỗ hổng trong image.
- **Chuẩn hóa giám sát cả v1/v2:** agent theo dõi phải đọc đúng file và semantics cgroup; không dùng dashboard chung một chỉ số mà thiếu nhãn cgroup version.
- **Không dùng phép thử stress/OOM phá hoại trên host chung:** bài lab mặc định chỉ chạy `sleep` và allocation nhỏ để quan sát cấu hình.

Trong triển khai Docker Compose, giới hạn CPU/RAM/PIDs là một lớp vận hành quan trọng, nhưng còn cần healthcheck, graceful shutdown, volume backup, firewall, auth/TLS, vulnerability scanning và rollback. **Không có một flag cgroup nào biến container thành một máy ảo độc lập về tài nguyên lẫn bảo mật.**

## 15. Bài tập tổng hợp và tự đánh giá

**Tình huống:** một nhóm có Docker Engine báo 8 CPU và 16 GiB RAM. Họ triển khai ba container API bằng Compose; mỗi container đặt `cpus: 2` và `mem_limit: 6g`. Trưởng nhóm kết luận “Docker đã tạo ra 6 CPU riêng và 18 GiB RAM cho ba container”. Một API nhận nhiều request bắt đầu chậm dù host CPU chỉ ở mức vừa phải, còn service khác OOM ở thời điểm vẫn thấy host còn RAM. Bạn cần đánh giá lại mô hình giới hạn và đề xuất kiểm chứng.

### 15.1. Các bước thực hành

| Bước | Minh chứng cần thu thập | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Vẽ sơ đồ host capacity → kernel → cgroup → processes | Cgroup thay đổi gì và **không thay đổi** gì ở phần cứng? |
| 2 | Tạo `cgroup-demo` với `--cpus=0.5 --memory=128m --pids-limit=64` | Limit có nghĩa container đã dùng hết CPU/RAM không? |
| 3 | Đọc `docker inspect` và `docker stats` | Configuration khác current usage như thế nào? |
| 4 | Nếu dùng cgroup v2, đọc `cpu.max`, `memory.max`, `pids.max` | Quy đổi quota/period và byte memory ra đơn vị người đọc được |
| 5 | Kiểm tra `/proc/meminfo` hoặc `nproc` bên trong container | Vì sao số nhìn thấy có thể khác hạn mức? |
| 6 | So sánh `--cpus`, `--cpu-shares`, `--cpuset-cpus` | Trần CPU time, ưu tiên tranh chấp và CPU affinity khác nhau thế nào? |
| 7 | Đọc memory usage, OOMKilled/events và logs khi có lỗi thật | Vì sao exit 137 không đủ để kết luận OOM? |
| 8 | Lập một Compose service với limit và reservation | Reservation có phải “đặt trước” RAM vật lý không? |
| 9 | Đề xuất metrics/alert cho CPU throttling và memory pressure | Vì sao chỉ nhìn host CPU% có thể bỏ sót quota throttling? |
| 10 | Chọn limit cho ứng dụng thật theo peak/SLO/headroom | Vì sao tổng memory limit lớn hơn RAM host không tạo thêm bộ nhớ? |

### 15.2. Câu hỏi tự kiểm tra nhanh

- **`--cpus=1` có làm host từ 16 CPU xuống 1 CPU không?** Không; nó giới hạn CPU time của cgroup/container, không thay đổi số CPU vật lý của host.
- **`--memory=512m` có cấp sẵn 512 MiB RAM cho container ngay khi tạo không?** Không; đó là một hard limit, sử dụng thực tế phụ thuộc tiến trình.
- **Hai container có thể có tổng giới hạn memory lớn hơn RAM host không?** Có thể khai báo như vậy, nhưng host không có thêm RAM; contention, reclaim/swap và OOM vẫn có thể xảy ra.
- **CPU weight và CPU quota có giống nhau không?** Không. Weight biểu diễn ưu tiên tương đối khi cạnh tranh, quota giới hạn tổng CPU time.
- **`--cpuset-cpus` có tạo CPU chuyên dụng không?** Không, nó chọn các CPU được phép chạy; các process khác vẫn có thể dùng CPU đó.
- **Container hiển thị `/proc/meminfo` lớn hơn limit có nghĩa Docker bỏ qua memory limit không?** Không. Procfs có thể phản ánh host/VM; xem cgroup/inspect để xác minh limit.
- **Cgroup v1 và v2 có cùng đường dẫn file điều khiển không?** Không. Cần xác định phiên bản/hierarchy.
- **Exit 137 có chắc chắn do OOM không?** Không. Kiểm tra `OOMKilled`, events và nguyên nhân gửi SIGKILL.
- **Giới hạn PIDs có tính cả thread không?** Linux PID controller quản lý task; nhiều thread cũng có thể tiêu thụ hạn mức.
- **Memory limit và dung lượng ổ đĩa có phải một không?** Không. Disk capacity/quota là vấn đề storage riêng.
- **Đặt `mem_reservation: 64m` có bảo đảm host giữ sẵn 64 MiB cho container không?** Không; đây là chính sách soft/reservation, không phải vùng RAM vật lý được khóa.
- **Docker Compose thay `mem_limit` rồi restart container cũ là đủ chưa?** Không được mặc định. Phải áp dụng cấu hình deployment và xác minh HostConfig/cgroup thực tế.

**Kết luận:** **Cgroup là cơ chế Linux kernel kiểm soát và tính toán mức tiêu thụ tài nguyên của nhóm tiến trình; nó không tăng, giảm hay chia vật lý CPU/RAM thành phần cứng riêng cho từng container.** Khi tách bạch capacity của Docker Engine host, giới hạn trong cgroup và usage theo thời gian, bạn có thể đặt Docker/Compose resource limits đúng, hiểu CPU throttling/OOM, theo dõi workload và bảo vệ hệ thống khỏi resource exhaustion mà không nhầm với năng lực phần cứng thực tế.
