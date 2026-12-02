# Sử dụng tiến trình init nhỏ với `--init`

Một container đang chạy bình thường có thể dừng rất chậm khi triển khai phiên bản mới, không kịp đóng kết nối khi nhận `SIGTERM`, hoặc tích lũy nhiều tiến trình `defunct` (zombie). Những hiện tượng này liên quan đến cách tiến trình chính và các tiến trình con hoạt động trong Linux container. Docker cung cấp tùy chọn **`docker run --init`** để đặt một tiến trình init nhỏ trước ứng dụng, giúp **chuyển tiếp tín hiệu** và **thu hồi tiến trình con mồ côi đã kết thúc**.

Bài học thuộc chương **Tiến trình và tín hiệu** của mô-đun Docker. Mục tiêu là hiểu vì sao PID 1 đặc biệt, lúc nào `--init` hữu ích, cách sử dụng với Docker Engine và Compose, cùng cách kiểm chứng khả năng dừng an toàn. Các ví dụ sử dụng **Linux container**; một số hành vi về signal, `/proc` và `fork()` không áp dụng nguyên xi cho Windows container.

## 1. Vì sao PID 1 trong container quan trọng?

Trong mô hình Linux container thông thường, tiến trình bên trong có không gian định danh PID (*PID namespace*). Tiến trình đầu tiên của không gian này thường được nhìn thấy là **PID 1**. Docker gắn vòng đời của container với tiến trình chính được khởi tạo từ `ENTRYPOINT` và/hoặc `CMD`.

Ví dụ:

```bash
docker run --rm alpine:3.21 sh -c 'echo "PID=$$"; ps'
```

Nếu không có init được chèn vào và tiến trình shell được chạy trực tiếp làm tiến trình chính, shell thường nhìn thấy chính nó là PID 1. Trong một cấu hình khác, PID 1 có thể là Python, Java, Node.js, Nginx hoặc một wrapper shell. **Không nên mặc định PID 1 là ứng dụng thật** khi chưa quan sát tiến trình.

PID 1 có hai trách nhiệm cần hiểu khi vận hành:

1. **Ứng xử với signal:** Linux dành một số quy tắc đặc biệt cho tiến trình init của PID namespace. Một ứng dụng vốn dựa vào *default signal action* có thể không kết thúc theo cách người vận hành mong đợi khi chính nó là PID 1. Cách xử lý phụ thuộc ứng dụng và các signal handler đã cài.
2. **Thu hồi tiến trình con kết thúc:** khi một tiến trình con thoát, parent thường cần gọi họ hàm `wait()`/`waitpid()` để nhận trạng thái kết thúc. Nếu không, bản ghi tiến trình có thể còn lại ở trạng thái **zombie**.

Container được thiết kế để cô lập tiến trình; nó **không tự động cung cấp đầy đủ hành vi của một init system** chỉ vì ứng dụng chạy trong Docker.

### Phân biệt tiến trình con, orphan và zombie

| Khái niệm | Trạng thái | Điều xảy ra | Vai trò của init |
| --- | --- | --- | --- |
| **Child process** | Tiến trình con đang sống hoặc vừa kết thúc | Parent tạo child và có thể quản lý/wait child | Init không thay parent quản lý mọi child còn thuộc parent |
| **Orphan** | Tiến trình còn sống nhưng parent đã thoát | Hệ điều hành gán lại parent cho init hoặc subreaper phù hợp | Init có thể tiếp nhận child được nhận nuôi |
| **Zombie** | Tiến trình đã kết thúc nhưng chưa được parent `wait` | Bản ghi PID/exit status chưa được thu hồi | Init thu hồi các child đã được nhận nuôi khi chúng kết thúc |

**Zombie không phải tiến trình đang tiêu thụ CPU để thực thi mã.** Tuy nhiên, zombie vẫn chiếm một số tài nguyên quản lý tiến trình cho đến khi được thu hồi; nhiều zombie kéo dài có thể góp phần làm cạn PID hoặc giới hạn số tiến trình.

Điểm rất quan trọng: **init nhỏ không thể tự `wait` thay một parent còn sống đang giữ zombie của chính parent đó**. Nó đặc biệt hữu ích với các child trở thành orphan và được tiến trình init nhận nuôi.

## 2. `--init` thay đổi cây tiến trình thế nào?

Docker Engine có tùy chọn `--init` cho `docker run`. Khi được bật, Docker chèn một init process nhỏ vào container; trong cấu hình mặc định của Docker Engine, chương trình `docker-init` này dựa trên **Tini**.

