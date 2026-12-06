# worker_processes và phân bổ tài nguyên CPU

## 1. Mục tiêu: chọn số worker theo năng lực thực tế

Nginx dùng một master process để đọc cấu hình và quản lý vòng đời các worker process. Các worker nhận kết nối và xử lý request bằng mô hình event-driven, non-blocking I/O. Mỗi worker có event loop riêng và có thể quản lý nhiều kết nối đồng thời; Nginx không tạo một process riêng cho mỗi client connection.

Directive **worker_processes** quyết định số worker process. Giá trị phù hợp phụ thuộc số CPU mà tiến trình thực sự được phép sử dụng, workload, giới hạn container, chi phí xử lý TLS, I/O và cấu hình kết nối.

Một máy có 32 CPU logic không có nghĩa một container được cấp 1.5 CPU nên chạy 32 worker. Ngược lại, một Nginx chỉ phục vụ nội dung nhẹ, phần lớn thời gian chờ mạng có thể không cần nhiều worker hơn số CPU khả dụng. Hãy bắt đầu từ giới hạn tài nguyên và đo dưới tải gần với production.

~~~mermaid
flowchart TD
    A["Nginx khởi động"] --> M["Master process"]
    M --> C["Đọc và kiểm tra cấu hình"]
    M --> W["Tạo worker_processes worker"]
    W --> E1["Worker 1\nEvent loop"]
    W --> E2["Worker 2\nEvent loop"]
    W --> E3["Worker N\nEvent loop"]
    E1 --> R["Nhận kết nối, xử lý I/O,\nproxy request và response"]
    E2 --> R
    E3 --> R
~~~

Bài học thuộc chương **Hiệu năng** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vai trò của master process và worker process.
2. Giải thích mô hình event-driven và lý do một worker xử lý được nhiều kết nối.
3. Cấu hình **worker_processes** bằng số cố định hoặc **auto**.
4. Phân biệt số CPU online, CPU được phép chạy (cpuset) và CPU time quota.
5. Đọc giới hạn CPU trong cgroup v1/v2 và hiểu ảnh hưởng tới container.
6. Cấu hình **worker_cpu_affinity** khi cần pin worker vào CPU cụ thể.
7. Phân biệt số worker với **worker_connections** và giới hạn file descriptor.
8. Ước lượng năng lực kết nối mà không nhầm nó với throughput.
9. Benchmark và quan sát CPU, latency, request rate, throttling và số worker.
10. Chọn cấu hình an toàn, có thể kiểm chứng và rollback khi thay đổi tài nguyên.

## 2. Master process và worker process

Nginx thường chạy theo mô hình một master process và một hoặc nhiều worker process.

**Master process** chịu trách nhiệm:

- Đọc và đánh giá cấu hình.
- Mở listener sockets và chuẩn bị tài nguyên cần thiết.
- Tạo, theo dõi và quản lý worker process.
- Xử lý tín hiệu reload, shutdown và nâng cấp binary.
- Khởi tạo các process phụ trợ khi tính năng tương ứng được bật, ví dụ cache manager/loader.

**Worker process** thực hiện công việc phục vụ traffic:

- Nhận kết nối từ client.
- Đọc và ghi dữ liệu qua socket.
- Chạy event loop để xử lý các sự kiện I/O.
- Phục vụ file tĩnh hoặc chuyển tiếp request tới upstream.
- Thực hiện các bước HTTP, TLS và module được cấu hình.
- Ghi log và kết thúc kết nối theo policy.

Master không phải process xử lý từng request. Tăng worker process chủ yếu làm tăng số event loop có thể chạy song song trên CPU, không làm master xử lý request nhanh hơn.

### 2.1. Vì sao một worker xử lý được nhiều kết nối?

Nginx dùng các cơ chế I/O event notification của hệ điều hành như epoll trên Linux hoặc kqueue trên BSD/macOS. Worker không cần ngồi chờ đồng bộ từng socket. Khi một kết nối chưa có dữ liệu, event loop có thể xử lý sự kiện từ các kết nối khác.

Ví dụ một worker có thể đồng thời quản lý:

- Hàng trăm kết nối client đang chờ dữ liệu.
- Nhiều kết nối upstream đang trả response.
- Kết nối keepalive đang nhàn rỗi.
- Các timer, timeout và tác vụ ghi log.

Đây là concurrency dựa trên event loop, không phải một thread CPU riêng cho từng connection. Khi worker thực hiện một đoạn xử lý CPU dài hoặc một module/blocking operation chiếm event loop, các kết nối khác thuộc worker đó có thể phải chờ.

### 2.2. Khi nào thêm worker có ích?

Thêm worker có thể giúp khi:

- CPU có nhiều lõi khả dụng và worker hiện tại thường xuyên bận CPU.
- TLS handshake, mã hóa/giải mã, regex, compression hoặc xử lý module tạo tải CPU đáng kể.
- Một worker bị nghẽn CPU trong khi các CPU khác còn rảnh.
- Nhiều request ngắn đến cùng lúc và có thể phân phối qua nhiều event loop.

Thêm worker thường không giải quyết được:

- Backend chậm hoặc connection pool upstream cạn.
- Disk I/O bị giới hạn mà chưa có chiến lược I/O phù hợp.
- CPU quota container quá thấp.
- Giới hạn file descriptor hoặc socket.
- Network bandwidth hoặc packet processing ở kernel bị nghẽn.
- Một request đơn lẻ bị chậm do logic ứng dụng.

Nếu CPU đã bị throttle theo quota, tạo thêm worker không làm quota lớn hơn. Nếu backend là nút thắt, nhiều worker có thể làm số request đồng thời dồn về backend và tăng áp lực.

## 3. worker_processes: số lượng worker

Directive **worker_processes** thuộc main context, nằm ngoài các block **events**, **http** và **stream**.

Cú pháp:

~~~nginx
worker_processes 4;
~~~

Hoặc:

~~~nginx
worker_processes auto;
~~~

Giá trị mặc định của Nginx là **1**. Tùy chọn **auto** được hỗ trợ từ Nginx 1.3.8 và 1.2.5. Tài liệu Nginx cho biết giá trị tối ưu phụ thuộc nhiều yếu tố, trong đó có số CPU, thiết bị lưu trữ và kiểu tải; khi chưa rõ, số CPU khả dụng là điểm bắt đầu hợp lý. **auto** thử tự phát hiện số CPU.

### 3.1. Chọn số cố định

