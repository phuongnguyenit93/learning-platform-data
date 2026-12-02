# Dùng image đã kiểm chứng thay vì build lại không kiểm soát ở mỗi môi trường

> **Chương:** Quản lý nhiều môi trường  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một nhóm phát triển có ba môi trường **development**, **staging** và **production**. Cả ba đều chạy cùng một service API qua Docker Compose. Nếu từng môi trường tự gọi `docker compose up --build` từ source hiện có, ta có thể vô tình chạy **ba image khác nhau** dù cả ba có cùng nhãn phiên bản. Build context thay đổi, dependency được tải ở các thời điểm khác nhau, base image tag trỏ tới bản mới, cache khác nhau hoặc pipeline đọc nhầm commit đều khiến artifact thay đổi.

Khi staging pass kiểm thử, nhưng production lại **build từ đầu**, kết quả staging không còn là bằng chứng đáng tin rằng **đúng artifact** production sắp chạy đã được kiểm tra. Để giảm rủi ro, cần tách:

1. **Build:** tạo một image từ một commit/nguồn được kiểm soát.
2. **Verify:** kiểm thử image đó, quét lỗ hổng, kiểm tra nguồn gốc/chính sách và phê duyệt **định danh artifact**.
3. **Publish:** đẩy image lên registry được quản trị và ghi lại digest bất biến của nội dung image.
4. **Promote:** dev/staging/prod dùng **đúng image đã phê duyệt**, không build lại từ source ở mỗi điểm đến.
5. **Configure:** thay đổi host, URL, secrets, resource limits, network, volume và replica theo môi trường **mà không sửa binary/code trong image**.
6. **Observe/rollback:** xác nhận image nào thực sự chạy và có thể trở lại artifact trước đó nếu cần.

Đây là nguyên tắc **build once, deploy many**. Nó không bảo đảm mọi môi trường có hành vi giống hệt nhau — dữ liệu, kernel, kiến trúc CPU, cấu hình và dependency bên ngoài vẫn có thể khác — nhưng nó loại bỏ một biến số rất lớn: **khác biệt do build lại không kiểm soát**.

Bài học trình bày Docker image ID so với registry digest, cách dùng `image`/`build` trong Compose, config theo môi trường, pipeline promotion, quản lý secrets và rollback. Phần lab tự chứa minh họa **build một image Python duy nhất**, chạy ở hai Compose project có cấu hình runtime khác nhau, rồi chứng minh cả hai container dùng **cùng image ID trên cùng Docker Engine**.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài này, bạn có thể:

1. Giải thích vì sao “cùng Dockerfile” hoặc “cùng tag” **không** chứng minh hai môi trường chạy cùng artifact.
2. Phân biệt **source commit**, **image tag**, **local image ID**, **registry manifest digest** và **multi-platform index digest**.
3. Thiết kế pipeline build một lần, kiểm thử và phê duyệt rồi đưa **cùng image digest** sang staging/production.
4. Viết Compose deployment với `image:` và **không có `build:`**, phân biệt `up --build`, `up --no-build`, `--pull` và `docker compose pull`.
5. Dùng `--env-file`, `environment` và file override một cách có kiểm soát, không “bake” secret hay URL môi trường vào image.
6. Kiểm tra `docker compose config --images`, `docker image inspect`, `docker inspect .Image` và registry digest theo đúng tầng.
7. Chạy lab hai project biệt lập, biết vì sao **image ID giống nhau** nhưng response HTTP khác nhau do biến môi trường.
8. Nhận diện các lỗi do mutable tag, cache/build context, architecture, env precedence, profile, persistent volume và database migrations.
9. Đề xuất kiểm soát về artifact provenance, scan/signature, quyền registry, promotion approval và rollback an toàn.

**Chuẩn bị:** Docker Engine hoặc Docker Desktop đang chạy, Docker Compose V2, terminal, editor và quyền tải image base:

```bash
docker compose version
docker version
docker context show
```

Lab dùng `python:3.12-alpine` để build **một lần duy nhất**. Không cần registry riêng hay quyền push image để làm lab. Các ví dụ registry phía sau là **kịch bản triển khai**, cần thay placeholder bằng registry/digest thật đã kiểm chứng nếu áp dụng.

## 2. Vì sao build riêng ở mỗi môi trường không kiểm soát được?

### 2.1. Một Dockerfile có thể cho kết quả khác nhau

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src/ ./src/
CMD ["python", "-m", "src.main"]
```

Đây là ví dụ kiến trúc, **chưa runnable** vì các file `requirements.txt`/`src.main` không được cung cấp trong phần này. Giả sử image được build ba lần:

```text
Git commit C
      |
      +-- Dev runner ----- docker build -----> IMAGE A
      |
      +-- Staging runner - docker build -----> IMAGE B
      |
      +-- Prod runner ---- docker build -----> IMAGE C

                A, B, C KHÔNG TỰ ĐỘNG giống nhau
```

Khác biệt có thể đến từ:

- `FROM python:3.12-alpine` là **tag có thể di chuyển** theo thời gian, nếu chưa pin digest.
- Package cài qua network có thể đổi do lockfile không chặt hoặc nguồn package thay đổi.
- `COPY` lấy build context từ thư mục/commit khác nhau; file không được theo dõi trong Git vô tình có mặt.
- Build args, thời gian build, toolchain, CPU architecture, locale hoặc biến môi trường build khác nhau.
- CI runner dùng BuildKit/cache/network/mirror khác nhau.
- Một môi trường đã build từ tag Git mới, môi trường khác vẫn dùng commit cũ.
- Một Dockerfile tự tải script/build artifact không có checksum/provenance.

**Không nên suy ngược rằng build riêng tất yếu khác nhau**: các build hoàn toàn tái tạo được *có thể* cho cùng digest khi inputs được khóa. Nhưng vận hành theo kiểu “mỗi môi trường cứ build lại” không tự **chứng minh hoặc ép buộc** điều đó. Build một lần và promote theo digest giảm đáng kể bề mặt sai lệch.

### 2.2. Cùng tên tag chưa chắc cùng nội dung

```text
registry.example.com/team/api:1.0.0
```

Tag là một **tên tham chiếu** tới manifest; registry có thể cho phép ghi đè tag. Hôm nay `:1.0.0` trỏ tới digest D1, ngày mai ai đó push lại và nó trỏ tới D2. Nếu staging pull D1 còn production pull D2, nhãn phiên bản giống nhau **không chứng minh** artifact giống nhau.

Các nhãn như `stable`, `latest`, `main` càng thường được cập nhật. Thậm chí tag chứa SHA commit cũng chỉ là quy ước đặt tên; cần registry policy để ngăn ghi đè và **xác minh digest thật**.

### 2.3. Điều kiện quan trọng của một lần kiểm thử có giá trị

Muốn nói “production đang chạy image đã qua staging”, phải truy vết được:

```text
Commit/source được duyệt
       |
       v
Build job (có lockfile, build args, toolchain xác định)
       |
       v
Image artifact + image/manifest digest
       |
       v
Functional tests + security checks + approval
       |
       v
STAGING chạy đúng artifact
       |
       v
PRODUCTION nhận chính digest đã duyệt
       |
       v