```mermaid
flowchart TB
    subgraph A["Không bật --init"]
      A1["PID 1: ứng dụng"]
      A2["Worker/child process"]
      A1 --> A2
    end
    subgraph B["Bật --init"]
      B1["PID 1: docker-init (dựa trên Tini)"]
      B2["PID 2: ứng dụng"]
      B3["Worker/child process"]
      B1 --> B2
      B2 --> B3
    end
    S["Docker stop / signal"] -.-> A1
    S -.-> B1
```

Hai nhiệm vụ chính của init nhỏ:

- **Signal forwarding:** khi init nhận tín hiệu thích hợp, nó chuyển tiếp đến tiến trình con chính mà nó quản lý. Ứng dụng tiếp tục phải tự xử lý tín hiệu nếu muốn đóng kết nối, kết thúc job và lưu trạng thái an toàn.
- **Reaping:** khi child được nhận nuôi kết thúc, init gọi `wait` để thu hồi trạng thái, hạn chế zombie do orphan không được xử lý.

Init nhỏ **không phải** một hệ thống khởi động đầy đủ như systemd: nó không quản lý service dependencies, lịch chạy, mạng, log, health check hoặc tự động khởi động lại tiến trình nghiệp vụ. Việc quản lý restart policy, tài nguyên, mạng và volume vẫn thuộc cấu hình Docker/Compose hoặc nền tảng điều phối.

### Cú pháp cơ bản

```bash
docker run --init --name my-app IMAGE
```

Lưu ý `--init` là **tùy chọn của `docker run`, đứng trước tên IMAGE**. Nếu đặt sau IMAGE, nó có thể bị truyền vào lệnh bên trong container như một đối số hoặc gây lỗi.

Ví dụ chạy một chương trình đơn giản:

```bash
docker run --rm --init alpine:3.21 sh -c 'echo "shell PID=$$"; ps'
```

Trong PID namespace thông thường, tiến trình `docker-init` xuất hiện ở PID 1, còn chương trình của bạn là tiến trình con. Một số shell tối ưu bằng cách `exec` lệnh cuối nên cây tiến trình có thể hơi khác nhau ở ví dụ đơn giản; **nguyên tắc vẫn là init đứng trước ứng dụng**.

Có thể xác minh bằng Docker metadata:

```bash
# Chạy detached để có thời gian quan sát:
docker run -d --name init-inspect --init alpine:3.21 sleep 300

docker inspect --format '{{.HostConfig.Init}}' init-inspect
docker exec init-inspect ps -o pid,ppid,stat,args

docker stop init-inspect
docker rm init-inspect
```

`HostConfig.Init` được kỳ vọng là `true` và `ps` bên trong container cho thấy init ở PID 1. Lệnh `docker exec` cũng tự tạo thêm một tiến trình tạm thời để quan sát. Ở môi trường khác PID namespace mặc định, hoặc Docker daemon có cấu hình đặc biệt, cần diễn giải kết quả theo cấu hình thực tế.

## 3. Đường đi của signal khi dừng container

Khi người vận hành chạy `docker stop`, Docker cố gắng yêu cầu container dừng một cách có kiểm soát:

1. Docker gửi **stop signal** cho tiến trình chính của container; trên Linux mặc định thường là `SIGTERM`, trừ khi image/runtime cấu hình tín hiệu khác.
2. Docker chờ trong **grace period**. Mặc định với Linux container thông thường là 10 giây; có thể điều chỉnh theo lệnh hoặc cấu hình.
3. Nếu tiến trình chính không kết thúc sau thời gian chờ, Docker ép dừng bằng `SIGKILL`. Tín hiệu này không thể bị ứng dụng bắt để dọn dẹp.

Khi bật `--init`, **init nhận stop signal trước** rồi chuyển tiếp đến chương trình con chính:

```mermaid
sequenceDiagram
    participant O as Người vận hành
    participant D as Docker Engine
    participant I as docker-init (PID 1)
    participant A as Ứng dụng (child)
    O->>D: docker stop --time 15 app
    D->>I: SIGTERM (hoặc stop signal được cấu hình)
    I->>A: Chuyển tiếp signal
    A->>A: Ngừng nhận việc, hoàn tất xử lý dở dang
    A-->>I: Thoát với exit status
    I-->>D: Thu hồi child, thoát
    D-->>O: Container đã dừng
```

Nếu ứng dụng không thoát, chuỗi này chuyển sang nhánh timeout và bị ép dừng. **`--init` không tự tạo grace period vô hạn** và không làm ứng dụng có logic graceful shutdown nếu ứng dụng chưa có.

### Các lệnh dễ bị nhầm

