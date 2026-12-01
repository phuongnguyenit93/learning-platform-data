# Quan hệ giữa tiến trình trong container với hệ điều hành máy chủ

## 1. Tiến trình trong container có thực sự chạy trên máy chủ?

**Có.** Với Linux container, ứng dụng bên trong container vẫn là **tiến trình Linux được kernel của Docker host lập lịch và quản lý**. Container không tự mang theo một kernel mới. Kernel quản lý tiến trình đó bằng những cơ chế vốn có của Linux, đặc biệt là *namespaces* (phạm vi nhìn thấy và cách ly), *cgroups* (theo dõi và giới hạn tài nguyên) và các cơ chế kiểm soát quyền.

Khác biệt là một tiến trình trong container có thể **nhìn thấy một thế giới hệ điều hành khác** với những gì tiến trình trên host nhìn thấy. Ví dụ, nó thấy mình là PID 1 trong container, chỉ thấy một tập con tiến trình, có hostname riêng, có giao diện mạng riêng và nhìn thấy một hệ thống tệp được ghép từ image cùng các mount đã cấu hình. Trên Docker host Linux, kernel vẫn gán cho chính tiến trình đó một PID thuộc không gian PID của host.

Điều này nối trực tiếp kiến thức về Docker Engine, image và container với vận hành ứng dụng: image cung cấp các tệp và metadata cần để khởi chạy; **container là môi trường chạy được cấu hình**; còn **tiến trình ứng dụng là thực thể thực sự tiêu thụ CPU, bộ nhớ, mở socket, ghi tệp và nhận tín hiệu**.

```mermaid
flowchart TB
    CLI["docker run / Docker CLI"] --> E["Docker Engine"]
    E --> R["containerd + OCI runtime"]
    R --> A["Container A: tiến trình ứng dụng"]
    R --> B["Container B: tiến trình ứng dụng"]
    A --> K["Kernel Linux của Docker host"]
    B --> K
    H["Tiến trình thông thường trên host"] --> K
    K --> HW["CPU / RAM / thiết bị / mạng"]
```

Sơ đồ mô tả quan hệ điều khiển và sử dụng tài nguyên, **không phải một cây tiến trình cha–con cố định**. Docker Engine phối hợp với các thành phần runtime để tạo và quản lý container; tùy phiên bản và cấu hình có thể có `containerd`, `containerd-shim` và một OCI runtime như `runc`. Sau khi tiến trình ứng dụng được tạo, kernel mới là thành phần trực tiếp lập lịch và thực thi nó. Không nên hình dung mọi lệnh CPU của ứng dụng đều phải đi qua Docker CLI hoặc daemon.

> **Lưu ý về chữ “host”:** Trên Linux cài Docker Engine trực tiếp, Docker host thường chính là máy Linux đó. Trên Docker Desktop cho Windows/macOS khi chạy **Linux container**, Docker Engine và Linux container hoạt động trong một môi trường Linux/VM do Docker Desktop quản lý. Vì thế “kernel host” trong bài là **kernel Linux của môi trường chạy Docker Engine**, không phải kernel Windows/macOS. Windows container là trường hợp riêng, sử dụng cơ chế cô lập của Windows và kernel Windows tương thích.

## 2. Nhìn cùng một tiến trình từ hai phía

Giả sử Docker Engine khởi động một chương trình `python app.py` trong container `web`. Tiến trình này có hai cách nhận diện tương ứng với hai PID namespace:

| Góc nhìn | Tiến trình được nhìn thấy như thế nào? |
|---|---|
| **Bên trong container** | `python app.py` có thể là **PID 1** nếu đó là tiến trình đầu tiên của PID namespace và không có init trung gian. `ps` trong container thường chỉ liệt kê các tiến trình thuộc namespace đó. |
| **Trên Linux Docker host** | Vẫn chính tiến trình Python ấy, nhưng có **PID khác** do PID namespace của host cấp, chẳng hạn PID 4250. Công cụ của host có thể nhìn thấy tiến trình nếu có quyền. |
| **Bên trong container khác** | Thông thường không nhìn thấy tiến trình của `web`, vì container kia dùng PID namespace riêng. Có những lựa chọn đặc biệt cho phép chia sẻ namespace. |

Ví dụ minh họa (các số PID chỉ là giả định):

