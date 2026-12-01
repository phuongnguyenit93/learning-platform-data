# Phân biệt CMD với CMD-SHELL trong kiểm tra sức khỏe Docker Compose

Trong Docker Compose, một service có thể ở trạng thái `running` nhưng ứng dụng bên trong chưa phục vụ được request: web server chưa mở cổng, database chưa sẵn sàng hoặc chương trình đã rơi vào trạng thái không phản hồi. **Healthcheck** cho phép Docker định kỳ thực thi một phép thử **bên trong container** và gắn trạng thái `starting`, `healthy` hoặc `unhealthy`.

Hai cách viết thường gặp trong `healthcheck.test` là **`CMD`** và **`CMD-SHELL`**. Chúng khác nhau ở **cách chạy lệnh**: `CMD` gọi chương trình trực tiếp bằng danh sách đối số, còn `CMD-SHELL` đưa một chuỗi cho shell xử lý. Khi chọn sai, dấu `||` có thể bị xem là văn bản, biến môi trường không được mở rộng, hoặc lệnh vô tình trả exit code `0` dù kiểm tra thất bại.

Bài học thuộc chương **Sức khỏe và khởi động lại** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là viết healthcheck chính xác cho stack nhiều service có network, volume, secrets và phụ thuộc khởi động; biết chẩn đoán probe sai, tránh nhầm `unhealthy` với restart policy và thực hành bằng Docker Compose có thể tái tạo.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Viết đúng `["CMD", "executable", "arg1", ...]` và `["CMD-SHELL", "command ..."]`.
2. Phân biệt danh sách đối số trực tiếp với chuỗi lệnh do shell diễn giải.
3. Hiểu cách đánh giá healthcheck bằng exit code, timeout và bộ đếm thất bại.
4. Dùng `$$` trong Compose khi cần shell **trong container** mở rộng biến môi trường.
5. Chọn `interval`, `timeout`, `retries` và `start_period` phù hợp với thời gian khởi động.
6. Phân biệt **healthy/unhealthy** với **running/exited** và chính sách **restart**.
7. Viết một `depends_on: condition: service_healthy` có ý nghĩa nhưng không phụ thuộc vào nó để tự khôi phục kết nối.
8. Chạy lab so sánh hai kiểu healthcheck, cố ý tạo một container unhealthy và quan sát sự khác biệt giữa probe lỗi với tiến trình chính lỗi.

**Điều kiện thực hành:** Docker Engine/Docker Desktop, Docker Compose plugin và quyền sử dụng daemon. Bài dùng `python:3.12-alpine`, có thể cần tải image lần đầu. Các cổng host `8080` và `8081` chỉ bind loopback cho môi trường lab.

## 2. Healthcheck thực thi ở đâu?

Xem ví dụ cấu trúc:

```yaml
services:
  api:
    image: python:3.12-alpine
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3
```

Đoạn trên **chỉ minh họa cú pháp**: chưa khai báo server thật sự nghe cổng `8000`. Bài thực hành ở phần sau cung cấp HTTP server hoàn chỉnh.

Ba ranh giới cần ghi nhớ:

- **Nơi chạy:** healthcheck chạy trong chính container được kiểm tra. `127.0.0.1` là loopback **của container**, không phải loopback của máy host hay service khác.
- **Phần mềm có sẵn:** executable được gọi như `python`, `curl`, `wget` hoặc `sh` phải nằm trong filesystem của image. Công cụ cài trên host không tự xuất hiện trong container.
- **Tín hiệu:** chương trình kiểm tra phải thoát với **exit code đúng**. Việc in chữ `healthy` không có tác dụng nếu mã thoát là lỗi.

### 2.1. Mã thoát và trạng thái

| Exit code | Diễn giải | Ghi nhớ |
| --- | --- | --- |
| `0` | Phép thử thành công | Docker có thể đánh dấu `healthy` |
| `1` | Phép thử thất bại | Docker ghi nhận lỗi của probe |
| `2` | Giá trị dành riêng trong healthcheck | Không tự dùng để biểu diễn “cảnh báo” |

Một probe bị `timeout` cũng bị coi là không thành công. Trạng thái `unhealthy` thường chỉ xuất hiện sau **số lần thất bại liên tiếp** theo `retries`, có xét `start_period`.

