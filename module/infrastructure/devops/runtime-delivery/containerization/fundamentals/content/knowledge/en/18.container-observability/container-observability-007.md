# Quan sát trạng thái, log và dấu vết vận hành

## Quan sát tiến trình bằng `docker top` và đối chiếu với góc nhìn trong container

Khi điều tra một container, cần biết tiến trình nào đang chạy, process chính có tạo tiến trình con hay không, và các tiến trình đó xuất hiện như thế nào từ host và từ bên trong container. `docker top` cung cấp danh sách process của container thông qua Docker Engine, còn `ps` chạy bên trong container hiển thị process theo PID namespace mà container đang sử dụng. Hai góc nhìn này mô tả cùng một workload nhưng PID, PPID, user name và tập process hiển thị có thể khác nhau.

Khác biệt quan trọng nhất là PID namespace. Tiến trình trong container thường có PID riêng bắt đầu từ `1`, trong khi cùng tiến trình đó có PID khác trên host. `docker top` thường hiển thị PID/PPID theo góc nhìn host; `docker exec ... ps` hiển thị PID/PPID theo góc nhìn bên trong container. Không nên đối chiếu hai danh sách chỉ bằng cột PID. Hãy dùng `NSpid` trong `/proc/<host-pid>/status`, process start time, command và quan hệ cha-con để xác định đúng tiến trình.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quan sát process từ hai phía giúp hiểu PID namespace, xác minh tiến trình chính, điều tra child process bị treo, nhận diện process zombie và xử lý sự cố mà không nhầm PID trong container với PID trên host.

### 1. `docker top` dùng để làm gì?

Lệnh `docker top` hiển thị các tiến trình đang chạy trong một container:

```bash
docker top orders-api
```

Lệnh này được gọi từ Docker CLI, gửi yêu cầu tới Docker Engine và trả về danh sách process của container. Nó hữu ích khi:

- Image tối giản không có `ps`, `top` hoặc shell.
- Không muốn cài thêm công cụ debug vào image production.
- Cần xem PID host để đối chiếu với `/proc`, host metrics hoặc kernel log.
- Muốn xác nhận tiến trình chính và các tiến trình con thực sự tồn tại.
- Cần xem process sau khi ứng dụng bị treo nhưng container vẫn ở trạng thái `running`.

`docker top` cần container đang chạy. Nếu container đã thoát hoặc bị xóa, hãy dùng `docker ps -a`, `docker inspect` và log đã lưu để điều tra lần chạy trước; không thể xem process tree hiện tại của một container đã kết thúc.

### 2. Cú pháp và tùy chọn format

Cú pháp:

```bash
docker top CONTAINER [ps OPTIONS]
```

Ví dụ xem danh sách mặc định:

```bash
docker top orders-api
```

Có thể truyền tùy chọn tương thích với lệnh `ps` của host:

```bash
docker top orders-api -eo pid,ppid,user,stat,comm,args
```

Các cột hữu ích:

| Cột | Ý nghĩa |
|---|---|
| `PID` | Process ID theo góc nhìn host trong kết quả `docker top` |
| `PPID` | Parent PID theo góc nhìn host |
| `USER` | User name được host `ps` phân giải từ UID/GID nếu có |
| `STAT` | Trạng thái process theo cách `ps` của host biểu diễn |
| `COMM` | Tên executable/process ngắn |
| `ARGS` | Command line và tham số process |
| `%CPU`, `%MEM` | Một số implementation `ps` có thể cung cấp mức sử dụng tương ứng |

Các cột và option được hỗ trợ phụ thuộc implementation `ps` trên host và nền tảng Docker Engine. Trên Linux, ví dụ `-eo ...` thường hoạt động; cú pháp `ps` trên macOS, BusyBox hoặc các hệ thống khác có thể khác. Nếu một option không được hỗ trợ, bắt đầu bằng `docker top CONTAINER` rồi điều chỉnh theo host.

`ARGS` có thể chứa token hoặc password nếu ứng dụng truyền secret qua command line. Hạn chế chia sẻ output nguyên văn; không thiết kế ứng dụng để đặt secret trong argument.

### 3. Xem process từ bên trong container

Nếu image có công cụ `ps`, có thể xem process theo PID namespace của container:

```bash
docker exec orders-api ps -ef
```

Hoặc dùng định dạng tùy chọn của procps trên Linux:

```bash
docker exec orders-api ps -eo pid,ppid,user,stat,comm,args
```

Trong container có BusyBox, cú pháp có thể ngắn hơn:

```bash
docker exec orders-api ps
```

Không phải mọi image đều có `ps`. Distroless và nhiều image production tối giản không chứa shell hay procps để giảm kích thước và bề mặt tấn công. Khi đó, `docker top` là cách quan sát hữu ích từ host; có thể đọc `/proc` nếu được mount và có quyền truy cập, hoặc dùng ephemeral debug container theo cơ chế của nền tảng điều phối.

`docker exec` tạo một process mới trong container đang chạy. Lệnh `ps` được thực thi trong PID namespace của container, nên PID `1` thường là tiến trình init của container, không phải PID `1` của host.

### 4. PID namespace tạo ra hai số PID cho cùng một process

Linux PID namespace cho phép một process có PID khác nhau ở từng cấp namespace. Ví dụ:

```text
Host PID namespace                 Container PID namespace
------------------                 -----------------------
PID 1  systemd                     PID 1  java -jar app.jar
PID 2480 containerd-shim            PID 1  (same Java process)
PID 2517 java -jar app.jar          PID 1  (same Java process)
PID 2530 worker-thread/process      PID 14 worker process
```

Sơ đồ chỉ minh họa quan hệ PID; PID cụ thể phụ thuộc host và runtime. Cùng một process Java có thể được host nhìn thấy là PID `2517`, trong khi bên trong container nó là PID `1`.

Khi chạy:

```bash
docker top orders-api -eo pid,ppid,comm,args
docker exec orders-api ps -eo pid,ppid,comm,args
```

Hai lệnh có thể liệt kê cùng tiến trình nhưng cột `PID` khác nhau. Đó là hành vi bình thường của PID namespace, không phải Docker tạo hai bản sao của process.

### 5. Dùng `NSpid` để đối chiếu PID host và PID container

Trên Linux host, file `/proc/<host-pid>/status` có thể chứa trường `NSpid`. Trường này liệt kê PID của process qua các cấp PID namespace, từ namespace ngoài cùng mà procfs đang thể hiện tới namespace sâu hơn.

Ví dụ minh họa:

```text
Name:   java
Pid:    2517
PPid:   2480
NSpid:  2517 1
```

Trong ví dụ, process có PID `2517` trên host và PID `1` trong PID namespace của container. Nếu có nhiều lớp PID namespace lồng nhau, `NSpid` có thể có nhiều số hơn.

Lấy PID init của container từ Docker:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
printf 'Host PID: %s\n' "$PID"
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
```

`State.Pid` trong inspect là PID init của container theo host. Trên Linux, có thể dùng PID đó để đọc `/proc/<pid>/status`, `/proc/<pid>/cmdline` hoặc `/proc/<pid>/stat`, tùy quyền của người vận hành và chính sách host.

Nếu container không chạy, `.State.Pid` thường là `0`; không dùng giá trị đó để truy cập `/proc/0`. Kiểm tra `.State.Running` hoặc `docker ps` trước khi đọc process state.

### 6. PPID và cây tiến trình

`PPID` cho biết process cha. Khi đọc `docker top`, PPID thường ở host PID namespace; khi đọc `ps` bên trong container, PPID ở PID namespace container. Vì vậy, cùng một cây process có thể mang số PID/PPID khác nhau ở hai góc nhìn.

Ví dụ trong container:

```text
PID  PPID  COMMAND
1    0     /app/entrypoint.sh
7    1     java -jar /app/app.jar
14   7     /app/worker
```

Góc nhìn host có thể hiển thị:

```text
PID   PPID  COMMAND
2517  2480  /app/entrypoint.sh
2521  2517  java -jar /app/app.jar
2530  2521  /app/worker
```

Các PID khác nhau nhưng quan hệ cha-con tương ứng. Để xem cây process, `ps` trong container có thể hỗ trợ:

```bash
docker exec orders-api ps -eo pid,ppid,stat,comm,args --forest
```

Tùy procps/BusyBox, option `--forest` có thể không tồn tại. Trên host, có thể dùng:

```bash
docker top orders-api -eo pid,ppid,stat,comm,args
```

`docker top` không đảm bảo mọi implementation sẽ vẽ cây như `ps --forest`; nó cung cấp dữ liệu process để người vận hành đối chiếu.

### 7. PID 1 bên trong container có vai trò đặc biệt

Process đầu tiên trong PID namespace thường nhận PID `1`. Nó có vai trò quan trọng:

- Là tiến trình gốc của cây process trong namespace.
- Nhận tín hiệu gửi tới PID 1 trong container, chẳng hạn tín hiệu stop từ runtime sau khi Docker gửi stop signal.
- Có trách nhiệm thu nhận (reap) các process con mồ côi được chuyển về cho nó trong namespace.
- Khi PID 1 kết thúc, các process còn lại trong PID namespace thường bị kernel kết thúc theo cơ chế PID namespace.

Nếu ứng dụng chạy trực tiếp bằng `exec` làm PID 1, nó cần xử lý tín hiệu và thu dọn child process đúng cách. Nếu entrypoint khởi chạy ứng dụng như process con nhưng shell không `exec`, shell có thể trở thành PID 1 và không chuyển tiếp tín hiệu như mong muốn.

Ví dụ entrypoint tốt:

```sh
#!/bin/sh
set -eu
exec java -jar /app/app.jar
```

Lệnh `exec` thay thế shell bằng Java, giúp Java nhận tín hiệu trực tiếp. Nếu ứng dụng cần quản lý nhiều process con, cân nhắc một init nhỏ như `tini` hoặc cơ chế init phù hợp; không mặc định mọi ứng dụng chỉ cần một process đều cần supervisor.

### 8. Quan sát process khi image không có `ps`

Image tối giản có thể không chứa shell, `ps`, `top`, `grep` hoặc package manager. Điều này không ngăn người vận hành xem process từ host:

```bash
docker top orders-api
```

Trên Linux host, có thể đọc thông tin của process qua `/proc`:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
test "$PID" -gt 0 || exit 1

cat "/proc/$PID/status"
tr '\0' ' ' < "/proc/$PID/cmdline"
cat "/proc/$PID/cgroup"
```

