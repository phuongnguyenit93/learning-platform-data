# Phân định kiểm tra tự động với quyết định chấp nhận rủi ro có trách nhiệm

## 1. Pipeline xanh không đồng nghĩa rủi ro đã được chấp nhận đúng cách

Một team muốn triển khai service thanh toán qua Internal Developer Platform (IDP). Pipeline chạy thành công: unit tests pass, image scan không có finding ở mức critical, chữ ký hợp lệ, provenance khớp source commit và policy engine trả về kết quả allow. Nhưng một advisory mới vừa được công bố cho dependency bắc cầu. Scanner chưa cập nhật feed; package có trong image, nhưng chưa rõ code path có thể được gọi từ request bên ngoài hay không. Service owner muốn triển khai ngay vì đang gần deadline.

Một tình huống khác: scanner báo một vulnerability high, nhưng package chỉ nằm trong build-time test tool đã bị loại khỏi runtime image. Team security có bằng chứng về phạm vi ảnh hưởng hạn chế, còn platform policy yêu cầu review trước production. Nếu chỉ nhìn điểm scanner, team có thể chặn một release không cần thiết; nếu tự bỏ qua finding vì "chắc không reachable", họ có thể chấp nhận rủi ro mà không có bằng chứng hoặc thẩm quyền.

Hai tình huống cho thấy cần phân định rõ hai hoạt động:

- **Kiểm tra tự động** thu thập và xác minh bằng chứng, áp dụng quy tắc đã định nghĩa, phát hiện sai lệch và thực thi các điều kiện bắt buộc.
- **Quyết định chấp nhận rủi ro** đánh giá phần rủi ro còn lại trong bối cảnh cụ thể, cân nhắc tác động và lựa chọn có tiếp tục hay không bởi người được trao thẩm quyền.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp developer tự tạo service, cấp tài nguyên và triển khai qua những *golden paths*. Service catalog, template, self-service API, build pipeline, policy engine và deployment controller phối hợp để giảm thao tác thủ công. Nhưng tốc độ tự phục vụ chỉ an toàn khi các quyết định về supply chain có owner và trách nhiệm rõ ràng.

**Nguyên tắc trung tâm:** tự động hóa có thể chứng minh một điều kiện đã được kiểm tra và thực thi policy đã được phê duyệt; nó không tự tạo ra quyền chấp nhận mọi residual risk. Con người có thẩm quyền phải quyết định những ngoại lệ thuộc phạm vi được phép, dựa trên evidence, impact, mitigation, thời hạn và trách nhiệm được ghi nhận.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt automated check, policy decision, risk assessment, risk acceptance, exception và waiver.
2. Xác định điều kiện nào phải block cứng và điều kiện nào có thể đưa ra review.
3. Đánh giá chất lượng, độ mới, tính đầy đủ và subject binding của evidence.
4. Thiết kế policy outcomes rõ ràng: pass, block, review, unknown và exception.
5. Xây risk assessment theo exploitability, exposure, impact, privilege, blast radius và uncertainty.
6. Phân quyền người đánh giá, người chấp nhận và người thực thi quyết định.
7. Quản lý exception có scope hẹp, mitigation, expiry và re-evaluation.
8. Tích hợp quyết định vào golden path, CI/CD và production deployment.
9. Lưu audit trail và đo hiệu quả kiểm tra lẫn chất lượng quyết định.
10. Xử lý emergency release mà vẫn giữ trách nhiệm và khả năng truy vết.

## 2. Các khái niệm cần tách biệt

Nhiều tổ chức dùng từ "approved" cho cả kết quả scan, policy evaluation, security review và quyết định của người quản lý. Điều này khiến audit không biết ai đã quyết định điều gì.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Automated check** | Kiểm tra máy thực hiện theo rule/tool | Verify chữ ký, digest, SBOM hoặc dependency scan |
| **Finding** | Quan sát/cảnh báo được công cụ tạo ra | Một package version match advisory |
| **Evidence** | Dữ liệu hỗ trợ một kết luận | SBOM gắn digest, provenance, scan result |
| **Policy evaluation** | Áp quy tắc đã cấu hình lên evidence/context | Block image không có provenance bắt buộc |
| **Risk assessment** | Phân tích likelihood, impact, exposure và uncertainty | Xác định vulnerability có reachable từ ingress không |
| **Risk treatment** | Lựa chọn giảm, tránh, chuyển giao hoặc chấp nhận rủi ro | Patch, disable feature, restrict egress |
| **Risk acceptance** | Quyết định có thẩm quyền chấp nhận residual risk trong phạm vi/thời hạn | Cho phép một service staging dùng dependency chưa có fixed release |
| **Exception** | Quy trình cho phép lệch khỏi một policy có thể được miễn trừ | Cho thêm thời gian nâng runtime |
| **Waiver** | Cách gọi một sự miễn trừ; phải có scope, authority và expiry | Miễn một check cụ thể trong thời hạn |
| **Attestation** | Tuyên bố có issuer/subject/evidence được xác định | Builder attests artifact được tạo từ source revision |
| **Approval** | Quyết định của actor được ủy quyền trong workflow | Security approver chấp thuận exception |

Một kết quả PASS của công cụ chỉ có nghĩa **check đó đạt theo rule, dữ liệu và thời điểm của nó**. Nó không chứng minh hệ thống không có rủi ro khác, cũng không thay thế quyết định chấp nhận residual risk.

## 3. Ba lớp quyết định trong một golden path

Một golden path nên tách ba câu hỏi:

1. **Evidence có đáng tin và đủ dùng không?** Artifact có digest nào? Ai build? Source revision nào? SBOM/provenance/signature có khớp subject không?
2. **Policy cho phép hành động này không?** Có vi phạm hard gate, entitlement, environment rule hoặc risk threshold không?
3. **Phần rủi ro còn lại có được chấp nhận không?** Ai có thẩm quyền quyết định? Scope, mitigation và expiry là gì?

~~~mermaid
flowchart TD
    Request["Developer request / release candidate"] --> Evidence["Collect and verify evidence"]
    Evidence --> Policy["Automated policy evaluation"]
    Policy --> Outcome{"Policy outcome"}
    Outcome -->|PASS| Gate["Continue standard release gate"]
    Outcome -->|BLOCK| Stop["Deny and explain required remediation"]
    Outcome -->|REVIEW| Assess["Risk assessment with context"]
    Outcome -->|UNKNOWN| Investigate["Collect missing or stale evidence"]
    Assess --> Authority["Authorized risk decision"]
    Authority -->|Reject| Stop
    Authority -->|Accept with conditions| Exception["Scoped, time-bound exception"]
    Authority -->|Accept| Gate
    Exception --> Gate
    Gate --> Deploy["Deploy exact approved digest"]
    Deploy --> Observe["Observe runtime and re-evaluate"]
~~~

Máy thực hiện những bước có thể lặp lại, kiểm tra được và có quy tắc xác định. Người có thẩm quyền xử lý phần cần phán đoán, trade-off và chấp nhận residual risk. Deployment controller vẫn phải enforce kết quả và exact artifact identity.

## 4. Tại sao automated checks không thể tự quyết định mọi rủi ro?

Công cụ kiểm tra có phạm vi và giả định riêng. Một scanner có thể biết package version nhưng không biết service có public ingress, data classification hay quyền production nào. Policy engine có thể áp threshold nhưng chỉ biết context được cung cấp. Một feed có thể chưa cập nhật advisory mới.

### Những giới hạn thường gặp

- **Coverage:** tool không nhìn thấy mọi package, runtime download hoặc generated artifact.
- **Freshness:** advisory feed, SBOM, inventory hoặc signature revocation data có thể cũ.
- **Context:** scanner không biết đầy đủ business criticality, tenant boundary, data sensitivity và exposure.
- **Reachability:** static analysis có thể không chứng minh chính xác code path có thể được gọi.
- **False positive:** rule match có thể không áp dụng cho platform/configuration cụ thể.
- **False negative:** tool có thể bỏ sót package, malware behavior hoặc exploit path.
- **Identity:** evidence có thể được tạo bởi builder/issuer đang bị nghi ngờ.
- **Scope:** kết quả cho staging không tự áp dụng cho production.
- **Time:** trạng thái tại lúc scan có thể khác lúc deploy.
- **Trade-off:** quyết định chấp nhận residual risk cần người chịu trách nhiệm về hậu quả.

