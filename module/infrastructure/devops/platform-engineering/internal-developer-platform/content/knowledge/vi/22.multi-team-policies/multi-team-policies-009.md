# Đối chiếu bằng chứng tuân thủ với trạng thái thực tế

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi nhiều nhóm cùng sử dụng nền tảng, mỗi service, environment và tài nguyên dùng chung phải tuân theo các chính sách về bảo mật, quyền truy cập, backup, logging, network, artifact và vận hành. Platform team cần biết những yêu cầu đó có được đáp ứng trong hệ thống đang chạy hay không.

Bằng chứng tuân thủ (compliance evidence) có thể đến từ IaC, pipeline, cloud API, Kubernetes, identity provider, secret manager, vulnerability scanner, audit log, observability hoặc xác nhận của owner. Tuy nhiên, một tài liệu hoặc báo cáo cho thấy cấu hình đã đúng tại thời điểm tạo ra không bảo đảm cấu hình hiện tại vẫn đúng. Một pipeline có thể đã kiểm tra image trước khi phát hành, nhưng image đang chạy có thể đã được thay thế; một manifest có thể khai báo encryption, nhưng volume thực tế có thể được tạo từ cấu hình khác; một danh sách thành viên có thể đã được xuất trước khi nhân sự chuyển team.

Đối chiếu bằng chứng với trạng thái thực tế là quá trình liên kết từng yêu cầu kiểm soát với dữ liệu có nguồn gốc, thời điểm và phạm vi rõ ràng, sau đó so sánh kết quả kiểm tra với trạng thái quan sát được của tài nguyên. IDP cần nhận biết bằng chứng còn hiệu lực hay đã cũ, phát hiện drift, chỉ ra phần chưa có dữ liệu và giao việc khắc phục cho đúng owner. Kết quả phải có thể giải thích và truy vết để các team hiểu vì sao một service được đánh giá compliant, non-compliant, unknown hoặc exempt.

## 1. Phân biệt policy, control, assertion và evidence

Các khái niệm này có quan hệ nhưng không giống nhau:

- **Policy:** quy tắc tổ chức đặt ra, ví dụ dữ liệu production phải được mã hóa khi lưu trữ.
- **Control:** cơ chế hoặc hoạt động cụ thể nhằm đáp ứng policy, ví dụ storage encryption phải được bật trên mọi volume thuộc production.
- **Assertion:** mệnh đề có thể kiểm tra, ví dụ volume X đang dùng encryption key được tổ chức phê duyệt.
- **Evidence:** dữ liệu có nguồn gốc dùng để đánh giá assertion, ví dụ response từ cloud API kèm resource ID và timestamp.
- **Observed state:** trạng thái hệ thống được thu thập tại một thời điểm.
- **Evaluation result:** kết quả đánh giá evidence và observed state theo control, ví dụ pass, fail, unknown hoặc not applicable.

Ví dụ policy “mọi service production phải có backup” cần được phân rã thành các assertion rõ:

1. Service được phân loại là production.
2. Database hoặc volume chứa dữ liệu có backup policy phù hợp.
3. Backup job đang hoạt động và lần chạy gần nhất thành công.
4. Retention đáp ứng yêu cầu.
5. Restore test được thực hiện theo chu kỳ.
6. Owner và recovery procedure đã được khai báo.

Một ảnh chụp màn hình của trang backup policy chỉ chứng minh một phần. Nó không tự chứng minh backup gần nhất thành công hoặc dữ liệu có thể restore. Control phải chỉ rõ bằng chứng nào đủ để kiểm tra từng assertion.

## 2. Xác định phạm vi và đối tượng cần đối chiếu

Trước khi đánh giá, IDP cần biết control áp dụng cho tài nguyên nào và thuộc team nào. Phạm vi có thể bao gồm:

- Organization, business unit hoặc tenant.
- Team và service.
- Environment như development, staging hoặc production.
- Cloud account, project, subscription hoặc region.
- Cluster, namespace và workload.
- Repository, pipeline, artifact và registry.
- Database, storage, queue và secret.
- Identity, service account và nhóm quyền.
- Shared platform capability dùng chung cho nhiều service.

Không nên đánh giá một service chỉ theo metadata của service nếu control thực tế áp dụng tới các tài nguyên phụ thuộc. Ví dụ, yêu cầu encryption có thể bao gồm database, object storage, volume, backup và snapshot. Yêu cầu least privilege có thể cần xét cả user, workload identity, CI runner và provider role.

Mỗi đối tượng nên có định danh ổn định, owner, scope, lifecycle và quan hệ dependency. Nếu service catalog ghi owner team nhưng cloud resource thiếu tag hoặc không thể liên kết với service, kết quả cần thể hiện coverage gap thay vì tự suy ra quyền sở hữu.

## 3. Xây dựng control catalog có thể đánh giá

Control catalog mô tả các yêu cầu tuân thủ dưới dạng có thể áp dụng nhất quán giữa các team.

