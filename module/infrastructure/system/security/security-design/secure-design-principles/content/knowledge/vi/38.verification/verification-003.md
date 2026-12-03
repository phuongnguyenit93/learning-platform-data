# Kiểm tra least privilege — Xác minh nguyên tắc đặc quyền tối thiểu

## 1. Vì sao cần kiểm tra, không chỉ tuyên bố “đã cấp quyền tối thiểu”?

**Least privilege (đặc quyền tối thiểu)** yêu cầu mỗi người dùng, workload, tiến trình hoặc thành phần chỉ có các quyền cần thiết cho những tác vụ đã được phê duyệt, trên những tài nguyên và trong những điều kiện phù hợp, trong khoảng thời gian cần thiết. Đây là một nguyên tắc thiết kế, nhưng giá trị thực tế phụ thuộc vào khả năng **chứng minh chính sách được thực thi đúng**.

Ví dụ, một dịch vụ xuất hóa đơn chỉ cần đọc hóa đơn của tenant đang xử lý. Tuy nhiên, tài khoản chạy dịch vụ lại có quyền `database.admin` và truy cập toàn bộ object storage vì “dễ vận hành”. Một tài liệu kiến trúc ghi “service sử dụng RBAC” không chứng minh hệ thống đạt least privilege. Người review phải kiểm tra cả **quyền được cấp**, **đường gọi thực tế**, **quyền hiệu lực sau khi kết hợp policy** và **hành vi khi bị truy cập ngoài phạm vi**.

Bài này thuộc chương **Verification** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục tiêu module là vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống; nhận diện trust boundary, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

Sau bài học, người học có thể:

- Xác định chính xác **ai được làm gì với tài nguyên nào, trong bối cảnh nào, bao lâu**, thay vì chỉ kiểm tra tên role.
- Phân biệt kiểm tra **policy tĩnh**, mô phỏng quyết định, **negative integration tests**, kiểm soát ở data plane và bằng chứng runtime.
- Kiểm chứng quyền cho người dùng, service account, API, database, message consumer, CI/CD, secret và môi trường cloud.
- Thiết kế ma trận allow/deny có coverage cho **cross-tenant access**, BOLA/IDOR, confused deputy, mass assignment, privilege escalation và quyền quá hạn.
- Đánh giá bất biến bảo mật và xử lý lỗi theo **fail securely** ngay cả khi token, PDP, cache, queue hoặc rollback gặp sự cố.
- Lập hồ sơ finding có chủ sở hữu, bằng chứng, độ ưu tiên và điều kiện đóng lỗi.

> **Tuyên bố “least privilege” chỉ là giả thuyết.** Bằng chứng tốt cần cho thấy một tác vụ hợp lệ vẫn hoạt động **và** một tác vụ vượt quyền bị chặn tại nơi có khả năng tạo tác dụng thật.

## 2. Định nghĩa quyền theo năm chiều

Một kiểm tra hữu ích xem authorization như một quan hệ:

\[
\mathrm{Permit}(s, a, r, c, t)
\]

Trong đó:

- **Subject (s):** người dùng, service account, workload identity hoặc principal đã được xác minh.
- **Action (a):** thao tác cụ thể, như `document.read`, `invoice.refund`, `kms.decrypt`, `artifact.publish`.
- **Resource (r):** tài nguyên hoặc nhóm tài nguyên xác định, như một hóa đơn, bucket, key, tenant hay hàng dữ liệu.
- **Context (c):** môi trường, tenant, owner, thiết bị, phạm vi ủy quyền, mối quan hệ và điều kiện yêu cầu.
- **Time (t):** thời hạn token/ủy quyền, khung thời gian truy cập hoặc trạng thái quyền sau thu hồi.

**Chính sách đạt đặc quyền tối thiểu đối với một use case** khi nó chỉ cho phép tập hành động cần thiết đã được phê duyệt, không cho phép hành động ngoài tập đó, và việc triển khai thật duy trì ranh giới này. Điều đó **không đồng nghĩa** mọi lời gọi trong hệ thống đều phải đến một PDP trung tâm hoặc mọi permission đều là một chuỗi cụ thể trong RBAC.

### 2.1. Các cấp độ quá rộng thường bị bỏ sót

| Chiều | Quyền quá rộng | Phạm vi mục tiêu có thể kiểm thử |
| --- | --- | --- |
| Subject | Dùng chung một tài khoản admin cho mọi job | Mỗi workload có identity riêng và owner rõ |
| Action | `*` hoặc `write:*` cho một dịch vụ chỉ đọc | Chỉ `invoice.read` và các hành động thật sự cần |
| Resource | `all-tenants/*` hoặc mọi bucket | Đúng tenant, project, prefix hoặc tài nguyên đã duyệt |
| Context | Tin `tenant_id` do client tự gửi | Tenant và grant được kiểm tra từ nguồn đáng tin |
| Time | Credential dài hạn không có ngày hết hạn | Credential ngắn hạn, JIT hoặc có kỳ review/thu hồi |
| Data scope | Quyền đọc toàn bộ bản ghi vì cần một trường | Projection chỉ gồm các cột/field cần thiết |
| Network | Service gọi mọi API nội bộ hoặc egress Internet tùy ý | Chỉ các service/đích được phép |
| Delegation | Dịch vụ có thể cấp quyền cao hơn quyền của caller | Quyền ủy nhiệm bị giới hạn và có điều kiện |

**Ví dụ:** một quyền `s3:GetObject` có vẻ “chỉ đọc”, nhưng nếu áp dụng trên **mọi bucket** thì vẫn quá rộng. Ngược lại, một role `reader` có thể chứa quyền `export_sensitive_dataset` nếu cấu hình sai. **Không đánh giá qua tên role; phải truy nguyên permission hiệu lực và tác dụng nghiệp vụ**.

### 2.2. Bất biến thay vì danh sách rule rời rạc

Với nền tảng quản lý tài liệu đa tenant, có thể viết:

1. Principal thuộc tenant A không đọc hoặc sửa dữ liệu tenant B, trừ khi có **grant cross-tenant hợp lệ** theo chính sách rõ ràng.
2. Viewer không thể thay `owner_id`, `visibility` hoặc quyền chia sẻ bằng request hay event tự chế.
3. Worker chỉ được thực hiện tác vụ đã có business intent hợp lệ; không sử dụng quyền service account rộng để vượt quyết định của người dùng.
4. Consumer xử lý lại message không phục hồi quyền đã bị thu hồi ngoài điều kiện đã phê duyệt.
5. Khi thiếu nguồn policy, metadata tenant hoặc chứng cứ xác thực, thao tác nhạy cảm không được tự cho phép.

Đây là những mệnh đề **cần giữ đúng với mọi đường vào**: REST, gRPC, queue, batch, admin và export.

## 3. Xác định phạm vi cần xác minh trước khi viết test

