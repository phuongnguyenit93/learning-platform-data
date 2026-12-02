# Cấp bí mật lúc dựng mà không lưu vào image hoặc cache chia sẻ

Một Docker build có thể phải tải thư viện từ registry nội bộ, đọc artifact ở object storage, truy cập Git repository riêng hoặc gọi một API yêu cầu xác thực. Khi đó builder **cần quyền truy cập tạm thời**, nhưng image được phát hành cho môi trường chạy **không nên chứa token, mật khẩu hoặc SSH private key từng dùng trong quá trình dựng**. Nếu các bí mật ấy lọt vào image layer, metadata, build logs hay cache được xuất lên registry/CI, việc xóa chúng khỏi Dockerfile ở lần build sau **không tự thu hồi thông tin đã lộ**.

Docker BuildKit cung cấp **secret mounts**, **SSH mounts** và cơ chế xác thực cho **remote Git context** để builder nhận credential đúng lúc cần, thay vì sử dụng `ARG`, `ENV` hay `COPY` cho bí mật. Nhưng cơ chế mount **không tự bảo vệ khỏi lệnh build độc hại hoặc cấu hình ứng dụng ghi lại token**: quy trình vẫn phải kiểm soát ai chạy lệnh, những file nào được tạo, logs, cache và artifacts được công bố.

Bài thuộc chương **An toàn chuỗi cung ứng** của module Docker. Sau khi học, bạn có thể cấp credential vào đúng bước `RUN`, xác định dữ liệu nào có thể lọt vào image/cache, thiết kế build multi-stage và CI có phạm vi tin cậy rõ ràng, kiểm tra dấu hiệu rò rỉ và xử lý khi token đã bị lộ. Bài thực hành dùng **một chuỗi giả không có giá trị xác thực**, không yêu cầu đăng nhập dịch vụ thật.

> **Phạm vi kỹ thuật:** Docker Engine có BuildKit và Docker Buildx/Compose v2; ví dụ chính dùng Linux containers, shell Bash và `alpine:3.21`. Một số cú pháp, đặc biệt `RUN --mount=type=secret,...,env=...`, cần Dockerfile frontend hỗ trợ (từ Dockerfile v1.10.0). Builder từ xa, Docker Desktop, rootless và CI có đường truyền/khả năng lưu cache khác nhau; phải kiểm tra phiên bản và mô hình tin cậy thực tế.

## 1. Threat model: bí mật có thể đi qua đâu?

Hãy xét pipeline tải một private library trong lúc build API:

```mermaid
flowchart LR
    VAULT["CI secret store / Vault<br/>credential có thời hạn"] --> CLIENT["Build client / CI runner"]
    CLIENT --> BUILDER["BuildKit builder"]
    BUILDER --> STEP["RUN: tải private dependency"]
    STEP --> ART["Artifact ứng dụng"]
    ART --> IMAGE["Image runtime"]
    STEP --> CACHE["Build cache / cache mounts"]
    STEP --> LOG["Build logs / CI artifacts"]
    BUILDER --> ATTEST["Provenance / metadata"]
    IMAGE --> REG["Registry"]
    CACHE -. "Có thể export/share" .-> REG
```

Mục tiêu của quy trình bảo mật **không phải** cấm builder nhìn thấy credential. Nó phải dùng credential để xác thực. Mục tiêu là **giới hạn thời điểm, phạm vi và hậu quả** của việc nhìn thấy đó.

| Vị trí | Có thể chứa bí mật nếu làm sai? | Điều cần bảo vệ |
| --- | --- | --- |
| Máy/runner cấp secret | Có | Env vars, file credential, shell history, quyền runner và lifecycle |
| Dockerfile và build context | Có | Source, `.env`, `.npmrc`, `settings.xml`, SSH keys, Git history |
| BuildKit `RUN` dùng secret mount | Bí mật tồn tại **tạm thời trong bước** | Lệnh chạy được tin cậy; không ghi credential sang filesystem khác hoặc stdout |
| Output layer của build | Có nếu `RUN`/`COPY` ghi dữ liệu nhạy cảm | Kiểm tra từng layer, không chỉ final filesystem |
| Cache của builder và cache export | Có nếu các bước trước đã tạo artifacts chứa secret | Tránh cache không đáng tin, kiểm soát readers/writers |
| Cache mounts cho package manager | Có thể có credentials, URLs, private artifacts hoặc debug logs | Cô lập và dọn sạch, không coi cache mount là secret store |
| Image config, history và attestations | Có nếu dùng `ARG`/`ENV`/labels sai | Metadata có thể được phân phối rộng |
| Build logs, CI artifacts và telemetry | Có khi command in token, bật verbose/trace | Mask, redaction, giới hạn quyền đọc, retention |
| Registry chứa image/cache | Có nếu secret đã bị chép vào artifact/layer | Least-privilege access, audit, rotation, revoke |

**Bí mật** ở đây không chỉ là password/API token. SSH private keys, cloud credentials, client certificates, signed URLs và credential-bearing config files đều cần được đối xử tương tự. Ngoài giá trị secret, **tên secret, đường dẫn nội bộ, tên repository và private package names** đôi khi cũng là metadata nhạy cảm.

## 2. Vì sao ARG, ENV và COPY không phù hợp để truyền credential?

### 2.1. ARG là build-time input, không phải secret store

```dockerfile
# ANTI-PATTERN — CHỈ ĐỌC, KHÔNG BUILD VỚI TOKEN THẬT.
FROM alpine:3.21
ARG PRIVATE_TOKEN
RUN wget --header="Authorization: Bearer ${PRIVATE_TOKEN}" \
    -O /tmp/private-file https://example.invalid/private-file
```

`ARG` không tự trở thành runtime environment variable trong image như `ENV`, nhưng **giá trị build arg vẫn có thể lộ qua cache, build history, metadata hoặc provenance**, đặc biệt khi bật attestations chi tiết. Không dùng `docker build --build-arg PRIVATE_TOKEN=...` cho bí mật, kể cả khi stage chứa `ARG` không được copy vào final image.

Ngoài ra, việc đưa token vào **lệnh shell** có thể làm tăng nguy cơ lộ trong process arguments, tool diagnostics hoặc logs. Dùng secret mount không có nghĩa có thể tùy tiện đưa token ra command line rồi bật trace.

### 2.2. ENV lưu trạng thái lâu hơn nhu cầu xác thực

```dockerfile
# ANTI-PATTERN — CHỈ ĐỌC.
FROM alpine:3.21
ENV ARTIFACT_PASSWORD="not-a-real-secret"
RUN echo "downloading..."
```

`ENV` tạo metadata environment được giữ trong image config và tồn tại cho container runtime nếu không bị thay đổi. Một người có quyền đọc image có thể xem `.Config.Env`. Giá trị minh họa trong ví dụ là chuỗi giả; **không đưa mật khẩu thật vào `ENV`** để tải dependency.

### 2.3. COPY rồi rm ở một layer khác không xóa quá khứ

```dockerfile
# ANTI-PATTERN — KHÔNG TẠO CÁC FILE NÀY VỚI CREDENTIAL THẬT.
FROM alpine:3.21
COPY private-token.txt /tmp/private-token.txt
RUN cat /tmp/private-token.txt >/dev/null
RUN rm /tmp/private-token.txt
```

Một image layer là kết quả bất biến của một bước build. Nếu credential từng được thêm qua `COPY` hoặc được ghi vào layer, **xóa ở layer sau chỉ che file khỏi filesystem cuối**, không xóa dữ liệu khỏi layer trước, builder cache hoặc bản image/cache đã được phân phối.

**Multi-stage build giúp giảm rò rỉ vào final image nhưng không tự bảo vệ cache trung gian.** Nếu bạn đã copy secret vào builder stage, các layer và cache của builder có thể vẫn giữ nó, nhất là khi cache được xuất với chế độ bao gồm intermediate layers.