Một control definition nên có:

- Control ID và tên ổn định.
- Policy hoặc mục tiêu mà control hỗ trợ.
- Mô tả yêu cầu và lý do.
- Scope và loại resource áp dụng.
- Assertion hoặc điều kiện cần kiểm tra.
- Nguồn evidence được chấp nhận.
- Phương pháp đánh giá.
- Tần suất hoặc freshness requirement.
- Mức độ nghiêm trọng khi không đạt.
- Owner của control và remediation guidance.
- Ngoại lệ được phép và điều kiện phê duyệt.

Ví dụ control:

~~~yaml
control:
  id: STORAGE-ENCRYPTION-001
  title: Production storage must be encrypted
  scope:
    environments:
      - production
    resourceTypes:
      - block-volume
      - object-storage
      - database
      - backup
  assertions:
    - field: encryption.enabled
      operator: equals
      expected: true
    - field: encryption.keyClass
      operator: in
      expected:
        - organization-managed
        - approved-provider-managed
  evidence:
    sources:
      - cloud-resource-inventory
      - storage-provider-api
    maxAge: 15m
  severity: high
~~~

Đây là ví dụ cấu trúc. Schema thực tế cần quy định đơn vị thời gian, cách chuẩn hóa field và semantics của từng operator. Control ID nên ổn định ngay cả khi nội dung hoặc implementation được version hóa.

## 4. Ánh xạ control với nguồn evidence

Một control có thể cần nhiều nguồn dữ liệu để đưa ra kết luận. Không nên phụ thuộc vào một báo cáo duy nhất nếu báo cáo đó chỉ phản ánh một lớp của hệ thống.

| Control | Nguồn evidence | Trạng thái cần xác minh |
|---|---|---|
| Storage encryption | Cloud/storage API, IaC | Tài nguyên thực tế đang mã hóa |
| Least privilege | IAM provider, identity directory, access review | Principal và policy đang có hiệu lực |
| Image vulnerability | Registry scanner, runtime inventory | Image đang chạy đã được scan theo policy |
| Backup | Backup provider, job history, restore test | Backup thành công và có thể phục hồi |
| Audit logging | Cloud audit config, log pipeline health | Sự kiện được phát và lưu đúng nơi |
| Network isolation | Network policy, firewall/security group API | Đường truy cập thực tế bị giới hạn |
| Artifact provenance | Build attestation, registry digest, deployment record | Artifact đang chạy khớp artifact đã xác minh |
| Secret rotation | Secret manager version, workload acknowledgment | Consumer đã nạp version mới |
| Owner assignment | Service catalog, resource tags, team directory | Tài nguyên có owner hiện hành |

Evidence từ IaC có thể cho biết trạng thái mong muốn; provider API cho biết cấu hình đang tồn tại; runtime telemetry cho biết hành vi thực tế. Ba nguồn có thể khác nhau. Control nên xác định nguồn nào có thẩm quyền cho từng assertion và cách giải quyết khi chúng mâu thuẫn.

## 5. Phân biệt desired state và observed state

Desired state mô tả cấu hình mà tổ chức muốn hệ thống đạt được. Nó thường được thể hiện trong IaC, GitOps repository, package manifest, template hoặc policy.

Observed state là trạng thái thu thập từ hệ thống thực tế như cloud API, Kubernetes API, IAM, database, registry hoặc runtime agent.

Ví dụ:

- Desired state: database production bật encryption và backup mỗi giờ.
- Observed state: encryption đang bật, nhưng backup policy hiện tại chạy mỗi 24 giờ.
- Evaluation: assertion encryption pass; assertion backup frequency fail.

Không nên kết luận toàn bộ control pass chỉ vì file IaC có cấu hình mong muốn. IaC có thể chưa được apply, apply thất bại hoặc tài nguyên đã bị thay đổi thủ công sau đó.

Ngược lại, observed state hiện tại có thể đúng nhưng thiếu bằng chứng về quy trình hoặc nguồn gốc. Ví dụ, image đang chạy không có vulnerability critical nhưng không có attestation chứng minh image đã đi qua pipeline phát hành được phê duyệt. Khi đó, control về vulnerability status và control về supply-chain provenance cần được đánh giá riêng.

## 6. Đối chiếu theo từng assertion thay vì một cờ compliant chung

Một service có thể đạt một số control và không đạt các control khác. Không nên gom tất cả thành một cờ boolean duy nhất nếu người dùng cần biết chính xác vấn đề.

Một evaluation record nên có:

- Control ID và control version.
- Subject/resource ID.
- Scope và environment.
- Assertion ID.
- Expected value và observed value.
- Evidence reference và source.
- Collection timestamp.
- Evaluation timestamp.
- Result và severity.
- Reason code.
- Remediation hoặc owner.
- Exception reference nếu có.

Ví dụ:

~~~json
{
  "controlId": "STORAGE-ENCRYPTION-001",
  "controlVersion": "2.1",
  "resourceId": "db-prod-orders",
  "assertionId": "encryption.enabled",
  "expected": true,
  "observed": true,
  "result": "pass",
  "evidence": {
    "source": "cloud-resource-inventory",
    "collectedAt": "2026-12-01T08:15:00Z",
    "reference": "evidence-7821"
  },
  "evaluatedAt": "2026-12-01T08:15:04Z"
}
~~~

Không đưa secret, token hoặc payload nhạy cảm vào evaluation record. Record nên tham chiếu tới evidence object được bảo vệ theo quyền truy cập.

## 7. Đánh giá freshness và thời hạn hiệu lực của evidence

Evidence luôn gắn với thời điểm. Một bằng chứng đúng ở thời điểm T có thể không còn phản ánh trạng thái tại T+1.

Freshness requirement nên phụ thuộc vào loại control:

- IAM membership hoặc privileged role có thể cần cập nhật thường xuyên.
- Network rule và storage encryption cần kiểm tra sau mỗi thay đổi và quét định kỳ.
- Backup status có thể cập nhật theo từng lần chạy.
- Restore test có thể có chu kỳ dài hơn nhưng cần hạn rõ.
- Training hoặc policy acknowledgment có thể dùng thời hạn theo quy định.
- Artifact scan cần gắn với digest cụ thể; scan cũ không tự áp dụng cho image mới.

Mỗi control nên quy định max age hoặc trigger refresh. Khi evidence quá hạn, kết quả nên chuyển thành unknown hoặc stale theo policy, không tiếp tục hiển thị pass vô thời hạn.

Ví dụ, nếu evidence IAM được thu thập 24 giờ trước nhưng quyền production có thể thay đổi bất cứ lúc nào, một quyết định truy cập nhạy cảm không nên dựa trên snapshot đó. Có thể cần truy vấn trực tiếp provider hoặc dùng event-driven invalidation.

## 8. Xác định trạng thái kết quả: pass, fail, unknown và not applicable

Một hệ thống đánh giá cần phân biệt rõ các kết quả:

- **Pass:** có evidence đủ mới và đáng tin cậy chứng minh assertion đạt.
- **Fail:** evidence đáng tin cậy cho thấy assertion không đạt.
- **Unknown:** không có đủ evidence, nguồn lỗi, dữ liệu stale hoặc không thể liên kết resource.
- **Not applicable:** control không áp dụng theo scope đã được định nghĩa và có lý do.
- **Exception:** control áp dụng nhưng có ngoại lệ được phê duyệt, còn hiệu lực và có điều kiện bù trừ.

Không nên coi unknown là pass. Không có bằng chứng backup thất bại không có nghĩa backup thành công. Tương tự, không tìm thấy workload trong một inventory lỗi không chứng minh workload đã bị xóa.

Not applicable cũng cần được kiểm soát. Chỉ dùng khi scope thực sự không áp dụng, ví dụ control về public ingress không áp dụng cho một resource không có network endpoint. Không dùng N/A để che giấu dữ liệu thiếu hoặc thiếu owner.

## 9. Kết hợp kiểm tra cấu hình và runtime

Một control có thể cần nhiều lớp xác minh:

1. **Source configuration:** IaC hoặc manifest khai báo cấu hình mong muốn.
2. **Provisioned resource:** provider API xác nhận tài nguyên được tạo với cấu hình đó.
3. **Runtime state:** workload hoặc agent xác nhận đang chạy đúng cấu hình.
4. **Operational behavior:** log, metric hoặc test chứng minh hành vi.
5. **Process evidence:** approval, change record hoặc review chứng minh quy trình được tuân thủ.

Ví dụ, yêu cầu service sử dụng TLS có thể kiểm tra certificate config trong IaC, endpoint certificate thực tế, handshake từ client đại diện và expiration monitoring. Một cấu hình đúng trong repository chưa đủ nếu endpoint đang phục vụ certificate khác.

Tuy nhiên, không phải control nào cũng cần tất cả lớp. Control catalog nên xác định mức evidence cần thiết theo rủi ro để tránh thu thập dư thừa và làm tăng chi phí.

## 10. Kiểm tra evidence theo nguồn có thẩm quyền

Mỗi nguồn evidence có giới hạn và độ tin cậy khác nhau:

| Nguồn | Điểm mạnh | Giới hạn |
|---|---|---|
| Git/IaC | Lịch sử thay đổi và desired state | Không chứng minh đã apply |
| Cloud API | Cấu hình resource thực tế | Có thể không biết hành vi ứng dụng |
| Kubernetes API | Trạng thái workload và policy trong cluster | Không bao quát hệ thống ngoài cluster |
| Identity provider | Principal, group và authentication event | Claim hoặc snapshot có thể trễ |
| CI/CD | Test, approval và build record | Không chứng minh artifact đó đang chạy |
| Registry | Digest, scan và signature | Không chứng minh deployment đang dùng digest đó |
| Observability | Hành vi và tình trạng runtime | Sampling, retention và instrumentation có thể thiếu |
| Human attestation | Xác nhận nghiệp vụ hoặc kiểm tra thủ công | Cần owner, thời điểm và bằng chứng hỗ trợ |

