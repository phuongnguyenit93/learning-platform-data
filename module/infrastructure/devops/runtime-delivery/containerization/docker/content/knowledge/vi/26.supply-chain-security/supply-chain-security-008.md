# Quét dữ liệu nhạy cảm trong ngữ cảnh dựng và lịch sử layer

Một nhóm phát triển đóng gói ứng dụng bằng Dockerfile:

```dockerfile
FROM alpine:3.21
COPY . /app
RUN rm -f /app/.env
```

Họ cho rằng file `.env` không còn trong container nên không bị rò rỉ. Nhưng file có thể **đã nằm trong layer do `COPY` tạo ra**, còn lệnh `RUN rm` chỉ ghi nhận việc xóa ở một layer phía sau. Khi image được lưu thành archive, chia sẻ qua registry hoặc bị người có quyền truy cập artifact phân tích, dữ liệu ban đầu vẫn có nguy cơ bị khôi phục. Tương tự, truyền mật khẩu qua `ARG`, `ENV` hoặc command của `RUN` có thể để lại thông tin trong image config, metadata, lịch sử dựng, cache, provenance hay build logs.

Đây là bài học thuộc chương **An toàn chuỗi cung ứng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Trong quá trình học Docker Engine, image/layer, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên và vận hành bảo mật, người học cần bảo vệ không chỉ container đang chạy mà cả **tất cả đầu vào và đầu ra của pipeline tạo image**.

Mục tiêu: nhận diện nguồn dữ liệu nhạy cảm, giải thích chính xác vì sao một secret có thể tồn tại ngoài final filesystem, tổ chức quét build context và image/history/cache, áp dụng `.dockerignore` và BuildKit secret mounts đúng cách, đồng thời biết **thu hồi credential và tái tạo artifact sạch** khi xảy ra rò rỉ.

**Nguyên tắc quan trọng:** việc không tìm thấy secret trong filesystem cuối cùng, trong `docker history`, hoặc trong kết quả của một công cụ quét **không chứng minh** secret chưa từng đi vào build context, layer, cache, build log hay registry.

## 1. “Dữ liệu nhạy cảm” trong quy trình Docker build gồm những gì?

Secret không chỉ là mật khẩu trong `.env`. Trong build context, repository, CI workspace hoặc artifact có thể xuất hiện:

| Nhóm | Ví dụ | Rủi ro nếu lọt vào image/build cache |
| --- | --- | --- |
| Mật khẩu và token | Database password, OAuth token, API key | Truy cập trái phép dịch vụ |
| Khóa riêng | SSH private key, TLS private key, signing key | Mạo danh, giải mã hoặc ký artifact |
| Cloud credentials | IAM access keys, service account JSON, kubeconfig | Chiếm tài nguyên cloud/cluster |
| Package registry credentials | `.npmrc`, `.pypirc`, `.netrc`, Maven settings có credential | Tải/publish package trái phép |
| Tài khoản CI/CD | Deploy token, registry push credential | Thay image/tag hoặc pipeline |
| Dữ liệu khách hàng | Database dump, báo cáo, file backup, PII | Lộ thông tin và vi phạm tuân thủ |
| Cấu hình nội bộ | Internal URLs, sơ đồ mạng, endpoint admin | Tăng khả năng trinh sát/tấn công |
| Artifact ký/phát hành | Certificate bundles có private key, signing material | Giả mạo nguồn gốc release |
| Tập tin tạm | Shell history, debug logs, crash dumps | Chứa secret vô tình được in ra |

Một file tên `config.json` không tự là secret; một file `.txt` có thể chứa private key. Vì vậy quét theo **tên file**, **nội dung**, **định dạng**, **mẫu credential**, **entropy** và **bối cảnh sử dụng** phải kết hợp.

**Lưu ý:** secret scanners có false positives và false negatives. Cần có quy trình xác minh, không mặc định mọi chuỗi khớp regex là một credential còn hoạt động.

## 2. Build context là bề mặt rò rỉ đầu tiên

Lệnh:

```bash
docker build -t example/app:dev .
```

dùng `.` làm **build context**. Với local filesystem context, Docker/BuildKit xem các file được phép bởi ignore rules làm đầu vào để builder sử dụng cho các chỉ thị như `COPY` và `ADD`.

```mermaid
flowchart TD
    REPO["Working tree / CI workspace"] --> IGN["Lọc theo .dockerignore và quy tắc context"]
    IGN --> CONTEXT["Build context có thể cung cấp cho builder"]
    CONTEXT --> COPY["COPY / ADD"]
    CONTEXT --> RUN["Build steps, tools và package managers"]
    COPY --> LAYERS["Image layers"]
    RUN --> LAYERS
    RUN --> CACHE["Build cache / intermediate stages"]
    LAYERS --> IMAGE["Final image, archive, registry"]
    CACHE --> EXPORT["Local hoặc remote cache export"]
    IMAGE --> DEPLOY["Container được triển khai"]
```

Nếu developer chạy:

```bash
docker build -f docker/Dockerfile .
```

thì context vẫn là **dấu chấm ở cuối**, không phải tự động là thư mục `docker/` chứa Dockerfile. Một file `secrets/prod.env` dưới repository root có thể nằm trong context nếu không được loại trừ, dù Dockerfile ở thư mục con.

### Build context không đồng nghĩa mọi file đều xuất hiện trong final image

Cần phân biệt ba điều:

1. Một file **có mặt trong context**: builder có khả năng truy cập nó theo cơ chế context.
2. Một file được **`COPY`/`ADD` vào layer**: nội dung có thể trở thành một phần lịch sử artifact.
3. Một file còn **hiển thị trong filesystem của final container**: chỉ thể hiện trạng thái sau khi các layers được áp dụng.

Đây là ba mốc khác nhau. Với BuildKit, cơ chế truyền file có thể tối ưu theo nhu cầu thay vì luôn gửi mọi byte của context ngay từ đầu; tuy nhiên **không được dùng tối ưu hóa truyền tải như một ranh giới bảo mật**. Tốt nhất là không đặt secret trong context nếu không cần.

### Compose cũng có build context

```yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile
```

Ở ví dụ này, context là project directory theo các quy tắc Compose về đường dẫn. Vì vậy một cấu hình Compose hợp lệ **không bảo đảm** builder chỉ nhận file thuộc thư mục `docker/`.

## 3. Các đường rò rỉ từ context tới artifact

Có nhiều cơ chế dẫn tới lộ dữ liệu:

```mermaid
flowchart LR
    S["Secret trong source / CI"] --> A["COPY/ADD"]
    S --> B["ARG/ENV"]
    S --> C["RUN command / scripts"]
    S --> D["Build logs"]
    A --> L["Image layers"]
    B --> M["Image config, history, metadata"]
    C --> L
    C --> H["Build cache / outputs"]
    D --> LOG["CI logs/artifacts"]
    L --> REG["Registry và image archives"]
    M --> REG
    H --> RC["Cache exports và builder store"]
```

| Đường rò rỉ | Ví dụ | Nơi cần kiểm tra |
| --- | --- | --- |
| `COPY . .` | Copy cả `.env`/`.npmrc` vào image | Layers, final FS, archive |
| `ADD` local artifact | Thêm archive chứa config nhạy cảm | Extracted files, các layers |
| `ARG SECRET=...` | Build arg chứa token thật | History, metadata/provenance, logs/cache |
| `ENV TOKEN=...` | Bền trong image config | `docker image inspect`, container env |
| `RUN echo ...` | In secret vào stdout hoặc ghi ra file | Build logs, layer, caches |
| `RUN curl -u user:pass` | Credentials có trong command/arguments | Build command/history, process/logs |
| Package manager config | Registry token trong `.npmrc` | Intermediate layer, cache, package logs |
| Multi-stage builder | Stage build giữ credential | Local/remote build cache, export sai target |
| CI debug output | In env/build args toàn bộ | CI log/artifact retention |
| Registry/cache exporter | Đẩy artifact hoặc intermediate cache ra remote | Registry ACL, retention, access logs |

Dù final container chạy non-root và rootfs readonly, **secret đã rò vào image** vẫn là sự cố chuỗi cung ứng. Hardening runtime không tự tẩy dữ liệu của artifact.

## 4. Docker image layer lưu gì? Vì sao `RUN rm` không xóa dấu vết trước đó?

