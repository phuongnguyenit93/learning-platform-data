# Đánh giá lỗ hổng trong bối cảnh triển khai thực tế

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Kiểm chứng bảo mật  
> **Bài học:** Đánh giá lỗ hổng trong bối cảnh triển khai thực tế  
> **Phạm vi:** Ứng dụng, image và dependencies, OCI/SBOM, node Linux, Docker/Kubernetes, danh tính, đường mạng, dữ liệu, mức độ khai thác, kiểm chứng biện pháp giảm thiểu, remediation và kiểm tra sau triển khai.
>
> **Luận điểm chính:** Một CVE hiện diện trong một package không tự chứng minh rằng workload sản xuất có thể bị khai thác. Ngược lại, một điểm CVSS không cao không đồng nghĩa rủi ro thấp khi đường tấn công thực tế đã mở, identity quá rộng hoặc lỗ hổng đang bị khai thác. Đánh giá đúng phải gắn **phát hiện → artifact đang chạy → điều kiện khai thác → bề mặt tiếp xúc → tài sản và blast radius → quyết định → bằng chứng xác minh sau sửa**.

## 1. Mục tiêu học tập, tình huống đầu vào và nguyên tắc an toàn

### 1.1. Ngữ cảnh của bài

Trong chương **Kiểm chứng bảo mật** của module **DEVSECOPS_CONTAINER_SECURITY**, học viên kết nối kiến thức về thiết kế image, SBOM, vulnerability scanning, registry và image signing, Linux capabilities/seccomp, Pod Security, Kubernetes RBAC/NetworkPolicy, runtime monitoring và incident response để **đánh giá mức độ rủi ro trong môi trường đang triển khai thật**. Đây không chỉ là bài hướng dẫn chạy scanner; mục đích là xây được một hồ sơ quyết định mà Security, Platform, Developer và chủ sở hữu dịch vụ có thể cùng kiểm chứng.

Một scanner trả về danh sách CVE cho artifact. Người đánh giá phải xác định artifact đó có thực sự được dùng, nằm ở **build stage** hay runtime, package/binary có được gọi hay không, version/distro/architecture có khớp hay không, attacker đến được vulnerable code path bằng cách nào, Pod có quyền gì và tài sản bị ảnh hưởng ở mức nào.

### 1.2. Sau khi học, bạn có thể

1. Phân biệt **vulnerability**, **exposure**, **exploitability**, **impact**, **risk**, **compromise evidence** và **scanner finding**.
2. Xác định chính xác OCI image digest, platform-specific image, SBOM/package, workload controller/Pod, node và bản release đang chạy.
3. Đọc CVSS v3.1/v4.0 với giới hạn của điểm số; kết hợp EPSS, CISA KEV, advisory, VEX và threat intelligence có ngày tháng.
4. Điều tra khả năng tiếp cận vulnerable component theo **network reachability, authorization, configuration, runtime paths, inputs và process identity**.
5. Đánh giá ảnh hưởng của Pod securityContext, capabilities, hostPath, rootless, seccomp, AppArmor/SELinux, NetworkPolicy, ServiceAccount và cloud IAM.
6. Biết vì sao container chia sẻ host kernel, multi-arch image index/child manifests, node versions và guest VMs có thể làm thay đổi threat boundary.
7. Xây **risk register** và triage priority có tiêu chí nhất quán, rõ evidence và uncertainty.
8. Phân biệt fix thực sự, version backport của distribution, mitigation tạm thời, chấp nhận rủi ro có hạn và false positive.
9. Kiểm remediation theo chuỗi **source → build → scan → sign/attest → registry → deploy digest → runtime state**.
10. Thực hành tám lab an toàn: inventory, prioritization, exploit path, Kubernetes boundary, network, VEX, remediation và tabletop end-to-end.
11. Chứng minh negative tests vẫn chặn attack path và positive tests vẫn giữ business functionality.
12. Viết báo cáo có thể tái tạo mà không làm lộ Secrets, PII hoặc phát tán exploit.

### 1.3. Ba tình huống sẽ theo suốt bài

| Tình huống | Finding | Triển khai giả định | Câu hỏi cần trả lời |
|---|---|---|---|
| **A — Web API** | Library parser có CVE mức cao | Internet-facing Deployment, nhận input trực tiếp, chạy non-root | Payload do attacker kiểm soát có tới vulnerable parser không? |
| **B — Report worker** | Package có CVE nghiêm trọng | Image chứa package nhưng Job chạy offline, không nhận input ngoài | Package nằm ở runtime hay chỉ build stage? Có execution path không? |
| **C — Cluster agent** | Kernel/privileged-access weakness | DaemonSet có quyền node và host mount để giám sát | Host/node/other Pods bị ảnh hưởng ra sao, và phải patch ở lớp nào? |

Một CVE hoặc điểm CVSS không đủ để chọn thứ tự xử lý giữa A, B và C. Cần hoàn thiện bức tranh triển khai.

### 1.4. Ranh giới thực hành an toàn

Các lab mặc định dùng **artifact giả, manifests không thể deploy nguyên văn, bảng vulnerability intelligence giả lập và lệnh đọc metadata trong sandbox đã được phê duyệt**. Không:

- Tải hoặc chạy exploit, proof-of-concept tấn công, payload RCE, malware hay crypto miner.
- Thử privilege escalation/kernel escape trên node/Pod production.
- Thử port scanning, SSRF vào metadata service hoặc truy cập namespace/tenant khác.
- Áp dụng privileged Pod, hostPath, `hostNetwork` hoặc `kubectl debug node` để “xác minh lỗ hổng”.
- Dump Secrets, tokens, private keys, environment variables hay customer data.
- Thay đổi production image tags, xoá Pods, sửa admission/security policy hoặc tắt scanner.
- Dùng `--dry-run=client` làm bằng chứng rằng admission policy của API server đã enforce.