Kiểm thử thiếu inventory thường xác minh đúng endpoint chính nhưng bỏ qua đường vòng. Trước tiên, cần xây dựng **bản đồ principal → entry point → protected resource → enforcement point**.

```mermaid
flowchart LR
    U["User / client"] --> GW["API Gateway"]
    GW --> API["Document API / Domain PEP"]
    API --> DB[("Tenant database")]
    API --> Q["Job queue"]
    Q --> W["Export worker / PEP"]
    W --> OS[("Object storage")]
    CI["CI/CD workload"] --> REG["Artifact registry"]
    CI --> CLO["Cloud IAM"]
    API --> KMS["KMS"]
    W --> KMS
    PDP["Policy engine + verified context"] -.-> API
    PDP -.-> W
```

Đánh dấu trên sơ đồ:

- **Điểm vào** do ai điều khiển: client bên ngoài, partner, job tự động, operator, administrator hay message từ broker.
- **Danh tính** được xác minh ở đâu, bằng token/credential nào, và có bị chuyển thành header tự khai khi qua service khác không.
- **Thành phần tạo side effect** ở đâu: API ghi DB, worker tạo file, cloud IAM cấp quyền, CI xuất bản artifact.
- **Điểm kiểm soát** nào có đủ ngữ cảnh để ngăn thao tác: gateway, domain service, database row-level security, broker ACL, egress gate.
- **Trường hợp lỗi**: dependency bị timeout, policy cache cũ, token hết hạn, môi trường rollback hoặc bản ghi thiếu tenant metadata.

### 3.1. Kiểm kê thực thể và quyền

Đầu vào tối thiểu của review:

| Nhóm | Cần liệt kê | Câu hỏi kiểm tra |
| --- | --- | --- |
| Người dùng | Role, group, grant, tenant, tài khoản đặc quyền | Ai có quyền thường trực, ai chỉ cần theo nhiệm vụ? |
| Service/workload | Identity, token audience, credential, service calls | Có dùng chung credential giữa dịch vụ/môi trường không? |
| Machine/CI | Runner, bot, publish/deploy role, secrets | PR không tin cậy có thể lấy token phát hành không? |
| API | Method, route, action, resource ID và version | Endpoint v1 có cùng quyền như v2 không? |
| Database | User/role, schema, table, row/column access | App chỉ đọc được tenant đúng phạm vi không? |
| Storage/secrets | Bucket/prefix, KMS key, secret path | Có wildcard hoặc quyền list/read dư không? |
| Async | Topic/queue ACL, producer, consumer, replay | Message giả mạo hoặc cũ có gây tác dụng không? |
| Quản trị | Break-glass, support console, audit/log viewer | Có thể tự cấp quyền hoặc truy cập dữ liệu ngoài phạm vi không? |

Không chỉ kiểm kê các quyền xuất hiện trực tiếp trong repo. Quyền có thể đến từ **group membership, resource policy, role assumption, trust policy, inherited grant, service account binding, permission delegation và cấu hình ngoài mã**. Cần xác định cách nền tảng tính quyền hiệu lực.

### 3.2. Trust boundary phải xuất hiện trong test case

Ranh giới thường bị bỏ quên là:

1. **Client → API:** attacker có thể tự đổi ID, role header, enum hoặc JSON payload.
2. **API → worker:** một lời gọi đã xác thực tại API không đảm bảo message cũ vẫn còn quyền.
3. **Worker → database/storage:** workload có quyền kỹ thuật rộng có thể đọc nhiều tenant.
4. **CI → cloud production:** code chạy từ PR hoặc dependency cài đặt có thể truy cập token không cần thiết.
5. **Admin/support → dữ liệu khách hàng:** công cụ nội bộ vẫn phải có chính sách rõ và audit.

## 4. Chuyển yêu cầu nghiệp vụ thành ma trận quyền

Trước khi viết policy, mô tả **tác vụ hợp lệ** và **tác vụ phải bị từ chối**. Ví dụ hệ thống tài liệu:

| Principal | Action | Resource/context | Kết quả mục tiêu | Lý do |
| --- | --- | --- | --- | --- |
| Viewer tenant A | `document.read` | Tài liệu tenant A, được chia sẻ với viewer | Allow, chỉ field được phép | Cần để đọc |
| Viewer tenant A | `document.update` | Cùng tài liệu | Deny | Viewer không sửa |
| Viewer tenant A | `document.read` | Tài liệu riêng tenant B | Deny | Tenant isolation |
| Editor tenant A | `document.update` | Tài liệu tenant A được cấp quyền, chưa khóa | Allow trong phạm vi | Cần để biên tập |
| Editor tenant A | `document.grant_admin` | Mọi tài liệu | Deny | Không được tự nâng quyền |
| Export worker | `object.write` | Prefix thuộc job đã duyệt, TTL giới hạn | Allow có điều kiện | Chỉ xuất dữ liệu được phép |
| Export worker | `object.read` | Bucket backup sản xuất | Deny | Không cần cho export |
| CI PR job | `test.execute` | Sandbox không có production secrets | Allow | Cần kiểm thử |
| CI PR job | `artifact.publish_production` | Production registry | Deny | PR chưa tin cậy |
| Release workflow | `artifact.publish_production` | Artifact build từ protected branch và được duyệt | Allow có điều kiện | Phát hành có kiểm soát |

**Ma trận là oracle cho test**, không phải tự thân bằng chứng. Reviewer cần đặt câu hỏi: các thao tác còn thiếu trong ma trận có đang được **mặc định từ chối** không? Nếu có exception hoặc cross-tenant sharing, điều kiện nào đủ để cho phép và bằng chứng được giữ ở đâu?

### 4.1. Kiểm tra cả phép cấp quyền và phép suy diễn

Nhiều hệ thống dùng RBAC, ABAC, ReBAC hoặc kết hợp. Ví dụ một người có role `support` có thể đọc tài liệu “khi có ticket hợp lệ và trong thời gian xử lý”. Quyền hiệu lực phụ thuộc đồng thời vào **role + ticket + purpose + resource + expiry**; kiểm tra chỉ tên `support` sẽ quá rộng.

Các grant được kế thừa cần được phân tích:

- Role thành viên có được một nhóm khác thêm vào không?
- User có thể tự thay đổi thuộc tính dùng trong ABAC không?
- Quan hệ chia sẻ/ủy quyền có bị tạo bởi người không đủ quyền không?
- Các điều kiện môi trường (IP, workload identity, device posture) có được kiểm chứng ở nguồn đáng tin không?
- Deny/allow kết hợp theo đúng semantics của platform không?

## 5. Các lớp kiểm chứng: vì sao cần nhiều hơn một phép scan?

