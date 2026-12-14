# Quy trình ngoại lệ có lý do, thời hạn và biện pháp bù đắp

## 1. Vì sao quản trị ngoại lệ là một phần của bảo mật container?

Trong một hệ thống DevSecOps trưởng thành, chính sách bảo mật cần đủ nghiêm để bảo vệ chuỗi cung ứng và runtime, nhưng một số tình huống kỹ thuật có thể khiến team chưa thể đáp ứng đầy đủ một yêu cầu tại thời điểm phát hành: vendor chưa có bản vá, thư viện có false positive cần xác minh, một agent hệ thống cần quyền đặc biệt, hoặc chuyển đổi workload cũ sang Pod Security Restricted chưa hoàn tất.

**Ngoại lệ bảo mật (security exception)** là quyết định có kiểm soát cho phép một trường hợp được xác định cụ thể **tạm thời không đáp ứng một điều khoản chính sách**, với căn cứ, quyền phê duyệt, thời hạn, biện pháp bù đắp, tín hiệu theo dõi và phương án chấm dứt. Ngoại lệ **không** phải giấy phép bỏ qua tất cả scanner, admission, RBAC hoặc các giới hạn chạy container. Ngoại lệ cần có khả năng **được truy vết, kiểm tra lại và tự hết hiệu lực**.

Các tình huống liên quan module **DEVSECOPS_CONTAINER_SECURITY**:

- Image chứa một CVE được xác nhận ảnh hưởng nhưng upstream chưa phát hành bản sửa cho distro đang chạy.
- Một công cụ SCA đánh dấu package phiên bản upstream cũ, trong khi bản phát hành distro có **backport security fix** được vendor xác nhận.
- Container legacy chưa chuyển được sang non-root; team đề xuất ngoại lệ trong môi trường test, với lộ trình thay đổi UID/permissions.
- Một DaemonSet do platform quản lý cần quyền host hoặc kernel instrumentation mà Pod ứng dụng thông thường không được cấp.
- Admission yêu cầu image signature/provenance/SBOM nhưng một job migration cũ chưa hoàn thiện pipeline ký.
- Workload cần network egress tới một endpoint hẹp trong thời gian migration, dù baseline NetworkPolicy đang cấm.

Chủ đề **“Quy trình ngoại lệ có lý do, thời hạn và biện pháp bù đắp”** nằm trong chương **Quản trị bảo mật**. Mục tiêu là hình thành **risk decision có bằng chứng**, không chỉ cách viết một dòng allowlist. Người học sẽ liên hệ kết quả với image build, quét CVE, SBOM/provenance, registry, secrets, Linux privileges, Pod/Kubernetes, giám sát runtime và ứng phó sự cố.

### Mục tiêu học tập

1. Phân biệt **ngoại lệ chính sách**, **false positive**, **VEX not affected**, **risk acceptance**, **break-glass** và **permanent policy change**.
2. Thiết kế quy trình từ request, threat model, impact analysis, approval, policy implementation, monitoring tới expiry và closure.
3. Xác định phạm vi ngoại lệ theo image digest, workload identity, namespace, environment, policy ID và resource/behavior, tránh wildcard nguy hiểm.
4. Chứng minh **lý do nghiệp vụ/kỹ thuật**, mức phơi nhiễm, thời hạn giới hạn và người chịu trách nhiệm.
5. Chọn biện pháp bù đắp **độc lập, có thể kiểm chứng**, không chỉ liệt kê controls hiện hữu hoặc diễn đạt chung chung.
6. Viết metadata ngoại lệ có schema rõ, làm lab validation **không cài chính sách bypass lên cluster**.
7. Kiểm Kubernetes admission bằng positive/negative server-side dry-run trên namespace thử nghiệm; không cấp privileged hoặc hostPath thật.
8. Thiết kế CI/policy-as-code với tests positive/negative, deny-by-default, tự động vô hiệu hóa khi hết hạn, audit trail và cảnh báo.
9. Lập tiêu chí **APPROVE / REJECT / NEED_MORE_EVIDENCE / REVOKE / CLOSE**, thực hành xử lý sự cố do exception quá rộng.
10. Xây hồ sơ review định kỳ, owner/RACI và báo cáo rủi ro tồn đọng cho security governance.

**Giới hạn an toàn:** Chỉ dùng dữ liệu giả và namespace Kubernetes test được cấp phép. Không tạo workload privileged, không gắn Docker/containerd socket hay hostPath node, không đưa credential vào exception record, không sửa cluster-wide admission policies hoặc exemptions thật. Tài liệu có ví dụ YAML **đặc tả quy trình**: phần nào không phải schema Kubernetes/Kyverno/Gatekeeper native sẽ được đánh dấu rõ, không áp trực tiếp bằng kubectl.

## 2. Phân biệt các loại quyết định: không phải finding nào cũng cần ngoại lệ

| Loại | Ví dụ | Hướng xử lý đúng | Cảnh báo |
| --- | --- | --- | --- |
| **Fix thông thường** | Base image có version patched | Cập nhật image và rollout đúng digest | Không mở ngoại lệ chỉ vì release chưa kịp review |
| **False positive** | Scanner gắn nhầm package/distro | Sửa dữ liệu/triage và bằng chứng vendor | Không ghi “fixed” nếu artifact chưa thay |
| **Vendor backport** | Upstream cũ, distro release đã vá | Đối chiếu advisory cho đúng OS package revision | Không so version upstream bằng chuỗi đơn giản |
| **VEX not affected** | Thành phần có mặt nhưng điều kiện khai thác không tồn tại, được chứng minh | Phát hành VEX theo subject và trạng thái phù hợp | VEX không phải “bỏ qua mọi CVE” |
| **Ngoại lệ tạm thời** | CVE đang ảnh hưởng, fix chưa có, exposure được giảm trong thời hạn | Request + risk owner + compensating controls + expiry | Không biến thành waiver vĩnh viễn |
| **Risk acceptance** | Owner được ủy quyền chấp nhận rủi ro tồn dư | Văn bản quyết định có phạm vi, review, tài liệu | Không đồng nghĩa được phép phá hard safety guardrails |
| **Policy change** | Quy định hiện tại gây false-positive diện rộng, cần điều chỉnh chính sách | Review chính sách, versioning, regression tests | Không giải quyết bằng 1.000 exception giống nhau |
| **Break-glass** | Sự cố khẩn cấp cần quyền tạm thời theo playbook | Phê duyệt/giám sát hậu kiểm, TTL ngắn, traceability | Khác đường exception thường kỳ |
| **Emergency remediation** | Active compromise hoặc exfil | Contain/revoke/rebuild trước; lập IR record | Không dùng ngoại lệ để trì hoãn containment |

**Nguyên tắc:** Nếu finding đã được xác minh là **không ảnh hưởng** hoặc patch đã có, việc ghi ngoại lệ “CVE đang tồn tại” có thể làm sai inventory. Hãy phân loại trạng thái chính xác; tài liệu về **VEX** (Vulnerability Exploitability eXchange) phải gắn **subject/component/vulnerability** và bằng chứng, không chỉ một chuỗi “not_affected” tự đặt.

### 2.1. Bốn quyết định tách biệt

1. **Có thực sự lệch chính sách?** Kiểm rule version, artifact và behavior.
2. **Có rủi ro bảo mật thực không?** Xem reachability, credentials/permissions, network exposure, tenant/node boundary.
3. **Ngoại lệ có được cấp không?** Chỉ sau khi đánh giá controls bù đắp và quyền phê duyệt.
4. **Có nên phát hành workload không?** Dù exception hợp lệ, availability/functional/security gate khác vẫn có thể chặn.

Được phê duyệt ngoại lệ cho **một CVE cụ thể** không cho phép bỏ qua image signing, Pod Security hoặc egress controls còn lại.

## 3. Khi nào tuyệt đối không xử lý bằng ngoại lệ thông thường?

Một số tình huống có nguy cơ cao hoặc mất kiểm soát phạm vi:

- Workload ứng dụng muốn mount **/var/run/docker.sock** hoặc containerd/CRI socket chỉ vì pipeline build “tiện hơn”.
- Pod do tenant vận hành đòi **privileged: true**, hostPID, hostNetwork hoặc hostPath nhạy cảm mà không có thiết kế quyền/vùng tin cậy.
- Policy yêu cầu xác minh image digest/signature nhưng request chỉ cho phép **mọi image unsigned ở production** vô thời hạn.
- Nhóm đề xuất tắt logging/runtime detector, làm rỗng audit hoặc mở egress **0.0.0.0/0** không có scope.
- Cần sử dụng credential/root kubeconfig trong app container khi có workload identity/RBAC tối thiểu khả thi.
- Lỗ hổng đang bị khai thác trong môi trường của tổ chức nhưng exception được dùng để tránh incident response.
- Request không có owner, evidence, thời hạn hoặc không biết chính xác service/namespace/image nào chịu tác động.

Đường xử lý: **REJECT** request mơ hồ/quá rộng, yêu cầu thiết kế lại hoặc chuyển tới hội đồng/authority có thẩm quyền đối với rủi ro đặc biệt. Đây không phải khẳng định rằng mọi quyền privileged trên host đều bị cấm: một **platform-owned security agent** có thể cần quyền đặc biệt, nhưng phải có threat model, node pool tách biệt, quyền nhỏ nhất khả thi, image/provenance kiểm soát, logging và phê duyệt độc lập. Không thực hành bằng Pod privileged trong bài học này.

### 3.1. Cách thay yêu cầu nguy hiểm bằng thiết kế an toàn hơn

| Yêu cầu ban đầu | Rủi ro | Hướng thay thế trước ngoại lệ |
| --- | --- | --- |
| Mount Docker socket vào CI runner | Daemon API có thể điều khiển host | Rootless isolated builder, BuildKit remote có auth, dedicated runners |
| Chạy root chỉ để ghi file | Container UID và permissions không đúng | Chỉnh file ownership, fsGroup/volume permissions, USER không root |
| Bật privileged để đọc metrics | Mở quyền host rộng | Agent do platform quản lý, eBPF/CRI permissions có scope |
| Cho egress Internet toàn bộ | Data exfil/command-and-control | Allowlist FQDN/IP/port theo CNI/egress proxy, TTL và logging |
| Tắt verify TLS vì cert lỗi | MITM và mất peer authentication | Sửa CA chain, certificate/issuer và mTLS |
| Tắt admission toàn namespace | Bypass nhiều controls không liên quan | Exception target policy/workload và thời hạn; nếu không hỗ trợ thì thiết kế lại |
| Ignore mọi CVE Critical | Che lỗ hổng mới | Triage từng CVE/component/digest, risk owner và rescans |
| Dùng SA quyền cluster-admin | Lateral movement/control plane risk | RBAC role tối thiểu, token audience/expiry, automount false nếu không cần |

**Compensating control không thể bù cho một quyền host không cần thiết chỉ bằng “monitoring sẽ phát hiện”.** Ưu tiên loại bỏ exposure; detection/response là tầng bổ sung, không tự đưa rủi ro về mức chấp nhận được.

## 4. Risk assessment: đánh giá trước khi chấp nhận phần còn lại

### 4.1. Đầu vào tối thiểu

| Yếu tố | Cần ghi | Nguồn xác minh |
| --- | --- | --- |
| **Asset criticality** | Dịch vụ, owner, dữ liệu nhạy cảm, SLO, tenant | Service catalog và app owner |
| **Affected artifact** | OCI digest, distro, package version, architecture | SBOM, registry, scanner |
| **Exposure** | Public/internal endpoint, reachable path, network controls | Ingress/CNI/Firewall/App logs |
| **Identity/privilege** | SA/RBAC, Linux capabilities, host mounts, node pool | PodSpec, admission, effective runtime |
| **Exploitability** | Advisory, exploit prerequisites, active exploitation signals | Vendor sources, threat intel và IR |
| **Likelihood** | Cửa khai thác, có external input, attacker prerequisites | Threat model, attack path |
| **Impact** | Confidentiality/integrity/availability, host/tenant blast radius | Data classification, platform analysis |
| **Control efficacy** | Biện pháp bù đắp có thể đo, ai vận hành | Test evidence, policy/telemetry |
| **Duration** | Khoảng thời gian exception hoạt động | Deadline fix, TTL policy |
| **Residual risk** | Rủi ro còn lại và owner chấp nhận | Risk register, approval record |

### 4.2. Tư duy lượng hóa rủi ro

