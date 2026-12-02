# Giới hạn bộ nhớ cứng, giới hạn mềm và vùng nhớ của ứng dụng

Trong chương **Giới hạn tài nguyên và đọc hành vi của cgroups**, bài học này giải thích cách Linux kiểm soát bộ nhớ của container bằng cgroups, cách phân biệt giới hạn bộ nhớ cứng với ngưỡng mềm và cách các vùng nhớ của ứng dụng được tính vào ngân sách. Người vận hành cần hiểu cả giới hạn ở cấp container lẫn nhu cầu bên trong tiến trình để tránh OOM, giảm hiệu năng hoặc đặt ngưỡng quá thấp khiến ứng dụng liên tục chịu áp lực thu hồi bộ nhớ.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Giới hạn bộ nhớ là một phần của quản lý tài nguyên: cgroups áp dụng ngân sách cho nhóm tiến trình container, còn runtime và ứng dụng phải được cấu hình để hoạt động an toàn bên trong ngân sách đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của memory controller trong cgroups.
- Phân biệt hard limit, soft limit, memory reservation và memory pressure.
- Hiểu các khác biệt chính giữa cgroups v1 và cgroups v2.
- Nhận diện heap, stack, native memory, direct buffer, memory-mapped file và page cache.
- Giải thích vì sao bộ nhớ của tiến trình/container lớn hơn heap của ứng dụng.
- Cấu hình giới hạn bộ nhớ và swap cho container bằng Docker.
- Khai báo giới hạn và reservation trong Docker Compose.
- Quan sát mức sử dụng, ngưỡng và sự kiện OOM từ Docker và cgroup filesystem.
- Phân tích nguyên nhân OOM và điều chỉnh ngân sách theo tải thực tế.
- Thiết kế kiểm thử tải và cảnh báo để phát hiện memory pressure trước khi container bị kill.

## 1. Vì sao container cần giới hạn bộ nhớ?

Container dùng chung Linux kernel với host. Nếu một tiến trình tăng bộ nhớ không kiểm soát, nó có thể tiêu thụ phần lớn RAM vật lý và ảnh hưởng đến các workload khác. Cgroups cho phép kernel nhóm tiến trình và áp dụng chính sách tài nguyên cho nhóm đó, trong đó có giới hạn bộ nhớ.

Ví dụ một host chạy nhiều thành phần:

~~~text
Linux host: RAM 16 GiB
    |
    +-- container api       memory budget 2 GiB
    +-- container worker    memory budget 4 GiB
    +-- container database  memory budget 6 GiB
    +-- hệ điều hành/daemon  phần còn lại
~~~

Các con số trên chỉ minh họa cách phân bổ ngân sách. Không nên cộng giới hạn container đúng bằng toàn bộ RAM host mà không dành chỗ cho kernel, daemon, page cache và tiến trình quản trị. Nếu tất cả container đồng thời chạm giới hạn, host vẫn có thể chịu áp lực bộ nhớ tổng thể.

Giới hạn bộ nhớ giúp:

- Ngăn một workload đơn lẻ chiếm hết RAM của host.
- Tạo ngân sách có thể dự đoán cho từng service.
- Giảm tác động lan truyền khi một ứng dụng rò rỉ bộ nhớ.
- Hỗ trợ lập kế hoạch capacity và autoscaling.
- Phát hiện sớm ứng dụng vượt nhu cầu thiết kế.

Giới hạn không làm ứng dụng tự dùng ít bộ nhớ hơn. Nếu cấu hình thấp hơn nhu cầu thực, ứng dụng có thể bị reclaim mạnh, chậm, thất bại cấp phát hoặc bị kernel kết thúc do OOM.

## 2. Memory controller của cgroups hoạt động ở đâu?

Cgroups (control groups) là cơ chế Linux kernel để tổ chức tiến trình thành các nhóm và kiểm soát tài nguyên như CPU, memory và I/O. Runtime container tạo hoặc sử dụng cgroup cho container, sau đó ghi cấu hình tài nguyên vào cgroup tương ứng.

Một mô hình đơn giản:

~~~text
Host cgroup hierarchy
    |
    +-- system.slice
    |
    +-- docker / container runtime
          |
          +-- container A cgroup
          |      +-- memory accounting
          |      +-- memory limit
          |      +-- OOM events
          |
          +-- container B cgroup
                 +-- memory accounting
                 +-- memory limit
                 +-- OOM events
~~~

Memory controller theo dõi lượng bộ nhớ được tính cho cgroup và áp dụng các giới hạn. Tùy phiên bản kernel và cgroup mode, số liệu có thể bao gồm anonymous memory, file-backed memory, page cache, shared memory và một số loại bộ nhớ kernel được tính theo chính sách của controller.

Container không có RAM vật lý riêng. Kernel quản lý bộ nhớ chung của host nhưng tính toán và áp dụng giới hạn theo cgroup. Một container có thể nhìn thấy tổng RAM của host trong một số công cụ nếu môi trường không cung cấp thông tin giới hạn phù hợp; vì vậy cần kiểm tra cgroup limit thay vì chỉ tin vào kết quả lệnh free bên trong container.

