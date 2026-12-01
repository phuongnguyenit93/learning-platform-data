# ENTRYPOINT và cách phối hợp với CMD

Khi viết Dockerfile, nhiều người gặp câu hỏi: **chương trình nào sẽ chạy khi container khởi động, và người triển khai có thể thay đổi những tham số nào?** Hai chỉ thị `ENTRYPOINT` và `CMD` trả lời chính câu hỏi đó. Sự khác nhau tưởng nhỏ nhưng ảnh hưởng trực tiếp đến hành vi của `docker run`, Docker Compose, cách xử lý tín hiệu dừng và khả năng dùng lại một image cho nhiều môi trường.

Trong chương **Dockerfile** của module Docker về đóng gói và vận hành ứng dụng, bài này tập trung vào việc chọn tiến trình chính và giá trị mặc định khi khởi động container. Kiến thức được kết nối với Docker Engine, image, BuildKit, Compose, giới hạn tài nguyên và bảo mật: image phải có giao diện chạy rõ ràng, container nhận tín hiệu đúng và việc thay đổi cấu hình khi triển khai phải dự đoán được.

## 1. Ý tưởng cốt lõi: chương trình cố định, tham số mặc định

Một cách tư duy hiệu quả là:

- **`ENTRYPOINT`** xác định **chương trình/đường thực thi chính** mà container sẽ chạy.
- **`CMD`** cung cấp **lệnh mặc định** khi không có `ENTRYPOINT`, hoặc **các đối số mặc định** cho `ENTRYPOINT` khi kết hợp theo dạng phù hợp.

Ví dụ một ứng dụng tên `reporter` có CLI như sau:

~~~text
reporter --format json --limit 100
~~~

Ta có thể muốn image luôn chạy chương trình `reporter`, nhưng cho phép người vận hành thay `--format` hay `--limit` khi tạo container. Khi đó:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/reporter"]
CMD ["--format", "json", "--limit", "100"]
~~~

Kết quả dự kiến khi không truyền đối số khác:

~~~text
/usr/local/bin/reporter --format json --limit 100
~~~

Khi chạy:

~~~bash
docker run --rm reporter-image:1.0 --format csv --limit 20
~~~

Docker sử dụng **`ENTRYPOINT` giữ nguyên** và thay **toàn bộ `CMD` mặc định** bằng các đối số sau tên image. Kết quả dự kiến:

~~~text
/usr/local/bin/reporter --format csv --limit 20
~~~

Đây là điểm quan trọng: các đối số mới **thay thế toàn bộ danh sách `CMD` mặc định**, không tự nối thêm vào các đối số của `CMD` cũ. Các đối số nằm ngay trong `ENTRYPOINT` vẫn được giữ lại.

### 1.1. Docker Engine nhận gì khi tạo container?

Dockerfile cung cấp các trường cấu hình image. Khi thực hiện `docker run`, Docker CLI chuyển yêu cầu tạo container đến Docker Engine; Engine kết hợp cấu hình mặc định trong image với các tùy chọn được truyền lúc tạo container để chọn lệnh khởi chạy hiệu lực.

~~~mermaid
flowchart TD
    D["Dockerfile"] --> B["docker build / BuildKit"]
    B --> I["Image config<br/>Entrypoint + Cmd"]
    I --> R["docker run / Compose<br/>cấu hình lúc tạo container"]
    R --> C["Container config<br/>Entrypoint + Cmd hiệu lực"]
    C --> P["Tiến trình chính<br/>và các đối số argv"]
    P --> S["Tín hiệu dừng / exit code<br/>vòng đời container"]
~~~

Sau khi tạo container, thay Dockerfile hoặc build image mới **không làm thay đổi** cấu hình khởi chạy đã lưu trong container cũ. `docker restart` chỉ khởi động lại container đó với cấu hình hiện có. Muốn áp dụng thay đổi ENTRYPOINT/CMD từ image mới hoặc các tùy chọn chạy mới thì phải **tạo/tái tạo container**.

## 2. Phân biệt vai trò bằng bảng quyết định

| Cấu hình image | Khi không truyền lệnh/đối số cho `docker run` | Khi truyền đối số sau tên image |
|---|---|---|
| Chỉ `CMD ["python", "app.py"]` | Chạy `python app.py` | Danh sách lệnh/đối số mới **thay toàn bộ CMD** |
| `ENTRYPOINT ["python", "app.py"]` và `CMD ["--verbose"]` | Chạy `python app.py --verbose` | Giữ `python app.py`, thay `--verbose` bằng đối số mới |
| Chỉ `ENTRYPOINT ["/app/server"]` | Chạy `/app/server` | Đối số mới được **nối vào ENTRYPOINT** |
| `ENTRYPOINT` ở **shell form** | Chạy chuỗi lệnh qua shell theo định nghĩa Dockerfile | Các đối số CMD/`docker run` thường **không được chuyển thành tham số hữu ích cho chương trình chính** |
| Không có ENTRYPOINT/CMD hiệu lực | Không có lệnh mặc định để khởi chạy | Phải chỉ định lệnh lúc tạo container, nếu môi trường cho phép |

Với `ENTRYPOINT` kiểu exec và `CMD` kiểu exec, Docker ghép các danh sách đối số để tạo lệnh hiệu lực. Đây là tổ hợp dễ dự đoán và thường được khuyên dùng cho ứng dụng đóng gói thành một công cụ hoặc một dịch vụ chính.

