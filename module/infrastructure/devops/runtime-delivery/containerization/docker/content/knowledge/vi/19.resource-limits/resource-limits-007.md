# Giới hạn tệp mở, kích thước bộ nhớ chia sẻ và nhu cầu của ứng dụng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **file descriptor (FD)** là gì, vì sao socket, pipe và nhiều tài nguyên kernel cũng tiêu thụ FD dù ứng dụng không mở file dữ liệu thông thường.
- Phân biệt **giới hạn mềm (soft)** và **giới hạn cứng (hard)** của Linux `RLIMIT_NOFILE`; biết mối liên hệ giữa giới hạn theo tiến trình và giới hạn ở cấp host.
- Đặt và kiểm tra `docker run --ulimit nofile=SOFT:HARD`; xác minh bằng `ulimit`, `/proc/<pid>/limits` và `docker inspect`.
- Giải thích vai trò của `/dev/shm`, mặc định thường là **64 MiB** với Docker container Linux có IPC riêng, và cách thay đổi bằng `--shm-size`.
- Phân biệt giới hạn `--shm-size` của tmpfs `/dev/shm` với giới hạn bộ nhớ `--memory`, vùng heap, file cache và các cơ chế IPC khác.
- Chọn cấu hình theo nhu cầu thực tế của web server, database, trình duyệt headless, ứng dụng đa tiến trình và pipeline machine learning.
- Cấu hình các giới hạn tương ứng trong Docker Compose, giám sát triệu chứng và chuẩn bị quy trình recreate có kiểm soát.
- Thực hành gây lỗi `EMFILE` và `ENOSPC` trong **môi trường lab nhỏ**, đọc bằng chứng và khắc phục đúng loại giới hạn thay vì tăng bừa tất cả tài nguyên.

## 1. Vì sao container chạy được nhưng ứng dụng vẫn thiếu tài nguyên?

Một image có thể build thành công, container có thể báo `Up`, CPU còn rảnh và RAM chưa cạn, nhưng ứng dụng vẫn gặp lỗi:

~~~text
OSError: [Errno 24] Too many open files

Error: ENOSPC: no space left on device

Browser process exited unexpectedly
~~~

Các thông báo này **không cùng một nguyên nhân**. Chúng có thể liên quan các loại giới hạn khác nhau:

- `Too many open files` với errno `EMFILE`: tiến trình đã chạm giới hạn số **file descriptor** mà nó được phép mở.
- `No space left on device` khi ghi vào `/dev/shm`: tmpfs dành cho vùng bộ nhớ chia sẻ có thể đã hết **dung lượng hoặc inode** dù host vẫn còn disk trống.
- Trình duyệt headless/data processing bất ngờ crash: có thể do `/dev/shm` thiếu dung lượng, memory OOM, quyền, cấu hình sandbox hoặc lỗi ứng dụng; cần **bằng chứng** trước khi quy kết.

Mục tiêu không phải “cứ tăng giới hạn lên thật lớn” mà là **xác định chính xác loại tài nguyên ứng dụng cần, đo mức sử dụng và cấp một hạn mức hợp lý**.

~~~mermaid
flowchart TD
    A["Container đang chạy"] --> B["Process & sockets"]
    A --> C["Filesystem IPC"]
    A --> D["Memory/cgroups"]
    B --> E["RLIMIT_NOFILE<br/>soft / hard<br/>--ulimit nofile"]
    C --> F["/dev/shm tmpfs<br/>--shm-size"]
    D --> G["RAM + shared pages<br/>--memory"]
    E --> H["EMFILE khi vượt FD soft limit"]
    F --> I["ENOSPC khi /dev/shm hết chỗ"]
    G --> J["OOM / memory pressure"]
~~~

**Lưu ý:** Ba nhánh có liên hệ về mức sử dụng host nhưng là **ba cơ chế kiểm soát khác nhau**. Ví dụ tăng `--memory` không tự mở rộng `/dev/shm`; tăng `--shm-size` không tự nâng `RLIMIT_NOFILE`.

## 2. File descriptor không chỉ là file

Trong Linux, tiến trình tương tác với nhiều tài nguyên thông qua **file descriptor**, thường là một số nguyên nhỏ tham chiếu tới đối tượng kernel.

Ví dụ FD dùng cho:

| Tài nguyên | Tình huống ứng dụng |
| --- | --- |
| File trên filesystem | Đọc config, log, media, static assets, package cache. |
| TCP socket | Client HTTP/WebSocket, kết nối tới database, dịch vụ upstream. |
| UDP socket | DNS client/server, streaming, telemetry. |
| Pipe và FIFO | Pipeline giữa tiến trình, stdio của worker/subprocess. |
| Unix domain socket | Kết nối IPC cục bộ, agent, database local. |
| epoll/eventfd/timerfd/inotify | Event loop, file watcher và nhiều ứng dụng bất đồng bộ. |
| Các handle dạng FD khác | Descriptor được runtime/libraries mở để điều phối I/O. |

Một HTTP server có **2.000 kết nối đồng thời** có thể cần hàng nghìn FD dù chỉ mở một vài file log. Nhiều worker/subprocess còn khiến tổng số FD của ứng dụng tăng, nhưng giới hạn `nofile` chủ yếu được kiểm tra **theo từng tiến trình**, không phải chỉ một con số cộng cho cả container.

### Ví dụ tính nhu cầu sơ bộ

Một process proxy có thể giữ:

- 600 kết nối từ client.
- 1.200 kết nối đang mở tới upstream.
- 200 FD cho log, pipe, watcher và overhead.

Tổng sơ bộ là **2.000 FD**. Nếu dự phòng 25%, mục tiêu ít nhất khoảng **2.500 FD**; một mức như **4.096** cho soft limit có thể là điểm xuất phát để thử nghiệm. Đây là **ví dụ giả định**, không phải khuyến nghị áp dụng đại trà.

Khi xây capacity plan thực tế, cần xem:

1. Mỗi request có thể giữ bao nhiêu connection/socket?
2. Connection pool của upstream có giữ kết nối nhàn rỗi không?
3. Mỗi worker có FD riêng hay được chia sẻ?
4. Runtime có mở watcher, epoll/eventfd, file log và process pipes?
5. Mức đồng thời cao nhất, burst và headroom là bao nhiêu?

## 3. `RLIMIT_NOFILE`: soft và hard

Linux định nghĩa `RLIMIT_NOFILE` trong cơ chế **resource limits (rlimit)** của tiến trình. Ở mức thực hành:

- **Soft limit:** giới hạn đang được áp dụng khi tiến trình tạo một FD mới. Nếu đạt giới hạn, syscall như `open()`, `socket()` hoặc `pipe()` có thể thất bại.
- **Hard limit:** trần mà tiến trình không đặc quyền thường không thể vượt khi nâng soft limit. Việc nâng hard limit bị ràng buộc bởi quyền và các giới hạn kernel/host.
- **Inheritance:** child process thường kế thừa resource limits từ parent, trừ khi runtime/chương trình thay đổi chúng.

Ví dụ:

~~~text
Max open files   Soft Limit: 4096   Hard Limit: 8192
~~~

Tiến trình có soft limit 4096 nên **không tự được mở 8192 descriptor**. Một tiến trình đủ quyền có thể nâng soft limit lên mức phù hợp trong phạm vi hard limit, nhưng việc đó phụ thuộc runtime và đặc quyền thực tế.

