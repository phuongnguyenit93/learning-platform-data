# Tái sử dụng cache giữa các lần chạy mà vẫn kiểm soát đầu vào

Một pipeline CI tạo Docker image mỗi khi có commit. Lần đầu build mất tám phút vì tải dependencies, biên dịch mã và đóng gói. Lần sau developer chỉ sửa một dòng source nhưng toàn bộ các bước nặng lại chạy từ đầu vì runner vừa được tạo mới và không có cache từ job trước. Nhóm bật remote cache, build nhanh hơn nhiều. Tuy nhiên, một câu hỏi mới xuất hiện: **Nếu package registry đã có bản vá, base image đã đổi hoặc một pull request không tin cậy có thể ghi đè cache, làm sao bảo đảm artifact vẫn được tạo từ đúng đầu vào và đạt yêu cầu bảo mật?**

Docker BuildKit/Buildx hỗ trợ tái sử dụng kết quả build từ các bước Dockerfile, kể cả giữa các CI runners khác nhau. Cache giúp tiết kiệm thời gian, network và tài nguyên, nhưng **không phải nguồn chân lý của dependencies, không thay security scan và không tự chứng minh tính tái lập của artifact**. Tăng tốc chỉ hữu ích khi pipeline vẫn kiểm soát được source commit, build context, lockfile, base image, builder version, cache permissions, target platform, credentials và release digest.

Bài thuộc chương **Tích hợp CI/CD** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: ứng dụng kiến thức Docker Engine, image/layer, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng vào **tái sử dụng cache giữa các lần chạy mà vẫn kiểm soát đầu vào**.

Sau bài này, người học có thể phân biệt layer cache và cache mount, chọn các backend local/inline/registry/GitHub Actions, sắp xếp Dockerfile để invalidation chọn lọc, dùng cache theo trust boundary, chạy lab cross-builder có bằng chứng và xây CI gates độc lập với kết quả cache hit.

## 1. Cache nằm ở đâu trong pipeline Docker?

```mermaid
flowchart TD
    SRC["Git commit và build context"] --> BK["BuildKit / Buildx"]
    BASE["Base image + digest + platform"] --> BK
    LOCK["Lockfiles, build args, toolchain"] --> BK
    BK --> LAYER["Cache kết quả build steps/layers"]
    BK --> MOUNT["RUN cache mounts: package caches"]
    BK --> IMG["Final image / manifest"]
    LAYER --> EXP["Cache exporter: local / registry / inline / gha"]
    EXP --> CI2["Runner khác import bằng cache-from"]
    CI2 --> BK
    IMG --> SCAN["Tests / scanning / attestation"]
    SCAN --> RELEASE["Release registry theo digest"]
```

Phân biệt năm đối tượng:

| Đối tượng | Chức năng | Có phải đầu ra phát hành? |
| --- | --- | --- |
| Internal BuildKit cache | Kết quả của build graph được builder giữ lại | Không |
| External cache export | Chia sẻ cached results giữa builders/runners | Không |
| `RUN --mount=type=cache` | Nơi package manager/compiler lưu file tạm để tăng tốc khi RUN phải chạy | Không |
| Docker image artifact | Filesystem layers, config và manifest | Có thể, sau kiểm tra |
| CI pipeline cache thông thường | Lưu thư mục hoặc dependency artifacts của runner theo CI provider | Tùy nền tảng, không tự đồng nhất BuildKit cache |

**Cache hit nghĩa là builder thấy một kết quả tái sử dụng được theo mô hình cache**, không nghĩa kết quả đã được quét CVE mới, kiểm tra lại chính sách release hoặc triển khai thành công.

## 2. Vì sao cache nội bộ của một máy không đủ cho CI?

Ở workstation, cùng builder thường tồn tại qua nhiều lần build. Hosted CI runners thường bị hủy sau một job:

```text
Run 1: VM A → BuildKit A → cache local A → VM A bị hủy
Run 2: VM B → BuildKit B → cache local B ban đầu rỗng
Run 3: VM C → BuildKit C → cache local C ban đầu rỗng
```

Nếu không có external cache, BuildKit B/C không tự truy cập cache trên A.

Một quy trình có chia sẻ:

```text
Run 1: BuildKit A → export cache → private registry/local artifact
Run 2: BuildKit B ← import cache ← private registry/local artifact
Run 2: BuildKit B → export cache phiên bản mới
Run 3: BuildKit C ← import cache mới và so build inputs
```

Hai flags cơ bản:

```bash
docker buildx build \
  --cache-from=type=local,src=./cache-previous \
  --cache-to=type=local,dest=./cache-next,mode=max \
  --load \
  -t example/app:lab \
  .
```

- `--cache-from` chỉ **nguồn đọc** cached records.
- `--cache-to` chỉ **nơi xuất** cache sau build.
- `--load` xuất final image vào Docker Engine local khi builder hỗ trợ.
- `mode=max` có thể xuất cache cho nhiều intermediate stages, tốn nhiều dung lượng hơn `mode=min`.

Ở CI, cache có thể không tồn tại do eviction hoặc lỗi registry. **Build phải vẫn đúng khi không có cache**; cache là tối ưu hóa có thể mất, không phải dependency bắt buộc của release.

## 3. Cache key thực tế phụ thuộc những yếu tố nào?

BuildKit xây cache từ build graph và các inputs liên quan:

```dockerfile
FROM alpine:3.21
WORKDIR /work
COPY app.txt ./app.txt
RUN tr a-z A-Z < app.txt > upper.txt
```

Nếu Dockerfile, base digest/platform, nội dung file được copy và các inputs liên quan giữ nguyên, BuildKit có thể reuse kết quả của `COPY` và `RUN`.

Một thay đổi ở `app.txt` thường invalidated `COPY` và những bước sau phụ thuộc kết quả. Những bước ở **nhánh khác của build graph** hoặc xuất hiện trước đó và không phụ thuộc file có thể tiếp tục được dùng.

| Yếu tố | Tác động thường gặp |
| --- | --- |
| Chỉ thị `RUN`, `COPY`, `ADD` hoặc build graph | Sửa command/input làm cache key thay đổi |
| File được `COPY`/`ADD` | Nội dung và metadata có liên quan tác động cache |
| Parent layer/digest | Đổi parent có thể invalidated descendants |
| Base image/platform | Khác digest hoặc kiến trúc có thể tạo cache graph khác |
| Build args được sử dụng | Thay giá trị ảnh hưởng bước có thể invalidated |
| Mount descriptors | Tùy loại mount và tính toán cache key |
| Bước phụ thuộc network | **Nội dung remote không tự được theo dõi** chỉ vì URL không đổi |
| File modification time | Chỉ đổi mtime không phải cách đáng tin để ép invalidate `COPY` |