**Lưu ý về kế thừa:** image nền có thể đã định nghĩa `ENTRYPOINT` hoặc `CMD`. Dockerfile con có thể thay các giá trị được kế thừa; khi thiết lập `ENTRYPOINT` mới, không nên giả định `CMD` cũ của image nền vẫn còn. Hãy khai báo `CMD` mong muốn một cách tường minh và kiểm tra cấu hình image cuối.

### 2.1. Dùng CMD độc lập khi nào?

Nếu image đóng vai trò môi trường chạy linh hoạt, chẳng hạn một image công cụ phát triển có lệnh mặc định mở shell, chỉ `CMD` có thể phù hợp:

~~~dockerfile
FROM alpine:3.21
CMD ["/bin/sh"]
~~~

~~~bash
docker run -it --rm flexible-shell:lab
docker run --rm flexible-shell:lab echo hello
~~~

Lệnh thứ hai **thay lệnh mặc định** `/bin/sh` bằng `echo hello`. Với image kiểu này, người dùng dễ chọn chương trình khác mà không cần `--entrypoint`.

Tên `flexible-shell:lab` chỉ là ví dụ; cần build image Dockerfile trên bằng `docker build -t flexible-shell:lab .` trước khi chạy.

### 2.2. Dùng ENTRYPOINT cùng CMD khi nào?

Nếu image được thiết kế như **một ứng dụng/công cụ cụ thể** mà người dùng chủ yếu cần thay tùy chọn, cách dùng này rõ ràng hơn:

~~~dockerfile
FROM alpine:3.21
ENTRYPOINT ["echo", "prefix:"]
CMD ["default-message"]
~~~

~~~bash
docker build -t greeting:lab .
docker run --rm greeting:lab
docker run --rm greeting:lab custom-message
~~~

Kết quả tương ứng:

~~~text
prefix: default-message
prefix: custom-message
~~~

Chuỗi `prefix:` nằm trong `ENTRYPOINT` nên vẫn giữ nguyên. Đối số `custom-message` thay `CMD ["default-message"]`. Bài lab nhỏ này giúp hiểu logic ghép mảng mà chưa cần mã ứng dụng.

## 3. Hai cách viết: exec form và shell form

Cả `ENTRYPOINT` và `CMD` đều có hai cú pháp quan trọng. Lựa chọn cú pháp tác động đến việc tách đối số, mở rộng biến môi trường, cây tiến trình và tín hiệu Docker gửi khi dừng container.

### 3.1. Exec form — dạng mảng JSON

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/main.py"]
CMD ["--mode", "serve", "--port", "8080"]
~~~

Mỗi phần tử là một chuỗi đối số, không phải đoạn shell cần được phân tích lại. Docker không tự chèn `/bin/sh -c` vào giữa ENTRYPOINT và ứng dụng. Điều này giúp:

- Giữ chính xác ranh giới của từng đối số, kể cả đối số có khoảng trắng.
- Giảm lỗi do shell expansion hoặc quoting không mong đợi.
- Tránh một lớp shell không cần thiết giữa Docker và tiến trình ứng dụng.
- Dễ xác định lệnh được thực thi và cách truyền tín hiệu dừng.

**Cú pháp JSON phải dùng dấu ngoặc kép** cho chuỗi, không dùng nháy đơn như trong Python:

~~~dockerfile
# Đúng
ENTRYPOINT ["python", "/app/main.py"]

# Sai cú pháp JSON của exec form
# ENTRYPOINT ['python', '/app/main.py']
~~~

Exec form không tự thực hiện **shell expansion**. Ví dụ:

~~~dockerfile
ENV GREETING=hello
ENTRYPOINT ["echo", "$GREETING"]
~~~

Ứng dụng `echo` nhận chuỗi **`$GREETING`** theo đúng nghĩa đen, không tự nhận giá trị `hello` từ shell. Nếu chương trình cần cấu hình bằng biến môi trường, tốt nhất để **chính ứng dụng đọc biến môi trường** hoặc dùng script khởi động rõ ràng khi thật sự cần thao tác shell.

### 3.2. Shell form — chuỗi lệnh qua shell

~~~dockerfile
CMD python /app/main.py --mode serve
~~~

Trên Linux, shell form thường được thực thi với `/bin/sh -c` (có thể chịu ảnh hưởng của chỉ thị `SHELL`). Nhờ vậy có thể dùng các cú pháp shell như:

~~~dockerfile
ENV APP_MODE=serve
CMD echo "Mode=$APP_MODE" && python /app/main.py
~~~

Tuy nhiên, shell form có những hệ quả:

- Tham số được diễn giải theo quy tắc shell, khiến quoting và ký tự đặc biệt quan trọng.
- Shell có thể trở thành PID 1 và tiến trình ứng dụng chỉ là con của shell; tùy shell/cấu trúc lệnh có thể có tối ưu `exec` nhưng không nên dựa vào giả định đó.
- Nếu shell không forward tín hiệu, ứng dụng có thể không nhận `SIGTERM` khi Docker dừng container.
- **Shell-form ENTRYPOINT** thường làm đối số từ `CMD` và từ sau tên image trong `docker run` không được chuyển đến ứng dụng theo mong muốn.

Đặc biệt tránh nhầm tổ hợp:

~~~dockerfile
ENTRYPOINT echo "server-starting" && python /app/main.py
CMD ["--port", "8080"]
~~~

Ở ví dụ này, `CMD ["--port", "8080"]` **không trở thành đối số của Python** theo mô hình ghép danh sách như exec form. Nếu cần một ứng dụng cố định với đối số tùy biến, hãy chuyển sang exec form.

