# Đánh giá nhà cung cấp image, runtime và dịch vụ container

> **Bối cảnh:** Đây là bài Knowledge thuộc chương **Quản trị bảo mật** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt quá trình build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, đặc quyền Linux, secrets, Pod/Kubernetes policy, giám sát runtime và ứng phó sự cố. Bài này trả lời câu hỏi: **làm sao đánh giá một nhà cung cấp image, runtime hoặc dịch vụ container bằng rủi ro, bằng chứng và khả năng vận hành, thay vì chỉ dựa trên thương hiệu hay một chứng chỉ?**

**Nguyên tắc trung tâm:** Quyết định tin cậy nhà cung cấp không thể rút gọn thành “registry uy tín”, “image có ít CVE”, “runtime được dùng rộng rãi” hoặc “cloud provider có chứng nhận”. Phải kiểm tra **đúng artifact/digest, đúng đường cung ứng, đúng trust boundary, đúng trách nhiệm vận hành, bằng chứng cập nhật được, điều khoản phản ứng sự cố và cách thoát khỏi phụ thuộc**. Phân biệt **nhà cung cấp có công bố kiểm soát** với **người dùng đã cấu hình và xác minh kiểm soát đang có hiệu lực**.

> **Quy tắc thực hành an toàn:** Tên `registry.example.invalid`, `supplier-a`, các digest `sha256:REPLACE_WITH_...`, domain, chi phí, SLA, điểm số và evidence ID trong bài là **dữ liệu giả để học**, không phải đánh giá nhà cung cấp thực tế. Chỉ thử trên image/registry/cluster sandbox được cấp quyền, không gửi secret hoặc dữ liệu khách hàng cho dịch vụ quét công cộng; không cài/thay runtime, controller, CNI, admission hay chuyển Kubernetes cluster production. Mọi lệnh `kubectl`/`docker`/`cosign`/`syft`/`grype` chỉ là mẫu để tự thực hành với artifact đã được duyệt, không được hiểu là chúng đã chạy hoặc đã kiểm chứng trong bài viết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt các loại nhà cung cấp: **publisher/base image**, builder/CI/registry/scanner, **container runtime/sandbox runtime**, dịch vụ Kubernetes được quản lý, nền tảng CaaS/PaaS và nhà cung cấp hạ tầng phụ trợ.
2. Vẽ trust boundaries từ source code và dependencies tới OCI artifact, registry, node runtime, Kubernetes API và cloud services.
3. Phân loại mức trọng yếu theo mức tin cậy của code, quyền runtime, sensitivity dữ liệu, multi-tenancy, độ phơi lộ mạng và mục tiêu RTO/RPO.
4. Xác định các **điều kiện loại trừ (hard gates)** trước khi dùng điểm số để so sánh nhà cung cấp.
5. Thu thập và đánh giá bằng chứng về provenance, SBOM, image signatures, reproducibility/attestations, security advisories, patch cadence, EOL, license và support.
6. Kiểm tra đặc tính runtime: hỗ trợ OCI/CRI, cách tách kernel/VM, sandbox isolation, host hardening, privileged control-plane access, compatibility, audit và quy trình cập nhật.
7. Đánh giá dịch vụ registry, build, scanning, managed Kubernetes theo IAM, encryption/KMS, network isolation, audit, patch responsibility, incident notification, DR và backup.
8. Phân biệt cam kết trong hợp đồng/chứng nhận với phạm vi kiểm soát và bằng chứng ở môi trường của chính tổ chức.
9. Thiết kế **RFI/RFP question bank**, evidence register, responsibility matrix và mô hình chấm điểm có trọng số, exceptions và quyền phê duyệt.
10. Thực hiện các kiểm chứng **chỉ đọc và an toàn** trên image digest, metadata, attestations, node runtime inventory, Pod images và registry access.
11. Lập kế hoạch kiểm soát rủi ro nhà cung cấp sau mua: tái đánh giá, CVE disclosure, SLA/SLO, diễn tập sự cố, migration/exit và lock-in.
12. Hoàn thành các lab sandbox, bảng đánh giá mẫu, checklist nghiệm thu và báo cáo khuyến nghị có điều kiện.

## 2. Tình huống mở đầu: ba lời hứa và một rủi ro chung

Một doanh nghiệp sắp triển khai API xử lý giao dịch. Nhóm kiến trúc đưa ra ba phương án:

- **Phương án A:** Dùng base image từ publisher quen thuộc, build ứng dụng trong CI nội bộ, đưa vào private registry và vận hành trên Kubernetes tự quản.
- **Phương án B:** Dùng dịch vụ container/Kubernetes được quản lý, nhà cung cấp hứa “hạ tầng bảo mật và tự vá”.
- **Phương án C:** Dùng image/runtime/registry đóng gói bởi một vendor bên thứ ba với dashboard vulnerability scanning tích hợp.

Sales materials của cả ba đều nói “enterprise-grade security”. Tuy nhiên:

- Ở A, doanh nghiệp tự chịu trách nhiệm nhiều hơn về node OS, CRI, CNI và cluster upgrades, nhưng có khả năng kiểm soát đường build/digest cao.
- Ở B, nhà cung cấp có thể quản lý control plane và một số thành phần node, nhưng ứng dụng, RBAC, IAM workload, network policy và secrets có thể vẫn thuộc doanh nghiệp.
- Ở C, công cụ scan có thể xuất báo cáo đẹp nhưng vendor không bảo đảm source provenance, SBOM đầy đủ, thời hạn vá CVE hoặc cách xuất dữ liệu để rời dịch vụ.

**Quyết định đúng** không phải mặc định chọn A/B/C. Cần xây ma trận trách nhiệm, thu **bằng chứng cho phiên bản và dịch vụ thực sự được chào**, tìm hard gates, kiểm trade-off và chỉ chấm điểm sau khi các điều kiện tối thiểu đạt.

### 2.1. Câu hỏi có thể làm thay đổi kết quả

| Câu hỏi | Vì sao quan trọng |
|---|---|
| Ai kiểm soát base image và ký digest phát hành? | Xác minh nguồn artifact và điều kiện chống supply-chain tampering |
| Ai vá kernel/runtime/CNI và trong bao lâu? | Rủi ro escape/isolation phụ thuộc node stack, không chỉ image |
| Registry/CI secrets nằm ở đâu, ai có quyền push/deploy? | Quyền push image độc hại có thể làm các lớp runtime protection mất ý nghĩa |
| Dữ liệu/log/backup có đi qua tenant/region/vendor khác không? | Privacy, residency, retention, subpoena/access policy |
| Có thể xuất image, manifests, keys/identities, events và backup ra khỏi vendor? | Tránh lock-in hoặc không khôi phục được khi outage/exit |
| Khi vendor bị compromise, notification và containment hoạt động thế nào? | MTTD/MTTR, chuỗi bằng chứng, quyền freeze deploy và rotate |

## 3. Phân loại nhà cung cấp: đừng gộp vào một ô “container platform”

| Loại nhà cung cấp | Sản phẩm/điểm tiếp xúc | Rủi ro nổi bật | Ví dụ bằng chứng cần |
|---|---|---|---|
| **Image publisher** | OCI base/application images | Provenance mơ hồ, dependency dễ tổn thương, tag mutable, EOL | Publisher identity, digest, SBOM, signature, advisory/patch history |
| **Image builder/CI** | Build runner, toolchain, workflow, provenance | Credential exfiltration, poisoned builds, artifact substitution | Build identity, isolation, attestation, runner patching, retention |
| **Container registry** | Push/pull, auth, storage, replication | Registry account takeover, tag overwrite, public exposure | IAM, immutable tags, audit, encryption, availability/restore |
| **Scanner/SBOM service** | Dependency inventory, CVE report | False negative, stale feed, source/data leakage | Coverage, database freshness, data handling, re-scan process |
| **OCI runtime/CRI distribution** | containerd, CRI-O, runtime shims/runc | Kernel boundary, runtime CVEs, host privilege, compatibility | Supported version, advisories, default isolation, patch/test cadence |
| **Sandbox/runtime-isolation provider** | gVisor, Kata Containers, VM-based isolation | Compatibility trade-offs, VM/kernel/hypervisor boundary, escape risk | Architecture, supported syscalls/OS, limitations, performance tests |
| **Managed Kubernetes/CaaS** | API/control plane, nodes, networking, upgrades | Shared responsibility ambiguity, cluster admin, region/tenant boundaries | SLA, patch ownership, IAM/network/audit/DR, isolation architecture |
| **Secrets/KMS/observability add-on** | Keys, tokens, logs, policies, agents | Data access, privilege escalation, opaque trust and retention | Cryptographic controls, permissions, data residency, event integrity |

Các công cụ mã nguồn mở không nhất thiết có một “vendor” duy nhất. Cần phân biệt **upstream project**, **downstream distributor**, **commercial support provider**, **hosting operator** và **tổ chức triển khai**; họ có quyền và SLA khác nhau.

### 3.1. Một dịch vụ có thể làm nhiều vai trò

Một cloud provider có thể bán registry, managed Kubernetes, CI, image scanning, key management và logging. Không tự coi “đã duyệt nhà cung cấp X” nghĩa là mọi **dịch vụ X** được duyệt với cùng mức rủi ro. Mỗi service, region, tenancy mode, support tier và feature configuration là một đối tượng đánh giá riêng.

### 3.2. Đối tượng đánh giá phải định danh được

~~~yaml
assessment_id: SUP-CONTAINER-2026-EXAMPLE
supplier_legal_entity: "Example Supplier Ltd (illustrative)"
service: "Managed Kubernetes + Registry"
regions: ["lab-region"]
tenant_model: "shared-control-plane / dedicated-nodepool (to verify)"
contract_and_sla_version: "draft-x"
product_version: "specific runtime/platform release to verify"
customer_workload: "internal-api; synthetic test data"
evidence_as_of: "YYYY-MM-DD"
security_owner: "platform-security"
procurement_owner: "vendor-management"
status: "PENDING_EVIDENCE"
~~~

**Không** chỉ ghi “dùng cloud A” hay “dùng image Python” rồi chấm điểm bảo mật; phải biết repository, tag/digest, publisher, product edition, feature set và thời điểm xét.

## 4. Ranh giới tin cậy trong chuỗi cung ứng container

~~~text
         Source repository + dependencies
                     |
                     v
     CI builder / runners / secret issuance
                     |
                     v
  OCI image + SBOM + provenance + signatures
                     |
                     v
   Registry: IAM, immutability, retention, audit
                     |
                     v
  Kubernetes admission / deployment controllers
                     |
                     v
  Node kernel / containerd-CRI-O / OCI runtime
                     |
                     v
    Pod: identity, filesystem, mounts, network
                     |
                     v
     Data, keys, cloud APIs, downstream users
                     |
                     v
       Logs, detection, IR, backup, recovery
~~~

**Trust boundary** tồn tại ở mỗi chỗ artifact, danh tính hoặc quyền quản trị được chuyển giao:

1. **Source → Builder:** Vendor có thể đọc source/CI secrets không? Build có cách ly workloads của khách hàng khác?
2. **Builder → Artifact:** Có chứng cứ artifact digest đến từ đúng workflow/commit, không bị thay sau build?
3. **Artifact → Registry:** Ai có quyền push, tag overwrite, delete, replicate và thay access policies?
4. **Registry → Cluster:** Admission có verify digest/signature/trust identity hay chỉ kéo image theo tag?
5. **Cluster → Node/runtime:** Ai vá kernel/shim/CNI; Pod có thể tạo privileged/hostPath/runtime socket không?
6. **Runtime → Cloud/data:** Workload identity, metadata service, egress, secrets và shared volumes được giới hạn thế nào?
7. **Telemetry → SIEM/IR:** Log có chứa secrets/PII không, ai có quyền xóa, vendor có thể ngăn xuất forensic evidence không?

### 4.1. Rủi ro không cộng tuyến tính

Một vendor có runtime sandbox rất mạnh nhưng cho người dùng pull unsigned image, mount Docker socket và dùng cluster-admin mặc định sẽ vẫn có blast radius lớn. Ngược lại, image được ký tốt nhưng chạy trên host kernel chưa vá và admission mở quyền cao vẫn rủi ro. Đánh giá **hệ thống ghép** chứ không chỉ từng thành phần.

## 5. Quy trình quản trị vòng đời nhà cung cấp

~~~mermaid
flowchart LR
    A["Nhu cầu / scope"] --> B["Asset & risk tier"]
    B --> C["Hard gates"]
    C --> D{"Đủ bằng chứng?"}
    D -- "Chưa" --> E["HOLD / yêu cầu tài liệu"]
    D -- "Đủ" --> F["Technical & contract review"]
    F --> G["PoC sandbox + safe checks"]
    G --> H["Score + residual risk"]
    H --> I{"Authorized approval?"}
    I -- "Không" --> E
    I -- "Có" --> J["Onboard + continuous monitoring"]
    J --> K["Reassess / renew / exit"]
~~~

### 5.1. Các trạng thái quyết định

| Trạng thái | Ý nghĩa |
|---|---|
| **NOT_EVALUATED** | Chưa có scope/bằng chứng; không được tự kết luận “an toàn” |
| **PENDING_EVIDENCE** | Nhà cung cấp cần cung cấp tài liệu, mẫu artifact hoặc trả lời câu hỏi |
| **FAIL_HARD_GATE** | Một điều kiện bắt buộc không đạt; không đưa vào production tương ứng |
| **CONDITIONAL_APPROVAL** | Chỉ được triển khai trong scope/risk tier cụ thể, kèm compensating control và hạn khắc phục |
| **APPROVED** | Đạt cổng bắt buộc và đã có phê duyệt theo mức rủi ro |
| **SUSPENDED/QUARANTINED** | Có sự cố hoặc bằng chứng mới khiến việc dùng tiếp cần dừng |
| **RETIRED/EXITED** | Đã chuyển dữ liệu/workloads/keys, chấm dứt quyền và hợp đồng |

Không đánh đồng “đã hoàn thành questionnaire” với **APPROVED**: câu trả lời chưa được xác minh, artifact còn EOL hoặc không có quy trình vá phải được ghi như rủi ro chưa xử lý.

### 5.2. Tầng đánh giá theo rủi ro

- **Tier 1 — Critical:** Runtime có quyền node/cluster, shared multi-tenant control plane, image phục vụ Internet-facing app nhạy cảm, KMS/registry deploy production. Cần evidence sâu, contractual SLAs, PoC và exit test.
- **Tier 2 — High:** CI/build service, scanner có quyền đọc private source, registry ứng dụng nội bộ quan trọng, vendor policy controller. Cần technical reviews + limited PoC + periodic reassessment.
- **Tier 3 — Moderate:** Image chỉ xử lý synthetic/batch không nhạy cảm, sandbox utilities không có quyền cao. Vẫn cần provenance, digest, license/patch basics và time-bound approval.

Tier là **khung tham khảo**, không phải phân loại pháp lý. Quy định nội bộ, dữ liệu thuộc ngành được điều tiết, jurisdiction và incident impact có thể nâng tier.

## 6. Đánh giá rủi ro có hệ thống trước khi chấm điểm

### 6.1. Các biến đầu vào