**Không dùng câu “Docker phát hiện mọi thay đổi ở Internet”.** Cache chỉ nhận biết những inputs theo semantics của builder. Nếu upstream registry đổi nội dung nhưng Dockerfile không đổi, bước cũ có thể được dùng.

## 4. Cache correctness khác dependency freshness

Hai câu hỏi:

1. **Đúng cache key?** Kết quả có phù hợp inputs mà builder theo dõi?
2. **Đúng dependency policy?** Những inputs ấy có còn đạt yêu cầu versions, integrity và CVE status hay không?

Ví dụ:

```dockerfile
RUN apk update && apk add --no-cache curl
```

Thay đổi trong package repository hôm nay **không tự làm một RUN đã cache từ hôm qua phải chạy lại**. Nếu tổ chức yêu cầu patching mới nhất, phải có **dependency/base update policy và scan độc lập**, không trông chờ BuildKit cache tự hết hạn theo thời gian.

| Khía cạnh | Giải pháp |
| --- | --- |
| Stable dependencies | Pin versions/lockfiles/hashes |
| Base image được quản lý | Pin digest và job update có phê duyệt |
| Nhận CVE mới | Security scanner với vulnerability database cập nhật |
| Xem xét freshness | Scheduled dependency update/clean rebuild job |
| Cache hit hiệu quả | Dockerfile order và external cache |
| Audit nguồn gốc | Commit, builder, image digest, SBOM/provenance |

**Tắt cache không tự làm build tái lập được.** Build “không cache” nhưng tải dependency `latest` từ một nguồn không được khóa vẫn có thể tạo artifact khác nhau giữa các lần.

## 5. Sắp xếp Dockerfile để không invalidated dependency vì đổi source

Phản ví dụ:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
CMD ["node", "server.js"]
```

Nếu `COPY . .` gồm cả source, docs, generated files, mỗi thay đổi có thể invalidated bước cài dependencies phía sau.

Cách tổ chức tốt hơn cho dự án Node có lockfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
COPY server.js ./
CMD ["node", "server.js"]
```

Ý nghĩa:

- Thay file trong `src/` thường **không invalidated** dependency install.
- Thay `package-lock.json` sẽ invalidated bước phụ thuộc nó.
- `.dockerignore` loại dữ liệu không cần vào context.
- Build vẫn phải chạy tests và scanner theo policy, dù `npm ci` được cache.

Đây là ví dụ cấu trúc: cần project thật có manifest/lockfile và source. Không copy vào project Python/Java rồi kỳ vọng chạy được.

## 6. Lockfile, hashes và nguồn package đáng tin cậy

Một bước cached có thể che chênh lệch giữa các lần resolver tải dependencies. Do đó phải kiểm soát:

- Lockfile được commit và review.
- Package versions được pin ở mức hệ sinh thái cho phép.
- Hash/integrity metadata được kiểm khi có cơ chế hỗ trợ.
- Toolchain/package manager version được quản lý.
- Nguồn package/index/mirror có ACL và TLS.
- Không phụ thuộc floating tags như `latest` cho binary phát hành.
- Không đưa token của package registry vào Dockerfile `ARG`/`ENV`.
- Build sạch từ lockfile phải cho output hợp lệ, không phụ thuộc cache package cũ.

Ví dụ trong một Python project có `requirements.txt` đủ hashes:

```dockerfile
COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install \
    --require-hashes \
    -r /tmp/requirements.txt
```

Đoạn này chỉ hoạt động nếu requirements/hashes đã được chuẩn bị đúng. **Lockfile là source of truth; cache chỉ giảm công tải/tính toán**.

## 7. Multi-stage giúp phạm vi cache rõ ràng

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS dependencies
WORKDIR /work
COPY package.json package-lock.json ./
RUN npm ci

FROM dependencies AS build
COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /work/dist/ ./dist/
CMD ["node", "dist/server.js"]
```

Mẫu giả định project có script build và output tương ứng.

Ưu điểm:

1. Dependencies stage có thể cache độc lập với source thay đổi.
2. Runtime stage không cần chứa compiler/build tools.
3. External cache `mode=max` có thể chia sẻ kết quả intermediate stages cho runner khác.
4. Phân biệt bước nặng do dependencies và bước do source thay đổi.

**Cảnh báo:** intermediate stages/cache có thể chứa bí mật nếu COPY/ghi sai cách, dù final runtime image sạch. Một lệnh `RUN test` được cache có thể **không thực thi ở lần CI sau**; những checks cần đánh giá mới phải nằm ở CI gates độc lập.

## 8. Các backend external cache

| Backend | Nguồn nhập/xuất | Khi phù hợp | Điểm rủi ro |
| --- | --- | --- | --- |
| Internal builder | Persistent BuildKit store | Máy developer/long-lived builder | Không tự chia sẻ tới runner mới |
| `local` | Filesystem directory | Lab, CI artifact/cache folder | Quota, retention, path và concurrency |
| `inline` | Metadata cache đi cùng image | Hình thức cache đơn giản dựa vào image registry | Thường có phạm vi cache tương đương `min` |
| `registry` | Cache manifest/ref ở registry | Nhiều runners, intermediate cache `max` | ACL, provenance, dung lượng, race giữa writers |
| `gha` | GitHub Actions cache backend | GitHub Actions có runtime/auth phù hợp | Scope, quota/eviction, branch rights, API versions |
| Persistent remote builder | State trên BuildKit worker riêng | CI fleet có hạ tầng builder | Trust isolation, host capacity, retention |

Một số backends và options phụ thuộc **Buildx driver, BuildKit/Engine version và containerd image store**. Driver `docker-container` thường là lựa chọn lab rõ ràng cho external cache; driver `docker` có khác biệt backend support theo Engine/config.

### `mode=min` và `mode=max`

- `min`: export cached data cần cho output chính theo backend.
- `max`: export thêm intermediate results, hữu ích với multi-stage builds.
- `max` có overhead lớn hơn và có thể tăng khả năng **phơi lộ intermediate layers** nếu build đã xử lý secrets sai.

Không dùng `mode=max` như mặc định mọi project nếu chưa đo hit rate và đánh giá dữ liệu được export.

## 9. Cache registry: phân biệt cache ref với image release

Ví dụ minh họa **không chạy nguyên bản**:

```bash
docker buildx build \
  --platform linux/amd64 \
  --cache-from=type=registry,ref=registry.example.com/team/app:cache-main \
  --cache-to=type=registry,ref=registry.example.com/team/app:cache-main,mode=max \
  --tag registry.example.com/team/app:commit-abc123 \
  --push \
  .
