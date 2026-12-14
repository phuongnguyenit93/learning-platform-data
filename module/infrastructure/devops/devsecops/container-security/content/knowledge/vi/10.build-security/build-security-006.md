# Kiểm soát truy cập mạng và nguồn phụ thuộc lúc build

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Xây dựng tư duy bảo mật container xuyên suốt build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Bảo mật build.  
> **Trọng tâm:** Xác định, giới hạn và kiểm chứng **mọi đường lấy dữ liệu từ mạng vào quá trình build**: base image, OS package, thư viện ngôn ngữ, source Git, binary/archives, remote context và build cache. Kết hợp network policy, nguồn phụ thuộc được phê duyệt, checksum/chữ ký, secret isolation và bằng chứng phát hành.

## 1. Mở đầu: tại sao “build thành công” không đủ để tin artifact?

Một dịch vụ đặt hàng được build trong pipeline CI. Dockerfile dùng base image từ registry, cài OS packages qua APT, tải thư viện npm và nhận một binary vendor từ URL HTTPS. Tất cả lệnh đều chạy thành công. Vài ngày sau, nhóm phát hiện image mới có thêm một executable không nằm trong thiết kế và phiên bản thư viện khác với bản đã review.

Điều tra cho thấy Dockerfile không đổi, nhưng:

- Tag base image đã trỏ sang digest mới.
- Một dependency được giải quyết từ public registry thay vì private registry.
- Một script cài đặt tải thêm dữ liệu ở runtime của bước `npm ci`.
- Builder có quyền truy cập Internet quá rộng, trong khi đội vận hành chỉ xem network policy của Pod sau deploy.
- Không ai ghi lại tất cả hostname và artifact digest mà builder đã sử dụng.

Sự cố này thể hiện hai vấn đề riêng: **builder được phép giao tiếp tới đâu** và **nó chấp nhận nội dung từ nguồn nào**. Chặn mạng mà không quản lý dependency có thể làm build ngừng hoạt động; pin dependency mà để runner có quyền gọi mọi endpoint vẫn tạo đường rò rỉ secrets và tải mã ngoài dự kiến.

**Mục tiêu của bài:** thiết kế build có đường mạng tối thiểu, dependency có nguồn gốc rõ và mỗi lần cập nhật được phép đều có thể giải thích, tái hiện và kiểm toán.

### 1.1. Kết quả học tập

Sau khi hoàn thành, người học có thể:

1. Liệt kê các nguồn truy cập mạng trong Docker/BuildKit và CI, kể cả nguồn **không nằm trong `RUN`**.
2. Phân biệt network isolation của build step, network của builder daemon, host/runner egress và network runtime của Pod.
3. Dùng `RUN --network=none` đúng phạm vi, hiểu `default`, `host` và quyền `network.host`.
4. Thiết kế allowlist network, proxy/mirror nội bộ, trusted CA và kiểm soát DNS mà không “tắt TLS cho dễ build”.
5. Quản lý nguồn package APT/RPM/APK, npm, pip, Go và Git; hạn dependency confusion, typosquatting, mutable URL/tag.
6. Ghim phiên bản, digest/commit, checksum/chữ ký và repository trust theo hệ sinh thái.
7. Tổ chức pipeline tách fetch/verify với build/test offline và final runtime.
8. Không đưa registry/password/token/private SSH key vào image, logs, cache hoặc untrusted build job.
9. Tạo bằng chứng egress, SBOM, provenance, scan và build artifact digest có thể truy vết.
10. Chẩn đoán lỗi network/DNS/TLS/dependency khi build mà không nới quyền bừa bãi.

## 2. Ranh giới mạng trong một pipeline build

Không có một “mạng Docker build” duy nhất. Phần mềm có thể truy cập network ở nhiều thời điểm và nhiều tiến trình khác nhau.

```mermaid
flowchart TB
    CI["CI orchestrator / source checkout"]
    BUILDER["BuildKit daemon / builder"]
    SRC["Git + remote build context"]
    REG["Base/external image registry"]
    RUN["Dockerfile RUN process"]
    ADD["ADD remote URL/Git resolution"]
    DEPS["APT / npm / pip / Go / Maven"]
    CACHE["Remote build cache"]
    FINAL["Final image + SBOM"]
    PUSH["Registry push/sign"]
    CI --> SRC
    CI --> BUILDER
    BUILDER --> REG
    BUILDER --> ADD
    BUILDER --> CACHE
    BUILDER --> RUN
    RUN --> DEPS
    BUILDER --> FINAL --> PUSH
```

### 2.1. Các đường mạng khác nhau

| Hoạt động | Ai thường thực hiện? | Rủi ro và kiểm soát chính |
|---|---|---|
| Checkout source Git | CI runner hoặc builder với remote context | Repo allowlist, host key/TLS, commit, quyền token |
| Pull Dockerfile frontend | Builder khi dùng `# syntax=...` | Registry trust, image digest, frontend version |
| `FROM` base image | Builder/registry resolver | Registry mirror/allowlist, pin digest, provenance |
| `COPY --from=external-image` | Builder image resolver | External image trust, digest và SBOM |
| `ADD` URL hoặc remote Git | Builder theo Dockerfile frontend | URL/ref/checksum, nguồn nhà phát hành |
| `RUN apt-get` / `npm ci` / `pip install` | Process chạy trong build step | Egress, index routing, signed metadata/hash, secrets |
| Remote cache import/export | BuildKit/CI | Trust domain, scope cache, credentials, cache poisoning |
| Push image, signature, attestation | CI/builder/publisher | Registry ACL, publisher identity, artifact digest |

**Điểm cần nhớ:** `RUN --network=none` chỉ kiểm soát mạng của **process trong chính bước `RUN` đó**. Nó không tự khóa tất cả nguồn như `FROM`, `ADD` remote, remote context hoặc remote cache, vì chúng có thể được xử lý bởi các thành phần khác của builder. Muốn kiểm soát toàn pipeline, phải kết hợp chính sách ở cấp runner, builder, proxy, registry và CI.

### 2.2. Khác mạng Pod khi chạy

NetworkPolicy của Kubernetes thông thường kiểm soát lưu lượng Pod runtime theo khả năng triển khai của CNI. Nó **không mặc nhiên áp** lên các build jobs hoặc BuildKit daemon đang chạy ở nơi khác. Một Pod production không được đi Internet không chứng minh image đã được build mà không đi Internet.

Tương tự, proxy environment của Dockerfile `RUN` có thể khác proxy/CA/route của buildkitd khi pull image. Cần đo **đúng tiến trình và lớp mạng**.

## 3. Mô hình đe dọa: network egress và nguồn dữ liệu

Một build system thường có quyền tiếp cận source repo, package cache, registry credentials và artifact outputs. Nếu mã build hoặc dependency không tin cậy có thể gọi mạng tùy ý, những khả năng sau cần được xem xét:

- **Exfiltration:** gửi token, source code, biến môi trường hoặc file runner ra endpoint bên ngoài nếu quyền và isolation cho phép.
- **Dependency substitution:** sử dụng package cùng tên từ registry sai (dependency confusion) hoặc package gần giống (typosquatting).
- **Upstream compromise:** mirror, CDN, publisher account hoặc repository bị thay thế artifact.
- **Mutable references:** branch/tag, `latest`, tar URL hoặc package range trôi theo thời gian.
- **Malicious install scripts:** dependency hoặc build tool gọi thêm URL trong `RUN`.
- **Build cache poisoning:** dùng lại output/cache từ nguồn ít tin cậy.
- **Metadata/management access:** untrusted build code cố truy cập tài nguyên hạ tầng chỉ có trên mạng runner.
- **Trust downgrade:** bỏ qua lỗi TLS, repository signature hoặc checksum để tiếp tục build.

```mermaid
flowchart LR
    ENTRY["Untrusted source / dependency / Dockerfile"]
    EXEC["Build step chạy code"]
    NET{"Build egress rộng?"}
    GET["Tải payload phụ ngoài lockfile"]
    SEND["Gửi dữ liệu được phép đọc ra ngoài"]
    IMAGE["Đầu ra image bị thay đổi"]
    CONTROL["Allowlist, mirror, isolation, integrity check"]
    ENTRY --> EXEC --> NET
    NET -->|"Có"| GET --> IMAGE
    NET -->|"Có"| SEND
    CONTROL -. "Giới hạn đường mạng và nguồn" .-> NET
```

Sơ đồ diễn tả **khả năng khi điều kiện cho phép**, không khẳng định mọi build environment đều có secrets hoặc quyền quản lý host. Mục tiêu là giảm hậu quả khi một build input có vấn đề, không chỉ hy vọng mọi package đều lành tính.

## 4. Lập inventory trước khi viết rule mạng

Muốn chặn egress có hiệu quả, trước hết phải biết build đang lấy gì, ở đâu và vì sao.

Một **dependency/network inventory** tối thiểu nên ghi:

| Trường | Ý nghĩa | Ví dụ mô phỏng |
|---|---|---|
| Build stage | Công đoạn truy cập | `deps`, `builder`, `publish` |
| Loại nguồn | Registry, APT, npm, pip, Git, CDN | Private npm registry |
| Hostname/endpoint | Đích network cần thiết | `packages.example.invalid` |
| Port/protocol | HTTPS 443, SSH 22, custom | HTTPS/443 |
| Tài nguyên | Package, Git commit, artifact | `@team/payments` |
| Immutable identity | Digest/hash/full commit | `sha256:<verified>` |
| Trust root | CA, repository key, signing identity | Corporate CA + approved publisher |
| Credential | Danh tính và scope | Read-only repository token |
| Owner | Nhóm chịu trách nhiệm | Platform build |
| Update cadence | Lịch review và rotate | Hàng tháng, khẩn cấp khi CVE |
| Audit | Proxy/registry/CI logs | Job ID + artifact digest |

### 4.1. Tách luồng thường trực và ngoại lệ

- **Thường trực:** fetch từ internal artifact proxy, registry mirror, source repository được duyệt.
- **Theo thay đổi:** onboarding package mới, key rotation, thêm nhà cung cấp.
- **Khẩn cấp:** truy cập upstream trực tiếp khi internal mirror outage, có phê duyệt và thời hạn.
- **Không được phép:** endpoint tùy ý từ build scripts, cloud management API, dịch vụ cá nhân, URL không có owner.

Một rule “cho phép `*.example.com`” có thể quá rộng nếu nhiều dự án và tài nguyên có quyền khác nhau. Review hostname, method, identity, path/repository nếu proxy hỗ trợ, và nguồn của các redirect.

### 4.2. Xác định phase cần network

Bản thiết kế tốt thường chỉ có một phần nhỏ bước build cần mạng:

1. Resolver/prefetch lấy base, packages, source hoặc artifacts.
2. Verify integrity/authenticity và lưu inputs.
3. Compile/test từ inputs đã được cấp, ưu tiên không cần mạng.
4. Pack final image.
5. Scan/sign/push thông qua đường mạng riêng có kiểm soát.