Quan sát image/runtime, canary, rollback
```

Nếu production build mới, chuỗi liên kết từ staging test sang production artifact đã bị đứt.

## 3. Hiểu đúng image ID, tag và digest

### 3.1. Bốn định danh thường thấy

| Định danh | Ví dụ | Trả lời câu hỏi | Điều cần nhớ |
|---|---|---|---|
| **Source commit** | Git commit SHA | Source tại thời điểm tạo release là gì? | Không mô tả đầy đủ base image, dependency, build args |
| **Image tag** | `team/api:1.0.0` | Tên thuận tiện để tham chiếu image? | Có thể bị dịch sang artifact khác |
| **Local image ID** | `sha256:...` từ `docker image inspect .Id` | Image config/object mà Docker Engine local biết | Phù hợp so sánh trên **cùng daemon/cùng platform** |
| **Registry digest** | `registry.example.com/team/api@sha256:...` | Nội dung manifest/index được truy xuất qua registry là gì? | Content-addressed; cần chọn/kiểm chứng đúng object và registry |

Không đánh đồng local image ID với manifest digest. Image ID thường gắn với hash của **image configuration**, còn một registry digest gắn với **manifest** hoặc **multi-platform index**, vốn mô tả thêm layers/platforms.

### 3.2. Vì sao digest được ưu tiên khi promotion?

```text
Theo TAG:
  api:release-42 -> hôm nay D1, ngày mai có thể D2

Theo DIGEST:
  api@sha256:D1 -> tham chiếu tới nội dung manifest/index D1
```

Tham chiếu bằng digest giúp Docker/registry kiểm chứng nội dung trả về khớp định danh đó. Nếu artifact bị đổi bytes, digest thay đổi; không thể âm thầm thay bằng manifest khác mà vẫn giữ cùng digest theo cơ chế hash.

**Digest không bảo đảm artifact được tin cậy về mặt nghiệp vụ/bảo mật.** Một image có mã độc hoặc CVE vẫn có digest hợp lệ. Cần thêm provenance, chữ ký/chính sách xác thực, vulnerability scanning, functional tests và approval.

### 3.3. Multi-platform image: cùng release, image ID có thể khác

Một release có thể được push dưới dạng **image index** chứa manifest cho `linux/amd64` và `linux/arm64`:

```text
team/api@sha256:INDEX_DIGEST
           |
           +-- linux/amd64 -> manifest AMD64 -> image config ID A
           |
           +-- linux/arm64 -> manifest ARM64 -> image config ID B
```

Hai host khác kiến trúc có thể pull **cùng index digest** nhưng tạo container dùng **hai image config IDs khác nhau**. Điều đó có thể đúng. Trên mỗi host, cần kiểm tra platform, index/manifest digest và image thực; không áp quy tắc “mọi kiến trúc phải có cùng local `.Image`”.

Đối với lab dùng **một Docker Engine, một image local và một platform**, so sánh local image ID là bằng chứng phù hợp.

### 3.4. Có thể dùng cả tag và digest trong tài liệu release

Release manifest nên ghi **tag dễ đọc** và **digest được phê duyệt**:

```yaml
# Ví dụ tài liệu release, không phải Compose deploy runnable.
source_commit: "<commit thực>"
image_tag: "registry.example.com/team/api:release-42"
image_reference: "registry.example.com/team/api@sha256:<digest thực>"
platforms:
  - linux/amd64
  - linux/arm64
approval: "<ID kiểm thử/phê duyệt>"
```

Các placeholder này **không phải digest hợp lệ để pull**. Khi deploy, dùng **giá trị được cấp từ pipeline kiểm chứng**; không tự tính/đoán hash và không copy chuỗi `<digest thực>`.

## 4. Phân biệt build-time configuration và runtime configuration

### 4.1. Những thứ thuộc về image

Thông thường image chứa:

- Mã ứng dụng/compiled artifact của một release.
- Runtime và dependency được build có kiểm soát.
- Default command/entrypoint, thư viện, tài nguyên tĩnh.
- Cấu hình **chung không nhạy cảm** mà artifact nào cũng dùng.

Image không nên chứa password database, access token, private key, URL bí mật theo từng môi trường hoặc source workspace chỉ tồn tại trên laptop.

### 4.2. Những thứ thuộc về môi trường chạy

| Nội dung | Ví dụ | Nên được cấp như thế nào? |
|---|---|---|
| DB/cache/broker hostname | `db`, `cache`, `broker` | `environment`/config runtime |
| Port service nội bộ | `5432`, `6379`, `5672` | Runtime config |
| Feature flag/timeout | `REQUEST_TIMEOUT=3` | Runtime config với validation |
| Host port publish | `127.0.0.1:18080:8000` | Compose overlay/env theo môi trường |
| Replica/resources | `--scale`, `mem_limit` | Compose deployment config |
| Credential | DB password/token | Secret manager/Compose secrets theo policy |
| Persistent data | DB volume, uploads | Storage/backup/migration riêng |
| Image release | `api@sha256:...` | Artifact đã kiểm chứng, được duyệt |

**“Cùng image” không có nghĩa “cùng secrets/DB/port”.** Staging và production nên dùng identity và dữ liệu khác nhau theo chính sách, trong khi artifact ứng dụng giữ nguyên.

### 4.3. Hạn chế dùng ARG/ENV để nhúng giá trị riêng môi trường

```dockerfile
ARG API_ENDPOINT
ENV API_ENDPOINT=$API_ENDPOINT
```

Nếu mỗi môi trường build lại để thay `API_ENDPOINT`, image được tạo có thể khác nhau. Nếu giá trị còn là secret, nó có nguy cơ xuất hiện trong metadata/layers/build history. Với biến runtime thông thường, truyền bằng `environment` hoặc config file. Với bí mật, dùng cơ chế secret thích hợp.

Build arguments vẫn hữu ích cho đầu vào **thực sự thuộc build artifact** (target platform, feature compile-time được phê duyệt) nhưng phải coi mọi thay đổi build argument có ảnh hưởng artifact là **một build/release khác**, cần test và định danh lại.

## 5. Vai trò của `build` và `image` trong Docker Compose

### 5.1. Compose cho phát triển có thể có `build`

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: team/api:dev
```

Cấu hình này hữu ích khi developer chủ động xây dựng image từ source. Tuy nhiên, nếu triển khai staging/prod bằng file chứa `build` và ai đó gọi `docker compose up --build`, Compose có thể tạo image mới ngay ở môi trường đó.

Không coi việc có `image` song song với `build` là đã “đóng băng artifact”. `image` là tên/tag đầu ra hoặc đầu vào tùy workflow và pull policy; cần biết lệnh nào đang chạy.

### 5.2. Compose deploy nên tham chiếu image đã phát hành

```yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be an approved image reference}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV required}"
```

Đây là ví dụ cấu trúc. **Không có `build:`**, nên Compose deployment không có chỉ thị build application image từ source trong service này. `APP_IMAGE` phải được cung cấp từ một release đã được kiểm chứng.

Với môi trường quan trọng, nguồn cấp `APP_IMAGE` nên bị ràng buộc bởi policy/approval để không ai tùy tiện trỏ sang một tag khác. Việc để người dùng được tự ý sửa `APP_IMAGE` còn có thể bỏ qua toàn bộ kiểm thử trước đó.

### 5.3. Các lệnh có ý nghĩa khác nhau