Có thể dùng **likelihood x impact** theo ma trận của tổ chức để so sánh thứ tự ưu tiên, nhưng điểm số không thay thế đánh giá kỹ thuật. Ví dụ một CVE remote-code-execution trong dịch vụ public có ServiceAccount quyền rộng thường đáng lo hơn một package không được load trong batch sandbox, dù cả hai cùng CVSS. Cần phân biệt **CVSS** (thuộc tính của vulnerability) với **rủi ro của workload** (các controls, reachability và hậu quả cụ thể).

**Mức nguy cơ còn lại sau controls bù đắp** phải được risk owner chấp nhận trong giới hạn thẩm quyền. Không đặt mức “Low” chỉ bằng cách chọn arbitrary weights. Nếu có thiếu telemetry hoặc chưa verify reachability, đánh dấu **UNKNOWN**, không giả định “not affected”.

### 4.3. Quy tắc quyết định minh họa

| Điều kiện | Hướng mặc định |
| --- | --- |
| Đã có fix được hỗ trợ và test được trong thời hạn hợp lý | **REMEDIATE**, không mở exception dài hạn |
| Finding sai hoặc vendor backport verified | **CORRECT_TRIAGE**, lưu evidence |
| Fix chưa có, exposure thấp và controls đã kiểm | **REVIEW_FOR_TIME_BOXED_EXCEPTION** |
| Fix chưa có, controls chưa verify hoặc residual risk không rõ | **NEED_MORE_EVIDENCE / HOLD** |
| Compromise đang diễn ra, credential exposed, container runtime socket bị lạm dụng | **INCIDENT_RESPONSE / REJECT ordinary exception** |
| Ngoại lệ không có owner/expiry/approval độc lập | **REJECT** |
| Scope wildcard toàn cluster hoặc policy ID không rõ | **REJECT** |
| Expiry đã qua hoặc workload/image thay đổi ngoài scope | **DENY/REVOKE/REASSESS** |

Đây là **logic mẫu**, không phải quy định pháp lý hay SLA chung. Thời hạn tối đa, các ngưỡng Critical/High, quyền ký duyệt và cơ chế break-glass phải do tổ chức phê chuẩn, lưu version và áp dụng nhất quán.

## 5. Vòng đời ngoại lệ có kiểm soát

~~~mermaid
flowchart TD
    I["Finding hoặc request"] --> T{"Triage thực tế?"}
    T -- "False positive/not affected" --> FIX["Sửa classification/VEX, lưu evidence"]
    T -- "Noncompliance có thật" --> R["Request có owner, scope, rationale, deadline"]
    R --> A["Threat model, exposure, residual risk"]
    A --> C["Controls bù đắp và test evidence"]
    C --> P{"Approvals đủ và độc lập?"}
    P -- "No" --> HOLD["HOLD / REJECT"]
    P -- "Yes" --> G["Record có TTL, policy/version, scope"]
    G --> TEST["Positive/negative policy tests"]
    TEST --> MON["Activate + logging + continuous monitoring"]
    MON --> D{"Hết hạn, drift hoặc incident?"}
    D -- "Yes" --> REV["Revoke/deny và xử lý rủi ro"]
    D -- "No" --> W["Review theo chu kỳ, mốc fix"]
    W --> D
    REV --> CL["Remediate + close + verify"]
~~~

### 5.1. Intake và xác minh nguồn

Request phải nêu **rule ID**, reason, service/environment, image digest hoặc immutable workload identity, affected configuration và đề xuất sửa lỗi. Security reviewer kiểm có thật vi phạm không, có alternative ít rủi ro hơn không, có lịch fix đã cam kết không. **Không chấp nhận ảnh chụp màn hình “scan đỏ” làm evidence duy nhất**; cần artifact identity, scanner/advisory version và affected path.

### 5.2. Thiết kế compensating controls trước khi phê duyệt

Mỗi control cần tên, owner, trường hợp bao phủ, **bằng chứng được kiểm thử**, sức sống vận hành và fallback khi control mất hiệu lực. Ví dụ NetworkPolicy có object trong API **không tự chứng minh** CNI thực sự chặn egress; cần test và/or CNI flow verdict. “Giám sát log hàng ngày” không đủ nếu không xác định alert rule/SLI/on-call và điều kiện thu hồi.

### 5.3. Phê duyệt độc lập và segregation of duties

Người request không tự phê duyệt rủi ro của chính mình. Người vận hành policy không tự thay đổi và tự xác nhận kết quả mà không có audit. Tùy mức độ, người phê duyệt có thể gồm:

- **Application owner:** Xác nhận nhu cầu nghiệp vụ và remediation plan.
- **Security reviewer:** Kiểm threat model, control efficacy, policy scope và logging.
- **Platform/SRE owner:** Xác nhận Kubernetes, node/CRI/CNI, admission, khả năng rollback và tác động đến tenants.
- **Risk owner được ủy quyền:** Chấp nhận residual risk và deadline; critical cross-tenant/host risks có thể cần cấp phê duyệt cao hơn.
- **Audit/compliance:** Kiểm evidence và tiến độ ngoại lệ, không nhất thiết là người phê duyệt mọi yêu cầu.

### 5.4. Có thời hạn ngắn và không gia hạn âm thầm

- Ghi **notBefore** và **expiresAt** theo UTC RFC3339, không dùng “đến khi xong”, “Q1” hoặc “vĩnh viễn”.
- Policy evaluator phải **deny khi expiresAt <= now**, trừ điều khoản/approval mới được ký.
- Gia hạn là **một quyết định mới** dựa trên rủi ro hiện tại, evidence kiểm tra lại, tiến độ fix và owner. Không auto-renew.
- Cảnh báo trước hạn theo quy trình (ví dụ 7/3/1 ngày cho kỳ dài), có escalation và ticket; không ngầm mở dài hơn khi owner nghỉ.
- Khi expired, **new deployments/request admissions** phải bị chặn nếu chính sách áp tại admission. **Pods đã tồn tại thường không tự bị xóa** chỉ vì admission exception hết hạn; cần controller/remediation/ongoing audit để đưa runtime về compliance.
- Nếu admission/policy engine mất telemetry, quyết định fail-closed/fail-open phải được phê duyệt rõ ở tầng hệ thống. Không cho một ngoại lệ lỗi kích hoạt bypass toàn cục.

### 5.5. Closure bắt buộc có kiểm chứng

Đóng ngoại lệ chỉ khi:

1. Artifact/policy violation thực sự được sửa, hoặc exception được hủy vì workload không còn.
2. CI/registry/cluster admission áp policy bình thường và negative test bị chặn.
3. Các Pod đang chạy đã chuyển image digest/config tuân thủ; chỉ sửa Git/manifest không đủ.
4. Các alerts, network exposure và credentials liên quan được rà soát.
5. Risk register, audit trail, owner và chính sách exception đã được cập nhật.
6. Không còn policy bypass/allowlist cũ trong các hệ thống khác.

## 6. Ngoại lệ phải có scope hẹp đến mức có thể kiểm chứng

### 6.1. Danh tính đối tượng

| Thuộc tính scope | Lợi ích | Điều cần tránh |
| --- | --- | --- |
| **environment** | Staging khác production | “all environments” không có luận cứ |
| **cluster / namespace** | Định vị Kubernetes workload | Namespace wildcard, được tenant tự đổi nhãn thành trusted |
| **service / owner** | Accountability | Owner chỉ là tên tùy ý không có identity mapping |
| **workload UID/selector** | Gắn đúng controller/ServiceAccount | Pod UID thay khi rollout; label tự khai có thể bị spoof |
| **OCI image digest** | Chỉ artifact immutable đã đánh giá | Dùng mutable tag hoặc mọi digest của repository |
| **policy / rule ID** | Đúng rule bị vi phạm | Skip cả engine/scanner hoặc mọi critical |
| **finding ID + package PURL** | Chỉ thành phần/CVE cụ thể | CVE ID một mình khi nhiều packages/images |
| **resource action/path/endpoint** | Network/file/API scope chi tiết | Path glob quá rộng, 0.0.0.0/0 không cần |
| **time window** | Hết hạn tự động | TTL mơ hồ hoặc phụ thuộc máy client |
| **approval identity** | Truy trách nhiệm rõ | Chỉ “đã duyệt qua chat” không có audit |

Một **Pod UID** giúp forensic correlation nhưng không phù hợp làm scope cố định cho Deployment rolling (Pods mới có UID mới). Với exception rollout, dùng controller identity do platform xác minh, immutable digest, ServiceAccount và namespace, sau đó đánh giá từng Pod UID quan sát được. Không tin vào một label tenant tự gắn là bằng chứng owner được duyệt.

### 6.2. Không cho scope mở rộng khi thay image

Một ngoại lệ CVE gắn **digest A** không được kế thừa cho **digest B** chỉ vì cùng tag. Bản B có SBOM/package inventory khác, có thể đã fix CVE cũ hoặc thêm CVE mới. Khi image đổi, CI kiểm lại; nếu vẫn cần exception thì request mới hoặc review/amend với đầy đủ evidence. Tương tự, mở từ staging sang production, cluster khác hoặc ServiceAccount quyền rộng hơn đều là **material scope change** cần phê duyệt mới.

## 7. Biện pháp bù đắp cần đánh đúng đường tấn công

| Rủi ro chưa khắc phục | Prevention / giảm exposure | Detection | Response / kiểm chứng |
| --- | --- | --- | --- |
| CVE parser có thể nhận untrusted input | Giới hạn size/complexity, tắt feature lỗi, isolate endpoint | App error/abuse metrics, IDS/runtime alerts | Test negative, release fix, threshold và revoke |
| Container phải chạy root tạm trên staging | Non-privileged, cap drop, seccomp RuntimeDefault, RO rootfs, no host mounts | Exec/file access/privilege attempt logs | Test UID/FS và deadline chuyển non-root |
| App cần API server token | RBAC tối thiểu, projected short-lived token/audience, egress giới hạn | Kubernetes API audit, token use patterns | Verify SA permissions và rotate/revoke khi nghi lộ |
| Egress exception tới partner | Allow destination/port cụ thể, proxy auth, TLS validation | CNI/egress gateway flows, anomaly alerts | Positive allowed / negative denied flows |
| Chưa ký được image của một test job | Chỉ staging, digest pinned, trusted registry, restricted SA, no external egress | CI artifact audit, digest/imageID verification | Pipeline signing milestone, deny prod |
| System agent cần host telemetry | Platform-owned dedicated node pool, review capabilities/host mounts | Node audit, agent health, runtime socket operations | Canary, periodic permission review, revoke on drift |

**Control tốt phải ngăn/giảm đúng attack path.** Ví dụ “Pod chạy non-root” chưa đủ để bù cho Docker socket rootful bị mount nếu socket permissions/daemon API vẫn cho phép kết nối. Dùng Docker socket ở app Pod nên được **thiết kế lại** thay vì mặc định chấp nhận exception. Một NetworkPolicy đối với CNI không thực thi cũng không được tính là control đã hoạt động.

### 7.1. Mô hình ba tầng

- **Preventive:** giảm quyền và khả năng tiếp cận mục tiêu (RBAC, network segmentation, no host mounts, input bounding).
- **Detective:** phát hiện failure, drift hoặc lạm dụng (Falco/Tetragon, audit/CNI flows, image verification events).
- **Corrective:** khả năng khoanh vùng/thu hồi (stop Job, rollback digest, rotate creds, isolate node theo runbook).

Một exception Critical dựa **chỉ** vào detection mà không có prevention/response thực tế thường có residual risk lớn. Khi control bù đắp fail, phải có **alert/automatic HOLD/revocation path** theo policy được duyệt.

## 8. Biểu mẫu ngoại lệ chuẩn — metadata minh họa, không áp trực tiếp

Đây là **schema nghiệp vụ giả lập**, **không phải Kubernetes CRD, Kyverno PolicyException hay Gatekeeper object**. Không chạy kubectl apply với mẫu này.

~~~yaml
apiVersion: governance.demo.invalid/v1
kind: SecurityExceptionRequest
metadata:
  id: EXC-DEMO-004
  title: Temporary waiver for synthetic image finding