Khi phân tách phase, đội an ninh có thể gán quyền network theo **nhiệm vụ**, không theo toàn pipeline.

## 5. Ba kiến trúc quản lý egress lúc build

### 5.1. Mô hình A — Builder ra Internet có kiểm soát

Builder trực tiếp gọi upstream qua egress firewall/proxy:

- Allowlist hostname/port cần thiết.
- TLS validation và corporate trust store.
- Credential riêng theo repository.
- Audit DNS/proxy requests theo job.
- Giới hạn truy cập mạng quản trị, metadata và private service ngoài nhu cầu.
- Ghim package hashes/commits để nội dung không phụ thuộc hoàn toàn upstream.

Mô hình này dễ triển khai ban đầu nhưng vận hành allowlist/CDN có thể phức tạp; một domain hợp lệ vẫn có thể chứa package không được phê duyệt.

### 5.2. Mô hình B — Mirror/proxy nội bộ

```mermaid
flowchart LR
    DEV["Repo + dependency manifest"]
    CI["CI runner"]
    PROXY["Artifact proxy / mirror nội bộ"]
    REG["Approved registry mirror"]
    UP["Upstream repositories"]
    FINAL["Final digest"]
    DEV --> CI
    CI --> PROXY
    CI --> REG
    PROXY -->|"Egress hạn quyền/qua kiểm tra"| UP
    REG -->|"Sync có kiểm soát"| UP
    CI --> FINAL
```

Ưu điểm:

- Ít đích egress từ runner.
- Có thể có package allowlist, retention, checksum/scan và quota tập trung.
- Dễ lưu artifact cho rollback hoặc build trong lúc upstream lỗi.
- Có một điểm audit phiên bản được cấp.
- Có thể giảm phụ thuộc vào thay đổi DNS/CDN.

Nhược điểm: mirror bị xâm nhập hoặc cấu hình sai có thể phát tán artifact tới nhiều build. Cần phân quyền publish, chống ghi đè artifact, logs, backup và quy trình trust/patch.

### 5.3. Mô hình C — Prefetch đã verify, build offline/hạn mạng

CI job được phê duyệt tải và xác minh toàn bộ inputs; builder nhận bundle đã khóa và chỉ compile/package. Có thể dùng `RUN --network=none` ở các bước không cần network.

Ưu điểm: ranh giới nguồn rõ, giảm khả năng tải thêm payload hoặc exfiltration trong compile/test. Nhược điểm: cần quản lý vendor/wheelhouse/cache được cấp phát đúng, nhiều platform/architecture, cập nhật định kỳ và chứng cứ nguồn.

### 5.4. Nên chọn mô hình nào?

| Tiêu chí | Internet hạn chế | Mirror nội bộ | Offline build phase |
|---|---|---|---|
| Bảo trì | Ít thay đổi kiến trúc ban đầu | Cần quản trị mirror | Cần pipeline chuẩn bị inputs |
| Kiểm soát domain | Trực tiếp | Tập trung qua mirror | Không có egress ở phase đã cô lập |
| Độ tái lập | Phụ thuộc pinning và upstream | Tốt hơn nếu mirror giữ immutable blobs | Tốt khi inputs được khóa và verify |
| Nguy cơ install script gọi URL lạ | Hạn bằng firewall/proxy | Chỉ gọi nguồn được mirror nếu egress khóa | Không gọi Internet trong phase offline |
| Điểm lỗi | Upstream/CDN | Mirror | Artifact bundle hoặc bước prefetch |
| Bằng chứng cần | Proxy + checksums | Mirror access + package manifests | Fetch attestations + offline build logs |

Trong thực tế, một pipeline có thể **kết hợp cả ba**: mirror cho dependencies, allowlisted egress cho vendor mới và phase compile `network=none`.

## 6. BuildKit `RUN --network`: ba chế độ cần phân biệt

Dockerfile frontend hỗ trợ:

```dockerfile
RUN --network=default <command>
RUN --network=none <command>
RUN --network=host <command>
```

Các dòng trên là **mẫu cú pháp**, không phải Dockerfile chạy trực tiếp vì `<command>` là placeholder.

| Chế độ | Ý nghĩa | Khi nào phù hợp |
|---|---|---|
| `default` | Process `RUN` dùng mạng mặc định của build environment | Fetch deps từ mirror/endpoint được phép |
| `none` | Process `RUN` không có network access ra ngoài; loopback vẫn có thể tồn tại trong namespace cô lập | Compile/test/install từ file local |
| `host` | Process `RUN` dùng môi trường network của host builder theo semantics hỗ trợ | Ngoại lệ hẹp đã review, không là mặc định |

### 6.1. Ví dụ `RUN --network=none`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS verify

COPY checksums/manifest.sha256 /checks/manifest.sha256
COPY vendor/ /vendor/

RUN --network=none \
    cd /vendor && sha256sum -c /checks/manifest.sha256
```

Đây là **đoạn minh họa**: phải chuẩn bị `vendor/` và manifest có hashes/file names khớp. Mục đích là **chứng minh bước verify có thể đọc đủ inputs tại chỗ**; không tải file từ Internet ở `RUN` này.

### 6.2. `RUN --network=none` không phải “toàn build offline”

Nó không tự cấm:

- Builder pull `FROM` base images từ registry.
- Builder resolve Dockerfile frontend trong `# syntax=...`.
- Builder tải URL/Git từ xa bằng `ADD`.
- CI checkout Git/remote build context trước khi `RUN`.
- Import remote cache hoặc push image.
- Các bước `RUN` **khác** không được đặt `--network=none`.

Do đó, nếu mục tiêu là **không egress khỏi toàn bộ job**, phải thiết kế builder/runner isolation, registry mirror, network firewall/proxy và nguồn đã prefetched.

### 6.3. `RUN --network=host` là quyền cao

Ở BuildKit, sử dụng `RUN --network=host` đòi quyền `network.host` được cho phép ở phía buildkitd và ở build request theo tài liệu/phiên bản hỗ trợ. Đây là cơ chế đặc quyền cần tránh trong CI mặc định.

Nếu một dependency “chỉ chạy khi dùng host networking”, trước tiên kiểm tra routing, DNS, proxy, mirror và service discovery. Đừng bật host networking để che một cấu hình mạng sai.

### 6.4. Không biến ví dụ thành chính sách chung một chiều

Không phải mọi `RUN` đều phải `none`: bước tải dependencies được duyệt cần mạng. Mục tiêu là **phân chia bước nào được phép truy cập mạng**, không tự tạo build failure rồi bỏ hết kiểm soát.

## 7. `docker build --network` và network của build steps

CLI Docker/Buildx có các cách cấu hình network cho build run instructions, tùy builder driver/phiên bản. Ví dụ nguyên tắc:

```bash
# Ví dụ thực hành trên project có Dockerfile và inputs local.
docker build --network=none -t app:offline-test .
```

Tác động chính cần hiểu là cấu hình network cho **bước `RUN`**, không bảo đảm cấm mọi hoạt động resolver của buildkitd hoặc CI trước/sau lệnh build.

### 7.1. Phép thử offline nên chứng minh điều gì?

- `RUN` không thực hiện download mới.
- Package managers được cấu hình dùng local artifacts.
- Không có install hooks tự gọi Internet.
- Build không phụ thuộc vào mutable endpoint trong phase offline.
- Artifact đúng digest, test chức năng và SBOM sau build.

### 7.2. Vì sao build vẫn thấy network traffic?

Có thể do:

1. Base image chưa có local cache, builder cần pull.
2. Dockerfile frontend được resolve.
3. Dockerfile chứa `ADD` remote URL/Git.
4. Remote context hoặc external image được lấy.
5. Cache import/export đến registry.
6. CI checkout trước build hoặc push/sign sau build.
7. Một job step khác không nằm trong `RUN --network=none`.

Nếu thấy traffic, đừng kết luận Docker/BuildKit bỏ qua flag mà chưa xác định **tiến trình thực hiện**.

## 8. Các nguồn không bị chặn chỉ bằng việc tắt mạng của `RUN`

Một Dockerfile có thể hoàn toàn không chứa `RUN curl` mà vẫn lấy dữ liệu bên ngoài:

```dockerfile
# syntax=docker/dockerfile:1
FROM registry.example.invalid/platform/base:stable

ADD https://downloads.example.invalid/client/tool.tar.gz /tmp/tool.tar.gz

COPY --from=registry.example.invalid/tools/helper:approved \
     /bin/helper /usr/local/bin/helper
```

- `FROM` cần resolve/pull một image.
- `ADD URL` được builder xử lý như remote source.
- `COPY --from` với external image khiến builder resolve một artifact khác.
- Tag `stable` hoặc `approved` có thể mutable nếu registry không bảo đảm bất biến.
- `RUN --network=none` ở một bước khác **không tự bảo vệ** những nguồn này.

### 8.1. Mẫu thay thế

- Pin base/external images bằng digest đã được phê duyệt.
- Giới hạn registries/mirrors builder được phép truy cập.
- Nếu cần HTTP artifact, dùng checksum/SHA-256 và publisher trust.
- Prefetch/verify từ CI rồi đưa file qua context hẹp nếu cần kiểm soát sâu.
- Theo dõi provenance của source, external image và Dockerfile frontend.

### 8.2. Remote build context

Khi lệnh build nhận Git URL hoặc nguồn remote thay vì local `.`, builder có thể tải context qua đường riêng. Vì vậy thiết kế egress cần kiểm soát **đầu vào build command**, không chỉ lệnh bên trong Dockerfile.

## 9. Egress allowlist: network policy nào cần ở đâu?

Một chính sách hiệu quả nên phân tầng:

| Lớp | Điều gì có thể kiểm soát? | Điểm cần tránh |
|---|---|---|
| CI orchestrator | Job credentials, approved repos, runner selection | Để untrusted PR dùng protected secrets |
| Runner VM/Pod network | IP/CIDR, ports, DNS, proxy access, metadata isolation | Chỉ dùng Dockerfile flag rồi bỏ firewall |
| BuildKit daemon | Resolver, registry mirrors, network entitlements, remote cache | Bật host network hoặc insecure entitlement đại trà |
| Proxy/artifact gateway | Host/repository/path, auth, audit, TLS, rate limits | Allowlist domain quá rộng, không kiểm nguồn package |
| Package manager | Trusted index/repo, keyring, signatures, lockfile | Bỏ qua verify khi lỗi |
| Builder `RUN` | `--network=none` cho bước không cần egress | Nhầm với network toàn pipeline |
| Image registry | Push/pull scopes, immutable digests, signing | Dùng token admin cho mọi job |

### 9.1. Allowlist theo DNS hostname có giới hạn

CDN có thể dùng nhiều IP/hostname thay đổi; network layer L3/L4 không dễ kiểm soát **tên gói/repository path**. Kết hợp:

- Gateway/proxy hiểu HTTP(S) hoặc artifact repository theo phạm vi cho phép.
- TLS/CA trust đúng, có policy cho redirects.
- Ghi log hostname và repository/artifact theo khả năng proxy.
- Registry/package ACL để giới hạn packages, không chỉ domain.
- Audit luồng DNS nhưng hiểu DNS log không hiển thị mọi HTTPS request path.

