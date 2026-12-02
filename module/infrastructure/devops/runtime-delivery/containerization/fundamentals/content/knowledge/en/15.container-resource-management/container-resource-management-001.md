# Phân biệt mức sử dụng tài nguyên hiện tại với giới hạn được cấu hình

Trong chương **Giới hạn tài nguyên và đọc hành vi của cgroups**, cần phân biệt hai nhóm thông tin: tài nguyên container đang tiêu thụ tại một thời điểm và giới hạn mà runtime hoặc hệ điều hành áp dụng cho container. Hai nhóm này liên quan với nhau nhưng không có cùng ý nghĩa. Mức sử dụng là số đo quan sát được; giới hạn là ranh giới hoặc trọng số điều khiển hành vi khi workload cần thêm tài nguyên.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, container được cô lập bằng namespaces và bị kiểm soát tài nguyên bằng cgroups. Khi vận hành, chỉ nhìn một con số như CPU 35% hoặc memory 420 MiB sẽ chưa đủ. Cần biết con số đó được đo trong khoảng thời gian nào, thuộc controller nào, được so sánh với giới hạn nào và có sự kiện throttling, reclaim hoặc OOM hay không. Một container dùng ít memory có thể vẫn có giới hạn rất thấp; một container dùng nhiều CPU có thể chưa chạm quota; và một giới hạn cấu hình không có nghĩa tài nguyên đó đã được dành riêng cho container.

## 1. Hai khái niệm cần tách biệt

**Mức sử dụng hiện tại (current usage)** mô tả lượng tài nguyên mà container hoặc cgroup đang sử dụng, hoặc đã sử dụng trong một khoảng thời gian. Giá trị này thay đổi theo tải, số request, tiến trình, cache, hoạt động I/O và thời điểm quan sát.

**Giới hạn được cấu hình (configured limit)** mô tả ranh giới mà hệ thống áp dụng, chẳng hạn memory tối đa, quota CPU, số process tối đa hoặc tốc độ I/O tối đa. Một số thuộc tính là giới hạn cứng; một số khác là ngưỡng mềm, trọng số tương đối hoặc phạm vi CPU được phép chạy.

Ví dụ:

| Tình huống | Mức sử dụng hiện tại | Giới hạn cấu hình | Cách hiểu |
|---|---:|---:|---|
| Memory | 384 MiB | 1 GiB | Đang dùng khoảng 37,5% giới hạn memory |
| CPU | 0,5 CPU core | 2 CPU core | Mức dùng trung bình tương đương 25% quota |
| Process | 18 process/thread được tính | 128 | Còn khoảng trống trước giới hạn PID |
| I/O ghi | 4 MiB/s | 20 MiB/s | Tốc độ ghi hiện tại thấp hơn giới hạn ghi |

Các số trong bảng chỉ minh họa cách đọc. Mỗi metric có cách đo và đơn vị riêng; không nên so sánh trực tiếp CPU usage với memory limit hoặc xem mọi giới hạn đều là tài nguyên được cấp sẵn.

### 1.1. Giới hạn không phải mức sử dụng

Giả sử container có memory limit 1 GiB nhưng chỉ đang dùng 200 MiB. Con số 1 GiB không có nghĩa runtime đã cấp phát trước 1 GiB RAM cho container. Nó chỉ đặt ngưỡng mà cgroup không được vượt qua theo chính sách memory đang áp dụng.

Tương tự, CPU quota tương đương 2 core không có nghĩa container luôn được chiếm sẵn 2 core. Khi không có công việc, container có thể gần như không tiêu thụ CPU. Khi có tải, nó được phép sử dụng CPU trong giới hạn quota và các điều kiện cạnh tranh với workload khác.

Một container không có hard limit cho một loại tài nguyên cũng không đồng nghĩa nó có tài nguyên vô hạn. Nó vẫn bị giới hạn bởi năng lực host, giới hạn của parent cgroup, cấu hình runtime và các chính sách ở lớp cao hơn.

### 1.2. Sử dụng thấp không chứng minh cấu hình tốt

Memory usage thấp có thể do tải thấp, cache chưa nóng hoặc ứng dụng chưa xử lý dữ liệu lớn. CPU usage thấp có thể do request đang chờ I/O hoặc dependency bên ngoài. Ngược lại, usage gần giới hạn trong một khoảng ngắn chưa chắc là lỗi nếu workload có burst được dự kiến.

Cần quan sát theo thời gian và kết hợp với latency, throughput, error rate, throttling, OOM event, số lần restart và tình trạng dependency. Một ảnh chụp metric đơn lẻ chỉ phản ánh một thời điểm.

## 2. Cgroups làm gì?

Control groups (cgroups) là cơ chế của Linux kernel để tổ chức tiến trình thành các nhóm và theo dõi hoặc giới hạn việc sử dụng tài nguyên. Docker runtime đặt tiến trình container vào cgroup tương ứng rồi cấu hình các controller theo tài nguyên mà người vận hành yêu cầu.

Các controller thường gặp:

- CPU: theo dõi thời gian CPU, quota và trọng số khi cạnh tranh.
- Memory: theo dõi memory, đặt ngưỡng và xử lý áp lực bộ nhớ.
- PIDs: giới hạn số task/process được tạo trong cgroup.
- I/O: theo dõi hoặc giới hạn I/O trên thiết bị block tùy controller và kernel.

Cgroups có cấu trúc phân cấp. Một container có thể nằm trong cgroup con, trong khi parent cgroup cũng có giới hạn. Vì vậy, giới hạn hiệu lực có thể bị ràng buộc bởi parent, kể cả khi container không tự đặt giới hạn chặt.

### 2.1. Cgroup v1 và cgroup v2

Linux có hai thế hệ giao diện cgroup thường gặp:

- cgroup v1 tổ chức controller qua các hierarchy riêng; tên file và cách biểu diễn metric có thể khác nhau giữa controller.
- cgroup v2 dùng một hierarchy thống nhất và các file như memory.current, memory.max, cpu.stat, cpu.max, pids.current và io.stat.

Tên file dưới đây chủ yếu minh họa cgroup v2. Trên cgroup v1, hãy kiểm tra controller và file tương ứng của hệ thống. Không nên chạy một lệnh đọc cgroup v2 rồi kết luận container không có giới hạn chỉ vì host đang dùng cgroup v1.

### 2.2. Giới hạn ở container và giới hạn ở parent

Giả sử một container có memory.max là 1 GiB, nhưng parent cgroup chỉ còn cho phép tổng cộng 768 MiB. Container có thể chịu ảnh hưởng từ ngưỡng parent trước khi đạt giới hạn riêng.

Khi chẩn đoán, cần biết cgroup path và các ancestor liên quan. Không phải lúc nào chỉ đọc file trong cgroup của container cũng đủ để hiểu giới hạn tổng thể của workload.

## 3. Đọc CPU usage và CPU limit

CPU là tài nguyên có tính thời gian. Một số metric thể hiện lượng thời gian CPU đã dùng; một số thuộc tính cấu hình xác định quota, trọng số hoặc tập CPU được phép chạy.

### 3.1. CPU usage là bộ đếm thời gian tích lũy

Trong cgroup v2, file cpu.stat thường có các trường như:

~~~text
usage_usec 12500000
user_usec 9200000
system_usec 3300000
nr_periods 400
nr_throttled 12
throttled_usec 480000
~~~

usage_usec là tổng thời gian CPU đã được dùng, tính bằng microsecond. Đây là bộ đếm tích lũy từ khi cgroup được tạo hoặc reset theo vòng đời tương ứng; nó không phải phần trăm CPU tại đúng thời điểm đọc.

Để ước lượng mức dùng trung bình trong một khoảng thời gian, đọc hai lần và tính chênh lệch:

~~~text
CPU cores used = delta usage_usec / delta elapsed_usec
~~~

Ví dụ, trong 10 giây thực tế, usage_usec tăng 5.000.000 microsecond:

~~~text
5.000.000 / 10.000.000 = 0,5 CPU core
~~~

Container đã dùng trung bình nửa một logical CPU trong khoảng đo đó. Nếu host có nhiều CPU, usage 0,5 core không có nghĩa container dùng 50% tổng năng lực host.

### 3.2. CPU quota và period

Trong cgroup v2, cpu.max biểu diễn quota và period:

~~~text
150000 100000
~~~

Ý nghĩa:

- quota: 150.000 microsecond CPU.
- period: 100.000 microsecond thời gian thực.
- Tỷ lệ quota/period tương đương 1,5 CPU core trong trung bình mỗi chu kỳ.

Một cấu hình khác:

~~~text
50000 100000
~~~

tương đương quota nửa CPU core. Container có thể chạy trên một hoặc nhiều logical CPU trong khoảng thời gian được cấp, nhưng tổng thời gian CPU bị giới hạn theo quota.

Nếu cpu.max có dạng:

~~~text
max 100000
~~~

thì cgroup không đặt quota CPU cứng tại controller này. Điều đó không có nghĩa container được bảo đảm sử dụng toàn bộ CPU host; nó vẫn chịu ảnh hưởng của parent cgroup, CPU weight, cpuset và cạnh tranh trên host.

### 3.3. CPU weight không phải hard limit

Trong cgroup v2, cpu.weight là trọng số tương đối, thường nằm trong khoảng 1 đến 10.000. Nó ảnh hưởng cách chia CPU khi các cgroup cùng cạnh tranh trên CPU. Khi host nhàn rỗi, cgroup có weight thấp vẫn có thể sử dụng nhiều CPU nếu không có workload khác tranh chấp.

Vì vậy:

- cpu.max giới hạn lượng CPU theo quota.
- cpu.weight điều chỉnh tỷ lệ ưu tiên tương đối khi cạnh tranh.
- cpuset.cpus giới hạn tập CPU mà cgroup có thể chạy.

Không đọc cpu.weight rồi diễn giải thành phần trăm CPU được cấp cố định.

