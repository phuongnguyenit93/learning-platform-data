# Chính sách kiểm tra image, registry và digest được phép

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Kiểm soát triển khai  
> **Đề tài:** Chính sách kiểm tra image, registry và digest được phép  
> **Mục đích:** Chỉ cho phép workloads chạy những container images đến từ nguồn được tin cậy, có định danh bất biến, đã được kiểm tra và phê duyệt; kiểm soát được từ release pipeline tới Kubernetes admission và runtime.

## 1. Tình huống mở đầu và mục tiêu học tập

Một nhóm triển khai Deployment `payments-api` qua manifest:

```yaml
containers:
  - name: api
    image: registry.corp.example/apps/payments:stable
```

Pipeline từng kiểm tra và quét image mang tag `stable` vào buổi sáng. Đến chiều, tag `stable` bị đẩy lại trỏ tới manifest mới chưa kiểm tra. Một node có image cũ trong cache, node khác pull image mới. Cả hai Pods đều báo cùng tên image `payments:stable` trên PodSpec nhưng thực tế chạy **hai artifact khác nhau**. Nếu một attacker chiếm quyền đẩy image hoặc thay đổi policy, rủi ro còn lớn hơn.

Câu hỏi của bài học không chỉ là “image có tên từ registry nội bộ không?” mà là:

1. **Registry nào và repository nào** được phép nhận image cho workload này?
2. **Digest nào** đã được review, scan, ký và phê duyệt trong release?
3. **Ai là signer/trust identity**, metadata/chứng thực nào phải có?
4. **Kubernetes admission** đã từ chối mọi image ngoài allowlist trước khi tạo Pod chưa?
5. **Runtime** có thật sự chạy artifact mà pipeline đã phê duyệt không?
6. Nếu registry, signing service, policy webhook hoặc admission cache bị lỗi, hệ thống **fail thế nào**?
7. **Ai được cấp ngoại lệ**, ngoại lệ hết hạn khi nào và làm sao thu hồi?

Sau khi hoàn thành, người học có thể:

- Phân biệt registry hostname, repository, tag, image digest, OCI manifest, OCI index và image ID tại runtime.
- Thiết kế **allowlist đa chiều**: registry + repository + digest + signer + provenance + môi trường + thời gian phê duyệt.
- Giải thích tag mutability, tag-to-digest TOCTOU, imagePullPolicy/cached images và rủi ro registry mirrors.
- Tạo release record liên kết commit, build, scan, SBOM, attestation, signature và digest đã triển khai.
- Hiểu các lựa chọn enforcement: ValidatingAdmissionPolicy (CEL), webhook, Kyverno/Gatekeeper, registry/network policy, image verification engine.
- Bảo vệ `containers`, `initContainers`, native sidecars, injected sidecars và `ephemeralContainers` (debug subresource).
- Thiết kế quy trình admission **deny by default**, tách test/audit/enforce và ngoại lệ được phê duyệt.
- Kiểm signature Cosign bằng trusted key hoặc keyless OIDC identity/issuer, không bỏ qua subject digest.
- Phân biệt image index digest với per-platform manifest digest và kiểm scan cho từng kiến trúc.
- Thực hiện **8 lab** gồm tabletop, policy unit tests và các phép đọc an toàn trên cluster được cấp quyền.
- Lập checklist rollout, kiểm drift, xử lý registry outage và sự cố image lạ chạy trong cluster.

**Phạm vi:** Linux containers và Kubernetes là ví dụ chính. Container runtimes, registry products, cloud providers, Kyverno/OPA versions có khác biệt; manifests chứa tên miền `example` và digest placeholder **không triển khai nguyên văn**.

**Quy tắc an toàn:** Mọi thao tác trên Kubernetes/registry thật chỉ trong cluster và registry lab được cấp quyền. Không push vào production registry, không ký bằng khóa tổ chức chưa được phép, không sửa policies production, không đọc `imagePullSecrets` hay token thật, không dùng image lạ để thử thực thi mã, không đánh sập admission bằng thí nghiệm tùy tiện. Người học không có sandbox vẫn hoàn thành được phần lớn lab bằng policy-data mô phỏng.

## 2. Threat model: “image được phép” là quyết định về trust

### 2.1. Tài sản cần bảo vệ

- Mã ứng dụng, dữ liệu khách hàng, credentials, Secret mounts, Pod ServiceAccount tokens.
- Worker nodes/kernel, runtime/CRI, registry credentials và image layers.
- CI/CD pipelines, builders, commit history, build runners, attestations và signatures.
- Release approvals, namespace policy, admission webhooks và cluster-wide policy controllers.
- SBOM/vulnerability results, incident evidence và rollback images.

### 2.2. Đối tượng có thể gây hại

- Developer vô tình dùng `latest` hoặc registry ngoài tổ chức.
- Kẻ tấn công có quyền push/retag trong một repository.
- CI runner compromised tạo image độc và ký bằng identity bị lạm dụng.
- Dependency hijack hoặc base image thay đổi ngoài ý muốn.
- Admin/controller có quyền sửa Pod template, webhook hoặc namespace exception.
- Registry mirror/cache cấu hình sai hoặc TLS/credentials không được bảo vệ.
- Người dùng có quyền thêm ephemeral debug image vào Pod nhạy cảm.
- Người vận hành rollback tới image có CVE nghiêm trọng nhưng còn được allowlist.

### 2.3. Điều kiện thành công

Một Pod chỉ được admit khi **mọi image reference trong phạm vi** thỏa policy theo namespace/environment và cụ thể về registry, repository, digest và trust evidence. Admission quyết định trên artifact cụ thể; runtime/pull path được xác minh độc lập. Khi policy bị lỗi, không được ngầm cho phép một image chưa xác minh vào production.

```mermaid
flowchart LR
    SOURCE["Source commit + protected branch"] --> BUILD["Trusted CI build"]
    BUILD --> SCAN["SBOM/CVE/license/provenance"]
    SCAN --> SIGN["Sign exact image digest"]
    SIGN --> REG["Approved OCI registry"]
    REG --> RELEASE["Approved digest + environment record"]
    RELEASE --> ADMIT["Kubernetes RBAC + admission verify"]
    ADMIT --> NODE["Kubelet/CRI pulls by digest"]
    NODE --> LIVE["Live imageID + telemetry"]
    LIVE --> AUDIT["Drift detection / incident / rollback"]
```

Sơ đồ là kiến trúc mục tiêu, không mặc định CI, admission và kubelet đều dùng chung trusted identity. Mỗi mũi tên cần ownership, xác thực và bằng chứng.

### 2.4. Policy một lớp sẽ có khoảng trống

| Policy một lớp | Chặn được | Không chặn được tự động |
|---|---|---|
| Chỉ regex tên registry | Tên images từ nguồn không duyệt | Image độc đã được push vào registry được duyệt |
| Chỉ pin digest | Thay đổi tag sau kiểm tra | Artifact đã bị malicious từ đầu hoặc CVE mới |
| Chỉ kiểm chữ ký | Image do signer được tin cậy ký | Signer bị lạm dụng, authorization sai, vulnerability |
| Chỉ quét CVE | Vulnerabilities theo scanner/time | Secrets, provenance fraud, malicious logic, zero-day |
| Chỉ `imagePullPolicy: Always` | Runtime liên hệ registry khi start | Tag vẫn mutable, trusted signer chưa được xác minh |
| Chỉ imagePullSecret | Pull auth khi registry yêu cầu | Admission không biết image nào được phê duyệt |
| Chỉ PSA Restricted | Nhiều Pod privilege misconfigs | Nguồn registry, chữ ký, digest được phép |
| Chỉ NetworkPolicy deny egress | Một số network paths | Pod image từ cache, registry mirrors, host runtime paths |

**Kết luận:** “Image allowlist” là quyết định ủy quyền artifact, không phải phép so khớp một chuỗi trong YAML.

## 3. Cấu trúc image reference và cách canonical hóa

### 3.1. Registry, repository, tag, digest

Ví dụ minh họa:

```text
registry.corp.example:5000/platform/payments:2026.12.14
|-------------------------|----------------|
       Registry                 repository + tag

registry.corp.example:5000/platform/payments@sha256:<64_HEX_DIGITS>
|-------------------------|----------------|----------------------|
       Registry                repository         digest
```

- **Registry:** hostname (và port nếu dùng) của OCI registry, ví dụ `registry.corp.example:5000`.
- **Repository:** path chứa image manifests/layers, ví dụ `platform/payments`.
- **Tag:** mutable alias như `v1.2.3`, `stable` hoặc `latest`.
- **Digest:** algorithm + hash bytes của OCI manifest hoặc index, thường dạng `sha256:<64 lowercase hex>`.
- **Image ID:** runtime-reported identity, có thể thể hiện config digest hoặc manifest/digest reference tùy CRI và version; **không luôn đồng nhất string với PodSpec digest**.

Một reference có thể gồm cả tag và digest: `name:tag@sha256:...`; theo tài liệu Kubernetes, **digest** dùng để pull. Đừng so sánh text đơn giản rồi nghĩ tag sẽ quyết định artifact.

### 3.2. Tag không phải artifact

```text
08:00 tag stable -> digest A (scanned and approved)
13:00 tag stable -> digest B (newly pushed, unreviewed)
17:00 node-1 already has A; node-2 resolves stable to B

All manifests say "stable" but actual bytes differ.
```

Tag pinning ở mức `:v1.0.0` chỉ có nghĩa nếu registry có immutable-tag policy **và** governance bảo vệ quyền sửa, nhưng vẫn không rõ ràng bằng việc dùng digest trong PodSpec. Digests xác định content được hash, không phê duyệt content đó.

### 3.3. Cú pháp có thể gây nhầm

```text
nginx                           # registry mặc định và tag latest, không cho prod
docker.io/library/nginx:1.27    # explicit registry, vẫn tag mutable
registry.corp.example/a/b:v1    # explicit registry+repo, vẫn tag
registry.corp.example/a/b@sha256:<DIGEST> # immutable reference
registry.corp.example:5443/a/b@sha256:<DIGEST> # registry with port
registry.corp.example.evil.invalid/a/b@sha256:<DIGEST> # KHÁC registry
registry.corp.example/a/b:v2@sha256:<DIGEST> # digest quyết định pull
```

Host và repository phải được parse theo **OCI/Docker reference grammar**, không tách bằng dấu `:` đầu tiên vì hostname có thể chứa `:port` và IPv6 có cú pháp riêng. Tránh coi `strings.HasPrefix(image, "registry.corp.example")` là kiểm nguồn đáng tin: `registry.corp.example.evil.invalid` vẫn match prefix đó.

### 3.4. Canonicalization và aliases

Một policy engine nên:

1. Parse image reference theo grammar ổn định.
2. Xác định registry hostname/port sau canonicalization, kể default registry của shorthand nếu cho phép.
3. Chuẩn hóa repository path và xử lý reference bị thiếu registry/tag.
4. Tách tag và digest, yêu cầu digest theo định dạng/algorithm allowlist.
5. So **hostname đúng toàn bộ**, không prefix.
6. So repository theo path segment/tenant ownership, không `startswith("/team")` khiến `/team-evil` match.
7. Kiểm digest bằng full 64-hex `sha256` theo policy, không cho truncated/unknown algorithms.
8. Ràng buộc image digest với repository/registry **được phê duyệt** hoặc cryptographic attestation.
9. Lưu raw reference + canonical parsed fields + policy version trong audit.

Đối với mixed-case hostname/repository, default ports, aliases, IDNA, registry mirror và naming scheme khác, hãy dùng canonical image reference library phù hợp runtime thay vì tự thiết kế parser yếu. Không tự hạ case **repository** nếu registry/spec không cho phép.

## 4. Digest pinning: bất biến nhưng chưa đủ đáng tin

### 4.1. Digest gắn với manifest content

OCI digest là hash theo bytes của manifest hoặc index. Khi nội dung manifest khác, digest đổi. Container layers/config digests lại là objects riêng; một image có nhiều digests ở các tầng OCI khác nhau.

```text
Image reference:
  registry.corp.example/apps/api@sha256:INDEX_DIGEST

OCI Image Index (multi-platform):
  linux/amd64 -> manifest sha256:AMD64_DIGEST
  linux/arm64 -> manifest sha256:ARM64_DIGEST

Each platform manifest:
  config digest
  layers digests
```

Các marker trong ví dụ là placeholder, không phải digest hợp lệ. Khi xác minh signed **index digest**, cần hiểu index tham chiếu child manifests; scan/SBOM cho từng platform có thể khác. Image signature chỉ trên một child digest không mặc nhiên thay thế kiểm index digest hoặc mọi platform khác.

### 4.2. Digest là content identity, không là trust identity

Một image chứa mã độc vẫn có SHA-256 hợp lệ. Một image có CVE không được vá vẫn có digest cố định. Không dùng “SHA-256 = secure” như logic policy. Cần **trusted origin, signer, build provenance, scan results, approval** và runtime restrictions.

### 4.3. Time-of-check/time-of-use

Nếu scanner kiểm tag `stable` lúc A, admission kiểm tag `stable` lúc B và kubelet pull tag lúc C, có thể lấy các digests khác nhau. Quy trình an toàn:

- Build/push artifact; resolve immutable manifest/index digest **một lần**.
- Scan/attest/sign chính digest đó (và platform manifests cần thiết).
- Promotion giữ digest được review, hoặc tạo destination digest mới và reverify.
- Deploy manifest bằng `repo@sha256:...`.
- Admission kiểm digest được approve theo trust policy, không tự resolve mutable tag ở nhiều thời điểm ngoài kiểm soát.
- Runtime đối chiếu imageID/image digest với approved release record.

### 4.4. Khi image bị xóa hoặc registry outage

Pin digest không bảo đảm image vẫn tồn tại; registry GC/retention có thể xóa manifests/layers hoặc revoke quyền pull. Admission ALLOW không có nghĩa kubelet kéo được image. Thiết kế registry replication, retention/legal hold cho release/rollback digests, pull credentials, monitoring và fallback được **phê duyệt**, không chuyển qua public tag `latest` trong sự cố.

## 5. Định nghĩa allowlist có chiều sâu

### 5.1. Những chiều policy hữu ích

| Chiều | Ví dụ | Lý do |
|---|---|---|
| Environment | `prod` | Dev có thể cho artifacts chưa promote, prod không |
| Namespace/tenant | `payments-prod` | Không cho team payments dùng repo team khác |
| Registry endpoint | `registry.corp.example` | Chặn registries không duyệt |
| Repository | `apps/payments` | Chặn repo khác trong cùng registry |
| Digest | Exact `sha256:...` | Gắn với artifact bất biến |
| Platform | `linux/amd64` và `linux/arm64` | Kiểm các child manifests thực chạy |
| Signer | CI workload identity/release key | Tin issuer có trách nhiệm build |
| Provenance | Commit, repo, builder, workflow ref | Ràng buộc nguồn build và chain of custody |
| Scan policy | Severity/age/waiver | Chặn CVEs chưa xử lý theo SLA |
| SBOM/attestation | Subject digest, creator, issued time | Bằng chứng có kiểm nguồn/subject |
| Policy version | `v2026-12` | Reproduce quyết định thời điểm admit |
| Validity | Approved window/expiry | Thu hồi image/ngoại lệ khi hết hiệu lực |
| Owner/change ticket | Team + reviewer | Accountability |
| Break-glass | Scope + TTL + audit | Ngoại lệ khi sự cố |

### 5.2. Hai lớp: nguồn được phép và artifact được phép

**Source policy:** host/repository nào có thể được tham chiếu. **Artifact policy:** exact digest và trust evidence nào được phép trong môi trường đó. Một registry nội bộ có thể chứa repositories `dev`, `quarantine`, `prod`, `third-party`; nếu chỉ kiểm hostname, attacker có thể đẩy image vào repo ít bảo vệ rồi cho production pull.

### 5.3. Ví dụ release record (dữ liệu giả)

```yaml
apiVersion: delivery.corp.example/v1
kind: ApprovedImageRecord
metadata:
  service: payments-api
  environment: prod
  owner: team-payments
spec:
  registry: registry.corp.example
  repository: apps/payments
  digest: "sha256:<64_HEX_DIGITS>"
  platformSet:
    - linux/amd64
    - linux/arm64
  sourceCommit: "<GIT_SHA>"
  builderIdentity: "https://ci.corp.example/workflows/release"
  signers:
    - "ci-payments-release"
  sbomRef: "<SIGNED_SBOM_SUBJECT_REF>"
  scanDecision: pass-with-policy
  approvalTicket: "CHG-EXAMPLE-001"
  approvedUntil: "2026-12-31T23:59:59Z"
```

**Đây không phải Kubernetes resource built-in** và thiếu digest/identities thật; dùng làm mẫu schema trong catalog/policy store, không `kubectl apply` trực tiếp. Trong thực tế, approval state cần được ký, quản lý quyền sửa và chống replay.

## 6. Ma trận quyết định ALLOW/DENY

### 6.1. Quy tắc ưu tiên

1. Phải là resource/operation thuộc phạm vi kiểm.
2. Phải xác định được toàn bộ images trong Pod.
3. Tất cả images phải có registry/repository được phép.
4. Mọi images phải pin digest hợp lệ.
5. Digest phải được approve trong environment hoặc thỏa policy dựa trên attestation đáng tin.
6. Signature/identity/provenance/scan phải khớp chính digest đang khai.
7. Không có revocation/expiry/denylist áp dụng.
8. Các policy khác (PSA, RBAC, network, secrets) vẫn phải PASS.

**Mọi điều kiện bắt buộc phải đúng (AND)**. Khi không xác minh được một điều kiện production, mặc định DENY theo policy security-critical đã được thiết kế, kèm quy trình ngoại lệ có kiểm soát.

### 6.2. Ví dụ quyết định

| Image/policy condition | Expected |
|---|---|
| Approved registry/repo + exact approved digest + signer/provenance hợp lệ | **ALLOW** |
| Cùng repo nhưng tag `stable` thay vì digest | **DENY** |
| Digest hợp lệ nhưng nằm trong registry không duyệt | **DENY** |
| Registry đúng nhưng repo `dev/debug` | **DENY** |
| Digest khác digest release đã duyệt | **DENY** |
| Digest đúng nhưng signer không được tin | **DENY** |
| Signer được tin nhưng attestation subject mismatch | **DENY** |
| Scan fail hoặc approval expired | **DENY** theo threshold |
| Image từ namespace khác với cross-tenant repo | **DENY**, trừ scope explicit |
| Registry timeout mà không có validated cache policy | **DENY** production hoặc error theo fail-closed |
| Approved image đã bị thu hồi | **DENY** lần admission tiếp theo; trigger runtime response |
| Pod có app image approved nhưng init image unapproved | **DENY toàn Pod** |
| Pod có injected sidecar unapproved | **DENY** sau mutation nếu policy kiểm đúng |
| Ephemeral debug image unapproved | **DENY subresource update** |

