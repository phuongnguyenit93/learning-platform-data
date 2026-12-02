# Giới hạn truy cập và phạm vi tác động theo quy trình được phê duyệt

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Khi phát hiện nghi vấn lạm dụng danh tính, quyền truy cập, dữ liệu hoặc hạ tầng, đội vận hành cần **giới hạn khả năng tiếp tục gây hại** mà không tự tạo thêm outage, mất dữ liệu hay khoảng mù điều tra. Bài học xây dựng phương pháp xác định *blast radius*, chọn phạm vi hạn chế có hiệu lực, xin đúng thẩm quyền, phối hợp Security IR–SRE trong Incident Command, thực thi có kiểm soát, kiểm chứng và hoàn tác an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giới hạn truy cập (access restriction)**, **khoanh vùng tác động (blast-radius containment)**, **cô lập (isolation)**, **thu hồi/quay vòng credential**, **sửa chính sách lâu dài** và **khôi phục dịch vụ**.
2. Xác định **chủ thể (principal), tài nguyên (resource), hành động (action), điều kiện (context)** và các quan hệ tin cậy trước khi đề xuất hạn chế quyền.
3. Đánh giá phạm vi nghi vấn bằng chứng cứ, không mặc định mọi dịch vụ cùng dùng một credential đều đã bị xâm nhập hay mọi tài nguyên ngoài phạm vi đã an toàn.
4. Chọn chính sách **ít quyền nhất**, giới hạn theo identity/resource/environment/region/time/network/action khi điều kiện kỹ thuật thực sự hỗ trợ.
5. Phân biệt **phê duyệt thông thường** với **ủy quyền containment khẩn**; biết ai đề xuất, ai phê duyệt, ai thực thi, ai giám sát tác động và ai cho phép mở lại.
6. Ghi quyết định kèm mức tin cậy, bằng chứng, thời hạn, rủi ro, phương án dự phòng, kiểm thử và trách nhiệm; hiểu lý do mọi thay đổi phải có audit.
7. Phối hợp Security Incident Lead, Incident Commander, SRE/Service Owner, IAM/Platform, Data Owner, Forensics và Communications trong tình huống có tác động người dùng.
8. Xác minh **hai mặt sau thay đổi**: truy cập trái phép bị chặn, hành trình hợp lệ còn hoạt động; đặc biệt kiểm tra phiên/token chưa hết hạn và hệ audit.
9. Tổ chức rollback/re-expansion không vô tình mở lại quyền nguy hiểm, xử lý quyền tạm hết hạn và residual impact.
10. Thực hành tình huống service account bị nghi lạm dụng, phân nhóm rủi ro, lập phiếu change/approval, viết kế hoạch kiểm thử và runbook.

## 2. Tình huống mở đầu: một quyền dùng chung gây ảnh hưởng rộng

Giả sử một service account có quyền đọc kho secret, thực hiện deployment và chạy batch báo cáo. Cloud audit cho thấy account này vừa tạo quyền mới ngoài change window. Security IR nghi credential bị sử dụng trái phép; một kỹ sư đề xuất **khóa toàn bộ tài khoản cloud production** để dừng mọi hoạt động.

Khóa rộng có thể ngăn hành vi nghi vấn, nhưng cũng có thể:

- Làm checkout, invoice và batch bị ngắt cùng lúc.
- Khiến backup, log collector hoặc công cụ incident response mất quyền.
- Tạo giao dịch pending và retry không an toàn.
- Cắt luôn đường phục hồi và đường xác minh sự cố.
- Làm khó xác định credential, session, tài nguyên nào thực sự liên quan.

Phản ứng đối nghịch — giữ mọi quyền vì sợ downtime — cũng không an toàn: một credential quyền cao có thể tiếp tục mở rộng phạm vi hoặc đọc dữ liệu nhạy cảm khi dashboard SLO vẫn xanh.

**Bài toán cần giải:** hạn chế **đúng khả năng gây hại**, với **phạm vi tối thiểu đủ hiệu lực**, thời gian triển khai phù hợp rủi ro, quyền phê duyệt rõ ràng và phép xác minh độc lập. “Tối thiểu” là mục tiêu tối ưu hóa trong điều kiện an toàn; nếu không thể containment hẹp và nguy cơ tức thời rất lớn, **hạn chế rộng hơn có thể cần thiết theo playbook khẩn**.

## 3. Từ vựng chuẩn: đừng gộp mọi hành động thành “khóa hệ thống”

| Khái niệm | Mục tiêu | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Access restriction** | Giảm hành động một principal có thể thực hiện | Bỏ quyền sửa policy của một role | Session khác hoặc danh tính khác có thể vẫn còn |
| **Credential revocation** | Làm credential cụ thể không còn dùng được theo cơ chế nhà cung cấp | Vô hiệu một API key nghi bị lộ | Token tạm hoặc credential thứ cấp có thể vẫn hiệu lực |
| **Credential rotation** | Thay bí mật/khóa bằng giá trị mới và điều chỉnh phụ thuộc | Quay vòng secret cho một integration | Nếu key cũ chưa bị vô hiệu thì rủi ro có thể vẫn còn |
| **Session termination** | Kết thúc hoặc hạn chế một phiên đã được cấp | Vô hiệu phiên nghi bị lạm dụng | Không đồng nghĩa đã revoke mọi token/cấp quyền |
| **Network isolation** | Ngăn các đường kết nối có thể gây hại | Giới hạn egress của workload bị nghi | Không loại quyền IAM hoặc sự tồn tại ở control plane |
| **Workload containment** | Hạn chế tác vụ thực thi và lan rộng | Tạm dừng nhận công việc mới ở worker liên quan | Có thể bỏ sót job/phiên đã chạy |
| **Data access containment** | Ngăn đọc/ghi dataset ngoài mục đích được phép | Thu hẹp quyền trên bucket/bảng nhạy cảm | Phải kiểm tra truy cập gián tiếp/cached credentials |
| **Blast-radius reduction** | Giảm tập tài nguyên và người dùng có thể bị ảnh hưởng | Tách account, tenant, region, service identity | Phạm vi công nghệ có thể rộng hơn bản đồ inventory |
| **Eradication** | Loại bỏ nguyên nhân và cơ chế tồn tại gây hại | Xử lý trust policy/identity/config/artifact theo kết luận IR | Không tự chứng minh dữ liệu/SLI đã hồi phục |
| **Service recovery** | Đưa hành trình người dùng về trạng thái đúng/đủ/sẵn sàng | Chuyển traffic sang pool tin cậy và đối soát tồn | Không tự chứng minh mọi rủi ro bảo mật đã hết |

**Containment là một kết quả vận hành được xác minh**, không phải tên của lệnh đã chạy. Một nút “Disable” trong giao diện chỉ cho thấy thay đổi đã được yêu cầu/áp dụng; cần chứng minh hành vi bị nghi **thật sự không còn tiếp diễn** qua các nguồn đủ tin cậy.

## 4. Xác định phạm vi: ai, được làm gì, trên tài nguyên nào?

Trước khi chặn, hãy mô tả quan hệ truy cập:

\[
\text{Quyền hiệu lực} = f(\text{principal},\text{action},\text{resource},\text{policy},\text{context},\text{session})
\]

Đây là mô hình tư duy, không phải công thức thực thi đồng nhất của mọi cloud provider. Hệ thống thực có thể có deny/allow, identity policy, resource policy, role assumption, group membership, caching và cơ chế riêng.

### 4.1. Sáu chiều phạm vi

| Chiều | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Principal** | Tài khoản người dùng, service account, role, workload identity nào bị nghi? | IdP/IAM audit, owner inventory, credential issuance |
| **Action** | Đã/được phép làm gì: đọc, ghi, xóa, export, thay quyền, deploy? | Audit action/result, effective policy |
| **Resource** | Dataset, bucket, key, VM, namespace, tenant, cluster nào liên quan? | Resource IDs có phân quyền, data classification |
| **Environment/failure domain** | Production hay staging, vùng/account nào, provider nào? | Cloud/cluster inventory, topology |
| **Time/session** | Hành vi diễn ra khi nào, phiên/token nào còn hiệu lực? | Issued/expires/revoked times, provider audit |
| **Trust/dependency** | Principal/role phụ thuộc nhau ra sao, service nào dùng quyền đó? | IAM trust graph, secret references, deployment configs |

Không thể quyết định scope chính xác chỉ từ một địa chỉ IP lạ. Proxy, NAT, runner mới hoặc token dùng chung có thể làm suy luận sai. Kết hợp nguồn danh tính, quyền, workload, resource và thay đổi được phê duyệt.

### 4.2. Phạm vi quan sát khác phạm vi có thể bị ảnh hưởng

Một log cho thấy principal `ci-deployer` sửa role tại account A. Điều **đã quan sát** là hành động tại A. Nhưng role đó có thể được tin cậy bởi B và C; vì vậy **phạm vi cần kiểm tra** có thể lớn hơn A.

Bản đồ incident nên tách:

- **Observed scope:** nơi có bằng chứng trực tiếp về hành vi.
- **Potential exposure:** tài nguyên có thể bị truy cập theo quyền/tín nhiệm hiện có.
- **Confirmed impact:** nơi xác minh được confidentiality, integrity hoặc availability đã bị ảnh hưởng.
- **Unknown scope:** tài nguyên chưa có đủ audit hoặc inventory.
- **Containment scope:** nơi biện pháp đã áp dụng và được kiểm chứng.

**Không mặc định potential exposure = confirmed compromise**. Ngược lại, không loại trừ B/C chỉ vì alert ban đầu phát sinh ở A.

### 4.3. Sơ đồ mở rộng phạm vi

