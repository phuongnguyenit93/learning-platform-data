# Loại bỏ gói, công cụ và tài khoản không cần thiết

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Xây dựng tư duy bảo mật container từ thiết kế image, build, phân phối, quét lỗ hổng, SBOM, bảo vệ registry, đến giới hạn đặc quyền Linux, secrets, Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Thiết kế image.  
> **Trọng tâm:** Loại bỏ những package, binary, công cụ quản trị và tài khoản không phục vụ môi trường **runtime**, trong khi vẫn bảo toàn dependency, tính tương thích, quyền tối thiểu và khả năng vận hành.

## 1. Vì sao image chạy được vẫn có thể chứa quá nhiều thành phần?

Một đội phát triển đóng gói API web trong image Linux đầy đủ. Sau build, final image vẫn chứa Git, compiler, linker, package manager, shell, trình soạn thảo, SSH server và những file kiểm thử. Ứng dụng thực tế chỉ cần một binary hoặc interpreter, thư viện runtime, một vài dữ liệu cấu hình và CA certificates.

Nếu API bị khai thác lỗi thực thi mã từ xa (RCE), các thành phần dư có thể:

- Cung cấp thêm công cụ mà kẻ tấn công có thể lợi dụng sau khi chiếm tiến trình.
- Mang các thư viện hoặc chương trình có lỗ hổng đã biết.
- Tạo thêm service/port, credential, account hoặc đường dẫn cần kiểm soát.
- Mở rộng phạm vi inventory, SBOM, cập nhật và vá bảo mật.
- Làm khó việc giải thích tại sao một thành phần có mặt ở production.

**Mục tiêu không phải xóa càng nhiều càng tốt.** Mục tiêu là image runtime **chỉ chứa thành phần có lý do kỹ thuật được xác minh**. Nếu xóa nhầm CA bundle, dynamic linker hoặc file cấu hình, ứng dụng sẽ hỏng và đội vận hành có thể phải dùng biện pháp kém an toàn để khắc phục.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dependency của **build/test** với dependency cần cho **runtime**.
2. Xác định thành phần dư làm tăng attack surface và chi phí quản trị lỗ hổng.
3. So sánh image full, slim, Alpine, distroless và `scratch`.
4. Áp dụng multi-stage build để compiler, Git, test tools và source build không xuất hiện trong final image.
5. Hiểu giới hạn của thao tác xóa package ở các Docker layers khác nhau.
6. Kiểm kê accounts/groups và chọn UID/GID non-root mà không phá NSS, filesystem ownership hoặc ứng dụng.
7. Viết các Dockerfile Go, Node.js và gói OS theo nguyên tắc ít thành phần.
8. Đảm bảo CA, DNS, timezone, native libraries, probes và vùng ghi còn hoạt động.
9. Kiểm chứng bằng image inspection, SBOM, vulnerability scan, test chức năng và runtime security policy.
10. Đề xuất phương án debug/ứng phó sự cố khi image production không có shell.

## 2. Định nghĩa “không cần thiết” theo hợp đồng runtime

Một thành phần chỉ thực sự không cần thiết nếu nó **không phục vụ chức năng runtime đã được xác nhận và không phải dependency bắt buộc**.

| Nhóm | Ví dụ | Cách quyết định |
|---|---|---|
| Chỉ cần lúc build | Go compiler, GCC, headers, Git để tải source, test runner | Chuyển vào build/test stage |
| Runtime bắt buộc | Executable, interpreter, dynamic libraries, CA trust store khi gọi TLS | Giữ và kiểm tra cập nhật |
| Tùy chức năng | Timezone database, locale, font, native addon, một helper binary | Giữ nếu có test chứng minh nhu cầu |
| Không phục vụ ứng dụng | Editor, SSH daemon, script demo, debugger, package installer không cần | Loại khỏi final image |
| Danh tính và nhóm | Runtime UID/GID, account của package, root entry | Review quyền, process và dependency trước khi sửa |
| Dữ liệu tạm/build cache | Object files, package indices, source test, download cache | Không copy sang runtime hoặc dọn đúng layer |

Ví dụ `curl` thường không cần nếu API gọi HTTP qua thư viện ứng dụng. Tuy nhiên, nó có thể là dependency thật của một helper script được phê duyệt. Tương tự, `tzdata` có thể không cần cho service luôn dùng UTC, nhưng cần cho một số nghiệp vụ đặt lịch theo múi giờ.

**Không xóa chỉ vì tên package trông như công cụ phát triển.** Hãy xác định ứng dụng hoặc thư viện nào sử dụng nó, khi nào và qua cơ chế nào.

### 2.1. Runtime contract

Trước khi tối giản, ghi rõ:

- Executable/entrypoint chính.
- Interpreter hoặc VM cần dùng.
- Thư viện động cần liên kết.
- File config, templates, migrations và dữ liệu không nhạy cảm.
- CA certificates, DNS/resolver, timezone, locale và fonts nếu có.
- Cổng, giao thức, TLS outbound và endpoint health.
- Đường ghi cần thiết, file ownership và UID/GID.
- Logging, metrics, traces và phương án debug bên ngoài.
- Những helper executable ứng dụng thật sự gọi bằng `exec`.

Đây là **hợp đồng runtime**. Mọi bước xóa package phải được kiểm tra lại với hợp đồng này.

## 3. Threat model: một package dư có thể tạo ra rủi ro gì?

```mermaid
flowchart TB
    BASE["Base image + packages"]
    BUILD["Build tools, source, dependencies"]
    FINAL["Final runtime image"]
    VULN["Binary/library có lỗi"]
    TOOLS["Tool và tài khoản không cần"]
    APP["Lỗi ứng dụng hoặc credential bị lộ"]
    RISK["Tăng bề mặt hậu khai thác, khó vá và khó kiểm toán"]
    BASE --> FINAL
    BUILD -->|"Nếu copy cả môi trường build"| FINAL
    FINAL --> VULN
    FINAL --> TOOLS
    APP --> RISK
    VULN --> RISK
    TOOLS --> RISK
```

Rủi ro đến từ nhiều hướng:

- **CVE và dependency:** thư viện/binary thêm vào có thể mang lỗi cần vá.
- **Living off the land:** shell, downloader, compiler hoặc network utilities có thể làm một số hành động hậu khai thác thuận tiện hơn.
- **Dịch vụ ngoài nhu cầu:** SSH daemon hoặc web server phụ có thể tạo thêm listener/authentication surface nếu được khởi chạy.
- **Danh tính ngoài nhu cầu:** account, groups, file permissions và credential có thể mở phạm vi truy cập nếu bị cấu hình sai.
- **Chuỗi cung ứng:** càng nhiều package/repository, càng nhiều nguồn và phiên bản phải kiểm chứng.
- **Vận hành:** thành phần không rõ owner khiến patching, exception, SBOM và incident response phức tạp.

### 3.1. Không có shell không có nghĩa không thể RCE

Một tiến trình đã bị chiếm vẫn có thể sử dụng chính ngôn ngữ/runtime của nó để gọi network API, đọc secret hoặc tương tác syscalls theo quyền được cấp. Thiếu `bash` chỉ giảm một công cụ, **không tự tạo sandbox**.

