# Giữ bí mật ngoài image, đối số dựng và nhật ký

## 1. Vì sao giữ bí mật ngoài image là yêu cầu cốt lõi?

Ứng dụng chạy bằng Docker thường cần mật khẩu database, token gọi API, private key, thông tin đăng nhập registry, khóa ký hoặc credential tải dependency từ kho riêng. Những dữ liệu này có hai đặc tính khác source code: **phải giới hạn người được xem** và **phải có khả năng thay đổi, thu hồi mà không phải xây lại toàn bộ ứng dụng**.

Một thiết kế sai có thể đưa secret vào Dockerfile, lệnh `docker build --build-arg`, image layer, biến môi trường image, file cấu hình sao chép bởi `COPY`, stdout khi build hoặc nhật ký CI/CD. Dù sau đó container hoạt động bình thường, người có quyền đọc artifact hoặc log vẫn có thể lấy được giá trị.

Tình huống minh họa:

1. Developer tạo tệp `.env.production` chứa `DATABASE_PASSWORD` và `API_TOKEN`.
2. Dockerfile dùng `COPY . /app`, vô tình đưa file đó vào build context và image.
3. Lệnh `RUN rm -f /app/.env.production` xóa file ở layer sau; developer tưởng giá trị đã biến mất.
4. Image được đẩy lên registry và remote build cache được xuất ra CI.
5. Người có quyền đọc image layers hoặc một bản cache cũ vẫn có thể thấy bytes của file nhạy cảm.

Lỗi này không chỉ nằm ở việc chọn cú pháp Dockerfile. Nó là vấn đề **quản lý bí mật xuyên suốt vòng đời build → image → registry → triển khai → process → logs → backup**.

Bài thuộc chương **Bảo mật container** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**: học Docker Engine, image, container, network, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và vận hành khi triển khai.

Sau bài học, bạn có thể:

- Nhận diện các bề mặt lộ secret trong **image config, layer history, build context, build args, exported cache, provenance, CI logs, application logs**.
- Giải thích vì sao **`ARG`, `ENV`, `COPY secret rồi xóa` và multi-stage build không đúng cách** không phải phương án truyền secret an toàn.
- Sử dụng **BuildKit `RUN --mount=type=secret`** cho bí mật chỉ cần lúc build và **`RUN --mount=type=ssh`** cho một số luồng xác thực Git/SSH được cho phép.
- Phân biệt **build-time secret** với **runtime secret** được cung cấp cho container đang chạy.
- Thiết kế Docker Compose `secrets`, file-backed credential và cơ chế `*_FILE` khi image/ứng dụng hỗ trợ.
- Không in secret qua shell tracing, package manager, HTTP URL, process arguments, healthcheck hoặc log pipeline.
- Dùng image scan, Git secret scan, artifact review, quyền truy cập registry, rotation và audit như các lớp bảo vệ bổ sung.
- Thực hành với **dữ liệu giả** để chứng minh BuildKit secret mount không tự trở thành file trong final image.
- Xây checklist và runbook phản ứng khi secret đã bị đưa vào image, registry hay nhật ký.

## 2. Xác định secret, nơi tồn tại và ai có thể đọc

### 2.1 Những loại dữ liệu cần bảo vệ

| Loại | Ví dụ | Vì sao nhạy cảm? |
| --- | --- | --- |
| Database credential | `DB_PASSWORD`, kết nối chứa username/password | Quyền đọc/ghi dữ liệu |
| Access token | Git hosting token, cloud API key, registry token | Quyền gọi API hoặc tải/push artifact |
| Private key | SSH private key, TLS private key, signing key | Xác thực hoặc ký thay danh tính |
| Encryption material | Data encryption key, KMS token | Có thể giải mã dữ liệu hoặc yêu cầu giải mã |
| Service account credential | JSON key, client secret | Quyền của một workload identity |
| Build-only credential | Token tải dependency riêng, SSH agent | Cần lúc dựng image, **không cần tồn tại trong runtime** |
| Runtime-only credential | DB password, token tới external API | Cần lúc ứng dụng chạy, **không nên có trong image** |

**Không phải mọi giá trị cấu hình đều là secret.** Một biến như `LOG_LEVEL=info` hoặc `HTTP_PORT=8080` thông thường không cần xử lý như password; trái lại, `DATABASE_URL` có thể chứa credential trong một chuỗi duy nhất. Cần phân loại theo **khả năng cấp quyền và hậu quả khi bị lộ**, không dựa độc nhất vào tên biến.

### 2.2 Mô hình luồng dữ liệu

```mermaid
flowchart TD
    DEV["Source + Dockerfile"] --> CONTEXT["Build context"]
    CONTEXT --> BUILDKIT["BuildKit / Docker builder"]
    CI["CI secrets / secret provider"] --> MOUNT["Secret mount chỉ cho RUN cần dùng"]
    MOUNT --> BUILDKIT
    BUILDKIT --> IMAGE["Image artifact: layers + config"]
    IMAGE --> REG["Registry / export / build cache"]
    REG --> ENGINE["Docker Engine"]
    RUNTIME["Runtime secret file / secret manager"] --> ENGINE
    ENGINE --> APP["Container process"]
    APP --> LOG["stdout/stderr / application logs"]
    BUILDKIT --> BLOG["Build logs / CI artifacts"]
    REG --> AUDIT["Registry access + image scanning"]
```

Mục tiêu của thiết kế an toàn không phải là “không có secret ở bất kỳ đâu”. Ứng dụng phải truy cập secret hợp lệ để dùng dịch vụ. Mục tiêu là **chỉ cấp secret đúng giai đoạn, đúng chủ thể, đúng thời gian**, và không vô tình **sao chép bí mật vào artifact/log được phân phối rộng hơn**.

### 2.3 Đọc từ góc nhìn các vai trò

- **Developer có quyền đọc source:** không nên mặc nhiên đọc production credentials.
- **Builder/CI job:** chỉ được cấp secret build cần dùng; không cấp quyền production DB nếu job chỉ build image.
- **Người được phép pull image:** có thể nghiên cứu image filesystem, config và metadata; vì vậy image không phải kho bí mật.
- **Người quản trị Docker Engine:** thường có khả năng quan sát container config, mount và nhiều dữ liệu runtime, nên phải giới hạn quyền Docker API.
- **Người xem logs/observability:** không nên nhận password/token chỉ vì đang xử lý lỗi.
- **Ứng dụng runtime:** nhận credential theo nhu cầu nghiệp vụ, phạm vi hẹp và có cơ chế rotation.

**Ranh giới tin cậy:** secret trong image có thể đi tới mọi nơi image được copy, mirror, cache, export và lưu trữ, vượt xa nhóm cần dùng secret đó.

## 3. Vì sao image không phải nơi giữ bí mật?

### 3.1 Image là tập metadata và filesystem layers

Docker/OCI image thường gồm image config, một hoặc nhiều filesystem layers và manifest liên kết chúng. Builder tạo layers từ các thao tác build; registry lưu và phân phối artifact theo tag/digest.

Một secret có thể xuất hiện dưới nhiều dạng:

- Bytes của file được `COPY` hoặc `ADD` vào một layer.
- Chuỗi được ghi bởi `RUN` vào file bên trong image filesystem.
- Giá trị trong `ENV` của image config.
- Thông tin nhạy cảm hiện trong lịch sử lệnh/metadata tùy builder và cách build.
- File artifact hoặc config do package manager tạo ra trong quá trình build.
- Giá trị trong build logs, exported cache hoặc build attestations/provenance theo cấu hình và builder.

Xóa một đường dẫn khỏi **final filesystem view** không bảo đảm bytes chưa từng nằm ở layer cũ có thể được truy cập qua image artifact hoặc cache.

### 3.2 Anti-pattern: COPY rồi xóa

Ví dụ **không nên dùng**:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY . .

RUN ./download-private-package.sh \
 && rm -f .env.production

CMD ["sh", "-c", "echo app-started"]
```

Nếu build context chứa `.env.production` và `COPY . .` đã đưa file đó vào layer trước, `RUN rm` chỉ thay đổi filesystem view ở layer sau. Layer cũ và cache liên quan vẫn có thể chứa secret.

**Không sử dụng một lệnh `rm` sau `COPY` như chứng cứ file nhạy cảm đã được loại khỏi image.**

### 3.3 Anti-pattern: ghi bí mật trong cùng một `RUN`

Ngay cả khi secret không nằm ở một layer riêng, việc chạy:

```dockerfile
# CẤU HÌNH KHÔNG AN TOÀN — ví dụ chỉ để nhận diện.
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token \
 && ./fetch-dependency --token-file /tmp/token \
 && rm /tmp/token
