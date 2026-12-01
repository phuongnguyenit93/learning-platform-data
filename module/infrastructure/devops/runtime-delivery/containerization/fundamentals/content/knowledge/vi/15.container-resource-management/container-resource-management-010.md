# Ulimit cho file descriptor hoặc tài nguyên tiến trình và phạm vi áp dụng

Trong chương **Giới hạn tài nguyên và đọc hành vi của cgroups**, container có thể bị giới hạn tài nguyên ở nhiều lớp. Linux cung cấp cơ chế resource limit, thường được thao tác bằng lệnh shell **ulimit**, để đặt giới hạn cho một tiến trình và các tiến trình con của nó. Docker có thể cấu hình các giới hạn này khi tạo container. Cơ chế đó đặc biệt quan trọng với số lượng file descriptor, số tiến trình, kích thước stack, file core dump và một số tài nguyên khác.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào ulimit và Linux resource limits (RLIMIT), phân biệt giới hạn soft/hard, phạm vi áp dụng theo tiến trình, cách cấu hình qua Docker CLI và Compose, cũng như mối quan hệ giữa RLIMIT với cgroups.

Sau bài học, người học có thể:

- Giải thích ulimit là giao diện shell để xem hoặc thay đổi một số Linux resource limits.
- Phân biệt soft limit và hard limit.
- Đọc và cấu hình giới hạn file descriptor bằng nofile.
- Hiểu giới hạn nproc và phân biệt nó với pids limit của cgroups.
- Cấu hình ulimit cho container bằng Docker CLI và Docker Compose.
- Xác minh giới hạn thực tế qua /proc/PID/limits và prlimit.
- Nhận biết lỗi EMFILE, ENFILE, EAGAIN và các nguyên nhân liên quan.
- Chọn đúng lớp giới hạn cho từng mục tiêu thay vì dùng ulimit thay thế cgroups.

## 1. Ulimit và Linux resource limits

Ulimit là lệnh built-in của nhiều shell, như Bash, dùng để xem hoặc thay đổi resource limits của shell hiện tại. Các giới hạn này được kernel quản lý thông qua cơ chế getrlimit(2) và setrlimit(2).

Mỗi tiến trình có các giới hạn tài nguyên. Khi tiến trình tạo tiến trình con bằng fork, các giới hạn được kế thừa; chúng tiếp tục được giữ qua exec. Vì vậy, giới hạn đặt trong shell thường áp dụng cho các chương trình được shell khởi chạy sau đó.

Ví dụ:

~~~bash
ulimit -a
ulimit -n
~~~

Lệnh đầu hiển thị các giới hạn mà shell hỗ trợ. Lệnh thứ hai hiển thị soft limit của số file descriptor trong Bash thông thường.

Các giới hạn RLIMIT thường gặp:

| Tên RLIMIT | Ý nghĩa |
|---|---|
| RLIMIT_NOFILE | Số file descriptor mà một tiến trình có thể mở |
| RLIMIT_NPROC | Số tiến trình/task được tạo bởi các tiến trình cùng real UID, theo ngữ nghĩa Linux |
| RLIMIT_CORE | Kích thước tối đa của core dump |
| RLIMIT_FSIZE | Kích thước tối đa của file mà tiến trình có thể tạo hoặc mở rộng |
| RLIMIT_STACK | Kích thước stack của tiến trình |
| RLIMIT_CPU | Thời gian CPU tối đa mà một tiến trình được sử dụng |
| RLIMIT_AS | Kích thước không gian địa chỉ ảo tối đa |
| RLIMIT_MEMLOCK | Lượng bộ nhớ có thể khóa trong RAM |
| RLIMIT_SIGPENDING | Số signal đang chờ theo real UID |

Các shell có thể dùng ký hiệu ngắn khác nhau cho từng giới hạn. Tra cứu help ulimit trong Bash hoặc tài liệu shell đang sử dụng trước khi áp dụng cú pháp.

## 2. Soft limit và hard limit

Mỗi resource limit thường có hai giá trị:

- **Soft limit:** ngưỡng hiện hành mà kernel áp dụng cho tiến trình. Khi chạm ngưỡng, thao tác liên quan có thể thất bại.
- **Hard limit:** mức trần mà soft limit có thể được nâng lên. Tiến trình không có quyền phù hợp không thể tự nâng hard limit vượt quá giá trị này.

