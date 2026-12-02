# Resource attribute: thuộc tính tài nguyên trong ABAC

Giả sử Lan là `editor` của tenant A. Vai trò này cho phép cô chỉnh sửa tài liệu, nhưng không có nghĩa Lan có thể sửa **mọi** tài liệu. Một tài liệu thuộc tenant B phải bị chặn; tài liệu tenant A đã `PUBLISHED` có thể bị khóa; tài liệu `CONFIDENTIAL` cần yêu cầu mức truy cập cao hơn; tài liệu riêng tư do người khác sở hữu có thể đòi ACL cụ thể. Những thông tin ấy nằm ở **tài nguyên đang được yêu cầu**, không chỉ ở user.

**Resource attribute** là thuộc tính mô tả tài nguyên và được sử dụng trong quyết định **Attribute-Based Access Control (ABAC)**: ví dụ `tenant_id`, `owner_id`, `classification`, `state`, `visibility` hoặc `project_id`. Chính sách đánh giá thuộc tính đó cùng **subject – action – context** để trả lời: *principal này có được thực hiện thao tác này trên đúng tài nguyên này, trong điều kiện hiện tại không?*

Bài thuộc chương **ABAC nền tảng** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung liên kết RBAC với ABAC, quyền theo object và tenant, quyết định PEP/PDP, xác minh nguồn thuộc tính, thực thi tại server, quản trị policy, kiểm toán và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa **resource attribute** và phân biệt nó với subject, action, environment/context attribute.
- Thiết kế bộ thuộc tính tài nguyên gồm định danh, tenant, owner, project, nhãn bảo mật, trạng thái và thông tin chia sẻ.
- Xác định **nguồn có thẩm quyền** cho từng thuộc tính; không tin giá trị tự khai từ request body hoặc HTTP header.
- Viết điều kiện ABAC kết hợp role/permission với `resource.tenant_id`, `resource.owner_id`, `resource.state` và `resource.classification`.
- Phân biệt quyền ở **loại tài nguyên** với quyền ở **đúng object**, và phân biệt quyền đọc list/search với quyền đọc chi tiết.
- Xử lý thuộc tính không có, lỗi thời, sai kiểu, mâu thuẫn, thay đổi đồng thời hoặc đến từ nhiều nguồn.
- Thực hiện kiểm tra phía server và bảo vệ thao tác bằng transaction, conditional update và chiến lược chống **TOCTOU**.
- Xây ma trận kiểm thử ABAC, BOLA/IDOR, cross-tenant, mass assignment, PDP/PIP failure và cache contamination.

## 2. Vị trí của resource attribute trong mô hình ABAC

Trong mô hình phân quyền theo thuộc tính, quyết định có thể được biểu diễn khái quát:

```text
Decision = Evaluate(
  subjectAttributes,
  actionAttributes,
  resourceAttributes,
  environmentAttributes,
  policy
)
```

| Nhóm thuộc tính | Mô tả | Ví dụ |
| --- | --- | --- |
| **Subject** | Chủ thể yêu cầu và tư cách bảo mật của họ | `principal_id`, `tenant_roles`, `department`, `clearance` |
| **Action** | Hành động nghiệp vụ cần kiểm soát | `document:read`, `document:update`, `document:export` |
| **Resource** | Đặc tính của **đúng đối tượng** bị truy cập | `tenant_id`, `owner_id`, `classification`, `state` |
| **Environment / context** | Điều kiện thực hiện request | Thời điểm, mức xác thực, mục đích, tình trạng thiết bị |
| **Policy** | Quy tắc kết hợp các thuộc tính | Chỉ editor cùng tenant sửa bản nháp có quyền trên object |

Đây là mô hình khái niệm. Một hệ thống có thể gọi thông tin môi trường là `context` và phân loại một thuộc tính vào nhóm khác tùy thiết kế. Điều quan trọng là **ý nghĩa, nguồn tin cậy và cách kiểm soát** phải rõ ràng.

### Cùng principal, cùng action, khác resource

Lan có role `editor` ở tenant A và gọi `document:update`:

| Resource | Thuộc tính liên quan | Quyết định minh họa |
| --- | --- | --- |
| `doc-1` | Tenant A, owner Lan, `DRAFT` | `PERMIT` nếu các điều kiện khác thỏa |
| `doc-2` | Tenant A, owner Minh, `DRAFT`, không có grant sửa | `DENY` |
| `doc-3` | Tenant A, owner Lan, `PUBLISHED` | `DENY` nếu chỉ cho sửa `DRAFT` |
| `doc-4` | Tenant B, owner Lan, `DRAFT` | `DENY` vì principal hiện tại thuộc A |
| `doc-5` | Tenant A, owner Lan, `DRAFT`, nhãn `RESTRICTED` | Có thể `DENY` nếu clearance không đủ |

**Có role không đồng nghĩa với có quyền trên mọi object.** ABAC sử dụng resource attribute để thu hẹp quyền theo đặc tính cụ thể của từng tài nguyên.

## 3. Resource attribute bao gồm những gì?

Không có một danh sách thuộc tính bắt buộc cho mọi ứng dụng. Các nhóm thường gặp:

| Nhóm | Thuộc tính ví dụ | Tác dụng trong authorization |
| --- | --- | --- |
| **Định danh** | `id`, `type`, `version` | Xác định object duy nhất và phiên bản đánh giá |
| **Phạm vi tổ chức** | `tenant_id`, `organization_id`, `project_id` | Giới hạn tenant, project, workspace |
| **Sở hữu và quan hệ** | `owner_principal_id`, `created_by`, `acl_version` | Kiểm tra chủ sở hữu, cộng tác và quyền object |
| **Phân loại bảo mật** | `classification`, `sensitivity` | So sánh với clearance, policy dữ liệu |
| **Trạng thái vòng đời** | `state`, `is_archived`, `is_deleted` | Giới hạn các action theo trạng thái |
| **Hiển thị và chia sẻ** | `visibility`, `sharing_policy` | Quy tắc private, tenant-wide, public |
| **Tuân thủ và giữ dữ liệu** | `legal_hold`, `retention_until` | Cấm xóa/sửa hoặc giới hạn xuất dữ liệu |
| **Điều kiện đặc thù** | `region`, `business_unit`, `customer_tier` | Quyền theo thị trường, tổ chức và phạm vi |
| **Dấu vết quản trị** | `policy_tag`, `data_owner_id`, `attribute_version` | Kiểm chứng nguồn và sự thay đổi |

Những tên trên là **schema ví dụ của ứng dụng**. Không phải mọi field đều là thuộc tính để cấp quyền. Ví dụ `title` thường là nội dung hiển thị; nếu policy không dựa vào `title`, đừng đưa cả tiêu đề bí mật vào log PDP chỉ vì trường ấy có sẵn.

### Định danh và thuộc tính để kiểm tra quyền

