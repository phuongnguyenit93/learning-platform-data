# Chuyển cùng image qua các môi trường thay vì dựng lại tùy ý

## Mục tiêu và bối cảnh

Trong chương **Triển khai và phục hồi** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta đã học cách Docker Engine chạy container, tạo image bằng Dockerfile/BuildKit, phân phối qua registry, cấu hình dịch vụ bằng Docker Compose, quản trị mạng/volume và bảo vệ chuỗi cung ứng. Câu hỏi ở giai đoạn release là: **Làm sao chắc chắn phiên bản vừa kiểm thử ở staging chính là phiên bản được đưa lên production?**

Một cách làm thiếu kiểm soát thường gặp là build lại image ở mỗi môi trường:

```text
Developer → docker build → dev image
          → docker build → staging image
          → docker build → production image
```

Ngay cả khi ba lần dùng **cùng một Git commit** và tag `v1.4.2`, kết quả build **không được bảo đảm** có cùng bytes, dependencies, base image, build context, kiến trúc CPU, timestamps, build arguments hay build tooling. Như vậy việc kiểm thử staging có thể không xác nhận được chính xác artifact được deploy production.

Phương án trọng tâm của bài là **build once, promote the same immutable image**:

```text
Source commit + đã khóa dependencies
            ↓
Build một lần theo quy trình CI đáng tin
            ↓
Image / manifest digest cố định trong registry
            ↓
Kiểm thử + security gates + release approval
            ↓
DEV → STAGING → PRODUCTION
        ↑          ↑
      CÙNG IMAGE DIGEST đã xác nhận

Khác nhau theo môi trường:
  configuration, secrets, network, volumes, resources, endpoints, policies
```

**Điểm cần phân biệt:** Tính bất biến của image **không đồng nghĩa** mọi instance container có cùng trạng thái runtime. Một image được dùng ở ba môi trường vẫn có thể đọc ba bộ cấu hình, kết nối ba database, mount ba volumes và có chính sách bảo mật khác nhau. Mục tiêu là **không lén thay đổi chương trình/dependencies bằng cách build lại** trong bước promote.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **source revision, image tag, image ID/config digest, registry manifest digest, multi-platform image index digest và running container**.
2. Chỉ ra vì sao `image: myapp:latest`, `docker build` lại trong production và retag vô kiểm chứng gây **release drift**.
3. Thiết kế pipeline **build một lần → push registry → test theo digest → promote bằng đúng digest → rollback có kiểm soát**.
4. Tách Docker image khỏi **environment-specific config, secrets, network, persistent volumes và data migrations**.
5. Dùng `docker buildx build`, `docker buildx imagetools inspect`, `docker pull repo@sha256:...`, `docker image inspect` và `docker compose config` để thu thập bằng chứng.
6. Hiểu giới hạn digest khi image được **copy qua registry/repository khác**, khi manifest bị chuyển đổi, và khi multi-arch index có nhiều platform-specific manifests.
7. Tích hợp SBOM, vulnerability scanning, provenance/signature verification, image promotion approvals và least-privilege registry permissions.
8. Triển khai bằng Docker Compose hoặc Docker Swarm với image reference được pin; tránh vô tình build lại khi `up`/deploy.
9. Biết rollback image **không tự rollback** database schema, volumes, secrets hay user-generated content.
10. Thực hành dùng **cùng image ID** trong hai môi trường local, xây release record và kiểm tra việc promote qua registry trên môi trường thử nghiệm.

> **Nguyên tắc then chốt:** Một lần build tạo **release candidate artifact**. Các môi trường chỉ **kéo/chạy/cấp cấu hình** cho artifact đó. Nếu phải build lại vì production cần source khác, hãy coi đó là **artifact mới**, tạo release identity mới và kiểm thử/gate lại.

## 1. Vì sao “cùng source code” chưa chắc “cùng image”?

### 1.1. Build là một phép biến đổi có nhiều đầu vào

Một Docker image có thể phụ thuộc:

| Đầu vào | Ví dụ | Rủi ro nếu không khóa |
| --- | --- | --- |
| Git revision và build context | Commit `abc123`, thư mục source và `.dockerignore` | Working tree chưa commit, file khác hoặc context sai |
| Base image | `FROM node:22-alpine` | Tag base image có thể được cập nhật |
| Package repositories | `apt-get update`, `apk add`, OS packages | Phiên bản package trong repository thay đổi |
| Language dependencies | `npm install`, `pip install`, Maven/Gradle | Semver ranges, lockfile thiếu hoặc metadata ngoài |
| Build tools/BuildKit | Buildx version, builder driver, Dockerfile frontend | Default behavior, output/platform metadata khác |
| Build arguments | `ARG APP_ENV`, `ARG VERSION`, `ARG FEATURE` | Bật/tắt code paths theo môi trường |
| Platform | `linux/amd64`, `linux/arm64` | Nội dung binary, base image và manifest khác |
| External downloads | `curl https://.../latest.tar.gz` | Download không kiểm hash hoặc artifact thay đổi |
| Build timestamps/metadata | Timestamps, build labels, generated assets | Digest khác ngay cả khi logic tương đương |
| Secrets và network | Private package credentials, API queries | Dữ liệu bí mật bị leak hoặc build phụ thuộc server trạng thái |

Do đó:

```text
same Git commit
    ≠ same Dockerfile/build context
    ≠ same resolved dependencies
    ≠ same artifact bytes
    ≠ same image digest
```

Khóa inputs và hướng tới reproducible builds là thực hành rất tốt, nhưng **không thay thế** nguyên tắc promote một artifact đã tạo và xác minh. Ngay cả khi hai lần build cho cùng digest, việc **không cần build lại** vẫn giảm rủi ro và công sức kiểm chứng.

### 1.2. Anti-pattern: build ở staging và production với cùng tag

```bash
# Minh họa anti-pattern, KHÔNG khuyến khích áp dụng.
docker build -t registry.example.com/shop/api:1.4.2 .
docker push registry.example.com/shop/api:1.4.2
```

Nếu staging và production **mỗi nơi tự chạy** các lệnh này, cùng tag `1.4.2` có thể trỏ đến image khác nhau theo thời gian; lệnh push sau còn có thể **ghi đè tag** tùy registry policy. Sự cố production sẽ khó truy lại chính xác “bản nào đã được test”.

### 1.3. Những loại drift cần quản lý độc lập

| Loại drift | Ví dụ | Giải pháp kiểm soát |
| --- | --- | --- |
| **Image drift** | Staging dùng digest A, production dùng digest B | Pin và đối chiếu digest |
| **Configuration drift** | Cùng image nhưng env var `FEATURE_X` khác | GitOps/config review, phân biệt intentional và accidental |
| **Secret drift** | Production dùng token hết hạn | Secret manager, rotation, audit |
| **Data/schema drift** | Staging DB đã migrate, production DB chưa | DB migration gating và compatibility tests |
| **Runtime drift** | CPU architecture, Docker Engine, security policy khác | Platform/runtime compatibility matrix |
| **Infrastructure drift** | Volume source, network firewall, permissions khác | IaC, observability, preflight |

Promote cùng image digest **giải quyết image artifact drift**, không tự làm mọi môi trường giống hệt nhau.

## 2. Định danh image: tag, digest, manifest và platform

Một Docker image thường được biểu diễn bằng `registry/repository:tag` hoặc `registry/repository@sha256:<digest>`. Hai cách **không tương đương**.

### 2.1. Tag là tên tham chiếu có thể thay đổi

```text
registry.example.com/shop/api:1.4.2
registry.example.com/shop/api:stable
registry.example.com/shop/api:latest
```

Tag cho phép con người dễ hiểu release, nhưng **có thể được thay đổi/ghi đè** nếu registry policy cho phép. `latest` chỉ là một tên tag thông thường, **không phải** cơ chế tự tìm “phiên bản an toàn nhất hoặc mới nhất theo semver”.

Ngay cả tag có vẻ bất biến như `v1.4.2` vẫn phụ thuộc registry policy. Cần phân quyền, tag immutability nếu được hỗ trợ, audit và verify digest.

### 2.2. Registry digest định danh nội dung manifest/index

Ví dụ giá trị giả:

```text
registry.example.com/shop/api@sha256:<64-hex-character-digest>
```

`sha256:` ở đây là digest của **OCI/Docker distribution manifest hoặc index được tham chiếu**, không đơn thuần là tên Git commit. Docker pull theo digest yêu cầu registry trả đối tượng có đúng hash tương ứng; tag bị thay đổi không làm reference theo digest âm thầm trỏ đến manifest khác.

Không nhập nguyên placeholder `<64-hex-character-digest>` khi chạy lệnh. Một digest thực thường có 64 ký tự hexadecimal sau `sha256:`.

### 2.3. Phân biệt image ID với registry digest

```bash
docker image inspect IMAGE_REF \
  --format 'ImageID={{.Id}}'

docker image inspect IMAGE_REF \
  --format 'RepoDigests={{json .RepoDigests}}'
```

- `ImageID` thường là digest của **image configuration object** đã được Docker Engine lưu local.
- `RepoDigests` là các repository@digest references mà daemon biết; có thể chứa nhiều refs, không nên lấy phần tử đầu và mặc định nó là đúng registry cần promote.
- `manifest digest` là reference dùng qua registry; có thể khác `ImageID`.
- `container ID` và `container image ID` cũng là hai định danh khác nhau. Container được recreate sẽ có ID mới ngay cả khi dùng cùng image.

**Không dùng** một chuỗi image ID trong local daemon để thay thế tùy tiện cho registry manifest digest khi lập release manifest. Hãy lưu đúng **registry/repository + digest đã được registry xác minh**.

### 2.4. Multi-platform image: một index, nhiều manifests

Một image cung cấp cả `linux/amd64` và `linux/arm64` có thể có **OCI image index hoặc Docker manifest list**:

```mermaid
flowchart TD
  R["registry.example.com/shop/api@sha256:INDEX_DIGEST"] --> I["Multi-platform image index"]
  I --> A["linux/amd64 manifest digest"]
  I --> B["linux/arm64 manifest digest"]
  A --> C["amd64 config + layers"]
  B --> D["arm64 config + layers"]
```

Pin **index digest** cho phép mỗi host chọn đúng platform-specific manifest theo image index nếu nền tảng được hỗ trợ. Vì vậy container image IDs/layers trên amd64 và arm64 có thể khác, dù cùng **top-level index digest**. Khi cần so sánh artifacts giữa hosts, ghi thêm **platform** và **manifest được chọn**.

Để quan sát:

```bash
docker buildx imagetools inspect registry.example.com/shop/api:1.4.2
docker buildx imagetools inspect registry.example.com/shop/api@sha256:REAL_DIGEST
```

`REAL_DIGEST` phải được thay bằng hash thực. Nếu một môi trường chạy `linux/arm64` nhưng image chỉ có `linux/amd64`, Docker có thể báo không có matching manifest hoặc cần emulation khi được cấu hình; **không nên rebuild ngẫu nhiên ngay trên production** để giải quyết. Cần tạo một release multi-platform **mới qua CI**, kiểm thử tương ứng và promote lại.

### 2.5. Cùng digest không có nghĩa mọi runtime behavior giống nhau

Cùng image digest nhưng khác:

- `APP_ENV`, feature flags, secrets và external service endpoints.
- CPU architecture được chọn từ multi-platform index.
- Docker Engine/runtime, kernel, filesystem/volume permissions, network policies.
- Database contents và schema, external APIs, clock/locale/timezone.
- Resource limits, memory pressure, capabilities và security profiles.

Đây là **runtime/environment differences**, cần được thử nghiệm và quản lý, nhưng không nên “sửa” bằng cách tạo ba image `app-dev`, `app-staging`, `app-prod` chứa **mã khác nhau** cho cùng một release.

## 3. Kiến trúc build once — promote by immutable reference

### 3.1. Chuỗi phát hành có một nguồn artifact đáng tin

```mermaid
flowchart TD
  C["Git commit/PR đã được review"] --> B["Trusted CI builder<br/>Dockerfile + lockfiles"]
  B --> P["Push image vào registry<br/>record manifest/index digest"]
  P --> V["Scan + SBOM + provenance/signature<br/>verify release candidate"]
  V --> DEV["Deploy DEV theo digest"]
  DEV --> T["Integration / smoke / acceptance tests"]
  T --> STG["Deploy STAGING cùng digest"]
  STG --> A["Approval / change window / policy gates"]
  A --> PROD["Deploy PRODUCTION cùng digest"]
  PROD --> OBS["Monitor / canary / rollback decision"]
```

Trong pipeline:

1. **Build** tạo artifact từ source code, Dockerfile, dependencies và toolchain đã định danh.
2. **Push** artifact một lần vào registry được quản lý.
3. **Capture digest** từ kết quả build/push và xác minh bằng registry inspection.
4. **Release record** liên kết digest với commit, platform, build job, tests, SBOM, provenance và người duyệt.
5. **Promote** chỉ thay biến/chỉ tiêu triển khai để tham chiếu **cùng digest**, không gọi lại `docker build` cho release đó.
6. **Deploy** container với cấu hình/secrets của môi trường đích.
7. **Verify** digest runtime, health, nghiệp vụ và security controls; có rollback/DR theo kế hoạch.

Nếu một security patch bắt buộc sửa image sau khi staging đã pass, đó là **release candidate mới**, cần có digest mới và kiểm thử lại ở mức phù hợp. Không “vá ngay image cũ” bằng `docker exec`, `docker commit` hoặc re-tag/push cùng release version mà không audit.

### 3.2. Mô hình environment promotion

Ví dụ:

```text
Build job #8421
Git commit:       abc123...
Image ref:        registry.example.com/shop/api@sha256:8e... (minh họa)
Architectures:    linux/amd64, linux/arm64
SBOM:             có/đã kiểm tra
Provenance:       linked to CI run
Approved release: rel-2026-11-30-01

DEV:              image ref theo digest trên + dev config
STAGING:          image ref theo digest trên + staging config
PRODUCTION:       image ref theo digest trên + prod config
```

Không dùng `8e...` làm digest thực. Trong release database cần lưu nguyên hash chuẩn, timestamp và subject repository. “Cùng image” là **cùng manifest/index digest đã xác minh** tại registry tương ứng, không chỉ cùng tên tag.

### 3.3. Release record phải đủ để tái hiện deployment, không chỉ tái tạo build

Một bản ghi phát hành tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| Release ID | Định danh riêng cho một candidate/approved release |
| Git revision | Source commit/ref được review, trạng thái dirty tree nếu có |
| Dockerfile/build context | Các đầu vào build được chỉ định |
| Image registry/repository | Nơi artifact được lưu và được phép kéo |
| **Manifest/index digest** | Artifact identity để pin khi deploy |
| Platforms | `linux/amd64`, `linux/arm64` và platform-specific manifests nếu cần |
| Builder/CI run | Pipeline ID, builder version, thời điểm, principal ký |
| SBOM/provenance/signature | Evidence liên kết đúng artifact digest |
| Vulnerability/policy result | Kết quả scan + exceptions có expiry và reviewer |
| Test result | Unit, integration, e2e, security, smoke và release gates |
| Environment config revision | Version của Compose/stack/IaC/feature-flag settings |
| Database migration version | Phiên bản schema tương thích với release |
| Deployment events | Environment, timestamp, approver, actual running digest |
| Rollback target | Digest trước đó và điều kiện rollback về dữ liệu |

Không lưu plaintext secrets hoặc personal data trong release record. Chỉ lưu **secret references và version identifiers** nếu cần chứng minh deploy, đồng thời bảo vệ nhật ký vận hành.

### 3.4. Bất biến có hai tầng

**Tầng artifact:** Digest content-addressed định danh manifest/index. Muốn cùng digest nhưng đổi bytes mà vẫn pass hash là không khả thi trong mô hình kiểm tra bình thường; registry kiểm tra digest theo distribution semantics.

**Tầng quyền sở hữu/retention:** Registry có thể **xóa** manifest/layers hoặc chặn quyền pull dù digest không đổi; một digest cũ không đảm bảo image luôn có thể tải lại. Vì vậy cần retention, replicated registry/mirror, backup/artifact retention và quyền pull cho rollback.

Image digest cũng không ngăn những thay đổi **trong running container writable layer**, volume hay external DB. Hãy kết hợp immutable image với container hardening, không sửa code thủ công trong container và kiểm chứng runtime state.