| Lệnh | Có thể build? | Có thể pull image? | Dùng khi nào? |
|---|---|---|---|
| `docker compose build` | **Có**, cho services có `build` | Có thể tải base/build dependencies | Job build được kiểm soát |
| `docker compose up --build` | **Có**, build image trước khi start | Tùy config/pull policies | Local development, **không** là mặc định cho promote |
| `docker compose up --no-build` | **Không thực hiện build service images** | **Vẫn có thể pull** nếu cần theo chính sách | Deploy từ image đã có/được pull |
| `docker compose pull` | Không build ứng dụng | **Có**, pull services images | Chuẩn bị artifact từ registry |
| `docker compose up --no-build --pull never` | Không build | Không pull từ registry trong lệnh này | **Lab offline** đã có image local; không phải mặc định production |
| `docker compose up -d` | Phụ thuộc model và chính sách image/build | Phụ thuộc image/pull policy | Cần review, không mặc định nghĩ “không build” |

**Lưu ý:** `--no-build` không bảo đảm image **đã được kiểm chứng**; nó chỉ ngăn việc xây dựng image từ Compose `build` trong lệnh `up`. Nếu tham chiếu bằng tag mutable, Compose vẫn có thể pull một manifest mới hoặc sử dụng local image có cùng tag nhưng khác nội dung.

Một deployment an toàn phải có **image reference đã duyệt**, lệnh không build, bước pull được kiểm soát và kiểm chứng artifact thực tế sau deploy.

### 5.4. `pull_policy` và lựa chọn phiên bản

Compose có trường `pull_policy` để mô tả thời điểm tìm image từ registry (ví dụ `always`, `missing`, `never`; tùy phiên bản có thêm các chính sách khác). Nếu tham chiếu tag có thể thay đổi, `pull_policy: always` chỉ khiến bạn **dễ nhận phiên bản mới hơn**, không làm tag bất biến.

Với image pin theo digest, pull khi triển khai là cách lấy **đúng nội dung đã duyệt**; cần registry credentials/availability và khả năng kiểm tra chữ ký/provenance. Với lab có image chỉ tồn tại local, `--pull never` tránh truy vấn registry không cần thiết.

## 6. Thiết kế thư mục và overlays nhiều môi trường

### 6.1. Một base Compose và nhiều nguồn cấu hình

```text
release-repository/
  compose.yaml             # image ref + service topology chung
  compose.dev.yaml         # thứ chỉ dùng local development
  compose.staging.yaml     # khác biệt staging được phê duyệt
  compose.prod.yaml        # khác biệt production được phê duyệt
  env/
    dev.env                # chỉ giá trị KHÔNG nhạy cảm
    staging.env
    prod.env
```

Đây là sơ đồ **quy trình**, không phải file của lab. Những file môi trường có secret thật không nên commit vào Git; `.env.example` có thể chứa key và placeholder an toàn.

### 6.2. Thứ tự `-f` là một phần của artifact deployment

```bash
docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  --env-file env/staging.env \
  config --quiet
```

Compose gộp file theo thứ tự và áp các quy tắc merge; một override có thể thay `image`, thêm `build`, thay `ports` hoặc mounts. Vậy nên:

- Phải review **kết quả model đã resolve**, không chỉ raw files.
- Không để prod vô tình nhận `compose.dev.yaml` với bind source hoặc `build`.
- Đừng mặc định một danh sách `ports` trong override sẽ thay hoàn toàn `ports` cũ; Compose có quy tắc merge phần tử định danh riêng.
- Kiểm tra path đã chuẩn hóa: relative paths trong multi-file Compose thường được giải quyết theo base project/file theo quy tắc Compose, không mặc định theo thư mục của từng override.

### 6.3. Phải giữ chính xác cùng đầu vào ở bước audit và deploy

```text
CI config audit:
  files = [compose.yaml, compose.prod.yaml]
  env   = env/prod.env
  image = app@sha256:APPROVED
  profile = production

Deploy:
  PHẢI dùng cùng files, env, image và profile
```

Nếu review dev model nhưng deploy prod model khác, kiểm tra đã bỏ sót một phần thay đổi quan trọng. Các giá trị bí mật không cần bị in ra log để xác minh: chỉ kiểm tra tên nguồn, allowlist và binding cần thiết.

### 6.4. Cùng một image, network/port vẫn có thể khác

Ví dụ dev publish HTTP tại loopback, production qua reverse proxy và private network; hai môi trường không bắt buộc có topology giống nhau. Cần chứng minh **artifact giống** và **cấu hình khác biệt có chủ đích**, thay vì coi khác network hay healthcheck là lỗi.

## 7. Bài lab: build một image, chạy hai môi trường không rebuild

Lab cho phép quan sát trực tiếp ba điều:

1. **Cùng image**: cả hai container có image config ID trùng nhau trên một Docker Engine.
2. **Khác runtime config**: môi trường `dev` và `staging` trả tên môi trường/greeting khác nhau.
3. **Không build lại**: chỉ có một lệnh `docker build`. Hai lệnh `docker compose up` chỉ chạy image đã tồn tại, với `--no-build --pull never`.

Không có PostgreSQL, volumes dữ liệu, secrets hoặc host mounts trong runtime. Hai project dùng hai host port loopback riêng để tránh xung đột. Đây là **mô phỏng promotion offline** bằng local image ID; promotion giữa nhiều daemon thật nên dùng **registry digest** như phần 10.

### 7.1. Cấu trúc thư mục

```text
compose-image-promotion-lab/
  Dockerfile
  .dockerignore
  app.py
  compose.yaml
  env/
    dev.env
    staging.env
```

Trên Bash/WSL:

```bash
mkdir -p compose-image-promotion-lab/env
cd compose-image-promotion-lab
```

Trên PowerShell, có thể tạo thư mục bằng `New-Item -ItemType Directory -Force compose-image-promotion-lab/env` rồi `Set-Location compose-image-promotion-lab`. Các lệnh kiểm tra ID sau đây dùng cú pháp Bash; PowerShell có thể chạy từng lệnh inspect với container ID lấy thủ công.