### 3.3. CMD ở shell form khi có ENTRYPOINT exec form

Nếu viết:

~~~dockerfile
ENTRYPOINT ["python", "/app/main.py"]
CMD --mode serve
~~~

`CMD` shell form là một lệnh cần xử lý qua shell, **không phải** một mảng đối số thuần `["--mode", "serve"]`. Khi ghép với exec-form ENTRYPOINT, kết quả có thể khác dự định vì các thành phần dành cho shell được truyền vào chương trình.

Dạng đúng, dễ dự đoán, là:

~~~dockerfile
ENTRYPOINT ["python", "/app/main.py"]
CMD ["--mode", "serve"]
~~~

**Quy tắc thực hành:** khi `CMD` dùng để cung cấp *default arguments* cho `ENTRYPOINT`, đặt **cả hai ở exec form**.

## 4. Cơ chế ghi đè khi chạy container

Xét image sau:

~~~dockerfile
FROM alpine:3.21
ENTRYPOINT ["echo", "fixed"]
CMD ["default"]
~~~

Build với tên `entry-cmd:lab`:

~~~bash
docker build -t entry-cmd:lab .
~~~

Các lệnh sau giúp thấy rõ Docker quyết định đối số ở **thời điểm tạo container**:

| Lệnh | Lệnh hiệu lực (khái niệm) | Kết quả dự kiến |
|---|---|---|
| `docker run --rm entry-cmd:lab` | `echo fixed default` | `fixed default` |
| `docker run --rm entry-cmd:lab alpha beta` | `echo fixed alpha beta` | `fixed alpha beta` |
| `docker run --rm --entrypoint echo entry-cmd:lab hello` | `echo hello` | `hello` |
| `docker run --rm --entrypoint /bin/sh entry-cmd:lab -c "echo override"` | `/bin/sh -c "echo override"` | `override` |

Cú pháp lệnh Docker được phân tách thành:

~~~text
docker run [tùy chọn Docker] IMAGE [COMMAND] [ARG...]
~~~

Phần sau tên image sẽ thay `CMD` mặc định. Muốn thay cả chương trình `ENTRYPOINT`, sử dụng tùy chọn Docker `--entrypoint` **ở trước tên image**.

### 4.1. Điều gì xảy ra khi dùng `--entrypoint`?

`--entrypoint` ghi đè entrypoint định nghĩa trong image. Khi ghi đè bằng tùy chọn này, **CMD mặc định của image không được tự động giữ lại**. Vì vậy, phải cung cấp lệnh/đối số thích hợp sau tên image nếu lệnh thay thế cần chúng.

Ví dụ kiểm tra nhanh bên trong image có `/bin/sh`:

~~~bash
docker run --rm --entrypoint /bin/sh entry-cmd:lab -c 'printf "debug-ok\n"'
~~~

Đây là cách hữu ích để debug image mà entrypoint mặc định không chạy, nhưng không có nghĩa image đã thay đổi. Container được tạo theo entrypoint được chọn ở lần chạy này; chạy lại image không có `--entrypoint` vẫn dùng mặc định trong image.

### 4.2. `docker exec` không phải thay ENTRYPOINT

Khi container **đang chạy**, bạn có thể dùng:

~~~bash
docker exec <container-name> ps
~~~

Thay `<container-name>` bằng tên thật. `docker exec` khởi tạo **tiến trình bổ sung** bên trong container đang chạy; nó **không thay PID 1, ENTRYPOINT hay CMD đã dùng để tạo container**.

Khác biệt rất quan trọng:

- `docker run --entrypoint ...`: chọn tiến trình chính khi **tạo container mới**.
- `docker exec ...`: chạy lệnh bổ sung trong **container có sẵn đang chạy**.
- `docker restart ...`: dừng và chạy lại **container cũ**, với entrypoint/cmd đã lưu trong cấu hình tạo container.

## 5. PID 1, vòng đời container và tín hiệu dừng

Tiến trình chính của container thường làm **PID 1 trong PID namespace của container** nếu không có init/wrapper đứng trước. Khi Docker Engine dừng container bằng `docker stop`, Engine gửi **stop signal** đến tiến trình chính (mặc định thường là `SIGTERM`), chờ một khoảng grace period rồi dùng `SIGKILL` nếu tiến trình chưa kết thúc.

Do đó lựa chọn ENTRYPOINT không chỉ quyết định **lệnh nào chạy**, mà còn ảnh hưởng **tín hiệu đi đến đâu**.

~~~mermaid
flowchart TD
    D["docker stop container"] --> P{"PID 1 là ai?"}
    P -->|"Exec ENTRYPOINT"| A["Ứng dụng làm PID 1"]
    P -->|"Shell wrapper"| SH["/bin/sh làm PID 1"]
    P -->|"Docker --init / Compose init"| IN["Init nhỏ làm PID 1"]
    A --> H["Ứng dụng cần xử lý SIGTERM"]
    SH --> F["Shell phải forward signal hoặc exec"]
    IN --> FW["Init forward signal và reap orphan"]
    FW --> H
    F --> H
~~~

### 5.1. Tại sao exec form thường được ưu tiên?

Với:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/server.py"]
~~~

Docker thực thi trực tiếp Python thay vì bao bằng một shell do shell form tạo. Nếu không dùng init riêng, tiến trình Python có thể làm PID 1 và nhận trực tiếp stop signal.

