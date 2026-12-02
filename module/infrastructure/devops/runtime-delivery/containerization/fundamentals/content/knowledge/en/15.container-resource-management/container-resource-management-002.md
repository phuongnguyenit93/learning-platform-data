# CPU quota, CPU period và giới hạn theo số CPU tương đương

Linux cgroups cho phép giới hạn lượng thời gian CPU mà một nhóm tiến trình được sử dụng. Docker cung cấp các tùy chọn như **--cpus**, **--cpu-period** và **--cpu-quota** để đặt giới hạn này cho container. Hai tham số quota và period tạo thành một ngân sách CPU theo từng khoảng thời gian; lấy quota chia cho period sẽ cho biết giới hạn tương đương với bao nhiêu CPU logic. Hiểu cách tính này giúp đặt giới hạn phù hợp, đọc cấu hình cgroup và nhận biết hiện tượng CPU throttling khi ứng dụng bị giới hạn.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào cơ chế giới hạn CPU bằng CFS bandwidth control, cách Docker ánh xạ cấu hình sang cgroup, cách quy đổi thành số CPU tương đương và cách quan sát tác động lên ứng dụng.

## 1. CPU limit trong container có ý nghĩa gì?

Container dùng chung CPU của host với các tiến trình khác. Nếu một container tiêu thụ CPU quá nhiều, nó có thể làm giảm tài nguyên dành cho các workload còn lại. Cgroups cho phép kernel áp dụng giới hạn hoặc trọng số CPU cho một nhóm tiến trình.

Với CPU quota, kernel cấp cho cgroup một ngân sách thời gian CPU trong mỗi chu kỳ. Khi nhóm tiến trình đã dùng hết ngân sách của chu kỳ hiện tại, các tiến trình runnable trong nhóm bị throttled cho đến khi chu kỳ tiếp theo bắt đầu và ngân sách được làm mới.

Ví dụ, giới hạn 1 CPU tương đương cho phép container sử dụng tổng cộng tối đa khoảng một giây thời gian CPU trong mỗi giây thời gian thực. Giới hạn 0,5 CPU tương đương cho phép tổng cộng khoảng nửa giây CPU trong mỗi giây thực. Nhiều thread có thể cùng tiêu thụ ngân sách đó; quota áp dụng cho cả nhóm, không cấp riêng quota cho từng thread.

CPU limit không phải là cấu hình pin container vào một lõi CPU cụ thể. Nó giới hạn tổng ngân sách CPU, còn scheduler có thể chạy các thread trên những CPU được phép theo affinity và trạng thái của host.

## 2. CPU period và CPU quota

Hai tham số cốt lõi của CFS bandwidth control:

- **CPU period:** độ dài một chu kỳ cấp ngân sách, thường được biểu diễn bằng microsecond (µs).
- **CPU quota:** tổng thời gian CPU mà cgroup được phép sử dụng trong mỗi chu kỳ, cũng tính bằng microsecond.

Giả sử:

- Period = 100.000 µs, tương đương 100 ms.
- Quota = 150.000 µs, tương đương 150 ms CPU time.

Trong mỗi chu kỳ dài 100 ms theo thời gian thực, toàn bộ tiến trình trong cgroup có thể tiêu thụ tổng cộng 150 ms CPU time. Nếu workload chạy song song trên hai CPU, nó có thể tiêu thụ ngân sách nhanh hơn thời gian thực và bị throttled trước khi chu kỳ mới bắt đầu.

Sơ đồ khái quát:

~~~text
Chu kỳ thời gian thực: 100 ms

Ngân sách CPU của cgroup: 150 ms CPU time

Thread A chạy trên CPU 1  ----\
                              +--> tổng CPU time đạt 150 ms
Thread B chạy trên CPU 2  ----/           |
                                          v
                                  hết quota trong kỳ
                                          |
                                          v
                                     throttled
                                          |
                                          v
                              kỳ mới bắt đầu, quota được cấp lại
~~~

Quota là tổng ngân sách CPU time của cgroup trong một period. Nó không phải số millisecond wall-clock mà container được phép chạy liên tục.

## 3. Công thức quy đổi ra số CPU tương đương

Giới hạn CPU tương đương được tính bằng:

**Số CPU tương đương = CPU quota / CPU period**

Hai giá trị phải dùng cùng đơn vị thời gian. Nếu quota và period đều tính bằng microsecond, kết quả là số CPU logic tương đương.