### 9.2. Đừng coi wildcard là default an toàn

Một rule cho phép cả `*.github.com` hoặc tất cả `*.npmjs.org` có thể chứa nhiều nguồn không thuộc dependency list. Rule mạng chỉ là một phần; lockfile, publisher trust, commit/digest và artifact allowlist mới ràng buộc **nội dung**.

### 9.3. Tách inbound và outbound

Build job thường cần outbound tới sources/mirrors nhưng ít khi cần **inbound từ mạng bên ngoài**. Không mở port cho debug runner trừ use case có phê duyệt. Cân nhắc dùng ephemeral runners và mạng riêng cho release pipeline.

## 10. DNS, proxy, TLS và CA: cấu hình để không cần bypass

Đôi khi build lỗi download vì:

- DNS resolver của runner không phân giải host mirror.
- Proxy không được cấu hình cho builder hoặc `RUN`.
- Corporate CA không có trong trust store tương ứng.
- Proxy TLS inspection không được quản lý/chấp thuận.
- NO_PROXY thiếu hoặc quá rộng.
- Egress firewall chặn endpoint/redirect.
- Hệ thống clock không đồng bộ, làm certificate/repository signature lỗi.

### 10.1. Không tắt xác minh chứng chỉ

Không dùng làm workaround thường trực:

```bash
# Ví dụ các cờ cần tránh trong build production:
curl -k https://downloads.example.invalid/tool.tar.gz
wget --no-check-certificate https://downloads.example.invalid/tool.tar.gz
```

Cũng không đặt `GIT_SSL_NO_VERIFY=1` hoặc `npm config set strict-ssl false` để cố làm build PASS. Việc này làm suy yếu xác thực endpoint và có thể mở đường nhận dữ liệu từ server giả.

### 10.2. Đúng trust store, đúng tiến trình

Builder daemon, CI checkout process và `RUN` container có thể sử dụng **trust store khác nhau**. Cài corporate CA trong một Dockerfile stage không bảo đảm builder daemon dùng CA đó để pull base. Ngược lại, cấu hình CA trên host chưa chắc được copy vào runtime container.

Cần chẩn đoán riêng:

1. Ai thực hiện kết nối?
2. Nó dùng DNS/proxy/CA nào?
3. Endpoint và redirect thực tế là gì?
4. Certificate chain/fingerprint phù hợp trust policy không?
5. Có phải package signature/key mismatch chứ không phải TLS error không?

### 10.3. Secrets trong proxy URL

Proxy URL có thể chứa thông tin xác thực. Không hard-code `https://user:password@proxy...` trong Dockerfile, `ARG`/`ENV`, command line hoặc build logs. Dùng secret delivery của runner/builder và hạn scope. Tránh vô tình công bố proxy credentials khi bật verbose logs.

## 11. Artifact repository/mirror nội bộ là gì?

Một **artifact proxy/repository manager** có thể lưu và phân phối:

- OS packages/snapshots.
- npm/PyPI/Maven/cargo modules tùy nền tảng.
- Container images và OCI artifacts.
- Vendor binaries/archive files.
- Cache được phê duyệt và SBOM/signatures.

### 11.1. Các thành phần tối thiểu của mirror an toàn

- Chỉ nhận upstream được phê duyệt.
- Xác minh TLS, metadata/key và artifact digest.
- Retain immutable blobs hoặc có audit khi thay.
- Cấp quyền read/publish tách biệt.
- Không cho CI untrusted job ghi đè artifact release.
- Quản lý key/token, rotation và scope.
- Log package name/version/hash/job identity.
- Cơ chế scan, quarantine, promotion khi cần.
- Giám sát disk quota, availability và backup.

Mirror **không tự biến một package độc hại thành an toàn**. Nó là một điểm kiểm soát, không phải bằng chứng code đã được review.

### 11.2. Quy trình promotion

Ví dụ các trạng thái:

```mermaid
flowchart LR
    UP["Upstream artifact"]
    QUAR["Quarantine / fetch"]
    VERIFY["Hash/signature/license/scan"]
    APPROVE["Review / approve"]
    PROD["Promoted immutable repository"]
    BUILD["Protected release builder"]
    UP --> QUAR --> VERIFY --> APPROVE --> PROD --> BUILD
```

Chỉ artifacts đã được xác nhận ở kênh phát hành mới được build production sử dụng. Quy trình phải có owner, thời hạn review và exception management để không trở thành nút cổ chai không kiểm soát.

## 12. Pinning: cần version và identity của nội dung

### 12.1. Những thứ dễ mutable

- `FROM language:latest`.
- `npm install some-package@^1.2` không dùng lockfile.
- `pip install package>=1.0` không khóa dependency.
- `ADD https://vendor/.../latest/tool.tar.gz`.
- `git clone -b main ...`.
- `COPY --from=tools:stable`.
- Dùng remote cache tag không có provenance.

### 12.2. Các lớp pin

| Nguồn | Pinning phù hợp | Vẫn phải kiểm gì? |
|---|---|---|
| Base OCI image | `repo@sha256:...` | Registry/publisher trust, patch cadence |
| OS package | Version + repository snapshot/key | Repo metadata/chữ ký, architecture |
| npm | `package-lock.json` + integrity | Registry source, maintainer, install scripts |
| Python | Exact version + wheel hashes | Index routing, transitive deps, sdist builds |
| Go | `go.mod`/`go.sum` + checksum database khi áp dụng | Module source, private exceptions |
| Git | Full commit ID, signed release khi cần | Repo/owner và build scripts |
| Vendor archive | SHA-256 + signature/provenance | Archive content, executable, license |
| Build cache | Scoped trusted cache identity | Cache isolation, inputs consistency |

**Pinning và cập nhật bảo mật không mâu thuẫn:** digest cố định giúp biết đang chạy gì; có quy trình cập nhật digest/version mới khi có bản vá. Để phiên bản cố định mãi mãi mà không rebuild cũng là rủi ro.

### 12.3. Hash không chứng minh publisher

Nếu checksum được tải cùng nguồn vừa bị chiếm và tự động chấp nhận, bạn chỉ xác minh bytes khớp **một hash không đáng tin**. Cần expected digest từ manifest đã review hoặc signature/attestation gắn với publisher trust.

## 13. APT: giới hạn repository, tin signed metadata

Với Debian/Ubuntu, APT thông thường xác minh repository metadata có chữ ký và liên kết tới hashes của packages. Đây không phải mô hình tự động kiểm signature độc lập trên mọi file `.deb` giống nhau trong mọi hệ sinh thái.

### 13.1. Ví dụ Dockerfile có APT và dọn metadata

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS deps

RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

- Chạy `update` và `install` cùng `RUN` để giảm nguy cơ dùng index cũ ở layer cache.
- Dùng repository/keyring đã được phê duyệt; nếu có proxy nội bộ, cấu hình theo policy.
- `--no-install-recommends` hạn packages phụ.
- Không tự cài shell/curl trong final image chỉ để theo dõi package.
- Tag ở ví dụ không phải cam kết phiên bản mới nhất; production nên pin digest và rebuild.

### 13.2. Third-party repository với `Signed-By`

Với nguồn ngoài distro, cấu hình Deb822 mẫu:

```text
Types: deb
URIs: https://apt-mirror.example.invalid/vendor
Suites: stable
Components: main
Signed-By: /usr/share/keyrings/vendor-approved.gpg
```

URL là placeholder. Keyring phải chứa đúng khóa đã xác minh fingerprint và owner **trước khi build**. `Signed-By` giúp giới hạn key cho nguồn tương ứng; không nhập khóa vendor vào trust store toàn cục một cách tùy tiện.

### 13.3. Không “sửa” lỗi signed metadata bằng cách bỏ xác thực

Cấm hoặc yêu cầu ngoại lệ nghiêm ngặt cho:

- `apt-get --allow-unauthenticated`.
- `trusted=yes` trên repository chưa kiểm soát.
- Bỏ qua lỗi `InRelease`/`NO_PUBKEY` mà không xác minh key rotation.
- Thêm mirror từ Internet tùy ý vì proxy nội bộ lỗi.
- Vô hiệu hóa TLS verification hoặc package signature policy.

Một lỗi package verification có thể do clock, key hết hạn, proxy cache hoặc incident upstream. **Dừng và điều tra**; không coi đó là lỗi build “không liên quan bảo mật”.

### 13.4. Version pinning và snapshots

`apt-get install pkg=version` chỉ ổn định khi repository vẫn giữ phiên bản đó. Nếu cần build dài hạn có thể tái tạo, nên dùng snapshot/mirror được duy trì, pin base digest và ghi danh sách package+version+architecture. Snapshot cũ vẫn cần kế hoạch áp bản vá.

## 14. RPM/DNF và APK: không dùng chung một kiểu kiểm tra một cách máy móc

### 14.1. RPM-family

DNF/RPM dùng signature verification theo distro và repository configuration. Ví dụ repo attributes thường gặp:

```text
# Cấu hình minh họa, không phải file repo hoàn chỉnh.
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://keys.example.invalid/vendor/repo-signing.gpg
```

`gpgcheck` và `repo_gpgcheck` có ý nghĩa riêng theo tooling/repo support. Cần xác minh khóa từ nguồn đã phê duyệt và kiểm tra hành vi thực tế của distro. Không tắt signature verification để chạy nhanh hơn.

### 14.2. Alpine APK

`apk` có repository configuration và trusted keys riêng. Ví dụ:

```dockerfile
FROM alpine:3.21 AS deps
RUN apk add --no-cache ca-certificates
```

Phiên bản chỉ minh họa cú pháp; kiểm tra dòng Alpine còn được hỗ trợ tại thời điểm áp dụng. Mirror/keyring phải được review; `--no-cache` dọn cache chứ không thay kiểm tra chữ ký.

### 14.3. Dùng đúng package manager của base

Một image Debian không nên tự pha thêm RPM repo hoặc một script tùy ý tải `.deb` ngoài repository, trừ use case có kiểm chứng riêng. Đừng bỏ qua cơ chế signed metadata/package verification có sẵn để lấy tiện ích “cài nhanh”.

## 15. npm: lockfile, registry scope và install scripts

Node.js build thường dùng `npm ci` thay vì `npm install` không kiểm soát lockfile:

```dockerfile
FROM node:22-bookworm-slim AS deps
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev
```

**Điều đúng:** `npm ci` sử dụng lockfile, có cơ chế kiểm tra integrity của package tarball khi metadata tương ứng tồn tại. **Điều chưa đủ:** registry/publisher và install scripts vẫn có thể bị lạm dụng; đây vẫn là bước thực thi mã của dependencies.

### 15.1. Scope và registry routing

Ví dụ `.npmrc` công khai không chứa token:

```text
registry=https://npm-mirror.example.invalid/repository/npm-public/
@company:registry=https://npm-mirror.example.invalid/repository/npm-private/
strict-ssl=true
```