### 3.4. Docker CPU options

Một số tùy chọn Docker thường gặp:

| Tùy chọn | Vai trò | Có phải hard CPU quota? |
|---|---|---|
| --cpus | Đặt giới hạn CPU tương đương số core | Có, thông qua quota/period trên Linux |
| --cpu-quota và --cpu-period | Đặt quota và chu kỳ CPU | Có |
| --cpu-shares | Trọng số tương đối khi cạnh tranh | Không |
| --cpuset-cpus | Giới hạn CPU được phép chạy | Giới hạn phạm vi CPU, không phải quota thời gian |
| --cpu-shares thấp | Giảm ưu tiên tương đối khi tranh chấp | Không bảo đảm một tỷ lệ tuyệt đối |

Ví dụ tạo container với quota tương đương 1,5 core:

~~~bash
docker run -d \
  --name api \
  --cpus=1.5 \
  example/api:1.0
~~~

Container có thể dùng ít hơn 1,5 core nếu workload không cần nhiều hơn. Nếu nhiều request đến đồng thời, cgroup có thể bị throttling khi hết quota trong period.

### 3.5. CPU throttling

cpu.stat có thể cung cấp nr_throttled và throttled_usec. Đây là thông tin về số chu kỳ bị throttle và tổng thời gian bị trì hoãn do quota.

Nếu CPU usage thấp hơn giới hạn nhưng latency cao, hãy kiểm tra thêm throttling, số thread runnable, CPU contention trên host và thời gian chờ I/O. Usage trung bình có thể che khuất burst ngắn bị giới hạn mạnh.

Không tự động tăng CPU limit chỉ vì nr_throttled khác 0. Hãy xem mức độ, thời gian, latency và khả năng workload thực sự cần thêm CPU.

## 4. Đọc memory usage và memory limit

Memory thường là tài nguyên dễ bị hiểu nhầm nhất vì số đo có thể gồm nhiều loại bộ nhớ: anonymous memory, page cache, tmpfs và các thành phần kernel được cgroup tính vào.

### 4.1. memory.current là usage hiện tại

Trong cgroup v2:

~~~bash
cat /sys/fs/cgroup/memory.current
~~~

memory.current cho biết lượng memory hiện đang được tính cho cgroup, tính bằng byte. Nó có thể biến động khi tiến trình cấp phát hoặc giải phóng bộ nhớ, khi page cache được tạo hoặc thu hồi và khi tmpfs chứa thêm dữ liệu.

Không đồng nhất memory.current với heap của ứng dụng. Ví dụ JVM có heap 300 MiB nhưng tổng memory cgroup có thể cao hơn do metaspace, thread stack, direct buffer, native memory, page cache và tmpfs.

### 4.2. memory.max là giới hạn cứng

~~~bash
cat /sys/fs/cgroup/memory.max
~~~

memory.max cho biết ngưỡng memory tối đa. Nếu file chứa max, cgroup không đặt giới hạn cứng tại controller này. Nếu file chứa số byte, đó là giới hạn được cấu hình cho cgroup.

Ví dụ:

~~~text
memory.current = 402653184
memory.max     = 1073741824
~~~

Chuyển đổi gần đúng:

- memory.current = 384 MiB.
- memory.max = 1 GiB = 1.024 MiB.
- Tỷ lệ hiện tại = 384 / 1.024 = 37,5%.

Tỷ lệ này cho biết mức dùng so với giới hạn cgroup đang đọc. Nó không phải tỷ lệ memory của toàn host.

### 4.3. memory.high là ngưỡng áp lực

cgroup v2 có thể dùng memory.high làm ngưỡng áp lực mềm. Khi cgroup vượt ngưỡng này, kernel có thể buộc workload chịu reclaim và điều tiết để giảm memory usage. Đây không giống memory.max: memory.high không phải ngưỡng OOM cứng theo cùng cơ chế.

Một cgroup có thể có memory.current thấp hơn memory.max nhưng đã vượt memory.high và gặp độ trễ do reclaim. Khi chẩn đoán, nên đọc cả hai nếu hệ thống cấu hình chúng.

### 4.4. memory.stat giải thích loại memory

~~~bash
cat /sys/fs/cgroup/memory.stat
~~~

memory.stat cung cấp các thành phần memory như anon, file, kernel và các trường thống kê khác tùy kernel. Nó giúp giải thích vì sao memory.current tăng.

Ví dụ:

- anon tăng có thể liên quan heap, stack hoặc anonymous allocation.
- file tăng có thể liên quan page cache và file-backed memory.
- shmem có thể phản ánh shared memory và các dạng memory như tmpfs theo cách kernel thống kê.
- kernel memory phản ánh một số khoản bộ nhớ do kernel quản lý.

Các trường cụ thể có thể khác theo phiên bản kernel. Không cộng mọi trường một cách máy móc vì một số trường là phân loại con hoặc có quan hệ chồng lấp.

### 4.5. memory.events cho biết áp lực và OOM

~~~bash
cat /sys/fs/cgroup/memory.events
~~~

