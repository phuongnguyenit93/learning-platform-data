# Thiết kế hành động đồng bộ, khởi động lại hoặc build lại khi tệp thay đổi

## 1. Bài toán: sửa một tệp thì Compose nên làm gì?

Trong một stack phát triển dùng Docker Compose, cùng một thao tác **lưu tệp trên máy host** có thể đòi hỏi những hành động khác nhau:

- Sửa một file văn bản mà ứng dụng **đọc lại trên mỗi request**: chỉ cần **đồng bộ file** vào container.
- Sửa một file cấu hình mà ứng dụng **chỉ nạp lúc khởi động**: phải đưa nội dung mới vào container **và khởi động lại tiến trình**.
- Sửa file vốn đã **bind mount** và chỉ được đọc ở startup: file đã hiện diện trong container; chỉ cần **restart** để nạp lại.
- Sửa Dockerfile, thư viện hoặc các gói phụ thuộc được cài vào image: thường phải **rebuild image và recreate container**.

Nếu dùng một hành động cho tất cả, vòng lặp phát triển có thể quá chậm, hoặc nguy hiểm hơn là **tưởng code/config đã cập nhật nhưng container đang chạy vẫn dùng phiên bản cũ**.

Ví dụ với API Python:

```text
content/message.txt   -> dữ liệu đọc lại mỗi HTTP request -> sync
config/banner.txt     -> giá trị đọc một lần khi Python start -> sync+restart
runtime/boot.txt      -> bind mount, đọc một lần khi start -> restart
Dockerfile            -> ENV và các lớp image thay đổi -> rebuild
app.py                -> mã Python được nạp vào tiến trình -> rebuild (theo thiết kế lab)
```

Bài **“Thiết kế hành động đồng bộ, khởi động lại hoặc build lại khi tệp thay đổi”** thuộc chương **Quy trình phát triển** của module **DEVOPS_DOCKER_COMPOSE**. Bên cạnh khai báo service, network, volume, biến môi trường, healthcheck và phụ thuộc, mục tiêu là thiết kế một **development feedback loop nhanh, đúng và có thể tái tạo** bằng Compose Develop/Watch.

Sau bài học, bạn có thể:

1. Phân biệt các hành động `sync`, `restart`, `sync+restart` và `rebuild` theo vòng đời của tệp và ứng dụng.
2. Dùng `develop.watch` với `docker compose watch` hoặc `docker compose up --watch` ở phiên bản hỗ trợ.
3. Lựa chọn `path`, `target` và `ignore` để theo dõi đúng phạm vi, tránh file rác gây cập nhật liên tục.
4. Hiểu giới hạn của bind mount, writable layer, volume bền vững, quyền người dùng và rebuild.
5. Tự chạy một lab có bốn phép thử và xác minh bằng HTTP response, container ID, healthcheck, log.
6. Biết chuyển từ workflow phát triển sang build/test/deploy có kiểm soát; không dùng Watch làm cơ chế phát hành production.

> **Phạm vi:** Ví dụ sử dụng Docker Compose V2 và Linux container. Các hành động Watch phát triển theo phiên bản Compose, vì vậy hãy kiểm tra `docker compose version` và `docker compose watch --help` trên máy thực tế. Không áp dụng nguyên xi lab phát triển cho production.

## 2. Phân biệt bốn hành động trước khi viết YAML

| Hành động | File mới đi vào container bằng cách nào? | Tiến trình ứng dụng có khởi động lại? | Image có build lại? | Dùng khi nào? |
| --- | --- | --- | --- | --- |
| `sync` | Compose đồng bộ tệp từ host tới `target` | **Không** do hành động này | **Không** | Hot reload, static content, code được watcher của runtime nạp lại |
| `restart` | **Không đồng bộ**; cần file đã hiện diện qua bind mount hoặc cơ chế khác | **Có** | **Không** | Cấu hình trên bind mount chỉ được đọc lúc process start |
| `sync+restart` | Đồng bộ nội dung vào container rồi restart | **Có** | **Không** | Config/script nằm trong filesystem container, ứng dụng chỉ nạp lúc startup |
| `rebuild` | Build image mới từ build context; Compose cập nhật/tạo lại service container | **Có** thông qua vòng đời container mới | **Có** | Dockerfile, dependency manifest/lockfile, artifact cần build |

### 2.1. `sync` nhanh nhưng cần ứng dụng có khả năng thấy thay đổi

Compose Watch không tự tạo “hot reload” cho mọi chương trình. Nó chỉ đưa file mới tới đường dẫn container theo quy tắc đồng bộ. **Ai dùng file và dùng lúc nào** là trách nhiệm của ứng dụng.

Ví dụ:

- Web server đọc file HTML từ filesystem ở mỗi request: sync đủ để response mới xuất hiện.
- Python process import module lúc startup, không có autoreloader: sync file `.py` không khiến code đã import tự chạy lại.
- Node dev server có HMR/file watcher đúng cách: sync source có thể kích hoạt reload mà không cần restart container.

Vì vậy lựa chọn `sync` không chỉ dựa vào phần mở rộng `.py`, `.js` hoặc `.html`; hãy xem **cơ chế nạp lại thật của tiến trình**.

### 2.2. `restart` không thay nội dung image hay biến runtime đã cấp

Restart container **không build image mới** và không tự sao chép một file chỉ có trên host nếu file ấy chưa được mount/sync. Nó cũng không tạo lại container với giá trị `environment`/`ports` mới trong cấu hình Compose.

Ví dụ cấu hình runtime được **bind mount** đến container và app chỉ đọc khi start: bạn thay file host, restart sẽ khiến app đọc lại. Nhưng nếu chỉ sửa Dockerfile `ENV FEATURE=v2` rồi restart, tiến trình vẫn chạy với **image/container configuration đã tạo**. Cần build/recreate phù hợp.

### 2.3. `sync+restart` khác `restart` ở bước chuyển file

Giả sử `./config/app.ini` **không bind mount** vào container và hiện chỉ tồn tại bản copy lúc build. Nếu Watch chỉ `restart` khi bạn sửa file host, container không tự nhận bản config mới. Ngược lại `sync+restart` có hai bước:

```text
Host config thay đổi
        |
        v
Compose đồng bộ sang /app/config trong container
        |
        v
Restart tiến trình/container hiện có
        |
        v
Ứng dụng đọc bản config mới lúc startup
```

Khác biệt này rất quan trọng với ứng dụng dùng startup-only configuration.

### 2.4. `rebuild` phù hợp khi lớp image phải thay đổi

Nếu bạn thay `requirements.txt` và Dockerfile có `RUN pip install ...`, chỉ sync `requirements.txt` không cài lại thư viện. Tương tự với `package-lock.json` hoặc các dependency tạo native binary. Cần build image lại và cập nhật container từ image mới.

Rebuild có thể mất thời gian, nhưng đưa thay đổi dependency vào **artifact image có thể tái tạo**. Với code cần compile/bundle ở build time, rebuild có thể cần thiết ngay cả khi source file rất nhỏ.

**Nguyên tắc chọn hành động:** Hỏi “thay đổi có cần *chuyển file*, *nạp lại process* hay *thay artifact image*?” rồi chọn hành động nhỏ nhất **vẫn đủ đúng**.

## 3. Compose Develop/Watch hoạt động ở đâu trong vòng đời?

Từ góc nhìn phát triển:

```mermaid
flowchart TD
    F["Developer lưu file trên host"] --> D{"Loại thay đổi?"}
    D -->|Dữ liệu được đọc động| S["sync vào container"]
    D -->|Config đã bind mount| R["restart process/container"]
    D -->|Config chỉ có trong container| SR["sync+restart"]
    D -->|Dockerfile/dependency/build artifact| B["rebuild image + recreate"]
    S --> V["Kiểm tra response/log"]
    R --> V
    SR --> V
    B --> V
    V --> C{"Đúng hành vi mong đợi?"}
    C -->|Chưa| X["Inspect watch output, path, user, image, mount"]
    C -->|Đúng| E["Tiếp tục phát triển/test"]
```

Hai lệnh thường gặp:

```bash
# Khi đã có một stack, chạy vòng theo dõi tệp (foreground)
docker compose watch

# Khởi động service và theo dõi thay đổi trong cùng workflow
docker compose up --watch
```

Chúng phụ thuộc vào `develop.watch` trong mô hình Compose và yêu cầu phiên bản Compose tương thích. Lệnh watch là một **quá trình cần duy trì hoạt động**; nếu terminal Watch bị dừng, thay đổi tệp sau đó không còn được Compose tự xử lý.

### 3.1. `docker compose up -d` một mình không bật file watcher

Khai báo `develop.watch` **không có nghĩa mọi lệnh `up -d` từ đó đều tự theo dõi file vĩnh viễn**. Bạn cần dùng đúng cách khởi chạy Watch, ví dụ giữ `docker compose watch` chạy trong terminal riêng hoặc dùng chế độ `up --watch` được hỗ trợ.

Trong lab, chúng ta sẽ:

1. `build` và `up -d` để có stack sẵn sàng.
2. Mở **terminal thứ nhất** chạy `docker compose watch`, giữ phiên đó hoạt động.
3. Ở **terminal thứ hai** sửa file host và gọi HTTP để kiểm tra.

Cách này tách việc quan sát logs/events của Watch khỏi lệnh thao tác với filesystem.

### 3.2. Đồng bộ khác bind mount

**Bind mount** trình bày thư mục/file host trực tiếp ở một đường dẫn container theo cơ chế mount. **Watch sync** chủ động chuyển file thay đổi từ host sang filesystem container.

| Tiêu chí | Bind mount | Compose Watch `sync` |
| --- | --- | --- |
| Cơ chế | Mount source host vào container | Theo dõi host path rồi copy/sync thay đổi |
| Ghi từ container trở lại source host | Có thể xảy ra nếu mount RW và quyền cho phép | Không phải đồng bộ hai chiều kiểu filesystem shared |
| Hỗ trợ thay đổi sau khi save | File host nhìn thấy qua mount | Watch phải đang chạy, phải theo dõi đúng path |
| Có tự restart app? | Không | `sync` đơn thuần **không** |
| Vòng đời khi recreate | Bind mount được gắn lại nếu Compose còn khai báo | Dữ liệu chỉ sync vào writable layer có thể mất khi recreate; cần build/initial sync phù hợp |
| Rủi ro | Mount che file image; RW có thể sửa host | Quyền target, bỏ sót file, file cũ khi watcher dừng |

Không nên đồng thời **bind mount RW và Watch sync chính cùng một directory target** mà không có lý do rõ ràng: hai cơ chế có thể chồng lấn, làm khó xác định nguồn dữ liệu thật. Bài lab chỉ dùng bind mount cho một directory riêng, còn hai directory khác do Watch sync.

## 4. Cú pháp `develop.watch` và vai trò các trường

Ví dụ khung:

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - "__pycache__/"
            - "*.tmp"

        - action: sync+restart
          path: ./config
          target: /app/config

        - action: restart
          path: ./runtime/boot.txt

        - action: rebuild
          path: ./Dockerfile
```

Ý nghĩa:

- `develop.watch` là danh sách quy tắc; mỗi quy tắc xác định **nguồn thay đổi** và **hành động cần làm**.
- `action` là `sync`, `sync+restart`, `restart` hoặc `rebuild`; một số bản Compose hiện đại còn có hành động khác như `sync+exec`, nhưng không cần cho lab này.
- `path` trỏ tới file hoặc directory **ở host**, tương đối theo quy tắc Compose project/base path.
- `target` là đường dẫn **trong container** cho những hành động đồng bộ; `restart`/`rebuild` không đồng bộ theo target.
- `ignore` giúp bỏ qua những tệp không cần kích hoạt rule. Đối với rule có `path` là directory, pattern thường được hiểu tương đối với directory ấy theo cú pháp Watch được hỗ trợ.

**Lưu ý quan trọng về phiên bản:** Không phải tất cả các Compose CLI cũ đều hiểu mọi hành động (`restart` hoặc `sync+restart`). Trước khi chạy, kiểm tra `docker compose version` và `docker compose config --quiet`. Nếu máy thiếu tính năng, **cập nhật Compose** hoặc tạm thực hiện thao tác thủ công tương đương; không đổi bừa `action` khiến hành vi khác mục tiêu.

### 4.1. `path` là đường dẫn host; `target` là đường dẫn container

Ví dụ:

```yaml
develop:
  watch:
    - action: sync
      path: ./templates
      target: /app/templates
```

Khi một file `./templates/welcome.html` đổi, Watch sẽ cố đồng bộ file dưới `/app/templates` theo quan hệ đường dẫn tương ứng. Trong ứng dụng, mã đọc **`/app/templates/welcome.html`**, không đọc chuỗi `./templates` trên host.

Từ container, `localhost` và hệ thống file cũng có ngữ cảnh riêng; đừng nhầm project directory của host với current working directory trong container.

### 4.2. `ignore` chỉ nên bỏ qua những thứ không cần thiết

Ví dụ:

```yaml
develop:
  watch:
    - action: sync
      path: ./src
      target: /app/src
      ignore:
        - "__pycache__/"
        - "*.pyc"
        - "*.log"
```

Những file như cache Python, log, backup editor hoặc output build có thể thay đổi liên tục, tạo vòng lặp Watch và làm chậm máy. Tuy nhiên **đừng ignore những file cần thiết**; nếu file test fixture hay template thực sự được ứng dụng đọc, bỏ qua nó sẽ làm môi trường dev dùng dữ liệu cũ.

`.dockerignore` kiểm soát **file gửi vào build context**, còn `develop.watch.ignore` thể hiện ý định **bỏ qua thay đổi khi theo dõi**. Những quy tắc có thể có tương tác theo Compose version, nhưng không nên cho rằng chúng luôn đồng nghĩa. Cần kiểm tra cả hai khi debug việc “file sửa rồi không thấy cập nhật”.

### 4.3. Quyền ghi target và công cụ trong image

Watch sync cần có khả năng thao tác filesystem tại `target`. Hãy lưu ý:

- Target directory nên tồn tại hoặc có khả năng được tạo theo cơ chế Watch đang dùng.
- User thực tế của container phải có quyền ghi target khi cần sync.
- Một số triển khai Compose Watch cần các tiện ích filesystem cơ bản trong image (ví dụ `stat`, `mkdir`, `rmdir`).
- Với image chạy non-root, đặt ownership cho thư mục đích ở build time theo nguyên tắc tối thiểu.

Một mẫu Dockerfile cho non-root (chỉ minh họa cách cấp quyền):

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
RUN addgroup -S app && adduser -S app -G app \
    && mkdir -p /app/src \
    && chown -R app:app /app
USER app
```

Nếu file được `COPY` thêm sau bước `chown` với owner root, có thể cần `COPY --chown=app:app ...`. **Không sửa lỗi sync bằng cách `chmod -R 777` hoặc chạy root cho mọi dịch vụ production.**

### 4.4. Tệp mới, xóa tệp và sự kiện filesystem

