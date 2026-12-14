# Rà soát Dockerfile bằng phân tích tĩnh và kiểm thử image

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Dockerfile an toàn  
> **Chủ đề:** Rà soát Dockerfile bằng phân tích tĩnh và kiểm thử image  
>
> **Câu hỏi trọng tâm:** Dockerfile có thể vượt qua bộ quy tắc lint nhưng image vẫn chứa secrets, chạy bằng root, dùng base image đã có CVE hoặc thất bại khi filesystem chỉ đọc. Cần kiểm tra gì **trước build**, **sau build** và **khi chạy thử** để đưa ra kết luận bảo mật có bằng chứng?

## 1. Mục tiêu học tập và phạm vi bài học

Dockerfile mô tả cách tạo container image, nhưng kết quả cuối không chỉ phụ thuộc nội dung Dockerfile. Những đầu vào khác như base image, build context, remote packages, build arguments, secrets, toolchain, BuildKit/frontend version, CPU architecture và registry policy cũng quyết định artifact được tạo ra.

**Phân tích tĩnh** giúp tìm sai sót hoặc anti-pattern trong Dockerfile và các file liên quan *mà không cần chạy ứng dụng*. **Kiểm thử image** xác minh image đã build có đúng cấu hình, thành phần và hành vi runtime theo yêu cầu. Không phương pháp đơn lẻ nào đủ để xác nhận container an toàn trước mọi hình thức tấn công.

Sau bài học, người học có thể:

1. Phân biệt Dockerfile lint, Dockerfile build checks, policy-as-code, secret scanning, image configuration inspection, vulnerability scanning, SBOM và runtime smoke/security tests.
2. Giải thích vì sao cả **Dockerfile nguồn**, **build context**, **image layers/config**, **registry artifact** và **container đang chạy** đều là đối tượng kiểm tra khác nhau.
3. Sử dụng Hadolint và Docker Build checks đúng phạm vi; biết cách xử lý quy tắc, cảnh báo và các phiên bản khác nhau.
4. Rà soát các chỉ thị `FROM`, `RUN`, `COPY`, `ADD`, `ARG`, `ENV`, `USER`, `WORKDIR`, `ENTRYPOINT`, `CMD`, `HEALTHCHECK` và `SHELL` theo rủi ro.
5. Chỉ ra cách secrets có thể lọt vào build context, image layers, history, logs hoặc provenance.
6. Hiểu lợi ích/giới hạn của image digest pinning, multi-stage builds, package version control, `.dockerignore` và BuildKit secret mounts.
7. Kiểm chứng metadata final image: user, working directory, entrypoint, environment, labels, exposed ports, healthcheck và image digest.
8. Thiết kế smoke tests chạy non-root, drop capabilities, `no-new-privileges`, network isolation và root filesystem read-only khi ứng dụng hỗ trợ.
9. Tạo SBOM và quét lỗ hổng theo **digest** và **platform**, đánh giá severity, policy và false positives một cách có ngữ cảnh.
10. Thiết kế release gate có provenance, signature/attestation, registry policy và khả năng rollback.
11. Viết báo cáo evidence-based, phân biệt **PASS/FAIL/UNKNOWN/NOT_APPLICABLE/ACCEPTED_EXCEPTION**.
12. Thực hành với một image lab an toàn và rà soát pipeline CI mà không cần đặc quyền Docker host sản xuất.

Bài liên hệ xuyên suốt **DEVSECOPS_CONTAINER_SECURITY**: thiết kế image, SBOM, CVE scanning, bảo vệ registry, giới hạn quyền Linux, bảo vệ secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.

## 2. Phân tích tĩnh và kiểm thử image đang trả lời những câu hỏi khác nhau

### 2.1. Bốn mức độ bằng chứng

| Lớp | Đối tượng | Công cụ/phương pháp | Câu hỏi trả lời được |
|---|---|---|---|
| **Source review** | Dockerfile, `.dockerignore`, CI và build scripts | Code review, grep/secret scan, Hadolint, Docker Build checks | Có cấu hình rủi ro hiển nhiên hoặc cú pháp không phù hợp không? |
| **Build verification** | Build execution và metadata | BuildKit, build logs, reproducibility/provenance check | Build có thành công với đầu vào/target mong muốn không? |
| **Artifact assessment** | Image config, manifests, layers, package inventory | `docker image inspect`, SBOM, Trivy/Grype, signatures | Image thật chứa gì, chạy với default gì, có finding nào? |
| **Runtime tests** | Container test và cấu hình runtime | `docker run` hạn quyền, health/HTTP checks, integration, audit | Process có chạy được dưới policy tối thiểu và thể hiện hành vi kỳ vọng không? |

Ngoài bốn lớp này, **deployment verification** phải đánh giá final Kubernetes PodSpec, admission, resolved image digest, node kernel/runtime và chính sách thực thi. Một Dockerfile không thể tự đặt quyền RBAC của Kubernetes cluster hoặc đảm bảo Pod không bị sửa `securityContext` ở deployment.

### 2.2. Sơ đồ pipeline kiểm chứng

```mermaid
flowchart TD
    SRC["Dockerfile + source + lockfiles + build context"] --> SAST["Static: Hadolint / Build checks / secret scan / policy"]
    SAST --> BUILD["Build bằng builder đã duyệt"]
    BUILD --> ART["Image theo digest + manifests/layers"]
    ART --> META["Inspect config và layers"]
    ART --> SBOM["SBOM + CVE/license scan"]
    META --> GATE["Security/quality gate"]
    SBOM --> GATE
    GATE --> TEST["Runtime smoke / negative security tests"]
    TEST --> SIGN["Signature, provenance/attestation"]
    SIGN --> DEP["Promote và deploy đúng digest"]
    DEP --> RUNTIME["Admission, telemetry, drift và incident response"]
```

Thứ tự cụ thể giữa test/scan/sign có thể khác theo hệ thống; điều không đổi là **mọi evidence phải khớp cùng artifact identity** và một bước kiểm tra thất bại phải có chính sách chặn hoặc xử lý minh bạch.

### 2.3. Ví dụ kết luận sai

- “Hadolint PASS” **không chứng minh** base image không có CVE.
- “BuildKit `--check` PASS” **không chứng minh** mọi Dockerfile instruction an toàn.
- “Trivy không thấy CVE HIGH” **không chứng minh** không có malware, misconfiguration, secrets hoặc kernel CVE.
- “Dockerfile có `USER 10001`” **không chứng minh** Kubernetes workload thực chạy UID đó nếu deployment override.
- “Image ID là `sha256`” **không chứng minh** signer/CI đáng tin.
- “Container chạy được” **không chứng minh** nó chạy được với `--read-only`, hạn chế capabilities hoặc network policy production.
- “Một kiến trúc đã test” **không có nghĩa** các child manifests khác trong multi-platform index cũng đạt.

Mục tiêu không phải có thật nhiều nhãn xanh, mà là có **bằng chứng đủ để chấp thuận release với mức rủi ro được xác định**.

## 3. Threat model: Dockerfile là mã cấu hình có thể dẫn đến thực thi

### 3.1. Trust boundary trong build

Dockerfile không chỉ là metadata. `RUN` có thể chạy shell, package manager, build tools và download dependencies trong build environment. Base image có thể định nghĩa user, shell, entrypoint, filesystem và toolchains mà người viết Dockerfile không kiểm soát hoàn toàn.

Các tác nhân và tài sản:

| Thành phần | Bề mặt rủi ro | Tài sản có thể ảnh hưởng |
|---|---|---|
| Developer/PR | Sửa Dockerfile và build scripts | CI jobs, artifacts, deployment |
| Base image publisher | Chèn package/binary độc hại hoặc đổi tag | Image runtime, build secrets nếu cấp sai |
| Package registry | Dependency poisoning, compromised artifact | Build output, SBOM, credentials |
| CI runner/builder | Quyền filesystem, registry token, Docker socket | Build host, cache, secret store, other jobs |
| Build context | Source/`.env`/private keys vô tình được gửi vào build | Secrets trong layers/logs/cache |
| Image registry | Retag, delete, push, impersonation | Artifact identity, rollback |
| Runtime deployment | Override user/capabilities/mounts | Host resources, workload data |
| Scanner/attestor | Sai coverage, thiếu update, giả report | False confidence khi release |

### 3.2. Một chuỗi tấn công thường gặp

```mermaid
flowchart LR
    PR["PR sửa Dockerfile / script"] --> CI["CI build job"]
    CI --> BUILDER["Builder có network và secrets"]
    BUILDER --> REG["Push image tới registry"]
    REG --> K8S["Deploy workload"]
    V1["Untrusted base/package"] -. "Có thể chạy ở build" .-> BUILDER
    V2["Thiếu .dockerignore"] -. "Sensitive files vào context" .-> BUILDER
    V3["Docker socket của host"] -. "Mở management API" .-> CI
    V4["Không verify release digest"] -. "Artifact drift" .-> K8S
```

Để giảm rủi ro, phải kiểm soát **nguồn đầu vào và quyền của builder**; không chỉ yêu cầu final image chạy non-root.

### 3.3. Kiểm tra cần dùng quyền thấp

Kiểm tra Dockerfile bằng parser/linter không nên đòi `sudo` hoặc Docker daemon rootful. Khi thực sự cần build/run:

- Dùng builder/engine **lab hoặc CI cô lập** đã được phê duyệt.
- Không đưa `/var/run/docker.sock` của production vào job không tin cậy.
- Không sử dụng `--privileged` để làm cho build/lab “chạy được”.
- Không mount home directory, SSH keys hoặc Kubernetes credentials vào test container.
- Không gửi raw logs chứa secrets lên hệ thống phân tích không được phép.
- Không chạy image không rõ nguồn trên host nhạy cảm chỉ để thử.

## 4. Quy trình rà soát Dockerfile theo thứ tự

### 4.1. Tám nhóm câu hỏi

1. **Nguồn:** `FROM` trỏ registry nào, tag/digest nào, có trust policy và update workflow?
2. **Build context:** file nào được gửi tới daemon/builder, có `.dockerignore` và secrets vô tình nằm trong context?
3. **Dependencies:** package versions/lockfiles, remote downloads, verify checksum/signature, OS/runtime packages?
4. **Build privileges:** `RUN` shell/curl/scripts có chạy dưới quyền root, build secrets có được giới hạn?
5. **Artifact:** final stage chứa toolchain, package manager, cache, private data hoặc binary ngoài nhu cầu không?
6. **Runtime identity:** `USER`, `WORKDIR`, `ENTRYPOINT`, `CMD`, cổng, volume, quyền file?
7. **Runtime constraints:** image có chạy được dưới non-root, seccomp, NNP, read-only rootfs, resource/network policy?
8. **Evidence:** linter/checks, image inspect, SBOM, CVE scan, test results, signed provenance, artifact digest có đầy đủ?

### 4.2. Mẫu báo cáo cho một finding

| Trường | Ví dụ |
|---|---|
| Rule ID | `DF-SECRET-001` (ID nội bộ minh họa) |
| File:line | `Dockerfile:18` |
| Control | Không lưu credential trong image |
| Evidence | Có `ARG SERVICE_TOKEN` dùng trong `RUN`/logs |
| Impact | Token có thể lộ qua history, layers, CI output hoặc attestations |
| Confidence | High/Manual review |
| Status | FAIL |
| Recommendation | BuildKit secret mount và credential scoped |
| Owner | Service/Platform |
| Retest | Inspect image/history, secret scan artifact và log, rebuild từ nguồn tin cậy |

Không nên dựa vào một rule ID để kết luận **token đã bị công khai**. Cần điều tra nơi secret đã đi qua, thay khóa nếu có nguy cơ lộ, và ghi rõ bằng chứng.

## 5. Hadolint: linter Dockerfile có tích hợp kiến thức ShellCheck

### 5.1. Hadolint là gì?

**Hadolint** là công cụ lint Dockerfile, nhận diện một tập quy tắc về Dockerfile best practices và có thể đưa một số `RUN` shell expressions qua **ShellCheck** để phát hiện vấn đề shell phổ biến. Nó phù hợp cho phản hồi nhanh trong editor và CI, trước khi build.

Hadolint **không** tự động kiểm tra đầy đủ tình trạng CVE của final image, runtime capabilities, ký/provenance hoặc registry IAM. Kết quả phụ thuộc version và bộ rules/config đang bật.

### 5.2. Các lệnh đọc file local

Nếu binary đã được tổ chức cài đặt/cho phép:

```bash
hadolint --version
hadolint Dockerfile
```

Trong CI có thể cho rule có mức severity cụ thể chặn build; cú pháp và rule set cần đối chiếu **version của Hadolint đang dùng**. Không tự lấy bản chạy `latest` từ URL ngẫu nhiên hoặc chạy `curl ... | sh` để cài linter.

### 5.3. Nhóm quy tắc điển hình