```

`registry.example.com` chỉ là placeholder. `--push` sẽ ghi vào registry thật khi đã thay giá trị; chỉ dùng trong job release có quyền được phê duyệt.

```text
registry.example.com/team/app:commit-abc123  → image artifact release
registry.example.com/team/app:cache-main     → cache ref, không dùng để deploy
```

Phải tách permissions:

- PR/untrusted build: không có quyền ghi protected cache hoặc release image.
- CI build thông thường: có thể đọc cache được phép.
- Main/release job đáng tin: có quyền ghi đúng cache namespace.
- Deployment: chỉ cần quyền pull approved image digest.

### Chống cache overwrite do build song song

Nếu hai jobs cùng ghi `cache-main`, ref có thể bị cập nhật theo job hoàn tất sau. Cần concurrency group, writer serialization, refs theo branch hoặc versioned immutable cache refs nếu backend hỗ trợ. Build vẫn phải đúng khi một cache ref bị xóa/miss.

## 10. Inline cache

Có thể xuất metadata inline cùng image:

```bash
docker buildx build \
  --cache-to=type=inline \
  --tag registry.example.com/team/app:commit-abc123 \
  --push \
  .
```

Lần sau import theo image ref:

```bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/app:commit-abc123 \
  --tag registry.example.com/team/app:commit-def456 \
  --push \
  .
```

Tùy Buildx/driver/version, cách cấu hình inline cache có thể khác, có workflow dùng `BUILDKIT_INLINE_CACHE=1`.

**Trade-off:** đơn giản khi release image đã push, nhưng thường không cung cấp mức intermediate-stage cache giống registry exporter `mode=max`. Việc một image được ký/được scan không tự có nghĩa metadata cache của nó bảo đảm đủ mọi nguồn cung ứng.

## 11. GitHub Actions cache backend (`type=gha`)

Trong GitHub Actions được hỗ trợ:

```text
cache-from: type=gha,scope=app-main
cache-to:   type=gha,scope=app-main,mode=max
```

`scope` giúp phân biệt cache cho services, branches hoặc trust tiers.

Những điều cần kiểm tra:

- Runner/job có GitHub Actions cache API context và authentication tương ứng.
- Buildx/BuildKit/Actions được cập nhật theo cache service API đang hỗ trợ; các phiên bản cũ có thể không còn tương thích.
- Cache có quota, expiration/eviction và quyền truy cập tùy branch/PR theo chính sách nền tảng.
- Một scope bị nhiều workflows ghi có thể tạo kết quả không mong đợi.
- Không sử dụng cache như kho phát hành hoặc backup.
- Fork PR **không cần cache write credentials** chỉ để build nhanh.

Không sao chép config `type=gha` sang GitLab/Jenkins runner mà kỳ vọng hoạt động. Ở nền tảng khác, dùng registry/local cache backend và policy phù hợp.

## 12. Layer cache khác `RUN --mount=type=cache`

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
COPY requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip,sharing=locked \
    python -m pip install -r /tmp/requirements.txt
```

Hai tầng:

1. **Layer/step cache:** nếu inputs giữ nguyên, BuildKit có thể không chạy lại `pip install`.
2. **Cache mount:** nếu `pip install` **buộc phải chạy lại**, package manager có thể tận dụng downloaded files trong `/root/.cache/pip`.

Điều không được nhầm:

- Cache mount files thường **không thuộc resulting image layer**.
- Contents của cache mount **không mặc định được xuất/nhập** cùng external layer cache `--cache-to/--cache-from`.
- Một builder mới có thể có **cache mount trống** dù layer cache đã import được.
- Một `RUN` bị cache hit sẽ không cần truy cập cache mount trong lần ấy.

| `sharing` | Khi nào cân nhắc |
| --- | --- |
| `shared` | Tool hỗ trợ nhiều writers cùng truy cập |
| `locked` | Package manager cần độc quyền khi cập nhật cache |
| `private` | Cần cache riêng giữa các writers đồng thời |

**Không bắt buộc cache mount phải còn dữ liệu mới build được.** Khi cache rỗng, tool phải tự lấy đúng dependency theo lockfile/source đã xác minh.

## 13. Phản ví dụ: cache mount biến thành source of truth

Không nên:

```dockerfile
RUN --mount=type=cache,target=/cache \
    cp /cache/must-exist.bin /app/app.bin
```

Bước này có thể fail trên runner mới nếu cache mount rỗng, hoặc tạo artifact khác nếu file `must-exist.bin` đã bị thay mà không có nguồn kiểm soát.

Thay thế:

- Download từ registry/package repository đã phê duyệt với version và checksum.
- Dùng `COPY` từ build context đã được review.
- Khi cache có file, công cụ chỉ dùng nó **nếu xác minh được integrity**.
- Khi cache miss, build vẫn thành công bằng cách tạo lại output từ inputs.
- Ghi kết quả phát hành vào output layer/stage rõ ràng, không chỉ giữ trong mount cache.

Mục tiêu: **cache hit/miss chỉ thay hiệu suất, không thay đúng-sai của output** theo tập inputs được khai báo.

## 14. Base image digest và `--pull`

Dockerfile:

```dockerfile
FROM alpine:3.21
```

dùng tag. Tag có thể được registry cập nhật sang digest khác theo thời gian; nên pin digest cho release cần truy vết:

```dockerfile
FROM alpine:3.21@sha256:<DIGEST_DUOC_PHE_DUYET>
```

`<DIGEST_DUOC_PHE_DUYET>` là placeholder, không copy nguyên để build.

```bash
docker buildx build --pull .
```

`--pull` giúp builder kiểm tra/lấy base image mới theo semantics được hỗ trợ, **không biến package dependency floating versions thành bất biến**.

Quy trình phù hợp thường là:

1. Pin base digest và dependency lockfile.
2. Dùng job cập nhật base/package phiên bản mới theo lịch.
3. Review bản cập nhật, scan CVE và functional tests.
4. Phát hành artifact mới theo digest.
5. Cập nhật cache dựa trên inputs mới, không cố dùng lại invalid cache.

**Nếu CVE feed có finding mới, scan phải chạy lại dù image build chỉ hit cache.**

## 15. Build context, `.dockerignore` và cache input

Với:

```bash
docker buildx build -f docker/Dockerfile .
```

