# Giới hạn CPU theo thời gian và theo tập CPU được phép dùng

Một container có thể chạy được trên nhiều lõi CPU của máy chủ, nhưng điều đó không có nghĩa ứng dụng luôn được cấp trọn toàn bộ công suất CPU của các lõi ấy. Khi triển khai Docker, người vận hành thường cần giải quyết **hai yêu cầu khác nhau**:

1. **Giới hạn lượng thời gian CPU được tiêu thụ:** ví dụ cho phép container dùng tương đương trung bình `0.5` hoặc `1.5` CPU logic trong các chu kỳ lập lịch.
2. **Giới hạn tập CPU logic được phép thực thi:** ví dụ chỉ cho phép tiến trình của container chạy trên CPU `0` và `1`, không được chuyển sang CPU `2`, `3`.

Docker cung cấp lần lượt các tùy chọn quen thuộc **`--cpus`**, **`--cpu-period`/`--cpu-quota`** và **`--cpuset-cpus`**. Chúng không tương đương: một cơ chế giới hạn **ngân sách thời gian xử lý**, cơ chế kia giới hạn **vị trí mà scheduler được đặt tác vụ**. Có thể kết hợp cả hai khi cần.

Bài thuộc chương **Giới hạn tài nguyên** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nắm vững các cơ chế này giúp kiểm soát tài nguyên của container, thiết kế Compose, đọc chỉ số Docker Engine/cgroups, phát hiện CPU throttling, điều chỉnh ứng dụng nhiều luồng và tránh cấu hình gây nghẽn hệ thống khi triển khai/vận hành.

## 1. CPU logic, thời gian CPU và tính song song

Trước tiên cần phân biệt ba đại lượng:

- **CPU logic (logical CPU):** đơn vị xử lý mà hệ điều hành nhìn thấy và có thể lên lịch tác vụ; không nhất thiết là một lõi vật lý riêng biệt vì có thể có SMT/Hyper-Threading.
- **CPU time:** tổng thời gian CPU thực sự được dùng để thực thi các thread/task, cộng dồn trên nhiều CPU logic.
- **Elapsed/wall-clock time:** thời gian thực tế từ khi một tác vụ bắt đầu đến khi kết thúc, kể cả thời gian chờ CPU, I/O, lock, network hoặc sleep.

Giả sử chương trình có bốn thread đều đang thực sự chạy trên bốn CPU logic trong một khoảng **25 ms wall-clock**. Tổng CPU time của chương trình trong khoảng ấy có thể gần **100 ms**. Bốn thread chạy song song giúp tiêu thụ ngân sách CPU time nhanh hơn so với một thread.

~~~mermaid
flowchart LR
    C["Container có nhiều threads"] --> Q["CPU bandwidth quota<br/>bao nhiêu CPU time / period?"]
    C --> A["CPU affinity/cpuset<br/>được chạy trên CPU logic nào?"]
    Q --> S["Linux scheduler + cgroups"]
    A --> S
    S --> P["Các CPU logic thực tế<br/>vẫn chia sẻ với workload khác"]
~~~

Một container không sở hữu một CPU vật lý riêng chỉ vì đã đặt `--cpuset-cpus` hay `--cpus`. Host và các container khác có thể tiếp tục tranh chấp cùng CPU logic, tùy cấu hình và cách scheduler cấp tài nguyên.

### 1.1. “1 CPU” thường là đơn vị năng lực tương đương

Trong ngữ cảnh Docker CPU quota, `--cpus=1` thường được hiểu là **ngân sách thực thi tương đương một CPU logic** theo thời gian, không phải “ghim container vào đúng một CPU”.

Với máy có tám CPU logic:

- `--cpus=1`: các thread có thể được scheduler đặt lên nhiều CPU logic theo thời gian, nhưng tổng CPU time bị giới hạn theo quota; một workload nhiều thread có thể chạy song song trong thời gian ngắn rồi bị throttle.
- `--cpuset-cpus="0"`: các thread chỉ được chạy trên CPU logic số 0; không tự áp một quota kiểu 50% hoặc 100% riêng ngoài năng lực và mức tranh chấp của CPU đó.
- `--cpus=1 --cpuset-cpus="0-1"`: cho phép chạy trên hai CPU logic, nhưng tổng CPU time vẫn chịu ngân sách tương đương một CPU.

Đừng nhầm số CPU logic được phép dùng với **mức tài nguyên CPU được bảo đảm**.

## 2. Ba nhóm điều khiển CPU quan trọng trong Docker

| Nhóm | Docker CLI | Cơ chế Linux điển hình | Trả lời câu hỏi |
| --- | --- | --- | --- |
| **Quota / bandwidth** | `--cpus`, `--cpu-period`, `--cpu-quota` | Cgroup CPU bandwidth controller; CFS bandwidth trên hệ hỗ trợ | Container được dùng **bao nhiêu CPU time** trong mỗi khoảng lập lịch? |
| **CPU set / affinity** | `--cpuset-cpus` | Cpuset controller và ràng buộc scheduler | Các task trong container **được chạy ở CPU logic nào**? |
| **Trọng số tương đối** | `--cpu-shares` | Cgroup v1 shares hoặc cgroup v2 weight tương ứng | Khi cùng tranh chấp CPU, container **được ưu tiên tương đối thế nào**? |

Ngoài ra có các cơ chế real-time scheduling, CPU burst và giới hạn của orchestrator/kernel nhưng không nên coi đó là cú pháp thay thế trực tiếp cho ba nhóm trên. Bài tập trung Linux containers sử dụng Docker Engine và mô hình cgroups phổ biến.

### 2.1. Mức độ tác động khác nhau

| Cấu hình | Giới hạn CPU time? | Giới hạn CPU logic được chọn? | Bảo đảm có tài nguyên riêng? |
| --- | --- | --- | --- |
| Không đặt CPU flag | Không đặt giới hạn riêng bằng các flag này | Theo tập CPU mà host/parent cgroup cho phép | Không |
| `--cpus=0.5` | Có, ngân sách xấp xỉ nửa CPU logic | Không trực tiếp | Không |
| `--cpu-period=100000 --cpu-quota=50000` | Có, tương đương 0.5 CPU | Không trực tiếp | Không |
| `--cpuset-cpus="0-1"` | Không đặt quota CPU time riêng | Có: CPU 0 và 1 nếu khả dụng | Không |
| `--cpu-shares=512` | Không đặt hard cap | Không trực tiếp | Không; chỉ trọng số khi tranh chấp |
| `--cpus=1 --cpuset-cpus="0-1"` | Có, xấp xỉ 1 CPU | Có: tập CPU 0–1 | Không |

**Không có hàng nào trong bảng chứng minh CPU isolation tuyệt đối**. Để có độ trễ ổn định hoặc phân vùng CPU chuyên dụng cần xét thêm các workload cùng host, cpuset của nhóm cha, topology/NUMA, scheduler và chính sách quản trị host.

## 3. Giới hạn theo thời gian: --cpus

