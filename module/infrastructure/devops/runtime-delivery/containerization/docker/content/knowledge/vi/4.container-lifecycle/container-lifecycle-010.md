# Vì sao container kết thúc khi tiến trình chính kết thúc

Một tình huống rất phổ biến khi bắt đầu sử dụng Docker: bạn chạy `docker run -d`, Docker trả về container ID, nhưng chỉ vài giây sau `docker ps` không còn hiển thị container. Người mới học thường nghĩ Docker bị lỗi, trong khi container có thể đã hoàn thành công việc đúng như thiết kế.

**Container có vòng đời gắn với tiến trình chính được tạo khi container khởi động.** Khi tiến trình chính kết thúc, Docker coi lần chạy container đó đã kết thúc và chuyển trạng thái sang `exited`. Một container không cần thực hiện công việc liên tục: container cho tác vụ một lần có thể kết thúc với exit code `0` và đó là thành công. Với API, worker hoặc database phải phục vụ lâu dài, tiến trình chính cần còn chạy và xử lý đúng tín hiệu dừng.

Trong chương *Vòng đời container* của module Docker, việc hiểu mối quan hệ này là cơ sở để sử dụng `docker run`, viết Dockerfile, khai báo Compose, chẩn đoán ứng dụng thoát sớm và xây dựng quy trình triển khai đáng tin cậy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Docker khởi động tiến trình chính và vì sao container chuyển sang `exited` khi tiến trình đó kết thúc.
- Phân biệt container đang **running**, đã **exited**, đã **removed** và đang lặp **restarting**.
- Phân tích ảnh hưởng của `CMD`, `ENTRYPOINT`, dạng exec/shell, daemon hóa ứng dụng và `docker run -d`.
- Hiểu vai trò của PID 1, `SIGTERM`, `SIGKILL`, exit code, `--init` và chính sách restart.
- Dùng `docker ps -a`, `docker logs`, `docker inspect` và `docker wait` để tìm nguyên nhân một container dừng.
- Chọn cách viết Dockerfile và quy trình shutdown phù hợp cho service chạy lâu dài hoặc job chạy một lần.

## 1. Container gắn với một tiến trình chính

Docker image chứa filesystem cùng metadata như lệnh khởi động mặc định. Khi tạo container, Docker Engine phối hợp với container runtime tạo môi trường cách ly (namespaces, cgroups, filesystem, network) rồi khởi chạy một tiến trình ban đầu. **Tiến trình này là mốc xác định vòng đời container.**

Với Linux container thông thường, tiến trình ban đầu là **PID 1 trong PID namespace của container**. PID nhìn thấy bên trong container có thể khác PID tương ứng trên máy host. Khi tiến trình PID 1 kết thúc, PID namespace của container không còn tiến trình init để duy trì; các tiến trình còn lại trong namespace sẽ bị kết thúc. Docker ghi nhận trạng thái và exit code của container.

Nếu bạn bật cơ chế init của Docker bằng `--init`, một tiến trình init nhỏ giữ PID 1, khởi chạy ứng dụng làm tiến trình con và quản lý tín hiệu/thu hồi tiến trình con. Khi ứng dụng chính kết thúc, init cũng kết thúc và container dừng. Do đó có thể diễn đạt chính xác hơn:

> **Container sống theo vòng đời tiến trình khởi động chính của nó (hoặc tiến trình init giám sát ứng dụng chính), không theo số lượng file, image, port hay tiến trình phụ mà nó từng tạo.**

```mermaid
flowchart TD
    I["Image + cấu hình chạy"] --> C["docker create: container ở trạng thái created"]
    C --> S["docker start: runtime khởi chạy tiến trình chính"]
    S --> R["Container: running"]
    R --> P{"Tiến trình chính còn chạy?"}
    P -->|"Có"| R
    P -->|"Không"| E["Container: exited + exit code"]
    E --> Q{"Restart policy kích hoạt?"}
    Q -->|"Có"| S
    Q -->|"Không"| Z["Container vẫn tồn tại nếu chưa bị xóa"]
    Z --> X["docker rm / --rm: removed"]
```

