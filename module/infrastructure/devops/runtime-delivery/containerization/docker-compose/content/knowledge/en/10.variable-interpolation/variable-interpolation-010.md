# Ngăn lộ giá trị nhạy cảm khi in cấu hình hoặc ghi log trong Docker Compose

Docker Compose giúp thay đổi cấu hình theo môi trường bằng cú pháp nội suy như `${DB_PASSWORD}`, tệp `.env`, `env_file` và `environment`. Chúng rất tiện để dựng stack phát triển hoặc kiểm thử tích hợp, nhưng có một rủi ro dễ bỏ sót: **giá trị được nội suy có thể xuất hiện nguyên văn trong kết quả lệnh `docker compose config`, thông tin container hoặc log**. Đưa mật khẩu ra khỏi `compose.yaml` không đồng nghĩa với việc mật khẩu đã an toàn.

Bài học thuộc chương **Nội suy cấu hình** của module **DEVOPS_DOCKER_COMPOSE**. Ta tập trung vào các đường rò rỉ khi kiểm tra cấu hình, debug service và chạy pipeline CI; sau đó thực hành cấp secret bằng tệp mount thay vì truyền mật khẩu qua biến môi trường. Các kỹ thuật này bổ trợ cho việc khai báo service, network, volume, healthcheck, dependency và secrets trong stack nhiều container có thể tái tạo.

## 1. Mục tiêu và nguyên tắc cốt lõi

Sau bài này, bạn có thể:

1. Giải thích lúc nào Compose thay biểu thức `${VAR}` bằng giá trị thật, và vì sao output cấu hình có thể làm lộ giá trị đó.
2. Phân biệt `.env`, `--env-file`, `env_file`, `environment` và `secrets` theo mục đích và nơi dữ liệu có thể bị quan sát.
3. Xác định những thao tác nguy hiểm: in cấu hình đầy đủ, dump environment/container, bật trace shell, in URL chứa token, xuất log hoặc đính kèm artifact CI.
4. Sử dụng `docker compose config --quiet` để kiểm tra cú pháp với mức hiển thị thấp hơn, đồng thời hiểu **đây không phải cơ chế ẩn/mã hóa secret**.
5. Viết service nhận bí mật qua `/run/secrets/...`, không in giá trị vào stdout/stderr hoặc endpoint HTTP.
6. Xây checklist ngăn lộ, phát hiện và xử lý sự cố lộ credential.

**Nguyên tắc quan trọng:** hãy xử lý một credential thật như dữ liệu có khả năng bị đọc bởi **bất kỳ nơi nào bạn gửi nó đi**: process environment, tham số CLI, cấu hình Docker, output terminal, log aggregator, file trong repository hoặc mount trên host. Không có thao tác nội suy YAML nào tự động biến dữ liệu ấy thành một secret được bảo vệ.

## 2. Vì sao nội suy có thể làm lộ thông tin?

Xem cấu hình **không an toàn để dùng với mật khẩu thật** sau:

```yaml
# Ví dụ để phân tích nguy cơ, KHÔNG dùng với credential thật.
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    environment:
      API_TOKEN: "${API_TOKEN:?Cần khai báo API_TOKEN}"
```

Giả sử tệp `.env` trong thư mục thực hành chứa giá trị **giả**:

```dotenv
API_TOKEN=demo-token-not-real
```

Khi Compose xử lý mô hình, biểu thức `${API_TOKEN:?...}` được thay bằng giá trị nội suy. Nếu chạy `docker compose config`, kết quả chuẩn hóa có thể chứa đoạn tương đương:

```yaml
services:
  api:
    environment:
      API_TOKEN: demo-token-not-real
```

Đây là **trích đoạn minh họa**, không phải toàn bộ output của một phiên bản Compose cụ thể. Nhưng ý nghĩa bảo mật rất rõ: nếu giá trị thật là token production, việc sao chép output này vào issue, chat, báo cáo CI hoặc log tập trung có thể làm lộ token.

### 2.1. Dữ liệu đi qua đâu?

```mermaid
flowchart TD
    A["Shell environment / .env / --env-file"] --> B["Compose nội suy mô hình"]
    B --> C["docker compose config: bản cấu hình đã xử lý"]
    B --> D["Tạo container với environment/command/labels"]
    C --> E["Terminal, CI log, artifact, screenshot"]
    D --> F["Docker API / inspect"]
    D --> G["Ứng dụng chạy trong container"]
    G --> H["stdout/stderr, access log, error log"]
    H --> I["docker compose logs / hệ thống thu thập log"]
```

Không phải mọi mũi tên đều xuất hiện trong mọi stack. Ví dụ, nếu giá trị chỉ nằm trong file secret được mount và không được chèn vào `environment`, nội dung file đó thường **không cần** xuất hiện ở nhánh output mô hình Compose. Tuy nhiên, ứng dụng vẫn có thể **tự ghi lộ secret** qua log hoặc phản hồi HTTP nếu lập trình không cẩn thận.

