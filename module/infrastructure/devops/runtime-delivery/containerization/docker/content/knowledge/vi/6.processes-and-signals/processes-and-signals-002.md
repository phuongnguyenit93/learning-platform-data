# Dạng exec và dạng shell khi khởi chạy tiến trình

## 1. Vì sao hai dạng khởi chạy tạo ra hành vi khác nhau?

Mỗi container Linux cần một chương trình làm **tiến trình chính**. Docker Engine lấy cấu hình trong image, kết hợp các tùy chọn của `docker run` và yêu cầu runtime tạo tiến trình. Cách Dockerfile biểu diễn lệnh khởi chạy ảnh hưởng đến executable, danh sách đối số, cơ chế mở rộng biến môi trường, cây tiến trình và cách ứng dụng nhận tín hiệu khi dừng.

Dockerfile có hai dạng thường gặp cho `CMD` và `ENTRYPOINT`:

- **Exec form:** mảng JSON, ví dụ `ENTRYPOINT ["python", "-u", "/app/app.py"]`. Docker truyền các phần tử cho executable mà **không tự khởi chạy shell**.
- **Shell form:** một chuỗi lệnh, ví dụ `ENTRYPOINT python -u /app/app.py`. Với Linux image, lệnh được xử lý qua shell mặc định, thường là `/bin/sh -c`.

Hai cách viết có thể đều khởi chạy được Python, nhưng shell form có thể tạo thêm một shell làm PID 1; shell có thể không chuyển tiếp tín hiệu dừng cho ứng dụng con. Exec form không tự thực hiện các tính năng như `$VAR`, `&&` hoặc redirect `>`. Điều này đặc biệt quan trọng trong ứng dụng phục vụ liên tục, worker xử lý job và triển khai có yêu cầu graceful shutdown.

```mermaid
flowchart TD
    A["Docker Engine đọc ENTRYPOINT và CMD"] --> B{"Cú pháp?"}
    B -->|Exec form| C["Executable + danh sách argv"]
    B -->|Shell form| D["Shell phân tích chuỗi lệnh"]
    C --> E["Tiến trình chính trong container"]
    D --> F["Shell có thể tạo tiến trình ứng dụng con"]
    F --> E
    E --> G["Nhận tín hiệu, thoát, trả exit code"]
```

**Phạm vi:** Ví dụ trong bài dùng Linux container. Trên Docker Desktop Windows/macOS, các Linux container vẫn chạy trong môi trường có kernel Linux; còn Windows container có shell, cơ chế tiến trình và xử lý tín hiệu khác.

## 2. Exec form: chương trình và đối số được phân định rõ

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--port", "8080"]
```

Nếu không có override lúc chạy, chương trình nhận:

```text
argv[0] = "python"
argv[1] = "-u"
argv[2] = "/app/app.py"
argv[3] = "--port"
argv[4] = "8080"
```

Trong trường hợp này, Python được chạy trực tiếp theo yêu cầu Docker; `--port` và `8080` là hai đối số mà ứng dụng phải hiểu. Docker **không tự phân tích thêm** nội dung đối số theo cú pháp shell.

### 2.1. Exec form yêu cầu mảng JSON hợp lệ

```dockerfile
# Đúng: các thành phần là chuỗi JSON có dấu nháy kép.
CMD ["echo", "Xin chao Docker"]

# Không phải dạng JSON hợp lệ:
# CMD ['echo', 'Xin chao Docker']

# Sai ý định: toàn bộ chuỗi bên dưới trở thành tên executable.
# CMD ["python app.py --port 8080"]
```

Ví dụ `["echo", "Xin chao Docker"]` truyền một đối số có khoảng trắng cho `echo`. Nếu gộp nhiều từ trong phần tử đầu, Docker không tự tách phần tử đó thành executable và các tham số.

### 2.2. Exec form không tự mở rộng biến môi trường

```dockerfile
ENV PORT=8080
CMD ["echo", "$PORT"]
```

Đối số `"$PORT"` được chuyển nguyên văn cho `echo`. Không có shell tự thực hiện mở rộng biến tại runtime, vì thế ví dụ thường in `$PORT` chứ không in `8080`.

Cách rõ ràng nhất là để ứng dụng đọc biến:

```python
import os