Nguồn có thẩm quyền cần được định nghĩa theo assertion. Ví dụ, Git là nguồn phù hợp cho desired configuration; cloud API là nguồn phù hợp cho storage encryption thực tế; backup provider là nguồn phù hợp cho lần chạy backup; restore test là bằng chứng cho khả năng phục hồi.

Không nên dùng một nguồn chung làm nguồn sự thật cho mọi control.

## 11. Xử lý dữ liệu thiếu, stale và mâu thuẫn

Reconciliation cần phát hiện khi nguồn dữ liệu không đầy đủ hoặc không nhất quán.

Các tình huống:

- IaC khai báo encryption bật nhưng provider API báo tắt.
- Service catalog ghi owner team A nhưng resource tag ghi team B.
- CI pipeline chứng minh image digest X đã scan, runtime inventory báo digest Y đang chạy.
- Secret manager đã phát hành version mới nhưng một số pod vẫn dùng version cũ.
- Backup job báo thành công nhưng restore test gần nhất thất bại.
- IAM provider trả dữ liệu không đầy đủ do pagination hoặc API error.

Cần phân loại nguyên nhân:

- **Drift:** trạng thái thực khác desired state.
- **Stale evidence:** bằng chứng quá hạn.
- **Collection gap:** collector không lấy đủ dữ liệu.
- **Identity mismatch:** không liên kết được evidence với resource hoặc owner.
- **Source conflict:** các nguồn authoritative đưa ra kết quả khác nhau.
- **Control definition gap:** assertion chưa mô tả đủ điều kiện hoặc sai mapping.

Không nên tự chọn nguồn nào “trông hợp lý hơn” khi có conflict. Control owner cần định nghĩa precedence hoặc chuyển kết quả thành unknown và yêu cầu điều tra.

## 12. Phát hiện configuration drift

Configuration drift là sự khác biệt giữa desired state và observed state. Drift có thể do thay đổi thủ công, pipeline lỗi, provider default, automation khác hoặc một resource được tạo ngoài IDP.

Một quy trình phát hiện drift:

1. Thu thập desired state từ GitOps/IaC hoặc package manifest.
2. Thu thập observed state từ provider/runtime API.
3. Chuẩn hóa field, kiểu và giá trị mặc định.
4. Loại bỏ field động hoặc không thuộc quyền kiểm soát nếu policy cho phép.
5. So sánh theo resource ID và control scope.
6. Tạo drift finding có severity và owner.
7. Xác định thay đổi được phép, ngoại lệ hoặc vi phạm.
8. Đưa remediation vào workflow có approval.
9. Xác minh observed state sau khi sửa.

Không phải mọi khác biệt đều là vi phạm. Provider có thể bổ sung metadata, controller có thể thay đổi field do hệ thống quản lý hoặc autoscaler điều chỉnh replica hợp lệ. Reconciliation cần biết field nào do ai sở hữu và policy nào cho phép biến động.

## 13. Theo dõi drift theo thời gian và sự kiện

Quét định kỳ giúp phát hiện drift nhưng có độ trễ. Event-driven collection có thể phát hiện nhanh hơn khi provider phát ra event thay đổi resource, IAM policy hoặc deployment.

Có thể kết hợp:

- Event-driven trigger sau thay đổi quan trọng.
- Scheduled scan để phát hiện event bị bỏ lỡ.
- On-demand scan trước approval hoặc release.
- Runtime observation liên tục cho control quan trọng.
- Reconciliation sau remediation.

Event không phải lúc nào cũng đầy đủ hoặc được giao đúng thứ tự. Cần deduplicate, xử lý event trễ và chạy đối chiếu định kỳ để bảo đảm trạng thái cuối cùng chính xác.

Đối với control nhạy cảm, có thể yêu cầu kiểm tra mới ngay trước khi cấp quyền hoặc triển khai production. Snapshot cũ không đủ cho quyết định có ảnh hưởng lớn.

## 14. Chuẩn hóa evidence và metadata

Evidence từ nhiều provider cần được chuẩn hóa để policy engine có thể đánh giá nhất quán. Tuy nhiên, chuẩn hóa không được làm mất ngữ nghĩa gốc.

Một evidence envelope có thể gồm:

~~~yaml
evidence:
  id: ev-7821
  controlId: STORAGE-ENCRYPTION-001
  subject:
    type: database
    id: db-prod-orders
    team: team-commerce
    environment: production
  source:
    system: cloud-resource-inventory
    collectorVersion: 3.4.1
    sourceRecordId: provider-record-991
  collectedAt: "2026-12-01T08:15:00Z"
  observedAt: "2026-12-01T08:14:58Z"
  schemaVersion: 1
  payloadReference: secure://evidence/ev-7821
  digest: sha256:...