| Lệnh | Hành vi | Khi dùng |
| --- | --- | --- |
| `docker stop app` | Gửi stop signal, đợi grace period rồi ép dừng nếu cần | Dừng dịch vụ bình thường |
| `docker stop --time 15 app` | Dành tối đa khoảng thời gian chờ được chỉ định trước khi ép dừng | Ứng dụng cần thêm thời gian đóng kết nối/job |
| `docker kill --signal=SIGTERM app` | Gửi `SIGTERM`, không tự cung cấp cùng chu trình chờ và leo thang như `docker stop` | Kiểm tra signal handler hoặc gửi tín hiệu cụ thể |
| `docker kill app` | Mặc định gửi `SIGKILL` để ép dừng | Chỉ khi thật sự cần chấm dứt ngay |
| `docker restart app` | Dừng rồi khởi động lại container | Khi cần restart; vẫn phải xem tác động tới request đang xử lý |

**Không dùng `docker kill` mặc định để kiểm thử graceful shutdown.** Hãy kiểm thử bằng `docker stop` và quan sát log khi ứng dụng nhận signal, hoàn tất công việc và thoát.

### `STOPSIGNAL` và cấu hình Compose

Dockerfile có thể khai báo stop signal:

```dockerfile
STOPSIGNAL SIGTERM
```

Compose có thể ghi:

```yaml
services:
  app:
    image: example/app:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

`STOPSIGNAL`/`stop_signal` xác định **tín hiệu yêu cầu dừng**. `stop_grace_period` xác định **thời gian chờ** trước khi force kill. `init: true` xác định **tiến trình init nhỏ**. Đây là ba cấu hình khác nhau; thường cần kết hợp để đạt hành vi mong muốn.

## 4. Lab 1 — Quan sát PID 1 trước và sau `--init`

Chuẩn bị Docker Engine có thể chạy Linux image và có quyền pull image Alpine. Các lệnh sử dụng shell như Bash; nếu dùng PowerShell, đặt từng lệnh trên một dòng hoặc đổi cú pháp nối dòng cho phù hợp.

### Bước 1: Chạy container không chỉ định `--init`

```bash
docker run -d --name pidlab-plain alpine:3.21 sleep 300
docker inspect --format '{{.HostConfig.Init}}' pidlab-plain
docker exec pidlab-plain ps -o pid,ppid,stat,args
```

Ở Docker Engine không bật default init ở cấp daemon, tiến trình `sleep` thường là PID 1 và giá trị `HostConfig.Init` không phải `true`. Nếu `ps` hiển thị một cây tiến trình khác, kiểm tra cài đặt daemon, image và runtime; không suy từ tên container.

### Bước 2: Chạy với `--init`

```bash
docker run -d --name pidlab-init --init alpine:3.21 sleep 300
docker inspect --format '{{.HostConfig.Init}}' pidlab-init
docker exec pidlab-init ps -o pid,ppid,stat,args
```

Lần này PID 1 thường là `docker-init` (Tini); `sleep` trở thành child của init. Trong cả hai container, lệnh nghiệp vụ vẫn là `sleep 300`. **`--init` thay đổi cách quản lý tiến trình, không thay đổi nghiệp vụ mà image thực hiện.**

### Bước 3: Dừng và dọn lab

```bash
docker stop --time 5 pidlab-plain pidlab-init
docker ps -a --filter 'name=pidlab-'
docker rm pidlab-plain pidlab-init
```

Không dùng `--rm` trong hai ví dụ vì cần giữ lại container để inspect sau khi chạy. Việc dọn dẹp chỉ nên thực hiện với các container do phòng lab này tạo.

## 5. Lab 2 — Ứng dụng phải tự xử lý SIGTERM

Lab trước cho thấy vị trí PID 1; lab này cho thấy init **chuyển tiếp** tín hiệu nhưng ứng dụng vẫn phải có logic dừng. Tạo một thư mục trống gồm `Dockerfile` và `app.py`.

File `app.py`:

```python
import os
import signal
import time

stopping = False


def handle_sigterm(signum, frame):
    global stopping
    print(f"received SIGTERM, pid={os.getpid()}", flush=True)
    stopping = True


signal.signal(signal.SIGTERM, handle_sigterm)
print(f"application started, pid={os.getpid()}", flush=True)

while not stopping:
    time.sleep(0.2)

print("graceful shutdown completed", flush=True)
```

File `Dockerfile`:

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY app.py .
CMD ["python", "-u", "/app/app.py"]
```

Build image:

```bash
docker build -t tiny-init-lab:1.0 .
```

### Bước 1: Chạy không bật init

```bash
docker run -d --name tiny-lab-plain tiny-init-lab:1.0
docker logs tiny-lab-plain
docker stop --time 5 tiny-lab-plain
docker logs tiny-lab-plain
```

Ở đây ứng dụng Python thường là PID 1. Chương trình đã đăng ký handler cho `SIGTERM` nên **vẫn có thể dừng sạch** ngay cả khi không bật `--init`. Log dự kiến:

```text
application started, pid=1
received SIGTERM, pid=1
graceful shutdown completed
```

### Bước 2: Chạy có bật init

```bash
docker run -d --name tiny-lab-init --init tiny-init-lab:1.0
docker logs tiny-lab-init
docker stop --time 5 tiny-lab-init
docker logs tiny-lab-init
```

Lần này ứng dụng thường có PID **khác 1**, do init đứng ở PID 1. Log vẫn có `received SIGTERM` và `graceful shutdown completed`: init nhận tín hiệu, chuyển tiếp đến Python, Python tự đóng vòng lặp và kết thúc.

### Bước 3: Kiểm tra exit code và dọn

```bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' tiny-lab-plain
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' tiny-lab-init
docker rm tiny-lab-plain tiny-lab-init
```

Với ví dụ hoạt động như dự kiến, tiến trình Python kết thúc bình thường và exit code thường là `0`. Không nên xây hệ thống chẩn đoán chỉ dựa vào một mã thoát cố định: mã `137` có thể liên quan tới `SIGKILL`, hết thời gian chờ hoặc tình huống bị kill khác; nên đối chiếu thêm `OOMKilled`, logs và events.

**Điểm rút ra:** có init không có nghĩa ứng dụng không cần handler. Ngược lại, ứng dụng viết tốt vẫn có thể hoạt động ổn định khi trực tiếp là PID 1; `--init` đem lại lớp hỗ trợ cho xử lý child và signal ở các trường hợp cần thiết.

## 6. Lab 3 — Reaping khi tiến trình con trở thành orphan

Để thấy vai trò thu hồi orphan, có thể tạo một chương trình Linux cố ý làm phát sinh tiến trình con mất parent. Đây là **bài lab mô phỏng**, không phải mẫu tạo worker trong ứng dụng sản xuất.

Trong cùng thư mục của Lab 2, thêm file `orphan.py`:

```python
import os
import time

# Parent tạo một child.
child = os.fork()
if child == 0:
    # Child tạo grandchild, rồi thoát sớm.
    grandchild = os.fork()
    if grandchild == 0:
        time.sleep(4)
        os._exit(0)
    os._exit(0)

# Parent chỉ wait child trực tiếp, không wait grandchild.
os.waitpid(child, 0)
print(f"original parent pid={os.getpid()}, grandchild is orphaned", flush=True)
while True:
    time.sleep(1)
```

Cập nhật Dockerfile Lab 2 để copy thêm file:

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY app.py orphan.py ./
CMD ["python", "-u", "/app/app.py"]
```

Build lại image:

```bash
docker build -t tiny-init-lab:1.0 .
```

Chạy hai bản để đối chiếu:

```bash
docker run -d --name orphan-plain tiny-init-lab:1.0 \
  python -u /app/orphan.py

docker run -d --name orphan-init --init tiny-init-lab:1.0 \
  python -u /app/orphan.py

docker logs orphan-plain
docker logs orphan-init
```

Sau khi grandchild kết thúc (khoảng vài giây sau khi khởi chạy), quan sát:

```bash
docker exec orphan-plain ps -o pid,ppid,stat,args
docker exec orphan-init ps -o pid,ppid,stat,args
```

Ở trường hợp **không có init**, chương trình Python đứng ở PID 1 nhưng không `wait` grandchild mồ côi, nên bạn **có thể** thấy tiến trình ở trạng thái `Z`/`defunct`. Ở trường hợp **có init**, grandchild mồ côi được init nhận nuôi và thu hồi sau khi kết thúc nên không tồn tại zombie kéo dài tương ứng. Việc quan sát phụ thuộc thời điểm chạy lệnh và cách `ps` trong image biểu diễn trạng thái; đối chiếu PID, PPID, STAT thay vì chỉ tìm một chuỗi.

**Giới hạn của giải pháp:** nếu một ứng dụng còn sống giữ zombie là **child trực tiếp của chính nó** nhưng không gọi `wait`, init nhỏ không thể lấy quyền parent của child đó để thu hồi ngay. Cần sửa ứng dụng hoặc trình quản lý tiến trình bên trong ứng dụng.

Dọn container mô phỏng:

```bash
docker rm -f orphan-plain orphan-init
```

`docker rm -f` ở bước này chỉ dành cho hai container mô phỏng có vòng lặp chạy mãi. Với dịch vụ thật, nên sử dụng `docker stop` trước để ứng dụng nhận cơ hội dừng theo quy trình.

## 7. Shell form, exec form và đường đi của signal

Một vấn đề quan trọng là **ai trực tiếp nhận signal từ init**. Hãy so sánh:

| Cấu hình Dockerfile | Cây tiến trình thường gặp | Rủi ro |
| --- | --- | --- |
| `CMD ["python", "-u", "app.py"]` | init → Python (khi dùng `--init`) | Python nhận signal được chuyển tiếp trực tiếp |
| `CMD python -u app.py` | init → `/bin/sh -c ...` → Python | Shell có thể không chuyển signal đến Python |
| `ENTRYPOINT ["./start.sh"]`; script gọi `python app.py` không `exec` | init → shell script → Python | Shell có thể chặn hoặc không chuyển tiếp đúng tín hiệu |
| `ENTRYPOINT ["./start.sh"]`; script gọi `exec python app.py` | init → Python sau khi `exec` | Python thay thế shell và trở thành child trực tiếp của init |

Khi dùng shell form:

```dockerfile
CMD python -u /app/app.py
```

Docker thường chạy lệnh qua `/bin/sh -c`. Khi init chuyển `SIGTERM` tới shell, shell **không được bảo đảm** sẽ chuyển nó cho Python. Vì vậy, chỉ bật `--init` chưa chắc giải quyết vấn đề ứng dụng dừng chậm.

### Ưu tiên exec form khi có thể

```dockerfile
CMD ["python", "-u", "/app/app.py"]
```

Exec form tạo tiến trình chính trực tiếp, không tự thêm shell trung gian cho lệnh. Khi `--init` được bật, init chuyển tiếp signal đến ứng dụng trực tiếp.

### Nếu cần script khởi động, dùng `exec` đúng chỗ

Ví dụ `start.sh`:

```sh
#!/bin/sh
set -eu

