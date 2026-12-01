# Decrypt permission: cấp quyền giải mã đúng người, đúng dữ liệu và đúng mục đích

## 1. Decrypt permission là gì và vì sao cần quản trị riêng?

**Decrypt permission** (quyền giải mã) là quyền được **sử dụng một khả năng mật mã để khôi phục plaintext từ ciphertext** trong một phạm vi đã định. Trong hệ thống thực tế, quyền này thường gồm **nhiều tầng**: quyền gọi thao tác giải mã tại KMS/HSM hoặc dùng khóa dữ liệu; quyền ứng dụng đối với một **tenant, bản ghi, trường, phiên bản**; và điều kiện **mục đích sử dụng, người nhận, hành động, thời gian, kênh, ngữ cảnh**.

Ví dụ, một hệ thống bán hàng có trường **recipient_phone** được mã hóa trước khi lưu. **Delivery Service** có thể cần dùng số liên lạc khi giao hàng, nhưng chỉ với **đơn đang được phân công**, khi quy trình có nhu cầu liên hệ hợp lệ. **Analytics Service** chỉ cần thống kê theo tỉnh; dù có thể đọc ciphertext trong database, nó **không nên có khả năng giải mã phone**. Một nhân viên hỗ trợ chỉ xem trạng thái đơn cũng không nên có quyền giải mã toàn bộ hồ sơ liên hệ.

Điểm quan trọng: **mã hóa dữ liệu không tự tạo phân quyền chi tiết**. Khi một workload được cấp quyền KMS để unwrap data key, ứng dụng vẫn phải kiểm tra **người gọi cuối, quan hệ với bản ghi, purpose và tập field**. Nếu backend chỉ kiểm tra “tài khoản service có thể gọi KMS”, nó có thể trở thành **dịch vụ giải mã hộ** cho người không đủ quyền.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, quản trị decrypt permission kết nối với **kiểm kê, phân loại nhạy cảm, mapping mục đích, data minimization, masking, giới hạn chia sẻ, retention, xóa dữ liệu và bảo vệ log/backup/test**. Quyền giải mã cần gắn với nhu cầu thực, thay vì cấp quyền cho mọi thành phần chỉ vì chúng đang cùng sử dụng một database.

> **Nguyên tắc trọng tâm:** **Có khóa hoặc quyền gọi KMS không đồng nghĩa có quyền xem mọi plaintext.** Chỉ giải mã khi **actor/workload được xác thực**, **field và record được cấp quyền**, **purpose được phép**, **key scope đúng**, và **đầu ra tiếp tục được giới hạn theo dữ liệu tối thiểu**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Decrypt permission ở KMS**, **authorization theo ứng dụng**, và **quyền export/share plaintext**.
2. Thiết kế ma trận **actor × workload × tenant × record × field × purpose × action × thời gian**.
3. Xây luồng quyết định **deny by default**, kiểm tra quyền trước khi gọi KMS và kiểm tra lại tại điểm chia sẻ.
4. Hiểu mối quan hệ giữa **DEK, KEK, envelope encryption, encryption context/AAD, key grants** và phạm vi quyền.
5. Phòng tránh **confused deputy, IDOR/BOLA, cross-tenant decrypt, decrypt oracle** và cấp quyền quá rộng.
6. Quản trị **JIT/temporary access, break-glass, service identity, rotation, revocation, outage** và key compromise.
7. Thiết kế code Java/Spring, policy YAML, SQL projection, audit và kiểm thử có thể đánh giá trên hệ thống thật.
8. Liên kết quyền giải mã với **retention/deletion, cache, log, export, backup và quyền của bên nhận**.

## 2. Ba tầng quyết định: cryptographic capability, data authorization, data use

Từ “được giải mã” rất dễ bị hiểu nhầm. Cần phân biệt:

| Tầng | Câu hỏi | Ví dụ | Nếu chỉ có tầng này |
| --- | --- | --- | --- |
| **1. Cryptographic capability** | Workload có thể gọi **Decrypt/Unwrap** hoặc sử dụng đúng khóa không? | KMS IAM cho delivery-service gọi decrypt trên key A. | Service có thể giải mã ciphertext dùng key A, nhưng chưa biết **record/field nào hợp lệ cho người gọi**. |
| **2. Data authorization** | Actor/workload có quyền **đọc nội dung của đối tượng, trường và tenant đó** không? | Agent được phân công ticket X, role đủ đọc contact đã duyệt. | Có thể biết actor được đọc, nhưng nếu không có khóa hoặc grant KMS thì không thể giải mã. |
| **3. Purpose/use/egress restriction** | Plaintext được dùng **để làm gì, đưa tới đâu, bao lâu, có cần đầy đủ không**? | Phone chỉ dùng trong luồng giao hàng được duyệt, không gửi tới BI. | Quyền xem nội bộ không mặc nhiên cho xuất danh sách ra đối tác. |

**Quyền thực tế phải thỏa cả ba tầng.** Tính đúng đắn còn phụ thuộc trạng thái hiện tại (assignment, phiên bản nội dung, key/grant bị thu hồi, hạn cho phép).

### Ví dụ bốn yêu cầu

| Yêu cầu | Key capability | Data permission | Use permission | Quyết định |
| --- | --- | --- | --- | --- |
| Delivery Service lấy phone của đơn đang được carrier phân công. | Có, đúng key scope. | Có, đúng tenant/order/field. | Có, cần liên hệ theo luồng được phép. | Có thể **ALLOW scoped decrypt**. |
| Analytics job lấy plaintext mọi phone “để đếm số khách”. | Không cần. | Không có field permission. | Mục đích có thể đạt bằng dữ liệu tổng hợp. | **DENY**, dùng projection/aggregate. |
| Support agent đang xử lý ticket hợp lệ nhưng xin toàn bộ purchase_history. | Service có thể có khả năng gọi key. | Ticket không tự cấp quyền mọi field. | Use case không chứng minh nhu cầu. | **DENY hoặc yêu cầu review**. |
| Người dùng không thuộc tenant nhưng biết record_ref. | Bất kể key của backend. | Không có quyền object. | Không hợp lệ. | **DENY trước decrypt**. |

### Quyền đọc ciphertext có phải quyền giải mã không?

**Không.** Một job có thể được phép copy ciphertext phục vụ backup, replication hoặc migration mà không có quyền KMS decrypt. Ngược lại, service có decrypt capability nhưng không được phép đọc dữ liệu của khách ở tenant khác. Nếu ứng dụng cho caller gửi ciphertext tùy ý đến một endpoint có key lớn và trả plaintext, hai tầng đã bị trộn nguy hiểm.

## 3. Decrypt permission không đồng nghĩa encrypt, sign hay key admin

Các thao tác khóa có ý nghĩa và rủi ro khác nhau. Khi thiết kế IAM/key policy, phân quyền theo **đúng operation cần dùng**, không cấp nhóm “all cryptographic operations” cho mọi service.

| Operation | Mục tiêu | Có nhất thiết cần decrypt permission? |
| --- | --- | --- |
| **Encrypt** | Biến plaintext thành ciphertext bằng key hoặc DEK hợp lệ. | Không; có thể tạo service chỉ được mã hóa. |
| **Generate data key** | Tạo DEK, có thể nhận DEK plaintext và phiên bản đã wrap tùy API. | Không phải cùng quyền Decrypt, nhưng **DEK plaintext** là khả năng nhạy cảm và phải giới hạn. |
| **Decrypt / UnwrapKey** | Khôi phục plaintext hoặc DEK từ ciphertext/wrapped DEK. | **Có**, theo key policy/identity/context. |
| **ReEncrypt / Rewrap** | Chuyển lớp khóa hoặc ciphertext sang phạm vi key khác theo API. | Có thể tránh đưa plaintext cho caller trong một số cơ chế, nhưng vẫn là **khả năng chuyển dữ liệu nhạy cảm** cần quyền chặt. |
| **Sign / Verify** | Ký hoặc xác minh chữ ký. | Là loại thao tác khác; ký không tự cho quyền giải mã. |
| **Describe / List** | Xem metadata key. | Không tự cho decrypt, nhưng metadata có thể nhạy cảm. |
| **Rotate / Disable / Schedule deletion** | Quản trị vòng đời key. | Không đồng nghĩa quyền xem plaintext; có thể gây mất khả năng đọc dữ liệu. |
| **Manage grants / key policy** | Cấp quyền cho những chủ thể khác. | Có thể làm tăng quyền gián tiếp nên phải quản trị nghiêm ngặt. |

**Không cấp quyền quản trị key chỉ vì workload cần encrypt hoặc decrypt.** Một đội vận hành KMS có thể cần quyền thay đổi policy nhưng không nên mặc định có quyền xuất plaintext nghiệp vụ. Ngược lại, một API đủ quyền trả masked phone không cần được cấp ManageGrants hoặc quyền destroy key.

**Chú ý phạm vi nền tảng:** tên API, IAM condition và cách KMS sử dụng encryption context khác nhau theo nhà cung cấp/HSM. Bài trình bày nguyên tắc, không giả định mọi KMS có cùng chính sách ở cấp field hoặc record.

## 4. Mô hình quyết định quyền giải mã

Một authorization engine có thể xem:

~~~text
decryptDecision = evaluate(
    verified_actor,
    authenticated_workload_identity,
    action,
    trusted_tenant_and_object,
    current_asset_version_and_classification,
    requested_field_set,
    approved_purpose_and_processing_conditions,
    authorized_recipient_and_channel,
    active_assignment_or_relationship,
    approved_key_scope,
    current_grants_and_expiry,
    security_policy_version
)
~~~

### Các chiều bắt buộc xác định

| Chiều | Câu hỏi kiểm tra | Nguồn tin cậy |
| --- | --- | --- |
| **Actor** | Ai khởi xướng yêu cầu, đã xác thực chưa? | Identity provider/session/định danh đã xác minh. |
| **Workload** | Service nào thực thi decrypt, đang chạy ở môi trường nào? | Workload identity, mTLS/service account và attestation khi phù hợp. |
| **Action** | View masked, view full, decrypt for process, export hay bulk decrypt? | Chính sách action và endpoint contract. |
| **Tenant** | Bản ghi thuộc tenant nào, actor có nằm đúng tenant không? | Tenant membership/object registry do server xác minh. |
| **Object/record** | Actor có quan hệ hợp lệ với record cụ thể không? | Owner, assignment, ReBAC, row-level policy. |
| **Field** | Có cần plaintext của phone, address, note hoặc secret? | Field registry và purpose-to-field mapping. |
| **Purpose** | Nhiệm vụ được duyệt là gì; còn hiệu lực không? | Workflow/purpose registry và điều kiện xử lý áp dụng. |
| **Recipient/egress** | Plaintext đến UI, nội bộ hay đối tác nào? | Recipient registry, export/sharing contract. |
| **Context** | Thời hạn, trạng thái phiên, rủi ro thiết bị, số lượng? | Policy engine và nguồn sự kiện hiện hành. |
| **Key scope** | KeyRef/DEK thuộc loại dữ liệu và tenant nào? | Key registry/KMS, metadata tin cậy. |
| **Hold/deletion state** | Dữ liệu đã hết mục đích, bị hạn chế hay đã xóa? | Retention/deletion ledger và asset lifecycle. |

### Pseudocode nguyên tắc

~~~text
ALLOW_DECRYPT only if:
    actor_authenticated
    AND workload_identity_trusted_and_approved
    AND actor_may_perform_requested_action
    AND object_belongs_to_authorized_tenant_and_scope
    AND actor_has_current_relationship_to_object
    AND requested_fields_subset_of_approved_purpose_fields
    AND object_label_version_and_processing_conditions_allow_use
    AND key_ref_belongs_to_the_allowed_tenant_asset_purpose_scope
    AND grant_is_current_and_not_revoked
    AND no_non_overridable_prohibition
OTHERWISE:
    DENY / HOLD without decrypting or returning protected data
~~~

