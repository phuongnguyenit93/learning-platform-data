# Cache cho kết quả ngoài dự kiến hoặc khiến tưởng thay đổi chưa có

Bạn vừa sửa source code, chạy `docker build` hoặc `docker compose up -d`, nhưng HTTP response vẫn là phiên bản cũ. Hoặc vừa đổi token để tải dependency, build báo thành công nhưng không thấy request tải lại. Có khi người học liên tục chạy `docker system prune -a` để “xóa cache”, trong khi nguyên nhân thật là **build sai thư mục**, **container chưa được tạo lại**, **volume che nội dung image** hay **ứng dụng tự cache dữ liệu**.

Docker có **nhiều lớp lưu trạng thái** khác nhau. Không phải lớp nào cũng là BuildKit cache, và không phải mọi thay đổi source đều phải khiến mọi lệnh trong Dockerfile chạy lại. Để xử lý an toàn, hãy xác định **giá trị cũ xuất hiện ở tầng nào** trước khi vô hiệu cache hoặc xóa bất kỳ tài nguyên nào.

Bài thuộc chương **Sự cố và chẩn đoán** của module Docker, liên hệ Dockerfile, images/layers, BuildKit/buildx, Docker Compose, volumes, container lifecycle, CI/CD và supply-chain security. Bài trình bày quy tắc vô hiệu hóa cache, các tình huống giả cũ–mới, quy trình kiểm tra dựa trên bằng chứng và một **lab hoàn chỉnh với Alpine/BusyBox**, không cần registry riêng, secret hay xóa cache hàng loạt.

> **Phạm vi:** Ví dụ dùng Docker Engine có BuildKit, Docker Compose v2 và terminal Bash/Linux/macOS/WSL. Thực hành trong thư mục mới, dùng image `cache-trace-lab:local` và project `cache-trace-lab`. **Không chạy `docker builder prune`, `docker buildx prune`, `docker system prune` hoặc `docker volume prune` trên host chia sẻ để tìm lỗi cache.** Các cờ cache-bypass là công cụ *chẩn đoán có phạm vi*, không phải chính sách build mặc định.

## 1. Đặt đúng câu hỏi: đang nhìn thấy “cũ” ở tầng nào?

Một luồng triển khai thông thường gồm nhiều bước độc lập:

```mermaid
flowchart LR
    SRC["Source code trên host<br/>đúng commit và file?"] --> CTX["Build context<br/>.dockerignore, -f, COPY"]
    CTX --> BK["BuildKit builder<br/>cache từng instruction"]
    BK --> IMG["Image kết quả<br/>ID / digest / tag"]
    IMG --> CTR["Container được tạo<br/>từ image ID nào?"]
    CTR --> FS["Filesystem thực tế<br/>bind/volume/tmpfs mounts"]
    FS --> APP["Process ứng dụng<br/>runtime config/cache"]
    APP --> CLIENT["HTTP client / proxy<br/>CDN/browser cache"]
```

Mỗi điểm có thể tạo ảo giác “Docker không nhận thay đổi”:

| Nơi giá trị trở nên cũ | Triệu chứng thường thấy | Kiểm tra đầu tiên |
| --- | --- | --- |
| **Source/working directory** | Sửa file ở thư mục A, build context ở thư mục B | `pwd`, `git rev-parse HEAD` (nếu là Git), đường dẫn `build.context` |
| **Build context / .dockerignore** | File thay đổi không xuất hiện trong image | `.dockerignore`, `COPY`, đường dẫn context cuối lệnh build |
| **Build cache** | `RUN` không thực thi lại khi dữ liệu bên ngoài thay đổi | Build log `CACHED`, Dockerfile instruction/parent layer |
| **Base image** | Chạy rebuild nhưng OS/JDK/package vẫn cũ | `FROM`, `--pull`, tag/digest base image |
| **Image output** | Build thành công nhưng CLI khác không thấy image mới | Buildx selected builder, `--load`/`--push`, image ID |
| **Container cũ** | Image mới đã có, process vẫn chạy bản cũ | `docker inspect .Image` của container, recreate |
| **Volume / bind mount** | Image đúng nhưng file ứng dụng trong container vẫn cũ | `docker inspect .Mounts`, `ls/cat` file thực tế |
| **Application/runtime cache** | File đã đổi nhưng web vẫn trả dữ liệu cũ | App logs, compiled artifacts, reload behavior, Redis/in-memory cache |
| **Client/CDN/proxy cache** | Gọi nội bộ đúng, trình duyệt vẫn cũ | Cache-Control, ETag, reverse proxy, CDN invalidation |

**Không kết luận lỗi do BuildKit chỉ từ dòng chữ “vẫn là phiên bản cũ”.** Dữ liệu nguồn có thể đã đi qua BuildKit chính xác nhưng dừng ở image khác, container khác hoặc được che bởi volume.

### 1.1. Dấu hiệu mạnh nhất: so sánh các ID theo từng tầng

- **Source revision/hash** xác định chính xác nội dung định build.
- **Build context** xác định tệp nào được gửi đến builder.
- **Image ID** xác định artifact local trên Docker daemon; **registry digest** dùng để tham chiếu artifact khi phân phối.
- **Container image ID** (`.Image` trong `docker inspect`) cho biết container được tạo từ image nào, độc lập với tag hiện đang trỏ tới image mới.
- **Mount source/destination** cho biết filesystem thực tế container đang đọc.
- **App version/health endpoint** xác định tiến trình đang phục vụ phiên bản nào.

**Cùng một tag không chứng minh cùng một image.** `myapp:dev` có thể được gán lại cho image mới trong khi container cũ vẫn gắn với image ID trước đó.

## 2. BuildKit cache hoạt động như thế nào?

BuildKit phân tích Dockerfile thành đồ thị các bước build. Với mỗi bước, nó kiểm tra có kết quả phù hợp đã được cache và còn có thể tái sử dụng hay không. Nếu cache hit, builder dùng lại kết quả thay vì chạy lệnh đó; nếu cache miss, bước sẽ thực thi và có thể làm các bước phụ thuộc phía sau phải thực thi lại.

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app
RUN apk add --no-cache curl
COPY requirements.txt /app/requirements.txt
RUN echo "resolve application requirements"
COPY src/ /app/src/
```

Đổi một file trong `src/` thường làm thay đổi kết quả của bước `COPY src/` và các bước phụ thuộc phía sau; **không nhất thiết** chạy lại `apk add` ở phía trước. Đây là cache **đúng**, giúp tăng tốc build.

### 2.1. Quy tắc cache theo từng loại instruction

| Dockerfile instruction / dependency | Builder dựa vào gì để so cache? | Lỗi chẩn đoán thường gặp |
| --- | --- | --- |
| `FROM` | Base image đã được resolve/có cache trong builder, content/reference | Tag base image vẫn cũ vì không pull/resolve lại nguồn như kỳ vọng |
| `RUN echo ...` | Instruction, build inputs, parent state và các điều kiện liên quan | Lệnh không tự chạy lại khi đồng hồ/ngày hoặc web API thay đổi |
| `RUN apt-get update` | Không tự hỏi package mirror đã thay đổi chưa | Tưởng rebuild sẽ luôn cập nhật package index |
| `COPY`, `ADD` | Checksum dựa trên metadata/nội dung file đầu vào được tham chiếu | File đã sửa nhưng bị ignore hoặc không thuộc source của instruction |
| `RUN --mount=type=bind` | File metadata/checksum của mount inputs liên quan | File mount chỉ thay `mtime` có thể vẫn cache hit |
| `RUN --mount=type=secret` | Secret ID, mount properties, instruction; **không xét nội dung secret** | Token thay đổi nhưng dependency fetch step không chạy lại |
| `RUN --mount=type=cache` | Cache directory là storage được reuse riêng, không phải output artifact | Dữ liệu cũ trong npm/Maven cache vẫn có thể được đọc |
| `ARG` | Giá trị khi được dùng trong build graph có thể ảnh hưởng cache | Đổi ARG không được instruction quan tâm nên không đổi output |

Docker Docs xác nhận **modification time (`mtime`) không được đưa vào cache checksum** cho `COPY/ADD` và `RUN` có bind mount. Vì vậy `touch file` không phải cách đáng tin cậy để invalidate cache. Thay đổi thực sự trong **nội dung/metadata được xét** mới quan trọng; không nên đoán mọi trường hợp từ mtime.

### 2.2. RUN không tự biết dữ liệu bên ngoài đã đổi

Ví dụ minh họa:

```dockerfile
FROM alpine:3.21
RUN date -u +"%Y-%m-%dT%H:%M:%SZ" > /built-at.txt
```

Build lần 1 sẽ thực thi `date`. Build lần 2, nếu Dockerfile, base và inputs phù hợp cache, **có thể tái sử dụng output ngày giờ của lần 1**. BuildKit không dùng “giờ hiện tại” làm cache key cho chính lệnh `RUN date`.

Tương tự:

```dockerfile
# Không phải cách đáng tin để cập nhật package mỗi lần build.
RUN apk update && apk add curl
```

Nếu layer được cache, lệnh không liên hệ lại với package repository. Mặt khác, nếu buộc chạy lại theo ngày, **kết quả mới cũng có thể không tái lập được** nếu repository đã đổi. Quy trình production cần kiểm soát base image, package versions, lockfiles và patch cadence, không chỉ tắt cache.

### 2.3. Lệnh trước bị cache miss sẽ ảnh hưởng các bước phụ thuộc

```mermaid
flowchart TD
    A["FROM base"] --> B["RUN install dependencies"]
    B --> C["COPY manifest / lockfile"]
    C --> D["RUN resolve dependencies"]
    D --> E["COPY source"]
    E --> F["RUN compile"]
    C -. "Manifest đổi" .-> G["C, D, E, F phải đánh giá lại"]
    E -. "Source đổi" .-> H["E, F phải đánh giá lại<br/>B và D có thể vẫn cached"]
