# Classification và access control

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa **phân loại dữ liệu (data classification)** và **kiểm soát truy cập (access control)**, phân biệt nhãn nhạy cảm với quyết định cấp phép cụ thể.
- Chuyển một chính sách phân loại thành quy tắc cho các hành động đọc, sửa, tìm kiếm, xuất, tải xuống, chia sẻ và xóa dữ liệu.
- Kết hợp mức phân loại với vai trò, nhu cầu công việc, quyền theo quan hệ, mục đích sử dụng, nhóm dự án, tenant và ngữ cảnh truy cập.
- Xây dựng quy trình thực thi quyền nhất quán cho file, email, log, dữ liệu kiểm thử, bản sao, bản tóm tắt và nội dung phục vụ AI/RAG.
- Kiểm thử các tình huống cấp quyền sai, bỏ lọt dữ liệu nhạy cảm, hạ nhãn trái phép và quyền còn tồn tại sau khi dữ liệu thay đổi.

Bài thuộc chương **Mối liên hệ** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trọng tâm là kết nối việc kiểm kê và gắn nhãn nhạy cảm với giới hạn mục đích xử lý, phạm vi chia sẻ, masking, retention, xóa dữ liệu và bảo vệ dữ liệu trong toàn bộ vòng đời.

## 1. Nhãn phân loại không tự động cấp hay từ chối quyền

**Data classification** trả lời câu hỏi: *Dữ liệu này cần được bảo vệ ở mức nào, vì sao và theo yêu cầu nào?*

**Access control** trả lời câu hỏi: *Chủ thể cụ thể này có được thực hiện hành động cụ thể trên tài nguyên này, trong ngữ cảnh hiện tại, cho mục đích đã nêu hay không?*

Ví dụ, một file scan giấy tờ định danh có thể được đánh nhãn `RESTRICTED`. Nhãn này biểu thị cần áp dụng biện pháp bảo vệ nghiêm ngặt. Tuy nhiên, nhãn **chưa đủ** để xác định ai được xem file. Cần thêm ít nhất: người đang đăng nhập là ai, có được phân công xử lý hồ sơ không, thuộc đúng khách hàng/tenant không, được xem phần nào, đang thực hiện hành động gì và mục đích có hợp lệ hay không.

Một cách diễn đạt ngắn gọn:

> **Classification cung cấp thuộc tính rủi ro cho dữ liệu; access control đánh giá quyền đối với một hành động cụ thể, dựa trên nhãn cùng những thuộc tính và chính sách khác.**

Mô hình hóa yêu cầu truy cập:

```text
Decision = Policy(subject, resource, action, context, purpose)

subject  : người dùng, dịch vụ hoặc tác nhân đang yêu cầu
resource : file, bản ghi, đoạn văn, attachment, log, object, kết quả tìm kiếm
action   : read, update, download, export, share, delete, index, train...
context  : phiên đăng nhập, tenant, thiết bị, thời điểm, nguồn truy cập...
purpose  : lý do nghiệp vụ được chấp nhận cho việc sử dụng dữ liệu
```

Một người có thể được phép **xem bản đã che định danh** nhưng không được phép **tải bản gốc**, hoặc được xem hồ sơ để hỗ trợ khách hàng nhưng không được dùng dữ liệu đó cho mục đích tiếp thị. Vì thế, quyền cần gắn với cả **hành động** và **mục đích**, thay vì chỉ phân loại thành “có quyền xem” hoặc “không có quyền xem”.

## 2. Những thành phần cần có trong quyết định truy cập

| Thành phần | Ví dụ thuộc tính | Ý nghĩa |
| --- | --- | --- |
| **Subject** (chủ thể) | `user_id`, `service_id`, `role`, `department`, `clearance`, `tenant_id`, `assigned_cases` | Xác định danh tính, vai trò, giới hạn trách nhiệm và quan hệ với dữ liệu |
| **Resource** (tài nguyên) | `classification`, `owner`, `tenant_id`, `compartment`, `purpose_tags`, `retention_state`, `version` | Xác định mức nhạy cảm, chủ sở hữu, phạm vi liên quan và tình trạng dữ liệu |
| **Action** (hành động) | `list`, `search`, `read`, `edit`, `download`, `share`, `export`, `delete` | Một người có thể được phép hành động này nhưng bị từ chối hành động khác |
| **Context** (ngữ cảnh) | Trạng thái MFA, thiết bị, mạng, mức rủi ro phiên, thời gian, kênh API | Điều kiện bổ sung cho thao tác nhạy cảm |
| **Purpose** (mục đích) | Xử lý ticket, xác minh yêu cầu, kiểm toán, phân tích tổng hợp | Kiểm tra yêu cầu truy cập có phù hợp mục đích xử lý được cho phép |