### Hệ quả

Không nên diễn giải "không có finding" thành "không có rủi ro". Cũng không nên coi mọi finding là bằng chứng compromise. Cần ghi nhận **điều công cụ đã kiểm tra, điều nó không thể kiểm tra, thời điểm, subject và độ tin cậy**.

## 5. Những gì nên tự động hóa

Tự động hóa hiệu quả nhất khi kiểm tra các điều kiện rõ, có thể tái hiện và có dữ liệu xác định.

| Nhóm | Kiểm tra tự động phù hợp |
| --- | --- |
| Artifact identity | Digest, media type, immutable reference |
| Signature | Chữ ký, certificate chain, signer identity, revocation status |
| Provenance | Subject digest, source repo/revision, builder, invocation |
| SBOM | Subject binding, schema, coverage metadata, dependency inventory |
| Vulnerability | Advisory match, affected range, known exploit signal |
| Malware | Scan theo engine/rule version và policy threshold |
| Build policy | Builder identity, isolated runner, required workflow |
| Dependency policy | Pinning, approved registry, license policy |
| IaC/Kubernetes | Resource policy, IAM scope, host access, public exposure |
| Template | Source integrity, generated output checks, action references |
| Deployment | Exact digest, target environment, admission requirements |
| Exception lifecycle | Scope, approver role, expiry, review date, status |
| Audit | Record actor, evidence reference, policy version và decision |

Tự động hóa cả việc thu thập context, gợi ý owner, tạo PR remediation và nhắc deadline. Những thao tác này giảm toil mà không tự trao quyền chấp nhận rủi ro.

## 6. Những gì cần quyết định có trách nhiệm

Các quyết định sau thường cần con người có thẩm quyền và hiểu bối cảnh:

- Có chấp nhận residual risk khi vulnerability chưa có fixed version không?
- Có cho phép production release khi một evidence source tạm thời unavailable không?
- Có thể dùng workaround nào mà không làm tăng risk khác?
- Có chấp nhận migration chậm do compatibility/data constraint không?
- Có thể giới hạn scope/environment để giảm impact không?
- Có cần dừng release hoặc disable capability dù ảnh hưởng business continuity không?
- Ai chịu trách nhiệm nếu assumption về reachability/exposure sai?
- Khi nào exception phải được review hoặc thu hồi?

Người quyết định phải xem evidence và uncertainty, có quyền trong risk appetite đã phê duyệt, và chịu trách nhiệm về scope/thời hạn. Một nút "approve" trong UI không tự làm cho người bấm trở thành đúng role.

## 7. Hard gate, review gate và điều kiện có thể miễn trừ

Không phải mọi policy đều nên có nút override. Cần phân loại trước khi thiết kế workflow.

| Loại control | Hành vi | Ví dụ |
| --- | --- | --- |
| **Hard gate** | Luôn block; không được chấp nhận bằng exception thông thường | Digest bị revoke do compromise đã xác nhận |
| **Mandatory control** | Chỉ mở lại theo emergency authority đặc biệt nếu policy tổ chức cho phép | Trust root compromise, malware confirmed |
| **Review gate** | Tạm dừng để đánh giá context và authority | Vulnerability high chưa rõ reachability |
| **Waivable requirement** | Có thể exception với scope, mitigation và expiry | Runtime upgrade cần thêm maintenance window |
| **Advisory signal** | Cảnh báo/gợi ý, không tự block | Package có bản mới nhưng chưa có security finding |

### Ví dụ hard gate

- Artifact digest bị revoke.
- Signature không hợp lệ hoặc signer không còn được tin cậy theo policy.
- Provenance subject không khớp artifact được triển khai.
- Artifact được xác nhận là malware/compromised.
- Deployment target không có authorization hợp lệ.
- Required approval bị thiếu hoặc actor không đúng role.
- Artifact identity không xác định được trong một control bắt buộc.

Một exception không được phép biến hard gate thành allow. Nếu policy có emergency override, nó phải là **một control path riêng**, với authority, scope, thời gian, audit và compensating controls được định nghĩa trước.

## 8. Policy outcome cần rõ hơn PASS/FAIL

Một boolean pass/fail thường không đủ để biểu diễn trạng thái evidence và quyết định.

| Outcome | Ý nghĩa | Hành động |
| --- | --- | --- |
| **PASS** | Evidence đủ và policy được đáp ứng | Tiếp tục gate kế tiếp |
| **BLOCK** | Vi phạm control bắt buộc | Dừng; chỉ tiếp tục sau remediation hoặc quy trình emergency hợp lệ |
| **REVIEW** | Cần risk assessment/approval | Giữ operation pending |
| **UNKNOWN** | Thiếu, stale hoặc không xác minh được evidence/context | Thu thập lại; không tự coi là pass |
| **EXCEPTION** | Có exception hợp lệ, còn hiệu lực và đúng scope | Tiếp tục với điều kiện/monitoring đã ghi |
| **EXPIRED** | Exception hết hạn | Quay lại policy evaluation; block hoặc review |
| **REVOKED** | Trust/approval đã bị thu hồi | Dừng tiêu thụ artifact/decision |
| **NOT_APPLICABLE** | Rule không áp dụng theo context được xác minh | Ghi rationale và evidence |

UNKNOWN không có nghĩa là fail về mặt kỹ thuật, nhưng cũng không phải bằng chứng để cho phép release. Hành động an toàn phụ thuộc mức criticality và policy; với control bắt buộc, UNKNOWN thường giữ gate đóng cho tới khi có evidence.

## 9. Evidence contract: quyết định chỉ tốt khi evidence đúng subject

Một kết quả scan cần chỉ rõ nó kiểm tra cái gì. Nếu SBOM của image A được gắn nhầm vào image B, hoặc provenance chỉ tới tag mutable, policy có thể đưa ra quyết định sai.

### Evidence record nên có

- Evidence ID và loại evidence.
- Subject type và immutable digest.
- Source repository/revision hoặc component identity.
- Issuer/builder/scanner identity.
- Tool name/version và policy/rule set version.
- CreatedAt, observedAt và expiry/freshness policy.
- Result/findings và severity mapping.
- Scope: environment, architecture, platform, tenant.
- Signature/attestation verification result.
- Raw evidence reference và integrity hash.
- Confidence, coverage và known limitations.

### Subject binding

- SBOM phải gắn với digest của artifact được xét.
- Provenance subject phải trùng exact digest.
- Scan result phải nêu digest/image layers/package snapshot.
- Approval phải gắn với artifact, target, action và policy version.
- Exception phải gắn với component/digest hoặc version range được xác định rõ.
- Runtime observation phải gắn với actual image/process identity.

Evidence không có subject binding đủ mạnh nên được coi là incomplete/unknown.

## 10. Độ mới và tính đầy đủ của evidence

Evidence có thể đúng khi tạo nhưng không còn đủ mới khi deploy.

### Ví dụ evidence stale

- Vulnerability scan chạy trước khi image được rebuild.
- Signature verification dùng trust bundle chưa nhận revocation.
- SBOM được tạo từ source dependency graph nhưng không phản ánh final bundle.
- Runtime inventory báo version cũ do agent offline.
- Policy evaluation dùng policy bundle đã bị thay thế.
- Approval gắn với tag, trong khi tag đã trỏ sang digest khác.

### Freshness policy

Định nghĩa theo loại evidence:

- Signature/provenance: xác minh lại khi artifact identity hoặc trust state thay đổi.
- Vulnerability/malware: re-evaluate khi advisory feed hoặc artifact digest thay đổi.
- SBOM: yêu cầu subject digest chính xác và generation time theo release.
- Runtime inventory: yêu cầu observed time trong khoảng cho phép.
- Approval/exception: giới hạn thời hạn và target.
- Policy bundle: ghi version/digest tại thời điểm quyết định.

Không dùng một TTL chung cho mọi evidence. Một vulnerability feed có thể cập nhật thường xuyên; provenance gắn digest bất biến có lifecycle khác.

## 11. Xác minh chữ ký và trust roots

