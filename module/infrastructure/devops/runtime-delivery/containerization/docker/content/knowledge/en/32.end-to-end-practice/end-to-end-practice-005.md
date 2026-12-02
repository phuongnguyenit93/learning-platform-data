# Kiểm chứng bí mật dựng không nằm trong nội dung image

Một nhóm cần tải thư viện riêng từ registry trong bước `docker build`. Họ truyền access token qua `--build-arg TOKEN=...`, dùng `RUN` viết token vào tệp cấu hình, cài dependencies, rồi chạy `RUN rm -f ...`. Ứng dụng vẫn khởi động, và khi vào container, tệp chứa token đã biến mất. Nhóm kết luận image an toàn.

Kết luận đó có thể **sai nghiêm trọng**. Docker image thường gồm nhiều lớp filesystem bất biến. Nếu một lệnh `RUN` đã tạo file chứa token rồi một lệnh `RUN` *khác* xóa nó, layer trước vẫn có bytes của token. Docker chỉ ghi lại một lớp xóa (whiteout) ở layer sau; bất kỳ ai có quyền tải/đọc image có thể phân tích các layer bên dưới. Ngoài filesystem, token còn có thể nằm ở `ENV`, image history, metadata/provenance của build, log của package manager hoặc CI.

Giải pháp được đề xuất là BuildKit `RUN --mount=type=secret`, nhưng ngay cả khi dùng đúng cú pháp, phải **kiểm chứng** output và hành vi của công cụ tiêu thụ secret: một lệnh `cp`, `echo`, plugin ghi debug log hay cache phụ thuộc vẫn có thể vô tình đưa secret vào layer.

Bài thuộc chương **Thực hành tổng hợp** của module Docker: kết hợp Dockerfile/BuildKit, image/layers, bảo mật chuỗi cung ứng, CI/CD, registry và xử lý sự cố. Bạn sẽ tự xây hai image local bằng **marker hoàn toàn giả**, quan sát điều gì có thể bị lộ, thực hiện kiểm tra trên các tầng khác nhau và tạo checklist kiểm chứng để áp dụng trong pipeline. **Không sử dụng credential thật trong lab.**

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **build secret**, **runtime secret**, **build argument**, **environment variable**, **secret mount** và **SSH mount**.
2. Giải thích vì sao **xóa tệp ở Dockerfile layer sau không xóa bytes trong layer trước**.
3. Nhận diện nơi secret có thể xuất hiện: final rootfs, image config/ENV, layer tar, image history, Dockerfile, context, build cache, provenance/attestations và logs.
4. Sử dụng BuildKit `RUN --mount=type=secret,id=...,required=true` với nguồn secret file hoặc environment phù hợp.
5. Thiết kế lệnh build **không in secret ra terminal** và không đưa giá trị secret vào `ARG`, `ENV`, `LABEL`, `RUN echo` hoặc `COPY`.
6. Kiểm chứng image bằng `docker run`, `docker image inspect`, `docker history --no-trunc`, `docker save`, quét raw archive và từng layer.
7. Phân biệt **phát hiện marker không có** với **chứng minh không có mọi khả năng rò rỉ**, biết giới hạn của quét literal-string.
8. Bổ sung gates trong CI để so image build, kiểm soát cache/log/provenance, xử lý false negative và giữ evidence hợp lý.
9. Thực hành đối chứng **bad image** và **good image** trên Docker sandbox, dùng sentinel giả, không push registry và không tạo file secret thật.
10. Đề xuất cách phản ứng khi phát hiện secret thật từng được đóng vào image đã push, bao gồm thu hồi, xoay credential và xác định phạm vi lộ.

## 1. Xác định “bí mật dựng” là gì

**Build secret** là dữ liệu nhạy cảm chỉ cần khi tạo image, không được lưu trong image cuối hoặc phát tán cho người dùng image. Ví dụ:

- Token truy cập private package registry (npm, PyPI, Maven, NuGet).
- SSH agent/socket dùng `git clone` một repository riêng.
- Credential truy cập source/package mirror.
- API key tạm dùng lấy artifact từ hệ thống có bảo vệ.
- Chứng thư/khóa phục vụ một bước ký hoặc giải mã **chỉ khi thiết kế cho phép**, nhưng phải phân tích trust boundary của builder.

Khác với build secret, **runtime secret** cần khi container đang chạy, ví dụ DB password hoặc API token để gọi service khác. Runtime secret nên được truyền theo cơ chế secrets manager/Swarm secrets/volume/identity phù hợp; không cố đóng gói nó vào image để “dễ triển khai”.

| Dữ liệu | Cần lúc nào? | Cách xử lý thông thường |
| --- | --- | --- |
| `NODE_ENV=production` | Build/runtime config không nhạy cảm | `ARG`/`ENV` tùy semantics |
| `APP_VERSION=1.4.0` | Ghi metadata release | OCI label hoặc `ARG` không nhạy cảm |
| Token đọc registry riêng | Chỉ trong một bước `RUN` | BuildKit secret mount |
| SSH key để clone private repo | Chỉ trong build step | BuildKit SSH mount/agent forwarding và host trust |
| Database password production | Khi ứng dụng chạy | Runtime secrets/secret manager, không `ENV` trong image |
| Signing key dài hạn | Khi ký artifact | Ưu tiên ký ngoài Dockerfile trong hệ thống signing chuyên dụng |
| Git commit SHA | Metadata truy vết | Có thể ghi trong label/provenance; **không phải secret** |

**Tiêu chí chính:** không để giá trị bí mật trở thành một phần của **artifact được chia sẻ**. “Có thể xóa file sau build” không đủ.

## 2. Threat model: ai có thể xem được image?

Một image có thể được:

- Push lên registry nội bộ hoặc public.
- Pull bởi developers, CI runners, production nodes và scanner.
- Lưu trên host Docker Engine, backup/registry mirror hoặc cache.
- Trích xuất bằng `docker save` hoặc công cụ phân tích OCI archive.
- Quét bởi security scanners/SBOM/provenance pipelines.
- Sao chép sang môi trường sandbox, testing hoặc vendor khác.

Nếu một người có quyền **pull image**, họ thường có khả năng phân tích manifests, image configuration và layers. Đừng cho rằng không có quyền `docker exec` vào container production thì không thể đọc các bytes đã đóng trong image.

### Ranh giới tin cậy cần ghi lại

```mermaid
flowchart LR
  D["Developer / CI secrets store"] --> C["CI runner: nhận secret theo scope"]
  C --> B["BuildKit builder: secret mount tạm thời"]
  B --> R["OCI image/layers + metadata"]
  R --> G["Registry, scanner, mirror"]
  G --> P["Production nodes"]
  C --> L["CI logs/artifacts"]
  B --> K["Builder cache"]
  B --> A["Attestations/provenance"]
```

**Mục tiêu kiểm chứng** là không để **giá trị secret** chảy từ CI/builder sang image, metadata/cache/log được phát hành. Mỗi đường nối là một điểm cần đánh giá.

### Câu hỏi trước khi chọn phương pháp

1. Secret lấy từ đâu? Vault, CI credential store, file developer hay SSH agent?
2. Builder chạy ở đâu? local Engine, Docker Desktop Linux VM, Buildx `docker-container`, Kubernetes hoặc remote builder?
3. Ai có quyền dùng/đọc builder/cache/CI logs?
4. Artifact cuối được push vào registry nào? Có image index, attestations và exported cache không?
5. Lệnh trong `RUN` có thể log secret, copy vào artifact, ghi cache hoặc gửi tới bên thứ ba không?
6. Cần bảo vệ cả **build-time leak** hay chỉ image final? Trong thực tế phải xét cả hai.
7. Secret có thời hạn/token scope ngắn không? Có thể xoay ngay khi phát hiện lộ không?

## 3. Cấu tạo image: config, history và nhiều filesystem layers

Image không chỉ là thư mục được thấy khi chạy `docker run`. Một image OCI/Docker gồm configuration, manifest/index và các layer:

```text
Image reference / manifest (hoặc multi-platform index)
    |
    +--> image config
    |      +--> Env, Cmd, Entrypoint, Labels, User, WorkingDir
    |      +--> history / build steps metadata
    |
    +--> filesystem layer L1: base OS
    +--> filesystem layer L2: copy/download/install
    +--> filesystem layer L3: delete/modify previous paths
    |
    +--> cuối cùng: filesystem hợp nhất khi tạo container
```

Runtime thấy một filesystem hợp nhất. Nhưng các layer bên dưới vẫn là các đối tượng riêng trong registry/image archive.

### Ba câu hỏi hoàn toàn khác nhau

| Câu hỏi | Nguồn bằng chứng | Điểm mù |
| --- | --- | --- |
| “Tệp token còn trong **final rootfs** không?” | `docker run` kiểm tra file/path | Không thấy dữ liệu đã bị che/xóa ở layer trước |
| “Value token có trong **image configuration/history** không?” | `docker image inspect`, `docker history --no-trunc` | Không quét bytes trong filesystem layers |
| “Value token có trong **bất kỳ layer tar** nào không?” | `docker save`/OCI tooling, scan extracted layers | Không bao trùm CI logs, exported cache hoặc mã hóa/biến đổi |

Một kiểm tra hiệu quả phải đi qua **cả ba tầng**, và thêm bằng chứng pipeline nếu image được build/push.

## 4. Whiteout và vì sao `RUN rm` không sửa được layer cũ

Xét Dockerfile:

```dockerfile
FROM alpine:3.23
ARG TOKEN
RUN printf '%s' "$TOKEN" > /root/token.txt
RUN rm -f /root/token.txt
CMD ["sh"]
```

Logic layer:

```text
L0 base image
  |
L1 tạo /root/token.txt, chứa TOKEN ở bytes của layer L1
  |
L2 xóa /root/token.txt bằng whiteout / metadata xóa
  |
Final merged FS: không nhìn thấy /root/token.txt
Nhưng L1 vẫn có TOKEN
```

### Vì sao lại như vậy?

Một layer là lớp thay đổi theo cơ chế phân phối image, không phải một commit được phép sửa lại layer đã phát hành. Xóa file ở layer sau có thể thêm marker **whiteout**, khiến đường dẫn bị ẩn trong filesystem hợp nhất. Nó không ghi đè hay loại bỏ bytes ở layer cũ.

Do đó:

- `docker run IMAGE test ! -e /root/token.txt` **có thể pass**.
- `docker save IMAGE` sau đó quét image archive **vẫn có thể tìm thấy TOKEN**.
- Registry đã có bản image cũ thì xóa local tags không bảo đảm đối tượng trên registry/mirrors biến mất.
- Multi-stage build có thể tránh mang layer chứa secret vào final stage, **nếu** final artifact không copy thông tin nhạy cảm hoặc đưa nó vào metadata; tuy nhiên intermediate stage/cache/CI logs vẫn cần kiểm soát.

**Quy tắc:** đừng tạo layer chứa secret ngay từ đầu. Không chữa lỗi bằng `RUN rm` ở một layer khác.

## 5. `ARG` và `ENV` không phải công cụ giữ secret

| Dockerfile | Vai trò chuẩn | Vì sao không phù hợp cho credential |
| --- | --- | --- |
| `ARG FOO` | Tham số build | Có thể lộ trong image history/provenance, build trace/log/cache hoặc lệnh |
| `ENV FOO=...` | Cấu hình môi trường của image và descendants | Giá trị có thể tồn tại trong `image.Config.Env` và containers tạo từ image |
| `LABEL ...` | Metadata của image | Bất kỳ ai có image có thể đọc label |
| `RUN echo "$FOO"` | Ghi stdout hoặc chuyển biến vào file | Log CI/layer sẽ chứa giá trị |
| `COPY credentials.json ...` | Sao chép file từ build context | Nội dung file được đưa vào layer |
| `RUN curl -u user:pass ...` | Dùng literal credential trong Dockerfile/lệnh | Lộ command/build log/history/các hệ thống giám sát |
| `RUN --mount=type=secret,...` | Cung cấp secret tạm cho một RUN step | Cơ chế được thiết kế để tránh lưu secret vào layer, **nếu consumer không copy/log** |

### `ARG` khác `ENV` ở điểm nào?

`ARG` chủ yếu được dùng trong quá trình build; `ENV` tồn tại trong image config và thường được container thừa hưởng khi chạy. Nhưng việc `ARG` không tự xuất hiện ở `Config.Env` **không có nghĩa** giá trị của nó an toàn: BuildKit/metadata/history và các lệnh sử dụng nó vẫn có thể làm lộ.

Một image có `ENV API_TOKEN=...` không được “rửa sạch” chỉ bằng `RUN unset API_TOKEN`: `unset` ảnh hưởng shell của bước đó, **không loại giá trị khỏi image config** đã khai báo bằng `ENV`.

## 6. Build context và `.dockerignore`: ngăn secret được gửi vào builder

Nếu bạn chạy:

```bash
docker build -t myapp:dev .
```

dấu `.` xác định **build context**. Files trong context có thể được dùng bởi `COPY`/`ADD`; việc `COPY . .` đặc biệt nguy hiểm nếu workspace chứa:

```text
.env
.env.production
npm-debug.log
.npmrc
.pypirc
.aws/credentials
id_rsa
private-key.pem
config-with-token.json
```

### Ví dụ `.dockerignore` phòng vệ

```dockerignore
.git
.env
.env.*
*.pem
*.key
id_rsa*
.npmrc
.pypirc
.aws
**/secrets/**
**/*-debug.log
**/.env
**/.env.*
```

Đây là **ví dụ khởi đầu**, không thay audit thực tế. Cần tùy ngữ cảnh vì có thể có các file `.env.example` không nhạy cảm được dùng cho docs; xem quy tắc pattern/negation và cấu trúc context.

**Hai điều quan trọng:**

1. `.dockerignore` ngăn nhiều files bị đưa vào build context; nó **không xóa một secret đã nằm trong layer cũ hoặc registry image cũ**.
2. `.dockerignore` **không thay BuildKit secret mount**, không ngăn developer dùng `ARG TOKEN`/`ENV TOKEN` hoặc process tự in token ra logs.

Nên kết hợp: **build context tối thiểu + denylist/allowlist phù hợp + secret mounts + scan output**.

### COPY cả repo có thể mang theo secret trong dependencies

Ngay cả khi không có `.env`, thư mục dependencies được build/copy có thể chứa hardcoded token trong generated files, `node_modules`/`.m2` caches, npm debug logs, test fixtures hoặc `dist`. Kiểm tra những tệp thực sự đi vào final artifact, không chỉ filename trông có vẻ nhạy cảm.

## 7. BuildKit secret mount: cơ chế đúng cho secret trong `RUN`

BuildKit hỗ trợ:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN --mount=type=secret,id=my_token,required=true \
    test -s /run/secrets/my_token && \
    echo "Build step received secret" > /tmp/verification.txt

CMD ["cat", "/tmp/verification.txt"]
```

Với lệnh build:

```bash
docker buildx build \
  --secret id=my_token,src=./my-token-file \
  --load \
  -t demo:local \
  .
```

Ở đây:

- `id=my_token` là tên logic của secret dành cho Dockerfile.
- `src=./my-token-file` là **file trên máy/builder client theo cơ chế Buildx**, chứa secret; không phải file tự động được `COPY` vào image.
- `RUN --mount=type=secret` tạo mount **chỉ trong RUN step tương ứng**.
- Mặc định file có thể được đọc ở `/run/secrets/my_token`; có thể chỉ định `target=...`.
- `required=true` khiến build **fail** nếu secret tương ứng không được cung cấp; tránh rơi vào fallback không an toàn.
- `--load` tải kết quả một platform vào Docker Engine image store; với CI multi-platform hoặc attestations cần xem exporter/registry hỗ trợ tương ứng.
- Lệnh demo chỉ ghi message **không nhạy cảm**, không chép/token hash hay log secret value.

### Secret mount không phải quyền miễn trừ khỏi kiểm toán

Code chạy trong `RUN` có thể đọc secret. Nếu code không đáng tin, nó có thể:

- Gửi secret qua network đến endpoint khác.
- In nội dung vào stdout/stderr khiến CI logs ghi lại.
- Sao chép nó vào artifact hoặc cache.
- Lưu trong config generated, lockfile, package manager state.
- Ghi bản biến đổi như Base64/hex/hash; literal scan không thấy nhưng thông tin nhạy cảm vẫn có thể bị lộ.

**BuildKit giúp kiểm soát cách cấp phát secret, không xác thực rằng command tiêu thụ secret an toàn.**

## 8. Nguồn secret file và environment của Buildx

Buildx có thể nhận secret từ file hoặc environment của client:

```bash
# Khi có một file chứa secret được cấp an toàn:
docker buildx build --secret id=registry_token,src=/secure/path/token.txt ...

# Khi CI provider đã cấp environment variable:
docker buildx build --secret id=registry_token,type=env,src=CI_REGISTRY_TOKEN ...
```

Dấu `...` là placeholder cho build options/context, **không phải lệnh hoàn chỉnh**. Buildx cũng có cú pháp giản lược cho environment theo version; nên dùng `type=env` rõ ràng khi cần phân biệt một tên env với file path.

### Khi nào dùng file?

- Tool trong build cần một tệp cụ thể, ví dụ `/root/.npmrc` hoặc `/root/.config/...`.
- CI cung cấp credential qua file tạm với quyền truy cập hạn chế.
- Có thể quản lý thời gian tồn tại của file và quá trình cleanup theo policy.

### Khi nào dùng environment?

- CI secret store đã inject environment variable theo job scope.
- Không muốn ghi thêm plaintext credential ra filesystem client.
- Tool tiêu thụ secret có thể nhận file tạm qua mount dù nguồn cấp là environment.

**Không sử dụng lệnh `echo "$REAL_TOKEN"` để debug**. Secret thật có thể xuất hiện ở shell history, debug tracing (`set -x`), process arguments, CI logs hoặc telemetry. Không hiển thị độ dài/hash của secret nếu chính sách tổ chức coi fingerprint là nhạy cảm.

## 9. Target path, permission và vòng đời mount

BuildKit secret mount có thể cấu hình nơi mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev

CMD ["node", "server.js"]
```

Đây là **ví dụ giải thích target secret**, không phải Dockerfile hoàn chỉnh cho một Node app: `server.js` chưa được COPY, cần pin base image digest, thêm non-root runtime, multi-stage và kiểm chứng dependencies/logs trước khi áp dụng.

Cần hiểu:

- `target=/root/.npmrc` làm secret xuất hiện tại path công cụ cần **trong đúng RUN step**.
- Sau khi `RUN` hoàn tất, file mount không tự được commit thành layer chỉ vì nó từng có mặt.
- Tool có thể vô tình ghi token ra `/root/.npm/_logs`, generated configs, lockfiles, cache; **những file đó không nhất thiết thuộc secret mount**.
- Secret mount mặc định có permission/ownership thích hợp cho root; nếu build step chạy user không phải root, có thể cần `uid`/`gid`/`mode`. Chỉ cấp quyền tối thiểu, không `chmod 777` lên host credential.
- Build stage khác hoặc `RUN` khác cần khai báo lại mount; secret không tồn tại “suốt cả build” như `ENV`.

Không dùng `cat /root/.npmrc` trong Dockerfile để kiểm tra, vì output có thể đi thẳng vào logs. Dùng kiểm tra **tồn tại/đọc được** mà không in giá trị, rồi kiểm tra final artifact.