Điểm quan trọng: container có thể **tồn tại nhưng không chạy**. `docker ps` chỉ liệt kê container đang chạy (mặc định), trong khi `docker ps -a` liệt kê cả container đã dừng. Nếu có `--rm`, Docker tự xóa container sau khi nó kết thúc; lúc đó `docker ps -a` cũng không còn thấy nó.

### Một tiến trình chính có thể có nhiều tiến trình con

Ví dụ một web server có thể tạo worker con, một script có thể gọi chương trình khác, hoặc một process manager có thể giám sát nhiều dịch vụ. Điều quyết định không phải container có đúng một tiến trình hay không, mà là **tiến trình chịu trách nhiệm làm điểm đầu vào vẫn tồn tại**. Nếu wrapper shell hoàn tất và thoát khi các tiến trình con đang chạy nền, container cũng kết thúc.

## 2. Thí nghiệm đầu tiên: thoát thành công không phải lỗi

Chạy trong terminal có Docker Engine sẵn sàng:

```bash
docker run --name job-once alpine:3.21 sh -c 'echo "Dang xu ly"; exit 0'
docker ps
docker ps -a --filter name=job-once
docker logs job-once
docker inspect --format '{{.State.Status}} | exit={{.State.ExitCode}}' job-once
```

Bạn sẽ quan sát:

1. Docker tạo container từ image Alpine và chạy shell.
2. Shell in một dòng rồi kết thúc với mã `0`.
3. Container chuyển sang trạng thái `Exited (0)` và không xuất hiện trong `docker ps`.
4. Nó vẫn xuất hiện trong `docker ps -a` vì ta **không** dùng `--rm`.

Từ đó thấy rằng trạng thái `exited` không tự động đồng nghĩa với sự cố. Tác vụ backup, migration, batch job, kiểm tra cấu hình hay test có thể cần kết thúc sau khi chạy xong. Ngược lại, một HTTP server dự kiến phục vụ liên tục mà thoát sau hai giây là dấu hiệu cần điều tra.

Dọn container của ví dụ sau khi xem xong:

```bash
docker rm job-once
```

### Exit code do đâu mà có?

Tiến trình có thể tự trả mã thoát:

```bash
docker run --name failed-once alpine:3.21 sh -c 'echo "Loi gia lap"; exit 7'
docker inspect --format '{{.State.Status}} | exit={{.State.ExitCode}}' failed-once
docker rm failed-once
```

Kết quả dự kiến: `exited | exit=7`. Mã `0` thường biểu thị thành công; mã khác `0` thường cho biết lỗi hoặc kết thúc theo tín hiệu, nhưng **ý nghĩa chi tiết do ứng dụng quy định**.

## 3. `-d` không giữ container sống thay ứng dụng

Tham số `-d` nghĩa là **detached mode**: Docker chạy container rồi trả quyền điều khiển terminal về người dùng. Nó **không biến một lệnh ngắn hạn thành service** và không tự giữ tiến trình chính hoạt động.

So sánh:

```bash
# Tác vụ ngắn: tự thoát sau khoảng 2 giây.
docker run -d --name short-job alpine:3.21 \
  sh -c 'echo start; sleep 2; echo done'

# Kiểm tra sau khi lệnh bên trên đã chạy xong.
docker ps -a --filter name=short-job
docker logs short-job
docker rm short-job
```

Khi `sleep` kết thúc, shell cũng kết thúc. Dù bạn chạy detached, container chuyển sang `exited`.

Ngược lại, một ứng dụng thực sự phục vụ lâu dài sẽ tiếp tục chạy:

```bash
docker run -d --name demo-web -p 127.0.0.1:8080:80 nginx:stable-alpine
docker ps --filter name=demo-web
curl http://127.0.0.1:8080/
docker stop demo-web
docker rm demo-web
```

Image Nginx chính thức được cấu hình để tiến trình server hoạt động theo chế độ foreground. Container chạy cho tới khi server dừng hoặc bị lỗi. Với `docker stop`, Docker yêu cầu tiến trình chính thoát có trật tự trước khi cưỡng bức kết thúc nếu quá thời hạn chờ.

