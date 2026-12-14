# Xây dựng lại image để đưa bản vá vào môi trường chạy

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt khâu thiết kế image, build, phân phối, quét lỗ hổng, SBOM, registry, hạn chế đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Cập nhật và khắc phục.  
> **Chủ đề chính:** Chuyển **bản vá từ nguồn phụ thuộc hoặc base image** thành **image mới đã được kiểm chứng**, đưa chính image đó tới các Pod đang phục vụ lưu lượng và lưu đủ bằng chứng để khẳng định khắc phục thành công.  
> **Môi trường minh họa:** Pipeline CI/CD có registry giả lập `registry.example.invalid`, ứng dụng `orders-api`, namespaces `patch-lab`, `staging` và `production`, Kubernetes Linux node pools. Mọi digest dạng `sha256:<digest-hop-le>` và địa chỉ `example.invalid` là chỗ giữ chỗ, **không phải artifact thật**. Chỉ chạy lệnh thay đổi trên sandbox được cấp phép. Không xóa image, restart node, thay Pod production, đẩy thay đổi registry hoặc cấp quyền cao nếu chưa có change approval.

## 1. Tình huống mở đầu: image đã sửa nhưng Pod vẫn còn CVE

Đội an ninh báo một CVE nghiêm trọng trong package OpenSSL của image `orders-api:1.8`. Developer sửa Dockerfile để sử dụng base image đã có phiên bản package được vá, CI build thành công và push `orders-api:1.8-fixed`. Dashboard scanner chuyển sang trạng thái xanh.

Ba ngày sau, kiểm tra workload đang phục vụ lưu lượng cho thấy một số Pod vẫn đang chạy image cũ. Vì sao?

- Deployment production vẫn tham chiếu `orders-api:1.8`, không phải image mới.
- Một số workload khác là CronJob và StatefulSet vẫn dùng image cũ trong Pod template.
- Tag `1.8` trong registry đã bị ghi đè, nhưng Pods đang chạy không tự thay image khi tag đổi.
- Một node đã cache digest cũ; các Pods chưa được recreate nên giữ tiến trình cũ.
- Canary được deploy bằng digest mới, nhưng Deployment rollout sau đó bị dừng vì readiness thất bại và không có người nhận cảnh báo.
- Cụm có node arm64; image multi-architecture index mới chỉ vá biến thể amd64.
- Báo cáo scanner chỉ phân tích artifact mới trong registry, chưa xác minh `status.containerStatuses[*].imageID` của Pods thực tế.

**Bài học trung tâm:** Sửa Dockerfile, build lại image hoặc thay tag không tự đưa bản vá vào tiến trình đang chạy. Muốn khép kín remediation, phải xác nhận chuỗi **nguyên nhân → thay đổi source/dependency → build artifact → kiểm chứng → deploy → Pod thực tế → hành vi khỏe → chứng cứ**.

### 1.1. Câu hỏi dẫn dắt

1. Lỗ hổng nằm ở lớp nào của image, thư viện nào, OS nào, package nào?
2. Base image mới thật sự có phiên bản đã vá không?
3. Một rebuild từ source cũ có tự lấy bản vá không?
4. Có thể pin digest cũ trong Dockerfile mà vẫn “apt upgrade” được không?
5. Trivy/Grype/SBOM/VEX/provenance trả lời những câu hỏi khác nhau thế nào?
6. Vì sao push tag mới không cập nhật Pods đang chạy?
7. Làm sao biết image được chạy ở từng node/architecture chính là artifact đã scan/ký?
8. Nếu patch làm ứng dụng crash, rollback có khôi phục CVE không? Xử lý ra sao?
9. Phải làm gì với CronJobs, old ReplicaSets, init/sidecar và image cache?
10. Điều kiện nào đủ để đóng ticket remediation và khi nào phải mở exception có hạn?

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt các loại bản vá cho OS user-space, application libraries, language runtime, base image và các thành phần host.
- Thiết kế inventory từ CVE/package/distro đến image digest, workload owners và Pod thực tế.
- Đọc kết quả scanner có xét fixed version, distro advisory, architecture, severity, exploitability và false positives.
- Giải thích tag mutable, digest immutable và sự khác nhau giữa OCI index và platform manifest.
- Viết Dockerfile nhiều stage có base digest được duyệt, non-root và cơ chế cài dependencies có kiểm soát.
- Thiết kế rebuild pipeline dùng source revision, dependency lock, trusted base và protected builder.
- Tạo SBOM, scan image cuối, verify signature/provenance, review exception/VEX và lưu evidence.
- Hiểu cache build, lockfile, mirror, timestamps và các điều kiện ảnh hưởng reproducibility.
- Triển khai Kubernetes Deployment/Job/CronJob/StatefulSet bằng image digest mới, canary hoặc rolling update.
- Giải thích imagePullPolicy, Pod template hash, ReplicaSet rollout, readiness, startup/liveness probes và PDB.
- Kiểm bằng read-only commands rằng mọi Pod/container (gồm init/sidecar khi áp dụng) đã chạy đúng digest.
- Lên phương án rollout, quan sát error budget, rollback an toàn và thu hồi artifact sai.
- Phân biệt patch application image với patch node kernel, CRI, kubelet, CNI, GPU drivers hoặc firmware.
- Ước tính exposure window, MTTR, toil, capacity và chi phí rebuild/rollout.
- Thực hiện các lab an toàn, policy/test matrix, incident drills và hồ sơ đóng ticket.

## 3. Thế nào là “bản vá đã vào môi trường chạy”?

Có năm trạng thái khác nhau:

| Trạng thái | Điều được chứng minh | Điều **chưa** được chứng minh |
|---|---|---|
| Source/lockfile đã sửa | Có thay đổi được review | Artifact đã rebuild hay chưa |
| Image mới build xong | Registry/builder có artifact mới | Artifact có bản vá, ký/scan đạt chưa |
| Image mới đã kiểm | Digest được scan/SBOM/policy chấp nhận | Workload production có dùng digest đó chưa |
| Deployment template mới | Kubernetes controller mong muốn Pods mới | Mọi Pods sẵn sàng và đang chạy digest mới chưa |
| Runtime verified | Pod/container thực đã chạy approved artifact và workload healthy | Các images khác/node host đã sạch hay chưa |

**Đóng remediation** đòi bằng chứng cuối cùng theo scope đã xác định, không chỉ một CI green check.

### 3.1. Biểu đồ vòng đời

```mermaid
flowchart LR
    Report["CVE/advisory + impacted package"]
    Assess["Triage exploitability & scope"]
    Fix["Approved base/dependency patch"]
    Build["Protected rebuild & immutable digest"]
    Verify["SBOM, scan, sign, provenance"]
    Stage["Stage tests + safe deployment"]
    Roll["Gradual production rollout"]
    Runtime["Observe actual Pod imageID + health"]
    Close["Evidence + close or timed exception"]
    Report --> Assess --> Fix --> Build --> Verify --> Stage --> Roll --> Runtime --> Close
    Runtime -->|Failure| Assess
```

### 3.2. “Image sạch” không là trạng thái tuyệt đối

Scanner có thể chưa có advisory mới, không thấy một package vendored hoặc đánh dấu fixed version chưa đúng theo distro. Dùng policy có phạm vi, scan timestamp, scanner DB version, SBOM coverage, exceptions và risk acceptance; tránh tuyên bố image không có lỗ hổng vĩnh viễn.

## 4. Phân loại bản vá: sửa đúng tầng

| Nơi có lỗi | Hướng sửa chủ đạo | Image rebuild có đủ? |
|---|---|---|
| OS user-space package trong image | Cập nhật base digest hoặc package version trong build | Thường có, nếu runtime Pods thực sự dùng image mới |
| Application dependency | Sửa manifest/lockfile, build lại | Có, với artifact/rollout đúng |
| Language runtime trong image | Chọn runtime base/package đã vá | Thường có |
| Package vendored vào binary tĩnh | Recompile với dependency đã vá | Chỉ đổi base image có thể **không đủ** |
| Binary copy từ build stage cũ | Rebuild stage chứa binary và cập nhật copy | Chỉ vá final stage có thể **không đủ** |
| Kernel host hoặc container runtime | Vá node OS/kernel/CRI, reboot/rotate khi cần | **Không** |
| Kubelet, CNI, CSI, GPU driver/firmware | Platform upgrade riêng với node rollout | **Không** |
| Registry auth/credentials bị lộ | Rotate/revoke credentials, điều tra | Rebuild không thu hồi token |
| Misconfiguration: privileged/hostPath | Sửa PodSpec/admission/policy, redeploy | Không chỉ bằng image |
| Data/model artifact độc hại runtime tải | Revoke/replace artifact, kiểm quyền, restart nếu cần | Tùy ứng dụng, thường cần cả data-plane action |
| Kubernetes control-plane vulnerability | Bản vá control plane bởi platform/provider | Không |

### 4.1. Kernel được chia sẻ với host

Một container Linux thường dùng kernel của node, không mang kernel độc lập trong image. Cập nhật Alpine/Debian package trong image **không vá kernel node**; phải có kế hoạch node image/OS patch, live patch có điều kiện hoặc rotate/reboot nodes và kiểm workload continuity.

### 4.2. Static binary không được “vá” khi đổi base

Một Go/Rust/C/C++ binary có thể nhúng dependency vào binary. Nếu CVE ở dependency đã statically linked, chỉ đổi runtime base chưa chắc đổi bytes của binary. Cần rebuild code với dependency đã vá, xác minh link/import metadata/SBOM và functional tests.

### 4.3. Multi-stage Dockerfile có nhiều nguồn CVE

Final image có thể chứa binary sinh từ builder, libraries từ runtime stage, artifacts từ internet và copied files. Phải biết **stage nào tạo artifact đang chạy**. Quét chỉ builder stage hoặc quét chỉ OS packages của final image chưa đủ đánh giá toàn bộ source dependencies.

## 5. Từ một CVE tới phạm vi ảnh hưởng: tạo hồ sơ chuẩn

Trước khi patch, cần ít nhất:

```yaml
# Hồ sơ minh họa, không phải Kubernetes resource.
finding_id: VULN-LAB-001
advisory: CVE-20XX-XXXX
package:
  name: libexample
  installed_version: "2.0.1"
  fixed_version: "2.0.2"
  ecosystem: debian
  source: vendor_advisory
image:
  repository: registry.example.invalid/orders/api
  digest: sha256:<old-digest>
  os: debian
  architecture: amd64
workloads:
  - kind: Deployment
    namespace: production
    name: orders-api
severity: high
exposure: internet_facing
owner: orders-platform
ticket: SEC-LAB-001
```

Giá trị CVE, package và digest đều **giả**, không thể dùng làm bằng chứng CVE thật. Một finding thực phải có link advisory và affected/fixed version theo vendor/distro phù hợp, không suy đoán từ CVSS đơn độc.

### 5.1. Khi nào ưu tiên cao?

Cân nhắc mức độ khai thác đã biết, reachable code path, network exposure, privileges, data sensitivity, exploit preconditions, compensating controls, bản vá có sẵn và service criticality. Một CVE “critical” ở package không được sử dụng có thể có risk khác với CVE “high” trong library phục vụ request từ Internet.

### 5.2. Không bỏ qua “không có bản vá”

Nếu vendor chưa công bố fixed version, **rebuild nguyên trạng không khắc phục**. Cần mitigations như vô hiệu feature, hạn egress/ingress, giảm privilege, tách node, WAF/rule phù hợp, chọn dependency khác hoặc chấp nhận risk có hạn và theo dõi advisory.

### 5.3. Phân biệt vulnerability và exposure

Image chứa package bị ảnh hưởng chưa chắc workload exposed với cùng khả năng khai thác; điều đó cần đánh giá riêng. Nhưng “chưa chứng minh reachable” không tương đương “đã an toàn”. Ghi coverage gap và kiểm xác minh.

## 6. Inventory image: repository, tag, digest, architecture, workload

### 6.1. Dùng digest làm khóa truy vết

Tag như `orders-api:1.8` có thể bị ghi đè. Digest OCI content-addressed xác định manifest/index bytes cụ thể. Kubernetes PodSpec `image` có thể chứa tag hoặc digest; Pod status có `imageID` phản ánh image được runtime sử dụng nhưng định dạng imageID khác nhau theo runtime/registry, cần normalize/đối chiếu.

### 6.2. Một tag có thể trỏ tới OCI index nhiều nền tảng

Một multi-architecture OCI image index có thể trỏ tới manifest dành riêng `linux/amd64` và `linux/arm64`. Patch dành cho amd64 nhưng quên arm64 có thể để arm64 Pods vulnerable. Registry digest của index và platform manifest digest khác nhau; evidence phải ghi **index + per-platform child manifests** hoặc xác định exact runtime artifact.

### 6.3. Lập bảng phạm vi

| Workload | Namespace | Container | Desired image | Actual platform | Status |
|---|---|---|---|---|---|
| Deployment/orders-api | production | app | `orders/api@sha256:<old>` | linux/amd64 | Impacted |
| CronJob/orders-cleanup | production | batch | `orders/cleanup@sha256:<old>` | linux/arm64 | Verify |
| StatefulSet/orders-cache | production | exporter sidecar | `exporter@sha256:<old>` | linux/amd64 | In scope |
| DaemonSet/log-agent | platform | agent | `log-agent@sha256:<...>` | linux/amd64 | Different owner |

Nếu tìm kiếm chỉ namespace production và bỏ qua initContainers, sidecars, CronJobs hoặc jobs đã tạo từ template cũ, scope thiếu. Các system namespaces và node images cần owner riêng.

### 6.4. Registry access và app runtime là hai inventory khác nhau

Registry có 100 images cũ không đồng nghĩa cả 100 đang chạy; ngược lại, một Pod vẫn có thể đang chạy image cũ sau khi registry tag chuyển hướng. Dùng **registry inventory + workload desired state + Pod actual state** để gắn đúng rủi ro.

## 7. Base image: cập nhật theo nguồn tin cậy

Một base image là chuỗi phụ thuộc supply-chain. Khi vendor phát hành bản vá OS package, có thể có base digest mới. Chỉ ghi `FROM debian:stable` không chứng minh build lấy được fixed version.

### 7.1. Tag và digest

```dockerfile
# Fragment minh họa: thay bằng actual approved manifest digest.
FROM registry.example.invalid/base/python@sha256:<approved-base-digest>
```

Digest pinning cho phép xác định artifact đầu vào, nhưng **để nhận bản vá phải chủ động nâng digest**. Rebuild với digest cũ và lockfile cũ có thể tạo image có cùng CVE. Nếu sử dụng tag mutable, phải có cơ chế resolve và ghi exact input digest/provenance.

### 7.2. Cần đọc advisory của đúng distro

Debian/Ubuntu/Alpine/RHEL-like distributions có chính sách backport bản vá; fixed package version và CVE status không luôn tương đương upstream semantic version. Không kết luận vulnerable chỉ vì version number thấp hơn upstream nếu distro vendor đã backport fix. Kiểm scanner distro matching và upstream/vendor advisories.

### 7.3. Base image tối giản có trade-off

Distroless/scratch có thể giảm packages và attack surface, nhưng không tự loại CVEs trong binary, copied libraries hoặc static dependencies. Debugging khó hơn; chuẩn bị ephemeral debug workflow có kiểm soát, không nhúng shell/apt manager vào runtime image chỉ cho tiện.

### 7.4. Không dùng `latest` làm patch policy