### 7.2. File `app.py` — code được đóng gói vào image

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# Chỉ thay constant này khi tạo một release mới và kiểm thử lại image.
BUILD_MARKER = "release-1"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ready":
            payload = {"status": "ready"}
        elif self.path in ("/", "/info"):
            payload = {
                "build_marker": BUILD_MARKER,
                "environment": os.environ.get("APP_ENV", "unset"),
                "greeting": os.environ.get("GREETING", "unset"),
            }
        else:
            self.send_error(404, "Not Found")
            return

        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print("SERVER_STARTED build_marker=" + BUILD_MARKER, flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

`BUILD_MARKER` là một hằng **bên trong image**. `APP_ENV` và `GREETING` được đọc từ môi trường container **lúc chạy**, nên hai container dùng cùng code vẫn có response khác nhau.

### 7.3. File `Dockerfile` — chỉ dùng trong bước build

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65534:65534
EXPOSE 8000
CMD ["python", "/app/app.py"]
```

Image dùng Python standard library, không cần `pip install`. Với hệ thống thật, nên pin base image theo digest đã duyệt và có quy trình cập nhật; tag `python:3.12-alpine` được dùng trong lab để giảm lượng cấu hình cho người học.

### 7.4. File `.dockerignore`

```gitignore
.git/
.env
.env.*
env/
secrets/
__pycache__/
*.pyc
.venv/
```

File `env/` bị loại khỏi build context vì các giá trị runtime không cần tồn tại trong image. Trong lab chỉ có giá trị không bí mật, nhưng quy tắc giúp hình thành thói quen **không copy config/secret riêng môi trường vào image**.

### 7.5. File `compose.yaml` — chỉ tham chiếu image, không build

```yaml
services:
  web:
    image: "${APP_IMAGE:?APP_IMAGE is required}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV is required}"
      GREETING: "${GREETING:?GREETING is required}"
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT is required}:8000"
    read_only: true
    user: "65534:65534"
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready',timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    restart: "no"
```

**Quan sát chính:** Service `web` **không có `build`**. Mỗi lần chạy cần truyền `APP_IMAGE` qua nguồn nội suy Compose. Không có bind mount source code và không có volume giữ state của ứng dụng; container luôn lấy code từ image mà nó dùng.

### 7.6. File `env/dev.env`

```dotenv
APP_IMAGE=compose-promotion-lab:1.0.0
APP_ENV=dev
GREETING="Xin chào từ dev"
HOST_PORT=18081
```

### 7.7. File `env/staging.env`

```dotenv
APP_IMAGE=compose-promotion-lab:1.0.0
APP_ENV=staging
GREETING="Xin chào từ staging"
HOST_PORT=18082
```

**Điểm cố ý:** Hai file có `APP_IMAGE` **giống hệt**, còn các giá trị runtime khác nhau. `HOST_PORT` được tách để không xung đột trên một Docker host. Đây là dữ liệu demo; trong sản phẩm thật, hostnames, DB credentials và secrets môi trường phải được cấp qua cơ chế được quản trị.

### 7.8. Bước duy nhất được phép build trong lab

Tại thư mục `compose-image-promotion-lab`:

```bash
docker build -t compose-promotion-lab:1.0.0 .
docker image inspect --format '{{.Id}}' compose-promotion-lab:1.0.0
```

Lưu image ID được in ra. Ví dụ về định dạng (không phải hash thực):

```text
sha256:...
```

Lệnh `docker build` dùng Dockerfile và build context hiện tại. Hai bước `up` sau **không build image khác**. Với cùng Docker daemon và tag không bị ghi đè, kết quả chạy app từ cùng local image ID.

**Không coi tag local `:1.0.0` là đã khóa immutable.** Ai có quyền Docker vẫn có thể build lại bằng đúng tag và thay điểm trỏ. Trong production phải dùng registry digest/chính sách push và kiểm chứng artifact.

## 8. Chạy dev và staging bằng hai Compose project riêng

### 8.1. Review cấu hình dev trước

```bash
docker compose \
  -p promotion-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  config --quiet

docker compose \
  -p promotion-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  config --images
```

Kỳ vọng image được chọn là `compose-promotion-lab:1.0.0`. `config --quiet` không kiểm tra được image đã qua kiểm thử hay chưa; ta tự giữ bằng chứng từ bước build.

### 8.2. Start dev không build, không pull

```bash
docker compose \
  -p promotion-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  up -d --no-build --pull never
```

`--no-build` yêu cầu Compose không build service; `--pull never` không lấy image từ registry trong lần `up` này. **Hai tùy chọn chỉ thích hợp cho lab offline vì image đã được build sẵn**. Trong production, image pin digest cần được pull từ registry được ủy quyền.

Để xem trạng thái:

```bash
docker compose -p promotion-dev --env-file env/dev.env -f compose.yaml ps -a
curl -fsS http://127.0.0.1:18081/info
```

Kỳ vọng JSON tương đương:

```json
{"build_marker":"release-1","environment":"dev","greeting":"Xin chào từ dev"}
```

Nếu `curl` chạy quá sớm, container có thể chưa mở listener; xem `ps` và healthcheck trước khi thử lại. Trên PowerShell có thể dùng `Invoke-RestMethod -Uri http://127.0.0.1:18081/info`.

### 8.3. Start staging cùng image đã có

```bash
docker compose \
  -p promotion-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  config --quiet

docker compose \
  -p promotion-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  config --images

docker compose \
  -p promotion-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  up -d --no-build --pull never

curl -fsS http://127.0.0.1:18082/info
```

Kỳ vọng:

```json
{"build_marker":"release-1","environment":"staging","greeting":"Xin chào từ staging"}
```

Đến đây **không có thêm lệnh `docker build` nào**. Hai response khác nhau do `environment` trong Compose, không phải vì compile/package lại source.

### 8.4. So sánh image ID thực sự của hai container

Trên Bash:

```bash
local_image="$(docker image inspect --format '{{.Id}}' compose-promotion-lab:1.0.0)"

dev_container="$(docker compose -p promotion-dev --env-file env/dev.env -f compose.yaml ps -q web)"
staging_container="$(docker compose -p promotion-staging --env-file env/staging.env -f compose.yaml ps -q web)"

test -n "$dev_container" && test -n "$staging_container"

dev_image="$(docker inspect --format '{{.Image}}' "$dev_container")"
staging_image="$(docker inspect --format '{{.Image}}' "$staging_container")"

printf 'local=%s\ndev=%s\nstaging=%s\n' \
  "$local_image" "$dev_image" "$staging_image"

test "$local_image" = "$dev_image"
test "$dev_image" = "$staging_image"
echo "PASS: both Compose environments use the SAME local image ID"
```

Trong bài lab trên **cùng Docker Engine**, ba ID dự kiến khớp. Nếu không:

- Có ai đã build/tag lại `compose-promotion-lab:1.0.0`?
- Một container cũ chưa recreate?
- Hai lệnh Compose có đang trỏ tới cùng Docker context?
- Đã nội suy `APP_IMAGE` từ shell khác với `env/dev.env`?
- Có đang so sánh container/replica sai project?

**Đừng dùng phép so sánh local image ID này để kết luận hai host `amd64` và `arm64` có artifact giống ở cấp multi-platform index**; phần 3 đã giải thích sự khác biệt.

### 8.5. Dọn hai môi trường riêng biệt

```bash
docker compose -p promotion-dev --env-file env/dev.env -f compose.yaml down
docker compose -p promotion-staging --env-file env/staging.env -f compose.yaml down
```

Hai lệnh chỉ nhắm tới **hai Compose project của lab**. Image local có thể vẫn còn trong cache, nhưng không cần xóa nó. Không dùng `docker system prune -a --volumes` trên Docker daemon dùng chung. Lab không khai báo named volume chứa dữ liệu.

## 9. Diễn giải đúng kết quả lab

### 9.1. Những gì đã chứng minh

| Quan sát | Kết luận được phép |
|---|---|
| Chỉ một lệnh `docker build` | Lab không chủ động build lại trước khi start staging |
| `compose.yaml` chỉ có `image:` | Service deploy không định nghĩa bước build |
| Hai lần `up --no-build --pull never` | Hai lần start không tự build/pull image |
| Cả hai container có `.Image` bằng nhau | Cùng local image config ID trên Docker Engine đó |
| Hai `/info` có `environment` khác | Cấu hình runtime khác mà code artifact giữ nguyên |
| `build_marker` đều là `release-1` | Code được đóng gói ở lần build ban đầu đang được dùng |

### 9.2. Những gì lab **chưa** chứng minh

- Image đã được quét CVE, ký số hoặc phê duyệt.
- Registry digest hợp lệ và sẵn sàng trên nhiều máy.
- Image có hành vi giống nhau trên `amd64`, `arm64` hay OS khác.
- Runtime secrets/DB/network của production đã đúng và an toàn.
- Một tag local không bao giờ bị ghi đè.
- Database schema có thể rollback an toàn.
- Cơ chế zero-downtime hoặc HA khi rollout.

Lab cố tình nhỏ để làm rõ **tính đồng nhất của artifact**, không phải bản thiết kế production hoàn chỉnh.