**“HOLD” là trạng thái chờ đánh giá nghiệp vụ**; tại điểm giải mã/chia sẻ nó phải hành xử như **chưa được phép lấy plaintext**, không phải trả dữ liệu trước rồi review sau.

## 5. Kiến trúc: policy decision khác decryption enforcement

Một thiết kế có trách nhiệm nên tách:

- **PDP (Policy Decision Point):** đánh giá quyền actor, mục đích, field, row, tenant, phiên bản và hành động.
- **PEP (Policy Enforcement Point):** thực thi ở API, worker, decrypt broker hoặc adapter trước khi có plaintext/egress.
- **Key access boundary:** IAM/KMS/HSM quyết định workload có thể dùng key hay không, ghi sự kiện phù hợp.
- **Data access boundary:** query/repository giới hạn record và lấy đúng encrypted fields.
- **Output boundary:** serialize/transfer DTO đã duyệt, không tự đổ full entity và token vào response.

~~~mermaid
flowchart TD
    U["Actor / caller identity"] --> API["API/service entrypoint"]
    API --> AUTH["PDP: tenant, record, field, purpose, action"]
    REG["Classification, assignment, purpose, grant registry"] --> AUTH
    AUTH --> G{"Explicit scoped allow?"}
    G -- "No / unclear" --> DENY["Deny or hold: no plaintext"]
    G -- "Yes" --> QUERY["Row/field-limited encrypted projection"]
    DB[("Data store: encrypted envelopes")] --> QUERY
    QUERY --> KEY["Key scope + KMS permission checks"]
    KMS[("KMS/HSM: managed key rights")] --> KEY
    KEY --> DEC["AEAD decrypt / verify context"]
    DEC --> MIN["Minimal business operation / masked DTO"]
    MIN --> OUT["Recipient authorization + approved channel"]
    OUT --> REC["Verified recipient"]
    DENY -. "Reason code only" .-> AUDIT[("Minimal audit")]
    KEY -. "Key operation metadata" .-> AUDIT
    OUT -. "Outcome, not raw payload" .-> AUDIT
~~~

**Không xem PDP Allow là bằng chứng plaintext đã được bảo vệ end-to-end.** Một adapter có thể bỏ qua field set, gửi đến nhầm recipient hoặc log object sau decrypt. Cần test **điểm phát dữ liệu thật**.

### Đặt check ở đâu?

Nếu **authorization xảy ra sau khi decrypt**, service có thể đã đưa plaintext vào memory, debug, metrics hoặc exception dù cuối cùng trả HTTP 403. Nên **kiểm tra actor/record/field/purpose trước khi lấy hoặc unwrap key**, và kiểm tra lại khi data/assignment đổi hoặc trước khi chuyển qua boundary khác.

## 6. Chia quyền theo vai trò, thuộc tính và quan hệ

**RBAC** mô tả vai trò; **ABAC** mô tả thuộc tính; **ReBAC** mô tả quan hệ. Với decrypt permission của dữ liệu nghiệp vụ, thường cần kết hợp, vì một vai trò chung ít khi xác định đủ phạm vi.

| Mô hình | Ví dụ điều kiện | Điểm thiếu nếu dùng một mình |
| --- | --- | --- |
| **RBAC** | DELIVERY_OPERATOR có thể xử lý liên hệ giao hàng. | Operator được giao **những đơn nào**? |
| **ABAC** | Tenant của actor và record giống nhau, asset label cho phép action. | Có thể thiếu assignment/case và điều kiện mục đích. |
| **ReBAC** | Actor được phân công shipment hoặc ticket cụ thể. | Chưa giới hạn field/key/purpose/egress. |
| **Field policy** | contact_phone chỉ dùng cho nhiệm vụ cần liên hệ. | Phải ghép với row/tenant và actor đáng tin. |
| **KMS IAM/key grants** | Delivery workload có quyền unwrap trên một nhóm key. | KMS thường không tự biết nhân viên đang được phân công đơn X hay không. |

**Kết luận:** “Support staff” không nên tự có quyền decrypt toàn bộ customer data. Tương tự, “Service Account có Decrypt” không nên được hiểu là “mọi caller của service đều được decrypt”.

### Đối chiếu scope từ nguồn tin cậy

Client có thể gửi **record_ref, requested_field** và purpose_ref như **yêu cầu**. Server phải xác nhận với identity, registry, current assignment và policy hiện hành. Không tin các thuộc tính như **tenant=other-company**, **approved=true** hay **role=admin** do caller tự khai.

## 7. KMS IAM/key policy chỉ bảo vệ một phần của bài toán

Một KMS có thể xác thực **workload identity**, quản lý key policy/grant, áp điều kiện trên key và một số **encryption context** tùy nền tảng. Nhưng nó thường không biết đầy đủ **object permission trong ứng dụng**.

### Những câu hỏi dành cho KMS

1. **Ai được gọi Encrypt và ai được gọi Decrypt/Unwrap?** Cấp tối thiểu theo service role.
2. **Key nào thuộc tenant/asset class nào?** Không để service một tenant tùy ý dùng key tenant khác.
3. **Ai tạo/sửa policy hoặc grants?** Người có khả năng cấp quyền gián tiếp cần kiểm soát cao.
4. **Có ràng buộc context/nguồn gọi không?** Nếu nền tảng hỗ trợ, dùng condition trên nguồn tin cậy thay vì tin string caller cung cấp.
5. **Mỗi decrypt operation có log metadata không?** Audit không nên lưu raw ciphertext/plaintext hay key.
6. **Có kế hoạch rotate/revoke và xử lý quyền còn cache không?** IAM change không tự giải quyết khóa đã unwrap trước đó.
7. **Key scope có phù hợp với data minimization không?** Một key toàn công ty có blast radius lớn.

### Chênh lệch giữa key policy và application policy

~~~text
KMS view:
  service identity = delivery-service
  key = tenant-A-contact-key
  operation = Decrypt
  result = permitted

Application view:
  actor = support-agent-42
  record = shipment-009
  tenant = A
  assignment = not assigned
  requested field = recipient_phone
  result = DENY
~~~

KMS **có thể cho phép cryptographic operation**, nhưng ứng dụng phải từ chối yêu cầu trước khi gọi KMS trong tình huống này. Đây không phải KMS bị lỗi; nó được thiết kế để quản lý khả năng mật mã theo scope của nó.

### Không lạm dụng wildcard

Grant kiểu **decrypt tất cả keys cho mọi role của một môi trường** làm cho việc chia theo tenant hoặc nhãn kém ý nghĩa. Cần **key selection and grant evaluation theo asset/tenant/workload**, cùng quy trình loại bỏ quyền không còn cần. Trong các hệ có key alias, phải xem alias và key version có thể đổi đích, không cho client tự đặt alias của tenant khác.

## 8. Envelope encryption: ai thật sự được thấy DEK?

Với **envelope encryption**, một **DEK** mã hóa dữ liệu thực; DEK được **wrap** bằng **KEK** trong KMS/HSM hoặc cơ chế đã duyệt. Ứng dụng có thể lưu **ciphertext + wrapped DEK + key_ref + nonce/tag/AAD metadata**.

### Các mức khả năng

| Thành phần | Có thể thấy | Quyền cần |
| --- | --- | --- |
| Database reader | Ciphertext, wrapped DEK và metadata. | Quyền truy cập DB theo scope; không tự có plaintext. |
| Backup service | Bản lưu ciphertext/wrapped DEK. | Quyền sao lưu đúng tài sản; không nhất thiết có Decrypt. |
| Application decrypt worker | Có thể nhận **plaintext DEK** từ KMS rồi giải mã local, tùy mô hình. | Workload decrypt grant **và** authorization nghiệp vụ trước xử lý. |
| HSM-bound service | Có thể yêu cầu thao tác bên trong vùng bảo vệ mà không xuất key theo thiết kế. | Operation grant và policy; vẫn cần quyền dữ liệu ứng dụng. |
| Export service | Có thể tạo DTO chứa plaintext nếu use case yêu cầu. | Quyền **đọc/giải mã và export cho recipient**; đây là các hành động tách biệt. |

**KMS Decrypt trên wrapped DEK có thể trả DEK plaintext**, sau đó ứng dụng tự giải mã nhiều field. Audit KMS thường chỉ thấy **unwrap operation**, không thấy chính xác bao nhiêu record được giải mã local bằng DEK đó. Điều này rất quan trọng với **key scope, TTL/cache và audit ứng dụng**.

### Blast radius của một DEK

Nếu toàn bộ customer table dùng một DEK, service unwrap một lần có thể giải mã một lượng lớn dữ liệu mà không gọi KMS thêm. Cần xem xét **phân chia DEK theo tenant/asset/object**, giới hạn quyền data reads và kết quả truy cập plaintext. Một DEK cho mỗi object có chi phí metadata/recovery cao hơn, không phải lúc nào cũng cần; chọn theo threat model, quy mô và khả năng vận hành.

### Không nhầm quyền cấp data key

Một API có thể **GenerateDataKey** và trả DEK plaintext cho app để encrypt. Dù thao tác đó không tên “Decrypt”, nó vẫn đưa **key material** vào memory và cần kiểm soát. Cấp quyền này cho caller không đáng tin hoặc đưa plaintext DEK vào log là một rủi ro độc lập.

## 9. AAD và encryption context: ràng buộc mật mã không thay authorization

**AEAD Additional Authenticated Data (AAD)** là dữ liệu **không được mã hóa nhưng được xác thực cùng ciphertext**. Nó có thể ràng buộc ciphertext với **tenant_ref, record_ref, field_id, format_version**. Nếu dùng AAD sai khi decrypt, xác minh tag phải thất bại.

Một số KMS có **encryption context** được xác thực, có thể dùng làm điều kiện key policy/grant tùy nhà cung cấp. **AAD ở tầng ứng dụng và encryption context ở KMS là hai lớp**, có thể trùng ý nghĩa nhưng không tự liên thông. Việc ghi một chuỗi **tenant=A** trong context **không chứng minh** caller thuộc tenant A.

### Ví dụ context đúng hướng

~~~json
{
  "tenant_ref": "tenant-demo-A",
  "record_ref": "shipment-demo-008",
  "field_id": "recipient_phone",
  "envelope_version": "v2"
}
~~~

Context cần được lấy từ **bản ghi đã được xác minh, owner registry và key mapping tin cậy**. Không chấp nhận API:

~~~json
{
  "ciphertext": "base64-placeholder",
  "tenant_ref": "tenant-demo-B",
  "purpose": "approved",
  "approved": true
}
~~~

rồi mặc định gọi KMS bằng các trường đó. Mẫu request thứ hai chỉ là **dữ liệu caller tự khai** và không đủ bằng chứng quyền.

### Tránh nhầm lẫn khi chuyển record

Nếu field đã được mã hóa với **AAD chứa record_ref/tenant**, việc di chuyển sang tenant khác hoặc đổi ID có thể yêu cầu **giải mã có quyền theo context cũ và mã hóa lại có quyền theo context mới**. Không tự sửa metadata để làm ciphertext “thuộc” một tenant mới. Cần cân nhắc concurrency, audit và current consent/processing condition.

### AAD có thể lộ metadata

AAD hoặc encryption context có thể xuất hiện trong envelope/log của KMS và **không được mã hóa** theo AEAD. Tránh đưa **số điện thoại, email, bí mật, lý do sức khỏe** hoặc dữ liệu không cần vào context. Dùng **định danh tối thiểu, ổn định**; đánh giá khả năng liên kết/retention của chúng.

## 10. Ma trận quyền giải mã theo chức năng

Giả sử một tenant có:

~~~text
order_ref, delivery_status, province_code,
recipient_phone, delivery_address, free_text_support_note,
payment_reference, api_integration_secret
~~~