Một rule theo dõi directory có thể xử lý thêm/sửa/xóa file trong phạm vi của nó; cách vận chuyển event và thời điểm đồng bộ phụ thuộc Watch, filesystem host và Docker Desktop/Engine.

Nếu thay đổi không kích hoạt:

1. Kiểm tra terminal Watch có còn chạy và có báo lỗi không.
2. Kiểm tra file được sửa có nằm **trong `path`** và không bị `ignore` hay `.dockerignore` loại bỏ không.
3. Kiểm tra build context, source path tương đối và Docker context.
4. Kiểm tra quyền của target và mount nào đang che target.
5. Đọc nội dung thực trong container; không chỉ dựa vào log “synced”.

## 5. Lab end-to-end: Python HTTP app với bốn hành động

Lab dùng Python standard library, **không cần cài thư viện**. Một HTTP request tới `http://127.0.0.1:8098/` trả về bốn dòng:

```text
content=hello-v1
banner=banner-v1
boot=boot-v1
image=build-v1
```

Nguồn dữ liệu của chúng khác nhau:

| Dòng response | Được nạp khi nào? | Nguồn trên host | Hành động Watch |
| --- | --- | --- | --- |
| `content` | Mỗi HTTP request | `content/message.txt` | `sync` |
| `banner` | Một lần khi Python process start | `config/banner.txt` | `sync+restart` |
| `boot` | Một lần khi Python process start | `runtime/boot.txt`, đã bind mount | `restart` |
| `image` | Giá trị ENV đóng vào image qua Dockerfile | `Dockerfile` | `rebuild` |

Chúng ta còn theo dõi `app.py` bằng `rebuild`: trong lab không có Python autoreloader, nên thay source Python phải đưa code mới vào image và chạy tiến trình mới.

### 5.1. Điều kiện và cấu trúc lab

Yêu cầu:

- Docker Engine và Compose V2 tương thích các `develop.watch.action` sử dụng.
- Có thể tải image `python:3.12-alpine`.
- Có công cụ HTTP client trên host như `curl` hoặc `curl.exe` trên Windows.
- Host port `127.0.0.1:8098` chưa được dùng bởi service khác.
- Tạo một thư mục lab riêng, ví dụ `compose-watch-actions-lab/`; không trộn với project/secret thực.

Cây thư mục:

```text
compose-watch-actions-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── app.py
├── content/
│   └── message.txt
├── config/
│   └── banner.txt
└── runtime/
    └── boot.txt
```

Tạo **ba thư mục** `content`, `config`, `runtime` và các file văn bản tương ứng. File văn bản chứa một dòng, không cần dấu nháy:

```text
# content/message.txt
hello-v1

# config/banner.txt
banner-v1

# runtime/boot.txt
boot-v1
```

Ba phần trên minh họa **ba file riêng**; đừng đặt dòng `# content/message.txt` vào nội dung file. Chỉ sửa những file của thư mục lab, vì lệnh ghi đè file sẽ làm mất nội dung cũ nếu dùng nhầm project.

### 5.2. `app.py` — cố ý khác nhau giữa giá trị động và startup-only

Tạo file `app.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def read_value(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").strip()


# Hai giá trị dưới đây chỉ được nạp một lần khi Python process start.
BANNER = read_value("/app/config/banner.txt")
BOOT = read_value("/app/runtime/boot.txt")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return

        # File này được đọc lại MỖI request, nên sync đủ để thay response.
        content = read_value("/app/content/message.txt")
        body = (
            f"content={content}\n"
            f"banner={BANNER}\n"
            f"boot={BOOT}\n"
            f"image={os.environ.get('IMAGE_MARKER', 'unknown')}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


print(
    f"process-start banner={BANNER} boot={BOOT} "
    f"image={os.environ.get('IMAGE_MARKER')}",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Giải thích:

- `read_value("/app/content/message.txt")` nằm trong `do_GET`: mỗi HTTP request đọc file một lần. Vì vậy sync là đủ để response thay đổi.
- `BANNER` và `BOOT` được tính **ngoài Handler, khi module Python được nạp**. Nếu file bên dưới đổi mà process không restart, hai biến trong bộ nhớ vẫn cũ.
- `IMAGE_MARKER` là environment của container được nhận lúc container tạo/chạy. Nó không tự đổi khi một Dockerfile trên host bị sửa.
- HTTP server bind `0.0.0.0:8000` trong container để Docker port mapping có thể truy cập.
- Lab không xử lý bảo mật, giới hạn tài nguyên hay graceful shutdown đầy đủ; chỉ là ứng dụng minh họa việc nạp file.

### 5.3. `Dockerfile` — đóng nguồn ứng dụng và marker vào image

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

ENV IMAGE_MARKER=build-v1

COPY app.py /app/app.py
COPY content/ /app/content/
COPY config/ /app/config/

# Directory dành cho bind mount runtime; không bake dữ liệu runtime vào image.
RUN mkdir -p /app/runtime

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

Lệnh `COPY` bảo đảm image ban đầu có `message.txt` và `banner.txt`. Điều này quan trọng: dữ liệu được sync khi phát triển **không nên là nguồn duy nhất** để build artifact có thể tái tạo. Khi `rebuild`, image sẽ nhận nội dung hiện tại từ build context.

`ENV IMAGE_MARKER=build-v1` được đóng vào image. Trong bước rebuild, chúng ta sửa thành `build-v2` để thấy rõ image và container được cập nhật.

### 5.4. `.dockerignore` — không đóng dữ liệu host không cần thiết vào image

```dockerignore
.git/
__pycache__/
*.pyc
*.log
*.tmp
runtime/
.env
.env.*
secrets/
```

Giải thích: thư mục `runtime` được bind mount khi chạy, nên **không cần** được gửi vào build context; không nên vô tình bake dữ liệu runtime hoặc secrets vào image.

**Đừng bỏ `content/` hoặc `config/` khỏi build context** trong lab này, vì Dockerfile cần `COPY` hai thư mục để tạo image có nội dung sẵn có sau khi container được recreate.

### 5.5. `compose.yaml` — bốn rule Watch trong một service

```yaml
services:
  web:
    build:
      context: .
    image: compose-watch-actions:dev
    ports:
      - "127.0.0.1:8098:8000"
    volumes:
      - type: bind
        source: ./runtime
        target: /app/runtime
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 5
      start_period: 3s
    develop:
      watch:
        - action: sync
          path: ./content
          target: /app/content
          ignore:
            - "*.tmp"

        - action: sync+restart
          path: ./config
          target: /app/config
          ignore:
            - "*.bak"

        - action: restart
          path: ./runtime/boot.txt

        - action: rebuild
          path: ./app.py

        - action: rebuild
          path: ./Dockerfile
```

**Điểm cần quan sát trong Compose:**

- Chỉ publish host port `8098` trên `127.0.0.1` cho máy phát triển. Cổng container của Python là `8000`.
- Bind mount `./runtime` là **read-only**, source phải có sẵn vì `create_host_path: false`; nó tách biệt với `content`/`config` do Watch sync.
- HTTP healthcheck chạy trong container, gọi `127.0.0.1:8000` của chính container; `up --wait` có thể dùng probe này để chờ ứng dụng chạy.
- `develop.watch` mô tả hành động theo host file change; bản Compose thiếu support sẽ không chạy được đúng workflow.
- Không có named volume vì lab không lưu dữ liệu nghiệp vụ. Với project thật, đặt database/upload vào volume riêng, không sync nhầm lên đó.

### 5.6. Preflight và khởi động ban đầu

Từ thư mục lab:

```bash
docker compose version
docker compose watch --help
docker compose -p watch-actions-lab config --quiet
docker compose -p watch-actions-lab config