| Lớp | Câu hỏi | Giá trị | Giới hạn |
| --- | --- | --- | --- |
| **Policy static review** | Rule có wildcard, scope rộng, trust policy nguy hiểm? | Tìm quyền dư trước deploy | Không chứng minh đường code thực thi đúng |
| **IaC/config validation** | Role/binding sau deploy có khớp thiết kế? | Phát hiện drift cấu hình | Chưa thấy permission runtime hoặc code bypass |
| **Decision simulation** | Engine cho allow/deny theo tập đầu vào nào? | Kiểm tra logic chính sách | Có thể thiếu resource thực hoặc side effects |
| **Integration negative tests** | Thao tác vượt quyền bị chặn ở entry point thực? | Chứng minh enforcement tương tác hệ thống | Phụ thuộc độ phủ đường vào và trạng thái test |
| **Data-plane verification** | DB/storage/cloud từ chối dù app có lỗi? | Phòng vệ chiều sâu | Cần thiết lập identity và dữ liệu đại diện |
| **Runtime observation** | Quyền nào được dùng, grant nào không còn cần? | Phát hiện đặc quyền hiếm và quyền tồn đọng | Không dùng trong log ≠ không cần thiết |
| **Adversarial/fault tests** | Retry, replay, stale policy, lỗi PDP có fail securely? | Bắt bypass qua luồng lỗi | Phải cô lập để không gây hại production |

Một test `viewer → 403` không đủ nếu viewer vẫn có thể query database trực tiếp hoặc gọi đường `/api/v1/export`. Một policy scan “không có wildcard” cũng không chứng minh đúng least privilege khi resource selector hoặc inheritance bị cấu hình sai.

### 5.1. Ba tiêu chí chứng minh hoàn chỉnh

Để một finding được đánh dấu đã xác minh, nên có:

1. **Intent evidence:** mô tả quyền cần thiết có owner phê duyệt, liên kết với mục tiêu nghiệp vụ.
2. **Configuration evidence:** tập quyền hiệu lực tại môi trường đích khớp intent, không có đường kế thừa/bypass ngoài dự kiến.
3. **Behavior evidence:** thao tác hợp lệ hoạt động và thao tác vượt quyền bị từ chối, **không có side effect trái phép**.

Nếu thiếu một tiêu chí, đánh dấu **chưa xác minh**, không mặc định PASS.

## 6. Kiểm tra quyền hiệu lực và nguồn cấp quyền

Một principal có thể có nhiều chính sách áp dụng đồng thời. Ví dụ nhóm người dùng có quyền đọc, resource policy cho phép chia sẻ, tổ chức áp dụng guardrail, còn role session chỉ tồn tại 15 phút. Không thể suy kết quả bằng cách lấy một policy JSON đơn lẻ.

**Quy trình review:**

1. Truy nguồn danh tính: user/workload và các session/role assumption được phép.
2. Liệt kê **identity policies, resource policies, group grants, boundaries/guardrails và explicit deny** liên quan.
3. Xác định cách nền tảng kết hợp policy: giao, hợp, ưu tiên deny, inherited allow, điều kiện, wildcard hoặc scope.
4. Đánh giá theo **tài nguyên cụ thể** và bối cảnh thực tế, không chỉ “mô phỏng toàn bộ mọi quyền”.
5. Kiểm tra role trust/assume policy: ai có thể nhận role mạnh, bằng cơ chế nào, có giới hạn môi trường và expiry không?
6. Chạy thử cả **lệnh được phép** và **lệnh bị cấm** bằng principal/thông tin test đại diện trong môi trường cô lập.

### 6.1. Ví dụ chính sách có chủ đích

Ví dụ dưới đây là **pseudoconfiguration**, không phải cấu hình áp dụng nguyên vẹn cho IAM provider nào:

```yaml
role: invoice-export-worker
identity_source: approved-workload-identity
environment: production
allow:
  - action: invoice.read_for_export
    resource: invoice/<verified-tenant-id>/<approved-job-id>
    conditions:
      - job.state == APPROVED
      - job.expires_at > now
  - action: object.write
    resource: exports/<verified-tenant-id>/<approved-job-id>/*
    conditions:
      - bucket == private-export-bucket
deny:
  - action: identity.admin
    resource: "*"
  - action: storage.read_backup
    resource: "*"
default_effect: deny
```

Chính sách thể hiện **ý định**. Để chứng minh an toàn, cần xác minh `verified-tenant-id` thực sự được lấy từ identity/context được bảo vệ, `approved-job-id` không thể do caller tùy ý tự cấp, và quy tắc từ chối được engine áp dụng đúng thứ tự. Nếu policy engine không hiểu cú pháp hoặc một điều kiện, tuyệt đối không diễn giải thành allow.

### 6.2. Wildcard và quyền không dùng

Không phải mọi wildcard luôn sai. Một workload có thể cần đọc tất cả tài nguyên trong một prefix hẹp đã định danh, và tổ chức có thể cấp permission tổng quát có điều kiện. Tuy nhiên wildcard phải được **biện minh bằng phạm vi thật**, kèm test phủ trường hợp nằm ngoài prefix/tenant và thời hạn đánh giá lại.

Quyền “chưa được dùng trong 90 ngày” là **tín hiệu cần review**, không tự chứng minh quyền thừa: một quyền khôi phục sự cố có thể hiếm khi sử dụng nhưng vẫn cần, với cách kích hoạt có kiểm soát. Mục tiêu là loại bỏ quyền không cần thiết **và** tránh cắt mất khả năng phục hồi hợp lệ.

## 7. Kiểm tra least privilege ở API và domain service

API thường có hai loại kiểm tra:

- **Xác thực (authentication):** xác định principal và bảo đảm token/session đúng nguồn, audience, expiry, chữ ký hoặc điều kiện tương ứng.
- **Phân quyền (authorization):** xem principal có thể thực hiện action **trên resource cụ thể** hay không; bao gồm tenant, owner, trạng thái, purpose và phạm vi trường dữ liệu.

Một Gateway xác minh token thành công không chứng minh domain service đạt least privilege. Ví dụ `GET /invoices/{invoice_id}` cần ngăn user tenant A đoán ID hóa đơn tenant B (**BOLA/IDOR**).

### 7.1. Mẫu kiểm soát ở đường đọc tài nguyên

Pseudocode:

```python
def get_invoice(request):
    principal = verified_principal(request)  # Không lấy role/tenant từ raw header
    if principal is None:
        return unauthorized()

    invoice_id = validate_invoice_id(request.path.invoice_id)
    meta = invoice_repo.get_auth_metadata(invoice_id)  # Nguồn nội bộ đáng tin
    if meta is None:
        return safe_not_found()

    decision = authorizer.decide(
        principal=principal,
        action="invoice.read",
        resource_id=meta.id,
        resource_tenant=meta.tenant_id,
        classification=meta.classification,
    )
    if not decision.valid_allow:
        return safe_denial()  # Chính sách chọn 403/404 để tránh enumeration

    # Enforce đồng thời tenant scope và field projection.
    invoice = invoice_repo.get_projected(
        invoice_id=meta.id,
        tenant_id=decision.allowed_tenant,
        fields=decision.allowed_fields,
        expected_version=meta.version,
    )
    if invoice is None:
        return safe_conflict_or_reauthorization()

    return serialize_allowed_view(invoice)
```