## 10. `RUN --mount=type=ssh` cho nguồn code riêng

Một trường hợp khác là cần tải Git repository riêng bằng SSH:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS source
RUN apk add --no-cache openssh-client git
RUN --mount=type=ssh,required=true \
    git clone git@code.example.org:team/private-module.git /src
```

Lệnh build (khi môi trường đã có SSH agent, repo và host key trust được cấu hình):

```bash
docker buildx build --ssh default --load -t example/private-build:dev .
```

**Đây là ví dụ khái niệm**, không yêu cầu chạy vào host thật. `--ssh` chuyển quyền truy cập SSH agent/socket vào build step, thay vì `COPY` private key vào image. Nhưng repository contents đã clone vẫn có thể chứa dữ liệu nội bộ và được đưa vào image nếu layer/stage được export.

Cần kiểm soát:

- Host key verification, known_hosts và chống MITM.
- SSH agent/identity có quyền tối thiểu, giới hạn build/CI workflow đáng tin.
- Phân biệt **giữ private key ra khỏi image** với **giữ private source code ra khỏi image**; đó là hai yêu cầu khác nhau.
- Build cache, cloned files và image final stage phải được đánh giá riêng.
- Không cấu hình `StrictHostKeyChecking=no` hoặc copy private key vào context như đường tắt.

## 11. Vì sao multi-stage build giúp nhưng không thay secret mounts?

Multi-stage build có thể dùng một builder stage để tạo binary, rồi final stage chỉ `COPY --from=builder` artifact cần chạy:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS builder
RUN --mount=type=secret,id=download_token,required=true \
    test -s /run/secrets/download_token && \
    echo "build output (non-secret)" > /tmp/app.txt

FROM alpine:3.23 AS runtime
COPY --from=builder /tmp/app.txt /opt/app.txt
CMD ["cat", "/opt/app.txt"]
```

Nếu chỉ export `runtime` final image, layers của builder stage **không phải layers của runtime image chỉ vì chúng từng được build**. Tuy nhiên:

- Builder image/cache có thể tồn tại ở CI/remote builder.
- Nếu `COPY --from` kéo theo log/caches/config nhạy cảm, final vẫn rò rỉ.
- Nếu build step ghi secret vào binary/config hoặc embeds token thành constant, final image sẽ chứa nó.
- Nếu xuất thêm intermediate stage/cache qua exporter hoặc tag/push riêng, phạm vi công khai rộng hơn.
- Nếu provenance `mode=max` ghi build args, metadata leak vẫn có thể xảy ra ngoài final filesystem.

**Mẫu mạnh:** secret mount + multi-stage + chỉ COPY những output cho phép + kiểm chứng image và exported artifacts.

## 12. Những nơi khác khiến secret thoát ra dù mount đã biến mất

| Đường rò rỉ | Minh họa | Biện pháp phòng ngừa |
| --- | --- | --- |
| stdout/stderr | Script `echo` credential | Không log value, disable debug tracing |
| Package manager log | npm/pip/Maven ghi auth header/config | Dùng secret mount + cấu hình redaction, kiểm tra caches/logs |
| Build argument | Token truyền `ARG` | Dùng `--secret`, không `ARG` |
| Image config | `ENV TOKEN=...`, `LABEL TOKEN=...` | Không nhúng credential vào config |
| Layer file | `COPY .npmrc` hoặc `RUN cp /run/secrets/...` | Context tối thiểu; không copy secret |
| File bị xóa layer sau | `RUN rm /root/.npmrc` | Không đưa file vào layer từ đầu |
| Generated artifact | Binary/file chứa string token | Scan outputs, code review generator |
| Build cache/local exporter | Intermediate layer được export | Phân quyền cache, xét `cache-to` policy |
| Registry attestations | Provenance ghi nhạy cảm trong build args | Tránh args secret, kiểm tra provenance mode |
| CI artifacts | Upload build logs/`docker inspect`/env dump | Policy logs, redaction, access controls |
| Builder VM/worker | Temp files, process state, remote builder | Trusted builders, isolation, lifecycle cleanup |
| Network exfiltration | Script tải dependency gửi secret sang host lạ | Egress policy, pin trusted endpoints, review scripts |

Một image “quét không thấy sentinel” nhưng CI logs từng in credential vẫn là **incident bảo mật**. Đánh giá phải theo từng artifact và từng trust boundary.

## 13. Phương pháp kiểm chứng nhiều lớp thay vì một câu lệnh

Chúng ta sẽ dùng **bốn nhóm chứng cứ**:

1. **Final filesystem:** trong container không còn file/path nhạy cảm.
2. **Image configuration và history:** không có secret ở `Config.Env`, `Labels`, `Cmd`, `Entrypoint` hoặc lệnh/metadata có thể đọc bằng `docker history`.
3. **Toàn bộ image archive/layer bytes:** xuất image qua `docker save`, quét marker trên tar và sau khi giải nén để xem layer bị che/xóa.
4. **Bên ngoài image:** CI logs, Buildx metadata/provenance, exported cache, registry referrers, artifacts, source context, release manifests.

```mermaid
flowchart TD
  B["Image candidate đã build"] --> F["Final rootfs kiểm tra"]
  B --> H["Image config / history"]
  B --> L["docker save → all image layers"]
  B --> M["Build logs / cache / provenance"]
  F --> D{"Có phát hiện dữ liệu nhạy cảm?"}
  H --> D
  L --> D
  M --> D
  D -->|"Có"| R["Block release + rotate/revoke nếu secret thật"]
  D -->|"Không"| P["Kiểm tra phạm vi scanner và controls bổ sung"]
  P --> A["Approval / ghi evidence"]
```

**Không có bằng chứng tìm thấy** chỉ nghĩa là kiểm tra ở những nơi, định dạng và biến thể đã kiểm tra **không phát hiện marker**. Nó không phải chứng minh toán học rằng image không chứa bất kỳ secret nào dưới mọi cách mã hóa/nén/biến đổi.

## 14. Phân biệt kiểm tra nguyên nhân với kiểm tra hậu quả

Một pipeline tốt kết hợp:

- **Preventive controls:** cấm secret trong `ARG/ENV/LABEL/COPY`, yêu cầu BuildKit secret mounts, kiểm tra repository/build context.
- **Detective controls:** scan Dockerfile, image layers/config/history, provenance, build logs (ở quyền thích hợp), SBOM/output.
- **Corrective controls:** stop/pause release, revoke/rotate credentials, purge artifact theo quy trình, sửa Dockerfile, rebuild và verify.
- **Recovery controls:** pin image theo digest, giữ known-good release, rollback/forward-fix khi deploy bị block.

### Vì sao chỉ grep Dockerfile là chưa đủ?

Một secret có thể nằm trong một file được `COPY` từ context, hoặc được download từ network rồi ghi ra file mà Dockerfile không có literal token. Ngược lại, Dockerfile chứa tên biến `TOKEN` không đồng nghĩa đã lộ giá trị bí mật. Cần phân biệt **string literal nhạy cảm** với **cơ chế truyền dữ liệu** và **runtime artifact thực tế**.

### Vì sao chỉ chạy Trivy/secret scanner chưa đủ?

Scanner có thể có luật phát hiện thông dụng, nhưng secret tự định dạng hoặc encoded có thể không bị nhận ra. Sử dụng **marker kiểm soát trong lab**, rules cho tổ chức và kiểm toán thủ công với các đường dữ liệu rủi ro cao. Không chạy scanner không tin cậy với full production secrets.

## 15. Thiết kế lab đối chứng: một sentinel giả, hai image local

Bài lab cố ý tạo hai kết quả trái ngược:

- Image **bad** dùng `ARG` nhận sentinel, ghi file trong một `RUN` rồi xóa trong `RUN` tiếp theo. File biến mất ở final rootfs nhưng marker còn trong layer.
- Image **good** dùng `RUN --mount=type=secret`, chỉ kiểm tra mount tồn tại và ghi thông báo không nhạy cảm, không đưa giá trị vào image.
- Ta kiểm tra bằng **final runtime**, **image config/history**, **archive đầy đủ từ `docker save`** và **file layers sau giải nén**.
- Tất cả là giá trị **hoàn toàn giả**; không cần hoặc được phép dùng token, password, private key thật.

### Phạm vi và điều kiện an toàn

- Chỉ dùng Docker Engine/Buildx **sandbox** có quyền build/run Linux containers; không dùng production daemon hoặc registry.
- Có thể pull `alpine:3.23` nếu chưa cache; không cần network ở runtime container.
- Không publish host port, không mount Docker socket, không dùng `--privileged`, không push image.
- Tên `local/secret-audit-005:bad` và `local/secret-audit-005:good` phải **chưa tồn tại**. Nếu có, dùng namespace khác; **không xóa image của người khác**.
- Có một thư mục trống chỉ dành cho file marker giả, image archives và kết quả giải nén.
- Ví dụ dùng **Bash trên Linux/macOS/WSL** với heredoc và GNU grep hoặc biến thể tương thích; PowerShell cần chuyển cú pháp heredoc/grep tương ứng.
- Không in giá trị credential thật vào CI logs, shell tracing, history hoặc chat.

**Nếu không có sandbox đủ điều kiện, dừng ở phần quan sát lý thuyết; đừng thử các thao tác thay đổi trên Docker daemon dùng chung.**

## 16. Preflight: xác định context, Buildx và tên image

```bash
docker context show
docker version
docker buildx version
docker buildx ls
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} driver={{.Driver}}'
```

Cần xác nhận Docker API hoạt động, daemon là sandbox đúng dự định và Buildx có builder hỗ trợ `--load` single-platform. Một Buildx builder remote có thể có chính sách credentials/storage khác local; đừng truyền secret thật vào builder chưa tin cậy.