### 9.3. Nếu môi trường thứ hai cần source khác thì sao?

Nếu staging cần một commit khác với dev, đó là **release ứng viên khác**. Hãy build artifact mới, gắn định danh mới, kiểm thử riêng và promote đúng artifact đã duyệt. Không sửa source trực tiếp trong container staging hoặc dùng bind mount che image để tạo một “phiên bản không truy vết được”.

## 10. Promotion thật bằng registry digest

### 10.1. Luồng build và publish

Một CI job build duy nhất nên:

1. Checkout đúng Git commit/tag đã review.
2. Chọn Dockerfile/build context, base image digest, lockfile và build args.
3. Build image bằng Docker Build/Buildx trên runner được kiểm soát.
4. Chạy unit/integration tests với **image artifact đó**, không chỉ chạy code source trên host.
5. Quét vulnerabilities, ghi SBOM/provenance và xác thực chữ ký theo chính sách.
6. Push lên registry tổ chức, thu registry digest **sau khi publish**.
7. Ghi release manifest chứa digest, commit, platform, kiểm thử và approval.

Ví dụ Bash **khung triển khai có điều kiện**, chỉ chạy nếu đã cấu hình registry/auth và thay placeholders:

```bash
# DEMO QUY TRÌNH: thay REGISTRY/REPO/VERSION bằng giá trị thật được duyệt.
IMAGE="registry.example.com/team/api:release-42"

# Một CI build job được cấp quyền push và hỗ trợ các platform yêu cầu:
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag "$IMAGE" \
  --push \
  .

# Xem index/manifest digest sau khi push; không suy digest từ tag.
docker buildx imagetools inspect "$IMAGE"
```

Đoạn này **không runnable nguyên trạng**: `registry.example.com` chỉ là hostname ví dụ, hai kiến trúc đòi builder hỗ trợ và đã đăng nhập registry. Với pipeline thật, kiểm tra **exit code của build, test, scan và push**; đừng đánh dấu approved trước khi mọi gate đạt.

### 10.2. Tại sao digest sau push là dữ kiện quan trọng?

Một release image có thể được biểu diễn dưới dạng:

```text
registry.example.com/team/api@sha256:<digest đa nền tảng thật>
```

Digest đó phải được lấy từ registry/build output đáng tin và được gắn với kết quả kiểm chứng. Một số registry/khâu copy có thể chuyển đổi manifest media type hoặc cấu trúc index; nếu copy giữa hai registry, **không tự giả định digest ở đích luôn trùng**. Cần xác minh digest/chữ ký/provenance tại **registry cuối cùng được dùng để deploy**.

### 10.3. Pull và chạy đúng digest trong Compose

Compose cho deploy:

```yaml
services:
  api:
    image: "${APP_IMAGE:?approved digest is required}"
    environment:
      APP_ENV: "${APP_ENV:?environment required}"
```

Một nguồn cấu hình release nên chứa **định danh thực**:

```dotenv
# HÌNH MINH HỌA, không sử dụng nguyên placeholder.
APP_IMAGE=registry.example.com/team/api@sha256:<digest-thật-đã-duyệt>
APP_ENV=staging
```

Sau khi có giá trị thật và đã kiểm tra quyền/registry:

```bash
docker compose --env-file env/staging.env -f compose.yaml config --quiet
docker compose --env-file env/staging.env -f compose.yaml config --images
docker compose --env-file env/staging.env -f compose.yaml pull
docker compose --env-file env/staging.env -f compose.yaml up -d --no-build
```

Các lệnh trên là **mẫu deployment**, không chạy bằng file lab vì env lab dùng image local và chỉ có service `web`; phải thay đúng tên file/model trong hệ thống thật. Trong production:

- Dùng đúng `APP_IMAGE` đã phê duyệt, **không thay bằng tag tùy ý**.
- Nếu registry yêu cầu auth, cấp qua cơ chế CI/runner được quản trị.
- Nếu image digest bị từ chối/không tồn tại, **dừng deploy**, không fallback sang `latest` hoặc build từ source.
- Kiểm tra container thực sự dùng image theo release manifest và health/smoke tests.

### 10.4. Đổi tag bằng “promote tag” có đủ không?

Không nhất thiết. Một hệ thống có thể gắn thêm tag `staging-approved` hoặc `prod` cho image đã qua kiểm thử. Nhưng nếu tag này có thể được ghi đè, nó vẫn là **tham chiếu mutable**. Policy đáng tin là **promotion theo digest đã duyệt**, còn tag chỉ là metadata thuận tiện.

Nếu dùng artifact registry promotion/copy giữa vùng/registry, phải có chính sách ngăn build lại và kiểm chứng object được chuyển, không chỉ copy tên tag.

## 11. Kiểm thử artifact đúng cách trước khi promote

### 11.1. Phải test đúng image, không chỉ test source

Một pipeline chạy `pytest` trên host nhưng chưa build image chỉ kiểm tra **một môi trường Python khác**: dependencies, OS libraries, entrypoint, UID, filesystem permissions và runtime flags có thể khác image production.

Test nên có nhiều lớp:

| Kiểm thử | Ví dụ | Có chứng minh image sẵn sàng promote? |
|---|---|---|
| Unit tests trên source | Logic functions | Hữu ích nhưng chưa đủ |
| Build image | Dockerfile hợp lệ, image tạo được | Chưa kiểm tra ứng dụng thực hoạt động |
| Container smoke test | Start image, gọi `/ready` | Xác nhận entrypoint/runtime cơ bản |
| Compose integration test | App + PostgreSQL + Redis + broker | Xác nhận service DNS/config/dependencies |
| Security scan/SBOM | Package/base image/known vulnerabilities | Kiểm soát một phần supply chain |
| Staging acceptance | Query/HTTP/messages với cấu hình staging | Bằng chứng chính trước prod, nhưng data/config khác |
| Approval/provenance verification | Digest, signer, commit, policy | Xác minh nguồn artifact và quyết định release |

**Thứ tự phụ thuộc:** Nếu scanner hoặc test chạy trên image A, nhưng tag bị push lại thành B trước khi deploy, gate đã bị vượt qua. Vì vậy kết quả test/scan/approval phải **gắn với digest**, không chỉ với tên tag.

### 11.2. Lưu exit code của test job

Trong Compose test stack, dùng:

```bash
docker compose up --abort-on-container-exit --exit-code-from tests
```

để lấy kết quả test service one-shot, nếu Compose model có service `tests` phù hợp. Đừng coi `docker compose up -d` trả 0 là bằng chứng mọi test đã pass: một container test có thể thoát lỗi sau đó. Trong CI cần thu logs/artifacts trước cleanup và bảo toàn exit code test.

### 11.3. Chứng minh image vẫn nguyên vẹn sau test

Nếu kết quả test chỉ gắn với tag, một actor có quyền registry có thể ghi đè tag giữa test và release. Pipeline nên ghi:

```text
Release ID: release-42
Commit:    <source commit SHA>
Registry:  <approved registry/repo>
Digest:    sha256:<verified content digest>
Tests:     passed against that digest
Scan:      passed/exception approved against that digest
Approver:  <authorized identity>
```

Không công bố một approval mơ hồ như “`api:latest` đã pass”; nó không buộc lần deploy sau dùng đúng artifact.

## 12. Secrets và cấu hình môi trường không được đi theo image

### 12.1. Tại sao không commit `.env` có password?