Tuy vậy, PID 1 trên Linux có **cách xử lý đặc biệt với các tín hiệu có hành động mặc định kết thúc tiến trình**. Không được mặc định rằng một ứng dụng tự dừng mềm chỉ vì chạy trực tiếp làm PID 1. Ứng dụng cần **cài đặt handler/logic shutdown đúng**, đặc biệt khi cần đóng kết nối, flush dữ liệu và xử lý tiến trình con.

### 5.2. Entrypoint script và `exec "$@"`

Nhiều ứng dụng cần một bước chuẩn bị trước khi chạy, ví dụ kiểm tra cấu hình, tạo thư mục tạm hoặc thay quyền của các file phù hợp. Có thể viết script entrypoint:

~~~sh
#!/bin/sh
set -eu

# Chuẩn bị môi trường tối thiểu, không đưa bí mật vào log
umask 077

# Thay tiến trình shell bằng chương trình nhận từ CMD
exec "$@"
~~~

Và Dockerfile tương ứng:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py .
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py", "--mode", "serve"]
~~~

`exec "$@"` thay shell hiện tại bằng chương trình và đối số do `CMD` hoặc lệnh lúc tạo container cung cấp. Nó giữ vị trí PID đang có, tránh việc shell wrapper tiếp tục đứng giữa Docker và ứng dụng.

**Phân biệt hai mẫu Dockerfile:**

| Kiểu | ENTRYPOINT | CMD | Dùng khi |
|---|---|---|---|
| **Cố định executable** | `["python", "-u", "/app/app.py"]` | `["--mode", "serve"]` | Người dùng chủ yếu ghi đè **tùy chọn** của một ứng dụng |
| **Script chuẩn bị rồi exec một command** | `["/usr/local/bin/entrypoint.sh"]` | `["python", "-u", "/app/app.py", "--mode", "serve"]` | Người dùng có thể thay **toàn bộ lệnh** sau khi chạy bước chuẩn bị |

Trong mẫu thứ hai, nếu chạy `docker run image --mode check`, script sẽ thử `exec --mode check` và thất bại vì `--mode` không phải chương trình. Muốn thay cách chạy, phải truyền **toàn bộ lệnh**, ví dụ `docker run image python -u /app/app.py --mode check`, hoặc thay đổi thiết kế script để nó tự ghép các tùy chọn vào executable.

### 5.3. Có nên dùng init nhỏ không?

Nếu ứng dụng sinh nhiều tiến trình con, cần cân nhắc trách nhiệm reap zombie/orphan. Docker hỗ trợ:

~~~bash
docker run --init --rm your-app-image:1.0
~~~

Docker thêm **init nhỏ** (thường Tini) làm PID 1, chạy ứng dụng ở dưới và giúp forward tín hiệu/thu gom tiến trình mồ côi được nhận nuôi. Trong Compose dùng `init: true`.

Init nhỏ không tự sửa mọi shell wrapper: nếu init chuyển tín hiệu đến shell mà shell không forward cho ứng dụng thật, shutdown vẫn có thể không như mong muốn. Init cũng không thể tự `wait` thay cho một cha còn sống đang bỏ quên tiến trình con của chính nó.

Để dừng có trật tự, nên kết hợp **exec form hoặc wrapper với `exec`**, signal handler của ứng dụng, stop grace period phù hợp, và init nếu ứng dụng có nhu cầu quản lý orphan.

## 6. Thực hành xuyên suốt: một image Python có mặc định nhưng cho đổi tham số

Bài thực hành này minh họa đầy đủ `ENTRYPOINT` + `CMD`: mặc định chạy dịch vụ HTTP, khi cần có thể kiểm tra nhanh bằng `--mode check` mà **không sửa image**.

**Chuẩn bị:** Docker Engine chạy Linux containers, Docker CLI, cổng 8080 của máy host còn trống. Tạo thư mục mới `entry-cmd-demo` chứa ba file:

~~~text
entry-cmd-demo/
├── Dockerfile
├── app.py
└── compose.yaml   # tạo ở mục 7
~~~

Không cần tải thêm thư viện Python bên ngoài; ví dụ dùng thư viện chuẩn.

### 6.1. File `app.py`

~~~python
import argparse
import os
import signal
from http.server import BaseHTTPRequestHandler, HTTPServer

parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=["serve", "check"], default="serve")
parser.add_argument("--port", type=int, default=8080)
parser.add_argument("--message", default="hello-from-container")
args = parser.parse_args()

print(
    f"startup pid={os.getpid()} mode={args.mode} message={args.message}",
    flush=True,
)

if args.mode == "check":
    print("config-check-ok", flush=True)
    raise SystemExit(0)

stopping = False


def handle_stop(signum, _frame):
    global stopping
    print(f"received={signal.Signals(signum).name}", flush=True)
    stopping = True


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = (args.message + "\n").encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


signal.signal(signal.SIGTERM, handle_stop)
signal.signal(signal.SIGINT, handle_stop)

server = HTTPServer(("0.0.0.0", args.port), Handler)
server.timeout = 0.5
print(f"listening=0.0.0.0:{args.port}", flush=True)

while not stopping:
    server.handle_request()

server.server_close()
print("graceful-shutdown-complete", flush=True)
~~~

Script có hai mode: `serve` mở HTTP server và `check` thoát ngay sau khi xác nhận tham số. Trình xử lý `SIGTERM` chỉ đặt cờ; vòng lặp `handle_request()` có timeout để chương trình rời vòng lặp và đóng socket mà không cần gọi `server.shutdown()` trong signal handler.

### 6.2. File `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

# Ứng dụng chỉ cần đọc code và bind cổng 8080
USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--mode", "serve", "--port", "8080"]
~~~

