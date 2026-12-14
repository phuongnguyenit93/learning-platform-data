# Chỉ số về image, bản vá, đặc quyền và thời gian xử lý

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container từ build, phân phối đến runtime.  
> **Chương:** Quản trị bảo mật  
> **Đề bài:** Thiết kế và vận hành bộ chỉ số quản trị có thể kiểm toán cho **image security**, **remediation/patch**, **privileged workloads** và **thời gian phát hiện, phản ứng, khắc phục**.  
> **Nguyên tắc:** Mọi tỷ lệ đều có mẫu số, điều kiện vào tử số, phạm vi, thời gian, nguồn bằng chứng và người chịu trách nhiệm.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau bài học này, người học có thể:

1. Phân biệt raw observation, metric, KPI, SLI, SLO và SLA trong bảo mật container.
2. Định nghĩa đúng **đơn vị đo, mẫu số, tử số, snapshot/rolling window, UNKNOWN/N/A và owner**.
3. Nối dữ liệu từ build/CI/registry/SBOM/scanner/signature đến OCI digest, Kubernetes Pod UID/container ID/imageID và service owner.
4. Tính scan coverage, SBOM coverage, provenance verification, tỷ lệ image không được phê duyệt và độ mới scan, không coi “scanned” đồng nghĩa “clean”.
5. Tính vulnerability exposure theo **image digests, active container instances và services**, tránh đếm trùng cùng CVE.
6. Xác định mốc thời gian của quy trình vá: advisory/alert, triage, fix available, base/image rebuild, approval, deploy, runtime readback.
7. Giải thích MTTD, MTTA, MTTC/MTTR, percentiles, overdue aging và ý nghĩa các ticket chưa đóng.
8. Đo privileged/root/hostPath/host namespaces/Linux capabilities/ServiceAccount-RBAC và policy enforcement theo đúng lớp, OS và quyền được duyệt.
9. Dùng security governance metrics để ưu tiên theo exploit evidence, dữ liệu/IAM/ingress và khả năng có bản vá.
10. Thiết kế dashboards có data quality, source freshness, audit trace, exception expiry và risk owner.
11. Thực hành các lab **offline hoặc chỉ đọc** với `jq`/`kubectl`, không thay production hay tạo Pod đặc quyền.
12. Chứng minh được một kết luận “đã khắc phục” bằng evidence và readback runtime, không chỉ bằng CI status.

**Tình huống:** Báo cáo tuần ghi “98% image đã quét; 90% critical CVE đã vá; 0 privileged Pods; MTTR 30 phút”. Nhưng registry inventory bỏ qua image digest cũ ở cluster dự phòng. Ticket CVE được đóng sau khi CI build image mới dù rollout chưa chạy. Script chỉ đọc `spec.containers[0].securityContext.privileged` nên bỏ sót init container privileged và hostPath. SOC tính MTTR từ lúc người trực mở ticket tới lúc bấm acknowledge, không phải từ alert đến khi threat được containment.

Báo cáo trên có thể đúng với các truy vấn hẹp nhưng **sai với quyết định bảo mật**. Bài học yêu cầu viết phép đo đủ rõ để một người khác có thể **tái tính**, kiểm toán và ra hành động chính xác.

**Giới hạn an toàn:** lab chỉ truy metadata qua RBAC đã có hoặc phân tích dữ liệu giả trên máy học viên; không đọc Secret payload, không mount runtime socket, không chạy image nghi nhiễm và không sửa production để “làm đẹp” chỉ số.

## 2. Metric, KPI, SLI, SLO, SLA và evidence

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Raw observation** | Giá trị thô lấy từ công cụ/API | Pod status `imageID` kèm collection time |
| **Metric** | Hàm tính từ dữ liệu với một định nghĩa cố định | 44/50 active manifest digests được scan còn mới |
| **Indicator** | Phép đo hỗ trợ diễn giải một tình trạng | Tỷ lệ scan coverage theo cluster |
| **KPI** | Chỉ số liên hệ mục tiêu quản trị | % affected production services được xử lý đúng policy |
| **SLI** | Biến đo một mức chất lượng cụ thể | % advisories triaged trong allowed window |
| **SLO** | Mục tiêu nội bộ cho SLI trong một kỳ | Mục tiêu ví dụ: ≥95% triage on-time |
| **SLA** | Cam kết theo hợp đồng và điều khoản tương ứng | Thời hạn trả lời sự cố theo hợp đồng |
| **Risk threshold** | Ngưỡng cần hành động dù không phải SLA | Không chấp nhận privileged app không ngoại lệ |
| **Evidence** | Tài liệu/records có nguồn và thời gian kiểm lại được | Scanner report + DB version + digest |
| **Confidence** | Độ đầy đủ/đáng tin của bằng chứng | VERIFIED, PARTIAL, UNKNOWN, CONFLICT |

**SLO không đồng nghĩa SLA.** Ngưỡng 95% ở trên hoàn toàn giả định, không phải industry standard. Tổ chức phải phê duyệt mục tiêu theo threat/risk và coverage.

### 2.1. Công thức tỷ lệ

Nếu \(E(t)\) là tập eligible assets ở thời điểm \(t\), \(P(t)\) là tập pass condition:

\[
\operatorname{coverage}(t)=\frac{|P(t)\cap E(t)|}{|E(t)|}\times100\%.
\]

Việc khó không nằm ở phép chia mà ở định nghĩa **eligible**, **pass**, **time**. “Image” có thể là registry repository, tag, OCI index, platform manifest, image config digest, image vừa build, active instance, Pod, workload controller hoặc service. Không dùng lẫn các mẫu số.

Ví dụ giả: tại 09:00 UTC một cluster inventory đầy đủ có 50 **unique active platform manifest digests**, 44 manifest có scan trusted với DB cập nhật trong 24h. Coverage = 88%. Trong 6 còn lại, 2 chưa quét, 4 không resolve được report nên **UNKNOWN**. Cả 6 vẫn thuộc mẫu số; không tính 44/(44+2) để che unknown.

**Mẫu số bằng 0:** report N/A/NO_ELIGIBLE_ASSETS, không tự gán 100%.

### 2.2. Trạng thái đánh giá

| State | Cách dùng | Tác động lên pass rate |
|---|---|---|
| VERIFIED_PASS | Có evidence điều kiện đạt | Vào tử số nếu eligible |
| VERIFIED_FAIL | Có evidence không đạt | Chỉ mẫu số |
| UNKNOWN | Eligible asset thiếu evidence | Chỉ mẫu số, đồng thời báo gap |
| STALE_EVIDENCE | Report quá ngưỡng freshness | Không coi là pass hiện tại |
| NOT_APPLICABLE | Không thuộc control theo product/policy có bằng chứng | Loại khỏi eligible, công bố riêng |
| EXCEPTION_APPROVED | Vẫn sai baseline nhưng risk accepted theo scope/expiry | Không tự chuyển PASS |
| CONFLICTING_EVIDENCE | Sources mâu thuẫn | Cần reconcile, không tự chọn nguồn tốt |
| NOT_YET_DEPLOYED | Release đã ký/build nhưng chưa có runtime | Tách artifact gate và runtime adoption |

**Không** tự chuyển UNKNOWN/INHERITED thành PASS. Một tool không có quyền đọc host/provider source chưa đủ để kết luận hardening.

## 3. Đơn vị tính và định danh tài sản

| Đơn vị | Khóa định danh | Khi nào dùng |
|---|---|---|
| Registry repository | Registry/account/repository | IAM, owner, retention |
| Tag | Repository/tag và **observation time** | Release intent và tag audit |
| OCI index | Registry/repo/index digest | Multi-architecture release identity |
| Platform manifest | Repo/manifest digest/platform | SBOM/scan per OS/architecture |
| Image config | Config digest | Engine local image metadata, **không thay manifest** |
| CI build | Build run/commit/artifact digest | Provenance, builder trust, patch deployment |
| Workload controller | Cluster/namespace/controller UID | Release ownership and rollout |
| Pod | Cluster/namespace/Pod UID | Runtime snapshot và lifecycle |
| Container instance | Cluster/full CRI container ID/start-stop time | Process alert join/restarts |
| Service | Trusted service catalog ID | Business risk, owner |
| Finding | CVE/advisory + artifact/package + source/version | Ticket lifecycle |
| Remediation case | Ticket/change ID + affected scope | MTTA/MTTR, risk decision |
| Exception | Exception ID + exact policy/asset scope | Approval/expiry |

**Không dùng tag làm content identity:** tag có thể thay đổi. CI có thể ký OCI index digest nhưng runtime chạy platform manifest khác digest; cần verified index membership thay vì kết luận mismatch đồng nghĩa supply-chain compromise.

### 3.1. Artifact coverage khác runtime impact

- **Unique active digest coverage:** cùng một digest xuất hiện ở 1000 Pods vẫn chỉ là 1 artifact.
- **Runtime instance coverage:** digest đó có thể chiếm 1000 container instances, phản ánh exposure vận hành.
- **Service coverage:** cùng digest chạy trong nhiều services/tenants có blast radius và owners khác nhau.
- **Workload controller coverage:** một Deployment với 10 Pods khác một Deployment với 1 Pod; nên ghi hai views.

Không được chọn mẫu số đem lại tỷ lệ “xanh” hơn. Báo cáo cả unique artifacts, active instances và affected service count nếu cả ba giúp ra quyết định.

### 3.2. Pod nhiều container và historical jobs

Một Pod có regular, init, restartable sidecar theo init-container semantics và ephemeral debug containers. Mỗi container có image, securityContext, permissions và runtime identity riêng. Kiểm chỉ container đầu tiên sẽ bỏ sót image và privilege exposure.

Container restart thường đổi CRI containerID dù Pod UID có thể giữ. Completed Job/Pod có thể đã bị dọn; live API không chứng minh toàn bộ dữ liệu lịch sử. Chỉ số theo kỳ cần historical snapshots và các records `FORENSIC_GAP` cho phần mất.

## 4. Kiến trúc dữ liệu có thể kiểm toán

```mermaid
flowchart TD
  CI["CI/build, base digest, provenance"] --> N["Normalize and join identities"]
  REG["Registry manifests, signatures, tag audit"] --> N
  SB["SBOM, scanner, VEX, vendor advisory"] --> N
  K8S["K8s/CRI imageID, Pod UID, controllers"] --> N
  IDM["RBAC/IAM, admission, PSS, RuntimeClass"] --> N
  SOC["Runtime events, CNI, process alerts"] --> N
  N --> Q["Validate freshness, accuracy, missing and conflicts"]
  Q --> M["Metric contract: units, numerator/denominator/window"]
  M --> D["Role-based dashboards and alerts"]
  M --> R["Finding/exception/owner/remediation ticket"]
  R --> VER["Approved fix, canary and runtime readback"]
  VER --> N
```

### 4.1. Những thời gian cần lưu riêng

- **Event time:** hành động thực xảy ra, như process start/Pod start/advisory published.
- **Collection time:** lúc collector lấy API snapshot.
- **Ingestion time:** lúc analytics/warehouse nhận event.
- **Assessment time:** lúc evaluator đưa ra trạng thái VERIFIED/UNKNOWN.
- **Change/deployment time:** lúc release/rollout thực hiện, không nhất thiết lúc mọi Pods thay.

Một runtime alert lúc 10:00 có thể đến SIEM lúc 10:07; nếu dùng ingest time làm occurrence time, correlation với container lifetime và MTTD bị sai. Dùng UTC timestamps, kiểm time skew, out-of-order/dropped events và retention.

### 4.2. Thu metadata vừa đủ

Collector nên có `get/list/watch` các resources theo RBAC tối thiểu, không tự xin cluster-admin. Không truy `kubectl get secrets -o yaml` để tính governance. Không đưa Docker socket/cloud IAM admin keys vào collector chỉ để “tăng visibility”. Snapshot evidence có ACL/retention/redaction, metadata đủ cho hashing/custody khi cần và giám sát chính sức khỏe của collector.

**Mọi phép đo phải nói rõ phần nào không quan sát được.** Nếu một cluster disconnected hoặc provider-managed service không expose Pod API, cần data source tương ứng (task/revision/execution identity) hoặc báo UNKNOWN; không trộn giả vào Kubernetes denominator.

## 5. Metric Contract: hợp đồng định nghĩa trước dashboard

```yaml
# MẪU THIẾT KẾ, không phải Kubernetes API.
metric:
  id: active_manifest_scan_coverage
  displayName: "Scan coverage of active platform manifest digests"
  version: "1.0"
  unit: "percent"
  assetUnit: "unique platform manifest digest"
  eligiblePopulation: "running containers across approved cluster inventory"
  numeratorRule: "eligible manifests with trusted scan in freshness window"
  denominatorRule: "all active manifests, including UNKNOWN"
  excludedOnlyIf: "documented NOT_APPLICABLE"
  window: "UTC daily snapshot"
  freshnessPolicyRef: "approved-source-freshness-policy"
  sources:
    - kubernetes-container-status
    - oci-registry
    - scanner-evidence
  dimensions:
    - environment
    - cluster
    - architecture
    - serviceOwner
  unknownRule: "eligible UNKNOWN remains in denominator"
  owner: "platform-security"
  targetPolicyRef: "approved-security-slo"
  changeControl: "metric-definition-review"
```

Mẫu trên không phải chính sách production và không quy định ngưỡng mọi tổ chức phải theo. Một Metric Contract nên trả lời:

1. Chỉ số giúp ai quyết định gì?
2. Asset eligible có inventory đầy đủ chưa?
3. Tài sản unique theo key nào, nhất quán qua restart/redeploy không?
4. Numerator cần những loại evidence nào?
5. Thời gian là daily snapshot/rolling 24h/weekly cohort?
6. Cửa sổ freshness của scanner/sensor/registry audit được quản lý ra sao?
7. UNKNOWN/stale/N/A/exceptions có được công bố tách biệt không?
8. Có thể tái tính historical cohorts sau vendor advisory update không?
9. Có thể drill down từ KPI đến digest/Pod UID/ticket/owner không?
10. Version/owner của định nghĩa có được approve khi đổi không?

**Không so trend giữa hai phiên bản metric** nếu đã thay mẫu số hay nguồn dữ liệu mà không ghi nhận. Một dashboard giảm số CVE vì scanner bị tắt là **data-quality incident**, không phải cải thiện security.

## 6. Danh mục chỉ số tối thiểu của DevSecOps Container Security

| Nhóm | Metric mẫu | Câu hỏi được trả lời |
|---|---|---|
| Inventory | Active artifact identity coverage | Biết image digest của tất cả workload đang chạy chưa? |
| Image | SBOM coverage by active digest | Image có SBOM đủ theo policy không? |
| Image | Scanner coverage và freshness | Scanner có đo đúng artifact và với DB còn mới? |
| Image | Signature/provenance verification coverage | Artifact có nguồn/builder được xác minh theo policy? |
| Image | Mutable tag/unapproved image usage | Tỷ lệ workload không dùng approved immutable digest? |
| Image | Base image EOL exposure | Có workload chạy base/support branch hết hạn không? |
| Patch | Affected active instance/service rate | Có bao nhiêu containers/services vẫn chạy affected digest? |
| Patch | Fix available → verified rollout latency | Từ fix available đến tất cả instance sạch mất bao lâu? |
| Patch | Risk-tier on-time closure/overdue findings | Rủi ro nào vượt thời hạn và đang tiếp tục exposed? |
| Privilege | Privileged container instance rate | App/init/sidecar/debug nào có privilege rộng? |
| Privilege | HostPath/host namespace/runtime socket exposure | Có host access không được duyệt không? |
| Privilege | High-risk RBAC permissions | Có identities có quyền vượt least privilege? |
| Policy | PSA enforce/policy exception coverage | Admission enforcement ở namespace/workload nào? |
| Response | Detection/acknowledgment/containment/verification times | Phát hiện, phản ứng, giảm rủi ro và chứng minh sạch nhanh không? |
| Response | Alert enrichment coverage | Event có Pod UID/containerID/imageID/owner? |
| Governance | Exceptions expiring/overdue | Có rủi ro nào bị chấp thuận quá lâu? |
| Quality | Collector/scan DB/advisory freshness and UNKNOWN rate | Hệ đo có đáng tin, có blind spots không? |

Không có bộ “industry targets” cố định cho tất cả chỉ số. Cần thống nhất risk tier, exposure, support contract, collection capabilities, application ownership và SLO do tổ chức phê duyệt.

## 7. Đo inventory và độ tin cậy của image identity

### 7.1. Tỷ lệ resolve imageID thành digest có thể kiểm chứng

**Mục đích:** biết một container instance đang chạy artifact nào, không chỉ đọc tag hiện tại.

\[
\text{DigestIdentityCoverage} =
\frac{\text{số active container instances được ánh xạ sang OCI artifact verified}}
{\text{tổng active container instances đủ điều kiện}}\times 100\%.
\]

Một instance vào tử số khi có cluster identity + Pod UID + full container ID + raw runtime imageID + ánh xạ rõ digest type (index/manifest/config) tới registry content hoặc release provenance, với evidence timestamp. Một hash có tiền tố `sha256` **không tự** chứng minh đó là index digest đã ký.

**Denominator:** mọi container instance đang hoạt động (regular/init/sidecar/ephemeral theo scope), kể cả chưa resolve, không chỉ Pods có nhãn owner đầy đủ. Pending chưa có runtime container ID nên nên trình bày trong mẫu số riêng “declared workload image coverage” thay vì tự bỏ qua không báo.

**Phân loại:**

| Nhãn | Ý nghĩa |
|---|---|
| VERIFIED_DIGEST | Mapping có OCI/registry/CRI evidence đúng |
| RAW_IMAGE_ID_ONLY | Có imageID nhưng chưa biết digest type hoặc mapping |
| DECLARED_REF_ONLY | Chỉ biết spec image; container chưa start hoặc thiếu status |
| UNKNOWN_INSTANCE | Chưa đọc được Pod/runtime instance |
| NON_K8S_EXECUTION | Dùng provider task/revision identity, cần adapter riêng |

### 7.2. Vì sao index/manifest mapping ảnh hưởng security governance?