| Nhóm | Anti-pattern | Lý do |
|---|---|---|
| Base image | `FROM ubuntu:latest` | Mutable, version không rõ, thiếu kiểm soát digest |
| Package install | `RUN apt-get install ...` không ghép update và cleanup hợp lý | Cache và package state không ổn định |
| Shell | `RUN curl URL | sh` | Pipeline có thể che lỗi, remote code chưa verify |
| Paths | `RUN cd /app && ...` thay vì `WORKDIR` | Khó duy trì ngữ nghĩa giữa các layers |
| File copies | `ADD` cho copy file nội bộ bình thường | `ADD` có semantics khác, nên cân nhắc `COPY` |
| User | Final image mặc định root | Root process tăng tác động khi app bị RCE |
| Runtime args | Shell form entrypoint có thể gây vấn đề signal/argument | Khó xử lý signal/PID1 trong một số ứng dụng |

Một số rule IDs thường gặp trong Hadolint gồm `DL3006` (base image tag), `DL3007` (tag latest), `DL3008` (pin apt packages) và `DL3009` (xóa apt lists). **Không coi các IDs hoặc severity là bất biến**: kiểm tra theo bản Hadolint đang sử dụng và policy của tổ chức.

### 5.4. Quy tắc không phải chân lý độc lập

Ví dụ `DL3008` có thể ưu tiên pin phiên bản package để tăng reproducibility. Nhưng khi distro phát hành security update, pin cố định quá lâu tạo CVE tồn đọng. Cần **lịch cập nhật dependencies** và vendor advisory, không chọn giữa “pin mãi mãi” và “luôn tải latest” một cách cực đoan.

Một ngoại lệ hợp lý có thể được phê duyệt khi toolchain/distro có cơ chế cập nhật/lock khác; báo cáo phải ghi rationale, owner và review date.

### 5.5. Ignore rule có cần thiết không?

Đôi khi rule quá rộng hoặc không áp dụng với kiến trúc của dự án. Có thể cấu hình Hadolint per-file/repository hoặc tắt rule theo cú pháp mà phiên bản hỗ trợ, nhưng:

- Giải thích **vì sao** rule không áp dụng.
- Ưu tiên sửa Dockerfile trước khi ignore.
- Không tắt toàn bộ quy tắc chỉ để CI xanh.
- Gắn exception owner và hạn review.
- Chạy lại nếu Dockerfile/base version được nâng cấp.

**Anti-pattern:** định nghĩa linter PASS bằng cách tắt mọi rule high-severity. Kết quả đó chỉ nói tool không còn báo lỗi, không phải risk đã giảm.

## 6. Docker Build checks: phân tích Dockerfile trước khi tạo image

### 6.1. BuildKit có các kiểm tra Dockerfile

Docker BuildKit/Buildx có hệ thống **Dockerfile build checks** để báo các vấn đề như tên stage, instruction casing, ARG/variable undefined, `SecretsUsedInArgOrEnv` và một số cảnh báo cú pháp/semantics theo frontend version.

Trên môi trường đã có Docker Buildx tương thích, có thể thử:

```bash
docker buildx version
docker buildx build --check .
```

Một số phiên bản Docker CLI hỗ trợ dạng:

```bash
docker build --check .
```

Đây là chế độ kiểm tra build definition; **không tương đương một full image build/runtime test**. Các flags/behavior kiểm tra cần đối chiếu Dockerfile frontend và Buildx version. Nó có thể cần đọc build context nhưng không nên coi là lệnh thực thi `RUN` hay push artifact.

### 6.2. Ví dụ điều kiện bị phát hiện

```dockerfile
FROM alpine:3.21 as runtime
ARG SECRET_TOKEN
ENV API_TOKEN=$SECRET_TOKEN
WORKDIR /app
CMD ["sh", "-c", "echo ready"]
```

Ví dụ có hai chủ đề cần review:

- `ARG/ENV` với tên giống secret có thể gây cảnh báo `SecretsUsedInArgOrEnv`; đây là **heuristic**, không chứng minh token thật đã được truyền.
- Cách viết `as` và `FROM` khác casing có thể bị rule `FromAsCasing` nhắc style.

Dù không có cảnh báo, **không được đưa secret qua ARG/ENV** theo nghĩa chung, vì giá trị có thể đi vào image metadata/history/logs hoặc artifact provenance. Dùng build secret mounts đúng mục đích.

### 6.3. So sánh Hadolint và BuildKit checks

| Tiêu chí | Hadolint | Docker Build checks |
|---|---|---|
| Cần chạy daemon/build image? | Thường không | Không cần thực thi full build, nhưng cần Docker Buildx/frontend phù hợp |
| Mục tiêu | Best practices Dockerfile, một số shell issues | Cú pháp/semantics Dockerfile frontend và lint rules nội bộ BuildKit |
| ShellCheck | Có tích hợp ở phạm vi hỗ trợ | Không thay full ShellCheck |
| Có phát hiện CVE final image? | Không | Không |
| Có chứng minh runtime user non-root? | Không tự động | Không |
| Có thể dùng trong CI gate? | Có | Có |
| Chịu ảnh hưởng tool version? | Có | Có |

Dùng cả hai giúp tăng coverage nhưng còn cần image inspect, vulnerability scanning và runtime tests.

## 7. Rà soát `FROM`, base image và digest pinning

### 7.1. Vì sao base image là dependency chính

Base image cung cấp filesystem, binaries, OS packages, runtime libraries và những defaults như `USER`, `SHELL` hoặc `WORKDIR`. Một Dockerfile gọn vẫn có thể mang rủi ro lớn nếu base image:

- Từ publisher/registry không đáng tin.
- Chứa packages đã biết CVE hoặc không còn được hỗ trợ.
- Có entrypoint/background behavior không mong muốn.
- Gắn tag mutable mà pipeline không lưu digest.
- Không có artifact cho architecture của cluster.
- Không có provenance hoặc không được phép theo tổ chức.

### 7.2. Tag có thể thay đổi; digest xác định object

Ví dụ tham chiếu:

```dockerfile
# Ví dụ không pin:
FROM python:3.13-slim
```

Bản pin theo digest:

```dockerfile
# KHÔNG chạy nguyên văn: thay placeholder bằng digest đã xác minh.
FROM python:3.13-slim@sha256:<REAL_BASE_INDEX_OR_MANIFEST_DIGEST>
```

Pin digest giúp ngăn base tag drift giữa các lần build. Nhưng **không tự cập nhật bản vá**. Cần tự động tạo PR cập nhật digest, kiểm thử/scan và phát hành final image mới.

### 7.3. Không dùng image ID thay registry digest

Docker image ID thường là digest của **image configuration**; registry `repository@sha256:...` thường trỏ tới **manifest hoặc index**. Cùng tiền tố `sha256` không có nghĩa các objects giống nhau.

```bash
docker image inspect python:3.13-slim --format '{{.Id}}'
docker image inspect python:3.13-slim --format '{{json .RepoDigests}}'
```

Lệnh này chỉ hoạt động khi image tồn tại local; registry digest nên được xác minh từ registry tại thời điểm release. Với multi-platform index, một digest top-level có thể trỏ nhiều child manifests; scan/test từng platform được deploy.

### 7.4. Base image digest bất biến không chứng minh an toàn

- Có thể đã pin image độc hại.
- CVE mới được công bố sau ngày pin.
- Registry có thể delete/GC object, làm pull thất bại.
- Base chỉ là một phần; `RUN` và `COPY` vẫn có thể thêm malware/secret.
- Chữ ký/provenance cần trust policy, không thể thay bằng digest đơn độc.

**Mục tiêu:** pin đúng artifact đã duyệt, xác minh nguồn gốc và **có quy trình cập nhật**.

## 8. Rà soát `RUN`, package managers và tải từ mạng

### 8.1. Quy tắc nguy cơ trong build

`RUN` chạy lệnh khi xây image. Nếu nguồn lệnh/đầu vào bị thay đổi, malware có thể vào final artifact hoặc khai thác quyền của build environment. Một số kiểu rủi ro:

- `curl URL | bash` / `wget URL | sh` với script chưa xác minh.
- Tải binary theo URL/tag mutable, không checksum/signature.
- Không khóa package versions/lockfiles theo cách phù hợp.
- Gọi untrusted package postinstall scripts với quyền root.
- Tải dependency qua HTTP không có bảo vệ transport.
- Lệnh cài đặt và cập nhật cache không nhất quán.
- In secret ra build logs qua `set -x`, `echo` hoặc lỗi tool.
- Kéo toolchain/caches từ các runner khác trust domain.

### 8.2. Ví dụ anti-pattern với apt

```dockerfile
# CHỈ ĐỂ REVIEW, KHÔNG ĐỀ XUẤT.
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y curl ca-certificates
```

Các vấn đề:

- Base tag không pin digest.
- `apt-get update` và `apt-get install` tách thành layers, có thể ảnh hưởng cache consistency.
- Không xóa package list cache trong cùng instruction.
- Phạm vi package không rõ đã tối giản.
- Package versions chưa khóa; độ lặp lại phụ thuộc repository snapshot/vendor policy.
- Chưa thiết lập runtime `USER` và final artifact cleanup.

### 8.3. Ví dụ cải tiến cơ bản

```dockerfile
# CHỈ MINH HỌA — production còn phải pin base, kiểm soát package snapshot.
FROM debian:bookworm-slim

RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

Đây là mẫu cho Debian-based base; **không dùng apt** trong Alpine/Distroless. Nếu có pipeline yêu cầu package pinning, lựa chọn exact package versions hoặc repository snapshot cần được review cùng cơ chế patch và vendor backports. Đừng cài packages “để tiện debug” lên final production image.

### 8.4. Pipeline shell và `pipefail`

Dạng shell:

```dockerfile
# Anti-pattern: lỗi của wget có thể bị che bởi shell pipeline semantics.
RUN wget -qO- https://example.invalid/install.sh | sh
```

Dù đã đặt `set -o pipefail` ở shell hỗ trợ, **vẫn còn** rủi ro thực thi untrusted remote script. Cần:

1. Nguồn download được allowlist.
2. Transport TLS/server identity được verify.
3. Artifact được pin bằng digest/checksum hoặc signature xác minh.
4. Toolchain/script được review, không chạy tùy ý trong host privileged builder.
5. Credentials chỉ cấp đúng job/step.
6. Build logs/provenance ghi đủ nhưng không lộ secrets.

**Lưu ý:** `/bin/sh` của nhiều base images (ví dụ dash) không hỗ trợ `pipefail`; linter và Dockerfile phải xét shell thực tế. Thay shell toàn image chỉ để yên warning có thể tạo khác biệt hành vi, nên cân nhắc tách download và checksum validation bằng thao tác rõ ràng.

## 9. `.dockerignore` và bảo mật build context

### 9.1. Build context là dữ liệu được gửi/cho builder xem

Với `docker build .`, build context có thể bao gồm thư mục source theo phạm vi Dockerfile/frontend, trừ các pattern được loại trừ. Nếu thư mục chứa `.env`, SSH key, files backup hoặc credentials, chúng **có thể được đưa vào context**; một `COPY . .` không chọn lọc có thể đặt chúng vào image layers.

Build context có thể đến từ Git, remote URLs hoặc named contexts; cách thu thập và file exclusions khác theo source. Cần đánh giá **đúng context được CI cung cấp**, không chỉ xem Dockerfile.

### 9.2. Ví dụ `.dockerignore` có ích

```dockerignore
.git
.env
.env.*
*.pem
*.key
*.p12
**/.aws
**/.ssh
node_modules
coverage
dist
tmp
*.log
```

Đây là mẫu **minh họa**, cần chỉnh theo dự án. Không nên copy nguyên vì một số ứng dụng có thể cần thư mục `dist` để build, hoặc có file `.env.example` không nhạy cảm. Một số `Dockerfile.dockerignore` riêng có thể có thứ tự ưu tiên khác tùy Docker version và build path.

### 9.3. `.dockerignore` không phải secret manager

- Pattern ignore sai có thể để lọt file; cần kiểm thử context.
- File secret đã từng `COPY` vào layer rồi `RUN rm` ở layer sau vẫn có thể tồn tại trong layer lịch sử.
- BuildKit secrets/SSH mounts cần thiết cho các bước dùng credential, thay vì `ARG`/`ENV`.
- Source repository/history/CI logs vẫn cần secret scanning riêng.
- Một file không nằm trong final filesystem **không đủ** chứng minh chưa từng đi qua build cache, history, provenance hoặc external logs.

**Kiểm soát thực tế:** review `.dockerignore` + scan repo/context + dùng secret mounts + rà image artifact + kiểm soát builder/cache trust domain.

## 10. Secrets: `ARG`, `ENV`, `COPY` và BuildKit secret mounts

### 10.1. Anti-pattern kinh điển

```dockerfile
# KHÔNG LÀM: credentials trong build args hoặc image metadata.
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm config set //registry.npmjs.org/:_authToken=$NPM_TOKEN
```

Secrets qua `ARG`/`ENV` có thể xuất hiện trong image config, layer history, logs hoặc build metadata/provenance tùy lệnh, builder và CI. Việc xóa ở stage sau không bảo đảm loại khỏi layers đã tạo.

### 10.2. Ví dụ dùng BuildKit secret mount

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./

# Chỉ có secret tại đúng RUN step.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
RUN npm run build
```