## 3. Giới hạn cứng (hard limit)

Hard limit là ngưỡng tối đa mà cgroup được phép sử dụng theo memory controller. Trong cgroups v2, file quan trọng là memory.max. Khi cgroup chạm ngưỡng, kernel cố gắng thu hồi bộ nhớ có thể reclaim. Nếu không thể giải phóng đủ để đáp ứng yêu cầu cấp phát, một OOM condition có thể xảy ra và tiến trình trong cgroup có thể bị kill.

Docker cung cấp tùy chọn --memory, thường được gọi là memory limit:

~~~bash
docker run -d \
  --name api \
  --memory 512m \
  nginx:alpine
~~~

Lệnh trên đặt giới hạn bộ nhớ 512 MiB cho container. Nếu workload cần nhiều hơn, kernel có thể reclaim cache hoặc kích hoạt xử lý OOM tùy trạng thái hệ thống và cấu hình swap.

Một hard limit quá thấp có thể dẫn đến:

- Container bị OOMKilled.
- Tiến trình con bị kết thúc trong khi container chính vẫn còn trạng thái running.
- Request lỗi do cấp phát bộ nhớ thất bại.
- Garbage collection chạy dày hơn và tăng độ trễ.
- Database hoặc runtime bị crash nếu không xử lý được áp lực bộ nhớ.

Hard limit là rào chắn bảo vệ host, không phải mục tiêu sử dụng. Nếu ứng dụng thường xuyên chạm ngưỡng, cần xem lại heap, concurrency, cache, batch size, memory leak và kích thước workload.

## 4. Giới hạn mềm, reservation và memory pressure

Thuật ngữ “soft limit” thường được dùng để mô tả mức bộ nhớ mong muốn hoặc ngưỡng ưu tiên thấp hơn hard limit. Cách triển khai cụ thể khác nhau giữa cgroups v1, cgroups v2 và runtime.

Docker cung cấp tùy chọn:

~~~bash
docker run -d \
  --name api \
  --memory 1g \
  --memory-reservation 700m \
  nginx:alpine
~~~

Trong Docker CLI, --memory-reservation đặt memory reservation (mức mềm). Đây không phải giới hạn cứng tương đương --memory. Reservation được dùng khi host chịu áp lực bộ nhớ để kernel/runtime có thể ưu tiên reclaim từ container vượt mức reservation. Nó không bảo đảm container luôn được cấp đúng lượng RAM đó và không ngăn container tăng đến hard limit nếu tài nguyên còn sẵn.

Một số điểm cần phân biệt:

- **Reservation/soft limit:** mức mong muốn hoặc ngưỡng ưu tiên khi tranh chấp bộ nhớ.
- **Hard limit:** mức tối đa cgroup được phép sử dụng.
- **Memory pressure:** tình trạng hệ thống phải thu hồi trang bộ nhớ hoặc gặp khó khăn khi đáp ứng yêu cầu cấp phát.
- **OOM:** tình huống không thể đáp ứng yêu cầu bộ nhớ và kernel phải chọn tiến trình để kết thúc theo chính sách OOM.

Reservation nên nhỏ hơn hoặc bằng hard limit. Đặt reservation quá gần hard limit có thể làm giảm tính linh hoạt khi host cần phân phối RAM cho workload khác. Đặt reservation quá thấp cũng có thể khiến container bị reclaim sớm hơn mức ứng dụng chịu được.

### Cgroups v1 và v2 không biểu diễn soft limit giống nhau

Trong cgroups v1, memory controller có các file như:

- memory.limit_in_bytes: giới hạn bộ nhớ cứng.
- memory.soft_limit_in_bytes: ngưỡng mềm.
- memory.usage_in_bytes: mức sử dụng được tính.
- memory.failcnt: số lần giới hạn gây thất bại cấp phát theo cách controller ghi nhận.
- memory.stat: thống kê các loại bộ nhớ.

Soft limit v1 có ngữ nghĩa ưu tiên reclaim tương đối; nó không phải một reservation được bảo đảm và cũng không phải ngưỡng kill tức thời.

Trong cgroups v2, mô hình chính sử dụng:

- memory.max: giới hạn cứng.
- memory.high: ngưỡng áp lực/reclaim; vượt ngưỡng này sẽ khiến tiến trình bị throttle hoặc chịu reclaim mạnh hơn.
- memory.current: mức sử dụng hiện tại.
- memory.events: các bộ đếm sự kiện memory pressure/OOM.
- memory.stat: thống kê chi tiết.

memory.high không giống hoàn toàn memory.soft_limit_in_bytes của v1. Đây là ngưỡng điều tiết áp lực: khi vượt qua, kernel cố gắng reclaim và làm chậm workload để giữ mức sử dụng trong phạm vi kiểm soát. memory.max vẫn là hard limit.

Docker CLI và runtime có thể ánh xạ các tùy chọn API sang cgroup files khác nhau tùy kernel, cgroup version và phiên bản Docker. Khi cần chẩn đoán chính xác, hãy đọc cgroup files thực tế của container thay vì suy luận từ tên tùy chọn.

## 5. Cgroups v2: memory.high, memory.max và sự kiện

