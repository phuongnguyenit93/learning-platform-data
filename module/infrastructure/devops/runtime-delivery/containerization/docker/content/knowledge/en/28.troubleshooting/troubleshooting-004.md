# Build thất bại do ngữ cảnh, đường dẫn và quyền truy cập tệp

## 1. Vì sao Docker build thất bại dù tệp đang tồn tại trên máy?

Một nhóm lỗi rất phổ biến khi đóng gói ứng dụng bằng Dockerfile hoặc BuildKit là:

```text
failed to compute cache key: failed to calculate checksum ...
"/app/package.json": not found

COPY failed: file not found in build context or excluded by .dockerignore

failed to solve: ... no such file or directory

permission denied
```

Người mới thường kiểm tra bằng mắt: “Tôi thấy tệp này trong IDE, tại sao Docker không nhìn thấy?”. Vấn đề thường không phải Docker “quên” tệp, mà là **builder có một ranh giới đầu vào và filesystem riêng**. Một path có thể tồn tại trên laptop nhưng nằm **ngoài build context**, bị `.dockerignore` loại bỏ, sai chữ hoa–chữ thường, chưa được tạo ở đúng build stage, hoặc bị chính quyền truy cập tệp ngăn cản.

Cần phân biệt năm lớp:

1. **Máy/client khởi chạy build:** shell đang ở thư mục nào, chọn Docker context nào, build command có đúng positional context không?
2. **Build context:** tập file đầu vào mà builder được phép truy cập sau các ignore rules; có thể là thư mục local, Git context, tar hoặc named context.
3. **Dockerfile và build stages:** `COPY`/`ADD` lấy source từ context hoặc stage nào; `WORKDIR`, `RUN` và `COPY --from` dùng những path khác nhau ra sao?
4. **Quyền truy cập:** file source có đọc được không; user nào chạy `RUN`; UID/GID/mode bits, symlink, rootless/user namespace, bind/secret mounts được áp dụng thế nào?
5. **Builder/host:** Docker Engine, BuildKit, Buildx builder driver, Docker Desktop hoặc remote builder có thể dùng filesystem và môi trường khác máy đang gõ lệnh.

```mermaid
flowchart TD
    Shell["Thư mục làm việc / CLI args"] --> Context["Chọn build context\nthư mục / Git / tar"]
    Context --> Filter[".dockerignore và ignore rules"]
    Filter --> Builder["BuildKit / Docker builder\nnhận inputs có hiệu lực"]
    Dockerfile["Dockerfile\nCOPY / ADD / RUN / --from"] --> Builder
    Builder --> Stage["Filesystem từng build stage\nWORKDIR / USER / mounts"]
    Stage --> Result{"Build thành công?"}
    Result -->|Không| Diagnose["Phân loại nguồn lỗi:\ncontext / ignore / path / permission / command"]
    Result -->|Có| Artifact["Image được tạo\nxác minh artifact và test"]
```

Bài thuộc chương **Sự cố và chẩn đoán** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Chủ đề giúp ứng dụng kiến thức Docker Engine, image/layers, Dockerfile, BuildKit, Compose và kiểm soát bảo mật chuỗi cung ứng vào một quy trình có thể lặp lại: **đọc lỗi → xác định phạm vi path → kiểm tra quyền → sửa tối thiểu → xây lại và xác minh**.

### 1.1. Kết quả học tập

Hoàn thành bài này, bạn có thể:

- Giải thích chính xác **build context**, Dockerfile path, current working directory và stage filesystem.
- Xác định nguồn của `COPY` và `ADD`, sự khác nhau giữa `COPY src dest` và `COPY --from=build src dest`.
- Chẩn đoán thông báo `failed to compute cache key`, `not found`, `lstat`, `no such file or directory` và `permission denied` mà không nhầm lỗi ở những tầng khác nhau.
- Kiểm tra `.dockerignore`, Dockerfile-specific ignore file, đường dẫn tương đối, chữ hoa–thường và symlinks.
- Phân biệt lỗi nguồn trên **máy host** với lỗi chạy `RUN` dưới `USER` không có quyền trong **build stage**.
- Dùng `docker build --progress=plain`, `docker compose config`, `docker inspect` và lệnh kiểm tra filesystem để thu bằng chứng.
- Thực hiện lab tái hiện lỗi context và ignore rule, sau đó sửa đúng thay vì dùng `--no-cache` hay `--privileged` để thử may rủi.
- Thiết kế workflow build an toàn, có `.dockerignore` hạn chế secrets, dependencies được khóa, build reproducibility và kiểm tra artifact.

> **Giới hạn:** Các ví dụ được trình bày cho Docker Engine/BuildKit và Compose v2, shell POSIX trên host, Linux image. Docker Desktop, Windows/PowerShell, Git context và remote Buildx drivers có thể khác cách xử lý path/permissions. Lệnh lab chỉ dùng thư mục riêng được phép và image Alpine công khai. Không thực thi Docker build trên host khi soạn tài liệu; không sửa hoặc đọc file ngoài cặp bài được giao.

## 2. Bốn vị trí path thường bị nhầm

### 2.1. Current working directory của shell

Giả sử cấu trúc repository:

```text
store-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
└── src/
    └── main/
        └── ...
```

Đứng trong `store-api/` và chạy:

```bash
pwd
docker build -t local/store-api:dev .
```

Dấu `.` cuối câu lệnh là **build context directory**; ở ví dụ này nó tương ứng `store-api/`. Dấu chấm không phải “lấy file Dockerfile” hay “lấy đường dẫn container”; nó là một đối số có tác động tới các source mà builder có quyền đọc.

Nếu đứng ở thư mục cha:

```bash
docker build -t local/store-api:dev ./store-api
```

thì context vẫn là `store-api/`. Đừng bỏ qua đối số context khi sao chép lệnh từ tài liệu vào CI/CD vì working directory trong pipeline có thể khác máy phát triển.

### 2.2. `-f` chọn Dockerfile, không chọn context

```bash
# Đứng ở root repository:
docker build \
  -f docker/Dockerfile \
  -t local/store-api:dev \
  .
```

- `-f docker/Dockerfile` chỉ định **Dockerfile được đọc**.
- `.` là **build context root**, ở đây vẫn là repository root.
- Nếu Dockerfile nằm trong thư mục `docker/`, `COPY src/ /app/src/` vẫn lấy `src/` từ **context root**, không phải tự tìm `docker/src/`.
- Nếu thay đối số cuối thành `./docker`, context chuyển sang `docker/`; khi đó `COPY src/` có thể thất bại vì `src/` không nằm trong context mới.

Tách hai câu hỏi: **Dockerfile nào chạy?** và **Dockerfile được phép nhìn những file nào?**

### 2.3. `WORKDIR` nằm bên trong filesystem của build stage

Ví dụ:

```dockerfile
FROM alpine:3.21
WORKDIR /opt/app
COPY src/config.txt ./config.txt
RUN cat ./config.txt
```

Khi context có `src/config.txt`:

- Source `src/config.txt` của `COPY` được giải quyết từ **build context root**.
- Destination `./config.txt` được giải quyết trong container stage theo `WORKDIR /opt/app` → `/opt/app/config.txt`.
- `RUN cat ./config.txt` là lệnh shell/executable chạy **bên trong build stage**, nên đọc file vừa copy ở `/opt/app/config.txt`.

**WORKDIR không đổi chỗ Docker tìm COPY source.** Đây là gốc của nhiều lỗi “Tôi đặt WORKDIR rồi, sao COPY không thấy file?”

### 2.4. `COPY --from` lấy file trong stage/image khác

```dockerfile
FROM alpine:3.21 AS builder
WORKDIR /work
RUN mkdir -p /work/out \
    && printf 'hello\n' > /work/out/message.txt

FROM alpine:3.21
COPY --from=builder /work/out/message.txt /app/message.txt
CMD ["cat", "/app/message.txt"]
```

Ở đây `/work/out/message.txt` là path **trong filesystem của stage builder**, không phải file `/work/out/message.txt` của host. Nếu stage đầu tiên không tạo file đó, BuildKit có thể báo `not found`/`failed to calculate checksum` dù trong repository có một file cùng tên.

**Nhớ nhanh:**

| Vị trí path | Ví dụ | Cách giải quyết |
| --- | --- | --- |
| Shell filesystem | `./src` trong lệnh `docker build ... .` | Relative với working directory của client |
| Build context root | Source `src/config.txt` trong `COPY` | Relative với context root và sau ignore rules |
| Dockerfile location | `docker/Dockerfile` qua `-f` | Chọn recipe; không đổi context root |
| Stage destination | `./config.txt` sau `WORKDIR /opt/app` | Relative với WORKDIR/stage filesystem |
| `RUN` source | `cat /opt/app/config.txt` | Tệp tồn tại trong filesystem của stage tại thời điểm RUN |
| `COPY --from=build` | `/out/app.jar` | Path ở filesystem của stage/image/context được chọn bởi --from |

## 3. Build context: ranh giới được phép truy cập của builder

### 3.1. `COPY` không đọc tùy ý mọi đường dẫn trên host

Ví dụ:

```text
workspace/
├── shared-config/
│   └── app.properties
└── service/
    ├── Dockerfile
    └── src/
        └── App.java
```

Đứng ở `service/` và chạy:

```bash
docker build -f Dockerfile -t local/service:dev .
```

Dockerfile:

```dockerfile
FROM alpine:3.21
COPY ../shared-config/app.properties /app/app.properties
```

Lệnh này **không phải cách đáng tin cậy để đọc file bên ngoài context**. Docker/BuildKit xử lý đường dẫn `COPY` theo ranh giới context và quy tắc chuẩn hóa path; nó không cho phép Dockerfile tự thoát ra thư mục cha để lấy một file tùy ý. Vì thế, việc file `../shared-config/app.properties` có thật trên host không chứng minh builder có thể COPY nó.

Giải pháp đúng là thiết kế **context phù hợp** với các file cần build:

```bash
# Chạy từ thư mục workspace; cho root workspace làm context.
docker build \
  -f service/Dockerfile \
  -t local/service:dev \
  .
```

Trong Dockerfile được dùng với context root `workspace/`:

```dockerfile
COPY shared-config/app.properties /app/app.properties
COPY service/src/ /app/src/
```

**Cẩn trọng:** Mở rộng context từ `service/` lên `workspace/` cũng làm tăng phạm vi file có thể được gửi tới builder. Cần `.dockerignore` tại context root và rà soát secrets/PII trước khi build; **không mở rộng context lên cả home directory** chỉ để COPY một file.

### 3.2. Build context có thể không phải thư mục local

Những dạng build inputs có thể bao gồm:

- **Local directory context:** `docker build .`; file set chịu ảnh hưởng `.dockerignore`.
- **Git context:** BuildKit/Buildx có thể lấy source trực tiếp từ Git repository/tag/ref theo quyền phù hợp; filesystem “được nhìn thấy” theo snapshot Git, submodules và builder capabilities, **không mặc nhiên giống working tree chưa commit trên laptop**.
- **Tar context:** Nội dung tar/tar stream được dùng làm context tùy cú pháp.
- **Empty/text context:** Dockerfile được cấp qua stdin mà **không có filesystem context**; `COPY` source local có thể không dùng được.
- **Named build contexts:** `--build-context name=...` giúp BuildKit lấy file từ context bổ sung có tên, dùng qua cú pháp hỗ trợ như `COPY --from=name` hoặc build mount.

Đừng giải thích mọi lỗi `COPY` bằng “chạy Docker ở sai thư mục”; trước tiên phải nhận diện **loại context** builder đang dùng.

### 3.3. Lệnh dùng Dockerfile từ stdin: hai trường hợp khác nhau

Dạng có **context từ thư mục hiện tại**:

```bash
docker build -f - . <<'DOCKERFILE'
FROM alpine:3.21
COPY src/ /app/src/
DOCKERFILE
```

Ở đây dấu `.` vẫn là local context; Dockerfile đến từ stdin qua `-f -`. Dù Dockerfile không nằm trong thư mục, `COPY src/` có thể hoạt động nếu context chứa `src/`.

Dạng **Dockerfile qua stdin mà không truyền filesystem context**:

```bash
docker build - <<'DOCKERFILE'
FROM alpine:3.21
COPY src/ /app/src/
DOCKERFILE
```

Dạng này sử dụng input Dockerfile text/no filesystem build context; source `src/` local không được cung cấp, nên `COPY` sẽ thất bại. **Một dấu chấm trong command có thể quyết định builder có file đầu vào hay không.**

### 3.4. Đoạn log “transferring context” không chứng minh tất cả file đã có

Với BuildKit:

```bash
docker build \
  --progress=plain \
  -t local/service:dev \
  -f Dockerfile \
  .
```

Bạn có thể thấy:

```text
[internal] load build context
[internal] load .dockerignore
[internal] load build definition from Dockerfile
```

BuildKit có thể gửi file theo nhu cầu, tận dụng cache hoặc tối ưu truyền dữ liệu. **Context transfer size nhỏ không tự chứng minh file đã bị ignore**, và context transfer size lớn không chứng minh file cần `COPY` có tồn tại đúng path. Luôn đối chiếu path thật, ignore rules và instruction bị lỗi.

### 3.5. Docker Engine remote khác remote Git context và Buildx driver

Một số vị trí hay bị đánh đồng:

- Khi CLI dùng **local directory context**, Docker client/BuildKit frontend chuyển các input cần thiết từ client side theo cơ chế build. Việc builder chạy trên remote host **không có nghĩa** mọi file host remote tự thành context.
- Khi dùng **runtime bind mount**, path thường được giải quyết ở **Docker daemon host**, không tương đương build context packaging.
- Khi dùng **remote Git context**, builder lấy Git snapshot qua URL/credentials tại môi trường build và có thể không thấy uncommitted files trên client.
- Khi dùng **Buildx docker-container/remote builder**, builder có file system/cache/credential boundary riêng. Cần xác minh driver và build context mà pipeline thực sự chỉ định.

Vì thế, một bản build local thành công nhưng CI thất bại có thể do Git snapshot không có file mới, case-sensitive filesystem, quyền hoặc path/context khác chứ không phải do Docker Engine “đổi cách đọc Dockerfile”.

## 4. `.dockerignore`: file hiện diện nhưng bị loại trước `COPY`

### 4.1. `.dockerignore` được áp dụng ở đâu?

Docker tìm ignore file ở **build context root** đối với local directory context trong workflow thông thường. File này dùng để loại các path khỏi context hiệu lực gửi đến builder, nhằm giảm dữ liệu không cần thiết và tránh chuyển secrets/cache lên builder.

Ví dụ:

```text
app/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
└── node_modules/
```

```dockerignore
.git
node_modules
coverage
.env
.env.*
*.pem
*.key
```

Khi Dockerfile có:

```dockerfile
COPY package.json package-lock.json ./
COPY src/ ./src/
```

builder có thể đọc hai files package và `src/` nếu chúng thực sự nằm trong context. Thư mục `node_modules` bị loại là **có chủ đích**; dependencies nên được cài trong build stage từ lockfile.

**Lưu ý bảo mật:** `.dockerignore` làm giảm context được gửi, nhưng không thay thế secrets manager và không xóa secret đã từng được đưa vào một image layer trước đó. Nếu build cần credentials, dùng BuildKit secret mounts/SSH forwarding theo quyền được cấp thay vì `COPY .env`/`ARG TOKEN`.

### 4.2. Pattern ignore có thể vô tình loại đúng file cần COPY

Ví dụ:

```dockerignore
*.json
node_modules
```

Nhưng Dockerfile:

```dockerfile
COPY package.json package-lock.json ./
```

Cả hai file `*.json` có thể bị loại, làm `COPY` thất bại dù nằm ngay trên host.

Sửa bằng cách **thu hẹp pattern**:

```dockerignore
node_modules
coverage
.git
```

hoặc sử dụng exception có kiểm chứng:

```dockerignore
*.json
!package.json
!package-lock.json
```

Docker ignore rules có cú pháp khác `.gitignore` ở một số chi tiết và hỗ trợ negation `!`; thứ tự pattern là quan trọng. Khi nhiều rule khớp cùng path, rule khớp cuối có thể quyết định kết quả. Đừng sửa thành một pattern quá rộng để file “lọt qua” rồi vô ý chuyển secret/config vào image.

### 4.3. Dockerfile-specific ignore file

Một số Docker/BuildKit workflows hỗ trợ file ignore đặt cạnh Dockerfile có tên dạng `<Dockerfile-name>.dockerignore`, ví dụ:

```text
repository/
├── .dockerignore
├── src/
└── docker/
    ├── build.Dockerfile
    └── build.Dockerfile.dockerignore
```

Lệnh:

```bash
docker build -f docker/build.Dockerfile .
```

Dockerfile-specific ignore file có thể có **ưu tiên so với** `.dockerignore` ở context root theo cơ chế Docker hỗ trợ; phải kiểm tra cả hai thay vì chỉ xem root `.dockerignore` rồi cho rằng một file có mặt trong context. Khi debugging, xem đúng Dockerfile mà CLI/Compose chọn và ignore file có hiệu lực theo builder version.

### 4.4. `.dockerignore` không tự bảo vệ runtime bind mounts

Một Compose dev service:

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - "./src:/app/src:ro"
```

`.dockerignore` được thiết kế cho **build context**, không quyết định thư mục `./src` có được gắn vào container lúc runtime hay không. Tương tự, việc một file bị ignore bởi Git không nhất thiết loại khỏi local Docker build context, và ngược lại.

**Bốn ignore/visibility layers khác nhau:**

| Nơi | Cơ chế | Mục đích |
| --- | --- | --- |
| Git repository | `.gitignore`, tracked/untracked | Kiểm soát version control |
| Docker local build context | `.dockerignore` | Giảm context/input gửi builder |
| Build stage filesystem | `COPY`/`RUN`/mounts | Các file có trong image layer/stage |
| Runtime container filesystem | Bind/named volumes, tmpfs | File nào được process đọc sau tạo container |

Không được kết luận “Git có file” nghĩa là Docker có file, hoặc “Docker runtime container nhìn thấy file” nghĩa là `COPY` có thể đưa file đó vào image.

## 5. Cách đọc lỗi: phân biệt context, path và quyền

### 5.1. Những nhóm lỗi thường gặp

| Mảnh thông báo | Nguồn lỗi thường gặp | Câu hỏi đầu tiên |
| --- | --- | --- |
| `failed to calculate checksum ... not found` | BuildKit không tìm được source trong context/stage được chọn | Context root nào? Có bị ignore? Stage nào? |
| `failed to compute cache key` | BuildKit không có input cần để tính cache key, thường do file thiếu/ignore/path | Instruction COPY/RUN mount nào đang đọc nguồn nào? |
| `COPY failed: file not found in build context or excluded by .dockerignore` | Source `COPY` không được gửi | File có tồn tại **trong context hiệu lực** không? |
| `lstat ... no such file or directory` | Path không tồn tại ở nơi đang truy cập | Đây là host path, stage path hay mount path? |
| `COPY --from=build ... not found` | Artifact không xuất hiện ở build stage được tham chiếu | Build stage tạo output ở đâu, target gì? |
| `/bin/sh: ...: not found` trong `RUN` | Command/binary không có hoặc working directory sai | Có thật executable bên trong stage? |
| `Permission denied` trong `RUN` | User của build stage không thể đọc/ghi/thực thi | `USER` hiện tại, UID/GID, mode bits, dir traversal? |
| `failed to read ... permission denied` khi gửi context | Client/builder không thể đọc input file hoặc thư mục | Host filesystem ACL/permissions, file sharing, builder mode? |
| `operation not permitted` | Capability, LSM, seccomp, mount/FS policy hoặc userns giới hạn | Quyền nào thật sự được yêu cầu và ở tầng nào? |
| `no space left on device` | Builder/daemon filesystem hoặc inodes/quota hết | Docker Root Dir/builder disk nào đầy? |
| `invalid reference format` | Sai cú pháp image reference | Lỗi có xảy ra trước bước COPY không? |

Thông báo cụ thể thay đổi giữa Docker Engine, BuildKit, frontend và platform. **Không suy nguyên nhân duy nhất từ một chuỗi lỗi**: cần xác định **instruction đang FAIL** và filesystem/actor tương ứng.

### 5.2. Quy trình đọc BuildKit log theo bước

```bash
docker build \
  --progress=plain \
  --pull=false \
  -t local/service:debug \
  -f Dockerfile \
  .
```

`--pull=false` trong ví dụ chỉ biểu thị không chủ động ép kiểm tra base image mới ở lệnh này, **không đảm bảo builder không cần mạng** khi image/dependencies chưa sẵn hoặc Dockerfile tải thứ khác. Trong security-sensitive environments, base image digest và registry policy phải được quản trị.

Nhìn thứ tự:

1. `load build definition from Dockerfile` có thất bại vì path Dockerfile?
2. `load .dockerignore` có đang dùng rules nào?
3. `load build context` có thành công?
4. Step `COPY` hoặc `RUN --mount` nào đang báo `not found`?
5. Nếu `RUN` fail, lệnh bên trong stage đang chạy với `USER` nào?
6. Nếu lỗi ở remote source/registry/SSH, có phải vấn đề credentials/transport chứ không phải file local?
7. Có output logs bị trộn từ nhiều stages chạy song song không? `--progress=plain` giúp đọc nhưng vẫn cần nhận diện đúng step.

Không bật `--no-cache` như bước đầu tiên cho tất cả lỗi. Cache không thể làm một file bị `.dockerignore` loại bỏ tự xuất hiện trở lại trong context.

### 5.3. Ba chữ “not found” có ba nơi khác nhau

**Case A — source thiếu khỏi context:**

```dockerfile
COPY settings.yaml /app/settings.yaml
```

Nếu `settings.yaml` không nằm trong context hoặc bị ignore, builder thất bại trước khi có artifact đích.

**Case B — file thiếu trong stage:**

```dockerfile
FROM alpine:3.21
WORKDIR /work
RUN cat settings.yaml
```

Dù context có `settings.yaml`, file đó **chưa được COPY** vào `/work`, nên `RUN cat` thất bại.

**Case C — artifact không có ở stage trước:**

```dockerfile
FROM alpine:3.21 AS build
RUN mkdir -p /out && printf 'ok\n' > /out/server.bin