context là `.`; không tự là thư mục chứa Dockerfile.

Mẫu `.dockerignore` cho repo có cache lab:

```dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
node_modules/
.venv/
__pycache__/
cache-run*
.buildx-cache*
```

Nó giúp giảm context, rủi ro `COPY . .` và cache invalidation do files không liên quan. Mỗi pattern phải được review theo project; file cần thiết cho build không được loại nhầm.

**Không coi `.dockerignore` là secret scanner.** Secret có thể nằm trong source file bình thường, trong build args, build logs hoặc intermediate cache đã export.

## 16. Untracked inputs: Internet, clock, toolchain và secret rotation

| Đầu vào thay đổi ngoài builder key | Rủi ro |
| --- | --- |
| `curl .../install.sh` | URL không đổi, nội dung server đã đổi |
| Package registry dùng `latest` | Cache hit giữ bản cũ, cache miss tải bản mới |
| Clock/timezone/randomness | Artifact không tái lập |
| Toolchain cài ngoài image | Runner mới có version khác |
| Mutable base tag | Digest resolution khác nhau giữa runs |
| Credentials qua secret mount | Giá trị secret không tự invalidated RUN cache |
| Remote build service không ghi version | Nondeterministic behavior |
| Registry cache ref có nhiều writers | Provenance khó truy vết |

### Secret mount và cache invalidation

BuildKit:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG DEPENDENCY_REVISION=1
RUN --mount=type=secret,id=build_token,required=true \
    sh -c 'echo "revision=$DEPENDENCY_REVISION"; test -s /run/secrets/build_token'
```

Secret value **không tự là cache key**. Khi cần invalidated bước vì nguồn dependency hoặc credential scope đổi, dùng một **input không bí mật, được quản lý** như `DEPENDENCY_REVISION` và thật sự tham chiếu nó trong command; tốt hơn nữa là biểu diễn dependency version bằng lockfile/digest.

Không đưa token/hash nhạy cảm vào `ARG` hoặc `ENV` để “bust cache”, cũng không dùng `echo` in raw secret. BuildKit secret mounts không ngăn script cố ý `cp /run/secrets/...` vào layer.

## 17. Kiểm soát trust boundary cho cache

```mermaid
flowchart LR
    PR["Untrusted PR / fork"] -->|"read-only nếu policy cho phép"| CACHE["Protected main cache"]
    PR --> PRBUILD["Build không có release credentials"]
    MAIN["Protected main branch"] -->|"trusted write"| CACHE
    MAIN --> RELEASE["Tests/scans → image release digest"]
    CACHE --> MAIN
```

Một trust policy hợp lý:

- PR fork chỉ nhận quyền đọc cache phù hợp, **không nhận registry credentials có quyền push release/cache main**.
- Main/release jobs được cấp write scope tối thiểu và có branch protection.
- Tách namespaces theo service/trust tier/platform khi cần.
- Cache refs được quản lý bằng ACL, retention và audit logs.
- Không đọc cache của untrusted writer vào protected release pipeline mà không có đánh giá nguồn.
- Các jobs song song ghi shared ref được serialize hoặc dùng immutable/versioned refs.

BuildKit có content-addressable records và checks để xác định build results, nhưng không vì thế mà **mọi cached artifact từ registry bên ngoài đều được coi là nguồn đã kiểm soát**. Signed/provenance-tested release image vẫn cần scan theo digest và kiểm soát dependencies.

## 18. Multi-platform cache

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/app:commit-abc123 \
  --push \
  .
```

Đây là ví dụ, không chạy với registry placeholder. Builder phải hỗ trợ platform targets.

Điểm chính:

- Base image/libraries/binaries có thể khác giữa architectures.
- Nhiều cache records có platform-specific dependencies.
- Cache source cùng registry ref có thể chứa kết quả nhiều platforms tùy backend/exporter.
- Các jobs song song theo platform không nên ghi đè mất cache records của platform khác.
- Test image **trên platform đích**, không chỉ build xong trên emulator.
- Chọn cache scopes hoặc refs per-platform nếu cần để kiểm soát writers và hiệu quả.

**Không coi một cache hit trên AMD64 là bằng chứng ARM64 output đã được kiểm thử.**

## 19. Xác minh Buildx driver và backend support

Các lệnh:

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect
```

Với builder cụ thể:

```bash
docker buildx inspect BUILDER_NAME --bootstrap
```

`--bootstrap` có thể làm BuildKit daemon **khởi động** nếu chưa hoạt động; dùng trên môi trường được phép, không coi là lệnh read-only tuyệt đối.

Một lỗi exporter có thể do:

- Driver không hỗ trợ backend mong muốn.
- Engine/containerd image store khác cấu hình.
- BuildKit/Buildx version cũ.
- Registry thiếu quyền hoặc manifest/media type không hỗ trợ.
- CI cache API không được cấp vào job.
- Cache ref sai, bị xóa hoặc hết quota.
- Builder thiếu network/disk.
- Platform/stage không khớp.

**Không tắt TLS, cấp `--privileged` hoặc mở registry public để chữa lỗi cache exporter.** Cần đọc log và kiểm tra đúng subsystem.

## 20. Bài lab: hai builders chia sẻ cache qua local exporter

Bài thực hành dùng Buildx `docker-container` driver trong một **Docker Engine thử nghiệm được phép**, không cần registry account. Ta chứng minh:

- Build #1 tạo external cache ở `cache-run1`.
- Builder B **khác builder A** import cache ấy và reuse các bước không đổi.
- Chỉ sửa source thì dependency stage vẫn cache.
- Sửa dependency marker thì dependency stage phải rebuild.
- Layer cache có thể export, còn cache mount contents **không mặc định đi cùng**.
- Kết quả được xác minh bằng image output, không chỉ số giây build.

### Điều kiện an toàn

1. Docker Engine Linux containers mode hoặc Docker Desktop chạy Linux containers.
2. Có Buildx hỗ trợ `docker-container` driver và local cache exporter.
3. Có thể pull `alpine:3.21` và builder image phù hợp.
4. Có quyền tạo builder trên Engine **thử nghiệm**, không ảnh hưởng CI chung.
5. Tên builder `cicache-lab-a`, `cicache-lab-b` chưa được người khác dùng.
6. Tạo **thư mục project mới** không có secrets.
7. Tên image `cicache-demo:*` chỉ dùng trong lab.
8. Không dùng `docker system prune` hay xóa builder dùng chung.
9. Dùng POSIX shell/Bash; trên PowerShell điều chỉnh cú pháp tạo file.
10. Cache có thể tiêu tốn disk; kiểm tra capacity lab trước khi chạy.

## 21. Lab bước 1: chuẩn bị build context và Dockerfile

Cấu trúc:

```text
cicache-lab/
├── Dockerfile
├── .dockerignore
├── deps.lock
└── app/
    └── message.txt
