# Khai báo service từ image có sẵn hoặc từ Dockerfile

Khi xây một ứng dụng bằng Docker Compose, một service có thể sử dụng **image đã được build và lưu trong image store/registry**, hoặc được **build từ Dockerfile và mã nguồn**. Hai cách này có thể tạo ra container với cùng chức năng, nhưng khác rõ rệt về **nguồn artifact, thời điểm build, khả năng tái lập, cách cập nhật và trách nhiệm bảo mật**.

Ví dụ, một nhóm có thể chạy Nginx từ `nginx:alpine` mà không tự viết Dockerfile, trong khi API nghiệp vụ phải build từ source bằng Dockerfile riêng. Compose mô tả cả hai service, network, port, volume và cấu hình runtime trong một project; tuy nhiên Compose không tự quyết định rằng mã nguồn mới luôn được build lại, cũng không đảm bảo tag image đã được kéo về phiên bản mới nhất nếu không có chính sách tương ứng.

Bài thuộc chương **Docker Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung kết nối Docker Engine, image/layer, Dockerfile, BuildKit, container lifecycle, network, volume, resource limits và bảo mật chuỗi cung ứng. Trọng tâm là **viết đúng `image` hoặc `build`, hiểu khi nào cần cả hai, xác minh artifact thực sự chạy và dùng đúng lệnh Compose trong quy trình phát triển – phát hành**.

## 1. Một service Compose khác với một image hay container

Trong Compose, **service** là định nghĩa cấu hình để tạo và quản lý một hoặc nhiều container cùng vai trò. Một service có thể mô tả:

- Image nào được dùng, hoặc cách build image từ source.
- Lệnh khởi động, environment variables, user và quyền.
- Network attachments, tên service để các container kết nối.
- Published ports, volumes, resource limits và healthcheck.
- Quan hệ phụ thuộc và số lượng replicas khi cơ chế triển khai hỗ trợ.

**Image** là artifact mô tả filesystem/config ban đầu. **Container** là một instance được Engine tạo từ image và chạy với cấu hình runtime. Việc service có `image` hoặc `build` **không thay thế** các bước cấp container, attach network, mount volume và chạy process.

```mermaid
flowchart TD
    SOURCE["Nguồn tạo artifact"] --> SELECT{"Compose service"}
    REG["Registry / local image store"] --> IM["image: tên hoặc digest"]
    DOCKER["Dockerfile + build context"] --> BUILD["build: context / dockerfile"]
    IM --> SELECT
    BUILD --> SELECT
    SELECT --> ENG["Docker Engine"]
    ENG --> CON["Một hoặc nhiều container"]
    CON --> NET["Networks / ports"]
    CON --> VOL["Volumes / bind mounts"]
    CON --> HC["Healthcheck / resources"]
```

Một file Compose thường tên `compose.yaml` hoặc `compose.yml`. Với Docker Compose CLI plugin hiện đại, lệnh là **`docker compose`** (có khoảng trắng), khác công cụ `docker-compose` độc lập đời cũ. Khả năng hỗ trợ từng trường tùy Compose và Docker Engine version, nên luôn kiểm tra môi trường thực tế.

## 2. Hai cách khai báo tối thiểu

### Dùng image đã có

```yaml
services:
  web:
    image: nginx:alpine
```

Ở đây Compose sử dụng image mang tham chiếu `nginx:alpine`. Tùy cache cục bộ, pull policy và các tùy chọn CLI, Engine có thể dùng bản image có sẵn hoặc cần pull từ registry. Compose **không cần Dockerfile của Nginx trong dự án này**.

### Tự build từ Dockerfile

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
```

Ở đây Compose có đủ cấu hình để yêu cầu builder tạo image từ thư mục `./api` và file `Dockerfile` bên trong build context. Nếu không khai báo `image`, Compose thường đặt một tên image do project/service quản lý cho kết quả build.

### Khai báo cả `image` và `build`

```yaml
services:
  api:
    image: example/api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
```

Cách này **hợp lệ**: `image` là tên/tham chiếu của image được sử dụng và có thể là tag của image do Compose build; `build` chỉ cách tạo artifact khi build được chọn. Tuy nhiên **không được hiểu rằng Compose luôn build trước**. Quy tắc lựa chọn pull hay build chịu ảnh hưởng của `pull_policy`, trạng thái image cục bộ và tùy chọn dòng lệnh.

### Bảng so sánh

| Tiêu chí | Chỉ có `image` | Chỉ có `build` | Có cả `image` và `build` |
| --- | --- | --- | --- |
| Cần Dockerfile trong project? | Không | Có theo nguồn build | Có |
| Nguồn artifact | Image store/registry | Build context + Dockerfile | Tùy pull/build policy và lệnh |
| Tên image sau build | Theo `image` | Compose tạo tên tự quản lý | Theo `image` khi build |
| Dễ phân phối artifact qua registry | Có nếu image đã được publish | Cần đặt tag/push riêng | Tiện vì có tag rõ ràng |
| Rủi ro cấu hình nhầm | Tag mutable, thiếu platform/registry auth | Sai context, Dockerfile, cache | Cả hai, thêm rủi ro pull thay vì build |
| Dùng thường gặp | Database, proxy, image vendor hoặc bản đã phát hành | Phát triển ứng dụng từ source local | CI/release cần tên tag được kiểm soát |

## 3. `image`: tham chiếu tag hoặc digest, không phải Dockerfile

Một số mẫu:

```yaml
services:
  web:
    image: nginx:alpine

  worker:
    image: registry.example.com/team/worker:1.4.2
```

`registry.example.com/team/worker:1.4.2` là **địa chỉ minh họa**, không phải image chắc chắn tồn tại. Khi dùng registry riêng, cần cấu hình truy cập và authentication đúng.

### Tag là tên có thể thay đổi

Một tag như `nginx:alpine`, `latest` hoặc `team/api:1.4.2` thường là tên trỏ tới một image manifest/index. Người sở hữu repository có thể cập nhật nội dung của cùng tag. Vì thế:

- Cùng tag **không nhất thiết** có cùng digest ở các thời điểm khác nhau.
- Một Engine đã lưu image cục bộ có thể tiếp tục dùng bản cũ nếu không có yêu cầu pull phù hợp.
- Trong môi trường đa nền tảng, cùng tag có thể trỏ tới **OCI image index** chứa các manifest `linux/amd64` và `linux/arm64` khác nhau.
- Một tag đã pull được **không đảm bảo** entrypoint, healthcheck, dependency hoặc architecture đúng với host.

Khi cần định danh artifact bất biến theo nội dung, có thể sử dụng digest:

```yaml
services:
  web:
    image: nginx@sha256:<DIGEST_THUC_TE>