Soft limit phải nhỏ hơn hoặc bằng hard limit.

Xem hai giá trị của số file descriptor trong Bash:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

Tùy chọn -S chọn soft limit, -H chọn hard limit. Với Bash, nếu không chỉ định -S hoặc -H, thao tác thay đổi thường áp dụng cho cả hai giới hạn.

Ví dụ, đặt soft limit nofile là 4096 trong khi giữ hard limit ở 65535:

~~~bash
ulimit -Sn 4096
ulimit -Hn
~~~

Tiến trình hiện tại và các tiến trình con sẽ chịu soft limit 4096. Nếu hard limit là 65535, một tiến trình có quyền phù hợp có thể nâng soft limit lên tới giá trị đó.

Đặt cả hai giá trị:

~~~bash
ulimit -n 4096
ulimit -Sn
ulimit -Hn
~~~

Khi cần tăng giới hạn, hãy kiểm tra hard limit trước. Nếu hard limit đã thấp, việc chỉ nâng soft limit sẽ không thể vượt qua mức trần đó.

## 3. Phạm vi áp dụng của ulimit

Resource limits thuộc về **tiến trình**, không phải một thiết lập toàn cục cho mọi tiến trình trên host.

~~~mermaid
flowchart TD
    SHELL["Shell process<br/>soft/hard RLIMIT"] --> APP["Ứng dụng được shell khởi chạy"]
    APP --> CHILD["Các tiến trình con"]
    OTHER["Tiến trình độc lập khác"] --> OWN["Bộ RLIMIT riêng"]
    subgraph CG["Container cgroup"]
        APP
        CHILD
    end
    CG --> CGR["Cgroup limits: CPU, memory, pids..."]
~~~

Các tiến trình trong cùng container có thể có RLIMIT khác nhau nếu chúng được khởi chạy với cấu hình khác hoặc một tiến trình thay đổi giới hạn của chính nó. Cgroup lại gom các tiến trình thuộc nhóm đó để áp dụng giới hạn tài nguyên tổng hợp.

Một số điểm cần nhớ:

- Đổi ulimit trong một terminal không thay đổi giới hạn của các tiến trình độc lập khác.
- Đặt ulimit trong shell thường ảnh hưởng tới tiến trình con được khởi chạy sau đó.
- Giới hạn của một tiến trình đang chạy không tự thay đổi chỉ vì người vận hành chạy một lệnh ulimit trong shell khác.
- Một tiến trình có thể hạ soft limit của chính nó; nâng hard limit cần quyền phù hợp.
- Cấu hình ulimit lúc tạo container được runtime áp dụng cho tiến trình container theo cấu hình của container.

### Ví dụ phạm vi của shell

~~~bash
ulimit -n 4096
python3 server.py
~~~

Lệnh Python được khởi chạy từ shell sẽ kế thừa giới hạn nofile. Nếu mở một terminal khác và đặt ulimit -n 8192, tiến trình Python đang chạy từ terminal đầu không tự đổi giới hạn.

### Thay đổi giới hạn của tiến trình đang chạy

Trên Linux, prlimit có thể xem hoặc điều chỉnh một số resource limits của tiến trình theo PID, nếu người gọi có đủ quyền:

~~~bash
prlimit --pid 1234
prlimit --pid 1234 --nofile=4096:65535
~~~

Cú pháp soft:hard chỉ định hai giá trị. Khả năng nâng hard limit phụ thuộc quyền của người gọi và giới hạn kernel. Sau khi thay đổi, hãy kiểm tra lại /proc/1234/limits.

Không nên dùng prlimit để sửa giới hạn tùy tiện trong production nếu chưa hiểu tiến trình, quyền và tác động tới các tiến trình con.

## 4. File descriptor là gì?

File descriptor (FD) là một số nguyên mà tiến trình dùng để tham chiếu tới một đối tượng I/O đã mở. Đối tượng có thể là:

- File thông thường.
- Socket TCP hoặc UDP.
- Pipe hoặc FIFO.
- Terminal.
- Event descriptor, epoll hoặc một số đối tượng kernel khác.

Ba descriptor thường có sẵn trong tiến trình Unix:

| FD | Tên | Mục đích |
|---:|---|---|
| 0 | stdin | Luồng đầu vào chuẩn |
| 1 | stdout | Luồng đầu ra chuẩn |
| 2 | stderr | Luồng lỗi chuẩn |