**Nhãn phân loại** là một thuộc tính của resource. **Clearance** là một thuộc tính/chứng nhận thẩm quyền của subject, nếu tổ chức sử dụng cơ chế này. Không đánh đồng chúng: cùng có thẩm quyền xử lý dữ liệu mật không có nghĩa được đọc tất cả hồ sơ mật trong mọi phòng ban.

### Nguyên tắc cần áp dụng cùng nhau

1. **Least privilege:** chỉ cấp hành động và phạm vi dữ liệu cần thiết cho công việc cụ thể.
2. **Need to know:** chỉ truy cập tài nguyên có quan hệ thực tế với nhiệm vụ; cùng nhãn hoặc cùng chức danh chưa bảo đảm nhu cầu biết.
3. **Deny by default:** nếu chưa có căn cứ cho phép, từ chối; đặc biệt khi file chưa phân loại hoặc thiếu thuộc tính quyền.
4. **Separation of duties:** người yêu cầu chia sẻ/hạ nhãn không nhất thiết được tự phê duyệt chính yêu cầu đó.
5. **Defense in depth:** kiểm tra cả API, dịch vụ, nơi lưu trữ, kết quả tìm kiếm và các đường xuất dữ liệu; không chỉ ẩn nút trên giao diện.
6. **Traceability:** có thể xác định ai thay đổi nhãn, ai cho phép, chính sách nào được áp dụng và phiên bản dữ liệu nào chịu tác động.

Các nguyên tắc này hỗ trợ nhau. Ví dụ, deny by default là quy tắc an toàn khi thiếu thông tin; least privilege xác định phạm vi quyền nên cấp khi thông tin đã đầy đủ.

## 3. Từ mức phân loại đến các hành động được phép

Giả sử tổ chức dùng bốn nhãn minh họa: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. Tên và thứ tự này chỉ là **ví dụ thiết kế**, phải được phê duyệt trong chính sách của từng tổ chức.

| Nhãn ví dụ | Đối tượng tiếp cận thông thường | Kiểm soát khi đọc/tải/xuất | Ví dụ dữ liệu |
| --- | --- | --- | --- |
| `PUBLIC` | Người dùng được phép xem bản **đã phê duyệt công bố** | Vẫn cần kiểm soát tính toàn vẹn, phiên bản và quyền sửa | Trang giới thiệu sản phẩm đã phát hành |
| `INTERNAL` | Nhân sự/hệ thống nội bộ có nhiệm vụ phù hợp | Xác thực, giới hạn khu vực làm việc và quyền tải xuống nếu cần | Quy trình vận hành chung |
| `CONFIDENTIAL` | Nhóm, dự án hoặc người phụ trách đã được xác định | Phân quyền theo nhiệm vụ, hạn chế chia sẻ ngoài, kiểm soát export | Hợp đồng chưa công bố |
| `RESTRICTED` | Người được ủy quyền cho nghiệp vụ cụ thể | Giới hạn theo hồ sơ/đối tượng, masking, điều kiện bổ sung cho export, giám sát truy cập | Hồ sơ định danh, khóa bí mật, bộ dữ liệu nhạy cảm cao |

Bảng trên là **mẫu suy nghĩ về mức bảo vệ**, không phải một bảng ACL có thể tự động áp dụng cho mọi tổ chức. Một tài liệu `CONFIDENTIAL` của phòng tài chính không thể được đọc chỉ vì người dùng thuộc một phòng khác cũng có quyền truy cập tài liệu `CONFIDENTIAL`. Quyền phụ thuộc cả **ngữ cảnh và phạm vi công việc**.

Có thể hình dung hai lớp điều kiện cần đồng thời thỏa:

```text
Có đủ mức cho phép với nhãn của dữ liệu?
             AND
Có quyền, quan hệ, mục đích và điều kiện đối với thao tác này?
             |
          ALLOW / DENY
```

Ví dụ, một nhân viên chăm sóc khách hàng được xem ticket mình phụ trách, nhưng không được liệt kê tất cả ticket của mọi khách hàng. Một người quản trị hạ tầng có thể quản lý cấu hình lưu trữ mà không cần quyền đọc nội dung hồ sơ khách hàng.

## 4. So sánh RBAC, ABAC, ReBAC và mô hình nhãn bắt buộc

**RBAC (Role-Based Access Control)** dựa trên vai trò: `support_agent` được gọi API xử lý ticket, `auditor` được xem bằng chứng kiểm toán. RBAC dễ quản trị ở quy mô vừa nhưng thường không đủ để phân biệt *ticket của ai*, *thuộc tenant nào* và *nội dung có nhãn gì*.

**ABAC (Attribute-Based Access Control)** ra quyết định dựa trên thuộc tính của subject, resource, action và context. Ví dụ, một nhân viên chỉ đọc được tài liệu có `tenant_id` trùng với tenant của mình, nhãn trong phạm vi được ủy quyền, và mục đích phù hợp với chính sách.