Ví dụ máy/VM có 4 CPU khả dụng và workload đã được kiểm thử:

~~~nginx
worker_processes 4;
~~~

Cấu hình số cố định phù hợp khi:

- Bạn biết rõ CPU được cấp cho Nginx.
- Chạy trong container có CPU quota thấp hơn số CPU của host.
- Muốn kiểm soát số process để dự đoán bộ nhớ và tài nguyên.
- Benchmark cho thấy một số worker cụ thể hoạt động tốt hơn.
- Có giới hạn hoặc yêu cầu của module bên thứ ba.

Số worker không nhất thiết phải bằng số CPU vật lý. Hệ thống có CPU SMT/Hyper-Threading, NUMA, quota phân số hoặc các process cạnh tranh khác có thể cần cấu hình khác.

### 3.2. Dùng auto

~~~nginx
worker_processes auto;
~~~

**auto** hữu ích trên host/VM có CPU được Nginx phát hiện đúng với tài nguyên mà Nginx được phép dùng. Nó giảm nhu cầu cập nhật cấu hình khi thay đổi số CPU của máy.

Tuy nhiên, cần phân biệt số CPU online mà hệ thống báo với CPU time quota mà cgroup cấp cho container. CPU quota là giới hạn tổng thời gian CPU trong một chu kỳ; nó không nhất thiết làm giảm số CPU online hoặc số CPU ID có thể chạy.

**Không mặc định rằng worker_processes auto luôn đọc và quy đổi CPU quota phân số trong cgroup.** Hãy kiểm tra số worker thực tế sau khi khởi động trong đúng môi trường container. Tài liệu core mô tả auto là tự phát hiện CPU; nếu cần xử lý quota/cpuset riêng, hãy dùng cấu hình tường minh hoặc cơ chế entrypoint đã được kiểm chứng của image.

Tài liệu core không cam kết rằng auto quy đổi giá trị **cpu.max** thành số worker. Nginx upstream có issue theo dõi yêu cầu làm worker_processes auto nhận biết CPU bandwidth limit của cgroup. Vì vậy hãy kiểm tra release notes và hành vi của đúng binary đang triển khai thay vì suy luận từ tên tùy chọn.

### 3.3. Quy tắc khởi đầu

| Môi trường | Điểm bắt đầu | Điều cần kiểm tra |
| --- | --- | --- |
| VM 2 vCPU, không giới hạn CPU khác | auto hoặc 2 | Số worker thực tế, CPU usage và latency |
| Host 8 CPU online | auto hoặc 8 | Có process khác cạnh tranh CPU không |
| Container chỉ được phép chạy trên 2 CPU | 2 hoặc auto sau khi xác minh | cpuset hiệu lực và số worker được tạo |
| Container có quota 1.5 CPU trên host 16 CPU | Bắt đầu thử 1–2 worker, thường benchmark cả 1 và 2 | cpu.max, throttling và số worker thực tế |
| Workload ít traffic, CPU thấp | 1 hoặc auto theo môi trường | Không tăng worker nếu chưa có lợi ích đo được |
| TLS/proxy tải CPU cao | Bắt đầu theo CPU capacity | Benchmark handshake, request throughput và p95/p99 |

Đây là điểm bắt đầu để thử nghiệm, không phải công thức bảo đảm hiệu năng. Với quota phân số, hai worker vẫn chỉ chia sẻ tổng CPU time đã cấp; chúng không tạo ra hai CPU đầy đủ.

## 4. CPU online, cpuset và CPU quota là ba khái niệm khác nhau

Khi Nginx chạy trực tiếp trên máy chủ, số CPU online thường là điểm tham chiếu dễ hiểu. Trong container, cần tách ba loại giới hạn:

1. **CPU online:** các CPU logic đang hoạt động trên hệ điều hành.
2. **Cpuset/CPU affinity:** danh sách CPU ID mà process được phép chạy.
3. **CPU quota/bandwidth:** tổng thời gian CPU mà cgroup được phép sử dụng trong mỗi chu kỳ.

~~~mermaid
flowchart TD
    H["Host có 16 CPU online"] --> S["Container"]
    S --> P["cpuset.cpus.effective\nCPU 4-7"]
    S --> Q["cpu.max\n150000 100000"]
    P --> A["Chỉ được chạy trên CPU 4,5,6,7"]
    Q --> B["Tổng CPU time tối đa 1.5 CPU"]
    A --> W["worker_processes"]
    B --> W
    W --> O["Chọn worker count và benchmark"]
~~~

Một container có thể được phép chạy trên 4 CPU ID nhưng chỉ được dùng tổng cộng 1.5 CPU time. Đây là hai loại giới hạn độc lập:

- Cpuset giới hạn **vị trí** worker có thể chạy.
- Quota giới hạn **tổng lượng CPU time** của nhóm process.

### 4.1. Cgroup v2: cpu.max

Trong cgroup v2, file **cpu.max** có hai trường:

~~~text
MAX PERIOD
~~~

Ví dụ:

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Kết quả:

~~~text
150000 100000
~~~

Đơn vị là microsecond. Container được dùng tối đa 150.000 microsecond CPU trong mỗi chu kỳ 100.000 microsecond, tương đương 1.5 CPU trung bình trong chu kỳ đó.

Tính capacity:

~~~text
CPU quota = MAX / PERIOD
          = 150000 / 100000
          = 1.5 CPU
~~~

Nếu trường đầu là **max**, cgroup không đặt quota CPU ở cấp đó. Vẫn cần kiểm tra cgroup cha vì giới hạn có thể được kế thừa từ ancestor.

### 4.2. Cgroup v2: cpuset.cpus.effective

Kiểm tra danh sách CPU hiệu lực:

~~~bash
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Ví dụ:

~~~text
4-7
~~~

Process trong cgroup có thể chạy trên các CPU 4, 5, 6 và 7, nếu không có giới hạn affinity hẹp hơn ở process/thread.

**cpuset.cpus.effective** phản ánh CPU thực tế được cấp cho cgroup sau khi áp dụng giới hạn của parent. Nó khác **cpuset.cpus**, vốn là danh sách được yêu cầu cấu hình.

### 4.3. Cgroup v2: cpu.stat và throttling

Kiểm tra thống kê:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Các trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| usage_usec | Tổng CPU time đã sử dụng |
| user_usec | CPU time ở user mode |
| system_usec | CPU time ở kernel mode |
| nr_periods | Số chu kỳ quota |
| nr_throttled | Số chu kỳ bị throttle |
| throttled_usec | Tổng thời gian bị throttle được thống kê |