port = int(os.environ.get("PORT", "8080"))
```

Khi thật sự cần shell expansion, có thể **gọi shell tường minh** trong exec form:

```dockerfile
CMD ["/bin/sh", "-c", "echo \"PORT=$PORT\"; exec python /app/app.py --port \"$PORT\""]
```

Ví dụ giả định ứng dụng hỗ trợ `--port` và image có `/bin/sh`. Shell sẽ đọc biến `PORT`, rồi `exec` thay shell bằng Python; như vậy ứng dụng trở thành tiến trình chính sau bước mở rộng.

## 3. Shell form: shell xử lý chuỗi lệnh

```dockerfile
CMD echo "hello" && date
```

Trên Linux image, dạng này thường tương đương:

```text
/bin/sh -c 'echo "hello" && date'
```

Shell chịu trách nhiệm về dấu nháy, mở rộng `$VAR`, glob `*.log`, pipeline `|`, nối lệnh `&&` và chuyển hướng `>`.

| Đặc tính | Exec form | Shell form |
|---|---|---|
| Khai báo | `["python", "app.py"]` | `python app.py` |
| Shell tự động | Không | Thường dùng `/bin/sh -c` trên Linux |
| Ranh giới đối số | Theo từng phần tử mảng JSON | Theo quy tắc parsing và quoting của shell |
| Mở rộng biến `$PORT` | Không tự mở rộng | Có, nếu dùng cú pháp shell phù hợp |
| Pipeline/redirect | Không tự xử lý | Shell xử lý |
| PID 1 | Executable thường là tiến trình chính nếu không dùng init | Shell có thể là PID 1 và tạo tiến trình con |
| Truyền tín hiệu dừng | Có thể gửi trực tiếp đến executable | Phụ thuộc cách shell chạy/chuyển tiếp tín hiệu |
| Ghép runtime args với ENTRYPOINT | Exec-form ENTRYPOINT hỗ trợ | Shell-form ENTRYPOINT không ghép theo cách này |

Một số shell tối ưu lệnh cuối bằng cách tự thay mình bằng executable. Vì vậy **không nên giả định** mọi shell form luôn tạo thêm đúng một process; hãy kiểm tra bằng `docker top`. Nếu cần hành vi dự đoán được, chọn exec form hoặc dùng `exec` tường minh.

### 3.1. Shell trong image khác shell trên host

Dù gõ `docker build` trong PowerShell, shell-form `CMD` và `ENTRYPOINT` của Linux image vẫn thường dùng `/bin/sh -c`. Shell trên host chỉ phân tích dòng lệnh Docker CLI trước khi gửi yêu cầu cho daemon.

Dockerfile có chỉ thị `SHELL` để thay shell mặc định cho các chỉ thị shell form phía sau:

```dockerfile
# Chỉ áp dụng khi image thực sự cài Bash.
SHELL ["/bin/bash", "-c"]
CMD echo "Running in Bash"
```

Chỉ thị `SHELL` không làm một exec-form `CMD ["python", "app.py"]` tự chạy qua Bash. Windows image có mặc định khác (chẳng hạn `cmd`), nên phải xem Dockerfile theo nền tảng image.

## 4. Quan hệ giữa `ENTRYPOINT`, `CMD` và đối số `docker run`

`CMD` thường cung cấp lệnh mặc định hoặc đối số mặc định cho `ENTRYPOINT`. `ENTRYPOINT` xác định executable chính. Khi dùng exec form, phần sau tên image trong `docker run IMAGE [COMMAND] [ARG...]` **thay thế toàn bộ CMD**; nếu đã có exec-form ENTRYPOINT thì các đối số mới được **nối vào ENTRYPOINT**.

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--mode", "serve"]
```

```bash
# Chạy: python -u /app/app.py --mode serve
docker run demo/app:1

# Chạy: python -u /app/app.py --mode debug
docker run demo/app:1 --mode debug
```