### 6.3. Một policy không thể chỉ “deny bad tags”

Deny `latest` vẫn cho tag `stable`, `release` hoặc `v1` có thể mutable. Require digest có thể áp cho tất cả environments hoặc nhất thiết prod, nhưng nếu vẫn cho một số tags ở dev, phải quản lý threat model và tránh promotion bằng cách copy tag không re-resolve.

## 7. Registry hostname allowlist: những bẫy so chuỗi

### 7.1. Kiểm chính xác host và path

Không dùng:

```text
IF image startsWith "registry.corp.example":
    ALLOW
```

Vì image `registry.corp.example.evil.invalid/...` có prefix giống nhưng host khác. Cũng tránh repo prefix `team` chấp nhận `team-evil`.

Thiết kế đúng:

```text
parse OCI image ref
require canonical registry host == "registry.corp.example"
require canonical repository in approved segment path
require digest algorithm == "sha256"
require digest is 64 lowercase hex digits
require exact digest in approved release set
require trusted attestation subject == requested image digest
```

### 7.2. Registry alias/mirror gây khác biệt

Kubelet/CRI có thể dùng registry mirror, cache/proxy hoặc được cấu hình rewrite endpoint. Do đó **PodSpec image reference** và **network endpoint thực** có thể khác. Policy cần rõ:

- Admission authorize **logical image reference** theo release record.
- Runtime pull via approved mirror được phép nào?
- Mirror có TLS, authentication, content-digest preservation, cache integrity?
- Mirror có được quyền thay manifest bytes dẫn tới digest khác?
- Registry replication có cập nhật signatures/OCI referrers/SBOM?
- Có audit source/destination của actual pull không?

Một mirror có hostname nội bộ không tự khiến image nguồn từ public registry trở thành trusted; phải verify provenance và digest của artifact.

### 7.3. Exact repository allowlist và ownership

Cùng registry:

```text
registry.corp.example/apps/payments@sha256:<D1>       # approved for payments-prod
registry.corp.example/apps/inventory@sha256:<D2>      # not approved for payments-prod
registry.corp.example/quarantine/payments@sha256:<D3> # not approved for prod
registry.corp.example/apps/payments-debug@sha256:<D4> # distinct repository
```

Nếu policy chỉ kiểm `apps/*`, mọi team có quyền push trong `apps` có thể trở thành đường bypass. Ràng buộc repository với namespace/workload ownership và registry-side push RBAC.

### 7.4. Test cùng chữ nhưng khác byte

Với allowlist implement, dùng unit tests cho:

- Host suffix `.evil.invalid`.
- Host có port khác `:5000`.
- Repository `payments-extra`.
- Uppercase/lowercase và normalization cases.
- Image shorthand không registry.
- Tag+digest combination.
- Digest rút gọn/algorithm lạ.
- Encoded/ambiguous characters khi parser hỗ trợ.
- Registry mirror alias được config.
- Multi-platform index digest.

Đừng tự so sánh text không parse rồi tuyên bố policy parser đã chống mọi bypass.

## 8. Multi-architecture: một reference, nhiều platform manifests

### 8.1. OCI image index không phải child image manifest

```mermaid
flowchart TD
    INDEX["Approved repo@sha256:INDEX"] --> AMD["linux/amd64 manifest digest A"]
    INDEX --> ARM["linux/arm64 manifest digest B"]
    AMD --> CONFIGA["amd64 config + layers"]
    ARM --> CONFIGB["arm64 config + layers"]
    INDEX --> META["Index signature / attestation"]
    AMD --> SCANA["amd64 SBOM + scan"]
    ARM --> SCANB["arm64 SBOM + scan"]
```

Index digest cam kết nội dung các references child manifests. Ký index có thể bảo vệ sự gắn kết index→child, nhưng scan/vulnerability impact và SBOM phải xét **các binaries thực chạy theo platform**. Không trích scan amd64 để kết luận arm64 an toàn.

### 8.2. Policy platform-aware

- Xác định kiến trúc node pools/run constraints và supported platform set.
- Build có provenance cho từng platform và đúng base images.
- Verify index signature và exact digest subject.
- Kiểm child manifest digests/image configs/layers theo allowlist policy hoặc verified index traversal.
- Attach/verify SBOM & scan data cho platform thực có thể schedule.
- Kiểm runtime imageID/actual platform, nhất là khi autoscaling sang node kiến trúc khác.
- Khi chỉ cho linux/amd64 mà Pod có thể chạy arm64, reject hoặc constrain scheduling phù hợp trước rollout.

### 8.3. Khi copy/promote làm digest thay đổi

Nếu registry copy tool rewrite manifest/index encoding hoặc metadata, **destination digest** có thể khác; đó là artifact identity mới. Dùng tool hỗ trợ preserve digests/OCI referrers khi có thể, verify after copying, re-sign/reattest hoặc kiểm chain-of-custody signed mapping theo policy. Không giả nguồn `sha256:X` và đích `sha256:Y` là giống chỉ vì cùng tag.

### 8.4. Tránh ký nhầm child thay index

CI có thể sign `repo@sha256:AMD64` nhưng deploy `repo@sha256:INDEX`. Nếu admission chỉ verify index, signature của child không tự trả lời chính sách về index. Định nghĩa subject digest chính xác ở mỗi stage và viết regression test cho sự lệch đó.

## 9. Quy trình CI/CD bảo đảm artifact promotion không đổi ý nghĩa

### 9.1. Tách build, scan, approve và deploy

Một release pipeline an toàn nên có các giai đoạn với quyền khác nhau:

| Giai đoạn | Đầu vào | Đầu ra có thể kiểm | Danh tính được phép |
|---|---|---|---|
| Source review | Protected commit/tag | Commit SHA + review approvals | Developer + code owner |
| Build | Commit/base digests | OCI artifact và provenance | CI builder hẹp |
| Scan/SBOM | Exact digest(s) | Scan result/SBOM signed subject | Scanner service |
| Sign | Reviewed exact digest | Signature + signer identity | Release signer |
| Promote | Approved artifact | Destination repo/digest + mapping | Promotion bot |
| Approve prod | Digest + evidence | Signed approval decision/time | Release approvers |
| Deploy | Approved digest manifest | Pod template + rollout event | Namespace-scoped deployer |
| Admission | Actual Pod request | ALLOW/DENY decision + policy version | Cluster policy service |
| Runtime verify | Pod/container imageIDs | Observed release inventory | Monitoring/IR identity |

CI job không nên được quyền vừa tự sửa trust policy, vừa ký bằng production identity, vừa cho phép mọi digest mà không qua review. Phân tách người/khoá/trust domains càng giảm rủi ro tự-phê-duyệt.

### 9.2. Pseudo pipeline đầy đủ

```yaml
# PSEUDOCODE, KHÔNG phải GitHub Actions/GitLab pipeline hợp lệ.
source:
  requireProtectedRef: true
  requireCodeReview: true

build:
  sourceCommit: "<GIT_SHA>"
  baseImages: pinned-digests
  outputs: [ociImageIndexDigest, perPlatformManifestDigests, buildProvenance]

securityGates:
  - scan-images-by-digest
  - generate-and-sign-platform-SBOMs
  - policy-evaluate-CVEs-and-licenses
  - verify-SLSA-style-provenance-builder-and-source

sign:
  subject: ociImageIndexDigest
  identity: approved-release-workload
  algorithm: allowed-by-org-policy

promote:
  from: staging-registry
  to: registry.corp.example/apps/payments
  requireDestinationDigestVerified: true

approve:
  environment: prod
  digest: destinationImageIndexDigest
  ticket: "<APPROVAL_ID>"
  expiry: "<UTC_EXPIRY>"

deploy:
  image: "registry.corp.example/apps/payments@sha256:<APPROVED_DIGEST>"
  requireAdmissionDecision: allow

observe:
  comparePodSpecAndImageIDsWithReleaseRecord: true
  alertOnUnexpectedDigestOrUnapprovedRegistry: true
```

Thứ tự có thể điều chỉnh theo architecture, nhưng **scan/sign subject và digest được deploy phải liên kết rõ ràng**. Không ký/release một tag rồi sau đó giả tag vẫn bất biến.

### 9.3. Kịch bản CI được phê duyệt nhưng artifact sai

```text
Build digest A -> Scan A -> Approve "tag stable" -> Sign A
Registry later retags stable -> B
Deployment uses stable -> node pulls B

Artifact signed: A
Artifact deployed: B
```

Nếu pipeline chỉ lưu tag thay digest, không có đường đối chiếu mạnh. Sửa bằng release record exact digest, deploy pin digest và admission verify subject.

### 9.4. Provenance và reproducibility

Build provenance mô tả nguồn, commit, builder identity, workflow, dependencies/materials, parameters và artifact subject. Một image được sign bởi CI bot nhưng build từ source không được review **không tự trở thành hợp lệ**. Hãy yêu cầu trusted source repo + protected branch/workflow + builder, không chỉ signer mail domain.

### 9.5. Release promotion theo môi trường

- Dev: có thể dùng artifact tạm với audit và giới hạn mạng/quyền.
- Staging: verify scan/signer, canary, integration tests với digest pinned.
- Prod: exact approved repo/digest và trust evidence; không auto-promote chỉ vì staging tag trùng.
- Rollback: approved previous digest còn tồn tại/chưa revoke, còn đáp ứng risk policy hoặc có exception.
- Hotfix: quy trình rút gọn nhưng **không bỏ artifact identity**; break-glass có TTL và hậu kiểm.

## 10. Chữ ký image, keyless identity và attestation

### 10.1. Chữ ký trên digest xác minh điều gì?

Khi ký OCI image bằng Sigstore Cosign, payload/claims thường ràng buộc **digest của image subject**. Verify thành công chỉ có nghĩa cryptographic trust chain/payload/identity/subject đạt điều kiện. Nó **không chứng minh** image code an toàn, CVE đã vá, source được review hoặc người ký được phép deploy production.

### 10.2. Key-based verification

```bash
# READ-ONLY trên artifact lab đã được phát hành;
# digest và public key phải là dữ liệu thật, trusted.
cosign verify \
  --key ./trusted-release-cosign.pub \
  "registry.corp.example/apps/payments@sha256:<APPROVED_DIGEST>"
```

Public key phải được phân phối bằng trusted channel. Không tải `cosign.pub` từ cùng unauthenticated repository chứa image rồi kết luận signature trusted. Key rotation, KMS/HSM access, signer duties và revocation phải nằm trong policy.

### 10.3. Keyless OIDC identity

```bash
# READ-ONLY; thay identity/issuer bằng giá trị trusted cụ thể.
cosign verify \
  --certificate-identity="<TRUSTED_CI_WORKLOAD_IDENTITY>" \
  --certificate-oidc-issuer="<TRUSTED_OIDC_ISSUER_URL>" \
  "registry.corp.example/apps/payments@sha256:<APPROVED_DIGEST>"
```

Sigstore keyless dùng OIDC identity và certificate chain (thường Fulcio), cùng transparency/bundle evidence tùy flow. Policy cần match **cả identity cụ thể và issuer**, không chỉ “certificate tồn tại” hoặc “thuộc domain corp”. Khi có GitHub/GitLab CI, cần đúng issuer/workflow identity theo token của chính nền tảng; không đoán từ domain của repository.

### 10.4. Transparency log và offline verification

Rekor/transparency evidence giúp kiểm lịch sử ký, nhưng policy phải xác minh proof/bundle/trust roots theo Cosign version; offline mirroring/air-gap đòi trusted material and timestamps. Đừng dùng `--insecure-ignore-tlog`, `--check-claims=false` hoặc bỏ `--certificate-identity` để “sửa” verification failure mà không có security review. Signatures nằm dưới OCI referrers/registry-attached artifacts hoặc legacy layouts tùy tooling; registry copy cần bảo toàn metadata tương ứng.

### 10.5. Attestation != signature image

Attestation thường chứa payload có **subject digest**, predicate type và claims (builder, source, materials, SBOM, vulnerability assessment). Hãy verify chữ ký attestation và **đối chiếu subject + dữ liệu predicate** với release policy. Attestation do attacker tự tạo rồi ký bằng khóa attacker không đáng tin.

### 10.6. Mẫu kiểm trust chain

```mermaid
flowchart LR
    DIGEST["Requested exact digest"] --> SUBJECT["Signature and attestation subject match"]
    SUBJECT --> TRUST["Trusted key or Fulcio chain + OIDC issuer/identity"]
    TRUST --> SOURCE["Source repo/commit/branch, builder provenance"]
    SOURCE --> CHECK["SBOM + scan + policy + approvals"]
    CHECK --> ENV["Environment/namespace/repository allowance"]
    ENV --> ALLOW["ALLOW at admission"]
```

Khi một bước không kiểm được vì registry/transparency/network outage, production gate phải dùng explicit fail behavior và audited cache semantics, **không tự chuyển thành verify disabled**.

## 11. SBOM, CVE, VEX, license và tính thời điểm

### 11.1. Vì sao SBOM không là approval?

SBOM liệt kê components/packages (tùy scanner coverage), nhưng có SBOM không có nghĩa không chứa CVE, malicious code hoặc runtime unsafe configuration. CVE scan cũng chỉ phản ánh knowledge tại thời điểm chạy; hôm sau có CVE mới cho **cùng digest**. Vì vậy digest allowlist là trạng thái có lifecycle, không phải giấy phép vĩnh viễn.

### 11.2. Gates có logic khác nhau

| Control | Câu hỏi chính | Evidence cần lưu |
|---|---|---|
| SBOM | Components/versions nào trong artifact? | Signed SBOM subject digest, generator/version |
| Vulnerability scan | Có CVEs và severity theo feed hiện tại? | Scanner DB version, scan UTC, finding IDs |
| VEX | CVE có exploitability trong ngữ cảnh này? | Signed VEX subject, justification, expiry |
| License scan | License compliance theo organization? | Policy report + approvals |
| Malware/secret scan | Có artifacts nguy hiểm/secrets lộ? | Report, false-positive treatment |
| Provenance | Ai build từ source/commit/workflow nào? | Signed attestation trust identity |
| Runtime policy | Có chạy với privilege/network quá rộng không? | PSA/securityContext/NetworkPolicy |
| Digest approval | Image đó hiện được phép ở prod không? | Signed allowlist decision + reviewer |

### 11.3. Không tự suy VEX = miễn kiểm

VEX `not_affected` phải gắn đúng CVE/product/version và có justification đáng tin. Nếu VEX hết hiệu lực hoặc image base layer thay, phải đánh giá lại. Không cho phép chính team phát triển tự thêm waiver High/Critical vô hạn mà không security approval.

### 11.4. CVE mới sau release

Cùng digest `A` được deploy một tuần, scanner DB phát hiện CVE nghiêm trọng mới. Policy có thể:

- Chặn rollout **mới** của digest A theo risk threshold.
- Cảnh báo và lên lịch vá/rerollout cho Pods **đã chạy**.
- Kích hoạt incident response nếu đang khai thác.
- Cho exception có hạn nếu không có fix, kèm mitigations.
- Giữ audit “A từng approved ở thời điểm T, revoked ở T+7d”.

**Admission là kiểm tại thời điểm API request**, không tự kill toàn bộ running Pods khi allowlist thay đổi. Cần controller/runtime remediation riêng để xử lý images đã được admit.

## 12. Registry là trust boundary, không chỉ hostname

### 12.1. Registry RBAC và phân chia repositories

Một registry được allowlist cần có:

- Push/pull/delete/retag quyền tách theo repo và environment.
- Immutable tag policy nơi hữu ích nhưng không thay digest pinning.
- Protected prod repos, không cho developer direct push vào prod path.
- Quarantine repo và promotion bot riêng.
- HTTPS/TLS đáng tin; không `insecure-registries` cho production.
- Audited artifact upload, retag, delete, retention/GC, signing metadata.
- Artifact copy đảm bảo manifests/referrers/SBOM signatures được bảo toàn hoặc verify lại.
- Image scanning + risk approval, không cho auto-promote unreviewed base image.
- Registry credentials short-lived/rotatable, không embedded trong image/Pod annotations.

### 12.2. Replication và mirror

```text
Upstream trusted builder registry
      |
      | promote exact subject + verify
      v
Internal prod registry -> authenticated read-only runtime pull
      |
      | optional approved cache/mirror
      v
Node CRI -> manifest/index digest + platform child
```

Một “internal mirror” có thể cache image public trước khi tổ chức review. **Hostname nội bộ chưa bảo đảm nguồn upstream an toàn**. Policy nên yêu cầu repository provenance/approved digest và giới hạn quyền tự tạo mirror entries.

### 12.3. Distribution integrity và registry impersonation

Pull qua TLS và credential auth không bảo đảm image được công ty chấp thuận nếu registry server bị compromise. Digest pinning phát hiện manifest/content mismatch khi runtime xác minh hash; signature/provenance độc lập giúp phân biệt trusted release artifact. Registry path/HTTP redirects/network proxies cần được kiểm theo threat model; đừng chỉ allow egress tới một DNS name và coi đó là cryptographic validation.

### 12.4. Secrets và imagePullSecrets

Kubernetes có thể dùng `imagePullSecrets` để truy cập private registries; Secret này thuộc Namespace, phải do platform/automation có quyền cấp, giới hạn scope và bảo vệ rotation. Không chạy:

```bash
# CẤM thực hiện trong lab/report: xuất toàn bộ pull credentials.
# kubectl get secret registry-creds -o yaml
```

Thay vào đó kiểm **names/metadata references**, ServiceAccount association và registry auth errors theo quyền, không lấy `.data[".dockerconfigjson"]`.

### 12.5. Trust policy và registry outages

Nếu registry response 429/503/timeout, phân biệt:

- Admission không verify được external signature metadata.
- Node không pull được manifest/layers.
- Credentials không hợp lệ.
- Repo/digest đã bị GC.
- Mirror chưa sync signature/attestation artifacts.
- NetworkPolicy/DNS/TLS failure.

Giải pháp không phải đổi image sang public tag `latest`; dùng approved cached digest/registry mirror với validity policy, staged outage/rollback và emergency exception có audit.

## 13. ImagePullPolicy, node cache và AlwaysPullImages

