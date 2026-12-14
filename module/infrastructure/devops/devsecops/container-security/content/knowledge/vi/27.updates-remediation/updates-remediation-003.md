# Kiểm tra tác động khi cập nhật gói hệ điều hành và thư viện

## 1. Bài toán: vá lỗ hổng nhưng không làm hỏng workload

Một thông báo bảo mật yêu cầu cập nhật **OpenSSL, glibc, ca-certificates, zlib**, một thư viện Python/Java/Node.js hoặc base image đang được sử dụng trong container. Thay package tưởng đơn giản nhưng có thể kéo theo thay đổi API/ABI, dependency transitive, TLS, locale, timezone, startup, memory hoặc hành vi của ứng dụng khi chạy trên Kubernetes. Ngược lại, trì hoãn mọi cập nhật vì sợ regression cũng kéo dài thời gian phơi nhiễm trước CVE đã có bản vá.

Đối với module **DEVSECOPS_CONTAINER_SECURITY**, bảo mật container phải được kiểm soát xuyên suốt **thiết kế image → build → scan lỗ hổng/SBOM → ký và phân phối qua registry → chạy Pod → giám sát runtime → ứng phó/khắc phục**. Vì vậy kết quả của một lần update không chỉ là “package version mới hơn”, mà phải trả lời đồng thời:

1. **Rủi ro bảo mật nào được giảm?** Lỗ hổng có thực sự ảnh hưởng package và phiên bản được triển khai hay không; advisory vendor xác nhận điều gì?
2. **Thành phần nào thay đổi?** Base image digest, OS packages, runtime, app libraries, transitive dependencies, cấu hình và tài nguyên Pod.
3. **Tính tương thích còn được giữ không?** API/ABI, TLS, database, serialization, file permissions, kiến trúc CPU, gVisor/seccomp, startup probes.
4. **Có bằng chứng kiểm thử nào?** Unit/integration/contract/e2e, security scan, SBOM diff, runtime test, resource/SLO và test âm.
5. **Có thể phát hành và hoàn tác an toàn không?** Image bất biến theo digest, canary/rolling update, quan sát, quyền điều khiển rollout và rollback.

Bài này thuộc chương **Cập nhật và khắc phục**, có chủ đề trực tiếp là **“Kiểm tra tác động khi cập nhật gói hệ điều hành và thư viện”**. Không chỉ học lệnh nâng version, người học cần xây được **hồ sơ tác động** để quyết định promote, hold, khắc phục bổ sung hoặc chấp nhận rủi ro có thời hạn.

### Mục tiêu học tập

Sau bài, người học có thể:

- Tách cập nhật **OS package trong image**, **language-level dependencies**, **base image**, **runtime/kernel/node OS** và **vulnerability DB**.
- Liệt kê dependencies và provenance bằng SBOM, package managers, lockfiles, image digest, app release và registry records.
- Xác minh tính áp dụng của CVE, **vendor backport**, fix availability, severity, exploitability và ảnh hưởng tới workload.
- So sánh trước/sau package set, các CVE còn tồn tại và API/ABI changes; không xem scan sạch là bằng chứng ứng dụng an toàn.
- Thiết kế Dockerfile rebuild mới có source/digest rõ, cache behavior phù hợp và không nhúng secrets.
- Thực hiện smoke/regression/negative/performance tests với gói nền, CA/TLS, encoding, timezone, libc và app dependencies.
- Tạo lab offline về dependency diff, lab Docker baseline/candidate và diễn tập Kubernetes canary/rollback trong namespace riêng.
- Lập checklist approval, rollout theo giai đoạn, giám sát và incident remediation nếu ứng dụng bị lỗi sau patch.

**Giới hạn an toàn:** Chỉ chạy lab trên máy/container hoặc Kubernetes cluster test đã được cấp quyền. Không cập nhật trực tiếp package bên trong Pod đang chạy ở production, không thay node kernel/CRI, không dùng hostPath/privileged/debug Pod, không mount registry/cloud credentials production, không xoá cache/image/namespace dùng chung. Những bản image hoặc CVE trong lab chỉ là ví dụ; cần thay bằng digest/advisory thật đã được xác minh khi áp dụng ngoài lab.

## 2. Hiểu đúng các lớp có thể được cập nhật

~~~mermaid
flowchart TD
    SRC["Source + lockfiles"] --> DEP["Library dependencies"]
    BASE["Base image digest"] --> PKG["OS package set"]
    PKG --> IMG["Built OCI application image"]
    DEP --> IMG
    APP["Application code + config"] --> IMG
    IMG --> REG["Registry: signature/SBOM/provenance"]
    REG --> POD["Kubernetes Pod/container"]
    NODE["Node OS + kernel + CRI + CNI"] --> POD
    POD --> OBS["Metrics, logs, traces, runtime alerts"]
    OBS --> DEC["Impact decision + rollout/rollback"]
~~~

| Đối tượng | Ví dụ | Sửa ở đâu | Điều cần kiểm |
| --- | --- | --- | --- |
| **OS package trong image** | libc6, libssl, ca-certificates, tzdata, curl | Dockerfile/base image/rebuild | ABI, package advisory, image SBOM |
| **Language library** | Python urllib3, Node.js framework, Java logging library | Manifest/lockfile/build artifact | API contract, transitive graph, tests |
| **Language runtime** | Python, JVM, Node.js, Go toolchain | Build stage và/hoặc runtime stage | Runtime compatibility, bytecode/native modules |
| **Base image** | Debian/Ubuntu/Alpine/distroless | FROM tag/digest | Distro release, libc, package names, CA/timezone |
| **Node OS/kernel** | Kernel, kubelet, containerd, CNI | Node maintenance/OS rollout, không phải Dockerfile | Node drain/compatibility/Pod disruption |
| **Security scanner DB** | Vendor advisories, GHSA/CVE feed | Scanner database | Finding có thể đổi dù image không đổi |
| **Container/K8s config** | seccomp, UID, probes, volume permissions, NetworkPolicy | PodSpec/admission/GitOps | App chạy được với policy giới hạn |
| **Artifact/registry metadata** | Signature, SBOM, provenance | CI signing/registry admission | Đúng subject image digest và trace nguồn |

**Cập nhật package trong container image không vá kernel của node**: container chia sẻ kernel hoặc sử dụng sandbox/VM tùy runtime. Ngược lại, nâng kubelet/containerd/node OS không có nghĩa các package dễ bị tổn thương đã được thay trong image.

### 2.1. Hai câu hỏi đầu tiên trước khi nâng version

- **Package được cài bằng cơ chế nào?** Debian dpkg/apt, Alpine apk, RPM/dnf, pip, npm, Maven/Gradle, Go modules, vendored source, binary copy hoặc build tĩnh.
- **Package nào thực sự có mặt trong artifact cuối và được thực thi?** Build stage có thể dùng công cụ bị lỗi nhưng không có trong runtime image; một package cùng tên có thể tồn tại ở cả OS layer và venv/application layer.

Không suy thành phần runtime chỉ từ một **requirements.txt** hoặc lockfile; cần đối chiếu SBOM/image filesystem, build outputs, static-linking và dependency load ở runtime.

## 3. Baseline trước thay đổi: phải biết chính xác đang triển khai cái gì

### 3.1. Bộ định danh bản phát hành

~~~text
Service: payments-api (ví dụ minh họa)
Environment: staging / prod
Deployment revision: GitOps commit / release ID
Image reference: registry.example.invalid/payments-api:release-N
Runtime image identity: imageID từ CRI/Pod status
Registry subject digest: sha256:... (giá trị thật lấy từ registry)
Architecture: linux/amd64 và linux/arm64
Base image reference/digest: được ghi trong provenance
OS identity: ID, VERSION_ID từ /etc/os-release
Package inventories: OS + language-specific + vendored components
SBOM format/subject: SPDX hoặc CycloneDX và digest ứng với image
Vulnerability scan: scanner version, DB/advisory timestamp, policy version
Observability baseline: SLO, resource metrics, startup/latency/error rate
Approved rollback image digest: còn sẵn và đã xác minh
~~~

Một **tag có thể thay đổi**. Digest dùng để định danh nội dung được chọn; với multi-platform image, phải phân biệt OCI image index digest và digest manifest con theo platform. Image ID từ Docker/CRI có thể không trùng registry manifest digest. Đừng ghi “image digest” chung nếu chưa biết đó là artifact nào.

### 3.2. Inventory trước/sau

Trước update, lưu tối thiểu:

- Danh sách các OS packages đã cài với **tên, epoch/version/release, architecture và source/vendor**.
- Manifest/lockfile của app: direct **và transitive dependencies**, package integrity/hashes khi ecosystem hỗ trợ.
- SBOM của **image đang chạy** và SBOM của **candidate image**, cùng scanner DB/version.
- Các vulnerability findings liên quan đã triage, advisory vendor/maintainer, fix status và điều kiện khai thác.
- Probes, ServiceAccount, securityContext, NetworkPolicy, resource requests/limits, runtime handler, node pool/architecture.
- SLO/SLI trước patch, các integration contracts được hỗ trợ và test coverage.
- Build recipe/CI provenance, registry signature, release notes, owner và rollback plan.

Nếu không thể thu inventory package từ runtime image distroless/scratch, ưu tiên SBOM/build manifests/provenance và artifact inspection offline đã được phê duyệt; **không cài shell/package manager vào production container** chỉ để đọc packages.

### 3.3. Lệnh chỉ đọc để kiểm package trên môi trường test

~~~bash
# Debian/Ubuntu-based image, khi có dpkg-query.
dpkg-query -W

# Chi tiết một số package nền; nếu package không tồn tại thì lệnh báo lỗi.
dpkg-query -W libc6 ca-certificates openssl

# Alpine-based image nếu có apk:
apk info -vv

# RPM-based image, nếu có rpm:
rpm -qa

# Python environment:
python -m pip list --format=freeze
python -m pip check

# Node.js project có dependencies đã cài:
npm ls --all

# Go project với modules khi chạy trong workspace được phép:
go list -m all
~~~

Đây là các lựa chọn **theo ecosystem**, không chạy tất cả vào một container. Chúng có thể báo version hiện có nhưng không tự xác nhận được một CVE đã được sửa: phải kiểm vendor advisory/affected ranges, package provenance và scanner verdict.

**Không thu environment variables hoặc secret values** để làm inventory. Một số CLI output có internal package names/paths; báo cáo học tập nên dùng mẫu giả hoặc xóa thông tin nhạy cảm.

## 4. Định nghĩa “đã khắc phục”: CVE, backport và độ tin cậy

### 4.1. Không so số version với upstream một cách máy móc

Distribution vendor có thể **backport bản vá bảo mật** vào phiên bản phần mềm cũ hơn upstream, giữ ABI ổn định cho hệ điều hành. Ví dụ gói được vendor vá có thể vẫn mang **upstream major/minor cũ** nhưng có revision/epoch/package release mới. Một scanner chỉ tra upstream version mà không xét vendor advisory có thể báo **false positive**.

Ngược lại, package từ **third-party repository** hoặc bản build thủ công có thể không được vendor security tracker bao phủ, dẫn tới false negative nếu scanner chỉ dùng OS advisories.

Quy trình:

1. Kiểm CVE từ advisory của **vendor phát hành package thực tế**.
2. Phân biệt upstream version với **distro package epoch:version-release** và architecture.
3. Xác minh fixed version trong advisory, changelog và bản package đã cài.
4. Xem scanner báo **affected/fixed/not-affected/unfixed/unknown** theo nguồn dữ liệu nào.
5. Nếu có VEX/waiver, kiểm **issuer, subject digest, phạm vi, bằng chứng và expiry**.
6. Scan lại với DB đã cập nhật; lưu **scanner DB version/time** và tránh kết luận chỉ từ số lượng finding.

**Ví dụ:** Một bản vá cho thư viện có thể được nhà phân phối đưa vào package mang số upstream cũ hơn phiên bản fix mới nhất trên website upstream. Đây không phải mâu thuẫn nếu vendor advisory xác nhận fixed package release và provenance phù hợp.