```

vẫn đưa secret vào môi trường của build step, có khả năng lộ qua build metadata/history, logs, process inspection, chương trình con hoặc cache/artifact được tạo. Không coi “ghi và xóa trong cùng một RUN” là biện pháp bảo vệ đầy đủ.

Một số rủi ro metadata phụ thuộc builder/phiên bản/cấu hình; điều quan trọng là **`ARG` không được thiết kế để mang secret**, dù thử nghiệm một image cụ thể không thấy giá trị trong một output nhất định.

### 3.4 `ENV` trong Dockerfile nguy hiểm thế nào?

```dockerfile
# CẤU HÌNH KHÔNG AN TOÀN — không dùng credentials thật.
ENV DATABASE_PASSWORD="example-secret"
```

`ENV` lưu cấu hình environment trong image metadata và được kế thừa bởi container nếu không ghi đè. Người có quyền đọc image config có thể thấy nó. Nếu muốn dùng mật khẩu riêng theo môi trường, một image cần được dùng lại ở nhiều nơi nên **không chứa mật khẩu trong `ENV`**.

Ngay cả khi đặt `ENV DATABASE_PASSWORD=""` ở stage sau, bí mật từng được đưa vào build không phải tự động được xóa khỏi mọi bản ghi/layer liên quan.

### 3.5 Multi-stage build giúp gì và không giúp gì?

Multi-stage build cho phép chỉ `COPY --from=build` những artifact cần thiết sang runtime stage, giảm dependency/build tools được phát hành. Nó có thể **giảm bề mặt lộ file** khi được thiết kế đúng.

Nhưng multi-stage **không biến `ARG` thành secret mount**. Giá trị vẫn có thể lộ ở build logs, cache export, intermediate stages hoặc outputs nếu một command copy/ghi bí mật. Nếu bạn `COPY --from=builder /root/.npmrc /app/.npmrc`, final image vẫn chứa thông tin xác thực.

**Nguyên tắc:** dùng multi-stage để tách build dependencies; dùng BuildKit secret mounts để cấp **bí mật build-time**, và chỉ copy **artifact không mang bí mật** sang runtime stage.

## 4. Build arguments, build environment và metadata không phải kho bí mật

### 4.1 `ARG` dành cho tham số build không nhạy cảm

Ví dụ phù hợp:

```dockerfile
ARG TARGETPLATFORM
ARG APP_VERSION=dev
ARG BUILD_MODE=release
```

Các giá trị này điều khiển build, không tự cấp quyền truy cập. Ngược lại:

```bash
# Ví dụ chống chỉ định: không truyền credential qua --build-arg.
docker build --build-arg API_TOKEN=some-real-token -t example/app:bad .
```

Token có thể bị lộ qua nhiều bề mặt: câu lệnh được CI lưu, history/metadata của builder trong một số trường hợp, provenance/attestations tùy chế độ, logs hoặc công cụ con.

**Lời khuyên:** đừng dùng `--build-arg` để mang password/private key/access token. Việc đặt tên `SECRET_TOKEN` không làm giá trị trở nên bí mật.

### 4.2 `ARG` và `ENV` có vòng đời khác nhau nhưng đều không nên chứa secret

| Thuộc tính | `ARG` | `ENV` |
| --- | --- | --- |
| Mục đích chính | Tham số điều khiển build | Cấu hình môi trường image/container |
| Phạm vi | Theo stage và quy tắc khai báo Dockerfile | Được ghi vào image config của stage tương ứng |
| Có thể xuất hiện trong build metadata/history? | **Có thể**, tùy builder và cách sử dụng | Có thể quan sát qua image config |
| Được kế thừa vào runtime? | Không tự mặc định như `ENV` | Có, nếu không ghi đè |
| Thích hợp cho secret? | **Không** | **Không** khi được đặt trong Dockerfile |
| Ví dụ phù hợp | `APP_VERSION`, `TARGETARCH` | `PYTHONUNBUFFERED=1`, `LOG_LEVEL=info` |

**Chú ý:** không nên suy ra “`ARG` không còn ở runtime, vậy chắc chắn không lộ”. Một bản build output, intermediate image hoặc CI log vẫn có thể ghi lại giá trị.

### 4.3 Image history, provenance và SBOM

Một quy trình hiện đại có thể tạo **provenance attestations** và **SBOM** để tăng khả năng truy xuất nguồn gốc. Đây là tính năng tốt cho supply-chain assurance, nhưng cần hiểu dữ liệu được xuất và quyền truy cập.

- Image history/metadata có thể thể hiện các lệnh hoặc build arguments theo hành vi công cụ.
- Build provenance có thể ghi nhận build parameters ở các mức thông tin khác nhau; không đưa secret vào parameters đó.
- SBOM ghi danh sách thành phần, không phải bộ lọc secret; một file cấu hình nhạy cảm được đóng gói sai vẫn là vấn đề.
- Build cache được export ra registry hoặc object storage có vòng đời/quyền truy cập riêng; không coi cache là khu vực bí mật.
- Builder logs/CI artifacts có thể được giữ lâu hơn image và được xem bởi nhiều người khác.

**Không tìm cách giải quyết bằng việc tắt mọi provenance/attestation.** Giải pháp là không cấp secret qua ARG/ENV/COPY và quản trị quyền đối với logs/artifacts.

### 4.4 Secrets trong command-line arguments

Ngay cả bên ngoài Dockerfile, một lệnh:

```bash
# Không khuyến nghị: token xuất hiện trong command-line arguments.
some-client --token "actual-secret-value"
```

có thể để lộ dữ liệu qua shell history, process arguments, logs hoặc công cụ giám sát tùy hệ điều hành/quyền. Ưu tiên file descriptor, secret file hoặc cơ chế credential helper của công cụ. Tránh nhét credential vào URL dạng `https://user:password@host/path`.

## 5. BuildKit `RUN --mount=type=secret`: cấp bí mật chỉ lúc build

### 5.1 Nguyên lý

BuildKit hỗ trợ **secret mounts** cho lệnh `RUN`. Bí mật được cung cấp từ CLI/builder session và **chỉ xuất hiện trong phạm vi build step được cấp mount** theo cách BuildKit hỗ trợ, không tự trở thành file nằm trong filesystem layer của image.

```mermaid
flowchart LR
    CI["CI secret provider / host file"] --> BUILD["docker buildx build --secret ..."]
    BUILD --> RUN["RUN --mount=type=secret,id=..."]
    RUN --> FETCH["Tool đọc file tại /run/secrets/..."]
    FETCH --> ART["Artifact không chứa credential"]
    ART --> FINAL["Final runtime image"]
    RUN -.->|"Secret mount không tự commit vào layer"| NIL["Không phát hành secret mount như file image"]
```

Điều kiện an toàn:

- File secret **không được đồng thời nằm trong build context và bị `COPY`**.
- Build command không `echo`/`cat` secret ra stdout.
- Không copy secret mount sang filesystem được commit.
- Tool sử dụng secret phải không ghi credential vào logs hoặc cache output.
- Dockerfile/base image và script build phải được tin cậy; secret mount **không chống được Dockerfile độc hại cố ý đọc/exfiltrate secret**.

### 5.2 Cú pháp Dockerfile tối thiểu

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=repo_token,required=true \
    test -s /run/secrets/repo_token \
    && echo "build authentication input available"
```

- `id=repo_token` định danh secret tại lệnh build.
- `required=true` yêu cầu step lỗi nếu không được cấp secret; tránh âm thầm build sai artifact.
- Đường dẫn mặc định thường là `/run/secrets/repo_token`.
- `test -s` chỉ kiểm tra file có nội dung; **không in giá trị**.
- Dòng `echo` in thông điệp cố định, không lấy dữ liệu từ secret.

Đây là ví dụ cú pháp. Một image production cần phần build/application thực tế và các hardening khác.

### 5.3 Cấp secret từ file host

Giả sử file bí mật đặt **ngoài build context**, hoặc ở chỗ được loại khỏi context một cách chính xác:

```bash
docker buildx build \
  --secret id=repo_token,src=/secure/path/repo-token.txt \
  -t example/app:dev \
  --load \
  .
```

`src=...` là đường dẫn tới file ở phía máy/CLI hỗ trợ. Đây là placeholder, không phải path thật cần tạo theo mặc định. `--load` nạp image vào local Docker image store khi builder/định dạng đầu ra hỗ trợ; không cần push để kiểm tra lab.

**Không dùng secret thật trong một Dockerfile/project chưa được review**, vì chính lệnh `RUN` có thể đọc và gửi secret ra bên ngoài nếu bị thay đổi độc hại.

### 5.4 Cấp secret từ environment của CLI

```bash
# Chỉ có ý nghĩa nếu biến được cấp bởi secret manager/CI được tin cậy.
docker buildx build \
  --secret id=repo_token,env=BUILD_REPO_TOKEN \
  --tag example/app:dev \
  --load \
  .