### Giới hạn mềm không phải số file đang mở

`ulimit -n` hiển thị một **giới hạn**, không phải số FD hiện được sử dụng.

Nếu limit là 4096, tiến trình có thể đang mở 30, 500 hoặc 4090 FD. Muốn biết mức sử dụng, cần quan sát `/proc/<pid>/fd` hoặc công cụ monitor phù hợp với **đúng PID**.

Ngoài ra, FD 0/1/2 thường đã dùng cho stdin/stdout/stderr. Vì vậy với soft limit 64, một chương trình không thể mặc định mở thêm đúng **64 file mới**: nó có thể đã dùng nhiều FD trước khi bắt đầu vòng lặp.

## 4. `EMFILE`, `ENFILE` và giới hạn tài nguyên khác

Không phải mọi lỗi có chữ “open files” đều có cùng phạm vi:

| Mã hoặc triệu chứng | Ý nghĩa thường gặp | Hướng điều tra chính |
| --- | --- | --- |
| `EMFILE` (errno 24) | Một process chạm giới hạn FD của nó. | `RLIMIT_NOFILE`, số FD process đang mở, FD leak, connection pool. |
| `ENFILE` | Hệ thống chạm giới hạn bảng file mở ở cấp host. | Giới hạn và tải của host, nhiều process, kernel file table. |
| `ENOSPC` ở `/dev/shm` | Tmpfs đầy dung lượng hoặc inode. | `df -h /dev/shm`, `df -i /dev/shm`, `--shm-size`. |
| `ENOMEM` / OOM kill | Không đáp ứng được cấp phát bộ nhớ; có thể liên quan cgroup/host. | `--memory`, `docker stats`, logs/OOM events, shared memory usage. |
| Lỗi `inotify` hoặc `Too many open files` từ watcher | Có thể là FD limit hoặc các giới hạn inotify riêng. | Kiểm tra cả FD count và inotify settings, workload watcher. |

Linux cũng có các giá trị như `fs.nr_open` (trần cho một giới hạn FD trên Linux) và `fs.file-max` (cấp toàn hệ thống) cùng các giới hạn bởi service manager/systemd, user namespace hay daemon. **Không thay đổi sysctl host** như bước phản xạ đầu tiên khi một container báo `EMFILE`.

**Quy tắc chẩn đoán:** Khi lỗi xuất hiện, tìm **errno/thông báo**, **PID thực sự lỗi** và **limit + usage** rồi mới chọn biện pháp.

## 5. Thiết lập `nofile` bằng `docker run --ulimit`

Cú pháp thông dụng:

~~~text
docker run --ulimit nofile=SOFT:HARD IMAGE
~~~

Ví dụ:

~~~bash
docker run --rm \
  --ulimit nofile=4096:8192 \
  alpine:3.21 \
  sh -c 'echo "soft=$(ulimit -Sn) hard=$(ulimit -Hn)"'
~~~

Kỳ vọng trên một Docker Engine có thể áp dụng cấu hình này:

~~~text
soft=4096 hard=8192
~~~

### Cách đọc tùy chọn

| Phần | Ý nghĩa |
| --- | --- |
| `nofile` | Resource limit số lượng FD mà một process được phép sử dụng. |
| `4096` | Soft limit áp dụng khi process mở thêm descriptor. |
| `8192` | Hard limit để giới hạn khả năng nâng soft limit. |
| `--ulimit nofile=4096:8192` | Yêu cầu Docker tạo process/container với giới hạn đã đặt. |

Docker hỗ trợ định dạng một giá trị cho một số loại ulimit; để dễ kiểm toán, với `nofile` nên ghi **cả soft:hard** khi chúng phải được xác định rõ.

### Những điều `--ulimit` không làm

- Không đóng bớt descriptor mà ứng dụng đang giữ.
- Không khắc phục FD leak.
- Không cấp thêm RAM hay tăng kích thước `/dev/shm`.
- Không bảo đảm host có vô hạn descriptor hoặc file table capacity.
- Không tự thay đổi cấu hình của một container **đã được tạo trước đó**.

Để thay đổi limit ở cấp cấu hình Docker container, thường cần **tạo lại container** với tham số mới. Không dựa vào `docker restart` để nhận tham số `--ulimit` mới.

## 6. Kiểm tra giới hạn FD hiệu lực

### 6.1. Kiểm tra từ một process bên trong container

~~~bash
docker run --rm \
  --ulimit nofile=128:256 \
  alpine:3.21 \
  sh -c 'ulimit -Sn; ulimit -Hn; cat /proc/self/limits'
~~~

Trong `/proc/self/limits`, tìm dòng:

~~~text
Max open files            128                  256                  files
~~~

Định dạng cột và giá trị có thể khác giữa kernel/phiên bản; không hardcode dấu cách khi parse logs.

### 6.2. Kiểm tra tiến trình chính của container

Nếu container đã chạy:

~~~bash
docker exec TEN_CONTAINER sh -c \
  'cat /proc/1/limits'
~~~

`/proc/1/limits` mô tả process **PID 1 bên trong PID namespace của container**. Nếu image dùng init/supervisor và application chạy ở PID khác, hãy kiểm tra **đúng PID của ứng dụng**; `ulimit` trong một shell vừa `docker exec` có thể phản ánh limit của shell đó chứ không chứng minh một worker hiện hữu đã kế thừa cùng limit.

### 6.3. Kiểm tra cấu hình được Docker Engine ghi nhận

~~~bash
docker container inspect \
  --format '{{json .HostConfig.Ulimits}}' \
  TEN_CONTAINER
~~~

Kết quả minh họa:

~~~json
[{"Name":"nofile","Soft":128,"Hard":256}]
~~~

**Phân biệt:**

- `HostConfig.Ulimits`: cấu hình giới hạn tại lúc tạo container.
- `/proc/<pid>/limits`: giới hạn mà process cụ thể **đang có**.
- `/proc/<pid>/fd`: descriptor process đó **đang mở**.

Ba nguồn dữ liệu bổ sung nhau, không thay thế nhau.

## 7. Đếm FD đang mở thay vì chỉ nhìn limit

Trong container có `/proc` và các công cụ cần thiết:

~~~bash
# Thử quan sát PID 1, không khẳng định nó luôn là ứng dụng.
docker exec TEN_CONTAINER sh -c \
  'ls -1 /proc/1/fd | wc -l'
~~~

Con số gần đúng phản ánh số FD mà process PID 1 mở tại thời điểm lấy mẫu. Có thể sai lệch nhỏ do tiến trình thay đổi descriptor liên tục và do quyền/namespace. Nếu có nhiều worker, hãy chọn PID thật.

Ở môi trường có `lsof`:

~~~bash
# Chỉ chạy khi lsof có sẵn và được cấp quyền quan sát PID đích.
lsof -p PID
~~~

Đừng giả định image tối giản như Alpine/scratch luôn cài `lsof`, `ss` hoặc `ps`. Có thể dùng công cụ debug được cho phép hoặc quan sát từ host/sidecar phù hợp chính sách bảo mật.

### Biểu đồ tư duy cho FD