Đừng đồng nhất:

| Docker state | Health state | Tình huống |
| --- | --- | --- |
| `running` | `starting` | PID 1 đang chạy, chưa đủ thông tin về sức khỏe |
| `running` | `healthy` | PID 1 đang chạy, probe gần đây đạt yêu cầu |
| `running` | `unhealthy` | PID 1 vẫn chạy, nhưng probe liên tiếp thất bại |
| `exited` | Không còn probe định kỳ hoạt động | Tiến trình chính đã dừng |

**Healthcheck chỉ phản ánh điều bạn chủ động định nghĩa.** Một phép thử luôn `exit 0` có thể báo healthy dù ứng dụng không hoạt động. Probe nên kiểm tra điều kiện sử dụng thật sự có ý nghĩa.

## 3. CMD: chạy chương trình trực tiếp theo danh sách đối số

Cú pháp:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
```

Có thể viết một dòng:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
```

Docker gọi executable `python` với **hai đối số**, `-c` và chuỗi Python code. **Không có shell tự động** để phân tích toàn bộ câu lệnh.

Vì thế:

- `&&`, `||`, `|`, `;`, `>` và dấu nháy của shell không tự có ngữ nghĩa đặc biệt trong các phần tử đối số.
- Không có mở rộng biến shell tự động như `$HOME` hoặc `$POSTGRES_USER`.
- Không nhất thiết cần `/bin/sh`. Đây là lợi thế nếu image tối giản hoặc distroless, nhưng executable trực tiếp vẫn phải tồn tại.
- Danh sách đối số tường minh giúp giảm lỗi escape và làm rõ lệnh nào chịu trách nhiệm về exit code.

### 3.1. Ví dụ sai điển hình

```yaml
# SAI Ý ĐỊNH: dấu || không phải toán tử shell.
healthcheck:
  test:
    - CMD
    - wget
    - -q
    - -O
    - /dev/null
    - "http://127.0.0.1:8000/health || exit 1"
```

Lệnh này đưa chuỗi `http://127.0.0.1:8000/health || exit 1` thành **một đối số URL**, không thực thi phần `exit 1`.

Nếu `wget` đã có trong image và tự trả exit code thất bại phù hợp, dùng:

```yaml
healthcheck:
  test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8000/health"]
```

Nếu bắt buộc dùng `|| exit 1`, cần `CMD-SHELL`.

**Một ngoại lệ dễ hiểu sai:** `["CMD", "sh", "-c", "check || exit 1"]` vẫn bắt đầu bằng `CMD`, nhưng **bạn đã yêu cầu thực thi `sh -c` như một chương trình**. Vì thế bên trong vẫn có shell. “CMD không tự chạy shell” không có nghĩa CMD không thể gọi shell một cách tường minh.

## 4. CMD-SHELL: chuỗi lệnh được shell diễn giải

Ví dụ:

```yaml
healthcheck:
  test:
    - CMD-SHELL
    - >-
      python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2)' || exit 1
```

Phần thứ hai là **một chuỗi lệnh**. Docker dùng shell thích hợp trong container để chạy chuỗi đó. Trên các image Linux thông thường, cơ chế này dùng `/bin/sh -c`; không mặc định có Bash. Với Windows container, shell và quoting có thể khác.

### 4.1. Khi nào cần shell?

| Tính năng | Ví dụ | Tác động |
| --- | --- | --- |
| Kết hợp điều kiện | `check-one && check-two` | Chỉ pass khi chuỗi điều kiện đạt |
| Thoát khi thất bại | `check || exit 1` | Giữ kết quả lỗi |
| Mở rộng biến runtime | `"$POSTGRES_USER"` | Shell lấy environment của container |
| Kiểm tra file | `test -r /run/secrets/example` | Không cần in nội dung file secret |
| Pipe | `producer \| consumer` | Cần chú ý exit code của lệnh cuối |
| Redirect | `check > /tmp/output` | Cần quyền ghi, thường không cần trong probe |

**Ví dụ dễ tạo false healthy:**

```yaml
# KHÔNG NÊN: echo cuối có thể che lỗi của wget.
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/health; echo checked"]
```