```

Tạo file từ thư mục `cicache-lab`:

```bash
mkdir -p app
printf 'library-set=v1\n' > deps.lock
printf 'hello from app v1\n' > app/message.txt
```

`deps.lock` là **marker giả**, không phải registry dependency thực, nên lab không phụ thuộc package index hay credentials.

`.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
cache-run*
.buildx-cache*
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

WORKDIR /work

COPY deps.lock ./deps.lock

RUN --mount=type=cache,id=cicache-lab-store,target=/var/cache/build,sharing=locked \
    mkdir -p /var/cache/build && \
    cp deps.lock /var/cache/build/last-seen-input && \
    cp deps.lock /work/deps.out

COPY app/message.txt ./message.txt

RUN cat deps.out message.txt > /work/artifact.txt

FROM alpine:3.21 AS runtime

COPY --from=build /work/artifact.txt /artifact.txt

CMD ["cat", "/artifact.txt"]
```

Thiết kế:

- `COPY deps.lock` đứng trước `COPY app/message.txt`.
- Bước RUN dependency marker đọc lockfile, ghi **kết quả cần dùng** vào `/work/deps.out`.
- File `/var/cache/build/last-seen-input` chỉ là **dữ liệu cache mount**, không phải nguồn chân lý.
- Stage runtime chỉ copy file artifact, không mang cache mount.
- Không sử dụng secret, build arg động hoặc package network trong RUN.

## 22. Lab bước 2: tạo builder A và xuất cache

Preflight:

```bash
docker context show
docker buildx ls
docker buildx version
```

Đảm bảo chưa có builder nào tên `cicache-lab-a` hoặc `cicache-lab-b` thuộc workload khác.

Tạo builder A:

```bash
docker buildx create \
  --name cicache-lab-a \
  --driver docker-container

docker buildx inspect cicache-lab-a --bootstrap
```

Build #1:

```bash
docker buildx build \
  --builder cicache-lab-a \
  --progress=plain \
  --load \
  --cache-to=type=local,dest=./cache-run1,mode=max \
  --tag cicache-demo:one \
  .
```

Kỳ vọng:

- Các bước Dockerfile được thực thi khi chưa có cache.
- Image `cicache-demo:one` được đưa vào Docker Engine local vì `--load`.
- `cache-run1/` được tạo để builder sau có thể import.

Kiểm tra output:

```bash
docker run --rm cicache-demo:one
```

Dự kiến:

```text
library-set=v1
hello from app v1
```

Nếu exporter không hỗ trợ, kiểm tra builder driver/BuildKit version thay vì thử tăng quyền Docker Engine.

## 23. Lab bước 3: builder B import cache do A xuất

Tạo builder **riêng**:

```bash
docker buildx create \
  --name cicache-lab-b \
  --driver docker-container

docker buildx inspect cicache-lab-b --bootstrap
```

Build #2:

```bash
docker buildx build \
  --builder cicache-lab-b \
  --progress=plain \
  --load \
  --cache-from=type=local,src=./cache-run1 \
  --cache-to=type=local,dest=./cache-run2,mode=max \
  --tag cicache-demo:two \
  .
```

Bằng chứng cần kiểm tra:

```text
importing cache manifest from local cache
CACHED ... COPY deps.lock
CACHED ... RUN ...
CACHED ... COPY app/message.txt
```

Những dòng trên là dấu hiệu **minh họa**, không phải output chính xác cho mọi BuildKit version. Builder vẫn có thể phải resolve metadata hoặc export image/cache; việc một số bước còn chạy không loại trừ cache của những bước khác đã hit.

Kiểm tra:

```bash
docker run --rm cicache-demo:two
docker buildx ls
```

Output image vẫn là:

```text
library-set=v1
hello from app v1
```

Builder A và B có BuildKit state tách biệt; **nguồn cache chung là `cache-run1/`**. Nếu output đúng nhưng tất cả steps đều chạy lại, cần điều tra import cache thay vì chỉ kết luận cache đã hoạt động vì build nhanh.

## 24. Lab bước 4: đổi source nhưng giữ dependency

```bash
printf 'hello from app v2\n' > app/message.txt
```

Build #3 trên B:

```bash
docker buildx build \
  --builder cicache-lab-b \
  --progress=plain \
  --load \
  --cache-from=type=local,src=./cache-run2 \
  --cache-to=type=local,dest=./cache-run3,mode=max \
  --tag cicache-demo:three \
  .
```

Dự kiến:

| Bước | Tình trạng |
| --- | --- |
| `COPY deps.lock` | Cache hit nếu inputs khác giữ nguyên |
| `RUN ... deps.out` | Cache hit |
| `COPY app/message.txt` | Cache miss do source đổi |
| `RUN ... artifact.txt` | Thực thi lại |
| Runtime `COPY --from=build` | Đầu ra thay đổi, đánh giá lại |

Kiểm tra:

```bash
docker run --rm cicache-demo:three
```

Dự kiến:

```text
library-set=v1
hello from app v2
```

Đây là minh chứng **selective invalidation**: phần dependency không cần chạy lại chỉ vì app source đổi.

## 25. Lab bước 5: đổi lockfile

```bash
printf 'library-set=v2\n' > deps.lock
```

Build #4:

```bash
docker buildx build \
  --builder cicache-lab-b \
  --progress=plain \
  --load \
  --cache-from=type=local,src=./cache-run3 \
  --cache-to=type=local,dest=./cache-run4,mode=max \
  --tag cicache-demo:four \
  .
```

Dự kiến bước `COPY deps.lock` và `RUN` phụ thuộc nó sẽ invalidated, cùng các bước downstream cần dùng kết quả mới.

Kiểm tra:

```bash
docker run --rm cicache-demo:four
```

Dự kiến:

```text
library-set=v2
hello from app v2
```

| Run | Builder | Import | Source | Dependency | Kết quả |
| --- | --- | --- | --- | --- | --- |
| #1 | A | Không | v1 | v1 | Export `cache-run1` |
| #2 | B | `cache-run1` | v1 | v1 | Reuse, export `cache-run2` |
| #3 | B | `cache-run2` | v2 | v1 | Rebuild app, reuse deps |
| #4 | B | `cache-run3` | v2 | v2 | Rebuild deps và app |

Nếu base tag `alpine:3.21` được cập nhật giữa các runs hoặc BuildKit frontend/runtime khác nhau, có thể xuất hiện cache misses ngoài kỳ vọng. Bài lab cần quan sát actual logs, không ép mọi môi trường phải có từng dòng `CACHED` giống nhau.

## 26. Lab bước 6: lý giải cache mount, dọn tài nguyên

Đối với:

```dockerfile
RUN --mount=type=cache,id=cicache-lab-store,target=/var/cache/build,sharing=locked \
    mkdir -p /var/cache/build && \
    cp deps.lock /var/cache/build/last-seen-input && \
    cp deps.lock /work/deps.out