# Build image hiện tại, sau đó chạy web ở chế độ nền
docker compose -p watch-actions-lab build web
docker compose -p watch-actions-lab up -d --no-build --wait web

docker compose -p watch-actions-lab ps
curl -sS http://127.0.0.1:8098/
```

Nếu Compose V2 trên máy không hỗ trợ `--wait`, dùng `up -d --no-build web` rồi quan sát `ps`, `logs` và thử HTTP đến khi sẵn sàng. Nếu `config` báo không hỗ trợ một hành động Watch, cần nâng cấp Compose trước khi thử đầy đủ; không được coi đó là lỗi code Python.

Kết quả HTTP đầu tiên dự kiến:

```text
content=hello-v1
banner=banner-v1
boot=boot-v1
image=build-v1
```

Trên Windows PowerShell, `curl` có thể là alias của `Invoke-WebRequest`; sử dụng `curl.exe -sS http://127.0.0.1:8098/` để nhận output text theo cú pháp minh họa.

### 5.7. Mở terminal Watch, không đóng giữa các bước

Trong **terminal A**, tại đúng thư mục lab:

```bash
docker compose -p watch-actions-lab watch
```

Giữ terminal A chạy để Compose theo dõi file. Trong **terminal B**, cũng tại thư mục lab, sửa file và kiểm tra HTTP. Nếu bạn dùng lệnh `docker compose up --watch` thay thế, không chạy hai watcher đồng thời trên cùng project nếu không có lý do rõ ràng.

Sau mỗi lần sửa, nhìn output của terminal A để biết rule đã kích hoạt và xử lý thành công hay gặp lỗi permission/build. **Không suy đoán tác vụ đã chạy chỉ vì editor báo lưu file thành công.**

## 6. Phép thử A — `sync`: thay nội dung, tiến trình không restart

Mở `content/message.txt` và thay:

```diff
-hello-v1
+hello-v2
```

Lưu file trong terminal/editor B. Vì Watch có:

```yaml
- action: sync
  path: ./content
  target: /app/content
```

Compose sẽ đồng bộ nội dung mới đến `/app/content/message.txt`. Python đọc file ở **mỗi request**, nên không cần restart.

Kiểm tra:

```bash
curl -sS http://127.0.0.1:8098/
docker compose -p watch-actions-lab exec -T web cat /app/content/message.txt
```

Kết quả mong đợi:

```text
content=hello-v2
banner=banner-v1
boot=boot-v1
image=build-v1
```

Lấy container ID trước và sau để đối chiếu:

```bash
docker compose -p watch-actions-lab ps -q web
```

Với `sync` đơn thuần, container ID dự kiến giữ nguyên; tiến trình Python không phải restart vì file chỉ là dữ liệu được đọc động.

**Không suy rộng rằng `sync` luôn làm app cập nhật response.** Trong một ứng dụng khác, nếu file được cache trong memory, thì dù Watch báo sync thành công, response có thể vẫn cũ. Khi đó cần reload trong ứng dụng, `sync+restart` hoặc cơ chế HMR phù hợp.

### 6.1. Nếu response chưa đổi

Kiểm tra tuần tự:

1. Terminal A có log `sync` tương ứng và không báo lỗi?
2. `cat /app/content/message.txt` đã là `hello-v2`?
3. Ứng dụng đọc file này ở mỗi request, hay vẫn dùng cache/giá trị nạp lúc startup?
4. Host có đang sửa đúng `content/message.txt` trong project mà Watch theo dõi?
5. Đường dẫn có bị mount khác che mất hoặc file bị `ignore` không?

Đừng vội `docker compose build`: nếu file đã được sync nhưng app cache trong process, rebuild có thể làm response đổi nhưng che khuất việc bạn chọn sai hành động.

## 7. Phép thử B — `sync+restart`: cập nhật config đọc lúc startup

Mở `config/banner.txt`, đổi:

```diff
-banner-v1
+banner-v2
```

Rule:

```yaml
- action: sync+restart
  path: ./config
  target: /app/config
```

Khi watcher xử lý file:

1. Đồng bộ `banner-v2` đến `/app/config/banner.txt` trong container.
2. Restart service container/tiến trình để Python chạy lại `app.py`.
3. Khi Python start mới, biến `BANNER` được nạp từ file đã sync.

Gọi:

```bash
curl -sS http://127.0.0.1:8098/
docker compose -p watch-actions-lab exec -T web cat /app/config/banner.txt
docker compose -p watch-actions-lab logs --tail=30 web
```

Kết quả dự kiến:

```text
content=hello-v2
banner=banner-v2
boot=boot-v1
image=build-v1
```

Trong logs, một dòng `process-start banner=banner-v2` mới có thể xuất hiện sau hành động. Container ID **thường vẫn giữ nguyên khi chỉ restart**; điều bạn muốn xác minh là **tiến trình đã khởi động lại** và response đọc đúng banner mới.

### Tại sao `restart` đơn thuần không đủ cho `config`?

`config/banner.txt` không có bind mount trong Compose. Nó được `COPY` vào image ở lúc build, và sau đó được cập nhật bởi Watch sync. Nếu chỉ khai báo `restart` khi host file đổi, container có thể restart nhưng vẫn đọc `banner-v1` từ filesystem cũ. **Bước sync là bắt buộc theo kiến trúc lab.**

### Nếu Watch có nhiều sự kiện khi editor lưu file

Một số editor ghi tệp tạm rồi rename, hoặc thực hiện nhiều filesystem events cho một lần save. Watch có thể xử lý nhiều sự kiện gần nhau. Không nên khẳng định mỗi save chỉ tạo đúng một restart theo mọi platform.

Với ứng dụng startup nặng, hãy giới hạn rule, tránh sync file tạm và cân nhắc cơ chế reload trong ứng dụng để giảm chi phí.

## 8. Phép thử C — `restart`: cấu hình đã ở container qua bind mount

Trong `compose.yaml`, host directory `./runtime` đã được bind mount read-only vào `/app/runtime`. Vì vậy file `runtime/boot.txt` hiện trong container **không cần Watch sync**.

Mở `runtime/boot.txt`, đổi:

```diff
-boot-v1
+boot-v2
```

Rule:

```yaml
- action: restart
  path: ./runtime/boot.txt
```

Sau khi Watch phát hiện, Compose restart service để Python đọc lại `BOOT` từ mount đã cập nhật.

```bash
curl -sS http://127.0.0.1:8098/
docker compose -p watch-actions-lab exec -T web cat /app/runtime/boot.txt
docker compose -p watch-actions-lab logs --tail=30 web
```

Kết quả dự kiến:

```text
content=hello-v2
banner=banner-v2
boot=boot-v2
image=build-v1
```

**Hai điều cần chứng minh:**

- Vì `runtime` được bind mount, file host mới đã có sẵn ở `/app/runtime/boot.txt`; không cần sync.
- Vì Python chỉ đọc `BOOT` một lần lúc start, restart mới khiến response dùng giá trị `boot-v2`.

Trong lab, chúng ta bind **cả directory** `runtime` chứ không bind riêng một file. Cách này giảm rủi ro một số trình soạn thảo thay thế file bằng atomic rename làm single-file bind mount tiếp tục trỏ inode cũ trên vài nền tảng. Tuy nhiên bind directory có thể **che** các file sẵn có ở cùng directory trong image; chỉ áp dụng khi thiết kế đường dẫn phù hợp.