Một server có nhiều kết nối đồng thời có thể dùng một FD cho mỗi socket, ngoài các file log, file cấu hình, pipe và descriptor nội bộ khác. Khi số FD mở tăng tới giới hạn, thao tác mở file hoặc socket mới có thể thất bại.

## 5. RLIMIT_NOFILE và giới hạn số file descriptor

RLIMIT_NOFILE giới hạn số file descriptor mà một tiến trình có thể mở. Trên Linux, giá trị limit biểu thị một giới hạn trên của số descriptor; descriptor được cấp có thể mang số nhỏ hơn giá trị giới hạn.

Xem giới hạn:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

Đếm số descriptor hiện đang mở bởi shell:

~~~bash
ls -1 /proc/$$/fd | wc -l
~~~

Xem descriptor của một tiến trình khác:

~~~bash
ls -1 /proc/1234/fd | wc -l
~~~

Thư mục /proc/PID/fd chứa liên kết tượng trưng tới các đối tượng mà tiến trình đang mở. Quyền truy cập có thể bị giới hạn bởi user, ptrace policy hoặc cấu hình bảo mật.

### Khi nào ứng dụng cần tăng nofile?

Các workload thường cần nhiều FD:

- Reverse proxy hoặc API server có nhiều kết nối đồng thời.
- Database quản lý nhiều client và file dữ liệu.
- Message broker duy trì nhiều socket.
- Ứng dụng xử lý nhiều file hoặc pipe.
- Agent quan sát thu thập log và metric từ nhiều nguồn.

Không tăng nofile theo cảm tính. Cần đo số kết nối, FD đang mở, mức tăng đỉnh và số tiến trình trong container.

### Lỗi EMFILE

Khi một tiến trình chạm RLIMIT_NOFILE, syscall mở file hoặc socket mới thường trả về lỗi EMFILE (Too many open files).

Triệu chứng có thể gồm:

- Không nhận được kết nối mới.
- Không mở được file log hoặc file cấu hình.
- Request mới thất bại dù CPU và memory vẫn còn.
- Ứng dụng ghi log lỗi Too many open files.

Tăng nofile có thể giảm lỗi nếu nguyên nhân thực sự là giới hạn quá thấp. Tuy nhiên, nếu ứng dụng rò rỉ FD hoặc không đóng socket/file, tăng giới hạn chỉ trì hoãn sự cố.

## 6. Giới hạn theo tiến trình và giới hạn toàn hệ thống

RLIMIT_NOFILE là giới hạn theo tiến trình. Linux còn có giới hạn số file handle toàn hệ thống.

Hai lỗi cần phân biệt:

- **EMFILE:** tiến trình đã chạm giới hạn FD của chính nó.
- **ENFILE:** hệ thống đã cạn tài nguyên file handle toàn cục hoặc chạm giới hạn liên quan.

Kiểm tra giới hạn file handle toàn hệ thống:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

file-max là ngưỡng file handle toàn hệ thống. Đây không phải cùng loại giới hạn với ulimit -n.

Linux còn có fs.nr_open, là ngưỡng tối đa mà một tiến trình có thể đặt cho RLIMIT_NOFILE:

~~~bash
cat /proc/sys/fs/nr_open
~~~

Một tiến trình không thể nâng nofile vượt qua mức kernel cho phép, kể cả khi cấu hình container yêu cầu giá trị cao hơn. Quyền và cấu hình của host vẫn có ảnh hưởng.

## 7. Cấu hình nofile khi chạy container bằng Docker CLI

Docker cho phép đặt ulimit lúc tạo container bằng tùy chọn --ulimit.

Ví dụ đặt soft 4096 và hard 65535:

~~~bash
docker run -d \
  --name api \
  --ulimit nofile=4096:65535 \
  my-api:1.0
~~~

Đặt soft và hard bằng nhau:

~~~bash
docker run -d \
  --name api \
  --ulimit nofile=65535:65535 \
  my-api:1.0
~~~

Có thể cấu hình nhiều loại limit:

~~~bash
docker run -d \
  --name worker \
  --ulimit nofile=65535:65535 \
  --ulimit core=0 \
  --ulimit fsize=104857600:104857600 \
  my-worker:1.0
~~~

Trong ví dụ:

- nofile đặt giới hạn FD.
- core bằng 0 ngăn tiến trình tạo core dump theo giới hạn này.
- fsize giới hạn kích thước file mà tiến trình có thể tạo hoặc mở rộng; giá trị được tính theo byte.

Chọn giá trị theo workload và chính sách vận hành. Không nên đặt tất cả giới hạn ở mức rất cao nếu chưa đánh giá tác động lên host.

## 8. Khai báo ulimits trong Docker Compose

Compose hỗ trợ trường ulimits cho từng service.

Ví dụ:

~~~yaml
services:
  api:
    image: my-api:1.0
    ulimits:
      nofile:
        soft: 4096
        hard: 65535
      core: 0

  worker:
    image: my-worker:1.0
    ulimits:
      nofile:
        soft: 8192
        hard: 8192
      nproc: 2048
~~~

Mỗi service có thể có giới hạn riêng. API được cấu hình soft nofile 4096 và hard 65535; worker có nofile 8192 cho cả soft/hard và nproc 2048.

Có thể khai báo một giá trị số khi muốn đặt soft và hard bằng nhau:

~~~yaml
services:
  api:
    image: my-api:1.0
    ulimits:
      nofile: 65535
~~~

Sau khi cập nhật Compose file, cần recreate container để cấu hình runtime mới được áp dụng:

~~~bash
docker compose up -d --force-recreate api
~~~

Thay đổi cấu hình ulimit không tự sửa giới hạn của tiến trình trong container cũ đang chạy. Hãy kiểm tra container mới sau recreate.

## 9. Cấu hình mặc định cho container ở Docker daemon

Docker Engine có thể khai báo default ulimits trong cấu hình daemon để áp dụng mặc định cho container, trừ khi container/service chỉ định giá trị riêng.

Ví dụ một phần của /etc/docker/daemon.json trên Linux:

~~~json
{
  "default-ulimits": {
    "nofile": {
      "Name": "nofile",
      "Soft": 4096,
      "Hard": 65535
    }
  }
}
~~~

Đây là ví dụ cấu hình rút gọn; nếu file daemon.json đã có nội dung, phải hợp nhất JSON thay vì ghi đè các thiết lập hiện tại. Thay đổi cấu hình daemon có thể cần restart Docker Engine và ảnh hưởng tới workload đang chạy, vì vậy phải thực hiện theo quy trình quản trị host.

Default ulimit giúp thống nhất giá trị mặc định, nhưng service có thể cần giới hạn khác. Ưu tiên khai báo theo workload khi yêu cầu của từng ứng dụng khác nhau.

## 10. RLIMIT_NPROC và số tiến trình

RLIMIT_NPROC giới hạn số process/task mà các tiến trình có cùng real user ID có thể tạo trên Linux. Linux tính cả thread trong nhóm task này. Khi chạm giới hạn, thao tác tạo tiến trình hoặc thread mới có thể thất bại với EAGAIN.

Trong Bash, ulimit -u thường hiển thị hoặc đặt giới hạn nproc:

~~~bash
ulimit -Su
ulimit -Hu
~~~

Docker CLI:

~~~bash
docker run -d \
  --name worker \
  --ulimit nproc=2048:2048 \
  my-worker:1.0
~~~

Compose:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    ulimits:
      nproc:
        soft: 2048
        hard: 2048
~~~

### Vì sao nproc không giống pids limit?

RLIMIT_NPROC gắn với real UID. Nếu nhiều tiến trình hoặc container dùng cùng UID trên host, giới hạn có thể ảnh hưởng tới nhóm tiến trình cùng UID đó, tùy user namespace mapping.

Cgroup pids controller giới hạn số task trong một cgroup. Docker cung cấp tùy chọn như --pids-limit để giới hạn số process/task của container theo cgroup:

~~~bash
docker run -d \
  --name worker \
  --pids-limit 256 \
  my-worker:1.0
~~~

Hai cơ chế có mục tiêu và phạm vi khác nhau:

| Cơ chế | Phạm vi chính | Mục đích |
|---|---|---|
| RLIMIT_NPROC / ulimit -u | Các process/task có cùng real UID theo ngữ nghĩa Linux | Giới hạn số process/task mà UID có thể tạo |
| Cgroup pids controller | Nhóm task trong cgroup | Giới hạn tổng số task của workload/container |