echo "preparing application"
# Có thể thực hiện công việc chuẩn bị ngắn, có điểm kết thúc.
exec python -u /app/app.py
```

Dockerfile:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py start.sh ./
CMD ["sh", "/app/start.sh"]
```

Lệnh `exec` của shell **thay thế shell bằng tiến trình Python**, không tạo một child bổ sung cần shell chuyển signal. Đây là cách hữu ích khi script chỉ dùng để chuẩn bị môi trường rồi chuyển quyền điều khiển cho ứng dụng.

Nếu wrapper thực sự phải **quản lý nhiều child chạy song song**, chỉ `exec` một child không đủ. Wrapper cần xử lý signal và `wait` các tiến trình do nó tạo, hoặc sử dụng một trình quản lý tiến trình được thiết kế cho trường hợp đó. Init nhỏ không thay việc quản lý nghiệp vụ của wrapper.

## 8. Cấu hình `init: true` trong Docker Compose

Đối với service do Docker Compose quản lý, thuộc tính tương đương là **`init: true`**:

```yaml
services:
  app:
    build: .
    image: tiny-init-lab:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 15s
```

Lưu file `compose.yaml` cạnh `Dockerfile` và `app.py` trong Lab 2 hoặc Lab 3. Sau đó:

```bash
docker compose up -d --build
docker compose ps
docker compose logs app
docker compose stop
docker compose logs app
docker compose down
```

Ý nghĩa cấu hình:

- `init: true`: yêu cầu chạy init nhỏ ở PID 1 bên trong container của service.
- `stop_signal: SIGTERM`: tín hiệu Compose dùng để yêu cầu dừng.
- `stop_grace_period: 15s`: thời gian chờ cho tiến trình thoát trước khi bị ép dừng.

Bạn có thể xem container cụ thể bằng `docker compose ps -q app`, rồi dùng `docker inspect` với container ID đó để kiểm tra `HostConfig.Init`, `StopSignal` và các trường cấu hình phù hợp. Không nên suy ra rằng chỉ vì file Compose có `init: true` thì **container đang chạy hiện tại** đã được tạo lại với giá trị đó; cần xem container thực tế.

### Compose và Dockerfile chịu trách nhiệm ở các lớp khác nhau

| Lớp | Cấu hình | Mục tiêu |
| --- | --- | --- |
| Dockerfile | `CMD`, `ENTRYPOINT` dạng exec, `STOPSIGNAL` | Xác định tiến trình chính và stop signal mặc định cho image |
| Docker CLI | `docker run --init`, `docker stop --time` | Chọn init, quản lý một container khi chạy |
| Compose | `init: true`, `stop_signal`, `stop_grace_period` | Khai báo hành vi cho service tại thời điểm tạo container |
| Ứng dụng | SIGTERM handler, shutdown hooks, `wait` child, timeout | Thực hiện graceful shutdown thực sự |

Nếu cấu hình image tốt nhưng môi trường triển khai bỏ `init: true`, container sẽ có cây tiến trình khác. Ngược lại, bật init đúng mà ứng dụng không xử lý SIGTERM vẫn có thể bị ép dừng khi hết grace period.