Một image có tag `latest` vẫn có thể chưa rebuild, không có compatibility testing và không xác định được bytes sau triển khai. Dùng release version/digest, provenance, scan, integration tests và approved promotion.

## 8. Cập nhật OS packages: đúng distro, đúng build stage

### 8.1. Ví dụ Debian/Ubuntu-like

```dockerfile
# CHỈ MINH HỌA: thay base bằng digest thật do team approve.
FROM registry.example.invalid/base/debian@sha256:<approved-digest>
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
```

Ở đây `apt-get update` chỉ refresh package index trong **build image**, không cập nhật toàn bộ packages đã có. Nếu vendor fixed version nằm trong package đã cài, cần base digest mới hoặc một bước upgrade/installation rõ ràng, theo OS policy. Không tuyên bố Dockerfile trên đã vá OpenSSL.

### 8.2. Ví dụ Alpine-like

```dockerfile
# MINH HỌA: base/digest là placeholder.
FROM registry.example.invalid/base/alpine@sha256:<approved-digest>
RUN apk add --no-cache ca-certificates
```

Tương tự, `apk add` chỉ cài packages được khai; để cập nhật package đã có, cần strategy cập nhật base image hoặc `apk upgrade` có kiểm soát khi phù hợp. Package DB và package version trong final image phải được quét lại.

### 8.3. Tại sao “apt upgrade tất cả” có thể có rủi ro?

Nếu nâng packages không kiểm version, build có thể lấy dependency versions khác nhau theo thời điểm, làm giảm reproducibility và mở đường regression. Nhiều tổ chức chọn **rebuild từ base mới đã được tested** thay vì patch từng container đang chạy. Trường hợp phải upgrade trong Dockerfile, cần record versions, changelog, tests và provenance.

### 8.4. Không cài patch vào container đang chạy

Chạy `apt upgrade` bằng `kubectl exec` có thể mất thay đổi khi Pod restart và tạo drift khỏi signed image, đặc biệt khi root filesystem read-only. Phương pháp đúng: sửa source/Dockerfile/lockfile, build image mới, ký/scan và redeploy.

## 9. Dependency patch và lockfile

Những CVE ở Python/Node/Java/Go/JavaScript dependencies phải được sửa tại manifests/lockfiles hoặc source pinning, không chỉ cập nhật OS base.

### 9.1. Python

- Dùng `requirements.txt` với hashes/lockfile hoặc công cụ lock tương ứng.
- Xác định dependency trực tiếp/transitive và patched version có tương thích code.
- Build wheel/venv từ source pin đã review.
- Tránh tự tải package mới trong entrypoint runtime.
- Kiểm package chứa native extension và OS libraries liên quan.

### 9.2. Node.js

- Sửa `package.json`/lockfile bằng công cụ package manager đã được kiểm soát.
- Dùng `npm ci` hoặc cơ chế frozen install tương ứng, không xóa lockfile để “lấy bản mới”.
- Quét transitive dependency và native modules.
- Kiểm production subset sau pruning dev dependencies nếu chiến lược build hỗ trợ.

### 9.3. Java

- Sửa dependency management/BOM, Maven/Gradle lock ở nơi có.
- Kiểm JDK/JRE base image và application JAR/WAR/uber-JAR.
- Quét SBOM cả nested JARs/archives; CVE có thể nằm trong shaded library.
- Test JVM compatibility, memory limits, TLS/certificates và startup.

### 9.4. Go/Rust/C++

- Nâng module/crate/library, rebuild binary và rà link mode.
- Static binaries mang dependency code, đổi final image không tự cập nhật.
- Ghi toolchain/compiler version và build provenance.
- Test trên đúng architecture và libc/musl/glibc nếu có.

### 9.5. Lockfile cho khả năng lặp lại

Một lockfile cũ có thể giữ fixed base mới nhưng vulnerable app package cũ. Ngược lại, lockfile được cập nhật nhưng Dockerfile final stage copy binary cache cũ vẫn có CVE. Cần kiểm bytes của artifact cuối bằng scan/SBOM/binary evidence.

## 10. Multi-stage build: sửa đúng stage có đường tới runtime

```mermaid
flowchart LR
    Src["Reviewed source + lock"]
    Builder["Builder stage: compiler + deps"]
    Binary["Compiled/package artifact"]
    Base["Runtime base digest + OS libs"]
    Final["Final runtime image digest"]
    SBOM["SBOM + image scanner"]
    Src --> Builder --> Binary --> Final
    Base --> Final --> SBOM
```

### 10.1. Ví dụ đường build hợp lệ

```dockerfile
# Ví dụ cấu trúc. Tất cả các base digests là placeholders.
FROM registry.example.invalid/build/go@sha256:<approved-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/orders-api ./cmd/server

FROM registry.example.invalid/runtime/minimal@sha256:<approved-runtime-digest>
COPY --from=build /out/orders-api /app/orders-api
USER 10001:10001
ENTRYPOINT ["/app/orders-api"]
```

- Nếu CVE nằm trong Go module được link vào `orders-api`, cập nhật `go.mod`/`go.sum` và rebuild binary.
- Nếu CVE ở runtime image OS library có trong final image, cập nhật runtime base digest.
- Nếu CVE ở builder-only package không xuất hiện trong final image, đánh giá riêng rủi ro build compromise và artifact provenance; không mặc nhiên coi runtime exposed, cũng không bỏ qua việc bảo vệ build environment.
- Nếu `CGO_ENABLED=0` không phù hợp ứng dụng, dùng cấu hình build đúng project; ví dụ này không được xem như lệnh triển khai production.

### 10.2. Cache có thể làm kết quả bị hiểu nhầm

Cache layer giúp tiết kiệm thời gian nhưng có thể tái sử dụng dependency/binary nếu inputs không thay. Không vô hiệu cache bừa bãi cho mọi job; ưu tiên dependency lock, content hashes, cache key được thiết kế đúng, controlled clean rebuild khi nghi patch không vào artifact.

### 10.3. “Đã cập nhật Dockerfile” không đủ

Phải chứng minh digest cuối khác digest bị ảnh hưởng khi patch thực sự thay content, SBOM có version/commit cố định, scanner không còn finding theo tiêu chí, và runtime đã nhận artifact đó. Image ID đổi do metadata timestamp không tự chứng minh package được vá.
## 11. Rebuild deterministic, reproducible và “freshness” là ba khái niệm

### 11.1. Rebuild deterministic

Khi cùng source, dependency versions, base bytes, toolchain và build settings, artifact có tính nhất quán theo ràng buộc môi trường. Mục tiêu là giảm yếu tố bất ngờ, dễ diff và điều tra. Nhiều build systems vẫn đưa timestamps, paths hoặc metadata thay đổi vào artifact, vì vậy digest khác không phải bằng chứng patch.

### 11.2. Reproducible build

Hai builder độc lập tạo bytes giống hệt trong điều kiện được định nghĩa là mục tiêu tốt nhưng không phải điều kiện mặc định của tất cả app images. Có thể bắt đầu bằng **reproducible inputs và provenance**, dần kiểm build output equivalence với workload quan trọng.

### 11.3. Rebuild “mới” không có nghĩa đã cập nhật

Một CI job chạy hôm nay có thể dùng pinned base digest và lockfile từ tháng trước, vẫn vulnerable. Ngược lại, rebuild dùng mutable tags mà không ghi input digests làm khó biết chính xác gì đã thay. Đo **patch freshness** bằng input dependency/OS version và advisory state, không bằng thời gian build đơn thuần.

### 11.4. Yêu cầu tối thiểu

- Git commit và reviewed patch PR.
- Approved base image digest, builder image digest, toolchain version.
- Dependency lockfile/hash, package repository/mirror policy.
- Input image digests theo architecture.
- SBOM trên final output, scan report với DB/advisory timestamp.
- Build provenance attestation và signed final digest.
- Integration/release test result, deployment manifest revision.
- Actual runtime image digest evidence.

## 12. Kích hoạt rebuild: từ advisory tới change request

Một remediation pipeline có thể bắt đầu từ CVE alert, base-image advisory, dependency bot PR, scanner delta, SBOM matching hoặc security incident.

### 12.1. Quy trình khởi tạo

1. Nhận advisory và xác định package/ecosystem/affected ranges.
2. Map vào image digests đang chạy và owners.
3. Triage severity, exploitability, business impact và deadline.
4. Chọn fixed upstream/distro package hoặc mitigation nếu chưa có fix.
5. Tạo change request gắn advisory, service, workload, target platform.
6. Cập nhật base digest/dependencies/lockfiles ở protected repository.
7. Review source + build config + supply-chain permissions.
8. Khởi chạy **protected** CI từ đúng commit, tránh untrusted PR tự xuất bản.
9. Build, scan, SBOM, attest/sign, test, rồi promote digest.
10. Deploy và xác minh actual Pods đã đổi, đóng ticket có evidence.

### 12.2. Ai được phép quyết định?

Developer sửa code; platform team quản base/runner/registry policies; security review exceptions, scanner policy và signature; SRE chịu rollout capacity/SLO; service owner xác nhận functional behavior. Không yêu cầu một người tự mình có toàn quyền sửa, ký và deploy production không qua kiểm soát.

### 12.3. Automation có giới hạn

Dependabot/Renovate và base-image update bots có thể tạo PR, nhưng không tự chứng minh version tương thích hay runtime Pods được thay. CI phải có release gates; tự động deploy critical patches có thể chấp nhận theo policy nếu rollback và risk controls đã chuẩn bị, không mặc định mọi patch tự lên production.

## 13. CI pipeline bảo vệ quyền và bằng chứng

```mermaid
flowchart TD
    PR["Reviewed patch PR / locked inputs"]
    CI["Isolated CI builder + least privilege"]
    Image["OCI image per platform + manifest digest"]
    SBOM["SBOM + vuln scan + policy"]
    Test["Unit/integration/security smoke tests"]
    Sign["Trusted signing/attestation"]
    Stage["Stage by exact digest"]
    Canary["Canary in production"]
    Verify["Actual Pod image IDs + SLO"]
    Close["Remediation evidence / close"]
    PR --> CI --> Image --> SBOM --> Test --> Sign --> Stage --> Canary --> Verify --> Close
    SBOM -->|Fail| PR
    Test -->|Fail| PR
    Verify -->|Fail| PR
```

### 13.1. Ví dụ CI pseudocode

```yaml
# PSEUDOCODE, KHÔNG phải schema CI của GitHub/GitLab/Jenkins.
pipeline:
  source: reviewed_protected_commit
  builder:
    isolation: ephemeral_runner
    identity: short_lived_federated_identity
    network: approved_registry_and_dependencies
  steps:
    - resolve_approved_base_digest
    - verify_lockfiles_and_source
    - build_linux_amd64_and_arm64
    - generate_sbom_for_each_result
    - scan_final_oci_images
    - run_unit_integration_and_security_tests
    - sign_and_attest_output_digests
    - publish_to_quarantine_registry
    - promote_exact_verified_digest
    - update_deployment_manifest_by_digest
    - rollout_canary_and_verify_runtime
  failure_policy: do_not_promote
```

Không áp cấu trúc này trực tiếp vào CI thật; chuyển sang syntax hợp lệ của nền tảng và kiểm workflow permissions.

### 13.2. Phân quyền quan trọng

- PR từ fork/untrusted source không được hưởng production registry write/signing keys.
- Builders có credential đọc dependencies và push staging đúng repository, không được xóa toàn registry.
- Signing identity phải chứng minh protected workflow/source và chịu policy từ chối.
- Deploy identity chỉ update workloads/namespaces được giao, không cluster-admin.
- Human approvals/JIT cho exceptions hoặc emergency hotfix cần audit.
- CI logs và artifacts không chứa image pull tokens, private keys hoặc customer data.

### 13.3. Self-hosted runner cũng là tài sản cần vá

Một runner cũ/multi-tenant có thể bị tấn công qua untrusted build scripts. Protected, ephemeral builders giúp giảm contamination. Build image được ký bởi một pipeline bị compromise vẫn có thể độc hại; provenance cần được đánh giá cùng builder security.

## 14. SBOM trước và sau patch: chứng minh package nào thay

SBOM (Software Bill of Materials) là danh sách các components được phát hiện hoặc khai báo, có thể theo SPDX/CycloneDX và metadata khác. SBOM không bảo đảm toàn bộ code, firmware hay vendored components đều được nhìn thấy.

### 14.1. So sánh delta phù hợp

| Thành phần | Image cũ | Image mới | Kiểm cần có |
|---|---|---|---|
| OS package ảnh hưởng | Version V | Fixed package V' | Advisory của đúng distro |
| Application library | Vulnerable version | Patched version | Lockfile + build output |
| Language runtime | Runtime A | Runtime B | Vendor release/support |
| Base image | Digest old | Digest new | Signed/approved digest |
| Binary có linked deps | Hash old | Hash new | Link metadata, source rebuild |
| Image architecture | amd64/arm64 cũ | amd64/arm64 mới | Scan từng variant |
| Unexpected new component | None | Package X | Review supply-chain risk |

### 14.2. Không dùng “số CVE giảm” làm bằng chứng duy nhất

Nếu scanner không nhận ra OS distro hoặc SBOM bị mất package metadata, số findings có thể về 0 vì **coverage giảm**, không phải patch thành công. Kiểm total package count, package identity quality, scan scope, scanner DB age và policy.

### 14.3. Tìm phần còn vulnerable

Lỗ hổng có thể nằm ở binary tĩnh, JAR nested, Python wheel vendored, OS image layer hoặc init/sidecar image riêng. Một SBOM final image không thay inventory mọi runtime containers trong Pod.

### 14.4. Lưu SBOM gắn immutable identity

SBOM nên được gắn với **output image digest** và platform variant tương ứng; không để file `sbom-latest.json` không biết thuộc image nào. Nếu SBOM tạo trước khi build cuối hoặc trước khi push và artifact bị thay, evidence không còn chính xác.

## 15. Quét lỗ hổng sau rebuild: hiểu PASS và false positives

Ví dụ scanner được dùng phổ biến gồm Trivy hoặc Grype; kết quả phụ thuộc công cụ/DB, version, config và OS metadata.

### 15.1. Cần scan đúng artifact

Scan **image cuối đã push theo digest** hoặc bảo đảm digest của local build khớp artifact được promote, không chỉ scan Dockerfile/source repo hoặc image tag mới có thể chuyển hướng.

### 15.2. Các thông tin cần giữ

- Image index/manifest digest, target architecture.
- Scanner name/version và vulnerability DB timestamp.
- Package name/version, ecosystem/distro, source advisory.
- Fixed version (nếu có), severity theo nguồn được duyệt.
- Detection method/package inventory fidelity.
- Findings excluded, VEX/exception references.
- Signed reports/SBOM artifact references và CI run ID.

### 15.3. Không có fixed version

Một số scanner có thể báo CVE nhưng `FixedVersion` trống. Điều này không có nghĩa không nguy hiểm; cũng không thể ép `apt-get upgrade` thành bản vá chưa được vendor cung cấp. Review mitigations và exception có hạn, giữ alert active.

### 15.4. False positive và VEX

VEX có thể nêu lý do một sản phẩm không bị ảnh hưởng bởi một vulnerability trong ngữ cảnh cụ thể, ví dụ code không hiện diện hoặc không reachable. Không dùng VEX như cờ “ignore all” không có bằng chứng; phải có issuer, scope, affected digest, justification, expiry/review và phê duyệt phù hợp.

### 15.5. Không chỉ đánh giá severity

