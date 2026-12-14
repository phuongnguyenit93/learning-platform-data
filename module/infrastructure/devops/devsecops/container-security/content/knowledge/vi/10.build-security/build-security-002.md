# BuildKit và cơ chế cấp bí mật tạm thời

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, bảo mật container phải được thiết kế xuyên suốt quá trình build, phân phối và chạy workload. Bài này tập trung vào một điểm dễ bị bỏ sót ở giai đoạn **bảo mật build**: quá trình tạo image đôi khi cần token, khóa SSH hoặc thông tin đăng nhập registry để tải dependency, đọc mã nguồn riêng tư hay lấy artifact nội bộ. Những thông tin đó cần có mặt **trong một thao tác build cụ thể**, nhưng tuyệt đối không nên trở thành một phần của image được phát hành.

**BuildKit** là bộ máy build hiện đại của Docker, hỗ trợ cấp bí mật tạm thời bằng `RUN --mount=type=secret` và chuyển tiếp xác thực SSH bằng `RUN --mount=type=ssh`. Đây là nền tảng để đưa nguyên tắc đặc quyền tối thiểu vào chuỗi cung ứng container, bổ trợ cho quét lỗ hổng, SBOM, bảo vệ registry, quản lý secrets lúc chạy và chính sách Pod/Kubernetes ở các phần khác của mô-đun.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt build-time secret, runtime secret và thông số cấu hình không nhạy cảm.
2. Giải thích vì sao `ARG`, `ENV`, `COPY` và việc xóa tệp ở layer sau không phải cơ chế bảo vệ bí mật.
3. Cấp file secret hoặc biến môi trường tạm thời cho đúng một lệnh `RUN` bằng BuildKit.
4. Sử dụng SSH agent forwarding khi build cần đọc Git repository riêng tư, đồng thời hiểu xác thực khi BuildKit tải remote Git context.
5. Tích hợp build secrets vào quy trình CI và kiểm tra cơ bản để phát hiện cấu hình rò rỉ.
6. Nhận diện giới hạn bảo mật của secret mount liên quan đến log, cache, artifact và builder không đáng tin cậy.

## 1. Vì sao bí mật dễ bị lộ trong quá trình build?

Ví dụ, ứng dụng Node.js cần tải thư viện riêng tư từ npm registry. Một cách làm nguy hiểm là đưa token vào `ARG` rồi ghi ra tệp cấu hình:

```dockerfile
# KHÔNG dùng trong thực tế
FROM node:22-bookworm-slim
WORKDIR /app
ARG NPM_TOKEN
RUN echo "//registry.npmjs.org/:_authToken=$NPM_TOKEN" > /root/.npmrc \
    && npm ci
RUN rm -f /root/.npmrc
```

Đoạn trên có nhiều vấn đề:

- `ARG` và `ENV` không phải nơi an toàn để truyền bí mật. Giá trị có nguy cơ xuất hiện trong lịch sử build, metadata, log hoặc dữ liệu provenance, tùy cách sử dụng và cấu hình builder.
- Lệnh `RUN` đầu tiên ghi `.npmrc` vào một layer. Lệnh `RUN rm` ở layer kế tiếp chỉ tạo thay đổi mới; dữ liệu đã ghi ở layer trước có thể còn tồn tại trong image/layer được lưu hoặc cache.
- Việc sao chép `.env`, private key hoặc credential vào build context có thể đưa chúng tới builder, kể cả khi Dockerfile không chủ động dùng đến.
- `echo`, `cat`, chế độ shell trace `set -x`, log lỗi từ công cụ cài dependency và bước debug có thể làm lộ bí mật qua đầu ra CI.

**Nguyên tắc:** Bí mật chỉ được cấp cho thao tác cần dùng, trong khoảng thời gian ngắn nhất; build chỉ giữ lại artifact đầu ra thực sự cần thiết. Dùng multi-stage build là hữu ích để giảm nội dung image cuối, nhưng **không** thay thế cơ chế truyền bí mật an toàn vì layer/cache của giai đoạn trước vẫn có thể tồn tại.

### Phân biệt ba loại dữ liệu