```

`<DIGEST_THUC_TE>` là chỗ giữ chỗ, **không được copy nguyên để chạy**. Digest phải lấy từ registry/image được kiểm duyệt. Với image multi-platform, cần hiểu digest là của index hay manifest cụ thể và Engine sẽ chọn platform nào.

### `image` không có nghĩa máy đã tải image

Compose có thể pull image trong quá trình `up` theo policy. Nếu registry không truy cập được, image không tồn tại cục bộ hoặc credentials sai, service có thể không tạo được. Không kết luận YAML hợp lệ là dịch vụ đã chạy thành công.

## 4. `build.context`: nguồn mà builder được phép nhìn thấy

Khi dùng `build`, quan trọng nhất là **build context**:

```yaml
services:
  api:
    build:
      context: ./api
```

Trong cấu trúc:

```text
project/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   ├── app.py
│   ├── requirements.txt
│   └── .dockerignore
└── notes/
    └── design.md
```

`context: ./api` xác định tập file nguồn chính cho build. Những đường dẫn trong `COPY`/`ADD` Dockerfile thường được xử lý **tương đối với build context**, không phải vị trí đang gõ lệnh shell.

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py /app/app.py
```

Ở cấu trúc trên, `COPY app.py` trỏ tới:

```text
project/api/app.py
```

Nó **không** tự trỏ tới `project/app.py` hay mọi file nằm ngoài `./api`.

### `context` tương đối lấy gốc từ đâu?

Trong workflow Compose thông dụng, đường dẫn tương đối của `build.context` được xử lý dựa trên thư mục dự án/Compose file cơ sở theo các quy tắc Compose. Nếu dùng nhiều file với `-f` hoặc `--project-directory`, phải xem cơ sở đường dẫn thực tế; không giả định nó luôn là current working directory.

Dùng:

```bash
docker compose config
```

để xem Compose đã resolve cấu hình như thế nào trước khi build.

**Không nhầm:** `build.context` là nguồn **build time**, trong khi bind mount ở `volumes` là nguồn **runtime** do Docker Engine truy cập. Khi CLI kết nối tới daemon từ xa, cơ chế cung cấp build context khác với việc daemon mount trực tiếp một host path; không thể suy luận một bind mount từ `./api` tự hoạt động chỉ vì `build.context: ./api` đã build thành công.

### Không thể `COPY ../secret` ra ngoài context một cách tùy tiện

Dockerfile không được tự đọc file bất kỳ trên laptop bên ngoài context chỉ vì tác giả có đường dẫn tương đối. Nếu cần dữ liệu build bổ sung, dùng một cấu trúc context hợp lý, named/additional build contexts được hỗ trợ, hoặc cơ chế secret mount phù hợp.

Không mở rộng `context: .` lên toàn repository chỉ để giải quyết một `COPY` khi nó làm lộ secrets, binary khổng lồ hoặc thư mục không liên quan.

## 5. `build.dockerfile`: đường dẫn tới Dockerfile được chọn

Ví dụ:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: docker/Dockerfile.release
```

**Đường dẫn `dockerfile` được giải quyết tương đối với build context**. Với ví dụ này, Compose tìm file ở:

```text
project/api/docker/Dockerfile.release
```

Nó không mặc định tìm `project/docker/Dockerfile.release`.

Nếu file Dockerfile nằm ở thư mục khác theo cấu trúc project, có thể chọn context thích hợp và chỉ định đúng đường dẫn theo quy tắc của Compose. Những đường dẫn đặc thù hoặc path tuyệt đối có thể làm cấu hình kém portable; nên dùng cấu trúc source rõ ràng.

### Dạng rút gọn

```yaml
services:
  api:
    build: ./api
```

Thường tương đương với dùng context `./api` và Dockerfile mặc định trong context, nếu file tồn tại. Dạng đầy đủ được ưu tiên khi muốn khai báo `dockerfile`, `args`, `target`, `secrets` hoặc những lựa chọn build khác.

### Có thể dùng Dockerfile có nhiều stage

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/app .

FROM alpine:3.21 AS runtime
COPY --from=build /out/app /app
CMD ["/app"]
```

Khi có nhiều stages, có thể khai báo:

```yaml
services:
  api:
    build:
      context: ./api
      target: runtime
```

`target` cho builder biết stage đích cần xây. Ví dụ Dockerfile chỉ mang tính minh họa, giả định `./api` có source Go phù hợp; binary thật còn cần xét CGO/libc, UID, architecture và security controls. **Stage dùng để build** không tự trở thành container runtime nếu stage cuối/target không được chọn như vậy.

## 6. Khi có cả `image` và `build`: hiểu `pull_policy`

Đây là nguồn nhầm lẫn lớn trong Compose.

```yaml
services:
  api:
    image: example/api:dev
    build:
      context: ./api
```

Tác giả có thể nghĩ “vì khai báo Dockerfile nên chạy `up` sẽ build từ code mới”. Nhưng theo Compose Build Specification, khi cả hai thuộc tính xuất hiện, Compose xét **`pull_policy`** để quyết định ưu tiên pull hay build. Khi không khai báo policy, Compose có thể thử pull image trước và chỉ build khi image không có trong registry/cache theo điều kiện quy định. Hành vi chi tiết còn phụ thuộc phiên bản Compose và tùy chọn CLI.

### Các hướng có chủ đích

| Ý định | Cách diễn đạt nên cân nhắc |
| --- | --- |
| Chỉ chạy image đã kiểm chứng từ registry | Dùng `image`, không khai báo `build` nếu không cần build |
| Luôn build từ Dockerfile cho môi trường phát triển | Dùng `build` và lệnh `docker compose up --build`, hoặc dùng `pull_policy: build` trên Compose hỗ trợ |
| Build từ source nhưng cần tag để push | Dùng `image` + `build`, kiểm soát `pull_policy` và pipeline |
| Dùng image local nếu có, nếu không mới pull | Cân nhắc `pull_policy: missing`/policy tương ứng |
| Muốn luôn kiểm tra registry | Cân nhắc `pull_policy: always` cho image-only service, sau khi đánh giá tag mutability |

Ví dụ yêu cầu build theo policy trên Compose hỗ trợ:

```yaml
services:
  api:
    image: example/api:dev
    pull_policy: build
    build:
      context: ./api
      dockerfile: Dockerfile
```

`pull_policy: build` có ý nghĩa yêu cầu xây image từ source theo Compose specification. **Kiểm tra `docker compose version`** vì các giá trị/semantics `pull_policy` và mức hỗ trợ không đồng đều giữa phiên bản. Trong lab dùng cho nhiều môi trường, cách ít mơ hồ hơn là chỉ khai báo `build` và gọi `up --build`.

