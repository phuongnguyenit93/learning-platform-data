# Đo CPU, bộ nhớ, network I/O và block I/O bằng docker stats

Trong chương **Quan sát trạng thái, log và dấu vết vận hành**, lệnh `docker stats` cung cấp cái nhìn nhanh về tài nguyên mà container đang sử dụng. Lệnh hiển thị CPU, memory, network I/O, block I/O và số process/task. Đây là điểm bắt đầu hữu ích khi cần xác định container nào đang tiêu thụ nhiều tài nguyên hoặc có dấu hiệu bất thường.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, container chạy các tiến trình được cô lập bằng namespaces và được theo dõi, giới hạn bằng cgroups. `docker stats` trình bày số liệu runtime theo cách dễ đọc, nhưng mỗi cột có đơn vị và cách tính riêng. CPU % là tỷ lệ sử dụng CPU được tính từ chênh lệch bộ đếm theo thời gian; memory là lượng bộ nhớ đang được tính so với giới hạn hiển thị; network I/O và block I/O là các bộ đếm byte đọc/ghi tích lũy. Muốn biết tốc độ hoặc xu hướng, cần lấy nhiều mẫu và tính chênh lệch.

## 1. docker stats dùng để làm gì?

Lệnh cơ bản:

~~~bash
docker stats
~~~

Docker CLI liên tục cập nhật bảng thống kê cho các container đang chạy. Có thể chỉ định một hoặc nhiều container:

~~~bash
docker stats api
docker stats api database redis
~~~

Kết quả thường có các cột:

| Cột | Ý nghĩa |
|---|---|
| CONTAINER ID | ID rút gọn của container |
| NAME | Tên container |
| CPU % | Mức sử dụng CPU được tính trong khoảng lấy mẫu |
| MEM USAGE / LIMIT | Memory usage và giới hạn hoặc tổng memory khả dụng được hiển thị |
| MEM % | Tỷ lệ memory usage so với mẫu số hiển thị |
| NET I/O | Tổng byte nhận và gửi qua network |
| BLOCK I/O | Tổng byte đọc và ghi qua block device |
| PIDS | Số process/task được tính trong container |

Ví dụ đầu ra minh họa:

~~~text
CONTAINER ID   NAME       CPU %   MEM USAGE / LIMIT   MEM %   NET I/O        BLOCK I/O       PIDS
a1b2c3d4e5f6   api        42.15%  384MiB / 1GiB       37.50%  12.4MB / 8MB   64MB / 20MB     28
b2c3d4e5f6a1   database   18.70%  710MiB / 2GiB       34.67%  4MB / 9MB     1.2GB / 3.4GB  42
~~~

Các giá trị trên chỉ để minh họa cách đọc, không phải benchmark hoặc ngưỡng khuyến nghị. Một mẫu số liệu không cho biết đầy đủ container đang khỏe hay gặp sự cố. Cần so sánh theo thời gian và kết hợp với log, health status, latency, throughput và metric của host.

### 1.1. Chế độ stream và chế độ một lần

Mặc định `docker stats` chạy liên tục và cập nhật số liệu theo từng mẫu. Nhấn Ctrl+C để dừng lệnh theo dõi; thao tác này chỉ dừng client hiển thị, không dừng container.

Để lấy một mẫu rồi kết thúc:

~~~bash
docker stats --no-stream
~~~

Có thể chỉ định container:

~~~bash
docker stats --no-stream api
~~~

Chế độ một lần hữu ích cho script hoặc kiểm tra nhanh. Tuy nhiên, một mẫu không thể hiện xu hướng, tốc độ tăng hoặc biến động theo tải. Với CPU và I/O, việc quan sát nhiều mẫu thường có giá trị hơn.

### 1.2. Hiển thị cả container đã dừng

Mặc định lệnh hiển thị các container đang chạy. Dùng `--all` hoặc `-a` để yêu cầu hiển thị cả container đã dừng:

~~~bash
docker stats --all
~~~

Container đã dừng không còn phát sinh usage mới; các cột có thể rỗng hoặc không có số liệu hoạt động như container đang chạy. Khi điều tra, cần phân biệt container exited với container đang chạy nhưng không tạo tải.

### 1.3. Không nhầm stats với cấu hình limit

`docker stats` chủ yếu trả lời câu hỏi container đang sử dụng tài nguyên như thế nào. Nó không thay thế việc kiểm tra cấu hình CPU, memory, PID hoặc I/O limit.

Ví dụ memory đang dùng 300 MiB và cột limit hiển thị 1 GiB không có nghĩa container đã được cấp phát trước 1 GiB RAM. Limit là ranh giới cấu hình; usage là lượng đang được sử dụng. Có thể dùng `docker inspect` và cgroup metrics để xác minh giới hạn được cấu hình và giới hạn hiệu lực.

## 2. Đo CPU bằng CPU %

Cột CPU % thể hiện mức tiêu thụ CPU của container. Docker tính phần trăm dựa trên chênh lệch CPU time giữa các mẫu và thời gian CPU của hệ thống trong cùng khoảng đo, có điều chỉnh theo số CPU logic đang hoạt động.

CPU usage không phải một bộ đếm phần trăm tích lũy. Nó là giá trị được tính từ hai mẫu thống kê. Khi workload thay đổi nhanh, CPU % cũng có thể tăng giảm theo từng khoảng lấy mẫu.