| Loại dữ liệu | Ví dụ | Cơ chế phù hợp |
| --- | --- | --- |
| Cấu hình không nhạy cảm khi build | `NODE_ENV` cho bước build, cờ tối ưu | `ARG` hoặc `ENV` tùy mục đích |
| **Bí mật khi build** | npm token, khóa để truy cập nguồn riêng tư, credential tải artifact | BuildKit `type=secret`, `type=ssh` hoặc xác thực cho remote Git context |
| **Bí mật lúc chạy** | Mật khẩu database, khóa API mà container dùng khi phục vụ request | Secret manager, Kubernetes Secret kết hợp RBAC/volume và chính sách vận hành phù hợp |

Không chuyển runtime secret vào image chỉ vì pipeline build sẵn có quyền truy cập nó. Build secret cũng không tự biến thành runtime secret: sau khi build xong, ứng dụng chạy không còn được cấp dữ liệu đó.

## 2. BuildKit cấp bí mật theo vòng đời nào?

`docker buildx build` sử dụng BuildKit để giải quyết các bước của Dockerfile. Client (máy lập trình hoặc runner CI) truyền giá trị secret qua phiên build; khi lệnh `RUN` yêu cầu mount, BuildKit làm cho secret hiện diện tạm thời tại đường dẫn hoặc biến môi trường đã khai báo.

```mermaid
flowchart TD
    A["Secret store CI hoặc file/biến môi trường phía client"] --> B["docker buildx build --secret / --ssh"]
    B --> C["Phiên BuildKit trên builder được tin cậy"]
    C --> D["RUN --mount=type=secret hoặc type=ssh"]
    D --> E["Lệnh build xác thực và tạo artifact"]
    E --> F["Filesystem đầu ra của lệnh RUN"]
    F --> G["Image cuối cùng"]
    D -. "Mount hết hiệu lực sau RUN" .-> H["Secret không được ghi thành layer chỉ vì mount"]
```

Điều quan trọng cần hiểu:

- **Phạm vi:** một mount chỉ hiện diện trong lệnh `RUN` khai báo nó; `RUN` khác không mặc nhiên được dùng lại.
- **Đường dẫn mặc định:** `type=secret,id=example` cấp file tại `/run/secrets/example`. Có thể đổi bằng `target=...`, hoặc cấp qua `env=...` khi frontend Dockerfile hỗ trợ.
- **Thiếu secret:** mặc định mount secret có thể là tùy chọn; thêm `required=true` để build **thất bại ngay** khi thiếu dữ liệu bắt buộc.
- **Quyền file:** có thể điều chỉnh `uid`, `gid`, `mode` cho tiến trình build không chạy bằng root; cấu hình mặc định thường là owner root và mode `0400`.
- **Giới hạn bảo vệ:** BuildKit không tự ghi nội dung mount vào image layer. Tuy vậy, chính lệnh build vẫn có thể cố tình hoặc vô tình ghi secret vào artifact, cache, log hay gửi ra bên ngoài.

Builder cần được xem là một thành phần có quyền truy cập bí mật **trong lúc thao tác sử dụng bí mật chạy**. Với builder từ xa, phải kiểm soát quyền truy cập builder, kênh kết nối, người quản trị, log và chính sách tin cậy của mã Dockerfile.

## 3. Dùng file secret cho một lệnh RUN

Đây là tình huống phổ biến khi package manager đọc file cấu hình xác thực. Ví dụ, dự án Node.js cần `.npmrc` có quyền tải package riêng tư.

### Dockerfile thực tế với multi-stage build

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS deps
WORKDIR /app

# Chỉ sao chép manifest để tối ưu cache cho bước cài dependency.
COPY package.json package-lock.json ./

# .npmrc chỉ xuất hiện trong lúc RUN này thực thi.
# Nội dung secret không được COPY vào image.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev \
    && npm cache clean --force

FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app

COPY --from=deps /app/node_modules ./node_modules
COPY --chown=node:node . .
USER node

CMD ["node", "server.js"]
```

Ở phía client, người dùng cung cấp **đường dẫn tới file credential đã tồn tại**. Nên đặt file này ngoài repository và giới hạn quyền đọc; ví dụ:

```bash
docker buildx build \
  --secret id=npmrc,src=/secure/location/private.npmrc \
  --load \
  -t private-node-app:local \
  .