`/proc/<pid>/cmdline` phân tách argument bằng byte NUL; dùng `tr` trong ví dụ để hiển thị thành một dòng. Command line có thể chứa thông tin nhạy cảm, nên không lưu output này vào log chung nếu chưa kiểm tra.

Để xem các process con, cần lấy danh sách PID thuộc container từ `docker top`, sau đó đọc `/proc/<pid>/status` hoặc `/proc/<pid>/stat` tương ứng. Trên host, quyền truy cập `/proc` có thể bị hạn chế bởi UID, `hidepid`, ptrace access checks, LSM policy hoặc container/runtime security configuration.

### 9. Đối chiếu UID và USER giữa host và container

Cột `USER` của `docker top` được tạo bởi công cụ `ps` trên host. Cột `USER` của `ps` trong container được phân giải theo `/etc/passwd` trong filesystem container. Vì vậy, cùng một UID số có thể hiển thị tên khác nhau:

```text
Host ps:       USER=231072
Container ps:  USER=app
```

Điều này có thể xảy ra khi container dùng user namespace remapping hoặc host không có tên account tương ứng. Khi đối chiếu quyền, UID/GID số thường đáng tin cậy hơn user name hiển thị.

Kiểm tra danh tính trong container:

```bash
docker exec orders-api id
docker exec orders-api sh -c 'grep -E "^(Uid|Gid|NSpid):" /proc/1/status'
```