Nếu `wget` lỗi, `echo` vẫn chạy và thường kết thúc với `0`. Docker có thể báo healthy sai. Sửa:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/health || exit 1"]
```

Nếu chuỗi shell **chỉ có một lệnh** kiểm tra mà lệnh đó trả non-zero đúng, exit code của shell thường đã phản ánh lỗi; `|| exit 1` không bắt buộc nhưng làm rõ ý định.

### 4.2. Dạng chuỗi cũng mang ngữ nghĩa CMD-SHELL

```yaml
healthcheck:
  test: "wget -q -O /dev/null http://127.0.0.1:8000/health || exit 1"
```

Đây là **string-form** tương đương kiểu CMD-SHELL, không phải dạng exec CMD. Khi muốn reviewer nhìn ngay sự khác biệt, viết danh sách chứa `CMD` hoặc `CMD-SHELL` tường minh.

### 4.3. Hạn chế cần xét

- Image cần có shell tương thích; distroless/`scratch` có thể không có.
- Dễ lỗi dấu nháy, chuỗi điều kiện, pipe hoặc biến.
- Nếu nhúng dữ liệu không tin cậy vào câu lệnh shell, có nguy cơ **shell injection**.
- Dữ liệu ghi ra stdout/stderr của probe có thể được Docker lưu trong health history.
- CMD-SHELL không tự làm probe đúng hơn. Nếu có binary kiểm tra riêng, CMD thường dễ bảo trì hơn.

## 5. So sánh để chọn đúng

| Tiêu chí | CMD | CMD-SHELL |
| --- | --- | --- |
| Hình thức | `["CMD", "tool", "arg"]` | `["CMD-SHELL", "tool && other"]` |
| Shell tự động | **Không** | **Có** |
| Cần `/bin/sh` trong Linux container | Không nếu executable khác có sẵn | Thường có |
| `&&`, `||`, pipe | Không tự hiểu | Shell diễn giải |
| Mở rộng biến shell | Không | Có sau Compose interpolation |
| Truyền đối số | Danh sách tường minh | Phụ thuộc quoting trong một chuỗi |
| Image tối giản | Có thể phù hợp | Có thể lỗi vì thiếu shell |
| Kiểm tra một công cụ trả exit code rõ ràng | **Nên ưu tiên** | Vẫn được nhưng không cần thiết |
| Kiểm tra nhiều điều kiện/phụ thuộc biến runtime | Dùng script/binary chuyên dụng | **Phù hợp nếu cần shell** |

**Nguyên tắc:** chọn CMD khi có thể biểu diễn bằng executable cùng đối số; chọn CMD-SHELL khi thật sự cần logic shell, sau đó kiểm tra exit status của toàn bộ chuỗi.

## 6. Nội suy biến trong CMD-SHELL: hai thời điểm khác nhau

Compose xử lý biến ở thời điểm **đọc YAML**, trong khi shell của CMD-SHELL mở rộng biến **khi healthcheck chạy bên trong container**.

Ví dụ với PostgreSQL:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: demo-only-change-me
      POSTGRES_DB: demo
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"'
      interval: 10s
      timeout: 3s
      retries: 5
```

Mật khẩu trong ví dụ chỉ là chuỗi **giả để học tập**. Với môi trường thật phải cấp credential bằng secrets/secret manager và không in vào log.

### 6.1. Tại sao phải dùng $$?

| Chuỗi trong Compose | Ai xử lý? | Kết quả |
| --- | --- | --- |
| `${POSTGRES_USER}` | Compose interpolation từ env của máy gọi Compose | Có thể bị thay trước khi container tạo |
| `$${POSTGRES_USER}` | Compose giữ lại `${POSTGRES_USER}`, shell runtime tiếp tục xử lý | Dùng biến `POSTGRES_USER` trong container |
| `"$POSTGRES_USER"` làm một đối số của CMD | Không có shell tự động | Chỉ là literal nếu executable không tự xử lý |

Nếu viết `${POSTGRES_USER}` trong YAML, Compose có thể tìm từ shell/`.env` trên **host**. Nguồn này không bắt buộc giống `environment: POSTGRES_USER: demo` của service. Khi muốn shell trong container tự mở rộng, dùng `$${POSTGRES_USER}`.

