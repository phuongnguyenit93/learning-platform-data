# Ngừng sử dụng image hết hỗ trợ và quản lý ngoại lệ khẩn cấp

Một image chạy ổn định trong nhiều năm không có nghĩa nó còn được cập nhật bảo mật. Ứng dụng có thể vẫn đáp ứng SLO, scanner không báo CVE mới, Pod vẫn `Ready`, nhưng **base OS, ngôn ngữ runtime, thư viện hoặc image upstream đã hết vòng đời hỗ trợ**. Khi không còn nguồn phát hành bản vá đáng tin, rủi ro tích lũy không thể được xử lý đơn thuần bằng việc khởi động lại container hay bật thêm runtime monitoring. Trong tình huống cần hotfix khẩn, tổ chức đôi khi phải **chấp nhận ngoại lệ có phạm vi và thời hạn** — nhưng đó là quyết định quản trị rủi ro, không phải cơ chế tắt mọi cổng kiểm soát.

Bài này thuộc chương **Cập nhật và khắc phục** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Bài nối các năng lực build, SBOM, vulnerability scanning, image signing/provenance, registry promotion, Kubernetes admission, least-privilege runtime và incident response thành quy trình: **phát hiện image không còn hỗ trợ → phân tích ảnh hưởng → thay thế có kiểm chứng → ngăn tái sử dụng → xử lý ngoại lệ khẩn cấp → thu hồi và hậu kiểm**.

> **Nguyên tắc:** `No known CVEs` không đồng nghĩa `supported`. Một image có thể không có finding vì database hoặc scanner thiếu dữ liệu, trong khi upstream đã ngừng cung cấp bản vá. Ngược lại, một image đang được hỗ trợ vẫn có thể có CVE nghiêm trọng chưa được khắc phục. Hai tín hiệu phải được kiểm tra **độc lập**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích EOL/EOS (*end of life/end of support*) ở các lớp base OS, runtime, framework, dependency và image publisher; phân biệt vòng đời hỗ trợ với tuổi image và CVE score.
2. Lập inventory image thực tế theo workload, namespace, OCI digest, SBOM, provenance, owner, môi trường và tình trạng hỗ trợ từ nguồn có thẩm quyền.
3. Định nghĩa chính sách chặn phát hành mới từ image không còn hỗ trợ, bao gồm xử lý trạng thái **UNKNOWN** và khả năng registry/scanner không sẵn sàng.
4. Thiết kế đường thay thế từ base image mới, rebuild, quét, ký, promote, rollout, quan sát và rollback an toàn cho Docker/Kubernetes.
5. Đánh giá tác động của multi-arch manifests, mutable tags, pull cache, imageID, controller templates, init containers và CronJobs khi xác nhận đã ngừng sử dụng image cũ.
6. Viết hồ sơ ngoại lệ khẩn cấp có **scope hẹp, immutable digest, người phê duyệt độc lập, TTL, kiểm soát bù trừ, rollback và bằng chứng**.
7. Thực hiện ba lab an toàn: kiểm kê Kubernetes chỉ đọc, mô phỏng quyết định cho/không cho image bằng dữ liệu giả, và diễn tập thay thế/rollback bằng manifest lab không cần can thiệp production.
8. Chứng minh ngoại lệ đã hết hiệu lực và image cũ **không còn được triển khai**, không chỉ nhìn một pipeline màu xanh hoặc một Deployment có image tag mới.

## 1. Vì sao image hết hỗ trợ là rủi ro khác với CVE?

### 1.1 Các tầng vòng đời độc lập

```mermaid
flowchart TD
    S["Source code + dependencies"] --> B["Builder / CI"]
    O["Base OS + package repositories"] --> B
    R["Language runtime / framework"] --> B
    B --> I["OCI image + manifest/digest"]
    I --> REG["Registry"]
    REG --> K["Kubernetes Deployment/Job/Pod"]
    L["Support status từ vendor/upstream"] -.-> O
    L -.-> R
    L -.-> I
    SB["SBOM + CVE intelligence"] -. "Bằng chứng riêng biệt" .-> I
    SIG["Signature / provenance"] -. "Bằng chứng tính toàn vẹn" .-> I
```

| Tầng | Ví dụ tình trạng cần xác minh | Vì sao một lớp đạt chưa đủ? |
| --- | --- | --- |
| Distribution/base OS | Bản OS hoặc tập package repository đã hết security updates | Ứng dụng có thể dùng runtime còn hỗ trợ nhưng OS không được vá |
| Language runtime | Phiên bản runtime đã qua security maintenance window | Image OS mới không làm runtime EOL được hỗ trợ trở lại |
| Framework/dependencies | Phiên bản framework không còn nhận bản vá | Scanner không biết mọi lỗ hổng chưa công bố |
| Image publisher | Image repository bị archive, chuyển vendor hoặc ngừng publish | Base OS chưa EOL nhưng vendor image không cung cấp updates |
| Builder/toolchain | Compiler/BuildKit/CI base bị bỏ hỗ trợ | Artifact mới vẫn được tạo bằng toolchain yếu |
| Deployment artifact | Digest cũ còn chạy dù repository tag đã đổi | Tags không phải identity bất biến của code đang chạy |

**EOL** không phải một trường có giá trị toàn cầu cho mọi image: các vendor có thể dùng *general availability*, *maintenance*, *security support*, *extended support*, *end of maintenance*, *EOS* và *EOL* với ý nghĩa khác nhau. Tổ chức phải có **support policy** định nghĩa thời điểm phải chuyển phiên bản; nếu có extended support, cần chứng minh entitlement, nguồn nhận security fixes và thời gian hiệu lực. Không gọi “được hỗ trợ” chỉ vì vẫn pull được image từ registry.

### 1.2 Những nhận định sai thường gặp

| Nhận định | Vấn đề |
| --- | --- |
| “Scanner báo 0 CVE thì image được hỗ trợ.” | Không có finding khác với vendor còn duy trì bản vá |
| “Image mới build hôm qua nên không EOL.” | Build mới có thể dùng base/runtime cũ |
| “OCI label created mới chứng minh security support.” | Build timestamp không phải vendor lifecycle statement |
| “Đổi tag từ `old` sang `stable` là đã vá.” | Mutable tag có thể cùng digest hoặc trỏ artifact khác không được duyệt |
| “Pin digest là tự cập nhật.” | Digest bất biến; muốn vá phải đổi reference sang digest đã rebuild/verify |
| “Không deploy mới nữa là mọi Pod cũ biến mất.” | Admission kiểm soát request mới; Pod/Deployment đang chạy có thể tiếp tục tồn tại |
| “EOL rồi nhưng monitor Falco là đủ.” | Detection không tạo ra upstream patches hay loại bỏ attack surface |
| “Một image ứng dụng có mỗi base OS.” | Multi-stage build, distroless, static binary, runtime embedded tạo thành phần phức tạp |

## 2. Các loại chứng cứ về hỗ trợ và độ tin cậy

### 2.1 Không suy luận EOL từ image tag

Một image có thể được tham chiếu bằng:

```text
registry.example.invalid/payments/api:stable       # Mutable tag, không phải bằng chứng hỗ trợ
registry.example.invalid/payments/api@sha256:...    # Immutable digest reference
```

**Digest** là checksum của một OCI manifest hoặc image index (manifest list) theo reference; với multi-architecture image, digest index và digest manifest platform-specific có thể khác nhau. `.spec.containers[].image` thường là **requested reference**, còn `.status.containerStatuses[].imageID` là **runtime-reported image identity**; format có thể thay theo CRI/runtime. Khi đối chiếu, chuẩn hóa reference và platform, đừng so trực tiếp hai chuỗi rồi kết luận image sai.

Các trường như `org.opencontainers.image.created`, `revision`, `source` hoặc `version` là thông tin publisher có thể khai báo, **không thay** chứng nhận vòng đời hay security updates. Cần nối metadata với **repo/commit, image digest, SBOM, provenance, signer và vendor support matrix**.

### 2.2 Bằng chứng ưu tiên theo nguồn

| Nguồn | Trả lời câu hỏi | Độ tin cậy và hạn chế |
| --- | --- | --- |
| Vendor/upstream lifecycle notice | Phiên bản OS/runtime được hỗ trợ đến khi nào? | Ưu tiên tài liệu chính thức gắn đúng edition/support tier |
| Security advisories/repository | Có bản vá cho package trong nhánh này không? | Cần kiểm tra vendor backports; version string có thể không tăng theo upstream |
| Registry image publisher | Repo còn duy trì, đã chuyển tên hay archive? | Có tag mới không chứng minh branch cũ được vá |
| SBOM (SPDX/CycloneDX) | Artifact chứa các components/versions nào? | Chất lượng và tính đầy đủ của SBOM cần xác minh |
| Vulnerability scanner | Có finding nào dựa trên DB/rule đang dùng? | `unknown` hoặc DB stale không phải “0 CVE” |
| Image signature/provenance | Artifact do pipeline/signer tin cậy nào tạo? | Signed image vẫn có thể dùng base EOL |
| Runtime inventory | Digest nào đang thực sự chạy, ở namespace/node nào? | Pod status thay theo restart và scale; cần snapshot thời gian |
| GitOps/deployment repo | Controller nào sẽ tiếp tục tạo Pod từ image nào? | Repo có thể chưa phản ánh drift/out-of-band resources |

**Ví dụ:** vendor có thể backport sửa một CVE vào bản package với số phiên bản không khớp bản upstream “patched” scanner kỳ vọng. Khi triage, kiểm tra vendor advisory/OVAL/distro feed thay vì chỉ so semantic version. Tuy nhiên **backport của một CVE** không biến một nhánh đã hết support thành được hỗ trợ vô thời hạn.

### 2.3 Mô hình ba verdict về trạng thái hỗ trợ

| Verdict | Ý nghĩa | Triển khai production mới |
| --- | --- | --- |
| `SUPPORTED` | Có bằng chứng phù hợp về support và security maintenance cho các thành phần trọng yếu | Còn phải vượt scan, signature, policy khác |
| `UNSUPPORTED` | Upstream/vendor xác nhận hết security support hoặc không còn kênh vá hợp lệ | HOLD/BLOCK, chỉ ngoại lệ được duyệt đúng phạm vi |
| `UNKNOWN` | Thiếu SBOM, thiếu mapping, vendor statement mơ hồ, scanner/source unavailable | HOLD để bổ sung bằng chứng; không tự gán supported |

Không coi `UNKNOWN` và `UNSUPPORTED` là cùng nguyên nhân: cái đầu là **chưa biết**, cái sau là **đã xác minh không còn hỗ trợ**. Cả hai có thể cần chặn promotion nhưng triage và remediation khác nhau.

## 3. Định nghĩa một chính sách ngừng sử dụng có thể thi hành

Một chính sách tốt phải có: đối tượng, điều kiện, grace period hợp lý, người sở hữu, hành vi của cổng kiểm soát, ngoại lệ và cách kiểm chứng. Đề xuất tiêu chuẩn:

1. **Policy scope:** tất cả image ứng dụng, init/sidecar, Job/CronJob, DaemonSet/StatefulSet và image hạ tầng thuộc phạm vi tổ chức.
2. **Support sources:** ánh xạ base OS/runtime/framework/image publisher tới nguồn lifecycle được duyệt, lưu `checkedAt`, `sourceVersion`, `supportUntil` và support entitlement.
3. **SLA chuyển đổi:** phân loại theo criticality và tác động; không áp cùng deadline máy lab và dịch vụ nhạy cảm.
4. **Enforcement:** ở CI/promotion và Kubernetes admission, không cho new production workload từ digest không được duyệt; với workload đã chạy, theo dõi remediation deadline riêng.
5. **Unknown handling:** không có bằng chứng đáng tin thì HOLD; nếu dependency outage cần quy trình degraded riêng, **không** coi offline là `SUPPORTED`.
6. **Exceptions:** rule ID, digest, namespace, workload, TTL, reviewer, bù trừ, owner và auto-revoke.
7. **Inventory và reconciliation:** liên tục đối soát artifact references, Pod runtime imageIDs và controller desired state.
8. **Evidence:** lưu quyết định/chính sách/version/approval và kết quả positive/negative tests.

