# Automation policy theo label: tự động thực thi kiểm soát dữ liệu từ nhãn phân loại

**Automation policy theo label (label-driven policy automation)** là cách sử dụng **nhãn phân loại và metadata quản trị dữ liệu** làm đầu vào để **tự động ra quyết định, áp dụng và kiểm chứng biện pháp bảo vệ** khi dữ liệu được thu thập, lưu, đọc, chỉnh sửa, xuất, chia sẻ, sao chép hoặc xóa. Thay vì ghi trong tài liệu rằng “dữ liệu nhạy cảm không được xuất bừa bãi”, hệ thống phải biết kiểm tra nhãn và ngữ cảnh để **chặn, giảm trường, che dữ liệu, yêu cầu phê duyệt hoặc thực hiện vòng đời** tại đúng điểm xử lý.

Bài thuộc chương **Kiểm soát theo label** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Phạm vi module là thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử. Automation theo label chỉ hữu ích nếu các cơ chế này **thực sự nối được với quyết định chính sách**, không phải tồn tại dưới dạng một nhãn trang trí trong database.

**Sau bài này, người học cần có khả năng:**

1. Phân biệt **gắn nhãn dữ liệu**, **chính sách quyết định** và **cơ chế thực thi**.
2. Thiết kế mô hình đánh giá dựa trên nhãn **kết hợp** người gọi, hành động, mục đích, tenant, nguồn dữ liệu và trạng thái vòng đời.
3. Hiểu kiến trúc **PAP, PDP, PIP, PEP**; xác định điểm kiểm soát bắt buộc ở API, export, event, search, log và dữ liệu dẫn xuất.
4. Định nghĩa policy-as-code có version, nguyên tắc an toàn khi thiếu nhãn và cơ chế approval/override.
5. Áp dụng minimization, field masking, giới hạn chia sẻ, retention/xóa mà **không dùng nhãn làm lý do giữ hoặc xóa dữ liệu tùy tiện**.
6. Kiểm thử cả luồng cho phép lẫn luồng từ chối, theo dõi drift và xử lý policy rollout.

> **Phạm vi:** Các tên nhãn, chính sách, cấu trúc YAML/SQL/JSON và mục tiêu vận hành là **ví dụ thiết kế**, không phải bộ tiêu chuẩn mặc định hay kết luận pháp lý. Các trường `purpose`, `lawful_basis_ref` hoặc `consent_state` chỉ tham chiếu đến quy trình đánh giá riêng: một nhãn không tự chứng minh quyền xử lý dữ liệu cá nhân.

## 1. Từ nhãn đến hành động: bốn lớp cần phân biệt

Hãy xét một record đơn hàng có nhãn `CONFIDENTIAL`, category `PERSONAL` và mục đích `ORDER_FULFILLMENT`.

- **Classification:** Record được đánh giá nhạy cảm ở mức nào?
- **Policy:** Ai, vì mục đích gì, được làm hành động nào trên record?
- **Decision:** Trong request cụ thể, hệ thống trả kết quả **deny, permit, require review hoặc permit kèm điều kiện** nào?
- **Enforcement:** API, query, gateway hoặc worker **thực sự thực hiện** kết quả đó như thế nào?

Nếu chỉ gắn `CONFIDENTIAL` mà endpoint vẫn trả toàn bộ số điện thoại, địa chỉ cho mọi nhân viên đã đăng nhập, không có automation bảo vệ. Nếu policy engine trả `DENY` nhưng service bỏ qua, bảo vệ cũng chưa tồn tại.

| Thành phần | Dữ liệu/vai trò | Ví dụ |
| --- | --- | --- |
| **Label/metadata** | Mô tả thuộc tính của đối tượng dữ liệu. | `CONFIDENTIAL`, `PERSONAL`, `tenant_a`, `retention_policy_ref`. |
| **Policy definition** | Quy tắc được phê duyệt về hành động/điều kiện. | Export raw customer data cần phê duyệt và mục đích hợp lệ. |
| **Policy decision** | Kết quả sau khi đánh giá một yêu cầu cụ thể. | `PERMIT_WITH_OBLIGATIONS`, chỉ trả ba field. |
| **Policy enforcement** | Chặn hoặc biến đổi truy cập thật. | Backend tạo DTO, chặn download hoặc loại PII trước publish event. |
| **Audit/verification** | Chứng minh điều gì đã được quyết định và áp dụng. | Decision ID, policy version, outcome, test và kiểm tra downstream. |

**Mệnh đề cốt lõi:** *Nhãn hỗ trợ kiểm soát; nhãn không phải bản thân kiểm soát.*

## 2. Nhãn nào có thể làm đầu vào cho automation?

Không nên nhồi mọi loại điều kiện vào một chuỗi `classification`. Một policy thực tế cần tập thuộc tính rõ nghĩa.

| Chiều metadata | Ví dụ | Công dụng |
| --- | --- | --- |
| **Classification level** | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. | Gợi ý mức bảo vệ và review theo chính sách tổ chức. |
| **Data categories** | `PERSONAL`, `FINANCIAL`, `CONTRACTUAL`, `CREDENTIAL`. | Kích hoạt handling rule riêng cho từng loại dữ liệu. |
| **Ownership / tenant** | `tenant_id`, `data_owner`. | Ngăn chia sẻ chéo tenant, chọn người chịu trách nhiệm. |
| **Purpose scope** | `ORDER_FULFILLMENT`, `ACCOUNTING`, `SUPPORT`. | Kiểm tra mục đích xử lý được đánh giá; không tự tạo quyền. |
| **Lifecycle** | `ACTIVE`, `PENDING_REVIEW`, `RESTRICTED_USE`, `EXPIRED`. | Chặn xử lý khi chưa duyệt hoặc khi mục đích không còn. |
| **Label provenance** | `source`, `label_policy_version`, `review_state`. | Xác định nhãn đáng tin và thời điểm cần review. |
| **Field classification** | `delivery_address: PERSONAL`. | Tạo projection/masking theo từng trường. |
| **Retention reference** | `retention_policy_id`, `hold_ref`. | Điều phối vòng đời đã được đánh giá riêng. |
| **Destination classification** | `approved_recipient`, `data_region`. | Quy định kênh xuất và yêu cầu bảo vệ đích. |

**Lưu ý:** `classification` khác **data category**. Một bản giá bán đã được công bố có thể thuộc nhóm thông tin tài chính/thương mại nhưng có nhãn `PUBLIC` cho đúng phiên bản; còn lịch sử thanh toán cá nhân cần kiểm soát khác. Tương tự, một record ở tenant A không được đọc bởi người tenant B chỉ vì hai bên đều có nhãn `INTERNAL`.

### Nguồn nhãn phải đáng tin

Nhãn có thể đến từ data owner, schema rule, DLP scanner, AI classifier hoặc luồng review. Tín hiệu tự động có thể **false positive/false negative**; client có thể cố ý gửi `classification=PUBLIC` để hạ bảo vệ.

Để dùng trong quyết định bảo mật, cần xác minh:

1. **Ai hoặc dịch vụ nào** gắn nhãn?
2. Nhãn áp dụng cho **asset, record, field và phiên bản nào**?
3. Quy tắc/phê duyệt thuộc **policy version** nào?
4. Nội dung đã đổi sau khi gắn nhãn chưa?
5. Có **conflict**, trạng thái chờ duyệt hoặc nguồn không đọc được không?
6. Có quy trình **nâng nhãn ngay** và **hạ nhãn có approval** khi thay đổi không?

Một label do người dùng tự điền ở form upload nên là **candidate signal**, không phải effective classification có quyền quyết định chia sẻ.

## 3. Từ classification đến quyết định ABAC theo ngữ cảnh

**Attribute-Based Access Control (ABAC)** xem một yêu cầu dựa trên thuộc tính của **chủ thể, đối tượng, hành động và môi trường**, thay vì chỉ so vai trò với nhãn.

Mô hình một yêu cầu chính sách:

| Nhóm thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai đang yêu cầu? | Nhân viên hỗ trợ, tenant A, vai trò đã xác thực. |
| **Object** | Dữ liệu nào? | Đơn `ord_882`, `CONFIDENTIAL`, category `PERSONAL`. |
| **Action** | Làm gì? | `VIEW_SUMMARY`, `DOWNLOAD_RAW`, `EXPORT`, `SEND_TO_VENDOR`. |
| **Purpose** | Để làm gì? | Hỗ trợ đơn hàng đã được phân công. |
| **Environment** | Ở đâu và điều kiện gì? | Production, phiên xác thực hợp lệ, kênh API đã duyệt. |
| **Lifecycle / policy state** | Record có còn được xử lý không? | `ACTIVE`, label approved, chưa bị hạn chế/xóa. |
| **Destination** | Dữ liệu đến đâu? | DTO nội bộ, mail, analytics, đối tác hoặc website công khai. |