~~~mermaid
flowchart LR
    A["Soft limit<br/>4096 FD/process"] --> B["Open FD usage<br/>ví dụ 3200"]
    B --> C{"Có headroom?"}
    C -->|"Có"| D["Theo dõi peak và burst"]
    C -->|"Không"| E["Giảm leak/pool/concurrency<br/>hoặc tăng limit có kiểm chứng"]
    E --> F["Kiểm tra lại latency, RAM<br/>host capacity và lỗi"]
~~~

Một limit lớn mà usage vẫn tăng tuyến tính không ngừng thường là tín hiệu cần tìm **descriptor leak**, không phải thành công trong tối ưu tài nguyên.

## 8. `/dev/shm` là gì?

`/dev/shm` trong Linux thường là một **tmpfs** (filesystem dùng bộ nhớ) phục vụ **POSIX shared memory** và nhiều ứng dụng dùng cơ chế file-backed shared memory. Nhiều process có thể ánh xạ cùng vùng dữ liệu để trao đổi nhanh hơn so với một số kênh IPC khác, tùy ứng dụng.

Ví dụ thành phần có thể sử dụng shared memory:

- Chromium/Chrome headless chạy nhiều process renderer.
- PostgreSQL hoặc cơ sở dữ liệu có cơ chế dynamic shared memory tùy cấu hình.
- Các thư viện phân tích/ML dùng nhiều worker và chia sẻ tensor/array.
- Một số chương trình IPC, multimedia hoặc xử lý dữ liệu song song.

Docker thường cấp cho container Linux có IPC riêng một mount `/dev/shm` với kích thước mặc định **64 MiB**. Đây là giá trị Docker mặc định phổ biến, không phải dung lượng thực tế bắt buộc ở mọi environment/network/IPC mode.

### `/dev/shm` khác filesystem data volume

| Đối tượng | Chức năng | Vòng đời |
| --- | --- | --- |
| `/dev/shm` tmpfs | Shared memory/file-backed IPC theo cơ chế Linux. | Thường gắn với vòng đời container/IPC namespace, không phải nơi lưu dữ liệu bền vững. |
| Named volume `app-data` | Dữ liệu Docker volume driver quản lý. | Có thể dùng lại khi container được recreate. |
| Writable layer | Thay đổi filesystem riêng của container. | Thường mất khi container bị xóa. |
| `/tmp` | Thư mục file tạm; kiểu filesystem phụ thuộc image/mount. | Không mặc định chính là `/dev/shm`. |

**Không suy luận `/tmp` chắc chắn là RAM** hoặc `--shm-size` làm tăng toàn bộ dung lượng writable layer. Chúng là những phạm vi khác nhau.

## 9. `--shm-size`: tăng dung lượng tmpfs `/dev/shm`

Cú pháp:

~~~text
docker run --shm-size=SIZE IMAGE
~~~

Ví dụ:

~~~bash
docker run --rm \
  --shm-size=256m \
  alpine:3.21 \
  df -h /dev/shm
~~~

Kết quả có thể thể hiện dung lượng xấp xỉ `256M`.

Các giá trị kiểu `64m`, `256m`, `1g` phụ thuộc cú pháp kích thước Docker CLI; nên dùng đơn vị rõ ràng và đọc lại kích thước thực tế.

### Kiểm tra bằng metadata

~~~bash
docker run -d --name shm007-inspect \
  --shm-size=256m \
  alpine:3.21 sleep 3600

docker container inspect \
  --format 'ShmSizeBytes={{.HostConfig.ShmSize}}' \
  shm007-inspect

docker exec shm007-inspect df -h /dev/shm
docker stop shm007-inspect
docker rm shm007-inspect
~~~

`HostConfig.ShmSize` được báo cáo theo **byte**. Với 256 MiB, giá trị kỳ vọng là **268435456**, nhưng hãy đọc output thật thay vì ép mọi phiên bản/driver phải báo giống nhau.

### `--shm-size` không cấp sẵn lượng RAM tương ứng

Kích thước tmpfs là **trần không gian filesystem**, không phải phép đặt chỗ toàn bộ RAM ngay khi container khởi động. Khi ứng dụng ghi dữ liệu vào `/dev/shm`, các page đang sử dụng có thể tính vào mức tiêu thụ bộ nhớ/cgroup và chịu ảnh hưởng swap/memory pressure theo kernel.

Nếu đặt `--shm-size=1g` nhưng giới hạn `--memory=512m`, bạn **không được bảo đảm** có thể ghi đầy 1 GiB vào `/dev/shm` mà container vẫn sống: cgroup memory limit có thể bị chạm trước.

## 10. `--memory` và `--shm-size` không thay thế nhau

Ví dụ:

~~~bash
docker run --rm \
  --memory=512m \
  --shm-size=128m \
  alpine:3.21 \
  sh -c 'df -h /dev/shm; cat /proc/self/limits'
~~~

**Diễn giải:**

- `--memory=512m` áp dụng ràng buộc bộ nhớ container qua cơ chế cgroups khi môi trường hỗ trợ.
- `--shm-size=128m` giới hạn dung lượng của tmpfs `/dev/shm` trong chế độ IPC phù hợp.
- `--ulimit nofile=...` là cơ chế resource limit của tiến trình, độc lập với hai cờ trên.

| Câu hỏi | Giới hạn cần xem |
| --- | --- |
| Process mở quá nhiều TCP sockets/file? | `RLIMIT_NOFILE`, FD usage, host file table. |
| `/dev/shm` ghi tới giới hạn filesystem? | `--shm-size`, dung lượng/inode tmpfs. |
| Container dùng RAM vượt ngân sách? | `--memory`, cgroup stats, app memory profile. |
| Container tạo quá nhiều process/thread? | `--pids-limit` và các ràng buộc liên quan. |
| Container thiếu CPU/latency tăng khi tải cao? | `--cpus`, CPU quotas/shares, host load. |

Trên Docker Desktop, còn có **giới hạn bộ nhớ của Linux VM** và áp lực RAM của host OS. Một container không thể “lấy thêm RAM ngoài máy” chỉ vì `--shm-size` được tăng.

## 11. Shared memory không chỉ có `/dev/shm`

Linux có nhiều cơ chế dùng bộ nhớ chung:

- **POSIX shared memory**, thường gắn với các đối tượng được tạo qua `shm_open()` và filesystem `/dev/shm`.
- **System V shared memory** với API `shmget()/shmat()` và các giới hạn IPC/kernel riêng.
- **`mmap(MAP_SHARED)`** trên file hoặc vùng nhớ thích hợp.
- **`memfd_create()`**, cho phép các process phối hợp qua descriptor nhớ ẩn danh theo cơ chế riêng.

Do đó không đúng khi nói **mọi shared memory của mọi ứng dụng đều bị giới hạn chính xác bởi `--shm-size`**. Tùy API mà thư viện sử dụng, các giới hạn có thể liên quan đến kernel IPC, cgroup, kích thước backing file hoặc bộ nhớ host.

Điều cần làm khi ứng dụng báo lỗi shared memory:

1. Tìm **API hoặc directory** ứng dụng thật sự sử dụng.
2. Kiểm tra có file/object xuất hiện trong `/dev/shm` không.
3. Đọc `df -h` và `df -i` đúng mount.
4. Đọc logs, OOM events và giới hạn cgroup.
5. Xem tài liệu ứng dụng về config shm/IPC trước khi chọn cách tăng.

## 12. Những ứng dụng dễ chạm `nofile` và `/dev/shm`

### 12.1. Web server, reverse proxy và API gateway