Trên hệ thống dùng cgroups v2, các file memory controller thường nằm trong cgroup directory của container.

| File | Vai trò |
|---|---|
| memory.current | Bộ nhớ hiện được tính cho cgroup và các descendant theo phạm vi file |
| memory.max | Giới hạn cứng; giá trị max biểu thị không đặt giới hạn tại cấp này |
| memory.high | Ngưỡng áp lực; vượt ngưỡng khiến kernel reclaim/throttle |
| memory.low | Mức bảo vệ tương đối cho bộ nhớ của cgroup khi reclaim |
| memory.min | Mức bảo vệ mạnh hơn, có thể làm giảm bộ nhớ reclaim được từ cgroup |
| memory.events | Bộ đếm sự kiện như high, max, oom và oom_kill |
| memory.stat | Phân rã bộ nhớ theo loại |
| memory.swap.current | Swap đang được tính cho cgroup |
| memory.swap.max | Giới hạn swap riêng của cgroup |

Không phải mọi file đều có mặt hoặc có thể ghi trong mọi môi trường. Quyền truy cập phụ thuộc host, cgroup namespace, quyền root và cấu hình runtime.

Ví dụ đọc số liệu từ cgroup mà tiến trình container đang thuộc về trên Linux host:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' api)
cat /proc/"$PID"/cgroup
~~~

Trên cgroups v2, dòng cgroup thường có dạng 0::/some/path. Có thể tìm cgroup directory tương ứng bên dưới /sys/fs/cgroup, nhưng đường dẫn cụ thể phụ thuộc cgroup namespace và cách runtime tổ chức hierarchy.

Nếu đang ở trong container, có thể xem mount cgroup:

~~~bash
mount | grep cgroup
cat /proc/self/cgroup
~~~

Tránh ghi trực tiếp vào cgroup files của container do runtime quản lý nếu không có quy trình vận hành rõ ràng. Ưu tiên cấu hình bằng Docker/Compose/orchestrator để trạng thái mong muốn được quản lý nhất quán.

## 6. Vùng nhớ của một ứng dụng

Ứng dụng không chỉ dùng heap. Một tiến trình có nhiều vùng nhớ và nhiều loại allocation khác nhau. Tổng bộ nhớ được tính cho container có thể lớn hơn đáng kể so với heap mà developer quan sát trong runtime.

Các vùng phổ biến:

~~~text
Process memory
    |
    +-- Code / executable mappings
    +-- Heap
    |     +-- object, allocation động
    |
    +-- Thread stacks
    |     +-- stack riêng cho từng thread
    |
    +-- Native allocations
    |     +-- thư viện C/C++, runtime, allocator
    |
    +-- Direct buffers / off-heap
    |
    +-- Memory-mapped files
    |
    +-- Shared memory
    |
    +-- File-backed pages / page cache
~~~

### Heap

Heap là vùng cấp phát động cho object hoặc cấu trúc dữ liệu trong nhiều runtime. Ví dụ Java heap chứa object do garbage collector quản lý. Ở ứng dụng C/C++, heap thường được dùng qua malloc/new hoặc allocator tương ứng.

Heap có thể tăng theo số request đồng thời, kích thước cache, batch và số object sống lâu. Giới hạn heap không đồng nghĩa giới hạn toàn bộ process memory.

### Stack

Mỗi thread thường có stack riêng để lưu frame gọi hàm, biến cục bộ và trạng thái thực thi. Số lượng thread lớn hoặc stack size cao làm tăng không gian địa chỉ và có thể làm tăng bộ nhớ resident. Với Java, thread stack thường được cấu hình qua tùy chọn runtime như -Xss.

### Native memory và off-heap

Native memory đến từ runtime, thư viện hệ thống, allocator, JNI, compression, TLS, networking hoặc cấu trúc dữ liệu ngoài heap. Java có thể dùng direct byte buffer, metaspace, code cache và native library. Các thành phần này không nhất thiết xuất hiện trong số liệu heap của garbage collector nhưng vẫn tiêu thụ ngân sách container.

### Memory-mapped files

Ứng dụng có thể ánh xạ file vào address space bằng mmap hoặc cơ chế tương đương. Các trang được truy cập có thể trở thành resident và được tính vào memory accounting theo loại page. Database engine và runtime có thể dùng mmap để đọc file hoặc quản lý dữ liệu.

### Shared memory và tmpfs

Shared memory cho phép nhiều tiến trình cùng truy cập vùng dữ liệu. Docker thường cung cấp /dev/shm trong container; kích thước mặc định và giới hạn có thể ảnh hưởng ứng dụng dùng shared memory. tmpfs cũng tiêu thụ RAM và được tính vào ngân sách bộ nhớ liên quan; dữ liệu tmpfs không phải “miễn phí” vì nằm trong filesystem ảo.

### Page cache và file-backed memory

Kernel dùng page cache để lưu trang file đã đọc hoặc ghi nhằm tăng hiệu năng I/O. File-backed pages có thể được reclaim trong một số điều kiện, nhưng vẫn có thể được tính trong memory accounting của cgroup. Do đó, một workload đọc nhiều file có thể dùng bộ nhớ đáng kể dù heap không tăng.

