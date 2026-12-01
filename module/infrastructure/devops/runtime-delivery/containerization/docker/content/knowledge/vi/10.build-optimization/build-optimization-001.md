# Giới hạn ngữ cảnh gửi cho bộ dựng bằng .dockerignore

## 1. Vì sao một bản dựng nhỏ vẫn có thể gửi rất nhiều dữ liệu?

Giả sử dự án chỉ cần một file `app.py` để tạo Docker image, nhưng thư mục làm việc còn chứa `node_modules/`, `.venv/`, lịch sử Git, log, dữ liệu kiểm thử và các bản build cũ. Nếu dùng:

```bash
docker build -t demo/web:1 .
```

dấu chấm cuối cùng (`.`) là **đường dẫn build context**, không đơn thuần là vị trí Dockerfile. Builder có thể cần đọc các tệp trong context để thực thi các chỉ thị như `COPY` và `ADD`. Những tệp không cần thiết làm tập đầu vào lớn hơn, tốn thời gian truyền/đọc và có thể khiến các bước sao chép bị mất cache không cần thiết.

**`.dockerignore` là cơ chế lọc các đường dẫn thuộc build context trước khi gửi/cung cấp nội dung context cho builder.** File này dùng các mẫu đường dẫn để loại những tệp, thư mục không phục vụ việc đóng gói image.

```mermaid
flowchart LR
    A["Thư mục nguồn: code, .git, cache, logs, secrets"] --> B["Docker CLI / nguồn build context"]
    IG[".dockerignore: các quy tắc lọc"] --> B
    B --> C["Build context đã lọc"]
    C --> D["BuildKit / Docker builder"]
    D --> E["COPY/ADD và các bước build"]
    E --> F["Docker image"]
```

Một cấu hình ignore hợp lý có thể cải thiện tốc độ build, giảm dữ liệu đi qua mạng tới remote builder, giảm ảnh hưởng của file thay đổi không liên quan lên cache và hạn chế rủi ro đưa nhầm dữ liệu nhạy cảm vào bản dựng. Tuy nhiên, nó **không phải giải pháp bảo mật duy nhất**: cần quản lý secrets, quyền truy cập builder, image và artifact theo các cơ chế riêng.

## 2. Xác định đúng build context trước khi viết ignore

Cú pháp cơ bản:

```text
docker build [OPTIONS] PATH | URL | -
```

Với thư mục cục bộ, đối số cuối xác định **gốc context**:

```bash
# Dùng thư mục hiện tại làm context.
docker build -t demo/web:1 .

# Dùng thư mục con làm context.
docker build -t demo/web:1 ./services/web

# Chỉ định Dockerfile ở vị trí khác nhưng vẫn dùng context là thư mục hiện tại.
docker build -f docker/prod.Dockerfile -t demo/web:1 .
```

Trong trường hợp thông thường, Docker tìm `.dockerignore` ở **gốc của context đã chọn**, không tự tìm một file ignore tùy ý bên cạnh Dockerfile. Ví dụ:

```text
repository/
├── .dockerignore             # Áp dụng khi context là repository/
├── docker/
│   └── prod.Dockerfile
└── services/
    └── web/
        ├── .dockerignore     # Áp dụng khi context là services/web/
        ├── Dockerfile
        └── app.py
```

| Lệnh build | Build context | File ignore mặc định |
|---|---|---|
| `docker build .` ở `repository/` | `repository/` | `repository/.dockerignore` |
| `docker build ./services/web` ở `repository/` | `repository/services/web/` | `services/web/.dockerignore` |
| `docker build -f docker/prod.Dockerfile .` | `repository/` | `repository/.dockerignore`, trừ trường hợp có file ignore riêng cho Dockerfile |

Tùy chọn `-f` thay đường dẫn Dockerfile; **không tự đổi gốc context**. Do đó lệnh `COPY app.py /app/app.py` tham chiếu tới `app.py` **trong context**, không phải đường dẫn tương đối với thư mục chứa Dockerfile.