**CMD không tự mở rộng biến** ngay cả khi đã escape ký tự:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "$$POSTGRES_USER"]
```

Compose giữ đối số `$POSTGRES_USER` nhưng không có shell tự chuyển thành `demo`. Nếu executable có giao diện tự đọc env, hãy dùng giao diện đó; nếu cần shell expansion, dùng CMD-SHELL hoặc một script được gọi có chủ đích.

### 6.2. Không in bí mật từ probe

```yaml
# KHÔNG DÙNG với credential thật.
healthcheck:
  test: ["CMD-SHELL", "echo password=$$DB_PASSWORD; check-command"]
```

Docker có thể lưu output của probe trong metadata healthcheck. Bất kỳ ai có quyền Docker API thích hợp có thể nhìn thấy. Probe nên chỉ biểu thị **trạng thái**, không in password, token, URL chứa quyền truy cập hay header Authorization.

## 7. interval, timeout, retries và start_period

Ví dụ:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import sys; sys.exit(0)"]
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 20s
```

Đây chỉ là ví dụ cấu trúc: một probe luôn `exit 0` **không đo readiness ứng dụng**.

| Thuộc tính | Mục đích | Lưu ý |
| --- | --- | --- |
| `test` | Lệnh kiểm tra | Không phải `command` của container |
| `interval` | Nhịp chạy healthcheck định kỳ | Không bảo đảm đồng hồ chính xác tuyệt đối |
| `timeout` | Thời gian tối đa một lần probe | Quá hạn được tính thất bại |
| `retries` | Số lần thất bại liên tiếp để chuyển unhealthy | Một lần fail chưa chắc đủ |
| `start_period` | Khoảng grace khi service khởi động | Lỗi trong grace không tính thông thường; pass có thể kết thúc grace |
| `start_interval` | Nhịp kiểm tra trong giai đoạn startup nếu phiên bản hỗ trợ | Xác minh tương thích Docker Engine và Compose plugin |

Không tính thời điểm unhealthy bằng công thức cứng trong mọi trường hợp; thời điểm probe, thời gian chạy, grace và các lần pass xen kẽ đều ảnh hưởng.

```mermaid
stateDiagram-v2
    [*] --> starting: Bắt đầu chạy
    starting --> healthy: Probe exit 0
    starting --> unhealthy: Đủ lỗi ngoài grace
    healthy --> unhealthy: Đủ lần lỗi liên tiếp
    unhealthy --> healthy: Probe exit 0
    healthy --> healthy: Probe tiếp tục pass
    unhealthy --> unhealthy: Probe tiếp tục fail
```

Một probe phù hợp cần **nhanh**, có timeout, không làm thay đổi dữ liệu, không truy vấn nặng liên tục và không phụ thuộc vào dịch vụ ngoài không cần thiết. Tín hiệu nên đủ ý nghĩa để chỉ ra readiness, nhưng không gây flapping vì lỗi nhỏ ngắn hạn.

## 8. Lab: hai kiểu healthy và một probe cố ý unhealthy

Ta dùng **một** file `compose.yaml` để dựng ba container HTTP server Python cùng một mã chạy:

- `web-cmd`: healthcheck CMD gọi Python trực tiếp.
- `web-shell`: healthcheck CMD-SHELL gọi Python qua shell và có `|| exit 1`.
- `web-unhealthy`: cố ý kiểm tra URL trả HTTP 404; tiến trình chính vẫn chạy với `restart: on-failure`.

### 8.1. File compose.yaml đầy đủ

Tạo thư mục `healthcheck-forms-lab` và file `compose.yaml`:

```yaml
name: healthcheck-forms-lab

services:
  web-cmd:
    image: python:3.12-alpine
    command: &http_server
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    status, body = 200, b"ok\n"
                else:
                    status, body = 404, b"not-found\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                print("HTTP request handled", flush=True)

        print("HTTP server ready", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:8080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  web-shell:
    image: python:3.12-alpine
    command: *http_server
    ports:
      - "127.0.0.1:8081:8000"
    healthcheck:
      test:
        - CMD-SHELL
        - >-
          python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2)' || exit 1
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  web-unhealthy:
    image: python:3.12-alpine
    profiles: ["failure-demo"]
    command: *http_server
    restart: on-failure
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/not-found', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 2
```