```

- `/work/deps.out` nằm trong kết quả filesystem của bước build, được downstream dùng.
- `/var/cache/build/last-seen-input` là dữ liệu **tạm trong BuildKit cache mount**.
- Lần #2 trên builder B **không cần** phục hồi cache mount file ấy; RUN có thể được skip nhờ imported layer cache.
- Nếu RUN thực thi lại trên builder B và cache mount rỗng, nó vẫn tạo ra kết quả đúng từ `deps.lock`.

Dọn **chỉ builders của lab** sau khi xác nhận không ai khác dùng:

```bash
docker buildx rm cicache-lab-a
docker buildx rm cicache-lab-b
```

Các tags của lab có thể xóa khi không còn container dùng:

```bash
docker image rm \
  cicache-demo:one cicache-demo:two \
  cicache-demo:three cicache-demo:four
```

Chỉ xóa `cache-run1`...`cache-run4` khi chắc chắn working directory là **project lab** và chúng không chứa dữ liệu của người khác. Không dùng lệnh prune toàn Engine hoặc xóa builders của nhóm khác để kết thúc lab.

## 27. Mẫu GitHub Actions PR: chỉ đọc shared cache

Ví dụ cấu trúc tham khảo:

```yaml
name: pr-image-validation

on:
  pull_request:

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          platforms: linux/amd64
          cache-from: type=gha,scope=app-main
```

Điều quan trọng:

- Job PR không có `packages: write`, không có registry push credentials.
- Không có `cache-to` ghi vào cache main.
- `push: false` không tự kiểm tra source tests/CVE/secrets; cần jobs riêng.
- Quyền đọc cache main từ PR còn tùy branch/fork access policy của GitHub.
- Không dùng `pull_request_target` với checkout mã PR không tin cậy và secrets mạnh nếu không có threat model/guardrails.
- Trong production cần pin actions theo SHA được phê duyệt, kiểm tra versions và supply-chain policy.

**Không coi workflow mẫu này hoàn chỉnh để phát hành ứng dụng.**

## 28. Mẫu GitHub Actions main: cache writer có giới hạn

```yaml
name: main-image-build

on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          platforms: linux/amd64
          tags: ghcr.io/${{ github.repository }}:sha-${{ github.sha }}
          cache-from: type=gha,scope=app-main
          cache-to: type=gha,scope=app-main,mode=max
```

Đây là bản minh họa: trước khi dùng thật phải xác minh `github.repository` có lowercase phù hợp GHCR, branch protection, quyền GitHub token, organization cache settings, SHA pinning, concurrency và CI permissions.

Đặc biệt cần thêm:

- Tests và static analysis.
- Secrets scanning ở source/Git history.
- Image CVE scanning và layer-aware secret checks theo policy.
- SBOM/provenance/attestation hoặc signature khi pipeline hỗ trợ.
- Release approval và cách gắn scan với **đúng image digest**, không chỉ tag.
- Protected job có quyền publish; không phát hành untrusted PR code với secrets.

**`type=gha` có thể bị xóa bởi quota/retention, vì vậy CI không được phụ thuộc tính tồn tại của cache để ra quyết định release.**

## 29. Mẫu pipeline độc lập với nhà cung cấp CI

```mermaid
flowchart TD
    A["Checkout đúng commit"] --> B["Source, lockfile, secret policy gates"]
    B --> C{"Policy đạt?"}
    C -->|Không| STOP["Fail, triage"]
    C -->|Có| D["Init trusted builder + import cache"]
    D --> E["Build image từ context/platform cố định"]
    E --> F["Test + scan artifact theo digest"]
    F --> G{"Gates đạt?"}
    G -->|Không| STOP
    G -->|Có| H["Trusted publish / provenance / promotion"]
    H --> I["Export approved cache scope"]
