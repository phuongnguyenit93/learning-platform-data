# Truy vết image digest, provenance và lịch sử triển khai

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Ứng phó sự cố  
> **Chủ đề trực tiếp:** Truy vết image digest, provenance và lịch sử triển khai (*deployment history*) để điều tra, khoanh vùng, khôi phục và chứng minh trạng thái bảo mật của workload container/Kubernetes.  
> **Phạm vi:** Từ mã nguồn, build, SBOM, chữ ký, registry, release đến container thực tế; bảo toàn chứng cứ, phân biệt điều biết chắc với điều chỉ suy đoán; áp dụng cả Docker, Kubernetes và dịch vụ container managed.

## 1. Mục tiêu học tập và sự cố dẫn nhập

Sau bài học, người học có thể:

1. Phân biệt **image reference**, tag, OCI image index digest, image manifest digest, image config digest, image layer digest và imageID do container runtime báo.
2. Giải thích chính xác tại sao cùng một release đa kiến trúc có thể có **digest index khác digest manifest trên node**, nhưng một tag có thể bị thay đổi mà không làm thay đổi digest cũ.
3. Tạo sơ đồ chứng cứ: **source commit → build run/builder → provenance/attestation → OCI artifact digest → registry event → deploy/revision → Pod UID/container ID/imageID → hành vi runtime**.
4. Kiểm chữ ký/provenance theo **trust policy** (key, certificate identity, issuer, builder/source/subject) thay vì coi “có attestation” là đáng tin.
5. Dùng Kubernetes API ở chế độ **chỉ đọc** để kiểm image trong PodSpec và status cho regular/init/sidecar/ephemeral containers; đi ngược ownerReferences tới Deployment, Job/CronJob.
6. Hiểu vì sao `kubectl rollout history`, Helm history và Git history là các nguồn hữu ích nhưng **không tự là ledger pháp chứng đầy đủ**, nhất là khi lịch sử bị giới hạn/xóa.
7. Xây timeline có căn cứ của deploy, tag updates, image pulls, container starts, admission decisions và security events; quản lý clock skew, gaps và bằng chứng mâu thuẫn.
8. Triển khai runbook xác định phạm vi ảnh hưởng, **bảo tồn chứng cứ trước khi thay đổi**, containment đúng quyền, rebuild/redeploy/rollback theo digest đã duyệt.
9. Thực hành các lab **offline hoặc chỉ đọc** với JSON/`jq`, Docker metadata, Kubernetes, OCI manifest mẫu và quy trình xác minh chữ ký không cần tài khoản có quyền ghi.
10. Báo cáo kết quả theo mức **VERIFIED / PARTIAL / AMBIGUOUS / UNKNOWN / CONFLICT**, gắn từng kết luận với evidence source, thời gian và người chịu trách nhiệm.

**Tình huống:** lúc 09:05 UTC, SOC nhận được cảnh báo một container của ứng dụng `billing-api` gọi shell và kết nối ra một đích ngoài baseline. CI báo image tag `release-7` đã quét và ký; một người lập tức kiểm registry và thấy tag đó hiện trỏ tới digest mới đã vá. Kubernetes Deployment cũng đang ở revision mới vì nhóm SRE đã rollout lúc 09:10. Tuy nhiên cảnh báo bắt nguồn từ Pod cũ đã bị xóa lúc 09:08; một sidecar trong Pod đó có image riêng; deployment record từ 08:50 dùng OCI index digest khác imageID của container trên node.

Nếu chỉ nhìn **tag hiện tại**, **Pod hiện tại** hoặc **chữ ký của image ứng dụng chính**, nhóm sẽ trả lời sai ba câu quan trọng:

- Chính xác **container instance nào** đã gây sự kiện?
- Nó chạy **artifact nào tại thời điểm đó**, và artifact có được build/phát hành bởi nguồn đáng tin không?
- **Ai triển khai**, ai duyệt, và liệu các instance khác vẫn đang chạy digest ảnh hưởng không?

**Nguyên tắc của chương Ứng phó sự cố:** bảo toàn dữ liệu gốc, truy vết từ các định danh bất biến và mốc thời gian, không sửa lịch sử để khớp giả thuyết. Image digest cho biết **định danh nội dung**; provenance và chữ ký giúp đánh giá **nguồn/chuỗi xây dựng**; deployment history và runtime state cho biết **artifact có thực sự được chạy hay không**. Ba lớp phải được kiểm riêng rồi mới kết luận.

## 2. Chuẩn bị mô hình điều tra và phạm vi tin cậy

### 2.1. Các tài sản cần bảo vệ

| Tài sản | Bằng chứng cần truy | Rủi ro |
|---|---|---|
| Source repository | Commit SHA, PR, branch/tag protection, signer/reviewer | Mã độc đi vào source hoặc mã thay sau review |
| Build system | Workflow/run ID, builder identity, inputs, permissions, logs | CI runner/workflow bị chiếm, secret bị lộ, build không tái lập |
| OCI artifact | Index/manifest/config/layers, registry repository và digest | Tag bị ghi đè, registry push trái phép, artifact không được duyệt |
| Provenance/attestation | Subject digest, builder, materials, invocation/metadata | Provenance giả, chưa xác minh, builder không tin cậy |
| Signing trust | Key/certificate/issuer/identity, trust roots và rotation | Chữ ký hợp lệ nhưng signer bị lộ hoặc không thuộc chính sách |
| Deployment | GitOps application, Helm release, Deployment/ReplicaSet/Job UID, revision | Console/kubectl hotfix, rollback, drift so với Git |
| Runtime container | Pod UID, full CRI container ID, imageID và startup window | Pod đã xóa, name reuse, container restart, imageID khác kỳ vọng |
| Workload privilege/data | SecurityContext, ServiceAccount, IAM, network/storage | Hậu quả dù image có chữ ký |
| Incident evidence | Time-aligned logs, audit, registry events, detection alerts | Không thể chứng minh timeline hoặc xác định phạm vi ảnh hưởng |

### 2.2. Điều được phép và không được phép trong bài thực hành

**Được phép** trong môi trường lab có ủy quyền:

- Đọc metadata manifest, Pod, controller, rollout history, Kubernetes Events và audit logs nếu được cấp quyền.
- Đọc registry metadata/provenance/chữ ký của một image lab hoặc artifact công khai đã được phê duyệt.
- Dùng `jq`, Docker inspect, OCIspec JSON mẫu và các test offline để kiểm suy luận.
- Kiểm server-side dry-run nếu cần xem policy mà **không tạo/sửa Pod**, sau khi đã xác minh cluster/context.
- Xây timeline và báo cáo sự cố từ dữ liệu giả lập, không có token thật.

**Không được tự ý**:

- Pull/run image nghi bị xâm nhập để “xem nó làm gì” trên workstation/cluster production.
- Đăng nhập registry bằng token admin, thay tag, xóa image, xóa Pod/Job hoặc sửa GitOps release trong lúc chỉ điều tra.
- Truy cập containerd/CRI socket, host filesystem hoặc process trên node nếu không có quyền và runbook chuyên biệt.
- Dùng `kubectl exec` vào workload nghi đã bị chiếm hoặc cài debug agent có quyền rộng mà chưa được incident commander phê duyệt.
- Tắt admission/signature verification hoặc chuyển policy sang Audit chỉ để một bản triển khai lỗi chạy được.
- Ghi Secret values, OIDC tokens, private signing keys hoặc dữ liệu khách hàng vào log bài lab.

Bài này **chỉ soạn hướng dẫn**; các lệnh ví dụ không được thực thi trong quá trình viết tài liệu. Trong sự cố thực, ưu tiên **an toàn hệ thống và containment đang diễn ra** theo incident commander, đồng thời bảo toàn chứng cứ trong khả năng cho phép.

## 3. Bản đồ xuyên suốt: từ source đến runtime và hậu quả

```mermaid
flowchart TD
    SRC["Source commit / PR"] --> BUILDER["Build workflow + builder identity"]
    BUILDER --> PROV["Provenance / attestations"]
    BUILDER --> ART["OCI index / manifest digest"]
    ART --> REG["Registry push / tag mapping / audit"]
    PROV --> TRUST["Signer/issuer/subject/builder verification"]
    ART --> TRUST
    REG --> DEP["CI/CD + GitOps/Helm release"]
    DEP --> API["Kubernetes controller / service revision"]
    API --> POD["Pod UID + container lifecycle / CRI"]
    POD --> IMG["Runtime imageID per container"]
    IMG --> EVT["Process/network/runtime event"]
    EVT --> CORR["Timeline + impact + ownership"]
    TRUST --> CORR
    DEP --> CORR
    CORR --> RESP["Contain / recover / verify / learn"]
```

Sơ đồ thể hiện **chuỗi chứng cứ cần nối**, không phải cam kết mỗi sản phẩm tạo đúng cùng loại artifact. Cloud Run, ECS Fargate, Kubernetes và môi trường Docker độc lập có API triển khai khác nhau; nhưng tư duy **artifact identity + provenance + deploy intent + runtime truth + time** áp dụng cho tất cả.

### 3.1. Ba câu hỏi tương ứng ba nguồn sự thật

| Câu hỏi | Nguồn ưu tiên | Không nên lấy thay |
|---|---|---|
| “Artifact này là gì?” | OCI digest kèm media type và registry manifest/index bytes | Tag hiện tại hoặc image name |
| “Artifact được tạo/duyệt bởi ai, theo quy trình nào?” | Provenance + signature verification + CI/build/audit records | Chỉ có digest hoặc tên builder trong text JSON |
| “Artifact nào đã chạy trên Pod lúc cảnh báo?” | Historical Pod/CRI container ID + raw imageID + time window | Deployment template/registry tag hiện tại |

### 3.2. Không nhập ba khái niệm identity

- **Content identity:** digest mật mã của bytes thuộc object OCI; không gắn sẵn khái niệm “đã được duyệt”.
- **Build identity:** ai/what tạo artifact, commit/materials, workflow và trust policy; phải có liên kết cryptographic/controlled tới subject digest.
- **Execution identity:** container instance, Pod UID, node, workload identity, imageID và khoảng thời gian hoạt động.

Một ứng dụng được build bởi pipeline đáng tin vẫn có thể có lỗi RCE; một image không có provenance không mặc nhiên là malware; một digest đúng policy vẫn có thể được chạy với quyền `privileged` hoặc IAM quá rộng.

## 4. OCI image digest: chính xác đang băm đối tượng nào?

### 4.1. Các tầng của một OCI image

```mermaid
flowchart TD
    IDX["OCI Image Index: digest I"] --> AMD["Manifest linux/amd64: digest M1"]
    IDX --> ARM["Manifest linux/arm64: digest M2"]
    AMD --> C1["Image config: digest C1"]
    AMD --> L1["Filesystem layer(s): digests L1..."]
    ARM --> C2["Image config: digest C2"]
    ARM --> L2["Filesystem layer(s): digests L2..."]
```

Với image đa kiến trúc, một release có thể tham chiếu **index digest** I, trong khi container runtime trên node amd64 tải **manifest digest** M1 thuộc index. Config digest C1 mô tả image metadata (entrypoint, env, rootfs diffIDs, history...) và khác với manifest/index. Mỗi digest là SHA-256 của **bytes đối tượng tương ứng**, không phải một mã tùy ý trao đổi được.

### 4.2. Những loại định danh cần ghi riêng

| Giá trị | Ví dụ khái niệm | Kết luận hợp lệ |
|---|---|---|
| Image tag | `repo.example/api:stable` | Tên tham chiếu có thể đổi |
| Repo + index digest | `repo.example/api@sha256:<index>` | Pin một index có các platform manifests |
| Per-platform manifest digest | `sha256:<manifest>` | Pin manifest cho architecture/os nhất định |
| Config digest | `sha256:<config>` | Định danh cấu hình image, không phải manifest |
| Layer digest | `sha256:<layer>` | Định danh blob của một layer, không phải toàn image |
| Container runtime `imageID` | `repo@sha256:...` hoặc runtime-specific format | Runtime báo identity theo engine/version |
| Runtime container ID | `containerd://<id>` | Định danh một container instance, **không phải image digest** |
| Kubernetes Pod UID | UID Kubernetes object | Định danh Pod lifetime, **không phải container** |

Các placeholder `<index>`, `<manifest>` không phải digest 64 ký tự hex; tài liệu mô tả logic, không dùng chúng để pull/deploy thực.

### 4.3. Digest không tự xác thực publisher

Một attacker có thể tạo image độc hại và tính SHA-256 hợp lệ cho nó. Digest cung cấp **tính toàn vẹn/định danh theo content**, chứ không trả lời người build, người ký, bảo mật source hay quy trình phê duyệt. Cần verification của trusted signature/attestation và chính sách release.

### 4.4. Dùng “digest mismatch” đúng kỹ thuật

Tình huống:

```text
CI release: repo.example/api@sha256:INDEX-APPROVED
Pod spec:  repo.example/api@sha256:INDEX-APPROVED
Runtime:   repo.example/api@sha256:MANIFEST-AMD64
Registry:  INDEX-APPROVED → MANIFEST-AMD64 (linux/amd64)
```

Đây **có thể** là mapping hợp lệ nếu bytes/membership được xác thực. Ngược lại, nếu runtime digest không thuộc index đã phê duyệt và không có metadata chuyển đổi hợp lệ, đó là **sai lệch cần điều tra**, chưa lập tức chứng minh attacker đã khai thác.

**Nhãn nguyên tắc:** lưu `declaredDigest`, `runtimeImageIDRaw`, `digestType`, `platform`, `membershipVerificationResult` và source cùng timestamp. Không chuẩn hóa bằng cách xóa mọi prefix rồi so hai chuỗi SHA-256 bất kỳ.

## 5. Tag mutable, repository và registry history

### 5.1. Vì sao tag không đủ cho pháp chứng?

```text
08:50  repo/app:prod → sha256:A
09:00  Pod UID=P1 được tạo; container CID=C1 dùng imageID=A
09:10  repo/app:prod → sha256:B
09:20  Pod UID=P2 được tạo; container CID=C2 dùng imageID=B
10:00  Analyst tra repo/app:prod → B
```

Tra tag lúc 10:00 không chứng minh P1 chạy B; P1 có thể chạy A ngay cả khi P1 đã bị xóa khỏi Kubernetes API. Hơn nữa, tag mutation/pull policy/node cache có thể khiến **hai Pods cùng khai báo tag** chạy hai digests khác nhau trong một số kịch bản. Phải đọc **runtime truth của từng container tại thời điểm đó**.