| Chức năng | Phải đọc gì? | Có cần decrypt? | Quyền không nên có |
| --- | --- | --- | --- |
| **Customer status screen** | order_ref, status của đơn người dùng được phép xem. | Không cần decrypt phone/address. | KMS grants cho contact, payment, secret. |
| **Carrier delivery service** | Đơn đang phân công và dữ liệu giao thực sự cần. | Có thể cần phone/address tùy phương thức và điều kiện. | Mọi tenant, purchase history hoặc payment details. |
| **Support ticket worker** | Trường phục vụ case/ticket được phân công. | Có điều kiện theo field/row và purpose. | Bulk decrypt toàn bộ hồ sơ hoặc secret tích hợp. |
| **Analytics job** | province_code, kỳ, trạng thái hoặc tổng hợp. | Thường không cần decrypt raw address. | Quyền contact decrypt vì “có thể hữu ích”. |
| **Partner notification adapter** | Kênh liên hệ được chọn và nội dung tối thiểu. | Có điều kiện với email **hoặc** phone theo kênh. | Cả email lẫn phone nếu chỉ dùng một kênh. |
| **Database operator** | Schema, backup metadata, health. | Không tự cần plaintext nghiệp vụ. | KMS decrypt mọi keys chỉ vì có quyền vận hành DB. |
| **Key administrator** | Key state, grant policy, usage metadata. | Không tự cần quyền xem hồ sơ khách. | Tự truy vấn và xuất bản ghi plaintext. |
| **External recipient** | Field thuộc contract được duyệt. | Có thể nhận plaintext đã được chuyển theo luồng hợp lệ hoặc ciphertext mã hóa cho recipient. | Trực tiếp gọi KMS nội bộ theo grant rộng. |

**Quyền khác nhau theo field và use case**: role SUPPORT không tự mở Decrypt recipient_phone; cần relation với ticket, một purpose đã được duyệt, key scope và giới hạn thời gian khi thích hợp.

## 11. Purpose-to-field mapping trước khi cấp quyền khóa

Một sai lầm kiến trúc là thấy nhu cầu hiển thị số điện thoại ở một màn hình rồi **cấp KMS decrypt toàn bộ customer records cho frontend API**. Đầu tiên xác định **mục đích**, sau đó field tối thiểu và cách biểu diễn:

| Purpose | Dữ liệu thật sự cần | Phương án ưu tiên | Cần giải mã đầy đủ? |
| --- | --- | --- | --- |
| Xem tiến độ giao. | delivery_status, time. | SQL/DTO projection không có contact. | **Không**. |
| Tính số đơn theo tỉnh. | province_code và trạng thái. | Tính toán ở nguồn; đánh giá nhóm nhỏ. | **Không** cần raw address nếu mã tỉnh đã có nguồn đúng. |
| Xác minh kênh liên hệ tồn tại. | has_contact hoặc dạng masked hợp lệ. | Server tạo flag/giá trị rút gọn. | Có thể cần service xử lý nhưng **recipient không nhận raw**. |
| Gọi người nhận khi giao. | Phone cho đơn đang giao, khi phương thức này được duyệt. | Restricted decrypt trong delivery service, không log, không bulk export. | **Có điều kiện**. |
| Gửi email nhắc lịch. | Email theo kênh đã chọn. | Adapter chỉ decrypt contact_email cho appointment được phép. | **Có điều kiện**. |
| Xử lý báo cáo thanh toán. | Tham chiếu thanh toán được duyệt. | Chỉ contract của payment provider. | Không cần decrypt địa chỉ hoặc phone nếu payment flow không đòi. |

**Nếu không cần raw field, không cấp decrypt.** Thậm chí khi caller được phép xem **masked phone**, service có thể trả giá trị masked trong vùng tin cậy, nhưng không cần trao **quyền decrypt** cho cả frontend, analytics hay đối tác. Quan trọng là ai thực sự có khả năng giải mã và ở đâu.

### Decrypt permission không mở rộng từ nhãn

Nhãn **Confidential** chỉ định yêu cầu bảo vệ, **không tạo grant** cho người mang vai trò “confidential-reader”. Nhãn **Internal** cũng không cho mọi nhân viên decrypt một cách mặc định; quyền vẫn phải theo nhiệm vụ, record và purpose.

## 12. BOLA/IDOR và quyền theo hàng trước khi giải mã

**Broken Object Level Authorization (BOLA)** hoặc **Insecure Direct Object Reference (IDOR)** xảy ra khi caller có thể đưa ID object và hệ thống trả dữ liệu mà không kiểm tra quyền với **chính object đó**.

### Anti-pattern

~~~text
GET /api/contact/shipments/SHIP-009

backend:
  envelope = db.getByShipmentRef("SHIP-009")
  plaintext = kmsDecrypt(envelope)
  return plaintext
~~~

Một người biết hoặc đoán được mã shipment có thể lấy số liên hệ, ngay cả khi backend/service account chỉ được cấp KMS Decrypt để phục vụ nghiệp vụ. **KMS hoạt động đúng nhưng authorization nghiệp vụ thất bại**.

### Quy trình phù hợp hơn

~~~text
1. Verify caller identity and server-derived tenant.
2. Verify shipment belongs to the same authorized tenant.
3. Verify caller has an active assignment/relation to shipment.
4. Verify purpose and requested field are explicitly permitted.
5. Verify current record/version, classification and sharing restrictions.
6. Retrieve only the encrypted field and required metadata.
7. Resolve only the approved key scope under trusted workload identity.
8. Decrypt/verify AEAD in the controlled processing boundary.
9. Deliver a minimal result to the allowed next step or recipient.
10. Audit decision and outcome without raw sensitive values.
~~~

**Không “check quyền bằng cách thử decrypt”.** Tag AEAD xác minh ciphertext/context, không xác minh actor có quyền nghiệp vụ. Nếu database projection không tìm thấy record, ứng dụng nên trả lỗi an toàn, tránh phân biệt quá chi tiết giữa **record không tồn tại** và **record có tồn tại nhưng caller không có quyền**.

### Multi-tenant joins phải có tenant scope

Một carrier được phân công shipment có thể chỉ được xem dữ liệu của **những đơn trong tenant được phép**, không phải tất cả shipment có cùng shipment_ref. **Join thiếu tenant key** hoặc kiểm tra tenant sau khi đọc payload là lỗi thường gặp. Quyền decrypt phải đi cùng **row-level scoping** ngay tại nguồn.

## 13. Confused deputy và decrypt oracle

**Confused deputy** là tình huống một thành phần có quyền cao bị người gọi ít quyền điều khiển để thực hiện hành động mà người gọi không được phép. Trong bài này, một **Decryption Service** có quyền KMS rộng có thể trở thành deputy.

### Một API decrypt nguy hiểm

~~~json
{
  "ciphertext_b64": "UNTRUSTED_CIPHERTEXT_PLACEHOLDER",
  "key_ref": "any-key-alias",
  "tenant": "another-tenant",
  "reason": "support",
  "approved": true
}
~~~

Nếu service nhận nguyên **key_ref, tenant, ciphertext, approved** từ request, gọi KMS và trả plaintext cho caller, nó đã cho người gọi sử dụng **key permission của service**. Dù KMS được cấu hình chỉ cho decryption-service hoạt động, người không có quyền nghiệp vụ vẫn có thể hưởng kết quả.

### Mẫu API đúng hướng

~~~json
{
  "shipment_ref": "SHIP-DEMO-104",
  "requested_action": "CONTACT_ASSIGNED_RECIPIENT"
}
~~~

Backend **không nhận key_ref từ caller**; nó dùng danh tính đã xác thực, purpose từ workflow đáng tin, metadata current shipment và key registry để chọn envelope/key. Nếu chỉ cần gửi thông báo, backend có thể **sử dụng plaintext nội bộ để gọi kênh liên hệ** rồi trả **operation receipt**, không trả phone nguyên vẹn cho caller.

### Các biện pháp chống decrypt oracle

1. **Chỉ hỗ trợ business operations đã định nghĩa** thay vì endpoint giải mã ciphertext bất kỳ.
2. **Caller/tenant/object/field/purpose được xác minh trước** khi gọi KMS hoặc unwrap DEK.
3. **KeyRef và encryption context lấy từ registry tin cậy**, không lấy trực tiếp từ payload caller.
4. **Quyền key của service giới hạn theo key set**; không dùng wildcard toàn tổ chức.
5. **Rate/bulk limits** cho thao tác có nguy cơ trích xuất nhiều record; không chỉ dựa vào số request.
6. **Response tối thiểu**: trả trạng thái tác vụ nếu caller không cần raw field; chỉ trả masked hoặc full theo đúng action.
7. **Không khác biệt lỗi quá chi tiết** làm lộ sự tồn tại record, key hoặc nội dung.
8. **Audit cả authorized actor và workload**, vì chỉ log service identity sẽ che ai yêu cầu hành động.

### Tránh token/claim đại diện sai

Một service-to-service call có thể dùng **workload identity của service** và **end-user context**. Không nên tin header như **X-User-Role: Admin** tự client đặt. Dùng token/claims do nguồn xác thực tin cậy ký, audience/scope phù hợp, và kiểm tra policy theo **actor thực + operation hiện tại**. Không coi service token có phạm vi rộng là quyền thay mặt bất kỳ người dùng nào.

## 14. Java/Spring Boot: kiểm tra quyền trước decrypt

Ví dụ sau minh họa **service nghiệp vụ thực hiện liên hệ cho shipment đã phân công**, thay vì tạo endpoint trả phone. Các type **TrustedActor, AuthorizedContactScope, ShipmentAuthorization, EncryptedContactRepository, AuthorizedKeyGateway, CarrierContactGateway, ContactReceipt** là abstraction giả định cần triển khai bằng identity, repository, KMS và adapter thực tế.

### 14.1. Service phân lớp quyền

~~~java
package com.example.delivery;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeliveryContactService {

    private final ShipmentAuthorization authorization;
    private final EncryptedContactRepository repository;
    private final AuthorizedKeyGateway keyGateway;
    private final CarrierContactGateway contactGateway;
    private final SecurityAudit audit;

    public DeliveryContactService(
        ShipmentAuthorization authorization,
        EncryptedContactRepository repository,
        AuthorizedKeyGateway keyGateway,
        CarrierContactGateway contactGateway,
        SecurityAudit audit
    ) {
        this.authorization = authorization;
        this.repository = repository;
        this.keyGateway = keyGateway;
        this.contactGateway = contactGateway;
        this.audit = audit;
    }

    @Transactional(readOnly = true)
    public ContactReceipt contactAssignedRecipient(
        TrustedActor actor,
        String shipmentRef
    ) {
        // Authorize actor + tenant + shipment + field + purpose.
        // This scope is minted by a trusted service, never by the client.
        AuthorizedContactScope scope =
            authorization.requireCurrentContactPermission(
                actor, shipmentRef, "assigned_delivery_contact"
            );

        // Repository selects ciphertext only for the authorized object.
        EncryptedPhoneEnvelope envelope =
            repository.findAuthorizedPhoneEnvelope(
                scope.tenantRef(),
                scope.shipmentRef(),
                scope.currentAssignmentRef(),
                scope.assetVersion()
            ).orElseThrow(AccessNotAvailableException::new);

        // Gateway checks workload/key grant and envelope binding.
        // It must not use a caller-supplied arbitrary key reference.
        String phone = keyGateway.decryptPhone(
            scope, envelope
        );

        // A permitted action, not a bulk raw-phone API response.
        ContactReceipt result =
            contactGateway.contactForApprovedDelivery(scope, phone);

        audit.recordContactOperation(
            scope.actorRef(),
            scope.shipmentRef(),
            scope.purposeRef(),
            "recipient_phone",
            result.outcomeCode()
        );
        return result;
    }
}
~~~

**Giới hạn quan trọng:** đoạn code thể hiện trình tự chính sách, **không biên dịch độc lập** vì các abstraction chưa được triển khai. **@Transactional(readOnly = true)** không bảo đảm một giao dịch phân tán cùng KMS và partner API, và giữ transaction DB mở trong lúc gọi mạng có thể không phù hợp production. Trong hệ thống thật nên tách transaction/bước gửi, quản lý **assignment change/TOCTOU**, key version, retry, idempotency và tránh giữ plaintext lâu. Kiểm tra quyền phải có hiệu lực **tại thời điểm thực sự sử dụng/chuyển dữ liệu**.