CI có thể ký multiarch OCI index I, trên node amd64 runtime tải manifest M-AMD, trên arm64 tải M-ARM. Nếu metric chỉ so `imageID == I`, các containers có manifest digest khác bị đánh “unapproved” sai hoặc không bao giờ vào numerator.

Một resolver đúng cần:

1. Dùng signed release index digest từ CI/registry.
2. Verify OCI index bytes và descriptors để chứng minh M thuộc I theo platform.
3. Đọc runtime imageID và xác định format theo CRI/runtime.
4. Join theo container/Pod/node architecture và timestamp.
5. Giữ confidence UNKNOWN nếu không đủ evidence.
6. Không tự remove prefix/convert hash mà không biết object identity.

**Đặc biệt:** image local Docker `.Id` thường gắn config identity, khác manifest/index; không lấy làm bằng chứng signer trust.

## 8. Chỉ số image scanning: coverage, freshness và finding status

### 8.1. Scan coverage

\[
\text{ScanCoverage} =
\frac{\text{unique active digests có verified scanner result}}
{\text{unique active digests trong scope}}\times100\%.
\]

“Verified result” tối thiểu phải chỉ ra: artifact digest, scanner name/version, vulnerability DB snapshot/date, scan finish timestamp, platform/OS ecosystem, successful execution và findings/limitations. Một job exit code zero nhưng report thiếu subject digest không nên tính PASS.

### 8.2. Scan freshness

Có hai cách đo bổ sung:

- **Snapshot fresh coverage:** % active digests với scan không quá threshold hiện hành.
- **Scan age distribution:** P50/P90/P95/max số giờ tính từ scanTime tới cutoffTime, theo environment/risk tier.

\[
\text{ScanAgeHours}_i = \frac{T_{\text{cutoff}}-T_{\text{scan},i}}{3600}.
\]

Scanner DB cũng cần **freshness riêng**: scan mới chạy nhưng DB lâu không sync có thể không phản ánh newly disclosed CVEs. Một advisory công bố sau scan khiến verdict “clean” phải được tái đánh giá, dù image digest không đổi.

### 8.3. Scanned không đồng nghĩa clean

| Metric | Đặt câu hỏi | Sai nếu |
|---|---|---|
| Scan coverage | Có quét image hay chưa? | Numerator = không có CVE |
| Scan freshness | Kết quả còn đúng window? | Bỏ qua DB age |
| Verified affected digest count | Bao nhiêu artifact thực affected? | Gộp false positives |
| Critical affected service count | Bao nhiêu business services exposed? | Đếm CVE occurrences trên packages |
| Fix-available backlog | Bao nhiêu findings có vendor patch khả dụng? | Tính thời hạn từ CVE publish không xét fix availability |
| Vendor-backport reconciled | Bao nhiêu mismatch đã đối chiếu official advisory? | “Ignore” mọi upstream version mismatch |
| Unknown/package inventory gap | Bao nhiêu image chưa đánh giá được? | Bỏ chúng khỏi mẫu số |
| False positive review latency | Bao lâu scanner-vendor conflict được giải quyết có bằng chứng? | Suppression không có expiry |

**Không tự so package version bằng chuỗi**: Debian/Ubuntu, RPM/RHEL/UBI, Alpine APK có epoch/revision/backport semantics riêng. Một CVE có thể có NVD upstream fixed version cao hơn Debian fixed revision nhưng distro package đã backport. Metric patched-status phải dựa vào **vendor/release/package build** và artifact thực.

## 9. SBOM, provenance, chữ ký và nguồn gốc image

### 9.1. SBOM coverage đúng phạm vi

\[
\text{SBOMCoverage} =
\frac{\text{số active image digests có SBOM gắn đúng subject}}
{\text{tổng active image digests}}\times100\%.
\]

Nhưng “có một file SBOM” không đủ. Cần thêm **SBOM completeness indicators**: có OS packages, language dependencies, copied native libraries, builder provenance/materials, per-platform differences và scanner detection gaps?

Một `scratch`/distroless image không có package database không đồng nghĩa SBOM đầy đủ hoặc không có lỗ hổng. Nên report tách `SBOM_PRESENT`, `SBOM_SUBJECT_VERIFIED`, `SBOM_COVERAGE_INCOMPLETE`, `UNKNOWN`.

### 9.2. Signature và provenance verification

Mẫu numerator chất lượng:

- OCI digest được verify bằng content-addressed lookup.
- Image signature được verify cryptographically bằng trust root/identity được policy chấp thuận.
- Attestation subject trùng image index/manifest theo model phát hành.
- Builder/source/workflow/materials đáp ứng policy (ví dụ SLSA-style provenance được verify).
- Signing identity chưa bị ảnh hưởng bởi compromised key/window mà risk policy đang xử lý.
- Result được timestamp/version hóa, không dựa vào screenshot chữ “verified”.

**Hai metric khác nhau:** `SignaturePresentRate` và `TrustedProvenanceVerifiedRate`. Thứ nhất cao mà thứ hai thấp vẫn là governance gap. Artifact có chữ ký hoàn toàn có thể chứa CVE hoặc có cấu hình runtime privileged.

### 9.3. Approved image policy và mutable tags

- **Declared-by-digest rate:** % Pod templates/tasks khai `registry/repo@sha256:...` thay vì tag mutable. Đơn vị là workload/container template.
- **Approved-runtime-image rate:** % active instances dùng artifact được registry/release policy duyệt, với OCI mapping được verify.
- **Unapproved/unknown image rate:** tách image không được phê duyệt với image không đủ evidence.
- **Registry audit completeness:** có theo dõi push/tag overwrite/delete/identity cho incident window không?
- **Base image support exposure:** tỷ lệ services đang dùng base OS/runtime đã EOL hoặc không có security support theo entitlement.

**Không coi tag pin “stable” là bất biến.** Image tag có thể trỏ digest khác tại những thời điểm khác nhau; historical mapping cần registry/CI audit, không suy từ current tag.

## 10. Đếm CVE và rủi ro mà không đếm trùng

### 10.1. Một CVE có nhiều bản ghi

Một CVE có thể xuất hiện trong:

- Nhiều package instances của một image.
- Nhiều image digests cùng base vulnerable.
- Nhiều scanner tools hoặc nhiều DB snapshots.
- Nhiều containers/Pods sử dụng cùng image.
- Nhiều clusters và nhiều business services.

Các đơn vị “CVE occurrences”, “unique CVE IDs”, “affected digests”, “affected instances” và “affected services” **không thể hoán đổi**.

Ví dụ giả:

| Artifact | CVE | Active instances | Service |
|---|---|---:|---|
| Digest A | CVE-X | 20 | payment-api |
| Digest B | CVE-X | 5 | settlement-job |
| Digest C | CVE-Y | 1 | reporting |

Kết quả là **2 unique CVE IDs**, **3 affected image digests**, **26 affected runtime instances**, **3 affected services**. Nếu một scanner tạo 4 records cho CVE-X trên A, thì không mặc định có thêm 4 rủi ro độc lập.

### 10.2. Risk weighting là tùy policy, không phải phép tính khách quan tuyệt đối

Một hướng phân loại là dùng risk tier thay vì điểm giả chính xác:

| Yếu tố | Tín hiệu | Hành động |
|---|---|---|
| Exploited in wild | CISA KEV/vendor threat advisory | Ưu tiên incident/patch triage |
| Vulnerable code reachable | Internet-facing input, network path, enabled feature | Xác minh exploitability/runtime exposure |
| Privileges | root/privileged/hostPath/IAM rộng | Ưu tiên do blast radius |
| Data sensitivity | Production secrets/regulated data | Tăng yêu cầu owner, logging và deadline |
| Fix availability | Vendor patched version/base digest available | Kích hoạt rebuild/deploy |
| Scanner confidence | Backport/vendor mismatch hoặc SBOM gap | Cần manual verification, không tự ignore |
| Compensating controls | Non-root/seccomp/NetworkPolicy/WAF/IAM | Giảm exposure, không gọi fixed |
| Workload lifecycle | Job ngắn hạn đã hoàn thành | Đánh giá historical impact, không xóa record |

**CVE severity không bằng exploitation evidence.** CVSS phản ánh đặc tính lỗ hổng, CISA KEV là tín hiệu known exploited, EPSS là dự đoán xác suất khai thác theo ngày; chúng không chứng minh workload đã bị compromise.

### 10.3. Định nghĩa open findings theo cohort

Một `findingKey` ví dụ:

```text
environment + serviceId + imageDigest + packageIdentity
+ vulnerabilityId + vendorAdvisoryScope + policyVersion
```

Những items khác source scanner có thể được reconcile thành một finding với nhiều evidences. Nhưng không gộp hai OS distributions/package builds nếu vendor status khác nhau. Nếu image digest mới đã vá nhưng image cũ còn chạy, finding trên runtime instances cũ **vẫn mở**.

## 11. Base image lifecycle và chỉ số exposure theo nguồn hỗ trợ

**Các tình trạng cần phân biệt:** image được công bố, base vendor phát patch, app image đã rebuild, registry publish, GitOps desired state thay đổi, actual Pods dùng digest mới, historical Jobs đã từng exposed.

Bảng chỉ số nên có:

| Metric | Mẫu số / phép tính | Ý nghĩa |
|---|---|---|
| Supported base coverage | Active app digests có base OS/runtime còn support / active app digests | Rủi ro EOL |
| Base image update lag | Time approved base digest available → downstream app rebuilt | Hiệu suất shared base platform |
| Downstream adoption coverage | Services sử dụng fixed base/final artifact / affected services | Mức lan tỏa bản vá |
| Old-base runtime share | Active instances có base lineage affected / affected-scope instances | Exposure thực tế |
| Vendor no-fix exception count | Risk-accepted affected artifacts with no vendor patch | Rủi ro còn lại cần theo dõi |
| Stale base provenance count | Active image digests thiếu verified base material | Inventory blind spots |

Khi vendor update base tag, workload không tự nhận patch. Khi CI rebuild app, Pod đang chạy cũng không tự đổi image. **Hai sự kiện đều có tính riêng**, không báo “runtime patched” trước khi có imageID readback.

## 12. Từng mốc thời gian của vòng đời khắc phục

### 12.1. Timeline

```mermaid
flowchart LR
  A["Advisory publish / vulnerability occurs"] --> B["Detection + ticket created"]
  B --> C["Triage and owner acceptance"]
  C --> D{"Fixed package/base available?"}
  D -- "Yes" --> E["Approved rebuild with new artifact digest"]
  D -- "No" --> M["Mitigation + monitored exception"]
  E --> F["Verify SBOM, scanner, signer and tests"]
  F --> G["Release/deploy approved digest"]
  G --> H["Runtime readback: all affected instances"]
  H --> I["Close with evidence and monitor"]
  M --> I
```

### 12.2. Mốc đo và câu hỏi

| Timestamp | Event | Không thay thế |
|---|---|---|
| `t_publication` | CVE/advisory vendor công bố | Thời điểm scanner biết |
| `t_detect` | Hệ thống tổ chức nhận/phát hiện finding | Vendor publication |
| `t_ticket` | Ticket được tạo | Analyst đã triage |
| `t_ack` | Team/owner xác nhận tiếp nhận | Thực hiện containment |
| `t_triage_done` | Tình trạng/risk/owner được xác minh | Đã có fix |
| `t_fix_available` | Vendor có patched package/artifact phù hợp | App image đã rebuild |
| `t_base_approved` | Shared base được verify/phê duyệt | Final app đã build |
| `t_app_rebuild` | CI tạo new image digest | Production deployed |
| `t_release_approved` | Security/release gates PASS | Canary đã thành công |
| `t_deploy_start` | Rollout bắt đầu | Tất cả old Pods đã biến mất |
| `t_containment` | Rủi ro immediate exposure được hạn chế hiệu quả | Đã vá mã lỗi |
| `t_runtime_verified` | Affected active scope không còn old digest, có evidence | Historical compromise resolved |
| `t_case_close` | Owner phê duyệt closure và residual risk | Tự chứng minh không có data exfil |

Các mốc phải ghi **eventTime UTC, source, asset/finding scope, confidence**, không dùng duy nhất timestamp của ticket thay cho mọi bước.

### 12.3. Khác nhau giữa “thời gian xử lý” và “thời gian chờ bản vá”

- **Time to triage:** `t_triage_done - t_detect`.
- **Ticket acknowledgment latency:** `t_ack - t_ticket`.
- **Vendor publication → detection lag:** `t_detect - t_publication`; có thể âm/lệch do phát hiện trước khi công bố, cần policy xử lý.
- **Patch availability → app rebuild:** `t_app_rebuild - t_fix_available`.
- **App rebuild → runtime verified:** `t_runtime_verified - t_app_rebuild`.
- **Fix available → runtime verified:** `t_runtime_verified - t_fix_available`, cho việc patch adoption.
- **Detection → mitigation/containment:** `t_containment - t_detect` nếu có containment event.
- **Detection → verified resolution:** `t_runtime_verified - t_detect`, nếu runtime clean criterion rõ.

Không trừ hai mốc không cùng incident/scope hoặc khác timezone mà chưa chuẩn hóa. Một vendor fix đã có trước thời điểm scanner phát hiện cho kết quả “availability→detect” âm nếu dùng sai định nghĩa; cần định nghĩa hợp lệ và hiển thị timeline.

## 13. MTTA, MTTD, MTTC, MTTR, MTTV: đặt tên theo điểm kết thúc

### 13.1. Các định nghĩa không được dùng lẫn

| Tên trong nội bộ | Khởi đầu được công bố | Kết thúc được công bố | Phản ánh |
|---|---|---|---|
| **MTTD** — Mean Time To Detect | Event/threat occurredAt hoặc first observable time | Detection event generated/accepted | Khả năng phát hiện; cần incident onset evidence |
| **MTTA** — Mean Time To Acknowledge | Alert/ticket receivedAt | Owner/on-call ack | Tốc độ tiếp nhận |
| **MTTT** — Mean Time To Triage | Finding detectedAt | Triage decision/owner validated | Năng lực phân loại |
| **MTTC** — Mean Time To Contain | Security event detectedAt hoặc incident declaredAt, theo policy | Exposure giảm bằng containment verified | Phản ứng ngăn thiệt hại |
| **MTTR** — Mean Time To Resolve/Remediate | Finding/incident start theo metric contract | Verified remediation/incident resolution | Tổng vòng xử lý được định nghĩa |
| **MTTV** — Mean Time To Verify | Approved change deployedAt | Effective runtime/security readback PASS | Khả năng chứng minh |
| **MTTP** — Mean Time To Patch | Vendor fixAvailableAt hoặc detectionAt | Runtime patchedAt | Chu kỳ vá; phải nói mốc nào |

Từ viết tắt **MTTR** có thể mang nghĩa *repair*, *recover*, *resolve*, *remediate* trong các tổ chức. Không so số MTTR hai team nếu contract khác. Một incident cũng có thể đã được containment mà chưa được eradication/recovery; cần tách các clocks.

### 13.2. Ví dụ hai incident có cùng ack nhưng khác resolution

```text
Incident A
  09:00 alert detected
  09:05 acknowledged
  09:15 contained (access restricted)
  12:00 patched image deployed
  12:45 all runtime digests verified

Incident B
  09:00 alert detected
  09:05 acknowledged
  11:00 contained
  next day: fix unavailable, approved temporary mitigation
  resolution: OPEN / MITIGATED, not PATCHED
```

MTTA của cả hai là 5 phút, nhưng MTTC là 15 phút và 120 phút. B không có verified remediation time; **không điền 0** cho thiếu `t_runtime_verified`. Nếu resolution policy chấp nhận risk mitigation, ghi trạng thái *MITIGATED* với exception và không biến thành “PATCHED”.

### 13.3. Không có source event time thì không bịa MTTD

Ví dụ một container bị khai thác lúc nào không biết; SOC chỉ thấy alert ingested 10:07. Có thể đo `alert generation → analyst acknowledge`, nhưng **không** đo được *compromise start → detection* nếu không có event start evidence. Ghi MTTD=UNKNOWN hoặc estimate với confidence source và bound, không “MTTD=7 phút” chỉ vì SIEM tới muộn 7 phút.

## 14. Mean, median, percentiles và ticket đang mở

### 14.1. Vì sao chỉ dùng mean là không đủ?

Giả sử 5 vụ đã khắc phục có durations (giờ): `1, 2, 3, 4, 40`.

- Mean = \( (1+2+3+4+40)/5 = 10\) giờ.
- Median = 3 giờ.
- Max = 40 giờ.
- P90 tùy phương pháp percentile; cần nêu percentile algorithm/sample size khi báo cáo.
- Có một case 40 giờ có thể có business impact lớn dù “hầu hết đã xong nhanh”.

Median đại diện case điển hình, P90/P95 thể hiện đuôi chậm; mean vẫn có ích khi quy định rõ. Với dataset nhỏ, percentiles dễ biến động, không đưa ra độ chính xác giả.

### 14.2. Không bỏ qua các ticket chưa đóng

Một dashboard chỉ lấy `status=closed` sẽ tạo **survivorship bias**: case khó vẫn OPEN biến mất khỏi MTTR, khiến kết quả có vẻ tốt.

Nên hiển thị song song:

1. Distribution durations **trên closed cohort**, kèm sample count.
2. **Open findings age** tại cutoff, phân risk tier và scope.
3. Số overdue OPEN + overdue mitigated exceptions.
4. % đóng đúng hạn theo cohort có start window rõ.
5. Nếu dùng survival analysis/ước lượng censored, ghi rõ đây là mô hình thống kê, không một “thời gian thật” đã hoàn thành.

### 14.3. Right-censoring là gì?

Một ticket được mở 30 ngày và vẫn chưa giải quyết ở ngày report chỉ biết **duration tới thời điểm đó ≥30 ngày**, không biết cuối cùng sẽ mất bao lâu. Đó là *right-censored observation*; không được đặt 30 giờ làm MTTR completed hoặc bỏ nó khỏi backlog age.