## 7. RSS, virtual memory và memory usage không phải một khái niệm

Khi quan sát bộ nhớ, cần hiểu chỉ số đang xem:

- **Virtual memory / VSZ:** không gian địa chỉ ảo mà process đã ánh xạ hoặc dành chỗ; không đồng nghĩa toàn bộ lượng RAM vật lý đang dùng.
- **RSS (resident set size):** số trang hiện đang resident trong RAM của process, nhưng cách cộng các trang shared có thể làm số liệu tổng theo process bị đếm lặp.
- **PSS (proportional set size):** phân bổ tỷ lệ trang shared cho các process cùng dùng, hữu ích hơn khi phân tích chia sẻ.
- **Heap used:** phần heap runtime đang sử dụng theo bộ quản lý heap; không bao gồm mọi vùng native hoặc cache.
- **Cgroup memory usage:** số liệu kernel tính cho nhóm tiến trình theo memory controller; có thể bao gồm nhiều loại page và bộ nhớ liên quan ngoài heap.
- **Swap usage:** phần bộ nhớ được đưa ra swap theo chính sách và cấu hình.

Không so sánh trực tiếp heap used với cgroup memory.current như thể chúng phải bằng nhau. Hai số liệu đo các phạm vi khác nhau.

Ví dụ, Java heap đang dùng 300 MiB nhưng container dùng 620 MiB có thể là bình thường nếu còn metaspace, code cache, thread stacks, direct buffers, native allocations và page cache. Ngược lại, heap tăng nhanh trong khi RSS/cgroup memory ổn định có thể liên quan đến garbage collection, committed heap chưa resident hoặc cách runtime báo số liệu.

## 8. Ngân sách bộ nhớ cho ứng dụng Java

Với Java, heap thường là thành phần lớn nhưng không phải toàn bộ bộ nhớ container. Một mô hình ngân sách:

~~~text
Container memory limit: 1 GiB
    |
    +-- Java heap                 600 MiB
    +-- Metaspace                  80 MiB
    +-- Code cache                 40 MiB
    +-- Thread stacks             100 MiB
    +-- Direct / native buffers    80 MiB
    +-- JVM / native overhead      50 MiB
    +-- Page cache / other         50 MiB
                               ----------
                                  1000 MiB
~~~

Các con số chỉ minh họa, không phải cấu hình khuyến nghị chung. Phải đo ứng dụng thực tế, tải đỉnh và overhead của runtime.

Ví dụ cấu hình Java:

~~~bash
java \
  -XX:MaxRAMPercentage=60 \
  -XX:InitialRAMPercentage=30 \
  -XX:MaxDirectMemorySize=96m \
  -Xss512k \
  -jar app.jar
~~~

Ý nghĩa khái quát:

- MaxRAMPercentage điều khiển tỷ lệ RAM tối đa runtime dùng để tính heap tối đa trong môi trường hỗ trợ container awareness.
- InitialRAMPercentage ảnh hưởng heap ban đầu.
- MaxDirectMemorySize giới hạn direct memory theo cơ chế JVM.
- Xss đặt kích thước stack cho mỗi thread.

Không nên đặt MaxRAMPercentage quá cao vì heap sẽ chiếm phần lớn cgroup budget và để lại ít chỗ cho metaspace, thread stacks, direct buffer, JNI và native libraries. Hãy xác minh phiên bản JDK có container awareness và nhận diện đúng cgroup limit. Các phiên bản JDK cũ hoặc cấu hình đặc biệt có thể tính heap dựa trên host memory thay vì giới hạn container.

Có thể dùng Native Memory Tracking nếu cần điều tra JVM native memory, nhưng NMT có overhead và cần bật lúc khởi chạy. Các lệnh như jcmd VM.native_memory summary và công cụ metrics của JVM giúp phân tích, nhưng không thay thế số liệu cgroup.

## 9. Ví dụ ngân sách cho ứng dụng khác

### Node.js

Node.js có heap V8, external memory, ArrayBuffer/Buffer, native addon, thread pool và bộ nhớ của thư viện hệ thống. Tùy phiên bản, V8 có thể tự nhận diện giới hạn container hoặc cần cấu hình heap rõ ràng.

Tùy chọn --max-old-space-size giới hạn một phần heap V8, không phải tổng memory container. Nếu đặt heap tối đa gần bằng cgroup hard limit, process vẫn có thể bị OOM vì còn Buffer, native addon, stack và page cache.

### Python

Python process dùng heap của interpreter và allocator, native extension như NumPy có thể cấp phát ngoài heap Python, đồng thời có thread stack, mmap và page cache. Một tiến trình worker có thể tăng bộ nhớ theo số worker/process và dữ liệu được nhân bản.

Khi dùng multiprocessing, cần phân biệt copy-on-write với bản sao vật lý thực sự. Các trang shared có thể được tính khác nhau trong RSS/PSS và cgroup accounting. Đừng cộng RSS của mọi worker một cách máy móc để suy ra mức sử dụng thực của container.

### Database