Các bộ đếm thường gặp trong cgroup v2 gồm:

- high: số lần cgroup bị xử lý do vượt memory.high.
- max: số lần chạm memory.max.
- oom: số lần đi vào tình trạng OOM trong cgroup.
- oom_kill: số tiến trình bị kernel kết thúc do OOM.

Đây là bộ đếm sự kiện tích lũy. Một giá trị khác 0 cho biết sự kiện đã từng xảy ra trong vòng đời bộ đếm; cần đọc chênh lệch theo thời gian để biết sự kiện có đang tiếp diễn hay không.

### 4.6. Memory usage và working set không luôn giống nhau

Công cụ khác nhau có thể trình bày memory theo cách khác nhau. Trên Linux, Docker CLI thường trừ phần cache được xem là có thể thu hồi khỏi tổng memory khi hiển thị cột usage trong docker stats; với cgroup v2, cách tính liên quan đến inactive_file. Vì vậy, giá trị docker stats có thể thấp hơn memory.current đọc trực tiếp.

Một số hệ thống giám sát hiển thị working set hoặc usage đã điều chỉnh. Khi so sánh, cần ghi rõ metric name, nguồn và công thức. Không lấy số từ hai công cụ khác nhau rồi kết luận một trong hai sai khi chúng đang đo hai đại lượng khác nhau.

## 5. Phân biệt memory limit, reservation và swap

### 5.1. Memory hard limit

Docker có thể đặt memory limit:

~~~bash
docker run -d \
  --name api \
  --memory=1g \
  example/api:1.0
~~~

Trên Linux, cấu hình này đặt giới hạn memory của container qua cgroup. Khi workload vượt khả năng đáp ứng trong giới hạn, kernel có thể reclaim memory hoặc kích hoạt OOM handling. Việc tiến trình nào bị kết thúc phụ thuộc kernel, cgroup và chính sách runtime.

### 5.2. Memory reservation

Docker có tùy chọn --memory-reservation để khai báo ngưỡng mềm hoặc mục tiêu reservation trong điều kiện memory pressure. Nó không tương đương hard limit và không có nghĩa hệ thống giữ sẵn lượng RAM đó cho container.

Ví dụ:

~~~bash
docker run -d \
  --name api \
  --memory=1g \
  --memory-reservation=512m \
  example/api:1.0
~~~

Memory limit là 1 GiB; reservation 512 MiB là cấu hình mềm được runtime dùng theo cơ chế hỗ trợ của nền tảng. Cần kiểm tra semantics trên Docker Engine và kernel đang chạy, không diễn giải reservation thành RAM được bảo đảm.

### 5.3. Memory và swap

Docker option --memory-swap thường biểu thị tổng giới hạn memory cộng swap, không phải riêng dung lượng swap. Ví dụ --memory=1g và --memory-swap=2g có thể cho phép tổng memory cộng swap tới 2 GiB, tức phần chênh lệch tối đa khoảng 1 GiB swap nếu host và cgroup hỗ trợ.

Nếu memory-swap bằng memory, container không được thêm swap theo cấu hình đó. Hành vi thực tế còn phụ thuộc swap accounting, cgroup version, kernel và môi trường Docker Desktop.

Swap không phải RAM nhanh hơn. Khi workload liên tục truy cập các trang bị swap, latency có thể tăng mạnh. Không dùng swap allowance để thay thế việc sizing memory phù hợp.

## 6. Đọc số process và giới hạn PIDs

PIDs controller kiểm soát số task/process trong cgroup. Trong cgroup v2:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

- pids.current là số task hiện đang được tính trong cgroup.
- pids.max là giới hạn tối đa; max biểu thị không đặt giới hạn tại controller đó.

Giới hạn PID có thể ngăn một tiến trình tạo quá nhiều process hoặc thread. Nó không phải số lượng request đồng thời và cũng không phải CPU limit.

Ví dụ:

~~~bash
docker run -d \
  --name worker \
  --pids-limit=256 \
  example/worker:1.0
~~~

Nếu pids.current gần pids.max, thao tác tạo process hoặc thread mới có thể thất bại. Ứng dụng có thể báo lỗi tạo thread, fork hoặc spawn. Cần kiểm tra thread leak, process zombie, concurrency setting và mô hình worker pool trước khi tăng giới hạn.

Lưu ý một số công cụ hiển thị process theo cách đếm khác nhau. Cần dùng metric của PIDs controller khi muốn so sánh trực tiếp với pids.max.

## 7. Đọc I/O usage và I/O limit

I/O có nhiều chiều: số byte đọc/ghi, số operation, throughput, latency và thời gian chờ. Một con số tổng hợp như disk usage không thể hiện đầy đủ áp lực I/O.

### 7.1. io.stat là thống kê tích lũy

Trong cgroup v2:

~~~bash
cat /sys/fs/cgroup/io.stat
~~~