```

Trong file `private.npmrc` riêng tư, thông tin xác thực phải tương ứng với registry thực tế. Không đặt token thật trong Dockerfile, bản hướng dẫn, source control hay command line dưới dạng giá trị literal. Package manager vẫn có thể ghi log hoặc dữ liệu nhạy cảm nếu cấu hình sai, nên cần kiểm tra hành vi của nó. Ví dụ trên giả định dự án có `package-lock.json`, `server.js` và dependency phù hợp với môi trường Node.js; trong sản phẩm thật nên quản lý phiên bản/digest base image và cập nhật định kỳ.

Giảm nguy cơ gửi bí mật qua build context bằng `.dockerignore`:

```gitignore
.git
.env
.env.*
.npmrc
**/*.pem
**/id_rsa
local-secrets/
node_modules/
```

`.dockerignore` **không** ngăn BuildKit đọc file ngoài context qua tham số `--secret src=...`: đó chính là kênh truyền có kiểm soát. Cần thêm quy tắc phù hợp trong `.gitignore`, quản lý credential bằng secret manager và kiểm tra những tệp nhạy cảm khác có thể tồn tại trong dự án.

### Các tùy chọn mount cần nhớ

```dockerfile
# File trong đường dẫn mặc định: /run/secrets/service_token
RUN --mount=type=secret,id=service_token,required=true \
    test -s /run/secrets/service_token

# File được đổi đích và cấp quyền đọc cho tiến trình UID 1000.
RUN --mount=type=secret,id=config,target=/home/node/.config/tool/auth,uid=1000,gid=1000,mode=0400,required=true \
    /usr/local/bin/build-step
```

Các ví dụ là hai cách khai báo mount độc lập; lệnh `/usr/local/bin/build-step` minh họa cho công cụ thực tế trong image. Thư mục cha của `target` và quyền truy cập của tiến trình cần được chuẩn bị phù hợp.

## 4. Cấp secret qua biến môi trường trong đúng một RUN

Một số công cụ nhận credential qua biến môi trường thay vì đọc file. BuildKit hỗ trợ `env=...` trong `type=secret` trên Dockerfile frontend hiện đại. Cách khai báo:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /work
COPY scripts/fetch-private-artifact.sh ./fetch-private-artifact.sh

# BUILD_TOKEN chỉ có trong môi trường của lệnh RUN này.
RUN --mount=type=secret,id=registry_token,env=BUILD_TOKEN,required=true \
    sh ./fetch-private-artifact.sh
```

Lệnh build truyền giá trị từ **biến môi trường ở máy client**, không đặt giá trị bí mật trong Dockerfile:

```bash
# BUILD_TOKEN đã được cấp an toàn trong shell/runner trước đó.
docker buildx build \
  --secret id=registry_token,env=BUILD_TOKEN \
  --load \
  -t fetch-artifact:local \
  .
```

Ở ví dụ này, script phải đọc `BUILD_TOKEN` trong quá trình tải artifact, không in token hoặc header xác thực ra log và không ghi credential vào nội dung được giữ lại. Cần phân biệt `--secret id=registry_token,env=BUILD_TOKEN` ở CLI (đọc biến môi trường **client**) với `env=BUILD_TOKEN` trong Dockerfile (cấp biến cho **lệnh RUN**).

Không dùng `ARG BUILD_TOKEN` rồi `ENV BUILD_TOKEN=...` để mô phỏng luồng này. Nếu frontend cũ báo không hiểu `env=...`, hãy cập nhật BuildKit/Dockerfile frontend hoặc dùng file mount thông thường thay vì hạ cấp sang `ARG`.

## 5. Dùng SSH mount khi cần clone mã nguồn riêng tư

Với kho Git dùng SSH, BuildKit hỗ trợ chuyển tiếp **SSH agent/socket** vào một lệnh `RUN`. Cách này phù hợp khi cần chạy `git clone` mà không đặt private key vào build context.

### Chuẩn bị phía máy build

Máy developer hoặc runner cần SSH agent đang chạy, đã nạp khóa có quyền truy cập repository, và có biến `SSH_AUTH_SOCK` phù hợp. Có thể kiểm tra agent bằng `ssh-add -l`; tránh in hoặc chép nội dung private key. Phía container cần SSH client và dữ liệu `known_hosts` đã được **xác minh fingerprint qua nguồn đáng tin cậy**.

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS sources
RUN apk add --no-cache git openssh-client

# File chỉ chứa PUBLIC host keys đã được kiểm chứng.
COPY ssh_known_hosts /etc/ssh/ssh_known_hosts