Một finding low có exploit path thật có thể đáng ưu tiên hơn high không reachable; tuy nhiên phải ghi dữ liệu hỗ trợ, không tự giảm severity để vượt gate. Kiểm cả CVEs mới xuất hiện do upgrade packages.

## 16. Image signature, provenance và attestation

### 16.1. Signature trả lời câu hỏi gì?

Chữ ký cryptographic gắn với artifact digest giúp xác minh identity người/CI ký và integrity artifact, theo trust policy. Nó **không chứng minh code không có CVE**.

### 16.2. Provenance trả lời câu hỏi gì?

Provenance (ví dụ theo SLSA/in-toto) mô tả artifact đã được build ở đâu, từ source revision nào, builder identity/parameters/inputs nào. Đây là thông tin để kiểm source chain; không thay test ứng dụng hoặc scan.

### 16.3. SBOM và scan trả lời câu hỏi gì?

- SBOM: có những components nào được phát hiện/khai báo.
- Scanner: theo DB/advisories hiện tại, component nào có findings.
- Attestation: bên nào tạo/tuyên bố thông tin và gắn với digest nào.
- Admission policy: workload image/digest có phù hợp quy định release không.
- Runtime evidence: Pod thực sự đã chạy artifact tương ứng chưa.

### 16.4. Keyless/short-lived identity

Có thể dùng workload identity hoặc keyless signing trong CI được bảo vệ, với kiểm issuer/subject/audience và transparency log theo chính sách. Không gắn key riêng vào Dockerfile, repo hay environment logs. Mọi phương án ký phải có trust root, expiration và revocation/runbook.

### 16.5. Chống time-of-check/time-of-use

Nếu scan tag `orders-api:fixed` rồi tag bị đổi trước deploy, artifact được chạy có thể khác artifact được scan. Hãy **scan, ký, attest và deploy bằng cùng immutable digest**, với registry permissions chặn mutation/unauthorized deletion theo thiết kế.

## 17. Multi-platform OCI images và bản vá đủ kiến trúc

### 17.1. OCI index vs child manifest

Một OCI image index/multi-arch manifest list trỏ tới một hoặc nhiều platform manifests. Kubernetes runtime chọn manifest tương thích node OS/architecture. Index digest là tham chiếu tốt cho release, nhưng evidence nên xác nhận **từng child image** được scan, có patch và tương thích.

### 17.2. Test matrix cần thiết

| Platform | Base digest fixed | App build | Scan | Integration | Runtime verify |
|---|---|---|---|---|---|
| linux/amd64 | PASS | PASS | PASS | PASS | PASS |
| linux/arm64 | PASS | PASS | PASS | PASS | PASS |
| linux/arm/v7 (nếu hỗ trợ) | PASS/HOLD | PASS/HOLD | PASS/HOLD | PASS/HOLD | PASS/HOLD |
| Windows nodes (nếu có) | Image/OS riêng | Separate | Separate | Separate | Separate |

Không ghi N/A nếu production có Pods ở architecture đó mà image không tồn tại hoặc chưa có fix; phải xử lý capacity/placement hoặc hold release.

### 17.3. Cross-build không thay runtime testing

QEMU/emulation hoặc buildx có thể giúp build multi-arch nhưng không tự chứng minh binary hoạt động trên physical arm64 hardware, có đúng CPU feature flags hoặc linked dynamic libraries. Cần ít nhất smoke test trong node pool đại diện trước production.

### 17.4. Không nhầm index digest và runtime imageID

`imageID` có thể trình bày child digest hoặc tên format runtime-specific, không bằng literal index digest; cần normalize và resolve OCI index→child manifest mapping. Nếu chỉ so hai chuỗi mà khác, có thể báo sai “Pod chưa patch” dù đang chạy đúng variant.

## 18. Registry promotion và tính bất biến của release

### 18.1. Promotion không build lại vô tình

Lý tưởng là promote **cùng artifact digest đã được test/ký** qua staging và production registry/repository, hoặc xác minh destination digest tương ứng sau copy. Build lại mỗi environment có thể tạo bytes khác và làm mất tính liên tục của evidence.

### 18.2. Registry quyền tối thiểu

- Builder push vào quarantine/staging repo, không được overwrite production digest.
- Release promotion chỉ sau security/functional gates đạt.
- Runtime nodes chỉ có quyền pull scope cần thiết.
- Signature/SBOM/provenance objects đi cùng digest/subject khi replication.
- Audit manifest upload/tag mutation/delete/retention.
- Tách quyền publisher, signer, promoter, deployer và cleanup service.
- Thiết kế lifecycle không xóa image đang được chạy hoặc cần rollback hợp pháp.

### 18.3. Tags dùng như nhãn release, không làm identity

Tag `1.8.4` tiện quan sát, nhưng digest mới là release identity. Một tag bị mutable theo registry policy, do đó controller manifests nên pin digest và CI xác nhận tag→digest nếu tổ chức vẫn dùng tags.

### 18.4. Image retention và rollback

Không xóa artifact cũ ngay nếu còn Pods phụ thuộc hoặc cần forensic/rollback. Nhưng rollback tới image có CVE nghiêm trọng có thể không chấp nhận, cần kế hoạch forward fix hoặc rollback đến **known-good image không vulnerable** đã có trong registry.

## 19. Kiểm thử đúng thứ tự trước khi deploy

### 19.1. Static và supply-chain gates

- Dockerfile/policy lint, không root mặc định, không copy Secrets.
- Base image and dependency provenance.
- SBOM generation/coverage validation.
- Vulnerability scan, fixed-version checks, accepted exceptions.
- Signature and attestation verification.
- IaC/Helm/Kustomize manifest policy checks.
- Kubernetes Pod Security Restricted/Baseline phù hợp, least-privilege SA.

### 19.2. Functional regression tests

- Unit/API contract/integration tests.
- TLS certificates/CA bundle, DNS, file permissions.
- Non-root container startup và writable dirs.
- Database migrations và backward/forward compatibility.
- Health endpoints/startup/readiness/liveness.
- Network egress allowlist, Kubernetes Secret projection.
- Resource requests/limits và startup/cold image pull.
- Cross-architecture smoke nếu production chạy nhiều platform.

### 19.3. Security regression tests

- App vẫn không dùng `privileged: true`, hostPath/CRI socket hay root không cần.
- TLS/crypto library fixed version thật được link/dùng.
- Không tải unsigned code/model/artifact sau startup.
- Admission vẫn chỉ chấp nhận signed images/digests.
- ServiceAccount IAM không mở rộng do image change.
- Runtime detection canaries vẫn quan sát process/file/network events theo policy.

### 19.4. “Scanner PASS” nhưng app không chạy

Nếu base mới thay libc, cert bundle, OpenSSL API, UID hoặc start command, image có thể không tương thích. Không bỏ functional gate để “vá CVE cho kịp” nếu sẽ phá dịch vụ; phải đánh giá mitigations có hạn và ưu tiên bản vá tương thích.

## 20. Deployment manifest: pin digest để rollout có thể kiểm

### 20.1. Cấu hình Deployment minh họa

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: patch-lab
spec:
  replicas: 3
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
        release: patch-2026-12
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/orders/api@sha256:<approved-image-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet: {path: /health/startup, port: 8080}
            failureThreshold: 30
            periodSeconds: 2
          readinessProbe:
            httpGet: {path: /health/ready, port: 8080}
            periodSeconds: 5
          livenessProbe:
            httpGet: {path: /health/live, port: 8080}
            periodSeconds: 10
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
```

Manifest này chỉ có tính **giảng giải**: image digest placeholder phải thay bằng digest OCI hợp lệ và endpoints/SA/quotas phải phù hợp môi trường lab. Không apply nguyên văn vào production.

### 20.2. Vì sao rollout xảy ra?

Deployment tạo ReplicaSet mới khi `spec.template` thay đổi. Thay image digest trong Pod template là một thay đổi làm controller rollout. Chỉ push tag mới trong registry **không cập nhật `spec.template`**, nên không tự tạo ReplicaSet mới.

### 20.3. Readiness khác liveness

- Startup probe cho app có thời gian khởi động dài; nếu fail liên tục tới threshold, container có thể bị restart.
- Readiness fail làm Pod không được coi sẵn sàng để nhận service traffic theo endpoints, tùy routing.
- Liveness probe fail có thể restart container; đặt sai dễ tạo restart loop khi app load cao.

### 20.4. Tại sao `maxUnavailable: 0` không bảo đảm zero downtime?

Nếu thiếu capacity, quota, PodDisruptionBudget, backend dependency, dịch vụ chỉ có một replica hoặc traffic không qua readiness-aware routing, rollout vẫn có rủi ro. Phải test SLO, capacity và rollback, không coi một field YAML là SLA.
## 21. ImagePullPolicy, tag và cache: hiểu đúng điều gì thay đổi

### 21.1. `IfNotPresent` không tự tìm bản vá

Nếu image đã có trong node cache, kubelet/runtime có thể dùng lại image tương ứng. Với digest pinning, cache cùng digest là hợp lệ vì content-addressed; với **tag mutable**, các nodes có thể dùng các digest khác nhau. Không ghi đè tag và tin rằng tất cả Pods đang chạy tự lấy bản mới.

### 21.2. `Always` không refresh container đang chạy

`imagePullPolicy: Always` khiến kubelet resolve reference khi bắt đầu container; bytes trùng digest có thể vẫn dùng cache. Nó không tự cập nhật ứng dụng đã chạy khi tag di chuyển, cũng không thay security gates/rollout. Để vá, thay Pod template sang digest đã kiểm rồi rollout có quản trị.

### 21.3. Defaulting phụ thuộc thời điểm tạo object

Các giá trị imagePullPolicy mặc định có thể phụ thuộc image reference lúc object được tạo và không tự thay khi reference sửa. Hãy kiểm effective PodSpec thay vì đoán từ tag/digest.

### 21.4. Đúng imageID mới là evidence

Image B có cache hay không không quan trọng bằng việc Pod thật chạy B. Khi PodSpec tham chiếu digest B mà registry không cung cấp đúng architecture hoặc pull credentials hết hạn, Pod có thể Pending/ImagePullBackOff; remediation chưa hoàn tất.

### 21.5. Vì sao rollout restart không phải patch?

`kubectl rollout restart` tạo revision/restart Pods nhưng nếu template vẫn pin digest A thì vẫn chạy A. Nó không sửa CVE, không cập nhật lockfile và không thay bản vá trong registry.

## 22. Canary, rolling update và blue-green

### 22.1. Canary có đo lường

Đưa digest B tới một nhóm nhỏ replicas/traffic, so crash loops, error rate, p95 latency, TLS, dependencies, resource use và security alerts với baseline. Chỉ scale-up khi gates đạt, không đánh đồng canary đã chạy với remediation toàn fleet.

### 22.2. RollingUpdate

Controller cập nhật Pod template dần theo `maxSurge` và `maxUnavailable`. Theo dõi old/new ReplicaSets, desired/ready/available, imageID thực tế và traffic health. Nếu old Pods tiếp tục nhận traffic, exposure chưa hết.

### 22.3. Blue-green

Giữ revision blue và green, chuyển traffic tới green sau khi kiểm. Nếu blue vẫn phục vụ hoặc CronJob khác vẫn dùng digest A, kết luận "toàn hệ thống đã vá" là sai. Cần lưu ý DB schema/contract compatibility và capacity.

### 22.4. Rollback không tự an toàn

Nếu quay về image A chứa CVE vì B làm app crash, phải reopen remediation, ghi security exception và giảm exposure. Chuẩn bị fallback image đã vá và tests từ trước.

### 22.5. Golden signals

Theo dõi latency, traffic, errors, saturation, readiness, restarts, Pod pending, image pull/registry errors và business metrics trong rollout. Định nghĩa pause/rollback criteria trước thời điểm phát hành.
## 23. Thay đổi GitOps/Helm/Kustomize: chống drift trở về image cũ

### 23.1. Source-of-truth quyết định trạng thái lâu dài

Nếu dùng Argo CD, Flux hoặc automation tương tự, sửa live Deployment thủ công bằng `kubectl set image` có thể bị reconcile hoàn nguyên. Để bản vá bền vững, thay immutable digest trong cấu hình được version-control, mở PR, review, merge vào nhánh/environment chính thức rồi kiểm sync state.

### 23.2. Trình tự thực hiện

1. CI tạo digest B đã scan, ký và test.
2. Release PR cập nhật image digest đúng workload/namespace/cluster.
3. Render Helm/Kustomize và tìm **mọi** trường `image:`, kể cả init/sidecar/charts phụ.
4. CI kiểm signature/attestation, policies và sự khớp digest.
5. Merge qua protected approval.
6. GitOps sync, quan sát Deployment/Job/CronJob/StatefulSet theo scope.
7. Verify actual Pods đã nhận B, không còn drift A.
8. Lưu commit SHA, deployment revision, node/Pod runtime evidence.

### 23.3. Các lỗi dễ bỏ sót

Helm values có thể dùng tag ở subchart trong khi chart chính đã chuyển sang digest. Kustomize overlays khác nhau có thể pin A ở prod dù staging đã B. Resource có image trong initContainers hoặc Jobs không tự được đổi khi chỉ sửa container chính.

### 23.4. Rollback qua GitOps

Quay lại commit trước có thể khôi phục CVE. Cần review signed fallback image, business compatibility và risk acceptance; không thực hiện rollback âm thầm rồi đóng ticket.

## 24. Patch từng loại workload: Pod cũ không tự cập nhật

### 24.1. CronJob

Sửa `spec.jobTemplate.spec.template.spec.containers[*].image` (cả initContainers nếu có) cho **Jobs tương lai**. Jobs đã được tạo trước đó không tự đổi template; các Pods đang chạy không biến đổi image.

### 24.2. Job

Nhiều trường Job/Pod template không thể sửa sau khi tạo. Cần kế hoạch complete/recreate/resume có kiểm soát, idempotence và checkpoint. Không xóa một Job xử lý dữ liệu đang chạy chỉ để thử patch.

### 24.3. StatefulSet

Theo updateStrategy, partition và ordered rollout, một số replicas có thể giữ revision A. Kiểm database quorum, PVC topology, migrations, replication và PDB; xác minh từng ordinal.

### 24.4. DaemonSet

System agents có quyền host cao như CNI/CSI/runtime monitoring cần platform owner, canary node và driver compatibility. Không để application deployer tự patch DaemonSets đặc quyền.

### 24.5. Init/sidecar/ephemeral

Main app B không đủ khi sidecar, init container hoặc ephemeral debug image còn A. Inventory toàn bộ image references theo loại container; ephemeral containers không là cơ chế vá ứng dụng.

## 25. Kubernetes image inventory bằng lệnh read-only

> Chỉ dùng `patch-lab` hoặc namespace/cluster đã được phê duyệt. Không đọc Secrets hay chạy lệnh thay đổi.

```bash
kubectl config current-context
kubectl -n patch-lab get deploy,sts,ds,job,cronjob
kubectl -n patch-lab get pods -o wide
kubectl -n patch-lab get pods \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,IMAGES:.spec.containers[*].image
```

### 25.1. Kiểm cả Pod desired và actual

```bash
# Tên Pod là ví dụ, thay bằng Pod lab thực.
kubectl -n patch-lab get pod orders-api-lab-0 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.containers[*].image}{"\n"}{.status.containerStatuses[*].imageID}{"\n"}'
```

Dùng `status.initContainerStatuses` và `status.ephemeralContainerStatuses` khi cần; không giả định mảng cùng thứ tự với `spec.containers`. Định dạng imageID có thể khác giữa CRI/registry, một số trả child manifest digest thay index digest.

### 25.2. Không nhầm tag với artifact

Một `grep orders:fixed` trong PodSpec chỉ thấy desired reference, chưa chứng minh runtime đã nhận digest patched. Ghi Pod UID, Node, container name, spec image, runtime imageID và đối chiếu OCI manifest index/child digest với registry evidence.

### 25.3. Nếu không có quyền đọc

Ghi limitation và xin sanitized Kubernetes inventory từ owner; không dùng quyền `kubectl exec` hay Secret reads chỉ để truy vấn image versions.
## 26. Rollout commands: phân biệt xem và sửa

### 26.1. Read-only observations

```bash
kubectl -n patch-lab rollout status deployment/orders-api \
  --timeout=180s