```

Đặt các instruction ít đổi lên trước các instruction hay đổi giúp build nhanh; nhưng phải bảo đảm **mọi input có ý nghĩa** của bước đó đều được khai báo trong Dockerfile/build graph. Không được “tối ưu cache” bằng cách bỏ file cấu hình hoặc lockfile quan trọng khỏi dependency input.

## 3. Những thứ KHÔNG tự làm cache mất hiệu lực

### 3.1. Chỉ thay mtime

```bash
# Ví dụ kiểm tra ở một thư mục lab có file source.
touch message.txt
```

Chỉ `touch` thay đổi timestamp không nhất thiết khiến `COPY message.txt` cache miss. Nếu muốn chứng minh source đổi, hãy thay **nội dung** và kiểm tra image kết quả, thay vì dựa vào đồng hồ file.

### 3.2. Thay dữ liệu trên mạng hoặc trong package index

```dockerfile
# ANTI-PATTERN nếu muốn tự cập nhật mã nguồn từ branch luôn thay đổi.
RUN wget -qO /app/data.json https://example.invalid/latest-data.json
```

Khi Dockerfile/inputs không đổi, build có thể cache lại file tải từ hôm trước. Nếu dữ liệu online là một phần artifact, hãy **pin version/checksum** và cập nhật có chủ đích, hoặc dùng tham số cache-bust **không nhạy cảm**. Không dùng nhãn `latest` như một bảo đảm bất biến.

### 3.3. Đổi giá trị build secret

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG DEPENDENCY_REV=rev1
RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/repo_token; printf "%s\n" "$DEPENDENCY_REV" >/dependency-revision.txt'
```

Nội dung secret mount **không nằm trong cache checksum**: đổi credential có thể vẫn cache hit. `DEPENDENCY_REV` ở ví dụ là **revision công khai/không nhạy cảm** để kiểm soát việc rebuild. Không đưa chính token, hash bí mật hoặc credential vào `ARG`, bởi ARG có thể xuất hiện trong history/provenance.

Nếu cần xác minh credential đã đổi có tác dụng, buộc step đó thực thi và kiểm tra request đến hệ thống đích trong môi trường được phép; cache hit không chứng minh token mới hợp lệ.

### 3.4. Sửa tệp ngoài build context hoặc bị bỏ qua

Các tình huống:

- Lệnh `docker build -f docker/Dockerfile ./backend` sử dụng **`./backend` làm context**, không phải toàn bộ repository chỉ vì Dockerfile nằm trong `docker/`.
- File bị loại bởi `.dockerignore` không được gửi trong build context bình thường, nên không thể kỳ vọng `COPY . .` mang nó vào image.
- Một Dockerfile stage chỉ `COPY src/main`; sửa file bên ngoài `src/main` không buộc step đó invalidation.
- Một CI job checkout commit khác với commit developer vừa sửa; BuildKit nhận context hoàn toàn hợp lệ nhưng là revision không mong muốn.
- Dockerfile-specific ignore file có thể có quy tắc khác ignore file ở gốc context; phải kiểm tra **đúng** ignore file áp dụng cho build được chọn.

**Không dùng `--no-cache` để sửa nhầm `build.context` hoặc `.dockerignore`.** Nếu source chưa vào context thì rebuild bao nhiêu lần vẫn thiếu file.

## 4. Phân biệt ba loại cache trong BuildKit

| Cơ chế | Chứa gì? | Khi nào có thể tái sử dụng? | Vì sao cho kết quả “cũ”? |
| --- | --- | --- | --- |
| **Layer/graph cache** | Output của Dockerfile instructions | Cache key phù hợp | `RUN` không chạy lại; file build-time giữ kết quả cũ |
| **`RUN --mount=type=cache`** | Thư mục cache cho tool như npm, Maven, pip, apt, compiler | Giữa các bước/build trên cùng builder theo cache ID/target/chính sách | Tool đọc index/artifact cũ trong thư mục đã được reuse |
| **External cache** (`--cache-from/to`) | Cache records/layers được import/export qua registry/local/CI backend | Khi builder có quyền và source cache được khai báo | Một CI mới tái sử dụng output từ build trước, kể cả builder local vừa tạo |

**Secret mount không phải cache mount.** `type=secret` đưa credential tạm vào step; nội dung secret không được commit vào layer theo thiết kế. Nhưng lệnh trong `RUN` có thể tự ghi credential vào output/cache/log; đây là rủi ro supply-chain riêng, không được chữa bằng cách chỉ đổi cờ cache.

### 4.1. Cache mounts không nằm trong image output thông thường

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm \
    npm ci
```

`/root/.npm` ở ví dụ là **BuildKit cache mount**, hữu ích để tăng tốc network downloads, nhưng nội dung có thể tồn tại ở builder và được reuse. `docker build --no-cache` **không phải lời hứa xóa thư mục cache mount này**: bước `RUN` có thể chạy lại và vẫn gặp cached package data do package manager quản lý.

Nếu nghi stale dependency, kiểm tra **lockfile, registry URL, checksum, policy của package manager và đúng cache ID** trước khi xóa cache của cả builder. Cache mounts có thể bị garbage collected hoặc không còn trên một builder khác; đừng thiết kế build phụ thuộc vào việc thư mục đó luôn tồn tại.

### 4.2. External cache và builder từ xa

```bash
# Read-only: xem danh sách và builder đang chọn.
docker buildx ls
docker buildx du

# Ví dụ cú pháp CI, cần registry đã cấu hình; KHÔNG chạy nếu chưa được phép.
docker buildx build \
  --cache-from type=registry,ref=registry.example.invalid/team/app:cache \
  --cache-to type=registry,ref=registry.example.invalid/team/app:cache,mode=min \
  --tag registry.example.invalid/team/app:ci-123 \
  --push .