## 9. Khi nào nên dùng `--init`, khi nào cần sửa ứng dụng?

| Tình huống | Vai trò của `--init` | Việc vẫn cần làm |
| --- | --- | --- |
| Ứng dụng tạo child/worker có thể mồ côi | Giúp init nhận nuôi và reap orphan đã kết thúc | Ứng dụng phải quản lý child trực tiếp và shutdown worker đúng cách |
| Image bên thứ ba không tối ưu cho PID 1 | Tách vai trò PID 1 sang init nhỏ, chuyển tiếp signal | Kiểm thử thực tế đường đi signal và exit |
| Ứng dụng đơn tiến trình xử lý SIGTERM tốt | Có thể không bắt buộc, nhưng vẫn có thể hữu ích | Duy trì signal handler và graceful shutdown |
| Dockerfile dùng shell form không forward signal | Init chỉ truyền signal cho shell con trực tiếp | Sửa Dockerfile sang exec form hoặc sửa wrapper dùng `exec`/trap phù hợp |
| Nhiều service độc lập chạy chung container | Không phải orchestrator hoặc service manager đầy đủ | Cân nhắc tách service thành container riêng/Compose; nếu cần, dùng supervisor phù hợp |
| Cần restart sau lỗi | Không tự khởi động lại app | Cấu hình `--restart`, Compose `restart` hoặc orchestrator phù hợp |
| Ứng dụng bị OOM/CPU quá tải | Không thay đổi giới hạn tài nguyên | Dùng `--memory`, `--cpus`, metrics và sửa vấn đề hiệu năng |
| Muốn bảo vệ host | Không phải cơ chế sandbox/giảm đặc quyền | Chọn user, capabilities, filesystem, seccomp và policy phù hợp |

Tùy chọn Docker `--init` phù hợp khi cần một PID 1 tối giản và hành vi reap cơ bản. Nếu hệ thống cần kiểm soát thứ tự khởi động nhiều tiến trình, tự khởi động lại từng service con, giám sát dependency và triển khai chính sách riêng cho từng tiến trình, cần một kiến trúc hoặc process manager khác.

### `--init` khác lệnh `docker init`

Hai cú pháp giống chữ nhưng chức năng hoàn toàn khác:

- `docker run --init ...`: bật **tiến trình init nhỏ khi chạy container**.
- `docker init`: lệnh hỗ trợ **khởi tạo file cấu hình cho dự án** (Dockerfile, Compose...) khi phiên bản Docker CLI có tính năng đó.

Trong bài này chỉ tập trung vào tùy chọn `--init` của container runtime.

## 10. Bảo mật, vòng đời và tác động khi vận hành

### 10.1. Chọn đúng thời gian dừng

Giả sử một HTTP API cần ngừng nhận request mới, chờ request đang xử lý và flush log trước khi thoát. Dùng `--init` có ích nếu cây tiến trình cần được quản lý, nhưng **giá trị timeout vẫn phải phản ánh ứng dụng thật**.

Nếu ứng dụng cần tối đa 20 giây để hoàn thành yêu cầu, dùng `docker stop --time 5` có nguy cơ ép dừng sớm. Ngược lại, chọn thời gian quá dài có thể trì hoãn quá trình rollout. Tối ưu bằng cách đo thời gian hoàn tất shutdown dưới tải thực tế, đặt giới hạn hữu hạn và theo dõi lần nào bị force kill.

### 10.2. Dùng signal handler để bảo toàn dữ liệu

Một handler tốt thường:

1. Đánh dấu trạng thái đang dừng hoặc loại container khỏi đường nhận request mới theo cơ chế ứng dụng/nền tảng.
2. Không nhận thêm job hoặc kết nối mới nếu nghiệp vụ cho phép.
3. Kết thúc hoặc bàn giao các thao tác đang chạy có giới hạn thời gian.
4. Đóng socket, connection pool và flush dữ liệu cần thiết.
5. Thoát với exit code phù hợp để Docker/Compose/orchestrator đánh giá.

Đừng thực hiện công việc không giới hạn thời gian ngay trong signal handler. Với một số runtime, handler chỉ nên đặt cờ/sự kiện; vòng lặp chính hoặc shutdown hook sẽ xử lý việc dừng.

### 10.3. Không gộp init với quyền root

Việc thêm init nhỏ **không đòi hỏi ứng dụng phải chạy privileged**. Docker vẫn cần cấu hình user phù hợp, quyền file, giới hạn tài nguyên và chính sách mạng. Việc một tiến trình quản lý PID không cấp quyền bảo mật cho ứng dụng hoặc thay việc kiểm soát image và dependency.