File này thường liệt kê thống kê theo thiết bị block, gồm số byte và số operation đọc/ghi, ví dụ rbytes, wbytes, rios và wios. Đây là bộ đếm tích lũy; để tính tốc độ, đọc hai lần cách nhau một khoảng thời gian rồi lấy delta chia cho thời gian.

Ví dụ nếu wbytes tăng 20 MiB trong 5 giây:

~~~text
Write throughput = 20 MiB / 5 s = 4 MiB/s
~~~

Cần xác định đúng thiết bị và workload. Container có thể dùng nhiều mount hoặc volume trên các thiết bị khác nhau; một số storage driver và môi trường ảo hóa làm việc quy đổi I/O phức tạp hơn.

### 7.2. io.max là giới hạn I/O

cgroup v2 có io.max để đặt giới hạn theo thiết bị, ví dụ giới hạn bytes per second hoặc operations per second:

~~~text
8:0 rbps=10485760 wbps=5242880 riops=max wiops=1000
~~~

Dòng minh họa này đặt giới hạn đọc 10 MiB/s, ghi 5 MiB/s, không giới hạn số operation đọc và giới hạn 1.000 operation ghi mỗi giây trên thiết bị 8:0.

Giới hạn I/O không phải mức I/O đang dùng. Một container có thể đang ghi 1 MiB/s trong khi giới hạn là 5 MiB/s. Cũng có thể I/O usage thấp nhưng latency cao vì thiết bị hoặc tầng storage đang bận.

### 7.3. I/O weight khác I/O cap

Một số cấu hình dùng trọng số I/O để điều chỉnh chia sẻ tương đối khi nhiều cgroup cạnh tranh trên cùng thiết bị. Trọng số không phải mức throughput tuyệt đối được bảo đảm. Giới hạn io.max mới là dạng cap theo byte hoặc operation trên thiết bị được hỗ trợ.

Không suy ra I/O limit từ dung lượng volume. Volume mô tả nơi lưu dữ liệu; tốc độ I/O phụ thuộc thiết bị, filesystem, storage driver, host và giới hạn controller.

## 8. Tổng hợp các metric và giới hạn thường gặp

| Tài nguyên | Mức sử dụng hiện tại | Giới hạn hoặc điều khiển | Cách đọc |
|---|---|---|---|
| CPU | cpu.stat: usage_usec, user_usec, system_usec | cpu.max, cpu.weight, cpuset.cpus | Usage là thời gian tích lũy; quota là ngân sách CPU theo period |
| Memory | memory.current, memory.stat | memory.max, memory.high | Current là byte đang được tính; max là hard limit; high là ngưỡng áp lực |
| PIDs | pids.current | pids.max | Đếm task hiện tại so với giới hạn task |
| I/O | io.stat: bytes và operations | io.max, trọng số I/O | Usage là bộ đếm theo thiết bị; max là cap throughput/IOPS |
| Swap | memory.swap.current | memory.swap.max | Lượng swap đang dùng so với giới hạn swap của cgroup |

Không phải mọi hệ thống đều bật mọi controller hoặc cung cấp mọi file. Quyền truy cập cgroup filesystem cũng có thể bị giới hạn trong container. Khi thiếu metric, hãy xác định cgroup version, controller được bật và vị trí quan sát trước khi kết luận không có giới hạn.

## 9. Quan sát từ Docker

### 9.1. docker stats

Lệnh:

~~~bash
docker stats
~~~

hiển thị CPU, memory, network I/O, block I/O và số PIDs cho các container đang chạy. Có thể chỉ định container:

~~~bash
docker stats api
~~~

Đây là cách quan sát nhanh mức sử dụng hiện tại. Tuy nhiên, nó không thay thế việc đọc cấu hình giới hạn hoặc cgroup metrics.

### 9.2. Xem cấu hình giới hạn qua inspect

Ví dụ:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' api
docker inspect --format '{{.HostConfig.NanoCpus}}' api
docker inspect --format '{{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}}' api
docker inspect --format '{{.HostConfig.PidsLimit}}' api
~~~

Các trường này phản ánh cấu hình Docker được lưu cho container. Giá trị 0 hoặc rỗng ở một số trường thường có nghĩa không đặt giới hạn tương ứng qua cấu hình đó, nhưng vẫn cần kiểm tra parent cgroup và giới hạn của host.

Để xem nhiều trường cùng lúc:

~~~bash
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' api
~~~

Không nên chỉ đọc inspect rồi kết luận giới hạn kernel đã được áp dụng như mong đợi. Hãy đối chiếu với cgroup file hoặc metric runtime khi cần xác minh.

### 9.3. Xem process và log

~~~bash
docker top api
docker logs --tail 100 api
~~~

docker top giúp quan sát process đang chạy trong container. Log có thể cho thấy lỗi tạo thread, allocation failure, timeout hoặc ứng dụng bị restart. Cần kết hợp với trạng thái container và cgroup events.

### 9.4. Cấu hình lúc tạo container

Ví dụ:

~~~bash
docker run -d \
  --name api \
  --cpus=1.5 \
  --memory=1g \
  --memory-reservation=512m \
  --pids-limit=256 \
  example/api:1.0