FROM alpine:3.21
COPY --from=build /out/app.bin /app/app.bin
```

Stage trước tạo `server.bin`, không tạo `app.bin`; sửa đúng output path hoặc lệnh tạo artifact, **không sửa .dockerignore** nếu source đang lấy từ stage chứ không lấy từ context.

### 5.4. Bảo mật: log lỗi có thể chứa path/metadata nhạy cảm

Build logs có thể hiện tên private registry, source path, dependency URLs và đôi khi vô tình in biến môi trường hoặc token từ scripts. Khi chia sẻ lỗi:

- Chỉ lấy bước lỗi và đoạn log cần thiết, che token/credential.
- Ghi Dockerfile instruction, context path, builder driver và phiên bản.
- Không paste full `docker build --build-arg SECRET=...` nếu từng dùng secret sai cách.
- Nếu có dấu hiệu secret bị COPY/bake vào image, ưu tiên incident response/rotation theo policy, không chỉ thêm một dòng .dockerignore rồi coi là đã hết rủi ro.

Một build thành công **không** tự chứng minh image không mang secrets hoặc path độc hại. Cần review build context, Dockerfile và artifact provenance.

## 6. Đường dẫn thực tế: chữ hoa–thường, ký tự đặc biệt và symbolic links

### 6.1. Linux phân biệt chữ hoa–thường

Một repository có:

```text
project/
├── Dockerfile
└── Config/
    └── settings.yaml
```

Nhưng Dockerfile ghi:

```dockerfile
FROM alpine:3.21
COPY config/settings.yaml /app/settings.yaml
```

Trên Linux container/builder dùng filesystem phân biệt chữ hoa–thường, `Config` khác `config`. Một số máy phát triển Windows/macOS có filesystem không phân biệt chữ hoa–thường mặc định, dễ khiến lỗi chỉ xuất hiện trong CI Linux.

Cách khắc phục đáng tin cậy:

- Kiểm tra tên **chính xác** theo Git repository/CI checkout, không chỉ nhìn tab tên IDE.
- Thống nhất quy ước tên thư mục/file lowercase khi dự án cho phép.
- Sửa `COPY` hoặc tên file sao cho khớp tuyệt đối, gồm cả extension và ký tự Unicode.
- Khi đổi tên chỉ khác chữ hoa trên filesystem không phân biệt case, dùng thao tác Git rename có kiểm soát (có thể qua tên trung gian), rồi xác minh commit chứa tên đúng. Đừng chỉ gõ lại tên trong Dockerfile nếu repository history vẫn lưu case cũ.

### 6.2. Dấu cách và ký tự đặc biệt trong paths

Trong Dockerfile có nhiều dạng `COPY`. Dạng JSON array giúp biểu diễn paths chứa khoảng trắng rõ hơn:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY ["my files/message.txt", "/app/message.txt"]
```

Source `my files/message.txt` vẫn tương đối với **context root**. Dạng JSON không mở rộng phạm vi context hoặc cấp thêm quyền; nó chỉ tránh một số nhập nhằng khi parser tách các tokens có dấu cách.

Hãy cẩn thận với Unicode normalization, dấu slash kiểu Windows và tên có dấu cách khi chuyển script giữa PowerShell, Bash, CI runner. Các path sau `WORKDIR` dùng convention của filesystem image; trên Linux container thường dùng `/`. Không nhét một host path absolute kiểu `C:\Users\...` vào `COPY` với kỳ vọng builder sẽ đọc file ngoài context.

### 6.3. Symbolic link không phải đường tắt qua build context

Ví dụ:

```text
project/
├── Dockerfile
└── external -> ../outside-secrets
```

Một symlink trong context có thể trỏ tới nội dung bên ngoài context. Đừng dựa vào symlink đó để lách giới hạn BuildKit hoặc copy secrets từ parent directory. Việc builder xử lý symlink, follow hay bảo vệ traversal phụ thuộc instruction, context type và implementation, nhưng **ranh giới context không được thiết kế để tùy ý vượt ra host filesystem**.

Giải pháp đúng:

1. Nếu file thực sự phải là build input, đưa nó vào **một context được quản trị** hoặc dùng named context.
2. Nếu file là secret dùng tạm trong `RUN`, dùng BuildKit `--mount=type=secret` hoặc SSH mount theo policy, không `COPY` nó vào image.
3. Nếu file được sinh ở build stage trước, dùng `COPY --from` với đường dẫn stage rõ ràng.
4. Nếu app cần file lúc runtime, dùng config/secret mount có quyền tối thiểu, không nhầm với build artifact.

### 6.4. Script shell có executable bit và line endings

Một lỗi khác không phải thiếu context:

```dockerfile
FROM alpine:3.21
COPY scripts/start.sh /usr/local/bin/start.sh
RUN /usr/local/bin/start.sh
```

Nếu `start.sh` được COPY thành file không có executable bit, `RUN` có thể báo `Permission denied`. Nếu script có shebang `#!/bin/sh` nhưng line endings CRLF, Linux có thể cố tìm interpreter kèm ký tự CR (`/bin/sh^M`), dẫn tới thông báo “not found” dù file script có mặt. Nếu script gọi `bash` trong image chỉ có `/bin/sh`, cũng có thể “not found” vì interpreter không tồn tại.

Cách xử lý từng nguyên nhân:

```dockerfile
FROM alpine:3.21
COPY --chmod=0755 scripts/start.sh /usr/local/bin/start.sh
RUN /usr/local/bin/start.sh
```

`COPY --chmod` được hỗ trợ cho Linux containers trong Dockerfile/BuildKit frontends tương ứng; có thể dùng `RUN chmod 0755 ...` khi file đã được COPY và user có quyền. Dùng `0755` chỉ khi file **được thiết kế để thực thi**; secrets không nên có quyền executable. Với CRLF, cấu hình repository/editor dùng LF cho shell scripts và kiểm tra shebang/binary có trong image.

**Đừng chữa script lỗi bằng `chmod -R 777 /app`:** điều đó mở quá rộng quyền đọc/ghi và không xử lý được CRLF, interpreter thiếu hoặc context sai.

### 6.5. Dockerfile path có thể đúng nhưng build context vẫn sai

Ví dụ:

```text
repo/
├── src/
│   └── Main.java
└── build/
    └── Dockerfile
```

Từ root repo:

```bash
# Context = repo, Dockerfile = repo/build/Dockerfile
docker build -f build/Dockerfile -t local/demo:ok .

# Context = repo/build, không chứa src/ ở repo root
docker build -f build/Dockerfile -t local/demo:bad ./build
```

Trong ví dụ thứ hai, `COPY src/ ...` thất bại nếu source chỉ ở `repo/src`. Cả hai câu lệnh có thể đọc **cùng một Dockerfile**; chỉ positional context khác. Điều này giải thích vì sao Dockerfile có vẻ y hệt nhưng build result khác giữa local và CI.

## 7. Quyền truy cập: lỗi ở host input hay bên trong build stage?

### 7.1. Phải xác định ai đang thực hiện thao tác

Một dòng `Permission denied` có thể do:

- **Client/build context reader** không có quyền đọc file/directory đầu vào ở host.
- **Builder** bị giới hạn sandbox, rootless/user namespaces, shared folder permission hoặc source mount.
- **Process trong `RUN`** chạy dưới `USER` không có quyền đọc/ghi/exe trên filesystem stage.
- **BuildKit secret/SSH mount** được cấp với UID/GID/mode không phù hợp.
- **Destination stage filesystem** có owner/mode hoặc read-only mount constraints.
- **LSM/capability/seccomp policy** chặn một thao tác trong sandbox.
- **Remote Git/registry** trả unauthorized/permission error; đây không phải Linux chmod trên source local.

Chẩn đoán phải chỉ ra **đúng actor và path**. Việc `chmod` trên host không chữa được lỗi `RUN` do user trong build stage không thể ghi `/usr/local/lib`; ngược lại, `RUN chmod` trong Dockerfile không khiến một file bị từ chối ngay khi gửi context trở nên đọc được.

### 7.2. Kiểm tra quyền đọc source trên host (chỉ metadata)

Ở POSIX shell **trong thư mục context đúng**:

```bash
pwd
ls -ld .
ls -ld src
ls -l src/config.yaml

# Chỉ là phép kiểm tra quyền của chính user hiện tại:
test -r src/config.yaml && echo readable || echo not-readable
```

- Directory cần quyền traverse/search ở các thành phần path, không chỉ file mode read.
- `test -r` phản ánh user **đang chạy lệnh**, có thể khác user/daemon/builder agent trên CI.
- File ACL, SELinux/AppArmor, Docker Desktop file sharing hoặc network filesystem có thể chặn dù mode bits nhìn đúng.
- Nếu không có `src/config.yaml`, lỗi là path/context; đừng nhảy ngay sang chmod.

Nếu CI checkout chạy dưới user khác máy dev, cần lấy metadata trong **đúng CI workspace/runner**, không suy từ máy cá nhân. Không in nội dung secrets để “chứng minh có file”.

### 7.3. `USER` trong Dockerfile ảnh hưởng `RUN`, không giống `COPY`

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app

WORKDIR /app
COPY app/message.txt ./message.txt

USER 10001:10001
RUN cat /app/message.txt
```

Trong Linux image, `COPY` thường tạo file với owner root mặc định trừ khi có `--chown`. Một file `0644` vẫn thường đọc được bởi user 10001; nhưng nếu file mode `0600` và owner 0, `RUN cat` có thể thất bại do DAC, dù `COPY` trước đó thành công.

Cách sửa theo nhu cầu thực:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY --chown=10001:10001 app/message.txt ./message.txt
USER 10001:10001
RUN cat /app/message.txt
```

`COPY --chown` thay ownership của **file đích trong image** khi build, không thay owner source trên host, không làm source bị `.dockerignore` loại bỏ xuất hiện lại và không tự cấp quyền ghi đến mọi path. Dockerfile-specific `COPY --chmod` có thể dùng để đặt mode file đích phù hợp.