Đây là placeholder; cấu hình thật phải khớp policy, CA và authentication riêng. Scope nội bộ cần tránh bị resolver chọn package cùng tên từ public registry.

### 15.2. `npm ci --ignore-scripts` có phù hợp?

Nó có thể hạn lifecycle scripts trong một số workflow, giảm khả năng chạy install-time code từ dependency. Nhưng nhiều native addons hoặc package hợp lệ cần scripts để build. **Không bật vô điều kiện**: phải test, review package scripts, ưu tiên binary được kiểm chứng và tách build stage quyền thấp.

### 15.3. Offline install

`npm ci --offline` có thể chỉ sử dụng cache đã có; không biến cache thành artifact được phê duyệt nếu cache không có provenance/được ghi bởi untrusted jobs. Với yêu cầu hermetic mạnh hơn, dùng vendor/bundle hoặc internal repository export đã kiểm chứng, đảm bảo khóa dependency và kiểm soát cache.

### 15.4. Tài khoản runner và token

Token npm private registry chỉ cần **read** dependency trong build. Không dùng token publish/admin chung, không ghi token trong `.npmrc` được `COPY` vào image. Cấp credential tạm qua secret mount/CI policy, redaction logs và revoke khi job kết thúc.

## 16. pip/Python: index routing, wheelhouse và hash checking

Python dependency resolution thường phụ thuộc package index, wheel availability, phiên bản Python và architecture.

### 16.1. Cẩn trọng với `--extra-index-url`

Dùng public PyPI thêm bên cạnh private index có thể tạo tình huống **dependency confusion**: một package nội bộ trùng tên public package, và resolver có thể chọn candidate không mong muốn. Không giả định private index luôn có priority tuyệt đối chỉ vì đứng ở `--index-url`.

Ưu tiên:

- Một trusted internal index/proxy có routing đúng.
- Package namespace và ownership được kiểm soát.
- Exact versions/hashes và lockfile đã review.
- Xác nhận resolved URLs/source khi cần.
- Hạn credential của index.

### 16.2. Cài từ wheelhouse offline

Khi wheelhouse đã được CI fetch/verify:

```bash
python -m pip install --no-index --find-links=/wheels \
  --require-hashes -r requirements.lock
```

Điều kiện:

- `/wheels` chứa đủ wheels phù hợp platform/architecture/Python ABI.
- `requirements.lock` chứa exact versions và hashes cho toàn dependency closure mà pip sẽ cài.
- Không cần build backend download dependencies.
- Wheelhouse không chứa extra packages không được phê duyệt.
- Kiểm thử install trên image stage tương ứng.

`--no-index` bỏ sử dụng package index; `--find-links` chỉ tới nguồn file cho resolver. Khi đường dẫn là local, đây là nền tảng để cài không cần Internet, nhưng vẫn phải kiểm tra bất kỳ install hook/custom command nào ở các bước khác.

### 16.3. Tránh build source distributions khi không kiểm soát

`sdist`/build backend có thể chạy code trong quá trình tạo wheel. `--only-binary=:all:` là một lựa chọn khi có wheel tương thích và đã verify; nếu không, phải thiết kế build native dependency trong môi trường hạn quyền, không thay bằng nguồn tar tùy ý.

## 17. Go modules: nguồn, proxy và checksum database

Go sử dụng `go.mod`/`go.sum` và cơ chế checksum database theo cấu hình, thường hỗ trợ xác minh module nội dung công khai.

```bash
# Trong môi trường build được kiểm soát:
go mod download
go mod verify
```

### 17.1. Cấu hình GOPROXY

Ví dụ qua proxy nội bộ:

```text
GOPROXY=https://gomod-mirror.example.invalid
```

Placeholder này là một nguồn đơn; trong thực tế `GOPROXY` có thể có danh sách và fallback semantics theo dấu phẩy/dấu pipe. Nếu để fallback sang public source ngoài ý muốn, builder có thể vượt allowlist/mirror policy.

### 17.2. Private modules và `GOPRIVATE`

`GOPRIVATE` thông báo patterns module private và ảnh hưởng các cơ chế proxy/sumdb liên quan theo Go tooling. `GONOSUMDB`/`GONOPROXY` có thể tùy chỉnh, nhưng việc bỏ public checksum database đối với private modules cần **trust thay thế**, như repo ACL, signed commits, internal proxy hoặc checksum inventory.

Không dùng `GOSUMDB=off` đại trà để né lỗi. Nếu checksum mismatch, điều tra nguồn module và cache thay vì xóa `go.sum` rồi tái tải tất cả.

### 17.3. Vendor modules và build offline

Có thể chuẩn bị `vendor/` từ nguồn đã được kiểm chứng, sau đó compile với `-mod=vendor` và `RUN --network=none`. Nhưng `vendor/` cũng là dependency input cần review/SBOM; nó không tự an toàn chỉ vì nằm trong repo.

## 18. Maven/Gradle, Cargo và các hệ sinh thái khác

Nguyên tắc giống nhau, nhưng công cụ khác nhau:

| Hệ | Cơ chế thường gặp | Kiểm soát cần |
|---|---|---|
| Maven | `settings.xml` mirrors, repository metadata, dependency tree | Trusted mirrors, plugin repository, checksum policy, signatures/provenance khi áp dụng |
| Gradle | Repository declarations, dependency locking/verification | Verification metadata, plugin portal routing, dynamic version restrictions |
| Cargo | `Cargo.lock`, registry checksums, alternate registries | Trusted registry, git revision pin, build.rs scripts, supply-chain review |
| Ruby Bundler | `Gemfile.lock`, gem sources | Single trusted source/mirror, checksum/signing support theo tooling |
| NuGet/.NET | NuGet config, lock files, package signatures/hash | Package sources/mapping, trusted signers, dependency pinning |

### 18.1. Build plugins cũng có thể tải và chạy code

Không chỉ application dependencies: Maven/Gradle plugins, cargo build scripts, JS install scripts hoặc codegen tools có thể thực thi logic ở build time. Chỉ pin app libraries mà bỏ plugin/toolchain vẫn để ngỏ một đường nguồn.

### 18.2. “Offline mode” không miễn kiểm tra đầu vào

Maven `-o`, Gradle offline hoặc npm offline thường dùng cache local. Cache được ghi bởi một job ít tin cậy vẫn có thể là nguồn rủi ro. Muốn kiểm toán được, gắn cache với repository provenance, cô lập quyền ghi và verify artifact digests.

## 19. Git/source checkout: đúng repository, commit và host identity

Các đường lấy source có thể gồm:

- CI checkout từ Git hosting.
- Docker remote Git context.
- `ADD` Git trong Dockerfile frontend hỗ trợ.
- Submodules và Git LFS.
- Build scripts tự `git clone` một dependency khác.

### 19.1. Vì sao branch/tag chưa đủ?

`main` thay đổi theo thời gian; tag có thể bị di chuyển nếu repository cho phép. Build cần ghi **full commit SHA** đã review và tin repository/publisher theo policy.

### 19.2. Git SSH host key

Khi checkout qua SSH, cần xác minh server host identity. Lấy host key bằng `ssh-keyscan` rồi ngay lập tức tin key đó **qua cùng đường mạng chưa xác thực** chỉ là TOFU, không phải verification độc lập.

Nên pin host key fingerprint/SSH host certificate CA từ kênh đã được phê duyệt, kiểm tra DNS/known_hosts và hạn agent access. Không đặt `StrictHostKeyChecking=no` làm mặc định.

### 19.3. Git credentials

CI deploy key/token nên read-only, tách môi trường và không được gửi vào image layers/logs. Dùng build SSH/secret mounts nếu builder trực tiếp clone private source; ưu tiên CI checkout đã verify với context hẹp khi cần kiểm toán sâu.

### 19.4. Submodules và Git LFS

Pin superproject commit không tự trả lời toàn bộ nguồn remote bên ngoài: submodule commit và LFS object digests cũng cần inventory, ACL và network policy. Kiểm tra có repository phụ hoặc URL redirect ngoài danh sách được phép không.

## 20. Remote binary/URL: hạn source và verify đúng bytes

Một pattern rủi ro:

```dockerfile
# Không khuyến nghị: URL latest không xác định nội dung.
RUN curl -fsSL https://downloads.example.invalid/tool/latest/tool \
    -o /usr/local/bin/tool && chmod +x /usr/local/bin/tool
```

Với file tải về, cần:

1. Chọn release/version đã phê duyệt.
2. Pin SHA-256 từ nguồn tin cậy hoặc signature/provenance.
3. Restrict HTTPS/redirects theo policy, không tắt TLS.
4. Download một lần rồi **verify chính file sẽ dùng**.
5. Kiểm tra archive entries, binaries, licensing, file owner/modes.
6. Không thực thi source không tin cậy trên runner có quyền rộng.
7. Copy artifact cần thiết sang final stage.

### 20.1. Fetch/checksum bằng Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
COPY checksums/vendor-tool.sha256 ./vendor-tool.sha256
RUN set -eu; \
    curl -fsSL --proto '=https' --proto-redir '=https' \
      https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
      -o tool.tar.gz; \
    sha256sum -c vendor-tool.sha256
```

**Đây là mẫu học tập, không chạy nguyên xi**: `example.invalid` không cung cấp file thật và checksum manifest phải được cung cấp bởi quy trình review. Nếu digest sai, build fail; không tự cập nhật checksum mới chỉ để chạy được.

### 20.2. `ADD --checksum`

Một lựa chọn khác khi frontend hỗ trợ:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# SHA-256 placeholder phải thay bằng digest đã xác minh.
ADD --checksum=sha256:<approved-64-hex> \
    https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
    /tmp/tool.tar.gz
```

`ADD --checksum` ràng buộc bytes của HTTP(S) source theo checksum được chỉ định. Nó không chứng minh publisher nếu giá trị hash không có trust, và `ADD` remote URL không mặc định giải nén tar như trường hợp tar local.

### 20.3. Một lệnh nguy hiểm phổ biến

```dockerfile
# KHÔNG KHUYẾN NGHỊ: script từ mạng được chạy trực tiếp khi chưa verify.
RUN curl -fsSL https://install.example.invalid/install.sh | sh
```

Script có thể tải thêm file, thực thi bước phụ, thêm repository keys, truy cập metadata hoặc xử lý secrets. Hãy fetch, verify, review và thực thi trong môi trường được giới hạn. Với tổ chức nghiêm ngặt, cấm pattern “curl pipe shell” trong CI/Dockerfile policy.
## 21. Build secrets: mạng được phép không có nghĩa credential được phép lộ

Build đôi khi cần tải package từ private registry. **Credential được dùng để xác thực đường tải, không phải dữ liệu của image cuối.**

Các hành vi cần tránh:

- Đặt `ARG TOKEN` hoặc `ENV TOKEN` trong Dockerfile và dùng làm bí mật lâu dài.
- `COPY .npmrc`, `pip.conf`, `id_rsa` hoặc `.netrc` chứa credential vào final image.
- Truyền token trong URL có thể xuất hiện ở process list, command history hoặc logs.
- Cho build từ untrusted pull request sử dụng production repository token.
- Cho mọi project dùng chung registry admin credentials.
- Ghi response headers hoặc network debug logs chứa `Authorization` mà không redaction.
- Tải private dependency nhưng không kiểm version/hash vì cho rằng xác thực qua token là đủ.