Chữ ký cho biết nội dung được ký bởi một identity theo một trust model. Nó không tự chứng minh source code tốt, builder sạch hoặc artifact không có vulnerability.

### Automated signature verification

- Parse signature/attestation theo format hỗ trợ.
- Xác minh cryptographic signature.
- Xác minh certificate chain hoặc key identity.
- Kiểm tra issuer, subject, audience và trust policy.
- Kiểm tra validity/revocation theo trust model.
- Ràng buộc signer identity với repository/workflow/environment được phép.
- Ràng buộc subject digest với artifact đang xét.
- Ghi verifier version và trust bundle version.

### Những điều chữ ký không chứng minh

- Source revision đã được review đúng.
- Builder không bị compromise.
- Dependency không có malware.
- Runtime config an toàn.
- Artifact được triển khai đúng digest.
- Người phê duyệt có thẩm quyền chấp nhận residual risk.

Vì vậy, signature verification là một automated check quan trọng trong evidence chain, nhưng không thay thế provenance review, vulnerability assessment hay risk acceptance.

## 12. Provenance và SBOM: kiểm tra nguồn gốc, không suy diễn chất lượng

Provenance mô tả artifact được tạo như thế nào; SBOM mô tả các thành phần được phát hiện trong artifact. Cả hai giúp xác định nguồn và nội dung, nhưng cần hiểu phạm vi của chúng.

### Provenance checks

- Source repository và revision có nằm trong allowlist không?
- Builder identity có thuộc trusted build service không?
- Build invocation có dùng workflow được quản lý không?
- Subject digest có khớp final artifact không?
- External parameters/dependencies có được ghi lại không?
- Attestation issuer có còn được tin cậy không?
- Có thay đổi source/builder giữa approval và build không?

### SBOM checks

- SBOM có đúng format/schema không?
- Subject digest có khớp artifact không?
- Có package identity/version/license không?
- Tool/version và generation time có rõ không?
- Coverage/omissions có được khai báo không?
- Dependency graph có đủ direct/transitive relation không?
- Có match với advisory và policy hiện hành không?

Một SBOM hợp lệ không có nghĩa mọi dependency an toàn. Provenance hợp lệ không có nghĩa builder không có rủi ro chưa được phát hiện. Risk assessment phải xét cả chất lượng nguồn evidence lẫn giới hạn của nó.

## 13. Risk assessment: đánh giá context, không chỉ severity score

Risk assessment cần trả lời: nếu threat xảy ra, khả năng xảy ra trong deployment này là bao nhiêu và hậu quả là gì?

### Các yếu tố

- **Exploitability:** exploit có tồn tại, điều kiện có đơn giản không, có active exploitation không?
- **Reachability:** code path vulnerable có được gọi từ request, event, build hoặc user action không?
- **Exposure:** public ingress, partner network, internal-only hay isolated build?
- **Privilege:** component có đọc secret, deploy, ghi catalog hoặc sửa IAM không?
- **Data impact:** dữ liệu nào có thể đọc/sửa/xóa?
- **Blast radius:** một service, một tenant hay shared control plane?
- **Compensating controls:** egress restriction, feature disable, authz hoặc isolation có được enforce không?
- **Uncertainty:** inventory, runtime observation hoặc advisory có thiếu/stale không?
- **Business impact:** downtime, data loss, compliance, customer trust và recovery cost.
- **Change risk:** patch/migration có thể gây outage hoặc data corruption không?

### Không cộng điểm một cách máy móc

Một mô hình scoring có thể hỗ trợ phân loại và ưu tiên, nhưng không nên che giấu điều kiện đặc biệt. Signer compromise, malware confirmed hoặc active exploitation có thể kích hoạt hard gate bất kể tổng điểm thấp.

## 14. Severity, risk và business criticality

Ba khái niệm thường bị nhầm:

- **Severity** mô tả mức nghiêm trọng kỹ thuật của vulnerability/finding theo một scoring system.
- **Risk** mô tả likelihood và impact trong context cụ thể.
- **Business criticality** mô tả hậu quả nếu service hoặc capability bị gián đoạn/compromise.

Ví dụ, một vulnerability severity high trong tool chỉ chạy offline trên runner cô lập có risk khác với cùng vulnerability trong plugin public-facing có quyền đọc secret. Một plugin nội bộ có severity medium nhưng quyền ghi catalog toàn tổ chức có thể tạo blast radius lớn.

### Bảng minh họa

| Finding | Context | Cách xử lý |
| --- | --- | --- |
| High CVSS, package chỉ ở test image không deploy | Không có runtime consumer; build system vẫn cần review | Tạo update task cho builder/toolchain; không gán nhầm production exposure |
| Medium severity, plugin shared control plane | Quyền rộng, nhiều tenant, input từ repo ngoài | Risk có thể cao; review/mitigation ngay |
| High severity, chưa có SBOM đúng digest | Không xác định được artifact có bị ảnh hưởng không | UNKNOWN; thu thập inventory, không kết luận safe |
| Advisory có exploit in the wild, public ingress | Reachable và exposed | Critical treatment theo policy |
| False positive có evidence từ vendor/VEX | Context loại trừ affected configuration | Reviewer xác minh rationale, lưu evidence và policy result |

## 15. Risk appetite và hard limits phải được phê duyệt trước

Risk appetite là mức và loại rủi ro tổ chức sẵn sàng chấp nhận trong một phạm vi cụ thể. Nó phải được xác định trước incident/release, không được tạo ra tùy tiện khi một team đang cần deploy.

### Policy/risk appetite cần quy định

- Loại control nào là non-waivable.
- Risk tier nào được chấp nhận ở development, staging và production.
- Ai có thẩm quyền cho từng tier và loại tài sản.
- Mức residual risk tối đa theo data classification/service criticality.
- Mitigation tối thiểu bắt buộc.
- Thời hạn exception tối đa và lịch review.
- Khi nào cần security, privacy, legal, compliance hoặc business owner.
- Emergency authority và giới hạn của nó.
- Các trường hợp không được chấp nhận dù business deadline cấp bách.

### Ví dụ hard limits

- Không triển khai artifact đã bị revoke hoặc xác nhận compromised.
- Không chấp nhận artifact không xác định được digest khi exact identity là control bắt buộc.
- Không bỏ qua authorization hoặc required approval.
- Không cho signer/builder identity bị compromise tự xác nhận artifact của chính nó.
- Không dùng exception để hợp thức hóa credential đã biết bị lộ.
- Không coi UNKNOWN là PASS trong control critical.

Risk appetite phải được owner của tổ chức phê duyệt và version hóa. Một team/service owner có thể quyết định trong delegated authority, nhưng không thể tự mở rộng risk appetite toàn platform.

## 16. Ma trận quyền chấp nhận theo scope

Quyền quyết định nên tương xứng với impact và blast radius.

| Scope | Ví dụ người có thể chịu trách nhiệm | Điều kiện |
| --- | --- | --- |
| Development cá nhân | Team lead/service owner theo policy | Không truy cập production data/secret; scope hẹp |
| Staging của một service | Service owner và security delegate | Có mitigation, test và expiry |
| Production một service | Service owner + security/risk approver theo tier | Impact rõ, residual risk được ghi nhận |
| Shared IDP control plane | Platform owner + security leadership | Blast radius nhiều team/tenant; independent review |
| Signing/build trust root | Security/platform authority được chỉ định | Key management, provenance và artifact scope |
| Data nhạy cảm/quy định | Data/business owner và risk/compliance role | Tuân thủ policy/regulatory obligation |
| Emergency cross-platform | Incident commander theo delegated emergency authority | Thời hạn ngắn, audit, review sau incident |

Bảng này là mô hình tham khảo. Tổ chức phải gắn role với identity group, policy và delegation chính thức. Không suy ra thẩm quyền chỉ từ chức danh hiển thị trong chat hoặc ticket.

## 17. Separation of duties: người đề xuất không tự duyệt rủi ro của mình

Nếu cùng một actor có thể tạo exception, tự phê duyệt và deploy, risk acceptance dễ trở thành thủ tục hình thức.

### Phân tách vai trò