## 4. Chuẩn hóa đầu vào build trước khi phát hành

**Build once** là điểm chốt, nhưng pipeline build vẫn phải đáng tin. Một image độc hại hoặc sai dependency được “promote nguyên trạng” vẫn là một artifact xấu được vận chuyển nhất quán.

### 4.1. Khóa base image và dependencies

Dockerfile minh họa:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim@sha256:REAL_BASE_DIGEST AS runtime

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=10001:10001 src/ ./src/

USER 10001:10001
CMD ["python", "-m", "src.server"]
```

**Không thể build nguyên văn** vì `REAL_BASE_DIGEST` là placeholder, `requirements.txt` và `src.server` không được cung cấp. Mục đích là phân biệt **base image pin by digest** với **final release image digest**. Trong dự án thực cần lock dependencies với hashes khi ecosystem hỗ trợ, kiểm soát Python package index, Dockerfile frontend và security updates.

**Quan trọng:** Pin base digest không có nghĩa bỏ qua patching. Khi base image có CVE cần vá, cập nhật base digest qua PR, build **một artifact mới**, scan và promote lại. Không để `FROM latest` tự thay đổi khi production build, nhưng cũng không dùng pinning như lý do cố giữ image đã biết có lỗ hổng.

### 4.2. Dùng build arguments đúng phạm vi

```dockerfile
ARG APP_VERSION
LABEL org.opencontainers.image.version="${APP_VERSION}"
```

Build arg có thể bổ sung metadata/version **giống nhau cho mọi môi trường** của cùng release. Nhưng nếu có:

```dockerfile
# ANTI-PATTERN: điều khiển code release khác nhau theo môi trường
ARG DEPLOY_ENV
RUN if [ "$DEPLOY_ENV" = production ]; then \
      cp prod-code.js app.js; \
    else \
      cp dev-code.js app.js; \
    fi
```

thì build `DEPLOY_ENV=staging` và `DEPLOY_ENV=production` tạo **hai artifacts khác nhau**. Staging không còn kiểm chứng đúng production bytes. Thiết kế tốt hơn là một binary/entrypoint với **runtime config** để chọn endpoint/log level/feature flags, trừ khi thực sự là **hai sản phẩm/release khác nhau** cần hai chu trình kiểm thử và định danh riêng.

### 4.3. Secrets chỉ cấp tạm khi build

Không đưa registry token/API key vào:

```text
Dockerfile ENV
Docker build ARG khi chứa secret
File COPY vào image rồi xóa ở layer sau
Build context không được kiểm soát
Layer cache hoặc stdout build log
```

Nếu build cần package credentials, dùng **BuildKit secret mount** hoặc SSH mount theo cơ chế được phê duyệt. Chúng không tự biến toàn pipeline thành an toàn: vẫn phải kiểm tra cách build script sử dụng secret và có vô tình ghi nội dung vào artifact/log hay không.

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -r /run/secrets/package_token && echo "credential available"'
```

Ví dụ chỉ **kiểm tra sự tồn tại**, không in secret. Nó không yêu cầu bạn truyền token thật vào một bài lab.

### 4.4. Build reproducibility là kiểm soát bổ sung

Muốn build có thể tái tạo cùng digest khi cần audit, cần quan tâm:

- Lockfile và content hashes, base image digest.
- Pinned builder/frontend versions, build context đầy đủ.
- Deterministic file ordering/timestamps/archiver flags khi hệ sinh thái hỗ trợ.
- Locale/timezone/UID/GID/file modes trong image.
- Network dependency mirrors đáng tin và pin downloaded artifacts.
- Platform/architecture-specific compilation flags.
- Build provenance để truy được **ai đã build từ nguồn nào**.

Tuy nhiên **không đòi build reproducible tuyệt đối** mới áp dụng được “build once, promote”; đây là **hai mục tiêu độc lập bổ trợ**. Một lần build có digest cố định là đủ để đảm bảo các môi trường tham chiếu cùng artifact, còn reproducibility giúp tăng khả năng xác minh độc lập.

## 5. Xây và push một release candidate có kiểm soát

Phần này trình bày **quy trình điển hình cho CI đã được cấp quyền**, không phải lệnh chạy nguyên văn trên Docker host production. Registry/repository, credentials, image platforms, network và builder phải được chuẩn bị bởi release owner.

### 5.1. Phân tách quyền build và quyền deploy

| Thành phần | Quyền tối thiểu cần thiết | Không nên có |
| --- | --- | --- |
| CI builder đáng tin | Đọc source đã review, lấy dependencies, push vào candidate repository | Quyền production DB, SSH root mọi hosts |
| Scan/verifier | Đọc image digest, metadata/attestations, tạo finding | Quyền sửa image sau khi scan |
| Staging deployer | Pull digest, cập nhật staging service/config | Quyền ghi đè production image/tag |
| Release approver | Xác nhận gates và ký/duyệt release record | Trực tiếp sửa container filesystem để “vá” |
| Production deployer | Pull digest được approved, đổi deployment spec | Quyền build/push arbitrary source trong production |
| Rollback operator | Chọn previous-approved digest và cấu hình tương thích | Khả năng xóa bừa registry/volumes/backup |

Một pipeline “build once” tốt có **quyền và audit trails tách rời**: production chỉ **tiêu thụ artifact đã được duyệt**, không mở compiler/package registry trên server nếu không cần.

### 5.2. Một build đa nền tảng minh họa với Buildx

```bash
# Mẫu lệnh cho CI runner được cấp quyền registry; KHÔNG chạy nguyên văn.
REGISTRY=registry.example.com
REPOSITORY=shop/api
RELEASE_ID=release-2026-11-30-01
IMAGE="$REGISTRY/$REPOSITORY"

# Chọn/kiểm tra builder do CI quản lý trước khi build.
docker buildx ls
docker buildx inspect

# Build một lần và push artifact; các flags phụ thuộc Buildx/BuildKit backend.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=true \
  --sbom=true \
  --tag "$IMAGE:candidate-$RELEASE_ID" \
  --metadata-file build-metadata.json \
  --push \
  .
```

**Lưu ý:**

- Dockerfile/project context `.` phải là source revision đã được review/checkout sạch.
- Builder phải hỗ trợ platforms đã chọn; cross-platform build có thể cần native workers hoặc emulation phù hợp. Các tests cần bao phủ architectures thật.
- `--provenance`/`--sbom` khả dụng và hình thức xuất attestations phụ thuộc Buildx/BuildKit version và exporter/registry; **kiểm chứng chúng thực sự tồn tại**, không chỉ dựa vào flags.
- `build-metadata.json` là kết quả của build; bảo vệ như CI artifact và kiểm tra nội dung trước khi chia sẻ.
- Nếu build fail, **không tự bỏ scan/gates hoặc build lại trong production** để “cho kịp deadline”. Hãy sửa pipeline và tạo candidate mới.

### 5.3. Lấy đúng digest sau push

```bash
# Cú pháp minh họa, yêu cầu candidate tag đã tồn tại.
docker buildx imagetools inspect \
  registry.example.com/shop/api:candidate-release-2026-11-30-01
```

Đầu ra thường có `Digest: sha256:...`, media type và các platform manifests. Khi image là multi-platform, record nên ghi **top-level index digest** và platforms. Metadata file từ Buildx có thể chứa `containerimage.digest` (tùy version/exporter), nhưng phải **đối chiếu với registry**.

Không dùng thủ thuật:

```bash
# KHÔNG nên coi số này luôn là manifest digest vừa push.
docker image inspect IMAGE_TAG --format '{{.Id}}'
```

`ImageID` từ local daemon có thể là config digest của image trên một platform hoặc một artifact khác theo store/backend. Nếu CI chạy image store classic và Buildx push multi-platform trực tiếp từ builder, local `docker images` cũng có thể không hiển thị đầy đủ index vừa push.

### 5.4. Kiểm tra pull theo digest

Sau khi registry đã công bố digest thực:

```bash
# Giả định RELEASE_REF đã được thay bằng reference hợp lệ.
RELEASE_REF='registry.example.com/shop/api@sha256:REPLACE_WITH_REAL_DIGEST'

docker pull "$RELEASE_REF"
docker image inspect "$RELEASE_REF" \
  --format 'Id={{.Id}} Architecture={{.Architecture}} OS={{.Os}}'
```

Đây là ví dụ có placeholder nên không chạy được cho đến khi thay digest. Với multi-platform index, Docker chọn artifact theo platform của host nếu không chỉ định nền tảng; `.Id` từ local image có thể khác giữa amd64 và arm64. **Không diễn giải `.Id` khác nhau giữa platform là image release bị rebuild.**

### 5.5. Không sửa candidate tag sau test

Một release candidate tag có thể thuận tiện cho người dùng, nhưng **không nên được dùng làm định danh duy nhất** trong deployment spec. Nếu CI khác push lại cùng tag, bài test trước đó đã chứng minh artifact A nhưng staging hoặc production lại có thể pull B.

Sử dụng một hoặc nhiều kiểm soát:

- Candidate tags duy nhất theo release ID + commit + CI run.
- Registry tag immutability/retention, audit và permissions.
- Capture/verify manifest digest ngay sau push.
- Deployment manifests dùng `repo@sha256:<digest>` hoặc `repo:human-tag@sha256:<digest>`.
- Admission/pre-deploy policy chỉ cho approved subject digest.
- Registry retention đủ dài cho rollback.

Đối với `tag@digest`, phần **digest** là thứ định danh nội dung được chọn; tag là context con người, có thể gây nhầm nếu đã đổi. Dùng một cấu trúc release record thống nhất để tránh vận hành theo tag cũ.

## 6. Kiểm thử **chính artifact** sẽ được promote

Một hệ thống có thể build một lần nhưng test nhầm một image khác:

```text
CI build candidate:  sha256:AAA
Integration tests:   pull :latest → sha256:BBB
Production:          sha256:AAA
```

Các tests dù xanh cũng **không chứng minh** artifact AAA đã được test. Phải liên kết test input với release digest.

### 6.1. Các loại kiểm thử nên theo digest

| Gate | Kiểm tra | Evidence lưu cùng release |
| --- | --- | --- |
| Image validation | Manifest/index có đúng digest/platform, base policy? | Digest + platform list |
| Unit tests | Source logic trước/đồng thời build | Test result + source revision |
| Container smoke test | Process start, entrypoint, file permissions, signal handling | Image ref digest + container logs đã redacted |
| Integration tests | DB/cache/queue/API contracts với dependencies test | Digest + dependency image refs + test run |
| Security scan | OS/runtime dependency vulnerabilities, malware/policy tùy công cụ | Scan report linked to digest + database timestamp |
| Supply-chain verification | Signature/provenance/SBOM/trusted builder | Verified subject digest/identity |
| Platform matrix | amd64/arm64 chạy trên OS/runtime tương thích | Image index digest + platform-specific test results |
| Staging acceptance | Business flows, performance và observability | Staging deployment record with digest |
| Production canary | Một phần traffic, error/latency/SLO gates | Running digest + rollout metrics |

Không nhất thiết mọi team đều cần đầy đủ các công cụ, nhưng các gates được chọn phải **dựa trên cùng subject artifact** và đủ cho risk của dịch vụ.

### 6.2. Tránh kéo tag mutable trong test

Anti-pattern:

```yaml
services:
  api:
    image: registry.example.com/shop/api:latest
```

Pattern kiểm thử:

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?RELEASE_IMAGE_is_required}
```

Pipeline cấp:

```text
RELEASE_IMAGE=registry.example.com/shop/api@sha256:<actual-approved-digest>
```

`RELEASE_IMAGE` ở đây là một **string chứa reference**, không phải biến môi trường làm thay đổi mã binary. Compose interpolation thay image reference trước khi tạo container. Giá trị digest placeholder không phải artifact thật; cần cấp đúng release record trong CI.

### 6.3. Chạy lại tests nếu candidate artifact đổi

Nếu image digest đổi vì:

- Update base image/OS packages.
- Rebuild source/dependencies.
- Thêm/sửa label/config metadata.
- Đổi architecture hoặc multi-platform index.
- Repack/recompress/convert manifest làm digest khác.

thì đó là **artifact identity khác**. Không chuyển “approval của digest cũ” sang digest mới chỉ vì tag hoặc source commit giống nhau. Một số tests business có thể được tái sử dụng theo policy, nhưng ít nhất cần **verify provenance, image content differences và các release gates thích hợp cho artifact mới**.

### 6.4. Promotion approval không tự bảo đảm môi trường có dữ liệu đúng

Staging test pass với digest A nhưng production có volume/database state khác, ví dụ schema cũ, file permissions khác, resource limits khác. Production deployment nên có **preflight migration compatibility, secrets/IAM, network/storage readiness, healthchecks và backup**. Giữ image giống nhau là điều kiện rất có ích, **không đủ** để đảm bảo application behavior giống nhau.

## 7. Ba cách promote artifact và những giới hạn

### 7.1. Cách đơn giản nhất — Cùng một repository + digest

```text
Registry chung, ACL phân theo role:
registry.example.com/shop/api@sha256:AAA

dev      pulls ...@sha256:AAA
staging  pulls ...@sha256:AAA
prod     pulls ...@sha256:AAA
```

Ưu điểm: Không cần copy/re-tag, đối chiếu digest rất rõ; chỉ thay deployment config để tham chiếu release candidate đã được duyệt. Registry phải có retention/availability và cơ chế phân quyền pull phù hợp ở các mạng/môi trường.

Đây thường là hướng **dễ chứng minh nhất** rằng bạn đã promote cùng artifact, vì cả ba môi trường đọc **cùng registry/repository subject**.

### 7.2. Cùng registry, thêm nhãn promotion cho con người

Có thể cấp một tag như `approved-2026-11-30` hoặc `prod-1.4.2` trỏ tới manifest đã kiểm thử **nếu registry hỗ trợ**. Nhưng deployment cuối cùng vẫn nên dùng **digest** và verify rằng tag mới trỏ đến artifact đã duyệt.

```text
candidate-release-8421  → sha256:AAA
approved-release-8421   → sha256:AAA
production manifest     → repo@sha256:AAA
```

Việc tag thêm không phải là rebuild. Tuy nhiên tag có thể mutable, cần audit, IAM và tránh ghi đè tag “stable” ngoài quy trình.

### 7.3. Copy sang registry khác khi tách môi trường

Một số tổ chức đặt production registry ở tài khoản, region hoặc network cách ly. Khi đó pipeline phải thực hiện **image transfer/copy**, không build lại source. Nhưng có một chi tiết quan trọng:

> **Không tự giả định manifest digest ở registry đích luôn giống manifest digest nguồn nếu công cụ copy thực hiện chuyển media type, tạo lại index, nén lại layer hoặc bỏ platform/attestations.**

Một transfer byte-preserving có thể giữ digest, nhưng một copy/retag/push thông qua local single-platform Docker Engine có thể thay manifest/index structure hoặc làm mất multi-platform/attestation references. Do đó phải:

1. Ghi **source reference + source index/manifest digest**.
2. Chọn công cụ copy có khả năng bảo toàn multi-platform manifests và các OCI referrers/attestations khi cần.
3. Không kéo một platform rồi `docker tag`/`docker push` và gọi đó là “copy cả multi-arch image” nếu chưa kiểm tra.
4. Kiểm tra **destination manifest/index digest + platform list + image content** và ký/attestations tại registry đích.
5. Ghi ánh xạ **source digest → destination digest** khi digests khác vì repack, cùng evidence chứng minh nội dung/chains đã được xác minh.
6. Đặt deployment của production tham chiếu **đúng destination repo@digest đã kiểm tra**, không trỏ tới một digest không tồn tại trong destination repository.

Nếu chính sách công ty yêu cầu **byte-for-byte same manifest digest**, chỉ chấp nhận quá trình copy bảo toàn bytes và có kiểm chứng digest bằng registry inspection. Nếu digest đổi, không tự nói “vẫn cùng artifact” theo nghĩa chặt; phải coi đó là **artifact subject mới hoặc copy đã được xác minh tương đương** theo release policy.

### 7.4. Offline/air-gapped promotion

Đối với môi trường không kết nối registry chung, có thể chuyển image artifacts bằng một kênh được kiểm soát. `docker image save`/`docker image load` có thể hỗ trợ export/import images, nhưng:

- Một file tar của **một platform** không chứng minh bạn đã chuyển cả image index đa nền tảng.
- `docker image load` có thể nạp image local mà không có cùng `RepoDigests` gốc, nên không được tự khai báo registry identity chỉ từ local image ID.
- Signatures, SBOM, provenance và registry referrers có thể cần export/import **riêng** hoặc theo OCI artifact workflow được hỗ trợ.
- Phải verify checksum archive, source digest/platform, trust metadata và **output image được load** trước khi chạy.

Trong air-gap, nếu production registry nội bộ được thiết lập, ưu tiên import artifact vào đó rồi **verify digest từ registry đích**; không build lại source trên host production chỉ vì không truy cập được registry public.

## 8. Cấu hình theo môi trường: một image, nhiều runtime configurations

Image bất biến không có nghĩa app phải dùng cùng địa chỉ DB, cùng secrets hoặc cùng tài nguyên ở mọi nơi. Thay vì đưa environment-specific code/config vào image, nên sử dụng **runtime configuration có version và được kiểm soát**.

### 8.1. Phân biệt phần nên bất biến và phần cần khác nhau

| Thành phần | Cách quản lý thích hợp | Lý do |
| --- | --- | --- |
| Application binary/library | **Trong image** đã pin digest | Chính artifact được kiểm thử và promote |
| Runtime/OS dependencies | **Trong image** đã khóa | Không `apt install`/`npm install` tùy ý khi production start |
| Entrypoint và default config không nhạy cảm | Image hoặc config defaults | Có thể override có kiểm soát nếu cần |
| Public hostname/port | Compose/stack/IaC/ingress config | Mỗi môi trường topology khác |
| Database endpoint | Runtime config/secret references | Tránh build lại để đổi DB |
| Database password/API keys | Secret manager/Swarm secret/credential provider | Không đưa secret vào image/labels/logs |
| Feature flags | Runtime config/feature-flag service có audit | Có thể thay behavior; cần compatibility tests |
| CPU/memory reservations | Deployment manifest | Quy mô khác nhau theo môi trường |
| Named volumes/bind sources | Runtime/service config + storage provisioning | Không bao gồm business data trong image |
| Migrations/data schema | Versioned migration artifact/workflow | Rollback/compatibility phải được lập kế hoạch |
| TLS certs và identity | CA/cert manager/secret issuer | Lifecycle và quyền riêng theo môi trường |

Một release record nên gắn **image digest** với **environment configuration revision**, nhưng vẫn **phân biệt rõ** hai loại thay đổi. Một thay đổi của config production mà không đổi image digest là một **deployment configuration change**, vẫn cần review/test/rollback tương ứng.

### 8.2. Runtime config qua environment variables

Trong Compose:

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?Set_RELEASE_IMAGE_to_an_approved_digest}
    environment:
      APP_ENV: ${APP_ENV:?APP_ENV_required}
      DB_HOST: ${DB_HOST:?DB_HOST_required}
      DB_PORT: ${DB_PORT:-5432}
      LOG_LEVEL: ${LOG_LEVEL:-info}
```