### 5.2. Những nguồn có thể giúp dựng lịch sử tag

- Registry audit logs: push, tag/manifest reference update, delete/retention, principal và timestamp theo khả năng provider.
- CI/CD job logs: artifact digest được xuất sau build/push, signer/attestation record, release approval.
- GitOps/Helm release values: image reference và commit/config snapshot theo revision.
- Kubelet/CRI image pull records, Pod status imageID và container lifecycle snapshots.
- Registry manifest API/OCI artifact metadata đã lưu/historical backup.
- Cloud image repository events và access logs nếu sản phẩm hỗ trợ.

**Không đảm bảo registry lưu tất cả lịch sử tag** hoặc manifest đã xóa. Registry retention, GC, IAM audit settings và log TTL phải được xác định **trước sự cố**.

### 5.3. Các giới hạn của “tag immutable”

Một registry có cấu hình bảo vệ tag khỏi overwrite có thể giảm rủi ro retag, nhưng vẫn cần:

1. Review ai có quyền xóa tag/repo/artifact, thay registry policy hoặc vô hiệu immutability.
2. Pin digest trong release và lưu release metadata.
3. Có signature/provenance verification độc lập với registry location.
4. Giữ audit/retention và alert khi tag/permission change.
5. Kiểm **runtime imageID**, không chỉ policy trạng thái registry.

Một tag immutable **không phải bằng chứng image sạch CVE**, và có thể bị gỡ/ghi đè bởi tài khoản quyền cao trong một số mô hình quản trị.

## 6. Provenance: artifact được tạo ra từ đâu và bởi ai?

### 6.1. Thuật ngữ cần dùng đúng

**Build provenance** là tập thông tin có cấu trúc mô tả **subject artifact**, **builder/build system**, **source/materials**, **build process/invocation** và metadata liên quan. SLSA cung cấp mô hình và các cấp độ bảo đảm để đánh giá provenance và giảm rủi ro chuỗi cung ứng.

**Attestation** là một phát biểu có chủ thể (*subject*) và predicate được định nghĩa; có thể đóng gói theo in-toto/DSSE hoặc dạng công cụ hỗ trợ. **Signature** xác minh tính toàn vẹn và identity theo trust model; có attestation file nhưng **chưa verify** thì chưa có assurance.

**SBOM** liệt kê thành phần/phụ thuộc của artifact (độ đầy đủ phụ thuộc công cụ và giai đoạn build); SBOM **không tự là provenance**, và provenance **không tự thay SBOM/vulnerability scan**.

### 6.2. Đọc một provenance statement cần hỏi gì?

| Trường/khái niệm | Câu hỏi điều tra |
|---|---|
| Subject name/digest | Chính xác artifact nào được attestation nói tới? Index/manifest nào? |
| Predicate type/schema | Đây là SLSA provenance, SBOM, vulnerability scan hay statement tùy biến? |
| Builder ID | Builder có nằm trong trust policy của tổ chức không? |
| Build type | Workflow/process thực thi có được kiểm soát không? |
| Materials/source | Commit/source repo nào, có pinned source digest không? |
| Invocation parameters | Inputs/flags/environment nào được phép? Có rò secret không? |
| Build start/end | Phù hợp timeline CI, push và release không? |
| Signer identity | OIDC principal/certificate subject/key nào ký attestation? |
| Signature bundle/transparency | Chứng cứ xác minh theo phương pháp/version được chấp nhận? |
| Policy verdict | Điều kiện signer/build/source/subject đã được so và PASS ở thời điểm release? |

### 6.3. Statement minh họa (không phải bản có chữ ký)

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/payments/api",
      "digest": {
        "sha256": "<artifact-digest>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/build-types/container-v1",
      "externalParameters": {
        "sourceRef": "refs/tags/v3.1.0"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://example.invalid/team/payments-api",
          "digest": {
            "gitCommit": "<full-commit-id>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://example.invalid/approved-ci/builder"
      },
      "metadata": {
        "invocationId": "build-run-12345"
      }
    }
  }
}
```

**Lưu ý:** ví dụ là cấu trúc minh họa, chưa có chữ ký hoặc DSSE envelope và placeholders không thể dùng để xác minh. SLSA predicate schema có phiên bản; không suy ra cách serialize mọi tool từ một ví dụ. Một CI job bị xâm nhập có thể tạo statement mô tả nó theo ý attacker; **trust phải bắt nguồn từ builder/signature/materials policy**, không phải văn bản JSON tự khai.

### 6.4. Trust boundary của provenance

Một attestation có signature đúng kỹ thuật nhưng signer identity không thuộc tập tin cậy **phải FAIL policy**. Một statement có subject digest không khớp artifact đang điều tra cũng **không dùng được**. Một build được ký bởi CI đúng nhưng dùng source ref không được bảo vệ/commit chưa được review vẫn có thể vi phạm release governance.

**Yêu cầu tối thiểu:** verify signature/attestation + subject digest + builder/source identity + policy conditions, sau đó mới ghi `PROVENANCE_VERIFIED` trong incident report.

## 7. Chữ ký, Sigstore/cosign và quyết định tin cậy

### 7.1. Mô hình ký với khóa và không khóa lâu dài

- **Key-based:** tổ chức quản public/private signing keys, bảo vệ private key trong KMS/HSM/CI, có rotation/revocation; verifier phải có public key tin cậy đúng môi trường.
- **Keyless/OIDC:** CI/workload identity có thể ký với chứng chỉ ngắn hạn ràng buộc danh tính OIDC issuer/subject, tùy sản phẩm Sigstore/Fulcio và transparency/bundle verification.
- **Registry-attached signature/attestation:** artifact chữ ký có thể được lưu dưới dạng OCI artifacts/related references theo công cụ/registry support; không suy từ tên tag hoặc sự hiện diện artifact rằng nó hợp lệ.
- **Policy engine:** có thể xác minh trong CI, admission, deploy gate hoặc registry; mỗi phương thức có phạm vi và version compatibility riêng.

**Không gửi private keys vào Dockerfile, Kubernetes Secret mẫu hoặc logs**, không truyền `--insecure-ignore-tlog` hoặc bỏ certificate identity checks chỉ để “qua” validation production.

### 7.2. Lệnh tham khảo chỉ xác minh (không ký/đẩy image)

Chỉ dùng với **artifact bạn được phép truy cập**, máy có `cosign` phiên bản đã pin và **public key** đã được cấp bằng kênh tin cậy:

```bash
# Có thể cần network read-only tới registry. KHÔNG ký hay sửa artifact.
cosign version

# Thay bằng digest 64 ký tự thực và đường dẫn public-key được phê duyệt.
cosign verify \
  --key ./trusted-public-key.pem \
  registry.example.invalid/team/api@sha256:<64-hex-digest>
```

Trong mô hình keyless, phải pin rõ identity và issuer:

```bash
# Đường dẫn certificate identity/issuer là placeholders; cấu hình thực
# phải khớp CI được tổ chức tin cậy.
cosign verify \
  --certificate-identity 'https://example.invalid/approved-workflow' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  registry.example.invalid/team/api@sha256:<64-hex-digest>
```

**Cảnh báo về version/identity:** cách biểu diễn certificate identity của từng CI (ví dụ GitHub Actions workflow identity) và flags của cosign có thể thay đổi theo release; ví dụ `example.invalid` không phải một identity thực để dùng production. Pin CLI, docs và điều kiện trust, không copy nguyên placeholder. Chạy `cosign verify` có thể truy cập registry/transparency log qua mạng; nếu không được phép, xem bài offline thay vì cố truy cập private registry.

### 7.3. Verify attestation không dừng ở “signature valid”

Một workflow có thể dùng `cosign verify-attestation` hoặc công cụ/engine tương ứng để kiểm DSSE/SLSA provenance. CLI flags/định dạng output thay đổi theo version, nên cần kiểm tài liệu đang cài trước khi soạn lệnh production. Khi đã xác minh envelope/signature, **vẫn phải**:

1. Parse subject digest của statement.
2. So digest đó với artifact/release **đúng cấp index/manifest**.
3. Verify predicate type/schema và builder identity được trust.
4. Verify source repository/commit, build workflow/run và materials theo release policy.
5. Kiểm thời điểm ký/attestation, signer trust changes, revocation hoặc key compromise window.
6. Lưu **verification policy version, key/cert identity, result, time và evidence ref**.

Một chữ ký có thể chứng minh artifact được một signer cụ thể ký, **không chứng minh mọi dependency an toàn hay workload không bị RCE sau deploy**.

## 8. Từ Kubernetes PodSpec tới image thực: hai lớp phải lưu

### 8.1. PodSpec là “yêu cầu”, Pod status là một quan sát runtime

```yaml
# Pod fragment: image intent
spec:
  containers:
    - name: api
      image: registry.example.invalid/payments/api:release-7
    - name: proxy
      image: registry.example.invalid/platform/proxy@sha256:<approved-digest>
  initContainers:
    - name: init-schema
      image: registry.example.invalid/payments/migrate@sha256:<approved-digest>
```

```json
{
  "metadata": {
    "uid": "pod-uid-placeholder",
    "name": "payments-api-abc"
  },
  "status": {
    "containerStatuses": [
      {
        "name": "api",
        "containerID": "containerd://CID-API",
        "image": "registry.example.invalid/payments/api:release-7",
        "imageID": "registry.example.invalid/payments/api@sha256:<api-imageid-digest>",
        "restartCount": 0
      },
      {
        "name": "proxy",
        "containerID": "containerd://CID-PROXY",
        "imageID": "registry.example.invalid/platform/proxy@sha256:<proxy-imageid-digest>",
        "restartCount": 1
      }
    ],
    "initContainerStatuses": [
      {
        "name": "init-schema",
        "containerID": "containerd://CID-INIT",
        "imageID": "registry.example.invalid/payments/migrate@sha256:<init-imageid-digest>",
        "restartCount": 0
      }
    ]
  }
}
```

**Các lưu ý:**

- Pod name không phải định danh bất biến; **Pod UID** định danh một lần tạo Pod.
- `status.containerStatuses[].imageID` phản ánh điều kubelet/CRI báo, không phải chuẩn encoding cố định; phải lưu raw field và hiểu runtime/platform-specific form.
- `containerID` nhận dạng một lần chạy container; nếu restart, ID đổi, dù Pod UID/container name giữ nguyên.
- Init containers/restartable sidecars có status trong `initContainerStatuses`. Ephemeral debug container, nếu có, trong `ephemeralContainerStatuses`.
- Khi Pod còn Pending hoặc container chưa start, status/imageID có thể chưa có: **UNKNOWN**, không tự lấy image từ PodSpec làm image thực.
- Một container khởi chạy bằng tag mutable có thể dùng digest khác khi pull lại; `imagePullPolicy`/node cache và tag semantics cần review.

### 8.2. Bản ghi “tại thời điểm sự cố”

```text
cluster=prod-a
eventTimeUtc=2026-12-14T09:05:22Z
podUid=U-PAYMENTS-001
containerName=proxy
fullRuntimeContainerID=containerd://CID-PROXY
containerStart=2026-12-14T08:51:10Z
containerStop=2026-12-14T09:07:50Z
runtimeImageIDRaw=repo/proxy@sha256:...
imageIDFormat=CRI_SOURCE_UNVERIFIED
declaredImage=repo/proxy@sha256:...
source=historical-pod-status-and-lifecycle-cache
confidence=PARTIAL
```

Nếu không có snapshot imageID khi Pod đã bị xóa, **không** điền bằng image đang chạy ở Pod thay thế. Cần historical telemetry/CRI/log/registry release evidence và ghi confidence.

## 9. Liên kết Pod với lịch sử triển khai và owner thực sự

### 9.1. OwnerReferences của Kubernetes khác người chịu trách nhiệm

```mermaid
flowchart TD
    DEP["Deployment UID"] --> RS["ReplicaSet UID"]
    RS --> POD["Pod UID"]
    STS["StatefulSet UID"] --> POD2["Pod UID"]
    DS["DaemonSet UID"] --> POD3["Pod UID"]
    CJ["CronJob UID"] --> JOB["Job UID"]
    JOB --> POD4["Pod UID"]
    POD --> CAT["Service catalog / GitOps release / approved on-call"]
    POD2 --> CAT
    POD3 --> CAT
    POD4 --> CAT