### 8.1. `restart` không phải recreate

Nếu bạn đồng thời sửa `environment.APP_MODE` trong `compose.yaml` rồi chỉ chạy restart, giá trị môi trường đã được cấp lúc tạo container **không tự cập nhật**. Đối với thay đổi model Compose như env, ports, mounts hoặc healthcheck, cần chạy `docker compose up` để Compose đối chiếu cấu hình và tạo lại container nếu cần.

Vì vậy đừng dùng Watch `restart` như cơ chế chung cho **thay đổi nội dung chính file Compose**; một thay đổi có thể yêu cầu recreate để áp dụng.

## 9. Phép thử D — `rebuild`: cập nhật image và recreate container

Mở `Dockerfile`, sửa:

```diff
-ENV IMAGE_MARKER=build-v1
+ENV IMAGE_MARKER=build-v2
```

Rule:

```yaml
- action: rebuild
  path: ./Dockerfile
```

Khi Watch thấy Dockerfile đổi:

1. Compose build image `compose-watch-actions:dev` từ build context hiện tại.
2. Compose cập nhật service container để chạy image mới; trong luồng rebuild, container thường được recreate.
3. Giá trị `IMAGE_MARKER` mới được cấp khi container mới khởi động.

Gọi:

```bash
docker compose -p watch-actions-lab ps
docker compose -p watch-actions-lab ps -q web
docker compose -p watch-actions-lab images
curl -sS http://127.0.0.1:8098/
```

Kết quả dự kiến:

```text
content=hello-v2
banner=banner-v2
boot=boot-v2
image=build-v2
```

Do Dockerfile `COPY content/` và `COPY config/` từ source hiện tại, image mới cũng mang `hello-v2` và `banner-v2`; bind mount `runtime` vẫn hiển thị `boot-v2` từ host.

**Đối chiếu container ID:** Lưu giá trị `docker compose ps -q web` trước và sau bước rebuild. Khi Compose recreate service từ image mới, ID container thay đổi. Không dùng PID bên trong container làm dấu hiệu duy nhất: một tiến trình Python mới trong container mới vẫn có thể có PID giống tiến trình của container cũ (ví dụ PID 1).

### 9.1. Rebuild không đồng nghĩa xóa volume

Nếu service thật mount named volume cho database/upload, rebuild image thường không xóa named volume. Nhưng data đó **không tự migrate** theo image. Cần kiểm tra tương thích schema, backup và cách ứng dụng phục hồi sau recreate.

Trong lab không có named volume, nhưng file đã sync vào writable layer của container **có thể mất khi container được recreate**. Chính vì vậy Dockerfile `COPY content/` và `COPY config/` là quan trọng để image mới tái tạo được trạng thái cần thiết.

### 9.2. Chỉnh `app.py` thì sao?

Rule cuối:

```yaml
- action: rebuild
  path: ./app.py
```

được chọn vì Python trong lab **không có auto-reloader** và source `app.py` được `COPY` vào image. Khi thay code, rebuild sẽ đóng phiên bản mới vào image và khởi động process mới.

Trong dự án có framework dev server với HMR, bạn **có thể chọn `sync`** cho source code thay vì rebuild. Quyết định phụ thuộc vào kiến trúc của app, không phải một “đáp án mặc định” cho ngôn ngữ Python hoặc JavaScript.

## 10. Phân biệt Watch với build, up và restart thủ công

Không phải mọi thay đổi đều cần Watch. Khi debug, thao tác thủ công giúp bạn xác định phần nào đang sai:

| Mục tiêu | Lệnh thủ công tương ứng | Giới hạn |
| --- | --- | --- |
| Xem nội dung vừa sync | `docker compose exec web cat /app/content/message.txt` | Chỉ đọc; không tự thay file |
| Restart process hiện có | `docker compose restart web` | Không áp dụng model/env/ports/image mới |
| Rebuild image | `docker compose build web` | Build xong không bảo đảm container đang chạy đã dùng image mới |
| Build và hội tụ service | `docker compose up -d --build web` | Dùng nếu muốn rebuild theo lệnh, không cần watcher |
| Áp dụng thay đổi config Compose | `docker compose up -d web` | Compose đối chiếu model, recreate khi cần |
| Theo dõi tự động tệp | `docker compose watch` | Phải chạy phiên watcher và đúng rules |
| Xem model hiệu lực | `docker compose config` | Không chứng minh runtime đã cập nhật |

### 10.1. Không dùng `restart` thay cho `up` khi sửa YAML

Giả sử trước đó Compose có:

```yaml
environment:
  APP_MODE: development
```

Bạn sửa thành:

```yaml
environment:
  APP_MODE: testing
```

Container đã tạo vẫn chứa environment ban đầu trong config của nó. `docker compose restart web` không cập nhật giá trị ấy theo YAML mới. Phải `docker compose up -d web` để Compose áp dụng thay đổi và tạo lại container khi cần.

### 10.2. Watch `rebuild` với Docker cache

Rebuild không nhất thiết tải/cài lại toàn bộ mỗi lần; Docker build cache có thể giúp giảm thời gian. Nhưng việc sắp xếp Dockerfile ảnh hưởng trực tiếp tới hiệu quả:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
CMD ["python", "-m", "src.main"]
```

Với Dockerfile kiểu này, thay `requirements.txt` cần rebuild để cài dependency mới. Thay `src/` có thể dùng sync nếu app có reload phù hợp; nếu không, dùng sync+restart hoặc rebuild. Dockerfile trên là **mẫu kiến trúc**, không phải file của lab; cần có `requirements.txt`/`src.main` thật mới chạy được.

### 10.3. Khi nào Watch có thể gây build/restart loop?

Ví dụ app ghi file log, cache, compiled bundle ngay dưới directory `path` đang theo dõi; mỗi lần restart tạo lại file, Watch lại kích hoạt restart. Dấu hiệu thường thấy:

- Terminal Watch báo xử lý liên tục dù không có thao tác save từ developer.
- Container uptime ngắn, log startup lặp lại nhiều lần.
- CPU/I/O tăng mạnh, file chưa kịp được ứng dụng ổn định.

Khắc phục bằng cách:

- Chỉ watch các thư mục nguồn cần thiết, không watch toàn repository vô điều kiện.
- Ignore cache, build output, log, backup editor; đặt output vào directory khác.
- Không đồng bộ ngược file do container tạo vào chính host source đang watched nếu workflow không cần.
- Nếu cần sinh code, tách pipeline generate khỏi watcher hoặc dùng rule/ignore rõ ràng.

## 11. Ma trận ra quyết định cho dự án thực

| Tệp thay đổi | App xử lý thay đổi ra sao? | Hành động ưu tiên | Vì sao? |
| --- | --- | --- | --- |
| HTML/CSS được web server đọc từ disk | Server đọc lại mỗi request | `sync` | Không cần restart/rebuild |
| Source React/Vue đang chạy HMR dev server | Dev server theo dõi file trong container | `sync` | HMR tự cập nhật |
| File template được Python đọc mỗi request | Mỗi request mở file mới | `sync` | Không cache trong memory |
| File config chỉ đọc lúc process start, không bind mount | File host không tự hiện trong container | `sync+restart` | Phải chuyển file và nạp lại |
| File config đã bind mount RO, chỉ đọc startup | File host đã hiện trong container | `restart` | Chỉ cần process đọc lại |
| Cấu hình sửa trong `compose.yaml` như `environment` | Container config phải tạo lại | `docker compose up -d` | Restart không áp model mới |
| Dockerfile hoặc startup executable | Thay đổi image/process runtime | `rebuild` | Cần artifact mới |
| `requirements.txt`, `poetry.lock` | Dependency cài trong build | `rebuild` | Sync manifest không cài package |
| `package.json`, `package-lock.json` | Dependency được install trong image | `rebuild` | Phải cài lại node_modules theo image |
| Mã Python không autoreload | Module đã import trong process | `sync+restart` hoặc `rebuild` | Phải tạo process mới; rebuild nếu cần image mới |
| Static asset được bundle ở build time | Không đọc source trực tiếp ở runtime | `rebuild` | Cần tạo bundle mới |
| SQL migration/schema | Cần job migration, an toàn dữ liệu | Không dùng Watch đơn thuần | Chạy quy trình migration có kiểm soát |
| Database file trong named volume | Dữ liệu trạng thái cần bền vững | Không sync/rebuild bừa | Dùng transaction, backup, migration |
| Password/secret thật | Cần cấp/rotate bằng kênh an toàn | Không watch/copy công khai | Tránh lộ dữ liệu, theo chính sách secret |

**Lựa chọn tốt không phải hành động nhanh nhất tuyệt đối.** Đó là hành động ít tốn kém nhất **vẫn đưa thay đổi đến đúng nơi và khiến ứng dụng nhận thay đổi theo đúng vòng đời**.

### 11.1. Ví dụ Node.js có hot reload

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - "*.log"
        - action: rebuild
          path: ./package.json
        - action: rebuild
          path: ./package-lock.json
```