| Yếu tố | Thấp | Trung bình | Cao |
|---|---|---|---|
| Loại workload | Synthetic CI test | Dịch vụ nội bộ | Production internet-facing, multi-tenant |
| Quyền vendor/agent | Chỉ đọc metadata | Read registry/workload | Push/deploy, cluster-admin, access to keys |
| Dữ liệu | Không có dữ liệu thật | Dữ liệu nội bộ | PII, tài chính, khóa bí mật, dữ liệu chịu điều tiết |
| Blast radius | Một namespace sandbox | Một cluster/region | Nhiều regions, node/runtime/control plane |
| Khả năng thoát | OCI standard + export ready | Phụ thuộc API riêng một phần | Artifact/data/keys chỉ nằm trong vendor |
| Khả năng khôi phục | RTO/RPO và backup tested | Có runbook chưa diễn tập | Vendor outage kéo dài không có phương án |
| Tính minh bạch | Source/provenance/advisories rõ | Chỉ cung cấp bằng NDA | Không thể kiểm cấu hình, vá, incident |

### 6.2. Risk statement phải đủ ba thành tố

> **Nếu** vendor build runner bị chiếm quyền và có quyền ký/push production image, **thì** attacker có thể phát hành digest không đáng tin và được admission cho phép, **dẫn đến** compromise nhiều Pods; rủi ro được giảm bằng signer identity verification, separation of duties, immutable image reference, restricted push scope và runtime admission.

Mẫu: **nguyên nhân/sự kiện** → **đường dẫn tấn công/impact** → **kiểm soát + bằng chứng** → **residual risk + owner**. Tránh ghi chung chung “rủi ro supply chain: medium” nếu không mô tả đường dẫn và assumptions.

### 6.3. Phân biệt vulnerability count và exposure

Số CVE của một image chưa đủ để so sánh hai publisher vì công cụ, OS distro, feed freshness, image size và package inventory có thể khác. Cần xem:

- Vulnerability applicability, severity, exploitability, internet exposure, known exploited status (nếu có), affected workloads.
- Patch availability, fix latency và service-level commitment.
- Chất lượng VEX/false-positive triage và quyền truy cập advisory.
- Cách giữ artifact cũ trong registry và policy chặn tái triển khai.

Image “0 critical CVE” từ một scanner thiếu feed có thể rủi ro hơn image có minh bạch issue tracker và bản sửa nhanh. Không dùng điểm scan như thước đo duy nhất.

## 7. Hard gates: điều kiện không thể “bù” bằng điểm số

Một quy trình mua sắm dễ sai khi cho điểm mạnh về giá và tính năng bù cho thiếu quyền kiểm soát artifact hoặc rủi ro dữ liệu không chấp nhận được. Vì vậy cần **hard gates** tách khỏi weighted score.

### 7.1. Bảng hard gates theo loại dịch vụ

| Gate bắt buộc | Áp dụng | Bằng chứng kỳ vọng | Khi không đạt |
|---|---|---|---|
| Xác thực publisher/organization và đường phân phối image | Image/registry | Official domain/repo, maintainer identity, release/digest provenance | HOLD/REJECT artifact không có chủ thể đáng tin |
| Bảo đảm artifact bất biến/định danh digest | Image/build/registry | Digest/OCI manifest; policy chống tag substitution | Không deploy production bằng tag mơ hồ |
| Kiểm soát push/sign/deploy tách vai trò | CI/registry/platform | IAM matrix, signer controls, audit logs | Không dùng cho release critical |
| Quy trình security advisories và hỗ trợ patch đang hoạt động | Image/runtime/node | EOL policy, supported releases, CVE disclosure, patch path | Loại trừ EOL không có approved containment |
| Có cơ chế least-privilege và audit quyền quản trị | Runtime/managed service | RBAC/IAM, access logs, break-glass controls | Không cấp production admin access |
| Dữ liệu, secret và backup có phạm vi sử dụng hợp lệ | Hosted services | DPA/contract, subprocessors, region, retention/deletion, encryption access | HOLD nếu vi phạm policy/pháp lý |
| Trách nhiệm shared responsibility và IR notification rõ | Managed services | RACI, support matrix, incident contact, notification terms | Không đưa dữ liệu nhạy cảm |
| Có kế hoạch recover/export hoặc đường thoát khả thi | Critical platform | Restore evidence, export interfaces, exit test | Không phụ thuộc duy nhất vendor nếu không thể phục hồi |

**Chú ý:** Không nhất thiết buộc mọi upstream open-source image có cùng cơ chế chữ ký như một commercial supplier. Nếu hệ sinh thái không có publisher signature, tổ chức có thể xây đường **vendor-neutral verified mirror/rebuild + private signing + admission + risk acceptance**. Gate thực chất là **có chuỗi xác thực nguồn artifact phù hợp tier và khả năng chặn artifact không tin cậy**, không tự áp một công cụ cụ thể cho tất cả vendors.

### 7.2. Phân biệt FAIL với PENDING

- **FAIL:** Vendor xác nhận không hỗ trợ audit logs dù service production buộc phải có audit; data processing vi phạm chính sách; release đã EOL mà không có biện pháp được chấp thuận.
- **PENDING:** Vendor chưa gửi tài liệu penetration test hoặc chỉ có bản SOC report cũ; cần bổ sung, không chấm “0” như chắc chắn FAIL và cũng không chấm “5” như đã đạt.
- **CONDITIONAL:** Một feature chưa có nhưng tổ chức kiểm soát được bằng private network isolation/extra monitoring, có owner, scope, expiry và plan; phải có người phê duyệt risk.

### 7.3. Bản thân hard gate cũng phải đo được

Không viết gate “vendor an toàn” hoặc “compliant” vì không có tiêu chí kiểm. Ví dụ thay bằng:

> “Mỗi image production được triển khai theo immutable digest và được policy xác thực signer/workflow identity phù hợp; nếu không có publisher signature thì phải dùng trusted internal rebuild/mirror đã được ký, với exception hết hạn được phê duyệt.”

**Bằng chứng đạt:** policy definition + denied sample trong sandbox + release digest + audit record, không chỉ PDF mô tả tính năng.

## 8. Thẩm định tính minh bạch và độ tin cậy của bằng chứng

### 8.1. Thang bằng chứng

| Mức | Loại bằng chứng | Cần làm thêm |
|---|---|---|
| E0 — Marketing | Slide, website “secure by design”, logo chứng chỉ | Chỉ dùng để khởi tạo câu hỏi |
| E1 — Tự khai | Questionnaire có chữ ký, security whitepaper | Kiểm tính nhất quán và thời hạn |
| E2 — Tài liệu độc lập | SOC report, audit certificate/phạm vi, pen-test summary | Đọc scope/exceptions, không suy rộng |
| E3 — Artifact thực | SBOM, signed digest, provenance, release notes, CVE history | Verify cryptographically và kỹ thuật |
| E4 — Test trong sandbox | Admission deny, image verification, access audit, restore/exit PoC | Lưu command, version, kết quả, negative control |
| E5 — Vận hành theo thời gian | Patch history, SLO incidents, follow-up findings, recurring monitoring | Tái đánh giá định kỳ và sau incident |

Không chấm “có SOC 2” là đủ nếu phạm vi báo cáo không gồm dịch vụ/region đang mua, kỳ đánh giá đã cũ, hoặc có qualifications ảnh hưởng kiểm soát quan trọng. **Chứng chỉ là đầu vào**, không phải thay thế technical verification.

### 8.2. Evidence register chuẩn

~~~yaml
assessment_id: SUP-CONTAINER-2026-EXAMPLE
evidence_id: EVID-IMAGE-004
control: "artifact-identity-and-provenance"
supplier_service: "registry + image build (sandbox scope)"
claim: "release images have trusted provenance"
source: "signed OCI digest + attestation, supplier-provided"
verification:
  method: "verify trusted identity and digest binding"
  tool_version: "record exact version"
  observed: "PASS | FAIL | INCONCLUSIVE"
scope:
  artifact_digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  environment: "sandbox"
evidence_timestamp: "YYYY-MM-DDTHH:MM:SSZ"
redacted_archive_ref: "controlled-audit-storage-reference"
reviewer: "platform-security"
expiry_or_recheck: "YYYY-MM-DD"
exceptions: []
~~~

### 8.3. Bằng chứng còn hạn theo đúng phạm vi

Cần hỏi: “Bằng chứng này áp dụng cho **release này**, **platform edition này**, **region này**, **managed node mode này** hay chỉ một tài liệu chung?” Một bản audit 12 tháng trước không chứng minh pipeline hiện tại chưa đổi; một signed digest không chứng minh signer key vẫn còn được tin cậy nếu khóa bị lộ.

### 8.4. Kiểm tính độc lập

Khi nhà cung cấp vừa build, ký, tự scan và tự cấp “pass”, cần xem có independent reviewer hoặc customer-controlled admission/verification hay không. Các control có thể do vendor cung cấp nhưng **quyền approve/sign/deploy và khóa xác minh** không nên phụ thuộc một người/identity duy nhất cho critical release.

## 9. Đánh giá nhà cung cấp image: nguồn gốc và đường cập nhật

### 9.1. Câu hỏi “ai phát hành?” có nhiều lớp

OCI image có thể có:

- Repository namespace và registry hostname.
- Publisher/organization identity và tài liệu hỗ trợ.
- Source repository, Git tag/commit, release workflow.
- Base image và các dependency transitive.
- Image manifest/index digest, signatures, attestations, SBOM.
- License, support/EOL policy và vulnerability advisories.

**Không thể khẳng định publisher chỉ vì image chứa nhãn `maintainer` hoặc có tên organization tương tự vendor.** Labels là metadata do image author kiểm soát; phải nối với kênh phân phối và chữ ký/attestation đã xác thực.

### 9.2. Các nguồn thường gặp và câu hỏi khác nhau

| Nguồn | Điểm cần xác minh |
|---|---|
| Official upstream/vendor repository | Repo thực sự do publisher quản lý? Có policy patch/EOL? Artifact provenance? |
| Community-maintained image | Ai có quyền merge/push, bus factor, vulnerability response, release reproducibility? |
| Internal golden base image | Ai rebuild từ upstream, kiểm dependency/licenses, ký digest, rotate key? |
| Cloud marketplace image/catalog | Đây là artifact nào, publisher thật, ai chịu support và patch? |
| Artifact được copy/mirror từ vendor | Digest có giữ nguyên, verify trước mirror, tên registry mới có làm mất trust chain không? |
| Image build trong CI bên thứ ba | Runner isolation, source checkout integrity, cache poisoning, credential policy? |

### 9.3. Khi nào “Official” chưa đủ?

Một image có thể nằm trong official-looking repo nhưng:

- Đã EOL.
- Không còn bản vá cho package cần thiết.
- Tag bị thay đổi theo thời gian.
- Multi-arch image có manifest khác nhau giữa architectures.
- Một plugin/extension không do publisher ban đầu kiểm soát.
- Entrypoint/privilege mặc định không phù hợp production.

Quy trình thẩm định đánh giá đúng **image digest + base components + release support**, không chỉ logo.

### 9.4. Dùng digest thay tag làm đơn vị phê duyệt

~~~text
registry.example.invalid/vendor/service:2026.12
        ^ có thể là tag mutable; không chứng minh nội dung

registry.example.invalid/vendor/service@sha256:<immutable-digest>
        ^ định danh OCI manifest/index bytes; vẫn phải verify nguồn
~~~

Digest giải quyết bài toán **nội dung nào** được triển khai, nhưng chưa trả lời **nội dung ấy do ai tạo, kiểm gì, và có còn an toàn không**. Cần provenance + signature/attestation + scan/patch policy.

### 9.5. Multi-architecture và runtime mapping

OCI image index chứa manifests theo `os/architecture` (ví dụ Linux amd64, arm64). Tổ chức có thể phê duyệt index digest nhưng runtime trên từng node chạy platform-specific manifest khác nhau. Đối chiếu image index → manifest digest theo platform → observed Pod `imageID`; tránh kết luận drift vì so index và manifest như hai vật giống nhau.

## 10. Bằng chứng kỹ thuật về image, SBOM và chữ ký

### 10.1. Registry manifest và metadata

Các lệnh dưới đây chỉ là ví dụ **read-only** cho image công khai hoặc tài khoản registry đã được cấp phép. Thay `APPROVED_IMAGE_REFERENCE` bằng reference thật; tool availability và syntax phải kiểm theo version.

~~~bash
# Có Docker CLI + buildx, truy vấn metadata manifest từ registry.
docker buildx imagetools inspect APPROVED_IMAGE_REFERENCE

# Có skopeo; không pull/run image trên host, đọc registry manifest.
skopeo inspect --raw docker://APPROVED_IMAGE_REFERENCE

# Nếu image đã được pull trên Docker host lab:
docker image inspect APPROVED_IMAGE_REFERENCE \
  --format '{{.Id}} {{json .RepoDigests}} {{.Os}}/{{.Architecture}}'
~~~

Một field `RepoDigests` rỗng ở local image hoặc không truy cập được registry không tự chứng minh publisher xấu; đó là **evidence gap**, cần chọn nguồn xác minh khác được duyệt. Không pull image không tin cậy về host production để “xem thử”.

### 10.2. Xác minh chữ ký với trust root đúng

Ví dụ key-based verification khi organization **đã xác minh fingerprint/public key qua kênh độc lập**:

~~~bash
# Chỉ trên environment test có cosign và public key đã được phê duyệt.
cosign verify --key /path/to/approved-publisher.pub \
  registry.example.invalid/vendor/image@sha256:REPLACE_WITH_REAL_DIGEST
~~~

**Quan trọng:** “verify thành công” bằng một public key tải cùng nơi không đáng tin với image không giải quyết bootstrapping trust. Trong keyless flow, phải kiểm cả certificate identity (issuer/subject), transparency log/bundle policy và workflow identity đúng version của Cosign/Sigstore. Chữ ký chứng minh signer đã ký digest; **không chứng minh image không có CVE hoặc vendor không thể bị compromise**.

### 10.3. SBOM thực chất là gì?

SBOM (ví dụ SPDX/CycloneDX) là inventory components/dependencies. Nhà cung cấp cần:

- SBOM gắn với exact image digest và đúng platform.
- Package names/versions, ecosystem, identifiers/licensing, dependency relations.
- Timestamp/build context và cách cập nhật khi base/dependencies đổi.
- Document limitations: static linking, vendored code, native binaries, OS packages.
- Cách truy vấn lại SBOM sau khi có CVE mới, không chỉ scan tại build time.

### 10.4. Ví dụ tạo SBOM/scan trong sandbox

~~~bash
# Sandbox only: dùng image đã được chọn và có quyền truy cập.
syft APPROVED_IMAGE_REFERENCE -o spdx-json
grype APPROVED_IMAGE_REFERENCE
~~~

Output dạng JSON có thể chứa internal package names/source paths; không gửi public scan SaaS nếu NDA/Data policy không cho phép. Scanner phải có vulnerability DB cập nhật và phù hợp OS/package ecosystem; một kết quả “0 vulnerabilities” cần kèm tool version, feed timestamp, exclusions và SBOM coverage.

### 10.5. Provenance và SLSA

Build provenance nên trả lời:

1. Artifact digest nào được build?
2. Source revision/repository là gì?
3. Ai/chủ thể nào kích hoạt hoặc phê duyệt build?
4. Builder/workflow identity và dependencies là gì?
5. Attestation được ký bởi identity nào, verification policy ở đâu?
6. Có reproducibility/isolated runner và bảo vệ secrets/caches không?