```

Pod thuộc Deployment thường có `ownerReferences.controller=true` trỏ **ReplicaSet**, không trực tiếp Deployment. Job do CronJob tạo thường có owner CronJob; Job tạo trực tiếp có thể không. Pod thuộc StatefulSet/DaemonSet có thể trỏ trực tiếp controller tương ứng. Một operator có thể dùng chuỗi custom resources; không suy owner từ tiền tố tên.

Kubernetes object owner không tự nói team nào sở hữu. Cần link **controller UID/release ID → service catalog/GitOps → technical owner/on-call + risk/data owner** theo thời điểm event. Nếu owner label có thể bị người triển khai tùy ý sửa, không dùng nó làm bằng chứng duy nhất khi chia sẻ dữ liệu incident nhạy cảm hoặc thực hiện containment.

### 9.2. Metadata phải chứa UID, không chỉ tên

Một StatefulSet Pod tên `db-0` có thể bị xóa rồi tạo lại **cùng tên, UID khác**. Một Deployment hoặc Job có thể được tạo lại cùng tên, UID mới. Vì vậy bản ghi cần:

```text
clusterIdentity: prod-cluster-a
namespace: payments
podName: payments-api-7c9-xyz
podUid: <immutable pod UID>
directOwner: ReplicaSet/<name>/<UID>
topLevelOwner: Deployment/<name>/<UID>
releaseId: <GitOps/Helm/CI revision ID>
ownerAtEventTime: <trusted catalog team ID>
currentOnCall: <current verified route>
source: <Kubernetes snapshots + catalog version>
```

**Không dùng** `ownerReferences.name` thay thế UID trong join lịch sử. Controller được thay/recreate có thể mang tên gần giống hoặc giống hệt sau khoảng thời gian.

### 9.3. Những workload cần kiểm riêng

| Workload | Điểm đặc biệt cho điều tra image digest |
|---|---|
| Deployment/ReplicaSet | Nhiều revisions/ReplicaSets cùng tồn tại trong rollout, canary, rollback |
| StatefulSet | Pod ordinal/name có thể tái sử dụng; thay Pod UID/imageID khi recreate |
| DaemonSet | Pods trên nhiều nodes/architectures; một index digest có thể resolve nhiều platform manifests |
| Job/CronJob | Pod/Job có thể biến mất theo TTL; batch effects vẫn còn trong DB/object storage |
| Pod trực tiếp | Không có owner controller; cần API audit người tạo và service catalog/namespace owner |
| Operator-managed Pod | Parent CRD/operator controller có thể tạo/đổi Pod ngoài GitOps app manifest rõ ràng |
| Ephemeral debug | Có image mới chèn vào Pod đã có; `pods/ephemeralcontainers` audit quan trọng |
| Managed container service | Cloud Run revision/ECS task definition/ACA revision thay vì ownerReferences Kubernetes |

## 10. Nguồn lịch sử triển khai: mỗi hệ thống thấy một phần

### 10.1. Kubernetes Deployment rollout history

Kubernetes Deployment có thể giữ ReplicaSets cũ theo `revisionHistoryLimit` và ghi rollout annotations/conditions. `kubectl rollout history` giúp xem revision, nhưng:

- Lịch sử bị giới hạn, controller có thể dọn ReplicaSets cũ.
- Revision hiển thị các PodTemplate revisions, không phải immutable release ledger chứa đủ OCI provenance, registry push events, người approve hoặc container runtime history.
- Một rollout có thể cập nhật image tag giữ nguyên hoặc đổi config khác; phải đối chiếu PodSpec/status và GitOps records.
- `kubectl rollout undo` là **lệnh thay đổi production**; bài chỉ tài liệu hóa, **không chạy trong lab chỉ đọc**.
- Một Deployment có thể có nhiều ReplicaSets/Pods chạy song song khi canary hoặc progressive rollout.

### 10.2. Helm và GitOps

Helm release history/values là bằng chứng về **manifest được package/apply**, nhưng:

- Release history có thể bị prune hoặc bị đổi bởi quyền Helm/K8s API tương ứng.
- Values có thể tham chiếu tag, trong khi image thực trên node là digest khác.
- Người dùng có thể `kubectl patch` trực tiếp sau deploy gây drift so với Helm/GitOps.
- Git commit lịch sử là input tốt nhưng **không chứng minh cluster đang chạy đúng commit**.
- Flux/Argo CD hoặc CD controller khác có reconciliation/audit riêng; kiểm đúng API/version và lịch sử synchronization.
- Nếu release làm nhiều bước (DB migration, Job, image rollout), cần giữ IDs/timestamps của từng bước.

### 10.3. Registry/build/audit

| Nguồn | Có thể trả lời | Hạn chế |
|---|---|---|
| Git PR/commit/signature | Source thay đổi bởi ai, review trạng thái nào | Không chứng minh build có dùng đúng source |
| CI run artifacts/logs | Build inputs, run identity, output digest, scan/attestation | Logs có thể mất/thiếu, runner bị chiếm |
| SLSA/in-toto provenance | Subject, builder/source/materials liên kết khi đã verify | Chưa chứng minh admission/runtime thực hiện đúng |
| Registry audit | Ai push/tag/delete/pull vào lúc nào, theo tính năng | Retention/độ đầy đủ khác theo provider |
| Helm history | Revision/manifest/values theo release | Không phải ledger immutable; có thể bị prune/drift |
| GitOps sync history | Ý định deploy và synchronization events | Có thể không bao phủ manual changes, node pull |
| Kubernetes Audit | Người nào create/patch/delete/exec Pod/controller/RBAC | Audit policy levels, thiếu/sensitive payload |
| Kubernetes Events | Pull/start/failed/restart reasons, object UID | TTL/aggregation, không đủ cho forensics |
| Kubelet/CRI status | ImageID/containerID per instance, start/stop | Live Pod bị xóa; cần historical capture |
| Runtime detection | Hành vi process/network lúc incident | Có thể không có Pod UID/digest/owner |
| Cloud service revision logs | Deploy revisions/task IDs/traffic weights | Không phải Kubernetes ReplicaSet history |

### 10.4. Bằng chứng nào phải lấy ngay?

Nếu incident còn đang xảy ra và việc thu thập không cản containment:

1. Raw alert và sensor metadata.
2. Pod UID, full container IDs, per-container imageIDs, node, start/stop.
3. PodSpec hiện tại và controller owner chain/corresponding ReplicaSet/Job snapshot.
4. Controller rollout/config đang chạy, traffic split/canary weights.
5. Registry/CI signer/SBOM/provenance/approval references.
6. K8s API audit và deployment change events cho khoảng thời gian liên quan.
7. App/CNI/IAM logs phục vụ impact; tránh thu Secret values.
8. Owner/on-call và incident command decisions có timestamp.

Nếu Pod đã bị xóa, đánh dấu live resource unavailable và ưu tiên historical cache/CRI/audit; **không tái tạo Pod với image nghi độc hại chỉ để đọc metadata**.

## 11. Timeline: phân biệt build, deploy, pull, start, event, rollback

### 11.1. Một trục thời gian minh họa

```text
2026-12-14T08:30:00Z  CI build run B101, source commit S101
2026-12-14T08:37:00Z  Registry push index I101 và platform manifests
2026-12-14T08:39:00Z  Attestation/signature issued cho subject I101
2026-12-14T08:45:00Z  GitOps merge/reconcile, desired image I101
2026-12-14T08:50:00Z  Deployment D1 tạo ReplicaSet RS1
2026-12-14T08:51:10Z  Pod P1, container C1 started, imageID M101
2026-12-14T09:05:22Z  Runtime alert E1 trên C1 (P1)
2026-12-14T09:08:00Z  Pod P1 deleted during rollout/containment
2026-12-14T09:10:00Z  New release I102, ReplicaSet RS2, Pod P2
2026-12-14T09:20:00Z  Analyst queries current Pod P2 (không phải P1)
```

**Ví dụ giả**, tất cả IDs là placeholders. Khác biệt index I101 và platform manifest M101 chỉ có thể kết luận hợp lệ khi registry mapping đã được verify. Một release signature issued sau push không mặc nhiên tồn tại trước lúc Pod start; admission/deploy verification phải dùng chứng cứ theo **thời điểm quyết định**.

### 11.2. Các timestamp cần giữ

| Timestamp | Tại đâu | Tại sao |
|---|---|---|
| Source merge/approval | SCM | Tìm change set và reviewer |
| Build start/end | CI/build system | Kiểm builder/materials và suspicious reruns |
| Artifact pushed/tag updated | Registry | Dựng lịch sử reference → digest |
| Signature/attestation created | Signing system | Xem trust/compromise window |
| CI/Helm/GitOps deployment approved | Release management | Phân biệt intent và runtime |
| Deployment/ReplicaSet creation | Kubernetes Audit/API | Owner graph theo thời gian |
| Pod/container creation/start/stop | Kubernetes + CRI | Image actually executing in window |
| Runtime event occurred | Sensor | Chọn đúng container instance |
| Sensor ingest time | SIEM/log pipeline | Phát hiện độ trễ, out-of-order |
| Containment/rollback | IR/change records | Biết hiệu lực mitigation |
| Verified clean state | Post-incident readback | Chứng minh không còn affected digest |

### 11.3. Không suy nhân quả từ thứ tự không chuẩn

- Timestamp các nguồn có thể lệch clock/timezone; lưu UTC và nguồn gốc thời gian.
- K8s Events có thể được gộp count/series, không phải mỗi sự kiện độc lập.
- Một API audit `pods/exec` lúc 09:10 không thể tự giải thích process event lúc 09:05 nếu không có clock skew/replay evidence rõ.
- Registry tag update lúc 09:10 không đồng nghĩa mọi Pod ngay lập tức đổi image.
- Rollback bắt đầu lúc 09:10 không chứng minh hoàn tất lúc đó; cần rollout readback/traffic/Pod imageID.
- Provenance signing timestamp có thể khác build end time do async signing; kiểm policy thời điểm release.

## 12. Bảo toàn chứng cứ và chain of custody

### 12.1. Bảo toàn trước thao tác làm mất dữ liệu

Kubernetes Pods và container overlay filesystems có thể biến mất khi delete/restart; registry GC có thể xóa manifest; CI jobs/logs có retention; cloud audit có lịch giữ theo cấu hình. Trước khi thay đổi — khi **an toàn và không làm chậm containment cấp thiết** — ưu tiên:

- Lưu raw runtime event payload/driver version, không sửa nội dung.
- Lưu Pod/controller JSON (có chọn lọc tránh env/secret leaks), status imageID và containerID.
- Lưu events/audit event IDs và time windows, release ID, registry digest.
- Lưu original verified provenance/signature bundle/CI run refs và trust policy version.
- Ghi người thu, thời điểm thu, command/version/source, bytes/hash của bản snapshot nếu quy trình yêu cầu.
- Đưa artifacts vào evidence store có ACL, encryption, retention/immutability phù hợp và audit truy cập.
- Phân biệt **raw** (nếu quyền cho phép lưu) và **sanitized copies** dùng trong ticket.

**Không cần SSH vào node hoặc mount runtime socket để thu mọi chứng cứ**. Dùng sources có quyền đọc; nếu cần snapshot host/guest forensic, để incident commander/Platform/forensic team thao tác trong quy trình có phê duyệt.

### 12.2. Mẫu chain-of-custody record

```yaml
# Mẫu hồ sơ, không phải Kubernetes resource để kubectl apply.
evidence:
  incidentId: IR-CONTAINER-2026-1201
  itemId: EVIDENCE-POD-STATUS-01
  source: "Kubernetes API: Pod UID <uid>"
  observedAtUtc: "2026-12-14T09:06:10Z"
  collectedAtUtc: "2026-12-14T09:06:15Z"
  collectorRole: "authorized-incident-responder"
  collectionMethod: "kubectl get pod -o json (redacted export)"
  originalHashSha256: "<hash-of-original-evidence-if-retained>"
  sanitizedCopyRef: "secure-evidence-store://incident/item"
  sensitivity: "internal-restricted"
  accessPolicy: "incident-team-only"
  immutableStorage: "subject-to-organizational-policy"
  notes: "No live-container exec performed"
```

Ví dụ chứa placeholders và link giả; không ghi hash nếu chưa tính trên bytes thực. Với chứng cứ nhạy cảm phải thực hiện phân loại/retention phù hợp chính sách tổ chức và quy định pháp luật hiện hành, không tự gửi lên công cụ bên ngoài.

### 12.3. Phân biệt chứng cứ độc lập và suy luận

| Phát biểu | Loại |
|---|---|
| “CRI đã báo imageID X cho container C1 lúc 09:01” | Quan sát nguồn runtime (cần nguồn/timestamp) |
| “Index I đã tham chiếu manifest M theo registry snapshot được verify” | Kết quả kiểm membership có nguồn |
| “PodSpec yêu cầu `image:tag` nên C1 chạy digest D” | Suy luận **không đủ**, trừ khi có runtime evidence |
| “Signer thuộc CI được approved và subject digest khớp” | Kết quả cryptographic + policy verification |
| “Image được ký nghĩa attacker không khai thác được app” | Kết luận **không hợp lệ** |
| “Pod bị xóa nên không còn hậu quả” | Kết luận **không hợp lệ** |
| “GitOps merge đã chạy thành công nên toàn bộ replicas đã lên bản mới” | Không hợp lệ nếu thiếu rollout/runtime readback |

## 13. Quy trình điều tra: đặt giả thuyết rồi kiểm từng mắt xích

### 13.1. Decision tree

```mermaid
flowchart TD
    A["Runtime event/CVE/supply-chain alert"] --> B{"Có Pod UID và container ID toàn phần?"}
    B -- "Có" --> C["Join historical container lifecycle + imageID"]
    B -- "Chưa" --> D["Query cache/CRI/Audit, mark partial/ambiguous"]
    C --> E["Parse raw imageID, determine digest type"]
    D --> E
    E --> F{"Digest thuộc approved release/index?"}
    F -- "Có/được chứng minh" --> G["Verify signer/provenance trust + CI source"]
    F -- "Không/không rõ" --> H["Preserve evidence, investigate unapproved artifact"]
    G --> I["Walk Pod owner chain + deploy history"]
    H --> I
    I --> J["Scope blast radius across Pods/jobs/revisions"]
    J --> K["Authorized containment + rebuild/rollback"]
    K --> L["Readback runtime truth + monitor + close"]