### 21.1. BuildKit secret mount

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS deps

WORKDIR /app
COPY requirements.lock ./

# File /root/.config/pip/pip.conf được cấp tạm qua secret mount;
# không tự COPY pip.conf có token vào image.
RUN --mount=type=secret,id=pip_private_config,\
target=/root/.config/pip/pip.conf,required=true \
    python -m pip install --require-hashes -r requirements.lock
```

Lệnh chỉ là mẫu cơ chế, không chứng minh `requirements.lock` đã đầy đủ hashes hoặc private index an toàn. Script/package installer vẫn có thể in hoặc sao chép credential ra layer/log nếu bị lạm dụng; secret mount **không tự loại rủi ro đó**.

**Thiết kế quyền tối thiểu:**

1. CI cấp token read-only của một repository/namespace.
2. Token có thời hạn ngắn hoặc được thu hồi sau job.
3. Token chỉ xuất hiện trong step cần tải.
4. Runner được cô lập theo trust level của source.
5. Verify integrity, publisher và lockfile dù tải qua private endpoint.
6. Không export build cache/stage chứa output nhạy cảm sang nơi có quyền rộng.

### 21.2. BuildKit SSH mount

Một private Git repo có thể cần SSH agent:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS sources
RUN apk add --no-cache git openssh-client

# known_hosts phải được chuẩn bị từ host key đã kiểm chứng.
COPY ci/known_hosts /root/.ssh/known_hosts

RUN --mount=type=ssh,required=true \
    git clone --branch v2.4.0 \
      git@git.example.invalid:team/approved-library.git /src/library
```

Đây là ví dụ học tập: URL giả, tag chưa pin full commit, cần bổ sung verify commit/owner và không mang Git repo/key vào runtime. **Không dùng `ssh-keyscan` từ đường mạng chưa được xác thực rồi tin ngay key nhận được**; phải đối chiếu fingerprint/CA trust được phê duyệt.

### 21.3. Token không thay xác minh nội dung

Xác thực thành công với package server chỉ chứng minh quyền truy cập repository. Nếu package publisher hoặc registry bị xâm nhập, server vẫn có thể phân phối binary xấu. Luôn gắn token/ACL với lockfile, checksum/signature và artifact inventory.

## 22. Remote cache và cache mounts: một ranh giới tin cậy dễ bị quên

BuildKit có thể sử dụng local/remote cache; package managers cũng có cache riêng. Cache giúp tăng tốc nhưng có thể làm **inputs không nhìn thấy trực tiếp trong Dockerfile** trở thành yếu tố quyết định output.

### 22.1. Những nguồn cache phổ biến

- BuildKit local cache trên builder.
- OCI registry cache import/export.
- CI cache artifact theo project/branch.
- npm package cache, pip wheel/cache, Go module cache, Maven local repository.
- Shared runner cache.
- Docker layer cache của base/build stages.

### 22.2. Nguy cơ khi share cache quá rộng

- Một job ít tin cậy ghi cache dùng bởi protected release.
- Cache chứa artifact cùng tên nhưng không có digest/source metadata.
- Cache vô tình giữ private source/package hoặc bí mật.
- Pipeline tưởng không tải mạng nên không còn kiểm chứng inputs.
- CI cache key quá rộng giữa source branch/environment.

### 22.3. Biện pháp

- Phân vùng cache theo organization/repo/trust level và quyền ghi/đọc.
- Protected release chỉ import cache theo policy; không tin cache không xác minh.
- Không xuất secrets vào cache.
- Giữ lockfile/hashes/signatures và xác minh package sau cache hit khi hệ hỗ trợ.
- Log cache source, build inputs và image digest.
- Có thời hạn/retention và quy trình quarantine khi nghi ngờ poisoning.
- Không coi `--no-cache` là biện pháp bảo mật thay kiểm chứng nội dung.

### 22.4. Cache mount không phải danh sách phụ thuộc

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-bookworm AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
```

Cache module giúp tối ưu tải, nhưng **các module được phép vẫn do manifest, checksum database và mirror policy quyết định**. Cần biết cache được ghi bởi ai và có bảo đảm integrity không.

## 23. CI runner và BuildKit daemon: đừng cho untrusted code quyền của release

Một Dockerfile không chỉ là tập lệnh copy file: `RUN` có thể thực thi chương trình tùy ý trong build. Install hooks và code generator cũng vậy.

### 23.1. Phân loại job theo độ tin cậy

| Loại job | Input | Chính sách phù hợp |
|---|---|---|
| Untrusted PR/fork | Source chưa review | Runner cô lập, không production secrets, network rất hạn, không publish release |
| Internal development | Source của team, chưa protected | Read-only dependencies, cache có phạm vi, không registry admin |
| Protected release | Commit/tag đã phê duyệt | Controlled egress/mirror, short-lived secrets, ký và publish theo role |
| Security scanning | Artifact/files cần kiểm tra | Tool riêng, không cần registry push hoặc secrets rộng |
| Production deploy | Artifact đã ký/verified | Không chạy Dockerfile untrusted; chỉ pull artifact theo digest |

**Không để một PR từ fork kích hoạt protected build secrets** chỉ vì job cũng có tên `build`.

### 23.2. Chọn builder isolation

- Ephemeral builder/runner cho job nhạy cảm hoặc đầu vào ít tin cậy.
- Dùng rootless builder nơi phù hợp, nhưng không coi rootless giải quyết mọi rủi ro.
- Không mount `/var/run/docker.sock` của host vào job không cần.
- Không bật `security.insecure` hoặc `network.host` entitlement đại trà.
- Hạn quyền host filesystem, metadata services, secret stores và registry credentials.
- Có resource quotas, timeout, audit và cleanup.
- Tách runner production với runner làm thử nghiệm package/code bên ngoài.

### 23.3. Metadata và management endpoints

Một số môi trường cloud có metadata/credential endpoints trong mạng của VM/runner. Không cần dạy endpoint cụ thể để thiết kế kiểm soát: **runner chỉ được truy cập tài nguyên hạ tầng cần cho nhiệm vụ**, mọi luồng tới metadata/management plane khác cần được chặn và giám sát theo kiến trúc cloud.

Khi nghi ngờ untrusted package đã chạy trên runner, xem cả credential cloud/IAM và network logs, không chỉ content của image cuối.

## 24. Build offline/hermetic: khái niệm và giới hạn

**Build offline** nghĩa một phase hoặc toàn bộ pipeline không cần truy cập Internet. **Hermetic build** hướng tới việc kết quả chỉ phụ thuộc tập inputs/môi trường được khai báo, không lấy dữ liệu hoặc trạng thái ngầm từ bên ngoài.

Hai khái niệm liên quan nhưng không đồng nhất:

- Một build dùng local cache có thể offline, nhưng cache không được pin/verify nên khó tái lập.
- Một build từ inputs đã khóa có thể có provenance tốt, nhưng builder vẫn dùng network để pull base từ registry nội bộ.
- Một `RUN --network=none` không chứng minh CI checkout/remote cache/push cũng offline.
- Byte-for-byte reproducibility còn phụ thuộc compiler, timestamps, filesystem ordering và môi trường.

### 24.1. Mẫu pipeline hai giai đoạn

```mermaid
flowchart TB
    M["Manifest / lockfile đã review"]
    FETCH["Job A: egress đến mirror được duyệt"]
    VERIFY["Verify hashes / signatures / source"]
    BUNDLE["Input bundle/wheelhouse/vendor tree có digest"]
    BUILD["Job B: offline compile / install"]
    FINAL["Final image"]
    QA["SBOM + scan + test + provenance"]
    PUB["Publish/registry theo quyền riêng"]
    M --> FETCH --> VERIFY --> BUNDLE --> BUILD --> FINAL --> QA --> PUB
```

### 24.2. Trước khi bật offline, cần chuẩn bị

1. Mọi dependency transitive đã được resolve và lưu.
2. Native wheels/binaries phù hợp OS, CPU, interpreter/ABI.
3. Repository metadata và signing keys cần thiết có mặt nếu dùng package manager.
4. Các install scripts không tải thêm tài nguyên bí mật.
5. Toolchain và base image đã được pin/available.
6. File checksum/lockfile được review và đối chiếu bundle.
7. CI biết job nào được phép egress, job nào bị chặn.
8. Có quy trình cập nhật bundle, quay lại version cũ và xử lý CVE.

Nếu một package thật sự yêu cầu download ở compile phase, hãy xác định đó là **dependency chưa khai báo** cần đưa vào prefetch thay vì lập tức bỏ offline policy.

## 25. Ví dụ thực hành: Python wheelhouse và cài dependency không dùng mạng

Giả sử ứng dụng Python đã có `requirements.lock` với versions/hashes đầy đủ và CI tạo một `wheelhouse` được verify.

### 25.1. Bước chuẩn bị trong CI có kiểm soát

```bash
# Chỉ chạy trong môi trường được cấp quyền tới mirror đã phê duyệt.
# requirements.lock phải pin toàn bộ dependency closure và đủ hashes.
python -m pip download --require-hashes --only-binary=:all: \
  --dest wheelhouse -r requirements.lock
```

Yêu cầu:

- `pip` nhận đúng approved index qua cấu hình CI/mirror.
- Không chứa private index token trong artifact/logs.
- Nếu thiếu wheel tương thích, lệnh có thể fail; không tự tải sdist nguồn khác không review.
- Review/checksum toàn bộ wheelhouse và nguồn mirror.
- Bundle được chuyển vào build context bằng kênh có ACL và checksum.

### 25.2. Dockerfile cài từ local files

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS deps
WORKDIR /build

COPY requirements.lock ./
COPY wheelhouse/ ./wheelhouse/

# Chỉ dùng local wheels; không truy cập package index.
RUN --network=none \
    python -m pip install --no-index \
      --find-links=/build/wheelhouse \
      --require-hashes \
      -r /build/requirements.lock

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
# Ví dụ chưa là final image hoàn chỉnh:
# Cần chọn cách copy environment/runtime dependencies phù hợp.
COPY app/ ./app/
CMD ["python", "-m", "app"]
```

**Cảnh báo quan trọng về tính hoàn chỉnh:** Ví dụ phía trên chỉ thể hiện **bước cài offline ở `deps`**, không copy các package Python đã cài sang `runtime`. Với dự án thực tế, cần tạo virtual environment/installation target trong stage deps rồi copy sang runtime có cùng Python/OS/architecture, hoặc cài offline ngay trong final stage, sau đó kiểm tra site-packages và entrypoint. Không dùng ví dụ nguyên xi làm cấu hình triển khai production.

### 25.3. Biến thể chức năng đầy đủ hơn với virtualenv

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS builder
WORKDIR /build
COPY requirements.lock ./
COPY wheelhouse/ ./wheelhouse/