`RELEASE_IMAGE` được pipeline cấp cùng một **digest** ở các môi trường; các biến còn lại có giá trị khác nhau. `APP_ENV=production` không **xây lại image**; nó chỉ cấu hình process trong container khi chạy.

**Caveat:** Một biến môi trường có thể ảnh hưởng behavior, thậm chí bật code path ít được test. Vì vậy config cũng cần review, integration tests và observability. Không dùng `APP_ENV` để âm thầm nạp source file mới ngoài image ở production.

### 8.3. Secret không nên được lưu trong `.env` có thể bị lộ

Compose `.env`/`--env-file` hỗ trợ **variable interpolation**, còn `env_file` trong service hỗ trợ **inject runtime environment** theo semantics của Compose. Cả hai **không phải secret manager** theo mặc định. Giá trị có thể xuất hiện trong process environment, config output, inspect hoặc logs.

Ví dụ phân phối secret bằng Compose (chỉ mang tính thiết kế):

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?}
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đoạn trên chỉ áp dụng nếu **app hỗ trợ đọc secret qua file path**. Compose local dùng secret file source với những giới hạn bảo mật/permissions khác Swarm secrets; nguồn `./secrets/db_password.txt` vẫn phải được bảo vệ và quản lý ngoài Git/backup công khai. Không suy rằng khai báo `secrets:` tự mã hóa host file at rest.

Với Swarm, `docker secret`/service secret có cơ chế phân phối khác; quản lý quyền deployer/manager, rotation/versioning và secret access per service. Secret thay đổi không cần build lại image nhưng có thể cần **service update/recreate** theo ứng dụng và platform để nhận giá trị mới.

### 8.4. Config files và read-only mounts

Một app có thể đọc YAML/JSON config từ `/etc/myapp/config.yaml`. Cấp file qua mount/config mechanism tùy environment mà giữ **image digest không đổi**:

```yaml
services:
  api:
    image: ${RELEASE_IMAGE:?}
    volumes:
      - type: bind
        source: ./config/runtime.yaml
        target: /etc/myapp/runtime.yaml
        read_only: true
```

**Cần chú ý:** `./config/runtime.yaml` phải có ở **Docker daemon host** theo context/Compose file semantics; nếu remote daemon, local client file không tự được chuyển như bind source. Trong Docker Desktop có lớp file sharing; trong Swarm service scheduling, source cần sẵn trên node chạy task hoặc dùng Swarm config/managed backend phù hợp.

Không sửa file trong image bằng `docker exec` ở production để thay config; container mới sẽ không tự nhận bản sửa trong writable layer. Hãy cập nhật **source of truth của runtime config** và redeploy/reload theo contract của app.

### 8.5. Volumes và schema: cùng image không đồng nghĩa cùng database

```text
Staging:
  image repo@sha256:AAA
  DB = staging-db, volume staging-data

Production:
  image repo@sha256:AAA
  DB = prod-db, volume prod-data
```

Hai môi trường chạy **cùng code**, nhưng **data và permissions riêng**. Đây là thiết kế đúng. Production DB có thể ở schema version khác staging; pipeline phải kiểm tra compatibility/migration và backup thay vì “rebuild image production để nhúng schema khác”.

Không đưa database contents thật vào image layers. Không dùng `docker compose down -v` trong rollout/rollback production nếu không có quy trình xác nhận dữ liệu và backup phù hợp.

### 8.6. Environment parity không có nghĩa copy secrets/production data sang staging

Staging nên gần production ở **topology, security policy, resource envelope và dependency versions** khi có thể, nhưng không mặc định được phép sao chép dữ liệu cá nhân, production secrets hoặc quyền IAM production vào staging.

Sử dụng data giả/đã được xử lý theo chính sách và credential của staging. Mục tiêu parity là **kiểm thử interfaces, behavior và runtime constraints**, không xóa bỏ phân tách bảo mật giữa các môi trường.

## 9. Triển khai cùng image bằng Docker Compose

Docker Compose thuận tiện cho single-host deployments hoặc môi trường thử nghiệm. Cần phân biệt **Compose project** với **Swarm service**: `docker compose up` không tự schedule containers giữa Swarm worker nodes.

### 9.1. File Compose chung, reference theo digest

Ví dụ **thiết kế** cho một API đã build sẵn:

```yaml
name: shop-api

services:
  api:
    image: ${RELEASE_IMAGE:?Approved_image_digest_required}
    user: "10001:10001"
    read_only: true
    ports:
      - "${HOST_BIND_ADDRESS:-127.0.0.1}:${HOST_PORT:-18080}:8080"
    environment:
      APP_ENV: ${APP_ENV:?APP_ENV_required}
      DB_HOST: ${DB_HOST:?DB_HOST_required}
      LOG_LEVEL: ${LOG_LEVEL:-info}
    volumes:
      - appdata:/var/lib/myapp
    tmpfs:
      - /tmp

volumes:
  appdata: {}
```

Đoạn YAML là **sườn cấu hình**: image của ứng dụng phải thực sự chạy được non-root, hỗ trợ read-only rootfs, dùng đúng writable path `/var/lib/myapp` và lắng nghe port 8080. Nếu không, phải điều chỉnh image/application contract thông qua CI và phát hành digest mới, không tự `chmod` hoặc cài packages trong container.

Trong production, không nhất thiết dùng cùng host port hay replica count như staging. Nhưng **`image:` phải tham chiếu đúng digest** đã được phê duyệt.

### 9.2. Truyền release ref mà không đưa vào image

Giả sử CI/deployment tool đã cấp giá trị thực:

```text
RELEASE_IMAGE=registry.example.com/shop/api@sha256:<approved-digest>
APP_ENV=staging
DB_HOST=staging-db.internal
HOST_PORT=18080
```

Production dùng cùng `RELEASE_IMAGE` nhưng `APP_ENV`, `DB_HOST`, host port, secrets và volume khác. Không ghi production passwords trong những ví dụ này.

Nếu dùng `--env-file` cho Compose interpolation, cần bảo vệ file và phân biệt với **container runtime environment**; tất cả variables ở `.env` không tự vào container nếu service không khai báo chúng hoặc không sử dụng `env_file`.

### 9.3. Xác minh effective model trước deploy

```bash
# Template: thay project, file paths và env-file bằng tài nguyên thực được cấp phép.
docker compose --project-name shop-staging \
  --env-file staging.env \
  -f compose.yaml config --images
```

`config --images` giúp xem image references của mô hình Compose đã interpolate, giảm rủi ro in trực tiếp môi trường/secrets. Lệnh `docker compose config` **không giới hạn fields** có thể lộ thông tin nhạy cảm, vì thế chỉ xem/lưu full output ở vị trí bảo mật.

**Kiểm tra bắt buộc:** Output phải chứa `registry.example.com/shop/api@sha256:<approved-digest>` như release record, không còn `:latest` hoặc một candidate tag chưa được pin.

### 9.4. Pull và khởi chạy mà không build

Trên daemon/container host được phép triển khai:

```bash
# Lệnh minh họa dùng các files có sẵn và digest thật.
docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml pull

docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml up -d --no-build
```

`--no-build` là một guardrail tránh vô tình build services (nếu Compose model có `build:` từ file khác); thiết kế tốt hơn là **deployment Compose file không chứa `build:`**. `pull` bằng digest cần registry access và đúng platform. `up` vẫn có thể recreate containers để áp config/image khác; nó không “migrate” volume/DB tự động.

Không nên để host production thực thi `docker compose build` hoặc `docker build` trong release workflow khi mục tiêu là promote artifact đã được ký/duyệt. Build diễn ra ở trusted CI.

### 9.5. Xác minh container đang chạy

```bash
docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml ps

docker compose --project-name shop-staging \
  --env-file staging.env -f compose.yaml logs --tail 80

# Từ đúng Docker daemon host, thay CID bằng container ID thực:
docker container inspect CID \
  --format 'RequestedImage={{.Config.Image}} LocalImageID={{.Image}}'
```

`RequestedImage` phản ánh reference được khai báo khi container được tạo; `LocalImageID` là content/config identity của platform mà daemon chạy. Với image multi-platform, không so sánh máy amd64/arm64 bằng cách bắt `.Image` bằng nhau; so với **release index digest + selected platform** và registry evidence.

`docker compose ps` và logs chỉ xác nhận một phần runtime. Cần thêm readiness/healthchecks và **business smoke tests** với DB/config của environment đó.

### 9.6. Một lưu ý về volume và tên project

Compose thường gắn tên volume với project name (trừ các cấu hình explicit name/external). Đổi từ `shop-staging` sang `shop-prod` có thể tạo/tra cứu **volume khác**, dù image digest giống nhau và container path không đổi.

Đó là phân tách environment cần thiết, nhưng khi **rollback hoặc recreate trong cùng environment**, cần bảo đảm đúng volume identity; không dùng `down -v` để “đảm bảo image sạch” nếu volume chứa dữ liệu có giá trị.

### 9.7. Lệnh deploy không phải bằng chứng đã qua approval

Một người có toàn quyền Docker Engine có thể chạy image khác ngoài pipeline. Vì vậy nên dùng **trusted deployer, IAM, deployment logs, image digest verification và policy checks**. Trong rootful Docker, Docker API access là quyền quản trị host rộng; không trao socket cho ứng dụng để nó tự promote image.

## 10. Triển khai cùng image bằng Docker Swarm

Docker Swarm schedule **service tasks** trên nhiều nodes, khác với `docker compose up` trên một Engine. Khi promote image, **service specification** cần tham chiếu cùng approved image digest; Swarm managers và workers phải truy cập được registry và platform-specific artifact phù hợp.

### 10.1. Cập nhật service theo digest

Giả sử một Swarm service `shop_api` đã tồn tại và quy trình release được phê duyệt. Người có quyền quản lý Swarm manager có thể thực hiện:

```bash
# MẪU LỆNH; gán một reference thật sau approval, không chạy production như bài lab.
RELEASE_REF='registry.example.com/shop/api@sha256:REPLACE_WITH_REAL_DIGEST'

docker service inspect shop_api \
  --format 'Before={{.Spec.TaskTemplate.ContainerSpec.Image}}'

docker service update \
  --image "$RELEASE_REF" \
  --update-parallelism 1 \
  --update-delay 15s \
  --update-monitor 30s \
  --update-failure-action rollback \
  shop_api
```

Các flags controlling update phụ thuộc Docker Engine/Swarm version và service characteristics. **Không xem đây là một công thức luôn zero downtime**: service có một replica, dùng host-mode published ports, không support chạy đồng thời các versions hoặc có database migration không tương thích có thể vẫn bị gián đoạn.

`--update-failure-action rollback` liên quan đến failures mà Swarm quan sát trong update monitor. Nó **không biết** một truy vấn nghiệp vụ trả dữ liệu sai hay database schema đã đổi; cần ngoài ra application-level verification/rollback policy.

### 10.2. Quan sát rollout và reference thực tế

```bash
docker service ps --no-trunc shop_api
docker service inspect shop_api --pretty
docker service inspect shop_api \
  --format 'DesiredImage={{.Spec.TaskTemplate.ContainerSpec.Image}}'
```

Trong rolling update, một số tasks có thể còn chạy **digest cũ** và một số đã chạy **digest mới**. `Spec.TaskTemplate.ContainerSpec.Image` là desired image của service, **không chứng minh** mọi tasks đang chạy đã hội tụ. Dùng task history/node mapping và `docker container inspect` trên **đúng workers** khi cần xác minh từng container.

Swarm manager có thể giải quyết image tag thành digest khi deploy, tùy quyền truy cập registry và khả năng resolve tại thời điểm update. Để giảm bất định, cung cấp **explicit repository@digest từ release record** ngay từ đầu.

### 10.3. Worker platforms và registry auth

Khi swarm có cả amd64 và arm64 nodes, index digest phải chứa platform manifests phù hợp. Nếu thiếu một platform, task có thể bị `Rejected`/pull error. Không xây lại source ở từng worker để vá; release pipeline phải phát hành artifact được thử nghiệm cho các platforms đó.

Nếu registry private, cần cấp **pull access được quản lý** cho workers. Docker Swarm có hỗ trợ truyền registry auth khi deploy/update theo options tương ứng, nhưng phải hiểu credential lifecycle, scope, và risk; **không chia sẻ một admin registry token không giới hạn** chỉ để tasks pull được image.

### 10.4. Docker Stack và giới hạn của Compose Spec

Ví dụ Stack file đơn giản:

```yaml
version: "3.8"

services:
  api:
    image: registry.example.com/shop/api@sha256:REPLACE_WITH_REAL_DIGEST
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 15s
        failure_action: rollback
        monitor: 30s
      rollback_config:
        parallelism: 1
    networks:
      - public

networks:
  public:
    driver: overlay
```

Đây là **template không triển khai được cho tới khi thay digest và có Swarm phù hợp**. `docker stack deploy` hỗ trợ subset/legacy Compose v3 syntax, **không phải toàn bộ Compose Specification hiện đại**. Phải xem warnings, service inspect và labels/runtime result; không giả định file chạy bằng Compose local cũng áp dụng y hệt trên Swarm.

```bash
# CHỈ ví dụ thao tác quản trị Swarm sau khi có quyền/change plan.
docker stack deploy -c stack.yml shop
docker service ps --no-trunc shop_api
```