### 2.2. Ba hiểu nhầm phổ biến

- **“Đã chuyển mật khẩu vào `.env` nên `config` không thể in ra.”** Sai. Một biến được tham chiếu trong YAML có thể được Compose nội suy thành giá trị nguyên văn.
- **“Container lấy biến từ `env_file` nên `docker inspect` không đọc được.”** Sai. Biến môi trường cuối cùng được cấp cho container vẫn là một phần cấu hình container mà người có quyền Docker thích hợp có thể quan sát.
- **“`docker compose logs` chắc chắn sẽ che token.”** Sai. Compose thường chuyển tiếp nội dung stdout/stderr từ container; nếu ứng dụng in token, log có thể chứa token.

## 3. Chọn đúng kênh cấu hình: cái nào phù hợp với secrets?

Bảng sau phân biệt **đầu vào cho Compose** và **đầu vào cho tiến trình chạy trong container**.

| Cơ chế | Dùng để làm gì? | Nguy cơ lộ cần nhớ |
| --- | --- | --- |
| Shell environment, ví dụ `API_TOKEN` | Cung cấp giá trị cho Compose nội suy hoặc tiến trình CLI | Có thể lộ qua debug/trace, tiến trình được cấp biến hoặc hệ thống CI |
| `.env` mặc định | Một nguồn giá trị để Compose nội suy biểu thức `${VAR}` | File văn bản thuần; biến được tham chiếu có thể được in bởi `config` |
| `docker compose --env-file path ...` | Chủ động chỉ định file giá trị cho nội suy | Không phải vault; có thể bị ghi log đường dẫn hoặc nội dung sau nội suy |
| `environment:` của service | Truyền biến môi trường vào container | Có thể xuất hiện trong `config`, Docker API/inspect và môi trường tiến trình |
| `env_file:` của service | Nạp biến từ một hoặc nhiều file vào môi trường container | Kết quả môi trường có thể hiện trong mô hình đã xử lý/inspect |
| `secrets:` của Compose, cấp qua file | Mount nội dung secret vào service được cấp quyền | Giảm nhu cầu đưa giá trị vào env/config, **không ngăn ứng dụng tự in ra** |
| `build.args:` | Truyền tham số cho giai đoạn build image | **Không thích hợp cho credential**; có nguy cơ hiện trong metadata, lịch sử build hoặc log |
| BuildKit secret/SSH mount | Cấp dữ liệu nhạy cảm cho một bước build | Phù hợp hơn `ARG`, nhưng lệnh build vẫn không được in hoặc lưu secret vào image |

**`.env` và `env_file` không giống nhau.** `.env` là một nguồn cho **nội suy cấu hình Compose**; `env_file:` là thuộc tính service để **truyền môi trường vào container**. Một tệp có thể được dùng ở cả hai vai trò nếu cấu hình trỏ tới, nhưng bản chất sử dụng vẫn khác nhau. `.env` không tự động đưa mọi biến trong đó vào môi trường container.

**`secrets` cũng không phải bảo đảm tuyệt đối.** Với Docker Compose trên một Docker host thông thường, secret cấp từ file phụ thuộc quyền truy cập file trên host và cơ chế mount được triển khai. Nó không mặc nhiên cung cấp toàn bộ đặc tính mã hóa/quản trị secret của một hệ thống chuyên dụng. Người có đặc quyền cao trên host hoặc Docker daemon vẫn có thể truy cập tài nguyên liên quan. Với hệ thống cần kiểm soát truy cập, rotation hoặc audit nâng cao, cần thêm giải pháp quản lý secrets tập trung và quy trình phân quyền.

## 4. Những lệnh dễ vô tình in giá trị nhạy cảm

### 4.1. docker compose config

`docker compose config` là công cụ tốt để phát hiện lỗi nội suy, kiểu dữ liệu, network, volume và cấu hình service. Nhưng ở cấu hình chứa secrets trong `environment`, output có thể chứa **giá trị sau nội suy**, không chỉ tên biến.

**Không đưa output `docker compose config` của môi trường thật lên CI log hoặc gửi cho bên thứ ba khi chưa rà soát dữ liệu.** Nếu cần kiểm tra cú pháp mà không in toàn bộ mô hình, ưu tiên:

```bash
docker compose config --quiet
```

Lệnh `--quiet` thường im lặng khi mô hình hợp lệ, và báo lỗi khi không hợp lệ. Nó giảm lượng dữ liệu bị in, **không phải** một cơ chế che giấu/redact credential: thông báo lỗi, chế độ debug hoặc các bước khác vẫn có thể mang thông tin nhạy cảm. Không dùng kết quả “PASS” của lệnh này để khẳng định pipeline an toàn tuyệt đối.

Những biến thể cần đặc biệt thận trọng:

| Lệnh/cách dùng | Vì sao phải cảnh giác? |
| --- | --- |
| `docker compose config` | Có thể in biến đã nội suy và biến được nạp cho service |
| `docker compose config --environment` | In các giá trị môi trường Compose dùng cho nội suy; **đừng chạy trong log công khai với secrets thật** |
| `docker compose config --format json` | Đổi định dạng output, **không ẩn giá trị** |
| `docker compose config --no-interpolate` | Tạm không nội suy biểu thức trong một số trường hợp, **không phải công cụ bảo mật**; giá trị hard-code và dữ liệu từ nguồn khác vẫn cần kiểm tra |
| `docker compose config --no-env-resolution` | Không giải quyết giá trị từ service `env_file` trong phần render, nhưng **không bảo vệ** các giá trị được khai báo trực tiếp hoặc nội suy ở nơi khác |
| `docker compose config --quiet` | Giảm in mô hình khi xác minh cú pháp; lỗi hoặc output khác vẫn phải được xử lý an toàn |

Hỗ trợ tùy chọn có thể khác nhau theo phiên bản plugin Compose; dùng `docker compose config --help` ở môi trường của bạn để xác nhận. **Không coi một tùy chọn giảm hiển thị là ranh giới bảo mật.**

### 4.2. docker inspect và metadata container

Với cấu hình:

```yaml
services:
  api:
    image: busybox:1.36
    environment:
      DATABASE_PASSWORD: "${DATABASE_PASSWORD}"
```

Docker có thể lưu `DATABASE_PASSWORD` trong `Config.Env` của container. Người có quyền truy cập Docker API phù hợp có thể xem bằng `docker inspect`.

**Tránh** dump toàn bộ kết quả `docker inspect <container>` hoặc riêng `.Config.Env` vào log CI, issue hay chat. Ngoài biến môi trường, `command`, `entrypoint`, nhãn và healthcheck cũng có thể chứa chuỗi nhạy cảm nếu được cấu hình bất cẩn.

Để kiểm tra thông tin ít nhạy cảm hơn, chỉ yêu cầu đúng trường cần xem, ví dụ:

```bash
docker compose ps
docker compose ps --services
```

Ngay cả dữ liệu ít nhạy cảm như tên project, địa chỉ host hay đường dẫn mount cũng có thể tiết lộ cấu trúc hạ tầng. Phân quyền và chính sách chia sẻ log vẫn cần thiết.

### 4.3. docker compose logs và log ứng dụng

`docker compose logs` tập hợp output stdout/stderr của các container thuộc project. Compose **không tự tìm và che mọi mật khẩu, cookie, header Authorization hay token** do ứng dụng in ra.

Các ví dụ **không nên làm** trong code hoặc entrypoint:

```python
# KHÔNG DÙNG với dữ liệu nhạy cảm thật:
print("API_TOKEN=", api_token)
print("DATABASE_URL=", database_url)
logger.debug("Request headers: %s", dict(request.headers))
```

Tương tự, một câu lệnh shell như sau **có thể làm lộ** giá trị khi container chạy (`$$` để Compose không nội suy, để shell trong container xử lý):

```yaml
# KHÔNG DÙNG: minh họa điểm rò rỉ.
services:
  debug:
    image: busybox:1.36
    environment:
      API_TOKEN: "${API_TOKEN}"
    command: ["sh", "-c", "echo TOKEN=$$API_TOKEN"]
```

Nếu chạy `docker compose logs debug`, phần output của container sẽ bao gồm giá trị token. Tắt `docker compose config` trong CI **không loại bỏ** rò rỉ kiểu này, vì nguyên nhân nằm ở chương trình đang chạy.

Dữ liệu có thể lộ không chỉ qua lệnh `print`: exception/stack trace, URL có `?token=...`, thông tin xác thực trong connection string, lỗi của thư viện HTTP, debug SQL, log access của proxy và cả output healthcheck khi kiểm tra thất bại đều đáng rà soát. Trong nhiều môi trường, output healthcheck còn có thể được quan sát qua trạng thái Docker, không nhất thiết chỉ qua `docker compose logs`.

### 4.4. Terminal, shell history và CI

Những thao tác sau dễ biến credential thành dữ liệu ghi log:

- Truyền secret trực tiếp dưới dạng đối số CLI, ví dụ `--password=...`; nội dung có thể nằm trong history/trace hoặc thông tin tiến trình.
- Chạy `env`, `printenv`, `set` hoặc in toàn bộ môi trường trong job CI.
- Bật trace shell bằng `set -x` khi lệnh hoặc biến có secret: shell có thể in chuỗi sau khi mở rộng biến.
- Dùng `echo "TOKEN=$TOKEN"` để “kiểm tra đã nạp biến chưa”.
- Ghi output `config`/`inspect`/`logs` vào artifact rồi gửi cho người không cần biết.
- Chèn thông tin xác thực vào URL, header được ghi log hoặc tên image/label.