RUN --network=none \
    python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-index \
         --find-links=/build/wheelhouse \
         --require-hashes -r requirements.lock

FROM python:3.13-slim-bookworm AS runtime
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY app/ ./app/
USER 10001:10001
CMD ["python", "-m", "app"]
```

Mẫu vẫn giả định source `app/` tồn tại, dependency đủ wheel và không cần dynamic OS libraries ngoài base. Base builder/runtime nên cùng family/phiên bản/architecture; trong production pin digests và test final image, user permissions, TLS/DNS, signals và startup. Không copy secrets hoặc cache.

### 25.4. Vì sao dùng đồng thời `--no-index` và `--network=none`?

- `--no-index` giới hạn **hành vi resolver của pip**.
- `--find-links` trỏ tới kho local.
- `--require-hashes` ràng buộc **bytes được cài** theo manifest.
- `--network=none` giới hạn **network của process RUN**, kể cả code phụ cố gọi mạng.
- Mirror/proxy/runner isolation kiểm soát **giai đoạn fetch phía trước**.

Đó là nhiều lớp, không phải bốn cách viết cùng một kiểm soát.

## 26. Ví dụ thực hành: Go build với vendor dependencies

Khi source Go đã có `go.mod`, `go.sum` và `vendor/` được cập nhật/kiểm chứng bởi CI:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-bookworm AS builder
WORKDIR /src

COPY go.mod go.sum ./
COPY vendor/ ./vendor/
COPY cmd/ ./cmd/
COPY internal/ ./internal/

# Compiler không cần tải Go modules từ mạng trong step này.
RUN --network=none \
    CGO_ENABLED=0 go build -mod=vendor -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=builder --chown=65532:65532 /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Các điều kiện:

- `vendor/` được tạo từ dependencies đã được phê duyệt; cần review và SBOM.
- Các package cần cho compile đều đã có; project thật có thể có directory khác ngoài `cmd/`, `internal/`.
- `CGO_ENABLED=0` không phù hợp mọi ứng dụng Go.
- Base version/digest cần được duy trì, kiểm tra runtime compatibility.
- `RUN --network=none` chỉ hạn compile step, không chặn `FROM` pulls.
- Final artifact phải được test ở CPU/OS và runtime thật.

Nếu code generator hoặc linker phát sinh nhu cầu tải network, prefetch nguồn đó hoặc chứng minh một ngoại lệ giới hạn, không bỏ kiểm soát cho toàn build.

## 27. CI policy: tự động hóa thay vì chỉ viết guideline

Một tổ chức cần quy tắc có thể kiểm tra:

| Policy | Gợi ý cách triển khai | Lỗi cần chú ý |
|---|---|---|
| Registry allowlist | Builder mirror/config/CI policy | Không kiểm external `COPY --from` |
| Không dùng `:latest` ở release | Dockerfile lint/manifest check | Source động ngoài Dockerfile |
| Hash/commit bắt buộc với remote artifacts | CI source review + artifact manifest | Hash không đến từ nguồn tin cậy |
| Không dùng insecure TLS flags | Dockerfile/script lints | Config trong package manager cũng có thể bypass |
| Không cho broad host networking | BuildKit entitlement policy | Runner/daemon ngoài kiểm soát |
| Protected build secrets | CI environment permissions | Untrusted PR nhận cùng token |
| Hạn install scripts/network phase | Build stages + egress proxy | DevDeps/tool plugins cũng chạy code |
| Local/offline compile khi khả thi | `RUN --network=none` + vendor input | Cache không được verify |
| SBOM/scan final digest | CI artifact gates | Scanner coverage và database age |
| Provenance/signature | Protected publisher identity | Tin chữ ký không kiểm owner |

### 27.1. “Deny by default” phải có đường mở hợp lệ

Nếu một package mới cần upstream hợp lệ:

1. Developer gửi dependency name, source, owner, release version và digest.
2. Security/platform review publisher, license, advisory và cần thiết.
3. Mirror/proxy được cập nhật theo approval.
4. CI kiểm thử package, network và vulnerability scanning.
5. Rule có thời hạn/review và audit.
6. Sử dụng artifact đã được promotion trong release.

Nếu mọi thay đổi đều phải bỏ firewall, chính sách sẽ bị vô hiệu hóa trên thực tế. Mục tiêu là **mở đúng thứ cần thiết qua quy trình rõ ràng**, không chặn vô hạn.

### 27.2. Policy as code ở nhiều cấp

- Source/Dockerfile lint để nhận diện URLs, `--network=host`, `curl | sh`.
- CI control để phân tách credentials/protected branches.
- Proxy để enforce destinations, traffic rate và logging.
- Artifact repo để kiểm package allowlist/immutability.
- Image registry để gắn provenance/digest/signatures.
- Kubernetes admission để chấp nhận runtime image từ nguồn được duyệt.

Chỉ Kubernetes admission sẽ không thấy hết network requests từng xảy ra ở build nếu provenance/egress logs không được lưu.

## 28. Logging và audit: quan sát luồng mạng lúc build

Những dữ liệu có ích:

- CI job/run ID, source commit, branch/tag và runner identity.
- Builder ID/driver, base image digest, frontend version.
- DNS query hoặc proxy hostname, destination IP/port, timestamp.
- Repository/package name/version/resolved URL khi tool có.
- Redirect chain hoặc upstream mirror liên quan.
- Artifact checksum/signature verification result.
- Credential role/scope được dùng (không log secret value).
- Remote cache source/digest và cache hit provenance.
- Final image digest, SBOM, scan report, publisher signature.

### 28.1. Các giới hạn của log

- DNS query không chứng minh request HTTP nào đã xảy ra.
- HTTPS traffic có thể không lộ path/query nếu chỉ thu network metadata.
- Proxy logs có thể thiếu các kết nối đi trực tiếp, trừ khi firewall chặn bypass.
- Package manager có thể dùng cache, nên “không thấy fetch” chưa chứng minh dependency không tồn tại.
- Service mesh/observability của Pod runtime không tự ghi network của buildkitd.
- Timestamp và timezone không đồng bộ có thể làm correlation sai.

### 28.2. Cảnh báo cần ưu tiên

- Builder release gọi endpoint mới ngoài allowlist.
- Package manager đổi index hoặc registry URL.
- Bất ngờ có request tới host quản trị/metadata/private control plane.
- `RUN --network=host` hoặc entitlement mới được kích hoạt.
- Repo signing key hoặc CA trust thay đổi không có change record.
- Hash/checksum mismatch.
- Install script chạy command/network ngoài quy trình.
- Cache import từ nguồn/role không thuộc trust tier.
- Push image khi thiếu provenance/SBOM gates hoặc publisher identity sai.

### 28.3. Bảo vệ log

Đừng log `Authorization` headers, token trong URL, private key, env dumps hoặc source code nhạy cảm. Audit evidence cần immutable/append-only hoặc hạn quyền sửa đối với những chủ thể đang bị giám sát; quy định retention và truy cập phù hợp.

## 29. Troubleshooting: lỗi mạng hay lỗi nguồn?

| Triệu chứng | Nhóm nguyên nhân có thể | Cách kiểm tra an toàn |
|---|---|---|
| `Temporary failure in name resolution` | DNS resolver/proxy/network policy | Xác định namespace/job, DNS và approved hostname |
| TLS `unknown authority` | CA/trust store/inspection proxy | Kiểm tra certificate chain và đúng tiến trình |
| HTTP 403/401 | Token thiếu quyền, expired, repo ACL | Kiểm scope, short-lived identity, audit |
| HTTP 404 | Package/version không tồn tại hoặc sai URL | Release manifest, repo path, snapshot |
| Timeout tới upstream | Firewall/proxy/mirror outage | Egress log, health mirror, approved reroute |
| Checksums mismatch | Artifact khác, cache, upstream thay, compromise | So expected/observed và publisher evidence |
| APT `NO_PUBKEY`/invalid signature | Key rotate, clock, repo metadata, compromise | Xác minh key fingerprint; không bypass |
| pip dependency từ public index | Resolver/multiple indexes | Kiểm config `--extra-index-url`/proxy routing |
| npm lifecycle script lỗi offline | Script phụ thuộc URL chưa khai báo | Review script/dependency và prefetch nguồn |
| Go module fetch ở `--network=none` | Vendor/cache thiếu, module resolution cần network | Validate module graph/vendor, không bỏ flag ngay |
| `FROM` vẫn tải từ registry | Builder resolver ngoài `RUN` | Kiểm mirror/buildkitd/registry access |
| `ADD URL` còn egress | Remote source xử lý ở builder | Pin/checksum, kiểm builder egress policy |
| Build cache trả output cũ | Cache key/scope, mutable inputs | Check cache provenance, digest, rebuild controlled |

### 29.1. Trình tự chẩn đoán chung

1. Xác định **lệnh và phase** lỗi: checkout, resolver, `RUN`, cache, scan hay push.
2. Xác định **tiến trình nào** mở kết nối.
3. So URL/hostname/port với inventory.
4. Xác minh DNS/route/proxy/CA/credentials theo đúng lớp.
5. So version/digest/signature với approved manifest.
6. Kiểm cache, lockfile và environment differences.
7. Khắc phục **đúng lớp**, test lại với controls vẫn được bật.
8. Ghi change/incident evidence và cập nhật runbook.

### 29.2. Không sửa bằng cách nới quyền đại trà

Khi build không lấy được package, tránh lập tức:

- Cho runner egress ra toàn Internet.
- Chuyển `--network=none` sang host.
- Tắt SSL/certificate validation.
- Tắt APT/RPM signature checks.
- Xóa lockfile/checksums.
- Dùng registry admin token.
- Copy local `.npmrc` hoặc SSH private key vào image.

Những workaround này làm giảm khả năng truy vết và thường mở ra rủi ro mới ngoài lỗi ban đầu.

## 30. Case study A — Build vẫn gọi Internet dù `RUN --network=none`

**Bối cảnh:** Đội triển khai `docker build --network=none` và thấy firewall ghi request tới registry cùng một domain CDN.

**Giả thuyết:**

- Base image `FROM` chưa có trong cache/được resolve.
- Dockerfile frontend `# syntax=...` được pull.
- `ADD` remote URL tạo fetch ngoài `RUN`.
- Buildx import remote cache.
- CI checkout/push nằm ngoài Dockerfile steps.

**Điều tra:**

1. Ghi CI job ID, builder driver và Dockerfile stages.
2. Nối network event với process/daemon identity.
3. Tách `RUN` traffic khỏi image/context/cache resolver.
4. So nguồn với approved inventory.
5. Áp mirror/registry allowlist, pin digests và tắt remote inputs không cần.
6. Test lại offline phase mà không nới network cho `RUN`.

**Bài học:** Build step offline không tương đương mọi hoạt động của builder offline.

## 31. Case study B — Private package bị thay bằng public package trùng tên

**Bối cảnh:** Python project dùng `--index-url` private và `--extra-index-url` public. Một dependency được giải quyết từ public source ngoài dự kiến.