spec:
  requester: team-payments
  businessOwner: payments-product-owner
  technicalOwner: payments-service-owner
  securityReviewer: security-reviewer-A
  riskApprover: risk-authority-B
  createdAt: "2027-02-01T09:00:00Z"
  notBefore: "2027-02-01T10:00:00Z"
  expiresAt: "2027-02-07T10:00:00Z"
  state: approved
  scope:
    environment: staging
    cluster: lab-cluster
    namespace: payments-staging
    workload: payments-api
    serviceAccount: payments-runtime
    imageDigest: "sha256:DEMO_DIGEST_NOT_REAL"
    policyId: image-vulnerability-gate
    vulnerabilityId: DEMO-CVE-ONLY
    component: pkg:deb/demo-library@demo-1
  rationale:
    businessNeed: "Synthetic integration demo depends on vendor fix pending"
    alternativesConsidered:
      - "Disable affected feature"
      - "Rebuild with supported patch when available"
    remediationTicket: SEC-DEMO-404
    remediationMilestone: "2027-02-06T12:00:00Z"
  compensatingControls:
    - id: CTL-RESTRICT-EGRESS
      type: preventive
      owner: platform
      evidence: "CNI staging allow/deny policy test ID"
    - id: CTL-RUNTIME-DETECT
      type: detective
      owner: security-operations
      evidence: "Runtime alert + node coverage test ID"
    - id: CTL-ROLLBACK
      type: corrective
      owner: sre
      evidence: "Staging rollback drill ID"
  risk:
    residualLevel: medium
    evidence: "Threat-model review ID"
    acceptedBy: risk-authority-B
  approvals:
    - actor: security-reviewer-A
      decision: approve
      at: "2027-02-01T09:30:00Z"
    - actor: risk-authority-B
      decision: accept-residual-risk
      at: "2027-02-01T09:45:00Z"
  monitoring:
    reviewEveryDays: 1
    onCall: secops-staging
    revokeOn:
      - "scope drift"
      - "active exploitation"
      - "control failure"
      - "expiry reached"
~~~

Mọi ID/digest ở đây **không phải dữ liệu thật**. Một exception production nên có **machine-readable schema** và references tới ticket, digest, advisory, policy, controls evidence, approvals, timezone và logs; không lưu raw Secrets hoặc access tokens vào record.

### 8.1. Bắt buộc theo chính sách

- **Reason:** Vì sao remediation hiện tại chưa làm được, trade-off và các phương án khác đã xem xét.
- **Owner:** Người chịu trách nhiệm khắc phục, người duyệt độc lập và risk authority.
- **Scope:** Artifact/workload/environment/rule cụ thể, không wildcard.
- **Expiry:** Thời hạn cứng, điều kiện tự đóng và nhắc review.
- **Compensating controls:** Mỗi control có mã, người vận hành, test/evidence và trạng thái.
- **Residual risk:** Mức còn lại sau control, bằng chứng và authority accept.
- **Plan:** Ticket và mốc fix đo được, có rollback hoặc alternative.
- **Continuous checks:** Drift, vulnerability refresh, new exploit intel, runtime incident.
- **Audit:** Ai yêu cầu/sửa/duyệt/revoke, khi nào, vì sao và version nào của policy.

## 9. Phê duyệt, RACI và tách nhiệm vụ

| Hoạt động | App owner | Security | SRE/Platform | Risk authority | Audit |
| --- | --- | --- | --- | --- | --- |
| Mở request + business justification | R/A | C | C | I | I |
| Chứng minh CVE/config thực tế | R | A/R | C | I | I |
| Thiết kế/tập kiểm controls bù đắp | R | A | R | C | I |
| Xác nhận rollout/rollback và blast radius | C | C | A/R | I | I |
| Quyết định accept residual risk | C | R/C | C | A | I |
| Áp dụng exception vào policy engine | I | A/C | R | I | I |
| Giám sát, cảnh báo expiry/drift | R | A | R | I | C |
| Revoke khi control fail/incident | R | A | R | C | I |
| Close sau fix và verification | R | A | R | I | C |

**Chú thích:** R = Responsible, A = Accountable, C = Consulted, I = Informed. Bảng là **mẫu tham khảo**, tổ chức phải xác định người có quyền ký quyết định tương ứng mức risk. Nguyên tắc quan trọng: **requester không phải approver duy nhất**, policy maintainer không tự vô hiệu hóa giám sát, và quyền **risk acceptance** không được ngầm suy từ quyền merge code.


## 10. Policy enforcement ở từng điểm của chuỗi cung ứng

### 10.1. Từ CI tới Kubernetes runtime

~~~mermaid
flowchart TD
    CODE["Source, SBOM, vuln scan và CI tests"] --> G1{"Build/CI gate"}
    G1 -- "Policy pass" --> REG["Signed immutable image digest ở registry"]
    G1 -- "Scoped valid exception" --> REG
    G1 -- "No evidence/expired" --> DENY["BLOCK + owner ticket"]
    REG --> G2{"Registry/admission verification"}
    G2 -- "Exact digest/policy pass" --> POD["Create/update Kubernetes workload"]
    G2 -- "Mismatch/unsigned" --> DENY
    POD --> MON["Runtime, audit, drift và policy conformance"]
    MON --> EX{"Expiry hoặc scope/control drift?"}
    EX -- "Yes" --> REVOKE["Revoke exception + remediate runtime"]
    EX -- "No" --> REVIEW["Periodic review và remediation progress"]
~~~

**Điểm enforcement không hoán đổi được:**

- **CI/SCA:** Khi build image, kiểm OS/language findings, lockfile, SBOM, policy ID và exception gắn đúng source/digest.
- **Registry/artifact:** Lưu immutable image digest, signature, SBOM, provenance, approval và vulnerability triage. Đừng sửa tag mutable để tái sử dụng exception.
- **Kubernetes admission:** Kiểm PodSpec được chấp nhận: image verification, Pod Security, hostPath/privileged, RBAC, namespace policy và ngoại lệ nếu engine thực sự hỗ trợ.
- **Runtime:** Theo dõi actual container imageIDs, permissions/mounts, exec/egress, token access và alert khi control mất hiệu lực.
- **Periodic reconciliation:** Tìm exception expired hoặc policy configuration drift; không phụ thuộc duy nhất vào admission tại thời điểm Pod create.

### 10.2. Kubernetes không có một đối tượng ngoại lệ thống nhất cho mọi policy

- **Pod Security Admission (PSA)** cho phép cấu hình enforce/audit/warn theo namespace và có **exemptions** do cluster administrator cấu hình ở admission plugin cho các đối tượng/identity nhất định. Một namespace có label **enforce=restricted** không tự tạo được exception một Pod bằng annotation tùy ý. Exemption hoặc hạ label có thể ảnh hưởng nhiều workloads; phải được quản trị thận trọng.
- **Kyverno** có cơ chế policy exception với điều kiện/version/phạm vi tùy setup; không mặc định TTL và tự vô hiệu mọi Pod đang chạy. Kiểm schema, feature gates và policy-specific match theo version.
- **OPA Gatekeeper** dùng ConstraintTemplates/Constraints/Config/exemption patterns theo phiên bản và triển khai; scope exclusions quá rộng có thể bỏ qua nhiều policies. Dùng constraint templates và tests đã được review, không copy schema của công cụ khác.
- **Kubernetes ValidatingAdmissionPolicy** và webhook có rule/parameter riêng; bản thân metadata request trong bài **không** phải ValidatingAdmissionPolicy object.

**Quy trình chung:** Governance record phải được **biến đổi thành exception native có scope tương đương** qua controller/CI do platform quản lý, có audit và lifecycle/expiry monitoring. Nếu engine không thể biểu diễn ngoại lệ hẹp, **không giảm toàn cluster về allow** để mô phỏng; chọn công nghệ hoặc kiến trúc phù hợp.

### 10.3. Bảo vệ chính exception store

Kho ngoại lệ phải được xử lý như **security configuration**:

- Code review và policy-as-code, protected branch, signed commits/attestations nếu áp dụng.
- RBAC: requester chỉ được đề nghị; reviewer/risk authority ký duyệt; deployer chỉ apply đã duyệt.
- Immutable/audited change history, ticket IDs, UTC timestamps và quan hệ với CI/app release.
- Cảnh báo thêm/sửa/xóa allowlists, hạ admission policies, đổi expiration hoặc áp dụng nhiều namespace.
- Không lưu bearer token, private key, Secret payload, credentials build/registry vào records.
- Định kỳ kiểm **exception inventory** với cluster/registry runtime để biết exemption còn sống dù ticket đã đóng.

## 11. Lab A — Kiểm chính sách ngoại lệ bằng Python offline, không cần cluster

### 11.1. Mục tiêu

Lab này dùng **Python 3 standard library và Bash** trong **một thư mục tạm**. Không gọi Internet, không sửa YAML của bài học, không cần Docker hay Kubernetes. Tất cả identifiers và thời gian đều **giả lập**, giúp người học kiểm chứng có thể lặp lại:

1. Exception hợp lệ chỉ cho phép đúng **policy/finding + workload/image digest + environment + window**.
2. Expired, wildcard scope, missing approval, self-approval, thiếu controls hoặc thiếu ticket → **DENY**.
3. Image digest đã đổi → exception cũ **không** được áp dụng.
4. Khi hết hạn, evaluator **fail closed** thay vì tự gia hạn.
5. Các policy khác ngoài phạm vi ngoại lệ vẫn phải kiểm độc lập.

**Lưu ý:** Lab xác minh logic của bộ lọc **giả lập**. Nó **không** xác minh risk authority là người thật, evidence link có dữ liệu hợp lệ, chữ ký image thật hay enforcement của admission controller. Production cần identity provider, signed approvals, actual policy engine, advisory/source checks và integration tests.

### 11.2. Tạo thư mục test và bản ghi ngoại lệ giả

~~~bash
set -eu
LAB_A="$(mktemp -d)"
chmod 700 "$LAB_A"
cd "$LAB_A"

cat > exception.json <<'JSON'
{
  "id": "EXC-DEMO-004",
  "requester": "team-payments",
  "businessOwner": "payments-product-owner",
  "technicalOwner": "payments-service-owner",
  "securityReviewer": "security-reviewer-A",
  "riskApprover": "risk-authority-B",
  "state": "approved",
  "createdAt": "2027-02-01T09:00:00Z",
  "notBefore": "2027-02-01T10:00:00Z",
  "expiresAt": "2027-02-07T10:00:00Z",
  "ticket": "SEC-DEMO-404",
  "rationale": "Synthetic vendor fix pending, staging only",
  "residualRiskAcceptedBy": "risk-authority-B",
  "scope": {
    "environment": "staging",
    "cluster": "lab-cluster",
    "namespace": "payments-staging",
    "workload": "payments-api",
    "serviceAccount": "payments-runtime",
    "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
    "policyId": "image-vulnerability-gate",
    "findingId": "DEMO-CVE-ONLY"
  },
  "controls": [
    {
      "id": "CTL-EGRESS",
      "type": "preventive",
      "owner": "platform",
      "evidence": "EV-POLICY-TEST-1"
    },
    {
      "id": "CTL-MONITOR",
      "type": "detective",
      "owner": "secops",
      "evidence": "EV-ALERT-TEST-2"
    },
    {
      "id": "CTL-ROLLBACK",
      "type": "corrective",
      "owner": "sre",
      "evidence": "EV-RECOVERY-TEST-3"
    }
  ],
  "approvals": [
    {"actor": "security-reviewer-A", "decision": "approve"},
    {"actor": "risk-authority-B", "decision": "accept-residual-risk"}
  ]
}
JSON

cat > observed.json <<'JSON'
{
  "environment": "staging",
  "cluster": "lab-cluster",
  "namespace": "payments-staging",
  "workload": "payments-api",
  "serviceAccount": "payments-runtime",
  "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
  "policyId": "image-vulnerability-gate",
  "findingId": "DEMO-CVE-ONLY"
}
JSON

python3 -m json.tool exception.json > /dev/null
python3 -m json.tool observed.json > /dev/null
~~~

**Kỳ vọng:** Cả hai JSON hợp lệ, không chứa token hoặc credential; trường **sha256:DEMO_DIGEST_NOT_REAL** cố ý **không phải OCI digest thật**, chỉ là chuỗi để so sánh chính xác. Trong production phải xác minh digest 64 ký tự hex và subject signature/provenance.

### 11.3. Viết policy evaluator demo có TTL và phân quyền

~~~bash
cat > evaluate.py <<'PY'
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

FIELDS = (
    "environment", "cluster", "namespace", "workload",
    "serviceAccount", "imageDigest", "policyId", "findingId"
)
REQUIRED_CONTROL_TYPES = {"preventive", "detective", "corrective"}
MAX_TTL = timedelta(days=7)  # Lab policy only; not a universal SLA.