Từ thư mục thử nghiệm an toàn **không chứa dữ liệu quan trọng**:

```bash
mkdir build-secret-audit-005
cd build-secret-audit-005
pwd
```

Nếu thư mục đã tồn tại, chọn tên khác thay vì `rm -rf`. Kiểm tra rằng hai tags lab chưa có:

```bash
docker image inspect local/secret-audit-005:bad
docker image inspect local/secret-audit-005:good
```

`No such image` cho cả hai là kết quả dự kiến. Nếu một image đã tồn tại, **không overwrite**; đổi tag hoặc sandbox và sửa đồng nhất các lệnh.

### Chuỗi sentinel hoàn toàn giả

```bash
LAB_MARKER='LAB_FAKE_BUILD_SECRET_NOT_A_CREDENTIAL_M4R53'
printf '%s\n' "$LAB_MARKER" > ./lab-fake-token.txt
test -s ./lab-fake-token.txt
```

File `lab-fake-token.txt` chỉ chứa một chuỗi giả, không phải credential. **Tuyệt đối không thay nó bằng token thật.** Khi mở terminal mới, đặt lại biến `LAB_MARKER` đúng chuỗi giả trước khi kiểm tra; marker rỗng sẽ làm bài kiểm tra vô nghĩa.

## 17. Dockerfile xấu: `ARG` và xóa file ở layer sau

```bash
docker buildx build \
  --progress=plain \
  --no-cache \
  --load \
  --tag local/secret-audit-005:bad \
  --build-arg LAB_SECRET="$LAB_MARKER" \
  - <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.23
LABEL training.scope="build-secret-audit-005"

ARG LAB_SECRET
RUN printf '%s\n' "$LAB_SECRET" > /tmp/private-build-token

# Cố ý xóa ở layer KHÁC: bytes layer trước vẫn còn.
RUN rm -f /tmp/private-build-token

CMD ["sh", "-c", "test ! -e /tmp/private-build-token && echo final_filesystem_does_not_have_token_file"]
DOCKERFILE
```

Đây là Dockerfile **cố ý không an toàn để học**, chỉ sử dụng marker giả:

- `--build-arg` đưa dữ liệu vào build step và có rủi ro metadata/history.
- `RUN printf` tạo file chứa marker trong một layer.
- `RUN rm` tạo một layer khác để che đường dẫn ở final filesystem.
- `--no-cache` tránh dựa vào cache trước đó để dễ phân tích.
- `--load` tạo image local cho việc quan sát, không push vào registry.
- `training.scope` là nhãn để xác minh trước khi cleanup.

Nếu BuildKit cảnh báo `SecretsUsedInArgOrEnv` thì đó là dấu hiệu static check đúng hướng. Đây **không phải** phương pháp cấp secret nên dùng ở production.

### Final rootfs của bad image

```bash
docker run --rm --network none --read-only \
  local/secret-audit-005:bad
```

Kỳ vọng:

```text
final_filesystem_does_not_have_token_file
```

**Không thể suy ra image an toàn từ dòng này.** Nó chỉ xác nhận file không còn được thấy trong merged filesystem.

## 18. Inspect history/config: một dạng rò rỉ độc lập

```bash
docker image inspect local/secret-audit-005:bad \
  --format 'id={{.Id}} label={{index .Config.Labels "training.scope"}}'

docker image inspect local/secret-audit-005:bad \
  --format 'env={{json .Config.Env}}'

docker history --no-trunc local/secret-audit-005:bad
```

`.Config.Env` có thể không chứa `LAB_MARKER` vì ví dụ dùng `ARG`. Tuy nhiên history có thể hiển thị build args/commands tùy BuildKit version, và layer vẫn chứa marker. **Không có marker trong history không chứng minh file layers sạch.**

Với secret thật, `docker history --no-trunc`/`inspect` có thể làm lộ thông tin ra terminal/ticket; chỉ chạy trong điều kiện bảo vệ evidence. Lab dùng giá trị giả nên an toàn để quan sát.

## 19. `docker save` phơi bày marker bị che ở layer cũ

```bash
docker save -o ./bad-image.tar local/secret-audit-005:bad
ls -lh ./bad-image.tar

test -n "$LAB_MARKER"
if LC_ALL=C grep -aFq "$LAB_MARKER" ./bad-image.tar; then
  echo 'BAD_IMAGE: marker FOUND in raw image archive'
else
  echo 'BAD_IMAGE: marker not found; check build/archive and scanner assumptions'
fi
```

Kỳ vọng:

```text
BAD_IMAGE: marker FOUND in raw image archive
```

Giải thích `grep`:

- `-F` tìm chuỗi literal, không parse regex.
- `-q` chỉ trả exit status, **không in** chuỗi trùng.
- `-a` cho phép đọc tar binary như text trong GNU grep.
- `LC_ALL=C` phù hợp marker ASCII trong lab.
- `test -n` yêu cầu marker không rỗng.

**Tìm thấy marker trong image archive là bằng chứng dương tính quan trọng**: file không tồn tại trong final view nhưng bytes vẫn được phân phối trong image. Đây là lý do **không** thể dùng “COPY rồi RUN rm” để bảo mật.

## 20. Giải nén archive và quan sát các layer

```bash
mkdir ./bad-extracted
tar -xf ./bad-image.tar -C ./bad-extracted

tar -tf ./bad-image.tar | head -n 35

# In tên file chứa marker; không in giá trị marker.
grep -R -aF -l "$LAB_MARKER" ./bad-extracted
```

Trong `docker save` format truyền thống, có thể thấy một hoặc nhiều file `layer.tar`. Marker có thể nằm trong layer tạo `/tmp/private-build-token`, đồng thời xuất hiện ở metadata/history tùy BuildKit.

Có thể xem danh sách đường dẫn của **một layer xác định thực sự tồn tại**:

```bash
# THAY <PATH_TO_REAL_LAYER_TAR> bằng path đã nhìn thấy.
tar -tf '<PATH_TO_REAL_LAYER_TAR>' | head -n 35
```

Các archive OCI khác có thể dùng blobs nén và layout khác, nên không suy rằng mọi exporter có path `layer.tar`. Để quét production image đầy đủ, tooling cần xử lý đúng compression và format, tránh chỉ grep tar ngoài mà bỏ sót blob đã nén.

### Whiteout có xóa layer không?

Không. Whiteout làm thay đổi cách hợp nhất filesystem, **không xóa bytes của các layers bất biến** đã tạo trước. Muốn làm image không còn marker phải **sửa build design và build image mới không từng đưa marker vào layers**, đồng thời xử lý các image cũ có thể đã bị phát tán.

## 21. Dockerfile tốt: chỉ mount secret trong một `RUN`

File sentinel giả đã có ở `./lab-fake-token.txt`. Build image tốt bằng:

```bash
docker buildx build \
  --progress=plain \
  --no-cache \
  --load \
  --tag local/secret-audit-005:good \
  --secret id=lab_token,src=./lab-fake-token.txt \
  - <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.23
LABEL training.scope="build-secret-audit-005"

RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token && \
    printf 'secret_mount_was_available_without_copying_value\n' > /tmp/build-result.txt

CMD ["cat", "/tmp/build-result.txt"]
DOCKERFILE
```

**Điểm khác biệt cốt lõi:**

1. Không có `ARG LAB_SECRET`, `ENV LAB_SECRET` hoặc `COPY lab-fake-token.txt`.
2. Secret tồn tại tại mount `/run/secrets/lab_token` **trong đúng một `RUN`**.
3. `required=true` fail build nếu không cung cấp secret như dự định.
4. `test -s` chỉ kiểm tra file mount không rỗng, **không in giá trị**.
5. File kết quả có câu thông báo không chứa marker; nó có thể được lưu an toàn trong layer.
6. Sau `RUN`, secret mount không tự trở thành filesystem layer.

### Kiểm tra runtime

```bash
docker run --rm --network none --read-only \
  local/secret-audit-005:good

docker run --rm --network none --read-only \
  local/secret-audit-005:good \
  sh -c 'test ! -e /run/secrets/lab_token && echo runtime_secret_mount_absent'
```

Kỳ vọng:

```text
secret_mount_was_available_without_copying_value
runtime_secret_mount_absent
```

Lưu ý: kiểm tra này **chưa đủ**; cần quét archive và history tương tự image bad.

## 22. Chạy cùng bộ kiểm tra cho image `good`

```bash
docker image inspect local/secret-audit-005:good \
  --format 'id={{.Id}} label={{index .Config.Labels "training.scope"}}'

docker image inspect local/secret-audit-005:good \
  --format 'env={{json .Config.Env}}'

docker history --no-trunc local/secret-audit-005:good
docker save -o ./good-image.tar local/secret-audit-005:good
```

Quét raw archive:

```bash
test -n "$LAB_MARKER"
if LC_ALL=C grep -aFq "$LAB_MARKER" ./good-image.tar; then
  echo 'GOOD_IMAGE: FAIL - literal marker found'
else
  echo 'GOOD_IMAGE: PASS - no literal marker found in raw archive'
fi
```

Quét sau khi giải nén:

```bash
mkdir ./good-extracted
tar -xf ./good-image.tar -C ./good-extracted

if LC_ALL=C grep -R -aFq "$LAB_MARKER" ./good-extracted; then
  echo 'GOOD_IMAGE: FAIL - extracted archive contains literal marker'
else
  echo 'GOOD_IMAGE: PASS - extracted archive has no literal marker'
fi
```

Kỳ vọng image tốt đều `PASS`. Câu kết luận chính xác: **marker giả không được phát hiện ở final runtime, image config/history kiểm tra và raw/extracted archive trong phạm vi thử nghiệm này; BuildKit mount đã khả dụng mà không cần copy secret value vào image**.