### 2.1. Cách đọc CPU %

Ví dụ:

~~~text
NAME      CPU %
api       75.00%
worker   180.00%
~~~

Có thể hiểu:

- `api` đang tiêu thụ tương đương khoảng 0,75 logical CPU trong khoảng lấy mẫu.
- `worker` đang tiêu thụ tương đương khoảng 1,8 logical CPU trong khoảng lấy mẫu.

Trên hệ thống nhiều CPU, CPU % có thể vượt 100%. Điều đó không nhất thiết là lỗi: container có thể chạy nhiều thread trên nhiều logical CPU cùng lúc. Mức 100% thường tương đương một logical CPU được sử dụng đầy đủ theo cách hiển thị của Docker CLI; 200% tương đương khoảng hai logical CPU.

Cách diễn giải phần trăm cần gắn với nền tảng và công cụ đang hiển thị. Không so sánh trực tiếp CPU % của Docker với một dashboard khác nếu dashboard đó chuẩn hóa theo tổng số core hoặc áp dụng công thức khác.

### 2.2. CPU usage không phải CPU limit

Giả sử container có quota tương đương 2 CPU core:

~~~bash
docker run -d \
  --name api \
  --cpus=2 \
  example/api:1.0
~~~

Container có thể dùng 0,2 core khi tải thấp, 1 core khi tải vừa hoặc tiến gần 2 core khi tải cao. Giới hạn 2 core không có nghĩa Docker giữ sẵn hai core cho container.

Nếu container không đặt quota cứng, CPU % vẫn có thể tăng khi workload dùng nhiều CPU. Container vẫn chịu cạnh tranh với các workload khác và ràng buộc ở parent cgroup hoặc host.

### 2.3. CPU quota, CPU weight và cpuset khác nhau

Ba cơ chế thường bị nhầm:

- **CPU quota** giới hạn thời gian CPU được dùng trong một period. Docker có thể cấu hình bằng `--cpus`, `--cpu-quota` và `--cpu-period`.
- **CPU weight/shares** điều chỉnh tỷ lệ tương đối khi các cgroup cạnh tranh CPU. Nó không phải hard cap cố định.
- **cpuset** giới hạn tập CPU mà container được phép chạy, nhưng không tự nó quy định tổng thời gian CPU được dùng trong mỗi period.

Ví dụ:

~~~bash
docker run -d \
  --name worker \
  --cpus=1.5 \
  --cpu-shares=512 \
  --cpuset-cpus=0-3 \
  example/worker:1.0
~~~

Trong cấu hình này, quota tương đương 1,5 core là ràng buộc CPU cứng; shares là trọng số tương đối; cpuset cho phép chạy trên CPU 0 đến 3 nếu host và runtime hỗ trợ cấu hình đó.

CPU % cao nhưng vẫn thấp hơn quota có thể là hoạt động bình thường. Nếu CPU % chạm trần và latency tăng, cần kiểm tra throttling, số thread runnable và tải của host.

### 2.4. CPU throttling và triệu chứng

Khi cgroup dùng hết quota trong một period, kernel có thể throttle tiến trình cho tới chu kỳ tiếp theo. Dấu hiệu thường gặp:

- CPU % tiến gần mức quota cho phép.
- Latency tăng khi tải đồng thời cao.
- Request queue hoặc thời gian chờ xử lý tăng.
- Các bộ đếm throttling trong cgroup tăng.

`docker stats` không trình bày đầy đủ mọi bộ đếm throttling. Trên Linux cgroup v2, có thể đọc `cpu.stat` trong cgroup tương ứng; các trường như `nr_throttled` và `throttled_usec` giúp điều tra. Trên cgroup v1, tên file và trường có thể khác.

Không tăng CPU limit chỉ vì CPU % cao. Hãy xem workload có cần thêm năng lực CPU không, hay vấn đề nằm ở lock contention, I/O wait, dependency chậm hoặc thuật toán tốn CPU.

## 3. Đo memory bằng MEM USAGE / LIMIT

Cột `MEM USAGE / LIMIT` hiển thị memory usage và giới hạn hoặc tổng memory khả dụng được Docker báo cáo cho container.

Ví dụ:

~~~text
NAME       MEM USAGE / LIMIT
api        384MiB / 1GiB
database   710MiB / 2GiB
~~~

Container api đang sử dụng khoảng 384 MiB so với mẫu số 1 GiB. Container database đang dùng khoảng 710 MiB so với 2 GiB.

Memory usage có thể gồm nhiều loại bộ nhớ được tính vào cgroup, không chỉ heap của ứng dụng. Nó có thể liên quan tới anonymous memory, page cache, tmpfs và các thành phần khác tùy kernel và cách tính của Docker.

### 3.1. MEM % là tỷ lệ so với limit hiển thị

Nếu usage là 384 MiB và limit là 1 GiB:

~~~text
1 GiB = 1024 MiB
MEM % = 384 / 1024 x 100 = 37.5%
~~~

MEM % giúp so sánh nhanh usage với mẫu số Docker hiển thị. Tuy nhiên, phải hiểu mẫu số đó là gì. Nếu container không có memory limit riêng, Docker có thể hiển thị tổng memory khả dụng của host hoặc môi trường Linux VM. Đây không phải cam kết rằng container được dành riêng lượng RAM đó.