```mermaid
flowchart TD
    A[Alert: CI principal dùng bất thường] --> B[Identity và credential inventory]
    B --> C[Role / trust / resource graph]
    C --> D[Observed: account A, role X]
    C --> E[Potential: accounts B/C được trust]
    C --> F[Dependency: checkout + report batch]
    D --> G[Audit theo principal/action/resource]
    E --> H[Kiểm tra khả năng sử dụng quyền ở B/C]
    F --> I[Đánh giá hậu quả khi revoke/hạn chế]
    G --> J[Containment scope có bằng chứng]
    H --> J
    I --> K[Recovery plan và change authority]
    J --> L[Quyết định đã phê duyệt]
    K --> L
```

Quan hệ mũi tên biểu thị luồng phân tích; không có nghĩa đã xảy ra tấn công tại mọi nơi liên kết.

## 5. Xác định “blast radius” và mức chấp nhận rủi ro

**Blast radius** là phạm vi hệ thống, người dùng, dữ liệu và thao tác nghiệp vụ có thể bị ảnh hưởng bởi **hành vi gây hại** hoặc **chính biện pháp containment**. Hai phạm vi này phải được tính riêng.

### 5.1. Hai bản đồ tác động

| Thành phần | Blast radius của nghi vấn bảo mật | Blast radius của biện pháp hạn chế |
| --- | --- | --- |
| Role IAM dùng chung | Có thể truy cập nhiều service/secret | Revoke role có thể làm tất cả service phụ thuộc mất quyền |
| Bucket dữ liệu | Có thể bị đọc/export ngoài phép | Khóa bucket có thể làm báo cáo và backup thất bại |
| CI runner | Có thể làm thay đổi artifact/triển khai | Tắt cả pipeline có thể chặn bản vá khẩn |
| Egress network | Có thể gửi dữ liệu tới đích ngoài | Chặn egress quá rộng cắt provider thanh toán hợp lệ |
| DB admin credential | Có thể đọc/sửa dữ liệu nhạy cảm | Thu hồi có thể phá maintenance và recovery |
| Namespace Kubernetes | Có thể tạo/sửa workload trái phép | Network deny-all có thể làm hết probes hoặc callback |

Cân nhắc hậu quả **khó đảo ngược** như quyền truy cập dữ liệu nhạy cảm hoặc tính phí trùng. Với rủi ro cao, chấp nhận downtime có thể là quyết định đúng; vấn đề là **ai quyết định và đã đánh giá những gì**, không phải cố duy trì SLO bằng mọi giá.

### 5.2. Ví dụ phạm vi người dùng

Giả sử một quyền phục vụ cả ba luồng:

| Luồng | Traffic đủ điều kiện trong 10 phút | Mức ảnh hưởng nếu quyền bị chặn hoàn toàn |
| --- | ---: | --- |
| Checkout | 2.000 giao dịch | Có nguy cơ timeout hoặc pending ở nhiều đơn |
| Invoice | 350 hóa đơn | Có thể trễ deadline phát hành |
| Analytics | 10 job | Có thể trễ báo cáo, rủi ro thấp hơn nếu không phục vụ người dùng trực tiếp |

Nếu khóa toàn bộ credential, **2.360 thao tác/job có thể bị ảnh hưởng** theo các tập và giả định đang trình bày; đây là **quy mô workload có nguy cơ**, không phải số chắc chắn thất bại hay số người dùng độc nhất. Cần xét caching, failover, idempotency, đường identity thay thế và kết quả thật.

Nếu có thể hạn chế riêng **hành động tạo quyền và đọc secret** nhưng giữ hoạt động checkout đủ tin cậy, phạm vi tác động của containment có thể giảm. Tuy vậy, biện pháp hẹp chỉ chấp nhận khi Security IR xác minh nó **ngăn được năng lực đang bị lạm dụng**; không tiếp tục để principal có đường tương đương ở role khác.

## 6. Nguyên tắc chọn phạm vi hạn chế

Một phương pháp có thể hành động là **giảm quyền theo thứ tự phù hợp bằng chứng, không giảm theo cảm tính**:

1. Xác định **hành vi nguy hiểm**: read/export dữ liệu, tạo credential, thay policy, deploy artifact, egress, v.v.
2. Xác định **principal/credential/session và đường thực thi** đã quan sát.
3. Tìm **ranh giới kỹ thuật hiệu lực**: action, resource, role, policy, namespace, account, subnet, region, tenant.
4. Đánh giá **quyền gián tiếp và quyền tương đương**: group, role assumption, cached token, trust relationship.
5. Đánh giá **tác động nghiệp vụ** của từng phương án và phương án thay thế.
6. Xin **phê duyệt đúng thẩm quyền** hoặc áp dụng emergency playbook được ủy quyền.
7. Thực hiện **có kiểm soát và xác nhận thật**, theo dõi phản ứng của người dùng.
8. Giữ hạn chế đến khi có **điều kiện mở lại và quyết định mới**, không tự nới quyền vì alert tắt.

### 6.1. Ma trận lựa chọn

| Tình huống | Phương án hẹp có thể cân nhắc | Khi nào cần phạm vi mạnh hơn? |
| --- | --- | --- |
| Một API key bị nghi lộ | Vô hiệu key, tìm sessions/keys liên quan, chuyển luồng hợp lệ sang identity sạch | Có dấu hiệu role/account đã bị mở rộng hoặc không tin cậy toàn bộ issuer |
| Role có quyền sai trên một dataset | Ràng buộc resource/action, loại quan hệ trust không cần | Có nhiều role tương đương không thể xác định kịp |
| Runner CI bị nghi | Tạm dừng workflow/runner liên quan, kiểm tra artifact và credential | Registry/signing pipeline cũng nằm trong phạm vi nghi vấn |
| Pod egress bất thường | Giới hạn đường egress liên quan, đánh giá state và service account | Có dấu hiệu ảnh hưởng node/cluster hoặc không thể bảo đảm đường truy cập khác |
| Một tenant bị sai authorization | Ngăn hành động nhạy cảm trên cohort, kiểm tra policy và cache | Có bằng chứng bug chung vượt tenant hoặc không khoanh phạm vi chắc chắn |
| Storage data export tăng | Giới hạn principal/action/dataset, audit source/destination | Có dấu hiệu rò rỉ liên tục và không thể phân biệt actor hợp lệ |

**Không coi allowlist IP là biện pháp đủ trong mọi trường hợp.** Rủi ro có thể phát sinh từ danh tính hợp lệ trên đường hợp lệ, hoặc proxy/egress gateway khiến nhiều principal chia sẻ địa chỉ. Tương tự, chặn một domain không nhất thiết chặn mọi đường di chuyển dữ liệu.

## 7. Quy trình phê duyệt: bình thường và khẩn cấp

### 7.1. Kịch bản thông thường

Một thay đổi hạn chế quyền trong production có thể cần:

- **Security Incident Lead (SIL):** căn cứ rủi ro, mục tiêu containment, điều kiện xác minh.
- **IAM/Cloud/Platform Owner:** cơ chế quyền có hiệu lực thực tế và quyền thao tác.
- **SRE/Service Owner:** đánh giá dependency, SLI, giao dịch tồn, thời gian triển khai.
- **Incident Commander (IC):** ưu tiên, mức incident, nhịp quyết định, điều phối giữa các nhóm.
- **Data Owner/Privacy/Legal:** khi liên quan dữ liệu nhạy cảm, nghĩa vụ và bằng chứng.
- **Evidence/Forensics Lead:** chứng cứ có thể mất trước khi revoke/isolate/terminate.

Mỗi tổ chức có cơ chế **phê duyệt change** và ủy quyền riêng. Không suy rằng bất cứ người có quyền kỹ thuật nào cũng có quyền tự chấp thuận hành động rủi ro cao.

### 7.2. Khi hành vi gây hại đang diễn ra

Nếu có bằng chứng đáng tin về hoạt động phá hoại, chiếm quyền hoặc rò rỉ đang tiếp diễn với nguy cơ lớn, **đợi hết một vòng phê duyệt thường lệ có thể không an toàn**. Playbook có thể cho phép một người trực được ủy quyền thực hiện biện pháp khẩn:

1. Xác định trigger và giới hạn hành động khẩn đã được phê duyệt trước.
2. Thực hiện trong phạm vi quyền hợp lệ, giữ chứng cứ khả thi mà không trì hoãn nguy hiểm.
3. Ghi mốc, quyết định, chủ thể, mục tiêu và hậu quả.
4. Thông báo ngay cho SIL/IC/Ops và chuyển sang kiểm chứng/giám sát.
5. Thực hiện retrospective review và cập nhật incident/change record.
6. Chỉ mở lại quyền qua quy trình được ủy quyền, không tự hoàn tác containment.

**Emergency authority không có nghĩa bỏ audit hoặc cho phép hành động vượt quyền.** Trường hợp chưa rõ thẩm quyền, escalation tới người/nhóm có trách nhiệm đã quy định; không tự tạo lối tắt bảo mật.

### 7.3. Ma trận quyết định theo thẩm quyền

| Loại quyết định | Người chịu trách nhiệm phê duyệt (minh họa) | Người thực thi | Chốt kiểm tra |
| --- | --- | --- | --- |
| Hạn chế key của một ứng dụng | SIL/IAM theo policy | IAM owner | Security xác nhận usage giảm; SRE xác nhận service |
| Thu hẹp IAM role dùng chung | SIL + change authority liên quan | Cloud/IAM owner | Effective permissions và dependency impact |
| Cô lập workload production | SIL/IC + platform authority theo playbook | Platform/SRE | Không còn đường rủi ro; data/state được kiểm tra |
| Chặn dữ liệu xuất ra ngoài | SIL + data/network owner | Network/Data Platform | Bằng chứng outbound, false blocks, source audit |
| Tạm dừng CI/CD | SIL + release/IC theo mức rủi ro | CI owner | Không còn deploy từ nguồn nghi; đường vá khẩn còn |
| Failover từ vùng bị nghi | IC/Ops, tham vấn SIL | SRE | Vùng đích/credential/artifact đủ tin cậy |
| Khôi phục quyền sau sự cố | SIL + service/IAM owner | IAM owner | Đủ điều kiện re-open, test cả allow và deny |