kubectl -n patch-lab describe deployment orders-api
kubectl -n patch-lab get rs -l app=orders-api
kubectl -n patch-lab get pods -l app=orders-api -o wide
```

`rollout status` kiểm controller, không xác minh CVE/SBOM/imageID của mọi workload. `describe` có thể chứa metadata nội bộ; redaction trước khi chia sẻ.

### 26.2. Ví dụ thay image trong **lab được phép**

```bash
# Chỉ sandbox: digest placeholder phải được thay bằng approved digest thực.
kubectl -n patch-lab set image deployment/orders-api \
  app=registry.example.invalid/orders/api@sha256:<approved-image-digest>

kubectl -n patch-lab rollout status deployment/orders-api \
  --timeout=180s
```

Khi dùng GitOps, ưu tiên commit source-of-truth và sync. Không chạy thay đổi trên production hoặc target workloads chưa được cấp quyền.

### 26.3. Restart không tự tạo bản vá

`kubectl rollout restart` làm Pods khởi chạy lại từ reference đang có; nếu vẫn pin digest A thì A tiếp tục chạy. Không thay source/lockfile/base hoặc registry artifact.

### 26.4. Stop conditions

Tạm dừng rollout khi registry pull errors, signature admission deny, new Pods không Ready, SLO xấu, hoặc pods mang unexpected imageIDs. Không giải quyết bằng cách nới Pod Security/registry privileges tùy tiện.

## 27. Runtime verification: xác nhận image thực đang chạy

| Bằng chứng | Nguồn | Ý nghĩa |
|---|---|---|
| Approved digest/index + child images | CI/registry | Image bytes đã scan, ký, test |
| Desired `spec.template` image | GitOps/Kubernetes controller | Workload dự kiến chạy artifact nào |
| Actual `imageID` + Pod UID + Node | Kubelet/CRI/Kubernetes status | Artifact container thực đang chạy |
| Service SLO và ready replicas | Metrics/health/controllers | Release có phục vụ ổn định không |
| Patch advisory fixed package | SBOM/scanner/vendor | Finding đã khắc phục theo policy hay chưa |

### 27.1. Quy trình 10 bước

1. Ghi approved digest B (index + child platform digests).
2. Inventory workloads có image A và Pod UIDs đang chạy.
3. Xác nhận PodSpec/revision trỏ tới B.
4. Thu `containerStatuses.imageID` và init statuses.
5. Gắn status với **container name**, không dựa thứ tự.
6. Normalize actual digest và map OCI index→child manifest theo node architecture.
7. Kiểm old replicas/Jobs/StatefulSet ordinals/sidecars còn A không.
8. Kiểm Pod Ready, traffic health, SLO và audit release.
9. Ghi ngoại lệ/NOT VERIFIED kèm owner, deadline.
10. Lưu evidence liên kết CI run, Git commit, signer, Pod UID và timestamp.

### 27.2. Trạng thái chưa được đóng ticket

Pod Pending/ImagePullBackOff; staging green nhưng production blue còn phục vụ; prod CronJob template vẫn A; child arm64 chưa vá; rollout rollback về A; scanner report thuộc tag không có digest; app B healthy nhưng sidecar A.

### 27.3. Ưu tiên metadata, không đụng secret

Không cần `kubectl exec` để kiểm binary version nếu đã có SBOM/scan và immutable artifact identity đáng tin. Kiểm từ API/registry để giảm quyền và tránh làm thay đổi state.

## 28. Cold pull, registry và architecture failures

### 28.1. Failure tree

- `ImagePullBackOff`/`ErrImagePull`: registry TLS, DNS, IAM, token, digest hoặc image không tồn tại.
- `no matching manifest`: thiếu platform như arm64.
- Admission deny: signer/provenance/schema không đạt.
- Registry mirror chưa replicate digest; retention cleanup xóa artifact quá sớm.
- Node disk pressure, cold pull quá chậm hoặc image layer quá lớn.
- Init container pull fail chặn main app start.

### 28.2. Bằng chứng

Ghi Node/architecture, image reference, Pod events đã redact, registry audit/access status và release digest. Kiểm cold pull trên staging node mới, không chỉ node có cache từ trước.

### 28.3. Không giảm security để qua lỗi pull

Không đổi sang tag mutable/anonymous registry hoặc tắt signature policy. Sửa đúng CA, IAM scope, registry replication, platform manifest và capacity.

## 29. Rollback và security risk acceptance

| Phương án | Lợi ích | Rủi ro |
|---|---|---|
| Quay lại image A vulnerable | Có thể khôi phục service nhanh | Mở lại CVE và exposure |
| Rollback về image C đã vá | Giữ security và availability | Phải được chuẩn bị sẵn |
| Forward fix B' | Sửa regression mà giữ patch | Cần test nhanh và bảo đảm compatibility |
| Tạm disable exposed feature | Giảm attack surface | Có thể giảm chức năng |
| Blue-green với patched green | Controlled traffic switch | Capacity/schema/consistency concerns |

Trước release, xác định target SLO, database/schema backward compatibility, protected fallback digest, owner phê duyệt. Sau rollback **verify actual imageID** và reopen remediation nếu A vulnerable được phục hồi; exception phải có thời hạn/mitigations.

## 30. Những lý do khiến “đã vá image” vẫn chưa được coi DONE

1. **Sai patch layer:** kernel/CRI/kubelet cần node upgrade, không phải app image rebuild.
2. **Sai package/version:** fixed version không thực nằm trong final artifact.
3. **Chỉ đổi tag:** tag mới trỏ image bytes cũ hoặc Pod chưa recreated.
4. **Build cache:** binary copied từ builder cũ/lockfile không cập nhật.
5. **Sai architecture:** arm64 manifest chưa scan hoặc vẫn vulnerable.
6. **Sai workload scope:** CronJobs, old Jobs, sidecars, StatefulSet partition còn A.
7. **Sai CI evidence:** scan, SBOM, signature không gắn cùng digest được deploy.
8. **Rollout chưa xong:** old replica vẫn phục vụ, new replica Pending.
9. **Registry chưa sẵn:** cold pull fail, mirror lag hoặc image bị xóa.
10. **Rollback an toàn chưa có:** B gây outage, quay về A không được security review.
11. **Exception vô hạn:** VEX/ignore list thiếu justification/expiry.
12. **Chưa quan sát runtime:** chỉ có registry success, không có Pod imageID hay SLO.

Một ticket chỉ có bằng chứng “CI scan PASS” là **BUILD VERIFIED**, không phải **RUNTIME REMEDIATED**.
## 31. Ưu tiên bản vá theo rủi ro và hạn xử lý

### 31.1. Đừng xếp hàng chỉ theo CVSS

Khi cùng lúc có hàng trăm findings, kết hợp severity, mức độ khai thác thực tế, public exposure, privileges, customer data, code reachability, fix availability, system criticality và dependency owner.

| Yếu tố | Ví dụ câu hỏi | Tác động |
|---|---|---|
| Exploitability | Có mã khai thác tin cậy hay exploit path thực không? | Ưu tiên triage và rollout |
| Exposure | Pod có endpoint public hoặc quyền đọc secrets không? | Blast radius |
| Fixed version | Vendor đã phát hành patch cho đúng distro/arch? | Khả thi remediation |
| Workload type | Service 24/7, batch job, privileged agent? | Rollout plan |
| Business impact | App crash khi upgrade gây mất giao dịch? | Canary và fallback |
| Compensating controls | Network/feature isolation có được chứng minh? | Hạn exposure khi chờ patch |

### 31.2. SLA remediation là chính sách tổ chức

Một tổ chức có thể chọn critical internet-facing fix trong 24–72 giờ khi đã có patch, high trong 7–14 ngày, medium theo maintenance window. **Đây chỉ là ví dụ quy trình**, không phải SLA phổ quát. Lập deadline theo context, phê duyệt security owner và lưu evidence ngày phát hiện/patch available/deploy complete.

### 31.3. Theo dõi thời gian phơi bày

`exposure_window` cần gắn với khoảng workload vulnerable thực sự chạy (hoặc reachable) đến khi không còn instance bị ảnh hưởng, không chỉ thời gian từ PR mở đến merge. Rebuild duration và canary time chỉ là các đoạn trong toàn chu trình.

### 31.4. Patch đã có nhưng không triển khai

Nếu image mới nằm trong registry 10 ngày mà CronJob/Deployment production vẫn A, ticket không đạt SLA. Báo cáo theo **runtime coverage** và workload owner, không chỉ CI artifact freshness.

## 32. Khi vendor chưa có bản vá: mitigation và exception có hạn

### 32.1. Các hướng giảm rủi ro

- Giới hạn ingress/egress tới service bị ảnh hưởng.
- Tắt feature hoặc endpoint có vulnerability khi có bằng chứng.
- Chạy non-root, seccomp, drop capabilities, PSS và immutable filesystem.
- Giảm ServiceAccount IAM, Secret mounts và network permissions.
- Cách ly workload vào node/namespace/cluster phù hợp.
- Cấm untrusted input hoặc áp validation ở application layer.
- Theo dõi runtime events và tăng giám sát abuse signals.
- Thay component/provider khi fix không có và business cho phép.

### 32.2. Hồ sơ exception phải cụ thể

```yaml
# MINH HỌA: không phải Kubernetes resource.
exception_id: SEC-EXAMPLE-001
advisory: CVE-20XX-XXXX
affected_image_digest: sha256:<affected-digest>
environment: production
service_owner: orders-platform
security_approver: sec-review
reason: no_vendor_fix_available
temporary_controls:
  - restricted_ingress
  - limited_workload_identity
expiry: "2027-01-31"
reevaluate_on:
  - vendor_fix
  - new_exploit
  - architecture_change
```

Không cho wildcard exception áp mọi image hoặc mọi CVE. Có expiry, owner, evidence, next check và trigger re-evaluation khi advisory mới hoặc exploit active.

### 32.3. Không dùng VEX để thay risk acceptance

VEX là tuyên bố tình trạng ảnh hưởng theo lý do và subject; nếu đang affected nhưng chưa có fix thì phải thể hiện đúng. Không đánh dấu `not_affected` chỉ để vượt scanner gate.

## 33. Bảo vệ bản vá khẩn cấp khỏi supply-chain shortcuts

Một CVE nghiêm trọng tạo áp lực deploy nhanh, đúng lúc attacker có thể lợi dụng runner, dependency mirror hoặc signer.

### 33.1. Quyền tối thiểu kể cả emergency

- Protected branch/workflow, review theo emergency approval.
- Ephemeral builders hoặc runners được cô lập.
- Short-lived registry token, scope push/read tối thiểu.
- Không copy signing key vào builder container.
- Base image digest từ approved registry/vendor.
- Scan + SBOM + signature theo policy; nếu có ngoại lệ phải timebox và audit.
- Không thực thi unsigned shell scripts từ Internet.
- Không gỡ admission chỉ để đẩy hotfix.

### 33.2. “Emergency” không có nghĩa được deploy bằng tag mơ hồ

Nhanh nhưng vẫn có thể dùng immutable digest, provenance, basic functional tests và limited canary. Thiếu điều kiện quan trọng phải được risk owner chấp nhận và follow-up sau emergency.

### 33.3. Phân biệt rollback và key compromise

Nếu signing identity hoặc CI runner bị nghi compromise, rollback image đơn thuần không làm signature cũ đáng tin. Cần invalidate/revoke compromised credentials, review artifacts ký trong khoảng bị ảnh hưởng và khôi phục trusted build pipeline trước release.

## 34. Quản lý bản vá cho image có privileged components

Không phải mọi images trong cluster có cùng khả năng rollout.

### 34.1. Ứng dụng thông thường

RollingUpdate thường đủ nếu stateless, có readiness/replicas và backward compatibility. Vẫn cần kiểm service data/secret permissions và runtime digest.

### 34.2. CNI/CSI/runtime monitoring DaemonSets

Image system component có host mounts, capabilities, privileged hoặc access Kubernetes API rộng. Patch cần platform owner, canary node pool, fallback manifests và đánh giá network/storage/telemetry outages. Không để application team sửa chúng.

### 34.3. Control-plane/managed components

Một số managed Kubernetes components do cloud provider kiểm soát; owner không thể tự rebuild image. Dùng supported upgrade path/vendor SLA, provider advisories, posture inventory và acceptance evidence thay vì fake image patch status.

### 34.4. GPU driver/kernel và device plugins

Rebuild device plugin container có thể vá plugin user-space nhưng không tự vá kernel GPU driver/firmware. Những thay đổi host phải có node lifecycle/maintenance plan và hardware compatibility testing.

### 34.5. Node pool còn image vulnerable sau app patch

Vulnerability nằm trong host OS, runtime hoặc daemon cần inventory riêng. Không đóng platform remediation dựa vào scanner image ứng dụng đã xanh.

## 35. Tác động vận hành: capacity, startup, mạng và dữ liệu

### 35.1. Image lớn dẫn tới rollout chậm

Thay base image có thể làm cache miss ở toàn fleet, kéo nhiều layers lớn từ registry, dùng network egress và disk nhiều. Đo cold pull trên node mới, registry throughput, node disk allocatable và mirror behavior.

### 35.2. RollingUpdate cần headroom

`maxSurge: 1` cần đủ CPU/RAM quota và scheduler capacity cho Pod mới. Nếu node pool đầy, rollout có thể chờ dù CVE cấp bách. Chuẩn bị buffer/autoscaler và đúng trusted node labels/taints, không hạ isolation để chạy nhanh.

### 35.3. Stateful workload có ràng buộc dữ liệu

Database schema migrations hoặc PVC data formats có thể không backward compatible với image A. Xác định cách deploy app và schema tách, checkpoint/backup, quiescing và rollback constraints trước release.

### 35.4. Pre-pull có thể giảm thời gian nhưng không thay verification

Pre-pull approved image theo platform workflow có thể giúp cold-start; nó không tự cập nhật Pods, không thay imageID test, không vượt signature policy và không được biến thành DaemonSet đặc quyền tùy tiện.

### 35.5. So chi phí với downtime/risk

Chi phí rebuild/test/extra replicas có thể nhỏ hơn expected impact của exposure hoặc outage. Đo lead time, rollout error rates, engineering toil, bandwidth và security exception duration để cải tiến pipeline.
## 36. Patch policy as code: những yêu cầu phải được machine-check

Một policy có thể phân biệt **không thể deploy** và **chờ review** thay vì chỉ đặt scanner exit 0/1.

### 36.1. Policy intent minh họa

```yaml
# PSEUDOCODE, không phải cấu hình thực thi của admission engine.
image_remediation_gate:
  require:
    - protected_source_revision
    - approved_base_digest
    - immutable_release_digest
    - sbom_for_output_digest
    - current_vulnerability_scan
    - trusted_signer_and_provenance
    - functional_test_pass
    - no_unreviewed_critical_findings
  platform_support:
    - linux/amd64
    - linux/arm64
  deny:
    - latest_tag_without_digest
    - unsigned_image
    - unapproved_image_registry
    - missing_scanner_inventory
    - wildcard_cve_exception
  exception:
    required_fields: [id, finding, subject_digest, owner, reason, expiry]
  deployment:
    require_actual_runtime_digest_evidence: true