```

Quy trình tổng quát:

1. Checkout source commit, verify Dockerfile, `.dockerignore`, lockfiles.
2. Quét secrets/source và dependency integrity trước build.
3. Xác định builder version/platform và cache ref trust scope.
4. Import cache bằng quyền read-only khi có thể.
5. Build từ inputs đã kiểm soát, không in raw credentials.
6. Test image output trong môi trường phù hợp.
7. Scan image/digest và chạy security gates cập nhật.
8. Phát hành artifact có provenance theo registry policy.
9. Chỉ trusted job mới cập nhật protected cache ref.
10. Lưu build metrics, cache hit/miss và audit record.

Một pipeline khác có thể export cache **trước bước publish** nếu chỉ ghi vào private/quarantined cache namespace, có policy riêng. Không cho intermediate layers chưa scan rời khỏi vùng kiểm soát mà không đánh giá nguy cơ.

## 30. Đo cache hit rate và hiệu quả thực

Đừng chỉ lấy “build nhanh hơn” làm thước đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Wall time build | Tổng thời gian từ CLI tới artifact |
| Cache import/export time | Overhead truyền và nén cache |
| Cache hit/miss theo stage | Bước nào reuse, bước nào invalidated |
| Bytes network/registry | Dung lượng pull/push/cache traffic |
| Cache storage/quota | Có tăng không kiểm soát? |
| Clean build success | Pipeline có thể chạy khi cache mất? |
| Artifact digest/output | Kết quả đúng với source/lockfile? |
| Security scan results | Fresh policy data không phụ thuộc cache |
| Runner resource metrics | CPU/RAM/disk của BuildKit và compiler |
| Cache trust ref/permissions | Ai đã ghi dữ liệu reuse? |

Đọc logs:

```bash
docker buildx build --progress=plain ...
```

Nhìn bước **đầu tiên** cache miss; một bước sớm invalidated có thể làm nhiều downstream steps chạy lại. Nhưng đừng bật debug mode package manager làm lộ token vào CI logs.

### Khi nào cache có lợi ròng?

Một bước build 5 giây nhưng export 300 MiB cache có thể chậm hơn khi upload registry. Một bước compile 10 phút với cache reuse đều đặn có thể đáng đầu tư. Cần đo trên runner/network thực, không coi `mode=max` luôn tốt hơn.

## 31. Khi nào chủ động invalidated cache?

Các công cụ:

```bash
docker buildx build --no-cache .
```

```bash
docker buildx build --pull .
```

Với Buildx hỗ trợ và Dockerfile có stage đúng tên:

```bash
docker buildx build --no-cache-filter dependencies .
```

- `--no-cache` bỏ qua reuse các bước build theo phạm vi lệnh.
- `--pull` tác động base image resolution theo builder/runtime, không phải tắt mọi cache.
- `--no-cache-filter dependencies` yêu cầu bỏ cache cho **stage tên `dependencies`**, không phải một từ khóa tự nhận diện dependency.
- Một build sạch không tự kiểm tra dependency integrity nếu versions chưa được khóa.

Nên có clean/fresh build job **theo lịch hoặc sự kiện** thay vì vô hiệu cache trên mọi commit, để vừa có tốc độ vừa kiểm soát freshness.

## 32. Cache poisoning, secret leakage và các quyền cần kiểm soát

| Rủi ro | Nguyên nhân | Biện pháp |
| --- | --- | --- |
| Untrusted PR ghi shared release cache | Cấp registry write credentials rộng | Separate trusted writers, protected refs |
| Hai jobs ghi cùng cache ref | Mutable pointer bị update theo race | Serialize hoặc versioned refs |
| Secret trong intermediate layer | `COPY .env`, `RUN rm` sau khi copy | `.dockerignore`, secret mount, scan layers/cache |
| Cache mount bẩn | Tool không xác minh file tải về | Lockfile/hash verification, fallback clean |
| Cache giữ dependency cũ | Upstream đổi nhưng graph không đổi | Update job, pin digest, fresh scan |
| Remote cache bị xóa | Quota/expiration | Build luôn hoạt động khi cache miss |
| Registry ACL quá rộng | Nhiều principals pull intermediate layers | Private cache namespace, least privilege |
| Builder platform khác | Cache key/output architecture khác | Verify platform and per-platform cache |
| CI logs lộ token | Verbose build commands | Redaction, không dùng secrets trong ARG/ENV |
| Registry cache không rõ nguồn | Import từ untrusted writer | Allowlist trusted sources, audit/provenance |

Không cần tắt toàn bộ cache để bảo mật; cần **bảo vệ các đường dữ liệu và người ghi cache**.

## 33. Runbook: cache không hit dù source ít thay đổi

1. Xác minh đúng Docker context và Buildx builder/driver ở hai lần chạy.
2. Xem `--cache-to` đã export thành công chưa.
3. Xem `--cache-from` có đúng ref/path và permission không.
4. Xem logs `--progress=plain`; tìm bước đầu tiên không hit.
5. So Dockerfile, base digest, target platform và build args.
6. So `.dockerignore`, build context path và `COPY` sources.
7. Kiểm tra lockfile có thực sự giữ nguyên không.
8. Kiểm tra cache backend expiry/quota/manifest support.
9. Với gha/registry, xem credentials và network connection.
10. Với multi-platform, kiểm tra jobs/cache refs có trùng/ghi đè nhau.
11. Nếu cache mount rỗng, nhớ nó khác external layer cache.
12. Tạo một lab thay đổi duy nhất để xác minh lại.

### Một số triệu chứng

| Triệu chứng | Kiểm tra |
| --- | --- |
| Exporter báo unsupported | Driver/containerd store/Buildx version |
| `cache-from` không có manifest | Sai ref/ACL/retention |
| `COPY . .` luôn miss | Context/ignore files |
| Chỉ đổi source, pip/npm install chạy lại | Thứ tự COPY/lockfile |
| Build trên laptop hit, CI miss | Không export/import external cache |
| Cache hit sai platform | Target platform/build args/build graph |
| `gha` cache không tồn tại | Cache API/branch scope/eviction |
| Build lỗi khi xóa cache | Hidden dependency vào cache mount |
| Cache `mode=max` chậm | Export volume lớn, network throughput |
| Secret đổi mà bước vẫn cached | Secret content không tự invalidated key |
| Có bản vá mới nhưng scanner báo cache hit | Fresh scan/lockfile update, không dựa cache |

## 34. Runbook: cache hit nhưng artifact không đúng

Khi image chạy code cũ dù CI báo nhiều `CACHED`:

- Xác nhận source commit và build context có đúng target branch không.
- Xem Dockerfile có copy đúng source path không.
- Xem build args và environment đã phản ánh feature flags cần thiết chưa.
- Kiểm tra lockfile, base digest và package manager behavior.
- So image digest **vừa build** với digest **đang deploy**.
- Kiểm tra tag mutable và deployment chưa recreate/pull artifact mới.
- Loại trừ cache của trình duyệt/CDN/runtime app (khác Docker build cache).
- So output từ một clean build với inputs đã pin.
- Kiểm tra trust, ACL và ref của external cache.
- Nếu có dấu hiệu cache poisoning, tạm ngừng import ref nghi ngờ vào release pipeline trong lúc điều tra.

Không tuyên bố có cache poisoning chỉ vì một ảnh screenshot cũ; nguyên nhân phổ biến còn là **deploy sai digest** hoặc `COPY` sai source.

## 35. Sizing, retention và chi phí

External cache tiêu thụ:

```text
Builder local disk / volume
CI cache quota
Registry storage và network
CPU để nén/giải nén layers
Thời gian import/export
Garbage collection và audit
```

Nên:

- Có retention khác nhau cho trusted main cache và PR cache.
- Có owner và audit cho từng registry cache ref.
- Không tạo vô hạn cache tags trên mỗi commit nếu không cleanup.
- Đo tỷ lệ hit của intermediate stages trước khi chọn `mode=max`.
- Tránh export cache chứa dữ liệu nhạy cảm ngoài trust domain.
- Dành disk budget cho images/logs và BuildKit state.
- Không dùng cache store làm backup cho dependencies hoặc artifact release.
- Đừng chạy `docker system prune` trên shared build host vì cache chiếm chỗ mà chưa kiểm kê/quy hoạch.

**Lợi ích ròng** là thời gian build tiết kiệm trừ overhead import/export/GC và chi phí hạ tầng, không chỉ số lần xuất hiện chữ `CACHED`.

## 36. Checklist production

| Kiểm tra | Bằng chứng |
| --- | --- |
| Source commit và context đã khóa? | Git SHA, Dockerfile/context path |
| `.dockerignore` phù hợp? | Không gửi secrets/caches/dev artifacts |
| Dependencies có lockfile/hashes? | Manifest review, package integrity |
| Base image được quản lý theo digest? | Image ref/platform và update policy |
| Dockerfile tách dependencies/source? | Stages và thứ tự COPY đúng |
| Builder/driver hỗ trợ cache backend? | `buildx ls`, version, exporter logs |
| Cache được export sau run trước? | Ref/destination, success logs |
| Runner khác import thành công? | Cross-builder lab/probe |
| Cache hit chọn lọc khi source đổi? | RUN deps cached, app rebuild |
| Lockfile đổi thì dependency rebuild? | Source diff và build logs |
| Cache mount không là nguồn chân lý? | Clean-build verification |
| Build vẫn hoạt động khi cache bị mất? | Fallback test |
| PR job không ghi protected cache? | Workflow permissions, branch guards |
| Registry cache writers tin cậy? | ACL, retention, audit |
| Jobs song song có policy ghi cache? | Concurrency/immutable refs |
| Cache per-platform/trust scope? | amd64/arm64 và branch mappings |
| BuildKit secrets/SSH đúng cơ chế? | Không dùng ARG/ENV cho credential |
| Không có secrets trong layer/cache? | Scanner và layer-aware audit |
| CVE scan mới chạy dù build cached? | Scan report theo image digest |
| Tests/functional gates độc lập? | Job logs, không chỉ cached RUN test |
| Artifact/provenance được ghi nhận? | Digest, commit, builder, SBOM |
| Có sạch/kịch bản fresh build định kỳ? | Freshness job và kết quả |
| Có capacity/GC/retention policy? | Disk/network/cost telemetry |
| Có rollback và incident response? | Cache isolation, artifact promotion |
| Cache có thực sự rút tổng thời gian? | Net wall-time improvement |

**Tiêu chí đạt:** có thể tái sử dụng cache giữa **runner/builder khác nhau**; thay source và lockfile invalidated đúng các bước; cache nguồn/trust được kiểm soát; image được test/scan theo digest; và **pipeline vẫn chạy đúng khi không có cache**.

## 37. Câu hỏi tự kiểm tra

1. Vì sao runner CI tạm thời cần external cache?
2. Internal layer cache khác external cache exporter ra sao?
3. `--cache-from` và `--cache-to` có vai trò gì?
4. Cache hit có đồng nghĩa build được security scan mới nhất không?
5. Những inputs nào thường ảnh hưởng BuildKit cache key?
6. Vì sao chỉ đổi mtime không đảm bảo `COPY` cache bị invalidated?
7. Vì sao upstream package mới không tự invalidated một lệnh `RUN` đã cached?
8. Lockfile và hash mang lại gì mà cache không mang lại?
9. Vì sao `COPY package-lock.json` trước source giúp tăng hit rate?
10. Cache backend `local` phù hợp trường hợp nào?
11. `inline` khác `registry` cache thế nào?
12. `mode=max` có những tradeoffs gì?
13. Tại sao backend support còn tùy Buildx driver?
14. Khi nào dùng `type=gha`, và rủi ro của quota/branch scope?
15. Tại sao cache ref không nên được deploy như final image?
16. Vì sao untrusted PR không được quyền ghi release cache?
17. Tại sao jobs ghi cùng mutable cache ref có thể đua nhau?
18. Cache layer và cache mount khác nhau ra sao?
19. Vì sao cache mount rỗng không được làm build sai output?
20. `sharing=locked` có ích cho tình huống nào?
21. Khi `RUN` được cached, cache mount có nhất thiết được truy cập không?
22. `--pull` có thay dependency lockfile không?
23. Pin base image digest giúp điều gì?
24. Vì sao `.dockerignore` quan trọng cho cả cache và security?
25. Secret value có tự thay BuildKit cache key không?
26. Vì sao không dùng secret token trong `ARG` để bust cache?
27. Trong lab, builder B lấy cache của builder A bằng cách nào?
28. Vì sao `--load` cần thiết khi dùng docker-container builder và muốn chạy image local?
29. Build #2 cần kiểm chứng gì ngoài thời gian chạy?
30. Build #3 nên cache bước nào khi chỉ đổi message?
31. Build #4 nên invalidated bước nào khi đổi `deps.lock`?
32. Vì sao lab dùng cache directory riêng mỗi lần export?
33. Vì sao không nên push image lab lên registry thật?
34. GitHub Actions PR mẫu bị giới hạn quyền gì?
35. Main branch job mẫu cần bổ sung những security gates nào?
36. Tại sao action versions nên được pin SHA trong production?
37. Cache hit có thể làm một Dockerfile `RUN test` không chạy lại không?
38. Vì sao tests/scans cần tách khỏi cache optimization?
39. Vì sao artifact digest quan trọng hơn tag?
40. Khi nghi ngờ cache poisoning, nên làm gì với cache ref?
41. Khi CI cache mất vì quota, pipeline nên làm gì?
42. Vì sao cache của AMD64 không luôn tái sử dụng được cho ARM64?
43. `--no-cache-filter` khác `--no-cache` ở đâu?
44. Vì sao clean build vẫn cần lockfile và trusted registries?
45. Làm sao biết cache exporter thật sự giúp giảm tổng build time?
46. Khi cache hit nhưng production vẫn là code cũ, cần đối chiếu gì?
47. Vì sao intermediate cache có thể rò secrets dù final image không có?
48. Có nên dùng registry cache làm backup duy nhất không? Vì sao?
49. Những yếu tố nào cần trong cache scope của nhiều teams/branches?
50. Những bằng chứng nào cần lưu để audit source, cache trust và artifact phát hành?

**Ghi nhớ:** **BuildKit cache là công cụ tăng tốc, không thay việc quản lý đầu vào.** Tổ chức Dockerfile theo **lockfile → dependencies → source → artifact**, pin base digest/dependency versions, dùng `.dockerignore` và nhập/xuất cache bằng **`--cache-from`/`--cache-to`** ở backend có permissions/retention phù hợp. Phân biệt **layer cache** với **`RUN --mount=type=cache`**; một build tốt phải đúng ngay cả khi cache rỗng. Tách **untrusted PR** khỏi protected release cache writers, không để secrets trong ARG/ENV/layers, không cho cache hit bỏ qua tests/CVE scans và luôn gắn kiểm chứng với **đúng image digest**. Hãy đo cache hit/miss bằng logs và xác minh artifact sau mỗi thay đổi đầu vào.
