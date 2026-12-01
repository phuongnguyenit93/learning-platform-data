# Xử lý PID 1, tiến trình con và hiện tượng zombie

Trong chương **Chạy container và quản lý vòng đời tiến trình**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một container thường gắn với một tiến trình chính. Cách tiến trình đó xử lý tín hiệu, tạo tiến trình con và thu hồi tiến trình đã kết thúc ảnh hưởng trực tiếp đến khả năng dừng container, tính ổn định và mức sử dụng tài nguyên.

Trong PID namespace, tiến trình đầu tiên được tạo có PID 1 và giữ vai trò init của namespace. Tiến trình này có trách nhiệm quan trọng khi các tiến trình con kết thúc hoặc trở thành tiến trình mồ côi. Nếu PID 1 không thu hồi tiến trình con đã thoát, các zombie có thể tích tụ. Nếu PID 1 không xử lý tín hiệu dừng đúng cách, container có thể không kết thúc gọn gàng khi engine yêu cầu dừng.

## 1. PID namespace và tiến trình PID 1 trong container

Linux dùng PID (process identifier) để nhận diện tiến trình trong một không gian tên tiến trình. Khi container runtime tạo PID namespace mới, các tiến trình bên trong nhìn thấy một cây tiến trình riêng. Tiến trình đầu tiên được khởi chạy trong namespace đó nhận PID 1, dù cùng tiến trình ấy có thể có PID khác khi nhìn từ PID namespace của máy chủ.

Ví dụ, một tiến trình web server có thể là PID 1 bên trong container, trong khi trên host nó có PID 24871:

```text
PID namespace của host                 PID namespace của container
-----------------------                ---------------------------
systemd (PID 1)                        init namespace
  `- containerd-shim                   nginx (PID 1 trong container)
       `- nginx (PID 24871)            worker (PID 7)
```

PID 1 trong container không phải PID 1 của host. Nó là init của PID namespace tương ứng. Runtime và kernel duy trì ánh xạ PID giữa các namespace, vì vậy cùng một tiến trình có thể có PID khác nhau tùy góc nhìn.

PID 1 có hai trách nhiệm thường bị bỏ qua:

- **Quản lý vòng đời tiến trình con:** thu hồi trạng thái của các tiến trình con đã kết thúc bằng `wait()`, `waitpid()` hoặc API tương đương.
- **Xử lý tín hiệu dừng:** nhận tín hiệu do runtime gửi, thực hiện shutdown có trật tự và kết thúc tiến trình chính.

Một ứng dụng đơn giản có thể chạy trực tiếp làm PID 1 nếu nó xử lý tín hiệu đúng cách và không tạo tiến trình con cần thu hồi. Với ứng dụng có worker, subprocess hoặc script khởi chạy nhiều chương trình, cần thiết kế việc chuyển tiếp tín hiệu và thu hồi tiến trình con rõ ràng.

## 2. Vòng đời tiến trình cha và tiến trình con

Một tiến trình có thể tạo tiến trình con bằng `fork()` hoặc cơ chế tương đương. Tiến trình con chạy chương trình hiện tại hoặc thay thế chương trình bằng `execve()` và có thể kết thúc bằng cách gọi `exit()` hoặc trả về từ hàm `main()`.

Khi tiến trình con kết thúc, kernel lưu trạng thái kết thúc và một số thông tin cần thiết để tiến trình cha có thể đọc kết quả. Tiến trình cha phải gọi `wait()`, `waitpid()` hoặc `waitid()` để nhận trạng thái đó. Khi thao tác này hoàn tất, kernel giải phóng entry tiến trình còn lại.

```mermaid
sequenceDiagram
    participant P as Tiến trình cha
    participant K as Linux kernel
    participant C as Tiến trình con
    P->>K: fork()
    K-->>P: PID của tiến trình con
    K-->>C: Tạo tiến trình con
    C->>K: exit(status)
    K-->>K: Lưu exit status, chuyển con sang zombie
    P->>K: waitpid(child_pid, ...)
    K-->>P: Trả exit status
    K-->>K: Thu hồi entry zombie
```

Nếu cha gọi `wait()` trước khi con kết thúc, cha có thể bị chặn cho đến khi có con kết thúc. Nếu cha dùng `waitpid()` với `WNOHANG`, lời gọi có thể trả về ngay khi chưa có con nào sẵn sàng được thu hồi. Một tiến trình cha quản lý nhiều con cần tiếp tục kiểm tra và thu hồi mọi tiến trình con đã kết thúc.