# Forward agent trong đúng bước clone.
RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:example-org/private-lib.git /src/private-lib
```

```bash
docker buildx build \
  --ssh default \
  -f Dockerfile.ssh \
  --progress=plain \
  .
```

`Dockerfile.ssh` là tên file minh họa chứa đoạn Dockerfile trên. Không chạy `ssh-keyscan` rồi tin ngay kết quả mà không kiểm tra fingerprint, vì cách đó không bảo đảm chống giả mạo máy chủ. Trong build tái lập, nên cố định commit/tag đã thẩm định thay vì phụ thuộc nhánh Git thay đổi liên tục.

**Phân biệt:** `type=ssh` forward khả năng xác thực qua agent, không đồng nghĩa sao chép private key thành file trong image. Tuy vậy, lệnh `RUN` sử dụng được agent trong thời gian mount; vì vậy không chạy script không tin cậy trong cùng bước khi SSH mount đang bật.

### Trường hợp Git context được tải *trước* Dockerfile

Khi lệnh build trỏ trực tiếp tới remote Git URL, BuildKit cần xác thực **trước khi chạy bất kỳ `RUN` nào**. Khi đó có cơ chế *pre-flight Git authentication* với các ID đã định nghĩa sẵn, chẳng hạn `GIT_AUTH_TOKEN` (và `GIT_AUTH_HEADER` khi cần chỉ định kiểu header). Ví dụ:

```bash
# GIT_AUTH_TOKEN được secret store/runner cung cấp; không ghi token ở đây.
docker buildx build \
  --secret id=GIT_AUTH_TOKEN,env=GIT_AUTH_TOKEN \
  -t private-git-context:local \
  https://github.com/example-org/private-repo.git
```

Secret dành cho bước tải Git context **khác** với secret mount sử dụng trong `RUN`. Nếu Dockerfile còn phải clone một repository khác, hãy cấp mount phù hợp cho lệnh đó; đừng giả định credential pre-flight tự có sẵn bên trong container build.

## 6. Tích hợp vào CI và Docker Compose

### Ví dụ GitHub Actions

Với runner dùng Docker Buildx, pipeline có thể đọc credential từ secret store của CI và chuyển vào build action. Đoạn sau giả định repository đã có script tải artifact như ở mục 4, quyền chạy workflow được kiểm soát và secret `REGISTRY_TOKEN` đã cấu hình:

```yaml
name: Container build
on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - name: Build image with temporary token
        uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          tags: example/app:ci
          secrets: |
            "registry_token=${{ secrets.REGISTRY_TOKEN }}"
```

Với cấu hình này, Dockerfile phải yêu cầu đúng `id=registry_token`. Cần quản lý quyền ai được sửa workflow/Dockerfile, bảo vệ nhánh và tránh cấp secret cho mã pull request không đáng tin cậy. Pin action tới commit đã xét duyệt khi cần kiểm soát rủi ro chuỗi cung ứng chặt hơn; kiểm tra cả chính sách lưu log, quyền của runner và builder.

### Ví dụ Docker Compose cho build

Khi dùng Compose, secret để **build** cần đặt dưới `build.secrets`, không nhầm với `services.<service>.secrets` dùng cho container khi chạy:

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - npmrc

secrets:
  npmrc:
    file: ../build-secrets/private.npmrc
```

Dockerfile tương ứng phải khai báo `RUN --mount=type=secret,id=npmrc,...`. File nguồn ở ví dụ nằm ngoài build context; cần bảo vệ file đó trên máy/runner và không commit. Chạy `docker compose build app` để build. Secret của Compose sẽ không tự xuất hiện khi container chạy; nhu cầu runtime phải được cấp và kiểm soát riêng.

## 7. Secret mount không loại bỏ mọi đường rò rỉ