`docker stack deploy` có thể cập nhật services thật và gây rolling updates; không chạy lệnh này trên production chỉ để kiểm chứng syntax. Với môi trường thực, cấu hình image digest nên được render từ **release record đã duyệt** và lưu lại effective service spec để audit.

### 10.5. Swarm rollback không phải database rollback

```bash
# Chỉ dùng trong change/incident runbook được phê duyệt:
docker service rollback shop_api
```

Lệnh có thể quay service specification/update về bản trước theo Swarm rollback semantics. Nhưng **không hoàn tác** files trong named volumes, DB migrations, dữ liệu ghi bởi phiên bản mới, secrets đã rotate hoặc external API side effects. Cần tách **application rollback** và **data recovery/forward fix**.

### 10.6. Task rescheduling và persistent storage

Swarm task mới trên node khác **không tự mang theo local volumes** của task cũ. Promote cùng image digest không giải quyết data durability khi service move giữa hosts. Stateful apps phải có shared/replicated backend hoặc placement/recovery plan. Một rollout image thành công không chứng minh mounts đúng dataset hay application data còn nguyên.

## 11. Chính sách supply-chain: xác minh artifact trước khi deploy

Một digest cung cấp **định danh nội dung**, nhưng digest đơn lẻ **không nói image có đáng tin, được build từ source hợp lệ hoặc có vulnerability không**. Release promotion cần các kiểm soát riêng về nguồn gốc, signatures, SBOM, quyền push và policy.

### 11.1. Các câu hỏi cần kiểm trước approval

| Câu hỏi | Loại bằng chứng |
| --- | --- |
| Ai build artifact? | CI builder identity và provenance |
| Build từ source commit nào? | Review/merge record và source revision |
| Dockerfile/base/dependencies ra sao? | Build metadata, lockfiles, base image refs |
| Artifact đang xét có digest gì? | Registry manifest/index digest |
| Artifact có gì bên trong? | SBOM packages/versions (không phải chỉ image tag) |
| Vulnerability/policy result? | Scan theo digest và thời điểm, documented exceptions |
| Signature có đáng tin? | Verified signing identity/key, trust root và artifact subject digest |
| Architecture phù hợp? | Multi-platform index và platform test results |
| Đã test đúng image? | CI/test deployment records theo digest |
| Có ai sửa/tag/copy sau approval? | Registry audit/immutability và destination verification |
| Production config/DB có tương thích? | Environment revision, schema compatibility, preflight |
| Có thể rollback/restore? | Previous digest retention, backups, tested runbook |

**Không coi một file SBOM tự tạo hoặc một dòng log “signed” là bằng chứng** nếu không có **cryptographic verification và binding đúng artifact digest**. Scanner có false positives/negatives; policy cần định nghĩa severity, fixability, exceptions và expiration.

### 11.2. Provenance, signatures và SBOM là các lớp khác nhau

```mermaid
flowchart LR
  D["Approved image digest"] --> P["Provenance<br/>ai/build source/build environment"]
  D --> S["Signature<br/>ai cam kết artifact này"]
  D --> B["SBOM<br/>packages/dependencies"]
  D --> V["Vulnerability scan<br/>policy tại thời điểm kiểm tra"]
  D --> T["Test evidence<br/>đúng artifact/platform"]
```

- **Provenance:** Mô tả build process/source/materials theo schema và mức chi tiết mà builder hỗ trợ.
- **Signature:** Bằng chứng xác thực đối tượng ký và artifact subject; phải verify trust identity/policy.
- **SBOM:** Danh mục components/packages theo công cụ phân tích; không tự phát hiện mọi vulnerability.
- **Vulnerability scan:** Đối chiếu với dữ liệu lỗ hổng được cập nhật; kết quả có thể thay đổi theo thời gian **dù digest không đổi**.
- **Test result:** Chứng minh behavior được kiểm thử theo scope/environment; không thay việc xác minh nguồn gốc image.

Không giả định `docker pull` thông thường **tự xác minh đầy đủ chữ ký theo policy của tổ chức**. Muốn chính sách signature enforcement, phải có verifier/admission gate hoặc deployer check được cấu hình và audit rõ.

### 11.3. Kiểm tra sau copy qua registry

Khi source registry và production registry khác nhau, kiểm tra:

1. Source digest, destination digest và quan hệ transfer đã được ghi.
2. Multi-platform index không bị mất platform, các manifests được copy đầy đủ.
3. SBOM, provenance, signature/OCI referrers có còn truy xuất và verify được theo target registry không.
4. Destination permissions/retention phù hợp và không thể bị ghi đè trái phép.
5. Deployment ref dùng **destination repo@digest** đúng thực tế.
6. Có audit record ai đã copy, từ source nào, khi nào.

Nếu digest thay đổi vì format conversion, **không áp dụng chữ ký của source digest như thể nó tự động ký destination digest mới**. Phải có policy verification/attestation hoặc ký lại subject mới bởi trusted promotion authority theo quy trình được phê duyệt.

### 11.4. Không nhầm “vulnerability-free” với “approved release”

Không có công cụ scan nào đảm bảo 100% an toàn. Một release approval thường dựa trên:

- Security gates và exceptions có lý do/expiry.
- CI provenance và signatures được verify.
- Regression tests, healthchecks và SLO readiness.
- Environment-specific security controls (non-root, read-only rootfs, secrets, network).
- Rollback/recovery readiness.

Một image digest bất biến vẫn có thể bị phát hiện CVE nghiêm trọng **sau khi đã release**. Khi đó phát hành bản sửa mới với digest mới; không xóa/ghi đè metadata của release cũ để “làm đẹp lịch sử”.

## 12. Quản trị registry, quyền và retention

Registry là **đường phân phối artifact**. Nếu production không pull được digest đã duyệt vì registry garbage collection hoặc credential expired, mục tiêu build once có thể vẫn đúng về lý thuyết nhưng dịch vụ **không thể phục hồi**.

### 12.1. Tách repository và quyền

Một mô hình kiểm soát:

```text
trusted CI builder:
  PUSH candidate repo

release verifier/promoter:
  READ candidate + VERIFY + CREATE approved ref/copy

staging deployer:
  PULL approved digest

production deployer/runtime:
  PULL approved digest, không PUSH

registry administrators:
  Quản lý retention/cleanup/audit, quyền được kiểm soát riêng
```

Không cấp production runtime quyền `push/delete` registry chỉ vì nó cần kéo image. Không dùng một password tài khoản cá nhân dùng chung cho CI/production; ưu tiên machine identities, short-lived credentials và scoped permissions.

### 12.2. Tag immutability, digest retention và garbage collection

- **Tag immutability:** giảm nguy cơ vô tình/gian lận đổi tag đã công bố; không thay thế digest pinning.
- **Digest reference:** chống tag drift, nhưng không bảo vệ khả năng tải artifact nếu manifest bị xóa.
- **Retention:** giữ cả current và previous-approved release digests trong khoảng thời gian phù hợp với rollback/DR.
- **Garbage collection:** có thể xóa blobs/manifest không còn được tham chiếu, tùy registry policy; kiểm tra trước cleanup.
- **Replication/mirror:** giúp tăng khả năng kéo artifact khi registry chính outage, nhưng cần verify digest/platform và cách trust/signatures được áp dụng.

Một rollback runbook chỉ ghi “deploy lại `api:1.3.9`” không đủ nếu tag đã trỏ bản khác hoặc đã bị xóa; cần **previous-approved repo@digest + bản backup dữ liệu tương thích**.

### 12.3. Kiểm soát quyền Docker daemon ở phía deployer

Người/công cụ có quyền Docker Engine trên Linux rootful thường có thể thao tác host-level resources. Chạy CI job nhận pull requests không tin cậy với raw Docker socket production là một rủi ro rất cao.

Nên tách trusted builder, image promotion job, staging/production deployer và runtime. Dùng remote API/SSH/TLS với identity kiểm soát, allowlist/policy gateway nếu cần, không mount `/var/run/docker.sock` vào public-facing API để nó tự update container.

## 13. Rollout strategies không thay nguyên tắc “same artifact”

Pin digest làm rõ **phiên bản nào** được deploy; chiến lược rollout quyết định **bao nhiêu người dùng** bị tác động trước khi phát hiện lỗi. Rolling, blue-green và canary có thể cùng dùng một approved release digest theo cách phù hợp với từng platform.

### 13.1. Rolling update

```text
Ban đầu: [A] [A] [A]
          ↓
Đợt 1:  [B] [A] [A]
          ↓
Đợt 2:  [B] [B] [A]
          ↓
Kết thúc:[B] [B] [B]

A = previous-approved digest
B = newly-approved digest
```

Ưu điểm: thay dần instances; hỗ trợ rollback theo wave nếu ứng dụng đáp ứng compatibility. Hạn chế: trong một khoảng thời gian, **cả hai image versions cùng phục vụ** và phải cùng tương thích database, message schema và APIs.

Trong Compose single-host, `docker compose up` có thể recreate service containers theo config; không nên ngầm coi nó có đầy đủ cơ chế rolling policy/canary của một orchestrator. Swarm hỗ trợ update options; vẫn cần readiness và traffic checks.

### 13.2. Blue-green

```text
Blue environment:  release digest A ── active traffic
Green environment: release digest B ── smoke tests
          ↓ approval
Traffic switch to Green
          ↓ observe
Keep Blue available during rollback window
```

Green chạy **image digest B đã được kiểm thử**, không phải một lần build B khác. Cần bảo đảm:

- Green có config/secrets đúng scope và access đến backend mà thay đổi không gây hỏng dữ liệu.
- Database schema/API hợp lệ cho cả A/B trong rollback window.
- Traffic switch/retry/session handling được thiết kế.
- Không cho Blue và Green cùng chạy **migrations cạnh tranh** hoặc hai writers trên stateful local volume.
- Audit rõ digest/traffic shift, không chỉ đổi tên `green:latest`.

### 13.3. Canary

Một phần traffic production được đưa đến instances chạy digest B; số còn lại ở digest A. Gating dựa trên error rate, latency, business KPIs, security signals và compatibility. Với Compose, cần một proxy/router hoặc deployment mechanism bên ngoài để điều phối phần trăm traffic; **Compose `up` đơn thuần không tự có canary policy**.

Khi canary fail, chuyển traffic về A hoặc rollback tasks B theo runbook. Đối với DB migrations, nếu B đã ghi dữ liệu mà A không hiểu, **chuyển traffic trở lại A có thể gây lỗi dữ liệu**. Phải thiết kế khả năng rollback trước khi canary.

### 13.4. Healthcheck khác business readiness

Một container `healthy` có thể vẫn trả kết quả sai vì DB schema không tương thích, feature flag sai hoặc backend từ chối quyền. Hãy có:

- Startup health: process/runtime dependency sẵn sàng.
- Readiness: service có thể nhận traffic với config và backend hiện hành.
- Business smoke: một giao dịch/luồng tối thiểu được phép thực hiện end-to-end.
- Post-deploy monitoring: error budget, rate, p95/p99, saturation, queue lag.
- Negative tests: không lộ debug endpoint, secret, admin permission sau promote.

Docker `HEALTHCHECK` có semantics cụ thể và hỗ trợ tùy deployment; **không tự gắn business gate** hoặc traffic splitting cho mọi platform. Đừng xem exit 0 của healthcheck là bằng chứng dữ liệu đã được bảo toàn.

### 13.5. Promotion gates phải chặn build lại

Một pipeline chuẩn nên fail khi production deployment manifest:

- Có `build:` hoặc script build image trong production stage.
- Chỉ dùng `:latest` hoặc tag mutable mà không verify digest.
- Dùng digest khác release record.
- Thiếu artifact/certificate/signature/provenance evidence theo policy.
- Thiếu platform cần thiết ở production.
- Không có rollback target/retention phù hợp.

Không được “tự sửa cho xanh” bằng cách build image từ Git ở production. Trước hết xác định **artifact nào được phê duyệt** và vì sao registry không thể cấp nó.

## 14. Database migration và tính tương thích giữa hai release

Một image được promote nhất quán vẫn có thể làm production lỗi nếu schema hiện tại không tương thích. Database migrations không nên bị ẩn sau một image tag hoặc chạy không kiểm soát ở mỗi replica.

### 14.1. Vấn đề rollback ứng dụng sau migration

```text
Trước deploy:
  image digest A
  DB schema version 10

Sau deploy:
  image digest B
  DB schema version 11
  Production records đã được B ghi theo schema 11

Rollback image:
  image digest A
  DB vẫn schema 11 (và có dữ liệu do B ghi)
```

Quay lại image A **không tự revert schema hay các transactions**. Nếu A chỉ biết schema 10, rollback có thể **thất bại hoặc làm hỏng dữ liệu**. Cần tách **image rollback** khỏi **database restore/migration rollback**.

### 14.2. Expand–migrate–contract để hỗ trợ hai phiên bản cùng tồn tại

Một chiến lược thường phù hợp:

1. **Expand:** thêm bảng/cột/index mới theo cách **backward-compatible**; giữ fields cũ.
2. **Deploy B:** image mới ghi/đọc theo policy tương thích; trong rolling update, image A vẫn còn hoạt động.
3. **Backfill:** chuyển dữ liệu cũ bằng job có idempotency và khả năng giám sát.
4. **Verify:** kiểm tra data invariants, error rates, performance và rollback path.
5. **Contract:** chỉ xóa cấu trúc cũ ở **release sau**, khi không còn code/consumer phụ thuộc.

Không phải mọi migration đều thực hiện được kiểu này. Những thay đổi destructive hoặc thay format dữ liệu cần downtime, data backup/PITR và quy trình nâng cấp riêng. Không suy `DROP COLUMN` có thể rollback an toàn chỉ vì image digest cũ còn trong registry.

### 14.3. Không để mỗi replica tự chạy migration nguy hiểm

Trong Swarm hoặc Compose nhiều replicas, nếu entrypoint của từng container tự chạy schema migrations không có locking, có thể gây race hoặc chạy đi chạy lại. Nên có **migration job/controller** được vận hành theo policy:

- Versioned migration files trong release artifact hoặc dedicated migration artifact.
- One-writer/migration lock/transaction semantics mà DB hỗ trợ.
- Chạy sau backup và trước/giữa rollout theo compatibility plan.
- Logs, metrics và failure handling rõ; không dump sensitive data.
- Không mặc định rollback migration; với nhiều schema changes, **forward fix** an toàn hơn.

### 14.4. Cấu hình thay đổi cũng có thể phá rollback

Một release mới có thể yêu cầu `NEW_FEATURE_API_KEY` hoặc đổi `DB_HOST`, session format, message contract, queue format. Nếu rollback về A nhưng secret/config bị xóa hoặc message schema đã thay, A cũng có thể fail dù DB schema không đổi.

Ghi rõ **compatibility matrix** giữa application digest, config version, secret references và data schema. Giữ các phiên bản cần thiết trong rollback window theo chính sách bảo mật; không để key hết hạn/đã revoke tiếp tục tồn tại chỉ để giữ một rollback không còn được phép.

### 14.5. Dữ liệu thật không nằm trong image

Database volumes, uploaded files, queue state, object store và cache có lifecycle độc lập. Một lệnh:

```bash
# Chỉ là minh họa kiểm soát: không thực thi khi chưa review.
docker compose up -d --no-build
```

có thể recreate container nhưng không tự restore hoặc migrate data. Đặc biệt **không thêm `docker compose down -v`** vào deploy/rollback script để “đảm bảo môi trường sạch”; nó có thể xóa named volumes trong project theo behavior/flags và gây mất dữ liệu.

## 15. Recovery và rollback: chuẩn bị trước khi lên production

Một image digest được pin là điều kiện tốt để quay lại code, nhưng **recovery phải bao trùm cả artifact availability, config, storage, database và traffic**.

### 15.1. Bốn cấp độ rollback thường bị nhầm

| Cấp độ | Ví dụ | Điều gì được phục hồi? | Điều gì không được phục hồi tự động? |
| --- | --- | --- | --- |
| Traffic rollback | Canary 10% quay về old pool | Đường đi request | Schema, dữ liệu đã ghi |
| Container/image rollback | Deploy previous-approved digest A | Program/code/dependencies trong image | Volume/data/config/secrets |
| Configuration rollback | Hoàn lại config revision trước | Runtime flags/endpoint/config | Image và data có thể đã thay |
| Data recovery | Point-in-time restore, replay WAL/events | Data state tại recovery point | Không tự phục hồi app image/secret/network |