### Ví dụ đơn giản với `fork()` và `waitpid()`

Đoạn C sau minh họa tiến trình cha tạo một con, chờ con kết thúc rồi đọc exit status:

```c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t child = fork();

    if (child < 0) {
        perror("fork");
        return EXIT_FAILURE;
    }

    if (child == 0) {
        puts("child: doing work");
        _exit(7);
    }

    int status = 0;
    if (waitpid(child, &status, 0) < 0) {
        perror("waitpid");
        return EXIT_FAILURE;
    }

    if (WIFEXITED(status)) {
        printf("child exit code: %d\n", WEXITSTATUS(status));
    }

    return EXIT_SUCCESS;
}
```

Tiến trình cha gọi `waitpid()` nên trạng thái của tiến trình con được thu hồi. Trong chương trình thực tế, cần xử lý cả trường hợp con bị kết thúc bởi signal bằng `WIFSIGNALED()` và `WTERMSIG()`.

## 3. Zombie là gì?

**Zombie** là một tiến trình đã kết thúc nhưng vẫn còn entry trong bảng tiến trình vì tiến trình cha chưa thu hồi trạng thái kết thúc của nó. Trong Linux, trạng thái này thường hiển thị là `Z` hoặc tên `<defunct>` trong công cụ liệt kê tiến trình.

Một zombie không còn thực thi mã, không được lập lịch CPU và không giữ toàn bộ vùng nhớ làm việc như một tiến trình đang chạy. Tuy vậy, kernel vẫn phải giữ một entry nhỏ chứa PID và thông tin kết thúc để cha có thể gọi `wait()`. Nếu có quá nhiều zombie, chúng chiếm PID và entry trong bảng tiến trình, làm giảm khả năng tạo tiến trình mới.

Ví dụ:

```text
PID   PPID  STAT  COMMAND
1     0     S     app-init
24    1     Z     [worker] <defunct>
25    1     Z     [worker] <defunct>
26    1     Z     [worker] <defunct>
```

Trong ví dụ, các worker đã kết thúc nhưng PID 1 chưa gọi `wait()` để thu hồi trạng thái của chúng. Zombie không thể được làm sống lại và cũng không thể bị kết thúc thêm bằng `kill -9`, vì nó đã thoát. Cần xử lý tiến trình cha chịu trách nhiệm thu hồi.

### Zombie khác tiến trình đang chạy bị treo

Một tiến trình đang chạy nhưng bị kẹt I/O hoặc chờ tài nguyên vẫn có trạng thái riêng, chẳng hạn `D` (uninterruptible sleep) hoặc `S` (interruptible sleep). Zombie có trạng thái `Z`: mã tiến trình đã kết thúc, chỉ còn thông tin chờ cha thu hồi.

| Trạng thái | Ý nghĩa khái quát | Cách điều tra |
| --- | --- | --- |
| `R` | Đang chạy hoặc sẵn sàng chạy | Kiểm tra CPU và hành vi ứng dụng |
| `S` | Đang ngủ, có thể được đánh thức | Kiểm tra event, socket hoặc timer đang chờ |
| `D` | Đang chờ không thể ngắt trong một số thao tác kernel | Điều tra I/O hoặc thiết bị liên quan |
| `T` | Bị dừng hoặc trace | Kiểm tra signal và debugger |
| `Z` | Đã kết thúc, chờ được thu hồi | Kiểm tra PPID và logic `wait()` của cha |

## 4. Tiến trình mồ côi và vai trò thu nhận của PID 1

**Orphan process** (tiến trình mồ côi) là tiến trình còn chạy sau khi tiến trình cha của nó kết thúc. Kernel cần gán lại quan hệ cha-con để tiến trình mồ côi vẫn có một tiến trình có thể thu hồi trạng thái khi nó kết thúc.

Trong Linux, tiến trình mồ côi thường được chuyển cho init của PID namespace đang quản lý nó. Nếu có một tiến trình được đăng ký làm child subreaper ở vị trí phù hợp trong cây tiến trình, tiến trình đó có thể nhận các tiến trình mồ côi trước khi chúng được chuyển tới init của namespace. Cơ chế này được cung cấp qua `prctl(PR_SET_CHILD_SUBREAPER, ...)`.