### 3.1 Tiêu chuẩn chấp nhận image mới

```mermaid
flowchart TD
    A["Image digest candidate"] --> B{"Đã xác minh nguồn + SBOM?"}
    B -- "Không" --> U["UNKNOWN → HOLD"]
    B -- "Có" --> C{"Lifecycle support verified?"}
    C -- "SUPPORTED" --> D{"Scan + signature + provenance + runtime policy PASS?"}
    C -- "UNSUPPORTED" --> E{"Exception đúng scope và còn hạn?"}
    C -- "UNKNOWN" --> U
    E -- "Không" --> F["BLOCK"]
    E -- "Có" --> G["Conditional allow + audit + compensating controls"]
    D -- "Không" --> F
    D -- "Có" --> H["Promote → Deploy → Observe"]
```

Sơ đồ là **logic tổ chức**, không phải trạng thái tự có của Kubernetes. Ngay cả khi ngoại lệ EOL còn hạn, các điều kiện khác như **image signature, Secret exposure, privileged Pod** có thể tiếp tục DENY. “Được ngoại lệ EOL” không biến image thành được hỗ trợ.

### 3.2 Cần nêu rõ phạm vi thời gian

Một cảnh báo “sẽ hết support trong 30 ngày” và một image **đã EOL hôm nay** phải có quy trình khác nhau. Tổ chức nên thông báo trước, tạo migration PR, đặt SLA cho chủ sở hữu, và chặn ở điểm cutover được công bố. Với branch hỗ trợ extended maintenance, ghi entitlement/source patching; khi hợp đồng hết hạn, verdict phải được tính lại.

Đừng invent ngày EOL cho một image từ tên tag hay blog cũ. Ngày cần được xác minh trên nguồn chính thức **tại thời điểm quyết định**, gồm hỗ trợ của vendor cụ thể và edition.

## 4. Phát hiện image EOL đang ở đâu?

### 4.1 Đừng chỉ tìm Deployment

Các workload có thể chạy image đã bị loại khỏi CI:

- Pod tạo trực tiếp và Pod do **Deployment/ReplicaSet** tạo; Pod hiện hữu không tự đổi khi template được cập nhật.
- **StatefulSet, DaemonSet**, Job và CronJob (CronJob template có thể tạo Job mới sau nhiều tháng).
- **Init containers** và **ephemeral containers** dùng cho debug/incident (có thể có image cũ).
- Sidecar và containers được inject bởi mutating webhook; giá trị thực tế có thể khác manifest Git.
- Namespace thử nghiệm nhưng có kết nối production, runners/builders, các Pod hạ tầng có host privileges.
- Cache image trên node: một image layer còn trên disk **không đồng nghĩa** có Pod đang chạy nó; nhưng vẫn là phạm vi vệ sinh image/cache.

### 4.2 Ghép desired state và observed state

| Mặt dữ liệu | Cần lấy | Mục tiêu |
| --- | --- | --- |
| GitOps/Helm | Image refs, pinned digest, chart revision, Helm values, templates | Tìm **điều controller sẽ tạo tiếp theo** |
| Kubernetes spec | Pod/Deployment/Job/CronJob container refs | Xác định image được yêu cầu |
| Kubernetes status | Container `imageID`, restart/Pod UID/node | Xác định artifact được runtime báo đang chạy |
| Registry | Digest existence, signatures/attestations, lifecycle evidence | Biết artifact còn khả dụng và được tin cậy |
| SBOM/scanner | OS/runtime/framework/packages | Xác minh support và CVEs |
| Runtime/cluster audit | Workloads đang chạy, nodes chưa cập nhật, policy bypass | Bắt drift, canary và exceptions |

**Tuyệt đối tránh** chỉ chạy `grep old:tag` rồi xóa image khỏi registry: tag có thể đã di chuyển; image đang chạy có digest khác; cronjob/ReplicaSet template còn trỏ digest cũ và có thể gây rollout failures.

## 5. Sắp thứ tự khắc phục theo rủi ro

Mức độ ưu tiên không chỉ là “EOL trước hay CVE trước”, mà là **khả năng bị khai thác + tác động + khả năng khôi phục + thời gian không có bản vá**.

| Yếu tố | Câu hỏi | Tác động đến ưu tiên |
| --- | --- | --- |
| Internet-facing/egress | Pod có route tới untrusted networks không? | Tăng ưu tiên với attack surface mở |
| Quyền Linux/host | `privileged`, hostPath, runtime socket, root? | Tăng nguy cơ container→node |
| Workload identity | SA/cloud IAM có quyền gì? | Tăng blast radius khi compromise |
| Dữ liệu | Secret/PII/business-critical? | Tăng impact và yêu cầu IR |
| Known exploited vulnerability | Có advisory/khai thác thực tế, reachable code path? | Ưu tiên vá/cách ly ngay |
| Cửa sổ hỗ trợ | Mới sắp hết hạn hay đã nhiều quý không nhận patch? | Giảm thời gian được phép chờ |
| Khả năng thay thế | Có image mới tương thích hoặc cần refactor? | Định đường migration và compensating controls |
| Dependencies | Nhiều service cùng base image? | Sửa shared base pipeline có thể giảm rủi ro trên diện rộng |

**Nguyên tắc:** Không “cho qua EOL” vì scanner báo low CVSS; và không cần cố giả lập exploit để quyết định thay image. Ưu tiên dựa trên evidence và policy, còn phần khẩn cấp có thể áp biện pháp giảm phơi nhiễm **trước khi thay image**.

## 6. Lập kế hoạch ngừng sử dụng theo từng bước

### 6.1 Vòng đời khắc phục

```mermaid
flowchart LR
    INV["Inventory + EOL verification"] --> OWNER["Assign owner + deadline"]
    OWNER --> NEW["Choose maintained base/runtime"]
    NEW --> BUILD["Rebuild reproducibly + SBOM"]
    BUILD --> VERIFY["Scan + sign + verify provenance"]
    VERIFY --> TEST["Compatibility/security tests"]
    TEST --> PROMOTE["Promote digest qua registry"]
    PROMOTE --> ROLL["Canary/rolling update"]
    ROLL --> OBS["SLO + runtime monitoring"]
    OBS --> CHECK["Reconcile desired & live digests"]
    CHECK --> RETIRE["Block old digest + remove references"]
    CHECK -->|Có lỗi| REPAIR["Rollback sang digest đã duyệt hoặc sửa rồi rollout"]
    REPAIR --> TEST
```

**Không xóa image cũ khỏi registry hoặc prune node cache trước khi thiết kế rollback**: điều này có thể khiến Pod không khởi động được khi node khác cần pull. Nhưng **không dùng image EOL để rollback mặc định**: ưu tiên bản trước đó **vẫn được hỗ trợ và đã được xác minh**. Nếu bắt buộc rollback EOL trong sự cố, đó là **ngoại lệ khẩn cấp riêng có phê duyệt và thời hạn**, không phải hành vi tự động sau `kubectl rollout undo`.

### 6.2 Năm nhánh migration

| Nhánh | Khi dùng | Kiểm chứng thêm |
| --- | --- | --- |
| Rebuild trên base image được duy trì | App tương thích runtime hiện tại | OS package, CA roots, user/permissions, glibc/musl, image provenance |
| Nâng language runtime | Node/Python/Java/.NET runtime branch EOL | Runtime API/ABI, dependency lockfile, TLS, test suite, startup/GC |
| Đổi image publisher/vendor | Repository upstream ngừng phát hành | Trust roots, image provenance, package policies, registry credentials |
| Đổi kiến trúc/image tối giản | Từ distro cũ sang distroless/UBI/minimal | Không có shell/package manager, certs, UID, debug/forensic workflow |
| Di chuyển dịch vụ/đổi kiến trúc ứng dụng | Không có upgrade path được hỗ trợ | Stateful data migration, compatibility, downtime, fallback và monitoring |

Đừng “vá cho qua scanner” bằng cách xóa package metadata hoặc chặn scanner thấy thư viện. Nếu image static/distroless thiếu package manager database, cần kết hợp SBOM từ build, runtime version introspection, provenance và vendor advisories để đánh giá thành phần được nhúng.

### 6.3 Mẫu kế hoạch remediation có thể kiểm tra

```yaml
# Mẫu quản trị, KHÔNG phải Kubernetes object để kubectl apply.
remediationId: REM-2026-014
workload:
  cluster: staging-cluster
  namespace: invoice-staging
  kind: Deployment
  name: invoice-api
  currentImageDigest: "sha256:<old-digest>"
  targetImageDigest: "sha256:<signed-reviewed-new-digest>"
detected:
  status: UNSUPPORTED
  component: "example-runtime"
  branch: "example-EOL-branch"
  source: "vendor-life-cycle-link-reviewed-in-ticket"
owner: "invoice-team"
securityReviewer: "supply-chain-security"
plan:
  - "Choose maintained runtime and base"
  - "Rebuild + SBOM + scan + attestation"
  - "Run contract tests and compatibility tests"
  - "Stage canary, observe SLO and runtime alerts"
  - "Switch GitOps ref to verified digest"
  - "Block old digest after all controller references are removed"
targetDeadlineUtc: "2026-12-20T00:00:00Z"
rollback:
  approvedFallbackDigest: "sha256:<still-supported-fallback>"
  condition: "New release fails agreed SLO"
evidence:
  - "vendor lifecycle notice"
  - "signed SBOM/provenance + scan report"
  - "rollout status and imageIDs"
  - "policy negative test for retired digest"
```

Không điền digest giả vào production; cả image đích và fallback phải có nguồn rõ ràng và phù hợp với trust policy. Ví dụ ngày/nhánh ở trên hoàn toàn **giả lập**, không khẳng định runtime cụ thể đang EOL.

## 7. Rebuild an toàn: vì sao không sửa image tại chỗ?

### 7.1 Dockerfile và chuỗi cập nhật

Container image là artifact được tạo từ build steps; Kubernetes rollout image thường **thay Pod/container**, không “apt upgrade” vào filesystem của Pod hiện tại. Chạy `apt upgrade` bằng `kubectl exec` trong một Pod production:

- thay trạng thái runtime không nằm trong GitOps/attestation;
- writable layer không bền sau khi Pod bị thay;
- không cập nhật những Replica khác;
- có thể bỏ qua SBOM, image signing và kiểm thử bảo mật;
- làm mất reproducibility và khó điều tra rollback.

Thay vì vậy, sửa Dockerfile/lockfile và pipeline; build lại artifact có digest mới, sinh SBOM/scan, ký, promote rồi redeploy.

**Mẫu Dockerfile minh họa — chỉ có placeholder, không phải image sẵn chạy:**

```dockerfile
# syntax=docker/dockerfile:1
# CI phải xác minh digest này có maintenance support tại thời điểm build.
FROM registry.example.invalid/approved/runtime@sha256:<approved-base-digest>

WORKDIR /app
COPY --chown=10001:10001 app /app
USER 10001:10001
ENTRYPOINT ["/app/server"]
```

Đây là mẫu để review, **không build trực tiếp** vì digest placeholder, path và binary chưa có. Image tối giản không tự an toàn nếu artifact chứa thư viện EOL, secret hoặc chạy với quyền host. Kiểm tra `COPY --chown`, user, cert store, runtime ABI, scripts và quyền write khi nâng version.

### 7.2 BuildKit và image provenance

Pipeline tối thiểu cần:

1. Checkout commit đã review, lock dependencies và base digest được duyệt.
2. Builder và build environment có phiên bản được hỗ trợ.
3. Build reproducible ở mức yêu cầu; không nhét token vào `ARG`/`ENV`/layers.
4. Sinh SBOM (SPDX hoặc CycloneDX) và kiểm tra package/runtime versions.
5. Scan theo vendor distro advisories và CVE DB mới đủ; ghi scanner version/DB update time.
6. Ký image digest/provenance hoặc tạo attestation bằng trusted workload identity.
7. Promote **digest** đã kiểm chứng; không retag một digest khác sau bước scan.
8. Lưu mapping `source commit → build ID → image digest → SBOM/scan/signature → deployment`.

**Một image signed vẫn có thể EOL.** Signature/provenance trả lời **ai/từ đâu/như thế nào**, support evidence trả lời **còn được nhận security patches hay không**.

### 7.3 Đảm bảo image multi-architecture được kiểm tra đúng

Với image `linux/amd64` và `linux/arm64`, các manifests có thể chứa các packages hoặc runtimes khác nhau. Scanner/build có thể sinh SBOM cho chỉ một platform; nếu cluster có cả hai, cần bằng chứng theo platform. Khi rollout, `imageID` do từng node báo có thể tương ứng với child manifest; không mặc nhiên coi khác chuỗi so với index digest là sai.

Ghi cụ thể `architecture`, `os`, parent OCI index digest, child manifests và policy coverage theo kiến trúc.

## 8. Docker: kiểm tra và thay image trong môi trường dev/staging

### 8.1 Mẫu lệnh đọc metadata, không sửa image

```bash
# Trước tiên xác minh Engine/context được phép:
docker context show
docker context ls

# Inventory ở Docker Engine được giao, không in environment secrets.
docker ps -a --format 'ID={{.ID}} IMAGE={{.Image}} STATUS={{.Status}} NAME={{.Names}}'

# Chỉ hỏi ID/image đang chạy; thay bằng ID đã được cho phép xem:
docker container inspect \
  --format 'ID={{.Id}} IMAGE_ID={{.Image}} CREATED={{.Created}}' \
  APPROVED_CONTAINER_ID
```

Không dựa vào `docker images` để xác định “đang dùng” vì image cache có thể chứa artifact không có container nào chạy. `docker inspect` toàn bộ có thể lộ Env/labels/mount paths; dùng output định dạng giới hạn và nơi lưu evidence được kiểm soát. Một số cluster chạy containerd/CRI-O **không** sử dụng Docker Engine trên node.

### 8.2 Thay thế có kiểm soát trong Compose

**Ví dụ chỉ để review** — dùng image `registry.example.invalid` giả:

```yaml
services:
  invoice-api:
    image: registry.example.invalid/invoice-api@sha256:<approved-new-digest>
    user: "10001:10001"
    read_only: true
    cap_drop: ["ALL"]
    security_opt: ["no-new-privileges:true"]
    pids_limit: 128
    mem_limit: 256m
    ports:
      - "127.0.0.1:18080:8080"
    restart: "unless-stopped"
```

Không chạy file chứa placeholder. Khi đã có image thật được phê duyệt, kiểm tra Compose configuration, image identity, health/latency, mount permissions và app compatibility. Khi cần rollback, chỉ dùng **digest fallback được chấp thuận**, không `docker image prune -a` hoặc xóa volumes của dự án khác.

## 9. Kubernetes: cập nhật image không đồng nghĩa mọi Pod đã được cập nhật

### 9.1 Thay desired state bằng manifest/GitOps

Ví dụ Deployment có kiểm soát cho **staging**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: invoice-staging
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/invoice-api@sha256:<approved-new-digest>
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Không apply mẫu trực tiếp**: namespace/image/digest là placeholder; readiness probe, Service, secrets, storage, network policy và SLO thực tế cần được thiết kế riêng. Với production, sử dụng GitOps/change management thay lệnh patch tùy tiện làm drift.

### 9.2 Những điểm phải kiểm chứng trong rollout

| Điểm | Kiểm tra | Vì sao |
| --- | --- | --- |
| Desired template | Mọi `containers` và `initContainers` có digest mới | Template điều khiển Pod mới |
| Observed Pods | Spec và status `imageID` theo Pod UID/node | Rollout có thể còn Pod old |
| ReplicaSet | Có ReplicaSet cũ còn replicas? | Controller history và scale/rollback |
| StatefulSet/DaemonSet | Pods có được update theo strategy không? | `OnDelete`/partition/surge/taints có thể giữ Pod cũ |
| CronJob/Job | `jobTemplate` và Jobs còn chạy | Schedule mới có thể tái tạo EOL image |
| Ephemeral containers | Có image debug thuộc phiên bản cũ không? | Không được bỏ qua trường hợp debug workloads |
| Nodes/architecture | ImageID/child digest theo platform | Multi-arch mismatch |
| Admission | Old digest/unsupported verdict bị chặn cho **new requests** | Policy không retroactively sửa Pod chạy |
| Availability | Readiness, SLO, HPA, PDB, resources, storage compatibility | Security patch không được gây outage vô kiểm soát |

### 9.3 Lệnh xem rollout có phân biệt quyền

```bash
# Chỉ trên namespace được phép và đúng context:
kubectl config current-context
kubectl get deployments -n invoice-staging
kubectl get replicasets -n invoice-staging
kubectl get pods -n invoice-staging -o wide
kubectl rollout status deployment/invoice-api -n invoice-staging --timeout=120s
```

`rollout status` là thao tác theo dõi chứ không tự áp image mới; lệnh có thể timeout nếu rollout Pending, không chứng minh chính sách EOL từ chối. Phải đọc events, HPA/quota/scheduler, registry và admission errors để phân biệt lý do.

### 9.4 Rollback có điều kiện

`kubectl rollout undo` có thể khôi phục ReplicaSet chứa image **đã hết hỗ trợ**. Vì vậy rollback phải có **approved fallback digest** và kiểm tra security gate, không đơn thuần dùng revision cũ nhất. Khi fallback hợp lệ không tồn tại, dùng incident/change process để cân nhắc isolate hoặc ngoại lệ có hạn; không lặng lẽ mở lại old digest vĩnh viễn.

## 10. Chặn tái sử dụng image đã nghỉ hưu ở các cổng kiểm soát

### 10.1 CI/promotion là cổng chính, admission là lớp bảo vệ cuối

- **CI/build:** phát hiện EOL sớm, sinh SBOM và mapping lifecycle, fail pipeline khi `UNSUPPORTED`/`UNKNOWN` theo chính sách.
- **Registry promotion:** chỉ đưa digest đã đạt gate vào production repository; bảo vệ push permissions, signed attestations và trust roots.
- **GitOps/release approvals:** không cho PR sửa image digest trái allowlist hoặc có exception hết hạn.
- **Kubernetes admission:** kiểm tra digest, signer và policy của workload **khi API CREATE/UPDATE phù hợp**; lưu ý controller template và Pod CREATE có thể có đường khác nhau.
- **Continuous audit:** theo dõi Pod đang tồn tại và drift; admission không retroactively kill image EOL đang chạy.

### 10.2 Không biến bộ kiểm tra unavailable thành PASS

| Kết quả | Ý nghĩa | Release mới |
| --- | --- | --- |
| `PASS_SUPPORTED` | Source, lifecycle, signature, scan còn hợp lệ | Có thể tiếp tục nếu các gate khác đạt |
| `DENY_EOL` | Image không còn support, không có ngoại lệ | BLOCK |
| `DENY_OTHER_POLICY` | Image sai signer, thiếu provenance hoặc Pod privileged | BLOCK dù có EOL exception |
| `CHECK_ERROR` | Vendor API/scanner/verifier timeout hoặc lỗi xác minh | HOLD, retry có giới hạn, mở incident availability |
| `UNKNOWN` | Không đủ dữ liệu support/SBOM/digest | HOLD, tìm bằng chứng |
| `APPROVED_EOL_EXCEPTION` | Rủi ro EOL cụ thể đã được phê duyệt và kiểm soát | Chỉ conditional allow đúng scope/TTL |

Không đặt `failurePolicy: Ignore` rộng cho validating webhook kiểm soát image trust chỉ vì muốn “còn khả năng deploy khi checker down”. Với Kubernetes webhook, `Ignore` chỉ liên quan lỗi gọi/timeout, **không** lật kết quả `allowed: false` hợp lệ; quyết định cần gắn với HA, recovery và kiểm soát bù trừ. Kubernetes ValidatingAdmissionPolicy `Deny/Warn/Audit` và webhook `failurePolicy` là các cơ chế khác nhau.

### 10.3 Selector và bypass

Khi policy chỉ match namespace có nhãn `security.example.invalid/image-policy=enforced`, developer có quyền sửa namespace label có thể tránh scope. Bảo vệ quyền thay namespace, policy binding, webhook configuration, image allowlist, CI verifier, ngoại lệ và approvals khỏi quyền deploy ứng dụng thường. Không dùng `security-exempt=true` do chính workload owner gắn mà không có trust/approval validation.

## 11. Ngoại lệ khẩn cấp: mục đích, giới hạn và tiêu chuẩn chấp nhận

**Ngoại lệ khẩn cấp EOL** là sự chấp nhận rủi ro khi tổ chức có lý do nghiệp vụ không thể hoàn tất migration đúng hạn hoặc cần khôi phục một dịch vụ quan trọng trong giới hạn kiểm soát. Nó **không** làm image cũ an toàn, không tạo security patches, không được thay thế quy trình remediation và không thể dùng cho mọi chính sách.

### 11.1 Khi nào có thể xem xét?

| Tình huống | Có thể cân nhắc? | Yêu cầu bổ sung |
| --- | --- | --- |
| Cần khôi phục dịch vụ thiết yếu, chưa có fallback supported và có incident commander | Có, rất ngắn hạn | Đánh giá tác động, phương án giảm exposure, owner và thời điểm chấm dứt |
| Vendor chính thức có extended support theo hợp đồng còn hiệu lực | Không nên gọi là “ngoại lệ EOL” nếu branch thật sự nhận security patches theo entitlement | Ghi evidence support tier, hợp đồng/nguồn vá và thời gian |
| CVE chưa có patch, workload ít exposure, có bù trừ khả thi | Có thể là exception CVE **riêng**, không tự bao gồm EOL | Finding, reachability, digest, TTL, review |
| Scanner/lifecycle source tạm unavailable | **Không tự duyệt EOL exception** dựa trên unknown | HOLD; khôi phục verifier hoặc đánh giá emergency process độc lập |
| Muốn giữ image EOL vì “đã chạy ổn nhiều năm” | Không đủ lý do | Lập kế hoạch migration và mốc chấm dứt |
| Image lộ credential còn hiệu lực hoặc sai signer | Không được coi EOL exception là bypass | Revoke secrets, block image theo policy riêng |
| Container cần `privileged`/hostPath trái policy | Không được suy ra từ ngoại lệ EOL | Cơ chế phê duyệt riêng theo nguy cơ node/host |

### 11.2 Các ràng buộc tối thiểu

Một ngoại lệ phải **khớp đồng thời**:

1. `exceptionId` và `policyId` cụ thể, ví dụ `IMG-SUPPORT-EOL`.
2. **Image digest bất biến**, có thể thêm platform/manifest index để tránh nhầm multi-arch; không theo wildcard tag.
3. Cluster, environment, namespace, resource kind/name và (nếu cần) ServiceAccount.
4. Phát hành/release revision được phép; không dùng ngoại lệ một digest cho mọi workload.
5. Thời gian hiệu lực `validFrom`/`expiresAt` theo UTC, thời hạn tối đa theo tier rủi ro.
6. Người yêu cầu, chủ ứng dụng, chủ rủi ro và **người phê duyệt độc lập**.
7. Lý do, dữ liệu vendor xác định EOL, SLO/impact và phương án thay thế.
8. **Compensating controls** có thể kiểm chứng; ví dụ hạn chế egress, SA least privilege, rate limiting, network segmentation, runtime monitoring.
9. Điều kiện **auto-expire/revoke**, người chịu trách nhiệm và ticket/follow-up deadline.
10. Evidence của gate/rule/version, quyết định được ghi audit, và kế hoạch revalidate sau exception window.