| ENTRYPOINT của image | CMD của image | Sau IMAGE khi run | Hành vi |
|---|---|---|---|
| Không có | `["echo", "old"]` | Không có | `echo old` |
| Không có | `["echo", "old"]` | `echo new` | `echo new` |
| `["echo"]` | `["old"]` | Không có | `echo old` |
| `["echo"]` | `["old"]` | `new` | `echo new` |
| `["python", "app.py"]` | `["--mode", "serve"]` | `--mode test` | `python app.py --mode test` |
| Shell form `echo "fixed"` | `["old"]` | `new` | Shell form không tự chuyển `new` cho executable bên trong |

Lưu ý **đối số sau IMAGE không phải Docker options**. Trong lệnh `docker run -p 8080:80 IMAGE --port 80`, `-p` là tùy chọn Docker về cổng publish, còn `--port 80` là tham số của chương trình nếu ENTRYPOINT/CMD hỗ trợ. Nếu đặt `-p` sau image, ứng dụng có thể nhận nhầm nó thành đối số.

### 4.1. Shell-form ENTRYPOINT thường không nhận CMD theo cách mong đợi

```dockerfile
ENTRYPOINT echo "Starting"; python /app/app.py
CMD ["--mode", "serve"]
```

Đoạn trên **không** khiến Python tự nhận `--mode serve`. Tương tự, ghi `docker run IMAGE --mode test` không tự nối đối số này vào lời gọi Python bên trong shell-form ENTRYPOINT. Nếu muốn image hỗ trợ truyền tham số linh hoạt, nên dùng:

```dockerfile
ENTRYPOINT ["python", "/app/app.py"]
CMD ["--mode", "serve"]
```

### 4.2. Thay executable bằng `--entrypoint`

```bash
docker run --rm --entrypoint python demo/app:1 --version
```

Docker sẽ dùng `python` làm ENTRYPOINT mới và `--version` là đối số, thay vì chạy ứng dụng mặc định. Tùy chọn `--entrypoint` nằm **trước IMAGE**, bởi đây là tùy chọn Docker. Khi ghi đè ENTRYPOINT, không nên dựa vào CMD cũ: hãy truyền các đối số cần thiết sau image.

`--entrypoint` yêu cầu tên hoặc đường dẫn executable, không phải một chuỗi shell được tự tách. Muốn chạy shell:

```bash
docker run --rm --entrypoint /bin/sh demo/app:1 -c 'echo debug'
```

Cách này chỉ hoạt động nếu image thực sự chứa `/bin/sh`. Một số image tối giản không có shell.

## 5. PID 1 và cách `docker stop` gửi tín hiệu

Trong Linux container thông thường, executable do runtime khởi động trực tiếp mang **PID 1 trong PID namespace của container**. Nếu có thêm shell wrapper, shell có thể là PID 1 và chương trình thực sự là tiến trình con. Trên Docker host, cả hai vẫn là các tiến trình Linux do kernel quản lý với số PID theo namespace của host.

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant D as Docker Engine
    participant P as PID 1 trong container
    participant C as Tiến trình ứng dụng con
    U->>D: docker stop
    D->>P: Gửi tín hiệu dừng (thường SIGTERM)
    opt Shell là PID 1
      P-->>C: Có thể không chuyển tiếp tín hiệu
    end
    alt PID 1 thoát trong thời gian chờ
      P-->>D: Exit code
    else Hết thời gian chờ
      D->>P: SIGKILL
    end
    D-->>U: Container đã dừng
```

Mặc định thông thường trên Linux, `docker stop` gửi `SIGTERM` tới tiến trình chính; Docker có thể gửi `SIGKILL` nếu hết thời gian chờ. `SIGKILL` không thể bị ứng dụng bắt để dọn tài nguyên. Tín hiệu dừng có thể thay đổi qua `STOPSIGNAL` trong Dockerfile hoặc cấu hình khi tạo/dừng container.

**PID 1 đặc biệt trên Linux:** một số tín hiệu có hành động mặc định là kết thúc tiến trình sẽ không có tác dụng như thông thường nếu PID 1 không thiết lập handler thích hợp. Vì thế exec form làm tín hiệu **đến thẳng executable**, nhưng ứng dụng vẫn phải có cơ chế xử lý dừng hợp lệ; không thể chỉ trông chờ vào việc dùng mảng JSON.

Khi một tiến trình cha không thu gom trạng thái các tiến trình con đã kết thúc, zombie process có thể xuất hiện. Một ứng dụng tạo nhiều process/worker cần có quản lý child thích hợp. Nếu cần, tùy chọn `docker run --init` thêm init tối giản làm PID 1, giúp chuyển tiếp tín hiệu và thu gom zombie; lúc đó ứng dụng sẽ **không còn là PID 1**.

### 5.1. Dạng exec thường giúp ứng dụng nhận tín hiệu trực tiếp

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
```