**Vì sao lab này phù hợp?**

1. Image Python có sẵn executable `python`; không cần giả định có `curl` hoặc `wget`.
2. Python Alpine có `/bin/sh` để hỗ trợ CMD-SHELL.
3. `&http_server` và `*http_server` là **YAML anchor/alias** để tái sử dụng lệnh khởi động cùng một HTTP server; chúng không thay đổi ý nghĩa probe.
4. Mỗi container lắng nghe cổng **8000** trong network namespace riêng. Hai cổng **host** 8080 và 8081 chỉ dùng truy cập từ bên ngoài container.
5. Probe dùng `127.0.0.1:8000` **bên trong container**, không truy cập host published port.
6. `web-unhealthy` thuộc profile riêng để tránh gây nhiễu cho hai phép thử healthy.
7. Không có secrets thật hay named volumes; không cần Dockerfile hay tệp code riêng.

**Đừng nhầm** `command: *http_server` là lệnh **PID 1/ứng dụng**, còn `healthcheck.test` là lệnh Docker chạy **định kỳ**. Từ `CMD` trong healthcheck cũng không phải Dockerfile `CMD` định nghĩa cách khởi động ứng dụng.

### 8.2. Dựng hai service khỏe mạnh

Trong thư mục lab:

```bash
docker compose version
docker compose config --quiet
docker compose up -d web-cmd web-shell
docker compose ps
```

Sau các lượt probe thành công, cả hai thường xuất hiện trạng thái `healthy`. Trong vài giây đầu có thể còn `starting`.

Từ máy host:

```bash
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8081/health
```

Với PowerShell có alias `curl`, dùng `curl.exe` nếu cần. Mỗi request trả nội dung:

```text
ok
```

Đây là cùng một mục tiêu HTTP nhưng hai cách gọi: CMD thực thi Python trực tiếp, CMD-SHELL nhờ shell khởi chạy Python.

### 8.3. Inspect healthcheck đã được tạo

Lấy ID:

```bash
docker compose ps -q web-cmd
docker compose ps -q web-shell
```

Thay ID thật vào vị trí giữ chỗ:

```bash
docker inspect <WEB_CMD_ID> --format '{{json .Config.Healthcheck.Test}}'
docker inspect <WEB_SHELL_ID> --format '{{json .Config.Healthcheck.Test}}'
docker inspect <WEB_CMD_ID> --format '{{.State.Health.Status}}'
docker inspect <WEB_SHELL_ID> --format '{{.State.Health.Status}}'
```

Trường `.Config.Healthcheck.Test` cho biết Docker nhận **CMD hay CMD-SHELL**; `.State.Health.Status` cho biết status đang được đánh giá.

Để xem exit code các lượt probe gần nhất:

```bash
docker inspect <WEB_CMD_ID> --format '{{range .State.Health.Log}}{{println .ExitCode}}{{end}}'
```

Khi thành công, các lượt test sẽ thường trả `0`. **Lưu ý:** output của probe nằm trong **Docker health history**, không mặc định xuất hiện trong `docker compose logs` (lệnh đó chủ yếu xem stdout/stderr của tiến trình ứng dụng).

### 8.4. Tạo service cố ý unhealthy

Gọi service thuộc profile một cách **tường minh**:

```bash
docker compose up -d web-unhealthy
docker compose ps
```

Endpoint `/not-found` trả HTTP 404, Python `urllib.request.urlopen` ném `HTTPError` và probe thoát non-zero. Sau đủ lượt thất bại, Docker đánh dấu `web-unhealthy` là `unhealthy`.

Lấy container ID:

```bash
docker compose ps -q web-unhealthy
```

Dùng ID thật:

```bash
docker inspect <WEB_UNHEALTHY_ID> --format '{{.State.Status}}'
docker inspect <WEB_UNHEALTHY_ID> --format '{{.State.Health.Status}}'
docker inspect <WEB_UNHEALTHY_ID> --format '{{.RestartCount}}'
```

Nếu HTTP server vẫn ổn, kết quả điển hình:

```text
running
unhealthy
0
```