Database có buffer pool, shared memory, connection state, sort/hash memory, cache và page cache. Cấu hình cache nội bộ quá lớn có thể cộng dồn với memory overhead khác rồi vượt container limit. Database nên được cấu hình theo tổng cgroup budget và concurrency, không chỉ theo RAM host.

## 10. Cấu hình memory hard limit và reservation bằng Docker

Ví dụ đặt hard limit 1 GiB và reservation 700 MiB:

~~~bash
docker run -d \
  --name api \
  --memory 1g \
  --memory-reservation 700m \
  --memory-swap 2g \
  nginx:alpine
~~~

Ý nghĩa:

- --memory 1g: hard limit RAM cho container.
- --memory-reservation 700m: mức mềm/reservation, có tác dụng khi host chịu áp lực.
- --memory-swap 2g: tổng memory + swap mà container được phép dùng theo ngữ nghĩa Docker CLI, không phải 2 GiB swap riêng.

Nếu --memory-swap bằng --memory, container không được dùng swap theo cấu hình Docker. Nếu không đặt, giá trị mặc định phụ thuộc host swap và cấu hình daemon; trên Linux, Docker có thể cho phép tổng memory+swap lớn hơn memory limit. Hãy kiểm tra tài liệu đúng phiên bản và trạng thái swap của host.

Ví dụ không cho phép swap:

~~~bash
docker run -d \
  --name api-no-swap \
  --memory 512m \
  --memory-swap 512m \
  nginx:alpine
~~~

Không phải host nào cũng có swap hoặc cho phép container dùng swap. Một số nền tảng managed và Docker Desktop có hành vi khác với Linux Engine trực tiếp.

### Kiểm tra cấu hình sau khi tạo container

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' api
docker inspect --format '{{.HostConfig.MemoryReservation}}' api
docker inspect --format '{{.HostConfig.MemorySwap}}' api
~~~

Các giá trị inspect thường được biểu diễn bằng byte. Kết quả cho biết cấu hình daemon nhận, nhưng để hiểu hành vi kernel cần đối chiếu cgroup files và số liệu thực tế.

## 11. Khai báo giới hạn bộ nhớ trong Docker Compose

Compose có thể khai báo giới hạn ở cấp service. Ví dụ dùng các trường tương thích Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 1g
    mem_reservation: 700m
~~~

Một cách khai báo tài nguyên theo cấu trúc deploy:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      resources:
        limits:
          memory: 1G
        reservations:
          memory: 700M
~~~

Khả năng áp dụng các trường deploy phụ thuộc phiên bản Docker Compose và môi trường triển khai. Với Compose standalone hiện đại, nhiều trường deploy được hỗ trợ, nhưng cần kiểm tra bằng lệnh config và inspect container sau khi up.

Không khai báo đồng thời mem_limit và deploy.resources.limits.memory với giá trị mâu thuẫn. Tùy phiên bản, Compose có thể từ chối cấu hình hoặc tạo kết quả không như mong muốn.

Kiểm tra cấu hình đã được Compose phân tích:

~~~bash
docker compose config
~~~

Sau đó tạo container và xác nhận runtime:

~~~bash
docker compose up -d
docker compose ps
docker inspect <container-name>
~~~

Compose file mô tả trạng thái mong muốn; inspect phản ánh cấu hình mà Docker daemon đã nhận. Luôn xác minh cả hai khi triển khai tài nguyên quan trọng.

## 12. Quan sát mức sử dụng bằng docker stats

Lệnh nhanh:

~~~bash
docker stats
~~~

Hoặc chọn container:

~~~bash
docker stats api
~~~

Các cột thường có:

- **MEM USAGE / LIMIT:** bộ nhớ đang sử dụng so với giới hạn.
- **MEM %:** tỷ lệ sử dụng so với giới hạn.
- **CPU %:** mức sử dụng CPU.
- **NET I/O:** lưu lượng mạng.
- **BLOCK I/O:** lưu lượng block I/O.
- **PIDS:** số tiến trình.

docker stats phù hợp quan sát nhanh nhưng không giải thích chi tiết heap, page cache hoặc loại memory. Số liệu được trình bày có thể được điều chỉnh theo cgroup version và cách Docker tổng hợp cache.

Dùng chế độ không stream để lấy một mẫu:

~~~bash
docker stats --no-stream api
~~~

Nếu MEM USAGE tăng dần qua thời gian, cần phân tích xem đó là cache có thể reclaim, heap tăng, native memory leak hay workload tăng. Một ảnh chụp duy nhất không đủ kết luận memory leak.

## 13. Đọc cgroup memory files trên Linux

Trên cgroups v2, sau khi xác định cgroup path từ PID:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' api)
cat /proc/"$PID"/cgroup
~~~

Tìm thư mục cgroup tương ứng dưới /sys/fs/cgroup, sau đó đọc:

~~~bash
cat /sys/fs/cgroup/<container-cgroup>/memory.current
cat /sys/fs/cgroup/<container-cgroup>/memory.max
cat /sys/fs/cgroup/<container-cgroup>/memory.high
cat /sys/fs/cgroup/<container-cgroup>/memory.events
cat /sys/fs/cgroup/<container-cgroup>/memory.stat
~~~