Các địa chỉ `example.invalid` và dải TEST-NET (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`) trong ví dụ chỉ phục vụ tài liệu. Dấu `<PLACEHOLDER>` phải được thay bằng giá trị được tổ chức phê duyệt trước khi triển khai trong lab thực.

## 2. Khái niệm: finding không đồng nghĩa rủi ro thực tế

### 2.1. Sáu lớp cần tách

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| **Weakness / CWE** | Kiểu sai sót thiết kế/cài đặt có thể tạo lỗ hổng | Thiếu kiểm soát đầu vào, unsafe deserialization |
| **Vulnerability / CVE** | Lỗ hổng cụ thể được mô tả/định danh | CVE liên quan một package/version/config |
| **Finding** | Kết quả của một công cụ/phương pháp tại thời điểm quan sát | Scanner báo package version có CVE |
| **Exposure** | Attacker có đường tiếp cận điều kiện liên quan | API public chấp nhận data tới parser |
| **Exploitability in context** | Điều kiện thực tế cho hành vi khai thác có được thỏa mãn không | Code path enabled, auth bypassable, vulnerable feature active |
| **Impact / risk** | Hậu quả và khả năng xảy ra đối với tài sản tổ chức | Đọc dữ liệu khách hàng, chiếm node, dừng dịch vụ |

**Bằng chứng đang bị khai thác** là một cấp thông tin khác: log/timeline/process/audit cho thấy hành động đáng ngờ hoặc confirmed compromise. Nó không tự xuất hiện chỉ vì CVE được scanner tìm thấy.

### 2.2. Ví dụ cùng CVE, khác mức rủi ro

Cùng package `parser-lib` có thể được cài:

- Trong một public API có code path xử lý uploaded files do người ngoài kiểm soát; ảnh hưởng nghiêm trọng nếu bị RCE.
- Trong một internal worker chỉ nhận message được ký từ queue riêng; attack path khó hơn nhưng không phải bằng 0.
- Trong một build-stage image không tồn tại trong final runtime image; scanner quét source repository hoặc builder có thể báo finding nhưng không ảnh hưởng trực tiếp Pod runtime.
- Trong một final image được cài nhưng không được gọi; cần bằng chứng reachability, không nên tuyên bố vô điều kiện rằng “unaffected”.

Một package không được dùng tại runtime vẫn có thể rủi ro tại **build-time CI**, ví dụ build script hoặc package manager thực thi code với quyền push/sign; đừng gạch finding khỏi tất cả môi trường chỉ vì nó vắng trong final image.

### 2.3. Công thức tư duy, không phải xác suất chính xác

```text
Risk in deployment context ≈
  Threat activity and attacker access
  × Preconditions and exploitability
  × Asset impact and blast radius
  × Control effectiveness and uncertainty
```

Đây là **khung tư duy**, không phải công thức định lượng có thể nhân trực tiếp điểm CVSS × EPSS × số Pods. Để ưu tiên kỹ thuật, dùng gates và evidence rõ; nếu tổ chức xây risk score riêng, phải công bố calibration, weights, version, validation và giới hạn.

### 2.4. Sơ đồ tổng quát

```mermaid
flowchart TD
    F["Scanner reports finding"] --> I["Verify component, version, OS, architecture, digest"]
    I --> R{"Artifact actually deployed/used?"}
    R -->|"Unknown"| G["Inventory and telemetry gap; assign owner"]
    R -->|"No in runtime"| B["Evaluate build-time and other environments separately"]
    R -->|"Yes"| E["Threat activity + reachability + preconditions"]
    E --> A["Authorization, network, feature flags, execution paths"]
    A --> P["Pod/node/IAM permissions and blast radius"]
    P --> C["Controls, KEV/EPSS/CVSS, data impact and uncertainty"]
    C --> D["Patch, mitigate, accept with expiry, or investigate"]
    D --> V["Rebuild, redeploy, read back actual digest and retest"]
```

## 3. Bắt đầu từ hệ thống đang chạy, không chỉ danh sách scanner

### 3.1. Bản đồ tài sản tối thiểu

Một đánh giá nên biết:

- **Dịch vụ:** tên, owner, environment, SLO, business criticality và data classification.
- **Artifact:** OCI repository, exact image index/manifest digest, platform, source commit, signed build provenance.
- **Runtime:** Deployment/StatefulSet/DaemonSet/Job/CronJob/Pod, namespace, Pod UID, container ID và node.
- **Phần mềm:** OS/distro và package manager, libraries, language dependencies, binaries, kernel/driver.
- **Security context:** UID/GID, capabilities, seccomp, AppArmor/SELinux, `privileged`, host namespace/mounts.
- **Identity:** ServiceAccount/RBAC/cloud role, Secrets/KMS, credential scopes.
- **Networking:** ingress/service/port, NetworkPolicy, mesh/egress, cloud firewall, API auth.
- **Data:** volumes, databases, object storage, queues, external APIs.
- **Controls:** WAF/validation, feature flags, rate limits, logging, admission và runtime EDR.
- **Dates:** scan DB version/time, image build/deploy time, CVE disclosure/update, exception expiry.

### 3.2. Asset graph

```mermaid
flowchart LR
    SRC["Source commit + CI builder"] --> IMG["OCI image digest"]
    IMG --> SBOM["SBOM + scan + attestations"]
    IMG --> DEP["Kubernetes Deployment"]
    DEP --> POD["Pod UID/container ID"]
    POD --> NODE["Linux node / CRI / host kernel"]
    POD --> SA["ServiceAccount + cloud principal"]
    POD --> NET["Ingress / east-west / egress paths"]
    POD --> DATA["Secrets, PVC, database, object storage"]
    NET --> ATT["Potential attacker entry"]
    ATT --> IMPACT["Exploit preconditions + blast radius"]
    SA --> IMPACT
    DATA --> IMPACT
    NODE --> IMPACT
```

**Quan trọng:** đừng suy rằng mọi image trong registry đang chạy, mọi container trong Deployment đang Ready hay mọi Pod đang dùng cùng image chỉ nhờ một tag. Cần exact digest và runtime evidence.

### 3.3. Thời điểm snapshot

“Đang chạy phiên bản nào?” phụ thuộc lúc hỏi. ReplicaSet có thể đang rollout; Pods mới và cũ cùng tồn tại, node có architecture khác; init/ephemeral containers có images riêng. Giữ timestamp UTC của snapshot và workload readiness/rollout state. Một remediation PR merge chưa phải production remediation.

## 4. Xác định vulnerability source và chất lượng dữ liệu

### 4.1. Các loại nguồn

- **Vendor advisory:** phạm vi affected/fixed versions, điều kiện cấu hình, bản backport.
- **NVD/CVE records:** ID, descriptions, references, CVSS vector theo nguồn.
- **OS/distro security trackers:** package release epoch/revision, backport patches, platform scope.
- **Language ecosystem advisories:** npm, PyPI, Maven, Go, Rust, NuGet, GitHub/OSV records.
- **SBOM/scan results:** mapping component/package/version tới vulnerability DB.
- **CISA Known Exploited Vulnerabilities (KEV):** danh mục lỗ hổng được biết đang bị khai thác, có metadata thời điểm.
- **FIRST EPSS:** ước lượng xác suất khai thác trong khoảng dự báo và percentile, cần ngày score.
- **VEX:** tuyên bố về tình trạng ảnh hưởng của **artifact cụ thể**, cần trust/justification.
- **SOC/internal telemetry:** incidents, observed attempts, target attractiveness, exploit availability.
- **Cloud/runtime vendor advisories:** node kernel, CRI, VMM, managed control-plane và hardware.

### 4.2. Kiểm cùng ID nhưng nhiều scoring sources

Một CVE có thể có nhiều điểm CVSS/vector từ vendor hoặc NVD, bị cập nhật theo thời gian, và mô tả affected versions thay đổi. Ghi rõ **nguồn, ngày lấy dữ liệu, phiên bản vector/score, affected range và confidence**, không chỉ một ô “Critical”.

### 4.3. False positives từ version matching

Scanner có thể so version upstream với distro package đã backport fix mà vẫn giữ upstream version cũ. Ví dụ package `openssl` với distro revision chứa patch upstream, hoặc package trong Alpine/Debian/RHEL có advisory status khác nhau. Khi đánh giá:

1. Đọc distro ID/version và package manager metadata.
2. So **full package version gồm epoch/release/revision**, không chỉ `libssl 3.x`.
3. Tra vendor advisory fixed revision cho đúng distro release/arch.
4. Kiểm installed package và binary thực.
5. Ghi scanner DB version và known detection limitations.
6. Chỉ đánh dấu fixed/not_affected khi có bằng chứng hợp lệ.

### 4.4. Một CVE có thể không liên quan sản phẩm đang chạy

OS kernel CVE ở host **không** được xử lý bằng cách chỉ rebuild application container; ngược lại một library userland CVE trong container không tự được sửa bằng host kernel upgrade. Phân loại owner remediation đúng tầng.

## 5. SBOM, digest và xác nhận package thực sự tồn tại

### 5.1. SBOM làm được gì?

Software Bill of Materials cho biết các components/packages và mối quan hệ trong một artifact, tùy format (SPDX, CycloneDX) và tooling. Nó không tự chứng minh rằng mọi component có thể được khai thác, artifact đã deploy, nguồn package đáng tin hoặc tất cả vulnerabilities đã được phát hiện.

### 5.2. Match theo identity thực

Cần ghi:

```text
Artifact:
  registry.example.invalid/apps/payments@sha256:<APPROVED_DIGEST>
  OCI index digest vs child manifest digest:
  platform: linux/amd64 or linux/arm64
  source commit: <COMMIT_SHA>
  release approval: <RELEASE_ID>

Component:
  package URL (purl) / distro package ID:
  name/version/epoch/release:
  OS/distro and architecture:
  direct/transitive and build/runtime scope:
  evidence: SBOM file or installed package inventory

Vulnerability:
  ID and advisory source:
  affected range:
  fixed revision:
  scanned_at / DB version:
  matching confidence:
```

### 5.3. Build-time, final-image và runtime khác nhau

| Kịch bản | Kết luận nên đưa ra |
|---|---|
| Dependency chỉ có ở intermediate build stage | Không tự ảnh hưởng final runtime; đánh giá CI/build context riêng |
| Dependency được cài trong final image nhưng không dùng | Present; cần reachability/attack surface analysis |
| Dependency được load khi process xử lý input | Present + reachable condition cần xác minh |
| Final image có scanner result nhưng runtime đang dùng digest khác | Mismatch; chưa chứng minh production remediation |
| Scanner thiếu distro metadata | Accuracy gap; không tự gắn FALSE POSITIVE |
| App tải executable khi runtime | SBOM build-time có thể thiếu; cần runtime inventory/update policy |
| Container image multistage copy binary động | Scanner cần phát hiện dependencies/libraries trong binary |
| Init/sidecar có image riêng | Quét/đánh giá từng image; main image PASS không bao tất cả |

### 5.4. Đừng tin tag mutable

`repo:release` có thể đổi. Nếu scan tag lúc 09:00 rồi deploy tag lúc 10:00, manifest được resolve có thể khác. Dùng exact approved digest, kiểm destination digest sau promotion và đối chiếu runtime imageID/platform.

### 5.5. Vùng mù của SBOM

- Statically linked/vendored libraries không được nhận dạng đầy đủ.
- Binaries tải từ Internet lúc startup.
- Plugin động, `pip install` hoặc `npm install` lúc runtime.
- Firmware/GPU drivers, host kernel, CRI/CNI và cloud managed components.
- Transitive/optional dependencies, unpacked assets.
- SBOM có thể thiếu source/subject provenance hoặc đã stale.

Kết luận “không thấy CVE” chỉ có ý nghĩa khi **coverage và scope** được ghi rõ.

## 6. CVSS: mô tả mức nghiêm trọng kỹ thuật, không thay deployment risk

### 6.1. CVSS v3.1 — nhóm tiêu chí

CVSS v3.1 Base sử dụng các yếu tố như Attack Vector, Attack Complexity, Privileges Required, User Interaction, Scope, Confidentiality, Integrity và Availability impacts. Temporal/Environmental metrics có thể thêm thông tin theo bối cảnh và maturity/remediation/report confidence. Điểm là **severity của vulnerability theo vector**, không phải xác suất chính xác một workload cụ thể sẽ bị compromise.

### 6.2. CVSS v4.0 — cập nhật cách mô hình hóa

CVSS v4.0 phân biệt Base, Threat và Environmental, với các metric như Attack Requirements và impacts lên vulnerable system/subsequent systems, cùng các supplemental metrics tùy trường hợp. Không trực tiếp so điểm v3.1 và v4.0 như cùng thang đo/thuật toán mà bỏ qua vector/version. Khi ghi điểm, lưu đầy đủ `CVSS:4.0/...` hoặc `CVSS:3.1/...` và nguồn.

### 6.3. Base severity khác environmental context

Ví dụ một vulnerability có vector yêu cầu network attack nhưng service:
- Được public qua Ingress, không authentication, nhận input attacker-controlled.
- Chỉ chạy trong một Job nội bộ không có ingress, đọc signed artifacts.
- Có `NetworkPolicy` deny ingress nhưng ServiceAccount đủ quyền đọc Secrets qua API.
- Có feature flag tắt vulnerable path nhưng flag có thể bật lại.

Các tình huống có risk khác dù Base CVSS bằng nhau. Tuy vậy, chặn ingress không tự làm rủi ro bằng 0; còn egress, credential compromise, developer/admin access và tainted inputs từ queue/storage.

### 6.4. Những điều không nên làm

- Không dùng mỗi “CVSS >= 9.0” làm quy tắc patch duy nhất.
- Không diễn giải CVSS 9.8 = 98% xác suất khai thác.
- Không giả định CVSS v4.0 8.0 nghiêm trọng hơn v3.1 7.5 theo phép so số đơn thuần.
- Không “giảm điểm” khi chưa xác minh compensating control thực sự enforce.
- Không bỏ impact data/tenant nếu attacker có low-privileged entry nhưng cloud IAM quá rộng.
- Không gộp nhiều CVE cùng package thành một threat nếu preconditions khác nhau.

### 6.5. Bảng đọc một vulnerability

| Trường | Câu hỏi |
|---|---|
| CVSS source/version/vector | Ai chấm và dùng phiên bản nào? |
| AV/PR/UI/requirements | Attacker cần khả năng ban đầu nào? |
| Affected package version | Distro revision có backport không? |
| Vulnerable component location | Build stage, final image, host hay runtime download? |
| Exploitable feature | Tính năng/code path có enabled không? |
| Environment impact | Service/data/tenant/host nào bị ảnh hưởng? |
| Threat activity | Có KEV, EPSS, reports/observations mới không? |
| Compensating controls | Enforcement evidence và negative tests nào? |
| Residual uncertainty | Cần thêm telemetry/test/advisory nào? |

## 7. EPSS, KEV và exploit intelligence: bổ sung nhưng không thay CVSS

### 7.1. EPSS là gì?

FIRST EPSS cung cấp mô hình xác suất khai thác vulnerability trong khoảng dự báo của hệ thống EPSS (thường được mô tả là 30 ngày) dựa trên quan sát/feature dữ liệu. EPSS score/percentile thay đổi theo ngày, không là độ nghiêm trọng hậu quả và không bảo đảm môi trường của bạn là mục tiêu. Khi sử dụng, ghi **ngày, score, percentile, phiên bản dữ liệu** nếu có.

### 7.2. KEV là gì?

CISA KEV liệt kê những CVE có bằng chứng đang được khai thác theo tiêu chí danh mục. Nếu một vulnerability có trong KEV, đó là tín hiệu rất quan trọng cho ưu tiên/threat activity, đặc biệt nếu package affected đang deploy và preconditions có thể được thỏa mãn. Nhưng **không nằm trong KEV** không chứng minh chưa từng bị khai thác, và KEV listing không tự chứng minh workload cụ thể đã bị tấn công.

### 7.3. Exploit maturity và public PoC

Public advisory hoặc PoC có thể khiến khả năng bị khai thác tăng, nhưng quality khác nhau và một PoC có thể không phù hợp architecture/configuration. Trong bài học này chỉ **đọc metadata và advisory ở mức phòng thủ**, không tải/chạy exploit để xác minh.

### 7.4. Ma trận tín hiệu để triage

| CVE scenario | CVSS | EPSS/KEV | Context | Hành động định hướng |
|---|---|---|---|---|
| CVE-A | Cao | KEV listed | Internet-facing feature reachable | Ưu tiên khẩn, review exploit/IR evidence |
| CVE-B | Rất cao | EPSS thấp, không KEV | Package chỉ ở build stage | Kiểm CI pipeline; không gọi runtime exposed |
| CVE-C | Trung bình | EPSS cao | Pod có broad cloud role, input path reachable | Có thể cao ưu tiên hơn B |
| CVE-D | Cao | Không rõ | VEX not_affected có evidence có hạn | Xác minh VEX/expiry/config; monitor |
| CVE-E | Thấp | KEV listed | Node privileged service liên quan | Escalate theo affected product & access path |

Các CVE-A…E và intelligence là **giả lập**; không suy ra số điểm/tình trạng KEV thực cho một CVE cụ thể.

### 7.5. Threat intelligence có tính thời gian

- Đọc advisory updated date, không chỉ published date.
- Lưu thời điểm EPSS snapshot và KEV catalog snapshot.
- Kiểm CVE đã bị reject/modified/merged chưa.
- Kiểm patch có thực sự available cho distro/version dùng không.
- Kiểm exploit campaign nhắm sản phẩm/config nào, không phóng đại applicability.
- Re-evaluate khi internet exposure hoặc attack preconditions thay đổi.

## 8. Reachability và preconditions: cây quyết định khai thác trong thực tế

### 8.1. “Reachable” có nhiều lớp

1. **Artifact reachability:** binary/package có trong image đang chạy?
2. **Code reachability:** vulnerable function có thể được thực thi?
3. **Input reachability:** attacker có thể cung cấp dữ liệu vào function đó?
4. **Network reachability:** attacker có route tới service/API?
5. **Authorization reachability:** identity có quyền gọi endpoint?
6. **Configuration reachability:** vulnerable feature/flag có enabled?
7. **Runtime reachability:** process/OS/arch/permissions có thỏa điều kiện?
8. **Impact reachability:** từ process bị chiếm có thể tới data/host/other tenant không?

### 8.2. Không nhầm “chưa chứng minh reachable” với “không reachable”

Static call graph hoặc SBOM không thấy function được gọi có thể bỏ qua dynamic dispatch, plugins, reflection, optional features và runtime code loading. Dynamic tracing ở một bộ test không bao phủ mọi request paths. Tuyên bố `not_affected` cần lý do và evidence phù hợp; nếu thiếu, ghi `under_investigation`.

### 8.3. Decision tree

```mermaid
flowchart TD
    CVE["CVE in scan"] --> PACKAGE{"Affected component and revision match?"}
    PACKAGE -->|"No, proven"| FP["Not affected for this artifact; document proof"]
    PACKAGE -->|"Unknown"| INVEST["Investigate package/distro/arch"]
    PACKAGE -->|"Yes"| DEP{"Deployed final artifact or impacted build host?"}
    DEP -->|"No"| TRACK["Record non-runtime scope; verify CI exposure"]
    DEP -->|"Yes"| PATH{"Vulnerable code + attacker inputs reachable?"}
    PATH -->|"Unknown"| INVEST
    PATH -->|"No, verified"| VEX["Document precise not_affected basis + expiry"]
    PATH -->|"Yes or credible"| ACCESS["Network/auth/config preconditions"]
    ACCESS --> IMPACT["Process, Pod, node, IAM/data blast radius"]
    IMPACT --> THREAT["CVSS + EPSS + KEV + observed attempts"]
    THREAT --> DECIDE["Patch/mitigate/contain with owner and SLA"]
    DECIDE --> VERIFY["Redeploy exact digest and regression tests"]
```

### 8.4. Ví dụ preconditions của API parser

Giả sử CVE giả lập ảnh hưởng `example-parser 2.4.x` **khi feature `enableLegacyDecode=true` xử lý input không tin cậy**.

- Có package trong image: **chưa đủ**.
- App thực chạy parser và bật legacy feature: tăng khả năng.
- Request upload từ Internet đi vào parser qua một endpoint không cần auth: attack path rõ hơn.
- NetworkPolicy deny ingress nhưng Ingress/Gateway vẫn route được qua proxy: phải kiểm path toàn tuyến, không chỉ Pod IP.
- Parser chạy trong non-root container với `capabilities.drop: ["ALL"]`: giảm post-exploitation privileges nhưng không loại RCE.
- Pod ServiceAccount có quyền `get secrets` và cloud role đọc nhiều buckets: blast radius lớn.
- Feature flag tắt ở production, đã xác nhận bằng config và negative test: có thể làm giảm exposure; vẫn phải patch theo risk policy.
- App không có parser trong final image, xác nhận artifact digest/platform: finding có thể là mismatch/false positive runtime, nhưng vẫn kiểm build stage.

### 8.5. Không test bằng exploit payload

Để kiểm feature path, dùng unit/integration tests với **input lành tính** nhằm chứng minh call path/config, request routing và authorization. Không tạo payload tái hiện RCE/SSRF/kernel memory corruption hoặc chạy PoC trên production. Nếu cần xác minh vendor-specific remediation, ưu tiên regression test được vendor phê duyệt trong isolated sandbox.

## 9. Phân tích đường gọi code: static, dynamic và VEX

### 9.1. Dấu hiệu package hiện diện

Một SBOM cho thấy `libxyz` có trong final image chứng minh **inventory evidence** nếu SBOM hợp lệ, nhưng không nói process hiện đang load thư viện. Với language runtimes, package có thể được:
- Bundled nhưng unused.
- Import/load tùy feature flag.
- Chỉ thực thi trong optional CLI subcommand.
- Gọi qua plugin/reflection/dynamic import.
- Gọi khi app nhận message từ queue chứ không qua HTTP.
- Nằm trong init, migration hoặc maintenance command.
- Được gọi bởi child process khác với main app.

Vì vậy reachability không chỉ là HTTP endpoint có mở hay không.

### 9.2. Các cấp chứng cứ reachability

| Bằng chứng | Điều hỗ trợ | Điều chưa chứng minh |
|---|---|---|
| Package inventory/purl/SBOM | Component tồn tại trong artifact | Code path executed |
| Dependency import/call graph | Một số đường gọi có thể tới vulnerable function | Dynamic paths/coverage đầy đủ |
| Runtime loaded module/process event | Binary/library được load ở một thời điểm | Attacker kiểm input của function |
| Safe integration test | Một path có thể kích hoạt code liên quan trong test | Mọi production paths đều như thế |
| Feature flag/config review | Vulnerable feature được bật/tắt theo config | Runtime config không drift |
| Ingress/Auth/NetworkPolicy review | Attacker path theo policy | Network enforcement thực |
| Service/data audit | Một identity có hành động thật | Payload đã khai thác CVE |
| Signed VEX statement | Nhà sản xuất tuyên bố status và lý do | Đúng nếu subject/version/config không match |

### 9.3. Bốn trạng thái VEX thường gặp

Trong nhiều workflow VEX (ví dụ CycloneDX hoặc CSAF VEX), trạng thái có thể tương đương:
- `affected` — artifact bị ảnh hưởng.
- `not_affected` — có căn cứ không bị ảnh hưởng, kèm justification.
- `fixed` — phiên bản/artifact đã được sửa.
- `under_investigation` — đang xác minh, chưa kết luận.

Cú pháp, taxonomy và justification chính xác thay đổi theo format/phiên bản, phải map đúng schema. `not_affected` không nên chỉ có một dòng “do not use library” thiếu proof, subject digest hoặc config assumptions.

### 9.4. VEX là claim có provenance

Mỗi VEX entry cần:
1. Exact CVE/identifier và advisory source.
2. Exact artifact/PURL/image digest hoặc product/version scope.
3. Trust identity của VEX author/publisher và signature nếu policy yêu cầu.
4. Status/justification/detail.
5. Evidence links (source code/config/runtime test).
6. Published/updated times, review date/expiry.
7. Điều kiện làm claim mất hiệu lực (feature enabled, code upgrade, image rebuild).

Nếu VEX thuộc digest A, không tự áp dụng cho digest B (dù có cùng tag). Nếu source author không được trust, xem VEX như tham khảo chứ không là tự động waiver.

### 9.5. Khi không thể xác minh reachability

Ghi rõ “affected package present, runtime reachability unknown”, phân công owner và ưu tiên theo exposure/KEV/impact. Không hạ severity hoặc defer vô thời hạn chỉ vì tool không dựng được call graph.

## 10. Những lỗ hổng ở tầng image, OS package và host kernel

### 10.1. Trục remediation bắt buộc

| Lớp có lỗ hổng | Vị trí code chạy | Cách sửa điển hình | Cần kiểm chứng |
|---|---|---|---|
| App/library trong final image | User-space container | Update dependency/rebuild image | PURL/version + runtime digest |
| OS userland package | User-space container | Cập nhật base/distro revision hoặc bỏ package | Distro advisory + package release |
| Build tool/dependency | CI builder, build stage | Harden/update build pipeline, ephemeral builder | CI provenance/permissions |
| Host Linux kernel | Shared host/node kernel | Node OS/kernel patch/reboot theo change | Node kernel version, workloads rescheduled |
| Container runtime/CRI | Node daemon/runtime | Patch containerd/CRI-O/runc theo vendor | Runtime version and node maintenance |
| CNI/CSI agent | Node/cluster privileged components | Update node agent/controller image/config | DaemonSet + policy + node coverage |
| Kubernetes API/control plane | Managed/self-hosted control plane | Platform/vendor fix/upgrade | Control-plane version, provider advisory |
| VM guest kernel | Guest VM/microVM | Update guest OS/kernel/image | Guest version, actual VM deployed |
| VMM/hypervisor/firmware | Host/provider plane | Vendor/provider patch | Host/firmware assurance, maintenance evidence |
| Registry/GitOps/CI tooling | Delivery/control plane | Patch service and restrict credentials | Audit/rollout, provenance and policy |

### 10.2. App image rebuild không patch host kernel

Một vulnerability yêu cầu host kernel capability/namespace exposure có thể tác động nhiều Pods dù các image userland đã sạch CVE. Ngược lại, reimage/reboot node không tự cập nhật vulnerable Java/Python/Go package trong application image. Đánh giá phải chỉ đúng **owner và deployment artifact** của patch.

### 10.3. Distroless/scratch không miễn nhiễm

Minimal images giảm package inventory và một số attack surfaces, nhưng application binary, statically linked libraries, TLS/crypto code và inherited host kernel vẫn có thể có vulnerabilities. Scanner có thể không thấy đủ vendored/static components; nên kết hợp build SBOM/source dependency scanning.

### 10.4. Host kernel preconditions

Một kernel CVE có thể liên quan subsystem được cấu hình/bật/tắt, capabilities, unprivileged user namespaces, kernel config, syscalls, eBPF, overlayfs hoặc particular hardware drivers. Không cần “thử khai thác” để kiểm; dùng kernel version, distro patch status, config baseline, available module/feature và vendor advisory. Khi unknown, chọn patch hoặc mitigating restriction theo risk.

### 10.5. Rootless/user namespace và quyền thực

User namespace/rootless có thể làm UID 0 trong container map sang host UID không đặc quyền; giảm một số hậu quả, nhưng không loại lỗ hổng kernel. `privileged`, host mounts, broad capabilities, runtime socket hoặc host networking làm thay đổi threat boundary. Luôn ghi **effective** privileges, không chỉ mong muốn trong YAML.

## 11. OCI image, multi-stage và multi-architecture

### 11.1. Một tag có thể trỏ tới image index

OCI image index có thể chứa child manifests riêng cho `linux/amd64`, `linux/arm64` hoặc variant. Child layers/packages khác nhau, nên:
- Một CVE có thể ảnh hưởng platform A nhưng không B.
- Distro packages và fixed revisions có thể khác theo architecture.
- A/B scan của index cần chứng minh **per-platform coverage**.
- Chữ ký/attestation của index không tự chứng minh mọi child đã được quét tương đương.
- Kubernetes node chọn platform tương ứng; actual runtime image identity có thể là manifest child/config/image index tùy CRI.

### 11.2. Ví dụ dữ liệu

```text
Requested OCI reference:
  registry.example.invalid/apps/checkout@sha256:<INDEX_DIGEST>

Index:
  linux/amd64 -> manifest <AMD64_DIGEST>
  linux/arm64 -> manifest <ARM64_DIGEST>

Scanner:
  amd64: libfoo 2.5.1, CVE-X affected
  arm64: libfoo 2.5.4-r1, distro advisory fixed

Actual Pods:
  Pod P1 on amd64 node => affected candidate
  Pod P2 on arm64 node => verify fixed revision
```

Chỉ một scan result `"checkout:stable"` là không đủ. Quét và giữ kết quả theo digest/platform/DB time, xác nhận node architecture và runtime exact artifact.

### 11.3. Multi-stage Dockerfile

```dockerfile
# Review-only: example.invalid image references are placeholders.
FROM registry.example.invalid/build/toolchain@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY . .
RUN ./scripts/build-approved-artifact.sh

FROM registry.example.invalid/runtime/base@sha256:<RUNTIME_DIGEST>
COPY --from=build /src/dist/app /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

Builder packages không tự hiện diện trong final image, nhưng builder có thể dùng registry credentials và CI secrets; đánh giá build-time risk riêng. `COPY --from=build` có thể mang binary linked libraries hoặc embedded packages sang final image. Manifest snippet chỉ minh họa, không build trực tiếp với placeholder.

### 11.4. Các kiểm tra cần có

- Source commit và builder provenance.
- Build platform/architecture và final manifest digest.
- SBOM của final images; builder SBOM/scan theo CI threat model.
- Runtime effective package inventory.
- Attestations subject đúng digest.
- Registry promotion không rewrite artifacts không được review.
- Runtime process/file inventory nếu app có dynamic downloads.
- Images của init, sidecar và ephemeral containers, không chỉ app.

## 12. Kubernetes workload hiện thực: PodSpec có thể khác template

### 12.1. Các layer trong deploy

Một chart hoặc Kustomize template chưa phải cấu hình thực:
1. Git manifest/source template.
2. Rendered chart/Kustomize/CI artifact.
3. API-server admission mutating/validating decisions.
4. Controller-created ReplicaSet/Pod.
5. Live PodSpec và Node scheduling.
6. Runtime CRI/imageID/process state.
7. External cloud IAM/network/storage enforcement.

Lỗ hổng chỉ được đánh giá trong deployment context khi các lớp quan trọng đã được đối chiếu.

### 12.2. Những trường cần kiểm trên Pod

| Trường | Ảnh hưởng risk |
|---|---|
| `spec.containers[].image` | Main artifact/version/digest |
| `spec.initContainers[].image` | Init và native sidecar executable exposure |
| `spec.ephemeralContainers[].image` | Debug image added via subresource UPDATE |
| `securityContext.runAsNonRoot`/UID | Privilege ở user-space |
| `allowPrivilegeEscalation` | NoNewPrivs behavior/exec privilege |
| `capabilities.add/drop` | Kernel operation privileges |
| `seccompProfile` | Syscall attack surface |
| `privileged`/hostPID/hostNetwork/hostIPC | Host boundary sharing |
| `volumes.hostPath`/volumeMounts | Host filesystem and credentials exposure |
| `serviceAccountName`/automount token | Kubernetes API authority |
| `imagePullSecrets` | Registry pull access, not artifact approval |
| `nodeName`/RuntimeClass | Node/kernel/sandbox placement |
| `resources`/limiting | Availability/blast-radius |
| `env/valueFrom` | Config/secret exposures, values must not be dumped |

### 12.3. Pod hardening minh họa để review

```yaml
# Review-only, not deployable with placeholder digest.
apiVersion: v1
kind: Pod
metadata:
  name: checkout-review
  namespace: security-lab
spec:
  serviceAccountName: checkout-runtime
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/apps/checkout@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 100m, memory: 128Mi}
        limits: {cpu: 500m, memory: 512Mi}
```

`automountServiceAccountToken:false` chỉ thích hợp nếu ứng dụng không cần Kubernetes API token; nếu app cần API, dùng riêng SA với tối thiểu permissions và token controls. `seccompProfile: RuntimeDefault` phụ thuộc runtime/node support; cần kiểm enforcement.

### 12.4. Admission và defaults có thể đổi kết quả

Admission webhook có thể inject sidecar, modify image, set defaults hoặc reject security fields. Pod Security Admission (PSA) Baseline/Restricted kiểm các Pod security controls nhưng **không xác minh** scanner/CVE/image provenance tự động. Image signing/admission và runtime policy là controls khác.

### 12.5. Lệnh read-only cơ bản

```bash
# Run ONLY in authorized sandbox context/namespace.
kubectl config current-context
kubectl -n security-lab get deploy checkout -o wide
kubectl -n security-lab get pods -l app=checkout -o wide
kubectl -n security-lab get pod <POD_NAME> -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n security-lab get pod <POD_NAME> -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl -n security-lab get pod <POD_NAME> -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
```

Không tự gọi `kubectl get secret -o yaml` để lấy credential; không chạy `kubectl exec`/`debug` hoặc sửa workload khi chưa có quyền và kế hoạch forensic. Nếu không có cluster lab, làm tabletop từ Pod manifest giả.

## 13. Privileges, isolation và blast radius của một vulnerability

### 13.1. Sau RCE, attacker có gì?

Một app-level RCE giả định cho phép code chạy với quyền process của container, **không tự đồng nghĩa host root hoặc cluster-admin**. Hậu quả phụ thuộc:
- UID/GID, Linux capabilities, seccomp/LSM.
- Filesystem/volumes writable, hostPath và runtime socket.
- ServiceAccount/cloud credentials được mount/cấp.
- Network/egress routes, metadata service.
- Secret env/volumes, KMS access, external storage.
- NetworkPolicy/mesh authorization và data service permissions.
- Cgroup limits, node co-residency và kernel vulnerabilities.

### 13.2. Ba cấu hình cùng app CVE, khác blast radius

| Case | Runtime controls | Hậu quả có thể |
|---|---|---|
| C1 Hardened | Non-root, drop ALL, RuntimeDefault, read-only rootfs, SA token disabled, default-deny egress | RCE vẫn có thể thao túng app inputs/data đang accessible; blast radius được hạn chế |
| C2 Broad identity | Non-root, but SA `list secrets`/cloud role wide, egress open | RCE có thể lạm dụng API permissions dù không có host privileges |
| C3 Privileged node agent | `privileged`, host mounts/runtime socket, node cloud role broad | RCE có thể chạm host/node và co-resident Pods; ưu tiên thường tăng mạnh |

Đây là **potential impact**, không khẳng định attacker đã làm được mọi bước. Có thể không cần host escape nếu cloud role cho phép đọc data tenant khác.

### 13.3. Không so container với VM bằng khẩu hiệu

Standard container chia sẻ host kernel. VM-backed sandbox (ví dụ Kata) thêm guest kernel/hypervisor boundary; user-space syscall sandbox (ví dụ gVisor) giảm exposure bằng cơ chế khác. Mức giảm rủi ro phụ thuộc runtime thực được triển khai, interface support, patch state, IAM/network, devices và admission chống downgrade. Không coi `runtimeClassName` trên PodSpec là proof VM guest thực đã tạo.

### 13.4. Khi phải escalated host-level

Nếu finding ảnh hưởng kernel/CRI/privileged agent, một Pod vulnerable có thể là **entry point** ảnh hưởng node. Nhưng không gọi “node compromised” khi chỉ có scanner finding. Kiểm node version, kernel patch/advisory, agent privileges và telemetry; nếu có indicators compromise thực, chuyển IR.

## 14. Network exposure và routing: kiểm cả đường đầu vào lẫn đầu ra

### 14.1. Attack surface thực không chỉ là Service type

Pod có thể reachable qua:
- External LoadBalancer/Ingress/Gateway/API gateway.
- Internal ClusterIP Service.
- Service mesh traffic và peer workloads.
- NodePort/hostNetwork hoặc platform-managed proxy.
- Job queue, object storage input hoặc webhooks.
- CI/admin tools, port-forward/exec privileges.
- Cloud public endpoint proxy hoặc sidecar.
- Egress callback đến attacker-controlled service qua outbound request.

Không có `Ingress` không đồng nghĩa workload không nhận untrusted input; một queue hoặc object store có thể nhận data do attacker upload.

### 14.2. Gắn vulnerable code path với actual route

```text
External user
  -> CDN/WAF
  -> Ingress/Gateway
  -> Service -> Pod
  -> auth/middleware
  -> vulnerable parser call
  -> ServiceAccount / DB / cloud IAM
```

Với mỗi cạnh, hỏi:
1. Route có tồn tại production tại thời điểm scan không?
2. Source principals nào được gọi?
3. Control ở layer nào (network, TLS, auth, input validation)?
4. Control có **enforce thực** hay chỉ configured?
5. Có alternate route: admin API, direct Service, queue, cloud API?
6. Nếu route bị chặn, workload có pull dữ liệu attacker-controlled từ bên trong không?
7. Negative/positive tests dùng data lành tính đã xác nhận kết quả chưa?

### 14.3. NetworkPolicy không phải application authorization

NetworkPolicy (khi CNI hỗ trợ) kiểm Pod traffic theo selectors và ports/protocols nhưng không thay mTLS/app auth, không bảo đảm chặn mọi traffic/node path/sidecar-localhost theo cách mọi người mong đợi. **Policy vắng mặt** thường không mặc nhiên nghĩa default-deny. Kiểm cả ingress và egress, namespace selectors, CNI status, cloud SG và egress proxies.

### 14.4. Đường mạng giảm được, risk chưa bằng 0

Nếu vulnerability chỉ có thể khai thác qua HTTP request external và ingress bị chặn có bằng chứng, exposure có thể giảm. Nhưng nếu attacker có compromised internal Pod, ServiceAccount hoặc queue producer, đường khác vẫn có thể tồn tại. Ghi rõ threat actor assumption và unknowns.

## 15. Identity, secrets, RBAC và cloud IAM trong đánh giá lỗ hổng

### 15.1. Một bug có thể biến thành cross-tenant risk qua quyền

| Capability sau app RCE | Điều cần kiểm |
|---|---|
| Pod ServiceAccount token | Mounted? audience/expiry? RBAC verbs? |
| Kubernetes API access | `get/list secrets`, `create pods`, `exec`, rolebindings? |
| Cloud workload identity | Object storage/KMS/compute/network write permissions? |
| Registry credentials | Pull-only hay push/sign/prod promotion? |
| CI/CD credentials | Job runner có thể deploy/sửa manifests? |
| Database credentials | Scope/table/tenant data and row-level security? |
| Queue/object store | Có thể đọc/ghi dữ liệu từ team khác? |
| Secrets volumes/env | Process RCE có thể đọc values dù host root không cần? |
| Egress routes | Có thể gọi metadata endpoint/external APIs? |

### 15.2. `kubectl auth can-i`: hữu ích nhưng có giới hạn

```bash
# Read-only authorization query for CURRENT actor only.
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i list secrets
kubectl -n security-lab auth can-i create pods
kubectl -n security-lab auth can-i patch rolebindings
```

Kết quả kiểm quyền của **identity hiện tại**, không tự chứng minh quyền của ServiceAccount trong workload. Để kiểm quyền SA thực, cần authorization review/impersonation theo quyền platform và nguồn RBAC chính thức; không tự thực hiện `--as=system:serviceaccount:...` nếu không được cấp quyền.

### 15.3. “Secrets không hiện trong image” không có nghĩa RCE không đọc được

Runtime Secret mounted file/env hoặc remote Secret manager có thể accessible cho app process. Một quyền chỉ đọc vào Vault/KMS/object store cũng có thể gây confidentiality impact lớn. Cần data classification và identity scope cụ thể; không in values để chứng minh quyền.

### 15.4. Application-level controls

Authenticated endpoints, mTLS, validated inputs, row-level authorization, least-privileged DB users và rate limits có thể giảm preconditions/impact. Nhưng cần test và config evidence. Không mặc định WAF ngăn mọi deserialization/injection issue; WAF có bypass và phù hợp hạn chế theo attack type.

## 16. Attack path / blast-radius graph: từ finding tới hậu quả

### 16.1. Tư duy theo cạnh thay vì điểm số đơn lẻ

Một attack path là chuỗi các điều kiện mà attacker cần vượt. Ví dụ:

```mermaid
flowchart LR
    INTERNET["Unauthenticated external user"] --> GW["Internet-facing Gateway"]
    GW --> API["Vulnerable API parser"]
    API --> PROC["App process UID 10001"]
    PROC --> SA["Pod SA token accessible?"]
    PROC --> DB["DB credentials available?"]
    SA --> K8S["Kubernetes API permissions"]
    DB --> DATA["Sensitive customer data"]
    K8S --> PODS["Other Pods/Secrets if RBAC allows"]
    PROC --> NET["Egress/NetworkPolicy controls"]
    NET --> EXT["Potential external destination"]
```

Mỗi mũi tên đòi evidence. Nếu `automountServiceAccountToken:false` và không có alternate API credential, đường qua Pod SA bị cắt. Nhưng đường tới DB vẫn có thể mở nếu app có quyền đọc data. Đánh giá từng edge chứ không gạch cả vulnerability.

### 16.2. Ví dụ bảng edge evidence

| Edge | Evidence | Status |
|---|---|---|
| Internet → Gateway | Production routing config + synthetic request test | Verified |
| Gateway → vulnerable handler | Route table/call graph/unit test | Verified/Unknown |
| Handler → vulnerable function | Code/config review | Verified/Unknown |
| Process → Kubernetes API | SA token/RBAC/network | Denied/Allowed/Unknown |
| Process → customer DB | DB user permissions and query audit | Allowed limited/Unknown |
| Process → Internet egress | CNI/mesh/cloud policy test | Denied/Allowed/Unknown |
| Process → host kernel | Kernel syscalls/caps/seccomp/namespace | Shared kernel, effective risk context |
| Process → other tenant | RBAC/network/data IAM | Denied/Allowed/Unknown |

“Unknown” phải có owner và hạn xử lý; không mặc định “denied” chỉ vì sơ đồ an ninh nói như vậy.

### 16.3. Ưu tiên đường tấn công có nhiều bằng chứng

Một finding có CVSS cao nhưng không có route đối với attacker mục tiêu có thể được triage khác finding CVSS thấp hơn nhưng attack path đã được chứng minh và tài sản rất nhạy cảm. Tuy nhiên, các finding đang bị khai thác, ảnh hưởng node/control plane, hoặc có hard policy gates phải được escalated ngay theo organizational standard ngay cả khi một số cạnh còn unknown.

### 16.4. Loại trừ đường tấn công phải có negative test

Chỉ thấy `NetworkPolicy` trong Git chưa đủ. Kiểm policy live và CNI enforcement, dùng allowed dummy endpoint làm positive control và forbidden dummy endpoint làm negative control trong sandbox được phê duyệt; kiểm response/auth, không test exploit payload.

## 17. Mô hình ưu tiên: hard gates trước, scoring sau

### 17.1. Vì sao không dùng công thức CVSS × EPSS × exposure?

CVSS là mức severity theo vector; EPSS là estimate của mô hình dự báo; asset impact và exposure thường là định tính/có nhiều uncertainty. Nhân các số này trực tiếp có thể tạo kết quả “chính xác giả”. Một CVE KEV ở dịch vụ public có thể cần xử lý tức thời dù công thức ra giá trị nhỏ, và một finding affected host kernel có thể có priority đặc biệt do node blast radius.

### 17.2. Hard gates cần escalated

Tổ chức cần định nghĩa gates riêng. Ví dụ:

- CVE thuộc KEV hoặc có evidence exploitation in the wild **và** affected component đang deploy/credible attack path.
- Vulnerability ảnh hưởng Internet-facing unauthenticated endpoint có impact nghiêm trọng và preconditions có thể đạt.
- Lỗ hổng ảnh hưởng Kubernetes API, node kernel, privileged agent, registry signer hoặc cloud control plane với high blast radius.
- Vulnerability có evidence exploitation trên asset của tổ chức (incident), bất kể CVSS.
- Exposed Secrets/credentials hoặc RCE tới identity có cross-tenant/cloud-admin rights.
- Regulatory/customer notification/policy deadline đã kích hoạt.
- Finding thiếu telemetry/reachability evidence trong high criticality asset và có active threat intel.

Hard gate dẫn tới **triage/escalation nhanh**, không khẳng định khai thác chắc chắn; remediation path phải phù hợp ảnh hưởng và khả năng cập nhật.

### 17.3. Ma trận định hướng sau hard gates

| Bối cảnh | Exposure | Threat intel | Blast radius | Priority gợi ý |
|---|---|---|---|---|
| Public unauthed input đến vulnerable path | Verified | KEV hoặc active attempts | Customer data / admin | Emergency/critical |
| Internal queue có untrusted producer | Plausible | Exploit publicly discussed | Service data | High |
| Library present nhưng path unknown | Unknown | EPSS high | Sensitive DB | High investigate; do not silently waive |
| Package trong build-only stage | Not in runtime, CI still exposed | No known active exploitation | Signing credentials in builder | Separate CI risk review |
| Host kernel affected, broad shared-node tenancy | Host boundary | Known active exploitation | All Pods/node | Emergency node patch/mitigation |
| Distro backport confirmed fixed | Scanner version false positive | Advisory documents fix | No affected code | Close with evidence |
| Vulnerable feature disabled, signed VEX and verified config | Path blocked with evidence | Low active activity | Medium | Timeboxed mitigation + monitor |
| Unsupported legacy runtime exposed publicly | Verified | Unknown | High | High/critical, modernization owner |

Không mặc định tất cả tình huống theo bảng đều đúng: ghi evidence/source/timestamp, operator owner và chính sách tổ chức.

### 17.4. Risk decision object

```yaml
# Schema nội bộ minh họa; KHÔNG phải Kubernetes API object.
finding_id: CVE-EXAMPLE
artifact_digest: "sha256:<FULL_DIGEST>"
affected_platform: "linux/amd64"
component_purl: "pkg:generic/example@1.0.0"
workload:
  cluster: "prod-example"
  namespace: "payments"
  controller: "Deployment/payments-api"
  owner: "payments-team"
  data_classification: "restricted"
evidence:
  scanner_db_at_utc: "2026-12-14T00:00:00Z"
  advisory_version: "vendor-2026-12"
  reachable_code_path: "under_investigation"
  network_exposure: "external_verified"
  runtime_privileges: "nonroot-no-new-privileges"
  kev_status: "unknown_at_snapshot_time"
  epss_score: "unknown_at_snapshot_time"
decision:
  priority: "high_investigate"
  action: "confirm_reachability_and_patch"
  owner: "payments-security"
  due_utc: "2026-12-18T00:00:00Z"
  exception: null
```

Các giá trị `CVE-EXAMPLE` và dates trong YAML này là giả lập. Trong production, không lưu raw scanner output chứa credentials hoặc payload nhạy cảm.

## 18. Phân tích asset impact, lateral movement và availability

### 18.1. Asset criticality

Cùng một bug có thể ảnh hưởng:
- Public marketing site ít dữ liệu.
- Payment service xử lý PII và khả năng thanh toán.
- Registry signing service có quyền sign tất cả images.
- Kubernetes cluster-admin controller.
- CI runner phục vụ nhiều projects.
- Node GPU chia sẻ tenant workloads.
- Backup controller hoặc key management service.

Đánh giá **data classification, number of affected tenants, privilege delegation, lateral access và availability SLO** thay vì chỉ đếm replicas.

### 18.2. Điều gì xảy ra nếu process bị chiếm?

Lập “maximum plausible privilege” trong constraints:
- Có thể đọc những Secret volumes/env nào?
- API tokens còn hiệu lực bao lâu?
- RoleBindings cho phép verb gì trên resource nào?
- Cloud role có resource wildcard không?
- Có đường HTTP/TCP đến DB/other teams không?
- Có shared PVC, node filesystem mount hoặc runtime socket không?
- Có quyền push/retag/sign image không?
- Có thể tạo Pod/Job/privileged workload không?
- Resource limits và node placement có chặn DoS không?
- Có audit/EDR để phát hiện và revoke nhanh không?

### 18.3. Namespace không là hard security boundary

Kubernetes Namespaces scope API objects, nhưng không tự tạo kernel riêng hay mặc định deny all pod-to-pod communication. Tách tenants cần thêm RBAC, NetworkPolicy/CNI, secrets/storage/IAM isolation, node placement và admission. Khi vulnerability có khả năng dẫn tới process execution, những controls này là đầu vào quan trọng của impact assessment.

### 18.4. Blast-radius sample

```text
Finding F-11: unauthenticated parser issue in API

Pod app process:
  UID 10001
  ServiceAccount token automount disabled
  No hostPath, capabilities dropped, seccomp RuntimeDefault
  DB credential read-only to specific tenant dataset
  NetworkPolicy allows only DB, approved DNS and partner API
  5 replicas on shared Kubernetes node pool

Residual:
  Attacker may access app process memory and DB records within role
  Host kernel still shared; no confirmed host exploit path
  Partner API egress could be abused according to app permissions
  Other tenant data scope needs DB row-level authorization evidence

Decision:
  Patch priority remains high due to public input path + sensitive data
  Least privilege reduces blast radius but is not a reason to waive CVE
```

### 18.5. Availability risk của remediation

Patch cũng có thể gây SLO impact: incompatible library API, image growth, restart storms, control-plane upgrade, kernel reboots. Không dùng availability để trì hoãn vô hạn; phải có canary, redundancy, maintenance window hoặc emergency mitigation/rollout plan.

## 19. Trường hợp thực tiễn A: điểm cao nhưng exploit path chưa chứng minh

### 19.1. Kịch bản

Một scanner báo CVE giả lập ở `image-builder-tool` với CVSS Base cao. Tool được dùng trong intermediate builder, không copy vào final runtime image. Production Pod chỉ chứa statically built binary, không shell/package manager. Nhưng CI builder được phép push vào registry staging.

### 19.2. Phân loại đúng

- **Runtime container finding:** chưa có bằng chứng affected component tồn tại trong deployed image.
- **CI/build-time risk:** có thể nghiêm trọng nếu builder nhận untrusted code/downloads hoặc có credentials.
- **Scanner accuracy:** cần xác minh full package PURL/distro, SBOM scope và final manifest digest.
- **Priority:** dựa build pipeline exposure và signing/push privileges; không đóng toàn bộ finding là “false positive” khi build-stage attack path vẫn mở.

### 19.3. Evidence checklist

- Multi-stage build recipe và signed provenance.
- Final image package/filesystem/SBOM inventory.
- CI worker/runtime version and builder isolation.
- Token/push/signing credentials scope.
- Input sources/third-party dependencies.
- Affected version/advisory.
- Owner/approved remediation path for builder.
- Post-fix CI job logs và artifact digest.

### 19.4. Sai lầm thường thấy

“Package không trong final image, vậy toàn bộ hệ thống an toàn” là sai. Builder compromise có thể ảnh hưởng artifacts cung cấp cho nhiều services. Ngược lại, “mọi runtime Pod critical vì builder scan critical” cũng là suy luận sai phạm vi. **Ghi hai risk records khác nhau** nếu cần.

## 20. Trường hợp thực tiễn B: điểm vừa nhưng attack path dễ tới tài sản

### 20.1. Kịch bản

Một CVE giả lập có Base severity medium ở upload parser. Ứng dụng Internet-facing, endpoint nhận file chưa auth, parser path được bật. Process non-root nhưng DB role có quyền đọc records rất rộng, egress Internet không hạn chế.

### 20.2. Các bằng chứng tăng priority

1. Public ingress route verified.
2. Vulnerable code path verified qua source/call graph và safe integration test.
3. User-controlled input đi tới parser.
4. Compensating control chưa chắc enforce.
5. ServiceAccount/DB role broad làm impact lớn.
6. Threat intelligence cho thấy exploit activity tăng, nếu có.
7. Runtime telemetry có flow/process anomalies sau release, nếu có.

### 20.3. Quyết định

Có thể ưu tiên emergency/high hơn CVE Base critical chỉ trong build stage, dựa vào **exposure và asset impact**, không phải vì score medium tự nhiên nghiêm trọng hơn. Phải giảm attack path bằng WAF/request limit/feature disable hoặc network scope trong thời gian patch, nhưng những mitigations phải được test và có owner/expiry.

### 20.4. Kiểm sau patch

- Final image không còn affected version theo vendor advisory (kể distro backport).
- Vulnerable parser behavior được sửa mà không tái tạo exploit.
- Business positive upload tests PASS.
- Auth/route/size/type validation và negative policy tests PASS.
- Actual production Pods imageID/digest match approved patched release.
- Runtime alerts, WAF/flow metrics được theo dõi sau rollout.

## 21. Trường hợp thực tiễn C: kernel/CRI risk trong node pool

### 21.1. Tình huống

Một advisory ảnh hưởng kernel component theo configuration. Node pool có nhiều Pods từ các teams; một DaemonSet được cấp host privileges để quan sát. Scanner image main app không báo CVE này, nhưng node kernel có thể nằm trong affected range.

### 21.2. Các câu hỏi cần trả lời

- Node OS/kernel distro và full patched revision?
- Kernel configuration/module feature liên quan enabled không?
- Vendor đã backport fix chưa?
- Capability/syscall/namespace preconditions có thể đạt từ tenant Pod không?
- Node có untrusted workloads hoặc privileged pods?
- Workloads dùng rootless/seccomp/LSM/PSA/hard runtime boundaries thế nào?
- Có Node IAM/metadata access và secrets quan trọng không?
- Có active exploit evidence hoặc KEV listing cho product tương ứng không?
- Node maintenance/reboot được lên kế hoạch ra sao?
- Có capacity HA/quorum/disruption budget để patch an toàn không?

### 21.3. Biện pháp xử lý

- Patch/upgrade node kernel/CRI/agent theo vendor và reboot/replace nodes khi cần.
- Cô lập high-risk untrusted workloads khỏi affected node pool nếu threat model yêu cầu.
- Hạn chế capabilities/syscalls/host mounts theo approved policy.
- Upgrade privileged agents được xác minh ảnh hưởng.
- Monitor node/kernel/runtime signals trong thời gian mitigations.
- Kế hoạch cordon/drain do platform operator thực hiện, không do học viên thử trên production.

### 21.4. Kiểm chứng

Một Pod image mới không chứng minh node kernel đã patch. Cần node inventory, updated kernel release/vendor status, actual reboot/replacement and workload rescheduling evidence. Khi provider managed kernel/control plane, dùng provider patch evidence và cluster/node version context.

## 22. Biện pháp giảm thiểu tạm thời: cần kiểm được và có ngày hết hạn

### 22.1. Mitigation khác remediation

- **Remediation:** loại bỏ vulnerability/affected component hoặc cập nhật bản sửa theo vendor.
- **Mitigation:** giảm exploit preconditions/impact khi chưa thể loại bỏ nhanh.
- **Detection:** tăng khả năng quan sát/cảnh báo khi exploit diễn ra.
- **Risk acceptance:** owner có thẩm quyền chấp nhận residual risk trong giới hạn/thời gian đã nêu.
- **False positive:** finding bị chứng minh không áp dụng theo scope cụ thể.
- **VEX not_affected:** trạng thái product-specific có evidence, không phải blanket suppression.

### 22.2. Chọn control theo đường tấn công

| Exploit prerequisite | Mitigation candidate | Kiểm chứng |
|---|---|---|
| Public reachable endpoint | Restrict route/auth/allowlist, validated input, temporary feature disable | Safe positive/negative HTTP request tests |
| Untrusted queue messages | Producer auth/signature, schema validation, tenant isolation | Good/bad dummy message flow |
| Overly broad Pod SA | Split RBAC/disable token mount if unused | RBAC review and authorized tests |
| Unrestricted egress | Scoped NetworkPolicy/egress proxy/cloud SG | Allowed/denied dummy destination tests |
| Privileged/hostPath Pod | Remove unnecessary privileges, dedicated platform node pool | Live PodSpec and admission negative tests |
| Vulnerable library unused feature | Disable feature with config governance and monitoring | Effective config + safe regression |
| Vulnerable host kernel | Patch or restrict affected interface per vendor, isolate workloads | Node config/version and policy checks |
| Exploitable third-party integration | Disable integration or restrict inbound source temporarily | Contract/owner approval and feature tests |
| High resource abuse risk | Quotas, rate limits, workload limits and capacity alerts | Non-destructive load/capacity tests |

### 22.3. Không hứa WAF/ngăn mạng luôn giải quyết CVE

Một WAF có thể giúp giảm một nhóm payload/endpoint requests nhưng không bảo vệ đầy đủ internal queue, API authenticated, chained attacks hoặc alternate routes. Không hạ priority chỉ vì “có WAF” nếu chưa có control-specific tests. Một NetworkPolicy cũng không ngăn process đọc Secret đã mount trong Pod.

### 22.4. Mẫu exception có thời hạn

```yaml
# Risk exception record; not a Kubernetes resource.
exception_id: "EXC-SEC-2026-042"
finding_id: "CVE-EXAMPLE"
scope:
  cluster: "prod-example"
  namespace: "reporting"
  workload: "Job/nightly-report"
  image_digest: "sha256:<CURRENT_DIGEST>"
reason: "Vendor fixed build not yet compatible with required library"
mitigations:
  - "Feature disabled and verified by safe integration test"
  - "Egress denied to external hosts"
  - "Restricted ServiceAccount"
risk_owner: "reporting-business-owner"
security_reviewer: "platform-security"
approved_at_utc: "2026-12-14T00:00:00Z"
expires_at_utc: "2026-12-21T00:00:00Z"
remediation_ticket: "SEC-1234"
residual_risk: "Unknown alternate parser path; monitored"
```

Không dùng một waiver cho toàn bộ `namespace=*` hoặc mọi digest mới chỉ vì một version cũ có finding. Khi feature, runtime hoặc threat intel đổi, revalidate exception và có khả năng revoke sớm.

## 23. Remediation: sửa đúng nguồn, build lại và triển khai đúng digest

### 23.1. Workflow từ source đến production

```mermaid
flowchart TD
    TRIAGE["Verified affected component + context"] --> FIX["Vendor fixed revision / source fix"]
    FIX --> BUILD["Reproducible CI build from protected commit"]
    BUILD --> SBOM["Generate SBOM + SCA + distro scan"]
    SBOM --> TEST["Unit/integration/security regression tests"]
    TEST --> SIGN["Sign exact OCI image digest + attest provenance"]
    SIGN --> PROMOTE["Approved registry promotion, verify digest"]
    PROMOTE --> CANARY["Deploy digest to sandbox/canary"]
    CANARY --> CHECK["Positive/negative tests + monitoring"]
    CHECK --> PROD["Production rollout by digest"]
    PROD --> LIVE["Read actual Pod UID/imageID/platform"]
    LIVE --> CLOSE["Close finding with evidence + future monitoring"]
```

### 23.2. Update dependency có thể tạo incompatibility

- SemVer không bảo đảm ABI/API compatibility.
- Base image upgrade có thể đổi libc, CA certificates, timezone, packages, UID/filesystem layout.
- Framework upgrade có thể đổi default security behavior.
- Distro backport fixed revision có thể không thay upstream major/minor.
- OS package removing có thể phá runtime dynamic library needs.
- Multiarch package fixes có thể khác giữa amd64/arm64.
- Build/test pipeline dùng layer/cache cũ có thể tái tạo vulnerability.
- Canary chỉ có một architecture có thể không đại diện toàn cluster.

### 23.3. Khóa identity từ scan sang deploy

```text
Scan result subject:
  repository + exact index/child digest + platform

CI attestation subject:
  same exact digest

Registry promotion:
  destination manifest digest matches approved artifact
  if digest changed due to rewrite, rescan/reapprove as policy requires

Kubernetes manifest:
  image: registry.example.invalid/apps/payments@sha256:<APPROVED_DIGEST>

Runtime verification:
  PodSpec reference + CRI imageID/platform mapping
  owner + environment + timestamp

Close criteria:
  no affected package version per correct vendor advisory
  approved positive/negative tests
  required security controls still enforced
```

### 23.4. “PR merged” chưa phải “patched”

Không đóng finding khi chỉ có commit hoặc successful pipeline. Phải xác minh:
- Production controller changed to new release.
- All affected replicas/nodes/platforms redeployed (trừ approved exception).
- Old image digest không còn trong active workloads (hoặc tồn tại dưới controlled rollback policy).
- Runtime inventory/scan phản ánh fixed package.
- New image signer/attestation correct.
- Monitoring và incident checks không có regressions.

### 23.5. Rollback cần được đánh giá bảo mật

Nếu rolled back về digest cũ có CVE bị KEV, remediation có thể bị đảo ngược. Release catalog phải theo dõi approved/revoked/rollback digests, blast radius và business emergency. Không rollback bằng tag `previous` mutable mà không biết exact digest.

## 24. Verification sau sửa: policy enforcement và evidence

### 24.1. Kiểm nhiều tầng

| Tầng | Positive test | Negative test |
|---|---|---|
| CI source/dependency | Fixed dependency builds/tests | Affected version rejected by release gate |
| SBOM/scan | Correct version/revision and subject | Wrong digest/architecture not accepted |
| Signature/provenance | Approved signer/identity verified | Untrusted signer or mismatched subject rejected |
| Admission | Approved image/securityContext allowed | Tag-only/privileged/unapproved digest denied |
| Network | Approved service path works | Unauthorized dummy destination blocked |
| RBAC/cloud IAM | Required API operation works | Excess permission denied |
| App functionality | Benign input/regression tests pass | Unsafe feature disabled / input rejected safely |
| Runtime | Actual new digest/imageID running | Old revoked digest not running or flagged |
| Monitoring | Expected events visible | Sensor outage triggers gap alert |

### 24.2. Policy-as-code test không thay deployed control proof

Một test OPA/Kyverno/CEL fixture PASS chứng minh rule logic theo input đó, nhưng còn cần:
- Policy object/binding/namespace scope đúng.
- Admission action thực là Deny/enforce, không chỉ Warn/Audit.
- Mutating webhooks không tạo bypass path.
- Subresources (như ephemeral containers UPDATE) được bao nếu relevant.
- Node selectors/labels/RuntimeClass không thể bị tenant bypass.
- Failure policy, webhook HA và timeout được review.
- Actual runtime imageID/privilege enforcement được kiểm sau admission.

### 24.3. Client vs server dry-run

`kubectl apply --dry-run=client` chỉ kiểm local processing/schema ở mức client, không là proof live admission. `--dry-run=server` có thể gọi API server/admission và một số webhooks, nhưng phải phê duyệt sandbox scope, kiểm `sideEffects` policy và không dùng làm thay thế integration/runtime validation. Đừng thử deny-case bằng cách tạo privileged Pod thật trên production.

### 24.4. Xác minh build-stage vs runtime remediation

Quét lại **artifact thật** sau rebuild, với DB version và đúng distro/arch; verify live Pods. Nếu sửa chỉ ở builder, đánh giá CI risk và runner versions riêng. Nếu sửa kernel, xác minh node patch/reboot/upgrade; không cố chứng minh bằng container image scanner.

### 24.5. Evidence bundle tối thiểu

```text
Finding ID / advisory source / captured at UTC:
Affected package PURL + distro revision:
Original image digest / platform / workload:
Actual exposure and attack-path assessment:
CVSS source/vector + EPSS/KEV snapshots:
Fix commit / signed CI provenance:
New image digest + SBOM/scan result:
Admission/policy test results:
App functionality test results:
Runtime Pod UID/imageID/node verification:
Compensating control evidence:
Residual risk and exception status:
Owner/reviewer/closure time UTC:
```

Bảo vệ evidence bundle bằng RBAC/retention, không chứa raw Secrets hoặc sensitive customer payloads.

## 25. Runtime monitoring: từ “có CVE” đến dấu hiệu exploit attempt

### 25.1. Vulnerability assessment và incident detection là hai đường song song

Vulnerability assessment hỏi “đường tấn công này **có thể** ảnh hưởng gì?”; runtime monitoring hỏi “có **dấu hiệu** actor đã đi qua đường đó không?”. Kết quả không tự thay thế nhau:
- Scanner báo affected: không chứng minh exploited.
- Runtime event bất thường: không chứng minh CVE cụ thể là root cause.
- Không có alert: có thể do detection gap.
- App logs 500 liên tục: có thể do lỗi chức năng hoặc input ác ý.
- Network flow bị deny: có thể chỉ là misconfiguration, không phải successful lateral movement.

### 25.2. Nguồn evidence ứng với attack path

| Điểm trong attack path | Detection signal | Bằng chứng cần liên kết |
|---|---|---|
| External request vào vulnerable endpoint | Ingress/WAF/API gateway logs | Request time, route, auth status, synthetic vs real |
| App bắt đầu child process bất thường | Runtime process exec event | Pod UID, container ID, parent/executable, image digest |
| Unexpected egress | CNI/DNS/proxy/mesh flow | Destinations, verdict, bytes, process/SA |
| Sensitive API operations | Kubernetes audit | User, verb, resource/subresource, response |
| Cloud data access | IAM/object/KMS audit | Principal, action, target, result |
| Privilege/context drift | Container security events/LSM denials | Actual privileges, node, runtime class |
| Potential persistence | Pod/Job/RoleBinding changes | Actor/change ticket/admission |
| Resource abuse | CPU/GPU/network metrics | Workload baseline, job schedule, process context |

### 25.3. Kết luận theo evidence levels

```text
FINDING:
  CVE present in affected package/version (verified by advisory)

EXPOSURE:
  vulnerable code reachable from attacker-controlled input (verified/unknown)

SUSPICION:
  process/network/API anomalies consistent with attempted exploitation

CONFIRMED:
  incident evidence directly shows unauthorized action or asset access

NOT PROVEN:
  no evidence that the specific CVE caused observed behavior yet
```

Việc có incident không nhất thiết yêu cầu bạn xác định chính xác CVE trước khi containment. Nhưng khi viết postmortem, không gán root cause `CVE-XXXX` nếu chỉ thấy process đáng ngờ và package affected.

### 25.4. Khi nào nâng từ vulnerability triage sang incident response?

- Có evidence exploitation attempts thành công hoặc hoạt động chưa được phép.
- Signed production image bị thay hoặc registry/signing trust root bị compromise.
- Sensitive data access/logs bất thường đồng thời với exposed vulnerable path.
- Pod/Node/ServiceAccount có process/API activity ngoài business function.
- KEV/active campaign có credible targeting evidence trên asset critical.
- Credentials bị lộ hoặc đã được dùng trái phép.
- Có dấu hiệu host/kernel/CRI compromise hoặc tampering telemetry.

Chuyển giao rõ incident ID, UTC timeline, affected assets/identities và outstanding uncertainty; không cố test exploit trên production để “chắc chắn”.

## 26. Vòng đời triage vulnerability liên tục

### 26.1. Tám trạng thái nội bộ đề xuất

1. **DISCOVERED:** scanner/advisory báo finding.
2. **IDENTITY_VERIFIED:** đúng package/distro/revision/digest/platform.
3. **DEPLOYMENT_MAPPED:** xác định Pod, node, builder, control plane hoặc other environment đang affected.
4. **CONTEXT_ASSESSED:** preconditions, reachability, privileges, data và threat intelligence.
5. **DECIDED:** patch, mitigate, investigate, not_affected hoặc accepted-with-expiry.
6. **FIX_IN_PROGRESS:** owner/PR/change, build/test/rollout.
7. **VERIFIED:** evidence fix và actual deployment readback, positive/negative tests.
8. **CLOSED_OR_MONITORED:** closure approved hoặc accepted timeboxed với recheck.

Các state này là **mẫu quy trình**, không phải trạng thái chuẩn bắt buộc của Kubernetes hay một sản phẩm scanner.

### 26.2. Luồng intake

```mermaid
flowchart TD
    INTEL["Scanner, vendor advisory, KEV/EPSS, SOC"] --> DEDUP["Normalize CVE + purl + digest + distro + platform"]
    DEDUP --> MATCH["Map to CI artifacts, registry and deployed Pods/nodes"]
    MATCH --> VALID{"Correct match and affected revision?"}
    VALID -->|"No with proof"| FP["Close scoped false positive + evidence"]
    VALID -->|"Unknown"| INVEST["Vendor/release/owner investigation"]
    VALID -->|"Yes"| CONTEXT["Preconditions, reachability, IAM, network, asset impact"]
    CONTEXT --> PRIOR["Hard gates + risk priority + SLA"]
    PRIOR --> FIX["Patch or mitigation/exception"]
    FIX --> TEST["Rebuild, scan, attest, deploy, verify"]
    TEST --> CLOSE["Evidence, review, continuous re-evaluation"]
    INVEST --> CONTEXT
```

### 26.3. Dedup nhưng không gộp sai scope

Một CVE có thể có hàng trăm findings trên cùng digest/namespace. Dedup key nên xét CVE/advisory, exact artifact digest/platform/package revision và affected context. Nhưng một digest chạy ở 10 services với khác ingress/RBAC/data phải có **deployment-specific risk assessments** hoặc child records, không gộp mọi dịch vụ thành “CVE-XXXX medium” chung.

### 26.4. Tích hợp với change management

Vulnerability fix cần kết nối:
- Ticket owner, PR/commit và review approvals.
- CI scan/provenance/signature results.
- Image registry promotion release ID.
- Canary/staging tests và SLO dashboards.
- Production rollout timestamp/workload UID.
- Exception/waiver lifecycle và business risk approver.
- Runtime drift/scanner recheck.

Nếu một deployment mới dùng lại digest bị revoke, alert và chặn theo admission policy khi được cấu hình, không chỉ mở lại spreadsheet hàng tháng.

### 26.5. Sự kiện kích hoạt re-evaluation

- New CVE or updated advisory/affected range.
- EPSS/KEV/exploit campaign update.
- Container/app release thay package hoặc feature flags.
- Ingress/public exposure hoặc network policy đổi.
- ServiceAccount/cloud IAM permissions mở rộng.
- Node/CRI/kernel version đổi.
- Tenant/data classification thay đổi.
- VEX assertion/mitigation hết hạn.
- Runtime alert/incident.
- Registry image re-tag/repack/promotion thay digest.

## 27. SLA và ownership: rõ mức rủi ro nhưng không bịa chuẩn

### 27.1. SLA mẫu để thảo luận

Đây là ví dụ chính sách nội bộ minh họa, **không phải thời hạn pháp lý hay yêu cầu của CVSS/CISA**:

| Priority | Ví dụ điều kiện | Triage | Patch hoặc mitigation |
|---|---|---|---|
| Emergency | KEV/active exploit reachable in critical public workload; confirmed compromise | Ngay theo on-call | Emergency change theo IR/BCP |
| High | Credible RCE path, important data, broad identity; host privileged boundary | Trong ngày làm việc | Trong vài ngày theo SLO/độ phức tạp |
| Medium | Affected package with constrained exposure, limited blast radius | Trong kỳ triage ngắn | Theo sprint/release window |
| Low | Low exposure, low impact, fixed schedule available | Trong backlog có review | Theo maintenance cadence |
| Investigate | Package/version/path/scanner uncertain | Có owner và deadline rõ | Không được để “unknown” vô thời hạn |

Tổ chức phải xác định policy riêng theo rủi ro, khách hàng, vendor và regulatory obligations. Không trộn “triage SLA” với “full remediation SLA” nếu cần bảo vệ availability.

### 27.2. RACI ví dụ

| Công việc | Developer | AppSec/DevSecOps | Platform/SRE | Business owner | IR/SOC |
|---|---|---|---|---|---|
| Component/code reachability | Responsible | Consulted | Informed | Informed | Consulted |
| CVE/advisory intel | Consulted | Responsible | Consulted | Informed | Consulted |
| Pod/node/CRI evidence | Consulted | Consulted | Responsible | Informed | Informed |
| Priority/risk acceptance | Consulted | Recommends | Consulted | Accountable | Consulted |
| Dependency patch + tests | Responsible | Review | Supports | Informed | Informed |
| Node/kernel/control-plane patch | Informed | Review | Responsible | Informed | Consulted |
| Emergency containment | Consulted | Consulted | Responsible scope | Accountable per policy | Leads incident |
| Close finding with evidence | Provides | Reviews | Confirms runtime | Informed | Informed |

Trách nhiệm thực tế thay theo org chart; “RACI” không cấp quyền Kubernetes hay miễn trừ change control.

### 27.3. Overdue finding cần escalation

Nếu due date hết mà chưa patch:
1. Xác nhận current exposure và exploit intel.
2. Kiểm có mitigation enforce không.
3. Escalate owner và business risk.
4. Yêu cầu revised date có lý do và approver.
5. Giới hạn exception với TTL/controls.
6. Theo dõi repeated overdue bằng metrics.
7. Không tự đổi CVSS/severity xuống thấp chỉ để đóng KPI.

### 27.4. High-impact nhưng không thể patch ngay

Có thể cần:
- Tạm tắt feature/endpoint.
- Mở thêm replicas/HA trước node reboots.
- Chuyển workflow sang isolated processing hoặc trusted sandbox.
- Giảm IAM scopes/disable unused SA token.
- Tạm deny external egress/ingress chính xác theo dependency map.
- Tăng monitoring/incident readiness.
- Business continuity/DR runbook.
- Written timeboxed risk acceptance.

**Lưu ý:** “Không thể patch” cần có evidence kỹ thuật, không chỉ “team bận” hoặc “sợ deploy”.

## 28. Reproducibility: bằng chứng phải gắn vào snapshot có phiên bản

### 28.1. Snapshot nội dung tối thiểu

```text
Assessment record ID:
UTC assessed_at:
Scanner name/version and vulnerability DB timestamp:
Advisory source/version and fetched_at:
CVSS version/vector/source:
EPSS score/percentile/date (if available):
KEV catalog status/as-of date (if available):
SBOM format/version/subject digest and signature:
Registry/repository/index digest/child digest/platform:
Kubernetes cluster/version, namespace, controller:
Pod UIDs, container IDs, node/CRI/kernel version:
Deployment and ingress/NetworkPolicy evidence:
Effective Pod privileges and SA/cloud IAM roles:
Reachability source/test and limitations:
Data criticality and potential blast radius:
Compensating controls with enforcement tests:
Decision/owner/approver/due date:
Fix commit, image digest and test result:
Closure readback and residual risk:
```

### 28.2. Do not overcollect secrets

Cần log RBAC permissions, Secret **names**/resource references, Pod SA identity và audit result; không dump Secret values, env hoặc Kubernetes ServiceAccount tokens. Nếu phải giữ packet capture/memory dump trong incident, áp dụng IR/legal storage controls, encryption, access approvals, chain of custody và retention riêng.

### 28.3. Source trust và integrity

- Scanner output có digest/checksum và timestamp.
- SBOM/signatures/attestations được verify theo trusted signer/provenance policy.
- VEX author identity và subject được trust.
- Advisory/KEV/EPSS snapshots lưu nguồn và ngày.
- Container manifest/controller live state được trích tại đúng time.
- Evidence links được cấp quyền, không để public bucket.
- Nếu screenshot hoặc JSON export chứa sensitive metadata, sanitize trước chia sẻ.
- Assessment record changes có audit actor/reviewer.

### 28.4. “Không tìm thấy” là giới hạn công cụ, không mặc định trạng thái an toàn

Một scanner không hỗ trợ language/architecture hoặc không chạy được trên distroless image không chứng minh image không có lỗ hổng. Ghi unsupported packages/platforms và bổ sung SBOM/source scanning hoặc vendor advisory review.

## 29. Giao tiếp phát hiện với Developer, SRE và lãnh đạo

### 29.1. Báo cáo kỹ thuật theo một finding

```text
Title: [CVE-ID] affected component in [service/environment]
Priority: High (deployment-specific assessment, not only CVSS)
Owner:
Affected exact artifact digest/platform:
Affected package PURL, distro version and vendor advisory:
Current deployment: cluster / namespace / controller / Pod UIDs:
Public/internal/input reachability and evidence:
Required attacker preconditions:
Effective Pod privileges, SA/cloud IAM and network reach:
CVSS vector/source, EPSS/KEV snapshot as of UTC:
Expected confidentiality/integrity/availability impact:
Uncertainty / telemetry or reachability gaps:
Immediate mitigation with positive/negative tests:
Permanent fix and compatibility risks:
Patch/rollout owner, deadline and approval:
Evidence for closure and residual risk:
```

### 29.2. Executive summary không nhồi CVE count

Một thông điệp ngắn cho lãnh đạo cần nêu:
- Bao nhiêu **affected production workloads** ở critical assets, không chỉ scanner CVE rows.
- Attack paths verified/credible và data/service impacts.
- Đã có KEV/active exploitation hoặc incident evidence chưa.
- Action đang thực hiện, thời hạn, owner và business impact.
- Những unknowns lớn nhất (node/kernel, identity, scan coverage).
- Những mitigations thực đã enforce và rủi ro tồn dư.
- Có cần business continuity/customer communication/legal escalation không.

### 29.3. Ví dụ hai cách viết

Không nên:
> “Chúng ta có 120 critical CVE; toàn bộ cluster có thể bị hack.”

Nên:
> “Scanner ghi 120 findings severity cao, nhưng hiện xác nhận 8 production workload digests affected; 2 có public ingress tới vulnerable paths, 1 liên quan privileged node agent. Đã áp dụng mitigation xác minh trong sandbox và lên lịch patch với owners; 3 findings còn thiếu reachability evidence, chưa kết luận exploitability.”

Các số trên chỉ là **ví dụ synthetic**, không phản ánh môi trường thật.

### 29.4. Đừng tiết lộ đường khai thác khi báo cáo rộng

Chia sẻ CVE/advisory, high-level affected scope, test results, quyền/controls theo need-to-know. Không gửi raw exploit commands, internal IP + secret paths, token values hoặc payloads tới ticket mở cho tất cả.

## 30. Phân biệt vulnerability remediation và incident response

### 30.1. Khi có dấu hiệu exploitation

Một finding trở thành incident candidate khi có:
- Unauthorized API/data access.
- Unexpected process/executable/network activity phù hợp vulnerability path.
- Compromised cloud/ServiceAccount/registry credentials.
- Node/runtime agent tampering.
- Sensitive data access bất thường.
- Actor tận dụng exposed endpoint và business impact thực.
- Image signer/provenance/registry manipulation.

**Không cần exploit reproduction** để quyết định containment khi evidence vận hành đủ.

### 30.2. Triage diagram

```mermaid
flowchart TD
    FIND["Vulnerability finding + deployment context"] --> BEH{"Signs of active unauthorized behavior?"}
    BEH -->|"No/unknown"| RISK["Prioritize patch and mitigate; monitor"]
    BEH -->|"Yes"| INCIDENT["Open incident, preserve UTC evidence"]
    INCIDENT --> SCOPE["Pods, node, SA, IAM, data and other tenants"]
    SCOPE --> TYPE{"Which boundary potentially affected?"}
    TYPE -->|"App process/Pod"| POD["Scoped Pod/identity/network containment"]
    TYPE -->|"Node/kernel/CRI"| NODE["Platform-led node containment and forensic"]
    TYPE -->|"Cloud/CI/registry"| CLOUD["Revoke scoped principals and artifacts"]
    POD --> REC["Rebuild, rotate, recover and regression-test"]
    NODE --> REC
    CLOUD --> REC
    RISK --> REC
    REC --> CLOSE["Verify digest/runtime and re-evaluate risk"]
```

### 30.3. Quy tắc xử lý đúng phạm vi

- Preserve Pod UID, imageID/digest, node identity, event timeline, process/cloud audit.
- Revoke relevant credentials theo IR authority, không rotate bừa toàn account.
- Quarantine Pod/namespace/node theo evidence và blast radius; tránh xoá evidence.
- Kiểm whether API requests succeeded/denied.
- Không mặc định compromised Pod = compromised host kernel.
- Không mặc định registry signature PASS = artifact safe.
- Nếu host/control plane compromise credible, nâng scope điều tra theo owner.
- Patch underlying root cause và verify runtime/identity/network state sau recovery.

### 30.4. Post-incident feedback vào vulnerability program

Cập nhật:
- Asset threat model và data classification.
- Exploitability/reachability evidence và severity calibration.
- Scanner rules, false positives, VEX statuses.
- Network/RBAC/admission guardrails.
- Runtime detection rules và sensor coverage.
- Patch SLA/escalation và exception policy.
- CI provenance, signing, registry and release processes.
- Regression tests và documentation runbooks.

### 30.5. Không dùng lab làm kiểm thử xâm nhập production

Tám lab tiếp theo sử dụng synthetic findings và config readbacks, **không** thử exploit, port-scan, privilege escalation hoặc tắt policy. Việc đánh giá bằng chứng và negative-test control ở sandbox được cấp quyền đủ để thực hành quy trình ra quyết định.

## 31. Lab 1 — Xác minh scanner finding đúng artifact và Pod đang chạy

### 31.1. Mục tiêu

Từ một finding giả lập, xác định chính xác package/version/distro, image digest/platform và phạm vi deployed workloads. **Không** lấy kết quả quét tag làm bằng chứng production. Lab làm offline; optional commands là read-only trong namespace sandbox đã được cấp quyền.

### 31.2. Bộ dữ liệu synthetic

```yaml
# Input fixture, not a Kubernetes manifest.
scanner:
  tool: "example-scanner"
  database_snapshot_utc: "2026-12-14T00:00:00Z"
  target: "registry.example.invalid/apps/catalog:stable"
  advisory: "CVE-LAB-001"
  package: "example-compression-lib"
  detected_version: "1.4.2"
  distro: "debian-example"
  severity_label: "HIGH"
release_catalog:
  release_A:
    index_digest: "sha256:<INDEX_A>"
    amd64_child: "sha256:<AMD64_A>"
    arm64_child: "sha256:<ARM64_A>"
    approved: true
  release_B:
    index_digest: "sha256:<INDEX_B>"
    amd64_child: "sha256:<AMD64_B>"
    arm64_child: "sha256:<ARM64_B>"
    approved: false
workloads:
  - pod_uid: "P-101"
    platform: "linux/amd64"
    requested_index: "sha256:<INDEX_A>"
    actual_child: "sha256:<AMD64_A>"
  - pod_uid: "P-102"
    platform: "linux/arm64"
    requested_index: "sha256:<INDEX_A>"
    actual_child: "sha256:<ARM64_A>"
  - pod_uid: "P-103"
    platform: "linux/amd64"
    requested_index: "sha256:<INDEX_B>"
    actual_child: "sha256:<AMD64_B>"
```

Lưu ý: `CVE-LAB-001` và tất cả digests trong fixture **không phải CVE/digest thật**.

### 31.3. Bước giải

1. Xác định scanner đang quét tag, không phải exact digest. Ghi **identity gap**.
2. Yêu cầu scan metadata cho `INDEX_A` và cả child manifests theo architecture.
3. Đối chiếu package PURL/full distro revision thay vì chỉ name/version.
4. Xác định Pods P-101, P-102 chạy approved release A nhưng khác platform.
5. Xác định P-103 chạy release B chưa approve; mở **release compliance finding** độc lập.
6. Kiểm advisory affected range trên amd64/arm64 có khác không.
7. Không kết luận P-101/P-102 affected cho đến khi có per-platform scan hoặc SBOM.
8. Tạo evidence request với owner của release catalog/registry và scanner.

### 31.4. Optional read-only kiểm trong authorized sandbox

```bash
kubectl config current-context
kubectl -n security-lab get pods -o wide
kubectl -n security-lab get pod <POD_NAME> \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n security-lab get pod <POD_NAME> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
```

Nếu không có quyền, dùng fixture. Không `kubectl exec` hoặc đọc Secrets để lấy package inventory. `imageID` của CRI có thể biểu diễn config/manifest/child identity khác nhau; mapping cần runtime/platform docs, đừng so string mù quáng.

### 31.5. Expected decision

| Pod | Artifact evidence | Vulnerability status |
|---|---|---|
| P-101 | Release A amd64 child | **Under investigation:** cần matched advisory/package scan |
| P-102 | Release A arm64 child | **Under investigation:** kiểm platform riêng |
| P-103 | Unapproved B | **Release compliance FAIL**, vulnerability status vẫn chưa kết luận |
| Scan tag stable | Mutable identity | **Không đủ chứng minh** affected production |

### 31.6. Bài nộp

```text
Input scanner finding and UTC:
Exact repo/index/child digests:
Platforms and Pod UIDs:
SBOM source/package PURL/distro revision:
Matching advisory/fixed revision:
Known evidence:
Unknown evidence:
Affected production scope:
Related release compliance finding:
Owner and next action:
```

**Tiêu chí đạt:** phân biệt scan tag với digest, index với child, vulnerability assessment với release compliance; không tự đóng hoặc escalated theo severity label khi chưa match artifact.

## 32. Lab 2 — CVSS, EPSS, KEV và asset impact: xếp thứ tự có giải trình

### 32.1. Bộ dữ liệu giả lập

Tất cả ID, EPSS/KEV, exposure, điểm và thông số dưới đây là **synthetic để luyện phương pháp**, không đại diện dữ liệu CVE thật.

| Finding | CVSS Base (giả) | EPSS (giả) | KEV (giả) | Deployment | Impact |
|---|---:|---:|---|---|---|
| F-A | 9.8 (v3.1) | 0.05 | Không | Build-only compiler trong isolated CI, token push scoped | Medium |
| F-B | 7.5 (v3.1) | 0.88 | Có | Public API, unauthenticated path tới library | High customer data |
| F-C | 8.1 (v3.1) | 0.12 | Không | Internal worker, egress denied, unknown dynamic plugin path | Medium/unknown |
| F-D | 6.5 (v3.1) | 0.69 | Có | Privileged node agent on shared nodes | Very high node |
| F-E | 9.0 (v4.0) | 0.03 | Không | Distro-fixed revision verified, scanner matched upstream version | Not affected by vendor proof |
| F-F | Unknown | Unknown | Unknown | Controller with cluster-admin, package confirmed affected | Critical potential |

### 32.2. Nhiệm vụ

1. Không xếp F-A cao nhất chỉ vì Base CVSS 9.8; xem CI attack path/credentials.
2. F-B có hard gate reachable + KEV + customer impact: **Emergency triage**.
3. F-D có KEV + privileged agent/node blast radius: **Emergency/high** tùy policy.
4. F-C còn dynamic plugin path unknown: **Investigate high/medium** có owner và deadline.
5. F-E có vendor fixed revision chính xác: **Close scoped false positive** với proof; scanner DB update.
6. F-F có control-plane authority lớn: **Urgent context assessment** ngay dù không có score.
7. So F-B v3.1 với F-E v4.0 theo version/vector, không lấy 9.0–7.5 làm phép trừ risk.
8. Ghi as-of date cho KEV và EPSS; nếu source hiện tại khác fixture, **fixture vẫn là bài tập**, không tra rồi đổi dữ liệu giả.

### 32.3. Expected ordering

Không có “một thứ tự điểm số đúng tuyệt đối” cho mọi policy. Một thứ tự làm việc hợp lý:
- **Immediate escalation:** F-B, F-D, F-F (khác lý do).
- **Bounded investigation:** F-C.
- **CI-scope review:** F-A.
- **Scoped closure:** F-E sau evidence.

Nêu **lý do và owner** mới là tiêu chí chính; không trộn accepted risk với scanner false positive.

### 32.4. Risk decision record

```text
Finding:
Affected product/digest/platform:
Deployment reachability:
Threat intel sources/as-of:
CVSS version and vector:
Asset/data impact:
Pod/node/IAM blast radius:
Hard gate triggered?:
Priority:
Immediate mitigation:
Patch owner and due date:
Unknowns:
Reviewer:
```

### 32.5. Tiêu chí đạt

Mọi finding có evidence-based disposition, hai hard gate cases được escalated, F-E chỉ đóng với backport proof và không dùng CVSS×EPSS như phép tính xác suất.

## 33. Lab 3 — Vẽ attack path cho một upload parser mà không dùng exploit

### 33.1. Mục tiêu

Chuyển một finding ở library parser thành **đường tấn công có điều kiện**, phân biệt feature reachability và blast radius. Không gửi payload khai thác; dùng source/config review và benign requests.

### 33.2. Kiến trúc synthetic

```text
External user
  → HTTPS Gateway
  → Service catalog-api:8080
  → POST /v1/upload
  → auth middleware
  → parseUpload()
  → example-parser 2.4.x (CVE-LAB-002, imaginary)

Deployment:
  image pinned by digest
  Pod runs UID 10001, drop ALL capabilities
  ServiceAccount token automount false
  DB credential read-only to catalog data
  Egress policy allows only DB and approved telemetry

Config:
  enableLegacyDecode = true (staging)
  enableLegacyDecode = false (production; evidence unknown)
```

### 33.3. Bảng edge evidence

| Edge | Evidence yêu cầu | PASS/FAIL/UNKNOWN |
|---|---|---|
| Internet → Gateway → Service | Ingress/Gateway/Service live config | |
| User → upload endpoint | Auth requirements and benign HTTP route test | |
| Endpoint → parser function | Source/call graph and safe unit test | |
| Parser → legacy feature | Effective config/feature flag | |
| Process → Kubernetes API | Token mount/RBAC/alternate creds | |
| Process → DB | DB role grants and data classification | |
| Process → Internet | NetworkPolicy/CNI/egress route | |
| Process → host | Capabilities/seccomp/kernel/node patch status | |

### 33.4. Nhiệm vụ

1. Chỉ rõ staging vs production config có thể khác nhau.
2. Không xem `enableLegacyDecode=false` từ Git là proof nếu live config không được xác nhận.
3. Nếu auth required, attacker model phải xét credentialed threat và compromised user.
4. Nếu token automount false, Pod còn alternate credential/cloud IAM không?
5. Nếu egress deny Internet, attacker vẫn có thể đọc/sửa DB theo app credentials không?
6. Nếu parser present nhưng no active path được chứng minh, ghi `under_investigation`, không tự `not_affected`.
7. Xác định controls nào giảm exploitability (feature off, auth, route block) và controls nào giảm impact (RBAC, DB least privilege).
8. Viết positive/negative tests bằng **benign inputs** để chứng minh routing/feature/authorization.
9. Ghi unknowns và owner khi không có runtime evidence.
10. Quyết định patch/mitigation có expiry ngay cả khi production feature disabled, theo policy.

### 33.5. Test fixtures an toàn

```yaml
tests:
  - name: "known valid file upload through approved authenticated endpoint"
    input: "benign small document from lab"
    expected: "200 or documented success"
  - name: "anonymous upload blocked by auth"
    input: "same benign small document without login"
    expected: "401/403 according to app"
  - name: "legacy mode disabled in production config"
    input: "configuration snapshot / approved read-only flag"
    expected: "false with provenance"
  - name: "unapproved network destination blocked"
    input: "pre-recorded CNI policy test using harmless dummy target"
    expected: "DENY with positive control to approved endpoint"
```

Không gửi input tái tạo CVE, không biến lab thành test xâm nhập. Auth 401/403 trong fixture là dự kiến, nhưng implementation thật có thể trả khác; test phải dựa API contract.

### 33.6. Tiêu chí đạt

Attack graph có đủ điều kiện, proof và unknown; phân biệt process compromise với host compromise; có ít nhất hai positive/negative control pairs.

## 34. Lab 4 — Đánh giá cùng CVE dưới ba Pod security contexts

### 34.1. Mục tiêu

Cho thấy cùng một library RCE giả định có **hậu quả khác nhau** theo securityContext, ServiceAccount, host exposure và runtime/node. Bài tập chỉ review YAML snippets; không tạo privileged Pod thật.

### 34.2. Pod A: restricted context

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-review-a
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/api@sha256:<DIGEST_A>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 100m, memory: 128Mi}
        limits: {cpu: 500m, memory: 512Mi}