Ví dụ:

| CPU quota | CPU period | Phép tính | Giới hạn tương đương |
|---:|---:|---:|---:|
| 100.000 µs | 100.000 µs | 100.000 / 100.000 | 1 CPU |
| 50.000 µs | 100.000 µs | 50.000 / 100.000 | 0,5 CPU |
| 150.000 µs | 100.000 µs | 150.000 / 100.000 | 1,5 CPU |
| 200.000 µs | 100.000 µs | 200.000 / 100.000 | 2 CPU |
| 250.000 µs | 100.000 µs | 250.000 / 100.000 | 2,5 CPU |
| 100.000 µs | 50.000 µs | 100.000 / 50.000 | 2 CPU |

Ví dụ quota 75.000 µs và period 100.000 µs cho kết quả:

~~~text
75.000 / 100.000 = 0,75 CPU
~~~

Container có ngân sách tương đương 0,75 CPU. Nếu ứng dụng có nhiều thread, các thread chia sẻ tổng ngân sách đó.

## 4. Ví dụ quota và period ảnh hưởng đến thời gian chạy

Với quota 50.000 µs và period 100.000 µs, container có 50 ms CPU time trong mỗi chu kỳ 100 ms.

Nếu chỉ có một thread chạy liên tục trên một CPU, thread có thể chạy khoảng 50 ms rồi bị throttled trong phần còn lại của chu kỳ. Khi chu kỳ tiếp theo bắt đầu, ngân sách được cấp lại.

Nếu hai thread chạy song song trên hai CPU, chúng có thể tiêu thụ tổng cộng 50 ms CPU time trong khoảng 25 ms wall-clock. Khi tổng quota đã hết, cả nhóm có thể bị throttled cho đến chu kỳ mới.

Vì vậy, cùng một giới hạn 0,5 CPU có thể tạo ra biểu hiện khác nhau tùy mức song song của ứng dụng. Một workload nhiều thread có thể chạy nhanh trong một khoảng ngắn rồi bị ngừng tạm thời; workload một thread có thể chạy lâu hơn theo wall-clock trước khi dùng hết quota.

## 5. Đặt giới hạn bằng --cpus

Docker cung cấp tùy chọn **--cpus** để đặt số CPU tương đương trực tiếp:

~~~bash
docker run -d --name api --cpus="1.5" example/api:1.0
~~~

Giá trị 1,5 biểu thị tổng ngân sách CPU tương đương 1,5 CPU. Docker chuyển giá trị này thành cấu hình quota và period phù hợp cho cgroup.

Ví dụ giới hạn nửa CPU:

~~~bash
docker run --rm --cpus="0.5" alpine:3.20 sh -c 'while true; do :; done'
~~~

Ví dụ giới hạn hai CPU:

~~~bash
docker run -d --name batch-worker --cpus="2" example/worker:1.0
~~~

**--cpus** thường là lựa chọn dễ hiểu nhất khi mục tiêu là giới hạn theo số CPU tương đương. Nó giúp người vận hành tránh phải tự tính period và quota trong các cấu hình thông thường.

## 6. Đặt giới hạn bằng --cpu-period và --cpu-quota

Khi cần điều khiển trực tiếp chu kỳ và ngân sách, có thể đặt hai tùy chọn:

~~~bash
docker run -d --name api --cpu-period=100000 --cpu-quota=150000 example/api:1.0
~~~

Phép tính:

~~~text
150.000 / 100.000 = 1,5 CPU
~~~

Ví dụ giới hạn 0,5 CPU:

~~~bash
docker run -d --name report-worker --cpu-period=100000 --cpu-quota=50000 example/worker:1.0
~~~

Nếu chỉ đặt quota mà không thay period, Docker sử dụng period mặc định theo cấu hình/runtime. Khi cần giải thích hoặc đối chiếu giá trị, hãy kiểm tra cả hai tham số thay vì chỉ nhìn quota.

CPU period và quota được biểu diễn bằng microsecond. Không nhầm microsecond với millisecond: 100.000 µs là 100 ms, không phải 100.000 ms.

## 7. Vì sao có thể chọn period khác?

Với cùng tỷ lệ quota/period, giới hạn CPU tương đương có thể giống nhau nhưng nhịp cấp lại ngân sách khác nhau.