Đường dẫn trên chỉ là placeholder. Cgroup path thực tế phụ thuộc systemd, Docker driver, cgroup namespace và cấu trúc hierarchy. Nếu container nằm trong cgroup con, số liệu ở thư mục cha có thể bao gồm các descendant.

Có thể kiểm tra cgroup mode của host:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

Kết quả cgroup2fs thường cho biết cgroups v2. Trên cgroups v1, controller memory có mount riêng và tên file khác.

Nếu đang ở trong container, có thể xem mount cgroup:

~~~bash
mount | grep cgroup
cat /proc/self/cgroup
~~~

Tránh ghi trực tiếp vào cgroup files của container do runtime quản lý nếu không có quy trình vận hành rõ ràng. Ưu tiên cấu hình bằng Docker/Compose/orchestrator để trạng thái mong muốn được quản lý nhất quán.

## 14. Hiểu memory.stat: anonymous, file và cache

memory.stat cung cấp phân rã bộ nhớ theo nhóm. Trên cgroups v2, các trường phổ biến gồm:

- anon: anonymous memory, thường bao gồm heap, stack và các allocation không gắn trực tiếp với file.
- file: file-backed memory, bao gồm page cache và một số trang ánh xạ file.
- kernel: bộ nhớ kernel được tính cho cgroup.
- kernel_stack: kernel stack của task.
- pagetables: page table memory.
- sock: bộ nhớ socket được tính theo controller.
- shmem: shared memory và tmpfs.
- file_mapped: file-backed pages được map vào address space.
- inactive_file, active_file, inactive_anon, active_anon: các nhóm trang theo trạng thái reclaim.

Tên trường và cách accounting phụ thuộc kernel. Không phải mọi loại memory đều có thể cộng đơn giản để khớp memory.current do có trường thống kê con, vùng chồng lấp hoặc metadata khác.

Nếu file cache lớn, kernel có thể reclaim một phần khi cần. Nếu anonymous memory tăng liên tục, cần xem heap, native allocation, stack và số lượng process. Nếu shmem tăng, kiểm tra tmpfs, /dev/shm và ứng dụng dùng shared memory.

## 15. OOM killer và trạng thái OOMKilled

Khi cgroup vượt hard limit và không thể reclaim đủ bộ nhớ, kernel có thể kích hoạt OOM handling. Kernel chọn tiến trình để kết thúc theo chính sách OOM, có xét điểm OOM score và các ràng buộc cgroup.

Trong Docker, container có thể hiển thị trạng thái OOMKilled:

~~~bash
docker inspect --format '{{.State.OOMKilled}}' api
docker inspect --format '{{.State.ExitCode}}' api
docker inspect --format '{{.State.Status}}' api
~~~

Exit code 137 thường liên quan đến tiến trình nhận SIGKILL, nhưng không phải bằng chứng duy nhất cho OOM. Tiến trình cũng có thể bị kill bởi người quản trị hoặc hệ thống giám sát. Kết hợp OOMKilled, memory.events, kernel log và thời điểm sự cố để xác định nguyên nhân.

Xem kernel log trên Linux host:

~~~bash
sudo journalctl -k --since "15 minutes ago"
~~~

Hoặc:

~~~bash
dmesg -T | grep -i -E 'oom|killed process|memory cgroup'
~~~

Quyền truy cập kernel log có thể bị giới hạn. Docker Desktop và môi trường managed có thể không cung cấp trực tiếp log kernel của Linux VM.

Không tắt OOM killer như cách xử lý mặc định. Nếu container được miễn OOM kill hoặc host thiếu RAM, toàn host có thể trở nên mất ổn định. Tốt hơn là đặt budget đúng, giảm peak memory, giới hạn concurrency hoặc tăng tài nguyên phù hợp.

## 16. Swap và tác động đến hiệu năng

Swap là vùng lưu trữ phụ được kernel dùng để đưa một số trang bộ nhớ ra khỏi RAM. Swap có thể giúp hệ thống chịu được đỉnh bộ nhớ ngắn hạn, nhưng truy cập swap chậm hơn RAM nhiều lần và có thể làm độ trễ tăng mạnh.

Các lựa chọn Docker thường gặp:

- --memory: giới hạn RAM cgroup.
- --memory-swap: tổng RAM + swap mà container được phép sử dụng.
- --memory-swappiness: mức xu hướng kernel swap anonymous pages, nếu host hỗ trợ.

Swap không thay thế việc sizing đúng. Workload latency-sensitive như database hoặc API realtime có thể bị ảnh hưởng nghiêm trọng khi swap nhiều. Ngược lại, workload batch có thể chấp nhận swap như vùng đệm nếu policy và storage phù hợp.

Kiểm tra swap host:

~~~bash
free -h
swapon --show
~~~

Không giả định container có thể dùng swap chỉ vì host có swap. Cần xác minh cấu hình cgroup, Docker daemon và chính sách nền tảng.

## 17. Quy trình đặt ngân sách bộ nhớ

Một cách tiếp cận có thể lặp lại:

1. Đo baseline khi ứng dụng khởi động nhàn rỗi.
2. Đo memory usage dưới tải thông thường.
3. Tạo tải đỉnh đại diện cho traffic hoặc batch thực tế.
4. Ghi nhận heap, RSS/PSS, cgroup current, file cache và native memory.
5. Xác định peak và mức tăng trưởng theo thời gian.
6. Dành headroom cho thread, request burst, cache, runtime và thao tác deploy.
7. Đặt hard limit đủ cao để workload hợp lệ hoạt động, nhưng vẫn bảo vệ host.
8. Đặt reservation/high threshold theo policy và khả năng chịu reclaim.
9. Kiểm thử OOM behavior, readiness/liveness và khả năng phục hồi.
10. Theo dõi xu hướng sau khi phát hành.

Không chọn giới hạn bằng cách lấy mức sử dụng trung bình cộng một tỷ lệ tùy ý. Cần xem peak, độ biến động, số replica, khả năng scale và RAM thực tế của node.

### Ví dụ ngân sách API

Giả sử một API có peak cgroup memory 620 MiB dưới tải mục tiêu. Thành phần đo được:

| Thành phần | Peak quan sát |
|---|---:|
| Heap | 300 MiB |
| Native/direct | 90 MiB |
| Thread stacks | 70 MiB |
| File cache và phần khác | 160 MiB |
| Tổng cgroup | 620 MiB |

Một cấu hình 768 MiB có thể là điểm bắt đầu để kiểm thử, với reservation thấp hơn tùy policy. Đây chỉ là ví dụ: cần chạy thử peak, burst và nhiều vòng GC; nếu headroom không đủ, tăng giới hạn hoặc giảm footprint.

## 18. Những dấu hiệu cần theo dõi

Nên thu thập các metric theo thời gian thay vì chỉ kiểm tra khi container đã chết:

- Cgroup memory current và memory limit.
- Tỷ lệ memory current / hard limit.
- Memory high/max/oom/oom_kill events.
- Swap current và swap limit.
- Process RSS/PSS và số lượng process/thread.
- Heap used, committed, max và GC pause của runtime.
- Native/off-heap/direct buffer usage nếu runtime cung cấp.
- Restart count và trạng thái OOMKilled.
- Latency, throughput và error rate của ứng dụng.

Một số ngưỡng cảnh báo có thể là:

- Warning khi memory usage duy trì trên 75–85% hard limit.
- Critical khi vượt 90% hoặc memory.events ghi nhận max/high tăng nhanh.
- Alert ngay khi oom_kill tăng hoặc container bị OOMKilled.

Các tỷ lệ này chỉ là điểm khởi đầu. Ứng dụng có cache có thể chủ động dùng gần hết ngân sách; workload khác cần headroom lớn hơn. Cần kết hợp memory pressure với latency, GC và lỗi ứng dụng.

## 19. Những lỗi cấu hình thường gặp

### Heap chiếm gần hết hard limit

Runtime còn cần native memory, stack, code cache, metaspace và buffer. Giảm heap maximum hoặc tăng container limit sau khi đo.

### Đọc RAM host và nghĩ container có cùng ngân sách

free trong container có thể hiển thị tổng RAM host hoặc thông tin đã được runtime điều chỉnh. Đọc cgroup limit để xác định hard cap thực tế.

### Reservation bị xem như hard limit

Memory reservation không phải rào chắn tối đa. Dùng --memory để đặt hard limit; reservation phục vụ quản lý áp lực theo semantics của runtime/kernel.

### Chỉ theo dõi heap

Heap không bao gồm toàn bộ process/container memory. Theo dõi cả cgroup, RSS/PSS và native memory.

### Tăng memory-swap để chữa memory leak

Swap có thể trì hoãn OOM nhưng không giải quyết leak. Theo dõi xu hướng và tìm allocation không được giải phóng.

### Tắt OOM killer

Điều này có thể chuyển rủi ro từ container sang toàn host. Giữ cơ chế bảo vệ và sửa nguyên nhân vượt ngân sách.

### Đặt hard limit bằng đúng mức trung bình

Peak tải, thread burst, cache warm-up và rolling update có thể vượt trung bình. Dùng tải đại diện và headroom đã đo.

### Cộng RSS của nhiều process mà bỏ qua shared pages

Các trang shared có thể bị tính lặp trong RSS từng process. Dùng PSS hoặc cgroup accounting để đánh giá tổng ngân sách.

## 20. Thực hành: quan sát memory limit và OOM

Bài lab sau chạy một container thử nghiệm với hard limit nhỏ. Chỉ thực hiện trên môi trường lab; không dùng workload cố tình tiêu thụ bộ nhớ trên host production.

Tạo container:

~~~bash
docker run -d \
  --name memory-lab \
  --memory 128m \
  --memory-swap 128m \
  alpine:3.20 \
  sh -c 'sleep 3600'
~~~

Xem giới hạn và mức dùng:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' memory-lab
docker stats --no-stream memory-lab
~~~

Có thể chạy một tiến trình thử nghiệm cấp phát bộ nhớ trong container nếu image có công cụ phù hợp. Ví dụ dùng stress-ng sau khi chuẩn bị image lab riêng:

~~~bash
stress-ng --vm 1 --vm-bytes 180m --vm-keep --timeout 30s
~~~