```mermaid
flowchart TD
    A[PID 1 / namespace init] --> B[Parent process]
    B --> C[Child process]
    B --> D[Child process khác]
    B -->|Cha kết thúc| E[Orphan process]
    E -->|Được reparent| A
    E -->|Sau khi kết thúc| F[Zombie chờ PID 1 wait]
    A -->|wait / waitpid| G[Thu hồi trạng thái]
```

PID 1 của PID namespace cần có khả năng thu hồi các tiến trình con mồ côi được chuyển tới nó. Nếu PID 1 chỉ khởi chạy ứng dụng rồi bỏ qua các tiến trình con mà ứng dụng tạo ra, zombie có thể tích tụ sau nhiều lần worker kết thúc.

### Orphan không đồng nghĩa với zombie

Orphan là tiến trình vẫn đang chạy nhưng cha ban đầu đã kết thúc. Zombie là tiến trình đã kết thúc nhưng chưa được cha thu hồi. Một tiến trình có thể là orphan trước, sau đó kết thúc và trở thành zombie dưới tiến trình cha mới cho đến khi tiến trình cha mới gọi `wait()`.

| Khái niệm | Tiến trình còn chạy? | Cha hiện tại | Cần xử lý |
| --- | --- | --- | --- |
| Orphan | Có | Được kernel gán lại cho subreaper hoặc init phù hợp | Tiến trình cha mới theo dõi và thu hồi khi con kết thúc |
| Zombie | Không | Vẫn có một tiến trình cha cần nhận exit status | Cha gọi `wait()` hoặc API tương đương |

## 5. Vì sao PID 1 trong container cần xử lý tín hiệu đặc biệt?

Linux áp dụng một số quy tắc đặc biệt cho tiến trình PID 1 của PID namespace. PID 1 là init của namespace và có trách nhiệm giữ namespace hoạt động. Với các signal có hành động mặc định là kết thúc tiến trình, kernel không xử lý PID 1 giống một tiến trình thông thường trong mọi trường hợp; các signal đó thường cần được PID 1 cài handler phù hợp. Các signal như `SIGKILL` và `SIGSTOP` vẫn có những quy tắc riêng, bao gồm khả năng được gửi từ PID namespace cha theo quyền thích hợp.

Điều này tạo ra một lỗi phổ biến: ứng dụng chạy trực tiếp làm PID 1 nhưng không cài handler cho `SIGTERM`. Khi container engine yêu cầu dừng container, tiến trình có thể không kết thúc theo cách người vận hành mong đợi. Sau thời gian chờ, engine có thể gửi `SIGKILL`, khiến ứng dụng không có cơ hội hoàn tất ghi dữ liệu hoặc đóng kết nối.

Một PID 1 phù hợp cần:

- Cài đặt handler cho tín hiệu dừng mà ứng dụng cần xử lý, thường là `SIGTERM` và có thể cả `SIGINT`.
- Thông báo hoặc chuyển tiếp tín hiệu tới các tiến trình con cần dừng.
- Ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy theo chính sách ứng dụng.
- Gọi `wait()`/`waitpid()` để thu hồi tiến trình con đã kết thúc.
- Kết thúc với exit code phù hợp sau khi hoàn tất shutdown.

## 6. Docker dừng container như thế nào?

Trong Docker, tiến trình chính của container là tiến trình được khởi chạy từ cấu hình image và lệnh chạy. `docker stop` yêu cầu engine dừng container bằng cách gửi stop signal tới tiến trình chính. Mặc định signal thường là `SIGTERM`; có thể cấu hình signal khác bằng `STOPSIGNAL` trong Dockerfile hoặc tùy chọn tương ứng khi chạy container. Nếu tiến trình không kết thúc trong khoảng thời gian chờ, engine gửi `SIGKILL`.

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant D as Docker Engine
    participant P as PID 1 trong container
    participant C as Tiến trình con
    U->>D: docker stop app
    D->>P: SIGTERM (stop signal)
    P->>C: Yêu cầu dừng worker
    C-->>P: Kết thúc
    P->>P: wait()/waitpid() thu hồi worker
    P-->>D: PID 1 kết thúc
    D-->>U: Container stopped
    Note over D,P: Nếu hết thời gian chờ, Docker gửi SIGKILL