```

Ở đây:

- `BUILD_REPO_TOKEN` là **tên biến nguồn** trên môi trường nơi build CLI được gọi.
- `repo_token` là **id mount** bên trong Dockerfile.
- Đây là nguồn đưa secret vào BuildKit mount, **không phải** `--build-arg repo_token=...`.
- Không dùng `printenv`, `echo "$BUILD_REPO_TOKEN"` hoặc `set -x` để debug job.
- Dùng token ngắn hạn, read-only và chỉ scope tới repository cần thiết nếu có thể.

Ở một số biến thể CLI, cú pháp source/type có thể cần điều chỉnh; kiểm tra `docker buildx build --help` của phiên bản hiện tại. Không suy ra tất cả Docker build backends hỗ trợ secret mounts giống nhau.

### 5.5 Mount secret dưới đường dẫn công cụ yêu cầu

Một package manager có thể đọc token từ một file cấu hình. Ví dụ khi `npm ci` cần truy cập private registry:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS deps

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts

# Tiếp tục build, sau đó chỉ copy artifact cần thiết vào runtime stage.
```

Lệnh build tương ứng:

```bash
docker buildx build \
  --secret id=npmrc,src=/secure/path/build.npmrc \
  -t example/private-app:dev \
  --load .
```

**Phải kiểm soát nội dung `.npmrc`**: nó có thể chứa credential thực và registry URL; không đưa file đó vào build context hoặc image stage. `--ignore-scripts` giảm việc thực thi scripts lúc cài package nhưng có thể khiến một số package cần build scripts không hoạt động; đó là quyết định cần test, không phải cấu hình đúng cho mọi dự án.

Cảnh báo quan trọng: npm, toolchain hoặc dependency độc hại vẫn có thể đọc secret file khi `RUN` hoạt động. Không cấp token đặc quyền cao cho một build chứa code/dependencies không đáng tin.

### 5.6 Tạm thời không đồng nghĩa an toàn tuyệt đối

BuildKit secret mount giảm việc **vô tình** đưa credential vào image layers. Nó **không** chặn những hành vi sau:

```dockerfile
# Ví dụ chống chỉ định: cố tình copy secret sang artifact.
RUN --mount=type=secret,id=repo_token,required=true \
    cp /run/secrets/repo_token /app/bad-token-copy
```

Nếu file `/app/bad-token-copy` trở thành một phần của layer/output, secret vẫn lộ. Tương tự, redirect output của `cat` ra stdout/log hoặc nhúng token vào tên artifact, cache key, generated source cũng là rủi ro.

**Đừng kiểm tra an toàn chỉ bằng cách thấy Dockerfile có chữ `--mount=type=secret`.** Phải review toàn bộ lệnh chạy khi mount đang tồn tại và mọi output của step.

## 6. BuildKit SSH mount: dùng đúng khi cần Git/SSH

### 6.1 Vì sao không COPY private key?

Một số project tải dependency từ private Git repository qua SSH. Cách sai là:

```dockerfile
# Không an toàn: không copy private key vào image.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@example.invalid:team/private-repo.git
RUN rm -f /root/.ssh/id_ed25519
```

Ngay cả khi xóa ở layer sau, private key có thể còn trong image/cache. Ngoài ra, việc copy private key vào build context đã mở rộng phạm vi truy cập.

### 6.2 Dùng SSH agent forwarding qua BuildKit khi được phép

Ví dụ Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source

RUN apk add --no-cache git openssh-client

# known_hosts phải được pin/kiểm tra qua nguồn tin cậy.
RUN mkdir -p -m 0700 /root/.ssh \
 && printf '%s\n' 'example.invalid ssh-ed25519 <verified-host-public-key>' \
    > /root/.ssh/known_hosts

RUN --mount=type=ssh,required=true \
    git clone git@example.invalid:team/private-repo.git /src
```

Dòng host key là **placeholder không dùng để build thật**; trong thực tế phải có **host public key đã xác minh bằng kênh tin cậy**, không tắt host verification cho tiện.

Cú pháp gọi minh họa:

```bash
docker buildx build --ssh default --tag example/app:ssh --load .
```

Điều kiện: SSH agent phía caller đã được cấu hình, được phép cấp quyền truy cập repository đúng scope; builder hỗ trợ SSH mount. Thay vì đẩy private key vào image, build step truy cập agent forwarding trong phạm vi được cấp.

### 6.3 Những giới hạn cần nhớ

- SSH agent có thể được dùng để yêu cầu ký/xác thực trong step; một script build độc hại vẫn có thể **lạm dụng quyền agent** khi mount được cấp.
- Đừng dùng `StrictHostKeyChecking=no` như biện pháp mặc định để làm lệnh clone chạy được.
- Không bỏ `known_hosts` chính xác khỏi quá trình quản lý trust.
- Không cung cấp agent có quyền push/administration nếu build chỉ cần read-only clone.
- Không đưa output `git remote -v` chứa token trong URL vào log nếu đang dùng HTTPS credential.
- BuildKit SSH mount và secret mount có **mục đích khác nhau**: dùng SSH mount cho agent/SSH auth, secret mount cho file hoặc môi trường chứa secret.

## 7. Build context, `.dockerignore` và source control

### 7.1 Build context là dữ liệu gửi tới builder

Khi chạy:

```bash
docker buildx build -t example/app:dev .
```

Dấu `.` xác định một context là thư mục hiện hành. Những file thuộc context mà không bị loại khỏi cơ chế truyền context có thể được builder truy cập, và bất kỳ `COPY . .` nào cũng có thể đưa chúng vào filesystem layer.

Nếu thư mục chứa `.env`, backup, private key hoặc service account JSON, **đừng mong Dockerfile tự biết những file đó là secret**.

### 7.2 .dockerignore mẫu

```dockerignore
.git
**/.env
**/.env.*
**/secrets/
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/service-account*.json
**/backups/
**/*.dump
**/*.sql.gz