**Không chỉ thêm nhãn vào Pod** để tự miễn trừ. Một label/annotation do workload owner có quyền sửa **không** phải bằng chứng security đã phê duyệt. Cơ chế enforce phải kiểm tra record trong trust store riêng hoặc policy parameters/CRD với RBAC tách biệt, chữ ký/approval và TTL có hiệu lực.

### 11.3 Mẫu hồ sơ ngoại lệ — KHÔNG phải Kubernetes CRD

```yaml
# Dữ liệu quản trị/ticket giả, không kubectl apply.
exceptionId: "EOL-EMERGENCY-2026-017"
policyId: "IMG-SUPPORT-EOL"
scope:
  environment: "staging"
  cluster: "staging-cluster"
  namespace: "invoice-staging"
  resourceKind: "Deployment"
  resourceName: "invoice-api"
  imageDigest: "sha256:<verified-old-digest>"
  architectures: ["linux/amd64"]
condition:
  supportStatus: "UNSUPPORTED"
  vendorNotice: "https://vendor.example.invalid/lifecycle-reviewed"
  businessReason: "Khôi phục khả năng xử lý trong incident có owner"
requestedBy: "invoice-team"
riskOwner: "payments-risk-owner"
approvedBy:
  - "security-duty-officer"
  - "incident-commander"
validFromUtc: "2026-12-14T09:00:00Z"
expiresAtUtc: "2026-12-16T09:00:00Z"
compensatingControls:
  - "Egress chỉ tới endpoint đã duyệt, có validation hiệu lực"
  - "ServiceAccount tối thiểu, không cloud admin role"
  - "Tăng theo dõi Falco/network/IAM và alerting"
  - "Giảm exposure, giữ giới hạn replicas và rollout"
remediation:
  owner: "invoice-team"
  targetDigest: "sha256:<signed-maintained-fallback-or-new-image>"
  deadlineUtc: "2026-12-16T08:00:00Z"
  rollback: "Stop conditional promotion, migrate về digest đã được duyệt"
audit:
  ticket: "https://tickets.example.invalid/IR-2026-017"
  approverEvidence: "signed-approval-reference"
  revalidation: "positive+negative admission tests và runtime inventory"
```

Ngày/digest/ticket hoàn toàn **minh họa**; không có ngoại lệ hợp lệ nào được tạo chỉ vì viết YAML này. Tổ chức phải **lập trình cơ chế xác minh record** tại gate (CI/GitOps/admission), bảo vệ khỏi sửa trái phép, xử lý chính xác TTL theo đồng hồ đáng tin, và không dựa vào tham số do người deploy tự gắn.

### 11.4 Separation of duties và break-glass

| Vai trò | Có thể làm gì? | Không nên tự làm |
| --- | --- | --- |
| Application owner | Chứng minh nhu cầu, ảnh hưởng và plan thay image | Tự phê duyệt ngoại lệ của mình |
| Security/risk approver | Đánh giá EOL risk, bù trừ và thời hạn | Tự ý sửa image signer hoặc release ngoài GitOps |
| Platform/on-call | Triển khai ngoại lệ đã duyệt, xác minh control và thu hồi | Đổi toàn cluster sang fail-open không có approval |
| Release/CI owner | Ràng buộc digest, Gate pass/deny/unknown, logs | Biến `continue-on-error` thành silent bypass |
| Audit/IR | Giám sát scope, event, TTL, incident record | Chỉ ký chấp nhận trên chat không lưu trail |

**Break-glass** chỉ dành cho sự cố khẩn có quyền JIT, MFA nếu hỗ trợ, ghi audit, thời hạn, owner và hậu kiểm. Nếu cần thay policy cluster-scoped trong lúc outage, phải có risk tradeoff và kế hoạch rollback; ưu tiên khôi phục service checker/chính sách thay vì mở ngoại lệ toàn cluster.

## 12. Ngoại lệ có hạn phải được thực thi qua gate, không chỉ hết hạn trên giấy

### 12.1 Quy tắc logic

```mermaid
flowchart TD
    A["Gate nhận release digest"] --> B{"Có support verdict có bằng chứng?"}
    B -- "Không / lỗi" --> HOLD["HOLD: UNKNOWN hoặc CHECK_ERROR"]
    B -- "Có, supported" --> SEC["Kiểm tra các policy khác"]
    B -- "Có, unsupported" --> E{"Record exception hợp lệ?"}
    E -- "Không" --> D["DENY_EOL"]
    E -- "Có" --> F{"Scope/digest/time/approval/controls đều đạt?"}
    F -- "Không" --> D
    F -- "Có" --> P["CONDITIONAL_EOL_ALLOW + audit"]
    P --> SEC
    SEC --> G{"Signature/scan/Pod policy PASS?"}
    G -- "Không" --> D2["DENY_OTHER_POLICY"]
    G -- "Có" --> OK["Cho phép đúng release/cluster/namespace"]
```

Hồ sơ ngoại lệ EOL **không bao giờ** chuyển `CHECK_ERROR` thành `SUPPORTED`, và cũng không tự bỏ qua rule chữ ký/provenance/CVE/host access khác. Có thể có policy quyết định xử lý một incident image trust riêng, nhưng đó là luồng phê duyệt khác, mức rủi ro và bằng chứng khác.

### 12.2 Phản ví dụ về exception design

| Kiểu ngoại lệ | Vấn đề | Cách sửa |
| --- | --- | --- |
| `skipSecurityCheck=true` trong Helm values | Developer tự điều khiển bypass | Chỉ trust exception records do security admin quản trị |
| Chấp nhận tag `latest`/`old-*` | Có thể áp cho nhiều digest khác nhau | Khớp immutable digest và platform |
| Exempt cả namespace production | Mọi image cũ có thể đi qua | Giới hạn resource + digest + policy |
| Không có expiresAt | Bypass kéo dài vô hạn | TTL bắt buộc, deny sau expiry |
| App owner là approver | Không có separation of duties | Reviewer độc lập |
| `failurePolicy: Ignore` trên checker EOL | Outage biến thành cửa sổ bypass | HA/Fail hoặc compensating gate độc lập; có alert |
| Chỉ có ticket, không có policy enforcement | Không chặn được sai scope/hết hạn | Automated authorization + audit |
| Thu hồi ticket nhưng Pod cũ vẫn chạy | Existing workloads không bị xét lại | Continuous reconciliation, rollout/containment plan |

### 12.3 Vì sao phải tính trên cả desired và running state?

Giả sử ngoại lệ cho image digest EOL hết hạn lúc 09:00 UTC. Một admission gate có thể **từ chối Pod CREATE mới** sau 09:00, nhưng Pod đã tạo lúc 08:59 **không tự biến mất**. Nếu Deployment vẫn tham chiếu old digest, controller cố tạo Pod thay thế khi node bị lỗi và bị từ chối, gây gián đoạn. Vì vậy hệ thống cần:

- cảnh báo trước khi ngoại lệ hết hạn và buộc owner hoàn tất migration;
- kiểm tra **cả GitOps templates và live Pods**;
- quy trình thu hồi có điều kiện an toàn dịch vụ;
- phát hiện image cũ còn đang chạy, tránh tuyên bố đã retired chỉ vì exception record hết hạn;
- incident escalation nếu đã EOL mà không có phương án khắc phục/rollback.

Không tự xóa Pod đã hết hạn exception bằng một controller tự động mà chưa đánh giá SLO/PDB/stateful data; policy enforcement và containment là hai hành động khác nhau.

## 13. Cảnh báo, audit và tự động hóa ngoại lệ

### 13.1 Những tín hiệu cần theo dõi

| Tín hiệu | Phát hiện gì? | Người nhận |
| --- | --- | --- |
| Image supportUnknown rate | Thiếu mapping vendor/SBOM/metadata | Supply-chain team |
| Unsupported digests in production | Artifact vượt remediation deadline | Workload owner + security |
| Days until EOL | Branch sắp hết security maintenance | App/platform maintenance owners |
| Active/expiring exceptions | Chấp nhận rủi ro còn hiệu lực và sắp hết hạn | Security/incident commander |
| Exception scope mismatch attempts | Một ticket dùng cho digest/namespace khác | SOC/CI platform |
| Expired exception usage | Bypass còn được chấp nhận sau TTL | Security incident/change team |
| Admission failure while EOL gate offline | Checker errors/availability gap | Platform on-call |
| Old imageID in live Pods | Rollout không thay hết replicas hoặc job cũ tồn tại | SRE/workload owner |
| Registry old digest pulls | Workload/builder vẫn tham chiếu artifact cũ | Registry team |
| Change to policy/trust roots | Có thể vô hiệu hóa gate | Platform security/SOC |

Tính chất phải rõ: **không nhận log** không đồng nghĩa **không có image EOL**; metrics pipeline có thể lỗi. Dữ liệu lấy từ registry, Kubernetes và GitOps phải có timestamp/source; alert nên ưu tiên immutable IDs.

### 13.2 Cadence kiểm tra

- **Trước EOL:** cảnh báo sớm theo support calendar và dependency upgrade plan.
- **Đến mốc chặn:** gate bật enforcement, ghi các repo/workload không tương thích.
- **Trong exception:** kiểm tra bù trừ, owner, số giờ còn lại và progress migration; không gia hạn tự động.
- **Sau expiry:** từ chối phát hành mới, kiểm tra workloads/Pods vẫn dùng digest cũ, thu hồi quyền JIT và đóng audit gap.
- **Sau remediation:** kiểm tra policy negative test chặn old digest, positive test cho new digest và trạng thái thực tế trên nodes.

### 13.3 CI/GitOps ngăn bypass do lỗi checker

Ví dụ **cấu trúc** GitHub Actions, **không phải verifier thực tế** (script nội bộ phải tồn tại, pin dependencies):

```yaml
name: Image support and trust gate
on:
  workflow_dispatch:
jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout vetted source
        uses: actions/checkout@v4 # Trong production pin full SHA
      - name: Verify image digest and lifecycle
        id: gate
        continue-on-error: true
        env:
          IMAGE_DIGEST: ${{ vars.APPROVED_CANDIDATE_DIGEST }}
        run: |
          set -euo pipefail
          ./ci/verify-image-support-and-trust.sh "$IMAGE_DIGEST"
      - name: Enforce a non-skippable gate
        if: always()
        env:
          GATE_OUTCOME: ${{ steps.gate.outcome }}
        run: |
          set -euo pipefail
          if [ "$GATE_OUTCOME" != success ]; then
            echo "HOLD: unsupported, unknown, verifier unavailable or job skipped" >&2
            exit 1
          fi
```

Đây là ví dụ về nguy cơ `continue-on-error`, không khuyến khích sử dụng nó mặc định. Trong GitHub Actions, `steps.gate.outcome` phản ánh trạng thái trước khi áp dụng continue-on-error; kiểm tra `conclusion` có thể bị đánh lừa thành success. Job promote/deploy phải phụ thuộc job verify **thực sự đã thành công**, không có đường thay artifact/approval sau gate, và không cho người triển khai sửa trust source bằng cùng quyền của mình.

Ngoài ra cần kiểm tra:

- bản thân script verifier được review/ký và có test âm/dương;
- exception registry được xác minh trên server/trust store, không đọc `APPROVED=true` do developer tự gắn;
- log lý do block `UNSUPPORTED` khác `UNKNOWN/CHECK_ERROR`;
- CI có kiểm tra base image, app runtime, SBOM validity và provenance của **chính digest** đang promote;
- khi scanner DB/vendor API stale, không xuất `PASS_SUPPORTED`.