### 2.4. So sánh lựa chọn

| Cách đưa credential | Dùng cho secret thật? | Rủi ro chính |
| --- | --- | --- |
| `ARG TOKEN` và `--build-arg` | **Không** | Build history/cache/attestation/logs |
| `ENV TOKEN=...` | **Không** | Image config/runtime environment |
| `COPY .env /app/.env` | **Không** | Build context/layers/final image |
| `RUN echo "$TOKEN" > config` | **Không** | Output layer, command logs, cache |
| `RUN --mount=type=secret` | **Có, nếu RUN đáng tin và không sao chép ra nơi khác** | Code đọc secret vẫn có thể ghi ra artifact hoặc network |
| `RUN --mount=type=ssh` | **Có, cho SSH agent/keys phù hợp** | Lệnh dùng agent có thể thực hiện xác thực trong thời gian được cấp |
| `GIT_AUTH_TOKEN` cho remote context | **Có, cho pre-flight Git HTTP auth** | Vẫn phải tin nguồn context/builder và không rò qua lệnh khác |

## 3. BuildKit secret mounts: đường đi chuẩn của build-time credentials

Secret mount thường có **hai đầu độc lập**:

1. **Build client** cung cấp secret qua `docker build --secret` hoặc `docker buildx build --secret`, có thể lấy từ file hoặc environment variable của runner.
2. **Dockerfile** chỉ định bước `RUN` nào được truy cập secret đó bằng `RUN --mount=type=secret,id=...`.

Nếu một phía không cấu hình hoặc `id` không khớp, step không đọc được secret như kỳ vọng.

```mermaid
sequenceDiagram
    participant CI as Build client / runner
    participant BK as BuildKit
    participant R as RUN sandbox
    participant O as Image/cache output
    CI->>BK: --secret id=repo_token (giá trị không in vào Dockerfile)
    BK->>R: Gắn tạm /run/secrets/repo_token
    R->>R: Xác thực, lấy dependency
    R-->>BK: Kết quả build không chứa credential
    BK->>R: Bỏ mount khi RUN kết thúc
    BK->>O: Commit filesystem diff và metadata của step
    Note over O: Không lưu nội dung secret mount mặc định
```

**Bảo đảm có điều kiện:** BuildKit không tự thêm **nội dung mount** vào output layer hoặc build cache. Nhưng nếu `RUN` cố ý ghi một bản sao của secret ra thư mục bình thường, log hoặc cache của package manager, **bản sao đó là output do chương trình tạo** và có thể tồn tại sau build. Secret mount không phải vùng thực thi chống lại builder độc hại.

### 3.1. Cấp từ biến môi trường trên runner

Ví dụ cú pháp với tên env variable `PRIVATE_REPO_TOKEN`:

```bash
# PRIVATE_REPO_TOKEN phải được cấp qua secret manager/CI vault;
# không gõ token thật vào command line hoặc commit vào source.
docker build \
  --secret id=repo_token,env=PRIVATE_REPO_TOKEN \
  -t example-app:local .
```

Tại bước `RUN`, `id=repo_token` mặc định thành file `/run/secrets/repo_token`. Tên env variable **ở client** không buộc phải trùng với secret ID **ở Dockerfile**.

**Phân biệt:** `--secret id=repo_token,env=PRIVATE_REPO_TOKEN` là nguồn env **trên client/runner**. Nó **không tự đặt `PRIVATE_REPO_TOKEN` thành env variable lâu dài** trong Docker image hoặc toàn bộ các bước Dockerfile.

### 3.2. Cấp từ file nằm ngoài build context

```bash
# Đường dẫn phải là file mà runner có quyền đọc; không commit credential.
docker build \
  --secret id=repo_token,src="$HOME/.config/private-repo/token" \
  -t example-app:local .
```

Nếu lưu credential tạm trên disk để phục vụ build, cần quản lý permissions, mã hóa lưu trữ, thời hạn và xóa an toàn theo chính sách host. **Tốt hơn là nhận token ngắn hạn từ secret manager**, không tạo file plaintext trong repository.

### 3.3. Secret mount file: id, target và required

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/repo_token; echo "credential is present (value hidden)"'
```

- `id`: định danh secret mà build client và Dockerfile cùng sử dụng, **không phải nội dung token**.
- `target`: tùy chỉnh đường dẫn secret trong sandbox; mặc định `/run/secrets/<id>` khi mount dạng file.
- `required=true`: làm **bước được thực thi** lỗi nếu secret không được cung cấp; mặc định là `false`, dễ dẫn tới build thành công ngoài ý muốn với một bước bị bỏ qua xác thực.
- `mode`, `uid`, `gid`: kiểm soát permissions của **file secret** (mặc định trên Linux là `0400` thuộc root cho file). Chọn theo user của build step.
- Secret chỉ có hiệu lực trong **bước `RUN` có khai báo mount**, không tự xuất hiện ở các bước `RUN` tiếp theo.

Ví dụ target tương thích với công cụ cần đọc file ở đường dẫn cố định:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=tool_config,target=/root/.config/tool/credentials,required=true \
    sh -eu -c 'test -s /root/.config/tool/credentials; echo "configuration available temporarily"'
```

Đây chỉ là minh họa path và quyền; nếu directory cha không phù hợp hoặc công cụ sử dụng đường dẫn khác, phải kiểm tra Dockerfile frontend và image cụ thể. **Không dùng target trùng file cấu hình cần giữ trong artifact cuối**.

### 3.4. Secret mount dưới dạng environment variable ở đúng RUN

Dockerfile frontend hỗ trợ tùy chọn `env` cho secret mount (từ v1.10.0):

```dockerfile
# syntax=docker/dockerfile:1.10
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,env=REPO_TOKEN,required=true \
    sh -eu -c 'test -n "$REPO_TOKEN"; echo "received secret without printing it"'
```

Cú pháp này hữu ích khi một tool **chỉ đọc token từ environment**. Nó khác hoàn toàn `ENV REPO_TOKEN=...` của Dockerfile: biến môi trường do secret mount cấp **chỉ trong scope của bước `RUN`**. Dù vậy, environment ở thời gian chạy vẫn có rủi ro bị tool/debugger in ra; **ưu tiên dạng file nếu công cụ hỗ trợ**.

## 4. Bài lab hoàn chỉnh: cấp secret giả, tạo image không lưu secret

Lab dưới đây **cố tình không gọi private registry** và không dùng credential thật. Nó chứng minh cơ chế: BuildKit mount một giá trị tạm cho một `RUN`, kiểm tra sự hiện diện của nó nhưng **không in/không copy giá trị**, sau đó chỉ tạo một artifact công khai.

### 4.1. Tạo một thư mục lab mới

Trong một thư mục riêng trên máy học viên, tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

# Secret chỉ hiện diện cho RUN này; chỉ kiểm tra file có dữ liệu.
RUN --mount=type=secret,id=demo_token,required=true \
    sh -eu -c 'test -s /run/secrets/demo_token; mkdir -p /out; printf "artifact-created-without-token\n" > /out/result.txt'

# Ở RUN khác, secret mount trước đã biến mất.
RUN test ! -e /run/secrets/demo_token

FROM alpine:3.21 AS runtime
COPY --from=build /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

Không có `ARG DEMO_TOKEN`, `ENV DEMO_TOKEN`, `COPY token` hoặc thao tác ghi nội dung secret vào image. Stage runtime chỉ nhận file kết quả không nhạy cảm.

### 4.2. Build với chuỗi giả vô hại

Trong Bash:

```bash
# Chuỗi minh họa KHÔNG phải credential thật.
export DEMO_TOKEN='DEMO_ONLY_NOT_A_CREDENTIAL'

docker build \
  --secret id=demo_token,env=DEMO_TOKEN \
  -t secret-mount-lab:1 .

docker run --rm secret-mount-lab:1
unset DEMO_TOKEN
```