```text
Nhìn từ Linux Docker host:               Nhìn từ container web:

  PID 1    systemd                         PID 1  python app.py
  PID 4250 python app.py  <──────────────>  cùng một tiến trình
  PID 4300 ứng dụng ở container khác       (không thấy PID 4300)
```

Đây là **một tiến trình**, không phải hai bản sao. PID chỉ có ý nghĩa trong phạm vi PID namespace mà ta đang quan sát. Trong kernel, các namespace có quan hệ phân cấp: namespace cha có thể nhìn thấy tiến trình thuộc namespace con dưới PID của namespace cha; từ namespace con, tiến trình thông thường không thấy toàn bộ tiến trình của namespace cha.

Các điểm cần phân biệt:

- **Container ID** nhận diện đối tượng container do Docker quản lý; **PID** nhận diện tiến trình trong một PID namespace. Chúng không thay thế nhau.
- **Image ID/digest** nhận diện nội dung image. Image là dữ liệu, không có tiến trình hoặc PID đang chạy.
- **`docker run -d`** tách Docker CLI khỏi terminal; tiến trình ứng dụng trong container vẫn chạy theo cách bình thường, không phải một loại tiến trình “ảo”.
- Một container có thể có nhiều tiến trình. “Mỗi container một tiến trình” là quy tắc thiết kế thường hữu ích, **không phải giới hạn kỹ thuật**.

## 3. Linux namespaces tạo ra góc nhìn riêng

Một namespace giới hạn phần tài nguyên hệ điều hành mà một nhóm tiến trình nhìn thấy hoặc quản lý. Docker kết hợp nhiều namespace để tạo môi trường cô lập; các namespace thực tế được tạo hoặc chia sẻ phụ thuộc tùy chọn chạy và cấu hình Docker Engine.

| Namespace | Vai trò đối với tiến trình | Ví dụ quan sát |
|---|---|---|
| **PID** | Tách bảng PID được nhìn thấy; tiến trình đầu tiên trong namespace trở thành PID 1 của namespace đó. | `ps` trong container không mặc nhiên thấy các dịch vụ khác trên host. |
| **Mount** | Cung cấp góc nhìn riêng về các mount và cây filesystem. | `/app` có thể chứa mã từ image; một volume có thể được gắn vào `/data`. |
| **Network** | Tách giao diện mạng, địa chỉ, bảng định tuyến và cổng lắng nghe. | Ứng dụng bind `0.0.0.0:8080` trong container mà không tự động publish cổng ra host. |
| **UTS** | Tách hostname và domain name hệ thống. | `hostname` trong container có thể khác hostname của Docker host. |
| **IPC** | Tách một số cơ chế giao tiếp liên tiến trình như System V IPC và POSIX message queues. | Các tiến trình của container khác không mặc nhiên chia sẻ IPC namespace. |
| **User** | Ánh xạ UID/GID và phạm vi quyền giữa namespace và host khi được bật. | UID 0 trong user namespace có thể ánh xạ sang UID không đặc quyền ở host. |
| **Cgroup** | Tách góc nhìn về cây cgroup khi sử dụng cgroup namespace. | Đường dẫn cgroup mà ứng dụng nhìn thấy có thể khác góc nhìn trên host. |

**PID namespace** tạo ra sự khác biệt nổi bật nhất đối với bài này. Khi tiến trình gọi `getpid()`, kernel trả về PID phù hợp với namespace của tiến trình. Nếu đọc `/proc`, công cụ `ps` thường dựa vào procfs được mount phù hợp với namespace hiện tại. Vì vậy cùng một ứng dụng có thể hiện là PID 1 ở trong container và PID hàng nghìn khi xem từ Linux host.

**Mount namespace** không biến filesystem thành “đĩa riêng”. Hệ thống tệp của container thường kết hợp các lớp image chỉ đọc với lớp ghi của container và các bind mount/volume nếu có. Cuối cùng, các thao tác đọc/ghi vẫn được kernel và hệ thống lưu trữ của Docker host thực hiện, áp dụng quyền truy cập và các giới hạn có liên quan.

**Network namespace** tách địa chỉ và socket mạng. Hai container khác nhau có thể cùng lắng nghe cổng `8080` **trong namespace của từng container**, trong khi việc publish cả hai cùng một địa chỉ và cổng trên host sẽ phát sinh xung đột. Container có thể giao tiếp qua mạng Docker được cấu hình; mạng riêng không đồng nghĩa mọi lưu lượng đều bị chặn.