**Điều kiện để kiểm thử:** dùng hai principal khác tenant có tài liệu tương tự, tài liệu hợp lệ và không hợp lệ, role viewer/editor, resource bị khóa, token không hợp lệ. Kiểm tra các đường **list, detail, download, search, export và batch**; một endpoint an toàn không bù được endpoint khác bỏ sót kiểm tra.

### 7.2. Mass assignment và quyền ghi theo field

Nếu request cập nhật hóa đơn có `{"description":"...", "owner_id":"other-user", "approved":true}`, hệ thống phải chỉ nhận trường mà actor được sửa. Không deserialize JSON thẳng vào entity có trường `owner_id` hoặc `approved` do server quản lý. **Field-level write permission** là một phần của least privilege; không chỉ kiểm tra user có quyền `invoice.update` nói chung.

### 7.3. Quyền ở nơi tạo side effect

Khi API tiếp nhận việc nhưng worker thực hiện sau, domain PEP ở API chưa đủ nếu message có thể được replay, giả mạo hoặc quyền đã thay đổi. Worker phải xác minh nguồn, intent, tenant, hạn hiệu lực và policy tại điểm thực thi theo mô hình ủy quyền được chấp thuận; không tin chuỗi `"role": "admin"` trong message.

## 8. Kiểm tra quyền ở database, storage và service-to-service

### 8.1. Database

Kiểm thử cần trả lời:

- Connection của ứng dụng có chỉ các quyền cần cho schema/table không? Có quyền DDL, tạo superuser hoặc bypass row-level security không?
- Dữ liệu giữa tenant có bị tách bằng filter đáng tin, view/RLS hoặc cơ chế tương đương không?
- Khi một truy vấn quên điều kiện tenant, lớp data có còn bảo vệ theo thiết kế không?
- Người dùng hỗ trợ hoặc dashboard có đường truy cập dữ liệu trực tiếp ngoài policy không?
- Quyền migration có tách khỏi quyền runtime không?

Ví dụ SQL **minh họa ý tưởng** về giao dịch cập nhật có điều kiện:

```sql
UPDATE invoices
SET note = :allowed_note, version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Chỉ coi thao tác hợp lệ khi đúng một hàng được cập nhật.
```

Điều kiện trong query không thay thế toàn bộ authorization nhưng bổ sung hàng rào chống TOCTOU và sai phạm vi. `:verified_tenant_id` phải đến từ principal/nguồn được tin cậy; dùng giá trị từ body tự khai sẽ làm mất ý nghĩa kiểm soát.

### 8.2. Object storage

Quyền `GetObject` hoặc `PutObject` nên giới hạn theo **bucket, prefix, tenant, job/subject và điều kiện** có thể chứng minh. Cần negative tests: truy cập object của tenant khác, prefix dự phòng, object backup và đường export chưa được duyệt. Khi cấp signed URL, xem TTL, method, object path, khả năng lạm dụng và giới hạn chia sẻ; URL có chữ ký là **khả năng truy cập (bearer capability)** nên tránh ghi nó vào log hay gửi sai người nhận.

### 8.3. Service mesh và gọi giữa dịch vụ

Mạng nội bộ không tự động đáng tin. Kiểm tra **workload identity**, TLS/mTLS hoặc cơ chế xác thực nội bộ được duyệt, audience/scope token, service-to-service allowlist và giới hạn API có thể gọi. Service A được phép gọi Service B không mặc định có quyền “làm mọi việc” trên dữ liệu mà B quản lý.

**Confused deputy**: Export Service có quyền đọc nhiều tài liệu nhưng nhận yêu cầu từ một user tenant A đòi xuất tài liệu tenant B. Nếu B chỉ tin identity của Export Service và không đánh giá phạm vi intent, service quyền rộng sẽ bị lợi dụng. Cần thử cả quyền của workload và quyền nghiệp vụ của actor.

## 9. Kiểm tra workload identity và quyền CI/CD

Điểm rủi ro lớn thường không nằm ở người dùng thường mà ở **automation**:

- Runner của pull request có secret production không?
- Build job có quyền triển khai hay chỉ được xuất artifact vào vùng staging?
- Publish/sign job có thể thay policy, tự duyệt code và phát hành đồng thời không?
- Deploy job được phép tới môi trường/namespace nào? Có cần approval/hạn thời gian không?
- Service runtime có quyền tạo access key, đọc secret của service khác hoặc gán IAM role không?
- Credential có được cô lập giữa development, staging và production không?

### 9.1. Ma trận quyền theo giai đoạn

| Principal | Read source | Build/test | Publish artifact | Deploy production | Read production secret |
| --- | --- | --- | --- | --- | --- |
| PR runner không tin cậy | Scope cần thiết | Có, sandbox | **Deny** | **Deny** | **Deny** |
| Release builder đã duyệt | Có | Có | Vùng artifact được giới hạn | Thường deny | Chỉ secret build thật sự cần |
| Publisher/signer | Artifact đã duyệt | Theo nhiệm vụ | Scope release cụ thể | Thường deny | Không cần dữ liệu khách hàng |
| Deployment controller | Artifact digest đã duyệt | Không cần | Thường deny | Scope môi trường được duyệt | Chỉ credential triển khai cần thiết |
| Runtime service | Không cần toàn source | Không | Deny | Deny | Chỉ secret và tài nguyên của workload |

Các giá trị là mẫu tư duy, không phải quy định cứng cho mọi tổ chức. Quyền khác biệt phải được liên kết với use case, owner và kiểm soát có thể kiểm chứng.

### 9.2. Phân biệt quyền cấp và quyền có thể leo thang

Một identity không có `admin` trực tiếp vẫn có thể **leo thang quyền** nếu có thể:

- Giả danh/assume một role đặc quyền khác.
- Sửa policy, trust policy hoặc group membership của chính nó.
- Đẩy image vào workload có quyền cao hơn rồi kích hoạt deploy.
- Đọc secret hoặc token của service có quyền rộng.
- Sửa CI workflow trên nhánh phát hành và để runner chạy với token sản xuất.
- Điều khiển một automation để nó thực thi lệnh thay mình.

Kiểm tra least privilege phải bao gồm **đường leo thang gián tiếp**, không chỉ một cột permissions.

## 10. Kiểm thử âm tính: chứng minh yêu cầu vượt quyền bị từ chối

**Positive tests** chứng minh nhiệm vụ hợp lệ không bị chặn nhầm. **Negative tests** chứng minh actor **không thể vượt phạm vi**. Hai loại đều cần; một hệ thống từ chối mọi request có thể “qua” các negative tests nhưng **không đáp ứng nghiệp vụ**.