Nếu CI yêu cầu làm việc với secret, hãy dùng **secret store** và cơ chế masking của nền tảng như lớp hỗ trợ, chứ không coi masking là tuyệt đối. Không bật debug trace trên bước có secret; trên shell phù hợp có thể tắt trace bằng `set +x` **trước khi** chạy lệnh nhạy cảm, và tránh in biến ngay cả khi trace đã tắt.

## 5. Thực hành an toàn: cấp secret qua file, không in giá trị

Ta tạo một service Python nhỏ để chứng minh ba việc:

1. Compose đọc đường dẫn secret từ cấu hình, thay vì đưa nội dung secret vào `environment:`.
2. Ứng dụng đọc secret từ tệp được mount vào container, nhưng **chỉ in trạng thái**, không in giá trị.
3. Người học dùng `config --quiet`, `ps`, `logs` và HTTP endpoint để xác nhận chương trình hoạt động mà không phải tiết lộ nội dung file.

Bài này dùng một service để tập trung vào bài toán bảo vệ secret. Khi mở rộng thành stack API + PostgreSQL + Redis, nguyên tắc **chỉ cấp secret cho service cần nó** và **không ghi credential vào log** vẫn giữ nguyên. Healthcheck và network không tự thay thế được việc xử lý secret đúng.

### 5.1. Chuẩn bị thư mục

Tạo cấu trúc:

```text
safe-config-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
└── secrets/
    └── demo_token.txt
```

**Tệp `secrets/demo_token.txt`:** ghi **một giá trị giả chỉ dùng học tập**, ví dụ:

```text
training-token-not-real
```

Đây không phải token có quyền truy cập vào dịch vụ nào. Với secret thật, hãy dùng hệ thống quản lý secret để cấp file theo quyền tối thiểu, không dán giá trị vào hướng dẫn, terminal, chat hoặc commit Git. Chú ý bảo vệ quyền đọc file trên máy host và tránh lưu bản sao không cần thiết.

**Tệp `.gitignore`:**

```gitignore
.env
.env.*
!.env.example
secrets/
```

`.gitignore` giúp tránh add nhầm file chưa được theo dõi, **không tự xóa** file đã commit trước đó khỏi lịch sử Git. Nếu credential từng được commit, phải xử lý như một sự cố lộ secret.

**Tệp `.dockerignore`:**

```dockerignore
.env
.env.*
secrets/
```

Trong lab, service dùng image có sẵn và **không build Dockerfile**, nên `.dockerignore` chưa ảnh hưởng một bước build thực tế. Ta thêm nó như quy tắc phòng ngừa nếu sau này sử dụng `build.context: .`: đừng vô tình đưa file secret vào build context rồi `COPY . .` vào image. `.dockerignore` không phải cơ chế bảo vệ file khỏi quyền đọc trực tiếp trên host.

### 5.2. Tệp compose.yaml hoàn chỉnh

```yaml
name: safe-config-lab

services:
  app:
    image: python:3.12-alpine
    environment:
      APP_ENV: "local"
    secrets:
      - demo_token
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from pathlib import Path

        token = Path("/run/secrets/demo_token").read_text(encoding="utf-8").strip()
        if not token:
            raise RuntimeError("Missing demo_token content")

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/health":
                    self.send_response(404)
                    self.end_headers()
                    return
                body = b"ok\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                print("HTTP request handled", flush=True)

        print("Application ready; secret file loaded", flush=True)
        HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Phân tích phần quan trọng:

| Khai báo | Vai trò | Vì sao phù hợp? |
| --- | --- | --- |
| `secrets.demo_token.file` | Chỉ đến file nguồn trên host | Nội dung secret được đọc qua mount, không cần nội suy thành chuỗi env |
| `services.app.secrets: [demo_token]` | Cấp quyền dùng secret cho riêng service `app` | Service khác trong project không tự động được cấp secret |
| `/run/secrets/demo_token` | Đường dẫn secret trong container Linux | Ứng dụng đọc file, không cần biến `API_TOKEN` chứa giá trị |
| `environment.APP_ENV` | Biến runtime **không nhạy cảm** | Minh họa `environment` vẫn dùng tốt cho cấu hình thông thường |
| `ports: "127.0.0.1:8080:8080"` | Chỉ công bố HTTP trên loopback của Docker host | Không vô tình mở endpoint thực hành trên mọi interface |
| `healthcheck` | Thử HTTP GET `/health` trong container | Không chứa token trong URL hay output mong đợi |

Phần mềm đọc file secret khi khởi động rồi giữ giá trị trong bộ nhớ; handler HTTP chỉ trả `ok` ở `/health`. Hàm `log_message` cố ý **không in đường dẫn và tham số request**; điều này tránh một lỗi thường gặp là vô tình ghi URL có thông tin nhạy cảm.

**Phạm vi bảo vệ:** Người điều khiển Docker daemon/host vẫn có khả năng truy cập file hoặc vào container. Secret file mount không biến container thành nơi tuyệt đối không thể bị đọc trộm. Ví dụ cũng không gửi token tới dịch vụ thật, nhằm tránh việc tạo thêm nơi lưu bản sao.

### 5.3. Kiểm tra và khởi chạy

Trong thư mục `safe-config-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
```

Lệnh kiểm tra cấu hình im lặng giúp hạn chế in toàn bộ model. Với ví dụ **giả và không chứa credential thật**, bạn có thể chạy `docker compose config` riêng để học cách Compose hiển thị tham chiếu đường dẫn file secret, nhưng **không suy rộng thói quen in full config sang môi trường production**.

Kiểm tra HTTP bằng trình duyệt tại `http://localhost:8080/health`, hoặc:

```bash
curl -fsS http://localhost:8080/health
```

Trên Windows PowerShell cũ, `curl` có thể là alias; dùng `curl.exe -fsS http://localhost:8080/health` nếu muốn gọi chương trình cURL. Kết quả mong đợi:

```text
ok
```

Quan sát log ở chế độ giới hạn:

```bash
docker compose logs --tail=20 app
```

Output có thể chứa các thông báo như `Application ready; secret file loaded` hoặc `HTTP request handled`. **Không được thấy** giá trị `training-token-not-real` trong stdout/stderr của ứng dụng vì ví dụ không in file. Điều này là bằng chứng có ích cho lab, **không** chứng minh secret không thể bị đọc qua những quyền truy cập khác.

### 5.4. Tại sao không kiểm tra bằng cách in secret?

Không thực hiện:

```bash
# KHÔNG DÙNG để kiểm tra secret thật:
docker compose exec app cat /run/secrets/demo_token
```

Lệnh trên sẽ đưa toàn bộ nội dung secret ra terminal và có thể vào bản ghi màn hình, log hỗ trợ hoặc clipboard. Thay vào đó, kiểm tra **hành vi phụ thuộc vào credential** bằng một request được thiết kế an toàn, mã trạng thái thành công/thất bại hoặc thông điệp không tiết lộ giá trị.

Trong ví dụ, chương trình kiểm tra file không rỗng khi khởi động rồi phục vụ health endpoint. Với ứng dụng thật, kiểm tra **credential có quyền cần thiết** bằng thao tác xác thực được kiểm soát, nhưng chỉ log kết quả và mã lỗi đã loại dữ liệu nhạy cảm.

### 5.5. Dọn môi trường và lưu ý khi rotation

Khi xong:

```bash
docker compose down
```

Lab không dùng named volume. Với stack PostgreSQL/Redis có volume bền vững, `docker compose down` thường giữ named volume; **tránh `down -v` nếu không muốn xóa dữ liệu**.

Nếu đổi nội dung file secret, **đừng mặc định ứng dụng đã đọc giá trị mới**: code ví dụ đọc file **một lần lúc khởi động**. Cần khởi động lại ứng dụng/điều phối tạo lại container theo cơ chế mount và triển khai của môi trường, rồi kiểm thử lại. Trong Compose cục bộ, nếu bạn thay thế file nguồn bằng một file mới (không chỉ sửa nội dung tại chỗ), việc **tạo lại container** thường là cách rõ ràng hơn để chắc chắn file mount mới được gắn đúng:

```bash
docker compose up -d --force-recreate app
```

Dù làm vậy, **đổi credential còn phải đồng bộ với bên cung cấp dịch vụ và vô hiệu hóa credential cũ**; thay file trên host không tự hoàn thành toàn bộ quy trình rotation.

## 6. CI/CD: xác minh cấu hình mà không biến secret thành artifact

Một pipeline thường cần kiểm tra YAML, pull/build image, chạy tích hợp và thu log khi lỗi. Hãy tách **phần có thể công khai** khỏi **phần chứa secret**.

Quy trình khái quát:

```mermaid
flowchart TD
    A["CI secret store"] --> B["Cấp secret cho job bằng cơ chế phù hợp"]
    B --> C["Tạo file có quyền tối thiểu, không in nội dung"]
    C --> D["docker compose config --quiet"]
    D --> E["docker compose up -d / kiểm thử"]
    E --> F{"Đạt yêu cầu?"}
    F -->|"Có"| G["Ghi trạng thái và thông tin không nhạy cảm"]
    F -->|"Không"| H["Thu log đã kiểm soát quyền truy cập"]
    G --> I["Thu hồi/đóng quyền job, dọn file tạm"]
    H --> I
```

Để log của CI không bị ngập cấu hình, tránh các lệnh kiểu:

```bash
# KHÔNG DÙNG với môi trường có secrets thật:
printenv
docker compose config
docker inspect <CONTAINER_ID>
```

Tùy tình huống, job có thể dùng các lệnh ít rủi ro hơn:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

**Không biến ví dụ này thành tuyên bố mọi output đều an toàn.** Nếu Compose báo lỗi, tên image và tên container có thể bị lộ; nếu ứng dụng in token, log từ `up` hoặc collector vẫn có thể chứa token. Cần chính sách masking, giới hạn quyền xem log và rà soát nội dung trước khi xuất bản artifact.