## 14. Quy trình ứng phó khi thời hạn EOL đến nhưng chưa kịp nâng

### 14.1 Bảy bước ra quyết định

1. **Xác minh việc hết hỗ trợ:** chính xác vendor/version/edition/extended support, source và thời điểm.
2. **Định danh impact:** image digest, SBOM, workload owner, clusters/namespaces, SA privileges, data, ingress/egress.
3. **Khảo sát đường sửa:** image base được hỗ trợ, upgraded runtime, fallback previously approved, feature degradation hay tạm dừng release.
4. **Đánh giá nguy cơ tức thời:** known exploited vulns, internet exposure, credential paths, data classification, telemetry coverage.
5. **Nếu cần ngoại lệ:** mở incident/risk ticket, người duyệt độc lập, TTL ngắn, scope và compensating controls kiểm chứng được.
6. **Theo dõi triển khai có điều kiện:** allow đúng digest/scope, verify runtime policy, SLO và cảnh báo; không nới chữ ký/Secret/host-privileged rules.
7. **Thu hồi/khắc phục:** hoàn tất migration, chạy test chặn old digest, kiểm tra live Pod imageIDs và rollback policy, đóng ticket có evidence.

### 14.2 Tình huống khi verifier lỗi đúng lúc phải release

Nếu API vendor lifecycle hoặc registry verification không phản hồi, bạn **chưa biết trạng thái** của image và không thể coi ngoại lệ trước đây cho một digest khác là giấy phép phát hành mới. Ưu tiên:

1. kiểm tra lỗi timeout/network/TLS/certificate và availability;
2. sử dụng bản evidence đã được ký/được xem là còn hiệu lực theo chính sách nguồn tin cậy **nếu được phép**;
3. cân nhắc triển khai **digest đã được xác minh trước** qua đường recovery được phê duyệt, không đưa artifact chưa scan vào production;
4. nếu tình huống rất khẩn, incident commander/security owner phải ghi sự khác biệt giữa **lỗi checker** và **ngoại lệ EOL**; tạo quyết định riêng có giới hạn, log và revalidation backlog;
5. sau khi công cụ phục hồi, quét/lifecycle-verify lại mọi artifact qua cửa sổ degraded, không xóa log.

Không sửa `failurePolicy` thành Ignore trên toàn cluster hoặc xóa toàn bộ image admission webhook để “cho kịp deadline”.

### 14.3 Phương án khi không thể rollback an toàn

Rollback sang old image EOL có thể mở lại lỗ hổng, còn để bản mới lỗi có thể làm gián đoạn dịch vụ. Các lựa chọn phải được so theo **tác động bảo mật và SLO**:

- **Sửa và roll-forward** với digest mới nếu có thể, ưu tiên.
- **Rollback sang digest cũ còn được hỗ trợ và đã kiểm chứng** nếu hợp lệ.
- **Feature freeze/traffic shift** đến vùng còn an toàn, giảm tải và exposure.
- **Emergency exception EOL có hạn** nếu không có lựa chọn khác và được security/incident command phê duyệt; monitoring chặt, kế hoạch kết thúc rõ.
- **Tạm ngưng chức năng** nếu rủi ro data/host không thể giảm được.

Đừng làm `kubectl rollout undo` mù rồi mới phát hiện nó tái tạo image không còn được hỗ trợ.

## 15. Lab A — Kiểm kê image Kubernetes chỉ đọc

**Mục tiêu:** tìm những image references đang được yêu cầu trong Pod, image IDs được runtime báo, controller templates và CronJob schedules. Lab **không tạo/sửa Pod, không đọc Secret, không yêu cầu quyền cluster-admin**, và không tự kết luận EOL từ tên tag.

### 15.1 Điều kiện và phạm vi

- Một cluster **lab/staging** và namespace có owner xác nhận; ví dụ `image-inventory-lab` chỉ là tên mẫu.
- Tài khoản có quyền `get/list pods`, tùy chọn `get/list deployments,replicasets,daemonsets,statefulsets,jobs,cronjobs` trong namespace.
- Có `kubectl` kết nối đúng cluster; Bash trên Linux/macOS/WSL. Với PowerShell, chuyển cú pháp biến cho phù hợp.
- Có bảng lifecycle **đã được kiểm duyệt** cho các component/image digest cần đánh giá; nếu thiếu, ghi `UNKNOWN`.
- Không xuất `kubectl get pod -o yaml` nguyên bản ra nơi công khai vì có thể chứa literal environment values và tên nhạy cảm.

### 15.2 Guard context và quyền

```bash
set -euo pipefail
kubectl config current-context

# Thay bằng namespace đã được giao và xác minh qua ticket/inventory.
NS="image-inventory-lab"

kubectl auth can-i list pods -n "$NS"
kubectl auth can-i list deployments.apps -n "$NS"
kubectl auth can-i list cronjobs.batch -n "$NS"
```

**STOP** nếu context không đúng hoặc chưa xác minh ownership. `can-i=no` là thiếu quyền cần thiết, không có nghĩa không có workloads. Không tự thêm quyền, chuyển sang production hoặc cấp `cluster-admin`. Nếu API không phản hồi, ghi **INCONCLUSIVE**; không suy diễn scanner/gate đã an toàn.

### 15.3 Positive test — Pod inventory gồm image refs và IDs

Chỉ sau khi được cấp quyền đọc Pod:

```bash
kubectl get pods -n "$NS" \
  -o custom-columns='POD:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,IMAGE:.spec.containers[*].image'

# Tách init/regular/ephemeral image references; giữ Pod UID để correlate.
kubectl get pods -n "$NS" -o jsonpath='
{range .items[*]}
{"POD="}{.metadata.name}{" UID="}{.metadata.uid}{" NODE="}{.spec.nodeName}{"\n"}
{range .spec.initContainers[*]}{"INIT="}{.name}{" IMAGE="}{.image}{"\n"}{end}
{range .spec.containers[*]}{"APP="}{.name}{" IMAGE="}{.image}{"\n"}{end}
{range .spec.ephemeralContainers[*]}{"DEBUG="}{.name}{" IMAGE="}{.image}{"\n"}{end}
{range .status.containerStatuses[*]}{"RUNTIME="}{.name}{" IMAGEID="}{.imageID}{"\n"}{end}
{range .status.initContainerStatuses[*]}{"RUNTIME_INIT="}{.name}{" IMAGEID="}{.imageID}{"\n"}{end}
{end}'
```

**Kết quả kỳ vọng:** danh sách Pod UID, image references trong spec và image IDs với những container đang/đã được runtime báo. Một Pod mới chưa pull hoặc chưa chạy có thể thiếu `imageID` — đây là **missing runtime evidence**, không phải image EOL/không EOL. Một Pod không có init/ephemeral container đơn giản không sinh dòng INIT/DEBUG.

**Không được suy ra:** `image: myapp:stable` là supported, hay `imageID` khác raw string của digest index là tampered; multi-arch runtime/imageID format phải được chuẩn hóa và đối chiếu registry attestation.

### 15.4 Desired-state inventory theo controller

Chỉ chạy lệnh cho resource mà role có quyền list:

```bash
kubectl get deployments,statefulsets,daemonsets,replicasets,jobs \
  -n "$NS" \
  -o custom-columns='KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,CREATED:.metadata.creationTimestamp'

# Đường image của CronJob nằm trong jobTemplate, khác Deployment template.
kubectl get cronjobs -n "$NS" -o jsonpath='
{range .items[*]}
{"CRONJOB="}{.metadata.name}{"\n"}
{range .spec.jobTemplate.spec.template.spec.containers[*]}{"APP_IMAGE="}{.image}{"\n"}{end}
{range .spec.jobTemplate.spec.template.spec.initContainers[*]}{"INIT_IMAGE="}{.image}{"\n"}{end}
{end}'
```

Lệnh đầu chỉ liệt kê owner/UID, không phải bản báo cáo image của tất cả controllers. Để kiểm tra **image trong Deployment/StatefulSet/DaemonSet/Job**, người điều tra cần truy vấn `spec.template.spec.{containers,initContainers}` cho đúng kind hoặc lấy manifest đã redacted qua công cụ inventory được tổ chức phê duyệt. Không công bố “đã kiểm tra mọi controller” nếu chưa thực hiện bước này.

### 15.5 Bảng bằng chứng yêu cầu

| Trường | Ghi nhận | Tại sao |
| --- | --- | --- |
| Context, cluster identity, UTC time | Nguồn đã xác minh | Chống nhầm cluster và tránh stale inventory |
| Namespace + owner | Ticket, owner | Đúng phạm vi ủy quyền |
| Resource kind/name/UID | Controller + Pod UID | Chặn nhầm tên resource và tái tạo |
| Requested image | Full registry/path/tag/digest | Tìm các tham chiếu cũ |
| Runtime imageID | Raw value + normalized digest nếu có | Xác định artifact thực tế |
| Platform | Node arch/OS, index/child digest | Xử lý multiarch |
| SBOM/lifecycle source | URL/source version/supportUntil | Xác minh `SUPPORTED/UNSUPPORTED/UNKNOWN` |
| Exceptions | ID, scope, TTL, reviewer | Đánh giá rủi ro còn được chấp nhận |
| Confidence | `PASS/GAP/INCONCLUSIVE` | Không che thiếu coverage |

**Positive PASS** khi dữ liệu inventory có thật, đúng namespace/context và image refs được thu đủ trong phạm vi được cấp. **Negative control** của lab là **không tuyên bố lifecycle PASS** nếu không có vendor evidence: phân loại `UNKNOWN`. Nếu không có workload nào trong namespace, ghi `EMPTY SCOPE` và không suy ra production không có image EOL.

## 16. Lab B — Mô phỏng policy gate và ngoại lệ hết hạn, không cần cluster

**Mục tiêu:** kiểm thử logic fail-closed với các trạng thái `SUPPORTED/UNSUPPORTED/UNKNOWN/CHECK_ERROR` và ngoại lệ chỉ có hiệu lực khi **đúng digest, namespace, approval và TTL**. Mọi giá trị là **synthetic**, không kết nối registry/CI/API, không chạm Docker, không tạo exception production.

### 16.1 Giới hạn mô phỏng

Script dưới đây nhận `approval=true` dưới dạng đối số do người học đưa vào **chỉ để kiểm tra nhánh logic**. Trong hệ thống thật, đó là một đầu vào **không được tin cậy**: verifier bắt buộc xác nhận approval đã được ký/ghi ở trust store riêng, người duyệt khác requester, scope và thời gian từ server. Script **không** xác minh vendor support, digest validity, signature, SBOM, CVE hay IAM.

Lưu `gate-sim.sh` trong thư mục **lab của người học**, không ghi thêm file vào folder bài học:

```bash
#!/usr/bin/env bash
set -euo pipefail

status="${1:?status required}"
digest="${2:?synthetic digest required}"
namespace="${3:?namespace required}"
now_utc="${4:?UTC time required}"
approval="${5:-false}"

# Fake data, NOT actual OCI digests or verified approvals.
EX_DIGEST="sha256:SYNTHETIC_OLD_DIGEST"
EX_NS="image-eol-lab"
EX_FROM="2026-12-14T00:00:00Z"
EX_UNTIL="2026-12-16T00:00:00Z"

# All timestamps in this simulator use the same fixed UTC string format.
# Lexical comparison is valid ONLY under this identical canonical format.
if [[ ! "$now_utc" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]; then
  echo "ERROR: noncanonical UTC time"
  exit 64
fi

case "$status" in
  SUPPORTED)
    echo "ALLOW: simulated support evidence was supplied"
    exit 0
    ;;
  UNSUPPORTED)
    if [[ "$approval" == "true" &&
          "$digest" == "$EX_DIGEST" &&
          "$namespace" == "$EX_NS" &&
          ( "$now_utc" == "$EX_FROM" || "$now_utc" > "$EX_FROM" ) &&
          "$now_utc" < "$EX_UNTIL" ]]; then
      echo "CONDITIONAL_ALLOW: synthetic EOL exception matched"
      exit 0
    fi
    echo "DENY_EOL: no valid, scoped, unexpired synthetic exception"
    exit 42
    ;;
  UNKNOWN|CHECK_ERROR)
    echo "HOLD: support could not be verified"
    exit 75
    ;;
  *)
    echo "ERROR: unexpected support state" >&2
    exit 64
    ;;
esac
```