Nếu **nr_throttled** và **throttled_usec** tăng nhanh trong lúc tải, container đang bị giới hạn CPU bandwidth. Khi đó latency có thể tăng dù CPU usage quan sát trong container không đạt 100% của toàn bộ host.

Đọc các file ở ví dụ trên nếu cgroup v2 được mount tại /sys/fs/cgroup và process nằm ở root cgroup của mount đó. Trong môi trường có cgroup path lồng nhau, dùng **/proc/self/cgroup** và **/proc/self/mountinfo** để xác định đúng thư mục cgroup của process hiện tại.

### 4.4. Cgroup v1: quota và period

Với cgroup v1, controller CPU thường cung cấp:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
~~~

Ví dụ:

~~~text
150000
100000
~~~

Tương tự, CPU capacity là quota chia cho period, tức 1.5 CPU. Giá trị quota âm (thường là -1) biểu thị không giới hạn ở controller đó.

Tên mount/path có thể khác tùy runtime, systemd và cách mount controller. Hãy xem **/proc/self/cgroup** và **/proc/self/mountinfo** trước khi giả định đường dẫn.

### 4.5. CPU shares/weight không phải quota cố định

Trong cgroup, CPU shares/weight phân chia tỷ lệ tương đối khi nhiều nhóm cùng cạnh tranh CPU. Nó không phải giới hạn cứng tương đương cpu.max.

Ví dụ, tăng weight có thể giúp container nhận tỷ lệ CPU lớn hơn container khác khi host bị tranh chấp. Nếu host rảnh, container vẫn có thể dùng CPU rảnh tùy policy. Không dùng CPU shares để suy ra chính xác số CPU mà Nginx có thể sử dụng.

## 5. Container: vì sao auto có thể tạo quá nhiều worker?

Tài liệu Nginx mô tả **worker_processes auto** là tự phát hiện số CPU. CPU quota trong cgroup lại giới hạn thời gian CPU mà một nhóm process có thể dùng. Nếu số CPU online trên host lớn hơn quota của container, giá trị auto có thể không phản ánh capacity phân số mà container được cấp.

Ví dụ:

~~~text
Host:                 32 CPU online
Container cpuset:     0-7
Container CPU quota:  150000 / 100000 = 1.5 CPU
Nginx auto:           cần kiểm tra số worker thực tế
~~~

Nếu Nginx tạo số worker theo CPU online của host, nhiều worker sẽ cùng tranh một quota 1.5 CPU. Điều này có thể làm tăng context switching, bộ nhớ process và độ phức tạp vận hành mà không tăng CPU capacity.

### 5.1. Tính worker count ban đầu trong container

Một heuristic thực tế để bắt đầu kiểm thử:

1. Đếm CPU online.
2. Đếm CPU trong cpuset hiệu lực nếu có.
3. Tính quota/period nếu có quota.
4. Chọn số worker không vượt số CPU ID được phép và cân nhắc quota phân số.
5. Benchmark 1 worker và số worker gần với capacity, sau đó chọn theo latency/throughput.

Ví dụ container có 8 CPU ID trong cpuset nhưng quota 1.5 CPU:

~~~text
Online CPUs:             32
Effective cpuset CPUs:   8
CPU quota:               1.5
Candidate workers:       1 hoặc 2
~~~

Một cách khởi tạo thường dùng là làm tròn quota lên để có số process nguyên, sau đó giới hạn bởi cpuset và CPU online. Với 1.5 CPU, hai worker là một candidate hợp lý để benchmark; một worker có thể vẫn tốt hơn tùy workload và mức overhead.

Không coi đây là quy tắc bắt buộc. Số worker không cấp thêm quota và không đảm bảo tất cả worker đều chạy đồng thời. Đo **throttling**, p95/p99 và throughput để chọn.

### 5.2. Official Nginx Docker image có cơ chế riêng

Một số phiên bản official Nginx Docker image có entrypoint script tùy chọn để tự điều chỉnh worker count theo tài nguyên container. Cơ chế này thuộc **Docker image entrypoint**, không phải hành vi mặc định có thể giả định cho mọi bản Nginx hoặc mọi image bên thứ ba.

Với image có script tương ứng, biến môi trường:

~~~text
NGINX_ENTRYPOINT_WORKER_PROCESSES_AUTOTUNE=1
~~~

bật việc đọc số CPU online, cpuset và quota cgroup v1/v2 để tính worker count. Script có thể sửa file nginx.conf, vì vậy cần kiểm tra phiên bản image, entrypoint có được chạy, biến môi trường và quyền ghi filesystem.

Nếu container dùng read-only root filesystem hoặc custom image không có script đó, không giả định biến môi trường sẽ tự hoạt động. Hãy đặt worker_processes rõ trong cấu hình do bạn quản lý.

## 6. worker_cpu_affinity: gắn worker vào CPU

CPU affinity giới hạn CPU ID mà một worker process được phép chạy. Nó có thể giảm việc worker di chuyển giữa các CPU, cải thiện locality cache hoặc hỗ trợ thiết kế NUMA trong workload đã được đo.

Directive **worker_cpu_affinity** nằm trong main context. Nginx hỗ trợ trên Linux và FreeBSD.

Tùy chọn affinity **auto** xuất hiện từ Nginx 1.9.10.

Mặc định, worker process không bị gắn cố định vào một tập CPU cụ thể.

### 6.1. Gắn bốn worker vào bốn CPU

~~~nginx
worker_processes 4;
worker_cpu_affinity 0001 0010 0100 1000;
~~~

Các bitmask biểu diễn tập CPU được phép cho từng worker:

| Worker | Bitmask | CPU được phép |
| --- | --- | --- |
| Worker 1 | 0001 | CPU 0 |
| Worker 2 | 0010 | CPU 1 |
| Worker 3 | 0100 | CPU 2 |
| Worker 4 | 1000 | CPU 3 |

Mỗi worker có một mask tương ứng. Nếu chỉ có hai mask nhưng khai báo bốn worker, hãy kiểm tra cú pháp/phiên bản và thiết kế mask phù hợp; cách an toàn là định nghĩa đủ mask hoặc dùng auto.

### 6.2. Cho worker tự gắn vào CPU khả dụng

~~~nginx
worker_processes auto;
worker_cpu_affinity auto;
~~~

Tùy chọn **auto** của worker_cpu_affinity tự động gắn worker vào CPU được phát hiện. Có thể giới hạn tập CPU tự động bằng mask tùy chọn:

~~~nginx
worker_cpu_affinity auto 01010101;
~~~

Directive này chỉ hỗ trợ Linux và FreeBSD. Nó không thay thế CPU quota; affinity xác định worker được chạy ở CPU nào, không tăng hoặc giảm tổng CPU time mà cgroup được phép dùng.

### 6.3. Khi nào nên dùng affinity?

Có thể cân nhắc khi:

- Nginx chạy trên host chuyên dụng có CPU topology ổn định.
- Workload CPU-bound và đã đo thấy lợi ích từ locality.
- Cần phối hợp với CPU isolation hoặc NUMA policy.
- Mỗi worker được thiết kế để gắn với một CPU hoặc nhóm CPU cụ thể.

Không nên bật affinity theo thói quen. Scheduler của hệ điều hành có thể phân phối worker tốt hơn khi không bị pin cứng. Pin sai CPU ID trong container có thể khiến worker không chạy được như mong muốn hoặc bị giới hạn vào tập CPU không phù hợp.

Trước khi pin, kiểm tra:

~~~bash
grep Cpus_allowed_list /proc/self/status
lscpu -e=CPU,CORE,SOCKET,NODE
~~~

Trong container, đối chiếu danh sách CPU được phép với cpuset hiệu lực. Tránh copy bitmask từ host khác vào production.

## 7. worker_connections và worker_rlimit_nofile

Số worker không quyết định trực tiếp số kết nối tối đa. Một cấu hình có thể tạo nhiều worker nhưng mỗi worker chỉ cho phép ít connection; hoặc ít worker với connection limit lớn.

### 7.1. worker_connections

Directive **worker_connections** nằm trong **events** context. Giá trị mặc định là 512.

~~~nginx
events {
    worker_connections 4096;
}
~~~

Directive đặt giới hạn số connection đồng thời mà một worker có thể mở. Quan trọng: con số này tính **tất cả connection**, gồm client connection và upstream connection mà Nginx mở khi proxy, không chỉ client.

Ví dụ reverse proxy:

~~~text
Client A ── connection 1 ──> Nginx
Nginx    ── connection 2 ──> Backend A

Client B ── connection 3 ──> Nginx
Nginx    ── connection 4 ──> Backend B
~~~

Một request đang được proxy thường cần ít nhất một client socket và một upstream socket. Vì vậy không thể lấy worker_connections nhân worker_processes rồi gọi đó là số client được phục vụ chắc chắn.

### 7.2. Ước lượng kết nối

Một giới hạn lý thuyết thô:

~~~text
Tổng connection slot = worker_processes × worker_connections
~~~

Với:

~~~nginx
worker_processes 4;

events {
    worker_connections 4096;
}
~~~

Tổng số slot lý thuyết là 16.384 connection trên tất cả worker. Nhưng reverse proxy cần socket upstream, và mỗi worker còn cần file descriptor cho listener, log, file tĩnh, cache và tài nguyên nội bộ.

Nếu mỗi client connection đang proxy tới một upstream connection riêng, số client connection đồng thời có thể gần một nửa tổng slot trong một tình huống đơn giản. Thực tế còn phụ thuộc upstream keepalive, HTTP/2 multiplexing, WebSocket, số backend sockets và các connection phụ khác.

Dùng con số này để ước lượng ban đầu, sau đó đo và để dư headroom.

### 7.3. worker_rlimit_nofile

Nginx không thể mở nhiều file/socket hơn giới hạn file descriptor của worker.

Directive **worker_rlimit_nofile** nằm trong main context:

~~~nginx
worker_rlimit_nofile 65535;
~~~

Nó thay đổi giới hạn tối đa file descriptor (RLIMIT_NOFILE) cho worker process. Tuy nhiên, giới hạn của service manager, container runtime, shell ulimit hoặc hệ điều hành vẫn có thể ảnh hưởng.

Kiểm tra giới hạn của process thực tế:

~~~bash
cat /proc/NGINX_MASTER_PID/limits
~~~

PID path thay đổi theo cấu hình Nginx. Có thể tìm worker PID bằng:

~~~bash
ps -ef | grep '[n]ginx'
~~~

Đối chiếu số descriptor đang mở:

~~~bash
ls /proc/WORKER_PID/fd | wc -l
~~~

Thay **WORKER_PID** bằng PID worker thực tế.

### 7.4. Cấu hình kết hợp

~~~nginx
worker_processes 4;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
~~~

Không tăng các giá trị này lên cực đại chỉ để tránh lỗi. Nhiều connection cần memory cho socket, request state, TLS và upstream state. Cần kiểm tra memory limit, FD limit, kernel limits và số connection thực tế.

## 8. Bộ nhớ và chi phí khi tăng worker

Mỗi worker là một process riêng. Dù nhiều cấu trúc được chia sẻ qua shared memory và các trang copy-on-write, mỗi worker vẫn có overhead:

- Stack và process metadata.
- Event loop và connection state.
- Buffer, request context và TLS state.
- File descriptor table.
- Module-specific state.
- Cache riêng hoặc cấu trúc per-worker nếu module sử dụng.

Tăng worker từ 2 lên 16 không chỉ thay đổi CPU scheduling. Nó cũng tăng số process, số file descriptor tiềm năng, mức tiêu thụ memory và số connection có thể được mở.

Nếu container có memory limit nhỏ, nhiều worker kết hợp worker_connections lớn có thể làm tăng memory pressure hoặc OOM. Hãy quan sát RSS/PSS và memory cgroup cùng với CPU.

### 8.1. TLS và connection state

TLS connection thường giữ state và buffer riêng. Với nhiều kết nối HTTPS đồng thời, memory có thể tăng đáng kể dù response nhỏ.

Nhiều worker hơn không làm giảm bộ nhớ của mỗi TLS connection. Cần kiểm tra:

- Số kết nối TLS đồng thời.
- TLS session reuse/resumption.
- Buffer và timeout.
- HTTP/2 concurrent streams.
- Memory limit của container.
- Số upstream connections và keepalive pool.

### 8.2. Thread pool không phải worker_processes

Nginx có thể dùng **thread_pool** cho một số thao tác đọc/gửi file đa luồng mà không block worker. Thread pool là cơ chế riêng, không thay thế worker process và không làm mọi module/request tự động chạy đa luồng.

Ví dụ khai báo thread pool:

~~~nginx
thread_pool file_io threads=8 max_queue=4096;
~~~