`resource.id` trả lời **object nào**; `resource.tenant_id` trả lời object thuộc tenant nào; `resource.owner_principal_id` trả lời ai sở hữu theo dữ liệu hiện hành. Chúng không thể thay thế nhau. Một tài liệu `doc-42` có thể chỉ được đánh số duy nhất **trong tenant**; lúc đó phải mang cả tenant vào định danh canonical hoặc luôn ràng buộc truy vấn theo tenant.

Ví dụ:

```json
{
  "id": "doc-42",
  "type": "document",
  "tenant_id": "tenant-A",
  "project_id": "project-A1",
  "owner_principal_id": "tp-A-17",
  "classification": "INTERNAL",
  "state": "DRAFT",
  "visibility": "PRIVATE",
  "legal_hold": false,
  "version": 8
}
```

Đây là ví dụ **resource attributes đã được server tải và xác minh**, không phải body mà client được tự khai để xin quyền.

## 4. Phân biệt thuộc tính tài nguyên với thuộc tính chủ thể

Một nguyên tắc hữu ích: **đừng đặt dữ liệu ở sai phía của phép so sánh**.

```text
subject.tenant_id == resource.tenant_id
subject.id        == resource.owner_principal_id
subject.clearance >= resource.classification
resource.state    == "DRAFT"
```

| Thuộc tính | Nằm ở đâu? | Tại sao? |
| --- | --- | --- |
| Lan có role `editor` tại A | Subject hoặc tenant principal | Role là quyền/tư cách được cấp cho chủ thể |
| `doc-42` thuộc tenant A | Resource | Tenant của object là sự thật về object |
| `doc-42` có owner Lan | Resource | Quan hệ sở hữu được lưu/kiểm chứng theo tài nguyên |
| Lan có clearance `CONFIDENTIAL` | Subject | Mức truy cập là đặc tính của principal |
| `doc-42` gắn nhãn `RESTRICTED` | Resource | Độ nhạy cảm của dữ liệu |
| Request sử dụng MFA | Context | Mức xác thực của request/session hiện tại |

Không lưu `userCanEdit=true` trên chính resource như một sự thật chung nếu quyền thay đổi theo user, thời gian, role hoặc tenant. Đó có thể chỉ là **kết quả đánh giá tại một thời điểm**, không phải thuộc tính bất biến của object.

### Derived attributes

Một số thuộc tính được **suy ra** chứ không nằm trực tiếp trong một cột:

- `effective_classification` có thể là mức lớn nhất giữa nhãn tài liệu và nhãn dự án.
- `is_owner` là quan hệ so sánh giữa subject hiện tại và `resource.owner_id`.
- `has_active_share_grant` xuất phát từ ACL và thời hạn grant.
- `is_editable` có thể được tính từ state, legal hold và business rules.

Thuộc tính dẫn xuất vẫn phải có **nguồn dữ liệu và phiên bản xác định**. Đừng để PEP tính `is_editable` một cách khác PDP hoặc để client tự gửi `is_owner=true`.

## 5. Nguồn có thẩm quyền: tin resource attribute từ đâu?

ABAC **không tự an toàn** chỉ vì rule nhìn có vẻ chính xác. Nếu thuộc tính đầu vào bị giả mạo, PDP có thể cấp quyền sai.

Ví dụ nguy hiểm:

```http
PATCH /api/tenants/tenant-A/documents/doc-42
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "title": "Nội dung mới",
  "tenant_id": "tenant-A",
  "owner_principal_id": "tp-A-17",
  "state": "DRAFT",
  "classification": "PUBLIC"
}
```

Nếu server **lấy những thuộc tính trong body** để hỏi PDP mà không tra cứu document thực tế, attacker có thể giả owner, state hoặc classification. Dù PDP áp dụng rule đúng, nó vẫn quyết định trên dữ liệu sai.

### Bảng nguồn dữ liệu tin cậy

| Thuộc tính | Nguồn nên có thẩm quyền | Không nên tin |
| --- | --- | --- |
| `tenant_id` của tài liệu | Database nghiệp vụ hoặc hệ thống quản lý object | Tenant ID do client tự khai để “chứng minh” quyền |
| `owner_principal_id` | Bảng tài liệu/quyền sở hữu được bảo vệ | Body cập nhật hoặc header `X-Owner` |
| `state` | State machine và bản ghi hiện hành | `state=DRAFT` từ body khi policy kiểm tra quyền |
| `classification` | Dịch vụ phân loại dữ liệu hoặc DB đã được kiểm soát | Nhãn từ biểu mẫu không có quyền gán |
| `visibility` | Thiết lập chia sẻ đã được cấp phép | Query `?visibility=PUBLIC` |
| `acl_version` và grants | Permission store/ACL service | Danh sách collaborator do caller tự đưa |
| `legal_hold` | Hệ thống compliance/retention | Giá trị `false` từ client |
| `project_id` | Quan hệ project–resource được quản lý | Project ID do client thay đổi tùy ý |

**PIP (Policy Information Point)** có thể cung cấp các thuộc tính này cho PDP. Trong kiến trúc khác, PEP tải resource bằng repository tin cậy rồi đưa metadata vào yêu cầu PDP. Cả hai cách cần ranh giới xác thực và hợp đồng rõ ràng.

### Metadata PIP cũng cần authorization

Một PDP có quyền hỏi PIP không có nghĩa mọi caller được xem metadata thô của object. PIP nên kiểm tra service identity, giới hạn phạm vi, sử dụng kết nối được bảo vệ và không tiết lộ owner, classification hoặc ACL của tenant khác trong response/log công khai. Có thể chỉ trả dữ liệu tối thiểu phục vụ policy.

## 6. Thiết kế schema: kiểu, giá trị và tính đầy đủ

Resource attribute cần **schema có kiểu và ràng buộc**, không chỉ chuỗi tùy ý.

| Thuộc tính | Kiểu gợi ý | Giá trị/ràng buộc |
| --- | --- | --- |
| `id` | Định danh canonical | Không rỗng; chỉ hợp lệ trong phạm vi định danh |
| `tenant_id` | Định danh tenant | Phải liên kết với object hiện hành |
| `owner_principal_id` | ID principal hoặc nullable có quy tắc | Phải là principal hợp lệ trong scope nghiệp vụ |
| `classification` | Enum | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `state` | Enum | `DRAFT`, `IN_REVIEW`, `APPROVED`, `PUBLISHED`, `ARCHIVED` |
| `visibility` | Enum | `PRIVATE`, `TENANT`, `PUBLIC` theo chính sách |
| `legal_hold` | Boolean | `true`/`false` từ nguồn compliance |
| `version` | Số nguyên tăng đơn điệu | Dùng phát hiện thay đổi dữ liệu |
| `updated_at` | Timestamp | Hỗ trợ quan sát độ mới, không tự thay version |

**Enum không phải thứ tự tự nhiên.** Ví dụ `"RESTRICTED" > "PUBLIC"` theo so sánh chuỗi không tạo ra thứ tự phân loại bảo mật đáng tin. Nếu cần so sánh classification/clearance, định nghĩa **bảng thứ bậc rõ ràng** và kiểm tra nhãn lạ.