### 10.4. Health check và restart policy vẫn riêng biệt

`HEALTHCHECK`/Compose `healthcheck` quan sát tình trạng ứng dụng; `restart` giúp Docker daemon quyết định có khởi động lại container sau khi thoát hay không. `--init` chỉ giúp cây tiến trình làm việc đúng hơn. Một container có init có thể **unhealthy**, bị OOM hoặc thoát với mã lỗi như bất kỳ container nào khác.

### 10.5. Khi chuyển lên hệ thống điều phối

Trong Kubernetes, cấu hình Docker CLI `--init` **không tự được chuyển** thành thuộc tính Pod. Kubernetes dùng CRI/runtime riêng và có cơ chế lifecycle, termination grace period riêng. Nếu ứng dụng đòi hỏi một init nhỏ ở trong image, phải lựa chọn giải pháp phù hợp với cách chạy của nền tảng, chẳng hạn tích hợp Tini vào image/entrypoint khi có nhu cầu, đồng thời tuân theo chính sách bảo mật và signal handling của hệ thống đó. Không giả định Kubernetes node cài Docker Engine hoặc cung cấp `docker run --init` cho Pod.

## 11. Xử lý lỗi thường gặp

### Quy trình kiểm tra từng lớp

Khi container không dừng êm hoặc có zombie, kiểm tra lần lượt:

1. **Có đang nói đến đúng container và daemon không?** Dùng `docker context show`, `docker ps -a` để xác định container.
2. **Init có thực sự được bật khi tạo container?** `docker inspect --format '{{.HostConfig.Init}}' CONTAINER`.
3. **Ai là PID 1, ai là child trực tiếp?** `docker exec CONTAINER ps -o pid,ppid,stat,args` nếu image có công cụ quan sát.
4. **Lệnh khởi động dùng shell trung gian không?** Xem `docker inspect`, Dockerfile, entrypoint script; kiểm tra `exec` và forwarding.
5. **Ứng dụng phản ứng thế nào với stop signal?** Kiểm tra log, thời gian dừng, handler, exit code và `OOMKilled`.
6. **Zombie thuộc parent nào?** Quan sát PPID; nếu parent ứng dụng còn sống không `wait` child, phải sửa logic quản lý tiến trình trong ứng dụng.

Lệnh đọc nhanh:

```bash
docker context show
docker ps -a
docker inspect --format \
  'init={{.HostConfig.Init}} pid={{.State.Pid}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' CONTAINER
docker logs --tail 100 CONTAINER
```

`.State.Pid` trong kết quả `docker inspect` là PID nhìn từ phía host/daemon trong bối cảnh thích hợp, **không nhất thiết trùng** PID 1 được nhìn thấy bên trong PID namespace của container.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `--init` bị báo là đối số không hợp lệ của ứng dụng | Đặt `--init` **sau** tên image hoặc sai cú pháp | Đặt trước IMAGE: `docker run --init IMAGE ...` |
| `docker stop` chờ hết timeout | Ứng dụng không nhận/xử lý signal, wrapper không forward hoặc tác vụ dừng lâu | Xem cây tiến trình và log; sửa exec form/trap; chỉnh grace period phù hợp |
| Có init nhưng vẫn thấy zombie | Parent của zombie còn sống và không `wait`; hoặc tình trạng được quan sát tức thời | Xác định PPID; sửa parent process, đánh giá xem zombie có kéo dài không |
| Ứng dụng không thấy SIGTERM trong log | Signal tới shell wrapper thay vì app; handler không log hoặc app bị kill nhanh | Dùng exec form, `exec` trong script, kiểm tra stop signal và handler |
| Container dừng với mã `137` | Có thể do SIGKILL sau timeout, bị kill cưỡng bức hoặc OOM | Kiểm tra `.State.OOMKilled`, event, timeout, dmesg/metric theo quyền |
| `ps` không có hoặc báo tùy chọn không hỗ trợ | Image tối giản/distroless hoặc `ps` khác phiên bản | Dùng `docker top`, `/proc`, công cụ debug thích hợp hoặc quan sát qua runtime |
| Compose có `init: true` nhưng inspect là false | Container tạo từ cấu hình cũ, sai Compose project/context | `docker compose config`, xem tên project, tạo lại container đúng cấu hình |
| Ứng dụng kết thúc sạch nhưng job bị mất | Không có cơ chế drain, checkpoint hoặc timeout quá ngắn | Thiết kế shutdown nghiệp vụ; init chỉ chuyển signal và reap |
| Muốn bật init cho Pod Kubernetes bằng `docker run --init` | Pod không được tạo qua Docker CLI | Sử dụng cơ chế lifecycle/runtime và cấu hình image phù hợp Kubernetes |