```

### 34.3. Pod B: broad identity (review only)

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: risk-review-b
  namespace: security-lab
spec:
  serviceAccountName: broad-service-account
  containers:
    - name: app
      image: registry.example.invalid/lab/api@sha256:<DIGEST_B>
```

Kubernetes defaults và actual RBAC/SA permissions chưa được xác nhận, nên không khẳng định Pod B cluster-admin chỉ từ tên ServiceAccount. Hãy bổ sung bảng quyền giả định: `broad-service-account` có `list/get secrets` trong hai namespaces và cloud object write access.

### 34.4. Pod C: privileged host exposure (không deploy)

```yaml
# DANGEROUS CONFIG — tabletop only. NEVER apply to a shared lab/prod cluster.
apiVersion: v1
kind: Pod
metadata:
  name: prohibited-review-c
  namespace: security-lab
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.example.invalid/lab/api@sha256:<DIGEST_C>
      securityContext:
        privileged: true
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
```

### 34.5. Expected risk comparison

| Yếu tố | Pod A | Pod B | Pod C |
|---|---|---|---|
| Shared host kernel | Có | Có | Có |
| App process non-root | Explicit | Unknown | Privileged |
| SA token | Not auto-mounted | May be mounted | Default behavior unless overridden |
| RBAC blast radius | Low only if no alternate identities | High by fixture assumption | Depends SA, but host access severe |
| Host filesystem access | No hostPath | Unknown | Very high |
| Capabilities | Drop all | Defaults vary | Privileged bypasses many guards |
| Priority for same app RCE | High if public/input | Higher if broad IAM/data | Highest host/node potential |