Bảng là **mẫu huấn luyện**, không thay quy định phân quyền thực tế. Nếu policy yêu cầu Security, Privacy/Legal hoặc change board phê duyệt thêm, phải tuân thủ.

## 8. Mẫu phiếu yêu cầu containment có thể kiểm toán

### 8.1. Nội dung tối thiểu

```yaml
# Schema minh họa để huấn luyện, không phải API của nhà cung cấp.
change_id: "SEC-CHG-0042"
incident_id: "SEC-2026-018"
requested_at_utc: "2026-12-01T02:10:00Z"
requested_by_role: "security-incident-lead"
urgency: "emergency"
observed:
  - "CI principal tạo quyền mới ngoài approval đã biết"
  - "Cloud audit ghi truy cập secret từ runtime chưa thuộc inventory"
suspected_risk:
  cia: ["confidentiality", "integrity"]
  still_active: "under_investigation"
scope:
  environment: "production"
  principal_ref: "ci-role-reference"
  resources: ["secret-group-b"]
  actions_to_restrict: ["create_privileged_role", "read_sensitive_secret"]
known_dependencies:
  - "CI release workflow"
  - "reporting batch"
proposed_control: "approved-narrow-access-restriction"
alternatives:
  - "revoke-entire-role"
  - "pause-specific-runner"
evidence_refs:
  - "restricted-evidence://SEC-2026-018/EVD-001"
authority:
  approver_role: "security-incident-lead"
  change_owner_role: "iam-platform-owner"
  operations_concurrence: "service-owner"
verification:
  - "Denied: suspect principal cannot perform restricted actions"
  - "Allowed: known-good production workflows remain functional"
  - "Audit: new logs reach independent receiver"
rollback_or_reopen:
  precondition: "security-clearance-and-service-review"
  owner_role: "iam-platform-owner"
review_by_utc: "2026-12-01T03:00:00Z"
```

Các đường `restricted-evidence://...` chỉ là **tham chiếu giả định**; không được chứa secret, email, ID khách hàng hay dữ liệu cá nhân nhạy cảm trên phiếu có phạm vi chia sẻ rộng.

### 8.2. Phân biệt hạn chế có thời hạn với tự hết hạn

Một hạn chế containment có thể cần duy trì **đến khi Security xác minh xong**, không tự nới quyền chỉ vì hết thời hạn bảo trì. Vì vậy:

- `review_by`: mốc **bắt buộc đánh giá lại** với owner.
- `expires_at`: chỉ dùng khi control đã được đánh giá **an toàn nếu tự hết hạn**.
- `reopen_condition`: gate cho phép nới quyền trở lại, với người phê duyệt rõ.

Đừng đặt auto-expire cho một lệnh revoke credential đáng ngờ chỉ để tiện quản lý ticket. Ngược lại, một deny tạm của nhóm thử nghiệm có thể có expiry được phê duyệt nếu security risk đã được xử lý hoặc có bảo vệ thay thế.

## 9. Đừng đồng nhất “quyền bị thu hồi” với “không còn năng lực truy cập”

Hệ thống danh tính phân tán có nhiều trạng thái:

- Credential gốc bị revoke nhưng **session đã cấp** có thể còn hiệu lực đến hạn hoặc theo cơ chế provider.
- Tài khoản bị khóa nhưng có **service account/role khác** được tin cậy cùng tài nguyên.
- Resource policy cho phép đường đọc trực tiếp dù identity policy đã thay.
- Workload có **cached token** hoặc secret trong bộ nhớ.
- Runner/ứng dụng có **đường truy cập ngoài tuyến đã hạn chế**, ví dụ thông qua một proxy hoặc account khác.
- Thay đổi IAM/control plane cần thời gian có hiệu lực; dữ liệu audit cũng có độ trễ.

### 9.1. Cách kiểm chứng đúng

1. **Control-plane state:** policy, role, trust, key và phiên được cập nhật như dự kiến chưa?
2. **Effective authorization:** principal bị nghi có thực sự bị từ chối cho **hành động/tài nguyên đã chọn** theo phương pháp test được duyệt?
3. **Data-plane activity:** có còn event mới hoặc dữ liệu được đọc/ghi sau containment không?
4. **Alternative paths:** còn principal/session/role/dependency khác thực hiện năng lực tương đương?
5. **Telemetry quality:** logs có còn mới, đủ source/account/region và đáng tin?
6. **Legitimate function:** người dùng và workflow hợp lệ có còn hoạt động đúng?

Một thông báo “policy updated successfully” chỉ đạt **bước 1**. Phải có bằng chứng cho những bước còn lại trước khi tuyên bố “risk contained”.

### 9.2. Không tạo traffic phá hủy để thử deny

Khi kiểm tra authorization, dùng **test principal, fixture và phạm vi được cấp phép**, ưu tiên công cụ đánh giá effective policy chính thức hoặc hành động chỉ đọc được kiểm soát. Không cố xuất dữ liệu khách hàng, xóa resource hay tạo đặc quyền thật để chứng minh denial. Nếu không thể kiểm thử trực tiếp an toàn, ghi giới hạn và dùng audit/policy simulation cùng kiểm chứng ngoài phù hợp.

## 10. Containment theo lớp: identity, network, workload, data

Không một lớp kiểm soát riêng nào bảo đảm ngăn mọi đường tiếp cận. Một chiến lược phòng thủ có thể kết hợp các lớp dựa trên bằng chứng và mức rủi ro.

| Lớp | Đối tượng có thể hạn chế | Phép kiểm tra hiệu lực | Rủi ro không mong muốn |
| --- | --- | --- | --- |
| **Identity/credential** | Key, token, role, account, phiên | Usage và auth decision sau thay đổi | Cắt nhiều dịch vụ dùng chung; phiên cũ |
| **Authorization/resource** | Action trên bucket/bảng/secret/API | Effective policy và access audit | Chặn backup/analytics hoặc write thiết yếu |
| **Network** | Source/destination, segment, egress | Flow logs, network probe được duyệt | Chặn webhook, DNS, payment provider |
| **Workload/runtime** | Job, pod, VM, process, task queue | Runtime activity, job state, agent health | Mất in-flight, evidence volatile, retry trùng |
| **CI/CD** | Runner, workflow, credential phát hành | Build/deploy audit, provenance | Chặn bản vá khẩn, rollout dang dở |
| **Data/domain** | Operation class, tenant/cohort, publish/export | Domain audit và kết quả nghiệp vụ | Giao dịch bị pending, dữ liệu không nhất quán |
| **Observability** | Bảo vệ log pipeline khỏi quyền bị nghi | Expected source count, freshness, canary | Tăng chi phí/logging, lộ dữ liệu nếu mở quá rộng |

**Không áp deny-all như phản xạ đầu tiên** khi có phương án theo hành động/tài nguyên đủ hiệu lực. Nhưng nếu mất khả năng định vị rủi ro và quyền cao đang bị lạm dụng, policy có thể yêu cầu chặn rộng ngay; sự lựa chọn đó cần được ghi lại với tác động và owner.

## 11. Cloud IAM: giới hạn quyền mà không làm mất đường khôi phục

### 11.1. Bốn câu hỏi về quyền hiệu lực

1. **Quyền trực tiếp:** policy nào gắn với principal và nhóm?
2. **Quyền qua trust:** có thể assume role hoặc liên kết sang account khác không?
3. **Quyền cấp lại:** principal có thể tạo key/role, sửa policy hoặc cấp quyền cho mình/khác không?
4. **Quyền với control quan trọng:** logging, backup, encryption key, registry, identity provider và account recovery có bị ảnh hưởng?

Đặc biệt kiểm tra **khả năng mở rộng quyền**, không chỉ quyền đọc dữ liệu hiện tại. Một key chưa truy cập dữ liệu nào vẫn có rủi ro cao nếu có thể tạo role/admin credential.

### 11.2. Thiết kế thay đổi theo phạm vi

Giả sử một role dùng cho báo cáo bình thường chỉ cần đọc dataset `reporting-readonly`, nhưng audit phát hiện role có thêm quyền thay IAM và đọc secret nhạy cảm.

Đề xuất có điều kiện:

- Thu hẹp quyền về **tập hành động và resource thực sự cần**.
- Vô hiệu hóa credential/session bị nghi theo cơ chế phù hợp và xác nhận hiệu lực.
- Tách danh tính của luồng báo cáo khỏi danh tính deployment/admin.
- Không phá đường audit, backup và emergency access được kiểm toán.
- Dùng phương án clean identity cho job hợp lệ nếu không thể giữ role bị nghi.
- Kiểm thử **allowed workflows** và **denied capabilities** có phân quyền.

Không tự thêm trust exception hoặc admin role mới để “cứu” dịch vụ nếu chưa có thẩm quyền; điều đó có thể mở rộng blast radius ngay trong containment.

### 11.3. Kiểm tra đường quản trị khẩn

Khi hạn chế account quyền cao, đội phải xác minh **break-glass** không dùng chung secret bị nghi, có audit, người ủy quyền và quy tắc thu hồi sau sự cố. Không tạo tài khoản chung không truy vết làm đường dự phòng.

## 12. Kubernetes: phạm vi cluster, namespace và service account

### 12.1. Câu hỏi trước khi siết quyền

- Dấu hiệu ở **pod**, **node**, **namespace** hay **control plane**?
- Pod dùng service account nào; token/role binding có được chia sẻ nhiều workload?
- Có quyền đọc `Secrets`, tạo workload đặc quyền, sửa admission/RBAC không?
- Volume nào chứa dữ liệu bền vững và dữ liệu tạm nào sẽ mất khi thay?
- Biện pháp network có cắt DNS, telemetry, queue broker hoặc callback hợp lệ không?
- Controller sẽ tự tạo lại workload nghi vấn không?
- Pool thay thế dùng image, secret, node và artifact đủ tin cậy không?