```

Đây là **ý định policy**, không apply trực tiếp vào Kubernetes/Gatekeeper/Kyverno/CEL hoặc CI. Tầng admission kiểm artifact/pod request, còn việc kiểm runtime rollout cần hệ thống kiểm độc lập; không giả định admission có thể chờ toàn bộ Deployment ready và Pods mới chạy.

### 36.2. Test positive/negative

- Approved image B có SBOM/scan/signature và digest → PASS.
- Image unsigned hoặc tag mutable chỉ chứa `latest` → DENY.
- CVE critical không có fix nhưng có exception đã duyệt, chưa hết hạn → HOLD/ALLOW theo policy có audit.
- Scanner output trống do lỗi parser → FAIL, không được tính “0 vulnerabilities”.
- Multi-arch index có child chưa scan → HOLD.
- CI report ký digest B nhưng PodSpec trỏ A → DENY/FAIL.

### 36.3. Exception cần nhỏ hơn release scope

Chỉ áp theo image digest + CVE/Package + environment + expiry. Nếu release mới digest C, exception B không tự lan sang C nếu chưa đánh giá lại. Tránh rule “ignore all CVEs for repository X”.

## 37. Vulnerability intelligence và re-scan sau phát hành

### 37.1. Hai loại thay đổi độc lập

1. **Artifact thay:** base/dependency được cập nhật rồi rebuild, digest mới.
2. **Hiểu biết về artifact thay:** vulnerability DB/advisories xuất hiện thêm, dù image digest không đổi.

Vì thế một image được scan PASS lúc release có thể phát sinh finding mới tuần sau mà không có build nào. Điều này **không có nghĩa image bytes tự đổi**, mà risk intelligence mới cần triage/rebuild khi có fix.

### 37.2. Re-scan immutable digest

Một registry scanner hoặc scheduled pipeline có thể scan lại **đúng digest đang chạy**, map findings về owners/Pod UIDs, so advisory/fixed versions và khởi tạo patch PR. Không cần thay tag để có finding mới.

### 37.3. Vì sao scan image local tag chưa đủ?

Local tag có thể khác registry release digest hoặc build from different platform. Lưu scanner source, digest, architecture, DB timestamp. Không phụ thuộc dashboard cached scan không biết phiên bản.

### 37.4. SBOM matching không thay deployment inventory

Matching SBOM với CVE hữu ích để tìm affected artifacts; cần liên kết registry digest→workload desired→actual runtime Pods để xác định exposure và remediation owner.

## 38. Bằng chứng end-to-end và chain-of-custody

Một reviewer độc lập cần khôi phục được quyết định từ các bản ghi đã lưu, thay vì tin chat hoặc ảnh màn hình rời.

### 38.1. Evidence pack

| Mục | Ví dụ field |
|---|---|
| Finding | Advisory ID, package, fixed version, distro/arch |
| Source patch | PR link, commit SHA, reviewer |
| Build | CI run ID, builder identity, base/lock input digest |
| Artifact | OCI index digest + per-platform child digests |
| Security | SBOM subject, scanner DB timestamp, findings, VEX/exception |
| Integrity | Signature verification, signer/issuer/provenance |
| Tests | Functional, security, multi-arch test IDs |
| Deployment | GitOps commit, rendered manifest, rollout revision |
| Runtime | Pod UID, namespace, container name, node, imageID |
| Health | Readiness, SLO metrics, business KPIs |
| Closure | Scope, exceptions, remaining exposure, security owner signoff |

### 38.2. Ghi thời điểm theo UTC

Build timestamp, scanner DB update, merge, staging rollout, production cutover, Pod termination và ticket closure nên dùng UTC và nguồn đồng hồ tin cậy. Exposure window có thể được tính bằng thời điểm **Pod vulnerable cuối cùng ngừng chạy**, không dùng PR merge time.

### 38.3. Không ghi secret trong evidence

Tránh `kubectl get secrets -o yaml`, raw auth headers, private keys, token trong build logs hoặc environment snapshots. Dùng sanitized audit trails và evidence store có access control, retention và checksum.

### 38.4. Chữ ký không thay tất cả QA

Artifacts signed vẫn có thể chứa regression/CVE nếu signer tin source/builder bị compromise. Cần kiểm signer trust policy, provenance, scanner findings và runtime health trong cùng release evidence.

## 39. Kiểm thử failure injection an toàn

### 39.1. Không dùng exploit thật

Để test patch pipeline, tạo **finding giả** cho `libexample` và versions `2.0.1→2.0.2` trong fixture. Đánh dấu expected fail/pass theo version trong SBOM tổng hợp. Không cần kéo vulnerable malware image hoặc gửi payload khai thác đến service.

### 39.2. Negative release gates

- Chèn fixture scanner result có critical unapproved finding → pipeline HOLD.
- Giả lập signature verifier trả invalid → promotion DENY.
- Dùng digest B cho scan nhưng digest C ở manifest → mismatch FAIL.
- Thiếu arm64 SBOM → platform coverage FAIL.
- Giả lập rollout còn old Pod → runtime verification FAIL.
- Unknown actual imageID → NOT VERIFIED, không tự PASS.
- Rollback về A vulnerable → reopen ticket và security review.

### 39.3. Health failure simulation

Trên staging dùng app fixture trả readiness failure; controller không nên promote rollout chỉ vì build successful. Không cố tình phá production availability hoặc giảm PodDisruptionBudget để thử.

### 39.4. Bằng chứng test

Lưu test ID, action/fixture, expected outcome, observed output, CI policy version, timestamps, artifact digest, reviewer và link tới issue. Không dùng screenshot “green” mà thiếu số liệu và identity.

## 40. Troubleshooting: lỗi do build, scan, registry hay runtime?

| Triệu chứng | Tầng cần kiểm | Hướng xử lý |
|---|---|---|
| Scanner vẫn báo CVE sau rebuild | Fixed version/base/lock | Kiểm final image SBOM và vendor advisory |
| Digest mới nhưng package cũ | Build cache/lockfile | Rebuild stage đúng, kiểm package DB/binary |
| Scanner báo 0 packages | Coverage/tool error | Fail gate, sửa scanner config |
| Chỉ amd64 clean, arm64 vulnerable | Multi-platform | Rebuild child, test per-arch |
| Signature verify fail | Identity/subject/registry copy | Check signer, attestations, artifact subject |
| Registry push thành công, staging pull fail | IAM/TLS/manifest | Check namespace pull identity/CA |
| New Deployment Pod Pending | Capacity/taints/quota | Scheduler events và approved node pool |
| New Pod ImagePullBackOff | Registry/reference | Image digest existence, mirror, token scope |
| New Pod CrashLoopBackOff | Runtime compat | Entrypoint, app logs, libraries, non-root |
| New Pod Running, NotReady | App health/dependency | Probe, service dependencies, configuration |
| Rollout status PASS nhưng scanner still finds | Actual variant/scope | ImageID, SBOM, all containers |
| GitOps reverts patch | Source-of-truth drift | Protected commit and reconciliation |
| CronJob new jobs still vulnerable | Job template not updated | Update CronJob and inspect new Jobs |
| Old StatefulSet ordinal still A | Partition/strategy | Controlled stateful rollout |
| Rollback restores CVE | Release risk | Reopen finding, apply mitigation/forward fix |
| Node kernel CVE unchanged | Wrong patch layer | Platform node OS/kernel rotation |
| App performance degraded | Functional regression | Canary metrics, profile, safe fallback |
| Registry tag looks fixed but digest A | Mutable tag/image policy | Pin and verify digest |
| Missing imageID in Pod status | Container not yet created/CRI gap | Wait/check phase, do not infer PASS |

### 40.1. Chẩn đoán theo thứ tự

1. Finding có patch thật và fixed version của đúng distro không?
2. Source/base/lockfile đã sửa ở đúng build stage chưa?
3. CI build digest nào, multi-arch children nào?
4. SBOM/scan/signature/provenance gắn cùng digest chưa?
5. Registry promotion giữ đúng artifact không?
6. GitOps/rendered manifest có đổi desired image không?
7. Controller đã tạo Pods mới và ready chưa?
8. Actual imageID có thuộc approved image/index/child digest không?
9. CronJobs, StatefulSets, sidecars và other clusters còn A không?
10. SLO/incident/exception đã được xử lý và lưu evidence chưa?

### 40.2. Tránh sửa sai tầng

`ImagePullBackOff` không phải lý do bật privileged. Kernel CVE không vá bằng đổi Docker base. Scanner empty response không phải 0 CVE. Old Pod còn A không chứng minh CI build B lỗi; cần đổi Pod template/rollout đúng.
## 41. Case study 1 — Tag `latest` đã đổi nhưng workload còn lỗ hổng

**Bối cảnh:** Team build image B đã có fixed package rồi push tag `orders-api:latest`. Họ cho rằng tất cả Pods dùng `latest` sẽ nhận bản mới. Hai nodes vẫn chạy image A; không có rollout.

### 41.1. Vì sao?

Image tag là tham chiếu mutable trong registry, không là lệnh cập nhật container đang chạy. Deployment template không đổi nên không tạo ReplicaSet mới. Các Pods hiện hữu tiếp tục dùng bytes đã khởi chạy; một số Pod mới có thể dùng cache/tag resolution khác tùy pull policy.

### 41.2. Hậu quả

- Cùng một Deployment có thể chứa nhiều runtime digests ở các thời điểm.
- Scanner registry tag báo B sạch nhưng một Pod còn A.
- Investigation khó tìm exact image đã chạy nếu tag bị ghi đè.
- Rollback bằng tag khó tái hiện và có thể không bảo toàn evidence.

### 41.3. Khắc phục

1. Resolve, scan, ký và pin immutable digest B.
2. Tạo change trong source-of-truth Deployment Pod template.
3. Rollout có canary/health gates; không chỉ push tag.
4. Kiểm actual imageID của tất cả Pods, link về OCI index/child.
5. Xem thêm Job/CronJob/sidecar images.
6. Ghi old A retirement time và lưu immutable evidence.

**Bài học:** Thay tag trong registry không chứng minh patch đã vào runtime.

## 42. Case study 2 — Base đã mới nhưng binary Go vẫn vulnerable

**Bối cảnh:** App Go build thành binary tĩnh từ module `example.org/libfoo` phiên bản cũ. Team thay runtime base digest, scan OS packages không có findings, nhưng SBOM application vẫn liệt kê vulnerable module.

### 42.1. Nguyên nhân

Module chứa code đã liên kết vào binary ở **builder stage**. Thay final base không biên dịch lại với fixed module. Build cache cũng có thể phục hồi artifact từ stage không có input change.

### 42.2. Điều tra

- Xác định package đến từ Go module, OS package hay embedded source.
- So `go.mod/go.sum`, source revision và binary artifact hash.
- Kiểm builder stage/toolchain/CGO/static/dynamic link mode.
- Dùng scanner/SBOM có hỗ trợ application dependency inventory.
- Xác định runtime digest và platform variant thực tế.
- Kiểm scanner DB/advisory và false positive/backport nếu có.

### 42.3. Remediation

Nâng module sang fixed version, chạy unit/integration tests, rebuild binary và final image, generate SBOM, scan output, ký/promote digest rồi deploy, verify all Pod imageIDs. Không lấy việc base mới là bằng chứng Go module đã vá.

**Bài học:** Bản vá phải đi vào bytes của thành phần gây vulnerability.

## 43. Case study 3 — AMD64 đã vá, arm64 vẫn giữ CVE

**Bối cảnh:** CI cross-build một OCI index đa kiến trúc. Child linux/amd64 dùng base digest mới, nhưng job arm64 không được rerun nên còn dependency cũ. Scanner chỉ xem một platform và báo PASS.

### 43.1. Điểm sai

OCI index có thể chứa nhiều child manifests. Index mang một digest nhưng mức patch thực tế phải xác nhận **từng child platform**. ARM nodes chọn child còn vulnerable khi khởi tạo Pod.

### 43.2. Khắc phục

1. Inventory architectures của Nodes và target workloads.
2. Resolve index→child manifest digests.
3. Rebuild/test/scan/SBOM trên từng supported platform.
4. Kiểm signer/provenance của artifact index và children theo policy.
5. Canary trên arm64 node thật hoặc staging tương đương.
6. Kiểm runtime imageID/Node architecture để đối chiếu.
7. Hold release nếu platform critical chưa được xác minh.

**Bài học:** Multi-arch patch completeness không thể suy ra từ một scan amd64.

## 44. Case study 4 — Security hotfix bị rollback về CVE cũ

**Bối cảnh:** Image B khắc phục CVE TLS nhưng làm hỏng kết nối DB do dependency compatibility. Rollout xuất hiện nhiều 5xx và bị `rollout undo` về image A. Ticket vẫn được hệ thống đóng theo CI report.

### 44.1. Xung đột

Rollback chức năng có thể cần để bảo vệ availability, nhưng nếu quay lại digest A đang vulnerable thì **security exposure quay lại**. Ticket đóng là sai nếu không có risk acceptance và compensating controls.

### 44.2. Phương án

- Chuẩn bị safe fallback C đã vá và đã được test.
- Nếu không có C, áp risk mitigation tạm (feature/ingress restrictions) với owner/expiry.
- Forward fix B' để khôi phục app compatibility.
- Phân tích root cause tests thiếu, ví dụ TLS handshake, CA bundle, DB driver.
- Kiểm actual Pod imageID sau rollback, không chỉ controller revision.
- Reopen remediation ticket và báo exposure window mới.
- Kiểm database migration có backward compatibility hay không.

**Bài học:** Rollback phải được đánh giá cả SLO lẫn security state.

## 45. Case study 5 — Image scanner báo sạch nhưng kernel node vẫn có lỗ hổng

**Bối cảnh:** Platform có CVE liên quan container runtime/kernel. Đội ứng dụng cập nhật Debian base, build image mới và kết luận service đã vá. Node OS, kubelet/containerd và kernel vẫn giữ phiên bản bị ảnh hưởng.

### 45.1. Nhầm lẫn lớp

Application container image chứa user-space packages và binary của app; Linux kernel và container runtime chủ yếu nằm ở **host/node**. Đổi Docker base không tự patch kernel/CRI.

### 45.2. Hành động đúng

1. Xác định advisory affected components và preconditions.
2. Inventory Node OS/kernel/containerd/kubelet/architecture.
3. Giao platform owner triển khai approved node OS/CRI patch/upgrade.
4. Cordon/drain/rotate nodes theo availability và PDB runbook.
5. Kiểm kernel/container runtime version sau boot/rotation.
6. Kiểm network/storage agents, eBPF/PodSecurity và workload readiness.
7. Đối chiếu node patch evidence với app image patch evidence.
8. Không đóng ticket node-level dựa trên image scanner.

**Bài học:** Sửa đúng tầng; image rebuild là cần thiết cho image vulnerabilities nhưng không thay node hardening.
## 46. Lab A — Map CVE giả lập tới image và runtime workloads

> **Loại:** offline inventory; không truy cập registry production, không tải image vulnerable hay chạy exploit.

### 46.1. Dữ liệu giả lập

Một advisory `CVE-20XX-XXXX` nêu package `libexample` phiên bản `2.0.1` bị ảnh hưởng, `2.0.2` được vá trong distro `distro-x`. Inventory:

| Artifact | Image digest | Package | Nơi dùng |
|---|---|---|---|
| orders-api | A1 | 2.0.1 | Deployment/orders-api (3 Pods) |
| orders-worker | A2 | 2.0.1 | CronJob/orders-cleanup |
| event-proxy | A3 | 2.0.2 | Sidecar Deployment/events |
| orders-api-arm64 | A4 | 2.0.1 | Deployment/orders-api (arm64 pool) |
| kubelet node | Node binary | n/a | Platform component |

### 46.2. Bài tập

1. Xác định các artifacts cần rebuild.
2. Tách image package vulnerability khỏi node-level patch.
3. Chọn owner cho Deployment và CronJob.
4. Đặt expected fixed version theo **đúng distro**.
5. Nêu vì sao một scan của image A1 không đại diện A4.
6. Thiết kế trường evidence để biết last affected Pod đã rời runtime.
7. Phân biệt phần không thể khẳng định nếu chỉ có registry inventory.

### 46.3. Đáp án

A1, A2 và A4 cần patch theo finding; A3 không bị ảnh hưởng bởi phiên bản giả định. Node kubelet không phải package trong image theo giả định này; kiểm riêng nếu có advisory. Cần source change, CI rebuilt digests B1/B2/B4, SBOM/scan và actual Pod/template mapping. Không kết luận A2 đã sạch nếu CronJob template chưa được đổi.

### 46.4. Điều kiện PASS

Bảng có artifact digest, architecture, package identity, workload/Pod owner, patch plan và trạng thái VERIFIED/NOT VERIFIED; không ghi một tag là toàn bộ scope.

## 47. Lab B — Dockerfile patch review và chống giả định cache

> **Loại:** static review; không bắt buộc truy cập Docker daemon.

### 47.1. Dockerfile lỗi

```dockerfile
# CÁC DIGEST LÀ PLACEHOLDER, KHÔNG DÙNG ĐỂ BUILD THẬT.
FROM registry.example.invalid/build/go@sha256:<old-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/orders-api ./cmd/server