```

Nếu PID 1 không nhận hoặc không chuyển tiếp tín hiệu, tiến trình con có thể tiếp tục chạy cho đến khi engine buộc kết thúc container. Việc này làm mất cơ hội shutdown có trật tự. Ứng dụng nên xử lý signal đúng cách và dừng worker trước khi tiến trình chính thoát.

## 7. Lỗi phổ biến: shell trở thành PID 1 thay cho ứng dụng

Dockerfile có thể dùng shell form hoặc exec form cho `CMD` và `ENTRYPOINT`. Hai cách này tạo cây tiến trình khác nhau.

### Shell form

```dockerfile
CMD my-server --port 8080
```

Shell form thường được thực thi qua `/bin/sh -c`. Shell có thể trở thành PID 1 và khởi chạy `my-server` như tiến trình con. Nếu shell không chuyển tiếp signal hoặc không chờ tiến trình con đúng cách, `docker stop` có thể không dừng ứng dụng như mong đợi.

### Exec form

```dockerfile
CMD ["my-server", "--port", "8080"]
```

Exec form yêu cầu runtime chạy trực tiếp chương trình được chỉ định, không thêm shell trung gian. Khi đó, ứng dụng thường trở thành PID 1 và nhận stop signal trực tiếp. Ứng dụng vẫn cần cài handler và thu hồi tiến trình con nếu nó tạo worker hoặc subprocess.

### Script entrypoint cần dùng `exec`

Nếu cần script để chuẩn bị cấu hình trước khi chạy ứng dụng, hãy thay shell bằng tiến trình ứng dụng bằng lệnh `exec`:

```sh
#!/bin/sh
set -eu

echo "Preparing application configuration..."

# Thực hiện bước chuẩn bị cần thiết tại đây.

exec "$@"
```

Dockerfile:

```dockerfile
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["my-server", "--port", "8080"]
```

Lệnh `exec "$@"` thay thế shell bằng ứng dụng, nên ứng dụng nhận signal trực tiếp với vai trò PID 1. Nếu script khởi chạy nhiều tiến trình nền, script phải chủ động quản lý PID, chuyển tiếp signal và chờ từng tiến trình; chỉ dùng `exec` cho tiến trình cuối cùng không tự giải quyết mọi trường hợp đa tiến trình.

## 8. Dùng init nhỏ với Docker `--init`

Nếu ứng dụng tạo nhiều tiến trình con hoặc không được thiết kế để làm PID 1, có thể dùng một init nhỏ. Init này trở thành PID 1, chạy ứng dụng như tiến trình con, chuyển tiếp signal và thu hồi tiến trình con đã kết thúc.

Docker hỗ trợ tùy chọn `--init`:

```bash
docker run -d \
  --name worker-app \
  --init \
  my-worker-image:1.0
```

Với Docker Compose:

```yaml
services:
  worker:
    image: my-worker-image:1.0
    init: true
```

Docker sử dụng một init nhỏ (thường là `docker-init`, dựa trên Tini) làm PID 1. Ứng dụng được chạy bên dưới init. Init chuyển tiếp các signal phù hợp và thu hồi tiến trình con mồ côi để tránh zombie tích tụ.

### Khi nào nên dùng `--init`?

- Ứng dụng hoặc runtime tạo tiến trình con và không tự thu hồi tất cả tiến trình con đã kết thúc.
- Container chạy script hoặc chương trình cần quản lý worker subprocess.
- Cần một lớp init nhỏ để chuyển tiếp signal và xử lý tiến trình mồ côi.

Nếu ứng dụng là một tiến trình đơn, tự xử lý signal và không tạo tiến trình con, có thể không cần init bổ sung. Tránh thêm một lớp quản lý mà không hiểu tác động của nó; hãy xác định ứng dụng có tạo child process hay không và kiểm tra hành vi dừng thực tế.

### Init nhỏ không thay thế supervisor cho mọi workload

Init như Tini tập trung vào vai trò PID 1, signal forwarding và child reaping. Nó không tự giám sát, khởi động lại hay quản lý cấu hình phức tạp cho nhiều dịch vụ như một process supervisor đầy đủ. Nếu một container thực sự cần chạy nhiều daemon độc lập, cần lựa chọn supervisor phù hợp hoặc xem xét tách dịch vụ thành các container riêng.

## 9. Tự thu hồi tiến trình con trong ứng dụng

Ứng dụng đóng vai trò PID 1 có thể tự quản lý tiến trình con. Khi nhận `SIGCHLD`, tiến trình cha cần kiểm tra những child đã kết thúc và gọi `waitpid()` cho đến khi không còn child nào có trạng thái chờ thu hồi.

Ví dụ C rút gọn về logic thu hồi không chặn:

```c
#include <errno.h>
#include <sys/types.h>
#include <sys/wait.h>