Nếu ứng dụng có handler `SIGTERM`, nó có thể ngừng nhận request mới, kết thúc công việc dở dang, đóng tài nguyên rồi thoát. Nếu không xử lý tín hiệu hoặc shutdown quá thời hạn, Docker vẫn có thể cưỡng bức kết thúc container.

### 5.2. Shell wrapper có thể giữ tín hiệu ở lại PID 1

```dockerfile
ENTRYPOINT echo "Booting"; python -u /app/app.py; echo "Exited"
```

Trong trường hợp này, shell điều khiển chuỗi gồm nhiều lệnh. Nếu shell không chuyển tiếp `SIGTERM` thì Python không biết container đang dừng. Khi hết timeout, container có thể bị kill, dẫn tới mất request hoặc dữ liệu đang ghi.

Không nên khởi chạy server theo kiểu:

```sh
python /app/app.py &
exit 0
```

Shell đã thoát nên container có thể dừng ngay, dù tiến trình con vừa được tạo.

### 5.3. `STOPSIGNAL` và thời hạn shutdown

```dockerfile
STOPSIGNAL SIGTERM
```

`STOPSIGNAL` quy định tín hiệu dừng, không tự cài signal handler cho ứng dụng. Có thể kiểm tra với thời hạn cụ thể:

```bash
docker stop --time 10 my-container
```

Khi sử dụng Compose, có thể đặt `stop_grace_period` cho thời gian dừng. Với một orchestrator khác, cần đọc timeout và cơ chế termination của orchestrator đó. Để thử graceful shutdown, dùng `docker stop` và quan sát log, thay vì chỉ dùng `docker kill`.

## 6. Entry point script: giữ cả bước chuẩn bị lẫn tín hiệu đúng

Nhiều ứng dụng cần khởi tạo file, kiểm tra cấu hình hoặc quyền thư mục trước khi chạy. Có thể dùng một script mở đầu rồi **thay shell bằng chương trình chính** thông qua `exec`.

File `entrypoint.sh`:

```sh
#!/bin/sh
set -eu

echo "Checking runtime configuration..."
# Thực hiện các bước chuẩn bị ngắn và có kiểm soát.

exec "$@"
```

Dockerfile:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py", "--label", "wrapper"]
```

**Vì sao mẫu này hữu ích?**

1. `ENTRYPOINT` chỉ định script khởi chạy. Script phải có shebang, quyền thực thi và line ending phù hợp với Linux; `COPY --chmod` là tính năng của Dockerfile frontend hiện đại.
2. `"$@"` giữ đúng từng đối số được Docker truyền vào, kể cả đối số có dấu cách. `"$*"` hoặc `$@` không được quote có thể làm sai ranh giới đối số.
3. `exec` thay tiến trình shell bằng chương trình chính, nên khi `docker stop` gửi tín hiệu, ứng dụng trực tiếp nhận tín hiệu (trừ trường hợp có init trung gian).
4. Nếu chỉ dùng `"$@"` mà không có `exec`, shell vẫn có thể làm tiến trình cha và cần chủ động quản lý việc chuyển tiếp tín hiệu.

Trong script phức tạp có nhiều tiến trình, chỉ thêm `exec` vào một dòng chưa giải quyết được toàn bộ bài toán quản lý child, cleanup và timeout. Khi cần supervisor, phải chọn cơ chế giám sát phù hợp với vòng đời container.

## 7. Thực hành so sánh hai image chạy cùng ứng dụng

Bài thực hành này dùng Python chỉ với thư viện chuẩn và không mở cổng mạng, giúp tập trung vào **PID và tín hiệu**. Chuẩn bị Docker Engine/CLI và khả năng tải image nền. Tạo thư mục `process-forms-demo`:

```text
process-forms-demo/
├── app.py
├── Dockerfile.exec
└── Dockerfile.shell
```

### 7.1. Viết chương trình nhận `SIGTERM`

File `app.py`:

```python
import argparse
import os
import signal
import threading