### 6.1. Quy tắc vận hành CI cụ thể

1. **Dùng secret store của CI** và cấp token với scope/thời hạn tối thiểu. Nếu service cần file, tạo file tạm trên runner theo cơ chế có kiểm soát rồi mount cho đúng service.
2. **Không bật trace shell trên bước nhạy cảm.** `set -x` có thể in dòng lệnh đã mở rộng biến; tắt trace trước khi xử lý credential và không in lệnh chứa giá trị.
3. **Không in cả mô hình Compose** trên job có credential thật. Ưu tiên `docker compose config --quiet`; nếu phải gỡ lỗi nội suy, dùng môi trường giả hoặc bước hỗ trợ có kiểm soát truy cập.
4. **Không dump `env`, `inspect` hoặc request headers.** Thu đúng trường cần chẩn đoán, tránh gửi nguyên bản object JSON hoặc stack trace chưa lọc.
5. **Giới hạn quyền truy cập log và artifact.** Log thất bại có thể chứa secret ngay cả khi job exit code khác 0; đừng tự động đính kèm tất cả output vào issue công khai.
6. **Dọn file credential tạm** sau job, hạn chế lưu trong workspace/cache. Không đưa thư mục secret vào Docker build context hoặc artifact upload.
7. **Không đưa credential vào `ARG`, image label hay tag.** Nếu build cần truy cập private registry/package, dùng BuildKit secret/SSH mount và tránh in credential trong lệnh build.
8. **Kiểm tra hệ thống thu thập log**: proxy, database driver, framework debug, APM và healthcheck có thể in dữ liệu mà Compose không biết đó là secret.

### 6.2. Tại sao masking không phải bảo đảm tuyệt đối?

Cơ chế masking của nền tảng CI thường dựa trên mẫu chuỗi đã biết. Secret có thể bị biến đổi trước khi xuất hiện trong log (URL-encoding, base64, cắt chuỗi, ghép nhiều phần, render vào JSON, thêm dấu xuống dòng), khiến bộ lọc không nhận diện được. Thay vì tin rằng mọi nội dung sẽ được che, **ngăn credential xuất hiện trong output ngay từ nguồn**.

## 7. Thiết kế log không tiết lộ credential

Ghi log vẫn cần cho vận hành; không phải giải pháp là tắt hết log. Hãy thiết kế **log có cấu trúc, chọn trường được phép ghi**.

### 7.1. Log có ích

Ví dụ API kết nối database:

```python
# Mẫu tốt: ghi trạng thái, không ghi mật khẩu hoặc URL đầy đủ.
logger.info("Database connection established", extra={
    "service": "api",
    "dependency": "db",
    "operation": "connect",
})
```

Có thể ghi mã trạng thái, độ trễ, request ID, tên service đã được duyệt và mã lỗi đã làm sạch. Với lỗi xác thực, thông điệp như `Database authentication failed` đủ giúp khoanh vùng mà không cần in `POSTGRES_PASSWORD`.

### 7.2. Log rủi ro cao

```python
# KHÔNG DÙNG nếu những biến này chứa dữ liệu thật:
logger.info("Database URL: %s", database_url)
logger.debug("All environment: %s", dict(os.environ))
logger.debug("HTTP headers: %s", dict(request.headers))
```

Trong database URL có thể có dạng `postgresql://user:password@db:5432/app`. In cả URL có thể tiết lộ mật khẩu. Tương tự, request header `Authorization`, `Cookie` hoặc query parameter `token` là dữ liệu nhạy cảm cần lọc.

### 7.3. Thiết kế healthcheck sạch

Healthcheck có thể bị gọi nhiều lần, nên:

- Không đưa secret vào command line healthcheck, URL hoặc output.
- Ưu tiên kiểm tra endpoint nội bộ không cần tiết lộ token trong tham số.
- Nếu thật sự cần xác thực, dùng cơ chế được hỗ trợ an toàn và không in giá trị vào log hoặc thông báo lỗi.
- Tránh in stack trace đầy đủ kèm environment trong mỗi lần kiểm tra thất bại.
- Hiểu `healthy` chỉ chứng minh phép kiểm tra đã pass, không chứng minh mọi secret/luồng nghiệp vụ đều an toàn.

Trong lab, HTTP healthcheck ở `/health` được thiết kế độc lập với token; nó xác nhận service đang đáp ứng HTTP sau khi chương trình khởi động và đọc file secret. Đó không phải một bài kiểm tra quyền truy cập production.

## 8. Xử lý sự cố lộ giá trị nhạy cảm

Nếu đã vô tình in secret vào CI log, terminal được ghi hình, issue hoặc Git, **đừng chỉ xóa dòng log rồi coi như xong**. Một secret đã bị hiển thị có thể đã được sao chép, đồng bộ hoặc thu thập bởi hệ thống khác.

Quy trình ứng phó nên gồm:

1. **Khoanh vùng và hạn chế lan truyền:** dừng job gây lộ, giới hạn người xem log/artifact, tránh sao chép credential sang kênh khác.
2. **Thu hồi/rotation credential:** thay token, mật khẩu hoặc khóa tại **nguồn cấp**, thu hồi credential cũ theo mức độ rủi ro; với hệ thống sản xuất, ưu tiên quy trình ứng cứu đã được phê duyệt.
3. **Xác định nơi xuất hiện:** CI logs, artifact, history Git, terminal transcripts, hệ thống log tập trung, ticket hoặc chat. Không công bố lại chính secret khi lập biên bản.
4. **Làm sạch và kiểm soát lưu trữ:** xóa/giới hạn bản sao có thể xử lý, xem chính sách retention; việc xóa một file hoặc commit không chắc xóa hết các bản sao khác.
5. **Đánh giá tác động:** xem lịch sử truy cập bất thường, scope credential, thời hạn hiệu lực và các dịch vụ phụ thuộc.
6. **Sửa nguyên nhân:** thay `environment` hard-code bằng file secret hoặc dịch vụ secret manager; bỏ log toàn bộ cấu hình, sửa logger/masking, thêm kiểm tra bảo mật thích hợp.
7. **Xác minh:** chạy lại pipeline với credential mới, kiểm tra không còn giá trị nhạy cảm trong output đã được kiểm soát, lưu bằng chứng an toàn.

Nếu credential có thể đã bị lộ ra công khai, hãy xem việc thu hồi và thay thế là ưu tiên; **redact log không làm credential cũ trở lại bí mật**.

## 9. Bảng lỗi và biện pháp ngăn ngừa

| Hiện tượng | Nguyên nhân gốc | Cách xử lý |
| --- | --- | --- |
| `docker compose config` in mật khẩu | Giá trị secret được nội suy vào `environment`/YAML | Không in full config trong môi trường thật; cấp secrets qua mount hoặc cơ chế phù hợp |
| `docker compose config --environment` liệt kê token | Lệnh in môi trường dùng cho nội suy | Không dùng trong CI log có secrets; kiểm thử với giá trị giả |
| Container inspect lộ `DATABASE_PASSWORD` | Secret truyền qua container environment | Tránh environment với secrets khi có thể; dùng secret file/secret manager |
| `docker compose logs` có Authorization header | Ứng dụng/framework ghi nguyên request | Lọc header nhạy cảm và query parameter trước khi ghi log |
| Log có mật khẩu dù không gọi `config` | Entrypoint, command, exception hoặc shell debug in biến | Sửa code/entrypoint; kiểm tra trace, stack trace, error middleware |
| Pipeline báo lỗi rồi đính kèm toàn bộ environment | Quy trình debug tự động dump context | Thu ít trường nhất, phân quyền log và artifact |
| Secret vô tình nằm trong image | Build context chứa file nhạy cảm; Dockerfile `COPY . .` hoặc `ARG` | Thêm `.dockerignore`, dùng BuildKit secrets, thay credential và xử lý artifact đã phát hành |
| Đã thêm `.gitignore` mà file vẫn ở Git | File đã tracked/commit trước đó | Gỡ khỏi tracking và xử lý lịch sử theo quy trình; rotation credential |
| Đổi file secret nhưng app vẫn dùng giá trị cũ | Ứng dụng đọc một lần lúc startup hoặc mount chưa được cập nhật | Tổ chức restart/recreate có kiểm soát, kiểm tra và thu hồi secret cũ |
| Bản log đã được xóa nhưng token vẫn có hiệu lực | Chưa thu hồi nguồn credential | Revoke/rotate tại hệ thống cấp và đánh giá dấu hiệu lạm dụng |

## 10. Bài tập tự kiểm tra

**Câu 1.** Bạn đưa `DB_PASSWORD` từ `compose.yaml` sang `.env`, nhưng vẫn dùng `environment: DB_PASSWORD: ${DB_PASSWORD}`. Lệnh `docker compose config` có thể in mật khẩu không?

**Đáp án:** Có. `.env` cung cấp giá trị nội suy, còn kết quả `environment` được Compose xử lý có thể xuất hiện nguyên văn trong output cấu hình.

**Câu 2.** `docker compose config --quiet` có bảo đảm mọi secret an toàn không?

**Đáp án:** Không. Nó giảm việc in toàn bộ mô hình khi kiểm tra cú pháp, nhưng không che secret trong mọi thông báo lỗi, log, output ứng dụng hoặc dữ liệu inspect. Đây là biện pháp giảm hiển thị, không phải công cụ mã hóa.

**Câu 3.** Vì sao dùng `env_file: ./prod.env` không tự giải quyết rủi ro của `docker inspect`?

**Đáp án:** Biến từ `env_file` được truyền vào môi trường container. Docker có thể lưu chúng trong `Config.Env`, nên người có quyền truy cập phù hợp vẫn có thể xem.