Tương tự, image tối giản không tự:

- Sửa lỗi code hoặc dependency vulnerability.
- Thu hẹp quyền Kubernetes service account, cloud IAM hoặc DB credentials.
- Cấm kết nối mạng nếu không có policy tương ứng.
- Loại bỏ quyền của hostPath/runtime socket.
- Vá kernel hoặc container runtime.

Tối giản phải đi cùng non-root, drop capabilities, seccomp/MAC, read-only root filesystem, secrets management, NetworkPolicy và cập nhật node.

## 4. Phân biệt build-time, test-time và runtime dependency

Một pipeline có thể sử dụng công cụ rất mạnh, nhưng không có lý do tự động để mang chúng vào container chạy thật.

```mermaid
flowchart LR
    SRC["Source + lockfile"]
    BUILD["Build stage: compiler, package manager"]
    TEST["Test/quality/security tooling"]
    ART["Artifact và runtime dependencies"]
    FINAL["Final runtime image tối giản"]
    SCAN["SBOM + scan + smoke test"]
    REG["Registry + deploy theo digest"]
    SRC --> BUILD
    BUILD --> TEST
    BUILD --> ART --> FINAL --> SCAN --> REG
    TEST -. "Không tự copy test tools" .-> FINAL
```

| Giai đoạn | Cần gì? | Không nên đưa mặc định vào final |
|---|---|---|
| Build | Compiler/linker, package installer, headers, source | Compiler, build headers, module cache |
| Test | Framework, fuzzing, linters, scanner, debug symbols tùy artifact | Test framework, linter binaries |
| Runtime | App, interpreter cần thiết, runtime libraries, config | Git, editor, SSH server, package updater |
| Incident response | Logs, traces, process/network telemetry, debug tool được duyệt | Không bắt runtime image phải chứa một bộ công cụ host đầy đủ |

### 4.1. Kiểm tra dependency graph

Trong Node.js, package `typescript` thường chỉ để build, trong khi DB client thường cần runtime. Nhưng nếu ứng dụng import package bị gắn nhầm vào `devDependencies`, việc chỉ cài production dependencies sẽ khiến runtime lỗi.

Đối với Python, thư viện cần chạy nằm trong runtime environment, còn compiler để tạo wheel thường không cần. Với Go/Rust, binary có thể tự chứa phần lớn code nhưng vẫn có thể cần dynamic libraries, CA hoặc timezone data.

**Nhãn dev/prod của package manager là thông tin đầu vào, không phải bằng chứng cuối cùng.** Test chính final image mới xác nhận thành phần đủ.

## 5. Chọn base image: full, slim, Alpine, distroless hay `scratch`?

| Base | Lợi thế | Rủi ro/tương thích cần kiểm tra |
|---|---|---|
| Full distro/runtime | Dễ dùng, công cụ và thư viện phong phú | Nhiều package ngoài nhu cầu, cần vá nhiều |
| Slim | Ít package hơn, thường giữ ecosystem tương thích | Vẫn phải review thành phần và dependency |
| Alpine | Thường gọn, dùng musl và apk | Khác biệt musl/glibc, native addons, DNS/locale |
| Distroless | Chứa runtime tối thiểu, thường không có shell/package manager | Debug cần công cụ bên ngoài, phải chọn đúng biến thể |
| `scratch` | Không có filesystem nền mặc định | Tự cung cấp binary và mọi file/data cần; dễ thiếu CA/tzdata/lib |

**Kích thước không phải KPI bảo mật duy nhất.** Image nhỏ vẫn có thể chứa thư viện vulnerable, bí mật bị nhúng hoặc ứng dụng lỗi nghiêm trọng. Một image lớn hơn nhưng được duy trì, vá và kiểm thử có thể là lựa chọn đúng khi runtime phức tạp.

### 5.1. Những câu hỏi khi chọn base

1. Nguồn phát hành và vòng đời bảo trì có rõ không?
2. Có base digest được phê duyệt và lịch cập nhật không?
3. Có hỗ trợ CPU architecture/kernels/runtime đang dùng không?
4. Ứng dụng cần glibc, musl, OpenSSL, JVM, Python hay dynamic libs nào?
5. CA trust store, timezone, locale và NSS cần đến đâu?
6. Scanner/SBOM của tổ chức có nhận diện các thành phần trong image đó không?
7. Đội vận hành có đường debug không cần shell trong image production không?
8. Có rollback khi base mới không tương thích không?

Pin image theo digest giúp xác định nội dung, **nhưng không tự mang bản vá mới**. Hệ thống cần định kỳ chọn digest mới, rebuild, test và triển khai.

## 6. Multi-stage build: cấu trúc quan trọng nhất để bỏ build tools

Multi-stage sử dụng nhiều chỉ thị `FROM`. Builder có toolchain, còn final stage **chỉ copy artifact cần thiết**.

Ví dụ tổng quát:

```dockerfile
FROM some-build-image AS builder
WORKDIR /src
COPY . .
RUN ./build-command

FROM approved-runtime-base AS runtime
COPY --from=builder /src/output/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
```

Đây là mẫu cấu trúc, không phải Dockerfile có thể chạy nguyên xi. Các tên base/build command cần thay bằng môi trường thật.

**Tư duy cốt lõi:** Việc compiler xuất hiện trong builder **không bắt buộc** compiler xuất hiện trong runtime. Đừng chọn một stage duy nhất chỉ vì Dockerfile ngắn hơn.

### 6.1. Chỉ copy artifact cần

Không dùng `COPY --from=builder / /` hoặc copy cả thư mục source khi ứng dụng chỉ cần một executable. Hãy liệt kê những đường dẫn cần runtime và giải thích lý do.

### 6.2. Multi-stage không tự bảo đảm nguồn build tin cậy

Nếu dependency hoặc CI bị cài mã độc, binary được copy vẫn có thể không đáng tin. Cần provenance, lockfiles, quét lỗ hổng, review dependency, bảo vệ CI secrets và registry permissions.

## 7. Ví dụ Go: runtime image chỉ chứa binary cần thiết

Giả sử dự án Go có entrypoint `./cmd/server`, cung cấp API HTTP trên cổng 8080 và không cần shell.