Đây là giao diện dễ dùng nhất khi không cần tự tính chu kỳ:

~~~bash
# Ngân sách CPU time tương đương 0.5 CPU logic
docker run --rm --cpus=0.5 alpine:3.21 true

# Ngân sách tương đương 1.5 CPU logic
docker run --rm --cpus=1.5 alpine:3.21 true
~~~

Các lệnh chạy `true` rồi thoát ngay, nên **không đo được hiệu năng**; chúng minh họa cách truyền cấu hình giới hạn. Để quan sát tác động cần một ứng dụng thực sự tiêu thụ CPU và đọc metrics.

### 3.1. --cpus là quota, không phải pinning

Giả sử hệ thống có bốn CPU logic. Khi đặt:

~~~bash
docker run --cpus=1 --name myapp IMAGE ...
~~~

Docker yêu cầu hệ thống giới hạn tổng thời gian CPU của workload gần mức tương đương một CPU logic. Nếu ứng dụng có nhiều runnable threads, scheduler vẫn có thể phân phối chúng lên nhiều CPU logic **trong cùng một chu kỳ quota**.

Vì thế:

- `--cpus=1` **không tương đương** `--cpuset-cpus="0"`.
- `--cpus=1` không bảo đảm app luôn được cấp đủ một CPU time nếu host bận, có giới hạn cgroup cha hoặc workload thường xuyên chờ I/O.
- `--cpus=1` không biến chương trình một luồng thành chương trình chạy song song.
- `--cpus=0.5` cũng không có nghĩa Linux tự làm CPU logic chạy ở nửa xung nhịp.

### 3.2. Vì sao có thể thấy CPU usage vượt 100%?

Trong giao diện `docker stats`, CPU% thường được diễn giải theo tỷ lệ sử dụng của các CPU logic, nên workload sử dụng nhiều CPU song song có thể báo **hơn 100%**. Thông thường, xấp xỉ `100%` là một CPU logic đang bận trong khoảng đo, nhưng chi tiết tính toán và hiển thị phụ thuộc Docker Engine, cgroup, nền tảng và thời điểm lấy mẫu.

Đừng lấy một mẫu `docker stats` duy nhất để kết luận quota sai. Cần quan sát đủ khoảng thời gian, biết workload có bao nhiêu luồng, đọc `cpu.stat`/throttling nếu có và xác minh cgroup giới hạn thật.

## 4. Cơ chế chi tiết: --cpu-period và --cpu-quota

Docker cũng cung cấp cặp tùy chọn cấp thấp hơn:

~~~bash
docker run --rm \
  --cpu-period=100000 \
  --cpu-quota=50000 \
  alpine:3.21 true
~~~

Trong ngữ cảnh CPU bandwidth controller:

- `--cpu-period`: độ dài một chu kỳ phân bổ quota, đo bằng **microsecond**.
- `--cpu-quota`: lượng **CPU time** được phép sử dụng trong mỗi chu kỳ, cũng theo microsecond.
- Tỷ lệ **quota / period** cho ra mức năng lực tương đương bao nhiêu CPU logic.

Công thức:

\[
\text{CPU equivalents}=\frac{\text{quota (µs CPU time)}}{\text{period (µs wall-clock)}}
\]

Ví dụ với period là `100000 µs` (100 ms):

| `cpu-period` | `cpu-quota` | Ngân sách tương đương |
| --- | --- | --- |
| `100000` | `25000` | 0.25 CPU |
| `100000` | `50000` | 0.5 CPU |
| `100000` | `100000` | 1 CPU |
| `100000` | `150000` | 1.5 CPU |
| `100000` | `200000` | 2 CPU |

**Đây là ngân sách CPU time tổng cộng**, không phải một lát thời gian thực duy nhất mà container được chạy tuần tự trên một CPU. Hai thread chạy song song trên hai CPU logic sẽ sử dụng quota nhanh hơn một thread.

### 4.1. Ví dụ tiêu thụ quota và bị throttling

Giả sử container có `cpu-period=100000` và `cpu-quota=100000`, đồng thời được phép chạy trên ít nhất bốn CPU logic. Bốn thread CPU-bound có thể sử dụng tổng gần `100000 µs CPU time` chỉ trong khoảng `25000 µs wall-clock` nếu chúng chạy gần như đồng thời.

Sau khi ngân sách cgroup bị dùng hết, các task tương ứng có thể **bị throttled** cho đến khi quota được bổ sung ở chu kỳ tiếp theo. Số liệu 25 ms chỉ minh họa phép tính lý tưởng; scheduler thực tế còn có overhead, nhiều nhóm cgroup, phân phối quota và giới hạn tài nguyên khác.

~~~text
Period: 100 ms
Quota:  100 ms CPU time cộng dồn

4 threads × ~25 ms chạy song song
          ≈ 100 ms CPU time
          ↓
Hết quota → chờ được bổ sung ngân sách
~~~

Vì vậy quota có thể gây **độ trễ tăng vọt theo từng đợt** ở ứng dụng nhiều thread, ngay cả khi CPU% trung bình trông không quá lớn.

### 4.2. --cpus so với cpu-period/cpu-quota

Thông thường:

~~~bash
docker run --cpus=0.5 IMAGE
~~~

diễn đạt cùng mục tiêu ngân sách CPU như:

~~~bash
docker run --cpu-period=100000 --cpu-quota=50000 IMAGE
~~~

Hai khối chỉ là **mẫu cú pháp**, `IMAGE` phải được thay bằng image thực tế. Không cần truyền cả `--cpus` lẫn `--cpu-period/--cpu-quota` để biểu diễn cùng một giới hạn; một số phiên bản CLI không cho phối hợp những tùy chọn tương đương hoặc có quy tắc ưu tiên riêng. Để giảm mơ hồ, hãy **chọn một cách** và kiểm tra cấu hình cgroup thực tế sau khi tạo container.

Với hệ thống ứng dụng thông thường, ưu tiên `--cpus` vì dễ đọc. Chỉ tinh chỉnh period/quota khi có mục tiêu đo đạc rõ ràng và đã hiểu tác động tới latency/throttling.

### 4.3. Thời lượng period không phải SLA độ trễ

Dù period là `100ms`, không có nghĩa ứng dụng luôn được chạy một lần mỗi 100ms, luôn nhận phản hồi trong 100ms hoặc được bảo đảm 100ms CPU time khi host quá tải. Cgroup CPU bandwidth là **cơ chế giới hạn tối đa**, không phải trình đặt lịch real-time và không thay thế capacity planning.

Thay đổi chu kỳ có thể ảnh hưởng cách quota hết nhanh và độ trễ, nhưng cần đo workload thực tế, không chọn period quá nhỏ chỉ vì nghĩ “tần suất cao hơn sẽ nhanh hơn”.

## 5. Giới hạn tập CPU logic: --cpuset-cpus

Tùy chọn `--cpuset-cpus` cho phép chỉ định danh sách hoặc khoảng CPU logic mà container được phép thực thi:

~~~bash
# Chỉ CPU logic 0
docker run --rm --cpuset-cpus="0" alpine:3.21 true

# CPU logic 0 và 1
docker run --rm --cpuset-cpus="0,1" alpine:3.21 true

# CPU logic 0 tới 3
docker run --rm --cpuset-cpus="0-3" alpine:3.21 true
~~~

Các giá trị `0`, `1`, `2`, ... là **ID CPU logic theo Linux kernel/daemon host**, không phải “CPU vật lý số 0” hay thứ tự CPU theo ý muốn của người dùng.

**Không chạy nguyên ví dụ cpuset nếu host/VM không có những CPU đó hoặc parent cgroup không cho phép.** Trên Docker Desktop, rootless Docker, VM nhỏ hoặc CI bị ràng buộc, tập CPU khả dụng có thể hẹp hoặc khác dự kiến. Hãy kiểm tra trước.

### 5.1. Cpuset giới hạn vị trí, không đặt quota riêng

Nếu bạn đặt:

~~~bash
docker run --cpuset-cpus="0-1" IMAGE ...
~~~

các runnable threads được giới hạn vào CPU logic 0 và 1 (nếu có và được cho phép). Khi hai CPU này nhàn rỗi, ứng dụng nhiều luồng có thể sử dụng gần hai CPU logic ở mức năng lực khả dụng. Nếu host có nhiều workload khác chạy trên CPU 0 và 1, ứng dụng vẫn phải **tranh chấp** với chúng.

Điều quan trọng:

- Cpuset **không dành riêng** CPU 0 và 1 cho container.
- Cpuset **không bảo đảm** container nhận 100% CPU time trên hai CPU đó.
- Cpuset có thể giảm lợi ích load balancing nếu nhóm CPU được chọn đang bận trong khi CPU khác rảnh.
- Cpuset có thể hữu ích cho locality, giảm migration và kiểm soát topology khi đã hiểu kiến trúc host.

### 5.2. Logical CPUs, SMT và NUMA

CPU `0` và `1` có thể là hai logical threads của cùng một physical core trên một số máy, hoặc nằm ở hai cores khác nhau trên máy khác. Không nên giả định `0-1` luôn tương đương hai lõi vật lý độc lập.

Trên hệ NUMA, CPU được phép chạy và vùng memory được ưu tiên có thể ảnh hưởng latency. Docker còn có cấu hình `--cpuset-mems` khi host/kernel hỗ trợ để giới hạn memory nodes; đây là cơ chế riêng, không phải cách cấp thêm CPU time.

Việc chọn cpuset hợp lý có thể cần kiến thức topology, scheduler, SMT, memory locality và workload của các tenant khác. **Không pin CPU theo số cố định từ laptop sang production** nếu topology/CPU IDs khác nhau.

### 5.3. Cpuset ở container có thể hẹp hơn cấu hình yêu cầu

Docker runtime thường bị ràng buộc bởi **tập CPU hiệu lực của parent cgroup/host**. Nếu nhóm cha chỉ cho CPU `2-3`, việc yêu cầu CPU `0-1` có thể lỗi do mask không hợp lệ hoặc dẫn tới cấu hình hiệu lực không như mong đợi, tùy kernel/runtime.

Trong cgroup v2, `cpuset.cpus` có thể là **chuỗi rỗng khi kế thừa**, trong khi `cpuset.cpus.effective` cho biết tập CPU thực tế có hiệu lực. Phân biệt này rất quan trọng khi chẩn đoán.

## 6. Kết hợp CPU quota và cpuset

Có thể dùng cả hai:

~~~bash
docker run --rm \
  --cpus=0.75 \
  --cpuset-cpus="0-1" \
  alpine:3.21 true
~~~

Ý nghĩa:

- Các task chỉ được lên lịch trên CPU logic 0 và 1, nếu cả hai nằm trong tập được phép của daemon/parent.
- Tổng CPU time chịu ngân sách tương đương khoảng **0.75 CPU logic** trong các chu kỳ quota.
- Ở thời điểm thích hợp, nhiều thread có thể cùng chạy trên cả hai CPU, nhưng tổng ngân sách được tiêu thụ nhanh hơn.
- Không có lời hứa rằng container chắc chắn đạt 75% của một CPU, vì còn contention, I/O wait và giới hạn cao hơn.

### 6.1. Các trường hợp cấu hình dễ nhầm

| Cấu hình | Vị trí được chạy | Giới hạn lượng CPU time thực tế |
| --- | --- | --- |
| `--cpus=0.5` | Không pin bởi flag này | Tương đương 0.5 CPU nếu có việc để làm và đủ tài nguyên |
| `--cpuset-cpus=0` | Chỉ CPU 0 | Không có quota CPU time riêng; về khả năng thực thi song song bị giới hạn bởi một logical CPU |
| `--cpus=2 --cpuset-cpus=0` | Chỉ CPU 0 | Quota 2 CPU gần như không thể dùng hết nếu chỉ một CPU logic khả dụng |
| `--cpus=1 --cpuset-cpus=0-3` | CPU 0,1,2,3 | Ngân sách tổng tương đương 1 CPU |
| `--cpus=3 --cpuset-cpus=0-1` | CPU 0,1 | Hiệu suất tối đa vẫn bị chặn bởi hai CPU logic khả dụng và contention |
| `--cpu-shares=512 --cpuset-cpus=0-1` | CPU 0,1 | Không có hard quota; shares chỉ điều chỉnh ưu tiên tương đối khi tranh chấp |

Bảng không phải dự đoán chính xác CPU% trên từng host. CPU frequency, SMT, nhiệt độ, scheduler, NUMA và workload khác khiến hiệu năng thực khác nhau.

### 6.2. Khi nào nên kết hợp?

Ví dụ một dịch vụ xử lý tác vụ được phép dùng khoảng một CPU time nhưng muốn hạn chế migration tới các CPU chuyên chạy workload latency-sensitive khác:

~~~bash
docker run \
  --cpus=1 \
  --cpuset-cpus="2-3" \
  IMAGE ...
~~~

Các ID `2-3` là placeholder cần kiểm tra topology host trước. Một phương án khác là chỉ áp `--cpus` và để Linux scheduler cân bằng trên toàn tập CPU có sẵn; đối với nhiều dịch vụ web thông thường, **không pinning** có thể vận hành đơn giản và hiệu quả hơn.

Đừng chọn cpuset chỉ vì nghe như “tối ưu tốc độ”: sai affinity có thể làm giảm throughput, tăng latency hoặc tạo điểm nóng CPU.

## 7. CPU shares/weights: ưu tiên tương đối không phải giới hạn cứng

Docker hỗ trợ `--cpu-shares` để điều chỉnh **trọng số tương đối** giữa những workload cùng tranh chấp CPU. Ví dụ:

~~~bash
docker run -d --name high-priority \
  --cpu-shares=1024 alpine:3.21 sleep 3600

docker run -d --name low-priority \
  --cpu-shares=512 alpine:3.21 sleep 3600
~~~