static void reap_children(void) {
    int saved_errno = errno;
    while (waitpid(-1, 0, WNOHANG) > 0) {
        /* Thu hồi mọi child đã kết thúc. */
    }
    errno = saved_errno;
}
```

Trong chương trình hoàn chỉnh, cần đăng ký xử lý `SIGCHLD` bằng `sigaction()` hoặc tổ chức vòng lặp event phù hợp. Nếu gọi `waitpid()` trong signal handler, cần giữ handler tối giản, dùng các thao tác async-signal-safe và lưu/khôi phục `errno`. Một lựa chọn khác là xử lý signal qua `signalfd` hoặc vòng lặp quản lý tiến trình phù hợp với kiến trúc ứng dụng.

Lời gọi `waitpid(-1, ..., WNOHANG)` kiểm tra mọi tiến trình con có trạng thái chờ. Vòng lặp cần chạy đến khi không còn child nào sẵn sàng được thu hồi, vì nhiều tiến trình con có thể kết thúc gần như đồng thời và signal `SIGCHLD` có thể được gộp.

## 10. Cách quan sát PID 1, orphan và zombie

### Xem cây tiến trình trên host

```bash
ps -eo pid,ppid,stat,comm,args --forest
```

Các cột cần chú ý:

- `PID`: PID theo góc nhìn của hệ thống đang chạy lệnh.
- `PPID`: PID của tiến trình cha.
- `STAT`: trạng thái tiến trình; `Z` cho biết zombie.
- `COMMAND` hoặc `ARGS`: tên và đối số tiến trình.

### Xem tiến trình trong container

```bash
docker top worker-app
docker exec worker-app ps -o pid,ppid,stat,comm
```

Lệnh `docker top` hiển thị tiến trình theo góc nhìn host của daemon. Lệnh `ps` chạy bên trong container hiển thị PID theo PID namespace của container; image tối giản có thể không cài `ps`, khi đó cần công cụ chẩn đoán phù hợp hoặc xem `/proc`.

### Kiểm tra trạng thái một PID

```bash
cat /proc/<pid>/status
```

Trường `State` cho biết trạng thái hiện tại. Nếu là zombie, có thể thấy `Z (zombie)`. `PPid` cho biết tiến trình cha cần điều tra. Đối chiếu PID trong đúng namespace; PID hiển thị từ host và trong container có thể khác nhau.

### Nhận biết zombie bằng `ps`

```bash
ps -eo pid,ppid,stat,etime,cmd | awk '$3 ~ /^Z/ { print }'
```

Nếu lệnh không in dòng nào, tại thời điểm kiểm tra không có zombie được liệt kê trong phạm vi PID namespace mà lệnh nhìn thấy. Một kết quả rỗng không chứng minh ứng dụng không bao giờ tạo zombie; cần quan sát trong lúc tải hoặc khi worker kết thúc.

## 11. Chẩn đoán và xử lý zombie tích tụ

Khi thấy zombie, đừng cố gửi `SIGKILL` trực tiếp cho zombie. Tiến trình đã kết thúc nên signal không thể làm nó thoát thêm lần nữa. Hãy tìm tiến trình cha và xác định vì sao nó không thu hồi child.

Quy trình điều tra:

1. Liệt kê zombie và ghi lại PID, PPID, command.
2. Xác định tiến trình cha của từng zombie.
3. Kiểm tra log và logic tạo subprocess của tiến trình cha.
4. Xác nhận cha có gọi `wait()`, `waitpid()` hoặc thư viện quản lý subprocess tương đương hay không.
5. Kiểm tra tiến trình PID 1 có phải shell wrapper hoặc chương trình init tự viết không.
6. Sửa ứng dụng để thu hồi child, hoặc thêm init nhỏ phù hợp.
7. Khởi động lại container theo quy trình triển khai và xác minh zombie không tiếp tục tăng.

Nếu zombie là con trực tiếp của PID 1 và PID 1 không thu hồi nó, có thể cần sửa PID 1 hoặc thay bằng init nhỏ. Nếu zombie có một parent khác còn sống, cần sửa parent đó. Khi parent kết thúc, zombie được reparent theo quy tắc của namespace; init hoặc subreaper mới phải thu hồi trạng thái.

Zombie tồn tại lâu không nhất thiết làm CPU tăng cao, nhưng số lượng lớn có thể tiêu thụ PID và làm các thao tác tạo tiến trình mới thất bại. Giới hạn `pids.max` trong cgroups có thể khiến vấn đề tạo tiến trình trở nên rõ hơn, dù cgroups không tự thu hồi zombie.

## 12. Ví dụ thực hành: so sánh container có và không có init

Giả sử image `my-worker-image:1.0` chạy một tiến trình cha có khả năng tạo subprocess. Có thể chạy thử hai cấu hình trong môi trường lab:

**Không bật init bổ sung:**

```bash
docker run -d --name worker-no-init my-worker-image:1.0
docker top worker-no-init
docker stop worker-no-init
```

**Bật init bổ sung:**

```bash
docker run -d --name worker-with-init --init my-worker-image:1.0
docker top worker-with-init
docker stop worker-with-init
```

Quan sát cây tiến trình và log ứng dụng khi worker kết thúc. Với `--init`, tiến trình init nhỏ xuất hiện làm PID 1 trong container, còn ứng dụng trở thành tiến trình con. Kiểm tra ứng dụng có nhận được tín hiệu dừng, worker có kết thúc và zombie có được thu hồi hay không.

Để đánh giá shutdown, hãy cho ứng dụng xử lý một tác vụ có thời gian hoàn tất xác định, sau đó gọi `docker stop`. Ghi nhận thời gian dừng, log đóng kết nối và exit code. Không chỉ dựa vào trạng thái container `Exited`; cần xác nhận ứng dụng đã hoàn tất các bước shutdown cần thiết.

Sau bài thực hành, dọn container:

```bash
docker rm -f worker-no-init worker-with-init
```

## 13. Những ngộ nhận thường gặp

**“PID 1 trong container là PID 1 của máy chủ.”** PID 1 của container là init trong PID namespace riêng. Cùng tiến trình đó có thể có PID khác khi nhìn từ host.

**“Orphan và zombie là cùng một trạng thái.”** Orphan vẫn đang chạy nhưng cha ban đầu đã kết thúc. Zombie đã kết thúc và đang chờ cha thu hồi trạng thái.

**“Có thể xóa zombie bằng `kill -9`.”** Zombie đã thoát nên không thể bị kết thúc thêm. Phải xử lý tiến trình cha để nó gọi `wait()` hoặc để zombie được reparent tới init/subreaper có khả năng thu hồi.

**“Kernel tự động dọn mọi zombie ngay lập tức.”** Kernel giữ exit status cho tới khi parent gọi wait. Init của namespace có trách nhiệm thu hồi tiến trình mồ côi được chuyển tới nó.

**“Ứng dụng chạy làm PID 1 luôn nhận và xử lý SIGTERM như tiến trình bình thường.”** PID 1 có một số quy tắc signal đặc biệt. Ứng dụng cần cài handler phù hợp và thực hiện shutdown có trật tự.

**“Dùng exec form là đã giải quyết mọi vấn đề PID 1.”** Exec form loại bỏ shell trung gian, giúp ứng dụng nhận signal trực tiếp. Ứng dụng vẫn phải xử lý signal và thu hồi tiến trình con nếu có.

**“Bật `--init` nghĩa là có supervisor đầy đủ.”** Init nhỏ tập trung chuyển tiếp signal và thu hồi tiến trình con. Nó không thay thế công cụ giám sát nhiều dịch vụ hoặc logic quản lý ứng dụng.

## Kết luận

PID 1 trong PID namespace là init của container và có vai trò quan trọng trong việc xử lý tín hiệu, nhận tiến trình mồ côi và thu hồi tiến trình con đã kết thúc. Zombie xuất hiện khi một tiến trình con đã thoát nhưng trạng thái của nó chưa được parent thu hồi bằng `wait()` hoặc API tương đương. Orphan là tiến trình còn chạy sau khi cha ban đầu kết thúc và sẽ được reparent tới subreaper hoặc init phù hợp.

Để container dừng ổn định, hãy chạy ứng dụng bằng exec form hoặc dùng entrypoint script có `exec`, cài handler cho stop signal, chuyển tiếp tín hiệu tới worker và thu hồi mọi tiến trình con. Khi ứng dụng không thể tự đảm nhận vai trò PID 1, Docker `--init` hoặc Compose `init: true` cung cấp một init nhỏ để xử lý signal và zombie. Quan sát PID, PPID và trạng thái `Z` giúp xác định đúng tiến trình cha cần sửa và tránh để zombie tích tụ trong môi trường chạy lâu dài.