Một cohort chứa cả case chưa được giải quyết có thể đánh giá bằng **time-to-event/survival statistics** nếu đội Analytics đủ năng lực và nguồn dữ liệu tốt. Nếu không, reporting đơn giản mean/median trên closed **cộng** open-age/overdue là minh bạch hơn.

### 14.4. SLO clock và giờ làm việc

Có hai clock hợp lệ nhưng khác nhau:

- **Wall-clock:** chạy cả đêm/cuối tuần, phù hợp actively exploited/public production incidents.
- **Business-hours clock:** chỉ tính khung giờ hỗ trợ theo service contract, phù hợp một số quy trình ít khẩn.

Nếu SLA cho công ty tính business hours mà dashboard dùng wall-clock, phải nêu khác biệt. Không bắt đầu clock tại “owner accepted” nếu policy nói bắt đầu từ “detection”, vì sẽ làm tăng apparent compliance bằng cách trì hoãn nhận ticket.

## 15. Chỉ số quyền đặc quyền của container và Pods

### 15.1. Định nghĩa privilege theo lớp

Không nên chỉ có một cột `privileged=true/false`. Trong container/Kubernetes có ít nhất:

- **Container privileged mode:** `securityContext.privileged: true` (Linux workload), mở rộng host access.
- **User identity:** chạy root (UID 0) hoặc non-root; root trong container **khác** privileged flag, nhưng vẫn đáng review.
- **Privilege escalation:** `allowPrivilegeEscalation` (Linux), cài no_new_privs theo semantics.
- **Linux capabilities:** additions/drops; `CAP_SYS_ADMIN` và tập quyền khác tùy threat model.
- **Host namespaces:** `hostPID`, `hostIPC`, `hostNetwork`.
- **Host filesystem/devices/socket:** `hostPath`, device plugins, runtime socket, raw disks.
- **LSM/seccomp:** profile `RuntimeDefault`/`Localhost`/`Unconfined`, AppArmor/SELinux tùy OS/runtime.
- **Kubernetes API privileges:** ServiceAccount/RBAC/ClusterRoleBindings.
- **Cloud IAM/workload identity:** cloud permissions, unrelated to Linux UID.
- **Network/data exposure:** public ingress/egress, secrets mounts, sensitive volumes.

Một workload `privileged: false` vẫn có thể có host risk nếu nó mount Docker socket hoặc quyền Kubernetes API rất rộng. Một container chạy UID 0 không đồng nghĩa `privileged: true`; tránh trộn hai measurements.

### 15.2. Tỷ lệ privileged container instances

\[
\text{PrivilegedInstanceRate}=
\frac{\text{active Linux container instances có effective privileged=true}}
{\text{active Linux container instances eligible}}\times100\%.
\]

Nếu metric tính **declared privileged** từ PodSpec, phải đặt tên `DeclaredPrivilegedContainerRate`, không gọi effective runtime fact. PodSpec có thể bị mutation/defaulting/admission, và container lifecycle cần kết hợp status.

**Hãy định nghĩa đúng OS scope:** Linux-specific controls không áp theo cùng semantics cho Windows containers. Với Windows workloads, dùng Windows security controls/phân loại tương ứng chứ không loại khỏi inventory không giải thích.

### 15.3. Mẫu số theo Pod hay container tạo khác biệt

Giả sử:

- Pod A có 1 app non-privileged và 1 init privileged.
- Pod B có 1 app non-privileged.
- Pod C có 1 app privileged và 2 sidecars non-privileged.

**Container-level:** 2 privileged/6 total = 33,33%.  
**Pod-level:** 2 Pods chứa ít nhất một privileged container/3 Pods = 66,67%.

Hai tỷ lệ đều đúng nhưng **không thay thế nhau**. Khi ghi tỷ lệ, phải nói rõ Pod hay container và whether init containers already terminated được tính theo template/active instance/historical exposure.

### 15.4. Effective vs declared non-root

Trường `runAsNonRoot: true` ở Pod/container là một chỉ báo guardrail, nhưng không tự xác định complete runtime UID. Image `USER`, `runAsUser`, securityContext override và runtime/defaulting phải xem đúng semantics.

Báo cáo nên tách:

- **Explicit non-root intent coverage** (Kubernetes PodSpec/namespace policy).
- **Effective non-root process coverage** (runtime process identity telemetry nếu hợp pháp/khả thi).
- **Unverified UID coverage**.
- **Root workload exceptions** và reasons.

Không mặc định flag unset = root; cũng không mặc định flag true = tất cả app code không thể leo thang.

## 16. HostPath, host namespaces, seccomp và capability metrics

### 16.1. Có thể dùng một exposure-vector catalog

| Vector | Detect từ đâu | Lưu ý |
|---|---|---|
| Privileged | Container securityContext | Xét init/ephemeral và overrides |
| HostPID/HostIPC/HostNetwork | PodSpec | Risk ảnh hưởng namespace/resource khác |
| HostPath | `spec.volumes[].hostPath` và volumeMounts | Mount readOnly không chắc ngăn host API access |
| Docker/containerd socket | hostPath path, CSI/device injection, runtime evidence | Path string detector không đủ nếu socket được mount cách khác |
| Elevated capabilities | Container securityContext add/drop | Exact capability names & OS semantics |
| Seccomp Unconfined | Pod/container seccompProfile và runtime | Defaulting/version/Localhost profiles khác nhau |
| Privilege escalation allowed | `allowPrivilegeEscalation` | Container-level; null cần evaluate effective defaults |
| Root UID | SecurityContext + image USER + runtime source | Không suy chỉ từ `privileged=false` |
| Host ports | PodSpec hostPort/hostNetwork plus cloud firewall | Ingress exposure context |
| Sensitive secret mounts | Pod/SA/secret references, RBAC | Không truy secret contents |

### 16.2. Cặp metrics hữu ích

- **Unapproved host-exposure workloads:** số workload controllers có hostPath/host namespace/socket use **không có exception**.
- **Exposure with approved exception:** số exact workloads có exception hợp lệ, **không coi pass**.
- **Unknown host-exposure scope:** workload classes chưa thu đủ manifest/telemetry.
- **Privilege policy drift:** resource chuyển từ baseline sang privilege rộng ngoài approved change.
- **Remediation verified rate:** % violations đã sửa và readback configuration cùng runtime/functional tests.

Một system DaemonSet thường có quyền cao vì cần telemetry/CNI/CSI, nhưng không vì thế được bỏ khỏi scope. Cần **risk tier riêng, node placement, vendor image trust, service identity, owner, justification, expiry**.

### 16.3. Cẩn trọng với PSS/PSA

- Pod Security Standards gồm các profile `Privileged`, `Baseline`, `Restricted` theo Kubernetes version.
- Pod Security Admission có namespace labels `enforce`, `audit`, `warn`.
- `warn=restricted` và `audit=restricted` **không chặn** admission; chỉ `enforce` có hành vi enforce theo scope.
- Namespace có `enforce=restricted` không chứng minh mọi existing Pod/CRD/privileged exceptions đều đã compliant hoặc network/RBAC đã an toàn.
- `readOnlyRootFilesystem` có thể là organization hardening policy, không được mặc định là PSS Restricted requirement ở mọi release.

Nên đo riêng **NamespacePSAEnforceCoverage**, **ExistingPodPolicyViolationRate** và **ExceptionRate**.

## 17. RBAC, ServiceAccount, secrets và cloud IAM governance metrics

### 17.1. Không đếm role name như quyền thực

Một Role tên `viewer` vẫn có thể chứa wildcard verbs/resources; một ServiceAccount có thể được gán ClusterRoleBinding ở phạm vi cluster. Ngược lại, không thể khẳng định ServiceAccount không có quyền chỉ vì Pod không khai `serviceAccountName`; thường có `default`.

Một metric `HighRiskBindingCount` phải định nghĩa threat indicators:

- Bind cluster-admin hoặc quyền tương đương vào subjects không được phê duyệt.
- Wildcard `verbs/resources` và quyền `escalate`, `bind`, `impersonate`, `secrets/get/list/watch`, `pods/exec` hoặc tạo privileged workloads theo policy.
- Namespace/cluster scope, aggregated roles và policy exceptions.
- Có nguồn reviewer xác minh hay chỉ static candidate match?

**Candidate high-risk** khác **verified excessive privilege**. Cần đánh giá nhiệm vụ, account ownership và các policy layers.

### 17.2. Ví dụ metric contract

```text
Metric ID: unapproved_high_privilege_workload_identity_count
Unit: unique ServiceAccount identities in active workload scope
Key: cluster + namespace + ServiceAccount UID
Eligibility: SA referenced by active Pods/controllers
Risk rule: approved high-risk RBAC verbs/bindings and cloud IAM scope
Pass? no -- count verified unapproved findings, separately exceptions
Unknown: SA without complete bindings/identity mapping
Evidence: RBAC snapshot + cloud identity source + owner policy
Collection window: daily UTC
Owner: IAM + Kubernetes Platform
```

### 17.3. Secrets không nên đo bằng payload

Đo secrets exposure qua **metadata và policy**:

- **ServiceAccount token automount explicit deny coverage** cho workloads không cần Kubernetes API.
- **Broad Secret RBAC grants** theo identities/resource names, với data classification.
- **Secrets encryption-at-rest policy coverage** theo provider/KMS/config evidence.
- **Externally managed secret rotation timeliness** theo metadata, không lấy secret contents.
- **Expired/unknown credentials exposure** theo vault IAM/lease metadata nếu được phép.
- **Workload identity use vs static credentials** theo approved sources.

Kubernetes Secret `data` được base64-encode **không phải mã hóa at-rest**. Secret RBAC và KMS encryption là các lớp riêng; không chỉ nhìn một field để tuyên bố đạt.

## 18. Chỉ số chính sách, drift và exception governance

### 18.1. Policy gate và runtime posture khác nhau

| Lớp | Metric | Giới hạn |
|---|---|---|
| CI static lint | % templates policy tests PASS | Chưa có proof production dùng template đó |
| Admission policy | % API requests bị từ chối/cảnh báo theo rule | Existing Pods có thể không bị admission lại |
| Namespace PSA | % namespaces enforce baseline/restricted theo policy | Namespace không đồng nghĩa workloads compliant |
| Runtime Pod inventory | % current instances/pod templates đáp ứng controls | Thiếu completed Jobs/historical drift nếu không snapshot |
| Cluster baseline | % applicable CIS/organizational controls có evidence | Tool profile/version và managed responsibility khác |
| Exception | Count/age/expiry/scope của approved deviations | Không phải PASS và không chứng minh khai thác |
| Drift | Config changes ngoài GitOps/approved change | Phụ thuộc audit coverage và reconciler |
| Audit evidence | % changes có actor/time/approval | Event source/retention ảnh hưởng correctness |

### 18.2. Ngoại lệ phải đếm, không xóa khỏi history

Một exception record tối thiểu:

```yaml
# Định nghĩa record minh họa, không phải Kubernetes resource.
securityException:
  id: SEC-EXC-LAB-001
  policyId: "workload-no-hostpath"
  cluster: "lab-cluster"
  namespace: "monitoring"
  controllerUid: "approved-controller-uid"
  imageDigest: "sha256:<approved-exception-subject>"
  reason: "supported node telemetry requires host filesystem data"
  compensatingControls:
    - "dedicated node placement"
    - "restricted RBAC and network egress"
    - "signed pinned agent image"
  riskOwner: "platform-security-owner"
  approvedBy: "authorized-risk-approver"
  expiresAt: "2027-01-15"
  status: "APPROVAL_REQUIRED"
```

**APPROVAL_REQUIRED** nghĩa chưa được phê duyệt. Không dùng ví dụ trên như ngoại lệ thật. Nếu workload/image/host privileges thay đổi, phải re-evaluate scope. **Overdue exceptions** nên hiển thị ở dashboard cùng findings, không loại khỏi denominator để tỷ lệ “đạt” cao hơn.

### 18.3. Chỉ số thời gian của exception

- **Exception age:** tuổi từ approval đến cutoff.
- **Days to expiry:** ngày còn lại theo UTC.
- **Overdue exception count:** số exceptions past expiry chưa được review.
- **No-owner exception count:** rủi ro không có accountable owner.
- **Rollover count:** số lần gia hạn cùng risk/scope.
- **Reopen latency:** thời gian từ vendor fix/policy change đến lúc case được mở lại.

Không tự kết luận tất cả ngoại lệ là xấu; mục tiêu là **biết rủi ro còn lại, lý do, control bù trừ, và thời điểm cần quyết định lại**.

## 19. Runtime detection coverage và tính đúng của thời gian phản ứng

### 19.1. Detection coverage không thể suy từ “có agent”

Một cluster có Falco/Tetragon/eBPF hoặc audit collectors deployed chưa đủ chứng minh telemetry đầy đủ. Metrics hữu ích:

| Metric | Tử số | Mẫu số |
|---|---|---|
| Sensor healthy nodes | Nodes có sensor báo healthy/ready và data flowing | Nodes eligible theo OS/kernel/runtime |
| Runtime event enrichment coverage | Events có cluster/Pod UID/full container ID/imageID/owner được resolve | Events eligible ở cutoff |
| Detection use-case test coverage | Controls/rules có synthetic benign/authorized validation PASS | Rules/scenarios được phê duyệt để test |
| Dropped event rate | Events bị drop theo counter của sensor | Events processed + dropped, nếu telemetry hỗ trợ |
| Alert routing coverage | Alerts được gán trusted on-call đúng service | Alerts có workload owner trong scope |
| False positive decision latency | Time từ alert đến decision có evidence | Completed false positive review cases |
| Mean triage time | Average acceptedAt-to-triagedAt theo cases | Completed triage cases, kèm open backlog |

Giới hạn: tool counters có thể không đo mọi lost event; sensor đang chạy ở host có thể không quan sát syscall nội bộ của sandbox VM/gVisor theo cách giống native container. Ghi architecture-specific visibility, OS/kernel capability, event sampling và collector health.

### 19.2. Định nghĩa detection lag và response lag

Một event lifecycle:

```text
09:01:00Z  first observable risky behavior in workload
09:01:05Z  runtime rule event generated
09:01:12Z  SIEM receives event
09:02:00Z  alert case created
09:03:00Z  on-call acknowledged
09:07:00Z  triage verified
09:15:00Z  containment applied and observed
11:00:00Z  patched artifact created
11:45:00Z  new workloads effective and imageIDs verified
```

Từ dữ liệu giả:

- Sensor rule lag = 5 giây nếu first observable time đáng tin.
- Ingestion lag = 7 giây.
- Case creation lag từ event generation = 55 giây.
- MTTA của case = 1 phút.
- Triage duration từ case = 5 phút.
- Containment time từ case = 13 phút; từ first observable = 14 phút, hai định nghĩa khác nhau.
- Verified remediation time từ case = 2 giờ 43 phút; không được lấy image buildTime=11:00 làm closure.

Nếu first observable time UNKNOWN, không tự tính MTTD từ 09:01. Những con số trên là ví dụ minh họa, không phải hệ thống đã đo.

### 19.3. Hỗn hợp Pod đã xóa và managed runtimes

Khi Pod bị GC hoặc CronJob chạy ngắn hạn, runtime event đến muộn có thể thiếu live metadata. Giữ historical mapping cluster + full containerID + Pod UID + start/stop window + imageID + ownerAtEventTime. Với Cloud Run/ECS Fargate/Azure Container Apps, không tự yêu cầu Kubernetes Pod API; dùng service/revision/task/execution IDs và provider audit data theo contract.

Nếu không có historical source, report **FORENSIC_GAP**, không điền metadata của Pod/revision mới vào event cũ.

## 20. Độ tin cậy của dữ liệu: completeness, freshness, accuracy, lineage

### 20.1. Data quality là một nhóm KPI riêng

| Chiều chất lượng | Phép đo | Dấu hiệu cần điều tra |
|---|---|---|
| **Coverage** | Assets có record / estimated eligible assets | Cluster offline, RBAC denied, namespace excluded |
| **Completeness** | Records có các trường bắt buộc | Thiếu containerID, digest type, owner |
| **Freshness** | Now - last successful observation | Scanner DB stale, registry API lag |
| **Correctness** | Samples khớp authoritative source | Tag/current registry bị dùng thay historical runtime |
| **Consistency** | Sources có cùng UID/digest/timestamp | CI and runtime mapping conflict |
| **Uniqueness** | Duplicate records theo canonical key | CVE ticket được tạo từ hai scanners |
| **Timeliness** | Event-to-ingest/processing delay | SIEM late data, webhook lag |
| **Historical retention** | Evidence còn trong incident window | Jobs GC, Audit TTL hết hạn |
| **Provenance** | Raw evidence + tool version + hash/ref | Screenshot trích số không kiểm lại được |
| **Ownership** | Assets có trusted owner/route | Team label tự khai/không đáng tin |

### 20.2. Có hai “mẫu số” cần theo dõi

Một metrics collector có thể nói 900/900 Pod records đã có field `image` (100%) nhưng inventory từ cloud/kube scheduler ghi **1.000 Pods** vì collector mất một namespace. Khi đó:

- **Field completeness trên records đã thu** = 100%.
- **Asset coverage so với expected population** = 90%.

Cả hai cần công bố; dùng chỉ completeness mà bỏ asset coverage là sai. Nếu expected population không đáng tin, báo **DENOMINATOR_UNCERTAIN** thay vì đẩy 90% làm số chính xác.

### 20.3. Missingness không ngẫu nhiên

Nếu sensor thường hỏng trên Fargate/Windows/sandboxed runtime, các workloads rủi ro cao có thể luôn là vùng UNKNOWN. Vì vậy kiểm unknown **theo loại nền tảng, namespace, environment, risk tier, owner, OS/architecture**; không chỉ một global percentage che phần thiếu.

### 20.4. Replay và bất đồng nguồn

- New CVE advisory làm changed “affected” status của một image digest **không đổi**: historical data phải re-evaluate theo vulnerability DB snapshot.
- Registry tag đã repoint hôm nay không làm imageID Pod hôm qua đổi.
- Deployment desired state và Pod observed imageID có thể khác khi rollout/canary.
- Scan report của amd64 không thay SBOM/manifest arm64 nếu packages khác.
- Một ServiceAccount display name không phải stable UID; role-binding grants có thể thay khi object recreate.
- Một event ingest sau khi Pod bị xóa phải join bằng event time/lifecycle snapshot, không bằng “Pod hiện giờ cùng tên”.