Một incident cần xác định **cấp độ nào** đang lỗi. Đừng phục hồi database từ backup cũ nếu lỗi đơn thuần là một HTTP route bug và không có data corruption; restore có thể làm mất transactions hợp lệ sau backup.

### 15.2. Điều kiện trước khi cho phép rollback image

- Previous-approved `repo@digest` **vẫn pull được** ở registry hoặc mirror được tin cậy.
- Signature/provenance hoặc release evidence của digest cũ còn nguyên và được policy cho phép.
- DB schema/message format/config sau deploy B vẫn tương thích với A.
- Không có security issue khiến A đã bị revoke và **không còn được phép chạy**.
- Service state/volumes không bị thay đổi theo cách A không đọc được.
- Có rollback controller/owner, quyết định sau dựa trên monitor và business checks.

Nếu một điều kiện không đạt, có thể cần **forward fix**, môi trường recovery cô lập hoặc DB restore theo incident plan, thay vì tự động chọn lại image A.

### 15.3. Rollback bằng Compose

Trên một Compose deployment được quản lý, đổi **chỉ biến `RELEASE_IMAGE`** về previous-approved digest (và rollback config tương thích nếu cần), sau đó xác minh effective model và triển khai:

```bash
# Template: rollback.env chứa digest cũ đã được duyệt và config tương thích.
docker compose --project-name shop-prod \
  --env-file rollback.env -f compose.yaml config --images

docker compose --project-name shop-prod \
  --env-file rollback.env -f compose.yaml pull

docker compose --project-name shop-prod \
  --env-file rollback.env -f compose.yaml up -d --no-build
```

Đây là **thao tác có side effects** trên production; cần change/incident approval, backup và hiểu lifecycle volume. Đối với production có downtime nhạy cảm, cần cân nhắc load balancer/blue-green/traffic switch ngoài Compose.

### 15.4. Rollback bằng Swarm

Swarm cung cấp `docker service rollback` và update policies, nhưng phải kiểm tra trạng thái và service spec. Chạy lại previous-approved `--image repo@digest` theo runbook cũng có thể được dùng nếu rollback history không phù hợp.

Đặc biệt, một rollback đã “thành công” về task state **không chứng minh** database còn đúng. Sau rollback cần kiểm tra read/write nghiệp vụ, error rates, transaction consistency và security posture.

### 15.5. Rollback không phải restore của registry

Registry digest có thể tồn tại nhưng blob layers đã bị retention/GC xóa hoặc access token hết hạn. Một kiểm tra DR cần **thật sự pull artifact** trong môi trường khôi phục đã được ủy quyền (hoặc qua mirror) và xác minh platform, không chỉ nhìn release record còn đường link.

Giữ artifacts và build provenance đủ lâu, có registry replication/mirror theo fault domains và có quy trình rotated registry credentials. Không dùng “rebuild from source Git” làm **đường rollback chính** vì có thể tạo artifacts khác với bản đã kiểm thử.

## 16. Disaster recovery: xây lại môi trường bằng artifact đã được phê duyệt

Trong một sự cố mất host/region, mục tiêu là **khôi phục đúng ứng dụng** cùng dữ liệu và cấu hình có kiểm soát, chứ không phải tạo nhanh một image `latest` từ source bất kỳ.

### 16.1. Sáu thành phần cần khôi phục riêng

```mermaid
flowchart TB
  DR["DR / recovery environment"] --> I["Image repo@digest<br/>registry/mirror có retention"]
  DR --> C["Deployment config<br/>Compose/Stack/IaC revision"]
  DR --> S["Secrets and identities<br/>KMS/secret manager/CA"]
  DR --> D["Application data<br/>DB backup/WAL/volumes/object store"]
  DR --> N["Network and infra<br/>DNS, ports, firewall, TLS"]
  DR --> P["Policies/observability<br/>IAM, monitoring, audit"]
```

Sáu phần có nguồn sự thật độc lập. Nếu chỉ còn image digest nhưng thiếu encryption keys, DB backup hoặc network/IAM, dịch vụ có thể không khôi phục được. Nếu chỉ có volume nhưng không còn runtime artifact tương thích, schema và data cũng có thể không đọc được.

### 16.2. Trình tự khôi phục mẫu

1. **Triage:** Xác định phạm vi sự cố, ảnh hưởng dữ liệu, đã có writer nào còn hoạt động chưa.
2. **Chọn restore point:** Lấy latest known-good backup/WAL/checkpoint và RPO theo chính sách.
3. **Chọn approved release:** `repo@digest` + platform + config revision tương thích với restore point.
4. **Bảo đảm artifact tồn tại:** Pull từ registry/mirror/air-gap archive, verify digest + signatures/provenance theo policy.
5. **Provision infra:** Host/cluster có Docker Engine/platform phù hợp, storage, TLS/network, IAM và registry pull access.
6. **Restore data:** Dùng database-/storage-aware procedure; không coi Docker image là database backup.
7. **Provision secrets:** Lấy lại credentials/certificates từ secret issuer, rotate nếu sự cố liên quan compromise.
8. **Deploy theo digest:** Không rebuild source tùy tiện trong recovery host; nếu artifact bị mất, xây lại phải là release **mới được xác minh**.
9. **Verify:** Startup, health, endpoint, data identity, transaction checks, IAM và negative security tests.
10. **Cutover:** Chuyển traffic theo change/incident process và giám sát, đảm bảo không có dual-writer.
11. **Measure:** Ghi RPO/RTO thực tế và audit trail.
12. **Postmortem:** Tìm nguyên nhân artifact/registry/data/config không sẵn sàng và cải tiến retention/replication.

### 16.3. Image digest giống nhau không đảm bảo restore thành công trên platform mới

Nếu recovery host khác CPU architecture hoặc base OS/kernel/runtime constraints, index digest phải có matching platform manifest và ứng dụng phải được kiểm thử trên platform mới. Có image multi-arch **không có nghĩa** cả hai builds chạy giống nhau 100%.

Kiểm tra compatibility:

- `linux/amd64` / `linux/arm64` và architecture-specific native libraries.
- Docker Engine version, rootless/rootful, seccomp/LSM/capabilities.
- File ownership/mount permissions và container writable directories.
- External dependencies, database/image major versions.
- CA trust, TLS endpoint, DNS, time synchronization.

Nếu DR chỉ có một archive `docker save` của amd64 mà host mới dùng arm64, một image load thành công ở client khác cũng không đảm bảo service chạy đúng. Bảo đảm **artifact platform availability** trước khi sự cố xảy ra.

### 16.4. Registry mirror là dự phòng, không thay verification

Một registry mirror/copy có thể giữ artifact khi registry chính outage, nhưng phải xác minh **repository@digest ở mirror, platform descriptors, provenance/signatures và permissions**. Với copy bị rewrite manifest/index, source digest và mirror digest cần ánh xạ/verify theo release policy.

Không cho hệ thống tự fallback sang `registry.example.com/shop/api:latest` vì approved digest không pull được; việc này **bỏ qua toàn bộ assurance** của release.

### 16.5. Thử diễn tập recovery định kỳ

Một DR drill cần chứng minh:

```text
Từ một môi trường sạch:
  ✓ kéo được approved/previous-approved digest
  ✓ verify được signatures + SBOM/provenance cần thiết
  ✓ khôi phục config/secrets đúng môi trường
  ✓ restore được backup app/database nhất quán
  ✓ chạy lại được app trên platform dự phòng
  ✓ giao dịch đọc/ghi nghiệp vụ đạt yêu cầu
  ✓ không có old writer nhận traffic ngoài ý muốn
  ✓ đạt RTO/RPO và dữ liệu không bị leak
```

Chỉ “đọc thấy image tag trong registry UI” hoặc “docker ps Up” không đủ chứng minh recovery.

## 17. Bài thực hành A — Build một image, chạy với hai cấu hình khác nhau

Lab này minh họa **không build lại khi chuyển môi trường**, hoàn toàn local, không cần registry account, không đòi secrets hay production network. Nó **không chứng minh** image manifest digest ở registry; phần đó sẽ có lab riêng.

### 17.1. Điều kiện an toàn

- Docker Engine thử nghiệm được phép sử dụng, **không phải production**.
- Có thể dùng/pull `busybox:1.36`.
- Các file được tạo trong một thư mục **mới do bạn sở hữu**, không ghi đè Dockerfile/file của dự án khác.
- Không mount host `/`, Docker socket, không publish ports, không chạy privileged container.

Chạy preflight:

```bash
docker context show
docker version
docker image ls busybox
```

Nếu Docker context trỏ tới daemon remote/production, chuyển về **daemon lab đã được phê duyệt** trước khi thực hành.

### 17.2. Tạo ứng dụng rất nhỏ

Trong một thư mục mới `promote02-lab/`, tạo `app.sh`:

```sh
#!/bin/sh
set -eu

printf 'artifact_code=release-hello-v1\n'
printf 'runtime_environment=%s\n' "${APP_ENV:?APP_ENV_required}"
printf 'runtime_message=%s\n' "${PUBLIC_MESSAGE:-default}"
```

Đây là script **chỉ in chuỗi dummy**, không ghi disk, không dùng token thật và không có network I/O.

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM busybox:1.36
COPY --chmod=0755 app.sh /usr/local/bin/app.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app.sh"]
```

`COPY --chmod` yêu cầu Dockerfile frontend hỗ trợ cú pháp đó. Image BusyBox ở đây là base image; trong production nên pin base digest qua quy trình cập nhật riêng.

### 17.3. Build **đúng một lần**

```bash
# Chỉ trên daemon lab và trong thư mục có Dockerfile/app.sh vừa tạo.
docker build --tag promote02:lab .

# Ghi local image ID làm bằng chứng cho bài offline.
docker image inspect promote02:lab --format '{{.Id}}'
```

Ở lab này, `.Id` là local image/config identity. Nó **không được gọi là registry manifest digest**, bởi chưa push image. Không cần giả vờ có `repo@sha256:` nếu registry chưa tồn tại.

### 17.4. Chạy cùng image trong hai môi trường giả lập

```bash
# DEV
docker run --rm \
  --env APP_ENV=dev \
  --env PUBLIC_MESSAGE=hello-dev \
  promote02:lab

# STAGING — vẫn dùng y hệt image promote02:lab, không build lại.
docker run --rm \
  --env APP_ENV=staging \
  --env PUBLIC_MESSAGE=hello-staging \
  promote02:lab

# Kiểm tra local image ID vẫn là một giá trị:
docker image inspect promote02:lab --format '{{.Id}}'
```

Đầu ra mong đợi:

```text
artifact_code=release-hello-v1
runtime_environment=dev
runtime_message=hello-dev

artifact_code=release-hello-v1
runtime_environment=staging
runtime_message=hello-staging
```

`artifact_code` giống nhau vì **script trong image không đổi**; `runtime_environment` và `runtime_message` khác vì flags `--env` được truyền cho process. Container IDs sẽ khác qua mỗi `docker run --rm`; điều đó không có nghĩa code image được build lại.

### 17.5. Một phép thử anti-pattern (chỉ phân tích)

Nếu bạn đổi `app.sh` sau khi đã build nhưng **không rebuild**, các lần `docker run promote02:lab` vẫn chạy code ở image cũ. Nếu có ai chạy `docker build -t promote02:lab .` lần nữa, local tag có thể trỏ image khác và `.Id` đổi.

Điều đó cho thấy **tag không bất biến** và một deployment production cần **manifest digest** được registry xác minh. Không dùng tag `promote02:lab` làm chuẩn production.

### 17.6. Cleanup

Vì containers chạy `--rm`, chúng tự được xóa sau command. Image `promote02:lab` vẫn còn; nếu chắc chắn đây là image do bạn tạo trong lab và không còn tham chiếu:

```bash
# Chỉ xem xét sau khi kiểm tra owner:
# docker image rm promote02:lab
```

Không dùng `docker system prune -a`, không xóa volumes/host directories của người khác để dọn một lab.

## 18. Bài thực hành B — Kiểm chứng manifest digest và mô phỏng approval

Bài này tập trung vào **bằng chứng ở registry**, không yêu cầu tự push image mới nếu bạn chưa có registry test. Có thể làm như một **bài phân tích release record** hoặc thực hành với một image của tổ chức mà bạn được phép pull.

### 18.1. Phần A: phân biệt ba loại định danh

Cho các giá trị minh họa:

```text
Git commit:       4e82b1...
Tag:              registry.example.com/shop/api:1.4.2
Index digest:     sha256:AAA... (ký hiệu, không phải SHA-256 thật)
Platform digest:  sha256:BBB... (linux/amd64, ký hiệu)
Image config ID:  sha256:CCC... (local image ID, ký hiệu)
```

Hãy xác định:

1. Trường nào dùng để chỉ source revision?
2. Trường nào là **tên có thể bị ghi đè**?
3. Trường nào dùng để pin **artifact đa nền tảng qua registry**?
4. Trường nào chỉ định image manifest cho một platform?
5. Vì sao local `.Id` của `linux/arm64` có thể khác `.Id` của `linux/amd64`?

**Kết luận mong đợi:** `Git commit` không tự là image digest; tag là tên tham chiếu; index digest pin artifact multi-platform; platform manifest/config có danh tính riêng.

### 18.2. Phần B: quan sát một repository được phép truy cập

**Chỉ thực hiện** khi bạn có quyền xem một repository test chứa image hợp lệ:

```bash
# Đặt source ref thực, không dùng repo/digest placeholders của tài liệu.
SOURCE_REF='registry.example.com/shop/api:1.4.2'

docker buildx imagetools inspect "$SOURCE_REF"
```

Đọc `Digest`, `MediaType`, `Manifests`/platform list tùy CLI output. Sau đó thay `VERIFIED_DIGEST` bằng digest thật và inspect theo digest:

```bash
PINNED_REF='registry.example.com/shop/api@sha256:VERIFIED_DIGEST'
docker buildx imagetools inspect "$PINNED_REF"
```

Nếu index digest không có platform cần cho production, **không approve** release ấy cho platform đó; phải xây và kiểm thử candidate mới trong trusted CI. Nếu registry auth không đủ, **không mở rộng** quyền admin để chỉ xem một manifest.

### 18.3. Phần C: kiểm tra digest source/destination

Giả sử deployment copy image sang một registry khác:

```text
SOURCE: registry.build.example.com/shop/api@sha256:AAA
TARGET: registry.prod.example.com/shop/api@sha256:???
```

Một báo cáo tối thiểu cần:

| Bằng chứng | Kết quả cần xác nhận |
| --- | --- |
| Source digest/media type | Đúng subject được build/test |
| Destination digest/media type | Có object tương ứng và pull được |
| Platform list | `amd64`/`arm64` không bị rơi mất |
| Signature/provenance/SBOM | Verify được trên subject theo policy |
| Copy method | Không rebuild, không silently rewrite runtime code |
| Release mapping | Source digest ↔ destination digest được lưu |
| Approval | Chỉ cho production triển khai digest đã verify |

Nếu target digest khác, hãy đặt câu hỏi: copy tool có convert media type/manifest/index hay mất attestations không? Có bằng chứng bitwise/equivalence verification không? Một kết quả `docker tag` thành công **không đủ** để kết luận multi-platform index đã được copy đúng.

### 18.4. Phần D: thử negative gate offline

Xét ba candidate:

| Candidate | Registry digest | Security/test evidence | Quyết định |
| --- | --- | --- | --- |
| A | `sha256:AAA` | Signed, scan/test pass, platforms đủ, approved | Có thể promote sau env preflight |
| B | `sha256:BBB` | Cùng tag A nhưng digest khác, chưa test | **Reject** |
| C | `sha256:CCC` | Test pass nhưng không verify được provenance/signature bắt buộc | **Reject** cho tới khi có bằng chứng phù hợp |

Các chuỗi `AAA/BBB/CCC` là ký hiệu, không phải digest hợp lệ. Đây là bài tập **quyết định và chứng minh**, không yêu cầu gọi mạng hoặc có production credentials.

## 19. Bài thực hành C — Hai Compose environments không build lại

Lab này mở rộng Lab A, vẫn dùng **image `promote02:lab` đã build một lần**. Nó cho thấy Compose có thể **tạo hai deployments từ cùng local image** mà không cần thêm `build:` vào deployment file.

### 19.1. Tạo Compose file tối giản

Trong **cùng thư mục lab** từ mục 17, tạo `compose.yaml`:

```yaml
services:
  app:
    image: ${RELEASE_IMAGE:?RELEASE_IMAGE_required}
    environment:
      APP_ENV: ${APP_ENV:?APP_ENV_required}
      PUBLIC_MESSAGE: ${PUBLIC_MESSAGE:-default}