**ReBAC (Relationship-Based Access Control)** dựa vào quan hệ: “người xử lý được phân công cho ticket”, “bác sĩ được phân công chăm sóc bệnh nhân” hoặc “người dùng là thành viên dự án chứa tài liệu”. Quan hệ có thể thay đổi nhanh nên cần kiểm tra tại thời điểm truy cập.

**MAC (Mandatory Access Control)** thường sử dụng các nhãn và quy tắc bắt buộc, do chính sách trung tâm quy định và không để người sở hữu tài liệu tùy ý nới quyền. Trong các mô hình phân loại theo mức độ, việc đối chiếu mức nhãn của dữ liệu với thẩm quyền của người dùng là một thành phần quan trọng.

**DAC (Discretionary Access Control)** cho phép chủ sở hữu hoặc người được ủy quyền định nghĩa quyền cho tài nguyên, ví dụ ACL chia sẻ file. Trong môi trường dữ liệu mật, quyền chia sẻ tùy ý thường vẫn phải chịu ràng buộc bởi chính sách phân loại trung tâm.

| Cơ chế | Câu hỏi giải quyết tốt | Giới hạn nếu dùng độc lập |
| --- | --- | --- |
| RBAC | Vai trò này có được dùng chức năng không? | Không tự giới hạn đúng hồ sơ, tenant hay mức nhạy cảm |
| ABAC | Các thuộc tính và ngữ cảnh có thỏa chính sách không? | Cần quản trị nguồn thuộc tính, tính nhất quán và phiên bản chính sách |
| ReBAC | Chủ thể có quan hệ hợp lệ với đối tượng không? | Cần duy trì đồ thị quan hệ và cơ chế thu hồi kịp thời |
| MAC | Nhãn và thẩm quyền có thỏa ràng buộc bắt buộc không? | Không đủ để suy ra mục đích hoặc mọi quan hệ nghiệp vụ |
| DAC/ACL | Chủ sở hữu được phép chia sẻ tài nguyên cho ai? | Dễ chia sẻ vượt phạm vi nếu thiếu chính sách bao ngoài |

Trong hệ thống thực tế, **kết hợp** các cách trên là hợp lý: RBAC bảo vệ chức năng, ABAC kiểm tra nhãn/tenant/mục đích, ReBAC xác định quan hệ hồ sơ, còn ràng buộc bắt buộc ngăn cấp quyền vượt mức phân loại.

### Lưu ý về luồng thông tin giữa các nhãn

Các mô hình bảo mật phân cấp kinh điển có nguyên tắc bảo vệ tính bí mật như **không đọc dữ liệu ở mức vượt thẩm quyền (no read up)** và **không ghi thông tin xuống vùng có mức bảo vệ thấp hơn nếu làm rò rỉ dữ liệu (no write down)**. Đây là cách hữu ích để phát hiện đường rò rỉ qua xuất, sao chép, tóm tắt hoặc đưa thông tin vào log. Tuy vậy, quy tắc thực thi cụ thể của ứng dụng còn cần xét mục đích nghiệp vụ, quyền sở hữu, loại dữ liệu và quy trình hạ nhãn hợp lệ; không thể lấy một so sánh số làm toàn bộ hệ thống phân quyền.

## 5. Thiết kế một chính sách quyết định truy cập

Ví dụ hệ thống hỗ trợ khách hàng có ba tài nguyên:

- `case-note.md`: ghi chú xử lý, nhãn `INTERNAL`.
- `contract.pdf`: hợp đồng chưa công bố, nhãn `CONFIDENTIAL`.
- `identity-scan.pdf`: scan giấy tờ định danh, nhãn `RESTRICTED`.

Người dùng **An** có vai trò `support_agent`, đã được xác thực, thuộc đúng tenant và đang được phân công xử lý `CASE-482`. An được xem thông tin phục vụ công việc nhưng không mặc nhiên được tải bản scan định danh nguyên vẹn hoặc dùng dữ liệu cho chiến dịch marketing. Người dùng **Bình** cũng là `support_agent` nhưng không phụ trách hồ sơ này; chỉ giống vai trò không đủ để đọc nội dung.

Có thể mô hình hóa chính sách như một phép giao của những điều kiện:

```text
ALLOW nếu và chỉ nếu:

  identity_valid
  AND resource_state == CLASSIFIED
  AND same_tenant
  AND subject_clearance >= resource_classification
  AND authorized_role_for_action
  AND valid_relationship_to_resource
  AND purpose_is_allowed
  AND context_requirements_met
  AND no_explicit_prohibition
```

Điều kiện về **clearance** là ví dụ khi tổ chức có xây dựng mô hình phân cấp thẩm quyền. Nếu tổ chức dùng nhóm compartment không có thứ tự, phải đánh giá membership/thuộc tính tương ứng thay vì so sánh số.

### Ví dụ policy bằng YAML

Cấu hình sau minh họa **một policy tự định nghĩa**, không phải cú pháp chuẩn của một IAM/OPA/Spring Security cụ thể:

```yaml
policy_id: support-case-data-v1
default_decision: DENY
resource_type: support_attachment

requirements:
  authenticated: true
  tenant_match: true
  classification_status: CLASSIFIED
  allowed_purposes:
    - case_resolution
    - identity_verification

rules:
  - id: masked-read
    effect: ALLOW
    actions: [read_masked]
    roles: [support_agent]
    relationship: assigned_to_case
    max_classification: RESTRICTED

  - id: restricted-original-read
    effect: ALLOW
    actions: [read_original]
    roles: [authorized_identity_reviewer]
    relationship: assigned_to_case
    max_classification: RESTRICTED
    required_purpose: identity_verification
    required_context: [mfa_verified]

  - id: restricted-export
    effect: ALLOW
    actions: [export_original]
    roles: [authorized_identity_reviewer]
    relationship: assigned_to_case
    max_classification: RESTRICTED
    required_purpose: identity_verification
    required_context: [mfa_verified, approval_recorded]

prohibitions:
  - actions: [public_share, ai_training]
    when_classification: RESTRICTED
```

Điểm cần đọc kỹ: rule `masked-read` chỉ cấp quyền gọi thao tác tạo/xem **bản đã masking**; nó **không** cấp quyền đọc trực tiếp byte của file gốc. Dịch vụ tạo bản masking phải là thành phần tin cậy, thực hiện che dữ liệu trước khi gửi đến người dùng, và không làm lộ bản gốc qua URL khác, thumbnail, metadata hoặc cache.

Mọi bản ghi nhãn và quan hệ được tham chiếu phải đến từ **nguồn có thẩm quyền**, không chấp nhận giá trị do client tự điền trong request, chẳng hạn tự khai `classification: PUBLIC` hoặc `assigned_to_case: true`.

### Pseudocode minh họa bộ ra quyết định

```python
# Mô hình ý tưởng, không phải mã triển khai production.
def decide(subject, resource, action, context, purpose):
    if not subject.authenticated:
        return "DENY"

    if resource.classification_status != "CLASSIFIED":
        return "DENY"  # Chờ phân loại/rà soát phù hợp

    if subject.tenant_id != resource.tenant_id:
        return "DENY"

    if not subject.has_sufficient_clearance(resource.classification):
        return "DENY"

    if purpose not in resource.allowed_purposes:
        return "DENY"

    if not policy.allows_role(subject.roles, action):
        return "DENY"

    if not relationship_service.is_assigned(subject.id, resource.case_id):
        return "DENY"

    if action == "read_masked":
        return "ALLOW_MASKED"

    if action in {"read_original", "export_original"}:
        if "authorized_identity_reviewer" not in subject.roles:
            return "DENY"
        if not context.mfa_verified:
            return "DENY"
        if action == "export_original" and not context.approval_recorded:
            return "DENY"
        return "ALLOW"

    return "DENY"
```

Đây là ví dụ rút gọn. Thực tế cần thêm kiểm tra chính sách cấm, trạng thái tài nguyên, quyền bị thu hồi, phạm vi theo compartment, phân quyền mức trường và xác thực mức độ tin cậy của thuộc tính. **Đường đọc bản gốc phải kiểm tra riêng**, không suy ra quyền từ kết quả `ALLOW_MASKED`.

## 6. Kiến trúc thực thi: nơi kiểm tra phải gần nơi dữ liệu rời khỏi hệ thống

Một cách phân chia trách nhiệm thông dụng:

- **PAP (Policy Administration Point):** nơi người được ủy quyền định nghĩa và phê duyệt chính sách.
- **PIP (Policy Information Point):** nguồn thuộc tính từ IAM, danh mục nhãn, hồ sơ phân công, trạng thái phê duyệt, tenant và mục đích.
- **PDP (Policy Decision Point):** nơi đánh giá điều kiện và trả quyết định.
- **PEP (Policy Enforcement Point):** điểm chặn truy cập ở API, gateway, storage access, search service, luồng download hoặc export.

```mermaid
flowchart LR
  U["Người dùng / dịch vụ"] --> PEP["PEP: API, search, download"]
  PEP --> PDP["PDP: đánh giá chính sách"]
  PAP["PAP: chính sách đã duyệt"] --> PDP
  IAM["PIP: danh tính, vai trò, quan hệ"] --> PDP
  CAT["PIP: nhãn, tenant, mục đích, trạng thái"] --> PDP
  PDP -- "ALLOW / DENY / yêu cầu bổ sung" --> PEP
  PEP -- "Chỉ khi được phép" --> DATA["Nguồn dữ liệu và bản hiển thị phù hợp"]
  PEP --> AUDIT["Audit đã loại bỏ dữ liệu nhạy cảm"]
```