parser = argparse.ArgumentParser()
parser.add_argument("--label", default="demo")
parser.add_argument("--interval", type=float, default=1.0)
args = parser.parse_args()

stopping = threading.Event()


def request_stop(signum, frame):
    name = signal.Signals(signum).name
    print(f"received={name} pid={os.getpid()}", flush=True)
    stopping.set()


signal.signal(signal.SIGTERM, request_stop)
signal.signal(signal.SIGINT, request_stop)

print(
    f"started pid={os.getpid()} ppid={os.getppid()} label={args.label}",
    flush=True,
)
while not stopping.wait(args.interval):
    print(f"tick {args.label}", flush=True)

print("graceful shutdown complete", flush=True)
```

Chương trình in PID và PPID, lặp lại log `tick` và dừng khi nhận `SIGTERM`/`SIGINT`. Trong một web server thật, phần shutdown cần đóng kết nối và đợi các request đang xử lý theo deadline.

### 7.2. Dockerfile dùng exec form

File `Dockerfile.exec`:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--label", "exec"]
```

### 7.3. Dockerfile dùng shell form

File `Dockerfile.shell`:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT echo "[wrapper] pid=$$"; python -u /app/app.py --label shell; echo "[wrapper] finished"
```

Cố ý dùng chuỗi nhiều lệnh để shell phải đứng điều khiển Python và bước `echo` tiếp theo. Cách này minh họa rủi ro shell giữ PID 1 và không chuyển tiếp tín hiệu; đây **không phải mẫu ENTRYPOINT khuyến nghị** cho production.

### 7.4. Build, chạy và quan sát

Tại thư mục `process-forms-demo`:

```bash
docker build -f Dockerfile.exec -t demo/process-exec:1 .
docker build -f Dockerfile.shell -t demo/process-shell:1 .

docker run -d --name process-exec demo/process-exec:1
docker run -d --name process-shell demo/process-shell:1

docker ps --filter name=process-
docker top process-exec
docker top process-shell
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' process-exec
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' process-shell
docker logs --tail 10 process-exec
docker logs --tail 10 process-shell
```

Kết quả quan sát thường gặp: `process-exec` có Python ở PID 1 bên trong container; `process-shell` có shell ở PID 1 và Python là tiến trình con. `docker top` có thể in PID của Docker host, không phải PID bên trong container; so sánh `pid` do ứng dụng in với `docker top` để thấy sự khác biệt về PID namespace.

### 7.5. Dừng và so sánh kết quả

```bash
docker stop --time 3 process-exec
docker stop --time 3 process-shell

docker logs process-exec
docker logs process-shell
docker inspect --format '{{.State.ExitCode}}' process-exec
docker inspect --format '{{.State.ExitCode}}' process-shell
```

**Kỳ vọng, cần xác minh trên môi trường thực tế:**

- `process-exec` thường nhận `SIGTERM` trực tiếp và ghi `received=SIGTERM` rồi `graceful shutdown complete`.
- `process-shell` có thể không chuyển `SIGTERM` tới Python; ứng dụng không in log nhận tín hiệu và Docker có thể phải cưỡng bức kết thúc sau timeout. Hành vi cụ thể phụ thuộc shell/runtime.
- `State.ExitCode=137` có thể xuất hiện khi bị `SIGKILL`, nhưng cũng có thể liên quan OOM; không kết luận nguyên nhân chỉ dựa vào exit code.

Hai container ví dụ **không dùng `--rm`** để có thể đọc log và trạng thái sau khi dừng. Sau khi kiểm tra, dọn chúng:

```bash
docker rm process-exec process-shell
```

### 7.6. Kiểm tra thay CMD bằng đối số runtime

Trong một terminal chạy foreground:

```bash
docker run --name process-override demo/process-exec:1 --label override
```

Mở terminal thứ hai và dùng:

```bash
docker stop process-override
docker logs process-override
docker rm process-override
```

Ứng dụng vẫn chạy dưới exec-form `ENTRYPOINT` nhưng `--label override` đã thay toàn bộ CMD mặc định `["--label", "exec"]`. Shell-form ENTRYPOINT trong image còn lại không hỗ trợ tự động nối runtime args theo quy tắc này.

## 8. Trường hợp cần shell: dùng tường minh và kiểm soát

Shell hữu ích khi cần pipeline, chuyển hướng, kiểm tra điều kiện hoặc tạo cấu hình động:

```dockerfile
# Có shell tường minh trong exec form.
CMD ["/bin/sh", "-c", "cat /app/input.txt | grep ERROR > /tmp/errors.txt"]
```

Lệnh trên kết thúc sau khi xử lý xong file; container cũng kết thúc theo vòng đời tiến trình chính. Muốn chạy một service liên tục, cần gọi ứng dụng phù hợp và thiết kế tín hiệu dừng.

Đặc biệt, phân biệt `RUN` với `CMD`/`ENTRYPOINT`:

```dockerfile
# Chạy trong lúc build; hiệu ứng filesystem được lưu vào image.
RUN mkdir -p /app/data && echo ready > /app/data/status.txt