| Kênh rủi ro | Cơ chế xảy ra | Biện pháp kiểm soát |
| --- | --- | --- |
| Image layer | `COPY` secret, ghi token vào file rồi commit layer | Chỉ mount trong `RUN`; kiểm tra artifact đầu ra; không sao chép secret |
| Build log / CI log | `echo`, `set -x`, debug HTTP, lỗi in header hoặc giá trị token | Tắt trace; mask log CI chỉ là lớp bổ sung; rà soát lệnh và script |
| Cache | Lệnh build ghi secret vào cache mount hoặc output; cache được export | Không cache credential; kiểm soát export/import cache, quyền truy cập builder |
| Metadata / history | Dùng secret qua `ARG`, `ENV` hoặc truyền trực tiếp trong lệnh | Dùng secret/SSH mount; kiểm tra `docker history` và image inspect |
| Artifact tạo ra | File cấu hình, binary hoặc báo cáo bị nhúng token trong lúc sinh | Kiểm tra đầu ra, quét secrets và hạn chế đường ghi |
| Mã hoặc builder không tin cậy | Dockerfile/script có thể đọc hoặc gửi credential đi | Chỉ cấp cho workflow, builder và mã đã thẩm định; đặc quyền tối thiểu |
| Credential quá rộng / quá lâu | Token bị lạm dụng sau khi build | Cấp scope chỉ đọc khi đủ, TTL ngắn, xoay vòng và thu hồi theo quy trình |
| Sai nhận thức về cache key | Nội dung secret thay đổi nhưng layer `RUN` vẫn được dùng lại từ cache | Chủ động vô hiệu cache ở bước cần chạy lại; kiểm tra artifact sau khi xoay token |

Một điểm dễ nhầm: **giá trị secret không được dùng làm thành phần khóa cache mặc định**. Nếu thay token mà Dockerfile và các input khác không đổi, BuildKit có thể tái dùng kết quả `RUN` đã cache. Khi thật sự phải tải lại dependency hoặc tái xác thực, có thể build với `--no-cache` hay dùng chiến lược vô hiệu cache không nhạy cảm. Không đưa token vào `ARG` chỉ để buộc cache thay đổi.

Secret mount cũng không đảm bảo package hoặc artifact tải về là đáng tin cậy: cần kết hợp khóa phiên bản, xác minh checksum/chữ ký, nguồn registry tin cậy, quét lỗ hổng và tạo SBOM theo quy trình bảo mật chuỗi cung ứng.

## 8. Thực hành: chứng minh secret có mặt khi build và biến mất sau RUN

Bài lab dùng một chuỗi giả, **không dùng credential thật**. Trong một thư mục thử nghiệm riêng, tạo ba file sau.

**`Dockerfile`**

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# Nếu không cấp secret demo thì build phải thất bại.
RUN --mount=type=secret,id=demo,required=true \
    test -s /run/secrets/demo

# Mount chỉ tồn tại trong RUN trước đó.
RUN test ! -e /run/secrets/demo

CMD ["sh", "-c", "test ! -e /run/secrets/demo && echo 'OK: secret absent at runtime'"]
```

**`.dockerignore`**

```gitignore
probe-secret.txt
.git
.env
```

**`probe-secret.txt`** (tạo cục bộ bằng chuỗi giả)

```bash
printf '%s' 'demo-only-not-a-real-credential' > probe-secret.txt
chmod 600 probe-secret.txt
```

Build và kiểm tra:

```bash
docker buildx build \
  --secret id=demo,src=./probe-secret.txt \
  --no-cache --load -t secret-lab:local .