~~~

Lệnh này đặt các ràng buộc CPU, memory và PID theo khả năng hỗ trợ của nền tảng. Mức sử dụng vẫn phải được đo riêng sau khi container chạy.

## 10. Đọc cgroup v2 trong thực tế

Trên Linux host dùng cgroup v2, filesystem cgroup thường được mount tại /sys/fs/cgroup. Nếu container được cấu hình để thấy các file controller, có thể đọc:

~~~bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight

cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events

cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

cat /sys/fs/cgroup/io.stat
~~~

Đường dẫn nhìn thấy từ bên trong container có thể được điều chỉnh bởi cgroup namespace và mount. Nếu không thấy đúng cgroup, hãy xác định vị trí tiến trình trên host và ánh xạ tới hierarchy tương ứng.

### 10.1. Xác định PID và cgroup path

Trên host Linux, có thể lấy PID init của container:

~~~bash
docker inspect --format '{{.State.Pid}}' api
~~~

Sau đó đọc cgroup membership của PID:

~~~bash
cat /proc/<PID>/cgroup
~~~

Thay <PID> bằng PID thực tế. Kết quả giúp xác định tiến trình thuộc cgroup nào. Trên cgroup v2 thường có dòng hierarchy thống nhất; trên v1 có thể có nhiều dòng theo controller.

Không giả định đường dẫn cgroup giống nhau trên mọi distro hoặc runtime. Docker Desktop chạy Linux container trong một Linux VM, do đó việc quan sát host Windows/macOS khác với quan sát trực tiếp trên Linux host.

### 10.2. Đọc từ host khi container không thấy cgroup

Nếu cgroup namespace của container không hiển thị file cần thiết, người vận hành có quyền trên Linux host có thể truy cập hierarchy ở host và đọc file tương ứng. Phải xác định đúng PID, cgroup path và parent hierarchy; đọc nhầm cgroup có thể dẫn tới kết luận sai về usage hoặc limit.

Trên môi trường managed hoặc Docker Desktop, có thể phải dùng công cụ metrics của nền tảng thay vì truy cập filesystem Linux VM trực tiếp.

## 11. Cách tính tỷ lệ sử dụng so với giới hạn

Tỷ lệ chỉ có ý nghĩa khi tử số và mẫu số cùng đơn vị, cùng phạm vi và cùng loại tài nguyên.

### 11.1. Memory ratio

Nếu memory.current và memory.max đều là byte:

~~~text
Memory ratio = memory.current / memory.max x 100%
~~~

Ví dụ:

~~~text
memory.current = 536870912 bytes = 512 MiB
memory.max     = 1073741824 bytes = 1 GiB

Memory ratio = 512 / 1024 x 100% = 50%
~~~

Nếu memory.max là max, không thể tính tỷ lệ theo hard limit tại cgroup đó. Có thể so với ngưỡng parent hoặc host capacity, nhưng phải ghi rõ mẫu số đang dùng.

### 11.2. CPU ratio

Với quota CPU hữu hạn, đổi quota/period thành số core tương đương:

~~~text
CPU limit in cores = quota / period
CPU usage in cores = delta usage_usec / delta elapsed_usec
CPU ratio = usage cores / limit cores x 100%
~~~

Ví dụ quota 150.000 microsecond trong period 100.000 microsecond tương đương 1,5 core. Nếu usage trung bình là 0,75 core:

~~~text
0,75 / 1,5 x 100% = 50%
~~~

Nếu không có quota cứng, không dùng công thức này với một mẫu số tự chọn rồi gọi đó là tỷ lệ so với limit. Có thể báo CPU cores used hoặc tỷ lệ so với số logical CPU của host, nhưng phải đặt tên metric chính xác.

### 11.3. PID ratio

~~~text
PID ratio = pids.current / pids.max x 100%
~~~

Chỉ tính khi pids.max là một số hữu hạn. Nếu pids.max là max, báo số task hiện tại và ghi rõ không có hard limit ở cgroup đó.

### 11.4. I/O ratio

Với giới hạn byte mỗi giây, cần tính tốc độ từ delta io.stat:

~~~text
I/O rate = delta bytes / elapsed seconds
I/O ratio = measured rate / configured rate limit x 100%
~~~

Phải so đúng thiết bị và đúng hướng đọc/ghi. Nếu io.max chỉ đặt giới hạn ghi, không dùng giới hạn đó làm mẫu số cho tốc độ đọc.

## 12. Ví dụ đọc một container có nhiều giới hạn

Giả sử một container API được cấu hình:

~~~bash
docker run -d \
  --name catalog-api \
  --cpus=2 \
  --memory=1g \
  --pids-limit=256 \
  example/catalog-api:1.0
~~~

Sau một khoảng đo, số liệu minh họa:

| Metric | Usage quan sát | Limit | Tỷ lệ hoặc diễn giải |
|---|---:|---:|---|
| CPU trung bình | 0,8 core | 2 core | 40% quota |
| Memory | 700 MiB | 1 GiB | Khoảng 68,4% |
| PIDs | 72 | 256 | Khoảng 28,1% |
| I/O ghi | 3 MiB/s | Không đặt io.max | Chưa có tỷ lệ so với hard cap I/O |