Điều này **không mâu thuẫn**. `restart: on-failure` xét PID 1 kết thúc với exit code lỗi; trong lab PID 1 vẫn chạy, chỉ có **probe** fail. Docker không tự restart chỉ vì healthcheck unhealthy.

Thử endpoint tốt trực tiếp trong container:

```bash
docker compose exec web-unhealthy python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status)"
```

Kết quả mong đợi:

```text
200
```

Dịch vụ trả HTTP bình thường, nhưng **healthcheck chọn sai endpoint**. Đây là tình huống cần sửa probe, không nên vội dùng restart vô hạn.

### 8.5. Sửa probe và áp dụng lại

Trong phần `web-unhealthy.healthcheck.test` của `compose.yaml`, thay chuỗi URL `/not-found` thành `/health`:

```yaml
# Chỉ là dòng cần thay, không phải file Compose độc lập:
- "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
```

Rồi chạy:

```bash
docker compose config --quiet
docker compose up -d web-unhealthy
docker compose ps
```

Compose tạo lại container nếu cần để áp dụng định nghĩa healthcheck mới. Sau lần probe thành công, service chuyển thành `healthy`. **Chỉ chạy `docker compose restart` không bảo đảm file Compose đã thay đổi sẽ được áp dụng**, vì restart giữ cấu hình container cũ.

### 8.6. Dọn lab

```bash
docker compose --profile failure-demo down
```

Dùng profile khi dọn để bao gồm service lỗi có chủ đích. Không cần `-v`; lab không có named volume. Với stack PostgreSQL thật, tránh `down -v` vì có thể xóa dữ liệu bền vững.

## 9. Healthcheck khác restart policy và depends_on

| Cơ chế | Quan sát hoặc điều phối | Có tự restart khi unhealthy? |
| --- | --- | --- |
| `healthcheck` | Kết quả các lượt probe và health status | **Không** |
| `restart: on-failure` | PID 1 thoát non-zero | **Không do healthcheck đơn thuần** |
| `restart: always` | Vòng đời tiến trình theo quy tắc Engine | **Không do healthcheck đơn thuần** |
| `restart: unless-stopped` | Vòng đời container, có tính trạng thái dừng | **Không do healthcheck đơn thuần** |
| `depends_on: condition: service_healthy` | Chờ dependency healthy lúc khởi động | **Không**, không phải controller liên tục |
| `docker compose restart SERVICE` | Lệnh quản trị restart container hiện tại | Khác với áp dụng cấu hình mới |
| `docker compose up -d SERVICE` | Đối chiếu cấu hình mong muốn, có thể recreate | Không phải cơ chế tự chữa dựa vào health state |

**Kết luận:** một container `unhealthy` có thể còn `running` rất lâu. Restart policy của Docker Engine/Compose thông thường **không tự restart chỉ vì healthcheck chuyển unhealthy**. Muốn hành động dựa trên health status cần hệ thống giám sát/controller ngoài với chiến lược tránh restart loop.

Ví dụ dependency:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: demo-only-change-me
      POSTGRES_DB: demo
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"'
      interval: 5s
      timeout: 3s
      retries: 5