**Đừng dùng lệnh giữ chỗ** như `tail -f /dev/null` hoặc `sleep infinity` để che giấu việc ứng dụng đã thoát. Cách đó có thể khiến container hiện `running` trong khi dịch vụ thực sự đã chết. Chúng chỉ thích hợp với những môi trường thí nghiệm đặc biệt có mục tiêu rõ ràng.

## 4. `CMD` và `ENTRYPOINT` chọn tiến trình gì khi container chạy?

Dockerfile định nghĩa lệnh khởi động bằng `CMD` và/hoặc `ENTRYPOINT`:

- `CMD` cung cấp lệnh mặc định hoặc tham số mặc định; có thể bị thay bằng đối số của `docker run`.
- `ENTRYPOINT` định nghĩa chương trình vào chính; trong dạng exec, các đối số từ `CMD` hoặc `docker run` được truyền cho chương trình đó.
- Dùng dạng **exec** (`["program", "arg1"]`) giúp chương trình được khởi động trực tiếp, có khả năng nhận tín hiệu và trả exit code rõ ràng hơn.
- Dùng dạng **shell** (`CMD program arg1`) thực thi qua shell; tùy cách shell xử lý, có thể sinh lớp tiến trình trung gian và làm thay đổi cách tín hiệu được chuyển đến ứng dụng.

Ví dụ khuyến nghị với một HTTP API Node.js:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
EXPOSE 3000
CMD ["node", "server.js"]
```

Ở đây `node server.js` là tiến trình chính. Nếu Node.js ném exception không được xử lý và thoát, container sẽ dừng; Docker không biết ứng dụng nên “tiếp tục hoạt động” vì nó từng mở cổng 3000.

### Sự khác biệt giữa exec form và shell form

```dockerfile
# Dạng exec: ưu tiên cho service.
CMD ["node", "server.js"]
```

```dockerfile
# Dạng shell: Docker yêu cầu shell thực thi lệnh.
CMD node server.js
```

Dạng shell có thể khiến shell trở thành tiến trình đứng giữa Docker và ứng dụng. Một số shell có thể tối ưu lệnh cuối bằng cách thay chính mình với chương trình được gọi, nhưng **không nên dựa vào hành vi không được bảo đảm giữa các image/shell**. Dạng exec làm rõ lệnh được chạy và giúp tín hiệu shutdown đến tiến trình ứng dụng đúng hơn.

Nếu cần dùng script chuẩn bị môi trường trước khi chạy ứng dụng, hãy dùng `exec` ở lệnh cuối:

```sh
#!/bin/sh
set -eu

echo "Khoi tao cau hinh..."
# Chuẩn bị các tệp/cấu hình cần thiết tại đây.
exec "$@"
```

Dockerfile tương ứng (đã tạo tệp `entrypoint.sh` cùng Dockerfile):

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
COPY --chmod=755 entrypoint.sh /entrypoint.sh
USER node
ENTRYPOINT ["/entrypoint.sh"]
CMD ["node", "server.js"]
```

`exec "$@"` **thay thế tiến trình shell** bằng ứng dụng, giữ PID của tiến trình hiện hành và chuyển trách nhiệm vòng đời trực tiếp cho ứng dụng. Trên môi trường sử dụng Dockerfile frontend hỗ trợ `COPY --chmod`, ví dụ chạy với BuildKit hiện hành, mẫu này giúp giữ quyền thực thi của script. Script cần có dòng shebang hợp lệ và kết thúc bằng xuống dòng kiểu Unix nếu chạy trong Linux image.

### Tại sao một ứng dụng tự daemon hóa khiến container thoát?

Một số chương trình theo kiểu hệ thống truyền thống sẽ fork một tiến trình nền, sau đó tiến trình cha kết thúc. Nếu tiến trình cha là tiến trình khởi động chính của container, Docker sẽ thấy nó kết thúc và dừng container, dù một tiến trình nền vừa được tạo.

Các ứng dụng trong container thường cần cấu hình **chạy ở foreground**:

| Chương trình | Cách chạy thường dùng trong container |
| --- | --- |
| Nginx | `nginx -g 'daemon off;'` |
| Redis | `redis-server --daemonize no` hoặc chạy foreground theo image chính thức |
| Node.js | `node server.js`, không tự fork daemon |
| Python API | Chạy server foreground; process manager chỉ khi cần |
| Tác vụ một lần | Chạy lệnh xong rồi thoát có mã thích hợp |