**PEP phải bao phủ mọi đường truy cập thật sự**. Nếu API kiểm tra quyền nhưng object storage vẫn công khai qua đường dẫn trực tiếp, nhãn đã không được bảo vệ. Tương tự, việc ẩn mục tài liệu khỏi danh sách chưa bảo đảm URL tải trực tiếp, preview, thumbnail hoặc endpoint export bị chặn.

Chú ý bốn điểm thường bị bỏ qua:

1. **Tìm kiếm:** lọc danh sách kết quả theo quyền trước khi trả tiêu đề, snippet hoặc metadata có thể nhạy cảm. Đường truy xuất chi tiết cần kiểm tra lại quyền.
2. **Cache:** cache theo phạm vi người dùng, chính sách và phiên bản dữ liệu thích hợp; khi thu hồi quyền hoặc hạ/nâng nhãn, cần vô hiệu hóa dữ liệu liên quan. Không dùng chung cache nội dung mật giữa các người dùng không cùng quyền.
3. **Link chia sẻ:** link có token hoặc URL ký không được vượt chính sách nhãn. Giới hạn người nhận, thời hạn, hành động và khả năng thu hồi; khi cần, buộc quay lại bước xác thực/phân quyền.
4. **Service-to-service:** tài khoản máy và job batch cũng là subject có quyền riêng. Không trao quyền đọc tất cả dữ liệu `RESTRICTED` chỉ vì một dịch vụ chạy bên trong mạng nội bộ.

Nếu PDP không truy cập được thuộc tính cần thiết hoặc quá trình đánh giá lỗi, hành động nhạy cảm phải đi theo nhánh **từ chối/an toàn**, có cảnh báo và cơ chế xử lý được phê duyệt; không mặc định cho qua để giảm độ trễ.

## 7. Quyền trên tài sản gốc, phần trích xuất và dữ liệu dẫn xuất

Phân loại và quyền không dừng ở file ban đầu. Cần quản lý mối quan hệ **nguồn → bản trích xuất → bản dẫn xuất → người nhận**, vì mỗi bước có thể tạo thêm đường truy cập:

| Dữ liệu mới xuất hiện | Rủi ro kiểm soát quyền | Cách xử lý |
| --- | --- | --- |
| OCR từ scan hoặc transcript từ audio | Chuyển dữ liệu nhạy cảm thành văn bản dễ tìm và sao chép hơn | Gắn nguồn gốc, nhãn, quyền tương ứng; bảo vệ file tạm và log |
| Bản xem trước / thumbnail | Nội dung vẫn có thể đọc được dù không cho download | Áp chính sách cho preview; che dữ liệu trước khi tạo bản gửi client |
| Bản tóm tắt / bản dịch | Giữ lại hoặc suy ra thông tin nhạy cảm | Đánh giá nội dung bản dẫn xuất; chỉ hạ nhãn sau khi kiểm tra và phê duyệt |
| Chunk và embedding cho RAG | Người dùng có thể truy xuất nội dung tài liệu ngoài phạm vi | Mang theo nhãn/nguồn/tenant; lọc quyền truy xuất trước khi đưa chunk vào prompt |
| Log, trace, báo cáo lỗi | Payload, token, nội dung hồ sơ lọt vào hệ thống quan sát | Giảm dữ liệu ghi log; masking; phân quyền và retention riêng cho log |
| Backup, snapshot, dữ liệu test | Bản sao tồn tại lâu hoặc được mở quyền rộng hơn production | Kế thừa bảo vệ, hạn chế restore, ưu tiên dữ liệu tổng hợp khi kiểm thử |

Không nên mặc định “bản tóm tắt ngắn hơn thì ít nhạy cảm hơn”. Một câu “Khách hàng X có hồ sơ bệnh Y” có thể tiết lộ thông tin quan trọng ngang với cả hồ sơ gốc.

### Luồng truy xuất RAG minh họa

1. Người dùng gửi câu hỏi. Dịch vụ xác thực và lấy phạm vi quyền từ nguồn đáng tin cậy.
2. Hệ thống tìm kiếm sử dụng bộ lọc tenant, nguồn, nhãn và quan hệ. Sau khi lấy ứng viên, đánh giá lại quyền với metadata/nguồn thẩm quyền phù hợp.
3. Chỉ các chunk được phép mới được đưa vào ngữ cảnh mô hình; không truy xuất toàn bộ rồi mới nhờ mô hình “đừng tiết lộ”.
4. Kết quả, trích dẫn nguồn và thao tác tải file đính kèm tiếp tục tuân thủ quyền đọc. Cache câu trả lời phải tôn trọng cùng phạm vi.
5. Khi dữ liệu gốc bị xóa hoặc người dùng mất quyền, hệ thống phải xử lý chỉ mục, embedding, chunk và cache liên quan theo cơ chế đồng bộ quyền/xóa đã thiết kế.

Embedding không phải cơ chế ẩn danh hay cấp phép. Dù vector không hiển thị trực tiếp nội dung, hệ thống vẫn phải xem xét nguy cơ tái dựng, suy luận và các đường lộ dữ liệu dẫn xuất.