Lệnh build từ Git/URL hoặc stdin có cơ chế lấy context riêng; không mặc định coi `.dockerignore` trong thư mục terminal của bạn sẽ được áp dụng cho mọi loại nguồn. Bài này tập trung vào **local directory context** và các cơ chế có liên quan.

## 3. Tệp .dockerignore được xử lý như thế nào?

Một file `.dockerignore` là danh sách các mẫu (*patterns*), mỗi dòng thường là một quy tắc:

```dockerignore
# Loại thư mục lưu metadata và dữ liệu tạm.
.git
.venv
**/node_modules
**/node_modules/**

# Loại output và log.
*.log
**/*.log
dist
build

# Loại các file cấu hình cục bộ không dành cho image.
.env
**/.env
```

Builder áp dụng các mẫu để xác định tệp/thư mục nào thuộc context hợp lệ. Khi một đường dẫn bị loại, các bước `COPY`/`ADD` từ **local build context** sẽ không thể sử dụng nó như một tệp nguồn bình thường.

### 3.1. Cú pháp phổ biến

| Mẫu | Ý nghĩa thực hành | Ví dụ |
|---|---|---|
| `.git` | Loại đường dẫn Git metadata tương ứng | Không đưa lịch sử repository vào context khi không cần |
| `*.log` | Khớp tên theo wildcard của một cấp đường dẫn | Ví dụ `debug.log` ở gốc |
| `**/*.log` | Khớp các file `.log` ở nhiều cấp thư mục | `logs/app.log`, `src/logs/run.log` |
| `docs/*.md` | Khớp file Markdown trực tiếp dưới `docs` | `docs/guide.md` |
| `cache/file?.tmp` | `?` khớp một ký tự | `cache/file1.tmp` |
| `**/node_modules` | `**` khớp không hoặc nhiều thư mục | `node_modules` ở gốc hoặc nằm sâu hơn |
| `**/node_modules/**` | Loại nội dung dưới các thư mục `node_modules` | Dependency được tạo bởi package manager |
| `!README.md` | Ngoại lệ: đưa `README.md` trở lại context nếu trước đó bị loại | Giữ tài liệu cần có trong image |

Những điểm nên nhớ:

1. `*` và `?` là wildcard; `**` là phần mở rộng đặc biệt do Docker hỗ trợ để khớp **không hoặc nhiều cấp thư mục**. Các biểu thức này **không phải regex**.
2. Docker chuẩn hóa đường dẫn/mẫu trước khi so khớp; dấu `/` đầu/cuối thường không làm một mẫu trở thành cơ chế bảo mật hay chỉ thị tìm trong mọi cây thư mục.
3. Các dòng bình luận bắt đầu bằng `#` ở đầu dòng; dòng trống không tạo quy tắc.
4. Mẫu chỉ chứa `.` được bỏ qua theo hành vi lịch sử của Docker.
5. `.dockerignore` được đánh giá theo cách khớp đường dẫn của Docker, **không tự động dùng toàn bộ ngữ nghĩa của `.gitignore`**.

Với mẫu phức tạp, đặc biệt khi có nhiều thư mục lồng nhau hoặc ngoại lệ, hãy thử trên chính Docker Engine/BuildKit của dự án thay vì suy đoán chỉ từ tên mẫu.

### 3.2. Quy tắc ngoại lệ `!` và thứ tự quan trọng

Dòng bắt đầu bằng `!` có thể đưa tệp khớp mẫu trở lại context. **Quy tắc khớp sau cùng** có ý nghĩa quyết định khi các mẫu loại và mẫu ngoại lệ trùng nhau.

Ví dụ:

```dockerignore
*.md
!README*.md
README-secret.md
```

Giả sử các tệp cùng nằm ở gốc context:

| File | Kết quả | Vì sao? |
|---|---|---|
| `guide.md` | Bị loại | Khớp `*.md`, không có ngoại lệ sau đó |
| `README.md` | Được giữ | Bị loại trước, rồi khớp `!README*.md` |
| `README-install.md` | Được giữ | Khớp ngoại lệ `!README*.md` |
| `README-secret.md` | Bị loại | Quy tắc `README-secret.md` nằm cuối và loại tệp lần nữa |
| `app.py` | Được giữ | Không khớp quy tắc nào |