Compose `.env`/`--env-file` là cơ chế nguồn biến nội suy, **không phải secret vault**. Nếu gắn password trong `environment`, nó có thể xuất hiện trong `docker compose config`, inspect hoặc process environment. Một image bất biến không giúp bảo vệ secret nếu pipeline vẫn in secret ra log.

Với production, dùng secret manager hoặc cơ chế mount secret phù hợp, quyền tối thiểu, rotation và kiểm tra credential thực sự được cấp đúng service. Nếu sử dụng Compose local `secrets`, hiểu rằng nó thường cấp file và **không tự cung cấp mã hóa/rotation/audit tập trung**.

### 12.2. Phân tách cấu hình chung và biến nhạy cảm

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Artifact | `APP_IMAGE=repo@sha256:...` | Do pipeline/approval cấp, không cho đổi tùy tiện |
| Runtime non-secret | `APP_ENV`, timeout, service DNS | Config/`environment` có validation |
| Sensitive secrets | DB password, broker token | Secret store / runtime injection |
| Persistent state | DB/broker volumes | Storage management và backup/restore |
| Security perimeter | Host ports, network, privileges | Compose config audit + runtime inspect |

Môi trường staging không nên có secret production. Trong lab, chúng ta không cấp secret nào để tập trung vào image promotion.

### 12.3. Kiểm tra nội suy mà không lộ thông tin

`docker compose config --images` chỉ hiển thị image references và hữu ích để xác nhận đúng digest. `docker compose config --quiet` kiểm tra hợp lệ. Nếu cần đọc `config --format json`, hãy lọc các trường cần thiết trong runner bảo mật; không dump toàn bộ environment/secrets ra artifact hoặc ticket.

Khi chạy từ hai terminal khác nhau, biến `APP_IMAGE` trong shell có thể có độ ưu tiên nội suy hơn file env truyền vào, tùy cơ chế Compose và phiên bản. Nếu kết quả `config --images` không khớp release manifest, **dừng deploy** và tìm nguồn biến đang ghi đè.

## 13. Docker Compose profiles, override và nguy cơ build nhầm

### 13.1. Profile không phải ranh giới security

Một service `debug` có `build: .` hoặc mount Docker socket có thể không khởi động trong profile mặc định, nhưng người vận hành vẫn có thể bật `--profile debug` hoặc target tên service trực tiếp. Nếu deploy pipeline bật profile ngoài dự kiến, nó có thể đưa chức năng không được review vào môi trường quan trọng.

Rà soát:

```bash
docker compose --profile debug config --services
docker compose --profile debug config --images
```

Các lệnh chỉ có ý nghĩa khi Compose model có profile `debug`; **lab promotion không có profile này**. Mục tiêu là chỉ ra cách kiểm tra các service có thể được chọn trước khi triển khai một stack thật.

### 13.2. Override development không được lọt vào production

Ví dụ dev:

```yaml
services:
  api:
    build:
      context: .
    volumes:
      - ./src:/app/src
```

Đây là fragment minh họa dev live-reload, **không dùng trong deploy lab hoặc production**. Nếu override dev bị gộp vào prod:

- `build` có thể cho phép rebuild không phê duyệt.
- Bind mount source host có thể **che** nội dung code đã đóng gói trong image.
- Source code trên host production có thể khác image đã kiểm thử.
- Quyền ghi mount và data secrets có thể vi phạm policy.

Do đó policy prod nên kiểm tra **không có `build` ở services deploy**, không có source bind mount ngoài allowlist, và mọi `image` là digest đã duyệt.

### 13.3. Docker Compose `config --images` là kiểm tra cần nhưng chưa đủ

Nó giúp xem các image references trong model, nhưng không chứng minh không có `build` hoặc bind mounts nguy hiểm, không chứng minh digest đã được ký/phê duyệt và không kiểm tra daemon đã tạo container từ image gì. Kết hợp review mô hình đầy đủ (đã redact) và kiểm tra runtime.

## 14. Versioning, traceability và audit release

### 14.1. Một release manifest có những gì?

| Thuộc tính | Mục tiêu |
|---|---|
| Release ID | Nhận diện quyết định triển khai |
| Git commit | Truy vết source |
| Base image digest | Xác định nền tảng build, hạn chế drift |
| Build toolchain/args | Giải thích inputs ảnh hưởng artifact |
| Image index/manifest digest | Khóa chính của release artifact |
| Platform list | Biết hỗ trợ `amd64`/`arm64`/hệ điều hành nào |
| SBOM/scan/provenance/signature | Bằng chứng supply chain |
| Test result ID | Kết quả test gắn với artifact |
| Approval | Ai cho phép promotion? |
| Rollback digest | Bản trước được giữ và đã biết tương thích |
| Runtime config revision | Biết khác biệt dev/staging/prod nằm ở đâu |

Không cần công khai toàn bộ thông tin nội bộ của doanh nghiệp; lưu trong hệ thống release/audit có quyền truy cập phù hợp.

### 14.2. Image ID, digest và tag phải được quan sát đúng nơi

Trên một Docker Engine:

```bash
docker image inspect --format '{{.Id}}' IMAGE_REFERENCE
docker inspect --format '{{.Image}}' CONTAINER_ID
```

Hai lệnh giúp đối chiếu local image config ID. Khi cần kiểm tra **registry digest**:

```bash
docker buildx imagetools inspect REGISTRY/REPOSITORY:TAG
```

Các placeholder `IMAGE_REFERENCE`/`CONTAINER_ID`/`REGISTRY/REPOSITORY:TAG` cần được thay bằng giá trị thật. Không ghi nhận một image ID local làm “registry digest” nếu chưa xác minh đối tượng tương ứng.

### 14.3. Multi-stage Dockerfile và reproducibility

Một Dockerfile multi-stage có thể build binary ở builder stage rồi copy vào runtime image. Điều này làm artifact nhỏ hơn nhưng không tự bảo đảm reproducibility. Khi dùng build cache, tải package từ nguồn mạng hoặc tạo timestamp/build metadata, digest có thể khác giữa những build giống source. Dù pipeline chỉ build một lần, vẫn nên quản lý dependency lockfile, base digest và provenance để **tái tạo/điều tra** khi cần.

## 15. Khả năng tái triển khai sau sự cố và rollback

### 15.1. Rollback đúng là quay về digest trước đó

```text
Production đang chạy DIGEST_A
        |
        v
Promote DIGEST_B
        |
        +-- Healthy -> giữ B và theo dõi
        |
        +-- Lỗi -> xét rollback ứng dụng về DIGEST_A
                   và xác minh config/state tương thích
```

Nếu bạn chỉ ghi “rollback tag `stable`” nhưng tag đó đã bị ghi đè, thao tác rollback có thể lại pull chính image lỗi. Giữ **digest cụ thể** và artifact cũ trong registry theo retention policy.

### 15.2. Compose không tự rollback database schema

Tình huống:

1. Image B chạy migration bổ sung/sửa cột.
2. Một phần dữ liệu được ghi theo schema mới.
3. App B lỗi và bạn đổi image về A.

App A có thể **không tương thích** schema/data mới. Bởi vậy rollback cần chiến lược migration tiến/lùi, expand–migrate–contract, backup, data consistency và thử nghiệm; không phải `docker compose down -v` rồi chạy image A.

**Không xóa named volume** để “làm sạch môi trường” sau rollout production. Data persistence có vòng đời riêng với app image.

### 15.3. Thay image có thể làm container được recreate