Với kiến trúc nhiều service, Compose thường tạo **mỗi service một container** để các vòng đời và restart policy được quản lý độc lập.

## 5. Vấn đề PID 1: tín hiệu và tiến trình zombie

Trong Linux, PID 1 có trách nhiệm đặc biệt trong một PID namespace. Một tiến trình chạy ở PID 1 có thể có hành vi nhận tín hiệu khác tiến trình thường nếu ứng dụng không đăng ký handler. Nó cũng cần xử lý hoặc thu hồi các tiến trình con đã kết thúc, nếu tạo các tiến trình đó.

### Docker dừng container như thế nào?

Khi gọi:

```bash
docker stop demo-web
```

Docker thông thường gửi **SIGTERM** đến tiến trình chính, hoặc tín hiệu được cấu hình qua `STOPSIGNAL`/`--stop-signal`. Nó chờ một khoảng thời gian (mặc định thường 10 giây cho Linux container) rồi gửi **SIGKILL** nếu container vẫn chưa kết thúc. Có thể điều chỉnh bằng `docker stop --timeout` hoặc `--stop-timeout` khi tạo container.

Quy trình thực tế:

```mermaid
sequenceDiagram
    participant O as Người vận hành
    participant D as Docker daemon
    participant P as Tiến trình chính
    O->>D: docker stop <container>
    D->>P: SIGTERM (hoặc STOPSIGNAL)
    alt Ứng dụng xử lý shutdown
        P->>P: Ngừng nhận việc mới, đóng kết nối, flush dữ liệu
        P-->>D: Exit
        D-->>O: Container stopped
    else Quá thời gian chờ
        D->>P: SIGKILL
        D-->>O: Container stopped
    end
```

**SIGTERM** cho ứng dụng cơ hội dừng có trật tự. **SIGKILL** không thể được bắt hoặc trì hoãn bằng handler; dữ liệu chưa ghi xong hoặc request đang xử lý có thể bị gián đoạn. Khi triển khai database hoặc dịch vụ có trạng thái, cần thiết kế shutdown và thời gian chờ phù hợp.

### Chạy trực tiếp không có nghĩa là luôn xử lý SIGTERM tốt

Với `CMD ["node","server.js"]` hay `CMD ["python","app.py"]`, ứng dụng là tiến trình chính nhưng vẫn phải xử lý vòng đời đúng cách. Nếu ứng dụng không có handler hoặc không đóng tài nguyên, việc dừng có thể đột ngột hoặc kéo dài đến lúc Docker gửi SIGKILL. Tiến trình PID 1 còn có đặc thù về tín hiệu trên Linux.

Nếu một container tạo nhiều tiến trình con, cần tránh để lại **zombie process** (con đã kết thúc nhưng chưa được tiến trình cha thu hồi). Có thể dùng:

```bash
docker run --init --rm alpine:3.21 sh -c 'echo "Co init process"; sleep 1'
```

`--init` dùng một init nhỏ ở PID 1 để chuyển tín hiệu và thu hồi tiến trình con. Nó giúp cho những workload có tiến trình con, nhưng **không sửa lỗi ứng dụng crash** và **không giữ container chạy sau khi công việc chính kết thúc**. Trường hợp cần process manager phức tạp phải cân nhắc kiến trúc và kiểm soát vòng đời rõ ràng.

## 6. Quan sát trạng thái và exit code

Docker cung cấp nhiều công cụ nhưng mỗi công cụ trả lời một câu hỏi khác nhau:

| Công cụ | Câu hỏi được trả lời |
| --- | --- |
| `docker ps` | Container nào **đang chạy**? |
| `docker ps -a` | Container nào tồn tại, gồm cả `created` và `exited`? |
| `docker logs NAME` | Tiến trình đã ghi gì ra stdout/stderr? |
| `docker inspect NAME` | Trạng thái, exit code, thời điểm, OOMKilled, restart count? |
| `docker wait NAME` | Chờ container dừng và lấy mã thoát (với container phù hợp) |
| `docker events` | Các sự kiện create, start, die, restart, stop xảy ra khi nào? |
| `docker top NAME` | Tiến trình nào đang chạy bên trong container **đang chạy**? |