Trên Docker Desktop, Linux container chạy trong Linux VM do Docker Desktop quản lý. Memory khả dụng và giới hạn hiệu lực phụ thuộc cấu hình tài nguyên của VM cùng giới hạn container.

### 3.2. Memory usage không đồng nghĩa heap

Một ứng dụng Java có thể có heap 256 MiB nhưng memory usage của container cao hơn vì còn có:

- Metaspace và code cache.
- Thread stack.
- Direct buffer và native allocation.
- Shared library và memory mapping.
- Page cache và dữ liệu file-backed.
- tmpfs và shared memory.
- Bộ nhớ kernel được tính vào cgroup theo cấu hình kernel.

Tương tự, tiến trình Node.js hoặc Python có thể dùng native memory ngoài heap hoặc object heap mà runtime báo cáo.

Nếu dashboard chỉ đo heap mà `docker stats` báo memory cao, cần so sánh đúng loại metric. Không kết luận ứng dụng rò rỉ heap chỉ từ MEM USAGE.

### 3.3. Cách tính memory trên Linux và Windows

Trên Linux, Docker CLI thường điều chỉnh số memory hiển thị bằng cách trừ phần cache được xem là có thể thu hồi. Với cgroup v1, phép tính có thể dùng `total_inactive_file`; với cgroup v2, dùng `inactive_file`. Vì vậy, giá trị `MEM USAGE` trong `docker stats` có thể thấp hơn `memory.current` đọc trực tiếp từ cgroup.

Trên Windows, cách hiển thị memory không áp dụng cùng phép trừ cache như Linux. Khi so sánh số liệu giữa Linux container và Windows container, cần kiểm tra hệ điều hành và nguồn metric.

### 3.4. Memory limit và OOM

Nếu container chạm memory limit, kernel có thể thu hồi memory có thể thu hồi hoặc kích hoạt OOM handling khi không thể đáp ứng yêu cầu cấp phát. Tiến trình có thể bị kết thúc và container có thể thoát tùy tình huống.

Một mẫu MEM % thấp không bảo đảm không có OOM trong giờ cao điểm. Hãy theo dõi:

- Memory usage theo thời gian.
- Mức tăng của usage trong giờ cao điểm.
- Trạng thái OOMKilled trong `docker inspect`.
- Restart count và exit code.
- Cgroup `memory.events` trên Linux cgroup v2.
- Heap, native memory, tmpfs và concurrency của ứng dụng.

Ví dụ kiểm tra trạng thái:

~~~bash
docker inspect --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} RestartCount={{.RestartCount}}' api
~~~

Nếu OOM xảy ra, cần xác định thành phần memory tăng và workload tại thời điểm đó. Tăng limit mà không tìm nguyên nhân có thể chỉ trì hoãn lỗi hoặc làm host thiếu RAM.

## 4. Đo network I/O bằng NET I/O

Cột `NET I/O` hiển thị tổng byte nhận và gửi qua network của container. Thông thường hai số có thứ tự:

~~~text
RX / TX
~~~

- **RX (received):** dữ liệu container nhận.
- **TX (transmitted):** dữ liệu container gửi.

Ví dụ:

~~~text
NAME       NET I/O
api        120MB / 85MB
database   18MB / 42MB
~~~

Container api đã nhận khoảng 120 MB và gửi khoảng 85 MB theo bộ đếm được hiển thị. Đây là lượng dữ liệu tích lũy trong vòng đời thống kê của container, không phải tốc độ MB/s tại đúng thời điểm đọc.

### 4.1. NET I/O không phải bandwidth hiện tại

Nếu NET I/O tăng từ 100 MB lên 160 MB trong 10 giây, tốc độ nhận trung bình trong khoảng đó là:

~~~text
(160 MB - 100 MB) / 10 s = 6 MB/s
~~~

Để tính tốc độ, cần ghi lại hai mẫu ở hai thời điểm. Một mẫu duy nhất chỉ cho biết tổng byte đã truyền, không cho biết tốc độ hiện tại.

Khi lấy mẫu, giữ cùng một container instance. Nếu container bị recreate giữa hai lần đọc, bộ đếm có thể bắt đầu lại và phép tính delta sẽ sai hoặc âm.

### 4.2. Network I/O không cho biết latency hoặc lỗi ứng dụng

NET I/O cao có thể là tải bình thường nếu API phục vụ nhiều request hoặc truyền file lớn. NET I/O thấp cũng có thể xuất hiện khi request bị treo do dependency, DNS hoặc timeout.

Để hiểu network behavior, kết hợp:

- RX/TX rate.
- Request rate và response size.
- Connection count.
- TCP retransmission và socket state ở host.
- HTTP latency, error rate và timeout.
- Metric của load balancer hoặc network plugin.

`docker stats` không cung cấp đầy đủ packet loss, RTT, retransmission, DNS latency hoặc số request đang xử lý.

### 4.3. Container cần network interface nào?

Network I/O được tổng hợp từ các interface mà Docker/runtime thống kê cho container. Với container tham gia nhiều network, số liệu có thể phản ánh traffic qua nhiều interface. Không nên coi NET I/O là số liệu của một endpoint hoặc một service cụ thể nếu container có nhiều luồng giao tiếp.