Một reverse proxy có thể đồng thời giữ client socket, upstream socket, log FD, pipe và event-loop FD. Khi tải tăng, lỗi `EMFILE` có thể làm request bị từ chối hoặc không mở được connection mới.

Giải pháp cần **kết hợp** cấu hình `nofile` với:

- Giới hạn concurrency/connection pool.
- Timeouts và keepalive hợp lý.
- Worker count, queue và backpressure.
- Giám sát FD leak và connection lifecycle.

Không tăng FD limit mà bỏ qua connection leak hoặc một upstream đang treo.

### 12.2. PostgreSQL và các hệ quản trị cơ sở dữ liệu

Database có thể sử dụng nhiều FD cho socket kết nối, file data/WAL và các hoạt động nền. Một số chế độ dynamic shared memory cũng cần không gian IPC phù hợp.

Tuy nhiên **không nên coi tất cả lỗi PostgreSQL là do `/dev/shm` 64 MiB**. Cấu hình `shared_buffers`, `dynamic_shared_memory_type`, connection count, file descriptor usage và memory budget có các cơ chế riêng. Khi cần thay đổi, phải tham chiếu tài liệu phiên bản database và đo workload.

### 12.3. Chromium/Puppeteer/Playwright và browser headless

Trình duyệt đa tiến trình có thể dùng shared memory cho giao tiếp, rendering và dữ liệu giữa các process. Khi `/dev/shm` nhỏ, browser có thể crash hoặc gặp lỗi phát sinh ở renderer.

Hướng ưu tiên:

- Xem logs/crash traces để xác định nguyên nhân.
- Đo `df -h /dev/shm` trong lúc browser chạy.
- Thử tăng `--shm-size` **có giới hạn** và so sánh kết quả.
- Kiểm tra đồng thời memory limit và số lượng browser/page đang mở.

**Không tự thêm `--no-sandbox` hoặc `--privileged` chỉ để “sửa Chromium”** vì có thể làm giảm an toàn mà không xử lý đúng nguyên nhân. Chuyển shared memory sang `/tmp` cũng có đánh đổi hiệu năng và semantics; chỉ làm khi ứng dụng/framework hỗ trợ và đã kiểm chứng.

### 12.4. Python multiprocessing, PyTorch DataLoader và ML workloads

Các worker có thể dùng shared memory để chuyển tensor/array giữa process. Lỗi “worker exited unexpectedly” đôi khi liên quan thiếu `/dev/shm`, nhưng cũng có thể do OOM, dataset corrupt, lỗi native extension hoặc giới hạn process.

Cần đo:

- Worker count, batch size, prefetch và kích thước dữ liệu trao đổi.
- Mức dùng `/dev/shm` theo thời gian.
- Container memory và host VM memory.
- Số FD/process và IPC objects.

Giảm worker concurrency hoặc lượng dữ liệu đang bay có thể bền vững hơn việc tăng vô hạn bộ nhớ chia sẻ.

## 13. Chọn hạn mức theo nhu cầu chứ không theo giá trị ngẫu nhiên

### 13.1. Quy trình sizing cho `nofile`

1. Đo **peak số FD/process** ở tải đại diện.
2. Xác định per-connection FD overhead, watcher và các process phụ.
3. Dự phòng burst/rolling deploy/traffic spike theo SLO.
4. Chọn soft limit đủ lớn, hard limit phù hợp với mô hình quyền.
5. Kiểm tra host-level capacity và tổng số worker.
6. Load test lại để xem lỗi, latency, RAM và thời gian giữ kết nối.

Ví dụ **tham khảo**:

| Kiểu workload | Nhu cầu FD có thể đến từ | Điều cần đo |
| --- | --- | --- |
| Batch nhỏ xử lý vài file | Input/output, log, pipe. | Peak FD và số subprocess. |
| API với nhiều upstream | Client socket, DB connections, HTTP clients. | Peak concurrent sockets, connection pool. |
| Nginx/reverse proxy | Client/upstream sockets + log/event FD. | Workers, connections/worker và burst. |
| Dev server/IDE watcher | Nhiều file watcher, event FD, sockets. | inotify limits, số thư mục/file theo dõi. |

**Không có một con số `nofile` đúng cho mọi ứng dụng Docker.** Ví dụ `65535` có thể phù hợp hoặc dư thừa; tăng quá lớn không làm process tự chạy nhanh hơn.

### 13.2. Quy trình sizing cho `/dev/shm`

1. Xác định ứng dụng nào sử dụng POSIX SHM hoặc thư mục `/dev/shm`.
2. Đo used/available/inodes trong lúc chạy workload thực.
3. Tìm peak khi chạy đồng thời nhiều browser/worker/job.
4. Ước lượng headroom khi workload tăng.
5. Bảo đảm `--memory` và host VM đủ chỗ cho dữ liệu chia sẻ, heap, page cache và overhead khác.
6. Test cả trường hợp quá tải, cleanup và phục hồi sau crash.

Ví dụ một nhóm worker cùng tạo các vùng 24 MiB **riêng biệt**, tổng có thể tăng theo số worker. Nhưng nếu nhiều worker ánh xạ **cùng một vùng dữ liệu**, không được cộng gấp đôi dung lượng chỉ vì có nhiều process cùng dùng. Hãy đo **đối tượng dữ liệu thực**, không suy ra usage chỉ từ số process.

## 14. Lab A — tạo lỗi `Too many open files` có kiểm soát

Phần này tạo một image Python nhỏ và mô phỏng một process mở nhiều descriptor tới `/dev/null`. Nó **không cần server, database hay truy cập Internet sau khi đã có base image**.

**Điều kiện:** Docker Engine chạy Linux containers trong môi trường lab; có quyền pull `python:3.12-alpine`; không chạy trên daemon production hoặc một container đang phục vụ người dùng.

### Bước 1 — Tạo build context

~~~text
resource007-lab/
├── Dockerfile
├── fd_probe.py
└── .dockerignore
~~~

Nội dung `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
COPY fd_probe.py ./fd_probe.py
USER 10001:10001
CMD ["python", "-u", "fd_probe.py"]
~~~

Nội dung `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

### Bước 2 — File `fd_probe.py`

~~~python
import errno
import os
import resource

TARGET_NEW_FDS = 80

soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
print(f"RLIMIT_NOFILE soft={soft} hard={hard}", flush=True)

opened = []
try:
    for _ in range(TARGET_NEW_FDS):
        opened.append(os.open("/dev/null", os.O_RDONLY))
    print(f"SUCCESS: opened {len(opened)} additional FDs", flush=True)
except OSError as exc:
    if exc.errno != errno.EMFILE:
        raise
    print(
        f"EMFILE: opened {len(opened)} additional FDs; "
        f"cannot reach target={TARGET_NEW_FDS}",
        flush=True,
    )
finally:
    for fd in opened:
        os.close(fd)
    print("All probe FDs closed", flush=True)
~~~

**Tại sao lab an toàn hơn cách “mở vô hạn”?** Chương trình dừng ở tối đa **80 FD mới**, mở một file thiết bị vô hại chỉ để kiểm tra limit, không tạo dữ liệu lớn và luôn đóng FD trong `finally`.

### Bước 3 — Build image

Trong thư mục `resource007-lab`:

~~~bash
docker context show
docker build -t resource007-fd:1.0 .
~~~