Kiểm tra process từ host:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
grep -E '^(Uid|Gid|NSpid):' "/proc/$PID/status"
```

Nếu user namespace mapping được bật, UID trong container có thể ánh xạ sang subordinate UID trên host. Đừng kết luận process là root host chỉ vì `ps` trong container hiển thị `root` hoặc UID `0`.

### 10. Process state: running, sleeping, stopped và zombie

`ps` có thể hiển thị trạng thái process trong cột `STAT`. Các ký tự thường gặp trên Linux:

| Ký hiệu | Ý nghĩa khái quát |
|---|---|
| `R` | Đang chạy hoặc sẵn sàng chạy trên CPU |
| `S` | Interruptible sleep, thường chờ event/I/O |
| `D` | Uninterruptible sleep, thường liên quan I/O hoặc kernel wait |
| `T` | Stopped hoặc bị job control/debugger dừng |
| `Z` | Zombie: process đã kết thúc nhưng entry chưa được parent thu nhận |
| `I` | Idle kernel thread trên một số kernel |

Có thể xem state:

```bash
docker top orders-api -eo pid,ppid,stat,comm,args
docker exec orders-api ps -eo pid,ppid,stat,comm,args
```

Một process ở trạng thái `D` kéo dài có thể gợi ý storage/network filesystem hoặc kernel I/O bị kẹt. Process `Z` không còn thực thi; nó chờ parent gọi `wait()` để thu nhận exit status. Nhiều zombie có thể cho thấy ứng dụng hoặc init không reap child process đúng cách.

Không kết luận lỗi chỉ từ một snapshot `STAT`. Cần xem trạng thái theo thời gian, log ứng dụng, I/O metrics và quan hệ PPID.

### 11. Thread và process có thể được hiển thị khác nhau

Trên Linux, thread là task có chung một số tài nguyên với thread group. Công cụ `ps` có thể mặc định hiển thị process leader, hoặc hiển thị thread khi dùng tùy chọn tương ứng. Ví dụ với procps:

```bash
docker exec orders-api ps -eLf
```

Hoặc từ host, tùy implementation:

```bash
docker top orders-api -eLf
```

Không phải mọi phiên bản `docker top`/host `ps` hỗ trợ cùng option. Số dòng lớn hơn khi hiển thị thread không nhất thiết có nghĩa ứng dụng tạo thêm process độc lập. Với Java, một process JVM có thể có nhiều thread; cần phân biệt PID/TID và process count khi điều tra `pids_limit` hoặc thread exhaustion.

### 12. Góc nhìn `/proc` trong container và trên host

`/proc` là procfs cung cấp thông tin về process và kernel. Khi procfs được mount trong PID namespace container, các entry process thường phản ánh những PID nhìn thấy trong namespace đó.

Trong container:

```bash
docker exec orders-api sh -c 'ls /proc | head'
docker exec orders-api cat /proc/1/status
docker exec orders-api cat /proc/1/cgroup
```

Trên host:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
cat "/proc/$PID/status"
cat "/proc/$PID/cgroup"
```

Container có thể nhìn thấy `/proc/1` là process chính của mình, trong khi host nhìn thấy process đó bằng PID lớn hơn. Các trường `NSpid`, `NStgid` và `NSpgid` (nếu kernel cung cấp) giúp hiểu mapping giữa namespace.

Không mount `/proc` của host vào container chỉ để debug; điều đó có thể làm lộ process và thông tin host. Dùng `docker top`, `docker inspect`, host `/proc` với quyền phù hợp hoặc công cụ debug được kiểm soát.

### 13. Đối chiếu một process cụ thể qua hai góc nhìn

Giả sử `docker top` cho thấy Java có PID host `2521`. Đọc thông tin process từ host:

```bash
grep -E '^(Name|Pid|PPid|NSpid|Uid|Gid):' /proc/2521/status
```

Kết quả minh họa:

```text
Name:   java
Pid:    2521
PPid:   2517
Uid:    10001 10001 10001 10001
Gid:    10001 10001 10001 10001
NSpid:  2521 7
```

Trong container, process đó có PID `7`:

```bash
docker exec orders-api ps -p 7 -o pid,ppid,user,stat,comm,args
```

Kết quả có thể cho thấy PID `7`, PPID `1`, tên user `app`. Trên host, cùng process là PID `2521`, PPID `2517`, user có thể được hiển thị là UID số. Đây là cùng một process được quan sát từ hai namespace.

Nếu process đã kết thúc giữa hai lệnh, PID có thể được tái sử dụng. Khi cần đối chiếu chính xác trong điều tra race condition, ghi nhận process start time từ `/proc/<pid>/stat` hoặc dùng công cụ tracing có định danh process phù hợp; không chỉ dựa vào PID.

### 14. Khi `docker top` và `ps` hiển thị danh sách khác nhau

Một số nguyên nhân có thể xảy ra:

- **Khác PID namespace:** một danh sách hiển thị PID host, danh sách kia hiển thị PID container.
- **Khác thời điểm:** process có thể sinh ra hoặc kết thúc giữa hai lệnh.
- **Khác tùy chọn `ps`:** một lệnh hiển thị thread, process con hoặc user format khác lệnh kia.
- **Khác quyền quan sát:** host/container có giới hạn truy cập `/proc` hoặc process metadata.
- **Process namespace sharing:** container dùng `--pid=host` hoặc `--pid=container:<id>` nên góc nhìn không còn là PID namespace riêng.
- **Tool implementation:** procps, BusyBox và `ps` trên host có option, format khác nhau.
- **Container state thay đổi:** container bị restart/recreate giữa lúc thu thập; PID và process tree đã thay đổi.

Quy trình so sánh:

1. Ghi container ID và timestamp của cả hai lần quan sát.
2. Xác nhận container đang chạy và PID namespace mode bằng `docker inspect`.
3. Chọn cùng nhóm cột: PID, PPID, state, command.
4. Dùng `NSpid` để ánh xạ host PID sang PID trong container.
5. Xác nhận process start time nếu nghi ngờ PID được tái sử dụng.
6. Kiểm tra có thread listing hoặc filter khác nhau không.

### 15. Namespace sharing làm thay đổi góc nhìn

Container mặc định thường có PID namespace riêng, nhưng có thể chia sẻ PID namespace theo cấu hình:

```bash
# Dùng PID namespace của host
docker run --pid=host image:tag

# Chia sẻ PID namespace của container khác
docker run --pid=container:target-container image:tag
```

Với `--pid=host`, process trong container có thể nhìn thấy nhiều process host qua `/proc` và `ps`, tùy quyền truy cập. Với `--pid=container:target-container`, hai container chia sẻ cùng PID namespace; chúng có thể nhìn thấy process của nhau theo quy tắc namespace và quyền kernel.

Kiểm tra mode:

```bash
docker inspect --format 'PidMode={{.HostConfig.PidMode}}' orders-api
```

Giá trị rỗng thường biểu thị dùng PID namespace riêng mặc định, nhưng cần đối chiếu cấu hình runtime và nền tảng. Host PID mode làm giảm mức cô lập; chỉ sử dụng khi workload có yêu cầu cụ thể như một số agent giám sát host.

### 16. Giới hạn quan sát bởi quyền và security policy

Không phải process nào cũng có thể đọc đầy đủ thông tin của process khác. Các kiểm soát có thể ảnh hưởng gồm:

- UID/GID và DAC permission.
- User namespace mapping.
- `hidepid` mount option của procfs.
- ptrace access checks và Yama policy.
- AppArmor/SELinux policy.
- Capability như `CAP_SYS_PTRACE` trong phạm vi được phép.
- Quyền truy cập Docker daemon/API.

Không cấp `CAP_SYS_PTRACE` hoặc `--privileged` chỉ để làm `ps` hiển thị thêm thông tin. Trước tiên xác định process nào cần quan sát, từ host hay container, và dùng công cụ có quyền tối thiểu. Người có quyền truy cập Docker daemon rootful vốn đã có quyền rất rộng; bảo vệ Docker socket là một phần của bảo vệ host.

### 17. Dùng `docker inspect` để xác định process init và PID mode

Inspect cung cấp trạng thái và PID init của container:

```bash
docker inspect --format \
  'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} InitHostPID={{.State.Pid}} PidMode={{.HostConfig.PidMode}}' \
  orders-api
```

`State.Pid` là PID host của process init khi container đang chạy. `HostConfig.PidMode` cho biết container có chia sẻ PID namespace hay không. Có thể dùng thông tin này để bắt đầu đối chiếu với `docker top` và `/proc`.

Không nhầm `State.Pid` với PID container. Nếu PID namespace riêng, process init thường là PID `1` bên trong container nhưng có PID lớn hơn trên host. Nếu container chia sẻ PID namespace, ý nghĩa PID sẽ khác.

### 18. Công cụ bổ sung khi cần điều tra sâu

Nếu `docker top` và `ps` chưa đủ, có thể dùng công cụ host phù hợp:

| Công cụ | Mục đích |
|---|---|
| `pstree` | Xem cây process và quan hệ cha-con |
| `pidstat` | Theo dõi CPU, memory fault và I/O theo process |
| `top`/`htop` | Quan sát process và tài nguyên tương tác |
| `strace` | Quan sát system call của process khi được phép |
| `nsenter` | Vào namespace của process để kiểm tra góc nhìn tương ứng |
| `procfs` | Đọc status, cmdline, cgroup và process metadata |

Ví dụ dùng `nsenter` trên Linux host để vào PID namespace của container:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
sudo nsenter --target "$PID" --pid --mount -- ps -ef
```

Tùy cách mount namespace và procfs, để `ps` thấy đúng PID namespace cần gắn mount namespace tương ứng và bảo đảm procfs phản ánh PID namespace đó. Câu lệnh ví dụ minh họa cách tiếp cận; trên host production cần kiểm tra option `nsenter` và quyền phù hợp trước khi dùng.

Không chạy `strace`, `gdb` hoặc attach debugger vào process production nếu chưa đánh giá tác động hiệu năng, quyền và dữ liệu nhạy cảm. Tracing có thể làm process chậm hoặc làm lộ argument, payload và nội dung bộ nhớ.

### 19. Bài thực hành: so sánh `docker top` và `ps` trong container

Chạy một container có shell và procps để quan sát:

```bash
docker run -d --name process-lab \
  alpine:3.20 \
  sh -c 'sleep 600 & wait'