### Lưu ý về tag khi `image` + `build`

Nếu image build được gắn tag trùng tên image đã có trong image store hoặc có thể xuất hiện trên registry, người dùng dễ hiểu nhầm artifact nào đang chạy. Nên:

- Dùng tag dev riêng, ví dụ `my-api:local-dev`, tránh dùng `latest` chung chung.
- Ghi lại image ID/digest của artifact.
- Phân biệt bước **build**, **push lên registry** và **deploy từ digest**.
- Không tự push artifact chỉ vì Compose đã build thành công.
- Không chạy lệnh pull trong pipeline không kiểm soát nếu mục tiêu là dùng đúng image vừa build.

## 7. So sánh `pull`, `build`, `up` và `restart`

Các lệnh này giải quyết **những việc khác nhau**.

| Lệnh | Chức năng chính | Điều không nên suy luận |
| --- | --- | --- |
| `docker compose config` | Parse, interpolate và hiển thị cấu hình đã resolve | Chưa chắc image có thể pull/build hoặc container chạy được |
| `docker compose pull web` | Tải image từ registry cho service được chọn | Không build lại mã nguồn API |
| `docker compose build api` | Build image cho service có `build` | Không tự thay container API đang chạy |
| `docker compose up -d` | Tạo/chạy service; có thể pull/build theo cấu hình/policy | Không nhất thiết rebuild mọi source change |
| `docker compose up -d --build` | Build image trước khi khởi động/cập nhật các service cần thiết | Không đảm bảo dữ liệu ở volume được migration đúng |
| `docker compose up -d --no-build` | Không build trong quá trình `up` | Vẫn phải có image phù hợp để chạy |
| `docker compose restart api` | Restart container hiện có | Không áp dụng source/Dockerfile/config mới bằng recreate |
| `docker compose down` | Dừng/xóa container và network của project theo mặc định | Không tự xóa named volumes và images trong trường hợp thông dụng |
| `docker compose push api` | Push image được gắn tên để publish nếu được cấu hình/quyền cho phép | Không tự kiểm thử/chứng thực artifact |

Tùy lệnh, các option như `--pull`, `--no-cache`, `--force-recreate`, `--no-deps` có tác dụng khác nhau. Không đưa cùng một cờ vào mọi lệnh rồi đoán ý nghĩa.

### Ví dụ một thay đổi source

1. Developer sửa `api/app.py`.
2. File trên host thay đổi, nhưng image API đang chạy **chưa** thay đổi.
3. `docker compose restart api` chỉ restart container cũ và **không build lại image**.
4. `docker compose build api` tạo image mới nhưng container cũ **chưa chắc được thay**.
5. `docker compose up -d --build api` yêu cầu build và cập nhật container theo thay đổi được Compose nhận diện.

Nếu có bind mount source code vào container, thay đổi file trên host **có thể** phản ánh trực tiếp trong container mà không rebuild, nhưng còn phụ thuộc khả năng hot reload của ứng dụng. Đây là một cơ chế **khác hoàn toàn** với `COPY` vào image lúc build.

## 8. Lab toàn diện: Nginx dùng `image`, Python API dùng `build`

Mục tiêu lab là có **hai service hoạt động trong cùng Compose project**:

- `stock-web`: dùng image Nginx có sẵn trên registry.
- `local-api`: dùng một Dockerfile của project để build Python HTTP server.

Không dùng database hoặc service bên ngoài để giảm số phụ thuộc. Lab cũng minh họa network DNS, host ports, cấu hình environment, build context và việc phải rebuild khi thay đổi source.

### Điều kiện

- Docker Engine hoặc Docker Desktop đang chạy **Linux containers**.
- Docker CLI có plugin Compose (`docker compose version`).
- Có quyền pull các image `nginx:alpine` và `python:3.12-alpine`.
- Có một thư mục project mới chỉ dành cho lab; không dùng tên project/port trùng với workload đang có.
- Các ví dụ shell chủ yếu dùng Bash/sh. PowerShell có cú pháp tạo file hoặc quoting khác; nội dung `compose.yaml`/Dockerfile vẫn dùng như nhau.
- Cổng host `18089` và `18090` chưa được sử dụng trên Docker host. Nếu bị chiếm, đổi cổng bên trái của mapping trước khi chạy.

### 8.1. Cấu trúc thư mục

```text
compose-image-build-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── server.py
```

Chú ý: Dockerfile nằm ở `api/Dockerfile`, còn Compose file nằm ở thư mục cha. `context: ./api` sẽ làm các lệnh `COPY` trong Dockerfile chỉ thấy nội dung context của API.