Một image container thông thường được tạo từ **các filesystem layers** cùng image configuration và metadata. Mỗi lệnh Dockerfile có thể sinh ra thay đổi filesystem hoặc config tùy cách build.

Ví dụ:

```dockerfile
FROM alpine:3.21
COPY lab-token.txt /tmp/lab-token.txt
RUN rm -f /tmp/lab-token.txt
CMD ["sh"]
```

Diễn giải:

```text
Base image
  ↓
Layer A: thêm /tmp/lab-token.txt, có nội dung
  ↓
Layer B: ghi nhận việc xóa /tmp/lab-token.txt (whiteout)
  ↓
Final filesystem: /tmp/lab-token.txt không hiển thị
```

Khi áp dụng các layer từ dưới lên, file đã bị xóa không còn xuất hiện ở **merged view**. Tuy nhiên **layer A vẫn mang byte của file gốc** nếu nó được xuất vào final image. Người có image archive hoặc quyền đọc layer blobs có thể phân tích dữ liệu còn lưu trong layer.

**Vì sao?** Các layer là đối tượng theo nội dung được tái sử dụng, không phải một ổ đĩa chung được sửa trực tiếp. Bước `RUN rm` không quay lại ghi đè nội dung layer đã tạo trước đó.

### Cần phân biệt trường hợp khác

Nếu file chỉ được tạo rồi xóa **trong cùng một lệnh RUN trước khi layer filesystem được ghi nhận**, nội dung đó có thể không xuất hiện trong resulting filesystem layer. Nhưng đừng xem đây là cách an toàn để xử lý secret:

- Command text và build logs vẫn có thể chứa dữ liệu.
- Build cache, intermediate outputs hoặc công cụ trong bước RUN có thể ghi secret ở nơi khác.
- Một thay đổi Dockerfile sau này có thể vô tình tách lệnh hoặc tạo file mới.
- CI/attestation/provenance có thể ghi nhận một số tham số build.
- Secret có thể đã nằm trong source context hoặc một intermediate stage.

**Cách đúng:** không đưa secret vào layers ngay từ đầu; dùng cơ chế cấp secret riêng của builder khi thật sự cần.

## 5. `docker history` cho thấy gì và không cho thấy gì?

Để quan sát lịch sử image:

```bash
docker image history example/app:dev
```

Có thể dùng:

```bash
docker image history --no-trunc example/app:dev
```

`--no-trunc` giúp xem đầy đủ hơn biểu diễn command/history được lưu trong image metadata. Đây là nguồn bằng chứng hữu ích để phát hiện những dấu hiệu như:

- `RUN echo ...` chứa chuỗi cấu hình nhạy cảm.
- Build commands có `--password=...` hoặc URL kèm credentials.
- Những bước `COPY` quá rộng, `ADD` archive không rõ nguồn.
- Một lệnh `RUN rm` xuất hiện sau bước copy có rủi ro.

**Giới hạn quan trọng:** history **không phải bản liệt kê đầy đủ nội dung file của mọi layer**. Nếu history chỉ hiện `COPY . /app`, nó có thể không nêu tên `lab-token.txt` dù nội dung file đã nằm trong layer. Vì vậy kiểm tra history sạch **không chứng minh** artifact không có secret.

### Image configuration cũng quan trọng

```bash
docker image inspect example/app:dev
```

Các trường cần xem trong phạm vi được phép:

```text
.Config.Env
.Config.Labels
.Config.Cmd
.Config.Entrypoint
.Config.User
.RootFS.Layers
```

Ví dụ dùng thông tin cấu hình để tìm dấu hiệu lộ secret qua `ENV`:

```dockerfile
ENV API_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET
```

Token giả trong ví dụ sẽ tồn tại dưới dạng biến môi trường của image và có thể hiển thị qua inspect, dù không hề có file `.env` nào.

**Không chạy `docker image inspect` của artifact production rồi in toàn bộ output ra CI log công khai.** Nó có thể chứa credentials hoặc thông tin nội bộ chưa được redacted.

## 6. `.dockerignore`: giảm những file được đưa vào build context

Với local build context, đặt file `.dockerignore` ở **root của build context** theo cấu hình Docker được dùng:

```text
project/
├── .dockerignore
├── Dockerfile
├── src/
├── .env
├── .git/
├── .npmrc
└── secrets/
```

Một mẫu `.dockerignore` khởi đầu:

```dockerignore
.git
.env
.env.*
secrets
*.pem
*.key
*.p12
*.pfx
*.kubeconfig
id_rsa
id_ed25519
*.log
*.dump
*.sql
node_modules
.venv
__pycache__
dist
```

Mẫu này **phải được điều chỉnh cho project**: đôi khi `dist` là output chính cần copy, hoặc `.sql` là migration script hợp lệ. Tuyệt đối không copy nguyên ignore rules rồi làm hỏng build mà không xem tác động.

### `.dockerignore` không phải secret scanner

Nó dựa vào **quy tắc file pattern**, không đánh giá nội dung thực. Một token có thể nằm trong `config.txt`, source `.js`, README hoặc file nhúng trong archive mà pattern không loại trừ.

Ngoài ra `.dockerignore` không xóa secret đã:

- Được commit trong Git history.
- Từng được dùng trong một build trước.
- Được đưa qua `ARG`, `ENV`, CI debug output.
- Xuất hiện trong image layer/cache đã push.
- Bị copy bởi context khác hoặc quá trình sinh file của pipeline.

Vì vậy phải dùng **ignore + scan + review + artifact verification**, không chỉ ignore.

### Dockerfile-specific ignore files

Docker hỗ trợ cơ chế file ignore riêng theo Dockerfile trên môi trường/version phù hợp, ví dụ một Dockerfile tên `build.Dockerfile` có thể có file `build.Dockerfile.dockerignore` ở cùng thư mục. Quy tắc ưu tiên và nơi đặt file cần được kiểm tra theo builder/version được chuẩn hóa.

Đừng giả định `.dockerignore` ở repository root luôn điều khiển mọi `docker build -f ... CONTEXT`. Điều quyết định là **build context được chỉ định** và các ignore rules thực sự áp dụng.

## 7. Không được nhầm “secret không có trong context” với “secret không có trong Git”

Một file `.env` bị ignore khỏi build context vẫn có thể:

- Bị commit trong một commit trước và còn trong lịch sử Git.
- Nằm trong CI workspace hoặc artifact cache.
- Được in ra trong pipeline khi debug.
- Được cấp vào build qua môi trường hoặc CLI flags.
- Được chứa trong dependency source tải ở bước build.

Do đó cần hai góc nhìn quét:

| Phạm vi | Câu hỏi | Công cụ/phương pháp |
| --- | --- | --- |
| Working tree và build context | Có file nhạy cảm hoặc token trong nội dung hiện tại không? | Filesystem secret scanner, kiểm tra ignore rules |
| Repository history | Credential từng được commit chưa? | Git-aware secret scanner, commit diff review |
| Dockerfile/CI config | Build args, ENV, commands có mang secret không? | Policy/lint, review |
| Final image filesystem | Secret có xuất hiện trong file còn nhìn thấy không? | Image secret scanner |
| Layer archive và metadata | Secret có tồn tại trong layer cũ, config hoặc history không? | Layer-aware/offline inspection, history |
| Build cache và intermediate stages | Secret có từng được ghi vào cache/export không? | Cache inventory, access review, targeted audit |
| Registry/CI outputs | Artifact hoặc log nào đã được publish? | Registry/CI inventory, audit logs |

Không có một công cụ duy nhất luôn bao phủ đầy đủ tất cả các phạm vi này.

## 8. Vòng đời một credential trong build pipeline

Một secret có thể đi qua nhiều nơi hơn tưởng tượng:

```mermaid
flowchart TD
    CREDS["Credential trong secret store / local workspace"] --> CI["CI runner"]
    CI --> CONTEXT["Build context"]
    CI --> ARGS["Build arguments / scripts / env"]
    CONTEXT --> BUILD["Dockerfile build"]
    ARGS --> BUILD
    BUILD --> CACHE["Builder cache"]
    BUILD --> IMG["Image + config + layers"]
    BUILD --> LOGS["CI build logs"]
    CACHE --> REM["Cache exporter / registry"]
    IMG --> REG["Image registry"]
    REG --> RUN["Deployment"]
    LOGS --> OBS["Log retention / artifacts"]
```