def utc_date(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("UTC RFC3339 Z timestamp required")
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.utcoffset() != timedelta(0):
        raise ValueError("UTC required")
    return date.astimezone(timezone.utc)

def evaluate(record, observed, now_text):
    failures = []
    try:
        now = utc_date(now_text)
        created = utc_date(record["createdAt"])
        begin = utc_date(record["notBefore"])
        end = utc_date(record["expiresAt"])
    except (ValueError, KeyError, TypeError) as exc:
        return ["time format invalid: " + str(exc)]

    if not (created <= begin < end):
        failures.append("invalid lifecycle timestamp ordering")
    if end - begin > MAX_TTL:
        failures.append("TTL exceeds demo policy")
    if not (begin <= now < end):
        failures.append("not active at evaluation time")
    if record.get("state") != "approved":
        failures.append("state not approved")
    if not record.get("ticket") or not record.get("rationale"):
        failures.append("missing ticket or rationale")

    requester = record.get("requester")
    security = record.get("securityReviewer")
    risk = record.get("riskApprover")
    if not all((requester, security, risk)):
        failures.append("missing identity/approver")
    if len({requester, security, risk}) != 3:
        failures.append("separation of duties violated")
    if record.get("residualRiskAcceptedBy") != risk:
        failures.append("residual risk authority mismatch")

    approvals = record.get("approvals", [])
    granted = {
        (a.get("actor"), a.get("decision"))
        for a in approvals if isinstance(a, dict)
    }
    required_approvals = {
        (security, "approve"),
        (risk, "accept-residual-risk")
    }
    if not required_approvals.issubset(granted):
        failures.append("independent approvals missing")

    scope = record.get("scope", {})
    for name in FIELDS:
        expected = scope.get(name)
        actual = observed.get(name)
        if not isinstance(expected, str) or not expected.strip():
            failures.append("scope missing: " + name)
        elif "*" in expected or expected != actual:
            failures.append("scope mismatch/wildcard: " + name)

    controls = record.get("controls", [])
    actual_types = set()
    for control in controls:
        if not isinstance(control, dict):
            failures.append("invalid control record")
            continue
        if not all(control.get(k) for k in ("id", "type", "owner", "evidence")):
            failures.append("control lacks owner or evidence")
        actual_types.add(control.get("type"))
    if not REQUIRED_CONTROL_TYPES.issubset(actual_types):
        failures.append("missing preventive/detective/corrective control")

    return failures

if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(
            "usage: python3 evaluate.py exception.json observed.json UTC-Z"
        )
    exception = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    observed = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    problems = evaluate(exception, observed, sys.argv[3])
    if problems:
        print("VERDICT=DENY")
        for p in problems:
            print("REASON", p)
        raise SystemExit(2)
    print("VERDICT=ALLOW_THIS_FINDING_ONLY")
PY

python3 evaluate.py exception.json observed.json 2027-02-03T00:00:00Z
~~~

**Kỳ vọng:** **VERDICT=ALLOW_THIS_FINDING_ONLY** với đúng fake record và fake observed scope tại mốc **2027-02-03T00:00:00Z**. Bộ kiểm dùng thời gian tiêm vào (**injected now**) để tái hiện kết quả; không phụ thuộc giờ laptop, timezone hoặc hôm nay.

**Giới hạn:** Trường evidence ID có giá trị văn bản **không tự chứng minh control đã chạy**. Evaluation này chỉ là **structural/scope/time gate**; không triển khai permission bypass. Kết luận cho phép là **giả lập trên một finding**, không bao gồm mọi policy khác của hệ thống.

### 11.4. Nhận diện những kiểm tra production còn thiếu

| Lab evaluator đã kiểm | Production vẫn phải xác minh |
| --- | --- |
| Các trường scope khớp chuỗi | Identity chống spoofing, owner mapping, image digest & signature thật |
| created/notBefore/expiry có thứ tự | Đồng hồ tin cậy của server, replay protection, expiry reconciliation |
| Reviewer khác requester | SSO roles, workflow approvals, signed audit và delegation |
| Có control preventive/detective/corrective | CNI/PSA/RBAC enforcement thật, agent coverage và tested on-call |
| Ticket và lý do không rỗng | Link đến ticket thật, owner/urgency, fix milestone, evidence attachment |
| PolicyId/findingId exact match | Vendor advisory + PURL/CVE/arch/build identity và scanner freshness |
| State=approved | Độc lập phê duyệt risk theo loại/mức độ rủi ro |
| Có TTL tối đa 7 ngày | SLA theo rủi ro của từng tổ chức, anti-auto-renew, expiry alert |

Không nâng **lab evaluator** thành production admission plugin chỉ vì script chạy PASS. Cần schema validation, negative tests, authenticated sources, log monitoring và security review.

## 12. Lab B — Negative/regression tests cho scope, expiry và approvers

Lab tiếp tục sử dụng **LAB_A** của mục 11 và script **evaluate.py**. Mọi thay đổi chỉ trên dữ liệu JSON giả trong thư mục test; không áp dụng policy thật.

### 12.1. Script tạo từng trường hợp vi phạm

~~~bash
cat > negative_tests.py <<'PY'
import copy
import json
from pathlib import Path
from evaluate import evaluate

record = json.loads(Path("exception.json").read_text(encoding="utf-8"))
observed = json.loads(Path("observed.json").read_text(encoding="utf-8"))
NOW = "2027-02-03T00:00:00Z"

assert evaluate(record, observed, NOW) == [], "fixture should start valid"

def verify_denied(name, mutation):
    test_record = copy.deepcopy(record)
    test_observed = copy.deepcopy(observed)
    mutation(test_record, test_observed)
    reasons = evaluate(test_record, test_observed, NOW)
    if not reasons:
        raise AssertionError(name + " was incorrectly allowed")
    print("PASS_DENIED", name, "reasons=" + "; ".join(reasons))

verify_denied(
    "expired",
    lambda r, o: r.update(expiresAt="2027-02-02T00:00:00Z")
)
verify_denied(
    "wildcard_namespace",
    lambda r, o: r["scope"].update(namespace="*")
)
verify_denied(
    "image_digest_drift",
    lambda r, o: o.update(imageDigest="sha256:ANOTHER_DEMO_DIGEST")
)
verify_denied(
    "wrong_policy",
    lambda r, o: o.update(policyId="pod-security-gate")
)
verify_denied(
    "missing_approvals",
    lambda r, o: r.update(approvals=[])
)
verify_denied(
    "self_approval",
    lambda r, o: r.update(securityReviewer="team-payments")
)
verify_denied(
    "no_remediation_ticket",
    lambda r, o: r.update(ticket="")
)
verify_denied(
    "missing_prevention",
    lambda r, o: r.update(
        controls=[c for c in r["controls"] if c["type"] != "preventive"]
    )
)
verify_denied(
    "expired_or_overlong_ttl",
    lambda r, o: r.update(expiresAt="2027-02-20T00:00:00Z")
)
verify_denied(
    "invalid_time_zone",
    lambda r, o: r.update(expiresAt="2027-02-07T10:00:00+07:00")
)
print("PASS: 10 synthetic negative cases were denied")
PY

python3 negative_tests.py
~~~

**Kỳ vọng:** Mười dòng **PASS_DENIED** và tổng kết **PASS: 10 synthetic negative cases were denied**. Case **expired_or_overlong_ttl** thất bại vì TTL hơn 7 ngày; không bắt buộc đã quá thời điểm hiện tại. Case **invalid_time_zone** bị từ chối vì lab yêu cầu ISO UTC Z, không vì UTC+07 sai tuyệt đối — production có thể normalize offset-aware timestamps trước khi lưu chuẩn.

### 12.2. Test ranh giới thời điểm hết hạn

~~~bash
# Mốc ngay trước expiry vẫn còn active.
python3 evaluate.py exception.json observed.json 2027-02-07T09:59:59Z

# Đến đúng expiresAt phải DENY.
if python3 evaluate.py exception.json observed.json 2027-02-07T10:00:00Z; then
  echo "FAIL: exception remained active at expiry"
  exit 1
else
  echo "PASS: expired exception rejected at exact boundary"
fi
~~~

**Kỳ vọng:** Lệnh đầu allow, lệnh thứ hai **VERDICT=DENY**. Bộ evaluator chỉ trả quyết định; không xóa Pod đang chạy hay tự gỡ policy engine native. Production phải có **reconciliation controller/sweeper** để xử lý ngoại lệ hết hạn, có drift detection và audit.

### 12.3. Điều kiện cần ghi khi một test FAIL

- Wrong schema hoặc JSON thiếu field: **INVALID_REQUEST**, không tự cho phép.
- Time format sai, clock mismatch: **INCONCLUSIVE_TIME_SOURCE** hoặc DENY theo fail-closed policy.
- Control evidence mất hoặc CNI/agent không chạy: **CONTROL_FAILURE → REVOKE/HOLD**.
- Scope không khớp image/namespace/workload: **DENY**, không auto mở wildcard.
- Không có approval phù hợp: **NEED_APPROVAL**, không tự lấy role của requester.
- Test đánh dấu DENY nhưng production đang cho deploy: **ENFORCEMENT_GAP**, escalated security review.

### 12.4. Cleanup

~~~bash
printf 'Review synthetic exception lab folder: %s\n' "$LAB_A"
~~~

Chỉ xóa đúng **thư mục tạm riêng** khi đã kiểm owner/path; không dùng lệnh xóa recursive với biến không được kiểm hoặc kho exception/incident evidence thật.


## 13. Lab C — Kiểm soát CI: ngoại lệ một CVE không bỏ qua signature hoặc Pod Security

### 13.1. Mục tiêu và tiền đề

Một lỗi governance phổ biến là CI viết điều kiện:

~~~text
if exception_approved:
    allow_release()
~~~

Câu này biến ngoại lệ **một finding cụ thể** thành cổng bỏ qua **mọi security checks**. Lab xây quyết định đúng hơn: trước tiên chạy **các policy độc lập**, sau đó áp exception chỉ lên đúng **policyId/findingId** đã phê duyệt. Mọi khác biệt scope hoặc expiry vẫn chặn.

Lab tiếp tục thư mục **LAB_A** của mục 11–12, dùng **evaluate.py** đã tạo. Không gọi registry, cosign, Kubernetes API hay quyền host. Các Boolean về signature/Pod Security trong JSON **chỉ là dữ liệu giả lập**, không phải chữ ký thật.

### 13.2. Tạo release fixture

~~~bash
cat > release.json <<'JSON'
{
  "environment": "staging",
  "cluster": "lab-cluster",
  "namespace": "payments-staging",
  "workload": "payments-api",
  "serviceAccount": "payments-runtime",
  "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
  "checks": {
    "signatureVerified": true,
    "provenanceVerified": true,
    "restrictedPodSecurity": true,
    "noHostPath": true,
    "noPrivileged": true
  },
  "violations": [
    {
      "policyId": "image-vulnerability-gate",
      "findingId": "DEMO-CVE-ONLY"
    }
  ]
}
JSON
~~~

**Dự kiến:** Release fixture giả có các independent checks = true và một vulnerability finding đúng scope ngoại lệ.

### 13.3. Viết release gate không dùng bypass toàn cục

~~~bash
cat > release_gate.py <<'PY'
import json
import sys
from pathlib import Path
from evaluate import evaluate

if len(sys.argv) != 4:
    raise SystemExit(
        "usage: python3 release_gate.py exception.json release.json UTC-Z"
    )

exception = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
release = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
now = sys.argv[3]
required_checks = (
    "signatureVerified",
    "provenanceVerified",
    "restrictedPodSecurity",
    "noHostPath",
    "noPrivileged"
)

problems = [
    "independent check failed: " + name
    for name in required_checks
    if release.get("checks", {}).get(name) is not True
]

identity_fields = (
    "environment", "cluster", "namespace", "workload",
    "serviceAccount", "imageDigest"
)
for violation in release.get("violations", []):
    observed = {name: release.get(name) for name in identity_fields}
    observed["policyId"] = violation.get("policyId")
    observed["findingId"] = violation.get("findingId")
    issues = evaluate(exception, observed, now)
    if issues:
        problems.append(
            "uncovered violation " + str(observed["policyId"]) +
            "/" + str(observed["findingId"]) + ": " +
            "; ".join(issues)
        )
    else:
        print(
            "DEMO_SCOPE_ONLY_ALLOW:",
            observed["policyId"], observed["findingId"]
        )

if problems:
    print("RELEASE=BLOCK")
    for problem in problems:
        print("REASON", problem)
    raise SystemExit(2)

print("RELEASE=DEMO_GATE_PASS")
PY

python3 release_gate.py exception.json release.json 2027-02-03T00:00:00Z
~~~

**Kỳ vọng:** **RELEASE=DEMO_GATE_PASS**. Script giữ các independent checks bắt buộc và dùng exception đúng finding. **Không xem đây là production approval**: chữ ký/provenance chỉ là Boolean do fixture khai báo; CI thật phải xác minh cryptographic attestations và authoritative scanner/admission data, không tin input từ repo tự quản.

### 13.4. Negative tests: signature fail, privileged và CVE khác

~~~bash
python3 - <<'PY'
import copy
import json
from pathlib import Path

source = json.loads(Path("release.json").read_text(encoding="utf-8"))

cases = {}

unsigned = copy.deepcopy(source)
unsigned["checks"]["signatureVerified"] = False
cases["unsigned"] = unsigned

privileged = copy.deepcopy(source)
privileged["checks"]["noPrivileged"] = False
cases["privileged"] = privileged

other_finding = copy.deepcopy(source)
other_finding["violations"].append({
    "policyId": "image-vulnerability-gate",
    "findingId": "DEMO-CVE-NEW"
})
cases["other-finding"] = other_finding

production = copy.deepcopy(source)
production["environment"] = "production"
cases["production"] = production

different_image = copy.deepcopy(source)
different_image["imageDigest"] = "sha256:NEW_DEMO_DIGEST"
cases["digest-drift"] = different_image

for name, data in cases.items():
    Path("release-" + name + ".json").write_text(
        json.dumps(data, indent=2) + "\n",
        encoding="utf-8"
    )
PY

for name in unsigned privileged other-finding production digest-drift; do
  if python3 release_gate.py exception.json "release-$name.json" \
       2027-02-03T00:00:00Z; then
    echo "FAIL: forbidden release passed: $name"
    exit 1
  else
    echo "PASS_BLOCKED: $name"
  fi
done
~~~

**Kỳ vọng:** Cả năm tình huống **PASS_BLOCKED**. Việc thay signature, privileged posture, CVE ID mới, environment khác hoặc digest drift không được ngoại lệ gốc che giấu.

### 13.5. Kết quả chính xác phải tuyên bố

| Kiểm thử | Kết quả mong đợi | Không được suy |
| --- | --- | --- |
| Active exception đúng CVE/digest/staging | Demo release pass | Kubernetes đã admit Pod thật |
| Image không được ký | Block | Demo đã verify signature crypto |
| Privileged posture khác baseline | Block | PSA enforcement trên cluster đã được thử |
| CVE mới khác findingId | Block | Ngoại lệ cũ tự mở rộng cho dependencies mới |
| Production thay staging | Block | Owner có quyền mở production bằng cách sửa JSON |
| Digest thay | Block | Registry tag mới vẫn là artifact cũ |

**Bài học:** Một exception không sửa trạng thái các kiểm soát khác. Policy engine thật nên có **tests allow đúng một trường hợp, deny phần còn lại**, immutable scope, verified source identities, authoritative approver claims và CI audit.

## 14. Lab D — Kubernetes Restricted: policy đúng thì cho, hostPath bị từ chối

### 14.1. Điều kiện và giới hạn

Lab này kiểm soát Pod Security Admission bằng **namespace test** và hai loại manifest: Pod an toàn có thể chạy, Pod chứa **hostPath giả** chỉ gửi **server-side dry-run** để bảo đảm admission từ chối. Không có Pod nguy hiểm nào được apply.

Yêu cầu:

1. Kubernetes cluster **test/staging** mà người học được phép tạo và xóa namespace riêng.
2. Kubernetes version và cluster configuration có **Pod Security Admission enforcement** thực sự.
3. Namespace **gov-exception-lab-004** chưa tồn tại. Nếu đã do người khác sở hữu, dừng hoặc chọn tên khác và sửa nhất quán mọi manifest.
4. Quyền tạo Pod, get/describe/logs/exec trong namespace do người học tạo; không cần cluster-admin/host root.
5. Image **busybox:1.36** đã được team cho phép dùng cho demo; production phải pin và verify digest.
6. Không chạy trên node production, không mount credentials, hostPath, Docker/CRI socket và không đổi cluster-level PSA exemptions.

### 14.2. Namespace chỉ phục vụ bài lab và nhãn Restricted

~~~bash
kubectl config current-context
kubectl cluster-info

# Nếu namespace tồn tại, KHÔNG dùng hoặc xóa resource của người khác.
kubectl get namespace gov-exception-lab-004 --ignore-not-found

# Chỉ thực hiện trên cluster test được phê duyệt.
kubectl create namespace gov-exception-lab-004

kubectl label namespace gov-exception-lab-004 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace gov-exception-lab-004 --show-labels
~~~

**Kỳ vọng:** Namespace lab có label enforce=restricted. Đây là **cấu hình policy của một namespace mới**, không phải ngoại lệ. Nếu cluster có PSA exemptions đặc biệt hoặc admission không active, negative test có thể không bị chặn; đánh dấu **PSA_ENFORCEMENT_UNVERIFIED** và dừng trước khi apply bất cứ Pod nghi vấn nào.

### 14.3. Positive test: Pod an toàn đáp ứng Restricted

Lưu dưới tên **safe-pod-004.yaml** bên ngoài repository tài liệu:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: governance-safe-004
  namespace: gov-exception-lab-004
  labels:
    purpose: governance-policy-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "180"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

~~~bash
kubectl apply --dry-run=server -f safe-pod-004.yaml

kubectl apply -f safe-pod-004.yaml

kubectl -n gov-exception-lab-004 wait \
  --for=condition=Ready pod/governance-safe-004 --timeout=120s

kubectl -n gov-exception-lab-004 get pod governance-safe-004 -o wide
~~~

**Kỳ vọng:** API chấp nhận manifest và Pod Ready nếu node/image phù hợp. Có thể Pod **Completed** nếu container sleep hết 180 giây trước khi kiểm; điều đó phản ánh thời gian lab, không phải chính sách deny. Nếu cluster không chạy image hoặc PSA có controls bổ sung, ghi rõ failure nguyên nhân, không bật privileged để ép PASS.

### 14.4. Xác minh effective posture trong Pod an toàn

~~~bash
kubectl -n gov-exception-lab-004 exec governance-safe-004 -c app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    if touch /etc/should-be-readonly-004 2>/dev/null; then
      echo "FAIL: rootfs unexpectedly writable"
      exit 1
    fi
    echo "PASS: non-root, no token/socket, read-only rootfs"
  '
~~~

**Kỳ vọng:** PASS. **kubectl exec** tạo process mới trong Pod, chấp nhận được ở namespace test; trong incident thật phải ghi nó là hành động responder, không là bằng chứng không xâm lấn.

### 14.5. Negative test: đề xuất hostPath giả, chỉ dry-run

Lưu dưới tên **denied-hostpath-004.yaml**. HostPath trỏ tới đường **giả không nhạy cảm** và chỉ được gửi API server để kiểm admission; **KHÔNG apply thật**.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: governance-denied-004
  namespace: gov-exception-lab-004
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: forbidden-host
          mountPath: /demo-host
          readOnly: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: forbidden-host
      hostPath:
        path: /tmp/GOV_DEMO_DO_NOT_CREATE_004
        type: Directory
~~~

~~~bash
# Chỉ dry-run: không tạo Pod hoặc mount hostPath thật.
if ERROR="$(kubectl apply --dry-run=server \
  -f denied-hostpath-004.yaml 2>&1)"; then
  echo "FAIL: Restricted policy unexpectedly accepted hostPath"
  exit 1
else
  printf '%s\n' "$ERROR"
  case "$ERROR" in
    *"violates PodSecurity"*|*"hostPath volumes"*|*"hostPath"*)
      echo "PASS: unsafe hostPath request denied by admission"
      ;;
    *)
      echo "INCONCLUSIVE: denied for a different reason"
      exit 2
      ;;
  esac