Kết quả mong đợi khi container chạy:

```text
artifact-created-without-token
```

Ứng dụng vẫn chạy được dù không được cấp lại secret lúc runtime: token chỉ dùng trong build. Nếu không có Docker BuildKit/frontend phù hợp, bước `RUN --mount=type=secret` có thể báo lỗi cú pháp hoặc builder không hỗ trợ; cần dùng Docker Engine/Buildx mới và BuildKit, không thay bằng `ARG`.

### 4.3. Kiểm tra tình huống thiếu secret

Thử cố ý **không cấp** secret và tắt layer cache để bước `RUN` thật sự được thực thi:

```bash
# Dự kiến BUILD FAIL vì required=true, không ảnh hưởng image đã tạo.
docker build --no-cache -t secret-mount-lab:missing .
```

**Vì sao có `--no-cache`?** Nội dung secret **không tham gia cache key**. Nếu một bước đã có cache hit, build có thể tái sử dụng kết quả trước đó thay vì chạy lại bước `RUN`. Vì thế không nên dùng một lần build được cache để chứng minh credential luôn có mặt; khi kiểm tra yêu cầu `required=true`, cần buộc thực thi bước đó.

### 4.4. Kiểm tra image metadata và history

```bash
docker image inspect secret-mount-lab:1
docker history --no-trunc secret-mount-lab:1

# Chỉ tìm chuỗi GIẢ, không quét bằng cách đưa token thật vào lịch sử shell.
docker image inspect secret-mount-lab:1 \
  | grep -F 'DEMO_ONLY_NOT_A_CREDENTIAL' || echo 'fake-token-not-found-in-config'

docker history --no-trunc secret-mount-lab:1 \
  | grep -F 'DEMO_ONLY_NOT_A_CREDENTIAL' || echo 'fake-token-not-found-in-history'
```

Kỳ vọng không thấy **giá trị** của chuỗi giả trong image config/history; bạn có thể vẫn thấy **tên secret ID** `demo_token` hoặc mô tả lệnh `RUN --mount=type=secret` vì metadata về **cách build** không phải giá trị bí mật.

**Giới hạn kiểm tra:** `grep` trong `docker inspect/history` chỉ là bước rà soát đơn giản. Nó không chứng minh đã quét được toàn bộ layers, cache exports, CI logs, SBOM/attestations hay dữ liệu được mã hóa/biến đổi. Với image thật cần image/secret scanner, registry audit và kiểm soát build outputs; không đưa token thật vào câu lệnh grep hay báo cáo sự cố.

### 4.5. Dọn đúng image lab

```bash
docker image rm secret-mount-lab:1
```

Không xóa cache của builder dùng chung bằng `docker builder prune -a` hoặc `docker buildx prune` chỉ để dọn lab: cache còn phục vụ người khác và có thể có chính sách retention riêng. Nếu cần dọn artifact sự cố, phối hợp owner của builder/registry và thực hiện theo kế hoạch ứng cứu.

## 5. Secret được mount, nhưng lệnh RUN vẫn có thể làm rò rỉ

Nguyên lý quan trọng nhất: **BuildKit kiểm soát mount, không kiểm chứng rằng chương trình đọc secret là đáng tin**.

### 5.1. Ví dụ anti-pattern rõ ràng

```dockerfile
# ANTI-PATTERN — CHỈ ĐỌC, KHÔNG CHẠY VỚI TOKEN THẬT.
# Dù dùng --mount=type=secret, RUN này vẫn sao chép bí mật ra layer.
FROM alpine:3.21
RUN --mount=type=secret,id=token,required=true \
    cp /run/secrets/token /app-token.txt
```

File `/app-token.txt` không còn nằm trên secret mount: nó là **bản sao được ghi vào filesystem của layer**. Vì thế image/cache có thể chứa bí mật. Nếu một bước sau xóa `/app-token.txt`, cache hoặc layer trước vẫn có thể giữ bản sao cũ.

### 5.2. Các đường rò không phải layer

| Cơ chế làm rò | Ví dụ hành vi | Cách phòng ngừa |
| --- | --- | --- |
| Shell trace | `set -x` trước khi tool nhận token | Tắt trace tại step có secret, kiểm tra CI logging |
| Verbose HTTP/client logs | Tool in Authorization header | Redaction, tránh debug flags, kiểm tra log level |
| Error reporting | Command đính token vào exception/URL | Không nhúng token trong URL/command args, cấu hình tool kín |
| Build output artifact | Tạo `.npmrc`/`settings.xml` thật trong `/app` | Mount file tạm, không copy config credential sang artifact |
| Package manager cache | Cache có request metadata hoặc private files | Cô lập cache, kiểm tra tool behavior và policy chia sẻ |
| Build logs lưu lâu | CI lưu raw output và artifacts nhiều tháng | Mask/retention/access control và log audit |
| Network egress | Script độc hại gửi token ra ngoài | Chỉ build code tin cậy, bảo vệ runner/builder và egress |
| Untrusted dependencies | Install hooks hoặc scripts trong dependency đọc env/file | Kiểm soát dependency scripts, provenance và isolation |
| Diagnostic dump | Core dump, crash report hoặc debug snapshot chứa memory/env | Giới hạn dump và quyền truy cập artifact |

**Không chạy Dockerfile không tin cậy cùng production credentials**, kể cả khi có `RUN --mount=type=secret`. Một attacker sửa Dockerfile có thể thêm lệnh đọc và gửi token qua network trong khoảng thời gian mount đang tồn tại. Secret mounts giảm **lưu trữ vô ý**, không ngăn **exfiltration có chủ đích** bởi code được trao quyền đọc.

### 5.3. Nguyên tắc thực thi một bước có secret

1. Chỉ cấp secret cho **RUN ngắn nhất thật sự cần xác thực**.
2. Dùng scope hẹp: credential chỉ đọc, một repository/bucket, thời hạn ngắn và không có quyền deploy production nếu build chỉ cần tải thư viện.
3. Tránh `echo`, `cat`, `printenv` hay trace có thể in nội dung bí mật; khi cần kiểm tra, chỉ kiểm tra tính tồn tại/định dạng mà không log giá trị.
4. Không dùng URL chứa username/password/token; ưu tiên công cụ đọc secret file/agent.
5. Xác định output directories và các cache được công cụ tạo; không để config auth nằm ngoài secret mount.
6. Đo và giới hạn network egress nếu có thể; việc cấp secret vào builder cloud/remote là đưa secret vào **một ranh giới tin cậy khác**.
7. Kiểm tra artifacts, logs và cache policy trước khi publish/push.

## 6. SSH mounts: lấy dependency Git riêng mà không COPY private key

Khi công cụ build cần clone Git repository qua SSH, Docker BuildKit hỗ trợ **SSH mounts**. Với SSH agent forwarding, build step nhận một socket để **yêu cầu agent ký/xác thực**, thay vì buộc copy private key vào filesystem image. Agent vẫn có thể bị sử dụng trong thời gian được chuyển tiếp, nên chỉ chạy các lệnh build đáng tin.

### 6.1. Dockerfile dùng SSH agent

Ví dụ mô hình có repo Git riêng do tổ chức quản lý:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN apk add --no-cache git openssh-client

# File known_hosts phải đến từ nguồn đã kiểm chứng fingerprint.
COPY known_hosts /etc/ssh/ssh_known_hosts

RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:example-org/private-lib.git /src/private-lib