### 34.6. Nhiệm vụ

1. Tách **likelihood to exploit vulnerable function** khỏi **impact after exploitation**.
2. Xác định A không bảo đảm “safe” nếu có public reachable parser/data.
3. Xác định B có cloud/API attack path không cần kernel escape.
4. Xác định C có host exposure nghiêm trọng; không tạo Pod này để test.
5. Với node kernel CVE, liệt kê node version/patch/pool evidence cần kiểm.
6. Đề xuất patch, remove privileges/hostPath, split SA, NetworkPolicy và admission protections.
7. Ghi fields unknown trong B, không tự suy từ ServiceAccount name.
8. Viết 3 negative fixtures cho PSA/admission để reject C/downgrade (offline unit tests).
9. Đề xuất monitoring process/egress/K8s audit sau mitigation.
10. Nêu business impact/rollback plan khi thay agent hoặc image.

### 34.7. Tiêu chí đạt

Phân biệt vulnerability presence với exploit impact, so sánh đúng ba contexts, biết Pod security controls chỉ giảm blast radius chứ không thay patch.

## 35. Lab 5 — NetworkPolicy và IAM: chứng minh mitigation, không chỉ nhìn YAML

### 35.1. Mục tiêu

Xác minh một đường tấn công network/API cụ thể đã bị chặn mà không dùng payload khai thác hoặc truy cập tài nguyên thật. Dùng fixtures/policy-as-code test offline; trên cluster sandbox chỉ thực hiện read-only checks nếu được phân quyền.