### 4.2. Những câu hỏi về khả năng bị khai thác

| Câu hỏi | Ví dụ kiểm chứng | Kết luận chưa được phép |
| --- | --- | --- |
| Package tồn tại? | SBOM và image filesystem | Tồn tại có nghĩa app gọi code dễ bị tổn thương |
| Thư viện được load? | App traces/module map/test | Loaded đồng nghĩa CVE reachable |
| Tính năng lỗi được dùng? | App config, feature flags, call paths | Tính năng không bật luôn an toàn trong mọi tình huống |
| Có đầu vào untrusted? | Exposed service, protocol, ingress | Có cổng mạng là CVE chắc chắn khai thác |
| Có fix? | Vendor advisory/package revision | Upstream version mới hơn chắc đã có fix phù hợp distro |
| Có cách giảm rủi ro tạm? | NetworkPolicy, seccomp, WAF, feature disable | Mitigation thay cho patch vĩnh viễn |
| Bản candidate thật sự triển khai? | Pod imageID/registry digest | Tag đổi đồng nghĩa Pods đã được cập nhật |
| Regression có? | SLO, test, canary metrics | Scan sạch đồng nghĩa update an toàn |

### 4.3. Trạng thái triage chuẩn

- **FIXED:** Artifact candidate được đối chiếu với vendor/security advisory và phiên bản package đã vá, scan/verification thống nhất.
- **NOT_AFFECTED:** Có bằng chứng package/feature/architecture không chịu ảnh hưởng, có owner/expiry nếu dùng VEX.
- **OPEN_UNFIXED:** Vulnerability còn nhưng vendor chưa phát hành bản sửa cho distro/package tương ứng.
- **OPEN_FIX_AVAILABLE:** Có fixed package và cần cập nhật/kiểm regression.
- **MITIGATED_TEMPORARILY:** Exposure được hạn bằng controls, chưa coi là fixed.
- **UNKNOWN:** Thiếu SBOM/package provenance/advisory data hoặc scanner chưa bao phủ.
- **REGRESSION_BLOCKER:** Patch có vẻ đúng bảo mật nhưng gây lỗi chức năng/availability không chấp nhận được.

Không dùng **--ignore-unfixed** hoặc exception quá rộng như cách “vượt security gate” mà không lưu risk record.

## 5. Những thay đổi có thể phá ứng dụng

### 5.1. OS packages và ABI

| Thành phần | Rủi ro khi update | Kiểm thử đại diện |
| --- | --- | --- |
| **glibc, musl** | ABI/linker, name resolution, native extension hoặc NSS | Binary launch, smoke, libc ABI, DNS, amd64/arm64 |
| **OpenSSL/libssl** | TLS defaults, cipher/algorithm policy, cert parsing, native bindings | TLS client/server handshake, mTLS, cert chain, legacy peer |
| **ca-certificates** | Trust anchors thêm/bớt, intermediate cert, PKI nội bộ | TLS tới test endpoint hợp lệ và negative reject untrusted |
| **tzdata** | Timezone rules/DST, scheduler, business deadlines | Date/time round trip, boundary timezone tests |
| **ICU/locales** | Sort/collation/Unicode/normalization, formats | Unicode, locale/collation, index compatibility |
| **zlib/brotli** | Decompression/compression behavior, memory | Golden files, large inputs, resource limits |
| **libxml, libjpeg, libpng** | Parser behavior, rejected malformed files | Safe corpus, parser regressions và limits |
| **curl/libcurl** | Protocol negotiation, proxy, TLS, redirect | External API mock, proxy auth, TLS verification |
| **sqlite/libpq/ODBC** | Client protocol và schema compatibility | Database integration, transactions, reconnect |
| **libstdc++** | C++ symbols, ABI, prebuilt native modules | ldd/ABI check, extension imports, FFI |
| **Kernel interfaces** | seccomp, capabilities, syscall availability | RuntimeClass, native/sandbox test ở node staging |

**Quan trọng:** Chuyển **Alpine musl ↔ Debian glibc**, hoặc đổi một distro major, là thay đổi có blast radius lớn hơn patch-level cùng distro. Không gọi hai hành động này là tương đương.

### 5.2. Language libraries và transitive dependencies

| Ecosystem | Cần lưu | Regression hay gặp |
| --- | --- | --- |
| **Python/pip** | requirements/constraints + hash lock nếu hỗ trợ, installed wheels | API changes, dependency resolver, manylinux/musllinux wheel, native ABI |
| **Node/npm** | package-lock.json hoặc lock tương ứng, npm ci | Semver ranges, ESM/CJS, native addons, OpenSSL/Node ABI |
| **Java/Maven/Gradle** | effective dependency tree, resolution lock/version catalogs | Method/class errors, logging/security config, JVM bytecode |
| **Go modules** | go.mod/go.sum, binary build metadata | Static linking, CGO libc, TLS trust, rebuild với toolchain mới |
| **Rust/Cargo** | Cargo.lock, features, target platform | Features, native deps, semver/runtime behavior |
| **PHP/Composer** | composer.lock và platform requirements | Extensions/ABI, autoload, transitive changes |
| **.NET/NuGet** | dependency graph, runtime version | TLS/culture, serializer, native runtime |

Một ứng dụng có thể có cả **OS package OpenSSL** và **bundled static OpenSSL** trong binary/library. Vá OS package **không tự sửa bytes của binary tĩnh**. Tương tự, cập nhật **requirements.txt** mà không thay lockfile/wheel/runtime artifact **không đảm bảo** phiên bản mới đã đi vào image.

### 5.3. Đặc biệt chú ý CA/TLS, timezone và serialization

- **TLS positive test:** Kết nối đến endpoint test có certificate chain hợp lệ (bao gồm enterprise CA được cấp hợp pháp).
- **TLS negative test:** Kết nối đến test endpoint có certificate không đáng tin phải **bị từ chối**. Không “chữa” bằng cách tắt verify.
- **Timezone/DST:** Với business deadlines, kiểm UTC ↔ local timezone, ngày chuyển DST ở thị trường liên quan. Server nên lưu timestamps ở UTC khi phù hợp.
- **Locale/Unicode:** So sorting, casing, normalization, hash/serialization giữa trước và sau; database collation thay có thể ảnh hưởng index.
- **Serialization:** JSON/protobuf/gRPC clients cần backward/forward compatibility khi rolling update có cả Pods cũ/mới.
- **Secret providers:** Kiểm TLS/mTLS, workload identity, certificate rotation và path/permission của projected volumes.

### 5.4. Performance cũng là tác động bảo mật

Một package patch có thể làm CPU/memory cao hơn, startup lâu hơn, GC/IO behavior đổi và khiến Pod OOMKilled hoặc liveness probe fail. Đo **request latency p50/p95/p99, 5xx, throughput, memory RSS, startup duration, restarts, ready ratio**, nhưng chỉ so khi traffic/profile tương đương. Một ứng dụng không đáp ứng SLO sau patch có thể làm các biện pháp bảo mật bị vô hiệu do rollback vội vàng.

## 6. Chọn chiến lược cập nhật phù hợp

### 6.1. Ưu tiên immutable rebuild thay vì “apt upgrade” trên Pod sống

~~~mermaid
flowchart LR
    ADV["CVE/vendor advisory"] --> PR["PR: base digest/lockfile change"]
    PR --> CI["Rebuild in isolated CI"]
    CI --> SBOM["SBOM + vulnerability scan + signatures"]
    SBOM --> TEST["Unit/integration/security/ABI tests"]
    TEST --> STG["Staging + canary"]
    STG --> PROD["Promote same tested digest"]
    PROD --> OBS["Metrics/logs/runtime alerts"]
    OBS --> DEC{"Gate pass?"}
    DEC -- "Yes" --> KEEP["Finish rollout"]
    DEC -- "No" --> ROLL["Stop/rollback + remediation"]
~~~

**Nên làm:**

1. Đọc advisory và xác định package/distro/release và fixed version.
2. Cập nhật **approved base image digest** hoặc lockfiles đúng phạm vi.
3. Rebuild image từ recipe kiểm soát; không thay packages bằng **exec** trong Pod đang chạy.
4. Scan, sinh SBOM, kiểm provenance/signatures; chạy tests trước khi publish.
5. Deploy **digest của candidate đã test** đến staging/canary; đối chiếu imageID thực.
6. Dùng rollout controls/rollback; ghi lại evidence và rủi ro còn tồn tại.

**Không nên làm:**

- **kubectl exec** vào một Pod production rồi chạy apt/apk upgrade: thay đổi ephemeral, không có provenance, mất khi Pod recreate, lệch giữa các replicas.
- Dựa vào mutable tag **latest** và hy vọng kubelet tự vá các Pod đang chạy.
- Chỉ đổi vulnerability scanner DB rồi nói image đã được patch.
- Bật privileged/hostPath hoặc tắt TLS validation để vượt một lỗi sau update.
- Xóa lockfile để dependency resolver tự chọn toàn bộ phiên bản mới trong release khẩn cấp.
- Đẩy patch lên registry tag cũ mà không có image digest và rollout policy rõ ràng.

### 6.2. Những quyết định thường gặp

| Tình huống | Lựa chọn được ưu tiên | Kiểm soát bổ sung |
| --- | --- | --- |
| Base patch release cùng distro | Rebuild với base digest mới được duyệt | OS package diff, app smoke, scanner |
| OS package có fix riêng | Rebuild có targeted upgrade hoặc nhận upstream fixed base | Vendor advisory, apt/apk resolver, CVE re-scan |
| Distro cũ hết hỗ trợ | Lập kế hoạch nâng distro/base major | ABI, glibc/musl, runtime, DB integration, broad regression |
| Language dependency minor patch | Cập nhật lockfile và rebuild | Unit/contract/integration, transitive diff |
| Language dependency major | PR riêng và migration guide | API tests, feature flags, staged rollout |
| Static binary bị lỗi | Rebuild binary với patched deps/toolchain | SBOM, binary scan, signing, contract tests |
| Vendor chưa có fix | Risk acceptance có thời hạn + compensating controls | Exposure reduction, tracking/expiry/reevaluation |
| Patch gây outage | Stop rollout, rollback digest nếu được phê duyệt | Security risk của phiên bản cũ, IR decision |

### 6.3. Backport khác nâng major distro

**Backport security patch** thường cố giữ compatibility trong nhánh distro hiện tại; **major distro migration** có thể đổi libc, package names, OpenSSL defaults, timezone/locale và behaviors. Nếu một package CVE chỉ có fix ở distro mới, nâng distro có thể bắt buộc, nhưng phải được đánh giá như migration có phạm vi rộng, không phải “minor security update”.

## 7. Dockerfile: rebuild gói OS không để lại package-cache hoặc tool không cần thiết

### 7.1. Mẫu Debian/Ubuntu (build stage, không chứa credential thật)

~~~dockerfile
# syntax=docker/dockerfile:1
# Ví dụ minh họa; CI production phải thay bằng approved digest.
FROM debian:13-slim

# Refresh index và install trong CÙNG RUN để tránh apt cache cũ.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       openssl \
    && rm -rf /var/lib/apt/lists/*

# Runtime tối thiểu, không chạy dưới root.
RUN useradd --system --uid 10001 --no-create-home appuser
USER 10001:10001

# Chỉ để smoke trong lab; app production cần entrypoint thật.
CMD ["openssl", "version"]
~~~

**Giải thích:**

- **FROM tag** được dùng cho tài liệu dễ đọc, nhưng pipeline production cần resolve, verify và **pin approved digest** tại thời điểm build; digest cũ cố định cần có automation theo dõi bản mới.
- **apt-get update && apt-get install** cùng RUN; **--no-install-recommends** giảm dependency không cần; xoá **/var/lib/apt/lists** trong cùng layer để không lưu index.
- **CMD openssl version** là smoke về availability của tool, **không** chứng minh CVE đã fixed. Package/library thực sự được app load có thể khác.
- Không đưa apt/build tools vào runtime image nếu workload không cần; dùng multi-stage hoặc base tối thiểu.
- Nếu cần patch package đã cài, đối chiếu vendor fixed version và dùng rebuild với repository snapshot/approved base; **apt-get upgrade** rộng có thể kéo thay đổi ngoài scope.