# Loại trừ file output vô tình chứa cấu hình đã resolve.
resolved-compose.*
debug-logs/
```

Đây là **mẫu tham khảo**: cú pháp pattern/đường dẫn thực tế phải thử với context và Dockerfile đang dùng. Một số project có file `.env.example` không nhạy cảm cần lưu lại, có thể dùng rule phủ định phù hợp; đừng blindly loại file cấu hình cần cho build.

**Điểm giới hạn:** `.dockerignore` không phải secret manager, không xóa dữ liệu đã commit vào Git, không bảo vệ secret đã truyền qua `ARG` hoặc `ENV` và không ngăn build scripts in bí mật từ nguồn ngoài.

### 7.3 Kiểm soát cả Git và CI workspace

- Dùng `.gitignore` để giảm nguy cơ commit file nhạy cảm chưa được track.
- Dùng secret scanning trên commit/PR và scan lịch sử khi phù hợp.
- Đừng lưu credential thật trong source; việc dùng `.gitignore` sau khi đã commit **không xóa khỏi lịch sử Git**.
- CI workspace có thể có file tạm do bước trước tạo; hãy bảo đảm chúng không lọt vào context.
- Với remote Git contexts, Dockerfile-specific ignore và builder features, kiểm tra chính xác file nào được gửi/tải; đừng áp một quy tắc mơ hồ cho mọi backend.
- Secrets file cho `--secret src=...` nên được cấp ở đường dẫn được quản lý bảo mật, **không phải tạo trong source rồi quên xóa**.

### 7.4 Đừng để script download tạo artifact chứa token

Một build tool có thể ghi file cấu hình/credentials vào cache:

```text
/root/.npmrc
/root/.config/...
/home/build/.cache/...
/app/.env.generated
/build/output/settings.json
```

Các đường dẫn trên là **ví dụ cần kiểm tra theo công cụ**, không có nghĩa mọi tool luôn ghi ở đó. Nếu tool tạo file nhạy cảm trong filesystem commit, việc BuildKit cung cấp secret mount ban đầu không còn đủ để ngăn leak. Cần cấu hình tool không lưu credential hoặc giữ output bí mật ngoài artifact/cache được export.

## 8. Nhật ký build và CI/CD: bề mặt rò rỉ bị bỏ quên

### 8.1 Bí mật có thể lộ dù image cuối sạch

Giả sử build image không chứa token, nhưng CI có:

```bash
# Chống chỉ định:
set -x
echo "$PRIVATE_REGISTRY_TOKEN"
npm config list
curl -v -H "Authorization: Bearer $PRIVATE_REGISTRY_TOKEN" https://example.invalid
```

Các lệnh này có thể làm token xuất hiện trong output/shell tracing/verbose headers tùy tool và cách log. Không đưa token thật vào ví dụ thực hành.

**Image scan sạch không chứng minh CI logs sạch.** Build logs có thể tồn tại trong hệ thống quản lý pipeline lâu hơn vòng đời token và được xem bởi những người không có quyền với production secrets.

### 8.2 Nguồn log cần quản lý

| Nguồn | Đường rò rỉ | Kiểm soát |
| --- | --- | --- |
| Shell xtrace `set -x` | Lệnh sau khi expand biến có thể bị in | Tắt tracing trong bước xử lý secret; không in dòng lệnh nhạy cảm |
| BuildKit progress `--progress=plain` | Output từ `RUN`, package managers, scripts | Không in secret trong RUN; hạn chế raw log access |
| Package manager | Verbose config/registry auth; error dump | Tắt verbose nhạy cảm, review tool logs, token scope hẹp |
| `curl -v` / HTTP debug | Header, URL, request details | Không ghi Authorization/header/token; dùng chế độ log an toàn |
| `docker compose config` | Environment sau interpolation và service env_file được resolve | Khi chỉ validate, dùng `docker compose config --quiet` |
| `docker inspect` | Image/container config và environment values | Chỉ xuất field cho phép, giới hạn quyền xem |
| App stdout/stderr | Exception, request headers, config dump | Structured logging, masking theo allowlist, tách sensitive fields |
| Healthcheck logs | Output lệnh test có thể lưu trong state | Probe nhẹ, không in credentials và không truyền qua argv |
| CI artifacts | Resolved YAML/JSON, test reports, cache | Không tạo output nhạy cảm; quyền/retention tối thiểu |
| Terminal history/screenshots | Lệnh chứa token literal | Không nhập token trong argv, shell history hay chat |

### 8.3 Vì sao không thể dựa hoàn toàn vào masking?

Nhiều hệ thống CI có cơ chế che secret do nền tảng quản lý. Tuy nhiên:

- Token có thể bị base64-encode, URL-encode hoặc escape.
- Chuỗi bị split, thêm dấu cách hoặc xuất hiện theo từng phần.
- Secret nằm trong artifact/file chứ không phải stdout được mask.
- Một URL chứa username/password không trùng với mẫu tên biến.
- Tool có thể log hash, signed URL hoặc credential phiên ngắn hạn mà masking không biết.

**Giảm thiểu tốt hơn là không sinh ra log chứa dữ liệu ngay từ đầu.** Masking là lớp bảo vệ phụ, không phải giấy phép chạy `printenv` hoặc in full cấu hình.

### 8.4 Secrets trong command thất bại

Một chương trình khi lỗi có thể in:

```text
Request failed for https://user:password@private-host/path
Unable to load config with API_TOKEN=...
Command invoked: external-tool --token ...
```

Đây là các **mẫu nguy cơ**, không phải log của một hệ thống thật. Khi thiết kế logging, lỗi cần có mã/tên thao tác, service/trace ID và thông tin đủ chẩn đoán nhưng **không đưa nguyên credential vào exception text**.

## 9. Runtime secrets khác build-time secrets

### 9.1 Một secret cần lúc nào?

| Secret | Cần lúc build? | Cần lúc runtime? | Cách xử lý ưu tiên |
| --- | --- | --- | --- |
| Token kéo package riêng | Có | Không | BuildKit secret mount hoặc SSH agent mount |
| NPM private registry credentials | Có | Thường không | Secret-mounted npmrc chỉ trong bước install |
| Database password | Không | Có | Runtime secret file hoặc secret manager |
| OAuth client secret | Không | Có | Runtime secret manager/file cấp đúng service |
| Signing private key | Thường không | Có cho dịch vụ ký | KMS/HSM hoặc file secret với quyền tối thiểu |
| Public feature flags | Có thể | Có | Build arg/env không nhạy cảm |
| Registry pull credentials | Cần cho Engine/builder pull image | Không cần đưa vào app image | Credential helper/registry auth của môi trường kéo image |

**Không giải quyết bài toán DB password runtime bằng cách cấp nó cho `docker build`.** Lúc build, ứng dụng có thể chưa cần kết nối database production, và image build một lần nên dùng được ở nhiều môi trường.

### 9.2 Environment runtime có mặt lợi và mặt hại

Truyền runtime credentials qua environment có thể được hỗ trợ rộng rãi, nhưng cần nhận thức:

- Người có quyền phù hợp với Docker Engine có thể đọc environment trong container config/inspect hoặc process introspection.
- Exception/log config dump của ứng dụng có thể in biến.
- Container con được spawn có thể kế thừa environment.
- Credential gắn với lifetime của process/container và cần cơ chế refresh/rotation riêng.
- Một số ứng dụng chỉ hỗ trợ environment, khi đó phải bảo vệ context/CI/inspect và quyền runtime tốt hơn.

Do đó, **environment runtime ít rủi ro phân phối hơn ENV trong Dockerfile**, nhưng không tự là nơi giữ bí mật có độ an toàn cao nhất.

### 9.3 File-backed secret và ứng dụng đọc từ file

Nhiều image/entrypoint có cơ chế `*_FILE`. Ví dụ một service PostgreSQL có thể nhận password khởi tạo từ:

```yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
```

Giá trị environment ở đây là **đường dẫn**, không phải password. Nhưng `*_FILE` chỉ hoạt động khi **image/entrypoint thực sự hỗ trợ**, không phải quy tắc chung do Docker Engine tự hiểu cho mọi biến.

Ứng dụng tùy chỉnh có thể đọc file trực tiếp, với quyền tối thiểu và xử lý lỗi khi file không tồn tại. Khi cần rotation, phải xác định ứng dụng có reload tự động, chỉ đọc lúc startup hay cần restart được điều phối.

## 10. Docker Compose `secrets` và giới hạn bảo mật

### 10.1 Mẫu PostgreSQL với secret theo file

Ví dụ Compose (chỉ minh họa, **không phải production stack hoàn chỉnh**):

```yaml
name: runtime-secret-example-010

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 5
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Tệp `./secrets/db_password.txt` chứa giá trị bí mật được cấp từ nguồn phù hợp. Không lưu password thật vào repo và không đưa tệp đó vào build context.

### 10.2 Các đặc tính cần hiểu

- Top-level `secrets` khai báo nguồn; service phải được **cấp quyền dùng secret** qua `services.<name>.secrets`.
- Secret có thể được mount tại đường dẫn như `/run/secrets/db_password` theo triển khai Compose hỗ trợ.
- Với Docker Compose **local**, file-backed secrets thường dựa vào cơ chế mount file từ host, **không tự tạo một secret store mã hóa toàn diện**.
- Tùy backend/loại source, các tùy chọn owner/mode có giới hạn; không giả định mọi thay đổi `uid/gid/mode` đều được áp dụng cho file bind-mount giống nhau.
- Người quản trị host hoặc Docker Engine có quyền rộng vẫn có thể truy cập dữ liệu, do vậy cần RBAC, hardening host và audit.
- Compose secret file không đương nhiên tự rotate hoặc làm ứng dụng reload khi nội dung thay đổi.
- Không dùng `docker compose config` output đầy đủ trong CI chứa dữ liệu nhạy cảm; khi chỉ validate dùng `config --quiet`.

### 10.3 Không nhầm Compose secrets với Swarm secrets

Docker Compose standalone và Docker Swarm có mô hình triển khai secrets khác nhau. **Không được khẳng định mọi bí mật Compose local đều được mã hóa trong một Raft store hoặc hưởng cơ chế Swarm secret management.** Cần đọc đúng backend, quyền filesystem và vòng đời của hệ thống đang dùng.

Nếu triển khai ở môi trường cloud/Kubernetes hay hệ điều phối khác, dùng cơ chế cấp secrets của nền tảng đó theo chính sách; file Compose không tự mang lại tất cả bảo đảm bảo mật tương đương.

### 10.4 Có nên để password trong `.env`?

Một file `.env` có thể tiện cho cấu hình phát triển, nhưng **không tự được mã hóa**. `.env` còn thường làm nguồn interpolation cho Compose, nên lệnh in full `docker compose config` có thể hiện những giá trị đã resolve khi bạn tham chiếu chúng vào model.

Đối với secret thật:

- Không commit `.env` vào Git; bảo vệ quyền truy cập.
- Không upload file này như CI artifact.
- Ưu tiên một secret manager hoặc file-backed secret được kiểm soát.
- Không in `docker compose config --environment` trên log chứa giá trị nhạy cảm.
- Không đưa biến vào Dockerfile `ARG`/`ENV`.

## 11. Mã ứng dụng: tránh in secret qua logs, exception và healthcheck

### 11.1 Đặt ranh giới giữa dữ liệu cấu hình và log

Một đoạn mã không an toàn:

```python
# Ví dụ chống chỉ định, không chạy với secrets thật.
import os
print(dict(os.environ))
```

Nếu container environment chứa credential, `docker logs` hoặc hệ thống logging tập trung có thể lưu chúng.

Mẫu tốt hơn:

```python
import logging
import os

logger = logging.getLogger("app")

def startup():
    db_host = os.environ.get("DB_HOST", "db")
    logger.info("Starting database client", extra={"db_host": db_host})
    # Credential được đọc trong vùng được phép; không log nội dung/URL kèm password.
```

Ở đây chỉ ghi giá trị `DB_HOST` ví dụ; với một hạ tầng có hostname nhạy cảm, chính sách logging còn phải giới hạn những trường nội bộ khác. Đừng hiểu “không log password” là được phép log mọi thứ còn lại.

### 11.2 Tránh để secret trong URL, argv và traceback

Khi một thư viện cần connection string, hãy tránh log nguyên chuỗi như:

```text
postgresql://user:password@db.internal:5432/appdb
```

Nếu error object chứa URL này, logging tự động bằng `logger.exception(...)` có thể đưa nó vào error aggregator. Cần cấu hình driver/app để **redact credential**, không đưa nguyên config object vào exception và kiểm thử đường lỗi.

Tương tự, truyền token qua `--password actual-secret` cho subprocess có thể lộ trong process argv. Khi công cụ hỗ trợ, dùng secret file, stdin hoặc credential helper được thiết kế an toàn.

### 11.3 Redaction nên dựa trên allowlist

Một giải pháp chỉ thay `PASSWORD=...` bằng `PASSWORD=***` là chưa đủ vì secrets có thể nằm ở `Authorization` header, cookie, signed URL, query parameter, JWT hoặc object field tên khác.

Lựa chọn tốt:

- Logging **allowlist** những trường rõ ràng cần chẩn đoán: event, code, duration, trace ID, retry count.
- Không serialize toàn bộ HTTP request/response headers hoặc environment.
- Tách logs nghiệp vụ, audit và security; định rõ retention/quyền.
- Test redaction bằng **giá trị giả**, bao gồm chuỗi có dấu đặc biệt, xuống dòng, base64/URL encoding.
- Không xem masking là bằng chứng duy nhất; app code vẫn phải hạn chế tạo dữ liệu nhạy cảm.

### 11.4 Healthcheck không cần mật khẩu ở dòng lệnh

Một healthcheck có thể cần kiểm tra database hoặc API. Đừng xây probe chạy `curl -H "Authorization: Bearer ..."` với token literal trong YAML, command args hoặc output.

Nên:

- Dùng endpoint local `/health` có quyền truy cập phù hợp, không trả thông tin nhạy cảm.
- Dùng công cụ có cơ chế credential file/secret manager nếu cần auth.
- Giới hạn probe timeout/concurrency, tránh spam retries.
- Không gửi full DB URL có password qua stdout/stderr.
- Đảm bảo probe không gây side effects ghi dữ liệu.

## 12. Quy trình CI/CD để secret không đi vào artifact và logs

### 12.1 Phân tách độ tin cậy giữa các bước

```mermaid
flowchart LR
    PR["PR chưa tin cậy"] --> VALID["Lint, unit tests, build không secret hoặc dùng fixture"]
    VALID --> SAFE["Kết quả PASS/FAIL"]
    MAIN["Protected branch / approved release"] --> ACCESS["Cấp secret build ngắn hạn, scope hẹp"]
    ACCESS --> BUILD["BuildKit secret mount / SSH mount"]
    BUILD --> SCAN["Kiểm tra image + metadata + logs"]
    SCAN --> PUSH["Push image digest đã kiểm thử"]
    PUSH --> DEPLOY["Runtime nhận secrets riêng khi deploy"]
    DEPLOY --> ROTATE["Giám sát, revoke/rotate theo vòng đời"]
```

**Không cấp production credentials cho job chạy code từ pull request không đáng tin.** Một Dockerfile hoặc install script có thể được sửa để in/đẩy secret đi; BuildKit secret mount không chặn được chủ thể được cấp mount trong step đó.

### 12.2 Mẫu lệnh trong job build được tin cậy

Một pipeline đã được phê duyệt có thể gọi:

```bash
# Ví dụ khái niệm: BUILD_REPO_TOKEN được CI secret store cấp an toàn.
# Không bật set -x hoặc in môi trường.
docker buildx build \
  --secret id=repo_token,env=BUILD_REPO_TOKEN \
  --tag registry.example.invalid/team/app:release-123 \
  --load \
  .
```

**Không sử dụng lệnh với registry/credential thật khi thiếu quy trình bảo vệ, review Dockerfile và image scanning.** Đây là mẫu cơ chế, không phải script tự động triển khai.

Sau build, image được kiểm thử theo version/digest; việc `push` cần quyền riêng có scope hẹp. **Build-time token** cho private dependencies không cần tồn tại trong final runtime image.

### 12.3 Thứ tự kiểm soát đề xuất

1. **Source review và secret scan** trước khi cấp credential.
2. **Dockerfile review:** không có `ARG SECRET`/`ENV PASSWORD`, không `COPY` file bí mật, không dump env.
3. **Dependency review:** package install scripts và nguồn package đáng tin.
4. **Build trusted job:** cấp BuildKit secrets chỉ ở step được phép.
5. **Build log review theo chính sách:** tránh logs chứa token, URL có password, debug dumps.
6. **Artifact verification:** kiểm tra final image config, history, filesystem outputs và metadata/attestations.
7. **Registry push:** chỉ artifact đã duyệt, quyền push/pull tách biệt, retention rõ.
8. **Runtime deployment:** cấp secret riêng theo môi trường, không build lại image với DB password production.
9. **Runtime monitoring:** phát hiện secret leak vào logs, theo dõi image digest và quyền.
10. **Rotation/revocation:** hỗ trợ thay secret và kiểm tra hệ thống sau thay.

### 12.4 Build cache và remote builder cần review riêng

Nếu builder chạy từ xa, bí mật được cấp cho một build step trên worker/builder được tin cậy. Cần xác minh:

- Ai kiểm soát remote builder và build workers?
- Cache có được export sang registry không, ai có quyền đọc?
- Có bật debug/tracing khiến secret xuất hiện trong logs không?
- Secrets có bị ghi vào artifact mà remote cache giữ lại không?
- Có build nào từ untrusted PR được chạy chung builder có trạng thái/credential không an toàn không?
- Credentials có scope/TTL phù hợp và được thu hồi sau job không?

**Không cam kết secret luôn tuyệt đối không tồn tại trên mọi máy chỉ vì dùng BuildKit.** Công cụ bảo vệ đúng đường cấp vào layer, nhưng host/builder và script được phép dùng secret vẫn là những thành phần phải được tin cậy.

## 13. Thực hành A: BuildKit secret mount với token giả

**Mục tiêu:** build một image, cho bước `RUN` thấy file secret **tạm thời**, nhưng final image chỉ chứa một artifact không nhạy cảm. Người học sẽ chứng minh file mount không có trong container runtime mà **không bao giờ dùng token thật**.

**Điều kiện:** Docker Engine với BuildKit/Buildx hoạt động, có thể pull `alpine:3.21`, có quyền build image trong **môi trường lab riêng**. Dùng POSIX shell để tạo file; PowerShell cần cú pháp tạo file tương đương. Không chạy trên builder/registry production có policy riêng.

### 13.1 Cấu trúc thư mục

```text
secret-build-lab-010/
├── Dockerfile
├── .dockerignore
└── secrets/
    └── lab_token.txt
```

File `secrets/lab_token.txt` chứa **fixture giả**, không phải credential có quyền truy cập.

### 13.2 Tạo token giả

```bash
mkdir -p secrets
printf '%s\n' 'fixture-only-not-a-real-secret-010' > secrets/lab_token.txt
chmod 600 secrets/lab_token.txt
```

Không dùng mật khẩu thật rồi gọi nó là “fixture”. Chuỗi này không có quyền với API, registry hay database nào.

### 13.3 .dockerignore để loại tệp bí mật khỏi context

Tạo `.dockerignore`:

```dockerignore
secrets/
.git
.env
.env.*
*.pem
*.key
```

`.dockerignore` ngăn `secrets/` được gửi vào **build context** theo cơ chế ignore, trong khi cờ `--secret src=...` cấp file riêng cho BuildKit secret mount. Đây là hai luồng dữ liệu **khác nhau**: context files và secret mount.

### 13.4 Dockerfile hoàn chỉnh

Tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token \
    && mkdir -p /out \
    && printf '%s\n' 'artifact-built-without-embedded-token' > /out/result.txt

FROM alpine:3.21

COPY --from=build /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

Phân tích:

- Build step có thể kiểm tra file `/run/secrets/lab_token` **tồn tại và có nội dung**.
- Lệnh chỉ tạo `/out/result.txt` chứa một thông điệp cố định, **không copy secret**.
- Final stage chỉ copy file `result.txt`.
- Không có `ARG`/`ENV` nào chứa token.
- Không in token lên stdout/stderr.
- `test -s` là kiểm tra kỹ thuật đơn giản, không chứng minh BuildKit hoặc mọi script thực tế đều an toàn khi cấp secret.

### 13.5 Build với secret từ file

Trong thư mục lab:

```bash
docker buildx version

docker buildx build \
  --secret id=lab_token,src=./secrets/lab_token.txt \
  -t secret-build-lab-010:good \
  --load \
  .
```

Khi Dockerfile và BuildKit hỗ trợ cú pháp, quá trình build thành công. Nếu không có file, `required=true` khiến bước build thất bại. **Không tắt `required=true` chỉ để build qua lỗi thiếu secret** khi dependency thật đòi credential.

### 13.6 Chạy image và kiểm tra file mount không được giữ lại

