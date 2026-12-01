# Bảo vệ nguồn mã, phụ thuộc và máy thực hiện bản dựng

Một image Docker có thể vượt qua kiểm thử chức năng, không chứa lỗ hổng CVE đã biết và vẫn nguy hiểm: Dockerfile đã bị sửa bởi tài khoản bị chiếm; một dependency cùng tên nhưng do kẻ khác xuất bản được tải vào bản dựng; hoặc CI runner có token ghi registry bị lợi dụng bởi pull request không đáng tin. **Bảo mật chuỗi cung ứng phần mềm** là việc bảo vệ đường đi từ **mã nguồn và dependencies** qua **hệ thống build** đến **artifact được xuất bản và triển khai**, kèm bằng chứng đủ để truy vết/kiểm chứng.

Trong mô-đun `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bạn đã học Docker Engine, image, Dockerfile, BuildKit, Compose và runtime. Bài thuộc chương **An toàn chuỗi cung ứng**, tập trung vào **ba tài sản phải bảo vệ trước khi container có thể được chạy**: (1) nguồn mã và định nghĩa build, (2) phụ thuộc trực tiếp/gián tiếp và các nguồn tải, (3) máy/runner/builder thực hiện build. Ký image, quét lỗ hổng hay tạo SBOM là những lớp hỗ trợ quan trọng, nhưng không thể bù cho builder đã bị kiểm soát hoặc nguồn mã không được phê duyệt.

**Sau bài học, bạn có thể:** lập threat model cho đường build Docker; chọn chính sách bảo vệ repository và CI workflow; dùng digest/lockfile/checksum/registry phù hợp; chống rò secret trong Dockerfile/BuildKit và build context; cô lập runner/BuildKit cache theo mức độ tin cậy; nêu điều kiện tạo và kiểm chứng SBOM/provenance/signature; xử lý sự cố dependency hoặc máy build bị xâm nhập; và thực hành các phép kiểm tra không cần đặc quyền host hay registry production.

**Phạm vi:** Linux containers với Docker Engine, BuildKit/Buildx và một CI platform kiểu GitHub Actions làm ví dụ. Nguyên tắc cũng áp dụng cho GitLab CI/Jenkins hoặc hệ thống khác, nhưng cú pháp, quyền token, runner isolation và attestation hỗ trợ theo từng nhà cung cấp/phiên bản. Các phiên bản image trong bài là ví dụ có thể thay theo lịch hỗ trợ; tuyệt đối không coi một tag ví dụ là chứng nhận image an toàn.

> **Nguyên tắc:** Bảo mật supply chain là **chuỗi kiểm soát liên tục**. Chỉ nhìn image cuối hoặc chỉ chạy một công cụ `scan` không xác thực được người thay đổi source, dependency đã tải, build runner có giữ bí mật không, hoặc artifact cuối có đúng thứ được build từ commit đã phê duyệt không.

## 1. Sơ đồ đường đi và các ranh giới tin cậy

```mermaid
flowchart LR
    DEV["Developer / commit"] --> SCM["SCM repository<br/>branch / PR / review"]
    SCM --> CI["CI workflow + runner"]
    DEPS["Registries / package indexes<br/>base images / tooling"] --> CI
    CI --> BUILD["BuildKit builder<br/>Dockerfile + context"]
    SECRETS["Secret manager / OIDC<br/>short-lived credentials"] --> CI
    CI --> BUILD
    BUILD --> ART["Image digest + SBOM<br/>provenance / signature"]
    ART --> REG["Artifact registry"]
    REG --> DEPLOY["Deployment / runtime"]
    POLICY["Policy / identity / audit"] -.-> SCM
    POLICY -.-> CI
    POLICY -.-> REG
    POLICY -.-> DEPLOY
```

### Ba câu hỏi bao trùm

1. **Nguồn mã có đáng tin không?** Ai được sửa Dockerfile, workflow, manifest/lockfile, submodule, build script và cấu hình release? Commit đã được phê duyệt có phải commit thực build không?
2. **Phụ thuộc nào thực sự được sử dụng?** Image nền, thư viện trực tiếp/gián tiếp, OS packages, compiler, plugins và GitHub Actions có nguồn gốc rõ, được khóa/kiểm tra toàn vẹn, còn được bảo trì không?
3. **Ai kiểm soát máy build?** Runner/builder có quyền đọc secret, gọi Docker daemon, ghi registry, truy cập cache/artifact hay dùng các thư mục còn sót từ job không đáng tin không?

Nếu một nhánh bị kẻ tấn công sửa trước khi build, **signature trên image vẫn có thể ký một artifact độc hại**. Nếu secret được cấp cho runner xử lý mã pull request không đáng tin, chỉ cần bước build chạy code tùy ý là token có thể bị lộ dù image cuối có scan sạch.

## 2. Phân loại tài sản và đường tấn công

| Tài sản | Ví dụ | Kẻ tấn công muốn gì? | Kiểm soát tiêu biểu |
| --- | --- | --- | --- |
| Source code và Dockerfile | `src/`, `Dockerfile`, `compose.yaml` | Chèn backdoor, thay entrypoint hoặc tải script lạ | Branch protection, PR review, CODEOWNERS, audit |
| CI workflow và scripts | `.github/workflows/*.yml`, `ci/*.sh` | Chiếm quyền token/secrets, bỏ qua gate kiểm thử | Review có quyền, policy workflow, pin actions |
| Dependency manifests | `package.json`, `requirements.txt`, `go.mod` | Thêm package giả mạo, đổi registry/url | Allowlist, review, lockfile và hash |
| Transitive dependencies | Packages kéo qua dependencies khác | Chèn mã thực thi qua install hooks | Lockfile, audit, provenance, quản lý nguồn |
| Base image / build toolchain | `FROM`, compiler, package manager | Chèn binary/tool bị sửa hoặc tag trôi | Digest pin, trust policy, cập nhật có kiểm soát |
| Build context | `COPY . .`, remote Git context | Đưa secret, SSH keys, artifact không mong muốn | `.dockerignore`, context tối thiểu, kiểm tra file |
| Build secrets | PAT, registry token, SSH key, OIDC credentials | Rò qua logs/layers/history/provenance | BuildKit secret/SSH mounts, quyền tối thiểu |
| Builder/CI runner | VM, Docker socket, BuildKit daemon | Duy trì backdoor, đọc secret job khác | Ephemeral/isolated, patch, không chia sẻ không kiểm soát |
| Cache/artifact stores | Registry cache, CI cache, build outputs | Cache poisoning, thay output của job tin cậy | Cache trust separation, policy write/read |
| Image và release evidence | Digest, SBOM, provenance, signature | Thay image sau build hoặc giả mạo người build | Ký theo identity, xác thực attestation và policy |

**Threat model phải phân biệt “code được chạy” và “file được copy”.** Một package install script, `RUN curl ... | sh` hoặc CI shell step có thể **thực thi ngay trong build runner**, trước khi image được deploy. Ngược lại, một file nhạy cảm bị copy vào layer có thể bị lộ khi image push/cache export dù không bao giờ được chạy.

## 3. Nguồn mã và định nghĩa build: ai có quyền thay đổi?

Đường build không chỉ đọc `src/`. Những file sau cũng là **mã có quyền điều khiển build**:

- `Dockerfile`, các Dockerfile đa stage hoặc file chứa `ONBUILD` instructions.
- `.dockerignore` và build context selection; thay đổi chúng có thể đưa secret vào context.
- CI workflows, composite actions, reusable workflows, `Makefile` và scripts được `RUN`/CI thực thi.
- Package manifests/lockfiles và scripts lifecycle như npm `preinstall`, `postinstall`.
- Git submodules, Git LFS, generated code, git hooks (nếu pipeline chủ động chạy), compiler plugins, code generators.
- IaC, release/publish scripts, signing configuration, admission policy.

### 3.1. Bảo vệ repository và nhánh phát hành

Đặt chính sách phù hợp mức độ rủi ro:

1. Bật MFA/phương thức xác thực mạnh cho người có quyền ghi và quản trị; giới hạn số người có quyền đổi protected branch, rulesets và CI secrets.
2. Yêu cầu pull request review, status checks, không force-push/bypass tùy tiện trên protected branch/tag phát hành.
3. Áp **CODEOWNERS** hoặc cơ chế approval có trách nhiệm cho `Dockerfile`, dependency manifests, lockfiles, workflow scripts và pipeline/release policy.
4. Tách **người tạo thay đổi** với **người phê duyệt** đối với đường xuất bản quan trọng; tránh tự-approve khi không có chính sách rõ.
5. Quản lý service accounts, PAT, deploy keys và GitHub Apps theo quyền tối thiểu, đặt expiration/rotation khi khả dụng.
6. Bật secret scanning, dependency updates và audit events; lưu bằng chứng ai merge, ai sửa policy và workflow nào build.
7. Bảo vệ tags/releases theo chính sách; chỉ cho phép phát hành từ **commit/branch được chấp thuận**.

**Signed commit hoặc signed tag chỉ chứng minh một danh tính/key ký nội dung**, không tự chứng minh người ký đã review chính xác hoặc key không bị chiếm. **Protected branch/review không loại bỏ rủi ro dependency hoặc builder**; cần nhiều lớp.

### 3.2. Chốt đúng commit được build

Một nhánh tên `main` hoặc tag `v1.0` có thể thay đổi tham chiếu theo thời gian/chính sách. Trong CI, ghi lại **full commit SHA** của source thực checkout và ràng buộc release evidence với commit đó.

```bash
# Trong Git repository đã được clone/trusted:
git rev-parse --verify HEAD
git status --short
git log -1 --format='%H %cs %an %s'
```

Đây là thao tác đọc-only. `git status --short` có output nghĩa là workspace có file thay đổi/không tracked; nó **không tự chứng minh bị tấn công**, nhưng build artifact từ workspace bẩn cần được giải thích. `git log` cho biết metadata Git, chưa đủ bằng chứng pipeline đã dùng đúng source commit và dependencies.

Để truy vết, record đồng thời **repository identity + commit SHA + workflow revision + builder identity + artifact digest**. Nếu chỉ ghi `image:latest` hoặc “build from main”, bạn không có định danh artifact ổn định để so sánh.

### 3.3. PR từ fork là nguồn đầu vào không đáng tin

Một pull request có thể thay Dockerfile, scripts, tests và lockfile để chạy code trên CI. Với `pull_request_target` (hoặc cơ chế tương tự chạy trong security context của nhánh base), việc checkout và thực thi **mã PR không đáng tin** cùng với token/secrets có quyền ghi là mẫu rủi ro nghiêm trọng.

Nguyên tắc:

- Chạy kiểm thử của PR không tin cậy ở **runner/VM cách ly**, token chỉ đọc, không cấp registry/signing/deploy secrets.
- Tách **build/test untrusted** khỏi **publish trusted** (sau merge vào nhánh được bảo vệ, với attestation/approval).
- Không chạy mã PR từ fork trên **self-hosted runner lâu dài** có quyền truy cập nội bộ/secrets.
- Không nhận instruction từ issue/PR body làm shell code; validate/quote dữ liệu đầu vào, tránh expression injection.
- Nếu workflow privileged chỉ cần gắn nhãn/comment vào PR, **không checkout rồi chạy script của PR** trong chính job privileged đó.

Tham khảo guidance của hệ thống CI đang dùng; cách xử lý event/fork/token thay đổi theo provider, repository settings và chính sách tổ chức.

## 4. Build context: chỉ đưa file cần thiết cho builder

Với:

```bash
docker buildx build -f Dockerfile .
```

dấu `.` là **local build context**. BuildKit nhận những file trong context theo quy tắc `.dockerignore`/Dockerfile-specific ignore; từ đó `COPY`/`ADD` và bind mounts trong `RUN` có thể truy cập theo điều kiện. Builder remote có thể nhận file qua network, nên **đừng đưa private key, Git credentials, cloud config hoặc database dumps vào context**.

### 4.1. Dùng `.dockerignore` như một hàng rào giảm lỗi

```dockerignore
.git
.env
.env.*
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/.aws
**/.ssh
node_modules
.venv
__pycache__
dist
build
test-results
coverage
*.log
```

Danh sách ví dụ này cần điều chỉnh theo project. `.dockerignore` được xét **ở build context**, không tự xóa file khỏi Git history, runner workspace, build logs hoặc cache đã xuất trước đây. Quy tắc phủ định `!` có thể đưa một file bị ignore trở lại; với Dockerfile-specific ignore file, quy tắc ưu tiên có thể khác root `.dockerignore`.

### 4.2. `COPY . .` là quyết định bảo mật

```dockerfile
# Rộng và dễ đưa file ngoài ý muốn vào image:
COPY . /app