Một số cấu hình I/O có thể dùng:

~~~nginx
aio threads=file_io;
~~~

Hãy kiểm tra module, hệ điều hành, loại filesystem và directive AIO hỗ trợ trước khi bật. Thread pool có thể hữu ích với workload file I/O phù hợp; không dùng nó như cách tăng số worker hoặc tăng CPU quota.

## 9. Cấu hình mẫu cho reverse proxy

Ví dụ cấu hình khởi đầu cho máy có khoảng 4 CPU khả dụng, đã được xác nhận bằng kiểm tra runtime:

~~~nginx
worker_processes 4;
worker_rlimit_nofile 65535;

error_log /var/log/nginx/error.log warn;
pid /run/nginx.pid;

events {
    worker_connections 4096;
}

http {
    sendfile on;
    keepalive_timeout 30s;

    upstream app_backend {
        server 10.0.2.11:8080;
        server 10.0.2.12:8080;
        keepalive 32;
    }

    server {
        listen 80;
        server_name app.example.com;

        location / {
            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host app.example.com;
        }
    }
}
~~~

Các điểm cần nhớ:

- worker_processes và worker_rlimit_nofile nằm ở main context.
- worker_connections nằm trong events.
- HTTP upstream keepalive có thể giảm việc mở connection mới tới backend, nhưng cần cấu hình đúng HTTP version/Connection header.
- worker_connections vẫn tính cả client và upstream connections.
- Giá trị 4/4096/65535 là ví dụ; phải điều chỉnh theo CPU, memory, FD limit và workload.

### 9.1. Cấu hình mẫu trong container quota 1.5 CPU

Nếu container được cấp quota 1.5 CPU và không bị giới hạn bởi cpuset nhỏ hơn:

~~~nginx
worker_processes 2;
worker_rlimit_nofile 8192;

events {
    worker_connections 2048;
}
~~~

Đây là candidate để benchmark, không phải yêu cầu luôn phải có hai worker. So sánh với một worker và kiểm tra CPU throttling. Nếu CPU quota đã bị dùng hết, thêm worker không làm tổng capacity tăng.

## 10. Quan sát worker và CPU trên Linux

Trước khi thay đổi cấu hình, ghi lại trạng thái hiện tại.

### 10.1. Phiên bản và cấu hình hiệu lực

~~~bash
nginx -v
nginx -V
nginx -T
~~~

- **nginx -v** hiển thị phiên bản.
- **nginx -V** hiển thị compiler options và module build.
- **nginx -T** kiểm tra và in toàn bộ cấu hình được nạp, gồm các file include.

Cẩn thận khi chia sẻ output **nginx -T** vì cấu hình có thể chứa đường dẫn nội bộ hoặc thông tin nhạy cảm.

### 10.2. Đếm worker process

~~~bash
ps -eo pid,ppid,psr,pcpu,pmem,comm | grep nginx
~~~

Trong output:

- PID là process ID.
- PPID giúp nhận diện quan hệ master/worker.
- PSR là CPU mà process chạy gần nhất tại thời điểm lấy mẫu.
- %CPU cho biết CPU usage.
- %MEM là tỷ lệ memory.

Một dòng master và nhiều dòng worker là bình thường. Đếm worker bằng cách xác định process có PPID là master PID hoặc xem process tree của service.

### 10.3. Quan sát CPU theo từng CPU

Nếu có gói sysstat:

~~~bash
mpstat -P ALL 1
pidstat -p ALL 1
~~~

Có thể dùng:

~~~bash
top
htop
~~~

Quan sát:

- Một worker luôn gần 100% CPU trong khi CPU khác rảnh: có thể một event loop bị CPU-bound hoặc tải chưa phân phối đều.
- Nhiều worker đều bận và CPU còn khả dụng: thử tăng worker theo từng bước.
- CPU usage thấp nhưng latency cao: kiểm tra upstream, disk/network I/O, lock, DNS và timeout.
- CPU throttling tăng: kiểm tra quota/cgroup trước khi tăng worker.
- Nhiều worker tồn tại nhưng phần lớn gần như idle: số worker có thể vượt nhu cầu.

### 10.4. Quan sát cgroup

Với cgroup v2, trong mount phổ biến:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
~~~

Đọc thêm thông tin process:

~~~bash
cat /proc/self/cgroup
cat /proc/self/status | grep Cpus_allowed_list
~~~

Các đường dẫn cgroup có thể khác theo container runtime và hierarchy. Nếu đọc file ở mount root không đúng cgroup của Nginx, hãy tìm path của process từ /proc/self/cgroup và mountinfo.

## 11. Benchmark: đo thay đổi worker_processes

Không chọn số worker chỉ dựa trên một công thức. Benchmark cần giữ workload và điều kiện test tương đương.

Các chỉ số nên theo dõi:

| Chỉ số | Điều cần quan sát |
| --- | --- |
| Requests/second | Throughput ứng dụng |
| p50/p95/p99 latency | Độ trễ điển hình và tail latency |
| Error rate | 4xx/5xx, timeout, reset |
| CPU usage | Worker và toàn container |
| CPU throttling | Mức bị giới hạn bởi cgroup quota |
| Active connections | Số connection đang mở |
| File descriptors | Mức sử dụng so với RLIMIT_NOFILE |
| Memory RSS/PSS | Chi phí process và connection |
| Upstream latency | Backend có phải nút thắt không |
| Context switches | Overhead scheduling khi nhiều process |

### 11.1. Quy trình benchmark

1. Ghi lại cấu hình và giới hạn CPU/memory hiện tại.
2. Chọn workload đại diện: static file, reverse proxy, TLS hoặc kết hợp.
3. Làm nóng hệ thống trước khi lấy số liệu.
4. Chạy cùng concurrency, duration và request dataset.
5. Đổi một biến duy nhất, ví dụ worker_processes từ 1 lên 2.
6. Chạy ít nhất ba lượt và so sánh median/tail latency.
7. Theo dõi CPU throttling, memory, FD và error rate.
8. Chọn cấu hình có kết quả tốt ổn định, không chỉ có throughput cao trong một lượt.
9. Thử lại dưới tải gần production và có phương án rollback.

### 11.2. Công cụ tạo tải

Ví dụ với wrk:

~~~bash
wrk -t4 -c200 -d60s --latency http://127.0.0.1:8080/
~~~

Ý nghĩa:

- **-t4:** dùng 4 thread tạo tải.
- **-c200:** giữ tối đa 200 connection.
- **-d60s:** chạy 60 giây.
- **--latency:** in thống kê latency.

Chạy benchmark từ máy khác nếu muốn đo network path gần production. Khi chạy load generator và Nginx trên cùng host, hai tiến trình cùng cạnh tranh CPU; cần ghi rõ điều kiện này.

### 11.3. Đọc kết quả đúng cách

Ví dụ:

| Worker | Requests/s | p95 | CPU throttling | Nhận xét |
| ---: | ---: | ---: | ---: | --- |
| 1 | 8.000 | 35 ms | Thấp | Baseline |
| 2 | 11.000 | 29 ms | Thấp | Cải thiện |
| 4 | 11.200 | 31 ms | Tăng | Lợi ích nhỏ, thêm overhead |
| 8 | 9.600 | 48 ms | Cao | Quá nhiều worker so với quota |

Số liệu trên chỉ minh họa cách đọc, không phải benchmark chuẩn của Nginx. Trong môi trường thật, kết quả phụ thuộc CPU, kernel, network, TLS, backend, request size và load generator.

## 12. Lab: so sánh 1 và 2 worker trên Nginx local

Lab tạo một Nginx instance riêng trong thư mục tạm, không cần thay cấu hình service Nginx đang phục vụ production. Dùng Linux hoặc môi trường lab có Nginx, quyền ghi thư mục tạm, curl và wrk.

### 12.1. Tạo thư mục

~~~bash
mkdir -p /tmp/nginx-worker-lab/conf
mkdir -p /tmp/nginx-worker-lab/html
mkdir -p /tmp/nginx-worker-lab/logs
~~~

Tạo file tĩnh:

~~~bash
dd if=/dev/zero of=/tmp/nginx-worker-lab/html/sample.bin bs=1024 count=4
~~~

### 12.2. Tạo cấu hình Nginx riêng

Tạo file **/tmp/nginx-worker-lab/conf/nginx.conf**:

~~~nginx
worker_processes 1;
worker_rlimit_nofile 4096;

error_log logs/error.log notice;
pid logs/nginx.pid;

events {
    worker_connections 1024;
}

http {
    access_log logs/access.log;
    sendfile on;

    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        root html;

        location / {
            try_files $uri =404;
        }
    }
}
~~~

Cấu hình dùng prefix của lab để pid/log và file tĩnh không trộn với instance production.

### 12.3. Kiểm tra và khởi động

~~~bash
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf
~~~

Kiểm tra response:

~~~bash
curl -I http://127.0.0.1:18080/sample.bin
~~~

Nếu Nginx không khởi động, đọc:

~~~bash
cat /tmp/nginx-worker-lab/logs/error.log
~~~

### 12.4. Chạy baseline một worker

~~~bash
wrk -t2 -c100 -d30s --latency http://127.0.0.1:18080/sample.bin
~~~

Trong terminal khác, quan sát:

~~~bash
ps -eo pid,ppid,psr,pcpu,pmem,comm | grep nginx
~~~

Ghi lại requests/second, latency, CPU và số worker. Chạy lặp lại để có baseline ổn định.

### 12.5. Chuyển sang hai worker

Sửa cấu hình lab:

~~~nginx
worker_processes 2;
~~~

Kiểm tra và reload instance lab:

~~~bash
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -s reload
~~~

Chạy lại cùng lệnh wrk với concurrency và thời lượng giống baseline. So sánh requests/second, p95/p99, CPU và memory.

### 12.6. Thử CPU affinity trên Linux

Nếu lab chạy trên Linux và CPU mask phù hợp với CPU được phép:

~~~nginx
worker_processes 2;
worker_cpu_affinity 0001 0010;
~~~

Kiểm tra cấu hình, reload rồi quan sát worker:

~~~bash
ps -eo pid,ppid,psr,pcpu,comm | grep nginx
taskset -cp WORKER_PID
~~~

Thay **WORKER_PID** bằng PID worker thực tế. Mask ví dụ chỉ phù hợp nếu CPU 0 và CPU 1 thực sự được phép cho process. Trong container hoặc VM có cpuset khác, không copy mask này nếu chưa kiểm tra.

So sánh với cấu hình không pin. Nếu không có cải thiện hoặc kết quả tệ hơn, bỏ affinity và để scheduler tự phân phối.

### 12.7. Dừng và dọn lab

~~~bash
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -s quit
~~~

Sau khi xác nhận process lab đã dừng, xóa thư mục **/tmp/nginx-worker-lab** theo chính sách môi trường. Không gửi lệnh stop tới PID của Nginx production.

## 13. Các sai lầm thường gặp

| Triệu chứng hoặc cách làm | Vì sao không phù hợp | Cách xử lý |
| --- | --- | --- |
| Đặt worker_processes bằng số CPU của host trong container | Container có thể chỉ có quota/cpuset nhỏ hơn host | Kiểm tra cgroup, chọn số worker theo tài nguyên hiệu lực và benchmark |
| Cho rằng auto luôn đọc CPU quota phân số | Tài liệu core mô tả auto phát hiện CPU; quota là giới hạn CPU time riêng | Kiểm tra số worker thực tế, cpu.max và cpu.stat |
| Tăng worker_processes để sửa upstream chậm | Worker không làm backend xử lý nhanh hơn | Đo upstream latency, connection pool và backend capacity |
| Tăng worker_connections nhưng quên FD limit | Worker có thể không mở được số socket cần thiết | Kiểm tra worker_rlimit_nofile, service ulimit và process limits |
| Lấy workers × worker_connections làm số client chính xác | worker_connections tính cả upstream và các connection khác | Ước lượng theo loại proxy và đo active connections |
| Pin mọi worker vào CPU theo bitmask sao chép từ máy khác | CPU ID có thể không được phép hoặc NUMA topology khác | Kiểm tra cpuset, affinity và benchmark |
| Tăng worker_connections rất lớn trong container memory thấp | Nhiều connection state/buffer có thể tăng memory | Theo dõi memory, connection concurrency và OOM |
| Dùng worker_priority âm để ép Nginx nhanh hơn | Có thể làm process khác bị đói CPU và không tăng capacity | Giữ mặc định trừ khi có lý do vận hành và đo kiểm |
| Bật thread_pool rồi kỳ vọng mọi request chạy song song | Thread pool chỉ phục vụ một số tác vụ I/O được hỗ trợ | Xem đúng use case AIO/thread pool |
| Chỉ nhìn CPU trung bình toàn host | Một worker có thể bị nghẽn hoặc container bị throttle | Xem từng PID, từng CPU và cgroup cpu.stat |
| Benchmark một lần rồi chốt | Kết quả bị ảnh hưởng bởi warmup, cache, network và tải nền | Lặp nhiều lượt, so sánh median và tail latency |