### 35.2. Kiến trúc giả lập

```text
namespace: security-lab
Pod: checkout-api, ServiceAccount checkout-runtime
Allowed:
  checkout-api -> checkout-db:5432
  checkout-api -> approved cluster DNS
Denied:
  checkout-api -> namespace finance-admin services
  checkout-api -> arbitrary external endpoint
  checkout-runtime -> list Secrets in other namespaces
  checkout-runtime -> create privileged Jobs

Candidate vulnerability:
  app parser RCE may allow code execution as checkout process.
Goal:
  reduce post-exploitation network and API blast radius.
```

### 35.3. NetworkPolicy review fixture

```yaml
# REVIEW-ONLY; validate with platform CNI and service labels before any apply.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-egress-allow-approved
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes: ["Egress"]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: checkout-db
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Giới hạn cực quan trọng:** Policy chỉ là ví dụ. DNS labels/namespace/node-local DNS có thể khác; nhiều CNI/platforms có DNS IP/routing đặc thù. `podSelector` ở egress peer không có `namespaceSelector` chọn **Pod cùng namespace**; ở DNS peer, `namespaceSelector` và `podSelector` trong cùng phần tử là **AND** theo Kubernetes API semantics. NetworkPolicies là **additive allow rules**: một policy khác cho phép egress rộng có thể làm deny giả định không còn đúng. NetworkPolicy không ngăn traffic giữa containers cùng Pod qua localhost; nó cũng không thay network/service auth hoặc cloud IAM.

### 35.4. Policy/test matrix

| Test | Expected | Evidence |
|---|---|---|
| checkout Pod → approved DB Pod | ALLOW | Selector/service inventory và positive dummy connectivity |
| checkout Pod → approved DNS | ALLOW | Resolver identity + harmless lookup in sandbox |
| checkout Pod → finance-admin Pod | DENY nếu không có allow rule khác | Effective policies/CNI negative fixture |
| checkout Pod → arbitrary external dummy | DENY nếu egress isolated đúng | CNI decision logs/authorized test |
| checkout-runtime → `get` permitted ConfigMap | ALLOW if required | RBAC policy review |
| checkout-runtime → `list secrets` | DENY | RBAC policy test |
| checkout-runtime → create privileged Pod | DENY | RBAC + PSA/admission |
| Same Pod sidecar → localhost app | Usually reachable in shared Pod netns | Do not claim NetworkPolicy denies this |
| Node-local service path | Platform-specific | Require CNI/cloud/host validation |

### 35.5. Read-only commands tùy quyền sandbox

```bash
kubectl config current-context
kubectl -n security-lab get networkpolicies
kubectl -n security-lab get service checkout-db -o wide
kubectl -n security-lab get pods -l app=checkout-api -o wide
kubectl -n security-lab auth can-i list secrets
kubectl -n security-lab auth can-i create pods
```

`auth can-i` dùng current user identity, **không** tự chứng minh SA checkout-runtime; xin platform owner xác minh effective RBAC. Không dùng `kubectl run`/`exec` để “probe” other tenants, và không thử forbidden destination thật.

### 35.6. Evidence và kết luận

Nếu network policy manifest tồn tại nhưng không biết CNI có enforce hoặc có broad policy khác, kết luận **mitigation configured, enforcement UNKNOWN**, không hạ priority. Khi owner cung cấp effective policy + positive/negative tests trên dummy services và identity scope, ghi **verified mitigation for exact path** với expiry/retest sau changes.

### 35.7. Tiêu chí đạt

Nêu đúng NetworkPolicy additive semantics, DNS specifics, SA vs current identity, và ít nhất một đường mà network deny không bảo vệ (mounted secrets/local Pod/alternate cloud API).

## 36. Lab 6 — Distro backport, VEX và scope-aware false positive

### 36.1. Mục tiêu

Phân biệt upstream version vulnerable, distro package đã backport fix, package trong builder, VEX claim và actual runtime impact. Không tải package lạ hoặc chạy exploit.

### 36.2. Dữ liệu synthetic

```text
Advisory: CVE-LAB-003 (fictional)
Upstream project "libproto":
  affected: 1.8.0 through 1.8.7
  fixed upstream: 1.8.8