```dockerfile
# Ví dụ về luồng multi-stage. Trong sản xuất cần pin base digest
# và kiểm tra version/tag còn được bảo trì.
FROM --platform=$BUILDPLATFORM golang:1.26-bookworm AS builder
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=builder --chown=65532:65532 /out/server /server

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

### 7.1. Vì sao ví dụ này ít thành phần hơn?

- Go compiler và module cache nằm ở `builder`.
- Source/test files không được copy vào final image.
- Final image chỉ có base runtime và binary đã build.
- `USER 65532:65532` giúp process mặc định không dùng UID 0.
- `ENTRYPOINT` ở exec form không cần shell.
- Không cần Git, compiler hoặc package manager khi service chạy.

### 7.2. Những điều phải xác minh

- Tag Go và distroless phải được kiểm tra tại thời điểm áp dụng; bản trong ví dụ chỉ minh họa.
- `CGO_ENABLED=0` không phù hợp với mọi chương trình Go, ví dụ có thành phần cgo/native.
- Cross-build cần kiểm tra `TARGETOS`, `TARGETARCH` và nền kiến trúc thật.
- Binary vẫn có thể cần CA certificates, timezone data hoặc config ngoài.
- Các thử nghiệm HTTPS, DNS, graceful shutdown và logging phải PASS.
- Nếu dùng distroless không shell, phải có phương án debug/observability bên ngoài.

### 7.3. Biến thể `scratch`

Một binary thật sự tự chứa có thể dùng final stage sau:

```dockerfile
FROM scratch
COPY --from=builder --chown=65532:65532 /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Đây là **đoạn thay thế final stage**, không phải Dockerfile độc lập vì tham chiếu `builder`. `scratch` không tự có CA bundle, timezone database, `/etc/passwd`, shell hay thư viện động. Nếu cần TLS validation hoặc data files, cung cấp có kiểm soát hoặc chọn base khác. Không tắt TLS verification để bù lỗi thiếu CA.

## 8. Ví dụ Node.js: tách dev dependencies khỏi runtime

Ứng dụng Node.js thường cần Node runtime và production dependencies nhưng không cần TypeScript compiler, test runner hoặc Git trong final image.

Giả sử `npm run build` tạo `dist/server.js`:

```dockerfile
# Builder có cả dev dependencies để biên dịch.
FROM node:22-bookworm-slim AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Chỉ cài production dependencies theo lockfile.
FROM node:22-bookworm-slim AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

# Final image dùng runtime, không chứa build source/toolchain của builder.
FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app

COPY --from=prod-deps --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/dist ./dist
COPY --chown=node:node package.json ./

USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
```

### 8.1. Điều kiện để ví dụ chạy

- Project có `package-lock.json` và script build tạo đúng `dist/server.js`.
- Base Node chứa user `node`; không suy điều đó với base tùy chỉnh.
- Runtime không cần templates, migrations, schema, native binaries hoặc file khác; nếu cần phải copy đúng.
- Native addons phải tương thích libc và thư viện runtime.
- Tag Node ở đây chỉ là ví dụ; sản xuất phải dùng phiên bản còn được hỗ trợ và pin digest đã xác minh.
- Build context phải được kiểm soát bằng quy tắc loại file không cần, tránh secrets và dữ liệu test.

### 8.2. Tại sao chưa phải image nhỏ nhất?

Base Node slim vẫn có thể chứa shell/package tooling. Có thể cân nhắc runtime base khác tương thích và được duy trì, nhưng phải có test. Mục tiêu đầu tiên là **không mang dev/test/source/build outputs dư thừa** vào final, không tối ưu đến mức ứng dụng mất thư viện hoặc không thể cập nhật.

### 8.3. Không chạy package installer khi Pod khởi động

`npm install`/`apt-get install` ngay trước khi chạy ứng dụng làm artifact runtime phụ thuộc network, repository và credential tại thời điểm deploy. Image có thể thay đổi ngoài pipeline đã kiểm chứng.

Nên build, scan và test trong CI; runtime **chạy đúng artifact đã phát hành theo digest**. Nếu thực sự có use case tải model hoặc cấu hình động, thiết kế nguồn và integrity verification riêng, không biến cơ chế đó thành package installer tùy ý.

## 9. Quản lý package OS và cache trong cùng layer

Nếu ứng dụng phải dùng một thư viện hệ thống trên Debian/Ubuntu base, chỉ cài đúng package cần thiết:

```dockerfile
FROM debian:bookworm-slim

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

- `--no-install-recommends` hạn package chỉ được khuyến nghị, không phải dependency bắt buộc.
- Dọn `/var/lib/apt/lists` sau khi cài, **trong cùng lệnh RUN**, hạn cache metadata tồn trong image layer cuối.
- `ca-certificates` chỉ là ví dụ package runtime, không phải gói bắt buộc cho mọi ứng dụng.
- Repository và image base phải được cập nhật/kiểm chứng; dọn cache không thay patching.

### 9.1. Alpine và `apk`

Với Alpine đã kiểm tra tương thích:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
```

`--no-cache` giúp tránh giữ package index/cache theo cơ chế của `apk`. Không dùng Alpine chỉ vì image nhỏ nếu ứng dụng hoặc native module cần glibc hoặc hành vi không tương thích musl. Phiên bản Alpine minh họa cần được xác minh còn được duy trì trước khi sử dụng.

### 9.2. Không cài mọi utility “cho tiện”

Những package thường chỉ có lý do ở builder/debug image:

- `git`, `gcc`, `make`, `binutils`, headers.
- `curl`, `wget` chỉ để tải dependency lúc container start.
- `vim`, `nano`, `less`, `strace`, `tcpdump` để debug.
- `openssh-server` cho API không có nhu cầu SSH.
- `sudo` cho container có một tiến trình app non-root.

Nếu một binary là **chức năng nghiệp vụ thật**, có thể giữ có lý do và giám sát riêng; không dùng blacklist cứng rồi xóa tự động.

## 10. Docker layers: xóa ở layer sau chưa chắc làm image sạch

Docker/OCI images thường chứa các filesystem layers. Xem ví dụ sai:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y git gcc make
RUN apt-get purge -y git gcc make
```

Gói có thể không còn hiển thị ở merged filesystem, nhưng layer trước vẫn mang bytes của file đã được thêm. Layer xóa thường biểu diễn bằng thông tin che/xóa (whiteout) chứ không viết lại layer cũ.

```mermaid
flowchart TB
    A["Layer 1: base"]
    B["Layer 2: thêm Git/GCC/Make"]
    C["Layer 3: xóa/che file"]
    D["Merged filesystem không thấy package"]
    E["Layer cũ vẫn là thành phần artifact"]
    A --> B --> C --> D
    B -. "Bytes đã được đưa vào artifact" .-> E
```

**Cách tốt hơn:**

1. Đặt tools ở builder stage rồi copy đúng artifact.
2. Nếu có package tạm trong một stage, xử lý cài/xóa và dọn cache trong cùng một `RUN` khi phù hợp.
3. Không đưa source hoặc secrets vào final layer.
4. Kiểm tra history/layer inventory, không chỉ `ls` trên container đang chạy.

### 10.1. Secrets trong layer là rủi ro đặc biệt

Một private key/token đã được `COPY` vào layer rồi bị xóa ở layer khác có thể vẫn tồn tại trong image/cache. Không dùng `ARG`/`ENV` làm nơi cất secret dài hạn; đừng in secret vào build logs.

Nếu cần credential trong build, ưu tiên BuildKit secret mount hoặc cơ chế tương đương được duyệt:

```dockerfile
# Placeholder: lệnh fetch-private-package phải được hiện thực và review.
RUN --mount=type=secret,id=build_token \
    /usr/local/bin/fetch-private-package