Cần biết **vị trí lưu**, **ai có quyền đọc**, **retention**, **cách thu hồi credential** và **cách hủy artifact bị ảnh hưởng** cho từng bước.

Một secret **chỉ tồn tại vài giây lúc build** vẫn có thể trở thành sự cố dài hạn nếu bước build viết nó ra image layer rồi image được đẩy lên registry lưu nhiều năm.

## 9. Scanning trước khi build: càng sớm càng tốt

Đưa kiểm tra dữ liệu nhạy cảm vào ít nhất ba vị trí:

1. **Developer workstation/pre-commit:** tránh commit nhầm.
2. **Pull request/CI:** quét working tree, Git history/diff và cấu hình build trước khi cấp registry credentials.
3. **Trước push image:** quét artifact, metadata và những vùng có thể lưu secrets sau build.

### Những kiểu kiểm tra cơ bản

- Tên file nhạy cảm: `.env`, `.npmrc`, `id_rsa`, backup, dump.
- Regex cho private key PEM, token/credential format phổ biến.
- High-entropy strings với ngữ cảnh đủ mạnh.
- Credential detector có hỗ trợ provider-specific rules.
- Kiểm tra Dockerfile không dùng `ARG`/`ENV` cho secret.
- Kiểm tra `COPY . .` hoặc context quá rộng.
- Kiểm tra source được loại trừ đúng bởi `.dockerignore`.
- Kiểm tra dependency/package manager configuration không ghi token ra output.

**False positive**: một chuỗi giả trong unit test hoặc documentation có thể giống API key.

**False negative**: một token được mã hóa, tách chuỗi, nén trong archive hoặc có định dạng lạ có thể qua mắt detector.

Không coi hai kết quả là lỗi của công cụ; phải thiết kế quy trình triage và thêm rule phù hợp.

## 10. Dùng công cụ secret scanning: chọn đúng chế độ quét

Các công cụ phổ biến trong thực hành gồm **Gitleaks**, **Trivy secret scanning**, **TruffleHog** và những công cụ theo chính sách nội bộ. CLI flags, detector set và khả năng quét archive/layers có thể thay đổi theo phiên bản.

### Ví dụ quét Git history bằng Gitleaks

Trên phiên bản hỗ trợ lệnh `git`:

```bash
gitleaks version
gitleaks git --help
gitleaks git --redact .
```

`--redact` là lựa chọn cần cân nhắc để giảm việc in giá trị bí mật trong output trên các phiên bản hỗ trợ. Với phiên bản cũ, cách gọi có thể dùng `detect` hoặc option khác, vì vậy hãy xem `--help` của bản **được tổ chức pin** trước khi đưa vào CI.

### Ví dụ quét filesystem với Trivy

```bash
trivy version
trivy fs --scanners secret --exit-code 1 .
```

Theo cơ chế/version hỗ trợ, exit code khác 0 giúp pipeline dừng khi công cụ phát hiện vấn đề theo policy. **Phải kiểm tra version, severity/rule settings và behavior chính xác**, vì không phải mọi finding đều có cùng mức rủi ro.

### Ví dụ quét image

```bash
trivy image --scanners secret --exit-code 1 example/app:dev
```

Câu lệnh có ý nghĩa kiểm tra dữ liệu nhạy cảm ở phạm vi image mà công cụ/version đó hỗ trợ. **Không mặc định rằng lệnh này đã quét mọi layer cũ, mọi cache, mọi intermediate stage hoặc mọi registry artifact**. Một số scanner chú trọng filesystem hợp nhất; vì vậy cần **layer-aware audit** riêng khi có nghi ngờ secret được `COPY` rồi `RUN rm`.

### Quy tắc xử lý kết quả scan

- Không in raw credentials vào PR comments hoặc public CI logs.
- Ghi **file path, loại detector, rule ID, mức nghiêm trọng và fingerprint được bảo vệ**, không phát tán giá trị token.
- Quét lại sau khi khắc phục.
- Không tự thêm allowlist rộng chỉ để chuyển pipeline thành xanh.
- Nếu phát hiện credential thật, thực hiện **revoke/rotate ngay theo quy trình** trước khi chỉ xóa dòng source.

**Ghi chú:** các công cụ trên là ví dụ; bài học không yêu cầu cài hay chạy chúng trên host production chưa được phê duyệt.

## 11. Đọc Dockerfile như một security review

Khi xem Dockerfile, không chỉ hỏi “image có build được không?” mà cần hỏi **bước nào có khả năng mang secret vào artifact**.

Ví dụ có vấn đề:

```dockerfile
FROM alpine:3.21

ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN

COPY . /app
RUN echo "$REGISTRY_TOKEN" > /app/token.txt
RUN rm -f /app/token.txt
```

Các vấn đề:

1. `ARG REGISTRY_TOKEN` được dùng để truyền secret qua cơ chế **không dành cho secret**.
2. `ENV` đưa giá trị vào **image configuration**, có thể còn ở final image.
3. `COPY .` có thể mang theo `.env`/credentials nếu context không được lọc.
4. Lệnh ghi file tạo secret trong filesystem layer; xóa sau đó không xóa layer cũ.
5. Command/metadata/logs/cache cũng có thể lưu dấu vết giá trị.
6. Người có quyền đọc artifact/registry có thể thu được thông tin ngoài ý muốn.

**Không chạy Dockerfile này với token thật.** Nó là một phản ví dụ để nhận diện nguy cơ.

### Một tập câu hỏi khi review

| Vị trí | Cần hỏi |
| --- | --- |
| `FROM` | Base image có nguồn/digest được tin cậy không? |
| `ARG` | Có truyền credential/token/private key không? |
| `ENV` | Giá trị này có an toàn để người có image đọc không? |
| `COPY`/`ADD` | Nguồn có đúng một tập file nhỏ và đã được scan không? |
| `RUN` | Script có viết/in secret, cài package với auth không? |
| Build stage | Stage nào có quyền truy cập secret, output đi đâu? |
| Cache | Có export `mode=max`/intermediate layers chứa dữ liệu không? |
| Log | Build step có bật verbose/debug và in headers/token không? |
| Final image | Image config, filesystem và archive đã được kiểm tra chưa? |

## 12. Build arguments không phải secret mounts

Một thói quen không an toàn:

```bash
docker build \
  --build-arg TOKEN=ACTUAL_SECRET_VALUE \
  -t example/app:dev .
```

Không đưa secret thật trực tiếp vào CLI arguments như trên. Giá trị có thể lộ qua shell history, process arguments, CI debug output và thông tin build metadata theo tool/version.

Trong Dockerfile:

```dockerfile
ARG TOKEN
RUN echo "$TOKEN" > /tmp/token
```

thì việc ghi `TOKEN` ra filesystem càng khiến nguy cơ rõ ràng.

### Khi nào `ARG` phù hợp?

Dùng cho **cấu hình không nhạy cảm**:

```dockerfile
ARG APP_VERSION=dev
LABEL org.opencontainers.image.version=$APP_VERSION
```

Ví dụ:

```bash
docker build --build-arg APP_VERSION=1.4.2 -t example/app:1.4.2 .
```

Một version string thường là metadata hợp lệ. **Không đánh tráo secret thành “build arg tạm”** chỉ vì nó được dùng trong một stage và không còn ở final command.

## 13. `ENV` có thể để lại dấu vết ngay cả khi không có file secret

Ví dụ:

```dockerfile
ENV SERVICE_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET
```

Giá trị của `ENV` là một phần image config và có thể được thừa hưởng khi tạo container.

Khi inspect:

```bash
docker image inspect --format \
  '{{json .Config.Env}}' \
  example/app:dev
```

**Đây là cấu hình image, không phải kho chứa secret.** `ENV` thích hợp cho các giá trị như `PORT=8080`, `LOG_FORMAT=json`, nhưng không phù hợp để đóng gói token hoặc password cần bảo mật.

### Runtime environment cũng cần cân nhắc

Nếu credential được cấp qua `docker run -e`, Compose `environment` hay `env_file`, nó không tự nằm trong image layer được build trước đó. Tuy nhiên giá trị runtime có thể hiển thị qua container inspect cho người có quyền Docker API, logs, process environment hoặc crash dumps. Với production, secret managers/file-based secrets có quyền kiểm soát phù hợp thường tốt hơn plain environment khi khả thi.

**Phân biệt hai ranh giới:** bí mật không đi vào **image artifact** chưa có nghĩa bí mật runtime đã được quản lý an toàn.