### 8.2. File `api/server.py`

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            response = {
                "service": "local-api",
                "greeting": os.environ.get("GREETING", "Hello"),
            }
            status = 200
        elif self.path == "/healthz":
            response = {"status": "ok"}
            status = 200
        else:
            response = {"error": "not found"}
            status = 404

        body = json.dumps(response, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("local-api listening on :8080", flush=True)
    server.serve_forever()
```

Giải thích:

- Process listen trên `0.0.0.0:8080` để Docker network/port publishing có thể chuyển request tới.
- `GREETING` là runtime environment variable, chỉ thay đổi thông điệp trả về, không chứa secret.
- `/healthz` chỉ là endpoint mẫu, **chưa phải một Docker HEALTHCHECK**.
- `ThreadingHTTPServer` thuộc standard library, đủ cho lab; không nên coi nó là production HTTP server hoàn chỉnh với timeout, request limits, security hardening hay graceful shutdown.

### 8.3. File `api/Dockerfile`

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

COPY server.py /app/server.py

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 65532:65532

EXPOSE 8080

CMD ["python", "/app/server.py"]
```

Dockerfile tạo một image Python có code `server.py` ở thời điểm build.

- `COPY` sao chép file từ **build context** vào image, không phải runtime bind mount.
- `ENV` thiết lập mặc định trong image; ở đây tránh tạo `__pycache__` khi chạy và giúp log Python không bị buffer lâu.
- `USER` dùng UID/GID số để không cần tên user trong `/etc/passwd` cho ví dụ này.
- `EXPOSE 8080` chỉ mô tả cổng, không tự publish ra host.
- Image dựa trên `python:3.12-alpine`; với production nên kiểm tra tag/digest, bản vá, SBOM và native library/architecture compatibility.

### 8.4. File `api/.dockerignore`

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.log
*.pem
*.key
```

File `.dockerignore` thuộc **root của build context** (`api/`). Nó giúp tránh đưa tệp dư, file bí mật hoặc log vào build context. Tuy nhiên `.dockerignore` không thay thế kiểm soát secrets: không nên lưu credential vào source, và các pattern phải phù hợp project thực tế (không vô tình bỏ qua file cần thiết để build).

### 8.5. File `compose.yaml`

```yaml
name: compose-image-build-lab

services:
  stock-web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18089:80"

  local-api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      GREETING: "Xin chào từ image được build"
    ports:
      - "127.0.0.1:18090:8080"
```

Hãy chú ý đối chiếu:

| Service | Nguồn image | Cổng container | Cổng trên Docker host |
| --- | --- | --- | --- |
| `stock-web` | `image: nginx:alpine` | 80 | `127.0.0.1:18089` |
| `local-api` | `build.context: ./api` | 8080 | `127.0.0.1:18090` |

Vì không khai báo `networks`, Compose thường tạo **user-defined default network** cho project và gắn hai service vào đó. `stock-web` và `local-api` có thể gọi nhau qua tên service trong cùng network nếu ứng dụng hỗ trợ.

`name: compose-image-build-lab` cố định tên project cho lab; trên host dùng chung, nếu tên trùng project có sẵn, **phải đổi tên** trước khi thực hiện. Top-level `name` được hỗ trợ ở Compose hiện đại; xác nhận qua `docker compose config`.

### 8.6. Kiểm tra cú pháp trước khi tạo container

Từ thư mục `compose-image-build-lab/`:

```bash
docker compose version
docker context show
docker compose config
```

Khi Compose resolve thành công, kiểm tra phần `services`, đường dẫn `build.context`, port mappings và environment.

**Quan trọng:** `docker compose config` chỉ chứng minh Compose parse và chuẩn hóa cấu hình, không chứng minh Dockerfile build được, registry hoạt động hoặc ứng dụng sẽ chạy.

### 8.7. Pull image có sẵn, build API và chạy project

Có thể tách từng bước để hiểu cơ chế:

```bash
docker compose pull stock-web
docker compose build local-api
docker compose up -d
```

Hoặc dùng một lệnh yêu cầu build những service có cấu hình build trước khi up:

```bash
docker compose up -d --build
```

Trong pipeline thực, lựa chọn lệnh phụ thuộc việc muốn chủ động cập nhật base/registry image và việc pin versions/digests. Không nhầm `docker compose pull stock-web` với việc cập nhật `python:3.12-alpine` đang được Dockerfile của API sử dụng; base image khi build do builder/pull policy của build quyết định.

Kiểm tra:

```bash
docker compose ps
docker compose images
docker compose logs --tail=30 local-api
```

Kết quả cần quan sát là hai container ở trạng thái chạy, tên service đúng và API log có dòng `local-api listening on :8080`.

### 8.8. Gọi hai service từ host

Trên **Docker host** (hoặc máy Docker Desktop được forwarding hỗ trợ):

```bash
curl --fail --show-error http://127.0.0.1:18089/
curl --fail --show-error http://127.0.0.1:18090/
curl --fail --show-error http://127.0.0.1:18090/healthz
```

- URL `:18089` trả trang mặc định Nginx.
- URL `:18090/` trả JSON chứa `service` và `greeting`.
- URL `:18090/healthz` trả JSON `{"status": "ok"}`.

Nếu Docker CLI đang nói chuyện với **remote daemon**, `127.0.0.1` của laptop không tự truy cập được host published ports của remote server. Cần kiểm tra trên đúng host hoặc qua đường truy cập bảo mật được phê duyệt.

### 8.9. Gọi Nginx từ API qua service name

Không dùng port host `18089` khi hai container cùng network. Có thể kiểm tra từ container API, vì image Python đã có `urllib` standard library:

```bash
docker compose exec local-api \
  python -c "from urllib.request import urlopen; print(urlopen('http://stock-web:80/', timeout=2).status)"
```

Kết quả dự kiến:

```text
200
```

Đây là một lời gọi **container → container** qua tên service `stock-web` và cổng **80 của container đích**. Không cần published port cho hướng kết nối này; `ports` trong lab chỉ phục vụ quan sát từ host.

### 8.10. Kiểm tra image và container thực sự được dùng

```bash
docker compose images
docker compose ps -q local-api
```

Sau đó inspect ID container thực (giá trị bên dưới chỉ là placeholder):

```bash
docker container inspect --format \
  'image_id={{.Image}} image_ref={{.Config.Image}}' \
  CONTAINER_ID
```

`image_ref` có thể là tên image do Compose tạo cho service build-only; `image_id` xác định image config của container thực. Điều này giúp phân biệt “source đã thay” với “container đang chạy image cũ”.

### 8.11. Dọn tài nguyên của riêng lab

```bash
docker compose down
```

Lệnh dừng và xóa container/network do project quản lý trong trường hợp thông thường; **không tự xóa toàn bộ images đã pull hoặc build** và không phải lệnh xóa dữ liệu host bất kỳ.

Đừng thêm `-v` hoặc `--rmi all` tùy tiện khi chuyển ví dụ sang project có database/volumes hoặc image đang được workload khác dùng. Chỉ xóa đúng tài nguyên thử nghiệm sau khi kiểm tra ảnh hưởng.

## 9. Thử thay đổi mã nguồn: tại sao `restart` không đủ?

Lab ở trên có `server.py` được `COPY` vào image. Hãy thử sau khi đã chạy lần đầu.

### Thay mã nguồn

Sửa `server.py`, ví dụ bổ sung một trường trong JSON trả về:

```python
response = {
    "service": "local-api",
    "greeting": os.environ.get("GREETING", "Hello"),
    "build_marker": "v2",
}
```

Đoạn trên **thay thế nhánh response** cho đường dẫn `/`, không thêm một đoạn code ngoài ngữ cảnh `Handler.do_GET`. Khi thay source xong, image đang chạy vẫn chứa bản code đã được `COPY` lúc build trước.

### Lệnh không đủ

```bash
docker compose restart local-api
```

Lệnh này restart container hiện có nhưng **không** build source mới. Đối với image-only service, tương tự: restart không tự pull image tag đã đổi trên registry.

### Lệnh cần cho source đã được `COPY` vào image

```bash
docker compose up -d --build local-api
```

Compose yêu cầu build và có thể recreate container khi cấu hình/image thay đổi theo quy tắc của `up`. Sau đó kiểm tra JSON:

```bash
curl --fail --show-error http://127.0.0.1:18090/
```

Kỳ vọng thấy `build_marker: "v2"` nếu source được sửa đúng và container đã chạy image vừa build.

Có thể tách quá trình:

```bash
docker compose build local-api
docker compose up -d local-api
```

Cần xác nhận container được cập nhật, bởi bước `build` **một mình** không thay container đang chạy. Nếu muốn bắt buộc recreate trong bài thử cô lập:

```bash
docker compose up -d --no-deps --force-recreate local-api
```

Chỉ áp dụng khi chắc chắn image mới đã được build và việc recreate service an toàn. Với database hoặc service giữ state trong writable layer, recreate có thể làm mất dữ liệu không được gắn volume.

### Thay environment khác thay source

Nếu chỉ thay:

```yaml
environment:
  GREETING: "Xin chào bản cấu hình mới"
```

thì về nguyên tắc không cần build lại Dockerfile; cần **recreate container với cấu hình runtime mới**:

```bash
docker compose up -d local-api
```

`restart` không tạo lại container từ cấu hình Compose đã đổi, nên không nên dùng nó để áp dụng thay đổi environment, port hoặc mount.

## 10. Phân biệt build-time configuration và runtime configuration

Hai nhóm này có điểm vào và thời điểm khác nhau:

| Thuộc tính | Thời điểm áp dụng | Ví dụ | Ảnh hưởng |
| --- | --- | --- | --- |
| `build.context` | Build time | `./api` | Xác định nguồn builder |
| `build.dockerfile` | Build time | `Dockerfile` | Xác định Dockerfile |
| `build.args` | Build time | `BUILD_VERSION=1.0` | Đầu vào ARG của Dockerfile |
| `build.target` | Build time | `runtime` | Chọn build stage |
| `build.secrets` | Build time nếu BuildKit/Compose hỗ trợ | Secret mount cho package registry | Không nên lưu secrets vào layer |
| `image` | Lựa chọn/định danh artifact | `example/api:1.0` | Tham chiếu image dùng để chạy hoặc tag sau build |
| `environment` | Runtime | `APP_ENV=production` | Biến môi trường cho process/container |
| `env_file` | Runtime | `./runtime.env` | Cấp biến môi trường cho service |
| `command` | Runtime | `["python", "server.py"]` | Ghi đè CMD của image |
| `entrypoint` | Runtime | `["/app/start"]` | Ghi đè ENTRYPOINT của image |
| `ports` | Runtime | `127.0.0.1:18090:8080` | Host port publishing |
| `volumes` | Runtime | `app-data:/data` | Mount dữ liệu ngoài writable layer |
| `healthcheck` | Runtime config/image default | Probe HTTP nội bộ | Theo dõi trạng thái sức khỏe |

### Ví dụ `ARG` không phải `environment`

Dockerfile:

```dockerfile
ARG BUILD_VERSION=dev
LABEL org.opencontainers.image.version=$BUILD_VERSION
```

Compose:

```yaml
services:
  api:
    build:
      context: ./api
      args:
        BUILD_VERSION: "1.2.3"
    environment:
      APP_ENV: production
```

`BUILD_VERSION` được truyền vào quá trình build; `APP_ENV` được cấp cho tiến trình của container khi chạy. Một `ARG` không tự trở thành runtime environment variable chỉ vì đã xuất hiện trong Dockerfile.

**Không truyền mật khẩu, API token hoặc private keys qua `build.args` rồi tin chúng biến mất an toàn.** Giá trị build args có thể xuất hiện trong metadata, history, provenance hoặc logs tùy pipeline. Dùng cơ chế BuildKit secrets phù hợp cho dữ liệu nhạy cảm, đồng thời kiểm soát quyền truy cập builder và cache.

## 11. Build context, `.dockerignore` và BuildKit cache ảnh hưởng thế nào?

Khi Compose build service, builder sử dụng build context và Dockerfile. Tăng tốc độ build không phải công việc chỉ của `docker compose build`, mà còn phụ thuộc cách tổ chức Dockerfile.

### Build context càng rộng, rủi ro càng lớn

Đặt:

```yaml
build:
  context: .
```

khi repository có nhiều thư mục khổng lồ, dữ liệu nhạy cảm hoặc artifacts không liên quan có thể làm tăng công xử lý context và rủi ro lộ file nếu `COPY . .` dùng tùy tiện.

Nên:

- Chọn context nhỏ nhất đủ chứa đầu vào.
- Dùng `.dockerignore` đúng thư mục context.
- Tách file dependency và source có tần suất thay đổi khác nhau để tối ưu cache.
- Tránh `COPY . .` nếu có thể chỉ copy file thật sự cần thiết.
- Không đưa `.env`, private keys, logs và dữ liệu production vào image.
- Dùng multi-stage build để runtime image không chứa compiler/toolchain không cần thiết.

### Cache hit không có nghĩa source mới đã chạy

Một builder có thể tái sử dụng cached layers nếu đầu vào không đổi. Đó là hành vi mong muốn để build nhanh. Nhưng:

- Thay đổi file ngoài context **không** nhất thiết làm invalid cache.
- File bị `.dockerignore` loại ra không được copy vào image chỉ vì nó thay ở host.
- Image được build mới không tự cập nhật container nếu chưa recreate.
- Build cache không bảo đảm base image tag chưa bị thay đổi ở registry.
- Kết quả build thành công chưa chứng minh image chạy được trên mọi platform đích.

Khi cần kiểm tra rebuild không dùng cache:

```bash
docker compose build --no-cache local-api
```

`--no-cache` yêu cầu builder không dùng cache cho các bước build, **không tự bảo đảm base image đã được cập nhật**. Với môi trường hỗ trợ, có thể yêu cầu thử pull bản base mới:

```bash
docker compose build --pull local-api
```

Dù vậy, cần bảo đảm chính sách version/digest, tránh vô tình thay nền tảng build khi muốn tái lập artifact. Không chạy `docker builder prune` hoặc xóa cache diện rộng trên host chia sẻ chỉ vì muốn kiểm tra một service.

## 12. Khi nào dùng tag/digest và khi nào cần publish registry?

Trong phát triển cục bộ:

```yaml
services:
  api:
    build: ./api
```

Compose build tạo image để dùng trên Docker Engine đang kết nối. Không có bước push tự động chỉ vì `up` đã chạy.

Trong pipeline cần chia sẻ image tới staging/production:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    pull_policy: build
    build:
      context: ./api
```

Đây là cấu hình **minh họa** khi Compose hỗ trợ chính sách `build`; registry path phải thay bằng địa chỉ thật. Để phát hành có kiểm soát:

1. Build artifact trên builder/CI được phê duyệt.
2. Chạy tests, vulnerability scanning/SBOM/provenance theo policy.
3. Gắn tag rõ ràng hoặc định danh theo digest.
4. Push tới registry có quyền phù hợp, bằng một bước explicit.
5. Ghi index/manifest digest sau khi push.
6. Ở deployment, ưu tiên **chạy image đã phát hành** bằng `image`/digest, không phụ thuộc source và compiler trên production host.
7. Xác minh container đang dùng đúng digest/platform và health checks đạt.

Ví dụ cách push bằng Compose khi image có tên registry:

```bash
# Chỉ chạy trên CI/host được phép publish.
docker compose push api
```

**Không dùng** lệnh trên trong bài lab địa phương nếu không có repository và quyền push. Một cách triển khai phổ biến là tách `compose.yaml` cho development có `build`, và cấu hình deployment chỉ sử dụng image đã được công bố; điều này làm ranh giới **build vs deploy** rõ ràng.

## 13. `.env`, nội suy biến và `env_file`: tránh lẫn lộn

Compose có thể dùng các biến để quyết định image/tag:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
```

Trong cấu hình này, `${NGINX_TAG:-alpine}` được Compose **nội suy khi đọc file** từ các nguồn biến môi trường mà Compose hỗ trợ. Nó không tự tạo runtime environment variable `NGINX_TAG` bên trong container Nginx.

Ví dụ dùng `.env` ở thư mục project:

```dotenv
NGINX_TAG=alpine
```

Khi gọi `docker compose config`, Compose sẽ hiển thị giá trị đã được resolve tùy môi trường và các quy tắc ưu tiên biến.

Phân biệt ba mục đích:

| Cơ chế | Mục đích | Cảnh báo |
| --- | --- | --- |
| `${VAR}` trong Compose YAML | Nội suy cấu hình Compose | Biến chưa có có thể dẫn tới giá trị rỗng hoặc lỗi theo cú pháp |
| `environment:` | Đặt runtime env cho process trong container | Có thể lộ khi inspect/log, không phải secret vault |
| `env_file:` | Đưa biến từ file vào runtime service | Không đồng nghĩa tự truyền tất cả biến trong file tới các bước build |

Không sử dụng `.env` như một nơi bảo mật credentials mặc định. File môi trường có thể bị commit nhầm; output của `docker compose config` hoặc `docker inspect` cũng có thể hiển thị giá trị nhạy cảm. Với secrets, chọn cơ chế secret management của môi trường triển khai.

### Ví dụ env_file

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./runtime.env
```

File `runtime.env` dùng cho runtime config; đây là ví dụ thiết kế, không phải hướng dẫn đặt password production vào plaintext trong repository. Đường dẫn tương đối của file nên được kiểm tra bằng Compose config, nhất là khi dùng nhiều file hoặc project directory đặc biệt.

## 14. Network và volume không phụ thuộc image lấy từ đâu

Dù service dùng `image` hay `build`, Compose vẫn cấu hình runtime network/volume tương tự nhau.

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18089:80"
    networks:
      - front

  api:
    build: ./api
    networks:
      - front
      - data
    volumes:
      - api-data:/var/lib/api

networks:
  front: {}
  data:
    internal: true

volumes:
  api-data:
```

**Giới hạn của ví dụ:** Dockerfile/API từ lab không dùng đường dẫn `/var/lib/api`; cấu hình volume này chỉ minh họa cách mount một đường dẫn cho một ứng dụng **thực sự được lập trình để sử dụng nó**. Mount đúng path không tự làm dữ liệu ứng dụng trở nên bền vững nếu ứng dụng ghi ở path khác.

Một số nguyên tắc:

- `COPY /app/...` lúc build tạo file trong image; `volumes` lúc runtime có thể **che nội dung image** tại mount target.
- Container `web` có published host port, nhưng `api` cùng network `front` có thể giao tiếp qua service DNS name và container port mà không cần publish cổng API.
- `internal: true` chỉ áp dụng cho network tương ứng và không thay authentication/authorization.
- Named volumes sống qua nhiều thao tác recreate theo thiết kế; chúng vẫn cần backup và kiểm soát xóa.
- Một container được thay mới sẽ có writable layer mới; không lưu dữ liệu nghiệp vụ chỉ trong lớp ghi của container.

Không xem `build` là một dạng mount tự động đồng bộ source vào runtime. Nếu muốn code thay đổi tức thời trong development, cần `volumes` bind mount được thiết kế riêng và cơ chế reload phù hợp.

## 15. Cấu hình nhiều môi trường: phát triển từ source, production từ artifact

Một dự án có thể dùng Compose file cơ sở và file override cho môi trường khác nhau. Tuy nhiên cần hiểu **merge rules**, đường dẫn tương đối, biến nội suy và phiên bản Compose; không chỉ chồng YAML như hai văn bản thông thường.

Ví dụ cấu hình **development**:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:18090:8080"
```

Ví dụ cấu hình **deployment** dùng một image đã được phát hành:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<DIGEST_THUC_TE>
    ports:
      - "127.0.0.1:18090:8080"
```

Hai đoạn trên là **hai cách cấu hình thay thế**, không phải hai file có thể merge tùy ý để tự động xóa thuộc tính `build` khỏi nhau. Khi merge mà file base đã có `build`, cấu hình cuối có thể **vẫn giữ `build`** nếu không có cơ chế reset/override rõ ràng. Để tránh deploy nhầm bằng source local:

- Dùng cấu hình deployment độc lập không khai báo `build`, hoặc
- Dùng cơ chế override/reset được phiên bản Compose hỗ trợ và **xác minh kết quả qua `docker compose config`**.
- Áp dụng policy chỉ cho phép image từ registry đã duyệt và kiểm chứng digest.
- Hạn chế quyền Docker daemon trên production host, không build code không tin cậy tại đó.

**Một mục tiêu tốt:** pipeline tạo image một lần; staging/production dùng cùng digest và cấu hình runtime phù hợp. Nếu build lại trên mỗi host deployment, các tag base/dependency hoặc nền tảng CPU khác nhau có thể dẫn tới artifact khác nhau.

## 16. Chọn platform và build đa nền tảng trong Compose

`image` có thể tham chiếu một image multi-platform; Docker Engine chọn manifest phù hợp host hoặc `platform` được yêu cầu. Nếu service cần chạy đúng platform:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    platform: linux/arm64
```

Lệnh trên không tự cài QEMU hoặc tự biên dịch lại binary. Nếu image tag không có manifest ARM64, runtime không tương thích hoặc host không hỗ trợ emulation/native, container có thể thất bại.

Nếu service có `build`, Compose specification còn cho phép chỉ định các build target platforms trong môi trường hỗ trợ:

```yaml
services:
  api:
    build:
      context: ./api
      platforms:
        - linux/amd64
        - linux/arm64
    image: registry.example.com/team/api:1.2.3
```

**Không mặc định `docker compose up` trên mọi local image store có thể load một multi-platform image.** Tùy Docker Engine/containerd image store và builder/exporter, việc xuất multi-platform image vào local Docker image store có thể có giới hạn; workflow release thường build/push multi-platform index lên registry bằng Buildx hoặc Compose hỗ trợ. Cần kiểm tra từng platform bằng native runtime tests, không chỉ kiểm tra build thành công.

Với `platform` runtime và `build.platforms`, cần đảm bảo platform được chọn để chạy được hỗ trợ trong tập platform build khi kết hợp chúng.

## 17. Bảo mật khi dùng image có sẵn và khi tự build

Mỗi cách tạo service có mô hình đe dọa khác nhau.

### Dùng image đã có

Rủi ro chủ yếu:

- Image đến từ registry/repository giả mạo hoặc không được phê duyệt.
- Tag mutable trỏ tới phiên bản khác khi pull.
- Có package lỗ hổng, entrypoint độc hại hoặc user mặc định quá nhiều quyền.
- Image thiếu kiến trúc đích hoặc thư viện native tương thích.
- Bản phát hành chưa được kiểm tra SBOM/chữ ký/provenance.

Kiểm soát:

1. Chọn registry và publisher đáng tin, dùng image digest khi cần bất biến.
2. Kiểm tra provenance, chữ ký/attestations và policy của tổ chức khi được hỗ trợ.
3. Quét CVE, kiểm tra base image và lịch cập nhật.
4. Xác nhận `USER`, entrypoint, cổng, volume và Linux capabilities.
5. Không cấp Docker socket hoặc mounts nhạy cảm cho image chưa được đánh giá.

### Tự build từ Dockerfile

Rủi ro bổ sung:

- `COPY . .` vô tình đưa secrets, khóa riêng hoặc file nội bộ vào image.
- Build args hoặc `RUN` làm lộ credentials trong layers/history/logs/cache.
- Build context chứa file độc hại/không được review.
- Dependency tải trong build bị thay đổi hoặc không được khóa.
- Builder có quyền push/registry token hoặc Docker daemon access quá rộng.
- Một thay đổi source không thực sự nằm trong image đang chạy do cache/context sai.

Kiểm soát:

1. Review Dockerfile và giới hạn build context.
2. Dùng `.dockerignore`, BuildKit secret mounts cho dữ liệu nhạy cảm.
3. Pin base images/dependencies và cập nhật có kiểm soát.
4. Chạy tests, scan, tạo SBOM/provenance và record digest.
5. Xây dựng image dưới CI được cô lập, ít quyền.
6. Chạy container non-root khi khả thi, giới hạn memory/CPU, filesystem và network.
7. Không đồng nhất **build thành công** với **image được phép deploy**.

### Cả hai cách đều cần kiểm soát runtime

Ngay cả một image đã được ký vẫn có thể chạy với `privileged: true`, mount host root hoặc publish nhầm database port. Vì thế **image provenance** và **runtime security** là hai lớp cần áp dụng đồng thời.

## 18. Bảng chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `docker compose config` hợp lệ nhưng build thất bại | Dockerfile/source/dependency sai | Chạy `docker compose build SERVICE`, đọc lỗi builder |
| Compose báo không tìm thấy Dockerfile | `dockerfile` resolve theo `build.context` | Xác minh context và đường dẫn Dockerfile |
| `COPY app.py` báo file không tồn tại | File ngoài context hoặc bị `.dockerignore` loại | Xem context, file thật và ignore rules |
| Build context rất lớn | Dùng `context: .` quá rộng, thiếu `.dockerignore` | Thu nhỏ context và bỏ file không cần |
| Sửa source rồi `restart` vẫn là code cũ | Restart không build lại image | `up -d --build SERVICE`, xác minh image ID |
| Chạy `docker compose build` nhưng API vẫn cũ | Build không tự recreate container đang chạy | `docker compose up -d SERVICE` và kiểm tra |
| `image` + `build` nhưng Compose lại pull | `pull_policy`/lệnh khiến pull được ưu tiên | Xem policy, dùng `pull_policy: build` khi hỗ trợ |
| `pull_policy: build` bị từ chối | Compose version không hỗ trợ | Kiểm tra version, dùng explicit build/up flags |
| Image-only service không khởi động | Image/tag không tồn tại, registry/auth/network lỗi | Kiểm tra tham chiếu, quyền pull và daemon |
| Registry private trả `unauthorized` | Chưa đăng nhập hoặc token thiếu quyền | Dùng registry login/secret manager hợp lệ |
| `nginx:alpine` không thay đổi sau update | Local cache/tag và pull policy | Pull có chủ đích, xác minh digest mới |
| Image tag giống nhau nhưng container khác phiên bản | Tag mutable hoặc image local/remote khác | So `.Image`, registry digest và rollout record |
| `no matching manifest` | Image không có OS/architecture đích | Kiểm tra image manifest/platform, build/pull đúng |
| `exec format error` | Binary sai architecture hoặc entrypoint | Inspect platform và executable |
| API không truy cập được qua host | Không publish, app chỉ bind loopback container hoặc sai port | Inspect `ports`, listener và Docker context |
| API gọi `localhost` thay DB service | `localhost` ở container nguồn | Dùng service DNS name và port nội bộ |
| Host mount che code đã copy trong image | `volumes` bind mount lên `/app` | Kiểm tra mount và source trên daemon host |
| Không thấy file của source khi build qua remote Engine | Nhầm build context với runtime bind mount hoặc context bị ignore | Phân biệt build-time context với mount-time paths |
| `env_file` không có tác dụng trong `RUN` Dockerfile | Runtime env khác build args | Dùng build args có chủ đích, secrets đúng cơ chế |
| Thay `environment` rồi `restart` không cập nhật | Container chưa được recreate với config mới | `docker compose up -d SERVICE` |
| Dùng Compose merge và production vẫn build | Thuộc tính `build` còn từ base file | `docker compose config`, tách file deployment |
| `docker compose down` rồi dữ liệu DB mất | DB ghi vào writable layer, không có volume | Gắn named volume, backup và khôi phục đúng |
| `pull` ảnh hưởng image nhưng build vẫn dùng base cũ | Pull service image khác pulling Dockerfile `FROM` | Xem builder `--pull`, base digest và cache |
| Có image mới nhưng service vẫn unhealthy | Build/pull không chứng minh runtime readiness | Logs, healthcheck, dependencies, resources |
| Local port bị chiếm | Host port mapping trùng service khác | Đổi host port, giữ container port nếu phù hợp |
| `docker compose push` không push API | Service thiếu `image` tag hoặc credentials | Gán image registry ref và kiểm tra auth |
| Docker Desktop khác Linux server | VM/file sharing/port forwarding/architecture | Kiểm tra context, filesystem host và platform |

### Quy trình điều tra có thứ tự

1. **Xác định service:** tên service, file Compose được dùng và tên project.
2. **Đọc cấu hình đã resolve:** `docker compose config`, kiểm tra `image`, `build`, `pull_policy`, `ports`, `volumes`, `environment`.
3. **Xác định Engine:** `docker context show`, `docker version`, Engine local hay remote.
4. **Xác định artifact:** đã pull từ registry hay build từ source; image ID/digest nào?
5. **Xác định container:** đang dùng image nào, tạo trước hay sau thay đổi, có cần recreate?
6. **Đọc logs/build errors:** lỗi Dockerfile/context, network, permission hay ứng dụng?
7. **Kiểm tra network/volume/health:** container chạy đúng chưa, endpoint trả response không, dữ liệu có mount đúng không?
8. **Khắc phục có kiểm chứng:** chỉ thay đúng service/cấu hình cần thiết, chạy lại test rồi ghi nhận artifact thực dùng.

**Không dùng `docker system prune -a`, `docker compose down -v`, xóa image/volume hàng loạt hoặc tắt bảo mật** như biện pháp mặc định để sửa lỗi chọn nhầm `image`/`build`.

## 19. Checklist trước khi triển khai service Compose

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Service dùng image sẵn hay tự build? | `image`, `build`, policy có chủ đích |
| Khi có cả `image` và `build`, ưu tiên nào được mong muốn? | `pull_policy` phù hợp hoặc explicit build/pull |
| Image đã được xác minh nguồn gốc? | Registry, digest, chữ ký/provenance theo policy |
| Dockerfile có đúng context không? | `docker compose config`, file layout và `COPY` |
| `.dockerignore` đầy đủ? | Không chứa secrets, cache/artefacts dư |
| Build có khóa dependency/base? | Digest/lockfile và quy trình cập nhật |
| Build-time args/secrets được tách khỏi runtime env? | Không rò credential vào image metadata/log |
| Image có platform phù hợp? | Inspect manifest/index và thử chạy native |
| Container có chạy image mới sau update? | Image ID, container recreate, functional tests |
| Host ports có đúng phạm vi? | Bind loopback/public theo thiết kế, firewall |
| Service discovery dùng đúng tên/cổng nội bộ? | Compose network và ứng dụng listener |
| Volume có bảo vệ dữ liệu khi recreate? | Mount path, backup, restore test |
| Service có giới hạn CPU/RAM, healthcheck? | Config thực, metrics và readiness tests |
| CI có tách build và deploy? | Artifact tag/digest được record và promote |
| Có quyền registry tối thiểu? | Pull cho deploy, push chỉ ở release job |
| Compose version đủ hỗ trợ field/option đã dùng? | `docker compose version`, config/runtime verification |
| Có kế hoạch rollback và cleanup an toàn? | Không xóa volumes hoặc image đang dùng |
| Log/monitoring phản ánh đúng instance? | Container ID, image digest, network và health |

## 20. Câu hỏi tự kiểm tra

1. Service, image và container khác nhau như thế nào trong Docker Compose?
2. `image: nginx:alpine` và `build: ./api` lấy artifact từ những nguồn nào?
3. Một service có thể khai báo đồng thời `image` và `build` không? Nếu có, cần kiểm soát điều gì?
4. Vì sao không nên giả định mọi lệnh `up` đều build lại code mới?
5. `build.context` và `build.dockerfile` giải quyết đường dẫn tương đối ra sao?
6. Trong cấu trúc `api/Dockerfile`, vì sao `COPY server.py .` thường tìm file trong context `./api`?
7. `.dockerignore` giúp những gì và có thay thế secret management không?
8. Một image-only service có bắt buộc có Dockerfile trong project không?
9. Nếu không có `image`, Compose thường đặt tên image sau build theo cách nào?
10. Tag mutable khác digest bất biến về cách xác định artifact như thế nào?
11. Khi có `image` + `build`, `pull_policy` điều khiển điều gì?
12. Vì sao dùng `pull_policy: build` cần kiểm tra Compose version?
13. `docker compose pull stock-web` khác `docker compose build local-api` thế nào?
14. `docker compose build` có tự thay container đang chạy không?
15. Vì sao `docker compose restart` không đưa source sửa mới vào image?
16. Trong lab, tại sao API cần `0.0.0.0:8080` thay vì chỉ listen `127.0.0.1:8080`?
17. `EXPOSE 8080` có tự publish host port 18090 không?
18. Tại sao container API gọi `http://stock-web:80/` thay vì `localhost:18089`?
19. `build.args` và `environment` khác nhau ở thời điểm và phạm vi ra sao?
20. Vì sao không dùng build arg để truyền registry token/private key?
21. Nếu `docker compose config` thành công, có thể kết luận service đã chạy đúng không?
22. Khác nhau giữa cấu hình `env_file` và `.env` dùng cho Compose interpolation?
23. Vì sao deploy production thường ưu tiên image đã phát hành qua registry thay vì build lại trên host?
24. Nếu `image` và `build` trong hai Compose files bị merge, điều gì cần xác minh?
25. Với multi-platform image, vì sao cùng tag có thể kéo những manifest khác nhau trên AMD64 và ARM64?
26. Nếu một mount `/app` che code đã được COPY trong image, cần kiểm tra gì?
27. Vì sao `docker compose down` thường không xóa image hoặc named volume?
28. Những bằng chứng nào giúp xác nhận image được test chính là image đang chạy?
29. Vì sao build cache hit chưa chứng minh image đã chứa file source bạn vừa sửa?
30. Trước khi chuyển service từ `build` ở development sang `image` ở production, cần kiểm soát những bước nào?

**Ghi nhớ:** Trong Compose, **`image` chọn artifact đã tồn tại hoặc có thể pull**, còn **`build` mô tả cách tạo artifact từ Dockerfile và build context**. Khi dùng **cả `image` và `build`**, phải kiểm soát **`pull_policy` và lệnh thực hiện**, không giả định Compose luôn rebuild source. `docker compose build` **không tự thay container đang chạy**; `docker compose restart` **không cập nhật image/config mới**; `docker compose up -d --build` là một cách rõ ràng để build và cập nhật service trong môi trường phát triển. Để vận hành an toàn, phân biệt **build-time với runtime**, xác minh **context, image ID/digest, network, ports, volumes và health**, đồng thời dùng artifact đã được kiểm thử và định danh bằng digest khi triển khai.