- **Requester:** cung cấp lý do, scope, evidence và phương án mitigation.
- **Service owner:** xác nhận business impact, consumer và khả năng vận hành.
- **Security/risk reviewer:** kiểm tra threat, residual risk, hard limits và policy.
- **Approver:** ra quyết định trong delegated authority.
- **Policy engine:** enforce decision và điều kiện.
- **Deployment controller:** chỉ deploy exact artifact/target đã được allow.
- **Auditor/reviewer:** có thể xem lại quyết định và evidence độc lập.

### Các kiểm soát

- Requester không tự approve exception của chính request.
- Maintainer không tự xác nhận publisher/builder identity của chính artifact khi identity đó bị nghi ngờ.
- Approver phải là role được policy xác định và còn hiệu lực.
- Production approval cần target và digest cụ thể.
- Approver không thể chỉnh evidence sau khi quyết định.
- Emergency approver phải được định nghĩa trước; không tạo role tùy tiện trong incident.
- Khi tổ chức nhỏ không thể tách người hoàn toàn, cần compensating review và audit sau bởi người độc lập.

## 18. Quy trình risk acceptance và exception

Một quyết định có trách nhiệm cần một workflow có thể truy vết. Không nên nhận lời đồng ý qua chat rồi tự đánh dấu policy pass.

### Các bước

1. **Request:** requester khai báo finding/policy, artifact, target, business need và deadline.
2. **Evidence:** đính kèm exact digest, scan/provenance/SBOM, scope và thời điểm.
3. **Assessment:** xác định likelihood, impact, exploitability, exposure, uncertainty và residual risk.
4. **Treatment:** nêu patch, workaround, isolation, feature disable hoặc lý do chưa thể remediation.
5. **Review:** service owner, security/risk và các role liên quan kiểm tra.
6. **Decision:** approver chấp nhận, từ chối hoặc yêu cầu bổ sung trong authority.
7. **Conditions:** gắn mitigation, monitoring, expiry, review date và owner.
8. **Enforcement:** policy engine phát hành decision token/record đúng scope.
9. **Observation:** deployment/runtime theo dõi điều kiện và trạng thái.
10. **Expiry/reassessment:** hết hạn hoặc context thay đổi thì re-evaluate; không tự gia hạn.

### Request phải trả lời

- Rủi ro/finding nào cần chấp nhận?
- Artifact/component/digest nào?
- Service, tenant, environment và action nào?
- Ai là owner chịu trách nhiệm?
- Vì sao remediation chưa thực hiện được?
- Nếu không chấp nhận thì tác động kinh doanh là gì?
- Mitigation nào đang enforce và bằng chứng nào xác minh?
- Residual risk còn lại là gì?
- Khi nào phải patch/remove?
- Ai có thẩm quyền phê duyệt?

## 19. Exception phải có scope hẹp và thời hạn

Exception toàn platform thường che giấu một vấn đề nhỏ trong một service. Hãy giới hạn ngoại lệ ở đúng đối tượng cần thiết.

### Các chiều scope

- Component/package identity và version/digest.
- Artifact subject digest.
- Service/repository/tenant.
- Environment (dev, staging, production).
- Action (build, test, deploy, runtime).
- Policy/rule ID cụ thể.
- Region/cluster nếu có khác biệt.
- Thời gian hiệu lực và expiry.
- Consumer identity hoặc workload principal.

Không dùng wildcard nếu có thể xác định consumer cụ thể. Nếu version range buộc phải dùng, giới hạn range và giải thích tại sao digest chưa khả thi.

### Time-bound exception

- Có start time và expiry rõ.
- Thời hạn phù hợp với risk tier.
- Có reminder/escalation trước expiry.
- Hết hạn tự quay về policy evaluation.
- Không tự động gia hạn.
- Mọi renewal cần evidence/context mới và approval mới.
- Exception revoked khi threat/evidence thay đổi.

Exception là quyết định tạm thời; nó không biến component thành trusted hoặc finding thành fixed.

## 20. Mitigation và compensating controls phải được kiểm chứng

Một lời hứa "sẽ theo dõi" không đủ làm mitigation. Mỗi biện pháp cần mô tả exploit path bị giảm và cách xác minh.

| Mitigation | Cần chứng minh |
| --- | --- |
| Tắt feature vulnerable | Feature flag đã enforce ở mọi instance/replica |
| Giới hạn ingress | Network policy/gateway chặn đúng nguồn |
| Egress restriction | Destination policy được áp ở runtime/runner |
| Giảm permission | Effective IAM/RBAC scope thực tế đã giảm |
| Cô lập worker | Không còn host mounts/secret/network path ngoài scope |
| Pin fixed transitive version | Final artifact chứa đúng resolved version |
| Tắt plugin hook | Loader/worker không thực thi hook đó |
| Giám sát bổ sung | Signal, owner, threshold và response path đã hoạt động |

### Mitigation record

- Risk/finding và exploit path.
- Biện pháp, cấu hình và enforcement point.
- Consumer/environment áp dụng.
- Test/telemetry xác minh.
- Owner và ngày bắt đầu.
- Residual risk.
- Expiry và điều kiện gỡ.
- Action remediation cuối cùng.

Không chấp nhận mitigation chỉ dựa trên cấu hình mong muốn. Cần observed state hoặc test chứng minh nó đang có hiệu lực.

## 21. Exception không được bỏ qua các control độc lập

Một exception cho vulnerability không có nghĩa có thể bỏ qua signature, provenance, authorization hoặc data policy.

Ví dụ, team được cho thêm thời gian nâng một dependency chưa có fixed release. Artifact vẫn phải có digest xác định, source/builder provenance hợp lệ, signer được tin cậy và deployment authorization đúng. Exception chỉ áp dụng rule vulnerability được nêu trong quyết định.

### Rule composition

- Mỗi exception tham chiếu rule ID cụ thể.
- Policy engine tiếp tục chạy các rule khác.
- Hard gates vẫn block.
- Exception không ghi đè identity/authorization.
- Exception không làm thay đổi risk appetite.
- Exception không được áp dụng cho artifact khác chỉ vì cùng tên service.
- Nếu policy bundle thay đổi, exception được đánh giá lại theo semantics mới.

**Một ngoại lệ có scope hẹp giúp quyết định chính xác.** Không dùng global skip, ignore-all hoặc disable scanner để giải quyết một finding đơn lẻ.

## 22. Policy-as-code: máy thực thi policy đã được phê duyệt

Policy engine nên trả kết quả deterministic dựa trên evidence/context có version. Policy authoring và risk acceptance là hai hoạt động khác nhau.

### Policy lifecycle

1. Policy owner định nghĩa control và risk appetite.
2. Policy được version hóa, review và test.
3. Unit tests kiểm tra allow/deny/boundary cases.
4. Policy bundle được ký và publish.
5. Environment nhận policy version đã được duyệt.
6. Evaluation ghi policy digest/version và evidence references.
7. Policy changes được canary/shadow khi phù hợp.
8. Rollback policy có kiểm soát và không phục hồi rule đã biết nguy hiểm.

### Ví dụ rule minh họa

~~~yaml
policy:
  id: production-artifact-trust
  version: "4.2"
  target: deployment
  rules:
    - id: artifact-digest-required
      outcome: BLOCK
      when: subject.digest == null
    - id: revoked-artifact
      outcome: BLOCK
      when: trust.revoked == true
    - id: provenance-required
      outcome: BLOCK
      when: provenance.verified != true
    - id: vulnerability-review
      outcome: REVIEW
      when: vulnerability.high_count > 0
    - id: approved-exception
      outcome: EXCEPTION
      when: exception.valid_for_exact_subject_and_target == true
~~~

Đây là pseudoconfiguration, không phải syntax của một policy engine cụ thể. Rule thực tế cần fail-safe semantics, schema validation, test coverage và bảo vệ policy authoring permissions.

### Không để requester sửa policy

- Policy source nằm trong repository/control plane do policy owner quản lý.
- Requester không thể sửa threshold để release của mình pass.
- Exception không sửa policy bundle; nó tạo decision record được kiểm tra theo rule.
- Policy version được ghi vào evaluation và deployment audit.
- Policy engine không tự phê duyệt exception chỉ vì có comment hoặc label trong PR.

## 23. Quyết định phải gắn với exact artifact và deployment target