## 14. Multi-stage build giúp thu nhỏ final image, nhưng không phải giấy phép để làm rò secret

Một Dockerfile multi-stage có thể có:

```dockerfile
FROM alpine:3.21 AS builder
RUN echo "build output" > /out.txt

FROM alpine:3.21 AS runtime
COPY --from=builder /out.txt /out.txt
CMD ["cat", "/out.txt"]
```

Final image chỉ lấy file được copy từ stage `builder` theo cấu hình này; nó không tự chứa toàn bộ filesystem của stage build.

Nhưng nếu builder stage dùng secret không đúng cách:

```dockerfile
FROM alpine:3.21 AS builder
COPY lab-token.txt /tmp/lab-token.txt
RUN rm /tmp/lab-token.txt
```

thì secret có thể vẫn tồn tại trong **intermediate stage layers/cache**, ngay cả khi final stage không copy secret. Một remote cache export hoặc quyền truy cập builder có thể khiến dữ liệu lộ ra.

### Giới hạn bảo vệ của multi-stage

- Nó giúp tách toolchain/build output khỏi final runtime image.
- Nó giảm phạm vi những file được đưa vào final artifact.
- Nó **không tự làm sạch builder cache và các layers đã tạo**.
- Nó **không tự bảo vệ secret trong command text, logs hoặc provenance**.
- Một `COPY --from=builder` quá rộng vẫn có thể mang nhầm secret sang final image.

**Cách an toàn hơn:** không đưa secret vào filesystem layer của stage nào; chỉ cấp nó trong lúc cần qua BuildKit secret mount.

## 15. BuildKit secret mounts: cấp secret mà không tạo file secret trong image layer

BuildKit cung cấp cơ chế secret mount cho một bước `RUN`. Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=demo_token,required=true \
    sh -c 'test -s /run/secrets/demo_token && echo "secret file available during this RUN"'

CMD ["sh", "-c", "echo image built"]
```

Cơ chế:

1. Builder nhận một secret input ngoài Dockerfile.
2. Trong bước `RUN`, secret được mount ở path mặc định như `/run/secrets/demo_token`.
3. Build command có thể đọc secret khi cần.
4. Secret mount không được đưa vào resulting filesystem layer theo thiết kế BuildKit, **nếu command không tự ghi/copy nội dung nó ra nơi khác**.
5. Secret cũng không nên được in vào logs/command arguments.

### Ví dụ gọi build với dữ liệu giả

Trên POSIX shell:

```bash
export DEMO_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET

docker build \
  --secret id=demo_token,env=DEMO_TOKEN \
  -f Dockerfile.secret \
  -t example/secret-demo:lab .

unset DEMO_TOKEN
```

Đây là **marker giả** cho lab, không phải credential thật. Nếu tên `Dockerfile.secret` khác, phải thay bằng file thực. Cách `export/unset` khác trong PowerShell; không sao chép nguyên lệnh vào terminal Windows mà không điều chỉnh.

### Cảnh báo quan trọng

BuildKit secret mount **không tự ngăn lập trình viên làm điều này**:

```dockerfile
RUN --mount=type=secret,id=demo_token \
    cp /run/secrets/demo_token /app/token.txt
```

Nếu secret được copy vào layer, scanner vẫn có thể phát hiện rò rỉ. Cũng cần tránh:

- In secret ra stdout/stderr.
- Đưa secret vào URL/command line có thể được log.
- Viết secret vào package manager config được giữ trong image/cache.
- Đưa secret vào build output files, SBOM hoặc test artifacts.
- Đẩy remote cache không được kiểm soát.
- Dùng BuildKit secret như một runtime secret store.

**Kết luận đúng:** secret mounts giảm rủi ro **đưa giá trị secret vào artifact trong quá trình build**, nhưng yêu cầu build script xử lý dữ liệu đúng cách.

## 16. Secret trong Compose build và SSH mounts

Với Docker Compose hỗ trợ Build Specification:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - private_registry_token

secrets:
  private_registry_token:
    environment: PRIVATE_REGISTRY_TOKEN
```

Khi Dockerfile dùng:

```dockerfile
RUN --mount=type=secret,id=private_registry_token,required=true \
    sh -c 'test -s /run/secrets/private_registry_token'
```

Compose có thể cấp secret từ biến môi trường của **CLI/build** cho bước `RUN`, theo mức hỗ trợ phiên bản. Biến `PRIVATE_REGISTRY_TOKEN` phải được cấp qua cơ chế CI secret manager, không commit vào YAML.

**Phân biệt:** top-level `secrets` được service dùng ở runtime và `build.secrets` phục vụ builder là những phạm vi sử dụng khác nhau; cần khai báo đúng đường đi của dữ liệu.

### SSH agent forwarding cho build

BuildKit cũng có SSH mount để build step truy cập SSH agent khi cần fetch private dependency theo cách được hỗ trợ:

```dockerfile
RUN --mount=type=ssh \
    sh -c 'echo "SSH mount configured for this build step"'
```

Đây là ví dụ về cú pháp, chưa thực hiện SSH thực sự. Để fetch từ Git host, cần cấu hình `--ssh`, `known_hosts`, network access và builder policy đúng. **Không `COPY ~/.ssh` hoặc private key vào image** chỉ để clone source private.

Secret mounts và SSH mounts là **inputs được cấp có chủ đích**: chỉ bật ở những build steps và runners cần chúng, theo nguyên tắc đặc quyền tối thiểu.

## 17. Build cache và remote cache là một phần của chuỗi cung ứng

Khi Docker/BuildKit cache một bước build, có thể lưu trạng thái filesystem hoặc metadata của bước đó. Các cache exporters có thể làm dữ liệu rời khỏi máy CI/builder.

Ví dụ mô hình:

```text
Developer / CI runner
    ↓ docker buildx build
Builder local cache
    ↓ --cache-to (nếu cấu hình)
Registry / object storage cache
    ↓ --cache-from
Builder khác
```

Với workflow dùng `--cache-to`/`--cache-from`, cần đánh giá:

- Registry/cache store có riêng tư và ACL tối thiểu không?
- Có cho phép export intermediate cache stages rộng hơn cần thiết không?
- Những bước build nào từng có secret file trong filesystem layer?
- Cache key/metadata có xuất hiện đường dẫn hoặc giá trị nhạy cảm không?
- Ai có quyền pull cache và retention bao lâu?
- Có cơ chế rotate/retire cache sau incident không?

Ví dụ Buildx có thể hỗ trợ cache exporter registry:

```bash
docker buildx build \
  --cache-to=type=registry,ref=registry.example.com/team/buildcache:demo,mode=max \
  --cache-from=type=registry,ref=registry.example.com/team/buildcache:demo \
  -t registry.example.com/team/app:demo .
```

**Đây chỉ là ví dụ cú pháp**, registry/image phải thay bằng địa chỉ có thật và không chạy push/export nếu chưa được phép. `mode=max` có thể xuất nhiều cache intermediate hơn; không dùng trên pipeline có nguy cơ tạo layer chứa secret không kiểm soát.

### Sau khi thu hồi credential, cache cũ vẫn là một đối tượng cần xử lý

Nếu secret đã ghi vào một cached layer, việc sửa Dockerfile và build lại final image không tự đảm bảo cache blob cũ bị xóa khỏi mọi builder/remote registry. Cần inventory, hạn chế quyền, hết hạn/xóa theo policy và kiểm tra bản sao.

## 18. Lab an toàn: dùng marker giả, không dùng token thật

Bài thực hành sẽ tạo **hai image thử nghiệm** từ thư mục nhỏ:

- `scanlab:unsafe`: cố ý copy một file chứa **marker giả**, sau đó xóa file ở layer tiếp theo.
- `scanlab:safe`: loại file khỏi context bằng `.dockerignore` và chỉ copy những file public.

Sau đó kiểm tra:

1. File không còn trong merged filesystem của image unsafe.
2. Marker vẫn có thể hiện diện trong một layer của image unsafe khi xem archive.
3. Image safe không chứa marker trong các layers do lab tạo ra.
4. `docker history` đơn thuần không phải công cụ tìm mọi file secret.
5. Bài lab không yêu cầu credential thật, registry login hoặc push image ra ngoài.

### Điều kiện