```

Một build trên CI có thể cache hit dù local laptop không có layer đó, vì `--cache-from` đã import từ registry. Cache scope nên gắn với **branch/trust boundary/architecture/dependencies** phù hợp. Không để untrusted PR có quyền ghi đè cache mà release builds tin tưởng; cache là **đầu vào ảnh hưởng tính toàn vẹn**, không chỉ công cụ tăng tốc.

Với Buildx driver `docker-container` hoặc remote builder, `docker buildx build -t app:dev .` **không phải lúc nào cũng nạp image về local Docker Engine**. Dùng `--load` nếu cần image chạy local, hoặc `--push` để phát hành lên registry theo đúng yêu cầu, và kiểm tra metadata/output của build.

## 5. Build log: hiểu đúng CACHED, DONE, COPY và image output

Để quan sát BuildKit chi tiết, dùng:

```bash
docker build --progress=plain -t cache-trace-lab:local .
```

BuildKit có thể ghi `CACHED` cho bước được tái sử dụng, `DONE` hoặc thông tin export khi build hoàn tất. **Một dòng `CACHED` không phải lỗi**; nó là bằng chứng bước đó được reuse theo cache key. Nếu kết quả cũ ngoài mong muốn, tìm **bước đầu tiên đáng lẽ phụ thuộc dữ liệu mới nhưng không có input đó**.

| Điều nhìn thấy | Nên suy ra gì? | Không nên suy ra gì? |
| --- | --- | --- |
| `RUN ... CACHED` | Builder không thực thi lại step, đã reuse kết quả | Image chắc chắn cũ hoặc có lỗi |
| `COPY ... CACHED` | Source/metadata theo tiêu chí cache của step khớp | Tất cả files trong repository đều được kiểm tra |
| `exporting to image` | Builder tạo/chuẩn bị output image theo exporter | Running container đã chuyển sang image mới |
| `writing image sha256:...` | Có image ID/digest được ghi theo log builder | Registry tag hoặc Compose container khác đã cập nhật |
| Build kết thúc exit code 0 | Build graph đạt yêu cầu của nó | Artifact đã chạy test, mới nhất hoặc phù hợp production |
| Không thấy log từ shell `RUN` | Step có thể cached hoặc bị tối giản log | Script không tồn tại hay không được đóng gói |

### 5.1. Khi nào cần so sánh digest/ID?

```bash
docker image inspect cache-trace-lab:local --format '{{.Id}}'
docker image inspect cache-trace-lab:local --format '{{json .RepoDigests}}'

# Nếu container thuộc project Compose cụ thể:
docker compose -p cache-trace-lab ps -q reader
docker inspect --format 'container_image_id={{.Image}}' CONTAINER_ID
```

`.Image` của container là image ID mà container đã được tạo từ đó. `RepoDigests` có thể rỗng cho image chỉ build và tag local; đừng giả định mọi image local đều có registry digest. So sánh đúng daemon/context và platform trước khi kết luận image nào đang chạy.

## 6. Bài lab A: source thay đổi nhưng một RUN vẫn trả output cũ

**Mục tiêu:** Chứng minh một build có thể **đồng thời** mang nội dung source mới và kết quả `RUN` cũ được cache — đây là hành vi đúng theo Dockerfile, không phải Docker bỏ qua toàn bộ thay đổi.

Chỉ thực hiện trên Docker context/daemon học tập. Trước khi bắt đầu, kiểm tra chưa có container/project hoặc image trùng tên `cache-trace-lab` của người khác.

### 6.1. Tạo một thư mục lab và hai file

Tạo thư mục mới không chứa file thật, rồi đặt `Dockerfile` như sau:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app

# Không có input từ source; thời gian chỉ được tính khi RUN thực thi.
RUN date -u +%Y-%m-%dT%H:%M:%SZ > /app/build-time.txt

# Bước này có input là message.txt trong build context.
COPY message.txt /app/message.txt

CMD ["sh", "-c", "printf 'source='; cat /app/message.txt; printf 'built_at='; cat /app/build-time.txt"]
```

Tạo `message.txt` ban đầu:

```text
version=one
```

**Vị trí quan trọng:** `RUN date` **đứng trước** `COPY message.txt`. Thay nội dung `message.txt` chỉ tác động `COPY` và các step phụ thuộc nó; không yêu cầu chạy lại `RUN date` phía trước.

### 6.2. Build lần 1

```bash
docker context show
docker image inspect cache-trace-lab:local --format '{{.Id}}' 2>/dev/null || true

docker build --progress=plain -t cache-trace-lab:local .
docker run --rm cache-trace-lab:local
```

Kết quả minh họa (thời gian thực tế khác):

```text
source=version=one
built_at=2026-11-30T10:00:00Z
```

Không dùng chính chuỗi thời gian minh họa để làm tiêu chí; lưu giá trị `built_at` của lần build vào ghi chú của bạn.

### 6.3. Đổi source, build lần 2

Thay `message.txt` thành:

```text
version=two
```

Sau đó:

```bash
docker build --progress=plain -t cache-trace-lab:local .
docker run --rm cache-trace-lab:local
```

Kỳ vọng:

- `source=version=two`: source mới đã được đưa vào image.
- `built_at` có thể **giống lần 1**: `RUN date` cache hit, không chạy lại.
- Build log cho thấy `COPY message.txt` được đánh giá với nội dung mới, còn `RUN date` có thể là `CACHED`.

Đây không phải lỗi `COPY`. Đó là sự khác nhau giữa **một input được theo dõi** và **giá trị động do `RUN` tạo ra**.

### 6.4. Dùng no-cache để kiểm tra giả thuyết, không dùng làm mặc định

Sau khi đợi đủ để đồng hồ UTC khác giây:

```bash
docker build --no-cache --progress=plain -t cache-trace-lab:local .
docker run --rm cache-trace-lab:local
```

Kỳ vọng `built_at` có giá trị mới vì `RUN date` đã được chạy lại. Đây là **phép thử xác minh nguồn cũ nằm ở cache của build instruction**. `--no-cache` không tự đảm bảo base image mới nhất, không xóa mọi cache mount và không cập nhật running containers nếu bạn chỉ chạy build.

**Trong hệ thống thật:** Nếu thời điểm build cần dùng để truy vết, nên đưa version/build metadata theo pipeline có provenance rõ ràng thay vì làm `RUN date` không quyết định; đừng bật no-cache cho mọi lần build chỉ để thấy timestamp đổi.

## 7. Bài lab B: image mới có rồi nhưng Compose container vẫn là bản cũ

**Mục tiêu:** Chứng minh “Dockerfile build cache” và “vòng đời Compose container” là **hai lớp khác nhau**. Một lệnh `docker compose restart` không tạo image mới; `docker compose up` không mặc định build mọi thay đổi source.

### 7.1. Tạo compose.yaml

Dùng thư mục có `Dockerfile` và `message.txt` của mục 6. Tạo `compose.yaml`:

```yaml
services:
  reader:
    build:
      context: .
    image: cache-trace-lab:local
    command: ["sh", "-c", "sleep 3600"]
```

Vì `command` override `CMD` của image, service `reader` chạy lâu để chúng ta dùng `docker compose exec` đọc file. Không dùng published ports, bind mounts hay named volumes để giảm những nguyên nhân phụ gây nhiễu.

### 7.2. Khởi tạo project và ghi nhận image ID

Nếu bạn đã làm mục 6 và `message.txt` hiện là `version=two`, trước hết:

```bash
docker compose -p cache-trace-lab config
docker compose -p cache-trace-lab ps -a

# Chỉ tiếp tục nếu project này chưa thuộc người khác.
docker compose -p cache-trace-lab up -d --build reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt

CID_BEFORE="$(docker compose -p cache-trace-lab ps -q reader)"
docker inspect --format '{{.Image}}' "$CID_BEFORE"
```

Kỳ vọng file trong container trả `version=two`. Lưu container ID và image ID để đối chiếu.

### 7.3. Đổi file nhưng không build

Đổi `message.txt` thành:

```text
version=three
```

Sau đó:

```bash
# Chỉ restart container cũ, không build image mới.
docker compose -p cache-trace-lab restart reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt

# up không có --build không có nghĩa tự build lại mọi sửa đổi source.
docker compose -p cache-trace-lab up -d reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt
```

Kỳ vọng vẫn thấy `version=two` nếu không có tác động ngoài dự kiến. **Không phải BuildKit vừa chọn cache sai**: trong bước này Compose chưa được yêu cầu build lại source.

### 7.4. Build đúng service và áp dụng image mới

```bash
docker compose -p cache-trace-lab build reader
docker compose -p cache-trace-lab up -d reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt

CID_AFTER="$(docker compose -p cache-trace-lab ps -q reader)"
docker inspect --format '{{.Image}}' "$CID_AFTER"
```