Ý nghĩa các dòng cuối:

- `ENTRYPOINT` xác định **Python + đường dẫn script** là executable chính; `-u` giúp stdout/stderr không bị buffer thông thường của Python.
- `CMD` cho default args `--mode serve --port 8080`. Chúng được nối vào cuối ENTRYPOINT khi tạo container.
- `USER` chạy ứng dụng bằng UID/GID không phải root. Port 8080 không yêu cầu root trong cấu hình Linux phổ biến.
- `EXPOSE` chỉ mô tả cổng mà ứng dụng dự kiến nghe; nó **không tự publish cổng ra host**.
- `COPY` đưa mã vào image, còn BuildKit xử lý build/cache tương ứng với Dockerfile và build context.

### 6.3. Build và xem cấu hình image

Trong thư mục `entry-cmd-demo`:

~~~bash
docker build -t entry-cmd-demo:1.0 .
docker image inspect entry-cmd-demo:1.0 --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}'
~~~

Kết quả có cấu trúc tương tự:

~~~text
entrypoint=["python","-u","/app/app.py"] cmd=["--mode","serve","--port","8080"]
~~~

Chú ý `docker image inspect` thể hiện **mặc định của image**. Nếu muốn biết container cụ thể được tạo với cấu hình hiệu lực nào, dùng `docker inspect` trên container đó.

### 6.4. Dùng mặc định CMD để chạy HTTP

~~~bash
docker run -d \
  --name entry-cmd-web \
  -p 127.0.0.1:8080:8080 \
  entry-cmd-demo:1.0
docker ps --filter name=entry-cmd-web
docker logs --tail 20 entry-cmd-web
curl http://127.0.0.1:8080/
~~~

Với PowerShell, có thể nhập `docker run -d --name entry-cmd-web -p 127.0.0.1:8080:8080 entry-cmd-demo:1.0` trong **một dòng** và dùng `curl.exe http://127.0.0.1:8080/` để tránh khác biệt alias.

Kết quả HTTP dự kiến:

~~~text
hello-from-container
~~~

Container đang chạy Python với `--mode serve --port 8080` do CMD mặc định cung cấp.

Dừng có trật tự và kiểm tra log:

~~~bash
docker stop -t 10 entry-cmd-web
docker logs --tail 20 entry-cmd-web
docker inspect entry-cmd-web --format 'exit={{.State.ExitCode}}'
docker rm entry-cmd-web
~~~

Log dự kiến có `received=SIGTERM` và `graceful-shutdown-complete`. Điều này chứng minh việc chọn exec-form ENTRYPOINT cho ứng dụng có xử lý tín hiệu giúp Docker stop hoạt động đúng như dự định.

### 6.5. Thay toàn bộ CMD bằng đối số mới

Không cần build image mới. Chạy:

~~~bash
docker run --rm entry-cmd-demo:1.0 --mode check
~~~

Kết quả dự kiến:

~~~text
startup pid=1 mode=check message=hello-from-container
config-check-ok
~~~

Danh sách `--mode check` **thay `CMD ["--mode", "serve", "--port", "8080"]`**, còn `ENTRYPOINT ["python","-u","/app/app.py"]` giữ nguyên. Script dùng giá trị mặc định trong `argparse` cho những tham số không được truyền, chẳng hạn `--port`; đó là mặc định **do ứng dụng** cung cấp, không phải Docker tự giữ lại một phần CMD.

Có thể tùy biến tiếp:

~~~bash
docker run --rm entry-cmd-demo:1.0 --mode check --message "preflight-accepted"
~~~

### 6.6. Ghi đè cả ENTRYPOINT để kiểm tra môi trường

~~~bash
docker run --rm --entrypoint python entry-cmd-demo:1.0 --version
docker run --rm --entrypoint /bin/sh entry-cmd-demo:1.0 -c 'id && ls -l /app'
~~~

Ví dụ đầu tiên thay executable bằng `python`, ví dụ thứ hai mở shell trong một container ngắn để kiểm tra user và file đã copy. Image gốc vẫn giữ ENTRYPOINT/CMD đã build; `--entrypoint` chỉ ảnh hưởng container được tạo trong lần chạy này.

Khi debug image không có shell, lệnh `--entrypoint /bin/sh` sẽ thất bại nếu `/bin/sh` không tồn tại. Đó là đặc điểm thường gặp ở image distroless hoặc image tối giản; cần chọn công cụ debug phù hợp thay vì giả định mọi image đều có shell.

## 7. Kết hợp với Docker Compose

Compose cho phép khai báo hành vi khi tạo container theo service. Hai trường tương ứng là:

- **`entrypoint`:** ghi đè ENTRYPOINT của image nếu được khai báo khác `null`.
- **`command`:** ghi đè CMD của image nếu được khai báo khác `null`.

File `compose.yaml` trong thư mục lab:

~~~yaml
services:
  web:
    build:
      context: .
    image: entry-cmd-demo:1.0
    command:
      - --mode
      - serve
      - --port
      - "8080"
      - --message
      - "hello-from-compose"
    ports:
      - "127.0.0.1:8080:8080"
    init: true
    stop_grace_period: 15s
    restart: unless-stopped
~~~

Vì service **không khai báo `entrypoint`**, Compose dùng ENTRYPOINT từ image. Trường `command` thay CMD mặc định và truyền đối số mới vào Python.