- Docker Engine/Docker Desktop ở Linux containers mode.
- Có thể pull `alpine:3.21`.
- Máy có Python 3 để chạy script **phân tích archive lab**; script nằm ngoài container và chỉ đọc file `docker save` do lab tạo.
- Có shell kiểu Bash/sh để chạy phần lệnh minh họa. PowerShell cần điều chỉnh quoting/file creation.
- Chọn thư mục mới không chứa dữ liệu quan trọng; không dùng Docker context production.
- Không push images của lab lên registry công khai.
- Không dùng `docker system prune` hoặc xóa build cache toàn host khi dọn lab.

**An toàn dữ liệu:** mọi chuỗi “secret” trong lab đều là `TRAINING_ONLY_NOT_A_REAL_SECRET`, một marker công khai không thể dùng để xác thực.

## 19. Lab bước 1: cấu trúc context và file thử nghiệm

Tạo cấu trúc:

```text
secret-scan-lab/
├── unsafe/
│   ├── Dockerfile
│   ├── public.txt
│   └── lab-token.txt
├── safe/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── public.txt
│   └── lab-token.txt
└── scan_layers.py
```

Trên Bash/sh ở thư mục `secret-scan-lab`:

```bash
mkdir -p unsafe safe

printf 'public application data\n' > unsafe/public.txt
printf 'public application data\n' > safe/public.txt

printf 'TRAINING_ONLY_NOT_A_REAL_SECRET\n' > unsafe/lab-token.txt
printf 'TRAINING_ONLY_NOT_A_REAL_SECRET\n' > safe/lab-token.txt
```

Hai file `lab-token.txt` có cùng marker giả để so sánh ảnh hưởng của Dockerfile và `.dockerignore`.

### Dockerfile không an toàn

File `unsafe/Dockerfile`:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY . /app
RUN rm -f /app/lab-token.txt
CMD ["cat", "/app/public.txt"]
```

Điểm rủi ro là **`COPY . /app` chạy trước khi xóa**. File marker từng được copy vào một filesystem layer của image.

### Dockerfile an toàn hơn

File `safe/Dockerfile`:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY public.txt /app/public.txt
USER 10001:10001
CMD ["cat", "/app/public.txt"]
```

Nó copy **đúng file công khai cần thiết**, không copy cả context. Việc dùng UID không phải root hữu ích cho runtime, nhưng yếu tố chính ngăn leak ở đây là **không copy marker**.

### Ignore rules cho safe context

File `safe/.dockerignore`:

```dockerignore
lab-token.txt
.env
.env.*
.git
*.pem
*.key
*.p12
*.log
```

Đây là bảo vệ bổ sung: nếu ai đó sau này sửa Dockerfile thành `COPY . /app`, marker giả vẫn được loại trừ khỏi **build context an toàn** theo rules thông dụng.

**Cảnh báo:** không dựa vào `.dockerignore` như cơ chế duy nhất. Một token có thể xuất hiện trong `public.txt`, source code hoặc file không khớp patterns.

## 20. Lab bước 2: build hai image và quan sát final filesystem

Từ thư mục `secret-scan-lab`:

```bash
docker build --pull -t scanlab:unsafe ./unsafe
docker build --pull -t scanlab:safe ./safe
```

`--pull` yêu cầu builder cân nhắc cập nhật base image theo tag; với quy trình phát hành thật nên pin digest và test platform. Hai image này **không chứa credential thật**.

### Cả hai image đều chạy

```bash
docker run --rm scanlab:unsafe
docker run --rm scanlab:safe
```

Output dự kiến cho từng image:

```text
public application data
```

### File marker không hiện ở final filesystem unsafe

```bash
docker run --rm --entrypoint sh scanlab:unsafe \
  -c 'test ! -f /app/lab-token.txt && echo "not visible in merged filesystem"'
```

Output:

```text
not visible in merged filesystem
```

Điều này **không chứng minh image không rò secret**. Ta mới chỉ nhìn filesystem sau khi Docker áp dụng cả layer `COPY` và layer `RUN rm`.

### Xem lịch sử image

```bash
docker image history --no-trunc scanlab:unsafe
docker image history --no-trunc scanlab:safe
```

Với unsafe image, cần nhận diện những bước mang ý nghĩa:

```text
COPY . /app
RUN rm -f /app/lab-token.txt
```

Lịch sử có thể hiển thị command dưới dạng biểu diễn khác tùy BuildKit. Một dòng `COPY . /app` thường **không liệt kê mọi file được copy**, nên history không nói trực tiếp marker nằm trong layer nào.

## 21. Lab bước 3: lưu image archive để kiểm tra layer cũ

Docker cung cấp:

```bash
docker image save --output unsafe-image.tar scanlab:unsafe
docker image save --output safe-image.tar scanlab:safe
```

Đây là **Docker image archives**, không phải OCI layout cố định. Format cụ thể có thể thay đổi theo Docker version/image store, nhưng cơ chế thông dụng của `docker save` có `manifest.json` tham chiếu tới layer tar entries.

Có thể xem tên entries:

```bash
tar -tf unsafe-image.tar
tar -tf safe-image.tar
```

**Không mở image production chứa secret bằng công cụ sẽ tự in toàn bộ file vào terminal/CI logs.** Trong lab chỉ có marker giả.

### Vì sao cần xem từng layer?

Final container filesystem là kết quả **hợp nhất** layer. Một artifact archive lại chứa các **thành phần layer**; bước xóa ở layer sau không làm bytes cũ biến mất khỏi layer trước.

Có thể dùng một scanner hỗ trợ layer-aware analysis hoặc script lab phía sau. Một kết quả “không có secret” từ scanner chỉ xem merged filesystem không đủ để loại trừ rò rỉ lịch sử.

## 22. Lab bước 4: script Python nhỏ để tìm marker trong các layer

File `scan_layers.py` sau đây chỉ dùng **Python standard library**, không cài package. Nó đọc manifest của một archive do `docker save` tạo, lặp qua từng layer và tìm **marker giả** trong `app/lab-token.txt`.

```python
import json
import sys
import tarfile

MARKER = b"TRAINING_ONLY_NOT_A_REAL_SECRET"
TARGET = "app/lab-token.txt"


def has_training_marker(image_archive):
    hits = []

    with tarfile.open(image_archive, mode="r:*") as outer:
        manifest_stream = outer.extractfile("manifest.json")
        if manifest_stream is None:
            raise ValueError("Docker archive has no manifest.json")

        manifest = json.load(manifest_stream)

        for image in manifest:
            for layer_name in image["Layers"]:
                layer_stream = outer.extractfile(layer_name)
                if layer_stream is None:
                    raise ValueError(f"Missing layer entry: {layer_name}")

                with layer_stream:
                    with tarfile.open(
                        fileobj=layer_stream,
                        mode="r|*",
                    ) as layer:
                        for member in layer:
                            member_path = member.name.lstrip("./")
                            if not member.isfile() or member_path != TARGET:
                                continue

                            data_stream = layer.extractfile(member)
                            if data_stream is None:
                                continue

                            with data_stream:
                                if MARKER in data_stream.read():
                                    hits.append(layer_name)

    return hits


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(
            "Usage: python3 scan_layers.py IMAGE.tar present|absent"
        )

    archive = sys.argv[1]
    expectation = sys.argv[2]

    if expectation not in {"present", "absent"}:
        raise SystemExit("Expectation must be present or absent")

    hits = has_training_marker(archive)
    found = bool(hits)

    print(f"archive={archive}")
    print(f"matching_layer_count={len(hits)}")
    print(f"marker_present={found}")

    expected = expectation == "present"
    if found != expected:
        raise SystemExit("FAIL: marker presence differs from expectation")

    print("PASS: expected layer result")
```

### Các quyết định an toàn của script

- **Không in nội dung marker hoặc file**; chỉ in số layers khớp.
- Chỉ kiểm một **tên file cụ thể** và một **marker giả**, không phải scanner tổng quát.
- Không extract các layer files ra filesystem host bằng tên path từ archive, giảm rủi ro path traversal khi kiểm thử.
- Dùng streaming mode cho từng layer để tránh cần lưu toàn bộ layer tar vào RAM.
- Thất bại nếu `manifest.json` hoặc layer entry cần thiết không tồn tại, thay vì ngộ nhận “không phát hiện” nghĩa là sạch.

**Giới hạn:** script giả định kiểu manifest của Docker archive có `Layers`; nếu Docker/exporter trả format khác, phải điều chỉnh parser hoặc dùng một công cụ hỗ trợ artifact format ấy. Nó không tìm credentials thật, Git history, image config, build logs hoặc remote cache. Không dùng script này để đưa ra security attestation cho production.