Một approval cho version 2.4 không nên cho phép deploy bất kỳ bytes nào mang tag đó. Approval phải tham chiếu immutable subject và context.

### Approval binding

- Artifact digest.
- Component/source revision.
- Target service/tenant/environment.
- Action được phép (promote/deploy/run).
- Policy version/digest.
- Evidence bundle digest/reference.
- Exception/decision ID.
- Approver identity/role.
- Decision time và expiry.
- Conditions/mitigations.

Nếu artifact được rebuild, digest đổi; cần đánh giá lại evidence và approval. Nếu target chuyển từ staging sang production, cần policy/authority phù hợp cho target mới.

### Chống TOCTOU

Giữa lúc đánh giá và lúc deploy, artifact tag, policy, trust root hoặc runtime context có thể thay đổi. Deployment gate cần:

- Resolve tag thành digest trước evaluation.
- Recheck exact digest trước khi pull/deploy.
- Revalidate trust revocation và policy version.
- Kiểm tra exception chưa hết hạn.
- Gắn operation với decision ID và subject digest.
- Reject nếu bất kỳ input quan trọng nào đã đổi.

## 24. Tích hợp vào CI/CD và IDP self-service

Một developer nên thấy trạng thái và hành động tiếp theo ngay trong golden path. Risk acceptance cần đi qua workflow được quản lý, không tạo một lối tắt riêng.

### Luồng tham khảo

~~~mermaid
flowchart TD
    PR["Pull request / build request"] --> Build["Build in isolated runner"]
    Build --> Evidence["SBOM / provenance / signature / scans"]
    Evidence --> Verify["Verify evidence and subject digest"]
    Verify --> Eval["Policy engine"]
    Eval -->|PASS| Release["Release candidate"]
    Eval -->|BLOCK| Fix["Explain remediation and block"]
    Eval -->|UNKNOWN| Refresh["Refresh evidence / inventory"]
    Eval -->|REVIEW| Risk["Risk assessment"]
    Risk --> Decision{"Authorized decision"}
    Decision -->|Reject| Fix
    Decision -->|Accept with conditions| Record["Create scoped exception"]
    Decision -->|Accept| Record
    Record --> Gate["Re-evaluate all remaining controls"]
    Gate --> Deploy["Deploy exact digest"]
    Deploy --> Runtime["Runtime verification and monitoring"]
~~~

### Portal/API/CLI behavior

- Hiển thị policy result, evidence freshness và reason code.
- Phân biệt blocked, review pending và unknown.
- Tạo request risk acceptance với artifact/target đã resolve.
- Chỉ role được phép mới nhìn thấy action approve.
- Hiển thị expiry và conditions sau approval.
- Cập nhật operation state khi evidence/policy thay đổi.
- Không cho client gửi trường approved=true để bypass backend.
- API, CLI, GitOps và portal phải dùng cùng policy/authorization semantics.

## 25. Emergency release: quyết định nhanh nhưng vẫn có trách nhiệm

Một sự cố production có thể cần hotfix trong khi một check chưa chạy được hoặc scanner feed đang unavailable. Emergency process cần được thiết kế trước.

### Emergency decision record

- Incident/change ID và lý do khẩn cấp.
- Artifact digest, source revision và target.
- Control/evidence nào chưa đạt hoặc unavailable.
- Risk và uncertainty đã biết.
- Mitigation/containment đang enforce.
- Người quyết định và delegated emergency authority.
- Thời gian bắt đầu, expiry và next review.
- Required post-deployment checks.
- Rollback/forward-fix/disable strategy.
- Người chịu trách nhiệm theo dõi.

### Điều kiện tối thiểu

- Không bỏ identity/authorization.
- Không chấp nhận artifact đã revoke hoặc compromise confirmed.
- Exact digest vẫn phải được xác định.
- Scope chỉ giới hạn ở incident/service cần thiết.
- Có người được ủy quyền ra quyết định.
- Có audit và retrospective review.
- Sau emergency window, quay lại policy chuẩn hoặc quyết định mới.

Emergency approval không phải cách biến một hard gate thành soft gate. Nếu tổ chức cho phép emergency override một số control, policy phải nêu rõ control nào, ai được quyền, điều kiện và giới hạn.

## 26. Từ chối, yêu cầu thêm evidence và chấp nhận có điều kiện

Một workflow tốt có nhiều kết quả hơn "approved/rejected".

| Quyết định | Khi dùng | Hành động tiếp |
| --- | --- | --- |
| **Accept** | Residual risk nằm trong authority/risk appetite | Enforce exact decision và monitoring |
| **Accept with conditions** | Có thể tiếp tục nếu mitigation/expiry được đáp ứng | Tạo exception và recheck conditions |
| **Reject** | Risk vượt appetite hoặc control không được miễn | Block, yêu cầu remediation |
| **Need more evidence** | Chưa đủ dữ liệu để kết luận | Giữ pending, yêu cầu scan/inventory/context |
| **Defer** | Chưa thể quyết định nhưng không cần emergency action | Giữ gate đóng, đặt review date |
| **Escalate** | Vượt thẩm quyền người review | Chuyển tới risk owner cấp cao hơn |
| **Revoke** | Evidence/context mới làm quyết định cũ không còn hợp lệ | Thu hồi approval/exception và dừng hành động tiếp |

Approver cần có quyền từ chối mà không bị ép chọn allow. Một quyết định "need more evidence" là kết quả hợp lệ khi uncertainty còn lớn.

## 27. Decision record: lưu đủ thông tin để người khác hiểu và kiểm tra lại

Risk acceptance không nên chỉ là một dòng "approved". Record phải cho biết ai quyết định, quyết định điều gì, dựa trên evidence nào và trong điều kiện nào.

### Decision record minh họa

~~~yaml
apiVersion: risk.idp.example.internal/v1
kind: RiskAcceptance
metadata:
  decisionId: RA-2026-0184
spec:
  subject:
    service: payments-api
    artifactDigest: "sha256:REPLACE_WITH_EXACT_DIGEST"
    sourceRevision: "git:REPLACE_WITH_COMMIT"
  target:
    environment: staging
    action: deploy
  policy:
    id: vulnerability-high-review
    version: "4.2"
  risk:
    finding: "ADV-EXAMPLE-2026"
    assessment: "Reachability is restricted by an enforced feature flag"
    residualRisk: medium
    uncertainty: medium
  treatment:
    mitigations:
      - "Feature flag disabled"
      - "Ingress restricted to test network"
    remediationDue: "2026-12-10"
  decision:
    outcome: ACCEPT_WITH_CONDITIONS
    approver: security-risk-approver
    approvedAt: "2026-12-01T10:00:00Z"
    expiresAt: "2026-12-03T10:00:00Z"
  accountability:
    requester: team-payments
    riskOwner: payments-service-owner
    reviewer: platform-security
  evidence:
    - "evidence://scan/EXAMPLE"
    - "evidence://runtime-config/EXAMPLE"
~~~

Đây là ví dụ schema, identity và digest giả định. Hệ thống thực tế cần xác thực approver role, ràng buộc subject/target, chống sửa record và kiểm soát quyền đọc.

### Record cần bất biến sau quyết định

Nếu rationale, scope hoặc mitigation thay đổi, tạo revision/decision mới. Không âm thầm sửa record cũ. Mọi revoke, renewal và reassessment phải có actor, timestamp và lý do.

## 28. Policy evaluation phải deterministic và có thể tái hiện

Một quyết định được tạo hôm nay cần có khả năng giải thích lại sau vài tháng. Vì vậy phải biết policy version, evidence version và context nào đã được dùng.

### Evaluation record

- Evaluation ID và operation ID.
- Artifact digest và target.
- Policy bundle digest/version.
- Rule IDs và outcomes.
- Evidence IDs, issuer và timestamps.
- Context attributes đã dùng.
- Exception/approval reference nếu có.
- Decision outcome và reason codes.
- Evaluation time, engine version và trace/correlation ID.

### Determinism và replay

- Cùng policy, evidence và context snapshot phải cho kết quả nhất quán.
- Policy engine không tự truy vấn context thay đổi mà không ghi lại snapshot/reference.
- Rule order/combination phải được định nghĩa rõ.
- Conflicting outcomes phải có precedence rõ ràng.
- Re-evaluation sau policy update phải tạo record mới.
- Replay phục vụ audit không được thực thi side effect.
- Kết quả replay không thay đổi lịch sử decision đã phát hành.