Chạy trên Docker Engine lab. Build có thể tải base image nếu máy chưa có sẵn.

### Bước 4 — Giới hạn mềm 64, hard 64

~~~bash
docker run --rm \
  --ulimit nofile=64:64 \
  resource007-fd:1.0
~~~

Kết quả kỳ vọng tương tự:

~~~text
RLIMIT_NOFILE soft=64 hard=64
EMFILE: opened 61 additional FDs; cannot reach target=80
All probe FDs closed
~~~

**Con số 61 chỉ là minh họa**; lượng FD đã mở bởi Python/runtime và hệ thống có thể khác. Điều phải quan sát là chương trình bị giới hạn **trước khi tạo được 80 FD mới** với errno `EMFILE`.

### Bước 5 — Tăng limit phù hợp và chạy lại

~~~bash
docker run --rm \
  --ulimit nofile=256:256 \
  resource007-fd:1.0
~~~

Kỳ vọng:

~~~text
RLIMIT_NOFILE soft=256 hard=256
SUCCESS: opened 80 additional FDs
All probe FDs closed
~~~

Ở đây chúng ta chỉ thay **resource limit**, còn mã ứng dụng và image giữ nguyên. Đây là minh họa rằng `RLIMIT_NOFILE` có thể quyết định một ứng dụng được phép mở bao nhiêu descriptor.

**Không suy luận:** Nếu ứng dụng production leak FD, tăng limit từ 64 lên 256 chỉ khiến nó mất nhiều thời gian hơn mới chạm giới hạn. Trong production cần sửa leak và giới hạn concurrency.

## 15. Lab B — quan sát soft, hard và Docker inspect

Lab này giữ một container sống trong thời gian ngắn để kiểm tra **config** và **process limit**:

### Bước 1 — Kiểm tra tên chưa được dùng

~~~bash
docker ps -a --filter name=resource007-inspect
~~~

Nếu đã có container trùng tên và không do bạn tạo, hãy chọn tên khác cho toàn bộ bước. Không xóa tài nguyên của công việc khác.

### Bước 2 — Tạo container kiểm tra

~~~bash
docker run -d --name resource007-inspect \
  --ulimit nofile=128:256 \
  --shm-size=32m \
  --memory=256m \
  alpine:3.21 sleep 3600
~~~

Hai limits và một memory cap được cố ý đặt khác nhau để nhận biết chúng.

### Bước 3 — Kiểm tra ba nhóm metadata

~~~bash
docker container inspect \
  --format 'Ulimits={{json .HostConfig.Ulimits}}' \
  resource007-inspect

docker container inspect \
  --format 'ShmSizeBytes={{.HostConfig.ShmSize}}' \
  resource007-inspect

docker container inspect \
  --format 'MemoryBytes={{.HostConfig.Memory}}' \
  resource007-inspect
~~~

### Bước 4 — Kiểm tra từ bên trong container

~~~bash
docker exec resource007-inspect sh -c \
  'echo "soft=$(ulimit -Sn) hard=$(ulimit -Hn)"; cat /proc/1/limits; df -h /dev/shm'
~~~

Kết quả mong đợi:

- Soft 128, hard 256 cho open files.
- Tmpfs `/dev/shm` khoảng 32 MiB.
- Memory cap được Docker inspect ghi nhận khoảng 256 MiB.

Không phải mọi bản phân phối/base image đều có lệnh `free`, `lsof` hay `prlimit`; chỉ sử dụng công cụ sẵn có trong Alpine cho bài này.

### Bước 5 — Dọn container kiểm tra

~~~bash
docker stop resource007-inspect
docker rm resource007-inspect
~~~

Không dùng `docker container rm -f` nếu chưa xác minh đúng container lab, và không cần dọn các container khác.

## 16. Lab C — tạo `No space left on device` trong `/dev/shm`

Thí nghiệm này **không ghi vào host disk** như một volume bền vững. Nó ghi một file test vào tmpfs của container và xóa khi container kết thúc.

### Bước 1 — Giới hạn `/dev/shm` nhỏ: 8 MiB

~~~bash
docker run --rm --shm-size=8m \
  alpine:3.21 \
  sh -c 'df -h /dev/shm; if dd if=/dev/zero of=/dev/shm/probe bs=1M count=12; then echo "UNEXPECTED: wrote 12 MiB into an 8 MiB tmpfs"; else echo "EXPECTED: /dev/shm reached its limit"; fi; df -h /dev/shm; rm -f /dev/shm/probe'
~~~

Vì bài cố ghi **12 MiB vào tmpfs chỉ có 8 MiB**, lệnh `dd` thường thất bại với:

~~~text
dd: error writing '/dev/shm/probe': No space left on device
EXPECTED: /dev/shm reached its limit
~~~

Thông điệp `dd` có thể khác giữa BusyBox/coreutils; mục tiêu là quan sát **thất bại do không gian tmpfs**, không phải một chuỗi lỗi cố định.

### Bước 2 — Giữ workload, tăng `/dev/shm` lên 32 MiB

~~~bash
docker run --rm --shm-size=32m \
  alpine:3.21 \
  sh -c 'df -h /dev/shm; dd if=/dev/zero of=/dev/shm/probe bs=1M count=12; df -h /dev/shm; rm -f /dev/shm/probe'
~~~

Kỳ vọng file 12 MiB được ghi thành công trong tmpfs 32 MiB, với điều kiện host/VM/cgroup còn đủ bộ nhớ.

### Bước 3 — Rút ra kết luận

| Trường hợp | Giới hạn | Kết quả với file test 12 MiB |
| --- | --- | --- |
| A | `--shm-size=8m` | Thường `ENOSPC` trước khi ghi đủ. |
| B | `--shm-size=32m` | Thường ghi đủ file 12 MiB. |

**Cảnh báo:** Đừng thay `count=12` bằng con số hàng GiB trên máy dùng chung. Không dùng lab này để stress host memory; mục tiêu chỉ là thấy **cơ chế giới hạn** trong phạm vi vài MiB.

Khi xóa container có IPC/tmpfs riêng, dữ liệu thử `/dev/shm/probe` không phải một volume để dùng lại. Nó không thay thế backup hay storage bền vững.

## 17. Compose: `ulimits`, `shm_size` và `mem_limit`

Một file Compose có thể diễn đạt đồng thời các giới hạn:

~~~yaml
services:
  fdprobe:
    build:
      context: .
      dockerfile: Dockerfile
    image: resource007-fd:1.0
    ulimits:
      nofile:
        soft: 256
        hard: 512
    shm_size: "32m"
    mem_limit: "256m"
~~~

Lưu dưới tên `compose.yaml` ở thư mục `resource007-lab` đã tạo trong Lab A.

### Từng trường có ý nghĩa gì?

| Cấu hình | Vai trò |
| --- | --- |
| `ulimits.nofile.soft` | Đặt soft limit cho FD của process. |
| `ulimits.nofile.hard` | Đặt hard limit cho FD của process. |
| `shm_size` | Kích thước tmpfs `/dev/shm` của container trong IPC mode phù hợp. |
| `mem_limit` | Giới hạn bộ nhớ container theo cơ chế Docker Engine/cgroup. |

Kiểm tra cấu hình và chạy lab:

~~~bash
docker compose -p resource007demo config
docker compose -p resource007demo run --rm fdprobe
~~~