```

Sơ đồ là luồng **điều tra bằng chứng**, không phải yêu cầu chờ đủ dữ liệu mới containment trong high-severity incident. Nếu có rủi ro đang gây tổn thất, incident commander có thể thực hiện containment song song với thu thập evidence.

### 13.2. Mỗi giả thuyết cần một phép kiểm bác bỏ

| Giả thuyết | Kiểm tra nên làm | Kết luận khi thiếu evidence |
|---|---|---|
| Image bị đổi sau review | CI output digest ↔ registry tag audit ↔ runtime imageID | POSSIBLE, không tự nói proven |
| Manifest digest khác vì multi-arch | OCI index membership, node architecture | UNKNOWN until mapping verified |
| Pipeline bị mạo danh signer | Signature certificate issuer/identity, CI run, key trust history | HIGH RISK/UNKNOWN, escalate |
| Pod cũ vẫn chạy bản CVE | Live/historical imageID by Pod UID/container ID | UNKNOWN nếu Pod xóa/cache thiếu |
| Sidecar là nguồn suspicious process | Full CID/name + status list, runtime event time | Không gắn event với app image |
| Rollout đã loại affected digest | Inventory tất cả regular/init/ephemeral + Jobs/stale replicas | PARTIAL nếu chỉ đọc current Deployment |
| Attestation là giả | Verify DSSE/signature/subject/predicate/builder trust | UNVERIFIED, không dùng làm proof |
| Truy cập DB/cloud từ workload nghi nhiễm | App/CNI/Cloud IAM audit, request IDs | Không kết luận exfil chỉ từ permission |

### 13.3. Trạng thái kết luận cần thống nhất

- **VERIFIED:** có quan sát và proof phù hợp, khóa định danh/time/scope khớp.
- **PARTIAL:** chuỗi có bằng chứng thật nhưng thiếu một mắt xích quan trọng.
- **AMBIGUOUS:** nhiều artifact/Pod/controller candidates có thể phù hợp.
- **UNKNOWN:** chưa có dữ liệu hỗ trợ/bác bỏ.
- **CONFLICT:** các nguồn đáng tin mâu thuẫn; điều tra có ưu tiên.
- **REJECTED:** đã có dữ liệu đủ để bác bỏ giả thuyết.
- **EXCEPTION:** ngoại lệ được phê duyệt theo scope, thời hạn và owner; không thay bằng chứng runtime.

Không dùng “CI GREEN” làm trạng thái độc lập của một artifact/Pod nếu chưa rõ CI run đó phát hành **đúng subject digest**.

## 14. Diễn tập sự cố A — Tag bị ghi đè sau khi triển khai

### 14.1. Tình huống giả định

- 08:30: CI ký/push `repo/api@sha256:A`, tag `prod` trỏ A.
- 08:40: Deployment spec dùng `repo/api:prod`; Pod P1 khởi chạy với raw imageID A.
- 08:55: Registry audit ghi actor lạ cập nhật tag `prod` trỏ B.
- 09:05: Pod P2 khởi chạy sau restart; raw imageID B.
- 09:10: Sensor cảnh báo process trong P2/CID2.
- 09:15: Analyst tra tag `prod` hiện là B và thấy Deployment vẫn có `image:repo/api:prod`.

Kết luận **không được phép**: “Tất cả Pods đều dùng B vì Deployment đang trỏ prod.” P1 có thể vẫn dùng A, P2 dùng B; phải chứng minh từng instance.

### 14.2. Những điều cần xác nhận

1. Registry audit event có đúng repository/tag/principal/time? Actor có quyền thay tag/policy không?
2. CI release A có signature/provenance subject digest nào?
3. Artifact B xuất hiện từ build run được duyệt hay push ngoài pipeline?
4. P1/P2 có Pod UID khác nhau, container IDs và imageIDs tương ứng không?
5. Release config có `imagePullPolicy` gì, node cache/architecture ảnh hưởng thế nào?
6. Container P2 có quyền IAM/secrets/network/data nào?
7. Registry retention còn giữ A/B manifest, signature và logs không?
8. Những Deployments/Jobs/CronJobs/sidecars khác dùng tag `prod` có thể đã pull B không?

### 14.3. Phản ứng và khôi phục

- Chặn quyền push/tag thay đổi trái phép và bảo tồn audit log theo runbook, không tự xóa B trước khi thu bằng chứng.
- Đặt release mới dùng **digest đã xác minh và phê duyệt**, không chỉ retag lại `prod`.
- Nếu B nghi độc hại và đang chạy, containment theo mức rủi ro: cô lập traffic, thu hẹp IAM, rollout sang approved digest/scale theo kế hoạch được incident commander duyệt.
- Scan/sign lại artifact sau rebuild nếu cần, kiểm subject/provenance/CI run.
- Readback **mọi Pod/container imageID** và các jobs/revisions liên quan, kiểm không còn B.
- Ghi khoảng thời gian B có thể đã được tải/chạy, những containers thực sự chạy B, các hoạt động egress/IAM/data và owner.

### 14.4. Lỗi quy trình được rút ra

Một release dùng tag mutable có thể thay đổi runtime image mà **không thay Deployment spec** khi Pod mới pull. Để giảm rủi ro: pin digest, giữ signed release manifest, registry IAM/immutability, alert retag và runtime imageID inventory. Nhưng vẫn cần vulnerability scanning và monitoring runtime.

## 15. Diễn tập sự cố B — Chữ ký hợp lệ nhưng signer hoặc builder bị nghi xâm nhập

### 15.1. Tình huống giả định

- CI runner/token được dùng bởi workflow build ở repo `payments-api`.
- Một artifact digest X có chữ ký hợp lệ dưới signing key/identity đã dùng trước đó.
- Security phát hiện suspicious activity của CI runner trong khoảng release X.
- Provenance của X ghi source commit S và builder B, nhưng build logs/materials chưa được bảo toàn.
- Kubernetes Pod status cho thấy X (hoặc manifest thuộc index X) đang chạy ở production.

**Bẫy:** “Signature valid” trả lời một phần câu hỏi về key/certificate cryptographic validity; nó không chứng minh signer không bị chiếm vào thời điểm ký, build outputs sạch hoặc source commit đã được review đúng.

### 15.2. Các câu hỏi phải kiểm

| Câu hỏi | Chứng cứ |
|---|---|
| Private key/OIDC token có thể đã bị lộ? | KMS/HSM access logs, CI token/identity audit, support advisories |
| Chữ ký được tạo khi nào, bởi identity/issuer nào? | Signature/cert/tlog/bundle verification |
| Build chạy bởi builder/runner nào? | Provenance builder ID, CI run and infrastructure logs |
| Source commit S có được duyệt? | SCM PR/reviews, protected branch and commit lineage |
| Build materials có bị thay? | Resolved dependencies, lockfiles, base image digests |
| Artifact X có thay đổi hay được publish ngoài job? | Registry push audit, OCI digests, CI artifact records |
| Những Pods/tasks/revisions nào đang chạy X? | Runtime imageID + history + platform mapping |
| Có behavioral alerts/data/IAM abuse không? | Sensor/CNI/cloud audit, app logs |
| Trust policy cần tạm ngừng signer nào? | Security owner, blast radius và key rotation plan |

### 15.3. Hành động theo quyền

1. Security/IR quyết định tạm cô lập CI builder/signing identity, revoke/rotate keys/tokens theo provider semantics; giữ audit chain.
2. Đánh dấu artifact X là **SUSPECT** trong internal trust registry, không xóa artifact/evidence ngay.
3. Tìm toàn bộ runtime deployments của X và dependent manifests/index references.
4. Đánh giá impact; containment workloads theo risk tier, không tự xóa toàn cluster.
5. Rebuild từ commit/materials verified bằng **clean trusted builder**, ký bằng identity/keys mới theo policy, lưu provenance.
6. Deploy digest mới được duyệt; post-deploy verify runtime imageID và signer/source/build IDs.
7. Review cơ chế nhận biết compromised signer, OIDC subject restrictions, ephemeral credentials, approvals và registry write roles.
8. Nếu signature cũ vẫn xác minh được về mặt toán học, không gắn nhãn “trusted” cho đến khi **trust-policy compromise window** được giải quyết.

### 15.4. Phân biệt ba finding

- **Cryptographic signature verification PASS:** chữ ký phù hợp key/cert/trust validation đã kiểm.
- **Provenance policy FAIL/UNKNOWN:** builder/source/identity/compromise conditions không đạt.
- **Runtime exposure VERIFIED/PARTIAL:** Pod/container X thực đã chạy trong khoảng nào.

Ba trạng thái có thể khác nhau. Incident report phải giữ chúng riêng thay vì một cột “image secure=true”.

## 16. Diễn tập sự cố C — CVE trên image đa kiến trúc và workload ngắn hạn

### 16.1. Tình huống giả định

CI phát hành image đa kiến trúc có **index digest I1**, chứa manifest M-amd64 và M-arm64. Scanner phát hiện một package bị ảnh hưởng trong M-amd64 nhưng chưa kết luận với M-arm64; image tag `stable` hiện đã trỏ I2 được sửa. Một CronJob đã chạy tuần trước trên node amd64, Pod đã bị xóa theo TTL. Một DaemonSet chạy cùng tên image trên các nodes arm64/amd64.

Không thể trả lời phạm vi ảnh hưởng chỉ bằng cách tìm Pods hiện tại có `imageID=I1`: status của runtime có thể ghi **M-amd64** thay vì I1; CronJob Pods cũ đã biến mất.

### 16.2. Quy trình tìm affected workloads

1. Xác định CVE/affected packages theo **artifact/media type/platform**, không chỉ tag.
2. Verify I1 → M-amd64/M-arm64 mapping từ OCI index evidence; giữ bytes và digest.
3. Liên kết scanner/SBOM findings tới đúng manifest/config/layers; tránh giả định cả hai platforms bị ảnh hưởng.
4. Truy historical runtime imageIDs của DaemonSet/Jobs/Deployments (bao gồm completed/deleted Pods) trong vulnerability window.
5. Dựa trên node architecture + manifest membership để phân loại affected/candidate/unknown.
6. Theo Pod UID → Job UID → CronJob UID, hoặc Pod → DaemonSet UID; kiểm service/data owner.
7. Kiểm Job đã chạy có đọc/ghi dữ liệu quan trọng hoặc gọi vulnerable code path không; sự hiện diện package chưa chứng minh exploit.
8. Rebuild/pin index mới, kiểm từng platform manifest, signature/provenance và scan.
9. Readback Pods mới/DaemonSet rollout, kiểm **tất cả architectures**, Jobs tiếp theo và stale instances.
10. Nếu historical imageID đã mất, ghi **FORENSIC_GAP**, không kết luận “không ảnh hưởng”.

### 16.3. Học được gì?

- Index digest, manifest digest và config digest không thể so một-một tùy tiện.
- `status.imageID` là nguồn runtime quan trọng nhưng phải biết CRI format.
- Jobs/Pods ephemeral khiến live Kubernetes API không đủ cho điều tra quá khứ.
- CVE remediation cần **scope by artifact + runtime placement + business impact**, không phải chỉ thay tag.
- Image signature và SBOM provenance giúp truy trace build, nhưng **không thay behavioral logs** để đánh giá exploit/impact.

## 17. Container serverless và môi trường không có quyền xem node

### 17.1. Cùng bài toán, khác API kiểm chứng

Với Kubernetes dùng node bạn được quản lý, có thể đọc PodSpec/status/ownerReferences và với quyền phù hợp xem CRI metadata. Với nền tảng container managed/serverless, không nhất thiết có Pod API hay node shell; thay vào đó cần sử dụng **service/revision/task/execution identity** mà provider cung cấp.

| Nền tảng | Lịch sử deploy cần truy | Runtime artifact cần đối chiếu |
|---|---|---|
| Kubernetes self-managed/managed node | Deployment/ReplicaSet/Job/Helm/GitOps + Audit | Pod UID, container ID, imageID per container |
| Cloud Run | Service/job/revision/traffic history và Cloud Audit | Revision image reference/digest theo service API, startup/instance telemetry provider |
| Azure Container Apps | App/job revision, traffic weights, deployment audit | Revision container image refs và provider telemetry |
| ECS Fargate | Task definition revisions, ECS service deployments, running/stopped task descriptions | Image/container runtime metadata trong ECS task description theo API support |
| EKS Fargate | Pod/controller history và Fargate scheduling/profile | Kubernetes Pod status/CRI-exposed imageID; host evidence provider-limited |

**Không dùng** `kubectl get pod` làm điều kiện bắt buộc cho Cloud Run/Azure Container Apps/ECS Fargate: họ không cấp cùng Kubernetes API surface cho khách hàng. Bản thân thông tin revision/task API có thể có field khác theo phiên bản. Muốn điều tra image đã chạy trong một task đã stop cần historical task/audit/log snapshots, không mặc định hiện còn trong API.

### 17.2. Trách nhiệm shared responsibility

- Provider thường vận hành lớp host compute/hypervisor/runtime infrastructure trong phạm vi dịch vụ.
- Khách hàng vẫn làm chủ container image/source/build/SBOM/provenance, registry/IAM, secrets, ingress/egress, workload identity, deploy configuration và incident response phía ứng dụng.
- Một image được cloud deploy thành công **không chứng minh đã được ký** nếu không có deploy gate/policy verification đúng.
- Không có quyền host access không phải lý do bỏ historical image/revision mapping; phải thiết kế logging/capture từ API có sẵn.
- Nếu nghi host compromise/isolation failure, phối hợp provider support theo contract và chain of custody; không tìm cách bypass lớp managed compute.

### 17.3. Mẫu record cho serverless forensic

```text
servicePlatform: <Cloud Run | ACA | ECS Fargate>
cloudAccountOrProject: <approved identifier>
region: <region>
serviceOrJob: <resource ID>
revisionOrTaskDefinition: <revision ID>
executionOrTaskId: <execution ID>
startStopWindowUtc: <times>
declaredImage: <repo/image:tag or @digest>
resolvedImageDigest: <source-specific value or UNKNOWN>
digestType: <index/manifest/config/UNKNOWN>
runtimeIdentity: <service account / task role reference>
provenanceEvidence: <verified/partial/unknown + policy version>
auditEvidence: <deployment and registry event IDs>
owner: <trusted service catalog / on-call>
confidence: <VERIFIED/PARTIAL/...>
```

## 18. Registry metadata và dữ liệu image lịch sử

### 18.1. Chuẩn bị nguồn tra cứu không gây thay đổi

- Registry read-only permissions cho pull manifest/metadata hoặc audit logs đã được phê duyệt; **không cần push/delete/admin**.
- Access logs ghi user/service principal nào thao tác tag/manifest, source IP/context, time, result.
- CI artifact records pin digest và build run; tránh chỉ giữ screenshot pipeline màu xanh.
- Retention cho manifests, image index, signatures, attestations, SBOM và audit trong incident window.
- Kịch bản registry đã GC/delete artifact: historical digest/metadata và signature bundles vẫn cần được giữ ở evidence store theo chính sách.
- Bảo vệ audit logs khỏi sửa/xóa bởi người có quyền push image; nếu không có immutable log store, ghi giới hạn độ tin cậy.

### 18.2. So manifest và multi-arch platform

Một OCI index chứa `manifests[]`, mỗi mục có `digest`, `mediaType`, `platform.os`, `platform.architecture`. Khi CI ký digest index, runtime trên amd64 có thể tải manifest AMD64; so chain như sau:

1. Verify byte-level digest của index đối với release record.
2. Đọc danh sách index descriptors, xác định manifest digest của `linux/amd64` hoặc platform/node thực.
3. Kiểm manifest bytes được registry phục vụ đúng digest, nếu cần.
4. Tra raw runtime imageID format và xác nhận nó tương ứng manifest/config/index ở mức chứng cứ có được.
5. Nếu status thiếu imageID hoặc runtime format không rõ, không tự chuyển hash bằng phỏng đoán.
6. Kiểm signature/attestation subject có pin index hay manifest, policy đã xác minh path tương ứng.

Với OCI registry, media types Docker manifest list và OCI index có thể khác nhau; đừng phụ thuộc một mediaType string duy nhất nếu hệ thống hỗ trợ cả hai định dạng. Các tool như `skopeo`, `crane` hoặc `regctl` có thể giúp inspect một artifact **được phép truy cập**; không coi chúng thay thế CI provenance/signature verification.

### 18.3. Các lệnh metadata chỉ đọc (tùy môi trường)

```bash
# Thực hiện trên MÁY LAB với artifact được phép truy cập.
# Đọc local Docker cache không pull/push image.
docker image inspect <approved-local-image-reference> \
  --format '{{json .RepoDigests}}'