### 14.2. Tách “view masked” khỏi “decrypt full”

~~~text
view_status:
  query: order_ref, delivery_status
  decrypt_phone: false

view_masked_contact:
  business_authorization: required
  backend_may_decrypt: only_if_needed_for_masking
  response: masked_phone_or_contact_available_flag
  export_full_phone: false

contact_assigned_recipient:
  business_authorization: active_assignment_plus_purpose
  backend_decrypt: allowed_for_field_scope
  response: operation_receipt_or_strictly_approved_contact
  bulk_export: false
~~~

**Trả masked phone** vẫn có thể cần backend giải mã; khác biệt là **người nhận không được raw phone** và service nào phải decrypt được kiểm soát. Nếu có thể trả **contact_available=true** từ một thuộc tính dẫn xuất đáng tin, tránh decrypt phone chỉ để hiển thị một flag.

### 14.3. Không để annotation authorization làm lớp duy nhất

Một endpoint có thể dùng Spring Security để kiểm tra vai trò sơ bộ:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DeliveryContactControllerExample {

    private final DeliveryContactApplicationFacade facade;

    public DeliveryContactControllerExample(
        DeliveryContactApplicationFacade facade
    ) {
        this.facade = facade;
    }

    @PostMapping("/api/shipments/{shipmentRef}/contact")
    @PreAuthorize("hasAuthority('DELIVERY_CONTACT_REQUEST')")
    public ContactReceipt contact(@PathVariable String shipmentRef) {
        return facade.contactWithTrustedCurrentActor(shipmentRef);
    }
}
~~~

**DeliveryContactApplicationFacade và ContactReceipt** là thành phần giả định. **@PreAuthorize** chỉ có hiệu lực khi method security được bật và cấu hình đúng. Quyền **DELIVERY_CONTACT_REQUEST** là quyền được gọi thao tác, **không phải quyền đọc mọi shipment**; facade và domain service vẫn phải check **tenant, object, field, purpose, actor và current assignment**. Cần test cả endpoint trực tiếp, call nội bộ, batch job và phương thức không đi qua controller.

### 14.4. Ngăn log plaintext từ lỗi

Tránh:

~~~java
// Không nên:
// log.error("Could not contact {}: {}", phone, exception.getMessage());
// throw new RuntimeException("Phone " + phone + " invalid", exception);
~~~

Thay bằng **error_code, correlation_ref, field_id, tenant-scoped record_ref** đã cân nhắc privacy, và chỉ những metadata cần cho điều tra. Không ghi **DEK, ciphertext có thể gắn với dữ liệu, token phiên hoặc raw phone** như một cách debug mặc định.

## 15. SQL/JPA: giới hạn hàng và trường trước khi unwrap

**Không load full entity rồi mới xác minh quyền**. Với dữ liệu Confidential, query tối thiểu giúp hạn chế phạm vi ciphertext và metadata đi vào service không cần.

### 15.1. Anti-pattern

~~~sql
-- KHÔNG NÊN: không giới hạn tenant, assignment hoặc field.
SELECT *
FROM shipments
WHERE shipment_ref = :requested_shipment;
~~~

### 15.2. Projection theo assignment

~~~sql
-- SQL minh họa bảng giả định. Tenant/carrier được lấy từ identity đáng tin.
SELECT
    s.tenant_ref,
    s.shipment_ref,
    s.asset_version,
    c.phone_ciphertext,
    c.phone_nonce,
    c.phone_tag,
    c.phone_wrapped_dek_ref,
    c.phone_key_ref,
    c.phone_format_version
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
JOIN encrypted_delivery_contacts AS c
  ON c.tenant_ref = s.tenant_ref
 AND c.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :requested_shipment
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE
  AND s.asset_version = :authorized_asset_version;
~~~

**Lưu ý:** SQL chỉ giúp ràng buộc **đối tượng được phân công và trường ciphertext**. Cần check **thời điểm assignment, field action, purpose, KMS key scope, classification và grant** ở tầng chính sách phù hợp. Nếu assignment đổi giữa query và giao tiếp đối tác, phải xử lý **TOCTOU**. Không để client tự quyết :authorized_tenant hay :authenticated_carrier.

### 15.3. Khi chỉ xem status

~~~sql
SELECT
    s.shipment_ref,
    s.delivery_status,
    s.status_updated_at
FROM shipments AS s
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :requested_shipment;
~~~

Query trên **không chứa ciphertext contact**, nên service này không cần decrypt capability. Tuy nhiên vẫn cần **object authorization** bảo đảm caller được xem shipment tương ứng; không suy chỉ có tenant là đủ nếu trong tenant còn scope theo người dùng/role.

### Dữ liệu vừa xóa hoặc đã bị hạn chế

Nếu một field đã hết retention hoặc một mục đích bị thu hồi, cache/projection cũ có thể còn. Policy phải xét **lifecycle state/current version**, tránh decrypt hoặc xuất dữ liệu chỉ vì ciphertext vẫn vật lý tồn tại.

## 16. Key broker và phạm vi giải mã có thể xác minh

Một **decrypt/key broker** có thể tập trung điều phối KMS, xử lý key references và kiểm tra quyền. Tuy nhiên, broker cũng trở thành **điểm tập trung rủi ro**, nên phải bảo vệ hơn một service thường.

### Trách nhiệm rõ ràng

1. Nhận **TrustedRequestContext** đã xác minh từ ứng dụng nghiệp vụ, không nhận raw plaintext/key tùy ý từ client.
2. Kiểm tra quyền **actor và workload**, purpose, field, tenant, object, version, recipient/action và current policy.
3. Tra **key mapping** từ registry được quản trị; không chọn key dựa vào alias do caller kiểm soát.
4. Gọi **KMS theo operation được phép** và chỉ cho đúng wrapped DEK/envelope.
5. Xác thực **AAD/encryption context**, nonce, tag và format version; không bỏ qua lỗi.
6. Hạn chế trả plaintext; nếu được, broker thực hiện **một phép xử lý nghiệp vụ hẹp** và chỉ trả kết quả cần thiết.
7. Ghi audit với **actorRef/workloadRef/ruleRef/keyScopeRef/operation outcome** và correlation, không raw data.
8. Giới hạn **bulk operations, rate, concurrency và truy vấn từ identity có biểu hiện bất thường**.

### Cần hiểu quyền ở mức nào

| Kiểm soát | Ví dụ |
| --- | --- |
| **Workload identity** | Broker chỉ nhận yêu cầu từ service có danh tính xác thực và được phép. |
| **End-user context** | Nếu service thay mặt người dùng, broker kiểm tra token/delegation đáng tin phù hợp. |
| **Object action** | Chỉ shipment được phân công, không phải mọi object cùng tenant. |
| **Field** | Chỉ recipient_phone, không dùng quyền này để lấy support_note. |
| **Key scope** | Key hoặc DEK thuộc tenant/dataset được duyệt. |
| **Use restriction** | Chỉ gọi người nhận hoặc masked output; không tự xuất hàng loạt raw values. |
| **Expiry** | Quyền tạm hết hiệu lực khi task/assignment kết thúc. |
| **Audit** | Có thể biết *ai yêu cầu* và *service nào đã thực hiện*, không cần biết số phone. |

Nếu broker không thể xác minh một điều kiện quan trọng, nó phải **deny hoặc hold theo policy**, không suy allow từ việc caller có service credential.

## 17. Policy-as-data: quyền giải mã theo nhãn, mục đích và field

Policy dưới đây là **ví dụ tài liệu quản trị**, không phải cấu hình trực tiếp của Spring Security, một IAM provider hoặc KMS cụ thể.

~~~yaml
policy_id: decrypt_permission_governance
policy_version: 4
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  business: data_protection_owner
  security: platform_security
  key_technical: key_management_team
default: deny
scope:
  asset_classes:
    - delivery_contact
    - support_note
    - integration_secret
  environments:
    - production
required_conditions:
  - trusted_actor_identity
  - authenticated_workload_identity
  - active_purpose_and_processing_condition
  - current_object_tenant_and_record_authorization
  - approved_field_action_and_recipient_scope
  - current_asset_label_and_version
  - allowed_key_mapping_and_operation
  - no_non_overridable_prohibition
roles:
  analytics:
    allowed_decrypt_fields: []
    allowed_business_operations:
      - read_approved_aggregates
  delivery_service:
    allowed_key_scopes:
      - approved_delivery_contact_keys
    allowed_business_operations:
      - contact_assigned_recipient
    field_contracts:
      assigned_delivery_contact:
        allowed:
          - recipient_phone
        condition:
          - shipment_is_actively_assigned_to_verified_carrier
          - contact_method_is_necessary_and_approved
        forbidden:
          - purchase_history
          - payment_details
          - raw_integration_secret
    limits:
      permit_bulk_plaintext_export: false
      max_records_per_workflow: from_approved_contract
  support_service:
    allowed_business_operations:
      - handle_assigned_ticket
    decrypt_fields: case_scoped_allowlist
    require_active_case_assignment: true
key_controls:
  select_key_from_trusted_registry: true
  forbid_caller_supplied_arbitrary_key_id: true
  separate_test_and_production_keys: true
  restrict_decrypt_unwrap_grants_per_workload: true
  key_scope_review: tenant_asset_and_purpose_aware
  enforce_context_where_supported: true
  limit_data_key_cache_by_approved_policy: true
access_behavior:
  unknown_or_stale_object: deny_or_hold_without_decrypt
  unknown_field: deny
  wrong_tenant: deny
  expired_or_revoked_permission: deny
  policy_service_unavailable: deny_or_hold_without_decrypt
  aead_verification_failed: reject_and_security_event
  response_on_denial: safe_generic_error
break_glass:
  allowed_only_via_approved_incident_workflow: true
  require_authorized_approver_and_expiry: true
  non_overridable_prohibitions_remain_enforced: true
  independent_review_after_use: true
audit:
  store_plaintext: false
  store_raw_keys: false
  record_actor_and_workload_refs: true
  record_rule_and_field_identifiers: true
  record_kms_and_business_outcomes: true
  retention_ref: approved_crypto_audit_schedule
review_triggers:
  - new_field_or_asset_type
  - tenant_or_workload_identity_changed
  - assignment_or_processing_purpose_changed
  - key_rotation_or_grant_change
  - new_export_or_recipient
  - classification_or_asset_version_changed
  - incident_or_detected_overdecrypt
~~~

**YAML không tự tạo hiệu lực.** Mỗi điều kiện phải được triển khai vào **identity, policy engine, DB/repository, decrypt gateway, KMS IAM và điểm phát dữ liệu**, có test và owner. Ví dụ **approved_delivery_contact_keys** là tên nhóm logic cần mapping được quản trị; một KMS thực tế có thể dùng resource ARN, alias, key identifier hoặc operation khác.

### Không coi policy hiệu lực chỉ vì có trong repository

Một bản policy mới có thể chưa được gateway/KMS/worker nhận; một service cũ có thể vẫn dùng grant rộng. Cần **version rollout, compatibility plan, negative tests, audit effective permissions và rollback không mở quyền quá mức**.

## 18. Permission lifecycle: xin quyền, cấp, dùng, hết hạn và thu hồi

Decrypt permission không nên tồn tại vĩnh viễn vì một use case phát sinh một lần.

~~~mermaid
stateDiagram-v2
    [*] --> NotGranted
    NotGranted --> Requested: approved_business_need_requested
    Requested --> Denied: scope_or_purpose_not_permitted
    Requested --> PendingReview: high_impact_requires_review
    Requested --> Active: conditions_satisfied
    PendingReview --> Active: authorized_approval
    PendingReview --> Denied: rejected_or_expired
    Active --> Suspended: suspected_compromise_or_policy_issue
    Active --> Expired: grant_expired
    Active --> Revoked: assignment_or_purpose_ended
    Active --> Revalidate: asset_recipient_or_rule_changed
    Revalidate --> Active: current_scope_approved
    Revalidate --> Revoked: no_longer_allowed
    Suspended --> Revalidate: approved_remediation
    Revoked --> [*]
    Expired --> [*]
    Denied --> [*]