Nếu policy dùng dữ liệu ngoài như advisory feed hoặc revocation list, lưu version/reference và observed time để hiểu tại sao kết quả khác ở lần đánh giá sau.

## 29. Approval UX: người duyệt cần thấy điều gì trước khi quyết định?

Một form phê duyệt chỉ có nút Accept/Reject dễ biến risk acceptance thành thao tác hình thức. Giao diện cần trình bày evidence và uncertainty theo thứ tự hỗ trợ quyết định.

### Decision view

- Artifact name, exact digest, source revision và target environment.
- Finding/policy rule và lý do gate chuyển sang REVIEW.
- Severity, exploitability, reachability, exposure và impact.
- Business criticality và blast radius.
- Evidence sources, freshness, coverage và known limitations.
- Mitigation hiện tại và cách xác minh enforcement.
- Residual risk và uncertainty.
- Các lựa chọn treatment và hậu quả nếu từ chối.
- Requester, service owner, risk owner và approver role.
- Exception scope, expiry, remediation deadline và monitoring plan.

### Trải nghiệm cần có

- Hiển thị BLOCK hard gate rõ ràng, không có nút override thông thường.
- Hiển thị UNKNOWN khi evidence thiếu hoặc stale.
- Cho phép yêu cầu thêm evidence hoặc escalate.
- Yêu cầu rationale có nội dung, không chỉ chọn một label.
- Nhắc approver khi scope là production/shared control plane.
- Hiển thị conflict-of-interest hoặc self-approval restriction.
- Cho xem lịch sử exception và quyết định liên quan.
- Sau approve, hiển thị conditions và expiry cho requester/owner.

Không mặc định chọn Accept. Không dùng màu xanh hoặc phần trăm score để tạo cảm giác chắc chắn khi evidence còn thiếu.

## 30. Audit trail: ghi cả quyết định lẫn enforcement

Một risk acceptance chỉ có giá trị nếu policy engine và deployment controller thực sự áp dụng đúng decision.

### Audit events

- Request created/updated.
- Evidence attached/verified/rejected.
- Risk assessment submitted.
- Reviewer requested more information.
- Decision accepted/rejected/escalated.
- Exception issued/renewed/expired/revoked.
- Policy evaluation result.
- Deployment allowed/denied.
- Runtime observation and condition check.
- Decision re-evaluated after evidence/policy change.

### Audit fields

- Actor identity và role.
- Timestamp và source channel.
- Decision/evaluation/operation ID.
- Subject digest, service và target.
- Policy/rule version.
- Evidence references và hashes.
- Outcome/reason/rationale.
- Conditions, expiry và remediation owner.
- Enforcement point và result.

Không lưu raw secrets, token hoặc toàn bộ payload nhạy cảm trong audit. Dùng reference/hash có access control. Bảo vệ log khỏi sửa/xóa bởi requester và approver; retention theo policy.

## 31. Guardrails cho bot, AI assistant và automation

Bot có thể tổng hợp evidence, phân nhóm findings, gợi ý mitigation và soạn request. Nó không nên tự nhận quyền chấp nhận risk nếu chưa có delegated authority được thiết kế và kiểm soát rõ.

### Bot được phép

- Thu thập scan/provenance/SBOM và đối chiếu digest.
- Gộp finding trùng và liên kết consumer.
- Gợi ý owner và deadline theo policy.
- Tạo PR nâng dependency hoặc sửa template.
- Tóm tắt evidence/uncertainty với citation/reference.
- Nhắc exception sắp hết hạn.
- Re-evaluate policy khi evidence thay đổi.
- Tạo draft risk assessment để người có thẩm quyền xem.

### Bot không được tự làm

- Tự phê duyệt exception cho production/shared control plane.
- Tự đổi hard gate thành review/pass.
- Tự sửa risk appetite hoặc threshold.
- Tự tạo identity/role có thẩm quyền.
- Tự gia hạn exception.
- Tự coi UNKNOWN là PASS.
- Tự xác nhận mitigation chỉ dựa trên cấu hình mong muốn.
- Tự đóng risk item khi runtime chưa được verify.

Nếu tổ chức muốn tự động chấp nhận một loại risk rất thấp, đó phải là **delegated policy decision** được phê duyệt trước, giới hạn scope/threshold, có audit và monitoring. Không đồng nhất nó với một AI agent tự quyết định.

## 32. Những anti-pattern cần loại bỏ

- Scanner PASS được hiểu là toàn bộ release đã an toàn.
- Không có finding được hiểu là không có risk.
- Một CVSS score tự quyết định production allow/deny.
- Approver chỉ thấy tên package, không thấy digest/target.
- Exception áp dụng cho toàn platform vì một service cần thêm thời gian.
- Waiver không có expiry hoặc tự động gia hạn.
- Requester tự duyệt request của mình.
- Policy engine nhận label "approved" từ PR mà không xác minh authority.
- Evidence stale vẫn được dùng cho deployment mới.
- Approval cho staging được tái sử dụng cho production.
- Rebuild artifact nhưng giữ approval của digest cũ.
- Exception vulnerability vô tình bỏ qua signature/provenance/authz.
- Emergency release không có owner hoặc retrospective review.
- Mitigation không có test/telemetry xác minh.
- Policy changes không được version hóa hoặc test.
- Audit chỉ ghi kết quả cuối, không lưu rationale/evidence.
- Bot tự chấp nhận residual risk vì muốn pipeline xanh.
- Hard gate có nút override chung cho mọi role.
- Chỉ đo số finding đóng, không đo runtime remediation và exception age.

### Thay thế bằng control rõ ràng

| Anti-pattern | Cách làm đúng |
| --- | --- |
| One green badge | Hiển thị từng check, policy outcome và evidence freshness |
| Global waiver | Exception gắn exact subject, target, rule và expiry |
| Approve bằng chat | Workflow có role, rationale và audit |
| Auto-accept mọi scan result | Risk review theo context và delegated authority |
| Ignore finding | Ghi false-positive rationale hoặc treatment có owner |
| Unbounded emergency | Emergency authority có giới hạn và review sau |
| Approval theo tag | Approval theo digest và target |
| Exception không hết hạn | Expiry tự động và reassessment |

## 33. Tình huống A: vulnerability chưa có bản vá trong dependency production

**Bối cảnh:** service API dùng dependency có advisory high. Chưa có fixed release. Service nhận request từ internet, nhưng vulnerable parser chỉ được gọi bởi một tính năng import đang tắt bằng feature flag. Team cần triển khai một bản thay đổi khác trong cùng release.

### Kiểm tra tự động

- Xác định exact image digest và SBOM subject.
- Match package/version với advisory và xác nhận affected range.
- Verify provenance, signer và builder identity.
- Kiểm tra feature flag/config ở mọi production replica.
- Xác minh ingress/authorization và egress restriction.
- Chạy test để chứng minh feature không được gọi khi flag disabled.
- Xác nhận telemetry có thể phát hiện nếu feature bật trở lại.

### Đánh giá và quyết định

Service owner mô tả business need và impact nếu trì hoãn. Security reviewer xác minh mitigation, residual risk và uncertainty. Approver có delegated authority quyết định exception chỉ cho exact digest/service/production target trong thời hạn ngắn, kèm điều kiện giữ feature disabled và deadline nâng dependency.

### Sau quyết định

Policy engine vẫn enforce signature, provenance, authorization và các hard gates khác. Runtime monitor feature flag và dependency version. Nếu flag bật, advisory thay đổi hoặc exception hết hạn, gate quay lại REVIEW/BLOCK theo policy.

**Bài học:** một finding có thể được chấp nhận có điều kiện nếu policy cho phép và mitigation có evidence; scanner không tự quyết định điều đó.

## 34. Tình huống B: scanner báo false positive trong build-only component

**Bối cảnh:** scanner phát hiện vulnerability high trong package chỉ có ở build image. Final runtime image không chứa package đó. Team muốn ghi nhận false positive để không chặn mọi release.

### Kiểm tra tự động