### 7.4. Directory permission cũng quan trọng

Giả sử file `/restricted/settings.txt` có mode `0644`, nhưng directory `/restricted` có mode `0700` và owner root. User non-root vẫn không thể traverse directory để đọc file. Điều này dễ xảy ra khi ứng dụng COPY file vào một đường dẫn mà `RUN` hoặc runtime process cần truy cập, nhưng không chuẩn bị quyền cho parent directory.

Một hướng khắc phục:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app/data \
    && chown -R 10001:10001 /app
WORKDIR /app
USER 10001:10001
RUN touch /app/data/check
```

Chỉ `chown` đúng path app cần, không `chown -R /` hay `chmod -R 777`. Tên UID/GID bằng số không đòi user/group name resolution từ `/etc/passwd`, nhưng applications có thể cần một user entry hợp lệ để chạy bình thường.

### 7.5. `RUN --mount=type=bind` và `RUN --mount=type=secret`

BuildKit có thể cung cấp mounts **chỉ trong một RUN step**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=bind,source=assets,target=/mnt/assets,ro \
    ls -la /mnt/assets
```

`source=assets` của build-context bind mount tham chiếu thư mục trong build context được phép, không tùy ý lấy `/home/user/secrets` trên host. Bind mount trong RUN mặc định có semantics read-only phù hợp với tính năng; dữ liệu mount **không tự trở thành image layer** sau khi RUN hoàn thành. Nếu source bị ignore/thiếu, lệnh có thể lỗi ở bước mount/solver.

Khi build cần secret dùng tạm:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=example_key,target=/run/secrets/example_key \
    test -r /run/secrets/example_key
```

Và CLI minh họa:

```bash
# Chỉ dùng dummy key trong lab có quyền, không ghi secret thật vào logs.
docker build \
  --secret id=example_key,src=./lab-key.txt \
  -t local/secret-read-check \
  .
```

`lab-key.txt` là placeholder file nguồn phải tồn tại nếu thực hành. Secret mount mặc định có ownership/mode theo frontend/engine settings, thường dành cho root trong RUN; nếu `RUN` chạy non-root, cần cấu hình `uid`/`gid`/`mode` trên secret mount (nếu được hỗ trợ) cho phù hợp, **không chmod 777 tệp secret**. Không in secret content hoặc bake vào layer/logs. Nếu BuildKit secret mount báo permission denied, đây là **quyền trong RUN sandbox**, không đồng nghĩa source của `COPY` thiếu.

### 7.6. Rootless Docker, user namespace và file sharing

Nếu builder chạy dưới rootless/user namespace hoặc Docker Desktop file sharing, UID/GID mapping và filesystem translation có thể khác:

- Docker rootless daemon không mặc nhiên có quyền đọc file host ngoài quyền của tài khoản chạy daemon.
- User namespace mapping có thể làm owner IDs hiện khác giữa container và host.
- Buildx `docker-container`/remote driver dùng builder filesystem/cache riêng.
- CI runner có workspace ownership/ACL khác dev.
- NFS/SMB mounts, SELinux labels hoặc antivirus/file lock có thể gây đọc lỗi trên một số nền tảng.

**Không** tắt rootless, LSM, seccomp hoặc chạy builder privileged để “xác nhận quyền” khi không có phê duyệt. Đọc đúng error path, owner/mode, policy và context identity, rồi cấp quyền **tối thiểu**.

## 8. Docker Compose: `build.context` và `dockerfile` dễ chỉ sai thư mục

### 8.1. Compose file nằm đâu không đồng nghĩa Dockerfile nằm đâu

Giả sử:

```text
repo/
├── compose.yaml
├── services/
│   └── api/
│       ├── Dockerfile
│       ├── .dockerignore
│       └── src/
│           └── main.py
└── shared/
    └── config.yml
```

Compose:

```yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile
    image: local/api:dev
```

Ở đây:

- `build.context` chọn `repo/services/api` làm context (đường dẫn tương đối được Compose giải quyết theo quy tắc project/Compose file base).
- `build.dockerfile` được giải quyết tương đối với **build context**, nên trỏ `repo/services/api/Dockerfile` trong ví dụ này.
- `COPY src/ /app/src/` tìm `repo/services/api/src/`.
- `COPY shared/config.yml ...` không thấy `repo/shared/config.yml` vì file nằm ngoài context.
- `.dockerignore` thuộc root của context `repo/services/api`.

Khi muốn đưa `shared/config.yml` vào build, thay context một cách có chủ đích rồi sửa `COPY` tương ứng:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: services/api/Dockerfile
```

Dockerfile:

```dockerfile
FROM alpine:3.21
COPY services/api/src/ /app/src/
COPY shared/config.yml /app/shared/config.yml
```

**Hệ quả:** Context giờ là repository root. Hãy review `repo/.dockerignore`, vì context rộng hơn có thể bao gồm files không cần hoặc secrets.

### 8.2. `docker compose config` là bước xác minh đầu tiên

```bash
docker compose config
docker compose config --services
docker compose build api
```

- `config` giúp xác định Compose file được parse và các path/context được chuẩn hóa theo môi trường hỗ trợ.
- `config --services` xác nhận service names.
- `compose build api` bắt đầu build **service api** theo config hiện tại.
- Nếu `config` pass không có nghĩa build context đã có mọi file hoặc app runtime hoạt động.

**Bảo mật:** Output `docker compose config` có thể chứa environment variables/secrets đã nội suy. Không paste nguyên output vào ticket công khai; dùng redaction hoặc giới hạn việc đọc key không nhạy cảm.

### 8.3. Merge nhiều Compose files làm context khó nhận ra

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

Trong các workflow Compose, đường dẫn tương đối thường được giải quyết theo **base Compose file/project directory** (mặc định file `-f` đầu tiên; có các option làm thay đổi base). Khi merge, các field có thể override/merge theo semantics của Compose spec.

Vì thế:

- Đọc **output đã merge** để biết `build.context` và `dockerfile` thực tế.
- Không tự giả định một file override sẽ chuyển tất cả paths tương đối sang vị trí file override.
- Trong CI, ghi rõ `-f`, `--project-directory` (nếu dùng), working dir và service.
- Không chạy lệnh ở folder khác rồi suy rằng Compose chọn cùng project/build context.

### 8.4. Dockerfile ở ngoài context vẫn có thể được chọn

`docker build -f path/to/Dockerfile context_dir` có thể dùng Dockerfile nằm ngoài context theo CLI/features hỗ trợ; nhưng **đường dẫn source của `COPY` vẫn chịu context boundary**. Compose `build.dockerfile` cũng có quy tắc riêng theo context. Đừng sửa lỗi thiếu `COPY` bằng cách di chuyển Dockerfile ngẫu nhiên mà chưa kiểm tra context.

### 8.5. Buildx builders và multi-platform targets

Khi pipeline dùng:

```bash
docker buildx ls
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --progress=plain \
  -f Dockerfile \
  .
```

Bản thân `--platform` không đổi source context root, nhưng có thể thay:

- Base image platform và binaries được dùng trong `RUN`.
- Lệnh có yêu cầu native architecture hoặc emulator.
- File artifacts được tạo bởi compiler, có thể nằm ở path khác.
- UID/GID/permissions hoặc mount semantics theo builder/OS.
- Cache/driver/remote builder identity.

Một lỗi `COPY --from=build /out/app` trên ARM nhưng không xuất hiện trên AMD64 có thể đến từ **bước build tạo output khác** chứ không phải context root thay đổi. Cần so stage logs và artifact paths theo từng platform.

## 9. Lab tái hiện ba lỗi: context sai, ignore file và permission trong RUN

### 9.1. Cấu trúc lab và điều kiện an toàn

Dùng thư mục **mới** được phép, không phải repository có secrets hoặc dữ liệu thật:

```text
context-troubleshooting-lab/
├── Dockerfile
├── .dockerignore
├── app/
│   └── message.txt
└── Dockerfile.permission
```

Điều kiện:

- Docker Engine/BuildKit hỗ trợ Linux images, có thể pull `alpine:3.21` qua registry được duyệt.
- Shell POSIX; với PowerShell cần thay cú pháp redirection/heredoc, không copy nguyên.
- Tên image local `local/context-troubleshooting:ok` được dùng riêng; nếu đang có tên đó, chọn tên khác để không ghi đè tag.
- Tất cả lỗi là **cố ý tạo trong lab**; không thay permissions trên files thật hoặc dùng `chmod 000` trên repository chung.
- Không chạy `docker system prune`, `--privileged`, tắt LSM/SELinux hoặc mount Docker socket để hoàn thành lab.

Từ shell POSIX:

```bash
mkdir -p context-troubleshooting-lab/app
cd context-troubleshooting-lab

printf 'Hello from build context\n' > app/message.txt
printf '# Only lab files\n' > .dockerignore
```

Nếu thư mục đã tồn tại, chọn tên mới, không chạy hai dòng `printf` để ghi đè file của người khác.

### 9.2. Dockerfile chuẩn: COPY tệp từ đúng context

Tạo `Dockerfile`:

```dockerfile
FROM alpine:3.21
WORKDIR /app

COPY --chown=10001:10001 app/message.txt ./message.txt

USER 10001:10001
CMD ["cat", "/app/message.txt"]
```

Ở lab, numeric UID 10001 dùng để test đọc file; không yêu cầu có username tương ứng trong `/etc/passwd` cho lệnh `cat`. File được COPY vào image tại build time, và command khi run chỉ đọc một thông điệp công khai.

Build/run đúng:

```bash
docker build \
  --progress=plain \
  -f Dockerfile \
  -t local/context-troubleshooting:ok \
  .

docker run --rm local/context-troubleshooting:ok
```

Kỳ vọng:

```text
Hello from build context
```

**Cần hiểu:** Source `app/message.txt` được tìm từ context `.` của thư mục lab. `WORKDIR /app` quyết định destination `./message.txt`, không đổi source resolution.

### 9.3. Lỗi A: context chỉ gồm thư mục `app`, Dockerfile vẫn mong root lab

Để minh họa rõ mà không di chuyển file hoặc ghi đè Dockerfile, dùng Dockerfile từ stdin với context `./app`:

```bash
docker build \
  --progress=plain \
  -f - \
  -t local/context-troubleshooting:wrong-context \
  ./app <<'DOCKERFILE'
FROM alpine:3.21
COPY app/message.txt /app/message.txt
CMD ["cat", "/app/message.txt"]
DOCKERFILE
```

**Kỳ vọng build thất bại** ở `COPY app/message.txt`: Context root là `lab/app`, bên trong context chỉ có `message.txt`, không có `app/message.txt`.

Sửa có hai cách độc lập:

- Giữ context `./app`, đổi Dockerfile thành `COPY message.txt /app/message.txt`.
- Giữ `COPY app/message.txt ...`, đổi context thành `.` của **lab root**.

**Không** sửa bằng `COPY ../app/message.txt` để cố thoát khỏi context.

### 9.4. Lỗi B: `.dockerignore` loại đúng file cần COPY

Vì đang ở **thư mục lab mới**, thay nội dung `.dockerignore` thành:

```dockerignore
app/message.txt
```

Build lại bằng Dockerfile chuẩn:

```bash
docker build \
  --progress=plain \
  -f Dockerfile \
  -t local/context-troubleshooting:ignored \
  .
```

**Kỳ vọng thất bại**: file vẫn tồn tại trên host nhưng đã bị ignore khỏi context hiệu lực. Tùy BuildKit version, có thể thấy checksum/cache-key/not-found error.

Sửa `.dockerignore` thành chỉ các path thực sự cần bỏ, ví dụ:

```dockerignore
.git
node_modules
.env
*.pem
*.key
```

Và build lại:

```bash
docker build \
  --progress=plain \
  -f Dockerfile \
  -t local/context-troubleshooting:fixed-ignore \
  .
```

Không cần `--no-cache` để một file bị ignore “được nhận lại”; cần sửa ignore rules. Chỉ dùng dummy file `app/message.txt`, không thêm .env thật vào build để test.

### 9.5. Lỗi C: `RUN` bị từ chối vì build-stage USER

Tạo file `Dockerfile.permission`:

```dockerfile
FROM alpine:3.21

RUN mkdir -p /restricted \
    && printf 'Lab-only value\n' > /restricted/info.txt \
    && chmod 0700 /restricted \
    && chmod 0600 /restricted/info.txt

USER 10001:10001
RUN cat /restricted/info.txt
```

Sau khi đã sửa `.dockerignore`, chạy:

```bash
docker build \
  --progress=plain \
  -f Dockerfile.permission \
  -t local/context-troubleshooting:permission-fail \
  .
```

**Kỳ vọng `RUN cat` thất bại** với permission denied: file `/restricted/info.txt` **có tồn tại trong image stage**, nhưng directory `/restricted` chỉ cho owner root traverse. Lỗi này không liên quan `COPY`, build context hay `.dockerignore`.

Sửa Dockerfile.permission theo hướng **cấp đúng ownership trước USER**, ví dụ:

```dockerfile
FROM alpine:3.21

RUN mkdir -p /restricted \
    && printf 'Lab-only value\n' > /restricted/info.txt \
    && chown -R 10001:10001 /restricted \
    && chmod 0700 /restricted \
    && chmod 0600 /restricted/info.txt

USER 10001:10001
RUN cat /restricted/info.txt
```

Build lại:

```bash
docker build \
  --progress=plain \
  -f Dockerfile.permission \
  -t local/context-troubleshooting:permission-fixed \
  .
```

Khi owner 10001 có quyền traverse/read, `RUN cat` thành công. Lệnh không yêu cầu root khi chạy app runtime; root dùng trong **build phase** để chuẩn bị file ownership.

### 9.6. Bảng kết luận từ ba phép thử

| Bài thử | Tệp có tồn tại trên host? | Tệp có trong build context/stage cần đọc? | Nguyên nhân | Cách sửa |
| --- | --- | --- | --- | --- |
| Baseline | Có | Có trong context → COPY vào stage | Không có lỗi | Giữ context/ignore đúng |
| Wrong context | Có | Không nằm ở path `app/message.txt` của context mới | Chọn context root sai | Sửa context hoặc COPY source |
| Ignore rule | Có | Bị `.dockerignore` loại khỏi context hiệu lực | Ignore pattern quá rộng | Thu hẹp ignore/exception đúng |
| RUN permission | Không cần host source | Có trong stage nhưng owner/permissions không cho user đọc | `USER`, directory DAC | `chown`/mode tối thiểu trước `USER` |

**Điểm rút ra:** Ba lỗi đều có thể được mô tả ngắn là “không đọc được file”, nhưng chỉ một trong ba là vấn đề **filesystem permissions trong RUN**. Quy trình xử lý phải tìm đúng ranh giới.

### 9.7. Dọn lab không xóa rộng

Các image được tạo có thể chỉ là kết quả lab. Nếu sau đó muốn giải phóng disk, chỉ gỡ đúng các image tags lab **sau khi kiểm tra có container nào còn dùng**; không dùng lệnh prune rộng hoặc xóa image Alpine shared chỉ vì nó xuất hiện ở lab. Các files trong `context-troubleshooting-lab` là bài tập của người học và không tự bị xóa bởi `docker run --rm`.

Bài lab không tạo named volumes. Nếu builder giữ build cache, việc bảo trì cache thuộc policy của Docker host/Buildx builder, **không phải điều kiện bắt buộc để hoàn thành bài học**.

## 10. Multi-stage build: artifact nằm ở stage nào và path nào?

### 10.1. Mỗi `FROM` tạo một filesystem riêng

Ví dụ ứng dụng Java dùng multi-stage:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./gradlew --no-daemon bootJar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/build/libs/app.jar ./app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Đây là mẫu định hướng, chưa chắc chạy nguyên văn:** Repository cần `gradlew`, Gradle wrapper files, source phù hợp, và output `app.jar` có thể mang tên `myapp-0.0.1-SNAPSHOT.jar` theo project. Nếu `COPY --from=build /src/build/libs/app.jar` báo not found, trước tiên phải xác minh **lệnh build có tạo đúng tên tệp này hay không**, thay vì thêm `app.jar` vào build context local.

Sơ đồ:

```mermaid
flowchart LR
    Context["Local/Git context\nsource + wrapper"] --> Build["Stage build\n/src/..."]
    Build --> Artifact["/src/build/libs/...jar"]
    Artifact -->|COPY --from=build| Runtime["Stage runtime\n/app/app.jar"]
    Runtime --> Test["java -jar /app/app.jar"]
```

Lưu ý:

- `COPY . .` trong stage build đọc **context đã lọc**, có thể thiếu wrapper script vì `.dockerignore`.
- `RUN ./gradlew` cần wrapper có mặt, executable bit/shell đúng, dependency access và đủ memory/disk.
- `COPY --from=build` dùng **path trong stage build**. File build output chưa được tạo, đặt tên khác hoặc nằm ở directory khác sẽ không tìm thấy.
- Một lỗi permission khi chạy `./gradlew` không tự giải quyết bằng `COPY --from`; phải sửa executable bit/user/dependencies ở stage đầu tiên.

### 10.2. Xác minh artifact trong build stage có kiểm soát

Trong quá trình chẩn đoán, có thể thêm một bước tạm thời **ở build stage** để chỉ liệt kê tệp output:

```dockerfile
RUN find /src/build/libs -maxdepth 1 -type f -print
```

Hoặc nếu project có lệnh build tương ứng, log output của build task. Không in nội dung file cấu hình hoặc thư mục có secrets. Thay đổi diagnostic nên được loại bỏ hoặc review trước release nếu làm tăng log volume/rò thông tin.

Trong Dockerfile multi-stage được thiết kế hỗ trợ target:

```bash
docker build \
  --progress=plain \
  --target build \
  -f Dockerfile \
  -t local/app:debug-build \
  .
```

`--target build` chỉ build tới stage `build` được đặt tên, có thể giúp tách lỗi build stage khỏi runtime stage. Nó **không tự chứng minh** runtime stage COPY đúng file; bước đó vẫn cần build image cuối và chạy smoke test.

### 10.3. `ARG`/`ENV` và điều kiện tạo output

Nếu build script quyết định output path theo build arg hoặc environment variable, sự khác biệt giữa CI và local có thể làm artifact xuất hiện ở thư mục khác.

Ví dụ ý tưởng:

```dockerfile
ARG BUILD_PROFILE=release
RUN echo "Build profile: $BUILD_PROFILE"
```

Đây chỉ là minh họa biến, không phải tác vụ compile. Cần kiểm tra Dockerfile `ARG` scope theo từng `FROM`, build scripts, target stage và CI build arguments. **Không** truyền secrets qua `ARG` rồi in logs để điều tra; dùng BuildKit secrets theo policy.

### 10.4. `COPY --from` có thể tham chiếu image hoặc named context

Với Dockerfile frontend hỗ trợ, `COPY --from=name` có thể lấy file từ:

- Một build stage đặt tên bằng `FROM ... AS name`.
- Một image được tham chiếu.
- Một named context do BuildKit/Buildx cung cấp.

Vì vậy `COPY --from=assets /something /out` chỉ hợp lệ nếu `assets` thực sự được định nghĩa trong graph build và `/something` có ở **nguồn ấy**. Không nhìn mỗi local repository rồi kết luận file source đã có.

### 10.5. Lỗi “không tồn tại” vì build task khác giữa các platform

Một build đa nền tảng có thể chọn binary artifact theo `TARGETARCH`, compiler output subdirectory hoặc logic khác. Ví dụ:

```dockerfile
ARG TARGETARCH
RUN echo "Target architecture: $TARGETARCH"
```

Nếu pipeline chọn `linux/amd64` và `linux/arm64`, một nhánh script có thể tạo `/out/app-amd64` nhưng runtime stage cố `COPY /out/app`. Kiểm tra cả hai platform build logs, output paths, QEMU emulation/cross-compilation và stage selection.

**Không** ép `--platform=linux/amd64` lên production ARM chỉ để vượt lỗi path nếu ứng dụng cần hỗ trợ architecture thực. Phải sửa artifact naming/target selection và kiểm thử platform đúng.

## 11. Khi local build thành công nhưng CI hoặc Docker Desktop thất bại

### 11.1. Các khác biệt môi trường cần đối chiếu

| Yếu tố | Local developer | CI / remote builder | Lỗi có thể xảy ra |
| --- | --- | --- | --- |
| Working directory | Repository root theo thói quen | Workspace subdirectory hoặc job cwd | Context cuối lệnh khác |
| Dockerfile path | `Dockerfile` | `docker/Dockerfile.release` | Chọn recipe khác |
| Git snapshot | Có untracked/uncommitted files | Clean checkout từ commit | `COPY` không có source |
| Git submodules/LFS | Files đã checkout thủ công | Chưa fetch/init/LFS materialize | Missing source/assets |
| Filename case | Host không phân biệt case | Linux phân biệt case | `COPY Config` vs `config` |
| File permissions | Mode/ACL local phù hợp | Runner/builder user khác | Permission denied |
| Executable bit | File chạy được trên local | Git index không lưu execute bit như mong đợi | `RUN ./gradlew` lỗi |
| Line endings | LF được IDE sửa | CRLF do checkout policy | Shebang/interpreter not found |
| Ignore rules | Chỉ root `.dockerignore` | Dockerfile-specific ignore khác | Source bị loại |
| Docker version | Engine/BuildKit/Compose A | Engine/BuildKit/Compose B | Frontend/flag support khác |
| Builder driver | `docker` local | `docker-container`/remote | Cache, secret mounts, filesystem khác |
| Platform | `linux/amd64` | `linux/arm64` | Native binaries/paths khác |
| Secrets/SSH | Dev có login private registry | CI thiếu secret mount/SSH agent | Unauthorized/permission failure |
| Time/disk | Ít pressure | Shared runner disk/inodes đầy | Failed extraction/write/cache |
| Network | Dev proxy/DNS có sẵn | Locked-down egress | Dependency fetch failures |
| Context type | Local filesystem | Git context theo ref | Working tree khác checkout |