~~~

Đây là **mô hình nghiệp vụ**, không tuyên bố một API KMS có đúng các trạng thái này. **Grant ở tầng ứng dụng** và **KMS resource grant** cần được đồng bộ/đối soát phù hợp; thu hồi một grant business không nhất thiết lập tức xóa dữ liệu key cache.

### Just-in-time permission

Trong các use case nhạy cảm, có thể cấp khả năng decrypt **cho tác vụ hẹp trong thời gian giới hạn**, có owner và approval theo chính sách. Nhưng **JIT không có nghĩa cấp raw key thẳng vào browser**, cũng không có nghĩa mọi nền tảng hỗ trợ token một lần ở mức record. Có thể thiết kế **short-lived application grant** kết hợp workload IAM và kiểm tra object/field tại service.

### Tách cấp quyền và sử dụng quyền

Người có quyền **approve a grant** không tự có quyền **decrypt**; người có quyền **use decrypt key** không tự có quyền **sửa policy để cấp cho mọi người**. Những yêu cầu độc lập như **manage grants, decrypt/unwrap, export plaintext, bulk operations** nên có quy trình riêng và audit phù hợp.

### Gỡ quyền phải xét cả session/key cache

Sau revoke:

- Chặn **request mới** tại authorization gateway.
- Cập nhật policy/grants KMS trong mức độ cần thiết và theo đặc tính propagation của nền tảng.
- Xử lý **DEK đã unwrap đang cache**, session, worker job, batch và token đang tồn tại.
- Revalidate những tác vụ **async/retry** trước khi giải mã/gửi.
- Không hứa xóa được plaintext đã tải xuống bởi một recipient trước đó.

**Thời điểm revoke decision và thời điểm tất cả bản cache/quyền tạm hết hiệu lực có thể khác nhau**. Phải định nghĩa SLA và phát hiện khoảng hở, không báo “revoked everywhere” khi mới thay một ACL.

## 19. TOCTOU: quyền có thể đổi giữa kiểm tra và giải mã

**Time-of-check to time-of-use** là rủi ro khi một request được cho phép rồi **assignment, label, record owner hoặc recipient thay đổi** trước khi sử dụng plaintext.

### Dòng thời gian minh họa

~~~text
09:00 - Carrier A được phân công shipment X; quyền liên hệ hợp lệ.
09:01 - Service đánh giá và đưa công việc vào queue.
09:02 - Shipment X được chuyển sang Carrier B; quyền A bị thu hồi.
09:03 - Worker xử lý job cũ; nếu chỉ tin quyết định lúc 09:01,
        nó có thể decrypt và gửi phone cho Carrier A sai phạm vi.
~~~

### Cách giảm rủi ro

1. **Decision có gắn version:** asset_version, assignment_version, key/policy version, target recipient.
2. **Kiểm tra lại trước sử dụng/chuyển** với quy tắc current authority.
3. **Giới hạn thời gian sống** của task grant và job payload.
4. **Query chỉ theo current row scope**; có optimistic version/transaction khi thích hợp.
5. **Không lưu plaintext trong queue** để chờ gửi; queue chỉ chứa reference/approved scope đủ dùng.
6. **Retry và replay** không tự tái dùng quyền đã hết hạn.
7. Nếu hệ thống không thể đạt atomicity xuyên KMS/DB/partner, có **reconciliation và incident workflow** cho trường hợp phát hiện sau chuyển.

**Một decrypt thành công không chứng minh egress hợp lệ.** Khi plaintext rời service tới recipient, policy phải tiếp tục kiểm tra người nhận và mục đích, nhất là đối tác có thể thay đổi trong khi job chạy.

## 20. Key rotation và phân biệt rewrap với re-encrypt

Đổi khóa có thể ảnh hưởng đến quyền giải mã, nhưng bản chất phụ thuộc thiết kế:

- **KEK rotation / rewrap:** DEK vẫn dùng cho ciphertext, thay lớp bảo vệ DEK. Nếu **DEK bị lộ**, rewrap **không làm DEK cũ vô hại**.
- **DEK rotation / re-encrypt:** tạo DEK khác, mã hóa lại dữ liệu hợp lệ; cần quản lý nonce, AAD, version, hiệu năng và khả năng rollback.
- **Key disable/revoke:** ngăn sử dụng qua cơ chế key management theo trạng thái hiện hành; không chứng minh key đã biến mất khỏi mọi memory/cache/backup.
- **Key destroy:** có thể khiến dữ liệu không còn giải mã được; phải đánh giá dữ liệu còn retention, legal hold và DEK/key scope trước.

### Quyền trong giai đoạn migration

Một migration service có thể tạm cần **Decrypt theo key cũ và Encrypt theo key mới**, là quyền nhạy cảm hơn quyền encrypt thông thường. Cần **scope, owner, expiry, rate limit, audit, test dữ liệu giả, tính nhất quán và xử lý lỗi**. Không trao quyền toàn bộ tenant/production vĩnh viễn chỉ để chạy migration một lần.

### Đổi key không thay object authorization

Nếu Analytics Service vô tình được cấp decrypt toàn bộ customer contact, rotate key rồi cấp cùng grant rộng cho key mới **không sửa được lỗi quyền**. Cần xem lại **tại sao service có quyền, trường nào và purpose nào** trước khi triển khai vòng đời key.

## 21. Cache khóa và plaintext: giới hạn thời gian sống

Decrypt permission có hiệu lực **trong một hệ phân tán**, không chỉ tại KMS. Những thứ đã được tạo ra trước revoke có thể tiếp tục tồn tại:

| Nơi | Có thể chứa | Rủi ro |
| --- | --- | --- |
| **Application heap** | DEK plaintext, phone/address và DTO. | Debugger, heap dump, instrumentation hoặc service compromise. |
| **DEK cache** | Key đã unwrap cho nhiều lần decrypt. | Revoke KMS có thể không ngay lập tức ngăn decrypt local. |
| **Result cache** | Plaintext hoặc masked/full response. | Cache hit có thể bypass authorization mới. |
| **Message queue** | Full payload đưa chờ xử lý. | Caller/recipient đổi nhưng queue vẫn giữ plaintext cũ. |
| **Retry/DLQ** | Event/exception với raw fields. | Dữ liệu tồn tại lâu ngoài retention nghiệp vụ. |
| **Search/index** | Snippet hoặc token từ field được giải mã. | Người dùng thiếu quyền vẫn suy ra nội dung. |
| **Audit/log/trace** | Raw input/exception/decrypt context. | Tạo bản sao dữ liệu nhạy cảm và khó xóa. |
| **Browser/export** | Plaintext đã chuyển cho recipient. | Không thể thu hồi mọi bản đã tải chỉ bằng revoke KMS. |

### Thực hành giảm thiểu

- **Không cache raw field nếu không cần**. Nếu cần, phải có scope theo tenant/actor/purpose, TTL, chính sách invalidation và storage protection.
- Không đặt DEK plaintext vào distributed cache thông thường.
- Không nhúng raw phone/address hoặc secret vào job payload nếu reference đủ để worker đọc có quyền ở thời điểm thực hiện.
- Tránh debug dump chứa key hoặc plaintext; giới hạn APM/trace body capture.
- Thực hiện **revalidation trên cache hit** nếu dữ liệu phụ thuộc quyền có thể thay đổi.
- Hiểu rằng trong môi trường managed runtime như Java, **không thể bảo đảm zeroization toàn bộ plaintext đã đi qua String/heap** chỉ bằng một lệnh; hạn chế lifetime, số bản copy và đường debug.

### Không lạm dụng cache để vượt KMS outage

Nếu hệ thống định dùng cached DEK trong thời gian KMS lỗi, đó là **quyết định security/availability** cần phê duyệt, giới hạn TTL và kiểm soát revocation. Không tự xem dữ liệu có sẵn trong cache là một **quyền giải mã mặc định** của mọi workload.

## 22. Break-glass và ngoại lệ giải mã khẩn cấp

Một số tình huống khẩn cấp có thể cần **quyền tạm thời ngoài workflow thông thường**, chẳng hạn hỗ trợ khôi phục vận hành hoặc xử lý sự cố bảo mật. Đó là bài toán **break-glass**, không phải lý do cấp sẵn quyền KMS wildcard cho mọi nhân viên.

### Cấu trúc một ngoại lệ có kiểm soát

| Thành phần | Cần xác định |
| --- | --- |
| **Incident/case ref** | Trường hợp nào cần ngoại lệ, ai chịu trách nhiệm. |
| **Requester và approver** | Danh tính, vai trò và thẩm quyền; tách người đề nghị/người duyệt khi chính sách yêu cầu. |
| **Business justification** | Vì sao không dùng phương án ít dữ liệu hoặc workflow chuẩn. |
| **Asset/tenant/object/field** | Phạm vi giải mã chính xác, không cấp toàn bộ DB. |
| **Operation** | View, decrypt for task, re-encrypt, export, bulk migration; không dùng một quyền chung. |
| **Allowed recipient** | Plaintext tới đâu sau decrypt, có cấm xuất hay không. |
| **Valid time/window** | Mốc bắt đầu, expiry và cơ chế tự ngừng. |
| **Key grants** | Những key/operation cần thiết, không mặc định quyền manage key. |
| **Controls** | Theo dõi, review độc lập, rate limit, xác minh danh tính bổ sung khi phù hợp. |
| **Evidence** | Rule, approval, timestamp, actor/workload, outcome, không raw key/data. |

### Ngoại lệ minh họa

~~~yaml
exception_ref: decrypt-breakglass-demo-018
incident_ref: authorized-case-demo-041
requester_ref: oncall-operator-ref-03
approved_by_ref: security-owner-ref-07
tenant_scope_ref: tenant-demo-A
asset_scope_ref: limited-shipment-case-demo
fields:
  - recipient_phone
purpose_ref: resolve_approved_delivery_incident
operation: decrypt_for_scoped_investigation
key_scope_ref: approved_tenant_contact_key_group
allow_raw_bulk_export: false
effective_from: "2026-12-01T09:00:00Z"
expires_at: "2026-12-01T10:00:00Z"
non_overridable_prohibitions_apply: true
independent_post_use_review: required
audit_ref: decrypt-audit-demo-018
~~~

Các ID, thời điểm, phạm vi chỉ là **giả định học tập**; không tự cấp bất kỳ quyền nào. Ngoại lệ phải được đánh giá với **quy định/chính sách áp dụng**, và có những trường hợp **không được phép override** dù là khẩn cấp.

### Không để break-glass biến thành default access

Nếu quyền khẩn cấp được dùng hằng ngày, đó là dấu hiệu workflow thông thường chưa đáp ứng nhu cầu hoặc kiểm soát đang bị vượt. Cần điều tra **tại sao ngoại lệ thường xuyên, ai đã duyệt, field nào được giải mã, có downstream export không**. Sau khi kết thúc sự cố, revoke/reconcile permission và kiểm tra bản sao.

## 23. KMS outage, lỗi giải mã và fail-safe behavior

Một API cần decrypt có thể gặp **key service unavailable**, **permission denied**, **wrong key**, **invalid authentication tag**, **stale metadata** hoặc **asset hết hạn**. Không nên trộn tất cả thành “thử key khác cho tới khi được”.

| Tình huống | Phản ứng bảo vệ đúng hướng |
| --- | --- |
| **Actor không được phép** | Deny trước decrypt; lý do an toàn cho caller, metadata đủ cho audit có quyền. |
| **Workload thiếu KMS grant** | Fail, không tự bật role admin hay dùng key hardcoded. |
| **KMS timeout/throttling** | Retry có giới hạn hoặc hold/degrade theo policy; tránh thác lũ retry. |
| **Wrapped DEK sai key** | Không brute-force danh sách key; kiểm tra key registry, version và migration. |
| **AEAD tag fail** | Không trả plaintext, không bỏ qua verification; ghi security event phù hợp. |
| **AAD sai tenant/record/field** | Deny, xử lý như sai context hoặc dữ liệu bị sửa/corrupt; không fallback “không AAD”. |
| **Asset version thay đổi** | Reauthorize và chọn envelope đúng version, không tái dùng scope cũ. |
| **Grant vừa bị thu hồi** | Không cho request mới; kiểm soát session/cache và retry. |
| **Decryption thành công, partner transfer thất bại** | Không coi là delivered; xử lý retry theo quyền hiện hành, tránh lưu plaintext trong DLQ. |