Kết quả chương trình Python dự kiến có:

~~~text
RLIMIT_NOFILE soft=256 hard=512
SUCCESS: opened 80 additional FDs
All probe FDs closed
~~~

Trong pipeline thực tế, hãy đối chiếu phiên bản Docker Compose/Engine, bảo đảm các trường giới hạn đã được áp dụng. `docker compose config` kiểm tra việc parse/nội suy cấu hình, **không tự chứng minh** giới hạn đã có trong runtime; có thể tạo container chạy lâu để kiểm tra bằng `docker inspect` và `/proc/<pid>/limits` nếu cần.

### Khác nhau giữa Compose và cấu hình orchestration

Compose có các thuộc tính riêng của service và một số thuộc tính `deploy.resources`. Khả năng thực thi theo môi trường/phiên bản có thể khác, nhất là khi chuyển sang Swarm/Kubernetes. Không tự giả định copy nguyên file Compose sang orchestrator khác sẽ tạo cùng resource limits.

### Thay đổi limit sau khi container đã tạo

Đổi `ulimits` hoặc `shm_size` trong file rồi chỉ gọi `docker restart` **không phải cách chắc chắn cập nhật HostConfig** của container cũ. Với Compose, thường cần áp dụng config mới và **recreate service**, ví dụ:

~~~bash
docker compose -p resource007demo up -d --force-recreate
~~~

Sau đó kiểm tra đúng container thật. Vì `fdprobe` kết thúc ngay sau khi chạy script, muốn quan sát bằng `docker exec` hãy dùng một service test có lệnh `sleep` hoặc ứng dụng server chạy liên tục, không cố exec vào container đã exited.

## 18. Docker Desktop, rootless và sự khác biệt môi trường

Giá trị resource limits thực tế phụ thuộc Docker Engine, kernel và cách daemon được khởi chạy:

- **Docker Desktop:** Linux daemon sống trong VM/WSL backend; `--memory` bị ràng buộc bởi tài nguyên VM/host. Dung lượng `/dev/shm` không phải tự động một phần đĩa `C:\` hoặc APFS host.
- **Linux native:** cgroups, kernel và systemd có thể tác động đến khả năng áp dụng memory, process hoặc FD limits.
- **Rootless Docker:** quyền của daemon/process và khả năng delegation của cgroup có thể hạn chế một số resource controls; phải đọc cảnh báo/inspect và kiểm tra runtime.
- **Remote Docker context:** container chạy trên host từ xa. Limit và log phản ánh daemon đó; không lấy `ulimit -n` của shell laptop làm bằng chứng cho process remote.
- **Orchestrator:** một nền tảng có thể áp dụng resource limits khác Docker CLI; không tự suy ra cùng semantics của `nofile`/`shm_size`.

Kiểm tra môi trường trước khi thử:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker version
~~~

Không làm các thí nghiệm gây lỗi `EMFILE`, `ENOSPC` hoặc memory pressure trên production daemon hay một remote context chưa xác minh.

## 19. Đừng dùng `--ipc=host` như giải pháp mặc định

Một số hướng dẫn cũ đề xuất:

~~~bash
# CẢNH BÁO: giảm cô lập IPC; không phải cách sửa mặc định.
docker run --ipc=host IMAGE
~~~

Chế độ này khiến container chia sẻ **IPC namespace của host** trong môi trường hỗ trợ, thay vì IPC namespace riêng. Nó có thể ảnh hưởng cách ứng dụng truy cập shared memory và các đối tượng IPC, đồng thời **giảm mức cô lập giữa container và host**.

**Không nên:**

- Dùng `--ipc=host` chỉ vì thấy lỗi `/dev/shm`.
- Dùng `--privileged` hoặc mở host mount rộng để tránh cấu hình giới hạn.
- Gắn thư mục shared memory của host bằng bind mount tùy tiện, nhất là khi có dữ liệu nhạy cảm.

**Ưu tiên:** Hiểu API/đường dẫn ứng dụng sử dụng, tăng `--shm-size` có kiểm soát, giảm worker concurrency, sửa vòng đời shared memory object hoặc thiết kế IPC sharing có chủ đích. Nếu nhiều container **thực sự cần** chia sẻ IPC namespace, phải có thiết kế bảo mật và điều kiện runtime rõ ràng; không coi network sharing là IPC sharing.

## 20. Khi tăng limit có thể gây hại

Nâng hạn mức giúp xử lý workload hợp lệ nhưng cũng có thể làm hệ thống khác chịu tải:

| Cấu hình thay đổi | Lợi ích kỳ vọng | Rủi ro nếu tăng mù quáng |
| --- | --- | --- |
| `nofile` từ 1024 lên 65535 | Cho phép process giữ nhiều FD hơn. | Che giấu FD leak; tăng socket/memory/host file table pressure. |
| `--shm-size` từ 64m lên 1g | Tăng không gian cho shared memory trong `/dev/shm`. | Có thể tiêu thụ RAM/swap nhiều hơn, gây memory pressure/OOM. |
| `--memory` tăng mạnh | Nới memory cap. | Tranh chấp RAM của các service khác hoặc Docker Desktop VM. |
| Worker concurrency tăng | Tăng throughput nếu còn năng lực. | FD, shared memory, CPU và database pool tăng cùng lúc. |

### Chiến lược cải thiện bền vững

1. Xác định tài nguyên bị cạn bằng **mã lỗi, metrics và runtime metadata**.
2. Đo nhu cầu của ứng dụng trong peak load.
3. Giảm leak, giới hạn concurrency, điều chỉnh connection pool hoặc loại bỏ temp/shared objects không cần.
4. Nới **đúng giới hạn** với margin được kiểm chứng.
5. Load test và giám sát tác động lên host/VM, không chỉ tiến trình container.

Đặt limit quá cao không thay thế việc giữ ứng dụng hoạt động ổn định dưới tải lớn.

## 21. Bộ công cụ chẩn đoán theo từng tầng

### Tầng 1 — Docker context, container và logs

~~~bash
docker context show
docker ps -a
docker logs --tail 100 TEN_CONTAINER
docker container inspect \
  --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}}' \
  TEN_CONTAINER
~~~

Thay `TEN_CONTAINER` bằng container thật. Một `OOMKilled=false` không chứng minh ứng dụng không có bất kỳ lỗi memory nào; nó chỉ phản ánh trạng thái OOM kill được runtime ghi nhận trong trường tương ứng.

### Tầng 2 — Cấu hình resource limits

~~~bash
docker container inspect \
  --format 'Ulimits={{json .HostConfig.Ulimits}}' TEN_CONTAINER

docker container inspect \
  --format 'ShmSize={{.HostConfig.ShmSize}} Memory={{.HostConfig.Memory}}' \
  TEN_CONTAINER
~~~

`Memory=0` trong một số cấu hình có thể biểu thị không đặt giới hạn memory riêng bằng Docker HostConfig, không có nghĩa container không sử dụng RAM hay không chịu ràng buộc VM/host.

### Tầng 3 — Resource limits và FD đang dùng của process

~~~bash
docker exec TEN_CONTAINER sh -c \
  'cat /proc/1/limits; ls -1 /proc/1/fd | wc -l'
~~~

Lệnh mẫu giả định container có shell, `ls`, `wc` và quyền quan sát PID 1. Với image `scratch`, bạn cần một phương án debug phù hợp quyền thay vì cài thêm công cụ vào image production.

### Tầng 4 — Dung lượng shared memory

~~~bash
docker exec TEN_CONTAINER sh -c \
  'df -h /dev/shm; df -i /dev/shm'
~~~

Đọc **used/available** và **inode** (nếu filesystem cung cấp thống kê inode). `df` hiển thị mức sử dụng tại thời điểm đo, không phải biểu đồ đỉnh trong suốt vòng đời ứng dụng.

### Tầng 5 — Container memory và host capacity

~~~bash
docker stats --no-stream TEN_CONTAINER
docker info
~~~

Kết hợp container stats với giám sát cgroups/host/VM và application metrics. Không suy luận chỉ từ `df -h /dev/shm` rằng container có đủ RAM để dùng hết con số đó.

## 22. Bảng xử lý sự cố

| Triệu chứng | Giả thuyết phù hợp | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `Too many open files` khi có nhiều request | Process chạm `RLIMIT_NOFILE` hoặc leak FD. | Xem errno, `/proc/<pid>/limits` và `fd` count; kiểm tra pool/timeout. |
| Đã tăng `nofile` nhưng lỗi vẫn xuất hiện | Sửa sai PID/config, FD leak vẫn tiếp diễn hoặc host limit khác. | Kiểm tra limit **của process lỗi**, recreate container, giám sát FD usage. |
| `ulimit -n` trong shell đủ cao nhưng worker báo EMFILE | Shell và worker có limit khác nhau, hoặc worker đã thay limit. | Đọc `/proc/<worker-pid>/limits` thay vì chỉ shell debug. |
| `Too many open files in system` | Host file table exhaustion (`ENFILE`). | Quan sát host resource pressure và process toàn host; không chỉ tăng nofile một container. |
| Chromium/Playwright crash khi chạy song song | Có thể thiếu `/dev/shm`, OOM, sandbox hoặc dependency. | Đọc browser logs; đo `df /dev/shm` và memory; thử tăng shm có kiểm chứng. |
| PyTorch DataLoader worker chết bất ngờ | Có thể thiếu shared memory hoặc memory/worker errors. | Đo shared memory, worker count, batch/prefetch, OOM và native errors. |
| `No space left on device` ở `/dev/shm` | Tmpfs đầy block/inode. | `df -h`, `df -i` và `--shm-size`; dọn object leak hoặc nới hợp lý. |
| Host còn nhiều disk nhưng `/dev/shm` báo đầy | Tmpfs có quota riêng, không phải host disk. | Kiểm tra đúng mount; không dọn image layers vô ích. |
| Tăng `--memory` nhưng `/dev/shm` vẫn 64 MiB | Memory cap và shm-size độc lập. | Cấu hình `--shm-size`, kiểm tra filesystem sau recreate. |
| Tăng `--shm-size` nhưng container vẫn OOM | Memory cap/VM/host thiếu RAM hoặc ứng dụng rò rỉ. | Kiểm tra memory stats, OOMKilled/logs và workload. |
| `docker inspect` có Ulimits mới nhưng app vẫn dùng cũ | Process/instance khác, supervisor override hoặc kiểm tra container nhầm. | Inspect đúng container/process; xem `/proc/<pid>/limits`. |
| Chỉnh Compose nhưng limit không đổi | Container cũ chưa được recreate hoặc service/Compose phiên bản khác. | `docker compose config`, `up --force-recreate`, inspect container mới. |
| `--ulimit` bị từ chối | Vượt hard/system limit hoặc runtime không hỗ trợ/cấp quyền. | Đọc lỗi daemon, host limits, rootless/systemd; chọn mức cho phép. |
| `--shm-size` cao nhưng ứng dụng vẫn thiếu SysV shared memory | API dùng System V/IPC giới hạn riêng. | Xác định API IPC, kernel/cgroup/app settings; không tăng mù shm-size. |
| Nhiều file nhỏ trong `/dev/shm` nhưng còn byte trống | Có thể hết inode hoặc metadata resources. | `df -i /dev/shm` và kiểm tra file/object lifecycle. |
| Container trên Docker Desktop bị kill khi chạy browser | RAM VM/cgroup hoặc nhiều page shared memory. | Kiểm tra Desktop resource settings, memory stats và concurrency. |
| Kiểm tra `/proc/1/limits` không giống app | PID 1 là init/supervisor, không phải worker. | Xác định PID process app và đọc `/proc/<pid>/limits`. |

### Chọn hướng điều tra theo lỗi

- **EMFILE:** kiểm tra per-process FD limit và số FD đang mở.
- **ENFILE:** kiểm tra host-wide file table pressure.
- **ENOSPC tại /dev/shm:** kiểm tra quota/inodes tmpfs.
- **OOMKilled=true hoặc lỗi cấp phát:** kiểm tra cgroup memory, host/VM RAM, shared memory usage.
- **Browser/worker crash không rõ mã:** thu thập logs, stack trace, exit status và metrics trước khi thay đổi cấu hình.

## 23. Case study: browser headless chạy trên laptop nhưng crash trong Docker

Một dịch vụ test dùng Chromium để chụp ảnh màn hình. Trên máy developer, chạy 1 tab thành công. Khi chuyển vào container và chạy 8 browser workers, job bắt đầu lỗi ngẫu nhiên.

**Dữ kiện thu thập:**

1. Docker container dùng IPC riêng, `/dev/shm` có kích thước mặc định khoảng 64 MiB.
2. Trước khi worker crash, `df -h /dev/shm` cho thấy tmpfs gần đầy.
3. `docker inspect` cho biết memory cap vẫn còn đủ headroom trong phần lớn thời gian, nhưng cần quan sát đỉnh.
4. Browser logs có lỗi liên quan shared memory/renderer.

**Phương án có kiểm chứng:**

- Chạy thử với `--shm-size=256m` trong môi trường lab.
- Giữ memory cap đủ lớn cho browser heap, renderer và shared pages.
- Giới hạn số browser/page đồng thời, đo time-to-completion và memory.
- Kiểm tra lỗi có giảm hay không, đồng thời giám sát OOM và latency.

**Không nên làm:** Bật `--privileged`, tắt browser sandbox hoặc `--ipc=host` ngay từ đầu để “sửa” lỗi. Các thay đổi đó có thể mở rộng bề mặt tấn công và không có bằng chứng chính xác về nguyên nhân.

**Bài học:** Phần lớn tài nguyên ứng dụng phải được xác nhận bằng đo đạc thực, không chỉ bằng Dockerfile hoặc một cờ CLI.

## 24. Case study: API 10.000 kết nối và lỗi `EMFILE`

Một API gateway sử dụng event loop và giữ hàng nghìn socket tới client/upstream. Giới hạn `nofile` của worker process chỉ có 1024. Dưới tải cao, log ghi:

~~~text
accept4: Too many open files
~~~

**Phân tích:**

- Mỗi socket chiếm một descriptor, cùng với log và các FD hệ thống.
- Một soft limit 1024 có thể không đáp ứng số socket thực tế trên worker.
- Nếu chỉ tăng limit nhưng connection leak chưa được giải quyết, lỗi có thể quay lại khi concurrency tăng tiếp.

**Các bước khắc phục:**

1. Đo FD theo **từng worker PID**, không chỉ process PID 1.
2. Xác định số kết nối mong muốn, pool và chính sách timeout.
3. Thử `--ulimit nofile=4096:8192` hoặc một mức được capacity test hỗ trợ.
4. Load test, theo dõi peak FD, error rate và memory/host file table.
5. Đặt cảnh báo khi usage tiến gần soft limit và thực hiện quy trình recreate/release.

**Không nên mặc định tăng tới hàng triệu FD**. Chọn ngân sách dựa trên host capacity và SLO, không phải theo con số lớn nhất CLI chấp nhận.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Một process chỉ mở 10 file dữ liệu nhưng có 1500 socket TCP. Giới hạn `nofile=1024` có thể gây lỗi không?

*Gợi ý:* Có. Socket cũng là FD.

**Câu 2.** Soft limit 4096 và hard limit 8192 có nghĩa tiến trình được mở ngay 8192 FD không?

*Gợi ý:* Không. Giới hạn đang áp dụng là soft 4096; khả năng nâng phụ thuộc quyền và hard limit.

**Câu 3.** `docker inspect ...HostConfig.Ulimits` có chứng minh process worker hiện tại vẫn giữ giá trị đó không?

*Gợi ý:* Không hoàn toàn. Kiểm tra `/proc/<pid>/limits` của chính worker, vì supervisor/process có thể thay limit.

**Câu 4.** Lỗi `EMFILE` và `ENFILE` có cùng phạm vi không?

*Gợi ý:* Không. EMFILE thường là giới hạn per-process; ENFILE liên quan resource table cấp host.

**Câu 5.** Vì sao tăng `--memory` từ 512m lên 1g không tự làm `/dev/shm` từ 64m thành 1g?

*Gợi ý:* `--memory` và `--shm-size` là hai tham số khác nhau.

**Câu 6.** Đặt `--shm-size=1g` nhưng `--memory=256m` có đảm bảo ghi được đầy 1 GiB vào `/dev/shm` không?

*Gợi ý:* Không. Memory cap/cgroup và host resources có thể giới hạn trước quota tmpfs.

**Câu 7.** Tất cả shared memory của Linux đều tính vào `/dev/shm` và do `--shm-size` kiểm soát hoàn toàn?

*Gợi ý:* Không. POSIX, System V, memfd và file-backed mmap có giới hạn/cơ chế khác nhau.

**Câu 8.** Chromium crash trong container. Có nên thêm `--no-sandbox` và `--privileged` ngay không?

*Gợi ý:* Không. Thu thập logs, shared memory usage, memory/OOM và dependency trước; tránh giảm an toàn.

**Câu 9.** `df -h /dev/shm` và `df -i /dev/shm` trả lời hai câu hỏi khác nhau như thế nào?

*Gợi ý:* Một lệnh kiểm tra dung lượng, lệnh còn lại xem inode availability.

**Câu 10.** Chạy `docker compose up -d --force-recreate` khi đã sửa `ulimits` giúp điều gì?

*Gợi ý:* Tạo container mới với HostConfig cập nhật, thay vì chỉ restart process cũ.

**Câu 11.** Khi nào việc tăng `nofile` không phải giải pháp đủ?

*Gợi ý:* Khi FD leak, connection pool không kiểm soát, host resource exhaustion hoặc app có giới hạn riêng.

**Câu 12.** Một script ghi 12 MiB vào `/dev/shm` dung lượng 8 MiB báo `ENOSPC` dù `docker system df` cho biết còn nhiều GB. Có mâu thuẫn không?

*Gợi ý:* Không. Quota tmpfs `/dev/shm` không phải dung lượng image store/host disk.

## 26. Checklist cấu hình và vận hành

- [ ] Xác định Docker Engine/context, Linux kernel và môi trường Docker Desktop/rootless.
- [ ] Hiểu lỗi hiện tại là `EMFILE`, `ENFILE`, `ENOSPC` hay OOM; không gộp chung.
- [ ] Đã đo peak FD theo **đúng PID** của application worker.
- [ ] Đã kiểm tra `/proc/<pid>/limits` và so với `HostConfig.Ulimits`.
- [ ] `ulimits.nofile`/`--ulimit` được chọn theo concurrency, FD overhead và headroom thực.
- [ ] Đã kiểm tra FD leaks, timeout, connection pool và watcher limits.
- [ ] Đã kiểm tra size, usage và inode tại `/dev/shm`.
- [ ] `--shm-size`/`shm_size` phù hợp peak IPC của ứng dụng, không tăng tùy ý.
- [ ] `--memory` và bộ nhớ Docker Desktop VM/host còn ngân sách đủ cho shared pages + heap.
- [ ] Không mặc định dùng `--ipc=host`, `--privileged` hoặc tắt sandbox để che lỗi.
- [ ] Khi sửa cấu hình giới hạn, đã recreate container/service và xác minh lại runtime.
- [ ] Đã load test với workload sát production và đo thời gian, lỗi, CPU/RAM/FD/shm.
- [ ] Có cảnh báo khi FD usage gần soft limit, `/dev/shm` gần đầy, OOM và app restart bất thường.
- [ ] Đã kiểm soát tác động lên workload khác của host/cụm khi nâng giới hạn.

## 27. Tổng kết

Hai giới hạn dễ gây nhầm lẫn khi vận hành Docker là **số file descriptor mở** và **kích thước `/dev/shm`**. `--ulimit nofile=SOFT:HARD` kiểm soát hạn mức FD của process; `--shm-size=SIZE` kiểm soát dung lượng tmpfs shared memory trong container khi phù hợp; `--memory` quản lý một phạm vi tài nguyên khác qua cgroups.

Khi gặp `Too many open files`, hãy xem **FD count/`RLIMIT_NOFILE`**, connection pool và khả năng leak. Khi gặp `No space left on device` tại `/dev/shm`, hãy xem **dung lượng/inode tmpfs**, mức sử dụng shared memory và sự tương tác với memory cap. Với browser/ML/database, kiểm tra cơ chế IPC thật trước khi tăng bất cứ hạn mức nào.

Quy trình đáng tin cậy là **quan sát lỗi → xác định process và tài nguyên → kiểm tra Docker config + Linux runtime → đo tải thực → điều chỉnh đúng giới hạn → recreate → kiểm chứng lại**. Cách này giúp kiểm soát tài nguyên và an toàn vận hành tốt hơn việc tăng vô điều kiện các tham số Docker.

## Tài liệu tham khảo chính thức

- [Docker Docs — Runtime resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): giới hạn memory/CPU và mối liên hệ với Docker Engine, kernel/cgroups.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--ulimit`, `--shm-size`, `--memory` và `--ipc`.
- [Docker Docs — Configure default ulimits](https://docs.docker.com/engine/containers/resource_constraints/#configure-the-default-ulimits): các giá trị mặc định do Docker daemon quản lý.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): `ulimits`, `shm_size` và `mem_limit`.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): kiểm tra HostConfig và trạng thái container.
- [Docker Docs — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): quan sát memory và runtime resource usage.
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): `RLIMIT_NOFILE`, soft/hard và lỗi `EMFILE`.
- [Linux man-pages — proc_pid_limits(5)](https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html): cách đọc `/proc/<pid>/limits`.
- [Linux man-pages — tmpfs(5)](https://man7.org/linux/man-pages/man5/tmpfs.5.html): cơ chế tmpfs, shared memory và memory/swap usage.
