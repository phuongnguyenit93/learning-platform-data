# Cấu hình runtime và quản lý thông tin nhạy cảm

## Vì sao ARG, ENV, layer và build log không phù hợp để lưu secret

Secret là dữ liệu cần được bảo vệ khỏi người hoặc tiến trình không có quyền, ví dụ mật khẩu database, access token, private key, credential tải dependency riêng, signing key và certificate có khóa riêng. Một Docker image có thể được lưu trong registry, cache build, máy developer, runner CI và nhiều môi trường triển khai. Nếu secret được đưa vào Dockerfile bằng `ARG`, `ENV`, `COPY`, ghi vào một layer hoặc in ra build log, dữ liệu có thể đi theo artifact và hệ thống lưu trữ lâu hơn dự kiến.

`ARG` phục vụ truyền tham số trong giai đoạn build; `ENV` lưu biến môi trường trong image configuration và có thể được cấp cho tiến trình lúc chạy. Các layer của image là những phần nội dung được lưu trữ và phân phối; xóa file ở một layer sau không xóa byte đã ghi trong layer trước. Build log có thể được lưu trong CI, hệ thống quan sát và lịch sử build. Những cơ chế này không cung cấp vòng đời secret, quyền truy cập chi tiết, rotation và thu hồi như một secret manager.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quản lý secret đúng cách bảo vệ cả chuỗi build lẫn container đang chạy: artifact chỉ chứa ứng dụng và cấu hình không nhạy cảm, còn secret được cấp vào đúng bước hoặc workload cần sử dụng.

### 1. Phân biệt cấu hình thông thường và secret

Không phải mọi cấu hình đều là secret. Tên service, port, log level, chế độ ứng dụng hoặc URL công khai có thể được quản lý như cấu hình thông thường. Mật khẩu, token, private key và dữ liệu có thể cấp quyền truy cập cần được bảo vệ như secret.

| Loại dữ liệu | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Cấu hình không nhạy cảm | `APP_PORT=8080`, `LOG_LEVEL=info` | Dockerfile `ENV` mặc định hoặc runtime configuration |
| Tham số build | `BUILD_MODE=release`, phiên bản toolchain | `ARG` hoặc tham số build có kiểm soát |
| Credential truy cập package private | npm token, Maven repository password | BuildKit secret mount hoặc SSH mount |
| Credential ứng dụng runtime | Database password, API token | Secret manager/orchestrator secret, mount file hoặc cơ chế identity |
| Khóa ký artifact | Private signing key | KMS/HSM hoặc signing service, cấp quyền ngắn hạn |
| Certificate public | CA certificate hoặc public certificate | Có thể đóng gói nếu phù hợp chính sách |
| Private key của certificate | TLS private key | Secret store, mount với quyền file hạn chế |

Một giá trị không trở thành an toàn chỉ vì tên biến có tiền tố `SECRET_` hoặc file nằm trong thư mục `secrets`. Cần xét nơi dữ liệu được lưu, ai có thể đọc, log nào được giữ, cache nào được chia sẻ và cách thu hồi khi credential bị lộ.

### 2. Vì sao `ARG` không phải kênh truyền secret?

`ARG` được dùng để truyền giá trị vào quá trình build:

```dockerfile
FROM alpine:3.20
ARG BUILD_MODE=release
RUN echo "Building in ${BUILD_MODE} mode"
```

Build argument được truyền bằng `--build-arg`:

```bash
docker build \
  --build-arg BUILD_MODE=release \
  -t example/app:1.0 .
```

`ARG` hữu ích cho phiên bản compiler, lựa chọn build profile hoặc tham số không bí mật. Nó không phải secret store vì giá trị có thể bị ghi lại trong metadata của quá trình build, image history, provenance hoặc log tùy builder, chế độ provenance và cách Dockerfile sử dụng biến.

Ví dụ không an toàn:

```dockerfile
FROM alpine:3.20
ARG PRIVATE_TOKEN
RUN curl -H "Authorization: Bearer ${PRIVATE_TOKEN}" \
    https://packages.example.com/private-artifact
```

Build:

```bash
docker build \
  --build-arg PRIVATE_TOKEN=very-sensitive-value \
  -t example/app:1.0 .
```

Giá trị có thể xuất hiện trong command history của shell, process invocation, build metadata hoặc log. Tùy builder và cách lệnh được thực thi, nội dung command sau khi thay biến có thể được lưu trong history hoặc được in ra. Kể cả khi `ARG` không trở thành biến môi trường runtime trong image cuối, điều đó không có nghĩa giá trị đã được bảo vệ trong suốt quá trình build.

Một số công cụ build tạo provenance chứa thông tin về tham số build. Chế độ provenance và mức chi tiết có thể khác nhau; không nên dựa vào giả định rằng một builder cụ thể sẽ luôn loại bỏ mọi build argument khỏi metadata. Hãy xem build arguments là dữ liệu có thể bị lộ và không truyền credential qua chúng.

### 3. Vì sao `ENV` không phù hợp để lưu secret?

Chỉ thị `ENV` lưu giá trị vào image configuration:

```dockerfile
FROM alpine:3.20
ENV APP_ENV=production
ENV DATABASE_PASSWORD=super-secret-password
```

`APP_ENV` là cấu hình không nhạy cảm có thể hợp lý làm mặc định. `DATABASE_PASSWORD` là secret và không nên được ghi vào Dockerfile. Giá trị `ENV` có thể được xem trong image configuration và được cung cấp cho tiến trình khi container chạy.

Có thể kiểm tra metadata image:

```bash
docker image inspect \
  --format '{{json .Config.Env}}' \
  example/app:1.0
```

Người có quyền đọc image hoặc truy cập Docker daemon có thể xem cấu hình này. Khi container được tạo, biến môi trường còn có thể xuất hiện trong cấu hình container, công cụ inspect, môi trường tiến trình hoặc dữ liệu chẩn đoán tùy quyền hệ thống.

Ngay cả khi không bake secret vào image mà truyền lúc chạy:

```bash
docker run -e DATABASE_PASSWORD=super-secret-password example/app:1.0
```

secret vẫn được đưa vào môi trường của container. Process có đủ quyền trên host/container có thể đọc môi trường tiến trình qua các giao diện hệ điều hành; công cụ debug, crash dump, telemetry hoặc log ứng dụng cũng có thể vô tình ghi lại giá trị. Một số nền tảng và workload vẫn dùng environment variable để cấp secret vì lý do tương thích, nhưng cần hiểu phạm vi truy cập và ưu tiên cơ chế secret file/secret manager khi phù hợp.

### 4. Vì sao xóa secret ở layer sau không xóa dữ liệu cũ?

Docker image thường được tạo từ nhiều filesystem layer. Một instruction có thể tạo layer chứa file; instruction sau tạo layer khác thể hiện thay đổi. Khi một file được tạo trong layer trước rồi bị xóa trong layer sau, layer cũ vẫn chứa dữ liệu gốc. Layer sau chỉ ghi nhận thao tác xóa (ví dụ whiteout trong cơ chế overlay); nó không sửa ngược nội dung layer trước.

Ví dụ sai:

```dockerfile
FROM alpine:3.20
COPY credentials.txt /root/credentials.txt
RUN use-credentials && rm -f /root/credentials.txt
```

File credential đã được ghi vào layer do `COPY` tạo. `rm` trong layer sau làm file biến mất khỏi góc nhìn filesystem cuối, nhưng byte trong layer cũ vẫn có thể được trích xuất khi người khác tải image và phân tích các layer. Image history hoặc cache cũng có thể giữ dấu vết liên quan.

Một biến thể cũng không an toàn:

```dockerfile
RUN echo "$PRIVATE_TOKEN" > /tmp/token \
    && use-token /tmp/token \
    && rm -f /tmp/token
```