Kỳ vọng `version=three`, container mới dùng image đã build lại. Compose thông thường phát hiện image ID/config thay đổi và recreate service container khi chạy `up`.

Nếu cần kiểm tra riêng trường hợp container không được recreate vì không có thay đổi image/config, có `--force-recreate`, nhưng **đừng dùng nó để che lỗi source không vào build context**. `--force-recreate` cũng không tự làm build lại image.

### 7.5. Dọn bài lab đúng phạm vi

```bash
docker compose -p cache-trace-lab down

# Chỉ khi image đúng là image của lab và không còn container dùng:
docker image rm cache-trace-lab:local
```

Không chạy `down -v` (lab không cần volumes), `docker system prune` hoặc `docker builder prune`. Thư mục source lab nằm trên host có thể giữ lại để ôn tập. Nếu tên project/image đã tồn tại trước khi bạn làm lab, **không xóa tài nguyên của người khác**.

## 8. Compose Watch, bind mounts và "sửa code nhưng vẫn thấy cũ"

Với workflow phát triển, nhiều nhóm dùng một trong ba cơ chế:

| Cơ chế | Khi sửa source trên host | Khi nào process nhận code mới? |
| --- | --- | --- |
| `build: .` + `docker compose up --build` | Build image mới nếu input đổi theo Dockerfile/cache | Khi container được recreate từ image mới |
| Bind mount `./src:/app/src` | File trên host xuất hiện trực tiếp ở mount trong container | Khi runtime có cơ chế hot reload, hoặc app được restart/recompile |
| Compose Watch `action: sync` | Đồng bộ file phù hợp watch rules vào container | Khi app có hot reload hoặc file được đọc lại |
| Compose Watch `action: rebuild` | Build image và thay container khi file theo dõi thay đổi | Khi service mới sẵn sàng theo lifecycle |
| Compose Watch `action: sync+restart` | Đồng bộ file rồi restart container | Khi process mới đọc lại cấu hình/source đã sync |

**Bind mount không tự biên dịch Java JAR, TypeScript hoặc Go binary.** Nếu app chạy `/app/app.jar` nhưng bạn chỉ mount source `/workspace/src`, source đổi trên host có thể không ảnh hưởng bytecode đang chạy.

### 8.1. Mount có thể che đúng file đã build vào image

```yaml
services:
  web:
    build: .
    volumes:
      - ./web:/app
```

Nếu Dockerfile đã `COPY` mã nguồn và compiled assets vào `/app`, nhưng Compose **bind mount `./web` lên đúng `/app`**, nội dung image ở đường dẫn đó bị **che** bởi dữ liệu host. Build image mới thành công **không bảo đảm** file bạn nhìn thấy trong container là file mới từ image. Volume không rỗng cũng có thể che file tương tự. Docker Docs xác nhận mount lên thư mục đã có nội dung che dữ liệu sẵn trong image cho đến khi mount được bỏ/recreate thích hợp.

Để phân biệt, đọc-only:

```bash
CID="$(docker compose -p PROJECT ps -q web)"
docker inspect --format '{{json .Mounts}}' "$CID"
docker inspect --format 'image_id={{.Image}}' "$CID"
docker compose -p PROJECT exec -T web sh -c 'ls -la /app'
```

Lệnh `sh` chỉ chạy được nếu image có shell. Với distroless image, dùng `docker inspect`, debug tooling được phép hoặc app endpoint; không chỉnh production image chỉ để có shell.

### 8.2. Watch không theo dõi mọi tệp

Compose Watch yêu cầu `develop.watch` và hành vi `sync`, `rebuild`, `sync+restart` cụ thể. Nó xét `.dockerignore`, các đường ignore của watch rules và đường dẫn project. Nhiều trường hợp thay đổi không nhận vì `path`/ignore sai hoặc service chỉ có `image:` mà không `build:`.

Đừng kỳ vọng `docker compose up -d` có nghĩa tính năng Watch đã được bật. Dùng `docker compose up --watch` hoặc `docker compose watch` theo workflow. Trên nền tảng không hỗ trợ, kiểm tra phiên bản Compose.

## 9. Base image, tags và chuyện rebuild vẫn mang môi trường cũ

```dockerfile
FROM eclipse-temurin:21-jre-jammy
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Tag `21-jre-jammy` có thể thay đổi theo thời gian khi nhà phát hành cập nhật JRE và OS. Nếu build không làm mới base image theo chính sách, kết quả có thể vẫn dựa trên base đã cache.

| Mục tiêu | Lựa chọn | Ghi chú |
| --- | --- | --- |
| Rebuild steps bằng inputs hiện tại | `docker build --no-cache` | Không đồng nghĩa luôn pull base mới |
| Thử lấy base mới khi tag có thể đổi | `docker build --pull` | Không đảm bảo tự update dependencies khác trong image |
| Vừa kiểm chứng cache vừa cập nhật base theo policy | `docker build --pull --no-cache` | Có thể chậm và thay đổi nhiều dependency; không dùng cho mọi build |
| Dùng base image cố định, có kiểm soát | `FROM repo@sha256:...` | Giúp tái lập nhưng phải có quy trình cập nhật digest |
| Xác định image được chạy | `docker inspect --format '{{.Image}}' CID` | Không suy chỉ từ tag ở Compose/YAML |

Tương tự, `docker compose pull` tải image từ registry; nó không tự build source trong `build.context`. Với service dùng image prebuilt, cần chính sách `pull_policy`/`--pull` phù hợp và kiểm tra digest. Với service `build:`, muốn tạo artifact mới từ source thì dùng `docker compose build` hoặc `up --build` đúng dự án.

**Đừng dùng `--pull` và `--no-cache` như thuốc chữa mọi lỗi production**. Chúng có thể làm image khác với bản đã được kiểm thử, thay đổi package versions và kéo dài thời gian khôi phục. Quy trình phát hành nên gắn image digest với commit/build provenance và chạy deployment có thể rollback.

## 10. Multi-stage build và mục tiêu output sai

Trong multi-stage Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY src.txt .
RUN cp src.txt /work/compiled.txt

FROM alpine:3.21 AS runtime
COPY --from=build /work/compiled.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

Có thể build nhầm `--target build` và chỉ chạy/test builder stage thay vì runtime stage. Một `COPY --from=build` sai path hoặc copy artifact cũ không được build lại cũng làm image cuối thiếu code mong muốn.

Chẩn đoán:

```bash
docker buildx ls
docker buildx build --progress=plain --target runtime --load -t stage-lab:local .
docker image inspect stage-lab:local --format '{{.Id}}'
docker run --rm stage-lab:local
```

Đoạn lệnh này là **ví dụ cú pháp**, chỉ chạy nếu bạn đã tạo file `src.txt` phù hợp trong **thư mục lab riêng**. `--load` giúp image có mặt ở Docker Engine local khi selected builder không tự load. Nếu build đa nền tảng, việc dùng `--load` có giới hạn phụ thuộc image store/backend; cần kiểm tra chiến lược `--push` và platform tương ứng.

Khi thấy “thay đổi không có”, xác minh **target cuối, artifact path, builder/output driver và platform** trước khi xóa cache. BuildKit có thể cache đúng một stage nhưng bạn đang kiểm tra một image khác.

## 11. Quy trình điều tra theo bằng chứng, từ ít tác động đến nhiều tác động

Một lần chẩn đoán tốt cần **giữ lại bằng chứng ban đầu**. Nếu vừa gặp sự cố đã xóa tất cả images, containers và build cache, bạn có thể không còn biết vì sao phiên bản cũ xuất hiện, đồng thời làm mất dữ liệu hoặc phá rollback.

### 11.1. Bước 0 — Đóng băng giả thuyết và xác định đích

Ghi rõ:

- URL/port/service nào cho kết quả cũ? Truy vấn từ host hay bên trong Docker network?
- Nội dung mong muốn thuộc **source revision/commit** nào, và kết quả quan sát được là gì?
- Lần thay đổi gần nhất chạm **source**, **Dockerfile**, **Compose configuration**, **base image**, **secret**, hay **dữ liệu ở volume**?
- Có nhiều builders/contexts, nhiều Compose projects, nhiều replicas hay reverse proxy không?
- Môi trường này có dữ liệu cần bảo vệ, release rollback hoặc workload CI đang chạy không?

Không làm giả định “file được lưu ở IDE” đồng nghĩa “builder đã đọc đúng file”. Kiểm tra cả **đường dẫn trên host, commit ở CI và model Compose đã resolve**.

### 11.2. Bước 1 — Kiểm tra Docker context và Compose model

```bash
# Không thay đổi container, image hay cache.
docker context show
docker version
docker buildx ls