Hai container ở trạng thái `sleep` không thực sự cạnh tranh CPU; ví dụ chỉ thể hiện cấu hình. Khi có các workloads CPU-bound trong những cgroups liên quan và cùng cạnh tranh tài nguyên, container có shares `1024` có thể được phân bổ **tỷ trọng CPU lớn hơn** so với container `512`, theo semantics của bộ điều khiển CPU đang dùng.

Điều này **không có nghĩa** container `1024` luôn nhận chính xác hai lần CPU time:

- Nếu container kia nhàn rỗi, container còn lại có thể sử dụng nhiều CPU hơn.
- Phân phối phụ thuộc cây cgroup, khả năng chạy đồng thời, cpuset, giới hạn quota và workload.
- Cgroup v2 dùng khái niệm **weight** với thang giá trị khác cgroup v1; Docker/runtime ánh xạ `cpu-shares` theo cơ chế của nó.
- Nếu bị `--cpus` hard-cap, shares cao không loại bỏ quota đó.

Đừng nhầm `cpu-shares=512` với `--cpus=0.5`; chúng **không cùng đơn vị**.

Dọn hai container minh họa khi không cần:

~~~bash
docker rm -f high-priority low-priority
~~~

Chỉ dọn những container do chính thí nghiệm tạo, sau khi kiểm tra tên không trùng với workload khác.

## 8. Cgroups lưu cấu hình CPU thế nào?

Docker dựa vào Linux cgroups (qua container runtime và host kernel) để áp các giới hạn. Trên những hệ khác nhau có thể gặp **cgroup v1** hoặc **cgroup v2**. Đường dẫn và nội dung file quan sát khác nhau.

### 8.1. Cgroup v2: cpu.max

Trong một container Linux sử dụng cgroup v2 có mount cgroup phù hợp:

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Ví dụ:

~~~text
50000 100000
~~~

Hai số được hiểu là:

~~~text
MAX_CPU_TIME_PER_PERIOD  PERIOD_IN_MICROSECONDS
       50000                     100000
~~~

Khi đó quota tương đương `0.5` CPU logic. Với cấu hình không có CPU bandwidth cap ở cgroup được quan sát, có thể thấy:

~~~text
max 100000
~~~

`max` nghĩa là **không có quota riêng tại cgroup này**; không chứng minh parent cgroup hoặc host không áp thêm giới hạn. Cần xem cgroup hierarchy và CPU thực tế được phép.

### 8.2. Cgroup v2: cpuset.cpus và cpuset.cpus.effective

~~~bash
cat /sys/fs/cgroup/cpuset.cpus
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Ví dụ:

~~~text
0-1
0-1
~~~

Hoặc `cpuset.cpus` có thể trống do **kế thừa** trong khi `cpuset.cpus.effective` vẫn hiện tập CPU logic hợp lệ.

Các file này phản ánh cấu hình/giới hạn ở cgroup đang xem; kết quả còn phụ thuộc runtime, parent cpuset và CPU online/offline.

### 8.3. Cgroup v2: cpu.stat và throttling

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Dạng minh họa:

~~~text
usage_usec 1352400
user_usec 920000
system_usec 432400
nr_periods 80
nr_throttled 23
throttled_usec 620000
~~~

Ý nghĩa chính:

| Trường | Ý nghĩa |
| --- | --- |
| `usage_usec` | Tổng CPU time được ghi nhận, theo microsecond |
| `user_usec`, `system_usec` | Phần CPU time user-mode và kernel-mode |
| `nr_periods` | Số chu kỳ quota được thống kê trong ngữ cảnh controller |
| `nr_throttled` | Số lần/chu kỳ bị giới hạn vì hết quota |
| `throttled_usec` | Tổng thời gian được ghi nhận là bị throttled theo semantics kernel/controller |

Các trường và ý nghĩa chi tiết có thể phụ thuộc phiên bản kernel và có thể không xuất hiện trong mọi hệ. **Một số lần throttling khác 0 không tự chứng minh hệ thống đang có vấn đề nghiêm trọng**; cần xem tốc độ tăng theo thời gian, request latency, throughput và mức contention.

Nếu xem được `cpu.pressure` (Pressure Stall Information/PSI) trên Linux hỗ trợ, chỉ số này có thể bổ sung thông tin về thời gian chờ CPU. Nhưng nó không phải phép thay thế trực tiếp cho quota hay `nr_throttled`.

### 8.4. Cgroup v1: tên file khác

Trên hệ cgroup v1, các tên phổ biến gồm:

~~~text
cpu.cfs_period_us
cpu.cfs_quota_us
cpu.stat
cpuset.cpus
cpu.shares
~~~

Ví dụ đường dẫn trong container **khi đúng mount layout**:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.stat
cat /sys/fs/cgroup/cpuset/cpuset.cpus
~~~

Các đường dẫn có thể khác do cgroup namespace, mount layout, rootless Docker hoặc hệ điều hành. Ở cgroup v1, giá trị quota `-1` thường có nghĩa không giới hạn quota tại cgroup đó.

**Không ghi trực tiếp vào các file cgroup của host để “sửa Docker”** khi chưa có quyền và hiểu hệ quả. Ưu tiên thay cấu hình `docker run`, `docker update` hoặc Compose rồi kiểm tra trạng thái được runtime thực sự áp dụng.

## 9. Thực hành: tạo container có quota và cpuset, đọc bằng chứng

Bài thực hành dùng Linux Docker Engine và image `alpine:3.21`. Không cần Dockerfile mới hay cổng mạng. Chỉ chạy trên máy phát triển/lab có quyền dùng Docker, **không trên host production/CI chung đang chịu tải cao**.

Mục tiêu: đọc cấu hình CPU từ Docker Engine, thử workload CPU-bound ngắn có giới hạn thời gian, quan sát CPU%, nhận biết throttle nếu có.

### 9.1. Preflight: kiểm tra CPU hợp lệ và tránh trùng tên

~~~bash
docker version
docker info --format 'CgroupDriver={{.CgroupDriver}} CgroupVersion={{.CgroupVersion}}'
docker context show
docker ps -a --filter name=cpu-lab-004
~~~

`docker info` hiển thị phiên bản cgroup theo khả năng Docker Engine. Nếu tên `cpu-lab-004` đang được dùng bởi workload khác, **đổi tên thực hành**; không xóa tài nguyên của người khác.

Để biết CPU logic trong Linux host hoặc container có công cụ tương ứng, có thể tham khảo:

~~~bash
# Chạy trong Linux host hoặc môi trường được phép:
nproc
~~~

**Giới hạn:** `nproc` thường phản ánh số CPU khả dụng với tiến trình hiện tại, không nhất thiết liệt kê đúng **ID** CPU logic cho Docker daemon. Nếu host áp cpuset parent, IDs có thể không bắt đầu từ 0. Với môi trường không biết CPU 0 có hợp lệ hay không, **bỏ `--cpuset-cpus` ở bước đầu** hoặc nhờ người quản trị xác nhận allowed CPU IDs trước khi pinning.