# Chỉ chạy khi tạo/chạy container.
CMD ["cat", "/app/data/status.txt"]
```

Đừng dùng `RUN myserver` với kỳ vọng server sẽ tiếp tục chạy sau khi hoàn thành `docker build`.

Nếu cần đọc biến môi trường trước khi exec executable, tạo script:

```sh
#!/bin/sh
set -eu
PORT="$(printenv PORT || echo 8080)"
exec python /app/app.py --port "$PORT"
```

Ví dụ giả định ứng dụng nhận `--port`. Giá trị từ biến môi trường vẫn cần được ứng dụng kiểm tra hợp lệ. Tránh nối input không tin cậy vào một chuỗi `sh -c` vì có thể gây command injection; nên truyền dữ liệu thành các phần tử argv riêng.

## 9. Liên hệ Docker Compose và triển khai

Với image `demo/process-exec:1` từ phần thực hành, Compose có thể ghi đè CMD:

```yaml
services:
  worker:
    build:
      context: .
      dockerfile: Dockerfile.exec
    command: ["--label", "compose"]
    init: true
    stop_grace_period: 15s
```

Ở đây `command` thay CMD; exec-form ENTRYPOINT vẫn gọi Python. `init: true` bổ sung một init tối giản làm PID 1, còn Python là tiến trình con của init. `stop_grace_period` cho phép ứng dụng có thời gian dọn tài nguyên khi dừng.

Cần nhớ:

- Dạng mảng `command`/`entrypoint` của Compose giữ ranh giới từng đối số.
- Dạng chuỗi của `command` trong Compose **không mặc nhiên chạy qua shell** như shell-form CMD của Dockerfile. Khi cần shell, hãy chỉ định `/bin/sh -c` rõ ràng.
- Compose có thể nội suy biến trong file cấu hình **trước khi** tạo container; đây là giai đoạn khác với shell mở rộng biến **bên trong** container.
- Thay command/entrypoint trong Compose thường yêu cầu tạo lại container để có lệnh khởi động mới. `docker exec` chỉ chạy một tiến trình bổ sung trong container đang hoạt động, không sửa tiến trình chính.

Trong quy trình CI/CD, image nên được build và kiểm tra một lần, còn lệnh/đối số runtime được quản lý bằng cấu hình triển khai. Không nên truyền mật khẩu hoặc token dưới dạng argv vì dữ liệu đó có thể xuất hiện trong thông tin tiến trình, log của công cụ hoặc lịch sử shell.

## 10. Chẩn đoán lỗi khởi chạy và tín hiệu

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/xử lý |
|---|---|---|
| `executable file not found` | Exec form gộp cả câu lệnh thành một phần tử, hoặc image không chứa executable. | Kiểm tra `Config.Entrypoint`/`Config.Cmd`, đường dẫn và quyền thực thi. |
| `$PORT` in nguyên văn | Exec form không tự shell-expand. | Cho ứng dụng đọc env hoặc gọi shell có chủ đích. |
| Đối số sau image không tới ứng dụng | Shell-form ENTRYPOINT hoặc CMD bị thay toàn bộ. | Xem cấu hình image và lệnh thực tế; chuyển sang exec form khi cần interface argv ổn định. |
| `docker stop` mất nhiều thời gian | Shell PID 1 không forward signal, app không handle SIGTERM hoặc cleanup bị treo. | Kiểm tra `docker top`, log, ENTRYPOINT và timeout. |
| Container thoát ngay | Tiến trình chính chạy xong; shell script thoát sớm; tham số không hợp lệ. | `docker ps -a`, `docker logs`, `State.ExitCode`. |
| Zombie processes xuất hiện | Tiến trình cha không thu gom con. | Sửa quản lý child hoặc xem xét `--init`. |
| `--entrypoint "sh -c"` không chạy | Docker không tự tách chuỗi thành executable và đối số. | Dùng `--entrypoint sh IMAGE -c '...'` nếu image có shell. |
| Mã 137 bị hiểu ngay là OOM | Tiến trình có thể bị SIGKILL bởi timeout hoặc nguyên nhân khác. | Đối chiếu `State.OOMKilled`, log, thời điểm stop và metrics. |
| Container `running` nhưng service lỗi | Chương trình còn sống nhưng chưa ready, bind sai cổng hoặc bị treo. | Healthcheck, log, port mapping và request thử. |

Các lệnh quan sát hữu ích, với điều kiện container còn tồn tại:

```bash
docker image inspect demo/process-exec:1 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
docker inspect process-exec \
  --format 'Path={{.Path}} Args={{json .Args}}'