### 7.2. Mẫu Alpine cho ứng dụng thực sự tương thích musl

~~~dockerfile
# syntax=docker/dockerfile:1
# Chỉ dùng khi app/wheels/native modules đã được xác minh tương thích musl.
FROM alpine:3.22

RUN apk add --no-cache ca-certificates openssl \
    && addgroup -S app \
    && adduser -S -G app -u 10001 app

USER 10001:10001
CMD ["openssl", "version"]
~~~

**Lưu ý:** Tag distro ở ví dụ chỉ là minh họa; chọn release còn được hỗ trợ tại thời điểm triển khai. Không suy chuyển **Debian/glibc ↔ Alpine/musl** tương đương một bản vá package; kiểm native modules, DNS, ICU/locale, TLS và binary compatibility.

### 7.3. Multi-stage và distroless

~~~text
Build stage:
  compiler, package managers, build dependencies, SCA tools
  |
  | copy ONLY app binary/artifact đã build và runtime deps cần thiết
  v
Runtime stage:
  minimal OS + CA certificates + timezone data nếu cần
  app chạy UID không root, rootfs chỉ đọc khi có thể
~~~

Khi dùng **distroless/scratch**, không thể mặc định chạy **sh, apt, dpkg-query** trong image; tạo SBOM/build manifests ở CI hoặc quét artifact offline. Nếu dependency được **static-link** vào binary, việc thay package OS ngoài binary có thể **không khắc phục**; bắt buộc rebuild binary. Giữ provenance giữa builder image, toolchain, source và runtime image.

### 7.4. Cache, fresh base và reproducibility

- **docker build --pull** yêu cầu kiểm/pull base image tag mới; không ép các RUN dùng lại cache chạy lại.
- **docker build --no-cache** không dùng build cache; không tự bảo đảm base tag được cập nhật nếu không kết hợp --pull.
- **docker build --pull --no-cache** hữu ích trong lab/controlled rebuild khi cần lấy base mới và chạy lại package manager, nhưng reproducibility cần ghi resolved digest, repository state và lockfile.
- Nếu **FROM được pin digest**, **--pull** không tự chọn digest mới: cần PR thay digest có review.
- Reproducible builds có thể cần package repository snapshot, hash-locked dependencies, pinned toolchain và build metadata có source date; **latest** là đối lập tính lặp lại.
- Thay digest nên là hành động **review được**, không tự kéo tag mới thẳng vào production khi chưa test.
- Đừng nhúng cloud/registry/password vào **ARG, ENV hoặc COPY**; dùng BuildKit secret/SSH mount có scope nếu build thật cần private dependencies.

## 8. Đo tác động đối với các thư viện cấp ứng dụng

### 8.1. Không cập nhật cả cây dependency cùng lúc nếu không cần

Ưu tiên chia PR theo failure domain:

1. **Base image/OS packages** để giảm CVE ở lớp nền.
2. **Language runtime/toolchain** nếu có fix và ABI/binary thay đổi.
3. **Direct vulnerable library** và transitive dependencies bắt buộc bởi resolver.
4. **Major framework update** khi không thể có patch nhỏ hơn.
5. **Node OS/kubelet/containerd/CNI** theo maintenance train riêng.

Một PR kết hợp tất cả làm khó việc xác định root cause khi app fail. Nhưng nếu hai thay đổi phụ thuộc nhau (ví dụ native extension yêu cầu libc mới), cần nêu rõ dependency và kiểm cả tổ hợp.

### 8.2. Lockfiles và môi trường build

**Python:**

~~~bash
# Trong môi trường test/venv hoặc approved build stage.
python -m pip freeze
python -m pip check

# Nếu dùng requirements có hashes do CI quản lý:
python -m pip install --require-hashes -r requirements.lock
~~~

**Node.js:**

~~~bash
# Chạy ở project test có package-lock phù hợp.
npm ci
npm ls --all
npm test
~~~

**Java/Go/Rust:** Thu dependency graph và lock/checksum tương ứng qua Maven/Gradle, go list -m/go.sum hoặc cargo tree/Cargo.lock; chạy build/test theo supported runtime. Những lệnh này **có thể truy cập mạng khi cài dependencies** nên chỉ chạy trong runner/test workspace được ủy quyền; không chạy ở container production.

### 8.3. Tương thích API/ABI và “negative behavior”

Nếu một thư viện đã vá làm API từ chối input trước đó chấp nhận, đó có thể là **thay đổi chủ đích do fix bảo mật**. Đừng lập tức tắt validation để giữ các case test cũ.

Một impact report tốt phân biệt:

- **Expected security behavior change:** Certificate giả phải bị reject, parser từ chối input nguy hiểm, algorithm yếu bị disable.
- **Regression không mong muốn:** Certificate hợp lệ bị từ chối, client chính thống mất kết nối, serialization của dữ liệu hợp lệ đổi trái contract.
- **Compatibility debt:** Khách hàng còn dùng giao thức/cipher không còn được hỗ trợ; cần migration plan thay vì bật lại cấu hình không an toàn.
- **Operational side effect:** Memory/CPU/startup tăng, readiness/liveness fail, image size tăng, cold start bị chậm.

Đặc biệt chú ý **thư viện native** (cryptography, numpy, grpc, database drivers, Java JNI), vì dependency upgrade có thể yêu cầu libc/libstdc++ ABI hoặc toolchain mới.

## 9. Test matrix tối thiểu trước khi cho qua gate

| Nhóm test | Positive check | Negative check / failure phải chặn |
| --- | --- | --- |
| **Inventory/version** | App và OS package đúng target/revision | Package chưa đổi, wrong architecture, unknown source |
| **Security** | Advisory/scan xác nhận fix, ký/sbom/provenance hợp lệ | CVE fix-available còn tồn tại không có risk acceptance |
| **Startup** | App start, readiness/liveness ổn | CrashLoopBackOff, dynamic linker missing, permission denied |
| **Core functionality** | Contract, DB, message queue, serialization | Regression business flow, incompatible schema |
| **TLS/CA** | CA hợp lệ/mTLS kết nối thành công | Invalid cert vẫn được accept hoặc valid cert bị reject |
| **DNS/network** | Expected service discovery và egress | Vi phạm NetworkPolicy, mất DNS hoặc unexpected hosts |
| **Timezone/locale** | UTC, DST/Unicode round-trip đúng | Wrong scheduling, corrupt encoding, collation drift |
| **Native ABI** | Shared libs load, extensions import | Missing symbol, wrong ELF architecture, musl/glibc mismatch |
| **K8s security** | Non-root, seccomp/volume permission phù hợp | App đòi privileged, rootfs writable hoặc hostPath mới |
| **Performance** | p95/error/CPU/memory trong SLO | Startup/readiness timeout, latency spike, OOM |
| **Rollback** | Có previous immutable digest + runbook | Chỉ có mutable tag, rollback phụ thuộc DB migration không đảo được |

**Không nên kiểm impact chỉ bằng “docker run openssl version”**. Đó là test availability của một executable, không đủ chứng minh ứng dụng thực tế dùng shared library mới hoặc mọi đường xử lý vẫn ổn.

## 10. Mẫu impact assessment trước khi viết code

~~~text
Change ID: PATCH-003-DEMO
Owner: devsecops + application owner + SRE
Reason: vendor advisory (ID/source, published date)
Baseline image digest: APPROVED_BASELINE_DIGEST
Candidate image digest: APPROVED_CANDIDATE_DIGEST
Target OS: distro release + architecture
Scope: OS packages, language libraries, build/runtime stages
Package changes: added/removed/upgraded/downgraded by ecosystem
CVE assessment: fixed / open / not affected / unresolved, advisory provenance
Dependency ABI/API: native modules, TLS, locale, timezone, DB/gRPC
SBOM before/after: subject digest, format/version, generated time
Scanner: tool/db version, policy and triage decisions
Signature/provenance: verified subject + CI identity
Build: source revision, lockfiles, package repository snapshot
Tests: unit/integration/contract/negative/security/perf
Deployment: staging namespace, canary size, image digest and PDB
Observability: readiness, error rate, latency, restarts, egress alerts
Rollback: exact approved digest and limitations (schema/data)
Risk owner: exception if no fix, expiry date and compensating controls
Go/No-Go: explicit decision and evidence links
~~~

Kết quả **GO** chỉ hợp lệ khi thay đổi package cần thiết đã đi vào artifact candidate, những test tiêu chí bắt buộc PASS, regression có lời giải rõ, security exceptions có owner/expiry và kế hoạch rollback thực tế. Một PR được merge hoặc một scanner báo không còn CVE **không đồng nghĩa** ứng dụng đã được promote và thực sự chạy candidate digest.


## 11. Lab A — Offline dependency diff, CVE gate và kiểm thử thay đổi không mong muốn

### 11.1. Mục tiêu, điều kiện và an toàn

Lab này **không cần Docker, Kubernetes, root hoặc Internet**. Dùng Bash và Python 3 standard library trong một **thư mục tạm**. Người học sẽ so sánh hai package inventories giả, mô phỏng một CVE đã được sửa nhưng một CVE fix-available mới xuất hiện trong candidate và xác minh gate **BLOCK**. Sau khi thay candidate giả để sửa vấn đề mới, gate **PASS**.

**Quan trọng:** Các IDs **DEMO-CVE-*** và package versions **demo-r*** dưới đây hoàn toàn **hư cấu**; đây **không** phải CVE, SBOM CycloneDX/SPDX hoặc advisory thực. Format JSON giản lược chỉ để học thuật toán so sánh; production phải dùng package identity đầy đủ (ecosystem, PURL/CPE, distro/vendor, release, architecture, advisory source, image digest).

### 11.2. Chuẩn bị JSON baseline

~~~bash
set -eu
LAB_A="$(mktemp -d)"
chmod 700 "$LAB_A"
cd "$LAB_A"

cat > baseline.json <<'JSON'
{
  "subject": "sha256:DEMO_BASELINE",
  "packages": [
    {"type": "deb", "name": "libssl-demo", "version": "demo-r1"},
    {"type": "deb", "name": "ca-trust-demo", "version": "demo-r1"},
    {"type": "python", "name": "client-lib-demo", "version": "demo-1.0"}
  ],
  "findings": [
    {"id": "DEMO-CVE-A", "component": "deb:libssl-demo", "status": "affected", "fix_available": true},
    {"id": "DEMO-CVE-B", "component": "python:client-lib-demo", "status": "affected", "fix_available": false}
  ]
}
JSON
~~~

**Dự kiến:** Baseline có 3 packages, 2 findings; bản A có fix available, B chưa có fix.

### 11.3. Tạo JSON candidate mô phỏng phát sinh rủi ro mới

~~~bash
cat > candidate.json <<'JSON'
{
  "subject": "sha256:DEMO_CANDIDATE",
  "packages": [
    {"type": "deb", "name": "libssl-demo", "version": "demo-r2"},
    {"type": "deb", "name": "ca-trust-demo", "version": "demo-r2"},
    {"type": "python", "name": "client-lib-demo", "version": "demo-1.1"},
    {"type": "python", "name": "new-helper-demo", "version": "demo-0.1"}
  ],
  "findings": [
    {"id": "DEMO-CVE-A", "component": "deb:libssl-demo", "status": "fixed", "fix_available": true},
    {"id": "DEMO-CVE-B", "component": "python:client-lib-demo", "status": "affected", "fix_available": false},
    {"id": "DEMO-CVE-C", "component": "python:new-helper-demo", "status": "affected", "fix_available": true}
  ]
}
JSON
~~~

**Dự kiến:** Package **libssl-demo** được update và A chuyển thành fixed, nhưng candidate thêm **new-helper-demo** mang finding C **fix_available=true**. Không được approve chỉ vì tổng số CVE giảm hoặc CVE A biến mất.

### 11.4. Viết checker so package và findings

~~~bash
cat > compare.py <<'PY'
import json
import sys
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("usage: python3 compare.py baseline.json candidate.json")

before = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
after = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))

def packages(doc):
    return {
        (p["type"], p["name"]): p["version"]
        for p in doc["packages"]
    }

b, a = packages(before), packages(after)
print("SUBJECTS:", before["subject"], "->", after["subject"])

for key in sorted(set(b) | set(a)):
    old, new = b.get(key), a.get(key)
    if old is None:
        state = "ADDED"
    elif new is None:
        state = "REMOVED"
    elif old != new:
        state = "CHANGED"
    else:
        state = "UNCHANGED"
    if state != "UNCHANGED":
        print("PACKAGE", state, key, old, "->", new)

def findings(doc):
    return {
        (f["id"], f["component"]): f
        for f in doc["findings"]
    }

fb, fa = findings(before), findings(after)
for key in sorted(set(fb) | set(fa)):
    old = fb.get(key)
    new = fa.get(key)
    old_status = old["status"] if old else "absent"
    new_status = new["status"] if new else "absent"
    if old_status != new_status:
        print("FINDING", key, old_status, "->", new_status)

blocking = [
    f for f in after["findings"]
    if f["status"] == "affected" and f["fix_available"] is True
]

if blocking:
    print("GATE=BLOCK; candidate has fix-available affected findings")
    for f in blocking:
        print("BLOCKER", f["id"], f["component"])
    raise SystemExit(2)

print("GATE=PASS in synthetic dataset")
PY

if python3 compare.py baseline.json candidate.json; then
  echo "FAIL: candidate with fix-available finding should block"
  exit 1
else
  echo "PASS: simulated new fix-available finding blocked"
fi
~~~

**Kỳ vọng:** Output có package CHANGED cho libssl-demo/ca-trust-demo/client-lib-demo, ADDED cho new-helper-demo; finding **A affected → fixed**, **C absent → affected**; **GATE=BLOCK** và shell ghi PASS. **Finding B** vẫn affected nhưng **fix_available=false**, nên không bị chính sách lab này chặn; trong production phải có risk acceptance, owner, expiry và compensating controls.

**Giới hạn:** Script chỉ dùng trạng thái giả và không đánh giá scanner freshness, VEX, advisory vendor hay reachability. Ngoài lab, **fix_available=false** không được tự động coi là risk-free.

### 11.5. Positive test: candidate giả đã được sửa C

~~~bash
python3 - <<'PY'
import json
from pathlib import Path
source = json.loads(Path("candidate.json").read_text(encoding="utf-8"))
for f in source["findings"]:
    if f["id"] == "DEMO-CVE-C":
        f["status"] = "fixed"
Path("candidate-reviewed.json").write_text(
    json.dumps(source, indent=2) + "\n",
    encoding="utf-8",
)
PY

python3 compare.py baseline.json candidate-reviewed.json
echo "PASS: all fix-available findings resolved in reviewed fixture"
~~~

**Kỳ vọng:** GATE=PASS, nhưng B vẫn OPEN_UNFIXED. Đó là policy gate **giả lập** trên fixtures; không tương đương approval thực nếu chưa có advisory, scan, test và risk record.

### 11.6. Negative test: thay version nhưng không đổi finding

Một cách sửa sai phổ biến là chỉ thay string version, sau đó tự cho rằng CVE được khắc phục. Thử:

~~~bash
python3 - <<'PY'
import json
from pathlib import Path
doc = json.loads(Path("candidate-reviewed.json").read_text(encoding="utf-8"))
for p in doc["packages"]:
    if p["name"] == "new-helper-demo":
        p["version"] = "demo-99.0"
for f in doc["findings"]:
    if f["id"] == "DEMO-CVE-C":
        f["status"] = "affected"
Path("candidate-still-vulnerable.json").write_text(
    json.dumps(doc, indent=2) + "\n",
    encoding="utf-8",
)
PY

if python3 compare.py baseline.json candidate-still-vulnerable.json; then
  echo "FAIL: version-only change should not bypass gate"
  exit 1
else
  echo "PASS: finding state controls gate, not newer version string"
fi
~~~

**Kỳ vọng:** GATE=BLOCK dù package version được ghi là demo-99.0. Trong thực tế còn phải xác minh scanner/advisory có đúng và package provenance đáng tin; script không làm công việc đó thay bạn.

### 11.7. Nghiệm thu và cleanup

| Kết quả | Bằng chứng | Điều chưa chứng minh |
| --- | --- | --- |
| Baseline/candidate package diff | Changed/added packages rõ | Thay package là bảo mật hơn |
| Finding A fixed | Status trong synthetic fixture | Vendor đã thực sự fix một CVE có thật |
| Finding C blocks | GATE=BLOCK đúng policy giả lập | Tất cả CVE đều có/không có exploit |
| Candidate-reviewed passes | Không còn fix-available affected trong giả lập | App functional/ABI/TLS đã PASS |
| B vẫn open | Risk record cần quản trị | B có thể bỏ qua vĩnh viễn |

~~~bash
printf 'Review the synthetic lab directory before deleting: %s\n' "$LAB_A"
~~~

Chỉ dọn thư mục tạm của lab sau khi kiểm path. Không sửa/xóa SBOM, scan report hoặc lockfile của dự án khác.

## 12. Lab B — Docker: so sánh OS package sets giữa hai base image digests

### 12.1. Đầu vào bắt buộc

Mục tiêu lab là so package inventory **thật** của hai image **Debian cùng release** tại hai thời điểm đã được duyệt, **không cần truy cập Internet từ bên trong container**. Đây là read-only inspection, không chạy **apt upgrade** lên host hoặc Pod production.

Chuẩn bị:

- Docker CLI/daemon **test** đã được ủy quyền và đủ quyền pull hai image.
- Hai digest thực, khác nhau, thuộc cùng OS release và platform, đã lấy từ một registry/publisher tin cậy.
- Bash và **awk**, **sha256sum** ở host Linux/WSL; không copy lệnh Bash nguyên xi sang PowerShell.
- Chỉ dùng **image đã scan/approve**; lab không yêu cầu kéo image đã biết có lỗ hổng để tạo CVE.
- Base images có **/bin/sh, /etc/os-release và dpkg-query**. Distroless/scratch không phù hợp cách này.

Ví dụ cách **tìm image digest** trên host test đã được phép:

~~~bash
docker pull debian:13-slim

# Xem các tham chiếu immutable có sẵn sau pull.
docker image inspect debian:13-slim \
  --format '{{json .RepoDigests}}'
~~~

**Đừng copy một digest ví dụ không xác minh.** Chọn approved baseline digest từ release trước và candidate digest mới cùng distro; ghi source, thời điểm, architecture và policy approval. **Hai tag giống nhau ở những thời điểm khác nhau không phải hai artifact được xác định**, trừ khi đã lưu digest riêng.

### 12.2. Chuẩn bị biến và preflight chặn lỗi

~~~bash
set -eu

# THAY 2 placeholder bằng tham chiếu SHA-256 thật đã được phê duyệt.
BASELINE_REF='docker.io/library/debian@sha256:REPLACE_WITH_APPROVED_BASELINE_DIGEST'
CANDIDATE_REF='docker.io/library/debian@sha256:REPLACE_WITH_APPROVED_CANDIDATE_DIGEST'

# Không chạy khi placeholder chưa được thay.
case "$BASELINE_REF $CANDIDATE_REF" in
  *REPLACE_WITH*) echo "BLOCKED: supply approved real digests"; exit 1 ;;
esac

if test "$BASELINE_REF" = "$CANDIDATE_REF"; then
  echo "BLOCKED: same digest, cannot claim patch changed content"
  exit 1
fi

LAB_B="$(mktemp -d)"
chmod 700 "$LAB_B"
printf 'Lab evidence folder: %s\n' "$LAB_B"

docker pull "$BASELINE_REF"
docker pull "$CANDIDATE_REF"
~~~

**Kỳ vọng:** Có hai immutable image references được pull. Nếu registry/arch không tương thích hoặc chưa được approve, ghi **BLOCKED_SOURCE_OR_PLATFORM**, không thay bằng image production bất kỳ để chạy lab.

### 12.3. Inventory packages trong container network-disabled, non-root

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  "$BASELINE_REF" dpkg-query -W \
  > "$LAB_B/baseline.tsv"

docker run --rm \
  --network none \
  --read-only \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  "$CANDIDATE_REF" dpkg-query -W \
  > "$LAB_B/candidate.tsv"

test -s "$LAB_B/baseline.tsv"
test -s "$LAB_B/candidate.tsv"

wc -l "$LAB_B/baseline.tsv" "$LAB_B/candidate.tsv"
~~~

**Kỳ vọng:** Hai file package inventory không rỗng. **dpkg-query -W** xuất tên và version theo format mặc định, thường cách nhau bằng tab. Nếu package manager không có hoặc distroless, không thêm **--privileged**; chuyển sang SBOM/build-time inventory và ghi **NOT_SUPPORTED_BY_IMAGE**.

### 12.4. So added/removed/changed (không dùng so version theo từ điển)

~~~bash
awk -F '\t' '
NR == FNR {
    before[$1] = $2
    next
}
{
    seen[$1] = 1
    if (!($1 in before)) {
        print "ADDED", $1, $2
    } else if (before[$1] != $2) {
        print "CHANGED", $1, before[$1], "->", $2
    }
}
END {
    for (name in before) {
        if (!(name in seen)) print "REMOVED", name, before[name]
    }
}
' "$LAB_B/baseline.tsv" "$LAB_B/candidate.tsv" \
  > "$LAB_B/package-diff.txt"

cat "$LAB_B/package-diff.txt"
~~~

**Kỳ vọng:** Output thay đổi khác nhau tùy hai digest đã chọn; **không bịa số packages hay phiên bản trước khi chạy**. Nếu package-diff trống, ghi **NO_PACKAGE_DELTA_OBSERVED**. Image digest thay có thể do metadata/file khác hoặc package list giống nhau; **không tự nói đã vá CVE**.

**Giới hạn:** Script dùng name/version từ dpkg, chưa đối chiếu **epoch/release comparison semantics, vendor/architecture/PURL**, nên chỉ là danh sách delta ban đầu. Muốn khẳng định fix, đọc advisory theo package release và báo cáo scanner đúng artifact.

### 12.5. Test OS identity, package availability và kiến trúc

~~~bash
for ref in "$BASELINE_REF" "$CANDIDATE_REF"; do
  printf 'Inspecting immutable ref: %s\n' "$ref"

  docker image inspect "$ref" \
    --format 'OS={{.Os}} ARCH={{.Architecture}} ID={{.Id}}'

  docker run --rm \
    --network none \
    --read-only \
    --user 65534:65534 \
    --cap-drop ALL \
    --security-opt no-new-privileges:true \
    "$ref" sh -ec '
      cat /etc/os-release
      dpkg-query -W libc6 base-files
    '
done
~~~

**Kỳ vọng:** Distro release/platform phù hợp kế hoạch; package queries trả về version. Nếu OS release hoặc architecture khác dự kiến, đó là **scope drift**, cần broad regression thay vì patch-level approval.

### 12.6. Hash và lưu kết quả theo digest

~~~bash
(
  cd "$LAB_B"
  sha256sum baseline.tsv candidate.tsv package-diff.txt \
    > inventories.sha256

  sha256sum -c inventories.sha256
)
~~~

Hash là integrity của **bản inventory thu được**. Để làm bằng chứng release, còn cần metadata source digest, scanner/DB version, advisory provenance, CI identity, artifact signature và chain of custody.

**Không cần xóa images đã pull** nếu có thể dùng chung cache với người khác; chỉ dọn đúng thư mục tạm của lab sau khi kiểm ownership.

### 12.7. Thực hiện CVE scan như một bước độc lập

Nếu tổ chức đã có công cụ scanner được duyệt, ví dụ Trivy:

~~~bash
# Ví dụ syntax cần xác minh với bản Trivy đã cài trong runner test.
# Không chạy scan vào credential file hoặc workload production.
trivy image --scanners vuln "$BASELINE_REF"
trivy image --scanners vuln "$CANDIDATE_REF"
~~~