**Rủi ro:** Name/version resolution không tự đảm bảo private index được ưu tiên tuyệt đối. Nếu package public phù hợp hơn theo resolver, code không được duyệt có thể vào image.

**Khắc phục:**

- Dùng một trusted internal proxy/index có policy phân tách private/public sources.
- Pin exact version và hashes toàn dependency closure.
- Review repository URL, publisher, lockfile diff.
- Chặn public fallback nếu không có lý do.
- Xóa/rotate credentials nếu build đã chạy code nghi vấn.
- Rebuild với artifact đã promotion và test scan/provenance.

**Bài học:** Allowlist domain PyPI không đủ; phải giới hạn **package identity và index routing**.

## 32. Case study C — Build muốn tắt signature verification khi mirror lỗi

**Bối cảnh:** APT mirror nội bộ lỗi `InRelease`/signature. Developer đề xuất thêm `--allow-unauthenticated` để không chậm release.

**Phân tích:** Đây có thể là key rotation, clock skew, corrupted metadata, proxy cache hoặc upstream incident. Bỏ xác thực có thể cho phép nhận package từ nguồn không đúng hoặc bytes không được xác minh.

**Đường xử lý:**

1. Dừng publish.
2. Thu logs/check fingerprint và clock.
3. Xác minh key/repository ownership với thông báo đáng tin.
4. Kiểm tra mirror sync, cache và metadata consistency.
5. Cập nhật key qua change review nếu hợp lệ.
6. Chạy lại scan/test từ artifact/digest mới.
7. Ghi incident/exception nếu có ảnh hưởng service.

**Bài học:** Tính sẵn sàng của mirror phải được giải quyết bằng HA/cache/rollback, không bằng tắt trust.

## 33. Case study D — Install script gọi URL khác trong builder

**Bối cảnh:** npm package được pin integrity theo lockfile nhưng lifecycle script lại tải binary từ một CDN không có trong inventory.

**Điều tra:**

- Script chạy ở phase nào, dưới UID nào?
- Mạng runner cho phép tới CDN không?
- Binary tải về có checksum/signature và version cụ thể không?
- Có ghi token vào log/cache hoặc đọc CI secrets không?
- Final image có copy binary từ script này không?
- Có dependency alternative không cần install script không?

**Biện pháp:**

- Ưu tiên prebuilt artifact đã kiểm chứng và lưu mirror.
- Hạn egress trong dependency install phase.
- Dùng `--ignore-scripts` nếu tương thích sau test.
- Tách untrusted install scripts vào runner cô lập, không có release credentials.
- Pin/bổ sung binary artifact vào dependency manifest.

**Bài học:** Lockfile integrity ràng buộc package tarball, không bảo đảm không có **network side effects** sau giải nén.

## 34. Case study E — Runner/cache chung giữa fork PR và production

**Bối cảnh:** Untrusted PR và protected release cùng sử dụng một cache repo và runner có secrets đọc package/private registry.

**Rủi ro:** Nếu untrusted job có khả năng ghi nội dung được protected build tin hoặc truy cập credentials, phạm vi ảnh hưởng có thể vượt quá PR.

**Khắc phục:**

- Tách runner/cache/credentials theo trust tier.
- Protected release không import cache writable bởi untrusted context, trừ khi có verification và isolation.
- Chỉ cho PR read-only public dependencies hoặc trusted mirror.
- Không cấp release sign/push rights cho PR.
- Kiểm tra provenance, SBOM và final digest độc lập.

**Bài học:** Ngay cả khi outbound network bị hạn, **cache và artifact import** vẫn là đầu vào phải kiểm soát.

## 35. Lab A — Vẽ bản đồ nguồn và egress của một project

> **Điều kiện:** chỉ làm trên repository/runner được phép. Không yêu cầu chạy command truy cập mạng hay production secrets.

**Đề bài:** Một Dockerfile có `FROM` Node, `npm ci`, `ADD` binary HTTPS và `COPY --from` external image. CI dùng `docker buildx` và push registry.

Tạo bảng:

| Phase | Process | Source | Destination | Control | Evidence |
|---|---|---|---|---|---|
| CI checkout | Git client | Git repo | Runner source dir | Full commit, host auth | Commit + job log |
| Builder resolve | BuildKit | Base registry | Base layers | Digest + registry trust | Digest |
| `RUN npm ci` | npm in build stage | Internal npm proxy | node_modules | Lockfile/integrity | Package inventory |
| `ADD URL` | Builder resolver | Vendor URL | Build filesystem | SHA-256/publisher trust | Checksum record |
| `COPY --from` | Builder resolver | External image | Runtime executable | Image digest/signature | Provenance |
| Publish | CI/publisher | Final image | Registry | Push role + signing | Final digest |

**Nhiệm vụ:**

1. Bổ sung hostname/port, owner và credential scope.
2. Xác định nơi có thể dùng `RUN --network=none`.
3. Xác định traffic ngoài phạm vi `RUN`.
4. Chỉ ra ít nhất hai dependency cần pin.
5. Đề xuất một điểm enforce egress ngoài Dockerfile.
6. Viết checklist review khi có thêm package mới.

**Đáp án hướng dẫn:** Không thể dùng `RUN --network=none` để thay firewall builder resolver; dùng mirror cho registries/URL, pin inputs và build offline cho bước chỉ đọc artifacts.

## 36. Lab B — Chứng minh bước build không cần network

Dùng một context giả lập chứa tệp `input.txt` vô hại và Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS lab
WORKDIR /work

COPY input.txt ./
RUN --network=none \
    test -s input.txt && cp input.txt verified.txt
```

### Thực hiện trong lab

1. Tạo file `input.txt` không nhạy cảm.
2. Build trên máy được phép, chuẩn bị base image trước nếu yêu cầu **không có traffic tổng thể**.
3. Xác minh bước `RUN --network=none` hoàn tất mà không tải dependencies.
4. Quan sát traffic của builder/runner để phân biệt `FROM` pull và `RUN` step.
5. Ghi log, digest và kết quả, không chỉ ảnh chụp “build successful”.

**Kết luận:** Bước `RUN` không cần network nếu có đủ inputs. Nhưng nếu builder phải pull `alpine` để xử lý `FROM`, bạn vẫn có thể thấy network dù RUN hoàn toàn offline.

## 37. Lab C — Thiết kế wheelhouse offline và review nguồn pip

**Input:** `requirements.lock` pin toàn bộ versions/hashes và một `wheelhouse/` được CI tạo từ internal PyPI proxy.

**Yêu cầu:**

1. CI fetch packages từ approved mirror, không dùng public fallback tùy ý.
2. Verify hashes và scan packages.
3. Lưu wheelhouse artifact/digest với ACL.
4. Dockerfile cài bằng `--no-index --find-links --require-hashes`.
5. Bật `RUN --network=none` khi cài offline.
6. Kiểm chứng final image chạy dưới UID non-root.
7. Scan final digest và ghi provenance.

**Chẩn đoán:** Nếu pip báo “No matching distribution found”, kiểm tra wheel availability, Python ABI/platform và lockfile trước khi nới network. Nếu một package có install hook cần fetch, đưa artifact phụ vào inventory/preparation.

## 38. Lab D — Triaging sự cố tải package theo lớp

Nhóm được giao bốn kết quả lỗi:

```text
1. DNS lookup failure for approved mirror
2. TLS unknown CA from build process
3. Repository signature verification failed
4. SHA-256 mismatch for vendor binary
```

**Bảng trả lời mong đợi:**

| Lỗi | Phải xác minh điều gì? | Không làm gì? |
|---|---|---|
| DNS | Runner DNS, proxy, hostname allowlist | Đổi sang host tùy ý |
| TLS | Chain, CA trust của tiến trình, proxy inspection | `curl -k`, tắt strict SSL |
| Repo signature | Key fingerprint, rotation, clock, metadata | Bật unsigned/trusted=yes |
| Hash mismatch | Expected/observed, publisher, mirror cache | Auto-accept hash mới |

Bài lab đạt khi người học xác định **đúng lớp điều khiển** và đưa ra khắc phục giữ nguyên verification.

## 39. Lab E — Kiểm thử thay đổi dependency theo policy

Một developer đề xuất thêm thư viện mới, tải từ `https://packages.example.invalid`:

**Mẫu đánh giá:**

```text
CHANGE-ID:
Workload / builder / source commit:
Dependency package/artifact:
Business justification:
Owner:
Registry/URL + protocol:
Required CI job/stage:
Approved origin and publisher identity:
Version and immutable hash/commit:
Signature/trust root:
Network allowlist rule required:
Build token scopes:
Install/build scripts:
Cache isolation:
SBOM/CVE/license status:
Functional test:
Exception expiry and reviewer:
Rollback artifact digest:
```

Phân tích trường hợp thiếu `owner`, không có hash hoặc phải mở toàn Internet: chưa đủ thông tin để approve production build. Yêu cầu hoàn thiện input và lựa chọn mirror/CI prefetch.

## 40. Sơ đồ quyết định nhanh khi build cần mạng

```mermaid
flowchart TD
    START["Một bước build muốn dùng network"]
    NEED{"Có thật sự cần fetch ở bước này?"}
    LOCAL["Dùng bundle/vendor/local input<br/>RUN --network=none"]
    ORIGIN{"Nguồn nằm trong approved inventory?"}
    REVIEW["Mở dependency/source review"]
    MIRROR{"Đã có mirror/proxy được duyệt?"}
    FETCH["Fetch qua egress được kiểm soát"]
    VERIFY{"Checksum/signature/trust PASS?"}
    STOP["Fail closed + điều tra"]
    BUILD["Build/test từ input đã verify"]
    QA["SBOM + scan + final digest provenance"]
    START --> NEED
    NEED -->|"Không"| LOCAL --> BUILD
    NEED -->|"Có"| ORIGIN
    ORIGIN -->|"Không"| REVIEW --> MIRROR
    ORIGIN -->|"Có"| MIRROR
    MIRROR -->|"Có"| FETCH
    MIRROR -->|"Không"| REVIEW
    FETCH --> VERIFY
    VERIFY -->|"Không"| STOP
    VERIFY -->|"Có"| BUILD --> QA
```

Quy trình có thể bổ sung bước signed repo verification, package-namespace routing hoặc security exception tùy hệ sinh thái. Đừng để nhánh “không có mirror” trở thành “bỏ qua mọi xác minh”.