Ý nghĩa: source được sync cho dev server/HMR; manifest và lockfile thay đổi thì rebuild để dependency trong image được cập nhật. Đây là **đoạn minh họa**, không chạy riêng nếu thiếu Dockerfile/source thực, và HMR chỉ hoạt động khi dev server được cấu hình tương ứng.

### 11.2. Ví dụ cấu hình đọc một lần

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync+restart
          path: ./config
          target: /app/config
```

Ở đây không bind config từ host; Watch copy config rồi restart. Nếu thay bằng `restart` mà không có bind mount/sync khác, config trong image/container có thể vẫn cũ.

### 11.3. Ví dụ worker đọc cấu hình bind mount

```yaml
services:
  worker:
    image: example/worker:1.0  # Minh họa
    volumes:
      - type: bind
        source: ./runtime
        target: /app/runtime
        read_only: true
        bind:
          create_host_path: false
    develop:
      watch:
        - action: restart
          path: ./runtime/worker.conf
```

Watch restart khi file host đổi; bind mount đưa file mới vào container. Hành động này phù hợp khi process chỉ nạp file tại startup, nhưng **không làm image/example worker tự có cơ chế reload** nếu app không đọc đúng file.

## 12. Cấu hình CI và triển khai: Watch là công cụ phát triển, không phải pipeline phát hành

Compose Watch nhắm tới vòng lặp chỉnh sửa local/dev. Trong CI hoặc triển khai một máy chủ, ta thường cần **artifact và quá trình chuyển trạng thái có thể kiểm chứng**, không phải một watcher nền phụ thuộc vào terminal của developer.

### 12.1. Workflow phát triển

```text
Developer lưu file
      |
      v
Compose Watch chọn rule
      |
      +--> sync / restart / sync+restart / rebuild
      |
      v
Smoke test, debug, unit test
      |
      v
Commit source + Dockerfile/Compose config
```

Lợi ích: feedback nhanh, giảm thời gian build không cần thiết. Nhưng artifact test trên local cần được đối chiếu với lần build **không phụ thuộc các file đã sync ngoài image**.

### 12.2. Workflow CI

```text
Git commit
    |
    v
Build sạch theo Dockerfile/lockfile
    |
    v
Compose up với project name riêng
    |
    v
Healthcheck + migration/seed có kiểm soát
    |
    v
Integration tests và exit code
    |
    v
Thu log/artifacts, cleanup
```

Trong CI, không nên yêu cầu một tiến trình Watch chạy vô hạn rồi mới coi job thành công. Thay vào đó:

1. Build image từ source đã commit, có `.dockerignore` đúng.
2. Dùng project name riêng cho từng job để tách container/network/volume theo namespace thích hợp.
3. Dựng stack với `up -d --wait` khi service có healthcheck hữu ích.
4. Chạy test runner/job hữu hạn, **bắt đúng exit code**.
5. Thu logs và artifact, thực hiện cleanup trong bước luôn chạy.

Nếu CI chạy test runner ngay sau `up -d` mà không chờ backend/database sẵn sàng, bạn có thể gặp race condition không liên quan đến Watch. Cần giải quyết bằng healthcheck, `depends_on: service_healthy`, migration và retry phù hợp.

### 12.3. Workflow triển khai trên một máy chủ

Trong production, thông thường:

- Đưa image đã build/push với tag/digest rõ ràng lên host.
- Dùng Compose config/secret/env phù hợp môi trường đích; xác minh `docker compose config`.
- Chạy `pull`/`up -d` hoặc quy trình rollout được kiểm soát.
- Quan sát healthcheck, logs, metrics và smoke test.
- Có phương án backup/restore/migration cho named volume hoặc database.

Watch không quản lý đầy đủ rollback, traffic draining, readiness sau migration hoặc bảo mật secrets. **Đừng dùng thay đổi file trực tiếp trên host production như một cơ chế phát hành không có audit.**

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra / xử lý |
| --- | --- | --- |
| Sửa file nhưng không có hành động | Chưa chạy Watch, đang ở project khác, file ngoài `path`, bị `ignore` | Xem terminal Watch, `config`, working directory, rule |
| `docker compose watch` báo không hiểu `sync+restart` hoặc `restart` | Compose CLI quá cũ cho action đã dùng | Xem `docker compose version`, nâng cấp hoặc thao tác thủ công đúng ngữ nghĩa |
| Watch báo sync xong nhưng app vẫn dùng giá trị cũ | App cache/nạp file lúc startup | Chuyển sang `sync+restart` hoặc thêm app-level reload |
| `restart` chạy nhưng file config vẫn cũ | Host file không bind mount, không được sync | Dùng `sync+restart` hoặc bind mount đúng source/target |
| Sửa Dockerfile nhưng `restart` không đổi ENV | Restart không rebuild/image recreate | `rebuild` và kiểm tra image/container ID |
| Sửa `requirements.txt` rồi chỉ sync, import lỗi | Package chưa được install vào image | Rebuild image theo dependency manifest |
| Sync lỗi `permission denied` | User container không ghi được `target` | Sửa ownership ở Dockerfile, tránh `chmod 777` |
| File thay đổi rồi build nhiều lần liên tục | Watch cả generated output/cache/log | Thu hẹp `path`, thêm `ignore`, tách output |
| Host file đổi nhưng container không thấy | Sai source path, target bị mount che, watcher dừng | `config`, `inspect .Mounts`, `exec cat` |
| Sau `rebuild` nội dung sync trước đó mất | Writable layer cũ bị thay khi recreate, build context thiếu file | Bảo đảm `COPY` đúng source hiện tại và không ignore nhầm |
| Thay bind file nhưng app vẫn đọc inode cũ | Editor atomic replace, single-file bind hoặc process cache | Bind directory khi phù hợp; kiểm tra file từ container, restart |
| HTTP lỗi sau `sync+restart` | App startup thất bại, config sai, chưa ready | `ps`/`logs`/healthcheck, rollback config |
| `config` đúng mà runtime env cũ | Container chưa được recreate sau khi sửa Compose YAML | `up -d` với đúng bộ file và env |
| Watch quá chậm trên Docker Desktop | Host filesystem events, volume/file sync, build context lớn | Thu hẹp scope, exclude generated files, tối ưu Dockerfile/cache |
| CI chỉ chạy được nếu developer bật Watch | Image thiếu source/artifact được sync lúc dev | Build sạch từ Git/CI để kiểm tra reproducibility |
| Dữ liệu database bị thay bất ngờ | Watch path/target bao trùm thư mục state | Không watch/sync DB data; dùng volume, migration/backup |
| Secret lộ trong Watch/config/log | Copy nhầm secrets hoặc in giá trị nhạy cảm | Thu hẹp build/watch context, dùng secret facility, rotate nếu lộ |

### 13.1. Bộ lệnh kiểm tra có thứ tự

```bash
# 1. Cấu hình model cuối và các rule develop.watch
docker compose -p watch-actions-lab config