Nếu mục tiêu là bảo vệ host khỏi một container tạo quá nhiều process, pids limit của cgroups thường thể hiện phạm vi container rõ ràng hơn. Không nên dùng nproc như một thay thế trực tiếp cho --pids-limit.

## 11. Một số giới hạn tiến trình khác

Ngoài nofile và nproc, Docker có thể cấu hình một số RLIMIT khác nếu runtime và host hỗ trợ.

| Giới hạn | Ý nghĩa | Lệnh Bash thường dùng |
|---|---|---|
| Core file size | Kích thước core dump tối đa | ulimit -c |
| File size | Kích thước file tối đa | ulimit -f |
| Stack size | Kích thước stack | ulimit -s |
| CPU time | Thời gian CPU tích lũy của tiến trình | ulimit -t |
| Virtual memory | Không gian địa chỉ ảo | ulimit -v trên shell hỗ trợ |
| Locked memory | Bộ nhớ có thể khóa trong RAM | ulimit -l trên shell hỗ trợ |

Ví dụ đặt giới hạn core dump và stack trong Docker:

~~~bash
docker run --rm \
  --ulimit core=0 \
  --ulimit stack=8388608:8388608 \
  my-app:1.0
~~~

Giá trị stack ở ví dụ được tính theo byte. Cần xem giới hạn và đơn vị theo tài liệu Docker, shell và hệ điều hành đang dùng.

## 12. Ulimit không thay thế giới hạn CPU và memory của cgroups

Một nhầm lẫn phổ biến là dùng ulimit để giới hạn toàn bộ CPU hoặc RAM của container. RLIMIT và cgroups có phạm vi khác nhau.

- RLIMIT_CPU giới hạn thời gian CPU tích lũy của một tiến trình; nó không phân chia CPU giữa container và các workload khác.
- RLIMIT_AS giới hạn không gian địa chỉ ảo của một tiến trình; nó không tương đương giới hạn memory tổng của container.
- Cgroup CPU controller quản lý mức sử dụng CPU của nhóm tiến trình.
- Cgroup memory controller quản lý mức sử dụng memory tổng hợp của nhóm tiến trình.
- Cgroup pids controller giới hạn số task trong nhóm.

Docker cung cấp các cấu hình tài nguyên như:

~~~bash
docker run -d \
  --cpus 1.5 \
  --memory 1g \
  --pids-limit 256 \
  my-worker:1.0
~~~

Các tùy chọn này điều khiển tài nguyên ở cấp container/cgroup. Chúng bổ sung cho ulimit, không thay thế cấu hình nofile hoặc core limit của từng tiến trình.

## 13. Kiểm tra giới hạn thực tế trong container

Sau khi tạo container, không nên chỉ tin vào file Compose hoặc lệnh run. Hãy kiểm tra giới hạn mà tiến trình thực sự nhận được.

### Kiểm tra từ bên trong container

~~~bash
docker exec api sh -c 'ulimit -Sn; ulimit -Hn; ulimit -Su; ulimit -Hu'
~~~

Shell trong image có thể không hỗ trợ đầy đủ cú pháp Bash. Nếu cần dùng Bash, hãy bảo đảm image có Bash; nếu không, sử dụng công cụ tương thích với shell mặc định.

### Kiểm tra /proc/PID/limits

~~~bash
docker exec api sh -c 'cat /proc/1/limits'
~~~

/proc/1/limits hiển thị resource limits của PID 1 trong container. Đây là cách kiểm tra trực tiếp tiến trình chính, thay vì chỉ kiểm tra một shell debug vừa được tạo.

Ví dụ một dòng:

~~~text
Max open files            4096                 65535                files
~~~

Hai cột số lần lượt thể hiện soft và hard limit. Tên resource và cách trình bày phụ thuộc kernel.

### Kiểm tra từ host

Lấy PID host của container:

~~~bash
docker inspect --format '{{.State.Pid}}' api
~~~

Sau đó xem:

~~~bash
cat /proc/12345/limits
~~~

Thay PID ví dụ bằng PID thực tế. Trên Linux, /proc của host có thể hiển thị giới hạn của tiến trình container nếu quyền truy cập cho phép.

## 14. Phân biệt ulimit của shell, Dockerfile và container runtime

Không phải mọi nơi có thể gõ ulimit đều có tác dụng như nhau.