# Nếu dùng Compose, chạy trong đúng thư mục/bộ -f của project.
docker compose -p PROJECT config
docker compose -p PROJECT config --services
docker compose -p PROJECT ps -a
```

Trong output `docker compose config`, quan sát `name`, `build.context`, `build.dockerfile`, `build.target`, `image`, `volumes`, `develop.watch`, `profiles`, `platform` và các biến môi trường đã được resolve. **Không chia sẻ toàn bộ output nếu có secrets, địa chỉ nội bộ hoặc tên tài nguyên nhạy cảm.**

Nếu `PROJECT` khác project dùng khi deploy, một lệnh `up` hoàn toàn có thể tác động **một nhóm container khác**. Fix project/context trước, không cần đụng BuildKit cache.

### 11.3. Bước 2 — Xem build steps và image output

```bash
# Chỉ build trong môi trường được phép và đúng source context.
docker build --progress=plain -t diagnostic-image:local .

# Metadata image local sau build.
docker image inspect diagnostic-image:local --format '{{.Id}}'
docker history --no-trunc diagnostic-image:local
```

Tìm step đầu tiên bất thường:

- Nếu `COPY` đáng lẽ nhận file mới nhưng lại `CACHED`, kiểm tra context, ignore rules, source path, metadata và việc file có thực sự đổi nội dung không.
- Nếu `RUN` tải dữ liệu bên ngoài bị `CACHED`, cache key không có dependency động phù hợp; cân nhắc version input hoặc invalidate **stage đó**.
- Nếu build log thể hiện image mới nhưng runtime chưa đổi, chuyển sang **container image ID** thay vì tiếp tục tắt cache.
- Nếu build dùng remote Buildx nhưng local image ID không đổi, kiểm tra `--load`/`--push` và selected builder.

**`docker history` là công cụ xem instruction/history**, không phải cách kiểm định hoàn chỉnh mọi file/layer/cache. Nó có thể lộ metadata, build arguments hoặc câu lệnh nhạy cảm; chỉ xuất output đã được phân quyền.

### 11.4. Bước 3 — Đối chiếu image đang chạy và mounts

```bash
# PROJECT và SERVICE là ví dụ ký hiệu, không chạy nguyên mẫu.
CID="$(docker compose -p PROJECT ps -q SERVICE)"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} state={{.State.Status}}' \
  "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"

# Đối chiếu với image tag mà Compose config đã chỉ ra.
docker image inspect IMAGE_TAG --format '{{.Id}}'
```

Nếu image ID của container khác image ID của tag hiện tại, container có thể chưa recreate. Nếu chúng khớp mà file trong container vẫn cũ, xem mount và app behavior. **Không vội `down -v`**: xóa volume không phải cách hợp lệ để xử lý một cache build chưa được chẩn đoán.

### 11.5. Bước 4 — Đối chiếu filesystem với kết quả ứng dụng

Trên container lab hoặc service bạn được phép kiểm tra:

```bash
docker compose -p PROJECT logs --tail=100 SERVICE
docker compose -p PROJECT exec -T SERVICE sh -c 'pwd; ls -la /app'
```

Nếu file thật đã là phiên bản mới nhưng HTTP response vẫn cũ, chuyển sang cache/reload của application server hoặc lớp client/proxy. Nếu image distroless không có shell, dùng app version endpoint, logs và công cụ debug chuyên trách được phê duyệt; không thay đổi production filesystem để “chứng minh” build cache.

### 11.6. Cây quyết định nhanh

```mermaid
flowchart TD
    A["Vẫn thấy kết quả cũ"] --> B{"File mới có nằm<br/>trong build context?"}
    B -->|"Không"| C["Sửa context/.dockerignore/<br/>COPY và source revision"]
    B -->|"Có"| D{"Build log có step<br/>CACHED ngoài mong muốn?"}
    D -->|"Có"| E["Xác định input thiếu:<br/>RUN remote/secret/cache mount"]
    D -->|"Không"| F{"Image mới có được<br/>load/push đúng đích?"}
    E --> G["Pin revision hoặc invalidate<br/>stage cần thiết"]
    G --> F
    F -->|"Không"| H["Sửa selected builder,<br/>--load/--push/tag/digest"]
    F -->|"Có"| I{"Container image ID<br/>đã khớp image mới?"}
    I -->|"Không"| J["Compose up -d đúng project<br/>để recreate khi cần"]
    I -->|"Có"| K{"Mount che /app hoặc<br/>artifact cần đọc?"}
    K -->|"Có"| L["Sửa bind/volume/paths,<br/>không xóa dữ liệu vội"]
    K -->|"Không"| M["Chẩn đoán app/runtime cache,<br/>proxy, CDN/browser"]
```

## 12. Các cách vô hiệu cache: chọn công cụ nhỏ nhất

| Công cụ | Nó thực sự làm gì? | Khi nên dùng | Điều **không** được nó bảo đảm |
| --- | --- | --- | --- |
| Sửa `COPY` path/context đúng | Đưa source mới vào đúng build graph | File bị thiếu/sai thư mục | Không tự recreate container |
| Thay lockfile/revision pin hợp lệ | Thay build input có ý nghĩa | Dependency/source thay đổi thật | Không cập nhật runtime nếu không deploy |
| `docker build --no-cache` | Bỏ reuse cache của Dockerfile build steps trong lần build | Chứng minh RUN cache là nguyên nhân | Không tự pull base mới, xóa cache mounts hay thay running container |
| `docker buildx build --no-cache-filter STAGE` | Bỏ cache **một hoặc nhiều named stages** | Nguồn động chỉ ở một stage | Không bảo đảm mọi tool cache bên trong stage sạch |
| `docker build --pull` | Thử lấy base image mới cho tag mutable | Cập nhật base theo release policy | Không làm mọi `RUN` chạy lại |
| `docker compose build --no-cache SERVICE` | Rebuild image của service không reuse layer cache | Cần chẩn đoán build của một service | Không tự recreate running container khi chỉ build |
| `docker compose up -d --build SERVICE` | Build image trước rồi reconcile container | Source đổi và cần triển khai bản mới | Không tự sửa nguồn file sai/volume che image |
| `docker compose up -d --force-recreate SERVICE` | Tạo container mới ngay cả khi config/image chưa đổi | Container stale state hoặc cần test lifecycle | **Không tự rebuild**; writable layer container cũ bị mất |
| `docker compose pull SERVICE` | Pull image của service từ registry | Dùng image prebuilt/tag từ registry | Không build local source |
| `docker builder prune` / `buildx prune` | **Xóa build cache của builder** theo scope | Cleanup/incident được phê duyệt | Không sửa context/container/app cache; ảnh hưởng build khác |

**Phân biệt `--no-cache` và `prune`:** `--no-cache` *bỏ dùng* cache khi build hiện tại; `prune` *xóa* cache records, có thể ảnh hưởng các project/jobs khác trên builder. Không dùng phép xóa toàn cục khi chỉ cần xác nhận một step có đang bị cache.

### 12.1. No-cache-filter theo stage thay vì buộc build lại mọi thứ

Giả sử Dockerfile có:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
ARG PUBLIC_SOURCE_REV=revision1
RUN printf "%s\n" "$PUBLIC_SOURCE_REV" > /tmp/revision.txt

FROM alpine:3.21 AS runtime
COPY --from=fetch /tmp/revision.txt /app/revision.txt
CMD ["cat", "/app/revision.txt"]
```

Cú pháp chọn lọc:

```bash
docker buildx build \
  --no-cache-filter fetch \
  --load -t stage-cache-lab:local .
```

