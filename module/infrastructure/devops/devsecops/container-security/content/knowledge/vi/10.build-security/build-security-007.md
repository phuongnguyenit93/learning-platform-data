# Rủi ro nhiễm độc build cache và nguồn cache bên ngoài

Trong quy trình phát triển container, **build cache** thường được xem như công cụ tăng tốc: nếu một bước build không thay đổi, hệ thống cố gắng tái sử dụng kết quả đã có thay vì chạy lại. Cách tối ưu này rất hữu ích với những tác vụ tốn thời gian như cài dependency, biên dịch và tạo image đa kiến trúc. Nhưng một câu hỏi bảo mật xuất hiện: **nếu dữ liệu cache được tạo bởi một người, một CI job hoặc một registry không đáng tin, ta có thể tin kết quả được tái sử dụng đến đâu?**

Trong chương **Bảo mật build** của học phần **DEVSECOPS_CONTAINER_SECURITY**, bài học này đi sâu vào nguy cơ **nhiễm độc build cache (build cache poisoning)**, các nguồn cache bên ngoài và thiết kế luồng xác minh trước khi sử dụng cache. Đây là một phần của bảo mật container xuyên suốt thiết kế image, vulnerability scanning, SBOM, bảo vệ registry, quản lý secrets, giới hạn đặc quyền Linux, chính sách Kubernetes, runtime monitoring và ứng phó sự cố. Build cache được xem như **đầu vào chuỗi cung ứng cần phân định mức tin cậy**, không chỉ một tối ưu hiệu năng.

> **Nguyên tắc chính:** Cache có thể giúp build nhanh hơn nhưng không được phép trở thành đường tắt bỏ qua nguồn gốc, quyền truy cập, kiểm tra dependency, quét lỗ hổng hoặc phê duyệt release. **Chỉ import cache từ ranh giới tin cậy phù hợp; chỉ export những gì được phép chia sẻ; và xác minh final artifact độc lập với việc cache có hit hay không.**

Các ví dụ sử dụng repository, registry, CI và digest **giả định**. Những giá trị như `registry.example.test`, `<DIGEST_DA_XAC_MINH>`, `<CI_ID>` không phải endpoint hoặc artifact thật. Chỉ thực hiện lệnh build/registry trong môi trường được cấp phép; không cấp Docker socket rootful, credential production hoặc quyền sửa cache chung chỉ để thử nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích BuildKit layer cache, cache mounts, inline/registry/local/CI remote cache và phân biệt chúng với dependency cache, image registry và build artifacts.
2. Mô tả một cache hit/invalidated cache được quyết định bởi những thông tin nào; hiểu giới hạn khi package manager, network, secret và thời gian không nằm đầy đủ trong cache key.
3. Mô hình hóa điều kiện để cache poisoning hoặc cache contamination làm sai kết quả build; xác định **ai được ghi, ai được đọc và cache dùng cho job có mức tin cậy nào**.
4. Phân biệt cache không đáng tin, cache bị chiếm, cache quá cũ và cache rò dữ liệu; biết tại sao một digest đúng chưa chứng minh nguồn cache đáng tin.
5. Phân tích khác biệt giữa export `mode=min`/`mode=max`, cache dùng chung đa nhánh và cơ chế `RUN --mount=type=cache`.
6. Thiết kế CI/CD tách cache cho pull request không tin cậy với release, giới hạn registry/IAM, ký và lưu provenance cho final image, kiểm tra vulnerability/SBOM sau build.
7. Thực hiện lab kiểm tra cache hit, cache invalidation và cache isolation an toàn trên môi trường được phép; lập runbook khi nghi cache bị nhiễm độc.

## 1. Build cache là gì? Phân biệt các loại cache trước khi đánh giá rủi ro

### 1.1. Tại sao builder cần cache?

Giả sử Dockerfile có bước cài package và biên dịch:

~~~dockerfile
# Ví dụ ý tưởng; BASE_IMAGE phải được truyền theo digest đã phê duyệt.
ARG BASE_IMAGE
FROM ${BASE_IMAGE} AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/server ./cmd/server
~~~

Nếu source code thay đổi một file ứng dụng nhưng `go.mod`/`go.sum` không thay, builder có thể sử dụng lại một số kết quả liên quan đến dependency hoặc các bước trước đó. Không phải toàn bộ Dockerfile đều phải chạy từ đầu.

Tuy nhiên `go mod download` còn phụ thuộc module registry/proxy, nội dung dependency và điều kiện mạng. **Cache hit cho biết builder cho rằng có thể tái sử dụng một kết quả**, không tự chứng minh dependencies đó được tải từ publisher đáng tin hoặc kết quả không bị sửa ở lần build trước.

### 1.2. Các loại cache hay bị đánh đồng

| Loại | Ví dụ | Mục đích | Ranh giới bảo mật cần xét |
| --- | --- | --- | --- |
| **Instruction/layer cache** | Kết quả một bước `RUN`, `COPY` trong build graph | Tránh tái thực thi các bước tương đương | Ai tạo result, cache key, nội dung lớp/artifact |
| **BuildKit cache mount** | `RUN --mount=type=cache,target=/root/.cache/go-build` | Giữ dữ liệu tạm có thể ghi qua nhiều lệnh/build | Ai cùng truy cập mount, tên `id`, permissions, nhiễm dữ liệu |
| **Dependency/package cache** | npm cache, pip wheel cache, Maven `.m2`, Go build/module cache | Tránh tải hoặc biên dịch lại dependencies | Package hashes/signatures, lockfile, cache path và nguồn download |
| **Remote build cache** | `--cache-from type=registry,...`, CI cache backend | Nhập kết quả build từ job/machine khác | Quyền push/pull, provenance, integrity, tenant isolation |
| **Inline cache metadata** | Cache metadata gắn với image | Hỗ trợ builder tái sử dụng các kết quả | Ai kiểm soát image và metadata, nguồn image được verify không |
| **Runner/workspace cache** | Thư mục cache của hệ thống CI | Tái dùng dữ liệu qua jobs | Branch/PR permissions, shared runners, cache key |
| **Final image/registry artifact** | `repo@sha256:...` | Phân phối image sản phẩm | Chữ ký, SBOM, provenance, registry IAM, admission |

Mỗi loại có cách import/export, kiểm soát và lưu giữ khác nhau. **Không mặc định** mọi dữ liệu của `RUN --mount=type=cache` được xuất sang remote layer cache qua `--cache-to`; cache mounts có cơ chế vòng đời riêng, tùy builder/backend. Ngược lại, `mode=max` có thể export kết quả lớp trung gian, dù lớp đó không xuất hiện trong filesystem của final image.

### 1.3. Cache hit khác với dùng image đã ký

Khi builder báo `CACHED`, đó là quyết định của hệ thống cache theo build graph và thông tin nó có. Một final image được ký sau build là một artifact khác: chữ ký có thể xác nhận ai đã ký digest final, nhưng **không tự xác nhận** mọi cache record đã được nhập từ một nguồn đáng tin.

Ba câu hỏi phải kiểm tra độc lập:

1. **Content identity:** object/layer/cache result này có đúng digest được tham chiếu không?
2. **Source trust:** principal/pipeline nào tạo và được quyền xuất bản cache đó?
3. **Release trust:** final image tạo ra từ cache có đáp ứng policy nguồn image, dependency, provenance, SBOM/CVE và kiểm thử không?

## 2. BuildKit quyết định tái sử dụng kết quả như thế nào?

### 2.1. Cache key là một phần mô hình tính toán

Builder thường xây dựng graph các thao tác: `FROM`, `COPY`, `RUN`, build args và các mount/inputs có liên quan. Một kết quả có thể được cache nếu các thông tin đầu vào mà builder dùng để xác định kết quả **phù hợp với cache record đã có**. Quy tắc cụ thể phụ thuộc builder, Dockerfile frontend, loại operation và phiên bản.

Không nên coi cache key là một checksum hoàn chỉnh của **mọi sự thật bên ngoài**. Đặc biệt:

- `RUN apt-get update` không nhất thiết được thực thi lại chỉ vì registry package có bản cập nhật.
- Nội dung response từ một URL hoặc thay đổi ở dịch vụ bên ngoài thường không tự được đưa vào key nếu Dockerfile không khai báo cơ chế tương ứng.
- Với `COPY`/`ADD`, builder kiểm tra nội dung và metadata liên quan; modification time đơn lẻ của file thường không phải yếu tố làm invalidated cache theo semantics BuildKit thông dụng.
- Bí mật được cung cấp bằng `RUN --mount=type=secret` không tự khiến cache invalidated khi **giá trị secret** thay đổi.
- Cache mount là vùng mutable để công cụ bên trong `RUN` sử dụng; không nên coi tất cả byte trong cache mount là input sạch đã hash và được pin.

### 2.2. Vì sao lệnh đã đổi dữ liệu ngoài vẫn có thể nhận cache hit?

Ví dụ:

~~~dockerfile
# ANTI-PATTERN về cập nhật: một bước tách riêng không có input đổi.
RUN apt-get update
RUN apt-get install -y curl
~~~

Khi chạy lại cùng build graph, builder có thể tái sử dụng kết quả của `RUN apt-get update` mà không liên hệ repository. Bước sau có thể dùng metadata cũ hoặc được cache riêng. Việc đổi thời điểm chạy **không bảo đảm** package list được làm mới.

Thông thường trên Debian-derived images, nên gộp cập nhật chỉ mục và cài package trong cùng `RUN` và sử dụng repository/phiên bản/nguồn được quản lý:

~~~dockerfile
# Ví dụ pattern, chưa pin package/snapshot; vẫn cần policy updates.
RUN apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates && \
    rm -rf /var/lib/apt/lists/*
~~~

Gộp giúp tránh một phần lỗi metadata stale khi thay package list trong instruction, **nhưng không tự kích hoạt rebuild mỗi khi có CVE hoặc repository thay đổi**. Cần lịch rebuild, cập nhật digest và chính sách dependency/snapshot thích hợp.

### 2.3. Cache invalidation có thể lan theo graph

Nếu một operation upstream thay đổi, những operation phụ thuộc vào output của nó có thể cần chạy lại. Ví dụ:

~~~mermaid
flowchart TD
    BASE["FROM base@digest"]
    DEPS["COPY lockfile / dependency manifests"]
    INSTALL["RUN install dependencies"]
    SRC["COPY source"]
    BUILD["RUN build app"]
    OUT["Final artifact"]
    BASE --> DEPS --> INSTALL --> SRC --> BUILD --> OUT
    CHANGE["Thay source"] -.-> SRC
    LOCK["Thay lockfile"] -.-> DEPS
~~~

Trong mô hình này, sửa source thường không bắt buộc cài lại dependencies nếu các inputs trước đó không đổi. Nhưng dependency cache vẫn cần kiểm soát integrity, nguồn package và quyền truy cập. **Cache giúp giảm công việc**, không chuyển trách nhiệm xác minh dependencies sang builder.

### 2.4. Khác biệt giữa cache cũ và cache nhiễm độc

- **Stale cache:** kết quả cũ nhưng được tạo hợp lệ trước đây, hiện thiếu bản vá hoặc không còn phù hợp yêu cầu.
- **Accidental contamination:** dùng nhầm cache giữa branches/platforms/tenants, làm kết quả build sai mà không có attacker.
- **Poisoned cache:** một actor cố ý làm cho builder tái sử dụng kết quả hoặc dữ liệu cache không đúng kỳ vọng nhằm thay đổi output, làm sai kiểm chứng hoặc tác động bảo mật.
- **Compromised cache backend:** người/credential không được phép kiểm soát cache ref, object hoặc chính sách truy cập.
- **Cache data leakage:** artifacts/logs/intermediate layers/metadata nhạy cảm được export hoặc đọc qua cache.

Không đồng nhất các tình huống. Dấu hiệu cache hit bất thường có thể là bug/cấu hình chứ chưa phải tấn công; cần bằng chứng trước khi kết luận.

## 3. Threat model cho nguồn cache

### 3.1. Tài sản nào phải bảo vệ?

| Tài sản | Nếu cache bị điều khiển/đọc sai | Bằng chứng và kiểm soát |
| --- | --- | --- |
| Binary ứng dụng | Byte output khác source/build được duyệt | Build provenance, artifact digest, kiểm thử và reproducibility checks |
| Package dependencies | Package hoặc toolchain không đúng lockfile | Integrity hashes, signed metadata, trusted registries, SBOM |
| Build layers | Layer chứa mã/file cấu hình không mong muốn | OCI digest, image scan, trusted cache writer và audit |
| CI credentials | Token/SSH key/cloud secret bị lộ qua layer/cache | Secret mounts, redaction, token scope, revoke/audit |
| Builder/workspace | Job không tin cậy dùng dữ liệu hoặc cache của job release | Runner isolation, cache namespace, IAM |
| Registry/cache store | Cache ref bị ghi đè, object bị xóa hoặc retention sai | Protected refs, audit logs, scoped push/pull, backup |
| Release image | Final digest được ký dù materials không được duyệt | Input policy, trusted builder, provenance, final verification |
| Kubernetes workload | Container chạy image không đúng dự kiến | Image digest pinning, admission, runtime inventory |

### 3.2. Tác nhân và điều kiện

Một actor có thể là:

- Contributor gửi pull request từ fork hoặc branch chưa đáng tin.
- Một repository/team khác dùng chung runner hoặc cache namespace.
- Một job CI bị chiếm bởi dependency/script build.
- Người có quyền push vào registry cache ref hoặc quản lý CI cache settings.
- Bên quản lý dịch vụ cache ngoài hệ thống với phạm vi quyền không tương thích policy.
- Một sai sót cấu hình làm cache của staging/PR được promote vào release.

Một actor **không tự nhiên tạo được cache poisoning chỉ vì biết tên cache**. Thường cần khả năng ghi object/cache record, thao túng pipeline chọn cache, kiểm soát build inputs tạo ra cache, hoặc khai thác lỗi ở builder/backend. Đánh giá rủi ro phải nêu **đường quyền cụ thể** và **quy trình nào tin cache đó**.

### 3.3. Trust boundary điển hình

~~~mermaid
flowchart LR
    PR["Untrusted PR / contributor"]
    PRCI["PR build job"]
    PRCACHE["PR cache namespace"]
    MAIN["Protected main / release job"]
    RELCACHE["Protected release cache"]
    SIGN["Signing + registry publish"]
    REG["Release artifact registry"]
    RUN["Production runtime"]
    PR --> PRCI --> PRCACHE
    MAIN --> RELCACHE
    RELCACHE --> MAIN
    MAIN --> SIGN --> REG --> RUN
    PRCACHE -. "Không import vào protected release" .-> MAIN
~~~

Đường chấm là **ranh giới nên chặn bằng policy**: cache được tạo từ job chạy mã PR không tin cậy không được mặc nhiên trở thành input của job phát hành có signing/registry credentials. Các nền tảng CI có semantics chia sẻ cache khác nhau; phải review quyền thực tế theo provider và cấu hình, không chỉ tên key.

### 3.4. Các câu hỏi thiết yếu khi review

1. **Ai có thể ghi vào cache?** User, CI job, branch, runner, repository, service account nào?
2. **Ai import cache?** Pull request, development, protected main, release, production rebuild?
3. **Cache có được chia namespace theo mức tin cậy?** Có phân biệt repo, branch, platform, environment, builder version và artifact target?
4. **Điều gì bảo vệ integrity?** Content digest, quyền registry, signature/attestation nếu policy thực sự hỗ trợ?
5. **Điều gì bảo vệ authenticity?** Cache có từ builder/CI đáng tin hay chỉ có ref `cache:latest`?
6. **Cache chứa gì?** Final layers, intermediate stage layers, package cache, generated binaries, logs, metadata?
7. **Ai có thể đọc?** Một PR fork có thể đọc intermediate layers của release không?
8. **Nếu cache không sẵn sàng thì sao?** CI có fallback cold build an toàn, hay bỏ qua kiểm chứng?
9. **Phát hiện và khôi phục thế nào?** Registry audit, cache retention, build materials, re-scan, rebuild độc lập?

### 3.5. Attack tree ở mức phòng thủ

~~~mermaid
flowchart TD
    ROOT["Release sử dụng kết quả cache không đáng tin"]
    A["Actor kiểm soát cache hoặc output của job ghi cache"]
    B["Protected job được cấu hình import nguồn đó"]
    C["Cache record/data ảnh hưởng build graph"]
    D["Thiếu kiểm chứng output/materials"]
    ROOT --> A
    ROOT --> B
    ROOT --> C
    ROOT --> D
    X["Defenses: IAM, namespace, policy, isolated builder"]
    Y["Defenses: scan/attest/test/rebuild comparison"]
    A -.-> X
    B -.-> X
    C -.-> Y
    D -.-> Y
~~~

Một rủi ro nghiêm trọng thường đòi **nhiều điều kiện đồng thời**. Content-addressing có thể giúp phát hiện bit bị sửa trái hash, nhưng **không ngăn** người có quyền ghi xuất bản một kết quả độc hại mới với digest hợp lệ của chính nó. Phải kiểm soát **nguồn và quyền của người xuất bản cache**, không chỉ checksum.

## 4. Các nguồn cache bên ngoài trong Docker BuildKit và CI

BuildKit có nhiều backend import/export cache, tùy phiên bản Buildx, builder driver, storage backend và môi trường CI. Không phải mọi backend đều có sẵn trên mọi máy; trước khi áp dụng phải kiểm tra **hỗ trợ thực tế, quyền truy cập, phạm vi chia sẻ và khả năng lưu giữ artifact**.

### 4.1. Cache trong registry

Một ví dụ cú pháp phổ biến (chỉ dùng khi registry/credentials thuộc môi trường lab hoặc hệ thống được phê duyệt):

~~~sh
# Đường dẫn chỉ minh họa; cần thay bằng registry và image thật.
docker buildx build \
  --cache-from type=registry,ref=registry.example.test/cache/orders-api:main-amd64 \
  --cache-to type=registry,ref=registry.example.test/cache/orders-api:main-amd64,mode=max \
  --tag registry.example.test/apps/orders-api:<RELEASE_TAG> \
  --push .
~~~

Ở đây:

- `--cache-from` mô tả nguồn import cache records.
- `--cache-to` mô tả đích export cache sau build.
- `ref=...` là tên tham chiếu trong registry cache, **có thể bị thay đổi nếu bên giữ quyền push cho phép**.
- `mode=max` có thể export nhiều kết quả build trung gian hơn `mode=min`.
- `--tag`/`--push` liên quan **final image**, không phải bằng chứng cache đã được xác minh.

Lệnh này **chưa phải pipeline an toàn**: thiếu bước xác thực publisher, policy IAM, kiểm tra digests, scan/attestation, quyền CI, platform và bảo vệ cache ref. Không chạy nguyên trạng; `<RELEASE_TAG>` là placeholder. Đặc biệt, không để PR không tin cậy có quyền ghi vào ref cache mà release sẽ import.

### 4.2. Inline cache

Inline cache là cách đưa metadata cache vào thông tin được phân phối cùng image theo khả năng builder. Khi người dùng import cache từ image đó, họ đang tin **nguồn image và metadata cache** liên quan. Một số thiết lập BuildKit/Buildx hỗ trợ:

~~~sh
# Cú pháp định hướng; dùng trong pipeline được phép khi backend hỗ trợ.
docker buildx build \
  --cache-to type=inline \
  --tag registry.example.test/apps/orders-api:<RELEASE_TAG> \
  --push .
~~~

Theo semantics phổ biến, inline cache phù hợp mức cache tối thiểu cho kết quả image; các trường hợp cần cache trung gian sâu hơn có thể cần backend riêng. Cần kiểm tra phiên bản builder và cách import tương ứng. Việc image mang chữ ký không có nghĩa một consumer đã thực sự verify chữ ký đó trước khi import cache; **policy phải được thực thi**, không chỉ tồn tại ở tài liệu.

### 4.3. Local cache directory

BuildKit có thể import/export cache qua thư mục:

~~~sh
# Chỉ thực hiện trong workspace lab có quyền, không trỏ tới thư mục hệ thống.
docker buildx build \
  --cache-from type=local,src=./.build-cache \
  --cache-to type=local,dest=./.build-cache-export,mode=min \
  --tag orders-api:lab .
~~~

Ví dụ dùng hai đường dẫn khác nhau để minh họa import và export. Khi đưa vào CI, cần xác định thư mục thuộc runner nào, có được upload qua cache action không và ai có thể chỉnh nội dung. Không ghi lên một thư mục cache dùng chung có dữ liệu quan trọng mà không có quy trình quản lý.

Rủi ro thường gặp:

- Nhiều repo hoặc tenant dùng chung một đường dẫn cache writable.
- Job từ nhánh không tin cậy được chạy trên cùng runner và có thể ảnh hưởng dữ liệu được release job tái sử dụng.
- Cache dir được nén/upload bởi CI mà không áp policy secrets hoặc artifact retention.
- Xóa/GC cache không đồng bộ gây lỗi availability, kích hoạt fallback build không kiểm chứng.

### 4.4. CI cache backend như GitHub Actions

BuildKit/Buildx có thể tích hợp backend cache của một số nền tảng CI (chẳng hạn kiểu `gha`), nhưng **cách cấp token và phạm vi đọc/ghi phụ thuộc CI provider, repository, workflow, branch/ref, action version và chính sách bảo vệ**. Không nên khẳng định “PR không bao giờ đọc được cache main” hoặc “mọi branch đều ghi được cache main” nếu chưa kiểm tra cấu hình thực.

Câu hỏi cần đặt ra:

1. Cache được gắn namespace/key/scope nào?
2. Fork PR được phép **restore/import** cache từ nhánh mặc định không?
3. PR có thể **save/export** vào cùng scope mà protected release đọc không?
4. Ai có quyền sửa workflow/action hoặc export thêm cache backend?
5. Runner là hosted ephemeral hay self-hosted persistent? Có chia sẻ daemon/buildkit state không?
6. Cache key và restore fallback có vô tình lấy cache của trust tier cao/thấp khác nhau không?
7. Khi token/permission thay đổi, cache cũ có thể tiếp tục được sử dụng không?

Nhà cung cấp CI có thể thay đổi quy định cache theo phiên bản và tính năng; bản thiết kế phải xác minh tài liệu hiện hành và kiểm thử với repository thử nghiệm, không suy từ một ví dụ YAML cũ.

### 4.5. Object storage và backend từ xa khác

Một số builder có thể hỗ trợ cache qua object storage như S3, Azure Blob hoặc backends tùy biến. Trong trường hợp đó cần:

- Xác định bucket/container, region/endpoint, account IAM và trust zone.
- Phân quyền upload/delete/list/get theo repository, branch và môi trường.
- Bảo vệ connection qua TLS và cơ chế mã hóa at-rest phù hợp chính sách.
- Cấu hình object versioning, retention, lifecycle/garbage collection và audit access.
- Không dùng một credential có quyền cả build cache, signing key, secrets và release artifacts.
- Biết cache ref/object nào tương ứng build, platform, source commit và builder version.

Object storage mã hóa at-rest vẫn có thể lưu **dữ liệu độc hại hoặc nhạy cảm** nếu pipeline xuất sai; mã hóa không chứng minh publisher đáng tin.

### 4.6. Bảng so sánh nguồn cache

| Nguồn | Ai thường có thể chia sẻ? | Rủi ro nổi bật | Kiểm soát trọng tâm |
| --- | --- | --- | --- |
| Local BuildKit state | Jobs dùng chung builder/daemon | Cross-job contamination và cache GC | Builder isolation, rootless/permissions theo điều kiện |
| Local directory | Jobs có quyền trên đường dẫn | Sửa nội dung, đọc layers, overwrite | Per-repo directory, ACL, sandbox, dọn sau job |
| Registry cache | Principal có quyền pull/push ref | Mutable ref, IAM quá rộng, export intermediate layers | Cache repo riêng, immutable promotion hoặc protected refs, audit |
| Inline cache | Consumer dùng image làm nguồn cache | Tin image/metadata chưa verify | Image digest/signature policy, trusted source |
| CI cache service | Workflows, branches, fork PR theo provider | Restore scope rộng, cache key nhầm, token leakage | Phân tier, review provider semantics, environment protections |
| Object storage | Users/roles có quyền bucket/prefix | Bucket shared, IAM, retention, object versioning | Prefix isolation, role-based IAM, audit, expiry |
| Dependency tool cache | Jobs chạy cùng toolchain/path | Package/toolchain contamination | Lockfiles, hash verification, provenance, cache segregation |

**Đừng chỉ nhìn loại backend.** Một cache registry được quản lý rất chặt có thể đáng tin hơn local directory trên runner dùng chung; ngược lại một cache registry với push permission rộng có thể nguy hiểm hơn một cache per-job cô lập.

## 5. Export `mode=min` và `mode=max`: phạm vi dữ liệu thay đổi

### 5.1. Hai cách xuất kết quả

Với một số cache exporters như registry/local, BuildKit hỗ trợ những chế độ thường gọi là:

- **`mode=min`:** export những kết quả cache liên quan đến final image/layers theo cách builder hỗ trợ.
- **`mode=max`:** export thêm cache cho nhiều intermediate steps/stages, giúp những lần build sau có thể reuse sâu hơn.

`mode=max` có thể giảm đáng kể thời gian build, nhất là với multi-stage Dockerfiles. Nhưng nó cũng **tăng phạm vi dữ liệu có khả năng được lưu ở cache backend**. Một stage chứa compiler, private source, generated files, package downloads hoặc dữ liệu nhạy cảm có thể bị export thành cache record/layer dù không hiện diện trong final runtime image.

### 5.2. Ví dụ multi-stage có bề mặt rủi ro

~~~dockerfile
# Chỉ minh họa phạm vi dữ liệu, không build nguyên trạng.
ARG BUILDER_BASE
ARG RUNTIME_BASE
FROM ${BUILDER_BASE} AS builder
WORKDIR /src
COPY . .
RUN compile-app -o /out/server

FROM ${RUNTIME_BASE} AS final
COPY --from=builder /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Final image có thể chỉ chứa runtime và binary, trong khi builder stage có source, intermediate objects và build tools. Nếu cache exporter ở `mode=max` lưu những kết quả trung gian vào registry có quyền đọc quá rộng, **người được quyền pull cache có thể truy cập dữ liệu trung gian** tùy nội dung và định dạng export.

**Quyết định:** cần performance gain của `mode=max` hay không, dữ liệu trung gian có nhạy cảm không, ai đọc cache, và có một backend private với policy đủ chặt không? `mode=min` giảm bề mặt trong nhiều trường hợp nhưng **không phải công cụ DLP**: nếu secret đã bị ghi vào final layer hoặc cache record được xuất, nó vẫn có thể bị lộ.

### 5.3. Những hiểu lầm về `mode=max`

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Final image không chứa source nên cache cũng không thể chứa source.” | Intermediate cache có thể lưu các stage/layers khác final. |
| “Dùng `mode=min` là chắc chắn không rò secret.” | Nếu secret bị đưa vào final image hoặc metadata, vẫn có rủi ro. |
| “Cache registry được mã hóa nên ai đọc cũng an toàn.” | IAM/visibility quyết định ai có thể đọc, còn encryption không sửa dữ liệu. |
| “Xóa file secret trong một `RUN` sau là đủ.” | Secret từng nằm trong layer trước vẫn có thể có mặt trong layer/cache. |
| “`--cache-to` chỉ xuất metadata, không liên quan nội dung.” | Tùy exporter/mode, cache có thể tham chiếu tới hoặc chứa layers và kết quả trung gian. |

### 5.4. Chọn chế độ theo trust zone

- **PR công khai/không tin cậy:** không export vào cache repo release; cân nhắc cache per-job/per-PR giới hạn quyền và retention, không chứa credential.
- **Protected main:** có thể export cache riêng chỉ những job protected mới được ghi; kiểm soát ai có quyền đọc trung gian.
- **Release builder:** nếu cần `mode=max`, ưu tiên backend private với IAM tách biệt, audit và expiry phù hợp dữ liệu.
- **Prod image:** ký, scan và deploy **final digest**, không dùng cache tag làm deployment artifact.

Không chọn `mode=max` hoặc `mode=min` theo thói quen; quyết định dựa trên **dữ liệu thực tế** trong các stage và đường đọc/ghi được kiểm soát.

## 6. `RUN --mount=type=cache`: cache mutable không đồng nghĩa cache lớp image

### 6.1. Cache mount trong Dockerfile

BuildKit hỗ trợ dạng cache mount khi Dockerfile frontend/builder tương thích. Ví dụ:

~~~dockerfile
# Đường cache này phục vụ Go build và có thể được tái sử dụng giữa builds.
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -trimpath -o /out/server ./cmd/server
~~~

Nội dung dưới cache mount có thể tồn tại giữa những lần thực thi build, tùy môi trường builder và chính sách GC. Nó khác một lớp filesystem cuối được commit vào image: phần dữ liệu trong cache mount **không mặc nhiên được đưa vào final image layer**. Dẫu vậy, công cụ trong `RUN` có thể **đọc cache mount và ghi kết quả vào /out/server**; nếu cache bị điều khiển, output vẫn có thể bị ảnh hưởng.

### 6.2. Các lựa chọn quan trọng: `id`, `sharing`, `uid`/`gid`, `mode`

Một mẫu minh họa:

~~~dockerfile
RUN --mount=type=cache,id=orders-go-cache-v1,target=/root/.cache/go-build,sharing=locked \
    go build -trimpath -o /out/server ./cmd/server
~~~

Các thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa khái quát | Cần đánh giá |
| --- | --- | --- |
| `target` | Path cache xuất hiện trong step | Tool nào đọc/ghi, có lẫn secret không |
| `id` | Danh tính vùng cache để reuse | Có chia sẻ bất ngờ giữa dự án/tenant không |
| `sharing=shared` | Cho phép nhiều writer truy cập trong điều kiện backend hỗ trợ | Tool có an toàn khi ghi đồng thời không |
| `sharing=locked` | Điều phối để tránh truy cập đồng thời không phù hợp | Giảm race, **không** xác minh integrity |
| `sharing=private` | Tạo vùng cache riêng khi có nhu cầu concurrent access | Không thay phân quyền cross-job/tenant ở tầng backend |
| `uid`/`gid`/`mode` | Điều chỉnh owner/mode khi tạo cache directory theo semantics | Không cấp quyền ghi rộng hoặc group nhạy cảm |

`sharing=locked` hữu ích với tool không hỗ trợ ghi đồng thời vào cùng cache directory, nhưng **không bảo vệ khỏi cache có nội dung độc hại hoặc quá cũ**. Tên `id` cần có scope theo workload/trust tier; không nên dùng cùng ID tùy tiện giữa code không tin cậy và release.

### 6.3. Tính chất “cache nên xóa được”

Ứng dụng và công cụ build nên hoạt động đúng khi cache mount trống, bị GC hoặc không import được. Nếu build chỉ thành công khi có cache từ một runner cụ thể, đó là dấu hiệu **phụ thuộc không được khai báo**.

Nguyên tắc:

1. Cache là tối ưu, **không phải nguồn dữ liệu đúng duy nhất**.
2. Artifact và dependency phải có nguồn, version/hash hoặc chữ ký độc lập theo policy.
3. Build sạch (cold build) có thể tạo output tương đương trong điều kiện đã khóa.
4. Kết quả warm build và cold build phải được so sánh nếu cần độ bảo đảm cao.
5. Không dùng cache mount để lưu signing key, kubeconfig, cloud token hoặc secrets dài hạn.

### 6.4. Thận trọng với package managers

Các tool như pip/npm/Maven/Go thường có cơ chế cache riêng và có thể kiểm tra integrity theo lockfiles/hashes. Nhưng phạm vi bảo vệ khác nhau. Không được kết luận “package manager có checksum” là không thể nhiễm độc nếu:

- Lockfile thiếu hoặc có wildcard/semver range rộng.
- Package tarball/script được tải từ nguồn không tin cậy.
- Postinstall/build scripts thực thi mã trong CI.
- Cache path được chia sẻ giữa tenant và tool/plugin có lỗi xác minh.
- Nhà cung cấp registry hoặc signing identity bị chiếm.

Nên kết hợp dependency locking, integrity/signature verification phù hợp hệ sinh thái, repository allowlist, cô lập cache namespace và giới hạn credentials của build.

### 6.5. Quyền root và quyền non-root với cache mount

Một stage có thể chạy `USER 10001:10001`, trong khi cache directory được tạo với owner root. Khi đó build có thể lỗi `permission denied` dù source và Dockerfile đúng. Builder có thể hỗ trợ cấu hình `uid`, `gid` và `mode` trên cache mount để phù hợp process:

~~~dockerfile
# MẪU: dùng UID/GID theo chính sách của stage, tránh chmod 0777.
USER 10001:10001
RUN --mount=type=cache,id=orders-pip-10001,target=/home/app/.cache/pip,uid=10001,gid=10001,mode=0750 \
    python -m pip wheel --wheel-dir /tmp/wheels -r requirements.txt
~~~

Điều kiện: `/home/app` và `/tmp/wheels` phải writable đúng nhu cầu, dependencies/requirements đã được kiểm soát, và image có Python/pip. **Không chạy nguyên trạng** nếu chưa có base, packages và môi trường lab. Việc sửa quyền cache mount giúp giải quyết lỗi DAC, **không** làm cache tự trở nên đáng tin.

## 7. Secret, SSH và dữ liệu riêng tư trong build cache

### 7.1. Tại sao secret leakage qua cache nguy hiểm?

Một token registry, cloud key, SSH private key hoặc file `.env` có thể bị đặt vào image/layer/intermediate artifact nếu dùng sai `COPY`, `ARG`, `ENV` hoặc lệnh `RUN`. Khi export cache ra registry/CI service, phạm vi đọc dữ liệu có thể rộng hơn phạm vi người có quyền build hoặc release.

Rủi ro tồn tại ngay cả khi final runtime image không chứa file secret. Việc xóa secret ở một layer sau **không đảm bảo** nội dung trước đó đã bị loại khỏi cache/layer history.

### 7.2. Anti-pattern: copy credential rồi xóa

~~~dockerfile
# KHÔNG LÀM: ví dụ minh họa lộ dữ liệu trong layer.
COPY ./deploy-token.txt /tmp/deploy-token.txt
RUN build-tool --token-file /tmp/deploy-token.txt
RUN rm -f /tmp/deploy-token.txt
~~~

Các bước này có thể khiến token tồn tại ở layer/intermediate cache, đặc biệt khi export nhiều stage hoặc cache records. **Không dùng lệnh trên với token thật**. Nếu đã từng thực hiện, cần xử lý như nguy cơ lộ credential: giới hạn phát hành, thu hồi/rotate, đánh giá registry/CI cache retention và điều tra ai có thể đọc.

### 7.3. Dùng BuildKit secret mount

Khi builder/frontend hỗ trợ, đưa secret vào một `RUN` bằng mount chuyên biệt, thay vì bake vào image:

~~~dockerfile
# MẪU: secret được cung cấp qua CI; id phải được cấu hình phù hợp.
RUN --mount=type=secret,id=repo_token,required=true \
    private-package-tool --credential-file /run/secrets/repo_token
~~~

Ví dụ mô tả cơ chế; `private-package-tool` chỉ là tên giả. Secret mount thường được thiết kế để secret không tự xuất hiện trong committed layer. **Nhưng chương trình trong `RUN` vẫn có thể copy secret vào filesystem output, in ra logs hoặc gửi qua network**. Do đó cần tin tool/script đang chạy, hạn chế quyền token, CI egress và audit.

### 7.4. Nội dung secret không tự làm invalidated layer cache

Một chi tiết dễ bỏ sót: thay giá trị của secret được mount thường **không tự làm thay cache key của một `RUN`**. Nếu build result phụ thuộc vào giá trị secret (ví dụ token quyết định tập package/private repository hoặc license cấp quyền) thì cache cũ có thể được reuse sau rotation.

Nên thiết kế sao cho output không phụ thuộc vào secret **ngoài quyền truy cập**, và dependency vẫn được pin bằng version/hash/artifact digest. Khi cần buộc rebuild có chủ đích, dùng một giá trị build arg **không nhạy cảm** để thay cache key theo chính sách, không đưa chính secret vào `ARG`. Sau đó vẫn phải scan/verify output.

### 7.5. SSH mount cũng là quyền truy cập cần giới hạn

`RUN --mount=type=ssh` có thể cho phép build sử dụng SSH agent trong một operation mà không copy private key vào layer. Nhưng điều đó vẫn trao quyền xác thực tới nguồn mà agent cho phép. Không dùng SSH mount cho mã build/PR không đáng tin hoặc truyền agent có quyền production không cần thiết.

Với private modules/dependencies, nên:

- Chọn credential read-only, scope hẹp cho đúng repository.
- Ràng buộc host key và nguồn package theo chính sách.
- Không ghi SSH agent socket/private key vào cache hoặc log.
- Không dùng một credential signing/deploy cho bước dependency download.
- Thu hồi token/key khi nghi bị lạm dụng, kể cả final image không chứa secret.

### 7.6. Kiểm soát dữ liệu xuất qua cache

Trước khi bật external cache cho một Dockerfile:

1. Kiểm tra mọi `COPY`/`ADD` có đưa secret, source nội bộ hoặc credential vào builder không.
2. Kiểm tra `RUN` scripts không in secret, lưu `.npmrc`, `pip.conf`, cloud config hoặc SSH key vào layer.
3. Đánh giá phạm vi `mode=min`/`mode=max` và nguồn đọc cache.
4. Kiểm tra context `.dockerignore`, file permissions và tác dụng của multi-stage build.
5. Kiểm tra cache backend retention, public/private visibility, IAM, encryption và audit.
6. Nếu xảy ra lộ dữ liệu, thu hồi/rotate secret và điều tra cache copies, không chỉ xóa final image.

**Không phải mọi artifact cache đều nhạy cảm**, nhưng một khi cache có thể chứa dữ liệu trung gian, phải đánh giá theo mức nhạy cảm cao nhất có khả năng tồn tại trong đó.

## 8. Sáu kịch bản rủi ro nhiễm độc build cache

Những kịch bản sau nhằm hướng dẫn phòng thủ và điều tra. Không thể kết luận một builder cụ thể dễ bị nhiễm độc chỉ vì có cache. Mỗi trường hợp phải kiểm tra **năng lực của actor, quyền ghi cache và điều kiện builder có thể tái sử dụng nội dung**.

### 8.1. Kịch bản A — Cache từ PR chưa tin cậy được release job import

**Bối cảnh:** nhóm muốn tăng tốc CI và dùng một cache ref chung cho build từ fork PR, nhánh chính và release. Job PR chạy mã chưa được review, trong khi release job có quyền ký và push image production.

- **Điểm vào:** mã/scripts của PR và quyền export cache của PR job.
- **Điều kiện cần:** PR có thể ghi vào nguồn/cache scope được release import, hoặc có quyền thay lựa chọn source cache của release.
- **Rủi ro:** release builder có thể sử dụng kết quả hoặc dependency data do job không tin cậy tạo khi các điều kiện cache reuse phù hợp; trường hợp nghiêm trọng có thể làm sai final artifact.
- **Bằng chứng:** CI workflow effective permissions, cache scope, cache ref audit, build args, source commit, builder logs, final materials.
- **Biện pháp:** không dùng PR cache làm input cho release; namespace/credential tách theo trust tier, ký/scan final image và lưu actual materials.

Không được suy rằng **mọi** PR có thể ghi cùng cache của main. Nhiều CI providers có quy tắc bảo vệ branch/cache; rủi ro xuất hiện **khi cấu hình thực tế cho phép** đường ghi/đọc không phù hợp.

### 8.2. Kịch bản B — Cache ref trong registry bị ghi đè

**Bối cảnh:** protected release import `registry.example.test/cache/orders:release`. Một credential có quyền push tới cache repository bị lộ hoặc cấp rộng cho nhiều job.

- **Điểm vào:** credential registry, người có quyền push, hoặc job bị chiếm.
- **Điều kiện:** cache ref là mutable; một principal ngoài trust tier của release có thể thay object mà ref trỏ đến.
- **Rủi ro:** builder import cache metadata/layers không do release pipeline tin cậy tạo; output hoặc availability có thể bị ảnh hưởng theo cache selection.
- **Bằng chứng:** registry push/delete events, digest trước/sau, principal, cache manifest và CI logs.
- **Biện pháp:** tách cache repo khỏi image repo, IAM write tối thiểu, protected references/immutable promotion khi phù hợp, audit và xác minh nguồn build.

Một digest hợp lệ của cache manifest chứng minh byte của **object đã nhận dạng**, không chứng minh người xuất bản object là principal được phép. Nếu công cụ không hỗ trợ xác minh chữ ký của cache record một cách tích hợp, không nên giả định việc ký final image đã giải quyết bài toán này.

### 8.3. Kịch bản C — Cache dependency dùng chung giữa nhiều tenant

**Bối cảnh:** runner self-hosted phục vụ nhiều nhóm và lưu Maven/npm/pip cache trong một thư mục dùng chung writable. Build của nhóm A tin nội dung từ cache này.

- **Điểm vào:** job nhóm B hoặc script package có quyền ghi đường cache.
- **Điều kiện:** tool lấy dữ liệu cache mà thiếu integrity verification thích hợp, hoặc package/script không được pin theo hash/nguồn.
- **Rủi ro:** dependency, plugin hoặc binary cũ/sai nguồn được sử dụng; cũng có thể là lỗi availability hoặc nondeterminism.
- **Bằng chứng:** cache filesystem ACL, UID/GID, dependency lock, hash checks, build logs, artifact outputs, runner sharing.
- **Biện pháp:** cache isolation theo tenant/repo/trust, hashes/lockfiles, không cho job không tin cậy tác động toolchain cache của release.

Không khẳng định mọi Maven/npm/Go cache đều dễ bị sửa và dùng lại: nhiều ecosystem có integrity checks giúp phát hiện nội dung sai hash. Kiểm soát phải xét **đúng tool và cấu hình**.

### 8.4. Kịch bản D — Cache chứa kết quả đã lỗi thời

**Bối cảnh:** Dockerfile pin base digest nhưng `RUN` cài package theo repository hiện hành. Build sau đó nhận layer cache hit dù upstream đã phát hành bản vá.

- **Điểm vào:** không nhất thiết có attacker; thay đổi advisory và package source ngoài cache key.
- **Điều kiện:** pipeline không định kỳ invalidated cache/rebuild từ dependency snapshot mới hoặc không re-scan image đang chạy.
- **Rủi ro:** final image vẫn mang package có lỗ hổng đã sửa; báo cáo build thành công tạo cảm giác an toàn giả.
- **Bằng chứng:** cache hit log, SBOM, package version, distro advisories, scan timestamp, base digest.
- **Biện pháp:** lịch dependency update, build lại có kiểm soát, fresh vulnerability scan và policy remediation theo rủi ro.

**Stale không phải malicious**, nhưng kết quả bảo mật có thể nghiêm trọng tương tự nếu một CVE exploitable bị giữ lại.

### 8.5. Kịch bản E — Export intermediate layers lộ mã nguồn/secret

**Bối cảnh:** multi-stage builder có source/private config. Team bật registry cache `mode=max` và dùng cùng quyền pull cho mọi contributor.

- **Điểm vào:** quyền đọc cache repository hoặc CI cache service.
- **Điều kiện:** intermediate layer thực sự chứa dữ liệu nhạy cảm; exporter lưu được và principal có thể truy cập.
- **Rủi ro:** lộ source, private package metadata, certificate hoặc credential bị bake nhầm.
- **Bằng chứng:** Dockerfile/CI cache mode, layer inventory/metadata được phép, registry IAM và audit, secret handling review.
- **Biện pháp:** không bake secrets, dùng secret mounts, thu hẹp export/visibility, review cache retention và rotate credential nếu đã lộ.

Không dùng `mode=min` như kết luận chắc chắn “không thể lộ”; phải kiểm tra **dữ liệu được ghi ở từng layer và môi trường cache thực**.

### 8.6. Kịch bản F — Cache không tương thích platform và toolchain

**Bối cảnh:** một wrapper CI hoặc dependency cache lưu binary native theo key chỉ gồm tên repo. Build trên `linux/arm64` dùng chung cache với `linux/amd64` hoặc compiler khác version.

- **Điểm vào:** thiết kế cache key thiếu OS/architecture/compiler/target variant.
- **Điều kiện:** công cụ build hoặc wrapper tiêu thụ cached output không kiểm tra architecture/ABI/hash tương ứng.
- **Rủi ro:** lỗi chạy, output không đúng platform, nondeterminism hoặc lỗ hổng từ thành phần sai.
- **Bằng chứng:** effective CI cache keys, target platform, toolchain version, checksum, binary architecture.
- **Biện pháp:** scope cache theo target/toolchain và kiểm tra output; không nhầm lỗi cache-key bên ngoài với hành vi mặc định của BuildKit vốn có thể quản lý platform trong build graph.

### 8.7. Xếp mức ưu tiên theo ranh giới tin cậy

| Phát hiện | Ưu tiên rà soát | Lý do |
| --- | --- | --- |
| PR không tin cậy có thể ghi nguồn cache dùng bởi release/signing job | **Cấp thiết** | Đường từ untrusted code sang trusted artifact |
| Cache registry release có token push dài hạn chia sẻ cho nhiều job | **Cao** | Bề mặt thay object/cache ref rộng |
| `mode=max` export dữ liệu nội bộ tới repository cho phép public pull | **Cấp thiết** nếu có dữ liệu nhạy cảm | Nguy cơ rò lớp trung gian/source/secrets |
| Runner đa tenant chia sẻ cache mount và package cache writable | **Cao** tùy công cụ/tenants | Cross-tenant contamination và khả năng đọc dữ liệu |
| Cache cũ giữ package CVE đã có fix | **Theo CVE và mức phơi lộ** | Rủi ro runtime cần triage và vá |
| Cache per-job chỉ chứa dependency công khai có hash xác minh | **Thấp hơn theo điều kiện** | Vẫn cần isolation, retention và kiểm tra final output |

Đây là ví dụ ưu tiên, không phải định mức universal. Cần xem quyền actor, dữ liệu, build permissions, khả năng tái sử dụng cache và mức tác động của workload.

## 9. Thiết kế ranh giới cache cho PR, main, release và nhiều tenant

### 9.1. Phân tầng tin cậy

Không phải mọi build có cùng quyền. Một cách tách:

| Tier | Source được chạy | Cache được import | Cache được export | Credentials |
| --- | --- | --- | --- | --- |
| **Fork PR / untrusted** | PR code có thể chưa được review | Chỉ cache public/sanitized hoặc riêng PR theo policy | Cache riêng PR, không ghi release cache | Token tối thiểu, không ký/release |
| **Internal feature branch** | Branch trong repo nhưng chưa protected | Cache theo branch/tier tương ứng | Cache riêng branch | Không có signing production |
| **Protected main** | Commit qua review/branch protection | Cache từ trusted main hoặc nguồn đã duyệt | Protected main cache | Publish có scope theo nhu cầu |
| **Release builder** | Source commit/tag được phê duyệt | Chỉ trusted cache, có thể cold build | Protected release cache (nếu cần) | Signing identity, registry push scoped |
| **Multi-tenant shared runners** | Nhiều repo/nhóm | Không dùng cross-tenant writable cache chưa phân quyền | Namespace riêng | Cách ly IAM, filesystem, daemon |

Các cột là **mô hình chính sách gợi ý**, không mô tả mặc định của một CI provider. Một tổ chức có thể chủ động cho PR đọc một số **public read-only cache** để tăng tốc; nhưng cần xác nhận cache đó **không chứa source/secret** và importer không xem nó như output đã tin cậy cho release.

### 9.2. Sơ đồ tách cache theo tier

~~~mermaid
flowchart TD
    PR["PR CI: mã chưa tin cậy"]
    PC["PR cache: namespace riêng, hạn ngắn"]
    MAIN["Protected main CI"]
    MC["Main cache: protected writers"]
    REL["Release CI: trusted builder"]
    RC["Release cache: protected"]
    SIGN["Ký/attest final image"]
    PR --> PC
    MAIN <--> MC
    REL <--> RC
    MAIN --> REL
    REL --> SIGN
    PC -. "Không import làm nguồn tin cậy" .-> REL
    MC -. "Chỉ khi được policy chấp thuận" .-> REL
~~~

Việc tách cache refs chỉ có ý nghĩa khi **IAM/credentials và builder storage** cũng thực sự tách. Nếu PR job vẫn có cùng registry push token hoặc quyền ghi global BuildKit daemon như release, tên khác nhau chưa đủ.

### 9.3. Thiết kế key/scope

Một scope cho cache cần cân nhắc:

- **Project/repository identity:** tránh repo A ghi cache mà repo B vô tình import.
- **Trust tier:** PR, main, release hoặc staging có quyền khác nhau.
- **Branch/ref/commit:** source nào được phép tạo cache và điều kiện promote?
- **OS/architecture/target platform:** tránh nhầm binary/toolchain.
- **Builder/frontend version:** format và semantics của cache có thể khác.
- **Dependency lock checksum:** xác định khi nào cần invalidate dependency cache.
- **Toolchain/runtime version:** compiler, SDK, package manager version.
- **Security epoch:** thay key/cache namespace sau incident hoặc thay policy quan trọng.

Đây là dữ liệu dùng để phân vùng và quản lý cache; **không** có nghĩa mọi phần đều phải được gộp thành một cache key dài cho mọi backend. BuildKit có cách tính cache keys nội bộ; CI cache backend cũng có key/scope riêng. Cần thiết kế theo semantics đúng của từng lớp.

### 9.4. Read-only import và quyền export

Một cải tiến hiệu quả là **tách credential chỉ được pull cache khỏi credential được push cache**:

1. PR jobs có thể import cache đã sanitise và được phép đọc, nếu tổ chức chấp nhận.
2. PR jobs **không** có credential ghi cache protected.
3. Protected jobs chỉ import refs từ sources đã duyệt.
4. Chỉ trusted builder được export/promote cache vào protected refs.
5. Registry audit ghi ai thay cache ref/digest; rotate tokens theo lifecycle.
6. Signing/deployment identity không được truyền vào untrusted build step.

Cache ref cần được phân quyền tương đương mức tác động của job sẽ **tiêu thụ cache**, không chỉ mức tiện lợi của job đang **tạo cache**.

### 9.5. Runner isolation và Docker socket

Trên self-hosted CI, cùng một BuildKit daemon, Docker Engine rootful hoặc workspace writable có thể tạo đường liên thông giữa jobs. Chỉ tách cache repository chưa đủ nếu PR có thể truy cập daemon hoặc local cache state của release.

Nên:

- Dùng runner ngắn hạn/isolated theo job hoặc tenant khi rủi ro cao.
- Không mount Docker/CRI runtime socket của host vào job chạy mã PR không tin cậy.
- Tách builder service, IAM và storage state giữa trust tiers.
- Dùng rootless mode khi phù hợp để giảm một phần quyền host, **không** xem rootless là thay thế IAM/cache isolation.
- Hạn chế network egress từ builder, package registry và secret mounts.
- Kiểm soát khả năng sửa CI workflow/configuration và container runtime flags.

**Build cache poisoning và đặc quyền host là hai rủi ro khác nhau có thể cộng hưởng:** một attacker có quyền sửa cache cũng có thể gây rủi ro khác nếu CI trao runtime socket/credentials quá rộng.

## 10. Tin cậy cache: hash, chữ ký, provenance và giới hạn thực tế

### 10.1. Hash/digest không phải chứng nhận bảo mật

Cache blobs trong hệ sinh thái OCI/BuildKit có thể được nhận diện bằng content digest. Khi importer kiểm tra digest đối với byte nhận được, điều đó giúp phát hiện **nội dung bị sửa không khớp hash**. Nhưng một actor có quyền publish có thể tạo **object mới với hash hợp lệ**.

Vì thế cần hai loại kiểm chứng:

- **Integrity:** content hash tương ứng object thực.
- **Authenticity/authorization:** object/ref được tạo hoặc được promote bởi principal/pipeline mà consumer tin theo policy.

Nếu không có kiểm chứng authenticity, một object còn nguyên vẹn theo SHA-256 vẫn có thể không thuộc tập **đầu vào được chấp thuận**.

### 10.2. Signature của final image không tự ký cache

Một image được ký bằng cosign hoặc cơ chế tương đương cho biết **final artifact digest** được signer xác nhận theo trust policy. Chữ ký đó **không tự mở rộng** sang mọi intermediate layer/cache record ở một registry ref khác và không chứng minh builder đã từ chối untrusted cache.

Để bảo vệ release:

1. Quản lý riêng những nguồn cache trusted mà release builder được import.
2. Có cơ chế xác minh signer/provenance của base images và các external artifacts.
3. Ghi actual build materials/source/builder identity trong provenance ở mức công cụ cho phép.
4. Kiểm tra final digest, SBOM/CVE và ký final artifact **sau khi** các gates PASS.
5. Nếu tổ chức áp dụng cơ chế ký/attest riêng cho cache manifests, **phải thực thi verify chính cache subject** trước import theo đúng backend/CI — không coi việc “cache có chữ ký ở đâu đó” là đủ.

Không phải mọi cache backend có quy trình signature verification tích hợp; khi không có, phương án mạnh thường là **isolation + trusted writers + trusted refs + final verification**, thay vì tuyên bố có ký số tự động.

### 10.3. Provenance phải phản ánh actual materials

Một attestation về final image có thể ghi source commit, builder identity, base digests và dependency inputs theo mức độ hỗ trợ. Khi điều tra cache poisoning, câu hỏi quan trọng gồm:

- Builder nào xây artifact và có quyền import cache nguồn nào?
- Actual base/image materials có khớp digest đã approve không?
- Cache hits có làm bước kiểm chứng/kiểm thử nào bị bỏ qua không?
- Signed provenance có được tạo bởi builder đáng tin, hay do script không tin cậy tự báo?
- Final digest có thể được so sánh với clean build theo quy trình không?

**Không mặc định** mọi provenance format đều liệt kê đầy đủ từng cache hit/record. Nếu cần forensic trace ở mức cache, pipeline có thể phải lưu thêm build logs, cache reference digests, CI workflow/run ID và registry audit.

### 10.4. SBOM/scan phải áp trên final image

Dù base và cache đã được kiểm chứng, bước build vẫn có thể thêm dependencies hoặc file qua `RUN`, `COPY`, package managers và generated artifacts. Vì vậy:

1. Sinh/verify SBOM của **final image digest**, không chỉ base.
2. Scan final digest theo vulnerability database hiện hành.
3. Phân tích CVE theo runtime context, fix availability, vendor advisories và VEX có bằng chứng.
4. Quét secrets/artifact content theo policy; lưu ý không phải scanner nào cũng thấy mọi intermediate layer/remote cache.
5. Ký/attest final image sau khi gates PASS, với identity/provenance được kiểm chứng.
6. Re-scan image đang chạy khi có CVE/advisory mới.

**Một cache hit làm build nhanh hơn không miễn trừ bước scan lại.** Kết quả scan cũ là bằng chứng của thời điểm/đối tượng cũ; vulnerability database và policy có thể đã đổi.

### 10.5. Cold build và independent rebuild

So sánh warm build (có import cache) với cold build (không import cache, builder được cô lập) có thể giúp phát hiện một số khác biệt do cache. Nhưng **không được mặc định hai final image digests luôn bằng nhau**, vì timestamps, compression, builder version, platform, network dependencies và metadata có thể làm build không tái lập bit-for-bit.

Cần:

- Cố định source commit, base digests, package locks/snapshots, target platform và builder configuration.
- So sánh nội dung/chức năng, SBOM, config và source provenance khi byte-level comparison chưa thể áp dụng.
- Điều tra mọi sai khác có thể ảnh hưởng an toàn; không “tắt” kiểm tra vì gặp một nondeterministic field.
- Ghi rõ **phạm vi bảo đảm**: tương đương chức năng, tương đương package hay bit-for-bit reproducibility.

### 10.6. Cache được phép tin đến mức nào?

| Nguồn cache | Cách sử dụng hợp lý |
| --- | --- |
| Cache do trusted builder protected tạo, IAM chặt | Có thể dùng để tăng tốc protected builds; vẫn verify final |
| Cache public/sanitized chỉ chứa dependency có hash kiểm tra | Có thể cân nhắc cho PR/dev theo policy; không xem như release provenance |
| Cache do untrusted PR tạo | Chỉ trong trust tier tương ứng; không import vào release |
| Cache không rõ ai ghi hoặc không có inventory | Không làm nguồn trusted; chọn clean build và điều tra |
| Cache chứa dữ liệu nhạy cảm bị lộ | Dừng chia sẻ, xử lý incident/rotate secrets; không tái sử dụng cho tới khi giải quyết |

## 11. CI/CD: policy gate cho nguồn cache trước khi build

### 11.1. Luồng ra quyết định

~~~mermaid
flowchart TD
    S["Source commit + Dockerfile + lockfiles"]
    C["Classify job trust tier và target platform"]
    R["Resolve cache backend/ref và IAM"]
    A{"Cache source approved?"}
    N["Không import cache / chọn fresh isolated builder"]
    Y["Import cache từ trusted source"]
    B["Build với base digests và deps được kiểm soát"]
    M["Record source, cache refs, builder, actual materials"]
    T["Tests + SBOM + CVE + secret checks"]
    P{"Release policy PASS?"}
    X["Block, report và triage"]
    F["Sign/attest final digest; publish"]
    D["Admission/deploy, runtime monitoring"]
    S --> C --> R --> A
    A -->|Không| N --> B
    A -->|Có| Y --> B
    B --> M --> T --> P
    P -->|Không| X
    P -->|Có| F --> D
~~~

**Cache không được phép không nhất thiết làm build fail:** có thể **bỏ cache và build sạch trong môi trường kiểm soát**. Ngược lại, nếu pipeline cần cache từ nguồn đã bị cấm để hoạt động thì đó là phụ thuộc cần sửa, không phải lý do hạ policy.

### 11.2. Mandatory gates trước import

| Gate | PASS nếu | FAIL hoặc chưa xác minh |
| --- | --- | --- |
| Trust tier | Cache source được phép cho job type hiện tại | PR/untrusted cache được khai báo cho release |
| Backend identity | Registry/bucket/service/dir có owner rõ | Ref từ endpoint không được duyệt |
| Write permissions | Chỉ principal được phép có quyền export/promote | Token/runner untrusted có quyền ghi |
| Read permissions | Không làm lộ layers/source/secrets ngoài policy | Cache private bị chia sẻ public hoặc cross-tenant |
| Cache scope | Repository/branch/platform/toolchain phù hợp | Key/ref chung khiến import sai artifact |
| Source evidence | Có builder/CI run identity, thời điểm và audit | Không biết ai tạo hoặc lần cập nhật cache gần nhất |
| Storage lifecycle | Retention, expiry, revoke/rotate và delete plan rõ | Cache cũ vô hạn hoặc không có revoke path |
| Builder isolation | Job không chung writable daemon state ngoài policy | Untrusted job có thể sửa trusted builder local cache |
| Build output verification | Final image được test/scan/attest theo policy | Pipeline skip verification vì `CACHED` |

Một gate thiếu bằng chứng không nên tự được coi là PASS. Nếu cần ngoại lệ, ghi owner, phạm vi, thời hạn và kiểm soát bù; không cấp chung quyền export protected cache để “chữa” lỗi cache miss.

### 11.3. Pseudocode ở mức chính sách

Đây là **pseudocode minh họa**, không phải YAML hoặc API chạy trực tiếp:

~~~text
INPUT:
    job_type, source_ref, source_commit
    target_platform, builder_identity, requested_cache_sources
    approved_base_digests, dependency_locks

trust_tier = classify_job(job_type, source_ref, protection_rules)
require source_commit is recorded
require builder_identity in approved_builders

for cache_source in requested_cache_sources:
    owner = identify_backend_and_cache_owner(cache_source)
    permissions = obtain_effective_read_write_permissions(cache_source)
    scope = resolve_cache_namespace_branch_platform_toolchain(cache_source)

    if trust_tier == "release":
        require owner in trusted_cache_publishers
        require permissions.exclude_untrusted_writers
        require scope.matches_release_policy
        require source_identity_and_audit_available
    else:
        require cache_source.allowed_for_untrusted_tier

    if source_not_approved:
        skip_import_and_record_reason(cache_source)

build_output = trusted_builder.build(
    approved_base_digests,
    dependency_locks,
    approved_cache_sources_only
)

record build_output.digest, actual_materials, cache_ref_identities
require tests_and_security_checks_pass(build_output)
require final_sbom_and_vulnerability_policy_pass(build_output.digest)

if trust_tier == "release":
    attest_and_sign_final_digest_with_protected_identity()
    publish_final_digest_to_approved_registry()
~~~

Hãy tách quyền **quyết định policy** khỏi script được chạy trong PR. Một tác nhân sửa Dockerfile không được tự khai báo `trust_tier=release` hoặc `cache_verified=true` để bỏ qua xác minh.

### 11.4. Những gì phải được lưu cùng build record

Ít nhất:

- Repository/source commit và Dockerfile context/target.
- CI run ID, workflow identity, branch/protection tier.
- Builder/frontend version và build platform/target platform.
- Base image digests và dependency locks/snapshots.
- Cache sources: backend type, refs, object digests khi có, owner và effective access policy.
- Những cache exports được tạo: destination/mode/scope, writer identity và retention.
- Final image digest, SBOM, scan timestamp, test results và provenance/signature.
- Bất thường/mismatch/ngoại lệ, owner và quyết định release.

Không lưu registry passwords, private signing keys, SSH agents, access tokens hoặc secret content trong build record. Giữ metadata cần thiết để điều tra nhưng tôn trọng phân quyền dữ liệu nội bộ.

## 12. Dockerfile và CI ví dụ: cache đúng phạm vi, kết quả vẫn phải verify

### 12.1. Mẫu multi-stage Go build với cache mount có chủ đích

Đoạn dưới minh họa cache cho Go modules và Go compiler cache trong một build stage. **Các image refs/digests đều là placeholder**, cần được policy duyệt. Cache IDs được đặt theo ứng dụng và trust tier để gợi ý chủ đích; cấu hình ID chỉ là **một phần** của isolation, không thay IAM hoặc builder riêng.

~~~dockerfile
# syntax=docker/dockerfile:1
ARG BUILDER_BASE
ARG RUNTIME_BASE

FROM ${BUILDER_BASE} AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,id=orders-go-mod-protected,target=/go/pkg/mod,sharing=locked \
    go mod download

COPY . .
RUN --mount=type=cache,id=orders-go-mod-protected,target=/go/pkg/mod,sharing=locked \
    --mount=type=cache,id=orders-go-build-protected,target=/root/.cache/go-build,sharing=locked \
    CGO_ENABLED=0 go build -trimpath -o /out/orders ./cmd/orders

FROM ${RUNTIME_BASE} AS runtime
WORKDIR /app
COPY --from=build --chown=0:0 /out/orders /app/orders
USER 10001:10001
ENTRYPOINT ["/app/orders"]
~~~

**Điều kiện áp dụng:**

1. Builder và runtime base phải được resolve, pin digest và xác minh theo nguồn/phạm vi trust.
2. `go.mod`/`go.sum`, module proxy/checksum database và cả những `replace` directives cần review.
3. CI không cho job PR dùng chung writable cache mount ID/state với release.
4. Không mount credential/SSH agent production vào bước chạy code không tin cậy.
5. `CGO_ENABLED=0` chỉ phù hợp khi ứng dụng thực sự hỗ trợ; cần test DNS/CA/ABI/platform.
6. Final binary và file permissions, SBOM/CVE, provenance và test runtime phải được xác minh.
7. Vì `type=cache` mount là dữ liệu mutable, **không coi mount ID hoặc sharing=locked là bằng chứng integrity**.

Nếu chương trình yêu cầu package builder cache nằm trong một cache export tương thích giữa runner instances, phải thiết kế rõ backend/cơ chế tương ứng; đừng mặc định BuildKit sẽ xuất mọi file bên trong cache mounts qua registry `--cache-to`.

### 12.2. Mẫu hai chế độ CI: untrusted PR và protected release

Mẫu shell dưới dùng **các biến giả định đã được hệ thống CI đáng tin thiết lập**. Không chạy khi chưa cấu hình và được ủy quyền:

~~~sh
# PR build: KHÔNG đọc/ghi protected release cache và không có signing key.
docker buildx build \
  --progress=plain \
  --build-arg BUILDER_BASE="$APPROVED_BUILDER_DIGEST_REF" \
  --build-arg RUNTIME_BASE="$APPROVED_RUNTIME_DIGEST_REF" \
  --tag "orders-api:pr-lab" \
  --load .

# Protected release build: chỉ import/export protected cache.
# CI phải bảo đảm đây là trusted job và credential đúng mức quyền.
docker buildx build \
  --progress=plain \
  --build-arg BUILDER_BASE="$APPROVED_BUILDER_DIGEST_REF" \
  --build-arg RUNTIME_BASE="$APPROVED_RUNTIME_DIGEST_REF" \
  --cache-from type=registry,ref="$PROTECTED_CACHE_REF" \
  --cache-to type=registry,ref="$PROTECTED_CACHE_REF",mode=min \
  --tag "$FINAL_IMAGE_REF" \
  --push .
~~~

Đoạn này chỉ cho thấy **ranh giới nguồn cache**. Việc CLI sử dụng cache refs, build args và push không phải chính sách xác minh tự động. Hệ thống thật cần:

- Xác định protected job từ branch/tag protection, identity và approver đáng tin.
- Kiểm tra registry/cache ref IAM trước khi import/export.
- Tạo final SBOM/scan, đối chiếu actual materials, ký/attest và admission riêng.
- Không cấp registry push/signing credentials cho job PR dù Dockerfile cũng chạy được.
- Xác định hành vi khi cache backend tạm lỗi: thường có thể cold build với gate đầy đủ thay vì nới quyền.

**Quan trọng:** `mode=min` được chọn để giảm phạm vi export minh họa; nó không thay scan secret hoặc review trung gian. Nếu cần `mode=max`, phải đánh giá lại scope đọc và dữ liệu các stages.

### 12.3. Mẫu anti-pattern: dùng một ref cho mọi nhánh

~~~text
cache_ref = registry.example.test/cache/orders-api:shared

fork PR job:
    --cache-from cache_ref
    --cache-to cache_ref (quyền push)

protected release job:
    --cache-from cache_ref
    --cache-to cache_ref (quyền push)
    SIGN final image
~~~

Nếu PR thực sự có quyền push cùng ref mà release import, đây là một ranh giới không phù hợp. Tên `shared` hay `latest` không có phép bảo vệ đặc biệt; access control và integrity/provenance mới là trọng tâm.

### 12.4. Chọn cache import theo quyền của consumer

| Consumer | Cache source được cân nhắc | Điều cần chứng minh |
| --- | --- | --- |
| Local developer | Cache riêng máy/dev namespace | Không chứa credential production; không ảnh hưởng release |
| Fork PR validation | Per-PR cache hoặc public sanitized read-only cache theo policy | Không ghi protected cache; không có secret release |
| Protected main CI | Cache do protected builder/branch tạo | IAM, refs, builder identity và audit |
| Release CI | Chỉ protected cache hoặc clean isolated build | Dữ liệu đáng tin, protected writers, final security gates |
| Incident rebuild | Clean builder/cold build từ digests đã duyệt | Không reuse cache nghi nhiễm; ghi evidence để so sánh |

Quy tắc ưu tiên là **consumer có quyền càng cao thì provenance và quyền ghi nguồn cache phải càng chặt**.

## 13. Bài thực hành A — Quan sát cache hit và invalidation an toàn

### 13.1. Mục tiêu

Người học thấy được:

- Vì sao lần build sau thường tái sử dụng kết quả của lần trước.
- Thay file input trực tiếp thường invalidated các bước phụ thuộc vào file đó.
- Thay dữ liệu ở một nguồn bên ngoài **không tự bảo đảm** `RUN` được chạy lại nếu builder không có input/key thay đổi.
- Build cache là tối ưu, không phải dấu xác nhận security PASS.

Lab này dùng **Docker/Buildx trong môi trường cách ly đã được phê duyệt**, không chạy privileged, không mount Docker socket vào container ứng dụng, không dùng secret thật và không tương tác registry public ngoài allowlist. Nếu không có quyền daemon/builder, thực hiện phần dự đoán và phân tích output mô phỏng.

### 13.2. Hai file lab tạm trong môi trường thực hành

Tạo **Dockerfile.cache-lab** và **input.txt** trong một thư mục lab mới do giảng viên cung cấp (không phải file nội dung module hiện tại). Ví dụ:

~~~dockerfile
# Dockerfile.cache-lab
# Cần một base đã phê duyệt có /bin/sh, cat và sha256sum.
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
WORKDIR /work
COPY input.txt /work/input.txt
RUN sha256sum /work/input.txt > /work/result.sha256
CMD ["cat", "/work/result.sha256"]
~~~

~~~text
# input.txt
alpha
~~~

`BASE_IMAGE` phải được CI/lab cung cấp theo digest đã được kiểm chứng. Không cần chạy mạng trong container; Dockerfile chỉ đọc file local và tính hash.

### 13.3. Lần build thứ nhất và thứ hai

Trong thư mục lab (thay tham chiếu placeholder trước khi dùng):

~~~sh
# Base reference thực được cấp bởi giảng viên/lab.
BASE_REF="registry.example.test/approved/tools@sha256:<DIGEST_DA_XAC_MINH>"

docker buildx build \
  --file Dockerfile.cache-lab \
  --build-arg BASE_IMAGE="$BASE_REF" \
  --tag cache-lab:local \
  --progress=plain \
  --load .

# Build lại không thay input.
docker buildx build \
  --file Dockerfile.cache-lab \
  --build-arg BASE_IMAGE="$BASE_REF" \
  --tag cache-lab:local \
  --progress=plain \
  --load .
~~~

**Kỳ vọng:** build thứ hai có thể xuất hiện `CACHED` cho một số bước theo trạng thái builder. Số lượng cache hits phụ thuộc phiên bản BuildKit, cache state, builder driver, build args và chính sách GC. Không bắt buộc một số dòng nhất định.

### 13.4. Thay đổi input

Sau đó **chỉ trong thư mục lab**, sửa `input.txt` từ `alpha` sang `beta`, rồi chạy lại lệnh build. Theo graph, `COPY input.txt` và bước tính hash phụ thuộc file đó thường cần được đánh giá lại.

Hãy ghi:

| Lần chạy | Thay đổi input | Điều cần quan sát | Kết luận an toàn |
| --- | --- | --- | --- |
| 1 | Tạo lab mới | Bước được thực thi, có thể chưa có cache | Đã tạo output, chưa có security assurance |
| 2 | Không đổi gì | Có thể xuất hiện `CACHED` | Builder có thể reuse kết quả theo key |
| 3 | `alpha` → `beta` | Bước phụ thuộc `COPY`/`RUN` được tính lại | Cache invalidation theo input |
| 4 (tùy chọn) | Build trong builder cache trống được cấp riêng | Nhiều bước thực thi lại | Cold build để so sánh, không phải scan bảo mật |

Nếu output khác dự kiến, hãy kiểm tra Dockerfile path, context, builder instance, cache key và effective build args. **Không xóa toàn bộ cache của daemon dùng chung** để chứng minh một khái niệm.

### 13.5. Bài tập lý luận về network

Giả sử một Dockerfile có `RUN curl https://example.test/config.json -o /work/config.json`, nguồn đổi nội dung nhưng Dockerfile/base/source không thay. Hỏi:

1. BuildKit có nhất thiết biết nội dung URL đã đổi không?
2. Nếu `RUN` được cache, có request mạng mới không?
3. Muốn xác minh nội dung được tải, cần lock hash/version/source như thế nào?
4. Khi cần cập nhật bản vá, nên thay dependency version/snapshot, rebuild/test/scan ra sao?

**Đáp án:** builder không tự bảo đảm theo dõi mọi thay đổi ở URL. Cần nguồn/version/hash được quản lý, policy cập nhật và kiểm chứng output; không dùng thao tác `curl | sh` từ nguồn không tin cậy.

## 14. Bài thực hành B — Thiết kế ma trận trust cho external cache

### 14.1. Tình huống giả định

Một tổ chức có ba loại jobs:

- `PR-Validation` chạy mã từ các pull requests, bao gồm fork chưa được review.
- `Main-CI` chạy commit đã qua branch protection.
- `Release` có quyền ký image và push registry production.

Hiện một registry cache ref tên `registry.example.test/cache/orders:shared` được tất cả jobs dùng để import/export. Registry token cho PR được cấu hình có quyền push. **Giả định này xác lập rủi ro**, không phải hành vi mặc định của một CI provider cụ thể.

### 14.2. Nhiệm vụ học viên

Thiết kế lại bằng bảng:

| Job | Trust tier | Import cache từ đâu? | Export cache đi đâu? | Credential scope |
| --- | --- | --- | --- | --- |
| PR-Validation | Untrusted | ... | ... | ... |
| Main-CI | Protected main | ... | ... | ... |
| Release | Protected release | ... | ... | ... |

Yêu cầu:

1. Không để PR ghi cache mà Release sẽ import như nguồn trusted.
2. Chỉ Release có signing/deployment credentials, theo policy.
3. Tên refs/keys có scope theo repo, tier và platform.
4. Cache registry/source có owner, audit, retention và phương án revoke.
5. Khi cache bị mất hoặc nghi nhiễm độc, pipeline có đường build sạch từ input đã phê duyệt.
6. Sau build có final digest, SBOM/CVE, provenance/signature và kết quả kiểm thử.

### 14.3. Phương án tham khảo

~~~text
PR-Validation:
  import: none hoặc sanitized read-only cache đã được policy chấp nhận
  export: per-PR ephemeral namespace (nếu thật sự cần)
  tokens: pull scopes tối thiểu, không có signing/release

Main-CI:
  import: protected-main cache
  export: protected-main cache, writer chỉ từ trusted workflow
  tokens: scoped registry/cache tokens; không cấp quyền prod không cần

Release:
  import: protected-release cache hoặc cold build
  export: protected-release cache, scope và retention được duyệt
  tokens: signing/release identity riêng, không truyền vào untrusted RUN
  verify: source, materials, final SBOM/scan, provenance, admission
~~~

Nếu cần chia sẻ cache từ main sang release, phải có **promotion trust policy**; nhánh `main` protected không có nghĩa toàn bộ cache artifacts mặc nhiên phù hợp yêu cầu release. Ghi rõ ai cho phép và bằng chứng cần trước import.

### 14.4. Câu hỏi phản biện

- Nếu cùng một service account có quyền push cả PR cache và release cache, tên khác nhau có đủ không?
- Nếu CI provider cho phép fork PR đọc cache protected, cache đó có chứa source riêng, build secrets hoặc intermediate layers không?
- Nếu release chỉ import cache `:main-amd64` nhưng target là `linux/arm64`, cần xác minh điều gì?
- Nếu cache import thất bại, có nên tắt scan/attestation để release đúng hạn không?
- Nếu một cache record có SHA-256 hợp lệ nhưng người tạo không được phép, nó có đáp ứng authenticity không?

**Đáp án định hướng:** isolation phải nằm ở IAM, builder, cache data scope và pipeline policy; hash không thay trust. Khi cache thiếu hoặc không tin, build sạch có gates vẫn là lựa chọn có thể chấp nhận, dù chậm hơn.

## 15. Bài thực hành C — Review intermediate layers và secret handling

### 15.1. Đọc một Dockerfile mô phỏng

~~~dockerfile
# MẪU CỐ Ý CÓ VẤN ĐỀ — không dùng với secret thật.
ARG BUILDER_BASE
ARG RUNTIME_BASE

FROM ${BUILDER_BASE} AS build
WORKDIR /src
COPY . .
COPY ./private-config.txt /tmp/private-config.txt
RUN compile-app --config /tmp/private-config.txt -o /out/server
RUN rm /tmp/private-config.txt

FROM ${RUNTIME_BASE} AS final
COPY --from=build /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

### 15.2. Những câu cần trả lời

1. `COPY ./private-config.txt` có thể đưa file vào layer/intermediate stage không?
2. Xóa file ở `RUN` sau có đảm bảo loại dữ liệu khỏi cache/layer cũ không?
3. Vì sao final runtime image không thấy file chưa đủ để kết luận không lộ?
4. Nếu dùng registry cache `mode=max` và contributors có pull permission, phạm vi rủi ro ra sao?
5. Có thể thay bằng secret mount không? Tool trong `RUN` có thể vẫn in/copy secret ở đâu?
6. Nếu file có credential thật đã được export, phải thu hồi/rotate và điều tra những nguồn nào?

### 15.3. Bản sửa mang tính thiết kế

Đưa config nhạy cảm qua cơ chế secret mount nếu builder hỗ trợ, và chỉ dùng trong operation cần thiết:

~~~dockerfile
# TEMPLATE: private-config không được copy vào build context layers.
RUN --mount=type=secret,id=build_config,required=true \
    compile-app --config /run/secrets/build_config -o /out/server
~~~

Điều kiện:

- CI cung cấp secret scoped, không dùng key production toàn quyền.
- `compile-app` không ghi secret vào `/out/server`, logs hoặc cache.
- Build context có `.dockerignore` loại file private tương ứng.
- Final image và intermediate cache được scan/kiểm tra theo policy phù hợp.
- Token/key được rotate khi nghi đã từng bị đóng gói.

**Lab này không yêu cầu tự tạo secret thật**, không cần push cache ra registry và không yêu cầu kiểm thử bằng cách cố đọc dữ liệu nhạy cảm của bên khác. Phân tích Dockerfile, quyền cache và dữ liệu có thể được export là đủ.

## 16. Giám sát và điều tra cache poisoning: bằng chứng nào đáng tin?

### 16.1. Log `CACHED` là điểm bắt đầu, không phải chứng cứ kết luận

Khi dùng BuildKit/Buildx với output progress chi tiết, người vận hành có thể quan sát bước nào được reuse, bước nào được thực thi, thời điểm import/export cache và lỗi liên quan. Ví dụ cú pháp:

~~~sh
# Build chỉ trong lab/CI được phép. IMAGE và BASE phải là refs đã duyệt.
docker buildx build \
  --progress=plain \
  --build-arg BASE_IMAGE="$APPROVED_BASE_REF" \
  --tag "cache-audit:lab" \
  --load .
~~~

**Giới hạn bằng chứng:**

- Output `CACHED` nói rằng builder tái sử dụng một operation result, **không xác nhận integrity hoặc provenance của record đó**.
- Tùy BuildKit/frontend/version, progress log có thể không ghi đủ backend ref/digest và mọi cache hit.
- Việc không hiện `CACHED` không chứng minh không có dữ liệu từ package cache, local workspace hoặc external artifact khác.
- `--progress=plain` giúp đọc log nhưng không tự tạo provenance cryptographic hoặc security policy.
- Không đổ toàn bộ build logs ra kênh công khai; lệnh và dependency tools có thể in địa chỉ nội bộ hay credential khi cấu hình sai.

### 16.2. Nguồn bằng chứng cần kết hợp

| Nguồn | Có thể giúp trả lời | Giới hạn |
| --- | --- | --- |
| CI workflow và job permissions | Ai được tạo PR/main/release jobs, ai giữ token? | Cấu hình Git không tự chứng minh quyền effective tại runtime |
| Buildx/BuildKit logs | Cache imports/exports, operations, lỗi, cache hits quan sát được | Không nhất thiết ghi từng cache record hoặc signer |
| Registry audit/manifest history | Ai push/cache ref đổi khi nào, digest nào được phục vụ? | Một số backends không giữ đầy đủ history nếu không bật audit |
| Cache backend IAM | Principal nào có quyền đọc/ghi object/ref? | Permission hiển thị có thể không phản ánh credential đang lộ |
| Builder configuration | Version/driver, cache storage, platform, network policy | Không tự chứng minh builder không bị chiếm |
| Dockerfile/source commit | Các bước build được định nghĩa ra sao? | Effective build args và remote inputs có thể khác |
| SBOM/scan | Component/CVE của final image theo phạm vi scanner | Không nhìn thấy mọi intermediate layer hoặc sự kiện cache |
| Signed provenance/attestation | Source/materials/builder identity theo schema | Có thể không nêu chi tiết cache records/import path |
| Final image digest | Artifact cuối nào đã phát hành? | Không biết actor tạo cache nếu thiếu log/provenance |
| Runtime inventory | Pod/node đang dùng final digest nào? | Không tự suy ra cache source của lần build |

### 16.3. Những tín hiệu bất thường

Các dấu hiệu cần điều tra, không tự là kết luận tấn công:

1. Cache ref của release đổi digest **ngoài thời gian CI protected** hoặc writer identity không rõ.
2. Workflow PR đột ngột có quyền push vào protected cache repository.
3. Cache imports đổi từ backend đã duyệt sang registry/bucket lạ mà không có change record.
4. CI job từ fork xuất cache đến cùng ref mà release job sử dụng.
5. Builder tự nhiên phát hành binary/final SBOM khác dù source/base/lockfiles dự kiến giống nhau.
6. Warm build cho kết quả chức năng bất thường trong khi clean build có đầu vào tương đương thì không.
7. Repo image/cache permissions chuyển sang public hoặc quyền đọc mở rộng.
8. Intermediate cache artifacts có dấu vết file credential, private config hoặc dữ liệu nội bộ.
9. Lần rebuild sau advisory vẫn có package CVE đã vá, trong khi `RUN` nhận cache hit cũ.
10. Multi-platform artifact bất thường hoặc cache package toolchain bị chia sẻ sai architecture.
11. CI bỏ qua scan/test vì script cho rằng cache đã “được kiểm tra từ lần trước”.
12. Cache backend liên tục bị xóa/ghi lại khiến pipeline fallback sang source không được kiểm soát.

### 16.4. Xác định mức tin cậy của một phát hiện

Nên phân loại:

- **Đã quan sát:** “Registry audit ghi ref `cache/orders:release` đổi từ digest D1 sang D2 lúc 10:21 bởi principal P.”
- **Đã đối chiếu:** “Principal P không có trong danh sách cache writers được phê duyệt; release run R import D2.”
- **Giả thuyết:** “D2 có thể làm sai build output.” Cần phân tích cache graph, final artifacts, cold build và môi trường.
- **Kết luận có bằng chứng:** chỉ khi đủ dữ liệu khẳng định output/credential bị ảnh hưởng hoặc cơ chế trust violation đã xảy ra.

Phân biệt cấp độ này giúp tránh quyết định phá hủy bằng chứng hoặc lan truyền cáo buộc thiếu căn cứ.

### 16.5. Bằng chứng nên giữ bao lâu?

Thiết lập retention theo độ nhạy hệ thống, yêu cầu tuân thủ và khả năng truy vết:

- Cache ref/digest lịch sử và registry access logs.
- Build job identity, commit, platform, builder version, cache sources và effective workflow.
- Final image digests, SBOM, scan/advisory version và signatures/attestations.
- IAM change records, token creation/revocation events.
- Incident tickets, approvals, ngoại lệ và mốc rollout/rollback.

Không lưu secret content trong audit chỉ để tăng “độ đầy đủ”; log nhạy cảm có thể tạo thêm sự cố. Nếu nguồn bằng chứng có giới hạn, ghi rõ **chưa đủ dữ liệu**.

## 17. Runbook ứng phó khi nghi cache hoặc backend bị nhiễm độc

### 17.1. Mục tiêu

Một sự cố build cache có thể chỉ làm mất hiệu năng, nhưng cũng có thể dẫn đến **final image bị thay đổi, rò secret hoặc sai bằng chứng phát hành**. Phản ứng phải bao quát từ nguồn cache qua builder tới registry và Pod đang chạy; không chỉ xóa thư mục cache rồi coi như xong.

### 17.2. Giai đoạn 1 — Nhận diện và khoanh phạm vi

1. Xác định cache backend, ref, digest/object versions, namespace và thời gian nghi ngờ.
2. Xác định writer principals, CI jobs, branches/repositories và token có quyền.
3. Tìm những builds đã import cache source đó, với source commit, platform và final digests.
4. Map final digests tới image repository, deployment, cluster/node và owner.
5. Xác định có build secrets, private source hoặc intermediate layers đã export không.
6. Kiểm tra cache source có tiếp tục được sử dụng bởi protected releases không.

Nếu chưa biết backend audit đầy đủ hay không, dùng nhiều nguồn: CI logs, registry events, build records, SBOM/provenance và deployment inventory. Không tự suy rằng mọi image build từ cache đã bị chèn mã; ưu tiên điều tra theo mức ảnh hưởng.

### 17.3. Giai đoạn 2 — Bảo toàn bằng chứng và hạn chế ảnh hưởng

Trước khi xóa cache:

- Bảo lưu ref/digest mapping, audit logs, workflow versions, build outputs và metadata trong phạm vi được phép.
- Chặn **những import/export mới** từ nguồn nghi ngờ trong protected pipeline; dùng fallback build sạch có policy đầy đủ nếu cần.
- Hạn chế push/write từ principal nghi ngờ, vô hiệu credential bị lộ theo quy trình.
- Nếu có dấu hiệu rò secret, mở quy trình rotate/revoke và đánh giá dữ liệu nào đã đến người đọc cache.
- Ghi change record và phối hợp SRE/SOC/platform để tránh gây gián đoạn ngoài ý muốn.

Không tùy tiện chạy `docker builder prune`, xóa toàn bộ cache backend, xóa registry repository hoặc restart Docker/BuildKit daemon của người khác. Những thao tác đó có thể phá bằng chứng và ảnh hưởng đồng thời nhiều pipeline; nếu cần dọn phải có kế hoạch được owner phê duyệt.

### 17.4. Giai đoạn 3 — Xác minh đầu ra và khôi phục

1. Chọn **builder cô lập, sạch hoặc được tái tạo từ nguồn tin cậy**; không import cache nghi ngờ.
2. Sử dụng base digests đã verify và dependency locks/snapshots được phê duyệt.
3. Rebuild những final images có rủi ro cao; ghi source/materials và kiểm tra output theo khả năng tái lập.
4. Sinh/verify SBOM, quét CVE, secrets và chạy kiểm thử chức năng trên artifact mới.
5. Ký và attest final digest bằng protected release identity, chỉ sau khi policy PASS.
6. Triển khai canary/rolling update và đối chiếu runtime digest; loại bỏ hoặc cô lập image bị cấm theo chiến lược rollout.
7. Xoay vòng credentials nếu code/build có thể đã tiếp cận, kiểm tra host/node nếu có bằng chứng khác về compromise.
8. Cấu hình lại cache namespace/IAM, làm sạch cache nghi ngờ **sau khi đã bảo toàn evidence** và xác minh lần build tiếp theo.

**Lưu ý:** `--no-cache` có thể khiến builder không reuse một số layer operation results, nhưng **không tự xóa cache mounts, loại bỏ dependency registries đang thay đổi hoặc bảo đảm môi trường build sạch**. Trong incident có nghi compromised cache/backend/runner, cần tạo builder sạch và kiểm soát mọi external inputs.

### 17.5. Giai đoạn 4 — Ngăn tái diễn

- Tách PR/cache release ở IAM và builder storage.
- Áp protected refs hoặc cơ chế promotion bất biến khi backend hỗ trợ.
- Bổ sung audit import/export source, signer và actual materials theo phạm vi công cụ.
- Giảm export `mode=max` nếu không thật sự cần; review dữ liệu intermediate.
- Dùng secret mounts và scope credentials; không bake secrets vào layers/cache.
- Thêm cold build sampling, SBOM/scan trên final digest và re-scan theo advisory.
- Tạo rotation policy cho registry/cache credentials và ràng buộc expiry của ngoại lệ.
- Thử diễn tập tình huống cache ref đổi ngoài ý muốn và khôi phục từ clean builder.

### 17.6. Khi nào coi host/runner mất độ tin cậy?

Nếu phát hiện tác nhân không tin cậy có quyền điều khiển daemon rootful, sửa builder installation, truy cập host paths hoặc signing keys, vấn đề có thể vượt ngoài cache poisoning. Cần mở rộng điều tra sang **CI runner, credentials, image registry và workload downstream**, và cân nhắc tái tạo runner/host theo chính sách.

Nếu chỉ thấy cache stale nhưng không có dấu hiệu compromised writer/runner, có thể xử lý bằng cập nhật dependency/rebuild/scan; không cần mặc định toàn bộ host bị chiếm. Cường độ ứng phó phải tương xứng bằng chứng.

## 18. Quản trị vòng đời cache: hiệu năng và bảo mật có thể cùng tồn tại

### 18.1. Cache là dữ liệu tạm, nhưng quyền truy cập là lâu dài nếu không quản

Một cache có thể tồn tại qua nhiều pipeline, bao gồm những artifact cũ không còn hợp lệ, dữ liệu nhạy cảm bị export sai, hoặc refs mà không ai nhớ chủ sở hữu. Chính sách cache nên có:

- Owner/duyệt nguồn và trust tier.
- Naming convention/cache scopes rõ ràng.
- Bắt buộc IAM read/write/delete theo môi trường.
- Retention, expiry, eviction/GC, cách xử lý cache khi không còn hợp lệ.
- Cache promotion (nếu có) từ trusted builder, không tự động theo mọi PR.
- Audit/alert với cache ref mutations và permission changes.
- Quy trình thu hồi khi incident, repo chuyển owner, signing key bị lộ hoặc builder đổi trust status.

### 18.2. Lựa chọn thời gian sống (TTL) theo dữ liệu

TTL ngắn làm giảm dữ liệu tồn tại và một số rủi ro stale nhưng tăng thời gian build/chi phí. TTL dài tăng cache hit nhưng làm vòng đời bảo mật phức tạp. Không có một TTL tối ưu cho mọi workload.

Ví dụ định hướng:

| Cache | Mục tiêu | Chính sách nên cân nhắc |
| --- | --- | --- |
| PR ephemeral cache | Tăng tốc vài lần build của cùng PR | Expiry ngắn, không shared release, không secret |
| Protected main cache | Cải thiện build lặp lại trên code được review | Owner protected, audit, invalidation theo source/lockfiles |
| Release cache | Giảm thời gian build cho artifact phát hành | Strict IAM, provenance, final scanning, retention có kế hoạch |
| Shared package cache | Giảm tải repository packages | Khóa versions/hashes, isolate tenant và toolchain |
| Intermediate layers có source nội bộ | Tăng tốc build phức tạp | Hạn chế readers, đánh giá `mode=max` và DLP |

Quyết định retention nên gắn với **dữ liệu có thể bị lưu**, regulatory constraints và yêu cầu điều tra, không chỉ chỉ số build time.

### 18.3. Chỉ số chất lượng cần theo dõi

| Chỉ số | Vì sao hữu ích | Hạn chế diễn giải |
| --- | --- | --- |
| Cache hit ratio | Đo tác dụng tăng tốc | Hit cao không chứng minh an toàn |
| Median/P95 build duration | Đo performance và ảnh hưởng cold builds | Build nhanh có thể bỏ qua bước quan trọng nếu policy sai |
| % release builds dùng only-approved cache refs | Đo tuân thủ nguồn cache | Cần định nghĩa approved source và evidence |
| % cache write principals thuộc trust tier đúng | Đo phân quyền backend | Phải tính quyền effective và token có thể đã lộ |
| % final digests có SBOM/scan/provenance | Đo bằng chứng release | Chất lượng nội dung có thể không đồng đều |
| Số cache ref mutations ngoài change window | Tín hiệu drift/incident | Không phải mọi thay đổi là malicious |
| Thời gian xử lý CVE sau khi base/dependency fix | Đo năng lực cập nhật | Phụ thuộc reachability, testing và SLO |
| Số ngoại lệ cache chưa hết hạn/đã quá hạn | Đo nợ kỹ thuật/chính sách | Mức độ rủi ro từng ngoại lệ khác nhau |
| Tỷ lệ clean rebuild khác artifact kỳ vọng | Phát hiện nondeterminism hoặc rủi ro | Sai khác không tự chứng minh cache poisoning |

### 18.4. Bài toán kinh tế bảo mật

Không cần cấm toàn bộ cache. Cách thực tiễn là:

1. Ưu tiên cache có hash/lockfiles và nguồn package rõ.
2. Chia môi trường theo trust tier, dùng protected cache cho protected release.
3. Đặt `mode=min`/`max` theo lượng dữ liệu trung gian và performance thực đo.
4. Tạo đường cold build cho trường hợp cache miss/incident.
5. Tự động hóa update digests/dependencies và final security checks.
6. Theo dõi chi phí build, rủi ro leakage và giá trị của cache hit; điều chỉnh khi có dữ liệu.

Một hệ thống build an toàn nên **chạy được khi cache trống**, **nhanh hơn khi có cache đáng tin**, và **từ chối khi cache vượt qua ranh giới tin cậy**.

## 19. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế cần hiểu |
| --- | --- |
| “Cache chỉ giúp chạy nhanh, không thể ảnh hưởng sản phẩm.” | Cache có thể chứa output/layers/dependencies được builder tái sử dụng. |
| “Có cache hit nghĩa là kết quả đã được kiểm tra trước.” | Cache hit là quyết định reuse, không tự là security attestation. |
| “Content digest đúng nghĩa là cache đáng tin.” | Digest ràng buộc byte; người publish object có thể không thuộc danh sách tin cậy. |
| “Registry cache được lưu ở domain nội bộ thì an toàn.” | Cần quyền ghi/đọc, publisher/CI identity, audit, chính sách import và data scope. |
| “Mọi BuildKit cache từ ngoài đều bị nhiễm độc.” | Cache import có thể an toàn khi nguồn, quyền và output verification phù hợp. |
| “Chỉ cần đặt cache key theo branch là xong.” | IAM và quyền sửa workflow/daemon vẫn có thể vượt qua tên key. |
| “PR và release dùng cùng ref không sao vì BuildKit hash content.” | Nếu PR có quyền xuất bản input trusted, hash không thay authenticity policy. |
| “CI providers luôn chặn PR ghi cache của main.” | Semantics phụ thuộc provider, scope, workflow và permissions thực tế; cần verify. |
| “Chữ ký final image chứng minh mọi cache record đã được ký.” | Signature final artifact khác chữ ký/nguồn cache, nếu có. |
| “Provenance luôn ghi toàn bộ cache hits.” | Nhiều định dạng chỉ ghi source/materials; forensic cache cần logs/audit thêm. |
| “`--cache-to mode=max` chỉ thêm metadata, không có dữ liệu nhạy cảm.” | Nó có thể làm xuất nhiều intermediate results/layers hơn. |
| “`mode=min` chắc chắn không thể làm lộ secret.” | Secret đã vào final layer/config/metadata vẫn có thể bị lộ. |
| “Xóa secret ở một `RUN` sau xóa mọi dấu vết trong cache.” | Intermediate layers/results có thể còn chứa nội dung trước đó. |
| “`RUN --mount=type=secret` làm mọi script an toàn.” | Script vẫn có thể sao chép, in hoặc gửi secret ra ngoài. |
| “Thay secret sẽ tự invalidated cache.” | Giá trị secret mount thường không nằm trong cache key. |
| “`sharing=locked` là một cơ chế anti-poisoning.” | Nó giúp đồng bộ truy cập cache, không xác minh nội dung hay actor. |
| “Cache mounts luôn được export cùng registry layer cache.” | Cơ chế và vòng đời cache mounts khác layer cache; cần kiểm tra backend. |
| “Package manager cache có checksums nên không cần lockfile.” | Integrity checks tùy công cụ/config; cần kiểm soát source, phiên bản, scripts. |
| “Chỉ cần `--no-cache` thì chắc chắn có build sạch và an toàn.” | Cache mounts, workspace, dependency sources và builder vẫn cần xem xét; no-cache không scan. |
| “Dùng `--pull` là đã xác minh nguồn image.” | Pull có thể nhận image mới; phải pin digest và verify publisher/provenance. |
| “Cache cold và warm phải có cùng digest trong mọi môi trường.” | Timestamps, toolchain, platform, metadata và nondeterminism có thể tạo khác biệt. |
| “Không giống cold build chắc chắn là attacker.” | Sai khác là tín hiệu cần điều tra; chưa đủ để kết luận malicious poisoning. |
| “Build nhanh hơn vì cache nên có thể bỏ scan.” | Final image vẫn phải qua gates bảo mật theo digest và advisory mới. |
| “Rootless builder giải quyết hết cache poisoning.” | Rootless có thể giảm host privilege, không thay cache IAM, trust isolation hoặc artifact policy. |
| “Xóa cache nghi ngờ là đủ kết thúc sự cố.” | Cần xác định final images, Pod đang chạy, credentials, evidence và nguyên nhân gốc. |
| “Cache không còn dùng thì không cần quản lý quyền.” | Refs/object copies vẫn có thể chứa dữ liệu hoặc được import về sau nếu không revoke/expire. |

## 20. Câu hỏi ôn tập có giải thích

**1. Build cache poisoning là gì?**  
Là tình huống actor cố ý khiến dữ liệu/record cache hoặc quyền lựa chọn cache bị điều khiển theo cách làm builder reuse kết quả không đúng kỳ vọng, có thể ảnh hưởng output hoặc bảo mật. Phải chỉ ra đường quyền/điều kiện cụ thể; không phải mọi cache miss hoặc output khác đều là tấn công.

**2. Build cache và final image registry có giống nhau không?**  
Không. Build cache lưu kết quả tạm/metadata giúp reuse; final image là artifact được phân phối/deploy. Cache có thể nằm ở registry nhưng không tự là final deployable image đã được phê duyệt.

**3. Tại sao cache có SHA-256 hợp lệ vẫn có thể không đáng tin?**  
Hash chỉ nhận dạng nội dung; người có quyền publish object có thể tạo byte mới với digest hợp lệ. Cần xác minh writer identity, authorization và policy import.

**4. Khi nào một PR chưa tin cậy là nguy cơ cho release cache?**  
Khi PR có quyền ghi cache mà protected release import, hoặc có khả năng sửa workflow/source cache của release, trong điều kiện reuse có thể ảnh hưởng build output. CI provider có thể chặn bằng scope; phải kiểm tra thật.

**5. Tại sao phân quyền import và export nên tách?**  
Consumer có thể được phép đọc cache sanitized nhưng không được phép ghi cache protected. Tách quyền giúp ngăn untrusted job biến cache thành input đáng tin cho release.

**6. `--cache-from type=registry` tự kiểm tra chữ ký final image không?**  
Không tự mặc định. Cache import dùng cơ chế backend/builder; signature/provenance phải được enforce bởi policy cụ thể, và final output còn cần verify riêng.

**7. `mode=max` khác `mode=min` thế nào?**  
Trong những exporters hỗ trợ, max có thể export nhiều intermediate results hơn min, tăng cache reuse nhưng mở rộng dữ liệu lưu trữ và khả năng lộ source/secrets nếu intermediate layers chứa chúng.

**8. Tại sao intermediate stage có thể rò dữ liệu dù final image không chứa file đó?**  
Vì build results/layers của stage trước có thể được export trong cache. Xóa file ở layer sau không bảo đảm xóa nội dung cũ trong các object đã được lưu.

**9. Cache mount `type=cache` khác layer cache thế nào?**  
Cache mount là vùng mutable được đưa vào một `RUN` để công cụ đọc/ghi qua builds; layer cache là result của operation có thể được reuse. Cache mount không tự trở thành final layer, nhưng dữ liệu nó cung cấp có thể ảnh hưởng output `RUN`.

**10. `sharing=locked` có chứng minh cache integrity không?**  
Không. Nó giúp quản lý truy cập đồng thời khi được hỗ trợ; dữ liệu vẫn cần trusted source/lockfile/integrity checks.

**11. Vì sao changing secret contents không luôn invalidated cache?**  
Builder thường không đưa **giá trị secret** vào cache key để bảo vệ bí mật. Nếu output phụ thuộc vào giá trị đó, cần thiết kế để build xác định và cache bust bằng input không nhạy cảm khi cần.

**12. Nếu `RUN apt-get update` nhận cache hit sau khi repository có bản vá thì sao?**  
Không có bảo đảm chỉ mục package đã được cập nhật. Cần quy trình rebuild với dependency source/version kiểm soát, re-scan final image và đánh giá advisory.

**13. Có nên chạy `docker builder prune` trên CI daemon production để xử lý nghi cache poisoning?**  
Không tự ý. Nó có thể xóa evidence và ảnh hưởng builds khác; phải bảo toàn dữ liệu, cô lập nguồn, có owner phê duyệt và xây lại trong builder sạch khi cần.

**14. Vì sao một CI cache key chỉ có tên repository chưa đủ cho compiler native outputs?**  
Có thể trộn platform/toolchain/version hoặc trust tiers khác nhau. Cần scope đúng và công cụ phải verify output, thay vì chỉ tin folder name.

**15. `--no-cache` có bảo đảm toàn bộ build không phụ thuộc dữ liệu cũ không?**  
Không hoàn toàn. Cache mounts, package manager caches, workspace, external registries và builder state vẫn có thể ảnh hưởng; cold incident rebuild nên dùng builder sạch và input đã khóa.

**16. Tại sao rootless builder chưa đủ để loại nguy cơ poisoned cache?**  
Rootless giảm một phần đặc quyền host theo cấu hình, nhưng dữ liệu cache vẫn có thể được tạo/ghi bởi actor không đáng tin hoặc được release import sai nguồn.

**17. Cache bị xóa và builder fail: có nên tắt scan để chạy cho kịp không?**  
Không. Có thể cold build trong môi trường đáng tin với các gates bình thường; cache là tối ưu hiệu năng, không phải điều kiện để vô hiệu kiểm tra bảo mật.

**18. Lúc nào nên dùng `mode=max`?**  
Khi nhu cầu reuse intermediate stages được chứng minh, cache backend có IAM/retention phù hợp và những dữ liệu trung gian đã được review không vi phạm policy. Không bật mặc định vì kỳ vọng tăng tốc.

**19. Tại sao một CI signing identity có thể ký artifact sai nguồn dù chữ ký hợp lệ?**  
Nếu CI ký mọi output mà không kiểm tra cache/base/dependencies/materials, chữ ký chỉ xác nhận signer ký artifact, không chứng minh đầu vào được chấp thuận.

**20. Cần ghi những gì để biết một cache ref có ảnh hưởng production không?**  
Cache source/ref/digest và writer, CI runs nhập cache, builder/source/materials, final image digests, registry releases, deployments và runtime inventory, kèm logs/audit và policy.

**21. Phân biệt cache stale và malicious poisoning ra sao?**  
Stale là dữ liệu cũ chưa được cập nhật; poisoning có yếu tố cố ý điều khiển cache. Chỉ đưa ra kết luận malicious nếu có bằng chứng về actor, đường quyền và hành vi.

**22. Vì sao cache scan PASS từ hôm trước không thay quét final image hôm nay?**  
Artifact/digest/platform và vulnerability database có thể khác; dependency được thêm trong build; scan cũ không bao phủ output hiện tại.

**23. Nếu registry mirror cache ref chuyển digest ngoài giờ release, cần làm gì?**  
Ghi nhận thay đổi, xác định writer/permissions và builds đã import, bảo toàn audit, tạm chặn nguồn nghi ngờ, build sạch và đối chiếu artifacts nếu cần; không mặc định tất cả deployments đã bị tấn công.

**24. Nếu sử dụng public cache đã được sanitise cho PR, điều kiện gì quan trọng?**  
Đã review dữ liệu không chứa secrets/private source, ref có nguồn rõ, có quyền đọc phù hợp, PR không thể thay trusted release ref và final output vẫn được verify theo policy.

**25. Vì sao cache không thể là single source of truth của dependency?**  
Cache có thể bị GC, stale, sai platform hoặc nhiễm dữ liệu; dependencies phải có nguồn/version/hash/chữ ký và quy trình khôi phục build độc lập.

## 21. Checklist kiểm soát cache poisoning và cache bên ngoài

### 21.1. Trước khi bật external cache

- [ ] **Xác định nguồn:** registry/local/CI/object storage/inline và builder version/driver hỗ trợ.
- [ ] **Trust boundary:** job nào tạo, job nào import, branch/PR/release/tenant nào liên quan.
- [ ] **Owner:** có người chịu trách nhiệm cache repository/namespace và policy ngoại lệ.
- [ ] **IAM:** quyền read/write/delete được cấp riêng, không chia sẻ production push token cho PR.
- [ ] **Cache refs:** đặt tên/scope theo repository, trust tier, target platform và nhu cầu toolchain.
- [ ] **Input identity:** base images pin digest, signer/provenance được kiểm chứng theo policy.
- [ ] **Dependencies:** lockfiles, hashes/signatures, nguồn package và cập nhật bản vá có người quản lý.
- [ ] **Builder isolation:** PR không có quyền ghi state/cache của trusted builder; tránh runtime socket hạ tầng.
- [ ] **Data classification:** biết intermediate layers/cache mount có thể chứa source/secret gì.
- [ ] **Exporter mode:** chọn `mode=min`/`mode=max` theo rủi ro và lợi ích thực tế.
- [ ] **Retention:** TTL/GC, object versioning nếu cần, khả năng revoke và điều tra.
- [ ] **Audit:** registry/cache backend và CI logs đủ truy ra principal/ref/run.

### 21.2. Trong Dockerfile và quá trình build

- [ ] **Cache invalidation:** hiểu `COPY`, `RUN`, args, platform và những nguồn ngoài cache key.
- [ ] **Secret mounts:** không đưa secret qua `COPY`/`ARG`/`ENV`/layers/logs; `RUN` không sao chép bí mật ra output.
- [ ] **SSH mounts:** scope read-only đúng source và không trao cho code không tin cậy.
- [ ] **Cache mounts:** `id`/`sharing`/owner/mode phù hợp, không cross-tenant theo đường backend.
- [ ] **Package cache:** integrity check, transitive dependencies và postinstall scripts được kiểm soát.
- [ ] **Intermediate stages:** review builder/output và file bị copy; không chỉ final runtime.
- [ ] **Dockerfile frontend/toolchain:** builder phiên bản và nguồn được quản lý.
- [ ] **External ref:** `--cache-from` chỉ nhận những sources đã duyệt trong trust tier.
- [ ] **Export destination:** `--cache-to` không cho untrusted job ghi protected refs.
- [ ] **Fallback:** khi cache miss/error, cold build vẫn hoạt động với security gates.

### 21.3. Trước release và sau triển khai

- [ ] **Actual materials:** provenance/build logs đối chiếu base, dependency, source/target platform theo khả năng.
- [ ] **Final digest:** image được ghi bằng digest, không chỉ tag mutable.
- [ ] **SBOM/CVE:** scan final digest hiện hành, triage và ngoại lệ theo policy.
- [ ] **Tests:** startup/integration/security/smoke trên artifact đã build, không bỏ vì cache hit.
- [ ] **Signature:** signer identity/issuer/key được verify theo policy, subject đúng final digest.
- [ ] **Admission:** chỉ deploy artifact đã approved, không tin cache ref thay image release.
- [ ] **Runtime inventory:** map final digest → workload/cluster để xử lý sự cố nhanh.
- [ ] **Monitoring:** phát hiện cache writer lạ, ref drift, permission changes và output anomalies.
- [ ] **Cold rebuild:** có đường dựng builder mới, không import cache nghi ngờ, không phụ thuộc bí mật không kiểm soát.
- [ ] **Incident response:** có playbook bảo toàn evidence, chặn import/export, rotate credentials, rebuild và rollout.
- [ ] **Exception:** mọi ngoại lệ có phạm vi, owner, thời hạn và kế hoạch khắc phục.

### 21.4. Mẫu phiếu kiểm kê một nguồn cache

| Trường | Giá trị cần điền | Trạng thái |
| --- | --- | --- |
| Cache backend | Registry/local/CI/object storage và version | Đã xác minh / Chưa |
| Ref/namespace | Đường đầy đủ và mục đích | Đã xác minh / Chưa |
| Owner | Team, service account, người phê duyệt | Đã xác minh / Chưa |
| Data classification | Final/intermediate layers, source/secret risk | Đã xác minh / Chưa |
| Trusted writers | Principals/CI identity có quyền push/export | Đã xác minh / Chưa |
| Consumers | PR, main, release, repos/tenants | Đã xác minh / Chưa |
| Trust tier policy | Ai được import/export ở mỗi tier | PASS / FAIL / Chưa |
| Platform/toolchain scope | OS/arch/frontend/builder/cache ID | PASS / FAIL / Chưa |
| Import evidence | Builder/run/source/cache digest/logs | Đã xác minh / Chưa |
| Export mode | `min`/`max` hoặc kiểu backend khác | Đã xác minh / Chưa |
| Secret handling | Có secret mounts, layer/config scan, permission review | PASS / FAIL / Chưa |
| Final security gates | SBOM/CVE/test/signature/provenance/admission | PASS / FAIL / Chưa |
| Retention/audit | TTL, owner, revoke, log và khôi phục | PASS / FAIL / Chưa |
| Exception/expiry | Phạm vi và hạn kết thúc | Không có / Có / Chưa |

Không điền “PASS” chỉ vì image build được hoặc cache hit ratio cao. Kết quả phải dựa vào quyền effective, cấu hình backend và bằng chứng có thời điểm.

## 22. Kết luận và bài học rút ra

**Build cache vừa là một tài sản hiệu năng vừa là một ranh giới tin cậy.** Nguồn cache không đáng tin có thể làm sai kỳ vọng của một lần build nếu actor có đường ghi và builder tái sử dụng output liên quan; cache bị export không kiểm soát có thể làm lộ intermediate layers, source hoặc secret; cache cũ có thể giữ dependency chưa được vá dù không có tấn công.

Điểm quan trọng nhất không phải “tắt mọi cache” mà là **tách rõ nơi cache được tạo, ai được ghi, ai được đọc, cache chứa dữ liệu gì và consumer tin nó tới mức nào**. Dùng cache riêng cho PR không tin cậy, bảo vệ cache main/release bằng IAM và builder isolation, quản lý `--cache-from`/`--cache-to`, hiểu `mode=min/max` và `type=cache`, sử dụng secret mounts đúng cách, cùng quy trình cold build khi cần điều tra.

Trong DevSecOps, một build có thể được xem là có bằng chứng khi chuỗi **source commit + approved base/dependencies → trusted builder/cache policy → final image digest → SBOM/scan/provenance/signature → deployment/runtime inventory** được kiểm tra và truy vết. **Cache có thể rút ngắn thời gian thực thi, nhưng không được rút ngắn những kiểm soát quyết định liệu artifact có đáng phát hành hay không.**