SLSA cung cấp khung nâng cao integrity trong supply chain; **không chấm “SLSA level X” nếu không đối chiếu phiên bản specification và toàn bộ điều kiện của level/track đó**. Một provenance document tự khai nhưng không verify signature có giá trị hạn chế.

### 10.6. VEX, advisory và “không bị ảnh hưởng”

Vendor có thể cung cấp VEX hoặc triage giải thích package tồn tại nhưng CVE không exploitable trong cấu hình cụ thể. Cần kiểm:

- Affected product/version/digest scope.
- Reason và supporting evidence; giả định runtime có đúng không?
- Status có được cập nhật khi threat intelligence mới xuất hiện?
- Có temporary mitigation và SLA fix không?

Không tự bỏ CVE “false positive” chỉ vì vendor có một statement không có bằng chứng.

## 11. Khả năng vá, lịch hỗ trợ và vòng đời image

### 11.1. Ba thời gian phải tách

| Mốc | Ý nghĩa |
|---|---|
| Discovery / public advisory | CVE được công bố hoặc nhà cung cấp biết issue |
| Fix/build available | Publisher phát hành image/patch thay thế |
| Customer deploy complete | Workload thật dùng artifact mới; digest cũ không còn serving |

Vendor chỉ kiểm soát được một phần. Một báo cáo “patch issued trong 48 giờ” không nghĩa khách hàng đã vá fleet trong 48 giờ.

### 11.2. Mẫu yêu cầu security response

~~~text
P0 known exploitation:
  supplier notification / mitigations: contractual targets
  fixed artifacts availability: documented target and exceptions
  customer rollout: customer-owned incident plan

P1 exploitable critical:
  advisory and patch channel with supported versions
  agreed restoration / remediation SLO

P2 medium/low:
  regular maintenance cadence + re-scan and backlog
~~~

Không coi các mốc này là SLA mặc định của mọi vendor; cần ghi giá trị **được ký kết**, tính từ mốc nào, phạm vi services nào, miễn trừ gì và biện pháp khi vi phạm.

### 11.3. Câu hỏi liên quan EOL và LTS

- Support policy của image version: release cadence, EOL date và extended support?
- Runtime/base OS versions bị giới hạn bởi host compatibility nào?
- Nếu dependency upstream EOL thì vendor fork/maintain thế nào?
- Patch có backward-compatible API/config không?
- Có signed advisories, CVE IDs, VEX, release notes và regression guides?
- Khi version bị thu hồi/revoked, người dùng được thông báo và ngăn deploy ra sao?

### 11.4. Đo hiệu quả vá bằng lịch sử

Chọn một số advisory gần đây trong **phạm vi sản phẩm**, đo thời gian publisher có fix, sự rõ ràng của release notes, test matrix và phản hồi support. Tránh chọn một vài case thuận lợi hoặc so CVE khác mức độ ảnh hưởng mà không chuẩn hóa.

### 11.5. Rủi ro lưu trữ image cũ

Private registry có thể còn vulnerable digests vì deployment rollback, offline nodes hoặc retention. Cần **deny-deploy/quarantine** theo image trust policy, inventory affected workloads và thời hạn gỡ; không xóa ngay artifacts cần forensic hoặc hỗ trợ rollback hợp pháp.

## 12. License, IP, open-source governance và reproducibility

### 12.1. License không đồng nghĩa bảo mật

SBOM/license scan giúp xác định obligations, nhưng license “permissive” không chứng minh source an toàn; license “copyleft” cũng không tự chứng minh vendor kém bảo mật. Tổ chức cần review legal/compliance riêng, đồng thời duy trì technical security gates.

### 12.2. Câu hỏi pháp lý/kỹ thuật

- License cho base image, bundled package, commercial extensions, runtime driver và third-party scanner?
- Có quyền mirror/cache/rebuild nội bộ, phát hành lại artifact, tạo offline backup?
- Có export restrictions/jurisdiction hoặc entitlement renewal làm workload ngừng chạy?
- Ai có quyền dùng dữ liệu đã upload để train/model improvement hoặc phân tích?
- Vendor có nghĩa vụ thông báo OSS CVE/vi phạm IP và cung cấp security fixes?
- Có quyền audit hoặc tiếp cận cần thiết trong incident response không?

### 12.3. Bus factor và sức khỏe dự án OSS

Nếu upstream dự án ít maintainer, issue backlog lớn hoặc release không đều, distributor thương mại có thể cung cấp patch support; yêu cầu chứng cứ fork management, CVE process, security policy và changelog. GitHub stars/downloads không thay thế những câu hỏi này.

### 12.4. Reproducible builds và quyền kiểm độc lập

Khả năng rebuild image từ source đã công bố và so digest (khi deterministic build được thiết kế) hoặc so build provenance/functional behavior là lợi thế. Tuy nhiên không phải build nào cũng reproducible byte-for-byte (timestamps, toolchain, remote dependencies); nhà cung cấp phải mô tả giới hạn, pin dependencies và bằng chứng thay thế.

## 13. Đánh giá container runtime: chuẩn OCI, CRI và điểm đặc quyền

### 13.1. Phân biệt lớp API và implementation

| Lớp | Vai trò | Ví dụ, không phải thứ hạng bảo mật |
|---|---|---|
| OCI image spec | Format image layers/manifest | OCI-compliant registries và image tooling |
| OCI runtime spec | Định nghĩa thực thi container | `runc` và implementations phù hợp |
| CRI | Kubernetes API tới container runtime | containerd CRI, CRI-O |
| Runtime daemon/shim | Quản lý lifecycle, images, namespaces, cgroups | containerd, CRI-O, runtime shims |
| Low-level container runtime | Tạo/chạy process và isolation OS | runc, crun và các runtime implementations |
| Sandbox isolation layer | Bổ sung kernel/VM boundary theo implementation | gVisor, Kata Containers và mô hình tương tự |
| Orchestrator | Schedule, rollout, policy và control plane | Kubernetes distribution/managed service |

**Cần tránh hai hiểu lầm:** (1) “CRI-compliant” không tự chứng minh runtime có isolation mạnh hay đã vá; (2) Docker Engine có thể dùng containerd/runc bên dưới, nhưng Docker API/daemon không phải **CRI interface mặc định** mà kubelet cần. Container runtime phải được đánh giá theo **phiên bản, build/distribution và cách cấu hình**.

### 13.2. Định nghĩa ranh giới kỹ thuật

Các Linux containers thông thường dùng namespaces, cgroups và capabilities nhưng **chia sẻ host kernel**. Container sandbox như gVisor có cơ chế kernel syscall interception/sandbox khác; Kata Containers sử dụng lightweight VMs/hypervisor theo cấu hình. Không gộp các giải pháp vào một điểm “cách ly = 5” mà không kiểm:

- Host/guest kernel boundary và hypervisor/virtualization prerequisites.
- Syscall/API compatibility, device/GPU, filesystem, network và storage performance.
- Cách triển khai sandbox trên Kubernetes (RuntimeClass handler/runtime configuration).
- Host integration channels và quyền truy cập files/network/metadata.
- Vendor patch cadence cho kernel, hypervisor, runtime shim và agent.
- Tiêu chuẩn security advisories, regression tests và fuzzing.

**Không tuyên bố** một sandbox ngăn được mọi loại container escape; cần threat model cụ thể, version hỗ trợ và evidence.

### 13.3. Câu hỏi thẩm định runtime

1. Dòng sản phẩm và version nào được hỗ trợ chính thức trên Linux distribution/kernel/CRI cụ thể?
2. Runtime có phụ thuộc privileged daemon/socket, hostPID, host filesystem hay một agent toàn node không?
3. Quyền mặc định khi tạo Pod/container? Có bảo đảm drop capabilities, seccomp, LSM, non-root và read-only mounts không?
4. Có cách giới hạn hoặc ngăn workloads gọi runtime API và mount `/var/run`/`/run/containerd` không?
5. Có hỗ trợ rootless/user namespaces hoặc VM isolation phù hợp môi trường không?
6. Runtime logs/audit events cho create/start/exec/stop có đủ correlation identifiers không?
7. Vendor phát hành security patches cho runtime, shim, host integration theo SLA nào?
8. Có thể rollback/up/downgrade mà không phá Kubernetes workload/persistent storage không?
9. Có chính sách support multi-architecture, cgroups v2, SELinux/AppArmor, GPU và Windows nodes không?
10. Khi runtime service bị lỗi hoặc bị chiếm quyền, cơ chế containment và recovery như thế nào?

### 13.4. Đừng chỉ dựa vào namespace/cgroups

Một runtime share host kernel có thể đủ cho workloads cùng mức tin cậy trên dedicated nodes đã harden, nhưng không tự tạo security boundary tương đương VM cho arbitrary hostile code. Phải đánh giá capability/privileged/hostPath/network/identity, node segregation và sandbox choice theo sensitivity. Với các workload đòi hostile multi-tenancy, xem xét kernel boundary mạnh hơn, node/VM/cluster dedicated.

### 13.5. RuntimeClass là chỉ báo routing, không phải chứng nhận

Kubernetes RuntimeClass trỏ tới handler do CRI/runtime trên nodes hỗ trợ. Có resource `RuntimeClass` không đồng nghĩa mọi node có handler, sandbox phù hợp hay workload chạy với mode mong muốn. Test theo **Pod runtimeClassName, node placement, runtime logs và observed isolation**. Đừng chạy thử kernel escape để “chứng minh” boundary.

## 14. Kiểm chứng runtime và node inventory bằng Kubernetes (chỉ đọc)

### 14.1. Điều kiện

Cluster lab được cấp quyền `get/list` nodes, RuntimeClasses và Pods. Không cần cluster-admin; tạo read-only role chuyên dụng nếu tổ chức yêu cầu. Các lệnh sau không mutate resources nhưng vẫn có thể lộ host information; không đăng output public.

~~~bash
# Kiểm tra context trước khi thu thập evidence.
kubectl config current-context
kubectl auth can-i list nodes
kubectl auth can-i list runtimeclasses.node.k8s.io

# Bản tổng hợp runtime và node OS/kernel từ API.
kubectl get nodes -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,KUBELET:.status.nodeInfo.kubeletVersion,KERNEL:.status.nodeInfo.kernelVersion,OS:.status.nodeInfo.osImage'

# RuntimeClass objects (nếu có quyền và cluster đã định nghĩa).
kubectl get runtimeclass -o wide

# Một Pod test: runtimeClassName, image ref và node thực tế.
kubectl -n supplier-eval-lab get pod rv-supplier \
  -o jsonpath='{.spec.runtimeClassName}{" / "}{.spec.nodeName}{" / "}{.spec.containers[0].image}{"\n"}'
~~~

**Giới hạn bằng chứng:** `containerRuntimeVersion` được kubelet báo qua Node status, không chứng minh tất cả low-level shims/plugins đã vá hay cách ly đúng. RuntimeClass handler có thể không tồn tại trên mọi node; Pod được schedule sai node có thể fail dù object tồn tại. Node OS/kernel inventory là **dữ liệu cần bảo vệ**, không dùng để fingerprint cluster không được cấp quyền.

### 14.2. Kiểm tra Pods dùng runtimeClassName

~~~bash
# READ-ONLY: danh sách Pods và RuntimeClass selector.
kubectl -n supplier-eval-lab get pods \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,RUNTIMECLASS:.spec.runtimeClassName,PHASE:.status.phase'
~~~

Trường trống có thể nghĩa sử dụng default runtime handler. Không suy “trống = runc” nếu distribution không công bố default. Thu runtime config/version từ platform owner và xác minh theo vendor docs.

### 14.3. Kiểm tra security baseline

~~~bash
# READ-ONLY: policy review trên Pod lab được duyệt.
kubectl -n supplier-eval-lab get pod rv-supplier -o yaml
kubectl -n supplier-eval-lab get networkpolicy
kubectl -n supplier-eval-lab get serviceaccount
~~~

Xem `securityContext`, volumes, `hostNetwork`, `automountServiceAccountToken`, AppArmor/seccomp settings, image references và KSA. **Không tạo privileged Pod để test runtime trong bài**. Nếu thông tin không hiển thị ở API, cần bổ sung vendor/runtime attestation hoặc sandbox host evidence có ủy quyền; không tự sửa node filesystem.

### 14.4. Quy tắc đánh giá

| Câu hỏi | PASS khi |
|---|---|
| Runtime version được nhận diện? | Node runtime/CRI version và nguồn bản phát hành được ghi |
| Version trong support window? | Có vendor/upstream policy, EOL date và evidence |
| Node isolation phù hợp? | Threat model, RuntimeClass/host config và policy được kiểm chứng |
| Security controls có hiệu lực? | Pod/admission/identity/network controls đúng trên lab |
| Runtime patches được quản lý? | Có owner/SLA, canary node plan và rollback path |
| Telemetry/IR đủ? | Log/events/node monitoring, security alert và forensic export |

## 15. Đánh giá sandbox runtime: đừng mặc định mạnh hơn là tốt hơn

### 15.1. Các phương án có đánh đổi khác nhau

| Phương án | Mục tiêu | Đánh đổi cần kiểm |
|---|---|---|
| Linux process isolation thông thường | Hiệu năng/compatibility cao với container workloads | Shared host kernel, cần hardening và workload trust |
| User-space kernel/sandbox (ví dụ gVisor) | Giảm tiếp xúc trực tiếp giữa container syscalls và host kernel | Syscall/device/network compatibility, overhead, observability |
| MicroVM/VM-based sandbox (ví dụ Kata Containers) | Kernel/VM boundary riêng cho container/workload theo setup | Virtualization, startup/memory overhead, storage/network/GPU support |
| Dedicated VM/node/cluster | Tách failure/trust domains bằng compute boundary | Chi phí, orchestration/maintenance và policy complexity |

Không dùng bảng để xếp một sản phẩm luôn “an toàn nhất”; security boundary là thuộc tính **architecture + version + config + threat model**.

### 15.2. Bộ kiểm thử tương thích trong sandbox

- Container startup time, memory/CPU overhead và sandbox quotas.
- Read/write volumes, filesystem ACL/mode, ephemeral/CSI storage.
- DNS, service discovery, CNI/NetworkPolicy và sidecar integration.
- Container process signals, probes, graceful shutdown.
- Seccomp/LSM/user namespaces và identity semantics có thực thi đúng.
- Telemetry (Falco/Tetragon/eBPF) có được hỗ trợ và nhìn thấy workloads không.
- Crash, node drain, runtime upgrade, rollback và incident evidence path.

Mỗi test có **expected result + negative control + environment/version**. Không chạy exploit để so sánh mức bảo vệ; dùng policy/capability review và vendor-supported conformance/security regression tests.

### 15.3. Câu hỏi về multi-tenancy

Nếu vendor quảng cáo “secure multi-tenancy”, cần làm rõ:

1. Tenant A và tenant B có chia sẻ host kernel, network, storage, control plane hay key store không?
2. Isolation boundary nào được enforce bởi hypervisor/kernel/virtualization layer?
3. Metadata service và cloud credential flow có tách tenant không?
4. Runtime image/plugin update có thể ảnh hưởng nhiều tenants đồng thời không?
5. Incident response có khả năng isolate tenant/node pool mà không mất dữ liệu tenant khác?

Không lấy “namespace isolation” làm thay thế VM boundary nếu chạy mã của tenants không tin cậy trong cùng kernel.

## 16. Đánh giá Managed Kubernetes và CaaS

### 16.1. Shared responsibility phải viết theo feature