| Quota | Period | CPU tương đương |
|---:|---:|---:|
| 50.000 µs | 100.000 µs | 0,5 |
| 25.000 µs | 50.000 µs | 0,5 |
| 10.000 µs | 20.000 µs | 0,5 |

Period ngắn hơn làm ngân sách được làm mới thường xuyên hơn và có thể giảm khoảng chờ do throttling trong một số workload. Tuy nhiên, period ngắn cũng làm thay đổi nhịp scheduling và có thể tăng tần suất xử lý quota. Không nên tùy tiện thay period chỉ để cải thiện một biểu đồ CPU; hãy đo latency, throughput và throttling trên workload đại diện.

Period dài hơn có thể cho phép workload dùng ngân sách tập trung trong một khoảng dài hơn rồi bị throttled lâu hơn. Điều này có thể làm độ trễ biến động rõ hơn với ứng dụng nhạy latency.

Trong đa số trường hợp, đặt **--cpus** theo mức tài nguyên mong muốn là đủ. Chỉ chỉnh period khi có lý do kỹ thuật và đã kiểm chứng hành vi thực tế.

## 8. Quota không phải CPU pinning

Giới hạn CPU bằng quota và giới hạn tập CPU được phép chạy là hai cơ chế khác nhau:

- **Quota/period:** giới hạn tổng CPU time trong một khoảng thời gian.
- **CPU set:** giới hạn tiến trình được chạy trên những CPU logic nào.

Ví dụ:

~~~bash
docker run -d --name api --cpus="1.5" --cpuset-cpus="0-3" example/api:1.0
~~~

Container có ngân sách tương đương 1,5 CPU và chỉ được scheduler chạy trên CPU logic 0 đến 3. Nó không bị pin vào đúng một CPU; scheduler vẫn có thể di chuyển thread trong tập CPU được phép.

Nếu chỉ dùng:

~~~bash
docker run -d --name api --cpuset-cpus="2" example/api:1.0
~~~

Container bị giới hạn vào CPU logic 2 nhưng không đồng nghĩa tự động có quota tương đương một CPU theo cơ chế period/quota. Cần phân biệt affinity với bandwidth limit.

## 9. Phân biệt CPU quota với CPU shares/weight

Docker còn có **--cpu-shares**, một cơ chế điều chỉnh trọng số tương đối khi nhiều nhóm tiến trình cạnh tranh CPU.

| Cơ chế | Mục đích | Có hard cap không? |
|---|---|---|
| CPU quota/period | Giới hạn tổng CPU time của cgroup theo chu kỳ | Có |
| CPU shares/weight | Phân chia tương đối CPU khi có tranh chấp | Không |
| CPU set | Chọn tập CPU logic được phép chạy | Không phải quota |

Ví dụ:

~~~bash
docker run -d --name low-priority --cpu-shares=512 example/batch:1.0
docker run -d --name high-priority --cpu-shares=1024 example/api:1.0
~~~

Khi hai nhóm cùng tranh chấp CPU, nhóm có weight cao hơn có thể nhận tỷ lệ CPU lớn hơn theo cơ chế scheduler. Nếu host còn CPU nhàn rỗi, nhóm có weight thấp vẫn có thể sử dụng CPU nhiều hơn mức tỷ lệ khi tranh chấp. CPU shares không đặt mức trần cố định như quota.

Không thể quy đổi **--cpu-shares=1024** thành một CPU tương đương. Shares là trọng số tương đối, còn quota/period là ngân sách thời gian có thể tính thành số CPU.

## 10. Cgroup v1 biểu diễn quota và period

Trên hệ thống dùng cgroup v1, controller CPU thường cung cấp các file:

- **cpu.cfs_period_us:** độ dài period.
- **cpu.cfs_quota_us:** quota CPU time trong mỗi period.
- **cpu.stat:** thống kê số period, số lần throttling và thời gian throttling.

Ví dụ giá trị:

~~~text
cpu.cfs_period_us = 100000
cpu.cfs_quota_us  = 150000
~~~

Số CPU tương đương:

~~~text
150.000 / 100.000 = 1,5
~~~

Giá trị quota âm -1 trong cgroup v1 thường biểu thị không giới hạn quota. Cách bố trí đường dẫn cgroup cụ thể phụ thuộc hierarchy, systemd, Docker và cgroup namespace; không nên giả định mọi host đều có cùng một đường dẫn cố định.

## 11. Cgroup v2 biểu diễn quota và period