FROM registry.example.invalid/runtime/base@sha256:<old-runtime-digest>
COPY --from=build /out/orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

Một CVE có trong Go module được liên kết vào binary; app còn dùng runtime base với một OS package vulnerable khác.

### 47.2. Nhiệm vụ

- Chỉ ra hai patch locations độc lập.
- Chọn updated Go module version/lockfile và approved runtime base digest.
- Giải thích vì sao chỉ thay `FROM` thứ hai không đủ.
- Đề xuất CI checks để chắc build stage không copy artifact lỗi thời.
- Thêm numeric non-root user, base image approval và provenance.
- Chỉ định input hashes/versions cần ghi trong build record.
- Nếu binary cần dynamic libc, test gì trên runtime base mới?

### 47.3. Đáp án

Nâng dependency trong `go.mod/go.sum`, rebuild binary với builder đáng tin; thay final base digest có fixed package; scan cả final image và app components. Kiểm compile/link mode, CA certificates, UID/permissions, startup và integration. Build cache chỉ dùng nếu key bao phủ tất cả inputs; khi nghi sai, controlled clean rebuild và kiểm binary hash.

### 47.4. Tiêu chí PASS

Reviewer có thể chỉ ra đúng byte source của từng vulnerability, chứng minh version fixed trong final artifact và liên kết output digest với CI/provenance. Không dùng “digest mới” làm chứng cứ duy nhất.

## 48. Lab C — Negative scanner gate và exception đã duyệt

> **Loại:** xử lý fixture JSON/YAML offline; không cần scanner có internet hay kéo image CVE thật.

### 48.1. Fixture

```yaml
# Kết quả scan mô phỏng — không phải schema Trivy/Grype.
artifact: sha256:<candidate-digest>
scanner:
  name: synthetic-scanner
  db_timestamp: "2026-12-14T00:00:00Z"
findings:
  - id: CVE-20XX-XXXX
    package: libexample
    installed_version: "2.0.1"
    fixed_version: "2.0.2"
    severity: CRITICAL
    exception_id: null
policy:
  block_unreviewed_critical: true
```

### 48.2. Nhiệm vụ

1. Dự đoán promote gate cho artifact này.
2. Thử thay installed_version thành 2.0.2 và xác minh policy mới PASS *nếu* scanner phát hiện fix đúng distro.
3. Thử tình huống scanner trả file trống/error: PASS hay FAIL?
4. Thử exception không có expiry/owner.
5. Thử exception chỉ áp digest khác.
6. Kiểm scanner DB timestamp và source advisory.
7. Giải thích vì sao một CVE có `FixedVersion` trống vẫn cần triage.

### 48.3. Đáp án

Finding critical không có exception → HOLD/DENY. Installed version fixed được xác minh thực → finding có thể biến mất trong scope. Scanner error/empty inventory → FAIL hoặc UNKNOWN, không PASS. Exception thiếu owner/expiry/subject scope → DENY. Không có fixed version → mitigation/risk decision có hạn, không giả định rebuild đã khắc phục.

### 48.4. Bằng chứng

Lưu policy version, input fixture hash, expected vs observed status, exact digest, reviewer và lý do từ chối. Test này là **policy validation**, không phải chứng minh scanner thực đã quét image.
## 49. Lab D — So sánh SBOM trước và sau rebuild

> **Loại:** phân tích dữ liệu tổng hợp. Không tải malware hoặc package vulnerable thật.

### 49.1. SBOM giả lập

```json
{
  "old": {
    "image": "sha256:old-example",
    "platform": "linux/amd64",
    "components": [
      {"name": "libexample", "version": "2.0.1", "type": "os-package"},
      {"name": "crypto-helper", "version": "1.3.0", "type": "app-dependency"}
    ]
  },
  "new": {
    "image": "sha256:new-example",
    "platform": "linux/amd64",
    "components": [
      {"name": "libexample", "version": "2.0.2", "type": "os-package"},
      {"name": "crypto-helper", "version": "1.3.1", "type": "app-dependency"}
    ]
  }
}
```

Đây là cấu trúc dữ liệu dạy học, không phải chuẩn SPDX hay CycloneDX. Chuỗi digests `sha256:old-example` không hợp lệ làm image references thật.

### 49.2. Nhiệm vụ

- So version delta và kiểm fixed version theo advisory phù hợp.
- Ghi SBOM subject digest cho đúng platform.
- Kiểm total component count và unexpected packages.
- Chỉ ra việc mất component khỏi SBOM do scanner/parser lỗi có thể gây false clean.
- Nếu app có binary statically linked nhưng SBOM chỉ liệt kê OS packages, cần kiểm gì?
- Nếu scanner DB cập nhật sau rebuild, so findings thế nào cho công bằng?

### 49.3. Đáp án

Patch candidate có phiên bản OS và app library mới trong fixture; đây chỉ là **evidence về inventory**, chưa chứng minh bytes thực, tests hay Pod runtime. Đòi signed SBOM/output digest, source advisory, scanner run trên final artifact, multi-arch và runtime verification.

## 50. Lab E — Tìm đường deploy bị bỏ sót trong manifest review

> **Loại:** manifest inspection offline hoặc Helm/Kustomize render trên repo bài lab được cấp quyền. Không sửa production.

### 50.1. Fixture

```yaml
# Manifest snippets minh họa.
deployment:
  name: orders-api
  container_image: registry.example.invalid/orders/api@sha256:<patched-B>
  init_image: registry.example.invalid/util/init@sha256:<old-A>
cronjob:
  name: orders-cleanup
  image: registry.example.invalid/orders/cleanup@sha256:<old-A>
statefulset:
  name: orders-db-proxy
  container_image: registry.example.invalid/db/proxy@sha256:<patched-B>
  sidecar_image: registry.example.invalid/util/agent@sha256:<old-A>
```

### 50.2. Nhiệm vụ

1. Liệt kê tất cả containers còn A.
2. Xác định controller templates cần PR riêng.
3. Chỉ ra tại sao push B hoặc rollout Deployment không thay CronJob Jobs đã tạo.
4. Ghi loại nào phải test như init/sidecar resource với security owner khác.
5. Thiết kế rule tìm images không pin digest trong rendered output.
6. Kiểm overlays staging/prod và secondary clusters.
7. Nếu old A là một image khác không chứa CVE, phải xác định affected component trước khi ép upgrade.

### 50.3. Đáp án

Init image, CronJob image và sidecar image còn A theo fixture; phải kiểm từng artifact có affected finding hay không, rồi patch đúng source/template. **Không giả định mọi image có tên old đều cùng CVE.** Source-of-truth và runtime workload mapping là bằng chứng riêng.

## 51. Lab F — Kubernetes API dry-run để kiểm Pod template an toàn

> **Môi trường:** namespace `patch-lab` do platform cấp phép; chỉ chạy server-side dry-run hoặc offline schema/policy validation. Không tạo Pod thật trong lab này.

### 51.1. Chuẩn bị

Từ mục 20, lưu manifest Deployment vào `orders-patch-lab.yaml`, thay placeholder image digest bằng approved test image thật nếu admission yêu cầu. Đảm bảo namespace, ServiceAccount, labels và resources theo môi trường.

### 51.2. Lệnh

```bash
kubectl config current-context
kubectl auth can-i create deployments -n patch-lab
kubectl apply --dry-run=server -f orders-patch-lab.yaml
```

### 51.3. Nhiệm vụ

- Kiểm schema/Pod Security/registry admission cho manifest được gửi.
- Đọc `spec.template`: image digest, serviceAccount, securityContext, probes, resources.
- Xác định đã có digest cho init/sidecar chưa.
- Giải thích vì sao dry-run không tạo ReplicaSet, không pull image và không sửa Pods.
- Nếu admission deny image unsigned, chọn cách sửa đúng trust source.
- Đặt expected result và lưu output sanitized cho review.

### 51.4. Đáp án

Server-side dry-run chỉ chứng minh API request/validation và những admission checks áp dụng cho dry-run. Không chứng minh runtime digest, rollout health hoặc package fix. Để nghiệm thu phải tạo deployment **trong lab được cấp phép** và theo dõi actual Pod status cùng scanner evidence.

### 51.5. Điều kiện PASS

Manifest hợp lệ đúng namespace và policy, image pinned digest, không có field privileged/hostPath trái quy định, được kiểm bởi server-side dry-run. Không suy từ PASS rằng production remediation đã DONE.
## 52. Lab G — Đối chiếu desired image và runtime imageID

> **Loại:** read-only trên sandbox hoặc dùng JSON fixture. Không cần `kubectl exec` hay quyền đọc Secrets.

### 52.1. Dữ liệu giả lập

```json
{
  "approved_image": "registry.example.invalid/orders/api@sha256:B-index",
  "platforms": {
    "linux/amd64": "sha256:B-amd64",
    "linux/arm64": "sha256:B-arm64"
  },
  "pods": [
    {"uid":"pod-001","node_arch":"amd64","spec_image":"sha256:B-index","actual_imageID":"sha256:B-amd64","ready":true},
    {"uid":"pod-002","node_arch":"arm64","spec_image":"sha256:B-index","actual_imageID":"sha256:B-arm64","ready":true},
    {"uid":"pod-003","node_arch":"amd64","spec_image":"sha256:A-old","actual_imageID":"sha256:A-old","ready":true}
  ]
}
```

Giá trị digest là **token dạy học**, không phải digest OCI hợp lệ. Cần dùng actual registry manifest mapping trong hệ thống thực.

### 52.2. Nhiệm vụ

1. Đếm số Pods đang dùng image A và B.
2. Phân biệt index B với child digests B-amd64/B-arm64.
3. Tại sao Pod 001/002 có actual imageID khác literal spec_image nhưng có thể hợp lệ?
4. Có thể đóng remediation khi Pod 003 còn chạy và phục vụ traffic không?
5. Cần dữ liệu gì về Service endpoints, Pod owner và rollout để biết exposure?
6. Nếu `imageID` rỗng do container chưa start, trạng thái là gì?

### 52.3. Đáp án

Hai Pod phù hợp approved index B theo platform child mapping; Pod 003 còn A. Không đóng ticket nếu Pod 003 thuộc scope affected/đang active. Missing imageID là NOT VERIFIED; kiểm phase, pull errors và controller rollout. Chỉ so literal strings có thể false fail cho Pod 001/002.

### 52.4. Lệnh read-only nếu có Pod sandbox