fi
~~~

**Kỳ vọng:** Admission từ chối vì Pod Security **Restricted** không cho hostPath. Nếu API request lỗi vì YAML invalid, auth hay network, kết quả là **INCONCLUSIVE**, không phải PASS. Nếu Pod bị chấp nhận trong dry-run do PSA disabled/exemption, **không chạy apply thật**; yêu cầu platform xem lại cluster policy.

### 14.6. Không được dùng ngoại lệ để nới cả namespace

**Quan trọng:** Không hạ namespace label **enforce=privileged** hoặc tắt PSA để làm negative test thành công. Nhu cầu host access thực của một platform agent phải có **môi trường và thẩm quyền riêng**, design review, audited admission policy và hạn chế node pool.

**PSA label** thể hiện chế độ enforce/audit/warn trên namespace, không phải engine tự động đọc record **EXC-DEMO-004** của Lab A. Hai bài test này cố ý **tách logic exception workflow** khỏi **Kubernetes enforcement thực**, để tránh khẳng định một JSON file có thể bypass cluster admission.

### 14.7. Cleanup trong phạm vi một namespace

~~~bash
kubectl -n gov-exception-lab-004 get pods

# Chỉ khi namespace thuộc riêng lab và không chứa resource người khác.
kubectl delete namespace gov-exception-lab-004
~~~

**Kỳ vọng:** Không có **governance-denied-004** được tạo từ dry-run. Cleanup chỉ xóa **gov-exception-lab-004** sau khi đã lưu bằng chứng cần thiết. Không xóa cluster-wide admission configurations, không thay policy của team khác.

### 14.8. Các bằng chứng cần lưu

| Evidence | Kỳ vọng | Không thể tự kết luận |
| --- | --- | --- |
| Namespace PSA labels | Restricted đã được yêu cầu | Mọi Pod trong cluster đều bị enforce |
| Safe Pod dry-run | API chấp nhận manifest hợp lệ | Runtime không có vulnerability |
| Safe Pod effective UID/FS/socket checks | Config test tương ứng | Toàn bộ quyền/volumes trong cluster an toàn |
| Unsafe hostPath dry-run | Admission bị từ chối đúng lý do | Exception engine hoạt động; chưa hề tạo exception |
| Pod events/status | Pod lab có identity/node và lifecycle | Legacy Pod/host runtime đã được remediated |
| Cleanup | Không còn lab Pod | Policy drift ở namespace khác tự biến mất |


## 15. Tự động hóa expiry, renewal và drift reconciliation

### 15.1. Ngoại lệ phải có “hạn dùng” kỹ thuật, không chỉ hạn trên ticket

Ghi expiresAt vào ticket giúp người kiểm toán biết cam kết nhưng **không tự làm CI/admission từ chối** khi hết hạn. Với hệ thống đủ trưởng thành, cần cơ chế:

1. **Source of truth:** Governance record có version/ID, scope, approved state, notBefore/expiresAt và approval evidence.
2. **Policy translation:** Chuyển record sang cấu hình native cho CI/registry/admission mà engine thực sự hỗ trợ.
3. **Time-aware evaluation:** Server kiểm thời gian chuẩn UTC và signed source identities; hết hạn thì deny requests mới.
4. **Periodic reconciliation:** Job/controller rà policies đang active, phát hiện ticket expired/missing owner/scope broaden.
5. **Runtime verification:** Inventory những Pods/containers còn chạy với old digest/relaxed config; admission denial trên create không tự xóa Pods cũ.
6. **Notification/escalation:** Báo owner trước hạn; khi hết hạn, chặn phát hành mới và tạo remediation incident nếu workload vẫn không tuân thủ.
7. **Revoke:** Xóa/deactivate đúng native exception, giữ audit trail và xác nhận ordinary policy đã enforce.
8. **Renew:** Request mới hoặc version mới, phê duyệt độc lập, review controls và expiry mới; không âm thầm tăng thời hạn.

### 15.2. State machine được phép

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> UnderReview
    UnderReview --> Rejected
    UnderReview --> Approved
    Approved --> Active
    Active --> Revoked
    Active --> Expired
    Active --> RemediationVerified
    Expired --> UnderReview: new request/version
    Revoked --> UnderReview: new request/version
    RemediationVerified --> Closed
    Expired --> Closed: no residual exposure
    Rejected --> [*]
    Closed --> [*]
~~~

Những transitions phải tạo **audit event có actor/time/reason**. Ví dụ một Active exception không nên quay về Active từ Expired chỉ bằng sửa timestamp trong file đã ký. Mỗi renewal có **mã request/version độc lập** và reference tới decision trước.

### 15.3. Thiết kế anti-drift