### 9.2. Tạo container để quan sát cấu hình, chưa gây tải

Nếu CPU logic 0 hợp lệ cho daemon:

~~~bash
docker run -d \
  --name cpu-lab-004 \
  --cpus=0.5 \
  --cpuset-cpus="0" \
  alpine:3.21 \
  sleep 3600
~~~

Ở bước này:

- `--cpus=0.5`: hard quota theo thời gian.
- `--cpuset-cpus="0"`: chỉ cho scheduler dùng CPU logic 0.
- `sleep 3600`: không tạo workload CPU-bound liên tục; đủ thời gian inspect.
- Cả hai flag chỉ tạo **container CPU-limited**, không yêu cầu quyền `--privileged`.

Nếu cpuset 0 không hợp lệ trên host, **không liên tục thử các ID ngẫu nhiên**; kiểm tra host/parent cpuset trước hoặc chạy phiên bản chỉ có quota:

~~~bash
docker run -d \
  --name cpu-lab-004 \
  --cpus=0.5 \
  alpine:3.21 \
  sleep 3600
~~~

Hai lệnh là **hai phương án thay thế**; chỉ chạy một trong hai sau khi xác định tên chưa được sử dụng.

### 9.3. Xem cấu hình mà Docker Engine lưu

~~~bash
docker inspect cpu-lab-004 \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'

docker inspect cpu-lab-004 \
  --format 'CpuPeriod={{.HostConfig.CpuPeriod}} CpuQuota={{.HostConfig.CpuQuota}} CpuShares={{.HostConfig.CpuShares}}'
~~~

Khi dùng `--cpus=0.5`, trường `.HostConfig.NanoCpus` thường biểu diễn giá trị bằng nano-CPU, tức khoảng `500000000`. Tùy chọn nào được dùng có thể ảnh hưởng trường nào được Docker Engine lưu/hiển thị; **không bắt buộc cả NanoCpus lẫn CpuQuota đều hiện giá trị đã quy đổi**.

Phân biệt **cấu hình runtime đã yêu cầu** (Docker inspect) với **giới hạn hiệu lực mà kernel áp** (cgroup files) và **lượng CPU time thực tế đã tiêu thụ** (metrics).

### 9.4. Đọc cgroup trong container

Trên hệ có cgroup v2:

~~~bash
docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'

docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpuset.cpus.effective'
~~~

Lệnh cgroup v2 có thể không dùng được trên host cgroup v1 hoặc khi cgroup filesystem không được mount theo layout này; khi đó dùng các file tương ứng trong mục 8. Nếu `cpuset.cpus.effective` không có, đừng suy ra CPU quota không được áp: cpuset và CPU bandwidth là hai controller riêng.

Kết quả kỳ vọng với `--cpus=0.5` trên v2 thường có `cpu.max` tương tự:

~~~text
50000 100000
~~~

Nhưng period có thể khác nếu có cấu hình bổ sung; dùng **tỷ lệ quota/period** để tính đúng.

### 9.5. Chạy workload ngắn để thấy khác biệt

Dùng một vòng lặp shell CPU-bound trong thời gian giới hạn. Ví dụ BusyBox `timeout` trong Alpine:

~~~bash
docker exec -d cpu-lab-004 \
  sh -c 'timeout 15 sh -c "while :; do :; done"'
~~~

Lệnh tạo một process CPU-bound ngắn trong container. `timeout 15` giới hạn chạy khoảng 15 giây; không dùng `while :` không giới hạn trong production vì có thể chiếm CPU liên tục.

Ngay trong lúc vòng lặp đang chạy, lấy một vài mẫu:

~~~bash
docker stats --no-stream cpu-lab-004

docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpu.stat'
~~~

Sau khi workload hoàn thành, có thể đọc `cpu.stat` thêm lần nữa để xem `nr_throttled` hoặc `throttled_usec` tăng không trên hệ có hỗ trợ. **Đây là bài học quan sát, không phải benchmark chính thức.** Thời gian đo, background host load và hiệu quả của BusyBox shell loop có thể tạo số liệu khác nhau.

Nếu không có BusyBox `timeout` trên image bạn dùng, không chạy vòng lặp vô hạn; thay bằng một workload hữu hạn và được giám sát, hoặc bỏ phép thử tải.

### 9.6. Phân biệt quota với affinity qua một phép so sánh

Dưới cùng cấu hình quota `0.5 CPU`, chạy thử không pin CPU (bằng container thí nghiệm khác, tên khác) và so metrics. Khi workload chỉ có **một runnable thread** và host không quá bận, hiệu năng có thể tương đối gần nhau. Nhưng khi CPU 0 bị tranh chấp, việc pin `0` có thể làm container chậm hơn trong khi CPU khác rảnh.

Với workload nhiều threads, quota có thể bị tiêu thụ nhanh và gây throttling theo chu kỳ; cpuset giới hạn số CPU có thể chạy đồng thời. **Không tự kết luận cpuset cải thiện hiệu năng nếu chưa đo trên đúng host/topology**.

### 9.7. Dọn tài nguyên thực hành

~~~bash
docker rm -f cpu-lab-004
~~~

Lệnh chỉ xóa container của bài thực hành. Không chạy `docker system prune`, không sửa system-wide cgroup/scheduler settings và không tạo tải kéo dài trên shared hosts.

## 10. Docker Compose: giới hạn theo thời gian và theo tập CPU

Ví dụ service `worker` trong `compose.yaml`:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    cpus: 0.75
    cpuset: "0-1"
    mem_limit: 256m
~~~

Giải thích:

- `cpus: 0.75`: giới hạn ngân sách CPU time tương đương 0.75 CPU logic.
- `cpuset: "0-1"`: giới hạn scheduler vào CPU IDs 0 và 1, **chỉ khi host cho phép**.
- `mem_limit: 256m`: giới hạn memory riêng, minh họa rằng CPU limit không thay thế memory limit.
- Command `sleep` giữ service chạy để kiểm tra; không phải workload production.

Nếu host chỉ có một logical CPU hoặc CPU IDs khác, phải **điều chỉnh/bỏ `cpuset`** trước khi chạy; không triển khai nguyên file cho mọi môi trường.

Kiểm tra:

~~~bash
docker compose config
docker compose up -d worker
docker compose ps

docker inspect "$(docker compose ps -q worker)" \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'
~~~

Cú pháp shell `$(...)` trên dành cho Bash/Linux/macOS/WSL; trên Windows PowerShell có thể tách thành hai lệnh lấy ID rồi inspect. `docker compose config` xác minh YAML sau nội suy; **inspect container mới chứng minh cấu hình đã được tạo thật**.

Khi hoàn tất:

~~~bash
docker compose down
~~~

Chỉ chạy trong đúng project thí nghiệm. Không thêm `--volumes` chỉ để dọn container nếu project có dữ liệu cần giữ.

### 10.1. Deploy resources và service-level settings

Compose cũng có cấu trúc `deploy.resources.limits.cpus` được mô tả trong Compose Deploy Specification:

~~~yaml
services:
  worker:
    image: alpine:3.21
    deploy:
      resources:
        limits:
          cpus: "0.75"
~~~

Khả năng áp dụng các trường `deploy` phụ thuộc **phiên bản Compose, implementation và cách triển khai**. Với một Docker Compose cục bộ, phải kiểm tra `docker compose config`, container inspect và cgroup runtime; không giả định mọi trường deploy cũ/Swarm đều được áp dụng như nhau ở mọi backend.

Tránh đặt **hai giới hạn CPU mâu thuẫn** ở service-level và deploy-level. Nếu sử dụng cả hai dạng do yêu cầu công cụ, cần đảm bảo chúng nhất quán theo Compose spec và kiểm tra trạng thái thực.

### 10.2. CPU shares trong Compose

Có thể sử dụng `cpu_shares` nếu implementation hỗ trợ:

~~~yaml
services:
  batch:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cpu_shares: 512
~~~

Cần nhớ đây là **trọng số tương đối khi tranh chấp**, không phải hạn mức 0.5 CPU. Dùng `cpus` khi muốn cap CPU time; dùng `cpuset` khi muốn hạn chế vị trí chạy; dùng `cpu_shares` khi muốn điều chỉnh ưu tiên tương đối.

## 11. Cập nhật giới hạn CPU trên container đang chạy

Docker hỗ trợ thay đổi một số tài nguyên của container qua `docker update` trên môi trường phù hợp. Ví dụ:

~~~bash
docker update --cpus=1.0 cpu-lab-004

docker update --cpuset-cpus="0-1" cpu-lab-004
~~~

Đây là **mẫu cú pháp** và chỉ áp dụng nếu container `cpu-lab-004` còn tồn tại, host có CPU IDs 0–1 và runtime hỗ trợ thay đổi cấu hình đó. Không thực hiện trên workload production mà chưa kiểm soát tác động latency/throughput.

Sau update, xác minh cả ba tầng:

~~~bash
docker inspect cpu-lab-004 \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'

docker stats --no-stream cpu-lab-004

docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpu.max'
~~~

Lệnh cuối chỉ áp dụng cho cgroup v2 khi file phù hợp có sẵn. Khi container đang được quản lý bằng Compose hoặc một orchestrator, sửa thủ công qua `docker update` có thể bị **ghi đè khi service/container được tái tạo**. Nên sửa **cấu hình khai báo chính thức** và triển khai qua quy trình phù hợp để tránh configuration drift.

## 12. Tác động tới ứng dụng và hệ điều hành

### 12.1. Nhiều thread có thể đốt quota rất nhanh

Một Java/Go/Node worker có thể tạo nhiều threads hoặc worker processes theo số CPU mà runtime nhận diện. Nếu runtime nhìn thấy nhiều CPUs nhưng quota chỉ `0.5`, việc chạy quá nhiều tác vụ song song đôi khi gây:

- Throttling nhiều trong cùng một chu kỳ.
- Tail latency tăng, độ ổn định request giảm.
- Context switching và overhead scheduler.
- Lock contention và bất lợi khi ứng dụng dùng garbage collector nhiều luồng.
- Khó đo CPU saturation chỉ bằng một số CPU% trung bình.

Vì vậy, cấu hình CPU time cần được phối hợp với **mức song song của ứng dụng**. Một số runtime tự nhận diện cgroup limits ở các phiên bản nhất định, nhưng không nên giả định tất cả thư viện hoặc mọi phiên bản đều tự chọn concurrency tối ưu.

Ví dụ điều chỉnh số worker của một ứng dụng là trách nhiệm của chính app/framework; **không có một giá trị concurrency chung** phù hợp cho mọi container có quota 0.5 CPU.

### 12.2. cpu_count() hoặc nproc chưa chắc phản ánh quota

Các công cụ như `nproc`, thông tin CPU của ngôn ngữ hoặc `/proc/cpuinfo` có thể báo số CPU mà tiến trình được phép đặt lên, số CPU host/VM hoặc số CPU theo cách runtime nhận diện. Chúng **không luôn tương đương quota CPU time**.

Ví dụ container có:

~~~text
cpuset: CPUs 0–3
quota:  0.5 CPU
~~~

Ứng dụng có thể nhìn thấy bốn CPU logic khả dụng theo affinity, nhưng tổng CPU time chỉ bằng khoảng nửa CPU. Nếu runtime lập lịch bốn worker CPU-bound vì thấy bốn CPUs mà không tính quota, hiệu quả có thể kém.

Muốn quyết định worker pool/GC threads, cần xét cả **CPU quota, effective cpuset, workload I/O-bound hay CPU-bound** và kiểm tra trên runtime version thực tế.

### 12.3. CPU limit không giới hạn memory, disk hay network

Một container bị giới hạn `--cpus=0.5` vẫn có thể tiêu thụ nhiều memory, ghi disk nhanh, tạo I/O contention hoặc gây traffic mạng lớn. Để bảo vệ host đa tenant, cần cấu hình và theo dõi **CPU, memory, I/O, process count, network và thời gian xử lý công việc** theo khả năng Docker/cgroup.

Không tự suy luận rằng “container chỉ dùng nửa CPU nên không ảnh hưởng các container khác”.

## 13. Đọc metrics: utilization, throttling và CPU pressure

Các nguồn quan sát có vai trò khác nhau:

| Nguồn | Quan sát gì? | Hạn chế |
| --- | --- | --- |
| `docker stats` | CPU% và các chỉ số runtime tổng hợp | Snapshot, CPU% phụ thuộc cách chuẩn hóa; không chỉ ra toàn bộ nguyên nhân chờ |
| `docker inspect .HostConfig` | Cấu hình hạn mức và cpuset Docker yêu cầu | Không thay thế đo lường scheduler/cgroup hiệu lực |
| `cpu.max` (cgroup v2) | Quota và period tại cgroup | Có thể có giới hạn ở parent cgroup |
| `cpuset.cpus.effective` | Tập CPU logic thực sự được phép | Không cho biết mỗi CPU bận hay nhàn |
| `cpu.stat` | CPU time, các chu kỳ và thời gian throttling | Cần đo biến thiên; ý nghĩa thay đổi theo kernel/version |
| CPU PSI hoặc metrics của host | Mức pressure/trì hoãn khi tranh chấp CPU | Không cho biết duy nhất quota của container |
| App latency/throughput | Kết quả nghiệp vụ thực tế | Có thể bị ảnh hưởng DB, network, GC, lock và I/O |

### 13.1. Một quy trình quan sát đúng

1. Xác nhận `--cpus`/`--cpu-quota` và `--cpuset-cpus` thực tế từ inspect.
2. Xác định cgroup v1/v2 và các file tương ứng có hiệu lực.
3. Đọc `cpu.stat` trước và sau một khoảng có tải ổn định.
4. Ghi `docker stats` cùng thời điểm, biết container có bao nhiêu runnable threads.
5. Kiểm tra các CPU logic thuộc cpuset có đang bị host workloads khác chiếm dụng không.
6. So sánh tail latency, error rate, throughput với baseline.
7. Thay đổi **một biến cấu hình** tại một thời điểm; giữ workload và điều kiện test phù hợp.