## 41. Những ngộ nhận thường gặp

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Bật `RUN --network=none` là Docker build hoàn toàn offline.” | Chỉ giới hạn chính `RUN` step; `FROM`, `ADD` remote, context/cache có thể gọi network riêng. |
| “Kubernetes NetworkPolicy bảo vệ mọi CI build.” | Chỉ bảo vệ network thuộc workload/Pod được CNI quản lý theo phạm vi policy, không tự bảo vệ builder bên ngoài. |
| “Cho phép domain chính thức là đủ.” | Domain có nhiều packages và mutable refs; cần xác minh package identity/hash/signature. |
| “HTTPS là bằng chứng publisher package sạch.” | TLS bảo vệ kết nối, không chứng minh code an toàn hoặc version đúng. |
| “Mirror nội bộ tự làm mọi dependency đáng tin.” | Mirror cần trust, checksum, ACL, immutability và scan. |
| “`--network=host` giúp build ổn định nên nên bật mặc định.” | Host networking mở rộng quyền và phải có entitlement/review. |
| “Không thấy request network nên không có dependency ngoài.” | Cache và prefetch có thể đã cung cấp dependencies. |
| “npm lockfile ngăn mọi truy cập mạng khác.” | Install scripts có thể tải thêm dữ liệu, registry mapping vẫn cần kiểm soát. |
| “pip private index sẽ luôn ưu tiên hơn extra public index.” | Resolver có thể chọn candidate theo quy tắc; dependency confusion là rủi ro. |
| “Go `GOSUMDB=off` chỉ giúp tăng tốc.” | Nó tắt một cơ chế xác minh quan trọng đối với modules tương ứng. |
| “Cache nhanh là cache tin cậy.” | Cache cần nguồn/provenance/scope kiểm chứng. |
| “Bỏ signature verification giúp khắc phục outage an toàn.” | Làm mất trust root; cần khắc phục mirror/key/clock đúng cách. |
| “Rootless builder không thể lộ secrets.” | Isolation hạn quyền nhưng job vẫn có thể đọc secret được cấp cho nó. |
| “Chữ ký image đảm bảo không tải artifact xấu lúc build.” | Signature/provenance cần chính sách publisher và input verification; signed image vẫn có thể chứa dependency độc hại. |
| “Ghim digest là không cần rebuild.” | Digest cố định content, không tự nhận các bản vá mới. |

## 42. Checklist bảo vệ network và dependency của Docker build

### Đầu vào và nguồn

- [ ] Inventory mọi `FROM`, external `COPY --from`, `ADD` remote và Git contexts.
- [ ] Package versions, image digests, Git commits và vendor hashes được pin theo policy.
- [ ] Mọi nguồn có owner, publisher và trust root rõ.
- [ ] Không dùng mutable `latest`, branch/tag tùy ý cho protected release.
- [ ] Không có package/index/repository ngoài allowlist.
- [ ] Đã review transitive dependencies và install/build scripts.
- [ ] Không tự sửa hash/key để làm CI qua.

### Mạng, builder và CI

- [ ] Egress policy được áp ở đúng layer: runner, buildkitd, `RUN`, proxy và registry.
- [ ] `RUN --network=none` được dùng ở compile/test/install offline khi phù hợp.
- [ ] `RUN --network=host` và `security.insecure` không được cấp đại trà.
- [ ] Không để untrusted PR dùng protected release credentials.
- [ ] Runner, caches và remote cache imports tách theo trust tier.
- [ ] Metadata/management endpoints không bị truy cập ngoài nhu cầu.
- [ ] Network allowlist có owner, expiry/review và audit.
- [ ] DNS, proxy, CA/trust store được cấu hình đúng mà không bypass TLS.

### Secrets và package managers

- [ ] APT/RPM/APK repository signature checks không bị vô hiệu hóa.
- [ ] npm registry scopes, pip index routing, Go module proxy/checksum được review.
- [ ] Secrets được cấp qua scoped mounts/CI, không qua image layers/logs.
- [ ] Build credentials có thời hạn và quyền tối thiểu.
- [ ] Package caches có provenance và quyền ghi đúng.
- [ ] Install scripts không tải arbitrary URLs không được duyệt.
- [ ] Offline bundle được quét, verify và có retention/rollback.

### Artifact và vận hành

- [ ] SBOM/vulnerability scan của **final image digest** đã lưu.
- [ ] Provenance ghi source commit, builder identity và các input digests quan trọng.
- [ ] Registry push/pull/signing roles có phân quyền rõ.
- [ ] Runtime image không mang tool/credential build không cần.
- [ ] Kubernetes Pod security, secrets, RBAC/IAM và network policy được kiểm tra riêng.
- [ ] Có egress/audit logs đủ để nối request với CI job.
- [ ] Hash/signature/network anomaly làm fail publish và được điều tra.
- [ ] Có quy trình cập nhật dependency/base digest và rebuild khi CVE.
- [ ] Đã diễn tập rollback bằng digest khi upstream/mirror bị compromise.

## 43. Mẫu kiểm toán một build

```text
BUILD-EVIDENCE-ID:
SERVICE_NAME / workload:
Source repository + commit:
CI job/run ID + time:
Builder type/version/runner identity:
Trust tier: PR / internal / protected release
Dockerfile path + effective frontend:
Base image digests:
Remote ADD / external COPY --from sources:
Package repositories/indexes:
Internal mirror/proxy identity:
Allowed egress destinations and ports:
Observed DNS/proxy/registry access logs:
Lockfile/package versions + hashes:
Signature/trust-key verification:
Git commit/SSH host verification:
Build cache sources and trust:
Build secrets scope and retention:
Phases with RUN --network=none:
Exceptions (reason, approver, expiry):
Final image digest:
SBOM + vulnerability scan result:
Functional/security tests:
Provenance/signature verification:
Deployment digest and rollback:
Result: PASS / INVESTIGATE / BLOCKED
```

Lưu kết quả dưới ACL/retention theo chính sách. Không đưa API token, private SSH key, proxy password, application secret hay customer data vào báo cáo.

## 44. Thuật ngữ quan trọng

- **Build egress:** luồng network ra ngoài từ runner/builder và build steps.
- **BuildKit daemon:** thành phần thực hiện build graph, resolver, cache và Dockerfile operations.
- **Build stage:** một giai đoạn Dockerfile có `FROM` và các chỉ thị build riêng.
- **`RUN --network=none`:** hạn network của một lệnh RUN; loopback có thể vẫn tồn tại trong namespace cô lập.
- **`network.host` entitlement:** quyền cần cho host network mode của BuildKit trong cấu hình hỗ trợ.
- **Remote context:** source/context được builder nhận qua URL/Git thay vì thư mục local.
- **Artifact proxy/mirror:** điểm trung gian được quản trị để lưu, kiểm soát và phục vụ dependency.
- **Dependency confusion:** resolver chọn package từ nguồn sai do trùng tên/namespace.
- **Typosquatting:** package có tên gần giống để đánh lừa người dùng.
- **Trusted repository:** repository với owner, keys, ACL và verification policy xác định.
- **Lockfile:** manifest xác định versions/dependency metadata theo ecosystem.
- **Integrity hash:** digest dùng để so đúng bytes đã phê duyệt.
- **Signature verification:** xác minh dữ liệu theo signing identity và trust root.
- **Provenance/attestation:** bằng chứng về nguồn và quy trình tạo artifact.
- **SBOM:** danh mục thành phần của image/artifact theo khả năng scanner.
- **Immutable digest:** tham chiếu định danh nội dung, thay vì tag có thể trôi.
- **Hermetic build:** build hướng tới sử dụng đầu vào được khai báo/khóa, không phụ thuộc dữ liệu ngoài ngầm.
- **Offline build phase:** một bước/giai đoạn không cần truy cập mạng.
- **TOCTOU:** dữ liệu có thể thay đổi giữa thời điểm kiểm tra và thời điểm sử dụng.
- **Cache poisoning:** đầu ra/cache bị thay có chủ đích dẫn đến build dùng nội dung sai.
- **Trust tier:** cấp độ tin cậy khác nhau cho PR, development và protected release.
- **Fail closed:** dừng xử lý khi verification/policy không đạt.
- **Least privilege:** chỉ cho phép network, file, identity và credentials tối thiểu.
- **Defense in depth:** nhiều lớp độc lập nhằm giảm tác động của một lỗi.

## 45. Tài liệu tham chiếu để xác minh phiên bản công cụ

Khi triển khai trên môi trường thật, đối chiếu tài liệu **đúng frontend/engine/package manager version**:

- Dockerfile reference — `RUN --network`, `COPY`, `ADD`, secret/cache mounts: https://docs.docker.com/reference/dockerfile/
- Docker Build secrets: https://docs.docker.com/build/building/secrets/
- Docker build context và remote contexts: https://docs.docker.com/build/concepts/context/
- Docker Buildx build options/entitlements: https://docs.docker.com/reference/cli/docker/buildx/build/
- pip installation/index/no-index: https://pip.pypa.io/en/stable/cli/pip_install/
- pip hash checking: https://pip.pypa.io/en/stable/topics/secure-installs/
- Go module authentication: https://go.dev/ref/mod#authenticating
- npm `ci`: https://docs.npmjs.com/cli/commands/npm-ci

Các đường link là nguồn tham khảo kỹ thuật cho cách cấu hình; việc chọn phiên bản/toolchain, chính sách mạng và nhà cung cấp phải được tổ chức phê duyệt. Các URL `example.invalid` trong ví dụ **cố ý không trỏ tới dịch vụ thật**.

## 46. Tổng kết: kiểm soát đường mạng và kiểm soát thứ được tải là hai việc phải làm cùng nhau

Một Docker build an toàn không được đánh giá chỉ bằng trạng thái CI xanh hoặc độ nhỏ của final image. Cần chứng minh **builder có thể liên lạc tới đâu**, **nội dung nào đi qua đường đó** và **artifact cuối đã được kiểm chứng thế nào**.

Bảy nguyên tắc cần ghi nhớ:

1. **Lập bản đồ mọi nguồn:** `FROM`, `ADD` remote, `COPY --from` external image, Git contexts, package managers, remote cache và publish.
2. **Đặt kiểm soát đúng tầng:** `RUN --network=none` hạn network của RUN, nhưng không thay runner/buildkitd firewall, proxy hoặc registry policy.
3. **Hạn network theo chức năng:** fetch ở phase được duyệt; compile/test offline khi có đủ local inputs; không bật host/insecure entitlements mặc định.
4. **Tin đúng nguồn, đúng bytes:** package repository signatures, exact versions/lockfiles, checksums, full commits, image digests và publisher provenance.
5. **Cô lập runner, secrets và cache:** protected build có credential ngắn hạn; untrusted input không được dùng chung quyền phát hành.
6. **Có bằng chứng và khả năng khôi phục:** lưu egress logs, artifact inventory, SBOM/scan, final image digest và rollback plan.
7. **Thất bại an toàn:** network denial, TLS/key/signature mismatch hoặc checksum khác phải dẫn tới chẩn đoán đúng lớp, không nới quyền hay tắt verification để tiếp tục.

**Thông điệp cốt lõi:** Build bảo mật không có nghĩa “không bao giờ dùng Internet”, mà là **chỉ dùng network ở đúng bước, đến đúng nguồn, lấy đúng artifact đã được phê duyệt và chứng minh điều đó bằng dữ liệu kiểm toán**. Khi kết hợp nguyên tắc này với thiết kế image tối giản, registry đáng tin, Kubernetes least privilege và giám sát runtime, đội DevSecOps giảm được cả rủi ro chuỗi cung ứng lẫn phạm vi ảnh hưởng khi một dependency hoặc builder bị xâm nhập.