**Quy tắc minh họa:** nhân viên hỗ trợ có thể xem `order_id`, `status` và thông tin giao nhận cần thiết của **đơn được phân công**, nhưng không được xuất toàn bộ bảng hoặc tải dữ liệu của tenant khác. Dữ liệu có nhãn `CONFIDENTIAL` không ngăn mọi truy cập; ngược lại, chỉ có nhãn `INTERNAL` không cho phép một người đọc mọi dữ liệu trong tổ chức.

### Không suy quyền bằng một phép so nhãn

Mẫu suy luận **sai**:

```text
if user.clearance >= data.classification:
    return ALLOW_ALL_FIELDS
```

Mẫu tư duy **đúng hơn**:

```text
permit only when:
    subject identity and tenant are verified
    AND subject is authorized for this object and action
    AND purpose is permitted and sufficiently justified
    AND record lifecycle allows processing
    AND destination and field set satisfy policy
    AND current label and policy version are valid
otherwise deny or route to explicitly approved review
```

Thậm chí điều kiện trên chỉ là **khung logic**. Quy tắc pháp luật/ngành, đồng ý hoặc quyền của chủ thể dữ liệu có thể tạo thêm yêu cầu độc lập mà việc so nhãn không đại diện hết.

## 4. Mô hình policy decision: đừng chỉ có ALLOW/DENY

Một policy engine đôi khi cần trả kết quả phong phú hơn cờ boolean:

| Effect | Khi nào dùng | Hệ thống phải làm gì? |
| --- | --- | --- |
| `DENY` | Sai tenant, thiếu quyền, mục đích không hợp lệ hoặc policy chặn rõ. | Không trả nội dung; không tạo export/event nhạy cảm. |
| `PERMIT` | Mọi điều kiện và tập trường đã được phép. | Chỉ thực thi đúng action trong scope. |
| `PERMIT_WITH_OBLIGATIONS` | Cho phép nhưng bắt buộc giảm trường, mask hoặc ghi audit. | **Thực hiện đủ obligations trước khi xuất dữ liệu**. |
| `REQUIRE_REVIEW` | Nội dung chưa rõ, export nhạy cảm hoặc ngoại lệ cần người duyệt. | Chặn hành động chưa được duyệt và tạo workflow review. |
| `NOT_APPLICABLE` | Quy tắc cụ thể không áp dụng. | Không mặc nhiên biến thành `PERMIT`; theo chính sách kết hợp. |
| `INDETERMINATE` | Thiếu nhãn, nguồn quyền lỗi, policy không tải được. | Hành vi an toàn được định nghĩa rõ; không tự “fail open”. |

**Obligation** là điều kiện **bắt buộc thực hiện** khi cho phép, ví dụ:

- Chỉ trả `order_id`, `status`, `shipment_eta`.
- Mask một phần số tài khoản ở server.
- Chặn trường `customer_email` khỏi event thống kê.
- Chỉ cho export trong khoảng thời gian/phạm vi người nhận đã duyệt.
- Ghi audit metadata tối thiểu cho hành động truy cập nhạy cảm.

Một quyết định “permit with masking” mà điểm thực thi không hỗ trợ masking phải được xử lý **theo hướng an toàn**, chẳng hạn từ chối hoặc chuyển đường xử lý khác đã kiểm soát; không bỏ qua obligation rồi trả dữ liệu gốc.

## 5. Nguyên tắc ưu tiên khi nhiều policy cùng áp dụng

Một record có thể đồng thời có `classification=CONFIDENTIAL`, category `FINANCIAL`, tenant A, trạng thái `RESTRICTED_USE` và nhãn field `bank_account`. Cần quy tắc **kết hợp quyết định (policy combining)** rõ ràng.

Một thứ tự ưu tiên **minh họa**:

1. **Giới hạn bắt buộc** từ quy định/chính sách, đối tượng bị xóa/hạn chế, sai tenant hoặc không đủ quyền → từ chối.
2. **Không có nhãn đáng tin, dữ liệu chưa review hoặc policy không xác định** → không công bố; dùng trạng thái chờ/đường an toàn.
3. **Điều kiện đặc biệt của category/field** → bắt buộc mask, projection, bảo vệ secret, cấm một số hành động.
4. **Quyền theo role, purpose và object ownership** → chỉ cho phép action trong scope.
5. **Ngoại lệ được phê duyệt** → chỉ tác động đúng field/action/asset/version/recipient và thời hạn đã chấp thuận.
6. **Kiểm tra nghĩa vụ thực thi** → nếu không áp dụng được masking, logging hay kiểm soát đích thì không trả payload nhạy cảm.

Cách kết hợp này phải được version hóa và thử nghiệm. **Không tự động ưu tiên `PERMIT` chỉ vì một policy cho phép** nếu policy khác đang chặn hành động liên quan.

### Trường hợp chưa phân loại hoặc nhãn xung đột

- Record chưa gắn nhãn không được mặc định `PUBLIC`.
- Hai nguồn có nhãn khác nhau không nên chọn **nhãn thấp nhất** để tối ưu UX.
- Khi content version đổi trong lúc classifier chưa chạy xong, kết quả cũ không được ghi đè quyết định mới.
- Với quyền đọc tối thiểu phục vụ khắc phục lỗi, cần quy trình đã phê duyệt riêng; không xem `fail-open` là chế độ khẩn cấp chung.

**Fail securely** không luôn có nghĩa mọi dịch vụ phải dừng hoàn toàn. Một màn hình có thể chuyển sang thông báo không chứa PII hoặc chế độ chỉ hiển thị dữ liệu đã phê duyệt; điều bắt buộc là **không tự mở rộng khả năng truy cập dữ liệu nhạy cảm**.

## 6. Chính sách xử lý theo nhãn: ma trận hành động

Bảng sau chỉ là **điểm xuất phát để thiết kế policy**, không thay các điều kiện subject/tenant/purpose:

| Loại nhãn/tình huống | Đọc ở API | Export/chia sẻ | Log | Vòng đời |
| --- | --- | --- | --- | --- |
| `PUBLIC` đã phê duyệt công bố | Có thể cho công chúng xem **đúng bản công bố**. | Xuất theo quyền và giấy phép/mục đích phù hợp. | Không vì Public mà log IP/token/body vô hạn. | Cập nhật/gỡ theo chính sách bản công bố. |
| `INTERNAL` | Người có quyền/ngữ cảnh nội bộ. | Không tự xuất ngoài tổ chức. | Metadata vận hành tối thiểu. | Theo mục đích và nghĩa vụ, không theo nhãn đơn lẻ. |
| `CONFIDENTIAL` | Quyền theo nhiệm vụ/record/field. | Cần kiểm tra recipient và projection; có thể cần review. | Redact PII/secret, hạn chế quyền và TTL. | Có owner và quy tắc giữ/xóa phù hợp. |
| `RESTRICTED` | Phân quyền chặt và giám sát phù hợp. | Hạn chế mạnh, review trước hành động nhạy cảm. | Không ghi raw content, có audit phù hợp. | Bảo vệ backup, bản sao, quyền restore. |
| `UNCLASSIFIED_PENDING` | Chỉ kênh an toàn/được ủy quyền để phân loại. | Không công bố hoặc export tự động. | Không log nội dung chưa biết. | Quản lý hàng chờ review, không tự xóa hoặc giữ vô hạn. |
| Category `CREDENTIAL` | Chỉ phục vụ chức năng bí mật đã định, không làm dữ liệu hiển thị. | Không đưa secret vào client/event/export thông thường. | Không ghi secret hoặc token nhạy cảm. | Rotation/thu hồi và chính sách riêng. |
| Category `PERSONAL` | Đánh giá quyền, mục đích và field tối thiểu. | Cần điều kiện chia sẻ và trách nhiệm bên nhận. | Không đưa PII vào debug log mặc định. | Xác định nhu cầu giữ, quyền chủ thể và xử lý bản sao. |

Không nên cố xây một phép **`classification → retention_seconds`** chung. Một hợp đồng `CONFIDENTIAL` có thể cần giữ theo nghĩa vụ; log tạm cùng nhãn có thời hạn ngắn hơn. Retention phải phụ thuộc **purpose, loại hồ sơ, sự kiện mốc, nghĩa vụ và ngoại lệ hợp lệ**.

## 7. Kiến trúc PAP–PDP–PIP–PEP

Một kiến trúc policy automation thường chia trách nhiệm như sau:

- **PAP — Policy Administration Point:** nơi người được ủy quyền soạn, review, phê duyệt và version hóa chính sách.
- **PDP — Policy Decision Point:** nơi đánh giá yêu cầu theo policy đã duyệt và trả quyết định cùng obligations.
- **PIP — Policy Information Point:** nguồn cung cấp thuộc tính đáng tin cậy như label metadata, tenant, owner, purpose, trạng thái consent/hạn chế, vai trò và destination.
- **PEP — Policy Enforcement Point:** nơi **chặn hoặc thực thi** quyết định, chẳng hạn API gateway, service, query layer, export worker hoặc download gateway.

```mermaid
flowchart LR
    ADM["Data owner / Security / Privacy"] --> PAP["PAP: review + policy version"]
    PAP --> PDP["PDP: policy decision"]
    DB[("Data inventory + trusted labels")] --> PIP["PIP: verified metadata"]
    ID["Identity + tenant + purpose context"] --> PIP
    REG["Retention / approval registry"] --> PIP
    PIP --> PDP
    USER["Caller / Worker / Partner"] --> PEP["PEP: API, export, event, search"]
    PEP --> PDP
    PDP -->|"effect + obligations + decision id"| PEP
    PEP --> DATA[("Record / file / derived data")]
    PEP --> AUDIT[("Minimal audit + metrics")]
```

Trong triển khai thật, **một quyết định chưa được thực thi không bảo vệ dữ liệu**. PEP phải từ chối khi thiếu điều kiện hoặc khi obligations không được thực hiện. Các nguồn PIP cần chống giả mạo và có xử lý dữ liệu cũ.

### Policy plane và data plane

- **Control/policy plane:** quản lý taxonomy, rule, version, approval, kiểm thử và cách hợp nhất quyết định.
- **Data plane:** API, database, queue, file storage và các job truy cập dữ liệu thật.

Tách hai mặt giúp triển khai rule nhất quán, nhưng cũng tạo dependency vận hành: nếu PDP lỗi, PEP phải biết chế độ **an toàn đã thiết kế**, không tự mở toàn bộ dữ liệu. Một số quyết định ít rủi ro có thể được cache ngắn hạn với ràng buộc phiên bản/ngữ cảnh; **không dùng quyết định cũ sau khi quyền bị thu hồi**.

## 8. Viết policy-as-code có kiểm soát

**Policy-as-code** mô tả quy tắc ở dạng có thể kiểm tra phiên bản, review, chạy test và phát hành như phần mềm. Ngôn ngữ có thể là DSL nội bộ, YAML/JSON cấu hình hoặc engine chuyên dụng; hình thức file không tự làm policy đúng.

Ví dụ **DSL YAML minh họa**, không phải cấu hình dùng ngay cho một engine cụ thể:

```yaml
policy_id: order-data-handling
version: 12
status: APPROVED
combining_rule: deny_overrides
default_effect: DENY
rules:
  - id: deny_cross_tenant
    when:
      subject.tenant_verified_equals: object.tenant_id
      predicate_result: false
    effect: DENY
    reason: CROSS_TENANT
  - id: support_view_assigned_order
    when:
      action: VIEW_ORDER
      subject.role: SUPPORT
      subject.assignment_matches_object: true
      purpose: CUSTOMER_SUPPORT
      object.lifecycle: ACTIVE
      object.classification_in: [INTERNAL, CONFIDENTIAL]
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields: [order_id, status, delivery_window]
      audit: METADATA_ONLY
  - id: review_sensitive_export
    when:
      action: EXPORT_RAW
      object.classification_in: [CONFIDENTIAL, RESTRICTED]
    effect: REQUIRE_REVIEW
    obligations:
      approval_policy: sensitive_export
  - id: block_secret_in_logs
    when:
      action: WRITE_LOG
      object.categories_contains: CREDENTIAL
    effect: DENY
    reason: SECRET_IN_LOG
```

**Quan trọng:** YAML trên chỉ diễn đạt ý tưởng; một engine phải định nghĩa chính xác cách hiểu `when`, thứ tự, missing attribute và tình huống nhiều rule cùng match. Ví dụ này chưa biểu diễn đầy đủ quyền pháp lý, tenant ở mọi rule, owner, consent hay nội dung field. Không được copy sang production rồi coi là cơ chế bảo vệ hoàn chỉnh.

### Quy tắc review policy-as-code

1. Mỗi rule có **ID, owner, mục đích, lý do và version**.
2. Nhóm quyền cao phải review các thay đổi mở rộng khả năng truy cập.
3. Có **test positive và negative**, đặc biệt sai tenant, sai purpose, record chưa phân loại và field nhạy cảm.
4. Có kiểm tra **schema và taxonomy** của label; đổi tên nhãn không được âm thầm bỏ rule.
5. Có cách so sánh **kết quả phiên bản cũ/mới** trước khi bật enforcement.
6. Có **chính sách rollback** và quản lý quyết định đã cấp trước đó.
7. Có quy trình exception/override được phê duyệt, không sửa nóng policy production ngoài audit.

### Không nhầm policy rule và câu lệnh xóa dữ liệu

Một rule `record.retention_expired=true` nên phát tín hiệu cho **workflow vòng đời có kiểm tra**, không tự chạy `DELETE` trên mọi nơi thiếu xác minh. Xóa liên quan nghĩa vụ, hợp đồng, legal hold, bản sao và khả năng khôi phục; cần quy trình tương ứng.

## 9. Chu trình tự động: từ event đến effect và bằng chứng

Một quyết định theo label có thể được kích hoạt khi:

| Trigger | Đối tượng cần kiểm tra | Effect thường gặp |
| --- | --- | --- |
| **Ingest/upload** | File, record, schema, metadata nguồn. | Gắn nhãn an toàn, cách ly/đưa review, kiểm tra minimization. |
| **Read/API request** | Caller, record, field, purpose, tenant. | Chặn, projection, masking, audit. |
| **Update record** | Field mới, attachment, content version. | Reclassify, tăng bảo vệ, invalidate cache. |
| **Export/download** | Asset/version, field, người nhận, kênh. | Review, tạo bản xuất đã giảm dữ liệu, link có kiểm soát. |
| **Publish event** | Payload, topic, consumer group, category. | Chỉ phát trường cần, kèm metadata, hạn chế người nhận. |
| **Index/analytics** | Nội dung dẫn xuất và khả năng liên kết. | Kế thừa hoặc đánh giá lại nhãn, lọc field, kiểm soát search. |
| **Log/trace** | Nội dung thông điệp, exception, header. | Redact, chỉ ghi metadata cần cho chẩn đoán. |
| **Retention trigger** | Purpose, hạn lưu, hold, trạng thái record/bản sao. | Đưa vào workflow archive/xóa/hạn chế sử dụng. |
| **Restore/replay** | Snapshot, label version và thay đổi sau backup. | Áp lại xóa/quyền/nhãn, xác minh trước phục vụ. |

```mermaid
flowchart TD
    A["Action/trigger cần xử lý dữ liệu"] --> B["Load identity, tenant, purpose từ nguồn tin cậy"]
    B --> C["Load record, label và content version"]
    C --> D{"Nhãn/metadata hợp lệ và đủ mới?"}
    D -- "Không" --> E["Bảo vệ tạm / từ chối / review"]
    D -- "Có" --> F["PDP đánh giá policy version hiện hành"]
    F --> G{"Decision"}
    G -- "DENY" --> H["Chặn + audit tối thiểu"]
    G -- "REQUIRE_REVIEW" --> I["Workflow phê duyệt, chưa thực hiện action"]
    G -- "PERMIT" --> J["PEP thực hiện đúng action/scope"]
    G -- "PERMIT_WITH_OBLIGATIONS" --> K["Projection / masking / hạn chế recipient"]
    K --> L{"Obligations thực thi thành công?"}
    L -- "Không" --> H
    L -- "Có" --> J
    J --> M["Ghi outcome, decision id và reconcile nếu có bản sao"]
```

Điểm quan trọng là **không đánh giá policy một lần rồi tin vĩnh viễn**: record, quyền, consent, tenant assignment hoặc policy version có thể đổi. Thiết kế phải định nghĩa sự kiện nào buộc re-evaluate.

## 10. Ví dụ xuyên suốt: order data với nhiều người nhận

**Bối cảnh giả định:** nền tảng bán hàng lưu đơn hàng và gửi dữ liệu tới kho, hãng vận chuyển, hệ thống kế toán, support và analytics.

Một record nội bộ:

```json
{
  "order_id": "ord_882",
  "tenant_id": "tenant_shop",
  "customer_ref": "cust_17",
  "recipient_name": "Người nhận mẫu",
  "delivery_phone": "0000000000",
  "delivery_address": "Địa chỉ giả phục vụ bài học",
  "amount_minor": 250000,
  "currency": "VND",
  "payment_ref": "pay_2026_01",
  "status": "READY_TO_SHIP"
}
```