# Ưu tiên copy đúng artifact cần thiết:
COPY app.py /app/app.py
COPY static/ /app/static/
```

Nếu phải `COPY . .`, yêu cầu review `.dockerignore` và context scope; kiểm tra output/layers để không lộ secret hoặc artifacts từ máy developer. Lưu ý **secret đã vào một layer rồi bị `RUN rm` trong layer sau vẫn có thể tồn tại trong layer cũ**; phải rebuild từ nguồn sạch, revoke token và thay artifact.

### 4.3. Remote Git contexts và ref không bất biến

```bash
# MINH HỌA URL: không chạy nếu chưa xác nhận repository/commit tin cậy.
# Một ref theo branch có thể trỏ commit khác ở thời điểm khác:
docker buildx build 'https://github.com/ORG/REPO.git?branch=main'

# Trên phiên bản hỗ trợ Git URL query, thêm checksum/commit để
# từ chối build nếu ref không khớp commit mong đợi:
docker buildx build \
  'https://github.com/ORG/REPO.git?ref=refs/heads/main&checksum=EXPECTED_COMMIT'
```

`ORG`, `REPO` và `EXPECTED_COMMIT` là placeholder, **không phải lệnh chạy được ngay**. Docker Buildx/Dockerfile frontend cần hỗ trợ query URL; cú pháp và minimum version phải tra theo Docker Docs. Mục tiêu là ràng buộc nguồn Git đã chọn với commit được kiểm duyệt thay vì âm thầm chấp nhận một branch ref trôi.

**Đặc biệt:** khi dùng URL remote tarball/context, builder có thể là bên tải nội dung từ URL. Phải xét **nơi builder chạy, TLS, nguồn URL, checksum/signature, redirects và network egress**, không mặc định mọi tải xuống xảy ra trên laptop gọi CLI.

## 5. Kiểm tra và ghim dependency ở mọi tầng

Trong Docker build có **nhiều lớp phụ thuộc**:

```text
Source app
  ├── Language packages (direct + transitive)
  ├── Build scripts/code generators
  ├── OS packages (apk/apt/dnf)
  ├── Base image (OS, runtime, libc, CA bundle)
  ├── Dockerfile frontend / builder toolchain
  ├── CI actions/plugins
  └── Downloaded artifacts (curl, git clone, release tarballs)
```

**Lockfile dự án chưa đủ** nếu Dockerfile vẫn dùng `FROM something:latest`, `curl .../install.sh | sh` hoặc lấy executable qua một URL tùy ý.

### 5.1. Tấn công phụ thuộc thường gặp

| Kiểu tấn công/sự cố | Dấu hiệu | Phòng vệ |
| --- | --- | --- |
| **Typosquatting** | Tên package gần giống package thật | Review tên/maintainer/namespace, allowlist |
| **Dependency confusion** | Tên package nội bộ trùng package public, resolver chọn sai registry | Scope namespace/private index đúng, registry policy |
| **Account/maintainer compromise** | Version mới chứa mã ác ý dù package name hợp lệ | Lock/version review, provenance, phát hiện thay đổi bất thường |
| **Transitive dependency drift** | Package phụ bị cập nhật không kiểm soát | Lockfile và cài ở chế độ frozen/ci |
| **Tag mutation** | Base image tag trỏ digest mới | Pin digest, theo dõi/cập nhật định kỳ |
| **Install scripts** | `preinstall`/`postinstall` chạy mã khi tải package | Đánh giá scripts, sandbox runner, tùy chọn cài khi được hỗ trợ |
| **Unverified remote script** | `curl URL \| sh` | Không pipe network bytes vào shell; kiểm tra nguồn/hash/signature |
| **EOL/abandoned dependency** | Không còn patch/security fixes | Inventory, chính sách EOL và kế hoạch thay thế |

Phụ thuộc **có checksum** không đồng nghĩa **đáng tin**. Checksum xác nhận bytes phù hợp với giá trị dự kiến; nếu chính lockfile/checksum đã bị sửa bởi attacker và được merge, bạn đang kiểm tra **đúng bytes độc hại**. Vì thế cần bảo vệ nguồn **của giá trị mong đợi**.

### 5.2. Version pinning, digest pinning, checksum và chữ ký

| Phương pháp | Cố định điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| Semantic version/range | Version được resolver phép chọn | Không bảo đảm byte bất biến, không ngăn account compromise |
| Lockfile | Dependency graph và thông tin tải/đối chiếu theo ecosystem | Không tự chứng minh package lành tính |
| SHA256 checksum | Bytes của artifact được nhận so với giá trị mong đợi | Ai tạo bytes, có lỗ hổng hay không |
| Docker `image@sha256:...` | Image manifest hoặc index digest được tham chiếu | Image an toàn, được review, đúng platform |
| Signature với identity policy | Artifact liên kết với signer/issuer/key được tin theo policy | Source/build process không độc hại nếu signer bị chiếm |
| Provenance attestation | Thông tin về nguồn/builder/materials theo schema | Tính đúng đắn nếu không kiểm chứng identity/builder/trust |
| SBOM | Danh sách thành phần theo phạm vi công cụ quét | Không bảo đảm quét đủ mọi stage hoặc không có backdoor |

### 5.3. Từ tag đến digest

```dockerfile
# Tag có thể được cập nhật về image khác:
FROM python:3.13-alpine

# Cú pháp pin digest (PLACEHOLDER: thay bằng digest xác thực từ registry):
# FROM python:3.13-alpine@sha256:<VALID_64_HEX_DIGEST>
```

Pin digest giúp build không âm thầm lấy image khác khi tag đổi. Nhưng **pin mãi một digest cũ sẽ làm bỏ lỡ bản vá**. Cần policy cập nhật: bot tạo PR đổi digest, scan/test, người review approve, publish artifact mới. Với multi-platform image, phân biệt **index digest** và **platform-specific manifest digest**; kiểm tra rằng artifact/platform triển khai đúng thứ đã được xem xét.

## 6. Lockfiles, cài đặt có kiểm soát và nguồn package

### 6.1. Lockfile không chỉ để build nhanh

Lockfile giúp xác định cây dependencies cho những lần cài đặt tiếp theo. Tùy package manager, nó có thể ghi resolved URL, integrity hash hoặc module checksum; khả năng bảo vệ thực tế phụ thuộc cách cài và **registry được chọn**.

| Ecosystem | Tệp/cơ chế liên quan | Lệnh CI thường dùng | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Node/npm | `package-lock.json` hoặc `npm-shrinkwrap.json` | `npm ci` | Cần lockfile khớp `package.json`; vẫn có lifecycle scripts |
| Yarn | `yarn.lock` | Install immutable/frozen theo đúng Yarn version | Cờ phụ thuộc Yarn Classic/Berry; khóa toolchain |
| pnpm | `pnpm-lock.yaml` | `pnpm install --frozen-lockfile` | Kiểm tra workspace/registry và version pnpm |
| Python/pip | Requirements với versions + hashes | `pip install --require-hashes -r requirements.txt` | Muốn bảo vệ đầy đủ phải có hash cho **mọi** requirement/transitive, có thể cần điều chỉnh wheel/platform |
| Poetry/uv | Lockfile của công cụ và CLI synced/frozen | Install/sync theo lockfile | Pin version công cụ và indexes |
| Go | `go.mod`, `go.sum` | `go mod download`, `go mod verify` | `go.sum` ghi module checksums; trust/proxy/sumdb policy quan trọng |
| Rust/Cargo | `Cargo.lock` | `cargo build --locked` | Commit Cargo.lock theo chính sách project |
| Java/Gradle | Dependency locking + verification metadata | Resolution theo lock/verification | Maven repository/Gradle plugins cũng là nguồn code có quyền build |
| OS packages | Repository metadata, version/pinning/snapshot phù hợp | `apk`/`apt`/`dnf` theo distro | Version pin có thể khó tái lập nếu repository thay đổi |

**Không có một câu lệnh “frozen” chung cho mọi ecosystem.** Dùng tài liệu của đúng version package manager, đặt trust policy cho public/private indexes, và kiểm chứng pipeline thực sự bật chế độ khóa thay vì chỉ commit file lock.

### 6.2. npm: `npm ci` khác `npm install`

```bash
# Trong repository Node đã có package.json và package-lock.json phù hợp:
npm ci
npm audit --audit-level=high
```

`npm ci` được thiết kế cho automated installs: cần lockfile, báo lỗi nếu lockfile và manifest không đồng nhất, không tự viết lại manifest/lock khi chạy. Nhưng nó **vẫn có thể chạy install/lifecycle scripts** (theo dependencies/scripts được cấu hình) và **không xác nhận mọi package đều an toàn**. Lệnh `npm audit` dựa vào advisory database/phạm vi registry và chỉ hỗ trợ phát hiện một tập lỗ hổng đã biết; không phát hiện mọi mã độc.

Khi phân tích package không đáng tin, có thể xem xét `npm ci --ignore-scripts` **nếu ứng dụng không cần native build hoặc lifecycle hooks**. Nhiều thư viện cần scripts để hoạt động; bỏ scripts có thể làm ứng dụng fail và không nên dùng như một nút bảo mật “luôn an toàn”. Với dependency mới, yêu cầu xem đổi metadata, tên registry, maintainer và các scripts được thêm.

### 6.3. Python: khóa cả phiên bản và hash

Ví dụ cú pháp `requirements.txt` minh họa, **không chạy nguyên văn vì hash là placeholder**:

```text
# requirements.txt (minh họa cơ chế)
example-package==1.2.3 \
    --hash=sha256:<HASH_CUA_DISTRIBUTION_DUOC_XAC_MINH>
```

`pip install --require-hashes -r requirements.txt` buộc các packages có hash tương ứng, và thường phải pin/ghi hash cả những dependencies trong graph. Khi phục vụ nhiều platforms, cùng version có thể có nhiều wheels/sdists khác hash; cần khóa đúng artifacts mà hệ thống cho phép. **Không copy hash không rõ nguồn rồi coi nó là security assurance**.

Nếu dùng private indexes, cấu hình chúng có chủ đích và hạn chế đường fallback vô tình sang public index. **Dependency confusion** có thể xảy ra khi cùng tên package nội bộ lại được resolver tìm ở index công khai.

### 6.4. OS packages và base image cũng là dependency

Một Dockerfile:

```dockerfile
FROM debian:stable
RUN apt-get update && apt-get install -y curl
```

phụ thuộc **tag base image**, metadata Debian repository, packages transitively được tải và thời điểm chạy. `apt-get update` chỉ cập nhật index tại thời điểm build, **không chứng minh tái lập** hay an toàn. Đối với release cần yêu cầu chặt, dùng image digest đã xác minh, repository snapshot/version policy theo distro và cập nhật định kỳ. **Đừng cố pin các bản OS packages không còn trong repository rồi tắt kiểm tra chữ ký để build vượt qua**.

### 6.5. Policy cần trả lời những câu nào?

- Dependency nào **được phép** theo nguồn, license, vòng đời hỗ trợ và mức criticality?
- Ai review dependency mới? Ai review **đổi registry/namespace/maintainer**?
- Lockfile có được commit, được cập nhật theo PR, có tương thích manifest không?
- Binary/wheel/tarball có checksum/signature, lấy từ HTTPS/trust root đúng?
- Build jobs có được chạy install scripts trên runner chứa secrets không?
- Khi có CVE, policy là patch, backport, remove hay exception tạm với owner/expiry?

## 7. Chống dependency confusion và “trusted source” giả

Với package nội bộ `company-utils`, nếu cấu hình build vừa tìm trong private index vừa tìm ở public index mà không ràng buộc thứ tự/trust policy chặt, một package cùng tên từ ngoài có thể được chọn trong một số tình huống.

### Nguyên tắc giảm rủi ro

1. Dùng **namespace/scope** được quản lý cho packages nội bộ khi ecosystem hỗ trợ.
2. Chỉ định rõ **registry/index** per scope/package và cách resolver kết hợp nhiều indexes.
3. Không cho release jobs fallback tùy ý sang public registry khi nguồn private tạm lỗi.
4. Chỉ cấp registry credentials cho job cần, hạn chế token đọc package, và tách token publish.
5. Kiểm tra redirect/hostname certificate chain khi tải artifacts, không dùng `--insecure`/`--trusted-host` bừa.
6. Kho artifact nội bộ có thể cache/mirror dependencies đã đánh giá và gắn policy; **mirror không tự bảo đảm sạch** nếu bị đầu độc hoặc không pin bytes.
7. Theo dõi cảnh báo tên giống/maintainer thay đổi, package được release bất thường và binary thiếu nguồn.

### Một ví dụ nguy hiểm nên review

```dockerfile
# KHÔNG KHUYẾN NGHỊ: tải và chạy script có thể thay đổi theo thời gian.
RUN curl -fsSL https://downloads.example.invalid/install.sh | sh
```

Đây là ví dụ **phân tích rủi ro**, URL `example.invalid` cố ý không sử dụng được. Ngay cả khi HTTPS hợp lệ, nội dung bên thứ ba có thể đổi; script có quyền trong build stage và có thể đọc secrets/network nếu được cấp. Không chạy lệnh pipeline đó trong lab.

Đường an toàn hơn là tải về artifact đã được phát hành qua kênh tin cậy, kiểm chứng **sha256 hoặc chữ ký với giá trị mong đợi từ nguồn độc lập**, review logic hoặc dùng package manager/repository có policy. **Không sử dụng giá trị checksum được tải cùng một trang có thể bị attacker kiểm soát như bằng chứng độc lập**.

## 8. BuildKit secrets: cấp credential cho một bước, không đóng gói vào image

Khi build cần đọc private package, gọi API nội bộ hoặc lấy private Git repository, **đừng chuyển token bằng `ARG`/`ENV` rồi `RUN echo "$TOKEN"`**, cũng đừng `COPY .npmrc` hay private key vào image để xóa ở layer sau.

### 8.1. Cách rò secret thường gặp

```dockerfile
# MẪU SAI: secret có thể lộ qua history/provenance/layer/logs.
ARG PRIVATE_TOKEN
RUN export TOKEN="$PRIVATE_TOKEN" && some-command