# Nếu tổ chức đã cài crane và cho phép đọc registry:
# crane digest registry.example.invalid/team/api:release-7
# Kết quả này là mapping TAG HIỆN TẠI, KHÔNG phải lịch sử tag.
```

Một `RepoDigests` trong Docker local cache có thể chứa digest liên quan manifest/list tùy nguồn pull/engine; không coi mọi chuỗi đó là signer identity hoặc exactly per-platform manifest. Không chạy `docker pull` image nghi độc hại chỉ để inspect khi chưa có quy trình an toàn, và tuyệt đối không `docker run` nó.

## 19. Thực hành A — Kiểm Pod UID, runtime imageID và containerID chỉ đọc

**Mục tiêu:** thu chứng cứ hiện tại cho mọi loại container trong một namespace lab, không phải shell vào container, không mount host path/socket.

**Điều kiện:** `kubectl` và `jq`; RBAC chỉ cần `get/list pods` trong namespace được phép. Không dùng cluster-admin. Nếu namespace không tồn tại hoặc không có Pod, ghi UNKNOWN và chuyển sang lab offline.

### 19.1. Kiểm cluster context và phạm vi

```bash
kubectl config current-context

# Thay namespace bằng namespace LAB được cấp phép.
ns="ir-lab"

kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

Chính xác Pod UID là khóa tốt hơn Pod name. Một tên Pod có thể tái sử dụng (ví dụ StatefulSet) sau Pod recreation; UID không giữ nguyên trong trường hợp đó.

### 19.2. In regular/init/ephemeral status riêng

```bash
ns="ir-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"_type":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"_type":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"_type":"ephemeral"}))
    )[]
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._type,
      .name,
      (.containerID // "UNKNOWN_CONTAINER_ID"),
      (.image // "UNKNOWN_IMAGE"),
      (.imageID // "UNKNOWN_IMAGE_ID"),
      (.restartCount // 0 | tostring)
    ] | @tsv
'
```

**Quan sát:**

- Regular containers trong `containerStatuses`; init/restartable sidecars trong `initContainerStatuses` theo Pod semantics; ephemeral debug containers trong `ephemeralContainerStatuses` khi có.
- ImageID của sidecar không được thay bằng imageID app chính.
- Nếu container chưa chạy, có thể không có containerID/imageID — ghi UNKNOWN, không bịa.
- Container restart làm đổi runtime container ID; Pod UID có thể giữ.
- Các lệnh cho **trạng thái hiện tại**. Muốn join event cũ, cần snapshot đã thu đúng thời điểm với container lifetime.

### 19.3. Trích Pod metadata có chọn lọc

```bash
ns="ir-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq '{
  name: .metadata.name,
  uid: .metadata.uid,
  creationTimestamp: .metadata.creationTimestamp,
  nodeName: .spec.nodeName,
  declaredImages: [.spec.containers[]? | {name,image}],
  ownerReferences: .metadata.ownerReferences,
  runtimeImageIds: [
    (.status.containerStatuses // [])[]
    | {name,image,imageID,containerID,restartCount}
  ]
}'
```

Lưu ý rằng các trường metadata/owner có thể chứa tên nhạy cảm của workload; chỉ chia sẻ qua kênh IR được phân quyền. Không cần `kubectl exec` hoặc `get secrets`.

### 19.4. Tiêu chí PASS

| Kiểm tra | PASS khi | UNKNOWN/FAIL |
|---|---|---|
| Pod identity | Có namespace, cluster context, Pod UID | Chỉ dựa Pod name |
| Container identity | Per-container full CRI ID nếu available | Short/missing ID tự coi như full |
| Artifact identity | Raw imageID lưu riêng spec image | Lấy tag hiện tại thay imageID |
| Lifecycle | Ghi Pod creation/start/stop evidence nếu có | Kết luận event quá khứ từ Pod live |
| Multiple containers | Ghi regular/init/ephemeral đúng | Bỏ sidecar hoặc init |
| Safety | Chỉ get/list không thay resource | Exec/delete/restart để “xem image” |

## 20. Thực hành B — Theo ownerReferences và rollout history không làm thay đổi cluster

**Mục tiêu:** kết nối Pod đã xác định với controller/release history và hiểu những gì lịch sử không lưu.

### 20.1. Lấy ownerRef trực tiếp

```bash
ns="ir-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  (.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [.apiVersion, .kind, .name, .uid] | @tsv
'
```

Nếu `kind=ReplicaSet`, đọc ReplicaSet và so UID:

```bash
ns="ir-lab"
rs="YOUR_REPLICASET_NAME"

kubectl -n "$ns" get rs "$rs" -o json |
jq '{
  replicaSetUid: .metadata.uid,
  name: .metadata.name,
  controllerOwners: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {apiVersion, kind, name, uid}
  ],
  templateImages: [
    .spec.template.spec.containers[]?
    | {name, image}
  ]
}'
```

Nếu owner là Job, dùng tương tự:

```bash
ns="ir-lab"
job="YOUR_JOB_NAME"

kubectl -n "$ns" get job "$job" -o json |
jq '{
  jobUid: .metadata.uid,
  name: .metadata.name,
  controllerOwners: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {kind, name, uid}
  ]
}'
```

### 20.2. Đọc revision history của Deployment

```bash
# Lệnh CHỈ ĐỌC, không dùng rollout undo/restart.
kubectl -n ir-lab rollout history deployment/YOUR_DEPLOYMENT_NAME

# Chỉ xem ReplicaSets và images đang còn trong API.
kubectl -n ir-lab get rs \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,REV:.metadata.annotations.deployment\.kubernetes\.io/revision'
```

**Caveat:** kubectl JSONPath/custom-columns có thể xử lý annotation keys có dấu chấm và slash khác giữa phiên bản. Nếu cột REV rỗng hoặc lỗi, dùng dạng JSON/`jq` an toàn:

```bash
kubectl -n ir-lab get rs -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (.metadata.annotations["deployment.kubernetes.io/revision"] // "UNKNOWN")
    ] | @tsv
'
```

**Không suy:** rollout history/ReplicaSet object còn lại là đầy đủ mọi deployment cũ. `revisionHistoryLimit`/GC và manual changes có thể làm mất thông tin; historical GitOps/Helm/audit giúp bổ sung.

### 20.3. Helm history theo quyền và môi trường

```bash
# Chỉ khi namespace lab có Helm release và bạn có quyền đọc metadata:
helm history YOUR_RELEASE -n ir-lab

# Không dùng các lệnh thay đổi như helm rollback/upgrade trong bài này.
```

Helm history có thể hiển thị deployment revision nhưng không thay raw runtime imageID. Không xuất full Helm values/manifests chứa secret references/credentials vào ticket công khai. Nếu Helm đã bị prune/release secrets không có quyền đọc, ghi giới hạn evidence.

### 20.4. Bài tập

Điền biểu mẫu:

```text
Pod UID: ...
Direct owner kind/name/UID: ...
Top-level owner kind/name/UID: ...
Controller revision annotation: ...
Helm/GitOps release identifier (if verified): ...
Image in controller template: ...
Raw imageID of event container: ...
Trusted service catalog owner: ...
Historical evidence source: ...
Confidence: VERIFIED / PARTIAL / UNKNOWN
```

**PASS:** có UID ở mỗi lớp, không thay imageID của container cũ bằng template revision mới.

## 21. Thực hành C — Dựng timeline offline từ dữ liệu sự kiện giả lập

**Mục tiêu:** luyện join theo **cluster + full container ID + thời gian**, không dùng tag hoặc Pod name làm khóa. Toàn bộ file được học viên tạo trong **thư mục lab cá nhân**, không ghi vào repository module hay cloud.

### 21.1. File `containers.json`

```json
[
  {"cluster":"lab-a","podUid":"P-001","podName":"app-0","containerId":"CID-01","container":"app","imageDigest":"DIGEST-A","start":100,"end":199},
  {"cluster":"lab-a","podUid":"P-001","podName":"app-0","containerId":"CID-02","container":"app","imageDigest":"DIGEST-A","start":200,"end":299},
  {"cluster":"lab-a","podUid":"P-002","podName":"app-0","containerId":"CID-03","container":"app","imageDigest":"DIGEST-B","start":300,"end":399},
  {"cluster":"lab-b","podUid":"P-999","podName":"app-0","containerId":"CID-01","container":"app","imageDigest":"DIGEST-Z","start":100,"end":399},
  {"cluster":"lab-a","podUid":"P-002","podName":"app-0","containerId":"SIDECAR-03","container":"proxy","imageDigest":"DIGEST-PROXY","start":300,"end":399}
]
```

Các digest viết dưới dạng `DIGEST-X` là **ký hiệu giả định**, không phải SHA-256 hợp lệ.

### 21.2. File `events.json`

```json
[
  {"eventId":"E1","cluster":"lab-a","containerId":"CID-01","time":150,"action":"process_start"},
  {"eventId":"E2","cluster":"lab-a","containerId":"CID-02","time":250,"action":"file_open"},
  {"eventId":"E3","cluster":"lab-a","containerId":"CID-03","time":350,"action":"process_start"},
  {"eventId":"E4","cluster":"lab-a","containerId":"MISSING","time":350,"action":"network_connect"},
  {"eventId":"E5","cluster":"lab-b","containerId":"CID-01","time":150,"action":"process_start"},
  {"eventId":"E6","cluster":"lab-a","containerId":"SIDECAR-03","time":350,"action":"process_start"}
]
```

Các timestamp `100..399` là tick giả đơn điệu cùng hệ quy chiếu, không phải Unix epoch/UTC.

### 21.3. Chạy join bằng jq

```bash
# Trên máy lab trong thư mục có hai file dữ liệu giả.
jq -n \
  --slurpfile events events.json \
  --slurpfile containers containers.json '
  $events[0][] as $e
  | [
      $containers[0][]
      | select(
          .cluster == $e.cluster
          and .containerId == $e.containerId
          and .start <= $e.time
          and .end >= $e.time
        )
    ] as $matches
  | {
      eventId: $e.eventId,
      matchCount: ($matches | length),
      podUid: (
        if ($matches | length) == 1
        then $matches[0].podUid
        else "UNKNOWN_OR_AMBIGUOUS" end
      ),
      containerName: (
        if ($matches | length) == 1
        then $matches[0].container
        else "UNKNOWN" end
      ),
      imageDigest: (
        if ($matches | length) == 1
        then $matches[0].imageDigest
        else "UNKNOWN" end
      )
    }
'
```

### 21.4. Kết quả mong đợi

| Event | Pod UID | Container | Image |
|---|---|---|---|
| E1 | P-001 | app | DIGEST-A |
| E2 | P-001 | app | DIGEST-A |
| E3 | P-002 | app | DIGEST-B |
| E4 | UNKNOWN_OR_AMBIGUOUS | UNKNOWN | UNKNOWN |
| E5 | P-999 | app | DIGEST-Z |
| E6 | P-002 | proxy | DIGEST-PROXY |

**Điểm khó:** P-001/P-002 có cùng tên Pod `app-0` nhưng khác UID; E5 có CID-01 giống E1 nhưng ở **cluster khác**; E6 thuộc sidecar, không phải image app.

### 21.5. Negative tests

1. Bỏ điều kiện `cluster` → E1/E5 có thể match sai nhiều record.
2. Bỏ `containerId` và chỉ dùng Pod name → nhầm P-001 với P-002 và app với sidecar.
3. Sửa một container lifetime để trùng CID/time → matchCount=2 phải trở thành UNKNOWN_OR_AMBIGUOUS, không chọn record đầu tiên.
4. Đổi event time ngoài mọi lifetime → matchCount=0.
5. Giả định tag stable hiện trỏ DIGEST-B → **không thay** kết luận E1/E2 về DIGEST-A.
6. Thêm `eventIngestTime` sau Pod deletion → vẫn join bằng event time nếu snapshot đáng tin.

**PASS:** có đúng 6 kết quả, không gán image khi thiếu match hoặc có nhiều ứng viên.

## 22. Thực hành D — Kiểm OCI index và platform manifest trên dữ liệu offline

**Mục tiêu:** hiểu index membership **mà không pull một image từ registry**. Học viên lưu JSON giả vào file `oci-index-lab.json` ở thư mục lab; không có bytes/descriptor digest thực, nên đây là **bài tập cấu trúc**, không phải cryptographic verification.

### 22.1. OCI index JSON minh họa

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:AAA-SYMBOLIC-AMD64",
      "size": 1000,
      "platform": {"architecture": "amd64", "os": "linux"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:BBB-SYMBOLIC-ARM64",
      "size": 1100,
      "platform": {"architecture": "arm64", "os": "linux"}
    }
  ]
}
```

Các `sha256:AAA-...`, `sha256:BBB-...` **không hợp lệ** nếu dùng làm OCI descriptor thật. Chúng là nhãn symbolic dễ đọc; để xác minh cryptographically phải có manifest/index bytes thực và hash đúng thuật toán.

### 22.2. Chọn manifest theo architecture

```bash
jq -r '
  .manifests[]
  | select(.platform.os == "linux")
  | [
      .platform.os,
      .platform.architecture,
      .mediaType,
      .digest
    ] | @tsv
' oci-index-lab.json

jq -r '
  .manifests[]
  | select(
      .platform.os == "linux"
      and .platform.architecture == "amd64"
    )
  | .digest
' oci-index-lab.json
```

Kỳ vọng lệnh thứ hai trả `sha256:AAA-SYMBOLIC-AMD64`. Nếu node là arm64, digest tương ứng là B. **Không được kết luận index digest đã có chữ ký** chỉ vì manifest này được liệt kê trong JSON chưa xác thực.

### 22.3. Bước verification thật cần thêm những gì?

1. Đọc OCI index **bytes** từ registry/artifact được phép và xác minh SHA-256 của bytes phù hợp release index digest.
2. Xác minh descriptor for platform os/architecture/variant (nếu có), digest + mediaType/size.
3. Đọc manifest bytes tương ứng và xác minh digest của manifest.
4. Đối chiếu raw runtime imageID với đúng loại digest theo CRI/platform documentation.
5. Verify chữ ký/attestation subject và policy, không chỉ file index.
6. Lưu registry/source/timestamps và uncertainty.

**PASS bài offline:** biết vì sao cùng một approved OCI index có nhiều platform manifests; không nhầm cấu trúc JSON giả với proof bảo mật production.

## 23. Thực hành E — Quy trình xác minh chữ ký/provenance chỉ đọc

**Mục tiêu:** hiểu một verification verdict phải gồm **subject, signer, policy, kết quả và thời gian**, không phải screenshot chữ “Verified”.

### 23.1. Preflight trust

Chỉ thực hiện nếu bạn có image digest lab được cấp phép, phiên bản `cosign` đã pin và public verification key/approved keyless identity:

```bash
cosign version