### Thiếu thuộc tính và giá trị không hợp lệ

Giả sử policy yêu cầu:

```text
resource.classification <= subject.clearance
AND resource.state == "DRAFT"
```

Nếu resource thiếu `classification`, hệ thống **không được giả định PUBLIC**. Nếu PIP lỗi khiến `state` không thể xác minh, không được giả định `DRAFT`. Tùy policy engine, đây là `Indeterminate` hoặc rule không match; ở PEP, **chỉ Permit hợp lệ mới được thực thi**.

Phân biệt:

- Thuộc tính **không liên quan** tới policy đang đánh giá có thể không cần tải.
- Thuộc tính **bắt buộc** nhưng không có cần làm đánh giá không thể cấp quyền.
- Thuộc tính **optional có default được phê duyệt** có thể nhận giá trị mặc định theo schema; default đó không được tự động mở thêm quyền.
- Giá trị **không nhận diện** hoặc **sai kiểu** phải bị reject/fail closed theo hợp đồng.

## 7. Tenant attribute: biên bắt buộc của object

Trong SaaS đa tenant, `resource.tenant_id` là một trong những thuộc tính quan trọng nhất. Role `editor` của Lan tại tenant A không cấp quyền sửa tài liệu tenant B.

```text
subject.tenant_id = "tenant-A"
resource.tenant_id = "tenant-B"
action = "document:update"

Kết quả: DENY (không đủ điều kiện tenant).
```

**Tenant trong URL chỉ là tenant client yêu cầu**, không phải tenant của resource đã được xác minh. Server phải tải object với điều kiện tenant, hoặc tra ID canonical an toàn rồi kiểm quan hệ tenant trước khi tiết lộ dữ liệu.

### SQL lookup có ràng buộc tenant

```sql
SELECT id, tenant_id, owner_principal_id,
       classification, state, visibility, version
FROM documents
WHERE tenant_id = :requested_tenant_id
  AND id = :requested_document_id
  AND deleted_at IS NULL;
```

Tránh:

```sql
-- KHÔNG ĐỦ trong hệ thống multi-tenant:
SELECT * FROM documents WHERE id = :requested_document_id;
```

Nếu `id` không duy nhất toàn cục, truy vấn không ràng buộc tenant có thể trả **sai object**. Nếu ID duy nhất toàn cục, truy vấn vẫn có thể vô tình nạp dữ liệu ngoài phạm vi trước khi kiểm quyền.

### Composite identity và cache

Nếu một tài liệu được định danh trong phạm vi tenant, khóa cache phải chứa **tenant + resource ID + các thuộc tính ảnh hưởng policy**. Không cache `resource["doc-42"]` nếu hai tenant đều có ID `doc-42`. Tương tự, cached decision `PERMIT` cho A không được tái sử dụng ở B.

## 8. Ownership attribute: người sở hữu không mặc nhiên toàn quyền

`owner_principal_id` có thể biểu diễn người tạo, người chịu trách nhiệm hoặc người có quyền quản lý object, nhưng **cần định nghĩa riêng ý nghĩa của từng quan hệ**:

| Quan hệ | Ý nghĩa có thể có | Không nên suy ra |
| --- | --- | --- |
| `created_by` | Người tạo bản ghi ban đầu | Người tạo luôn là owner hiện tại |
| `owner_principal_id` | Chủ sở hữu hiện tại theo domain | Owner được xóa bất kể legal hold |
| `data_owner_id` | Người chịu trách nhiệm quản trị dữ liệu | Có quyền đọc mọi trường PII |
| `approver_principal_id` | Người được chỉ định duyệt | Có quyền sửa nội dung |
| `shared_with` hoặc ACL | Principal có grant cụ thể | Mọi collaborator có quyền share/delete |

Ví dụ rule sửa:

```text
PERMIT document:update khi:
  subject có permission document:update trong tenant;
  subject.tenant_id == resource.tenant_id;
  (subject.id == resource.owner_principal_id
   OR có active ACL grant document:update);
  resource.state == DRAFT;
  resource.legal_hold == false.
```

Nếu object bị chuyển chủ sở hữu, chính sách owner-based phải áp dụng **owner hiện hành**, không dùng owner từ lúc cấp token hoặc lúc tải trang. Tác vụ thay owner thường là **action nhạy cảm riêng** như `document:transfer_ownership`, không nằm mặc định trong `document:update`.

### ACL là thuộc tính hay quan hệ?

ACL có thể được biểu diễn như một tập thuộc tính của resource hoặc được lưu trong bảng quan hệ độc lập. Với quy mô lớn, không nhất thiết tải toàn bộ ACL vào request PDP; có thể hỏi PIP “principal này có active grant `document:update` trên resource này không?”. Cần bảo đảm kết quả PIP có tenant scope, freshness và không phải giá trị client tự khai.

## 9. Classification attribute: nhãn bảo mật và clearance

Một chính sách có thể yêu cầu mức clearance của subject đủ cao để truy cập resource:

```text
PUBLIC          = 0
INTERNAL        = 1
CONFIDENTIAL    = 2
RESTRICTED      = 3

AllowRead chỉ khi:
  subject.clearance_rank >= resource.classification_rank
  AND các điều kiện role/tenant/ACL/context cũng hợp lệ.
```

Đây là **mô hình thứ bậc minh họa**, không phải quy tắc áp dụng tự động cho mọi tổ chức. Trong mô hình bảo mật thông tin chính thức, có thể còn **compartments**, mục đích sử dụng, khu vực địa lý, nhãn pháp lý hoặc quy tắc luồng thông tin riêng. Clearance đủ cao **không thay thế** yêu cầu “need to know”, RBAC hay ACL.

### Bảng quyết định ví dụ

| Subject clearance | Resource classification | Kết quả riêng điều kiện clearance |
| --- | --- | --- |
| `INTERNAL` | `PUBLIC` | Thỏa |
| `INTERNAL` | `INTERNAL` | Thỏa |
| `INTERNAL` | `CONFIDENTIAL` | Không thỏa |
| `CONFIDENTIAL` | `INTERNAL` | Thỏa |
| `RESTRICTED` | `RESTRICTED` | Thỏa |
| Không biết | `INTERNAL` | Không có cơ sở cấp quyền |
| `CONFIDENTIAL` | Nhãn lạ `TOPSECRET_X` | Không có cơ sở cấp quyền |

**Phải kiểm nguồn của nhãn resource.** Nếu user có `document:update` và được sửa trực tiếp `classification="PUBLIC"` bằng body, họ có thể hạ nhãn để vượt policy. Thao tác gắn/hạ nhãn cần quyền, quy trình và audit riêng.

### Classification khi export và tổng hợp dữ liệu

Một export chứa nhiều tài liệu có thể mang độ nhạy cảm của **tập dữ liệu kết hợp**; chỉ kiểm classification của một item là không đủ. Trong một số hệ thống, classification hiệu lực của artifact cần ít nhất bằng mức nhạy cảm cao nhất của các nguồn hoặc theo policy phân loại của tổ chức. Cần kiểm hàng, field, đích xuất, người nhận và cách phát artifact theo quy tắc đã duyệt.