## 14. Chẩn đoán theo triệu chứng

### 14.1. Nginx tạo nhiều worker hơn dự kiến

Nguyên nhân có thể:

- worker_processes đang là auto.
- CPU online của host lớn hơn quota container.
- Container image có entrypoint tự sửa cấu hình.
- Có nhiều Nginx instance hoặc nhiều master process.
- Đang đọc nhầm file cấu hình so với instance đang chạy.

Kiểm tra:

~~~bash
nginx -T
ps -ef | grep '[n]ginx'
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Nếu dùng Docker official image, kiểm tra entrypoint và biến autotune; nếu dùng image khác, đừng giả định có cùng hành vi.

### 14.2. CPU usage cao nhưng throughput không tăng

Kiểm tra:

- Worker nào đang bận CPU.
- CPU throttling có tăng không.
- TLS handshake hoặc compression có tiêu thụ CPU lớn không.
- Backend có trả response đủ nhanh không.
- Request có dùng regex nặng hoặc module xử lý CPU dài không.
- Load generator có đủ khả năng tạo tải không.

Tăng worker chỉ hữu ích nếu có CPU capacity thực sự còn trống hoặc tải hiện tại chưa được phân phối hợp lý.

### 14.3. CPU usage thấp nhưng latency cao

Có thể đang chờ:

- Upstream response.
- DNS resolution.
- Disk I/O.
- Network.
- Connection pool.
- Lock hoặc queue ở backend.

Tăng worker thường không sửa được nguyên nhân. Đo request time và upstream response time ở HTTP access log; kiểm tra error log, backend metrics và network.

### 14.4. Lỗi worker_connections vượt file resource limit

Thông báo có thể tương tự:

~~~text
worker_connections are not enough
worker_connections exceed open file resource limit
~~~

Kiểm tra:

- worker_connections trong events.
- worker_rlimit_nofile trong main context.
- LimitNOFILE của systemd hoặc ulimit.
- Process limits tại /proc/WORKER_PID/limits.
- Số descriptor đang mở trên từng worker.
- Số upstream/client sockets và file tĩnh đang mở.

Không tăng worker_connections nếu RLIMIT_NOFILE thấp hơn. Cũng không tăng RLIMIT_NOFILE mà quên giới hạn hệ thống/container.

### 14.5. Worker bị CPU throttling

Kiểm tra cgroup v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Nếu quota thấp và throttling tăng, cần đánh giá lại CPU limit hoặc worker count. Tăng worker không tăng quota. Nếu có thể, phối hợp với cấu hình resource limit của container/orchestrator.

### 14.6. Affinity làm hiệu năng giảm

Nguyên nhân:

- Mask trỏ vào CPU không được phép.
- Nhiều worker cùng pin vào một CPU.
- NUMA memory locality không phù hợp.
- Một CPU bị tải nặng trong khi CPU khác rảnh.
- Scheduler bị mất quyền điều phối linh hoạt.

Bỏ affinity, chạy lại benchmark và so sánh. Không coi pin CPU là bước tối ưu bắt buộc.

## 15. Reload và graceful shutdown khi thay đổi worker

Khi thay đổi worker_processes hoặc CPU affinity, Nginx cần đọc cấu hình mới và tạo worker theo cấu hình đó.

Kiểm tra trước reload:

~~~bash
nginx -t
~~~

Sau đó reload qua service manager hoặc lệnh phù hợp với instance:

~~~bash
nginx -s reload
~~~

Master process tạo worker mới theo cấu hình mới và yêu cầu worker cũ shutdown một cách graceful. Worker cũ có thể tiếp tục xử lý connection hiện tại trong lúc drain.

Directive **worker_shutdown_timeout** đặt thời gian tối đa chờ worker graceful shutdown; khi hết thời gian, Nginx cố đóng các connection còn mở để hoàn tất shutdown.

Directive này xuất hiện từ Nginx 1.11.11.

~~~nginx
worker_shutdown_timeout 30s;
~~~

Chọn timeout theo loại traffic. WebSocket, gRPC streaming hoặc TCP connection dài có thể cần thời gian drain khác HTTP request ngắn. Thay đổi worker không nên khiến client bị ngắt bất ngờ nếu ứng dụng cần graceful reconnect.

## 16. Checklist trước khi đưa vào production

### CPU capacity

1. Xác định số CPU online trên host.
2. Kiểm tra CPU affinity/cpuset hiệu lực của Nginx.
3. Kiểm tra CPU quota cgroup v1/v2.
4. Phân biệt CPU quota với CPU shares/weight.
5. Xem cpu.stat để phát hiện throttling.
6. Với container, xác nhận worker_processes auto có phù hợp với giới hạn thực tế không.

### Worker và affinity

7. Chọn worker_processes cố định hoặc auto theo môi trường.
8. Kiểm tra số worker process thực tế sau start/reload.
9. Chỉ bật worker_cpu_affinity khi có lý do và benchmark chứng minh lợi ích.
10. Không dùng bitmask không tương thích cpuset.
11. Đánh giá memory/process overhead khi tăng worker.
12. Kiểm tra thread pool riêng nếu workload file I/O phù hợp.

### Connections và file descriptors

13. Chọn worker_connections theo số client và upstream sockets.
14. Nhớ rằng worker_connections tính tất cả connection của worker.
15. Đặt worker_rlimit_nofile phù hợp.
16. Kiểm tra LimitNOFILE/ulimit và process limits.
17. Theo dõi descriptor usage, active connections và memory.
18. Để headroom cho listener, log, cache và connection phụ.

### Benchmark và vận hành

19. Đo baseline trước khi thay đổi.
20. Chỉ thay một biến trong mỗi lượt thử.
21. Đo requests/s, p95/p99, error rate và upstream latency.
22. Đo CPU per worker, cgroup throttling và memory.
23. Lặp benchmark với workload gần production.
24. Chạy nginx -t trước reload.
25. Có rollback và theo dõi sau thay đổi.
26. Kiểm tra graceful shutdown cho connection dài.