Đảo vị trí hai dòng cuối có thể làm `README-secret.md` được giữ, bởi quy tắc ngoại lệ sẽ thắng nếu nó là quy tắc khớp sau cùng. Đây là lỗi quan trọng khi người vận hành nghĩ một dòng ignore cuối cùng không còn tác động gì.

Với mẫu ngoại lệ sâu trong một thư mục đã bị loại, cần kiểm tra cẩn thận các quy tắc cho đường dẫn cha và các file liên quan. Nếu muốn giữ một số artifact từ `dist/`, thường dễ kiểm soát hơn khi thiết kế patterns rõ ràng và kiểm chứng bằng build thử.

## 4. Thực hành: build một image với context được lọc

Bài thực hành dùng Python thư viện chuẩn để loại bỏ nhu cầu tải dependency ứng dụng. Chỉ tạo dữ liệu minh họa; **không đặt secrets thật** trong thư mục thử nghiệm.

### 4.1. Cấu trúc dự án

Tạo thư mục `context-demo` với các file/thư mục:

```text
context-demo/
├── Dockerfile
├── .dockerignore
├── app.py
├── README.md
├── debug.log
├── .env
├── node_modules/
│   └── placeholder.txt
└── docs/
    └── guide.md
```

File `.env` nếu được tạo trong bài này chỉ dùng nội dung thử như `EXAMPLE_ONLY=yes`; không đưa token/mật khẩu thật vào context ngay cả khi dự định ignore.

File `app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

File `.dockerignore`:

```dockerignore
# Không gửi metadata VCS.
.git

# Dependency/cache cài tại máy developer.
.venv
**/.venv
**/node_modules
**/node_modules/**
**/__pycache__
**/__pycache__/**
*.pyc

# Log và cấu hình local.
*.log
**/*.log
.env
**/.env
docs
```

Các file `Dockerfile`, `.dockerignore`, `app.py` và `README.md` chưa bị loại bởi những quy tắc này. `debug.log`, `.env`, `node_modules/` và `docs/` không được cung cấp như nguồn thông thường trong context đã lọc.

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

WORKDIR /app

# Sao chép context đã được lọc: minh họa hành vi .dockerignore.
COPY . .

# Kiểm chứng các tệp chủ động loại không nằm trong kết quả COPY.
RUN test -f /app/app.py \
    && test ! -e /app/.env \
    && test ! -e /app/debug.log \
    && test ! -e /app/node_modules \
    && test ! -e /app/docs

USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
```

Dockerfile dùng `COPY . .` **để làm rõ cơ chế lọc context**. Với image production, thường nên `COPY` đúng các file được phép dùng (ví dụ `COPY app.py .`) để hạn chế phụ thuộc ngầm vào mọi file không bị ignore. `USER` đặt người dùng ít đặc quyền cho ứng dụng; không liên quan tới việc file nào được gửi vào context.

### 4.2. Build, quan sát context và chạy thử

Từ thư mục `context-demo`:

```bash
docker build --progress=plain -t demo/context-filter:1 .
```

Với BuildKit, output thường có bước kiểu:

```text
[internal] load .dockerignore
[internal] load build context
transferring context: ... kB
```

Những dòng này chỉ minh họa cách log trông như thế nào: lượng dữ liệu và cách hiển thị phụ thuộc Docker/BuildKit, cache, số file và việc builder có thực sự cần đọc các tệp hay không. **Không được coi con số chuyển context là kích thước cuối của image.**

Thử kiểm tra bằng container mới:

```bash
docker run --rm demo/context-filter:1 \
  sh -c 'ls -la /app; test ! -e /app/.env; test ! -e /app/debug.log'
```