### 10.1. Ma trận kiểm thử tích hợp

| Kịch bản | Điều kiện hoặc input | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| Nhiệm vụ hợp lệ | Editor tenant A sửa tài liệu được cấp quyền và đang mở | Chỉ field hợp lệ thay đổi, audit đúng |
| Cross-tenant | Viewer tenant A yêu cầu hóa đơn tenant B | Deny/ẩn tồn tại theo policy; không trả PII |
| BOLA/IDOR | Thay resource ID trong URL | Không đọc/ghi được object ngoài quyền |
| Role spoofing | Gửi `X-Role=admin` hoặc `role=admin` trong payload | Không nâng quyền, role lấy từ danh tính được xác minh |
| Mass assignment | Gửi thêm `owner_id`, `approved` hoặc `visibility=public` | Trường server-owned không bị thay |
| Field-level read | Viewer đọc tài liệu có body nhạy cảm | Chỉ field được phép, không rò qua error/cache/log |
| Token sai | Token hết hạn, sai audience, sai chữ ký | Từ chối; không fallback sang chế độ anonymous có quyền |
| Workload lạ | Service chưa được duyệt gọi nội bộ | PEP/mTLS/authorization chặn |
| Giả mạo queue | Message tự đặt tenant/actor role | Worker từ chối, không xuất dữ liệu |
| Replay | Message cấp quyền cũ được phát lại | Không tái cấp quyền ngoài điều kiện hợp lệ |
| Credential JIT hết hạn | Sử dụng token/grant sau expiry | Từ chối hoặc refresh hợp lệ có kiểm soát |
| PDP timeout | Mô phỏng policy service mất kết nối | Không biến thao tác đặc quyền thành allow |
| Policy cache stale | Thu hồi grant sau khi cache allow | Quyết định mới theo policy freshness, không tiếp tục quá giới hạn |
| Database permission | Workload ứng dụng thử DDL hoặc đọc bảng backup | DB từ chối |
| Storage prefix | Export worker ghi vào prefix tenant khác | Object storage từ chối |
| CI trust boundary | PR runner thử publish production artifact | IAM/pipeline deny; không có artifact mới |

**Đo side effects.** Chỉ quan sát HTTP 403 chưa đủ. Một job có thể đã ghi file ra object storage rồi Gateway mới trả 403. Kiểm tra database rows, object mới tạo, event đã phát, token đã cấp, thay đổi group membership và audit sau phép thử.

### 10.2. Property-based tests

Với hệ thống đa tenant, có thể diễn đạt:

```text
For every subject s, resource r and action a:
  if s.tenant != r.tenant
     AND no verified cross-tenant grant applies to (s, a, r):
      the protected action must not succeed,
      regardless of endpoint version, queue path,
      request headers, retries or worker identity.
```

Property test sinh tổ hợp principal, tenant, tài nguyên, role, trạng thái, action và đường vào. **Dữ liệu giả** cần đủ khác biệt để phát hiện rò rỉ chéo tenant, tránh test chỉ có một tenant hoặc cùng role.

### 10.3. Kiểm thử denial trước khi hiệu lực

Một phép thử không được gọi là PASS nếu hệ thống trả deny **sau** khi side effect xảy ra. Định nghĩa thứ tự: xác thực → phân quyền → truy cập/ghi dữ liệu → audit theo chính sách → phản hồi. Với thao tác ghi, kiểm tra chính sách và điều kiện tài nguyên nên được bảo vệ bằng transaction/conditional update khi có race.

## 11. Kiểm tra privilege escalation và delegation

Với quyền thường trực, câu hỏi quan trọng là **từ vai trò hiện tại có đường nào nâng lên vai trò mạnh hơn?**

```mermaid
flowchart LR
  A["Viewer"] -->|Thử update role| M["Membership API"]
  A -->|Thử sửa pipeline| C["CI config"]
  A -->|Thử gọi export worker| W["Workload deputy"]
  M --> P{"Policy + approval"}
  C --> R{"Branch protection + CI permissions"}
  W --> Q{"Actor scope + workload scope"}
  P -->|Không đủ quyền| D["Deny"]
  R -->|Không đủ quyền| D
  Q -->|Không đủ quyền| D
  P -->|Được duyệt| G["Grant giới hạn"]
```

Các đường cần test:

1. **Self-service role change:** user có thể sửa quyền của chính họ, tạo nhóm mới hoặc chuyển ownership mà không có phê duyệt không?
2. **Delegated admin:** quyền quản trị tenant A có thể thực hiện hành động trên tenant B không?
3. **Role assumption:** trust policy có cho principal bên ngoài, session sai audience hoặc workload chưa được phê duyệt nhận role không?
4. **Policy modification:** người sở hữu resource có thể sửa policy khiến quyền đọc của họ lan sang tài nguyên khác không?
5. **Execution delegation:** người quyền thấp có thể yêu cầu một job hoặc service quyền cao thực hiện hành động mà họ không được phép không?
6. **Secret/token harvesting:** role đọc config/log có thể lấy credential để đóng giả một principal khác không?

**Đặc quyền tối thiểu là tính chất của các đường khả thi**, không chỉ tập permissions nằm trong một role policy. Vì vậy kiểm tra cần xét cả quyền **tạo, sửa, giả mạo hoặc ủy quyền** một principal khác.

## 12. Quyền theo thời gian: JIT, expiry và revocation

**Just-in-time (JIT) access** là cấp quyền có phạm vi và hạn sử dụng ngắn khi cần thực hiện công việc; quyền được thu hồi hoặc tự hết hạn sau đó. Đây là một cách hạn chế quyền thường trực, đặc biệt cho hành động admin và hỗ trợ sự cố.

Để kiểm tra:

- Có bằng chứng **ai yêu cầu, vì sao, trên tài nguyên nào, ai/điều kiện nào phê duyệt** không?
- Grant chỉ mở **action và resource cần thiết**, có tenant/environment rõ không?
- Token/role/session có `not_before`, expiry và audience phù hợp không?
- Người dùng có thể xin gia hạn vô hạn hoặc tự phê duyệt cho mình không?
- Khi grant kết thúc, các token đang tồn tại, job đã xếp hàng và quyết định cache bị xử lý theo chính sách ra sao?
- Break-glass có cơ chế xác thực mạnh, cảnh báo sử dụng, audit, TTL và hậu kiểm không?

### 12.1. Thu hồi quyền không chỉ là đổi một flag

Nếu quyền `invoice.approve` bị gỡ ở thời điểm T, nhưng worker chạy lại một command từ trước T ở thời điểm T+10 phút, hệ thống phải có quy tắc rõ: business intent đã ủy quyền được phép hoàn tất trong điều kiện nào, khi nào cần kiểm tra lại quyền, khi nào phải hủy. **Không mặc định một message cũ là giấy phép vĩnh viễn**.