## 10. State attribute: hành động phụ thuộc vòng đời tài nguyên

`resource.state` giúp mô tả **trạng thái nghiệp vụ hiện hành**:

```mermaid
flowchart LR
    D["DRAFT"] -->|"document:submit"| R["IN_REVIEW"]
    R -->|"document:approve"| A["APPROVED"]
    A -->|"document:publish"| P["PUBLISHED"]
    R -->|"document:reject"| D
    P -->|"document:archive"| X["ARCHIVED"]
```

| Action | Trạng thái nguồn hợp lệ minh họa | Điều kiện bổ sung |
| --- | --- | --- |
| `document:update` | `DRAFT` | Editor và owner/ACL được phép sửa |
| `document:submit` | `DRAFT` | Có quyền submit, dữ liệu hợp lệ |
| `document:approve` | `IN_REVIEW` | Approver, không tự duyệt theo SoD |
| `document:publish` | `APPROVED` | Publisher có quyền và obligations |
| `document:archive` | `PUBLISHED` | Có quyền lưu trữ, retention phù hợp |
| `document:delete` | Một số state theo policy | Không `legal_hold`, thời hạn lưu giữ cho phép |

Một user có `document:publish` nhưng gửi request xuất bản tài liệu ở `DRAFT` **không đủ điều kiện**. Authorization theo action và state machine phải phối hợp, không cho client tự đổi `resource.state` rồi khiến rule match.

### State hiện hành phải được kiểm tại thời điểm thực thi

Luồng nguy hiểm:

```text
t1: Server tải doc-42, state=DRAFT, version=8.
t2: PDP trả PERMIT document:update.
t3: Reviewer chuyển doc-42 sang IN_REVIEW, version=9.
t4: Server UPDATE theo id đơn lẻ, ghi đè tài liệu đã gửi duyệt.
```

Giải pháp: áp dụng **conditional update** theo tenant, version và các điều kiện state/owner/ACL mà policy phụ thuộc. Nếu có thay đổi, trả conflict hoặc đánh giá lại. Việc decision từng đúng ở `t2` không cấp một giấy phép vĩnh viễn.

## 11. Thuộc tính kế thừa và tài nguyên lồng nhau

Nhiều resource không đứng độc lập:

```text
tenant-A
  └── project-A1 (classification=CONFIDENTIAL, region=VN)
        └── folder-F7 (visibility=PRIVATE)
              └── document-42 (classification=INTERNAL, state=DRAFT)
```

Nếu policy quy định tài liệu không được có classification hiệu lực thấp hơn container, thì:

```text
effectiveClassification(document-42)
  = max(classification(project-A1), classification(document-42))
  = CONFIDENTIAL
```

**Quy tắc kế thừa phải được thiết kế tường minh.** Không phải mọi thuộc tính đều kế thừa theo cùng cách:

| Thuộc tính | Ví dụ cách kết hợp | Cần xác định |
| --- | --- | --- |
| Classification | Mức chặt nhất theo hierarchy | Nhãn có thể hạ hay không; ai cho phép |
| Region/residency | Constraint từ parent và object | Có được chuyển region không |
| Visibility | Parent private có giới hạn child public không | Thứ tự ưu tiên và ngoại lệ |
| Retention/legal hold | Một legal hold ở parent có thể chặn xóa child | Thời điểm hiệu lực và cách thu hồi |
| ACL | Kế thừa grant, deny override hoặc không kế thừa | Tránh mở quyền ngoài dự kiến |

Các thuộc tính dẫn xuất có thể được **materialize** để tối ưu. Khi project đổi classification hoặc ACL, cần làm mới các child liên quan và kiểm soát khoảng thời gian dữ liệu stale. Nếu không thể bảo đảm thuộc tính dẫn xuất còn đúng ở hành động nhạy cảm, hãy đánh giá lại hoặc fail closed.

## 12. PEP, PDP, PIP sử dụng resource attributes thế nào?

```mermaid
flowchart TD
    C["Client yêu cầu document:update"] --> A["Authentication: actor đã xác thực"]
    A --> PEP["PEP tại server"]
    PEP --> DB["Resource repository: tải đúng tenant/id/version"]
    DB --> PEP
    PEP -->|"subject, action, resource, context"| PDP["PDP đánh giá ABAC/RBAC"]
    PIP["PIP: owner, classification, ACL, state nguồn tin cậy"] -->|"Attribute có kiểm chứng"| PDP
    PAP["PAP: quản trị/version policy"] --> PDP
    PDP -->|"PERMIT / DENY / lỗi"| PEP
    PEP --> DEC{"PERMIT hợp lệ + obligation đầy đủ?"}
    DEC -- "Không" --> STOP["Không thực thi; audit phù hợp"]
    DEC -- "Có" --> ENF["Đọc/ghi có ràng buộc tenant, object, version"]
    ENF --> OUT["Response theo quyền và audit"]
```

Hai kiểu tích hợp thường gặp:

1. **PEP cung cấp resource attributes:** server tải object từ database và gửi thuộc tính cần thiết cho PDP. Ưu điểm là gần dữ liệu nghiệp vụ; cần thống nhất schema và tránh client-controlled fields.
2. **PDP hỏi PIP:** PEP gửi resource ID/type, PDP tự lấy owner/state/classification từ nguồn có thẩm quyền. Ưu điểm là policy engine kiểm soát việc lấy thuộc tính; cần authorization của PIP, xử lý latency, freshness và multi-tenant scoping.

Có thể kết hợp cả hai. Nhưng **không cho phép một thuộc tính cùng tên lấy từ hai nguồn mâu thuẫn mà không có quy tắc ưu tiên rõ ràng**. Ví dụ PEP gửi `classification=PUBLIC` còn PIP trả `RESTRICTED` phải được coi là vấn đề nhất quán và xử lý theo chính sách an toàn, không tùy ý chọn giá trị dễ Permit nhất.

### Contract của dữ liệu đưa PDP

Một request evaluation minh họa:

```json
{
  "subject": {
    "principal_id": "tp-A-17",
    "tenant_id": "tenant-A",
    "roles": ["editor"],
    "clearance": "CONFIDENTIAL"
  },
  "action": "document:update",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenant_id": "tenant-A",
    "owner_principal_id": "tp-A-17",
    "state": "DRAFT",
    "classification": "INTERNAL",
    "legal_hold": false,
    "version": 8
  },
  "context": {
    "request_id": "req-851",
    "authentication_strength": "mfa"
  }
}
```

Đây là **JSON contract nội bộ minh họa**, không phải schema bắt buộc của AuthZEN. Nếu triển khai OpenID AuthZEN Authorization API 1.0, cần sử dụng cấu trúc `subject`, `action` với `name`, `resource` có `type`/`id` và `properties` theo đặc tả; phần thuộc tính nghiệp vụ như owner/state/classification được đưa vào `properties` theo hợp đồng. PDP/PEP phải xác thực và kiểm response đúng format tương ứng.