```

Đây là ví dụ **mô tả cơ chế**, image `example/api:1.0` chỉ là placeholder. Trong triển khai thật, PostgreSQL cần dữ liệu bền vững trong volume và credential phải được bảo vệ.

- `service_healthy` giúp Compose **chờ DB healthy khi khởi động API**, không tự reconnect nếu DB hỏng sau đó.
- Healthcheck DB không chứng minh API có **đúng quyền đăng nhập** hoặc schema tương thích.
- `depends_on` không thay thế network chung, DNS service name hoặc timeout/retry của ứng dụng.
- `pg_isready` báo mức sẵn sàng kết nối, không thay smoke test nghiệp vụ bằng credential của API.
- Nếu data directory DB đã có dữ liệu, đổi `POSTGRES_PASSWORD` trong môi trường Compose **không tự đổi** mật khẩu role đã tồn tại.

## 10. Chẩn đoán lỗi CMD/CMD-SHELL

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `CMD` không hiểu `|| exit 1` | Đang truyền chuỗi literal | Đổi CMD-SHELL hoặc chỉ dựa vào exit code executable |
| `CMD-SHELL` báo không có `/bin/sh` | Image không chứa shell | Dùng CMD và binary/script chuyên dụng |
| `curl: not found`, `wget: not found` | Tool không có trong image | Dùng executable tồn tại trong container |
| Lệnh shell in lỗi nhưng health vẫn pass | Lệnh cuối như `echo` trả 0 | Sửa chuỗi và giữ exit code lỗi |
| Biến `POSTGRES_USER` rỗng/sai | Bị Compose nội suy sớm hoặc CMD thiếu shell expansion | Dùng `$${POSTGRES_USER}` với CMD-SHELL, kiểm tra env |
| Probe gọi host port thay cho cổng nội bộ | Nhầm network namespace | Trong container dùng đúng target port |
| HTTP 200 khi thử tay nhưng probe unhealthy | Probe dùng URL khác, timeout hoặc tool khác | Inspect `.Config.Healthcheck.Test` và thử đúng lệnh |
| Health state vẫn `starting` | Chưa đủ probe/grace hoặc server chưa ready | Xem logs, interval, start_period, timeout |
| `unhealthy` nhưng `RestartCount=0` | PID 1 vẫn chạy | Hành vi đúng, không phải restart policy bị hỏng |
| API bị chặn bởi `service_healthy` | Dependency chưa healthy | Debug healthcheck và logs của dependency |
| Healthy nhưng API vẫn không query DB được | Auth/schema/network riêng không được probe kiểm tra | Tách kiểm tra DNS, TCP, quyền và nghiệp vụ |
| Sửa healthcheck trong YAML nhưng restart không đổi | Restart giữ cấu hình container | Dùng `docker compose up -d SERVICE` |
| Token xuất hiện trong Docker inspect | Probe in secrets hoặc command nhúng credential | Sửa probe, rotate/revoke nếu đã lộ |

### 10.1. Trình tự debug an toàn

1. Chạy `docker compose config --quiet` để kiểm tra mô hình, tránh in toàn bộ cấu hình có secret.
2. Kiểm tra `docker compose ps -a`: container running hay exited? Health là starting hay unhealthy?
3. Đọc `docker compose logs --tail=50 SERVICE` để xem lỗi tiến trình chính.
4. Lấy container ID và quan sát `.Config.Healthcheck.Test`, `.State.Health.Status`, các mã thoát probe.
5. Chạy **đúng lệnh thử** bên trong container bằng `docker compose exec`, không chỉ chạy trên host.
6. Kiểm tra executable, quyền file, network namespace, cổng nội bộ và env runtime.
7. Kiểm tra exit status **thật** của phép thử; đừng để lệnh khác che kết quả.
8. Sửa Compose rồi áp dụng bằng `docker compose up -d SERVICE` và theo dõi health state.

**Cẩn trọng:** `docker inspect` và health history có thể chứa output/metadata nhạy cảm. Không dump nguyên môi trường, token hoặc connection string vào CI log, issue hay chat. Nếu một secret đã lộ, cần thu hồi tại nguồn xác thực.

## 11. Tự kiểm tra

**Câu 1.** `["CMD", "curl", "-f", "http://127.0.0.1:8000/health"]` có mở shell tự động không?

**Đáp án:** Không. Docker chạy curl trực tiếp, dùng exit code của executable; image phải chứa curl.

**Câu 2.** Khi nào nên dùng CMD-SHELL thay cho CMD?

**Đáp án:** Khi cần toán tử `||`/`&&`, pipe, redirect hoặc shell variable expansion mà không dùng script/binary chuyên dụng.

**Câu 3.** `test: "curl -f http://localhost/ || exit 1"` thuộc dạng nào?

**Đáp án:** Dạng chuỗi tương đương CMD-SHELL, không phải CMD exec.

**Câu 4.** CMD có tự mở rộng một đối số `$POSTGRES_USER` không?

**Đáp án:** Không. Chương trình có thể tự đọc env, nhưng CMD không tự chạy shell expansion.

**Câu 5.** Vì sao Compose healthcheck với CMD-SHELL thường dùng `$${POSTGRES_USER}`?

**Đáp án:** Để Compose giữ dấu `$`, còn shell trong container mới mở rộng biến ở runtime.

**Câu 6.** Vì sao `check; echo done` có thể sai?

**Đáp án:** Exit code của `echo done` thường là 0 và có thể che lỗi của `check`.

**Câu 7.** Một container `running (unhealthy)` với `restart: on-failure` có mâu thuẫn không?

**Đáp án:** Không. PID 1 vẫn chạy; restart policy không tự kích hoạt vì probe fail.

**Câu 8.** Tại sao healthcheck trong lab gọi `127.0.0.1:8000` chứ không phải host port `8080`?

**Đáp án:** Probe chạy trong container, server nghe 8000 bên trong; 8080 là cổng publish trên host.

**Câu 9.** `depends_on: service_healthy` có tự reconnect API sau khi DB ngừng một giờ không?

**Đáp án:** Không. Nó điều phối lúc khởi động; ứng dụng vẫn cần retry và reconnect.

**Câu 10.** Thay test rồi chỉ `docker compose restart` có áp dụng được healthcheck YAML mới không?

**Đáp án:** Không bảo đảm. Dùng `docker compose up -d SERVICE` để cập nhật cấu hình container.

**Câu 11.** Image không có `/bin/sh` nhưng có `/app/check-health` thì nên dùng gì?

**Đáp án:** `test: ["CMD", "/app/check-health"]` nếu executable trả exit code phù hợp.

**Câu 12.** Vì sao một probe in password nhưng exit code đúng vẫn là lỗi thiết kế?

**Đáp án:** Output có thể bị lưu trong health history và xem qua Docker inspect, gây rò rỉ. Probe chỉ nên báo trạng thái và không xuất credential.

## 12. Checklist thực tế

- [ ] Executable của probe tồn tại **trong image**.
- [ ] CMD dùng với một chương trình/đối số; CMD-SHELL dùng khi cần shell.
- [ ] Shell của hệ điều hành container phù hợp nếu dùng CMD-SHELL.
- [ ] Exit code cuối cùng phản ánh **kết quả check**, không bị `echo`/pipe che.
- [ ] Biến được nội suy đúng ở host hoặc trong container tùy ý định.
- [ ] Cổng và `localhost` được hiểu theo **container namespace**.
- [ ] Probe nhẹ, có timeout và không sửa dữ liệu ứng dụng.
- [ ] Các giá trị interval, retries, start period phù hợp startup.
- [ ] Log probe không chứa secrets.
- [ ] Có quan sát Docker health state và exit code khi chẩn đoán.
- [ ] Không nhầm unhealthy với tiến trình đã thoát hay restart policy.
- [ ] Consumer có retry/reconnect khi dependency hỏng sau startup.
- [ ] Không xóa named volume/database chỉ để sửa healthcheck.

## 13. Ghi nhớ

- **CMD:** chạy executable và từng đối số trực tiếp; **không có shell tự động**.
- **CMD-SHELL:** chạy **một chuỗi lệnh qua shell**; hiểu `&&`, `||`, pipe và biến runtime nhưng phụ thuộc shell tồn tại.
- **String-form** của `healthcheck.test` tương đương CMD-SHELL.
- **Exit code** quyết định kết quả, không phải chữ được in ra stdout.
- **Compose interpolation** và **shell runtime expansion** là hai bước; dùng `$$` khi muốn giữ `$` cho shell bên trong container.
- Probe dùng **công cụ và network của container**, không dùng ngầm tool/cổng của host.
- **Unhealthy không tự kích hoạt restart policy** nếu tiến trình chính vẫn chạy.
- **depends_on: condition: service_healthy** giúp điều phối khởi động nhưng không tự khôi phục kết nối về sau.
- Healthcheck không thay thế xác thực, backup, quản lý secrets hoặc kiểm thử nghiệp vụ.

### Tài liệu tham khảo chính thức

- [Docker Docs — Compose services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [Docker Docs — Compose services: restart](https://docs.docker.com/reference/compose-file/services/#restart)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)

Khi phân biệt **CMD thực thi trực tiếp** với **CMD-SHELL chạy qua shell**, bạn có thể viết phép thử ít gây cảnh báo giả hơn, chẩn đoán đúng các trạng thái container và giữ cho cơ chế healthcheck, restart, dependency và dữ liệu bền vững không bị đánh đồng.