**Decision rule:** nếu sources mâu thuẫn, tạo conflict record và owner review, không mặc định lấy source cho tỷ lệ tốt nhất.

## 21. Dashboard theo vai trò: cùng dữ liệu, khác câu hỏi

### 21.1. Service owner/App team

Nên nhìn: active app/image digests, affected CVEs & fix availability, patch adoption, overdue cases, non-root/privileged/SA policy, signed release status, canary/compatibility tests và deadline.

Câu hỏi điều hành: “Release nào cần rebuild/rollout; ai làm; runtime đã chuyển hết digest cũ chưa?”

### 21.2. Platform/SRE

Nên nhìn: cluster/node/runtime inventory, containerID/imageID coverage, admission/PSS enforcement, hostPath/privileged DaemonSets, Kubelet/host hardening findings, CNI NetworkPolicy effect, old ReplicaSets/Jobs và exceptions theo node pool.

Câu hỏi: “Baseline nào bị drift và liệu một bản sửa securityContext có làm hỏng DNS/storage/logging không?”

### 21.3. Security/Vulnerability Management

Nên nhìn: KEV/exploited affected services, risk-weighted overdue, scanner freshness, SBOM/provenance coverage, vendor backport review, EOL base exposure, exception aging và missing ownership.

Câu hỏi: “Rủi ro thực nào chưa được xử lý hoặc được chấp thuận vượt giới hạn?”

### 21.4. SOC/IR

Nên nhìn: alert enrichment/sensor health, ingestion lag, MTTD/MTTA/MTTC/verified resolution distributions, current incident status, false positive review and data/credential exposure investigations.

Câu hỏi: “Có phát hiện kịp, route đúng, containment thật, còn blast radius nào chưa xác minh?”

### 21.5. Lãnh đạo/risk committee

Không cần raw list hàng nghìn CVEs. Nên thấy:

- Tier-1 services có unmitigated exploitable vulnerabilities và xu hướng.
- On-time remediation theo risk tier, **cộng** open overdue backlog.
- % high-risk production workloads với policy enforced và exception aging.
- Artifact identity/SBOM/scan/provenance coverage kèm unknown/freshness.
- Thời gian từ detection đến containment/verified remediation cùng sample counts.
- Nguồn lực/kế hoạch loại bỏ data quality gaps, EOL assets và systemic root causes.

Không dùng màu xanh cho chỉ số không có đủ dữ liệu; giữ rõ N/A, stale, incomplete.

## 22. Thiết kế dashboard: drill-down và điều kiện chống hiểu lầm

### 22.1. Ví dụ một bảng KPI (số liệu giả)

| KPI | Giá trị | Phạm vi | Điều bắt buộc hiển thị |
|---|---:|---|---|
| Active image scan coverage | 88% | 44/50 manifests, 3 clusters | 4 UNKNOWN, 2 unscanned, DB freshness |
| SBOM verified coverage | 84% | 42/50 manifests | 8 missing/partial, platform breakdown |
| Trusted provenance | 80% | 40/50 active manifests | 10 unknown/failed signer controls |
| Privileged container share | 3.3% | 5/150 active Linux instances | 3 approved exceptions, 2 unapproved |
| High-risk service backlog | 7 | Unique active service risk cases | 2 KEV confirmed, 1 scanner conflict |
| Patch verified on time | 78% | Closed cohort under one risk tier | Open overdue 6, sample 18 cases |
| MTTA P50 | 4 minutes | Acked alert cases | 19 cases, P90 and unacked count |
| Verified remediation P50 | 8 hours | 12 completed cases | Open cases and cutoff clearly shown |
| Sensor coverage | 95% | 38/40 eligible worker nodes | Windows/sandbox blind spots |
| Exception expiry | 4 overdue | 32 approved exceptions | Owners and expiry dates |

**Tất cả số liệu là minh họa.** Không có “đạt” nếu không nêu policy target/source. Khi dashboard cho phép click từ KPI, drill down phải đi tới **canonical asset IDs, raw evidence ref, finding/ticket và owner**, không chỉ screenshot.

### 22.2. Các quy tắc biểu đồ hữu ích

- Line chart cho **trend theo cùng version metric** và cùng sample window.
- Stacked bars cho PASS/FAIL/UNKNOWN/EXCEPTION, không gộp.
- Histograms/box plots cho durations, với cohort/censoring notes.
- Table drill-down cho workload/digest/ticket owners; tránh pie chart 20 loại dữ liệu không đọc được.
- Facets theo **environment, cluster, provider, OS, runtime, risk tier và business owner**.
- Thêm indicator “source stale” hay “coverage degraded” khi pipeline lỗi.
- Hiển thị dates UTC hoặc timezone rõ, không lẫn giờ địa phương/cửa sổ tuần.

### 22.3. Vì sao “score tổng” dễ nguy hiểm?

Một số dashboard tính:

\[
\text{SecurityScore} = 0.4\cdot\text{ScanCoverage}
+0.3\cdot\text{PrivilegedFreeRate}
+0.3\cdot\text{PatchOnTimeRate}.
\]

Đây chỉ là **một lựa chọn quản trị tùy ý**, không có ý nghĩa rủi ro tự nhiên. Một privileged Pod hostPath có thể không bù được bằng 100% scan coverage. Nếu muốn composite index, phải công khai trọng số, policy/risk review, các critical **hard stops** và nguồn; **không thay các chỉ số thành phần**. Trong nhiều tổ chức, better dùng traffic-light theo risk tier + critical exceptions + independent coverage metrics.

## 23. Chính sách ưu tiên dựa trên dữ liệu và tiêu chí quyết định

### 23.1. Hành động theo mức rủi ro

| Tình huống | Quyết định điển hình | Điều kiện để đóng |
|---|---|---|
| Known exploited CVE trong internet-facing app | IR triage/containment và patch khẩn | Runtime verified + impact assessment |
| Base image EOL, không vendor fix | Migration/rebase + compensating controls | Supported runtime artifact verified |
| Scanner báo CVE nhưng vendor backport fixed | Reconcile vendor build/OS release | Scoped evidence; không global suppress |
| Unapproved privileged/hostPath app | High-priority platform review/containment | Privilege removed or approved exception, readback |
| Production image không có provenance | Rebuild from trusted CI/signing | Subject/signer/source verified + deployment gate |
| 100% scan coverage nhưng sensor offline cluster B | Data quality incident | Collector restored + backlog historical capture |
| Patch built but old Pods still running | Rollout incomplete | All affected active instances verified/exception |
| No owner for high-risk SA/ClusterRoleBinding | Escalate IAM/K8s Platform | Trusted owner + effective access decision |
| Exception expired | Reopen finding | Re-approval or remediation with evidence |
| MTTA low, MTTC high | Investigate dependency/on-call/tooling | Verified containment improvements and retests |

### 23.2. Không tự động dừng production chỉ từ con số

High-risk signal cần decision owner, corroborating evidence, blast-radius assessment và runbook. Việc delete/restart Pod hàng loạt có thể làm mất forensic evidence hoặc gián đoạn dịch vụ, trong khi registry tag/image ID chưa được xác minh. Chính sách automation có thể áp approved guardrails cho admission/release nhưng không nên tự hành động destructive dựa trên uncertain metrics.

### 23.3. Target và due date

Thời hạn xử lý phải gắn **policy version, risk tier, severity/exploit evidence, service exposure, data classification, ability to fix, owner và exception**. Có thể có cả:

- Triage deadline từ detection.
- Mitigation deadline với actively exploited exposure.
- Patch deadline từ fixed package availability hoặc detection theo policy.
- Verification deadline sau deployment.
- Reassessment deadline cho no-fix/EOL cases.

**Không gộp** các clocks để tự kéo dài SLA. Một vấn đề chưa có vendor fix có thể cần giảm exposure ngay thay vì chờ fixed image, nhưng “MITIGATED” không đồng nghĩa “PATCHED”.

## 24. RACI, cadence và vòng phản hồi chỉ số

### 24.1. Ai sở hữu từng lớp?

| Hoạt động | Responsible | Accountable | Consulted |
|---|---|---|---|
| Image/SBOM/provenance/scan inventory | AppSec/CI/Registry Platform | Security/Release owner | App/DevOps |
| OCI digest → Pod/runtime mapping | Kubernetes Platform/Telemetry | Platform owner | AppSec/SOC |
| Vendor CVE/fixed-status review | Vulnerability Management | Security lead | Base image maintainer |
| Base image patch publishing | Base Image Platform | Platform owner | App/Security |
| App rebuild, compatibility, rollout | App/Release/SRE | Service owner | Security |
| Privileged/hostPath/PSA policy | Platform Security + App | Platform/Security owner | CNI/Runtime |
| ServiceAccount RBAC/cloud IAM review | IAM + Kubernetes Platform | Security/Service owner | Data/SOC |
| Runtime alert pipelines | SOC/Observability | SOC lead | Platform |
| Incident containment/timekeeping | IR/SOC/SRE | Incident commander | App/Legal/Data |
| Risk exception/expiry decisions | Security Governance + Risk Owner | Authorized approver | Platform/App |
| Metric definitions/data contracts | Data Analytics + Security | Security Governance owner | All data producers |
| Dashboards/quality SLO | Analytics/Platform | Metric owner | SOC/App |
| Verified closure audit | Independent reviewer/Control owner | Service/Risk owner | GRC/Security |

Định nghĩa ownership là một phần governance: CI artifact owner không tự đồng nghĩa người trực xử lý alert; labels trong Pod có thể bị user chỉnh nên cần trusted catalog/ownerAtEventTime.

### 24.2. Cadence tham khảo, không phải SLA chuẩn

- **Near-real-time:** exploited CVE/privilege drift/runtime alerts cho risk-tier cao nếu telemetry hỗ trợ.
- **Daily:** active image coverage, fresh scan, privilege exceptions, sensor/collector health.
- **Weekly:** aging backlog, on-time closure, patch adoption, data quality gaps, root causes.
- **Monthly/quarterly:** EOL migration, CI/provenance compliance, RBAC/IAM reviews, retrospective và SLO policy version.

Tần suất phải phù hợp nguồn/cost/impact. Không hứa real-time nếu watch/audit pipeline chỉ batch hằng ngày.

### 24.3. Meeting không chỉ để xem KPI

Một review meeting tốt nên trả lời: finding nào cần owner/decision; metric nào mất reliability; release nào cần canary; exception nào sắp expiry; có root cause lặp lại trong build/PSA/RBAC; incident nào cần follow-up evidence; policy target nào cần cập nhật vì đổi environment/risk.

**Một KPI không dẫn tới hành động hoặc câu hỏi rõ** có thể là vanity metric và nên được xem lại.

## 25. Runbook kiểm chứng số liệu trước khi công bố

### 25.1. Preflight

1. Khóa cutoff UTC và scope cluster/accounts/environments/risk tiers.
2. Chọn Metric Contract version và query implementation release.
3. Kiểm inventory sources/permissions và freshness; ghi expected vs observed assets.
4. Kiểm canonical keys, dedup/digest type, event-time vs ingest-time.
5. Tính numerator/denominator và UNKNOWN/exception/N/A counts rõ.
6. Kiểm time metric start/end; phân closed vs open tickets, timezone và business-hours policy.
7. Spot-check một số services/digests với raw scanner/CI/CRI/registry evidence có quyền.
8. Reconcile conflicts; không tự “fix” data bằng xóa records không ưng ý.
9. Kèm dimensions, sample size, date window, exclusions và risk policy.
10. Reviewer/metric owner phê duyệt summary trước khi dùng để thay change policy.

### 25.2. Khi metric bất ngờ “cải thiện”

Ví dụ scan coverage tăng từ 80% lên 100% trong một ngày:

- Có scanner backlog catch-up thật không?
- Asset population có giảm vì namespace/node disconnected hoặc RBAC error không?
- Một chart đổi mẫu số active containers → registry images không?
- Có bug dedup/OCI digest resolver loại bỏ UNKNOWN không?
- Scan DB và result timestamps có còn mới không?
- Records FAIL/UNKNOWN có bị chuyển exception hoặc deletion không?
- Có CI release/policy thay đổi, được reviewer approve không?

**Cần ít nhất một data lineage/evidence drill-down** trước khi kết luận xu hướng là cải thiện thực.

### 25.3. Khi metric “xấu đi”

- Vendor advisory mới có thể hợp lệ làm finding tăng dù image digest không thay.
- Collector recovery có thể làm nhiều old unmonitored assets xuất hiện, khiến scan coverage giảm nhưng **visibility tốt lên**.
- Migration từ tag sang digest có thể tạo new artifact units và làm trend đứt.
- Một Kubernetes upgrade có thể thay defaults/PSS semantics, tạo findings mới.
- Source latency/re-ingest có thể gây spike duplicate cases.

Không phạt đội vì một chỉ số coverage trung thực phát hiện thêm vấn đề. Hãy phân tách **security degradation** với **measurement improvement**.

## 26. Đánh giá đóng remediation bằng bằng chứng, không chỉ ticket status

### 26.1. Bốn cổng cần tách

```mermaid
flowchart LR
  A["Advisory/finding verified"] --> B["Fixed package/base artifact verified"]
  B --> C["Application release tested, scanned, signed"]
  C --> D["Desired deployment approved"]
  D --> E["Actual runtime imageIDs/policy readback"]
  E --> F["Incident impact/exception review and closure"]
```

| Cổng | Chứng cứ | Không được suy |
|---|---|---|
| Vendor fix exists | Official advisory/fixed build for distro/release | Running container đã vá |
| Fixed artifact built | SBOM/package verification, CI provenance, signer | Release đã rollout |
| Deployment desired state | GitOps/Helm/task definition pin new digest | All old Pods/Jobs stopped |
| Runtime verified | Per-container imageID mapped to fixed artifact/platform | Historical exploit impact resolved |
| Incident closure | Timeline, audit/runtime/data/IAM assessment | Tự có chỉ từ Deployment healthy |

### 26.2. Mẫu closure record

```text
Finding/case ID: ...
Risk tier and policy version: ...
Service/owner/environment: ...
Affected image digest + OS/platform/package: ...
Vendor advisory/fixed build proof: ...
CI base/final digest, SBOM, scanner/signature/provenance evidence: ...
Change approval/canary/functional tests: ...
Controller/revision/task identity and actual runtime imageIDs: ...
Old ReplicaSets/sidecars/Jobs/traffic checked: ...
Containment status and incident impact: ...
Exception/residual risk (if any): ...
Start/end timestamps UTC per metric contract: ...
Verification source, reviewer and date: ...
State: PATCHED_VERIFIED / MITIGATED / EXCEPTION / PARTIAL / UNKNOWN
```

**PATCHED_VERIFIED** chỉ khi đúng scope có runtime/image/policy evidence cần thiết. Với no-fix exception có kiểm soát, dùng **MITIGATED/EXCEPTION**, không đổi tên thành “fixed”. Nếu Pod đã xóa và thiếu historical evidence, ghi gap ngay cả khi mọi active instances đã sạch.

## 27. Thực hành A — Tính image scan coverage theo digest và runtime instances (offline)

**Mục tiêu:** từ **cùng một bảng** tính hai coverage khác nhau, thấy vì sao image có nhiều Pods phải được đo theo hai góc nhìn.

**Điều kiện:** `jq` trên máy lab, dữ liệu giả, không dùng registry/kubeconfig. Học viên tạo file `images-lab.json` trong thư mục cá nhân.

### 27.1. File `images-lab.json`

```json
{
  "cutoffUtc": "2026-12-14T09:00:00Z",
  "images": [
    {
      "digest": "LAB-DIGEST-A",
      "service": "payments-api",
      "activeInstances": 20,
      "scanState": "FRESH",
      "sbomVerified": true,
      "provenanceVerified": true
    },
    {
      "digest": "LAB-DIGEST-B",
      "service": "billing-job",
      "activeInstances": 1,
      "scanState": "FRESH",
      "sbomVerified": true,
      "provenanceVerified": false
    },
    {
      "digest": "LAB-DIGEST-C",
      "service": "audit-agent",
      "activeInstances": 10,
      "scanState": "STALE",
      "sbomVerified": false,
      "provenanceVerified": false
    },
    {
      "digest": "LAB-DIGEST-D",
      "service": "legacy-reporter",
      "activeInstances": 2,
      "scanState": "UNKNOWN",
      "sbomVerified": false,
      "provenanceVerified": false
    }
  ]
}
```

Các `LAB-DIGEST-*` là ký hiệu giả, không phải OCI SHA-256 hợp lệ. Không dùng các strings này để xác thực image thật.

### 27.2. Tính theo unique digest và active instances

```bash
jq '
  .images as $i
  | ($i | length) as $digestTotal
  | ([$i[] | select(.scanState == "FRESH")] | length) as $freshDigests
  | ([$i[].activeInstances] | add // 0) as $instanceTotal
  | ([$i[] | select(.scanState == "FRESH") | .activeInstances] | add // 0) as $freshInstances
  | {
      uniqueDigestTotal: $digestTotal,
      freshDigestCount: $freshDigests,
      digestCoveragePercent: (
        if $digestTotal > 0 then 100 * $freshDigests / $digestTotal else null end
      ),
      activeInstanceTotal: $instanceTotal,
      freshInstanceCount: $freshInstances,
      instanceCoveragePercent: (
        if $instanceTotal > 0 then 100 * $freshInstances / $instanceTotal else null end
      ),
      staleOrUnknownDigests: [
        $i[] | select(.scanState != "FRESH") | .digest
      ]
    }
' images-lab.json
```

**Kết quả kỳ vọng:**

| Metric | Số |
|---|---:|
| Unique active digests | 4 |
| Fresh scanned digests | 2 |
| Unique digest scan coverage | 50% |
| Active container instances | 33 |
| Instances with fresh-scanned digests | 21 |
| Instance-weighted scan coverage | 63,64% (xấp xỉ) |
| Stale/unknown digests | C, D |