### 12.2. Ví dụ nguyên tắc RBAC hẹp

YAML sau **chỉ là minh họa về permission minimization** cho một service account đọc trạng thái ConfigMap trong namespace cụ thể, không phải cấu hình containment tự động cho môi trường production:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reporting
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-runtime-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-config-reader-binding
  namespace: reporting
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: reporting
roleRef:
  kind: Role
  name: report-config-reader
  apiGroup: rbac.authorization.k8s.io
```

Thiết kế này **không** cho quyền `list`/`watch`, không cho đọc `Secret` hay thay RBAC. Tuy nhiên, nó không tự thu hồi quyền từ **các RoleBinding khác, ClusterRoleBinding hoặc danh tính khác**; phải đánh giá quyền hiệu lực toàn cục của service account. Không áp dụng manifest này như “vá sự cố” nếu chưa xác minh workload thực sự cần gì và phần quyền đang bị lạm dụng.

### 12.3. NetworkPolicy không tự giải quyết IAM

NetworkPolicy áp dụng theo CNI/cluster support và phạm vi pod traffic tương ứng. Một policy egress chặt có thể giới hạn đường mạng, nhưng:

- Không thu hồi cloud IAM permissions.
- Có thể không bao phủ mọi đường control plane hay service mesh theo cách bạn giả định.
- Có thể làm DNS, metrics, certificate check hoặc dependency hợp lệ thất bại.
- Không loại bỏ token hoặc secret đã bị đọc trước đó.
- Không bảo đảm node/host-level traffic bị điều khiển như pod traffic.

Hãy thử trên môi trường/staging phù hợp và kiểm tra **cả traffic bị chặn lẫn traffic hợp lệ được phép**; trong trường hợp khẩn, áp dụng theo playbook đã thử và giám sát tác động.

## 13. Dữ liệu và tenant boundary: quyền đọc/ghi phải gắn với mục đích

Một lỗi kiểm tra authorization có thể trả HTTP 200 và dữ liệu **thuộc tenant khác**. Đây là rủi ro confidentiality dù availability SLI xanh.

### 13.1. Những lựa chọn containment cần xem

| Nguy cơ | Phạm vi hạn chế khả thi | Kiểm chứng |
| --- | --- | --- |
| Một API route cho phép đọc chéo tenant | Vô hiệu/từ chối đường hành động nhạy cảm ở route/cohort có kiểm soát | Synthetic authorization A/B với dữ liệu giả |
| Service role đọc toàn bộ dataset không cần | Thu hẹp resource/column/operation theo policy | Audit access, domain regression |
| Export endpoint bị lạm dụng | Hạn chế export, quota/approval và scope principal | Bản ghi export, chức năng hợp lệ, retry |
| Một tenant bị nghi bị chiếm quyền | Kiểm soát session/credential/operation liên quan | Tác động khách hàng, xác minh danh tính qua kênh phù hợp |
| Policy sai trên object storage | Giảm public access hoặc quyền không cần thiết theo approval | Effective access, object audit, workload backup |
| Data pipeline ghi sai do account nghi vấn | Tạm dừng write path liên quan và đối soát | Source-of-truth, cutoff, completeness, correctness |

Không nên **khóa toàn bộ tenant** chỉ từ một sự kiện bất thường thiếu ngữ cảnh nếu rủi ro có thể được kiểm soát hẹp hơn. Tuy vậy, khi có truy cập dữ liệu trái phép đang tiếp diễn và không thể khoanh được tài khoản, hạn chế rộng hơn có thể cần ngay.

### 13.2. Đặc biệt cẩn thận với nghiệp vụ tài chính

Biện pháp chặn ghi/tạm dừng consumer có thể tạo:

- Payment accepted nhưng order không cập nhật.
- Retry trùng nếu không có idempotency.
- Queue backlog quá deadline.
- DLQ tăng nhưng bị xóa nhầm.
- Giao dịch pending kéo dài khiến khách hàng thao tác lại.

Dùng operation IDs, payment intents, ledger events, source cutoff và workflow state để đối soát. **Không tự retry toàn bộ** khi chưa biết trạng thái thanh toán cuối, và không coi queue depth bằng 0 là bằng chứng dữ liệu không mất.

## 14. Network restriction: từ destination bất thường đến phương án có hiệu lực

### 14.1. Phân tích trước khi chặn

Một lượng outbound tăng từ payment worker tới địa chỉ mới có thể là:

- Provider hợp lệ chuyển endpoint.
- Proxy/CDN/VPN gây thay đổi IP quan sát.
- Retry do dependency lỗi.
- Backup hoặc telemetry được triển khai.
- Hành vi rủi ro cần Security IR xác minh.

Cần đối chiếu **destination class, service account, DNS/TLS metadata, time, volume, change approval, data classification và nguồn log**. Không dựa duy nhất vào IP geolocation để tuyên bố exfiltration.

### 14.2. Kế hoạch chặn có kiểm soát

```text
Observed:
  Production worker có egress tới destination không thuộc inventory.

Proposed scope:
  Chặn đường egress đã được Security đánh giá rủi ro ở workload liên quan.
  Không thay đổi toàn bộ production subnet nếu chưa cần thiết.

Dependencies to protect:
  DNS, payment provider, queue broker, telemetry, certificate services.

Verification:
  - Egress thuộc phạm vi nghi vấn không còn thực hiện được.
  - Hành trình thanh toán và callback hợp lệ vẫn hoàn tất.
  - Flow logs và security audit vẫn được thu nhận.
  - Không có đường tương đương qua identity/workload khác.

Escalation:
  Nếu có bằng chứng hoạt động gây hại còn tiếp diễn, mở rộng containment
  theo quyền khẩn đã được phê duyệt và ghi tác động.
```

Đây là một **mẫu lập kế hoạch**, không phải hướng dẫn triển khai firewall cụ thể; cấu hình thực tế cần dựa trên topology và playbook của tổ chức.

## 15. CI/CD và software supply chain: hạn chế đúng chỗ

Trong nghi vấn runner hoặc signing key bị dùng trái phép, “tắt tất cả pipeline” có thể bảo vệ khỏi rollout tiếp nhưng cũng chặn bản vá an toàn.

### 15.1. Phân vùng phạm vi thay đổi

- Workflow/repository/runner nào có dấu hiệu bất thường?
- Token publishing/signing/deploy nào liên quan?
- Artifact nào đã được tạo hoặc phát hành trong thời gian nghi vấn?
- Registry, build system, image provenance và approval có tin cậy không?
- Có workflow khác dùng cùng service account hoặc secret không?
- Có cần một **đường phát hành bản vá khẩn có kiểm toán** không?

### 15.2. Phương án containment và recovery

| Mức kiểm soát | Khi có thể hữu ích | Giới hạn |
| --- | --- | --- |
| Tạm dừng runner/job liên quan | Rủi ro có vẻ gắn một runtime | Credential hoặc artifact đã phát hành có thể còn hiệu lực |
| Hạn chế quyền publish/deploy của principal | Ngăn thay đổi code đang chạy | Có thể chặn cả bản vá khẩn |
| Tạm dừng rollout của artifact nghi vấn | Tránh phân phối artifact chưa kiểm chứng | Các service đang chạy artifact đó cần đánh giá riêng |
| Kiểm tra/đổi signing/registry credentials | Đưa đường supply chain về trạng thái tin cậy | Cần xác minh attestations và consumers phụ thuộc |
| Dùng trusted emergency release path | Khôi phục khả năng vá khẩn có kiểm soát | Không tự bypass approval và provenance |

Không tự rebuild trên **runner đang bị nghi** rồi coi build mới là sạch. Mọi đường build thay thế cần được Security/Release owner xác minh và phê duyệt.

## 16. Sự khác biệt giữa containment và bảo toàn chứng cứ

Một hạn chế truy cập có thể làm giảm khả năng xảy ra hành vi mới, nhưng đồng thời làm mất trạng thái phục vụ điều tra:

- Revoke session có thể làm biến mất một số context volatile.
- Restart pod/VM có thể xóa process memory hoặc ephemeral state.
- Đổi policy có thể làm khó tái dựng quyền tại thời điểm nghi vấn.
- Xóa artifact hoặc runner có thể mất build/runtime logs.
- Tắt pipeline có thể ngừng phát một số event giúp so sánh behavior.

Vì vậy cần hỏi Evidence/Forensics Lead **cần giữ gì trước thay đổi** và **có thể thu an toàn trong bao lâu**. Trong trường hợp nguy cơ đang tiếp diễn lớn, **containment khẩn có thể ưu tiên hơn thu đầy đủ chứng cứ**; ghi rõ lựa chọn và phần chứng cứ có thể mất.

### 16.1. Chứng cứ có tính nguyên gốc

| Trường | Ví dụ |
| --- | --- |
| Evidence ID | `EVD-0042` |
| Source | Cloud IAM audit, account/region cụ thể |
| Event time | `2026-12-01T02:07:10Z` |
| Collected/received time | `2026-12-01T02:13:00Z` |
| Collection authority | Forensics/Security role theo playbook |
| Integrity | Hash/checksum của bản đã thu nếu phù hợp |
| Storage | Kho chứng cứ phân quyền và bảo vệ sửa đổi |
| Chain of custody | Ai thu, sao chép, xem/chuyển, thời gian và lý do |
| Limitations | Log trễ, sampling, nguồn bị nghi, đồng hồ lệch |

**Hash không chứng minh dữ liệu nguồn trung thực trước lúc thu.** Phải giữ provenance và đánh giá source có thể bị ảnh hưởng hay không. Không chuyển dump, token hoặc dữ liệu khách hàng qua chat/ticket chung.

## 17. Hệ kiểm soát và hệ giám sát cùng phải được bảo vệ

Nếu credential nghi bị lộ có quyền sửa audit logs hoặc rule/pager, việc chặn credential có thể vừa là containment vừa là phục hồi khả năng quan sát. Tuy nhiên, cần tránh tự giả định logging vẫn đúng sau khi quyền bị thay.

### 17.1. Giám sát ba lớp

1. **Access-control state:** chính sách, roles, sessions, trust relationships thực sự đã thay theo mong đợi.
2. **Event/audit coverage:** mọi account/region/tenant expected còn gửi log đúng nhịp, đầy đủ và có cơ chế integrity.
3. **Outcome monitoring:** hành vi nghi vấn dừng, chức năng người dùng hợp lệ không bị phá, dữ liệu vẫn đúng.

```mermaid
flowchart LR
    A[Approved containment] --> B[Control plane: policy/credential]
    A --> C[Data plane: API and sessions]
    A --> D[Service journeys: SLI/synthetic]
    B --> E[Verify effective restriction]
    C --> E
    D --> F[Verify legitimate availability and correctness]
    G[Audit presence/freshness/completeness] --> E
    G --> F
    E --> H[Security lead clearance or next action]
    F --> I[Ops lead recovery status]
    H --> J[Incident Commander decision]
    I --> J