```

Image Alpine mặc định có BusyBox `ps`; cú pháp output có thể khác procps. Xem process từ host:

```bash
docker top process-lab
```

Xem process từ trong container:

```bash
docker exec process-lab ps
```

Lấy PID init host và mapping:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' process-lab)
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
```

Quan sát rằng init process có PID `1` bên trong container nhưng PID khác trên host. Process `sleep` cũng có hai PID tương ứng ở hai namespace.

Kết thúc lab:

```bash
docker rm -f process-lab
```

Nếu không muốn pull image mới trong môi trường thực tế, dùng image lab đã có sẵn và được phê duyệt. Không chạy lệnh lab trên host production.

### 20. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| PID trong `docker top` khác PID trong `docker exec ps` | Hai lệnh nhìn từ host PID namespace và container PID namespace | Dùng `NSpid` và PID mapping để đối chiếu |
| `docker exec ... ps` báo `ps: not found` | Image tối giản không chứa procps/BusyBox ps | Dùng `docker top` hoặc công cụ host; không thêm debug package vào production tùy tiện |
| `docker top` không chạy với container đã thoát | Không còn process đang chạy để liệt kê | Dùng inspect, logs, events và dữ liệu đã lưu |
| User name khác nhau giữa hai danh sách | Host và container dùng `/etc/passwd` khác nhau hoặc UID remap | So sánh UID/GID số và mapping |
| PPID không khớp | PPID được biểu diễn ở hai namespace khác nhau hoặc process thay đổi giữa hai lần đọc | Dùng cùng thời điểm, `NSpid`, process start time |
| Không thấy process host từ trong container | PID namespace riêng là hành vi cô lập mặc định | Kiểm tra PID mode; không bật host PID chỉ để debug |
| Nhiều dòng process hơn dự kiến | Một lệnh hiển thị thread, lệnh kia chỉ hiển thị process leader | Chuẩn hóa option `ps` và phân biệt PID/TID |
| Process `Z` tích tụ | Parent không thu nhận child exit status | Kiểm tra init/supervisor và logic `wait()` |
| Process `D` kéo dài | Có thể đang chờ I/O hoặc kernel operation | Kiểm tra storage, network filesystem, kernel và I/O metrics |
| Không đọc được `/proc/<pid>` trên host | Thiếu quyền, hidepid, ptrace/LSM policy hoặc process đã kết thúc | Xác minh quyền và PID; không cấp privileged một cách mặc định |

### 21. Checklist quan sát process

- [ ] Xác định đúng container name/ID và xác nhận container đang chạy.
- [ ] Dùng `docker top` để lấy process list từ host.
- [ ] Dùng `docker exec ... ps` nếu image có công cụ và cần góc nhìn container.
- [ ] Chuẩn hóa các cột PID, PPID, STAT, USER, COMM và ARGS.
- [ ] Ghi timestamp và container ID để tránh so sánh hai lần chạy khác nhau.
- [ ] Dùng `docker inspect` lấy `State.Pid` và `HostConfig.PidMode`.
- [ ] Dùng `/proc/<host-pid>/status` và `NSpid` để đối chiếu PID namespace.
- [ ] So sánh UID/GID số thay vì chỉ dựa vào user name.
- [ ] Kiểm tra PID 1, child process, zombie và trạng thái `D` kéo dài.
- [ ] Phân biệt process leader với thread khi số dòng không khớp.
- [ ] Không bật host PID namespace hoặc cấp `CAP_SYS_PTRACE` chỉ để debug thông thường.
- [ ] Không lưu command line có thể chứa secret vào log chia sẻ.
- [ ] Dùng công cụ tracing/debug sâu trên staging hoặc theo quy trình được phê duyệt.

`docker top` cho phép quan sát process của container từ host mà không phụ thuộc công cụ debug có trong image. `ps` chạy bên trong container cho góc nhìn theo PID namespace của container, nơi process init thường là PID `1`. Hai danh sách có thể khác PID, PPID và user name dù đang mô tả cùng tiến trình. Khi đối chiếu bằng container ID, timestamp, `State.Pid`, `NSpid`, UID/GID và process state, người vận hành có thể xác định đúng process tree, hiểu vai trò PID namespace và điều tra lỗi tiến trình mà không cần nới lỏng ranh giới bảo mật.