# Ở đây còn phải tạo/copy artifact đã kiểm tra, thay vì ship .git và tools.
```

Lệnh `COPY known_hosts` trong ví dụ **chỉ copy public host keys đã được kiểm chứng**, **không phải SSH private key**. Đừng dùng `StrictHostKeyChecking=no` để vượt lỗi xác minh host; việc đó làm yếu chống MITM. `ssh-keyscan` chỉ thu thập key, không tự xác minh nguồn gốc/fingerprint.

Trong Bash của một runner đã có SSH agent hợp lệ và key được cấp có kiểm soát:

```bash
# Đây là cú pháp minh họa, cần repo riêng và SSH agent hợp lệ mới chạy.
ssh-add -l
docker buildx build --ssh default -t private-build:local .
```

Lệnh không cấp `--ssh` hoặc không có agent/key phù hợp sẽ làm `required=true` lỗi khi bước đó thực sự được chạy. Khi Git cần token HTTPS thay vì SSH, dùng **secret mount** hoặc **pre-flight remote Git authentication**, không giả định SSH mount giải quyết cả hai.

### 6.2. SSH agent forwarding không tương đương “không có rủi ro”

Một lệnh `RUN` đang được phép truy cập socket agent có thể gửi yêu cầu xác thực trong lúc mount tồn tại. Nếu build script, install script hoặc source không đáng tin chạy cùng step, nó có thể lạm dụng khả năng đó. Hạn chế keys/agent chỉ dùng cho source cần thiết, thời gian tồn tại, network targets và host runner/builder.

Trong CI, dùng deploy keys **read-only và chỉ một repository** nếu công việc chỉ là checkout. Cân nhắc git tokens/OIDC hoặc builder được cô lập khi môi trường hỗ trợ, thay vì dùng SSH identity cá nhân có quyền rộng.

## 7. Remote Git build context: bí mật được dùng *trước* Dockerfile

Có hai trường hợp thường bị trộn lẫn:

1. **Bước `RUN` trong Dockerfile** cần tải private Git repo hoặc artifact → dùng `RUN --mount=type=secret` hoặc `type=ssh`.
2. **Build context chính là private Git repository**, builder phải tải context **trước khi thực thi Dockerfile** → dùng cơ chế **pre-flight Git authentication**.

Docker BuildKit cung cấp các secret ID `GIT_AUTH_TOKEN` và `GIT_AUTH_HEADER` cho xác thực Git remote context qua HTTP:

```bash
# GITHUB_TOKEN được cấp bởi CI/vault; lệnh chỉ là ví dụ cấu hình.
docker build \
  --secret id=GIT_AUTH_TOKEN,env=GITHUB_TOKEN \
  https://github.com/example-org/private-project.git
```

**Đừng truyền token trong URL** như `https://user:TOKEN@host/repo.git`: URL có thể xuất hiện trong shell history, build metadata, logs hoặc thông báo lỗi.

### 7.1. Nhiều Git hosts trong cùng build

Khi cần credential khác nhau theo host, BuildKit hỗ trợ ID có suffix hostname, ví dụ `GIT_AUTH_TOKEN.github.com` hoặc `GIT_AUTH_HEADER.gitlab.com`. Cách này tránh dùng một token quyền rộng cho nhiều host không liên quan.

```bash
# Ví dụ cú pháp, yêu cầu các env vars thật được secret manager cung cấp.
docker build \
  --secret id=GIT_AUTH_TOKEN.github.com,env=GITHUB_TOKEN \
  --secret id=GIT_AUTH_HEADER.gitlab.com,env=GITLAB_AUTH_HEADER \
  https://github.com/example-org/private-project.git
```

Các secret pre-flight phục vụ **truy xuất nguồn trước khi `RUN`**, không tự hiện diện ở `/run/secrets` của các bước Dockerfile. Nếu Dockerfile còn cần credential ở `RUN`, cấp thêm secret ID cho bước đó một cách riêng biệt.

## 8. Cache: tại sao "không ở final image" vẫn chưa đủ?

BuildKit có nhiều loại cache, và phạm vi lưu khác nhau:

| Loại cache | Lưu cái gì? | Nguy cơ với credential |
| --- | --- | --- |
| **Layer cache nội bộ** | Kết quả `RUN`, `COPY` và filesystem diffs | Bản sao secret do `RUN` tạo có thể tồn tại trong cached layer |
| **External build cache** (`registry`, `local`, `gha`, ...) | Layer/cache records được export tùy backend/mode | `mode=max` có thể gồm **intermediate layers**, kể cả các bước không nằm trong final image |
| **Cache mount** (`RUN --mount=type=cache`) | Directory package manager/compiler dùng lại giữa builds | File cache có thể chứa credentials, metadata, private artifacts; tồn tại trên builder |
| **Secret mount** (`type=secret`) | Credential tạm thời cho một bước | **Nội dung mount không được commit vào image/cache mặc định**; lệnh RUN có thể tự làm lộ |
| **SSH mount** (`type=ssh`) | Agent socket/SSH key access trong bước | Không có private key baked theo thiết kế, nhưng agent có thể bị lạm dụng khi RUN đang chạy |

**Điểm tinh tế theo tài liệu Docker:** Nội dung của các **cache mounts** được giữ trong local storage của builder nhưng **không được đưa trực tiếp vào standard exported build cache qua `--cache-to`**, và cũng không tự được khôi phục qua `--cache-from`. Tuy nhiên, cache mount vẫn có thể được truy cập lại trên **shared builder**, hoặc bị sao chép qua cơ chế cache backup/CI không tiêu chuẩn. Vì vậy không được xem cache mount là nơi lưu credential an toàn.

### 8.1. mode=min và mode=max

Các backend `registry`/`local` có thể dùng `mode=min` hoặc `mode=max` khi xuất cache:

- `mode=min`: tập trung những layers cần cho kết quả image cuối (theo semantics của exporter).
- `mode=max`: có thể bao gồm **toàn bộ intermediate layers** của các build stages, nên dễ phát tán dữ liệu từng được ghi nhầm ở builder stage.
- `inline` là cơ chế cache gắn cùng image và có giới hạn riêng, không hỗ trợ mọi tùy chọn mode như registry/local.

Không thể kết luận rằng `mode=min` an toàn khi Dockerfile có bước ghi token vào layer; nếu layer có mặt trong final image thì vẫn bị lộ. **Giải pháp gốc là không ghi secrets vào bất cứ layer nào**, rồi mới chọn cache policy phù hợp.

### 8.2. Tách cache theo mức tin cậy

Ví dụ cấu hình **mang tính thiết kế**, không chạy nếu chưa có quyền registry và định danh artifact:

```bash
# Ví dụ một pipeline tin cậy, các giá trị registry được cấu hình từ CI.
docker buildx build \
  --secret id=repo_token,env=PRIVATE_REPO_TOKEN \
  --cache-from type=registry,ref=registry.example.invalid/team/app:cache-trusted \
  --cache-to type=registry,ref=registry.example.invalid/team/app:cache-trusted,mode=min \
  --tag registry.example.invalid/team/app:build-123 \
  --push .
```

**Phải bảo vệ cả quyền GHI cache**: một nguồn cache từ nhánh/PR chưa tin cậy có thể ảnh hưởng tính toàn vẹn build, không chỉ confidentiality. Cần xác định ai được publish, ai được import, cách ràng buộc nguồn và cách kiểm soát cache scope. Không để PR chưa được duyệt ghi đè cache mà release build tin tưởng.

Với registry riêng, kiểm soát image digest, signatures/attestations và các quyền registry tương ứng. Cache không thay thế việc xác minh dependency checksum hay kết quả kiểm thử.

### 8.3. Bí mật thay đổi nhưng cache key không tự đổi