```

### 17.2. Nhầm lẫn “không có log” với “không có hành vi”

Một collector mất heartbeat khiến bảng security event im lặng. Nếu cùng lúc vừa revoke key, rất dễ tuyên bố đã hết activity. Nhưng đây có thể chỉ là **đường đo bị hỏng**.

Cần kiểm tra `up`/heartbeat/expected source inventory, độ trễ ingestion, audit ở bên thứ ba, IdP và domain outcomes. Khi không đủ quan sát, ghi `UNKNOWN/OBSERVABILITY_DEGRADED` với owner và phương án kiểm chứng khác; không ghi “contained” chắc chắn.

### 17.3. Ví dụ cảnh báo telemetry có kiểm tra riêng

```promql
# Ví dụ minh họa: nguồn audit cần heartbeat liên tục.
time() -
security_audit_heartbeat_timestamp_seconds{
  environment="production",
  source="cloud-audit"
} > 300
```

```promql
# Bổ sung kiểm tra hoàn toàn không có mẫu trong 10 phút.
absent_over_time(
  security_audit_heartbeat_timestamp_seconds{
    environment="production",
    source="cloud-audit"
  }[10m]
)
```

Một `absent_over_time` cho toàn nguồn không phát hiện thiếu một region khi các region khác còn dữ liệu. Cần inventory kỳ vọng và kiểm tra từng nhóm. Các ngưỡng chỉ minh họa; quy trình sản xuất phụ thuộc tần suất log, retention và độ trễ có thể chấp nhận.

## 18. Kế hoạch thay đổi kiểm soát: chuẩn bị, thực thi, giám sát, đánh giá lại

### 18.1. Bốn giai đoạn

**A. Chuẩn bị có điều kiện**

- Chốt dấu hiệu, rủi ro và mục tiêu containment.
- Thu hẹp phạm vi theo principal/action/resource/session/failure domain.
- Kiểm tra owner, approval và evidence cần giữ.
- Xác định expected-denied và expected-allowed flows.
- Lập ngưỡng dừng/mở rộng containment.
- Chuẩn bị đối soát state, rollback/fallback an toàn và kênh dự phòng.

**B. Thực thi có kiểm soát**

- Người được ủy quyền thực hiện theo runbook/approved change.
- Ghi timestamp, change ID, policy diff đã làm sạch, người thực thi.
- Kiểm tra change thực sự có hiệu lực theo control plane.
- Nếu tác động ngay tới thanh toán/dữ liệu, phối hợp domain owner xử lý luồng đang chạy.

**C. Giám sát sau hạn chế**

- Security xác minh không còn hành vi nghi vấn qua nguồn đủ tin cậy.
- SRE kiểm tra SLI, synthetic và backlog theo cohort.
- IAM/Platform kiểm tra session/role/credential tương đương.
- Evidence Lead xác nhận log và trạng thái chứng cứ.
- IC cập nhật trạng thái và quyết định giữ/mở rộng/điều chỉnh.

**D. Đánh giá lại**

- Nếu rủi ro vẫn tiếp diễn, mở rộng containment hoặc thay chiến lược theo thẩm quyền.
- Nếu service suy giảm không chấp nhận được, tìm đường hợp lệ khác **không nới quyền nguy hiểm**.
- Nếu nghi vấn được giải thích hợp lệ, Security xác nhận điều kiện nới quyền hoặc thay bằng thiết kế quyền chặt hơn.
- Ghi điều đã học, action items và bài diễn tập.

### 18.2. Decision gate trước và sau thay đổi

| Cổng | Trước change | Sau change |
| --- | --- | --- |
| **Authorization** | Có quyền phê duyệt đúng scope? | Audit xác nhận ai đã làm gì |
| **Threat** | Năng lực gây hại nào cần chặn? | Năng lực đó thực sự không còn? |
| **Service** | Workflow hợp lệ nào phụ thuộc quyền này? | Workflow vẫn hoạt động đúng? |
| **Data** | Có pending/replication/backup? | Không thiếu/trùng/sai dữ liệu? |
| **Evidence** | Cần giữ gì trước thay đổi? | Bằng chứng và gaps được ghi? |
| **Telemetry** | Nguồn đo có đủ tin không? | Có log mới và alert delivery hoạt động? |
| **Rollback** | Có phương án fallback không tái mở risk? | Việc nới quyền được kiểm soát thế nào? |

## 19. SLO, RTO/RPO và giá của một biện pháp hạn chế

### 19.1. Đừng lấy SLO xanh làm lý do không containment

Một credential có quyền đọc dữ liệu khách hàng có thể đang bị sử dụng trái phép mà API vẫn trả HTTP 200. Confidentiality có thể bị ảnh hưởng dù availability và latency đạt. Với rủi ro dữ liệu/sai quyền, severity không thể quyết định chỉ bằng tỷ lệ HTTP 5xx.

### 19.2. Đừng bỏ qua người dùng khi containment

Ngược lại, một restriction quá rộng có thể tạo outage, khiến hàng nghìn giao dịch pending. Cần mô tả:

- Hành trình bị tác động.
- Số thao tác/giao dịch **có nguy cơ**, tách khỏi số đã thất bại.
- Thời hạn xử lý của batch/webhook/payment.
- Retry/idempotency, dữ liệu nhất quán, queue và DLQ.
- Workaround an toàn, failover đã kiểm tra và kênh hỗ trợ.

Nếu cần vượt **Recovery Time Objective (RTO)** vì chưa có đường sạch an toàn, IC phối hợp business owner và Security giải thích trade-off, ghi quyết định nhận rủi ro theo policy. **RTO là mục tiêu phục hồi, không phải quyền tự nới lại truy cập chưa được clearance.**

### 19.3. Ví dụ định lượng

Giả sử hạn chế role dùng chung khiến invoice worker không thể hoàn tất job trong 20 phút. Baseline có 50 hóa đơn/phút, trong khi hệ tiếp tục nhận đầu vào với cùng tốc độ.

\[
50\times20=1.000
\]

Có thể có **tối đa khoảng 1.000 hóa đơn cần theo dõi trong cửa sổ**, theo giả định đơn giản không có failover hay xử lý từ luồng khác. Không có nghĩa 1.000 hóa đơn đã mất hoặc đã phát hành trùng. Cần dùng ledger, operation IDs, state machine và source-of-truth để đo pending thực, đối soát và replay an toàn.

Nếu có 60 hóa đơn đã được xử lý qua worker dự phòng, tập chưa hoàn tất theo phép đếm lý tưởng là \(1.000-60=940\), nhưng chỉ hợp lệ khi hai tập cùng cohort/cutoff và không trùng operation ID. Dữ liệu thật có thể cần loại retry và bản ghi đến muộn.

## 20. Tình huống đặc biệt: hạn chế quyền khi tài nguyên còn chịu tác động

### 20.1. Service đang thực hiện giao dịch

Nếu một worker đang giữ thao tác in-flight, hạn chế credential có thể làm gián đoạn commit. Trước action, khi **còn đủ thời gian an toàn**, xác định:

- Giao dịch đã qua bước nào: received, authorized, settled, published, acknowledged?
- Có checkpoint hoặc durable ledger không?
- Retry có idempotency key và timeout phù hợp không?
- Nếu consumer dừng, broker có redeliver và tác động gì?
- Có thể tạm ngừng **nhận việc mới** rồi xử lý job tồn theo quyền hợp lệ khác?
- Có chứng cứ volatile/security cần giữ không?
- Có khả năng hành vi nguy hiểm tiếp diễn trong thời gian chờ?

Không dùng yêu cầu “drain cho xong” để trì hoãn containment nếu Security xác định nguy cơ cao đang tiếp diễn; có thể cần chấp nhận tác động và đối soát sau.

### 20.2. Backup và recovery dependencies

Nếu role bị hạn chế cấp quyền cho backup hoặc KMS, hậu quả có thể chưa thấy trong phút đầu nhưng sẽ xuất hiện khi cần restore. Phải kiểm tra **khả năng backup/restore và tính toàn vẹn dữ liệu** sau control, đồng thời không mở rộng lại quyền chỉ để “cho backup xanh” nếu vẫn có rủi ro bảo mật.

### 20.3. Điểm thất bại chung

Một service account, identity provider, network segment hoặc resource policy dùng cho nhiều hệ có thể biến containment thành **single-point-of-failure**. Trong postmortem, ưu tiên tách danh tính/tenant, least privilege, giảm coupling và test việc revoke một credential trong môi trường an toàn.

## 21. Case study A: credential thanh toán bị nghi lạm dụng

### 21.1. Bối cảnh giả định

Một hệ thanh toán sử dụng service account `payments-automation` để xử lý callback, đọc secret cần cho provider B và chạy reconciliation batch. Cloud audit cho thấy tài khoản này thay trust policy và đọc một nhóm secret ngoài phạm vi đã được phê duyệt. Checkout đang hoạt động; SLI ngắn hạn vẫn xanh. Tất cả mốc và con số dưới đây **là dữ liệu học tập giả định**.

| Mốc UTC | Quan sát | Quyết định hoặc điều chưa biết |
| --- | --- | --- |
| **09:00** | Baseline checkout: 2.000 giao dịch/10 phút, completion đạt mục tiêu | Hợp đồng nghiệp vụ ban đầu |
| **09:04** | Audit ghi role trust policy thay đổi ngoài change window | Cần xác minh actor và quyền hiệu lực |
| **09:06** | Principal đọc nhóm secret nhạy cảm không thuộc job chuẩn | Security risk cao; chưa kết luận data leak |
| **09:08** | Alert tương quan tới Security triage, kèm audit references | `detected_at` theo policy; giữ nguồn |
| **09:10** | Security ACK, gọi Payments SRE/IAM owner | Hai luồng phối hợp |
| **09:12** | Ops thấy role đang dùng bởi callback và invoice batch | Không revoke rộng thiếu kiểm soát |
| **09:14** | SIL/IC xác định hoạt động có thể còn tiếp diễn | Cân nhắc containment khẩn theo quyền |
| **09:16** | Đối chiếu role cho thấy quyền tạo role và đọc secret ngoài mục đích | Lựa chọn scope cần chặn |
| **09:18** | Security và IAM owner phê duyệt restriction theo principal/action/resource và rà session | Ghi change, bằng chứng và owner |
| **09:22** | Effective restriction được kiểm chứng; audit còn mới | Không chỉ dựa vào “policy applied” |
| **09:25** | Synthetic callback provider B pass; batch invoice giảm throughput | Tác động nghiệp vụ riêng cần xử lý |
| **09:32** | Invoice batch được chuyển sang identity đã kiểm tra quyền tối thiểu | Không nới credential nghi vấn |
| **09:45** | Audit không còn hoạt động bị nghi trong phạm vi đã kiểm tra | Containment được xác minh trong phạm vi |
| **10:05** | Reconciliation hoàn tất các giao dịch pending và dữ liệu liên quan | Service recovery có chứng cứ |
| **Sau đó** | Security tiếp tục đánh giá credentials, artifacts và dữ liệu | Không tự kết luận toàn bộ investigation đã xong |

### 21.2. Phân biệt ba phương án

**Phương án A — Khóa cả account production:** Có thể giảm rủi ro nhanh nhưng nguy cơ outage, mất backup/telemetry hoặc ảnh hưởng unrelated services lớn. Nếu role có khả năng lan rộng khó kiểm soát và sự kiện đang nguy hiểm, đây vẫn có thể là lựa chọn khẩn đúng.

**Phương án B — Chỉ đổi mật khẩu nhưng giữ session/role hiện hành:** Có thể không chặn access key, role assumption hoặc phiên đã cấp theo cơ chế thực tế. Không nên coi là containment hoàn chỉnh nếu chưa xác minh effective rights.

**Phương án C — Restriction có scope, rà soát quyền gián tiếp và phục hồi luồng hợp lệ bằng identity sạch:** Giảm blast radius của biện pháp, giữ được quyền cần cho nghiệp vụ mà vẫn chặn năng lực nguy hiểm. Cần chứng minh coverage và không có đường tương đương; nếu không đủ an toàn, phải mở rộng containment.

### 21.3. Kết quả muốn thấy

- Hành động IAM/secret bị nghi không còn thực thi được trong phạm vi cần ngăn.
- Session, credential và trust relationships liên quan đã được đánh giá.
- Synthetic payment callback và domain outcomes đủ điều kiện đạt.
- Invoice backlog được đối soát và không có retry/charge trùng trong phạm vi kiểm tra.
- Audit đủ mới, gồm nguồn ngoài cùng failure domain nếu khả thi.
- Evidence và decision log được lưu, investigation/notification có owner.

### 21.4. Những lỗi nên đưa vào postmortem

- Account dùng chung tạo blast radius lớn.
- Inventory dependency credential không đủ, phải tìm thủ công.
- Không có bài thử controlled revoke trên staging.
- Rõ ràng SLI không đo confidentiality.
- Rule IAM alert thiếu liên kết change approval hoặc thiếu owner.
- Không có expected audit sources, khiến “không thấy log xấu” gây hiểu nhầm.
- Quy trình mở lại quyền chưa có security clearance và phép kiểm tra denied/allowed.

Không quy lỗi cho on-call về quyết định được đưa ra dưới thông tin thiếu; tập trung cải tiến kiểm soát và điều kiện cho lần sau.

## 22. Case study B: containment network gây lỗi một vùng

### 22.1. Bối cảnh giả định

Runtime detection cho thấy egress bất thường từ cluster `region-c`. Đội trực network đề xuất chặn toàn bộ egress của cluster. Hệ trong vùng còn cung cấp callback của đối tác và truy vấn DNS cho workload; chặn rộng có thể làm các giao dịch hoàn tất chậm.

| Mốc UTC | Tín hiệu | Hành động phối hợp |
| --- | --- | --- |
| **14:00** | Runtime alert và network flow anomaly ở một nhóm pod | Ghi principal, destination class, evidence |
| **14:03** | Security xem xét threat context; chưa xác định mọi pod bị ảnh hưởng | Không tự kết luận toàn vùng bị chiếm |
| **14:05** | Ops chỉ ra DNS, payment callback, queue broker phụ thuộc egress | Đánh giá blast radius của biện pháp |
| **14:07** | IC triệu tập SIL, Platform/Network và Payments owner | Chốt severity/rủi ro và quyền hành động |
| **14:10** | Có bằng chứng rủi ro tiếp diễn ở một service account cụ thể | Hạn chế quyền và đường liên quan nếu đủ hiệu lực |
| **14:13** | Phương án hạn chế theo workload được duyệt, có fallback nếu thất bại | Giữ đường kiểm chứng ngoài |
| **14:17** | Không còn egress rủi ro ở scope; synthetic API vùng pass | Security/Service check ban đầu |
| **14:20** | Callback provider B thất bại một phần do thay đổi network policy | Mở issue tác động ngoài mong đợi |
| **14:23** | Ops chỉnh policy theo exception cụ thể được phê duyệt, không nới lại đường rủi ro | Ghi rationale và owner |
| **14:32** | Synthetic provider B và domain completion phục hồi | Không quên pending transactions |
| **15:00** | Đối soát pending và security audit đầy đủ trong phạm vi | Chuyển sang monitoring/recovery |

### 22.2. Bài học

- Một network control có thể **chặn cả traffic hợp lệ** dù rule tưởng chỉ tác động đến “external”.
- Synthetic nội bộ không thay thế synthetic end-to-end qua provider và DNS/TLS thật.
- Exception phải **hẹp, có review và được duyệt**, không tạo allow-all để khôi phục nhanh.
- Nếu rủi ro cao và không chặn hẹp hiệu quả, việc chặn cả cluster có thể là quyết định đúng; cần ghi tác động và thực hiện kế hoạch bảo vệ người dùng.
- Dữ liệu đã được gửi/đọc trước khi containment không thể “thu hồi” chỉ bằng chặn egress; investigation và nghĩa vụ liên quan vẫn có thể tiếp tục.

## 23. Phân cấp tác động và thông tin trong Incident Command

### 23.1. Severity phải xét cả hậu quả bảo mật lẫn vận hành

Một hành vi lạm dụng quyền đọc dữ liệu có thể nghiêm trọng dù chỉ một user liên quan và không có 5xx. Một restriction làm outage một vùng có thể khiến severity vận hành tăng, dù rủi ro bảo mật đã được chặn.

IC nên giữ ít nhất các chiều:

- **CIA risk:** confidentiality, integrity, availability.
- **Current threat:** hành vi đang xảy ra hay chỉ có dấu hiệu lịch sử?
- **Potential/confirmed scope:** danh tính, dữ liệu, tenant, service, vùng.
- **Service impact:** SLI, synthetic, số thao tác pending, deadline.
- **Reversibility:** mức khó khôi phục nếu dữ liệu đã rò rỉ/sai.
- **Confidence:** observed, suspected, confirmed, unknown.
- **Visibility:** logs/alerting đủ đáng tin hay đang thiếu?

Từ đó áp dụng **severity policy của tổ chức**, không gán cứng từ một số notification.

### 23.2. Mẫu cập nhật nội bộ

```text
Incident ID: SEC-2026-018
Detected: [UTC, nguồn và reference]
Risk: [confidentiality/integrity/availability; current/unknown]
Observed:
- [Principal/action/resource/outcome có bằng chứng]
- [Scope confirmed và potential exposure]