Ví dụ minh họa cần điều chỉnh stage, npm scripts và app, không phải Dockerfile sản xuất hoàn chỉnh. CI có thể truyền file npmrc bí mật:

```bash
# Chỉ dùng trong builder lab/CI được phê duyệt, không xuất raw file ra logs.
docker buildx build \
  --secret id=npmrc,src=/secure/ci/npmrc \
  --tag approved-registry.example.invalid/team/app:ci-123 \
  .
```

Đường dẫn `/secure/ci/npmrc` và hostname là placeholder; không chạy nguyên văn. Secret mount chỉ xuất hiện theo phạm vi RUN step và **không mặc định trở thành layer**. Tuy nhiên, build script vẫn có thể **tự sao chép/in secret ra output**, nên cần kiểm soát logs và rà artifacts.

### 10.3. Khi cần SSH để lấy dependency

BuildKit hỗ trợ SSH forwarding theo cơ chế thích hợp (ví dụ `RUN --mount=type=ssh` và `docker buildx build --ssh ...`). Nó có thể tránh copy private key vào image. Nhưng:

- SSH agent/user credentials vẫn là quyền nhạy cảm của CI job.
- Chỉ cấp cho builder/step tin cậy.
- Bảo vệ known hosts/server identity.
- Không dùng `StrictHostKeyChecking=no` để bỏ xác minh.
- Không cho code PR không tin cậy tự lấy signing/publishing SSH credentials.

### 10.4. Nếu secret đã lọt image

1. **Thu hồi/rotate** credential nếu có khả năng bị lộ, không chỉ sửa Dockerfile.
2. Xác định layers, image config, cache, registry, scan artifacts và CI logs đã chứa dữ liệu không.
3. Rà các tags/digests đã push hoặc copy sang registry khác.
4. Xóa/revoke theo chính sách và retention, nhưng **không giả định xóa tag sẽ xóa hết bytes cũ ngay lập tức**.
5. Build lại từ nguồn tin cậy bằng secret mount.
6. Verify artifacts mới, triage incident evidence và cập nhật detection.
7. Ghi root cause và trách nhiệm owner; không công khai secrets trong ticket.

## 11. Final image: user, filesystem, process và least privilege

### 11.1. `USER` là điều kiện cần nhưng chưa đủ

Dockerfile không ghi `USER` thường kế thừa user từ base image hoặc root mặc định tùy base. Nếu ứng dụng chạy root, khi bị RCE có thể có quyền lớn trong container; nguy cơ tăng thêm nếu deployment cấp capabilities, host mounts hoặc socket.

```dockerfile
WORKDIR /app
USER 10001:10001
ENTRYPOINT ["/app/server"]
```

Tuy nhiên:

- UID/GID cần có quyền đọc/execute binaries và config.
- Thư mục writable cần thuộc quyền phù hợp; không dùng `chmod 777`.
- Process cần listen cổng cao (ví dụ 8080) trừ khi có chính sách đặc biệt.
- Kubernetes Pod securityContext có thể override Dockerfile `USER`.
- Rootless daemon khác với process non-root; một cái không bảo đảm cái kia.
- Chỉ sử dụng image `USER 10001` không tự chặn `--privileged` hoặc Docker socket mount.

### 11.2. Chạy root filesystem read-only

`readOnlyRootFilesystem: true` trong Kubernetes hoặc `docker run --read-only` giúp giới hạn ghi lên root filesystem của container. Nhưng app có thể cần ghi:

- `/tmp` hoặc cache.
- PID file hoặc UNIX socket.
- Một thư mục upload, runtime state.
- Certificates/CA cache được tạo lúc chạy.

Thiết kế cần xác định **chính xác đường dẫn nào được ghi**, cấp `tmpfs` hoặc volume hẹp với ownership đúng. Không đặt toàn filesystem writable chỉ để tránh một lỗi startup.

### 11.3. `ENTRYPOINT` và `CMD`

Ví dụ JSON exec form:

```dockerfile
ENTRYPOINT ["/usr/local/bin/server"]
CMD ["--port", "8080"]
```

Ưu điểm thường là process chính nhận signals trực tiếp hơn so với dạng shell form, hỗ trợ graceful shutdown khi app xử lý SIGTERM đúng. Nhưng:

- Exec form vẫn có thể gọi shell nếu cố ý viết `["sh","-c", "..."]`.
- App process có thể cần init cho zombie reaping hoặc signal forwarding theo thiết kế.
- `CMD` và `ENTRYPOINT` có thể bị container runtime/Pod spec override.
- Một image có healthcheck không chứng minh service không có vulnerability.

### 11.4. `EXPOSE` và networking

`EXPOSE 8080` là metadata mô tả cổng dự định, **không tự publish port** lên host/Internet. Nếu Dockerfile chỉ ghi `EXPOSE 80`, điều đó không chứng minh process bind được 80 khi chạy non-root hay khi daemon rootless.

Kiểm tra policy mạng ở **deployment**, bao gồm publish/listeners, firewall, NetworkPolicy, ingress/TLS và egress restrictions.

### 11.5. Runtime scan cần phân biệt image config và container config

| Kiểm tra | Image default | Runtime deployment có thể thay? |
|---|---|---|
| `Config.User` | UID/GID mặc định | Có, `docker run --user` hoặc Pod securityContext |
| `Config.Entrypoint/Cmd` | Process command | Có, runtime args/command |
| `Config.Env` | Environment image | Có, Pod env/envFrom; nhưng env image vẫn nằm trong artifact |
| `WorkingDir` | Thư mục làm việc | Có tùy runtime |
| `ExposedPorts` | Metadata cổng | Port publish/Service/Ingress quyết định exposure |
| `Healthcheck` | Default health logic | Runtime/orchestrator có thể override hoặc dùng probes khác |
| `Volumes` | Metadata volume mounts | Runtime mount cụ thể có thể thay |
| `RootFS layers` | Bytes image | Container writable layer và mounts được thêm khi chạy |

**Không nên kết luận về bảo mật production chỉ từ Dockerfile; phải kiểm tra final image và Pod/Compose manifests được triển khai.**

## 12. Multi-stage build và giảm bề mặt tấn công của final image

### 12.1. Vì sao cần tách builder khỏi runtime?

Build stage có thể cần compiler, package manager, headers, VCS clients, shell và test tools. Chúng cần thiết khi build nhưng thường không cần trong container chạy production. **Multi-stage build** cho phép chỉ chép output được chọn sang final runtime stage.

```mermaid
flowchart LR
    SRC["Source + lockfiles"] --> B["Builder stage: compiler, package manager, test tools"]
    B --> TEST["Build artifacts đã kiểm thử"]
    TEST --> R["Final runtime stage: binary + runtime libs cần thiết"]
    R --> I["Image config: USER, ENTRYPOINT, WORKDIR"]
    I --> DEP["Deployment: seccomp, NNP, volumes, network policy"]
    B -. "Không tự động copy mọi toolchain" .-> R
```

Giảm kích thước và thành phần giúp thu hẹp một số đường tấn công, nhưng **image nhỏ không đồng nghĩa hết CVE**. Final artifact vẫn có thể có binary dễ khai thác hoặc secrets trong file được `COPY` sang.

### 12.2. Ví dụ Go multi-stage

```dockerfile
# syntax=docker/dockerfile:1

# CHỈ MINH HỌA: production cần pin digest các base image.
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=builder --chown=10001:10001 \
    /out/server /usr/local/bin/server

USER 10001:10001
WORKDIR /
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
```

**Điều kiện:** source phải thực sự có `./cmd/server` và là ứng dụng Go không cần CGO; nếu không, build lỗi hợp lệ. Alpine final stage được chọn theo target platform khi builder hỗ trợ multi-platform. Cần scan cả child amd64/arm64 nếu triển khai trên hai kiến trúc.

### 12.3. Những kiểm tra với multi-stage

- `FROM` ở mọi stage có nguồn gốc tin cậy và chính sách pin/update.
- Builder không nhận signing key/registry admin token trừ step thật sự cần.
- Không `COPY --from=builder /` hoặc chép cả build tree vào runtime.
- Chỉ giữ binary và runtime libs/assets bắt buộc.
- Build output có quyền ownership/mode đúng cho UID không đặc quyền.
- Secrets được mount trong thời gian ngắn, không copy vào output.
- Compiler architecture đúng với final runtime platform.
- Runtime image được smoke test ở đúng OS/architecture.
- SBOM/scan nhắm tới **final image**, không chỉ builder stage.

### 12.4. Distroless và scratch

Các base như distroless hoặc `scratch` có thể giảm toolchain/shell/package manager có mặt trong final filesystem. Nhưng:

- **Thiếu shell không chứng minh an toàn tuyệt đối**; app binary vẫn có thể có lỗ hổng.
- Một số scanner cần thông tin package metadata bổ sung; thiếu bằng chứng không phải PASS.
- Không thể mặc định dùng lệnh `docker run image sh -c ...` để kiểm tra distroless.
- CA certificates, timezone, NSS/user identity, dynamic libraries và healthcheck cần xem theo app.
- Debug/troubleshooting nên có **debug variant hoặc ephemeral debug workflow được kiểm soát**, thay vì thêm shell và root quyền rộng vào image production.
- `scratch` với binary động có thể thiếu loader/lib, khiến runtime không khởi động.

## 13. Kiểm tra source và build context trước khi build

### 13.1. Trước khi chạy linter

Rà các đầu vào liên quan:

| File/artifact | Những điều cần kiểm tra |
|---|---|
| Dockerfile | Instructions, stages, base references, network downloads, user, secrets |
| `.dockerignore` | Có loại trừ `.git`, `.env`, keys, build artifacts và files không cần? |
| Lockfiles | Dependency versions/integrity, consistency với manifest |
| Build scripts | Chạy code/network nào trong `RUN`? Có log secrets? |
| Package config | Registry domain, TLS verification, scoped tokens, signature/checksum policy |
| CI job config | Builder trust, socket access, credentials, permissions, trigger từ PR |
| Registry policy | Allowed repositories, immutable tags, signing và retention |
| Deployment manifests | Runtime identity, capabilities, mounts, network, image digest |

### 13.2. Source scanning khác Dockerfile lint

Một Dockerfile có:

```dockerfile
COPY . /app
```

có thể vượt một số linter rules nhưng copy cả private key nếu `.dockerignore` thiếu pattern phù hợp. Ngược lại, source secret scanner có thể báo một chuỗi trông như credential nhưng là dữ liệu demo; phải review finding, không in raw token vào log.

Nếu lệnh download package trong `RUN` không pin version, một linter có thể cảnh báo, nhưng linter **không thực sự quan sát** package artifact tải về trong tương lai. Cần thêm integrity checks và artifact SBOM/scan.

### 13.3. Tự xác minh build context

Những câu hỏi hữu ích:

1. Context root thật trong lệnh CI `docker build PATH` là đâu?
2. Có named contexts, remote Git context hoặc `COPY --from` ngoài Dockerfile không?
3. Có file ignore dành riêng Dockerfile không?
4. Có artifacts generated trước build khiến context lớn/bẩn không?
5. Có file secrets trong source tree không? Nếu có, tại sao?
6. Docker build logs có in tên/tokens hoặc URL có embedded credentials không?
7. Builder cache được lưu ở đâu, ai có thể đọc/import nó?

Phải phân biệt **được gửi trong context**, **được COPY vào một layer**, **được ghi ra cache/log** và **có mặt trong final image**. Chúng liên quan nhau nhưng không hoàn toàn là một.

## 14. Kiểm thử image config sau build bằng `docker image inspect`

### 14.1. Vì sao image config là bằng chứng riêng?

Dockerfile chỉ là source. Image có thể được build từ:

- Một Dockerfile khác.
- Một build target/stage khác.
- Base image đã thay tag.
- Build args khác.
- Một platform khác.
- Một release pipeline đã chỉnh sửa instructions.

Vì vậy **đọc final image đã build** mới có thể biết user/entrypoint/env/workdir/ports/labels thực tế trong artifact.

### 14.2. Những lệnh inspect thông dụng

Giả sử đã có image lab `secure-lab:review`:

```bash
docker image inspect secure-lab:review --format '{{.Id}}'
docker image inspect secure-lab:review --format '{{json .RepoDigests}}'
docker image inspect secure-lab:review --format '{{.Config.User}}'
docker image inspect secure-lab:review --format '{{.Config.WorkingDir}}'
docker image inspect secure-lab:review --format '{{json .Config.Entrypoint}}'
docker image inspect secure-lab:review --format '{{json .Config.Cmd}}'
docker image inspect secure-lab:review --format '{{json .Config.Env}}'
docker image inspect secure-lab:review --format '{{json .Config.ExposedPorts}}'
docker image inspect secure-lab:review --format '{{json .Config.Healthcheck}}'
```

`Config.Env` có thể chứa secrets nếu Dockerfile sử dụng `ENV` sai. **Không sao chép output chưa redaction** lên CI public logs hoặc ticket. Những lệnh này đọc metadata local; cần xác định Docker context/daemon host đúng.

### 14.3. Dạng tổng hợp ít dòng

```bash
docker image inspect secure-lab:review \
  --format 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Cmd={{json .Config.Cmd}}'
```

Thao tác đơn giản này có thể giúp phát hiện:

- `Config.User` trống hoặc `0`, cần review quyền mặc định.
- Working directory không phù hợp.
- Command shell form/entrypoint không đúng dự kiến.
- Labels thiếu provenance.
- Image architecture khác target platform.

**Nhưng** rootless image store, Kubernetes overrides và distroless conventions cần được hiểu đúng; không auto-fail chỉ vì user string không có tên username nếu numeric UID rõ ràng.

### 14.4. Image config và OCI manifest digest

`docker image inspect .Id` thường là image config digest. Registry reference dùng `repository@sha256:...` thường trỏ tới image manifest hoặc index. Nếu build multi-platform, một top-level index digest có thể chứa children riêng amd64/arm64.

Lưu record:

```text
Registry/repository:
Top-level manifest/index digest:
Platform OS/arch/variant:
Resolved child digest:
Local image ID/config digest:
Image config USER/ENTRYPOINT/CMD:
Build job/commit/time UTC:
```

Không trộn các trường digest như thể chúng có cùng semantic.

## 15. Phân tích image history, layer và dữ liệu đã từng đưa vào image

### 15.1. Đọc history để nhận biết rủi ro

```bash
docker image history --no-trunc secure-lab:review
```

Kết quả là thông tin về các bước/layers mà Docker có thể cung cấp; **không phải danh sách đầy đủ mọi command/file đã từng tồn tại trong toàn bộ build graph**. Cần chú ý các chỉ thị kiểu:

- `ARG PRIVATE_TOKEN` hoặc `ENV PASSWORD=...`.
- `COPY . .` từ context rộng.
- `RUN curl ...` tải script không có checksum.
- `RUN echo token ...` hoặc `npm config set` có credential.
- `COPY --from=builder` các thư mục có thể chứa private keys.
- `RUN rm secret` ở layer sau khi secret đã copy vào layer trước.

**Nếu phát hiện một secret thật, không in giá trị trong báo cáo.** Ghi đường dẫn/loại finding đã redaction, bảo toàn logs theo incident policy và rotate secret khi cần.

### 15.2. Xóa file ở layer sau có thực sự xóa khỏi artifact?

Ví dụ anti-pattern:

```dockerfile
# KHÔNG LÀM
COPY credentials.json /app/credentials.json
RUN rm /app/credentials.json
```

Trong layered filesystem image, layer trước có thể vẫn chứa bytes file, dù final merged filesystem không nhìn thấy file đó. Một image scanner chỉ xem merged rootfs có thể không phát hiện mọi secrets trong raw blobs; tool cần hỗ trợ quét layer history/metadata hoặc kiểm tra OCI artifacts theo phạm vi đúng.

**Khắc phục:** không đưa secret vào context/image; dùng BuildKit secret mount; build mới từ nguồn tin cậy; thu hồi credential và xử lý artifact cũ đã phân phối.

### 15.3. Image layers khác container writable layer

Đổi/hủy một container trong runtime không sửa được image artifact có digest đã lưu trong registry. Nếu dữ liệu nhạy cảm có mặt trong image layer:

- Xóa file lúc container startup không làm registry artifact biến mất.
- Dùng volume overlay hoặc `rm` trong container không thay image digest.
- Retag sang image mới không tự xóa blobs cũ.
- Cần review retention/garbage collection/mirrors và rotate secrets.

### 15.4. Vì sao layer scanning cần nhiều góc nhìn?

Một security review nên phối hợp:

1. Source/build context secret scan.
2. Image history/config review.
3. Layer-aware content scan khi phù hợp.
4. SBOM/package inventory.
5. CI/build cache và logs review.
6. Registry/retention/pull history nếu có sự cố.

Không khẳng định “grep image filesystem không thấy secret” nghĩa chắc chắn chưa từng lộ secret.

## 16. Vulnerability scanning sau build: quét đúng artifact

### 16.1. Mục tiêu và phạm vi

Image vulnerability scanner thường nhận diện packages, OS release và dependencies/app components, sau đó đối chiếu advisory/CVE database. Một số công cụ còn có chế độ secret/misconfiguration/license checks, nhưng phạm vi phụ thuộc phiên bản/options.

Hai công cụ thường dùng trong hệ sinh thái:

- **Trivy:** image vulnerability scanning, có khả năng quét misconfiguration/secrets/SBOM theo mode và phiên bản.
- **Grype:** vulnerability scanning đối với container images, SBOM và các loại artifact được hỗ trợ.

Cần dùng tool version được duyệt, kiểm soát cập nhật vulnerability database và logging. **Không** lấy kết quả từ một scanner bất kỳ rồi gọi nó là quyết định security gate mà không có policy.

### 16.2. Lệnh quét tham khảo

Giả sử image lab đã được build:

```bash
trivy version
trivy image secure-lab:review

grype version
grype secure-lab:review
```

Chạy trên môi trường được phép vì scanner có thể tải/update vulnerability databases, đọc local Docker daemon/image hoặc registry và phát sinh network traffic. Khi phát hành thật, scan **release digest/child digest** chứ không phụ thuộc tag có thể đổi.

### 16.3. Tách findings theo nhóm

| Kết quả | Cần làm gì? |
|---|---|
| CVE HIGH/CRITICAL có fix | Xác minh package/advisory và ưu tiên update |
| CVE có vendor backport | Đối chiếu distro advisory, tránh false positive chỉ dựa upstream version |
| CVE không reachable | Triage theo usage/exposure; không tự ignore mãi mãi |
| Package không nhận diện | Bổ sung SBOM/build metadata/manual review; không coi PASS |
| Tool chưa có DB mới | Đánh `UNKNOWN`/blocked theo policy; không giả kết quả sạch |
| Image child của ARM64 chưa scan | Không lấy report AMD64 thay thế |
| Scanner báo secret | Xử lý theo mức nhạy cảm, tránh in raw value, rotate khi rủi ro |
| Scan không thấy CVE | Không chứng minh image không malware/logic bug/kernel CVE |

### 16.4. Lệnh gate severity có caveat

Với một số phiên bản Trivy:

```bash
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  secure-lab:review
```

Lệnh có thể dùng trong CI để exit nonzero khi phát hiện findings theo severity filter; **không có nghĩa** quét mọi rủi ro nếu cấu hình scanners mặc định hẹp. Cần pin Trivy version và policy, xác minh behavior khi DB/network errors, giữ báo cáo và không dùng flag ignore bừa bãi.

### 16.5. Scanner không thay host kernel assessment

Một Linux container image thường không chứa kernel Linux của node. Vì vậy:

- Package/CVE findings của image là một lớp.
- Kernel, containerd, runc, Docker daemon và CNI/host drivers cần quản lý bản vá riêng.
- Runtime capabilities/hostPath/Docker socket cũng cần policy riêng.
- Một CVE ảnh hưởng kernel syscall có thể đòi thêm evidence về user namespace/seccomp/LSM và exposure của host.

## 17. SBOM, license và thành phần không nhìn thấy qua Dockerfile

### 17.1. Tại sao cần SBOM?

Dockerfile có thể nói `FROM debian:bookworm-slim` và `COPY --from=builder /out/server`, nhưng không liệt kê:

- Mọi shared library từ base.
- Transitive dependencies từ npm/pip/Go.
- Native addons và vendored binaries.
- Package architecture, source và advisory.
- Compiler/toolchain/build dependency ảnh hưởng supply chain.
- Các artifacts được tải động trong `RUN`.

**SBOM (Software Bill of Materials)** cung cấp bản kê thành phần và quan hệ dependency ở mức mà công cụ thu thập được; nó vẫn có giới hạn coverage.

### 17.2. Ví dụ tạo SBOM với Syft

Nếu tổ chức đã có Syft và quyền đọc image:

```bash
syft version
syft secure-lab:review -o cyclonedx-json
```

Để lưu kết quả trong lab:

```bash
syft secure-lab:review -o cyclonedx-json > sbom-lab.json
```

Lệnh tạo file output tại workspace lab khi người học thực thi; **Worker không cần chạy lệnh này**. Dữ liệu SBOM có thể chứa tên packages, internal modules hoặc URLs; lưu và chia sẻ theo policy.

### 17.3. Kiểm tra đầy đủ SBOM

| Thuộc tính | Câu hỏi |
|---|---|
| Artifact identity | SBOM gắn với image/index/child digest nào? |
| Platform | Có phân biệt `linux/amd64` và `linux/arm64` không? |
| Source | Packages đến từ image filesystem, lockfile, build provenance hay attestation? |
| Format | SPDX/CycloneDX version nào, schema valid không? |
| Coverage | Native binary/vendored dependencies có bị bỏ sót? |
| Scanner version | Thu thập bằng công cụ/version và DB lúc nào? |
| Completeness | Thiếu package DB có được báo UNKNOWN/manual không? |
| Authenticity | SBOM/attestation có signature subject và trusted issuer không? |

SBOM tự thân **không phải kết quả CVE**; nó là đầu vào quan trọng để quản lý rủi ro và theo dõi dependency.

### 17.4. Multi-platform images

Một OCI image index có thể trỏ tới nhiều child manifests. Nếu SBOM được tạo từ một child AMD64 thì **không tự bao phủ ARM64**. Buildx có thể tạo attestations/provenance chứa metadata entries (đôi khi hiển thị `unknown/unknown` trong index); cần phân biệt metadata với runtime platforms.

Release gate nên liệt kê **tất cả child digests có thể chạy** rồi yêu cầu SBOM/scan/test phù hợp với deployment scope.

## 18. Runtime smoke test: kiểm tra hành vi mà linter không thấy

### 18.1. Smoke test là gì?

Smoke test khởi chạy image trong môi trường **cô lập được phê duyệt** rồi kiểm tra tối thiểu:

- Container khởi động và exit code dự kiến.
- Entrypoint/process xử lý arguments, signals.
- UID/GID runtime phù hợp.
- File/config có thể đọc, thư mục cần ghi có quyền đúng.
- Ứng dụng không cần root/privileged hoặc Docker socket.
- Endpoint/healthcheck đáp ứng đúng.
- Có thể chạy với root filesystem read-only nếu yêu cầu.
- Có thể giảm capabilities, bật no-new-privileges/seccomp và giới hạn network.
- Tài nguyên CPU/memory/PID không vượt budget khi smoke test.

Nó không thay integration, pen-test, fuzzing hay production monitoring. **Một image có thể chạy trong smoke test nhưng vẫn chứa lỗ hổng logic hoặc package CVE.**

### 18.2. Lab image non-root đơn giản

Một Dockerfile dễ tự kiểm tra:

```dockerfile
# Dockerfile.lab - CHỈ DÙNG CHO LAB
FROM busybox:1.36

WORKDIR /tmp
USER 10001:10001

CMD ["sh", "-c", "id; echo security-smoke-ok"]
```

Image dùng tag `busybox:1.36` để dễ đọc; release thật phải pin base digest phù hợp và scan theo platform. Process dùng `sh` trong BusyBox, vì vậy ví dụ **không áp cho distroless** thiếu shell. `WORKDIR /tmp` và UID 10001 được giả định phù hợp cho lệnh chỉ in thông tin, không ghi file.

### 18.3. Build và chạy trên Docker Engine lab

```bash
# Chỉ chạy khi Dockerfile.lab đã tạo ở workspace lab được phép.
docker build -f Dockerfile.lab -t secure-lab:review .

docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  secure-lab:review
```

**Kỳ vọng:** process in `id` và `security-smoke-ok`, exit code 0. Nếu rootless engine/cgroup delegation không hỗ trợ một limit cụ thể, phải ghi rõ runtime limitation và điều chỉnh lab có chủ đích; không bỏ toàn bộ controls hoặc gán `--privileged`.

### 18.4. Đọc bằng chứng

```bash
docker image inspect secure-lab:review \
  --format 'User={{.Config.User}} Cmd={{json .Config.Cmd}}'

docker image history --no-trunc secure-lab:review
```