Theo Docker Docs, **nội dung của build secret không tham gia cache key**. Nếu token đổi, BuildKit có thể **reuse** layer của bước dùng token mà không chạy lại nó:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS deps
ARG CACHE_EPOCH=stable
RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -n "$CACHE_EPOCH"; test -s /run/secrets/repo_token; echo "download step would run here"'
```

Nếu cần buộc bước fetch private dependency chạy lại, thay một **giá trị cache-bust không nhạy cảm** (`--build-arg CACHE_EPOCH=revision2`), thay package lockfile hoặc vô hiệu cache ở stage tương ứng qua công cụ phù hợp.

**Không truyền chính giá trị token hoặc hash từ token vào `ARG CACHE_EPOCH`**: như vậy lại đưa thông tin suy ra từ bí mật vào metadata/cache. Cơ chế rotation token nên được quản lý riêng với version của artifacts.

### 8.4. Cẩn trọng với package manager cache

Một số công cụ được cấp secret chỉ khi tải thư viện, nhưng chúng lại có thể lưu các thứ sau:

- Artifacts tải từ registry riêng mà tổ chức không cho phép chia sẻ ngoài team.
- HTTP request logs, URLs hoặc metadata debug chứa thông tin nội bộ.
- Auth configuration do script/plugin tạo ra trong home directory.
- Build outputs chứa private source maps, license keys hoặc generated config.

Ví dụ **cần review chặt**, không phải mặc định an toàn cho mọi tool:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./

# .npmrc chứa credentials được mount, không COPY.
# Cache npm có thể chứa private artifacts/metadata, cần policy riêng.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    --mount=type=cache,id=npm-cache-trusted,target=/root/.npm \
    npm ci --ignore-scripts
```

`npm ci --ignore-scripts` giảm việc chạy install scripts ở bước tải dependencies, nhưng **không tương thích mọi project** (native modules/build hooks có thể cần scripts). Khi cần scripts, phải đánh giá code của dependency và không để nó truy cập credentials nhiều hơn cần thiết. Ngoài ra, npm có thể tạo cache/logs không dự kiến; đừng tự tin rằng `--mount=type=secret` bảo đảm toàn bộ home/cache sạch.

## 9. Multi-stage build: tách bước xác thực khỏi runtime

Đặt bước fetch dependencies riêng, build/test riêng và runtime cuối cùng giúp giảm khả năng vô tình copy file có auth vào image triển khai:

```mermaid
flowchart LR
    BASE["Base/runtime dependencies"] --> FETCH["deps stage<br/>secret/SSH chỉ trong RUN cần thiết"]
    FETCH --> BUILD["build stage<br/>compile/test không cần token"]
    BUILD --> FINAL["runtime stage<br/>COPY artifact tối thiểu"]
    FETCH -. "Layer cache trung gian<br/>vẫn phải quản trị" .-> AUDIT["Cache/CI security review"]
    FINAL --> PUBLISH["Image registry"]
```

Mẫu thực tế có thể dùng Maven/Gradle, pip, npm, NuGet hoặc Go modules; mỗi công cụ có quy tắc credentials và cache khác nhau. **Không dùng `COPY --from=deps /root /root` hoặc copy toàn bộ working directory** chỉ vì tiện: có thể kéo theo configs, logs, private keys hoặc thư mục cache.

### 9.1. Ví dụ Maven dùng settings.xml tạm thời

Giả sử repository đã có `mvnw`, `pom.xml` và `.mvn`; settings có credentials do CI cấp, chỉ được mount khi fetch:

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /src
COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw

RUN --mount=type=secret,id=maven_settings,target=/root/.m2/settings.xml,required=true \
    --mount=type=cache,id=m2-trusted,target=/root/.m2/repository \
    ./mvnw -B -s /root/.m2/settings.xml dependency:go-offline

COPY src/ src/
RUN --mount=type=cache,id=m2-trusted,target=/root/.m2/repository \
    ./mvnw -B test package

FROM eclipse-temurin:21-jre-jammy AS runtime
WORKDIR /app
# Giả định project thật đã cấu hình build ra đúng target/app.jar.
COPY --from=build /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Đây là mẫu có tiền điều kiện**, không phải project Java tự chứa: `target/app.jar` chỉ tồn tại khi Maven project cấu hình artifact name tương ứng. Bước build/test sau đó phải hoạt động với các dependencies đã được cache (hoặc có cấu hình repositories phù hợp); nếu `mvnw test package` còn cần tải private dependencies, cần cấp secret cho đúng bước ấy nữa hoặc thiết kế offline build đáng tin. Không ship `settings.xml` hay `/root/.m2` sang runtime.

**Cảnh báo cache:** `m2-trusted` có thể giữ private JARs và metadata, dù token file mount không ở trong cache mount. Chỉ dùng cache này trên builder/CI mà người được phép đọc private dependencies có quyền truy cập.

### 9.2. .dockerignore là chốt chặn của context, không phải secret manager

Ví dụ một `.dockerignore` tối thiểu trong repository của **người học**:

```dockerignore
.git
.env
.env.*
**/.env
**/.env.*
**/.npmrc
**/.aws
**/.ssh
**/settings.xml
*.pem
*.key
node_modules
target
build
```

Phải **điều chỉnh pattern** theo cấu trúc dự án thật để không vô tình loại file config công khai cần build. `.dockerignore` ngăn một số file đi vào build context trong điều kiện match, nhưng **không xóa secret đã commit trong Git history**, không quản trị file bên ngoài context và không kiểm soát việc một `RUN` tự ghi credentials.

Nếu credential từng được commit, phải **revoke/rotate** và xử lý lịch sử repository/cache/registry theo chính sách, không chỉ thêm một dòng `.dockerignore`.

## 10. Docker Compose: phân biệt build secrets với runtime secrets

Compose cung cấp **hai con đường** thường bị nhầm:

- `services.<name>.build.secrets`: cấp secret vào **quá trình build image** cho những Dockerfile steps yêu cầu.
- `services.<name>.secrets`: cấp secret vào **container khi chạy** theo model Compose.

Hai trường đó phục vụ **hai vòng đời khác nhau**. Tên top-level `secrets` chỉ khai báo nguồn; muốn một build hoặc runtime service sử dụng secret, phải cấp grant ở đúng vị trí.

### 10.1. Compose lab dùng environment làm nguồn build secret

Dùng lại Dockerfile lab mục 4 và tạo `compose.yaml`:

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - demo_token
    image: secret-mount-lab:1

secrets:
  demo_token:
    environment: DEMO_TOKEN
```

Trong Bash:

```bash
# Chỉ là chuỗi giả, không có quyền xác thực.
export DEMO_TOKEN='DEMO_ONLY_NOT_A_CREDENTIAL'

docker compose -p supply-secret-lab config
docker compose -p supply-secret-lab build
docker compose -p supply-secret-lab run --rm app
docker compose -p supply-secret-lab down

unset DEMO_TOKEN
```

`docker compose build` cấp secret cho Dockerfile `RUN`; lúc `run`, app chỉ đọc file `/app/result.txt` đã tạo. Vì **không khai báo `services.app.secrets`**, secret không được cấp như runtime secret cho app.

Đây là ví dụ cấp build secrets bằng Compose; **không** viết `environment: DEMO_TOKEN=...` vào service để “cấp secret cho build”, bởi runtime environment và build-time secret scope là khác nhau.

### 10.2. Một mẫu ghi nhớ

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - build_repo_token
    # Chỉ khai báo runtime secrets nếu app thật sự cần khi chạy.
    secrets:
      - runtime_db_password

secrets:
  build_repo_token:
    environment: PRIVATE_REPO_TOKEN
  runtime_db_password:
    file: ./runtime-db-password.txt
```

**Mẫu trên chỉ để phân biệt scope**, không chạy nếu chưa có nguồn secrets hợp lệ. Runtime secret `runtime_db_password` sẽ được cấp theo cơ chế mount file của Compose cho container khi chạy; điều đó không có nghĩa nó tồn tại trong image layer. Tuy nhiên, file nguồn trên máy người vận hành vẫn cần permissions, retention và bảo vệ ngoài Compose. Nếu runtime không cần build repo token, **không cấp nó ở `services.app.secrets`**.