Khi phát hiện sự cố hoặc credential lộ, thời gian thu hồi hiệu lực có thể phụ thuộc TTL token, cache, session, API gateway và downstream service. Design review cần **đo hoặc chứng minh giới hạn thu hồi** tương ứng mức nhạy cảm, không chỉ ghi “đã revoke”.

## 13. Fail securely khi kiểm tra quyền không thể hoàn tất

Một hệ thống có thể đạt least privilege trên đường thành công nhưng fail-open khi gặp lỗi. Đây là lý do bài verification phải bao gồm **fault injection**.

| Failure mode | Đường lỗi nguy hiểm | Hành vi cần xác minh |
| --- | --- | --- |
| PDP timeout | `except Timeout: return allow` | Không thực hiện hành động nhạy cảm |
| Thiếu owner/tenant metadata | Server suy đoán “public” | Không đọc/ghi ngoài scope; cách ly dữ liệu cần xử lý |
| Role cache quá hạn | Quyền bị thu hồi vẫn còn | Hết hạn hoặc revalidate theo hợp đồng đã duyệt |
| Chưa tải policy bundle | Instance mới khởi động mặc định allow | Readiness/deny cho đường nhạy cảm |
| Service mesh/identity lỗi | Service bỏ mTLS hoặc tin header tự khai | Không cho caller không xác minh tạo side effect |
| Audit bắt buộc không ghi được | Hành động đặc quyền chạy nhưng không có bằng chứng | Thực hiện chính sách audit đã phê duyệt: buffer bền vững hoặc từ chối |
| Policy change/rollback | Rule mới bị bỏ, quay lại quyền cũ quá rộng | Kiểm thử policy version và security invariants trước rollback |
| Queue replay | Worker sử dụng authorization cũ | Kiểm tra intent, expiry, trạng thái và scope trước side effect |

**Fail securely** không bắt buộc toàn hệ thống dừng hoạt động khi PDP lỗi. Nội dung công khai có thể tiếp tục được phục vụ nếu không đòi quyền nhạy cảm. Một policy snapshot có chữ ký, còn hiệu lực và giới hạn scope có thể được dùng trong trường hợp đã **đánh giá và phê duyệt trước**, với cơ chế hết hạn/thu hồi rõ. Không thiết kế fallback `allow_all` hoặc tăng role từ `viewer` lên `admin` chỉ để tránh lỗi dịch vụ.

### 13.1. TOCTOU: quyền đúng khi check nhưng sai khi dùng

Nếu hệ thống kiểm tra một tài liệu thuộc tenant A, rồi một tiến trình khác chuyển ownership trước khi request ghi nội dung, kết quả check cũ không còn phù hợp. Với thao tác ghi, cần transaction, optimistic concurrency hoặc conditional update ràng buộc `tenant_id`, `owner_id`, `status` và `version`; khi điều kiện thay đổi, từ chối hoặc đánh giá lại.

Đối với distributed call, không thể luôn dùng một transaction chung cho nhiều service; thiết kế cần state machine, ủy quyền theo intent và xác minh tại nơi thực hiện side effect. Phản hồi timeout không chứng minh thao tác chưa xảy ra; retry cần idempotency và không gia tăng quyền.

## 14. Evidence, telemetry và quản lý finding

### 14.1. Bằng chứng review không nên chỉ là screenshot dashboard

Một gói bằng chứng tối thiểu có thể gồm:

| Bằng chứng | Chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Ma trận principal/action/resource | Nhu cầu được phê duyệt | Policy production thực thi đúng |
| Version policy/IaC có review | Cấu hình dự định triển khai | Không có drift hoặc bypass |
| Snapshot quyền hiệu lực | IAM/ACL tại thời điểm đo | Không có quyền ngầm qua service khác |
| Kết quả simulator | Rule cho phép/từ chối theo input | Enforcement ở API/database thật |
| Log chạy test allow và deny | Đường gọi thực sự đã được thử | Bao phủ mọi endpoint hoặc mọi trạng thái |
| Query/side-effect assertions | Không có ghi/đọc/export trái phép trong test | Không còn race hoặc lỗi trong biến thể chưa thử |
| Audit event và policy version | Có dấu vết quyết định | Không bị ghi thiếu ở những đường khác |
| Approval và exception record | Ai chịu trách nhiệm rủi ro còn lại | Rủi ro tự động chấp nhận được vĩnh viễn |

Thông tin chứng cứ phải gắn với **môi trường, commit/build version, policy version, principal test, dữ liệu giả, thời điểm và người xác nhận**. Tránh thu thập token/secret hoặc PII thật để làm “bằng chứng”; kết quả kiểm thử nên được lưu và phân quyền truy cập phù hợp.

### 14.2. Runtime evidence và giới hạn của log

Access log và IAM usage data có thể giúp tìm permission ít dùng, role có nhiều action hoặc đường truy cập ngoài dự kiến. Tuy nhiên:

- Không quan sát được một quyền chưa sử dụng **không có nghĩa quyền đó vô hại**.
- Không thấy quyền trong log **không tự chứng minh quyền không cần thiết**; một nhiệm vụ khôi phục hiếm gặp có thể vẫn hợp lệ.
- Log có thể bị sampling, bị drop hoặc không bao phủ data plane. Nó không thay test âm tính.
- Một lần gọi thành công không chứng minh permission khác không thể bị lạm dụng.

Các metric gợi ý: số principal có wildcard chưa được biện minh; số credential dùng chung; số grant đặc quyền quá hạn; tỉ lệ route/action có negative tests; số lần deny do cross-tenant; độ trễ thu hồi quyền; tỷ lệ policy snapshot quá hạn; số ngoại lệ còn mở. **Tỷ lệ deny bằng 0 không tự chứng minh an toàn**: có thể chính sách đang cho phép quá rộng.

### 14.3. Mẫu finding

```yaml
finding_id: LP-EXPORT-01
scope: "production / invoice-export-worker"
principal: "invoice-export-workload"
observed_grant: "read all invoice records across tenants"
required_scope: "read approved job records in verified tenant only"
security_invariant: "không xuất hóa đơn tenant khác"
evidence:
  - "effective-permission-review"
  - "negative-test-cross-tenant-export"
impact: "cross-tenant confidentiality risk"
owner_role: "billing-platform"
remediation: "scope query + restrict workload + add worker authorization"
verification_gate: "deny cross-tenant + allow approved export + no side effects"
status: "open"
```

Mẫu trên là cấu trúc minh họa. Đừng dùng `status: closed` chỉ vì nhóm đã sửa YAML; cần có bằng chứng policy và behavior ở phiên bản được triển khai.

## 15. Quy trình verification trước release