~~~

Metadata cần cho biết ai/collector thu thập, từ hệ thống nào, vào thời điểm nào, theo schema nào và payload được bảo vệ ra sao. Nếu evidence được chuyển đổi, cần ghi lại transform version hoặc mapping rule để có thể tái lập evaluation.

Không nên lưu toàn bộ response provider nếu nó chứa secret, personal data hoặc thông tin nhạy cảm không cần cho control. Chỉ thu thập trường tối thiểu, còn raw evidence có thể được lưu riêng với quyền và retention chặt hơn nếu cần điều tra.

## 15. Bảo vệ tính toàn vẹn và nguồn gốc evidence

Evidence có giá trị khi có thể chứng minh nguồn gốc và phát hiện việc sửa đổi. Một file JSON do người dùng upload không tự động là bằng chứng đáng tin cậy chỉ vì nó có tên “compliance-report”.

Các biện pháp:

- Thu thập trực tiếp từ API/provider đã xác thực khi có thể.
- Xác minh danh tính collector bằng workload identity.
- Ghi timestamp và source record ID.
- Dùng digest để phát hiện nội dung bị thay đổi.
- Ký attestation hoặc evidence bundle nếu quy trình yêu cầu.
- Lưu audit về việc thu thập, chuyển đổi và truy cập.
- Bảo vệ storage khỏi sửa/xóa trái phép.
- Giới hạn quyền upload evidence thủ công.
- Giữ schema và collector version để tái lập kết quả.

Digest chỉ chứng minh nội dung không đổi so với digest đã ghi; nó không chứng minh nguồn dữ liệu ban đầu là đúng. Chữ ký chỉ có ý nghĩa khi key, signer identity và quy trình phát hành được tin cậy.

Với attestation do pipeline tạo, cần liên kết builder identity, source revision, artifact digest, policy result và thời điểm phát hành. Khi đánh giá runtime, phải xác minh digest đang triển khai khớp digest đã được attest.

## 16. Chính sách chung và policy riêng theo team

Trong môi trường nhiều nhóm, có những control áp dụng cho toàn tổ chức và những yêu cầu bổ sung theo loại dữ liệu hoặc workload.

Có thể phân thành:

- **Organization baseline:** yêu cầu bắt buộc cho mọi service, ví dụ owner, audit, encryption và identity.
- **Environment policy:** yêu cầu nghiêm hơn cho production so với development.
- **Data classification policy:** yêu cầu theo mức nhạy cảm của dữ liệu.
- **Team overlay:** bổ sung kiểm soát theo trách nhiệm hoặc domain.
- **Service-specific control:** yêu cầu riêng do kiến trúc hoặc nghiệp vụ.
- **Regulatory profile:** tập control theo phạm vi quy định áp dụng.

Policy composition cần có thứ tự ưu tiên rõ. Team overlay có thể tăng mức kiểm soát nhưng không được âm thầm hạ baseline bắt buộc. Nếu hai policy xung đột, engine cần trả conflict có thể giải thích thay vì tự chọn một kết quả.

Control evaluation nên lưu policy bundle/version đã dùng. Nếu policy thay đổi, tổ chức có thể biết service nào cần đánh giá lại và vì sao kết quả khác trước.

## 17. Phân định trách nhiệm giữa platform team và service team

Compliance evidence không nên trở thành công việc thủ công chỉ của platform team. Trách nhiệm cần phân định:

| Vai trò | Trách nhiệm |
|---|---|
| Platform team | Cung cấp collector, control framework, policy engine, dashboard và workflow remediation |
| Service owner | Duy trì metadata, cấu hình ứng dụng và xử lý finding thuộc service |
| Infrastructure owner | Cung cấp trạng thái resource, network, storage và runtime |
| Security/compliance | Định nghĩa control, severity, evidence requirement và exception policy |
| Team lead | Xác nhận ownership, ưu tiên remediation và review ngoại lệ |
| Auditor/reviewer | Kiểm tra nguồn gốc, phạm vi và tính đầy đủ của evidence |
| Evidence collector | Thu thập, chuẩn hóa và ghi provenance theo quyền được cấp |

Platform team cần cung cấp công cụ và đường dẫn khắc phục dễ dùng. Service team chịu trách nhiệm về trạng thái workload và cấu hình thuộc phạm vi của họ. Security/compliance sở hữu định nghĩa control và quyết định mức chấp nhận rủi ro.

Không nên để người tạo evidence tự phê duyệt ngoại lệ cho control quan trọng của chính mình nếu policy yêu cầu separation of duties.

## 18. Đánh giá trạng thái tổng thể của service

Một service có nhiều control và nhiều assertion. Trạng thái tổng thể cần có quy tắc tổng hợp rõ ràng.