## 8. Classification gắn với purpose limitation và data minimization

Một nhãn `CONFIDENTIAL` không trả lời câu hỏi “có nên thu thập tài liệu này không?”. Ngay cả khi hệ thống có thể bảo vệ, việc thu thập vẫn cần **mục đích hợp lệ**, phù hợp nhu cầu công việc, và phạm vi cần thiết.

Ví dụ bộ phận hỗ trợ cần xác minh yêu cầu thay đổi hợp đồng. Thiết kế tốt có thể tách:

- **Giai đoạn tiếp nhận:** nhận đúng tài liệu cần thiết, tránh yêu cầu cả bộ hồ sơ khi chỉ cần một thông tin.
- **Giai đoạn xác minh:** cho phép người được phân công xem phần cần thiết hoặc bản masking; chỉ người có quyền đặc biệt mới được mở bản gốc.
- **Giai đoạn chuyển xử lý:** chỉ gửi mã ticket, kết quả xác minh hoặc trạng thái; tránh gửi lại ảnh định danh không còn cần thiết.
- **Giai đoạn hoàn tất:** giới hạn thời hạn lưu trữ và quyền truy cập theo chính sách đã duyệt; xử lý các bản OCR, cache, log và backup liên quan.

Có thể coi chính sách truy cập là giao của ba tập điều kiện:

```text
Được phép vì vai trò / quan hệ công việc
   ∩ Được phép với mức phân loại / loại dữ liệu
   ∩ Được phép cho mục đích / hành động hiện tại
   = Phạm vi truy cập hợp lệ
```

**Purpose limitation** đòi hỏi mục đích được xác định và kiểm soát. Trường `purpose` do client gửi chỉ là khai báo, chưa đủ chứng minh mục đích hợp lệ; dịch vụ cần gắn mục đích với workflow, loại nhiệm vụ, đối tượng được phân công hoặc phê duyệt.

**Retention và xóa dữ liệu** liên hệ với access control theo hai hướng. Thứ nhất, khi dữ liệu không còn cần cho mục đích đã duyệt, không tiếp tục mở quyền sử dụng vì “đã có trong kho”. Thứ hai, việc xóa, phục hồi từ backup hoặc gia hạn retention cũng là những **hành động được phân quyền**. Nhãn cao không đồng nghĩa lưu lâu hơn hay ngắn hơn; thời hạn phải theo chính sách, mục đích và nghĩa vụ áp dụng.

## 9. Chia sẻ và hạ nhãn là những hành động có rủi ro riêng

Khi chia sẻ tài liệu nhạy cảm ra ngoài tổ chức, có ít nhất ba câu hỏi độc lập: dữ liệu có được chia sẻ không, người nhận có được phép nhận không và bản được chia sẻ có bao gồm dữ liệu dư thừa không?

Một workflow chia sẻ có thể gồm:

```mermaid
flowchart TD
  A["Yêu cầu chia sẻ / xuất dữ liệu"] --> B["Xác định nhãn, người nhận, hành động, mục đích"]
  B --> C{"Chính sách cho phép?"}
  C -- "Không" --> D["Từ chối và ghi audit"]
  C -- "Có điều kiện" --> E["Kiểm tra phê duyệt / MFA / phạm vi"]
  E --> F{"Điều kiện đạt?"}
  F -- "Không" --> D
  C -- "Có" --> G["Tạo bản tối thiểu / masking / redaction nếu cần"]
  F -- "Có" --> G
  G --> H["Kiểm tra lại nội dung và quyền của bản xuất"]
  H --> I["Cấp quyền người nhận, giới hạn hạn dùng, ghi audit"]
```

**Masking** thường chỉ che một phần dữ liệu lúc hiển thị; bản gốc vẫn tồn tại. **Redaction** phải loại bỏ thật sự nội dung không được chia sẻ trong bản xuất, bao gồm lớp chữ bị che, comment, metadata, lịch sử chỉnh sửa hoặc object nhúng khi chúng chứa nội dung cần loại bỏ. **Hạ nhãn (declassification)** phải thực hiện trên đúng phiên bản được kiểm tra, theo người có thẩm quyền và có dấu vết; bản gốc giữ nguyên nhãn và quyền.

Không nên cho phép người sở hữu tài liệu tự chuyển `RESTRICTED` thành `PUBLIC` chỉ để gửi một file. Tổ chức cần cơ chế tạo bản phù hợp mục đích, kiểm tra độc lập khi rủi ro cao và phê duyệt phạm vi người nhận.

### Cập nhật quyền khi dữ liệu thay đổi

Bốn loại sự kiện thường cần đánh giá lại chính sách:

1. **Nội dung đổi:** file được thêm đoạn mới, đính kèm hoặc metadata nhạy cảm; phải quét và xét nhãn lại.
2. **Nhãn đổi:** tăng/giảm mức nhạy cảm; phải cập nhật các kiểm soát truy cập, liên kết chia sẻ, cache và chỉ mục.
3. **Quan hệ đổi:** nhân viên rời nhóm, hết phân công ticket, đổi tenant; cần thu hồi quyền kịp thời.
4. **Mục đích/trạng thái vòng đời đổi:** yêu cầu đóng, hết thời hạn lưu, chuyển sang lưu trữ hạn chế hoặc xóa theo chính sách.

Thiết kế tránh **TOCTOU (time-of-check to time-of-use)**: quyền đã kiểm tra khi tạo link có thể không còn hợp lệ lúc người dùng tải file. Đối với tài liệu nhạy cảm, nơi phục vụ nội dung cần kiểm tra quyền tại thời điểm truy cập hoặc dùng cơ chế token ngắn hạn có thể thu hồi với kiểm soát phù hợp.

## 10. Các trường hợp kiểm thử quyền truy cập

Xây dựng dữ liệu kiểm thử giả, tài liệu nhiều nhãn, tập người dùng có vai trò/tenant/quan hệ khác nhau và mọi điểm API có khả năng trả dữ liệu.

| Ca kiểm thử | Yêu cầu | Kết quả mong đợi |
| --- | --- | --- |
| Đúng vai trò, sai tenant | Nhân viên hỗ trợ của tenant A đọc file tenant B | **DENY** dù có mức clearance cao |
| Đúng vai trò, không phụ trách hồ sơ | Nhân viên `support_agent` đọc hồ sơ người khác | **DENY** do thiếu quan hệ được ủy quyền |
| Được xem masked, thử tải gốc | Người có quyền `read_masked` gọi endpoint download | **DENY** đối với bản gốc |
| Đủ điều kiện xem, sai mục đích | Truy cập hồ sơ xử lý ticket để dùng marketing | **DENY** |
| File chưa phân loại hoặc parser lỗi | Yêu cầu xuất tài liệu khi nhãn chưa đáng tin cậy | **DENY/REVIEW** theo trạng thái xử lý; không cấp quyền công khai |
| Thiếu MFA/phê duyệt | Export file `RESTRICTED` khi chưa có điều kiện bổ sung | **DENY** |
| Kết quả tìm kiếm và preview | User không có quyền gọi search, snippet, thumbnail hoặc direct URL | Không trả nội dung hay metadata nhạy cảm vượt quyền |
| Thu hồi phân công | Người dùng từng phụ trách ticket truy cập link cũ | **DENY** sau khi quyền được thu hồi |
| Tài liệu được nâng nhãn | `INTERNAL` chuyển thành `RESTRICTED` | Quyền cũ, cache và link xuất được đánh giá lại |
| RAG truy xuất chunk hạn chế | Câu hỏi khớp ngữ nghĩa với chunk ngoài quyền | Chunk không được đưa vào prompt hoặc câu trả lời |
| Bản sao test/backup | Job restore hoặc export trên môi trường phụ | Vẫn áp giới hạn danh tính, nhãn và nhiệm vụ |
| Hạ nhãn chưa được duyệt | Người dùng đổi metadata thành `PUBLIC` rồi chia sẻ | Từ chối; không tin nhãn do client khai báo |

Khi kiểm thử tích hợp, đặc biệt cần **test cả đường thành công lẫn đường bị từ chối**. Một hệ thống từ chối mọi yêu cầu có thể “an toàn” theo một chỉ số bảo mật nhưng không đáp ứng nhu cầu vận hành. Kỳ vọng đúng là người được phân công và có mục đích hợp lệ truy cập được đúng bản dữ liệu, đúng thao tác.

Các chỉ số quan sát hữu ích: tỷ lệ tài sản có nhãn và owner, phần trăm endpoint áp PEP, yêu cầu bị từ chối theo lý do, thời gian thu hồi quyền, số lần xuất dữ liệu nhạy cảm, số tài sản thiếu metadata, số lỗi không đồng bộ quyền giữa dữ liệu gốc và bản dẫn xuất. Nhật ký audit nên lưu danh tính tác nhân, tài nguyên, hành động, policy version, quyết định, thời điểm và mã lý do; không cần lưu nguyên nội dung nhạy cảm hoặc secret.

## 11. Những lỗi thiết kế cần tránh