Containment:
- [Thay đổi đã được duyệt, ai thực hiện, thời điểm]
- [Effective deny đã kiểm chứng trên phạm vi nào]
- [Các đường tương đương/session còn kiểm tra]

Service impact:
- [SLI/synthetic, pending, data correctness, monitoring coverage]
- [Workaround hoặc recovery path an toàn]

Unknown:
- [Dữ liệu đã bị truy cập, account/region khác, clock/telemetry gaps]

Decisions / next:
- [Owner/security check, owner/service check, mốc review]
Next update: [UTC/offset]
```

### 23.3. Truyền thông bên ngoài

Không tuyên bố đã có rò rỉ dữ liệu chỉ từ alert credential, cũng không khẳng định “không có rò rỉ” vì HTTP 200. Nội dung khách hàng/đối tác do người có thẩm quyền phối hợp Security, Privacy/Legal và Communications duyệt. Tập trung vào **tác động đã xác minh, biện pháp bảo vệ, hướng dẫn hành động an toàn và mốc cập nhật**; tránh tiết lộ secret, thông tin cá nhân hoặc chi tiết có thể gây thêm rủi ro.

## 24. Xác nhận hiệu quả containment và phục hồi

### 24.1. Bảng kiểm sau thay đổi

| Trục | Điều phải xác minh | Bằng chứng |
| --- | --- | --- |
| **Control state** | Policy/credential/session đúng trạng thái dự định | Audit/config snapshot, effective permission view |
| **Threat blocked** | Năng lực bị nghi không còn được thực hiện trong scope | Authorized deny test, access audit mới |
| **Equivalent paths** | Không còn trust/credential khác mở lại năng lực đó trong phạm vi | Role/session graph, credential inventory |
| **Audit integrity** | Logs mới, đủ source/region và pager hoạt động | Collector health, expected inventory, independent canary |
| **Legitimate access** | Các workflow hợp lệ vẫn truy cập được theo least privilege | Synthetic/controlled access test |
| **User outcome** | SLI/SLO, end-to-end completion và correctness đạt | Domain metrics, RUM, synthetic, reconciliation |
| **Residual work** | Backlog, retry, dữ liệu pending, customer support có owner | Ledger, DLQ, ticket, status các job |
| **Evidence** | Chứng cứ và action log có provenance và quyền truy cập | Evidence manifest, change/decision records |
| **Security clearance** | Người có thẩm quyền đồng ý giữ/điều chỉnh/nới quyền | SIL decision và scope xác nhận |
| **Recovery decision** | IC/Operations xác nhận các điều kiện cho service | Timeline, recovery gates |

### 24.2. Các mốc không nên ghi đè lẫn nhau

- `restriction_requested_at`: khi change được đề xuất.
- `restriction_approved_at`: khi có người ủy quyền.
- `restriction_applied_at`: khi cấu hình được thực thi.
- `restriction_effective_at`: khi quyền thực tế bị hạn chế theo kiểm chứng.
- `security_activity_contained_at`: khi hành vi rủi ro đã được kiểm soát ở phạm vi đã xác minh.
- `service_impact_ended_at`: khi người dùng không chịu lỗi mới.
- `residual_cleared_at`: khi job/giao dịch/sai dữ liệu tồn được xử lý.
- `restriction_reviewed_at`: khi quyết định giữ/nới/đổi containment được xét lại.
- `incident_closed_at`: khi IC đóng theo policy.

Các thời điểm này có thể khác nhau, không nhất thiết theo cùng thứ tự giữa mọi loại incident. Không dùng trạng thái “alert resolved” thay cho hiệu lực containment.

## 25. Nới quyền trở lại: cũng phải có phê duyệt

Khi một hạn chế làm service suy giảm, áp lực nới quyền trở lại có thể lớn. Nhưng rollback của containment là một **thay đổi bảo mật mới**, không phải thao tác hoàn tác kỹ thuật tự động.

### 25.1. Điều kiện mở lại

1. Security đánh giá **nguyên nhân rủi ro và phạm vi** đủ để quyết định.
2. Principal/credential/session và trust path không còn nằm trong trạng thái nghi bị lạm dụng chưa kiểm soát.
3. Có phương án **quyền tối thiểu**, không đơn thuần khôi phục admin policy cũ.
4. Data owner đã đánh giá tính đúng đắn và rủi ro truy cập nhạy cảm liên quan.
5. Operations có bằng chứng workflow cần quyền gì và phép thử hợp lệ.
6. Audit/alerting đủ bao phủ, có owner giám sát sau mở lại.
7. Người được ủy quyền phê duyệt, ghi change và thời gian.
8. Có kế hoạch nhanh chóng siết lại nếu phát hiện hành vi tái diễn.

### 25.2. Tạm thời không có nghĩa “không cần chủ sở hữu”

Một exception quyền tạm nên có:

| Trường | Ý nghĩa |
| --- | --- |
| `requestor` | Ai đề xuất nới quyền |
| `approver` | Ai được phép chấp thuận |
| `business_justification` | Chức năng cần làm và deadline |
| `scope` | Principal/action/resource/environment |
| `start_at` / `review_by` | Thời gian có hiệu lực và đánh giá lại |
| `expiry_policy` | Hết hạn tự động chỉ khi an toàn và được duyệt |
| `monitoring` | Audit/SLI và trigger thu hẹp lại |
| `owner` | Người chịu trách nhiệm thu hồi và hậu kiểm |

Không duy trì allowlist exception vô hạn chỉ vì “đã khắc phục outage”. Sau incident, kiểm tra các quyền khẩn đã cấp và xóa/thu hẹp theo policy.

## 26. Chỉ số đo hiệu quả giới hạn phạm vi

Một dự án containment tốt không thể được đánh giá chỉ bằng số role đã khóa. Nên dùng chỉ số cả hai hướng:

| Chỉ số | Câu hỏi |
| --- | --- |
| **Time to authorized containment** | Từ detection đến lúc control được phê duyệt/thực thi mất bao lâu? |
| **Time to effective restriction** | Sau khi apply, bao lâu mới xác minh được năng lực bị nghi bị chặn? |
| **Coverage of risky access paths** | Có bao nhiêu role/session/credential tương đương đã được đánh giá? |
| **False block impact** | Có bao nhiêu workflow hợp lệ bị chặn ngoài dự kiến? |
| **Containment-induced availability impact** | Thời gian và số giao dịch lỗi phát sinh do control? |
| **Residual access exceptions** | Còn bao nhiêu quyền tạm, owner và expiry/review rõ không? |
| **Audit/source coverage** | Có log/monitoring đủ từ mọi account/region liên quan? |
| **Security re-escalation count** | Có phát hiện đường rủi ro mới ngoài scope ban đầu? |
| **Decision traceability** | Có đủ người duyệt, scope, evidence, rollback và verification? |
| **Time to safe recovery** | Hành trình người dùng và correctness đạt điều kiện sau containment khi nào? |

### 26.1. Một ví dụ tính false-block rate có giới hạn

Trong diễn tập staging, 200 request kiểm thử **được phê duyệt và hợp lệ**, 8 request bị policy mới từ chối ngoài dự kiến. Tỷ lệ false block trong **tập thử này**:

\[
\frac{8}{200}\times100\%=4\%
\]

Con số này không tự suy thành 4% người dùng production bị chặn. Tập staging, distribution, token và cache có thể khác; cần kiểm tra cohort, traffic và quy trình test. Nếu một trong 8 request là backup restore tối quan trọng, mức rủi ro có thể lớn hơn một con số tỷ lệ.

Tương tự, 0 false block không chứng minh policy đã chặn được truy cập trái phép; cần phép thử/kiểm chứng **deny** độc lập.

## 27. Bài thực hành: hạn chế quyền mà không khóa cả hệ

### 27.1. Bối cảnh giả định

Một cloud production có các dịch vụ `checkout`, `inventory`, `reporting`. Service account `automation-prod` dùng chung cho ba dịch vụ. Lúc 16:00 UTC:

| ID | Bằng chứng | Ngữ cảnh |
| --- | --- | --- |
| **A** | Cloud audit: role của account có thêm quyền tạo credential lúc 15:48 | Không thấy change approval liên quan |
| **B** | Identity log: một phiên dùng account từ runner chưa có trong inventory | Có thể runner mới hợp lệ hoặc key bị lộ |
| **C** | Secret audit: tài khoản đã đọc 12 secret; 5 secret ngoài danh sách reporting cần | Cần kiểm tra đó có phải job khẩn được phép |
| **D** | Checkout SLI 99,95%, inventory API healthy | Không chứng minh confidentiality an toàn |
| **E** | Reporting job 300 bản ghi đang chạy, deadline 16:20 | Revoke account rộng có thể làm job pending |
| **F** | Audit collector region-b mất heartbeat 5 phút | Có khoảng mù; cần kiểm chứng ngoài |
| **G** | IAM owner xác nhận account được dùng bởi 3 workload, có thể tách identity theo service | Có phương án containment và recovery |
| **H** | Security nhận alert vào 16:00, SRE ACK 16:03, IC mở incident 16:06 | Các mốc cần giữ riêng |

**Yêu cầu:**

1. Phân loại `observed`, `suspected`, `confirmed` và `unknown`.
2. Lập bảng **observed scope / potential exposure / containment scope** cho account và ba service.
3. Đề xuất hai phương án containment khác nhau về phạm vi; nêu điều kiện chọn từng phương án.
4. Xác định ai phê duyệt, ai thực thi, ai kiểm tra hiệu lực và ai phụ trách dữ liệu tồn.
5. Liệt kê nguồn chứng cứ phải giữ trước action nếu còn thời gian an toàn.
6. Thiết kế phép kiểm tra **expected deny** và **expected allow** không phá dữ liệu thật.
7. Nếu revoke rộng làm 300 reporting records pending, nêu cách đối soát và khôi phục an toàn.
8. Viết mẫu status update cho IC gồm mức chắc chắn và thời điểm.
9. Đề xuất cách theo dõi audit region-b khi collector mất heartbeat.
10. Nêu ba cải tiến và một ca diễn tập sau sự cố.

### 27.2. Gợi ý lời giải

**Câu 1:** A–C là sự kiện audit/identity có liên quan và đáng nghi; D là dữ liệu availability không bác bỏ lạm dụng; E là dependency nghiệp vụ; F là observability degraded. Chưa xác nhận credential bị lấy hoặc secret bị xuất ra ngoài; chưa biết runner có approval, session còn hiệu lực, region-b có sự kiện nào bị mất và quyền tương đương khác.

**Câu 2:** Observed scope gồm role/secret và phiên được ghi trong A–C; potential exposure gồm mọi resource account thực sự có quyền chạm tới, đặc biệt trust và session liên quan; containment scope phải được chọn dựa trên policy và khả năng thực thi hiệu quả. Không tự kết luận checkout/inventory đã bị compromise chỉ vì account chung.

**Câu 3:**

- *Phương án hẹp:* hạn chế quyền tạo credential/đọc secret ngoài purpose, kiểm tra session/role tương đương, tách identity sạch cho reporting. Chỉ chọn nếu Security đánh giá đã cắt năng lực gây hại và audit đủ để xác minh.
- *Phương án rộng:* revoke toàn account/session và tạm dừng job liên quan nếu rủi ro tiếp diễn lớn hoặc không thể đảm bảo containment hẹp. Phải chấp nhận tác động và có kế hoạch đối soát.
- Phương án nào đúng tùy **mức nguy hiểm đang diễn ra, độ tin cậy chứng cứ, hiệu lực kiểm soát và quyền quyết định**, không có lựa chọn cố định.

**Câu 4:** SIL phê duyệt rủi ro/control theo policy, IAM owner đánh giá và thực thi, SRE cung cấp dependency và khôi phục service, data owner đối soát reporting, Evidence Lead giữ chứng cứ, IC điều phối severity và trạng thái. Emergency authority chỉ theo ủy quyền có sẵn.

**Câu 5:** Lưu IAM/IdP/secret audit source references, role diff, token/session issuance, runner inventory, change records, workflow/provenance, collector health và kết quả nghiệp vụ. Thu thập theo playbook, phân quyền và audit; không copy secret gốc.

**Câu 6:** Dùng principal và resource kiểm thử được cấp phép, xác nhận hành động đã chặn trả deny, hành động hợp lệ trả allow; dùng audit/policy simulator nếu không thể test trực tiếp an toàn. Kiểm tra nguồn log còn mới và bao phủ region-a/b.

**Câu 7:** Không xóa hàng đợi hoặc retry mù quáng. Đối soát 300 record theo business IDs, trạng thái commit, cutoff và idempotency; dùng clean identity được duyệt để tiếp tục, đánh giá deadline và thông báo nếu chậm.

**Câu 8:** Ghi detected 16:00, SRE ACK 16:03, declared 16:06; observed IAM/secret changes, suspected credential misuse, chưa xác minh leak; scope đã kiểm tra/đang kiểm tra, action được duyệt, owner và next update.

**Câu 9:** Đánh dấu UNKNOWN cho region-b, kiểm tra expected sources/ingestion delay và audit cloud/IdP độc lập, owner phục hồi collector. Không tuyên bố “activity stopped” nếu chính nguồn cần kiểm tra đang im lặng.

**Câu 10:** Tách service accounts, thử revoke/rotation cùng dependency map, tăng guard IAM change approval và audit coverage; diễn tập trong staging “role chung bị nghi lộ đúng lúc reporting deadline, monitoring một region mất”.

### 27.3. Tiêu chí chấm bài thực hành

| Năng lực | Chưa đạt | Đạt |
| --- | --- | --- |
| Scope | Khóa tất cả hoặc không làm gì theo cảm tính | So sánh observed/potential/containment và các đường tương đương |
| Authority | “Ai có quyền máy thì làm” | Người đề xuất, phê duyệt, thực thi, xác minh rõ |
| Security | Chỉ kiểm tra policy đã update | Xác minh effective deny, session/role khác, audit đầy đủ |
| Reliability | Chỉ nhìn HTTP 200 | Synthetic, domain outcomes, pending và backup |
| Evidence | Không lưu mốc/nguồn | Reference, provenance, timeline, chain of custody theo policy |
| Communications | Khẳng định breach hoặc an toàn khi chưa có chứng cứ | Tách observed/suspected/unknown, phạm vi và mốc cập nhật |
| Reopen | Tự nới quyền khi service lỗi | Security clearance, least privilege, approval và giám sát |

## 28. Runbook: giới hạn truy cập theo quy trình được phê duyệt

```text
TRIGGER
- Credential, identity, IAM, secret, data access, workload hoặc CI/CD
  có dấu hiệu trái policy và có nguy cơ tiếp diễn.