Ví dụ:

- Nếu có control critical fail, service có thể được đánh dấu non-compliant.
- Nếu không có fail nhưng có assertion critical unknown, trạng thái có thể là unknown hoặc needs-review.
- Nếu tất cả control áp dụng đều pass, service có thể compliant.
- Nếu một control được miễn theo exception hợp lệ, kết quả phải hiển thị exception và ngày hết hạn.
- Nếu control không áp dụng, phải lưu lý do và scope rule.

Không nên tính một điểm phần trăm duy nhất rồi coi 95% là “đạt” nếu 5% còn lại chứa control bắt buộc về encryption hoặc privileged access. Score có thể giúp theo dõi xu hướng nhưng không thay thế rule về control criticality.

Dashboard nên hiển thị trạng thái tổng thể cùng danh sách control fail/unknown, owner, thời điểm evidence mới nhất và hành động cần làm.

## 19. Workflow thu thập và đối chiếu evidence

Một workflow continuous compliance có thể gồm:

1. Lấy inventory service/resource và owner.
2. Xác định policy bundle áp dụng theo team, environment và data classification.
3. Thu thập desired state từ Git/IaC và package manifest.
4. Thu thập observed state từ provider, runtime và identity systems.
5. Chuẩn hóa evidence và xác minh provenance.
6. Kiểm tra freshness, coverage và schema.
7. Đánh giá từng assertion bằng policy engine.
8. Tổng hợp control và service status.
9. Tạo finding, gán owner và deadline.
10. Mở remediation workflow hoặc exception request.
11. Thu thập lại evidence sau khi sửa.
12. Đóng finding khi postcondition được xác minh.

~~~mermaid
flowchart TD
    A[Service and resource inventory] --> B[Resolve team and applicable policies]
    B --> C[Collect desired state]
    B --> D[Collect observed state]
    C --> E[Normalize and validate evidence]
    D --> E
    E --> F[Check provenance and freshness]
    F --> G[Evaluate assertions]
    G --> H[Aggregate control status]
    H --> I{Compliant?}
    I -->|Yes| J[Record result and schedule next check]
    I -->|No or Unknown| K[Create finding and assign owner]
    K --> L[Remediation or exception workflow]
    L --> M[Recollect and reevaluate]
    M --> E
~~~

Workflow cần idempotent để việc thu thập lại không tạo finding trùng. Mỗi evaluation nên có ID, thời điểm, policy version và evidence snapshot references.

## 20. Tự động hóa bằng policy-as-code

Policy-as-code cho phép biểu diễn control bằng rule có thể version, review và test. Rule nên nhận input đã chuẩn hóa và trả kết quả có cấu trúc.

Ví dụ pseudocode:

~~~rego
package platform.compliance.storage

default encrypted := false

encrypted if {
  input.resource.environment == "production"
  input.observed.encryption.enabled == true
  input.evidence.fresh == true
}

deny contains "production storage encryption is missing" if {
  input.resource.environment == "production"
  not encrypted
}
~~~

Đây là ví dụ minh họa; cú pháp Rego và phiên bản engine cần được xác nhận theo runtime thực tế. Trong policy production, nên trả reason code, assertion ID và remediation metadata thay vì chỉ một chuỗi lỗi.

Policy cần có:

- Version và owner.
- Unit test cho pass/fail/unknown.
- Test với dữ liệu stale và thiếu field.
- Test conflict giữa các nguồn.
- Review và approval trước khi publish.
- Rollout theo environment hoặc team.
- Audit quyết định đã dùng policy version nào.

Không nên nhúng logic policy rải rác trong từng portal form hoặc worker. Tập trung hóa rule giúp các entry point có kết quả nhất quán.

## 21. Quản lý ngoại lệ và compensating controls

Có trường hợp một service chưa thể đáp ứng control ngay vì giới hạn provider, kiến trúc cũ hoặc yêu cầu nghiệp vụ. Ngoại lệ cần được quản lý như một quyết định rủi ro có thời hạn.

Một exception record nên có:

- Control ID và resource scope.
- Lý do và tác động nếu không đáp ứng.
- Owner chịu trách nhiệm.
- Người phê duyệt có thẩm quyền.
- Ngày bắt đầu và hết hạn.
- Compensating control.
- Remediation plan và milestone.
- Điều kiện thu hồi ngoại lệ.
- Evidence hỗ trợ quyết định.

Ví dụ, một database cũ chưa hỗ trợ encryption theo yêu cầu có thể được cô lập network, giới hạn principal, mã hóa backup và đặt kế hoạch migration. Những biện pháp bù trừ không biến control gốc thành pass; kết quả cần hiển thị exception accepted hoặc risk accepted theo taxonomy tổ chức.

Ngoại lệ hết hạn phải được đánh giá lại. Không nên tự động gia hạn chỉ vì owner chưa hoàn thành remediation.

## 22. Remediation và xác minh sau khắc phục