Từ bảng này có thể nói CPU và memory chưa chạm giới hạn tại thời điểm đo. Không thể kết luận container luôn an toàn: tải có thể tăng, parent cgroup có thể có giới hạn và latency có thể bị ảnh hưởng bởi throttling hoặc storage contention.

Cũng không thể kết luận I/O không bị giới hạn chỉ vì Docker command không đặt io.max. Host, storage backend hoặc parent cgroup vẫn có thể gây giới hạn hoặc contention.

## 13. Nhận biết các dấu hiệu áp lực tài nguyên

### 13.1. CPU usage cao nhưng chưa chắc bị throttle

CPU usage cao có thể là dấu hiệu workload đang tận dụng quota tốt. Nếu latency ổn định và throughput đáp ứng yêu cầu, mức sử dụng cao chưa chắc là vấn đề.

Nếu CPU usage gần quota và nr_throttled hoặc throttled_usec tăng nhanh, container đang bị giới hạn CPU trong các chu kỳ. Hãy kiểm tra latency, queue depth và thời gian xử lý request trước khi tăng quota.

### 13.2. Memory gần limit

Memory.current gần memory.max có thể báo hiệu nguy cơ OOM khi có burst. Nếu memory.events tăng ở max, oom hoặc oom_kill, cần điều tra.

Kiểm tra memory.stat để xác định phần tăng đến từ anon, file cache, tmpfs hoặc loại memory khác. Tối ưu có thể là giảm heap, giảm concurrency, cleanup cache, giới hạn upload hoặc tăng limit sau khi đánh giá năng lực host.

### 13.3. PIDs gần max

PIDs.current tăng đều có thể do process/thread leak, worker pool quá lớn hoặc workload tạo quá nhiều tiến trình con. Nếu pids.current chạm pids.max, thao tác tạo task mới có thể thất bại dù CPU và memory còn dư.

### 13.4. I/O throughput thấp nhưng latency cao

I/O bytes per second thấp không chứng minh storage khỏe. Workload có thể thực hiện nhiều operation nhỏ, chờ đồng bộ, gặp queue dài hoặc bị giới hạn IOPS. Cần quan sát latency, số operation, queue depth và metric thiết bị/volume ở tầng host.

## 14. Những nhầm lẫn thường gặp

**Memory limit là lượng RAM đã cấp cho container.** Limit là ngưỡng, không phải reservation hoặc usage hiện tại.

**CPU 100% luôn có nghĩa container đã dùng hết host CPU.** Một số công cụ tính 100% tương đương một logical CPU; trên host nhiều core, container có thể vượt 100%.

**CPU shares là hard cap.** Shares/weight là trọng số tương đối khi cạnh tranh, không phải quota tuyệt đối.

**CPU usage là số đo tức thời.** cpu.stat usage_usec là bộ đếm tích lũy; cần lấy delta và chia cho thời gian.

**Memory.current bằng heap ứng dụng.** Nó phản ánh memory được cgroup tính, gồm nhiều thành phần ngoài heap.

**docker stats và memory.current phải bằng nhau.** Công cụ có thể áp dụng cách tính working set/cache khác nhau.

**Không đặt limit nghĩa là không bị giới hạn.** Parent cgroup, host capacity và nền tảng vẫn áp dụng ràng buộc.

**memory.high và memory.max có cùng tác dụng.** high là ngưỡng áp lực/reclaim; max là giới hạn cứng.

**Memory reservation bảo đảm RAM.** Reservation là cấu hình mềm theo semantics của runtime, không phải lượng RAM được giữ trước.

**pids.current là số request đang chạy.** Nó đo task/process theo PIDs controller, không đo request hoặc thread pool theo logic ứng dụng.

**I/O usage thấp nghĩa là storage không có vấn đề.** Throughput thấp vẫn có thể đi kèm latency cao hoặc IOPS bị giới hạn.

**Chỉ cần đọc cấu hình Docker là đủ.** Cần đối chiếu cgroup runtime và parent hierarchy khi xác minh giới hạn hiệu lực.

## 15. Quy trình điều tra usage và limit

Khi một container có hiệu năng bất thường, thực hiện theo thứ tự:

1. Xác định container, service và thời điểm bắt đầu có vấn đề.
2. Thu thập docker stats trong nhiều khoảng thời gian, không chỉ một ảnh chụp.
3. Đọc cấu hình limit bằng docker inspect.
4. Xác định cgroup version và cgroup path.
5. Đọc usage và limit từ controller tương ứng.
6. Tính delta cho bộ đếm tích lũy như CPU usage và I/O bytes.
7. Đọc event counter như cpu throttling, memory high/max/OOM.
8. So sánh với latency, throughput, error rate và restart.
9. Kiểm tra parent cgroup và mức sử dụng của host.
10. Xác định nguyên nhân thuộc sizing, concurrency, leak, contention hay giới hạn cấu hình.
11. Thay đổi một nhóm tham số có chủ đích và đo lại.
12. Ghi nhận metric, đơn vị, khoảng đo và nguồn để có thể so sánh lần sau.