Không kết luận “mọi secret luôn an toàn bất kể command làm gì”: BuildKit secret mount **không ngăn** một script không an toàn in token, copy vào artifact, gửi qua network hoặc ghi cache.

### Bảng kết quả dự kiến

| Kiểm tra | Bad | Good | Diễn giải |
| --- | --- | --- | --- |
| Final runtime không có secret file | PASS | PASS | **Không phân biệt** hai thiết kế |
| Image config `Env` không chứa marker | Có thể PASS | PASS | ARG không nhất thiết ở Env |
| Image history không chứa marker | Có thể FAIL | PASS kỳ vọng | Phụ thuộc builder/history |
| Quét raw `docker save` archive | **FOUND** | **NOT FOUND** | Layer cũ của bad vẫn chứa marker |
| Quét extracted archive | **FOUND** | **NOT FOUND** | Bằng chứng bổ sung ở file/layer |
| Có secret mount trong RUN | Không | Có, required | Good cấp secret tạm thời |
| Dùng real credentials | Không | Không | Cả hai chỉ dùng marker giả |

## 23. Lab cleanup: xác minh ownership trước khi xóa

Vì hai image chỉ được tạo để học, có thể dọn đúng tags sau khi đã ghi lại kết quả. **Không xóa image người khác, cache chung hoặc base image Alpine**.

### Kiểm tra labels của cả hai images

```bash
docker image inspect local/secret-audit-005:bad \
  --format '{{index .Config.Labels "training.scope"}}'

docker image inspect local/secret-audit-005:good \
  --format '{{index .Config.Labels "training.scope"}}'
```

Cả hai phải là:

```text
build-secret-audit-005
```

Nếu kết quả khác, không chạy cleanup. Chỉ khi đây là tags bạn vừa tạo trong sandbox và không có containers nào phụ thuộc:

```bash
docker image rm \
  local/secret-audit-005:bad \
  local/secret-audit-005:good
```

Không thêm `--force` để cưỡng ép xóa một image đang được sử dụng. Không dùng `docker builder prune`, `docker image prune -a` hoặc `docker system prune`, vì chúng có thể tác động builds/projects khác.

### File trong thư mục lab

Các file `lab-fake-token.txt`, `bad-image.tar`, `good-image.tar` và thư mục `bad-extracted`/`good-extracted` là evidence của **lab**, không chứa credential thật. Bạn có thể giữ chúng để nộp bài hoặc dọn sau khi xác nhận `pwd` trỏ đến thư mục lab riêng.

Đối với file đơn lẻ, chỉ xóa đúng tên đã tạo:

```bash
pwd
ls -ld ./lab-fake-token.txt ./bad-image.tar ./good-image.tar
```

Nếu cần dọn thư mục giải nén, **xác minh tên/đường dẫn và chỉ áp dụng trong sandbox**. Không chạy `rm -rf .`, không xóa toàn bộ workspace hay những tệp không do lab tạo.

### Đừng nhầm cleanup với khắc phục leak thật

Xóa image local `bad` **không thu hồi** một secret nếu nó từng bị lộ trong registry, shared cache hoặc logs. Trong incident thật, cần xoay credential và xử lý bản sao liên quan theo quy trình riêng.

## 24. Một `RUN` duy nhất có làm secret an toàn không?

Có trường hợp `RUN` tạo file chứa token và xóa file trong **cùng** `RUN`, khiến final layer diff không chứa path đó theo cách build thông thường. Nhưng đây không phải biện pháp bảo vệ nên khuyên dùng:

```dockerfile
# KHÔNG khuyến nghị với secret thật:
ARG TOKEN
RUN printf '%s' "$TOKEN" > /tmp/token && \
    do-something-with-token && \
    rm -f /tmp/token
```

Tại sao?

- Giá trị vẫn đi qua `ARG`, có thể được ghi ở build metadata/history/provenance/cache hoặc logs.
- Command trung gian có thể copy hoặc log secret ra chỗ khác.
- Build step có thể thất bại trước khi cleanup.
- Temporary files/cache/backing builder có thể có dữ liệu nhạy cảm trong quá trình thực thi.
- Build environment/CI operator hoặc third-party script có thể đọc secret ở thời điểm nó tồn tại.

**Cách an toàn hơn:** cung cấp qua `--secret`; để secret chỉ tồn tại ở mount tạm trong đúng RUN; tool tiêu thụ chỉ đọc và không lưu lại giá trị. Sau đó kiểm chứng image và các đường metadata/cache/log còn lại.

Đây là minh họa tradeoff; không chạy `do-something-with-token` vì đó là pseudocode.

## 25. Ví dụ package registry: không để `.npmrc` và log lọt vào runtime stage

Bài toán phổ biến: ứng dụng Node cần `npm ci` tải private packages, token được cấp từ CI. Thiết kế tốt dùng BuildKit secret mount cho auth config và multi-stage để kiểm soát output.

Ví dụ định hướng:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /work

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev --no-audit

FROM node:22-alpine AS runtime
WORKDIR /app

COPY --from=deps /work/node_modules ./node_modules
COPY package.json ./
COPY src ./src

USER node
CMD ["node", "src/server.js"]
```

**Đây là template học thuật, chưa phải image production hoàn chỉnh**. Cần xác minh architecture, base image provenance/digest, user/file permissions, app entrypoint và liệu dependencies đã thực sự cần cho runtime.

### Những nơi phải kiểm tra sau `npm ci`

- `node_modules` có generated files chứa token, endpoint private hoặc auth header không?
- Lockfile có private URL/token dạng literal không?
- Postinstall scripts có in environment/credential không?
- `/root/.npm/_logs` hoặc npm cache có mang data nhạy cảm không?
- `COPY --from=deps` có vô tình kéo cả `/root` hoặc `/work` chứa secret không?
- Build logs với `--progress=plain` có chứa debug command/output nhạy cảm không?
- Builder stage/cache có được export/share ra nơi rộng quyền không?

Trong template này, `COPY --from=deps /work/node_modules` chỉ chọn dependencies, không copy `/root/.npmrc`. Tuy vậy, **node_modules không mặc nhiên sạch**. Nếu package có script không tin cậy, secret có thể bị ghi vào file trong `node_modules` hoặc gửi đi qua network.

### Build context và secret mount phối hợp ra sao?

- `.dockerignore` loại `.npmrc` local ra khỏi context.
- `--secret id=npmrc,src=/secure/path/npmrc` cấp auth file từ CI.
- `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc` cho phép npm xác thực ở bước cài dependencies.
- Multi-stage copy runtime output theo allowlist.
- Image scan/policy kiểm tra final layers/metadata/attestations, không chỉ `test ! -e /root/.npmrc`.

## 26. Một CI gate tốt phải bảo vệ trước và kiểm chứng sau

Mẫu kiến trúc:

```mermaid
flowchart TD
  S["Source + Dockerfile/lockfiles"] --> P["Static checks: no secret in ARG/ENV/COPY"]
  P --> B["BuildKit build; secrets scoped to job"]
  B --> I["Candidate OCI image/index + metadata"]
  I --> L["Inspect config/history and all relevant layers"]
  B --> M["Review build logs/cache/exported artifacts"]
  I --> A["Review provenance/SBOM/attestations"]
  L --> D{"Phát hiện leak hoặc policy violation?"}
  M --> D
  A --> D
  D -->|"Có"| X["FAIL: stop promotion, investigate, rotate if real"]
  D -->|"Không"| V["Verify signature/identity/test results"]
  V --> R["Promote same digest, record evidence"]
```

### Kiểm tra dạng phòng ngừa (pre-build)

1. Cấm hoặc cảnh báo pattern như `ARG PASSWORD`, `ENV TOKEN`, `COPY .env`, `RUN echo "$TOKEN"`.
2. Bật Dockerfile build checks/lint tương thích pipeline.
3. Giảm build context và kiểm tra `.dockerignore`, không chấp nhận private keys trong repository.
4. Tách privileged/secret-bearing build khỏi job chạy mã PR chưa tin cậy.
5. Sử dụng BuildKit `required=true`, secret IDs có tên rõ và quyền least privilege.
6. Pin dependencies, base image và CI tooling theo chính sách supply-chain.

### Kiểm tra hậu build

1. Thu **image digest thực** từ build/push hoặc digest local phù hợp để liên kết evidence.
2. Scan final container filesystem, image config và history.
3. Scan layers/OCI blobs sau khi giải nén đúng compression, bao gồm per-platform variants.
4. Kiểm tra metadata/provenance/attestations và artifacts đã export.
5. Kiểm tra logs/caches qua nguồn có ACL; tránh tạo thêm bản sao chứa credential trong ticket.
6. Chạy functional tests theo artifact đã tạo.
7. Chỉ promote **cùng digest đã pass**, không rebuild bằng tag mới ở deploy job.

### Ví dụ gate chỉ với sentinel giả trong lab

```bash
set -eu
LAB_MARKER='LAB_FAKE_BUILD_SECRET_NOT_A_CREDENTIAL_M4R53'

if LC_ALL=C grep -aFq "$LAB_MARKER" ./good-image.tar; then
  echo 'FAIL: fake sentinel found in candidate archive'
  exit 1
fi