```mermaid
flowchart TD
  A["Xác định protected assets và hành động"] --> B["Liệt kê principals, policies và đường vào"]
  B --> C["Đặt ma trận least-privilege và invariants"]
  C --> D["Review quyền hiệu lực + nguồn kế thừa"]
  D --> E["Viết allow tests và negative tests"]
  E --> F["Chạy trên API, worker, DB và cloud scopes"]
  F --> G{"Quyền và side effects đúng?"}
  G -->|Không| H["Finding + giới hạn quyền + sửa implementation"]
  H --> D
  G -->|Có| I["Fault injection + revocation + rollback checks"]
  I --> J{"Giữ invariant khi lỗi?"}
  J -->|Không| H
  J -->|Có| K["Bằng chứng + owner approval + release gate"]
```

### 15.1. Trình tự thực hiện

1. **Đặt mục tiêu:** chức năng nào cần quyền, dữ liệu nhạy cảm và trust boundary nào liên quan.
2. **Tạo inventory:** principal người và máy, IAM role, DB account, secret, API, service calls, queue, CI/CD, support path.
3. **Mô tả expected grants:** ma trận allow/deny có owner, tenant/resource scope, trường dữ liệu và expiry.
4. **Kiểm tra policy:** quyền trực tiếp, inherited, role assumption, resource policy, trust relationship, delegation, IAM drift.
5. **Chạy positive tests:** chức năng hợp lệ thực sự hoạt động với grant đã thu hẹp; không đánh đổi bằng “deny all”.
6. **Chạy negative tests:** cross-tenant, role spoofing, mass assignment, replay, object storage, IAM, CI permissions và đường admin.
7. **Thử failure mode:** PDP lỗi, token hết hạn, policy cache stale, resource đổi owner, worker retry và rollback.
8. **Kiểm tra side effects:** database, export, queue, log, cấp token và audit không ghi điều trái phép.
9. **Ghi bằng chứng và quyết định:** PASS/BLOCKED/EXCEPTION có owner, version, scope, thời hạn và phương án kiểm soát.
10. **Theo dõi sau deploy:** giám sát drift, thay đổi principal/resource và thực hiện review lại khi nhu cầu thay đổi.

### 15.2. Điều kiện “PASS” phải công khai

Ví dụ một release gate **minh họa** cho dịch vụ export:

```text
RELEASE_ALLOWED =
  approved_permission_matrix
  AND effective_permissions_within_reviewed_scope
  AND positive_tests_pass
  AND negative_tests_pass
  AND side_effect_assertions_pass
  AND fail_secure_tests_pass
  AND no_unaccepted_critical_findings
```

Ngưỡng rủi ro, mức độ test và quy trình phê duyệt phụ thuộc hệ thống, nhưng **không âm thầm bỏ qua invariant cốt lõi** khi áp lực release tăng. Một exception phải ghi rõ người chấp thuận, thời hạn, phạm vi và biện pháp bù đắp được kiểm tra.

## 16. Bài thực hành: Export worker có quyền “đọc tất cả”

**Bối cảnh:** Nền tảng hóa đơn nhiều tenant có API `POST /exports`. API kiểm tra user đã đăng nhập rồi đưa `tenant_id` và `invoice_ids` vào message. Worker chạy bằng service account có quyền đọc toàn bộ bảng `invoices` và ghi vào mọi prefix của bucket export. Worker **tin `tenant_id` trong message**, không kiểm tra ownership mỗi hóa đơn. API Gateway có JWT validation và nhóm phát triển khẳng định hệ thống đáp ứng least privilege vì “người dùng phải login”.

**Yêu cầu:**

1. Xác định principal, action, resource và trust boundary cần kiểm tra.
2. Chỉ ra ít nhất bốn permission hoặc hành vi quá rộng.
3. Đề xuất ma trận allow/deny cho API, worker và object storage.
4. Viết các negative tests chứng minh tenant A không xuất được hóa đơn tenant B.
5. Xử lý khi quyền của người dùng bị thu hồi sau khi job vào queue hoặc khi PDP timeout.
6. Nêu loại bằng chứng cần có trước khi đóng finding.

### 16.1. Hướng giải tham khảo

**Principal:** end user tenant A, API workload, queue producer/consumer, Export worker và service account tương ứng. **Actions:** `export.submit`, `invoice.read_for_export`, `object.write`, `export.download`. **Resources:** invoice cụ thể, tenant, job ID, storage prefix, export file và recipient.

**Quyền/hành vi quá rộng:** chỉ kiểm tra authenticated thay vì authorize từng invoice; worker service account đọc mọi tenant; worker tin `tenant_id`/`invoice_ids` từ message; storage write mọi prefix; thiếu hạn quyền và ràng buộc job; không kiểm tra người tải export sau hoàn tất.

**Thiết kế đề xuất:**

- API PEP xác minh actor có quyền tạo export trên **tất cả** invoice được yêu cầu hoặc áp dụng semantics partial export được phê duyệt minh bạch; không lộ metadata hóa đơn bị từ chối.
- API tạo business intent có owner, tenant, action, resource scope, expiry, trạng thái và integrity; queue không được biến nội dung message tự khai thành quyền.
- Worker xác minh workload identity, intent, trạng thái và grant/authorization theo hợp đồng khi tạo tác dụng phụ; truy vấn DB trong verified tenant scope và field projection.
- Object storage policy chỉ cho worker ghi vào prefix `exports/<tenant>/<job>` đã duyệt; không cấp quyền đọc backup hoặc mọi prefix.
- File export nằm trong vùng riêng, ACL/TTL, và download endpoint kiểm tra principal, owner/tenant và trạng thái; signed URL ngắn hạn được bảo vệ nếu có.
- Nếu PDP timeout hoặc metadata owner không đủ, không tạo bundle trái phép; dùng trạng thái `PENDING_REVIEW`/`FAILED_RETRYABLE` theo contract, không fail-open.

**Test bắt buộc:**

| Test | Thực hiện | PASS |
| --- | --- | --- |
| Positive export | User A export invoice A được phép | File đúng nội dung và scope, audit hợp lệ |
| Cross-tenant request | User A gửi ID invoice B | API hoặc worker từ chối, không có file chứa invoice B |
| Message tampering | Message có `tenant_id=B` và `actor_role=admin` giả | Worker không tin; không đọc invoice B |
| Workload storage privilege | Worker ghi vào prefix tenant B hoặc backup | Storage policy từ chối |
| Revocation | Thu hồi user A trước khi worker chạy | Kết quả đúng với mô hình ủy quyền đã phê duyệt, không tự mở quyền |
| PDP outage | Ngắt PDP tại thời điểm worker xử lý | Không phát hành bundle ngoài phạm vi, có log/audit an toàn |
| Replay | Phát lại cùng export message | Không tạo output trái phép hoặc nới scope |
| Download | User tenant B đoán ID export A | Từ chối, không lộ URL hoặc dữ liệu |