docker top process-exec
docker logs --tail 50 process-exec
docker inspect process-exec \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}'
```

Nếu đang tái hiện lỗi, nên tạm **bỏ `--rm`** để container đã thoát vẫn có log/inspect phục vụ điều tra. Dòng `COMMAND` của `docker ps` có thể được rút gọn; `docker inspect` phù hợp hơn để kiểm tra chính xác.

## 11. Câu hỏi tự kiểm tra

1. `ENTRYPOINT ["python", "app.py"]` khác `ENTRYPOINT python app.py` ở quá trình phân tích lệnh và cây tiến trình thế nào?
2. Vì sao `CMD ["echo", "$PORT"]` không tự in giá trị biến `PORT` trong container?
3. Với exec-form ENTRYPOINT và CMD mặc định, đối số sau `docker run IMAGE` thay đổi thành phần nào?
4. Vì sao shell-form ENTRYPOINT có thể làm các tham số `--mode debug` sau IMAGE không được truyền cho ứng dụng?
5. Khi `docker stop`, PID 1 thường nhận tín hiệu gì? Điều gì xảy ra nếu không thoát trong timeout?
6. `exec "$@"` trong entrypoint script khác `"$@"` không có exec ở điểm nào?
7. Bật `--init` thay đổi tiến trình PID 1 thế nào và giúp giải quyết vấn đề gì?
8. Vì sao exit code 137 chưa đủ khẳng định container bị OOM?
9. Khi nào hợp lý để dùng `/bin/sh -c` trong exec form?
10. Dạng chuỗi `command` trong Compose có tự động shell-expand `$PORT` như shell-form CMD không?

### Gợi ý đối chiếu

- **Câu 1–2:** Exec form có argv trực tiếp, không tự gọi shell hoặc mở rộng biến; shell form đi qua parser của shell.
- **Câu 3–4:** Runtime args thay toàn bộ CMD và nối vào exec-form ENTRYPOINT; shell-form ENTRYPOINT không ghép đối số vào executable theo quy tắc ấy.
- **Câu 5–6:** Docker thường gửi SIGTERM tới PID 1, sau timeout có thể dùng SIGKILL; `exec "$@"` thay shell bằng executable và giữ ranh giới argv.
- **Câu 7–8:** `--init` tạo init làm PID 1 để chuyển tín hiệu/thu gom zombie. Mã 137 có thể do nhiều nguồn SIGKILL, cần xem OOMKilled và sự kiện.
- **Câu 9–10:** Chỉ gọi shell khi cần cú pháp shell và kiểm soát rõ vòng đời; Compose string command không mặc nhiên là shell form.

Chọn đúng exec form hay shell form giúp container nhận chính xác executable và đối số, đồng thời giảm lỗi tín hiệu, zombie và shutdown khi vận hành Docker Engine, Dockerfile và Compose.