echo 'PASS: fake sentinel not found as literal bytes in test archive'
```

Đây là **phép thử minh họa**, không phải gate production đầy đủ. Một gate thực phải biết quét các loại secret nào bằng công cụ/policy phù hợp **mà không truyền secret thật vào lệnh `grep`, process argv hoặc logs**. Nếu đã nghi lộ credential thật, ưu tiên **thu hồi/xoay secret và điều tra trong phạm vi được bảo vệ**.

## 27. Kết quả `PASS` của scanner có ý nghĩa tới đâu?

| Trường hợp | Điều phép quét literal có thể nói | Điều nó không chứng minh |
| --- | --- | --- |
| Marker ASCII trong raw uncompressed layer | Có thể tìm đúng bytes | Không phát hiện giá trị đã biến đổi |
| Secret được Base64 encode | Literal original có thể không thấy | Không có secret trong image |
| Token được nhúng vào binary/compiled constants | Cần scan binary/strings/format thích hợp | Không thể đảm bảo chỉ bằng grep tar |
| Mã được tải động khi container chạy | Image scan có thể hoàn toàn sạch | Runtime không bao giờ tải/ghi secret |
| Secret ở exported build cache | Final image scan có thể pass | Cache/trusted builder không chứa secret |
| Provenance mode max ghi build args | Layer scan có thể pass | Attestations không chứa dữ liệu nhạy cảm |
| Multi-platform image | Local single-platform scan có thể pass | Các platform còn lại đều pass |
| Secret nằm trong CI logs | Image scan có thể pass | Secret chưa bị lộ |
| Archive có nén | Raw grep có thể miss bytes gốc | Không có bytes sau giải nén |
| File bị xóa ở layer sau | Final filesystem scan có thể pass | Layer cũ không giữ dữ liệu |

### Mức độ tự tin nên ghi trong báo cáo

- **Phạm vi artifact:** repository, digest/index digest, platform nào, image exporter nào.
- **Phạm vi nội dung:** final rootfs, config/history, all layers, OCI referrers, cache/logs nào.
- **Loại detector:** literal sentinel, secret-pattern scanner, entropy, allow/deny rules, review thủ công.
- **Giới hạn:** encoded/compressed/compiled values, skipped paths, denied permissions, unknown old builds.
- **Evidence:** tool/version, thời gian, CI run ID và kết quả; không lưu plaintext credential thật trong report.
- **Quyết định:** pass/block, owner/phê duyệt và điều kiện phát hành.

Một phát biểu chuẩn: **“Trong artifact digest X, platform Y, các detectors A/B không phát hiện secret theo các luật P; các nguồn chưa quét được nêu rõ.”** Tránh tuyên bố “đã chứng minh image không chứa secret nào” nếu không có phạm vi chặt chẽ.

## 28. Build cache: nơi rất dễ bị bỏ quên

BuildKit có thể lưu intermediate build results và cache mounts nhằm tăng tốc. Những nơi cần phân biệt:

- **Final image layers** được load/push.
- **Intermediate stage layers** chưa được xuất vào final image nhưng có thể nằm trong builder cache.
- **Exported cache** qua `--cache-to`, có thể tới local, remote registry hoặc object storage theo driver.
- **Cache mounts** như `RUN --mount=type=cache,target=/root/.cache` tồn tại giữa các builds theo semantics cache.
- **CI workspace artifacts/logs** giữ output của các build steps, không đồng nhất Docker cache.

### Rủi ro với secret mount và cache

BuildKit secret mount **không tự lưu nội dung secret thành layer**. Nhưng nếu lệnh cài package ghi auth token vào cache mount, generated file hoặc build output, dữ liệu có thể tồn tại trong cache hoặc layer có khả năng export.

Ví dụ khái niệm nguy hiểm:

```dockerfile
# LỖI: đọc và copy secret từ mount sang filesystem layer.
RUN --mount=type=secret,id=token \
    cp /run/secrets/token /tmp/token-copied
```

Đừng dùng với secret thật. Dù cơ chế cấp secret đúng, **consumer đã copy nó vào output**.

### Không dọn cache bừa khi phát hiện sự cố

- Khi nghi leak, xác định builder IDs, cache exporters, registry mirrors và identities có thể truy cập.
- Containment/rotation phải làm trước khi tin rằng `docker builder prune` đã loại bỏ mọi rủi ro.
- Cache có thể ở remote builder/registry không thuộc daemon đang chạy CLI.
- Dọn cache dùng chung có thể gây gián đoạn builds hoặc phá evidence điều tra; cần owner và change plan.
- Kiểm tra xem release đã được ký/attest/push trước khi dọn cache hay chưa.

### Secret content và build cache key

Giá trị secret mount **không được dùng như một cache key input theo cách thông thường**. Vì vậy thay secret trong CI không tự bắt BuildKit chạy lại `RUN` nếu các input khác không đổi.

Điều đó có thể đúng khi token chỉ phục vụ authentication để tải **cùng dependency version đã pin**. Nếu output phụ thuộc vào secret hoặc permission scope, thiết kế phải xác định **input không nhạy cảm** để kiểm soát cache invalidation (ví dụ dependency revision hoặc release version), thay vì ghi token/fingerprint nhạy cảm vào `ARG`.

## 29. Provenance, SBOM và image metadata: phải kiểm tra ngoài layers

Buildx có thể sinh provenance và SBOM attestations. Đặc biệt, khi cung cấp secrets sai qua build args, provenance ở chế độ nhiều thông tin có thể tiết lộ **build argument values**.

Ví dụ build có metadata output:

```bash
# Minh họa: dùng registry/builder hợp lệ và chỉ khi có quyền publish.
docker buildx build \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --tag registry.example.org/team/app:release-id \
  --push \
  .
```

Đây là **ví dụ cú pháp**, không phải lệnh để chạy lab trên registry thật. Khi thực hiện production build, cần đảm bảo Buildx/OCI registry lưu attestation/referrer đúng cách; `--load` vào image store cũ có thể không giữ toàn bộ attestations.

### Phân biệt các artifact metadata

| Đối tượng | Kiểm tra | Điều cần tránh |
| --- | --- | --- |
| Image `Config.Env` | `docker image inspect` | ENV chứa credential |
| Build history | `docker history --no-trunc` | Token qua ARG/expanded commands |
| Buildx metadata JSON | Kiểm tra fields, scope và storage quyền hạn | Upload toàn bộ metadata nhạy cảm công khai |
| Provenance SLSA/attestation | Subject digest, builder, materials, build args mode | Dùng `mode=max` mà đã truyền secret bằng ARG |
| SBOM | Components/dependencies của đúng digest | Nhầm SBOM release khác hoặc logs chứa secret |
| OCI index/referrers | Per-platform manifests + related attachments | Chỉ scan một platform rồi kết luận tất cả |
| Registry logs/audit | Ai pull/push/xóa và lúc nào | Log credentials, retention không phù hợp |

**Không nên hiểu “provenance có secret” là lỗi của provenance đơn lẻ**: rủi ro bắt đầu từ việc truyền secret qua một kênh dữ liệu build không dành cho secret, ví dụ `ARG`. BuildKit secret/SSH mounts và scope CI đúng là preventive controls; kiểm tra attestations là detective control.

## 30. Multi-stage, multi-platform và registry: cần kiểm chứng đúng đối tượng sẽ phát hành

Một image final được build trên laptop `linux/amd64` có thể hoàn toàn khác image variant `linux/arm64` trong release multi-platform:

```text
registry.example.org/team/app@sha256:INDEX
    |
    +--> linux/amd64 manifest -> config + layers amd64
    |
    +--> linux/arm64 manifest -> config + layers arm64
    |
    +--> provenance / SBOM / signatures / other OCI referrers
```

Nếu kiểm tra chỉ image local amd64 thì **không đủ** để chứng minh arm64 layers không chứa secret. Cần theo dõi release **OCI index digest** và mọi per-platform variants thực sự được deploy.

Một lệnh đọc-only, khi có quyền registry:

```bash
docker buildx imagetools inspect \
  registry.example.org/team/app@sha256:<VERIFIED_INDEX_DIGEST>