## 23. Lab bước 5: chứng minh rò rỉ và bản an toàn hơn

Chạy:

```bash
python3 scan_layers.py unsafe-image.tar present
python3 scan_layers.py safe-image.tar absent
```

Với Docker archive format đúng như mô tả và các bước build thành công, kết quả kỳ vọng:

```text
archive=unsafe-image.tar
matching_layer_count=1
marker_present=True
PASS: expected layer result
```

và:

```text
archive=safe-image.tar
matching_layer_count=0
marker_present=False
PASS: expected layer result
```

Số layer khớp có thể khác nếu artifact được export khác hoặc cấu hình build thay đổi; điều quan trọng là **unsafe có marker trong layer, safe không có marker**.

### Bài học thu được

| Phép kiểm | Unsafe | Safe |
| --- | --- | --- |
| `docker run` đọc public file | Thành công | Thành công |
| Final filesystem còn `lab-token.txt`? | Không | Không |
| Image history có dấu hiệu copy nguồn rộng? | Có `COPY .` | Chỉ copy public file |
| Layer archive còn marker giả? | **Có**, ở layer trước thao tác xóa | **Không**, theo test |
| Có credential thật trong lab? | Không | Không |
| Có đủ bằng chứng để chứng nhận image production sạch? | Không | Không; cần pipeline scan/attestation riêng |

Không đưa image unsafe lên registry; một image chứa **marker giả** không có tác động như token thật, nhưng bài tập nên giữ hoàn toàn trong môi trường thử nghiệm.

## 24. Lab bước 6: minh họa secret mount đúng cách

Tạo thêm một thư mục lab nhỏ `secret-mount-lab/` với file `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=demo_token,required=true \
    sh -c 'test -s /run/secrets/demo_token && echo "secret supplied without copying it"'

CMD ["sh", "-c", "echo training app"]
```

Đặt một biến chứa **marker giả** trong shell POSIX:

```bash
export DEMO_TOKEN=TRAINING_ONLY_NOT_A_REAL_SECRET
```

Từ thư mục `secret-mount-lab`:

```bash
docker build \
  --secret id=demo_token,env=DEMO_TOKEN \
  -t scanlab:buildkit-secret .

unset DEMO_TOKEN
```

Kiểm tra:

```bash
docker run --rm scanlab:buildkit-secret
docker image history --no-trunc scanlab:buildkit-secret
```

Trong Dockerfile không có lệnh nào ghi secret ra filesystem hoặc logs. Vì vậy marker **không nên xuất hiện trong resulting image layer theo cơ chế BuildKit secret mounts**. Tuy nhiên với một pipeline thật, phải quét image/config/history và kiểm tra build scripts thực tế — đặc biệt nếu lệnh dùng token để tải dependency.

### Vì sao đây không phải là một bài kiểm thử chứng minh mọi secret được bảo vệ?

- Bước `RUN` của lab chỉ kiểm tra sự tồn tại của file, không dùng registry thật.
- Một script có lỗi vẫn có thể copy hoặc log giá trị.
- Runtime image/cache khác có thể có secret từ bước build khác.
- Shell history/CI output có thể làm lộ secret nếu operator dùng cách cấp biến sai.
- BuildKit secret mount không bảo vệ token đã lộ trong Git hoặc registry trước đó.

Với credentials thật, cấp qua **secret manager của CI** và chỉ cho builder/job có nhu cầu sử dụng.

## 25. Quy trình quét thực tế trong CI/CD

Một pipeline có thể chia thành **năm cổng**:

```mermaid
flowchart TD
    A["Source code được review"] --> B["Gate 1: scan Git + working tree"]
    B --> C{"Có finding nghiêm trọng?"}
    C -->|Có| STOP1["Chặn build / triage / rotate nếu thật"]
    C -->|Không| D["Gate 2: policy Dockerfile + .dockerignore"]
    D --> E["Build bằng BuildKit và inputs có kiểm soát"]
    E --> F["Gate 3: image FS + metadata/history + layer audit"]
    F --> G{"Artifact đạt policy?"}
    G -->|Không| STOP2["Không push / điều tra cache, logs"]
    G -->|Có| H["Gate 4: SBOM/provenance, scan dependency"]
    H --> I["Gate 5: approve, record digest rồi push/promote"]
```

### Gate 1: trước khi cấp credentials cho builder

```bash
gitleaks git --redact .
trivy fs --scanners secret --exit-code 1 .
```

Đây là **các ví dụ phụ thuộc phiên bản công cụ**. Pipeline nên pin versions, xác minh help/options và dùng report redaction. Nếu một công cụ thất bại vì lỗi cài đặt/network, không diễn giải nó thành “không có finding”.

### Gate 2: cấu hình build

Kiểm tra:

- Build context có giới hạn.
- `.dockerignore` đúng vị trí và được review.
- `COPY`/`ADD` chỉ nhận file cần thiết.
- Không có `ARG`/`ENV` dùng cho password/token.
- Bí mật phục vụ build được cấp qua BuildKit secrets/SSH mounts.
- Không có debug `set -x`, `env`, `printenv` hoặc script in request headers chứa secret.
- Builder chỉ có quyền pull/push tới registry cần thiết.
- Git clone và package dependency theo lockfile/nguồn được phê duyệt.

### Gate 3: artifact sau build

```bash
docker image history --no-trunc example/app:ci
trivy image --scanners secret --exit-code 1 example/app:ci
```

History inspection có thể để lộ chuỗi nhạy cảm; pipeline cần **redaction và quyền đọc logs**. Đối với release quan trọng hoặc nghi ngờ secret từng bị copy rồi xóa, thêm **layer-aware scan** đúng artifact format và không để raw credentials xuất hiện trong output.

Đừng chỉ quét image tag local nếu release thực push lên registry digest khác; cần xác minh **đúng artifact được xuất và triển khai**.

### Gate 4: bảo mật chuỗi cung ứng rộng hơn

Secret scanning bổ sung, nhưng **không thay**:

- Dependency/vulnerability scanning.
- SBOM cho phần mềm và OS packages.
- Provenance/attestation khi pipeline hỗ trợ.
- Ký/xác minh artifact và registry authorization.
- Reproducibility/traceability của image build.
- Kiểm thử runtime và policy admission.

### Gate 5: phát hành có thể truy vết

Ghi lại:

```text
Source commit
Dockerfile/build context identifier
Builder/BuildKit version
Base image digest và target platform
Secret scan results (đã redacted)
Artifact image digest
Cache exporter/ref và access scope
Release approval / owner
```

Khi phát hiện rò rỉ, danh sách này giúp xác định **artifact nào cần chặn, quyền nào cần thu hồi và người nào phải thông báo**.

## 26. Phân biệt scan source, scan final image và scan layer history

Một số nhóm chỉ chạy:

```bash
trivy image --scanners secret example/app:latest
```

rồi cho rằng mọi build materials đã được kiểm tra. Điều đó có thể bỏ sót những nguồn sau:

| Rủi ro | Vì sao image scan đơn lẻ có thể không đủ? |
| --- | --- |
| Token đã commit rồi xóa khỏi working tree | Git history vẫn còn |
| Secret có mặt trong context nhưng không COPY | Không nhất thiết hiện trong final image |
| Secret được COPY rồi RUN rm | Layer cũ có thể còn nội dung |
| Secret chỉ nằm trong builder stage | Final stage sạch, cache có thể vẫn chứa |
| Build arg được đưa vào metadata/provenance | Không nhất thiết xuất hiện trong filesystem |
| Secret được in trong CI logs | Không nằm trong image |
| Secret trong registry cache exporter | Không phải final image tag |
| Image được push là digest khác local image scan | Đã kiểm tra sai artifact |
| Secret nằm trong compressed archive trong image | Scanner có thể không unpack đủ định dạng |
| Secret được mã hóa/obfuscate trong file | Detector không nhận diện được |

Vì vậy tiêu chí đúng là **phạm vi quét phù hợp với đường đi dữ liệu**, không chỉ số lượng công cụ.

## 27. Khi có finding: phân loại trước, nhưng không trì hoãn bảo vệ credential thật

Một finding có thể là:

1. Marker/test fixture giả.
2. Chuỗi định danh công khai trông giống secret.
3. Credential cũ đã bị thu hồi.
4. Credential còn hiệu lực.
5. Private key/DB dump hoặc dữ liệu nhạy cảm không có khái niệm “revoke” đơn giản.

### Ma trận xử lý

| Phát hiện | Hành động ưu tiên |
| --- | --- |
| Marker giả trong lab | Xác nhận fixture, giữ rule/allowlist hẹp nếu cần |
| False positive có bằng chứng | Ghi quyết định triage, không tắt rule toàn repository |
| Credential active trong source | **Revoke/rotate ngay theo incident process**, điều tra mọi nơi đã publish |
| Credential active trong image layer | Ngăn push/deploy, thu hồi credential, inventory registry/cache/artifacts |
| Secret trong logs | Hạn chế truy cập log, rotate, điều tra retention/backups |
| Private key đã publish | Thu hồi/thay key và chứng chỉ liên quan khi có thể, kiểm tra chữ ký |
| Data dump/PII | Phân loại mức độ, khoanh vùng, xử lý theo quy định và quy trình privacy |
| Secret ở intermediate cache | Chặn export/cache reuse, điều tra remote cache và quyền truy cập |

**Xóa file khỏi commit hiện tại không vô hiệu hóa credential đã lộ.** Nếu một token còn hoạt động, ưu tiên thu hồi nó, đồng thời phối hợp xử lý repository/history/artifact.

### Không in giá trị raw secret để “chứng minh”

Khi báo lỗi:

```text
Finding: generic-token detector
File: app/config.txt
Commit: <commit-id>
Artifact: image digest <digest>
Location: layer/file path
Status: triage pending
```

Không nên kèm:

```text
TOKEN=<actual full credential>
```

Điều này chỉ nhân bản rò rỉ sang issue, chat, CI log hoặc hệ thống ticket.

## 28. Nếu secret đã nằm trong image: vì sao “rebuild” một mình không đủ?

Một quy trình xử lý đúng thường có các bước:

1. **Đóng băng phát hành:** ngăn image/tag/cache liên quan được promote hoặc deploy thêm.
2. **Phân loại mức độ:** secret gì, còn active không, người nào có thể đọc.
3. **Revoke/rotate:** đổi credential hoặc key theo quy trình owner.
4. **Xác định phạm vi:** commits, CI runs, builder caches, image archives, registries, replicas, backups và downstream pulls.
5. **Sửa nguyên nhân:** Dockerfile, context, `.dockerignore`, BuildKit secret mounts, scripts và log redaction.
6. **Rebuild artifact sạch** từ nguồn đã được kiểm soát; không reuse caches nghi ngờ khi cần bảo đảm.
7. **Scan lại** source, Git history/diffs, final artifact và layer/history; review cache/export scopes.
8. **Publish artifact mới** dưới digest mới, cập nhật deployment/rollout.
9. **Thu hồi hoặc hạn chế truy cập artifact cũ** theo policy registry/retention, nhưng không giả định bản đã pull trên máy khác biến mất.
10. **Ghi audit trail** và cập nhật pipeline gates để ngăn lặp lại.

### `docker image rm` không “xóa Internet”

Lệnh:

```bash
docker image rm IMAGE_REFERENCE
```

chỉ thao tác với image store của Docker Engine được chọn. Nó **không tự xóa** mọi layer copy trong registry, cache exporter, CI artifact, máy developer hay backup.

Tương tự:

```bash
docker builder prune
```

không phải giải pháp mặc định hoặc đủ để xử lý sự cố. Nó có thể ảnh hưởng cache của nhiều dự án trên host chia sẻ và không tự xóa remote cache. Chỉ dùng cleanup có mục tiêu, sau khi xác định đối tượng và có phê duyệt.

**Một token đã bị xem là lộ phải được xử lý như token đã lộ**, kể cả khi đã làm sạch image mới.

## 29. Sai lầm phổ biến khi cố “sửa nhanh” Dockerfile

| Sai lầm | Vì sao chưa đủ | Hướng đúng |
| --- | --- | --- |
| `COPY . .` rồi `RUN rm .env` | Layer trước vẫn có dữ liệu | Exclude trước build, explicit `COPY` |
| Thêm `.dockerignore` sau khi image đã push | Không xóa artifact cũ | Rotate, rebuild, thay registry artifact, audit cache |
| Đổi `ENV TOKEN=...` thành `ARG TOKEN` | Build arg không phải secret mechanism | BuildKit secrets |
| Dùng multi-stage và cho secret vào builder layer | Intermediate cache vẫn có thể lộ | Secret mount trong từng bước cần |
| In `docker history --no-trunc` công khai | Có thể lan truyền raw metadata nhạy cảm | Xem offline/redacted và hạn chế logs |
| Chỉ quét final image filesystem | Có thể bỏ sót deleted layer/cache | Scan đa phạm vi, layer-aware |
| Chỉ quét repository hiện tại | Có thể bỏ sót Git history/CI logs | Git-aware scan và inventory pipeline |
| Dùng allowlist rộng cho mọi token | Che findings thật | Suppress cụ thể, có lý do/expiry |
| Sửa source nhưng không rotate credential | Token cũ vẫn có thể hoạt động | Revoke/rotate là ưu tiên |
| Xóa local image rồi cho rằng đã giải quyết | Registry/remote cache vẫn tồn tại | Inventory tất cả bản sao |
| Tắt build logs để “che” secret | Dữ liệu vẫn có thể ở layers/cache | Không đưa secret vào artifact, redaction bổ sung |
| Tin `.dockerignore` là sandbox hoàn chỉnh | Có thể còn secret ở context khác hoặc CLI args | Thiết kế supply-chain controls end-to-end |
| Đưa secret vào image khi build để runtime dùng | Artifact trở thành kho chứa credential | Runtime secret manager/short-lived credentials |
| Dùng `RUN rm -rf` trên host/registry để dọn | Không đúng đối tượng, nguy cơ xóa dữ liệu | Incident/cleanup plan có phê duyệt |

## 30. Các tình huống vận hành và chẩn đoán

### Tình huống A: scan source báo `.npmrc` chứa token

- Xác minh token có còn active không mà **không in ra log**.
- Revoke/rotate nếu thực.
- Kiểm tra Git history và nơi `.npmrc` đã được copy.
- Đưa file này ra ngoài build context hoặc loại trừ, dùng BuildKit secret mount/package manager auth tạm khi cần.
- Chạy lại scan source và image artifact, theo dõi cache.

### Tình huống B: scan image merged FS sạch nhưng layer audit báo marker

- Xác nhận Dockerfile có `COPY`/`ADD` trước bước xóa.
- Không coi file đã xóa ở runtime là đã được loại khỏi blob trước.
- Sửa context và Dockerfile; build image mới.
- Nếu marker là credential thật, revoke/rotate và kiểm tra registry/cache cũ.

### Tình huống C: history không thấy token nhưng secret scanner báo

- Token có thể nằm trong **file layer**, không nằm ở text command.
- Tìm source path và bước copy tương ứng.
- Kiểm tra image ID/digest để tránh phân tích sai artifact.
- Hạn chế output chứa token khi điều tra.

### Tình huống D: Dockerfile dùng BuildKit secret nhưng scanner vẫn báo

- Kiểm tra script có `cp`/`echo`/debug log secret không.
- Kiểm tra tool package manager có lưu file `.npmrc`/auth config vào layer không.
- Kiểm tra build output, test reports và cache.
- Kiểm tra có path đưa secret qua `ARG` hoặc `ENV` song song không.
- Với token thật, rotate theo incident process.

### Tình huống E: scan local pass nhưng production image khác

- Tag mutable hoặc pipeline đã build/push image khác.
- Kiểm tra registry manifest digest, platform và CI artifact record.
- Quét **artifact theo digest sẽ được deploy**, không chỉ local tag.
- Nếu multi-platform, kiểm tra từng platform artifact và index/provenance.

## 31. Mô hình “nguồn sạch → artifact sạch → registry được kiểm soát”

Quét dữ liệu nhạy cảm phải là một phần của chương trình supply-chain assurance liên tục.

```mermaid
flowchart LR
    SRC["Source/Git"] --> C1["Secret scan + review"]
    C1 --> CTX["Minimal build context"]
    CTX --> BLD["Pinned BuildKit builder"]
    SECR["CI secret manager"] -->|"Ephemeral secret mounts"| BLD
    BLD --> ART["Image + layers + config"]
    ART --> C2["Secret/layer scan + SBOM + tests"]
    C2 --> REG["Private registry + digest"]
    REG --> DP["Deploy + verify runtime digest"]
```