## 11. CI/CD: bí mật chỉ được đưa vào build đáng tin

Một pipeline bảo mật cần phân biệt **quyền fetch source**, **quyền tải private dependencies**, **quyền push registry**, **quyền ký/phát hành** và **quyền deploy**. Đừng cấp cùng một token có tất cả quyền này cho mọi build `RUN`.

### 11.1. Ví dụ GitHub Actions ở mức nguyên tắc

Với một repository đáng tin, công cụ Docker build-push-action có `secret-envs`, `secret-files` và `secrets`. Ví dụ minh họa luồng secret từ GitHub Actions vào BuildKit:

```yaml
name: verify-build-secret

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v4
      - name: Build with short-lived credential from secret store
        env:
          PRIVATE_REPO_TOKEN: ${{ secrets.PRIVATE_REPO_READ_TOKEN }}
        uses: docker/build-push-action@v7
        with:
          context: .
          push: false
          secret-envs: |
            repo_token=PRIVATE_REPO_TOKEN
```

Đây là **mẫu cấu trúc**, không phải workflow đã được chạy/đã pin action digests hay tích hợp Vault. Khi dùng trong dự án thật phải kiểm tra action version, pin commit SHA theo policy, môi trường có cung cấp secret đúng và Dockerfile dùng cùng `id=repo_token`.

**Đừng cấp secrets cho workflow chạy code của fork/PR chưa tin cậy.** Dù secrets được đưa qua mount đúng cách, Dockerfile hoặc scripts trong dependency có thể truy cập credential và exfiltrate. Dùng branch protection, approval, isolated runners và quyền đọc ngắn hạn cho trusted builds.

### 11.2. Mô hình quyền theo giai đoạn

```mermaid
flowchart TD
    PR["Pull request không tin cậy"] --> NOSECRET["Build/test không secret<br/>sandbox riêng; không push release"]
    TRUST["Commit đã duyệt trên protected branch"] --> ISSUER["Secret manager / OIDC<br/>phát hành credential ngắn hạn"]
    ISSUER --> FETCH["BuildKit secret mount<br/>read-only dependency access"]
    FETCH --> QA["Test + scan + SBOM"]
    QA --> SIGN["Ký provenance/image<br/>đặc quyền riêng"]
    SIGN --> REGISTRY["Push artifact đã xác minh"]
    REGISTRY --> DEPLOY["Deploy theo policy<br/>quyền tách biệt"]
```

Không phải CI nào cũng hỗ trợ OIDC hoặc workload identity. Khi có, credential ngắn hạn với audience/scope hạn chế thường tốt hơn **PAT tồn tại nhiều tháng**. Nếu vẫn dùng long-lived credential, cần hạn sử dụng, rotation, audit và storage được quản lý.

### 11.3. Remote/cloud builder cũng là một vùng tin cậy

`--secret` gửi giá trị từ **build client** đến **builder** để mount vào sandbox khi `RUN` thực thi. Với remote BuildKit hoặc cloud builder, đây là một **quyết định cấp secret cho một dịch vụ ở xa**, dù secret không được lưu trong output image theo thiết kế. Cần xác minh transport security, account/project isolation, builder ownership, retention, logs, network egress và incident response.

**Không dùng shared builder không tin cậy** cho build đọc production credential; thay vào đó dùng builder chuyên dụng/trusted tenant với chính sách truy cập rõ ràng.

## 12. Provenance, SBOM và metadata: phân biệt bằng chứng với bí mật

Image supply-chain security không chỉ là tránh rò token. Pipeline còn có thể tạo **SBOM** và **provenance attestations** để mô tả dependency/materials và quá trình tạo image.

Docker Buildx hỗ trợ provenance ở các mức chi tiết:

| Chế độ | Thông tin | Liên hệ với secrets |
| --- | --- | --- |
| `provenance mode=min` | Metadata build tối thiểu: source/revision, platform, builder và thông tin khác tùy version | Không bao gồm giá trị build args và secret values như max mode |
| `provenance mode=max` | Thông tin chi tiết hơn về Dockerfile/build steps, build arg values và đôi khi secret IDs | **Có thể lộ giá trị ARG** nếu lạm dụng ARG làm secret; không chứa giá trị secret mounts theo thiết kế |
| SBOM | Danh sách packages/components | Có thể làm lộ tên private dependencies; không mặc định là danh sách secrets |
| Image history/config | Cấu hình image, history instructions | Có thể chứa `ENV`, một số build arguments/command strings; cần audit |

Một secret mount đúng cách **không đưa giá trị secret vào provenance** theo semantics BuildKit. Tuy nhiên, tên/ID hoặc thông tin về sự tồn tại của secret trong attestation chi tiết có thể xuất hiện; **không đặt token thật trong secret ID**.

**Vì sao không chỉ tắt provenance?** Tắt provenance có thể làm giảm khả năng truy vết nguồn gốc và integrity mà không giải quyết lỗi gốc nếu secrets đã nằm trong image/cache. Hãy **sửa cách cấp secrets**, rồi thiết kế attestations, signatures, SBOM và visibility theo chính sách người tiêu thụ.

## 13. Kiểm toán rò rỉ: cần kiểm tra ở những tầng nào?

Một image không có token trong `docker inspect` **chưa đủ** để kết luận toàn bộ pipeline không lưu bí mật.

### 13.1. Checklist kỹ thuật

| Tầng | Kiểm tra cụ thể | Giới hạn cần hiểu |
| --- | --- | --- |
| Dockerfile | Tìm `ARG`, `ENV`, `COPY`, `ADD`, `RUN` xử lý credentials | Có thể có secrets ẩn trong scripts được gọi |
| Build context | `.dockerignore`, `.env`, config auth, SSH keys, lockfile metadata | File có thể từng bị commit trong lịch sử Git |
| Build CLI/Compose | Xem `--secret`, `build.secrets`, nguồn env/file và secret ID | Không ghi lại giá trị secret khi audit |
| Image config/history | `docker image inspect`, `docker history --no-trunc` | Không phản ánh mọi nội dung layer/cache |
| Image layers | Dùng scanners/tar inspection được phép và không publish dữ liệu nhạy cảm | Dữ liệu có thể mã hóa/biến đổi |
| Intermediate stages/cache exports | Ai import/export, `mode=max`, cache ref và quyền đọc | Cache có thể lưu intermediate layers |
| Builder cache mounts | Package manager config, private artifacts, tool logs | Local builder storage có thể dùng chung giữa builds |
| CI/BuildKit logs | `--progress=plain`, verbose flags, trace, lỗi HTTP | Logs có retention/quyền riêng |
| Attestations/SBOM | Build args, secret IDs, private repo paths và dependency names | Không nhầm metadata với token value |
| Registry/remote builder | Push/cache artifacts, scopes, ACL, audit events | Artifact đã phát tán cần xử lý riêng |

**Không dùng credential thật làm chuỗi grep trực tiếp trong shell** để “kiểm tra có lộ hay không”: câu lệnh, process list và logs của chính quá trình kiểm tra có thể gây thêm rủi ro. Dùng secret-scanning tools có quyền hạn và đầu ra được redacted, rồi quản lý findings như sự cố bảo mật.

### 13.2. Build checks và policy gates

Docker có build check `SecretsUsedInArgOrEnv` giúp phát hiện **tên ARG/ENV đáng ngờ**; đây là lint rule hỗ trợ chứ không chứng minh không có credential trong `RUN` hoặc source. Dùng thêm policy kiểm tra:

- Dockerfile/Compose không sử dụng `ARG/ENV` cho biến có tên biểu thị secrets.
- Build secret IDs không mang giá trị nhạy cảm.
- Không có lệnh `COPY` credential file hoặc `RUN` ghi token vào output path.
- Cấm export cache với quyền đọc công khai; chia cache theo trust boundary và branch/release.
- Không cấp secrets cho builds từ untrusted PR.
- Scan image và build artifacts trước phát hành, lưu evidence đã redacted.
- Có người phê duyệt ngoại lệ và quy trình revoke/rotate.

## 14. Sự cố thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Khắc phục đúng |
| --- | --- | --- |
| Dockerfile không hiểu `RUN --mount=type=secret` | BuildKit/frontend quá cũ hoặc builder legacy | Dùng Docker Engine/Buildx hỗ trợ BuildKit, kiểm tra `# syntax=...` |
| `required=true` báo secret không có | Build client không cấp secret hoặc `id` sai | Đối chiếu `--secret id=...` với Dockerfile ID |
| Build thành công dù đã thu hồi token | RUN được lấy từ cache, không fetch lại | Invalidate cache đúng stage, kiểm tra job có thực sự chạy |
| Đổi token nhưng dependency cũ không được tải lại | Nội dung secret không ảnh hưởng cache key | Cache-bust non-sensitive, đổi lockfile hoặc build stage no-cache |
| Token xuất hiện trong image config | Dùng `ENV` hoặc ghi metadata sai | Refactor sang secret mount, rotate credential và xử lý artifacts cũ |
| Token xuất hiện trong `docker history` | Dùng `ARG`, shell command hoặc tool in token | Xóa nguồn lộ, invalidate/xử lý cache; rotate secret |
| Token không ở final image nhưng có ở cache | Intermediate layer từng copy token, `mode=max` export | Ngừng phân phối cache, revoke, dọn cache có kiểm soát |
| `npm ci` làm lộ config auth | File `.npmrc` được COPY/tạo ở nơi khác hoặc logs có auth | Mount `.npmrc` trong RUN, rà soát npm cache/logs |
| Build với SSH thất bại | Chưa có agent/key, `--ssh` thiếu hoặc known_hosts sai | Kiểm tra agent, deploy key scope và host fingerprint |
| Git context riêng không tải được | Dùng `RUN` secret thay vì pre-flight auth | Cấp `GIT_AUTH_TOKEN` phù hợp cho context fetch |
| Build local được nhưng Compose build không có secret | Chỉ khai báo top-level `secrets`, thiếu `build.secrets` | Cấp secret ở `services.app.build.secrets` |
| CI fail trên PR từ fork | Job không được cấp secrets cho nguồn không tin cậy | Thiết kế test không credential; trusted branch riêng |
| Provenance max chứa thông tin auth | Sử dụng `ARG` mang credentials | Refactor ARG → secret mount, audit/rotate, xem lại attestations |
| Private dependency không xuất hiện sau khi dùng cache | Cache chứa output cũ/không đồng bộ lockfile | Rebuild stage, xác minh checksums và nguồn artifact |
| Remote builder bị coi là “không lưu token nên an toàn” | Đã cấp credential cho builder/steps không đáng tin | Xác minh trust boundary, scope, egress, builder ownership |
| Runtime image vẫn cần credential tải package | Đã thiết kế fetch tại runtime thay vì build | Xác định đúng lifecycle; runtime secrets phải được cấp riêng nếu cần |
| Có `--mount=type=cache` và tool ghi credential | Cache mount giữ file qua nhiều builds trên cùng builder | Tách path/mount, loại auth artifacts, bảo vệ builder/cache |

### 14.1. Quy trình điều tra không làm rò thêm dữ liệu

```mermaid
flowchart TD
    A["Nghi ngờ secret lộ trong build"] --> B["Dừng publish/cache sharing,<br/>xác định token và phạm vi"]
    B --> C["Revoke/rotate credential<br/>và audit quyền truy cập"]
    C --> D["Kiểm tra Dockerfile, RUN,<br/>logs, layers, caches, registry"]
    D --> E{"Secret nằm ở đâu?"}
    E -->|"ARG/ENV/COPY"| F["Thay bằng BuildKit secret/SSH mount"]
    E -->|"RUN output/cache"| G["Sửa script/tool/cache isolation"]
    E -->|"CI logs/attestation"| H["Redact, xóa artifact theo policy,<br/>cải thiện logging/provenance"]
    F --> I["Rebuild bằng credential mới,<br/>kiểm chứng từ đầu"]
    G --> I
    H --> I
    I --> J["Rotate lại nếu cần,<br/>postmortem và policy gate"]
```

Xóa image tag trên registry hoặc đổi `latest` **không thu hồi** những layers/cache đã có bản sao, cũng không làm token cũ ngừng có hiệu lực. **Revoke/rotate là bước ưu tiên khi biết credential bị lộ**, kết hợp xử lý artifacts theo quyền và retention policy.

## 15. Mẫu thiết kế an toàn cho ba tình huống thực tế

### 15.1. Java/Maven tải dependency nội bộ

**Nhu cầu:** CI tải private artifacts từ Maven repository để build JAR; runtime chỉ cần JAR. **Giải pháp:** Tạo settings.xml có credential bằng secret manager, mount vào bước Maven thực sự fetch; cache dependencies chỉ ở builder tin cậy, không copy settings/cache vào runtime.

Điều cần kiểm chứng: Maven plugins có tự ghi credentials vào output logs hay target artifacts không; JVM build có chạy untrusted lifecycle scripts hay không; JAR cuối có private config không; cache có được dùng chung với các nhóm không có quyền đọc artifacts không.

### 15.2. Node/npm tải private packages

**Nhu cầu:** Lấy private npm packages. **Giải pháp:** Mount `.npmrc` tạm vào `RUN npm ci`, không dùng `ARG NPM_TOKEN` hoặc copy file auth vào image. Cô lập npm cache và xem xét install scripts.

Điều cần kiểm chứng: project có thực sự cần install scripts; trong source lockfile có internal registry URLs không; cache/logs có chứa tokens hoặc private sources không; runtime `node_modules` có chứa code proprietary được phép phân phối tới môi trường đó không.

### 15.3. Git private module qua SSH

**Nhu cầu:** Builder clone một repository riêng để tạo artifact. **Giải pháp:** Agent forwarding `--ssh` với deploy key read-only, known_hosts được xác minh và scope riêng cho step clone. Không copy private key qua `COPY` hoặc đóng vào tar context.

Điều cần kiểm chứng: Builder và RUN có được tin cậy không; host key có đúng fingerprint không; key có quyền ngoài repository cần thiết không; source được pin commit/tag và kiểm tra provenance/chữ ký theo policy.

**Cả ba mẫu đều cần kết hợp kiểm soát dependency integrity, scanning, SBOM/provenance và quyền builder/cache**, ngoài cách cấp secret.

## 16. Checklist review trước khi cho phép build dùng credential thật