Các giá trị chỉ là **dữ liệu giả**. Nhãn metadata:

```yaml
asset_id: order_record_ord_882
classification: CONFIDENTIAL
categories: [PERSONAL, FINANCIAL, TRANSACTIONAL]
tenant_id: tenant_shop
owner: fulfillment_team
approved_purposes:
  - ORDER_FULFILLMENT
  - PAYMENT_RECONCILIATION
record_version: 8
label_state: APPROVED
label_policy_version: 12
retention_policy_ref: order_transaction_policy
```

### Ma trận xử lý theo mục đích

| Người nhận/hành động | Tập trường cần | Quyết định automation |
| --- | --- | --- |
| **Shipping adapter** | Mã đơn, thông tin người nhận/địa chỉ/liên hệ thực sự cần để giao. | `PERMIT_WITH_OBLIGATIONS`: projection theo delivery purpose, chỉ gửi đối tác được duyệt. |
| **Finance ledger** | Tham chiếu đơn/thanh toán, số tiền, currency, trạng thái. | Không chuyển `delivery_address` và `delivery_phone` nếu không cần. |
| **Support** | Mã đơn, trạng thái, cửa sổ giao hàng; một số field có thể xem theo nhiệm vụ. | ABAC theo người được phân công; che các field không cần. |
| **Analytics** | Ngày, số đơn, doanh thu tổng hợp theo mục đích. | Tạo dataset dẫn xuất, kiểm tra nhóm nhỏ, tránh copy record gốc. |
| **Technical logs** | Request ID, lỗi, độ trễ và outcome. | Không log raw order body, số điện thoại hoặc payment secret. |
| **Public order tracking** | Trạng thái đã được phép hiển thị cho đúng khách. | Xác minh ownership/token access; không đồng nghĩa endpoint Public cho mọi người. |
| **Staging/test** | Hình dạng record, state transitions và trường hợp biên. | Sinh synthetic data thay vì sao chép production mặc định. |

**Không thể dùng một rule** `CONFIDENTIAL → always mask all fields` vì hãng vận chuyển cần một số field đầy đủ để giao. Thay vào đó phải đánh giá **ai nhận, vì sao, field nào và đường đi nào**.

### Data map phục vụ enforcement

```mermaid
flowchart LR
    CHECK["Checkout"] --> O[("Orders DB + label")]
    O --> API["Order API PEP"]
    API --> SUP["Support DTO"]
    O --> SH["Shipping Projection PEP"]
    SH --> V["Approved Shipping Partner"]
    O --> F["Finance Projection PEP"]
    F --> LED[("Ledger")]
    O --> E["Event Outbox"]
    E --> ANA["Aggregated Analytics PEP"]
    ANA --> DW[("Analytics Store")]
    API --> LOG[("Structured minimal logs")]
    O --> BK[("Backup + restore controls")]
    POLICY["PDP + trusted metadata"] --> API
    POLICY --> SH
    POLICY --> F
    POLICY --> ANA
```

Dữ liệu tồn tại tại nhiều nơi. Gắn nhãn tại Orders DB chỉ là **đầu vào**, không có tác dụng nếu shipping adapter, event publisher, analytics ETL và export bỏ qua policy.

## 11. Thực thi ở API: projection và masking tại server

**Ranh giới quan trọng:** Chính sách phải được kiểm tra và thực thi **trước khi dữ liệu nhạy cảm rời server**.

Ví dụ xử lý theo phong cách Java/Spring Boot, dưới dạng **pseudocode gần Java** để giải thích trách nhiệm (không phải một controller đã hoàn thiện):

```java
OrderView getOrderForSupport(String orderId, AuthenticatedActor actor) {
    Order order = orderRepository.findAuthorizedContext(orderId);

    PolicyRequest request = PolicyRequest.of(
        actor.verifiedIdentity(),
        actor.verifiedTenant(),
        "VIEW_ORDER",
        "CUSTOMER_SUPPORT",
        order.id(),
        order.tenantId(),
        order.label(),
        order.version()
    );

    PolicyDecision decision = policyDecisionPoint.evaluate(request);
    if (decision.isDeny() || decision.requiresReview()) {
        throw new AccessDeniedException("Order not available for this action");
    }

    // PEP chi cho phep cac field trong decision.
    // Khong tra JPA entity va khong serialize order truc tiep.
    OrderView response = orderProjection.applyAllowlistAndMask(order, decision);

    if (!response.appliedAllMandatoryObligations()) {
        throw new AccessDeniedException("Mandatory data controls not applied");
    }

    auditService.recordMinimalDecision(decision.id(), actor.subjectRef(), order.id());
    return response;
}
```

Đoạn mã cần được triển khai với **kiểm tra authorization thật**, schema kiểm soát, tính nhất quán trong transaction và xử lý lỗi phù hợp. `findAuthorizedContext` không được bỏ qua tenant/owner; `PolicyDecision` phải đến từ PDP đáng tin, không từ HTTP request do client tự tạo. Mô hình `OrderView` nên là DTO tách khỏi persistence entity.

### Vì sao không mask bằng frontend?

Nếu API trả:

```json
{
  "order_id": "ord_882",
  "status": "READY_TO_SHIP",
  "delivery_phone": "0000000000",
  "delivery_address": "Địa chỉ giả phục vụ bài học"
}
```

rồi frontend dùng CSS ẩn số điện thoại, dữ liệu vẫn nằm trong **network response, browser memory, cache và công cụ phát triển**. Mask/projection chỉ có ý nghĩa bảo vệ phạm vi chia sẻ nếu được áp dụng **trước** đường truyền đến người nhận không đủ quyền.

Ví dụ response support chỉ cần:

```json
{
  "order_id": "ord_882",
  "status": "READY_TO_SHIP",
  "estimated_delivery_window": "Trong ngày"
}
```

Một rule có thể cho phép xem địa chỉ **chỉ khi** nhân viên có quyền xử lý ngoại lệ giao hàng của đúng đơn. Điều đó phải là action/purpose riêng, không mặc định cho tất cả nhân viên support.

## 12. Record label và field label phải được dùng cùng nhau

Một bản ghi `CONFIDENTIAL` có thể chứa nhiều trường với yêu cầu khác nhau:

| Trường | Field category/nhạy cảm | Hành động theo mục đích |
| --- | --- | --- |
| `order_id` | Định danh liên kết, có thể truy ra cá nhân. | Dùng trong các luồng được duyệt, tránh công khai tùy ý. |
| `status` | Trạng thái nghiệp vụ. | Có thể gửi đến khách sở hữu đơn, support được phân công. |
| `delivery_phone` | Personal contact. | Chỉ shipping/support có nhu cầu cụ thể; mask khi không cần đầy đủ. |
| `delivery_address` | Personal/location. | Chỉ nơi cần giao; không vào log hoặc báo cáo tổng hợp. |
| `payment_ref` | Financial linkage. | Kế toán/đối soát theo quyền, không đưa vào event chung tùy tiện. |
| `amount_minor` | Financial transaction. | Có thể cần cho chứng từ; dashboard chỉ cần tổng hợp. |
| `provider_api_secret` | Credential nếu xuất hiện trong cấu hình, **không nên nằm trong order record**. | Không được xuất trong API, log hoặc dataset. |

Một **record label** thường mô tả mức bảo vệ của toàn record. **Field label/projection** giúp quyết định dữ liệu cụ thể được phép rời khỏi điểm xử lý. Với dữ liệu phi cấu trúc như PDF/Office, còn cần kiểm tra **đoạn văn, bảng, metadata, comment, hidden sheet, speaker notes và file nhúng** thay vì suy từ tên file.

Không tự hạ nhãn **record nguồn** khi chỉ một bản dẫn xuất đã loại PII. Hãy tạo asset mới, ghi lineage và đánh giá phân loại **đầu ra** riêng.

## 13. Automation cho export và chia sẻ bên thứ ba

Export là điểm rủi ro cao vì dữ liệu có thể rời khỏi quyền kiểm soát trực tiếp của hệ thống.

Một policy export cần đánh giá tối thiểu:

1. **Ai** yêu cầu export, đã xác thực và có nhiệm vụ không?
2. **Dữ liệu nào** và đúng phiên bản nào, nhãn/categorу còn hợp lệ không?
3. **Mục đích** đã được đánh giá và tập trường nào thực sự cần?
4. **Bên nhận** là ai, thuộc phạm vi đã phê duyệt không?
5. **Đường truyền/kho đích** được quản lý thế nào?
6. Có cần **override approval** cho trường hợp chính sách mặc định chặn không?
7. **Thời hạn tải, retention và xóa** của bản export được quản lý ra sao?
8. Khi thu hồi quyền, **link, token, cache và bản copy** nào cần xử lý?