**Những ranh giới cần tách:**

- Build credentials chỉ dành cho **builder**; runtime không cần nhận lại chúng.
- Runtime credentials chỉ dành cho **service**; không cần được đóng gói vào image.
- Người dùng image không cần quyền đọc **builder logs/caches**.
- Registry push credentials chỉ dành cho release job; deploy thường chỉ cần pull.
- Cache exporter phải có ownership/ACL riêng, không coi là vùng “nội bộ vô hạn”.
- Artifact digest là đối tượng cần scan/approve; tag chỉ là tên có thể thay đổi.

### Tính tái lập và truy vết

Khi cần điều tra rò rỉ, phải trả lời được:

```text
Artifact digest nào?
Source commit/context nào?
Dockerfile và .dockerignore phiên bản nào?
Builder/cache exporter nào?
Credential scope nào được cấp?
Layer hoặc metadata nào chứa dấu vết?
Artifact/log/cache đã tới những môi trường nào?
```

Không có record này, kể cả khi đã rotate token, việc đánh giá phạm vi sự cố có thể rất khó.

## 32. Checklist trước khi phê duyệt image

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Build context đã được giới hạn? | `docker build CONTEXT` và Compose `build.context` |
| `.dockerignore` đúng vị trí? | Rules áp dụng cho context thực |
| Có scan working tree? | Report secret scanner đã redacted |
| Có scan Git history/diff? | Git-aware scan của phạm vi phù hợp |
| Có kiểm tra file nhạy cảm theo tên và nội dung? | Policy patterns + detector findings |
| Có dùng `COPY`/`ADD` hẹp? | Dockerfile review, không copy toàn source nếu không cần |
| Có `ARG`/`ENV` mang secret? | Dockerfile policy phải chặn |
| Có shell commands in secrets? | Build scripts/log redaction review |
| Build secrets được cấp đúng cơ chế? | BuildKit `--mount=type=secret`/SSH mount |
| Script dùng secret có lưu config không? | Test output/layer review |
| Intermediate stages có được kiểm soát? | Cache inventory và exporter ACL |
| Có remote cache nhạy cảm? | Cache ref/access/retention policy |
| Final image filesystem đã scan? | Report theo artifact digest |
| History/config đã kiểm tra? | Docker inspect/history review có quyền hạn |
| Có layer-aware scan khi cần? | Archive/diff review hoặc scanner đủ coverage |
| Có scan đúng platform artifacts? | AMD64/ARM64 artifact records |
| Có quét log và CI artifacts? | Retention và redaction controls |
| Image base/dependencies được kiểm tra? | Digest, CVE scan, SBOM |
| Có kiểm chứng provenance/ký? | Attestation/signature policy |
| Artifact đã được test? | Integration, functional, runtime security tests |
| Registry có quyền tối thiểu? | Push/pull ACL, access logs |
| Build credentials có vòng đời ngắn? | CI secret manager, rotation policy |
| Findings được xử lý có bằng chứng? | Triage, expiry, owner, không allowlist rộng |
| Có cơ chế chặn push khi scan fail? | CI gate với exit code/approval |
| Có kế hoạch incident response? | Rotate, quarantine, inventory caches/registries |
| Đã lưu digest và source commit? | Release record có thể truy vết |

**Tiêu chí đạt:** không có secret thật trong những phạm vi artifact được kiểm tra, build context được giảm thiểu, credentials build được cấp tạm qua cơ chế thích hợp, CI không phát tán dữ liệu nhạy cảm và có bằng chứng gắn với **đúng image digest** đã phát hành. Kết quả quét cần được hiểu theo **giới hạn công cụ và phạm vi coverage**, không biến thành cam kết “không thể có rò rỉ”.

## 33. Câu hỏi tự kiểm tra

1. Build context là gì, và vì sao vị trí Dockerfile không nhất thiết là gốc context?
2. File có mặt trong context khác gì file đã được `COPY` vào image?
3. Vì sao một file không còn trong final container vẫn có thể tồn tại trong image layers?
4. Whiteout/deletion layer giải thích thế nào cho `COPY` rồi `RUN rm`?
5. `docker history --no-trunc` cho thấy những gì và không cho thấy điều gì?
6. Vì sao secret có thể xuất hiện trong image config dù không có một file secret?
7. `.dockerignore` nằm ở đâu đối với local build context?
8. Vì sao ignore rule theo tên file không thay secret-content scanning?
9. Một secret bị xóa khỏi working tree có thể còn trong Git history không?
10. Vì sao không dùng `ARG`/`ENV` để đưa registry password vào Dockerfile?
11. Multi-stage build có tự xóa secret khỏi builder cache không?
12. BuildKit `RUN --mount=type=secret` khác `COPY secret.txt` thế nào?
13. Vì sao một script có thể làm rò secret dù đã dùng secret mount đúng cú pháp?
14. Trường hợp nào nên dùng BuildKit SSH mount?
15. Tại sao không copy private SSH key vào image để clone private repository?
16. Remote cache exporter có thể làm tăng phạm vi người đọc dữ liệu như thế nào?
17. Vì sao `mode=max` trong cache export cần được cân nhắc khi build có dữ liệu nhạy cảm?
18. Image scanner chỉ xem merged filesystem có thể bỏ sót điều gì?
19. Vì sao cần layer-aware audit khi nghi ngờ `COPY` rồi `RUN rm`?
20. Trong lab, tại sao `scanlab:unsafe` có marker trong layer dù `docker run` không thấy file?
21. Trong lab, những khác biệt nào khiến `scanlab:safe` không copy marker?
22. Script `scan_layers.py` chứng minh điều gì và không chứng minh điều gì?
23. Vì sao scanner/report không nên in raw secret values?
24. Một kết quả false positive nên được xử lý thế nào để không che finding thật?
25. Một kết quả scan pass có đủ chứng minh mọi cache, logs và registry artifact an toàn không?
26. Nếu token thật xuất hiện trong image layer, việc đầu tiên cần ưu tiên là gì?
27. Vì sao chỉ xóa file hoặc image local không đủ để xử lý secret đã publish?
28. Những bản sao nào cần được kiểm tra khi secret đã xuất hiện trong remote cache?
29. Vì sao artifact digest quan trọng hơn tag khi liên kết scan với deployment?
30. Nếu registry chứa multi-platform image index, cần kiểm tra phạm vi platform nào?
31. Vì sao build credential không nên xuất hiện trong runtime image hoặc container environment?
32. CI nên đặt secret scanning ở những cổng nào trước và sau build?
33. Vì sao cần xem cả Dockerfile, `.dockerignore` và build scripts để review?
34. Lệnh `docker image inspect` có thể làm lộ thông tin nhạy cảm khi in ra log như thế nào?
35. Tại sao một Docker image chạy non-root/rootfs readonly vẫn có thể bị rò secret ở build time?
36. Một package manager có thể làm rò auth token vào layer theo những cơ chế nào?
37. Vì sao không dùng `docker builder prune` diện rộng như phản ứng mặc định khi có leak?
38. Cần lưu thông tin gì để xác định chính xác những release bị ảnh hưởng?
39. Trong pipeline, lỗi scanner không chạy được nên được coi là pass hay cần được xử lý riêng?
40. Những thành phần nào ngoài secret scanning cần có trong chương trình supply-chain security?

**Ghi nhớ:** **Dữ liệu nhạy cảm phải được chặn trước khi đi vào build context hoặc image layer**, không phải copy vào rồi xóa. `.dockerignore` và `COPY` hẹp giúp thu nhỏ bề mặt; **secret scanning cần chạy trên working tree, Git history, Dockerfile/scripts, final image, history/metadata, layer archives khi cần, cache và CI outputs theo mức rủi ro**. `ARG`/`ENV` không phải kênh vận chuyển secret; dùng **BuildKit secret/SSH mounts** với script không log/copy giá trị. Nếu đã lộ secret thật, **revoke/rotate và xử lý artifact/cache/registry cũ** trước khi coi một bản build sạch là kết thúc sự cố. Mọi báo cáo bảo mật phải gắn với **đúng image digest và phạm vi đã quét**, không khẳng định tuyệt đối dựa trên một kết quả `PASS`.