Một lỗi pipeline cần được điều tra **trên inputs của pipeline**, không được tự suy từ máy local rằng source luôn tồn tại/đọc được ở runner.

### 11.2. Clean checkout và untracked files

Giả sử local Dockerfile:

```dockerfile
COPY generated/schema.json /app/schema.json
```

Trên laptop, `generated/schema.json` tồn tại vì dev chạy một script mà không commit output. CI clone commit sạch nên không có file, `COPY` thất bại.

Hướng sửa:

1. Nếu artifact phải được version control, đưa vào source theo policy và commit.
2. Nếu là generated artifact, chạy bước generate **trước Docker build** hoặc tạo trực tiếp **bên trong Dockerfile build stage**.
3. Nếu artifact là output từ stage trước, dùng `COPY --from`.
4. Đừng đưa secrets vào Git/context chỉ để khiến build pass.
5. Xác minh các files cần thiết có trong clean checkout thông qua `git status`/build inputs được phê duyệt, không dựa vào local untracked state.

### 11.3. Git LFS hoặc submodules

Khi Dockerfile tham chiếu:

```dockerfile
COPY assets/model.bin /app/model.bin
```

mà CI chưa checkout Git LFS hoặc submodules, có hai kiểu lỗi:

- File không có trong context vì thư mục/submodule chưa materialize.
- File chỉ là LFS pointer text, `COPY` **thành công** nhưng runtime tool đọc binary lỗi.

Đó là lý do sau khi sửa missing file, vẫn phải **kiểm tra artifact nội dung/size/checksum theo nguồn tin cậy** và chạy smoke test. Chỉ kiểm tra Docker build exit code không đủ bảo đảm chất lượng image.

### 11.4. Docker Desktop vs Linux host

Trên Windows/macOS với Docker Desktop:

- Filesystem file sharing đi qua VM layer; quyền và mount semantics có thể khác native Linux.
- Host Windows path như `C:\...` là path của client/host, không phải Linux build stage path.
- Permission bits trong Git, `COPY --chmod` và thư mục owner cần được thử trên Linux image.
- Filename case-sensitive differences có thể bị che trên máy dev.
- Powershell không dùng cú pháp heredoc POSIX `<<'EOF'` như Bash; phải chuyển lệnh lab sang cú pháp shell phù hợp.
- Runtime bind mount có thể thấy file từ host nhưng Docker build context still phụ thuộc context/ignore rules.

Đừng xử lý bằng việc chạy Docker Desktop/CI runner Administrator hoặc root trước khi phân loại chính xác lỗi.

### 11.5. Remote Buildx builder và credentials

Buildx dùng builder driver khác nhau:

```bash
docker context show
docker buildx ls
docker buildx inspect
```

Các lệnh giúp nhận diện builder được chọn (và đôi khi capabilities/platforms). Nếu build dùng private Git/SSH dependencies, BuildKit có thể yêu cầu SSH forwarding hoặc secret mounts đúng quy trình. **Không** copy private SSH keys vào image để “chữa Permission denied”. Hãy xác minh:

- URL/host của nguồn private, chính sách mạng và CA/proxy nếu có.
- Identity/permissions của CI job và builder.
- Secret mount id được khai báo khớp với build invocation.
- Secret file nằm ở đâu và user trong `RUN` có quyền đọc mount không.
- Cache có che bước auth ở local nhưng CI phải chạy lại trên runner mới không.
- Có log nào vô tình chứa credential hay không; nếu có cần xử lý theo chính sách bảo mật.

### 11.6. Đừng dùng cache cũ để kết luận build reproducible

Nếu `docker build` trên máy dev đã cache một bước từ hôm trước, còn CI cold build thất bại, không mặc định “CI bị lỗi Docker”. Có thể build recipe chưa mô tả đủ inputs hoặc cài phụ thuộc từ nguồn không còn truy cập được.

Có thể dùng `--no-cache` **trong một lượt chẩn đoán có kiểm soát**, nhưng chỉ sau khi ghi context và xác định lỗi; nó có thể tăng thời gian/network/disk và không sửa file đã ignore. Một build thực sự reproducible cần source revision, lockfile, base digests, build args và dependency sources được quản trị, cùng smoke tests ở target platform.

## 12. Runbook xử lý lỗi build theo trình tự có thể lặp lại

### 12.1. Bước 1 — Chụp lệnh build nguyên nghĩa và điểm lỗi

Ghi lại thông tin **không chứa credentials**:

- Build command và **positional context cuối cùng** (ví dụ `.` hay `./app`).
- Current working directory, Dockerfile `-f`, Compose file/build fields.
- Docker context, Engine/Buildx builder identity/driver.
- Mã commit/build input revision và platform.
- BuildKit step đang fail: `COPY`, `RUN` hay `COPY --from`.
- Error text đầy đủ trong **phạm vi log liên quan**; redact token, private path, environment secrets.
- Có Dockerfile-specific ignore file không?
- Mốc thời gian và điều kiện CI/local/remote.

Không cần gửi toàn bộ source repo, secrets, API keys hoặc output `env` để chứng minh lỗi một file.

### 12.2. Bước 2 — Kiểm tra đúng context, Dockerfile và ignore

```bash
pwd
docker context show
docker buildx ls

# Trong root context thật, chỉ đọc thông tin filename/mode:
ls -la
ls -la app

# Chọn file build đúng; chạy build với log dễ đọc:
docker build --progress=plain -f Dockerfile -t local/debug-build .
```

Nếu build được gọi qua Compose:

```bash
docker compose config
docker compose config --services
docker compose build api
```

Không paste `compose config` chưa redact vào nơi không có quyền xem secrets. Sau khi có context đúng, kiểm tra `.dockerignore` và Dockerfile-specific ignore rules tương ứng. Nếu `COPY` source là `a/b.txt`, **phải có `a/b.txt` trong context hiệu lực**, không chỉ trong parent folder.

### 12.3. Bước 3 — Chỉ rõ actor đang đọc file

Hỏi: “Lỗi xảy ra trước khi builder có file source, hay sau khi nó đã được COPY vào stage?”

```mermaid
flowchart TD
    Err["Build failed: path or permission"] --> Step{"Instruction nào?"}
    Step -->|COPY/ADD source| Ctx["Kiểm tra context root,\nignore, filename, symlink"]
    Step -->|RUN| Stage["Kiểm tra stage filesystem,\nWORKDIR, USER, owner/mode"]
    Step -->|COPY --from| From["Kiểm tra source stage/image,\noutput path và target"]
    Step -->|Secret/SSH/Git| Secret["Kiểm tra mount/auth/agent,\nnetwork, UID/mode"]
    Ctx --> Fix["Sửa nguyên nhân nhỏ nhất"]
    Stage --> Fix
    From --> Fix
    Secret --> Fix
    Fix --> Build["Build lại đúng config"]
    Build --> Verify["Inspect artifacts + smoke test"]
```

Một dòng `permission denied` thuộc `RUN` cần kiểm tra user/owner/capabilities trong stage; một dòng `failed to compute cache key` ở `COPY` cần kiểm tra context/ignore/path. Đừng chữa cả hai bằng `chmod -R 777`.

### 12.4. Bước 4 — Thử một giả thuyết tại một thời điểm

| Giả thuyết | Phép thử an toàn | Điều chỉnh phù hợp |
| --- | --- | --- |
| Sai context root | In working dir/build command, đối chiếu source relative paths | Sửa positional context hoặc `build.context` |
| Dockerfile khác dự kiến | In `-f` hoặc `build.dockerfile` đã resolve | Chọn đúng Dockerfile |
| Ignore file loại source | Review patterns và exceptions | Sửa ignore rule ít nhất |
| Tên file case khác | Đối chiếu tên thật/Git checkout | Sửa tên/path thống nhất |
| File thiếu ở clean checkout | So source revision, generated steps | Commit/generate đúng nguồn |
| File có trong context nhưng chưa COPY | Xem stage filesystem/instruction order | COPY vào đúng stage trước RUN |
| RUN user không có quyền | Kiểm tra `USER`, owner/mode/parent directory | Chown/chmod tối thiểu hoặc đổi output path |
| Shell script thiếu exec bit/CRLF | Xem mode/shebang/line endings trên file test | COPY --chmod / normalize LF |
| `--from` path sai | Log artifact generation & list output path | Sửa stage name/output reference |
| Secret mount không đọc được | Kiểm tra mount id, UID/mode mà không in secret | Cấp quyền cho UID có nhu cầu |
| Remote builder thiếu auth | Xem builder identity/network/credentials policy | Fix auth/SSH forwarding được duyệt |
| Builder disk/inodes đầy | Monitoring filesystem của builder thực | Mở rộng/GC theo owner policy |

Một phép thử giải quyết giả thuyết là **bằng chứng**, không chỉ kết quả build “tình cờ thành công”. Sau mỗi chỉnh sửa, build lại với context và image tag riêng, ghi bước fail đã biến mất; đừng để các chỉnh sửa không liên quan trộn lẫn.

### 12.5. Bước 5 — Xác minh image artifact, không chỉ exit code

Sau build thành công:

```bash
docker image inspect --format \
  'image_id={{.Id}} default_user={{.Config.User}}' \
  local/context-troubleshooting:ok

docker run --rm local/context-troubleshooting:ok
```

Với app thật, thay bằng startup smoke test, health endpoint, kiểm tra output artifacts không chứa secrets, đúng OS/arch, dependencies và runtime permissions. Nếu Buildx build image cho nhiều platforms nhưng chỉ push vào registry, local `docker image inspect` có thể không có image vừa build; dùng digest/provenance từ build/push/registry theo workflow của mình.

### 12.6. Bước 6 — Ghi kết quả tái lập và phòng ngừa

Một bản ghi vấn đề tốt:

```text
Service: api
Source commit: <revision>
Build command: docker build -f docker/Dockerfile .
Build context root: repository/
Instruction failed: COPY config/app.yaml /app/app.yaml
Symptom: file not found in build context
Evidence: config/app.yaml excluded by .dockerignore
Fix: narrow pattern + keep unrelated secrets excluded
Verification: plain build PASS, artifact file checked, startup PASS
Preventive action: CI clean-checkout build + ignore rule review
```