| Drift | Detection source | Action |
| --- | --- | --- |
| Workload đổi image digest | GitOps/registry + Pod containerStatuses.imageID | Reevaluate; exception cũ không khớp |
| Namespace/workload chuyển production | Admission and environment inventory | DENY/NEED_NEW_APPROVAL |
| ServiceAccount RBAC mở rộng | RBAC audit, policy-as-code | Escalate residual risk |
| NetworkPolicy được xóa | Kubernetes audit/CNI flow checks | CONTROL_FAILURE → REVOKE/HOLD |
| Runtime agent mất coverage | Collector readiness/dropped events | Escalate, không coi monitoring active |
| Policy rule ID/schema đổi | Policy version diff/CI tests | Reapprove mapping, không wildcard |
| expiresAt đã qua | UTC source + reconciliation | Revoke, block new deploys, audit live Pods |
| Có exploit intelligence mới | Advisory/security operations | Reassessment/urgent remediation |
| Reviewer bị thu hồi quyền | Identity provider + approval audit | Review delegated authority, không tự accept |
| Finding đã được sửa trong new digest | SBOM/advisory verification | Close exception sau rollout kiểm đủ replicas |

**Các trường drift này mang tính ví dụ.** Dùng authoritative source phù hợp; audit record phải có **từ thời điểm nào** control mất, không chỉ trạng thái hiện tại.

### 15.4. Những quy tắc không nên làm

- Không dùng client local clock làm nguồn quyết định duy nhất.
- Không cho exception **state=approved** vượt qua expiresAt vì workflow thiếu cron.
- Không tự động gia hạn vì workflow owner bận hoặc ticket chưa đóng.
- Không giả định Pod đã chạy bị admission controller tắt ngay lập tức.
- Không tắt policy engine khi job reconciler lỗi; có alert về **EXCEPTION_ENFORCEMENT_DEGRADED** và phương án fail behavior rõ.
- Không xóa history phê duyệt khi exception đóng; audit/retention theo quy định nội bộ.

## 16. Theo dõi ngoại lệ đang tồn tại: dashboard và bằng chứng vận hành

### 16.1. Các chỉ số có giá trị

| Metric | Cách hiểu | Lưu ý |
| --- | --- | --- |
| **Active exceptions by severity/environment** | Tồn đọng theo khu vực risk | Không gộp staging và production |
| **Age và remaining TTL** | Ngoại lệ lâu, gần hết hạn | Có owner/escalation thresholds |
| **Renewal count per risk** | Dấu nợ kỹ thuật chưa được sửa | Lặp renewal có thể cần policy redesign |
| **Exceptions without verified controls** | Controls chỉ ở giấy tờ hoặc mất hiệu lực | BLOCK/ESCALATE trước khi có exposure |
| **Outstanding fix-available CVEs** | Khắc phục đã có patch mà vẫn waiver | Ưu tiên reduction, không làm biến mất finding |
| **Scope breadth** | Số namespaces/digests/policies được bypass | Wildcards/cross-cluster phải cảnh báo |
| **Approval completeness** | Reviewer/risk owner/SoD xác minh được | Không lấy comment chat làm chữ ký đủ thẩm quyền |
| **Post-expiry residual Pods** | Pods cũ còn cấu hình lệch | Cần remediated rollout/canary |
| **Compensating control drift** | NetworkPolicy/agent/RBAC/security contexts đổi | Có action phản ứng |
| **Exception-linked security events** | Runtime alerts/IR liên quan waiver | Trigger reevaluate ngay |
| **Time to remediate** | Finding → verified compliant digest running | Không tính ticket resolved khi Pods chưa được cập nhật |

Không có tỷ lệ ngoại lệ “đẹp” cho mọi tổ chức; **mục tiêu là rủi ro giảm và ngoại lệ được kết thúc đúng hạn**, không phải tối ưu số lượng bằng cách giấu evidence.

### 16.2. Audit event tối thiểu

~~~json
{
  "eventType": "SECURITY_EXCEPTION_DECISION",
  "exceptionId": "EXC-DEMO-004",
  "recordVersion": "v3-demo",
  "occurredAt": "2027-02-01T09:45:00Z",
  "actor": "risk-authority-B",
  "decision": "ACCEPT_RESIDUAL_RISK",
  "environment": "staging",
  "policyId": "image-vulnerability-gate",
  "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
  "effectiveFrom": "2027-02-01T10:00:00Z",
  "expiresAt": "2027-02-07T10:00:00Z",
  "controlEvidenceIds": [
    "EV-POLICY-TEST-1",
    "EV-ALERT-TEST-2",
    "EV-RECOVERY-TEST-3"
  ],
  "ticket": "SEC-DEMO-404",
  "source": "synthetic"
}
~~~

**JSON chỉ là ví dụ dữ liệu giả.** Trong môi trường thật, log event cần authn identity, audit integrity, traceable change request, protected storage, retention và redaction. Không ghi raw JWT, kubeconfig, registry token, private key hoặc API responses chứa Secret.

### 16.3. Kết nối với vulnerability và release management

Một ngoại lệ về CVE gắn package PURL/distro, image digest, scanner DB/advisory version và fix plan. Khi CI rebuild image:

- Nếu CVE đã fixed: kiểm SBOM/vendor version, rollback risk, rollout actual imageIDs rồi close.
- Nếu artifact thay đổi mà vẫn affected: **không tự thừa kế** ngoại lệ; re-triage.
- Nếu scanner DB phát hiện vulnerability mới: mở finding mới, không tự thêm vào waiver.
- Nếu package bị remove thật: xác minh SBOM/runtime binary đầy đủ, không dựa duy nhất vào finding count giảm.
- Nếu new exploit xuất hiện: rút ngắn thời hạn, giảm exposure, có thể revoke/IR.

## 17. Tích hợp ngoại lệ với incident response và break-glass

### 17.1. Ngoại lệ không bảo đảm an toàn

Một workload đã được phê duyệt ngoại lệ vẫn có thể bị compromise hoặc gây ảnh hưởng cross-tenant. Cần xác định trước:

- Dấu hiệu **active exploitation**, credential exposure, Docker socket access hoặc host-level escalation.
- Tín hiệu mà **SecOps/SRE on-call** nhận được; playbook dừng workload và isolate network.
- Điều kiện rollback/rotation/reprovision node theo blast radius.
- Đường thu evidence: Pod UID, container ID, immutable digest, current admission/policy, runtime process/network events, API audit.
- Người có quyền **revoke ngoại lệ ngay** mà không cần đợi chu kỳ review định kỳ.

### 17.2. Break-glass khác exception thường kỳ

Break-glass dành cho sự cố khẩn cấp, có thể kích hoạt workflow hạn quyền tạm thời; thiết kế tốt cần:

1. **Predefined emergency roles** và scope nhỏ nhất khả thi.
2. **Strong authentication** và time-box ngắn, MFA/2-person review nếu có thể.
3. **Action logging** và session audit trong kho được bảo vệ.
4. **Pre-approved playbook** với điều kiện kích hoạt, on-call và command allowlist theo hệ thống.
5. **Immediate revoke** và hậu kiểm độc lập.
6. **Post-incident review**, cải thiện quy trình để không biến break-glass thành đường vận hành thường xuyên.

Nếu cluster có PSA exemptions cho usernames hoặc namespace, một break-glass action có thể mang blast radius rất rộng: phải hiểu đúng engine behavior/version, không tự thử làm trên shared production cluster. **Không** dùng break-glass làm lý do tắt toàn bộ image verification/monitoring vô thời hạn.

### 17.3. Truy vết case có sự cố khi exception active

Ví dụ: một staging Pod đang được miễn đúng **DEMO-CVE-ONLY** trong 6 ngày, nhưng runtime alert cho thấy process lạ đọc projected token và egress khác baseline.

Quyết định đúng:

- **Không viện dẫn approval cũ** để bỏ qua runtime alert; điều kiện rủi ro đã thay.
- Xác định Pod UID/container ID/image digest, SA RBAC, network flows, process lineage và time window.
- Nếu nghi credential compromise, containment và revoke/rotate theo IR policy; không yêu cầu xem raw Secret value.
- Đánh giá control **CTL-EGRESS** và **CTL-RUNTIME-DETECT** còn hoạt động không. Nếu fail, revoke exception.
- Ghi event, risk decision thay đổi, người xử lý, timestamps và mọi evidence bị mất do Pod restart.
- Chỉ re-enable release sau khi kiểm lại controls, app fixes, signed artifact và negative tests.

Một exception cho CVE không cho phép tạo Pod privileged, lộ credentials hoặc bỏ image signatures khi không có approval riêng.

## 18. Runbook: ngoại lệ hết hạn nhưng workload vẫn chạy

**Tình huống:** Exception có expiresAt lúc 10:00 UTC; controller ghi record **Expired**, nhưng các Pods tạo trước hạn vẫn chạy image cũ và dashboard bảo mật báo còn một CVE fix-available hoặc mount trái policy.

### 18.1. Phân định hai mặt phẳng

- **Admission plane:** Kubernetes API/CI phải từ chối **request mới** mà không còn ngoại lệ hợp lệ.
- **Runtime plane:** Pods đã được admit thường **không bị admission tái đánh giá liên tục**; cần inventory/drift policy/rollout remediation.
- **Governance plane:** Ticket/risk authority quyết định có cô lập/rollout ngay hay có khả năng duy trì dịch vụ an toàn trong emergency window.

### 18.2. Các bước xử lý

1. Xác minh exception ID, policy version, notBefore/expiresAt, UTC clock và source of truth.
2. Kiểm native policy exception đã **deactivate/revoke** chưa; không suy từ ticket state.
3. Chạy **negative policy tests** ở môi trường test: new deployment cùng scope phải bị block khi exception expired, còn signed/compliant workload phải được admit.
4. Inventory Pods đang chạy theo **Pod UID, containerID, actual imageID, owner/namespace/node** và exposure; không chỉ dùng image tag.
5. Nếu CVE đã có fix: rebuild/publish signed digest, rollout canary và xác minh actual Pod imageIDs.
6. Nếu chưa có fix và production đang phơi nhiễm: escalate risk authority, xem compensating controls và phạm vi containment; không auto-renew record hết hạn.
7. Nếu controls fail hoặc active attack: **contain/IR ngay**, ưu tiên giảm thiệt hại theo playbook.
8. Sau remediation, kiểm policy trở lại deny ở trường hợp không tuân thủ, không còn bypass legacy và evidence được bảo toàn.
9. Close record với owner/signatures/timestamps, gửi audit report và ghi bài học.

### 18.3. Không làm khi chưa có phê duyệt

- Không xóa cả namespace hoặc mọi Pods để “dọn sạch exception” theo kiểu hàng loạt.
- Không đổi namespace label từ Restricted sang Privileged để giữ workload.
- Không sửa expiresAt trong native rule mà không qua workflow và audit.
- Không cho bypass CI artifact signature chỉ vì có break-glass ticket.
- Không thu thập raw Secrets/credentials vào báo cáo.
- Không gọi một bản image tag cũ là đã sửa nếu digest triển khai chưa xác minh.

### 18.4. Kết quả cần xác minh

| Kết quả | Bằng chứng |
| --- | --- |
| New noncompliant deployments bị chặn | Negative admission/CI test theo đúng policy |
| Compliant workload deploy được | Positive test không phụ thuộc exception |
| Old runtime drift được xử lý | Pod/Deployment imageID/SA/mount inventory |
| Controls vẫn có hiệu lực | CNI/PSA/RBAC/runtime sensor health tests |
| Không còn ngoại lệ active ngoài hạn | Reconciliation inventory và policy engine state |
| Audit hoàn chỉnh | Identity, approval, expiry/revoke timestamps, links |
| Residual risk rõ ràng | Risk register/IR case và owner |

## 19. Runbook: ngoại lệ quá rộng hoặc bị lạm dụng

**Tình huống:** Một platform engineer thấy exception tại policy engine có **selector wildcard cho namespace hoặc image**, trong khi record đã phê duyệt chỉ giới hạn một staging workload. Cùng thời gian có một image mới chưa ký được admit.

### 19.1. Xác nhận lỗi và containment

1. Xác minh **source record vs native policy object**, Git commit, who/when changed và effective scope.
2. Kiểm policy engine audit và actual admitted workloads; ưu tiên những Pods có unsigned image, privileged/hostPath, token quyền rộng hoặc endpoint bất thường.
3. Dừng rollout mới vào vùng có risk theo quy trình change/incident; không cần xóa ngay toàn bộ Pods.
4. Revoke/correct exception quá rộng bằng protected GitOps/change process, yêu cầu reviewer độc lập.
5. Chạy negative regression tests cho wildcard, wrong digest/policy, environment crossing và expiry.
6. Rà access/approval controls, merge protections và role permissions của người có thể sửa exemption.
7. Với suspicious new workloads, thực hiện incident triage và kiểm node/registry/cloud blast radius; rotate credentials nếu có bằng chứng có thể lộ.
8. Lưu evidence/audit và mở root cause task: template bug, label spoofing, incorrect match, wrong default, policy cache hay deployment drift.

### 19.2. Bốn nhóm root cause