### Vì sao thêm init chưa đủ khi chạy shell script?

Xem Dockerfile:

```dockerfile
FROM python:3.13-alpine
COPY app.py /app/app.py
CMD ["sh", "-c", "python -u /app/app.py & wait"]
```

Cây tiến trình có thể là `docker-init → sh → python`. Khi Docker gửi `SIGTERM`, init forward cho shell, nhưng shell không tự bảo đảm forward đến Python. Thay cấu hình bằng:

```dockerfile
CMD ["python", "-u", "/app/app.py"]
```

hoặc dùng script với `exec python ...`. Nếu thực sự phải quản lý nhiều child, hãy xử lý trap, propagate signal và `wait` đầy đủ trong wrapper. Đừng cố giải quyết bằng cách tăng `--time` vô hạn.

## 12. Bài tập củng cố

**Câu 1.** Container chạy trực tiếp một chương trình Python làm PID 1. Vì sao đôi khi cần thêm init nhỏ, dù không chạy cả hệ thống systemd?

**Câu 2.** Khi bật `docker run --init`, tiến trình nào thường là PID 1 và ứng dụng là tiến trình nào? Kiểm tra bằng hai lệnh nào?

**Câu 3.** Một container có `--init` nhưng lệnh khởi động là `CMD python app.py` theo shell form. Vì sao Python có thể không nhận `SIGTERM`?

**Câu 4.** Docker đã gửi `SIGTERM`, nhưng sau thời gian chờ container vẫn không thoát. `--init` có thể tự bảo đảm dừng sạch không? Docker có thể làm gì sau đó?

**Câu 5.** Một child đã kết thúc nhưng parent vẫn đang chạy và không gọi `wait`. Init PID 1 có thể lập tức thu hồi zombie đó không?

**Câu 6.** Tại sao `docker kill app` mặc định không phù hợp để kiểm tra handler `SIGTERM`? Nên dùng lệnh nào?

**Câu 7.** Trong Compose, ba khóa nào tương ứng với bật init, chọn stop signal và đặt grace period?

**Câu 8.** Một image chạy tốt qua Docker CLI có `--init` nhưng khi đưa lên Kubernetes không còn hành vi tương tự. Bạn sẽ kiểm tra những gì?

### Gợi ý đáp án

1. PID 1 có quy tắc signal đặc biệt và có nhiệm vụ reap child/orphan. Init nhỏ chuyển tiếp signal và thu hồi tiến trình con được nhận nuôi đã kết thúc.
2. Thường `docker-init` là PID 1 và app là child. Kiểm tra `docker inspect --format '{{.HostConfig.Init}}' CONTAINER` và `docker exec CONTAINER ps -o pid,ppid,stat,args`.
3. Init chuyển signal đến child trực tiếp là shell; shell có thể không forward đến Python. Ưu tiên exec form hoặc `exec`.
4. Không. Khi quá grace period, Docker có thể ép dừng bằng `SIGKILL`; ứng dụng phải có shutdown logic và thời gian chờ phù hợp.
5. Không. Parent còn sống phải tự `wait` child của mình. Init giúp thu hồi child được nhận nuôi sau khi parent của chúng kết thúc.
6. `docker kill` mặc định gửi `SIGKILL`. Dùng `docker stop` để kiểm tra vòng đời graceful, hoặc `docker kill --signal=SIGTERM` để thử riêng việc nhận signal.
7. `init: true`, `stop_signal: SIGTERM` và `stop_grace_period: 15s` (giá trị thời gian tùy workload).
8. Xem runtime/entrypoint/handler của app, cơ chế termination và grace period của Kubernetes; cân nhắc tích hợp init nhỏ vào image nếu thật sự cần.

## Tài liệu tham khảo chính thức

- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/): trách nhiệm của tiến trình chính, quản lý child và lựa chọn `--init`.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn `--init` và vai trò của `docker-init` dựa trên Tini.
- [Docker Docs — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, grace period và hành vi ép dừng khi timeout.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): `init`, `stop_signal` và `stop_grace_period`.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ENTRYPOINT`, `CMD` và `STOPSIGNAL`, exec form so với shell form.
- [Tini — A tiny but valid init for containers](https://github.com/krallin/tini): tài liệu dự án Tini về signal forwarding và zombie reaping.

**Điều cần ghi nhớ:** `--init` đặt một tiến trình PID 1 tối giản để **chuyển tiếp signal** và **reap orphan đã kết thúc**. Muốn container dừng an toàn, vẫn cần lệnh khởi động phù hợp (`exec`/exec form), ứng dụng biết xử lý `SIGTERM`, quản lý child của chính nó và thời gian chờ đủ cho nghiệp vụ hoàn tất.