# MẪU SAI: ghi vào một layer, xóa ở layer khác không xóa bytes layer cũ.
COPY credentials.txt /tmp/credentials.txt
RUN do-something /tmp/credentials.txt
RUN rm /tmp/credentials.txt
```

`ARG` không phải kênh truyền bí mật. Docker Build có thể ghi build arguments trong history hoặc **provenance mode=max** (và các metadata khác tùy exporter); một khi token đã lộ, **phải revoke/rotate** và thay artifacts/cache có thể chứa nó, không chỉ sửa Dockerfile.

### 8.2. Cách phù hợp với `RUN --mount=type=secret`

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

# Secret chỉ được mount trong RUN tương ứng, không copy vào output.
RUN --mount=type=secret,id=private_token,required=true \
    sh -eu -c 'test -s /run/secrets/private_token && echo "Secret is mounted"'

CMD ["sh"]
```

Gọi Buildx:

```bash
# Trên máy có biến PRIVATE_TOKEN của môi trường được cấp tin cậy:
docker buildx build \
  --secret id=private_token,env=PRIVATE_TOKEN \
  -t my-lab-image:secret-demo \
  --load .
```

`PRIVATE_TOKEN` là **tên biến** chứ không phải giá trị token. Không đưa secret vào command-line argument dạng `--build-arg PRIVATE_TOKEN=...`; process listings/logs của runner có thể tiết lộ.

**Ranh giới:** BuildKit secret mount không được đưa **tự động** vào image/layer/cache; nhưng `RUN` nhận secret **có thể chủ ý hoặc do lỗi viết code mà in nó ra log, copy vào output, truyền qua network hoặc ghi vào file được commit**. Vì vậy secret mount là một **cơ chế cấp phát tạm**, không phải bảo đảm rằng builder/build step không thể làm lộ secret.

### 8.3. Secret file, SSH mount và remote Git authentication

| Trường hợp | Cơ chế đúng | Lưu ý |
| --- | --- | --- |
| Token đọc API/package private cho một `RUN` | `--secret id=...` + `RUN --mount=type=secret` | Quản lý lifetime/logs và quyền tối thiểu |
| SSH agent dùng lấy private Git submodule/repo | `--ssh` và `RUN --mount=type=ssh` | Không copy SSH private key vào image; xác thực host keys |
| Private remote Git **build context** | BuildKit pre-flight `GIT_AUTH_TOKEN`/`GIT_AUTH_HEADER` theo docs | Credential dùng để fetch context, khác secret tiêu thụ trong `RUN` |
| Registry push | `docker login --password-stdin` / OIDC tích hợp provider | Chỉ job trusted publish; credential không nằm trong Dockerfile |
| Application runtime secret | Secret manager, Compose/K8s secrets hoặc runtime injection | Build-time secret **không phải runtime secret** |

**Ví dụ SSH mount (chỉ chạy khi bạn thật sự có SSH agent và repository được phép):**

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN apk add --no-cache openssh-client git
RUN --mount=type=ssh \
    git clone git@your-approved-git-server:team/private-repo.git /tmp/private-repo
```

Khi build, phải cấp SSH agent: `docker buildx build --ssh default .`. File ví dụ có placeholder server, **không nên thực thi nguyên văn**; pin revision của repo/private dependency, xác thực `known_hosts` thay vì tắt host key checking và không đưa nguyên private source vào final image nếu không cần.

### 8.4. Secret trong cache key

BuildKit không đưa **giá trị secret** vào cache checksum theo cách thông thường. Nếu token được rotate mà lệnh `RUN` không đổi, một cached build step có thể được dùng lại; đây không phải bằng chứng token mới đã được kiểm thử. Khi output của bước build **phụ thuộc nội dung secret**, cần thiết kế cache invalidation/no-cache hợp lý; không dùng secret làm `ARG` để ép cache invalidation.

## 9. Máy thực hiện bản dựng là vùng đặc quyền quan trọng

**Build job thực thi code.** `RUN` trong Dockerfile, package install hooks, compiler plugins, unit/integration tests và CI shell scripts có thể có tác dụng phụ trên builder, network hoặc hệ thống bên ngoài.

### 9.1. Những gì build runner thường nắm

- Source repository đã checkout, kể cả private code.
- Workspace, environment variables, service-account tokens, registry credentials.
- Docker/BuildKit socket, quyền tạo containers/builds.
- Network route tới registry, package index, service nội bộ.
- CI cache và artifact upload/download permissions.
- Signing credentials hoặc OIDC capability để xin identity token.
- Ephemeral disk, filesystem mounts, log output, daemon/image/cache store.

Một script trong PR có thể chỉ cần chạy ở **build stage hoặc test step** để lộ token, không cần tồn tại trong final image. Phân tách **quyền chạy code không đáng tin** khỏi **quyền tạo release và đọc secret** là thiết kế cốt lõi.

### 9.2. Rootful Docker socket không phải một quyền nhỏ

Trên Linux rootful Docker, điều khiển `/var/run/docker.sock` thường tương đương đặc quyền host cao vì client có thể yêu cầu daemon tạo privileged containers/mount host paths. Một runner tự-host chạy untrusted PR mà có quyền Docker socket **không được coi là sandbox an toàn chỉ vì build nằm “trong container”**.

Docker Rootless giảm đặc quyền của daemon với host, nhưng **không tự tách các jobs cùng user/daemon**, không làm dependency không đáng tin trở thành đáng tin, và không ngăn đọc data/secrets mà user đó truy cập được.

### 9.3. Nguyên tắc runner/builder isolation

1. Ưu tiên **ephemeral VM/runner** được tạo mới và hủy sau job; không giữ workspace/daemon state giữa các trust zones.
2. Không để **PR từ fork** chạy trên self-hosted runner lâu dài có mạng nội bộ, registry token hoặc deploy secrets.
3. Tách builder cho **untrusted validation** với builder cho **trusted release**; không tái sử dụng đồng nhất cache, credential store hoặc signing identity.
4. Cấp token ngắn hạn, quyền tối thiểu; phát hành qua job có approval/đúng branch, ưu tiên federated identity/OIDC khi provider hỗ trợ.
5. Patch runner OS, Docker Engine, BuildKit, package managers và build toolchain; giảm packages mặc định và egress.
6. Kiểm soát ai được sửa runner image, startup scripts, CI workflow và artifact stores.
7. Log builder identity, OS/tool versions, workflow run/job ID, source revision, digest output và audit trail mà không ghi secrets.
8. Giới hạn CPU/RAM/PIDs/timeouts và tách workspace để job lỗi/mã độc không làm cạn tài nguyên chung.

**Ephemeral runner giảm nguy cơ tồn tại lâu dài và rò giữa jobs nhưng không ngăn mã độc đọc secret đang có trong chính job.** Vì vậy jobs untrusted **không nên được cấp** privileged credentials ngay từ đầu.

## 10. CI workflow: phân tách nhánh, danh tính và khả năng phát hành

### 10.1. Hai loại job có trust khác nhau

| Job | Source | Credentials | Runner/cache | Được publish? |
| --- | --- | --- | --- | --- |
| PR validation | Code/lockfile từ pull request, **untrusted** | Read-only/không có deploy/signing secrets | Isolated, ephemeral, cache không ghi vào trusted cache | **Không** |
| Release từ protected branch | Commit đã merge/approved | Token/OIDC vừa đủ push/attest/sign | Trusted builder; protected outputs và cache | Có, khi policy pass |

Một source PR không đáng tin không trở nên trusted chỉ vì reviewer vừa mở giao diện PR; phải có cơ chế merge/review theo policy và build lại artifact **từ trusted commit** trước publish. Không promote bừa một image do untrusted PR build và gắn tag production.

### 10.2. Cấp quyền GITHUB_TOKEN có chủ đích

Ví dụ **minh họa ý định quyền**, không phải workflow release hoàn chỉnh:

```yaml
# .github/workflows/validate.yml — minh họa cấu trúc security.
name: validate

on:
  pull_request:

permissions:
  contents: read

jobs:
  check:
    runs-on: ubuntu-24.04
    steps:
      # Cần thay bằng full 40-character commit SHA đã xác minh.
      # uses: actions/checkout@<VERIFIED_FULL_COMMIT_SHA>
      - name: No-secret PR validation placeholder
        run: |
          echo "Use an isolated runner to validate untrusted source."
```

File trên **chỉ minh họa policy**, chưa checkout/build source; muốn dùng CI thật phải thêm checkout action được pin **full commit SHA xác minh** và các bước validation, không copy `@<...>` làm revision. Hosted runner image cũng được cập nhật theo thời gian; phải ghi nhận/tool-version và kiểm thử khi nền tảng thay đổi.

Trong trusted release job, sử dụng:

- Trigger từ protected branch/tag hoặc release workflow có approval theo policy.
- `permissions` tối thiểu; `contents: read`, `packages: write` hoặc `id-token: write` **chỉ nếu bước thực sự cần** và provider/registry đã được cấu hình.
- Token scoped theo registry/repository và thời gian ngắn; ưu tiên OIDC đổi lấy token ngắn hạn, không dùng PAT dài hạn nếu có lựa chọn tốt hơn.
- Không đưa secrets vào bước chạy từ PR chưa trusted, không in chúng ra log/CLI args/attestation.
- Ký/attest **chính digest** của artifact release sau khi build/push; lưu run ID, commit SHA và builder identity.

### 10.3. Pin third-party CI actions, không chỉ Docker dependencies

```yaml
# BẤT BIẾN CÓ KIỂM TRA:
# uses: vendor/action@<VERIFIED_40_CHARACTER_COMMIT_SHA>