Khi `image` reference thay đổi, `docker compose up -d --no-build` có thể recreate container để áp image mới. Điều này có thể làm gián đoạn request, thay IP container, reset connection và mất dữ liệu chỉ nằm trong writable layer. Thiết kế healthcheck, graceful shutdown, reverse proxy, database retry và persistent volumes phù hợp.

Compose local **không tự cung cấp rolling deployment zero-downtime đa host**. Với hệ thống yêu cầu HA, cân nhắc platform/orchestrator có chiến lược rollout/phân bổ traffic rõ ràng.

## 16. CI/CD promotion: cấu trúc gợi ý

### 16.1. Một pipeline không build lại ở staging/prod

```text
Stage 1 — Build
    Checkout commit
    Build image
    Push candidate
    Lấy digest
         |
         v
Stage 2 — Verify
    Unit/integration/smoke tests bằng image digest
    Scan/SBOM/signature/provenance
    Fail nếu gate lỗi
         |
         v
Stage 3 — Staging
    APP_IMAGE=repo@sha256:<APPROVED_DIGEST>
    Pull (KHÔNG BUILD)
    Compose up --no-build
    Readiness + acceptance
         |
         v
Stage 4 — Approval
    Chủ sở hữu phê duyệt chính digest
         |
         v
Stage 5 — Production
    CÙNG digest
    Secrets + runtime config prod
    Pull (KHÔNG BUILD)
    Controlled rollout, smoke test
         |
         v
Stage 6 — Observe & rollback
    Verify running image/platform
    Monitor, retain prior digest
```

**Bước test quan trọng:** Nếu CI test source trước khi build image, còn image mới chỉ được tạo sau tất cả test, phải thêm test cho **image cuối được push**. Kết quả cuối phải gắn với artifact digest thực sự deploy.

### 16.2. Hạn chế quyền giữa các stage

| Stage | Quyền thường cần | Không nên cấp mặc định |
|---|---|---|
| Build | Read source, push registry candidate | Production Docker daemon, production DB secrets |
| Verify | Pull candidate digest, test isolated services | Push/overwrite approved tags, production credentials |
| Staging | Pull approved candidate, staging secrets | Prod write access |
| Approval | Ghi nhận release decision | Quyền chỉnh sửa image tùy tiện |
| Production deploy | Pull approved digest, áp config prod | Build/push mã mới, sửa source trong production |
| Rollback | Chọn digest cũ theo policy | Xóa volume dữ liệu/registry artifact không có approval |

Tránh mount Docker socket của production vào test runner không tin cậy. Build container image có thể đòi đặc quyền hoặc builder riêng; cần thiết kế isolation và registry access theo mức tin cậy của code.

### 16.3. Pipeline gate phải giữ nguyên exit status

Không dùng `|| true` với lệnh test/scan để pipeline tiếp tục promotion. Khi integration test fail, phải chặn push sang môi trường tiếp theo (hoặc ghi rõ rằng chỉ push candidate nhưng **không approved**). Thu logs/artifacts theo chính sách và dọn Compose resources ngay cả khi test lỗi/hủy, bảo toàn test exit code.

## 17. Quan sát và sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và khắc phục |
|---|---|---|
| Dev và prod cùng `:1.0.0` nhưng code khác | Tag đã bị ghi đè, build riêng theo môi trường | So registry digest và image ID/platform; pin approved digest |
| Staging pass, prod fail ngay sau deploy | Image prod khác; config/secret/DB khác; platform khác | Đối chiếu digest trước, sau đó cấu hình và dependency |
| `up --no-build` vẫn lấy image mới | Lệnh không build nhưng pull vẫn được phép | Kiểm tra pull policy và image reference; dùng digest |
| Chạy lab `--pull never` báo image not found | Chưa build local hoặc tag/daemon khác | Kiểm tra `docker image inspect`, Docker context, APP_IMAGE |
| `config --images` khác env file | Shell var có độ ưu tiên nội suy, sai `--env-file` | Xác minh nguồn APP_IMAGE và resolved model |
| Hai container lab có image ID khác | Tag bị build lại, container cũ, khác daemon/context | Kiểm tra ID và tạo lại đúng image khi cần |
| Two-host local image ID khác nhau | Multi-platform image/config khác theo architecture | So index digest, platform manifests và image IDs đúng tầng |
| Sửa Dockerfile nhưng staging không thấy code mới | Staging dùng image đã build trước, đúng chủ đích | Build candidate **mới**, test rồi promote |
| `docker compose up -d` vô tình build | Service deploy vẫn có `build` hoặc dùng `--build` | Tách deploy Compose, policy chặn build |
| Source code trong container khác image | Bind mount dev che code image | Kiểm tra mounts, loại bind source khỏi prod |
| Service không chạy sau đổi digest | Platform unsupported, image pull/auth lỗi, entrypoint fail | Kiểm tra registry/platform, logs, healthcheck |
| Rollback app nhưng lỗi schema | Migration không tương thích | Dùng kế hoạch migration/rollback dữ liệu |
| Prod không pull được digest cũ | Registry retention đã xóa artifact | Chính sách giữ release/rollback digests |
| Image scan pass nhưng vẫn có lỗ hổng | Scanner/database chưa đầy đủ hoặc threat model khác | Cập nhật scan, SBOM, patch và kiểm soát runtime |
| CI chạy hai job trộn dữ liệu | Project name/volume/ports chia sẻ | Mỗi job có project/volume/secrets riêng |
| App image digest đúng nhưng lộ credential | Config/secrets/runtime log sai | Review secret injection, redaction, TLS, least privilege |
| Docker Desktop khác production | VM/CPU architecture/resources/network | Test trên platform/runtime đại diện |

### 17.1. Trình tự khi nghi drift giữa môi trường

```text
Dev/Staging/Prod hành vi khác?
    |
    +-- (1) Image reference/digest được cấp có giống không?
    |        |
    |        +-- Không -> DỪNG: kiểm tra nguồn artifact/approval
    |        |
    |        +-- Có -> (2) Platform manifest nào đã được chọn?
    |                      |
    |                      +-- (3) Image/ID thực trong container?
    |                      |
    |                      +-- (4) Runtime config/secrets khác?
    |                      |
    |                      +-- (5) Network/DB/data/schema khác?
    |                      |
    |                      +-- (6) Host/kernel/resources/timezone?
    |
    +-- Thu logs/metrics đã redact, không dump credential
```