- `init: true` yêu cầu Docker chạy một init nhỏ làm PID 1 để forward tín hiệu và thu gom orphan. Khi đó Python **không còn là PID 1**, dù vẫn là ứng dụng chính.
- `stop_grace_period: 15s` cho ứng dụng thời gian dừng trước khi bị ép dừng.
- `restart: unless-stopped` đặt restart policy cho container; không tự rebuild image hoặc tự áp dụng mã nguồn mới.
- `ports` chỉ publish cổng HTTP trên loopback của host.

Thực hiện:

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail 20 web
curl http://127.0.0.1:8080/
~~~

Kết quả HTTP dự kiến:

~~~text
hello-from-compose
~~~

Bạn có thể tạo container chạy lệnh check thông qua Compose mà vẫn giữ ENTRYPOINT của image:

~~~bash
docker compose run --rm web --mode check
~~~

Với `docker compose run`, lệnh sau tên service ghi đè command mặc định của service cho lần chạy đó; thường **không tự publish service ports** nếu không dùng `--service-ports`. Điều này phù hợp cho tác vụ kiểm tra hoặc migration chạy một lần.

### 7.1. Khi nào cần ghi đè `entrypoint` trong Compose?

Ví dụ bạn muốn service sử dụng một executable khác có sẵn trong image:

~~~yaml
services:
  debug:
    image: entry-cmd-demo:1.0
    entrypoint: ["python", "--version"]
~~~

Compose khi có `entrypoint` khác `null` sẽ không giữ CMD mặc định của image như một nhóm đối số phải dùng kèm. Vì vậy, cấu hình trên chỉ in phiên bản Python rồi container kết thúc. Nếu executable mới cần đối số, hãy khai báo `command` tường minh.

Đây là ví dụ riêng về service `debug`, **không phải khối cần chèn vào service `web` đang chạy**.

### 7.2. Tránh nhầm `command` với shell script

Compose `command` dạng chuỗi **không được tự động chạy trong shell theo cách shell-form CMD của Dockerfile thực hiện**. Nếu có yêu cầu dùng shell features như `&&`, pipe hoặc biến môi trường shell, phải chủ động yêu cầu shell, ví dụ:

~~~yaml
services:
  tool:
    image: alpine:3.21
    command: ["/bin/sh", "-c", "echo start && echo done"]
~~~

Cú pháp shell cần được thiết kế cẩn thận khi tham số có nguồn không tin cậy. Với một ứng dụng bình thường, ưu tiên dùng **exec-form list** và chuyển logic xử lý vào chính ứng dụng hoặc script kiểm soát được.

### 7.3. Thay command rồi restart có đủ không?

Không. `docker compose restart web` thường chỉ khởi động lại container hiện tại với cấu hình **đã tạo**. Nếu sửa `command`, `entrypoint`, image tag hoặc Dockerfile, hãy thực hiện quy trình **recreate** bằng `docker compose up -d --build` và xác minh container/image hiệu lực.

Sau lab:

~~~bash
docker compose down
~~~

Không dùng `docker compose down --volumes` tùy tiện khi service có dữ liệu bền vững; thao tác dọn container và volume có tác động khác nhau.

## 8. Nhìn lệnh thực tế bằng docker inspect

Đọc Dockerfile chưa đủ để biết một container hiện có được tạo theo cấu hình nào. Image có thể kế thừa chỉ thị từ base, còn Docker CLI/Compose có thể ghi đè từng trường khi tạo container.

Các lệnh hữu ích:

~~~bash
docker image inspect entry-cmd-demo:1.0 --format '{{json .Config.Entrypoint}}'
docker image inspect entry-cmd-demo:1.0 --format '{{json .Config.Cmd}}'
docker ps -a
docker inspect <container-name> --format '{{json .Config.Entrypoint}}'
docker inspect <container-name> --format '{{json .Config.Cmd}}'
docker inspect <container-name> --format '{{.Path}} {{json .Args}}'
~~~

Thay `<container-name>` bằng tên/ID container thật. Trường `.Path` và `.Args` là thông tin lệnh Docker lưu cho container, rất hữu ích khi hỏi: “Vì sao container này lại chạy chương trình khác dự tính?”

Cần phân biệt:

| Nơi kiểm tra | Trả lời câu hỏi |
|---|---|
| `docker image inspect ... .Config.Entrypoint` | Mặc định ENTRYPOINT được ghi trong **image** là gì? |
| `docker image inspect ... .Config.Cmd` | Mặc định CMD của **image** là gì? |
| `docker inspect container ... .Config.Entrypoint` | Container cụ thể nhận ENTRYPOINT hiệu lực nào lúc được tạo? |
| `docker inspect container ... .Config.Cmd` | Container cụ thể nhận danh sách CMD/đối số nào? |
| `docker inspect container ... .Path/.Args` | Lệnh được Engine ghi nhận để khởi động container là gì? |
| `docker top <container>` | Cây/nhóm tiến trình **đang chạy** trong container có gì? |

Trong môi trường có shell wrapper, ứng dụng có thể sinh thêm tiến trình con. Vì vậy cần phối hợp `docker top`, log ứng dụng và inspect khi chẩn đoán tín hiệu hoặc hành vi shutdown.

## 9. Nguyên tắc thiết kế ENTRYPOINT/CMD cho image triển khai

### 9.1. Một image có giao diện dòng lệnh rõ ràng

Với CLI tool, cách thường phù hợp là:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/report-generator"]
CMD ["--format", "json"]
~~~

Người dùng chỉ thay tham số:

~~~bash
docker run --rm report-image:1.0 --format csv
~~~