## 13. Viết rule ABAC với resource attribute

Ví dụ policy cho phép đọc tài liệu khi:

1. Subject active trong tenant và có permission `document:read`.
2. `subject.tenant_id == resource.tenant_id`.
3. Classification resource không vượt clearance subject.
4. Resource không bị xóa.
5. Object là của subject, có visibility `TENANT` hoặc có grant đọc tương ứng.

Cho phép cập nhật chỉ khi:

1. Subject có `document:update` trong đúng tenant.
2. Classification/tenant hợp lệ.
3. Resource ở `DRAFT`, không bị legal hold.
4. Subject là owner (hoặc có grant sửa tương đương nếu policy quy định).

### Rego (OPA) minh họa

Đây là một ví dụ policy **Rego v1** đơn giản. Input là thuộc tính **server đã xác minh**:

```rego
package documents.authz

import rego.v1

default allow := false

same_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
}

has_action_permission if {
  some i
  input.subject.permissions[i] == input.action
}

classification_allowed if {
  levels := {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3
  }
  required := levels[input.resource.classification]
  granted := levels[input.subject.clearance]
  granted >= required
}

can_read_object if {
  input.resource.owner_principal_id == input.subject.principal_id
}

can_read_object if {
  input.resource.visibility == "TENANT"
}

can_read_object if {
  some i
  input.resource.reader_principal_ids[i] == input.subject.principal_id
}

allow if {
  input.action == "document:read"
  same_tenant
  has_action_permission
  classification_allowed
  input.resource.state != "DELETED"
  can_read_object
}

allow if {
  input.action == "document:update"
  same_tenant
  has_action_permission
  classification_allowed
  input.resource.owner_principal_id == input.subject.principal_id
  input.resource.state == "DRAFT"
  input.resource.legal_hold == false
}
```

**Diễn giải:** nếu role/permission không cho action, tenant khác, classification không hợp lệ hoặc state không thỏa, `allow` mặc định `false`. Các nhãn không có trong `levels` không nên được tự hạ xuống `PUBLIC`. Ví dụ không định nghĩa ACL viết, chia sẻ chéo project hoặc nghĩa vụ bảo mật bắt buộc; hệ thống thật cần mở rộng đúng schema và chính sách.

**Giới hạn quan trọng của ví dụ:** `reader_principal_ids` chỉ minh họa object ACL ở quy mô nhỏ; ở sản phẩm thật ACL có thể ở PIP, và principal ID phải đi kèm tenant scope. `visibility="TENANT"` trong ví dụ chỉ cho phép những người **đã có permission đọc trong cùng tenant và đủ clearance**, không biến tài liệu thành public Internet.

### Kết hợp RBAC và ABAC, không chọn một bỏ một

```text
RBAC candidate permission: "document:update"
ABAC resource check: same tenant, state=DRAFT,
                     classification allowed
Object relation: principal owner hoặc có writer ACL
Environment: authentication strength/purpose thỏa policy

Tất cả điều kiện bắt buộc hợp lệ => có thể PERMIT.
```

Role là cách gán permission theo trách nhiệm; resource attribute là điều kiện đánh giá **đúng object và thời điểm**. Không dùng Boolean `hasEditorRole` thay toàn bộ phép kiểm.

## 14. PEP TypeScript: lấy resource thật rồi hỏi quyền

Một controller cập nhật tài liệu nên tải resource trong tenant trước khi đánh giá. Các hàm trong ví dụ là interface minh họa, không phải thư viện có sẵn:

```ts
type DocumentResource = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  projectId: string;
  state: "DRAFT" | "IN_REVIEW" | "APPROVED" | "PUBLISHED";
  classification: "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
  legalHold: boolean;
  version: number;
};

type Decision =
  | { effect: "PERMIT"; obligations?: unknown[] }
  | { effect: "DENY" | "NOT_APPLICABLE" }
  | { effect: "INDETERMINATE"; reason?: string };

async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Chỉ nhận field được chỉnh sửa; không cho client ghi owner/state/label
  // trong action document:update thông thường.
  const fields = validateEditableDocumentFields(req.body);

  const principal = await tenantPrincipals.findActive({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Nạp đúng resource, tránh BOLA/IDOR hoặc đọc nhầm tenant.
  const document: DocumentResource | null =
    await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  let decision: Decision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        principalId: principal.id,
        tenantId,
        permissions: principal.currentPermissions,
        clearance: principal.clearance
      },
      action: "document:update",
      resource: {
        type: "document",
        id: document.id,
        tenantId: document.tenantId,
        ownerPrincipalId: document.ownerPrincipalId,
        projectId: document.projectId,
        classification: document.classification,
        state: document.state,
        legalHold: document.legalHold,
        version: document.version
      },
      context: { requestId: req.id }
    });
    decision = parseAndValidateDecision(raw);
  } catch (error) {
    await audit.recordPdpError({
      tenantId, actorId: actor.id, documentId,
      reason: classifyPolicyFailure(error)
    });
    // Không biến lỗi PDP/PIP thành mặc định Allow.
    throw new ServiceUnavailableError();
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") {
    await audit.recordDeny({
      actorId: actor.id, tenantId, documentId,
      action: "document:update"
    });
    throw new ForbiddenError();
  }

  // Chỉ được tiếp tục nếu obligations bắt buộc có thể được thực thi.
  await obligationEnforcer.ensureSupported(decision.obligations);

  const updated = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: document.version,
    expectedOwnerPrincipalId: document.ownerPrincipalId,
    expectedClassification: document.classification,
    expectedState: "DRAFT",
    requireLegalHoldFalse: true,
    fields
  });
  if (!updated) throw new ConflictError();

  // Audit/obligation bắt buộc cần cơ chế transaction/outbox bền vững.
  await audit.recordUpdate({
    actorId: actor.id,
    tenantPrincipalId: principal.id,
    tenantId, documentId,
    action: "document:update",
    result: "UPDATED"
  });
  return res.status(200).json({ id: updated.id, version: updated.version });
}
```

Ví dụ có chủ đích **đơn giản hóa các cơ chế transaction và obligation** để nhấn mạnh attribute trust boundary. Trong production:

- Có thể cần kiểm tra lại membership, ACL, clearance hoặc policy version trước commit; `expectedVersion` của tài liệu **không đủ** để phát hiện mọi thay đổi quyền nằm ở bảng khác.
- Nếu `audit` là obligation bắt buộc, hãy ghi audit/outbox trong cùng transaction hoặc cơ chế bảo đảm nhất quán phù hợp, không commit rồi mong ghi log luôn thành công.
- Với PDP dùng Boolean `decision` như AuthZEN, adapter phải validate response và ánh xạ sang semantics nội bộ; đoạn mã đang dùng enum giả định để giải thích `PERMIT/DENY/INDETERMINATE`.
- `ownerPrincipalId`, `classification` và `state` phải đến từ repository/PIP tin cậy; không lấy trực tiếp từ `req.body`.