`fetch` phải là **tên stage thật** trong Dockerfile. Flag này yêu cầu bỏ cache của stage chỉ định, còn những stage khác có thể vẫn reuse kết quả khi hợp lệ. Với một fetch thực tế, nên pin **revision/checksum** để biết artifact nào được sử dụng; chỉ invalidate mà không kiểm soát đầu vào vẫn có thể cho kết quả thay đổi khó tái lập.

### 12.2. Không xóa volume hoặc container trên production để chữa build cache

Một lệnh như `docker compose down -v` sẽ dỡ containers và có thể **xóa named/anonymous volumes được Compose quản lý**, gây mất database/uploads. `docker system prune -a --volumes` dọn nhiều nhóm tài nguyên trên **toàn daemon**; nó không biết bạn đang chẩn đoán một service cụ thể.

Nếu container cần recreate, kiểm kê writable layer/logs/volumes trước. Khi image đúng nhưng volume che file, **sửa mount destination/thiết kế lưu trữ**, không coi volume chứa dữ liệu là “cache cần xóa”.

## 13. Cache không phải nguyên nhân duy nhất: bảng tình huống xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần lấy | Cách khắc phục |
| --- | --- | --- | --- |
| `RUN date` vẫn ghi ngày hôm qua | Step `RUN` được cache hợp lệ | `--progress=plain` cho `CACHED` | Dùng metadata build được pin, hoặc invalidate stage nếu cần |
| Source file sửa nhưng `COPY` không đổi | Sai context, `.dockerignore`, file không nằm trong input | `docker compose config`, path của `COPY` | Sửa đường dẫn/ignore và rebuild |
| Chỉ `touch` rồi build không chạy lại | `mtime` không phải input checksum | File contents giống, COPY cache hit | Thay nội dung đúng hoặc input version thực |
| `apt-get update` không lấy metadata mới | RUN layer reuse | Build log, image build history | Quản lý update stage/base với `--pull`/invalidation có chủ đích |
| Đổi secret nhưng không có network request | Nội dung secret không là cache key | Bước fetch báo `CACHED` | Test stage no-cache, cache-bust non-sensitive |
| `--no-cache` vẫn lấy package cũ | Package manager dùng cache mount, lockfile pin version, mirror/proxy cache | Cache mount ID, lockfile, package registry diagnostics | Điều chỉnh đúng lớp cache/lockfile, không prune bừa |
| Build đúng nhưng `docker images` vẫn là image cũ | Remote Buildx output chưa `--load` | Builder driver và build output | `--load` hoặc deploy từ registry digest |
| Image tag đã đổi nhưng app chưa đổi | Container đang chạy từ image ID cũ | So sánh container `.Image` và image inspect | `docker compose up -d` để reconcile/recreate |
| `docker compose restart` vẫn trả code cũ | Restart không build/recreate | Logs, image ID trước/sau restart | Build + `up` đúng project |
| `docker compose up` chỉ khởi động service cũ | Không yêu cầu build mới | Build log vắng, compose model | `compose build` rồi `up`, hoặc `up --build` |
| `up --force-recreate` vẫn trả code cũ | Image vẫn cũ | Image ID trước/sau, build context | Rebuild đúng image trước khi recreate |
| File image mới nhưng trong container là file cũ | Bind/volume mount che image | `docker inspect .Mounts` | Thiết kế lại mount path, giữ dữ liệu quan trọng |
| Chỉ một replica trả version cũ | Nhiều replicas/images, proxy routing cũ | Liệt kê container IDs/digests, ingress logs | Rolling deploy đồng nhất, kiểm tra traffic |
| Dev đổi code nhưng Java server cũ vẫn chạy | Chưa compile JAR, chưa restart Java process | Class/JAR mtime/content, process info | Build JAR đúng, recreate hoặc reload phù hợp |
| Compose Watch không sync | Wrong watch path, ignore rule, không bật watch | Compose config và watch logs | Sửa `develop.watch`, dùng `up --watch` |
| Source ở laptop mới nhưng daemon remote cũ | Sai Docker context/bind source host | `docker context show`, mount source | Chọn context đúng, chuyển artifact đúng daemon |
| Tag registry vẫn có cùng tên nhưng digest khác | Mutable tag, pull policy khác kỳ vọng | `RepoDigests`, registry manifest/digest | Deploy theo digest đã kiểm chứng |
| Browser vẫn thấy JS/CSS cũ | CDN/browser/proxy cache | Response headers, asset hashes, direct origin | Cache-control/versioned assets/targeted invalidation |
| Database vẫn có dữ liệu cũ sau image rebuild | Dữ liệu ở named volume/external DB | Mounts, connection strings, DB schema/version | Migration/dataset policy, không xóa volume như cache |

### 13.1. Đọc bảng từ trái sang phải

Chọn **một** hiện tượng thực tế và lấy bằng chứng trước khi thay đổi cấu hình. Nếu container có image ID mới nhưng `Mounts` cho thấy `./web:/app`, điều tra cache BuildKit thêm sẽ không giải thích vì sao runtime đang đọc nội dung host. Ngược lại, nếu image ID không đổi dù đã chạy build, cần trở lại output của builder và kiểm tra context/cache.

## 14. CI/CD: phát hiện build đúng nhưng triển khai sai artifact

CI thường có nhiều điểm mà người phát triển không nhìn thấy trực tiếp:

```mermaid
flowchart LR
    GIT["Commit đã checkout"] --> CI["CI runner: Dockerfile/context"]
    CI --> BK["Selected Buildx builder"]
    CACHE["Remote cache ref"] --> BK
    BK --> OUT{"Output exporter?"}
    OUT -->|"--load"| LOCAL["Image trong runner daemon"]
    OUT -->|"--push"| REG["Registry: tag/digest"]
    OUT -->|"Chỉ lưu cache"| NONE["Chưa có artifact ở đích deploy"]
    REG --> DEP["Deployment pulls digest"]
    LOCAL --> TEST["Container CI test"]
    DEP --> APP["Production container ID"]
```

### 14.1. Ba ID nên gắn trong log phát hành

1. **Source revision:** commit SHA/immutable source reference đã được build, không phải tên branch mơ hồ.
2. **Build artifact:** image digest hoặc image ID/platform từ build output. Nếu multi-platform, phân biệt manifest index digest và per-platform image digest.
3. **Deployment:** image ID/digest của những containers thực sự đang chạy, cùng project/cluster/environment.

Ví dụ đính revision không nhạy cảm vào image metadata:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG VCS_REF=unknown
LABEL org.opencontainers.image.revision=$VCS_REF
CMD ["true"]
```

```bash
# Chỉ chạy trong đúng Git checkout mà CI đã kiểm tra.
REV="$(git rev-parse --verify HEAD)"
docker buildx build \
  --build-arg VCS_REF="$REV" \
  --load -t revision-lab:local .

docker image inspect revision-lab:local \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Label là **metadata do build pipeline khai báo**, không phải bằng chứng mã nguồn đã được Dockerfile `COPY` đúng. Kết hợp với artifact checksum, automated tests, provenance và nguồn được tin cậy để có bằng chứng đầy đủ.

### 14.2. Coi remote cache là đầu vào của release build

Nếu CI import `--cache-from` từ nơi nhiều người có quyền ghi, kết quả build có thể phụ thuộc vào cache records từ pipeline khác. Không cho nhánh PR chưa tin cậy ghi đè cache ref của release, không truyền production secrets vào Dockerfile/scripts chưa review và cần kiểm soát provenance/checksum của dependencies.

**Cache hit không đồng nghĩa artifact đã qua test**. Test stage có thể được cache nếu inputs phù hợp; pipeline vẫn phải xác định điều kiện công nhận kết quả và chính sách re-run các bước cần thiết như security scanning hoặc integration tests có external dependencies.

### 14.3. Reproducibility khác cập nhật liên tục

Hai nhu cầu đôi khi xung đột:

- **Reproducible build:** Cùng source revision, base digest, dependency lockfile và build inputs → artifact tương đương, không phụ thuộc thời điểm/mirror.
- **Fresh dependency update:** Chủ động chấp nhận base/package mới theo phiên bản và chạy lại tests để nhận bản vá.