### 17.2. Bộ lệnh quan sát phù hợp

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --images
docker compose ps -a
docker compose images
docker compose logs --no-color --tail=100
```

Khi dùng nhiều file/env, **phải thêm lại đúng flags** `-p`, `-f`, `--env-file`, `--profile` vào mỗi lệnh; bộ lệnh trên chỉ biểu diễn cấu trúc chung. `docker compose config` đầy đủ có thể tiết lộ secret, vì vậy ưu tiên `--images`/`--quiet` hoặc output đã được lọc.

## 18. Những ngộ nhận cần tránh

### 18.1. “Cùng Dockerfile là cùng image”

Không. Build còn phụ thuộc base image, context, dependencies, toolchain, args và platform. Phải kiểm chứng artifact đã build.

### 18.2. “Cùng tag là production chạy đúng bản staging”

Không. Tag mutable; pin digest và ghi provenance/approval mới có bằng chứng mạnh.

### 18.3. “Dùng `--no-build` thì chắc chắn sẽ không thay image”

Không. `--no-build` chỉ ngăn Compose build; image vẫn có thể được pull/đổi theo tag và pull policy. Muốn kiểm soát artifact phải dùng đúng digest đã duyệt.

### 18.4. “Dùng `--pull never` là quy trình production tốt nhất”

Không. `--pull never` chỉ hữu ích khi image đã có local, như lab offline; nếu image thiếu sẽ lỗi, còn tag local có thể bị ghi đè. Production thông thường pull digest từ registry tin cậy và kiểm chứng.

### 18.5. “Cùng digest nghĩa là mọi container có cùng image ID”

Không nhất thiết giữa nhiều kiến trúc; multi-platform index có thể chọn manifest/config khác nhau. Phải phân biệt index digest với per-platform image ID.

### 18.6. “Image bất biến thì không cần quản lý environment”

Không. Runtime config, secrets, DB schema, volumes, network và host vẫn có thể khiến app lỗi hoặc mất an toàn.

### 18.7. “Có digest thì khỏi cần quét image”

Không. Digest chứng minh định danh/nội dung, không chứng minh không có CVE hay malware. Cần scan/provenance/signature và policy.

### 18.8. “Rollback chỉ cần đổi `APP_IMAGE` về bản trước”

Chưa đủ. Dữ liệu/migration, config compatibility, persistent volumes và active traffic có thể khiến rollback không an toàn.

### 18.9. “Compose deployment có `build` cũng không sao nếu người dùng nhớ đừng build”

Không đáng tin. Cấu hình deploy nên bỏ `build` và có policy gate chặn override dev; giảm rủi ro sai thao tác.

### 18.10. “Ứng dụng chạy từ image đã kiểm chứng, nên mọi bản test đều tái tạo”

Không. Nếu test dùng shared DB cũ, cloud credentials khác hoặc phụ thuộc mutable upstream, kết quả vẫn có thể khác. Kiểm soát state và service dependencies riêng.

## 19. Checklist triển khai theo artifact đã phê duyệt

- [ ] Tôi xác định đúng source commit, Dockerfile/build context và build inputs.
- [ ] Base image/dependencies/toolchain được khóa hoặc quản lý theo chính sách; không dựa vào tag mutable một cách vô thức.
- [ ] Tôi build image **một lần trong pipeline release**, không tự build lại ở staging/prod.
- [ ] Tôi có kết quả test thực hiện với **image cuối**, không chỉ source ở máy build.
- [ ] Vulnerability scan/SBOM/provenance/chữ ký và approval gắn với **digest thực** theo policy.
- [ ] Tôi phân biệt Git commit, tag, local image ID, per-platform manifest digest và index digest.
- [ ] Release manifest ghi đúng registry/repository, digest, platforms, version, test và approver.
- [ ] Registry có chính sách push/immutability/retention phù hợp, có thể truy xuất digest rollback cũ.
- [ ] File Compose deploy dùng `image:` đã duyệt, không có `build:` ngoài chủ đích.
- [ ] Tôi không chạy `up --build` ở môi trường quan trọng chỉ để “cập nhật phiên bản”.
- [ ] Tôi hiểu `--no-build` không tự khóa image, `--pull never` chỉ dành trường hợp image đã có như lab.
- [ ] Các lệnh `config`, `pull`, `up` dùng **cùng tổ hợp `-f`/`--env-file`/`-p`/profiles**.
- [ ] Kết quả `docker compose config --images` đúng digest/allowlist trước khi deploy.
- [ ] Runtime config như host/port, feature flags, memory, network và replica được phân tách khỏi image.
- [ ] Secrets không được bake vào Dockerfile/`ARG`/`ENV`/build context và không lộ qua CI output.
- [ ] Staging/prod dùng secrets và data stores riêng đúng phân quyền.
- [ ] Source bind mounts và optional debug profiles không vô tình bật trong production.
- [ ] Tôi kiểm tra image thực trên daemon, platform và health/smoke tests sau deploy.
- [ ] Tôi không xóa named volumes để rollback; đã có kế hoạch migration/backup/restore tương thích.
- [ ] Có rollback digest trước, retention, monitoring và người phê duyệt.
- [ ] Nếu có copy giữa registry, đã kiểm chứng **digest tại đích** và provenance/signature.
- [ ] CI job chạy song song có project name, ports, volumes và dữ liệu test tách biệt.
- [ ] Mọi log/artifact có redaction/retention/ACL phù hợp, không công bố môi trường hay secret nhạy cảm.

**Câu hỏi tự kiểm tra**

1. Vì sao build cùng Dockerfile tại ba môi trường khác thời điểm có thể tạo ba image khác nhau?
2. Tag `team/api:1.0.0` và `team/api@sha256:...` khác nhau về tính ổn định tham chiếu như thế nào?
3. Tại sao local `docker image inspect .Id` không mặc nhiên bằng registry manifest digest?
4. Multi-platform index digest có thể giống nhau trên `amd64` và `arm64` dù image IDs khác không?
5. `docker compose up --no-build` có ngăn pull image mutable tag không?
6. Tại sao `--pull never` phù hợp lab offline nhưng không phải chính sách deploy production phổ quát?
7. Nếu Compose service có cả `build` và `image`, cần review điều gì ở lệnh deployment?
8. Trong lab, vì sao hai response `/info` có `environment` khác nhau nhưng image ID giống nhau?
9. Tại sao chỉ kiểm tra `config --images` mà không kiểm tra mounts/overrides là chưa đủ?
10. Thêm `compose.dev.yaml` vào production có thể phá tính bất biến artifact bằng những cách nào?
11. Nếu staging kiểm thử image D1 nhưng production tự build image D2, kết luận nào từ staging không còn hợp lệ?
12. Cần lưu những bằng chứng nào để chứng minh production dùng đúng artifact đã kiểm thử?
13. Tại sao `APP_IMAGE` phải được kiểm soát quyền thay đổi dù Docker Compose không có `build`?
14. Tại sao việc pin digest không thay thế image security scanning?
15. Vì sao rollback về digest cũ vẫn có thể thất bại sau database migration?
16. Nếu copy image từ registry A sang registry B, cần xác minh điều gì ở B?

## 20. Tài liệu tham khảo chính thức

- [Docker Compose — Using Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Compose — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Compose Specification — Build](https://docs.docker.com/reference/compose-file/build/)
- [Compose Specification — Services: image](https://docs.docker.com/reference/compose-file/services/#image)
- [Compose Specification — Services: pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Compose CLI — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Compose CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Compose CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Build — Build context](https://docs.docker.com/build/concepts/context/)
- [Docker Build — Build cache](https://docs.docker.com/build/cache/)
- [Docker Build — Multi-platform images](https://docs.docker.com/build/building/multi-platform/)
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Engine — Image digests](https://docs.docker.com/dhi/core-concepts/digests/)
- [Docker Scout — Image vulnerability analysis](https://docs.docker.com/scout/)
- [Docker Engine CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Engine CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

**Ghi nhớ:** **Build một lần, kiểm thử đúng image đó, gắn kết quả và phê duyệt với registry digest, rồi promote chính digest ấy qua các môi trường.** Compose staging/prod nên dùng `image` đã được kiểm chứng, **không build lại tùy tiện**; environment, secrets, network, volumes và resources được cấp độc lập. `--no-build` chỉ ngăn build, tag không mặc nhiên bất biến, còn local image ID không phải registry index digest. Luôn so model đã resolve và container đang chạy với release manifest, kiểm tra tính tương thích dữ liệu khi rollback và giữ bản image đã phê duyệt để có thể phục hồi.