Trên cgroup v2, CPU bandwidth limit được biểu diễn trong file **cpu.max** bằng hai giá trị:

~~~text
QUOTA PERIOD
~~~

Ví dụ:

~~~text
150000 100000
~~~

Nghĩa là cgroup có 150.000 µs CPU time trong mỗi period 100.000 µs, tương đương 1,5 CPU.

Ví dụ khác:

~~~text
50000 100000
~~~

Tương đương 0,5 CPU.

Giá trị **max** ở vị trí quota biểu thị không đặt quota:

~~~text
max 100000
~~~

Trên cgroup v2, file **cpu.stat** có thể cung cấp các trường như:

- **usage_usec:** tổng CPU time đã sử dụng.
- **user_usec:** CPU time trong user mode.
- **system_usec:** CPU time trong kernel mode.
- **nr_periods:** số period đã được theo dõi.
- **nr_throttled:** số period có throttling.
- **throttled_usec:** tổng thời gian throttling theo đơn vị microsecond trên kernel hỗ trợ trường này.

Tên trường và đơn vị cần đối chiếu với phiên bản kernel/cgroup đang chạy. Trên cgroup v1, cpu.stat thường dùng trường throttled_time với đơn vị nanosecond thay vì throttled_usec.

## 12. Tìm cgroup của container

Đường dẫn cgroup phụ thuộc Docker Engine, cgroup driver, cgroup version, systemd và namespace. Có thể bắt đầu bằng thông tin Docker:

~~~bash
docker info
~~~

Tìm các mục liên quan:

- Cgroup Driver.
- Cgroup Version.
- Kernel Version.
- Operating System.

Xem cấu hình container:

~~~bash
docker inspect --format 'quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}} cpuset={{.HostConfig.CpusetCpus}}' api
~~~

Nếu container đang chạy trên Linux và cgroup filesystem được mount vào container, có thể kiểm tra:

~~~bash
docker exec api cat /proc/self/cgroup
docker exec api cat /proc/self/mountinfo
~~~

Tùy cấu hình cgroup namespace, đường dẫn hiển thị bên trong container có thể là đường dẫn tương đối hoặc đã được che giấu. Có thể cần kiểm tra từ host trong hierarchy cgroup tương ứng. Tránh ghi cứng một đường dẫn như /sys/fs/cgroup/docker/<id> vì systemd và các phiên bản Docker có thể đặt cgroup khác nhau.

## 13. Quan sát CPU throttling

Một container có thể báo CPU usage thấp trong một số khoảng lấy mẫu nhưng ứng dụng vẫn bị chậm do quota đã hết và bị throttled trong phần còn lại của period.

Các chỉ số quan trọng:

- **nr_periods:** số chu kỳ quota đã diễn ra.
- **nr_throttled:** số chu kỳ có ít nhất một lần throttling.
- **throttled_time/throttled_usec:** tổng thời gian các tiến trình bị throttled theo định dạng của cgroup version.

Nếu nr_throttled tăng nhanh và thời gian throttling lớn trong khi ứng dụng có nhu cầu CPU cao, quota có thể đang giới hạn throughput hoặc làm tăng latency.

Kiểm tra nhanh container:

~~~bash
docker stats api
~~~

Docker stats cho biết CPU usage theo khoảng lấy mẫu, memory và một số chỉ số khác. Nó không thay thế việc đọc cpu.stat khi cần xác định throttling. CPU percentage cũng có thể vượt 100% vì một container có thể chạy đồng thời trên nhiều CPU; cách hiển thị phụ thuộc công cụ và số CPU host.

Khi điều tra, đối chiếu:

1. CPU quota và period cấu hình.
2. CPU usage thực tế.
3. Số lần và thời gian throttling.
4. Latency, throughput và hàng đợi của ứng dụng.
5. Tải CPU tổng thể của host và các giới hạn ở cgroup cha.

## 14. Cập nhật CPU limit cho container đang chạy

Docker hỗ trợ thay đổi một số giới hạn tài nguyên của container hiện có bằng **docker update**:

~~~bash
docker update --cpus="2" api
~~~

Hoặc đặt trực tiếp quota và period:

~~~bash
docker update --cpu-period=100000 --cpu-quota=150000 api
~~~

Sau khi cập nhật, inspect cấu hình:

~~~bash
docker inspect --format 'quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}}' api
~~~