```bash
docker run --rm secret-build-lab-010:good

docker run --rm \
  --entrypoint sh \
  secret-build-lab-010:good \
  -c 'test ! -e /run/secrets/lab_token && echo secret-mount-not-present'
```

Output dự kiến ở lệnh đầu:

```text
artifact-built-without-embedded-token
```

Output dự kiến ở lệnh sau:

```text
secret-mount-not-present
```

Các output chỉ là kết quả **mong đợi**, chưa được thực thi trong bài viết. Không thấy đường dẫn `/run/secrets/lab_token` trong runtime image là một tín hiệu phù hợp với thiết kế, **không phải phép chứng minh hình thức rằng mọi byte nhạy cảm trong toàn bộ artifact/cache đều vắng mặt**.

### 13.7 Xem metadata trong phạm vi lab

Vì image này chỉ dùng **token giả** nên có thể xem:

```bash
docker image inspect \
  --format '{{json .Config.Env}}' \
  secret-build-lab-010:good

docker history --no-trunc secret-build-lab-010:good
```

Những lệnh này có thể hiển thị metadata/lệnh build. **Không đưa nguyên output của image production ra kênh công khai** khi chưa rà soát; điều tra artifact thật cần quyền phù hợp.

Nếu một test chỉ tìm chuỗi fixture trong image config và không thấy, vẫn phải nhớ rủi ro ở layers, caches, logs và những file khác. Kiểm tra cần **nhiều lớp**, không dựa duy nhất vào `grep`.

### 13.8 Dọn lab

```bash
docker image rm secret-build-lab-010:good
```

Chỉ gỡ image lab nếu không còn container dùng image đó. Việc gỡ image tag local không xóa remote cache, image đã push hay bản sao ở hệ thống khác. Không dùng `docker system prune -a` để dọn một bài lab trên Engine dùng chung.

## 14. Thực hành B: Compose runtime secret theo file, không in nội dung

**Mục tiêu:** tách **secret runtime** khỏi image và environment value; service chỉ xác nhận file mount tồn tại mà **không xuất bí mật vào logs**.

Bài này dùng cùng **token giả** đã tạo trong một thư mục Compose lab độc lập. Khi người học chưa tạo file, tạo lại bằng chuỗi fixture như phần 13.2.

### 14.1 Cấu trúc và Compose file

```text
runtime-secret-lab-010/
├── compose.yaml
└── secrets/
    └── runtime_token.txt
```

Tạo `secrets/runtime_token.txt` với giá trị giả:

```bash
mkdir -p secrets
printf '%s\n' 'runtime-fixture-not-a-real-token-010' > secrets/runtime_token.txt
chmod 600 secrets/runtime_token.txt
```

Tạo `compose.yaml`:

```yaml
name: runtime-secret-lab-010

services:
  reader:
    image: alpine:3.21
    command:
      - sh
      - -ec
      - |
        test -s /run/secrets/runtime_token
        printf 'runtime-secret-file-present\n'
        sleep 60
    secrets:
      - runtime_token
    restart: "no"

secrets:
  runtime_token:
    file: ./secrets/runtime_token.txt
```

Ở đây `reader` chỉ được cấp secret `runtime_token`; file nguồn nằm trên filesystem host theo cơ chế Compose local. Không có `ENV API_TOKEN=...` trong image, không có build args và không in nội dung.