```

Ngay cả khi dùng secret mount, script build vẫn có thể ghi bí mật vào output. Nếu đã lộ credential trong image/layer/log, phải **thu hồi/rotate và rebuild**, không chỉ xóa file ở bước sau.

## 11. Rà soát tài khoản và nhóm trong image

Một image thường có `/etc/passwd`, `/etc/group` và đôi khi các nguồn NSS khác. Một account không cần thiết có thể làm tăng cấu hình quản lý; nhưng **xóa file tài khoản bừa bãi thường không phải hardening đúng**.

### 11.1. Kiểm kê những gì?

- UID/GID và tên account.
- Shell, home directory và file ownership.
- Process runtime có dùng account đó không.
- Package/service nào tạo account.
- Account có credential/SSH key hay đường đăng nhập thật không.
- Các group có ảnh hưởng tới quyền volume/file không.

Ví dụ lệnh chỉ đọc khi image **có shell**:

```bash
id
cat /etc/passwd
cat /etc/group
grep -E '^(Uid|Gid|Groups):' /proc/self/status
```

Với distroless không có shell, dùng công cụ phân tích image filesystem/SBOM bên ngoài, không cài shell vào final image chỉ để kiểm tra.

### 11.2. Không nhầm account record với login surface

Một dòng `root:x:0:0:...` trong `/etc/passwd` **không có nghĩa** SSH server đang chạy hoặc ứng dụng process dùng UID 0.

Để có đường đăng nhập SSH, còn cần sshd, mạng, key/password, PAM/account policy và các điều kiện khác. Cần phân biệt:

- **Root entry:** metadata user của Linux.
- **Running UID:** danh tính tiến trình.
- **Authentication surface:** service/daemon và credential.
- **Host privilege:** user namespace, capabilities, mounts và chính sách host.

### 11.3. Tài khoản hệ thống có thể là dependency

Một thư viện có thể gọi `getpwuid` để tìm user/home directory; daemon hoặc package có thể yêu cầu owner/group cụ thể. Xóa `/etc/passwd` hay toàn bộ system accounts có thể làm lookup, startup hoặc file access lỗi.

Ưu tiên không cài **package/service** tạo account dư, thay vì xóa tất cả entry. Nếu có nhu cầu loại account, kiểm tra dependency, owner của file/volume và test trước.

### 11.4. `nologin` không bảo vệ mọi đường thực thi

Chọn shell `/usr/sbin/nologin` hoặc `/bin/false` có thể ngăn một số đường login tương tác, nhưng không giới hạn mọi khả năng của một service chạy dưới UID đó. Vẫn phải quản lý keys, sudo, process, service configuration, filesystem permissions và token.

## 12. Tạo danh tính runtime non-root

### 12.1. Numeric UID/GID

Nếu ứng dụng không cần username lookup, dùng UID/GID dạng số đơn giản:

```dockerfile
# Đoạn minh họa; giả định binary tồn tại trong build context.
COPY --chown=10001:10001 app-binary /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

Ưu điểm: có thể không cần tạo named account trong final image. Nhưng nếu runtime/library cần user name hoặc home directory, phải cung cấp metadata phù hợp.

### 12.2. Named account khi có nhu cầu

Với một Debian-based image có sẵn công cụ tương ứng, có thể:

```dockerfile
RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid 10001 \
       --home-dir /nonexistent --shell /usr/sbin/nologin appuser
USER 10001:10001
```

Đây chỉ là snippet; không mặc định mọi base có `groupadd`/`useradd` hoặc đường `nologin`. Nếu final base tối giản không có tools đó, nên cân nhắc numeric UID hoặc quy trình tạo metadata ở build stage một cách có kiểm soát, không cài cả bộ quản trị user không cần thiết.

### 12.3. File ownership và thư mục ghi

Chạy non-root có thể làm ứng dụng nhận `Permission denied` nếu file được copy với owner/mode không phù hợp.

- Xác định đúng đường cần ghi.
- Dùng `COPY --chown` hoặc thiết lập ownership phù hợp ở build.
- Không cấp quyền ghi cho toàn bộ source/binary khi chỉ cần một cache directory.
- Nếu root filesystem read-only, cấp vùng ghi tạm/volume có lifecycle thích hợp.
- Khi có user namespace remapping, tính UID/GID bên ngoài từ `uid_map`/`gid_map` trước khi sửa host volume.

Không sửa bằng `chmod 777` hoặc đổi runtime về root vô điều kiện.

## 13. Loại daemon và công cụ đăng nhập không cần

Một container API thông thường không cần chạy SSH server, cron, systemd hay nhiều background services.

### 13.1. Phân biệt package tồn tại với process đang chạy

Một package có thể cài nhưng daemon không được khởi chạy. Khi review, phân biệt:

- Executable tồn tại trong image.
- Entrypoint hoặc service manager khởi chạy nó.
- Có network listener/socket thật không.
- Có account/credential tương ứng không.

**Không báo “SSH exposed” chỉ vì thấy package `openssh-server`**; xác minh process/port. Dù chưa chạy, package không cần vẫn nên loại để giảm inventory và nguy cơ bị lạm dụng về sau.

### 13.2. Không chạy SSH vào từng container để debug

Dùng Kubernetes logs, metrics, traces, Events, `kubectl exec` có kiểm soát hoặc ephemeral debug container theo chính sách, thay vì cài SSH daemon/key vào mọi image.

SSH private key cho node tuyệt đối không nên được copy vào image ứng dụng. Container runtime socket và hostPath cũng không được mount vì lý do “tiện debug”.

## 14. Entrypoint và shell-form command

Image distroless/`scratch` thường không có `/bin/sh`. Dockerfile:

```dockerfile
CMD node dist/server.js
```

là shell form, có thể cần shell theo hành vi runtime. Nếu image không có shell, ưu tiên exec form:

```dockerfile
CMD ["node", "dist/server.js"]
```

Hoặc:

```dockerfile
ENTRYPOINT ["/server"]
```

Exec form:

- Không phụ thuộc shell để khởi chạy.
- Hạn một lớp shell parsing không cần.
- Cho phép xác định executable/arguments rõ hơn.
- Thường hỗ trợ truyền tín hiệu tới process chính trực tiếp hơn so với wrapper không `exec`.

Nhưng **exec form không phải cơ chế chống RCE**. Quyền của tiến trình vẫn do UID/GID, capabilities, mounts, seccomp/MAC, secrets và các policy khác quyết định.

### 14.1. Startup scripts có cần ở runtime không?

Nếu ứng dụng dùng shell script để:

- Chạy migrations.
- Tạo config từ environment.
- Chờ DB sẵn sàng.
- Tải package khi start.
- Chạy một loạt command build.

Hãy phân tích chức năng và chuyển phần có thể chuyển sang build/job/init container hoặc mã ứng dụng. Nếu shell bắt buộc, giữ theo lý do được duyệt và giới hạn quyền, không xóa để rồi áp workaround khó kiểm soát.

## 15. Thay debug tools bằng khả năng quan sát được thiết kế

Lập kế hoạch debug **trước** khi bỏ shell, `curl`, `ps` hay `strace` khỏi image:

- App logs cấu trúc ra stdout/stderr.
- Metrics và distributed traces.
- Readiness/liveness/health endpoints.
- Kubernetes Pod status, Events và container restart history.
- Node/runtime process/file/network telemetry theo quyền được duyệt.
- Debug image riêng hoặc môi trường staging có tool.
- Runbook điều tra không đòi vào container bằng root.

### 15.1. Kubernetes ephemeral containers

Khi cluster cho phép và RBAC phù hợp, ephemeral containers có thể giúp debug. Nhưng debug container là **một tiến trình/container khác**:

- Nó có thể có UID, capabilities và filesystem riêng.
- Tầm nhìn process namespace/target phụ thuộc cấu hình.
- Không được suy kết quả `id` của debug container là UID của ứng dụng.
- Không cấp privileged hoặc mở host mounts chỉ để tiện quan sát.
- Không in secrets ra terminal/log debug khi không có nhiệm vụ được phép.

### 15.2. Không có shell không đồng nghĩa không có đường thực thi

Các ngôn ngữ runtime vẫn có khả năng xử lý code/requests; RCE có thể không cần shell. Bảo vệ logic ứng dụng, secrets, IAM/RBAC, NetworkPolicy và syscall permissions vẫn bắt buộc.

## 16. Health probes không cần kéo theo `curl`

Một Docker HEALTHCHECK shell-form hay dùng:

```dockerfile
HEALTHCHECK CMD curl -f http://localhost:8080/healthz || exit 1
```

Nó tạo nhu cầu `curl` và shell. Với Kubernetes, có thể dùng HTTP probe được kubelet thực hiện:

```yaml
readinessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 3
  periodSeconds: 10
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 15
  periodSeconds: 20
```

Điều kiện: ứng dụng thực sự phục vụ `/healthz`, các ngưỡng phù hợp startup và tải thực tế. Readiness quyết định khả năng nhận traffic; liveness ảnh hưởng restart. Không copy probe values mà không test vì có thể gây restart loop.

## 17. Những thành phần dễ bị xóa nhầm

| Thành phần | Triệu chứng khi thiếu | Cách kiểm chứng |
|---|---|---|
| CA certificates | HTTPS/TLS verification lỗi | Gọi endpoint TLS hợp lệ, kiểm tra trust chain |
| libc/dynamic loader | Binary không khởi động hoặc báo loader error | Phân tích executable và linkage ở build/staging |
| Native addons | Import module/crash ở runtime | Integration test trên final image |
| DNS/resolver | Không phân giải tên dịch vụ | Test DNS trong môi trường deploy |
| Timezone data | Sai hoặc không tìm thấy timezone theo tên | Test lịch/ngày giờ nghiệp vụ |
| Locale data | Lỗi format/encoding | Test i18n/Unicode |
| Fonts/render libraries | PDF/image/biểu đồ hiển thị sai | Visual regression/output test |
| Account/group metadata | Lookup UID/home/group lỗi | Test NSS và thư viện liên quan |
| Templates/migrations | Nhánh chức năng phụ lỗi | Test nghiệp vụ, migrations và error path |
| Writable temp dir | `EROFS`/`EACCES` | Test ghi/đọc/xóa với UID thật |
| Certificate/key store riêng | Không xác thực được upstream | Test trust store/config theo môi trường |

### 17.1. Kiểm tra thư viện động

Trong build hoặc staging được phép, có thể:

```bash
file ./server
readelf -d ./server
```

Dynamic section có thể ghi các thư viện `NEEDED` nếu binary liên kết động. Với executable không đáng tin, không dùng `ldd` một cách tùy tiện; ưu tiên đọc metadata bằng công cụ không thực thi mã.

Thư viện liên kết tĩnh vẫn có thể cần file CA, timezone, config hoặc DNS resolver do runtime cung cấp.

### 17.2. Runtime có thể cung cấp một số file

`/etc/resolv.conf`, `/etc/hosts` và các thiết bị trong `/dev` có thể do container runtime/Kubernetes gắn vào. Không copy một bộ file host vào image để “đủ Linux”; kiểm tra phần nào thuộc image, phần nào được mount khi chạy.

## 18. Kiểm kê package, account và executable trước/sau

Một cách kiểm kê đáng tin kết hợp:

1. Package manager database hoặc SBOM từ artifact.
2. Filesystem/layer inventory.
3. Metadata `USER`, `ENTRYPOINT`/`CMD`.
4. Runtime process và network listeners.
5. Danh sách account/group và file ownership.

### 18.1. Lệnh liệt kê gói trong image có tool phù hợp

```bash
# Debian/Ubuntu:
dpkg-query -W

# Alpine:
apk info -vv

# RHEL/Fedora:
rpm -qa
```

Chỉ chạy lệnh phù hợp distro và môi trường được phép. Distroless hoặc `scratch` có thể không có package manager. **Không có `apt` trong image không có nghĩa không có package/binary vulnerability.**

### 18.2. Danh tính và account

```bash
id
cat /etc/passwd
cat /etc/group
grep -E '^(Uid|Gid|Groups|CapEff):' /proc/self/status
```

Công cụ bên trong không phải yêu cầu cho final image. Có thể kiểm kê bên ngoài bằng image filesystem/SBOM, còn process UID lấy từ runtime telemetry.

### 18.3. Lệnh image inspection

```bash
docker image inspect registry.example.com/team/api:review \
  --format '{{json .Config.User}}'
docker image inspect registry.example.com/team/api:review \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'
docker history --no-trunc registry.example.com/team/api:review
```

Lưu ý:

- `Config.User` có thể bị runtime/Pod override.
- Image history có thể chứa lệnh build hoặc thông tin nhạy cảm nếu pipeline từng thiết kế sai; không công bố raw output bừa bãi.
- Thấy một tool/package trong history không tự cho biết nó vẫn ở merged filesystem, nhưng có thể chỉ ra dữ liệu còn trong layer cũ.
- Muốn đánh giá process thật, xem `/proc/<pid>/status` hoặc runtime telemetry.

## 19. SBOM và vulnerability scan: bằng chứng chứ không phải bảng điểm

Đội DevSecOps nên tạo SBOM và scan **final image digest**. Tool có thể chạy trong CI/analysis environment, không nhất thiết nằm trong runtime image.

Ví dụ với công cụ được tổ chức phê duyệt:

```bash
# Thay placeholder digest bằng giá trị thực đã được phép truy cập.
syft registry.example.com/team/api@sha256:<verified-digest> -o table

trivy image --scanners vuln \
  registry.example.com/team/api@sha256:<verified-digest>
```

Cú pháp ở đây minh họa workflow; kiểm tra phiên bản công cụ và cơ chế auth/registry. Công cụ khác có thể được dùng nếu cung cấp inventory và CVE analysis tương đương.

### 19.1. So sánh trước/sau