Trong production, **không cho user tự truyền `SUPPORTED` hoặc `approval=true`**. Phải chuyển script mô phỏng thành policy evaluator sử dụng lifecycle registry/verifier đáng tin, signed evidence, canonical OCI digests, server-side time, audit và kiểm soát truy cập. Trạng thái `SUPPORTED` cũng **chưa** vượt các kiểm tra supply-chain khác.

### 16.2 Test dương và âm

Chạy trong **cùng thư mục có `gate-sim.sh`**:

```bash
set -euo pipefail

# expect_exit|status|digest|namespace|now_utc|approved
while IFS='|' read -r expected state digest ns now approved; do
  [ -n "$expected" ] || continue
  set +e
  message="$(bash gate-sim.sh "$state" "$digest" "$ns" "$now" "$approved" 2>&1)"
  actual=$?
  set -e
  printf '%s | %s | expected=%s actual=%s\n' "$state" "$message" "$expected" "$actual"
  if [ "$actual" -ne "$expected" ]; then
    echo "FAIL: policy simulator did not match expected result" >&2
    exit 1
  fi
done <<'LAB_CASES'
0|SUPPORTED|sha256:SYNTHETIC_NEW_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|false
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|false
0|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OTHER_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|other-namespace|2026-12-15T12:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-16T00:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-13T23:59:59Z|true
75|UNKNOWN|sha256:SYNTHETIC_NEW_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|false
75|CHECK_ERROR|sha256:SYNTHETIC_NEW_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|true
LAB_CASES

echo 'PASS: all synthetic gate cases matched expected exit codes'
```

**Kỳ vọng:** 9 trường hợp PASS so với exit code tương ứng: 0 là allow, 42 là EOL deny, 75 là hold. Trường hợp **đúng thời điểm hết hạn** phải DENY (quy ước khoảng hiệu lực là `[validFrom, expiresAt)`). `UNKNOWN`/`CHECK_ERROR` giữ nguyên HOLD ngay cả khi tham số `approved=true`. Đây **không phải** một chứng cứ rằng image ngoài đời thật đã được chấp nhận hoặc block.

### 16.3 Tiêu chí dừng và mở rộng

| Nếu thấy | Ý nghĩa | Hành động |
| --- | --- | --- |
| 9 case đúng exit code | Logic giả lập PASS | Ghi lại kết quả, không deploy |
| Exception cho sai digest/namespace vẫn được allow | **FAIL** về phạm vi | Sửa condition, thêm regression test |
| Expired/before-start ngoại lệ được allow | **FAIL** về TTL | Sửa time handling, xem server clock |
| `UNKNOWN`/`CHECK_ERROR` trả 0 | **FAIL** nghiêm trọng: silent bypass | Không dùng policy này |
| Lỗi lệnh/hệ thống không tương thích Bash | `INCONCLUSIVE` | Dùng Bash hợp lệ, không sửa expected outcomes |

Muốn dùng thực tế phải kiểm tra bổ sung **ngày UTC có hợp lệ**, clock synchronization, signed approval, digest chuẩn OCI `sha256` 64 hex, support evidence provenance và tất cả các policy riêng. Đừng đưa script mock này vào production; nó chỉ mô phỏng nhánh logic và **không có trust anchor**.

## 17. Lab C — Rollout image minh họa trong namespace Kubernetes riêng

**Mục tiêu:** quan sát điều gì thay đổi khi template image được cập nhật và làm sao phân biệt desired Deployment với live Pods. **Đây không phải lab EOL thật**: hai tag BusyBox chỉ là phiên bản ứng dụng mẫu, **không khẳng định** phiên bản nào supported/unsupported hoặc không có CVE. Bài tập EOL policy nằm trong Lab B; khi làm production phải dùng **immutable digests đã được ký, có bằng chứng support và scanning**.

### 17.1 Điều kiện an toàn

- Cluster **thử nghiệm** được chủ sở hữu cho phép, không phải production/shared namespace.
- `kubectl` và quyền tạo/xóa đúng namespace do mình sở hữu; quyền tạo Deployment ít đặc quyền.
- Hai image `busybox:1.36.1` và `busybox:1.37.0` được registry/mirror của tổ chức **cho phép** và có thể pull; nếu không được phép thì **không dùng tag thay thế không rõ nguồn**.
- Namespace mới `image-eol-rollout-lab`, không mount host/Secret/PVC, không Service/Ingress/port công khai.
- Pod Security Admission Restricted và resource quota tùy cluster; nếu admission hoặc registry policy chặn, **không nới policy** để làm lab.
- Các lệnh là hướng dẫn cho học viên, **chưa được chạy** trên cluster thật.

### 17.2 Guard namespace và context

```bash
set -euo pipefail
kubectl config current-context

NS="image-eol-rollout-lab"

# Phải kiểm tra context/cluster identity và owner với platform team.
# Phải có quyền xác minh namespace trước khi tạo; lỗi Forbidden/API
# không được nhầm với NotFound.
if [ "$(kubectl auth can-i get namespaces)" != "yes" ]; then
  echo "STOP: cannot verify namespace ownership/existence" >&2
  exit 1
fi

if NS_LOOKUP="$(kubectl get namespace "$NS" -o name 2>&1)"; then
  echo "STOP: lab namespace exists; do not overwrite" >&2
  exit 1
fi
if ! printf '%s\n' "$NS_LOOKUP" | grep -q '(NotFound)'; then
  echo "INCONCLUSIVE: namespace check failed for reason other than NotFound" >&2
  exit 1
fi

# Chỉ tạo sau khi xác nhận từ platform rằng namespace chưa tồn tại
# và tài khoản có quyền tạo nó trong cluster lab.
kubectl create namespace "$NS"
kubectl label namespace "$NS" \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted
```

Nếu `kubectl get namespace` thất bại do API/permission thay vì `NotFound`, **không tiếp tục create**; cần xác minh qua cluster owner. Không đổi `pod-security.kubernetes.io/enforce` ở namespace dùng chung.

### 17.3 Manifest Deployment baseline