| Câu hỏi | Tiêu chí chấp nhận |
| --- | --- |
| Secret được cấp từ đâu? | CI vault/secret manager, không ở source, Dockerfile hoặc lệnh lưu trong shell history |
| Credential có scope tối thiểu? | Read-only khi fetch, chỉ repo/bucket cần, thời hạn ngắn |
| Build code có đáng tin không? | Dockerfile, build scripts và dependencies có review; untrusted PR không nhận secret |
| Đúng cơ chế cấp chưa? | `RUN --mount=type=secret`, SSH mount hoặc pre-flight Git auth tùy nhu cầu |
| Dockerfile ID và build client ID khớp? | `required=true` khi phù hợp, test thiếu secret không bị cache đánh lừa |
| Tool có thể in/lưu token không? | Kiểm tra verbose logs, config files, exceptions và cache output |
| Final image có tối giản? | Multi-stage, chỉ copy artifacts cần, không copy toàn bộ home/cache/context |
| Cache nội bộ và cache export tin cậy? | Scoped registry/cache, quyền đọc/ghi, retention, không import untrusted cache vào release |
| Cache mount có thể chứa private artifacts? | Cache riêng cho trusted jobs; không chia sẻ với users không được phép |
| Khi token đổi, build có chạy lại đúng bước? | Cache key/lockfile/stage invalidation được quản lý bằng giá trị không nhạy cảm |
| Provenance và history đã audit? | Không dùng ARG/ENV cho secret; attestation mode và metadata phù hợp |
| Logs và artifacts được bảo vệ? | Mask, redaction, permissions, retention, không ghi giá trị token vào outputs |
| Remote builder có đáng tin? | Giao thức bảo vệ, isolation, operator/tenant rights và egress đã đánh giá |
| Có cách revoke/rotate không? | Owner, expiry, audit events, playbook xử lý khi lộ |
| Có test độc lập với secret thật không? | Lab giả để xác minh cơ chế, test release sau trusted build |

## 17. Bài tập và câu hỏi tự đánh giá

### 17.1. Bài thực hành an toàn

1. Tạo Dockerfile lab ở mục 4, build bằng chuỗi `DEMO_ONLY_NOT_A_CREDENTIAL`, chạy image và xác nhận chỉ nhận `artifact-created-without-token`.
2. Dùng `--no-cache` build lại **không truyền** `--secret`; giải thích vì sao `required=true` làm bước `RUN` lỗi.
3. Tìm chuỗi giả trong `docker image inspect` và `docker history --no-trunc`, sau đó giải thích vì sao kết quả âm tính chưa chứng minh được mọi cache/log/artifact đều an toàn.
4. Dùng Compose build secret ở mục 10 với **chuỗi giả**, quan sát `docker compose build` và `docker compose run`; phân biệt build secrets và runtime secrets.
5. Đọc một Dockerfile **giả định** chứa `ARG NPM_TOKEN` rồi đề xuất refactor sang `RUN --mount=type=secret`. Không thử với token thật.
6. Vẽ sơ đồ cache: layer cache, external cache `mode=min/max`, cache mount và secret mount. Giải thích loại nào có thể chứa file do build scripts tự tạo.
7. Phân tích trên giấy anti-pattern `COPY private-token.txt` rồi `RUN rm`. Vì sao final filesystem sạch không đồng nghĩa layer sạch?
8. Thiết kế một CI pipeline có trusted branch riêng, short-lived read-only credential, BuildKit, cache scoped, scanning và artifact signing.
9. Với Git private repo, phân biệt `--ssh` dùng trong `RUN git clone` và `GIT_AUTH_TOKEN` cho remote Git build context.
10. Đóng vai security reviewer: nếu `RUN` có secret mount nhưng script bật `set -x` và ghi config auth vào `/root/.npm`, cần nêu những đường rò và phương án sửa.
11. Giải thích vì sao token rotation không mặc nhiên invalidate BuildKit cache và cách dùng cache bust **không chứa thông tin suy ra từ token**.
12. Thảo luận khi nào private package code hoặc SBOM metadata cũng cần kiểm soát phân phối dù không phải credential.

### 17.2. Câu hỏi suy luận

1. Vì sao `ARG` không thích hợp cho credential dù không tự tồn tại như runtime environment?
2. `ENV` có thể được nhìn thấy qua image config như thế nào?
3. Vì sao xóa secret ở Dockerfile `RUN` sau không xóa secret khỏi layer trước?
4. Một secret mount có tự tồn tại trong final image/cache khi không bị sao chép không?
5. Nếu một script trong `RUN` cố ý copy secret ra `/out`, BuildKit có ngăn không?
6. Vì sao `required=true` chỉ có ý nghĩa chắc chắn khi bước `RUN` được thực thi, đặc biệt khi có build cache?
7. `--secret id=token,env=CI_TOKEN` khác Dockerfile `RUN --mount=type=secret,id=token,env=TOKEN` về phía cấp và phía nhận như thế nào?
8. SSH mount có cần copy SSH private key vào image không? Agent forwarding có còn rủi ro gì?
9. Khi Docker build context là một Git repository riêng, phải xác thực ở giai đoạn nào?
10. Vì sao cache `mode=max` có thể làm lộ intermediate layers không nằm trong final image?
11. Cache mount có tự được export qua standard `--cache-to` không? Vì sao vẫn phải kiểm soát shared builder?
12. Vì sao đổi giá trị secret không làm cache key đổi?
13. Provenance `mode=max` liên quan gì đến nguy cơ lộ giá trị `ARG`?
14. Vì sao Compose top-level `secrets` chưa đủ để cấp build secret cho một service?
15. Vì sao `docker build --secret` không bảo vệ khi Dockerfile từ PR chưa tin cậy?
16. Khi token đã bị đẩy lên public registry cache, chỉ xóa image tag có đủ không? Bước ứng cứu đầu tiên là gì?

## 18. Tổng kết và tài liệu tham khảo

### 18.1. Những nguyên tắc cần nhớ

| Vấn đề | Nguyên tắc |
| --- | --- |
| Cách cấp credentials | `--secret` + `RUN --mount=type=secret`, `--ssh`, hoặc pre-flight Git auth |
| ARG/ENV/COPY | **Không** dùng truyền credential thật |
| Secret lifecycle | Chỉ cấp cho đúng bước, đúng scope và thời gian; không tự lưu trong output layer/cache |
| Code được cấp quyền | Phải đáng tin; lệnh/script vẫn có thể copy/log/exfiltrate secret |
| Multi-stage | Chỉ copy artifacts được phép; không copy builder home/cache |
| Cache | Kiểm soát layer/cache export, cache mount, quyền đọc/ghi và trust boundaries |
| Cache invalidation | Secret value không nằm trong cache key; đổi lockfile/stage hoặc marker không nhạy cảm |
| CI | Không cấp secret cho PR chưa tin cậy; runner/builder riêng, token ngắn hạn |
| Compose | `build.secrets` và runtime `services.secrets` là hai vòng đời |
| Incident | Revoke/rotate trước, rồi audit image/layer/cache/log/attestations/registry |

**Kết luận:** Một build an toàn **cần quyền xác thực tạm thời nhưng không có lý do lưu lại credential**. BuildKit secret/SSH mounts là cơ chế cốt lõi để tránh lưu nhầm vào image/cache; điều kiện đi kèm là **Dockerfile và dependencies đáng tin, output được kiểm tra, cache không chia sẻ vượt ranh giới cho phép, và credential có thể thu hồi nhanh**.

### 18.2. Tài liệu tham khảo chính thức

- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, SSH mounts, pre-flight Git authentication, file/env sources.
- [Docker Docs — Dockerfile reference: RUN mounts](https://docs.docker.com/reference/dockerfile/#run---mounttypesecret): `id`, `target`, `required`, `mode`, `uid/gid` và `env`.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): vì sao `ARG` và `ENV` không dùng cho secrets.
- [Docker Docs — SecretsUsedInArgOrEnv build check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): cảnh báo Dockerfile có tên ARG/ENV nhạy cảm.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): secret values không tham gia cache checksum; cache-bust non-sensitive.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): inline/registry/local/gha cache, `mode=min` và `mode=max`.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): runtime secrets khác build secrets.
- [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `services.<name>.build.secrets` và cách grant secrets lúc dựng.
- [Docker Docs — GitHub Actions build secrets](https://docs.docker.com/build/ci/github-actions/secrets/): action inputs `secrets`, `secret-envs`, `secret-files`.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min/max`, build args trong provenance và giới hạn dữ liệu.
- [Docker Docs — Compose trust model](https://docs.docker.com/compose/trust-model/): rủi ro khi cấu hình Compose không đáng tin được thực thi.