# 2. Phiên bản CLI và trợ giúp
docker compose version
docker compose watch --help

# 3. Trạng thái, container ID, logs và healthcheck
docker compose -p watch-actions-lab ps -a
docker compose -p watch-actions-lab ps -q web
docker compose -p watch-actions-lab logs --tail=60 web

# 4. Kiểm tra file thực tế bên trong container
docker compose -p watch-actions-lab exec -T web cat /app/content/message.txt
docker compose -p watch-actions-lab exec -T web cat /app/config/banner.txt
docker compose -p watch-actions-lab exec -T web cat /app/runtime/boot.txt

# 5. Xem mount và image của container
cid="$(docker compose -p watch-actions-lab ps -q web)"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format 'image={{.Image}}' "$cid"
```

Trên PowerShell, thay phép gán `cid="$( ... )"` bằng `$cid = docker compose -p watch-actions-lab ps -q web` và dùng `$cid` trong `docker inspect`. `docker inspect` có thể in thông tin nhạy cảm khi bạn xem env/mount; không đăng nguyên output lên hệ thống public.

### 13.2. Phân loại đúng vị trí file cũ

Nếu HTTP vẫn trả một giá trị cũ, hãy hỏi lần lượt:

1. **Host source:** File developer vừa sửa có đúng nội dung mới không?
2. **Watcher:** Có sự kiện thay đổi và action thành công không?
3. **Container filesystem:** `docker compose exec web cat ...` cho bản nào?
4. **Application memory:** App nạp giá trị khi start hay mỗi request?
5. **Image/container lifecycle:** Có rebuild và recreate chưa; image/ID đang dùng là bản nào?
6. **Runtime external:** Có bind mount/named volume/network/secret nào che hoặc thay nguồn dữ liệu không?

Nếu file trong container **đã mới** nhưng response **vẫn cũ**, ưu tiên xem **cơ chế reload**. Nếu file trong container **chưa mới**, ưu tiên xem **Watch path/action/permission/mount**. Nếu `IMAGE_MARKER` vẫn cũ sau khi Dockerfile đổi, ưu tiên xem **rebuild, cache và image/container ID**.

## 14. Các sai lầm thiết kế cần tránh

### 14.1. Watch cả repository và sync cả thư mục ứng dụng

Ví dụ:

```yaml
develop:
  watch:
    - action: sync
      path: .
      target: /app