### Không trả lỗi làm lộ dữ liệu

Nếu caller không có quyền, việc trả **“key tenant B không tồn tại”** khác với **“bạn không được xem shipment X”** có thể tiết lộ metadata. Dùng response an toàn ở biên user-facing và một **reason code chi tiết hơn trong audit có quyền**, không để public API thành công cụ dò object/key.

### Tránh “availability bằng mọi giá”

Một hệ thống cần khôi phục nhanh nhưng **không nên giải mã bằng khóa dự phòng hardcoded, bỏ TLS verification, bỏ tag AEAD hoặc bỏ access check** khi KMS lỗi. Thiết kế giảm chức năng an toàn: hiển thị status không cần contact, nhận yêu cầu rồi xử lý sau, dùng kênh thay thế đã duyệt hoặc kích hoạt runbook khẩn cấp có kiểm soát.

## 24. Audit: chứng minh ai được giải mã mà không giữ plaintext

KMS audit thường nhận diện **workload/service identity, key operation và thời điểm**; nó không nhất thiết biết **end-user, purpose, record, field, recipient**, nhất là khi ứng dụng unwrap DEK một lần rồi decrypt local nhiều giá trị.

### Hai nguồn sự kiện cần tương quan

1. **Business access audit**: actor, service, object/tenant/field, purpose, decision và kết quả tác vụ.
2. **Key operation audit**: workload, key scope/reference, operation, thời điểm và outcome.

Không nhất thiết lưu **mọi field nhạy cảm hoặc ciphertext** trong audit để kết nối chúng. Dùng **correlation_ref/approved asset ref**, lưu vừa đủ và hạn chế quyền.

### Event minh họa

~~~json
{
  "event_id": "decrypt-decision-demo-032",
  "occurred_at": "2026-11-30T08:10:00Z",
  "actor_ref": "delivery-worker-demo-08",
  "workload_ref": "delivery-service-prod",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_ref": "shipment-demo-104",
  "asset_version": 12,
  "field_id": "recipient_phone",
  "purpose_ref": "assigned_delivery_contact",
  "action": "CONTACT_ASSIGNED_RECIPIENT",
  "policy_ref": "decrypt_permission_governance:v4",
  "key_scope_ref": "approved_contact_key_group",
  "decision": "ALLOW_SCOPED",
  "key_operation_status": "AUTHORIZED",
  "business_outcome": "CONTACT_ATTEMPTED",
  "recipient_category": "assigned_carrier",
  "correlation_ref": "request-demo-032"
}
~~~

**Dữ liệu trên là giả**. Những mã tham chiếu có thể liên kết với người, giao dịch hoặc hoạt động nhạy cảm, vì vậy audit cần **classification, IAM, retention, chống sửa trái phép và quy định export**. Không ghi raw **phone, address, DEK, KEK, token, ciphertext đầy đủ, request body hoặc exception stack có payload** nếu không cần.

### Phân biệt quyết định và kết quả thực thi

| Trạng thái | Ý nghĩa |
| --- | --- |
| **DENY_DECIDED** | Policy đánh giá không được phép. |
| **BLOCKED_BEFORE_DECRYPT** | Enforcement chứng minh chưa đưa plaintext ra theo scope. |
| **ALLOW_SCOPED** | Policy cho phép một hành động xác định, chưa chứng minh decrypt/egress hoàn tất. |
| **KMS_UNWRAP_SUCCEEDED** | Một thao tác KMS thành công, **không tự chứng minh tất cả local decrypt hợp lệ**. |
| **PLAINTEXT_USED_FOR_APPROVED_ACTION** | Backend có bằng chứng xử lý field theo action được phép. |
| **TRANSFER_ATTEMPTED/CONFIRMED** | Adapter gửi dữ liệu; phải xác định recipient và kết quả theo nguồn. |
| **DETECTED_AFTER_TRANSFER** | Phát hiện sai sau khi đã chuyển; cần incident workflow, không báo đã block. |

### Chỉ số có ích

Theo dõi **KMS decrypt/unwrap volume, unusual key use by workload, denial rate, cross-tenant attempts, decrypt-to-business-action ratio, number of services with decrypt grants, bulk plaintext export attempts, cached-key TTL compliance và exception aging**. Mọi metric nên chứa **metadata tối thiểu**, không đưa plaintext vào observability chỉ để đo lường.

## 25. Decrypt permission ở API, export, email và đối tác

**Được decrypt trong service** không đồng nghĩa **được xuất bản nguyên giá trị cho người nhận**. Điểm phát dữ liệu cần kiểm tra quyền lần nữa.

### API

Một endpoint trả status không nên decrypt phone. Một endpoint chỉ được phép trả **masked phone** phải bảo đảm response/schema không chứa raw phone qua serializer, error handler, cache hoặc tracing.

### Batch export

Việc caller có quyền xem một record **không tự tạo quyền bulk export**. Cần đánh giá **tập bản ghi, số lượng, purpose, người nhận, field allowlist, thời hạn, storage/copy và tốc độ**. Không dùng quyền KMS của worker để mở toàn bộ bảng và xuất khi user chỉ có quyền một số case.

### Email và file

Khi đã decrypt để tạo CSV, PDF hoặc file thông báo, **file đó là một bản plaintext** cần được phân loại, bảo vệ kênh, recipient và retention. Mã hóa đĩa của DB không bảo vệ file đã được đưa lên một thư mục chia sẻ rộng. Ẩn cột spreadsheet hoặc che chữ trong PDF không thay việc **loại thật dữ liệu khỏi output**.

### Partner integration

Một đối tác có thể nhận ciphertext mã hóa **riêng cho khóa recipient được xác minh**, hoặc plaintext qua kênh an toàn khi use case yêu cầu. Cả hai đều cần **data contract, minimal fields, row scope, điều kiện sử dụng và hạn giữ**. Không tự cấp **KMS decrypt của hệ thống nguồn** cho tất cả đối tác.

### Event broker

Không publish full entity đã decrypt chỉ vì broker bật TLS/at-rest encryption. **Retry, DLQ, replay, consumer không cùng purpose và analytics sink** có thể lưu bản plaintext. Hãy thiết kế event tối thiểu hoặc dùng tham chiếu để consumer xin dữ liệu theo authorization hiện hành.

## 26. Retention, xóa, revocation và crypto-erasure

**Quyền giải mã là một phần của vòng đời**, không thay deletion rule:

- **Stop use:** Khi mục đích không còn hiệu lực, không cho decrypt cho purpose đó nữa.
- **Revoke grant:** Thu hồi quyền actor/workload/key operation theo policy; xử lý cache/session còn hiệu lực.
- **Delete data:** Xóa ciphertext/envelope/metadata và bản sao khi đạt điều kiện theo retention/deletion rule.
- **Handle downstream:** Quản lý bản export/recipient đã nhận plaintext theo thỏa thuận và khả năng kỹ thuật.
- **Crypto-erasure:** Chỉ đánh giá khi scope khóa và các bản sao đáp ứng điều kiện, không tự đồng nhất revoke với key destruction.

### Vì sao revoke không phải delete?

Khi service mất quyền Decrypt, DB vẫn có ciphertext và một service khác có thể giữ DEK đã unwrap. Người nhận có thể giữ file tải về. Vì vậy:

| Hành động | Đạt được gì? | Chưa chứng minh gì? |
| --- | --- | --- |
| **Deny application permission** | Chặn yêu cầu mới theo business policy nếu PEP thực thi. | Raw data trong cache/export đã bị xóa. |
| **Revoke KMS grant** | Hạn chế KMS operation mới theo chính sách và thời gian hiệu lực. | DEK đã unwrap trong memory không còn dùng được ngay. |
| **Disable key** | Có thể ngăn sử dụng key qua một đường quản lý. | Key đã bị hủy khỏi mọi hệ hoặc không thể bật lại. |
| **Delete ciphertext** | Loại dữ liệu khỏi target được thao tác. | Backup/replica/search/partner cũng đã xóa. |
| **Destroy isolated DEK** | Có thể làm ciphertext liên quan không giải mã được khi mọi điều kiện crypto-erasure thỏa. | Không có plaintext copy hoặc shared-key impact. |

**Một key dùng chung cho 10.000 hồ sơ không được hủy chỉ để xử lý yêu cầu xóa của một hồ sơ** nếu 9.999 hồ sơ khác vẫn có mục đích giữ hợp lệ. Deletion rule cần hiểu **key hierarchy, DEK scope, copy inventory, legal hold và restore**.

### Lưu giữ bằng chứng quyền

Audit decrypt và deletion ledger có thể vẫn chứa metadata liên kết cá nhân. Cần lịch retention riêng; không giữ raw dữ liệu lâu hơn chỉ vì “phòng trường hợp cần chứng minh”.

## 27. Backup/restore và quyền sử dụng khóa cũ

Một backup đã mã hóa có thể chứa **wrapped DEK và ciphertext dùng key phiên bản cũ**. Khôi phục an toàn đòi hỏi:

1. **Key còn khả năng giải mã** cho dữ liệu có nghĩa vụ giữ và restore hợp lệ.
2. **Restore workload** có quyền vừa đủ, không tự có grant hàng loạt cho mọi key/tenant.
3. **Không phục hồi ACL/grants cũ** làm mở lại quyền đã thu hồi.
4. **Reconcile deletion ledger** trước khi đưa dữ liệu phục hồi vào hoạt động; tránh resurrect record đã hết purpose hoặc đã được xóa hợp lệ.
5. **Tách test/staging khỏi production keys**; không copy credential/key prod sang môi trường thấp hơn.
6. **Kiểm thử khôi phục trong môi trường cô lập** với fixture, key version cũ và policy mới.

### Restore không thể “bỏ qua authorization để cứu dữ liệu”

Một operator có thể cần quyền chạy restore nhưng không nhất thiết được quyền **xem toàn bộ plaintext**. Phân tách **restore encrypted bytes** với **decrypt for validation** khi khả thi. Nếu cần xử lý khẩn cấp, dùng quyền có hạn, reviewer phù hợp và audit.

### Xung đột giữa key destruction và backup retention

Nếu hủy key trước khi backup hết retention hợp lệ, dữ liệu còn nghĩa vụ giữ có thể không khôi phục được. Ngược lại, giữ key vô hạn “đề phòng” sẽ mở rộng khả năng decrypt dữ liệu cũ. Cần **key retention map** gắn với dữ liệu/version, schedule, backup lifecycle và mục đích xử lý.

## 28. Threat scenario và kiểm thử end-to-end

Không chỉ test AES-GCM decrypt thành công. Decrypt permission cần **negative tests**, gồm quyền actor, workload, object, key, purpose, field, recipient và vòng đời.