# RỦI RO TAG TRÔI (chỉ minh họa, không là khuyến nghị):
# uses: vendor/action@v1
```

Chỉ full commit SHA của action từ **repo tác giả đã xác minh** có độ ổn định mã cao hơn tag được sửa. GitHub có chính sách giới hạn/ghim actions ở repo/org/enterprise; cần đưa workflow update vào review và cập nhật SHA khi có bản vá. **SHA pin không loại bỏ lỗ hổng đã tồn tại trong commit**.

### 10.4. Không truyền dữ liệu PR vào shell như code

Nguy hiểm khi người viết workflow lấy title/body/branch name từ PR, nhúng trực tiếp vào `run` rồi shell diễn giải ký tự đặc biệt. Cách tốt hơn là truyền qua **environment/argument có quoting** và kiểm tra dữ liệu được phép; tránh dựng shell command từ chuỗi do người dùng kiểm soát. Với workflow privileged, tách việc xử lý metadata khỏi việc thực thi source.

### 10.5. Sự khác nhau giữa GitHub-hosted và self-hosted

GitHub-hosted runner thông thường cung cấp môi trường job được cấp phát mới theo platform, giảm persistence so với self-hosted runner lâu dài. **Không suy ra GitHub-hosted có thể an toàn khi trao mọi secret cho untrusted code**: mọi step trong cùng job có thể chịu ảnh hưởng từ code được chạy trong job, và artifact/cache/network outbound vẫn cần kiểm soát.

Self-hosted runner có thể giữ state, credential, socket và network trust của tổ chức giữa jobs; phải bảo đảm ephemeral runner hoặc cơ chế isolation có thể chứng minh, access segmentation, cleanup và patching trước khi nhận workloads không đáng tin. Runner OS user non-root không đủ nếu có quyền rootful Docker socket.

## 11. Cache, artifacts và đầu vào gián tiếp

BuildKit cache giúp tiết kiệm thời gian nhưng **cache không nên vượt ranh giới tin cậy một cách mặc định**. Một cache được ghi bởi PR/branch không đáng tin có thể chứa nội dung không đúng kỳ vọng; trusted release job không nên **cho phép untrusted writer ảnh hưởng đến output** qua cùng một namespace cache mà không có kiểm soát.

### 11.1. Các loại cache khác nhau

| Loại | Nơi thường chứa | Rủi ro đặc trưng |
| --- | --- | --- |
| BuildKit local cache | Builder daemon state | Dữ liệu/job khác cùng builder, giữ lại workspace/binary |
| BuildKit cache mount `type=cache` | Directory dùng lại qua steps/builds | Package manager downloads/compiled outputs bị thay |
| Registry cache `cache-to=type=registry` | OCI registry hoặc cache repo | Quyền write/tag mutation/trust của người import |
| CI cache (GitHub Actions, GitLab...) | Platform cache keys/scopes | Cache poisoning/cross-branch reuse |
| Source/build artifacts `upload/download` | Artifact store | Job A có thể đưa binary cho release job B nếu trust policy kém |

### 11.2. Quy tắc cache cho PR và release

- **PR untrusted:** có thể dùng cache read-only hoặc cache riêng theo PR theo security policy, không được ghi đè cache trusted release.
- **Trusted release:** lấy cache từ nguồn đã quản lý, build với source/lockfile đã review, xác thực đầu ra; không coi cache là nguồn code đáng tin mặc định.
- **Cross-project:** dùng namespaces/scopes khác nhau; không chia sẻ cache chứa artifacts nhạy cảm hoặc secret material.
- **Cache invalidation:** định nghĩa chính sách khi toolchain/dependencies/secret access thay đổi; tránh stale output trôi vào image.
- **Đầu ra build:** verify digest/test/sign trước publish; cache hit không phải bằng chứng code đã được review.

### 11.3. Cách khai báo BuildKit cache backend

```bash
# CÚ PHÁP THAM KHẢO; cần cache registry được cấp quyền riêng.
docker buildx build \
  --cache-from type=registry,ref=REGISTRY/TEAM/APP:buildcache \
  --cache-to type=registry,ref=REGISTRY/TEAM/APP:buildcache,mode=max \
  -t REGISTRY/TEAM/APP:VERSION .
```

`REGISTRY/TEAM/APP` và `VERSION` là placeholders, không phải điểm đến được phép push. Cần kiểm tra Buildx builder driver/image store hỗ trợ cache backend tương ứng. **Không cấp quyền `cache-to` ghi cùng ref cho jobs untrusted và trusted**.

### 11.4. Secret không nên đi vào cache

BuildKit secret mount tồn tại ở một bước `RUN` và không tự trở thành cache artifact. Nhưng build command/script có thể ghi lại secret hoặc dữ liệu nhạy cảm vào **file output/cache mount**, và `cache-to` có thể xuất layer/material chứa bytes đó. Không bật cache export cho những bước nhạy cảm trước khi review nội dung, xác minh Dockerfile/installer không ghi bí mật và tách network/quyền phù hợp.

### 11.5. Bảo vệ artifact được tải từ job khác

Nếu pipeline có `build job → test job → release job`, phải ràng buộc artifact với **workflow run, commit và digest**, và xác định ai được upload/download. Tránh việc untrusted PR có thể ghi một file cùng tên với release artifact rồi trusted job lấy nhầm. Với release quan trọng, nên build lại hoặc kiểm chứng attestation/signature từ trusted builder, không chỉ dựa vào tên file `app.tar.gz`.

## 12. Builder network, downloads và quyền được cấp

Một build step có thể gửi HTTP request ra Internet hoặc nội bộ. Network access cần cho package repositories, nhưng cũng tạo đường **exfiltration** khi dependency script bị kiểm soát.

### 12.1. Network egress và policy

- Giới hạn outbound đến registries/mirrors/dependency servers tin cậy khi khả thi.
- Không cấp route trực tiếp từ untrusted PR runner vào production VPC/database, metadata services hoặc secret management endpoint.
- Tách token read package với token publish image; không đưa toàn bộ cloud credentials vào container build.
- Dùng TLS validation/CA trust hợp lệ; không lạm dụng `--insecure`, `curl -k`, `git config http.sslVerify false`.
- Giới hạn timeout, băng thông và số kết nối để giảm DoS; theo dõi destinations bất thường.
- Với private registry, dùng OIDC/credential helper/token ngắn hạn ở tầng build/CI, tránh copy `~/.docker/config.json` vào build context.

**Không nên mặc định cắt toàn bộ network của build** nếu project thật cần tải dependencies; thay vào đó thiết kế phép build có offline cache/mirror rõ, giai đoạn nào được dùng mạng, giai đoạn nào không và phương án verify artifacts.

### 12.2. Tải binary bên ngoài

Một script:

```bash
# CHỈ MINH HỌA BƯỚC VERIFY, không có URL hoặc checksum thật.
sha256sum -c artifact.sha256
```

cho biết file khớp hash được cung cấp trong `artifact.sha256`, **không chứng minh nguồn của hash đáng tin**. Với release artifact, đánh giá chữ ký số, trust root, certificate transparency/provenance và policy maintainer/issuer; không tự tin vào một file checksum tải từ cùng nguồn bị thay.

### 12.3. Build offline/restricted có đánh đổi

Build offline với vendored dependencies có thể tăng tính tái lập và giảm exfiltration, nhưng cũng có nguy cơ **đóng băng dependency cũ**. Cần lịch cập nhật, scan và quy trình import artifact được xác minh trước khi chuyển vào môi trường build hạn chế mạng.

## 13. SBOM, provenance, chữ ký: các bằng chứng khác nhau

Sau khi kiểm soát source/deps/builder, cần cung cấp **bằng chứng cho người triển khai**:

- **SBOM (Software Bill of Materials):** danh sách components/packages theo phạm vi quét, thường ở SPDX/CycloneDX.
- **Provenance:** mô tả nguồn/commit, builder, build inputs/process và artifact subject theo schema (ví dụ in-toto/SLSA).
- **Signature/identity attestation:** cơ chế xác minh ai đã ký hoặc hệ thống tin cậy nào tạo ra chứng cứ, dựa trên key/certificate/issuer policy.
- **Image digest:** danh tính nội dung của OCI image/index/manifest; gắn những bằng chứng kia với đúng digest.
- **Scan/test reports:** kết quả kiểm tra CVE, license, policy, functional tests; là bằng chứng riêng, không tự thay thế SBOM/provenance.

### 13.1. Docker BuildKit/Buildx attestations

Docker BuildKit hỗ trợ tạo **SBOM/provenance attestations**. Ví dụ cú pháp:

```bash
# Chỉ làm khi registry đã được phê duyệt và có credentials thích hợp.
# Không thực hiện trên namespace thực nếu chưa có quyền publish.
docker buildx build \
  --sbom=true \
  --provenance=mode=min \
  --push \
  -t REGISTRY/TEAM/APP:VERSION .
```

`--sbom` yêu cầu attestation về components; `--provenance` yêu cầu build provenance. Trong nhiều cấu hình BuildKit, provenance **mode=min** có thể được tạo mặc định; đừng chỉ dựa vào defaults khi pipeline cần policy/attestation cụ thể.

**Lưu ý kỹ thuật:** attestations được gắn vào image index/manifest. **Classic Docker image store** không giữ mọi loại attestation như containerd image store; `--load` local có thể làm mất metadata cần kiểm chứng, còn `--push` lên registry hỗ trợ OCI artifacts thường là đường phù hợp khi cần lưu attestations. Cần kiểm tra builder/exporter/registry thực tế.

### 13.2. `mode=min` và `mode=max` khác nhau về rò dữ liệu

**Mode min** tập trung metadata tối thiểu của build; **mode max** có thêm Dockerfile/LLB, build arguments và chi tiết khác. **Build arguments có thể xuất hiện trong provenance mode=max**. Nếu từng truyền token bằng `ARG`, artifact provenance có thể làm lộ secret ra ngoài.

Với pipeline bảo mật, **không “tắt provenance để giấu bí mật”** là biện pháp gốc. Phải **ngừng dùng ARG/ENV để truyền secret, rotate token và dùng BuildKit secret mounts**, sau đó mới cân nhắc mức metadata phù hợp với tổ chức.

### 13.3. SBOM chưa chắc bao phủ build-time dependencies

SBOM của **final image** có thể không thấy compiler/plugin/libraries chỉ tồn tại ở **build stage** của multi-stage Dockerfile. Nếu mục tiêu là bảo vệ cả build process, cần xem khả năng scan build stages/build context và bổ sung SBOM cho build dependencies theo docs BuildKit/toolchain.

### 13.4. Không đồng nhất tạo attestation với kiểm chứng attestation

Một attestation được build tool sinh ra có thể chỉ là **metadata tự khai** nếu chưa được gắn với **identity/builder đáng tin, artifact digest và chính sách verification**. Hệ thống deployment phải kiểm tra:

1. **Subject digest** khớp chính image được định deploy, đúng platform khi cần.
2. **Signer/issuer/builder identity** thuộc allowlist được tin.
3. **Source repository + commit** thuộc nhánh/release policy đã phê duyệt.
4. **Build invocation/workflow** tương ứng approved definition; không phải runner/job lạ.
5. **Dependencies/materials** và scan findings đáp ứng policy.
6. **Attestation signature/chain/trust root** hợp lệ, không hết hạn/bị thu hồi theo cơ chế ứng dụng.
7. Có **quy tắc từ chối** khi thiếu/không verify được evidence, không chỉ hiển thị cảnh báo rồi deploy.

### 13.5. SLSA: không tự tuyên bố đạt cấp chỉ vì có flag

SLSA là khung để đánh giá **độ tin cậy của quy trình build và provenance**, không đơn thuần là một file định dạng. Việc Buildx tạo `--provenance` **không tự chứng minh CI/build platform đạt một cấp SLSA cụ thể**; các cấp/track cần đáp ứng điều kiện về tính bất biến và bảo vệ môi trường build, provenance generation, isolation và verification theo phiên bản đặc tả.

Nếu báo cáo “SLSA compliant”, cần nêu **phiên bản đặc tả, track, level, platform, evidence và phạm vi**. Tránh tự gắn nhãn “SLSA 3” chỉ vì pipeline có `sbom=true`.

## 14. Từ image build tới phát hành: ràng buộc digest và identity

Pipeline release tin cậy nên tạo một record có:

```text
repository_id          = organization/project (được xác minh)
source_commit          = <full commit SHA>
workflow_revision      = <commit SHA workflow/reusable workflow>
build_runner_identity  = <trusted CI/runner/builder identity>
toolchain_versions     = Docker/Buildx/BuildKit/compiler/package manager
material_digests       = base image/dependencies mà policy yêu cầu
image_digest           = sha256:<content digest>
sbom/provenance        = attestation subjects gắn với image_digest
signature_identity     = <issuer/subject/key identity according to policy>
approval/run_id        = <protected branch, reviewer, CI run>
```

Các giá trị `<...>` là schema minh họa. **Không viết token/access key vào record.** Tránh chỉ lưu image tag vì tag mutable: artifact được triển khai nên được tham chiếu/ghi nhận bằng digest, và mỗi lần update digest là một thay đổi có thể review.

### 14.1. Quy trình release không trao quyền cho PR

```mermaid
flowchart TD
    PR["Untrusted PR"] --> VALID["Isolated check / build/test<br/>read-only token; no release secrets"]
    VALID --> REVIEW{"Review + branch rules pass?"}
    REVIEW -->|No| REJECT["Reject / revise"]
    REVIEW -->|Yes| MERGE["Merge trusted commit"]
    MERGE --> REL["Trusted release job<br/>short-lived credentials"]
    REL --> VERIFY["Verify deps, scan, tests<br/>SBOM + provenance"]
    VERIFY --> GATE{"Policy satisfied?"}
    GATE -->|No| BLOCK["Block publish/deploy"]
    GATE -->|Yes| PUBLISH["Publish digest + attestations"]
    PUBLISH --> ADMIT["Verify signer, source, builder<br/>digest at deploy"]