Với image dùng để chạy **nhiều lệnh khác nhau**, chỉ CMD hoặc một wrapper có `exec "$@"` có thể phù hợp hơn. Chọn một kiểu nhất quán để người triển khai không phải đoán liệu đối số sau tên image là “flag” hay “lệnh mới”.

### 9.2. Quy trình shutdown và PID 1 phải được kiểm chứng

Image cần hoạt động tốt với `docker stop`, hệ thống giám sát và Compose. Kiểm tra:

1. Tiến trình chính có thực sự nhận stop signal không?
2. Ứng dụng có hoàn tất request, flush dữ liệu và đóng kết nối trong grace period không?
3. Nếu có shell wrapper, nó có dùng `exec` hoặc forward tín hiệu đúng cách không?
4. Nếu sinh worker/subprocess, tiến trình cha có reap child và xử lý orphan thích hợp không?
5. Exit code có phản ánh trạng thái thành công/thất bại để Docker và hệ thống điều phối nhận biết không?

Đừng chỉ thấy container chuyển sang `Exited` rồi kết luận đã dừng mềm. Log và exit status mới giúp phân biệt shutdown có chủ đích với việc bị `SIGKILL` sau timeout.

### 9.3. Bảo mật và bảo vệ chuỗi cung ứng

ENTRYPOINT/CMD quyết định code được thực thi khi tạo container. Cần lưu ý:

- **Pin phiên bản image/dependency** và xác minh nguồn trong chuỗi build; bản vá trong image mới chỉ áp dụng sau khi triển khai container mới.
- **Giảm đặc quyền:** chạy bằng user không phải root khi có thể; tránh yêu cầu `--privileged` hoặc mount Docker socket chỉ để entrypoint thực hiện thao tác chuẩn bị.
- **Không đưa secrets vào đối số dòng lệnh:** đối số có thể xuất hiện trong metadata inspect, process list hoặc log. Dùng cơ chế cấp secret phù hợp thay vì đưa password/token vào CMD/ENTRYPOINT.
- **Tránh shell injection:** khi dùng `sh -c` hoặc `eval`, không ghép trực tiếp dữ liệu do người dùng kiểm soát vào chuỗi lệnh.
- **Hạn chế tác dụng phụ khi khởi động:** entrypoint không nên chạy migration phá dữ liệu ở mọi lần restart nếu không có thiết kế đồng bộ/rollback rõ ràng.
- **Không ghi dữ liệu quan trọng vào writable layer** mà kỳ vọng nó sống qua việc tạo lại container. Dùng volume hoặc dịch vụ dữ liệu phù hợp, kèm backup.
- **Log ra stdout/stderr** và dùng chính sách logging driver/rotation; các bước chuẩn bị nhạy cảm không nên in secrets.

Những quyết định trên giúp Dockerfile có thể xây bằng BuildKit, kiểm tra image qua CI/CD và triển khai nhất quán bằng Docker Compose hay các nền tảng vận hành khác.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| Chạy `docker run image --flag` báo “executable file not found” | Image chỉ dùng CMD và đối số mới thay toàn bộ CMD, khiến `--flag` bị coi là lệnh | Xem `docker image inspect`; thêm ENTRYPOINT cố định hoặc truyền đầy đủ executable |
| Truyền `--port 8081` nhưng app vẫn dùng cổng cũ | Shell-form ENTRYPOINT bỏ qua đối số, hoặc ứng dụng không xử lý flag | Kiểm tra ENTRYPOINT/CMD hiệu lực, đổi sang exec form và xác nhận parser |
| Dockerfile có `CMD ["--flag"]` nhưng container chạy shell bất ngờ | ENTRYPOINT/CMD dùng lẫn exec và shell form | Khai báo cả ENTRYPOINT và CMD ở exec form khi CMD là tham số |
| Container không dừng sau `docker stop` | Shell wrapper không forward SIGTERM, ứng dụng không xử lý tín hiệu hoặc timeout quá ngắn | `docker top`, `docker logs`, inspect Path/Args; dùng `exec "$@"` và handler phù hợp |
| `docker run --entrypoint ...` vẫn lỗi vì thiếu đối số | CMD mặc định không còn được giữ như mong đợi khi override entrypoint | Truyền đầy đủ đối số sau tên image |
| `docker exec` thấy chương trình khác nhưng restart không đổi | `docker exec` chỉ chạy một tiến trình phụ | Tạo container mới với ENTRYPOINT/CMD đúng |
| Sửa Dockerfile CMD nhưng `docker restart` vẫn chạy lệnh cũ | Container giữ cấu hình khi được tạo; image rebuild không cập nhật container | Build lại và tái tạo container; kiểm tra image ID và Config |
| Đổi `command` Compose nhưng container vẫn giữ tham số trước | Chỉ chạy `docker compose restart` | `docker compose config` rồi `docker compose up -d` |
| Script entrypoint báo `permission denied` | Thiếu executable bit hoặc permission phù hợp | Kiểm tra `COPY`, `chmod +x`, `USER` và quyền file |
| Script báo `/bin/sh^M` hoặc không chạy trên Linux | File shell script dùng CRLF/shebang sai | Chuyển file sang LF, xác nhận interpreter tồn tại trong image |
| `exec "$@"` báo không có lệnh | CMD trống, hoặc chỉ truyền flag khi wrapper mong full command | Khai báo CMD gồm executable và tham số; đối chiếu mẫu ở mục 5 |
| Biến `$APP_VAR` không được mở rộng | Exec form không tự chạy qua shell | Cho ứng dụng đọc environment hoặc dùng wrapper phù hợp |
| Chạy `--entrypoint /bin/sh` trên image tối giản thất bại | Image không chứa shell | Dùng phương án debug phù hợp với image, tránh giả định shell có sẵn |
| CMD bị thay đổi ngoài dự kiến khi dùng Dockerfile nhiều stage | Giá trị ở stage/image cuối hoặc từ image nền khác với dự định | Inspect image cuối; khai báo ENTRYPOINT/CMD rõ ràng trong final stage |