Distro ExampleOS 12:
  package 1.8.5-2+ex12u1: affected
  package 1.8.5-2+ex12u4: vendor backported fix
  both report upstream 1.8.5

Images:
  Image A: libproto 1.8.5-2+ex12u1, amd64, runtime
  Image B: libproto 1.8.5-2+ex12u4, amd64, runtime
  Image C: libproto 1.8.5-2+ex12u1 in builder only
  Image D: custom static binary, package scanner sees no libproto
  Image E: library present but optional feature disabled

VEX claims:
  VEX-1: "Image B fixed", signed by trusted vendor, subject B digest
  VEX-2: "Image E not_affected", no evidence of effective feature flag
  VEX-3: "Image A not_affected", unsigned, no justification
```

Đây hoàn toàn là dữ liệu giả, không suy ra advisory của distro cụ thể ngoài đời.

### 36.3. Phân loại

| Item | Assessment | Next evidence |
|---|---|---|
| Image A | Affected runtime package theo fixture | Patch/update/rebuild/verify |
| Image B | Fixed by distro backport theo vendor fixture | Full release revision + trusted advisory |
| Image C | Build-time affected; runtime scope riêng | CI builder threat review |
| Image D | Unknown: scanner không tìm thấy package | Binary SBOM/source/static linking inventory |
| Image E | Present, reachability unknown | Feature/config/runtime evidence |
| VEX-1 | Potentially trusted fixed statement | Verify signature, subject digest, advisory |
| VEX-2 | Insufficient to waive | Request evidence and TTL |
| VEX-3 | Untrusted unsupported assertion | Do not suppress finding |

### 36.4. Các câu hỏi phải trả lời

1. Vì sao upstream `1.8.5` không đủ kết luận Image B vulnerable?
2. Vì sao fixed distro revision cần đúng OS release và architecture?
3. Có được sao chép VEX digest B sang digest A không?
4. Khi VEX E nói feature disabled nhưng production flag chưa được xác minh, status gì? `under_investigation`.
5. Khi static library scanner không tìm ra package, có được kết luận sạch CVE không?
6. Nếu builder image C có quyền production signing, build-only CVE có priority nào?
7. Nếu advisory nguồn thay đổi fixed range, exception/closure cần recheck gì?
8. Nếu Image B được rebuild thành digest B2 với cùng revision, evidence nào phải regenerate?
9. Nếu image tag trỏ từ A sang B mà Deployment Pod còn dùng A digest, đã patched production chưa?
10. VEX có thể thay thế patch policy hoàn toàn không? Không; phụ thuộc scope/trust/expiry.

### 36.5. Hồ sơ VEX review

```text
VEX format/version:
Trusted author/signature:
CVE/advisory source:
Exact artifact subject digest/platform:
Component PURL/full release:
Status:
Justification/evidence links:
Feature/runtime assumptions:
As-of date and expiry/review trigger:
Reviewer and disposition:
```

### 36.6. Tiêu chí đạt

Phân loại đúng A–E/VEX-1..3, hiểu distro backport/full revision và không waive finding bằng claim unsigned hoặc thiếu artifact subject.

## 37. Lab 7 — Patch/rebuild/canary và chứng minh production fixed

### 37.1. Mục tiêu

Lập chuỗi evidence từ fix commit đến **runtime digest thực**, không đánh dấu hoàn thành chỉ vì PR hoặc CI PASS. Bài tập tabletop hoặc đọc data sandbox; không apply thay đổi production.

### 37.2. Release sequence giả

```text
09:00 Scan image A@sha256:<OLD_DIGEST>, detects CVE-LAB-004.
09:15 Developer updates dependency to vendor-fixed revision.
09:45 CI builds image B@sha256:<NEW_DIGEST>.
10:00 SBOM and distro-aware scan B PASS.
10:05 Signature/provenance issued for exact B digest.
10:10 B promoted to destination registry and destination digest verified.
10:20 Canary Deployment requests B digest in sandbox.
10:25 Safe unit/integration/NetworkPolicy/RBAC tests PASS.
11:00 Production controller manifest updated to B digest.
11:05 8 Pods on amd64 use B child manifest.
11:10 2 Pods on arm64 still use OLD release A.
11:15 Dashboard says "rollout complete" due to incorrect label selector.
```

### 37.3. Nhiệm vụ

1. CVE được fixed ở source lúc 09:15 có nghĩa fixed production không? Không.
2. CI scan PASS lúc 10:00 có đủ không? Chưa, cần runtime deploy proof.
3. Digest B khi promote có thể đổi vì manifest rewrite không? Có thể; verify exact destination subject.
4. Canary positive tests là gì? API functionality, dependencies, schema/backward compatibility.
5. Canary negative tests là gì? Unapproved image, excessive RBAC, forbidden dummy egress, vulnerable path disabled.
6. Tại 11:15 có thể đóng finding không? **Không**, hai arm64 Pods còn A.
7. Dashboard rollout complete vì label selector sai làm evidence nào kém tin cậy? Dashboard summary; cần per-Pod inventory.
8. Nếu B chỉ được scan amd64, arm64 đã chứng minh fixed chưa? Không.
9. Nếu Image B ký đúng nhưng node kernel CVE vẫn tồn tại, B có giải quyết kernel issue không? Không.
10. Nếu patch gây error rate tăng, rollback về A chứa KEV có phù hợp không? Cần emergency risk decision và alternative mitigation; không rollback mặc định theo tag.

### 37.4. Optional read-only sandbox checks

```bash
kubectl config current-context
kubectl -n security-lab get deploy catalog-api -o wide
kubectl -n security-lab get replicaset -l app=catalog-api
kubectl -n security-lab get pods -l app=catalog-api -o wide
kubectl -n security-lab get pod <POD_NAME> \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
```

Nếu CI/digest tools không sẵn có, dùng release catalog fixtures. Không tạo workload chỉ để chạy scanner hoặc debug.

### 37.5. Expected decision matrix

| Gate | Expected |
|---|---|
| Vendor fixed revision verified | PASS |
| New image SBOM/scan per-platform | PASS nếu có full coverage |
| Signature/provenance subject matches new digest | PASS |
| Destination registry digest verified | PASS |
| Canary safe functionality and policy tests | PASS |
| Live amd64 Pods B | PASS |
| Live arm64 Pods A | **FAIL** |
| Incident/rollout dashboard agrees with actual state | **FAIL** |
| Production vulnerability closure | **BLOCKED** |
| Next action | Remediate arm64, re-evaluate results, rerun full readback |

### 37.6. Tiêu chí đạt

Không đóng finding khi một subset production Pods còn affected digest; biết so multiarch index/child and actual Pod state, và ghi remediation owner cho arm64.

## 38. Lab 8 — End-to-end tabletop: KEV signal, runtime anomaly và lộ trình xử lý

### 38.1. Kịch bản giả lập

```text
Day 1, 08:00Z:
  Scanner reports CVE-LAB-005 on external image API.

Day 1, 08:10Z:
  Simulated KEV snapshot includes CVE-LAB-005.
  EPSS rises in the synthetic training feed.

Day 1, 08:15Z:
  Asset owner confirms public endpoint reaches vulnerable path.
  Deployment uses shared ServiceAccount with read access to business data.

Day 1, 08:22Z:
  Runtime sensor reports unexpected child process in one Pod.
  CNI flow log shows new outbound destination.
  No proof yet that CVE caused these events.

Day 1, 08:30Z:
  SOC confirms unauthorized use of ServiceAccount token
  in Kubernetes API audit from same Pod identity.

Day 1, 08:40Z:
  Incident commander approves scoped containment.
  Service owner requires API availability during remediation.

Day 1, 09:00Z:
  Patched image B available; canary passes.
  Production still contains some Pods with image A.
```

Tất cả ID, intelligence và events là synthetic; **không chạy PoC** hoặc tự tái hiện anomalous process trên cluster thật.

### 38.2. Nhiệm vụ phân loại

1. Tại 08:00, có vulnerability finding nhưng chưa confirmed exploit.
2. 08:10, active exploitation signal từ KEV (trong fixture) tăng priority; không chứng minh asset đã bị tấn công.
3. 08:15, public reachability + broad SA làm blast radius lớn; hard-gate escalation.
4. 08:22, runtime anomalies hợp lý để mở incident investigation; chưa gán root cause CVE.
5. 08:30, API audit confirmed unauthorized token use; scope identity compromise theo evidence.
6. 08:40, containment nào hẹp? Revoke scoped SA credential/deny exact route/limit affected Pod theo IR plan, kiểm business impact.
7. 09:00, production chưa fully fixed nếu vẫn có A.
8. Quét affected node kernels/CRI hay host? Chỉ nếu advisory/indicators liên quan; không mặc định host compromise.
9. Cần preserve logs/Pod UID/imageID/cloud IAM audit trước destructive rollout nào?
10. Khi nào có thể close incident và finding? Có evidence recovery, corrected grants, full deployment readback và no remaining unauthorized access per IR policy.

### 38.3. Threat chain

```mermaid
flowchart TD
    SCAN["CVE finding on digest A"] --> KEV["Threat intel priority increases"]
    KEV --> REACH["Public vulnerable route + broad SA"]
    REACH --> ALERT["Runtime process/egress anomaly"]
    ALERT --> AUDIT{"Unauthorized API action confirmed?"}
    AUDIT -->|"Not yet"| INVEST["Preserve evidence, investigate, monitor"]
    AUDIT -->|"Yes"| IR["Open incident + scoped containment"]
    INVEST --> IR
    IR --> FIX["Patch library, restrict SA/egress"]
    FIX --> ROLL["Canary and phased production rollout by digest B"]
    ROLL --> CHECK{"Every Pod/node/platform verified?"}
    CHECK -->|"No"| MORE["Continue remediation, no premature closure"]
    CHECK -->|"Yes"| CLOSE["Review/close with tests and residual risks"]
    MORE --> CHECK