### Vì sao cần kiểm thuộc tính ở hai nơi?

PDP đánh giá policy dựa trên snapshot thuộc tính; repository/transaction bảo vệ **điều kiện dữ liệu khi sử dụng quyết định đó**. Đây không phải chạy hai policy mâu thuẫn mà là chống việc resource đổi giữa hai thời điểm. Nếu policy phức tạp hơn câu SQL có thể biểu diễn, cần cơ chế tái đánh giá an toàn hoặc transaction nhất quán với các nguồn thuộc tính liên quan.

## 15. SQL bảo vệ resource attribute khỏi TOCTOU

Giả sử tài liệu `doc-42` đang có `version=8`, owner Lan, `classification=INTERNAL`, `state=DRAFT`. Trước khi ghi, reviewer có thể chuyển state hoặc admin có thể đổi owner. Một conditional update minh họa:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :document_id
  AND version = :expected_version
  AND owner_principal_id = :expected_owner_id
  AND classification = :expected_classification
  AND state = 'DRAFT'
  AND legal_hold = FALSE
RETURNING id, version;
```

Nếu không có dòng trả về, có thể resource đã đổi version/owner/state/classification, không còn thỏa điều kiện. Server không nên thử lại **bỏ điều kiện** để cập nhật bằng mọi giá. Có thể trả `409 Conflict`/`412 Precondition Failed` theo hợp đồng sau khi áp dụng chính sách ẩn metadata.

**Giới hạn:** câu SQL này chưa kiểm membership hoặc ACL ở nguồn khác. Nếu các nguồn đó có thể thay đổi độc lập, giải pháp phải đáp ứng yêu cầu nhất quán: cùng transaction khi có thể, lock/version fencing, kiểm lại quyền hoặc cơ chế tương đương. Không thể lấy `PERMIT` một lần rồi mặc định đúng mãi.

### Thay đổi resource attribute là một thao tác được phân quyền

Các thay đổi `owner`, `tenant`, `classification`, `visibility`, `legal_hold` hoặc `state` có thể làm **thay đổi quyền truy cập của nhiều người**. Đừng đặt chúng chung với `document:update` nếu chính sách yêu cầu quyền quản trị riêng:

```text
document:update_content
document:transfer_ownership
document:change_classification
document:change_visibility
document:publish
document:place_legal_hold
```

Các tên action là ví dụ. Khi thực hiện, PEP phải đánh giá **thuộc tính trước/sau**, kiểm tra người có quyền thay đổi, validation và audit. Đặc biệt, hạ nhãn bảo mật hoặc chuyển tenant có thể cần quy trình phê duyệt riêng.

## 16. Resource attribute trong list, search, count và export

Với một object, kiểm policy theo `document:read` tương đối trực tiếp. Với **danh sách**, chỉ hỏi “user có permission `document:list` không?” là chưa đủ nếu từng item có owner/classification/visibility khác nhau.

### SQL minh họa filter theo resource attribute

```sql
SELECT d.id, d.title, d.state
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :verified_clearance_rank
  AND (
    d.owner_principal_id = :tenant_principal_id
    OR d.visibility = 'TENANT'
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :tenant_principal_id
        AND a.action = 'document:read'
        AND a.status = 'ACTIVE'
    )
  );