Lệnh stress-ng cần chạy trong container đã cài công cụ và có giới hạn 128 MiB. Mức cấp phát vượt limit có thể kích hoạt OOM; kết quả phụ thuộc kernel, allocator và memory accounting. Không chạy lệnh này trên container ứng dụng đang phục vụ traffic.

Sau phép thử, kiểm tra:

~~~bash
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}} {{.State.Status}}' memory-lab
docker stats --no-stream memory-lab
docker logs memory-lab
~~~

Nếu container đã bị OOM kill, trạng thái có thể khác tùy tiến trình chính và cách lệnh stress được chạy. Xóa lab sau khi thu thập dữ liệu:

~~~bash
docker rm -f memory-lab
~~~

Mục tiêu của lab là quan sát giới hạn và sự kiện, không phải tạo OOM bằng mọi giá. Có thể bắt đầu với mức cấp phát thấp hơn, tăng dần và theo dõi memory current để tránh gây áp lực không cần thiết lên host.

## 21. Checklist trước khi phát hành container có memory limit

- [ ] Xác định memory controller và cgroup version của host.
- [ ] Đặt hard limit phù hợp với RAM node và số replica.
- [ ] Đặt reservation/high threshold theo policy và khả năng chịu reclaim.
- [ ] Xác minh memory-swap semantics và trạng thái swap của host.
- [ ] Đo heap, stack, native, direct buffer, mmap và page cache.
- [ ] Kiểm tra runtime có nhận đúng container limit hay không.
- [ ] Chạy load test ở mức thông thường và peak.
- [ ] Kiểm tra OOMKilled, exit code, memory.events và kernel log.
- [ ] Thiết lập cảnh báo trước khi chạm hard limit.
- [ ] Có quy trình rollback hoặc scale khi memory pressure tăng.
- [ ] Kiểm tra rolling update để các replica mới không làm host vượt ngân sách.
- [ ] Ghi lại cấu hình và kết quả đo để so sánh sau mỗi phiên bản.

## Những nhầm lẫn thường gặp

### Hard limit là lượng RAM được cấp sẵn cho container

Hard limit chỉ là mức tối đa cgroup có thể dùng, không phải RAM được dành riêng. Host vẫn phân phối RAM động cho các workload.

### Soft limit đảm bảo container luôn có đủ RAM

Reservation hoặc soft threshold không phải cam kết cấp phát. Khi host thiếu RAM, kernel vẫn có thể reclaim hoặc workload có thể bị ảnh hưởng.

### Heap chính là toàn bộ memory của ứng dụng

Ứng dụng còn stack, native allocations, direct buffer, mapped file, shared memory và page cache. Cgroup accounting có phạm vi rộng hơn heap.

### RSS của từng process cộng lại luôn bằng memory.current

Shared pages, cache và accounting theo cgroup khiến hai cách đo khác nhau. Dùng đúng metric cho đúng câu hỏi.

### memory.high và memory.max giống nhau

Trong cgroups v2, memory.high là ngưỡng điều tiết/reclaim; memory.max là hard limit. Vượt high không đồng nghĩa lập tức OOM kill.

### Container bị exit 137 chắc chắn là OOM

137 thường tương ứng SIGKILL nhưng có thể do tác nhân khác. Đối chiếu OOMKilled, cgroup events và kernel log.

### Swap giải quyết được memory leak

Swap chỉ cung cấp vùng lưu trữ phụ và có thể làm chậm hệ thống. Cần tìm nguyên nhân bộ nhớ tăng bất thường.

### Docker stats đủ để chẩn đoán mọi vấn đề bộ nhớ

docker stats hữu ích để quan sát nhanh nhưng không phân rã heap, native memory và page cache. Kết hợp cgroup files, runtime metrics và process tools.

## Tự kiểm tra

1. Cgroups memory controller giúp cô lập và kiểm soát bộ nhớ container như thế nào?
2. Hard limit khác reservation/soft limit ở điểm nào?
3. Trong cgroups v2, memory.high và memory.max có ý nghĩa gì?
4. Vì sao soft limit của cgroups v1 không hoàn toàn giống memory.high của v2?
5. Những vùng nhớ nào tạo nên footprint của một tiến trình?
6. RSS, PSS, VSZ, heap used và cgroup memory.current khác nhau ra sao?
7. Vì sao Java heap maximum không nên đặt bằng toàn bộ container memory limit?
8. Docker --memory-swap biểu thị tổng memory+swap hay chỉ swap?
9. memory.events có thể giúp xác định OOM và memory pressure như thế nào?
10. Vì sao exit code 137 chưa đủ để kết luận container bị OOM?
11. Làm thế nào thiết lập hard limit và reservation cho một service trong Compose?
12. Hãy đề xuất cách đặt ngân sách bộ nhớ cho API Java có heap, direct buffer, thread stacks và page cache; nêu metric cần theo dõi.

Khi phân biệt đúng hard limit, soft threshold và các vùng nhớ của ứng dụng, người học có thể đặt ngân sách container theo số liệu thực tế, phát hiện memory pressure sớm và giảm nguy cơ một workload làm ảnh hưởng toàn host.