Ví dụ tạo container lỗi cố ý:

```bash
docker run --name lifecycle-error alpine:3.21 \
  sh -c 'echo "Simulated error" >&2; exit 2'
docker ps -a --filter name=lifecycle-error
docker logs lifecycle-error
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  lifecycle-error
docker rm lifecycle-error
```

Các thuộc tính trong `docker inspect` hữu ích:

- `.State.Status` cho biết `running`, `exited`, `restarting` và trạng thái khác.
- `.State.ExitCode` là mã mà Docker ghi nhận khi tiến trình chính kết thúc.
- `.State.OOMKilled` giúp kiểm tra liệu hệ thống ghi nhận container bị OOM kill hay không.
- `.State.StartedAt`, `.State.FinishedAt` cho biết mốc thời gian; `.RestartCount` phản ánh số lần khởi động lại.

### Hiểu exit code trong giới hạn của nó

| Giá trị | Cách diễn giải thường gặp |
| --- | --- |
| `0` | Tiến trình chủ động kết thúc thành công; bình thường với batch job |
| `1` hoặc mã khác do ứng dụng chọn | Ứng dụng báo lỗi hoặc điều kiện không thành công |
| `137` | Thường là bị `SIGKILL` (128 + 9); **có thể** do OOM hoặc hết hạn stop timeout, cần kiểm tra thêm |
| `143` | Thường liên quan `SIGTERM` (128 + 15); có thể là dừng có chủ đích |
| `125`, `126`, `127` từ `docker run` | Có thể là mã lỗi của Docker CLI khi không chạy được container/command; phân biệt với exit code ứng dụng và xem thông báo cụ thể |

**Không thể kết luận “137 = chắc chắn thiếu RAM”.** Hãy xem `OOMKilled`, số liệu tài nguyên, log daemon/host và những lệnh stop/kill được gửi trước đó. Tương tự, `exited (0)` không có nghĩa một web service đã hoạt động như kỳ vọng: có thể chương trình chỉ in thông báo rồi thoát.

Nếu chạy `docker run --rm`, Docker xóa container ngay sau khi dừng. Khi cần xem `docker logs` hoặc `docker inspect` sau khi kết thúc, hãy **bỏ `--rm` trong quá trình chẩn đoán**.

## 7. Ví dụ ứng dụng phục vụ lâu dài và shutdown đúng cách

Một service phải giữ tiến trình chính ở foreground, nhận `SIGTERM` và trả exit code có chủ đích. Ví dụ API Python tối giản dưới đây không cần thư viện bên ngoài.

File `app.py`:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import signal
import sys

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

def shutdown(signum, frame):
    print(f"Received signal {signum}; exiting", flush=True)
    sys.exit(0)

signal.signal(signal.SIGTERM, shutdown)
print("Listening on 0.0.0.0:8000", flush=True)
server = HTTPServer(("0.0.0.0", 8000), Handler)
server.serve_forever()
```

File `Dockerfile` đặt cùng `app.py`:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py .
EXPOSE 8000
STOPSIGNAL SIGTERM
CMD ["python", "-u", "app.py"]
```

Build và chạy:

```bash
docker build -t lifecycle-api:1.0.0 .
docker run -d --name lifecycle-api -p 127.0.0.1:8080:8000 \
  lifecycle-api:1.0.0
curl http://127.0.0.1:8080/
docker stop --timeout 10 lifecycle-api
docker logs lifecycle-api
docker inspect --format '{{.State.Status}} | {{.State.ExitCode}}' lifecycle-api
docker rm lifecycle-api
```

Kết quả kỳ vọng: API trả `ok` khi còn chạy; sau `docker stop`, log hiển thị tín hiệu được nhận, container chuyển sang `exited`, exit code dự kiến `0` vì handler chủ động gọi `sys.exit(0)`. Đây là ví dụ học tập; khi xây dựng server production, cần xử lý request đang thực hiện, kết nối còn mở, timeout và mức đồng thời theo framework/server được sử dụng.

Nếu chỉnh sửa ứng dụng để chạy xong rồi `return`/`exit` ngay sau khi khởi động, container cũng sẽ dừng; không có tùy chọn `-d` nào thay đổi nguyên lý đó.