```

**Điều kiện bắt buộc ngoài SQL mẫu:** actor phải có permission nghiệp vụ phù hợp (`document:list`/`document:read` theo thiết kế), là tenant member active, có clearance đã kiểm chứng và mọi chính sách state/project/region khác cũng phải được áp dụng. SQL này chỉ là ví dụ khi catalog classification được lưu bằng `classification_rank` có nguồn đáng tin, **không phải một policy engine thay thế mọi rule**.

### Vì sao lọc ở database có ý nghĩa?

Nếu server tải 10.000 bản ghi rồi trả tổng số `10.000` cho user chỉ được xem 3 bản ghi, chính **count** đã rò thông tin. Tương tự:

- Search facets có thể tiết lộ tag/owner/classification của object ngoài quyền.
- Pagination trên tập chưa lọc có thể gây page rỗng kỳ lạ hoặc lộ số lượng.
- Autocomplete, dashboard aggregation và report có thể làm lộ dữ liệu dù không mở trang chi tiết.
- Export được chạy bởi worker có quyền database rộng vẫn phải giới hạn **hàng, cột và artifact** theo chính sách actor.

Đối với query phức tạp, có thể dùng PDP Resource Search, predicate được policy engine cung cấp hoặc một lớp SQL/filter thống nhất. Dù chọn cách nào, **không tin UI tự ẩn những item trái quyền**.

### Field-level classification

Một tài liệu có nhãn `INTERNAL` nhưng chứa trường `salary` được gắn `CONFIDENTIAL`. Nếu policy yêu cầu theo nhãn trường, việc cấp `document:read` ở mức document có thể cần **redaction** hoặc kiểm riêng `document:read_sensitive_fields`. PEP phải đảm bảo nghĩa vụ lọc trường trước khi trả dữ liệu. Không phát nguyên object JSON rồi mong frontend ẩn thuộc tính nhạy cảm.

## 17. Freshness, cache và thay đổi thuộc tính

Resource attribute có **độ biến động khác nhau**:

| Thuộc tính | Thay đổi thường gặp | Rủi ro của cache |
| --- | --- | --- |
| `tenant_id` | Di chuyển/merge resource (có kiểm soát) | Dùng dữ liệu object từ tenant cũ |
| `owner_principal_id` | Chuyển quyền sở hữu | Cache vẫn cho owner cũ |
| `state` | Mỗi bước workflow | Cho phép sửa tài liệu đã duyệt |
| `classification` | Nâng/hạ mức nhạy cảm | Phát dữ liệu theo nhãn thấp cũ |
| `visibility` | Đổi private/tenant/public | Công khai nhầm object |
| ACL/grants | Share/revoke, expiry | Grant bị thu hồi nhưng cached Permit còn |
| `legal_hold` | Bật/tắt bởi compliance | Xóa tài liệu đang bị giữ |

Một cache kết quả `ALLOW` cần khóa phù hợp với **subject, tenant, action, resource, context liên quan, policy version và attribute versions**. Nhưng không phải mọi phiên bản đều nằm ở một bản ghi: ACL, membership và nhãn bảo mật có thể đổi ở các nguồn khác.

### Nguyên tắc khi attribute stale

1. **Không tái sử dụng `ALLOW` vượt TTL/cam kết revocation** hoặc với tenant/object khác.
2. Có cơ chế invalidation theo event, version/epoch hoặc đánh giá lại cho action nhạy cảm.
3. Nếu PIP/PDP lỗi hoặc thuộc tính quan trọng không thể lấy từ nguồn đáng tin, **fail closed**.
4. Cache `DENY` quá lâu có thể gây từ chối sai sau khi được cấp quyền, nên cũng cần chính sách làm mới.
5. Cache key phải tính đúng định danh resource composite và các ngữ cảnh có ảnh hưởng quyết định; không chỉ `userId:action`.

Một cache quyết định **không tự an toàn** chỉ vì có trường `resource.version` nếu quyền còn phụ thuộc vào bảng membership, ACL hoặc policy mới phát hành. Cần mô hình hóa toàn bộ nguồn ảnh hưởng để đặt TTL/invalidation phù hợp.

## 18. Khi resource attribute nằm trong nhiều hệ thống

Các tổ chức có thể phân tán thông tin:

```text
Document DB      -> owner, state, tenant, version
Classification   -> classification, retention
Permission store -> object ACL, group grants
Project service  -> project membership, data residency
PDP/PIP adapter  -> chuẩn hóa attributes và policy evaluation
```

Khi ghép dữ liệu, xác định:

- **Source of truth** cho từng field; không để server nào cũng được sửa `classification`.
- **Identity và scope:** cùng `documentId` phải được tra trong đúng tenant/project.
- **Thời điểm snapshot:** nếu thuộc tính đến từ các nguồn khác nhau, quyết định có thể dựa trên phiên bản không đồng bộ.
- **Fallback an toàn:** không có PIP classification không có nghĩa resource `PUBLIC`.
- **Schema/version:** thay đổi enum, tên field hoặc semantics phải được rollout cùng policy.
- **Quyền truy vấn PIP:** không dùng service có đặc quyền quá rộng làm oracle cho tenant khác.

### Trường hợp mâu thuẫn

Document DB trả `classification=CONFIDENTIAL`; dịch vụ classification trả `RESTRICTED`. Nếu không có quy tắc nhất quán, PDP có thể cấp quyền theo giá trị thấp hơn.

Giải pháp không nhất thiết luôn là “lấy max”: cần policy xác định nguồn có thẩm quyền, quy trình đồng bộ và các trường hợp cho phép suy diễn. Khi không thể chứng minh kết quả an toàn, **từ chối thao tác nhạy cảm và ghi lỗi dữ liệu** thay vì tự chọn kết quả dễ Permit.

## 19. Audit resource attributes mà không làm lộ dữ liệu

Audit nên giải thích **thuộc tính nào ảnh hưởng tới quyết định**, nhưng không ghi toàn bộ resource vào log.

Ví dụ:

```json
{
  "eventType": "authorization_evaluated",
  "requestId": "req-851",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "attributeVersion": 8,
  "policyVersion": "document-abac-v12",
  "decision": "DENY",
  "reasonCode": "RESOURCE_STATE_NOT_EDITABLE",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Đây là **event nội bộ minh họa**. Cần chính sách lưu và quyền xem audit vì ngay cả resource ID, reason code hay classification cũng có thể nhạy cảm. Không log access token, private key, thông tin cá nhân không cần thiết, nội dung tài liệu hoặc danh sách ACL đầy đủ.

Phân biệt:

- **Decision audit:** PDP đã Permit/Deny hoặc không thể đánh giá.
- **Enforcement audit:** resource có bị đọc/ghi/phát file hay thao tác đã bị chặn.
- **Attribute change audit:** owner, classification, visibility, state hoặc ACL thay đổi bởi ai.
- **Policy change audit:** PAP đã phát hành rule/version nào làm thay đổi ngữ nghĩa evaluation.

Một dòng log nói “DENY” không đủ nếu code vẫn đã cập nhật database trước đó. Kiểm thử và điều tra phải xem side effect thực tế.

## 20. Ma trận kiểm thử Resource attribute

Dữ liệu chuẩn bị:

- Lan có `editor` và clearance `CONFIDENTIAL` trong tenant A, principal `tp-A-17`.
- Minh có `viewer` và clearance `INTERNAL` trong tenant A.
- Tenant B có `doc-B-1`, Lan không có membership ở B.
- `doc-A-1`: owner Lan, `DRAFT`, `INTERNAL`, `PRIVATE`, version 8.
- `doc-A-2`: owner Minh, `DRAFT`, `INTERNAL`, `PRIVATE`, không chia sẻ cho Lan.
- `doc-A-3`: owner Lan, `PUBLISHED`, `INTERNAL`.
- `doc-A-4`: owner Lan, `DRAFT`, `RESTRICTED`.
- Có thể giả lập lỗi PIP/PDP, đổi ACL/state/classification và cache stale.

| Ca kiểm thử | Điều kiện / đầu vào | Kỳ vọng |
| --- | --- | --- |
| Đúng owner và state | Lan update `doc-A-1` | Permit nếu permission và mọi điều kiện còn hợp lệ |
| Sai owner | Lan update `doc-A-2` không có ACL | Deny, không cập nhật |
| Sai state | Lan update `doc-A-3` `PUBLISHED` | Deny, không ghi |
| Sai classification | Lan đọc `doc-A-4` `RESTRICTED` | Deny vì clearance thấp hơn |
| Tenant khác | Lan dùng URL tenant A truy cập `doc-B-1` | Không nạp/phát dữ liệu B |
| Tenant principal B không tồn tại | Lan gọi trực tiếp tenant B | Không được dùng role A |
| Resource ID trùng giữa tenants | Cùng `doc-42` ở A và B | Chỉ chọn object đúng tenant |
| Giả owner trong body | Client gửi `owner_principal_id=Lan` | PDP dùng owner từ DB, không bị lừa |
| Giả state trong body | Client gửi `state=DRAFT` để sửa tài liệu PUBLISHED | Không vượt state machine |
| Giả classification | Client gửi `classification=PUBLIC` | Không hạ nhãn và không Permit trái policy |
| Mass assignment | Body chứa `visibility=PUBLIC` trong update title | Không sửa visibility |
| Đổi owner hợp lệ | Actor có quyền `transfer_ownership` | Thay đổi có kiểm soát, audit và invalidation |
| Unknown classification | Nhãn không có trong schema | Không mặc định PUBLIC |
| Thiếu classification bắt buộc | PIP trả dữ liệu thiếu field | Không tạo Permit |
| Sai kiểu `legal_hold` | PIP trả string `"false"` thay Boolean | Validate reject/fail closed |
| Legal hold bật | Cố xóa tài liệu bị legal hold | Deny dù actor có role admin theo policy |
| ACL đọc riêng | Minh đọc object có grant read active | Permit trong phạm vi và clearance phù hợp |
| ACL hết hạn | Minh đọc object bằng grant expired | Deny |
| ACL bị thu hồi | Cache cũ còn Permit sau revoke | Không dùng Allow stale ngoài cam kết |
| Inherited classification | Project `CONFIDENTIAL` chứa document `INTERNAL` | Dùng nhãn hiệu lực theo quy tắc kế thừa |
| Parent đổi nhãn | Project nâng classification khi child cache cũ | Không cho phép theo nhãn cũ trái cam kết |
| Data owner khác creator | Object đổi owner sau khi tạo | Policy dùng owner hiện hành, không dùng `created_by` sai |
| List metadata | List bao gồm object private ngoài ACL | Không lộ item/count/facet trái quyền |
| Export mixed scope | Batch có tài liệu A và B hoặc nhãn khác nhau | Không phát file chứa object/field trái quyền |
| Field-level classification | Read object nhưng field `personalId` nhạy cảm | Redact hoặc deny field theo policy |
| TOCTOU state | `DRAFT -> IN_REVIEW` sau Permit trước UPDATE | Conditional update từ chối |
| TOCTOU owner | Chuyển owner sau evaluation | Không cập nhật bằng quyết định owner cũ |
| PDP timeout | Không nhận decision hợp lệ | Fail closed, không side effect |
| PIP timeout | Thiếu thuộc tính cần thiết cho policy | Fail closed, không giả default an toàn |
| Attribute conflict | DB và classification service trả nhãn mâu thuẫn | Xử lý theo source-of-truth; không tự hạ nhãn |
| Cross-tenant cache | Cache Permit A cho object có ID giống B | Không dùng lại Permit |
| Role hợp lệ nhưng ACL sai | Editor được update action nhưng object private người khác | Deny |
| Service principal | Worker chạy export không có quyền trên object | Không dùng đặc quyền hệ thống để bypass |
| Audit | Deny/Permit/error và attribute mutation | Log đúng actor/action/object/tenant/version, không lộ secret |

### Kiểm thử bất biến với property-based testing

```text
Invariant 1:
  subject.tenant_id != resource.tenant_id
  => không thực thi protected action.

Invariant 2:
  resource.attribute bắt buộc không đáng tin hoặc không xác định
  => không có PERMIT được giả định.

Invariant 3:
  Resource classification tăng vượt subject clearance
  => quyền đọc không tự tiếp tục bằng cached ALLOW cũ.

Invariant 4:
  Resource state/owner/version thay đổi sau evaluation
  => protected write phải revalidate hoặc abort.

Invariant 5:
  Caller không có action thay đổi classification/owner/visibility
  => không thể thay đổi các thuộc tính này qua mass assignment.

Invariant 6:
  Chỉ có RBAC action permission nhưng object không thuộc scope/ACL
  => DENY.
```

Bộ test nên kiểm **HTTP response, database, job queue, file export, signed URL, audit, attribute store, cache và policy version**. Không chỉ assert endpoint trả `403`: nếu database đã ghi trước khi từ chối, lỗ hổng vẫn tồn tại.

## 21. Những lỗi thiết kế phổ biến

**1. Tin thuộc tính tài nguyên do client cung cấp.** Server hỏi PDP trên `owner`, `state` hoặc `classification` giả mạo rồi cấp quyền sai.

**2. Chỉ kiểm role, bỏ object attribute.** Có role `editor` bị suy là sửa được tài liệu thuộc tenant khác, của user khác hoặc đã publish.

**3. Nhầm tenant trong URL với tenant của object.** Client thay ID hoặc path để đọc object tenant khác.

**4. Dùng `created_by` thay `owner_id`.** Quyền cũ giữ nguyên sau khi chuyển sở hữu, hoặc người tạo được hưởng quyền mà policy không quy định.

**5. Không định nghĩa schema/missing-value behavior.** Nhãn lạ hoặc `state` rỗng bị mặc định thành giá trị dễ Permit nhất.

**6. Hạ classification qua action update thường.** Một người sửa nội dung vô tình có quyền thay độ nhạy cảm hoặc visibility.

**7. Bỏ qua thuộc tính kế thừa.** Project bị nâng mức bảo mật nhưng child giữ nhãn cũ trong cache.

**8. Cache `ALLOW` thiếu tenant, resource và phiên bản thuộc tính.** Quyền của object này áp dụng sai cho object khác.

**9. PDP/PIP lỗi mà mặc định cho phép.** Timeout, body sai hoặc thiếu thuộc tính được xử lý như không có rule cấm.

**10. Toàn bộ data được trả rồi UI tự lọc.** List, search, count, export và field nhạy cảm bị lộ trước khi giao diện ẩn.

**11. Không xử lý TOCTOU.** State/owner thay đổi sau khi PDP Permit nhưng trước commit.

**12. Mâu thuẫn nguồn dữ liệu.** PDP dùng classification khác repository, hoặc dùng snapshot cũ mà không có chiến lược nhất quán.

## 22. Checklist thiết kế Resource attribute

- Đã xác định **resource type/id** và phạm vi duy nhất của ID, đặc biệt theo tenant chưa?
- Có mô tả rõ `tenant_id`, `owner_principal_id`, `classification`, `state`, `visibility`, `legal_hold` và các thuộc tính policy thực sự cần không?
- Mỗi thuộc tính có schema kiểu, enum, giá trị hợp lệ và nguồn có thẩm quyền không?
- Giá trị quan trọng có được lấy từ server/PIP đáng tin, không lấy từ client body/header không?
- Có phân biệt subject attribute, resource attribute, action và environment/context không?
- Permission RBAC có được kết hợp với điều kiện tenant/object/ABAC thay vì chỉ so tên role không?
- Thuộc tính bắt buộc bị thiếu, sai kiểu hoặc PIP lỗi có dẫn tới **không Permit** không?
- Có xác định thứ tự ưu tiên khi DB, PIP hoặc metadata kế thừa mâu thuẫn không?
- Classification/clearance có thứ bậc tường minh, không so sánh string hoặc mặc định nhãn lạ thành PUBLIC không?
- Các thay đổi owner/visibility/classification/state có action/approval/audit riêng khi cần không?
- SQL và cache có ràng buộc đúng tenant, object, source version và không lẫn ACL của người khác không?
- List/search/count/export/download có kiểm resource/field-level permissions tại server không?
- Có bảo vệ TOCTOU khi state, owner, legal hold, membership hoặc ACL thay đổi không?
- Audit có ghi đúng quyết định và kết quả thực thi, nhưng tránh lộ metadata/credential không?
- Kiểm thử đã bao phủ BOLA/IDOR, cross-tenant, mass assignment, stale cache, missing attributes, role hợp lệ nhưng object trái quyền chưa?

## Tổng kết

**Resource attribute** là tập thông tin mô tả **đúng tài nguyên đang được yêu cầu**, như tenant, owner, classification, state, visibility và legal hold. Trong **ABAC**, những thuộc tính ấy được kết hợp với subject, action và context để đánh giá chính sách. Điểm quyết định không chỉ là **có các trường nào**, mà là **ai kiểm soát giá trị, giá trị có đúng object/tenant và còn mới không, thiếu dữ liệu được xử lý thế nào và PEP thực thi ra sao**. Khi sử dụng nguồn thuộc tính đáng tin, kết hợp RBAC với ABAC và ACL, bảo vệ transaction chống TOCTOU, áp dụng deny by default và kiểm thử đến side effect thực tế, hệ thống có thể cấp quyền theo đúng ngữ cảnh mà không mở rộng đặc quyền hoặc để lộ dữ liệu giữa các tenant.