Hai tỷ lệ 50% và 63,64% đều đúng vì **mẫu số khác**. Đừng coi 63,64% là “phần trăm sản phẩm an toàn”; scan fresh không đồng nghĩa không có CVE.

### 27.3. Negative tests

1. Đổi `scanState` của D thành `FRESH` mà không có scanner evidence → tỷ lệ tăng nhưng **không hợp lệ ở production**.
2. Loại D khỏi JSON → tỷ lệ unique digests thành 2/3, làm mất unknown; phải báo asset coverage giảm.
3. Coi C là FRESH dù timestamp quá policy window → **vi phạm freshness contract**.
4. Gộp A/B vì cùng image tag (giả sử) → làm sai identity; content digests vẫn khác.
5. Đổi `activeInstances` của A từ 20 thành 200 → digest coverage giữ 50% nhưng instance exposure thay.
6. Thêm image index và platform manifest như hai objects độc lập của cùng release → kiểm metric đã định nghĩa đếm index hay manifest để tránh double count.

**PASS:** giải thích được mẫu số và vì sao UNKNOWN vẫn hiện trong báo cáo, không bị loại để tăng tỷ lệ.

## 28. Thực hành B — CVE counts, affected digests và services (offline)

**Mục tiêu:** phân biệt CVE unique, findings theo artifact và active runtime exposure; tránh duplication từ hai scanners.

### 28.1. File `findings-lab.json`

```json
[
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-X",
    "digest": "LAB-DIGEST-A",
    "package": "libdemo",
    "service": "payments-api",
    "activeInstances": 20,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-b",
    "cve": "LAB-CVE-X",
    "digest": "LAB-DIGEST-A",
    "package": "libdemo",
    "service": "payments-api",
    "activeInstances": 20,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-X",
    "digest": "LAB-DIGEST-B",
    "package": "libdemo",
    "service": "billing-job",
    "activeInstances": 5,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-Y",
    "digest": "LAB-DIGEST-C",
    "package": "libother",
    "service": "reporting",
    "activeInstances": 1,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-Z",
    "digest": "LAB-DIGEST-D",
    "package": "libunknown",
    "service": "legacy",
    "activeInstances": 2,
    "vendorState": "UNDER_INVESTIGATION"
  }
]
```

### 28.2. Tính các loại count

```bash
jq '
  [.[] | select(.vendorState == "AFFECTED")] as $a
  | ([$a[] | .cve] | unique) as $cves
  | ([$a[] | {digest, cve, package, service, activeInstances}] | unique) as $findings
  | ([$findings[] | .digest] | unique) as $digests
  | ([$findings[] | .service] | unique) as $services
  | {
      rawAffectedScannerRecords: ($a | length),
      uniqueCves: ($cves | length),
      uniqueArtifactPackageFindings: ($findings | length),
      affectedDigests: ($digests | length),
      affectedServices: ($services | length),
      activeInstancesCountedOnce: ([$findings[].activeInstances] | add // 0),
      underInvestigationRecords: ([.[] | select(.vendorState == "UNDER_INVESTIGATION")] | length)
    }
' findings-lab.json
```

**Kết quả kỳ vọng:** 4 raw affected scanner records, 2 unique affected CVEs, 3 unique affected artifact/package findings, 3 digests, 3 services, 26 active instances cộng theo ba artifact/service records, và 1 under-investigation record tách riêng.

**Giới hạn quan trọng:** phép cộng `activeInstances` chỉ tránh duplicate trong **dữ liệu mẫu** đã tổ chức theo digest/service. Với production, nếu một digest có hai CVEs/packages, cộng theo finding vẫn **đếm instance hai lần**; phải dedup trên canonical container instance IDs hoặc theo unique pair service/digest nếu metric chỉ cần exposure approximate. Không áp phép cộng demo mù quáng lên scanner output thực.

### 28.3. Negative tests

- Đổi scan-b vendorState sang UNKNOWN: không được lấy record scan-a làm “mọi nguồn đồng thuận” nếu actual sources conflict.
- Thêm một CVE thứ hai trên A: unique CVEs tăng, nhưng active instance exposure không tự tăng 20.
- Đổi B cùng CVE nhưng khác distro release/vendor fix state: không gộp vendor status chỉ theo CVE ID.
- Xóa D khỏi source: under investigation count giảm vì thiếu data, không phải vulnerability được sửa.
- Cập nhật image digest A sang A2 trong CI: không được xóa finding runtime A nếu Pods vẫn chạy A.

**PASS:** không báo “5 CVEs” chỉ vì có 5 scanner records, và biết phạm vi của phép dedup.

## 29. Thực hành C — Tính MTTA, containment và verified remediation trên timeline giả

**Mục tiêu:** thể hiện một case có nhiều clocks, case chưa có verified fix phải giữ OPEN; không dùng production SIEM API.

### 29.1. File `cases-lab.json`

```json
[
  {
    "caseId": "IR-A",
    "detectedAt": "2026-12-14T09:00:00Z",
    "ackAt": "2026-12-14T09:05:00Z",
    "containedAt": "2026-12-14T09:15:00Z",
    "runtimeVerifiedAt": "2026-12-14T12:45:00Z",
    "resolutionState": "PATCHED_VERIFIED"
  },
  {
    "caseId": "IR-B",
    "detectedAt": "2026-12-14T09:00:00Z",
    "ackAt": "2026-12-14T09:05:00Z",
    "containedAt": "2026-12-14T11:00:00Z",
    "runtimeVerifiedAt": null,
    "resolutionState": "MITIGATED_OPEN"
  }
]
```

### 29.2. Tính chênh lệch theo phút với jq

```bash
# jq 1.6 thường có fromdateiso8601 cho UTC Z timestamps.
jq '
  .[]
  | . as $c
  | ($c.detectedAt | fromdateiso8601) as $d
  | {
      caseId: $c.caseId,
      ackMinutes: (($c.ackAt | fromdateiso8601) - $d) / 60,
      containmentMinutes: (($c.containedAt | fromdateiso8601) - $d) / 60,
      verifiedRemediationMinutes: (
        if $c.runtimeVerifiedAt == null
        then null
        else (($c.runtimeVerifiedAt | fromdateiso8601) - $d) / 60 end
      ),
      state: $c.resolutionState
    }
' cases-lab.json
```

**Kỳ vọng:**

| Case | MTTA | Detection→containment | Detection→verified patch |
|---|---:|---:|---:|
| IR-A | 5 phút | 15 phút | 225 phút |
| IR-B | 5 phút | 120 phút | null — OPEN |

Đừng lấy null của IR-B làm 0, cũng không đưa nó vào mean completed remediation. Hãy hiển thị nó ở **open backlog age** và trạng thái mitigated.

### 29.3. Negative tests

- Đổi `detectedAt` thành ingestion time; metric name phải đổi tương ứng nếu không đo từ detection event.
- Đổi timezone mà không chuyển về UTC; nếu source time không có offset, giữ UNKNOWN.
- Đổi `runtimeVerifiedAt` sớm hơn containment vì dữ liệu sai; phải flag invalid timeline, không đưa negative durations vào phân phối.
- Đóng ticket IR-B khi chỉ “CI build succeeded”; không có runtime readback vẫn không phải PATCHED_VERIFIED.
- Nếu incident đã contained nhưng chưa có patch, report both containment completion and remediation open.

**PASS:** phân biệt được ba kết luận “ack nhanh”, “contain nhanh” và “đã vá có chứng cứ”.

## 30. Thực hành D — Mean/median và tuổi backlog đang mở (offline)

**Mục tiêu:** thấy một chỉ số MTTR trung bình trên closed cases có thể che rủi ro vì ticket lớn vẫn mở.

### 30.1. File `remediation-lab.json`

```json
{
  "cutoffUtc": "2026-12-14T12:00:00Z",
  "completedHours": [1, 2, 3, 4, 40],
  "openCases": [
    {
      "id": "OPEN-A",
      "detectedAt": "2026-12-10T12:00:00Z",
      "riskTier": "HIGH"
    },
    {
      "id": "OPEN-B",
      "detectedAt": "2026-12-14T10:00:00Z",
      "riskTier": "MEDIUM"
    }
  ]
}
```

### 30.2. Tính đơn giản

```bash
jq '
  .completedHours as $x
  | ($x | sort) as $sorted
  | ($x | length) as $n
  | (.cutoffUtc | fromdateiso8601) as $cut
  | {
      completedCount: $n,
      meanCompletedHours: (
        if $n > 0 then ($x | add) / $n else null end
      ),
      medianCompletedHours: (
        if $n == 0 then null
        elif ($n % 2) == 1 then $sorted[($n / 2 | floor)]
        else (
          $sorted[($n / 2) - 1] + $sorted[$n / 2]
        ) / 2 end
      ),
      openAgesHours: [
        .openCases[]
        | {
            id,
            riskTier,
            ageHours: (($cut - (.detectedAt | fromdateiso8601)) / 3600)
          }
      ]
    }
' remediation-lab.json
```

**Kỳ vọng:** completedCount=5, meanCompletedHours=10, medianCompletedHours=3. OPEN-A có tuổi 96 giờ, OPEN-B 2 giờ; cả hai **không được coi là đã resolve**. Dù mean=10 giờ, HIGH case có thể đã 96 giờ chưa sửa.

### 30.3. Negative tests

- Bỏ OPEN-A khỏi dashboard vì `status != closed` → tạo survivorship bias.
- Đưa 96 giờ của OPEN-A vào mean completed → gán giả resolution time cho case censored.
- Chỉ báo cáo mean nhưng không có median/open-age/risk tiers → dễ che tail risk.
- Dùng metric khác chia theo business hours mà không khai báo → không so được.
- Báo P95 từ 5 cases như số rất chính xác → sample nhỏ, cần context/algorithm.
- Thay `cutoffUtc` sang ngày khác → open ages thay, completed durations không thay; phải gắn timestamp.

**PASS:** tính đúng mean/median và báo cáo riêng backlog OPEN theo tuổi/risk tier.

## 31. Thực hành E — Inventory runtime imageID của Kubernetes (chỉ đọc)

**Mục tiêu:** kiểm đúng active image identity theo *mỗi container instance* trước khi tính scan/provenance/patch metrics.

**Điều kiện:** `kubectl` và `jq`, quyền `get/list pods` trong namespace **lab được cấp phép**, không cần admin. Nếu bị Forbidden hoặc không có Pod, ghi `NO_DATA / RBAC_GAP` và dùng lab offline thay thế.

### 31.1. Preflight cluster context

```bash
kubectl config current-context

ns="governance-lab"

kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

Ghi cluster identity/environment/time UTC từ trusted inventory của tổ chức. Không đưa kubeconfig/raw access token vào phiếu lab.

### 31.2. Trích identity của regular/init/ephemeral containers

```bash
ns="governance-lab"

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
      (.restartCount | tostring)
    ] | @tsv
'
```

**Diễn giải:**

- `status.containerStatuses` không chứa mọi init/ephemeral container; phải xét ba danh sách.
- Một restart làm container ID đổi, nhưng Pod UID có thể giữ.
- ImageID của runtime có thể là OCI manifest/config/reference theo CRI implementation; không trực tiếp so chuỗi với CI index digest.
- Workload Pending/chưa có `containerID` chưa thuộc active-container-instance denominator nhưng vẫn có trong desired-workload coverage.
- Init container đã hoàn thành có thể còn trong status, nên mục tiêu đo phải nói **active instance** hay **containers từng khởi tạo trong Pod**. Không đếm completed init như đang sử dụng CPU tại cutoff.
- Nếu Pod đã xóa, sử dụng historical snapshot theo event/lifecycle time; không lấy Pod mới cùng name làm thay thế.

### 31.3. Dữ liệu cần bổ sung để tính image metrics

```text
cluster / namespace / Pod UID / snapshot UTC
container kind / name / full container ID / start-stop
raw image / raw imageID / CRI runtime version
OCI digest type and verified index membership
registry digest / SBOM subject / scan DB timestamp
signer and provenance verdict
trusted service owner / controller UID
UNKNOWN reason if mapping unavailable
```

**PASS:** nhận ra sự khác nhau giữa declared image, runtime raw imageID, verified OCI digest và scanner/provenance verdict. Không tuyên bố “100% images signed” chỉ từ output `kubectl`.

## 32. Thực hành F — Tính dấu hiệu đặc quyền từ PodSpec, giữ nguyên false/null

**Mục tiêu:** thu chứng cứ cho privilege metrics mà không đánh nhầm `false` thành `UNSET` và không bỏ init/ephemeral containers. Không chạy Pod đặc quyền để test.

### 32.1. Đọc metadata PodSpec

```bash
ns="governance-lab"