| Lớp | Nhà cung cấp có thể quản lý | Khách hàng thường cần quản lý/xác minh |
|---|---|---|
| Control plane | API server/etcd/control plane availability và patches, tùy offer | Kubernetes RBAC, API exposure, admission, audit config/options |
| Worker nodes | Managed node OS/CRI/CNI/upgrade tùy mode | Node pools, placement, rollout safety, host access, upgrades khi self-managed |
| Workloads | Scheduler/runtime orchestration service | Application images, Pod security, KSA, probes, resource limits |
| Networking | Underlay/VPC/CNI components tùy product | NetworkPolicy/ingress/egress, TLS, service mesh/WAF configuration |
| Identities | Cloud IAM/KMS primitives | Least privilege roles, OIDC trust, serviceaccount mapping, secret rotation |
| Secrets/data | Provider-managed storage/encryption services theo contract | Secret lifecycle, app-level encryption, database security, retention |
| Monitoring | Managed logs/metrics options | Bật audit, chọn retention, alerts, incident owner và redaction |
| Backup/DR | Managed snapshots/restore tooling tùy service tier | Policy RPO/RTO, data backups, test restores, runbooks |

Từ “có thể” ở bảng là **có chủ ý**: chi tiết thay đổi theo managed/autopilot/self-managed node, cloud/provider, support tier và region. Phải đọc shared-responsibility statement **đúng sản phẩm và phiên bản**.

### 16.2. Câu hỏi security architecture

- API server có public endpoint không? Có private connectivity, IP restrictions, MFA/break-glass controls?
- etcd/secrets encryption at rest: provider-managed hay customer-managed keys, ai có quyền decrypt/rotate?
- Control plane logs/audit: có bật được không, cấu hình stage/retention/threat detection ra sao?
- Node OS/CRI patch schedule, emergency CVE response, node pool release channels là gì?
- Multi-tenancy: control plane, host nodes, storage, network và cluster admin boundaries?
- Admission và Pod Security Standards/ValidatingAdmissionPolicy có support ở version/mode này không?
- KSA → cloud IAM workload identity, token projection/OIDC audience và credential isolation thế nào?
- NetworkPolicy enforcement engine, egress visibility và cluster-local service restrictions ra sao?
- Có quyền xem node runtime versions, event logs và export forensic evidence trong incident không?
- SLA loại trừ các trường hợp nào; có ảnh hưởng single region/zone/node pool failure không?

### 16.3. Không suy từ availability SLA sang security SLA

“Control-plane availability 99.95%” (số ví dụ) không cho biết thời gian vá CVE, thông báo compromise, phản hồi incident, API log retention hay backup restore RTO. Yêu cầu **điều khoản tách biệt** và đo bằng chứng thật theo từng nghĩa vụ.

### 16.4. Managed ≠ tự động hardened

Provider có thể vận hành control plane an toàn nhưng khách hàng vẫn:

- Cho mọi Pod dùng `default` ServiceAccount với token có quyền quá rộng.
- Mở `0.0.0.0/0` ingress/egress.
- Deploy mutable tags/unsigned images.
- Bật privileged/hostPath/runtime socket cho một ứng dụng.
- Không bật audit logging hoặc không cấu hình alert routing.
- Giữ secret plaintext trong ConfigMap/logging.

Vì thế PoC phải gồm **cấu hình thực tế của khách hàng**, không chỉ câu trả lời từ vendor.

## 17. Đánh giá registry, CI/build và scanning services

### 17.1. Registry security

| Control | Câu hỏi đánh giá | Evidence |
|---|---|---|
| Identity/authorization | Push/pull/admin phân tách tới repository/tag/digest? | Role matrix, deny test sandbox |
| Image immutability | Tag overwrite được chặn hoặc audit? Digest retention? | Policy/config + test giới hạn |
| Signature/attestation | OCI referrers/artifact support; signer identity verified? | Verified digest + metadata |
| Network | Private endpoints, allowlists, TLS/mTLS, egress restrictions? | Architecture, endpoint policy |
| Encryption/KMS | Storage encrypted và keys/customer controls? | Contract/config, key lifecycle |
| Audit | Ai push/delete/retag/pull, timestamp và source identity? | Redacted audit log trong lab |
| Resilience | Multi-region replication, outage handling, backup restore? | Runbook, tested recovery evidence |
| Lifecycle | Retention, soft delete, legal hold, quarantine/deny-deploy? | Policy, deletion/rollback semantics |

**Cảnh báo:** Image deletion hoặc tag immutability không tự ngăn deploy image đã nằm trong node cache hoặc OCI digest được tham chiếu trực tiếp. Admission/registry policy cần kiểm theo deployment/runtime path thực tế.

### 17.2. CI/build service isolation

- Runner là hosted shared hay dedicated? Mức tách filesystem, kernel, cache, logs và network giữa builds?
- Workflow được bảo vệ bằng code owners, signed commits/branch protection khi cần?
- Secrets cấp theo thời gian ngắn, OIDC workload identity hay static tokens? Có permission scopes?
- Ai được approve production signing/deploy? Có separation of duties?
- Dependencies/remote build actions được pin digest/commit, verification ra sao?
- Artifacts/provenance gắn digest, builder identity, source revisions và policy?
- Build logs có thể rò token, internal source, registry credentials không?
- Vendor xử lý runner compromise và invalidated build attestations thế nào?

### 17.3. Scanner/SBOM as a service

Kiểm scanner được hỗ trợ những ecosystem nào (Linux distros, Windows packages, JVM, Python, Go, native binaries, container OS), thời điểm cập nhật vulnerability feeds, report format, VEX support, triage workflow và re-scan cadence. Một báo cáo CVE chỉ có số lượng mà thiếu evidence package/version/fix không đủ đóng remediation.

### 17.4. Data boundary của dịch vụ quét

Nếu upload private image/SBOM/source tới scanner bên ngoài:

- Dữ liệu đã được phép gửi chưa? Có sensitive files trong image layers không?
- Nhà cung cấp lưu source/layers/SBOM trong bao lâu, có train AI hay chia subprocessors không?
- Có lựa chọn scan tại chỗ/air-gapped/ephemeral agent không?
- Có encryption, customer key, audit truy cập và data deletion verification không?

Đối với dữ liệu nhạy cảm, hãy ưu tiên **kiểm chứng trong sandbox hoặc scanner local/on-prem được phê duyệt**. Không dùng tài khoản SaaS cá nhân để upload private image phục vụ lab.

### 17.5. Cách tránh vendor tạo blind spot

Nếu một vendor cung cấp đồng thời registry, scanner, admission và alert, chỉ một lỗi vendor hoặc quyền admin bị chiếm có thể vô hiệu hóa nhiều lớp. Tách **control-plane identities**, lưu independent audit, giữ trusted artifact manifests outside service và có external alert/recovery channels theo criticality.

## 18. Identity, secrets, network, logs và privacy theo shared responsibility

### 18.1. Danh tính máy quan trọng hơn tài khoản dashboard

Kẻ tấn công chiếm CI token có quyền `push`, Kubernetes controller identity có quyền `update deployments` hoặc cloud role có quyền `decrypt` có thể làm hỏng chuỗi kiểm soát dù con người đều bật MFA. Đánh giá:

- Human accounts: SSO/MFA, session lifetime, JIT admin, break-glass approval.
- Machine identities: OIDC federation, short-lived credentials, audience, issuer, repository/workflow binding.
- Registry push vs pull, repository-scoped roles, signature key access.
- Kubernetes RBAC và cloud IAM permissions, namespace/resource scoping.
- Vendor support remote access, impersonation, emergency access logs.
- Offboarding: revoke identities/keys/token trust relationships khi đổi vendor.

### 18.2. Ví dụ mô hình least privilege

~~~text
Release CI identity:
  allow: push approved repository after review
  allow: sign exact built artifact digest
  deny: read production secrets/customer data
  deny: cluster-admin and cloud account admin

Production workload identity:
  allow: pull approved image digest
  allow: narrowly scoped data API if needed
  deny: push/delete registry artifacts
  deny: update Deployment, mutate KMS keys

Vendor support identity:
  allow: read sanitized diagnostic evidence by approval
  deny: standing production shell, unlimited database access
~~~

Không xem đây là mẫu IAM policy executable; mỗi cloud/registry có resource actions riêng. Đối với critical workloads, còn cần bảo vệ supply-chain trust roots và emergency token rotation.

### 18.3. Network boundary và remote support

- Registry private endpoint hay public TLS? Có egress proxy/allowlist?
- Builder hosted có truy cập private source, VPC, packages, container network và metadata APIs không?
- Managed Kubernetes API có private control plane support và audit tất cả privileged access không?
- NetworkPolicy có được enforce bởi CNI thật, không chỉ resource YAML tồn tại?
- Vendor remote support mở inbound tunnel hay agent có outbound persistent connection? Ai giám sát và revoke?
- Logs/telemetry có chứa token, image labels, sensitive command lines hay PII?

### 18.4. Phân loại dữ liệu với nhà cung cấp

| Loại dữ liệu | Ví dụ | Mức thận trọng |
|---|---|---|
| Public artifacts | Open-source image public | Kiểm IP/license/provenance |
| Internal metadata | Image names, SBOM, CVE reports | Có thể tiết lộ tech stack/vulnerability footprint |
| Confidential source | Private repository/code, build logs | Cần DPA/access/encryption/retention |
| Highly sensitive | KMS keys, private certificates, production secrets, customer PII | Mặc định không upload ra external service nếu chưa có phê duyệt rõ |
| Security evidence | Incident logs, suspicious binaries, node kernel versions | Access restrictions, secure forensic storage và chain of custody |

Không coi SBOM “chỉ là danh sách package” nên có thể gửi cho bất kỳ vendor: nó có thể phơi lộ thành phần, version và attack surface của hệ thống.

### 18.5. Dữ liệu xuyên biên giới và nhà thầu phụ

Ghi rõ service region, vùng lưu backup/log/support access, subprocessors, replication location, legal transfer mechanism và xóa dữ liệu sau hợp đồng. Tránh tuyên bố pháp lý chung cho mọi quốc gia; yêu cầu legal/privacy đánh giá theo jurisdiction và phân loại dữ liệu thực tế.

## 19. Bảo đảm vận hành, SLA/SLO và ứng phó sự cố

### 19.1. Những thứ cần hợp đồng hóa và đo

| Nhóm | Câu hỏi quan trọng |
|---|---|
| Availability | SLA tính trên API, registry pull, cluster control plane hay toàn workload? Exclusions? |
| Security patch | Critical CVE notification và fixed release timelines theo mức độ rủi ro? |
| Incident notice | Vendor phải thông báo trong thời hạn nào, qua kênh nào, kể từ mốc “biết sự cố” nào? |
| Incident cooperation | Log, timeline, evidence, contacts, forensics, breach scope và legal hold? |
| Recovery | Backup schedule, restore test, multi-zone/region RTO/RPO? |
| Service change | API/runtime versions, deprecated features, breaking changes, notice period? |
| Data rights | Data export, copy, audit, deletion/retention và chứng thực xóa? |
| Security controls | Access logs, MFA, IAM federation, encryption/keys, pen-test reports, DPA? |
| Liability/support | Escalation tiers, remedy/credits, exclusions và quyền audit theo tier? |

**SLA availability khác với SLA security response.** Không dùng một chỉ số “uptime tốt” làm bằng chứng vendor xử lý CVE hoặc breach nhanh.

### 19.2. Ma trận trách nhiệm ứng phó

| Hoạt động | Supplier | Khách hàng | Phải thống nhất |
|---|---|---|---|
| Phát hiện compromise CI/vendor account | Giám sát và báo incident phía vendor | Giám sát release/pull/cluster behavior | Alert sharing, notification timing |
| Thu hồi key/signing identity | Vendor ký của họ | Khách hàng khóa trust/admission tương ứng | Key revocation, digest quarantine |
| Vá container runtime | Vendor/distribution cung cấp patch | Khách hàng rollout node nếu self-managed | Version, patch SLA, canary path |
| Khôi phục registry/cluster | Vendor phục hồi service theo hợp đồng | Khách hàng phục hồi deploy manifests/data | RPO/RTO, offsite backups, test |
| Điều tra dữ liệu | Vendor cung cấp logs/scope mà họ giữ | Khách hàng bảo vệ user/tenant data | Chain of custody, redaction |
| Công bố vulnerability | Supplier/advisory program | Customer incident/compliance process | Embargo, disclosure contacts |

### 19.3. Mục tiêu RTO/RPO phải có bài test

Với registry outage, registry replication có thể bảo vệ image availability nhưng không bảo đảm toàn application phục hồi nếu node không pull được image. Với managed cluster outage, data plane có thể còn chạy khi API không sẵn, hoặc ngược lại. Cần diễn tập cụ thể:

1. Có trusted image artifact mirror ở region/registry khác?
2. Có manifests/GitOps secrets/cluster bootstrap reproducible?
3. Có đủ IAM/KMS keys và quyền khôi phục?
4. Có backup database/PVC được test restore?
5. Có thể chuyển DNS/traffic mà không lộ public API?
6. Khi vendor outage, security monitoring và incident contacts còn hoạt động?

### 19.4. Security incident drill không cần phá hoại

Tabletop với tình huống **“registry signer key bị lộ”**:

~~~text
T0: Supplier alerts possible signer compromise.
T1: Freeze new releases from affected signing identity.
T2: Identify all admitted artifacts signed by affected key.
T3: Verify independent provenance, quarantine suspicious digests.
T4: Rotate trust roots/credentials via controlled process.
T5: Rebuild/re-sign/redeploy trusted artifacts where needed.
T6: Compare observed Pod digest inventory and analyze exposure.
T7: Retain evidence, communicate incident scope and close risk.
~~~

Không revoke trust key trên production như một bài lab; dùng mock records và approval gates. Vendor contract nên làm rõ thông báo key compromise và hỗ trợ artifact inventory/forensics.

## 20. Trách nhiệm theo RACI: ai phải kiểm chứng gì?

### 20.1. Ma trận minh họa

| Control | Supplier | Security | Platform/SRE | Procurement/Legal | App owner |
|---|---|---|---|---|---|
| Publisher provenance và signed releases | Cung cấp | **A/R** verify policy | C hỗ trợ tooling | I | C |
| CVE advisory, patch availability | **R** | **A** triage | R rollout node/runtime | I | R rebuild/app |
| Managed control plane hardening | **R/A** theo hợp đồng | C | C verify | I | I |
| Customer Pod/NetworkPolicy/IAM | C primitives | **A** baseline | **R** enforcement | I | R application config |
| Contract/DPA/SLA | Cung cấp terms | C | C | **A/R** | I |
| IR vendor communication | **R** supplier-side | **A** incident policy | R containment/forensics | C legal notices | R app impact |
| DR export/exit test | C interfaces | C | **R** technical test | **A** commercial exit terms | C |

**Chú thích:** R = Responsible, A = Accountable, C = Consulted, I = Informed. Bảng là ví dụ; một mục tiêu nên có **một chủ thể accountable rõ** theo mô hình nội bộ, còn vendor-owned control sẽ có owner bên nhà cung cấp theo contract. Không sao chép RACI này thay cho thỏa thuận thực tế.

### 20.2. Điều khoản “supplier responsible” chưa giải quyết vấn đề

Nếu contract nói vendor patch control plane nhưng khách hàng vẫn dùng node pool self-managed đã EOL, không thể đổ toàn bộ rủi ro lên vendor. Trong tình huống có shared responsibility, cần evidence gồm **supported topology + trách nhiệm từng lớp + observed configuration + owner**.