Namespaces không phải ranh giới bảo mật duy nhất. Các quyền như Linux capabilities, seccomp, AppArmor/SELinux (khi có), quyền filesystem, user namespace và chính sách ở host vẫn quyết định tiến trình được phép làm gì.

## 4. cgroups giúp kernel kiểm soát tài nguyên của các tiến trình

Namespaces chủ yếu trả lời câu hỏi **“tiến trình nhìn thấy gì?”**. Control groups (*cgroups*) trả lời câu hỏi **“một nhóm tiến trình được dùng bao nhiêu tài nguyên?”**. Kernel Linux theo dõi và thực thi các chính sách này trên những tiến trình thực tế.

Các ví dụ Docker thường gặp:

| Tùy chọn chạy | Tác động chính | Điều cần hiểu |
|---|---|---|
| `--memory 256m` | Thiết lập giới hạn bộ nhớ cho container. | Khi vượt giới hạn và không thể thu hồi đủ bộ nhớ, tiến trình có thể bị OOM kill. |
| `--cpus 0.5` | Giới hạn mức CPU thông qua cơ chế quota của scheduler. | Không đồng nghĩa ghim container vĩnh viễn vào đúng “nửa lõi” vật lý. |
| `--pids-limit 64` | Giới hạn số tiến trình/tác vụ được phép tạo trong phạm vi kiểm soát PID cgroup. | Hữu ích để hạn chế việc sinh quá nhiều tiến trình hoặc thread; không phải số PID tối đa trên toàn host. |
| `--cpuset-cpus 0,1` | Ràng buộc các CPU logic được phép chạy. | Cần biết topology CPU và CPU nào khả dụng cho Docker Engine. |

```bash
docker run -d --name process-demo \
  --memory 128m --cpus 0.5 --pids-limit 64 \
  alpine:3.20 sleep 600
```

Lệnh trên tạo container có tiến trình `sleep 600` và áp giới hạn minh họa. Nó không làm phát sinh một “CPU container” hay một “RAM container” vật lý riêng: kernel vẫn phân phối CPU và RAM thật của Docker host. Docker thường dùng cgroups để theo dõi tài nguyên của cả nhóm tiến trình liên quan, kể cả tiến trình con. Chi tiết file cgroup, các bộ điều khiển khả dụng và cách tính số liệu thay đổi giữa **cgroup v1** và **cgroup v2** cũng như giữa các bản phân phối Linux.

Khi chẩn đoán thiếu tài nguyên, có thể quan sát:

```bash
docker stats --no-stream process-demo
docker inspect --format '{{.State.OOMKilled}}' process-demo
docker inspect --format '{{.HostConfig.Memory}}' process-demo
```

`docker stats` cho một ảnh chụp tức thời về tài nguyên; `OOMKilled=true` là chỉ dấu Docker ghi nhận container bị kill do thiếu bộ nhớ. Không nên kết luận mọi lần thoát với exit code `137` đều là OOM: mã này cũng có thể xuất hiện khi tiến trình nhận `SIGKILL` vì lý do khác.

## 5. PID 1 và vòng đời container

PID 1 trong PID namespace có vai trò đặc biệt. Trong một Linux container điển hình, tiến trình chính do runtime khởi động là PID 1; container thường kết thúc khi tiến trình chính này kết thúc. Điều này giải thích tại sao container chạy một chương trình trả kết quả rồi thoát ngay, dù image và filesystem của nó vẫn hợp lệ.

```mermaid
flowchart LR
    A["docker run"] --> B["Tạo namespace, cgroup, filesystem"]
    B --> C["Khởi động tiến trình chính"]
    C --> D{"Tiến trình chính còn sống?"}
    D -->|Có| E["Container running"]
    E --> D
    D -->|Không| F["Container exited"]
```

Một số hệ quả vận hành:

1. **Tín hiệu dừng:** `docker stop` gửi tín hiệu dừng được cấu hình (mặc định là `SIGTERM`) cho tiến trình chính, chờ thời hạn rồi có thể gửi `SIGKILL`. Ứng dụng cần xử lý tín hiệu để đóng kết nối, flush dữ liệu và thoát gọn.
2. **PID 1 có đặc tính xử lý tín hiệu riêng trên Linux:** những tín hiệu có hành động mặc định là chấm dứt tiến trình có thể không kết thúc PID 1 nếu ứng dụng không cài handler phù hợp. Vì vậy phải kiểm tra cách ứng dụng nhận `SIGTERM`, không chỉ giả định mọi chương trình tự dừng giống lúc chạy trong shell.
3. **Thu gom tiến trình con:** khi tiến trình con kết thúc, tiến trình cha hoặc tiến trình được chỉ định làm reaper cần gọi `wait()` để thu gom trạng thái. Nếu không, có thể tích lũy tiến trình zombie. Một init tối giản phù hợp có thể xử lý việc chuyển tiếp tín hiệu và thu gom tiến trình con.
4. **Nhiều tiến trình trong một container:** ứng dụng có thể tạo worker/child process. Việc PID 1 kết thúc vẫn là sự kiện quyết định vòng đời PID namespace của container; các tiến trình con không duy trì container độc lập sau khi tiến trình init của namespace đã chấm dứt.

Ví dụ Dockerfile tốt cho trường hợp một tiến trình ứng dụng:

```dockerfile
# Dạng exec: ứng dụng trở thành tiến trình chính trực tiếp.
CMD ["python", "app.py"]
```

So với:

```dockerfile
# Dạng shell: có thể tạo thêm /bin/sh -c làm tiến trình trung gian.
CMD python app.py
```

Dạng exec thường rõ ràng hơn về tín hiệu và việc xác định tiến trình chính. Nếu chương trình buộc phải dùng shell script để khởi động, có thể dùng `exec` trong script để thay thế shell bằng chương trình:

```sh
#!/bin/sh
set -e
exec python app.py
```

Với ứng dụng sinh nhiều tiến trình con hoặc xử lý tín hiệu chưa tốt, Docker cung cấp tùy chọn `--init` để chạy một init tối giản làm PID 1, chuyển tiếp tín hiệu và thu gom zombie. Khi dùng `--init`, **PID 1 là tiến trình init**, còn ứng dụng mang PID khác; vì thế phát biểu “ứng dụng luôn là PID 1” sẽ không còn đúng.

```bash
docker run --rm --init alpine:3.20 sleep 5
```

Lệnh chỉ minh họa cách bật init khi chạy container. Việc có cần init hay không phụ thuộc cách ứng dụng khởi tạo, quản lý con và xử lý tín hiệu, không chỉ phụ thuộc số lượng lệnh trong Dockerfile.

## 6. Thực hành: tìm tiến trình container từ bên trong và bên ngoài

### 6.1. Điều kiện thực hành

Chuẩn bị Docker Engine đang hoạt động, CLI kết nối được với daemon và có thể tải image `alpine:3.20`. Những lệnh Docker CLI dưới đây dùng được trong terminal Linux/macOS và trong PowerShell khi Docker Desktop sẵn sàng. Các lệnh đọc `/proc/<pid>` của **host** chỉ áp dụng trực tiếp khi bạn có shell trên chính Linux Docker host; trên Windows/macOS dùng Docker Desktop, hãy nhớ Docker host của Linux container là môi trường Linux bên trong Docker Desktop.

### 6.2. Tạo một container có tiến trình dễ quan sát

```bash
docker run -d --name process-demo \
  --memory 128m --cpus 0.5 --pids-limit 64 \
  alpine:3.20 sleep 600
```

Lệnh trên xuống dòng bằng `\`, dành cho terminal theo cú pháp shell POSIX (Linux/macOS). Với PowerShell, dùng một dòng:

```powershell
docker run -d --name process-demo --memory 128m --cpus 0.5 --pids-limit 64 alpine:3.20 sleep 600
```

`sleep 600` được chọn vì nó giữ tiến trình chính sống đủ lâu để quan sát, không yêu cầu mở cổng hoặc có web server. Trường hợp tên `process-demo` đã được sử dụng, kiểm tra container cũ bằng `docker ps -a --filter name=process-demo` trước khi quyết định đặt tên mới hoặc dọn container thử nghiệm trước đó.

### 6.3. Xem PID từ bên trong container

```bash
docker exec process-demo ps
docker exec process-demo cat /proc/1/comm
docker exec process-demo sh -c 'echo "PID cua shell trong container: $$"; ps'
```

Kết quả mẫu (PID khác có thể xuất hiện):

```text
PID   USER     TIME  COMMAND
  1   root     0:00  sleep 600
 27   root     0:00  ps