```

Đây là placeholder. Trong quy trình thực, dùng digest hoàn chỉnh của release và công cụ thích hợp để xuất/quét manifests, layers và attestations cho từng platform.

### Những lỗi kết luận thường gặp

- `docker image inspect .Id` là local image config digest, **không nhất thiết là** registry manifest/index digest.
- Một tag hiện tại có thể trỏ sang digest mới; không dùng `latest` để chứng minh image production ở thời điểm trước.
- `docker save` của local image có thể thiếu multi-platform variants hoặc registry referrers mà CI đã push.
- Export `--cache-to` có thể mang intermediate content không thuộc final image.
- Xóa local tag không xóa registry/mirror/backup artifact đã phát hành.

**Khi kiểm chứng release thật, ghi rõ digest/index, platform, registry, build run và thời gian.** Nếu thiếu một trong các nguồn, kết luận phải ghi mức độ không chắc chắn thay vì “đã sạch hoàn toàn”.

## 31. Khi phát hiện secret thật đã xuất hiện trong image: incident-response runbook

Giả sử image đã push chứa **một credential thật**. Không nên chỉ sửa Dockerfile và push image tag mới rồi coi như xong: credential đã có thể bị người khác hoặc hệ thống mirror pull và lưu lại.

### 31.1. Containment và thu hồi có ưu tiên

1. **Kích hoạt quy trình security incident** và xác định secret loại gì: access token, deploy key, registry password, API key hay chứng thư.
2. **Revoke/rotate credential tại nguồn** sớm nhất phù hợp với an toàn hệ thống. Nếu credential đang tạo tác động xấu, ưu tiên containment.
3. Xác định scope: quyền credential, thời điểm có thể bị lộ, pipeline run, image digests, tags, registries/mirrors, pullers và cache exporters.
4. Bảo toàn **bằng chứng tối thiểu ở kho hạn chế quyền**: build/deploy IDs, digest, log windows, audit events, detector findings. Không gửi credential vào incident chat.
5. Chặn promotion/deploy tiếp của các digests ảnh hưởng; đánh giá containers đang chạy và cần rollout image sạch.
6. Xây lại artifact **không chứa secret** bằng BuildKit secret mount hoặc luồng khác được phê duyệt; scan/verify trước khi push/deploy.
7. Xử lý registry cleanup/retention/backup theo owner và legal hold; không tự xóa bằng chứng cần điều tra.
8. Theo dõi dấu hiệu credential bị sử dụng trái phép, rotate downstream credentials và cập nhật policy phòng ngừa.
9. Tổng kết root cause, regression test và trách nhiệm sở hữu.

### 31.2. Vì sao chỉ xóa tag hoặc image local không đủ?

- Registry có thể còn manifest theo digest.
- Mirrors/caches/CI runners và developer machines có thể đã giữ image.
- Credential có thể bị đưa vào build logs/provenance, nằm ngoài image store.
- Đã có người pull/download archive trước khi bạn xóa tag.
- Cùng credential có thể còn được sử dụng ở các hệ thống khác.

**Xoay hoặc thu hồi credential mới là cách cắt khả năng sử dụng secret bị lộ.** Xóa artifact chỉ giảm nguy cơ phát tán tiếp và phụ thuộc vào storage/retention policy.

### 31.3. Phân biệt mức độ xác nhận

| Tình huống | Kết luận | Hành động |
| --- | --- | --- |
| Secret scanner báo pattern nhưng chưa có bằng chứng token thật | Suspicious finding | Cô lập, kiểm tra trong secure environment, xác minh false positive |
| Marker giả trong lab bad archive | Dữ liệu giả bị đóng vào layer | Học nguyên nhân; không cần rotate credential |
| Real credential thấy ở image layer/config | Confirmed exposure trong artifact | Revoke/rotate, containment, audit pull/deploy |
| Real credential chỉ xuất hiện trong CI logs | Leak ngoài image | Revoke/rotate và xử lý CI log retention/ACL |
| Image scan âm tính nhưng pipeline có `ARG TOKEN` | Chưa loại trừ rò rỉ | Xem history/provenance/cache/logs, kiểm soát lại phương pháp build |
| Secret mount đúng nhưng tool đã `echo` token | Confirmed log exposure | Revoke/rotate và sửa consumer/logger |

Không biến “không tìm thấy token hiện tại trong image mới” thành kết luận token cũ chưa từng bị lộ.

## 32. Bảng chẩn đoán các hiện tượng thường gặp

| Triệu chứng | Giả thuyết cần xét | Bằng chứng/giải pháp |
| --- | --- | --- |
| Final image không có file secret nhưng scanner vẫn báo | Secret trong layer cũ | `docker save`, quét từng layer, sửa Dockerfile |
| `docker history` có token | `ARG`/command/metadata rò rỉ | Ngừng `ARG` secret, thay mount, rebuild |
| `docker image inspect .Config.Env` có token | Đã dùng `ENV` | Bỏ ENV secret, rebuild, rotate nếu thật |
| `grep` raw tar âm tính nhưng scanner OCI báo | Layer nén/encoded hoặc referrer khác | Quét đúng blobs sau giải nén và metadata |
| Image final tốt nhưng exported cache chứa token | Intermediate stage hoặc cache mount ghi secret | Kiểm toán builder/cache exporters và consumer |
| Secret mount build lỗi `not found` | Sai `id`/`src`/env hoặc chưa cấp secret | So `--secret` với `RUN id`, `required=true` |
| Secret mount có file nhưng tool không đọc được | target/uid/gid/mode không đúng | Kiểm tra user/tool config, quyền tối thiểu |
| Build pass nhưng private dependency vẫn 401 | Credential scope/registry URL/config cache sai | Xem auth policy/log đã redact, nguồn mount |
| CI pipeline log in `.npmrc` | Debug logging hoặc package manager lưu auth | Tắt debug, review cache/log, rotate nếu thật |
| Image tag mới không còn secret nhưng registry digest cũ vẫn có | Artifact cũ còn lưu/pull | Rotate, registry inventory, cleanup theo policy |
| Registry image đa platform chỉ quét amd64 | arm64 chưa kiểm tra | Quét toàn bộ variants theo index digest |
| Buildx provenance mode max chứa build args | Dùng args cho dữ liệu nhạy cảm | Secret mount; kiểm tra attestation và CI policy |
| Secret đổi nhưng build dùng output từ cache cũ | Secret content không tự làm cache key đổi | Pin dependency version, cache strategy và verify outputs |
| Scanner báo “clean” nhưng binary có token encode | Detector chưa hiểu encoding/format | Review code generation và binary scanning |
| `docker save` không có attestations đã push | Image store/exporter không giữ OCI referrers | Quét registry referrers/metadata riêng |
| Docker Desktop lab khác CI Linux | Builder/OS/platform/exporter khác | Ghi builder version/platform và chạy kiểm chứng trên CI artifact |
| User muốn cho token vào `LABEL` để debug | Metadata sẽ lộ | Chỉ lưu secret reference/version, không lưu value |
| Đang có leak thật, operator định chạy `docker system prune -a` | Xóa bừa không thu hồi credential | Revoke/rotate trước, preserve evidence, cleanup có phê duyệt |

## 33. Checklist kiểm chứng trước khi push/publish image

### 33.1. Dockerfile và build context

- [ ] Không chứa literal secrets trong Dockerfile, `ARG`, `ENV`, `LABEL`, `CMD`/`ENTRYPOINT`.
- [ ] Không truyền secret qua `--build-arg` hoặc shell command-line literal.
- [ ] Build context tối thiểu; `.dockerignore` loại files nhạy cảm và folders không cần.
- [ ] Không `COPY` `.env`, `.npmrc`, private keys, AWS credentials hoặc secrets folder.
- [ ] Secret có nguồn được CI quản lý và được cấp bằng BuildKit `--secret`/`--ssh` phù hợp.
- [ ] `RUN --mount=type=secret` có `id` rõ, `required=true` khi bắt buộc.
- [ ] Tool tiêu thụ không in, copy hoặc lưu token vào file/cache/log.
- [ ] Multi-stage chỉ copy output được phép; build outputs đã kiểm tra.
- [ ] Base/dependencies pin theo policy; build script và package hooks đáng tin.
- [ ] Builder/CI runner/trust boundary được xác minh; jobs không tin cậy không có credential nhạy cảm.

### 33.2. Image và metadata

- [ ] Xác định final image ref/image ID/registry digest/platform.
- [ ] Kiểm tra final runtime không mang file secret hoặc credential trong app config.
- [ ] Kiểm tra image config: Env, Cmd, Entrypoint, Labels, exposed metadata.
- [ ] Kiểm tra build history; không công khai history/log chứa data thật.
- [ ] Quét **toàn bộ layers** và định dạng nén/OCI exporter phù hợp.
- [ ] Các detectors có kết quả và giới hạn được ghi nhận, không suy quá mức từ PASS.
- [ ] Multi-platform release được kiểm chứng ở mọi platform có thể deploy.
- [ ] Provenance/attestations/SBOM được review theo đúng subject digest.
- [ ] Cache exporters/intermediate stages và CI artifacts được quản lý.
- [ ] Registry pull/push identities và retention được giới hạn theo policy.

### 33.3. Pipeline và bằng chứng

- [ ] CI build không bật `set -x`/debug secrets ở bước có credential.
- [ ] Scan/lint được áp dụng trước push và trước deployment promotion.
- [ ] Phát hiện leak làm pipeline **fail closed** (không tự bỏ qua gate).
- [ ] Có cơ chế revoke/rotate và security incident escalation.
- [ ] Không lưu plaintext credential hoặc fingerprint nhạy cảm trong reports.
- [ ] Evidence ghi commit, CI run, builder version, image digest/platform, tool/policy version.
- [ ] Runtime deployment dùng **artifact đã kiểm chứng** qua immutable digest.
- [ ] CI logs/evidence có ACL, redaction, retention thích hợp.
- [ ] Đã thử một lab marker giả để chắc chắn gate thật sự phát hiện leak ở layer cũ.
- [ ] Reviewer xác nhận những nguồn **chưa quét** và rủi ro còn lại.

### 33.4. Kết quả tối thiểu của bài lab

| Hạng mục cần nộp | Evidence không chứa secret thật |
| --- | --- |
| Context/Buildx version | Tên context, builder driver/version, platform |
| Bad final rootfs | Dòng `final_filesystem_does_not_have_token_file` |
| Bad archive | `BAD_IMAGE: marker FOUND...`, không in marker |
| Good runtime | Dòng `secret_mount_was_available_without_copying_value` |
| Good raw/extracted archive | Kết quả `PASS` với sentinel giả |
| Image labels | `training.scope=build-secret-audit-005` cho cả hai |
| Giới hạn phép kiểm | Literal scan không thay regex/entropy/metadata/log review |
| Bài học rút ra | Xóa ở layer sau khác hoàn toàn việc không tạo secret layer |

## 34. Câu hỏi và bài tập tự kiểm tra

**Bài 1 — Mô hình image.** Một Dockerfile dùng `RUN echo "$TOKEN" > /tmp/token` rồi `RUN rm /tmp/token`. Vì sao container runtime không thấy file nhưng `docker save` có thể chứa token?

**Bài 2 — ARG vs ENV.** Vì sao `ARG TOKEN` không an toàn hơn `ENV TOKEN` theo nghĩa “bảo đảm không lộ” dù ARG không tự xuất hiện ở `Config.Env`?

**Bài 3 — BuildKit secret.** Vai trò của `--secret id=api_key,src=...` ở CLI và `RUN --mount=type=secret,id=api_key,required=true` trong Dockerfile khác nhau thế nào?

**Bài 4 — `required=true`.** Nếu quên truyền secret cho builder, nên fail hay fallback tải dependency bằng URL không bảo vệ? Vì sao?

**Bài 5 — File sharing.** Developer có `.npmrc` chứa token trong build context nhưng Dockerfile dùng `COPY . .`. Cần ít nhất ba thay đổi nào?

**Bài 6 — Secret mount vẫn leak.** `RUN --mount=type=secret,id=token cp /run/secrets/token /tmp/token` có đưa bí mật vào image không? Vì sao?

**Bài 7 — Multi-stage.** Nếu secret chỉ từng tồn tại trong builder stage và final stage không copy nó, có thể kết luận intermediate cache hoàn toàn sạch không?

**Bài 8 — History.** `docker history --no-trunc` không thấy token. Vì sao vẫn phải scan filesystem layers?

**Bài 9 — ENV.** Image có `ENV API_KEY=abc`; một `RUN unset API_KEY` ở layer sau có loại giá trị đó khỏi `Config.Env` không?

**Bài 10 — CI logs.** Final image scan PASS nhưng package manager đã in bearer token ra CI log. Có phải security incident không và hành động ưu tiên là gì?

**Bài 11 — Sentinel.** Trong lab, marker được tìm thấy trong bad archive mà final file đã bị xóa. Kết luận mạnh nhất được hỗ trợ là gì?

**Bài 12 — Scanner limits.** Quét raw tar không thấy marker nhưng quá trình build encode token thành Base64 rồi ghi vào file. Vì sao kết quả âm tính là false assurance?

**Bài 13 — Build cache.** Tại sao `docker builder prune` trên laptop không bảo đảm remote registry cache và mirrored image không còn secret?

**Bài 14 — Provenance.** Buildx `--provenance=mode=max` có thể làm lộ gì nếu pipeline truyền token bằng `--build-arg`? Cách tránh?

**Bài 15 — npm.** Đã mount `.npmrc` bằng BuildKit; những file/log nào ngoài secret mount vẫn cần kiểm tra?

**Bài 16 — SSH.** Khác biệt giữa giữ private SSH key ngoài image và không đóng private source repository contents vào image là gì?

**Bài 17 — Context.** `.dockerignore` giúp điều gì và không thể thay thế những biện pháp nào?

**Bài 18 — Registry.** Một image bad đã push với tag `latest`. Kỹ sư xóa tag và build image mới. Vì sao secret vẫn phải rotate?

**Bài 19 — Multi-platform.** Quét local amd64 image sạch. Những bước nào bổ sung trước khi tuyên bố OCI index đa platform sạch theo phạm vi đã định?

**Bài 20 — Báo cáo.** Hãy viết câu kết luận kiểm chứng sau lab `good` thật chính xác, không hứa quá mức.

**Bài 21 — Trust boundary.** Secret mount trong BuildKit có ngăn script npm postinstall độc hại lấy token và gửi qua Internet không? Phải thêm control gì?

**Bài 22 — Root cause.** Vì sao xử lý leak cần kết hợp sửa Dockerfile, rotation, registry inventory, cache/log cleanup và policy CI?

### Đáp án định hướng

1. `RUN rm` tạo whiteout/metadata xóa ở layer sau, không xóa bytes của layer trước. Final merged filesystem không phản ánh toàn bộ layers.
2. ARG có thể xuất hiện ở history/provenance/build args/logs hoặc được lệnh `RUN` ghi vào layer. ENV tồn tại ở image config; cả hai đều không dành cho secrets.
3. CLI cung cấp nguồn dữ liệu theo secret ID, Dockerfile chỉ định RUN step mount/target và kiểm tra secret bắt buộc.
4. Fail closed: tránh build một artifact không đúng hoặc chuyển sang phương thức auth không an toàn.
5. Loại `.npmrc` khỏi context/`COPY` bằng `.dockerignore`, dùng BuildKit secret mount với target đúng, review npm logs/cache/generated artifacts, tránh `COPY . .` rộng.
6. Có: consumer cố tình copy secret mount sang filesystem output, BuildKit không tự ngăn hành vi đó.
7. Không. Intermediate stage/cache/logs và các exported build artifacts vẫn phải được kiểm tra và quản lý quyền.
8. History là metadata command, không quét bytes trong layer tar; cần export/scan layers.
9. Không. `unset` chỉ tác động shell runtime của RUN step; không sửa image config ENV đã khai báo.
10. Có thể là credential exposure. Revoke/rotate token, hạn chế truy cập logs, xác định scope và sửa logging.
11. Image đã chứa literal marker giả ở một tầng nội dung bất biến dù file không còn trong runtime. Không cần dùng credential thật để chứng minh.
12. Detector literal chỉ tìm original bytes; encoded/compressed/compiled forms cần detector/giải nén khác.
13. Cache/exporter/registry/mirror/CI runner có lifecycle riêng; laptop prune không thu hồi toàn bộ artifact đã chia sẻ và không revoke credential.
14. Build argument values có thể xuất hiện trong provenance chi tiết. Không dùng ARG cho secret; dùng secret/SSH mounts và review attestation mode.
15. `node_modules`/generated files, npm cache/`_logs`, stdout/stderr, postinstall scripts, lockfiles, builder cache và CI artifact upload.
16. SSH agent mount không copy key mặc định nhưng source cloned và file output vẫn có thể nằm ở layers nếu build stage/export/copy làm vậy.
17. Giới hạn file được gửi trong context; không bảo vệ secret qua ARG/ENV, không gỡ leak image cũ và không ngăn build script tự log/copy token.
18. Digest/mirror/CI/backup/pullers cũ có thể đã lưu image và token; xóa tag không làm token đã lộ vô hiệu.
19. Thu index digest, per-platform digests, xuất và scan từng variant/layer, kiểm tra registry attestations/referrers, CI logs và cache theo scope.
20. “Đối với marker giả X, BuildKit secret mount được cấp trong RUN; final runtime, config/history và raw/extracted archive của image local được kiểm tra, không tìm thấy chuỗi literal; các đường encoded/cache/logs/provenance cần kiểm tra riêng ở production.”
21. Không. Script đang chạy có quyền đọc mount, có thể exfiltrate. Cần review/pin dependencies, limit egress, trusted builders, CI isolation và audit.
22. Sửa build design ngăn tái diễn, rotation chặn sử dụng credential đã lộ, inventory/cleanup giới hạn phát tán, và CI gates kiểm tra từ sớm. Một bước không thay thế các bước còn lại.

## 35. Tài liệu tham khảo

- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, environment/file sources và SSH mounts.
- [Dockerfile reference – RUN --mount=type=secret](https://docs.docker.com/reference/dockerfile/#run---mounttypesecret): cú pháp `id`, `target`, `required`, `uid/gid/mode`.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): ARG, ENV, scope và cảnh báo không dùng cho secrets.
- [Docker Docs – Build checks](https://docs.docker.com/build/checks/): Dockerfile static checks, gồm patterns nhạy cảm.
- [Docker Docs – SecretsUsedInArgOrEnv check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): vì sao ARG/ENV không dùng truyền bí mật.
- [Docker Docs – Build context](https://docs.docker.com/build/concepts/context/): nguồn build context và Dockerfile từ stdin.
- [Docker Docs – Dockerignore](https://docs.docker.com/build/building/context/#dockerignore-files): ngăn gửi file nhạy cảm vào context.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): chỉ mang runtime artifacts cần thiết vào final stage.
- [Docker Docs – Cache](https://docs.docker.com/build/cache/): layer cache và cache mounts.
- [Docker Docs – Cache invalidation](https://docs.docker.com/build/cache/invalidation/): secret values không trực tiếp tham gia cache invalidation.
- [Docker CLI – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--secret`, `--load`, metadata và exporters.
- [Docker CLI – docker image save](https://docs.docker.com/reference/cli/docker/image/save/): lưu image archive và layers.
- [Docker CLI – docker image history](https://docs.docker.com/reference/cli/docker/image/history/): xem các bước build và metadata history.
- [Docker CLI – docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image configuration.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance và SBOM gắn image.
- [Docker Docs – SLSA provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): mức độ provenance và build argument disclosure.
- [Docker CLI – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): kiểm tra image manifest/index theo digest.
- [OCI Image Format Specification](https://github.com/opencontainers/image-spec): định dạng image config, manifests và layers.
- [Docker Docs – Docker Scout](https://docs.docker.com/scout/): quét image và cung cấp thông tin chuỗi cung ứng.

## Kết luận

**Muốn kiểm chứng bí mật dựng không nằm trong image, đừng chỉ nhìn filesystem cuối cùng.** Docker image có thể còn chứa credential trong immutable layers ngay cả khi file đã bị xóa ở layer sau; ngoài ra phải xét image config, history, registry manifests, attestations, exported cache, build logs và các artifact phát sinh trong quy trình dựng.

Cách làm đúng bắt đầu bằng **không đưa secret vào layer ngay từ đầu**: dùng BuildKit `RUN --mount=type=secret` hoặc `--mount=type=ssh` cho bước thật sự cần truy cập, cấu hình `required=true`, thu hẹp build context bằng `.dockerignore`, giữ runtime stage tối thiểu và kiểm tra lệnh tiêu thụ không copy/in/log secret. BuildKit giải quyết cách **cấp phát** secret chứ không kiểm chứng hành vi của mọi script chạy trong builder.

Bài lab đối chứng bằng **marker giả** cho thấy rõ: image `bad` có final filesystem “sạch” nhưng layer archive chứa marker, trong khi image `good` dùng secret mount không để lại marker literal trong những nguồn đã quét. Kết quả này cung cấp bằng chứng về **phạm vi đã kiểm tra**, không chứng minh an toàn tuyệt đối với mọi secret/encoding/platform.

Trước khi phát hành image thực, hãy liên kết kết quả kiểm chứng với **đúng digest, platform, builder và CI run**, giữ reports có ACL, bật policy chặn rò rỉ, kiểm tra provenance/caches/logs và chỉ promote artifact đã pass. Nếu từng để **credential thật** trong image, cần ưu tiên **revoke/rotate và điều tra phạm vi phơi lộ**; xóa tag hoặc rebuild một image mới không thể thu hồi những bản sao bí mật đã bị phát tán.