Thông tin trên là **mẫu minh họa**, không phải incident thực tế. Nêu rõ bối cảnh/giới hạn và scrub private identifiers nếu chia sẻ ra ngoài nhóm có quyền. Không tự suy lỗi đã hết chỉ vì sửa một đường dẫn mà chưa thực hiện image startup check.

## 13. An toàn bảo mật: sửa build lỗi mà không phá ranh giới tin cậy

### 13.1. Build context rộng có thể làm lộ dữ liệu trước cả khi `COPY`

Một ngộ nhận phổ biến là “Nếu Dockerfile không `COPY .env` thì secrets trên host tuyệt đối không đến builder”. Khi xây image với context rộng, build tool có thể thu thập/gửi context inputs đến builder dựa trên cấu hình `.dockerignore` và cơ chế BuildKit. Với remote builder hoặc CI không cùng trust boundary, **việc đưa dữ liệu nhạy cảm vào context không được kiểm soát đã là rủi ro**, dù image cuối không chứa file đó.

Bảo vệ đầu vào:

1. Chọn **context nhỏ nhất đáp ứng build**.
2. Dùng `.dockerignore` loại `.env`, private keys, credentials, runtime data, local caches và các backups không cần.
3. Review Dockerfile-specific ignore rules và build contexts phụ được khai báo.
4. Không dùng `COPY . .` vô điều kiện trong dự án chứa secrets nếu chưa biết context filter.
5. Tách secrets khỏi source repository và build context, dùng secret manager/BuildKit mounts đúng quy trình.
6. Scan final artifacts, image layers, logs và build provenance theo chính sách supply chain.

**Cẩn trọng:** `.dockerignore` không phải access-control boundary tuyệt đối chống chính người có quyền thay Dockerfile/ignore/context và không thay cơ chế secrets manager. Nó là kiểm soát đầu vào hữu ích cần đi kèm quyền repo, build pipeline và review.

### 13.2. Không đưa secrets vào `ARG`, `ENV` hoặc RUN logs

Ví dụ **không nên dùng**:

```dockerfile
FROM alpine:3.21
ARG TOKEN
RUN echo "$TOKEN"
```

Build arg có thể xuất hiện trong history, provenance hoặc logs, tùy pipeline/frontend; in token còn lộ thẳng ra build output. Tránh cả cách:

```dockerfile
COPY private-key.pem /root/private-key.pem
RUN rm /root/private-key.pem
```

Bước `RUN rm` chỉ xóa file khỏi layer mới, **không bảo đảm xóa bí mật khỏi các layers trước** hoặc build caches. Nếu credential đã bị bake vào image, cần ứng phó sự cố/rotation, sửa build pipeline và tái phát hành image mới; không chỉ thêm `RUN rm` rồi gọi là an toàn.

Đúng hơn, dùng BuildKit secret mounts/SSH mount theo quyền được phê duyệt và đảm bảo command trong `RUN` không copy secret vào artifact/log. User chạy `RUN` vẫn phải có quyền đọc mount phù hợp, nhưng quyền đó nên được **cấp hẹp cho đúng step**.

### 13.3. Không dùng `--privileged` hoặc tắt sandbox khi thiếu quyền

Các “cách sửa nhanh” rủi ro:

- Chạy Docker daemon/builder dưới quyền cao hơn không cần thiết.
- Thêm `privileged: true` cho builder/container dù lỗi chỉ là file mode.
- Tắt SELinux/AppArmor/seccomp hoặc rootless policy mà không biết control nào chặn.
- `chmod -R 777` trên thư mục source, build context hay volume shared.
- Mount `/var/run/docker.sock` vào build container để “debug”.
- Mở rộng context tới toàn `/home/user` để `COPY ../config` chạy được.
- Copy secrets vào Dockerfile/image rồi xóa ở bước sau.
- Gọi `docker system prune -a --volumes` để “refresh cache” khi gặp `COPY not found`.
- Tắt `.dockerignore` hoàn toàn để bypass một pattern và kéo theo credentials/logs.

Những hành động này có thể làm build “qua bước lỗi” nhưng tạo lỗ hổng bảo mật hoặc mất dữ liệu. **Sửa đúng path/permissions/ignore rules** thường là thay đổi nhỏ và tái lập hơn.

### 13.4. Quyền đọc source host khác quyền file trong final image

| Quyền | Ai cần | Kiểm chứng |
| --- | --- | --- |
| Đọc source trong local context | Client/builder theo build mode | Source có trong context và actor đọc được |
| COPY vào image | Build frontend/layer creation | Lệnh COPY thành công; file đích có đúng path |
| Đọc artifact trong `RUN` | User/process của stage đó | `USER`, owner, mode, parent permissions |
| Thực thi script ở `RUN` | Process stage và executable/interpreter | Execute bit, shebang, LF, binary arch |
| Đọc BuildKit secret mount | RUN process được phép | Secret ID + mount uid/gid/mode, không in content |
| Đọc file khi container chạy | Runtime user, mounts, LSM | Container inspect, filesystem permissions và app smoke test |

**Không đánh đồng** quyền file nguồn host với quyền của artifact trong final image. `COPY --chown=10001:10001` chủ yếu điều chỉnh owner ở **đích image**, không chữa một filesystem source hoàn toàn nằm ngoài context hoặc bị ACL host chặn trước COPY.

### 13.5. Fail-fast trước khi build giảm rủi ro và chi phí

Một pipeline có thể kiểm tra các điều kiện rõ ràng **trước** khi gọi BuildKit:

- Bước generate artifacts đã chạy xong và output có tên/đường dẫn dự kiến.
- Repository/commit checkout đầy đủ, Git submodules/LFS được materialize khi dùng.
- `Dockerfile` và `.dockerignore` đúng nơi, không có ignore rule loại input bắt buộc.
- Context không chứa credentials được biết cần loại trừ.
- Đường dẫn source có đúng case và file modes quan trọng được giữ khi checkout.
- Build args/target/platform đã được xác định, secret mounts được cấp qua cơ chế bảo mật.
- Builder có đủ disk/inodes/quota, quyền đọc nguồn và network policy nếu cần tải dependencies.

Không đưa secrets vào file tạm public hoặc lưu một bản context tar chứa dữ liệu nhạy cảm chỉ để chẩn đoán. Có thể in tên và existence của **file không nhạy cảm**; không in nội dung keys/tokens.

### 13.6. Kiểm tra sau khi “sửa” có thể phát hiện lỗi ẩn

Sau khi build pass, đôi khi vẫn còn lỗi:

- `COPY . .` tình cờ bao gồm file generated từ host local nên CI không tái lập.
- File executable bit sai khiến container fail runtime dù build stage không chạy script.
- `.dockerignore` loại test fixtures khiến image thiếu runtime templates.
- `USER` non-root không đọc được config đã COPY với mode 0600.
- Image được build cho architecture không tương thích.
- Build đã dùng stale/untrusted dependency cache hoặc file không từ đúng commit.
- Secret vô tình nằm trong một layer hoặc output artifact dù log không hiện.
- Compose `build.context` đã được sửa nhưng deployment lại dùng image tag cũ thay vì artifact vừa build.

Vì vậy yêu cầu acceptance nên có **build → kiểm tra artifact → chạy smoke/integration test → scan/provenance → deploy bằng digest → monitor**. Build exit code chỉ là một mắt xích.

## 14. Những tình huống cần tự phân tích

### 14.1. A — `COPY package.json` thất bại trong CI

Repository:

```text
repo/
├── package.json
├── Dockerfile
└── .dockerignore
```

`.dockerignore` chứa `*.json`. Dockerfile dùng `COPY package.json ./`.

**Chẩn đoán:** File tồn tại ở context root nhưng bị loại bởi ignore rule. Cần thu hẹp rule hoặc exception `!package.json`. Không sửa bằng `RUN cat package.json`, `chmod 777` hay `--no-cache`.

### 14.2. B — Dockerfile ở thư mục con và context cũng bị đổi theo

`docker build -f docker/Dockerfile ./docker` thất bại `COPY src/ /app/src/` dù source ở `repo/src/`.

**Chẩn đoán:** Dockerfile path và context là hai đối số độc lập; `./docker` không chứa `src/` của repo. Giữ `-f docker/Dockerfile` nhưng dùng context `.` tại repo root, đồng thời kiểm tra .dockerignore root. Đừng kỳ vọng `WORKDIR` giải quyết source path.

### 14.3. C — Local thành công, CI không thấy generated file

Local có `generated/client.py` vì IDE đã generate; CI clone commit sạch, `COPY generated/client.py` báo missing.

**Chẩn đoán:** Source không có trong clean checkout. Thêm bước generate được version hóa hoặc tạo artifact trong build stage. Không commit credentials hoặc copy toàn bộ local workspace vào CI.

### 14.4. D — Multi-stage `COPY --from` không thấy JAR

Stage `build` tạo `/src/build/libs/api-2.0.jar` nhưng final stage dùng:

```dockerfile
COPY --from=build /src/build/libs/app.jar /app/app.jar
```

**Chẩn đoán:** Output filename khác; không liên quan host build context. Xem build task/artifact path, sửa path hoặc làm output naming ổn định; kiểm tra lại release artifact và chạy ứng dụng.

### 14.5. E — File script có nhưng `RUN` nói permission denied

`COPY scripts/build.sh /usr/local/bin/build.sh` thành công nhưng `RUN /usr/local/bin/build.sh` thất bại.

**Chẩn đoán:** Kiểm tra file mode, shebang, interpreter và current `USER`. Dùng `COPY --chmod=0755` hoặc `RUN chmod` với quyền phù hợp nếu thiếu execute bit. Nếu dùng CRLF, normalize LF; không mở quyền toàn thư mục cho mọi người.

### 14.6. F — Image có `USER 10001` và `RUN npm ci` thất bại

Một image đặt `USER 10001:10001` trước khi `RUN npm ci`, nhưng working directory hoặc cache/home directory thuộc root.

**Chẩn đoán:** File/dir ownership trong **build stage** không cho UID 10001 ghi. Tạo/`chown` đúng path trước `USER` hoặc dùng install stage có quyền phù hợp rồi drop runtime privileges. Không chạy production process root chỉ vì một bước build cần ghi cache.

### 14.7. G — Docker Desktop build được, Linux CI báo `Config` not found

Source thư mục thật có tên `Config/`, Dockerfile `COPY config/ ...`.

**Chẩn đoán:** Filename case mismatch bị che bởi filesystem dev không phân biệt chữ hoa–thường. Sửa tên/path trong Git và Dockerfile cho nhất quán; kiểm tra trên clean Linux checkout.

### 14.8. H — BuildKit secret mount không đọc được