```

Tiến trình `sleep` có PID 1 theo góc nhìn của container. `docker exec` yêu cầu Docker Engine khởi chạy **một tiến trình mới bên trong container đang chạy** với các namespace và cấu hình liên quan; đây **không phải** thao tác tạo container mới. Vì vậy `ps` cũng tự xuất hiện trong danh sách trong lúc đang chạy. Trong ví dụ này, `cat /proc/1/comm` thường in ra `sleep`.

### 6.4. Xem PID từ Docker Engine và Linux host

```bash
docker top process-demo
docker inspect --format '{{.State.Pid}}' process-demo
```

`docker top` yêu cầu Docker hiển thị tiến trình của container. Trường `State.Pid` trong kết quả inspect là PID của tiến trình chính **theo góc nhìn của hệ điều hành nơi Docker Engine đang chạy**. Nó thường khác PID 1 nhìn thấy trong container. Trên một Docker host Linux trực tiếp, có thể đối chiếu bằng shell:

```bash
HOST_PID=$(docker inspect --format '{{.State.Pid}}' process-demo)
ps -o pid,ppid,comm -p "$HOST_PID"
```

Ví dụ host có thể trả về `PID=4250`, còn `docker exec process-demo ps` vẫn trả `PID=1` cho tiến trình `sleep`. Hai số PID cùng chỉ tới một tiến trình dưới các namespace khác nhau. Trên Docker Desktop Windows/macOS, PID 4250 (nếu có) thuộc Linux host/VM bên trong Docker Desktop và không thể dùng trực tiếp với lệnh `ps` của Windows/macOS để tìm đúng tiến trình đó.

### 6.5. Xem cùng một PID namespace từ container khác

Docker cho phép chỉ định chia sẻ PID namespace trong một số trường hợp:

```bash
docker run --rm --pid=container:process-demo alpine:3.20 ps
```

Container phụ này có image và vòng đời riêng, nhưng được cấu hình dùng PID namespace của `process-demo`. Bởi vậy lệnh `ps` có thể thấy cả tiến trình `sleep` của container mục tiêu. Chỉ dùng chia sẻ namespace khi có nhu cầu rõ ràng như gỡ lỗi; đây không phải cấu hình cô lập mặc định.

Tùy chọn `--pid=host` còn cho container dùng PID namespace của Docker host. Điều này làm thay đổi phạm vi tiến trình quan sát được và có thể làm tăng rủi ro bảo mật, vì vậy không sử dụng như một cách “sửa nhanh” khi công cụ giám sát không thấy tiến trình. Chia sẻ PID namespace cũng **không tự động** cấp mọi quyền cần để đọc hoặc thao tác trên tiến trình khác: quyền Linux và các cơ chế bảo vệ khác vẫn có hiệu lực.

### 6.6. Dừng và quan sát trạng thái

```bash
docker stop --time 5 process-demo
docker ps -a --filter name=process-demo
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' process-demo
docker rm process-demo
```

Docker gửi tín hiệu dừng và đợi tối đa thời gian đã chỉ định trước khi cưỡng bức kết thúc nếu cần. Sau khi tiến trình chính thoát, container chuyển sang trạng thái đã dừng; lớp ghi của container vẫn còn cho tới khi xóa bằng `docker rm`. `docker rm` không tự xóa image `alpine:3.20`.

## 7. Quan hệ giữa tiến trình, filesystem, mạng và quyền

Một request HTTP tới ứng dụng container thường liên quan đồng thời nhiều tài nguyên của host:

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant H as Docker host / cơ chế publish port
    participant P as Tiến trình web trong container
    participant K as Kernel Linux
    participant FS as Filesystem / volume
    U->>H: Kết nối tới cổng đã publish
    H->>K: Chuyển tới mạng container
    K->>P: Đánh thức tiến trình khi socket sẵn sàng
    P->>K: read(), open(), write()
    K->>FS: Kiểm tra quyền và truy cập dữ liệu
    FS-->>K: Dữ liệu / kết quả I/O
    K-->>P: Trả kết quả syscall
    P-->>U: HTTP response qua kết nối mạng
```

Sơ đồ là luồng khái niệm: ứng dụng gọi **system call** tới kernel để thực hiện I/O, cấp phát bộ nhớ, tạo tiến trình hoặc dùng socket. Kernel áp dụng cả namespace, chính sách quyền và cgroups trước khi xử lý các tài nguyên thật. Có thể cấu hình runtime và network driver khác nhau nên đường đi gói mạng chi tiết không hoàn toàn giống nhau trong mọi môi trường.