| Nhóm | Ví dụ | Cách khắc phục |
| --- | --- | --- |
| **Policy schema/mapping** | Field selector thiếu namespace hoặc imageDigest | Schema validation + deny unknown fields |
| **Human governance** | Requester tự approve, merge không review | Segregation of duties + protected policy repo |
| **Operational lifecycle** | Sweeper không chạy, exception expired còn active | Controller health/TTL alerts, reconciliation tests |
| **Observability** | Admission logs thiếu Pod UID/rule ID | Central audit, metrics và change tracking |

**Audit cần giữ cả trạng thái lỗi**, không chỉ trạng thái sau khi sửa. Một hợp đồng exception có scope chính xác nhưng bị exporter chuyển thành wildcard ở engine là **policy enforcement incident**, không phải lỗi văn bản nhỏ.

## 20. Lab E — Chain of custody và thử phát hiện sửa đổi record ngoại lệ

### 20.1. Mục tiêu

Lab offline dùng các JSON giả từ **Lab A**. Kiểm SHA-256 để phát hiện nội dung một bản sao bị chỉnh sau khi lập manifest. Nó minh họa tính toàn vẹn của evidence **sau capture**, không chứng minh approver thật đã ký và không thay cryptographic signatures/immutable audit storage.

Yêu cầu Bash và sha256sum trên Linux/WSL. Không dùng credential thật hoặc kho policy công ty.

### 20.2. Tạo protected working copy của dữ liệu giả

~~~bash
set -eu

# Chỉ trong thư mục tạm LAB_A của các bài lab trên.
LAB_E="$(mktemp -d)"
chmod 700 "$LAB_E"

cp exception.json "$LAB_E/"
cp observed.json "$LAB_E/"
cp release.json "$LAB_E/"

(
  cd "$LAB_E"
  sha256sum exception.json observed.json release.json \
    > evidence.sha256
  sha256sum -c evidence.sha256
)
~~~

**Kỳ vọng:** Ba files đều OK. Bản ghi evidence phải đi kèm **thời điểm capture, nguồn, case ID, collector, tool version, access policy**, không chỉ một hash. Với hệ thống production, lưu file và checksum trong kho có quyền ghi hạn chế/retention bất biến, có audit transfers.

### 20.3. Negative test: thay một bản sao, không sửa bản gốc

~~~bash
TEST_COPY="$(mktemp -d)"
chmod 700 "$TEST_COPY"

cp "$LAB_E/exception.json" "$TEST_COPY/"
cp "$LAB_E/observed.json" "$TEST_COPY/"
cp "$LAB_E/release.json" "$TEST_COPY/"
cp "$LAB_E/evidence.sha256" "$TEST_COPY/"

printf '\n' >> "$TEST_COPY/exception.json"

(
  cd "$TEST_COPY"
  if sha256sum -c evidence.sha256 > /dev/null 2>&1; then
    echo "FAIL: tampered record unexpectedly passed integrity test"
    exit 1
  else
    echo "PASS: modified copy detected"
  fi
)

(
  cd "$LAB_E"
  sha256sum -c evidence.sha256
)
~~~

**Kỳ vọng:** Bản sao chỉnh sửa không khớp hash cũ, còn files trong LAB_E giữ nguyên và kiểm lại **OK**.

**Giới hạn:** Một attacker có quyền sửa luôn **evidence.sha256** có thể tạo manifest mới trông hợp lệ; do đó cần control truy cập, signed evidence, append-only/immutable log, server-side timestamps và custody history. Không gọi checksum manifest tự tạo là “digital signature”.

### 20.4. Checklist bằng chứng một quyết định ngoại lệ

~~~text
Exception ID + record version
Source of truth (policy repo/object ID) + hash/signature if available
Requester/business owner/technical owner
Security reviewer/risk authority + authentic approval audit
Policy ID, finding/component, workload/service account, namespace, digest
Created/approved/activated/expired/revoked timestamps in UTC
Risk assessment + residual risk/owner and rationale
Compensating controls with proof of enforcement and on-call owners
Remediation ticket, fix milestone, extension/review history
Negative/positive CI and admission tests
Observed runtime imageIDs/Pod UIDs/agent coverage
Renew/revoke/close decision and who performed each action
Retention, access control, redacted derivatives and custody records
~~~

### 20.5. Cleanup

~~~bash
printf 'Review synthetic exception evidence folder: %s\n' "$LAB_E"
printf 'Review mutated-copy folder: %s\n' "$TEST_COPY"
~~~

Sau khi xác minh hai đường là thư mục riêng của lab, có thể xóa theo quy trình an toàn. **Không dùng rm -rf** trên biến chưa kiểm hoặc bất kỳ kho audit/cấu hình thực nào.


## 21. Decision table: khi nào APPROVE, HOLD, REJECT, REVOKE hoặc CLOSE?

### 21.1. Các tiêu chí độc lập

| Gate | Điều kiện PASS | Nếu thiếu/sai |
| --- | --- | --- |
| **Identity/scope** | Exact workload, environment, policyId, component/finding, image digest | **REJECT/NEED_SCOPE_FIX** |
| **Business justification** | Có lý do cần, alternatives và chi phí sửa hiện tại | **NEED_MORE_EVIDENCE** |
| **Security triage** | Vendor/advisory/reachability và vulnerability state xác thực | **HOLD** |
| **Residual risk** | Risk owner chấp nhận trong thẩm quyền | **REJECT/HOLD** |
| **Independent approval** | Security reviewer và risk approver khác requester, có audit | **REJECT** |
| **Time limit** | notBefore/expiresAt UTC, TTL trong policy, không expired | **DENY/REVOKE** |
| **Compensating controls** | Preventive/detective/corrective có owner, test evidence, health | **HOLD/REVOKE** |
| **Remediation plan** | Ticket, milestone, release/rollback path và deadline | **HOLD** |
| **Policy integration** | Native exception biểu diễn chính xác scope, test allow/deny | **BLOCK_DEPLOY** |
| **Independent hard gates** | Signature/provenance, Pod Security hoặc hard policy khác PASS | **BLOCK_DEPLOY** |
| **Runtime validation** | Đúng imageID/config, telemetry active, drift/expiry monitoring | **HOLD/CLOSE_NOT_READY** |
| **Incident state** | Không active exploitation/control failure | **IR/REVOKE** |

**Quy tắc thực hành:** **APPROVE** chỉ khi các gate phù hợp loại exception đều có chứng cứ. **GO/DEPLOY** là quyết định phát hành riêng, cần cả các gate không được miễn. **CLOSE** chỉ sau khi không còn need bypass và runtime đã được remediated/retired.

### 21.2. Những tình huống ra quyết định thực tế

| Request | Đánh giá | Kết luận |
| --- | --- | --- |
| CVE đã có fixed package và ứng dụng có test/pipeline sẵn | Fix có thể triển khai | **REMEDIATE**, không mặc định exception |
| CVE chưa có fix, staging-only digest cụ thể, controls CNI/runtime đã test, phê duyệt độc lập, TTL 4 ngày | Rủi ro tồn dư có thể đánh giá | **REVIEW_FOR_APPROVAL** trong phạm vi |
| Scanner gắn nhầm OS package vì vendor backport đã xác thực | Vấn đề classification, không cần waiver CVE thật | **CORRECT_TRIAGE** và lưu advisory |
| Finding not affected đã chứng minh theo subject digest | Có căn cứ VEX | **PUBLISH_VEX** và verify, không mở exception mơ hồ |
| Bỏ tất cả CVE Critical cho toàn registry | Scope không giới hạn | **REJECT** |
| App đòi mount docker.sock vì build job nhanh | Host-level blast radius | **REDESIGN/REJECT** thông thường |
| Platform-owned monitoring agent cần host access | Privilege có thể cần thiết nhưng high risk | **PLATFORM_DESIGN_REVIEW** và phê duyệt cấp phù hợp |
| Ngoại lệ staging được dùng trên production | Environment drift | **DENY/REASSESS** |
| Image digest đã đổi nhưng ticket ngoại lệ chưa đổi | Subject drift | **DENY/RETRIAGE** |
| NetworkPolicy được nêu làm control nhưng CNI không enforce | Control chưa được chứng minh | **HOLD/REVOKE** |
| Owner nghỉ, expiry qua, policy native vẫn allow | Governance/process incident | **REVOKE**, không auto-renew |
| Có dấu hiệu credential exfil trong Pod được waiver | Risk context thay đổi cấp bách | **INCIDENT_RESPONSE** |
| Pod đã rollout digest fixed, ordinary policies PASS, alerts ổn | Waiver không còn cần | **CLOSE_AFTER_VERIFICATION** |

### 21.3. Trường hợp bắt buộc escalate thay vì tự quyết

Nếu exposure ảnh hưởng **control plane, node trust, tenants khác, cloud IAM phạm vi rộng, registry signing keys hoặc dữ liệu đặc biệt nhạy cảm**, đường phê duyệt thông thường của app team có thể không đủ thẩm quyền. Escalate tới platform/security/risk authority được chỉ định. Không coi quyền **cluster-admin** là quyền ký chấp nhận rủi ro ở mức tổ chức.

**Mẫu quyết định ngắn:**

~~~text
Decision ID: EXC-DEMO-004 / version 3
Decision: APPROVE_STAGE_ONLY | HOLD | REJECT | REVOKE | CLOSE
Why: Evidence of impact, alternatives considered, threat model
Scope: env/cluster/namespace/workload/SA/image digest/policy/finding
Residual risk: level + evidence + authorized owner
Controls: prevention/detection/response test IDs + operational owners
Effective window: notBefore and expiresAt UTC
Remediation: ticket + build/release milestones
Independent approvals: actor, role, timestamp and source
Negative tests: wrong digest, expired, wildcard, unsigned, privileged
Monitoring: alert, control-failure trigger, expiry notification
Rollback/revoke authority: owner, playbook, runtime remediation plan
Decision integrity: signed record/change hash + audit reference
~~~

## 22. Checklist dùng trước, trong và sau một ngoại lệ

### Trước khi gửi request

- [ ] Đã xác minh đúng policy ID, rule version, affected service và environment.
- [ ] Có immutable image digest, SBOM/package PURL/CVE/advisory source nếu là lỗi image.
- [ ] Đã phân loại fix available, false positive, vendor backport, VEX not affected, unknown.
- [ ] Đã đánh giá alternatives: patch, rebuild, remove package, redesign workload, restrict feature/network.
- [ ] Requester, business/technical owner và người có trách nhiệm khắc phục được xác định.
- [ ] Nêu lý do kỹ thuật/kinh doanh rõ, không chỉ “sắp tới release”.
- [ ] Có thời hạn cụ thể và milestone remediation, không ghi “đến khi xong”.
- [ ] Không yêu cầu privileged/hostPath/Docker socket hoặc waiver toàn cluster vì tiện.
- [ ] Có threat model cho data, ServiceAccount/RBAC, node/tenant và network exposure.

### Risk review và approval

- [ ] Security reviewer và risk authority đúng cấp, độc lập với requester.
- [ ] Residual risk sau controls bù đắp được nêu có căn cứ, mức độ không được tự hạ.
- [ ] Compensating controls có cả prevention/detection/response khi phù hợp.
- [ ] Mỗi control có owner, test evidence, monitoring và failure action.
- [ ] NetworkPolicy/CNI, PSA/admission, image signature/registry verify đã được kiểm thật.
- [ ] Scope exact theo workload/env/cluster/policy/digest/finding; không wildcard.
- [ ] notBefore/expiresAt có UTC chuẩn, TTL dưới max được tổ chức quy định.
- [ ] Extension cần workflow và approval mới, không tăng expiry âm thầm.
- [ ] Exception được ghi trong risk register với ticket/version/audit references.

### Policy implementation và CI

- [ ] Native engine được chọn hỗ trợ đúng kiểu exception hoặc có phương án khác.
- [ ] Không hạ PSA enforce của namespace shared hoặc cấp exemption cluster-wide.
- [ ] Positive test cho đúng scope đang active PASS.
- [ ] Negative tests cho expired, wrong namespace, wrong digest, wrong policy/finding đều DENY.
- [ ] Self-approval, missing ticket, control failure và wildcard selector đều DENY.
- [ ] Signature/provenance/Pod Security độc lập không được bypass khi không có approval riêng.
- [ ] Policy-as-code có branch protection, reviewer độc lập và deployment audit.
- [ ] Tất cả release Pods thực sự chạy approved digest, không chỉ đổi mutable tag.
- [ ] Có logs về các exception applications, từ chối, thay đổi và actors.
- [ ] Nếu policy engine bị lỗi, có fail behavior được review và alert ngay.