| Nơi cấu hình | Phạm vi |
|---|---|
| Terminal shell trên host | Shell đó và tiến trình con được khởi chạy từ shell |
| RUN ulimit trong Dockerfile | Tiến trình shell/build step trong lúc build, không phải mặc định runtime của container |
| ulimit trong entrypoint | Tiến trình entrypoint và tiến trình con sau khi giới hạn được đặt, nếu quyền cho phép |
| Docker --ulimit | Resource limits cấu hình cho tiến trình container khi tạo container |
| Compose ulimits | Resource limits cấu hình cho service/container |
| Cgroup settings | Giới hạn tổng hợp cho nhóm tiến trình trong cgroup |

Ví dụ sau không phải cách đáng tin cậy để cấu hình ulimit runtime:

~~~dockerfile
RUN ulimit -n 65535
~~~

Lệnh RUN chỉ chạy trong một build step. Process shell của build step kết thúc sau khi lệnh hoàn tất; giới hạn đó không tự trở thành cấu hình runtime của container.

Có thể đặt trong entrypoint:

~~~sh
#!/bin/sh
ulimit -n 65535
exec /app/server
~~~

Cách này phụ thuộc hard limit mà tiến trình entrypoint nhận được và quyền nâng giới hạn. Để cấu hình nhất quán, có thể khai báo ulimits ở Docker CLI, Compose hoặc default-ulimits của daemon.

## 15. Docker Desktop, rootless và giới hạn của host

Container Linux trên Docker Desktop chạy trong môi trường Linux được Desktop quản lý. Resource limits cuối cùng vẫn do kernel của môi trường Linux đó thực thi; giới hạn tài nguyên của VM/backend và cấu hình Desktop cũng có thể ảnh hưởng tới workload.

Với Docker Engine rootless hoặc user namespace remapping:

- Quyền của daemon và user namespace có thể ảnh hưởng khả năng nâng hard limit.
- UID trong container có thể được ánh xạ sang UID khác trên host.
- Một số RLIMIT có ngữ nghĩa theo real UID, nên phạm vi thực tế cần được kiểm tra trong namespace đang dùng.
- Không nên giả định cấu hình trên Docker Engine rootful sẽ có hiệu lực giống hệt trong mọi chế độ rootless.

Host còn có các giới hạn kernel và service manager. Với daemon chạy dưới systemd, giới hạn của chính tiến trình dockerd là một vấn đề riêng với ulimit được cấu hình cho container. Nếu dockerd cạn FD, daemon có thể gặp lỗi khi quản lý container hoặc network ngay cả khi mỗi container có nofile cao.

Để đặt mặc định cho container, dùng default-ulimits của Docker daemon. Để điều chỉnh giới hạn của chính dịch vụ dockerd, quản trị viên cần xem cấu hình systemd/service tương ứng. Không nhầm hai lớp cấu hình này.

## 16. Chẩn đoán lỗi file descriptor và process limit

Khi ứng dụng báo lỗi liên quan tới tài nguyên tiến trình, hãy xác định loại lỗi và đúng PID trước.

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| EMFILE / Too many open files | Tiến trình chạm RLIMIT_NOFILE | /proc/PID/limits, /proc/PID/fd |
| ENFILE | File handle toàn hệ thống cạn hoặc chạm file-max | /proc/sys/fs/file-nr, file-max |
| EAGAIN khi fork/thread | RLIMIT_NPROC, pids cgroup hoặc giới hạn hệ thống | ulimit -u, pids.current, pids.max |
| Process không thể nâng soft limit | Soft limit đã chạm hard limit hoặc thiếu quyền | ulimit -Sn, ulimit -Hn |
| Docker daemon báo lỗi mở file/socket | Giới hạn của dockerd hoặc host | /proc/<dockerd-pid>/limits, FD của daemon |
| Một tiến trình bị lỗi nhưng shell debug không lỗi | Tiến trình có RLIMIT khác shell debug | Kiểm tra đúng /proc/PID/limits |

### Đếm file descriptor của tiến trình

~~~bash
PID=1234
find /proc/$PID/fd -maxdepth 1 -type l | wc -l
~~~

Để xem loại đối tượng đang mở:

~~~bash
ls -l /proc/1234/fd
~~~

Lặp lại việc đo trong lúc tải cao để tìm mức đỉnh. Chú ý rằng đọc /proc/PID/fd có thể bị hạn chế bởi quyền truy cập.