### 13.2. Chỉ số throttling cao có nghĩa là gì?

Nếu `nr_throttled` tăng mạnh trong một workload CPU-bound và latency cũng tăng theo chu kỳ, quota có thể đang là yếu tố giới hạn. Nhưng không nên chỉ nhìn một giá trị `nr_throttled` tuyệt đối, vì container chạy lâu sẽ tích lũy số liệu.

Ngược lại, throttling ít nhưng ứng dụng vẫn chậm có thể do:

- Cpuset chọn các CPU đang bị tranh chấp.
- Parent cgroup hoặc host bị contention.
- Ứng dụng chờ I/O, lock, network hay garbage collection.
- Thread count quá thấp hoặc quá cao.
- Bị giới hạn ở tầng orchestrator khác.
- CPU frequency/SMT/NUMA không như kỳ vọng.

**Không tăng quota vô hạn để chữa tất cả sự cố hiệu năng.** Cần có capacity planning và bằng chứng đo đạc.

## 14. Bảo mật và ổn định trong môi trường nhiều container

Giới hạn CPU giúp giảm khả năng một ứng dụng chiếm toàn bộ thời gian CPU trên host, góp phần giảm tác động của vòng lặp lỗi hoặc workload burst. Tuy nhiên:

- `--cpus` là giới hạn **tài nguyên**, không phải cơ chế xác thực, sandbox hay ngăn mã độc tự đọc dữ liệu.
- `--cpuset-cpus` giới hạn placement, không ngăn service lạm dụng I/O, network hoặc memory.
- Nếu ứng dụng bị giới hạn quá thấp, healthcheck/readiness và các bước xử lý sự cố có thể timeout, gây restart loop.
- Nếu nhiều container có quota tương ứng tổng vượt quá năng lực host, CPU vẫn bị quá tải khi cùng chạy; quota không phải capacity reservation.
- Nếu pin nhiều service vào cùng CPU logic, cạnh tranh còn có thể nghiêm trọng hơn dù host có CPUs khác rảnh.
- Không đưa Docker socket vào container để ứng dụng tự sửa giới hạn CPU; quyền Docker API có thể làm tăng quyền rất lớn.
- Với CI/build workloads, CPU limit có thể giúp bảo vệ host nhưng còn ảnh hưởng thời gian compile, BuildKit worker parallelism và hiệu quả cache.

### 14.1. Chọn cấu hình theo loại dịch vụ

| Loại workload | Lựa chọn khởi đầu hợp lý | Cần kiểm chứng |
| --- | --- | --- |
| API HTTP nhỏ, nhiều chờ I/O | CPU quota đủ cho burst; thường không cần pin cpuset | Tail latency, CPU throttling, event loop |
| Batch CPU-bound | Quota theo ngân sách host; cân nhắc worker pool | Throughput, thời gian job, số threads |
| DB service | Cẩn thận với quota quá thấp và affinity hẹp | Query latency, background threads, compaction, I/O |
| Build/CI runner | Quota bảo vệ host; cpuset nếu có topology/tenant policy | Tổng thời gian build, compiler parallelism, cache |
| Service latency-sensitive | Đo CPU pressure, hạn chế contention, xem xét placement | p95/p99 latency, NUMA, SMT, scheduler |
| Shared development host | Quota giúp giảm ảnh hưởng container lỗi | Trải nghiệm host, workload cạnh tranh và memory |

Đây là khung tư duy, không phải các mức `--cpus` khuyến nghị chung. **Không có con số CPU tối ưu áp dụng cho mọi ứng dụng.**

## 15. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| `--cpus=1` mà thread chạy trên CPU 0, 1, 2 | Quota không pin CPU | Dùng `--cpuset-cpus` nếu thực sự cần affinity |
| `--cpuset-cpus=0-1` nhưng CPU% gần 200% | Cpuset cho phép hai logical CPUs, không có hard quota riêng | Kiểm tra `--cpus`, `cpu.max`, workload nhiều threads |
| `--cpus=2 --cpuset-cpus=0` không đạt 200% | Chỉ cho phép một logical CPU | Xem effective cpuset và topology |
| Container bị throttle nhiều dù CPU% trung bình không cao | Nhiều threads dùng hết quota trong từng period | Đọc `cpu.stat`, xem p95/p99 latency, concurrency |
| `docker stats` thấy CPU% vượt 100% | Sử dụng song song trên nhiều CPU logic, cách tính phần trăm | Đối chiếu quota và số threads |
| Docker báo `invalid cpuset-cpus` | CPU IDs không tồn tại/không được parent cho phép | Kiểm tra effective cpuset, host/VM topology |
| `cpuset.cpus` trên cgroup v2 trống | Cpuset kế thừa từ cgroup cha | Đọc `cpuset.cpus.effective` |
| Không có `/sys/fs/cgroup/cpu.max` | Host dùng cgroup v1 hoặc layout khác | `docker info`, cgroup mounts |
| `docker inspect` hiện NanoCpus nhưng CpuQuota là 0 | Docker lưu cấu hình từ `--cpus` ở trường khác | Đọc NanoCpus và cgroup runtime |
| `--cpu-shares=512` không giới hạn 50% | Shares là weight tương đối, không phải cap | Dùng `--cpus=0.5` nếu cần hard limit |
| Chạy dưới Docker Desktop khác Linux host | CPU/ID tương ứng VM; virtualization khác | Docker context, VM CPU count, cgroup của daemon |
| CPU quota tăng nhưng app không nhanh hơn | I/O/lock bottleneck, giới hạn affinity hoặc concurrency | Profile app, effective cpuset, resource metrics |
| Healthcheck bắt đầu timeout sau khi giảm CPU | App bị throttle/quá ít CPU lúc burst | Đọc log/latency, điều chỉnh capacity có kiểm chứng |
| Compose config đúng nhưng container chưa đổi | Container chưa được tái tạo, chỉnh nhầm project/context | `docker compose config`, inspect container |
| `docker update` có tác dụng tạm, deploy sau bị mất | Orchestrator/Compose ghi đè cấu hình runtime | Sửa declarative config và rollout đúng quy trình |
| Cùng quota nhưng hai hosts có throughput khác | CPU generations/SMT/NUMA/frequency/contenders khác | Benchmark cùng workload, topology và host metrics |
| Container vẫn gây ảnh hưởng host dù có --cpus | CPU quota không giới hạn memory/disk/network | Thêm giới hạn/quan sát tài nguyên khác theo nhu cầu |

### 15.1. Checklist kiểm tra theo thứ tự

~~~bash
# 1. Xác định Docker daemon và cgroup
docker context show
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'

# 2. Đọc giới hạn Docker runtime yêu cầu
docker inspect TEN_CONTAINER \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'