Không nên lấy `RUN date` hay `curl latest` không pin làm cách “bảo đảm luôn mới”. Tốt hơn là **nâng version có chủ đích, pin nguồn, ghi provenance và cho cache reuse các bước xác định**.

BuildKit cũng có tham số `SOURCE_DATE_EPOCH` phục vụ mốc thời gian tái lập; Docker Docs ghi nhận thay đổi tham số này có thể ảnh hưởng cache của `WORKDIR` và bước sau. Nếu pipeline đặt nó bằng timestamp của commit thay đổi liên tục, nhiều cache misses là hành vi dự kiến, không phải hỏng cache.

## 15. Khi nào lỗi thật nằm ở application/cache bên ngoài Docker?

Đôi khi container image và file trong container đã đúng, nhưng ứng dụng vẫn trả dữ liệu cũ:

- **Java/Spring Boot:** Chạy `app.jar` đã compile trước, hoặc classloader/HTTP response cache; việc mount `src` không thay bytecode JVM.
- **Node/Next/Vite:** Build artifacts `dist/`, `.next/`, hashed assets hoặc browser service worker chưa cập nhật; dev server có cơ chế hot reload riêng.
- **Python:** Interpreter/process chưa reload module, `__pycache__` hoặc framework worker đang phục vụ code đã import.
- **Redis/application data cache:** Dữ liệu nằm trong cache server riêng hoặc local memory của process; build image lại không invalidation dữ liệu nghiệp vụ.
- **CDN/reverse proxy/browser:** Response cache, proxy upstream chọn replica cũ, ETag/Cache-Control hoặc service worker.
- **Database schema/volume:** Migration chưa chạy hoặc ứng dụng kết nối nhầm DB URL; data volume còn sau container recreate là hành vi đúng.

Phương pháp:

1. Gọi **trực tiếp** app origin/health/version endpoint (đúng quyền và network) và so với request qua proxy/browser.
2. Đọc file/artifact hoặc version metadata thực tế trong container đang phục vụ.
3. Đối chiếu container/replica IDs, mounts, startup logs và environment.
4. Chỉ khi image/container đã được xác minh đúng mới xem xét invalidation cache của app/CDN hoặc restart theo lifecycle phù hợp.

**Cảnh báo:** `docker compose down -v` để làm “trống cache” có thể xóa database và uploads. Các cache dữ liệu ứng dụng phải có **chính sách riêng**: TTL, versioned keys, targeted purge, consistency và quyền vận hành rõ ràng.

## 16. Bảo mật và vận hành khi điều tra cache

Một build stale không chỉ gây lỗi chức năng; nó còn có thể giữ package/base image **chưa được vá**. Nhưng ép no-cache trên một pipeline chưa pin dependencies cũng có thể đột ngột lấy về bản mới không được kiểm thử.

### 16.1. Những hành động có thể gây hại

| Hành động theo phản xạ | Rủi ro | Hướng an toàn |
| --- | --- | --- |
| `docker system prune -a --volumes -f` | Dọn nhiều resources trên toàn daemon, mất writable data/anonymous volumes/cache, ảnh hưởng nhóm khác | Không dùng để chẩn đoán; inventory rồi xử lý đúng object |
| `docker builder prune -a -f` | Xóa cache chung, CI chậm/tốn egress, mất dữ liệu cache cần forensic | Dùng `--no-cache-filter` hoặc cache-bust đúng stage |
| `docker compose down -v` | Có thể xóa named volume/database | Kiểm tra source/mount, giữ dữ liệu |
| `docker image rm -f` nhiều tag | Gỡ artifact rollback hoặc image được project khác cần | Không force-remove; xác định owner và digest |
| Đưa token vào `ARG CACHEBUST` | Lộ secret qua history/cache/provenance | Chỉ dùng cache-bust non-sensitive |
| Bật verbose logs khi dùng secret | Token/headers có thể xuất hiện trong CI logs | Redaction, secrets mount, hạn chế debug scope |
| Dùng `latest` để “lúc nào cũng mới” | Mutable tag gây thiếu khả năng tái lập | Pin digest và định kỳ nâng dependency có kiểm soát |
| Tắt cache cho toàn bộ CI mãi mãi | Build chậm, tải dependencies không cần thiết, dễ bị outage repo | Giữ cache đúng chỗ, định danh inputs và GC policy |

### 16.2. Một secret đã đổi không phải tín hiệu cần xóa mọi cache

BuildKit secret mounts không tự làm cache key thay đổi theo **giá trị** secret. Nếu token mới có vai trò xác thực để tải một **revision** dependency cụ thể, hãy quản lý **dependency revision** độc lập, rồi bảo đảm fetch step thực thi khi revision thay đổi.

Nếu nghi credential đã từng lộ vào image/cache, đó là **sự cố chuỗi cung ứng**, không chỉ là lỗi stale cache. Ưu tiên revoke/rotate và kiểm toán artifacts, logs, cache exports, registry/CI permissions; prune nội bộ không thu hồi được những bản sao đã phân phối.

## 17. Quy trình chuẩn hóa cách phòng tránh stale builds

### 17.1. Khi thiết kế Dockerfile

1. Tổ chức các bước ổn định trước (base, dependencies) và source hay thay đổi sau.
2. `COPY` **manifest + lockfile** trước khi cài dependencies; sau đó `COPY` source cần compile.
3. Khai báo mọi input ảnh hưởng output: generated code, env build-time (không phải secrets), compiler flags, dependency repositories/version.
4. Pin image base/dependencies theo chính sách và ghi cách nâng cấp định kỳ.
5. Không phụ thuộc vào output động của `RUN` (clock/network “latest”) nếu không có version/TTL control.
6. Dùng `.dockerignore` để loại secrets, caches/rác khỏi context; nhưng kiểm tra file cần build không bị loại nhầm.
7. Khi dùng multi-stage, chỉ copy artifact đúng và kiểm thử runtime stage thực.

### 17.2. Khi thiết kế Compose/CI

1. Dùng project name và build context **rõ ràng**, không phụ thuộc tên thư mục mặc định trên shared CI.
2. Chỉ định image tag/digest gắn với commit hoặc release; không dùng chung một mutable tag giữa nhiều deployments mà không kiểm soát.
3. Quy định rõ bước **build → test → load/push → deploy/recreate → verify**.
4. Xuất image digest, source revision, platform và container image ID vào release audit.
5. Tách Buildx builder/cache của untrusted PR khỏi trusted release; kiểm soát cache import/export và permissions.
6. Dùng Compose Watch/bind mounts có chủ đích trong dev; production deploy image bất biến, không mount source ngẫu nhiên lên artifact path.
7. Có health/version endpoint và log startup revision; tránh log credentials/secret values.
8. Khi cần dọn, dùng BuildKit GC/retention được quản lý thay vì cron `prune -a -f` không phân biệt owner.

### 17.3. Ví dụ Dockerfile tối ưu cache mà vẫn đúng input

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

# Lockfile là input rõ ràng của dependency install.
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm \
    npm ci --ignore-scripts