```bash
kubectl -n patch-lab get pods -l app=orders-api -o wide
kubectl -n patch-lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Đây là dữ liệu compact, cần enriched join theo container name và node architecture khi kiểm release thực; không coi output nhiều imageIDs là cùng container chính.

## 53. Lab H — Kiểm đủ bản vá multi-arch

> **Loại:** phân tích OCI index fixture; không xây image thật nếu chưa có lab build được cấp phép.

### 53.1. Bảng chứng cứ

| Platform | Builder result | Fixed libexample | Scan | Functional smoke |
|---|---|---|---|---|
| linux/amd64 | digest B1 | 2.0.2 | PASS | PASS |
| linux/arm64 | digest B2 | 2.0.1 | FAIL | NOT RUN |
| linux/s390x (không deploy) | Không có | N/A | N/A | N/A |

### 53.2. Nhiệm vụ

- Quyết định index B đã đủ điều kiện promote cho clusters có amd64 và arm64 chưa.
- Chỉ ra vì sao status linux/s390x là N/A nếu không phục vụ platform đó.
- Nêu sự khác biệt giữa index digest và platform manifest digests.
- Thiết kế plan sửa arm64: approved base, build, scan, tests và production arm64 node canary.
- Đặt admission/release gate cho thiếu platform evidence.
- Nếu chỉ có arm64 node sensitive và không có patched image, nên làm gì?

### 53.3. Đáp án

**HOLD.** Arm64 vẫn vulnerable và chưa test. Cần build/release đúng child và evidence trên hardware/architecture tương ứng, sau đó kiểm B index mới và Pods. Nếu chưa sửa được, áp mitigation/exception có hạn hoặc dừng workload theo risk review, không để scheduler chuyển sang untrusted pool để “chạy tạm”.

### 53.4. PASS

Toàn bộ **supported/in-scope platforms** có fixed version và được scan, ký, test; actual Pods ánh xạ sang child manifests đã verified. Không đòi giả lập platform không được triển khai.

## 54. Lab I — Diễn tập rollout fail và rollback về image vulnerable

> **Loại:** tabletop; không gọi `rollout undo` vào workload thật.

### 54.1. Tình huống

Release A có CVE ảnh hưởng TLS parser. Release B đã vá nhưng gây lỗi 5xx 12% trong canary. Release C là bản vá cũ hơn đã được kiểm security và từng đạt functional tests nhưng cần kiểm database compatibility. Team có 15 phút quyết định.

### 54.2. Nhiệm vụ

1. Xác định nên pause rollout ngay hay không.
2. Kiểm source của 5xx và khả năng rollback chức năng.
3. So bảo mật của A, B, C; không tự tin C đã an toàn nếu scan evidence quá cũ.
4. Đánh giá DB/schema migration có rollback được.
5. Đặt compensating controls nếu bắt buộc về A.
6. Xác định ai có quyền emergency risk acceptance.
7. Ghi ticket/expiry và lịch forward-fix B'.
8. Kiểm actual Pod imageID sau traffic switch.
9. Mở lại finding nếu C hay A vẫn vulnerable.
10. Đưa ra GO/HOLD/ROLLBACK và bằng chứng.

### 54.3. Gợi ý đáp án

**Pause** canary, điều tra 5xx. Chỉ chọn C nếu đã được verify theo current threat và DB compatibility; nếu không, giải quyết B bằng forward fix/mitigation, với quyết định business continuity và security owner. Không rollback A một cách âm thầm. Lưu SLO/traffic/pod digest timeline.

### 54.4. Bài học

Một kế hoạch vá an toàn phải chuẩn bị release fallback được kiểm bảo mật, không chỉ lưu bản A cũ trong history.

## 55. Lab J — Tabletop end-to-end: từ advisory tới đóng ticket

> **Loại:** diễn tập quy trình, không tải exploit/đụng registry production.

### 55.1. Kịch bản

Một advisory xác nhận libexample fixed version 2.0.2. Ba production services dùng image A; các workloads gồm Deployment, CronJob và StatefulSet sidecar; có amd64/arm64 nodes. Scanner báo 7 affected digests. Một Pod cũ vẫn phục vụ traffic sau deploy.

### 55.2. Yêu cầu nhóm

1. Phân loại advisory, affected ranges và patch owner.
2. Map scanner findings và SBOM thành image digests/platforms.
3. Inventory Pod/Job/controller scope và data sensitivity.
4. Đặt deadline theo risk và fixed version availability.
5. Tạo PR nâng base/lockfile phù hợp.
6. Thiết kế protected CI với source commit, builder identity.
7. Build/scan/SBOM/attest/sign per-platform digests.
8. Test functional, security, non-root và rollout readiness.
9. Promote exact signed artifact tới target registry.
10. Sửa GitOps/Helm/Kustomize source ở tất cả workload templates.
11. Stage rollout/canary, theo dõi old/new Pods, metrics và image pull.
12. Khắc phục Pod cũ còn phục vụ traffic theo owner/rollout plan.
13. Kiểm Pod UID→Node→imageID/index/child digest của mọi target.
14. Xác nhận CronJob future jobs, stateful partition và sidecars.
15. Ghi residual risks/exceptions nếu chưa sửa hết.
16. Đóng ticket chỉ khi runtime evidence và business/security signoff đầy đủ.

### 55.3. Expected evidence pack

```text
CVE + vendor advisory + fixed version
Affected package/ecosystem/architecture matrix
Old digests A1..A7 and impacted runtime workloads
Source PR/commit, new base/lockfile, builder identity
New OCI index and per-platform child digests
SBOM/scan/signature/provenance for exact artifacts
Test logs and positive/negative policy gate results
GitOps revision + Kubernetes rollout status
Pod UID/Node/container imageID inventory
Last vulnerable active Pod termination timestamp
SLO/health confirmation and residual exception status
Ticket reviewer/approver/closure time
```

### 55.4. Đánh giá PASS/HOLD

- **PASS:** 7/7 affected digests đã được xử lý theo scope, không còn active vulnerable Pods, all platform artifacts verified, SLO đạt, exceptions duyệt phù hợp.
- **HOLD:** còn active Pod A, chưa scan arm64, CronJob template A, signature mismatch hoặc scanner bị lỗi.
- **BLOCK:** phát hiện unauthorized registry mutation, CI signer compromise hoặc runtime identity không thể xác minh; điều tra incident.

### 55.5. Thông điệp thực hành

Kết quả quan trọng không phải “đã chạy 16 bước” mà là mỗi bước có test/evidence để người khác tái lập, và không bỏ sót ranh giới source→artifact→runtime.
## 56. Runbook vận hành: patch image từ đầu tới cuối

### 56.1. Vai trò và thời điểm

| Giai đoạn | Responsible owner | Quyết định |
|---|---|---|
| Advisory triage | Security + service owner | Affected? severity, scope, deadline |
| Base/dependency change | Application + platform engineer | Fixed version/approved source |
| CI rebuild/scan | Build platform + security controls | Artifact có đủ evidence? |
| Release approval | Service owner + security/SRE | Risk/availability GO/HOLD |
| Staging test | QA/platform/SRE | API, database, TLS, non-root, performance |
| Production rollout | SRE/authorized GitOps | Canary, capacity, SLO and stop conditions |
| Runtime verification | Platform + security automation | All affected Pods now patched? |
| Closure | Security owner + service owner | Evidence, residual risk, date |

### 56.2. Lịch patch khẩn cấp minh họa

1. T0: Security nhận advisory và xác định affected/fixed versions.
2. T1: Inventory old image digests, architectures, workload/Pod owners.
3. T2: Protected PR nâng base/lockfile, reviewers sign off.
4. T3: CI tạo image index/child digests, SBOM/scan/signature/provenance.
5. T4: Staging functional/security tests, smoke trên platform đại diện.
6. T5: Release approval, rollout canary theo SLO/error budget.
7. T6: Promote full rollout, theo dõi traffic/health và old Pods.
8. T7: Runtime verification mọi target workload/architecture/sidecar.
9. T8: Xử lý exceptions hoặc báo HOLD nếu còn CVE exposed.
10. T9: Đóng ticket bằng evidence pack và ghi lessons learned.

Các mốc chỉ là thứ tự, không phải cam kết thời gian cố định. Security patch cấp bách có thể đi quy trình emergency nhưng không bỏ identity/provenance/rollback requirements đã chọn.

### 56.3. Stop conditions

- Scanner error hoặc report không gắn digest.
- Chưa có fixed package nhưng pipeline báo patch xong.
- Missing SBOM/signature/approved signer.
- Một architecture/node pool chưa có artifact tương thích.
- Prod Pod imageID không thuộc approved release.
- Unexpected privileged Pod/hostPath/security policy changes.
- Canary SLO xấu, DB schema không compatible, Pod chưa ready.
- GitOps drift hoặc registry digest bị xóa.
- Rollback restore active CVE mà chưa risk review.

### 56.4. Không “vá nóng” ở runtime theo lối thủ công

Không cho operator vào Pod làm `apt upgrade` rồi kết luận đã vá. Không tắt PSA/admission, cấp cluster-admin cho deployer hay mount node runtime socket chỉ để đưa patch vào. Mọi thay đổi phải được triển khai bằng source-controlled image/Pod templates.

## 57. Những ngộ nhận khi rebuild image để vá CVE

| Ngộ nhận | Điều cần kiểm thực |
|---|---|
| “Push tag mới là Pod tự cập nhật.” | Pod đang chạy giữ image đã khởi tạo; cần rollout |
| “Đặt imagePullPolicy Always thì mọi container tự refresh.” | Nó áp lúc container start/pull resolution, không thay process đang chạy |
| “Nếu tag mới có chữ fixed, chắc bản vá đã vào.” | Cần fixed package evidence và immutable digest |
| “Rebuild hôm nay sẽ tự vá mọi dependency.” | Pinned base/lockfile có thể vẫn cũ |
| “Đổi base là vá được binary tĩnh.” | Binary cần rebuild với linked dependency đã sửa |
| “apt-get update nghĩa là đã upgrade packages.” | Chỉ refresh package index; fixed package phải thật sự được cài |
| “Image digest đổi là CVE đã hết.” | Metadata thay cũng đổi digest; kiểm SBOM/package version |
| “Scanner 0 CVE luôn tốt.” | Parser/DB/inventory lỗi có thể tạo false clean |
| “Scanner DB mới không quan trọng.” | Findings phụ thuộc knowledge/advisories tại thời điểm scan |
| “CVE không có fixed version nên cứ rebuild.” | Rebuild nguyên trạng không tạo bản vá |
| “VEX là danh sách bỏ qua CVE tùy ý.” | Cần issuer, reason, subject, evidence, review |
| “Signature chứng minh app không vulnerable.” | Chữ ký là integrity/identity, không là vulnerability test |
| “Có SBOM là đã hết supply-chain risk.” | SBOM có giới hạn coverage/không tự kiểm reachability |
| “Scan image tag và deploy cùng tag là đủ.” | Tag có thể đổi giữa check và use |
| “Scan amd64 tức arm64 cũng đã vá.” | Mỗi child manifest có deps riêng, phải verify |
| “Đã đổi Deployment thì CronJob, StatefulSet tự đổi.” | Các controllers/templates riêng |
| “Pod chính mới, init/sidecar cũ không ảnh hưởng.” | Mỗi container có image và CVEs riêng |
| “Rollout status PASS chứng minh không còn CVE.” | Cần actual imageID và all workloads |
| “ImageID phải đúng bằng index digest literal.” | CRI có thể trả platform child digest/format khác |
| “Pod Ready chắc scanner đã verify artifact đó.” | Readiness không kiểm vulnerability/signature mặc định |
| “GitOps merge nghĩa live cluster đã deploy.” | Sync/health/reconciliation và Pod runtime phải kiểm |
| “Rollback không liên quan bảo mật.” | Có thể khôi phục image vulnerable |
| “Node kernel CVE vá bằng base image mới.” | Cần host OS/kernel upgrade/rotation |
| “Vulnerability chỉ thuộc ứng dụng nên patch system DaemonSet tùy ý.” | System components cần platform ownership và canary |
| “Nếu staging xanh thì production mọi platform sẽ xanh.” | Production khác arch/traffic/secret/backend |
| “Image bị xóa khỏi registry thì mọi Pod dừng dùng nó.” | Existing processes có thể còn chạy bytes cũ |
| “Container runtime cache nên xóa sạch để vá.” | Đổi digest/rollout có kiểm; không tự xóa layers của Pod đang chạy |
| “Cứ dùng latest sẽ luôn được fix mới.” | Mất reproducibility và kiểm soát version |
| “Bỏ admission cho emergency patch là bình thường.” | Tăng supply-chain risk; exception phải hạn scope/time |
| “Ticket có CI green là remediation complete.” | Chỉ complete khi runtime/coverage/evidence đạt |

### 57.1. Ba câu hỏi chốt

**Đã sửa cái gì?** Fixed version/package/binary nào và theo advisory nào?  
**Đã phát hành artifact nào?** Exact approved digest/index/child, scan/sign/provenance nào?  
**Đã chạy ở đâu?** Pod UID/Node/imageID nào, còn old digest hoặc workload ngoài scope nào?

Nếu thiếu một câu trả lời, trạng thái nên là `HOLD` hoặc `NOT VERIFIED`, không phải `DONE`.
## 58. Checklist từ phát hiện CVE đến xác minh image runtime

### Threat model và inventory

- [ ] Advisory/source CVE được xác minh theo đúng package/ecosystem/distro.
- [ ] Severity, exploitability, exposure, business criticality được triage.
- [ ] Affected image repository, exact digest và platform architecture có inventory.
- [ ] Liên kết image digest tới Deployments, StatefulSets, CronJobs, Jobs, DaemonSets.
- [ ] Liệt kê initContainers, sidecars, ephemeral/system containers trong scope.
- [ ] Có inventory Pod UID → Node → actual imageID.
- [ ] Phân biệt CVE ở image user-space, binary tĩnh và node kernel/CRI.
- [ ] Owner/deadline/SLA hoặc exception đã được security chấp thuận.
- [ ] Không có platform/architecture unsupported bị âm thầm tính PASS.

### Source, dependency và base image

- [ ] Có fixed version thật và source advisory phù hợp.
- [ ] Dockerfile base image nâng tới **approved immutable digest**.
- [ ] Dependency manifest/lockfile cập nhật ở đúng stage.
- [ ] Binary statically linked/vendored dependency được rebuild nếu cần.
- [ ] Multi-stage build kiểm cả builder-input và runtime-final dependencies.
- [ ] Không cài packages bằng lệnh startup trong container đang chạy.
- [ ] Build không dùng untrusted URL/script hoặc registry source chưa duyệt.
- [ ] Package repository/mirror và lockfile/hash được ghi lại.
- [ ] Có tests cho CA/TLS, libc, non-root, filesystem và database compatibility.
- [ ] Cache build được quản lý, không che stale binary hoặc dependencies.

### Pipeline và artifact supply-chain

- [ ] Patch PR có review, protected commit và CI identity đã xác thực.
- [ ] Builder runner được cô lập, secrets/registry credentials ít quyền.
- [ ] CI log/image layers không chứa token/private key/secret.
- [ ] Có image digest/index và child manifests theo platform.
- [ ] Final output images có SBOM gắn đúng subject digest.
- [ ] Scan final artifact với scanner version và DB timestamp.
- [ ] Kiểm scanner inventory coverage, không coi scan rỗng là 0 CVE.
- [ ] Findings mới/còn lại được triage, exceptions có scope và expiry.
- [ ] Signature/provenance được verify theo approved trust root.
- [ ] Scanner/SBOM/signature/tests đều thuộc **cùng output digest**.
- [ ] Registry promotion không rebuild khác artifact đã duyệt.
- [ ] Image retention/mirror/registry pull scope đáp ứng cold pull và fallback.

### Manifest và Kubernetes rollout

- [ ] GitOps/Helm/Kustomize source-of-truth đã cập nhật digest.
- [ ] Render đúng environment/overlay và scan mọi `image:` references.
- [ ] Admission/PSS/RBAC/SA không bị nới quyền khi patch.
- [ ] Canary theo service SLO/readiness/startup/liveness hoạt động.
- [ ] RollingUpdate có CPU/memory quota/headroom đủ.
- [ ] Không còn old ReplicaSet phục vụ traffic ngoài intentional exception.
- [ ] CronJob future Job template đã đổi, Jobs đang chạy có plan.
- [ ] StatefulSet partition/quorum/PVC/data compatibility được kiểm.
- [ ] DaemonSets/system agents patch theo platform owner/approval.
- [ ] Init/sidecar image references được kiểm version/digest.
- [ ] Node architectures đủ platform manifests và cold pull tests PASS.
- [ ] Registry ImagePullBackOff/admission denies được xử lý đúng tầng.
- [ ] Không dựa vào `rollout restart` hay mutable tags làm patch delivery.

### Runtime và operational verification

- [ ] Pod UIDs, nodes, container names, desired images được ghi.
- [ ] Actual imageIDs được map tới approved index/child digests.
- [ ] Mọi active affected container trong scope đã chuyển khỏi old digest.
- [ ] Missing imageID/NotReady/Pending được gắn NOT VERIFIED chứ không PASS.
- [ ] SLO/performance/business metrics sau rollout đạt acceptance.
- [ ] Log/runtime monitoring không báo regression hoặc unexpected behavior.
- [ ] Vulnerability scanner findings về phiên bản đã vá được giải quyết đúng policy.
- [ ] Không còn vulnerable sidecars/CronJobs/dormant templates bị bỏ sót.
- [ ] Nguồn registry có artifact để restart/new node trong recovery.
- [ ] Exposure window/last vulnerable Pod departure time được ghi.
- [ ] Rollback không âm thầm quay về CVE active.
- [ ] Có strategy forward fix hoặc safe fallback signed image.

### Evidence, closure và cải tiến

- [ ] Có link advisory, source PR, CI run, base/lockfile changes.
- [ ] SBOM/scan/signer/provenance và test artifacts được lưu có checksum.
- [ ] GitOps revision, rollout generation và Pod runtime evidence cùng release ID.
- [ ] Exceptions có owner/reason/expiry và next review.
- [ ] Security/service/SRE owners phê duyệt GO/HOLD/ROLLBACK.
- [ ] Không lưu Secrets, auth headers hoặc customer data trong ticket.
- [ ] Có monitoring sau release và scheduled re-scan immutable digest.
- [ ] Có quy trình khôi phục khi registry/signer/CI bị compromise.
- [ ] Có retrospective về lead time, toil, regression và root cause.
- [ ] Ticket chỉ đóng khi phạm vi đã verified hoặc residual risk được chấp thuận.

## 59. Mẫu hồ sơ remediation để tái lập kết quả

```text
IMAGE-REMEDIATION-REVIEW-ID:
Service and workload owner:
Security finding ID / advisory / source:
Package name / version / ecosystem / distro:
Affected range / fixed version / vendor status:
Severity / exploitability / data exposure:
Discovery timestamp / patch available timestamp:
Target remediation SLA / priority:
Affected registry/repositories/old digests:
Node OS / architecture / workload inventory:
Source revision and reviewed PR:
Old/new base image digests:
Old/new dependency lockfile hashes:
Builder ID / toolchain / runner trust:
Build run timestamp / CI link:
New OCI index digest:
New per-platform child manifest digests:
Final image SBOM references/checksums:
Vulnerability scanner/version/DB timestamp:
Findings delta / unexpected packages:
VEX/exception ID / justification / expiry:
Signature verification / signer identity:
Provenance attestation / source-to-artifact mapping:
Functional/security/multi-arch test results:
Registry promotion destination / digest:
GitOps commit / rendered manifests:
Canary scope / start / result:
Production rollout revision / strategy:
Old/new ReplicaSets and Pod status:
Pod UID / Node / container / actual imageID inventory:
CronJob/Job/StatefulSet/DaemonSet/sidecar coverage:
Application SLO / business metrics:
Last active vulnerable Pod termination timestamp:
Exposure window / remaining exception:
Rollback or forward-fix plan:
Decision: GO / HOLD / BLOCK / ROLLBACK
Security/service/SRE approvers:
Evidence store access and retention:
Review date / follow-up owner:
```

### 59.1. Hồ sơ không chứa Secrets

Chỉ lưu references và metadata đã sanitize. Không chụp màn hình môi trường chứa cloud credentials, token imagePullSecrets, Kubernetes Secret data, database passwords hoặc production customer records.

### 59.2. Mô hình trạng thái ticket

- **OPEN:** có finding affected, chưa có bản vá hoặc chưa xác minh.
- **PATCH_CANDIDATE:** source/base/lockfile đã sửa, build chưa hoàn thiện.
- **ARTIFACT_VERIFIED:** digest mới đã scan/attest/test, chưa phủ runtime.
- **ROLLOUT_IN_PROGRESS:** còn Pods/revisions cũ trong scope.
- **RUNTIME_VERIFIED:** tất cả active affected Pods đã chạy artifact đạt chính sách, health PASS.
- **EXCEPTION_ACCEPTED:** tồn tại risk đã được phê duyệt theo phạm vi/timebox; không giả là “patched”.
- **BLOCKED/INCIDENT:** pipeline/signer/registry compromise hoặc độ tin cậy artifact không bảo đảm.

### 59.3. Khi nào được đóng?

Chỉ đóng trạng thái **remediated** khi có chứng cứ đúng fixed version theo advisory, output digest được kiểm, actual workloads đã thay, không còn affected instances trong scope và service health đạt. Một exception còn active phải được tracking riêng tới expiry và trigger re-evaluation.
## 60. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** Dockerfile đã sửa nhưng Pod vẫn chạy image cũ. Nguyên nhân phổ biến?  
**Đáp án:** Chỉ build/push image chưa thay Deployment Pod template hoặc chưa rollout; cần kiểm GitOps và actual imageID.

**Câu 2.** Vì sao sửa base image có thể không vá được một CVE Go module?  
**Đáp án:** Module có thể statically linked vào binary; cần nâng module/lockfile, rebuild binary rồi final image.

**Câu 3.** `apt-get update` có tự nâng mọi package đang cài không?  
**Đáp án:** Không; nó refresh package indexes. Patch phải cài fixed package/version hoặc chọn approved base digest mới.

**Câu 4.** Vì sao cần đọc advisory của distro thay vì chỉ so upstream version?  
**Đáp án:** Distro có thể backport security fixes vào phiên bản có số thấp hơn upstream; cần vendor status.

**Câu 5.** Rebuild hôm nay từ pinned base/lockfile cũ có đảm bảo CVE được vá?  
**Đáp án:** Không. Phải thay input chứa fixed version và xác minh final output.

**Câu 6.** Nếu image digest mới do timestamp đổi, có thể đóng CVE không?  
**Đáp án:** Không; cần evidence về fixed package/binary và affected advisory.

**Câu 7.** SBOM, scanner và signature khác nhau thế nào?  
**Đáp án:** SBOM mô tả components; scanner đối chiếu vulnerability intelligence; signature kiểm integrity/issuer; không thứ nào riêng lẻ chứng minh runtime patched.

**Câu 8.** Provenance là gì?  
**Đáp án:** Bằng chứng về source revision, builder/inputs/process tạo artifact; cần gắn output digest và trust policy.

**Câu 9.** Tại sao scanner báo 0 CVE vẫn có thể là FAIL?  
**Đáp án:** Scanner DB lỗi, không nhận OS/package inventory hoặc quét sai artifact.

**Câu 10.** Nếu CVE chưa có fixed version thì xử lý thế nào?  
**Đáp án:** Ghi OPEN/HOLD, áp mitigations/exception có hạn và theo dõi vendor, không giả rằng rebuild nguyên trạng đã fix.

**Câu 11.** OCI index digest khác child manifest digest ra sao?  
**Đáp án:** Index trỏ platform manifests; mỗi platform image có digest riêng, runtime imageID có thể phản ánh child digest.

**Câu 12.** Scan chỉ linux/amd64 có đủ cho production chạy arm64?  
**Đáp án:** Không; build/scan/test/version verify theo từng architecture nằm trong scope.

**Câu 13.** Có nên dùng tag `latest` làm patch version kiểm toán?  
**Đáp án:** Không; tag có thể mutable. Pin exact approved digest và lưu release evidence.

**Câu 14.** `imagePullPolicy: Always` có tự cập nhật container đang chạy không?  
**Đáp án:** Không; policy áp lúc container start/pull resolution. Cần rollout Pods mới.

**Câu 15.** `rollout restart` có đảm bảo bản vá vào Pods không?  
**Đáp án:** Không nếu image reference vẫn là digest old. Sửa source-of-truth/Pod template sang digest patched.

**Câu 16.** GitOps PR merge đã đủ chứng minh production patched?  
**Đáp án:** Không; phải kiểm sync, rollout, actual runtime imageIDs, health và other workloads.

**Câu 17.** CronJob đã đổi image trong jobTemplate thì các Jobs cũ có tự cập nhật?  
**Đáp án:** Không; Jobs/Pods đã tạo giữ template/image cũ và cần lifecycle plan.

**Câu 18.** StatefulSet có partition giữ ordinal ở revision cũ, remediation complete chưa?  
**Đáp án:** Chưa cho những affected Pods còn active; cần rollout được kiểm stateful/availability.

**Câu 19.** Có thể chỉ xem main container image để đóng ticket?  
**Đáp án:** Không nếu finding có ở init container/sidecar/other controller trong scope.

**Câu 20.** Khi scanner scan B mà Pod imageID là A, phải làm gì?  
**Đáp án:** Không đóng; kiểm controller/rollout/cache/GitOps, đưa Pod tới B và xác minh lại.

**Câu 21.** Tại sao `imageID` đôi khi khác literal digest được pin trong spec?  
**Đáp án:** Runtime có thể trả child/platform manifest hoặc format khác với index digest; cần mapping đúng.

**Câu 22.** Kernel CVE được sửa bằng update app Debian base?  
**Đáp án:** Không; kernel/node cần platform host patch/rotation riêng.

**Câu 23.** Nếu image mới làm app lỗi, có thể rollback về vulnerable A mà không báo security?  
**Đáp án:** Không; risk quay lại. Cần approved fallback, mitigations, reopen finding và sign-off.

**Câu 24.** Ký image có giúp chứng minh image an toàn tuyệt đối?  
**Đáp án:** Không; cần test, scan, protected builder, provenance và runtime controls.

**Câu 25.** Ba nhóm evidence tối thiểu để đóng ticket là gì?  
**Đáp án:** Fixed component/approved image artifact; approved deployment desired state; actual Pod/container runtime digest và health, cùng scope coverage.

## 61. Thuật ngữ trọng tâm và tài liệu chính thức

### 61.1. Thuật ngữ

- **CVE/advisory:** định danh/thông tin về lỗ hổng theo nguồn liên quan.
- **Fixed version:** package/runtime version đã chứa bản vá theo vendor advisory.
- **Base image:** image nền cho final image, có package/OS user-space.
- **Dockerfile multi-stage:** tách builder và runtime final stage.
- **Lockfile:** ghi versions/hashes dependencies để build có kiểm soát.
- **Vendored/static dependency:** thư viện gói vào source/binary, cần rebuild để đổi bytes.
- **OCI image manifest:** mô tả config/layers của image platform cụ thể.
- **OCI image index:** đối tượng trỏ tới nhiều platform manifests.
- **Digest:** định danh content-addressed của artifact OCI.
- **Mutable tag:** tên có thể đổi target digest.
- **ImagePullPolicy:** cách kubelet quyết định resolve/pull image khi start container.
- **Build cache:** cơ chế reuse layers/artifacts đã tạo, cần input correctness.
- **SBOM:** Software Bill of Materials, danh sách components.
- **SPDX/CycloneDX:** các định dạng/chuẩn biểu diễn SBOM.
- **VEX:** Vulnerability Exploitability eXchange, tuyên bố trạng thái ảnh hưởng theo subject/căn cứ.
- **Image scanning:** đối chiếu packages/artifacts với advisory database.
- **Provenance:** thông tin xác minh source/build process/output.
- **Attestation:** tuyên bố có xác thực gắn subject như image digest.
- **Signature:** bằng chứng integrity/issuer theo trust policy.
- **Registry promotion:** chuyển approved artifact tới môi trường phát hành.
- **GitOps:** triển khai theo nguồn khai báo version-controlled và reconcile.
- **Kustomize/Helm:** phương tiện render/configure Kubernetes manifests.
- **Deployment/ReplicaSet:** controller quản lý replicas và phiên bản Pod templates.
- **CronJob/Job:** workload theo lịch/tác vụ với lifecycle riêng.
- **StatefulSet/DaemonSet:** controllers cho stateful apps hoặc node-wide agents.
- **RollingUpdate/canary/blue-green:** chiến lược thay phiên bản/traffic có kiểm.
- **Readiness/liveness/startup probes:** tín hiệu khả dụng/sức khỏe/khởi động Pod.
- **PDB:** PodDisruptionBudget, hỗ trợ kiểm một số voluntary evictions.
- **ImageID:** image identity từ container runtime trong Pod status.
- **Immutable reference:** image tham chiếu qua digest thay vì tag mutable.
- **TOCTOU:** time-of-check/time-of-use; artifact có thể đổi giữa scan và chạy nếu chỉ dùng tag.
- **Exposure window:** khoảng thời gian workload affected còn exposed/active.
- **MTTR:** Mean Time To Remediate hoặc Repair tùy định nghĩa; cần nêu đơn vị.
- **Rollback/forward fix:** quay về bản trước hoặc phát hành bản mới khắc phục regression.
- **Risk exception:** chấp nhận tạm rủi ro có owner, expiry và compensating controls.
- **Runtime verification:** xác nhận các Pod/container thực sự chạy approved artifact.
- **Defense in depth:** kết hợp supply-chain, admission, runtime và node hardening.

### 61.2. Tài liệu tham khảo và nguồn tra cứu

Các liên kết là nguồn để tham khảo **theo phiên bản/OS/vendor thực tế**; phần mã trong bài chỉ minh họa, không phải kết quả chạy trên cluster:

- Kubernetes — Images: https://kubernetes.io/docs/concepts/containers/images/
- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — Perform Rolling Update: https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/
- Kubernetes — StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — CronJobs: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
- Kubernetes — DaemonSet: https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/
- Kubernetes — Pod Lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- OCI — Image Specification: https://github.com/opencontainers/image-spec
- OCI — Distribution Specification: https://github.com/opencontainers/distribution-spec
- Docker — Best practices for Dockerfile: https://docs.docker.com/build/building/best-practices/
- Docker — Build cache: https://docs.docker.com/build/cache/
- SLSA — Supply-chain Levels for Software Artifacts: https://slsa.dev/spec/
- in-toto — Attestations: https://in-toto.io/
- Sigstore — Cosign: https://docs.sigstore.dev/cosign/
- SPDX — SBOM Standard: https://spdx.dev/
- CycloneDX — SBOM Standard: https://cyclonedx.org/
- OpenVEX — VEX specification: https://openvex.dev/
- Trivy — Container image scanning: https://trivy.dev/
- Grype — Vulnerability scanner: https://github.com/anchore/grype
- CISA — Known Exploited Vulnerabilities Catalog: https://www.cisa.gov/known-exploited-vulnerabilities-catalog

**Giới hạn dữ liệu:** Không có finding CVE thực hoặc version package hiện hành nào được xác nhận trong bài; các CVE `20XX`, images `example.invalid` và placeholders `sha256:<...>` chỉ dùng cho học tập. Với remediation thật phải xác minh advisories, distro fixed versions, scanner DB và registry artifacts của tổ chức.

## 62. Tổng kết: rebuild đúng artifact, deploy đúng digest, chứng minh runtime

Chu trình vá image container có hai nửa phải kết nối: **tạo artifact đã vá** và **thay đổi chính workload đang chạy**. Nếu chỉ hoàn thành một nửa, security finding còn hiện hữu ở một nơi nào đó.

Mười nguyên tắc cần ghi nhớ:

1. **Phân loại lỗi đúng tầng:** image OS package, application library/static binary, host kernel/CRI/firmware là các việc khác nhau.
2. **Chọn bản vá có căn cứ:** fixed version theo vendor/distro advisory, không chỉ nâng tag hay giảm CVSS thủ công.
3. **Sửa input build:** base digest và dependency lockfile phải thực sự đổi nơi có vulnerability.
4. **Bảo vệ builder:** protected commits, ephemeral/least-privilege CI, không lộ credentials và có provenance.
5. **Kiểm output:** scan/SBOM/signature/tests trên cùng immutable digest, với đủ supported platforms.
6. **Promote không thay bytes:** registry quản lý permissions, integrity, retention và rollback artifacts.
7. **Deploy bằng source-of-truth:** GitOps/Helm/Kustomize đổi Pod template image digest, không dựa mutable tag hoặc restart.
8. **Rollout với SLO:** canary/rolling update, readiness, capacity, stateful data compatibility và stop/rollback criteria.
9. **Kiểm runtime bao phủ:** Pod UID, node architecture, container name/imageID; không quên init/sidecars/CronJobs/Jobs/StatefulSets và old replicas.
10. **Chỉ đóng bằng bằng chứng:** last vulnerable active Pod, scanner/vendor finding state, business health, exceptions, reviewers và re-scan schedule.

**Thông điệp cốt lõi:** “Đã rebuild image” mới là một mốc kỹ thuật. “Đã khắc phục” là kết luận có thể kiểm chứng: **đúng bản vá đã vào artifact được scan/ký, artifact đó được triển khai qua nguồn thay đổi được kiểm soát, và mọi workload trong phạm vi thật sự chạy phiên bản đã vá mà không làm suy yếu các kiểm soát bảo mật hoặc khả năng sẵn sàng của dịch vụ**.