Nếu toàn bộ lệnh nằm trong cùng một `RUN`, việc xóa file trước khi instruction kết thúc có thể khiến file không xuất hiện trong filesystem snapshot cuối của layer, nhưng secret vẫn có thể bị lộ qua command, shell trace, process list, log, cache hoặc output mà lệnh tạo ra. Không dùng cách ghi secret vào filesystem tạm rồi xóa như một biện pháp bảo vệ.

Quy tắc quan trọng: không đưa secret vào build context, `COPY`, `ADD`, `ARG`, `ENV` hoặc command có khả năng ghi secret vào layer. Multi-stage build không tự sửa được việc secret đã bị ghi vào một layer hoặc metadata có thể truy cập.

### 5. Vì sao build log không phải nơi lưu secret?

Build log thường được lưu ở nhiều nơi: terminal developer, CI job log, log của build service, hệ thống quan sát, artifact debug hoặc lịch sử job. Log có thể được chia sẻ với người có quyền đọc pipeline, tải về để điều tra hoặc giữ theo chính sách retention dài hơn dự kiến.

Các tình huống dễ làm lộ secret:

- `echo`, `printf` hoặc `cat` in credential ra stdout/stderr.
- Shell bật `set -x` khiến command và giá trị biến được mở rộng rồi in ra.
- Package manager chạy chế độ verbose và in URL có token hoặc nội dung `.npmrc`/`settings.xml`.
- Script ghi toàn bộ environment khi debug.
- Lệnh thất bại tạo stack trace hoặc error message chứa header, URL hay credential.
- CI runner lưu command line, environment dump hoặc log upload.
- Công cụ build ghi command đã mở rộng biến vào history hoặc metadata.

Ví dụ không an toàn:

```bash
set -x
echo "Using token: $PACKAGE_TOKEN"
curl -H "Authorization: Bearer $PACKAGE_TOKEN" \
  https://packages.example.com/private
```

Không bật trace cho đoạn xử lý secret. Không in giá trị để xác nhận secret đã được nạp; hãy kiểm tra sự hiện diện bằng thông tin không nhạy cảm, ví dụ trạng thái thành công/thất bại hoặc tên secret identifier.

Masking trong CI chỉ là lớp giảm rủi ro. Nó có thể không che được secret đã biến đổi, encode, cắt chuỗi, chia nhỏ, in trong stack trace hoặc xuất hiện trong artifact. Không dựa vào masking để hợp thức hóa việc ghi secret vào log.

### 6. Build context và cache cũng cần được bảo vệ

Docker client hoặc builder cần nhận build context để thực thi Dockerfile. Nếu thư mục làm việc chứa `.env`, private key, token file hoặc credential cá nhân mà không được loại trừ, dữ liệu có thể được gửi tới builder và có thể bị đưa vào cache hoặc layer nếu instruction sao chép toàn bộ context.

Ví dụ nguy hiểm:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci && npm run build
```

Nếu context có `.npmrc` chứa token, file đó có thể bị copy vào layer. Thêm `.dockerignore` để loại trừ các file không được gửi vào build context:

```text
.git
.env
.env.*
*.pem
*.key
secrets/
.npmrc
settings.xml
```

Danh sách cần điều chỉnh theo dự án. Nếu build cần file cấu hình package private, hãy cung cấp qua BuildKit secret mount thay vì copy file credential vào context. `.dockerignore` là biện pháp phòng ngừa bổ sung; nó không thay thế secret manager và không loại bỏ secret đã được commit vào Git hoặc được lưu trong hệ thống khác.

Build cache có thể được tái sử dụng giữa các lần build và runner. Nếu secret bị ghi vào layer, cache export hoặc artifact, việc xóa file ở layer cuối không bảo đảm xóa mọi bản sao. Cần thiết kế lệnh build để secret chỉ được mount trong phạm vi cần thiết và không bị sao chép vào output.

### 7. Dùng BuildKit secret mount cho credential chỉ cần lúc build

BuildKit cung cấp secret mount cho một instruction `RUN`. Secret được cấp vào filesystem tạm trong lúc instruction thực thi; nó không được thêm vào image layer theo cách thông thường chỉ vì được mount. Cần bật cú pháp Dockerfile hỗ trợ BuildKit:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist /usr/share/nginx/html
```