kubectl -n "$ns" get pods -o json |
jq '
  .items[] as $p
  | (
      (($p.spec.containers // [])
        | map(. + {"_type":"regular"}))
      + (($p.spec.initContainers // [])
        | map(. + {"_type":"init"}))
      + (($p.spec.ephemeralContainers // [])
        | map(. + {"_type":"ephemeral"}))
    )[] as $c
  | {
      namespace: $p.metadata.namespace,
      podUid: $p.metadata.uid,
      podName: $p.metadata.name,
      containerName: $c.name,
      containerType: $c._type,
      declaredImage: $c.image,
      privileged: (
        $c.securityContext.privileged |
        if . == null then "UNSET" else . end
      ),
      privilegeEscalation: (
        $c.securityContext.allowPrivilegeEscalation |
        if . == null then "UNSET" else . end
      ),
      runAsNonRootPod: (
        $p.spec.securityContext.runAsNonRoot |
        if . == null then "UNSET" else . end
      ),
      runAsNonRootContainer: (
        $c.securityContext.runAsNonRoot |
        if . == null then "UNSET" else . end
      ),
      capabilitiesAdded: ($c.securityContext.capabilities.add // []),
      capabilitiesDropped: ($c.securityContext.capabilities.drop // []),
      seccompPod: ($p.spec.securityContext.seccompProfile.type // "UNSET"),
      seccompContainer: ($c.securityContext.seccompProfile.type // "UNSET"),
      hostPID: (
        $p.spec.hostPID | if . == null then "UNSET" else . end
      ),
      hostNetwork: (
        $p.spec.hostNetwork | if . == null then "UNSET" else . end
      ),
      hostIPC: (
        $p.spec.hostIPC | if . == null then "UNSET" else . end
      ),
      hostPathMounts: [
        $p.spec.volumes[]? |
        select(.hostPath != null) |
        {name, path: .hostPath.path}
      ]
    }
'
```

**Tại sao không dùng `.privileged // "UNSET"`?** Trong `jq`, `//` dùng giá trị bên phải khi bên trái là `null` **hoặc false**; như vậy `privileged:false` bị biến thành `UNSET`. Phải dùng `if . == null` để giữ rõ ba trạng thái true/false/unset.

### 32.2. Từ raw flags tới governance metrics

| Trạng thái | Có thể ghi | Chưa thể ghi |
|---|---|---|
| `privileged: true` | Declared privileged candidate | Toàn bộ host impact hoặc có exploit |
| `privileged: false` | Explicit declared non-privileged | Không có hostPath/socket/RBAC risk |
| `privileged: UNSET` | Chưa explicit flag | Runtime privileged true hoặc false khi chưa xét defaults |
| Pod `hostPID: true` | Host namespace exposure | Không cần business exception |
| `capabilities.drop: ALL` | Explicit drop configuration | Không có mọi privilege khác |
| Pod seccomp RuntimeDefault | Declared default profile | Same effective profile across every runtime |
| Container RunAsNonRoot unset, Pod true | Potential inherited non-root policy | Cần evaluate precedence/version/OS trước khi gắn FAIL |
| Windows container không có Linux seccomp | Linux-only control may be N/A | Windows security posture hoàn toàn PASS |

### 32.3. Kiểm đúng mọi container kinds

Một metric `privilegedPodCount` có thể tính “Pod bị exposed nếu **bất cứ** regular/init/ephemeral container có `privileged:true`”, nhưng nếu chỉ hỏi **active privileged container instances**, các init containers đã completed cần được xử lý riêng. Do đó báo ít nhất hai views: **declared privilege policy exposure** và **runtime active instance exposure**, không đổi tên cho tiện.

**PASS:** giữ booleans đúng, nêu OS/runtime caveats và đánh dấu UNKNOWN cho effective state chưa xác nhận.

## 33. Thực hành G — PSA, RBAC và controller templates trong Kubernetes (chỉ đọc)

**Mục tiêu:** kiểm “chính sách dự định” và “nguồn quyền” mà không truy nội dung Secrets hoặc sửa ClusterRoles.

### 33.1. Namespace Pod Security Admission

```bash
ns="governance-lab"

kubectl get namespace "$ns" -o json |
jq '{
  namespace: .metadata.name,
  uid: .metadata.uid,
  enforce: (.metadata.labels["pod-security.kubernetes.io/enforce"] // "UNSET"),
  enforceVersion: (.metadata.labels["pod-security.kubernetes.io/enforce-version"] // "UNSET"),
  audit: (.metadata.labels["pod-security.kubernetes.io/audit"] // "UNSET"),
  warn: (.metadata.labels["pod-security.kubernetes.io/warn"] // "UNSET")
}'
```

Nếu `warn=restricted` và `enforce=baseline`, metric phải báo Baseline enforced + Restricted warn, **không** báo Restricted enforce. Nếu labels unset, không suy mọi admission policy absent; có thể là policy khác hoặc provider defaults/exemptions.

### 33.2. ServiceAccount metadata và quyền của identity hiện tại

```bash
kubectl -n "$ns" get serviceaccounts -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (
        .automountServiceAccountToken |
        if . == null then "UNSET" else tostring end
      )
    ] | @tsv
'

# Kiểm quyền của CHÍNH account đang dùng, không impersonate.
kubectl auth can-i get pods -n "$ns"
kubectl auth can-i get secrets -n "$ns"
```

Các lệnh kiểm tra quyền, không lấy Secret data. `can-i yes/no` là của current identity/context, không đại diện mọi ServiceAccounts. SA automount unset có defaulting/Pod-level override, không tự chứng minh token đang được mount.

### 33.3. RoleBindings theo namespace nếu được phép

```bash
kubectl -n "$ns" get rolebindings -o json |
jq -r '
  .items[] as $b
  | ($b.subjects // [])[]
  | [
      $b.metadata.name,
      $b.roleRef.kind,
      $b.roleRef.name,
      .kind,
      (.namespace // "-"),
      .name
    ] | @tsv
'
```

**Giới hạn:** RoleBinding có thể tham chiếu ClusterRole; ClusterRoleBindings có thể cấp cluster-wide quyền. Nếu RBAC không cho list ClusterRoleBindings, ghi INCOMPLETE_RBAC_EVIDENCE, không tuyên bố mọi ServiceAccounts least privileged.

### 33.4. Future workload image/privilege templates

```bash
# Chỉ dùng khi được cấp quyền list các controller kinds bên dưới.
kubectl -n "$ns" get \
  deployments,statefulsets,daemonsets,jobs,cronjobs \
  -o json |
jq -r '
  .items[] as $o
  | (
      if $o.kind == "CronJob"
      then $o.spec.jobTemplate.spec.template.spec
      else $o.spec.template.spec
      end
    ) as $s
  | (
      (($s.containers // []) | map(. + {"_type":"regular"}))
      + (($s.initContainers // []) | map(. + {"_type":"init"}))
    )[]
  | [
      $o.kind,
      $o.metadata.name,
      $o.metadata.uid,
      ._type,
      .name,
      .image
    ] | @tsv
'
```

Một CronJob future template còn dùng old vulnerable image thì **“current Pods patched” chưa đủ** cho future-deployment governance. Các operator CRDs/revisions/provider-specific tasks không có trong truy vấn này cần inventory adapter riêng.

**PASS:** phân biệt declared policy/config với effective access/runtime và không biến quyền bị từ chối thành PASS.

## 34. Thực hành H — Gate chính sách theo nhiều điều kiện, không tạo “PASS tổng” giả

**Mục tiêu:** thấy một service có artifact hợp lệ nhưng privilege exception vẫn khác một service fully compliant, và một finding đã FAIL không được biến mất vì scan UNKNOWN.

### 34.1. File `policy-gate-lab.json`

```json
[
  {
    "service": "public-api",
    "riskTier": "HIGH",
    "scanFresh": true,
    "provenanceVerified": true,
    "runtimeDigestVerified": true,
    "privileged": false,
    "exceptionValid": false
  },
  {
    "service": "node-monitor",
    "riskTier": "HIGH",
    "scanFresh": true,
    "provenanceVerified": true,
    "runtimeDigestVerified": true,
    "privileged": true,
    "exceptionValid": true
  },
  {
    "service": "legacy-reporter",
    "riskTier": "HIGH",
    "scanFresh": null,
    "provenanceVerified": false,
    "runtimeDigestVerified": false,
    "privileged": false,
    "exceptionValid": false
  }
]
```

Đây là **flags đã được giả lập**, chưa có raw evidence. Production phải dùng scanner/OCI/CRI/admission/exception trust sources để đặt các flags.

### 34.2. Kiểm từng dimension

```bash
jq '
  .[]
  | {
      service,
      imageScan: (
        if .scanFresh == null then "UNKNOWN"
        elif .scanFresh then "PASS"
        else "FAIL" end
      ),
      provenance: (
        if .provenanceVerified == true then "PASS" else "FAIL" end
      ),
      runtimeIdentity: (
        if .runtimeDigestVerified == true then "PASS" else "FAIL" end
      ),
      privilege: (
        if .privileged == false then "PASS"
        elif .exceptionValid == true then "EXCEPTION"
        else "FAIL" end
      )
    }
' policy-gate-lab.json
```

**Kết quả mong đợi:**

| Service | Scan | Provenance | Runtime | Privilege |
|---|---|---|---|---|
| public-api | PASS | PASS | PASS | PASS |
| node-monitor | PASS | PASS | PASS | EXCEPTION |
| legacy-reporter | UNKNOWN | FAIL | FAIL | PASS |

Không báo “node-monitor PASS privilege” dù có ngoại lệ; record rõ risk owner/expiry. Không báo “legacy chỉ UNKNOWN” để giấu hai FAIL đã biết. Quy tắc **multiple independent control verdicts** an toàn hơn một trạng thái gộp không minh bạch.

### 34.3. Negative tests

1. Đổi `exceptionValid=false` của node-monitor → privilege FAIL.
2. Đổi `runtimeDigestVerified=false` của public-api → runtime FAIL dù scan/provenance PASS.
3. Đổi scanFresh null thành true chỉ vì không có scanner job → data-quality falsification.
4. Đổi `privileged=false` nhưng thêm hostPath socket vào Pod → risk catalog còn finding không được demo kiểm.
5. Với audit report, ghi exact policy ID/version/asset and evidence refs cho **từng dimension**, không dùng flags không có nguồn.

**PASS:** không đổi exception thành pass và có thể giải thích kết quả mixed-status.

## 35. Thực hành I — Tính hạn ngoại lệ và trigger đánh giá lại (offline)

**Mục tiêu:** kiểm được exception có hết hạn hoặc chưa được phê duyệt và không “ẩn” trong denominator.

### 35.1. File `exceptions-lab.json`

```json
{
  "cutoffUtc": "2026-12-14T12:00:00Z",
  "exceptions": [
    {
      "id": "EX-A",
      "owner": "platform-team",
      "asset": "agent-a",
      "approved": true,
      "expiresAtUtc": "2026-12-15T12:00:00Z"
    },
    {
      "id": "EX-B",
      "owner": "app-team",
      "asset": "legacy-parser",
      "approved": true,
      "expiresAtUtc": "2026-12-10T12:00:00Z"
    },
    {
      "id": "EX-C",
      "owner": "UNKNOWN",
      "asset": "new-job",
      "approved": false,
      "expiresAtUtc": "2027-01-15T12:00:00Z"
    }
  ]
}
```

### 35.2. Kiểm approval và expiry bằng jq

```bash
jq '
  (.cutoffUtc | fromdateiso8601) as $cut
  | [
      .exceptions[]
      | . as $e
      | ($e.expiresAtUtc | fromdateiso8601) as $end
      | {
          id: $e.id,
          owner: $e.owner,
          daysUntilExpiry: (($end - $cut) / 86400),
          validAtCutoff: ($e.approved and $end > $cut),
          status: (
            if $e.approved == false then "NOT_APPROVED"
            elif $end <= $cut then "EXPIRED"
            else "APPROVED_ACTIVE" end
          )
        }
    ]
' exceptions-lab.json
```

**Kỳ vọng:** EX-A còn 1 ngày, APPROVED_ACTIVE; EX-B đã quá 4 ngày, EXPIRED; EX-C chưa được phê duyệt dù expiry ở tương lai, NOT_APPROVED.

### 35.3. Một ngoại lệ production cần nhiều hơn một ngày hết hạn

- Exact policy/control ID, finding ID, digest/controller/namespace/cluster scope.
- Business/risk owner, approver và evidence.
- Compensating controls (IAM/network/node placement/monitoring), test PASS.
- Source/version/date của approval.
- Change triggers: privileged set thay đổi, new CVE/known exploit, new base/agent image, new cluster tenant.
- Renewal counts và lý do gia hạn.
- Trạng thái re-open/overdue và next action.

**Không** suy approved + chưa expired = security configuration PASS. Ngoại lệ tiếp tục được hiển thị trong risk exposure và debt metrics.

## 36. Thực hành J — Ghép runtime event với container identity offline

**Mục tiêu:** diễn tập telemetry enrichment quality, tránh lấy Pod name hay image tag hiện tại gán vào event lịch sử.

### 36.1. File `container-lifetimes.json`

```json
[
  {
    "cluster": "lab-a",
    "podUid": "P-001",
    "containerId": "CID-01",
    "name": "app",
    "imageDigest": "IMAGE-A",
    "startTick": 100,
    "endTick": 199
  },
  {
    "cluster": "lab-a",
    "podUid": "P-001",
    "containerId": "CID-02",
    "name": "app",
    "imageDigest": "IMAGE-A2",
    "startTick": 200,
    "endTick": 299
  },
  {
    "cluster": "lab-b",
    "podUid": "P-999",
    "containerId": "CID-01",
    "name": "app",
    "imageDigest": "IMAGE-Z",
    "startTick": 100,
    "endTick": 299
  }
]
```

### 36.2. File `runtime-events.json`

```json
[
  {"eventId":"E1","cluster":"lab-a","containerId":"CID-01","tick":150},
  {"eventId":"E2","cluster":"lab-a","containerId":"CID-02","tick":250},
  {"eventId":"E3","cluster":"lab-b","containerId":"CID-01","tick":150},
  {"eventId":"E4","cluster":"lab-a","containerId":"MISSING","tick":250}
]
```

Tất cả timestamps ở đây là tick giả dùng chung hệ quy chiếu; **không** phải Unix time hay UTC timestamp.

### 36.3. Join có điều kiện cluster, ID và lifetime

```bash
jq -n \
  --slurpfile containers container-lifetimes.json \
  --slurpfile events runtime-events.json '
  $events[0][] as $e
  | [
      $containers[0][]
      | select(
          .cluster == $e.cluster
          and .containerId == $e.containerId
          and .startTick <= $e.tick
          and .endTick >= $e.tick
        )
    ] as $hits
  | {
      event: $e.eventId,
      matchCount: ($hits | length),
      podUid: (
        if ($hits | length) == 1 then $hits[0].podUid
        else "UNKNOWN_OR_AMBIGUOUS" end
      ),
      imageDigest: (
        if ($hits | length) == 1 then $hits[0].imageDigest
        else "UNKNOWN" end
      )
    }
'
```

**Kỳ vọng:** E1→P-001/IMAGE-A, E2→P-001/IMAGE-A2, E3→P-999/IMAGE-Z, E4→UNKNOWN. Enrichment coverage = **3/4 = 75%** nếu tiêu chí yêu cầu một match duy nhất.

### 36.4. Negative tests

- Bỏ điều kiện `cluster`: E1/E3 dùng cùng CID-01 ở hai clusters, sẽ match 2 records.
- Bỏ lifetime và chỉ dùng Pod UID: có thể nhầm image sau restart.
- Đặt hai records trùng cluster/containerID/tick: matchCount=2 → UNKNOWN_OR_AMBIGUOUS, không chọn một tùy ý.
- Gán image tag hiện tại vào E1: sai khi tag mutable và Pod đã thay image.
- Xóa E4 khỏi events: enrichment coverage tăng từ 75% lên 100% nhưng **không cải thiện detection**, chỉ che unknown.
- Nếu sensor event đến SIEM muộn, join theo **event occurred tick**, không ingestion time.

**PASS:** phân biệt dữ liệu không đủ với bằng chứng “không có hoạt động bất thường”.

## 37. Thực hành K — Bóc tách denominator drift khi dashboard chuyển xanh

**Mục tiêu:** nhận diện việc một hệ thống mất quyền đọc một phần assets khiến phần trăm trên records đã thu trông rất tốt.

### 37.1. File `dashboard-quality.json`

```json
{
  "cutoffUtc": "2026-12-14T09:00:00Z",
  "expectedActiveDigests": 10,
  "collectorObservedDigests": 8,
  "freshScannedObservedDigests": 8,
  "missingReason": "RBAC denied on one namespace",
  "sourceHealth": "DEGRADED"
}
```

### 37.2. Tính hai tỷ lệ

```bash
jq '
  . as $d
  | {
      misleadingObservedOnlyPercent: (
        if $d.collectorObservedDigests > 0
        then 100 * $d.freshScannedObservedDigests /
             $d.collectorObservedDigests
        else null end
      ),
      estimatedFullFleetCoveragePercent: (
        if $d.expectedActiveDigests > 0
        then 100 * $d.freshScannedObservedDigests /
             $d.expectedActiveDigests
        else null end
      ),
      missingAssetCount: (
        $d.expectedActiveDigests - $d.collectorObservedDigests
      ),
      sourceHealth: $d.sourceHealth,
      missingReason: $d.missingReason
    }
' dashboard-quality.json
```

**Kỳ vọng:** `misleadingObservedOnlyPercent=100`, `estimatedFullFleetCoveragePercent=80` và missingAssetCount=2. **80% chỉ là ước lượng nếu expected population thật đáng tin**; nếu không, ghi denominator uncertain.

### 37.3. Quy tắc chặn công bố “đạt”

Một KPI không nên gắn màu xanh PASS khi:

- Source health DEGRADED hoặc mất namespace có risk tier cao.
- Unknown fraction vượt risk policy.
- Scan DB hoặc collector data quá cũ.
- Metric Contract version đổi nhưng dashboard so trend như cũ.
- OCI index/manifest resolver đã ngừng hoạt động.
- Một cluster/managed region có telemetry unsupported hoặc audit retention gap.
- Chính sách đã sửa nhưng compliance score lấy cached results.
- Ngoại lệ quá hạn bị tính vào PASS.

Hành động là **khôi phục visibility, đánh giá dữ liệu thiếu và re-run queries**, không giảm mẫu số hoặc bỏ clusters khó đo.

**PASS:** giải thích được vì sao 100% trên dữ liệu quan sát chưa thể đại diện 100% toàn fleet.

## 38. Diễn tập tình huống A — Dashboard “đã vá 100%” nhưng old image vẫn chạy

### 38.1. Bối cảnh

Vulnerability manager nhận advisory một CVE ảnh hưởng package trong base image. Base platform phát bản fixed mới, CI rebuild image app và ký digest A2. GitOps PR đã merge. Dashboard lấy trường `buildStatus=PASS` và `ticketStatus=closed` để ghi “100% high-severity patched”.

Nhưng trong Kubernetes:

- Deployment template khai A2.
- Một old ReplicaSet vẫn còn Pod chạy digest A1.
- CronJob template vẫn khai A1 và chưa tạo Job mới.
- Service mesh sidecar dùng một image khác có CVE liên quan.
- Một region managed service giữ old revision nhận traffic.
- A2 là OCI multi-arch index; chưa verify gói fix trong arm64 manifest.
- Registry tag `stable` hiện trỏ A2, không có lịch sử mapping được lưu trong dashboard.

### 38.2. Bảng nhận định

| Tuyên bố | Được kết luận từ evidence? | Lý do |
|---|---|---|
| Vendor có bản vá | Có nếu official advisory đúng distro/release | Không đồng nghĩa app rebuild |
| App image A2 được build | Có nếu CI/provenance verified | Không đồng nghĩa deployed |
| GitOps desired state đổi | Có từ repo/rollout intent | Old workloads có thể còn |
| Tất cả production patched | **Chưa** | A1 còn trên Pods/CronJob/revision |
| A2 fixed trên arm64 | **UNKNOWN** | Thiếu platform manifest/package proof |
| Tag stable hiện trỏ A2 | Có tại observation time | Không chứng minh A1 đã ngừng chạy |
| Ticket đóng đúng SLA | **Chưa đủ** | Clock end phải là verified remediation/approved exception |

### 38.3. Các quyết định cần làm

1. **Reopen case** hoặc chuyển sang PARTIAL với nguồn/owner rõ.
2. Xây graph B1→A1 và B2→A2 từ provenance, verify OCI index↔manifest.
3. Enumerate all regular/init/sidecars/CronJob/DaemonSet/managed revisions theo service scope.
4. Dùng runtime imageID/readback để xác định A1 thực đang chạy ở đâu; không suy từ tag.
5. Đánh giá CVE exploitable, KEV, ingress, secrets/IAM, data impact; nếu cấp bách, incident commander duyệt containment.
6. Sửa CronJob/future templates, rollout/canary A2 và kiểm compatibility; không tự delete Pods để đạt KPI.
7. Kiểm arm64 manifest đã có patched package theo vendor advisory.
8. Ghi partial fixed cohorts và open exceptions nếu một workload chưa chuyển.
9. Chỉ đóng PATCHED_VERIFIED khi approved scope thực không còn A1 vulnerable và các bản mới có bằng chứng.
10. Cập nhật Metric Contract để **runtimeVerifiedAt** là clock end chứ không phải CI complete.

### 38.4. Chỉ số trước và sau

| Metric | Trước sửa dashboard | Sau sửa định nghĩa |
|---|---|---|
| Closed patch tickets | 100% | Không dùng độc lập làm patch verification |
| Artifact rebuilt/signed | 100% | Vẫn 100% cho artifact gate |
| Active affected instances | Bị ẩn | Count A1 remaining theo UID/region |
| Future vulnerable templates | Bị ẩn | CronJob template count |
| Platform fix coverage | Gộp amd64/arm64 | Hai chỉ số hoặc platform breakdown |
| Fix available→runtime verified latency | Đóng ở CI time | Case mở cho đến readback |
| Unknown digest mapping | Không hiển thị | UNKNOWN with owner/ETA |
| Risk-owner decision | Không có | Required for exceptions/containment |

**Bài học:** Khi đo patching, câu hỏi không phải “đã build mới chưa?” mà là **affected runtime footprint còn hay đã được thay một cách có thể xác minh**.

## 39. Diễn tập tình huống B — “Không còn privileged workloads” nhờ loại ngoại lệ khỏi mẫu số

### 39.1. Bối cảnh

Một chart báo `PrivilegedPodRate=0%` vì nhóm filter bỏ namespaces có label `system=true` và dùng truy vấn chỉ kiểm regular container đầu tiên. Thực tế, một DaemonSet telemetry trong `monitoring` mount host root và runtime socket, dùng ServiceAccount có ClusterRoleBinding rộng. Một số node không báo sensor health; business owner nhận dashboard xanh và cho phép mở rộng workload đa tenant lên cùng node pool.

### 39.2. Vì sao việc lọc đó rủi ro?

- “System namespace” không có nghĩa privileged pods **không có blast radius**.
- ServiceAccount/RBAC có thể cho quyền API quá lớn dù container không khai `privileged`.
- HostPath path `/var/run/...sock` có thể tạo host daemon/API exposure ngay cả khi mount readOnly.
- Runtime agent được phép đặc quyền có thể là một **necessary exception**, nhưng cần scope, vendor trust, node isolation và event coverage.
- Nếu collector mất access namespace, metric rate=0 vì thiếu visibility không phải healthy state.
- Khi cluster chuyển sang multi-tenant, cùng privilege exception có thể không còn acceptable.
- Đếm Pods vs container instances vs controllers dẫn đến các tỷ lệ khác nhau; không được dùng lẫn.

### 39.3. Phương án governance

1. Định nghĩa **declared privileged container rate** và **host-exposure controller count** riêng.
2. Đưa system workloads vào mẫu số hoặc báo đầy đủ “system” cohort **riêng**, không loại im lặng.
3. Audit tất cả init/sidecar/ephemeral container securityContexts và host namespace/hostPath.
4. Review ServiceAccount, bindings, token automount, cloud IAM và network egress theo quyền.
5. Kiểm image digest/provenance của vendor telemetry agent; không giả định official-sounding image tag đủ tin.
6. Đánh giá node placement/tenant boundary; có dedicated node pools hoặc sandbox architecture không?
7. Nếu không thể giảm đặc quyền ngay, lập exception exact controller/node scope với risk owner/expiry/compensating controls.
8. Canary agent ít quyền hơn và kiểm detection coverage/alert drops để tránh biến hardening thành mất giám sát.
9. Sau change, readback controller/Pods/runtime and app health; không dựa vào GitOps PR only.
10. Dashboard có hai số: **unapproved high-risk exposure** và **approved exception debt**; cả hai cùng cần review.

### 39.4. Kết luận thảo luận

Việc privileged agent có hợp lệ hay không là **quyết định security architecture/risk owner**, không thể giải từ một câu “DaemonSet = system”. Một dashboard governance tốt giúp quyết định **có thể thay agent/sandbox, cách giới hạn ảnh hưởng, khi nào hết hạn và bằng chứng để xác nhận**.

## 40. Diễn tập tình huống C — MTTR giảm sau khi SIEM mất dữ liệu

### 40.1. Bối cảnh

Một lần thay đổi logging làm runtime events trên một nhóm nodes bị drop trong 12 giờ. SOC vẫn nhận alerts từ nodes khỏe; chỉ còn các incident đơn giản. Mean Time To Resolve được báo giảm từ 8 giờ xuống 3 giờ. Management khen team “tăng hiệu suất 62,5%” và muốn giảm ngân sách telemetry.

Các dữ kiện khác:

- Node sensor coverage giảm từ 98% xuống 70%.
- Alert enrichment missing Pod UID tăng.
- Một high-risk Job đã chạy và bị GC trong blind period.
- Open incident queue còn 2 cases khó chưa đóng.
- SIEM tính MTTR chỉ từ **closed cases**, không hiển thị open-age.
- Một batch ingestion đến muộn sau khi chart đã chốt tuần.

### 40.2. Phản biện về số liệu

| Yếu tố | Nếu không báo | Rủi ro |
|---|---|---|
| Sensor node coverage | 3h MTTR có vẻ cải thiện | Những case khó có thể không được phát hiện |
| Missing Pod/container metadata | Không biết đúng image/owner | Routing và root cause delay bị ẩn |
| Open overdue age | Closed-only cohort thiên lệch | Survivorship bias |
| Historical Job logs | Không biết blast radius | Không thể chứng minh “không có impact” |
| Late event ingestion | Case phát sinh sau cutoff | Timeline/MTTD không đáng tin |
| Cohort size | 3 cases vs 100 cases dễ bị so sai | Sample variation |
| Start/end definition | Incident detectedAt vs acknowledgedAt | “MTTR” không cùng nghĩa |
| Risk severity mix | Chỉ còn low incidents | Trộn cohorts khác nhau |

### 40.3. Runbook

1. Đóng băng/report dữ liệu thô và metric version, đánh dấu dashboard tuần **DEGRADED_EVIDENCE**.
2. Kiểm collector permissions, node OS/runtime capability, lost/dropped event counters và time skew.
3. Khôi phục logging theo change control, không tắt security flags để tăng số logs.
4. Re-ingest/replay events nếu evidence có retention và replay hợp lệ; giữ source eventTime.
5. Re-enrich Pod UID/containerID/imageID từ historical snapshots; case không có evidence ghi FORENSIC_GAP.
6. Recalculate trend với corrected source coverage/cohort, gắn chú thích data incident.
7. Hiển thị closed-case MTTR cùng open backlog age, unacked alerts và sample count.
8. Review data impact/IR cho blind-period Job, không coi thiếu alert là không có hành vi.
9. Tạo test/monitor cho sensor availability/drop và dashboard quality gates.
10. Không quyết định cắt giảm telemetry dựa vào một chỉ số đã mất tính đại diện.

### 40.4. Bài học quản trị

**Số liệu về thời gian chỉ có ý nghĩa khi detection và case creation coverage đủ tốt.** Một pipeline yên lặng không phải “ít rủi ro hơn”; đôi khi nó làm KPI trông đẹp hơn trong khi mù về sự cố thực.

## 41. Checklist production — xây dashboard quản trị bảo mật container không gây hiểu nhầm

### 41.1. Governance của định nghĩa và mẫu số

- [ ] Mỗi KPI có Metric Contract ID/version, owner, mục tiêu quyết định và nguồn được duyệt.
- [ ] Tử số, mẫu số, đơn vị (image digest, Pod, container, service, ticket) được khai báo rõ.
- [ ] Cửa sổ quan sát, cutoff UTC, event/collection/ingest time khác nhau được nêu.
- [ ] Đã chọn snapshot vs rolling window/cohort, business-hours vs wall-clock policy.
- [ ] Mẫu số bao phủ production/staging/DR/regions/cloud providers theo scope đã công bố.
- [ ] Có distinction giữa registry tag, OCI index, platform manifest, image config và runtime imageID.
- [ ] Có cluster/namespace/Pod UID/full containerID/service ID/owner làm canonical keys.
- [ ] Images trong regular/init/sidecar/ephemeral containers được xét đúng mục đích chỉ số.
- [ ] Workload chưa scheduled/Pending/Jobs đã completed được tính trong population phù hợp hoặc báo riêng.
- [ ] UNKNOWN, STALE, N/A, EXCEPTION, CONFLICT không bị tự chuyển thành PASS.
- [ ] Denominator bằng 0 được ghi N/A, không tự gọi 100%.
- [ ] Mọi thay đổi query/source/aggregation được version hóa và ghi chú dashboard trend.
- [ ] Dashboard có drill-down từ KPI → asset/evidence/owner, không chỉ ảnh chụp số.
- [ ] Người xem biết chỉ số này thể hiện **artifact gate**, **runtime gate** hay **incident process**.

### 41.2. Image và chuỗi cung ứng

- [ ] Active image digest identity coverage có số lượng unresolved/unknown.
- [ ] OCI index↔platform manifest membership được verify khi so release và runtime.
- [ ] Container runtime imageID được thu đúng instance/lifecycle, không gán current tag ngược vào quá khứ.
- [ ] Scanner report gắn đúng subject digest, version, OS/architecture và DB timestamp.
- [ ] Scan coverage và scan freshness là hai chỉ số riêng.
- [ ] SBOM present vs SBOM subject verified vs component coverage được phân biệt.
- [ ] Có inventory copied/static binaries và build-only materials khi risk model yêu cầu.
- [ ] Image signature presence khác trusted signer/provenance verification.
- [ ] Build base digest/source/CI run/builder/source commit được đối chiếu qua provenance.
- [ ] Image publisher/registry/OS vendor support và EOL status được theo dõi.
- [ ] Registry mutable tags/push/delete audit và IAM/retention được kiểm.
- [ ] CVE/advisory severity và fixed status được đối chiếu vendor release/package build.
- [ ] Backport fixed package không bị so bằng upstream string đơn giản.
- [ ] CVE in-the-wild/KEV/EPSS và workload exploitability được phân biệt.
- [ ] Không gộp duplicated scanner CVE records thành nhiều independent incidents.
- [ ] Báo cả unique affected digests, services và active runtime instances.
- [ ] Unknown image/scanner sources được xử lý như visibility risk.

### 41.3. Patch, exceptions và rủi ro còn lại

- [ ] Fix available vs base rebuilt vs app rebuilt vs deployed vs runtime verified được tách.
- [ ] Mỗi case có các timestamps/clock start/end, source và time confidence.
- [ ] SLO deadline theo policy/risk tier, không thay đổi theo owner convenience.
- [ ] MTTA, MTTD, MTTC, MTTR, MTTV có định nghĩa rõ, không dùng lẫn tên.
- [ ] Có closed-case durations **và** open-case age/overdue/risk-tier counts.
- [ ] Mean và median/P90 sample counts được báo khi có ý nghĩa; không suy từ cohort quá nhỏ.
- [ ] Cases chưa đóng là right-censored, không thành 0 hoặc completed duration.
- [ ] Vendor no-fix/EOL có mitigation/risk decision owner và deadline review.
- [ ] Exceptions có exact asset/control/digest scope, approval, expiry và compensating controls.
- [ ] Expired/not-yet-approved exception không bị tính như approved exception.
- [ ] Exception backlog vẫn hiện trong risk/technical debt metrics; không bị loại để tăng pass rate.
- [ ] Release pin digest và controlled CI rebuild, scan/sign/provenance/functional test được verify.
- [ ] Canary/rollback plan đã review compatibility, IAM, secrets, network và data.
- [ ] Post-deploy imageID runtime/readback gồm all active app/init/sidecar/revisions.
- [ ] Future CronJob/Job templates và old traffic/ReplicaSets được rà.
- [ ] Historical incidents/data impact đánh giá riêng với patch completion.
- [ ] Closure reviewer/owner/date/remaining gaps và evidence refs được lưu.

### 41.4. Đặc quyền, Kubernetes và IAM

- [ ] Privileged Pod rate khác privileged container instance rate; numerator/denominator rõ.
- [ ] Root UID, privileged flag và allowPrivilegeEscalation không bị gộp thành một giá trị.
- [ ] Có detection cho hostPID/hostIPC/hostNetwork, hostPath và runtime socket.
- [ ] Capabilities add/drop, seccomp, AppArmor/SELinux, RuntimeClass đúng OS/runtime.
- [ ] Không xét Linux seccomp/capabilities y hệt trên Windows workloads.
- [ ] SecurityContext UNSET được evaluate default/inheritance, không tự PASS/FAIL.
- [ ] PSA enforce/audit/warn và version/exemptions được phân biệt.
- [ ] Policy-as-code CI/admission results không thay actual runtime config verification.
- [ ] System DaemonSet exceptions có owner, node placement, signed image, review date.
- [ ] ServiceAccounts liên kết với Roles/ClusterRoleBindings và cloud workload identities khi cần.
- [ ] Role name hoặc SA name không thay effective permissions audit.
- [ ] Secrets RBAC/KMS/rotation metrics không chứa raw secret contents.
- [ ] Public ingress/network egress/IAM/data class được xét trong privilege risk weighting.
- [ ] Admission/PSA/NetworkPolicy enforcement cần evidence, không chỉ object tồn tại.
- [ ] Có control chặn unauthorized privilege drift được test/monitor hợp lý.

### 41.5. Runtime monitoring, thời gian và chất lượng dữ liệu

- [ ] Sensor deployment healthy được phân biệt với actual event coverage.
- [ ] Mọi sensor/platform gap được báo theo node pool/OS/runtime/namespace/risk tier.
- [ ] Runtime events có cluster/Pod UID/containerID/imageID/owner enrichment khi hỗ trợ.
- [ ] Event occurred time khác ingest time, time skew/late logs được theo dõi.
- [ ] Pod deletion/restart và short-lived Jobs có historical mapping hoặc FORENSIC_GAP.
- [ ] Collector RBAC failures, API throttling, dropped events và outages có alerts riêng.
- [ ] Scan DB/vendor advisory/registry cache freshness được kiểm.
- [ ] Denominator source được cross-check với independent workload/asset inventory khi có.
- [ ] Không công bố dashboard PASS khi source health DEGRADED/unknown vượt policy.
- [ ] Data quality incident có ticket, root cause và query replay/historical corrections.
- [ ] Raw evidence có ACL/redaction/retention và audit của data pipeline.
- [ ] Không ghi kubeconfig tokens, CI secrets, KMS material hay raw PII trong KPI report.
- [ ] Có reviewer xác minh logic khi metric cải thiện đột ngột hoặc nguồn thay đổi.
- [ ] Phân tách độ tin cậy của measurement với tình trạng security thật.

### 41.6. Ra quyết định, vận hành và cải tiến

- [ ] Có RACI cho App/Platform/AppSec/SOC/IR/IAM/GRC/Data Analytics.
- [ ] KPI dẫn đến owner/action/deadline, không chỉ là vanity metric.
- [ ] High-risk exploited/KEV incidents được ưu tiên containment theo authorized runbook.
- [ ] Không delete/restart Pods để làm KPI đẹp khi chưa có security/change approval.
- [ ] SLO khác SLA, cả hai có source policy và hiệu lực ngày áp dụng.
- [ ] Dashboard role-based và đủ drill-down để đội sửa được vấn đề.
- [ ] Management review có cả risk debt/exceptions/unknowns và telemetry quality.
- [ ] Periodic review kiểm old unused metrics, source/schema drift, new clusters/regions.
- [ ] Có negative test cho query: thiếu namespace, duplicated CVE, late event, Pod restart.
- [ ] Kết quả retro/incident review dẫn tới policy/CI/PSA/scan/telemetry improvements.
- [ ] Những rủi ro không thuộc container image (host/kernel, cloud IAM, data breach) vẫn được quản trị riêng.
- [ ] Tổng hợp cuối kỳ phân biệt **PATCHED_VERIFIED**, **MITIGATED**, **EXCEPTION**, **PARTIAL**, **UNKNOWN**.

## 42. Những hiểu lầm phổ biến cần loại bỏ

**“Một image tag là một artifact bất biến.”** Sai. Tag có thể được repoint; dùng digest và historical mapping.

**“Tất cả image đã scan nghĩa không còn CVE.”** Sai. Scan coverage và vulnerability/fix status khác nhau.

**“Chỉ đếm một lần mỗi CVE ID là đủ biết blast radius.”** Sai. Một CVE có thể tác động nhiều digests/Pods/services và package builds khác nhau.

**“Một scanner hiện không thấy CVE nghĩa image chưa từng bị ảnh hưởng.”** Sai. Scanner DB/advisories và inventory coverage thay đổi theo thời gian.

**“Scanner DB freshness không quan trọng nếu scan vừa chạy.”** Sai. Scan mới với DB cũ có thể bỏ sót thông báo mới.

**“Bản vá của distro luôn mang upstream version mới nhất.”** Sai. Backport tạo fixed package revisions trong release cũ.

**“Có SBOM file là đủ chứng minh inventory hoàn chỉnh.”** Sai. Copied/static binaries và unsupported ecosystems có thể thiếu.

**“Artifact có chữ ký nghĩa đã được CI đáng tin build và không có CVE.”** Không. Kiểm signer/subject/source/builder/provenance riêng; signature không chứng minh code không vulnerable.

**“OCI index digest và runtime manifest digest phải giống nhau.”** Không. Khác object identity, cần index membership mapping.

**“Có image mới trong registry nghĩa Pods đang chạy đã nhận fix.”** Sai. Runtime imageID/rollout/old revisions cần xác minh.

**“Deployment đã thay image, CronJob tương lai chắc đã thay.”** Sai. Controllers/templates và workloads lịch sử có vòng đời riêng.

**“Completed Pod đã bị GC không còn liên quan risk.”** Sai. Có thể đã xử lý dữ liệu/credentials trong vulnerability window.

**“Tỷ lệ 90% scan theo image digests và theo container instances là tương đương.”** Sai. Một digest có thể được triển khai hàng nghìn lần.

**“Số CVE open giảm là bằng chứng patching tiến bộ.”** Chưa chắc. Có thể scanner down, exceptions tăng, source đổi hoặc duplicates bị bỏ.

**“UNKNOWN nên loại khỏi denominator vì thiếu thông tin.”** Sai nếu asset eligible; phải báo data quality gap.

**“Nếu không có eligible asset thì coverage=100%.”** Sai. Kết quả thường N/A/không có mẫu số hợp lệ.

**“Privileged:false nghĩa chạy non-root, không host access.”** Sai. User identity, capabilities, host mounts, RBAC và runtime socket khác nhau.

**“Một Pod có một container nên chỉ cần kiểm containers[0].”** Sai. Init/sidecar/ephemeral có image/quyền riêng.

**“Một privileged DaemonSet của hệ thống có thể ẩn hoàn toàn.”** Sai. Nó có thể có justified exception nhưng vẫn cần inventory/risk review.

**“Mount Docker socket với readOnly=true làm API chỉ đọc.”** Sai. Socket API có thể cho phép mutating actions nếu client có quyền.

**“SecurityContext field unset đồng nghĩa runtime privilege enabled.”** Không tự động; phải hiểu defaults/Pod inheritance/OS.

**“PSA warn=restricted nghĩa enforce Restricted.”** Sai. Warn và audit không chặn admission.

**“Có NetworkPolicy object thì mọi traffic được giới hạn.”** Sai. Cần CNI enforcement, selectors và network path evidence.

**“Tên Role viewer bảo đảm không có quyền nhạy cảm.”** Sai. Xem actual rules, bindings và effective permissions.

**“ServiceAccount default không có quyền.”** Sai. ClusterRoleBindings có thể cấp nhiều quyền.

**“Secret base64 là encryption-at-rest.”** Sai. KMS/etcd encryption phải kiểm riêng.

**“Một alert đã được acknowledge nghĩa incident contained.”** Sai. MTTA khác MTTC.

**“CI build xong thì MTTR hoàn tất.”** Sai nếu contract yêu cầu verified runtime remediation.

**“Case chưa đóng có thời gian xử lý 0 giờ.”** Sai. Nó là open/right-censored, cần aging riêng.

**“Closed-case mean MTTR là đủ.”** Sai. Cần open backlog, median/tail, sample size/risk tiers.

**“Có thể tính MTTD nếu không biết lúc compromise bắt đầu.”** Không có accurate origin evidence thì phải ghi UNKNOWN hoặc estimate với caveats.

**“Sensor installed chứng minh mọi syscalls đều quan sát được.”** Sai. Platform/kernel/sandbox visibility và dropped events có giới hạn.

**“Khi dashboard xanh, nguồn dữ liệu chắc chắn đầy đủ.”** Không. Mất RBAC/namespace khiến denominator bị thu hẹp và pass rate tăng giả.

**“Exception đồng nghĩa compliant.”** Sai. Có nghĩa risk accepted theo scope/expiry, vẫn là debt.

**“SLO 24 giờ cho mọi CVE là chuẩn chung.”** Không. Mỗi tổ chức đặt risk-tier policy; actively exploited issues cần containment theo tình hình.

**“Một score tổng bù trừ giữa 100% scan và privileged host access.”** Không an toàn nếu không có hard-stop rules và risk review.

**“Một KPI hoàn hảo chứng minh toàn bộ container security tốt.”** Không. Image, host, workload identity, network, runtime và incident data đều cần nhiều lớp kiểm chứng.

## 43. Câu hỏi ôn tập và đáp án

1. **Metric khác KPI như thế nào?** Metric là phép đo được định nghĩa; KPI là chỉ số trọng yếu liên hệ mục tiêu quyết định.
2. **SLI và SLO khác SLA ở điểm nào?** SLI là biến đo, SLO là mục tiêu nội bộ, SLA là cam kết dịch vụ theo hợp đồng.
3. **Tại sao KPI phải có mẫu số?** Để biết điều kiện đo, asset đủ điều kiện và đánh giá liệu tỷ lệ có đại diện quần thể không.
4. **Mẫu số bằng 0 thì ghi gì?** N/A/NO_ELIGIBLE_ASSETS, không mặc định 100%.
5. **UNKNOWN có vào denominator của coverage không?** Có nếu asset eligible nhưng thiếu evidence; đồng thời báo quality gap.
6. **Image tag có phải artifact identity?** Không. Dùng OCI digest và timestamps cho tag history.
7. **Image index và platform manifest khác nhau như thế nào?** Index tham chiếu manifests cho platforms, mỗi object có digest riêng.
8. **Runtime imageID không trùng CI index digest có chắc bị tamper?** Không. Kiểm CRI format và OCI membership.
9. **Scan coverage khác scan freshness ra sao?** Một bên là có kết quả; bên kia là kết quả/DB còn đủ mới theo policy.
10. **Có scanner PASS chắc không có CVE?** Không; phụ thuộc DB, detector, vendor backport, SBOM coverage và thời điểm.
11. **SBOM_PRESENT có bằng VERIFIED_SBOM_COVERAGE?** Không. Phải verify subject, packages/scopes/platform.
12. **Signature presence khác trusted provenance thế nào?** Chữ ký hiện diện khác verifier xác minh signer/subject/builder/source theo trust policy.
13. **Vì sao nhiều scanners dễ đếm trùng?** Cùng CVE/package/digest có thể tạo nhiều records từ tools/DB snapshots.
14. **Một CVE ảnh hưởng một image có 500 Pods đếm sao?** Một unique CVE/image finding nhưng có thể 500 affected runtime instances.
15. **CISA KEV giúp gì?** Đưa tín hiệu known exploitation vào risk prioritization, không tự chứng minh exploit của workload.
16. **EPSS có phải forensic proof?** Không, là mô hình dự đoán xác suất khai thác.
17. **Fix available time khác patch complete time thế nào?** Vendor phát fix khác ứng dụng rebuild/deploy và runtime readback.
18. **Một patched image trong registry có nghĩa runtime patched?** Không; Pod/managed revision/task có thể còn old digest.
19. **Vendor backport có ảnh hưởng metric patch status không?** Có; dùng đúng distro package version/revision và advisory.
20. **CVE trong builder stage có nhất thiết runtime exposed?** Không. Có thể là build/supply-chain risk riêng, cần analysis.
21. **MTTA tính từ đâu đến đâu?** Từ alert/case receivedAt đến owner ack theo Metric Contract.
22. **MTTC phản ánh gì?** Time tới khi containment được thực hiện và verify, không chỉ ack.
23. **MTTR có một nghĩa thống nhất toàn ngành không?** Không; resolve/recover/repair/remediate phải định nghĩa start/end.
24. **MTTV khác patch build time ra sao?** MTTV đo từ change/deployment đến hiệu lực runtime được verify.
25. **Không biết attacker bắt đầu lúc nào thì tính MTTD được không?** Không chính xác; ghi UNKNOWN hoặc bound theo evidence.
26. **Mean và median MTTR khác nhau thế nào?** Mean nhạy outlier, median đại diện giá trị giữa; đều cần sample/definitions.
27. **Vì sao phải báo open-case age?** Tránh closed-only survivorship bias, thấy debt chưa giải quyết.
28. **Right-censored case là gì?** Case vẫn mở tới cutoff, chỉ biết duration đã kéo dài ít nhất tới đó.
29. **Business-hours clock có thay wall-clock không?** Có, nhưng chỉ theo policy công bố; không trộn khi so.
30. **Privileged container khác root UID thế nào?** Privileged mode tăng quyền host mạnh; root là process identity trong container, khác nhau.
31. **Có thể có privileged init container nhưng app không privileged?** Có; phải inventory mọi container kinds và historical state.
32. **Tại sao Pod-level và container-level privilege rates khác nhau?** Một Pod có nhiều containers; tỷ lệ đếm theo object khác.
33. **HostPath socket readOnly có xóa risk không?** Không. Daemon API quyền cao có thể vẫn được gọi.
34. **PSA warn restricted có enforce không?** Không, chỉ warn; kiểm enforce label và actual admission.
35. **RBAC role name có cho biết quyền không?** Không. Kiểm rules, bindings, ClusterRoleBindings, aggregated roles.
36. **ServiceAccount default luôn không có quyền?** Không; kiểm RBAC và workload identity.
37. **Một exception được tính là PASS không?** Không; risk accepted có time/scope/owner, report riêng.
38. **Collector bị mất quyền đọc namespace thì coverage có thể tăng giả không?** Có; denominator bị thu hẹp, cần independent inventory check.
39. **Runtime alert enrichment cần gì?** Cluster/Pod UID/full container ID/lifetime/imageID/owner và event time khi hỗ trợ.
40. **Khi nào đóng remediation là PATCHED_VERIFIED?** Khi new fixed artifact/trust và tất cả affected active scope có runtime readback đáp ứng policy, với gaps/impact/exceptions được quản trị.
41. **Vì sao cần historical snapshots cho Jobs?** Job/Pod có thể bị GC trước khi alert tới, nhưng historical impact tồn tại.
42. **Dashboard nào hữu ích cho lãnh đạo?** Tier-1 risk, overdue verified issues, exception debt, source quality, patch/containment lag và accountable owners.
43. **Làm gì khi scanner-vendor status mâu thuẫn?** Review distro/release/package build/advisory, confidence và report CONFLICT; không global suppress.
44. **Khi một metric đột ngột “xanh hơn”, hỏi gì trước?** Source health, scope/denominator, freshness, query version và missing assets.
45. **Mục tiêu cuối của governance metrics là gì?** Ưu tiên, phê duyệt và kiểm chứng biện pháp giảm rủi ro thật bằng bằng chứng tái kiểm được.

### 43.1. Ba câu phản biện mở rộng

**Câu A.** Scan coverage theo unique image digests là 100%, nhưng một digest bị KEV exploit và chạy 5.000 Pods. Có thể kết luận “rủi ro image thấp”? **Không.** Coverage nói về khả năng quan sát, không nói vulnerability status; cần affected instance/service exposure và risk priority.

**Câu B.** Tool báo `privilegedPods=0`, nhưng không có quyền đọc namespace hệ thống. Số 0 có hợp lệ? **Chỉ đúng với scope đã quan sát**, không phải toàn fleet; báo UNKNOWN và source coverage gap. Xin dữ liệu qua người có quyền, không tự tăng quyền.

**Câu C.** Phát hiện CVE lúc 08:00, có fix lúc 09:00, CI rebuild 10:00, app rollout 10:30 và full runtime readback 11:30. Nếu metric contract là `fixAvailable→verifiedRuntime` thì duration bằng bao nhiêu? **2 giờ 30 phút.** Không dùng CI 10:00 để rút ngắn.

## 44. Tài liệu tham khảo chính thức và nguồn bổ trợ

> Tài liệu dưới đây là các điểm tra cứu để xây dựng chương trình đo lường, không phải nguồn xác nhận **một KPI hoặc CVE tại thời điểm hiện tại**. Với production, phải kiểm lại phiên bản/đường dẫn/cấu hình và quyền truy cập của sản phẩm thực. Không diễn giải hướng dẫn chung thành chứng nhận tuân thủ.

### 44.1. Kubernetes, container/OCI và chính sách Pod

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image tags/digests và pull policies.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, container statuses và lifecycle.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted theo Kubernetes/OS version.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce/audit/warn, versions và exceptions.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Pod/container permissions, seccomp/capabilities.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/Bindings/ClusterRoles và quyền thực.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload API identities và tokens.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Traffic policy và CNI enforcement.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit events/logs, retention và payload considerations.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet/CRI and runtime image metadata.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Index, manifest, config và platform descriptors.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry content-addressed APIs.

### 44.2. Scanning, SBOM, signing, provenance và risk signals

- [SLSA Framework](https://slsa.dev/) — Software supply-chain provenance.
- [in-toto Attestation](https://github.com/in-toto/attestation) — Attestation subjects/predicates.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Image/artifact signing và verification.
- [SPDX](https://spdx.dev/) — SBOM standard và component identity.
- [CycloneDX](https://cyclonedx.org/) — SBOM/component descriptions.
- [OSV](https://osv.dev/) — Package ecosystem vulnerability database.
- [GitHub Advisory Database](https://github.com/advisories) — GHSA và language dependencies.
- [NVD](https://nvd.nist.gov/vuln) — CVE/CVSS enrichment, không phải nguồn fixed build duy nhất.
- [CISA Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — Known-exploited CVE catalog.
- [FIRST EPSS](https://www.first.org/epss/) — Dự đoán khả năng khai thác, không phải forensic proof.
- [Debian Security Tracker](https://security-tracker.debian.org/tracker/) — Debian package/release fixes.
- [Ubuntu Security Notices](https://ubuntu.com/security/notices) — Ubuntu package/release advisories.
- [Red Hat CVE Database](https://access.redhat.com/security/cve/) — Product-specific CVE status/errata.
- [Alpine SecDB](https://secdb.alpinelinux.org/) — Alpine branch package vulnerability data.
- [Amazon Linux Security](https://alas.aws.amazon.com/) — ALAS advisories cho Amazon Linux.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.

### 44.3. Telemetry, indicators và incident response

- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/) — Metrics names, labels và identity/cardi­nality considerations.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — PromQL semantics với query windows.
- [kube-state-metrics](https://github.com/kubernetes/kube-state-metrics) — Kubernetes API object state metrics và release-specific schemas.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — Resource/process/container/Kubernetes attributes tùy version.
- [Falco Documentation](https://falco.org/docs/) — Runtime detection rules, events và sensor constraints.
- [Tetragon Documentation](https://tetragon.io/docs/) — eBPF-based runtime observability.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response lifecycle.
- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — Platform configuration baselines khi đối chiếu hardening.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Kubernetes defense in depth.

**Lưu ý về Prometheus:** số lượng nhãn theo Pod UID/container ID/CVE/image digest có thể tạo **high cardinality** và ảnh hưởng hệ thống metrics. Có thể giữ aggregated KPIs trong time-series backend, còn raw unique identity/drill-down trong database/warehouse có quyền thích hợp. Không tùy tiện biến mọi event/Pod UID thành label dài hạn không có retention policy.

## 45. Bài tập tổng hợp và kết luận

### 45.1. Bối cảnh capstone

Tổ chức vận hành hai Kubernetes clusters, một trên Linux/containerd và một cluster managed có runtime hạn chế quyền đọc node. Có 12 business services, 3 base image families và một vài CronJobs. App teams sử dụng cả immutable digests và tags mutable. Security vừa phát hiện vendor advisory cho base package và một privileged monitoring agent có exception sắp hết hạn. SOC báo thời gian xử lý giảm, nhưng một sensor node pool có dấu hiệu mất events.

**Yêu cầu:** học viên sử dụng **dữ liệu offline của các lab hoặc metadata Kubernetes chỉ đọc được cấp phép** để tạo một “Security Governance Review” có thể audit. Không cần tạo bất kỳ production resource nào.

### 45.2. Báo cáo tối thiểu gồm bốn view

**View 1 — Image security:** active unique digests vs container instances, scanned fresh, SBOM subject verified, trusted provenance, base EOL, unknown/unapproved, affected images/services, multi-arch caveat.

**View 2 — Patch/remediation:** vendor advisory/fix availability, CI rebuild, patch candidate subject digest, actual runtime imageIDs, old ReplicaSets/CronJobs/revisions, risk-tier deadline, verified resolution time, open overdue.

**View 3 — Privilege/policy:** privileged container/Pod exposure, hostPath/runtime socket, capabilities, PSA enforce vs warn/audit, RBAC/ServiceAccount/cloud IAM, approved exceptions/expiry và phần chưa có evidence.

**View 4 — Response/measurement quality:** MTTD/MTTA/MTTC/verified MTTR/MTTV with clock definition, closed cohort + open age, sensor health, enrichment coverage, ingestion delay, missing namespace/managed visibility và data quality tickets.

### 45.3. Mẫu record nộp

```text
REVIEW_ID: ...
Environment/clusters/accounts in scope: ...
Cutoff UTC / snapshot versus rolling window: ...
Metric contract IDs/versions, numerator and denominator rules: ...
Image identity units and OCI index/manifest mapping: ...
Source systems, collection timestamps, tool/DB versions: ...
Data coverage/freshness/confidence: ...
Scan/SBOM/provenance/approved artifact KPIs: ...
Affected CVE/image instance/service KPIs and risk tiers: ...
Base/patch availability and runtime adoption timeline: ...
Privileged/hostPath/SA/RBAC/PSA/exception KPIs: ...
Detection/acknowledgment/containment/resolution clocks: ...
Completed-case statistics and open backlog age: ...
UNKNOWN/N/A/STALE/EXCEPTION/CONFLICT counts: ...
Top business risks and evidence references: ...
Decision/owner/change approval/target and review cadence: ...
Retest after remediation, new effective imageIDs/policy state: ...
Reviewer and signed-off residual risks: ...
```

### 45.4. Rubric học thuật

| Tiêu chí | Trọng số gợi ý | Điều kiện đạt |
|---|---:|---|
| Định nghĩa đo đúng | 20% | Mẫu số/tử số/đơn vị/timestamp/version rõ |
| Image & risk identity | 15% | OCI digest/SBOM/signing/scan/affected exposure đúng |
| Patch time & closure | 15% | Tách clocks, open cases và runtime verification |
| Privilege & Kubernetes policy | 15% | Multi-container, host exposure, RBAC, exceptions |
| Data quality và false-green detection | 15% | Unknowns/stale/denominator gaps minh bạch |
| Action/ownership | 10% | Đề xuất sửa/owner/risks/approval phù hợp |
| Evidence và safety | 10% | Tái kiểm được, không tác động production/lộ dữ liệu |

Trọng số chỉ là **rubric học tập**, không phải security score “chuẩn” do NIST/CIS/Kubernetes ban hành. Chấm theo **mức độ chính xác, minh bạch và khả năng dùng để quyết định**, không thưởng cho số đẹp.

### 45.5. Câu hỏi kết luận của người đánh giá

- Có bao nhiêu active instances dùng artifact **đã verify** so với chỉ dùng một tag?
- Một scanner report mới có DB cũ được tính fresh không?
- Một image multiarch signed nhưng manifest arm64 unknown có thể được gắn toàn fleet PASS không?
- Critical CVE đã có fix nhưng CronJob template còn digest cũ, patch ticket có thể close chưa?
- Một privileged DaemonSet có exception đã hết hạn, nó thuộc pass hay debt?
- Một MTTR mean tốt nhưng open HIGH cases rất cũ có thể báo on-time remediation tốt không?
- Một collector mất namespace khiến scan coverage 100% trên observed records, có thể báo toàn fleet 100% không?
- Một service chạy Windows có thể bị đánh Linux seccomp FAIL như nhau không?
- Có nguồn thời gian nào chứng minh “detection→containment” và “detection→patched” riêng không?
- Dashboard này có giúp team **thay đổi hành động đúng** trong kỳ tiếp theo không?

### 45.6. Kết luận cốt lõi

**Một chương trình quản trị bảo mật container trưởng thành không cố tạo ra chỉ số thật xanh; nó tạo ra chỉ số đủ chính xác để giảm rủi ro.** Một phép đo chỉ đáng tin khi xác định được **đúng tài sản, đúng đơn vị, đúng thời điểm, đúng bằng chứng, đúng trạng thái chưa biết và đúng người chịu trách nhiệm**.

- **Image:** xem artifact thực bằng digest và source/provenance, không nhầm tag với content.
- **Bản vá:** theo từ vendor fix đến new signed artifact **và runtime verified**, không đóng ticket khi mới có image trong registry.
- **Đặc quyền:** đo mọi container kinds, host/API/IAM exposures và exceptions theo phạm vi, không chỉ một flag.
- **Thời gian xử lý:** tách detection, acknowledgment, triage, containment và verified remediation; báo cả closed cohorts lẫn open aging.
- **Data quality:** giữ UNKNOWN, stale và sensor blind spots hiển thị để tránh quyết định sai từ một dashboard “xanh”.

**Ghi nhớ:** *Không có tử số đúng khi mẫu số sai; không có “đã vá” nếu runtime chưa được kiểm chứng; không có MTTR đáng tin nếu bỏ qua ca chưa đóng; và không có quản trị rủi ro tốt nếu exception và vùng không quan sát được biến mất khỏi dashboard.* Đây là nền tảng để kết nối image scanning, SBOM, registry, Linux privileges, Kubernetes policies, secrets, runtime monitoring và incident response trong **DEVSECOPS_CONTAINER_SECURITY**.