```

Sơ đồ có nhánh escalated từ investigation sang IR theo risk; trong thực tế nếu evidence chưa đủ và impact thấp, có thể tiếp tục triage, không phải mọi anomaly đều tạo incident confirmed.

### 38.4. Incident/vulnerability joint report

```text
Assessment/incident IDs:
UTC timeline and intelligence as-of dates:
CVE/advisory/affected component + image digest:
CVSS vector/source, EPSS/KEV snapshot:
Public route/code/input reachability evidence:
Actual Pod UIDs, node, ServiceAccount and cloud identity:
Confirmed actions vs suspected behaviors vs unknowns:
Data/tenant/control-plane blast radius:
Evidence preservation and privacy controls:
Scoped containment, approver, impact, rollback:
Fix commit, new signed digest and per-platform scan:
Canary positive/negative tests:
Production all-replica/imageID readback:
SA/RBAC/network remediation evidence:
Open risk items, owners and due dates:
Closure approver:
```

### 38.5. Grading matrix

| Check | Expected |
|---|---|
| Không đánh đồng KEV listing với confirmed compromise | PASS |
| Đủ evidence public route/code path | PASS |
| Nhận diện SA permissions ảnh hưởng blast radius | PASS |
| Runtime event không tự gán CVE root cause | PASS |
| Audit unauthorized action được ghi là confirmed | PASS |
| Containment scoped và bảo toàn evidence | PASS |
| Canary passed không tự bằng production patched | PASS |
| Old digest còn ở Pod thì finding không CLOSED | PASS |
| Có positive và negative control tests | PASS |
| Bảo vệ Secrets/customer data khi báo cáo | PASS |

### 38.6. Tiêu chí đạt

Báo cáo kết hợp vulnerability assessment và incident response mà không suy diễn; có evidence chain từ CVE → runtime context → IAM impact → remediation và production readback, có ít nhất ba unknowns và assigned owners.

## 39. Checklist đánh giá lỗ hổng theo bối cảnh triển khai

### 39.1. Định danh và phạm vi

- [ ] Finding có CVE/advisory ID, nguồn, ngày cập nhật và scanner DB version.
- [ ] Kiểm CVE rejected/modified và affected/fixed ranges theo vendor.
- [ ] Component có PURL/full distro epoch-release-revision, OS và architecture.
- [ ] Phân biệt upstream version với bản distro đã backport fix.
- [ ] Phân biệt build-stage, final image, host/kernel, control plane và runtime downloads.
- [ ] SBOM/scan gắn exact digest, không chỉ tag mutable.
- [ ] OCI image index và child manifests được kiểm theo platform.
- [ ] Có inventory static/vendored dependencies khi scanner có giới hạn.
- [ ] Quét app, init, sidecar và ephemeral images nếu trong phạm vi.
- [ ] Phân loại node OS/CRI/CNI/CSI/VMM/managed control plane findings riêng.
- [ ] Source commit, CI provenance, image signer và release approval được kiểm.
- [ ] Registry promotion được đối chiếu destination digest sau copy/rewrite.
- [ ] Mapping registry→controller→Pod UID→imageID→node với UTC snapshot.
- [ ] Không coi bản tag hiện tại là tất cả running Pods đã được vá.

### 39.2. Reachability và exploit preconditions

- [ ] Vulnerable function có được load/call trong workload không?
- [ ] Review dynamic imports/plugins/reflection/optional tools và maintenance commands.
- [ ] Untrusted input có đường vào vulnerable path qua HTTP, queue, file, API hoặc webhook không?
- [ ] Feature/config flag **effective** tại production đã có bằng chứng chưa?
- [ ] Ingress/Gateway/Service actual route và auth đã được đối chiếu chưa?
- [ ] NetworkPolicy/CNI/cloud SG/mesh/egress có enforcement proof chưa?
- [ ] Có alternate route qua internal identity, node-local service hoặc queue producer không?
- [ ] Source/static/dynamic reachability có version, coverage và limitations.
- [ ] Không gán `not_affected` chỉ vì một call graph/test không thấy function.
- [ ] VEX status có exact subject digest, trusted author, justification, expiry.
- [ ] Positive/negative tests dùng input lành tính, không dùng PoC trên production.
- [ ] Unknown preconditions có owner, deadline và risk mitigation phù hợp.

### 39.3. Privileges, data và blast radius

- [ ] Kiểm effective UID/GID, caps, `allowPrivilegeEscalation`, seccomp và LSM.
- [ ] Kiểm `privileged`, hostPID/Network/IPC, hostPath và runtime socket.
- [ ] Phân biệt container RCE với host kernel/CRI/node compromise.
- [ ] Node/kernel/VMM versions và distro security patch status được kiểm khi relevant.
- [ ] ServiceAccount tokens, Kubernetes RBAC và cloud workload IAM có scope hẹp.
- [ ] Secrets, database roles, object storage và KMS grants được đánh giá.
- [ ] Network egress/lateral path có positive và negative control tests.
- [ ] Co-resident tenants, clusters và data classification được xác định.
- [ ] Resource quotas/limits và availability impact có evidence.
- [ ] Không xem Kubernetes Namespace là kernel/network/data isolation tự động.
- [ ] Không xem rootless/nonroot container là guest-kernel VM.
- [ ] Unknown privileges/identities được ghi rõ, không mặc định đã bị deny.

### 39.4. Threat intelligence và ưu tiên

- [ ] CVSS source/version/vector rõ, không chỉ severity label.
- [ ] EPSS score/percentile có ngày snapshot; không coi là probability of host compromise.
- [ ] KEV membership/as-of date được kiểm, không bịa tình trạng của CVE.
- [ ] Exploit activity reports có vendor/config applicability và nguồn đáng tin.
- [ ] Có hard gates cho active exploitation, public reachability và high blast radius.
- [ ] Asset/data criticality, business SLO, owners và attacker preconditions đã xác nhận.
- [ ] Không nhân CVSS×EPSS×exposure thành “xác suất chính xác”.
- [ ] Mỗi risk priority có evidence, uncertainty và business impact explanation.
- [ ] CI/build-stage vulnerabilities có builder/token risk assessment riêng.
- [ ] Ticket có triage/remediation SLA, reviewer, owner và due UTC.
- [ ] Overdue risk được escalated, không hạ severity để đóng KPI.
- [ ] Incident indicators kích hoạt IR handoff và bảo toàn chứng cứ.

### 39.5. Mitigation, VEX và exception

- [ ] Mitigation gắn một attack-path edge hoặc privilege cụ thể.
- [ ] WAF/auth/NetworkPolicy/feature flag có actual enforcement evidence.
- [ ] Positive controls giữ chức năng hợp lệ và negative controls chặn đường không được phép.
- [ ] Risk acceptance có business approver, security reviewer, scope và expiry.
- [ ] Exception chỉ áp exact workload/namespace/digest/platform, không wildcard toàn fleet.
- [ ] VEX fixed/not_affected có trusted author, artifact subject, justification và evidence.
- [ ] Không dùng scanner unsupported/missing data để miễn trừ.
- [ ] Không tắt telemetry/admission hoặc deploy privileged Pod để xác minh CVE.
- [ ] Availability/DR và rollback risk của mitigation đã được review.
- [ ] Re-evaluate exception khi CVE intel, route, IAM hoặc runtime thay đổi.

### 39.6. Fix, deploy và chứng minh hoàn thành

- [ ] Sửa đúng layer: app library, OS package, CI builder, node/kernel/CRI hay control plane.
- [ ] Vendor fixed revision gồm distro/architecture được xác nhận.
- [ ] CI build source protected, attestations và image digest được lưu.
- [ ] SBOM/SCA/source scans cho final artifact/platforms được chạy lại.
- [ ] Signature/provenance subject đúng digest được approve.
- [ ] Registry promotion không làm mất artifact evidence; destination digest được verify.
- [ ] Canary app functionality, safe security regression và policy checks PASS.
- [ ] Admission/RBAC/NetworkPolicy negative tests vẫn DENY.
- [ ] Live production Pods, ReplicaSets, node platform, imageID được read back.
- [ ] Không còn affected image digests trong approved scope, kể init/sidecar/ephemeral.
- [ ] Node kernel patch có version/reboot/maintenance evidence, không lấy app scanner thay.
- [ ] Không đóng finding chỉ vì PR merged, CI PASS hoặc dashboard “rollout complete”.
- [ ] Rollback digest cũ có CVE/KEV/revocation assessment.
- [ ] Telemetry healthy, business SLO và incident evidence vẫn được bảo đảm.
- [ ] Closure ghi owner/reviewer/UTC/test references/residual risks.

### 39.7. Quy tắc an toàn cho lab và báo cáo

- [ ] Không chạy PoC/exploit, scanner trái phép, crypto miner hoặc kernel escape.
- [ ] Không tạo privileged/hostPath/debug Pods chỉ để chứng minh khả năng tấn công.
- [ ] Commands tùy chọn chỉ đọc trong đúng cluster/namespace được cấp quyền.
- [ ] `kubectl auth can-i` là current actor, không tự là quyền của app ServiceAccount.
- [ ] `--dry-run=client` không chứng minh server admission.
- [ ] Không dump Secret values, ServiceAccount tokens, environment variables hoặc dữ liệu khách hàng.
- [ ] Evidence được sanitize, phân quyền, mã hóa và retained theo policy.
- [ ] Sensor/permission gap phải ghi UNKNOWN, không xin cluster-admin chỉ để hoàn tất lab.
- [ ] Mọi threat-intel/score dùng nguồn và as-of date cụ thể.
- [ ] Chỉ tuyên bố fixed khi actual deployed artifact/runtime + tests đã được xác minh.

## 40. Những ngộ nhận dễ làm sai đánh giá lỗ hổng

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Scanner thấy CVE là production chắc chắn bị khai thác được.” | Finding cần đúng artifact/affected revision và preconditions/attack path thực. |
| “CVE là bằng chứng có attacker trong hệ thống.” | Vulnerability identifier không là incident evidence. |
| “CVSS 9.8 nghĩa 98% khả năng bị hack.” | CVSS là severity theo vector, không phải attack probability. |
| “EPSS 0.9 nghĩa 90% Pod này sẽ bị chiếm.” | EPSS mô hình hóa exploitation likelihood ở quy mô dữ liệu/vulnerability, không xác suất riêng của Pod. |
| “Không nằm trong KEV nghĩa chưa có exploit.” | KEV là danh mục có tiêu chí; absence không chứng minh không bị khai thác. |
| “CVE trong KEV chứng minh cluster tôi đã bị tấn công.” | Đây là threat activity signal; phải điều tra asset evidence. |
| “CVSS v4.0 8.0 có thể so số trực tiếp với v3.1 7.9.” | Version/vector/metric definitions khác; không so như cùng phép đo. |
| “Chỉ cần CVSS score để xếp backlog.” | Cần exposure, reachable paths, IAM/data impact, KEV/EPSS và active evidence. |
| “Cứ cộng CVSS × EPSS là có xác suất thực.” | Hai chỉ số có ý nghĩa khác; nhân đơn giản tạo false precision. |
| “Package được cài chắc chắn function vulnerable được gọi.” | Inventory ≠ code/input reachability. |
| “Tool không tìm thấy call graph là not_affected.” | Dynamic imports, reflection, plugins và coverage có thể thiếu. |
| “App không có Ingress thì attacker không đưa input vào được.” | Queue, object store, internal API, webhook hoặc compromised producer vẫn là đường vào. |
| “NetworkPolicy trong Git chắc đã chặn traffic.” | Cần live policy, CNI enforcement, policy interactions và tests. |
| “Một TCP timeout chứng minh NetworkPolicy deny.” | Target có thể down; cần positive/negative control với dummy targets. |
| “Kubernetes Namespace tự chặn cross-namespace network.” | Namespace scope API objects; data-plane controls là riêng. |
| “Non-root Pod không bị RCE.” | RCE có thể chạy quyền non-root và truy cập data/credentials được cấp. |
| “Drop ALL capabilities đảm bảo không có kernel exploit.” | Nó giảm privileges, nhưng process vẫn gọi permitted syscalls/shared kernel. |
| “Seccomp RuntimeDefault là một VM.” | Seccomp lọc syscalls; không tạo guest kernel. |
| “Pod sandboxed nên ServiceAccount có cloud-admin cũng an toàn.” | IAM/API access là boundary riêng, VM không chặn quyền đã cấp. |
| “App image scanner có thể xác minh host kernel đã patch.” | Kernel/CRI/VMM cần node/host/vendor evidence riêng. |
| “Node OS patch sẽ sửa library CVE trong app image.” | Library trong container cần rebuild/redeploy hoặc fix khác theo owner. |
| “Distroless image thì không có CVE.” | App binary, linked libraries và host kernel vẫn có thể vulnerable. |
| “Một SBOM đầy đủ nghĩa image không còn lỗ hổng.” | SBOM inventory, không thay advisory matching/scan/exploitability analysis. |
| “SBOM của build stage chính là final runtime SBOM.” | Multi-stage có thể đổi packages; đánh giá CI và runtime riêng. |
| “Build-only CVE không bao giờ rủi ro.” | CI builder có thể nhận untrusted inputs và có quyền push/sign artifacts. |
| “Scan tag stable lúc build là đủ cho deployment ngày sau.” | Tag mutable; phải scan/approve exact digest deploy. |
| “Scan linux/amd64 PASS nghĩa linux/arm64 PASS.” | Platform packages/manifests khác; per-platform scan và runtime mapping. |
| “OCI index digest và child digest luôn cùng một giá trị.” | Index chứa child descriptors; mỗi manifest có digest riêng. |
| “ImageID trả về phải đúng bằng string digest trong PodSpec.” | CRI/config/child/index semantics có thể khác; map theo platform/implementation. |
| “Container có CPE không match nên scanner chắc sai.” | Cần PURL/distro/package evidence; matching có giới hạn cả hai chiều. |
| “Upstream version vẫn thấp hơn fixed nên distro chắc affected.” | Distribution có thể backport fix trong release revision. |
| “Một package version text giống nhau nghĩa patch level giống nhau.” | Distro epoch/revision và vendor advisories quyết định fixed status. |
| “VEX not_affected là miễn xử lý vĩnh viễn.” | VEX có scope, signer, justification, config assumptions, expiry/review. |
| “VEX cho image A áp dụng cho mọi image cùng tag.” | VEX subject phải match exact artifact/product scope. |
| “Scanner unsupported nghĩa no vulnerabilities.” | Scanner coverage gap cần bổ sung source/SBOM/vendor review. |
| “Không thấy CVE trong image nghĩa không có node kernel risk.” | Shared host/kernel/runtime components nằm ngoài app image. |
| “Cùng CVE thì mọi services cùng priority.” | Exposure, data, IAM và business impact khác theo deployment. |
| “CVSS Base cao luôn phải patch trước mọi finding điểm thấp.” | KEV/exploit path và blast radius có thể khiến finding Base thấp hơn ưu tiên hơn. |
| “Một ServiceAccount name cho biết nó có bao nhiêu quyền.” | Phải kiểm Role/RoleBindings, automount, cloud IAM và API audit. |
| “`kubectl auth can-i` tự kiểm quyền của Pod ServiceAccount.” | Mặc định nó kiểm actor đang đăng nhập, không phải app SA. |
| “Có token được mount đồng nghĩa token đã bị dùng.” | Capability khác hành vi; cần audit và process evidence. |
| “WAF là bản vá của deserialization CVE.” | WAF có thể là mitigation giới hạn; patch vẫn cần khi phù hợp. |
| “Đóng route public loại hết input không tin cậy.” | Queue, internal API và object store có thể còn input đường khác. |
| “RCE trong Pod tự đồng nghĩa node root compromised.” | App execution ≠ confirmed host/kernel compromise. |
| “Một node privileged DaemonSet có mức risk như stateless API bình thường.” | Host/kernel/tenant blast radius có thể lớn hơn rất nhiều. |
| “Có RuntimeClassName Kata thì VM guest chắc tồn tại.” | Manifest là intent; cần CRI/VMM runtime evidence. |
| “Image đã ký là image không có CVE.” | Signature xác thực signer/subject, không chứng minh component an toàn. |
| “Image scanner PASS nghĩa code không có logic flaws.” | Scanner coverage thường là known-vulnerability/dependency issues. |
| “Sửa source code và merge PR là production đã patched.” | Phải build/sign/deploy và đối chiếu actual Pods/digests. |
| “CI scan image mới PASS nghĩa mọi Pods đã dùng image mới.” | Rollout có thể còn old replicas/architectures. |
| “Dashboard rollout complete bảo đảm imageID đúng.” | Dashboard/selector có thể sai; verify per-Pod runtime. |
| “Promotion sang registry khác không bao giờ đổi digest.” | Manifest/index rewrite có thể đổi exact subject và attestations. |
| “Kiểm một CPU architecture là đủ.” | Images đa kiến trúc có OS packages và fixes khác nhau. |
| “Canary function PASS chứng minh mitigation bảo mật PASS.” | Cần negative security tests và runtime state evidence. |
| “Negative test bị timeout nghĩa policy DENY.” | Timeout cũng có thể do endpoint down; cần positive control. |
| “Client-side dry-run chứng minh live Kubernetes admission.” | Không, cần server-side/authorized policy tests và live enforcement. |
| “PSA Restricted tự kiểm signature/SBOM/CVE.” | PSA kiểm Pod security fields; supply-chain admission là control khác. |
| “NetworkPolicy deny external thì Pod không thể đọc Secret mounted.” | Network filtering không giới hạn local filesystem/env credentials. |
| “Không chạy PoC thì không thể đánh giá exploitability.” | Vendor advisory, code/config, benign reachability và enforcement tests đủ cho nhiều triage decisions. |
| “Một exception cho image A tự áp cho mọi digest mới.” | Scope theo subject/release và có expiry/reapproval. |
| “Risk acceptance nghĩa vulnerability đã fixed.” | Finding còn tồn tại, chỉ có chấp nhận residual risk có hạn. |
| “Tạm tắt feature bằng Git config bảo đảm production đã tắt.” | Phải kiểm effective runtime config, mutation và change governance. |
| “Không có runtime alert nghĩa không có khai thác.” | Sensor gap/retention/missing detections khiến kết luận không chắc. |
| “Một API request bị 403 nghĩa attacker đã đọc dữ liệu.” | API audit denied chứng minh request bị từ chối tại layer đó. |
| “Pod có process lạ tự chứng minh CVE cụ thể bị dùng.” | Cần forensic root-cause evidence, không gán bừa CVE. |
| “Containment càng rộng càng an toàn.” | Có thể phá SLO/evidence; scope theo impact/IR authority. |
| “Xoá Pod ngay giúp đóng vulnerability.” | Controller có thể recreate old vulnerable image và evidence mất. |
| “Rollback về tag previous luôn là phương án an toàn.” | Tag mutable và digest cũ có thể chứa KEV; cần đánh giá. |
| “SLA emergency có nghĩa phải deploy patch không test.” | Emergency change vẫn cần risk-based compatibility/canary/negative tests. |
| “Một lỗ hổng chưa có fix thì không thể làm gì.” | Có thể disable feature, restrict access/IAM, isolate, monitor và exception timeboxed. |
| “Thiếu thông tin nên có thể để under_investigation vô thời hạn.” | Unknown phải có owner, due date, re-evaluation và mitigation khi cần. |
| “Không phải production thì build server không cần bảo mật.” | CI/registry/signing compromise có thể ảnh hưởng mọi production releases. |
| “Báo cáo càng nhiều CVE count càng chính xác.” | Ưu tiên số affected production workloads, attack paths và outcomes. |
| “Một finding CLOSED không cần evidence runtime.” | Phải trace fixed digest/node patch và test results đến actual deployment. |
| “Cùng một score thì remediation SLA giống nhau trong mọi environment.” | SLA phụ thuộc policy, business impact, threat và statutory/contract terms. |
| “Đã fixed hôm nay thì không bao giờ phải đánh giá lại.” | New CVEs, KEV/EPSS, topology, permissions và feature flags liên tục đổi. |

## 41. Câu hỏi ôn tập và đáp án định hướng

### 41.1. Artifact, SBOM và vulnerability intelligence

1. **Vulnerability khác scanner finding thế nào?** Vulnerability là lỗi cụ thể; finding là kết quả nhận diện tại thời điểm/tool/scope nhất định.
2. **CVE có chứng minh vulnerability đã bị khai thác không?** Không; cần runtime/incident evidence riêng.
3. **CWE mô tả điều gì?** Loại weakness/cause pattern, không nhất thiết là một vulnerability instance.
4. **Tại sao phải ghi scanner DB version/time?** Affected ranges/severity/metadata có thể cập nhật và làm scan results khác nhau.
5. **SBOM có chứng minh artifact không có CVE không?** Không; SBOM inventory và coverage tùy công cụ.
6. **PURL giúp gì khi mapping CVE?** Nhận dạng package ecosystem/name/version và qualifier để giảm matching nhầm.
7. **Vì sao full distro revision quan trọng?** Vendor có thể backport security fix mà upstream version text không đổi.
8. **Một package chỉ ở build stage có ảnh hưởng runtime Pod không?** Không tự động; phải đánh giá builder/CI risk riêng.
9. **Statically linked library có thể bị scanner bỏ sót không?** Có, tùy SBOM/source/binary analysis coverage.
10. **Tag `stable` có là artifact identity bất biến không?** Không, cần exact OCI digest.
11. **Image index khác child manifest thế nào?** Index tham chiếu platform manifests với digests riêng.
12. **Scan amd64 PASS có suy arm64 PASS không?** Không, package/build differences cần kiểm per-platform.
13. **Runtime imageID luôn trùng string digest PodSpec không?** Không, CRI identity semantics có thể dùng config/manifest/child.
14. **CVSS Base có đo xác suất exploit với Pod của bạn không?** Không, nó biểu thị severity theo metric vector.
15. **CVSS v3.1 và v4.0 có thể so điểm trần trụi không?** Không, version/metrics/algorithm khác nhau.
16. **EPSS mô tả gì?** Mô hình ước tính likelihood of exploitation trong horizon (thường 30 ngày), không là impact.
17. **KEV listing chứng minh điều gì?** Có evidence exploitation theo tiêu chí danh mục, không chứng minh hệ thống mình đã bị tấn công.
18. **Không có tên trong KEV chứng minh không bị khai thác không?** Không.
19. **Tại sao lưu EPSS/KEV as-of date?** Threat intelligence thay đổi và ảnh hưởng ưu tiên/exception.
20. **VEX not_affected cần gì?** Artifact-specific subject, trusted author, justification/evidence, conditions và review lifecycle.

### 41.2. Reachability, Kubernetes và rủi ro trong triển khai

21. **Component presence có bằng code reachability không?** Không; function có thể không được gọi hoặc chỉ bật qua optional feature.
22. **Một static call graph không thấy function đủ để ghi not_affected không?** Không, có dynamic imports/plugins/reflection và coverage limits.
23. **Input reachability là gì?** Attacker-controlled data có thể đi tới vulnerable function qua route/queue/storage.
24. **Không có Ingress public có nghĩa không có external-origin input không?** Không, queue, storage, partners hoặc internal principals vẫn mang input.
25. **NetworkPolicy trong Git đủ để kết luận deny thực không?** Không, phải kiểm live config/CNI/additive policies và tests.
26. **Tại sao positive control cần đi cùng negative network test?** Một timeout có thể do target down; phải chứng minh allowed path vẫn hoạt động.
27. **`kubectl auth can-i` kiểm quyền ai theo mặc định?** Actor hiện đang đăng nhập, không tự là ServiceAccount của Pod.
28. **ServiceAccount broad có thể tăng impact mà không cần kernel escape không?** Có, qua Kubernetes/cloud API.
29. **Non-root Pod có thể bị RCE không?** Có, RCE chạy quyền app process và vẫn có thể truy cập data/credentials.
30. **Seccomp RuntimeDefault có patch vulnerable library không?** Không, chỉ giảm syscall attack surface.
31. **Một Pod RCE có nghĩa host kernel compromised chưa?** Chưa; cần evidence của boundary breach riêng.
32. **HostPath hoặc runtime socket làm thay đổi blast radius thế nào?** Nó có thể lộ host files/daemon privileges và co-resident workloads.
33. **Kubernetes Namespace có là security boundary vật lý hay kernel không?** Không.
34. **PSA Restricted có kiểm CVE/SBOM/image signature không?** Không, đó là controls khác.
35. **Pod image có init/native sidecar/ephemeral containers cần scan riêng không?** Có, mỗi executable image có artifact identity riêng.
36. **Cùng CVE trên public API và internal offline worker có priority luôn bằng nhau không?** Không, exposure/input/impact khác.
37. **Vì sao cần kiểm effective feature flag trong production?** Git default có thể bị override/mutate hoặc drift ở runtime.
38. **Network deny có làm application Secret mounted biến mất không?** Không, process vẫn có thể đọc Secret theo file/env privileges.
39. **Vulnerability ở Linux host kernel xử lý bằng gì?** Node/kernel/vendor update và mitigations, không chỉ rebuild app image.
40. **Vulnerability của app binary xử lý bằng node reboot có đủ không?** Không, cần patch/rebuild/redeploy artifact affected.

### 41.3. Ưu tiên, mitigation, remediation và evidence

41. **Hard gate có vai trò gì?** Escalate theo active exploitation/public reachability/critical impact trước khi chấm điểm tùy ý.
42. **Vì sao không nhân CVSS×EPSS thành một risk probability?** Metrics không cùng ý nghĩa và chưa calibrated cho asset cụ thể.
43. **CVE ở privileged node agent có thể nguy hiểm hơn app bình thường vì sao?** Host/kernel/tenant blast radius và capabilities lớn.
44. **Một waiver có phải bản vá không?** Không, đó là timeboxed risk acceptance với residual risk.
45. **Mitigation cần kiểm điều gì?** Control enforcement, positive/negative tests, scope, owner, expiry và bypass paths.
46. **WAF có chắc chặn mọi exploit của parser không?** Không, chỉ có thể giảm một nhóm paths/inputs.
47. **Vendor backport fixed cần bằng chứng gì?** Distro advisory, full package release/architecture và affected/fixed mapping.
48. **VEX signed có tự áp dụng cho digest mới không?** Không, phải khớp subject/scope và conditions.
49. **Một PR merge có nghĩa production fixed không?** Không; cần build, scan, attest, deploy và runtime readback.
50. **Scan image mới PASS có nghĩa mọi replicas đều patched không?** Không, old Pods/architectures có thể còn chạy.
51. **Canary positive tests khác negative security tests thế nào?** Positive giữ chức năng hợp lệ; negative chứng minh đường không được phép bị chặn.
52. **Client dry-run có chứng minh Kubernetes admission không?** Không, client-only test không phải live server enforcement.
53. **Khi rollout có hai arm64 Pods còn old digest, có được đóng finding không?** Không khi affected scope gồm các Pods đó.
54. **Rollback về tag `previous` có an toàn mặc định không?** Không, tag mutable và digest cũ có thể bị revoke/CVE.
55. **Tại sao evidence phải có UTC và source version?** Để tái tạo assessment và phát hiện dữ liệu/triage thay đổi.
56. **Một scanner không hỗ trợ static dependencies có được ghi clean không?** Không, đó là coverage gap.
57. **Khi nào chuyển từ vulnerability triage sang IR?** Khi có credible incident indicators/unauthorized actions hoặc risk gate theo policy.
58. **Một API audit 403 chứng minh unauthorized access thành công không?** Không, nó chứng minh request bị từ chối ở layer đó.
59. **Closure report phải chứa gì?** Affected scope, fixed digest/revision, actual runtime proof, positive/negative tests, owner và residual risk.
60. **Nguyên tắc lớn nhất của đánh giá theo bối cảnh là gì?** Chứng minh từ CVE/component tới artifact đang chạy, preconditions/attacker access, impact và fix thực; không dựa score hoặc scanner count đơn độc.

## 42. Tài liệu tham khảo, sơ đồ tổng hợp và kết luận

### 42.1. Vulnerability identifiers, severity và threat intelligence

Các liên kết dưới đây dùng để kiểm definitions, vector/schema và methodology của các nguồn. Khi áp dụng vào môi trường thật cần lấy **dữ liệu hiện hành**, lưu as-of timestamp và kiểm vendor advisory ứng với sản phẩm cụ thể.

- [CVE Program](https://www.cve.org/) — CVE IDs, records và lifecycle.
- [CWE — Common Weakness Enumeration](https://cwe.mitre.org/) — taxonomy của weakness types.
- [NIST National Vulnerability Database (NVD)](https://nvd.nist.gov/) — CVE metadata, CVSS và references; dữ liệu/score có thể cập nhật.
- [FIRST CVSS](https://www.first.org/cvss/) — nguyên tắc scoring và versions.
- [FIRST CVSS v3.1 Specification](https://www.first.org/cvss/v3.1/specification-document) — Base/Temporal/Environmental metrics.
- [FIRST CVSS v4.0 Specification](https://www.first.org/cvss/v4.0/specification-document) — Base/Threat/Environmental/Supplemental framework.
- [FIRST EPSS](https://www.first.org/epss/) — exploit-prediction scores, data access and methodology.
- [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — authoritative KEV catalog; kiểm publication/added date và product scope.
- [OSV — Open Source Vulnerabilities](https://osv.dev/) — ecosystem advisories và vulnerability API.
- [GitHub Advisory Database](https://github.com/advisories) — package ecosystem advisories; đối chiếu trusted vendor data.

**Cách dùng:** Không dùng một CVSS Base label để thay thế exploit context. Một finding có thể có điểm từ nhiều nguồn; nên ghi source/vector/version. EPSS theo ngày và KEV membership được đánh giá cùng thời điểm, không suy cho incident evidence riêng.

### 42.2. SBOM, VEX, image identity và supply-chain integrity

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest, image index, descriptors, digests và platform selection.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry manifests/artifact distribution.
- [SPDX](https://spdx.dev/) — SBOM/license/security component inventory ecosystem.
- [CycloneDX](https://cyclonedx.org/) — SBOM/BOM and related capabilities.
- [CycloneDX VEX](https://cyclonedx.org/capabilities/vex/) — vulnerability exploitability exchange.
- [OpenVEX Specification](https://github.com/openvex/spec) — machine-readable VEX statements và subject applicability.
- [CISA — SBOM](https://www.cisa.gov/sbom) — SBOM concepts, guidance and ecosystem.
- [SLSA Specification](https://slsa.dev/spec/) — build provenance and supply-chain assurance.
- [Sigstore Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) — verify signed OCI subject/key/identity/issuer and attestations.

**Cách dùng:** Kết nối SBOM/VEX/signatures với **exact product/image digest**, platform và trusted author. Một claim `fixed` hoặc `not_affected` cho phiên bản khác không tự áp dụng cho live Pods.

### 42.3. Kubernetes security context và policy

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tag/digest/imagePullPolicy và image behavior.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod scope và containers.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — runAs, capabilities, seccomp, LSM and privilege controls.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted fields and policy boundaries.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/warn/audit behavior.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API privileges and scope.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI-dependent ingress/egress policy and semantics.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL, bindings and admission actions.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — mutating/validating webhooks, failure behavior and subresources.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit for actor/verb/resource/result and timelines.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debug container image/subresource.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — runtime handler, scheduling and overhead.

**Cách dùng:** Pod/Policy manifests là intent. Để xác minh mitigation/runtime cần kiểm live API objects, policy scope/bindings, Node/CRI enforcement, cloud IAM/NetworkPolicy, không chỉ `helm template` hoặc source Git.

### 42.4. Host/node, container isolation và incident response

- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI process/capabilities/namespaces/seccomp configuration.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Linux privilege model.
- [Linux namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) — namespaces và shared kernel constraints.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — syscall filtering.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — container image, registry, orchestrator, runtime, host risks.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response integrated with risk management.
- [MITRE ATT&CK — Containers](https://attack.mitre.org/matrices/enterprise/containers/) — technique taxonomy for threat modeling/detection, not proof that activity occurred.
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — Govern, Identify, Protect, Detect, Respond and Recover processes.

Đối với distro security trackers (Debian, Ubuntu, Red Hat, Alpine, SUSE...), tra đúng distro/release/full package revision và vendor errata; không dùng bảng upstream version để phủ nhận backport. Với managed Kubernetes/cloud, xem provider security bulletins và lịch upgrade thực.

### 42.5. Bản đồ quyết định tổng hợp

```mermaid
flowchart TD
    DISC["Finding/advisory + as-of metadata"] --> ID["Verify purl, distro revision, OS/arch, OCI digest"]
    ID --> MAP["Map exact image to real Pods, node, CI builder"]
    MAP --> REACH{"Can relevant attacker reach affected code/feature?"}
    REACH -->|"Unknown"| INVEST["Owner investigation + timeboxed risk mitigation"]
    REACH -->|"No, verified"| VEX["Scoped VEX/not affected or reduced exposure evidence"]
    REACH -->|"Yes/credible"| IMPACT["Pod privileges, SA/cloud IAM, data, host, tenant blast radius"]
    IMPACT --> INTEL["CVSS version + EPSS/KEV as-of + runtime evidence"]
    INTEL --> PRIOR["Hard gates + policy priority and owner"]
    PRIOR --> FIX["Correct layer patch or controlled mitigation"]
    FIX --> BUILD["Build/SBOM/scan/sign/promote exact digest"]
    BUILD --> CAN["Canary positive/negative security tests"]
    CAN --> LIVE["All platforms/Pod UIDs/imageIDs/node versions readback"]
    LIVE --> CLOSE["Close with reviewer, evidence, residual risks and recheck"]
    INVEST --> PRIOR
    VEX --> CLOSE
    CLOSE --> WATCH["Monitor new threat intel and deployment changes"]
    WATCH --> DISC