Truyền secret khi build:

```bash
docker build \
  --secret id=npmrc,src=/secure/path/npmrc \
  -t web-app:1.0 .
```

BuildKit mount file secret tại `/root/.npmrc` chỉ trong instruction `RUN npm ci`. File không được copy vào runtime stage. Thuộc tính `required=true` yêu cầu secret phải có; nếu không, build thất bại thay vì tiếp tục với cấu hình thiếu.

Secret mount hỗ trợ các tùy chọn như `target`, `uid`, `gid`, `mode` để kiểm soát vị trí và quyền đọc. Dùng đường dẫn chỉ tiến trình cần credential mới có thể đọc. Sau instruction, mount được gỡ khỏi môi trường build step.

Secret mount không ngăn script tự in secret, copy file secret sang thư mục output hoặc gửi secret tới server không đáng tin cậy. Lệnh sử dụng secret vẫn phải được viết cẩn thận, không bật shell trace và không ghi credential vào log/cache/artifact.

### 8. Dùng SSH mount để tải source hoặc dependency private

Nếu build cần clone repository private, BuildKit hỗ trợ SSH mount để chuyển tiếp SSH agent hoặc key theo cơ chế mount thay vì `COPY` private key vào image.

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS source
RUN apk add --no-cache git openssh-client
RUN install -d -m 0700 /root/.ssh
RUN ssh-keyscan github.com >> /root/.ssh/known_hosts
RUN --mount=type=ssh \
    git clone git@github.com:example-org/private-library.git /src
```

Build với SSH agent:

```bash
docker build --ssh default -t private-build:1.0 .
```

SSH mount cho phép lệnh trong build step sử dụng agent được chuyển tiếp mà không cần sao chép private key vào layer. Chỉ cấp key/agent có quyền repository cần thiết; không dùng agent chứa nhiều credential hơn nhu cầu. `ssh-keyscan` trong ví dụ giúp tạo known_hosts nhưng trong môi trường bảo mật cao nên xác minh host key theo nguồn tin cậy thay vì tin mù quáng dữ liệu vừa quét.

### 9. Phân biệt secret lúc build và secret lúc runtime

Build secret chỉ cần để tạo artifact, ví dụ token tải dependency private. Runtime secret cần cho ứng dụng khi container đang chạy, ví dụ database password hoặc API credential. Hai nhóm có vòng đời và đối tượng tiêu thụ khác nhau.

| Đặc điểm | Build secret | Runtime secret |
|---|---|---|
| Thời điểm cần | Trong một hoặc vài build step | Khi workload đang chạy |
| Ví dụ | npm token, Maven repository credential, SSH agent | Database password, API key, TLS private key |
| Cơ chế phù hợp | BuildKit `RUN --mount=type=secret` hoặc `--mount=type=ssh` | Secret manager, orchestrator secret, file mount hoặc workload identity |
| Có nên nằm trong image? | Không | Không |
| Vòng đời | Cấp cho job build và thu hồi/rotation theo pipeline | Cấp theo workload, môi trường và vòng đời ứng dụng |

Không tái sử dụng build secret làm runtime secret chỉ vì cùng truy cập một dịch vụ. Pipeline build và ứng dụng production có trách nhiệm khác nhau; nên cấp credential riêng, scope hẹp và thời hạn phù hợp.

### 10. Cấp runtime secret dưới dạng file

Nhiều ứng dụng hỗ trợ đọc secret từ file, ví dụ `/run/secrets/db_password`. Cách này giúp tránh đưa giá trị trực tiếp vào command line hoặc Dockerfile.

Với Docker Swarm, secret được quản lý bởi Swarm và được mount vào service task tại `/run/secrets`:

```bash
printf '%s' "$DB_PASSWORD" | docker secret create db_password -