Không coi `User=10001:10001` là đủ cho mọi workloads: runtime có thể override. Với một test container `--rm` đã thoát, muốn kiểm tra PID1/capabilities thực tế cần test instrument phù hợp trong lúc container chạy, hoặc dùng process/output trong lab theo cách được phép.

## 19. Negative tests: chứng minh điều không được phép

### 19.1. Positive test và negative test khác nhau

- **Positive test:** app khởi động thành công khi cấp đúng privileges/resources.
- **Negative test:** khi process yêu cầu quyền ngoài policy, thao tác bị từ chối theo kỳ vọng.

Cả hai đều có giá trị. Nếu chỉ kiểm tra “app chạy được”, một image chạy root hoặc privileged có thể vượt hết smoke tests.

### 19.2. Ví dụ kiểm tra effective UID

Với image lab BusyBox nói trên:

```bash
docker run --rm --network none secure-lab:review \
  sh -c 'test "$(id -u)" -ne 0 && echo non-root-pass'
```

Nếu command của image có `ENTRYPOINT` riêng, cách truyền args sau tên image có thể không thay command như mong đợi; phải kiểm tra Docker image config hoặc dùng `--entrypoint` theo phương pháp lab được duyệt. Với image distroless, lệnh `sh`/`id` có thể không tồn tại; không ép cài shell vào production image chỉ để test UID.

### 19.3. Ví dụ kiểm tra rootfs read-only

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --entrypoint sh \
  secure-lab:review \
  -c 'if echo TEST >/etc/secure-lab-check 2>/dev/null; then echo unexpected-writable; exit 1; else echo readonly-pass; fi'
```

Đây là test cố gắng ghi một file **bên trong container tạm**, không mount host filesystem; nó dự kiến thất bại vì `--read-only` và non-root. Lệnh này **không chứng minh** mọi đường ghi bị chặn: một volume/tmpfs được cấp cho container vẫn có thể writable, và user/rootfs permissions phụ thuộc runtime.

Không chạy negative tests phá dữ liệu trên host hoặc Pod production. Cần tránh lưu tên file `/etc/secure-lab-check` thật trong image; với `--read-only` và `--rm`, mục tiêu là thử chính sách tạm thời.

### 19.4. Ví dụ kiểm tra không cần network

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  secure-lab:review
```

Nếu app chỉ in thông điệp, test pass với `--network none`. Tuy nhiên, một web service có dependency tới database/registry API thật **không nhất thiết** chạy được với network none; cần test egress theo allowlist thực tế. Đừng ép mọi service phải disable network nếu chức năng bắt buộc dùng network.

### 19.5. Kiểm tra Docker socket và host mounts

Trong test runtime:

- Không mount `/var/run/docker.sock`.
- Không mount toàn bộ `/`, `/etc` hay home directory.
- Không cấp `--privileged`, host PID hoặc host network trừ use case đã được review.
- Container nào cần device phải được cấp đúng device, không toàn bộ `/dev`.
- Test failure do thiếu đặc quyền cần được phân tích bằng permission/capability/LSM audit, không sửa toàn host `chmod 777`.

**Quan điểm bảo mật:** negative test tốt là test **cố ý không cấp quyền** và xác nhận tác vụ nhạy cảm không thực hiện được, đồng thời chức năng nghiệp vụ vẫn chạy.

## 20. Test ứng dụng, healthcheck, signals và trạng thái readiness

### 20.1. Vì sao image security còn là hành vi khi chạy?

Một image có thể được scan sạch CVE nhưng không thoát đúng khi nhận SIGTERM, khiến rollout Kubernetes bị kéo dài hoặc dữ liệu/connection không được đóng. Một service có thể dùng non-root nhưng ghi vào `/root` hoặc path không được phép, gây crash khi áp least-privilege policy.

Các tiêu chí runtime:

| Tiêu chí | Cách kiểm chứng |
|---|---|
| Startup | Process chạy đúng entrypoint/args và exit code |
| Non-root | Effective UID/GID của process |
| Read-only rootfs | App chạy với tmpfs/volumes hẹp cần thiết |
| Signals | Xử lý SIGTERM, graceful shutdown |
| Health/liveness | Probe phản ánh trạng thái thật, không chỉ process tồn tại |
| Readiness | Không nhận traffic trước khi dependencies/app sẵn sàng |
| Networking | Bind interface/cổng đúng, TLS/proxy policies hoạt động |
| Observability | Logs/metrics không lộ secret, chứa request/error correlation |
| Multi-platform | Native tests theo OS/architecture được deploy |
| Resource limits | Memory/CPU/PIDs trong budget, behavior khi OOM phù hợp |

### 20.2. `HEALTHCHECK` và Kubernetes probes

Dockerfile có `HEALTHCHECK` có thể giúp Docker Engine đánh giá trạng thái container, nhưng Kubernetes sử dụng **liveness/readiness/startup probes** trong PodSpec và không tự kế thừa mọi `HEALTHCHECK` semantics từ image.

Ví dụ Dockerfile:

```dockerfile
# Chỉ minh họa nếu image có công cụ curl phù hợp:
HEALTHCHECK --interval=30s --timeout=3s \
  CMD curl -fsS http://127.0.0.1:8080/healthz || exit 1
```

**Không** nên cài curl vào final distroless image chỉ để có healthcheck nếu Pod/Kubernetes probe làm được mà không cần tool đó. Không gắn `/healthz` với endpoint public nếu không có bảo vệ phù hợp.

### 20.3. Phân biệt Dockerfile `USER` và K8s Pod securityContext

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
```

Đây là đoạn **container securityContext**, không phải Pod spec hoàn chỉnh. Một bộ policy khác có thể dùng `seccompProfile: RuntimeDefault` ở Pod/container scope. Dockerfile kiểm tra không thể thay nghiệm thu admission/PodSecurity Standards và quyền host thực tế.

**Luôn test final rendered manifests** sau Helm/Kustomize/overrides, vì giá trị trong values/repo có thể khác PodTemplate cuối cùng.

## 21. Static checks và policy-as-code trong CI

### 21.1. Chính sách nên có các loại gate khác nhau

| Gate | Tài sản/đối tượng | Điều kiện FAIL thường gặp |
|---|---|---|
| Dockerfile lint | Dockerfile + syntax | Rule severity vượt mức policy |
| Build checks | Dockerfile frontend | Undefined ARG/variable, secret-used-in-ARG/ENV warning theo rule |
| Secret scan | Source/build context/history | Credential thật có nguy cơ lộ |
| Base image policy | `FROM` registry/digest | Unapproved registry, mutable unreviewed base |
| Build verification | CI builder, source, metadata | Build failure hoặc không có digest/provenance |
| Image config policy | Final image config | Default root nếu policy cấm, env secret, entrypoint sai |
| SBOM/scan | Final artifact/platform | Missing coverage, prohibited CVE/license |
| Runtime tests | Ephemeral test container | Không chạy được dưới security profile đã duyệt |
| Signature/provenance | Release digest | Unsigned/wrong signer/untrusted workflow |
| Deployment admission | Kubernetes manifest | Image tag mutable, privileged, hostPath, seccomp thiếu |
| Post-deploy monitoring | Actual running Pods/nodes | Runtime identity drift hoặc policy violation |

Không cần mọi dự án cùng một baseline; một web API thông thường không có cùng device/network privilege needs như agent quan sát host. Nhưng **ngoại lệ phải có owner và hạn review**, không tắt mọi rule chung.

### 21.2. Gate fail-closed cho evidence bắt buộc

Một release gate có thể dùng logic minh họa:

```text
require lint_result.status == PASS
require build_check.status == PASS
require no_confirmed_secret_leak
require base_image_registry in approved_sources
require final_image_digest is present
require image_config.user is approved_non_root_identity
require test_artifact_digest == final_image_digest
require test_security_profile == approved_runtime_profile
require all_deploy_platforms_have_sbom_and_cve_reports
require signature_and_provenance_verified(final_image_digest)
require registry_retention_covers_rollback
require rendered_deployment_uses(final_image_digest)
```

Đây là **pseudocode**, không phải cấu hình của một công cụ policy cụ thể. Chú ý việc ràng buộc **image digest** xuyên các bước để tránh CI scan tag A rồi deploy tag A đã bị gắn sang digest B.

### 21.3. Fail vs warn vs manual review

- **FAIL:** yêu cầu áp dụng, bằng chứng xác nhận vi phạm hoặc security critical gate mất evidence.
- **WARN:** vấn đề thấp hơn ngưỡng chặn, có owner và thời hạn review.
- **MANUAL_REVIEW:** chưa thể chứng minh do tool limitation, cần đánh giá người có chuyên môn.
- **UNKNOWN:** thiếu dữ liệu/permission/scanner DB, không được tự coi PASS.
- **NOT_APPLICABLE:** không áp dụng do môi trường/kiến trúc cụ thể, có rationale.
- **ACCEPTED_EXCEPTION:** đã chấp thuận rủi ro có thời hạn, **không biến FAIL kỹ thuật thành PASS**.

Một pipeline đầy warning nhưng exit 0 không đủ tạo release assurance; cần đọc policy evaluation report và coverage.

## 22. Ký image, provenance và kiểm tra artifact đúng digest

### 22.1. Vì sao quét theo tag là chưa đủ?

Nếu CI build và scan `registry/repo:staging` khi nó trỏ tới digest D1, pipeline khác có thể thay tag sang D2 trước bước deploy. Lúc này scan report D1 không bảo đảm D2 đã được kiểm tra.

Thiết kế mạnh hơn:

1. Build/push và lấy **top-level image digest** từ output đáng tin.
2. Kiểm tra image config/SBOM/CVE **đúng digest**.
3. Test image digest đó trên platforms được deploy.
4. Ký/attest đúng digest và trusted signer identity.
5. Promote sang registry đích, verify identity và transformations.
6. Render deployment dưới dạng `repository@sha256:<RELEASE_DIGEST>`.
7. Kiểm tra runtime resolved image identity.

### 22.2. Attestation/provenance

Provenance có thể ghi **source commit, build workflow, builder identity, source/build inputs và output digest**. Signature xác nhận một identity/key hợp lệ đã ký artifact/attestation, nếu **verify theo trust policy**.

Không được suy rằng:

- Một image có digest thì chắc đã được sign.
- Một chữ ký cryptographically valid chắc signer được phép phát hành production.
- Một SBOM có mặt thì scanner đã kiểm tra mọi CVE.
- Một image có provenance thì app không có lỗ hổng logic.
- Một image index được ký thì mọi child platform đã test/scan.

### 22.3. Image index/manifest và multi-platform

Nếu release index gồm `linux/amd64` và `linux/arm64`:

- Pin top-level index digest để khóa tập descriptors.
- Kiểm tra child manifest digests và đúng platforms.
- Tạo SBOM/scan evidence đủ cho **mỗi child được dùng**.
- Có native tests/compatibility trên từng platform.
- Verify provenance/signatures có subject phù hợp.
- Đảm bảo registry retention giữ index, children, layers và attestations.

**Không chấp thuận toàn bộ release đa kiến trúc chỉ dựa vào scan child AMD64.**

### 22.4. Cách tư duy trust policy

```mermaid
flowchart TD
    IMG["Release artifact @sha256:digest"] --> S["Signature verification"]
    IMG --> P["Provenance/attestation verification"]
    IMG --> C["SBOM + CVE scan đúng platform"]
    S --> G["Policy: signer identity, issuer, allowed registry"]
    P --> G
    C --> G
    G --> R{"Release được duyệt?"}
    R -->|"Đúng"| DEP["Deploy digest-pinned"]
    R -->|"Không / thiếu evidence"| BLOCK["Block hoặc manual risk exception"]
```

Một signing service hoặc CI job có quyền phát hành là tài sản nhạy cảm; phải bảo vệ credentials, phân tách quyền, audit và rotation.

## 23. Một mẫu pipeline CI có các điểm chặn rõ ràng

### 23.1. Thứ tự hợp lý

```text
PR / Source commit
  → Check Dockerfile + .dockerignore + lockfiles
  → Hadolint + BuildKit --check + secret scan
  → Build in isolated runner (approved base + scoped credentials)
  → Capture final image digest and build provenance
  → Inspect final image config/layers
  → SBOM + CVE/license assessment for every deployment platform
  → Ephemeral runtime smoke/negative tests
  → Verify approved builder/source/signature identity
  → Promote release digest and required attestations
  → Render Kubernetes manifest + admission/policy check
  → Deploy/canary + runtime identity/health verification
  → Retain artifacts and monitor drift/new advisories
```

Không nhất thiết mọi tổ chức phải chạy tools đúng một thứ tự cứng, nhưng các checks dùng **cùng artifact identity** và phải có xử lý rõ khi kết quả thiếu.

### 23.2. Shell script CI rút gọn — chỉ là mẫu

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chỉ thực thi trên CI runner LAB có Docker Engine/Buildx được phép.
hadolint Dockerfile
docker buildx build --check .

# Build image lab: dùng tên tạm trong không gian được cấp quyền.
docker build -t secure-lab:ci .

# Image metadata inspection.
docker image inspect secure-lab:ci \
  --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}}'

# Chỉ chạy image đã được phê duyệt trong ephemeral runner.
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true \
  secure-lab:ci

# Các bước scanner/SBOM/signature/provenance được thêm theo policy/version.
```