### 14.2 Kiểm tra model rồi chạy

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 reader
```

Kết quả log dự kiến khi container còn chạy:

```text
runtime-secret-file-present
```

Lệnh `test -s` đọc thông tin tồn tại/nội dung file nhưng không xuất giá trị. Nếu file không tồn tại, Compose hoặc command có thể báo lỗi; cần kiểm tra path/quyền của đúng lab thay vì mở quyền cho toàn host.

### 14.3 Xác minh điều cần tránh

**Không** chạy:

```bash
# Không nên làm với secrets thật:
docker compose exec reader cat /run/secrets/runtime_token
docker compose exec reader env
docker compose config --environment
```

Trong lab dùng fixture giả, chúng không cấp quyền thật, nhưng bài học vẫn nên tạo **thói quen không in secret**. Muốn kiểm tra có mount hay không, dùng một lệnh chỉ trả status:

```bash
docker compose exec -T reader sh -c 'test -s /run/secrets/runtime_token'
```

Exit code 0 biểu thị file tồn tại và không rỗng. Lệnh không ghi giá trị.

### 14.4 Dọn đúng project

```bash
docker compose down
```

Container lab được gỡ; file `secrets/runtime_token.txt` trên host **không tự được xóa**. Dọn file test theo quy trình filesystem thích hợp khi không cần nữa. Không chạy `down --volumes` hoặc Docker prune để dọn dự án khác.

**Kết luận hai lab:** build-time secrets được cấp trong **BuildKit RUN mount**, runtime secrets được cấp cho **container service** khi ứng dụng chạy. Hai nhu cầu khác nhau không nên gộp vào một image chứa credentials.

## 15. Thực hành C: kiểm tra độ an toàn bằng fixture, không bằng secret thật

**Mục tiêu:** xây một quy trình review có thể chạy lặp lại mà không phát tán credential.

### 15.1 Những kiểm tra nên thực hiện

1. **Source scan:** có `.env.production`, private keys, access tokens vô tình commit không?
2. **Dockerfile scan:** có `ARG PASSWORD`, `ENV API_KEY`, `COPY .env`, `RUN echo token` hoặc `ADD secrets` không?
3. **Build context review:** `.dockerignore` và source tree có loại bỏ file nhạy cảm khỏi context không?
4. **BuildKit mount review:** secret chỉ xuất hiện ở `RUN` cần dùng và script không chuyển nó vào layer/output?
5. **Image metadata review:** `ENV`, entrypoint/commands và history có những trường nhạy cảm không?
6. **Image content scan:** final filesystem có config/token/private key không?
7. **Cache/attestation review:** exported cache và provenance có mang tham số nhạy cảm không?
8. **Log review:** stdout/stderr, build logs, CI artifacts, app logs và healthcheck state có lộ chuỗi fixture không?
9. **Registry/access review:** ai có thể pull image, tải cache, xem logs và truy cập provenance?
10. **Rotation drill:** nếu một token build/release bị thu hồi, pipeline và runtime có thể thay mà không rebuild vì DB password không?

### 15.2 Đừng tạo secret thật chỉ để test

Có thể tạo một fixture giả có định dạng giống token để kiểm tra logging, ví dụ:

```text
fixture-token-for-testing-only-010
```

Không dùng giá trị giống một credential còn hiệu lực. Khi kiểm tra “đã được che chưa”, chỉ dùng các file/image/log thuộc **môi trường test được phép** và không upload artifacts chứa token thật.

### 15.3 Vì sao tìm chuỗi không đủ?

Một secret có thể bị:

- Mã hóa base64 hoặc URL-encode.
- Chia thành nhiều phần trước khi ghi.
- Đưa vào binary format hoặc SQLite cache.
- In một phần trong error URL.
- Tồn tại ở image layer hoặc remote cache không được lệnh kiểm tra final filesystem duyệt.
- Được đưa vào log cũ chưa được thu hồi.

Vì vậy **không tìm thấy một chuỗi** chưa đủ kết luận toàn hệ thống an toàn. Cần review luồng dữ liệu và giới hạn quyền, rồi dùng scanning như bằng chứng bổ sung.

## 16. Vận hành secrets: cấp quyền, rotation và audit

### 16.1 Principle of least privilege

Mỗi secret cần có:

- **Owner và mục đích** rõ ràng.
- **Subject được cấp**: service, build job, release operator.
- **Scope**: repository read-only, database schema cụ thể, API endpoint cụ thể.
- **Lifetime/expiry**: token ngắn hạn nếu khả thi.
- **Nơi được dùng**: build step nào, container nào, path nào.
- **Cách thu hồi/rotate**: không cần sửa source hoặc phát hành image chứa secret mới.
- **Audit**: ai cấp, lần dùng, thất bại, cảnh báo lạm dụng.

Ví dụ token chỉ cần đọc một private package nên không có quyền push image, chỉnh source repository hoặc truy cập cloud production resources.

### 16.2 Tách build identity và runtime identity

Một pipeline build image từ Git private repo không nên được cấp **database password production**. Tương tự, API runtime không cần token quản trị registry nếu chỉ đọc dữ liệu nghiệp vụ.

Quy trình có thể có các identity khác nhau:

| Identity | Nhu cầu | Credential nên cấp |
| --- | --- | --- |
| Builder trong CI được phê duyệt | Đọc dependency/source riêng | Token đọc giới hạn hoặc SSH agent mount |
| Image registry pusher | Push artifact đã kiểm thử | Registry push credential scope theo repo |
| Docker Engine puller | Pull image | Registry pull auth riêng |
| API runtime | Gọi DB/API downstream | Runtime secret scope nhỏ, có rotation |
| Migration job | Thay schema khi release | Credential DDL riêng, không cấp cho API |
| Observability | Thu logs/metrics | Quyền xem phù hợp, không mặc định đọc secrets |

### 16.3 Thay secret mà không rebuild image

Một lợi ích lớn của việc **không nhúng secret vào image** là có thể dùng **cùng image digest** ở development/staging/production, mỗi môi trường cấp runtime credential riêng.

Khi rotate secret:

1. Cấp credential mới qua secret manager/file được bảo vệ.
2. Xác minh ứng dụng hỗ trợ reload/reconnect hoặc chuẩn bị restart có kiểm soát.
3. Chuyển workload sang credential mới, theo dõi auth errors.
4. Thu hồi credential cũ sau thời gian overlap theo chính sách.
5. Kiểm tra logs và audit; đảm bảo credential mới không bị in.
6. Ghi lại release/runtime config version mà **không lưu giá trị credential**.

Không thay secret bằng cách đổi `ENV API_TOKEN=...` trong Dockerfile rồi push image mới.

### 16.4 Credential đã từng nằm trong image: tag overwrite không đủ

Nếu secret đã vào một image layer và image đó từng được push, đổi tag `latest` sang image sạch **không xóa digest cũ khỏi mọi nơi**. Các bản sao có thể tồn tại trong registry, cache, máy developer, CI runner, mirror và backup.

Cần **thu hồi/rotate secret trước**, sau đó xử lý các artifact/bản sao theo chính sách và hạn chế quyền. Registry garbage collection/retention có quy tắc riêng; không tự khẳng định xóa tag đồng nghĩa xóa bytes ngay lập tức.

## 17. Incident response: khi secret đã bị lộ

### 17.1 Nhận diện các trường hợp

- Token xuất hiện ở `docker history` hoặc image config.
- Credential nằm trong filesystem layer/final image, dù source đã xóa.
- File `.env` hoặc private key bị commit vào Git.
- `docker build --build-arg ...` có secret xuất hiện trong logs, CI job hoặc provenance.
- `docker compose config` in password sau interpolation vào log PR.
- Ứng dụng in `Authorization` header hoặc database URL vào `docker logs`.
- Remote cache hoặc artifact chứa file xác thực được copy từ builder.
- Docker Engine/registry credentials có quyền quá rộng bị truy cập trái phép.

### 17.2 Quy trình 8 bước

1. **Dừng phát tán tiếp:** vô hiệu hóa đường log/debug hay pipeline đang tiếp tục in secret; giới hạn quyền xem artifact.
2. **Phân loại secret:** token, password, signing key, cloud credential; xác định quyền, phạm vi ảnh hưởng và hệ thống đã nhận nó.
3. **Revoke/rotate:** ưu tiên thu hồi credential còn hiệu lực; với khóa ký, đánh giá ảnh hưởng tới các chữ ký/artefacts đã phát hành.
4. **Kiểm kê bản sao:** Git history/forks, image digests, registries/mirrors, builder caches, CI logs/artifacts, developer machines và backup.
5. **Đánh giá truy cập:** audit registry pulls, CI downloads, cloud API calls và application auth events trong khoảng thời gian liên quan.
6. **Làm sạch và ngăn tái diễn:** bỏ secrets khỏi Dockerfile/source/build args/logging; thay bằng mounts/secret manager và thu hẹp quyền.
7. **Kiểm chứng sau sửa:** build lại artifact sạch, scan, test, rollout/rotation và xác nhận app hoạt động; có bằng chứng các đường leak đã đóng.
8. **Ghi incident và cải tiến policy:** review, retention, training, detection rules, các bước người chịu trách nhiệm và thời gian xử lý.

**Chỉ xóa log hoặc gỡ image tag không đủ nếu secret đã được ai đó xem/copy.** Phải đánh giá quyền thực và mức độ nghiêm trọng theo chính sách của tổ chức.

### 17.3 Khi không thể thu hồi credential ngay

Một số khóa/credential gắn nhiều ứng dụng và không thể rotate tức thì. Cần biện pháp tạm:

- Thu hẹp network/IP allowlist hoặc permission của credential nếu hệ thống hỗ trợ.
- Giới hạn rate/transaction scope, bật cảnh báo lạm dụng.
- Thiết kế thay credential có kiểm soát, chuẩn bị ứng dụng dùng hai khóa trong giai đoạn chuyển tiếp khi cần.
- Đảm bảo logging không ghi thêm giá trị.
- Ưu tiên thay dứt điểm, không coi biện pháp tạm là giải pháp lâu dài.

## 18. Những lỗi thường gặp và cách khắc phục

| Dấu hiệu / sai lầm | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `ARG PRIVATE_TOKEN` được dùng để login registry riêng | Nhầm build arg với secret transport | Đổi sang BuildKit secret mount hoặc credential helper phù hợp |
| `ENV PASSWORD=...` trong Dockerfile | Nhúng runtime credential vào image config | Gỡ khỏi image, rotate; cấp runtime secret riêng |
| `COPY . .` vô tình đưa `.env` vào image | Build context không được lọc | Tách secret khỏi source, `.dockerignore` và review COPY |
| `RUN rm .env` nhưng token vẫn lộ | File đã nằm trong image layer trước | Không COPY từ đầu; rebuild sạch và rotate credential |
| Multi-stage build nhưng cache vẫn chứa token | Builder stage/remote cache đã ghi file | Dùng mount, kiểm tra tool output và cache export |
| `RUN --mount=type=secret` vẫn leak | Build script echo/copy secret hoặc tool lưu config | Review RUN/log/filesystem, không ghi credential ra artifact |
| Build fail vì `required=true` | CLI không cấp đúng `--secret id=...` | Kiểm tra secret id/source trong kênh an toàn, không tắt guard |
| `npm ci` không truy cập private registry | Mount `.npmrc` sai path/user hoặc token thiếu scope | Chỉnh mount target, quyền, registry và CI secret scope |
| Clone Git private repo lỗi | SSH agent không có key/quyền hoặc host key chưa trust | Dùng SSH mount/agent và known_hosts đã xác minh |
| Pipeline không thể dùng secrets trên PR | Cơ chế cô lập PR chưa tin cậy | Đúng thiết kế; dùng fixture, không cấp production secret |
| CI in token vì `set -x` | Shell xtrace ghi expansion | Tắt tracing ở bước nhạy cảm; rotate nếu đã lộ |
| `curl -v` in Authorization | HTTP verbose debug | Dùng logging không chứa headers/secrets |
| `docker compose config` lộ env | In model đã nội suy | Dùng `config --quiet` khi chỉ validate |
| `docker inspect` lộ DB URL | Container environment chứa password | Hạn quyền Engine, chuyển sang file secret khi hỗ trợ |
| Secret file có mặt nhưng app báo thiếu | Sai mount path, permissions hoặc `*_FILE` không được app hỗ trợ | Kiểm tra path/scope/user; không in nội dung |
| Đổi nội dung file nhưng app vẫn dùng key cũ | App chỉ đọc khi khởi động/cache value | Thực hiện reload/restart có kiểm soát, test rotation |
| Container có log password sau exception | Serialize toàn bộ config/error URL | Redact tại ứng dụng, dùng logging allowlist |
| Image scan không thấy token nhưng CI log đã lộ | Hai bề mặt artifact/log khác nhau | Kiểm tra và bảo vệ cả log/cache/artifact |
| Bỏ tag image cũ nhưng secret vẫn bị lộ | Digest/layer/caches/backups còn | Rotate secret và xử lý bản sao theo retention/IR |
| `.dockerignore` có rồi nhưng secret trong Git | Ignore chỉ điều khiển context | Remove/rotate/history policy và secret scanning |
| Token nằm trong build provenance | Đã cấp token như build arg/parameter | Không đưa secret vào build parameter; dùng mounts và review metadata |
| App dùng token quản trị registry để đọc DB | Identity quá rộng, reuse credential | Tách build/registry/runtime identities, least privilege |
| Healthcheck echo connection string | Probe in config để debug | Thiết kế check không xuất credential |
| Secret mount dùng trong untrusted build script | Script có thể đọc secret và exfiltrate | Chỉ cấp secret cho build đã review/trusted runner |

### 18.1 Chuỗi chẩn đoán ngắn

Khi phát hiện dấu hiệu leak:

1. **Bề mặt nào?** Source, image, history, cache, attestation, CI log hay runtime log?
2. **Credential còn hiệu lực không?** Cần revoke/rotate trước khi tiếp tục phát hành.
3. **Ai có quyền xem?** Registry readers, CI log viewers, Docker Engine admins, Git readers.
4. **Nó đi vào từ đâu?** `ARG`, `ENV`, `COPY`, `RUN` script, env_file, stdout hoặc debug.
5. **Có những bản sao nào?** Digest cũ, remote cache, Git history, artifacts, screenshots.
6. **Cách cấp thay thế?** BuildKit mount hoặc runtime secret file/manager, quyền scope nhỏ.
7. **Cách kiểm chứng?** Static review, fixture lab, metadata/content scan, log assertions, rotation test.
8. **Làm sao ngăn tái diễn?** Policy CI, branch protection, scan, review, RBAC và audit.

## 19. Checklist bảo mật để review Dockerfile/Compose/CI

### Dockerfile và BuildKit

- [ ] Không có secret literal trong `ARG`, `ENV`, `LABEL`, `RUN` hoặc `CMD`.
- [ ] Không có `COPY/ADD` đưa `.env`, keys hoặc token vào layer.
- [ ] `.dockerignore` loại đúng những file nhạy cảm khỏi build context.
- [ ] Build-only credentials được cấp bằng BuildKit secret mount hoặc SSH mount phù hợp.
- [ ] Các `RUN` có secret mount không in/copy/serialize credential.
- [ ] Package manager không lưu authentication config vào output layer/cache được export.
- [ ] Multi-stage chỉ đưa artifact không chứa bí mật sang final stage.
- [ ] Build không dùng untrusted Dockerfile/script cùng quyền secret production.
- [ ] Image config/history/provenance được kiểm tra theo chính sách.
- [ ] Build cache, registry mirror và builder trust được quản trị rõ.

### Docker Compose và runtime

- [ ] Docker image dùng lại được giữa các môi trường mà không nhúng DB password.
- [ ] Runtime secrets được cấp cho **đúng service**, không gắn vào mọi container.
- [ ] File secrets ở host được bảo vệ, không commit vào Git/CI artifact.
- [ ] Ứng dụng/entrypoint thực sự hỗ trợ `*_FILE` nếu dùng.
- [ ] Không dùng `docker compose config` đầy đủ trong job có credential.
- [ ] Không in environment, secret path content hoặc raw inspect lên kênh công khai.
- [ ] Có nguyên tắc least privilege với Docker Engine, registry và DB.
- [ ] Có runbook rotation/reload và audit credential.
- [ ] Healthchecks, command arguments và startup logs không tiết lộ secret.

### CI/CD và incident response

- [ ] PR không tin cậy không nhận secrets production.
- [ ] Không bật shell tracing, in full env hoặc verbose HTTP headers khi có token.
- [ ] Secret được cấp ngắn hạn và scope tối thiểu theo job.
- [ ] Build logs/artifacts và remote cache có policy quyền/retention.
- [ ] Scan source, image metadata/filesystem và artifacts bằng cách phù hợp.
- [ ] Có cơ chế cảnh báo phát hiện secret bị commit hoặc lộ trong logs.
- [ ] Pipeline chỉ công bố PASS/FAIL hoặc metadata allowlist khi cần.
- [ ] Khi leak, có đường revoke/rotate, kiểm kê bản sao và kiểm tra audit.
- [ ] Việc gỡ tag hoặc xóa log không bị coi là thay thế rotation.
- [ ] Có kiểm thử rotation mà không phải rebuild image.

## 20. Câu hỏi tự kiểm tra

1. **Vì sao không đặt DB password vào Dockerfile `ENV`?** Vì giá trị tồn tại trong image config và có thể được phân phối tới mọi nơi image được chia sẻ.
2. **`ARG` không tự tồn tại ở runtime có nghĩa nó an toàn cho token?** Không; build metadata, logs, history/provenance và command usage vẫn có thể lộ.
3. **Vì sao `COPY .env` rồi `RUN rm .env` vẫn nguy hiểm?** Secret có thể đã nằm trong layer trước.
4. **Multi-stage build có thay thế BuildKit secret mount không?** Không; nó giảm artifact runtime nhưng không tự bảo vệ build args/log/cache.
5. **BuildKit secret mount giải quyết điều gì?** Cấp bí mật tạm trong phạm vi `RUN` mà không tự commit file mount vào image layer.
6. **Secret mount có bảo vệ khi Dockerfile độc hại cố tình in token?** Không; script được cấp mount có thể đọc/exfiltrate.
7. **`required=true` giúp gì?** Bước build fail rõ khi thiếu secret cần thiết.
8. **Nên dùng `--build-arg TOKEN=...` hay `--secret id=...` cho private dependency?** Secret mount.
9. **Vì sao cần `.dockerignore` dù đã dùng secret mounts?** Để tránh vô tình gửi/copy file nhạy cảm từ build context.
10. **`.dockerignore` có xóa credential đã commit vào Git không?** Không.
11. **Tại sao không được copy `.npmrc` từ builder sang final stage?** Nó có thể chứa registry token.
12. **`RUN --mount=type=ssh` khác secret mount như thế nào?** Nó cấp khả năng dùng SSH agent/SSH authentication theo mô hình hỗ trợ, thay vì sao chép private key.
13. **Vì sao vẫn cần xác minh SSH host key?** Để giảm rủi ro kết nối tới host giả mạo.
14. **Secret ở BuildKit mount có nên dùng trong untrusted PR build?** Không; code/script có thể cố tình đọc và gửi nó đi.
15. **Tại sao `set -x` là nguy cơ?** Shell tracing có thể in lệnh cùng giá trị biến đã được expand.
16. **`docker compose config --quiet` giúp gì?** Kiểm tra model mà không in full resolved config trên đường thành công.
17. **`docker compose config --quiet` có đảm bảo runtime secret an toàn không?** Không, nó chỉ giảm bề mặt output của bước config.
18. **Environment runtime có an toàn tuyệt đối không?** Không; chủ thể có quyền Engine/process phù hợp có thể quan sát.
19. **`POSTGRES_PASSWORD_FILE` có hoạt động với mọi image?** Không; entrypoint/ứng dụng phải hỗ trợ.
20. **Compose local secrets có tự động là kho lưu trữ mã hóa không?** Không; còn phụ thuộc file mounts, host/backend và quyền.
21. **Vì sao cần giới hạn quyền Docker socket?** Chủ thể điều khiển Engine có quyền mạnh để xem/thao tác containers và mounts.
22. **Build token và production DB password có nên là cùng credential?** Không; cần tách identity, scope và vòng đời.
23. **Vì sao không nên in `docker inspect` đầy đủ vào issue?** Environment và metadata có thể mang secret.
24. **Nếu logs được hệ thống CI mask token, có thể thoải mái in env không?** Không; masking có thể không bao phủ mọi dạng/artefact.
25. **Một token đã leak vào registry nhưng tag bị xóa đã hết nguy cơ chưa?** Chưa; digest/layer/cache/bản sao có thể còn, cần revoke/rotate.
26. **Có cần build image mới mỗi lần đổi DB password không?** Không nếu runtime secret được cấp riêng và app hỗ trợ refresh/restart.
27. **Secret mount có tự xóa file credential do package manager tạo ra không?** Không; output do tool tạo phải được kiểm soát riêng.
28. **Tại sao lưu secret vào URL là nguy hiểm?** Có thể lộ qua argv, logs, error messages, history hoặc tracing.
29. **Khi phát hiện leak, nên ưu tiên xóa log hay rotate credential?** Cần ngăn phát tán và revoke/rotate theo ưu tiên rủi ro; chỉ xóa log là chưa đủ.
30. **Làm sao chứng minh lab an toàn mà không dùng token thật?** Dùng fixture giả, kiểm tra mount/exit code và review outputs không in secret.
31. **Vì sao image provenance vẫn nên được duy trì?** Nó hỗ trợ traceability; bí mật nên được loại khỏi build parameters thay vì tắt toàn bộ tính năng.
32. **Bài học chính của việc tách build-time và runtime secrets là gì?** Mỗi secret chỉ xuất hiện ở giai đoạn/service cần nó, không được đóng gói vào artifact phân phối.
33. **Có nên coi image scan sạch là đủ để chứng minh không leak?** Không; còn logs, cache, Git history, CI artifacts và runtime environment.
34. **Tại sao logs cần allowlist?** Vì lọc một vài field tên PASSWORD không ngăn token ở URL, headers hoặc đối tượng khác.
35. **Quy trình tốt khi phát hành image dùng private dependencies?** Review source/Dockerfile, cấp token đọc ngắn hạn qua BuildKit mount, build/test/scan, kiểm tra artifact/log rồi push digest đã duyệt.

**Ghi nhớ:** **Image là artifact có thể bị sao chép, nên không được dùng như kho chứa secrets.** Đừng đưa credential vào `ARG`/`ENV`, `COPY` rồi xóa hoặc command-line/logs; multi-stage và `.dockerignore` hữu ích nhưng không thay cơ chế cấp bí mật. Dùng **BuildKit `--mount=type=secret`/`--mount=type=ssh` cho build-time**, và **Compose runtime secrets hoặc secret manager** cho tiến trình chạy. Luôn giới hạn quyền, không cấp credential cho build code không tin cậy, không in secret qua CI/healthcheck/app logs, kiểm tra image/cache/metadata và chuẩn bị **rotation/revocation** nếu có rò rỉ. Mục tiêu là **đúng secret, đúng giai đoạn, đúng service, đúng quyền, không trở thành artifact hoặc log có vòng đời không kiểm soát**.