```

Không có `build:`. File này chỉ chạy một script in text và thoát. **Không** có ports, named volumes, Docker socket hoặc host mounts.

Tạo `dev.env`:

```dotenv
RELEASE_IMAGE=promote02:lab
APP_ENV=dev
PUBLIC_MESSAGE=from-dev-config
```

Tạo `staging.env`:

```dotenv
RELEASE_IMAGE=promote02:lab
APP_ENV=staging
PUBLIC_MESSAGE=from-staging-config
```

Không đưa credentials thật vào các files này. Với production, thay `RELEASE_IMAGE` bằng **approved repo@digest**, không dùng tag local `promote02:lab`.

### 19.2. Kiểm tra effective image trước khi chạy

```bash
docker compose --project-name promote02-dev \
  --env-file dev.env -f compose.yaml config --images

docker compose --project-name promote02-staging \
  --env-file staging.env -f compose.yaml config --images
```

Cả hai output image list mong đợi đều chứa `promote02:lab`. Ở lab này, so sánh thêm local ID:

```bash
docker image inspect promote02:lab --format '{{.Id}}'
```

Không có bước build mới giữa hai môi trường. Vì tất cả chạy trên cùng daemon lab, một local image ID đủ để minh họa **dùng lại artifact**; không dùng nó để kết luận production registry đã pin digest.

### 19.3. Chạy test tasks theo config riêng

```bash
docker compose --project-name promote02-dev \
  --env-file dev.env -f compose.yaml run --rm app

docker compose --project-name promote02-staging \
  --env-file staging.env -f compose.yaml run --rm app
```

Kỳ vọng:

```text
Dev:     artifact_code=release-hello-v1; runtime_environment=dev
Staging: artifact_code=release-hello-v1; runtime_environment=staging
```

Lưu ý: service container thoát ngay vì chương trình chỉ in text; `docker compose run --rm` thích hợp hơn `up -d` cho loại demo one-shot này. **Không tự suy** ứng dụng production chạy lâu cũng nên triển khai bằng `run` — cần service lifecycle/healthcheck riêng.

### 19.4. Những gì lab này chứng minh — và chưa chứng minh

Lab chứng minh:

- Cùng một image local được dùng trong hai Compose project.
- Cấu hình runtime khác nhau **không đòi rebuild**.
- Compose deployment YAML không cần có `build:`.
- Các container instances có ID khác nhưng cùng image local ID.

Lab **chưa chứng minh**:

- Registry manifest digest không đổi trên remote hosts.
- Build provenance/signature được verify hoặc có SBOM.
- Các backend khác nhau có cùng application data.
- Production deployment không có privilege/security drift.
- Rollback sau DB migration sẽ an toàn.

Để áp dụng cho production, thay local tag bằng registry `repo@digest`, thêm release gates, security controls, backup, healthchecks và rollback runbook.

### 19.5. Dọn lab có chủ đích

Với `run --rm`, containers của từng lệnh được xóa sau khi thoát. Bạn có thể giữ `compose.yaml` và env files làm ví dụ. Nếu có resources còn lại, chỉ xóa chúng sau khi `docker context show`, `docker compose ... ps -a` và kiểm tra labels/owner; **không** dùng `docker compose down -v` hoặc global prune cho một bài lab không có stateful volumes.

## 20. Blueprint CI/CD: build một lần và áp release gates

Một pipeline đủ tin cậy tách **build job** với **promotion/deployment jobs**. Quan trọng hơn tên CI provider là **flow của input/output** và **điều kiện phải đúng trước khi promote**.

### 20.1. Mẫu stages

```mermaid
flowchart TD
  SRC["Merge được review<br/>Git SHA cố định"] --> BUILD["Trusted Buildx job<br/>push candidate"]
  BUILD --> DIG["Registry digest + platforms<br/>release candidate record"]
  DIG --> SCAN["SBOM + provenance + signatures<br/>scan + verify"]
  SCAN --> TEST["Deploy TEST/STAGING<br/>by digest; run tests"]
  TEST --> GATE{"Policy + human approval<br/>đã pass?"}
  GATE -- "Không" --> REJ["Reject; tạo candidate mới<br/>nếu cần sửa artifact"]
  GATE -- "Có" --> PROM["Promote approved digest<br/>không build lại"]
  PROM --> PROD["PROD rollout + canary<br/>và app-level verification"]
  PROD --> MON{"SLO, data, security pass?"}
  MON -- "Có" --> DONE["Record deployed digest + audit"]
  MON -- "Không" --> IR["Rollback/forward fix/recovery<br/>theo runbook có backup"]
```

### 20.2. Phân tách jobs bằng hợp đồng đầu vào/đầu ra

| Job | Đầu vào | Đầu ra bắt buộc |
| --- | --- | --- |
| `build` | Reviewed Git SHA, Dockerfile, lockfiles, trusted builder | Candidate registry ref và manifest/index digest |
| `verify` | Candidate digest + trust policy | Scan, SBOM, provenance/signature results, platform checks |
| `test-staging` | **Candidate repo@digest** + staging config revision | Test report có image digest, environment và results |
| `approve` | Release record + gates + change window | Approved immutable release ID/digest |
| `promote` | Approved digest và source/destination registries | Verified destination ref/digest (nếu có copy) |
| `deploy-prod` | Approved repo@digest + prod config revision | Deploy/change event + actual running image evidence |
| `verify-prod` | Running digest + SLO/DB safety checks | Go/no-go, canary progression hoặc rollback decision |
| `archive` | Release record, logs và metadata đã redacted | Retained artifacts + rollback/DR traceability |

**Invariant phải giữ:** Các jobs `test-staging`, `promote`, `deploy-prod` **không gọi `docker build` cho chính artifact đó**. Nếu kết quả signature/scan fail, release bị chặn; nếu sửa source/build input thì bắt đầu lại ở `build` và có **digest mới**.

### 20.3. Pseudocode policy gate

Đây là **logic mô tả**, không phải file workflow có thể chạy trực tiếp:

```text
INPUT: release_record, target_environment

assert release_record.git_sha is reviewed
assert release_record.image_ref contains @sha256:
assert registry_lookup(release_record.image_ref) matches recorded digest
assert all required platforms are available
assert signature/trust identity verification passes
assert provenance subject == candidate digest
assert SBOM/scan policy passes or exception is valid
assert tests ran against the candidate digest
assert destination digest mapping is verified when copied
assert target_environment is approved and config revision is reviewed
assert database compatibility, backup and rollback preflight pass

ALLOW deployment of exactly approved image reference.
DENY arbitrary tag/rebuild/unknown digest.
```

Trong hệ thống thực, policy enforcement cần thiết kế xác thực identities, chống TOCTOU/tag races, logging, timeouts, retry và fail-closed phù hợp. Các phép so sánh là **minh họa invariant**, không nên dùng `grep sha256` rồi coi một pipeline đã đủ an toàn.

### 20.4. Build lại chỉ khi tạo một release mới

Có thể cần rebuild vì:

- Security patch mới hoặc cập nhật base image.
- Code hotfix sau deploy.
- Thêm target architecture hoặc fix ABI.
- Cần sửa Dockerfile/copy file mode/entrypoint.
- Toolchain có lỗi supply chain, candidate cũ bị revoke.

Khi đó tạo **new release candidate**, new digest, new provenance, scan/tests/approval. Không ghi đè tag/digest đã approved cũ để khiến audit trail không thể phân biệt trước và sau.

## 21. Những tình huống thực tế khi release drift hoặc recovery thất bại

### 21.1. Case A — Cùng tag `v2.5`, staging và production dùng hai digests

**Hiện tượng:** Staging pass, production lỗi ngay khi deploy, cả hai đều ghi `api:v2.5`.

**Nguyên nhân có thể:** Tag `v2.5` đã bị ghi đè giữa hai thời điểm pull, hoặc hai registries có manifests khác nhau. **Cách xử lý:** Đọc actual `repo@digest` tại cả hai nơi, so release record/registry audit. Nếu khác, không kết luận lỗi nằm ở config/DB trước khi làm rõ artifact identity.

**Sửa thiết kế:** Tag immutable nếu registry hỗ trợ và deploy theo digest. Nếu digest production chưa được test/approve, dừng promotion và đưa candidate trở lại gates.

### 21.2. Case B — CI build lần hai trong production từ cùng Git commit

**Hiện tượng:** Pipeline có stage `deploy_prod` chạy `docker build` và `docker push` lại từ commit đã test ở staging. Image ID/digest thay đổi.

**Nguyên nhân:** Build inputs như base tag, dependency repository, timestamps, toolchain hoặc platform khác. **Cách sửa:** Tách build job khỏi deploy job, ghi approved digest sau push, production chỉ `pull repo@digest`. Nếu muốn kiểm tra reproducibility, làm trong **job audit độc lập**, không dùng output audit rebuild thay candidate đã duyệt.

### 21.3. Case C — `:latest` làm hai hosts chạy code khác nhau

**Hiện tượng:** Docker daemon A pull `:latest` sáng nay, daemon B pull lại chiều nay; tag đã đổi. Một host còn image cache cũ, một host có image mới.

**Giải thích:** Tag được resolve/pull theo thời điểm và cache policies. `docker run ...:latest` không tự bảo đảm cùng bytes mọi nơi. Dùng explicit `repo@sha256:...`, kiểm registry/index/platform và deploy evidence. Không chữa bằng `docker image prune -a` trên production; đó là lệnh destructive và không tạo artifact assurance.

### 21.4. Case D — Host amd64 chạy được, host arm64 báo `no matching manifest`

**Hiện tượng:** Release index chỉ có `linux/amd64`, nhưng worker production dùng `linux/arm64`.

**Cách xử lý:** Kiểm `docker buildx imagetools inspect repo@digest` và matrix đã test. Phát hành **new multi-platform candidate** trong CI, ký/scan/test lại. Không tự build architecture khác trên arm64 production host rồi dùng cùng tag để bỏ qua approval.

### 21.5. Case E — Mirror registry có cùng tag, digest khác

**Hiện tượng:** Source `api:1.4.2` có index digest A, target `api:1.4.2` có digest B sau copy. Một người nói “đó vẫn là cùng image vì tên giống”.

**Cách điều tra:** Kiểm media type/index/platforms, copy tool có convert/recompress/single-platform pull/push không, signatures/SBOM có còn không, layers/config có tương đương theo policy. Đưa **mapping nguồn → đích** vào release record và yêu cầu approval đối với target digest. Không tự lấy chữ ký của A làm chữ ký của B.

### 21.6. Case F — Production pull bị `manifest unknown`

**Hiện tượng:** Triển khai lại approved digest A sau hai tháng nhưng registry không còn manifest vì retention/cleanup.

**Không nên:** Build lại A từ Git và gọi đó là “rollback về bản cũ”, rồi deploy mà không test. **Nên:** Kiểm mirror/backups/artifact retention, restore đúng digest/platform nếu có. Nếu không còn artifact được verify, tạo release mới qua CI và ghi nhận hạn chế recovery. Cập nhật registry retention để không lặp lại.

### 21.7. Case G — `unauthorized` khi pull private image

**Hiện tượng:** Production host/Swarm worker không pull được digest dù manifest vẫn có trên registry.

**Nguyên nhân:** Credential hết hạn, scope không cho `pull`, repository access policy, registry TLS/CA khác, network firewall. **Giải pháp:** Sửa đúng machine identity/least-privilege pull access, không chạy `docker login` bằng tài khoản cá nhân privileged trong production scripts hoặc mở registry vô xác thực.

### 21.8. Case H — Image đã approve nhưng signature không verify ở registry đích

**Hiện tượng:** Registry transfer làm manifest digest đổi hoặc không copy OCI referrers, verify chữ ký báo không tìm thấy subject.

**Cách xử lý:** Xác minh source/destination media types/digests, phương thức copy, OCI artifacts/attestations. Bổ sung verify/attestation hoặc ký destination subject theo trusted promotion authority khi policy cho phép. Không tắt signature verification vì deadline.

### 21.9. Case I — Staging pass nhưng production secret sai

**Hiện tượng:** Cùng digest nhưng production API trả 401 khi gọi DB/third-party. Staging dùng secret khác.

**Phân tích:** Đây là **runtime secret/config/IAM drift**, không phải bằng chứng phải rebuild image. Kiểm secret issuer/version, DB role, endpoint, TLS trust, token expiration và app config paths. Không in secret ra logs để so sánh; dùng metadata/fingerprint được phép và rotate theo policy.

### 21.10. Case J — Rollback image sau DB migration thất bại

**Hiện tượng:** B nâng schema lên version 11; deploy A trở lại nhưng A chỉ tương thích version 10.

**Giải pháp:** Kiểm compatibility matrix trước rollout, dùng expand–contract migration, có backup/PITR, cân nhắc forward fix thay vì restore phá dữ liệu hợp lệ. Không chạy database restore chỉ để phù hợp image cũ nếu có transactions mới cần giữ.

### 21.11. Case K — Một thay đổi feature flag gây bug dù digest không đổi

**Hiện tượng:** Image A không đổi nhưng production bật feature flag mà staging chưa test.

**Phân tích:** Cùng digest **không chứng minh** runtime behavior giống nhau. Flag rollout là một release/config change có gates, audit và negative tests riêng. Rollback config có thể là giải pháp đúng hơn rollback image. Không giấu config change bằng cách ghi “code không đổi nên không có release”.

### 21.12. Case L — Compose chạy build lại vì có `build:` trong override

**Hiện tượng:** Base Compose file chỉ dùng `image: repo@digest`, nhưng override hoặc script có `build:` và chạy `docker compose up --build`.

**Phân tích:** Effective Compose model khác file gốc; pipeline đã vi phạm invariant build-once. Kiểm toàn bộ `-f` files/variables qua `docker compose config` trong môi trường được phép; dùng deployment-only manifests, kiểm `config --images` và `up --no-build`. Không chỉ grep một YAML rồi kết luận an toàn.

### 21.13. Case M — Swarm `service ps` có cả tasks cũ/mới

**Hiện tượng:** Desired service digest B nhưng trong lúc rolling update một số requests vẫn đến task image A.

**Giải thích:** Rollout chưa hội tụ hoặc service update bị pause/rollback. `service inspect` cho biết desired image, không chứng minh tất cả active task đã B. Đọc `service ps --no-trunc`, task errors và inspect workers thực, kiểm canary/compatibility. Không kết luận production “chạy đúng B” chỉ từ một dòng spec.

### 21.14. Case N — Image thay nhưng Docker Desktop/remote host dùng volume khác

**Hiện tượng:** Staging lên image mới thành công; production báo dữ liệu “mất” sau redeploy.

**Nguyên nhân có thể:** Compose project name, volume name, bind source/remote host/Swarm node thay đổi; app khởi tạo state rỗng. Image digest không chứa database data. Kiểm `.Mounts`, volume identity, DB migration/backup; **không `down -v`, `volume prune` hoặc xóa old volume** trước khi xác minh.

### 21.15. Case O — Previous release đã có CVE nghiêm trọng

**Hiện tượng:** Canary B lỗi và muốn rollback A, nhưng A vừa được xác định là không an toàn theo vulnerability policy.

**Cách quyết định:** Kết hợp incident severity, exploitability, mitigation, data compatibility và business continuity. Có thể cần forward fix hoặc hotpatch qua **new build/new digest** và gates khẩn; không mặc định deploy A chỉ vì có `previous-approved` record. Risk acceptance/exception cần owner và audit.

### 21.16. Case P — Image đã được ký nhưng nguồn không đáng tin

**Hiện tượng:** Image digest A có signature, nhưng signer là một local developer key không thuộc trust policy hoặc provenance không liên kết trusted CI.

**Phân tích:** Chữ ký chỉ hữu ích khi đã xác minh **ai ký, key/identity có được tin không, signature subject là đúng digest và chính sách nào cho phép**. Không coi “có chữ ký” đồng nghĩa “được phép production”. Cần trusted builder identity và release approval.

### 21.17. Case Q — `docker save` archive dùng trong air-gap không còn provenance

**Hiện tượng:** Offline host nạp image tar, nhưng không chứng minh được index digest/attestations của registry ban đầu.

**Giải pháp:** Thiết kế export/import **OCI artifact bundle hoặc kiểm toán bổ sung** bao gồm checksums, manifests/platforms, provenance/signatures và verify sau import. Nếu đích là private registry nội bộ, verify `repo@digest` ở đó. Không tuyên bố “đã promote đúng image” chỉ dựa vào một archive filename.

### 21.18. Case R — Docker Engine image pull thành công nhưng app không khởi động

**Hiện tượng:** Manifest digest đúng nhưng app crash ở startup với `permission denied`, `exec format error` hoặc thiếu required config.

**Phân tích:** Artifact identity đã đúng, nhưng image có thể không tương thích **runtime UID/GID, architecture, volume mounts, read-only rootfs, host LSM hoặc secrets**. Kiểm `.Config.Image`, local image platform, `.Mounts`, user/capabilities, logs và Dockerfile build context. Không rebuild image ở production; sửa config hợp lệ hoặc phát hành candidate mới qua CI nếu bug nằm trong image.

## 22. Bảng chẩn đoán nhanh khi promote/rollback

| Triệu chứng | Kiểm tra ưu tiên | Hướng xử lý |
| --- | --- | --- |
| `latest` chạy code khác giữa hosts | Registry tag→digest tại từng thời điểm | Pin release theo digest |
| Cùng commit nhưng digest khác | Base/deps/args/platform/builder differences | Không rebuild per-env; capture original candidate |
| Digest không tìm thấy | Registry retention, correct repo, permissions | Mirror/restore artifact; không giả lập cùng tag |
| Pull bị 401/403 | Identity/scope/token/TLS policy | Scoped read credentials, rotate/revoke |
| Không có manifest cho arm64 | Image index/platform list | New candidate multi-platform đã test |
| Destination digest khác source | Manifest rewrite/recompression/copy behavior | Verify mapping and attestations |
| Signature verify fail | Trust root, subject digest, copied refs | Reject/repair trusted evidence |
| SBOM không có | Builder/registry attestation support | Bổ sung artifact evidence/gate |
| Compose lại build | `build:`/`up --build`/overrides | Deployment-only manifest + `--no-build` |
| Compose image không đúng | Interpolation/`--env-file`/project configs | `config --images` và release ref check |
| Swarm tasks chạy versions trộn | Rolling update state, task errors | `service ps`/worker inspect |
| Service Running nhưng API lỗi | Secrets/DB/mounts/health/application | Business smoke + env parity checks |
| Prod lỗi chỉ sau migration | DB schema/version | Compatibility/backup/forward fix |
| Rollback A không pull được | Registry GC/retention | Artifact retention/mirror/DR procedure |
| Config rollback đủ sửa lỗi | Feature flags/environment vars | Rollback config, không rebuild code |
| Old image còn CVE nghiêm trọng | Security exception policy | Risk review/new approved candidate |
| DR host platform khác | Index/platform/backend compatibility | Test multi-arch DR trước sự cố |
| Stage pass nhưng prod data rỗng | Volume source/project/remote node | Inspect storage identity, không prune |
| Release record ghi digest A nhưng app chạy B | Runtime deployment drift | Reconcile desired/actual + policy enforcement |
| Git commit đúng, image không đúng | Unauthorized rebuild/tag overwrite | Audit CI/registry release provenance |

### 22.1. Trình tự chỉ đọc trước khi thay đổi

```bash
# 1. Xác định đúng Docker Engine/context.
docker context show
docker version