**Không copy và chạy nguyên văn trên production:** ví dụ giả định Dockerfile/build image đã tương thích với smoke test, image được phép chạy không cần network và có UID/file permissions phù hợp. Một web service cần database có thể yêu cầu integration tests khác. Khi phát hành thực, phải build/push một image và **giữ digest** làm khóa bằng chứng, tránh chỉ dùng local tag `secure-lab:ci`.

### 23.3. Vì sao script chưa đủ là release pipeline hoàn chỉnh?

- Chưa có artifact signing/provenance verification.
- Chưa kiểm soát identity của builder hoặc incoming source branch.
- Chưa tạo SBOM/CVE reports.
- Chưa ghi image digest từ registry.
- Chưa thử mọi platform/driver thực tế.
- Chưa verify final Kubernetes/Compose manifests.
- Chưa có policy cho `UNKNOWN`, waivers hay retention.
- Chưa có rollback, monitoring và incident response.

Đây là **khung học thuật** minh họa cách nối các checks, không phải tiêu chuẩn production sẵn dùng.

## 24. Bài thực hành 1 — Hadolint phát hiện anti-pattern gì?

### 24.1. Chuẩn bị

Môi trường lab có Hadolint đã được tổ chức cho phép. **Không** tải và chạy một binary từ nguồn chưa xác minh. Bạn không cần Docker daemon để lint một Dockerfile có sẵn.

Ví dụ Dockerfile rủi ro để **review trên giấy hoặc tạo file trong workspace lab riêng**:

```dockerfile
# Dockerfile.review — ANTI-PATTERN
FROM ubuntu:latest
RUN apt-get update
RUN apt-get install -y curl
RUN cd /tmp && echo "installing..."
COPY . /app
WORKDIR /app
CMD echo "ready"
```

### 24.2. Lệnh nếu đã có file lab

```bash
hadolint --version
hadolint Dockerfile.review
```

Không dùng Dockerfile ở production repo để chạy các bước build nguy hiểm; lệnh Hadolint chỉ **phân tích file**, không thực thi `RUN`.

### 24.3. Nhiệm vụ và kết quả cần quan sát

| Dòng | Rủi ro cần nhận diện | Vì sao quan trọng |
|---|---|---|
| `FROM ubuntu:latest` | Base tag không cụ thể và chưa pin digest | Release build drift |
| `apt-get update` tách layer | Cache và package state có thể sai lệch | Reproducibility |
| `apt-get install -y curl` | Thiếu minimize/cleanup/version policy | Image chứa tools không cần, CVE surface |
| `RUN cd /tmp` | Trạng thái path không bền theo cách `WORKDIR` | Dễ maintenance error |
| `COPY . /app` | Có thể copy toàn bộ context/secrets | Cần `.dockerignore` và selective copy |
| `CMD echo ...` | Shell form có khác exec form | Signal/argument semantics |
| Không có `USER` | Có thể mặc định chạy root | Cần final image metadata review |

Công cụ có thể không cảnh báo **tất cả** các dòng này, và rule IDs/severity tùy phiên bản. Nhiệm vụ của người học là phân biệt **điều linter thực sự phát hiện** với **điều reviewer phát hiện bằng threat model**.

### 24.4. Mẫu báo cáo

```text
Hadolint version:
Dockerfile path:
Warnings/errors by rule ID:
Manual findings not reported by linter:
False positives/legitimate exceptions:
Owner:
Suggested fix:
Risk after fix:
```

**Tiêu chí đạt:** nêu ít nhất năm anti-pattern, giải thích cơ chế và không kết luận “Dockerfile an toàn vì không còn warning”.

## 25. Bài thực hành 2 — Docker Build checks và giới hạn kiểm tra

### 25.1. File Dockerfile để review

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 as runtime
ARG API_SECRET
ENV API_SECRET=$API_SECRET
WORKDIR /work
CMD ["sh", "-c", "echo build-checks-lab"]
```

Đây là ví dụ phục vụ phân tích rule; **không truyền giá trị secret thật** qua `ARG` khi chạy lab.

### 25.2. Lệnh

Với phiên bản Buildx hỗ trợ và đã ở thư mục context lab:

```bash
docker buildx version
docker buildx build --check -f Dockerfile.checks .
```

`Dockerfile.checks` là tên file lab do người học tạo trong workspace riêng. `--check` chỉ phân tích build definition theo phiên bản/frontend hỗ trợ, không chứng minh final image đã chạy non-root hay không có CVE.

### 25.3. Phân tích

Cần tìm các vấn đề như:

- `FromAsCasing` vì `FROM ... as` có casing khác `AS`.
- `SecretsUsedInArgOrEnv` do tên ARG/ENV giống secret.
- Cảnh báo khác do frontend/build checks phiên bản đang dùng.

Nếu tool không báo hai rule đó, **ghi lại version, frontend và config**, không tự bịa output.

Sửa mẫu:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS runtime
WORKDIR /work
USER 10001:10001
CMD ["sh", "-c", "echo build-checks-lab"]
```

Sửa mẫu đã loại secret ARG/ENV và chỉnh casing, nhưng vẫn cần kiểm tra base image provenance/digest, runtime conditions và policy.

### 25.4. Câu hỏi

1. Docker Build checks có đọc được mọi secrets đang nằm trong CI vault không? **Không**.
2. `SecretsUsedInArgOrEnv` có chứng minh credential thật đã lộ chưa? **Không tự động**; phải điều tra.
3. Dockerfile lint PASS có đồng nghĩa image không chạy root? **Không**; đọc final image config và deployment.
4. Build checks có thay Syft/Trivy không? **Không**; chúng kiểm tra đối tượng khác nhau.

## 26. Bài thực hành 3 — Rà soát Dockerfile có nguy cơ rò rỉ secret

### 26.1. Tình huống

Một Dockerfile dùng để build ứng dụng Node:

```dockerfile
# REVIEW ONLY: cố ý mô tả anti-pattern.
FROM node:22-alpine
WORKDIR /app
ARG NPM_TOKEN
RUN npm config set //registry.npmjs.org/:_authToken=$NPM_TOKEN
COPY . .
RUN npm ci
CMD ["node", "server.js"]
```

Source tree có `.env`, `.npmrc` và một thư mục backup. CI truyền `--build-arg NPM_TOKEN=...`.

### 26.2. Xác định năm đường rủi ro

1. `ARG` có thể chứa secret và xuất hiện qua metadata/logs/provenance tùy builder.
2. `npm config set` có thể ghi credential vào file trong build stage/layer.
3. `COPY . .` có thể copy `.env`/`.npmrc`/backup vào image nếu context không được ignore.
4. Base `node:22-alpine` chỉ là tag, có thể trỏ image khác theo thời gian.
5. Không ghi `USER`, nên runtime identity phụ thuộc base/image defaults.
6. Final image có thể giữ npm tooling/build caches/dependencies không cần.
7. Không có SBOM/scan/test evidence nào trong Dockerfile.

### 26.3. Bản sửa định hướng

```dockerfile
# syntax=docker/dockerfile:1

# Minh họa; production cần pin base digest và duyệt dependencies.
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
RUN npm run build

# Final stage phải phù hợp framework và output thực tế.
FROM node:22-alpine
WORKDIR /app
COPY --from=build --chown=10001:10001 /src/dist ./dist
COPY --from=build --chown=10001:10001 /src/package.json ./
USER 10001:10001
CMD ["node", "dist/server.js"]
```

Đây là **bản phác thảo, chưa phải Dockerfile runnable cho mọi ứng dụng Node**. Nếu `dist/server.js` vẫn import dependencies trong `node_modules`, cần thiết kế final stage cài production dependencies hoặc bundle đúng cách; không được tuyên bố build hoàn chỉnh chỉ từ ví dụ. Thư mục `dist` có thể không tồn tại và toolchain cần devDependencies trong builder. Build secrets vẫn có thể bị script copy ra output/log, nên phải verify.

### 26.4. Checklist bài tập

- [ ] Đã thay `ARG NPM_TOKEN` bằng secret mount thích hợp.
- [ ] `.dockerignore` loại bỏ secrets khỏi context.
- [ ] Không có secrets trong final image/history/logs.
- [ ] Final image dùng non-root user và file ownership phù hợp.
- [ ] Builder/final stages có dependency boundaries rõ.
- [ ] Có plan cập nhật digest base image và quét final image.
- [ ] CI có quyền đọc đúng secret scope, không cấp cho PR untrusted.
- [ ] Có plan rotate nếu token cũ đã từng lộ.

**Tiêu chí đạt:** mô tả được **cơ chế lộ secret** và kiểm chứng sau sửa; không chỉ thay một dòng Dockerfile.

## 27. Bài thực hành 4 — Build image lab và inspect final config

### 27.1. Điều kiện an toàn

Làm trên Docker Engine lab được phép **build và chạy image**. Không dùng host production, không gắn Docker socket vào container và không xin thêm root/sudo chỉ để chạy lab. Nếu Docker Engine hiện trỏ context remote/production, **không build**; chỉ thực hành đọc bảng và cú pháp.

Dockerfile.lab:

```dockerfile
FROM busybox:1.36
WORKDIR /tmp
USER 10001:10001
CMD ["sh", "-c", "id; echo security-smoke-ok"]
```

Tag chưa pin digest vì mục tiêu lab là inspect; ghi rõ trong finding, không coi là chuẩn production.

### 27.2. Build khi được phép

```bash
docker context show
docker build -f Dockerfile.lab -t secure-lab:review .
```

Trước khi dùng tag lab, kiểm tra nó có đang được job khác dùng không. Không dùng `:prod` hoặc tên image của dịch vụ thật.

### 27.3. Inspect metadata

```bash
docker image inspect secure-lab:review \
  --format 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Cmd={{json .Config.Cmd}}'
docker image inspect secure-lab:review --format '{{.Id}}'
docker image inspect secure-lab:review --format '{{json .RepoDigests}}'
docker image history --no-trunc secure-lab:review
```

### 27.4. Kết quả cần ghi

| Trường | Mong đợi với lab | Ý nghĩa |
|---|---|---|
| `Config.User` | `10001:10001` | UID/GID mặc định không đặc quyền |
| `Config.WorkingDir` | `/tmp` | Workdir mặc định |
| `Config.Cmd` | Có `sh` và `echo security-smoke-ok` | Lệnh mặc định |
| Image ID | SHA-256 config-related | Không mặc định là registry manifest digest |
| `RepoDigests` | Có thể rỗng với image local build | Không tự là lỗi |
| History | Các instruction/layer metadata | Có thể chứa thông tin nhạy cảm nếu build sai |

### 27.5. Câu hỏi

- Image local chưa push có nhất thiết có `RepoDigests` không? **Không**.
- Nếu Image ID bắt đầu `sha256:`, có thể ghép bừa vào registry URL `@sha256` không? **Không**.
- Nếu final config non-root, Pod có thể override thành UID khác không? **Có**, tùy policy runtime.
- Nếu source Dockerfile `USER 10001` nhưng final image inspect cho thấy user khác, cần điều tra gì? **Build target, build args, Dockerfile thực đã dùng và image cache/artifact identity**.

## 28. Bài thực hành 5 — Runtime smoke và negative tests

### 28.1. Positive smoke test với quyền hạn chế

Dùng image lab từ mục 27:

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  secure-lab:review
```

Kỳ vọng in `id` với UID 10001 và thông điệp `security-smoke-ok`, exit code 0. Có thể điều chỉnh resource flags nếu rootless cgroup delegation hoặc runtime version không hỗ trợ, nhưng **phải ghi rõ hạn chế trong báo cáo**.

### 28.2. Negative test: process không chạy UID 0

```bash
docker run --rm --network none secure-lab:review \
  sh -c 'test "$(id -u)" -ne 0 && echo non-root-pass'
```

Kỳ vọng exit code 0 và in `non-root-pass`.

### 28.3. Negative test: root filesystem không ghi được

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --entrypoint sh \
  secure-lab:review \
  -c 'if echo TEST >/etc/secure-lab-check 2>/dev/null; then echo unexpected-writable; exit 1; else echo readonly-pass; fi'
```

Đây là một write attempt **trong container ephemeral không có host mount**. Mục tiêu là quan sát kernel/runtime từ chối thay đổi rootfs. Kết quả thành công chỉ áp cho test path này, không chứng minh mọi path đã read-only hoặc mọi container deployment đều có `--read-only`.

### 28.4. Nhiệm vụ và tiêu chí đạt

Người học phải ghi:

| Test | Mong đợi | Actual | Status |
|---|---|---|---|
| UID non-root | `id -u` khác 0 | ... | PASS/FAIL |
| Restricted smoke | Process exit 0 | ... | PASS/FAIL |
| Readonly rootfs | Write to `/etc` bị từ chối | ... | PASS/FAIL |
| No network | Không dùng external network | ... | MANUAL_REVIEW |
| No privileged/socket | Không dùng flags/mounts đặc quyền | ... | PASS/FAIL |

**Lưu ý:** một lệnh chạy được với `--network none` không chứng minh app **không thể gửi egress** nếu triển khai production cho network bình thường. Phải test đúng Pod/Compose network policy thực.

### 28.5. Dọn dẹp

Sau khi xác nhận image chỉ do mình tạo và không được job khác dùng:

```bash
docker image rm secure-lab:review
```

Chỉ xóa **local lab tag/image** theo phép quản lý đã được duyệt. Không chạy `docker system prune` hoặc `docker image prune -a` có thể ảnh hưởng artifacts của người khác.

## 29. Bài thực hành 6 — SBOM, vulnerability scan và report đúng digest

### 29.1. Điều kiện

Môi trường scanner lab đã có tool được duyệt, có quyền đọc image và cập nhật DB qua nguồn network được phép. Nếu scanner không cài hoặc network bị hạn chế, báo `UNKNOWN` hoặc `NOT_RUN`; **không giả kết quả PASS**.

### 29.2. Quan sát công cụ

```bash
trivy version
grype version
syft version
```

Không cần cả ba công cụ trên mọi pipeline; bài thực hành cho phép so sánh. Tool output/version thay đổi, nên báo chính xác những gì đã chạy.

### 29.3. Quét image lab

```bash
trivy image secure-lab:review
grype secure-lab:review
syft secure-lab:review -o cyclonedx-json > sbom-lab.json
```

Các tool có thể tải vulnerability DB và tạo local files; chỉ chạy trên workspace lab. Không đưa SBOM private/internal ra public web. Đối với image multi-platform đã push, cần quét **đúng child platform/digest** và ghi liên kết index trong report.

### 29.4. Kết quả và điều không được suy ra

| Kết quả | Giải thích |
|---|---|
| Trivy không có findings | Không thấy findings trong phạm vi DB/scanner hiện tại |
| Grype có finding thêm | Có thể khác data sources, matching rules, advisory normalization |
| Scanner báo không nhận diện package DB | Coverage gap; không được biến thành PASS |
| Syft tạo SBOM | Có inventory với mức độ coverage mà tool hỗ trợ |
| SBOM có package A nhưng scanner không thấy CVE | Có thể package chưa có advisory matching; không chứng minh tuyệt đối an toàn |
| SBOM một platform | Chưa đủ coverage cho mọi child index |

### 29.5. Báo cáo có truy vết

```text
Image repository:
Top-level digest (nếu registry):
Platform/child digest:
Local image ID:
Scanner name/version:
Vulnerability database version/time:
Scanner settings:
SBOM format/version:
Findings by package and severity:
Unknown coverage:
Exceptions/owner/expiry:
Approval/next action:
```

**Tiêu chí đạt:** phân biệt rõ `No findings` với `No risk`, và biết artifact thực nào đã được scan.

## 30. Bài thực hành 7 — Dockerfile và multi-platform image không thể chỉ scan một child

### 30.1. Kịch bản

Team xây image `team/api:v2.1.0` với Docker Buildx cho cả `linux/amd64` và `linux/arm64`. CI chỉ chạy trên AMD64, dùng một scanner không ghi rõ platform.

### 30.2. Inspect registry khi được phép

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Đây là lệnh **đọc image public** làm ví dụ về image index; không phải image của team. Đọc top-level `Digest`, `MediaType` và child manifests cho các platforms, nếu có.

### 30.3. Bài toán coverage

| Evidence | AMD64 child | ARM64 child |
|---|---|---|
| Build output manifest | Có | Có |
| Native startup test | Có | Chưa có |
| Image config policy | Có | Chưa có |
| SBOM | Có | Chưa có |
| CVE scan | Có | Chưa có |
| Signature/provenance | Có top-level index | Child mapping chưa kiểm chứng |

**Câu hỏi:** image index được pin digest và ký có làm ARM64 child tự động vượt kiểm thử? **Không.** Chữ ký index bảo vệ identity của object, không phải chứng cứ rằng mọi binaries đã chạy thử và quét CVE.

### 30.4. Thiết kế khắc phục

1. Enumerate các runnable child platform descriptors từ index.
2. Build/test native trên mỗi platform thuộc deployment scope.
3. Rà `Config.User`/entrypoint và runtime least privilege ở mỗi child.
4. Có SBOM/scanner evidence gắn **child manifest digest**.
5. Kiểm tra attestations/provenance/signature identities.
6. Nếu chưa đủ ARM64 evidence, không triển khai lên ARM64 nodes.
7. Ghi index digest, child digests và release approvals.
8. Kiểm tra Kubernetes node labels và runtime resolved image identity.

**Tiêu chí đạt:** không dùng một report của AMD64 để xác nhận toàn bộ release index.

## 31. Bài thực hành 8 — Review CI release gate và phát hiện tag race

### 31.1. Tình huống giả định

- Pipeline A build image D1 và scan PASS theo tag `:staging`.
- Pipeline B gắn lại `:staging` sang D2.
- Deployment C chỉ ghi `image: team/api:staging`.
- CI report không có digest, không có SBOM, scanner DB timestamp.

### 31.2. Mô hình đường đi

```mermaid
sequenceDiagram
    participant A as Build/Test Pipeline A
    participant B as Pipeline B
    participant R as Registry
    participant D as Deployment
    A->>R: Push D1, tag :staging
    A->>A: Scan :staging được resolve là D1
    B->>R: Gắn lại :staging tới D2
    D->>R: Pull :staging
    R-->>D: Trả D2
    Note over D: Artifact được chạy không phải D1 đã scan
```

### 31.3. Nhiệm vụ

Viết release gate mới:

```text
Build/push job -> capture digest D1
Test job -> verify target digest D1
Scanner/SBOM -> verify subject digest D1, platform coverage
Signer -> verify trusted identity signs/attests D1
Promotion -> verify destination digest D1 or approved mapping D2
GitOps -> render image@sha256:approved-digest
Admission -> reject unexpected tag-only image
Runtime -> verify resolved image identity
Rollback -> keep previous approved digests/blobs
```

**Cảnh báo:** nếu registry promotion thực hiện manifest transforms, digest đích có thể đổi; phải xác minh và ghi mapping, không giả D1 luôn tồn tại ở registry đích.

### 31.4. Tiêu chí đạt

Người học chứng minh được mọi gates áp vào **cùng artifact**, chỉ ra thiếu evidence không được coi PASS và biết quy trình revocation/rollback khi một tag bị sửa trái phép.

## 32. Ma trận kiểm soát: yêu cầu, bằng chứng và giới hạn

| Control | Static check | Image artifact test | Runtime/deployment test |
|---|---|---|---|
| Approved base image | `FROM` registry/tag/digest policy | Resolve digest và verify provenance | Image pull source admission |
| No secret in artifact | Source/context scan, cấm `ARG/ENV` secret | History/config/layer secret scan | Logs/env/volumes/secret exposure review |
| Package security | Lockfiles, package install review | SBOM/CVE/license scan | App dependency behavior, kernel/runtime advisory |
| Minimize image | Multi-stage, selective copy | Inspect packages/files/layers | Không cần debugging tools trong production |
| Non-root | `USER` presence/reasoning | `Config.User` | Effective UID/GID và Pod securityContext |
| Read-only rootfs | Dockerfile path/write review | File ownership/permissions | `--read-only` hoặc Pod readOnlyRootFilesystem |
| Capabilities/NNP | Dockerfile không thể tự bảo đảm đầy đủ | Config inspection hạn chế | Docker/Pod securityContext và negative tests |
| Shell/signal | Exec form và init strategy review | EntryPoint/Cmd | SIGTERM/health/graceful exit test |
| Network | `EXPOSE`, download/egress review | ExposedPorts/config | Port bind/firewall/NetworkPolicy/TLS |
| Multi-platform | `TARGETARCH`/base stage review | OCI index/child mapping | Native tests theo architecture |
| Provenance | CI definition và builder identity | Signatures/attestations | Admission verify trusted signer |
| Rollback | Release metadata/retention spec | Digests/registry blobs có sẵn | Rollback test theo workload/DB compatibility |

**Cách dùng:** không gộp mọi ô thành “PASS” nếu chỉ một linter báo xanh. Mỗi control có nhiều lớp evidence tùy rủi ro.

## 33. Ưu tiên xử lý findings và quản lý ngoại lệ

### 33.1. Xếp rủi ro theo bối cảnh

Giả sử review cho thấy:

| Finding | Mức ưu tiên định hướng | Lý do |
|---|---|---|
| Credential thật nằm trong image layer đã push | Rất cao | Có thể lộ bí mật, cần rotate và điều tra phạm vi |
| CI không tin cậy có rootful Docker socket | Rất cao | Có khả năng ảnh hưởng toàn bộ build host/tenants |
| Final image mặc định root và deployment privileged | Cao | Blast radius khi app RCE |
| Base image có CVE nghiêm trọng có fix/reachable | Cao | Tùy advisory, exploitability và exposure |
| Chỉ scan AMD64 nhưng deploy ARM64 | Cao/Manual review | Thiếu bằng chứng đối với platform thực |
| Không có `HEALTHCHECK` trong Dockerfile nhưng K8s probes đầy đủ | Có thể N/A | Phụ thuộc orchestration |
| Style warning `FromAsCasing` | Thường thấp | Chủ yếu readability/consistency |
| `EXPOSE 8080` nhưng không publish port | Không mặc nhiên là finding | `EXPOSE` là metadata |

Đây là ưu tiên **minh họa**, không phải điểm CVSS hay quyết định chuẩn cho mọi hệ thống.

### 33.2. Ngoại lệ phải có hồ sơ

```text
Exception ID:
Rule/control ID:
Dockerfile/image digest:
Reason and applicability:
Threat scenario:
Compensating controls:
Owner/approver:
Expiry:
Review trigger:
Verification plan:
Residual risk:
```

Không được coi `ACCEPTED_EXCEPTION` là PASS kỹ thuật. Dùng exception chỉ khi có owner, thời hạn và kế hoạch xử lý hoặc biện pháp bù đáng tin.

### 33.3. Tín hiệu false positive/false negative

- Một password-like placeholder có thể là test data chứ không phải credential thật.
- CVE package có thể được distro backport fix dù version string trông cũ.
- Scanner có thể không nhận diện binary tĩnh hoặc vendored dependency.
- Linter có thể không biết runtime Pod đã đặt `runAsNonRoot`.
- File `.dockerignore` có thể loại trừ secrets nhưng một remote context khác vẫn đưa vào.
- `docker history` có thể thiếu thông tin từ external build stages/cache.
- Một test chạy được với `--read-only` không chứng minh app production không ghi volumes ngoài phạm vi.
- BuildKit check PASS không chứng minh Dockerfile đã pin signed base image.

Điểm chung: **nêu giới hạn phép đo, không thổi phồng kết luận**.

## 34. Khi phát hiện image hoặc builder bị xâm nhập

### 34.1. Triệu chứng có thể gặp

- Image/layer chứa secret hoặc binary không được review.
- Registry tag bị gắn sang digest khác sau khi scan.
- Signature/provenance sai signer identity.
- CI job có `docker.sock` hoặc privileged runner ngoài thiết kế.
- Container runtime có đột biến process/network behavior.
- Một child ARM64 có package/binary khác không được phê duyệt.
- Quét CVE mới cho release digest hiện đang chạy.

### 34.2. Quy trình phản ứng tham khảo

```mermaid
flowchart TD
    ALERT["Alert: secret / CVE / tampering / runtime anomaly"] --> ID["Xác định image digest, platform, build job, affected workloads"]
    ID --> EVIDENCE["Giữ CI logs, artifact history, scanner reports, registry audit, runtime events"]
    EVIDENCE --> SCOPE{"Có thể bị lộ credential hoặc compromise?"}
    SCOPE -->|"Có / nghi ngờ mạnh"| CONTAIN["Thu hồi keys/tokens, cô lập builder/workload theo IR"]
    SCOPE -->|"Chưa rõ"| TRIAGE["Review finding, vendor advisory và tool coverage"]
    CONTAIN --> FIX["Rebuild từ source/trusted builder, sign và attest digest mới"]
    TRIAGE --> FIX
    FIX --> VERIFY["Test/scan/SBOM/deploy verified digest"]
    VERIFY --> LEARN["Cập nhật Dockerfile/CI policy, monitoring và retention"]
```