**Câu 4.** Nếu service được cấp `secrets: [demo_token]` qua file, ứng dụng sẽ tự nhận biến môi trường `DEMO_TOKEN` không?

**Đáp án:** Không. Mô hình file-based secrets cung cấp file tại đường dẫn như `/run/secrets/demo_token`. Ứng dụng phải được viết/cấu hình để đọc file, hoặc có entrypoint hỗ trợ tự chuyển file sang cấu hình phù hợp.

**Câu 5.** Có nên chạy `docker compose exec app cat /run/secrets/demo_token` để chứng minh service đọc được secret không?

**Đáp án:** Không nên với secret thật vì lệnh in nội dung ra terminal. Hãy xác minh hành vi xác thực hoặc kết quả không nhạy cảm, kiểm tra exit code và log đã được làm sạch.

**Câu 6.** Tại sao `set -x` nguy hiểm trong một bước CI có biến `API_TOKEN`?

**Đáp án:** Shell trace có thể in lệnh sau khi mở rộng biến, khiến credential xuất hiện trong CI log. Tắt trace trước bước nhạy cảm, tránh truyền credential trực tiếp vào tham số dòng lệnh và không in môi trường.

**Câu 7.** Khi lỡ ghi token vào log CI, xóa log có đủ không?

**Đáp án:** Không. Phải khoanh vùng, thu hồi hoặc rotation token tại nguồn, đánh giá các bản sao/khả năng truy cập, sửa nguồn rò rỉ và kiểm tra lại. Bản sao log có thể đã tồn tại ở nơi khác.

**Câu 8.** `healthcheck` và `secrets` có thay thế cho kiểm soát output ứng dụng không?

**Đáp án:** Không. Healthcheck theo dõi tín hiệu sức khỏe, secrets giúp cấp dữ liệu theo kênh phù hợp, nhưng ứng dụng vẫn có thể tự in giá trị nhạy cảm vào stdout/stderr, lỗi, header hoặc endpoint.

## 11. Checklist trước khi dùng trong dự án

| Câu hỏi kiểm tra | Kỳ vọng an toàn |
| --- | --- |
| Có giá trị mật khẩu/token hard-code trong `compose.yaml` không? | **Không** |
| Có đang dùng `.env` như “kho bí mật được mã hóa” không? | **Không**; đây là file văn bản thuần |
| Có lệnh `docker compose config` hoặc `config --environment` chạy vào log CI không? | **Không**, trừ quy trình hỗ trợ đã kiểm soát thông tin |
| Có in toàn bộ `docker inspect`/`env` khi lỗi không? | **Không** |
| Có cấp secret cho mọi service hay chỉ service cần? | **Chỉ service cần** |
| Có sao chép file secret vào build context/image không? | **Không** |
| Logger có lọc Authorization, Cookie, URL chứa token, connection string không? | **Có**, theo danh mục dữ liệu nhạy cảm |
| File secret ở host có phân quyền phù hợp không? | **Có** |
| Log, artifact và người có quyền Docker đã được giới hạn truy cập chưa? | **Có** |
| Khi credential lộ, đã có kế hoạch revoke/rotate và rà soát bản sao chưa? | **Có** |

## 12. Ghi nhớ và hướng mở rộng

- **Nội suy biến không phải che giấu dữ liệu.** Nếu biến nhạy cảm được đưa vào model Compose, `docker compose config` hoặc các công cụ quan sát container có thể hiển thị giá trị.
- **Không coi `.env` hoặc `env_file` là kho secrets.** Chúng phục vụ khai báo cấu hình nhưng vẫn là tệp văn bản/biến môi trường có khả năng bị đọc.
- **`docker compose config --quiet` giúp giảm output**, không phải cách bảo đảm secret không thể lộ.
- **`docker compose logs` không tự redact token**; muốn log an toàn phải sửa cách ứng dụng, proxy và pipeline ghi dữ liệu.
- **Dùng `secrets` theo file mount khi phù hợp**, giới hạn service được cấp và tránh in giá trị ra terminal, output HTTP hoặc image.
- **CI cần bảo vệ cả nguồn lẫn bản sao dữ liệu**: secret store, quyền tối thiểu, không debug trace, kiểm soát log/artifact và kế hoạch rotation.
- **Healthcheck, network, volume và dependency vẫn cần cấu hình đúng** nhưng không thay thế bảo vệ secrets; đặc biệt rollback image hay recreate container không tự thu hồi credential đã lộ.

### Tài liệu tham khảo chính thức

- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/)
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/)

Khi xử lý đầu ra Compose như một **bề mặt có thể làm lộ thông tin**, bạn sẽ biết lúc nào cần kiểm tra cấu hình, lúc nào chỉ nên xem trạng thái, và làm thế nào cấp secret để dịch vụ vận hành được mà không bắt người vận hành phải đưa mật khẩu vào log. Đó là nền tảng cho các stack Docker Compose an toàn hơn trong phát triển, kiểm thử tích hợp và triển khai thực tế.