**Không kết luận chỉ vì số finding giảm.** Giữ tool/DB version, fixed version và advisory source; check thêm language packages/static binaries, false positives do vendor backports và phát hiện mới do scanner DB được refresh. Scan image chưa có chứng cứ runtime rollout.

## 13. Lab C — Kiểm API compatibility khi thư viện thay đổi behavior

### 13.1. Mục đích

Lab offline này dùng **thư viện Python hư cấu, không cài package từ Internet**, mô phỏng một patch validation mới chặn input nguy hiểm nhưng vô tình từ chối **input hợp lệ đã được hợp đồng API chấp nhận**. Người học sẽ phát hiện:

- Baseline chấp nhận input không an toàn.
- Candidate chặn input không an toàn (**security positive**).
- Candidate làm hỏng dữ liệu hợp lệ (**functional regression negative**).
- Candidate-reviewed giữ contract đồng thời vẫn chặn input nguy hiểm.

**Đây không phải một CVE thực hoặc khuyến nghị parser production.** Validate đường dữ liệu và encoding ngoài lab cần threat model/standards riêng.

### 13.2. Tạo ba phiên bản thư viện bằng fixture

~~~bash
set -eu
LAB_C="$(mktemp -d)"
chmod 700 "$LAB_C"
mkdir "$LAB_C/baseline" "$LAB_C/candidate" "$LAB_C/reviewed"

cat > "$LAB_C/baseline/clientlib.py" <<'PY'
def parse_user_id(text):
    # Synthetic baseline: no validation.
    return text.strip()
PY

cat > "$LAB_C/candidate/clientlib.py" <<'PY'
import re

def parse_user_id(text):
    # Too strict: blocks traversal-like input but also legitimate dots.
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", text):
        raise ValueError("invalid identifier")
    return text
PY

cat > "$LAB_C/reviewed/clientlib.py" <<'PY'
import re

def parse_user_id(text):
    # Synthetic reviewed policy: allow a legitimate dot, never "..".
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", text):
        raise ValueError("invalid identifier")
    if ".." in text or text.startswith(".") or text.startswith("-"):
        raise ValueError("invalid identifier")
    return text
PY
~~~

### 13.3. Test suite kiểm cả chức năng và security behavior

~~~bash
cat > "$LAB_C/test_contract.py" <<'PY'
import importlib
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: python3 test_contract.py MODULE_DIR")

sys.path.insert(0, sys.argv[1])
clientlib = importlib.import_module("clientlib")

failures = []

for valid in ("alice_17", "customer.42"):
    try:
        result = clientlib.parse_user_id(valid)
        if result != valid:
            failures.append("valid input changed: " + valid)
    except (ValueError, TypeError):
        failures.append("valid input rejected: " + valid)

for invalid in ("../secrets", ".hidden"):
    try:
        clientlib.parse_user_id(invalid)
        failures.append("invalid input accepted: " + invalid)
    except ValueError:
        pass

for message in failures:
    print("FAIL:", message)

if failures:
    raise SystemExit(1)
print("PASS: safe input accepted and invalid input rejected")
PY
~~~

### 13.4. Negative tests: baseline và patch chưa đủ tương thích

~~~bash
if python3 "$LAB_C/test_contract.py" "$LAB_C/baseline"; then
  echo "FAIL: insecure baseline should not satisfy contract"
  exit 1
else
  echo "PASS: baseline failed security test as expected"
fi

if python3 "$LAB_C/test_contract.py" "$LAB_C/candidate"; then
  echo "FAIL: overly strict candidate should fail functional contract"
  exit 1
else
  echo "PASS: candidate functional regression detected"
fi
~~~

**Kỳ vọng:** Baseline báo **invalid input accepted**, candidate báo **valid input rejected: customer.42**. Không kết luận candidate là “an toàn để deploy” vì nó đã chặn traversal; ứng dụng production còn phụ thuộc input hợp lệ theo contract.

### 13.5. Positive test: reviewed candidate đồng thời qua hai gate

~~~bash
python3 "$LAB_C/test_contract.py" "$LAB_C/reviewed"
echo "PASS: reviewed candidate meets both checks"
~~~

**Kỳ vọng:** PASS. Trong production, policy còn phải kiểm Unicode/normalization, encoding, length, case folding, database/client dependencies; regex ví dụ chưa đủ để bảo vệ path access thật nếu ứng dụng sau đó nối path không an toàn.

### 13.6. Bài học áp dụng cho library update thực

| Phát hiện | Ý nghĩa | Hành động |
| --- | --- | --- |
| Security test fail | Bản cũ còn hành vi nguy hiểm trong fixture | Không chấp nhận mặc định cũ |
| Contract test fail | Bản candidate từ chối input hợp lệ | Migration/fix code và test |
| Test suite PASS | Hai hành vi được yêu cầu nhất quán trong fixture | Chưa chứng minh toàn hệ thống an toàn |
| Native library đổi ABI | Có thể fail import/load hoặc crash | Thêm native ABI/platform smoke |
| Dependency graph thêm transitive package | Attack surface hoặc runtime size thay | SBOM, SCA, license review |

**Đừng xử lý một functional regression bảo mật bằng cách vô hiệu TLS verification, cấp quyền root hay bỏ input validation**. Cần cân bằng acceptance criteria và có owner của API contract.

## 14. Kết hợp ba loại bằng chứng trước khi lên Kubernetes

### 14.1. Security gate

- Advisory vendor: Fixed package thực tế và version trong candidate.
- SCA/scanner: New/remaining findings đã triage, tool DB freshness và unsupported packages rõ.
- SBOM delta: OS + language dependencies, added/removed packages, license policy.
- Signature/provenance: Signed subject digest, builder identity và source/lockfile revision.
- Policy: Không có package từ repo không phê duyệt, không secret trong layers, không quyền mới bất thường.

### 14.2. Functional/compatibility gate

- App unit/contract/integration tests và schema/message compatibility.
- TLS/CA trust positive và negative; DNS, timezone, locale, native ABI.
- App start/readiness/liveness; non-root/rootfs/read-only runtime.
- Performance baseline: CPU, RSS/OOM, latency/error rate, startup.
- Platform matrix: amd64/arm64, distro/musl/glibc, gVisor/runtime và containerd versions nếu liên quan.

### 14.3. Release operations gate

- Candidate digest chưa bị tag đổi, staging đã chạy đúng artifact.
- Có owner/on-call, change window, canary scope, SLIs, stop thresholds.
- Có previous **approved immutable digest** để rollback và hiểu rõ security risk quay lại.
- DB/queue migrations tương thích hai chiều trong rolling update hoặc có cơ chế rollback dữ liệu riêng.
- Không phá Pod Security/RBAC/NetworkPolicy/registry verification để rollout.
- Đã kiểm maxUnavailable/maxSurge, readiness, resource headroom, PodDisruptionBudget nếu có.

**Nếu bất kỳ gate quan trọng nào FAIL hoặc UNKNOWN:** Dừng promote. Nếu fix chưa có hoặc regression blocker, dùng risk decision có thời hạn và biện pháp giảm exposure đã xác minh, không tự coi pipeline xanh khi thiếu chứng cứ.


## 15. Lab D — Kubernetes staging: rolling update image đã kiểm và rollback có kiểm soát

### 15.1. Mục đích, giới hạn và điều kiện

Lab này minh họa **kiểm tác động ở tầng triển khai** khi thay runtime image (có thể chứa package/library updates): readiness, liveness, quy trình rolling, Pod identity, cấu hình bảo mật và rollback. Đây là **staging rehearsal**, không chứng minh image candidate đã sửa một CVE; bằng chứng đó đến từ **advisory + package inventory + SBOM/SCA** đã qua các gate trước.

**Điều kiện:**

- Kubernetes cluster **test** và quyền tạo namespace, Deployment, Service, exec/logs trong namespace được quản lý.
- Namespace **patch-impact-lab-003** chưa tồn tại; nếu có tài nguyên của người khác, **không dùng/chỉnh/xóa**, chọn tên khác nhất quán.
- Image Python được cho phép; manifest demo dùng **python:3.12-alpine** để dễ chạy. **Mutable tag này chỉ dùng cho lab**, không chấp nhận làm provenance của bản vá production.
- Candidate cần có **image digest thực** đã được platform/security approve, chứa workload tương thích với lệnh Python HTTP server của manifest. Không dùng một digest tự bịa.
- Cluster có CNI, khả năng pull image và admission policy cho Pod Restricted.
- Không deploy Service kiểu LoadBalancer/NodePort và không tiếp xúc Internet từ Pod để làm bài thử.

### 15.2. Xác nhận cluster context và namespace

~~~bash
kubectl config current-context
kubectl cluster-info

# Nếu lệnh sau in namespace đã tồn tại, dừng/chọn tên khác.
kubectl get namespace patch-impact-lab-003 --ignore-not-found

# Chỉ trên cluster test đã cấp quyền; namespace phải là mới và thuộc lab.
kubectl create namespace patch-impact-lab-003

kubectl label namespace patch-impact-lab-003 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace patch-impact-lab-003 --show-labels
~~~

**Kỳ vọng:** Namespace mới có Pod Security Admission Restricted labels. Nếu cluster không enforce PSA hoặc có exemption, ghi rõ **ADMISSION_NOT_VERIFIED**; không áp policy sang namespace production hoặc của team khác.

### 15.3. Deployment/Service demo chạy non-root, rootfs chỉ đọc

Lưu manifest bên dưới thành **patch-impact-003.yaml** trong thư mục bài lab của học viên (không phải file bài học của module):

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: impact-demo
  namespace: patch-impact-lab-003
spec:
  replicas: 2
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: impact-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: impact-demo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          # CHỈ LAB: production thay bằng digest approved bất biến.
          image: docker.io/library/python:3.12-alpine
          imagePullPolicy: Always
          command:
            - python
            - -B
            - -m
            - http.server
            - "18080"
            - --bind
            - 0.0.0.0
            - --directory
            - /tmp
          ports:
            - name: http
              containerPort: 18080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 192Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            failureThreshold: 12
            periodSeconds: 5
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            failureThreshold: 3
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: impact-demo
  namespace: patch-impact-lab-003
spec:
  type: ClusterIP
  selector:
    app: impact-demo
  ports:
    - name: http
      port: 18080
      targetPort: http
~~~

**Phòng vệ:** Rootfs chỉ đọc, container non-root, no-new-privileges, ALL caps dropped, RuntimeDefault seccomp, ServiceAccount token không tự mount, emptyDir có quota và Service chỉ nội bộ. **Không có hostPath, privileged hoặc Docker socket**. Lệnh **python http.server** chỉ dùng cho lab; không được xem là production HTTP server hoặc chứng minh contract ứng dụng thật.