docker run --rm secret-lab:local
docker history --no-trunc secret-lab:local
docker image inspect secret-lab:local --format '{{json .Config.Env}}'
```

**Kết quả mong đợi:** build thành công; khi chạy, container in `OK: secret absent at runtime`; trong history hoặc image config không có chuỗi bí mật giả. Kiểm tra history/config là bước rà soát cơ bản, **không chứng minh** mọi layer, cache và artifact đều không rò rỉ. Trong môi trường thực tế cần bổ sung quét secrets của artifact/image, kiểm tra cấu hình build cache và thử nghiệm trong CI.

Thử build lại **không cấp secret**:

```bash
docker buildx build --no-cache --load -t secret-lab:missing .
```

Lần này build phải lỗi tại bước `RUN` có `required=true` vì thiếu secret `demo`. Đây là cơ chế *fail closed*, tránh trường hợp build âm thầm chạy không xác thực rồi dùng dependency hoặc artifact không mong muốn. Sau thực hành, xóa file giả `probe-secret.txt` khỏi thư mục thử nghiệm.

### Câu hỏi kiểm tra sau lab

1. Nếu chuyển `RUN test ! -e /run/secrets/demo` vào cùng `RUN` đầu tiên, kết quả sẽ ra sao? Vì sao?
2. Vì sao `docker history` không đủ để chứng minh không lộ bí mật?
3. Đổi `id=demo` ở CLI thành `id=other` nhưng giữ Dockerfile cũ thì kỳ vọng lỗi gì?
4. Nếu script chạy trong `RUN` ghi nội dung secret vào `/app/output.json`, BuildKit có tự xóa file đó khỏi image không?
5. Nếu token đổi mà build vẫn dùng cache, muốn xác nhận đã tải artifact mới thì cần thay đổi quy trình thế nào?

**Gợi ý:** mount vẫn có trong toàn bộ thời gian của `RUN` đang dùng nó; tên ID phải khớp; dữ liệu do lệnh chủ động ghi vào filesystem đầu ra không được BuildKit tự phân loại là bí mật.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Build báo thiếu secret | `required=true` nhưng CLI/CI không truyền secret hoặc sai `id` | So khớp chính xác `id` và tên secret từ CI |
| Tool báo không thấy file xác thực | Sai `target`, đường dẫn package manager khác dự kiến | Xem tài liệu tool, mount tới đúng đường dẫn, kiểm tra quyền |
| Permission denied khi đọc secret | Bước build chạy user không có quyền đọc file mount | Dùng `uid`, `gid`, `mode` phù hợp, tránh mở quyền rộng |
| Biến môi trường secret rỗng | Biến ở client chưa được cấp, hoặc tên `env` không khớp | Kiểm tra sự tồn tại theo cách không in giá trị; đồng bộ tên ở CLI và Dockerfile |
| Dockerfile không nhận `env=...` | Dockerfile frontend/BuildKit quá cũ | Cập nhật frontend hoặc dùng file mount |
| SSH clone báo permission denied | Agent không chạy, key không được nạp/cấp quyền hoặc thiếu `--ssh` | Kiểm tra `ssh-add -l`, ACL repository và cờ `--ssh` |
| SSH báo host key verification failed | Thiếu hoặc sai host key đã xác minh | Cung cấp `known_hosts` đáng tin cậy; không tắt kiểm tra host key |
| Xoay credential nhưng bước tải không chạy lại | Kết quả `RUN` được tái sử dụng từ cache | Vô hiệu cache ở bước liên quan và xác minh phiên bản artifact |

Khi debug, chỉ kiểm tra **có/không có** secret (`test -s`), mã thoát và quyền truy cập. Tránh in giá trị token, nội dung file credential hoặc header HTTP lên terminal hay CI log. Nếu nghi đã lộ credential, thu hồi/xoay vòng theo quy trình ứng phó sự cố rồi rà soát image, cache, log và quyền truy cập registry.

## 10. Checklist áp dụng trong dự án

- [ ] Xác định rõ từng secret dùng khi build, mục đích, phạm vi truy cập và người/runner được cấp.
- [ ] Không đưa credential vào `ARG`, `ENV`, Dockerfile, build context, source control hoặc tham số dòng lệnh chứa giá trị literal.
- [ ] Dùng `RUN --mount=type=secret` hoặc `type=ssh`, có `required=true` cho bí mật bắt buộc; tách riêng xác thực remote Git context.
- [ ] Chỉ mount secret ở bước thực sự cần; kiểm soát script, dependency install và endpoint mạng được gọi ở bước đó.
- [ ] Bảo vệ file nguồn/secret store, giới hạn quyền runner và builder; ưu tiên credential ngắn hạn, ít quyền.
- [ ] Kiểm tra `.dockerignore`, log, image history, artifact, cache và cơ chế export cache; không coi multi-stage là biện pháp xử lý secret.
- [ ] Build thất bại có chủ đích khi thiếu credential; có kiểm tra hồi quy để phát hiện cấu hình truyền secret sai.
- [ ] Sau build, tiếp tục kiểm soát registry, quét image/SBOM, ký/xác minh artifact và cấp runtime secrets qua cơ chế vận hành riêng.

**Ghi nhớ:** BuildKit cho phép **cấp quyền truy cập tạm thời trong lúc build**, còn sự an toàn của secret vẫn phụ thuộc vào Dockerfile, script, builder, cache, CI và quy trình phân quyền. Kết quả cần đạt là một image có thể chạy đúng chức năng mà không mang theo thông tin xác thực đã dùng để tạo ra nó.