```

**Không** coi kết quả test của PR là artifact release cuối cùng. Khi trusted commit mới được merge, thực hiện build/publish ở môi trường có quyền và attestation tương ứng; kiểm tra nó thực sự dùng **đúng source revision**.

## 15. Chuẩn bị lab: một image tối giản, không token thật

Các lab tiếp theo dùng **Python standard library**, không cài package bên thứ ba lúc build để cô lập chủ đề build context, builder và secrets. Một lab npm riêng ở cuối là **tùy chọn** nếu máy đã có Node/npm. Không sử dụng registry production, cloud credentials hoặc Docker socket mount bên trong container.

**Điều kiện:** Docker Engine chạy Linux containers, Docker CLI có Buildx/BuildKit, quyền tải image `python:3.13-alpine` và `alpine:3.23`, và quyền xây/chạy container thử nghiệm. Khi sử dụng remote builder, hiểu rõ source context/secrets từ máy gọi CLI có thể được gửi tới builder ở nơi khác. Nếu đang dùng Docker daemon dùng chung, phải được phép tạo image local và chọn tag không xung đột.

Cây thư mục:

```text
sc006-chain-lab/
├── .dockerignore
├── Dockerfile
├── Dockerfile.secret
├── lab-secret.txt             # CHỈ là chuỗi giả, không phải credential
└── src/
    └── app.py
```

Tạo thư mục (Bash/POSIX shell):

```bash
mkdir -p sc006-chain-lab/src
cd sc006-chain-lab
docker context show
docker version
docker buildx version
```

**Không chạy lab trực tiếp ở root của repo có dữ liệu thật.** Lệnh tạo file/`docker build` bên dưới chỉ dành cho thư mục lab riêng. Trên Windows PowerShell, tạo file bằng editor; cú pháp `docker buildx` tương tự, nhưng `mkdir`/`printf`/`sha256sum` có thể cần chuyển đổi.

### 15.1. File `src/app.py`

```python
import hashlib
import os
from pathlib import Path


source = Path(__file__).read_bytes()
print("status=ok")
print("uid=", os.getuid())
print("source_sha256=", hashlib.sha256(source).hexdigest())
```

Chương trình chỉ tính SHA256 của **chính file source được đóng vào image** để người học so sánh bytes ở source và container. Đây **không phải xác thực chữ ký**: SHA256 tự tính trên mã độc vẫn là một hash hợp lệ.

### 15.2. File `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

WORKDIR /app

# Copy đúng file cần thiết thay vì toàn bộ context.
COPY src/app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001

CMD ["python", "/app/app.py"]
```

**Điểm tốt:** Dockerfile không cần package index, không truy xuất token, không dùng `curl | sh`, không chạy mặc định dưới UID 0, và chỉ copy source bắt buộc. **Điểm chưa bảo đảm production:** base image hiện mới pin tag, chưa pin digest; image không có scan/provenance/signature verification, build runner vẫn cần được tin cậy.

### 15.3. File `.dockerignore`

```dockerignore
.git
.env
.env.*
lab-secret.txt
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/.ssh
**/.aws
node_modules
.venv
__pycache__
dist
build
coverage
*.log
```

File `lab-secret.txt` sẽ bị loại khỏi **build context** thông thường, nhưng vẫn có thể được cấp **tường minh** qua `--secret src=...` ở Lab 3. Việc ignore một file không xóa nó khỏi host, Git history hoặc mọi log; mục đích là giảm nguy cơ đưa file vào context qua `COPY` hoặc bind mounts.

### 15.4. File `Dockerfile.secret`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

# Bắt buộc cung cấp secret trong đúng RUN step.
# Không in hoặc copy giá trị secret.
RUN --mount=type=secret,id=probe,required=true \
    sh -eu -c 'test -s /run/secrets/probe && echo "secret-mounted-during-build"'

CMD ["sh", "-ec", "test ! -e /run/secrets/probe && echo secret-absent-at-runtime"]
```

Ví dụ dùng `RUN --mount=type=secret` đúng để chứng minh mount chỉ tạm trong build step; file giả sẽ không được copy vào image. Lab không kiểm chứng một secret thực khỏi mã ác ý: **builder và lệnh RUN được cấp secret vẫn đủ khả năng đọc/tiết lộ nó**.

### 15.5. Tạo dummy token, không tạo credential thật

```bash
printf 'this-is-only-fake-lab-data\n' > lab-secret.txt
```

Chuỗi này chỉ để kiểm tra rằng mount có nội dung. Không đặt PAT/SSH key thực vào folder lab. Nếu có Git repository bao quanh thư mục này, bảo đảm file bí mật không bị commit; `.dockerignore` **không thay thế `.gitignore`**.

## 16. Lab 1 — Kiểm kê source, context và image tạo ra

### Bước 1. Kiểm tra toolchain và file đầu vào

```bash
docker context show
docker buildx version
docker buildx ls

sha256sum src/app.py
```

`sha256sum` là công cụ hệ điều hành trên Linux; nếu không có, dùng PowerShell `Get-FileHash` hoặc Python standard library để băm file. Record source hash giúp so với output image **trong phạm vi lab**, nhưng không thay thế commit identity.

### Bước 2. Build local, không push

```bash
docker buildx build \
  --progress=plain \
  --load \
  -t sc006-chain-app:lab \
  -f Dockerfile .
```

`--load` nạp image vào local Docker image store của daemon mà CLI đang sử dụng. **Không có `--push`**, nên lab không upload image lên registry. Image vẫn có thể được build bởi một BuildKit builder remote tùy context/builder; nếu source là bí mật, phải đánh giá builder trước khi dùng.

### Bước 3. Kiểm tra artifact và process user

```bash
docker image inspect sc006-chain-app:lab \
  --format 'image_id={{.Id}} user={{.Config.User}}'

docker run --rm sc006-chain-app:lab
docker history --no-trunc sc006-chain-app:lab
```

**Kỳ vọng:** chương trình in `status=ok`, UID 10001 và `source_sha256` khớp hash của `src/app.py` trên host. `docker history` hiển thị metadata các lệnh/layers; không có layer `COPY lab-secret.txt`.

**Không suy diễn vượt dữ liệu:** image ID trong local Docker store **không đồng nghĩa release manifest digest trong registry**, đặc biệt với multi-platform image. `docker history` là một công cụ xem nhanh chứ **không đủ để chứng minh mọi layer/file hoàn toàn không có secret**. Với image production cần thêm tooling kiểm tra layers, secret scanning và policy.

### Bước 4. Xác minh không vô tình đóng cả context

Dockerfile dùng `COPY src/app.py`, nên dù một số file khác có trong context, image không được phép tự copy chúng nếu không có `COPY`/`ADD`/build instructions khác. Đây là lớp bảo vệ **riêng với `.dockerignore`**.

Nếu người học đổi Dockerfile thành `COPY . .`, rủi ro tăng vì nhiều file được đưa vào image; không cần thử copy secret thật để học bài. Đối chiếu Git diff/Dockerfile và `.dockerignore` là phép kiểm tra dễ áp dụng trong PR.

### Bước 5. So sánh tag và digest

```bash
docker image inspect sc006-chain-app:lab \
  --format '{{json .RepoTags}}'

docker image inspect sc006-chain-app:lab \
  --format '{{json .RepoDigests}}'
```

Vì image `sc006-chain-app:lab` chỉ được build local và chưa push, `RepoDigests` có thể trống. **Đừng giả định một `RepoDigest` đã có là bằng chứng signature/attestation hợp lệ.** Trong release, phải lưu digest **của artifact đã đẩy lên registry** và kiểm chứng metadata cho chính digest đó.

### Câu hỏi sau lab

Vì sao cùng source hash chưa đủ khẳng định hai images có bytes giống nhau? Vì **base image, build toolchain, timestamps, file metadata, OS packages, môi trường và output formatting** cũng có thể ảnh hưởng. Tính tái lập đòi quản lý **toàn bộ materials và môi trường**, không chỉ một file.

## 17. Lab 2 — Giải thích đúng ranh giới `.dockerignore`

Đọc ba dòng quan trọng:

```dockerignore
.env
lab-secret.txt
**/*.pem
```

Khi build theo `Dockerfile` của lab:

1. `.dockerignore` yêu cầu loại những file khớp pattern khỏi **context thông thường**.
2. `COPY src/app.py` chỉ lấy một file source.
3. `Dockerfile.secret` có thể được chọn bằng `-f` khi cần, nhưng **không được cấp secret bởi `.dockerignore`**.
4. File dummy `lab-secret.txt` nằm trên host, không bị xóa do ignore.

### Điều tra thay vì thử tiết lộ file

Bạn có thể dùng output `--progress=plain` để theo dõi build context transfer size, và review Dockerfile để tìm `COPY .`, `ADD` hoặc `RUN --mount=type=bind`. **Context transfer size nhỏ không chứng minh không có một secret nhỏ**; chỉ là tín hiệu bổ sung.

Nếu project có nhiều Dockerfiles:

```text
Dockerfile
.dockerignore
Dockerfile.release
Dockerfile.release.dockerignore
```

quy tắc Dockerfile-specific `.dockerignore` có thể ưu tiên theo Docker Docs. **Review cả file ignore cụ thể cho build release**, không chỉ root `.dockerignore`.

### Sai lầm thường gặp

“Chúng tôi có `.gitignore` nên Docker sẽ không gửi `.env` vào builder.” Đây là sai. `.gitignore` là quy tắc Git; Docker build dùng **`.dockerignore`** và phạm vi context riêng. Một file không tracked vẫn có thể có mặt trong local build context nếu không bị loại.

## 18. Lab 3 — Cấp fake token bằng BuildKit secret mount

### Bước 1. Build yêu cầu secret, nhưng chưa truyền

Với `Dockerfile.secret` có `required=true`, chạy:

```bash
# KỲ VỌNG THẤT BẠI: secret bắt buộc nhưng chưa được cấp.
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile.secret \
  -t sc006-secret-check:lab .
```

Nếu builder hỗ trợ syntax, BuildKit sẽ báo lỗi vì không có `probe` secret. Không sửa thành `required=false` để bỏ qua điều kiện với build phụ thuộc private package thật.

### Bước 2. Truyền fake token theo file source ngoài context

```bash
docker buildx build \
  --progress=plain \
  --secret id=probe,src=./lab-secret.txt \
  --load \
  -f Dockerfile.secret \
  -t sc006-secret-check:lab .
```

**Kỳ vọng:** log chỉ in `secret-mounted-during-build`, không in chuỗi fake token. Build thành công dù file `lab-secret.txt` bị `.dockerignore` loại khỏi context; đó là vì secret mount được cấp **tường minh từ CLI**, không phải một lệnh `COPY`.

### Bước 3. Secret mount không tồn tại trong runtime

```bash
docker run --rm sc006-secret-check:lab
docker history --no-trunc sc006-secret-check:lab
```

Chương trình in `secret-absent-at-runtime` vì `/run/secrets/probe` chỉ có trong bước `RUN` đã được mount tạm, không có trong image runtime. `history` không nên chứa **giá trị dummy secret**; nhưng việc không thấy trong `history` **không phải bằng chứng đầy đủ** rằng một Dockerfile/installer khác không thể ghi bí mật vào output.

### Bước 4. Rút ra bài học

- `--secret` là **đường cấp credential tạm**, không đưa secret vào Dockerfile `ARG/ENV`.
- `.dockerignore` bảo vệ **context thường**, không chặn một secret được truyền có chủ đích qua `--secret`.
- Builder và lệnh `RUN` vẫn có quyền đọc secret đã cấp; **không giao secret cho build job không đáng tin**.
- Nếu job cần secret để tải private deps, chạy job đó từ **trusted source** trên builder tin cậy.
- Secret mounts **không phải runtime secrets** của container được tạo sau này.

### Bước 5. Dọn image lab nếu cần

```bash
# Xem đúng tags trước khi quyết định dọn:
docker image inspect sc006-chain-app:lab --format '{{.Id}}'
docker image inspect sc006-secret-check:lab --format '{{.Id}}'

# OPTIONAL: chỉ xóa 2 image lab do bạn vừa tạo, không prune daemon:
# docker image rm sc006-chain-app:lab sc006-secret-check:lab
```

Không thực hiện dọn trên Docker context khác hoặc máy dùng chung nếu image tags này thuộc người khác; lúc build nên chọn namespace tag lab riêng khi có nguy cơ trùng tên.

## 19. Lab 4 — Lockfile và cài đặt có thể kiểm soát (tùy chọn)