Một finding chỉ được đóng khi trạng thái thực tế đã được kiểm tra lại. Việc tạo ticket hoặc merge một pull request không chứng minh vấn đề đã được giải quyết.

Remediation workflow nên:

1. Ghi finding, control, resource và evidence hiện tại.
2. Xác định owner và mức ưu tiên.
3. Đưa ra hướng dẫn khắc phục hoặc link tới golden path.
4. Yêu cầu approval nếu thay đổi có tác động.
5. Thực hiện sửa cấu hình hoặc workflow.
6. Thu thập observed state mới từ nguồn authoritative.
7. Đánh giá lại assertion.
8. Ghi evidence và policy version mới.
9. Đóng finding nếu pass; nếu không, cập nhật lý do và trạng thái.

Có thể tự động khắc phục các trường hợp an toàn như bật một policy cấu hình đã được chuẩn hóa, nhưng cần guardrail và rollback. Với thao tác có thể gây downtime hoặc ảnh hưởng dữ liệu, cần owner review và change workflow.

## 23. Phát hiện false positive và false negative

Một kết quả đánh giá có thể sai do evidence thiếu, mapping sai, collector lỗi hoặc control definition chưa đúng.

- **False positive:** hệ thống báo vi phạm trong khi trạng thái thực tế đáp ứng yêu cầu.
- **False negative:** hệ thống báo pass nhưng trạng thái thực tế không đáp ứng.

Nguyên nhân thường gặp:

- Resource không được liên kết đúng service/team.
- API pagination bị bỏ sót.
- Collector dùng credential thiếu quyền.
- Field provider được hiểu sai hoặc normalize sai.
- Evidence quá cũ nhưng freshness không được kiểm tra.
- Policy chỉ kiểm tra desired state.
- Runtime resource mới chưa được inventory.
- Control semantics không rõ hoặc có ngoại lệ không được phản ánh.

Cần có cơ chế dispute/review. Khi phát hiện false positive, lưu nguyên nhân và cập nhật mapping/test. Khi phát hiện false negative, đánh giá phạm vi ảnh hưởng, rà soát các service cùng control và cập nhật policy/collector.

Không nên giải quyết false positive bằng cách nới lỏng control trên diện rộng nếu nguyên nhân chỉ là một mapping lỗi.

## 24. Bảo vệ dữ liệu evidence và quyền truy cập

Evidence có thể chứa topology, account ID, IAM principal, vulnerability, network rule hoặc thông tin vận hành nhạy cảm. Vì vậy, kho evidence cần được bảo vệ.

Các nguyên tắc:

- Phân quyền đọc theo team, control owner và auditor.
- Không lưu secret, token hoặc private key.
- Thu thập dữ liệu tối thiểu cần cho assertion.
- Mã hóa khi truyền và lưu trữ.
- Có retention theo loại evidence và yêu cầu audit.
- Ghi audit cho truy cập, export và thay đổi.
- Bảo vệ evidence khỏi sửa/xóa trái phép.
- Tách metadata hiển thị trên portal khỏi payload chi tiết.
- Có quy trình xử lý yêu cầu export và chia sẻ với auditor.

Một team có thể xem finding của service mình nhưng không nhất thiết được xem toàn bộ IAM policy hoặc network topology của team khác. Platform team cần thiết kế multi-tenant access control cho cả evidence store và dashboard.

## 25. Tích hợp evidence vào Service Catalog và Portal

Service catalog là nơi thuận tiện để hiển thị compliance posture theo service. Người dùng nên thấy:

- Control áp dụng cho service.
- Trạng thái pass/fail/unknown/exception.
- Evidence source và thời điểm thu thập gần nhất.
- Finding và severity.
- Owner chịu trách nhiệm.
- Deadline và remediation guidance.
- Policy version.
- Exception expiry nếu có.
- Liên kết tới audit hoặc evidence detail theo quyền.

Không nên chỉ hiển thị badge “Compliant”. Người dùng cần biết vì sao, dựa trên bằng chứng nào và phải làm gì tiếp theo. Nếu dữ liệu stale hoặc collector không hoạt động, portal cần hiển thị rõ trạng thái unknown cùng thời điểm cuối cùng kiểm tra thành công.

## 26. Đo lường chất lượng compliance reconciliation