Với host network mode hoặc nền tảng khác biệt, cách quy thuộc traffic có thể khác. Cần xác minh semantics trên hệ điều hành và network mode đang chạy.

## 5. Đo block I/O bằng BLOCK I/O

Cột `BLOCK I/O` hiển thị số byte đọc và ghi qua block device được thống kê cho container. Thứ tự thường là:

~~~text
READ / WRITE
~~~

Ví dụ:

~~~text
NAME       BLOCK I/O
api        64MB / 20MB
database   1.2GB / 3.4GB
~~~

Database đã phát sinh lượng đọc và ghi lớn hơn API trong khoảng vòng đời bộ đếm được hiển thị. Điều đó có thể phù hợp với workload database, nhưng cần xem thêm latency và số operation để đánh giá.

### 5.1. Block I/O là byte tích lũy, không phải dung lượng volume

BLOCK I/O không phải dung lượng dữ liệu đang chiếm trên volume. Nó cũng không phải kích thước image hoặc writable layer.

Phân biệt:

- **BLOCK I/O:** byte đọc/ghi qua block device theo thống kê của runtime/cgroup.
- **Volume usage:** dung lượng file hiện đang chiếm trên volume.
- **Image size:** dung lượng các layer image.
- **Filesystem usage:** dung lượng đã dùng và còn trống trên filesystem.
- **I/O latency:** thời gian chờ hoàn tất thao tác đọc/ghi.

Một database có thể đọc đi đọc lại cùng một file nhiều lần, làm BLOCK I/O tăng lớn trong khi dung lượng volume không đổi. Ngược lại, volume có thể đầy nhưng I/O trong khoảng vừa đo thấp.

### 5.2. Tính tốc độ đọc/ghi từ delta

Giả sử BLOCK I/O ghi nhận:

- Mẫu đầu: Read 200 MB, Write 80 MB.
- Mẫu sau 10 giây: Read 260 MB, Write 110 MB.

Khi đó:

~~~text
Read rate  = (260 - 200) MB / 10 s = 6 MB/s
Write rate = (110 - 80) MB / 10 s = 3 MB/s
~~~

Đây là tốc độ trung bình trong khoảng đo, không phải peak IOPS hay latency. Nếu cần IOPS, cần số operation; nếu cần latency, cần metric ở tầng block device hoặc storage system.

### 5.3. Không phải mọi storage đều được biểu diễn như nhau

Container có thể ghi vào writable layer, named volume, bind mount hoặc storage driver khác. Số liệu block I/O phụ thuộc kernel, cgroup controller, filesystem, storage driver và cách runtime quy thuộc I/O.

Một số môi trường hoặc loại storage có thể không cung cấp số liệu giống nhau. Docker Desktop còn có lớp Linux VM và chia sẻ filesystem với host; số liệu bên trong VM không nhất thiết tương đương bộ đếm đĩa vật lý trên Windows hoặc macOS.

Khi cần phân tích sâu, kết hợp `docker stats` với `iostat`, metric của host, volume driver hoặc hệ thống lưu trữ. Không suy ra latency hoặc IOPS chỉ từ BLOCK I/O.

## 6. PIDS: số process/task của container

Cột PIDS hiển thị số process/task được tính trong container. Trên Linux, số này có thể bao gồm thread, không chỉ process nhìn thấy trong một danh sách đơn giản.

Ví dụ:

~~~text
NAME       PIDS
api        28
worker     96
database   42
~~~

PIDS cao có thể do nhiều worker, thread pool hoặc process con. Nó không phải số request đang xử lý và không trực tiếp thể hiện CPU usage.

Nếu PIDS tăng liên tục, cần điều tra process/thread leak, worker pool không giới hạn hoặc tiến trình con không được thu hồi. Có thể so sánh với giới hạn PIDs đã cấu hình:

~~~bash
docker inspect --format 'PidsLimit={{.HostConfig.PidsLimit}}' worker
~~~

Trên Linux cgroup v2, `pids.current` và `pids.max` cung cấp số task hiện tại và giới hạn của cgroup tương ứng. Một giới hạn 0 hoặc không đặt trong cấu hình Docker không đồng nghĩa hệ thống không có ràng buộc ở parent cgroup.

## 7. Lấy mẫu và tính tốc độ đúng cách

CPU %, memory usage, network I/O và block I/O có cách đo khác nhau. Cần phân biệt:

| Cột | Bản chất | Cần lấy nhiều mẫu? |
|---|---|---|
| CPU % | Mức sử dụng được tính từ chênh lệch CPU time | Docker tính từ mẫu liên tiếp; cần quan sát theo thời gian để thấy xu hướng |
| Memory | Mức sử dụng tại thời điểm lấy mẫu | Một mẫu cho biết trạng thái hiện tại; nhiều mẫu cho biết xu hướng |
| NET I/O | Byte RX/TX tích lũy | Có, nếu muốn tính tốc độ |
| BLOCK I/O | Byte read/write tích lũy | Có, nếu muốn tính tốc độ |
| PIDS | Số task hiện tại | Có, nếu muốn theo dõi tăng/giảm |

### 7.1. Dùng khoảng lấy mẫu phù hợp

Ví dụ theo dõi liên tục:

~~~bash
docker stats api
~~~