# Source đổi chỉ làm invalidation từ đây trở đi.
COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/dist /app/dist
CMD ["node", "/app/dist/main.js"]
```

**Mẫu này có tiền điều kiện:** npm project thật phải tạo `/app/dist/main.js`, build không cần install scripts bị tắt, dependencies runtime phù hợp (đã được bundle hoặc copy đúng), và scripts đã qua security review. Không sao chép ví dụ vào mọi Node project; mục tiêu là nhìn thấy **lockfile là input của dependency step, source là input của compile step**.

Nếu ứng dụng không bundle runtime dependencies, final stage cần copy đúng production dependencies theo phương án có kiểm soát. Tắt install scripts có thể không phù hợp với native modules; lựa chọn phải được kiểm thử.

## 18. Checklist quyết định trước khi chạm vào cache

| Câu hỏi | Bằng chứng đủ dùng |
| --- | --- |
| Đang dùng đúng Docker daemon/context? | `docker context show`, server version/context |
| Đúng Buildx builder và output? | `docker buildx ls`, `--load`/`--push`, artifact ID |
| Source revision thực tế là gì? | Git checkout/source checksum/CI metadata |
| Dockerfile và context có đúng không? | `docker compose config`, `-f`, `.dockerignore`, COPY path |
| Lệnh nào cache hit? | `docker build --progress=plain` |
| Input thay đổi có nằm trong cache key? | `COPY/ADD`, ARG, remote data, secret ID/value, cache mount |
| Base image đã được kiểm soát? | Base tag/digest và chính sách `--pull` |
| Image mới có đúng ở đích triển khai? | Local image ID, registry digest, platform |
| Container đã recreate? | Container ID và `.Image` trước/sau deploy |
| Mount có che artifact? | `docker inspect .Mounts` |
| App có hot reload/recompile không? | App logs, process, JAR/dist artifact |
| Có proxy/CDN/Redis/cache data khác? | So sánh direct origin với các lớp phía trước |
| Thao tác sửa có phá dữ liệu? | Kiểm tra named volumes, logs, rollback images, CI cache owners |
| Đã có phép thử scope nhỏ? | `--no-cache-filter STAGE` hoặc rebuild một service |
| Đã xác minh bản mới từ ứng dụng? | Version/health endpoint, response và image/container digest |

## 19. Bài tập và câu hỏi tự đánh giá

### 19.1. Bài thực hành

1. Tạo Dockerfile và `message.txt` ở mục 6, build lần 1. Ghi lại `source`, `built_at` và image ID.
2. Đổi file thành `version=two`, build lại bằng cache. Giải thích vì sao source đã mới nhưng `built_at` có thể vẫn cũ.
3. Chạy `docker build --no-cache` trong **lab riêng** và so sánh thời gian build với lần reuse cache.
4. Dùng Compose ở mục 7: đổi source thành `version=three`, thử `restart` và `up -d` không build. Giải thích vì sao content chưa đổi.
5. Dùng `docker compose build reader` rồi `up -d reader`; so sánh container image IDs và kết quả `cat /app/message.txt`.
6. Đọc một `compose.yaml` có `build.context` và `volumes`. Chỉ ra một trường hợp mount che file đã có trong image.
7. Thiết kế Dockerfile cho Java/Maven hoặc Node/npm có `COPY` lockfile trước source. Chỉ ra step nào cần cache miss khi thay lockfile và khi thay source.
8. Trên giấy, phân biệt “token thay đổi nhưng `RUN` cached” với “BuildKit secret bị lộ”. Nêu cách kiểm tra an toàn mà không in credential.
9. Với Buildx driver `docker-container`, giải thích vì sao cần `--load` để chạy image local và khi nào dùng `--push`.
10. Phân tích một CI build dùng `--cache-from` chung giữa untrusted PR và release. Đề xuất trust boundary an toàn.
11. Lập cây quyết định cho lỗi “build thành công nhưng web vẫn trả JS cũ”, lần lượt kiểm tra image, container, mount, reverse proxy, CDN và browser cache.
12. Đánh giá một đề nghị chạy `docker system prune -a --volumes -f` để chữa stale code: nêu loại dữ liệu có thể mất và phép thử thay thế an toàn.

### 19.2. Câu hỏi suy luận

1. Vì sao chỉ đổi `mtime` của source có thể không làm `COPY` cache miss?
2. Khi `RUN date` đứng trước `COPY message.txt`, vì sao source mới không buộc `RUN date` chạy lại?
3. `RUN apt-get update` tự biết package mirror đã đổi chưa?
4. Đổi nội dung secret mount có invalidate cache của `RUN` không? Secret ID/target có khác gì?
5. Vì sao `docker build --no-cache` không tương đương `docker build --pull`?
6. Cache mount `/root/.npm` có thể được reuse dù đã `--no-cache` không? Vì sao?
7. `.dockerignore` và `build.context` có thể làm source vừa sửa không vào image như thế nào?
8. Nếu Buildx build thành công nhưng Docker Engine local không thấy tag mới, phải kiểm tra builder/output gì?
9. Khi nào `docker compose up -d` có thể recreate container, và khi nào cần `--build`?
10. Vì sao `docker compose restart` không triển khai source/JAR mới?
11. `--force-recreate` có tự build image mới không?
12. Vì sao `docker inspect .Image` hữu ích hơn việc chỉ nhìn tag image trong Compose file?
13. Một bind mount ở `/app` có thể khiến build image mới vẫn hiển thị code cũ như thế nào?
14. Image mới đúng và file trong container đúng, nhưng browser vẫn thấy old HTML: có phải lỗi BuildKit cache không?
15. Cache từ remote registry có thể ảnh hưởng CI dù builder local trống không? Tại sao?
16. Vì sao nên dùng revision/digest làm input có ý nghĩa hơn thay timestamp ngẫu nhiên để luôn invalidate cache?
17. Nếu cần refresh chỉ một fetch stage trong multi-stage build, công cụ nào phù hợp hơn full builder prune?
18. Khi nào việc xóa cache có thể che mất bằng chứng hoặc làm chậm phục hồi sự cố?

## 20. Kết luận và tài liệu tham khảo

### 20.1. Những nguyên tắc cần nhớ

| Nguyên tắc | Cách áp dụng |
| --- | --- |
| **Đừng gọi mọi dữ liệu cũ là build cache** | Phân tách source → context → builder → image → container → mount → app/client |
| **Cache hit là hành vi có điều kiện** | Xem cache key/instruction, tránh đánh giá chỉ từ `CACHED` |
| **COPY và RUN theo dõi input khác nhau** | `mtime` không đủ; RUN không tự thấy dữ liệu mạng/đồng hồ đổi |
| **Secret không là cache-bust value** | Cấp bằng secret mount, dùng revision không nhạy cảm để invalidation |
| **Build mới không phải container mới** | Reconcile/deploy sau khi xác minh image ID |
| **Mount có thể che image** | Inspect source/destination/RW trước khi nghi Dockerfile |
| **Remote Buildx cần exporter rõ ràng** | `--load` local, `--push` registry; kiểm tra platform/digest |
| **No-cache để chẩn đoán có chọn lọc** | Ưu tiên `--no-cache-filter` hoặc build một service |
| **Không dọn hàng loạt để chữa sự cố** | Tránh `prune`, `down -v` trên dữ liệu/host quan trọng |
| **Truy vết theo artifact bất biến** | Commit SHA, image digest, container image ID và app version |

**Kết luận:** Khi một thay đổi “không xuất hiện”, hãy tìm **điểm đầu tiên mà phiên bản mới không đi qua được**. Cache của Docker/BuildKit thường làm đúng theo đầu vào mà nó biết; lỗi thường là thiếu input quan trọng, kiểm tra sai builder/image/container, volume che artifact hoặc một cache ứng dụng khác. Chẩn đoán bằng **log, ID, build context và mount metadata**, sửa tại tầng bị sai rồi xác minh end-to-end; đừng xóa toàn bộ cache để thử vận may.

### 20.2. Tài liệu tham khảo chính thức

- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): `COPY/ADD`, `RUN`, `mtime`, secret contents và cách vô hiệu cache.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): thứ tự Dockerfile, context, cache mounts và build efficiency.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN --mount`, `ARG`, `COPY`, `FROM`, `--mount=type=cache`.
- [Docker Docs — Buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/): `--no-cache`, `--no-cache-filter`, `--load`, `--push`, `--cache-from/to`, `--progress`.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): local, inline, registry, gha và shared cache.
- [Docker Docs — Build garbage collection](https://docs.docker.com/build/cache/garbage-collection/): cache retention và BuildKit GC policies.
- [Docker CLI — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): build/rebuild services và `--no-cache`.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): build, recreate, `--force-recreate` và `--build`.
- [Docker CLI — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restart không tự cập nhật container configuration.
- [Docker Docs — Use Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/): sync, sync+restart, rebuild, ignore files và watch.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind mount che nội dung đã có trong image.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): volume content/lifecycle và ảnh hưởng khi mount đè.
- [Docker CLI — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): tags thay đổi theo thời gian và pin digest.
- [Docker Docs — Compose in production](https://docs.docker.com/compose/how-tos/production/): rebuild image và recreate service để triển khai code mới.