docker service create \
  --name orders-api \
  --secret db_password \
  my-company/orders-api:1.0
```

Ứng dụng đọc file `/run/secrets/db_password`. Swarm quản lý secret trong control plane và cấp cho task được phép; cần bảo vệ manager node, quyền quản trị cluster và backup. Không in nội dung file secret vào log.

Với Docker Compose local, có thể khai báo secret từ file:

```yaml
services:
  api:
    image: my-company/orders-api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

```text
/run/secrets/db_password
```

Trong Compose local, file-backed secret có thể được triển khai bằng cơ chế mount từ host; đặc tính mã hóa và quản lý khác với Docker Swarm secrets. Không nên giả định mọi chế độ Compose có cùng bảo đảm bảo mật như Swarm hoặc secret manager chuyên dụng. Bảo vệ file nguồn trên host, quyền truy cập, backup và quyền của Docker daemon.

Nếu ứng dụng chỉ nhận biến môi trường, có thể cần adapter hoặc entrypoint đọc secret file rồi chuyển vào cấu hình ứng dụng. Hãy hạn chế việc in environment và không để giá trị xuất hiện trong log. Ưu tiên ứng dụng hỗ trợ trực tiếp biến dạng `_FILE` hoặc đường dẫn secret nếu có.

### 11. Kubernetes Secret và external secret manager

Kubernetes có đối tượng Secret để cung cấp dữ liệu nhạy cảm cho Pod dưới dạng volume hoặc environment variable. Dữ liệu trong manifest thường được biểu diễn Base64; Base64 chỉ là encoding, không phải encryption. Cần cấu hình encryption at rest cho datastore, RBAC hạn chế quyền đọc Secret, bảo vệ etcd backup và dùng TLS cho API server.

Ví dụ mount Secret thành file:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db
type: Opaque
stringData:
  password: replace-with-secret-managed-value
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  containers:
    - name: api
      image: my-company/orders-api:1.0
      volumeMounts:
        - name: db-secret
          mountPath: /run/secrets/db
          readOnly: true
  volumes:
    - name: db-secret
      secret:
        secretName: orders-db
        defaultMode: 0400
```

Ví dụ trên chỉ minh họa cấu trúc resource; không commit giá trị thật vào YAML hoặc Git. Trong hệ thống thực tế, tạo Secret từ secret manager hoặc pipeline bảo mật, hạn chế ai được `get/list/watch` Secret và kiểm soát quyền trên namespace.

Với cloud secret manager, có thể dùng workload identity, CSI driver hoặc external secrets controller để mount/đồng bộ secret vào workload. Ưu điểm là secret có nguồn quản lý tập trung, rotation và audit; cần kiểm tra cơ chế cache, đồng bộ, refresh và thời điểm ứng dụng đọc lại secret khi giá trị thay đổi.

### 12. Vì sao multi-stage build không tự bảo vệ secret?

Multi-stage build giúp loại bỏ toolchain và file không cần khỏi runtime image, nhưng không phải cơ chế xóa lịch sử hoặc bí mật. Nếu secret được `COPY` hoặc ghi vào layer trong stage build, stage đó có thể vẫn tồn tại trong build cache, registry cache hoặc artifact trung gian được export.

Ví dụ không an toàn:

```dockerfile
FROM alpine:3.20 AS build
COPY private-key.pem /tmp/private-key.pem
RUN sign-artifact /tmp/private-key.pem \
    && rm -f /tmp/private-key.pem