**Không** mặc định xóa images/containers ngay khi nghi sự cố nếu điều đó phá hủy volatile evidence quan trọng; cân nhắc containment tốc độ cao và runbook tổ chức. Với secret exposure, chỉ sửa Dockerfile không thu hồi credential đã bị lộ trước đó.

### 34.3. Danh sách evidence trong incident report

- Source commit, Dockerfile digest và `.dockerignore` version.
- Build job/CI runner/buildkit version, trusted builder identity.
- Base image digest và registry source.
- Final top-level image index/manifest digest và child platform digests.
- Image config, history/layers findings (redacted).
- SBOM, CVE scanner name/version/DB timestamp, exception IDs.
- Signature/provenance subjects và signer identity.
- Registry push/tag/delete audit, artifact retention.
- Kubernetes PodTemplate và runtime resolved image IDs.
- Pod/node securityContext, host/kernel/runtime versions.
- Thời gian UTC, owner, approvals, remediation và retest evidence.

Không đưa passwords/private keys/tokens thô vào report hoặc chat/ticket.

## 35. Những hiểu nhầm phổ biến

| Ngộ nhận | Diễn giải đúng |
|---|---|
| “Dockerfile lint xanh nghĩa image an toàn.” | Lint chỉ có coverage rule tĩnh; cần artifact/runtime checks. |
| “Hadolint có thể thay scanner CVE.” | Không, khác đối tượng/phương pháp. |
| “BuildKit `--check` chứng minh `RUN` không độc hại.” | Không thực thi full build hoặc kiểm mọi remote input. |
| “Không có token trong final filesystem nghĩa chưa từng lộ.” | Có thể tồn tại ở layer/history/cache/logs. |
| “`.dockerignore` là secret manager.” | Nó hạn chế context; secrets phải có lifecycle/mount đúng. |
| “`ARG` hoặc `ENV` là cách tốt để truyền password cho build.” | Giá trị có thể bị ghi vào metadata/history/logs. |
| “Image size càng nhỏ càng chắc ít CVE.” | Cần inventory/scan thật, vulnerability có thể nằm trong binary nhỏ. |
| “Không có shell tức image không bị RCE.” | Logic vulnerability vẫn tồn tại và còn nhiều attack paths. |
| “`USER 10001` làm daemon Docker rootless.” | Chỉ đặt runtime process UID; daemon là lớp khác. |
| “`EXPOSE` mở public port.” | Nó là metadata, publish/ingress nằm ở runtime/host. |
| “`--read-only` là đủ ngăn ghi mọi dữ liệu.” | Volumes/tmpfs có thể writable và cần policy riêng. |
| “`--cap-drop ALL` loại bỏ mọi rủi ro host.” | Kernel chung, sockets, credentials và mounts vẫn cần bảo vệ. |
| “Scan không tìm thấy CVE tức không có vulnerability.” | Coverage, DB freshness, false negatives và code bugs còn. |
| “SBOM tự là chứng chỉ an toàn.” | SBOM là inventory; cần triage, policy và verification. |
| “Ký digest nghĩa code không độc hại.” | Ký/verify identity không chứng minh logic an toàn. |
| “Tag `v1.2.0` mặc định bất biến.” | Registry cần enforce immutability; nên pin digest. |
| “Quét index trên AMD64 đủ cho ARM64.” | Child manifests và dependencies có thể khác. |
| “Dockerfile non-root nghĩa Pod không thể chạy root.” | Deployment có thể override, cần admission/inspect thực tế. |
| “Một healthcheck pass có nghĩa đã test graceful shutdown.” | Khác test signal/liveness/readiness. |
| “CVE kernel chắc nằm trong image SBOM.” | Kernel host phải được đánh giá riêng. |
| “Chạy `--privileged` để image test pass là hợp lệ.” | Nó làm giảm giá trị security test và tăng host exposure. |
| “Docker socket mount `:ro` là API read-only.” | Socket vẫn là kênh request; mount ro không tạo API authorization. |
| “Có backup registry là rollback chắc chạy.” | Cần retention đúng digests, platform và compatibility. |
| “Warning thấp thì luôn bỏ qua.” | Severity phải được giải thích theo threat model và policy. |

## 36. Checklist tự đánh giá và câu hỏi cuối bài

### 36.1. Checklist

- [ ] Tôi phân biệt được source lint, build checks, image scan, runtime test và deployment verification.
- [ ] Tôi biết Dockerfile/source không nhất thiết phản ánh final image config.
- [ ] Tôi sử dụng được Hadolint trong CI hoặc mô tả giới hạn khi chưa cài tool.
- [ ] Tôi hiểu BuildKit checks không thay vulnerability scanning.
- [ ] Tôi kiểm tra `FROM`, registry trust, tag/digest và update policy.
- [ ] Tôi biết các anti-pattern của `RUN`, remote scripts và package managers.
- [ ] Tôi review `.dockerignore` để hạn chế secrets và context.
- [ ] Tôi không dùng `ARG/ENV` để truyền secrets vào build.
- [ ] Tôi hiểu BuildKit secret mounts và rủi ro script tự in/copy secrets.
- [ ] Tôi thiết kế multi-stage để giảm toolchain trong final image.
- [ ] Tôi đọc được `Config.User`, `Entrypoint`, `Cmd`, `Env`, `RepoDigests`.
- [ ] Tôi phân biệt image ID với manifest/index digest.
- [ ] Tôi biết `docker history`/layer scan có phạm vi và giới hạn.
- [ ] Tôi thực hiện được smoke test non-root trên image lab đã phê duyệt.
- [ ] Tôi kiểm tra read-only rootfs/NNP/drop capabilities không cần privileged.
- [ ] Tôi biết distroless không có shell nên cần phương án test phù hợp.
- [ ] Tôi biết cách đọc CVE findings, tool/DB version và false positives.
- [ ] Tôi tạo/đánh giá SBOM đúng final image và platform.
- [ ] Tôi biết multi-platform index cần child-specific scan/test.
- [ ] Tôi có thể thiết kế CI release gate cùng digest xuyên các bước.
- [ ] Tôi verify signature/provenance theo trusted signer identity.
- [ ] Tôi không coi `UNKNOWN` hoặc `ACCEPTED_EXCEPTION` thành PASS.
- [ ] Tôi biết ứng phó nếu secret lọt image hoặc registry tag bị sửa.
- [ ] Tôi liên hệ image findings với Kubernetes Pod policy, host kernel và runtime monitoring.

### 36.2. Câu hỏi ôn tập (có đáp án ngắn)

1. **Dockerfile lint kiểm tra gì?** Các mẫu cấu hình và rules tĩnh trong Dockerfile; không xác nhận mọi hành vi của final artifact.
2. **Hadolint và BuildKit checks có khác nhau không?** Có; rules/cơ chế khác, bổ sung chứ không thay image scan.
3. **Vì sao cùng Dockerfile build hai lần có thể cho hai digests?** Base tag, dependency, environment, platform, metadata và toolchain có thể khác.
4. **`FROM image:latest` có phải luôn mới nhất?** Không; tag mutable do publisher quyết định.
5. **Pin digest có ngăn CVE tương lai không?** Không; cần cập nhật digest có kiểm soát.
6. **`RUN curl ... | sh` có rủi ro gì?** Chạy remote script chưa verify, có thể che lỗi pipe và gây supply-chain compromise.
7. **`.dockerignore` bảo vệ gì?** Hạn chế file trong build context, không thay secret management.
8. **Xóa secret bằng `RUN rm` có xóa mọi image layers không?** Không; layer trước có thể vẫn chứa bytes.
9. **Khi nào BuildKit secret mount phù hợp?** Khi build step cần credential tạm nhưng không muốn ghi nó vào layer/config.
10. **Nếu code trong `RUN` tự in secret ra log thì secret mount có chặn được không?** Không.
11. **Multi-stage build giảm gì?** Build tools/dependencies không cần trong final runtime image.
12. **Image nhỏ chắc ít vulnerability?** Không chắc; phải scan actual dependencies/binary.
13. **Image `Config.User` và runtime UID có thể khác nhau không?** Có, vì runtime/PodSpec có thể override.
14. **`EXPOSE 8080` tự public port không?** Không.
15. **`ENTRYPOINT` exec form có lợi gì?** Thường giúp signal/argument handling rõ, còn phụ thuộc app/PID1.
16. **Docker Image ID và repository manifest digest có thể khác không?** Có, vì băm object khác.
17. **`docker history` có đủ phát hiện mọi secret không?** Không; cần context/config/layers/log/cache checks.
18. **Scanner không tìm CVE có nghĩa không có CVE?** Không; còn phạm vi, data freshness và unknowns.
19. **SBOM là gì?** Bản kê thành phần phần mềm và mối quan hệ theo khả năng công cụ.
20. **Một SBOM của child AMD64 bao phủ ARM64 không?** Không tự động.
21. **Có ký artifact thì còn cần scan không?** Có; chữ ký/provenance không thay vulnerability management.
22. **Test với `--network none` có chứng minh production không có egress không?** Không; khác cấu hình runtime.
23. **Test `--read-only` thành công có đủ kiểm mọi volume không?** Không.
24. **Container không root có thể vẫn nguy hiểm qua Docker socket không?** Có; daemon API là ranh giới khác.
25. **CI scan D1 nhưng deploy mutable tag tới D2 là lỗi gì?** Artifact identity/race, phải pin/verify digest.
26. **Nếu scanner DB không tải được, trạng thái nên là gì?** UNKNOWN/blocked theo policy, không PASS.
27. **Nếu policy exception được duyệt, finding có thành PASS không?** Không; ngoại lệ quản lý rủi ro còn lại.
28. **CVE kernel host có được xử lý chỉ bằng sửa Dockerfile không?** Không; cần host/node patch strategy.
29. **Production securityContext có lấy từ Dockerfile không?** Có thể dùng defaults nhưng Kubernetes/Compose cấu hình riêng, phải kiểm tra final deployment.
30. **Nếu secret đã push lên registry, sửa Dockerfile đã đủ không?** Không; rotate, điều tra artifacts, logs, caches và registry retention.

## 37. Tài liệu tham khảo và kết luận

Tài liệu nền tảng để kiểm chứng theo **version của Docker/BuildKit/Buildx, linter/scanner, OS, runtime và Kubernetes**. Các command examples cần được thử trong lab đã duyệt trước khi đưa vào pipeline chính thức:

- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — semantics của `FROM`, `COPY`, `RUN`, `ARG`, `ENV`, `USER`, `CMD` và `ENTRYPOINT`.
- [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/) — multi-stage, dependency pinning và thiết kế image.
- [Docker — Build checks](https://docs.docker.com/build/checks/) — Dockerfile build checks, rules và cách chạy check.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts và SSH mounts.
- [Docker — .dockerignore / Build context](https://docs.docker.com/build/concepts/context/) — thành phần build context và ignore patterns.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder vs runtime image.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — native, QEMU, cross-compilation.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image config, ID và RepoDigests.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/) — kiểm tra lịch sử layers.
- [Docker CLI — docker run](https://docs.docker.com/reference/cli/docker/container/run/) — flags `--read-only`, `--cap-drop`, `--network`, resource limits.
- [Hadolint](https://github.com/hadolint/hadolint) — Dockerfile lint và rules.
- [ShellCheck](https://github.com/koalaman/shellcheck) — tìm lỗi shell scripts.
- [Trivy Documentation](https://trivy.dev/latest/docs/) — image vulnerability/secret/misconfiguration scanning theo phiên bản.
- [Grype](https://github.com/anchore/grype) — image/SBOM vulnerability scanning.
- [Syft](https://github.com/anchore/syft) — tạo SBOM cho image/filesystem.
- [SPDX Specification](https://spdx.dev/specifications/) — định dạng SBOM.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — dependency inventory.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest/config/index/layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry references và artifact distribution.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — hạn chế quyền runtime.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID, capabilities, read-only filesystem, NNP.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — digest pinning, pull policy và platform behavior.
- [Sigstore — Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — verify signed artifact và identity.
- [SLSA Framework](https://slsa.dev/) — build provenance và supply-chain assurance.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — bảo mật container toàn vòng đời.

**Kết luận:** rà soát Dockerfile an toàn không dừng ở việc “lint không báo lỗi”. Phải kiểm soát **source và build context → nguồn base/dependencies → quyền và secrets của builder → cấu hình final image → thành phần/SBOM/CVE → runtime smoke/negative tests → signed provenance/digest → policy deployment → monitoring và incident response**. Hadolint và Docker Build checks giúp phát hiện sai sót sớm; image inspect/history, scanner/SBOM và test runtime mới cho biết artifact thật hoạt động và chứa gì. Chỉ chấp thuận release khi **bằng chứng đúng digest, đúng platform, đúng quyền thực thi**, có xử lý minh bạch với findings/unknowns/ngoại lệ và có kế hoạch cập nhật/rollback. Đây là cách biến Dockerfile review thành kiểm soát DevSecOps có thể kiểm chứng và lặp lại.