Ví dụ một tiến trình chạy `open('/data/result.json')` không có nghĩa `/data` là thư mục vật lý độc lập:

- Nếu `/data` nằm trong **lớp ghi container**, dữ liệu phụ thuộc vòng đời lớp ghi đó, thường mất khi container bị xóa.
- Nếu `/data` là **volume**, việc đọc/ghi đi tới tài nguyên volume do Docker quản lý; dữ liệu có thể tồn tại sau khi xóa container.
- Nếu `/data` là **bind mount**, tiến trình container truy cập vị trí tệp của Docker host được mount vào đó, trong phạm vi quyền và tùy chọn mount đã cấu hình. Trên Docker Desktop, đường dẫn host có thể đi qua cơ chế chia sẻ tệp giữa máy cá nhân và Linux VM.

Việc gắn mount có thể làm lộ dữ liệu hoặc cho phép thay đổi tệp trên host nếu cấp quyền quá rộng. Vì vậy cần cấp đúng đường dẫn, quyền chỉ đọc nếu phù hợp, và chạy ứng dụng bằng UID/GID ít đặc quyền.

Một nhầm lẫn khác là cho rằng `USER root` trong image đồng nghĩa với quyền quản trị toàn bộ host. Thực tế, quyền của tiến trình còn chịu ảnh hưởng bởi user namespace, capabilities, seccomp, chính sách bảo mật và filesystem. Tuy nhiên, với Docker Linux chạy ở chế độ rootful **không bật user namespace remapping**, UID 0 trong container thường ánh xạ tới UID 0 trên host. Các cơ chế cách ly khác có thể hạn chế nhiều thao tác, nhưng không nên xem việc chạy root bên trong container là an toàn mặc định. Chạy non-root, giảm capabilities, hạn chế mount và sử dụng user namespace/rootless khi phù hợp sẽ giảm hậu quả nếu ứng dụng bị khai thác.

## 8. So sánh container với máy ảo về mặt tiến trình

| Tiêu chí | Linux container | Máy ảo thông thường |
|---|---|---|
| Kernel xử lý system call của ứng dụng | Kernel Linux của Docker host. | Kernel riêng của hệ điều hành khách trong máy ảo. |
| Góc nhìn tiến trình | Namespace tạo bảng PID và tài nguyên được nhìn thấy riêng. | Hệ điều hành khách có bộ quản lý tiến trình riêng trên kernel khách. |
| Giới hạn CPU/RAM | Thường dùng cgroups trên host và giới hạn runtime của Docker. | Hypervisor/VM quản lý tài nguyên cấp cho máy ảo, sau đó kernel khách phân bổ tiếp. |
| Filesystem | Image layers, writable layer, volume và mount được host quản lý. | Thường có filesystem của hệ điều hành khách trên đĩa ảo. |
| Mức độ tách kernel | Các container Linux chia sẻ kernel host. | Máy ảo có ranh giới ảo hóa giữa kernel khách và host. |

Docker Desktop trên Windows/macOS sử dụng môi trường Linux để chạy Linux container, tức là có thêm lớp ảo hóa phía dưới. Nhìn từ **bên trong Linux VM**, tiến trình container vẫn là tiến trình Linux dùng chung kernel Linux của VM. Đó là lý do `docker inspect .State.Pid` không phải PID native mà bạn dùng với Task Manager trên Windows hoặc Activity Monitor trên macOS.

## 9. Tình huống chẩn đoán trong vận hành