**Giới hạn readiness:** Endpoint **/** trả về HTTP 200 chỉ khi server sẵn sàng, chưa kiểm database, queue hay TLS. Với dịch vụ thật, readiness và integration tests phải phản ánh dependency nghiệp vụ. **maxUnavailable: 0** ở mức Deployment giảm nguy cơ gián đoạn do update nhưng vẫn cần capacity headroom, termination handling và PodDisruptionBudget đúng thiết kế.

### 15.4. Apply dry-run, rollout baseline và xác minh PodSpec

~~~bash
kubectl apply --dry-run=server -f patch-impact-003.yaml

kubectl apply -f patch-impact-003.yaml

kubectl -n patch-impact-lab-003 rollout status \
  deployment/impact-demo --timeout=180s

kubectl -n patch-impact-lab-003 get deployment impact-demo

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo -o wide
~~~

**Kỳ vọng:** 2 replicas Ready/Available khi image và cluster tương thích. Nếu Pod Pending/ImagePullBackOff, điều tra source/arch/registry trước; nếu lỗi Permission denied, không đổi Pod thành root/privileged để ép chạy.

### 15.5. Kiểm quyền của container trước khi update

~~~bash
# Chỉ exec vào Pod lab do chính bạn tạo.
kubectl -n patch-impact-lab-003 exec deployment/impact-demo -c web -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    if touch /etc/should-be-readonly-003 2>/dev/null; then
      echo "FAIL: root filesystem unexpectedly writable"
      exit 1
    fi

    echo "PASS: non-root, no auto token/socket, readonly rootfs"
  '
~~~

**Kỳ vọng:** PASS. Đây là kiểm tra configuration/permissions của **một Pod được chọn**, không chứng minh mọi Pod đều có cấu hình giống nhau. **kubectl exec** tạo process trong container; chỉ dùng trong lab hoặc khi IR cho phép.

### 15.6. Smoke test Service bằng port-forward loopback

Chạy **terminal A**:

~~~bash
# Chỉ forward về loopback của máy người học, không mở 0.0.0.0.
kubectl -n patch-impact-lab-003 port-forward \
  service/impact-demo 18080:18080
~~~

Chạy **terminal B** trên máy test:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/ > /dev/null

echo "PASS: staging service responds"
~~~

**Kỳ vọng:** HTTP 200. Dừng port-forward bằng Ctrl+C trong terminal A sau khi test; không mở management/debug port ra public. Với app thật, thêm **mTLS/TLS/CA**, contract endpoints, 4xx/5xx negative cases và database behavior; HTTP 200 từ server mẫu chỉ là smoke.

### 15.7. Chọn đúng candidate image digest được phép

~~~bash
# THAY bằng đúng immutable image digest đã scan/verify.
CANDIDATE_REF='docker.io/library/python@sha256:REPLACE_WITH_APPROVED_DIGEST'

case "$CANDIDATE_REF" in
  *REPLACE_WITH*)
    echo "BLOCKED: no approved candidate digest"
    exit 1
    ;;
esac

# Candidate phải tương thích với command trong Deployment demo
# và có approval của security + app owner.
printf 'Approved candidate: %s\n' "$CANDIDATE_REF"
~~~

**Không** thử digest ngẫu nhiên chỉ để thấy rollout. Candidate phải chứa một executable Python phù hợp và đúng kiến trúc node; tốt nhất là cùng ứng dụng với base/library patch đã test trong CI. Trong production còn phải kiểm image signature, provenance và SBOM khớp digest.

### 15.8. Diễn tập rolling update với candidate digest

~~~bash
kubectl -n patch-impact-lab-003 set image \
  deployment/impact-demo web="$CANDIDATE_REF"

kubectl -n patch-impact-lab-003 rollout status \
  deployment/impact-demo --timeout=180s

kubectl -n patch-impact-lab-003 rollout history \
  deployment/impact-demo

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo -o wide

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

**Kỳ vọng:** Controller tạo Pod mới từ candidate template, readiness đạt và rollout kết thúc khi cluster đủ resources. **Đối chiếu imageID thực với digest/artifact provenance theo CRI**, vì format imageID có thể không trùng nguyên văn manifest index digest.

**Điểm chính:** Rolling update thay dần replicas. Nó **không phải canary traffic weighting hoàn chỉnh**: muốn 1%, 5%, 20% traffic theo tỷ lệ phải có Service/mesh/ingress routing hoặc chiến lược separate stable/canary và telemetry được quản trị. Lab này diễn tập rollout một Deployment, không giả nhận đã đạt canary traffic split.

### 15.9. Post-update tests và các tín hiệu dừng

~~~bash
kubectl -n patch-impact-lab-003 get deployment impact-demo

kubectl -n patch-impact-lab-003 describe deployment impact-demo

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo

kubectl -n patch-impact-lab-003 get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n patch-impact-lab-003 logs deployment/impact-demo \
  -c web --timestamps --tail=50
~~~

**Kỳ vọng:** Available replicas đạt 2, không CrashLoopBackOff/ImagePullBackOff, không restarts bất thường; Service smoke và test negative còn đúng. **kubectl logs deployment/...** chỉ lấy logs của Pod được chọn theo hành vi kubectl, không thay centralized logs của mọi replicas.

Với production, dừng nếu:

- Readiness giảm, 5xx/p95/p99 vượt guardrails, memory/OOM hoặc startup tăng quá ngưỡng đã phê duyệt.
- TLS/mTLS/CA failures, DNS/Service discovery, database/gRPC contract fail.
- Runtime socket/hostPath/capabilities/ServiceAccount mounts xuất hiện trái chính sách.
- Candidate imageID/signature/digest không khớp approved artifact.
- Security scan/advisory gate hoặc post-deploy CVE verification FAIL.
- Rollout vượt progress deadline hoặc hệ thống thiếu capacity/PDB khiến replicas không sẵn sàng.

**Kubernetes không tự rollback chỉ vì ProgressDeadlineExceeded**; controller báo condition, người vận hành/automation được phê duyệt phải quyết định tiếp.

### 15.10. Diễn tập rollback Pod template

~~~bash
# Chỉ trong namespace lab, sau khi đã ghi nhận kết quả quan sát.
kubectl -n patch-impact-lab-003 rollout undo \
  deployment/impact-demo

kubectl -n patch-impact-lab-003 rollout status \
  deployment/impact-demo --timeout=180s

kubectl -n patch-impact-lab-003 rollout history \
  deployment/impact-demo
~~~

**Kỳ vọng:** Deployment quay về previous revision của Pod template nếu lịch sử vẫn còn và rollout đáp ứng readiness. Nếu previous revision dùng **mutable tag**, image thực được pull lại có thể khác content ban đầu; đó là lý do production phải rollback về **previous approved digest bất biến**.

**Rủi ro:** Rollback có thể đưa CVE đã biết trở lại. Cần decision owner, deadline phát hành fix thay thế, giảm exposure tạm thời và kiểm việc restore database/schema/queue không nằm trong phạm vi **kubectl rollout undo**.

### 15.11. Cleanup có kiểm soát

~~~bash
kubectl -n patch-impact-lab-003 get deployments,services,pods

# CHỈ khi namespace mới này hoàn toàn thuộc bài lab.
kubectl delete namespace patch-impact-lab-003
~~~

Không xóa namespace chứa resource của người khác. Đừng dùng wildcard xóa cluster resources. Nếu có incident/test failure đang cần điều tra, giữ logs/evidence trước khi cleanup.

### 15.12. Bảng nghiệm thu Lab D

| Kiểm tra | Kỳ vọng | Giới hạn |
| --- | --- | --- |
| Namespace riêng và PSA | Enforce Restricted trên test namespace | Không chứng minh tất cả namespace enforce |
| Pod securityContext | Non-root, rootfs RO, seccomp/caps | Không chứng minh không có exploit |
| Baseline 2 replicas Ready | HTTP server mẫu hoạt động | Không xác minh app nghiệp vụ thật |
| Candidate pin digest | Source được approve/verify | Chưa chắc CVE fixed nếu không có advisory/SBOM |
| Rolling update | New Pod UIDs/approved imageID, Ready | Không phải weighted canary |
| Negative writable test | /etc không ghi được | Không đánh giá mọi volume |
| Rollback | Previous Pod template triển khai lại | Không rollback DB/external state |
| Resource/SLO | Không có bất thường trên workload test | SLO production vẫn cần telemetry thật |

## 16. Go/no-go và rollout dần từ staging tới production

### 16.1. Một quy trình có nhiều cổng kiểm soát

~~~mermaid
flowchart TD
    R["Remediation PR"] --> I["Inventory + SBOM diff + vendor advisories"]
    I --> SC{"Security gate"}
    SC -- Fail --> HOLD["Hold + fix/risk decision"]
    SC -- Pass --> T["Unit, ABI, contract, TLS and perf tests"]
    T --> FC{"Functional gate"}
    FC -- Fail --> HOLD
    FC -- Pass --> ST["Staging on supported node/runtime matrix"]
    ST --> CAN["Canary or bounded rolling update"]
    CAN --> SLO{"SLI/SLO + security checks"}
    SLO -- Pass --> P["Promote same immutable digest"]
    SLO -- Fail --> RB["Pause/rollback + investigate"]
    RB --> R
~~~

### 16.2. Các chặng và ngưỡng ra quyết định

| Chặng | Bằng chứng cần có | Ai duyệt |
| --- | --- | --- |
| **PR review** | Advisory, dependency diff, scope, rollback proposal | App owner + DevSecOps |
| **CI build** | Reproducible recipe, SBOM, vulnerability gate, signature/provenance | Platform/CI policy |
| **Staging** | API/ABI/TLS/DB tests, seccomp/PSA, perf baseline | QA/app team |
| **Initial canary** | Đúng digest, traffic nhỏ được giám sát, alert routing | SRE/on-call |
| **Expand canary** | Đủ thời gian mẫu, errors/latency/memory và security signals ổn | SRE + security owner |
| **Production rollout** | Change window, max surge/unavailable, PDB/DB compatibility | Change approver |
| **Post-rollout** | Actual imageIDs, signed artifact, no new critical finding, SLO | App/SRE/security |

**Không bịa tỷ lệ canary hoặc ngưỡng p95 “chuẩn” cho mọi hệ thống.** Cần đặt ngưỡng dựa trên baseline, volume traffic, risk profile và impact window của dịch vụ. Với ít traffic hoặc long-running background jobs, readiness HTTP 200 không đủ; cần canary theo workload behavior tương ứng.

### 16.3. Node OS update khác image update

Nếu CVE thuộc **kernel, kubelet, containerd, CNI hoặc node OS**, quy trình thường cần node pool mới/patch + cordon/drain/reschedule theo platform policy:

- Kiểm phiên bản Kubernetes–CRI–CNI–kernel compatibility.
- Đảm bảo PodDisruptionBudget, cluster capacity và storage attach/detach behavior.
- NodePool canary cho amd64/arm64 và runtime isolation class.
- Thử CSI volumes, DNS, service mesh, eBPF/Falco/Tetragon và GPU/device plugins nếu có.
- Xác minh kernel/CRI patch thực trên node; rebuilding app image **không khắc phục** kernel CVE.
- Có rollback/reprovision node theo provider runbook, không dùng **kubectl exec** nâng node packages.

Đó là change train khác; đừng gộp node patch với app dependency patch nếu không có lý do kỹ thuật bắt buộc.

## 17. Kiểm tra hậu triển khai: đúng package và đúng ứng dụng

### 17.1. Ba bằng chứng không thể thay nhau

1. **Artifact evidence:** Image digest, SBOM, package release, vendor advisory, signature.
2. **Runtime evidence:** Kubernetes thực sự chạy imageID/revision được phê duyệt trên các replica/node/platform.
3. **Behavior evidence:** App tests, SLI/SLO, lỗi TLS/DB, security posture, logs/traces, runtime alerts.

Một artifact có advisory fixed nhưng Pods chưa rollout vẫn còn exposure. Một rollout thành công nhưng app fail contract là regression. Một app xanh nhưng signature mismatch vẫn vi phạm supply-chain policy.

### 17.2. Monitoring nên có trước khi update

- **Application:** p95/p99 latency, error rate/5xx, business transactions, retry/timeout, external dependency failures.
- **Container/Pod:** OOMKilled, restarts, memory RSS, CPU throttling, image pulls, readiness, startup probe failures.
- **Kubernetes:** Deployment conditions, ReplicaSet counts, scheduling, PSA admission, RBAC, NetworkPolicy flow.
- **Security:** New critical findings, runtime secret/socket access, image verification fails, unexpected egress.
- **Registry/CI:** Image digest/tag mutation, signature/provenance, SBOM publication and scanner DB version.
- **Native compatibility:** Missing-symbol crashes, TLS handshake errors, certificate validation, timezone/locale anomalies.

Hãy ghi **pre/post timeline, build/deploy timestamps, change ID, image digest, node pool và release revision**; không dựa chỉ một dashboard hoặc một thời điểm đo.

### 17.3. Giám sát bản vá theo vòng đời

Đối với container bất biến, patch được áp bằng cách **thay image và Pod**, không phải thao tác cập nhật gói trên live filesystem của container. Cần kiểm **tất cả replicas** đã rời digest cũ trước khi đóng ticket. Riêng scheduled Jobs/CronJobs, DaemonSets, StatefulSets và ephemeral Pods có chính sách rollover khác; nên inventory từng loại.

Nếu image tag được rebuild nhưng workload dùng **imagePullPolicy: IfNotPresent** và cùng tag, có thể vẫn dùng cached artifact. **imagePullPolicy: Always** giúp giải quyết theo tag khi Pod mới được tạo, nhưng **không thay thế pin digest** và **không tự thay Pod đang chạy**.

## 18. Troubleshooting sau khi cập nhật OS package hoặc library

| Triệu chứng | Nguyên nhân có thể | Điều tra an toàn |
| --- | --- | --- |
| Scan báo CVE cũ dù đã nâng version | Vendor backport, DB/advisory stale hoặc package khác cùng tên | Kiểm vendor-fixed release và artifact subject |
| CVE biến mất không có package delta | Scanner DB/rule đổi hoặc false positive | So scanner DB/source và packages thật |
| Docker build dùng package cũ | Cached layer, base digest chưa đổi, repo snapshot cũ | Kiểm --pull/--no-cache và locked sources |
| Image nhiều package hơn dự kiến | Dependency transitive/recommends mới | SBOM diff và package manager resolver |
| ImagePullBackOff | Digest sai, registry auth, arch/manifest thiếu | Kiểm signed subject, pull events, không mở anonymous registry bừa |
| CrashLoopBackOff | Missing shared lib, ABI, app config, UID | Logs/previous logs, linker/native smoke |
| Exec format error | Wrong CPU architecture/manifest | So platform và buildx outputs |
| Module import error | Wheel/native addon không phù hợp libc/runtime | Dependency lock, manylinux/musllinux, toolchain |
| TLS handshake fail | OpenSSL defaults/cipher, CA cert chain, mTLS | Positive/negative test, không tắt verify |
| DNS lỗi sau base update | libc resolver, NSS, Alpine musl behavior | DNS search domains, ndots, network policy |
| Timezone/DST thay behavior | tzdata update hoặc timezone assumption | UTC/local conversions, fixed test dates |
| Unicode/collation drift | ICU/locale/database client change | Compare golden outputs và index rules |
| App có thể ghi trước, giờ permission denied | Rootless/non-root hoặc read-only rootfs, volume UID | PodSpec, volume ownership; không bật privileged |
| Pod Ready nhưng business lỗi | Readiness chưa phản ánh DB/queue/API | Contract/e2e và business SLIs |
| p95/memory tăng | TLS/library implementation, native allocations | Canary baseline, CPU/memory profiles |
| Rollout stuck | Probe failures, quota, node resources, PDB/scheduling | kubectl describe/events, status conditions |
| Rollback không phục hồi dữ liệu | Schema migration/external changes | DB rollback plan, compatibility windows |
| Lệnh docker exec apt upgrade không bền | Mutable container, recreate mất change | Rebuild image + digest deploy |
| CVE kernel vẫn tồn tại | Package image khác node kernel | Node patch plan, verify kernel/CRI |
| gVisor workload fail sau patch | Syscall/ABI differences, sandbox compatibility | RuntimeClass/node test và logs |

### 18.1. Trình tự chẩn đoán

1. **Xác minh đúng cluster/context và image digest**; không chạy lệnh vào production khi tưởng staging.
2. So **baseline/candidate source**, package diff, lockfile, image architecture, scanner DB và advisory.
3. Kiểm error từ linker/startup/app logs, probe failures và Kubernetes Events.
4. Kiểm **OS/runtime/library compatibility**, đặc biệt native addons, OpenSSL/CA và glibc/musl.
5. Đối chiếu nguồn metrics/SLIs giữa canary và stable với traffic tương tự.
6. Nếu risk đang tăng, stop rollout/rollback theo runbook, ghi quyết định và rủi ro CVE cũ.
7. Tạo PR sửa đúng thành phần, không vô hiệu chính sách security để “làm cho chạy”.
8. Rebuild, scan, test và promote lại cùng digest đã xác minh.

## 19. Runbook: patch gây TLS failure hoặc ABI regression trong production

**Tình huống:** Một bản ứng dụng mới sử dụng image đã cập nhật OpenSSL/CA packages. Rolling update bắt đầu nhưng canary tăng lỗi TLS mTLS tới hệ thống đối tác, p95 tăng và readiness không phản ánh đường nghiệp vụ này.

### 19.1. Phát hiện và phân loại

1. Xác nhận **change ID, candidate digest, Pod UIDs/node pools**, thời điểm bắt đầu rollout và lỗi.
2. Ghi các **positive/negative TLS test results** tại staging; chứng cứ nào missing?
3. Rà alert từ app logs, network flows, gateway, mTLS trust bundle, certificate rotation logs.
4. Xác định lỗi do **CA trust store, protocol minimum/cipher changes, cert chain**, SNI hoặc app config; không tự suy CVE patch sai.
5. So raw SLO vs stable Pods, kiểm request volume để tránh nhầm low sample size.

### 19.2. Khoanh vùng và rollback

1. **Pause/stop rollout** hoặc route traffic ra khỏi canary theo thiết kế có sẵn.
2. Khi khách hàng bị ảnh hưởng, dùng approved rollback procedure về **last-known-good digest** nếu tương thích state/schema, có sự đồng ý của owner.
3. Ghi rủi ro bảo mật khi quay về image cũ và áp compensating controls có thời hạn (NetworkPolicy, firewall, feature disable) nếu thích hợp.
4. Nếu **CA/certificate không hợp lệ**, **không** dùng disable TLS verify, insecure cipher hoặc bỏ mTLS để khôi phục tạm.
5. Nếu đối tác dùng cấu hình crypto legacy, thống nhất migration/PKI remediation với chủ dịch vụ trước khi retry.
6. Khi suspected exploitation, liên kết runtime logs/credential scope/registry audit; có thể cần IR ngoài rollback.

### 19.3. Sửa và triển khai lại

- Sửa trust chain, CA bundle hoặc app integration trong nguồn đã review; không cài CA tùy tiện từ nguồn không đáng tin.
- Bổ sung TLS positive/negative/contract tests trong CI.
- Rebuild candidate mới, pin digest, scan và ký lại; không sửa image đang chạy.
- Thử trên node/runtime/architecture tương đương production và kiểm metrics.
- Diễn tập bounded canary và rollback trước khi promote.
- Hậu kiểm nguyên nhân, test gap và thay đổi cần thiết cho policy.

**Rollback workload không rollback database schema, external system config hoặc secret rotation.** Nếu các thay đổi đó đã xảy ra, phải có kế hoạch phục hồi riêng và không giả định chỉ một lệnh Kubernetes đã khôi phục toàn bộ dịch vụ.

## 20. Runbook: còn CVE sau update nhưng app vẫn xanh

**Tình huống:** App smoke/contract tests PASS, Pod Ready, nhưng scanner vẫn thấy một critical finding được cho là đã fix ở thư viện OS.

### 20.1. Xác minh trước khi kết luận update thất bại

1. Kiểm **imageID thực** của tất cả Pods cùng revision; có Pod vẫn dùng digest cũ không?
2. Kiểm scanner đang quét **candidate runtime image** hay build stage/old cache/mutable tag.
3. Đối chiếu distro/vendor, package epoch/version/release và advisory fixed version.
4. Nếu package là **third-party, vendored hoặc static binary**, scanner OS vendor có bao phủ không?
5. Kiểm scanner DB timestamp, source và vulnerability description; một DB mới có thể phát hiện vấn đề mới chưa có tại lần scan trước.
6. Kiểm có VEX/NOT_AFFECTED assertion được verify đúng subject digest, không phải waiver tự phát.
7. Kiểm toàn bộ image architectures đã phát hành; arm64 và amd64 có package sets khác nhau.
8. Ghi **FIXED/NOT_AFFECTED/OPEN_UNFIXED/OPEN_FIX_AVAILABLE/UNKNOWN**, kèm evidence links.

### 20.2. Quyết định

| Kết quả | Hướng xử lý |
| --- | --- |
| Package vẫn vulnerable, fix available | BLOCK promote hoặc mở remediation PR mới |
| Vendor backport fixed, scanner upstream sai | Ghi vendor advisory và triage false positive có scope |
| Package là third-party và advisory thiếu | Escalate vendor/source, bổ sung scan/binary analysis |
| Không fix hiện có | Risk exception có owner, expiry, giảm exposure, reevaluate |
| Pod chưa chạy candidate digest | Hoàn tất rollout/redeploy theo change plan |
| Scanner DB mới phát hiện CVE mới | Tạo ticket mới, không sửa lịch sử gate cũ |
| App tests PASS nhưng security gate FAIL | **Không** tự approve chỉ vì service hoạt động |

**Mọi waiver cần căn cứ package/provenance/advisory và thời hạn.** Không dùng ignore toàn severity hoặc tắt scan để pipeline xanh.

## 21. Chính sách khắc phục và đo hiệu quả

### 21.1. Thước đo hữu ích

| KPI | Cách đo | Điểm phải tránh |
| --- | --- | --- |
| Time to remediate | Advisory/triage → rollout digest fixed | Không tính chỉ từ ngày merge PR |
| Fix coverage | Số workload replicas chạy corrected digest | Không tính chỉ số tag mới |
| Residual exposure | Findings còn affected + reachability/risk | Đếm mọi CVE như rủi ro bằng nhau |
| Regression rate | Test/canary failures và rollback incidents | Không chỉ đo tỷ lệ build xanh |
| Artifact traceability | % images có SBOM/signature/provenance | Không coi một signature là app secure |
| Scan data freshness | Tuổi scanner DB/source advisories | Không trộn finding counts từ DB khác mà không ghi |
| Multi-arch parity | OS/app packages, scan, smoke trên từng platform | Không suy amd64 PASS = arm64 PASS |
| Exception hygiene | Owner, expiry, reevaluation và evidence | Ngoại lệ không hết hạn |
| Recovery readiness | % releases có approved immutable rollback artifact | Rollback tag mutable khó lặp lại |
| Post-deploy health | p95/p99, error rate, OOM, SLO | Không chỉ kiểm rollout status |

**Ngưỡng SLA** cho Critical/High/Medium phụ thuộc môi trường, khai thác thực tế, tiếp xúc Internet, dữ liệu nhạy cảm và policy tổ chức. Không bịa ra một con số thời hạn áp dụng chung.

### 21.2. Admission/CI policies cần bảo vệ

- Block unverified image digests trong production nếu policy yêu cầu signature.
- Yêu cầu SBOM phù hợp subject digest và scanner/advisory source.
- Block CVE fix-available theo risk threshold và exception có owner.
- Không cho package repo/trust root thay đổi mà không review.
- Kiểm secret leaks trong build context/artifacts; không đưa credentials vào ARG/ENV/COPY.
- Không tự tăng capabilities, privileged, hostPath hoặc ServiceAccount chỉ để một image mới chạy.
- Kiểm dự phòng khi scanner/registry/admission unavailable: fail-open hay fail-closed cần policy business-continuity có chủ đích.
- Có cách ghi lại waiver/rollback khẩn cấp và kiểm sau sự cố.

## 22. Những sai lầm phổ biến và đối chiếu nhanh

| Cách làm sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Version cao hơn nên đã fixed” | Distro backport, package provenance và advisory khác | Kiểm vendor-fixed version |
| “Scanner không thấy CVE nên image an toàn” | Coverage, static binary, vendor source, DB freshness | Kết hợp SBOM, SCA, VEX, threat model |
| “apt upgrade vào Pod là đủ” | Instance ephemeral, không traceable, replicas lệch | Rebuild immutable image |
| “Tôi đã đổi FROM tag” | Tag mutable và cache/rollout khác | Resolve digest, rebuild, deploy exact digest |
| “Image digest khác là patch thành công” | Artifact có thể đổi metadata/file khác | Package delta + CVE advisory + tests |
| “--no-cache tự kéo base mới” | Base pull và build-layer cache riêng | --pull khi dùng tag, PR cập nhật digest |
| “Đổi libc major như patch minor” | ABI và binary compatibility khác | Broad regression/migration |
| “Cập nhật apt giải quyết kernel CVE” | Kernel chạy trên node | Node OS/kernel maintenance |
| “Chỉ chạy unit test là đủ” | TLS/DB/integration/perf/runtime chưa kiểm | Matrix theo workload |
| “Readiness 200 chứng minh business OK” | Probe chỉ test endpoint | Business SLI/contract tests |
| “Rollout undo sửa mọi thứ” | DB/state/credential changes ở ngoài Pod template | Rollback plan riêng |
| “Có thể tắt TLS verify nếu mTLS fail” | Mất kiểm danh tính peer, tăng rủi ro | Sửa PKI/CA/compatibility |
| “Image signature bảo đảm hết CVE” | Signature chỉ gắn identity/integrity | Scan/advisory/test độc lập |
| “Không cần test arm64” | Package resolution và native ABI khác | Multi-arch build/test matrix |
| “Tắt scan/ignore-unfixed cho xanh” | Che rủi ro và mất trail | Exception có scope, owner/expiry |
| “K8s update image đồng nghĩa Node kernel đã vá” | Hai failure domains khác nhau | Node patch train độc lập |

## 23. Checklist triển khai bài vá OS packages và libraries

### Trước khi bắt đầu

- [ ] Xác nhận owner/service, threat model, CVE/vendor advisory và mức phơi nhiễm thực.
- [ ] Xác nhận OS release/support lifecycle, platform/architecture và base image provenance.
- [ ] Thu baseline immutable image digest, imageID đang chạy và package inventory.
- [ ] Thu SBOM OS/app, lockfiles, build metadata, scanner DB/version và findings.
- [ ] Xác định package nguồn OS vendor, third-party, language registry hay static binary.
- [ ] Lập compatibility matrix: libc/musl, OpenSSL, CA, timezone, locale, DB, network, runtime backend.
- [ ] Có last-known-good digest và phương án rollback state/schema.

### Build và security gate

- [ ] Cập nhật base digest hoặc dependencies/lockfiles đúng scope, có code review.
- [ ] Không sửa live Pod bằng apt/pip/npm; luôn rebuild image.
- [ ] apt-get update/install cùng RUN; package repos được duyệt, cleanup caches.
- [ ] Không chứa token trong Dockerfile ARG/ENV/COPY hoặc image layers.
- [ ] Kiểm dependency transitive added/removed, native binaries và license changes.
- [ ] Rebuild theo CI builder trust, tạo SBOM và ký exact candidate digest.
- [ ] Scan OS/language packages theo vendor advisories, kiểm fixed/affected/unknown.
- [ ] Backports/VEX/waivers có bằng chứng, owner và expiry.
- [ ] Test multi-arch nếu tổ chức phát hành nhiều platforms.

### Functional và negative testing

- [ ] Unit, contract, integration, e2e và migration tests PASS.
- [ ] TLS positive/negative tests, không vô hiệu certificate verification.
- [ ] Test DNS/NSS, CA trust, timezone/DST, Unicode/collation, ABI/native extensions.
- [ ] Non-root, rootfs readonly, seccomp/caps, Secret volume permissions vẫn phù hợp.
- [ ] Performance, startup, memory/OOM và readiness/liveness không vi phạm SLO.
- [ ] Lab A synthetic package/CVE gate negative và positive PASS.
- [ ] Lab B package diff đúng hai approved image digests, không giả định số delta.
- [ ] Lab C phát hiện regression hợp lệ và xử lý bảo mật đồng thời.
- [ ] Lab D staging Pod Ready, imageID đúng, rollback được kiểm thử.

### Staging, rollout và phản ứng

- [ ] Staging chạy đúng candidate digest và platform/runtime giống production.
- [ ] Canary/rolling strategy, maxUnavailable/maxSurge, resource headroom và PDB được review.
- [ ] Có stop thresholds dựa trên latency/error rate, availability và security alerts.
- [ ] Không dùng tag mutable làm bằng chứng rollback; lưu immutable baseline digest.
- [ ] Rollout status và **actual Pod imageIDs** đều được xác minh.
- [ ] Không có hostPath/privileged/ServiceAccount mới ngoài policy do “sửa” permission lỗi.
- [ ] Có on-call/security owner, change record, blast radius và rollback conditions.
- [ ] Sau deploy kiểm tất cả replicas/Jobs/DaemonSets liên quan đã chuyển digest.
- [ ] Ticket chỉ đóng khi corrected version chạy thật, tests/SLO bảo đảm và residual risk có owner.

## 24. Bài tập tình huống và rubric

**Tình huống:** Nhóm sở hữu một API xử lý đơn hàng chạy Kubernetes, image dựa trên Debian và cài thư viện HTTP qua pip. Một CVE liên quan thư viện crypto xuất hiện trong security scan. SRE muốn cập nhật base tag mới cùng distro; developer muốn nâng tất cả Python packages lên latest; một nhóm đề nghị chuyển thẳng sang Alpine để giảm số CVE được scanner báo. CI xanh nhưng canary xuất hiện TLS handshake failures với một đối tác và startup time tăng 2 lần. Registry chỉ lưu tag **orders:stable**, chưa ghi image digest/phát hành provenance.

### 24.1. Nhiệm vụ

1. Phân loại CVE thuộc distro OS package, Python package, bundled binary hay node kernel; nêu cách xác định.
2. Thu baseline image digest, package versions, lockfiles, SBOM và scanner DB version.
3. Tra advisory vendor/maintainer, phân biệt backport với upstream version.
4. Tách scope PR base patch với Python dependency upgrade, nêu rủi ro đổi cả hai.
5. Thiết kế test cho OpenSSL/CA, TLS positive/negative, database protocol, Unicode/serialization.
6. Nêu lý do **Debian → Alpine** không chỉ là patch version, và kế hoạch kiểm musl/native wheels.
7. Thiết kế package/SBOM delta report, policy for added transitive deps và CVE gate.
8. Mô tả cách pin exact candidate digest, signing/provenance và kiểm runtime imageID.
9. Đưa ra guardrails canary, stop thresholds, evidence collection và rollback.
10. Giải thích vì sao rollback Kubernetes Pod template không rollback DB schema.
11. Xây risk record nếu vendor chưa có fix hoặc cần rollback tạm về image có CVE.
12. Nêu cách xử lý TLS failure **không tắt certificate verification**.
13. Thiết kế tests amd64/arm64 và node pool dùng gVisor nếu có.
14. Viết quyết định GO/HOLD/NO-GO, gồm security, functional và operations gates.
15. Nêu cách giám sát sau deploy để đóng ticket remediation có bằng chứng.

### 24.2. Rubric

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Scope | Phân biệt image OS, app libraries, node kernel và scanner DB |
| Advisory | Vendor-fixed version/backport, affected status, reasoned residual risk |
| SBOM/version diff | Added/removed/changed deps, transitive và source provenance |
| Security | SCA/CVE gate, signature/provenance, secret-free build |
| Compatibility | ABI/TLS/CA/DNS/locale/timezone/DB và platform coverage |
| Functional tests | Positive/negative/contract/performance đạt yêu cầu |
| Rollout | Tested digest, real Pod imageIDs, readiness/SLI guardrails |
| Rollback | Immutable prior artifact, plan cho DB/external state và risk CVE quay lại |
| Operations | Owners, observability, audit, waiver expiry và remediation SLA |
| Evidence | GO/HOLD/NO-GO có dữ liệu, không đoán từ tag/scanner count |

### 24.3. Câu hỏi tự kiểm tra

1. Tại sao image chứa CVE dù app đã không dùng package đó vẫn phải triage?
2. Tại sao fix backport của OS vendor có thể mang số upstream version cũ hơn?
3. Package language-level khác OS package cùng tên như thế nào?
4. Vì sao một static binary có thể không được vá khi nâng libssl OS package?
5. Khi docker build dùng tag, --pull và --no-cache tác động khác nhau ra sao?
6. Pin digest giúp reproducibility nhưng có bất lợi nào khi không có update automation?
7. Vì sao không chạy apt upgrade trực tiếp trong Pod production?
8. Khi đổi glibc sang musl cần thử những native extensions/ABI nào?
9. Tại sao ca-certificates patch có thể làm mTLS với đối tác fail?
10. Vì sao negative TLS test phải bảo đảm cert không đáng tin vẫn bị từ chối?
11. Vì sao một scanner finding biến mất không luôn nghĩa package được sửa?
12. Khi PURL/package identity sai, SBOM diff có thể bị đánh giá thế nào?
13. Tại sao cần lưu scanner DB version cùng scan output?
14. K8s rollout status PASS và actual imageID PASS có chứng minh không còn regression nghiệp vụ không?
15. maxUnavailable: 0 có bảo đảm zero downtime tuyệt đối không?
16. Vì sao probe / trả 200 của python http.server chỉ là smoke?
17. Vì sao rolling update không tự là weighted canary?
18. Rollback Deployment có rollback PVC/database schema không?
19. Khi quay về image có CVE, ai cần chấp nhận rủi ro và trong thời hạn nào?
20. Vì sao kernel CVE phải xử lý ở node chứ không bằng Dockerfile?
21. Hệ thống có amd64 và arm64 cần bằng chứng parity nào?
22. Khi không có vendor fix, những biện pháp giảm exposure nào có thể cân nhắc?
23. Vì sao nên test runtime-specific backend như gVisor/Kata riêng?
24. Những lý do nào khiến phải giữ quyết định HOLD dù image đã được ký và scan sạch?

## 25. Nguồn tham khảo và những điều cần nhớ

**Tài liệu kỹ thuật chính thức để kiểm cú pháp và hướng dẫn theo phiên bản công cụ:**

- Docker — Building best practices: https://docs.docker.com/build/building/best-practices/
- Docker — Build cache: https://docs.docker.com/build/cache/
- Docker — Pull by digest: https://docs.docker.com/reference/cli/docker/image/pull/
- Docker — Multi-platform builds: https://docs.docker.com/build/building/multi-platform/
- Docker — Dockerfile reference: https://docs.docker.com/reference/dockerfile/
- Kubernetes — Deployments and rollout status: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — Rolling update walkthrough: https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Configure security context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Disruptions/PDBs: https://kubernetes.io/docs/concepts/workloads/pods/disruptions/
- Kubernetes — Image management: https://kubernetes.io/docs/concepts/containers/images/
- Trivy — Vulnerability scanner/advisory sources: https://trivy.dev/docs/latest/guide/scanner/vulnerability/
- Debian — Security tracker: https://security-tracker.debian.org/tracker/
- Ubuntu — Security notices: https://ubuntu.com/security/notices
- Red Hat — Security updates: https://access.redhat.com/security/updates/
- SPDX — SBOM specification: https://spdx.dev/
- CycloneDX — SBOM specification: https://cyclonedx.org/
- OWASP — Software Component Verification Standard: https://owasp.org/www-project-software-component-verification-standard/

### Ghi nhớ trọng tâm

- **Cập nhật không đồng nghĩa khắc phục:** phải chứng minh package fixed theo advisory, artifact được rebuild, và runtime chạy đúng candidate digest.
- **CVE scan chỉ là một nguồn:** vendor backports, third-party packages, static binaries, VEX, SBOM completeness và scanner DB đều ảnh hưởng kết quả.
- **Nâng OS package có thể làm đổi ABI/TLS/CA/tzdata/locale**, còn nâng language library có thể đổi API/transitive graph; kiểm contract và negative behaviors.
- **Đừng vá Pod sống bằng apt/pip/npm**: immutable image rebuild và promote digest có provenance là đường kiểm soát.
- **Pin digest + update automation** giúp vừa truy xuất đúng artifact vừa nhận patch có review; mutable tags không đủ để kiểm toán.
- **Staging/rolling update cần probe + SLI/SLO + security gates**, không chỉ kubectl rollout status PASS.
- **Rollback luôn mang giới hạn:** previous image có thể còn CVE, DB/external state không tự quay lại, và Pod template không đại diện tất cả system state.
- **Ghi rõ owner, evidence và exceptions có expiry:** một change chỉ DONE khi fixed image thực sự được rollout, tests còn PASS, risk tồn dư được quản trị.