Nếu cần ghi nhận một số mẫu theo lịch, có thể dùng lệnh một lần và để hệ thống giám sát gọi định kỳ:

~~~bash
docker stats --no-stream api
~~~

Khoảng lấy mẫu phải phù hợp với mục tiêu:

- Vài giây để quan sát burst hoặc kiểm tra tương tác.
- Hàng chục giây hoặc vài phút để quan sát xu hướng ngắn hạn.
- Khoảng dài hơn để theo dõi workload nền, nhưng cần lưu ý peak ngắn có thể bị bỏ lỡ.

Đối với production, nên dùng hệ thống metrics có timestamp và retention thay vì dựa vào terminal mở liên tục.

### 7.2. Công thức tốc độ network và block I/O

Với bộ đếm byte tích lũy:

~~~text
Rate (bytes/second) = (counter_2 - counter_1) / (time_2 - time_1)
~~~

Đổi sang MiB/s:

~~~text
MiB/s = Rate (bytes/second) / 1,048,576
~~~

Đảm bảo hai mẫu thuộc cùng container instance và cùng metric. Nếu container restart hoặc recreate giữa hai mẫu, đánh dấu chuỗi đo bị gián đoạn và bắt đầu baseline mới.

### 7.3. Bộ đếm reset và container lifecycle

Bộ đếm NET I/O và BLOCK I/O gắn với container/runtime statistics. Khi container được xóa rồi tạo lại, ID mới có thể bắt đầu bộ đếm từ đầu. Nếu chỉ theo dõi tên container, có thể nhầm một instance mới với instance cũ.

Khi lưu metrics, nên gắn container ID, service name, image digest, host và timestamp. Tên container có thể được tái sử dụng; ID giúp phân biệt vòng đời từng instance.

## 8. Tùy chỉnh output bằng --format

Docker hỗ trợ Go template để chỉ hiển thị các cột cần thiết. Ví dụ:

~~~bash
docker stats --no-stream \
  --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}"
~~~

Có thể hiển thị dạng gọn:

~~~bash
docker stats --no-stream \
  --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"
~~~

Một số placeholder thường dùng:

| Placeholder | Nội dung |
|---|---|
| `{{.Container}}` | Container ID hoặc định danh container |
| `{{.Name}}` | Tên container |
| `{{.ID}}` | Container ID |
| `{{.CPUPerc}}` | CPU percentage |
| `{{.MemUsage}}` | Memory usage và limit |
| `{{.MemPerc}}` | Memory percentage |
| `{{.NetIO}}` | Network I/O |
| `{{.BlockIO}}` | Block I/O |
| `{{.PIDs}}` | Số process/task |

Định dạng cụ thể phụ thuộc phiên bản Docker CLI. Có thể dùng `docker stats --format '{{json .}}' --no-stream` để nhận object JSON cho từng container nếu phiên bản hỗ trợ placeholder JSON. Kiểm tra bằng `docker stats --help` khi triển khai script tự động.

### 8.1. Dùng output có cấu trúc cho automation

Output dạng bảng thuận tiện cho người đọc nhưng không lý tưởng để parse vì đơn vị và khoảng trắng có thể thay đổi. Với automation, ưu tiên định dạng JSON hoặc lấy metrics từ Docker API/Prometheus exporter có schema rõ ràng.

Không viết parser phụ thuộc vào vị trí cột cố định hoặc chuỗi như MB, MiB nếu có thể lấy số liệu thô có đơn vị xác định.

### 8.2. Theo dõi nhiều container

Có thể xem toàn bộ container đang chạy:

~~~bash
docker stats
~~~

Hoặc lọc danh sách trước rồi truyền tên/ID cụ thể. Khi một host chạy nhiều project, cần gắn tên service, project và môi trường để biết container nào thuộc workload nào.

## 9. Dùng docker compose stats

Với ứng dụng được quản lý bằng Compose, có thể dùng:

~~~bash
docker compose stats
~~~

Lệnh này hiển thị thống kê tài nguyên của các container thuộc project Compose. Có thể chỉ định service hoặc dùng các tùy chọn được hỗ trợ bởi phiên bản Compose, ví dụ chế độ một lần hoặc format output.

Ví dụ:

~~~bash
docker compose stats api database
~~~

Nếu cần kiểm tra container thực tế, có thể lấy tên/ID bằng:

~~~bash
docker compose ps
~~~

Sau đó dùng `docker stats` với ID hoặc tên container. Điều này hữu ích khi một service có nhiều replica hoặc container được tạo lại.

Không nhầm tên service Compose với container ID. Một service có thể có nhiều container khi scale; mỗi container có usage riêng.

## 10. So sánh usage với giới hạn cấu hình

`docker stats` hiển thị usage và một số giới hạn liên quan, nhưng khi cần xác minh cấu hình hãy dùng inspect và cgroup.

### 10.1. Xem giới hạn CPU

~~~bash
docker inspect --format 'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} CpuShares={{.HostConfig.CpuShares}} CpusetCpus={{.HostConfig.CpusetCpus}}' api
~~~

Các trường này cho biết cấu hình CPU được lưu trong Docker. Giá trị không đặt hoặc 0 có ý nghĩa tùy trường; cần đối chiếu với cấu hình runtime và cgroup trên host.