Đội nền tảng cần đo cả mức tuân thủ và độ tin cậy của hệ thống evidence.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Coverage | Tỷ lệ resource được map với service/team và control | Có bỏ sót đối tượng không? |
| Evidence freshness | Tỷ lệ evidence còn trong max age | Dữ liệu có đủ mới không? |
| Evidence completeness | Tỷ lệ assertion có đủ evidence bắt buộc | Có khoảng trống thu thập không? |
| Provenance | Tỷ lệ evidence có source, collector và timestamp xác minh | Có thể tin và truy vết nguồn không? |
| Compliance | Tỷ lệ control pass/fail/unknown/exception | Trạng thái tuân thủ hiện tại ra sao? |
| Drift | Số finding và thời gian từ drift tới phát hiện | Drift được phát hiện nhanh không? |
| Remediation | Mean time to remediate và tỷ lệ quá hạn | Team xử lý finding hiệu quả không? |
| False result | False positive/negative rate | Rule và collector có chính xác không? |
| Exception | Số exception còn hiệu lực và sắp hết hạn | Rủi ro được quản lý ra sao? |
| Collection health | Collector error, lag và API permission failure | Evidence pipeline có khỏe không? |
| Experience | Thời gian tìm owner/evidence và số lần cần hỗ trợ | Quy trình có dễ dùng không? |

Không nên tối ưu chỉ số compliance percentage bằng cách chuyển unknown thành N/A hoặc giảm scope. Cần đo coverage và evidence freshness cùng với pass rate để biết kết quả có đáng tin cậy hay không.

## 27. Kiểm thử control và evidence pipeline

Trước khi áp dụng control cho toàn bộ tổ chức, cần kiểm thử cả rule lẫn dữ liệu đầu vào.

Các loại test:

- Unit test cho assertion pass/fail/unknown.
- Schema validation cho evidence envelope.
- Contract test với provider API và collector.
- Test pagination, retry và partial response.
- Test stale evidence và timestamp sai.
- Test resource mapping và owner resolution.
- Test conflict giữa desired và observed state.
- Test policy version rollout và rollback.
- Test access control cho evidence store.
- Test tampering hoặc signature validation.
- Test exception expiry và re-evaluation.
- Test remediation và postcondition.

Cần có fixture đại diện cho nhiều provider, environment và team. Test phải xác minh collector thiếu quyền hoặc không lấy đủ dữ liệu sẽ tạo unknown/collection gap, không báo pass mặc định.

## 28. Những sai lầm cần tránh

- **Coi tài liệu là bằng chứng trạng thái hiện tại:** cấu hình có thể đã drift.
- **Chỉ kiểm tra IaC:** không biết resource thực tế đã được apply đúng chưa.
- **Chỉ kiểm tra runtime:** thiếu provenance hoặc quy trình phát hành.
- **Không gắn evidence với resource ID:** có thể áp dụng nhầm báo cáo cho service khác.
- **Không ghi timestamp/freshness:** pass có thể tồn tại vô thời hạn.
- **Coi unknown là pass:** che giấu collection gap.
- **Dùng N/A cho dữ liệu thiếu:** làm sai phạm vi control.
- **Gom mọi assertion thành một score:** control critical có thể bị che khuất.
- **Không xử lý conflict giữa nguồn:** đưa ra kết luận tùy tiện.
- **Không bảo vệ evidence:** làm lộ topology, IAM và dữ liệu nhạy cảm.
- **Tin file evidence upload thủ công:** có thể giả mạo hoặc lỗi thời.
- **Đóng finding khi ticket hoàn tất:** chưa xác minh observed state.
- **Gia hạn exception tự động:** rủi ro tồn tại không có review.
- **Không test collector permission và pagination:** tạo false negative.
- **Chỉ đo compliance rate:** bỏ qua coverage, freshness và provenance.

## 29. Tiêu chí của một quy trình đối chiếu evidence đáng tin cậy

Một IDP hỗ trợ compliance reconciliation tốt thường đáp ứng:

- Control catalog có ID, owner, scope, assertion, evidence requirement và severity.
- Resource inventory liên kết được service, team, environment và dependency.
- Desired state và observed state được thu thập từ nguồn phù hợp.
- Mỗi assertion được đánh giá riêng, không chỉ dùng cờ compliant chung.
- Evidence có source, collector identity, timestamp, schema version và provenance.
- Freshness/max age được kiểm tra theo loại control.
- Kết quả phân biệt pass, fail, unknown, not applicable và exception.
- Drift và conflict giữa nguồn được phát hiện và giải thích.
- Policy baseline và team overlay có precedence rõ.
- Evidence được bảo vệ theo tenant/team và retention.
- Exception có owner, approver, expiry và compensating control.
- Remediation được xác minh bằng observed state mới.
- Dashboard hiển thị finding, evidence freshness và owner.
- Metrics đo coverage, accuracy, drift, remediation và collection health.
- CI kiểm thử control, collector, schema và policy version.

Khi bằng chứng tuân thủ được đối chiếu với trạng thái thực tế, các team biết control nào đang đạt, control nào chưa đạt và kết luận dựa trên dữ liệu nào. Platform team có thể phát hiện drift và collection gap trước khi chúng trở thành sự cố; service owner nhận finding đúng phạm vi và có hướng khắc phục; security/compliance có thể truy vết policy version, evidence và quyết định ngoại lệ. IDP nhờ đó duy trì một bức tranh tuân thủ liên tục, có thể giải thích và phù hợp với môi trường nhiều nhóm cùng vận hành.