FROM scratch AS runtime
COPY --from=build /out/app /app
```

Image runtime cuối không chứa private key qua `COPY --from`, nhưng layer của stage build và cache có thể chứa key. Nếu pipeline export cache cho registry hoặc dùng chung builder, người có quyền đọc cache có thể tiếp cận dữ liệu nhạy cảm. Giải pháp là không đưa key vào context/layer ngay từ đầu; dùng signing service, KMS/HSM hoặc secret mount phù hợp.

Multi-stage build là kỹ thuật đóng gói artifact. Secret management là bài toán danh tính, quyền truy cập, phân phối, rotation, audit và thu hồi. Hai cơ chế bổ trợ nhau nhưng không thay thế nhau.

### 13. Các cách truyền secret cần tránh

| Cách làm | Rủi ro | Cách thay thế |
|---|---|---|
| `ARG TOKEN=...` | Có thể xuất hiện trong build metadata, history, provenance hoặc log | BuildKit secret mount |
| `ENV PASSWORD=...` | Lưu trong image config và có thể được đọc bằng inspect | Runtime secret manager hoặc secret file mount |
| `COPY .env /app/.env` | File secret đi vào build context/layer | `.dockerignore` và cấp secret lúc chạy |
| `COPY private-key.pem` rồi `rm` | Byte còn trong layer/cache cũ | KMS/HSM, signing service hoặc secret mount |
| `RUN echo "$TOKEN"` | In trực tiếp vào build log | Không in secret; kiểm tra trạng thái không nhạy cảm |
| `RUN set -x ...` | Shell trace có thể lộ giá trị đã mở rộng | Tắt xtrace ở đoạn xử lý secret |
| Đưa token vào URL | URL có thể xuất hiện trong log, proxy hoặc error | Dùng credential helper/header qua secret mount, tránh log |
| Ghi secret vào artifact/cache | Cache và artifact được chia sẻ ngoài ý muốn | Chỉ dùng secret trong bước cần thiết, kiểm tra output |
| Dùng chung credential cá nhân cho CI và production | Khó audit, scope rộng, khó thu hồi độc lập | Service account/workload identity riêng |

### 14. Quy trình xử lý secret an toàn trong build

Một quy trình build có thể áp dụng các bước:

1. **Xác định dependency cần xác thực:** package registry, Git repository, artifact store hoặc signing service.
2. **Tạo danh tính riêng cho build job:** token ngắn hạn hoặc workload identity, chỉ có quyền đọc dependency cần thiết.
3. **Cấp secret qua BuildKit:** dùng secret mount hoặc SSH mount, không truyền qua `ARG`/`ENV`.
4. **Giới hạn instruction:** chỉ mount secret ở `RUN` thực sự cần credential.
5. **Tắt trace và lọc log:** không in environment, credential, header hoặc URL chứa token.
6. **Kiểm soát output:** không copy secret vào artifact, cache hoặc image layer.
7. **Giới hạn cache access:** chỉ chia sẻ build cache với builder/nhóm tin cậy; không export cache có dữ liệu nhạy cảm.
8. **Thu hồi hoặc hết hạn credential:** dùng token có TTL phù hợp và rotation tự động.
9. **Kiểm tra artifact:** quét image/layer và kiểm tra metadata để phát hiện secret bị đưa nhầm vào image.

### 15. Quy trình cấp secret lúc runtime

Với workload đang chạy, có thể áp dụng quy trình:

1. **Tạo secret trong hệ thống quản lý tập trung:** lưu giá trị và metadata owner, mục đích, expiry.
2. **Tạo identity cho workload:** service account, cloud role hoặc workload identity riêng.
3. **Cấp quyền tối thiểu:** chỉ cho phép đọc secret cần thiết trong đúng namespace/project/environment.
4. **Mount hoặc cung cấp qua API:** ưu tiên file mount/secret volume hoặc SDK secret manager.
5. **Giới hạn quyền file:** chỉ user/group của tiến trình cần đọc được secret.
6. **Tránh log:** không ghi secret vào startup log, exception, metrics label hoặc tracing span.
7. **Rotation:** cập nhật secret theo lịch và bảo đảm ứng dụng có thể reload hoặc rollout có kiểm soát.
8. **Thu hồi:** xóa quyền hoặc credential khi workload bị thay thế, nghi ngờ bị xâm nhập hoặc hết mục đích sử dụng.
9. **Audit:** ghi nhận danh tính nào truy cập secret, lúc nào và từ workload nào.

Secret rotation có thể yêu cầu cập nhật connection pool hoặc khởi động lại ứng dụng. Thiết kế ứng dụng để đọc secret file khi startup hoặc reload an toàn theo cơ chế được hỗ trợ. Không giả định mọi secret volume đều tự động cập nhật ngay lập tức hoặc ứng dụng tự đọc lại file khi nội dung đổi.

### 16. Phát hiện và xử lý khi secret đã bị lộ

Nếu secret đã xuất hiện trong image layer, build log, Git history hoặc cache, xóa dòng Dockerfile hay xóa file ở commit mới không đủ để bảo đảm secret đã được thu hồi.

Quy trình phản ứng:

1. **Thu hồi hoặc rotate ngay:** vô hiệu hóa token/password/key cũ tại hệ thống cấp quyền; ưu tiên ngăn credential tiếp tục sử dụng được.
2. **Xác định phạm vi:** kiểm tra repository, tag, digest, build job, cache, log, artifact và nơi đã tải image.
3. **Giới hạn truy cập:** khóa hoặc giảm quyền đọc log/cache/image bị ảnh hưởng nếu cần.
4. **Phát hành lại artifact:** build image mới sau khi loại bỏ đường đưa secret vào; kiểm tra layer và metadata.
5. **Dọn bản sao theo chính sách:** xử lý image tag, cache, artifact và log có chứa secret; lưu bằng chứng điều tra phù hợp.
6. **Kiểm tra hoạt động bất thường:** audit log của registry, secret manager, package registry và dịch vụ mà credential truy cập.
7. **Cải thiện pipeline:** thêm secret scanning, policy chặn `ARG`/`ENV` nhạy cảm, log redaction và credential ngắn hạn.

Thu hồi credential là ưu tiên vì image hoặc log đã được tải có thể còn bản sao ngoài hệ thống kiểm soát. Xóa tag khỏi registry không bảo đảm mọi bản sao local hoặc cache biến mất.

### 17. Checklist kiểm soát secret trong container lifecycle

- [ ] Không truyền mật khẩu, token hoặc private key qua `ARG`.
- [ ] Không bake secret vào `ENV` hoặc image configuration.
- [ ] Không `COPY` secret file vào build context/layer.
- [ ] `.dockerignore` loại trừ `.env`, key, credential và thư mục secret không cần cho build.
- [ ] Dùng BuildKit secret/SSH mount cho bước build cần xác thực.
- [ ] Không bật shell trace hoặc in environment khi xử lý secret.
- [ ] Kiểm tra lệnh build không copy secret vào artifact hoặc cache.
- [ ] Không dựa vào xóa file ở layer sau hoặc multi-stage build để xóa secret đã lộ.
- [ ] Dùng secret manager/orchestrator secret cho runtime credential.
- [ ] Tạo service account/workload identity riêng, quyền tối thiểu và TTL ngắn.
- [ ] Giới hạn quyền đọc log, cache, registry và secret store.
- [ ] Có rotation, thu hồi, audit và quy trình phản ứng khi secret bị lộ.
- [ ] Quét image và kiểm tra artifact trước khi phát hành.

`ARG`, `ENV`, image layer và build log đều phục vụ build hoặc cấu hình ứng dụng, không cung cấp vòng đời bảo mật cho secret. Giá trị đưa vào `ARG` có thể xuất hiện trong metadata hoặc log; `ENV` được lưu trong image configuration; file đã ghi vào layer vẫn có thể tồn tại dù bị xóa ở layer sau; build log có thể được lưu và chia sẻ rộng. Dùng BuildKit secret/SSH mount cho credential chỉ cần lúc build, secret manager hoặc orchestrator secret cho runtime, cùng với quyền tối thiểu, rotation và audit để secret chỉ được cấp cho đúng workload ở đúng thời điểm.