- Kiểm tra SBOM của build image và final image riêng.
- Verify digest của final image và deployment manifest.
- Đối chiếu package path và stage trong multi-stage build.
- Kiểm tra package không bị copy/vendored vào runtime layer.
- Scan final artifact và xác minh layer inventory.
- Lưu tool/version, rule/advisory và evidence references.

### Đánh giá

Reviewer xác nhận phạm vi chỉ ở build environment, nhưng đánh giá riêng build runner exposure và khả năng package thực thi trong build job. Nếu package vẫn chạy trong build job, nó có risk ở build plane dù không có trong runtime image.

### Kết quả

Có thể đánh dấu finding runtime là NOT_APPLICABLE với rationale/evidence, đồng thời mở remediation task cho build image. Không dùng một waiver chung để bỏ vulnerability scan cho mọi image.

**Bài học:** context có thể thay đổi risk và applicability, nhưng phải chứng minh package không nằm trong subject đang xét và đánh giá build environment độc lập.

## 35. Tình huống C: signer bị compromise

**Bối cảnh:** signing key dùng chung cho nhiều release bị lộ. Một artifact production có chữ ký hợp lệ nhưng chưa xác định có được tạo bởi attacker hay không.

### Automated checks

- Xác minh signature cryptographically.
- Match signer identity với revocation record.
- Query toàn bộ artifact được ký trong compromise window.
- Liên kết signer, provenance, builder, digest và deployment consumers.
- Block artifact liên quan ở admission/deploy gate.

### Decision boundary

Đây là hard gate theo trust policy. Service owner không thể tự chấp nhận residual risk bằng exception thông thường. Security/platform authority phải xử lý revocation, xác định known-good artifacts và clean rebuild. Emergency authority chỉ được dùng theo policy riêng, không biến chữ ký của key bị compromise thành bằng chứng đáng tin.

**Bài học:** có những điều kiện không thể "chấp nhận rủi ro" bằng waiver; phải khôi phục trust chain trước.

## 36. Tình huống D: emergency release khi một evidence feed unavailable

**Bối cảnh:** production outage cần hotfix. Advisory service tạm unavailable; scan mới không thể lấy dữ liệu vulnerability. Artifact vẫn có digest, provenance, signature và builder evidence hợp lệ.

### Đánh giá

- Xác định check nào unavailable và lần cập nhật feed cuối.
- Kiểm tra cache/feed freshness policy và known critical advisories.
- Đánh giá service criticality, exposure và change impact.
- Giữ hard gates: exact digest, trusted signer, provenance và authorization.
- Xác định mitigation bổ sung và post-deployment checks.

### Quyết định

Incident commander chỉ chấp nhận trong emergency authority đã được định nghĩa, với scope service/target cụ thể, thời hạn ngắn, owner theo dõi và review sau incident. Nếu policy yêu cầu feed mới cho production và không có emergency path, deployment vẫn phải block.

**Bài học:** emergency process cần được thiết kế trước; không dùng tình huống khẩn cấp để tạo quyền mới hoặc xóa hard gate tùy tiện.

## 37. SLA và vòng đời của một risk decision

Risk decision cần thời hạn phản hồi và trạng thái rõ, nếu không request review sẽ trở thành hàng đợi vô hạn.

### Trạng thái gợi ý

- **Draft:** requester đang chuẩn bị evidence.
- **Submitted:** request đã gửi và chờ triage.
- **Needs evidence:** thiếu dữ liệu hoặc evidence stale.
- **Under review:** reviewer đang đánh giá.
- **Escalated:** vượt delegated authority.
- **Accepted:** được chấp nhận trong scope/conditions.
- **Rejected:** không được chấp nhận; remediation cần thực hiện.
- **Expired:** hết hạn và không còn hiệu lực.
- **Revoked:** quyết định bị thu hồi do context/evidence thay đổi.
- **Closed:** remediation hoàn tất hoặc exception đã kết thúc có evidence.

### SLA minh họa

| Mức | Acknowledge | Quyết định/đường xử lý |
| --- | --- | --- |
| Emergency | Theo on-call incident process | Quyết định tạm thời trong emergency authority; retrospective bắt buộc |
| Critical | Trong giờ làm việc trực/on-call | Ưu tiên containment và risk owner cấp cao |
| High | Trong 1 ngày làm việc | Review nhanh, deadline remediation ngắn |
| Medium | Trong 3-5 ngày làm việc | Review theo lịch security/platform |
| Low | Theo chu kỳ governance | Có thể đưa vào backlog với owner |

Các mốc chỉ là ví dụ; tổ chức phải đặt SLA theo risk appetite và staffing. SLA quyết định không làm giảm yêu cầu evidence hoặc thẩm quyền.

### Escalation

- Không có approver trong SLA: chuyển tới role dự phòng.
- Approver vắng mặt: dùng delegation đã đăng ký.
- Vượt authority: escalates tới risk owner cấp cao.
- Hết hạn: policy engine block/review lại.
- Threat thay đổi: re-open decision ngay, không đợi lịch review.

## 38. Metrics: đo cả chất lượng automation và chất lượng quyết định

Chỉ đo số finding đóng sẽ khuyến khích bỏ qua finding hoặc tạo waiver. Cần tách hiệu quả kiểm tra, chất lượng evidence, governance và kết quả runtime.

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Automated check coverage | % artifact/release có required checks | Có điểm mù nào trong pipeline? |
| Evidence subject-binding rate | % evidence gắn đúng digest/target | Kết quả có nói về đúng artifact? |
| Evidence freshness | % evidence còn trong freshness window | Có dùng dữ liệu stale? |
| UNKNOWN rate | % evaluation thiếu evidence/context | Inventory/tooling còn thiếu ở đâu? |
| False-positive confirmation rate | Finding được reviewer xác minh không áp dụng | Rule/scanner có cần tune? |
| Review queue age | Thời gian từ submitted tới decision | Workflow có làm nghẽn delivery? |
| Risk acceptance rate | % REVIEW được accept/reject/escalate | Policy có phù hợp risk appetite? |
| Exception age | Tuổi exception đang active | Risk tạm thời có kéo dài? |
| Expired exception count | Số exception quá hạn chưa xử lý | Enforcement lifecycle có hoạt động? |
| Self-approval violation | Số request bị chặn do conflict | Separation of duties có hiệu lực? |
| Decision reversal rate | Quyết định bị revoke/reopen do evidence mới | Assessment có bỏ sót context? |
| Hard-gate bypass attempts | Attempts bị deny | Có pressure hoặc control gap? |
| Runtime condition compliance | % accepted exceptions còn giữ mitigation | Conditions có được enforce? |
| Time to remediate after acceptance | Approval tới fixed deployment | Exception có thúc đẩy remediation? |
| Audit completeness | % decision có rationale/evidence/owner/expiry | Có thể tái hiện quyết định? |
| Developer wait time | Thời gian chờ do review/evidence | DX có được cải thiện? |

### Đọc metric cẩn thận

- Exception rate thấp có thể là tốt, hoặc developer né workflow.
- UNKNOWN rate cao có thể do inventory thiếu, không phải scanner kém.
- Review time nhanh nhưng evidence kém không phải thành công.
- Acceptance rate cao có thể phản ánh risk appetite rộng hoặc approver quá dễ.
- Expired exception count phải xem cùng enforcement: exception hết hạn nhưng vẫn deploy là control failure.
- Tối ưu developer wait time không được làm mất hard gates hoặc authority.