| Chỉ số | Image cũ | Image mới | Bằng chứng cần |
|---|---|---|---|
| OS package count | … | … | SBOM + package inventory |
| Application dependencies | … | … | Lockfile/runtime deps |
| Compiler/Git/debug binaries | … | … | Filesystem/layer inventory |
| Account/group ngoài nhu cầu | … | … | Inventory và owner |
| CVE findings | … | … | Scan cùng cơ sở dữ liệu/công cụ khi khả thi |
| Image bytes | … | … | Registry/layer size |
| Runtime UID/capabilities | … | … | Process/Pod status |
| Functional tests | … | … | Test trên final artifact |
| Rollback | … | … | Digest trước và quy trình phục hồi |

### 19.2. Đừng tối ưu số CVE bằng cách làm scanner mất dữ liệu

Findings có thể giảm vì package được loại thật, nhưng cũng có thể vì scanner không nhận diện metadata hoặc binary statically linked. Image size giảm và report xanh không chứng minh mọi dependency đã được phân tích.

Một package có CVE có thể không nằm trên đường khai thác thực tế; cần đánh giá exploitability, nhưng nếu package **không cần runtime**, loại nó là cách giảm surface rõ ràng. Nếu package bắt buộc, vá/đổi base và giảm exposure; **không xóa để làm đẹp báo cáo**.

## 20. Kubernetes securityContext vẫn cần dù image tối giản

Một image chỉ có binary vẫn nguy hiểm nếu Pod bật `privileged`, mount runtime socket hoặc có service account quá rộng.

Ví dụ manifest minh họa:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: minimal-api-demo
  namespace: demo-security
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Thay bằng digest thật của image đã được xác minh.
      image: registry.example.com/team/api@sha256:<verified-digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      readinessProbe:
        httpGet:
          path: /healthz
          port: 8080
        periodSeconds: 10
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 64Mi
```

Đây là mẫu học tập, **không thể deploy nguyên xi**: namespace, image digest, endpoint, UID và resource values phải được chuẩn bị/kiểm thử.

### 20.1. Các lớp chính sách độc lập

- **Image tối giản:** giảm gói/file/tool dư.
- **Non-root:** tiến trình không cần UID 0.
- **Capabilities/no privilege escalation:** giảm quyền kernel.
- **Seccomp/MAC:** hạn syscall/quyền truy cập theo policy.
- **Read-only rootfs:** hạn ghi root filesystem, không tự chặn writable volumes.
- **Kubernetes RBAC/IAM:** hạn quyền token/credential ở hệ thống đích.
- **NetworkPolicy:** kiểm soát các luồng mạng được CNI thực thi.
- **Node patching:** bảo vệ kernel/runtime host dùng chung.

**Không suy rằng xóa `/etc/passwd` hoặc không có shell là thay thế được những lớp này.**

## 21. Kế hoạch test chức năng sau khi giảm thành phần

| Nhóm kiểm thử | Điều cần chứng minh |
|---|---|
| Startup | Executable chạy được, không thiếu loader/lib |
| Readiness/liveness | Endpoint đáp ứng ổn định với ngưỡng phù hợp |
| DNS/TLS | Phân giải service và xác minh certificates thành công |
| Timezone/locale | Ngày giờ và định dạng đúng theo nghiệp vụ |
| Native dependencies | Các thư viện động/addons cần thiết còn hoạt động |
| File access | Quyền UID/GID, volume và temp paths đúng |
| Graceful shutdown | Process nhận `SIGTERM`, hoàn tất công việc theo SLA |
| Fault handling | Lỗi upstream/DB, cache, retry và diagnostics đúng |
| Security | UID, capabilities, seccomp, mounts, token, network phù hợp |
| Inventory/SBOM | Thành phần còn lại có owner/lý do, scan trên final digest |
| Observability | Logs, metrics và traces đủ điều tra khi không có shell |
| Rollback | Có thể triển khai lại digest trước mà không mất dữ liệu |

### 21.1. Test final image, không chỉ builder

Builder có đủ compiler, shell và CA. Final stage có thể thiếu file runtime. Do đó build-stage unit tests PASS **không chứng minh** final image chạy được.

Cần một vòng smoke/integration test với **artifact cuối** trong staging có runtime/kernel/network/storage gần production.

### 21.2. Test lỗi chứ không chỉ happy path

Một helper binary hoặc template có thể chỉ được gọi khi request lỗi, khi migration hoặc trong lúc shutdown. Loại file đó có thể không hiện lỗi ở test GET `/healthz`. Xây test cho nhánh recovery, retry, TLS chain khác, volume đầy và restart.

## 22. Chuỗi cung ứng: xây image tối giản nhưng đáng tin

```mermaid
flowchart LR
    S["Source + dependency lockfile"]
    B["CI build multi-stage"]
    I["Final image digest"]
    Q["SBOM, scan, runtime tests"]
    P["Provenance/chữ ký theo policy"]
    R["Registry với quyền push/pull tối thiểu"]
    D["Deploy theo digest"]
    M["Runtime policy + monitoring"]
    S --> B --> I --> Q --> P --> R --> D --> M
```

Các nguyên tắc:

- Base image từ nguồn đáng tin, có lịch cập nhật.
- CI runner được cô lập; không để untrusted build job giữ root/registry credential rộng.
- Package dependency theo lockfile/manifest được review.
- Build secrets không được ghi vào layer/log.
- Final image được scan và tạo SBOM.
- Registry token có phạm vi repo/role và thời hạn phù hợp.
- Ký/provenance và admission policy theo yêu cầu tổ chức.
- Deployment dùng digest, có quy trình rollback.

**Multi-stage không tự làm sạch mã độc đã nằm trong artifact.** Chữ ký cũng không chứng minh app không có lỗ hổng; các lớp kiểm soát phải phối hợp.

## 23. Tình huống A — Compiler và Git còn trong final image

**Hiện trạng:** Dockerfile dùng một stage, cài Git/GCC/Make rồi chạy ứng dụng trong cùng stage.

**Phân tích:**

1. Liệt kê dependency nào chỉ phục vụ compile.
2. Tách builder với toolchain.
3. Tạo runtime stage chỉ chứa app và runtime libraries.
4. Copy đúng binary/compiled output.
5. Quét và lập SBOM của final digest.
6. Test nhánh có native libraries.
7. Xác nhận không có compiler/Git trong artifact cuối.

**Không nên:** chỉ thêm `RUN apt-get purge git gcc make` ở một Docker layer sau, vì bytes của layer trước vẫn có thể tồn tại.

## 24. Tình huống B — `scratch` thiếu CA bundle

**Hiện trạng:** API chạy được nhưng outbound HTTPS báo lỗi `x509: certificate signed by unknown authority` sau khi đổi base.

**Nguyên nhân có thể:** `scratch` không có hệ thống CA trust mặc định. Cần xác minh chain, hostname, trust store và TLS error thật, không kết luận chỉ từ tên image.

**Khắc phục đúng:**

- Chọn runtime base có CA trust store được duy trì, hoặc copy bundle được phê duyệt.
- Test certificate hợp lệ và certificate không tin cậy.
- Không chuyển sang `InsecureSkipVerify` hoặc vô hiệu hóa kiểm tra TLS để “fix” image.

**Bài học:** Bảo mật là **giữ đúng thành phần thiết yếu**, không xóa CA chỉ vì nó chiếm bytes.

## 25. Tình huống C — Xóa accounts và ứng dụng không khởi động

**Hiện trạng:** Script tối giản xóa hầu hết `/etc/passwd`. Ứng dụng chạy UID numeric nhưng một thư viện cần username/home directory.

**Phân tích:**

- Named account và runtime UID là hai khái niệm khác nhau.
- Một số thư viện cần NSS lookup.
- Xóa record root hoặc system user không tự giảm quyền kernel.
- Việc xóa có thể phá ownership/identity lookup.

**Khắc phục:** giữ record tối thiểu cần thiết hoặc sửa cách ứng dụng xác định home/config, test dưới UID/GID thực. Ưu tiên loại package/service dư thay vì chỉnh file hệ thống vô căn cứ.

## 26. Tình huống D — Không có shell nhưng credential bị lạm dụng

**Hiện trạng:** API distroless bị RCE; kẻ tấn công sử dụng token Kubernetes của ứng dụng để gọi API.

**Phân tích:** Image thiếu shell không bảo vệ token mà app được quyền đọc. Linux UID non-root, capabilities thấp và image tối giản không tự giới hạn Kubernetes RBAC.

**Ứng phó:**

1. Thu Pod/container ID, image digest, node và runtime events.
2. Bảo toàn application/Kubernetes API audit và network telemetry.
3. Kiểm tra token automount, service account, RoleBinding và cloud identity.
4. Thu hồi/rotate credential có nguy cơ lộ.
5. Sửa RCE, giảm RBAC/IAM và network egress.
6. Rebuild/redeploy artifact đáng tin, tăng giám sát.

## 27. Thực hành tổng hợp — Cải tạo một Dockerfile nhiều công cụ

> **Môi trường:** bài lab/staging. Không đưa secrets thật vào build, không mount Docker socket host vào Pod sản xuất, không yêu cầu quyền root node để thực hành.

Dockerfile ban đầu:

```dockerfile
FROM node:22-bookworm