Lab này dùng npm để quan sát `npm ci`, **không liên quan đến image Python ở Lab 1–3**. Chỉ thực hiện nếu máy đã có Node.js/npm và bạn được phép chạy chúng trong thư mục lab riêng. Nếu không có npm, đọc phân tích mà không cần cài thêm công cụ vào host.

### 19.1. Tạo project Node tối giản không có dependency ngoài

Trong thư mục **khác** với ứng dụng thực:

```text
sc006-npm-lock-lab/
└── package.json
```

Nội dung `package.json`:

```json
{
  "name": "sc006-npm-lock-lab",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "test": "node --version"
  },
  "dependencies": {}
}
```

**Lưu ý:** `package.json` ở trên là JSON hợp lệ và script `test` chỉ in phiên bản Node. Lab không phụ thuộc vào việc chạy script này; mục tiêu là quan sát lockfile và `npm ci`. Bạn có thể bỏ trường `scripts` nếu muốn tập trung hoàn toàn vào dependency resolution.

### 19.2. Sinh lockfile trong môi trường riêng

```bash
# Phải đang ở đúng folder sc006-npm-lock-lab.
npm --version
npm install --package-lock-only --ignore-scripts --no-audit
```

Từ đây file `package-lock.json` ghi lại phiên bản/workspace/dependency graph đã resolve. Với project không có external dependencies, ví dụ không đòi tải thư viện mới; tùy npm version, CLI vẫn có thể truy cập registry hoặc kiểm tra config, nên nếu môi trường không cho phép network hãy đọc kết quả/failure trước, không nới policy TLS.

### 19.3. Cài ở chế độ CI

```bash
npm ci --ignore-scripts --no-audit
```

Kỳ vọng lệnh thành công nếu `package.json` và lockfile hợp lệ, không tự thay `package-lock.json`. Nếu trên một project thật chúng không khớp, `npm ci` phải fail thay vì âm thầm regenerate lockfile.

**Tại sao `--ignore-scripts`?** Lab không cần lifecycle hooks, nên dùng flag để giảm việc chạy mã cài đặt khi minh họa. Production project có native modules/codegen có thể cần scripts; hãy đánh giá có chủ đích và không coi flag là biện pháp duy nhất chống malicious package.

### 19.4. Mẫu cho Dockerfile Node thực tế

Ví dụ cách chia layer để **cache khóa dependency trước khi copy source thay đổi thường xuyên**:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit

COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Đây chỉ là skeleton **chưa tự chạy được** nếu `src/server.js` không tồn tại; `node:24-alpine` là tag ví dụ, chưa pin digest. Với production, dùng `npm ci` flags tương ứng nhu cầu scripts/dev/prod dependencies, multi-stage, non-root user, image digest, scan và builder trust. **Copy lockfile trước `RUN npm ci` để dễ quản lý cache không đồng nghĩa dependencies đã an toàn**.

### 19.5. Gợi ý thảo luận

Một pull request vừa sửa `package-lock.json`, vừa thêm package mới và lệnh `postinstall` chạy `curl`. Pipeline `npm ci` vẫn thành công. Có nên cho publish ngay? **Không.** `npm ci` chỉ thực thi theo manifest/lockfile; người review vẫn phải kiểm tra nguồn/maintainer, scripts, thay đổi dependency tree và chính sách network/runner. Nếu PR untrusted được cấp deploy token, vấn đề nằm ở **phân tách quyền CI**, không ở cơ chế lockfile.

## 20. Lab 5 — Threat model một pipeline giả định trước khi cho phép publish

Không cần chạy lệnh hoặc tạo repo. Hãy đọc tình huống:

```text
Repository: team/catalog-api
PR từ fork: thay Dockerfile + package-lock.json + workflow
CI runner: self-hosted Linux, giữ workspace và docker.sock
Token: PAT ghi registry + cloud key trong environment
Build: docker buildx build --cache-from shared-registry-cache ...
Release: tag latest rồi docker push bằng chính job PR
```

### 20.1. Tìm ít nhất tám điểm yếu

| Dấu hiệu | Tầng bị tấn công | Tác động có thể xảy ra |
| --- | --- | --- |
| PR từ fork có thể sửa Dockerfile/CI scripts | Source/CI | Chạy mã chưa trusted |
| Runner self-hosted lâu dài | Builder | Persistent compromise và cross-job residue |
| Có quyền rootful Docker socket | Host/daemon | Quyền cao, mất isolation |
| PAT ghi registry được cấp cho PR | Secrets/release | Exfiltrate hoặc push image giả |
| Cloud key dài hạn trong environment | Credentials | Đọc/ghi tài nguyên vượt scope |
| Cache registry chung cho PR/release | Cache | Poisoning hoặc reuse không đúng trust zone |
| Không ghim nguồn/actions/commit đúng policy | Source/toolchain | Mutable/unreviewed input |
| Publish trực tiếp từ PR | Release | Bỏ qua review/trusted commit |
| Tag `latest` không gắn immutable digest | Artifact identity | Không biết chắc artifact triển khai |
| Không có attestation verification | Deployment | Không xác minh source/builder/signature |

### 20.2. Thiết kế lại tối thiểu

```mermaid
flowchart LR
    PR["PR from fork"] --> PRJOB["Ephemeral isolated runner<br/>read-only/no secrets<br/>separate cache"]
    PRJOB --> APPROVAL["Review + checks + protected merge"]
    APPROVAL --> COMMIT["Trusted commit"]
    COMMIT --> RELEASE["Trusted release builder<br/>short-lived scoped token"]
    RELEASE --> EVIDENCE["Digest + scan + SBOM + provenance"]
    EVIDENCE --> VERIFY["Verify identity/source/builder"]
    VERIFY --> DEPLOY["Release approved digest"]
```

**Yêu cầu thiết kế:**

1. Runner PR chỉ nhận code/tests với quyền đọc source và **không có secrets deploy/signing**.
2. Cache PR tách khỏi trusted cache (hoặc chỉ được phép đọc cache với trust policy).
3. CODEOWNERS/review cho Dockerfile, lockfile, workflow và release pipeline.
4. Release job build lại từ **commit merged/protected** trên môi trường tin cậy, không dùng artifact không xác minh từ PR.
5. Registry token ngắn hạn, scope tối thiểu; deploy/secrets không truyền sang source build không đáng tin.
6. Xuất SBOM/provenance và ký/attest digest nếu nền tảng hỗ trợ, rồi **verify trước deploy**.
7. Audit, retention, incident response và backup cho source/artifacts.

### 20.3. Kiểm tra quyền bằng câu hỏi, không bằng demo nguy hiểm

Thay vì yêu cầu thử leo quyền qua Docker socket, đặt câu hỏi: “Nếu mã PR chạy `sh` tùy ý, nó đọc được những biến nào? Có thể gọi Docker Engine API không? Có thể ghi vào cache/release registry không? Có thể truy cập mạng nội bộ nào? Sau job còn process/file nào ở runner không?”.

Nếu bất kỳ câu trả lời nào cho thấy untrusted job **có quyền quan trọng không cần thiết**, thiết kế isolation/permissions phải thay đổi trước khi publish.

## 21. Quy trình CI/CD tham chiếu theo giai đoạn

Một pipeline Docker an toàn nên chia checkpoint rõ:

| Giai đoạn | Đầu vào tin cậy | Gate tối thiểu | Đầu ra/bằng chứng |
| --- | --- | --- | --- |
| PR creation | Source/lockfile không tin cậy | Auth, policy branch, scan secret/linters | PR diff, checks |
| PR validation | Untrusted source trên isolated runner | Không secrets/push, test và scan code/deps | Test reports không trusted release |
| Review/merge | Reviewer + CODEOWNERS + protected branch | Approval/status checks | Commit SHA merged |
| Trusted checkout | Protected commit + workflow pinned | Repo/commit identity | Source revision record |
| Dependency resolution | Lockfiles và allowlisted registries | Checksums/signatures/index policy | Dependency inventory |
| Build | Isolated trusted BuildKit + minimal credentials | Không Docker socket lộ, secrets qua mount | Image digest, build logs |
| Scan/assess | Final image + build dependencies | CVE/license/secret/policy thresholds | Scan report, SBOM |
| Provenance/sign | Trusted build identity | Signed provenance, digest subject | Verifiable attestation |
| Publish | Trusted registry namespace | Scoped credential, immutable release policy | OCI digest/registry record |
| Deploy | Digest + verified attestations | Verify builder/source/approval/scan | Approved deployment |
| Operate | Inventory, observability, incident plan | Update/rotation/rollback | Audit trail, remediation records |

Không biến bảng thành “mọi bước pass là an toàn tuyệt đối”. Ví dụ dependency bị maintainer đầu độc chưa có CVE sẽ vượt qua một số vulnerability scanners; provenance có thể đúng nhưng source đã bị người có quyền hợp lệ sửa ác ý; signature hợp lệ có thể đi kèm khóa bị lộ. **Review + least privilege + isolation + verification** phải cùng tồn tại.

## 22. Sự cố supply chain: phát hiện, khoanh vùng và phục hồi

Khi phát hiện dependency độc hại, token build lộ hoặc runner bị xâm nhập, **không chỉ sửa Dockerfile rồi build lại trên cùng môi trường không đáng tin**. Bạn cần giả định **đầu vào, cache, artifacts và credentials** có thể đã bị tác động.

### 22.1. Triệu chứng ban đầu

- Lockfile/Dockerfile hoặc workflow xuất hiện commit không được phê duyệt.
- Một package mới tự chạy network request hoặc script lifecycle bất thường khi install.
- CI logs có access tới endpoint không thuộc allowlist hoặc xuất hiện output giống token.
- Builder cache/tag bị ghi bởi job không đáng tin, image digest thay đổi không rõ lý do.
- Registry có artifacts mới không tương ứng với release run/commit được cho phép.
- Provenance subject digest, source commit, builder identity hoặc signature không khớp policy.
- Runner báo process/container còn sót từ job cũ, Docker socket bị truy cập trái phép.
- Source release tag bị di chuyển, code review bị bypass, CI secret policy bị sửa.

Một dấu hiệu đơn lẻ không chứng minh compromise; cần **giữ bằng chứng** và lập timeline thay vì xóa toàn bộ cache/runner ngay khi chưa đánh giá điều tra.

### 22.2. Runbook tối thiểu

1. **Ngăn phát hành và triển khai mới** từ pipeline/registry path bị nghi ngờ, theo cơ chế approval của tổ chức.
2. **Giữ bằng chứng**: commit history/PR approval, CI run IDs/logs, builder image/version, artifact digests, SBOM/provenance/signatures, registry events, access logs và thời điểm thay đổi.
3. **Xác định phạm vi tin cậy bị ảnh hưởng**: source repo, workflow, build runner, dependency registry, image store, remote cache, signing credentials hay deployment.
4. **Thu hồi/rotate credentials** đã có thể lộ, bao gồm PAT, registry tokens, deploy keys, cloud keys; giới hạn quyền/chặn phiên đang hoạt động.
5. **Cô lập runner/builder nghi ngờ**, hạn chế network/token; không tái dùng node/cache/VM đó để tạo artifact trusted trước khi re-provision/điều tra.
6. **Truy vết mọi artifact có thể bị ảnh hưởng** qua source commit, dependency versions, build run, digest và thời điểm publish; đánh giá cả consumers đã pull/deploy chúng.
7. **Khôi phục source/workflow/dependencies về phiên bản đã xác minh**, có review độc lập; không dựa vào một tag mutable hoặc checksum chưa kiểm chứng.
8. **Build lại trên builder mới, sạch và được tin** với credentials ngắn hạn, lockfiles, verified materials, test/scan; tạo **digest mới + evidence mới**.
9. **Verify rồi promote** digest mới, rollback/remove deployment bị ảnh hưởng, theo dõi signs of compromise, xử lý revoked signatures/certificates theo cơ chế signer.
10. **Postmortem và hardening**: root cause, access changes, monitoring, incident drills, cache/runner isolation, CODEOWNERS và update cadence.

### 22.3. Ranh giới của việc “xóa cache”

Nếu đã có dấu hiệu cache poisoning, ngừng dùng cache nghi ngờ cho release và rebuild ở environment sạch. Nhưng **không xóa tất cả log/cache ngay lập tức** khi chúng còn là bằng chứng điều tra. Lưu snapshot/log theo chính sách phản ứng sự cố trước khi purge; không dùng `docker system prune` trên daemon chia sẻ như một biện pháp không có phạm vi.

### 22.4. Khi token bị lộ trong image hoặc provenance

Nếu token nằm trong `ARG`, `RUN echo`, `COPY` hoặc metadata/provenance public:

- **Revoke/rotate token ngay**, kiểm tra việc token đã bị dùng chưa.
- Xác định images/tags/digests/layers/cache exports/provenance chứa dữ liệu đó; **xóa tag không chắc loại bỏ mọi blob/replica/download**.
- Thay secret injection bằng BuildKit secret mounts, thu hẹp scope và không cấp token cho untrusted job.
- Rebuild từ source và builder sạch; xuất bản artifact mới và cho consumers cập nhật.
- Xem lịch sử truy cập registry/CI để đánh giá phạm vi lộ; tuân thủ quy trình thông báo nếu cần.

### 22.5. Khi dependency bị xâm nhập

Không chỉ khóa version độc hại rồi chờ CVE database cập nhật. Phải tìm **lần xuất hiện đầu tiên của package/version/hash trong các build** và xem script có thể đã thực thi trên runners nào, có credential/network nào; sau đó đánh giá images phát hành và dữ liệu/hosts chịu tác động. Một malicious `postinstall` có thể đã exfiltrate tokens **ngay trong job build**, dù package không tồn tại ở final image.

## 23. Thực hành vận hành: checklist theo ba tài sản

### 23.1. Nguồn mã và quy trình phê duyệt

- [ ] Protected branch và release tags có policy không bypass tùy tiện.
- [ ] Pull request cần review/status checks phù hợp, tách người tạo và người approve khi cần.
- [ ] `CODEOWNERS` hoặc approval đặc biệt cho Dockerfile, CI workflows, lockfiles, release/security configs.
- [ ] Nguồn mã build gắn **full commit SHA**, không chỉ branch/tag name.
- [ ] CI checkout thực sự trỏ đúng repository/ref đã phê duyệt; không tự build mã fork bằng token privileged.
- [ ] Có secret scanning và biện pháp xử lý khi phát hiện token trong Git history.
- [ ] Chính sách signed commits/tags/identity được hiểu đúng giới hạn, có quản lý keys và recovery.
- [ ] Build context tối thiểu; `.dockerignore` và Dockerfile-specific ignore files được review.
- [ ] Không có `COPY .env`, private keys, cloud credentials hoặc token vào image layers.
- [ ] Build scripts/external code generators được review như **mã thực thi trên builder**.

### 23.2. Dependencies và materials

- [ ] Direct và transitive dependencies được kiểm kê; lockfile commit và dùng frozen install đúng ecosystem.
- [ ] Base image có nhà phát hành đáng tin, pin digest khi phát hành; có lịch cập nhật digest/patch.
- [ ] Private package namespaces và registry/index policies giảm dependency confusion.
- [ ] Package mới/đổi maintainer/registry hoặc install scripts được review.
- [ ] Downloaded binaries có checksum/signature theo policy và trust root độc lập.
- [ ] Không dùng `curl -k`/tắt TLS hoặc `curl URL | sh` từ endpoint không được kiểm duyệt.
- [ ] Quét CVE/license/secrets, nhưng không coi scanner là giải pháp toàn bộ.
- [ ] Đánh giá tình trạng EOL, security advisories và exception có owner/expiry.
- [ ] Theo dõi build dependencies/compiler/toolchain, không chỉ final image packages.
- [ ] Chính sách cập nhật lockfile/digest có PR, test, approvals và rollback.

### 23.3. Runner, builder, cache và release

- [ ] Không chạy untrusted PR trên persistent privileged self-hosted runner.
- [ ] Docker socket/rootful daemon access không cấp cho app/job không đáng tin.
- [ ] Runner ephemeral/clean theo trust zone; workspace/artifact/cache store tách quyền.
- [ ] CI token mặc định read-only; publish chỉ từ trusted branch/job sau approval.
- [ ] OIDC hoặc scoped short-lived credentials khi provider hỗ trợ; không in secrets ra logs/args.
- [ ] BuildKit secret/SSH mounts được dùng thay `ARG`/`COPY` cho credentials.
- [ ] Cache namespace phân tách PR với release; không cho untrusted writer ghi cache trusted.
- [ ] Network egress hạn chế theo repositories/mirrors cần thiết; theo dõi hoạt động bất thường.
- [ ] Builder/BuildKit/Docker Engine/CI actions và runner image được patch/pin theo policy.
- [ ] Build ghi commit/run/builder/toolchain identity và image digest.
- [ ] SBOM/provenance/signature được tạo, lưu **và verify** theo trust policy trước deploy.
- [ ] Attestations không làm lộ secret qua build args (đặc biệt mode=max).
- [ ] Deployment dùng approved digest thay vì chỉ tag `latest`.
- [ ] Có kế hoạch revoke keys/tokens, cách ly builders, thu hồi affected artifacts và rebuild sạch.

### 23.4. “Gates” không nên tắt vì pipeline chậm

Nếu gate fail do dependency không có patch, provenance thiếu, token quá quyền hoặc registry lỗi, cần **triage và exception có người chịu trách nhiệm, phạm vi, lý do và hạn dùng**, không âm thầm set `continue-on-error: true` cho mọi kiểm tra bảo mật hoặc bỏ signer verification. Sự kiện phục hồi dịch vụ khẩn cấp có thể cần quy trình riêng, nhưng phải được audit.

## 24. Bảng xử lý lỗi và quyết định

| Triệu chứng | Giả thuyết | Kiểm tra có kiểm soát | Hướng xử lý |
| --- | --- | --- | --- |
| Build context gửi quá nhiều bytes | `.dockerignore` không đủ, source directory rộng | `docker buildx build --progress=plain`, review `COPY` và ignore patterns | Giảm context, bổ sung ignore và chỉ copy file cần |
| Token xuất hiện trong image history | `ARG`/`ENV` hoặc `RUN` in credentials | Review Dockerfile/history và logs trên môi trường được phép | Revoke token, dùng secret mount, rebuild clean |
| Token xuất hiện trong provenance public | `mode=max` ghi build arg | Kiểm tra attestation + Dockerfile/build args | Rotate, bỏ ARG secret, dùng mounts; thay artifacts |
| Build `required=true` báo thiếu secret | CI không cấp secret id hoặc sai source | CLI secret flag, permissions của job | Cấp secret qua kênh đúng cho trusted job |
| `.dockerignore` đã loại token nhưng `RUN` vẫn đọc được | Token được cấp tường minh qua `--secret` | Review flags và RUN mounts | Đúng cơ chế; review ai được cấp token |
| Image tag không trùng artifact kỳ vọng | Tag thay đổi hoặc multi-platform mismatch | Registry digest/index/manifest | Deploy bằng verified digest, lưu platform |
| `npm ci` thất bại do lock mismatch | Manifest/lockfile không đồng bộ | PR diff và package manager version | Regenerate lock có review, không tự sửa CI |
| `npm audit` sạch nhưng package độc hại | Chưa có advisory, typosquatting/compromise | Source/maintainer/install scripts/trust | Review/allowlist/isolation; không phụ thuộc scanner một mình |
| `pip --require-hashes` báo hash mismatch | Artifact/index/platform khác hoặc bị thay | URL/hash/lock source, trusted registry | Dừng build, xác minh, không bỏ hash tùy tiện |
| Private package bị resolve ở public registry | Scope/index policy sai | Package manager config, resolved URLs | Pin index/source, dùng namespace riêng |
| Base image thay đổi dù Dockerfile không đổi | Dùng mutable tag | Resolved manifest digest và build logs | Pin digest và update có kiểm soát |
| PR job truy cập release registry | Workflow token quá quyền, shared runner | Permissions/context/runner audit | Chặn publish, tách jobs và rotate credentials |
| CI self-hosted bị compromise | Job untrusted chạy trên shared privileged host | Runner telemetry, residual containers, access logs | Cô lập, giữ evidence, rebuild runner sạch |
| Trusted build đọc cache PR | Cache namespace/trust sai | `cache-from/cache-to`, platform cache policy | Tách caches, rebuild trusted không dùng cache nghi ngờ |
| `--sbom` có nhưng không thấy ở `docker image inspect` local | Exporter/image store không lưu attestations | Buildx driver, containerd store, registry index | Kiểm tra exporter/push và attestation retrieval |
| Provenance có source đúng nhưng builder lạ | Attestation không được policy verify | Signer/issuer/builder identity và workflow | Reject artifact, build trusted lại |
| Runtime image không có build tool packages trong SBOM | Chỉ scan final stage | SBOM scope, multi-stage Dockerfile | Quét thêm build contexts/stages |
| Build dùng token mới nhưng output không thay | Cache hit, secret không tham gia key | Cache diagnostics, build steps | Xác minh cần invalidate đúng step, không đưa secret vào ARG |
| Rootless builder được xem là “fully isolated” | Nhầm rootless với cross-job isolation | Users, socket access, shared cache/workspace | Tách jobs/daemon, không cấp secrets |
| CI task báo timeout khi quay về offline build | Thiếu dependencies đã được mirror | Network/proxy/cache inventory | Chuẩn bị verified offline repository, không tắt TLS |
| Registry đã bị push image lạ | Compromised release token/workflow | Registry audit, signatures, digests | Revoke credentials, block deploy, incident response |
| Commit/tag có chữ ký nhưng backdoor vẫn vào release | Người ký bị chiếm/quy trình review yếu | Approvals, key use, source diff | Root-cause, independent review, key rotation |

## 25. Đánh giá mức độ trưởng thành theo khả năng chứng minh

| Mức thực hành | Dấu hiệu | Khoảng trống vẫn còn |
| --- | --- | --- |
| Khởi đầu | Source có review thủ công, CI builds thành công | Không rõ deps/build runner/artifact identity |
| Có kiểm soát đầu vào | Protected branch, lockfiles, pinned base image | Builder/caches/secret boundary chưa đủ |
| CI có trust separation | PR isolated, release token scoped, secrets đúng chỗ | Artifact chưa có evidence end-to-end |
| Có evidence | SBOM/provenance/signature + immutable digest | Nếu không verify tại deploy, evidence chỉ để tham khảo |
| Có enforcement và ứng cứu | Admission policy verify provenance/identity/source, update/rotation/incident drills | Vẫn cần quản lý vulnerability mới, con người và nền tảng |

**Đây là bảng học thuật để thảo luận cải tiến**, không phải thang cấp chính thức của SLSA hay một chứng nhận. Đừng đánh đồng “đã tạo SBOM” với “đạt supply-chain assurance”.

## 26. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Bảo vệ source, dependencies và build runner khác nhau ở ranh giới tin cậy nào? Kể ít nhất một rủi ro cho mỗi phần.

**Câu 2.** Tại sao một image được ký hợp lệ vẫn có thể chứa mã độc?

**Câu 3.** Ngoài `src/`, nêu ít nhất năm loại file có thể làm thay đổi kết quả hoặc đặc quyền build.

**Câu 4.** Vì sao workflow CI và `Dockerfile` nên có review/CODEOWNERS tương tự application source?

**Câu 5.** Một PR từ fork có thể sửa Dockerfile. Có nên cho PR job chạy trên self-hosted runner lâu dài với Docker socket và release token không?

**Câu 6.** Vì sao `pull_request_target` kết hợp checkout/run untrusted PR code cùng secrets là mẫu rủi ro?

**Câu 7.** `git rev-parse HEAD` và branch name `main` cung cấp loại bằng chứng nào? Thứ nào giúp định danh source chính xác hơn?

**Câu 8.** `.gitignore` có thay thế `.dockerignore` khi `docker buildx build .` không?

**Câu 9.** Nếu `.dockerignore` có `.env`, có thể khẳng định secret đó chưa bao giờ xuất hiện trong bất kỳ image, Git history hoặc logs nào không?

**Câu 10.** Vì sao `COPY . .` tăng rủi ro so với `COPY src/app.py ...`?

**Câu 11.** Với remote Git build context, rủi ro của `?branch=main` so với chọn commit/checksum được review là gì?

**Câu 12.** Hãy giải thích dependency confusion và một cấu hình phòng ngừa quan trọng.

**Câu 13.** Lockfile có thể bảo vệ đến mức nào? Nếu lockfile bị attacker sửa để trỏ package độc hại, `npm ci` có tự cứu được không?

**Câu 14.** `npm ci` khác `npm install` ở khía cạnh kiểm soát manifest/lockfile thế nào?

**Câu 15.** Tại sao `npm ci --ignore-scripts` không phải một policy áp dụng cho mọi ứng dụng một cách mù quáng?

**Câu 16.** Pin base image theo digest giúp gì, và vì sao vẫn phải cập nhật digest?

**Câu 17.** Phân biệt version pin, SHA256 checksum, signature, SBOM và provenance.

**Câu 18.** Tại sao tải script bằng `curl URL | sh` là một rủi ro supply-chain ngay trong lúc build?