### 13.1. Giá trị imagePullPolicy

| Giá trị | Ý nghĩa | Điều không bảo đảm |
|---|---|---|
| `Always` | Kubelet luôn yêu cầu runtime pull/resolve image khi start; layers đã có có thể dùng cache | Không tự verify signer/provenance hoặc tag immutable |
| `IfNotPresent` | Pull nếu image chưa có trên node | Không tự kiểm registry credential mỗi lần launch |
| `Never` | Chỉ dùng image có sẵn tại node | Không bảo đảm approved artifact hoặc scan/revocation |

Với tag `latest` (hoặc không tag), default có thể là `Always`; với non-latest tag/digest thì thường default `IfNotPresent`. **Lưu ý:** Kubernetes set default khi object được tạo, không tự thay nếu image reference đổi sau này. Hãy khai policy rõ, không dựa suy luận từ current tag.

### 13.2. Vì sao cache liên quan multi-tenancy?

Nếu image đã được pull lên node, trong một số cấu hình một Pod khác có thể dùng cached image ngay cả khi không có quyền registry credentials tương ứng. Kubernetes admission plugin **AlwaysPullImages** có thể ép `imagePullPolicy: Always` để runtime kiểm pull credentials, quan trọng trong multi-tenant clusters.

**AlwaysPullImages không thay digest signature/allowlist**, và sự hiện diện cache vẫn phải được kiểm bằng runtime policy. Kubelet image pull mechanisms/platform integration có khác biệt; kiểm cluster config và credential provider behavior.

### 13.3. Không dùng imagePullPolicy làm release control

`imagePullPolicy: Always` với `image: payments:stable` vẫn có nguy cơ đổi digest giữa lần rollout. `IfNotPresent` với digest đã ký/approve vẫn có thể là quyết định chấp nhận được theo risk policy, miễn runtime verifies correct image and cache provenance được quản lý. Hai thứ **giải quyết hai vấn đề khác nhau**.

### 13.4. Pull denial vs admission denial

```text
Admission DENY:
  Pod creation/update rejected before new Pod admitted.
  Examples: unapproved registry, missing digest, bad signature.

ImagePullBackOff:
  Pod admitted, but kubelet cannot fetch/run image.
  Examples: wrong pull credentials, GC'd manifest, TLS, network outage.
```

Không kết luận “policy đã chặn image xấu” chỉ từ `ImagePullBackOff`; nó có thể là lỗi credentials hoặc mạng. Ngược lại, admission ALLOW không bảo đảm pull success.

## 14. Điểm kiểm chính sách trong Kubernetes deployment

### 14.1. Từ user request đến process chạy

```mermaid
flowchart TD
    USER["kubectl / GitOps / CI writes workload"] --> API["API authentication and RBAC"]
    API --> MUTATE["Mutating admission (inject sidecar / rewrite image)"]
    MUTATE --> VALIDATE["Validating admission policy, signature, digest"]
    VALIDATE --> STORE["Persist resource in API server"]
    STORE --> CONTROLLER["Deployment/Job/DaemonSet controller"]
    CONTROLLER --> POD["Pod CREATE request through admission"]
    POD --> KUBELET["Kubelet/CRI pull from approved registry"]
    KUBELET --> RUN["Actual running image manifest/platform"]
    RUN --> AUDIT["Runtime imageID, monitoring, rollout audit"]
```

Workload controllers không “miễn” cho Pod khỏi admission. Tuy nhiên, việc **validate Deployment template** sớm giúp người dùng nhận lỗi ngay thay vì chỉ để controller tạo Pod rồi bị deny. Khi admission control không áp lên Pod templates, controller có thể tạo Deployment thành công nhưng Pods bị reject.

### 14.2. Enforcement levels

1. **Pre-commit/pull request:** static lint registry/digest syntax.
2. **CI release:** build, provenance, scan, SBOM, signing, approval.
3. **Registry:** push/pull RBAC, retention, immutable tag/mirror.
4. **Kubernetes API admission:** check actual Pod/POD template or subresource image refs.
5. **Kubelet/CRI:** pull specified digest, verify runtime constraints.
6. **Runtime monitoring:** compare actual imageID/digest, detect drift, revoke/replace.
7. **Incident response:** contain unauthorized image, rotate relevant credentials, rebuild.

### 14.3. Mutating vs validating admission

- **Mutating:** có thể thay tag thành digest, inject sidecar, rewrite registry trước khi validation. Phải re-evaluate image sau mutation; một webhook mutating khác có thể sửa refs.
- **Validating:** quyết định ALLOW/DENY dựa trên objects sau mutations trong admission flow.
- **Ordering/reinvocation:** actual ordering giữa mutating webhooks phụ thuộc configuration/behavior; không giả single deterministic pass trừ khi system bảo đảm.
- **Image verification calls:** may use registry/signature APIs and caches; latency/availability cần thiết kế.
- **Pod subresources:** `pods/ephemeralcontainers` là UPDATE subresource riêng, cần match/validate đúng.

### 14.4. Không chỉ check Deployment source manifest

Kubernetes supports Deployment, StatefulSet, DaemonSet, Job, CronJob, Pods trực tiếp, Operators và custom controllers. Helm/GitOps có thể tạo workloads mà admission Pod mới là chốt bắt buộc. **Một policy chỉ được chạy trên Git repository chính không che được mọi tạo Pod paths**.

## 15. Các công cụ triển khai policy: phân biệt khả năng

### 15.1. ValidatingAdmissionPolicy (CEL)

Kubernetes **ValidatingAdmissionPolicy** cho phép viết policy CEL ở API server để validate request fields (ví dụ registry hostname/digest regex và namespace policy). Ưu điểm: không cần external webhook cho những điều kiện local deterministic. Hạn chế: không tự truy vấn OCI registry, lấy chữ ký, verify Sigstore trust roots hay scan SBOM chỉ bằng một expression CEL.

Ví dụ **logic** policy:

```text
for each Pod image:
  parse or strictly validate canonical image reference
  require approved registry/repo
  require sha256 digest
  reject unapproved references

# For crypto/signatures:
# call a separate trusted verifier/admission engine
# or rely on pre-validated signed approval records designed for this purpose.
```

### 15.2. Kyverno

Kyverno có policy kiểu `verifyImages` để kiểm image signatures/attestations, hỗ trợ các tùy chọn như `imageReferences`, `mutateDigest`, `verifyDigest`, `required`, attestors theo version. Với Kyverno, nên test cả **auto-generated controller rules** và các Pod subresource paths; không mặc định một `verifyImages` fragment của version bất kỳ phù hợp cluster của bạn.

### 15.3. Gatekeeper/OPA và custom webhooks

OPA/Gatekeeper phù hợp để enforce admission constraints qua policy engine và inventory of input data. Registry hostname/digest syntax/approval table có thể validate theo logic data; **cryptographic signature verification** cần integration/verifier đáng tin hoặc signed data, không chỉ regex. Custom webhook có thể kiểm chứng trực tiếp signatures và provenance nhưng phải tự bảo vệ keys, authentication, availability, timeouts và caching.

### 15.4. ImagePolicyWebhook của kube-apiserver

Kubernetes có admission plugin **ImagePolicyWebhook** (ImageReview API) và `AlwaysPullImages` nhưng chúng không đồng nhất với Kyverno verifyImages hay ValidatingAdmissionPolicy. ImagePolicyWebhook là cấu hình cluster operator phải quản lý; API flow, feature status, kube-apiserver flags và policy backend behavior cần kiểm theo version. Không copy một example alpha ImageReview vào cluster mà nghĩ có signed-image verify sẵn.

### 15.5. Pod Security Admission không kiểm image signer

PSA `Baseline`/`Restricted` đánh giá các securityContext/host namespaces/capabilities/volumes theo Pod Security Standards. PSA **không tự chọn registry được phép hay verify Cosign**; chạy đồng thời policy supply chain và Pod least privilege.

### 15.6. Lựa chọn phù hợp

| Nhu cầu | Lớp thực thi gợi ý | Evidence |
|---|---|---|
| Bắt buộc host/repo trong list | CEL/Kyverno/Gatekeeper/webhook | Policy unit tests/denials |
| Bắt buộc digest `sha256` | CEL/Kyverno/webhook | Validation result + PodSpec |
| Kiểm chữ ký/KMS/keyless | Kyverno/image verifier/custom webhook | Trusted attestor + subject |
| Kiểm provenance/CI identity | Attestation verifier/policy engine | Predicate builder/source constraints |
| Quét CVE/giới hạn release approval | CI + approval catalog + admission data | Scan UTC/subject/policy |
| Kiểm tất cả Pod container arrays | Pod admission + template lint | Live PodSpec/denial tests |
| Bảo vệ cached private images | AlwaysPullImages/CRI credential policy | Cluster settings/pull events |
| Kiểm node thực chạy gì | CRI/inventory/runtime agent | ImageID/platform/Pod UID |
| Phát hiện image bị revoke đang chạy | Runtime scans/inventory reconciliation | Alert/remediation report |

## 16. Mọi container type đều phải qua cùng image trust gate

### 16.1. Ba arrays trong PodSpec

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-policy-review
  namespace: security-lab
spec:
  initContainers:
    - name: prepare
      image: registry.corp.example/platform/init@sha256:<APPROVED_INIT_DIGEST>
    - name: log-sidecar
      restartPolicy: Always
      image: registry.corp.example/platform/log@sha256:<APPROVED_SIDECAR_DIGEST>
  containers:
    - name: app
      image: registry.corp.example/apps/payments@sha256:<APPROVED_APP_DIGEST>
```

Image refs trong manifest chưa hợp lệ cho runtime vì placeholders. Ý nghĩa: **init**, **native sidecar**, **app** đều mang executable bytes, cùng cần registry/repo/digest/signer check. App-container sidecars cũng nằm trong `spec.containers[]`.

### 16.2. Ephemeral container không nằm trong original template

Sau rollout, operator có thể thêm `spec.ephemeralContainers[]` qua `pods/ephemeralcontainers` update. Một policy chỉ được thực thi lúc Pod CREATE hoặc chỉ đọc `containers[]` sẽ bỏ sót image debug. Cần authorize và validate **subresource UPDATE** phù hợp, kiểm Pod Security Admission và source image trust, audit caller/digest.

### 16.3. Injected sidecar sau mutation

Istio/Envoy/logging agents có thể được mutating webhook thêm. Nếu CI verify trước injection mà validating admission không kiểm **final PodSpec**, injected sidecar có thể vượt image approval. Trusted platform webhook/controller cũng có thể bị compromise; kiểm image digest và release provenance của injected artifacts.

### 16.4. Không bỏ qua Jobs, CronJobs và Operators

Policies trên `Pod CREATE` luôn quan trọng dù Job/Deployment do controller tạo, nhưng cần scan lint các templates sớm để người dùng không phải chờ failed Pods. Các custom operator controllers tạo Pod cũng phải đi qua admission API; nếu controller dùng privileged node agent bypass API, phải có runtime/node security controls riêng.

### 16.5. Kết luận phạm vi

Danh sách kiểm image tối thiểu:

```text
spec.containers[*].image
spec.initContainers[*].image
spec.ephemeralContainers[*].image

+ all controller Pod templates at CI review
+ all mutating-webhook-injected containers at admission
+ runtime-observed images/IDs and platform-specific manifests
```

Không chỉ gọi `kubectl get deploy -o jsonpath='{..image}'` rồi coi mọi image đã verified; cần định danh paths/digests và policy decision per image.

## 17. Ví dụ ValidatingAdmissionPolicy CEL: kiểm định tên registry và digest

### 17.1. Phạm vi của ví dụ

Ví dụ này **chỉ kiểm cú pháp image reference và một số repository paths**. Nó **không xác minh Cosign signature, không truy vấn approval catalog và không có bảo đảm registry thực đang chứa artifact hợp lệ**. Kubernetes ValidatingAdmissionPolicy dùng CEL để biểu đạt điều kiện trên API request, phù hợp tầng "bắt buộc ref có digest từ registry/repo được duyệt" nhưng cần kết hợp artifact trust verifier.

### 17.2. Ví dụ policy dành cho lab để review

```yaml
# REVIEW-ONLY. KHÔNG apply vào production nguyên văn.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: image-reference-lab.policy.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources:
          - pods
          - pods/ephemeralcontainers
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.matches('^registry[.]corp[.]example/(apps|platform)/[a-z0-9._/-]+@sha256:[0-9a-f]{64}$'))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.matches('^registry[.]corp[.]example/(apps|platform)/[a-z0-9._/-]+@sha256:[0-9a-f]{64}$')))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            c.image.matches('^registry[.]corp[.]example/(apps|platform)/[a-z0-9._/-]+@sha256:[0-9a-f]{64}$')))
      message: "Every Pod container must use approved registry paths and a sha256 digest."
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: image-reference-lab-binding.policy.example.com
spec:
  policyName: image-reference-lab.policy.example.com
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector:
      matchLabels:
        image-policy.corp.example/enforce: "true"
```

Cú pháp trên là **đề xuất giáo dục** cần type-check, server-side dry-run và policy unit tests trên cluster đúng phiên bản; không cam kết deploy-ready cho mọi cluster. Biểu thức sử dụng regex minh họa, **chưa parse OCI reference chuẩn** và chưa giới hạn sub-repo ownership/digest trong approval set. Đừng dùng regex đó như một security library đủ chuẩn trong production.

### 17.3. Khi nào cần mở rộng?

- Nếu repository `apps/payments` chỉ được phép cho Namespace `payments-prod`, cần selector hoặc policy parameter theo namespace **và** repository, không dùng một wildcard chung.
- Nếu environment phải cho phép **chính các digests đã approve**, cần policy parameter/allowlist data hoặc external admission verifier.
- Nếu request là update `pods/ephemeralcontainers`, kiểm lại shape/subresource và expected admission engine coverage trong target version.
- Nếu một webhook mutate image reference **sau** policy preflight, phải kiểm final effective ref.
- Nếu Namespace label `image-policy.corp.example/enforce` do tenant tự đổi được, label selector không còn là guardrail đáng tin.
- Nếu policy/binding không được tạo hoặc binding không match namespace, **không có enforce** dù YAML sample trông đúng.

### 17.4. ValidationActions và failurePolicy

`Deny` thực từ chối request sai; `Warn` đưa cảnh báo, `Audit` ghi audit annotation. `failurePolicy: Fail` nghĩa expression evaluation failures được xử lý theo validationActions (với Deny sẽ từ chối), không tự giải quyết tất cả network/registry outages của external webhooks. Không dùng `validationActions: [Warn, Audit]` rồi tuyên bố đã block production images.

### 17.5. Thử chính sách bằng dữ liệu giả trước deploy

```text
Given Pod:
  containers[0] = registry.corp.example/apps/api@sha256:<64_valid_hex>
  initContainers = []
  ephemeralContainers = []

Expected: format policy ALLOW

Change to:
  registry.corp.example.evil.invalid/apps/api@sha256:<64_valid_hex>
Expected: DENY

Change to:
  registry.corp.example/apps/api:stable
Expected: DENY

Change to:
  registry.corp.example/quarantine/debug@sha256:<64_valid_hex>
Expected: DENY

Change to:
  registry.corp.example/apps/api@sha256:<64_valid_hex> unapproved
Expected: format policy ALLOW but FULL release policy DENY
```

Ví dụ cuối là **điểm quan trọng nhất**: regex format không thể chứng minh digest được phê duyệt.

## 18. Ví dụ Kyverno/verification policy: phân biệt verifyDigest với verify Signature

### 18.1. verifyImages làm gì?

Trong các phiên bản Kyverno có `verifyImages`, engine có thể đối chiếu Cosign signatures/attestations và tùy chọn mutate tag thành digest, bắt buộc digest. Một policy thường xác định:

- Image reference patterns cho repositories/namespaces.
- Trusted public keys/KMS roots hoặc keyless OIDC signer identity/issuer.
- Sigstore/OCI signature and attestation storage semantics.
- `required`, `verifyDigest`, `mutateDigest` theo version.
- Attestation predicates/conditions cần phải khớp.
- Validation actions/enforcement mode và cách kiểm controllers/Pod.

**Không tin một policy demo cũ** làm đầy đủ điều kiện trên; Kyverno policy types và schema thay đổi qua major/minor releases.

### 18.2. Logic policy mẫu (KHÔNG phải manifest Kyverno đầy đủ)

```yaml
# PSEUDOCODE — các field gợi nhớ khả năng, không apply trực tiếp.
verifyImages:
  match:
    - "registry.corp.example/apps/*"
    - "registry.corp.example/platform/*"
  required: true
  verifyDigest: true
  mutateDigest: true
  attestors:
    trustedReleaseCI:
      issuer: "<TRUSTED_OIDC_ISSUER>"
      identity: "<EXACT_TRUSTED_CI_WORKFLOW_IDENTITY>"
  attestations:
    required:
      - provenance-source-and-builder
      - SBOM-and-CVE-policy-evidence
  admissionScope:
    - Pod.CREATE
    - Pod.UPDATE
    - Pod.ephemeralcontainers.UPDATE
  failureBehavior: deny-if-unverifiable
```

Trong **policy engine thực tế**, cách khai `attestors`, `attestations`, image references, matching subresource và exception phụ thuộc version; ví dụ này là **mô hình cấu hình**, không giả vờ một Kubernetes/Kyverno API cụ thể.

### 18.3. Phải test cả checksum và signer

`verifyDigest: true` (nếu có) có thể chỉ bảo đảm reference chứa digest. `verifyImages` thực sự cần trusted attestors và subject match. Nếu CI signer identity được phép ký `apps/payments` nhưng cũng có thể ký `apps/other`, cần giới hạn repository/namespace/project provenance; không mặc định "signer tốt" phê duyệt mọi artifact.

### 18.4. Policy auto-gen không là bằng chứng mọi path đã cover

Kyverno hỗ trợ các cơ chế auto-gen cho workload controllers ở policy phù hợp; nhưng vẫn phải test:
- Pod trực tiếp.
- Deployment/Job/CronJob templates.
- Mutating webhook-injected sidecars.
- Native sidecar trong `initContainers[]`.
- Ephemeral debug trên `pods/ephemeralcontainers`.
- Policy exceptions và namespaces được exempt.
- Background scans có thể khác admission blocking behavior.

Một policy chỉ match `Pod CREATE` có thể có được hình thái Kubernetes hợp lệ nhưng bỏ qua debug image thêm **sau** khi Pod chạy.

## 19. Policy-as-code: kiểm mọi image và đưa approval data vào engine

### 19.1. Pseudocode decision function

```python
# MÔ HÌNH THUẬT TOÁN, không kết nối cluster/registry.
def admit_pod(pod, namespace, policy, trusted_catalog):
    refs = (
        pod.spec.containers
        + pod.spec.initContainers
        + pod.spec.ephemeralContainers
    )
    if len(refs) == 0:
        return DENY("no runtime container image")

    for container in refs:
        ref = parse_oci_reference(container.image)
        if not ref or not ref.digest:
            return DENY("image must be pinned by digest")
        if ref.digest.algorithm not in policy.allowed_algorithms:
            return DENY("unsupported digest algorithm")
        if ref.registry not in policy.allowed_registries[namespace]:
            return DENY("registry not approved")
        if ref.repository not in policy.allowed_repos[namespace]:
            return DENY("repository not approved")

        release = trusted_catalog.lookup(namespace, ref.repository, ref.digest)
        if not release or release.revoked or release.expired:
            return DENY("digest not approved for environment")
        if not trusted_signature_verified(ref, release.signers):
            return DENY("signature/subject/trust identity mismatch")
        if not provenance_and_scan_policy_valid(ref, release):
            return DENY("provenance or vulnerability gate failed")

    return ALLOW("all images approved")