### 10.2. Xem giới hạn memory và swap

~~~bash
docker inspect --format 'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} MemoryReservation={{.HostConfig.MemoryReservation}}' api
~~~

Trong Docker, `MemorySwap` thường là tổng giới hạn memory cộng swap, không phải riêng lượng swap. Nếu cần đánh giá áp lực memory, xem thêm `memory.current`, `memory.max`, `memory.events` trên cgroup v2 hoặc file tương ứng của cgroup v1.

### 10.3. Xem giới hạn PIDs

~~~bash
docker inspect --format 'PidsLimit={{.HostConfig.PidsLimit}}' api
~~~

Trên cgroup v2, so sánh với:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đường dẫn cgroup nhìn từ container có thể khác do cgroup namespace và mount. Nếu không truy cập được, người vận hành Linux host có thể xác định PID và cgroup path để đọc đúng file.

### 10.4. Xác minh cgroup v2

Các file thường gặp:

| Controller | Usage hoặc bộ đếm | Limit hoặc điều khiển |
|---|---|---|
| CPU | `cpu.stat` | `cpu.max`, `cpu.weight`, `cpuset.cpus` |
| Memory | `memory.current`, `memory.stat`, `memory.events` | `memory.max`, `memory.high`, `memory.swap.max` |
| PIDs | `pids.current` | `pids.max` |
| I/O | `io.stat` | `io.max`, trọng số I/O nếu được bật |

Không phải host nào cũng dùng cgroup v2. Cgroup v1 có cấu trúc và tên file khác. Nếu container không thấy file cgroup, không kết luận rằng Docker không áp dụng limit; hãy kiểm tra phiên bản cgroup và vị trí hierarchy.

## 11. Những giới hạn của docker stats

`docker stats` hữu ích cho kiểm tra nhanh nhưng không phải hệ thống quan sát đầy đủ.

Nó không cung cấp trực tiếp:

- CPU throttling chi tiết trong mọi phiên bản.
- Memory breakdown đầy đủ theo heap, native memory, page cache và tmpfs.
- Network latency, packet loss, retransmission hoặc DNS timing.
- Block I/O latency, queue depth và đầy đủ IOPS.
- Per-request latency, throughput và error rate.
- Chi tiết dependency như database query time hoặc cache hit ratio.
- Lịch sử dài hạn nếu không có hệ thống thu thập và lưu trữ metrics.

Ngoài ra:

- Số liệu phụ thuộc kernel, cgroup version, Docker Engine và OS.
- Docker Desktop có lớp Linux VM đối với Linux container.
- Container restart hoặc recreate có thể làm bộ đếm tích lũy reset.
- Nhiều công cụ áp dụng cách tính memory khác nhau.
- Container tham gia nhiều network hoặc dùng host network có thể có semantics network khác.
- I/O qua volume, overlay filesystem và storage driver có thể được quy thuộc khác nhau.

Vì vậy, hãy dùng `docker stats` để phát hiện dấu hiệu và định hướng điều tra, sau đó dùng công cụ chuyên sâu đúng tầng.

## 12. Kết hợp với công cụ quan sát khác

### 12.1. docker inspect

Dùng để xem cấu hình, trạng thái, restart count, OOMKilled, network và mount. Ví dụ:

~~~bash
docker inspect --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}' api
~~~

Inspect phản ánh metadata của container; nó không thay thế metrics time-series.

### 12.2. docker top

~~~bash
docker top api
~~~

Dùng để xem process đang chạy trong container. Nếu CPU cao, có thể xác định process nào đang tồn tại rồi điều tra ứng dụng hoặc thread. Kết quả không thay thế profiler.

### 12.3. docker logs

~~~bash
docker logs --since 10m --tail 200 api
~~~

Log giúp liên hệ thời điểm CPU/memory tăng với request, lỗi, retry, garbage collection hoặc hoạt động nền. Không ghi secret hoặc dữ liệu nhạy cảm vào log.

### 12.4. Công cụ trên Linux host

Tùy nhu cầu, có thể dùng:

- `top` hoặc `htop` để xem process và CPU/memory.
- `iostat` để xem throughput, IOPS và thời gian chờ block device.
- `vmstat` để xem memory, swap, runnable process và I/O wait.
- `ss` để xem socket và kết nối.
- cgroup files để đọc usage, limit và event.
- Prometheus và exporter phù hợp để lưu metrics theo thời gian.

Không phải công cụ nào cũng có trong runtime image. Có thể chạy công cụ trên host hoặc trong container debug riêng, không cần thêm package debug vào image production.

### 12.5. Dashboard và alert

Trong production, thu thập metrics định kỳ và gắn nhãn theo service, environment, host, container ID và image version. Alert nên dựa trên ngưỡng cùng thời gian duy trì, không chỉ một mẫu spike.

Ví dụ các tín hiệu cần theo dõi:

- CPU usage cao kéo dài kèm throttling và latency tăng.
- Memory tiến gần limit trong nhiều mẫu hoặc OOM event xuất hiện.
- NET I/O tăng bất thường cùng request rate hoặc egress.
- BLOCK I/O tăng cùng latency storage.
- PIDS tăng liên tục hoặc tiến gần pids.max.
- Container restart hoặc health status chuyển unhealthy.