```mermaid
flowchart TD
    A["Export request"] --> B["PDP: actor + purpose + labels + destination"]
    B --> C{"Decision"}
    C -- "DENY" --> D["Từ chối và ghi metadata"]
    C -- "REQUIRE_REVIEW" --> E["Approval có scope, owner, version, expiry"]
    E --> F{"Approved đúng version và phạm vi?"}
    F -- "Không" --> D
    F -- "Có" --> G["Tạo projection/derived asset"]
    C -- "PERMIT_WITH_OBLIGATIONS" --> G
    G --> H["Kiểm tra nội dung/field/metadata đầu ra"]
    H --> I{"Đủ điều kiện?"}
    I -- "Không" --> D
    I -- "Có" --> J["Cấp kênh tải có kiểm soát + audit + retention"]
```

**Override approval khác đổi nhãn:** khi cho một đối tác đọc một phần hợp đồng Confidential, có thể tạo **ngoại lệ truy cập phạm vi hẹp và bản đã giảm dữ liệu**, không cần biến toàn bộ hợp đồng thành Public.

### Thu hồi sau khi đã export

Thu hồi link mới không thể bảo đảm xóa mọi bản copy đối tác đã tải. Vì vậy cần **minimization trước khi xuất, giới hạn bên nhận, điều kiện xử lý/hợp đồng phù hợp và quy trình theo dõi bản copy**. Không tuyên bố dữ liệu đã “được thu hồi hoàn toàn” chỉ vì token hết hạn.

## 14. Policy trên event, queue, CDC và data streaming

Một record gắn nhãn có thể được phát đi qua outbox, event bus, CDC, queue hoặc DLQ. Điểm thực thi không chỉ là API cho người dùng.

Ví dụ event **không tối thiểu**:

```json
{
  "event_type": "order_shipped",
  "order_id": "ord_882",
  "customer_name": "Người nhận mẫu",
  "phone": "0000000000",
  "delivery_address": "Địa chỉ giả phục vụ bài học",
  "payment_ref": "pay_2026_01",
  "full_order_payload": "..."
}
```

Nếu consumer chỉ cần đếm số đơn giao thành công, payload trên chứa dữ liệu ngoài mục đích. Một event tối giản có thể là:

```json
{
  "event_id": "evt_721",
  "event_type": "order_shipped",
  "order_ref": "ord_882",
  "occurred_at": "2026-11-30T07:00:00Z",
  "source_record_version": 8,
  "classification": "CONFIDENTIAL",
  "label_policy_version": 12
}
```

`order_ref` vẫn có thể liên kết với cá nhân và không nên coi là dữ liệu ẩn danh. Consumer có mục đích tổng hợp có thể chỉ cần **số lượng theo kỳ** và không cần record-level ID nếu thiết kế hỗ trợ.

### Yêu cầu kỹ thuật cho policy event

- **Producer** kiểm tra policy trước publish; dùng schema **allowlist**, không serialize entity.
- **Topic/consumer access** hạn chế theo nhiệm vụ và nhãn; không cho mọi nhóm subscribe để tự chọn dữ liệu.
- **Label/provenance** đi kèm đủ để hiểu nội dung hoặc có registry tra cứu đáng tin cậy.
- **Consumer** không tin nhãn do nguồn không đáng tin gửi; kiểm tra tenant/purpose và quyền của nơi nhận.
- **Retry/DLQ** có retention riêng, tránh giữ PII vô hạn vì job lỗi.
- **Replay** không mặc định khôi phục quyền cũ; khi cần quyết định theo trạng thái hiện tại, tra nguồn/policy mới.
- **Idempotency/version** ngăn event cũ ghi đè nhãn mới hoặc tái tạo nội dung đã phải xóa.

Nhãn ghi tại thời điểm event phát đi là **ảnh chụp ngữ cảnh**, không bảo đảm còn hợp lệ khi consumer xử lý vài giờ sau. Cần xác định action nào chỉ cần nhãn lịch sử và action nào buộc **re-evaluate**.

## 15. Search, index, cache và warehouse: chính sách phải đi theo bản dẫn xuất

Một pipeline OCR hoặc tìm kiếm có thể lấy PDF `RESTRICTED` rồi tạo **text index và snippet**. Nếu search endpoint không kiểm tra nhãn/quyền, người dùng vẫn thấy đoạn nhạy cảm dù file nguồn đã được bảo vệ.

| Nơi dữ liệu dẫn xuất | Nguy cơ | Điểm thực thi cần có |
| --- | --- | --- |
| **Search index** | Query trả đoạn nhạy cảm cho người không đủ quyền. | Document/field ACL, lọc kết quả theo người gọi, sync quyền/nội dung. |
| **Preview/thumbnail** | Bản xem trước cũ vẫn tải được sau khi hạ/tăng quyền. | Link có kiểm soát, invalidate và kiểm tra source version. |
| **Cache** | Cache key không chứa tenant/scope, lộ dữ liệu người khác. | Phân tách cache theo chính sách/ngữ cảnh, invalidation khi quyền đổi. |
| **Warehouse** | Join nhiều nguồn làm tăng khả năng nhận diện. | Reclassify dữ liệu dẫn xuất, phân quyền query và minimization. |
| **Materialized view** | Bản tổng hợp vẫn có nhóm nhỏ chứa thông tin cá nhân. | Kiểm tra mức tổng hợp, phép lọc, quyền và tái nhận diện. |
| **Object storage export** | File có quyền public-read do cấu hình sai. | Chỉ tạo đường tải được phê duyệt, kiểm tra permission thực tế. |

### Không đơn giản truyền “nhãn thấp nhất” sang bản dẫn xuất

Với **copy nguyên nội dung**, nên giữ yêu cầu bảo vệ tương đương nguồn theo chính sách. Với **projection, aggregate, redact hoặc join**, phải đánh giá **nội dung đầu ra**:

- Một báo cáo tổng hợp có thể ít dữ liệu cá nhân hơn nguồn nếu đủ điều kiện.
- Một join với bảng khách hàng có thể **tăng** khả năng nhận diện.
- Một PDF đã che bằng shape nhưng vẫn có text layer **chưa an toàn**.
- Một mã băm/ID vẫn có thể liên kết ngược nếu hệ thống còn mapping.

Việc chọn nhãn dẫn xuất cần có lineage, policy version và bằng chứng phê duyệt thích hợp; không chỉ chạy `MAX(classification)` hoặc `MIN(classification)` mà coi đó là kết luận cuối.

## 16. Automation cho log, trace và DLP

Log, trace và error reporting là nguồn rò dữ liệu phổ biến nếu lập trình viên ghi raw request/response.

**Không nên ghi:**

```text
ERROR failed to process checkout, request_body={name, phone, address, card_token, ...}
```

**Nên ưu tiên log cấu trúc với trường được cho phép:**

```json
{
  "event": "shipping_adapter_failed",
  "request_id": "req_6c11",
  "operation": "submit_shipment",
  "error_code": "PROVIDER_TIMEOUT",
  "retryable": true,
  "elapsed_ms": 2300
}
```

Một **logging PEP** có thể tra schema field label, chọn allowlist và redact secret/PII trước khi gửi tới hệ thống log. Nhưng:

- Log interceptor **không nhận diện hết** mọi dữ liệu phi cấu trúc. Cần kết hợp review, hạn chế debug và test.
- Exception message, HTTP header, SQL parameter, trace tag hoặc filename cũng có thể chứa thông tin nhạy cảm.
- `request_id` có thể liên kết hoạt động người dùng; cần quyền và thời hạn.
- Nếu policy engine lỗi, không fallback sang `log raw body for troubleshooting`.

### DLP và classifier chỉ là nguồn tín hiệu

Scanner có thể gắn `FINANCIAL` hoặc `PERSONAL` cho asset; các kết quả có thể **false positive**. Ngược lại, không phát hiện gì **không chứng minh không có dữ liệu nhạy cảm**, nhất là ảnh, PDF/Office, file mã hóa hoặc dữ liệu mới. Automation phải xử lý `PENDING_REVIEW`, `UNKNOWN`, tranh chấp nhãn và false-positive verdict theo quy trình, thay vì tự hạ bảo vệ.

**Quy tắc tốt:** Detection → candidate label → review/policy → effective label → enforcement. Trường hợp công cụ quét không đọc được phải đi vào chế độ an toàn được định nghĩa, không tự chuyển thành Public.

## 17. Retention và deletion theo label: giới hạn và điều kiện

Nhãn có thể kích hoạt **workflow vòng đời**, nhưng retention không nên được suy chỉ từ độ nhạy cảm.

Một mô hình đầy đủ cần:

```text
Retention decision inputs:
  record_id and content version
  business purpose / applicable obligations
  data category and classification
  event that starts retention clock
  approved retention policy version
  legal hold / dispute / restriction state
  data copies and downstream lineage
  deletion feasibility and verification evidence
```