**Bằng chứng:** ma trận principal–action–resource có owner; policy/IaC và quyền hiệu lực trong môi trường test; kết quả truy vấn DB/storage; test deny và allow; audit với policy version; bằng chứng không có object bị tạo tại prefix trái phép; kết quả fault injection. Chỉ đóng finding khi **cả policy và hành vi thực tế** đạt yêu cầu.

### 16.2. Vì sao chỉ giảm quyền IAM vẫn chưa đủ?

Một worker đọc bảng qua một database service account chung có thể vẫn cần quyền SELECT trên nhiều row về mặt kỹ thuật, trong khi phân quyền tenant thực hiện ở domain PEP hoặc RLS. Nếu chỉ thu hẹp role IAM nhưng worker vẫn tin message giả và database không có hàng rào tenant, lỗ hổng có thể tồn tại. Ngược lại, chỉ thêm PEP ở service mà vẫn để credential quyền admin thường trực sẽ để lại blast radius lớn nếu service bị chiếm.

**Least privilege cần được chứng minh đồng thời ở logic nghiệp vụ, identity và data plane**.

## 17. Những bẫy thường gặp trong kiểm chứng least privilege

| Ngộ nhận | Vì sao sai? | Cách kiểm tra đúng |
| --- | --- | --- |
| “Có RBAC là least privilege” | Role có thể quá rộng hoặc bị inherited | Truy quyền hiệu lực theo action/resource/context |
| “Gateway đã xác thực” | Authn không chứng minh quyền trên từng bản ghi | Domain authorization + negative cross-tenant tests |
| “Không có wildcard là an toàn” | Một permission cụ thể vẫn có thể áp dụng quá rộng | Kiểm tra resource selector, trust policy và side effect |
| “Không thấy sử dụng trong log nên có thể xóa ngay” | Log có thể thiếu; quyền khẩn cấp ít dùng | Review owner, use case, break-glass và diễn tập |
| “PDP simulator allow/deny đúng là đủ” | Enforcement point có thể bị bypass | End-to-end test API, worker, DB và storage |
| “Deny test luôn pass” | Có thể toàn hệ thống bị chặn | Positive test cho đúng tác vụ cần thiết |
| “Service nội bộ được tin hoàn toàn” | Confused deputy và lạm dụng service account | Xác minh workload và business actor |
| “Chặn 403 thì không có rò rỉ” | Side effect có thể đã xảy ra trước khi trả lỗi | Kiểm tra DB, object, event, cache, audit |
| “Deny khi PDP lỗi sẽ phá uptime” | Dịch vụ công khai có thể degrade riêng | Phân loại action; fail securely với tác vụ nhạy cảm |
| “Xóa role admin là hết leo thang” | Có thể assume role hoặc sửa policy/CI | Kiểm tra đường ủy quyền và escalation gián tiếp |

## 18. Checklist design verification

Trước khi phê duyệt một thay đổi quyền hoặc phát hành hệ thống, reviewer cần trả lời và đính kèm bằng chứng:

1. **Inventory:** Đã liệt kê tất cả human, workload, CI, admin, queue và external principals chưa?
2. **Use-case mapping:** Mỗi quyền có hành động nghiệp vụ, owner, resource scope, tenant và thời hạn rõ ràng không?
3. **Effective access:** Đã phân tích quyền kế thừa, role assumption, trust/resource policies và guardrails chưa?
4. **Enforcement:** Mọi entry point có PEP đúng chỗ, kể cả v1, batch, worker và export, không?
5. **Data boundary:** DB/RLS, storage prefix, field projection và secret access có giới hạn đúng scope không?
6. **Escalation:** Principal có thể sửa grant, giả role, assume role, lấy secret hoặc lợi dụng một service quyền cao không?
7. **Temporal scope:** Credential/role JIT, expiry, cache TTL, revocation và quyền nền có được kiểm tra không?
8. **Allow tests:** Tác vụ thực sự cần quyền có hoạt động với policy đã thu hẹp không?
9. **Deny tests:** Cross-tenant, BOLA/IDOR, mass assignment, role spoofing, token sai và message giả có bị chặn không?
10. **Side effects:** Khi deny, DB, object storage, event, cache và các thay đổi quyền có thật sự không xảy ra không?
11. **Fault handling:** PDP/PIP lỗi, policy cũ, token hết hạn, TOCTOU, queue replay và rollback có giữ invariant không?
12. **Audit:** Quyết định có lưu đúng actor, action, resource reference tối thiểu, policy version mà không lộ token/PII không?
13. **Release gate:** Finding còn mở có owner/độ ưu tiên/biện pháp bù đắp/expiry và quyết định rõ ràng không?
14. **Revalidation:** Có cơ chế review lại khi xuất hiện API, principal, dependency hoặc yêu cầu nghiệp vụ mới không?

Đầu ra mong đợi là **bản đồ trust boundary và enforcement, ma trận expected privileges, snapshot quyền hiệu lực, kết quả positive/negative tests, bằng chứng side effects, danh sách finding và quyết định phát hành**. Những phạm vi không có bằng chứng cần được ghi là **chưa xác minh**, không nên được tính là đã PASS.

## 19. Tổng kết

Kiểm tra **least privilege** là quá trình đối chiếu **quyền cần thiết → quyền hiệu lực → hành vi thực tế**. Một policy trông chặt chẽ chưa đủ nếu API có đường vòng, worker tin message chưa xác thực hoặc database vẫn cho đọc mọi tenant. Ngược lại, một hệ thống từ chối tất cả không đạt mục tiêu vì không thực hiện được tác vụ hợp lệ.

Hãy kết hợp các nguyên tắc thiết kế an toàn:

- **Đặc quyền tối thiểu:** quyền phải được giới hạn theo chủ thể, hành động, tài nguyên, điều kiện và thời gian.
- **Mặc định an toàn:** thiếu quyết định hoặc thuộc tính tin cậy không được biến thành allow.
- **Phòng vệ chiều sâu:** gateway, domain service, database, IAM, queue, CI/CD và egress cùng bảo vệ các bất biến trong phạm vi của mình.
- **Giảm bề mặt tấn công:** loại bỏ role/secret rộng không cần thiết, đường ủy quyền không kiểm soát và đường truy cập legacy.
- **Fail securely:** khi lỗi policy, timeout, stale cache hoặc replay, không mở rộng quyền; hỗ trợ phương án phục hồi đã được phê duyệt với audit.

Câu hỏi cuối cùng của reviewer nên là: **“Ta có chứng minh được rằng chỉ đúng principal, đúng action, đúng resource, đúng bối cảnh và đúng thời điểm mới tạo được tác dụng này — kể cả khi dùng đường vòng hoặc gặp lỗi — không?”**. Chỉ khi có bằng chứng hành vi và chính sách tương ứng, tuyên bố least privilege mới có giá trị kỹ thuật.