Kết quả `ls -la` thường thấy `app.py`, `README.md` và có thể cả `Dockerfile`/`.dockerignore`, nhưng không thấy các tệp đã ignore. Lệnh `test` trả mã 0 khi điều kiện đúng. Ở đây `sh -c ...` sau image ghi đè `CMD` mặc định, để kiểm tra filesystem mà không khởi động HTTP server.

Chạy ứng dụng:

```bash
docker run -d --rm --init --name context-web \
  -p 127.0.0.1:8080:8080 demo/context-filter:1
curl http://127.0.0.1:8080/health
docker logs --tail 10 context-web
docker stop context-web
```

Kết quả HTTP dự kiến: `ok`. Tùy chọn `--init` thêm tiến trình init tối giản để hỗ trợ chuyển tiếp tín hiệu khi dừng; `-p` publish cổng ra loopback của host, không mở trực tiếp ra toàn mạng. Khi thử từ PowerShell có thể dùng `curl.exe`. Nếu cổng 8080 đã bận, cần đổi **cổng host** và địa chỉ URL phù hợp.

## 5. Điều gì xảy ra nếu COPY cần file đã bị ignore?

Giả sử sửa Dockerfile thành:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py .
COPY .env /app/.env
CMD ["python", "app.py"]
```

Nếu `.dockerignore` có quy tắc loại `.env`, bước `COPY .env` sẽ không tìm thấy nguồn trong build context. Với BuildKit, lỗi có thể xuất hiện khi tính checksum cho tệp nguồn (ví dụ `not found`); cách báo lỗi chính xác thay đổi theo phiên bản.

Đây là **hành vi đúng của bộ lọc**. Không nên bỏ ignore của file chứa secret thật chỉ để COPY thành công. Thay vào đó, xác định vì sao build cần dữ liệu ấy:

- Nếu là **configuration mặc định không nhạy cảm**, tạo một file cấu hình an toàn riêng và chỉ cho phép file cần thiết.
- Nếu là **secret dùng khi build**, sử dụng secret mount của BuildKit, không sao chép giá trị vào layer image.
- Nếu là **secret của ứng dụng lúc chạy**, cấp qua cơ chế secrets/mount có kiểm soát của môi trường triển khai, không đóng gói vào image.

Một lỗi tương tự xảy ra nếu đặt `dist/` vào `.dockerignore` rồi Dockerfile dùng `COPY dist/server /app/server`. Khi builder không có file nguồn, `COPY` sẽ thất bại dù `dist/server` vẫn tồn tại trong workspace của developer.

**Điểm cần phân biệt:** `COPY --from=builder ...` sao chép dữ liệu từ một **build stage**, không phải trực tiếp từ local context; quy tắc ignore của local context không tự xóa artifact đã tạo bên trong stage đó. Ngược lại, nếu stage `builder` muốn `COPY` mã nguồn từ local context thì file đã ignore vẫn không thể được lấy theo cách bình thường.

## 6. Ngoại lệ quan trọng: Dockerfile và chính .dockerignore

Docker cần Dockerfile và các quy tắc ignore để biết cách xử lý bản dựng. Vì thế ngay cả khi `Dockerfile` hoặc `.dockerignore` nằm trong mẫu bị loại, builder vẫn được nhận những tệp điều khiển cần thiết để build; **điều đó không có nghĩa chúng có thể được sao chép bằng COPY/ADD như những nguồn context bình thường nếu đã bị loại**.

Ví dụ:

```dockerignore
Dockerfile
.dockerignore
**/*.log
```

Docker vẫn cần đọc Dockerfile và ignore file để build, nhưng không nên kỳ vọng `COPY Dockerfile /tmp/Dockerfile` thành công khi nguồn đã bị ignore. Nếu muốn đóng gói bản sao của Dockerfile vào image (thường không cần), phải cân nhắc lại cấu hình lọc.

Vì vậy phải tách hai ý:

1. **Tệp điều khiển nào phải được builder đọc để chạy build?**
2. **Tệp nguồn nào có thể được COPY/ADD vào filesystem image?**

Hai tập này liên quan nhưng không luôn giống nhau.

## 7. Khi có nhiều Dockerfile: file ignore theo Dockerfile

Một repository có thể có Dockerfile dành cho phát triển, kiểm thử và production. Docker hỗ trợ file ignore riêng **gắn với một Dockerfile** bằng hậu tố `.dockerignore`:

```text
project/
├── .dockerignore
├── Dockerfile
├── build.Dockerfile
├── build.Dockerfile.dockerignore
├── lint.Dockerfile
├── lint.Dockerfile.dockerignore
└── src/
```

Các lệnh:

```bash
docker build -f build.Dockerfile -t demo/app:build .
docker build -f lint.Dockerfile -t demo/app:lint .
```

Khi tồn tại file ignore đúng tên dành cho Dockerfile, **file đó có độ ưu tiên cao hơn** file `.dockerignore` ở gốc context. Vì vậy:

- `build.Dockerfile.dockerignore` quyết định bộ quy tắc của bản dựng chọn `build.Dockerfile`.
- `lint.Dockerfile.dockerignore` có thể giữ các file test/lint cần thiết mà bản dựng production không cần.
- Không nên mặc định rằng file root `.dockerignore` và file theo Dockerfile được “cộng dồn” như hai file ignore độc lập; hãy viết bộ quy tắc cần thiết trong file ưu tiên và kiểm tra build thực tế.

Nếu Dockerfile nằm trong thư mục `docker/`, ví dụ `docker/build.Dockerfile`, file ignore riêng tương ứng đặt tại `docker/build.Dockerfile.dockerignore`. **Gốc của các mẫu và nguồn `COPY` vẫn gắn với build context**, không tự đổi thành `docker/` chỉ vì Dockerfile nằm ở đó.

## 8. Liên hệ Docker Compose và CI/CD

Với Compose:

```yaml
services:
  web:
    build:
      context: ./services/web
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:8080:8080"
```

Khi Compose dùng context `./services/web`, builder sẽ áp dụng quy tắc ignore từ **context tương ứng** (hoặc file ignore riêng cho Dockerfile được chọn). Nó không tự lấy `.dockerignore` ở thư mục cha repository nếu thư mục đó không phải context.

Trong CI/CD, một số pipeline build bằng context gốc:

```bash
docker build --progress=plain \
  -f services/web/Dockerfile \
  -t demo/web:ci .
```

trong khi developer chạy:

```bash
docker build -t demo/web:dev ./services/web
```

**Hai lệnh có context khác nhau**, nên các quy tắc ignore, đường dẫn `COPY` và tập file đầu vào có thể khác. Đây là nguồn gây lỗi “chạy được ở máy tôi nhưng lỗi ở CI” nếu quy trình chưa thống nhất.

Quy tắc thực hành:

1. Định nghĩa context rõ ràng trong Makefile/CI/Compose, không phụ thuộc thư mục terminal ngẫu nhiên.
2. Đặt ignore file đúng context/Dockerfile; kiểm tra các file bắt buộc cho build không bị loại.
3. Không dùng toàn bộ repository làm context nếu dịch vụ chỉ cần một thư mục con, trừ khi build thực sự phụ thuộc tài nguyên cấp repository.
4. Kiểm tra context size/BuildKit progress ở cả môi trường local và CI.
5. Với remote builder, bảo vệ kênh truy cập và kiểm soát dữ liệu gửi đi; `.dockerignore` chỉ là một phần của chính sách thông tin.

## 9. Tác động đến cache và tốc độ build

Giả sử Dockerfile có:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY . .
RUN python -m compileall -q .
CMD ["python", "app.py"]
```

Nếu `COPY . .` đưa cả `debug.log`, `.git` và file cache vào bước build, những thay đổi không liên quan có thể khiến checksum đầu vào của `COPY` thay đổi, từ đó làm mất cơ hội dùng cache cho các bước phụ thuộc.

Khi những tệp đó được loại khỏi build context bằng `.dockerignore`, chúng không còn là đầu vào trực tiếp của `COPY . .`. Việc log liên tục tăng kích thước hoặc thay đổi metadata trong những thư mục đã loại **không nên tự làm vô hiệu hóa cache của bước COPY đó**.

Tuy nhiên:

- BuildKit có cơ chế đọc/truyền context theo nhu cầu, nên một bản dựng nhỏ **không luôn phải truyền toàn bộ context chưa lọc**. Mức cải thiện phải đo trên builder thực tế.
- Một thay đổi trong các file **được COPY** hoặc trong cấu hình build vẫn có thể làm invalidation cache.
- Nếu Dockerfile chỉ `COPY app.py .`, thêm quy tắc ignore cho một file không hề được sử dụng có thể không làm tốc độ build khác nhiều.
- Ignore giúp **giảm đầu vào**; còn thứ tự `COPY`/`RUN`, phân tách dependency, cache mount và multi-stage build quyết định đáng kể hiệu quả cache và dung lượng image.

Ví dụ tối ưu thứ tự cho ứng dụng có dependency:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "app.py"]
```

Khi `requirements.txt` không đổi, sửa `app.py` thường không buộc build lại lớp cài dependency. Đây là lợi ích **bổ sung** cho `.dockerignore`, không phải một tác dụng riêng của ignore.

### 9.1. Quy trình đo đạc

Để đo hiệu quả thay vì đoán:

1. Dùng một thư mục thực nghiệm không có dữ liệu nhạy cảm và thống nhất Docker context.
2. Chạy `docker build --progress=plain`; ghi lại các bước tải context và thời gian build tổng.
3. Đảm bảo ignore file lọc đúng các thư mục lớn; build lại trong cùng môi trường.
4. Sửa một tệp **bị ignore** rồi build lại: quan sát bước `COPY`/`RUN` có được dùng cache không.
5. Sửa một tệp **được COPY** rồi build lại: quan sát những bước phụ thuộc cần đánh giá lại.
6. Đối chiếu thời gian, lượng dữ liệu context và kích thước image; đừng gộp ba thước đo thành một.

Không cần vô hiệu hóa `.dockerignore` trong dự án chứa secrets để chạy phép so sánh; có thể dùng một thư mục lab nhân tạo, dữ liệu không nhạy cảm và quan sát bằng log builder.

## 10. .dockerignore khác gì .gitignore?

`.gitignore` phục vụ **Git**: hướng dẫn Git cách xem xét các tệp chưa được theo dõi và quyết định tệp nào bị ignore khi thao tác với repository. `.dockerignore` phục vụ **Docker build context**: lọc các file builder có thể nhận từ nguồn context được chọn.

| Mục tiêu | `.gitignore` | `.dockerignore` |
|---|---|---|
| Công cụ xử lý | Git | Docker builder / build context |
| Đối tượng | File trong working tree theo quy tắc Git | File được cung cấp từ build context |
| Tệp đã commit/tracked | Thêm vào .gitignore không tự loại bỏ file đã track khỏi Git | Một file tracked vẫn có thể bị loại khỏi Docker context |
| Tự động áp dụng cho công cụ kia? | Không | Không |
| Cú pháp | Quy tắc Git ignore | Quy tắc Docker patternmatcher, có `**` và `!` |
| Vị trí đánh giá | Có thể có .gitignore ở nhiều cấp | Root context hoặc file ignore theo Dockerfile được chọn |

Ví dụ một `.env` đã bị Git ignore **vẫn có thể được Docker gửi vào context** nếu không có `.dockerignore` và build dùng thư mục chứa nó. Ngược lại, `.dockerignore` loại `.env` khỏi context **không ngăn Git commit tệp đó**. Vì thế cả hai file có mục đích độc lập và phải được rà soát riêng.

## 11. Góc nhìn bảo mật: loại context trước khi COPY

Lọc dữ liệu trước khi gửi cho builder giúp giảm nguy cơ file nhạy cảm được đưa nhầm vào image hoặc truy cập từ remote build environment. Nhưng **không được coi `.dockerignore` là cơ chế bảo vệ secrets toàn diện**.

Các rủi ro vẫn tồn tại:

- Secret đã nằm trong **image layer** từ một lần build trước hoặc được lệnh `RUN` tạo ra; ignore không xóa layer cũ.
- Secret được truyền qua **`ARG`/`ENV`**, lệnh build hoặc log một cách không an toàn; ignore không kiểm soát những kênh này.
- Builder có quyền truy cập dữ liệu từ **nguồn khác** như URL, Git repository, network hoặc các context được cấu hình thêm; file ignore cục bộ không mặc nhiên lọc mọi nguồn.
- Một file chứa dữ liệu bí mật được phép vào context nhưng Dockerfile không COPY vẫn tạo rủi ro tiếp cận từ builder, đặc biệt khi dùng remote builder.
- Người vận hành chạy build từ nhầm context hoặc Dockerfile-specific ignore file thiếu quy tắc bảo vệ sẽ có tập dữ liệu gửi đi khác mong đợi.

Với secret cần thiết **trong lúc build**, ưu tiên BuildKit secret mount. Ví dụ cú pháp:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

Secret phải được cung cấp theo cơ chế an toàn của builder/CI. Nội dung secret không tự được lưu thành filesystem layer từ secret mount, **trừ khi lệnh build chủ động sao chép hoặc làm lộ nó**. Nếu ứng dụng cần secret ở runtime, cấp qua cơ chế quản lý secrets của môi trường chạy thay vì build vào image.

Kết hợp `.dockerignore` với kiểm tra Dockerfile, pin base image/digest, rà quét dependency và artifact, quản lý provenance/SBOM, phân quyền Docker daemon và chính sách CI/CD. Một pattern ignore đúng **không chứng minh** image cuối không chứa bí mật hoặc lỗ hổng.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Build gửi context lớn bất thường | Context chứa `.git`, dependency, artifact, cache hoặc data chưa lọc | Xác nhận đối số context, liệt kê nhóm thư mục lớn và thêm ignore đúng phạm vi |
| `COPY file ...` báo not found | File bị ignore hoặc nằm ngoài context | Kiểm tra `.dockerignore`, vị trí context và đường dẫn nguồn `COPY` |
| Local build thành công, CI thất bại | Dockerfile, context hoặc file ignore được chọn khác nhau | So sánh chính xác `docker build -f ... CONTEXT` và cấu hình Compose/CI |
| Quy tắc `!` không hoạt động như dự kiến | Bị quy tắc khớp sau cùng loại lại, hoặc đường dẫn cha bị ảnh hưởng | Kiểm tra thứ tự từng pattern, viết ví dụ tối giản rồi build lại |
| Bỏ file log khỏi context nhưng cache vẫn miss | File được COPY khác thay đổi, build args hoặc bước khác invalidation | Đọc `--progress=plain`, kiểm tra thứ tự COPY/RUN và các đầu vào |
| File `.env` vẫn có trong image | File không bị lọc ở context đang dùng hoặc được tạo/sao chép từ nguồn khác | Kiểm tra context thực tế, Dockerfile-specific ignore và layer của image; không chỉ xem workspace |
| Dockerfile hoặc .dockerignore bị ignore nhưng build vẫn chạy | Tệp điều khiển vẫn được builder nhận vì cần cho build | Phân biệt tệp điều khiển và tệp COPY; không suy luận ignore hoàn toàn chặn parser |
| `docker compose build` đưa quá nhiều file | `build.context` đang trỏ tới gốc repository không cần thiết | Thu hẹp context, đặt ignore phù hợp với đúng context |
| Không thấy khác biệt tốc độ sau khi thêm ignore | BuildKit đã truyền context theo nhu cầu hoặc các file bị loại không được dùng | Đo trong môi trường sạch/được kiểm soát và tối ưu thứ tự layer |
| Image vẫn lớn sau khi context đã nhỏ | Image có base image/dependency/artifact lớn; context size khác image size | `docker history`, `docker image inspect`, `docker system df -v` và tối ưu Dockerfile |

### 12.1. Bộ lệnh tham khảo

```bash
# Xem builder đang nhận những file cần thiết từ context nào.
docker build --progress=plain -t demo/context-filter:1 .

# Đọc các bước tạo filesystem và metadata image.
docker history --no-trunc demo/context-filter:1
docker image inspect demo/context-filter:1 \
  --format 'Size={{.Size}} Cmd={{json .Config.Cmd}}'

# Quan sát image đang dùng và dung lượng lưu trữ.
docker image ls demo/context-filter
docker system df -v
```

Các số liệu từ `docker history`, `image inspect` và `system df` **không đo cùng một đại lượng**. Đặc biệt, kích thước context được chuyển tới builder không đồng nghĩa dung lượng nén của image trên registry hoặc dung lượng vật lý có thể thu hồi từ Docker host.

## 13. Câu hỏi tự kiểm tra

1. Dấu `.` cuối lệnh `docker build -t demo/app:1 .` có ý nghĩa gì? Nó khác gì với `-f docker/prod.Dockerfile`?
2. Nếu một dự án có `.gitignore` loại `.env` nhưng không có `.dockerignore`, có thể khẳng định `.env` không bao giờ vào Docker context không?
3. Trong ba dòng `*.md`, `!README*.md`, `README-secret.md`, tệp `README-secret.md` có được giữ lại không? Vì sao?
4. Hai mẫu `*.log` và `**/*.log` giúp kiểm soát những cấp đường dẫn nào?
5. `COPY . .` và `COPY app.py .` khác nhau thế nào về phạm vi các file đầu vào có thể gây cache miss?
6. Tại sao `COPY .env /app/.env` báo không tìm thấy file dù `.env` còn nằm trên máy developer?
7. Khi dùng `docker build -f docker/build.Dockerfile .`, `.dockerignore` ở đâu là mặc định? File ignore riêng cho Dockerfile sẽ có tên/vị trí nào?
8. `.dockerignore` có tự làm một image đã build trước đó xóa những secret trong layer cũ không?
9. Vì sao context có dung lượng nhỏ chưa chắc cho image nhỏ hoặc build nhanh hơn đáng kể?
10. Trong Compose, `build.context: ./services/web` thay đổi việc chọn ignore file ra sao?
11. Tại sao một file bị ignore khỏi local context không đồng nghĩa tất cả remote/named build context đều không thể cung cấp file tương tự?
12. Cần phối hợp `.dockerignore` với những cơ chế nào khi build image phục vụ production?

### Gợi ý đối chiếu

- **Câu 1–2:** Context là đầu vào filesystem của builder; `-f` chọn Dockerfile. Git ignore không thay thế Docker ignore.
- **Câu 3–4:** Quy tắc khớp cuối cùng quyết định kết quả; `**` dùng để khớp nhiều cấp thư mục.
- **Câu 5–6:** `COPY . .` phụ thuộc nhiều file hơn; file đã ignore không phải nguồn COPY từ local context.
- **Câu 7–8:** Ignore mặc định nằm ở gốc context hoặc file riêng cạnh Dockerfile có độ ưu tiên; ignore không xóa secret đã vào các layer của image cũ.
- **Câu 9–10:** Context size, cache và image size là đại lượng khác nhau; Compose chọn context dựa trên `build.context`.
- **Câu 11–12:** Ignore cục bộ không tự áp dụng cho mọi nguồn dữ liệu; cần secret mount, kiểm soát builder, dependency, provenance và quản lý runtime.

Hiểu đúng `.dockerignore` giúp người học quản lý dữ liệu nào được đưa vào build context, hạn chế gửi file thừa, giảm biến động cache và phát hiện sớm lỗi `COPY`. Khi phối hợp với Dockerfile có thứ tự hợp lý, BuildKit, multi-stage build và chính sách bảo vệ dữ liệu, đây là một bước nhỏ nhưng thiết thực để tối ưu bản dựng Docker có thể tái lập và vận hành an toàn.