## 8. Restart policy và health check có giữ container sống mãi không?

Một container có thể **tự được chạy lại** theo chính sách restart, nhưng điều đó khác với việc tiến trình chính chưa từng kết thúc.

| Chính sách | Khi nào Docker cân nhắc khởi động lại? | Lưu ý |
| --- | --- | --- |
| `no` (mặc định) | Không tự restart | Container kết thúc và ở trạng thái `exited` |
| `on-failure[:max-retries]` | Khi tiến trình dừng với exit code khác `0` | Dùng cho lỗi ứng dụng; không coi kết thúc thành công là lỗi |
| `always` | Tự restart sau khi container dừng, theo quy tắc của Docker | Nếu người dùng dừng thủ công, không restart ngay; có thể restart khi daemon được khởi động lại |
| `unless-stopped` | Tương tự `always` nhưng tôn trọng trạng thái dừng thủ công qua lần daemon khởi động lại | Thường thích hợp với service cần chạy lại |

Ví dụ:

```bash
docker run -d --name restart-demo --restart on-failure:3 \
  alpine:3.21 sh -c 'echo "failed"; exit 1'
docker ps -a --filter name=restart-demo
docker inspect --format 'restarts={{.RestartCount}} status={{.State.Status}}' \
  restart-demo
```

Docker áp dụng restart policy theo các quy tắc quản lý và độ ổn định của container (bao gồm điều kiện container đã khởi động thành công và được theo dõi đủ thời gian theo Docker). Ví dụ trên có thể kết thúc quá nhanh để được restart như mong đợi; **không dùng nó làm phép thử khẳng định sẽ xảy ra đúng ba lần restart**. Sau khi quan sát:

```bash
docker rm -f restart-demo
```

Với service thật có thời gian chạy ổn định, chính sách `on-failure`, `always` hoặc `unless-stopped` giúp phục hồi sau khi tiến trình kết thúc, nhưng **không sửa nguyên nhân crash**. Một ứng dụng lỗi ngay khi khởi động có thể lặp restart và gây tốn tài nguyên hoặc tạo log liên tục.

Docker **health check** cũng không đồng nghĩa với restart policy:

- `HEALTHCHECK` (trong Dockerfile) hoặc `healthcheck` (trong Compose) kiểm tra mức sẵn sàng/khỏe của ứng dụng và đánh dấu `healthy`/`unhealthy`.
- Một container bị `unhealthy` có thể **vẫn running** vì tiến trình chính còn sống.
- Docker Engine độc lập **không tự khởi động lại container chỉ vì unhealthy**. Nền tảng điều phối cao hơn có thể phản ứng với health status theo chính sách riêng.

Ví dụ Compose để chạy API đã build, cho ứng dụng chạy foreground và có chính sách restart:

```yaml
services:
  api:
    build: .
    image: lifecycle-api:1.0.0
    ports:
      - "127.0.0.1:8080:8000"
    restart: unless-stopped
    stop_grace_period: 15s
```

`stop_grace_period` cho ứng dụng cơ hội shutdown có trật tự trước khi bị cưỡng bức kết thúc. Compose tạo/quản lý container thông qua Docker Engine và **không thay đổi nguyên tắc vòng đời tiến trình chính**.

## 9. Phân biệt tác vụ nền, tiến trình con và lệnh `docker exec`

Ba tình huống hay gây nhầm lẫn:

### 9.1. Shell thoát dù đã chạy lệnh nền

```bash
docker run --name background-job alpine:3.21 \
  sh -c 'sleep 60 & echo "shell da ket thuc"'
docker inspect --format '{{.State.Status}} | {{.State.ExitCode}}' \
  background-job
docker rm background-job
```

Shell là tiến trình chính. Sau khi khởi chạy `sleep` ở chế độ nền và in dòng cuối, shell kết thúc, nên container dừng; tiến trình `sleep` không giữ container sống. **Không chạy ứng dụng daemon hóa bằng cách thêm `&` rồi cho wrapper thoát.**

Thay vào đó, nếu cần một tiến trình làm việc liên tục, chạy nó ở foreground hoặc dùng `exec`:

```bash
docker run --rm alpine:3.21 sh -c 'exec sleep 3'
```

Ở ví dụ này, shell được thay bằng `sleep`, nên container tồn tại đến khi `sleep` hoàn tất.

### 9.2. `docker exec` không thay thế tiến trình chính

`docker exec` chỉ chạy **một tiến trình bổ sung** trong container **đang chạy**. Ví dụ:

```bash
docker run -d --name exec-demo alpine:3.21 sleep 120
docker exec exec-demo sh -c 'echo "lenh bo sung"'
docker ps --filter name=exec-demo
docker stop exec-demo
docker rm exec-demo
```

Lệnh `docker exec` hoàn tất không làm container dừng vì tiến trình chính `sleep 120` vẫn đang hoạt động. Ngược lại, nếu tiến trình chính dừng, không thể dùng `docker exec` để “giữ lại” container như một môi trường đang chạy.

### 9.3. Job hoàn tất và service chết là hai kết quả khác nhau

| Loại workload | Tiến trình chính nên làm gì? | Ý nghĩa khi thoát |
| --- | --- | --- |
| Migration, backup, kiểm thử, batch | Hoàn thành công việc rồi trả mã kết quả | `exited (0)` có thể là kết quả mong đợi |
| HTTP API, consumer, database | Chạy ở foreground cho tới khi được yêu cầu dừng hoặc gặp sự cố | Thoát bất ngờ cần kiểm tra log, exit code, tài nguyên |
| One-shot init/setup trong quy trình nhiều service | Thực hiện bước chuẩn bị rồi kết thúc | Phải cấu hình điều phối để service sau phụ thuộc vào **kết quả**, không giả định init container luôn running |
| Process supervisor | Theo dõi các tiến trình con, xử lý signal và reaping | Supervisor cần quyết định container kết thúc khi workload chính không còn chạy |

Nếu nhiều tiến trình thật sự phải sống cùng một container, wrapper hoặc supervisor phải truyền tín hiệu, thu hồi con và đưa ra exit code nhất quán. Tuy nhiên, trong nhiều trường hợp kiến trúc **mỗi service một container** giúp theo dõi và restart độc lập dễ hơn.

## 10. Quy trình tìm nguyên nhân container dừng sau vài giây

Dùng quy trình sau khi `docker run -d` trả container ID nhưng `docker ps` trống:

```mermaid
flowchart TD
    A["Container biến mất khỏi docker ps"] --> B["docker ps -a"]
    B --> C{"Container còn tồn tại?"}
    C -->|"Không"| D["Kiểm tra --rm, Compose down, thao tác xóa"]
    C -->|"Có"| E["docker inspect: State/ExitCode/OOMKilled"]
    E --> F["docker logs"]
    F --> G{"Ứng dụng chủ đích chạy một lần?"}
    G -->|"Có"| H["Exit 0 có thể bình thường"]
    G -->|"Không"| I["Kiểm tra CMD / ENTRYPOINT, PID 1, config, port, deps"]
    I --> J{"Có lỗi signal/OOM/timeout?"}
    J -->|"Có"| K["Kiểm tra tài nguyên, shutdown, host và daemon"]
    J -->|"Không"| L["Sửa nguyên nhân ứng dụng rồi build/chạy lại"]
```

Thứ tự thao tác khuyến nghị:

1. Chạy `docker ps -a` để xem container có ở trạng thái `exited` hay không.
2. Chạy `docker logs <name>` để xem lỗi ứng dụng in ra trước khi thoát.
3. Chạy `docker inspect <name>` để lấy `State.Status`, `ExitCode`, `OOMKilled`, mốc thời gian và cấu hình `Entrypoint`/`Cmd`.
4. Kiểm tra Dockerfile, biến môi trường, secret, đường dẫn file, volume, cổng, DNS và dịch vụ phụ thuộc. Một ứng dụng chết khi không kết nối được database sẽ kéo container xuống cùng nó.
5. Nếu có tín hiệu dừng hoặc mã `137`, kiểm tra thao tác `stop`/`kill`, resource limits, OOM và log host.
6. Sau khi sửa nguyên nhân, chạy lại image/config đúng đích, quan sát log và kiểm tra ứng dụng có thực sự phục vụ request hay xử lý job như mong đợi.