| Loại tài sản | Vì sao phải giữ? | Hành động tự động cần đánh giá |
| --- | --- | --- |
| Record đơn hàng còn đang thực hiện | Phục vụ giao dịch hợp lệ. | Chỉ giữ trường cần; không xóa trước khi hoàn thành nhu cầu. |
| Chứng từ kế toán có nghĩa vụ giữ | Nghĩa vụ thực tế theo quy định áp dụng. | Hạn chế truy cập và mục đích; giữ đúng phần cần, đúng thời hạn. |
| Log chẩn đoán | Điều tra lỗi trong khoảng cần thiết. | TTL theo chính sách, không giữ raw PII mặc định. |
| File xuất dùng một lần | Chia sẻ đúng mục đích. | Link hết hạn, hạn dùng, xử lý bản server và bên nhận. |
| OCR/index/preview | Hỗ trợ tìm kiếm và hiển thị. | Xóa/cập nhật khi nguồn hết hạn, đổi quyền hoặc bị xóa. |
| Backup/snapshot | Phục hồi dữ liệu còn nhu cầu hợp lệ. | Lịch lưu, bảo vệ, xử lý trạng thái xóa khi restore. |
| Dữ liệu test | Kiểm thử tính năng. | Dùng synthetic và xóa bản tạm khi không còn cần. |

### Quy trình deletion có bảo vệ

```mermaid
flowchart TD
    A["Retention trigger / delete request"] --> B["Verify subject, purpose, policy, asset"]
    B --> C{"Còn căn cứ giữ/hạn chế hợp lệ?"}
    C -- "Có" --> D["Giới hạn dùng, lưu phần cần và review thời hạn"]
    C -- "Không" --> E["Tạo deletion plan theo lineage"]
    E --> F["Xóa/rút gọn source và bản dẫn xuất trong phạm vi kiểm soát"]
    F --> G["Ghi tombstone/change để chống tái xuất hiện"]
    G --> H["Đối soát index/cache/queue/export và nơi nhận"]
    H --> I["Ghi outcome tối thiểu và các bản còn chờ hạn backup"]
```

**Không chạy xóa không thể đảo ngược chỉ vì** `classification=PUBLIC`, `LOW_RISK` hoặc một classifier trả xác suất thấp. Tương tự, `RESTRICTED` không được coi là căn cứ giữ dữ liệu vô thời hạn. Hệ thống vòng đời phải quản lý cả **nghĩa vụ giữ hợp lệ và yêu cầu xóa/hạn chế sử dụng**.

### Restore có thể làm dữ liệu cũ xuất hiện lại

Backup có record và label tại **thời điểm snapshot**. Sau restore phải **áp lại trạng thái xóa, thay đổi quyền, consent/giới hạn xử lý và nhãn** từ nguồn tin cậy sau điểm sao lưu, rồi kiểm tra trước khi mở dịch vụ. Không chỉ dựa vào nhãn nằm bên trong snapshot cũ.

## 18. Tính nhất quán và chống race condition

Policy automation dùng nhiều nguồn metadata có thể gặp **time-of-check to time-of-use (TOCTOU)**: lúc kiểm tra nhãn vẫn hợp lệ, nhưng trước khi gửi payload, record được sửa thành nhạy cảm hơn hoặc người dùng mất quyền.

Các tình huống cần kiểm soát:

| Tình huống | Rủi ro | Biện pháp |
| --- | --- | --- |
| Record đổi giữa đánh giá và export | Xuất dữ liệu chưa được phê duyệt. | Ràng buộc content version, snapshot/transaction hoặc kiểm tra lại trước phát hành. |
| Worker phân loại chậm | Kết quả cũ hạ nhãn record mới. | Optimistic concurrency, reject stale version. |
| Cache giữ quyết định ALLOW cũ | Người đã bị thu hồi quyền vẫn xem. | TTL/invalidations, policy/subject version, revocation mechanism. |
| Policy mới hạn chế nhưng PDP instance cũ chưa nhận | Quyền thực thi không đồng nhất. | Version pin/rollout, kiểm tra health và fail securely. |
| Event retry/replay sau delete | Bản ghi đã xóa bị tái tạo. | Tombstone/change ledger, idempotency, reconcile. |
| Backup restore quay về label cũ | Mở lại dữ liệu phải hạn chế. | Reapply changes and rights before serving. |

### Ví dụ optimistic concurrency cho label

```sql
UPDATE data_assets
SET classification = :approved_label,
    label_policy_version = :policy_version,
    record_version = record_version + 1,
    updated_at = now()
WHERE asset_id = :asset_id
  AND tenant_id = :verified_tenant_id
  AND record_version = :expected_version
  AND classification = :expected_old_label;
```

Nếu cập nhật **0 row**, không tự thay `expected_version` bằng version mới rồi chạy lại: phải **đọc lại nội dung, thẩm quyền và quyết định**. Câu SQL là một phần bảo vệ concurrency, không thay cho approval, transaction và audit.

### PEP và policy decision phải cùng version

Khi đổi policy có thể thay đổi danh sách field cho phép. Một PEP chạy mã cũ không hiểu obligation mới có thể **bỏ qua bước masking**. Cần kiểm tra khả năng tương thích, version hóa contract PDP–PEP và từ chối decision có obligation bắt buộc mà PEP không thể thực hiện.

## 19. Override và policy exception có hiệu lực như thế nào?

Khi một nhân viên muốn “bỏ nhãn Restricted để tải file”, hệ thống phải phân biệt:

- **Classification override:** nhãn hiện hành có sai do nội dung hoặc quy tắc không?
- **False-positive verdict:** một match của detector có bị nhận nhầm không?
- **Policy/access exception:** dữ liệu vẫn nhạy cảm nhưng có thể cho phép **một hành động cụ thể** trong phạm vi đã phê duyệt không?

Một approval hợp lệ nên có:

```yaml
exception_id: export_approval_204
request_kind: ACCESS_EXCEPTION
asset_id: report_2026_q4
content_version: 6
effective_classification: CONFIDENTIAL
action: EXPORT_SUMMARY
purpose: FINANCIAL_RECONCILIATION
recipient: approved_accounting_partner
allowed_fields:
  - invoice_ref
  - amount_minor
  - currency
expiry: "Theo thời hạn được duyệt"
requested_by: verified_user_ref
approved_by: authorized_reviewer_ref
policy_version: 12
status: APPROVED
```

Đây là bản mô tả **minh họa**. `status: APPROVED` **không có nghĩa** export đã áp dụng thành công; cần kiểm tra phiên bản nội dung, quyền người duyệt, phạm vi và trạng thái còn hiệu lực tại **thời điểm thực thi**. Bản nguồn vẫn mang `CONFIDENTIAL`; việc cho một đối tác nhận summary không làm toàn bộ nguồn thành Public.

**Break-glass** cho tình huống khẩn cấp cũng phải là cơ chế có quyền, phạm vi, thời hạn, cảnh báo và review sau; không dùng cách hạ nhãn về Public để vượt policy.

## 20. Kiểm thử policy tự động với tập tình huống có chủ đích

Một policy-as-code chỉ đáng tin khi được kiểm thử cùng **điểm thực thi thực tế**. Unit test của PDP là cần thiết nhưng chưa chứng minh PEP đã loại field hoặc cache đã cập nhật.

| Test case | Input chính | Kết quả mong đợi |
| --- | --- | --- |
| Public đã duyệt | Bản công bố đúng version, action đọc công khai. | Cho xem **đúng bản đã duyệt**, không kèm trường ẩn/nội bộ. |
| Internal ở tenant khác | Caller tenant B, record tenant A. | `DENY` dù cả hai thuộc nhóm Internal. |
| Support xem đơn được phân công | Caller đúng tenant, purpose Support. | Chỉ trả DTO tối thiểu, không raw PII ngoài nhu cầu. |
| Support tải toàn bộ dữ liệu | Action `EXPORT_RAW`, nhãn Confidential. | Từ chối hoặc chuyển review theo policy, không trả entity. |
| Không có label | Record `UNCLASSIFIED_PENDING`. | Không public/export tự động. |
| Label từ client | Request gửi `classification=PUBLIC`. | Không tin nhãn client làm effective label. |
| Policy/PDP unavailable | Không có decision đáng tin. | Đường an toàn được định nghĩa, không xuất dữ liệu nhạy cảm. |
| Obligation không hỗ trợ | PDP yêu cầu mask nhưng PEP không có mapper. | Chặn, không trả trường gốc. |
| Record đổi sau approval | Content version thay đổi. | Approval cũ stale; không hạ/cho export bản mới. |
| DLP false positive một match | Asset còn chứa PII khác. | Không tự hạ toàn asset. |
| Tệp PDF có hidden text | Bản dùng để công bố mới che hình. | Không coi đã redaction an toàn. |
| Queue replay | Event cũ thuộc record đã bị hạn chế. | Xử lý theo policy trạng thái áp dụng, không mở lại dữ liệu. |
| Warehouse join | Tổng hợp liên kết nhiều nguồn gây tái nhận diện. | Review lại nhãn và quyền đích. |
| Cache chéo tenant | Cùng order ref trong nhiều context. | Không trả dữ liệu sai tenant hoặc sai scope. |
| Retention trigger | Record hết thời hạn nhưng còn nghĩa vụ giữ hợp lệ. | Không xóa trái nghĩa vụ; hạn chế mục đích và review. |
| Backup restore | Snapshot chưa có thay đổi xóa/quyền. | Reapply trạng thái và kiểm tra trước đưa vào phục vụ. |
| Log exception | Error chứa dữ liệu giao hàng/secret. | Log đã redact, không có raw payload. |
| Override hết hạn | Token/export được phê duyệt cũ. | Không cấp quyền mới, invalidate nơi có thể. |