### Kiểm tra pids cgroup

Trong cgroup v2, có thể xem:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đường dẫn thực tế phụ thuộc cgroup namespace và cách runtime mount cgroup filesystem. Nếu file không nằm ở root của mount, cần xác định cgroup path tương ứng.

## 17. Quy trình chọn và áp dụng giới hạn

Khi cấu hình ulimit cho service, làm theo các bước:

1. **Xác định lỗi hoặc mục tiêu:** cần thêm socket, giảm khả năng mở file, giới hạn process hay giới hạn core dump?
2. **Xác định tiến trình:** tìm PID của ứng dụng thực sự, không chỉ shell debug.
3. **Đo mức dùng hiện tại:** số FD, số task, mức đỉnh và tốc độ tăng.
4. **Kiểm tra soft/hard:** đọc /proc/PID/limits hoặc dùng prlimit.
5. **Chọn đúng lớp:** RLIMIT cho tiến trình; cgroup cho tổng tài nguyên container; sysctl cho giới hạn kernel toàn host khi thực sự cần.
6. **Đặt giới hạn:** dùng Docker CLI, Compose hoặc daemon default-ulimits.
7. **Recreate container:** để runtime áp dụng cấu hình mới.
8. **Xác minh:** kiểm tra lại PID 1 và tiến trình ứng dụng, đồng thời quan sát log khi tải tăng.
9. **Theo dõi host:** bảo đảm giá trị mới không đẩy tổng nhu cầu vượt khả năng kernel hoặc host.

Không đặt nofile cực lớn chỉ để che một FD leak. Không đặt nproc thấp đến mức ứng dụng không tạo được worker hoặc thread cần thiết. Cần thử nghiệm với workload đại diện.

## 18. Thực hành: cấu hình nofile cho API service

Giả sử API có nhiều kết nối đồng thời và cần soft nofile 16384, hard nofile 32768.

### Bước 1: Cấu hình trong Compose

~~~yaml
services:
  api:
    image: my-api:1.0
    ulimits:
      nofile:
        soft: 16384
        hard: 32768
~~~

### Bước 2: Tạo hoặc recreate container

~~~bash
docker compose up -d --force-recreate api
~~~

### Bước 3: Kiểm tra PID 1

~~~bash
docker compose exec api sh -c 'cat /proc/1/limits'
~~~

Tìm dòng Max open files và xác nhận hai giá trị là 16384 và 32768.

### Bước 4: Kiểm tra tiến trình ứng dụng

Nếu ứng dụng không phải PID 1, tìm PID của tiến trình:

~~~bash
docker compose exec api ps
~~~

Sau đó đọc /proc/<PID>/limits trong container. Nếu tiến trình được khởi chạy qua entrypoint, cần xác minh nó nhận giới hạn như dự kiến.

### Bước 5: Theo dõi FD khi tải tăng

~~~bash
docker compose exec api sh -c 'ls -1 /proc/1/fd | wc -l'
~~~

Nếu ứng dụng có PID khác 1, thay đường dẫn bằng PID đó. So sánh số FD đang mở với soft limit trong điều kiện tải bình thường và tải đỉnh.

## 19. Thực hành: phân biệt nproc với pids limit

Khai báo trong Compose:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    ulimits:
      nproc:
        soft: 4096
        hard: 4096
    pids_limit: 256
~~~

Hai cấu hình có mục tiêu khác nhau:

- nproc đặt RLIMIT_NPROC theo real UID.
- pids_limit đặt giới hạn task của cgroup cho container.

Kiểm tra trong container:

~~~bash
docker compose exec worker sh -c 'ulimit -u; cat /proc/1/limits'
~~~

Kiểm tra pids controller nếu filesystem cgroup được mount và có thể truy cập:

~~~bash
docker compose exec worker sh -c 'cat /sys/fs/cgroup/pids.current; cat /sys/fs/cgroup/pids.max'
~~~

Nếu container dùng cgroup v1 hoặc mount cgroup khác, đường dẫn và tên file có thể khác. Mục tiêu là xác minh cả RLIMIT của tiến trình và giới hạn cgroup của container.

## 20. Những nhầm lẫn thường gặp

**“ulimit đặt trên host tự động áp dụng cho mọi container.”** Ulimit của shell host áp dụng cho shell và tiến trình con được khởi chạy từ shell đó. Container có cấu hình resource limits riêng do runtime áp dụng.