### 10.1. Chuỗi kiểm tra khi “container chạy sai lệnh”

Thực hiện theo thứ tự:

1. **Xem image config:** `docker image inspect IMAGE --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'`.
2. **Xem container config:** `docker inspect CONTAINER --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'`.
3. **Xem tiến trình thật:** `docker top CONTAINER` (nếu container đang chạy) và `docker logs CONTAINER`.
4. **Đối chiếu nơi ghi đè:** các đối số sau tên image trong `docker run`, `--entrypoint`, hoặc `command`/`entrypoint` trong Compose.
5. **Phân biệt build với deploy:** xác định image ID mà container dùng; nếu cần áp dụng image mới, tái tạo container thay vì chỉ restart.
6. **Kiểm chứng tín hiệu và exit:** thử dừng mềm có grace period phù hợp, kiểm tra log shutdown và mã thoát.

Cách kiểm tra này thường khoanh được nguyên nhân mà không phải xóa volume, sửa ngẫu nhiên Dockerfile hoặc chạy lại dự án liên tục.

## 11. Bài tập tổng hợp và tiêu chí hoàn thành

**Tình huống:** một nhóm phát hành image chứa ứng dụng xử lý báo cáo. Theo mặc định, container phải chạy HTTP server; khi CI/CD cần kiểm tra cấu hình, cùng image phải chạy chế độ `check` và kết thúc với exit code 0. Ở production, Compose phải thay nội dung thông báo và cấu hình thời gian dừng mềm. Nhóm phát hiện `docker restart` không áp dụng sửa đổi `CMD` mới và có lần container bị ép dừng trước khi đóng kết nối.

Hãy tự thực hiện và giải thích các kết quả:

| Minh chứng | Điều cần giải thích |
|---|---|
| Dockerfile có exec-form ENTRYPOINT và CMD mặc định | Phần nào là executable cố định, phần nào là default arguments? |
| `docker image inspect` hiển thị Entrypoint và Cmd | Hai trường là metadata của image như thế nào? |
| `docker run --rm image --mode check` | Vì sao `--mode check` thay toàn bộ CMD nhưng giữ ENTRYPOINT? |
| `docker run --entrypoint python image --version` | Vì sao CMD mặc định không còn tự được truyền? |
| Container HTTP nhận `docker stop` và ghi cleanup log | PID 1, SIGTERM, grace period hoạt động ra sao? |
| Compose dùng `command` thay đối số, `init: true` | Vì sao không cần ghi đè ENTRYPOINT, và ai làm PID 1? |
| Kết quả trước/sau `docker compose up -d --build` | Vì sao phải tạo lại container khi cấu hình/image đổi? |
| Bản giải thích lựa chọn shell wrapper hoặc exec form | Khi nào cần `exec "$@"`, khi nào không cần shell? |
| Danh sách biện pháp bảo mật | Vì sao không đưa token vào CMD, và vì sao cần user không phải root? |

**Tự kiểm tra nhanh:**

- **ENTRYPOINT và CMD đều có mặt ở exec form thì Docker chạy gì?** Ghép mảng ENTRYPOINT với mảng CMD để tạo lệnh cùng đối số mặc định.
- **Đối số sau tên image trong `docker run` ghi đè gì?** Ghi đè toàn bộ CMD mặc định, vẫn giữ ENTRYPOINT nếu không dùng `--entrypoint`.
- **Muốn thay executable chính thì dùng gì?** `docker run --entrypoint ...`, hoặc `entrypoint` trong Compose; kiểm tra lại CMD/command cần truyền.
- **Vì sao shell-form ENTRYPOINT dễ gây lỗi stop?** Shell có thể đứng ở PID 1 và không forward SIGTERM đến ứng dụng chính.
- **Vì sao `exec "$@"` hữu ích?** Nó thay shell wrapper bằng chương trình cần chạy, giữ đúng ranh giới đối số và tránh một tiến trình bao ngoài không cần thiết.
- **Bật `init: true` có tự sửa mọi vấn đề signal không?** Không. Init nhỏ forward tín hiệu/reap orphan trong phạm vi nó quản lý; script và ứng dụng vẫn phải xử lý đúng.
- **Tại sao sửa CMD trong Dockerfile rồi restart không có tác dụng?** Container cũ giữ image ID và cấu hình đã chọn khi tạo; phải build/deploy rồi tái tạo container.
- **Vì sao không lưu secrets trong CMD/ENTRYPOINT?** Command và args có thể bị lộ qua metadata, công cụ quan sát tiến trình và log.

Khi giải thích được **ai là executable chính, đối số mặc định đến từ đâu, phần nào có thể ghi đè khi tạo container và PID 1 nhận tín hiệu như thế nào**, bạn đã hiểu cách phối hợp ENTRYPOINT với CMD. Từ nền tảng này, Dockerfile có thể đóng gói ứng dụng với giao diện chạy ổn định; BuildKit tạo artifact có thể kiểm chứng, còn Docker Compose và hệ thống vận hành có thể thay tham số, giám sát và dừng dịch vụ theo cách dự đoán được.