Thay đổi cấu hình có thể tác động ngay đến scheduling và throttling. Nên quan sát latency và throughput sau khi điều chỉnh, đồng thời ghi lại cấu hình mong muốn trong Compose hoặc hệ thống triển khai để lần recreate tiếp theo không quay về giá trị cũ.

## 15. Cấu hình CPU limit trong Docker Compose

Trong Compose, có thể khai báo thuộc tính **cpus** ở service:

~~~yaml
services:
  api:
    image: example/api:1.0
    cpus: 1.5
~~~

Service api được đặt giới hạn tương đương 1,5 CPU theo cấu hình Compose và Docker Engine hỗ trợ.

Một số mô hình triển khai cũng dùng:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    deploy:
      resources:
        limits:
          cpus: "2.0"
~~~

Mức hỗ trợ và cách áp dụng deploy resources phụ thuộc nền tảng thực thi Compose/Swarm và phiên bản công cụ. Với Docker Compose local, kiểm tra mô hình đã render và cấu hình thực tế trên container thay vì giả định mọi thuộc tính deploy đều được áp dụng giống nhau ở mọi môi trường.

Kiểm tra cấu hình:

~~~bash
docker compose config
docker compose up -d
docker inspect --format 'quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}}' "$(docker compose ps -q api)"
~~~

Nếu service có nhiều replica, mỗi container có giới hạn riêng theo cấu hình; tổng ngân sách CPU của tất cả replica có thể lớn hơn giới hạn của một container.

## 16. Giới hạn cgroup cha và CPU host

Giới hạn của container không tồn tại độc lập với các cgroup cấp trên. Nếu một cgroup cha có quota thấp, tổng CPU của các container con có thể bị giới hạn bởi ngân sách chung của cha.

Ví dụ:

~~~text
Host
 |
 +-- Parent cgroup: 2 CPU
       |
       +-- Container A: 1.5 CPU
       |
       +-- Container B: 1.5 CPU
~~~

Mỗi container có cấu hình riêng 1,5 CPU, nhưng cả hai cùng nằm dưới parent có ngân sách tổng 2 CPU. Khi cả hai bận cùng lúc, tổng mức sử dụng không thể vượt ngân sách của parent trong dài hạn.

CPU quota cũng không bảo đảm host luôn có đủ CPU vật lý/logic để cung cấp đúng mức đó. Host có thể đang quá tải, CPU bị giới hạn bởi máy ảo hoặc cloud instance, hoặc các workload khác đang tranh chấp tài nguyên.

Khi phân tích hiệu năng, kiểm tra cả container limit, cgroup cha, số CPU được host nhìn thấy và tải thực tế của host.

## 17. Chọn giới hạn phù hợp với ứng dụng

Không nên đặt CPU quota chỉ dựa trên số CPU host. Hãy đo workload và xác định nhu cầu:

| Loại workload | Cách tiếp cận |
|---|---|
| API nhạy latency | Bắt đầu bằng mức đủ cho tải đỉnh dự kiến; theo dõi throttling và p95/p99 latency |
| Batch processing | Có thể đặt quota chặt hơn để chia sẻ host; đo thời gian hoàn thành |
| Worker song song | Kiểm tra tổng ngân sách cho mọi thread và mức concurrency |
| Database | Đánh giá tác động lên query latency, background task và checkpoint |
| Tác vụ nhẹ, không liên tục | Có thể dùng giới hạn nhỏ hơn nếu không làm trễ thời gian phản hồi |

Thử nghiệm với dữ liệu và tải đại diện. Nếu quota quá thấp, ứng dụng có thể tăng queue, timeout, retry hoặc giảm throughput. Nếu quota quá cao, một workload có thể chiếm phần lớn CPU khi host chịu tải.

Đặt giới hạn cùng với memory limit, concurrency và autoscaling policy nếu nền tảng có hỗ trợ. CPU quota không tự điều chỉnh số worker của ứng dụng; có thể cần cấu hình thread pool hoặc worker count để tránh tạo nhiều thread hơn khả năng thực thi.

## 18. Bài toán quy đổi thực tế

### Ví dụ A: Giới hạn 0,75 CPU

Chọn period 100.000 µs:

~~~text
quota = 0,75 x 100.000 = 75.000 µs
~~~

Lệnh:

~~~bash
docker run -d --name small-api --cpu-period=100000 --cpu-quota=75000 example/api:1.0
~~~