Ngưỡng cần được thiết kế theo baseline và SLO của workload. Không áp dụng một ngưỡng CPU hoặc memory chung cho mọi service.

## 13. Quy trình điều tra theo từng cột

Khi một container có dấu hiệu bất thường, thực hiện theo thứ tự:

1. Xác định đúng container ID, service và thời điểm xảy ra.
2. Lấy nhiều mẫu `docker stats` để xem xu hướng.
3. Kiểm tra container state, restart count và OOMKilled bằng inspect.
4. Xác định cột nào bất thường: CPU, memory, NET I/O, BLOCK I/O hay PIDS.
5. Kiểm tra giới hạn cấu hình và cgroup tương ứng.
6. Kết hợp log, process list và metric ứng dụng.
7. Xem metric host để phát hiện contention hoặc thiếu tài nguyên toàn máy.
8. Xác định nguyên nhân ở ứng dụng, dependency, storage, network hay sizing.
9. Thay đổi một tham số có chủ đích và đo lại.
10. Ghi nhận mẫu đo, khoảng thời gian, đơn vị và container ID.

### 13.1. CPU cao

- Kiểm tra CPU % theo nhiều mẫu.
- Xem quota và throttling.
- Xác định process bằng docker top.
- Đối chiếu request rate, queue và latency.
- Dùng profiler hoặc trace nếu cần tìm đoạn code tiêu thụ CPU.

### 13.2. Memory cao

- Xem MEM USAGE/LIMIT và xu hướng.
- Kiểm tra OOMKilled, restart count và memory events.
- Phân biệt heap, native memory, page cache và tmpfs.
- Xem concurrency, cache policy và file tạm.
- Không tăng memory limit trước khi hiểu nguyên nhân.

### 13.3. Network I/O cao hoặc thấp bất thường

- Tính RX/TX rate từ hai mẫu.
- So với request rate và kích thước payload.
- Kiểm tra network mode, interface và service dependency.
- Xem socket, timeout, retransmission và error rate bằng công cụ phù hợp.

### 13.4. Block I/O cao

- Tính read/write rate từ delta.
- Xác định workload đọc/ghi nhiều.
- Kiểm tra storage latency, IOPS và queue depth trên host.
- Phân biệt byte I/O với dung lượng volume.
- Kiểm tra database checkpoint, log flush, cache miss hoặc batch job.

### 13.5. PIDS tăng

- So sánh số task theo thời gian.
- Kiểm tra pids.max.
- Xem process tree và thread pool.
- Tìm process con không được thu hồi hoặc thread leak.

## 14. Bài thực hành: quan sát CPU, memory và I/O

Bài thực hành tạo một số container lab để quan sát các cột khác nhau. Các lệnh có thể tiêu thụ tài nguyên trong thời gian ngắn; chạy trên môi trường thử nghiệm và dọn container sau khi hoàn thành.

### 14.1. Tạo container tạo tải CPU

~~~bash
docker run -d \
  --name stats-cpu \
  --cpus=0.5 \
  --memory=256m \
  alpine:3.20 \
  sh -c 'while :; do :; done'
~~~

Quan sát:

~~~bash
docker stats stats-cpu
~~~

CPU % có thể tiến gần mức nửa logical CPU do quota 0,5 core. Giá trị cụ thể phụ thuộc host và cách lấy mẫu.

### 14.2. Tạo container dùng memory

Dùng Python để cấp phát một vùng memory rồi giữ tiến trình:

~~~bash
docker run -d \
  --name stats-memory \
  --memory=256m \
  python:3.12-slim \
  python -c "import time; data=bytearray(128*1024*1024); time.sleep(600)"
~~~

Quan sát:

~~~bash
docker stats stats-memory
~~~

Memory usage sẽ tăng sau khi tiến trình cấp phát và chạm các trang memory. Không phải toàn bộ byte được yêu cầu cấp phát đều nhất thiết được tính ngay theo cùng một thời điểm nếu hệ điều hành sử dụng lazy allocation.

### 14.3. Tạo block I/O

~~~bash
docker run -d \
  --name stats-block \
  --memory=256m \
  alpine:3.20 \
  sh -c 'dd if=/dev/zero of=/tmp/sample.bin bs=1M count=64 conv=fsync; sleep 600'
~~~

Lệnh ghi file vào filesystem của container rồi chờ. Quan sát:

~~~bash
docker stats stats-block
~~~

BLOCK I/O có thể tăng trong khi file được ghi. Kết quả cụ thể phụ thuộc storage driver, filesystem, cache và host. Sau khi lệnh dd hoàn tất, bộ đếm vẫn giữ tổng byte đã ghi; nó không phải tốc độ ghi hiện tại.

### 14.4. Tạo network I/O giữa hai container

Tạo network lab:

~~~bash
docker network create stats-net
~~~

Chạy web server:

~~~bash
docker run -d \
  --name stats-web \
  --network stats-net \
  nginx:alpine
~~~

Chạy client gửi nhiều request:

~~~bash
docker run -d \
  --name stats-client \
  --network stats-net \
  alpine:3.20 \
  sh -c 'i=0; while [ "$i" -lt 1000 ]; do wget -qO- http://stats-web/ >/dev/null; i=$((i+1)); done; sleep 600'
~~~

Quan sát cả hai container:

~~~bash
docker stats stats-web stats-client
~~~