Lệnh trích xuất nhanh thông tin cho một container đã tồn tại:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  <container-name>
```

`<container-name>` là tên minh họa: thay bằng tên hoặc ID thật, không nhập nguyên chuỗi có dấu ngoặc nhọn vào shell.

**Phân biệt xử lý nhanh và xử lý gốc:** đặt `restart: always` có thể làm container xuất hiện lại, nhưng nếu tiến trình chính liên tục thoát vì sai cấu hình, hệ thống vẫn chưa khỏe. Hãy sửa nguyên nhân ứng dụng thoát và dùng restart policy như một lớp phục hồi bổ sung.

## 11. Tự kiểm tra

Thử dự đoán kết quả **trước khi** chạy các lệnh sau trên môi trường thử nghiệm:

| Lệnh hoặc cấu hình | Container dự kiến ra sao? | Vì sao? |
| --- | --- | --- |
| `docker run --rm alpine:3.21 echo ok` | Chạy xong, tự xóa | `echo` là tiến trình ngắn hạn; `--rm` dọn container |
| `docker run -d alpine:3.21 sh -c 'exit 0'` | Chuyển `exited (0)` | `-d` chỉ tách terminal |
| `docker run alpine:3.21 sleep 10` | `running` khoảng 10 giây, rồi `exited` | `sleep` là tiến trình chính |
| `CMD ["node","server.js"]` với app lỗi ngay | `exited`, exit code tùy lỗi | Node.js thoát thì container kết thúc |
| Container API còn chạy nhưng health check thất bại | Có thể `running (unhealthy)` | Health status không tự thay thế vòng đời PID 1 |
| `docker exec` một lệnh `echo` trong container đang chạy | Container chính tiếp tục chạy | `docker exec` thêm tiến trình, không thay thế tiến trình chính |

**Câu hỏi ôn tập:**

1. Vì sao một container có thể `Exited (0)` dù không có lỗi?
2. `-d` và `--restart unless-stopped` giải quyết hai vấn đề khác nhau như thế nào?
3. Vì sao ứng dụng tự fork daemon rồi cho tiến trình cha thoát không phù hợp với cách container xác định vòng đời?
4. Khi nào cần `exec "$@"` trong entrypoint script?
5. Vì sao exit code `137` chưa đủ để kết luận OOM?
6. `--init` giúp gì và có khắc phục lỗi ứng dụng crash không?
7. Khi gặp `unhealthy` nhưng `running`, nên kiểm tra gì trước?

**Gợi ý đáp án:** (1) Tiến trình chính hoàn tất công việc thành công; (2) `-d` chỉ tách khỏi terminal, restart policy quyết định việc Docker có chạy lại container đã kết thúc; (3) tiến trình cha/PID 1 kết thúc kéo theo container dừng; (4) để shell được thay bằng ứng dụng và truyền tín hiệu/exit code tốt hơn; (5) `SIGKILL` có nhiều nguyên nhân; (6) chuyển tín hiệu và thu hồi con, không làm ứng dụng ngừng crash; (7) kiểm tra health check, endpoint, dependency, logs và tài nguyên dù PID 1 còn sống.

## Ghi nhớ

**Container là một cách đóng gói và quản lý vòng đời của tiến trình.** Image cung cấp chương trình và môi trường; Docker Engine chạy tiến trình chính theo `ENTRYPOINT`/`CMD` và ghi nhận container kết thúc khi tiến trình ấy hoàn tất. `-d` chỉ thay đổi cách tương tác với terminal; `restart` chỉ có thể **khởi động lại** sau khi container đã kết thúc; `HEALTHCHECK` báo tình trạng dịch vụ chứ không tự giữ tiến trình sống.

Khi xây dựng service với Dockerfile, BuildKit hoặc Compose, hãy chọn tiến trình foreground thích hợp, dùng exec form khi phù hợp, xử lý tín hiệu shutdown, quan sát log và exit code, và quản lý dữ liệu bằng volume hoặc hệ thống lưu trữ phù hợp. Đây là nền tảng để container vận hành dự đoán được, dễ xử lý lỗi và an toàn hơn khi triển khai nhiều môi trường.