| Dấu hiệu | Liên hệ với hệ điều hành host | Cách tiếp cận |
|---|---|---|
| `docker ps` báo container đã thoát | Tiến trình chính kết thúc, lỗi hoặc bị kill. | `docker ps -a`, `docker logs`, `docker inspect` các trường `State.ExitCode`, `State.Error`, `State.OOMKilled`. |
| Container đang `running` nhưng không phục vụ HTTP | Tiến trình chính còn sống nhưng ứng dụng có thể chưa bind đúng socket, bị treo hoặc không sẵn sàng. | Kiểm tra log, healthcheck, cổng nội bộ, mapping `-p`, kết nối và timeout; đừng đồng nhất `running` với `ready`. |
| `ps` trong container không thấy một process của host | PID namespace giới hạn góc nhìn. | So sánh `docker exec ... ps`, `docker top` và `State.Pid`; chỉ chia sẻ namespace khi thật sự cần. |
| Ứng dụng tạo nhiều tiến trình, xuất hiện zombie | Tiến trình cha/PID 1 không thu gom tiến trình con đúng cách. | Xem cây tiến trình, cơ chế `wait()` và cân nhắc `--init` hoặc sửa ứng dụng. |
| Container bị kill khi tăng tải | Kernel thực thi giới hạn bộ nhớ hoặc tác động từ điều kiện OOM khác. | Xem `docker stats`, cgroup limits, `OOMKilled` và log ứng dụng; đối chiếu với metrics của host. |
| Tệp trong container có quyền lạ | UID/GID, user namespace hoặc bind mount ánh xạ quyền khác với mong đợi. | Kiểm tra `id` trong container, ownership/mode, cấu hình mount và mapping UID/GID. |
| Đã thấy PID qua Docker nhưng không thấy trên Windows/macOS | Linux container chạy trong môi trường Linux của Docker Desktop. | Xác định đúng Docker host và phân biệt PID của Linux VM với PID native của máy cá nhân. |
| Container chạy bình thường nhưng bị chậm | CPU quota, I/O, bộ nhớ, cạnh tranh tài nguyên trên Docker host hoặc tầng VM. | Quan sát cả `docker stats`, log/metrics ứng dụng và mức tải Docker host; kiểm tra giới hạn cgroup trước khi tối ưu mã. |

Để kiểm tra trực tiếp các mount, namespace hoặc cgroup dưới `/proc`/`/sys/fs/cgroup`, cần hiểu bản Linux và loại cgroup đang dùng. Các đường dẫn và cách hiển thị không phải lúc nào cũng giống nhau giữa các máy. Quan sát qua `docker inspect`, `docker top` và `docker stats` là điểm bắt đầu thường ổn định hơn cho người vận hành ứng dụng.

## 10. Bài tập tự kiểm tra

1. Một chương trình có PID 1 trong container và PID 4250 trên Linux Docker host. Đây là một hay hai tiến trình? Cơ chế kernel nào giải thích hai số PID?
2. Vì sao ứng dụng bên trong container vẫn chịu ảnh hưởng khi Docker host hết RAM, dù container có filesystem và hostname riêng?
3. Nếu `docker run -d` trả về container ID rồi container biến mất khỏi `docker ps`, hành vi nào của tiến trình chính có thể giải thích hiện tượng?
4. `--memory 256m`, `--pids-limit 64` và PID namespace làm những việc khác nhau thế nào?
5. Khi nào nên dùng `--init`? Điều gì sẽ thay đổi về việc xác định PID 1?
6. Vì sao `docker inspect --format '{{.State.Pid}}'` trên Docker Desktop không cho PID để tra trực tiếp trong Windows Task Manager?
7. Bind mount một thư mục host vào container có tác động gì đến phạm vi dữ liệu ứng dụng có thể truy cập? Nên áp dụng những biện pháp quyền nào?
8. Tại sao việc bật `--pid=host` chỉ để cho `ps` nhìn thấy nhiều tiến trình hơn có thể làm giảm mức cô lập?

### Gợi ý đối chiếu

- Câu 1: **Một tiến trình**, được đặt số PID theo hai PID namespace.
- Câu 2 và 4: **cgroups và tài nguyên vật lý host** vẫn do kernel chung quản lý; namespace tách góc nhìn, không tạo RAM hoặc CPU riêng.
- Câu 3 và 5: **vòng đời tiến trình chính/PID 1** điều khiển việc container tiếp tục chạy; `--init` thêm tiến trình init đứng đầu namespace.
- Câu 6: Docker Desktop chạy Linux container bằng **kernel Linux bên trong môi trường ảo hóa**.
- Câu 7 và 8: Mount và chia sẻ PID namespace có thể mở rộng phạm vi tài nguyên nhìn thấy hoặc truy cập; cần áp dụng **quyền tối thiểu** theo nhu cầu thực tế.

Hiểu được mối quan hệ này giúp người học đọc đúng số PID, giải thích hiện tượng container dừng, phân biệt lỗi ứng dụng với giới hạn kernel, và đưa ra quyết định phù hợp khi vận hành Docker Engine, cấu hình tài nguyên, quản lý dữ liệu và bảo vệ môi trường chạy.