| Ca kiểm thử | Fixture/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **Authorized contact** | Actor, service, active shipment, purpose và key grant đúng. | Chỉ decrypt field cần, tiếp tục action được phép; không trả data dư. |
| **Unauthenticated user** | Không có identity. | Deny trước query/key operation. |
| **Role insufficient** | Có thể xem status nhưng không có contact action. | Không decrypt phone, dù service có KMS capability. |
| **Object not assigned** | Actor có role delivery nhưng không được giao shipment X. | Deny trước decrypt, không lộ phone. |
| **Cross-tenant** | Shipment_ref giống nhau ở tenant A và B. | Không decrypt tenant B bằng actor A. |
| **Unknown field** | Client yêu cầu payment_details ngoài contract. | Deny hoặc yêu cầu review, không chọn key tự do. |
| **Purpose mismatch** | Reporting use case yêu cầu raw phone. | Deny; dùng province/aggregate khi phù hợp. |
| **Unknown keyRef** | Client gửi alias khác hoặc metadata không khớp asset. | Không dùng key caller chọn; kiểm tra registry, reject. |
| **Workload missing KMS grant** | Service không có quyền unwrap. | Không fallback admin/raw key, audit reason. |
| **Wrong AAD** | Envelope đúng nhưng tenant/field/record context sai. | AEAD tag fail, không trả plaintext. |
| **Tampered ciphertext/tag** | Sửa byte test trong envelope. | Fail authenticated decrypt, không dùng dữ liệu đầu ra. |
| **Malformed envelope** | Sai format/base64/nonce/tag. | Reject an toàn, không log raw payload. |
| **KMS timeout** | Key service không trả lời. | Hold/retry/degrade đã duyệt, không fail-open. |
| **Key grant revoked** | Access grant vừa bị thu hồi. | Request mới bị chặn; có kiểm tra cached DEK behavior. |
| **Cached response stale** | Result cache còn phone sau revoke. | Không trả raw field cho actor đã mất quyền. |
| **Assignment TOCTOU** | Đối tác được chuyển ngay sau policy check. | Revalidate trước chuyển, không gửi tới recipient cũ. |
| **Async retry** | Job cũ được chạy lại sau hết mục đích. | Không tự decrypt hoặc dùng cached permission cũ. |
| **Bulk enumeration** | Caller gọi hàng nghìn record nhỏ liên tiếp. | Row scope và giới hạn tổng/giám sát chặn overexposure. |
| **Rotation** | KeyRef/version cũ vẫn phục vụ dữ liệu còn retention. | Giải mã theo migration policy và quyền hợp lệ; không downgrade. |
| **Break-glass expired** | Exception quá hạn. | Không còn decrypt cho ngoại lệ cũ. |
| **DB operator separation** | Operator SELECT ciphertext nhưng không có key grant. | Không có plaintext qua đường kiểm tra. |
| **Malicious internal caller** | Service khác dùng service token rộng gọi decrypt broker. | Broker áp business authorization + actor context, deny. |
| **Plaintext log leak** | Fixture chứa chuỗi giả phân biệt. | Chuỗi không xuất hiện trong log/trace/ticket. |
| **Export recipient mismatch** | Đúng KMS grant nhưng external recipient chưa duyệt. | Không chuyển payload dù decrypt có thể thành công. |
| **Backup restore** | Snapshot cũ có ciphertext và grant trước revoke. | Key/asset/deletion policy hiện hành được reconcile. |
| **Crypto-erasure claim** | Key dùng chung nhiều object/backup có plaintext. | Không tuyên bố erasure thành công nếu điều kiện thiếu. |
| **Schema change** | Thêm field encrypted mới vào entity. | Không mặc định cho role/service cũ decrypt field mới. |
| **Monitoring coverage** | Chỉ có KMS unwrap audit, thiếu local decrypt log. | Báo coverage chưa đủ; không tuyên bố đã đếm mọi bản ghi giải mã. |

### Cần test với những tầng nào?

**Unit tests** cho policy logic, AAD/format, mapping field; **integration tests** cho SQL projection, authorization, KMS adapter/mock, cache, serialization; **system tests** cho role/tenant, async job, partner transfer, audit và restore. Với KMS thật, dùng **key/tenant fixture được phê duyệt**, không gọi decrypt trên dữ liệu khách thật hoặc dump key vào CI logs.

### Không nhầm “key operation success” với “authorized business use”

Một test chỉ assert **KMS Decrypt trả 200** không bảo đảm actor được phép xem giá trị. Ngược lại, một policy decision ALLOW không bảo đảm PEP chặn được việc gọi key từ một đường khác. Cần kiểm tra **kết quả tại ranh giới có plaintext và nơi dữ liệu được gửi**.

## 29. Gherkin: các tiêu chí nghiệm thu

~~~gherkin
Feature: Least-privilege decrypt permission

  Scenario: A status viewer does not need contact decryption
    Given a customer is authorized to view their shipment status
    And the shipment stores encrypted contact details
    When the customer requests only the shipment status
    Then the service reads only the permitted status fields
    And no contact decryption operation is performed

  Scenario: A delivery worker decrypts only the assigned shipment
    Given a delivery worker has an active assignment for shipment A
    And the worker is not assigned shipment B
    And contact is needed for the approved delivery purpose
    When the worker requests contact action for shipment A
    Then the service permits only the required contact field
    And the operation is audited without raw personal data
    When the worker requests contact action for shipment B
    Then the service denies access before decrypting contact data

  Scenario: A KMS permission cannot override a missing data permission
    Given a service account is allowed to unwrap an approved tenant key
    But the end-user lacks authorization for the requested record
    When the end-user invokes the contact operation
    Then the service does not decrypt the record
    And the key service permission is not treated as business approval

  Scenario: Caller supplied encryption metadata is not trusted
    Given the caller provides another tenant's key reference
    And the caller submits a forged approval flag
    When the decrypt broker evaluates the request
    Then it resolves the trusted asset and key scope independently
    And the request is denied for a scope outside caller authorization

  Scenario: Revocation applies to cached and asynchronous paths
    Given a carrier was previously assigned a shipment
    And a contact request remains queued
    When the shipment is reassigned to another carrier
    Then the queued request is reauthorized before data use
    And no contact data is sent to the former carrier

  Scenario: KMS outage does not enable fallback key use
    Given decrypt requires an approved managed key operation
    And the key management service is unavailable
    When a protected field is requested
    Then the workflow uses its approved safe fallback
    And no static backup key or unverified decrypt permission is used

  Scenario: Restore does not reactivate stale permission
    Given a tenant contact field was deleted under an approved policy
    And an older encrypted backup still contains that field
    When a recovery environment restores the backup
    Then deletion decisions and current access policy are reconciled
    And the field cannot be served solely using a previous key grant
~~~

Đây là **acceptance criteria mẫu**, không phải bằng chứng đã chạy trong hệ thống thực. Khi sử dụng, phải xác định observable signals: **DB query không chứa field cấm, KMS adapter không được gọi khi deny, broker không gửi raw DTO, cache không bypass quyền và audit không lưu dữ liệu cá nhân**.

## 30. Tình huống xuyên suốt: quyền giải mã trong nền tảng giao vận đa tenant

### 30.1. Bối cảnh

Một nền tảng có các thành phần:

- **Orders DB**: order_ref, tenant_ref, status, province_code và encrypted delivery contacts.
- **Delivery API**: hỗ trợ carrier đang được phân công liên hệ người nhận.
- **Customer API**: trả trạng thái đơn cho khách đã xác thực.
- **Support**: agent theo ticket được giao, đôi khi cần thông tin liên hệ.
- **Analytics**: báo cáo số đơn theo tỉnh/tháng.
- **Object Export**: tạo file giao hàng đã được duyệt.
- **KMS**: quản lý key per tenant/dataset theo thiết kế.
- **Redis, queue, log, backup**: bản sao/tác vụ có vòng đời riêng.

**Thiết kế ban đầu:** đội kỹ thuật cấp toàn bộ service accounts quyền KMS Decrypt cho một nhóm key chung. Mỗi service dùng phương thức **getOrderFull(orderRef)** rồi tự ẩn field khi serialize. Decrypt broker nhận **keyRef** và **purpose** do caller truyền. Audit chỉ lưu **workload**, không biết nhân viên hoặc actor thật.

### 30.2. Những lỗ hổng

| Vấn đề | Vì sao nguy hiểm | Đề xuất |
| --- | --- | --- |
| **Một grant KMS chung** | Analytics/status có thể giải mã field ngoài nhiệm vụ. | Key scope/workload grants tối thiểu. |
| **getOrderFull** | Load mọi encrypted field dù use case không cần. | Projection theo field và row scope. |
| **Caller-supplied keyRef** | Có nguy cơ decrypt oracle/confused deputy. | Resolve key theo asset registry tin cậy. |
| **Purpose do caller khai** | Dễ đánh tráo mục đích. | Workflow/purpose registry và processing conditions. |
| **Audit chỉ có workload** | Khó phân biệt actor nào gây tác vụ. | Correlate actor/workload/purpose/field/outcome. |
| **Không kiểm tra assignment** | Carrier có thể lấy contact của đơn khác. | ReBAC/row authorization theo current assignment. |
| **Cache full plaintext** | Phạm vi rò rỉ kéo dài sau revoke. | Không cache khi không cần, scope/TTL/revalidation. |
| **Export mọi row** | Có key permission nhưng không có quyền chia sẻ mọi bản ghi. | Export contract/recipient/field/row/expiry riêng. |

### 30.3. Phương án mục tiêu

| Workload | KMS capability | Business permission |
| --- | --- | --- |
| **Customer status API** | Không có contact decrypt grant. | Xem status của order thuộc quyền. |
| **Delivery Service** | Có unwrap/decrypt trên approved delivery contact keys. | Contact cho active assignment, đúng method/purpose, từng record. |
| **Support Service** | Hẹp theo field/dataset cho ticket workflow. | Decrypt khi ticket và actor được phân công, không bulk. |
| **Analytics** | Không có raw contact decrypt. | Projection/aggregate theo scope tenant. |
| **Data backup worker** | Copy encrypted envelopes không cần decrypt. | Backup theo retention và quyền khôi phục riêng. |
| **Security key admin** | Quản lý key policy theo thẩm quyền. | Không tự có quyền xuất customer plaintext. |

**Điều kiện tối thiểu:** job đồng bộ và partner adapter phải xem current assignment/recipient khi sử dụng dữ liệu. Nếu trạng thái đổi, không gửi plaintext dựa vào quyết định cũ. **Dữ liệu không cần decrypt phải được loại khỏi luồng ngay từ nguồn**.

### 30.4. Một sự cố giả định

Sau khi một carrier A bị gỡ phân công, một **event retry** gửi lại payload liên hệ đã decrypt trước đó. Delivery API mới đã deny nhưng worker retry vẫn sử dụng **plaintext từ queue**.

**Phân tích:** KMS key grants và API authorization có thể đúng ở thời điểm request mới, nhưng **đường worker/queue bỏ qua revalidation**. Đây là lỗi ở **data flow và egress**, không giải quyết chỉ bằng rotate key.

**Hướng khắc phục:** giới hạn quyền ở queue, ngừng gửi, xác định payload/recipient đã nhận, bảo vệ evidence tối thiểu, xử lý sự cố theo quy trình; thay message chứa plaintext bằng **record_ref + scope/expiry**, reauthorize tại lúc thực thi, thêm integration test retry/assignment change, theo dõi bản copy bên nhận.

## 31. Bài tập thực hành: thiết kế Decrypt permission cho nền tảng đặt lịch

### 31.1. Đề bài

Một hệ thống đặt lịch đa tenant có dữ liệu:

~~~text
appointment_ref, tenant_ref, customer_ref, service_type,
location_code, appointment_status, appointment_time,
contact_email_ciphertext, contact_phone_ciphertext,
free_text_note_ciphertext, payment_reference,
auth_secret_ref, asset_version, updated_at
~~~

Thành phần gồm **Booking API, Notification Service, Support, Analytics, Payment Adapter, KMS, DB, Redis, queue, object export, backup và staging**.

Các yêu cầu nghiệp vụ:

- Khách xem lịch và trạng thái của mình.
- Notification Service nhắc qua **email hoặc SMS** tùy kênh đã chọn, đúng điều kiện xử lý.
- Support chỉ hỗ trợ các ticket/case được phân công.
- Analytics chỉ cần tổng lượt hẹn theo cơ sở/tuần.
- Payment Adapter cần dữ liệu theo hợp đồng xử lý thanh toán đã duyệt.
- Một số yêu cầu hỗ trợ khẩn cấp có thể cần ngoại lệ có hạn.

Thiết kế hiện tại **cấp Decrypt cho mọi service trong production**, cho phép caller gửi tùy ý **tenant_ref, purpose, key_ref**, dùng một DEK chung cho tất cả tenant, cache plaintext contact trong Redis và lưu body request ở APM khi lỗi. Khi một user bị mất quyền, hệ thống chỉ ẩn nút xem contact trên UI.