docker inspect TEN_CONTAINER \
  --format 'Period={{.HostConfig.CpuPeriod}} Quota={{.HostConfig.CpuQuota}} Shares={{.HostConfig.CpuShares}}'

# 3. Quan sát CPU trong giai đoạn có tải
docker stats --no-stream TEN_CONTAINER

# 4. Đọc log và trạng thái
docker inspect TEN_CONTAINER \
  --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}'

docker logs --tail 100 TEN_CONTAINER
~~~

Thay `TEN_CONTAINER` bằng tên/ID thực. Nếu chạy container không có shell, các lệnh `docker exec cat` có thể không khả dụng; cần công cụ debug bên ngoài có quyền phù hợp hoặc khả năng đọc cgroup từ host theo chính sách quản trị, không tùy tiện cấp `--privileged`.

### 15.2. Một câu hỏi quan trọng: quota hay cpuset đang gây nghẽn?

~~~mermaid
flowchart TD
    S["Ứng dụng bị chậm / p99 tăng"] --> Q{"Cgroup CPU throttling<br/>tăng nhanh?"}
    Q -->|Có| L["Kiểm tra quota, threads,<br/>burst và ngân sách host"]
    Q -->|Không/không rõ| C{"Effective cpuset<br/>hẹp hoặc CPUs quá bận?"}
    C -->|Có| P["Xem lại affinity, topology,<br/>host contention"]
    C -->|Không| O["Profile app, I/O, locks,<br/>memory và network"]
    L --> R["Thay đổi có kiểm soát<br/>và đo lại"]
    P --> R
    O --> R
~~~

Đây là sơ đồ phân loại nguyên nhân **ban đầu**, không phải thuật toán chẩn đoán chắc chắn cho mọi trường hợp. Hệ thống có thể vừa bị quota throttling vừa bị CPU contention.

## 16. Câu hỏi tự kiểm tra

1. **`--cpus=1` có ghim container vào CPU 0 không?** Không. Nó giới hạn tổng CPU time tương đương một CPU logic theo chu kỳ bandwidth.
2. **`--cpuset-cpus="0-1"` có nghĩa container luôn nhận hai CPU logic riêng không?** Không. Nó chỉ cho phép chạy trên hai CPU IDs đó và vẫn có thể tranh chấp với workload khác.
3. **`--cpu-period=100000 --cpu-quota=50000` tương đương bao nhiêu CPU?** 0.5 CPU.
4. **Quota bằng 150000 trong period 100000 tương đương bao nhiêu?** 1.5 CPU.
5. **Vì sao hai thread có thể tiêu thụ quota 1 CPU nhanh hơn một thread?** CPU time cộng dồn trên những thread chạy song song.
6. **`--cpus=2 --cpuset-cpus=0` có bảo đảm 2 CPU năng lực không?** Không; cpuset chỉ cho phép một CPU logic.
7. **`--cpu-shares=512` có phải hard cap 0.5 CPU không?** Không; shares là trọng số tương đối khi tranh chấp.
8. **`cpu.max` trên cgroup v2 chứa `50000 100000` nói điều gì?** Ngân sách CPU time bằng nửa CPU tương đương ở cgroup đó.
9. **`cpu.max` có `max 100000` là container hoàn toàn không bị giới hạn CPU?** Không chắc; parent cgroups và cpuset/host còn có thể giới hạn.
10. **`cpuset.cpus` trống trên cgroup v2 nghĩa là không có CPU?** Không nhất thiết; có thể đang kế thừa, xem `cpuset.cpus.effective`.
11. **`nr_throttled` tăng có đủ kết luận service chắc chắn lỗi không?** Không. Cần so biến thiên theo thời gian với latency/throughput và tải thực tế.
12. **Vì sao `nproc` có thể báo bốn CPU dù quota chỉ 0.5?** Nó có thể phản ánh CPU affinity, không nhất thiết phản ánh bandwidth quota.
13. **`--cpus=0.5` có làm CPU chạy ở nửa xung nhịp không?** Không; scheduler giới hạn thời gian CPU.
14. **Tại sao cpuset sai có thể làm ứng dụng chậm hơn dù host còn CPU rảnh?** App bị ràng buộc vào tập CPU đang bận, không được chạy trên CPU khác.
15. **CPU 0 và CPU 1 có luôn là hai physical cores khác nhau không?** Không; phụ thuộc SMT/topology.
16. **CPU limit có bảo vệ host khỏi OOM không?** Không; memory phải được quản lý riêng.
17. **Compose có `cpus: 0.75` và `cpuset: "0-1"` nghĩa gì?** Quota 0.75 CPU tương đương, đặt tác vụ trên CPU logic 0/1.
18. **Tại sao cần inspect container sau `docker compose up`?** YAML là ý định; inspect cho biết Docker đã tạo runtime config thế nào.
19. **Vì sao không nên chỉ nhìn CPU% trung bình khi API p99 cao?** Burst throttling, CPU contention và GC/locks có thể gây tail latency.
20. **Khi cần giảm ảnh hưởng CPU của một container lỗi, nên chọn flag nào trước?** Thường cân nhắc quota `--cpus` theo nhu cầu; chỉ dùng cpuset nếu có yêu cầu placement và hiểu host topology.

## Tài liệu tham khảo

- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU shares, quota/period, `--cpus`, `--cpuset-cpus` và memory.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): các runtime resource flags.
- [Docker Docs – docker container update](https://docs.docker.com/reference/cli/docker/container/update/): thay đổi giới hạn CPU/resource của container khi được hỗ trợ.
- [Docker Docs – Docker stats](https://docs.docker.com/reference/cli/docker/container/stats/): quan sát CPU% và các resource metrics.
- [Docker Docs – Compose services, cpus](https://docs.docker.com/reference/compose-file/services/#cpus): trường service-level CPU limit.
- [Docker Docs – Compose services, cpuset](https://docs.docker.com/reference/compose-file/services/#cpuset): tập CPU logic cho service.
- [Docker Docs – Compose deploy resources](https://docs.docker.com/reference/compose-file/deploy/#resources): cấu hình giới hạn tài nguyên cho các hình thức triển khai phù hợp.
- [Linux kernel – CFS bandwidth control](https://docs.kernel.org/scheduler/sched-bwc.html): quota, period và throttling.
- [Linux kernel – Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.stat`, `cpu.weight`, `cpuset.cpus.effective`.

**Mô hình ghi nhớ:** **`--cpus` và `--cpu-quota/--cpu-period` giới hạn tổng CPU time theo chu kỳ**; **`--cpuset-cpus` giới hạn các CPU logic được phép chạy**, không dành riêng CPU đó cho container; **`--cpu-shares` điều chỉnh ưu tiên tương đối khi tranh chấp**, không phải hard cap. Kiểm chứng bằng Docker inspect, cgroup quota/cpuset hiệu lực, CPU throttling, host contention và metrics ứng dụng. Chọn CPU limit để bảo vệ năng lực host nhưng phải đo latency/throughput, đặc biệt ở ứng dụng nhiều threads và container chạy trên host dùng chung.