# 2. Kiểm release ref trong Compose model.
docker compose --env-file staging.env -f compose.yaml config --images

# 3. Kiểm tra release manifest ở registry nếu được phép.
docker buildx imagetools inspect REPOSITORY_AT_DIGEST

# 4. Nếu có container cụ thể:
docker container inspect CONTAINER_ID \
  --format 'Declared={{.Config.Image}} LocalID={{.Image}}'
```

`REPOSITORY_AT_DIGEST` và `CONTAINER_ID` là placeholders. Nếu `docker compose ... config --images` cần credentials từ env-file, không đăng nguyên env-file/config output lên public issue. Với Swarm, dùng `service inspect/ps` và node-specific inspect thay vì giả định manager có toàn bộ worker containers.

### 22.2. Sơ đồ quyết định

```mermaid
flowchart TD
  A["Deploy/rollback khác mong đợi"] --> B{"Image digest đang chạy<br/>có đúng release record?"}
  B -- "Không" --> C["Tag drift / wrong registry / wrong config<br/>hoặc rollout chưa hội tụ"]
  B -- "Có" --> D{"Có đủ matching<br/>platform/manifest không?"}
  D -- "Không" --> E["New candidate multi-platform từ CI"]
  D -- "Có" --> F{"Image đã verify<br/>supply-chain evidence?"}
  F -- "Không" --> G["Stop promotion, kiểm provenance/signature/SBOM"]
  F -- "Có" --> H{"Runtime config + data<br/>có tương thích?"}
  H -- "Không" --> I["Secrets, DB schema, volume,<br/>env parity/feature flags"]
  H -- "Có" --> J["Health/business smoke, SLO,<br/>security negative tests"]
  C --> K["Khắc phục đúng tầng,<br/>không rebuild tùy tiện"]
  E --> K
  G --> K
  I --> K
  J --> L["Đối chiếu actual state và audit"]
```

## 23. Runbook triển khai một approved image từ staging lên production

Đây là **quy trình vận hành tổng quát**, không phải script thực thi trực tiếp. Những bước thay đổi production phải tuân theo owner, maintenance window, release approval và quy trình xử lý sự cố của tổ chức.

### 23.1. Preflight: artifact và các phụ thuộc

1. **Xác định release owner và mục tiêu:** Phạm vi dịch vụ, môi trường, service SLO, rollout strategy.
2. **Chốt release ID:** Git SHA đã review, image repository@digest, platforms, CI run.
3. **Xác minh registry:** Manifest/index có thể pull, không tag drift, mirror/retention hợp lệ.
4. **Xác minh supply chain:** Signature identity, provenance/SBOM, scan policy/exceptions còn hợp lệ.
5. **Xác minh test evidence:** Các tests đã chạy **trên chính digest**; staging đã ghi nhận image ref đang dùng.
6. **Xác minh config:** Deployment config revision, secret references, DB endpoints, network, resource limits, user/mount policies.
7. **Xác minh DB schema:** Compatibility A/B, migration sequence, backup/PITR, rollback/forward-fix decision tree.
8. **Kiểm tra platform:** CPU architecture, base image/ABI, daemon/security policies/volume drivers.
9. **Xác định previous-approved artifact:** Repo@digest cũ vẫn pull được và đủ bằng chứng trust.
10. **Có rollback/data recovery owner:** Khi nào rollback/stop rollout, điều kiện go/no-go rõ ràng.

Nếu một điều kiện bắt buộc chưa đạt, chọn **hold release**, không rebuild bất chợt ở production để tìm cách lách gate.

### 23.2. Thao tác triển khai có kiểm soát

```text
Trusted deployer nhận approved release record
    ↓
Render deployment spec với exact repo@digest + config revision
    ↓
Validate image references và security/IAM policies
    ↓
Pull/resolution từ registry được phép
    ↓
Canary/rolling/blue-green (tùy platform)
    ↓
Theo dõi actual task/container image references
    ↓
Smoke + business read/write + security negative tests
    ↓