Client sẽ phát sinh TX/RX, còn web server nhận request và gửi response. NET I/O là tổng byte, nên hãy quan sát sự thay đổi giữa các mẫu nếu muốn ước lượng tốc độ.

### 14.5. Xem toàn bộ lab và dọn tài nguyên

~~~bash
docker stats --no-stream stats-cpu stats-memory stats-block stats-web stats-client
~~~

Dọn container:

~~~bash
docker rm -f stats-cpu stats-memory stats-block stats-web stats-client
docker network rm stats-net
~~~

Nếu một lệnh tạo container thất bại, kiểm tra trạng thái trước khi chạy lại để tránh tạo nhiều container lab trùng tên.

## 15. Những lỗi thường gặp khi đọc docker stats

**Xem NET I/O như MB/s.** Đây là byte tích lũy; cần lấy delta chia thời gian để có tốc độ.

**Xem BLOCK I/O như dung lượng volume.** Đây là byte đọc/ghi qua block device, không phải kích thước file đang lưu.

**Cho rằng CPU % không thể vượt 100%.** Một container có thể sử dụng nhiều logical CPU cùng lúc; CPU % có thể lớn hơn 100.

**Xem CPU % cao là chắc chắn lỗi.** Workload CPU-bound có thể sử dụng nhiều CPU một cách bình thường. Cần đối chiếu latency, throughput và throttling.

**Xem memory limit là RAM được cấp trước.** Limit là ranh giới cgroup, không phải reservation hoặc usage.

**Cho rằng docker stats memory luôn bằng memory.current.** Docker CLI có thể trừ cache có thể thu hồi trên Linux; công cụ khác có cách tính khác.

**Không thấy container đã dừng.** Mặc định stats tập trung container đang chạy; dùng --all để xem phạm vi rộng hơn.

**Tính tốc độ từ hai container instance khác nhau.** Recreate có thể làm bộ đếm reset. Phải đối chiếu container ID.

**Chỉ lấy một mẫu rồi kết luận.** Một mẫu không cho biết xu hướng, burst hoặc thời gian duy trì của vấn đề.

**Cho rằng stats cho biết latency I/O.** BLOCK I/O là byte đọc/ghi, không phải thời gian chờ. Dùng metric storage chuyên sâu để phân tích latency.

**Dùng output bảng để parse trong script.** Đơn vị và format có thể thay đổi. Ưu tiên JSON hoặc API có schema.

**So sánh số liệu Linux container và Windows container mà không xét cách tính.** Cách thống kê memory và I/O phụ thuộc nền tảng. Ghi rõ OS và môi trường runtime.

## 16. Checklist sử dụng docker stats

- [ ] Đã xác định đúng container ID, tên và service.
- [ ] Đã phân biệt chế độ stream với --no-stream.
- [ ] Đã hiểu CPU % được tính từ mẫu theo thời gian và có thể vượt 100%.
- [ ] Đã phân biệt CPU usage với quota, weight và cpuset.
- [ ] Đã hiểu MEM USAGE/LIMIT là usage so với mẫu số hiển thị, không phải RAM cấp trước.
- [ ] Đã lưu ý cách Docker CLI điều chỉnh cache trên Linux và khác biệt Windows.
- [ ] Đã phân biệt NET I/O RX/TX tích lũy với bandwidth.
- [ ] Đã phân biệt BLOCK I/O read/write với dung lượng volume và latency.
- [ ] Đã hiểu PIDS có thể tính cả thread/task và không phải request count.
- [ ] Đã lấy nhiều mẫu khi cần tính tốc độ hoặc theo dõi xu hướng.
- [ ] Đã kiểm tra container ID khi bộ đếm bị reset do recreate.
- [ ] Đã dùng --format hoặc JSON phù hợp cho automation.
- [ ] Đã đối chiếu cấu hình limit bằng docker inspect.
- [ ] Đã dùng cgroup metrics khi cần kiểm tra chi tiết.
- [ ] Đã kết hợp stats với logs, top, inspect và metrics ứng dụng.
- [ ] Đã xét khác biệt Linux, Windows và Docker Desktop.
- [ ] Đã dọn container và network lab sau thực hành.

## 17. Kết luận

`docker stats` là công cụ nhanh để quan sát CPU, memory, network I/O, block I/O và số process/task của container. CPU % được tính từ chênh lệch bộ đếm theo thời gian và có thể vượt 100% khi container sử dụng nhiều logical CPU. Memory usage là số đo tại thời điểm lấy mẫu và phải được hiểu cùng giới hạn hiển thị, cách tính cache và cgroup. NET I/O cùng BLOCK I/O là bộ đếm byte nhận/gửi hoặc đọc/ghi tích lũy, không phải tốc độ hiện tại, dung lượng volume hay latency.

Để điều tra chính xác, hãy lấy nhiều mẫu, giữ đúng container ID, tính delta cho bộ đếm tích lũy và đối chiếu usage với giới hạn cấu hình. Dùng `docker inspect` và cgroup files khi cần kiểm tra sâu, đồng thời kết hợp log, process, metric ứng dụng và host. Khi hiểu đúng ý nghĩa từng cột, `docker stats` giúp phát hiện sớm bất thường và định hướng điều tra mà không nhầm số đo hiện tại với giới hạn tài nguyên.