```

Sơ đồ diễn tả **trình tự quyết định**, không là một bộ tool có sẵn. Các trường “UNKNOWN” cần owner và thời hạn; lưu bằng chứng trước khi đóng finding.

### 42.6. Bảy nguyên tắc cần ghi nhớ

**Một — Từ artifact thật, không từ nhãn scanner.** Xác nhận full package/distro release, SBOM, OCI digest, architecture và Pod/Node hiện chạy. Registry tag, một bản scan builder hoặc dashboard CI không đủ để kết luận production affected/fixed.

**Hai — Severity khác exploitability và business risk.** CVSS cung cấp vector severity; EPSS/KEV/threat intel cung cấp tín hiệu về exploitation; reachability/identity/data/controls mới quyết định deployment-specific urgency. Những dữ liệu này cần as-of timestamp.

**Ba — Cần một đường tấn công có điều kiện, không chỉ một CVE row.** Code path, attacker input, network/auth, feature flag, runtime privileges, ServiceAccount/cloud IAM và asset impact phải được mô tả cùng evidence/unknowns.

**Bốn — Kiểm lỗ hổng đúng tầng.** App dependency sửa ở artifact; host kernel/CRI sửa ở node/provider; builder vulnerability sửa ở CI. Multi-stage/multiarch và init/sidecars làm phạm vi phức tạp hơn.

**Năm — Mitigation phải có proof, expiry và owner.** WAF/NetworkPolicy/disabled feature chỉ giảm risk khi thực sự enforce. VEX/exception là claim có subject/trust và review lifecycle, không phải xoá CVE khỏi thế giới.

**Sáu — Một bản vá chỉ hoàn tất khi chạy thực.** Từ source tới signed image, registry promotion, canary, live Pod imageID và per-platform checks cần liên kết. PR/CI PASS không thay production readback; rollback cũ cũng cần risk approval.

**Bảy — Khi thấy hành vi trái phép, chuyển đúng sang IR.** Scanner finding không phải compromise; runtime anomaly không tự chứng minh root cause CVE; confirmed unauthorized action cần scoped containment, evidence preservation, credential scope remediation và hậu kiểm.

### 42.7. Kết luận

**Đánh giá lỗ hổng trong bối cảnh triển khai thực tế là một quá trình suy luận dựa trên bằng chứng từ package đến tài sản bị ảnh hưởng, không phải việc đếm số CVE có điểm cao.** Một báo cáo đáng tin phải trả lời: lỗ hổng thật sự ảnh hưởng package/version/distro nào; image nào, platform nào, Pod hay node nào đang dùng; attacker có đường vào và tiền điều kiện gì; runtime quyền nào làm tăng tác động; có thông tin KEV/EPSS hoặc dấu hiệu exploitation nào; và biện pháp nào đã được kiểm chứng chứ không chỉ được cấu hình.

Trong **DEVSECOPS_CONTAINER_SECURITY**, chuỗi kiểm chứng nên được duy trì liên tục: **inventory/signed SBOM → vendor advisory/CVSS/EPSS/KEV → exact OCI digest + runtime mapping → reachability and attack path → privilege/IAM/data blast radius → policy-based priority → patch/mitigation có owner → build-scan-sign-promote-deploy → all-Pod/platform/node readback → regression test và threat re-evaluation**.

**Câu hỏi chốt:** *“Không chỉ CVE này có điểm bao nhiêu, mà phiên bản nào đang chạy ở đâu, attacker đến được phần code nào, tài sản nào có thể bị ảnh hưởng, và bằng chứng nào chứng minh bản sửa thật sự đã tới mọi workload trong phạm vi?”*