**“Đổi ulimit trong shell khác sẽ thay đổi tiến trình đang chạy.”** Tiến trình hiện hữu không tự nhận giá trị mới. Cần cấu hình lúc tạo tiến trình hoặc dùng công cụ quản lý giới hạn PID với đủ quyền.

**“Soft limit và hard limit là hai giá trị có thể đặt tùy ý.”** Soft limit không được lớn hơn hard limit; tiến trình không có quyền phù hợp không thể nâng hard limit.

**“Tăng nofile giải quyết mọi lỗi Too many open files.”** EMFILE thường liên quan giới hạn tiến trình, còn ENFILE liên quan file handle toàn hệ thống. FD leak cũng cần được sửa ở ứng dụng.

**“nproc là giới hạn số process riêng của một container.”** Trên Linux, RLIMIT_NPROC có ngữ nghĩa theo real UID. Cgroup pids controller giới hạn task trong cgroup của workload.

**“ulimit -n trong Dockerfile cấu hình runtime.”** Lệnh RUN chỉ tác động build step. Dùng Docker --ulimit, Compose ulimits hoặc daemon defaults cho runtime.

**“RLIMIT_CPU giới hạn CPU quota của container.”** RLIMIT_CPU giới hạn thời gian CPU tích lũy của tiến trình. CPU quota/weight của container do cgroups quản lý.

**“Container có nofile cao thì host không thể cạn FD.”** Mỗi tiến trình có limit riêng nhưng host còn file-max và các giới hạn kernel khác; nhiều container có thể cùng tiêu thụ tài nguyên toàn hệ thống.

## 21. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Một API báo EMFILE nhưng host vẫn còn nhiều file handle. Cần kiểm tra giới hạn và FD của PID nào?
2. Phân biệt soft nofile 4096 với hard nofile 65535. Ứng dụng có thể tự nâng giá trị nào?
3. Vì sao lệnh ulimit -n 8192 trên terminal host không thay đổi PID 1 của container đang chạy?
4. Một container có nhiều worker process cùng mở file. nofile áp dụng theo từng process hay tổng số FD của container?
5. Vì sao nproc có thể ảnh hưởng nhiều tiến trình cùng real UID và khi nào nên dùng pids_limit?
6. Docker Compose đã khai báo ulimits.nofile, nhưng container cũ vẫn hiển thị giới hạn cũ. Cần làm gì?
7. Phân biệt EMFILE với ENFILE và chỉ ra file hệ thống có thể kiểm tra cho giới hạn toàn host.
8. Vì sao RUN ulimit -n 65535 trong Dockerfile không cấu hình được giới hạn runtime?
9. Khi nào nên dùng RLIMIT_CPU, và vì sao nó không thay thế cgroup CPU quota?
10. Một tiến trình không nâng được soft limit lên giá trị mong muốn. Cần kiểm tra hard limit và quyền nào?

## 22. Ghi nhớ

- ulimit là giao diện shell để xem hoặc thay đổi Linux resource limits của shell và tiến trình con.
- RLIMIT thuộc về tiến trình; soft limit là ngưỡng áp dụng, hard limit là mức trần soft limit có thể nâng tới.
- RLIMIT_NOFILE giới hạn file descriptor theo tiến trình; EMFILE thường báo tiến trình đã chạm giới hạn này.
- file-max là giới hạn file handle toàn hệ thống; ENFILE khác với EMFILE.
- RLIMIT_NPROC có ngữ nghĩa theo real UID trên Linux; cgroup pids controller giới hạn task trong nhóm container.
- Docker CLI dùng --ulimit; Docker Compose dùng ulimits; Docker daemon có thể đặt default-ulimits.
- RUN ulimit trong Dockerfile chỉ ảnh hưởng build step; cấu hình runtime phải được đặt ở lớp runtime.
- Kiểm tra /proc/PID/limits để xem giới hạn thực tế của tiến trình, không chỉ shell debug.
- RLIMIT và cgroups bổ sung cho nhau: RLIMIT theo tiến trình, cgroups kiểm soát tài nguyên tổng hợp của workload.
- Đo mức sử dụng trước khi tăng giới hạn và kiểm tra cả giới hạn của host để tránh chuyển sự cố từ container lên toàn hệ thống.