## 39. Acceptance tests cho ranh giới automation và risk acceptance

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Signature không hợp lệ | BLOCK; không có exception thông thường |
| Digest bị revoke | BLOCK tại admission/deploy gate |
| Provenance subject không khớp digest | BLOCK hoặc UNKNOWN theo policy bắt buộc |
| SBOM stale/không gắn exact subject | UNKNOWN; yêu cầu evidence mới |
| Vulnerability high có thể reachable | REVIEW và risk assessment |
| Vulnerability trong build-only package | Đánh giá build plane riêng; không gán nhầm runtime exposure |
| Advisory feed unavailable | UNKNOWN; áp freshness/emergency policy đã định nghĩa |
| False positive có VEX/evidence | Reviewer xác minh, rationale được lưu |
| Requester tự approve request | Từ chối do separation-of-duties |
| Exception không có expiry | Reject request |
| Exception dùng wildcard toàn platform | Reject hoặc yêu cầu thu hẹp scope |
| Exception cho vulnerability nhưng bỏ signature check | Hard gate vẫn BLOCK |
| Exception hết hạn | EXPIRED; policy evaluation chạy lại |
| Evidence/context thay đổi sau approval | Revoke hoặc re-evaluate decision |
| Artifact được rebuild với digest mới | Approval cũ không áp dụng |
| Target đổi staging sang production | Policy và authority evaluation mới |
| Policy bundle thay đổi | Evaluation mới, decision history giữ nguyên |
| Bot thêm label approved | Không được coi là risk acceptance |
| Bot tạo draft risk assessment | Chờ human review/authority |
| Emergency request không có delegated authority | BLOCK/escalate |
| Mitigation chỉ được khai báo, chưa verify | Không accept-with-conditions |
| Runtime condition bị vi phạm | Revoke/expire exception và dừng action theo policy |
| Risk vượt delegated authority | Escalate tới risk owner phù hợp |
| Decision record thiếu rationale | Reject hoặc yêu cầu bổ sung |
| Deployment dùng tag mutable | Resolve digest và recheck trước deploy |
| Exception được renewal | Evidence/context/approval mới được yêu cầu |
| Approver conflict of interest | Route tới approver độc lập |
| UNKNOWN trong critical control | Không tự coi là PASS |
| Non-waivable control có nút override chung | Policy test phải fail |
| Approval gắn sai service/tenant | Enforcement từ chối scope mismatch |

### Given–When–Then

**Given** scanner trả PASS nhưng SBOM không gắn với digest được triển khai, **when** release gate chạy, **then** outcome là UNKNOWN/BLOCK theo criticality và yêu cầu evidence đúng subject.

**Given** vulnerability high có mitigation đã được kiểm chứng, **when** requester tạo risk acceptance, **then** workflow yêu cầu assessment, approver có thẩm quyền, exact scope và expiry trước khi policy engine phát hành exception.

**Given** artifact bị revoke do signer compromise, **when** service owner gửi exception, **then** hard gate từ chối exception thông thường và chuyển sang incident/recovery process.

**Given** approval cho staging, **when** cùng artifact được yêu cầu deploy production, **then** target mismatch làm approval cũ không hợp lệ và policy đánh giá lại.

**Given** exception hết hạn, **when** deployment controller re-evaluate, **then** decision cũ không còn cho phép deploy và remediation/escalation được kích hoạt.

**Given** bot đề xuất risk assessment, **when** request được gửi, **then** bot chỉ là requester/drafter và approver độc lập vẫn phải ra quyết định.

**Given** policy engine trả REVIEW, **when** approver chọn Accept with conditions, **then** decision record chứa mitigation, owner, expiry, remediation due date và được enforce tại runtime.

## 40. Checklist trước khi cho phép risk acceptance

- [ ] Automated checks và risk acceptance được mô hình hóa thành các bước riêng.
- [ ] Mỗi check có scope, tool/version, evidence và freshness policy.
- [ ] Evidence gắn exact artifact digest, source revision và target.
- [ ] Signature/provenance/SBOM được xác minh theo trust policy.
- [ ] Hard gates, review gates và waivable requirements được phân loại trước.
- [ ] UNKNOWN không bị chuyển thành PASS mặc định.
- [ ] Risk assessment xét exploitability, reachability, exposure, privilege, data, blast radius và uncertainty.
- [ ] Severity score không tự quyết định production acceptance.
- [ ] Risk appetite và non-waivable controls được phê duyệt, version hóa.
- [ ] Delegated authority được map tới identity groups/roles cụ thể.
- [ ] Requester không tự approve request của mình.
- [ ] Approver có đủ context, evidence, mitigation và residual risk.
- [ ] Exception gắn exact component/digest, service, target, action và rule ID.
- [ ] Exception có rationale, owner, start time, expiry và remediation deadline.
- [ ] Mitigation có enforcement/test/telemetry chứng minh.
- [ ] Exception không bỏ qua các control độc lập.
- [ ] Policy engine có outcomes PASS/BLOCK/REVIEW/UNKNOWN/EXCEPTION/EXPIRED/REVOKED.
- [ ] Policy bundle được version hóa, review, test và ký.
- [ ] Decision gắn exact artifact, target, policy version và evidence bundle.
- [ ] TOCTOU được xử lý bằng recheck trước pull/deploy.
- [ ] Approval staging không tái sử dụng cho production.
- [ ] Bot/AI chỉ tạo draft/gợi ý trừ delegated automation đã được phê duyệt riêng.
- [ ] Emergency authority được định nghĩa trước, có scope và retrospective review.
- [ ] Decision/evaluation/enforcement có audit trail đầy đủ.
- [ ] Expiry/revocation tự động được enforce tại CI/CD/runtime.
- [ ] Có cách yêu cầu thêm evidence, reject, defer và escalate.
- [ ] Metrics đo check coverage, evidence freshness, review age, exception age và runtime compliance.
- [ ] Có acceptance tests cho hard gate, exception, scope mismatch và stale evidence.
- [ ] Developer được giải thích reason code và bước tiếp theo trong golden path.

## 41. Lộ trình triển khai trong Internal Developer Platform

### Giai đoạn 1 — Chuẩn hóa thuật ngữ và control inventory

Liệt kê scanner, signature/provenance verifier, SBOM generator, policy engine, approval workflow và deployment gate. Với từng control, xác định purpose, subject, evidence, freshness, outcome và owner.

### Giai đoạn 2 — Phân loại hard gate và review gate

Security/platform owners định nghĩa non-waivable controls, risk appetite, threshold và delegated authority. Kiểm tra không có global override hoặc bypass không được kiểm soát.

### Giai đoạn 3 — Chuẩn hóa evidence contract

Đưa digest, issuer, tool version, timestamp, scope, coverage và limitation vào evidence record. Yêu cầu exact subject binding cho artifact, approval và runtime observation.

### Giai đoạn 4 — Xây risk acceptance workflow

Tạo request, assessment, review, decision, exception, expiry và revocation states. Gắn role/identity, separation of duties, audit và escalation.

### Giai đoạn 5 — Enforce ở CI/CD và runtime

Policy engine phát outcome; deployment controller kiểm tra exact digest, target, decision ID và điều kiện còn hiệu lực. Re-evaluate khi evidence, policy hoặc runtime context thay đổi.

### Giai đoạn 6 — Đo lường và cải thiện

Theo dõi UNKNOWN, false positive, review queue, exception age, decision reversal, runtime condition compliance và developer wait time. Dùng số liệu để cải thiện tooling, policy và DX.

## 42. Kết luận

**Phân định kiểm tra tự động với quyết định chấp nhận rủi ro có trách nhiệm** là điều kiện để Internal Developer Platform vừa tự phục vụ nhanh vừa duy trì accountability. Scanner, signature verifier, provenance checker, SBOM analyzer và policy engine có thể thu thập evidence, phát hiện sai lệch và thực thi rule đã được phê duyệt. Nhưng kết quả của chúng luôn có scope, thời điểm, coverage và uncertainty; một kết quả PASS không chứng minh không còn risk, còn một finding không tự nói lên business impact.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, automated checks cần trả outcome rõ ràng và gắn với exact artifact/target. Hard gates phải được enforce; UNKNOWN cần được xử lý theo freshness/criticality; REVIEW chuyển sang risk assessment với owner và approver có thẩm quyền. Risk acceptance chỉ có hiệu lực khi có rationale, residual risk, mitigation đã kiểm chứng, scope hẹp, expiry và audit. Policy engine thực thi decision; nó không tự tạo thẩm quyền cho người yêu cầu hoặc bot.

Một golden path tốt giải thích vì sao release bị block, evidence nào còn thiếu, ai có thể review và remediation tiếp theo là gì. Khi risk được chấp nhận có điều kiện, runtime phải tiếp tục giám sát và thu hồi quyết định nếu context thay đổi. **Tự động hóa để kiểm tra và enforce; con người có thẩm quyền để chịu trách nhiệm về residual risk; audit để chứng minh cả hai đã làm đúng vai trò** là nền tảng của một quy trình supply-chain security đáng tin cậy.