~~~mermaid
flowchart TD
    A["Bắt đầu tuning"] --> B["Đọc CPU online"]
    B --> C["Đọc cpuset hiệu lực"]
    C --> D["Đọc quota và throttling"]
    D --> E["Chọn worker_processes ban đầu"]
    E --> F["Chọn worker_connections và FD limit"]
    F --> G["Benchmark workload đại diện"]
    G --> H{"Latency và throughput tốt hơn?"}
    H -->|"Có, ổn định"| I["Kiểm tra memory, FD, throttling"]
    H -->|"Không"| J["Quay lại cấu hình trước\nvà tìm nút thắt khác"]
    I --> K{"Tài nguyên còn headroom?"}
    K -->|"Có"| L["Rollout từng bước"]
    K -->|"Không"| J
    L --> M["Theo dõi production"]
~~~

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Master process và worker process có nhiệm vụ khác nhau thế nào?

**Câu 2.** Vì sao một worker Nginx có thể xử lý nhiều connection cùng lúc?

**Câu 3.** worker_processes nằm trong context nào?

**Câu 4.** Giá trị mặc định của worker_processes là bao nhiêu?

**Câu 5.** worker_processes auto có nghĩa là luôn tôn trọng CPU quota phân số của container không?

**Câu 6.** Phân biệt CPU online, cpuset và CPU quota.

**Câu 7.** cpu.max có định dạng nào và cách tính CPU capacity ra sao?

**Câu 8.** cpuset.cpus.effective cho biết điều gì?

**Câu 9.** cpu.stat giúp phát hiện vấn đề gì?

**Câu 10.** Vì sao container quota 1.5 CPU có thể thử hai worker nhưng không có nghĩa nó được cấp hai CPU đầy đủ?

**Câu 11.** worker_cpu_affinity dùng để làm gì?

**Câu 12.** worker_cpu_affinity auto có thay thế CPU quota không?

**Câu 13.** worker_connections có tính upstream connections không?

**Câu 14.** Vì sao worker_processes nhân worker_connections không phải số client connection chắc chắn?

**Câu 15.** worker_rlimit_nofile ảnh hưởng tới điều gì?

**Câu 16.** Khi Nginx báo worker_connections vượt file resource limit, cần kiểm tra những giới hạn nào?

**Câu 17.** Khi nào tăng worker_processes có thể giúp throughput?

**Câu 18.** Khi backend chậm, vì sao tăng worker có thể không giúp?

**Câu 19.** Thread pool khác worker process thế nào?

**Câu 20.** Những chỉ số nào nên đo khi benchmark worker count?

**Câu 21.** Vì sao cần theo dõi throttling trong container?

**Câu 22.** worker_shutdown_timeout có tác dụng gì khi reload?

### Đáp án tham khảo

1. Master đọc cấu hình và quản lý worker; worker thực hiện xử lý traffic.
2. Vì worker dùng event-driven, non-blocking I/O và event loop thay vì chờ đồng bộ từng socket.
3. Main context.
4. Một worker process.
5. Không nên giả định như vậy; auto tự phát hiện CPU theo khả năng của Nginx, còn quota cgroup giới hạn CPU time riêng.
6. CPU online là CPU đang hoạt động; cpuset là CPU ID process được phép chạy; quota là tổng CPU time được cấp theo chu kỳ.
7. Hai số MAX và PERIOD theo microsecond; CPU capacity xấp xỉ MAX chia PERIOD, nếu MAX là max thì không có quota ở cấp đó.
8. Các CPU online thực sự được cấp cho cgroup sau khi áp dụng ràng buộc từ parent.
9. Tổng CPU usage và số chu kỳ/thời gian bị throttle do bandwidth limit.
10. Hai worker chia sẻ tổng quota 1.5 CPU; số process không làm tăng CPU time được cấp.
11. Gắn worker vào tập CPU cụ thể để kiểm soát nơi worker được chạy.
12. Không; affinity giới hạn CPU ID, quota giới hạn tổng CPU time.
13. Có; nó tính tất cả connection của worker, gồm cả kết nối tới upstream.
14. Vì mỗi client proxy thường còn cần upstream socket, cùng các descriptor khác và giới hạn OS.
15. Giới hạn file descriptor tối đa mà worker có thể mở.
16. worker_connections, worker_rlimit_nofile, service ulimit/LimitNOFILE và process limits.
17. Khi có CPU capacity và worker hiện tại là nút thắt CPU.
18. Vì thời gian chờ nằm ở backend hoặc I/O; thêm worker không làm upstream xử lý nhanh hơn.
19. Thread pool xử lý một số tác vụ file I/O đa luồng được hỗ trợ; worker process chạy event loop và xử lý traffic.
20. RPS, p95/p99 latency, error rate, CPU, throttling, memory, FD, active connections và upstream latency.
21. Quota có thể khiến worker bị dừng cấp CPU trong một phần chu kỳ, làm latency tăng dù host còn CPU.
22. Đặt thời gian tối đa để worker cũ drain connection trước khi Nginx đóng các connection còn mở.

## 18. Tài liệu tham khảo

- [Nginx Core functionality](https://nginx.org/en/docs/ngx_core_module.html) — worker_processes, worker_cpu_affinity, worker_rlimit_nofile, worker_shutdown_timeout và thread_pool.
- [NGINX Control Processes at Runtime](https://docs.nginx.com/nginx/admin-guide/basic-functionality/runtime-control/) — vai trò master/worker và điều khiển process.
- [Docker: Running containers](https://docs.docker.com/engine/containers/run/) — CPU quota, cpuset và giới hạn tài nguyên container.
- [Linux Kernel: Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — cpu.max, cpu.stat và cpuset.cpus.effective.
- [Official NGINX Docker image worker autotune script](https://github.com/nginx/docker-nginx/blob/master/entrypoint/30-tune-worker-processes.sh) — ví dụ cơ chế entrypoint đọc CPU online, cpuset và quota để điều chỉnh worker count.
- [Nginx upstream issue #2031](https://github.com/nginx/nginx/issues/2031) — theo dõi yêu cầu làm worker_processes auto tôn trọng cgroup CPU bandwidth limit.

**Kết luận:** chọn worker_processes theo CPU capacity mà Nginx thực sự được phép dùng, rồi kiểm chứng bằng benchmark. Trong container, phải tách CPU online, cpuset và quota; worker_processes auto không nên được mặc định là đã hiểu quota phân số. Kết hợp số worker với worker_connections và giới hạn file descriptor, theo dõi memory/throttling, và chỉ dùng CPU affinity khi số liệu chứng minh lợi ích.