### 31.2. Yêu cầu

1. Viết **ma trận actor × workload × action × tenant/object × field × purpose**; nêu ít nhất bốn tình huống DENY.
2. Lập bảng **ai cần KMS Encrypt, Decrypt/Unwrap, GenerateDataKey, ManageGrants, Rotate**, với lý do và người duyệt.
3. Chỉ ra vì sao **KMS IAM grant** không tự chứng minh một Support Agent được phép xem phone của Appointment X.
4. Đề xuất **DTO/SQL projection** cho Booking API status không load encrypted contact.
5. Thiết kế **Notification Service** chỉ decrypt email khi gửi email hoặc phone khi gửi SMS; không cấp quyền cả hai cho mọi job nếu không cần.
6. Định nghĩa **TrustedRequestContext** và cách resolve tenant/keyRef, chống confused deputy.
7. Xác định **AAD/encryption context** gồm những thành phần ổn định, và giải thích tại sao AAD không phải authorization.
8. Chọn **key hierarchy** theo môi trường/tenant/dataset hoặc object, giải thích trade-off chi phí, blast radius và restore.
9. Vẽ flow **PDP → PEP → row projection → KMS/AEAD → business action → egress**, với các điểm audit.
10. Xử lý khi **ticket đổi assignee** trong lúc notification hoặc support job đang chờ queue.
11. Thiết kế **JIT/break-glass grant** với requester, reviewer, field, record scope, purpose, expiry và post-use review.
12. Đề xuất kế hoạch khi **KMS unavailable** mà không hardcode backup key hoặc bỏ access check.
13. Mô tả **key rotation/revoke** và ảnh hưởng của DEK cache; không coi rewrap là biện pháp xử lý DEK compromise.
14. Lập **ma trận test ít nhất mười hai ca** gồm cross-tenant, wrong AAD, actor denied, KMS allowed but business denied, bulk export, cache/retry stale, key rotation, fail-safe, log leakage và restore.
15. Thiết kế audit event chỉ chứa **actorRef, workloadRef, keyScopeRef, tenant/object/field ID, purpose, rule/version, outcome, correlation ID** và retention phù hợp.
16. Giải thích tại sao **đã mã hóa contact** không cho phép giữ file export, plaintext logs hoặc dữ liệu thử nghiệm thật vô thời hạn.

### 31.3. Hướng giải tham khảo

| Chức năng | KMS decrypt cho contact? | Phạm vi ứng dụng |
| --- | --- | --- |
| **Booking status** | Không. | Chỉ appointment_ref, status và time của lịch được quyền. |
| **Email reminder** | Có điều kiện: email. | Appointment đến hạn, kênh email hợp lệ, tenant/record và purpose đúng. |
| **SMS reminder** | Có điều kiện: phone. | Tương tự, nhưng không tự cần email. |
| **Support** | Có điều kiện theo ticket. | Active assignment, field được phép, không bulk export. |
| **Analytics** | Không. | Tổng hợp theo location_code và tuần. |
| **Payment** | Không tự có decrypt contact. | Chỉ data contract thanh toán. |
| **Backup** | Thường không cần decrypt. | Chỉ backup ciphertext/wrapped DEK và quản trị restore. |

**Một lời giải đạt** phải có **default deny ở cả tầng KMS và tầng ứng dụng**, current authorization theo tenant/record/field/purpose, thiết kế không truyền plaintext vào queue, cùng cách kiểm chứng **người nhận cuối không thấy dữ liệu ngoài nhu cầu**.

## 32. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Service có KMS Decrypt là mọi user của service được xem”. | Confused deputy; service trở thành decrypt oracle. | Kiểm tra actor/record/field/purpose trước decrypt. |
| Cấp Decrypt wildcard tất cả keys. | Blast radius lớn, khó cô lập tenant. | Least-privilege grants theo workload/key scope. |
| Đưa keyRef/tenant từ client thẳng vào KMS. | Cross-tenant và metadata injection. | Trusted asset/key registry + verified identity. |
| Dùng AAD như bằng chứng caller có quyền. | Context xác thực ciphertext, không xác thực actor nghiệp vụ. | Authorization độc lập. |
| Chỉ dùng role employee/support. | Đọc dữ liệu ngoài case/tenant. | ReBAC/ABAC và field-level authorization. |
| Chỉ ẩn nút Decrypt trên UI. | API/SDK/batch vẫn truy cập. | PEP ở backend, worker và decrypt broker. |
| Check quyền sau khi đã decrypt. | Plaintext rơi vào heap, log, trace trước deny. | Check trước key operation và trước egress. |
| Lấy full entity rồi ẩn field. | Overprocessing và có thể lộ qua cache/serializer. | SQL/DTO projection. |
| KMS audit được coi là log mọi record đã decrypt. | Một DEK có thể decrypt nhiều record local ngoài log KMS. | App/business audit + key-operation audit. |
| Trả raw phone từ mọi API cần kiểm tra contact. | Over-sharing cho recipient. | Flag/masked result hoặc action receipt. |
| Cache DEK/plaintext không thời hạn. | Revoke trễ, phạm vi exposure lớn. | Không cache nếu không cần, TTL/scope/revalidation. |
| Queue giữ plaintext để retry. | Job cũ gửi cho recipient sai quyền. | Queue chỉ chứa ref, current reauthorization. |
| “Grant đã thu hồi là dữ liệu được xóa”. | Ciphertext, key cache và export vẫn tồn tại. | Retention/deletion và downstream controls. |
| Rewrap KEK để xử lý DEK đã lộ. | DEK cũ vẫn giải mã được ciphertext. | Xem xét re-encrypt/incident response. |
| KMS lỗi thì dùng khóa hardcode. | Backdoor và mất kiểm soát IAM. | Safe fallback được duyệt. |
| Bỏ kiểm tra AEAD tag khi decrypt lỗi. | Dùng dữ liệu bị sửa hoặc sai context. | Reject authenticated decrypt failure. |
| Key admin có mặc định quyền xuất raw customer data. | Phá separation of duties. | Key management khác business data access. |
| Break-glass không có hạn. | Quyền nhạy cảm tồn tại lâu. | Scope, expiry, approver và review độc lập. |
| Restore backup rồi phục hồi cả grant cũ. | Tái mở quyền đã thu hồi, resurrection. | Reconcile current IAM/policy/deletion ledger. |
| Đánh dấu key disabled = cryptographic erasure. | Có thể bật lại hoặc còn bản key khác. | Đánh giá destruction, key copies và plaintext copies. |
| Dùng encrypted export như lý do bỏ permission. | Recipient có key vẫn có thể đọc mọi field. | Recipient/purpose/field/row controls. |
| Ghi ciphertext/keyRef + actor metadata vào log không hạn. | Tích lũy metadata liên kết cá nhân. | Audit minimization và retention. |
| Dùng production key để test staging. | Mở đường decrypt dữ liệu thật ở môi trường yếu hơn. | Tách key/môi trường và fixture giả. |
| Thêm field mới tự kế thừa Decrypt permission. | Scope quyền mở rộng ngầm. | Default deny unknown field và review schema. |

## 33. Checklist triển khai Decrypt permission

1. **Đã tách cryptographic capability khỏi data authorization chưa?** KMS allow không tự thành business allow?
2. **Có xác thực cả actor và workload không?** Không tin header/claim caller tự tạo?
3. **Tenant và record được xác minh ở nguồn tin cậy chưa?** Không chỉ nhận object ID rồi decrypt?
4. **Field/purpose mapping đã cụ thể chưa?** Service có thực sự cần full plaintext?
5. **Có phân biệt view, masked view, decrypt-for-task và export không?** Mỗi action có phạm vi riêng?
6. **KeyRef/DEK mapping có tin cậy không?** Không để caller tự chọn arbitrary key?
7. **Đã dùng least privilege tại KMS chưa?** Không cấp Decrypt/ManageGrants/Rotate rộng ngoài nhu cầu?
8. **Có quyền hẹp theo tenant/dataset hoặc object khi cần không?** Key hierarchy giảm blast radius thực?
9. **AAD/encryption context đúng ngữ nghĩa chưa?** Context không chứa bí mật và không được xem là authentication của actor?
10. **Có bảo vệ decrypt broker khỏi confused deputy không?** Caller không yêu cầu giải mã ciphertext tùy ý?
11. **Authorization có xảy ra trước key operation không?** Không log/cache raw field trước deny?
12. **SQL/DTO projection đủ hẹp chưa?** Không load full entity để ẩn field ở cuối?
13. **Có tách người quản trị key và người dùng dữ liệu không?** Không để một role làm tất cả mà không review?
14. **JIT/break-glass grants có hạn và owner không?** Có independent review, không vượt hard prohibition?
15. **Có revalidate với async/retry/TOCTOU không?** Assignment và recipient đổi không mở quyền cũ?
16. **DEK/plaintext cache được quản lý chưa?** TTL, quyền, revocation lag, heap dump và distributed cache?
17. **Có safe fallback khi KMS lỗi không?** Không hardcoded key, bypass policy hoặc bỏ tag AEAD?
18. **Audit có cả actor và workload không?** Kết hợp key operation và business action mà không ghi raw data?
19. **Có phát hiện bulk decrypt/abnormal key use không?** Rate, số record, tenant, field và exception?
20. **Có review output recipient không?** Decrypt trong service không đồng nghĩa cho egress/partner export?
21. **Có bảo vệ event, log, search, cache và file không?** Ciphertext/DEK/PII không nhân bản vô hạn?
22. **Rotation/re-encrypt được kiểm thử chưa?** Không nhầm rewrap KEK với thay DEK hoặc sửa key compromise?
23. **Revoke có xét key cache/session không?** Không hứa hiệu lực tức thì ở mọi đường khi chưa có bằng chứng?
24. **Retention/deletion liên kết key scope chưa?** Không hủy shared key đang giữ dữ liệu hợp lệ?
25. **Backup/restore có reconcile current permissions không?** Không tái sinh dữ liệu đã xóa hay quyền stale?
26. **Test negative đã đầy đủ chưa?** Cross-tenant, wrong AAD, expired grant, KMS denied, malformed envelope và actor denied?
27. **Test môi trường dùng dữ liệu giả và key riêng chưa?** Không đưa production ciphertext/key vào CI logs?
28. **Có review khi thêm service, tenant, field, partner hoặc mục đích mới không?** Không tự kế thừa grants?

## 34. Tổng kết

**Decrypt permission là quyền sử dụng một khả năng mật mã trong bối cảnh đã được phép, không phải giấy phép chung để đọc mọi dữ liệu mã hóa.** Một hệ thống có thể cấu hình KMS an toàn nhưng vẫn làm lộ plaintext nếu service có quyền Decrypt trở thành **confused deputy**, bỏ qua object authorization, dùng một DEK quá rộng, trả dữ liệu không cần hoặc lưu plaintext trong queue/log.

Thiết kế vững cần kết hợp **workload/key IAM**, **actor/tenant/record/field/purpose authorization**, **current version/assignment**, **AEAD context validation**, **data minimization ở query/DTO**, **đúng quyền người nhận sau decrypt** và **audit tối thiểu**. Decrypt nên chỉ xảy ra **ngay trước hành động được phê duyệt**, trong phạm vi service tin cậy và không mở rộng quyền vì một yêu cầu do client tự khai.

Trong module phân loại và tối thiểu hóa dữ liệu, mục tiêu cuối cùng không phải “càng nhiều service decrypt được càng tiện”, mà là **dữ liệu chỉ được thu thập, giải mã, sử dụng, chia sẻ và giữ lại khi thực sự cần, theo đúng chính sách và bằng chứng có thể kiểm chứng**. Quyền này còn phải được **thu hồi, kiểm tra lại khi workflow thay đổi, quản lý bản sao, key cache, backup, retention và xóa** để bảo vệ dữ liệu xuyên suốt vòng đời.