Approve tiếp tục rollout hoặc dùng rollback/forward-fix plan
```

Với Compose cần đảm bảo không có build stage trong deployment manifest và dùng `--no-build`. Với Swarm phải xem rolling tasks và platform placement. Với multi-node, kiểm registry credentials trên workers và volume/shared storage access, không chỉ manager có pull quyền.

### 23.3. Xác minh sau deploy

| Kiểm chứng | Tiêu chí PASS |
| --- | --- |
| Image identity | Desired/actual runtime tương ứng approved digest và platform |
| Config identity | Production config revision đúng, không chứa test credentials |
| Secret delivery | Đúng secret provider/version, không in plaintext |
| Startup | App đã start và healthcheck đạt |
| Readiness | Endpoint có thể phục vụ request thật theo role |
| Business smoke | Test workflow tối thiểu có dữ liệu giả/được phép |
| Database | Schema/replication/read-write consistency phù hợp |
| Volumes | Data source đúng, không tạo nhầm empty volume |
| Security | Không bật privileged, mở Docker socket hoặc debug endpoints |
| Observability | Error rate/latency/resource saturation/logging ổn |
| Rollout | Không còn stale tasks nếu rollout mong đợi đã hội tụ |
| Recovery | Previous digest/backup/rollback path còn dùng được |
| Audit | Ghi release ID/digest/config version/approver/timestamp |

Một container `Up` với digest đúng **chưa đủ PASS** nếu database đã bootstrap volume rỗng hoặc production secrets sai.

### 23.4. Stop conditions và rollback decision

Dừng rollout nếu:

- Runtime image reference không khớp approved digest.
- Signature/provenance verification bắt buộc thất bại.
- Migration/compatibility preflight không đạt.
- Canary vượt ngưỡng error/SLO hoặc business invariants sai.
- Mất quyền truy cập volume/dataset, dữ liệu phân kỳ hoặc có dual-writer.
- Có credential exposure hoặc policy bypass.

Sau khi dừng, quyết định:

```text
Lỗi code mới, DB/config tương thích A?      → rollback image/traffic có thể phù hợp
Lỗi config/feature flag đơn độc?             → rollback config có thể đủ
DB migration không tương thích A?           → forward fix hoặc recovery được duyệt
Data corruption / lost commits?              → incident + DB/backup-specific recovery
Artifact không verify/pull được?            → restore trusted image hoặc new candidate
```

**Không tự restore database cũ** như bước rollback image thông thường. Database restore có thể xóa các writes hợp lệ kể từ backup và đòi quy trình incident riêng.

### 23.5. Release evidence và quan sát dài hạn

Sau deployment, lưu:

- Exact source/destination `repository@digest`.
- Environment + config revision + secret reference versions (không plaintext).
- Các platform-specific manifests thực sự được chạy nếu multi-arch.
- CI/test/provenance/signature/scan records được policy xác nhận.
- Thời điểm rollout/canary/traffic switch, owner và quyết định.
- Database migration schema version, backup checkpoint.
- Post-deploy metrics và incident/rollback events.

Khi audit hỏi “phiên bản production ngày hôm đó là gì?”, có thể trả lời bằng **digest + config/data context**, không chỉ “tag `stable`”.

## 24. Bài tập vận dụng và tự đánh giá

### Bài tập A — Vì sao cùng Git commit nhưng hai images khác nhau?

Hai jobs dùng Git SHA giống nhau:

```text
staging build:    FROM node:22-alpine, npm install, TAG=1.2.3
production build: FROM node:22-alpine, npm install, TAG=1.2.3
```

Tại sao registry digests có thể khác? Nêu ít nhất sáu đầu vào build có thể thay đổi. Đề xuất quy trình để **không cần build lại** trong production và lưu evidence CI theo digest.

### Bài tập B — Tag có thể thay đổi còn digest thì sao?

Ngày 1: `registry.example.com/api:stable → sha256:AAA`. Ngày 2 tag được cập nhật sang `sha256:BBB`. Một production worker vẫn có image cache A.

1. `:stable` có phải định danh bất biến không?
2. `repo@sha256:AAA` còn trỏ B sau thay tag không?
3. Điều gì xảy ra nếu registry đã xóa manifest A?
4. Release record nên lưu trường nào và vì sao?

Các chữ `AAA/BBB` là ký hiệu, không phải digest chạy được.

### Bài tập C — Phân biệt ba hashes

Một CLI trả:

```text
Source commit:    2a07f...
Registry digest:  sha256:<manifest-or-index>
Image inspect ID: sha256:<local-config>
```

Hãy mô tả ý nghĩa và điều gì được xác minh bởi mỗi giá trị. Vì sao không nên sao chép `.Id` từ amd64 host vào Compose `image: repo@sha256:...`?

### Bài tập D — Multi-platform promotion

Một release chứa `linux/amd64` và `linux/arm64` trong cùng index digest. Staging chạy amd64, production chạy arm64.

1. Hai containers có thể có local image IDs bằng nhau không?
2. Dùng lệnh nào xem platform list?
3. Cần test platform-specific binary/native modules thế nào?
4. Nếu production thiếu manifest arm64, có được build trực tiếp trên production rồi dùng tag cũ không?
5. Source/destination registries phải giữ những metadata nào khi copy?

### Bài tập E — Biến `APP_ENV` có nên đưa vào build?

Một Dockerfile có:

```dockerfile
ARG APP_ENV
RUN cp "/app/config-${APP_ENV}.json" /app/config.json
```

Pipeline build `APP_ENV=staging` và `APP_ENV=production` riêng. Hãy chỉ ra vi phạm build-once. Thiết kế thay thế dùng runtime environment/config file/secret manager trong khi giữ một image digest.

### Bài tập F — Compose chỉ được phép pull release đã duyệt

Thiết kế `compose.yaml` với `image: ${RELEASE_IMAGE:?}` không có `build:`. Nêu:

1. Lệnh kiểm tra effective image list.
2. Lệnh pull theo digest và chạy `--no-build`.
3. Cách xem image reference/container runtime sau deploy.
4. Vì sao tên project và volumes phải được quản lý độc lập với image?
5. Vì sao `docker compose config` đầy đủ có thể chứa dữ liệu nhạy cảm?

### Bài tập G — Docker Stack khác Compose ở đâu?

Team dùng một Compose file có nhiều keys mới và chạy `docker stack deploy`. Một vài keys bị bỏ qua, deployment vẫn tạo tasks.

Phân biệt `docker compose up` và `docker stack deploy`, kiểm `service inspect`, image digest, rolling update flags, secrets và volume source trên workers. Vì sao chỉ thấy `service ls` có replica count đúng không đủ?

### Bài tập H — Chữ ký và SBOM bảo đảm điều gì?

Một image có manifest digest A, SBOM và signature từ một signer không tin cậy.

- Digest xác minh loại đối tượng nào?
- SBOM có tự chứng minh không có CVE không?
- Signature có ý nghĩa nếu signer identity không thuộc trust root không?
- Có cần kiểm provenance subject/source revision không?
- Nếu copy image khiến destination digest khác A, cần làm gì với chữ ký và release record?

### Bài tập I — Chuyển registry, digest bị đổi

Image index ở registry build có digest A. Sau khi copy sang prod registry, tool chuyển media type và target digest là B. Release policy yêu cầu “cùng artifact được staging kiểm thử”.

Hãy nêu cách chứng minh hoặc bác bỏ sự tương đương: image manifests/config/layers/platforms, referrers, signatures, source/destination mapping và policy approval. Khi nào phải coi B là **một artifact mới cần test/approve**?

### Bài tập J — Rollback sau destructive database migration

Bản B đổi DB schema 10 sang 11 bằng cách xóa cột mà bản A vẫn cần. Canary B fail, operator muốn rollback A bằng digest cũ.

1. Vì sao rollback image A không tự khôi phục schema 10?
2. Nếu có transactions mới ở schema 11, restore backup schema 10 có nguy cơ gì?
3. Expand–migrate–contract giúp tránh trường hợp nào?
4. Khi nào cần forward fix, manual reconciliation hoặc database PITR?

### Bài tập K — Recovery khi registry không còn artifact

Một Docker host production mất disk. Release record còn `repo@sha256:AAA` nhưng registry GC đã xóa manifest/layers A; Git repository còn source.

Hãy xác định các thiếu sót của retention/DR. Lập thứ tự kiểm registry mirror/backup, verify artifact, chọn recovery image/platform và lập release candidate mới khi artifact cũ không còn. Vì sao rebuild lại Git source mà chưa test không tương đương khôi phục image A?

### Bài tập L — Một image, hai cấu hình, khác behavior

Staging và production có cùng digest A. Staging bật `FEATURE_CHECKOUT_V2=false`, production bật `true`; production lỗi payment.

Phân biệt image drift với config drift. Đề xuất policy cho feature-flag rollout, staging parity, canary và rollback config. Vì sao giữ image digest không đổi vẫn cần integration/security tests?

### Bài tập M — Swarm rolling update

Service `shop_api` có 3 replicas. Trong lúc update B, `docker service inspect` cho digest B, nhưng `service ps` hiển thị tasks từ cả A và B.

Hãy giải thích desired state vs actual tasks, cách kiểm chứng image trên mỗi worker và điều kiện rolling update/rollback. Vì sao DB/API backward compatibility cần thiết khi hai versions cùng hoạt động?

### Bài tập N — Đọc một release record

Release record chứa:

```text
Release ID: rel-104
Git SHA:    7f2c...
Image:      registry.example.com/app/api@sha256:<approved-index-digest>
Platforms:  linux/amd64, linux/arm64
Tests:      staging amd64 PASS
SBOM:       PASS
Signature:  PASS
Prod host:  linux/arm64
DB schema:  prod=12, app supports=11..13
```

Hãy xác định còn thiếu bằng chứng nào trước khi approve cho production arm64. Vì sao một test staging amd64 không tự chứng minh native module/behavior arm64 đã đúng? Cần kiểm tra signature identity/actual digest và môi trường config gì nữa?

### Bài tập O — Registry credentials trong deployment

CI build có quyền push image; production runtime được phép pull. Một operator muốn đưa cùng registry admin token vào cả hai nơi cho đơn giản.

Phân tích least privilege, rotation, blast radius và audit. Thiết kế machine identities riêng cho CI builder, artifact promoter và production puller; nếu dùng Swarm, cần kiểm tra cơ chế phân phối registry auth tới workers và chính sách secret handling.

### Bài tập P — Viết runbook cho production incident

Production API sau deploy digest B trả 500 nhiều hơn bình thường. B được build một lần và staging pass. Hãy đề xuất ít nhất mười bước:

1. Xác định digest B thực đang chạy và platform.
2. Quan sát service/container rollout state.
3. Kiểm config/secrets/endpoints.
4. Kiểm business tests và error metrics.
5. Kiểm DB migration/schema và latest valid transactions.
6. Kiểm volumes và storage identity.
7. Quyết định rollback image/traffic/config hay forward fix.
8. Xác minh previous-approved digest còn pull được.
9. Xem data backup và compatibility trước rollback.
10. Thực hiện change có kiểm soát.
11. Kiểm chứng positive/negative tests sau thay đổi.
12. Ghi audit/postmortem và release record.

Vì sao không được chạy `docker build` ngay trên production host để “sửa nhanh một dòng rồi cùng tag”?

### Bài tập Q — Phân loại nhận định đúng/sai

| Nhận định | Đánh giá |
| --- | --- |
| “Hai lần build từ cùng Git commit bắt buộc có cùng image digest.” | **Sai** |
| “Tag `latest` là một định danh image bất biến.” | **Sai** |
| “Reference repo@digest tránh việc tag move làm đổi artifact được chọn.” | **Đúng** |
| “Image ID của một local platform luôn bằng registry index digest.” | **Sai** |
| “Multi-platform index có thể dẫn tới các platform-specific images khác nhau.” | **Đúng** |
| “Build-once loại bỏ nhu cầu scan, ký, test và approval.” | **Sai** |
| “Build reproducibility và build-once là hai kiểm soát bổ trợ.” | **Đúng** |
| “Cùng image digest đồng nghĩa ba môi trường có cùng DB data và secrets.” | **Sai** |
| “Runtime config có thể khác mà image digest vẫn giữ nguyên.” | **Đúng** |
| “Copy sang registry khác luôn giữ nguyên index digest và attestations.” | **Sai** |
| “Chữ ký nguồn A tự xác nhận một manifest đích B với digest khác.” | **Sai** |
| “`docker compose up --no-build` có thể là một guardrail tránh build ngoài ý muốn.” | **Đúng** |
| “`docker compose up` tự điều phối Swarm tasks khắp các worker nodes.” | **Sai** |
| “Swarm service spec có thể đúng digest mới trong khi tasks còn dùng bản cũ.” | **Đúng** |
| “Rollback image tự hoàn tác database migration và các giao dịch đã ghi.” | **Sai** |
| “Registry retention/mirror quan trọng cho rollback/DR dù digest bất biến.” | **Đúng** |
| “Một CVE có thể được phát hiện sau release mà không cần digest đổi.” | **Đúng** |
| “`docker image save` một platform tự bảo toàn mọi multi-arch attestation.” | **Sai** |
| “Vulnerability scan PASS đảm bảo image không có rủi ro bảo mật nào.” | **Sai** |
| “Promotion nên lưu release record liên kết image, config, data compatibility và audit.” | **Đúng** |

### Rubric tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Artifact identity | Phân biệt tag, image ID, manifest/index digest, platform |
| Build once | Không rebuild trong staging/prod, release candidate duy nhất |
| CI/CD | Hiểu build→push→verify→test→approve→promote→deploy |
| Reproducibility | Biết pin base/deps/inputs và tách khỏi promotion identity |
| Runtime config | Không bake secret/DB endpoint riêng vào image |
| Compose | Biết dùng image theo digest và `up --no-build` |
| Swarm | Hiểu service spec vs running tasks, rolling/rollback limitations |
| Multi-arch | Kiểm index platforms và kiểm thử platform-specific runtime |
| Cross-registry | Không giả định digest/signature tự giữ sau copy |
| Security | Verify signer/provenance/SBOM/scan policy, least-privilege registry |
| Data lifecycle | Không nhầm image với volume/DB data và migrations |
| Rollback | Kiểm previous digest, compatibility, backup và approval |
| DR | Có registry mirror/retention + config/secret/data restore |
| Evidence | Release ID/digest/config version/test/approver có audit |
| Thực hành | Hoàn thành lab dùng một image local và mô phỏng registry checks |

## 25. Checklist trước, trong và sau khi promote image

### 25.1. Trước khi duyệt release candidate

| Kiểm tra | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Source | Source SHA đã được review và không dùng dirty context ngoài kiểm soát? | Commit/PR/CI record |
| Dockerfile | Base image/dependencies/downloads có pin và policy? | Dockerfile + lockfiles |
| Build system | Trusted builder, platforms, provenance đã xác định? | Builder identity + CI run |
| Artifact | Đã push và lấy registry manifest/index digest thực? | `buildx imagetools inspect`, build metadata |
| Immutable identity | Candidate digest không bị lấy từ `.Id` sai loại? | Release record có `repo@digest` |
| Tests | Kiểm thử đúng digest trên platforms cần thiết? | CI/test artifact references |
| Security | Scan/SBOM/signature/provenance verify theo policy? | Verified reports và exceptions |
| Registry | Permissions/immutability/retention đủ? | Registry ACL, retention review |
| Change | Release ID và người có quyền approve rõ? | Approval record |
| Rollback | Previous-approved artifact vẫn pull được? | Test/mirror/retention |

### 25.2. Trước khi deploy staging và production

| Kiểm tra | Yêu cầu |
| --- | --- |
| Exact ref | `RELEASE_IMAGE=repository@sha256:<approved-digest>` |
| Correct registry | Environment truy cập đúng destination repo/digest |
| Platform | Index chứa matching runtime platform |
| No rebuild | Deployment stage không chạy `docker build`, không `up --build` |
| Compose/Stack | Đã xem effective service image ref và compatibility flags |
| Environment config | Config revision, feature flags, endpoints được review |
| Secrets | Lấy từ đúng issuer, không lộ trong env/log/manifest |
| Database | Schema compatibility và data migration policy đã rõ |
| Storage | Volume/source thuộc đúng environment, có backup |
| Security | Non-root, socket access, capabilities, ingress/IAM đúng policy |
| Release strategy | Canary/rolling/blue-green và stop thresholds đã chọn |
| Operations | Có owner, change window, monitoring, rollback/DR plan |

### 25.3. Sau khi deploy

| Kiểm tra | Tiêu chí PASS |
| --- | --- |
| Actual image | Running containers/tasks tương ứng exact approved digest |
| Version spread | Nếu rollout kết thúc, không còn unwanted old tasks |
| Health | Startup/readiness và business smoke đều đạt |
| Data | DB read/write, schema, volumes, message contracts tương thích |
| Metrics | Error rate/latency/queue lag/resource usage trong SLO |
| Negative tests | Không mở thêm admin/debug routes hoặc leak secrets |
| Audit | Ghi digest, config revision, approver, time và outcomes |
| Recovery | Old digest và database backups tiếp tục available |

### 25.4. Cảnh báo những thao tác không nên dùng để chữa release drift

Các thao tác sau có thể có vai trò trong một workflow khác, nhưng **không phải cách bảo đảm cùng image**:

```text
docker build trên production mỗi lần deploy
docker compose up --build trong promotion job
docker commit container đang chạy rồi dùng như release chính thức
docker exec apt-get install / npm install để vá container production
docker tag ...:latest rồi coi đó là bằng chứng artifact identity
docker image prune -a để "đồng bộ" image giữa hosts
docker compose down -v để "làm mới" database trước release
docker stack deploy với image tag chưa kiểm digest và không đọc warnings
docker service update --force để "copy" local volume giữa nodes
```

Không thực hiện các thao tác destructive trên production chỉ để xóa triệu chứng. Hãy xác định **image drift, config drift, runtime drift hay data drift** rồi sửa đúng tầng.

### 25.5. Mẫu release handoff ngắn cho người vận hành

```text
Release ID:       __________________________
Source SHA:       __________________________
Build CI run:     __________________________
Image repo:       __________________________
Index digest:     sha256:___________________
Platforms:        __________________________
Verified SBOM:    __________________________
Verified signer:  __________________________
Staging test:     PASS / FAIL / NOT RUN
Config revision:  __________________________
DB compatibility: __________________________
Prod approver:    __________________________
Rollout strategy: __________________________
Previous digest:  __________________________
Rollback/DR:      __________________________
Runtime evidence: __________________________
Final decision:   GO / HOLD / ROLLBACK / FORWARD FIX
```

**Không lưu plaintext credentials, production data hay private keys trong mẫu handoff.** Nó là evidence metadata, không phải nơi đặt runtime secrets.

## 26. Kết luận

**Chuyển cùng Docker image qua dev, staging và production là một nguyên tắc quan trọng để tránh release drift**. Một source commit hoặc một tag giống nhau **không tự đảm bảo** cùng artifact. Build nhiều lần có thể kéo base image/dependencies mới, dùng toolchain hoặc CPU platform khác, nhúng metadata/feature flags khác và tạo ra một image chưa từng được staging kiểm chứng.

Thay vì vậy, hãy **build một lần trong trusted CI**, push artifact vào registry, ghi **manifest/index digest**, liên kết nó với source revision, SBOM, provenance/signatures, kết quả scan và tests. Sau approval, chỉ **promote registry artifact theo digest** vào môi trường tiếp theo. Deployment qua Compose/Swarm cần **pull/cập nhật service image reference**, không rebuild trên production. Nếu chuyển image qua registry khác, phải xác minh **destination digest, platform list và metadata chuỗi cung ứng**, không coi cùng tag là đủ.

Image nên chứa **code và dependencies bất biến**; những khác biệt giữa môi trường như database endpoints, secrets, flags, volumes và resource limits phải được cung cấp qua **runtime config đã được kiểm soát**. Cùng image digest không đảm bảo cùng dữ liệu, cùng security policy hoặc cùng behavior nếu config/DB schema/CPU platform khác nhau. Vì vậy cần các gate kiểm thử có liên kết **đúng artifact** và các kiểm tra readiness, business smoke, dữ liệu và bảo mật sau deploy.

**Rollback image cũng không phải data rollback.** Image digest cũ có thể được pull lại, nhưng database schema, volumes, transactions và secrets không tự trở về bản trước. Chuẩn bị backward-compatible migrations, previous-approved digests, registry retention/mirror, backup/PITR và DR drill. Nếu bản cũ không còn an toàn hoặc dữ liệu không tương thích, một **forward fix được duyệt** có thể đúng hơn rollback máy móc.

Quy trình tóm tắt:

```mermaid
flowchart TD
  A["Reviewed source + pinned build inputs"] --> B["Trusted CI: build once"]
  B --> C["Push registry + capture index/manifest digest"]
  C --> D["Verify signature/provenance/SBOM/scan"]
  D --> E["Test đúng digest ở môi trường phù hợp"]
  E --> F{"Release approved?"}
  F -- "Không" --> G["Dừng; sửa nguồn và phát hành candidate mới"]
  F -- "Có" --> H["Promote same digest<br/>hoặc verified registry copy"]
  H --> I["Deploy config/secrets/volumes theo environment"]
  I --> J["Verify running digest + business/SLO/security"]
  J --> K["Audit + retain artifacts + backup/rollback"]
```

**Câu hỏi cuối trước khi nhấn Deploy không chỉ là “code đã test chưa?” mà là “digest sắp chạy có đúng digest đã được test/duyệt, với cấu hình và dữ liệu đích có thể vận hành an toàn, và có thể phục hồi khi lỗi hay không?”**

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây hỗ trợ đối chiếu tính năng theo **Docker Engine, Buildx/BuildKit, Compose, Swarm, OCI image format và registry version** thực tế. Những ví dụ dùng digest/repository giả trong bài phải được thay bằng kết quả **đã xác minh** trước khi thao tác trên hạ tầng thật.

- [Docker Docs — Docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): build/push, platforms, metadata file, SBOM/provenance flags và các exporters.
- [Docker Docs — Inspect image manifests with buildx imagetools](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): registry image manifest/index digest và platform list.
- [Docker Docs — Build multi-platform images](https://docs.docker.com/build/building/multi-platform/): multi-arch image indexes, build methods và compatibility.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): base image, `ARG`, `ENV`, `COPY`, `USER`, `ENTRYPOINT` và build steps.
- [Docker Docs — Docker build cache](https://docs.docker.com/build/cache/): layer cache, inputs và caching behavior.
- [Docker Docs — Docker build secrets](https://docs.docker.com/build/building/secrets/): secrets/SSH mounts trong BuildKit thay cho `ARG`/`ENV` chứa credentials.
- [Docker Docs — Image attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM attestations liên kết với image artifact.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): nguồn gốc build và trust metadata.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): danh sách components/package evidence theo image.
- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pull theo tag/digest và platform.
- [Docker Docs — Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): local image ID/config, RepoDigests và platform metadata.
- [Docker Docs — Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): tags là references, không tạo release artifact mới.
- [Docker Docs — Docker image save](https://docs.docker.com/reference/cli/docker/image/save/): xuất image archive và platform-related caveats.
- [Docker Docs — Docker Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `--env-file`, `.env`, precedence và variable interpolation.
- [Docker Docs — Environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): khác biệt runtime `environment`, `env_file` và interpolation.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): effective configuration và `--images`.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): lifecycle, `--no-build` và recreate behavior.
- [Docker Docs — Docker Compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): kéo service images đã định nghĩa.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `image`, `build`, mounts, environment, security settings.
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): runtime secrets và file-based behavior.
- [Docker Docs — Docker Swarm services](https://docs.docker.com/engine/swarm/services/): service specs, image resolution, task lifecycle.
- [Docker Docs — Docker service update](https://docs.docker.com/reference/cli/docker/service/update/): rolling updates, update monitoring, failure actions và image changes.
- [Docker Docs — Docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): rollback service configuration.
- [Docker Docs — Docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task history/placement và rollout errors.
- [Docker Docs — Docker Stack deploy](https://docs.docker.com/engine/swarm/stack-deploy/): legacy Compose-based Stack semantics và Swarm deployment.
- [Docker Docs — Docker Swarm secrets](https://docs.docker.com/engine/swarm/secrets/): service secret delivery khác với baked image configuration.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/): container-writable layers, persistent data, volumes và backup.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): client/daemon authentication và control-plane access.
- [OCI Image Specification — Image index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): multi-platform index và referenced manifests.
- [OCI Image Specification — Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md): OCI manifest structure, config/layers và content-addressability.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): registry manifests/blobs và digest-based APIs.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): backups, logical/physical recovery và database durability.
- [PostgreSQL Documentation — High Availability and Replication](https://www.postgresql.org/docs/current/high-availability.html): replication/leader decisions cần nằm ở data tier, không phải image rollout.