### 20.3. Tách quyền mua, phê duyệt và vận hành

Procurement không nên tự approve một binary có quyền root/cluster-admin chỉ vì hợp đồng tốt. Ngược lại engineering không nên chấp nhận dịch vụ xử lý PII ngoài phạm vi pháp lý chỉ vì runtime feature mạnh. Quy trình có ít nhất Technical Security, Platform, Procurement/Legal/Data Owner và Business Risk owner tùy tier.

## 21. Mô hình chấm điểm có trọng số — nhưng hard gates vẫn đứng trước

### 21.1. Mẫu weights cho high-risk container service

| Tiêu chí | Trọng số (%) | Câu hỏi trọng tâm |
|---|---:|---|
| Nguồn gốc artifact/supply chain | 20 | Signer trust, SBOM, reproducibility, admission |
| CVE/patch/support lifecycle | 20 | SLA, EOL, CVE triage và re-scan |
| Runtime isolation/hardening | 15 | Kernel boundary, defaults, privileged exposure |
| Identity, secrets, privacy và data controls | 15 | IAM/KMS, residency, leakage, audit access |
| Observability, IR và operational security | 10 | Logs/telemetry, alerts, incident response |
| Compliance, independent assurance | 5 | Scope đúng, audit report, legal controls |
| Availability, backup, DR | 10 | RTO/RPO, restore, platform outage |
| Portability và exit readiness | 5 | Export artifacts/data/config, keys và lock-in |
| **Tổng** | **100** | |

Điểm mỗi tiêu chí từ **1 (kém/thiếu kiểm soát)** tới **5 (đã được xác minh tốt)**, nhưng **PENDING_EVIDENCE ≠ 1**: phải HOLD hoặc gắn evidence uncertainty, không gán điểm giả và cho qua. Điểm tổng theo thang 100:

\[
\text{Weighted score} = \frac{\sum_i \left(w_i \times s_i\right)}{5}
\]

Trong đó `w_i` là trọng số phần trăm và `s_i` là điểm 1–5 có chứng cứ. Nếu có **FAIL_HARD_GATE**, kết quả tổng thể vẫn REJECT/HOLD dù score cao.

### 21.2. Ví dụ ba vendor giả định

| Tiêu chí (weight) | Vendor A | Vendor B | Vendor C |
|---|---:|---:|---:|
| Provenance (20) | 5 | 3 | 4 |
| CVE/patch (20) | 4 | 5 | 3 |
| Runtime (15) | 4 | 5 | 3 |
| IAM/privacy (15) | 4 | 5 | 4 |
| Operations/IR (10) | 4 | 4 | 3 |
| Compliance (5) | 3 | 5 | 3 |
| DR (10) | 4 | 4 | 3 |
| Exit (5) | 4 | 4 | 2 |
| **Tổng** | **83/100** | **87/100** | **66/100** |

Tính Vendor B: `(20×3 + 20×5 + 15×5 + 15×5 + 10×4 + 5×5 + 10×4 + 5×4) / 5 = 87`.

**Quan trọng:** Trong ví dụ, Vendor B đạt điểm **87** nhưng giả sử signer trust không thể verify và không có alternative internal signing được phê duyệt cho production critical. Khi đó **FAIL_HARD_GATE → KHÔNG APPROVE**. A đạt 83 và có các gates đạt có thể được đánh giá tiếp, nhưng bảng giả định **không phải khuyến nghị chọn vendor thực tế**.

### 21.3. Mỗi ô điểm phải gắn evidence

Không cho điểm 5 dựa trên “đã có tính năng”. Ví dụ để chấm 5 cho auditability cần evidence:

- Có log event đúng các thao tác quản trị quan trọng.
- Có quyền export/audit và retention đủ thời gian yêu cầu.
- Đã thử truy vấn một test event trong sandbox.
- IAM ngăn principal không được cấp quyền đọc/xóa log.
- Có test phục hồi/điều tra khi vendor control plane không sẵn.

### 21.4. Sensitivity analysis

Nếu ứng dụng xử lý PII thì có thể tăng weight privacy/IAM; nếu critical latency thì quan tâm runtime overhead/DR; nếu sản phẩm cần chạy offline thì tăng portability/license/offline availability. Ghi version của rubric, người duyệt thay trọng số và so sensitivity; không thay trọng số sau khi biết nhà cung cấp mình muốn chọn để hợp thức hóa kết quả.

### 21.5. Rủi ro còn lại sau phê duyệt

~~~text
RISK-EXAMPLE-07
Supplier: Vendor A
Control gap: registry audit export delayed by 24 hours
Severity: HIGH (illustrative)
Scope: one non-production environment only
Compensating control: separate delivery logs + deny production integration
Risk owner: Platform Security
Exception valid until: YYYY-MM-DD
Reassessment trigger: production onboarding or vendor feature change
Approval: named authorized owner (not the vendor sales team)
~~~

Không ghi “khắc phục” chỉ vì chấp nhận rủi ro. Exceptions phải có owner, scope, expiry và cơ chế tự ngăn mở rộng phạm vi sau khi hết hạn.

## 22. Bộ câu hỏi RFI/RFP theo nhóm nhà cung cấp

Mỗi câu hỏi dưới đây nên có bốn cột **Câu trả lời / Evidence reference / Verification method / Gap owner**. Không yêu cầu vendor cung cấp bí mật hoặc private keys để chứng minh an toàn; các tài liệu nhạy cảm có thể được kiểm trong phòng dữ liệu NDA có kiểm soát.

### 22.1. Publisher image

1. **Publisher identity:** Repository/organization nào sở hữu release? Có signed release notes và support contact?
2. **Source mapping:** Từ image digest tra được source revision/build workflow không?
3. **Base lineage:** Có SBOM chứa base image, OS packages và transitive dependencies không?
4. **Signatures:** Ký digest bằng key/keyless signer nào? Trust root, rotation, revocation và signer compromise process?
5. **Support:** Release/EOL dates, LTS, security advisories, emergency patch SLA?
6. **VEX:** Quy trình xác nhận finding không áp dụng có bằng chứng nào?
7. **Licensing:** Có quyền mirror, rebuild, airgap, pin/downgrade và commercial redistribution nếu cần?
8. **Incident:** Nếu image bị compromise sau phát hành, vendor có revoke/quarantine và thông báo toàn bộ consumers?

### 22.2. Runtime/distributor

1. Upstream project/version/patch delta là gì? Có SBOM/provenance cho runtime binaries không?
2. Hỗ trợ Linux kernel/distribution, cgroups v2, SELinux/AppArmor, seccomp và user namespaces ở versions nào?
3. CRI integration, OCI conformance và RuntimeClass feature có evidence/test matrix không?
4. Thành phần nào có host root/privileged/socket access, log/audit và hardening controls ra sao?
5. Có sandbox/VM isolation support? Ranh giới thực tế và limitations?
6. CVE response cho low-level runtime, shim, plugin và dependencies như thế nào?
7. Có performance/capacity benchmarks phù hợp workload thật không?
8. Logs/metrics/forensics, rollback, root cause và incident patch coordination hỗ trợ tới đâu?

### 22.3. Managed Kubernetes/CaaS

1. Control plane/node/CRI/CNI patch responsibility ở từng node mode là gì?
2. SLA API/control plane tách với data plane/registry là gì? Điều kiện loại trừ?
3. Supported cluster versions, deprecation notice, emergency upgrades và rollback?
4. Private endpoint, customer IAM/OIDC, RBAC, secret encryption/KMS/key control?
5. Pod security/admission, NetworkPolicy/CNI enforcement và audit export?
6. Tenant isolation boundaries: shared control plane, nodes, storage, network, virtualization?
7. Dedicated node pools, GPU/Windows nodes, runtime sandbox support và conformance?
8. Incident notification, logging access, support remote access audit và forensic cooperation?
9. Backup/restore, cluster recreation, multi-region/zone RTO/RPO và exit/export APIs?
10. Data residency/subprocessors, log retention, backup storage region và deletion verification?

### 22.4. CI/registry/scanner/add-ons

1. Hosted build runners có isolation/cache scoping, network egress và secret hygiene?
2. Registry push/delete/tag overwrite controls và log retention?
3. OCI digest, multi-arch manifest và referrers/signatures/SBOM support?
4. Scanner coverage theo OS/runtime languages, vulnerability DB freshness, VEX/false-positive triage?
5. On-prem/local/offline scan và data upload restrictions có lựa chọn?
6. Signer identities, signing key access, attestation transparency và admission integration?
7. Export logs/SBOM/results sang independent store và disaster recovery process?
8. SSO/MFA/RBAC for admins, service identities with short-lived credentials và offboarding?

### 22.5. Cách đánh giá câu trả lời mơ hồ

| Câu vendor nói | Câu hỏi xác minh lại |
|---|---|
| “Fully secure platform” | Theo threat model nào? Điều gì vẫn thuộc khách hàng? Có limitations published? |
| “Automatically patched” | Patch cái gì (control plane, nodes, images, CVE)? SLA từ mốc nào? |
| “SOC 2 compliant” | Report bao gồm product/region/service đang mua không? Exceptions nào? |
| “All images signed” | Ai ký, bằng identity nào, key revocation và signature verification ở đâu? |
| “Zero trust access” | Human, machine identities, service token audiences, IAM deny tests ở đâu? |
| “Encrypted at rest” | Key owner là ai, ai decrypt, rotate và audit như thế nào? |
| “Multi-region backup” | Đã thử restore chưa? RTO/RPO đo thực tế? Có failure mode nào không? |
| “Open standards / no lock-in” | Có export được artifacts/data/config/logs và chạy trên platform khác không? |
| “Real-time vulnerability detection” | Database mới đến đâu, scan trigger, false negatives và time-to-fix? |

## 23. Kiểm tra bằng chứng “feature advertised” với “effective control”

### 23.1. Ba tầng kiểm chứng

~~~text
Supplier claim
    |
    v
Feature configuration evidence
    |
    v
Safe negative/positive test in customer sandbox
    |
    v
Observed control + audit + owner
~~~

**Ví dụ registry immutable tags:** Vendor có nút bật tag immutability. Để ghi PASS trong customer environment cần kiểm policy đã bật cho repository liên quan, principal được ủy quyền không thể overwrite release tag hoặc hành động bị audit, và không có admin bypass ngoài break-glass approved. Không chạy thử overwrite tag production.

### 23.2. Mẫu acceptance test matrix

| Control | Positive test | Negative test | Kết quả mong đợi |
|---|---|---|---|
| Repository pull RBAC | Test identity có quyền đọc image lab | Test identity không thuộc repo không được pull | ALLOW / DENY với audit |
| Image signature admission | Signed approved digest trong sandbox được chấp nhận | Test digest không ký/bị sai signer bị reject | ALLOW / DENY; policy enforcement |
| Non-root Pod baseline | Pod compliant qua `dry-run=server` | Pod có `privileged: true` bị reject | Admission PASS (không chạy Pod nguy hiểm) |
| Network egress | Synthetic app tới sink nội bộ | Traffic tới disallowed test sink bị block | CNI enforces, nếu hỗ trợ có flow logs |
| IAM permissions | KSA chỉ đọc object giả | KSA không thể push registry/đọc secret khác | ALLOW / DENY |
| Audit log export | Synthetic admin test action xuất hiện | Unprivileged identity không xóa được log | Event present + deny proof |
| Backup recovery | Restore vào test namespace/cluster | Không cho unapproved principal restore | Recovery + RBAC proof |

Nếu test không thể thực hiện do thiếu quyền hoặc feature vendor không hỗ trợ, kết luận **INCONCLUSIVE/PENDING_EVIDENCE** hoặc FAIL theo control requirement, không tự ghi PASS dựa trên marketing.

### 23.3. Tập lệnh kiểm tra image references trong Pod (read-only)

Với cluster lab có `kubectl` và `jq`:

~~~bash
# Cảnh báo: output có thể tiết lộ tên workload và private registries.
# READ-ONLY: duyệt tất cả Pod containers và init/ephemeral containers.
kubectl get pods -A -o json |
  jq -r '.items[] | . as $pod |
    ((.spec.initContainers // []) +
     (.spec.containers // []) +
     (.spec.ephemeralContainers // []))[] |
    [$pod.metadata.namespace, $pod.metadata.name, .name, .image] | @tsv'
~~~

Đầu ra chỉ cho **declared image references**, không chứng minh container đã chạy đúng bytes nếu tag mutable. Muốn nghiệm thu cần truy vấn `status.containerStatuses[]`/`initContainerStatuses[]` và map `imageID` với release digest và node platform. Với Jobs/CronJobs/Deployments chưa tạo Pod, phải kiểm cả Pod templates; output trên không bao phủ chúng.

### 23.4. Lệnh kiểm tra observed Pod image ID trong scope hẹp

~~~bash
# READ-ONLY; không dùng rộng trên prod nếu thiếu approval.
kubectl -n supplier-eval-lab get pods \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,IMAGEID:.status.containerStatuses[0].imageID'
~~~

Nếu Pod có nhiều containers/init/ephemeral, cột đầu tiên không đủ. Nếu Pod Pending/CrashLoopBackOff chưa có `imageID`, không suy nó chạy approved digest; ghi trạng thái thực tế và lý do.

### 23.5. Không “tự kiểm chứng” chữ ký bằng khóa cùng nguồn không đáng tin

Nếu một registry compromised có thể phục vụ cả image độc hại và public key của attacker, việc tải key từ registry ấy rồi `cosign verify --key` sẽ cho kết quả “hợp lệ” với **trust root sai**. Public key/fingerprint/issuer-workflow identity phải được thiết lập theo kênh độc lập được phê duyệt; keys và policies có rotation/revocation governance.

## 24. Vendor risk monitoring sau onboarding

### 24.1. Tái đánh giá theo sự kiện, không chỉ mỗi năm

Các triggers:

- Vendor bị breach, signing key lộ, registry account takeover, false attestation.
- CVE nghiêm trọng ở base image, runtime, kernel, CI runner hoặc container registry.
- Product EOL/deprecation hoặc ngừng hỗ trợ một platform version.
- Thay đổi control plane/region/subprocessor/data retention hoặc pricing ảnh hưởng exit.
- Thay API, đổi runtimeClass/CNI, KMS ownership hoặc IAM identity.
- Security audit report có exception mới, SLA violation kéo dài.
- Tăng privileged permissions, vendor support access hoặc production data scope.

### 24.2. Một vài chỉ số giám sát

| KPI/KRI | Ý nghĩa và nguồn |
|---|---|
| % production images theo trusted digest | Registry/cluster inventory |
| % artifacts có SBOM/provenance đã verify | Release pipeline/admission |
| % workloads trên supported image/runtime | Node/workload versions, EOL database |
| Time to vendor advisory/fix | CVE/advisory log và release history |
| Time to customer rollout complete | Fleet observed imageID, change records |
| Violations of image policy | Admission logs, release gate |
| Node runtime patch drift | kubelet/runtime inventory và node baselines |
| % critical vendors có tested DR/exit | Recovery evidence/scorecard |
| Incident notification timeliness | Vendor support timestamps, contract |
| Expired exceptions và unresolved high risks | GRC register/ticket |

Không tự đặt target “100%” nếu inventory thiếu coverage, image build IDs mâu thuẫn hoặc workload offline ngoài cluster chưa được xét.

### 24.3. Sự cố ở upstream có thể ảnh hưởng vendor hạ nguồn

Một base image CVE có thể truyền vào nhiều application images. Khi upstream issue:

1. Dùng SBOM/dependency graph liệt kê impacted digests và services.
2. Đánh giá exploitability và host/platform exposure.
3. Xem vendor advisory/fix/VEX và support status.
4. Rebuild/scan/verify image + admission, rollout theo canary/rolling nếu cần.
5. Kiểm chứng runtime observed imageIDs và retire affected digests.
6. Cập nhật vendor risk score/exception và incident timeline.

### 24.4. Công cụ tự động không thay chủ sở hữu

Scanner/registry dashboard có thể gửi alerts, nhưng cần owner chịu trách nhiệm triage, release remediation, lưu bằng chứng và gửi vendor escalation. Một báo cáo “No issues” từ scanner không thể thay thế threat model và review các quyền vendor có trên control plane.

## 25. Chiến lược thoát nhà cung cấp, disaster recovery và lock-in

### 25.1. Portability gồm nhiều lớp

| Lớp | Đường thoát cần chứng minh |
|---|---|
| Images | OCI artifacts, digests, registry mirror và signature/provenance references |
| Workloads | Kubernetes manifests/Helm/Kustomize/GitOps; RuntimeClass/ingress dependencies |
| Runtime | OCI/CRI compatibility, kernel/CNI/CSI differences, sandbox support |
| Identity/keys | IAM federation rebind, secret re-issue, KMS key migration/rotation |
| Data | Database/PVC/object storage export, encryption and integrity validation |
| Logs/evidence | Export SIEM/security audit, vulnerability reports, incident archives |
| Operations | Runbooks, support contacts, alert routing, DR/restore tests |
| Contract | Exit window, data deletion proof, rights to retain/mirror artifacts |

### 25.2. Exit không phải chỉ là “kubectl apply”

Một workload dù manifest chuẩn vẫn có thể phụ thuộc:

- Vendor CNI-specific NetworkPolicy/GlobalNetworkPolicy custom resources.
- CSI driver/storage class/PV snapshots và encryption keys riêng.
- Gateway API/ingress controller-specific annotations hoặc service mesh.
- Managed IAM/KSA mapping và instance metadata APIs.
- Proprietary secret store, feature flags hoặc database connection semantics.
- Image registry permissions và retention tied to billing/license.

Phải dựng **dependency map** và thử migration trên synthetic workloads, không chỉ so YAML.

### 25.3. Ba kịch bản cần diễn tập

1. **Registry unavailable:** Pods đang chạy có thể tiếp tục, nhưng scale/recreate cần pull; kiểm mirror và trusted digests, ký/attestation.
2. **Managed Kubernetes control plane outage:** Đánh giá service dataplane, scheduling/change limitations, API recovery, customer incident visibility.
3. **Vendor contract termination:** Export data, revoke vendor access, chuyển keys/identities, chứng minh xóa dữ liệu/backup theo terms và giữ audit evidence hợp pháp.

### 25.4. Chứng cứ exit test

~~~text
exit_test_id: EXIT-CONTAINER-EXAMPLE-01
scope: "one sandbox app + synthetic data"
source_platform: "supplier service A (example)"
target_platform: "independent sandbox service B"
image_digest_verified: YES | NO
secrets_reissued: YES | NO
data_export_import_checksums: PASS | FAIL
network_security_policy_restored: PASS | FAIL
runtime_isolation_equivalent: YES | NO | EXCEPTION
logs_and_audit_exported: YES | NO
observed_rto_rpo: "record actual values"
vendor_access_revoked: YES | NO
remaining_lock_in: "owner + mitigation"
conclusion: PASS | FAIL | INCONCLUSIVE
~~~

Không dùng dữ liệu production cho bài lab migration hoặc export thật keys chỉ để “thử lock-in”. Mục tiêu là chứng minh **khả thi trong sandbox** và các bước production cần approvals sau này.

## 26. Bài thực hành an toàn: Lab A–O

> **Quy tắc áp dụng chung:** Các lab dùng **nhà cung cấp và tên artifact giả**, tài khoản quyền tối thiểu, dữ liệu synthetic và cluster/registry **sandbox có ủy quyền**. Không cấp cluster-admin, tạo privileged/hostPath Pod thật, cài/upgrade CRI, mount runtime socket, tải/quét private images lên SaaS cá nhân hoặc xóa OCI images/keys thật. Lệnh có `kubectl`/`docker`/`skopeo`/`cosign`/`syft`/`grype` yêu cầu tool/version và quyền phù hợp; nếu thiếu điều kiện, ghi **NOT TESTED/INCONCLUSIVE**, không coi mô phỏng là test đã chạy.

### Lab A — Xác định nhà cung cấp thực sự cần đánh giá

**Bối cảnh:** Một dịch vụ dùng:

~~~text
Source:       private Git service
CI:           hosted build SaaS
Base image:   community-maintained language runtime
App image:    internal registry with signed digest
Cluster:      managed Kubernetes control plane
Nodes:        self-managed worker pool
Runtime:      containerd distribution provided by node image
Telemetry:    third-party security agent
Data:         managed database + customer PII
~~~

**Nhiệm vụ:**

1. Liệt kê ít nhất 8 supplier/product touchpoints, kể cả upstream OSS.
2. Chỉ ra supplier/operator/customer owner của từng lớp.
3. Xác định các điểm vendor có thể truy cập source, tokens, keys, images hoặc PII.
4. Phân biệt dịch vụ được quản lý với trách nhiệm node tự quản.
5. Đề xuất tier đánh giá cho CI, registry, runtime/node và managed control plane.

**Đáp án định hướng:** Đây không phải “một cloud vendor” duy nhất. CI hosted đọc source và có build tokens; image community cần provenance/EOL; managed control plane không tự vá self-managed nodes; security agent có host privileges cần đánh giá Tier 1/2 theo quyền. **PASS:** Có scope + RACI + data/privilege flows, không bỏ upstream dependencies.

### Lab B — Hard gates trước khi chấm điểm

**Bối cảnh:** Ba ứng viên hư cấu:

| Điều kiện | Supplier A | Supplier B | Supplier C |
|---|---|---|---|
| Trusted image provenance | Có bằng chứng verified | Không xác minh được signer | Verified internal rebuild |
| CVE advisory và support | Có | Có | Chỉ hỗ trợ 90 ngày (giả định) |
| Production IAM audit | Có | Có | Không export log |
| Data residency theo policy | Đạt | Đạt | Chưa có chứng từ |
| Exit/migration path | Test sandbox đạt | Chưa thử | Test chưa đạt |

**Nhiệm vụ:**

1. Đánh dấu PASS/FAIL/PENDING riêng cho mỗi gate.
2. Nhà cung cấp nào không được đưa vào production critical trước khi bổ sung evidence?
3. Có được dùng score marketing tốt để vượt gate signer/audit không?
4. Nếu một vendor thiếu publisher signature nhưng khách hàng có trusted rebuild, điều kiện nào cần để chấp thuận?
5. Viết exception có owner, scope và expiry cho một gap không phải hard gate.

**Đáp án:** B thiếu signer trust ở critical path là HOLD/FAIL tùy policy; C không có audit export cho required monitoring là FAIL, data residency chưa đủ evidence là PENDING; A vẫn cần kiểm toàn bộ remaining gates. Trusted internal rebuild phải verify upstream input, sign internal digest, enforce admission và có owner. **PASS:** Quyết định không lẫn PENDING và FAIL.

### Lab C — Kiểm tra publisher, image digest và OCI metadata

**Điều kiện:** Một image công khai được instructor duyệt hoặc private image trong registry lab; không chạy image không tin cậy.

~~~bash
# READ-ONLY tới registry; thay reference bằng digest thật được duyệt.
docker buildx imagetools inspect APPROVED_IMAGE_REFERENCE
skopeo inspect --raw docker://APPROVED_IMAGE_REFERENCE
~~~

**Nhiệm vụ:**

1. Ghi repository/registry hostname, source nơi xác minh publisher.
2. Ghi image index/manifest digest, mediaType, OS/architecture.
3. Đối chiếu image release notes và support policy theo tag/release cụ thể.
4. Xác định “có digest” có chứng minh signer identity không.
5. Lưu screenshot/report đã redact, tool version và thời điểm kiểm.

**Đáp án:** Digest gắn bytes, không gắn publisher trust mặc định. Metadata label có thể bị sửa bởi publisher image; cần verification qua trusted distribution/signature/provenance. **PASS:** Có artifact identity + source verification + không nhầm tag/digest.

### Lab D — Multi-arch image và một kết luận sai về drift

**Tình huống:** OCI index digest `sha256:INDEX-EXAMPLE` chứa:

~~~text
linux/amd64 -> sha256:AMD64-MANIFEST-EXAMPLE
linux/arm64 -> sha256:ARM64-MANIFEST-EXAMPLE
~~~

Hai Pods dùng cùng image reference theo index nhưng `imageID` khác nhau.

**Nhiệm vụ:**

1. Nêu tại sao imageIDs khác nhau chưa chắc là supply-chain drift.
2. Ghi OS/architecture của nodes và manifest mapping.
3. Kiểm tra từng platform image có SBOM/scan đúng scope không.
4. Kiểm tra signer policy được áp cho OCI index hay từng manifest.
5. Thiết kế query/inventory cho per-node image IDs.

**Đáp án:** OCI index và platform manifest khác digest; cần map theo architecture, không so chuỗi trực tiếp. **PASS:** Tìm được mapping nhất quán và có bằng chứng per-platform; không gắn nhãn compromise thiếu căn cứ.

### Lab E — SBOM, CVE coverage và vendor claim

**Bối cảnh giả định:** Vendor X nói “0 critical CVE”, nhưng:

~~~text
Scanner coverage: Linux package manager only
Image: includes a statically linked application binary
SBOM: missing native shared libraries
Vulnerability DB refresh: unknown
Vendor advisory channel: not documented
~~~

**Nhiệm vụ:**

1. Ghi ít nhất 4 câu hỏi bổ sung về scanner coverage, DB age, native dependencies và EOL.
2. Có thể chấm full marks về vulnerability management không?
3. Nếu có approved sandbox image, chạy:

~~~bash
# READ-ONLY với approved image; scanner có thể cần DB download.
syft APPROVED_IMAGE_REFERENCE -o spdx-json
grype APPROVED_IMAGE_REFERENCE
~~~

4. So component inventory với SBOM vendor và ghi differences.
5. Phân loại false negatives/unknowns, không chạy exploit thật để “tự chứng minh”.

**Đáp án:** “0 critical” chỉ theo tool/scope/thời điểm; native binaries và stale feeds tạo gaps. **PASS:** Có coverage statement và evidence gap, không tự ghi supplier SAFE.

### Lab F — Xác minh chữ ký và signer compromise tabletop

**Điều kiện:** Approved public key đã lấy qua **kênh đáng tin độc lập**, image digest ở lab.

~~~bash
# VERIFY ONLY, không cần chạy container.
cosign verify --key /path/to/approved-publisher.pub \
  registry.example.invalid/team/image@sha256:REPLACE_WITH_REAL_DIGEST
~~~

**Nhiệm vụ:**

1. Giải thích trust root/fingerprint lấy từ đâu và lưu thế nào.
2. Ghi digest được ký, signer identity, verification outcome, policy scope.
3. Nếu signature hợp lệ nhưng CVE chưa vá, có được release không?
4. Tabletop: vendor báo private signing key bị lộ, cần dừng trust và inventory artifact nào?
5. Thiết kế cách rotate/trust root mà không bật image pull tùy ý.

**Đáp án:** Signature không chứng minh absence of vulnerabilities; signer compromised làm trust policy cần review/revocation. **PASS:** Có verification evidence và phản ứng incident theo digest/identity, không làm hỏng production keys.

### Lab G — Registry RBAC, immutable tags và audit trong thiết kế

**Bối cảnh:** Private registry lab có role:

~~~text
ci-build:     push to lab/app (no delete)
cluster-pull: pull from lab/app (no push/delete)
registry-admin: manage policies with approval
anonymous:    no access to private lab/app
~~~

**Nhiệm vụ:**

1. Vẽ role/action matrix cho push, pull, delete, retag, change policy.
2. Xác định rủi ro nếu `cluster-pull` cũng có push/delete rights.
3. Yêu cầu evidence immutable tag/digest policy, deletion retention, audit.
4. Mô tả negative test trên **test repository** và test principal được cấp quyền; không thử xóa/retag production.
5. Chỉ rõ cách quarantine affected digest mà vẫn giữ forensic evidence.

**Đáp án:** Separation of duties, audit và verified runtime admission ngăn supply-chain substitution; registry immutability không thay policy lúc deploy. **PASS:** Có quyền tối thiểu, deny cases và no-production-mutation plan.

### Lab H — Kiểm kê runtime Kubernetes theo node (read-only)

**Mục tiêu:** Thu bằng chứng runtime version và nhận biết giới hạn của Node API.

~~~bash
kubectl config current-context
kubectl auth can-i list nodes
kubectl get nodes -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion'
kubectl get runtimeclass
~~~

**Nhiệm vụ:**

1. Ghi version/runtime từ từng node, phân loại node pool.
2. Ghép runtime version với vendor/distro support/EOL policy.
3. Node `Running/Ready` có chứng minh kernel/runtime đã vá CVE cụ thể không?
4. RuntimeClass tồn tại có nghĩa handler chạy được trên mọi node không?
5. Xác định evidence còn cần từ platform owner về shims/sandbox/runtime config.

**Đáp án:** NodeInfo là inventory, không đủ làm CVE attestation; RuntimeClass name không chứng minh runtime handler exists ở mọi node. **PASS:** Có inventory rõ cùng unknowns, không chạy runtime exploit hay truy cập host paths.

### Lab I — So sánh runtime process isolation và sandbox VM

**Bối cảnh:** Hai runtime candidates cho plugin processing workload:

| Thuộc tính | Runtime P | Runtime V |
|---|---|---|
| Kernel boundary | Chia sẻ host kernel | Lightweight VM riêng (giả định) |
| Image compatibility | Rộng | Có hạn chế syscalls/GPU |
| Runtime telemetry | Có agent per-node | Thiếu một số syscall visibility |
| Startup/memory overhead | Thấp hơn | Cao hơn trong test mẫu |
| Support/EOL | Rõ | Cần vendor xác nhận |

**Nhiệm vụ:**

1. Threat model plugin không tin cậy cần boundary nào?
2. Runtime V có tự thắng vì dùng VM không?
3. Thiết kế 5 compatibility tests không khai thác container escape.
4. Nêu telemetry/incident blind spot nếu chuyển qua VM sandbox.
5. Định nghĩa điều kiện không được deploy khi vendor support chưa xác nhận.

**Đáp án:** VM boundary có thể phù hợp hơn hostile workload nhưng vẫn phải đánh giá support, telemetry, performance, host integration và compliance. Runtime P có thể đủ cho trusted workload; lựa chọn theo tier. **PASS:** Quyết định dựa vào threat model + evidence, không dùng nhãn sản phẩm.

### Lab J — Review RuntimeClass, Pod security và network trong sandbox

**Mục tiêu:** Không mặc định RuntimeClass có nghĩa là Pod được cách ly mạnh.

~~~bash
# READ-ONLY: chỉ với tài nguyên sandbox có sẵn.
kubectl -n supplier-eval-lab get pods \
  -o custom-columns='POD:.metadata.name,RUNTIMECLASS:.spec.runtimeClassName,NODE:.spec.nodeName,PHASE:.status.phase'
kubectl -n supplier-eval-lab get pod rv-supplier -o yaml
kubectl -n supplier-eval-lab get networkpolicy
kubectl -n supplier-eval-lab get serviceaccount
~~~

**Nhiệm vụ:**

1. Phân biệt missing `runtimeClassName` với explicit sandbox handler.
2. Đánh dấu privileged/hostPath/hostNetwork/automount tokens trong spec nếu có.
3. Tìm node pool và vendor runtime mapping.
4. Đánh giá least privilege/secret/egress policies và evidence logs.
5. Nếu thiếu permission hoặc Pod không tồn tại, báo NOT TESTED, không tạo Pod privileged.

**PASS:** Có bảng runtime selection vs actual node/config, security-context review và owner của gaps.

### Lab K — Managed Kubernetes shared responsibility và audit

**Bối cảnh:** Vendor cung cấp “fully managed Kubernetes” nhưng nodes ở chế độ **customer-managed**, registry và KMS do nhóm khác vận hành.

**Nhiệm vụ:**

1. Viết RACI cho control plane, node OS/CRI, CNI, Pod admission, IAM/KMS và backups.
2. Ai chịu trách nhiệm vá kernel CVE trên self-managed nodes?
3. Nhà cung cấp có SLA API availability thì có tự đảm bảo log retention không?
4. Dùng API read-only kiểm Node OS/CRI versions và KSA/NetworkPolicy trong namespace lab.
5. Viết ba questions về support remote access, data export và incident notification.

**Đáp án:** Managed control plane không có nghĩa vendor quản toàn bộ node/workloads. Contract + observed configuration mới quyết định. **PASS:** Không có trách nhiệm trống, có owner khách hàng cho mỗi control.

### Lab L — Kiểm tra admission policy từ chối Pod nguy hiểm bằng dry-run

**Mục tiêu:** Kiểm chứng shared-responsibility ở lớp admission mà không thực sự tạo workload nguy hiểm.

Trong namespace lab có Pod Security Admission `enforce=restricted` (được admin cấu hình sẵn), file thử **chỉ dùng server-side dry-run**:

~~~yaml
# supplier-rejected-pod.yaml: KHÔNG áp dụng thật.
apiVersion: v1
kind: Pod
metadata:
  name: supplier-privileged-rejection-test
  namespace: supplier-eval-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/lab/test@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: true
~~~

~~~bash
# Mutating API intent but DRY-RUN: không persist Pod.
kubectl -n supplier-eval-lab apply \
  --dry-run=server -f supplier-rejected-pod.yaml
~~~

**Nhiệm vụ:**

1. Ghi expected rejection theo PSA/admission, không đòi Pod chạy thật.
2. Nếu RBAC từ chối trước PSA, kết luận gate nào đã được test?
3. Nếu dry-run thành công, điều gì cần kiểm về PSA namespace labels và feature policy?
4. Viết evidence gồm server response, namespace/test ID, timestamp và reviewer.
5. Giải thích tại sao một dịch vụ advertised “Pod Security” chưa đủ nếu customer không bật policy.

**Đáp án:** Rejected theo PSA enforce = prevention PASS cho case này; RBAC denial chưa chứng minh PSA; admission cho qua khi bắt buộc reject = FAIL cần điều tra, tuyệt đối không apply Pod privileged thật. **PASS:** Phân lớp đúng, không hạ baseline để thử.

### Lab M — Chấm điểm Vendor A/B/C với hard gate riêng

**Mục tiêu:** Tính điểm minh bạch theo mẫu Mục 21.

**Nhiệm vụ:**

1. Xác minh trọng số 20+20+15+15+10+5+10+5 = 100.
2. Tính ba tổng có trọng số từ ma trận 1–5.
3. Vendor nào có tổng số cao nhất?
4. Giả sử Vendor B không đạt signer hard gate; có được chọn B không?
5. Tạo risk register cho Vendor A: một exception có owner/expiry/scope.
6. Đề xuất thay weight nếu service xử lý PII và nêu vì sao không thay weight tùy tiện sau khi thấy kết quả.

**Đáp án:** A = 83, B = 87, C = 66. B có điểm cao nhưng **không pass gate**, không được tự approve critical release. Dữ liệu chỉ là giả định, không phản ánh vendors thực. **PASS:** Công thức đúng, gate-first và risk acceptance tách biệt.

### Lab N — Tabletop: vendor signer key bị lộ hoặc registry outage

**Tình huống:**

~~~text
09:00 Supplier thông báo khả năng signing key bị compromise.
09:08 Registry B gặp sự cố tại region chính.
09:15 CI muốn bỏ verify signatures để kịp rollout hotfix.
09:30 SRE cần scale workloads nhưng nodes không còn image cached.
10:00 Security yêu cầu forensic image digest inventory.
~~~

**Nhiệm vụ:**

1. Xác định ai được quyền freeze release/pull/approval và thông báo.
2. Vì sao bỏ signature verification để “chữa outage” có thể tăng rủi ro?
3. Liệt kê evidence cần giữ để truy vấn ảnh hưởng signer key và digests.
4. Thiết kế mirror/restore path với verified artifacts và trusted keys.
5. Nêu RTO/RPO và các mục cần đo ở registry/cluster, không nhầm SLA.
6. Lập timeline notification vendor và owner trách nhiệm.

**Đáp án:** Ưu tiên containment, verified alternate registry/mirror, trust root rotation, alert/admission policy và approved safe artifact. Không dùng outage làm lý do trust arbitrary signatures. **PASS:** Có incident decision tree, restoration and audit plan, không thay keys/policies production trong lab.

### Lab O — Capstone: lựa chọn nhà cung cấp image/runtime/container service

**Bối cảnh:** Doanh nghiệp triển khai multi-region service xử lý dữ liệu khách hàng. Phương án lựa chọn gồm một community base image, vendor runtime sandbox và managed Kubernetes/registry. Có traffic quốc tế, một phần regulated data, HPA/rolling updates và recovery mục tiêu được xác định.

**Nhiệm vụ bắt buộc:**

1. Định nghĩa legal entity + product edition + service/region + versions/digests + tier.
2. Vẽ trust boundary image → CI → registry → admission → runtime → data/secrets.
3. Lập inventory supplier/upstream/downstream và quyền admin/source/keys.
4. Chốt hard gates về provenance, patch support, IAM/audit, privacy và exit.
5. Thu evidence register gồm source, owner, timestamp, scope và verification result.
6. Dùng sandbox-only lệnh read-only kiểm image manifests/digest/node runtime.
7. Xây RFI/RFP câu hỏi cho image, CRI/runtime, registry và managed Kubernetes.
8. Chấm ma trận weights với ít nhất ba candidates hư cấu, chỉ chấm ô có evidence.
9. Nêu residual risk/exception owner/expiry và quyền approve.
10. Thiết kế PoC: signed image admission, non-privileged Pod, network egress, audit.
11. Tạo bảng shared-responsibility cho control plane, nodes, keys, Pod policies và IR.
12. Thiết kế patch/advisory/SBOM re-scan pipeline.
13. Viết contract checklist về breach notice, DR/restore, data deletion và right-to-export.
14. Lập exit test với synthetic data và OCI artifacts/keys/manifest export.
15. Tạo renewal/reassessment triggers và KPI dashboard.
16. Nộp quyết định cuối: **APPROVED / CONDITIONAL / HOLD / REJECT**, kèm gates/evidence/risk owner.

**Đầu ra:** Tài liệu threat model, vendor evidence register, scoring worksheet, hard-gate matrix, RACI, sandbox technical checks, contract/exit review và final decision record. **Không đạt** nếu chỉ trích dẫn logo/chứng chỉ, ưu thế tính năng hoặc giá mà không có kiểm chứng artifact và shared responsibility.

## 27. Những ngộ nhận thường gặp trong đánh giá nhà cung cấp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Nhà cung cấp nổi tiếng chắc chắn an toàn.” | Thương hiệu không thay artifact identity, security controls hay evidence cụ thể. |
| “Đã có chứng nhận là mọi service/region an toàn.” | Xem scope, period, exclusions và evidence của đúng product/version. |
| “Managed Kubernetes nghĩa cloud chịu toàn bộ bảo mật workload.” | Shared responsibility phụ thuộc control plane, node mode, IAM, KSA, Pod policy, network và data. |
| “SLA 99.9% đảm bảo CVE được vá trong vài giờ.” | Uptime SLA khác patch/incident/security response SLA. |
| “Cộng điểm cao có thể bù thiếu chữ ký/trust root.” | Hard gate phải đạt trước score; điểm cao không loại bỏ fatal risk. |
| “Chưa có chứng cứ nên cứ cho 5, chờ vendor gửi sau.” | PENDING_EVIDENCE/HOLD; không bịa bằng chứng hoặc chấm chắc chắn PASS. |
| “Một sản phẩm tốt đồng nghĩa mọi sản phẩm cùng vendor tốt.” | Đánh giá từng service, edition, region, tenancy và lifecycle. |
| “OCI image digest tự chứng minh image do vendor phát hành.” | Digest định danh bytes, không chứng minh signer/source trust. |
| “Image labels/maintainer là xác nhận danh tính không thể giả.” | Metadata trong image do người build kiểm soát; phải verify qua kênh độc lập. |
| “Private registry luôn có provenance tốt hơn public registry.” | Registry access restriction không bảo đảm build provenance/signature. |
| “Một chữ ký có nghĩa image không còn CVE.” | Signature chứng minh digest được signer ký; phải scan/triage và policy checks riêng. |
| “Một public key tải từ chính nguồn bị compromise đủ tin.” | Trust root phải được thiết lập bằng kênh độc lập, có rotation/revocation. |
| “Cosign verify PASS tức signer vẫn được tin vĩnh viễn.” | Khóa/identity có thể bị lộ hoặc bị revoke; kiểm scope/thời điểm/policy. |
| “Tag dùng version cố định là immutable.” | Nếu registry không enforce, tags vẫn có thể thay. |
| “OCI index digest và Pod imageID phải giống hệt.” | Multi-arch index và platform manifests có digests khác nhau. |
| “SBOM luôn liệt kê 100% dependencies.” | Static linking, vendoring, native components và coverage có thể làm thiếu. |
| “Scanner 0 critical CVE nghĩa không có lỗ hổng.” | Coverage, DB freshness, environment, exploitability và false negatives phải được xét. |
| “Vendor có VEX là mọi CVE đã hết tác động.” | VEX phải đúng artifact/version/config với supporting evidence. |
| “Publisher đã phát hành patch nghĩa application đã vá.” | Phải rebuild/redeploy và kiểm observed imageID của workloads. |
| “Một base image EOL vẫn an toàn nếu hiện không có finding.” | Không có future support/patch là rủi ro cần quản trị. |
| “Containerd và CRI-O đồng nhất với runc và Docker daemon.” | Các lớp CRI/runtime shim/OCI low-level có vai trò và support matrix khác. |
| “CRI compliant là security certification.” | CRI là giao diện tích hợp; không chứng minh least privilege/kernel boundary. |
| “Có RuntimeClass là mọi node chạy được sandbox runtime.” | Runtime handler/node config phải hỗ trợ; cần test placement/telemetry thực. |
| “Containers với namespaces/cgroups có kernel boundary như VM.” | Linux process isolation thường chia sẻ host kernel. |
| “VM-based sandbox loại bỏ mọi nguy cơ escape.” | Hypervisor, integration, configuration và vendor patches vẫn là attack surface. |
| “Sandbox mạnh nhất luôn cho latency tốt nhất.” | Compatibility/startup/memory/GPU/telemetry có đánh đổi cần benchmark. |
| “Rootless app nghĩa host runtime không có quyền cao.” | App user và daemon/runtime privilege là hai trục khác nhau. |
| “Vendor cho read-only logs nên đã đáp ứng forensic requirements.” | Cần integrity, retention, timestamp, export, access controls và incident access. |
| “Chỉ bật log trong console là bảo đảm SOC nhận alert.” | Phải verify ingestion, rules, notification, ownership và evidence retention. |
| “NetworkPolicy object có mặt nghĩa mọi traffic bị chặn đúng.” | Phải có CNI policy enforcement và safe positive/negative tests. |
| “Registry tag immutability đủ chống image substitution.” | Cần restrict push/sign/deploy, audit, admission và digest verification. |
| “Registry scan service tự phát hiện mọi package.” | Scanner ecosystem/OS/platform coverage có giới hạn. |
| “SBOM có thể gửi lên mọi SaaS vì không chứa data nhạy cảm.” | SBOM có thể tiết lộ stack/versions và exposure; kiểm privacy/NDA. |
| “Vendor có encrypt-at-rest thì không ai của vendor decrypt được.” | Key ownership, admin access và decryption path cần xác minh. |
| “MFA admin console bảo vệ mọi CI machine token.” | Service identities/OIDC/short-lived credentials cần policy riêng. |
| “Vendor được SOC 2 chứng minh compliant với mọi luật.” | Audit report có scope; legal/privacy review theo jurisdiction/contract riêng. |
| “Open source thì không cần due diligence.” | Đánh giá maintainer health, advisory process, license, build/distribution. |
| “GitHub stars chứng minh project bảo mật.” | Popularity không thay CVE response, support và provenance. |
| “Một runtime image không có public CVE nghĩa không cần update.” | Zero reported CVE không chứng minh không có unknown flaws/EOL risk. |
| “Có multi-region service nghĩa chắc chắn phục hồi được.” | Backup/restore, IAM/KMS, image mirrors và DR test mới chứng minh RTO/RPO. |
| “Exit strategy chỉ cần export Kubernetes YAML.” | Data, keys, identities, CNI/CSI extensions, logs và contracts cũng cần chuyển. |
| “Vendor tự ký image nên đã đủ independence.” | Trust root và release approvals cần kiểm tránh single-principal compromise. |
| “Chỉ cần đánh giá lúc ký hợp đồng.” | CVE, EOL, breach, feature changes và support incidents yêu cầu tái đánh giá. |
| “Cứ ghi điểm 1 cho mọi thông tin không có bằng chứng.” | UNKNOWN có thể cần HOLD; đừng trộn evidence gap với control đã xác nhận FAIL. |
| “Vendor B đạt 87/100 nên chọn dù thiếu hard gate.” | Hard gates trước điểm số: 87 không hợp thức hóa signer trust failure. |
| “Dịch vụ managed luôn có quyền vào dữ liệu khách hàng.” | Access path phụ thuộc architecture/config/contract; phải xác minh thực tế. |
| “Một lần chạy lệnh inspect đã chứng minh toàn bộ supply chain.” | Inspect là một bước; signature/provenance, support, patching và deployment evidence cần riêng. |
| “Trong sandbox có thể thử xóa registry images hoặc đổi node runtime tùy ý.” | Chỉ thao tác trong phạm vi được ủy quyền; lab ưu tiên read-only/dry-run. |

## 28. Checklist nghiệm thu và hồ sơ quản trị

### 28.1. Scope, owner và phân loại rủi ro

- [ ] Định danh legal entity, upstream OSS, downstream distributor và service operator.
- [ ] Đánh giá đúng product, edition, version, region, support tier và tenancy model.
- [ ] Ghi business purpose, data classification, trust tier và impact/RTO/RPO.
- [ ] Vẽ source → build → registry → admission → runtime → data trust boundary.
- [ ] Liệt kê quyền vendor đối với code, images, keys, IAM, cluster và logs.
- [ ] Ghi business owner, platform owner, security reviewer, procurement/legal owner.
- [ ] Có risk statement theo nguyên nhân → đường tác động → control → residual risk.
- [ ] Không tự mở scope dịch vụ mới sau khi một service cùng vendor đã duyệt.

### 28.2. Điều kiện loại trừ/hard gates

- [ ] Identity publisher/source distribution được xác minh qua kênh đáng tin.
- [ ] Có artifact identity theo digest và verification/admission path phù hợp tier.
- [ ] Có quy trình ký/attest, trusted rebuild/mirror hoặc approved alternative.
- [ ] Không nhận image EOL/unsupported ở production critical mà không có mitigation hợp lệ.
- [ ] Có supported patch/SLA/advisory/incident response process cho lớp liên quan.
- [ ] Có least-privilege và audit đối với CI, registry, KMS, cluster/runtime admin.
- [ ] Dữ liệu, nơi lưu, subprocessors, retention/deletion đáp ứng policy/contract.
- [ ] Shared responsibility được ký kết hoặc ghi owner rõ, không có control orphan.
- [ ] Có phương án restore/export/exit cho service critical.
- [ ] Các FAIL/PENDING evidence được ghi tách khỏi weighted scores.

### 28.3. Chất lượng image/supply-chain evidence

- [ ] Ghi publisher identity, official repository và release channel.
- [ ] Ghi OCI image index/manifest digest, platforms và labels làm metadata.
- [ ] Verify signature/attestation bằng trust root/issuer đã duyệt.
- [ ] Có provenance gắn source commit, builder/workflow identity và artifact digest.
- [ ] Có SBOM phù hợp ecosystem và OS/platform; coverage gaps được mô tả.
- [ ] Có scan/VEX/advisory và ghi tool/DB/feed time.
- [ ] Kiểm base image dependency chain và support/EOL dates.
- [ ] Phân biệt vendor published fix với customer deployed fix.
- [ ] Có chính sách ngăn tái deploy affected/compromised digest.
- [ ] Các báo cáo/attestations được lưu tại nơi audit độc lập, quyền truy cập có hạn.

### 28.4. Runtime và Kubernetes technical assessment

- [ ] Runtime implementation/distributor, CRI/OCI versions và support matrix rõ.
- [ ] Có inventory node OS/kernel/CRI và applicable CVEs.
- [ ] Cấu hình namespaces/cgroups/capabilities/seccomp/LSM/non-root đã được review.
- [ ] Không cấp runtime socket/hostPath/privileged cho app Pods không cần.
- [ ] RuntimeClass/sandbox handler chạy trên đúng node class và được test.
- [ ] Đánh giá shared-kernel vs VM/user-space boundary theo threat model.
- [ ] Có compatibility tests cho storage/network/GPU/identity/telemetry.
- [ ] Admission, NetworkPolicy và image verification được chứng minh trên sandbox.
- [ ] Có runtime/host/CNI patch và node drain/canary rollback plan.
- [ ] Không tuyên bố managed control plane thay thế trách nhiệm security context của app.

### 28.5. Registry/CI/scanner và IAM

- [ ] Push/pull/delete/retag và signer permissions tách theo least privilege.
- [ ] Các machine credentials có scope, expiry/rotation và không bị nhúng vào image.
- [ ] Registry immutability/retention/quarantine được cấu hình và audit.
- [ ] CI hosted runner isolation, cache, dependency pins và build secrets được đánh giá.
- [ ] Build attestations được xác minh độc lập khi cần critical release.
- [ ] Scanner có coverage cho OS, package ecosystems và native/static binaries.
- [ ] Upload private images/source/SBOM tới external scanner tuân thủ DPA/privacy.
- [ ] Có network private connectivity/egress restrictions cho services cần thiết.
- [ ] Key ownership, KMS rotation/backup và vendor support access được xác minh.
- [ ] Event logs có export/retention và kiểm soát chống sửa/xóa không được phép.

### 28.6. Managed service, privacy và hợp đồng

- [ ] Shared-responsibility RACI bao phủ control plane, node OS/CRI, CNI, workloads, IAM, secrets và DR.
- [ ] Phân biệt service availability SLA với security patch/incident response SLA.
- [ ] Đối chiếu independent audits/certifications với đúng product/region/period.
- [ ] Ghi data processing purpose, data residency, backups và subprocessors.
- [ ] Có quy trình thông báo breach, cooperation, logs/forensic access và key compromise.
- [ ] Có thay đổi API/runtime feature support và deprecation notice.
- [ ] Có yêu cầu hỗ trợ emergency CVE patch và exception handling.
- [ ] Có quyền export logs, artifacts, SBOM, keys/data theo contract phù hợp.
- [ ] Có license/IP, rights to mirror/rebuild, data deletion và exit terms.
- [ ] Có legal/privacy review độc lập khi xử lý dữ liệu chịu điều tiết.

### 28.7. PoC và bằng chứng xác nhận

- [ ] PoC chỉ chạy trên sandbox được cấp quyền và dữ liệu synthetic.
- [ ] Test có tool version, input digest, expected và observed outcomes.
- [ ] Chỉ đọc node runtime inventory và Pod image references/imageIDs.
- [ ] Image source, signature/provenance được xác minh với trusted identity.
- [ ] Admission dry-run từ chối privileged Pod trong restricted namespace nếu policy yêu cầu.
- [ ] Negative tests về registry RBAC, IAM và NetworkPolicy có scope an toàn.
- [ ] Không thử container escape, exploit CVE, mount host socket hoặc node upgrade trên production.
- [ ] PASS, FAIL, PENDING và INCONCLUSIVE được phân biệt rõ.
- [ ] Evidence register chứa timestamp, reviewer, environment và recheck date.
- [ ] Không đánh dấu PASS khi chỉ có vendor claims hoặc cluster feature “được hỗ trợ” nhưng chưa bật.

### 28.8. Chấm điểm, phê duyệt và exception

- [ ] Hard gates được đánh giá **trước** scoring.
- [ ] Trọng số tổng 100%, version và approver được ghi.
- [ ] Mỗi điểm số có evidence ID và reviewer.
- [ ] Không dùng điểm cao để che hard gate FAIL.
- [ ] Không gán điểm giả cho missing evidence.
- [ ] Có sensitivity analysis cho thay đổi data/trust tier.
- [ ] Residual risks có owner, scope, expiry và compensating controls.
- [ ] Quyền phê duyệt nằm ở business/security/legal/platform owners phù hợp.
- [ ] Decision record ghi APPROVED/CONDITIONAL/HOLD/REJECT và lý do.
- [ ] Approval chỉ áp dụng đúng scope/region/product/version đã xét.

### 28.9. Monitoring, DR và exit

- [ ] Có process tiếp nhận vendor advisories và re-scan images cũ khi CVE mới xuất hiện.
- [ ] Có theo dõi EOL/support lifecycle của image/runtime/managed service.
- [ ] Có triggers tái đánh giá sau breach, signer compromise, SLA violation hoặc feature change.
- [ ] Có node/image digest inventory để đối chiếu thời gian vá thật.
- [ ] Có tested backup/restore và mục tiêu RTO/RPO phù hợp.
- [ ] Có alternate trusted image registry/mirror hoặc service continuity plan nếu critical.
- [ ] Có thể export OCI artifacts, configs, SBOM, logs và synthetic data sang môi trường độc lập.
- [ ] Có kế hoạch rotate/reissue KMS keys, tokens, KSA IAM và vendor support accounts khi exit.
- [ ] Có kiểm chứng data deletion/retention/backup teardown theo hợp đồng.
- [ ] Có periodic review của exceptions, cost/lock-in và security outcomes.

## 29. Tổng kết và khung quyết định

Đánh giá nhà cung cấp container là một hoạt động **quản trị rủi ro chuỗi cung ứng và vận hành**, không phải cuộc thi chọn sản phẩm nhiều tính năng hoặc ít CVE nhất. Ba nhóm nhà cung cấp có những trách nhiệm khác nhau:

1. **Image publisher/build/registry:** Ai tạo artifact, signer nào được tin, digest nào được deploy, SBOM và CVE history có minh bạch, license/EOL ra sao?
2. **Container runtime/sandbox:** Kernel boundary nào thực sự tồn tại, runtime privileges là gì, có support CRI/OCI/host versions, patch/telemetry/rollback thế nào?
3. **Managed Kubernetes và container services:** Control plane/nodes/network/IAM/data nào thuộc supplier, gì vẫn thuộc khách hàng, log/IR/DR/exit thực thi được không?

**Cách ra quyết định theo sáu bước:**

~~~text
1. Scope
   -> legal entity, product/version/region, use case, data, privileges

2. Threat model
   -> identity, supply chain, runtime, multi-tenant and outage boundaries

3. Hard gates
   -> publisher trust, artifact control, patch support, IAM, privacy, IR, exit
   -> FAIL => do not approve production scope

4. Evidence
   -> signatures/SBOM/provenance, docs/audits, sandbox tests, timelines
   -> UNKNOWN => request evidence/HOLD

5. Compare
   -> weighted score, operational fit, lifecycle, cost, residual risk
   -> conditional acceptance requires named owner/expiry

6. Operate
   -> admission + observed image/runtime checks
   -> recurring advisories, CVE remediation, DR/exit drills, vendor re-review
~~~

### 29.1. Một câu hỏi tốt hơn “nhà cung cấp nào tốt nhất?”

> “**Nhà cung cấp nào đáp ứng được các hard gates đối với workload/data/tier này, có bằng chứng độc lập về artifact và runtime boundary, cho phép tổ chức giữ quyền kiểm soát bảo mật trong quá trình vận hành, và có khả năng phản ứng/khôi phục/rời dịch vụ khi xảy ra sự cố?**”

Không thể đưa ra câu trả lời có trách nhiệm nếu thiếu thông tin về product edition, version, region, contract, identity và threat model cụ thể. **APPROVED** luôn có phạm vi; không phải con dấu an toàn vĩnh viễn cho toàn bộ vendor.

### 29.2. Mẫu báo cáo quyết định cuối

~~~yaml
decision_id: VENDOR-CONTAINER-EXAMPLE-007
assessment_as_of: "YYYY-MM-DD"
supplier_product_scope: "Supplier A / service X / region Y / release Z"
workload_risk_tier: "TIER_1_CRITICAL"
data_classification: "synthetic lab -> production review required"
hard_gates:
  publisher_trust: PASS
  vulnerability_patch_support: PASS
  identity_and_audit: PASS
  data_privacy: PASS
  disaster_recovery_exit: PENDING_EVIDENCE
weighted_score: 83
score_scale: 100
decision: HOLD
reason: "Critical DR/exit gate not yet verified"
required_actions:
  - "Run synthetic restore and exit PoC"
  - "Obtain contract RTO/RPO and ownership matrix"
evidence_register: "controlled-reference"
approver: "authorized risk owner"
exception_expiry: null
next_review_date: "YYYY-MM-DD"
~~~

Đây là minh họa: dù các điểm còn lại tốt và score 83, **hard gate DR/exit còn PENDING nên kết luận HOLD**, không phải APPROVED.

**Kết luận dành cho người học DEVSECOPS_CONTAINER_SECURITY:** Chọn image, runtime và dịch vụ container là quyết định cấp quyền tin cậy cho **source, builder, registry, kernel boundary, IAM, dữ liệu và điều hành sự cố**. Hãy yêu cầu bằng chứng cho đúng artifact và môi trường, dùng kiểm thử an toàn để xác nhận kiểm soát có hiệu lực, đánh giá rủi ro còn lại và chuẩn bị cả phương án **rời nhà cung cấp** ngay khi bắt đầu hợp đồng.

## Tài liệu tham khảo chính thức và khuyến nghị đọc thêm

1. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): mối đe dọa container image, registry, orchestrator, host và runtime.
2. [NIST SP 800-218 — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final): yêu cầu practices phát triển phần mềm an toàn và supply-chain risk.
3. [NIST SP 800-161 Rev.1 — Cybersecurity Supply Chain Risk Management Practices](https://csrc.nist.gov/pubs/sp/800/161/r1/final): đánh giá rủi ro nhà cung cấp và chuỗi cung ứng.
4. [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): governance, supply chain risk, identify/protect/detect/respond/recover.
5. [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): OCI manifests, indices, layers và image digests.
6. [Open Container Initiative — Runtime Specification](https://github.com/opencontainers/runtime-spec): OCI runtime contracts và process/container configuration.
7. [Open Container Initiative — Distribution Specification](https://github.com/opencontainers/distribution-spec): registry/distribution APIs và artifact identity.
8. [Kubernetes — Container Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digests, pull behavior và caching.
9. [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/): CRI integration và runtime configuration.
10. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime handlers và scheduling.
11. [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node status và runtime/kubelet information.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): workload hardening controls và admission baselines.
13. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn modes và versioning.
14. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI-dependent network isolation.
15. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, privileges, seccomp và capabilities.
16. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policy/backend và evidence retention.
17. [Kubernetes — Kubernetes Security Overview](https://kubernetes.io/docs/concepts/security/overview/): cluster security, authentication và controls.
18. [Sigstore Documentation](https://docs.sigstore.dev/): Cosign image signature/attestation verification và trust identity.
19. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): build provenance/integrity requirements.
20. [in-toto Attestation Framework](https://in-toto.io/): signed supply-chain statements và provenance.
21. [SPDX — Software Bill of Materials](https://spdx.dev/): SBOM format và inventory exchange.
22. [CycloneDX — Bill of Materials Standard](https://cyclonedx.org/): SBOM và dependency inventory.
23. [CISA — Software Bill of Materials](https://www.cisa.gov/sbom): SBOM guidance và supply-chain transparency.
24. [OpenSSF Scorecard](https://securityscorecards.dev/): upstream OSS project security signals; chỉ là đầu vào, không phải chứng nhận.
25. [OpenSSF Best Practices Badge](https://www.bestpractices.dev/): project development practices và security process signals.
26. [OCI Artifacts and Referrers](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): quan hệ artifact như signatures/SBOM và registry capabilities.
27. [containerd Documentation](https://containerd.io/docs/): CRI/runtime architecture và operational guidance.
28. [CRI-O Project](https://cri-o.io/): Kubernetes CRI implementation và project lifecycle.
29. [gVisor Documentation](https://gvisor.dev/docs/): user-space kernel sandbox model và compatibility.
30. [Kata Containers Documentation](https://katacontainers.io/): VM-based container isolation và integration model.

> **Giới hạn phiên bản, pháp lý và nguồn:** Đây là tài liệu đào tạo, không phải đánh giá thực tế một vendor, chứng nhận compliance, tư vấn pháp lý hoặc bảo đảm không còn CVE. SLSA/Sigstore/OCI/Kubernetes/CRI/RuntimeClass, cloud managed services, registry/image tooling và data residency regulations thay đổi theo phiên bản, product edition, region, thời điểm và hợp đồng. Mọi ví dụ về vendor, SLA, điểm số, scope, image digest, identity và lệnh CLI là mô phỏng; chỉ thực hiện phép kiểm trên sandbox được cấp quyền, với tools/evidence hiện hành. **Không chọn nhà cung cấp chỉ vì thương hiệu/điểm số, không bỏ qua hard gate, không thử exploit/escape hay thay runtime/cluster production để “xác minh” nhà cung cấp.**