# Không chạy lệnh dưới nếu chưa có public key, artifact digest hợp lệ,
# quyền đọc registry và policy signer đã được duyệt.
cosign verify --key ./trusted-public-key.pem \
  registry.example.invalid/team/lab@sha256:<64-hex-digest>
```

Lệnh **đọc và verify**, không ký/push. Tuy nhiên có thể gọi mạng tới registry/transparency infrastructure; cần tuân thủ network policy. Đối với keyless verification, phải đưa certificate identity/issuer chính xác theo CI được chấp thuận — không dùng regex quá rộng như `.*` trong production.

### 23.2. Provenance verification checklist

| Thành phần | Kiểm chứng | Fail nếu |
|---|---|---|
| Artifact subject | Digest/type/repo trùng release đang kiểm | Chỉ trùng image name/tag |
| Signature | Ký đúng key/cert theo trust root | Signature thiếu/sai/untrusted |
| Certificate identity | Matches exact allowed workflow/service identity | Signer không thuộc tổ chức/workflow |
| OIDC issuer | Matches expected issuer | Issuer không đáng tin |
| Predicate type | SLSA provenance version/predicate theo policy | JSON tùy ý bị nhận nhầm provenance |
| Builder/source | Approved builder ID, source repo/commit | Build từ untrusted fork/source |
| Materials | Dependencies/base images được resolve và phù hợp policy | Mutable/unreviewed inputs |
| Build time | Trong khoảng workflow/CI audit hợp lý | Signer compromise window chưa xử lý |
| Outcome | Policy version + verdict + evidence ref | Chỉ có `cosign exit=0` nhưng bỏ claim kiểm khác |

### 23.3. Nếu không thể verify online

Không tự thay trust root hoặc bỏ tlog/identity checks. Ghi:

```text
Artifact digest: <exact digest>
Signature evidence: AVAILABLE / MISSING
Cryptographic verification: NOT_RUN (reason: no authorized registry access)
Provenance predicate: UNVERIFIED
Builder trust: UNKNOWN
Runtime deployment: <from Pod/CRI evidence>
Next owner: Security/Release to verify with approved tooling
Decision: PARTIAL, not TRUSTED
```

**PASS:** có lập luận tách chữ ký được phép với provenance/subject/source được phê duyệt.

## 24. Thực hành F — Docker image metadata và giới hạn chứng cứ local

**Mục tiêu:** đọc image metadata trong Docker cache của **máy lab cá nhân**, không chạy image không tin cậy, không thay registry.

### 24.1. Xem ảnh đã có tại máy

```bash
# Chỉ hiển thị image local mà bạn được phép kiểm.
docker image ls --digests

# Chỉ đọc inspect, không pull/run/push image.
docker image inspect <approved-local-image-reference> \
  --format '{{json .RepoDigests}}'

docker image inspect <approved-local-image-reference> \
  --format '{{.Id}}'
```

### 24.2. Phân biệt fields của Docker

| Field | Ý nghĩa thường gặp | Không chứng minh |
|---|---|---|
| `Id` | Định danh image local; thường gắn image config digest theo Docker image model | Đây là manifest/index digest đã ký |
| `RepoDigests` | Các digest references mà engine lưu cho image local | Runtime Kubernetes Pod cũ đã chạy cùng digest |
| `RepoTags` | Tags đang được Docker cache gắn | Tag tại registry trong quá khứ |
| `Created` | Metadata image build/creation theo nguồn image | Thời gian registry push hoặc Pod start |
| `Config.User` | User mặc định trong image config | User thực trong Pod sau securityContext override |
| `Config.Entrypoint/Cmd` | Startup defaults | Process runtime không thể bị thay qua PodSpec |

### 24.3. Bài tập

Viết một đoạn đánh giá:

```text
Docker image local ID: ...
RepoDigests: ...
Digest type confidently known?: ...
Evidence the local image was signed?: ...
Evidence this was running in Pod UID X?: ...
Sources still required: Pod/CRI snapshot, OCI index mapping, CI provenance
Conclusion: LOCAL_METADATA_ONLY / VERIFIED_WITH_MORE_EVIDENCE
```

**PASS:** không dùng local Docker image ID làm bằng chứng đầy đủ về Kubernetes runtime image hoặc provenance.

## 25. Thực hành G — Kubernetes Audit và Events: dựng mốc triển khai an toàn

**Mục tiêu:** phân biệt Kubernetes Event của object với API audit; chỉ lấy metadata hiện được tài khoản lab phép đọc. Bài **không** yêu cầu sửa Kubernetes Audit policy hoặc truy xuất secret values.

### 25.1. Kubernetes Events gắn với object UID

```bash
ns="ir-lab"