**Câu 19.** Tại sao không truyền PAT qua `ARG` hoặc `ENV` của Dockerfile?

**Câu 20.** BuildKit `--secret` bảo đảm điều gì, và **không bảo đảm** điều gì đối với lệnh `RUN` không đáng tin?

**Câu 21.** Khác nhau giữa build-time secret, SSH mount cho Git và runtime application secret là gì?

**Câu 22.** Tại sao BuildKit secret bị rotate nhưng build vẫn dùng cached step? Nên làm gì nếu output phụ thuộc vào secret?

**Câu 23.** Vì sao untrusted PR không được ghi vào cache mà trusted release build sử dụng tùy tiện?

**Câu 24.** “Chạy toàn bộ build trong một container” có tự cô lập nó khỏi host nếu container được cấp quyền rootful Docker socket không?

**Câu 25.** Ephemeral runner có bảo vệ secret đã được cấp ngay trong job khỏi malicious install scripts không?

**Câu 26.** Khi nào CI nên dùng token read-only, khi nào có thể cấp quyền push/attest/sign?

**Câu 27.** Vì sao chỉ dùng tag `latest` không đủ truy vết release artifact?

**Câu 28.** Buildx `--sbom=true --provenance=mode=min` có tự đạt cấp SLSA hoặc chứng minh image không có mã độc không?

**Câu 29.** Tại sao SBOM của final multi-stage image có thể không liệt kê toàn bộ compiler/plugins đã chạy khi build?

**Câu 30.** Một artifact có provenance hợp lệ nhưng builder identity không nằm trong allowlist. Có được deploy không?

**Câu 31.** Vì sao `--provenance=mode=max` tăng rủi ro rò secret nếu pipeline truyền credentials qua `ARG`?

**Câu 32.** Tại sao `--load` trên image store cổ điển có thể không giữ attestation giống image `--push` lên registry?

**Câu 33.** Một dependency mới không bị `npm audit` báo CVE. Có nghĩa có thể bỏ review package/maintainer/scripts không?

**Câu 34.** Nếu phát hiện token publish xuất hiện trong image history/provenance, chỉ sửa Dockerfile và xóa tag có đủ không?

**Câu 35.** Sau khi build runner bị nghi xâm nhập, vì sao cần cách ly builder/cache và tạo release artifact mới trên môi trường sạch?

**Câu 36.** Nêu một chain of evidence tối thiểu để người triển khai kiểm chứng đúng image đến từ source/builder được cho phép.

### Gợi ý đáp án

1. **Source:** ai được merge/sửa workflow; **deps:** những bytes/binaries nào được tải và chạy; **runner:** mã build được thực thi với quyền gì, nắm secrets/daemon/cache nào.
2. Signature xác nhận identity/integrity theo trust policy, không chứng minh source đã được review hoặc signer/builder không bị xâm nhập.
3. Dockerfile, CI workflow, Makefile/scripts, `.dockerignore`, lockfile, package hooks, submodules, codegen config, release scripts.
4. Chúng có thể trực tiếp thực thi code, cấp secrets, sửa build output hoặc bypass gates; khả năng tác động đôi khi lớn hơn một file source thường.
5. Không. PR không tin cậy trên runner persistent có socket/release token có rủi ro exfiltration, host compromise và persistence.
6. Job privileged có thể nhận secrets/quyền nhánh base, còn mã PR có thể chứa shell commands độc hại; cần tách metadata handling khỏi code execution.
7. `HEAD` full commit SHA định danh revision chính xác; `main` là ref có thể đổi. Phải gắn thêm repo identity và verify checkout source.
8. Không. `.gitignore` dùng cho Git, `.dockerignore` điều khiển file trong Docker build context.
9. Không. File có thể từng được commit, log, copy trong build cũ hoặc được cấp qua secret/context khác. Cần inventory, scan và revoke nếu đã lộ.
10. Copy toàn context mở rộng bề mặt file vô tình đi vào image; explicit copy giới hạn phạm vi đầu vào hơn.
11. Branch mutable có thể đổi commit; checksum/commit được xác minh giúp phát hiện ref không còn trỏ revision đã phê duyệt.
12. Resolver lấy package public trùng tên package private; dùng scope/namespace, registry/index pin, chính sách lookup và credential phù hợp.
13. Lockfile ràng buộc giải quyết dependencies, không tự đánh giá chất lượng/độ lành tính; malicious lockfile được chấp nhận vẫn là malicious input.
14. `npm ci` yêu cầu lockfile nhất quán và không sửa lockfile khi cài; `npm install` có thể resolve/cập nhật.
15. Một số thư viện cần lifecycle scripts/native builds; bỏ scripts có thể làm app fail, nên xét rủi ro/toolchain cụ thể.
16. Digest ràng buộc bytes/index được tham chiếu, nhưng digest cũ có thể thiếu patch; cần cập nhật qua PR/scan/test/review.
17. Version/lock quyết định lựa chọn; checksum đối chiếu bytes; signature gắn identity; SBOM liệt kê components; provenance mô tả build/source/materials theo schema.
18. Script được tải từ mạng và chạy ngay trong builder, có thể đọc secrets/quyền network hiện có; nội dung nguồn có thể thay theo thời gian.
19. Có thể lộ qua layer/history/logs/provenance, không phải kênh an toàn cho credentials; dùng secret mount.
20. Secret có mặt tạm trong bước được mount, không tự đi vào image; **lệnh `RUN` có quyền đọc secret vẫn có thể in, copy, truyền qua mạng hoặc ghi cache/output**.
21. Build secret cấp cho một bước Dockerfile; SSH mount cấp agent/socket theo policy; runtime secret được đưa vào **container khi chạy**, không cần build.
22. Secret value thường không là phần cache checksum; cần no-cache/invalidation hợp lý, không chuyển token thành build ARG.
23. Cache có thể chứa dữ liệu bị thay hoặc đầu ra không tin cậy, tạo nguy cơ cache poisoning/cross-job trust violation.
24. Không. Rootful Docker socket cho khả năng yêu cầu daemon thao tác host resources; “containerized” không đủ isolation.
25. Không. Code trong cùng job có thể đọc secrets mà nó được cấp; đừng cấp secrets cho untrusted job.
26. PR validation dùng token read-only/no secrets; publish chỉ từ trusted/approved source trên isolated trusted builder với quyền tối thiểu và thời hạn ngắn.
27. Tag mutable không định danh content cụ thể; dùng registry manifest/index digest gắn với commit/run/attestation.
28. Không. Cờ sinh metadata, không chứng minh platform đạt level SLSA hay software không độc hại.
29. Build dependencies chỉ có ở builder stage/context, final image SBOM có thể chỉ thấy runtime packages; cần scan bổ sung stages/context theo policy.
30. Không. Provenance cần được verify identity và policy, không chấp nhận builder lạ.
31. Mode max có thể ghi giá trị build args; token truyền qua ARG có thể lộ qua attestation/public metadata.
32. Attestations thường gắn image index; classic Docker image store không hỗ trợ giữ đầy đủ index/attestation, còn OCI registry/exporter phù hợp có thể giữ.
33. Không. Audit dựa trên advisory database, không phát hiện mọi package ác ý/0-day hoặc account compromise.
34. Không. Phải revoke/rotate token, điều tra phạm vi registry/cache/log/downloads, build lại sạch, thay artifacts và đánh giá người dùng bị ảnh hưởng.
35. Nếu builder/cache bị attacker sửa, một rebuild trên cùng môi trường vẫn có thể bị đầu độc; cần evidence preservation, isolate và rebuild trusted.
36. Repository + approved commit + workflow revision + trusted builder identity + dependency/materials + image digest + SBOM/provenance/signature verification và deployment policy pass.

## 27. Bài tập tình huống mở rộng

### Tình huống A — “Đã pin image nên không cần review Dockerfile”

Một đội dùng `FROM alpine@sha256:...`, nhưng Dockerfile vẫn tải `install.sh` từ URL không version và chạy bằng root trong build stage. Hãy nêu ranh giới còn thiếu.

**Gợi ý:** digest pin chỉ ràng buộc base image; script ngoài là **một dependency mới chưa pin/verify** và có quyền build. Cần ghi nguồn/bytes/signature, review, network policy và runner isolation.

### Tình huống B — “Không có secret trong image”

CI cấp cloud key dưới dạng `ARG` để tải private artifact. Image final không có file key. Tuy nhiên mode=max provenance đã được đẩy lên public registry.

**Gợi ý:** xem các build arguments/provenance, rotate token, thay cơ chế bằng `--secret`/short-lived credentials. Không coi final filesystem scan là đủ.

### Tình huống C — “PR cache hit rất nhanh”

Trusted release job đọc một cache registry được write bởi mọi PR và không xác minh nguồn cache/permissions.

**Gợi ý:** tách cache namespace và quyền write theo trust zone, cô lập builders, xem lại artifact integrity/provenance, rebuild không dùng cache nghi ngờ nếu cần.

### Tình huống D — “Signed image từ sai workflow”

Image có signature hợp lệ theo key của tổ chức, nhưng provenance nói builder là workflow thử nghiệm cho fork; deployment đã cấu hình chỉ kiểm tra signature key.

**Gợi ý:** policy kiểm chứng cả **builder/workflow identity, source repo/commit, attestation subject digest và approval**; signature key chung chưa đủ.

### Tình huống E — “CI runner không có sudo”

Runner process chạy non-root Linux user, nhưng thuộc `docker` group và gọi Docker daemon rootful qua socket.

**Gợi ý:** runner vẫn có quyền daemon rất mạnh. Không xem việc bỏ `sudo` hoặc non-root UID là cách ly builder. Cần host/VM isolation, hạn chế Docker API/secret access và phân loại job.

## Tài liệu tham khảo chính thức

- [Docker Docs — Build context và `.dockerignore`](https://docs.docker.com/build/concepts/context/): nguồn context, remote Git commit checks, ignore files và named contexts.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `ADD`, `RUN --mount`, secret/SSH/cache mounts.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mount, SSH mount và Git authentication pre-flight.
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/): minimal context, pin images và lựa chọn Dockerfile patterns.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): cache exporters và rủi ro lưu secrets trong cache.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): image attestations, SBOM/provenance và exporter support.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min`/`mode=max` và nguy cơ lộ build args.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): SBOM phạm vi final/build stage, cách tạo/xem.
- [Docker Docs — Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--secret`, `--ssh`, `--sbom`, `--provenance`, `--push`.
- [Docker Docs — GitHub Actions attestations](https://docs.docker.com/build/ci/github-actions/attestations/): tạo SBOM/provenance trong CI và lưu ý mode/max.
- [Docker Docs — GitHub Actions cache](https://docs.docker.com/build/ci/github-actions/cache/): cache policy, hạn chế quyền ghi và cache poisoning.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): attack surface của Docker API/daemon và security controls.
- [GitHub Docs — Secure use reference for Actions](https://docs.github.com/en/actions/reference/security/secure-use): pin action SHA, PR trust và rủi ro self-hosted runners.
- [GitHub Docs — Managing Actions settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository): organization/repository action policies.
- [npm Docs — npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci/): yêu cầu lockfile và clean install trong CI.
- [npm Docs — Dependency security auditing](https://docs.npmjs.com/auditing-package-dependencies-for-security-vulnerabilities/): phạm vi và giới hạn của vulnerability audit.
- [pip Docs — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): hash-checking mode và kiểm soát artifacts.
- [Go Modules Reference](https://go.dev/ref/mod): module integrity, checksum database và proxy.
- [SLSA specification](https://slsa.dev/spec/): build/source provenance, security tracks/levels và trust requirements.
- [in-toto](https://in-toto.io/): framework cho integrity/attestation của chuỗi cung ứng.
- [Sigstore documentation](https://docs.sigstore.dev/): signing, identities và artifact verification.

**Kết luận:** Để bảo vệ chuỗi cung ứng Docker, hãy **(1) khóa quyền sửa source/workflow và ràng buộc build với commit đã review; (2) kiểm soát package registries, dependency tree, lockfile, checksum/signature và base image digest; (3) cô lập runner/builder, không cấp secrets hoặc Docker socket cho mã không đáng tin; (4) chuyển build secrets qua BuildKit mounts, chia cache theo trust zone; (5) gắn image digest với SBOM/provenance/signature và bắt buộc verify trước deploy**. Không có một công cụ scan hay một cờ Buildx nào thay thế được toàn bộ chuỗi kiểm soát đó. Khi sự cố xảy ra, phải điều tra cả **source, dependencies, build environment, cache, credentials và artifacts đã phát hành**, không chỉ sửa một dòng Dockerfile.