Không tăng tất cả limit cùng lúc. Nếu thay CPU, memory và I/O cùng một lần, sẽ khó xác định thay đổi nào giải quyết vấn đề và có thể làm host quá tải.

## 16. Bài thực hành: so sánh usage với limit

Bài thực hành dùng một container Alpine chạy lệnh tạo tải nhẹ. Mục tiêu là quan sát sự khác nhau giữa giá trị cấu hình và giá trị sử dụng. Kết quả phụ thuộc host, kernel, cgroup version và số CPU sẵn có.

### 16.1. Tạo container có giới hạn

~~~bash
docker run -d \
  --name resource-lab \
  --cpus=1 \
  --memory=256m \
  --pids-limit=128 \
  alpine:3.20 \
  sh -c 'while true; do :; done'
~~~

Container được cấu hình quota tương đương 1 CPU core, memory limit 256 MiB và giới hạn 128 task. Những con số này là giới hạn, không phải mức sử dụng đã phát sinh.

### 16.2. Quan sát usage

~~~bash
docker stats resource-lab
docker top resource-lab
~~~

CPU usage có thể tăng gần mức một core vì vòng lặp đang tiêu thụ CPU. Memory có thể thấp vì lệnh không cấp phát nhiều bộ nhớ. PIDs thấp vì container chỉ có ít task.

### 16.3. Đọc cấu hình limit

~~~bash
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' resource-lab
~~~

Giá trị inspect cho biết cấu hình Docker được lưu cho container. So sánh với số đo docker stats để thấy cấu hình và usage là hai loại thông tin khác nhau.

### 16.4. Đọc cgroup nếu được phép

Trên Linux với cgroup v2 và mount phù hợp:

~~~bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Nếu các file không có hoặc số liệu không khớp, xác định cgroup namespace, cgroup version và đường dẫn thực tế trên host. Không kết luận rằng Docker không áp dụng limit chỉ vì container không nhìn thấy file.

### 16.5. Dừng và dọn lab

~~~bash
docker rm -f resource-lab
~~~

Container lab được xóa sau khi hoàn thành. Không cần volume riêng cho bài thực hành này.

## 17. Checklist đọc tài nguyên container

- [ ] Đã xác định metric là usage hiện tại, bộ đếm tích lũy hay giới hạn cấu hình.
- [ ] Đã ghi đơn vị và khoảng thời gian đo.
- [ ] Đã phân biệt giới hạn cgroup với năng lực toàn host.
- [ ] Đã xác định cgroup v1 hay v2.
- [ ] Đã kiểm tra parent cgroup nếu cần xác định giới hạn hiệu lực.
- [ ] CPU usage được tính từ delta counter khi cần tỷ lệ theo thời gian.
- [ ] Đã phân biệt cpu.max, cpu.weight và cpuset.
- [ ] Memory.current được so với memory.max cùng đơn vị.
- [ ] Đã kiểm tra memory.high, memory.stat và memory.events khi có áp lực.
- [ ] Đã phân biệt memory hard limit, reservation và swap.
- [ ] PIDs usage được so với pids.max, không nhầm với request count.
- [ ] I/O rate được tính từ delta io.stat và so đúng thiết bị/hướng.
- [ ] Đã phân biệt I/O weight với io.max.
- [ ] Đã đối chiếu docker stats với cgroup metric và hiểu khác biệt cách tính.
- [ ] Đã kiểm tra throttling, reclaim, OOM và event counters.
- [ ] Đã kết hợp tài nguyên với latency, throughput, error rate và restart.
- [ ] Mọi thay đổi limit đều có phép đo trước/sau và lý do rõ ràng.

## 18. Kết luận

Mức sử dụng hiện tại cho biết container đang tiêu thụ bao nhiêu tài nguyên; giới hạn được cấu hình cho biết cgroup hoặc runtime cho phép container sử dụng tới đâu và theo cơ chế nào. CPU usage là thời gian tích lũy cần đo theo delta, CPU quota là ngân sách theo period, còn weight chỉ điều chỉnh mức ưu tiên tương đối khi cạnh tranh. Memory current phải được đọc cùng memory.max, memory.high và các event; PIDs current phải so với pids.max; I/O usage cần được tính theo thiết bị và khoảng thời gian rồi so với io.max nếu có.

Để đánh giá chính xác, hãy ghi rõ nguồn metric, đơn vị, phạm vi cgroup và khoảng đo. Đối chiếu docker stats với cgroup files và cấu hình inspect, kiểm tra parent hierarchy cùng các sự kiện throttling, reclaim hoặc OOM. Khi hiểu đúng usage và limit, người vận hành có thể phân biệt workload thực sự thiếu tài nguyên với cấu hình chưa hợp lý, đồng thời điều chỉnh container mà không gây quá tải cho host.