WORKDIR /app
RUN apt-get update && apt-get install -y git gcc make curl vim openssh-server

COPY . .
RUN npm install
EXPOSE 8080
CMD npm start
```

### 27.1. Các vấn đề

- Cả build và runtime ở một stage, không phân tách dependency.
- Git/compiler/editor/SSH server tồn tại trong final.
- Không dọn APT package lists.
- `COPY . .` không thể hiện build context được kiểm soát; có thể mang file không cần.
- `npm install` không cung cấp cùng thuộc tính tái lập theo lockfile như `npm ci` khi dự án dùng npm lockfile phù hợp.
- Không khai báo `USER` non-root.
- `CMD` shell form.
- Không có chứng cứ scan/SBOM, tests hoặc provenance.

### 27.2. Yêu cầu cải tạo

1. Sử dụng builder với dev/build dependencies.
2. Cài production dependencies theo lockfile ở stage riêng.
3. Final stage chỉ có Node runtime, `dist`, dependencies và tài nguyên thật sự cần.
4. Không mang compiler, editor, Git hoặc SSH server vào runtime.
5. Chạy non-root, quyền file/volume phù hợp.
6. Sử dụng exec form CMD và health endpoint do app cung cấp.
7. Test TLS/DNS/native dependency/DB/shutdown trên final digest.
8. Quét SBOM/CVE và giải thích package delta.
9. Kiểm tra Pod securityContext, runtime UID và NetworkPolicy.
10. Ghi rõ rollback digest và quy trình debug không cần shell production.

### 27.3. Đáp án định hướng

Mẫu multi-stage Node.js ở Mục 8 là điểm xuất phát. Nếu một native addon cần shared library ở runtime, cài **đúng library**, không copy cả compiler. Nếu ứng dụng cần migration scripts/templates, copy đúng thư mục đó và test. Không chấm đạt chỉ vì image giảm kích thước.

### 27.4. Bằng chứng cần nộp

| Bằng chứng | Nội dung |
|---|---|
| Dockerfile diff | Những stage và tool đã được tách |
| Image digest | Final artifact đã kiểm chứng |
| OS/app inventory | Packages thực tế còn |
| Account inventory | UID/GID, named accounts cần thiết |
| Security baseline | Runtime UID, capabilities, mounts, token, seccomp |
| Tests | Startup, TLS, DNS, write path, probes, shutdown |
| SBOM/scan | Report gắn với final digest |
| Deployment | Registry/provenance và rollback |
| Exceptions | Tool/package còn giữ, lý do và owner |

## 28. Những ngộ nhận thường gặp

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Image càng nhỏ càng an toàn.” | Kích thước chỉ là một chỉ số; cần xét CVE, nguồn, test và runtime policy. |
| “Không có shell là không thể RCE.” | Ứng dụng vẫn có runtime, syscalls và credentials. |
| “Xóa package ở layer sau làm image sạch hoàn toàn.” | Bytes ở layer cũ có thể còn. |
| “Không có apt nghĩa là không có lỗ hổng OS.” | File/binary/library vẫn có thể tồn tại. |
| “Phải xóa entry root trong passwd.” | Root record không quyết định UID process; xóa có thể phá NSS. |
| “Chạy `USER 10001` là đã bật user namespace.” | Chọn UID và user namespace remapping là hai cơ chế khác nhau. |
| “Build stage scan PASS là final stage PASS.” | Artifact cuối có base/dependency khác, cần scan riêng. |
| “Có SBOM là đã phát hiện mọi binary.” | Coverage tùy công cụ, metadata và loại artifact. |
| “Thêm curl và shell là cách debug duy nhất.” | Có probes, logs, metrics, runtime telemetry và debug image riêng. |
| “Image đã ký thì mọi package an toàn.” | Chữ ký/provenance giúp xác minh nguồn, không tự sửa lỗ hổng. |
| “CVE count thấp là đủ.” | Cần xét thành phần, exploitability, scanner coverage và chức năng. |
| “Tắt TLS verify để dùng scratch là hợp lý.” | Đây là suy giảm an toàn, nên phục hồi CA trust phù hợp. |

## 29. Câu hỏi tự đánh giá có đáp án

**Câu 1.** Compiler Go có cần ở final image của một Go binary thực sự tự chứa không?  
**Đáp án:** Thông thường không; để ở build stage và chỉ copy binary/dữ liệu runtime cần thiết.

**Câu 2.** `RUN apt-get install git` rồi `RUN apt-get purge git` có xóa bytes Git khỏi mọi layer không?  
**Đáp án:** Không bảo đảm. Multi-stage là hướng rõ ràng hơn.

**Câu 3.** Có `root:x:0:0` trong `/etc/passwd` nghĩa process đang root?  
**Đáp án:** Không. Kiểm chứng image `USER`, runtime config và `Uid` của process.

**Câu 4.** Image distroless không có shell có thể bị lạm dụng cloud credential không?  
**Đáp án:** Có, nếu tiến trình đọc được credential và có quyền gọi cloud API.

**Câu 5.** Một ứng dụng chuyển sang `scratch` gặp lỗi TLS. Nên tắt certificate verification?  
**Đáp án:** Không; bổ sung CA trust được phê duyệt hoặc dùng base phù hợp.

**Câu 6.** Scan giai đoạn nào cho kết quả gần deploy nhất?  
**Đáp án:** Final image digest được phát hành và thực chạy.

**Câu 7.** `USER 10001` có tự tạo user namespace không?  
**Đáp án:** Không. User namespace là cơ chế mapping riêng ở runtime.

**Câu 8.** Có thể bỏ `curl` khỏi image mà vẫn có Kubernetes HTTP readiness?  
**Đáp án:** Có, nếu app có endpoint và dùng `httpGet` probe.

**Câu 9.** Thấy package có CVE nhưng nó cần cho native addon, nên xóa?  
**Đáp án:** Không xóa mù; vá/đổi version/base và test hoặc đổi kiến trúc.

**Câu 10.** Vì sao dùng digest thay tag `latest` để so trước/sau?  
**Đáp án:** Tag có thể thay đổi nội dung; digest xác định artifact cụ thể.

## 30. Checklist nghiệm thu thiết kế image runtime

### Danh sách thành phần

- [ ] Có runtime contract cho executable, interpreter, shared libs, CA, DNS, timezone, config và đường ghi.
- [ ] Compiler, Git, package build headers, test runner, cache và source dư không có ở final image.
- [ ] Mọi runtime package/binary ngoài app đều có lý do và owner.
- [ ] Không có SSH server, editor, package installer/debugger chỉ vì tiện debug.
- [ ] Không chạy daemon/port ngoài yêu cầu.
- [ ] Base image có nguồn tin cậy, lịch patch và digest được quản lý.
- [ ] Đã kiểm chứng Alpine/distroless/`scratch` tương thích nếu sử dụng.
- [ ] Không có credentials/secrets trong layers, history hoặc file copy.

### Danh tính và quyền

- [ ] Process chạy non-root khi có thể và quyền file phù hợp.
- [ ] Account/group được kiểm kê; không xóa bừa system accounts hoặc `/etc/passwd`.
- [ ] Không có key/token/password trong image.
- [ ] Entrypoint dùng exec form khi phù hợp, graceful shutdown đã test.
- [ ] Read-only rootfs và writable volumes hoạt động với UID/GID thật.
- [ ] Seccomp/capabilities/no privilege escalation được áp riêng.
- [ ] Không có privileged, hostPath hoặc runtime socket ngoài ngoại lệ đã phê duyệt.
- [ ] Service account, RBAC, cloud IAM và NetworkPolicy theo least privilege.

### Kiểm chứng phát hành

- [ ] SBOM và scan gắn với **final digest**.
- [ ] Có package delta và giải thích sự thay đổi CVE/scan coverage.
- [ ] Image inspect/history được review theo quy định dữ liệu nhạy cảm.
- [ ] Startup, HTTPS, DNS, file write, probes, graceful shutdown và lỗi nhánh phụ đã test.
- [ ] Logs, metrics, traces và phương án debug không cần shell được xác nhận.
- [ ] Registry có giới hạn push/pull, provenance/chữ ký khi chính sách yêu cầu.
- [ ] Có rollback digest và lịch rebuild khi base/dependency có bản vá.
- [ ] Kernel/runtime/node được bảo vệ riêng, không dựa toàn bộ vào image tối giản.

## 31. Thuật ngữ cần nắm

- **Base image:** artifact làm nền cho Dockerfile stage.
- **Final runtime image:** artifact cuối được phân phối/chạy trên container runtime.
- **Build dependency:** gói, công cụ và thư viện dùng lúc build/test.
- **Runtime dependency:** thành phần cần khi ứng dụng chạy.
- **Multi-stage build:** phân tách builder và final để chỉ mang output cần thiết.
- **Attack surface:** những giao diện/thành phần có thể bị tác động hoặc khai thác.
- **Distroless:** họ image runtime tối giản, thường không có shell/package manager.
- **`scratch`:** base rỗng, không mang filesystem nền mặc định.
- **Alpine/musl:** distro/libc có thể khác khả năng tương thích glibc.
- **Image layer:** lớp filesystem tạo thành image; các lớp cũ có thể còn bytes đã bị che.
- **Whiteout:** biểu diễn xóa/che file trong merged filesystem của layer mới.
- **SBOM:** danh mục thành phần phần mềm của artifact theo khả năng công cụ.
- **CVE scan:** đánh giá lỗ hổng đã được công bố trong thành phần nhận diện.
- **Image digest:** định danh theo nội dung giúp gắn scan/provenance với artifact cụ thể.
- **Provenance:** bằng chứng nguồn và quá trình build artifact.
- **Non-root:** tiến trình chạy UID khác 0 trong user namespace hiện tại.
- **User namespace remap:** ánh xạ UID/GID giữa namespace con và cha.
- **Exec form:** `ENTRYPOINT`/`CMD` dạng mảng executable và arguments.
- **Runtime contract:** danh sách dependency và hành vi cần để ứng dụng hoạt động.
- **Read-only root filesystem:** hạn ghi vào rootfs; mounts/volumes có quyền riêng.
- **Least privilege:** chỉ cấp thành phần và quyền cần thiết đúng mục đích.
- **Defense in depth:** phối hợp nhiều lớp phòng vệ.

## 32. Tổng kết: ít thành phần hơn nhưng vẫn phải vận hành đúng

Loại bỏ gói, công cụ và tài khoản không cần thiết là một quyết định **thiết kế runtime**, không phải cuộc thi xóa file. Một image đủ tốt cần có **inventory rõ ràng, dependency đúng, user ít quyền và bằng chứng kiểm chứng**.

Ghi nhớ sáu nguyên tắc:

1. **Kiểm kê trước khi xóa:** biết app cần binary, libraries, CA, timezone, config, user và vùng ghi nào.
2. **Tách build và runtime:** multi-stage giúp không mang compiler, Git, test tools và source dư vào production.
3. **Hiểu layer:** xóa ở layer sau không bảo đảm dữ liệu cũ biến mất; tuyệt đối tránh nhúng secrets.
4. **Giới hạn danh tính đúng chỗ:** chạy non-root, review accounts/groups, không phá `/etc/passwd` vô căn cứ.
5. **Không phụ thuộc debug tools trong image:** thiết kế logs, metrics, probes, traces và debug workflow riêng.
6. **Chứng minh bằng artifact cuối:** final digest, SBOM, scan, regression tests, runtime policy, provenance và rollback.

**Thông điệp cốt lõi:** Image tối giản chỉ có giá trị bảo mật khi mỗi thành phần còn lại có lý do rõ ràng, mỗi thành phần đã loại có test chứng minh không cần thiết, và toàn bộ artifact vẫn được vận hành cùng các lớp kiểm soát DevSecOps khác. Cách tiếp cận này làm image dễ kiểm kê, dễ vá, ít công cụ dư thừa hơn và phù hợp với hệ thống container production lâu dài.