```

Cấu hình này có thể đồng bộ file không cần thiết, cache, khóa bí mật, output build, thậm chí **ghi đè filesystem ứng dụng đã được build** nếu không có ignore/cấu trúc rõ ràng. Nó còn có thể làm app reload liên tục.

Tốt hơn là watch **những directory cần sửa theo workflow** và để dependency/build output trong image hoặc volume phù hợp.

### 14.2. Dùng `sync` cho dependency nhưng không cài lại package

Thay `package-lock.json`/`requirements.txt` rồi chỉ sync manifest không đủ thay đổi package đã được cài trong image. Một app có thể chạy vì máy dev còn package cũ, nhưng CI build sạch lại thất bại. Gắn rule `rebuild` cho các file quyết định dependency.

### 14.3. Dùng `restart` cho mọi thay đổi để “tiết kiệm thời gian”

Restart không đưa nội dung mới vào container khi chưa có bind mount/sync, không cài package, không thay image và không áp dụng model Compose mới. Một workflow “không lỗi nhưng không thấy thay đổi” thường bắt nguồn từ nhầm các khái niệm này.

### 14.4. Sync trực tiếp vào thư mục dữ liệu bền vững

Các đường dẫn như `/var/lib/postgresql/data`, `/data` của Redis hay thư mục upload có thể chứa dữ liệu đang được ứng dụng ghi. Sync tệp code từ host vào đó không phải migration, có thể gây hỏng dữ liệu hoặc race với tiến trình thực.

Hãy phân biệt **mã nguồn và cấu hình dev** với **state**. State phải được quản lý qua volume, transaction, backup, migration và quy trình vận hành được kiểm chứng.

### 14.5. Nhầm Watch với runtime config reload

Watch chỉ quản lý file actions theo cấu hình; không biết một web framework đang cache module/config hay không. Có ứng dụng cần signal riêng (ví dụ SIGHUP), có ứng dụng cần restart process, có ứng dụng hỗ trợ hot reload. Chọn hành động dựa trên hành vi thật của framework và endpoint smoke test.

### 14.6. Chạy hai watcher trên cùng một project không cần thiết

Nếu nhiều terminal cùng theo dõi cùng `develop.watch`, một lần save có thể kích hoạt nhiều tác vụ trùng nhau hoặc gây cạnh tranh. Dùng một phiên Watch có chủ đích và chia sẻ quy ước khởi động trong nhóm.

## 15. Bài tập tình huống

### Câu 1. Template đọc mỗi request

Ứng dụng đọc `/app/templates/welcome.html` mỗi khi có HTTP request. File host ở `./templates/welcome.html`, không bind mount. Nên dùng rule gì?

**Đáp án:** `action: sync` với `path: ./templates` và `target: /app/templates`; ứng dụng tự đọc file mới khi request đến. Không cần restart nếu không cache.

### Câu 2. Config nạp lúc startup, không bind mount

Ứng dụng đọc `/app/config/settings.yaml` một lần khi start. Bạn sửa `./config/settings.yaml` trên host; file đó không bind mount. `restart` đơn thuần có đủ không?

**Đáp án:** Không. Cần chuyển file mới vào container và cho process đọc lại, nên dùng `sync+restart` (hoặc rebuild/recreate nếu đó là thiết kế artifact). `restart` không tự copy file host.

### Câu 3. Config đã bind mount read-only

Ứng dụng nạp `/app/runtime/worker.conf` khi start, nguồn `./runtime` đã bind mount RO. Khi host file đổi, có cần `sync+restart` không?

**Đáp án:** Thường chỉ cần `restart` để app đọc lại; bind mount đã cung cấp bản file host. Kiểm tra quyền/mount và tính tương thích của hành động `restart` trên Compose version.

### Câu 4. Dependency được cài ở build time

Dockerfile có `RUN npm ci`. Developer sửa `package-lock.json`. Nên sync lockfile, restart hay rebuild?

**Đáp án:** `rebuild` vì package trong image được cài theo lockfile khi build. Chỉ sync lockfile không thay `node_modules` đã được cài.

### Câu 5. Python không autoreload

App Python import `service.py` lúc start. Developer sync `service.py` vào container nhưng response không đổi; file trong container đã là phiên bản mới. Lỗi ở đâu?

**Đáp án:** Watch sync có thể đã hoạt động đúng; **process chưa nạp lại module**. Dùng `sync+restart` hoặc thiết lập dev autoreloader phù hợp. Nếu muốn image mới chứa source, dùng rebuild.

### Câu 6. Dockerfile thay ENV nhưng container vẫn cũ

Bạn đổi `ENV APP_VERSION=v2` trong Dockerfile, sau đó chạy `docker compose restart`. Vì sao `printenv APP_VERSION` vẫn là v1?

**Đáp án:** Restart không rebuild image hay recreate container configuration. Cần build image mới và áp dụng container từ image đó, bằng `rebuild` hoặc `build` + `up`.

### Câu 7. Container ID có ý nghĩa gì?

Sau `sync+restart`, ID container không đổi nhưng log có dòng startup mới. Sau `rebuild`, ID thay đổi. Có mâu thuẫn không?

**Đáp án:** Không. Restart thường khởi động lại tiến trình trong container hiện có; rebuild thường tạo image mới và recreate container. Không dùng PID đơn lẻ để phân biệt hai trường hợp.

### Câu 8. Developer sửa file nhưng Watch không chạy

`develop.watch` đã khai báo trong YAML, nhưng developer chỉ chạy `docker compose up -d` rồi sửa file. Vì sao không có cập nhật tự động?

**Đáp án:** Khai báo rule chưa đủ; cần chạy một phiên Watch như `docker compose watch` hoặc `up --watch` ở phiên bản hỗ trợ. Kiểm tra terminal Watch và project name.

### Câu 9. Dữ liệu mất sau rebuild

Bạn đã sync một file vào container nhưng file ấy không có trong build context/image. Sau Watch `rebuild`, container mới không thấy file. Docker có làm mất dữ liệu volume không?

**Đáp án:** Chưa thể kết luận về volume. File có thể chỉ nằm trong **writable layer của container cũ**; khi recreate, layer ấy mất. Thiết kế build context/`COPY` hoặc initial sync phù hợp; dữ liệu cần bền vững phải ở volume hoặc storage riêng.

### Câu 10. Một stack chạy đúng trong dev nhưng CI lỗi

Lúc dev app cần file đã được Watch sync nhưng Dockerfile lại không `COPY` nó. CI build image từ Git rồi chạy `up -d` (không Watch) và app báo thiếu file. Thiết kế nào sai?

**Đáp án:** Image không **tự chứa** dữ liệu/mã cần thiết để chạy độc lập với Watch. Bổ sung file phù hợp vào build context/`COPY` hoặc một bước cấp config runtime rõ ràng, rồi kiểm thử build sạch.

### Câu 11. Tmpfs và file tạm

Ứng dụng ghi scratch data vào `/tmp` rồi process được Watch restart. Có nên cho Watch sync file tạm từ host ngược vào thư mục này để giữ dữ liệu không?

**Đáp án:** Thường không. Scratch data phải được phép mất hoặc có vòng đời riêng; tmpfs/writable layer khác với volume bền vững. Nếu dữ liệu cần giữ, thiết kế lưu trữ/backup phù hợp thay vì đồng bộ file tạm tùy tiện.

### Câu 12. Cấu hình Compose thay đổi

Developer sửa `ports: ["127.0.0.1:8099:8000"]` trong `compose.yaml` rồi thấy watcher vẫn hoạt động nhưng host port chưa đổi. Nên làm gì?

**Đáp án:** `ports` là configuration của container khi tạo. Chạy `docker compose config` để kiểm tra model, rồi `docker compose up -d` với đúng bộ tham số để Compose recreate nếu cần; Watch restart đơn thuần không áp mapping mới.

## 16. Checklist trước khi bật Compose Watch cho dự án

- [ ] Tôi biết **file thay đổi ảnh hưởng tới dữ liệu đọc động, giá trị trong memory hay artifact image**.
- [ ] Tôi chọn đúng giữa `sync`, `restart`, `sync+restart` và `rebuild`; không mặc định một hành động cho mọi path.
- [ ] Tôi xác định ứng dụng có HMR/autoreloader hay chỉ đọc source/config lúc startup.
- [ ] Tôi biết `restart` **không đồng bộ file mới**, không rebuild image và không áp dụng `environment`/`ports` mới.
- [ ] Tôi kiểm tra `path` ở host và `target` trong container; tránh dùng sai working/project directory.
- [ ] Tôi giới hạn `ignore` để tránh cache, generated file, log, backup editor gây vòng lặp.
- [ ] Tôi đã xem `.dockerignore` để build context đầy đủ mà không chứa dữ liệu nhạy cảm.
- [ ] Target sync có quyền ghi phù hợp với user container; không dùng quyền quá rộng.
- [ ] Tôi không chồng lấn bind mount và sync cùng target một cách vô chủ đích.
- [ ] Tôi không sync vào named volume database, thư mục upload hoặc vùng dữ liệu bền vững đang được ứng dụng quản lý.
- [ ] Tôi biết sync vào writable layer có thể mất khi recreate; image mới phải tái tạo được trạng thái cần thiết.
- [ ] Tôi kiểm tra Compose version và khả năng hỗ trợ các action trước khi dùng trên máy nhóm/CI.
- [ ] Tôi giữ một terminal Watch hoạt động và quan sát báo lỗi của từng action.
- [ ] Tôi đối chiếu response/log/`exec`/healthcheck, không chỉ tin một dòng “synced”.
- [ ] Tôi so container ID và image ID khi cần chứng minh restart khác rebuild/recreate.
- [ ] Tôi tách quy trình phát triển có Watch khỏi CI build sạch và production rollout có kiểm soát.
- [ ] Tôi không để Watch copy secrets hoặc ghi đè cấu hình/dữ liệu ngoài ý muốn.
- [ ] Tôi có quy trình dừng watcher, dọn project đúng tên, và không dùng `down --volumes` khi chưa kiểm tra dữ liệu.

## 17. Dọn lab và tổng kết

Sau khi thực hành, ở terminal A nhấn **Ctrl+C** để dừng tiến trình Watch đang chạy. Sau đó kiểm tra project, rồi dừng/gỡ container và network của **đúng project lab**:

```bash
docker compose -p watch-actions-lab ps -a
docker compose -p watch-actions-lab down
```

`down` không tự xóa source files trên host như `content/message.txt`, `config/banner.txt` hoặc `runtime/boot.txt`. Image đã build cũng có thể còn trong image store. Lab không khai báo named volume, nên không cần `down --volumes`.

Bạn có thể giữ bộ file để chạy lại. Lưu ý lần sau Dockerfile đang có `IMAGE_MARKER=build-v2` và các file host có giá trị `v2`; nếu muốn quan sát lại từ `v1`, phải chủ động hoàn nguyên **những file trong thư mục lab**, không xóa tài nguyên khác để “reset”.

**Ghi nhớ:** Khi tệp thay đổi trong Docker Compose, hãy chọn hành động theo **cách ứng dụng nhận thay đổi**:

- **`sync`**: chuyển file, app tự đọc lại/hot reload; không restart.
- **`restart`**: file mới đã ở container (thường qua bind mount); chỉ cần nạp lại process.
- **`sync+restart`**: phải vừa chuyển file mới vào container, vừa restart để app đọc lại.
- **`rebuild`**: thay nội dung image/dependency/artifact và recreate container để chạy bản mới.

Hãy xác minh từng bước bằng **`docker compose config`, output Watch, file trong container, HTTP response, logs, healthcheck và container/image ID**. Watch tối ưu vòng lặp phát triển; build sạch, migration, secrets, volume bền vững và kiểm thử tích hợp vẫn cần một quy trình riêng để đảm bảo stack có thể tái tạo và triển khai an toàn.