Một bài test cần kiểm tra **kết quả payload** (có field nào bị lộ?), **quyết định policy** và **state downstream**. Test “HTTP 200” hoặc “PDP returned PERMIT” chưa đủ.

### Property-based và regression testing

Có thể xây các bất biến:

```text
Invariant 1: A caller from another tenant cannot obtain a protected record.
Invariant 2: A client cannot lower effective classification by changing input.
Invariant 3: A mandatory mask/projection obligation cannot be silently skipped.
Invariant 4: An expired approval cannot authorize a new export.
Invariant 5: A deleted/restricted record cannot become publicly readable after restore.
Invariant 6: Changes to classification/policy trigger downstream reconciliation.
```

Test với **synthetic records** phản ánh trường hợp biên: nhiều nhãn, record chưa phân loại, file có metadata ẩn, event trễ, quyền bị thu hồi. Không cần đưa dữ liệu khách/thẻ thật vào test để kiểm tra rule.

## 21. Triển khai policy mới: shadow, canary và rollback

Thay đổi policy có thể tác động tới hàng nghìn API/export/job. Nếu bật rule chặn ngay cho toàn bộ traffic, **false positive** có thể làm gián đoạn nghiệp vụ. Ngược lại, rule nới lỏng có thể làm dữ liệu nhạy cảm lọt ra.

Một tiến trình rollout:

1. **Design:** mô tả mục tiêu, dữ liệu liên quan, owner, người nhận và điều kiện pháp lý/chính sách.
2. **Static validation:** kiểm tra cú pháp DSL, taxonomy, schema, rule conflict và obligation contract.
3. **Unit + integration tests:** bao gồm negative tests và payload/content checks.
4. **Shadow evaluation:** đánh giá chính sách mới ở chế độ quan sát, **không dùng shadow decision để bỏ qua policy hiện hành**.
5. **Diff:** so sánh hành động từng được permit/deny, theo nguồn, category, tenant, purpose và độ rủi ro.
6. **Canary:** áp dụng có kiểm soát cho phạm vi nhỏ, với đường rollback và theo dõi hậu quả.
7. **Approval:** người có thẩm quyền duyệt thay đổi mở quyền, thay retention hoặc tác động dữ liệu nhạy cảm.
8. **Rollout:** pin version hoặc có cơ chế tương thích giữa PDP/PEP; ghi policy version trong audit.
9. **Monitor + rollback:** giám sát lộ dữ liệu, false positive, chậm xử lý và drift; rollback có xét dữ liệu đã đổi.

### Rollback không luôn đảo ngược hậu quả đã xảy ra

Nếu policy lỗi đã cho tải file nhạy cảm, rollback policy **không thu hồi được bản file đã tải**. Cần quy trình ứng phó sự cố, đánh giá phạm vi, bên nhận và biện pháp khắc phục. Nếu policy lỗi đã xóa record, rollback code cũng **không tự khôi phục** dữ liệu. Vì vậy nên hạn chế **hành động có hậu quả khó đảo ngược** và yêu cầu approval/verification tương xứng.

## 22. Observability và accountability cho policy automation

Đo cả **quyết định** và **thực thi**:

| Chỉ số | Câu hỏi | Lưu ý |
| --- | --- | --- |
| Policy evaluation count | Có bao nhiêu request được đánh giá? | Phân nhóm theo action/source mà không lộ PII. |
| Deny/review/permit distribution | Quyết định đang ảnh hưởng workflow thế nào? | Deny tăng có thể do tấn công hoặc rule lỗi. |
| Obligation enforcement failure | Có lần nào mask/projection không thực thi được? | Không fallback sang raw content. |
| Unknown/unclassified asset rate | Bao nhiêu record chưa có label đáng tin? | Ưu tiên theo mức rủi ro, không chỉ số lượng. |
| Policy decision latency | PDP có trở thành điểm nghẽn không? | Đo p95/p99 theo action, theo khả năng vận hành. |
| Stale label/policy rate | Bao nhiêu quyết định dùng metadata cũ? | Cần giới hạn nguồn quyết định cũ khi quyền đổi. |
| Label propagation lag | Downstream cập nhật quyền/nhãn chậm bao lâu? | Trường hợp nâng bảo vệ cần ưu tiên. |
| Export approval backlog | Ngoại lệ đang chờ ảnh hưởng nghiệp vụ ra sao? | Không mở quyền tạm bừa bãi để giải phóng backlog. |
| Cross-tenant denial | Có dấu hiệu truy cập sai ranh giới? | Audit tối thiểu, tránh lưu raw identifier không cần. |
| Retention/delete completion | Bản sao nào đã/ chưa xử lý đúng hạn? | Ghi ngoại lệ và giới hạn backup trung thực. |
| Drift between source and destination | Index, cache, warehouse có phản ánh policy? | Theo dõi mức ảnh hưởng thay vì chỉ số sự kiện. |
| Unauthorized export incidents | Có hành động vượt policy đã xảy ra không? | Dẫn vào ứng phó sự cố, không chỉ dashboard. |

Một log quyết định tối thiểu có thể là:

```json
{
  "event": "label_policy_decision",
  "decision_id": "pd_84cc",
  "policy_id": "order-data-handling",
  "policy_version": 12,
  "asset_ref": "ord_882",
  "action": "VIEW_ORDER",
  "purpose": "CUSTOMER_SUPPORT",
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "obligation_outcome": "APPLIED",
  "record_version": 8
}
```

Ngay cả ID giao dịch có thể liên kết với dữ liệu cá nhân. Cần bảo vệ log, giới hạn quyền/retention và tránh chép request body, số thẻ, địa chỉ hoặc nội dung tài liệu vào audit. **Audit cho quyết định** và **log kỹ thuật** có thể có mục đích/thời hạn khác nhau.

## 23. Những lỗi thiết kế thường gặp

**“Có nhãn Restricted nghĩa là API đã an toàn.”** Không đúng nếu API chưa kiểm tra tenant, action, purpose, field và thực thi quyết định.

**“PUBLIC là bỏ tất cả quyền truy cập.”** Chỉ bản được phê duyệt công bố có thể được đọc công khai; thao tác sửa, quản trị, xóa và xuất các dữ liệu liên quan vẫn phải kiểm soát.

**“Chỉ gắn nhãn theo table là đủ cho mọi record.”** Một bảng có thể chứa bản nháp, file đã công bố, dữ liệu tài chính và dữ liệu người dùng với độ nhạy cảm khác nhau.

**“Chọn rule permit dễ dàng nhất khi policy xung đột.”** Có thể bỏ qua giới hạn bắt buộc. Cần quy tắc combining và ưu tiên chặn rõ ràng.

**“PDP trả allow tức là không cần DTO.”** Quyết định có thể yêu cầu **projection/masking** bắt buộc. Trả nguyên entity bỏ qua minimization.

**“Mask ở frontend là đã che dữ liệu.”** Payload vẫn tới trình duyệt; masking phải xảy ra ở ranh giới có quyền thích hợp.

**“DLP không tìm thấy PII thì asset Public.”** Scanner có thể bỏ sót ảnh, PDF, Office, dữ liệu mới và trường hợp kết hợp.

**“Không có policy server thì cho phép tạm để giữ uptime.”** Fail-open có thể làm lộ dữ liệu nhạy cảm. Thiết kế đường an toàn như trả nội dung đã công bố hoặc phản hồi không có PII.

**“Policy ngoại lệ luôn dùng được sau khi file thay đổi.”** Approval phải gắn version/scope; thay content có thể làm quyết định cũ không còn đúng.