kubectl -n "$ns" get events -o json |
jq -r '
  .items[]
  | [
      (.involvedObject.kind // .regarding.kind // "-"),
      (.involvedObject.name // .regarding.name // "-"),
      (.involvedObject.uid // .regarding.uid // "UNKNOWN_UID"),
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // .metadata.creationTimestamp // "-")
    ] | @tsv
'
```

Trên các Kubernetes versions, API core/v1 Event và events.k8s.io/v1 Event có field semantics khác nhau. Không coi Event `Pulled`, `Created` hoặc `BackOff` là immutable evidence đầy đủ về image digest; Events có thể bị gộp/TTL.

### 25.2. Lọc Event theo Pod UID

```bash
ns="ir-lab"
pod="YOUR_POD_NAME"

pod_uid="$(kubectl -n "$ns" get pod "$pod" \
  -o jsonpath='{.metadata.uid}')"

kubectl -n "$ns" get events -o json |
jq -r --arg uid "$pod_uid" '
  .items[]
  | select((.involvedObject.uid // .regarding.uid // "") == $uid)
  | [
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // .metadata.creationTimestamp // "-")
    ] | @tsv
'
```

Khi Pod đã xóa, câu lệnh lấy UID từ live API thất bại; dùng historical Pod UID được lưu từ SIEM/evidence store, không lấy UID của Pod thay thế cùng tên. Không có Event sau TTL **không chứng minh** không từng pull image hay start container.

### 25.3. Kubernetes Audit cần quyền quản trị cấu hình riêng

Các hành động hữu ích cho timeline có thể gồm `create/update/patch/delete` Deployment, ReplicaSet, Job, Pod; `pods/exec`, `pods/ephemeralcontainers`; thay đổi admission policy/RBAC/namespace labels. Tuy nhiên:

- Log audit nằm trong cloud provider/service audit hoặc log sink do Platform quản, thường **không thể `kubectl get auditlogs`** như một API object phổ thông.
- Tùy audit level/stage, record có thể chỉ có namespace/name/verb mà thiếu Pod UID hoặc requestObject.
- Mức `RequestResponse` với Secret/sensitive resources có thể lộ payload; **không** bật toàn bộ cho production chỉ để làm lab.
- Một create admission request có thể đến trước khi server cấp UID; dùng response/audit/object snapshot khi có.
- Các sự kiện `pods/exec` ghi hành vi gọi API nhưng **không tự ghi toàn bộ shell commands** chạy trong exec session.
- API audit logging có thể bị drop hoặc retention hết hạn; phải ghi source/coverage gap.

**PASS:** phân biệt được một API deployment change, một Event Pulling/Pulled và một sensor process alert; không nhập ba nguồn thành một kết luận không có provenance.

## 26. Thực hành H — So lịch sử GitOps/Helm/Kubernetes với runtime truth

**Mục tiêu:** dùng bảng hoặc dữ liệu giả để phát hiện một release **đã approved nhưng chưa chạy hết**. Không áp/rollback bất cứ object nào.

### 26.1. Dữ liệu tình huống

```text
GitOps approved release R7: index digest I7, commit G7, signed by CI-A
GitOps approved release R8: index digest I8, commit G8, signed by CI-A

09:00 Deployment current template: image I8
09:02 ReplicaSet RS7: Pod P7, runtime imageID M7, Running, ready
09:02 ReplicaSet RS8: Pod P8, runtime imageID M8, Running, not Ready
09:05 Runtime alert E7: container C7 in P7
09:06 On-call reads Deployment image I8 only
```

Với proof `I7 → M7` và `I8 → M8` qua OCI index mapping, chứng cứ cho thấy **R7 vẫn chạy** trong thời điểm E7; việc template mới là I8 không phủ định.

### 26.2. Trả lời bằng lập luận

1. Artifact gây event E7 là gì?  
   **M7** theo Pod P7/C7; cần index mapping để xác minh thuộc I7.
2. Có thể nói R8 đã rollout hoàn toàn không?  
   **Không**; P7 vẫn Running và P8 chưa Ready.
3. Chữ ký của I8 có giải thích shell ở C7 không?  
   **Không**; cần xem provenance/signature của I7/M7 và hành vi P7.
4. Ai có trách nhiệm?  
   Tìm trusted service owner qua controller UID/release catalog; Git last committer không tự là on-call.
5. Có nên xóa P7 ngay không?  
   Tùy risk/severity, preservation/containment runbook và quyền incident commander; lab không thực hiện delete.
6. Nếu lúc 09:10 P7 bị xóa, làm sao điều tra?  
   Dùng historical C7→P7→M7 mapping, registry/CI logs và IR evidence store.
7. Nếu I7 signer key bị nghi lộ, có thể coi chữ ký verification PASS là trusted không?  
   Chưa; còn trust/compromise-window policy assessment.

### 26.3. Bài tập lập release evidence table

| Trường | R7 | R8 |
|---|---|---|
| Commit/CI build | G7 | G8 |
| Approved index digest | I7 | I8 |
| Resolved platform manifest | M7 | M8 |
| Signature/provenance verdict | Điều tra | Điều tra |
| Controller/ReplicaSet UID | RS7 | RS8 |
| Pod UID/container ID | P7/C7 | P8/C8 |
| Effective status | Running/Ready | Running/Not Ready |
| Suspected incident impact | Event E7 | Chưa đủ |
| Owner/route | Từ catalog | Từ catalog |
| Release decision | Investigate/contain R7 | Do not assume R8 clean without evidence |

**PASS:** không kết luận “đã vá mọi Pod” chỉ vì Deployment spec/GitOps revision mới xuất hiện.

## 27. Diễn tập sự cố D — Managed container revision cũ vẫn nhận traffic

### 27.1. Tình huống

Một dịch vụ Cloud Run hoặc Azure Container Apps có image digest I-OLD chứa lỗ hổng. Nhóm deploy revision I-NEW được ký và thay đổi release record. Console hiển thị I-NEW là latest revision, nhưng traffic split vẫn chuyển một phần requests đến I-OLD. Trên ECS Fargate, có thể còn task từ deployment/service cũ chưa dừng; trên EKS Fargate, còn Pod cũ qua controller rollout.

**Rủi ro:** latest revision không đồng nghĩa **all active instances** dùng digest mới. Một service có thể vừa có traffic distribution vừa có jobs/tasks background.

### 27.2. Các chứng cứ phải rà

- Current revision/task/Pod images **theo từng instance hoặc execution** do provider API cho phép.
- Traffic weights/routing/ingress, background jobs/task triggers.
- Mốc deploy/reconcile/start/stop và status của revisions/tasks cũ.
- Image digest subject của bản đã ký và scanner/SBOM.
- Cloud audit actor đã tạo/đổi traffic weights hoặc rollback.
- IAM/service identity, secrets version và outbound permissions của cả old/new revisions.
- Alert/HTTP trace CNI/cloud resource access trong vulnerability window.
- Registry retention/manifest provenance của I-OLD dù tag đã trỏ I-NEW.

### 27.3. Quyết định

Nếu old revision vẫn nhận traffic và image có CVE critical chưa chấp nhận rủi ro, Security/Service owner có thể yêu cầu điều chỉnh traffic, disable old revision hoặc sửa task rollout. **Thực hiện theo runbook có quyền**, không dùng lệnh thay đổi ở bài lab. Sau mitigation, phải **readback effective traffic + active revisions/tasks + digest**; không chỉ dựa vào yêu cầu “deploy succeeded”.

### 27.4. Khác biệt với Kubernetes

- Kubernetes có Pod UID/containerID/ReplicaSet; managed application service thường có revision/execution ID thay thế.
- Không có quyền node-shell/CRI không phải lỗ hổng cần tự bypass; phải thu evidence từ provider API/audit/telemetry và hỗ trợ chính thức.
- Shared responsibility: provider vận hành host theo sản phẩm; khách hàng chịu **image provenance, release mapping, traffic/config, IAM, app/data impact**.

## 28. Runbook đáp ứng sự cố: containment, eradication, recovery

### 28.1. Bốn luồng có thể chạy song song

```mermaid
flowchart TD
    DET["Detection + incident commander"] --> PRES["Preserve evidence"]
    DET --> SCOPE["Scope artifacts / Pods / owners / impact"]
    DET --> CONT["Authorized containment: traffic/IAM/isolation"]
    PRES --> REB["Trusted rebuild and signer/source verification"]
    SCOPE --> REB
    CONT --> REB
    REB --> DEP["Controlled deployment of approved immutable digests"]
    DEP --> VALID["Runtime imageID/traffic/roles readback"]
    VALID --> MON["Elevated monitoring + incident closure"]
```

Không bắt buộc bảo tồn mọi file trước containment nếu việc chậm trễ gây thiệt hại nghiêm trọng; incident commander cân bằng chứng cứ với giảm thiểu tổn thất và ghi quyết định.

### 28.2. Triage ban đầu

1. Xác định alert nguồn nào, event time/ingest time, severity/confidence và rule/sensor version.
2. Ghi cluster/account/region/namespace/Pod UID/full container ID, imageID và mọi containers liên quan.
3. Dựng release evidence: source commit, CI run/builder, OCI index/manifest/config, signer/attestation, registry audit, deploy/revision history.
4. Xác định **artifact nghi ảnh hưởng** và những workload đang/historically dùng nó qua Pod/runtime/revisions/tasks, kể cả jobs ngắn hạn.
5. Đánh giá privileges/secrets/network/data để ước lượng blast radius; không khẳng định exfil chỉ từ quyền được cấp.
6. Xác định owner, incident commander, approver và các đường phối hợp Platform/Release/IAM/SOC/Data.
7. Thu và bảo vệ logs/artifacts/snapshots trong cửa sổ thời gian phù hợp.
8. Đặt hypotheses và ghi verified/unknown, tránh báo “artifact clean” vì thiếu alert.

### 28.3. Containment options theo loại rủi ro

| Rủi ro xác định | Hướng containment có thể cân nhắc | Lưu ý |
|---|---|---|
| Image nghi độc hại đang chạy | Cô lập workload/network, dừng traffic, rollout digest sạch | Không xóa evidence trước khi cần nếu an toàn |
| Registry token bị lộ | Revoke/rotate credential, khóa push/tag permissions | Audit các artifact đã push trong compromise window |
| Signing identity bị nghi chiếm | Suspend signer trust/rotation, kiểm attestations | Signature toán học vẫn có thể valid |
| Runtime IAM quá rộng | Thu hẹp role, revoke/rotate sessions/keys theo provider | Ứng dụng khác cùng role có thể bị ảnh hưởng |
| CVE critical trong index manifest | Rebuild, scan/sign theo platform, deploy digest mới | Kiểm mọi architecture/sidecars/Jobs |
| GitOps drift/rollback trái phép | Khôi phục desired state và audit actor | Cần biết trạng thái DB/schema compatibility |
| Public revision cũ | Update traffic weights hoặc disable old revision | Không suy từ latest revision |
| Metadata thiếu | SOC fallback, tăng log retention/historical capture | Không suppress high-severity events |

Các lựa chọn là **quyết định của đội có quyền**, không phải lệnh thực hành tự động. Một hành động xóa Pod có thể làm mất forensic evidence và không triệt tiêu state/credentials bị lộ.

### 28.4. Eradication không chỉ “xóa image khỏi registry”

Với supply-chain incident, eradication có thể cần:

- Sửa source/PR/workflow hoặc base image/dependencies.
- Rebuild trên runner/build environment đã được xác minh sạch.
- Rotation key/signing identity/push credentials và cập nhật trust policy.
- Cập nhật manifest/release pin digest, CI policy checks và registry IAM.
- Scan/provenance/review image cho **mọi platform và container**.
- Kiểm app/cloud IAM, secrets, network và dữ liệu có dấu bất thường.
- Quarantine artifact nghi ngờ có chủ đích và giữ forensic copy theo legal/IR policy.
- Giải quyết root cause thay vì chỉ thay tag `latest` hoặc khởi động lại workload.

### 28.5. Recovery và tiêu chí đóng sự cố

Một hệ thống chỉ được xem xét khôi phục đầy đủ khi:

1. Approved source/build/provenance/signing policy xác minh được **new immutable artifact digest**.
2. GitOps/Deployment/revision/task definition đã chuyển đúng digest/config.
3. **Toàn bộ active containers/tasks/revisions thuộc scope** đã được readback và không còn affected digest ngoài exception được phê duyệt.
4. Old traffic weights, background jobs, CronJobs và delayed queue executions đã được kiểm.
5. IAM/secrets/egress và related data exposure đã được đánh giá/khắc phục.
6. SOC telemetry/alerts hoạt động, không có critical enrichment gap chưa được xử lý.
7. Evidence được bảo tồn; timeline/owner/decision/residual risk được phê duyệt.
8. Bài học dẫn tới regression tests, key rotation/registry/policy improvements và owners/deadlines.

**Không dùng “Pod Running/Ready” làm bằng chứng đủ**. Pod có thể healthy trong khi image sai digest, revision cũ còn traffic hoặc runtime role quá rộng.

## 29. Thiết kế CI/CD phòng ngừa sự cố tương tự

### 29.1. Release gates theo chuỗi tin cậy

```mermaid
flowchart LR
    COMMIT["Protected source commit"] --> BUILD["Trusted builder / pinned dependencies"]
    BUILD --> SBOM["SBOM + CVE/secret scan"]
    SBOM --> SIGN["Sign artifact by immutable digest"]
    SIGN --> PROV["Attestation subject/build/source verification"]
    PROV --> REG["Registry protected publish + audit"]
    REG --> POLICY["Admission/deployment policy gates"]
    POLICY --> ROLLOUT["Canary + progressive rollout"]
    ROLLOUT --> READ["Runtime imageID/revision readback"]
    READ --> IR["Historical evidence + runtime monitoring"]
```

### 29.2. CI policy cần kiểm những gì?

| Gate | FAIL nếu | Ghi chú |
|---|---|---|
| Source provenance | Unreviewed commit/branch, unsafe build inputs | Repo/commit/workflow identity theo policy |
| Build provenance | Missing/untrusted builder/materials | Provenance phải được verify |
| SBOM | Thiếu SBOM theo yêu cầu hoặc mismatch subject | SBOM không tự proof runtime |
| Vulnerability | CVE vượt risk threshold không có exception | Scanner findings thay đổi theo thời gian |
| Signature | Missing/invalid/untrusted signer | Dùng identity/issuer/key pin |
| Digest matching | Artifact subject không khớp release | Xử lý OCI index/manifest mapping |
| Deployment manifest | Mutable tag hoặc unknown digest không được phép | Pin image refs, gồm sidecars/init |
| Kubernetes admission | Privileged/hostPath/unsafe IAM/secrets theo policy | Admission API/version/scope phải test |
| Release approval | GitOps/Helm values không đúng review | Drift detection sau deploy |
| Runtime readback | Old digest còn chạy ngoài canary/exception | Kiểm Pods/jobs/tasks/revisions |
| Telemetry | Không thu imageID/Pod UID/owner khi cần | Historical capture cho ephemeral Pods |
| Registry governance | Push/tag/delete IAM quá rộng, audit thiếu | Chặn sabotage tag/manifest history |

### 29.3. Những điều policy không tự thay thế

Một policy verify image signature có thể bảo vệ supply chain, nhưng không bảo đảm:

- Lệnh shell bất thường không xảy ra (app/sidecar có thể bị khai thác).
- HostPath/runtime socket không bị mount nếu không có Pod policy.
- IAM/cloud API role bị cấp quá quyền không được dùng để exfiltrate.
- Tag/digest mapping đầy đủ trong historical runtime telemetry.
- Không có public ingress/revision cũ.
- User data đã được backup/restore và thông báo đúng sau incident.

Vì vậy phải kết hợp **registry security, admission, Pod securityContext, secrets, IAM, runtime detection, CNI/CSI và IR** — đúng mục tiêu module DEVSECOPS_CONTAINER_SECURITY.

## 30. Đo chất lượng forensic readiness và lịch sử chứng cứ

### 30.1. Các chỉ số nên theo dõi

| SLI | Câu hỏi nó trả lời |
|---|---|
| Pod/container metadata coverage | % runtime events có full container ID + Pod UID đúng window |
| Per-container imageID coverage | Bao nhiêu regular/init/ephemeral instances có raw imageID được lưu |
| Digest type resolution | % imageIDs được resolve index/manifest/config một cách verified |
| Provenance verification coverage | % releases có subject/signer/builder/source policy verdict |
| Registry audit completeness | Có event push/tag/delete và principal trong retention window không |
| Deploy→runtime verification lag | Bao lâu từ rollout tới bằng chứng imageID/traffic thực |
| Historical deletion recovery | Có resolve Pods/Jobs đã xóa khi incident tới muộn không |
| Ownership routing completeness | % alerts có on-call trusted catalog/owner at event |
| Event ingestion/clock skew | Event time → ingest time, out-of-order/dropped events |
| False join rate | Bao nhiêu alerts từng bị gán nhầm Pod/digest/owner |
| Mean time to identify affected digest | Từ alert/CVE tới xác minh artifact và scope |
| Time to verified clean state | Từ containment tới readback không còn affected digest |
| Trust-policy drift detection | Signer/CI builder/registry permissions có thay mà không duyệt không |

**Không tự đặt giá trị SLO như 99.99%** nếu hệ thống chưa đo hoặc sensor/platform không hỗ trợ. Hãy nêu baseline, risk acceptance, coverage per runtime/namespace, alerts khi giảm và phương án fallback.

### 30.2. Historical snapshots cần chứa gì?

Đối với workloads ephemeral hoặc Pods bị xóa:

- Cluster identity + Pod UID/namespace/name/creation/deletion.
- OwnerReferences UID graph và release/revision identifiers.
- Full CRI container ID, container name/type, start/stop window, raw imageID/digest type.
- Source event/CRI/kubelet/Pod status snapshot collection time.
- CI build/provenance/signature/registry record references.
- Managed service catalog owner at event time và current on-call route.
- Evidence retention/immutability/access policy và sensitive data classification.

Không thu vô hạn toàn bộ env hoặc Secret volumes. Metadata đủ để xác định artifact/lifecycle không cần thu nội dung dữ liệu người dùng. Retention phải đủ qua incident detection window nhưng tuân thủ privacy/data policies.

### 30.3. Replay và dữ liệu đến muộn

Một event có thể đến SIEM sau khi Pod bị xóa hoặc source log bị trễ. Pipeline nên hỗ trợ:

1. Initial metadata list + Kubernetes watch/informer.
2. Historical snapshot thay vì chỉ cache Pod hiện tại.
3. Dùng event occurred time để join container lifetime.
4. Re-enrichment/replay khi provenance/registry/catalog evidence đến sau.
5. Mark `PARTIAL/AMBIGUOUS/CONFLICT` khi dữ liệu chưa thống nhất.
6. Giữ raw event references và audit lần sửa kết luận của analyst.
7. Alert nếu metadata capture bị mất trong node/CRI/sensor upgrade.
8. Khi không còn historical data, ghi **FORENSIC_GAP** chứ không lấp bằng state hiện tại.

## 31. Bảng kiểm để đóng chuỗi điều tra

### 31.1. Khẳng định artifact và build

- [ ] Image reference được lưu nguyên dạng tag/digest; tag không được coi immutable.
- [ ] Registry repository, index/manifest/config digest types được xác định khi có evidence.
- [ ] Có proof OCI index membership nếu runtime manifest khác CI index.
- [ ] CI run, builder identity, source commit, materials và build timestamps được lưu.
- [ ] SBOM/CVE scan gắn **subject digest**, không chỉ image tag.
- [ ] Signature/attestation được xác minh cryptographically theo trust policy version.
- [ ] Signer/issuer/workflow/source identities được so với allowlist tin cậy.
- [ ] Key/signing compromise window được xem xét, không chỉ signature valid.
- [ ] Registry push/tag/delete audit có retention và principal/timestamps.
- [ ] Không có missing evidence bị đổi thành PASS vô căn cứ.

### 31.2. Khẳng định workload đã chạy gì

- [ ] Đã xác định cluster/account/region, Pod UID hoặc execution/revision ID tương đương.
- [ ] Có full container ID và time window cho event liên quan.
- [ ] Ghi imageID **đúng container** app/init/sidecar/ephemeral.
- [ ] Có ownerReferences/controller UIDs hoặc managed service revision/task mapping.
- [ ] Deployment/Helm/GitOps history đã được phân biệt với runtime truth.
- [ ] Rollout/canary/old ReplicaSets/Job/CronJob/revisions được rà soát.
- [ ] Không dùng image tag hiện tại gán ngược cho Pod cũ đã xóa.
- [ ] Có snapshot lịch sử hoặc ghi rõ FORENSIC_GAP.
- [ ] Nếu có nhiều node platforms, mọi manifest/index mapping được kiểm.
- [ ] Current owner và ownerAtEventTime được định danh từ nguồn tin cậy.

### 31.3. Chứng cứ và phản hồi

- [ ] Raw alerts, audit logs, manifest/registry evidence được bảo toàn theo quyền.
- [ ] Mỗi claim ghi nguồn, thời gian UTC, mức confidence và người xác minh.
- [ ] Clock skew/late events/dedup không làm join sai Pods.
- [ ] Sensitive logs/Secrets được redact, evidence store có ACL/retention/immutability.
- [ ] Containment có incident commander/change approval, phù hợp mức rủi ro.
- [ ] Không pull/run image nghi nhiễm trên host đáng tin chỉ để “kiểm thử”.
- [ ] Signing/CI/registry IAM được rotate/review nếu nghi mất trust.
- [ ] New image được build từ source/builder đáng tin, scan/sign/publish theo digest.
- [ ] Đã readback effective imageID và traffic/tasks của **toàn phạm vi**.
- [ ] Không còn affected digests/revisions ngoài ngoại lệ đã duyệt.
- [ ] IAM/secrets/network/data impact được đánh giá, không chỉ image layer.
- [ ] Có regression tests, monitoring và lessons-learned owners/deadlines.
- [ ] Báo cáo nêu rõ VERIFIED/PARTIAL/UNKNOWN/CONFLICT/EXCEPTION cho các phần còn thiếu.

## 32. Vai trò, phê duyệt và truyền thông trong sự cố chuỗi cung ứng

### 32.1. Ma trận trách nhiệm

| Hoạt động | Responsible | Accountable | Consulted |
|---|---|---|---|
| Xác nhận runtime alert/time window | SOC, Runtime Monitoring | Incident commander | Platform/App |
| Historical Pod/CRI imageID mapping | Kubernetes Platform/Telemetry | Platform owner | SOC |
| Build/source/provenance review | Release/Build Engineering | Release owner | Security/App |
| Signer/key/builder trust compromise | Supply-chain Security | Security lead | CI/KMS/Provider |
| Registry push/tag/delete audit | Registry/Cloud Platform | Platform owner | Release/Security |
| Controller/release/service owner mapping | Service Catalog/App Platform | Service owner | SOC |
| CVE impact và dữ liệu | Security/App/Data | Incident commander | SRE/IAM |
| Containment, traffic/IAM isolation | SRE/Platform/IAM | Incident commander | App/Security |
| Clean rebuild và ký release mới | App/Release | Release owner | Security |
| Readback active imageIDs/revisions | Platform/SRE | Service owner | SOC |
| Evidence preservation/legal hold | IR/Forensics | Incident commander | Legal/Privacy |
| Postmortem, policy improvements | App/Platform/Security | Service/Security owner | Các nhóm liên quan |

Tổ chức có thể dùng cơ cấu khác, nhưng cần **một incident commander**, người có quyền phê duyệt thay đổi production, người bảo quản chứng cứ và người quyết định chấp nhận rủi ro. Kubernetes `ownerReferences` mô tả API objects, **không thay thế** service catalog hoặc người chịu trách nhiệm.

### 32.2. Mẫu thông báo sự cố (không chứa secrets)

```text
INCIDENT_ID: IR-CONTAINER-...
STATE: INVESTIGATING / CONTAINED / RECOVERING / CLOSED
SEVERITY: ...             UTC_WINDOW: ...
OBSERVATION: <raw sensor fact, not speculative cause>
CLUSTER_OR_CLOUD_SERVICE: ...
POD_UID / EXECUTION_ID: ...
FULL_CONTAINER_ID / CONTAINER_NAME: ...
RAW_IMAGE_ID / DIGEST_TYPE: ...
OCI_INDEX_MEMBERSHIP: VERIFIED / PARTIAL / UNKNOWN
CI_BUILD / SOURCE_COMMIT / BUILDER: ...
PROVENANCE / SIGNER_POLICY: ...
DEPLOYMENT / CONTROLLER_UID / REVISION: ...
AFFECTED_ACTIVE_AND_HISTORICAL_WORKLOADS: ...
OWNER_AND_VERIFIED_ONCALL: ...
POTENTIAL_DATA/IAM/NETWORK_IMPACT: ...
CONTAINMENT_AND_CHANGE_ID: ...
EVIDENCE_STORAGE_REFERENCE: <restricted access, no raw secrets>
MISSING_EVIDENCE_OR_CONFLICTS: ...
NEXT_ACTION_AND_OWNER: ...
```

Không gửi CI token, key, registry pull secrets hoặc thông tin cá nhân không cần thiết qua chat/ticket rộng. Nếu thiếu digest thì ghi `UNKNOWN`, **không đoán** digest từ tag hiện tại.

## 33. Các hiểu lầm phổ biến

**“SHA-256 digest chính là chữ ký.”** Không. Digest xác định bytes; chữ ký/provenance xác minh nguồn và trust policy.

**“Image index digest phải bằng manifest digest.”** Không. Index và platform manifest là objects khác.

**“Config digest trong Docker local cache chắc chắn là manifest digest đã ký.”** Không. Phải xác định media type và nguồn identity.

**“Image tag `stable` không thay đổi.”** Không mặc định. Tag có thể mutable, cần lịch sử registry.

**“Khi tag đổi, mọi container đang chạy tự chuyển digest.”** Không. Pod/container có runtime image đã pull; Pod mới có thể pull digest mới.

**“CI xanh nghĩa production đang chạy đúng artifact đó.”** Không. Cần per-container imageID/revision/traffic readback.

**“Provenance JSON có builder field là tin cậy.”** Chưa. Cần verify chữ ký, subject, source và builder policy.

**“Chữ ký valid thì signer chắc chắn chưa từng bị lộ.”** Không. Trust có thể bị thu hồi/điều chỉnh sau compromise.

**“SBOM PASS có nghĩa image không có lỗ hổng.”** Không. Findings phụ thuộc scanner, thời điểm và đầy đủ SBOM.

**“CVE package hiện diện chứng minh exploit thành công.”** Không. Cần behavior, exposed code path và impact evidence.

**“ImageID bắt đầu bằng `sha256` nghĩa đó là signed OCI index.”** Không. Có thể là manifest/config/runtime-specific ID.

**“Một Pod chỉ có một digest.”** Không. App, init, sidecar, debug có image riêng.

**“Pod name đủ cho correlation.”** Không. Pod UID và container ID có vòng đời riêng, name có thể tái dùng.

**“Container restart giữ nguyên container ID.”** Không. Container instance mới thường có ID mới.

**“Deployment spec đổi image tức không còn Pod cũ.”** Không. Có thể còn ReplicaSet/canary/Job/old revision.

**“Helm/GitOps revision là immutable full forensic ledger.”** Không. Có drift, retention/GC và data không bao phủ runtime.

**“Pod bị xóa nghĩa không còn bằng chứng/hậu quả.”** Không. Historical logs/registry/CI/IAM/DB và side effects còn.

**“Kubernetes Event Pulled chứng minh image signature được verify.”** Không. Image pull lifecycle khác signing trust.

**“Kubernetes Audit pods/exec ghi toàn bộ shell commands.”** Không tự động. Cần process/session telemetry phù hợp.

**“Cosign verify PASS chứng minh runtime app không bị RCE.”** Không. Cần Pod security, IAM, network và runtime monitoring.

**“Xóa image khỏi registry làm tất cả Pods đang chạy image đó biến mất.”** Không. Registry, cache và runtime containers có lifecycle riêng.

**“Một Fargate/Cloud Run revision mới làm mọi old task dừng ngay.”** Không mặc định. Cần traffic/task/revision readback.

**“Không có host-root access trong serverless thì không thể điều tra.”** Không. Dùng provider APIs/audit/runtime identity/revision logs và support.

**“Không có event runtime khác nghĩa attacker không làm gì.”** Không. Sensor coverage, drops và time window có giới hạn.

**“Có thể join theo ingestion timestamp của SIEM thay event time.”** Không đủ. Event có thể đến muộn và Pod đã thay.

**“Một matchCount=2 chọn record mới nhất là đúng.”** Không. Phải giữ AMBIGUOUS cho tới khi evidence phân giải.

**“Rollback về image cũ luôn an toàn.”** Không. Bản cũ có thể CVE hoặc không tương thích DB/signing policy.

**“Xóa Pod ngay là cách preserve tốt nhất.”** Không. Có thể làm mất overlay/runtime evidence; containment và preservation cần cân bằng.

**“Chỉ cần ký image, bỏ admission/runtime scanning.”** Không. Supply chain chỉ là một lớp của DevSecOps.

**“Sau khi thay tag mới, không cần kiểm imageID runtime.”** Không. Chính runtime truth mới chứng minh bản vá đã chạy.

## 34. Câu hỏi ôn tập và đáp án

1. **Tag và digest khác nhau thế nào?**  
   Tag là một reference có thể đổi; digest xác định OCI object bytes.
2. **OCI image index và manifest khác nhau ở đâu?**  
   Index tham chiếu manifests của các platforms; manifest tham chiếu config/layers.
3. **Tại sao CI index digest và runtime digest có thể khác?**  
   Runtime thường chọn platform manifest từ index; cần verify membership.
4. **Image config digest có thay manifest digest không?**  
   Không; đây là blob khác với media type và role riêng.
5. **Digest chứng minh ai build artifact không?**  
   Không; cần trusted provenance, signing identity và policy verification.
6. **Attestation cần kiểm trường nào?**  
   Subject digest, predicate/schema, builder/source/materials, signer trust và policy.
7. **SBOM có thay provenance không?**  
   Không; SBOM tập trung components, provenance là nguồn và quy trình build.
8. **Signature hợp lệ nhưng CI signer nghi bị lộ thì sao?**  
   Giữ risk UNKNOWN/SUSPECT, xem compromise window, key rotation và source/build evidence.
9. **Có thể tra tag hiện tại để xác nhận artifact chạy hôm qua không?**  
   Không; cần imageID/historical registry audit.
10. **Pod UID khác Pod name như thế nào?**  
    UID gắn với một API object lifetime; name có thể được sử dụng lại.
11. **Container restart có đổi Pod UID không?**  
    Không nhất thiết; nhưng container ID thường đổi.
12. **Join runtime event nên dùng gì?**  
    Cluster identity, full container ID, Pod UID và event time.
13. **Trong Pod nhiều container, kiểm digest nào?**  
    Digest của container gây event, kể cả init/sidecar/ephemeral.
14. **Owner chain của Deployment Pod?**  
    Pod → ReplicaSet → Deployment.
15. **Owner chain của CronJob Pod?**  
    Pod → Job → CronJob khi Job được tạo bởi CronJob.
16. **OwnerReferences có xác định on-call được không?**  
    Không; cần trusted service catalog/release mapping.
17. **Helm history có đầy đủ runtime imageID không?**  
    Không; nó chủ yếu phản ánh release metadata.
18. **GitOps sync success bảo đảm mọi Pod chạy image mới không?**  
    Không; cần rollout/traffic/imageID readback.
19. **Pod đã bị xóa phải tìm imageID ở đâu?**  
    Historical Pod/CRI/telemetry snapshots và CI/registry mapping nếu còn.
20. **Kubernetes Event và Audit khác nhau thế nào?**  
    Event mô tả resource lifecycle; Audit ghi API requests theo audit policy.
21. **Kubernetes Audit `pods/exec` có chứa mọi command không?**  
    Không tự động.
22. **Build, push, sign, deploy, start có cùng timestamp không?**  
    Không; lưu từng mốc theo UTC.
23. **Event đến muộn ảnh hưởng correlation ra sao?**  
    Phải join bằng occurred time, không bằng lúc SIEM nhận log.
24. **Có short container ID mà không có full ID thì sao?**  
    Thu thêm evidence, giữ PARTIAL/AMBIGUOUS.
25. **Registry tag overwrite có làm Pod hiện tại đổi image tự động không?**  
    Không mặc định; runtime container vẫn chạy image đã pull.
26. **CVE multiarch phải đánh giá thế nào?**  
    Resolve index/platform manifests, SBOM/scanner và runtime node/platform.
27. **Vì sao Job đã kết thúc vẫn cần điều tra?**  
    Side effects trên dữ liệu/IAM có thể tồn tại sau Pod xóa.
28. **Trách nhiệm image trust trong serverless thuộc ai?**  
    Customer/Release/Security theo product contract; provider quản host trong phạm vi dịch vụ.
29. **Khi nào kết luận affected digest đã bị loại?**  
    Sau readback toàn bộ active workloads/tasks/revisions/traffic trong scope.
30. **Có nên rollback nếu chưa review DB schema compatibility?**  
    Không; phải có data/service owner và recovery plan.
31. **Evidence thiếu có thể ghi VERIFIED không?**  
    Không; ghi PARTIAL/UNKNOWN/CONFLICT với next action.
32. **Kiểm soát chính chống tag mutation?**  
    Pin digest, registry IAM/immutability/audit và signing/provenance gate.
33. **Bảo vệ raw evidence như thế nào?**  
    Secure store/ACL, provenance/hash/custody khi cần, ticket bản đã redact.
34. **Ai duyệt containment ảnh hưởng production?**  
    Incident commander/người có quyền theo runbook.
35. **Mục tiêu của chuỗi truy vết?**  
    Xác minh đúng artifact được build/phát hành/chạy ở đâu/khi nào, blast radius, owner và clean recovery state.

## 35. Tài liệu tham khảo chính thức

Đối chiếu **đúng phiên bản** của Kubernetes, container runtime, registry, CLI và chính sách tin cậy đang triển khai; tên field/cách ký có thể thay đổi.

### 35.1. OCI image và registry

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Index, manifest, config và layer digests.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry/manifest APIs.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Tags, digests, imagePullPolicy.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet/CRI.
- [Docker — Image Inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — Local image metadata.
- [Skopeo](https://github.com/containers/skopeo) — Read OCI image metadata theo quyền.

### 35.2. Provenance, signing, SBOM

- [SLSA Framework](https://slsa.dev/) — Supply-chain assurance.
- [SLSA Provenance v1](https://slsa.dev/spec/v1.0/provenance) — Builder, materials, subject.
- [in-toto Attestation](https://github.com/in-toto/attestation) — Predicate statements và DSSE.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Artifact signing/verification.
- [Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) — Signature policies/CLI.
- [SPDX](https://spdx.dev/) — Software Bill of Materials.
- [CycloneDX](https://cyclonedx.org/) — SBOM metadata.

### 35.3. Kubernetes và lịch sử triển khai

- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID và container statuses.
- [Kubernetes — Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — ownerReferences.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rollout/ReplicaSets.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job lifecycle.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Schedule/batch.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit events.
- [Kubernetes — Events API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/) — Object lifecycle Events.
- [Helm — History](https://helm.sh/docs/helm/helm_history/) — Helm revision metadata.

### 35.4. Runtime detection, IR và shared responsibility

- [Falco Documentation](https://falco.org/docs/) — Runtime detection rules/events.
- [Tetragon Documentation](https://tetragon.io/docs/) — Kernel/process observability.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — Correlation attributes.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response guidance.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.

## 36. Bài tập tổng hợp và kết luận

**Bài tập:** chọn một ca tag overwrite, compromised signer, multiarch CVE hoặc revision cũ vẫn nhận traffic. Dùng **dữ liệu JSON giả hoặc môi trường được cấp quyền đọc**, tạo phiếu:

```text
Incident ID / severity / commander: ...
Raw event source + eventTime/ingestTime UTC: ...
Cluster/namespace/Pod UID or managed task/revision: ...
Full container ID + app/init/sidecar name: ...
Container start/stop + raw runtime imageID: ...
Declared reference + index/manifest/config digest type: ...
Verified OCI index membership: ...
Registry push/tag/delete audit event IDs: ...
Source commit + CI build run + builder identity: ...
Provenance subject/predicate + signature/trust policy: ...
SBOM/CVE affected artifact and platform: ...
Deployment/ReplicaSet/Job/CronJob UIDs or revision/traffic: ...
Historical/active affected workloads: ...
OwnerAtEventTime + current verified on-call route: ...
IAM/secrets/network/data impact evidence: ...
Containment/approval/changeId/time: ...
Evidence store refs, redaction and custody: ...
Clean rebuild/release + rollback compatibility: ...
Post-recovery runtime digest and traffic readback: ...
Remaining gaps + VERIFIED/PARTIAL/UNKNOWN/CONFLICT: ...
```

**Tiêu chí đạt:** chỉ ra **đúng container instance, đúng digest type, đúng build/approval chain và đúng lịch sử rollout tại thời điểm sự cố**, nêu owner/impact, chứng minh clean recovery hoặc ghi rõ những khoảng không thể xác minh. Không chạy image nghi nhiễm, không xóa Pods/registry artifacts và không thay production chỉ để hoàn thành lab.

**Ghi nhớ:** *Đừng để tag hiện tại thay thế image đã chạy, đừng để signature thay thế xác minh builder/source, và đừng để Deployment template mới thay thế runtime imageID lịch sử.* Một chuỗi DevSecOps có thể ứng phó sự cố phải kết nối **OCI digest + provenance/trust + CI/registry audit + deployment/Pod UID/containerID + event time + verified owner**, bảo tồn được evidence và xác nhận recovery bằng những artifact thực còn chạy.