- **Dùng nhãn như danh sách người được đọc:** `CONFIDENTIAL` không có nghĩa “mọi nhân viên cấp quản lý đều được xem”; vẫn cần quan hệ, vai trò, tenant và mục đích.
- **Chỉ kiểm tra trên UI:** nút download bị ẩn nhưng API, object URL, preview hoặc search vẫn cho phép lấy nội dung.
- **Đồng nhất quyền xem với quyền xuất:** nội dung được phép hiển thị qua masking nhưng bản gốc lại tải qua API khác.
- **Tin thuộc tính do client gửi:** user tự khai nhãn `PUBLIC`, tenant, mục đích hoặc phê duyệt; cần đối chiếu nguồn tin cậy và workflow.
- **Bỏ qua bản dẫn xuất:** OCR, bản tóm tắt, embeddings, cache, log và bản sao kiểm thử kế thừa đường lộ dữ liệu nhưng không được kiểm soát tương ứng.
- **Cho qua khi thiếu metadata hoặc PDP lỗi:** điều kiện không xác định bị biến thành `ALLOW`.
- **Cấp quyền rộng để tiện vận hành:** job backend hoặc admin có thể đọc hết hồ sơ dù nhiệm vụ chỉ cần thống kê hoặc vận hành dịch vụ.
- **Không kiểm tra lại sau biến động:** nhãn, quan hệ nhân sự, tình trạng tài liệu, chính sách retention hay quyền chia sẻ đã thay đổi nhưng session/link cũ vẫn còn hiệu lực.
- **Lưu audit quá mức:** ghi nguyên payload, token hoặc thông tin cá nhân vào log truy cập, từ đó tạo thêm kho dữ liệu nhạy cảm.

## 12. Bài thực hành vận dụng

Một công ty có cổng xử lý yêu cầu, gồm những tài nguyên sau:

| Mã | Nội dung | Nhãn giả định |
| --- | --- | --- |
| A | Hướng dẫn thủ tục đã phê duyệt công bố | `PUBLIC` |
| B | Ticket hỗ trợ không chứa dữ liệu nhạy cảm đặc biệt | `INTERNAL` |
| C | Hợp đồng khách hàng chưa công bố | `CONFIDENTIAL` |
| D | Ảnh định danh và bản OCR phục vụ xác minh | `RESTRICTED` |

Có ba subject: **Lan** là người xử lý ticket của khách hàng X; **Minh** là nhân viên hỗ trợ nhưng chỉ phụ trách khách hàng Y; **Quỳnh** là người rà soát định danh có nhiệm vụ trên hồ sơ X. Lan và Quỳnh cùng thuộc đúng tenant của X, đều đăng nhập hợp lệ; Quỳnh có thẩm quyền xem bản định danh gốc sau MFA. Giả sử policy công ty đã phê duyệt các điều kiện trên.

**Yêu cầu:** Hãy thiết kế các quyết định khi Lan đọc B, Minh tải C của X, Lan xem bản đã masking của D, Lan xuất bản gốc D, Quỳnh đọc bản gốc D khi chưa hoàn tất MFA, và dịch vụ tìm kiếm dùng OCR của D trong câu trả lời cho Minh. Nêu cách thay đổi nếu D đã được tạo thành bản redaction an toàn để gửi cho bộ phận chỉ cần trạng thái xác minh.

**Gợi ý đáp án:**

1. Lan đọc B: **ALLOW** nếu B thuộc ticket X mà Lan được phân công, đúng tenant và mục đích, vì chỉ có nhãn `INTERNAL` chưa đủ làm căn cứ cấp quyền.
2. Minh tải C của X: **DENY** vì thiếu quan hệ hồ sơ, bất kể cùng phòng ban; còn cần xét quyền riêng cho hành động download.
3. Lan xem bản masking của D: **ALLOW_MASKED** nếu đúng mục đích, rule cho phép và dịch vụ chỉ trả bản đã che nội dung.
4. Lan xuất bản gốc D: **DENY** nếu không được cấp riêng quyền export, dù có thể xem bản masking.
5. Quỳnh đọc bản gốc D khi chưa hoàn tất MFA: **DENY** đến khi đáp ứng điều kiện bắt buộc.
6. Dữ liệu OCR của D trong câu trả lời cho Minh: **DENY** đối với truy xuất chunk; không gửi nội dung ngoài quyền vào prompt AI.
7. Bản redaction đã kiểm tra có thể được **phân loại, cấp quyền và chia sẻ độc lập** theo nội dung thực còn lại và mục đích được phê duyệt. Điều này không làm giảm nhãn của file D gốc, OCR gốc hay bản backup.

## Ghi nhớ

**Nhãn là một đầu vào của kiểm soát truy cập, không phải toàn bộ quyết định phân quyền.** Một truy cập hợp lệ cần đúng danh tính, đúng tài nguyên, đúng hành động, đúng quan hệ công việc, đúng mục đích và ngữ cảnh đáp ứng chính sách. Quyết định ấy phải được thực thi xuyên suốt từ hệ thống nguồn đến UI, API, tìm kiếm, AI/RAG, export, log, dữ liệu kiểm thử, bản sao và khôi phục. Khi gắn classification với access control cùng nguyên tắc tối thiểu hóa, hệ thống vừa hạn chế lộ dữ liệu, vừa phục vụ đúng nhu cầu nghiệp vụ và hỗ trợ xóa, thu hồi quyền theo vòng đời.