Lưu `deployment-baseline.yaml` **trong thư mục thực hành của người học**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-update-demo
  labels:
    app: image-update-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: image-update-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: image-update-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: busybox:1.36.1
          command: ["sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Manifest không dùng privileged, host namespaces, hostPath, ServiceAccount token, Secret hoặc public port. Image tags chỉ để chạy lab version switch; không dùng làm mẫu production release.

### 17.4 Preview admission trước, sau đó tạo nếu được phê duyệt

```bash
kubectl create --dry-run=server \
  -n "$NS" -f deployment-baseline.yaml -o name

# Chỉ tiếp tục nếu dry-run PASS, image approved và namespace thuộc lab.
kubectl apply -n "$NS" -f deployment-baseline.yaml
kubectl rollout status -n "$NS" \
  deployment/image-update-demo --timeout=120s

kubectl get deployments,replicasets,pods \
  -n "$NS" -l app=image-update-demo -o wide
```

**Kỳ vọng:** một Deployment/ReplicaSet và Pod `Running/Ready`. Nếu quota, image policy, scheduling hoặc image pull thất bại, không kết luận image EOL bị chặn; đọc events theo quyền được cấp, sửa nguyên nhân thực tế hoặc ghi `INCONCLUSIVE`.

### 17.5 Chuyển sang image candidate — chỉ trong namespace lab

```bash
# Trong production: cập nhật qua GitOps PR, pinned digest + approvals.
# Ở đây chỉ là lab image tag migration trong một namespace mới tạo.
kubectl set image deployment/image-update-demo \
  demo=busybox:1.37.0 -n "$NS"

kubectl rollout status -n "$NS" \
  deployment/image-update-demo --timeout=120s

kubectl get deployment image-update-demo -n "$NS" \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl get pods -n "$NS" -l app=image-update-demo \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,IMAGE:.spec.containers[*].image,IMAGEID:.status.containerStatuses[*].imageID'
```

**Kỳ vọng:** Deployment template ghi `busybox:1.37.0`, ReplicaSet mới tạo Pod mới và Pod cũ chấm dứt theo chiến lược rolling update. `kubectl rollout status` PASS về **availability/rollout**, **không chứng minh** bản candidate được hỗ trợ, không có CVE hoặc có chữ ký.

### 17.6 Check dương/âm của trạng thái Pod thực tế

Chỉ khi rollout đã hoàn thành và Pod cũ có thời gian kết thúc:

```bash
POD_IMAGES="$(kubectl get pods -n "$NS" \
  -l app=image-update-demo \
  -o jsonpath='{range .items[*]}{.spec.containers[0].image}{"\n"}{end}')"

if [ -z "$POD_IMAGES" ]; then
  echo "INCONCLUSIVE: no live lab Pods reported" >&2
  exit 1
fi

if printf '%s\n' "$POD_IMAGES" | grep -v '^busybox:1.37.0$'; then
  echo "NOT YET PASSED: older/other Pod references still exist" >&2
  exit 1
fi

echo "PASS: every currently listed lab Pod uses the candidate reference"
```

**Positive:** template và các Pod trong namespace lab đều trỏ candidate ref. **Negative:** nếu còn Pod chứa old tag, check phải không PASS, vì một rolling update có thể đang chuyển tiếp. Đối chiếu thêm `imageID`/OCI digest cho production. Ngay cả khi PASS, một image cũ có thể còn trong **ReplicaSet history**, CronJob templates, namespace khác hoặc node cache; không tuyên bố image đã ngừng sử dụng **toàn cluster** từ test này.

### 17.7 Rollback — chỉ đánh giá, không tự thực thi về EOL image

Trong lab có thể xem lịch sử:

```bash
kubectl rollout history deployment/image-update-demo -n "$NS"
kubectl get replicasets -n "$NS" -l app=image-update-demo
```

**Không yêu cầu chạy `kubectl rollout undo` ở bài này.** Trong production, một revision cũ có thể chứa image EOL hoặc thiếu chữ ký. Phải xác minh fallback digest **còn support và đạt gate** trước khi cập nhật template/rollback; trường hợp ngoại lệ khẩn phải tuân quy trình mục 11–14.

### 17.8 Dọn đúng phạm vi

```bash
# Kiểm tra context và đúng owner namespace trước khi xóa.
kubectl config current-context
kubectl get deployment image-update-demo -n "$NS" -o name

kubectl delete deployment image-update-demo -n "$NS" --ignore-not-found

# Chỉ khi chính bạn đã tạo namespace riêng tại 17.2 và chắc chắn
# không có dữ liệu/tài nguyên của nhóm khác:
kubectl delete namespace image-eol-rollout-lab
```

Không xóa namespace dùng chung, không `kubectl delete pods -A`, không xóa PVC/volumes và không sửa admission toàn cluster. Nếu namespace có tài nguyên lạ, dừng và liên hệ owner.

### 17.9 Bảng kết quả

| Test | Kỳ vọng | Bằng chứng | Giới hạn |
| --- | --- | --- | --- |
| Dry-run | Admission chấp nhận manifest lab hợp lệ | API response | Không chứng minh runtime pull/start |
| Baseline rollout | Pod baseline Ready | Deployment/Pod state | Không chứng minh baseline supported |
| Candidate rollout | Revision mới Ready, template candidate | Rollout status, controller template | Không chứng minh signer/SBOM |
| Live Pod references | Không còn old tag ở Pods lab | Pod UID/ref/imageID | Không bao phủ CronJob/namespace khác |
| Old digest gate negative | `DENY_EOL` từ Lab B hoặc gate staging được duyệt | Policy test evidence | Không thể suy ra từ `kubectl rollout status` |
| Cleanup | Chỉ namespace/workload lab được dọn | Get/NotFound sau xóa | Không tự xóa shared resources |

## 18. Kịch bản doanh nghiệp: dịch vụ cần hotfix khi base runtime EOL

**Tình huống giả lập:** API đơn hàng dùng một runtime đã hết security maintenance; tổ chức có 3 clusters, hai kiến trúc node và 1.200 Pods theo autoscaling. Trong lúc đang nâng runtime, một đợt tải cao khiến dịch vụ cần rollback và release manager đề xuất dùng digest cũ đã EOL.

### 18.1 Các câu hỏi đội IR/security phải trả lời

| Câu hỏi | Bằng chứng cần tìm | Ai chịu trách nhiệm |
| --- | --- | --- |
| Image thật đang chạy là gì? | Pod UIDs, imageIDs, OCI index/platform digests, registry audit | Platform/SRE |
| Nhánh runtime EOL từ khi nào? | Vendor support matrix, edition/entitlement, patch repository | Security/Supply chain |
| Có bản thay thế tương thích không? | Build candidate, SBOM, contract/integration tests | Application owner |
| Rollback về digest nào? | Approved fallback còn support, provenance và test history | Release + Security |
| Ảnh hưởng của việc không rollback? | SLO, revenue/data impact, alternate traffic/failover | Incident commander |
| Compensating controls áp dụng được không? | CNI policy semantics, IAM least privilege, ingress/rate limit, Falco coverage | Platform/SOC |
| Có ngoại lệ hợp lệ? | Record digest/cluster/namespace/TTL, người duyệt độc lập | Risk owner |
| Sau expiry có Pod cũ còn chạy không? | Desired template refs, live Pods, HPA, CronJob/jobs, imageID | SRE/Compliance |

### 18.2 Quyết định minh họa

Không tự động trả lời “cứ rollback cho nhanh”. Đội phải so sánh các phương án: roll-forward build mới, fallback supported, giảm chức năng/tách traffic, hoặc emergency exception EOL có giới hạn. Nếu security risk cao không thể giảm, **tạm dừng tính năng** có thể ít rủi ro hơn mở image EOL với quyền host/cloud admin.

Một ngoại lệ cho digest cũ ở staging **không** cho phép chạy cùng digest ở production; một ngoại lệ cho `linux/amd64` chưa chứng minh `linux/arm64` có cùng SBOM/vulnerability profile. Khi incident kết thúc, phải revalidate tất cả release qua cửa sổ exception và thu hồi bypass.

## 19. Thu thập bằng chứng hoàn tất image retirement

Một báo cáo remediation tốt không chỉ có “build green”:

```yaml
# Bản ghi bằng chứng giả, không phải CRD để apply.
retirementRecord: RET-2026-019
recordedAtUtc: "2026-12-14T12:00:00Z"
scope:
  clusters: [staging-a, staging-b]
  environments: [staging]
  namespaceOwners: [invoice-team]
old:
  digest: "sha256:<retired-digest>"
  supportStatus: UNSUPPORTED
  vendorSource: "official-lifecycle-evidence-reference"
new:
  digest: "sha256:<approved-maintained-digest>"
  sbom: "signed-sbom-artifact-reference"
  provenance: "signed-build-provenance"
  scannerReport: "scan-id-and-vuln-db-version"
  supportEvidence: "runtime/base-maintenance-window-reference"
verification:
  desiredControllersChecked: true
  livePodsChecked: true
  initAndCronjobImagesChecked: true
  architectureCoverageChecked: true
  imageTrustPolicyTest: "ALLOW new + DENY old"
  rolloutSlo: "within-approved-threshold"
  exceptionRevoked: true
  registryCleanup: "after-reconciliation-and-retention-review"
owners:
  application: "invoice-team"
  securityReviewer: "supply-chain-security"
  platform: "staging-platform"
residualRisks: []
```

Mọi giá trị Boolean `true` trong mẫu **phải được chứng minh bằng evidence thực tế**; không copy mẫu rồi ký duyệt. Dữ liệu kiểm chứng còn phải mô tả **những cluster/namespace ngoài scope**: nếu mới dọn staging, không thể kết luận production đã sạch.

### 19.1 Bằng chứng theo ba thời điểm

| Thời điểm | Lưu gì? | Mục đích |
| --- | --- | --- |
| **Trước thay đổi** | Old digest, support notice, inventory, exposure, exception nếu có | Xác định rủi ro và phạm vi ban đầu |
| **Trong thay đổi** | Build/attestation, image promotion, approvals, rollout events, health/SLO | Phát hiện sai mục tiêu và khả năng rollback |
| **Sau thay đổi** | Live imageIDs, GitOps refs, policy deny old, revoke ngoại lệ, alerts ổn định | Chứng minh retirement thực tế |

Ghi UTC, cluster/namespace, collector/tool version, status, raw evidence location và owner. Nếu logs chứa Secret/PII, lưu trong kho được quản trị và tạo bản redacted riêng cho báo cáo.

## 20. Ngừng sử dụng không đồng nghĩa xóa ngay khỏi registry

### 20.1 Các trạng thái retirement cần phân biệt

| Trạng thái | Nghĩa | Được làm gì? |
| --- | --- | --- |
| `DEPRECATED` | Có phiên bản thay thế; đã có thông báo dừng hỗ trợ | Cảnh báo/ưu tiên migration, có thể chưa enforce block |
| `BLOCK_NEW_DEPLOYS` | Artifact không được tạo workload mới ngoài exception | Giữ evidence và khả năng recovery đúng chính sách |
| `NO_LIVE_WORKLOAD` | Kiểm kê chứng minh không còn workload thuộc scope dùng digest cũ | Chưa chứng minh registry/cache đã xóa |
| `NO_DESIRED_REFERENCES` | GitOps/controllers/jobTemplate không còn image cũ | Phòng tránh image cũ bị tái tạo khi controller reconcile |
| `QUARANTINED` | Registry policy hạn chế pull/promotion/visibility theo thiết kế | Phải đánh giá Pod restart/recovery và image retention |
| `RETIRED` | Chính sách chặn new deploy, không còn use/ref, exception đã thu hồi | Có thể quyết định archival/cleanup theo retention |
| `DELETED` | Artifact được xóa khỏi nơi lưu cụ thể sau review | Không bảo đảm node caches/backups/other registries sạch |

**“Ngừng sử dụng” nên được định nghĩa bằng kiểm tra workload + controller + gate**, không chỉ thao tác xóa blob khỏi registry. Nếu xóa digest mà StatefulSet vẫn cần pull trên node mới, dịch vụ có thể bị outage. Nếu không có bản lưu cần thiết cho forensic/legal hold hoặc rollback hợp lệ, registry cleanup nên theo retention policy và có owner/phê duyệt.

### 20.2 Thứ tự thu hồi đề xuất

1. Kiểm kê mọi môi trường có quyền pull/triển khai image cũ.
2. Bật block promotion/new deploy; hoàn tất thay controller templates và all live workloads.
3. Xác minh các ngoại lệ EOL cho old digest đã hết hạn hoặc được revoke, **không còn được gate chấp nhận**.
4. Kiểm tra policy **positive** với digest mới và **negative** với digest cũ trong staging.
5. Xác minh image digest mới có trust evidence, SLO, startup/health và runtime telemetry đạt yêu cầu.
6. Kiểm tra Jobs/CronJobs/scheduled tasks, HPA/ReplicaSets và namespace không do GitOps quản lý.
7. Xem backup, rollback plan, forensic retention và registry replication trước khi quyết định xóa/quarantine.
8. Ghi retirement record với scope, timestamps, approvals và residual risks.

### 20.3 Rủi ro từ xóa và tái sử dụng tag

- **Xóa tag** khác **xóa digest/blobs**: registry có thể có nhiều tags, retention và garbage collection riêng.
- Registry có thể giữ layers/digests theo reference hoặc replication; điều này **không** chứng minh artifact còn đang chạy.
- Một tag cũ được gán lại digest mới có thể khiến reviewer nhầm “đã update” dù tên tag vẫn vậy; ngược lại digest cũ có thể còn được tham chiếu trực tiếp.
- `imagePullPolicy: IfNotPresent` cùng cache trên node và mutable tag có thể gây kết quả khác nhau; **digest-pin** giúp nhất quán artifact nhưng buộc quy trình update chủ động.
- Không chạy `docker system prune` trên shared host/node hoặc xóa GC registry khi chưa có inventory/retention/capacity assessment.

## 21. Observability và SLO cho quy trình cập nhật

### 21.1 Những thước đo nên duy trì

| SLI / metric | Cách dùng | Lưu ý diễn giải |
| --- | --- | --- |
| `unsupported_live_pods` | Đếm Pod có digest được xác nhận EOL theo scope | Cần imageID/digest mapping, không chỉ tên tag |
| `unsupported_desired_controllers` | Đếm templates còn trỏ EOL | Include CronJob, init, sidecars |
| `unknown_support_status` | Gaps trong SBOM/vendor mapping/scanner | Không báo thành zero CVE |
| `days_to_eol` | Ưu tiên nâng trước deadline | Vendor lifecycle/extended support phải cập nhật |
| `remediation_lead_time` | Từ detection tới deployed maintained digest | Đừng đo chỉ đến PR merged |
| `exception_count_by_policy` | Đo rủi ro đang được chấp nhận | Tách emergency exceptions và grace period |
| `expired_exception_active` | Tìm bypass quá hạn còn hiệu lực | Ưu tiên security investigation |
| `old_digest_pull_requests` | Truy dấu app/builders còn dùng image cũ | Pull ≠ running; kiểm chứng nguồn |
| `rollout_failure_rate` | Đo tương thích/availability khi nâng base | Phân biệt app error, image pull và admission |
| `gate_checker_error_rate` | Phát hiện verifier/vendor data source outage | Tách failed check khỏi policy denial |
| `image_provenance_coverage` | Bao nhiêu release digest có signed evidence | Signature không thay support status |
| `time_to_revoke_exception` | Đo tính thực thi TTL | Xác nhận cả gate enforcement và workload reconciliation |

### 21.2 Khi nào cần cảnh báo on-call?

- Image EOL đang chạy ở workload có dữ liệu nhạy cảm hoặc quyền host/cloud cao mà không có exception hợp lệ.
- Exception hết hạn nhưng gate vẫn chấp nhận new workloads.
- Registry/CI admission verification down đúng lúc release khẩn, không có recovery path.
- Kết quả scan/SBOM thiếu hoặc trusted vendor lifecycle source không thể xác minh.
- Rollout báo success nhưng còn imageID old ở node/namespace thuộc mục tiêu.
- Có người sửa namespace selectors, policy exceptions, signer trust root hoặc CI gate để bypass.

Cảnh báo phải gắn owner và đường khắc phục. Một biểu đồ có `0 unsupported images` trong khi `support_unknown` rất cao **không phải thành tích bảo mật**.

## 22. Những lỗi chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân có thể | Hành động đúng |
| --- | --- | --- |
| Scanner báo “0 CVE” với image lâu năm | DB không nhận diện distro/EOL hoặc thiếu SBOM | Xác minh distro/runtime lifecycle, source/DB age |
| Image vừa build nhưng bị EOL | Base OS/runtime/framework cũ | Rebuild trên branch maintained, update dependencies |
| EOL scanner false positive với package vendor đã backport | Không hiểu vendor package version/security advisory | Kiểm tra distro advisory và build provenance |
| Docker `image inspect` có Created mới | Image mới được build trên base EOL | Không dùng created timestamp làm support evidence |
| Deployment manifest mới, Pod vẫn image cũ | Rollout Pending/OnDelete/partition/ReplicaSet cũ | Inventory desired+observed, events, HPA/PDB |
| `kubectl rollout status` PASS nhưng policy EOL chưa đạt | Availability không đánh giá lifecycle | Chạy support/signature gate và so imageIDs |
| CronJob vẫn sinh Jobs dùng digest EOL | `jobTemplate` chưa update | Sửa CronJob qua GitOps, xem Jobs còn chạy |
| Sidecar/init container còn EOL | Chỉ scan main container | Kiểm kê toàn spec và injected containers |
| OCI index digest khác runtime imageID | Multi-arch child manifest/CRI formatting | Normalize digest và platform, đối chiếu registry |
| New image startup lỗi | ABI/runtime/framework/UID/certs/volume compatibility | Stage tests, readiness/events, sửa rồi roll-forward |
| Admission webhook timeout | Checker TLS/service/network lỗi | Sửa HA/CA/service, không tắt trust gate |
| Image support verdict UNKNOWN | Vendor notice/SBOM missing hoặc data stale | HOLD, bổ sung bằng chứng, không chọn Supported tùy ý |
| Exception có ticket nhưng gate từ chối | Scope, TTL, policy ID hoặc approval không khớp | Đọc denial, không tự sửa nhãn bypass |
| Exception hết hạn, Pod cũ vẫn Running | Admission chỉ xét requests mới | Reconcile existing workloads, quyết định containment có kiểm soát |
| `kubectl rollout undo` bị từ chối | Old revision trỏ image EOL/unsigned | Chọn fallback digest còn supported hoặc phê duyệt incident riêng |
| Xóa registry digest gây ImagePullBackOff | Pod/node mới vẫn cần pull digest đó | Thiết kế retention/rollback trước registry cleanup |
| HPA không tăng replicas sau EOL block | Admission từ chối new Pod | Sửa desired image/exception theo policy, không tăng quota vô cớ |
| `docker context` trỏ Engine khác | CLI local/remote nhầm | Kiểm tra ownership/context trước thay image/prune |
| Không có logs về imageID cũ | Logs/telemetry missing hoặc container đã bị xóa | `INCONCLUSIVE`, dùng audit/registry/CRI records, không tự xác nhận sạch |

### 22.1 Câu hỏi khi thiếu bằng chứng

Phải phân biệt bốn câu:

1. **Chưa thấy image EOL** trong namespace được kiểm kê.
2. **Đã chứng minh không còn image EOL** trong toàn bộ scope, với nguồn và thời điểm rõ.
3. **Không thể xác minh support** vì metadata/nguồn lifecycle thiếu.
4. **Đã có exception đúng scope và còn hiệu lực**, nhưng đang chờ migration.

Chỉ câu (2) cho phép báo retirement PASS trong scope đã định. Câu (1) phụ thuộc coverage, câu (3) là `UNKNOWN` và câu (4) là **rủi ro được chấp nhận tạm thời**, không phải remediation hoàn tất.

## 23. Checklist trước khi dừng image EOL và duyệt ngoại lệ

### Inventory và lifecycle

- [ ] Có inventory image **spec references** và **runtime imageIDs** theo cluster/namespace/Pod UID/node.
- [ ] Đã bao phủ Deployment, StatefulSet, DaemonSet, Job, CronJob, init/sidecar và ephemeral containers theo scope.
- [ ] Đã xác minh OS/runtime/framework/publisher support bằng nguồn chính thức, edition, entitlement và UTC checkedAt.
- [ ] Unknown/missing SBOM/source được ghi `UNKNOWN`, không coi là supported.
- [ ] Có image digest/platform mapping cho amd64/arm64 và các OCI manifests.
- [ ] Đã xác minh scanner DB, SBOM chất lượng, signature và provenance riêng biệt.
- [ ] Có owner và remediation deadline dựa trên blast radius (host access, data, cloud IAM, internet exposure).

### Rebuild và migration

- [ ] Base/runtime/image publisher thay thế **còn được duy trì** với bằng chứng.
- [ ] Builder/dependencies được review; không embed secret bằng build ARG/ENV/layers.
- [ ] Candidate image được build, scan, SBOM, ký và promote **đúng immutable digest**.
- [ ] Đã test API/ABI, certs, UID, writable paths, health checks, app behavior và performance/SLO.
- [ ] Rollout theo canary/rolling strategy với resource headroom, PDB/HPA và rollback/roll-forward plan.
- [ ] Fallback digest nếu có cũng supported/approved, không auto-undo về EOL revision.
- [ ] Controller desired state và live Pods đã được đối soát; không còn image cũ ở targeted workloads.
- [ ] Registry retention/backup/legal hold được review trước purge/quarantine.

### Ngoại lệ khẩn cấp

- [ ] Ngoại lệ chỉ xử lý **rule EOL cụ thể**, không tự bypass image signature, secret leak hoặc Pod Security.
- [ ] Record có policy ID, immutable digest, cluster/namespace/workload/platform và environment.
- [ ] Có reason, risk owner, security approver độc lập, UTC `validFrom/expiresAt` và remediation plan.
- [ ] Biện pháp bù trừ (egress, SA, runtime monitoring, isolation) đã được thử và có evidence.
- [ ] Người triển khai không tự điều khiển bypass bằng label/Helm values/env var/trust store.
- [ ] Kiểm thử âm sai digest/namespace/TTL, unknown, checker error và chính thời điểm hết hạn.
- [ ] Ngoại lệ đã thu hồi tự động hoặc theo quy trình, đồng thời có đối soát Pod cũ còn tồn tại.
- [ ] Break-glass quyền JIT, logging/audit và post-incident review rõ ràng.

### Monitoring, kiểm chứng và bàn giao

- [ ] CI fail-closed khi support UNKNOWN/checker lỗi; job promote phụ thuộc gate thật sự thành công.
- [ ] Admission policy có HA/timeout/recovery, không fail-open toàn cluster khi verifier down.
- [ ] Đã thử **ALLOW candidate** và **DENY retired digest** trong staging; không nới production policy để làm lab.
- [ ] Ghi UTC timestamps, scan version, vendor evidence, image digest/index/child platforms, GitOps revision.
- [ ] Có theo dõi `unsupported_live_pods`, exception expiry, registry old-digest pulls và rollout SLO.
- [ ] Đã dọn namespace/Docker artifacts **chỉ của lab**, không xóa shared volumes/namespaces.
- [ ] Báo cáo phân biệt `PASS`, `FAIL`, `UNKNOWN`, `INCONCLUSIVE` và `CONDITIONAL_ALLOW`.
- [ ] Không kết luận “không còn image EOL” khi mới chỉ thay tag hoặc mới kiểm tra một namespace.

## 24. Câu hỏi tự kiểm tra

1. Image được build hôm qua và scanner không có CVE có nhất thiết còn được upstream hỗ trợ không? Vì sao?
2. Khi nào cần xem support status của base OS, runtime, framework và image publisher độc lập?
3. “Image tag vẫn còn pull được” có chứng minh image được duy trì không?
4. OCI index digest và platform manifest digest khác nhau ra sao khi cluster có amd64/arm64 nodes?
5. `image` trong Pod spec và `imageID` trong Pod status cung cấp các loại bằng chứng nào?
6. Vì sao phải kiểm kê CronJob, init containers và DaemonSet ngoài Deployments?
7. Một image signed có thể EOL không? Một image supported có thể còn CVE chưa vá không?
8. Khi scanner/lifecycle source không phản hồi, tại sao không trả `SUPPORTED`?
9. Ngoại lệ EOL nên ràng buộc vào tag hay immutable digest? Vì sao?
10. Những trường nào bắt buộc trong emergency exception record để chống tái sử dụng?
11. Vì sao chỉ có ticket hoặc annotation `skipSecurityCheck` không đủ làm bằng chứng phê duyệt?
12. Nếu ngoại lệ đã hết TTL, chuyện gì xảy ra với Pod đã được tạo trước đó?
13. `kubectl rollout status` PASS có chứng minh scanner/signature/lifecycle PASS không?
14. Khi nào `kubectl rollout undo` có thể làm tăng rủi ro bảo mật?
15. Vì sao xóa registry digest trước khi thay CronJob/StatefulSet template có thể gây outage?
16. Trong lab mô phỏng, điều gì phải xảy ra với sai digest, sai namespace, chưa hiệu lực, hết hạn?
17. Có thể dùng `APPROVED_EOL_EXCEPTION` để bỏ qua Secret leak hoặc privileged Pod không?
18. Làm sao xác nhận image cũ không còn sống trong scope **ngoài** việc kiểm tra Deployment template?
19. Cần kiểm chứng gì sau khi có image mới nếu ứng dụng phụ thuộc CA bundle, UID mapping hoặc ABI?
20. Mức độ ưu tiên remediation thay đổi thế nào khi image EOL được gắn với cloud admin identity?
21. Vì sao `unsupported_live_pods=0` nhưng `unknown_support_status` cao chưa phải trạng thái an toàn?
22. Một ngoại lệ expired nhưng policy vẫn cho deploy cần được phân loại thế nào?
23. Nếu registry verifier không có mạng trong lúc cần hotfix, các lựa chọn an toàn hơn mở fail-open toàn cluster là gì?
24. Ba bằng chứng nào chứng minh đã **retire** old digest thay vì chỉ đổi tag?

## Tài liệu tham khảo

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digests, pull policy và trách nhiệm quản lý artifact.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling update, revisions và rollback semantics.
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): jobTemplate và các công việc chạy theo lịch.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): update strategies và điều kiện giữ Pod cũ.
- [Kubernetes — DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): lifecycle Pods trên nodes.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): webhook matching, `failurePolicy` và thời gian chờ.
- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/): availability, fail-open và validation final state.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): rebuild images, chọn base và cải thiện supply-chain.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations.
- [Docker — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): đọc metadata artifact trong môi trường Docker.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): digests, image manifests, image indexes và annotations.
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/): image signing, verification và attestation workflows.
- [SLSA Framework](https://slsa.dev/): provenance và integrity của software supply chain.
- [NIST SP 800-40 Rev. 4](https://csrc.nist.gov/pubs/sp/800/40/r4/final): quản lý vá và bảo trì phòng ngừa cho hệ thống doanh nghiệp.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): tín hiệu về lỗ hổng đã có bằng chứng khai thác để ưu tiên xử lý, không phải nguồn xác định EOL.

**Lưu ý áp dụng:** ngày EOL và entitlement của mỗi vendor có thể thay đổi, kể cả khi phiên bản đã có extended support hoặc image repository được chuyển nhà duy trì. Không dùng các ngày, digest, ticket và namespace **giả** trong bài để đưa ra quyết định production. Hãy xác minh nguồn vòng đời chính thức của chính **OS/runtime/framework/publisher đang dùng**, cùng phiên bản Kubernetes/CRI, CI policy, CNI, registry và data classification của tổ chức. Các lab trong bài được tài liệu hóa, **chưa chạy trên Docker/Kubernetes thực tế**.

**Ghi nhớ:** Ngừng sử dụng image hết hỗ trợ là **một quy trình chấm dứt rủi ro**, không phải đổi tag hoặc xóa image khỏi registry. Cần có bằng chứng support status, SBOM, signature/provenance, immutable digest, inventory desired/live workloads, thử nghiệm rollout và policy **ALLOW bản mới/DENY bản cũ**. Ngoại lệ khẩn cấp chỉ chấp nhận rủi ro **tạm thời, đúng digest và phạm vi, được duyệt độc lập và có kiểm soát bù trừ**; nó phải hết hiệu lực thực sự và không được biến lỗi bộ kiểm tra thành PASS.