```

Đây là **pseudocode**, các types `DENY`/`ALLOW`/`pod.spec.*` chưa được implement và Python syntax không phải Kubernetes policy. Bản production cần xử lý status nil, OCI reference parsing chuẩn, chặn timeouts, signed approval data, cache TTL, signer revocation, multi-arch, error telemetry và matching API operations/subresources.

### 19.2. Repo exact vs wildcard

Allowed repos nên được cấp theo tổ chức/namespace:

```text
payments-prod:
  registry.corp.example/apps/payments
  registry.corp.example/platform/approved-proxy

analytics-lab:
  registry.corp.example/apps/analytics
  registry.corp.example/platform/approved-proxy

quarantine:
  no runtime admission to prod namespaces
```

Nếu images được share giữa namespaces, tạo một **explicit shared repo** có signer/trust controls; đừng cho mọi tenant tùy ý push vào một wildcard `apps/*`.

### 19.3. Approval table có thể trở thành single point of compromise

Đối với signed release catalog:

- Quyền ghi approve/deny thuộc release-security role, không thuộc app workload.
- Version lịch sử được lưu immutable/audit.
- Approved digest có business justification, source commit, signer, expiry và policy version.
- Các cập nhật catalog được ký/chống rollback.
- Admission cache không vượt thời hạn cho phép sau revocation.
- Delete/denylists cần propagate đến runtime inventory.
- API/server downtime có rõ degraded mode.

## 20. Từ chối mặc định, availability và caching

### 20.1. Fail-open và fail-closed

| Sự cố | Fail-open | Fail-closed |
|---|---|---|
| Signature verification backend timeout | Image mới có thể vào mà chưa verify | Block rollout mới; bảo vệ trust nhưng ảnh hưởng availability |
| Registry down | Có thể admission allow nhưng pull fail | Block chưa verify; cached approved artifacts có thể tiếp tục |
| Policy webhook unavailable | Requests có thể được admit theo failurePolicy Ignore | Requests bị deny/timeout theo failurePolicy Fail |
| Catalog approval service down | New digests không được check | Không cho new digests nếu không có cache đã xác minh |
| Revocation feed mất kết nối | Stale approved digest có thể vẫn admit | Deny after safe TTL hoặc trigger response |

Trong production security-critical, đề xuất fail-closed đối với **image không thể xác minh**, nhưng cần thiết kế HA, replicated verifiers, caches có giới hạn và quy trình break-glass. Không hy sinh toàn bộ availability vô cớ: xác định SLO/admission outage risk, critical system workloads và degraded-mode controls.

### 20.2. Signature verification cache

Nhiều policy engines cache kết quả signature verification để giảm registry latency. Mục cache nên gồm policy version, canonical ref/digest, signer/trust root identity, expiry và revocation awareness, namespace scope khi cần. Một cache "digest A từng verified" không bảo đảm **approval** vẫn còn sau policy update hoặc signer compromise.

### 20.3. TTL và thu hồi quyền

Nếu cache TTL = 60 phút, revocation lúc 10:00 có thể chưa có hiệu lực ở mọi admission trước khi TTL hết nếu engine không invalidation. Với high-risk images có thể cần short TTL/cache purge/denylist fast path; tradeoff latency/registry load phải đo và test. Không giả backend mặc định support immediate purge.

### 20.4. Không dùng “policy outage” làm lý do mở toàn bộ namespace

Emergency workaround phải là **exception explicit**, chỉ áp cho namespace, digest, workload, signer, khoảng thời gian và người phê duyệt cụ thể. Không xóa toàn bộ ValidatingWebhookConfiguration/ClusterPolicy hoặc chuyển `failurePolicy: Ignore` cluster-wide không có IR review.

### 20.5. HA và bootstrap deadlock

Admission image verifier có thể chạy ngay **trên cluster** mà nó bảo vệ. Nếu verifier Pod bị delete và image của chính verifier không được phê duyệt hoặc registry down, cluster có thể không hồi phục policy service. Thiết kế bootstrap/trusted system namespaces hẹp, pin digests của verifier/controller, replicate verifier, test recovery và bảo vệ exception khỏi tenant.

## 21. Ngoại lệ, break-glass và rollback

### 21.1. Ngoại lệ không phải bỏ policy

Một exception hợp lệ phải có:

- Exact image repository và digest, không wildcard tag.
- Namespace/workload/ServiceAccount identity cụ thể.
- Lý do, incident/change ID, owner và second approver.
- Time-to-live/UTC expiry và review date.
- Compensating controls: tighter network/RBAC, temporary monitor, image scan.
- Auto-revocation và audit; báo cáo đầy đủ sau sự cố.
- Kế hoạch thay image bằng artifact đã đạt policy.
- Điều kiện **không được phép ngoại lệ** (known malware/compromised signer) theo organizational policy.

### 21.2. Mẫu bản ghi ngoại lệ

```yaml
# RECORD DATA ONLY, không phải Kubernetes Exception CRD có sẵn.
exception:
  ticket: INC-EXAMPLE-004
  namespace: payments-prod
  workload: payments-api
  repository: registry.corp.example/apps/payments
  digest: sha256:<EXACT_DIGEST>
  allowedAction: deploy-hotfix
  approvedBy:
    - sre-oncall
    - security-owner
  expiresAtUTC: 2026-12-15T12:00:00Z
  compensatingControls:
    - deny-unnecessary-egress
    - monitor-all-rollout-events
  reason: temporary-risk-reviewed-hotfix
```

Nếu record thiếu exact digest hoặc hết hạn, admission phải DENY. “Approved till resolved” không có expiry là bypass dễ bị bỏ quên.

### 21.3. Rollback image đã được phê duyệt trước

Không rollback theo tag `previous` vì nó có thể đổi. Chọn exact historical digest trong release catalog, kiểm nó **chưa bị revoke**, còn tương thích runtime/DB schema và được cho phép bởi current policy; nếu cần exception, có approval và thời hạn. Triển khai canary/smoke tests và kiểm imageID sau rollout.

### 21.4. Quyền duyệt ngoại lệ phải tách khỏi quyền deploy

Nếu CI deploy bot được quyền tự add digest vào allowlist và tự tạo exception, policy chỉ là tự chứng nhận. Dùng approval separation, branch protection, signed change records và RBAC chặn developer sửa trust roots/namespace labels/admission engine.

## 22. Runtime evidence: image spec không luôn là image thực chạy

### 22.1. Những trường cần phân biệt

| Dữ liệu | Lấy ở đâu | Ý nghĩa/giới hạn |
|---|---|---|
| `spec.containers[].image` | Kubernetes PodSpec | Requested reference; không là bằng chứng digest thực đã pull nếu là tag |
| `status.containerStatuses[].imageID` | Pod status | Runtime image identity string, format phụ thuộc CRI |
| `spec.initContainers[].image` | PodSpec | Regular init/native sidecar requested refs |
| `status.initContainerStatuses[].imageID` | Pod status | Runtime identity of init/sidecar |
| `spec.ephemeralContainers[].image` | PodSpec | Debug images added via subresource |
| `status.ephemeralContainerStatuses[].imageID` | Pod status | Runtime identity when available |
| `imagePullPolicy` | Container spec | Kubelet pull behavior, không là trust decision |
| OCI index digest | Manifest index | Set of platform child manifests |
| CRI image config ID | Runtime | Có thể là config digest, cần map tới registry manifest |
| Registry/tag resolution result | Trusted registry logs/tool | Point-in-time mapping, không tự chứng minh runtime |

### 22.2. Read-only inventory commands

```bash
# Chỉ trong namespace/cluster được cấp quyền.
kubectl config current-context

kubectl -n security-lab get pod image-policy-review -o wide

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .spec.containers[*]}{.name}{" requested="}{.image}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" requested="}{.image}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .spec.ephemeralContainers[*]}{.name}{" requested="}{.image}{"\n"}{end}'
```

Pod có image env/command literals nhạy cảm, nên giới hạn output. Không tự dùng `kubectl get pods -A` nếu không có quyền/cần thiết. Không chạy `crictl images` trên nodes production nếu không được cấp quyền node-specific.

### 22.3. Chuẩn hóa runtime imageID

Có runtime trả `docker-pullable://repo@sha256:...`, có runtime trả `repo@sha256:...`, hoặc `sha256:...` ID biểu diễn config image. Một string mismatch không tự là drift; cần map với registry manifest/index/CRI semantics, platform và Pod UID. **Đừng so imageID substring với PodSpec rồi auto-kill Pod** nếu chưa hiểu runtime version.

### 22.4. Admission không tự retroactively revoke running Pod

Một digest bị revoke hôm nay không làm Pod đang chạy từ hôm qua tự bị kubelet dừng. Runtime reconciliation agent phải phát hiện, ưu tiên risk, tạo alert và thực hiện canary/replace/containment theo policy; có các workloads không thể restart ngay vì stateful data, cần IR decision.

## 23. Drift detection và posture liên tục

### 23.1. Những thay đổi cần bắt

- Pod mới khai tag thay digest.
- Digest lạ xuất hiện từ mutating sidecar.
- Ephemeral image không có incident ticket.
- Image signer/attestation subject không khớp.
- Namespace label chuyển từ `enforce` sang `audit` hoặc disable.
- ValidatingWebhookConfiguration/PolicyBinding bị sửa/exempt quá rộng.
- Registry allowlist thay, bổ sung wildcard.
- Source repo/branch protection bị gỡ.
- Prod registry repo có unreviewed push/retag.
- Promoted digest được revoke vì CVE mới.
- Runtime imageID không map được với approved manifest.
- Registry credentials hoặc mirror config bị đổi ngoài policy.
- Node mới khác architecture làm chọn child manifest chưa scan.

### 23.2. Readiness và rollback

`Deployment rollout status=success` chỉ chứng minh controller đạt desired rollout criteria, **không tự chứng minh image signer hoặc approval**. Ghi CI release digest, admission policy decision, observed runtime imageIDs và test outcomes. Nếu mismatch, xác định nguyên nhân trước khi rollback để tránh lặp lại image vulnerable.

### 23.3. Dùng bất biến và signed policies như audit anchor

Thay vì log "ứng dụng chạy image v1", log:

```text
UTC: 2026-12-14T10:15:00Z
Cluster: prod-k8s-example
Namespace: payments-prod
Pod UID: <POD_UID>
Requested ref: registry.corp.example/apps/payments@sha256:<INDEX_DIGEST>
Observed runtime identity: <RUNTIME_IMAGE_ID>
Platform: linux/amd64
Signer identity: <VERIFIED_CI_WORKFLOW_IDENTITY>
Approval record: CHG-EXAMPLE-001
Policy version/hash: <POLICY_VERSION_OR_HASH>
Admission result: ALLOW
Scan record UTC: <SCAN_UTC>
```

Đây là mẫu dữ liệu, không phải output thật. Không in raw tokens/secret manifest/logs.

### 23.4. Lịch kiểm lại

- Mỗi pull request: format/repo policy lint.
- Mỗi release: digest/signature/scan/provenance check.
- Mỗi Pod admission: full image trust check.
- Liên tục: runtime inventory/drift monitoring.
- Khi CVE feed/trust roots/revocation thay: re-evaluate running image catalog.
- Định kỳ: role/exception/registry permissions review và tabletop IR drill.

## 24. Sự cố giả: image nằm đúng registry nhưng không đúng digest

### 24.1. Timeline

```text
08:00 CI builds image A, scan/signer/approve exact digest A.
08:10 CI promotes A to prod registry path.
09:00 Deployment manifest uses :stable tag, not digest.
11:00 An authorized but compromised registry account retags stable to B.
11:15 New node resolves stable -> B (unsigned and unreviewed).
11:25 Live Pod imageID differs from approved A.
11:30 Security monitoring alerts on unexpected digest.
11:40 SRE opens incident and preserves evidence.
```

Đây là **tabletop**, không yêu cầu push/retag registry thật.

### 24.2. Điều tra theo vòng đời

```mermaid
flowchart TD
    ALERT["Live image differs from approved digest"] --> SNAP["Record Pod UID, imageID, request ref, node"]
    SNAP --> REG["Registry tag history, push/retag audit"]
    REG --> CI["CI release record, signatures, provenance"]
    CI --> TRUST{"Is B signed/approved for prod?"}
    TRUST -->|"No"| CONTAIN["Contain unauthorized workload per IR approval"]
    TRUST -->|"Yes but mismatched"| FIX["Correct mapping / release record and rollout"]
    CONTAIN --> TRACE["Assess access, credentials, data paths"]
    TRACE --> REBUILD["Restore approved digest A or patched artifact"]
    REBUILD --> VERIFY["Admission deny unknown digest + runtime match"]
    FIX --> VERIFY
    VERIFY --> REVOKE["Revoke abusive push/retag rights + monitor"]
```

### 24.3. Không vội kết luận “registry hacked” khi chưa có evidence

Pod imageID khác có thể là **OCI index vs platform child/config digest**, hoặc CRI định dạng khác, chứ không nhất thiết image bị thay. Trước hết map registry manifests và platform, kiểm tag resolution history và signed approval record. Nếu confirmed unauthorized artifact chạy, phạm vi ảnh hưởng gồm app privileges, Secret mounts, network access, ServiceAccount RBAC, node co-location và external data exposure.

### 24.4. Containment và recovery

1. Freeze unauthorized promotion/retag rights theo approved IR process.
2. Preserve registry logs, manifest history, PodSpec/status, admission/audit và CI provenance.
3. Quarantine affected workloads/node pools nếu risk/high-confidence compromise.
4. Roll back đến **approved non-revoked digest** hoặc deploy patched release.
5. Rotate secrets/tokens bị nghi tiếp cận theo evidence-based scope.
6. Bật policy require digest + signer/attestation/approval, reject mutable tags prod.
7. Verify positive allowed image và negative unapproved B tests trên sandbox.
8. Audit registry repo RBAC, mirror copies, cached images, similar workloads across clusters.
9. Monitor new Pods/imageIDs and close incident with owner/residual risks.
10. Không xóa evidence/push logs hoặc đưa tag `stable` trở lại làm remediation duy nhất.

### 24.5. Báo cáo

```text
Incident UTC timeline:
Cluster / namespace / workload / Pod UID / node:
Requested tag or digest:
Actual imageID / index and child manifest digests:
Approved release digest and signer:
Registry repo auth / retag event:
Admission policy version and actual decision:
CVE/SBOM/provenance evidence:
Confirmed versus suspected access:
Containment, release rollback and approvers:
Credentials rotation decision:
Negative tests against B and positive tests for A:
Remaining gaps, owners, deadlines:
```

**Tiêu chí kết luận:** phân biệt đúng “tag bị thay”, “index/child representation khác” và “runtime image trái approval”; không tuyên bố cluster compromise nếu chưa có evidence.

## 25. Rollout chính sách: từ inventory đến enforce

### 25.1. Đừng bật deny-all bất ngờ

Một cluster sản xuất lâu năm có thể chứa image refs với tags, images từ vendor registries, injected sidecars, platform controllers và DaemonSets thiết yếu. Một rule “chỉ cho `registry.corp.example/*@sha256:...`” bật tức thì có thể ngăn reschedule các workloads quan trọng, khiến cluster/observability/ingress ngừng hồi phục sau node failure.

### 25.2. Lộ trình triển khai 7 bước

1. **Inventory current state:** toàn bộ image references theo namespace/workload/Pod UID, runtime imageIDs và platform.
2. **Phân loại trust:** core system workloads, apps, vendor agents, debug containers, test namespaces.
3. **Chuẩn hóa image names:** promotion to approved repositories, digest pinning, signature/attestation.
4. **Chạy policy ở chế độ audit/warn:** đo false positives, webhook latency và workloads bị ảnh hưởng.
5. **Kiểm regression tests:** allowed/disallowed examples, sidecar injection, ephemeral UPDATE, rollback, registry outage.
6. **Canary enforce theo namespace:** chọn môi trường thử nghiệm, đo deployment success/denials, khả năng recovery.
7. **Mở rộng enforce có exception governance:** theo dõi churn, policy drift, alerts và business SLO.

### 25.3. Ma trận progressive rollout

| Trạng thái | Phạm vi | Enforcement | Điều kiện chuyển tiếp |
|---|---|---|---|
| Inventory | All namespaces | None/observe | Đếm missing digest và unapproved repos |
| Audit | Dev/test | Log only | Giải quyết false positives và owner |
| Warn | Staging + candidate production | Warn/Audit | 100% critical workloads có release record |
| Enforce canary | Một namespace non-critical | Deny | Negative tests PASS, admission HA tốt |
| Enforce expanded | Business services theo tier | Deny | Availability/latency/rollback đo được |
| Enforce baseline | Production theo policy | Deny | Exceptions timeboxed, drift response |
| Re-audit | Khi đổi version/engine | Regression suite | No bypass do schema/API changes |

Đây là mẫu định hướng, không phải cam kết mọi môi trường cho phép nâng state theo lịch giống nhau.

### 25.4. Quản lý system namespaces

Nhiều cluster có critical components cài qua images không thuộc app registry (CNI/CSI, metrics, node agents, admission, DNS). Không dùng `exempt kube-system forever` làm quy tắc mặc định; thiết kế **system-approved repositories/digests** riêng với owners, signer, patch SLA, asset inventory và quyền push được kiểm. Nếu có exemptions bắt buộc, giới hạn và ghi rõ blast radius.

### 25.5. Rollout rollback policy engine

Chính policy version/webhook deployment cũng phải là artifact kiểm tra:

- Policy manifests/version được code reviewed và signed/tagged.
- Admission engine image pin digest + signatures.
- Kubernetes API availability được bảo vệ, không tạo policy deadlock.
- Cấu hình `failurePolicy`/`timeoutSeconds`/caches rõ ràng.
- Canary upgrade policy engine với regression tests các API subresources.
- Rollback cả rule và attestor trust roots có approval, không vô tình cho signer bị revoke quay lại.

## 26. Ownership, RACI và kiểm soát người có thể sửa policy

### 26.1. Ai kiểm soát điều gì?

| Role | Trách nhiệm | Quyền cần tránh |
|---|---|---|
| Developer | Review source, test, request release | Direct push prod artifacts, modify registry trust roots |
| Build CI identity | Build/push staging artifact, provenance | Approve chính digest nó vừa tạo vô điều kiện |
| Security scanner | Scan/SBOM/VEX evidence | Tự thay policy thresholds toàn production |
| Release approver | Quyết định promote/digest allowlist | Tự bypass MFA/branch protection |
| Promotion bot | Copy approved artifact, verify destination | Arbitrary copy from untrusted repositories |
| Namespace deploy bot | Deploy exact approved digest | Create ClusterRoleBinding, disable admission |
| Admission policy controller | Verify requests and deny unauthorized refs | Modify its own trust roots/exception list không audit |
| Registry admin | Repo RBAC, retention, TLS, incident | Unlogged tag mutation/deletion |
| Incident responder | Emergency containment và break-glass | Exception không expiry/owner |
| Runtime monitoring | Detect drift/imageID mismatches | Autodelete workloads khi chưa xác định root cause |

### 26.2. RBAC tác động tới image policy

- Quyền `create/update deployments` có thể tạo workload proposals, nhưng Pod admission phải kiểm.
- Quyền `update namespaces` có thể đổi labels dùng policy selector; hạn chế nghiêm.
- Quyền `update validatingwebhookconfigurations`/PolicyBindings/ClusterPolicies có thể làm policy yếu đi.
- Quyền `pods/ephemeralcontainers` cho phép thêm image mới vào Pod đang chạy nếu admission thiếu coverage.
- Quyền truy cập registry credentials trong `imagePullSecrets` có thể cho download private artifacts; Secret access RBAC riêng.
- Quyền `pods/exec` không thay image PodSpec nhưng có thể chạy lệnh trong image đã có; ứng dụng vẫn cần runtime least privilege.
- Quyền điều khiển kubelet/container runtime trên node có thể bypass Kubernetes API admission; harden node/CRI và audit.

### 26.3. Bảo vệ trust root khỏi cùng người đang được phê duyệt

Nếu CI signer identity bị compromise, attacker có thể tạo signed malicious image. Nếu attacker còn có quyền sửa allowlist/revoke bypass, toàn bộ gate trở nên tự phê duyệt. Tách roles, yêu cầu two-person approval cho policy/exception changes quan trọng, áp dụng KMS/HSM/OIDC workload isolation và audit external registry/cloud IAM.

### 26.4. Quy định tên image/registry như code policy

Một policy không nên phân phối dưới dạng Wiki “mọi image phải từ registry nội bộ”. Biểu đạt bằng machine-readable rules, test fixtures, schemas, expected denials và release catalog; review code như phần thay đổi an ninh. Exception bị expire phải tự remove/deny, không dựa vào việc ai đó nhớ quay lại.

## 27. Kiểm CI trước admission: tránh phát hiện lỗi quá muộn

### 27.1. Những kiểm tra tĩnh sớm

Trong PR:

- Thực thi schema validation cho Kubernetes manifests và Helm/Kustomize generated output.
- Liệt kê image refs trong tất cả PodTemplates, tránh chỉ kiểm Deployment `spec.template`.
- Từ chối thiếu registry, thiếu digest, unauthorized repo, unapproved sidecar.
- Đối chiếu release record signed/trusted theo source repo, service owner, environment.
- Kiểm Pod resource/security policies (PSA, rootless, NetworkPolicy, SA token exposure).
- Kiểm Dockerfile base images pinned digests và build provenance, không chỉ image output.
- Kiểm CI signing key/KMS/OIDC identity constraints và separation of duties.

### 27.2. Example pull-request check pseudocode

```bash
# PSEUDOCODE workflow — các tên script chỉ mô tả, KHÔNG có sẵn.
# 1. Render toàn bộ Pod templates.
render_manifests "<CHART_OR_KUSTOMIZE_INPUT>" > "<RENDERED_MANIFESTS>"

# 2. Parse OCI image refs bằng library chuẩn.
validate_all_container_image_refs "<RENDERED_MANIFESTS>"

# 3. So với release approval catalog do security quản lý.
evaluate_digest_approvals "<RENDERED_MANIFESTS>" "<SIGNED_CATALOG>"

# 4. Kiểm full trust: signature, provenance, SBOM, CVE.
verify_release_evidence "<RENDERED_MANIFESTS>"

# 5. Render/check policy unit tests và build report.
run_admission_policy_tests "<POLICY_FIXTURES>"
```

**Các lệnh trên không tồn tại mặc định**, không copy vào terminal. Mỗi tổ chức cần chọn tool đã duyệt (Helm/kubectl kustomize/Cosign/Kyverno CLI/OPA test/Trivy/Grype... theo version), thiết lập trusted inputs và không lưu registry secrets trong artifacts.

### 27.3. Tại sao kiểm cả source lẫn rendered YAML?

Helm chart có `values.image.repository` + `values.image.tag`, Kustomize có image transformers, operators có defaults; manifest được deploy có thể khác source. Kiểm **rendered final** data giúp tìm `latest`/untrusted repo từ template. Nhưng admission vẫn phải kiểm Pod được tạo vì webhook mutations và runtime operator paths có thể thêm image sau PR.

### 27.4. CI error classification

| Lỗi | Cách sửa đúng | Không sửa |
|---|---|---|
| Missing digest | Resolve signed approved artifact digest và pin | Thêm tag `stable` |
| Wrong registry | Promote to approved registry, reverify | Thêm public registry vào allowlist toàn cluster |
| Unapproved repo | Chuyển về owned repo hoặc request explicit exception | Allow wildcard `*` |
| Signature mismatch | Kiểm digest/trust root/signer/provenance | Tắt verify/signature claims |
| Scan fails | Patch/rebuild hoặc approved VEX/temporary exception | Suppress mọi CVEs |
| Unknown sidecar | Review injection/source/provenance | Bỏ kiểm initContainers |
| Ephemeral denied | Đúng RBAC/approved debug image & policy | Grant cluster-admin |
| CI vs admission differs | Đối chiếu rendered/live object, policy versions | Tắt admission để pipeline xanh |

## 28. Các edge cases cần thành policy tests

### 28.1. Image không khai registry

`image: nginx` hay `image: busybox:1.36` thường resolve đến Docker Hub default namespace/registry, chứ không tự là registry nội bộ. Production policy nên require explicit canonical registry (trừ approved special cases).

### 28.2. Image có tag lẫn digest

`registry.corp.example/apps/api:v1@sha256:<D1>` theo Kubernetes dùng digest để pull; release lint có thể quyết định forbid cả tag+digest để tránh người đọc nhầm, hoặc cho phép nhưng audit/approval dựa digest, **không tag**.

### 28.3. Signed registry index nhưng arm64 child không được scan

Release chỉ scan linux/amd64 trong khi cluster có linux/arm64 autoscaler. Cần fail promotion hoặc giới hạn node platform until arm64 attestation coverage đạt. Digest index không làm các platform có cùng CVEs.

### 28.4. Vendor images và external registry

Một policy cấm tuyệt đối mọi external registry có thể không hợp các system vendors; cách an toàn là promote vendor image **theo digest vào internal repository sau review**, giữ source provenance/attestations và advisory monitoring. Nếu cho direct external pull, phải có tightly scoped repo/digest/signer policy, không allow host rộng.

### 28.5. Registry mirror trả unauthorized bytes

Nếu runtime pull `sha256:D1`, bytes manifest khác digest sẽ không match; tuy nhiên mirror vẫn có thể trả **đúng digest nhưng artifact đã malicious**. Digest pinning chống thay bytes ngoài identity, không chống việc artifact D1 đã được approve sai. Đánh giá trust roots và approval path.

### 28.6. Image refs trong init/native/ephemeral

Pod main image hợp lệ nhưng init dùng `alpine:latest` hoặc ephemeral debug từ public registry: policy vẫn DENY. Native sidecar thuộc `initContainers`, app-container sidecar thuộc `containers`. Đừng bỏ miss field `ephemeralContainers` khi matching update subresource.

### 28.7. Cluster-level webhook và namespaces exemptions

Mutating/validating webhooks chạy theo match/selectors và exclusion logic. Nếu selector match sai hoặc webhook excludes system namespaces quá rộng, workloads có thể đi qua ngoài ý định. Viết tests cho Namespace labels thay đổi, objectSelector spoofing, admission service unavailable và PolicyBinding missing.

### 28.8. Cached image từng hợp lệ nay bị revoke

ImagePullPolicy IfNotPresent có thể dùng local cache, nhưng Pod mới vẫn phải qua admission; nếu approval revoked và cache results stale, security gap có thể tồn tại. Thiết kế cache revocation, runtime inventory và node image GC/vulnerability response phù hợp, không chỉ rely trên registry pull.

### 28.9. ImagePullBackOff do signature referrers không copy

Một migration copy manifest nhưng không copy OCI referrers/signatures khiến verifier fail dù image digest/content còn đúng. Khắc phục bằng artifact copy đúng OCI attachments/reverify, không tắt signature requirement.

### 28.10. Container runtime dùng registry alias

Có thể PodSpec dùng internal logical registry nhưng actual CRI pull từ cache endpoint. Mapping phải được quản lý và kiểm; nếu alias ngoài policy, xem cấu hình node/CRI, không đưa mọi mirrors vào allowlist bằng cách rộng hơn cần.

### 28.11. Mirror/registry outage khi auto-scale

Pod image đã có trên vài nodes nhưng auto-scaling thêm node mới không pull được. HA/replication/credential policy và rollback cần tính tới capacity recovery. Exception cho image mới chưa verify không khắc phục registry service outage và làm tăng risk.

## 29. Triaging: admission rejected, pull failure và runtime mismatch

### 29.1. Phân loại trước khi sửa

| Triệu chứng | Lớp gốc thường gặp | Kiểm có scope |
|---|---|---|
| `admission webhook denied request` | Registry/digest/signature/policy | Error message, policy/version, PodSpec |
| `ValidatingAdmissionPolicy denied` | CEL rule/binding/namespace label | Policy conditions and typechecking |
| `Failed to call webhook` | DNS/TLS/network/HA/timeouts | Admission service health, failurePolicy |
| `ErrImagePull` | Registry auth/TLS/name/digest | Pod events, registry logs |
| `ImagePullBackOff` | Retry/backoff after pull failure | `kubectl describe pod`, node events |
| `ImageInspectError` | CRI/runtime image metadata | CRI error/version and image state |
| `CrashLoopBackOff` | Process started then fails | App/init logs and exit code; not always image policy |
| `Signature not found` | Referrers/legacy storage, wrong digest | Registry copy/OCI subject check |
| `Signature invalid` | Wrong key/identity/subject/corruption | Signer roots/provenance |
| `No approved digest` | Release catalog mismatch/expiry | Signed approval record |
| `Ready=false` | Application/readiness dependencies | App/sidecar health, unrelated to image signer |
| Runtime imageID mismatch | Index/child/config difference or drift | Map OCI manifests and CRI semantics |
| Pod remains running after revoke | Admission not retroactive | Runtime inventory/IR controller |

### 29.2. Debug sequence an toàn

```bash
# READ-ONLY; dùng context/namespace đã được cấp quyền.
kubectl config current-context
kubectl -n security-lab get pods -o wide
kubectl -n security-lab describe pod image-policy-review
kubectl -n security-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n security-lab auth can-i create pods
```

Không dùng `kubectl -n kube-system delete ...` hoặc sửa cluster-wide webhook để “xem policy có gây lỗi không” khi chưa có change approval. Pod events/logs đôi khi chứa error messages có URL/credential metadata; chia sẻ findings đã sanitize.

### 29.3. Chẩn đoán chữ ký

1. Đọc **requested digest** trong PodSpec.
2. Xác định OCI subject mà signature gắn vào.
3. Đối chiếu trust key/cert identity/issuer/CA roots.
4. Đối chiếu registry repository và signature/referrer storage.
5. Kiểm attestation subject and predicate.
6. Kiểm signer key rotation/revocation, approval expiry.
7. Kiểm admission cache/version/offline bundle.
8. Test trên artifact lab đã approve, không tắt verify.
9. Ghi rõ lỗi là **not found**, **identity mismatch**, **subject mismatch**, **policy denies** hay **registry timeout**.
10. Escalate đúng owner và có rollback.

### 29.4. Những biện pháp tránh dùng

- Đổi sang `imagePullPolicy: Never` để bypass auth/registry.
- Bật `insecureSkipTLSVerify`/insecure registry cho production để bỏ TLS errors.
- Tắt image signature checks cluster-wide để khắc phục một workload.
- Cấp `cluster-admin` cho CI deployer hoặc webhook ServiceAccount.
- Cho mọi namespace dùng `registry.corp.example/*`.
- Chọn một random digest được internet cung cấp thay digest release catalog.
- Xóa logs/Pod status trước khi preserve evidence.

## 30. Mẫu triển khai an toàn: Deployment + release record + evidence

### 30.1. Bối cảnh

Ứng dụng `payments-api` chạy trên Namespace `payments-prod`, được phép dùng:

- App image: `registry.corp.example/apps/payments@sha256:<APP_DIGEST>`.
- Init image: `registry.corp.example/platform/verify-config@sha256:<INIT_DIGEST>`.
- Native sidecar: `registry.corp.example/platform/log-agent@sha256:<LOG_DIGEST>`.
- ServiceAccount `payments-runtime` không cần Kubernetes API, tắt automount.
- PSA Restricted/NetworkPolicy/Pod resources/registry permission policies đã được review.

### 30.2. Deployment template để code review

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      serviceAccountName: payments-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      initContainers:
        - name: verify-config
          image: registry.corp.example/platform/verify-config@sha256:<INIT_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
        - name: log-agent
          restartPolicy: Always
          image: registry.corp.example/platform/log-agent@sha256:<LOG_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      containers:
        - name: payments-api
          image: registry.corp.example/apps/payments@sha256:<APP_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
```

**Chỉ là manifest thiết kế, không apply trực tiếp.** Digests placeholders, binary/health checks/volumes/resources của init/sidecar chưa hoàn chỉnh, Namespace và SA chưa có, không bao gồm probes/full release workflow, NetworkPolicy hay deployment approval. Production policy phải verify **ba digests riêng** và Kubernetes version hỗ trợ native sidecar.

### 30.3. Policy decision report

```text
Release:
  source: payments/main@<GIT_SHA>
  build provenance: <SIGNED_PROVENANCE>
  app index digest: <APP_DIGEST>
  init digest: <INIT_DIGEST>
  native sidecar digest: <LOG_DIGEST>

Trust:
  approved registry + repositories: PASS
  exact sha256 digests: PASS
  signer identity/issuer: PASS
  attestation subjects: PASS
  SBOM and platform scans: PASS
  vulnerability policy: PASS
  environment/namespace approval: PASS

Admission:
  policy version: <HASH>
  operation: Pod CREATE
  decision: ALLOW

Runtime:
  Pod UIDs: <POD_UIDS>
  imageIDs/platform resolution: verified according to CRI
  rollout functional tests: PASS
  pending exceptions: NONE
```

Đây là sample **expected evidence**, không có dữ liệu đo thực. Một dấu PASS chỉ hợp lệ nếu có nguồn chứng minh và thời gian; không tự copy PASS khi thiếu binary kiểm.

### 30.4. Đường đi từ approved release tới runtime

```mermaid
flowchart TD
    APP["Protected source and builder"] --> IMAGE["OCI image index and platform digests"]
    IMAGE --> EVID["Signatures + SBOM + scans + provenance"]
    EVID --> APPROVE["Approved release catalog"]
    APPROVE --> DEP["Deployment references exact digests"]
    DEP --> PODEM["Pod admission checks ALL images"]
    PODEM --> NODE["CRI pull by digest with registry credentials"]
    NODE --> OBS["Observed imageID/platform in Pod status"]
    OBS --> Q{"Matches approved release evidence?"}
    Q -->|"Yes"| MON["Monitor revocation/drift"]
    Q -->|"No"| IR["Investigate and contain mismatch"]
```

### 30.5. Kết luận của mẫu

Một deployment chỉ được xem “artifact policy compliant” khi source/trust records, YAML reference, admission decision và runtime observations cùng trỏ tới **release được phê duyệt**. Điều đó vẫn không loại trừ application RCE, Kubernetes RBAC errors, Secret exposures hay runtime vulnerabilities — các controls của DEVSECOPS_CONTAINER_SECURITY phải hoạt động song song.

## 31. Lab 1 — Đọc OCI image references và phát hiện registry allowlist bypass

### 31.1. Mục tiêu

Đọc chính xác host/repo/tag/digest trước khi viết policy. Đây là **tabletop**, không kết nối Internet và không tải images. Giả sử policy prod yêu cầu:

```text
Approved registry:
  registry.corp.example

Approved repositories for payments-prod:
  apps/payments
  platform/approved-proxy

Digest syntax:
  @sha256: + exactly 64 lowercase hexadecimal characters

Approval catalog:
  only exact reviewed digests A or B, never unknown digest
```

Ký hiệu `<D_A>`, `<D_B>`, `<D_X>` đại diện 64 ký tự hex hợp lệ **khác nhau**. Đây là placeholders, không được dùng để pull.

### 31.2. Bảng input

| # | Image reference (rút gọn digest) | Kết luận format/source | Kết luận full policy |
|---|---|---|---|
| 1 | `registry.corp.example/apps/payments@sha256:<D_A>` | PASS | ALLOW nếu evidence A hợp lệ |
| 2 | `registry.corp.example/apps/payments:stable` | FAIL, tag only | DENY |
| 3 | `registry.corp.example.evil.invalid/apps/payments@sha256:<D_A>` | FAIL host | DENY |
| 4 | `registry.corp.example/apps/payments-debug@sha256:<D_A>` | FAIL repo | DENY |
| 5 | `registry.corp.example/quarantine/payments@sha256:<D_A>` | FAIL repo | DENY |
| 6 | `registry.corp.example/platform/approved-proxy@sha256:<D_B>` | PASS | ALLOW nếu B approved |
| 7 | `registry.corp.example/platform/approved-proxy@sha256:<D_X>` | PASS format | DENY, digest unapproved |
| 8 | `docker.io/library/nginx:1.27` | FAIL registry/digest | DENY |
| 9 | `nginx` | FAIL implicit registry/tag | DENY |
| 10 | `registry.corp.example:5000/apps/payments@sha256:<D_A>` | FAIL expected host:port | DENY nếu port không allow |
| 11 | `registry.corp.example/apps/payments:v1@sha256:<D_A>` | Semantics digest wins | Lint policy-dependent; approve on A |
| 12 | `registry.corp.example/apps/payments@sha256:1234` | FAIL truncated digest | DENY |

### 31.3. Bài tập

1. Giải thích vì sao #3 dễ bypass `startsWith("registry.corp.example")`.
2. Vì sao #7 vượt qua regex format nhưng bị từ chối ở approval catalog?
3. Image #11 có tag và digest; Kubernetes sẽ pull theo thành phần nào?
4. Nếu team thay image host bằng CNAME alias, có nên tự cho phép không? Không, trừ policy canonical mapping đã duyệt.
5. Nếu attacker push image vào `quarantine` trong cùng registry, #5 có được allow không? Không.
6. Nếu policy chỉ cho sha256, digest algorithm khác có PASS không? Không.
7. Nếu image là OCI index digest, quyết định còn cần platform/SBOM gì?
8. Vì sao một image `nginx` không được coi internal chỉ vì cluster dùng internal mirror?

### 31.4. Artifact nộp

```text
Canonical registry host/port:
Repository exact path:
Tag present? (Y/N)
Digest algorithm/hex length:
Exact approved digest match? (Y/N)
Signer/provenance evidence valid? (Y/N)
Expected allow/deny and rationale:
Ambiguity due to registry alias/platform?:
```

**Tiêu chí đạt:** 12 input được phân loại đúng, không đánh đồng valid digest syntax và approved digest, không cần pull/scan registry thật.

## 32. Lab 2 — Soạn quyết định approval cho Namespace và repo

### 32.1. Bối cảnh

Hai team chia một registry nhưng có ranh giới quyền khác nhau:

```yaml
# DATA MODEL — không phải Kubernetes built-in Policy.
policy:
  payments-prod:
    allowedRepositories:
      - registry.corp.example/apps/payments
      - registry.corp.example/platform/approved-proxy
    requireDigest: true
    requireTrustedSignature: true
    allowUnapprovedDigest: false
    requireRecentScan: true
  inventory-prod:
    allowedRepositories:
      - registry.corp.example/apps/inventory
      - registry.corp.example/platform/approved-proxy
    requireDigest: true
    requireTrustedSignature: true
    allowUnapprovedDigest: false
```

Release catalog (dữ liệu giả):

| ID | Repo | Digest | Trusted signature? | Scan policy | Prod approval |
|---|---|---|---|---|---|
| A | `apps/payments` | `D_A` | PASS | PASS | payments-prod |
| B | `apps/inventory` | `D_B` | PASS | PASS | inventory-prod |
| C | `platform/approved-proxy` | `D_C` | PASS | PASS | both namespaces |
| D | `apps/payments` | `D_D` | FAIL signer | PASS | none |
| E | `apps/payments` | `D_E` | PASS | Critical CVE unwaived | none |
| F | `apps/payments` | `D_F` | PASS | PASS | expired yesterday |

### 32.2. Phán quyết

| Request | Expected |
|---|---|
| payments-prod dùng A + C | ALLOW |
| payments-prod dùng B + C | DENY: cross-team repo |
| inventory-prod dùng B + C | ALLOW |
| inventory-prod dùng A | DENY |
| payments-prod dùng D | DENY signer |
| payments-prod dùng E | DENY risk |
| payments-prod dùng F | DENY expired |
| payments-prod dùng tag `stable` trỏ A | DENY missing digest |
| payments-prod dùng C với digest khác chưa review | DENY |
| deployment có approved app A + unapproved init D | DENY toàn Pod |

### 32.3. Nhiệm vụ

1. Ghi một JSON/YAML "release decision" cho A gồm reviewer, source commit, signer, signed SBOM/scan, expiry, exact digest.
2. Giải thích vì sao shared repo C chỉ được sử dụng khi service ownership/platform signer được bảo vệ.
3. Nếu approvals C expired, cả payments-prod và inventory-prod có bị ảnh hưởng không? Có với future admissions theo policy.
4. Nếu image A có CVE mới, running Pods có bị admission tự delete không? Không.
5. Nếu CI bot có quyền tự ghi approval store, có risk gì? Self-authorization.
6. Nếu policy chỉ kiểm registry host, trường hợp nào sẽ lọt? B/D/E/F cùng host.
7. Nếu có new release `D_G` approved ở staging, nó được production allow tự động không? Không.
8. Một namespace được quyền patch label `image-policy.corp.example/enforce=false` có thể làm gì? Tạo policy bypass nếu admission binding dựa label không được bảo vệ.

### 32.4. Bài nộp theo mẫu

```yaml
releaseDecision:
  namespace: payments-prod
  service: payments-api
  repository: registry.corp.example/apps/payments
  digest: sha256:<APPROVED_DIGEST_A>
  approvedBuildIdentity: "<CI_IDENTITY>"
  subjectProvenance: "<PROVENANCE_REF>"
  sbom: "<SBOM_REF>"
  scan: "<SCAN_RESULT_REF>"
  verdict: ALLOW
  reviewer: "<APPROVER>"
  approvalId: "<TICKET>"
  approvedAtUTC: "<TIMESTAMP>"
  expiresAtUTC: "<TIMESTAMP>"
```

**Tiêu chí đạt:** từng allowance có namespace/repo/digest/signature/approval đúng scope; không dùng wildcard toàn registry.

## 33. Lab 3 — Mô phỏng tag-to-digest race trong CI/CD

### 33.1. Dữ liệu mô phỏng

```text
Day 1, 08:00: pipeline builds digest A, scans A, signs A.
Day 1, 09:00: tag stable resolves to A.
Day 1, 11:00: an unreviewed build B changes stable to B.
Day 1, 12:00: deployment submits image:stable to Kubernetes.
Day 1, 12:10: node-1 uses cached A, node-2 pulls B.
```

Cấm thay tag thật trên registry production trong lab. Chỉ làm tabletop hoặc tạo registry lab cô lập do instructor quản lý.

### 33.2. Ba chính sách thử nghiệm

| Policy | Hành vi | Kết luận |
|---|---|---|
| P1: only allowed registry | `image:stable` pass | Không chống B |
| P2: require digest | `image:stable` deny | Chặn tag race at admission |
| P3: require exact approved digest/signature/provenance | `image@A` allow, `image@B` deny | Gắn release với artifact |

### 33.3. Đồ thị TOCTOU

```mermaid
sequenceDiagram
    participant CI as Trusted CI
    participant R as Registry tag stable
    participant K as Admission
    participant N as Node runtime
    CI->>R: Push/scan/sign A
    R-->>CI: stable = A
    Note over R: Tag later updated to B
    K->>R: If policy only checks stable? 
    R-->>K: Reference accepted
    N->>R: Resolve stable during pull
    R-->>N: B (unreviewed)
    Note over K,N: Fix: admit only exact approved digest A
```

### 33.4. Câu hỏi

1. Có bao nhiêu artifact thực có thể chạy dù PodSpec tag giống nhau?
2. `imagePullPolicy: Always` có giải quyết P1 không? Không, thậm chí có thể resolve B nhiều lần.
3. `imagePullPolicy: IfNotPresent` có bảo đảm A không? Không, tùy cache.
4. Nếu PodSpec có `:stable@sha256:A`, artifact nào được pull? A theo digest.
5. Vì sao scan log "A PASS" không được copy làm approval cho B?
6. Nếu registry dùng immutable tags, còn cần digests không? Nên có vì artifact identity/audit/rollback rõ ràng.
7. Một node mới linux/arm64 có thể nhận khác child manifest của index A không? Có, platform-specific child.
8. Registry admins bị compromise thì policy có chặn mọi tấn công không? Không, còn trust roots/signer/approved evidence.
9. Cần lưu dữ liệu nào để chứng minh runtime của node-2 chạy B? Pod UID/observed imageID/manifest mapping/registry tag history.
10. Remediation production là gì? Pin approved digest A hoặc release patched digest, có canary và readback.

### 33.5. Artifact

```text
Requested image:
Resolved tag history:
Scanned/signed digest:
Approved digest:
Observed runtime digests/platforms:
Policy P1/P2/P3 outcome:
Root cause:
Fix + regression test:
```

**Tiêu chí đạt:** học viên nhận diện chính xác gap TOCTOU, phân biệt tag pinning và digest pinning, có negative test B.

## 34. Lab 4 — Image index đa kiến trúc, ký index và scan từng platform

### 34.1. Đề bài

Một image `registry.corp.example/apps/reporting@sha256:INDEX_A` là OCI image index:

```text
Index INDEX_A:
  linux/amd64 -> AMD64_A
  linux/arm64 -> ARM64_A

Evidence:
  Signature on INDEX_A: PASS (trusted CI)
  amd64 SBOM/scan: PASS
  arm64 SBOM/scan: NOT FOUND
  Source provenance for INDEX_A: PASS

Cluster:
  general nodes: linux/amd64
  autoscaler may add linux/arm64 nodes
```

### 34.2. Nhiệm vụ

1. Có nên allow INDEX_A cho cluster dual-arch không? **Chưa**, vì thiếu evidence arm64 theo policy.
2. Sign index có giúp ràng buộc child refs không? Có, index content hash commits child descriptors, nhưng per-platform risk khác nhau.
3. Scan amd64 có tự chứng minh arm64 an toàn không? Không.
4. Nếu Deployment dùng nodeSelector giới hạn amd64, có thể allow tạm không? Theo risk policy, nếu enforcement on node scheduling đáng tin và platform set được kiểm.
5. Nếu user có quyền tự thay nodeSelector, risk nào? Có thể bypass intended platform boundary.
6. Nếu pipeline sign riêng AMD64_A nhưng deploy INDEX_A, trust policy nào cần test? Subject mismatch/index signature.
7. Nếu registry copy rebuild INDEX_B, có thể reuse approval INDEX_A không? Không tự động; verify destination digest và chain-of-custody.
8. Runtime status imageID hiển thị config digest thay index digest, có phải attack chắc chắn không? Không, map CRI/OCI references.

### 34.3. Ma trận phán quyết

| Platform/subject | Signature | Scan | Release verdict |
|---|---|---|---|
| INDEX_A | Verified | Aggregated policy check pending | Not final |
| AMD64_A | Derived from verified index | PASS | Eligible amd64 |
| ARM64_A | Derived from verified index | Missing | Ineligible arm64 |
| INDEX_B after copy | Not yet verified | Unknown | DENY |
| New digest INDEX_C signed by unknown signer | Fail trust | PASS scan | DENY |

### 34.4. Lệnh minh họa đọc OCI metadata

```bash
# LAB-ONLY / READ-ONLY: approved public/test artifact và network/registry access.
# skopeo, crane hoặc oras phải được cài từ nguồn đã được phê duyệt.
crane manifest "registry.corp.example/apps/reporting@sha256:<INDEX_DIGEST>"
cosign verify --key ./trusted-release-cosign.pub \
  "registry.corp.example/apps/reporting@sha256:<INDEX_DIGEST>"
```

`crane manifest` có thể in toàn bộ OCI index JSON; trong report chỉ lưu descriptors/platforms và digests cần thiết, không dump private registry credentials. Không chạy nếu chưa có registry lab/approved image.

### 34.5. Tiêu chí đạt

Trình bày sơ đồ INDEX→amd64/arm64 children, bảng evidence per-platform và quyết định allow/deny rõ ràng. Không xem một image signature là bằng chứng tất cả platform CVE-free.

## 35. Lab 5 — Unit test ValidatingAdmissionPolicy và dấu hiệu rule bị bypass

### 35.1. Mục tiêu

Kiểm thử policy CEL ở mục 17 **bằng dữ liệu giả** trước khi đưa vào cluster. Cần phân biệt:
- Registry/repo/digest **format** match.
- **Approved digest** match release catalog.
- Image trong **tất cả container arrays**.
- **Subresource UPDATE** khác Pod CREATE.
- Namespace selection/binding được áp đúng.

Nếu không có cluster sandbox, làm toàn bộ trên bảng dưới. **Không apply ValidatingAdmissionPolicy/Binding production** chỉ để thử.

### 35.2. Bộ test fixtures

Giả sử `APP_A`, `INIT_I`, `SIDECAR_S` được duyệt; `UNKNOWN_X` có 64 hex đúng định dạng nhưng **chưa** được duyệt.

| Test | Pod/container image | Format CEL | Full trust gate |
|---|---|---|---|
| T1 | App A đúng repo/digest | PASS | ALLOW |
| T2 | App tag `stable` không digest | DENY | DENY |
| T3 | App từ host `registry.corp.example.evil.invalid` | DENY | DENY |
| T4 | App từ `quarantine/*` | DENY | DENY |
| T5 | App đúng repo digest UNKNOWN_X | PASS | DENY |
| T6 | App A, init from public registry | DENY | DENY |
| T7 | App A, native sidecar from public registry | DENY | DENY |
| T8 | App A, injected app-style sidecar tag only | DENY | DENY |
| T9 | Ephemeral debug unknown image | DENY nếu format sai | DENY nếu digest unapproved |
| T10 | Namespace không match binding | Rule không enforce ở phạm vi đó | **Policy coverage gap** nếu scope sai |
| T11 | PolicyBinding missing | Rule definition không có hiệu lực | **Policy coverage gap** |
| T12 | Registry/backend signature unavailable | CEL format có thể PASS | DENY/approved cache theo policy |

### 35.3. Test case biểu diễn bằng YAML (không deploy)

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-policy-negative-lab
  namespace: security-lab
spec:
  containers:
    - name: app
      image: registry.corp.example/apps/payments:stable
```

Nếu `image-policy.corp.example/enforce=true` và binding áp dụng, expected **DENY** vì thiếu digest. Nếu vẫn ALLOW:

1. Policy/binding có tồn tại không?
2. Namespace labels được set/chặn tenant sửa chưa?
3. Admission action là `Deny` hay `Warn/Audit`?
4. Rule có match `pods CREATE` không?
5. CEL expression compile/typechecking status có warning không?
6. Có exemption/operator bypass không?
7. Image bị mutate ở admission theo thứ tự nào?
8. Có admission integration test trên API server đúng version chưa?

### 35.4. Kiểm cấu hình read-only khi có cluster lab

```bash
# READ-ONLY. Nếu không có quyền get/list admission configs, dùng test fixtures.
kubectl config current-context
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
kubectl get namespace security-lab --show-labels
kubectl -n security-lab auth can-i create pods
```

`kubectl apply --dry-run=client` chỉ test local CLI/client schema; **không phải** kiểm policy server/admission. `--dry-run=server` (khi đã phê duyệt) có thể gọi admission/webhooks nhưng không persist Pod; vẫn cần review webhook side effects và không thử trên production.

### 35.5. Tiêu chí đạt

Ít nhất 12 outcomes đúng, phân biệt CEL-only PASS với full-trust DENY và chứng minh policy **có binding** chứ không chỉ định nghĩa. Không tạo cluster-wide policy thật trong bài tập.

## 36. Lab 6 — Kiểm Cosign subject digest và signer, không dựa vào tên tag

### 36.1. Chuẩn bị

Instructor cung cấp **artifact lab đã ký**, digest thật, public key hoặc trusted keyless identity/issuer, và một artifact khác với signer/digest không được duyệt. Người học không cần sinh signing key mới hoặc push vào registry doanh nghiệp. Nếu không có artifacts lab, phân tích ma trận tabletop.

### 36.2. Lệnh key-based read-only

```bash
# LAB-ONLY, đòi hỏi trusted key và image digest thật.
cosign verify \
  --key ./trusted-release-cosign.pub \
  "registry.corp.example/lab/approved@sha256:<SIGNED_DIGEST>"
```

Không dùng `./trusted-release-cosign.pub` lấy từ một nguồn không xác thực; key phải do instructor phát qua approved channel. Cosign exit code/verifier output cần đọc claims, không chỉ nhìn thấy JSON rồi mặc định APPROVED.

### 36.3. Keyless identity verification

```bash
# LAB-ONLY, phải dùng exact trusted identity và OIDC issuer thật.
cosign verify \
  --certificate-identity="<TRUSTED_IDENTITY>" \
  --certificate-oidc-issuer="<TRUSTED_ISSUER>" \
  "registry.corp.example/lab/approved@sha256:<SIGNED_DIGEST>"
```

Nếu signature đúng nhưng issuer/identity không match, policy phải DENY. Không bỏ identity flags để “cho qua”; signer email domain không đủ khi policy yêu cầu CI workflow identity cụ thể.

### 36.4. Test matrix

| Tình huống | Verification | Prod policy |
|---|---|---|
| Digest A signed bởi key/identity được phép, subject A | PASS | Còn cần release approval/scan |
| A signed đúng nhưng repo không thuộc namespace | PASS crypto | DENY environment policy |
| A signed bởi key không trust | FAIL trust | DENY |
| Tag `stable` trỏ B, signature chỉ trên A | FAIL subject đối với B | DENY |
| Signature on child AMD64_A, request index INDEX_A | Không mặc định PASS index | DENY cho đến khi subject phù hợp |
| Signed A nhưng CVE policy failed | PASS crypto | DENY |
| Signed A nhưng approver revoked | PASS crypto | DENY |
| Registry không có signature/referrer do copy lỗi | FAIL/UNKNOWN | DENY hoặc approved exception |
| Signature valid nhưng source branch không protected | PASS crypto | DENY provenance rule |
| Repacked artifact B với content mới | Digest B khác | Phải verify/release B |

### 36.5. Những lệnh không được dùng làm workaround

- `cosign verify --check-claims=false` để bỏ subject claims.
- Bỏ `--certificate-identity` hoặc issuer requirement.
- Tin public key do chính unapproved image publisher cung cấp.
- Ký lại image không review bằng trusted production key.
- Copy raw CI registry tokens vào terminal/log report.

### 36.6. Báo cáo

```text
Artifact repository/digest:
Platform/index vs child subject:
Trusted verification method (public key / keyless):
Trusted identity/issuer (no secrets):
Signature verification outcome:
Attestation subject/provenance evidence:
Release approval status:
Negative-case reason:
Report UTC and tool version:
```

**Tiêu chí đạt:** phân biệt cryptographic PASS với “được phép deploy”, không dùng mutable tag làm release identity và ghi đúng subject digest.

## 37. Lab 7 — Chặn init/sidecar và ephemeral image ngoài allowlist

### 37.1. Mục tiêu

Chứng minh policy kiểm **toàn bộ PodSpec**, không chỉ main app, và kiểm ảnh hưởng của một ephemeral container thêm sau Pod CREATE. Đây là tabletop hoặc unit test trong policy engine lab; không chèn debug image vào Pod production.

### 37.2. Pod giả định

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: all-containers-policy-review
  namespace: security-lab
spec:
  initContainers:
    - name: config-prepare
      image: registry.corp.example/platform/verify-config@sha256:<APPROVED_INIT>
    - name: proxy
      restartPolicy: Always
      image: registry.corp.example/platform/approved-proxy@sha256:<APPROVED_PROXY>
  containers:
    - name: api
      image: registry.corp.example/apps/payments@sha256:<APPROVED_APP>
```

Một webhook có thể thêm regular app sidecar `logger` trong `containers[]`; một operator có thể thêm ephemeral `debugger` qua `pods/ephemeralcontainers` UPDATE.

### 37.3. Positive/negative matrix

| Kịch bản | Expected |
|---|---|
| App, init, proxy đều approved | Pod CREATE ALLOW |
| App approved, init từ public `busybox:latest` | Pod CREATE DENY |
| App approved, proxy digest bị revoke | Pod CREATE DENY |
| App approved, injected logger từ unauthorized registry | Final Pod CREATE DENY |
| App approved, init approved, debug ephemeral image approved | Update may ALLOW nếu RBAC/PSA/policy đạt |
| Debug ephemeral từ unauthorized registry | UPDATE `pods/ephemeralcontainers` DENY |
| Debug ephemeral signed nhưng signer không được phép | DENY |
| Debug ephemeral privileged profile trên Restricted namespace | PSA DENY |
| Developer không có `pods/ephemeralcontainers` | RBAC DENY, không cần chạy image |
| Namespace label miễn policy do tenant tự sửa | Security governance failure |
| Policy only match Pod CREATE | May miss ephemeral UPDATE |

### 37.4. RBAC check read-only

```bash
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i patch pods/ephemeralcontainers
kubectl -n security-lab auth can-i update pods/ephemeralcontainers
kubectl -n security-lab auth can-i create pods
```

Không sử dụng `kubectl debug --profile=sysadmin` để chứng minh policy bị bỏ qua. Nếu policy engine có `test`/`apply` offline CLI, dùng fixtures và expected results có sẵn; khi chưa có tools đó, hoàn thành tabletop.

### 37.5. Kiểm injected images đúng giai đoạn

```text
Helm template before mutation:
  only app A

After mutating webhook:
  app A + logger L

Admission final check:
  A approved? yes
  L approved? no
  Result: deny
```

Nếu CI kiểm template pre-mutation thôi, case này lọt; cần admission kiểm final Pod. Logs cũng phải ghi tên webhook/identity/version khi nó thay Pod spec.

### 37.6. Tiêu chí đạt

Nhận biết ba image arrays, chỉ đúng operations `CREATE`/`UPDATE` subresource, policy test có một injected sidecar case và một ephemeral debug case. Không thực thi image ngoài nguồn được phép để test.

## 38. Lab 8 — Registry outage và break-glass tabletop

### 38.1. Tình huống

```text
09:00 Prod admission signature verifier healthy.
09:10 Registry signature/referrer endpoint returns 503.
09:15 New payment Pod needs to scale up.
09:20 Previous release digest A is approved, but validation cache TTL is stale.
09:25 A hotfix digest B is available only in staging.
09:30 Incident commander requests emergency capacity recovery.
09:40 Engineer proposes disabling all image policy webhooks cluster-wide.
```

Không ngắt registry hay admission thật trong lab; chỉ phân tích failure modes.

### 38.2. Các quyết định

| Proposal | Đánh giá | Giải pháp ưu tiên |
|---|---|---|
| Tắt toàn bộ webhook/`failurePolicy: Ignore` production | Rủi ro allow unverified images | DENY giải pháp rộng; IR exception hẹp nếu cần |
| Thử pull public image `payments:latest` | Untrusted artifact, tag mutable | DENY |
| Dùng verified cached approved digest A còn đủ trust TTL | Có thể cho phép nếu policy explicitly supports | Conditional ALLOW |
| Dùng A nhưng signer đã bị revoke | Trust invalid | DENY |
| Dùng B chưa approved production | Thiếu release evidence | DENY/expedited approval |
| Promote B sau scan/sign/verify destination digest | Đúng pipeline hotfix | ALLOW nếu evidence/approval hợp lệ |
| Dùng trusted internal mirror có cùng digest & metadata | Có thể phục hồi pull | ALLOW nếu mirror được approve |
| Bật `imagePullPolicy: Never` toàn namespace | Không sửa admission/registry trust, bypass auth | DENY |
| Timeboxed exception exact digest B với two-person approval | Có thể theo emergency risk policy | ALLOW có điều kiện/monitor |
| Không còn cách an toàn để scale mới | Availability outage | Report blocker và kích hoạt DR/IR, không âm thầm fail-open |

### 38.3. Sơ đồ quyết định outage

```mermaid
flowchart TD
    OUT["Registry/signature verifier unavailable"] --> HAVE{"Approved exact digest and verified evidence available?"}
    HAVE -->|"Có"| CACHE{"Trusted cache/mirror valid and within policy?"}
    HAVE -->|"Không"| HOTFIX["Expedited build-scan-sign-approve"]
    CACHE -->|"Có"| RUN["Limited approved rollout + monitoring"]
    CACHE -->|"Không"| IR["Fail closed + IR/DR owner review"]
    HOTFIX --> SIGN{"Approval and verifier recovered?"}
    SIGN -->|"Có"| RUN
    SIGN -->|"Không"| BREAK{"Explicit break-glass exact digest/TTL approved?"}
    BREAK -->|"Có"| LIMIT["Scoped exception, compensating controls"]
    BREAK -->|"Không"| IR
    RUN --> VALIDATE["Confirm runtime imageID and revoke exception"]
    LIMIT --> VALIDATE
```

### 38.4. Cần ghi những gì?

- UTC timeline và affected service SLO.
- Registry endpoints, mirrors, TLS/credential scope và status.
- Trust verifier/policy versions, caches, TTL và revocation info.
- Available release digests, signatures/approvals và platform coverage.
- Namespaces/Pods affected, imagePullPolicy/CRI behavior.
- Admission errors vs ImagePullBackOff distinction.
- Proposed exceptions, approvers, expiry, rollback and audit.
- Runtime image IDs after recovery and follow-up.
- Remaining unknowns, security/availability tradeoffs và owner.

### 38.5. Đánh giá hết sự cố

1. Admission engine/registry healthy, verify live signer/approval data.
2. Mọi emergency image digests được inventory và đánh giá lại.
3. Exception hết hạn/revoked, labels/Bindings không còn tắt.
4. Pods có runtime imageID phù hợp release approved.
5. Registry/mirror replication/signature referrers integrity PASS.
6. Credentials/retag rights được rà soát.
7. Negative tests reject unapproved image sau khôi phục.
8. Load/latency/SLO của image verification được đo, không chỉ success code.

**Tiêu chí đạt:** trình bày tradeoff availability vs supply-chain trust, giữ fail-closed khi thiếu evidence, có một phương án break-glass hẹp và kế hoạch thu hồi.

## 39. Checklist kiểm soát image, registry và digest trước production

### 39.1. Registry/repository/image reference

- [ ] Biết service owner, namespace, environment và risk tier của mỗi workload.
- [ ] Parse image references theo OCI/Docker grammar; không so prefix text.
- [ ] Registry hostname/port được so exact, có xử lý shorthand/default registry.
- [ ] Repositories được allowlist theo path segment, tenant ownership và environment.
- [ ] Không cho registry suffix giả như `registry.corp.example.evil.invalid`.
- [ ] Không dùng wildcard `registry.corp.example/*` cho production app tùy tiện.
- [ ] Image references có explicit `@sha256:<64hex>`; tag-only không được allow.
- [ ] Tag+digest semantics đúng; Kubernetes dùng digest để pull.
- [ ] Digest algorithm, hex length và canonical ref được kiểm.
- [ ] Digest phải nằm trong release catalog, không chỉ có format hợp lệ.
- [ ] OCI image index và child manifest digests được phân biệt.
- [ ] Linux/amd64 và linux/arm64 images đã scan theo platform chạy thật.
- [ ] Registry copy/promotion giữ hoặc xác minh lại destination digest.
- [ ] OCI referrers/signatures/SBOM/attestations được preserve khi mirror.
- [ ] Prod registries HTTPS/TLS và không dùng insecure registry.
- [ ] Registry push/delete/retag RBAC giới hạn theo repo, có audit/immutability.
- [ ] Không có init script tải binary chưa verify theo mutable tag/URL.
- [ ] Cache/mirror/upstream mapping được review, không tin host nội bộ là đủ.

### 39.2. Build/scan/sign/approve

- [ ] Source repo, protected ref, commit SHA và code owner review được lưu.
- [ ] CI builder identity/provenance xác nhận đúng source/workflow/materials.
- [ ] Base images được pin digest, scan và kiểm trust.
- [ ] SBOM có subject digest và platform scope phù hợp.
- [ ] CVE scan lưu scanner version, DB version, time và results.
- [ ] VEX waivers có trusted author, justification, owner và expiry.
- [ ] License/secret/malware policies áp theo risk profile.
- [ ] Key-based signer dùng trusted key distribution hoặc KMS/HSM.
- [ ] Keyless signer xác minh **OIDC issuer và exact identity**.
- [ ] Không tắt payload claims hoặc transparency verification tùy tiện.
- [ ] Image signature subject đúng digest được deploy, không chỉ tag.
- [ ] Signed attestation subject và provenance predicate được verify.
- [ ] CI signer không tự có quyền production approval không kiểm.
- [ ] Promotion bot chỉ copy approved image, không tùy ý từ quarantine.
- [ ] Release record ghi namespace, repo, digest, scan, signer, approval, expiry.
- [ ] Approved digest có cơ chế revoke/hotfix/rollback và retention.
- [ ] Rollback không lấy image theo `previous`/`stable` mutable tag.
- [ ] Khi có CVE mới cho image cũ, running Pods có response plan.

### 39.3. Kubernetes admission và coverage

- [ ] Mọi Pod CREATE đều đi qua exact image registry/repo/digest checks.
- [ ] `spec.containers[*].image` được kiểm, kể app-style sidecars.
- [ ] `spec.initContainers[*].image` được kiểm, kể native sidecars.
- [ ] `spec.ephemeralContainers[*].image` được kiểm ở UPDATE subresource.
- [ ] Mutating-injected sidecars được verify sau mutations.
- [ ] CI lint Deployment/StatefulSet/DaemonSet/Job/CronJob Pod templates.
- [ ] Kubernetes controllers tạo Pods không bypass admission bình thường.
- [ ] ValidatingAdmissionPolicy có Binding, namespace selector và `Deny`.
- [ ] CEL syntax allowlist không bị nhầm là cryptographic verifier.
- [ ] Kyverno/Gatekeeper/custom webhook policy schema được version-pin/test.
- [ ] Subresource `pods/ephemeralcontainers` match rules đúng.
- [ ] PSA Restricted/Baseline bổ sung chứ không thay image trust checks.
- [ ] Namespace labels dùng làm binding không để tenants tự sửa.
- [ ] RBAC ngăn app/CI bot tự tắt image policy/webhook/trust roots.
- [ ] `Warn`/`Audit` không bị coi là production admission block.
- [ ] `failurePolicy`, webhook HA, timeout và signature cache TTL rõ.
- [ ] Cache có policy version, expiry/revocation awareness.
- [ ] Không verify được new digest production → deny/approved exception.
- [ ] Policy engine/system images có bootstrap/HA/rollback plan.
- [ ] Admission success được log với policy version, Pod UID và digest.

### 39.4. Node/CRI/pull/runtime

- [ ] Registry pull credentials được scoped/rotate và giữ khỏi logs.
- [ ] `imagePullPolicy` Always/IfNotPresent/Never được hiểu đúng.
- [ ] AlwaysPullImages được đánh giá cho cache private-image multi-tenancy.
- [ ] `ImagePullBackOff` phân biệt với admission denial.
- [ ] Actual runtime imageID/CRI fields được map với OCI index/child/config.
- [ ] Node runtime mirrors/aliases/credential providers đã inventory.
- [ ] Runtime scan xác định platform và approved release digest.
- [ ] Running Pods được kiểm lại khi approval/signer/CVE bị revoke.
- [ ] Image mới có unauthorized digest không thể được xem là compliant.
- [ ] Registry GC/replication/outage có DR plan và retention.
- [ ] Không auto-kill workload chỉ vì imageID khác string format.
- [ ] Node privileged access/runtime socket được bảo vệ khỏi bypass API gate.

### 39.5. Tests, audit, exceptions và response

- [ ] Mỗi rule có ALLOW và DENY unit tests, rõ source/environment.
- [ ] Test host spoof, wrong repo, tag-only, truncated/unapproved digest.
- [ ] Test signer mismatch, bad attestation, expired/revoked release.
- [ ] Test multiarch thiếu platform scan và index/child subject mismatch.
- [ ] Test init/native/injected sidecar image ngoài allowlist.
- [ ] Test ephemeral debug UPDATE `pods/ephemeralcontainers`.
- [ ] Test namespace binding absent/selector bypass và policy fail-open.
- [ ] Test registry/attestation service timeout và cache expired.
- [ ] Không coi `--dry-run=client` là bằng chứng server admission.
- [ ] Labs thật chỉ trên authorized sandbox, không mutate prod registry/tag.
- [ ] Audit có UTC, actor, policy hash, release digest, Pod UID.
- [ ] Không in tokens, private keys, registry passwords hoặc Secret data.
- [ ] Exception có exact repo/digest/namespace/workload/TTL/approver.
- [ ] Exception tự revoke, có compensating controls và residual risk.
- [ ] Rollout enforce theo staged canary, đo denials và webhook latency.
- [ ] Có runbook unauthorized image/registry compromise/signer revoke.
- [ ] Negative tests vẫn DENY sau policy upgrade/hotfix.
- [ ] Runtime observations được đối chiếu approved release trước kết luận.

## 40. Những ngộ nhận về image, registry, digest và admission

| Nhận định sai | Điều đúng cần nhớ |
|---|---|
| “Có tag `v1.0.0` thì image bất biến.” | Tag có thể bị di chuyển nếu registry/quyền cho phép. |
| “`latest` tự chạy bản được scan gần nhất.” | Nó là mutable tag, không là approval. |
| “`imagePullPolicy: Always` làm tag trở nên immutable.” | Always yêu cầu runtime pull/resolve; tag vẫn có thể đổi. |
| “`IfNotPresent` bảo đảm node luôn dùng image chính xác.” | Nếu reference là tag, cache có thể khác nodes. |
| “`Never` giúp bảo mật image vì không dùng Internet.” | Có thể chạy cached image chưa kiểm, không xác minh trust. |
| “Image có `@sha256` là sạch CVE.” | Digest chỉ xác định content, không chứng minh an toàn. |
| “Digest valid format nghĩa được phép chạy.” | Cần exact approval, signer, provenance, scan. |
| “Hai image cùng tag chắc chạy cùng bytes.” | Tag resolution có thể đổi giữa nodes/thời điểm. |
| “Image config digest và OCI index digest luôn là một.” | Đây là hai tầng hash khác nhau. |
| “Signed index có nghĩa mọi platform đã scan như nhau.” | Per-platform SBOM/CVEs khác; cần coverage. |
| “Ký amd64 child là đã ký index multiarch.” | Subject digests khác; verify đúng subject. |
| “OCI layer digest thay thế manifest digest trong PodSpec.” | Pod image ref thường dùng manifest/index digest, không tự dùng layer hash. |
| “Tag+digest trong reference thì Kubernetes pull theo tag.” | Kubernetes dùng digest. |
| “Registry domain string prefix check đủ.” | Host giả có cùng prefix vẫn bypass; phải parse exact host. |
| “`registry.corp.example.evil.invalid` là registry công ty.” | Đây là hostname khác. |
| “Repository `apps/payments-debug` là repo `apps/payments`.” | Hai path khác; đừng dùng prefix thiếu boundary. |
| “`nginx` không ghi host nên chắc pull từ internal mirror được duyệt.” | Reference mặc định thường dùng Docker Hub; mirror không tự approve nguồn. |
| “Registry nội bộ thì mọi repo đều an toàn.” | Repo dev/quarantine có thể chưa trusted. |
| “Internal mirror làm public image trở thành approved.” | Phải verify provenance/subject/digest/approval. |
| “Registry TLS chứng minh image được team release ký.” | TLS bảo vệ kênh/máy chủ, không thay artifact signature. |
| “Registry `imagePullSecret` là policy approval.” | Nó xác thực pull, không quyết định content được phép. |
| “Không có quyền `get secrets` thì không thể dùng image cached private.” | Multi-tenant cache có nguy cơ, xét AlwaysPullImages/CRI. |
| “`AlwaysPullImages` verify Cosign.” | Không, nó ép pull policy. |
| “Một image đã ký là được phép trong mọi namespace.” | Signer/repo/environment/approval khác nhau. |
| “Chỉ cần signer email thuộc tổ chức.” | Phải trust exact identity/issuer/release workflow. |
| “Không tìm thấy chữ ký thì cứ bỏ tlog check.” | Không hạ cryptographic constraints tùy tiện. |
| “Signature PASS chứng minh build từ protected main branch.” | Cần verify provenance predicate/source/builder. |
| “Attestation có subject gần giống digest là đủ.” | Subject phải match chính artifact. |
| “Một SBOM tồn tại là security gate PASS.” | Cần source, subject, scan, CVE/license/VEX policy. |
| “VEX not_affected có thể dùng vô thời hạn.” | Cần justification, trusted signer và expiry/re-evaluation. |
| “Digest từng approved không thể bị revoke.” | Approval có lifecycle theo CVE, trust-root compromise. |
| “Xóa tag làm image mất tất cả dấu vết.” | Manifest/layers/registry logs/retention khác tag lifecycle. |
| “Copy image sang registry khác luôn giữ nguyên digest.” | Có thể rewrite manifest/index bytes và đổi digest. |
| “Copy manifest tự copy tất cả signatures/SBOM.” | OCI referrers/legacy attachments có thể bị bỏ sót. |
| “CI scan tag `stable` rồi deploy stable là đủ.” | TOCTOU: resolve có thể đổi; pin exact digest. |
| “CI lint source Helm chart là đủ.” | Rendered/ mutated/live Pod images có thể khác. |
| “Admission chỉ cần check `spec.containers`.” | Phải bao init/native sidecar và ephemeral. |
| “Sidecar injected đáng tin vì webhook chạy trong platform.” | Vẫn phải verify image, quyền webhook và provenance. |
| “Ephemeral debug không ảnh hưởng image policy vì tạm thời.” | Image/process mới vẫn có thể dùng Pod credentials/network. |
| “`get pods` là có quyền thêm debug container.” | Cần `pods/ephemeralcontainers` RBAC. |
| “Kiểm Pod CREATE bao luôn ephemeral UPDATE.” | Subresource update cần match/verify riêng. |
| “CEL regex bắt `sha256` là kiểm chữ ký.” | CEL string validation không tự verify signer. |
| “ValidatingAdmissionPolicy không cần Binding.” | Cần binding để policy có hiệu lực. |
| “`Warn`/`Audit` nghĩa đã block images xấu.” | Chỉ `Deny`/enforce chặn theo policy. |
| “PSA Restricted kiểm registry hostname/signature.” | PSA kiểm Pod security fields, không source trust. |
| “Pod có `Ready=true` chứng minh image đúng digest approved.” | Readiness là workload health, không artifact trust. |
| “Deployment rollout success nghĩa signer verified.” | Chỉ khi image policy và evidence được tích hợp. |
| “ImagePullBackOff luôn do admission deny.” | Nó là kubelet/runtime pull failure sau admission. |
| “Admission ALLOW bảo đảm image kéo được.” | Registry/credential/GC errors vẫn có thể làm pull fail. |
| “Có `spec.image@sha256` thì imageID string phải giống hệt.” | CRI có thể trả config/child/index identity theo implementation. |
| “ImageID khác string là attack chắc chắn.” | Phải map OCI/CRI/platform mới kết luận. |
| “Admission revoke digest sẽ kill Pods cũ.” | Không, cần runtime inventory/remediation. |
| “Cache verify signature không cần invalidation.” | Revocation/policy version/TTL có thể làm kết quả stale. |
| “Webhook outage nên `failurePolicy: Ignore` cho tất cả.” | Đây là fail-open rủi ro; thiết kế HA/exception hẹp. |
| “Một exception không expiry là bình thường khi hotfix.” | TTL/owner/approval/auto-revoke bắt buộc theo governance. |
| “CI bot có quyền sign, approve, deploy, sửa policy là tiện và an toàn.” | Tự-phê-duyệt tăng blast radius, cần separation of duties. |
| “Không cho direct Internet egress thì image chắc trusted.” | Node cached images, mirrors và host runtime paths còn tồn tại. |
| “Chỉ cần chặn image `latest`.” | Các tags khác cũng mutable. |
| “Một namespace không match policy binding là an toàn.” | Có thể là policy coverage gap; cần baseline. |
| “Policy manifest đã được commit tức đang enforce.” | Kiểm binding, live status, actions, namespace selectors và tests. |
| “Nếu registry 503 thì cứ cho unverified hotfix chạy.” | Production cần fail-closed/approved break-glass với evidence. |
| “Đã ký main app thì init/native/debug không cần ký.” | Mọi executable image là một mắt xích trust. |
| “Bảo mật image thay thế seccomp/RBAC/NetworkPolicy.” | Supply chain và runtime controls bổ sung nhau. |

## 41. Câu hỏi ôn tập và đáp án định hướng

### 41.1. Image reference, registry và digest

1. **Registry, repository và tag khác nhau thế nào?** Registry là server/host; repository là path artifact; tag là alias mutable.
2. **Digest dùng để làm gì?** Định danh bất biến cho manifest/index bytes đã hash.
3. **Digest có chứng minh image không có CVE không?** Không; cần scan và risk policy.
4. **Tag `stable` có thể bị thay không?** Có nếu registry/quyền cho phép.
5. **Image `nginx` mặc định lấy từ đâu trong Kubernetes?** Thường resolve qua default Docker Hub registry/library theo convention.
6. **Reference chứa cả tag và digest thì Kubernetes dùng gì để pull?** Digest.
7. **`imagePullPolicy: Always` có làm tag immutable không?** Không.
8. **`IfNotPresent` có giải quyết tag race không?** Không; cache khác node/thời điểm.
9. **`Never` có là security gate không?** Không, chỉ yêu cầu dùng local image.
10. **AlwaysPullImages admission có chức năng gì?** Ép pull policy Always, hỗ trợ auth trong cached-private-image multi-tenancy.
11. **Registry allowlist kiểu startsWith có lỗi gì?** Host spoof/suffix matching không chính xác.
12. **`registry.corp.example.evil.invalid` có là registry corp không?** Không.
13. **Tại sao phải so repository theo path segment?** Tránh `payments-extra` match `payments`.
14. **Digest có 4 ký tự SHA-256 có hợp lệ không?** Không, sha256 digest chuẩn dùng full 64 hex.
15. **Một đúng dạng `@sha256` nhưng chưa approved được deploy prod không?** Không.
16. **OCI index và manifest child khác nhau thế nào?** Index liệt kê platform manifests; child chứa config/layer descriptors.
17. **Signed amd64 child có tự xác minh signed index không?** Không, subject digests khác.
18. **Scan amd64 PASS có kết luận arm64 PASS không?** Không.
19. **Copy image sang registry khác luôn giữ digest không?** Không nếu manifest/index bytes thay.
20. **Internal mirror có chứng minh upstream source được approve không?** Không.

### 41.2. Signature, provenance và release approvals

21. **Key-based Cosign verification cần gì?** Trusted public key/KMS root và exact image subject digest.
22. **Keyless verification phải ràng buộc gì?** Trusted OIDC issuer và certificate identity, cùng subject/chain.
23. **Signature PASS có nghĩa image được phép cho mọi namespace không?** Không.
24. **Sigstore provenance attestation cần so gì?** Subject digest, trusted builder/CI identity, source commit/workflow/materials.
25. **SBOM là bản quét CVE không?** Không; SBOM là component inventory, scanner đánh giá vulnerabilities.
26. **VEX not_affected có đủ để bỏ mọi alert không?** Không, cần validity/justification/scope.
27. **CVE mới cho digest cũ ảnh hưởng policy thế nào?** Re-evaluate/revoke/mitigate và xử lý running workloads.
28. **Vì sao tách signer khỏi release approver?** Ngăn self-authorization/credential compromise lan rộng.
29. **Signed release catalog cần fields nào?** Namespace/repo/digest/signature/provenance/scan/approver/time/expiry.
30. **Rollback nên theo tag `previous` hay exact digest?** Exact approved non-revoked digest.
31. **ValidatingAdmissionPolicy dùng ngôn ngữ gì?** CEL cho rules trên API request data.
32. **CEL regex kiểm host/digest có tự verify Cosign không?** Không.
33. **ValidatingAdmissionPolicy không có Binding thì có tác dụng không?** Không.
34. **`Deny` khác `Warn/Audit` thế nào?** Deny từ chối; Warn/Audit không block request.
35. **Kyverno `verifyImages` thường kiểm gì?** Image signatures/attestations, digest requirements theo config/version.
36. **Policy chỉ kiểm `spec.containers` bỏ qua gì?** Init/native sidecars và ephemeral containers.
37. **Ephemeral container thêm qua API nào?** `pods/ephemeralcontainers` subresource UPDATE.
38. **Pod chính đã admit trước đó có nghĩa ephemeral image tự approved không?** Không, debug addition phải được verify.
39. **Mutating webhook inject sidecar có cần kiểm image sau mutation không?** Có.
40. **PSA Restricted có xác minh registry/signer không?** Không, đó là policy khác.
41. **CI template lint có đủ để chặn Operator-created Pods không?** Không, cần admission Pod.
42. **Ai có thể biến namespace selector thành bypass?** Chủ thể được sửa security-sensitive Namespace labels.
43. **`ImagePullBackOff` là image policy admission denial chắc chắn không?** Không, thường là pull/runtime error.
44. **Một Pod admission ALLOW có chắc node pull thành công không?** Không, registry/TLS/auth/GC có thể lỗi.
45. **Runtime imageID luôn giống y hệt OCI index digest không?** Không, CRI có nhiều identity formats.
46. **Approval bị revoke có tự kill running Pods không?** Không, cần runtime monitoring/remediation.
47. **Chữ ký bị missing sau registry copy gợi ý kiểm gì?** OCI referrers/signature attachments/copy semantics.
48. **Verifier outage có nên fail-open production image mới không?** Không mặc định; cần fail-closed/approved exception và HA.
49. **Signature cache TTL có rủi ro gì?** Stale verification sau revocation/policy change.
50. **Break-glass cần ràng buộc nào?** Exact repo/digest, workload/namespace, approval, TTL, compensating controls/audit.
51. **Image registry credentials có là release approval không?** Không, chỉ xác thực pull.
52. **Một image được scan trước build promotion có thể bị đổi digest khi copy không?** Có, phải verify destination digest.
53. **Một runtime mirror đúng hostname nội bộ có chứng minh artifact trusted không?** Không.
54. **Image `:stable@sha256:A` có phù hợp policy pin digest không?** Theo runtime A được chọn; lint có thể forbid thêm tag để tránh nhầm.
55. **Có cần kiểm signer và source commit cùng nhau không?** Có theo provenance policy.
56. **Quyền `patch namespaces` có thể ảnh hưởng image policy không?** Có, nếu Namespace labels dùng làm selectors.
57. **Một webhook chỉ match Pod CREATE có thể bỏ sót gì?** Ephemeral UPDATE và một số runtime/subresource changes.
58. **Điều gì phải chứng minh khi rollback image?** Previous digest còn approved, chưa revoke, tương thích và runtime đúng.
59. **Để khẳng định triển khai image đúng cần những evidence nào?** Signed release record, PodSpec digest, admission result, runtime imageID/platform, timestamps.
60. **Nguyên tắc lớn nhất của bài?** Chỉ deploy exact approved digest từ nguồn/repo phù hợp, kiểm trust ở CI và admission, rồi chứng minh runtime thực chạy artifact đó.

## 42. Nguồn tham khảo, sơ đồ tổng hợp và kết luận

### 42.1. Kubernetes và policy admission

Các nguồn sau là tài liệu để kiểm behavior **theo phiên bản Kubernetes, policy engine và container runtime thực tế**. Những manifests chứa `<PLACEHOLDER>` trong bài mang tính giáo dục, không được dùng trực tiếp ở production.

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tag/digest syntax, `imagePullPolicy`, cache, pull failure và recommendations.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — `AlwaysPullImages`, `ImagePolicyWebhook`, ordering và admission behavior.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL rules, Binding, `Deny/Warn/Audit` và failurePolicy.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhook match rules, mutating/validating, subresources, failure modes và side effects.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — scope và rights sửa policy/Pod/subresources.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — `pods/ephemeralcontainers`, image và debug path.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — native sidecars trong `initContainers`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — PSS policy bổ sung, không thay image trust.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod identities/TokenRequest context.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — bảo vệ credentials dùng cho registry và workloads.
- [Kubernetes — Kubernetes Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit events, subresources và policy evidence.

### 42.2. OCI image, registry và artifacts

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest, image index, descriptor, digests và layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry APIs, manifests, authentication và reference semantics.
- [OCI Artifacts/Referrers](https://github.com/opencontainers/distribution-spec/blob/main/spec.md) — cách quản lý artifacts gắn với image subjects ở các registry hỗ trợ.
- [Docker — Pull by digest](https://docs.docker.com/reference/cli/docker/image/pull/) — image tags/digests và pull semantics.
- [Docker — Content trust overview](https://docs.docker.com/engine/security/trust/) — phân biệt các kỹ thuật image-signing/trust historical; kiểm tình trạng hiện hành trước sử dụng.
- [ORAS Project](https://oras.land/docs/) — OCI artifacts và thao tác registry theo version.
- [Google go-containerregistry](https://github.com/google/go-containerregistry) — tooling `crane`/image reference parsing; chỉ dùng releases đã verify.

### 42.3. Signatures, provenance và supply chain

- [Sigstore — Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) — keys, keyless certificate identity/issuer, claims, verification outputs và attestations.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/overview/) — signing/verifying OCI images.
- [Sigstore — Fulcio](https://docs.sigstore.dev/certificate_authority/overview/) — identity-based certificates/trust.
- [Sigstore — Rekor](https://docs.sigstore.dev/logging/overview/) — transparency logging.
- [SLSA Specification](https://slsa.dev/spec/) — build provenance and supply-chain levels.
- [CISA — SBOM](https://www.cisa.gov/sbom) — SBOM inventory và guidance.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — container security from image to runtime.

### 42.4. Policy engines và examples

- [Kyverno — Restrict Image Registries](https://kyverno.io/policies/best-practices/restrict-image-registries/restrict-image-registries/) — official sample registry policy; cần customize cho hệ thống.
- [Kyverno — Allowed Image Repositories](https://kyverno.io/policies/other/allowed-image-repos/allowed-image-repos/) — giới hạn repository cho container types.
- [Kyverno — Image Verification](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/) — signature, attestations, digest mutation/verification theo policy version.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/) — constraint templates, admission checks và governance.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/) — policy language/testing theo input data.
- [Kubernetes — Dry Run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) — server-side dry-run semantics; không là thay thế toàn bộ admission/reliability test.

**Cách dùng tài liệu:** Ghi Kubernetes minor version, registry/server products, CRI/CNI, Kyverno/Gatekeeper/Cosign versions. Một example từ version khác có thể thiếu schema fields, không match subresources hoặc có caching khác. Quy tắc production cần được test trong CI và trên một sandbox đúng control-plane stack.

### 42.5. Bản đồ quyết định cuối cùng

```mermaid
flowchart TD
    REF["Requested image reference"] --> PARSE["Parse canonical registry, repository, tag/digest"]
    PARSE --> REG{"Host and repo allowed for namespace?"}
    REG -->|"No"| DENY["DENY with specific reason"]
    REG -->|"Yes"| HASH{"Exact sha256 digest present?"}
    HASH -->|"No"| DENY
    HASH -->|"Yes"| CAT{"Digest approved and not revoked/expired?"}
    CAT -->|"No"| DENY
    CAT -->|"Yes"| SIG{"Trusted signer, subject, provenance verified?"}
    SIG -->|"No or unknown"| DENY
    SIG -->|"Yes"| SCAN{"SBOM/CVE/platform scan + release gate pass?"}
    SCAN -->|"No"| DENY
    SCAN -->|"Yes"| COVER{"All init/app/sidecar/ephemeral images pass?"}
    COVER -->|"No"| DENY
    COVER -->|"Yes"| ADMIT["ALLOW Pod/ephemeral update"]
    ADMIT --> RUN["CRI pull approved digest"]
    RUN --> OBS["Verify imageID/platform and monitor drift"]
    OBS --> Q{"Still approved after revocation changes?"}
    Q -->|"No"| IR["Contain/patch/redeploy by approved IR"]
    Q -->|"Yes"| MON["Continuous inventory and periodic re-evaluation"]
```

Sơ đồ là **quy trình quyết định logic**, không có nghĩa Kubernetes có sẵn một controller đáp ứng mọi bước. Mỗi predicate phải được cài bằng tools đáng tin và có enforcement test.

### 42.6. Sáu nguyên tắc ghi nhớ

**Một — Registry được phép chưa chứng minh image được phép.** Registry host chỉ là điểm phân phối, có thể chứa nhiều repositories và artifacts chưa review. Hãy kiểm hostname/repository chính xác, bảo vệ quyền push/retag, không dùng so prefix dễ bypass.

**Hai — Digest là danh tính artifact, không là bản chứng nhận an toàn.** Một SHA-256 xác định manifest/index bytes; còn cần signed identity/provenance, CVE/SBOM, approvals theo environment và lifecycle revocation. Với multi-arch, kiểm index và per-platform coverage.

**Ba — Mọi quyết định phải gắn cùng một digest.** Source commit, build output, scan, signature, attestation, promotion, manifest deployment và runtime inventory cần trace về exact immutable digest; đừng scan tag A rồi deploy tag đã chuyển sang B.

**Bốn — Kubernetes admission phải bao mọi đường thêm image.** Đừng chỉ lint Git manifest hoặc `spec.containers`. Kiểm init/native/app/injected sidecars, ephemeral containers qua `pods/ephemeralcontainers` UPDATE, và scope Binding/namespace selectors. CEL format validation khác cryptographic verification.

**Năm — Vận hành fail-closed có thiết kế, không phải gạt công tắc vô điều kiện.** Protect HA/verifier cache/registry retention/CRI pull paths và system bootstrap; emergency exception chỉ cho exact repo/digest/workload, có second approval, TTL, compensating controls và audit.

**Sáu — Admission ALLOW chưa là kết thúc.** Kubelet có thể pull fail; runtime imageID có thể có semantics khác OCI index; CVE mới hoặc signer compromise có thể revoke artifact đang chạy. Cần runtime evidence, alerts, rollback digest và incident response.

### 42.7. Kết luận

**Chính sách kiểm tra image, registry và digest được phép là một chuỗi quyết định liên tục từ nguồn code tới container đang chạy, không chỉ một regex hay một danh sách hostname.** Một triển khai đáng tin phải chứng minh rằng **mọi executable image** (regular init, native sidecar, app container, ephemeral debug) thuộc repository đúng quyền sở hữu, có digest bất biến, được ký/xác minh bởi trust identity phù hợp, được quét/đánh giá và phê duyệt trong môi trường tương ứng.

Đối với **DEVSECOPS_CONTAINER_SECURITY**, security controls nên kết hợp: **source/build provenance → immutable OCI digest → registry/repository rights → SBOM/CVE/attestations → signed release approval → Kubernetes admission deny-by-default → kubelet/CRI pull đúng artifact → runtime imageID verification → continuous revocation/drift monitoring và incident response**.

**Câu hỏi chốt:** *“Pod này đang chạy đúng bản image nào, vì sao bản đó được phép ở namespace này, ai đã phê duyệt, và tôi có bằng chứng gì từ CI, registry, admission đến runtime để chứng minh?”*