- Security IR yêu cầu containment khi dịch vụ production có phụ thuộc.
- Cần mở rộng hoặc nới quyền sau một biện pháp containment.

INTAKE
1. Ghi event_time, received_at, detected_at, source/evidence ID.
2. Ghi observed/suspected/confirmed/unknown, CIA risk và urgency.
3. Xác định principal/action/resource/session/environment/failure domain.
4. Gọi Security IR, IAM/Platform, Ops, Data và IC theo policy.

SCOPE & AUTHORIZE
5. Vẽ observed scope, potential exposure, dependency và containment scope.
6. Kiểm tra trust graph, credential/session còn hiệu lực và quyền gián tiếp.
7. Đề xuất lựa chọn hẹp có hiệu lực và lựa chọn rộng nếu rủi ro tăng.
8. Đánh giá tác động SLI, queue, backup, data integrity, release path.
9. Hỏi Forensics về evidence cần giữ trước hành động nếu an toàn.
10. Xác định approver, executor, change ID, fallback và review time.
11. Nếu nguy cơ khẩn: dùng đúng emergency authority/playbook.

EXECUTE
12. Thực hiện quyền hạn chế theo scope đã duyệt.
13. Không xóa dữ liệu, tắt audit hoặc cấp admin mới chỉ để làm nhanh.
14. Ghi timestamp, policy diff an toàn, người thực hiện, kết quả.