### Ví dụ B: Giới hạn 2,5 CPU

Với period 100.000 µs:

~~~text
quota = 2,5 x 100.000 = 250.000 µs
~~~

Lệnh:

~~~bash
docker run -d --name analytics --cpu-period=100000 --cpu-quota=250000 example/analytics:1.0
~~~

### Ví dụ C: Tính số CPU từ giá trị cgroup

Giả sử cgroup v2 có:

~~~text
cpu.max = 180000 120000
~~~

Khi đó:

~~~text
180.000 / 120.000 = 1,5 CPU
~~~

Container có giới hạn tương đương 1,5 CPU.

### Ví dụ D: So sánh hai cấu hình cùng mức CPU

~~~text
A: quota=100000, period=100000
B: quota=50000,  period=50000
~~~

Cả hai đều tương đương một CPU. Tuy nhiên, nhịp làm mới quota khác nhau; khi workload nhạy với latency, cần đo hành vi thực tế thay vì chỉ so sánh tỷ lệ.

## 19. Lỗi thường gặp khi đặt CPU quota

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container chậm dù host còn CPU nhàn rỗi | Quota của container đã hết trong period | Kiểm tra cpu.stat và tăng quota nếu phù hợp |
| CPU usage hiển thị dưới 100% nhưng latency cao | Throttling theo period hoặc workload chờ tài nguyên khác | Đối chiếu nr_throttled, throttled time và metric ứng dụng |
| Tưởng --cpuset-cpus giới hạn số CPU time | Nhầm CPU affinity với quota | Dùng --cpus hoặc quota/period nếu cần hard cap |
| Tưởng cpu-shares=1024 tương đương một CPU | Nhầm weight tương đối với quota tuyệt đối | Dùng quota/period để đặt giới hạn cứng |
| Giá trị quota/period tính ra sai | Nhầm microsecond và millisecond | Chuẩn hóa đơn vị trước khi chia |
| Container có quota 2 CPU nhưng chỉ dùng được ít hơn | Cgroup cha, host CPU hoặc cpuset giới hạn thêm | Kiểm tra hierarchy, cpuset và tải host |
| Cấu hình Compose không có hiệu lực như mong đợi | Thuộc tính không được nền tảng/phiên bản hỗ trợ hoặc chưa recreate | Render config, inspect container và kiểm tra phiên bản |
| Sau recreate giới hạn quay về cũ | Chỉ dùng docker update, chưa cập nhật cấu hình khai báo | Cập nhật Compose/deployment source |
| Nhiều thread cùng bị dừng đột ngột | Tổng quota của cgroup bị dùng hết nhanh do chạy song song | Đo concurrency, quota và period |

## 20. Checklist cấu hình và giám sát CPU limit

Trước khi đưa giới hạn CPU vào production, hãy xác nhận:

- Đã phân biệt quota/period với cpu shares và cpuset.
- Đã tính CPU tương đương bằng quota chia period.
- Các giá trị quota và period dùng cùng đơn vị microsecond.
- Đã chọn mức CPU dựa trên tải đo được và mục tiêu latency/throughput.
- Đã xem xét số thread và mức song song của ứng dụng.
- Đã kiểm tra giới hạn ở cgroup cha và CPU set được phép.
- Đã xác nhận Docker Engine đang dùng cgroup v1 hay v2.
- Đã kiểm tra cấu hình bằng docker inspect hoặc cgroup files phù hợp.
- Có giám sát CPU usage, nr_throttled và throttled time khi cần.
- Đã thử tải đại diện sau khi đặt limit.
- Cấu hình mong muốn được lưu trong Compose hoặc nguồn triển khai.
- Có runbook điều chỉnh quota và đánh giá tác động sau thay đổi.

## Kết luận

CPU quota và period của CFS bandwidth control xác định tổng CPU time mà một cgroup được sử dụng trong mỗi chu kỳ. Chia quota cho period sẽ cho số CPU tương đương; ví dụ 150.000 µs trên period 100.000 µs tương đương 1,5 CPU. Docker cung cấp --cpus để đặt mức này trực tiếp hoặc cho phép điều khiển bằng --cpu-quota và --cpu-period. Cơ chế này khác với CPU shares/weight và cpuset. Khi ứng dụng bị chậm, cần kiểm tra throttling trong cpu.stat, giới hạn cgroup cha và tải host, rồi điều chỉnh dựa trên latency và throughput thực tế.