### Trong thời gian ngoại lệ active

- [ ] Owner nhận nhắc trước expiry; security/on-call có escalation path.
- [ ] Có periodic review chứng cứ control vẫn active và đang có tiến độ remediation.
- [ ] SBOM/advisory/vulnerability DB refresh có cơ chế phát hiện CVE mới.
- [ ] Runtime logs/egress/Secret access/API audit được giám sát theo risk.
- [ ] Namespace, image digest, service account, node pool và policy version không drift.
- [ ] Nếu control mất hiệu lực, có quyền stop/revoke/contain ngay.
- [ ] Có thể xác định Pods cũ còn chạy khi exception expired.
- [ ] Không ghi raw tokens/secrets/private keys vào ticket hoặc dashboard.
- [ ] Khi active exploitation xuất hiện, chuyển IR, không viện dẫn waiver.

### Revoke, remediation và closure

- [ ] Native exception đã gỡ/deactivate, không chỉ chuyển ticket sang Closed.
- [ ] New noncompliant admission/CI requests bị DENY, compliant requests vẫn PASS.
- [ ] Vulnerability/config root cause đã được fix hoặc workload được retire.
- [ ] Pod/imageID/SA/RBAC/mount/effective runtime policy được xác minh theo phạm vi.
- [ ] Không còn Pods giữ exposure bất thường ngoài mốc được chấp nhận.
- [ ] Controls bù đắp không còn cần được thu hồi an toàn, tránh cấu hình rác.
- [ ] Có incident review và credential/node remediation nếu risk đã thành hiện thực.
- [ ] Đóng record có actor, UTC time, evidence IDs, risk owner và audit hash.
- [ ] Những renewal quá nhiều được đưa vào backlog giảm nợ kỹ thuật hoặc policy redesign.
- [ ] Không tự xóa audit history theo yêu cầu cleanup thông thường.

## 23. Bài tập tình huống: vendor chưa có fix và ngoại lệ bị mở rộng

### 23.1. Bối cảnh

Một ứng dụng thanh toán chạy **Kubernetes staging** có một CVE liên quan parser dependency trong image digest **A**. Security scanner xếp mức cao, vendor chưa phát hành patched package cho bản distro đang dùng. Nhóm cần một tuần kiểm tích hợp với đối tác trước khi migrate thư viện.

Một yêu cầu ngoại lệ ghi:

~~~text
Finding: DEMO-CVE-PARSER (hư cấu)
Workload: payments-api, staging, namespace payments-staging
Image: sha256:DEMO_IMAGE_A (placeholder)
Reason: vendor fix unavailable; integration test window
Requested expiry: 2027-03-08T00:00:00Z
Approvals: product owner only
Controls: "network secure; team watches logs"
Request: ignore all critical findings for payments namespace
Remediation: no ticket yet
~~~

**Tình hình mới:** Sau đó CI phát hiện developer dùng mutable tag **payments:stable** làm subject, và một PR exception mapping biến selector namespace từ **payments-staging** thành **\***. Một ServiceAccount trong namespace có quyền đọc nhiều Secrets hơn mức cần thiết; CNI network egress monitor đang mất events. Chưa có bằng chứng exploitation nhưng controls bù đắp không được kiểm. Đó là **bài tập governance tổng hợp**, không phải sự cố có thật.

### 23.2. Nhiệm vụ thực hành

1. Phân loại finding là affected/unfixed/false positive/not affected/unknown dựa trên nguồn nào.
2. Xác định dữ liệu còn thiếu để đánh giá exploitability và business impact.
3. Giải thích vì sao “ignore all critical findings” là ngoại lệ quá rộng.
4. Viết lại scope theo environment, namespace, workload, ServiceAccount, **exact digest A**, policyId và **DEMO-CVE-PARSER**.
5. Xác định approvers độc lập và risk authority theo phạm vi.
6. Đề xuất mốc fix/alternative: disable parser feature, giới hạn input/egress, migrate package, rebuild signed image.
7. Viết **preventive, detective, corrective controls** với owner và test evidence cho từng control.
8. Chứng minh NetworkPolicy enforcement thay vì chỉ tồn tại trong manifest.
9. Đánh giá ảnh hưởng của việc ServiceAccount có RBAC rộng.
10. Xử lý tình trạng runtime/CNI monitor mất events: có thể approve trước không?
11. Thiết kế test DENY khi image đổi digest, namespace thành wildcard, policy ID khác và expiry qua.
12. Nêu vì sao product owner không thể là approver duy nhất cho residual security risk.
13. Viết TTL theo UTC và cơ chế alert trước hạn/thu hồi đúng thời điểm.
14. Thiết kế bản native exception có scope tương đương **chỉ sau** khi kiểm policy engine/schema.
15. Giải thích PSA namespace exemptions và vì sao không nới namespace shared thành privileged.
16. Viết các điều kiện GO/HOLD/REJECT và owner cho mỗi trường hợp.
17. Khi PR ánh xạ biến namespace thành **\***, xác định escalation, audit và cách revoke.
18. Giả sử image B đã vá, thiết kế bước close và runtime verification.
19. Giả sử Pod đã được admit trước expiry, giải thích vì sao admission expiry không tự dừng Pod.
20. Lập executive risk memo ngắn có scope, residual risk, approvers, controls, expiry và milestones.

### 23.3. Gợi ý kết luận

Với dữ liệu ban đầu, quyết định phù hợp là **HOLD / NEED_MORE_EVIDENCE**: approvals chưa độc lập; scope bỏ mọi Critical quá rộng; digest subject không bất biến; controls không được kiểm; no fix ticket; ServiceAccount quyền rộng và CNI monitoring thiếu. Nếu risk authority đánh giá không thể giảm residual risk xuống mức chấp nhận được, **REJECT**. Không cần chờ active exploit để từ chối một request kém kiểm soát.

Đường cải thiện: dùng digest A verified, review package/advisory, tách đúng CVE, hạn feature/network/RBAC, khôi phục CNI monitoring, chạy positive/negative policy tests, có remediation plan, TTL và approvals. Sau đó mới **xem xét** ngoại lệ staging-only có thời hạn; **APPROVE** không tự động nghĩa có thể promote lên production.

### 23.4. Rubric nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Security triage | Distro/PURL/advisory, CVE state và reachability |
| Scope | Exact digest, policy/finding, workload/namespace/env không wildcard |
| Risk ownership | Business owner, security reviewer và risk approver khác requester |
| Reasons | Business need, alternatives, residual risk và justification |
| TTL | notBefore/expiresAt UTC, cảnh báo/expiry/review cycle |
| Controls | Prevention/detection/response, owner, evidence và failure action |
| Policy correctness | Lab A/B/C negative tests DENY đúng; independent gates giữ nguyên |
| K8s safety | Lab D PSA Restricted positive/negative tests, không apply hostPath |
| Monitoring | Runtime/CNI/API audit health và drift detection |
| Response | Revoke/rollback/runbook khi control fail/incident |
| Closure | Signed fixed digest và actual running Pod IDs được verify |
| Evidence | Approval/audit hashes, case ID, risk register và retention |

## 24. Câu hỏi tự kiểm tra

1. Ngoại lệ chính sách khác risk acceptance ở điểm nào?
2. False positive và vendor backport nên được ghi thế nào thay vì waive mơ hồ?
3. VEX not affected cần liên kết với subject/component/vulnerability nào?
4. Vì sao không được dùng CVE ID một mình làm scope cho mọi image?
5. Image tag khác OCI digest và vì sao exception cần immutable subject?
6. Một exception staging có tự áp dụng cho production không?
7. Ai phải phê duyệt residual risk và vì sao requester không đủ quyền?
8. “Giám sát log hàng ngày” là compensating control tốt chưa?
9. NetworkPolicy object tồn tại có chứng minh CNI đã chặn traffic không?
10. Vì sao readonly Docker socket mount không bảo đảm Docker API chỉ đọc?
11. Làm sao xử lý một app yêu cầu chạy privileged chỉ để ghi file?
12. Khi workload đổi ServiceAccount/RBAC, exception cũ còn hiệu lực không?
13. Vì sao cần tách preventive, detective và corrective controls?
14. Nếu scanner DB mới phát hiện CVE khác, ngoại lệ cũ có bao phủ không?
15. notBefore/expiresAt nên dùng timestamp kiểu gì để tránh lệch timezone?
16. Khi expiresAt đến đúng thời điểm, policy evaluator phải làm gì?
17. Tại sao một Pod đang chạy có thể còn noncompliant sau khi exception expired?
18. Kubernetes PSA có một loại annotation “ngoại lệ cho Pod” chuẩn không?
19. Khác biệt giữa PSA label và exemptions của cluster admin là gì?
20. Vì sao không copy schema của Kyverno PolicyException sang Gatekeeper?
21. Một valid governance record có chứng minh native policy engine đang enforce không?
22. Vì sao release gate cần độc lập kiểm signature/provenance sau khi một CVE được waive?
23. Khi runtime monitoring agent mất coverage, reviewer phải đánh giá lại gì?
24. Những hành vi nào buộc phải REVOKE exception và chuyển IR ngay?
25. Tại sao một checksum không phải chữ ký số hay chain of custody đầy đủ?
26. Khi nào renew, khi nào close và vì sao renewal không tự động?
27. Các bằng chứng nào cần thu để xác minh fixed digest thực sự chạy?
28. Một privileged platform agent có thể cần ngoại lệ không, và ai chịu trách nhiệm design review?
29. Vì sao không đóng ticket chỉ vì GitOps manifest đã đổi?
30. Khi exception native policy bị wildcard ngoài ý muốn, cần xử lý root cause nào?

## 25. Tài liệu đối chiếu và tổng kết

**Tài liệu chính thức dùng để kiểm schema/cơ chế theo đúng phiên bản; các ví dụ governance.demo.invalid và DEMO-CVE trong bài không phải native API hay finding có thật:**

- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Validating Admission Policy: https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Images: https://kubernetes.io/docs/concepts/containers/images/
- Kyverno — Policy Exceptions: https://kyverno.io/docs/exceptions/
- OPA Gatekeeper — Project documentation: https://open-policy-agent.github.io/gatekeeper/
- Open Policy Agent — Policy tests: https://www.openpolicyagent.org/docs/policy-testing
- Falco — Runtime Security: https://falco.org/docs/
- Sigstore — Cosign and supply-chain signatures: https://docs.sigstore.dev/
- CycloneDX — SBOM and VEX: https://cyclonedx.org/
- CSAF — OASIS VEX advisory format: https://docs.oasis-open.org/csaf/csaf/v2.0/
- OpenSSF — Supply-chain Security Guidance: https://openssf.org/
- NIST — SP 800-53 Security and Privacy Controls: https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final

### 25.1. Mười điểm cần nhớ

1. **Ngoại lệ bảo mật là quyết định tạm thời có kiểm soát**, không phải lệnh tắt security gate toàn cục.
2. **Phải triage trước**: false positive, vendor backport, VEX not affected, affected CVE và unknown không được xử lý như nhau.
3. **Lý do phải cụ thể:** business/technical need, alternatives, threat model, remediation ticket và milestone.
4. **Scope càng hẹp càng tốt:** environment, namespace, workload identity, policyId, finding/component và immutable image digest.
5. **Approval phải độc lập:** requester, security reviewer và risk approver có accountability/authority rõ ràng.
6. **TTL phải có hiệu lực kỹ thuật:** expired deny new requests; reconciliation xử lý runtime drift/Pod đã admit.
7. **Controls bù đắp phải kiểm chứng được:** prevention/detection/response có owner, evidence và failure action.
8. **Policy engine có schema riêng:** record governance minh họa không tự trở thành Kyverno/Gatekeeper/PSA exemption.
9. **Ngoại lệ một finding không bỏ qua controls khác:** chữ ký/provenance, Pod Security, RBAC và runtime monitoring vẫn cần đáp ứng.
10. **Kết thúc khi remediated và verified**, không khi ticket chuyển trạng thái Closed: phải thu hồi native bypass, kiểm CI/admission và actual Pods/imageIDs.

**Tuyên bố cuối:** Ngoại lệ chỉ hợp lệ khi tổ chức **biết chính xác đang chấp nhận rủi ro nào, ở đâu, đến bao giờ, ai chịu trách nhiệm, biện pháp bù đắp đang hoạt động ra sao và cách thu hồi khi tình huống thay đổi**. Nếu thiếu một trong các yếu tố nền tảng này, quyết định an toàn là **HOLD hoặc REJECT**, không viết allowlist cho kịp phát hành.