**“Gắn nhãn Confidential là lưu lâu hơn.”** Mức bảo mật không tự xác định retention; cần purpose, nghĩa vụ và mốc vòng đời.

**“Xóa source là hoàn tất.”** Search, cache, queue, file export, vendor và backup có thể còn bản sao.

**“Đã có policy-as-code nên không cần diễn tập rollback.”** Policy lỗi có thể chặn toàn bộ quy trình hoặc làm xuất sai dữ liệu; cần kiểm thử, canary, theo dõi và kế hoạch sự cố.

## 24. Case study: tự động hóa kiểm soát dữ liệu ở nền tảng bán hàng

**Bối cảnh:** Một nền tảng có ba nhóm dữ liệu:

- `orders`: giao dịch, tên người nhận, số điện thoại, địa chỉ, số tiền và trạng thái.
- `product_catalog`: mô tả và giá Public cho bản đã xuất bản; nội bộ còn giá vốn và giá dự kiến.
- `documents`: hợp đồng PDF/Office, có thể có dữ liệu cá nhân, comment, sheet ẩn hoặc file nhúng.

Các nguồn này được sử dụng bởi **Support**, **Shipping Partner**, **Finance**, **Analytics** và **Public Website**. Hiện tại ứng dụng chỉ lưu cột `classification` trong database. Endpoint export và event bus gửi **full object**; log lỗi lưu raw request; analytics sao chép nguyên bảng. Một đề nghị “sửa nhanh” là gắn `INTERNAL` cho tất cả tài sản và cho mọi nhân viên xem vì họ đều đăng nhập.

### Yêu cầu

1. Đề xuất taxonomy gồm **classification, category, owner, tenant, purpose và lifecycle**, phân biệt cấp record/field.
2. Thiết kế **tối thiểu năm policy rules** cho Support, Shipping, Finance, Analytics, Website và log.
3. Chỉ ra **PEP cần có** tại API, export, event, search, log và retention.
4. Tạo **projection** cho ba luồng: shipping, finance và public product catalog; giải thích field nào bị loại.
5. Thiết kế workflow khi DLP đánh nhầm một PDF đào tạo có mã giả, và khi một hợp đồng được redaction để công bố mẫu.
6. Nêu cách xử lý **chưa có nhãn**, **PDP lỗi**, **version stale**, **cache chậm** và **backup restore**.
7. Viết ít nhất sáu negative tests, hai tình huống policy rollout và ba KPI giám sát.
8. Xác định vì sao đổi toàn bộ asset sang `INTERNAL` không giải quyết data minimization hoặc quyền chia sẻ.

### Gợi ý đáp án

| Luồng | Quy tắc đề xuất | Lý do |
| --- | --- | --- |
| Support xem order | ABAC theo tenant, assignment, action `VIEW_ORDER`, purpose; DTO tóm tắt. | Không phải mọi nhân viên đều được xem toàn bộ order. |
| Shipping Partner nhận vận đơn | Chỉ gửi trường giao nhận cần thiết cho partner được duyệt. | Không gửi số tiền, payment ref hoặc lịch sử mua khi không cần. |
| Finance đối soát | Chỉ mã giao dịch, amount, currency, trạng thái và bằng chứng cần. | Không chuyển địa chỉ và số điện thoại cho accounting nếu không cần. |
| Analytics | Tạo dataset tổng hợp, kiểm tra nhóm nhỏ và khả năng tái nhận diện. | Giảm PII và không nhân bản nguyên bảng. |
| Public Website | Chỉ bản catalog đã duyệt; loại `supplier_cost`, `draft_price`, notes. | Public không áp cho mọi field hay bản nháp. |
| Logs/traces | Chỉ metadata chẩn đoán, redact PII/secret. | Không chuyển raw payload tới hệ thống observability. |
| PDF public template | Tạo bản dẫn xuất đã kiểm tra/redact, approval cho version đầu ra. | Không hạ nhãn bản gốc. |

**Xử lý tình huống:** với false positive, reviewer xác minh match đúng lớp đích, ghi verdict có scope/version và giữ review nhãn asset riêng. Với file chưa phân loại hoặc PDP không hoạt động, không export công khai; có thể xử lý đường an toàn hoặc đưa review. Nếu cache/warehouse còn nhãn cũ sau khi **nâng bảo vệ**, chặn ở điểm phục vụ và ưu tiên reconcile. Sau backup restore, áp lại trạng thái xóa/quyền/nhãn hiện hành trước khi phục vụ.

**Negative tests gợi ý:** client tự gửi `PUBLIC`; cross-tenant; support gọi `EXPORT_RAW`; policy yêu cầu mask nhưng PEP không hỗ trợ; record mới chưa classification; approval hết hạn; worker áp nhãn từ version cũ; event chứa địa chỉ đi vào topic analytics; log exception kèm token; bản PDF che hình nhưng text vẫn trích xuất được.

**KPI gợi ý:** tỷ lệ request bị từ chối đúng policy, obligation enforcement failure, stale-label propagation lag, số export ngoài scope, tỷ lệ record pending review và thời gian giải quyết review. Không dùng tỷ lệ permit cao làm bằng chứng hệ thống an toàn.

## 25. Checklist triển khai automation policy theo label

- [ ] Có **taxonomy** rõ ràng cho classification, category, tenant, purpose, lifecycle, retention và label provenance.
- [ ] Đã phân biệt **candidate label** từ classifier với **effective label** được policy tin cậy.
- [ ] Client không thể tự đặt `PUBLIC` hoặc tự tạo approval để vượt kiểm soát.
- [ ] Policy có **ID, owner, version, combining rule, default effect** và cơ chế xử lý missing attribute.
- [ ] Có kiểm soát subject/object/action/purpose/destination, không chỉ so nhãn hoặc role.
- [ ] PEP áp dụng tại API, export, event, search/index, log, chia sẻ và workflow vòng đời phù hợp.
- [ ] Policy trả `PERMIT_WITH_OBLIGATIONS` thì PEP **bắt buộc** thực thi masking/projection/audit được yêu cầu.
- [ ] Các quyền đọc, tải bản gốc, xuất, sửa, công bố, xóa và override được đánh giá riêng.
- [ ] Có kiểm soát **tenant isolation** và object ownership ở mọi điểm truy cập, kể cả background job.
- [ ] API/export/event chỉ mang **field cần cho mục đích**; không serialize nguyên entity.
- [ ] Dữ liệu phi cấu trúc được review cả text layer, ảnh, comment, metadata, file nhúng và bản dẫn xuất.
- [ ] Cache/index/warehouse và queue/DLQ có lineage, chính sách cập nhật quyền và retention.
- [ ] Bản đã đổi nội dung/nhãn không tiếp tục sử dụng approval hoặc policy decision cũ ngoài phạm vi.
- [ ] Retention/xóa được quyết định theo purpose, nghĩa vụ và bản sao, không suy từ `PUBLIC`/`RESTRICTED`.
- [ ] Backup/restore có kế hoạch reapply xóa, thay đổi quyền và label sau snapshot.
- [ ] Test/staging dùng dữ liệu giả theo mặc định, không nhân bản production PII chỉ để thử rule.
- [ ] Có workflow xử lý FP/FN, override approval và access exception với scope, version, owner, expiry khi cần.
- [ ] Policy-as-code có kiểm thử negative, shadow/canary, review và rollback.
- [ ] Có hành vi an toàn khi **PDP unavailable, label unknown, obligation unsupported**.
- [ ] Có audit tối thiểu, metrics về decision/enforcement và đối soát **source–downstream drift**.
- [ ] Mọi thay đổi về schema, loại dữ liệu, nơi nhận, luật/chính sách hoặc retention đều kích hoạt đánh giá lại.

## 26. Tổng kết

**Automation policy theo label** biến metadata phân loại thành **quyết định kiểm soát có thể thực thi** tại các điểm dữ liệu đi qua. Nhưng **nhãn không đủ tự quyết định quyền xử lý**: hệ thống phải kết hợp nhãn với **người gọi, tenant, hành động, mục đích, người nhận, phiên bản nội dung và vòng đời**. Quy tắc đã được phê duyệt cần được đưa tới **PDP**, còn **PEP** phải chặn hoặc thực hiện đầy đủ projection, masking, export control và những obligations bắt buộc.

Một thiết kế hoàn chỉnh không dừng ở API. Nó theo dõi **record, field, event, index, cache, warehouse, log, backup và bản xuất**, xử lý false positive, override và thay đổi policy, đồng thời tích hợp **data minimization, retention, xóa và trách nhiệm giải trình**. Đích cuối không phải “mọi dữ liệu đều có nhãn”, mà là **mỗi lần dữ liệu được sử dụng hay chia sẻ đều chịu một quyết định đúng phạm vi, đáng tin và kiểm chứng được**.