VERIFY
15. Kiểm tra policy/role/session đã đổi theo mong muốn.
16. Kiểm tra effective deny trên action/resource nguy hiểm.
17. Kiểm tra đường tương đương qua role/token/trust khác.
18. Kiểm tra audit source đủ mới, đủ region, có notification.
19. Kiểm tra expected allow trên hành trình hợp lệ/synthetic/domain.
20. Đối soát pending/retry/backlog, integrity và correctness.

REVIEW & RECOVER
21. SIL đánh giá contained/unknown và nguy cơ mới.
22. Ops đánh giá service restored, data owner xác nhận residual.
23. Nếu cần nới quyền: risk clearance + approval + least privilege.
24. Ghi separately security_contained_at, impact_ended_at,
    residual_cleared_at, control_reviewed_at.
25. Thông điệp nội bộ/ngoài được duyệt theo policy.

LEARN
26. Postmortem không đổ lỗi: dependency, scope, authority, telemetry.
27. Giao action items và diễn tập revoke/deny/rollback có kiểm chứng.
```

## 29. Checklist sẵn sàng vận hành

- [ ] Có tiêu chí kích hoạt Security IR dù SLO và HTTP latency còn xanh.
- [ ] Có danh bạ on-call của SIL, IC, IAM, SRE, data owner và evidence lead.
- [ ] Quy trình phê duyệt bình thường và khẩn có phân quyền, audit và fallback.
- [ ] Có inventory service accounts, credentials, sessions và resource owners.
- [ ] Có dependency graph cho IAM/secret/CI/network/backup và tác động người dùng.
- [ ] Incident intake phân biệt observed scope, potential exposure, confirmed impact và containment scope.
- [ ] Biện pháp containment được chọn theo action/resource/principal/session khi có thể.
- [ ] Hạn chế hẹp chỉ được dùng khi đã đánh giá quyền gián tiếp và hiệu lực thực tế.
- [ ] Có phương án mạnh hơn khi rủi ro đang diễn ra không thể hạn chế hẹp.
- [ ] Biết giới hạn của revoke key, token/session cache và trust policy.
- [ ] Có thể kiểm tra expected deny mà không truy cập phá hủy dữ liệu thật.
- [ ] Có thể kiểm tra expected allow và synthetic end-to-end của workflow hợp lệ.
- [ ] Có nguồn audit đủ tin cậy và phép kiểm tra absence/freshness/completeness.
- [ ] Có đường log độc lập khi account/collector/alert router bị nghi ảnh hưởng.
- [ ] Mọi action có change ID, người phê duyệt, executor, timestamp, risk và verification.
- [ ] Biết cách bảo toàn evidence trước thay đổi có tính phá hủy khi an toàn.
- [ ] Không chia sẻ secret, PII, dump nhạy cảm trong notification hoặc chat chung.
- [ ] Containment của worker/DB/queue có đánh giá idempotency, checkpoint và pending.
- [ ] Có đường phát hành bản vá khẩn đáng tin khi CI/CD bị tạm dừng.
- [ ] Recovery không tự khôi phục role/permission cũ nếu chưa có security clearance.
- [ ] Temporary exceptions có owner, scope, review/expiry policy phù hợp.
- [ ] Điều kiện đóng incident gồm security control effective, service SLI, data correctness và residual work.
- [ ] Truyền thông tách observed/suspected/confirmed/unknown và người duyệt.
- [ ] Postmortem đo được cả hiệu quả bảo mật lẫn false-block impact và detection gaps.
- [ ] Đã diễn tập một ca credential dùng chung bị nghi lộ và một ca network restriction gây outage ngoài dự kiến.

## 30. Ghi nhớ

**Giới hạn truy cập đúng không phải là khóa càng nhiều càng an toàn; đó là ngăn được năng lực gây hại với phạm vi, quyền phê duyệt, bằng chứng và tác động nghiệp vụ được kiểm soát.** Một credential bị revoke chưa chắc mọi session và trust path đã hết; một policy được cập nhật chưa chứng minh người dùng hợp lệ vẫn hoạt động; một dashboard hết alert cũng có thể là hệ đo mất tín hiệu. Hãy phân biệt **phạm vi quan sát, phạm vi phơi nhiễm tiềm năng, phạm vi xác nhận ảnh hưởng và phạm vi containment**, rồi chọn biện pháp có hiệu lực được người có thẩm quyền duyệt. Incident Commander phối hợp Security IR, IAM/Platform, SRE, Data Owner và Forensics để vừa chặn rủi ro, vừa bảo toàn chứng cứ phù hợp và phục hồi dịch vụ/dữ liệu. **Mọi quyết định nới quyền trở lại cũng cần security clearance, kiểm tra least privilege và giám sát sau mở lại.** Chỉ kết thúc khi access control đã được xác minh, hành trình người dùng đạt, dữ liệu tồn có owner và những khoảng mù điều tra được quản lý minh bạch.