Dockerfile dùng `RUN --mount=type=secret,id=private_npm ...` dưới UID 10001; secret mount mặc định có mode/owner mà user không đọc được.

**Chẩn đoán:** Kiểm tra đúng secret ID, mount target và UID/GID/mode của RUN secret. Dùng option mount phù hợp khi được hỗ trợ, không in token và không `COPY` secret vào image. Đọc log **đã redact** để tách lỗi thiếu secret, sai permission và lỗi network registry.

### 14.9. I — Docker build thành công nhưng app không thấy config runtime

Dockerfile đã `COPY config.yaml /app/config.yaml`, nhưng Compose runtime gắn bind mount `./config:/app:ro`, che `/app/config.yaml` của image.

**Chẩn đoán:** Đây là lỗi **runtime mount**, không phải build context. Kiểm tra `docker inspect .Mounts` và Compose config. Không chạy build lại vô hạn nếu runtime file view bị mount che.

### 14.10. J — Buildx remote Git context không thấy sửa đổi chưa commit

Developer sửa `src/app.js` local nhưng build bằng remote Git URL trỏ commit trước đó.

**Chẩn đoán:** Builder dùng Git snapshot, không dùng working tree local. Commit/push và pin đúng ref theo quy trình hoặc chọn local context có chủ đích; không truyền source bí mật qua URL không được phê duyệt.

### 14.11. K — Docker image build lỗi `no space left on device`

`docker system df` cho thấy Build Cache tăng mạnh; CI builder dùng driver `docker-container` và filesystem của builder gần đầy.

**Chẩn đoán:** Không phải lỗi source path; xem builder identity, cache/GC/disk/inode metrics đúng host. Mở rộng dung lượng hoặc cleanup builder theo owner policy, không dùng `docker volume prune` toàn daemon như giải pháp đầu tiên.

### 14.12. L — Build thành công nhưng image chứa file LFS pointer

Pipeline thiếu Git LFS download; `COPY assets/model.bin` vẫn thành công vì trong Git checkout có pointer text nhỏ.

**Chẩn đoán:** Kiểm tra file content checksum/size theo nguồn được duyệt; cấu hình LFS materialization đúng bước. Bổ sung smoke test để phát hiện artifact sai ngay khi build chứ không đợi runtime.

## 15. Câu hỏi ôn tập và checklist trước khi chấp nhận bản sửa lỗi

### 15.1. Câu hỏi tự kiểm tra

1. Dấu `.` cuối lệnh `docker build -f docker/Dockerfile .` có ý nghĩa gì?
2. `-f` thay Dockerfile hay thay build context?
3. `WORKDIR` ảnh hưởng `COPY` source path hay destination path?
4. Trong `COPY app/config.yaml /app/config.yaml`, source được lấy từ đâu?
5. Vì sao `COPY ../secret` không phải cách hợp lệ để lấy file ngoài context?
6. Lỗi `failed to calculate checksum ... not found` thường cần kiểm tra những lớp nào?
7. Một file có mặt trên host nhưng bị `.dockerignore` loại sẽ ảnh hưởng build ra sao?
8. Thứ tự các rule `!` trong `.dockerignore` có vai trò gì?
9. Dockerfile-specific ignore file có thể được đặt ở đâu?
10. `.gitignore` có luôn tác động như `.dockerignore` không?
11. `COPY --from=build` lấy source từ host hay từ filesystem của build stage?
12. Khi build stage tạo `server.jar` mà final stage COPY `app.jar`, nên kiểm tra gì?
13. Vì sao một `RUN cat file` có thể thất bại dù `COPY file` trước đó thành công?
14. `COPY --chown` thay quyền host source hay image destination?
15. Khi file script không chạy, cần phân biệt execute bit, shebang, CRLF và interpreter thế nào?
16. `COPY --chmod` có áp dụng cho tất cả Dockerfile frontends/OS không?
17. Vì sao `chmod -R 777` là cách sửa kém an toàn?
18. BuildKit secret mount khác `COPY secret` thế nào về vòng đời?
19. Một `Permission denied` lúc gửi context khác lúc `RUN` ở đâu?
20. Vì sao Docker Desktop/local và Linux CI có thể khác filename case?
21. Clean Git checkout khác working tree local về generated/untracked files thế nào?
22. Với Git LFS chưa materialize, lỗi chỉ xảy ra ở `COPY` hay có thể ở runtime?
23. `docker compose build.context` và `build.dockerfile` được giải quyết như thế nào?
24. Khi merge nhiều Compose files, phải kiểm tra cấu hình cuối bằng lệnh nào?
25. Buildx `docker-container`/remote driver ảnh hưởng diagnostics về filesystem/cache ra sao?
26. Tại sao `docker build --no-cache` không chữa file bị ignore?
27. Trong những trường hợp nào disk/inodes/quota làm builder báo lỗi?
28. Khi runtime bind mount che file image, có nhất thiết cần build lại không?
29. Vì sao cần chạy smoke test sau khi lỗi COPY đã được sửa?
30. Những metadata nào cần ghi để nhóm khác có thể tái hiện lỗi và kết quả sửa?

### 15.2. Checklist preflight trước khi thử sửa

- [ ] Xác định đúng repository revision, shell working directory và Docker context.
- [ ] Ghi đúng build command; nhìn **context argument cuối**.
- [ ] Xác định file `-f`/Dockerfile path thực đang sử dụng.
- [ ] Nếu Compose, xác định `build.context`, `build.dockerfile` và kết quả merge cuối.
- [ ] Phân biệt local directory, Git, tar, stdin/empty hay named build context.
- [ ] Đọc `.dockerignore` và Dockerfile-specific ignore file đúng builder.
- [ ] Kiểm tra source path/case/spaces/symlink trong context hiệu lực.
- [ ] Kiểm tra source có trong clean checkout và file generated đã được tạo.
- [ ] Với multi-stage, xác định chính xác tên stage và đường dẫn artifact.
- [ ] Với file script, kiểm tra execute bits, LF/shebang/interpreter.
- [ ] Với lỗi quyền, xác định actor: client, builder, `RUN` process, secret/SSH mount.
- [ ] Kiểm tra UID/GID/owner/ACL/parent directory traversal, rootless/userns khi liên quan.
- [ ] Ghi log BuildKit bằng `--progress=plain` và chỉ trích đoạn được phép chia sẻ.

### 15.3. Checklist sửa lỗi tối thiểu và an toàn

- [ ] Chỉ thay context, `COPY` source hoặc ignore rule **đúng nguyên nhân**.
- [ ] Không mở rộng context tới thư mục có secrets không cần thiết.
- [ ] Không loại bỏ toàn bộ `.dockerignore` chỉ để build qua.
- [ ] Không dùng `chmod -R 777` hoặc đặc quyền cao hơn khi chỉ cần `chown` một thư mục.
- [ ] Không thêm `privileged`, Docker socket, tắt LSM/seccomp/rootless tùy tiện.
- [ ] Secrets đưa vào BuildKit mount, không COPY/ENV/ARG chứa credentials.
- [ ] Build script phải có đúng quyền thực thi và interpreter trong image.
- [ ] Generated artifacts được tạo đúng step, đúng tên, đúng target platform.
- [ ] Dockerfile stage `USER` được bố trí hợp lý: cấp ownership tối thiểu trước non-root `RUN`.
- [ ] Xác minh thay đổi không vô tình bao gồm private files hoặc cache lớn.
- [ ] Không dùng `--no-cache` làm “phương thuốc” cho mọi lỗi.
- [ ] Không thực hiện prune hoặc xóa volumes để chữa lỗi đường dẫn.

### 15.4. Checklist xác minh sau khi build PASS

- [ ] Build hoàn thành với đúng context, Dockerfile, target, platform và revision.
- [ ] Artifact thực sự chứa file/output cần thiết ở đúng path, đúng case/mode.
- [ ] Multi-stage copy đúng artifact từ stage trước và không lộ build secrets.
- [ ] Runtime container đọc được file bằng **user thực tế**.
- [ ] Image không phụ thuộc file untracked trên laptop/runner.
- [ ] Có startup/health/application smoke test và metrics/logs phù hợp.
- [ ] Build reproducible ở clean checkout hoặc trong CI environment được phê duyệt.
- [ ] Image scan, dependency/supply-chain checks và artifact digest theo policy.
- [ ] Không có context mở rộng bất thường hoặc credential leakage trong layers/logs.
- [ ] CI ghi commit, build command, environment, image digest và test results.
- [ ] Có rollback/incident record nếu lỗi đã ảnh hưởng deployment.
- [ ] Không chuyển sang STEP khác hoặc tuyên bố học thuật đã QA nếu mới hoàn thành viết nội dung.

### 15.5. Bảng quyết định cuối

| Bước gây lỗi | Ưu tiên kiểm tra | Không nên sửa bằng |
| --- | --- | --- |
| `COPY` source từ context | Context root, `.dockerignore`, source path/case | `RUN chmod`, `--no-cache` |
| `COPY --from` | Stage output, stage name, target build/platform | Mở rộng host context bừa bãi |
| `RUN file not found` | File đã COPY/generated chưa, `WORKDIR`, PATH | Ignore exceptions không liên quan |
| `RUN permission denied` | `USER`, owner/mode, parent dir, mounts | `chmod -R 777`, `privileged` |
| Shell script execute failed | Exec bit, shebang, LF, interpreter | Copy secret/đổi context vô căn cứ |
| Compose build thiếu file | Resolved `build.context`/`dockerfile`, merge | Di chuyển Dockerfile mà không kiểm tra context |
| Git/CI context khác local | Git ref, commit, submodules/LFS/generated assets | Đưa toàn bộ laptop workspace vào builder |
| Secret/private source fails | ID/mount UID/mode/SSH auth/network | Bake credential vào image |
| Builder storage exhausted | Builder driver, disk/inodes/quota, GC owner | Xóa volumes dữ liệu toàn host |
| Runtime thiếu file dù build PASS | Bind mounts che image, runtime user/config | Rebuild vô hạn không xem `.Mounts` |

**Ghi nhớ:** Khi Docker build thất bại vì file, phải xác định **file được tìm ở filesystem nào**: local/Git **build context**, một **build stage**, hay một **RUN process** với quyền riêng. `-f` chọn Dockerfile nhưng **context argument quyết định nguồn `COPY`**; `WORKDIR` đổi vị trí bên trong stage chứ không mở rộng context; `.dockerignore` có thể loại file tồn tại trên host; và `USER`/mode/ACL quyết định một `RUN` có đọc/ghi được file đã copy hay không. Hãy dùng `--progress=plain`, so context/ignore/path, sửa nguyên nhân ít quyền nhất, rồi kiểm thử **image đã build và ứng dụng runtime** thay vì chỉ tin rằng lệnh build đã thoát với mã 0.
