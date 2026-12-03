# Object-level authorization: phân quyền đến đúng đối tượng tài nguyên

## 1. Tình huống mở đầu: đăng nhập hợp lệ vẫn có thể đọc sai tài nguyên

Trong một SaaS quản lý hợp đồng, người dùng **An** thuộc tổ chức **Lotus** được phép xem hợp đồng của dự án mình tham gia. An đã đăng nhập và có role `contract_viewer`. Khi mở một hợp đồng, ứng dụng gọi:

~~~http
GET /api/contracts/ctr-L17 HTTP/1.1
Authorization: Bearer <token-gia-lap>
~~~

Lập trình viên triển khai:

~~~python
# KHÔNG AN TOÀN — minh họa lỗi phân quyền theo đối tượng.
def get_contract_bad(request, contract_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)
    if "contract_viewer" not in principal.roles:
        return response(403)

    contract = db.find_contract_by_id(contract_id)
    return response(200, contract)
~~~

Code xác minh **người dùng** và **quyền dùng chức năng đọc hợp đồng**, nhưng không hỏi hợp đồng `ctr-L17` hoặc một ID khác **có thuộc phạm vi An được xem không**. Nếu An đổi ID sang `ctr-M92` của tổ chức Maple, API có thể trả dữ liệu của Maple. Ngay cả hợp đồng khác của Lotus cũng có thể bị lộ nếu nó thuộc một dự án riêng tư.

Đó là bản chất của **Broken Object Level Authorization (BOLA)**, cũng thường được mô tả bằng thuật ngữ **Insecure Direct Object Reference (IDOR)** khi một tham chiếu đối tượng có thể bị đổi để truy cập tài nguyên không được phép. BOLA nhấn mạnh **kiểm tra quyền trên đối tượng cụ thể bị thiếu hoặc sai**, chứ không chỉ việc ID có dễ đoán hay không.

**Object-level authorization** trả lời câu hỏi:

> **Chủ thể P có được thực hiện hành động A trên chính đối tượng R, trong ngữ cảnh C hiện tại hay không?**

Trong chương **Authorization design** của module **Secure Design Principles**, câu hỏi này giúp thực thi **least privilege, secure defaults, defense in depth, fail securely**, đồng thời xác định trust boundary, giảm bề mặt tấn công và đánh giá kiến trúc trước khi triển khai.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authentication**, **function-level**, **object-level**, **field-level** và **tenant-level authorization**.
2. Thiết kế policy theo **principal–action–resource–context** với ownership, membership, quan hệ và grant.
3. Xác định **nguồn thẩm quyền** cho tenant và resource, không tin ID hay role do client tự khai.
4. Thực thi quyền nhất quán qua REST, GraphQL, batch, search, worker, file download và data layer.
5. Đánh giá lỗi **BOLA/IDOR, TOCTOU, cache leakage, confused deputy và fail-open** bằng negative tests.
6. Lập bằng chứng kiến trúc, invariant, ma trận quyền và checklist kiểm thử trước khi triển khai.

## 2. Phân biệt các tầng kiểm tra quyền

Một request thành công có thể cần **nhiều điều kiện**, không phải một cờ `is_admin`.

| Tầng | Câu hỏi | Ví dụ | Không thay được tầng nào? |
|---|---|---|---|
| **Authentication (Authn)** | Người gọi là ai? | Session hoặc token xác thực An | Chưa chứng minh An được đọc hợp đồng R |
| **Function-level authorization** | Người gọi được gọi thao tác nào? | An có `contract:read` | Không chứng minh được đọc `ctr-M92` |
| **Tenant-level authorization** | Người gọi được hoạt động trong tenant nào? | An thuộc Lotus | Không mặc định đọc tất cả dữ liệu Lotus |
| **Object-level authorization** | Đối tượng cụ thể nào nằm trong quyền? | An được đọc `ctr-L17` thuộc dự án mình | Chưa mặc nhiên cho export, edit hay xem mọi field |
| **Field/property-level authorization** | Những thuộc tính nào được đọc/ghi? | Ẩn `internal_legal_notes` | Không quyết định quyền trên cả object |
| **Contextual authorization** | Điều kiện thời gian, trạng thái, thiết bị, mục đích? | Không export khi hợp đồng chưa phê duyệt | Không thể suy từ role đơn lẻ |
| **Workload/IAM authorization** | Service được gọi tài nguyên kỹ thuật nào? | Worker chỉ đọc object cần thiết | Không tự chứng minh quyền của user khởi tạo |

Một quyết định `ALLOW` nên phản ánh **hội đủ các điều kiện áp dụng**. Ví dụ: An có role đọc, hợp đồng thuộc dự án An tham gia, đang ở trạng thái được phép đọc, và các field trả về nằm trong mức công bố cho An.

### 2.1. ID khó đoán không phải là kiểm tra quyền

Một UUID hoặc ID ngẫu nhiên dài có thể làm giảm khả năng đoán hàng loạt, nhưng **ID có thể lộ** qua link, log, email, trang chia sẻ, trình duyệt, analytics, file export hoặc người dùng có quyền trước đó. Nếu API chỉ dựa vào tính bí mật của ID, người nắm được ID có thể vượt qua mô hình quyền.

Trừ khi hệ thống **cố ý thiết kế một bearer capability** (ví dụ URL ký có action/object/TTL cụ thể) và xác định đầy đủ vòng đời, một object ID **chỉ là tham chiếu**, không phải chứng nhận được phép.

### 2.2. HTTP status không chứng minh authorization

Trả `403` hoặc `404` sau khi đã gửi webhook, ghi DB hoặc tạo export file **không có nghĩa request đã bị chặn đúng**. Kiểm tra quyền phải được đặt **trước side effect**, đồng thời tầng thực thi phải giữ scope tại thời điểm dùng dữ liệu.

## 3. Mô hình quyết định: principal, action, resource và context

Một cách đặc tả dễ kiểm thử:

~~~text
Decision = authorize(principal, action, resource, context)

ALLOW khi và chỉ khi:
  principal có danh tính hợp lệ cho hành động;
  action được cho phép theo policy đang áp dụng;
  resource thực tồn tại trong phạm vi có thẩm quyền;
  quan hệ owner/tenant/membership/grant phù hợp;
  các ràng buộc trạng thái, classification, field, time thỏa;
  không có deny/rule bắt buộc nào chặn;
  có đủ bằng chứng quyết định từ nguồn tin cậy.

Thiếu một điều kiện bắt buộc hoặc không thể kiểm chứng -> DENY.
~~~

### 3.1. Principal không chỉ là “user ID”

Principal có thể là:

- Người dùng đã xác thực bằng session hoặc token.
- Workload/service với danh tính kỹ thuật riêng.
- Job bất đồng bộ có **actor khởi tạo và thẩm quyền được ủy quyền**.
- Operator/support dùng một quyền có scope/time/audit.
- Khách ngoài nhận **grant chia sẻ cụ thể**, hoặc chủ thể anonymous đối với resource thực sự public.

Với worker, cần phân biệt **workload identity** và **business actor**. Service account đọc được database không tự cho phép user A yêu cầu worker đọc object B.

### 3.2. Action cần chính xác

Các action khác nhau có thể có chính sách khác nhau:

~~~text
document:create
document:read
document:read_sensitive_fields
document:update_content
document:move
document:approve
document:share
document:export
document:delete
document:restore
~~~

Một quyền `document:read` không tự bao gồm `document:export`, và quyền `document:update_content` không mặc định được thay `owner_id` hoặc `tenant_id`.

### 3.3. Resource cần được nhận diện từ nguồn đáng tin

Với tài liệu R, thông tin ra quyết định có thể gồm:

| Thuộc tính | Nguồn thẩm quyền phù hợp | Vì sao quan trọng |
|---|---|---|
| `resource_id` | DB hoặc registry tài nguyên | Xác định đúng đối tượng |
| `tenant_id` | Ownership server-side | Giới hạn miền tenant |
| `project_id` | Quan hệ thuộc project từ DB | Quyền có thể theo project |
| `owner_id` | Domain record/workflow | Chính sách owner |
| `classification` | Metadata được quản lý | Hạn chế đọc/export |
| `status` | State machine nghiệp vụ | Không phê duyệt/xóa trái trạng thái |
| `version` | Revision/transaction | Chống TOCTOU và lost update |
| `share_grants` | Grant store được cấp quyền | Cho phép ngoại lệ chia sẻ có hạn |
| `retention_lock` | Policy/retention source | Không xóa tài liệu đang bị giữ |

Client có thể **yêu cầu** một `tenant_id`, `project_id` hoặc ID tài liệu, nhưng không được tự **tuyên bố** các thuộc tính sở hữu có hiệu lực để được cấp quyền.

### 3.4. Context cần đúng thời điểm

Context có thể bao gồm:

- Active tenant đã được xác minh.
- Thời điểm thực thi, grant expiry, session assurance.
- Nguồn request và loại workflow (user, scheduler, support).
- Trạng thái hiện tại của resource, approval, legal hold.
- Mục đích xử lý/đích export khi chính sách yêu cầu.
- Các giới hạn bổ sung như business hours, classification hoặc quyền thiết bị trong hệ thống cụ thể.

**Context không mặc nhiên đáng tin chỉ vì nằm trong JWT hoặc HTTP header.** Cần kiểm tra issuer/audience, nguồn ghi claim và freshness tương ứng với quyết định.

## 4. Object-level authorization là một trust boundary

Xét một nền tảng tài liệu nhiều tenant:

~~~mermaid
flowchart LR
    U["User client"] --> GW["Gateway / authn"]
    GW --> API["Document API"]
    API --> PDP["Policy decision"]
    PDP --> REL[("Membership / grants")]
    API --> META[("Resource ownership / state")]
    API --> DATA[("Scoped data store")]
    API --> CACHE[("Shared cache")]
    API --> JOB[("Export job store")]
    JOB --> W["Export worker"]
    W --> DATA
    W --> FILE[("Private files")]
    U --> DL["Download endpoint"]
    DL --> FILE
    OPS["Support operator"] --> ADMIN["Control plane"]
    ADMIN --> PDP
    ADMIN --> META
~~~

Mỗi mũi tên liên quan đến dữ liệu hoặc quyền là một **đường cần định nghĩa chính sách**. Chỉ kiểm tra quyền ở `GET /documents/{id}` mà bỏ qua GraphQL, export, preview, import, storage URL hoặc support tool sẽ tạo đường vượt ranh giới.

### 4.1. Trust boundary theo mỗi hop

| Đường | Rủi ro | Điều kiện bảo vệ |
|---|---|---|
| Client → API | Đổi object ID, tenant ID, action | Authn, route policy, object-level authz |
| API → policy | Tin metadata do client gửi | Membership, ownership và grant source đáng tin |
| API → DB | Query theo ID toàn cục không scope | Tenant/object filter, data-level guard |
| API → cache | Cache hit bỏ authorization | Scope key và quyền trên kết quả |
| API → job | Job chứa ID ngoài quyền | Authorize lúc tạo, job integrity |
| Job → worker | Message bị giả/sửa/replay | Producer/job state và quyền thực thi |
| Worker → storage | Xuất/tải object ngoài scope | Workload IAM, resource mapping, download auth |
| Operator → admin | Bypass chính sách vì quyền kỹ thuật rộng | Role riêng, scope/approval/audit |

### 4.2. Bản đồ quyền không nên chỉ ở dạng role

Hãy mô tả **resource hierarchy** và **quan hệ**:

~~~text
Tenant Lotus
  Project Red
    Document R1: public-to-project
    Document R2: restricted-to-legal-team
  Project Blue
    Document R3: owner-only

An: member Lotus + member Project Red
Bình: member Lotus + legal-team Project Red
Chi: member Lotus + owner Document R3
~~~

Cả ba đều thuộc Lotus, nhưng **không cùng có quyền trên mọi tài liệu**. Tenant membership chỉ là một trong các điều kiện.

## 5. Asset inventory: tìm mọi object cần phân quyền

Một hệ thống hiếm khi chỉ có các tài nguyên chính. Có thể tồn tại các object phụ mang thông tin hoặc side effect:

| Loại đối tượng | Ví dụ | Điểm cần kiểm |
|---|---|---|
| Domain object | Contract, invoice, ticket, customer | Owner, tenant, status và action |
| Child object | Comment, attachment, task, revision | Quan hệ cha–con và quyền kế thừa |
| Collection | Folder, project, workspace | Quyền liệt kê so với quyền đọc từng item |
| Derived artifact | Export PDF, thumbnail, archive | Owner/grant không tự được kế thừa tùy tiện |
| Job | Import job, export job, scheduled task | Ai được tạo, xem trạng thái, hủy, tải kết quả |
| Audit/metadata | History, counts, activity feed | Thông tin tồn tại và số lượng có thể nhạy cảm |
| Share link | Token/link capability | Scope, action, TTL, revoke, forwardability |
| Configuration | Integration, webhook, provider account | Tenant, owner và quyền thay đổi |
| Security object | Role grant, API key, session, policy | Quyền cấp/thu hồi riêng |
| Storage object | File, backup snapshot, log event | Cần quyền ngoài API domain |

**Object-level authorization áp dụng cho mọi object có thẩm quyền riêng**, không chỉ những bảng có cột `id`. Chẳng hạn `GET /exports/{job_id}/status` có thể tiết lộ tên khách hàng hoặc số record dù không cho tải file.

### 5.1. ID dạng path, slug, composite key đều là tham chiếu đối tượng

~~~http
GET /tenants/lotus/projects/red/contracts/ctr-L17
GET /files/2026/12/invoice-071.pdf
GET /users/alice/activity
POST /projects/red/tasks/task-3/approve
~~~

Không chỉ endpoint có tham số `id` mới cần check. Một slug, file path hoặc tổ hợp tên folder cũng xác định **một object cụ thể** và có thể bị thay để truy cập trái phép.

### 5.2. Dữ liệu được dẫn xuất vẫn thuộc một phạm vi

Thumbnail, search snippet, file ZIP và summary có thể sao chép nội dung của đối tượng gốc. Khi xuất ra, phải xác định **owner/scope và quyền tải**. Đừng để một file derived được public chỉ vì quá trình xử lý ảnh hoặc export chạy ở worker có quyền hệ thống.

## 6. Tenant context, ownership và “object thuộc về ai?”

Trong SaaS nhiều tenant, một câu hỏi phổ biến: “Đã kiểm tra An là member của Lotus, còn phải kiểm tra object không?” Câu trả lời thường là **có**.

### 6.1. Vì sao tenant membership chưa đủ

Tenant Lotus có thể chứa:

- Phòng nhân sự chỉ cho nhóm HR đọc.
- Dự án khách hàng có ACL riêng.
- Báo cáo đang chờ phê duyệt không cho export.
- Tệp được chia sẻ từ tenant khác có action giới hạn.
- Tài liệu bị khóa phục vụ điều tra.

Policy `principal.tenant_id == resource.tenant_id` có thể là **điều kiện cần**, nhưng không luôn là **điều kiện đủ**.

### 6.2. Một user thuộc nhiều tenant

Một người có thể thuộc cả Lotus và Maple. UI chọn `active_tenant=Lotus` không cấp quyền Maple, nhưng cũng không có nghĩa mọi request buộc dùng Lotus nếu có nghiệp vụ cho phép chọn Maple.

Thiết kế nên:

1. Xác thực principal độc lập với tenant do client yêu cầu.
2. Xác minh membership/grant cho **tenant đang được chọn**.
3. Tra resource và owner từ source có thẩm quyền.
4. Áp policy của **action và resource thực**, không chỉ active tenant.
5. Tách request/job context giữa hai tenant; không dùng biến global `currentTenant` có thể bị đổi giữa các request.

### 6.3. Quan hệ owner thay đổi theo thời gian

Nếu tài liệu R chuyển từ Lotus sang Maple, cache quyền và job export cũ phải có xử lý rõ. Một quyết định ALLOW tại `t0` không tự là quyền vĩnh viễn; cần revision, expiry, invalidation hoặc reauthorization theo mức rủi ro.

### 6.4. Global object và dữ liệu public

Một số tài sản thực sự là **public** hoặc dùng chung nhiều tenant, chẳng hạn hướng dẫn sản phẩm công khai. Không cần ép mọi object vào đúng một tenant; có thể định nghĩa `visibility=PUBLIC` và policy công bố tương ứng. Nhưng **public là trạng thái được cấp có thẩm quyền**, không phải fallback khi `tenant_id` rỗng.

Tương tự, tài nguyên do nhiều chủ thể cùng sở hữu cần mô hình relation/grant rõ, thay vì bỏ authorization vì không biết owner duy nhất.

## 7. RBAC, ABAC, ReBAC và ACL trong quyết định theo đối tượng

Các mô hình quyền không loại trừ nhau:

| Mô hình | Ý tưởng | Điểm mạnh | Giới hạn cần bổ sung |
|---|---|---|---|
| **RBAC** | Role gán quyền trên nhóm hành động | Dễ quản lý chức năng | Role chưa xác định object cụ thể |
| **ABAC** | Policy xét thuộc tính actor/resource/context | Linh hoạt với tenant, trạng thái, classification | Thuộc tính phải đáng tin và cập nhật đúng |
| **ReBAC** | Quyền dựa trên quan hệ subject–object | Phù hợp project membership, owner, share graph | Tránh quan hệ stale/chu trình/scope lan quá rộng |
| **ACL** | Danh sách grant cụ thể trên object | Tường minh cho chia sẻ | Quản lý thu hồi/số lượng grant, audit |
| **Capability** | Nắm credential/link giới hạn để thực hiện action | Hữu ích cho delegated download/share | Bearer có thể chuyển tiếp; TTL/revoke riêng |

### 7.1. RBAC hữu ích nhưng không đủ

~~~text
role "contract_viewer" -> action contract:read

Thiếu:
  contract nào?
  tenant nào?
  thuộc project nào?
  classification gì?
  còn quyền vào thời điểm hiện tại không?
~~~

Một design có thể kết hợp **RBAC để xác định action được phép**, **ReBAC để kiểm tra quan hệ tới object**, **ABAC để kiểm tra classification/trạng thái**, và **ACL/grant để cho phép ngoại lệ cụ thể**.

### 7.2. Quan hệ minh họa

~~~text
user:an # member_of -> project:red
project:red # contains -> document:R1
user:binh # member_of -> legal_team:red
document:R2 # classified_for -> legal_team:red
user:chi # owner_of -> document:R3

Policy read(document):
  phải có contract:read;
  và có relation/owner/grant phù hợp;
  và classification/state không cấm;
  và tenant/trust boundaries được thỏa.
~~~

Mã quan hệ ở trên chỉ minh họa ý tưởng, **không phải cú pháp của một authorization engine cụ thể**. Khi quan hệ có tính kế thừa, phải định nghĩa quyền nào lan theo cha–con và quyền nào **không được kế thừa**.

### 7.3. Owner không có quyền tuyệt đối trong mọi nghiệp vụ

Chủ một tài liệu có thể được sửa nội dung nhưng không được xóa khi có **legal hold**, hoặc không được tự phê duyệt một hành động cần separation of duties. Một rule `principal.id == resource.owner_id => ALLOW_ALL` có thể phá các ràng buộc khác.

### 7.4. Explicit deny và xung đột rule

Nếu hệ thống có rule cho phép chia sẻ và rule cấm theo classification, cần đặc tả **precedence**. Ví dụ một grant đọc tồn tại nhưng policy “document đang bị giữ bí mật” cấm export; **đừng để một đường khác chọn ALLOW chỉ vì tìm thấy grant trước**.

Có thể dùng quy tắc deny-overrides cho một số policy, nhưng cần xác định chính xác semantics của engine; không mặc định mọi thư viện xử lý xung đột giống nhau.

## 8. PEP/PDP: ai quyết định và ai cưỡng chế quyền?

Một kiến trúc thường phân biệt:

- **PDP (Policy Decision Point):** logic/dịch vụ đưa ra `ALLOW/DENY` dựa trên principal, action, resource và context.
- **PEP (Policy Enforcement Point):** chặn hoặc cho phép **đường thực thi** theo quyết định.
- **PIP (Policy Information Point):** cung cấp membership, ownership, grant, classification và attributes đáng tin.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as API / PEP
    participant META as Resource metadata / PIP
    participant PDP as Policy decision
    participant DB as Data store
    U->>API: GET resource R
    API->>API: Authenticate principal, validate request
    API->>META: Load authoritative resource scope
    META-->>API: Tenant/owner/classification/revision
    API->>PDP: Principal + action + resource + context
    PDP-->>API: ALLOW/DENY + decision metadata
    alt ALLOW
        API->>DB: Scoped read (tenant/resource/revision)
        DB-->>API: Allowed row / conflict
        API-->>U: Filtered permitted fields
    else DENY/UNKNOWN
        API-->>U: Safe denial/error, no protected side effect
    end
~~~

### 8.1. Quyết định quyền và điểm thực thi không trùng nhau

Một API có thể gọi PDP đúng nhưng rồi dùng **global database query không scope**, hoặc cache trả nội dung trước khi PEP chạy. Khi đó quyết định policy không bảo vệ đường dữ liệu thật.

**Complete mediation** đòi mọi đường truy cập tài nguyên nhạy cảm đi qua kiểm tra phù hợp. **Non-bypassability** đòi không có endpoint khác, worker, admin script hoặc direct storage URL có thể né check.

### 8.2. Centralize policy, nhưng tránh single point of fail-open

Tập trung policy giúp giảm lệch logic giữa team, nhưng cần:

- Quy định input/output và version của PDP.
- Chọn nguồn PIP có thẩm quyền, dữ liệu đủ mới.
- Cấu hình timeout, caching và failure contract.
- Test nhất quán giữa client API, worker và import.
- Giới hạn quyền cập nhật policy/grant và audit.

Khi PDP lỗi, **không tự trả ALLOW để giữ availability**. Có thể tiếp tục các chức năng độc lập không cần quyết định lỗi; riêng action nhạy cảm phải fail securely.

### 8.3. Policy engine không tự kiểm tra đúng resource

Nếu caller gửi object metadata `tenant_id=Lotus` trong request body và API đưa nguyên giá trị đó vào PDP, PDP có thể quyết định đúng theo dữ liệu **giả** nhưng kết quả thực vẫn sai. Cần lấy owner/classification từ **nguồn server có thẩm quyền**, hoặc assertion được bảo vệ bằng cơ chế đã định.

## 9. Read API an toàn: kiểm tra object trước khi trả dữ liệu

### 9.1. Code minh họa đầy đủ hơn

~~~python
def get_document(request, document_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    try:
        if not policy.can_use_tenant(principal, requested_tenant):
            return response(404)

        # Metadata từ source đáng tin, không lấy tenant/owner trong body.
        metadata = repository.find_document_metadata(
            tenant_id=requested_tenant,
            document_id=document_id,
        )
        if metadata is None:
            return response(404)

        if not policy.can(principal, "document:read", metadata):
            audit.denied(principal.id, "document:read", document_id)
            return response(404)

        # Tại data layer vẫn phải bảo vệ scope/phiên bản.
        row = repository.read_document_scoped(
            tenant_id=metadata.tenant_id,
            document_id=metadata.document_id,
            expected_version=metadata.version,
        )
        if row is None:
            return response(409)

        fields = policy.readable_fields(principal, metadata)
        view = serialize_only_fields(row, fields)
        audit.read(principal.id, metadata.document_id)
        return response(200, view)

    except PolicyUnavailable:
        return response(503)
~~~

**Mã giả giáo dục, chưa phải mã production.** Cần xử lý transaction, race, phiên bản quyền, error mapping và logging an toàn theo hệ thống. `can_use_tenant` ở đây là điều kiện phù hợp cho API có scope tenant trực tiếp; với **share link hoặc grant liên tenant**, phải áp policy tương ứng thay vì luôn yêu cầu membership tenant nguồn.

### 9.2. Vì sao có metadata lookup trước?

Policy cần biết object thật thuộc ai và có classification gì. Có thể tối ưu bằng **scoped query lấy cả dữ liệu và điều kiện quyền**, hoặc dùng **database row-level security**; không bắt buộc mọi API phải làm hai round trip như mã giả.

**Đặc biệt:** metadata lookup không được tự trả lại tên/owner của object ngoài quyền cho client. Nếu API chọn trả `404` khi deny để giảm lộ sự tồn tại, đó là **quyết định error contract**, không thay thế authorization.

### 9.3. SQL phải giữ scope

~~~sql
-- :authorized_tenant_id được xác định phía server từ principal/policy.
SELECT document_id, tenant_id, project_id, owner_id, title, version
FROM documents
WHERE document_id = :document_id
  AND tenant_id = :authorized_tenant_id;
~~~

Điều kiện tenant ngăn một kiểu cross-tenant access nhưng **không đủ** khi người dùng trong cùng tenant vẫn có quyền khác nhau theo project, object grant và classification. Những điều kiện đó phải được cưỡng chế qua domain policy hoặc data-layer policy phù hợp.

### 9.4. Chọn 403 hay 404?

- `401` thường phù hợp khi thiếu/chưa xác thực theo contract HTTP/auth scheme.
- `403` thể hiện request đã được hiểu nhưng quyền không đủ.
- `404` có thể che giấu sự tồn tại của resource khỏi caller không được quyền trong một số API.

**Không có một mã duy nhất cho mọi hệ thống.** Điều cốt lõi là **deny** không trả protected data, không lộ owner/classification trong body, không tạo side effect và không có sự khác biệt dễ suy ra bí mật trái policy qua endpoint phụ.

## 10. Create, update, delete: đối tượng mới và trạng thái hiện tại

### 10.1. Create cũng cần object-level reasoning

Khi tạo document, đối tượng chưa tồn tại. Quyền thường gắn với **container/parent**:

~~~text
ALLOW document:create nếu:
  principal được tạo document trong project P;
  P thuộc tenant được cấp;
  classification/visibility ban đầu hợp lệ;
  owner/tenant mới do server/domain xác định;
  dữ liệu đầu vào không được tự khai role, owner hoặc policy.
~~~

Ví dụ user A có quyền tạo task trong project P **không tự có quyền** tạo task trong project Q dù chúng cùng tenant.

### 10.2. Mass assignment có thể vượt object authorization

~~~python
# KHÔNG AN TOÀN: đã kiểm tra đúng document nhưng vẫn bind toàn bộ body.
document = repository.find_allowed_document(principal, document_id)
for key, value in request.json.items():
    setattr(document, key, value)
repository.save(document)
~~~

Nếu request cho phép sửa `tenant_id`, `owner_id`, `visibility`, `approved_by` hoặc `is_deleted`, một người được sửa **nội dung** có thể vô tình chiếm hoặc công khai resource. Cần **request DTO theo action** và domain command chỉ thay field được cấp, với field-level authorization khi cần.

### 10.3. Update có điều kiện ở điểm ghi

~~~sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND project_id = :authorized_project_id
  AND status = 'DRAFT'
  AND version = :expected_version;
~~~

Trước câu lệnh trên vẫn cần policy `document:update_title` trên **đúng object**, chứ không chỉ suy từ tenant/project. Ở data layer, điều kiện trạng thái/version giúp hạn chế **TOCTOU** và lost update. Nếu `UPDATE` ảnh hưởng 0 dòng, không coi là thành công; trả conflict/denial/not-found theo contract và **không phát sự kiện update thành công**.

### 10.4. Delete và cascade

Quyền xóa folder không mặc nhiên cho quyền xóa mọi child document nhạy cảm nếu sản phẩm có rule riêng. Với cascade delete:

- Xác định chính xác **tập object bị tác động** và từng ràng buộc owner/classification.
- Kiểm tra retention/legal hold và trạng thái.
- Có preview/approval khi blast radius cao.
- Bảo đảm quyền không đổi giữa lúc duyệt và lúc xóa, theo contract.
- Tính side effect đối với file, search index, event, backup và notification.

Một lệnh `DELETE /projects/P` có thể xóa gián tiếp hàng nghìn object; **object-level authorization phải xét cả kết quả của action**, không chỉ ID parent trong URL.

## 11. TOCTOU và consistency của quyết định quyền

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi object, grant hoặc actor context thay đổi sau lúc kiểm tra nhưng trước khi ghi/đọc/trả dữ liệu.

### 11.1. Minh họa

~~~text
t0: An có quyền sửa document R thuộc Lotus
t1: API kiểm tra ALLOW
t2: R được chuyển ownership sang Maple
t3: Worker hoặc API dùng UPDATE documents WHERE id=R
=> Có nguy cơ sửa object Maple bằng quyền cũ của Lotus.
~~~

### 11.2. Các hướng kiểm soát

- **Conditional write** theo tenant, ID, owner/project và version khi phù hợp.
- Transaction/row lock hoặc optimistic concurrency theo storage.
- Policy decision có **revision/freshness bound** khi quyền liên tục thay đổi.
- Reauthorize tại điểm thực thi với hành động nhạy cảm.
- Invalidating cache khi revoke membership, thay owner hoặc đổi classification.
- Worker/job có expiry, resource version, authorized scope và trạng thái bất biến.
- Test race bằng hai actor/transaction thay đổi object cùng lúc.

**Không phải mọi ứng dụng cần lock dài hoặc kiểm tra lại từng microsecond.** Điều cần định nghĩa là **hành vi đúng khi trạng thái thay đổi trong khoảng kiểm tra–sử dụng**, với consistency và latency được chấp nhận theo nghiệp vụ.

### 11.3. Token còn hạn không đồng nghĩa quyền không đổi

Một JWT hợp lệ về chữ ký/thời gian có thể chứa membership đã bị thu hồi. Thiết kế phải xác định chính sách **revocation, TTL, session freshness, grant revision** và quyền high-risk cần cập nhật đến đâu.

Đừng dùng một cache ALLOW vô thời hạn rồi xem nó là quyền hiện hành.

## 12. List, search, filter, count và pagination cũng cần object-level authorization

Với endpoint trả **một** object, việc gọi `authorize(user, read, object)` khá rõ. Với endpoint trả **hàng trăm object**, rủi ro đến từ việc lọc theo tenant nhưng quên relation, classification hoặc grant.

### 12.1. Anti-pattern: list toàn tenant

~~~python
# KHÔNG AN TOÀN khi policy còn yêu cầu quyền theo project/object.
def list_documents_bad(request):
    user = authenticate(request)
    tenant_id = request.route_params["tenant_id"]
    if not policy.is_tenant_member(user, tenant_id):
        return response(403)
    return response(200, db.documents.where(tenant_id=tenant_id))
~~~

Nếu Lotus có tài liệu HR chỉ dành cho người có quyền, thành viên Lotus khác không được thấy chúng chỉ vì có chung tenant.

### 12.2. Filter được phép trước khi tính toán kết quả

Một thiết kế phải có tập ứng viên:

~~~text
Requested items
  ∩ objects trong tenant/resource scope được xác minh
  ∩ objects có relation/grant cho action
  ∩ objects không bị classification/state policy chặn
  = tập object có thể trả cho caller
~~~

Tập sau kiểm tra quyền mới nên là cơ sở cho:

- Danh sách item và các trường chi tiết.
- `total_count` và thống kê.
- Facet/aggregation.
- Search snippets và highlights.
- Pagination/sort theo field nhạy cảm.
- Export và các API bulk read.

Nếu search index trả 5 object Lotus nhưng `total_count=18` tính cả tài liệu Maple hoặc tài liệu HR, **metadata vẫn có thể tiết lộ thông tin**.

### 12.3. SQL minh họa filtering theo membership/quan hệ

~~~sql
-- Ví dụ đơn giản: chỉ document trong project mà user có membership read.
-- Đây không phải policy đầy đủ khi còn grant/classification đặc biệt.
SELECT d.document_id, d.project_id, d.title, d.version
FROM documents AS d
WHERE d.tenant_id = :authorized_tenant_id
  AND EXISTS (
    SELECT 1
    FROM project_memberships AS pm
    WHERE pm.tenant_id = d.tenant_id
      AND pm.project_id = d.project_id
      AND pm.user_id = :authenticated_user_id
      AND pm.can_read = TRUE
      AND pm.status = 'ACTIVE'
  )
ORDER BY d.document_id
LIMIT :page_limit;
~~~

Khi có exception như **grant object cho người ngoài project**, query cần thể hiện cả nhánh grant; không được đơn giản thay bằng một điều kiện `OR 1=1` hoặc tin filter user gửi. Mọi cột join `tenant_id` trong ví dụ được ràng buộc để giảm nguy cơ membership của tenant này áp lên tài nguyên tenant khác.

### 12.4. Filter ở application hay database?

Một cách triển khai là query ứng viên rồi gọi `policy.can` với từng object và trả object được phép. Tuy nhiên cần chú ý:

- Query ban đầu có thể đọc khối lượng lớn dữ liệu nhạy cảm vào process có quyền rộng.
- Pagination và `total_count` có thể sai nếu lọc **sau** giới hạn `LIMIT`.
- Độ trễ/N+1 policy lookups có thể cao.
- Sort/facet và side channel có thể phản ánh object chưa được phép.

Với dữ liệu lớn, nên thiết kế **authorized query/view**, database policy hoặc policy-aware search sao cho lọc đúng scope **trước** aggregate/pagination. Nếu có kiểm tra bổ sung ở application, cần chứng minh nó không làm sai semantics và không lộ metadata.

### 12.5. Pagination cursor có thể chứa phạm vi quyền

Cursor như `next=last_document_id` không tự là quyền; đừng để caller đổi cursor để duyệt sang tenant khác. Nếu cursor có trạng thái filter/tenant/owner, có thể cần **ràng buộc với principal/scope, thời hạn và tính toàn vẹn** theo mô hình API. Dù cursor được ký, server vẫn phải xác minh quyền hiện hành phù hợp.

**Opaque cursor không thay authorization**: người có cursor bị lộ không được mặc nhiên xem tài liệu không thuộc quyền.

## 13. GraphQL, gRPC, WebSocket và nested resolvers

Object-level authorization không phụ thuộc vào tên giao thức. Nó phải hiện diện ở **mọi đường lấy hoặc tác động lên object**.

### 13.1. GraphQL nested resolver

Ví dụ query:

~~~graphql
query {
  project(id: "proj-L01") {
    name
    documents {
      id
      title
      owner {
        email
      }
    }
  }
}
~~~

Cho phép đọc tên project **không đồng nghĩa** được xem mọi document trong project hoặc email owner của từng document. Resolver `project.documents` và `document.owner` có thể cần các policy khác nhau.

**Quy tắc:**

- Query root và resolver nested kiểm tra đúng **resource/action/field**.
- Không dựa vào việc root `project` đã được phép để bỏ quyền trên child nhạy cảm.
- Khi batching resolver bằng DataLoader/cache, key và context phải tách theo scope quyền.
- Mutation resolver phải kiểm tra object thực, không chỉ mutation name.
- Áp giới hạn depth/complexity/rate phù hợp; đó là control availability bổ sung, không thay authz.

### 13.2. GraphQL ID toàn cục

Một ID được encode, ví dụ `base64("Document:123")`, **không phải secret**. Nếu resolver `node(id)` decode rồi query entity, phải kiểm tra quyền **trên object thật**. Không coi global node ID là capability trừ khi được thiết kế và chứng minh như một capability thực sự.

### 13.3. gRPC service và message field

~~~protobuf
// Ví dụ mô tả hợp đồng, không phải schema triển khai đầy đủ.
message ReadDocumentRequest {
  string tenant_id = 1;
  string document_id = 2;
}
~~~

Ở đây `tenant_id` và `document_id` **chỉ là thông tin mà caller yêu cầu**. Server cần xác thực workload/user context, xác minh owner và policy trước khi trả object. mTLS chứng minh peer service, **không tự chứng minh action của user**.

### 13.4. WebSocket và subscription

Một client có thể được phép mở WebSocket nhưng không được subscribe vào topic của tenant B. Quyền cần kiểm tra khi:

- Thiết lập subscription cho một object hoặc tập object.
- Subscription filter bị thay đổi.
- Quyền bị thu hồi khi kết nối còn mở.
- Server push event chứa object mà người nhận không còn được xem.

Một token đã hợp lệ ở lúc connect **không tự cấp quyền vô hạn** cho tất cả event tương lai. Cần contract reauthorization/expiry và cách ngắt subscription khi phù hợp.

## 14. Batch, import và upsert: kiểm tra từng tài nguyên

Hệ thống thường có những API xử lý nhiều object:

~~~http
POST /api/documents/bulk-update HTTP/1.1
Content-Type: application/json

{
  "changes": [
    {"document_id":"doc-L1","title":"V1"},
    {"document_id":"doc-M8","title":"V2"}
  ]
}
~~~

Nếu caller có quyền sửa `doc-L1` nhưng không có quyền `doc-M8`, kiểm tra một lần `document:update` trên role **không đủ**.

### 14.1. Hai contract xử lý batch

| Contract | Hành vi | Rủi ro/cách kiểm soát |
|---|---|---|
| **All-or-nothing** | Nếu một item không được phép hoặc sai trạng thái, toàn bộ batch không commit | Cần transaction/phạm vi rõ; external side effect có thể cần thiết kế khác |
| **Partial success** | Chỉ item được phép thành công; item không được phép thất bại | Không lộ owner/existence của item ngoài quyền qua error detail; audit từng item |

Không có một lựa chọn duy nhất cho mọi sản phẩm. Quan trọng là **không có item bị tác động khi caller thiếu quyền trên item đó**, và response không tiết lộ dữ liệu trái policy.

### 14.2. Mã giả kiểm tra từng item

~~~python
def bulk_update_titles(request):
    principal = authenticate(request)
    items = decode_bounded_bulk_request(request.raw_body)
    decisions = []

    for item in items:
        metadata = repository.find_authoritative_metadata(item.document_id)
        allowed = (
            metadata is not None
            and policy.can(principal, "document:update_title", metadata)
            and validate_title(item.title)
        )
        decisions.append((item, metadata, allowed))

    # Contract lựa chọn: all-or-nothing.
    if not all(allowed for _, _, allowed in decisions):
        return response(403)

    with repository.transaction() as tx:
        for item, metadata, _ in decisions:
            changed = tx.update_title_if_scope_and_version_match(
                document_id=item.document_id,
                tenant_id=metadata.tenant_id,
                version=item.expected_version,
                title=item.title,
            )
            if not changed:
                raise Conflict()
    return response(200)
~~~

Đây là **mã giả**, chưa xử lý mọi lỗi/ngoại lệ. Trong hệ thống có concurrency, cần khóa/transaction/conditional predicate phù hợp; check trước vòng lặp **không thay điều kiện tại điểm ghi**. Không trả chi tiết “document B thuộc tenant Maple” cho user không có quyền nếu contract không cho phép tiết lộ.

### 14.3. Upsert dễ trộn owner

Khi import record bằng `external_id`, hai tenant có thể dùng trùng ID. Một unique constraint thường cần phản ánh scope, ví dụ `(tenant_id, external_id)` nếu đó là định danh theo tenant. Nếu upsert theo `external_id` toàn cục và cập nhật record B bằng import của A, object-level authorization đã bị vượt qua.

Phân biệt **quyền create** khi object chưa tồn tại với **quyền update** khi đã có object. Một caller có quyền tạo ở A không tự được cập nhật object tồn tại ở B.

### 14.4. Mỗi item có thể có parent khác nhau

Một bulk action trên 100 tài liệu thuộc nhiều project đòi kiểm tra relation/classification từng tài liệu. Quyền trên **batch container** không mặc nhiên trao quyền trên mọi object mà batch liệt kê.

## 15. Cache, CDN, search index và response serializer

Một route có thể kiểm tra object đúng khi cache miss nhưng bị bypass trên **cache hit**.

### 15.1. Cache key sai phạm vi

~~~python
# KHÔNG AN TOÀN: object từ cache được trả trước authn/authz.
def get_document_cached_bad(request, document_id):
    result = cache.get("document:" + document_id)
    if result is not None:
        return response(200, result)
    principal = authenticate(request)
    return load_after_check(principal, document_id)
~~~

Nếu cached content có quyền theo field hoặc tenant, key chỉ chứa ID không đủ để quyết định **ai được trả nội dung này**.

### 15.2. Các thiết kế cache cần phân biệt

1. **Cache dữ liệu thô:** có thể dùng chung trong phạm vi hạ tầng được phép, nhưng trước khi trả phải **kiểm tra quyền hiện hành và serialize đúng field**.
2. **Cache representation đã lọc:** key cần thể hiện scope quyền/principal/field projection/version phù hợp, và có policy invalidation.
3. **Cache kết quả PDP:** quyết định `ALLOW` có thể stale sau revoke role/grant/owner; phải có TTL/version/epoch hoặc contract freshness.
4. **CDN HTTP cache:** với dữ liệu riêng, xem xét `Cache-Control: private/no-store` hoặc một cách cô lập chắc chắn; cache header không tự thay authorization.

Thêm `tenant_id` vào key **chỉ giúp nếu tenant ID đã được xác minh**; một client tùy ý tự đặt header B vẫn không được làm key dẫn tới dữ liệu B.

### 15.3. Không quên conditional requests

`ETag`, `If-None-Match`, `Last-Modified` và phản hồi `304 Not Modified` có thể cung cấp thông tin về sự tồn tại/thay đổi của tài nguyên. Nếu endpoint yêu cầu quyền đọc, **không bỏ authorization chỉ vì lần này không gửi body**. Một `304` không được trở thành kênh suy ra private object tồn tại ngoài quyền.

### 15.4. Search snippets và summary

Một result snippet có thể chứa tên khách hàng nhạy cảm, dù UI không cho mở tài liệu. Tương tự, count/facet và result ranking có thể tiết lộ metadata khi filter sau khi aggregation. **Chính sách object-level cần xuất hiện tại truy vấn search**, không chỉ lúc click vào item.

### 15.5. Serializer phải giảm field

Một ORM entity có `password_hash`, `tenant_internal_note` hoặc `risk_score` không nên được trả nguyên dạng chỉ vì caller có quyền `user:read`. Dùng **response DTO theo action/field policy** để tránh chảy field mới ra ngoài khi schema thay đổi.

## 16. Queue, worker và export: kiểm tra quyền qua thời gian

Object-level authorization thường bị bỏ quên ở **đường bất đồng bộ**, vì worker không thấy HTTP session gốc.

### 16.1. Luồng export có nhiều điểm cấp quyền

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Export API
    participant P as Policy/metadata
    participant J as Job store
    participant W as Export worker
    participant DB as Data store
    participant S as Private storage
    U->>API: Request export(R)
    API->>P: Authorize actor, report:export, R
    P-->>API: Decision + owner/revision
    API->>J: Create authorized job, scope, TTL
    J-->>W: job_id, revision
    W->>J: Verify producer/job state/scope
    W->>P: Reauthorize or validate bounded snapshot
    W->>DB: Read R with tenant/resource scope
    DB-->>W: Allowed fields
    W->>S: Write private output, job/tenant owner
    U->>API: Download(job_id)
    API->>P: Authorize artifact download
    API-->>U: File or bounded capability
~~~

### 16.2. Quyền ở ba giai đoạn

| Giai đoạn | Câu hỏi |
|---|---|
| **Tạo job** | Actor có quyền export **chính R** không? Có đúng tenant/action/field projection? |
| **Thực thi job** | Job có nguồn đáng tin, chưa hết hạn và owner/grant vẫn hợp lệ theo contract không? |
| **Tải kết quả** | Caller hiện tại được xem **artifact gắn job R** hoặc có capability hợp lệ không? |

Đã tạo được job không tự có quyền tải file **vô thời hạn**. Một người dùng có thể bị xóa membership, object đổi owner hoặc classification tăng khi job còn trong queue.

### 16.3. Cảnh báo confused deputy

Worker có database credential đọc mọi tenant nhưng nhận:

~~~json
{
  "tenant_id": "tenant-B",
  "document_id": "doc-B91",
  "run_as_admin": true
}
~~~

Nếu worker xem message là **quyền**, người dùng A có thể điều khiển một deputy đặc quyền đọc object B. Message nên chỉ chứa **job ID/intent có nguồn đáng tin**; worker lấy metadata từ job store, xác minh actor/delegated authority, action/resource và trạng thái.

### 16.4. Snapshot quyền hay reauthorization?

Có thể có hai mô hình:

- **Reauthorize lúc thực thi và tải:** phản ánh quyền hiện hành, nhưng phụ thuộc policy service và latency.
- **Authorized snapshot có TTL/scope:** cho phép công việc hoàn tất theo quyết định đã được duyệt trong một giới hạn, nhưng phải giải thích hành vi khi quyền bị revoke.

Không có lựa chọn phổ quát. Việc **ngầm giữ ALLOW vĩnh viễn** thì không phù hợp. Với hành động nhạy cảm, cần mô tả cách huỷ job, invalidate output và xử lý replay sau thu hồi.

### 16.5. Job ID và file key đều là object reference

Một người dùng đổi `job_id` từ A sang B không được xem trạng thái hoặc tải kết quả B. Tương tự `GET /files/{object_key}` phải kiểm tra mapping từ file đến job/resource và quyền nhận; không dựa vào key khó đoán hoặc tên file.

## 17. Cross-tenant sharing, grants và bearer capabilities

Một hệ thống cộng tác có thể cho phép tenant Lotus chia sẻ tài liệu với kế toán tenant Maple. **Không phải mọi truy cập xuyên tenant đều là tấn công**, nhưng mọi truy cập phải có thẩm quyền rõ.

### 17.1. Grant minh họa

~~~yaml
grant_id: grant-example-41
source_tenant: Lotus
resource_type: document
resource_id: doc-L23
grantee_principal: accountant_from_Maple
allowed_actions:
  - document:read
not_before: "2026-12-01T00:00:00Z"
expires_at: "2026-12-08T00:00:00Z"
issuer: authorized_owner_of_Lotus
status: ACTIVE
~~~

Đây là **dữ liệu minh họa** cho lesson, không phải YAML metadata của bài hoặc một grant đang được áp dụng. Trường `issuer`, `status` và thời gian phải được xác minh từ **grant store/authority có thật**, không được tin vì xuất hiện trong request.

### 17.2. Quyền grant không tự là quyền share tiếp

Grant chỉ đọc đúng một tài liệu:

- Không cho đọc tài liệu Lotus khác.
- Không mặc nhiên cho `document:export` hoặc `document:update`.
- Không cho tạo grant cho người thứ ba nếu policy không cấp onward sharing.
- Không còn hiệu lực ngoài giới hạn time/revoke đã định.
- Không bỏ classification/data residency/retention rule áp dụng.

### 17.3. Khi resource đổi owner, grant xử lý thế nào?

Phải đặc tả: grant bị thu hồi, được chuyển sau approval hay bị treo chờ review? Nếu tài liệu chuyển từ Lotus sang Maple, grant do Lotus phát **không được âm thầm trở thành grant của Maple**. Đây là một trust-boundary transition cần chính sách.

### 17.4. Bearer link khác ACL theo danh tính

Một presigned URL có thể là **capability** chỉ đọc một file trong một hạn nhất định. Người đang nắm URL có thể sử dụng dù không đăng nhập nếu mô hình bearer được chọn. Quyền đó không giống kiểm tra user membership mỗi lần tải.

Cần quyết định:

- Capability được phát hành bởi ai, cho object/action nào?
- TTL, số lần, phạm vi method/content có phù hợp?
- Có cần ràng buộc thêm user/client không?
- Có cơ chế revoke trước hạn không?
- URL có thể bị lộ qua log, history, referrer hoặc ticket không?
- Quyền tải có vi phạm yêu cầu revoke tức thời khi membership mất không?

**URL ký ngắn hạn không tự bảo đảm thu hồi tức thời**; nếu sản phẩm yêu cầu kiểm tra quyền tại mỗi lần tải, có thể cần download proxy được authorize hoặc một cơ chế thu hồi tương đương đã được chứng minh.

## 18. Data-layer enforcement, RLS và scope của database role

### 18.1. Vì sao thêm tenant filter vẫn nên có lớp khác?

Một developer có thể quên `WHERE tenant_id=...` ở một endpoint hoặc query phụ. Có thể cân nhắc **Row-Level Security (RLS)**, database roles, scoped views, stored procedure hoặc repository API giới hạn.

Nhưng **không kỹ thuật nào tự bảo đảm mọi action hợp lệ**. RLS theo tenant có thể chặn cross-tenant read nhưng không tự giải quyết HR-only document trong Lotus hoặc quyền `document:approve`.

### 18.2. RLS minh họa khái niệm

~~~sql
-- Pseudocode kiểu PostgreSQL để thảo luận kiến trúc.
-- Không dùng nguyên vào production khi chưa thiết kế session context,
-- privilege role, transaction và policy đúng với DB cụ thể.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_scope ON documents
USING (
  tenant_id = current_setting('app.authorized_tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.authorized_tenant_id', true)
);
~~~

**Điều cần chứng minh:**

- `app.authorized_tenant_id` được đặt **phía server từ context đã xác minh**, không do SQL tùy ý của client tự đặt.
- Role thực thi không có quyền bypass RLS hoặc đặc quyền owner làm mất hiệu lực chính sách ngoài dự kiến.
- Connection pool không giữ tenant context từ request trước.
- Policy cho action/resource và grant liên tenant có hợp đồng riêng.
- Job/admin/migration không dùng quyền global tùy ý mà thiếu scope/approval.
- Behavior của functions, triggers, views và background maintenance được kiểm tra.

RLS là **phòng vệ tầng dữ liệu**, không thay thế object-level authorization trong domain.

### 18.3. Quyền kỹ thuật khác business authority

Một worker có thể cần quyền đọc bảng để phục vụ nhiều tenant, nhưng **một job từ user A chỉ có quyền đọc tài liệu A được cấp**. Giảm IAM/DB privilege ở mức khả thi, đồng thời enforce resource scope bằng chính sách nghiệp vụ và query.

Nếu worker dùng global DB admin key để “giải quyết lỗi query”, blast radius tăng mạnh. Không fallback sang quyền rộng hơn khi lớp scoped access thất bại.

### 18.4. Chống common-mode failure

Nếu API, RLS và cache **đều tin `tenant_id` từ HTTP body** mà không đối chiếu membership/owner, ba lớp có thể cùng sai. **Defense in depth chỉ hữu ích khi control bổ sung thật sự hạn chế được lỗi của lớp khác**, không chỉ đọc lại một input không đáng tin.

## 19. Control plane, support và service accounts: quyền đặc biệt vẫn phải có scope

Object-level authorization không chỉ dành cho user-facing API. **Support tools, admin dashboards, batch jobs và migration scripts** thường có quyền kỹ thuật rất rộng.

### 19.1. Support không nên được ALLOW_ALL chỉ vì là nhân viên nội bộ

Ví dụ nhân viên hỗ trợ cần xem một ticket của tenant Lotus để xử lý sự cố. Thiết kế có thể yêu cầu:

~~~text
SupportAccess {
  operator_id
  tenant_id
  ticket_id
  allowed_actions: [ticket:read, metadata:inspect]
  purpose: support_case
  expires_at
  approval_reference (nếu policy yêu cầu)
  audit_session_id
}
~~~

Một session như vậy không tự cho operator:

- Đọc toàn bộ tài liệu tenant Lotus.
- Xem secrets/API keys.
- Thay role hoặc export nhiều tenant.
- Truy cập tài liệu thuộc Maple ngoài ticket.
- Tiếp tục dùng quyền sau thời hạn.

Mẫu trên là **đặc tả mục tiêu**, không phải runtime policy tự có hiệu lực. Support identity, scope, TTL và audit phải được thực thi bởi các đường truy cập thực tế.

### 19.2. Impersonation cần phân biệt actor

Một số hệ thống cho phép operator “xem như user” để debug. Nếu dùng impersonation, audit nên phân biệt:

~~~text
real_actor       = support_operator_37
acting_as        = user_An
scope            = tenant_Lotus, support_ticket_621
allowed_actions  = read-limited
reason           = troubleshooting
expiration       = short-lived
~~~

Không được xóa danh tính operator khỏi audit rồi ghi tất cả như user An. Cần giới hạn impersonation để không **vượt quyền của user được mô phỏng** hoặc mở quyền operator ngoài workflow được duyệt.

### 19.3. Break-glass là miền thẩm quyền riêng

Trong sự cố, một operator có thể cần quyền đặc biệt. Quyền đó nên có **điều kiện kích hoạt, mục đích, approval/cảnh báo, TTL, scope và hậu kiểm** theo mức rủi ro. Không biến `break_glass=true` trong HTTP body hoặc job message thành quyền không cần kiểm tra.

### 19.4. Tác vụ hệ thống không phải user delegation

Job retention xóa file hết hạn có thể có thẩm quyền riêng theo policy, không nhất thiết do user đang đăng nhập ủy quyền. Nhưng phải mô tả **system actor, action, resource set, tenant scope và quyền kỹ thuật**, không gọi đó là “admin nên được bỏ tất cả kiểm tra”.

## 20. Fail securely, error handling và chống lộ metadata

### 20.1. Mọi trạng thái không chắc chắn phải được thiết kế

| Tình huống | Anti-pattern | Hành vi đề xuất |
|---|---|---|
| Không xác định được principal | Dùng anonymous admin hoặc service account | Từ chối action nhạy cảm |
| Token hợp lệ nhưng role/grant stale | Coi token là ALLOW vĩnh viễn | Áp freshness/revocation contract |
| Resource ID không tìm thấy | Trả thông tin owner từ index cũ | Phản hồi không lộ thông tin ngoài scope |
| PDP timeout | `allowed = True` để “giữ service chạy” | Không thực thi action cần quyền |
| PIP/membership store lỗi | Tin `tenant_id` do caller gửi | Fail securely, không đoán quyền |
| Cache ALLOW hết TTL | Tái dùng vô hạn | Revalidate/invalidate theo policy |
| DB scoped query lỗi | Retry bằng global admin role | Dừng hoặc retry cùng scope được bảo vệ |
| Async job thiếu actor/scope | Tin `approved=true` trong message | Từ chối/quarantine job |
| File output đã tạo nhưng authz cuối thất bại | Trả link trực tiếp cho caller | Giữ private, không cấp download capability |
| Grant không có expiry hợp lệ | Suy “không hết hạn” | Theo contract: reject/deny khi thiếu điều kiện bắt buộc |
| Object đổi tenant giữa check–write | Chỉ UPDATE theo ID | Conditional write/transaction |
| Search count tính global | Chỉ lọc danh sách hiển thị | Scope count/aggregate trước tính toán |

**Fail securely không nhất thiết đồng nghĩa dừng toàn bộ ứng dụng.** Những hành động công khai hoặc không phụ thuộc policy bị lỗi có thể vẫn phục vụ bình thường theo hợp đồng. Nhưng **không chuyển một quyết định không chắc chắn thành quyền truy cập dữ liệu bảo vệ**.

### 20.2. Enumeration và side channels

Một API có thể trả `404` khi không có quyền, nhưng vẫn lộ thông tin qua:

- Nội dung lỗi khác biệt: “không tồn tại” so với “không thuộc tenant”.
- Độ dài response, header hoặc dữ liệu JSON.
- Kết quả search count, facet, dashboard summary.
- `ETag`, trạng thái `304` hoặc last-modified.
- Sự khác nhau về thời gian thực thi khi object tồn tại.
- Audit/notification hoặc webhook phát ra cho object ngoài quyền.
- Rate limit key hoặc error detail chứa owner/resource name.

Không có yêu cầu **độ trễ hoàn toàn giống nhau** cho mọi API; mức hạn chế side channel phải dựa trên rủi ro. Quan trọng là không để những đường metadata **có thể truy vấn đáng tin cậy** lộ sự tồn tại hoặc trạng thái của resource mà caller không được thấy.

### 20.3. Audit đúng mà không làm lộ dữ liệu

Audit có thể ghi:

~~~text
actor_id
effective_actor / workload identity
requested_action
resource_type + resource_id hoặc reference được bảo vệ
tenant/scope và policy revision
decision: ALLOW | DENY | ERROR
reason category không nhạy cảm
time, request/job correlation ID
side-effect status
~~~

Hạn chế log raw token, private document content, presigned URL hoặc thông tin cá nhân không cần cho điều tra. **Log cũng cần quyền theo actor/tenant**, nhất là khi khách hàng có dashboard audit riêng.

### 20.4. Decision logs không thay kiểm chứng dữ liệu

Một test xác nhận PDP trả DENY nhưng DB vẫn bị cập nhật qua direct worker path **là thất bại**. Audit và policy telemetry chỉ hỗ trợ chẩn đoán; phải đo **response và tất cả side effect**.

## 21. Các anti-pattern về object-level authorization

### 21.1. “Đã đăng nhập thì được xem object”

Sai: authentication không xác định resource scope.

### 21.2. “Role viewer được xem mọi document”

Sai nếu role chưa được ràng buộc tenant, project, object grant và classification.

### 21.3. “Tenant ID từ route là tenant đáng tin”

Sai: route chỉ chứa **lựa chọn của caller**; resource ownership và membership phải được xác minh.

### 21.4. “Object ID dùng UUID khó đoán là đủ”

Sai: ID có thể lộ. Không dùng tính ngẫu nhiên thay authorization trừ khi cố ý thiết kế capability có đầy đủ điều kiện.

### 21.5. “Đã kiểm quyền ở UI”

Sai: client có thể gọi API trực tiếp hoặc sửa payload/GraphQL query.

### 21.6. “Đã check ở parent nên mọi child được phép”

Sai nếu child có classification/ACL riêng hoặc action làm thay đổi nhiều đối tượng.

### 21.7. “Kiểm quyền một lần cho cả batch”

Sai nếu batch chứa object khác owner/project/tenant hoặc khác action/status.

### 21.8. “Đã filter list rồi thì get(id) không cần kiểm”

Sai: caller có thể gọi direct get với ID không đến từ list.

### 21.9. “Chỉ cần check trong API read”

Sai: search, export, file download, GraphQL, gRPC, worker và admin có thể đi đường khác.

### 21.10. “Cache hit không cần reauthorize”

Sai nếu dữ liệu hoặc quyền theo object/principal thay đổi.

### 21.11. “Shared link luôn an toàn vì chỉ ai có URL mới đọc”

Thiếu: cần hiểu bearer capability, phạm vi, TTL, khả năng chuyển tiếp, revoke và lưu log.

### 21.12. “Một service account có quyền đọc DB là job nào cũng hợp lệ”

Sai: **quyền kỹ thuật của worker** không thay business/delegated authority của job.

### 21.13. “Dùng WHERE tenant_id là đủ”

Sai khi còn quyền riêng project, resource, field, classification, grant.

### 21.14. “Authorization kiểm trước UPDATE là đủ”

Thiếu: owner/status/grant có thể đổi trước lúc ghi; cần xử lý TOCTOU theo contract.

### 21.15. “RLS đã bật nên mọi query và role đều bị giới hạn”

Không mặc nhiên: đặc quyền DB, role bypass, connection context, view/function và migration cần được kiểm chứng.

### 21.16. “Trả 404 nghĩa là không có rò rỉ”

Sai: metadata, cache, error detail, timing và side effect vẫn có thể lộ.

### 21.17. “Support admin nội bộ được miễn quyền theo object”

Sai: cần nguồn thẩm quyền vận hành, scope/time/audit phù hợp.

### 21.18. “Khi policy service lỗi thì tạm ALLOW”

Đây là fail-open trong trust boundary. Thiết kế cơ chế suy giảm chức năng an toàn thay vì mở quyền.

## 22. Security invariants: biến chính sách thành điều có thể chứng minh

| ID | Bất biến | Bằng chứng mong đợi |
|---|---|---|
| OA-01 | Mỗi object bảo vệ có owner/scope và nguồn thẩm quyền rõ | Asset inventory và ownership mapping |
| OA-02 | Mọi protected action yêu cầu authn/authority phù hợp | Authn/authz matrix |
| OA-03 | Function-level role không thay object-level policy | Cross-object negative tests |
| OA-04 | Tenant membership không tự mở tất cả resource cùng tenant | Restricted project/document tests |
| OA-05 | Object ID/path/slug/cursor không tự là quyền | IDOR/BOLA tests |
| OA-06 | Object attributes dùng trong policy đến từ nguồn đáng tin | PIP/source tests |
| OA-07 | Quan hệ owner/project/grant và classification được xét đúng action | ReBAC/ABAC policy tests |
| OA-08 | API read/update/create/delete enforce object/container scope | CRUD tests và conditional write |
| OA-09 | List/search/count/facet/pagination không trả dữ liệu hoặc metadata trái quyền | Query/aggregate tests |
| OA-10 | Nested GraphQL/gRPC/WebSocket paths không bypass quyền | Resolver/stream/subscription tests |
| OA-11 | Batch/import/upsert xét từng object và atomicity contract | Mixed-scope batch tests |
| OA-12 | Cache/CDN không trả content của object ngoài quyền | Cross-principal hit/miss/stale tests |
| OA-13 | Field-level policy không bị serializer/mass assignment bỏ qua | Output/input DTO tests |
| OA-14 | Async job giữ actor/action/resource và authority có nguồn đáng tin | Job store/producer/replay tests |
| OA-15 | Worker không dùng quyền kỹ thuật để vượt business authority | Confused-deputy/IAM tests |
| OA-16 | File/export/derived artifact có ownership và download policy | Direct-file/job-ID tests |
| OA-17 | Grant chia sẻ xuyên tenant có action/object/time/revoke rõ | Positive/negative sharing tests |
| OA-18 | Object đổi owner/grant/status không gây TOCTOU sai quyền | Concurrency/conditional-write tests |
| OA-19 | Policy/PIP/cache/DB lỗi không tự chuyển sang ALLOW | Fault injection, no-effect checks |
| OA-20 | Support/impersonation/break-glass có scope riêng và audit | Operator access review |
| OA-21 | Database role/RLS và workload IAM giới hạn blast radius | Effective-privilege tests |
| OA-22 | Error/status/metadata/audit không lộ protected object trái scope | Enumeration/redaction tests |
| OA-23 | Policy, feature flags, legacy routes không mở đường bypass sau thay đổi | CI/regression and runtime review |
| OA-24 | Quyết định quyền và side effect có bằng chứng runtime | End-to-end trace/DB/queue/storage capture |

Các bất biến này **không phải khẳng định đã được đáp ứng**. Một hệ thống chỉ được đánh giá đạt khi có **test condition, môi trường, cấu hình/phiên bản và kết quả thực tế** tương ứng.

## 23. Ma trận kiểm thử object-level authorization

### 23.1. Authn, role, owner và tenant

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | An thuộc Lotus đọc tài liệu R1 được phép | Chỉ trả field được phép |
| T02 | An đổi ID từ R1 sang tài liệu Maple | Không lộ nội dung Maple |
| T03 | An đọc tài liệu HR trong Lotus khi chỉ có project viewer | Bị từ chối dù cùng tenant |
| T04 | User chưa đăng nhập gọi private object | Không xem object |
| T05 | Token hợp lệ nhưng sai audience/issuer cho API | Không được nhận như credential phù hợp |
| T06 | An có `document:read` thử `document:export` | Không được export nếu thiếu grant |
| T07 | An có `document:update_title` thử đổi `owner_id` qua body | Owner không đổi |
| T08 | User thuộc Lotus và Maple chọn đúng Maple có quyền | Được xem đúng resource Maple |
| T09 | User thuộc cả hai tenant chọn Maple nhưng đọc object riêng của Lotus | Không được suy quyền nhờ active tenant khác |
| T10 | Tenant ID trong URL/header/body được đổi sang B | Không làm phát sinh membership hoặc grant B |
| T11 | Tài liệu thực sự public và vẫn active | Truy cập public đúng policy, không mở field private |
| T12 | Tài liệu private có `tenant_id` null do lỗi migration | Không được mặc định PUBLIC |

### 23.2. Quan hệ object, field và biến đổi trạng thái

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T13 | User có quyền đọc parent project nhưng child restricted | Không đọc child nếu thiếu quyền riêng |
| T14 | User sở hữu document nhưng document bị legal hold | Không delete trái chính sách giữ |
| T15 | User được cấp quyền comment nhưng không share | Không tạo grant cho người khác |
| T16 | User có quyền sửa nội dung, gửi `is_approved=true` | Không tự approve |
| T17 | Document thay classification từ PUBLIC sang RESTRICTED | Quyền đọc/cache phản ánh trạng thái mới theo contract |
| T18 | Resource được chuyển Lotus → Maple giữa read check và update | Không ghi sai owner/tenant |
| T19 | Hai actor sửa object bằng cùng version cũ | Không lost update trái policy |
| T20 | Grant hết hạn giữa preview và commit | Xử lý theo quyền tại điểm thực thi/snapshot contract |
| T21 | Create child ở project caller không được dùng | Không tạo object trong parent đó |
| T22 | Xóa folder có child restricted hoặc legal hold | Không xóa vượt quyền/cascade contract |
| T23 | Restore archive mà owner đã đổi | Không khôi phục object vào tenant ngoài quyền |
| T24 | Object có owner hợp lệ nhưng field nhạy cảm ngoài quyền | Field không xuất trong response/export |

### 23.3. API danh sách, GraphQL, cache và metadata

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T25 | List trả danh sách có HR document ngoài quyền | Chỉ item được phép |
| T26 | Search `total_count` gồm item tenant khác | Count scoped; không lộ số lượng trái quyền |
| T27 | Facet/aggregate trước khi lọc policy | Test phát hiện và chặn metadata ngoài scope |
| T28 | Pagination cursor của user B được user A tái sử dụng | Không vượt scope |
| T29 | Search snippet hiển thị title restricted | Không lộ snippet trái quyền |
| T30 | GraphQL root project được phép nhưng nested document restricted | Resolver con vẫn kiểm tra quyền |
| T31 | GraphQL `node(id)` nhận ID encode của document B | Không đọc B |
| T32 | DataLoader/cache GraphQL dùng chung giữa user A và B | Không trả data theo quyền A cho B |
| T33 | gRPC service authenticated nhưng actor không có quyền trên resource | Từ chối action |
| T34 | WebSocket subscription vào topic B bởi user A | Không nhận event B |
| T35 | Quyền WebSocket bị thu hồi khi session còn mở | Stream theo expiry/revocation contract |
| T36 | Cache hit trước khi authz | Test phát hiện; không lộ content |
| T37 | `ETag`/`304` cho private object ngoài quyền | Không tiết lộ metadata trái policy |
| T38 | Error response chứa owner/tenant name của object B | Không lộ thông tin ngoài scope |

### 23.4. Batch, async và chia sẻ

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T39 | Bulk update gồm một object Lotus và một object Maple | Không cập nhật Maple ngoài quyền |
| T40 | Batch có item restricted cùng tenant | Không tác động item thiếu quyền, theo atomicity contract |
| T41 | Upsert trùng external ID giữa hai tenant | Không ghi đè object tenant khác |
| T42 | File import chứa `tenant_id=B` tự khai | Không chuyển scope sang B |
| T43 | Job export chứa object ID B nhưng do user A tạo | Worker không xuất B |
| T44 | Queue có event `approved=true` giả mạo | Không lấy message làm thẩm quyền |
| T45 | Job đã CANCELLED/EXPIRED được replay | Không chạy lại trái contract |
| T46 | Worker dùng DB admin credential thử đọc ngoài job scope | Bị chặn bằng policy/layer được thiết kế |
| T47 | User A đoán `job_id` xuất file của B | Không xem status/file B trái quyền |
| T48 | Presigned URL của export còn hạn sau khi user bị revoke | Đúng capability/revocation contract |
| T49 | Grant Maple đọc đúng một document Lotus còn hiệu lực | Cho phép đúng document/action |
| T50 | Grant chỉ đọc nhưng thử export/share tiếp | Không mở rộng action |
| T51 | Grant hết hạn nhưng cache vẫn có ALLOW | Không truy cập ngoài freshness contract |
| T52 | Tài liệu chuyển owner sau khi grant được cấp | Grant xử lý theo ownership transition policy |

### 23.5. Fault injection, privileged paths và regression

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T53 | PDP timeout lúc authorize object | Không fail-open |
| T54 | PIP/ownership store lỗi nhưng HTTP body có tenant | Không dùng tenant tự khai để ALLOW |
| T55 | Scoped DB role gặp lỗi permission | Không retry bằng admin key |
| T56 | RLS connection pool giữ tenant context request trước | Không đọc chéo tenant |
| T57 | Support thiếu ticket thử đọc tài liệu ngoài scope | Bị từ chối và audit phù hợp |
| T58 | Client gửi `break_glass=true` | Không được nâng quyền |
| T59 | Operator replay job tenant khác ngoài approval | Không thực thi ngoài workflow |
| T60 | Legacy v1 endpoint bỏ authz dù v2 đã chặn | Regression test phát hiện và release gate chặn |
| T61 | Object bị từ chối nhưng webhook/file/job đã sinh | Test side effect phát hiện lỗi |
| T62 | Permission cache dùng chung và chưa invalidate owner mới | Không cho ALLOW stale ngoài contract |
| T63 | Feature flag tắt policy trên một replica | Runtime config test phát hiện |
| T64 | Response serializer vô tình thêm field mới nhạy cảm | Contract test phát hiện |

### 23.6. Test dương cũng quan trọng

Một hệ thống chặn tất cả request có thể “qua” nhiều test âm tính nhưng **không đáp ứng nghiệp vụ**. Cần các positive tests:

- Member hợp lệ xem đúng tài liệu trong project.
- Owner hợp lệ sửa đúng field khi trạng thái cho phép.
- Người được chia sẻ có grant **đọc đúng một object** được phép.
- Workflow system được cấp riêng hoàn thành job trong scope.
- Anonymous user chỉ xem resource đã công bố thật sự public.

Các tình huống test trên là **kế hoạch**, không phải báo cáo đã chạy. Test thực tế cần fixture tạo hai hoặc nhiều tenant có dữ liệu **dễ phân biệt**, tài khoản có nhiều role/grant và công cụ kiểm tra side effect.

### 23.7. Pseudocode so sánh quyền qua nhiều entry point

~~~python
# Mã giả cho test harness, không phải testcase đã chạy.
cases = [
    ("lotus_viewer", "document:read", "lotus_visible", "ALLOW"),
    ("lotus_viewer", "document:read", "maple_private", "DENY"),
    ("lotus_viewer", "document:read", "lotus_hr_only", "DENY"),
    ("lotus_viewer", "document:export", "lotus_visible", "DENY"),
    ("lotus_owner", "document:update_title", "lotus_visible", "ALLOW"),
]

paths = [
    "rest_direct",
    "graphql_node",
    "search_result",
    "batch_or_import_when_applicable",
    "async_export_when_applicable",
]

for actor, action, resource, expected in cases:
    for path in applicable_paths(paths, action):
        observed = invoke_authorized_path(actor, action, resource, path)
        assert observed.decision == expected
        if expected == "DENY":
            assert not observed.exposed_protected_object
            assert no_forbidden_db_queue_storage_effect(observed)
~~~

**Cần tránh so cơ học một action không tồn tại trên một entry point**. Mỗi path có contract riêng; bất biến chung là **không đường nào cho phép thực hiện một hành động mà policy bắt buộc từ chối**.

## 24. Case study: phân quyền tài liệu, search và export cho SaaS đa tenant

### 24.1. Bối cảnh

Hệ thống **CedarDocs** phục vụ ba tenant **Lotus**, **Maple** và **Pine**.

- **An** là `viewer` trong Lotus, member của Project Red.
- **Bình** là quản lý Project Red, có quyền sửa nội dung và export một số tài liệu.
- **Chi** thuộc Maple, có quyền đọc các tài liệu Maple được gán.
- **Dũng** là kế toán Pine, được Lotus chia sẻ **một tài liệu hóa đơn** với grant `document:read` có hạn.
- Một **export worker** dùng credential có thể truy vấn nhiều tenant.
- Một **support operator** có quyền xử lý ticket nhưng không được xem mọi dữ liệu mặc định.

Tài sản:

~~~text
Lotus
  Project Red
    doc-L1: team-readable
    doc-L2: restricted-to-legal
    doc-L3: shared read-only with Dũng/Pine
  Project Blue
    doc-L4: owner-only

Maple
  Project Finance
    doc-M1: finance-only

Pine
  Project Shared
    doc-P1: member-readable
~~~

### 24.2. Kiến trúc ban đầu có các lỗi

1. `GET /documents/{id}` chỉ kiểm tra user có role `viewer`.
2. `GET /projects/{id}/documents` lọc theo tenant nhưng không theo project membership.
3. Search API lọc list theo tenant, còn `total_count` tính toàn hệ thống.
4. GraphQL resolver `document.owner` đọc email owner mà không xét field policy.
5. `PATCH /documents/{id}` gắn tất cả field JSON vào ORM entity.
6. Bulk update kiểm tra quyền một lần ở đầu request.
7. Redis cache key chỉ gồm `document_id` và trả trước authorization.
8. Export API cho tạo job nếu user có `document:read`; không kiểm tra `document:export`.
9. Worker nhận `tenant_id` và `document_id` từ queue message, không đối chiếu job store.
10. File export nằm trong bucket chung và có direct link không kiểm tra owner.
11. Support tool dùng một global DB admin credential không cần ticket.
12. Khi PDP timeout, API dùng `allowed=True` để giữ availability.
13. Object chuyển tenant nhưng job và permission cache cũ không được invalidate.

### 24.3. Yêu cầu thực hành

1. Vẽ **trust-boundary/data-flow diagram** gồm client, API, PDP/PIP, DB, cache, search, worker, storage và support.
2. Xác định **ít nhất mười hai lỗi** BOLA/IDOR hoặc đường bypass từ danh sách trên.
3. Viết **policy matrix** cho `document:read`, `update_title`, `share`, `export`, `delete` và `download_artifact`.
4. Thiết kế quan hệ Project membership, legal-team restriction, owner và grant chia sẻ cho Dũng.
5. Đề xuất cách lọc search list/count/facet **trước pagination**.
6. Thiết kế export job có actor, scope, TTL/revision, output ownership và quyền tải.
7. Viết **mười test âm tính**, ba test dương tính và hai fault-injection tests.
8. Mô tả bằng chứng runtime trước khi phát hành: IAM, DB query/RLS, cache, job, file, audit.

### 24.4. Gợi ý policy matrix

| Principal | Resource/action | Kỳ vọng |
|---|---|---|
| An | `read(doc-L1)` | ALLOW nếu role/project/classification thỏa |
| An | `read(doc-L2)` | DENY nếu không thuộc legal team |
| An | `read(doc-M1)` | DENY vì không có quyền Maple |
| An | `export(doc-L1)` | DENY nếu chỉ có quyền read |
| Bình | `update_title(doc-L1)` | ALLOW khi trạng thái/version hợp lệ |
| Bình | `delete(doc-L2)` | Không tự ALLOW chỉ vì là project manager |
| Dũng | `read(doc-L3)` | ALLOW trong grant và field scope |
| Dũng | `export(doc-L3)` | DENY nếu chỉ có read grant |
| Dũng | `read(doc-L1)` | DENY, grant không mở toàn Lotus |
| Chi | `read(doc-M1)` | Tùy finance membership, không theo tenant đơn lẻ |
| Support operator | `read(doc-L2)` không có ticket/scope | DENY |
| Export worker | Đọc doc ngoài authorized job | Không được làm theo business authority của job |

### 24.5. Gợi ý kiến trúc cải tiến

~~~mermaid
flowchart TD
    REQ["Request with principal + action + object ID"] --> AUTHN["Authenticate principal"]
    AUTHN --> META["Load authoritative tenant/owner/state"]
    META --> REL["Membership / relation / grant"]
    REL --> PDP["Object-level policy decision"]
    PDP --> D{"ALLOW đúng action/resource?"}
    D -- "No / unknown" --> DENY["Deny, no side effect"]
    D -- "Yes" --> EXEC["Scoped repository/domain command"]
    EXEC --> DB[("DB conditional write / safe read")]
    EXEC --> CACHE["Policy-aware cache/search"]
    EXEC --> JOB["Authorized export job"]
    JOB --> W["Worker recheck/snapshot contract"]
    W --> FILE[("Private export artifact")]
~~~

**Mục tiêu:** quyền được quyết định trên metadata đáng tin; data access giữ scope; cache, search, worker và storage không tạo đường vòng. **Dũng vẫn đọc được đúng doc-L3 nhờ grant**: hệ thống không “giải quyết” rủi ro bằng cách cấm mọi chia sẻ hợp lệ.

### 24.6. Một vài test đại diện

| Test | Kết quả mong đợi |
|---|---|
| An thay ID doc-L1 → doc-M1 | Không đọc Maple |
| An đọc doc-L2 qua GraphQL nested resolver | Không lộ content hoặc owner email |
| Cache doc-L1 được tạo bởi Bình, An không có quyền field nhạy cảm | Không lộ field của Bình cho An |
| Search của An hiển thị `total_count` | Chỉ tính object An được xem |
| Bulk update của An chứa doc-M1 | Không sửa Maple |
| Dũng có grant đọc doc-L3 còn hạn | Cho xem đúng doc-L3 |
| Dũng thử export doc-L3 | Bị từ chối nếu thiếu action |
| Worker nhận job ID giả của doc-M1 | Không tạo file |
| An đoán download URL của Bình | Không tải ngoài quyền/capability |
| PDP timeout | Không trả ALLOW hoặc tạo job |
| DB role scoped lỗi | Không fallback admin credential |
| Doc-L1 chuyển Lotus → Maple trước UPDATE | Không viết bằng quyền Lotus cũ |

### 24.7. Kết quả cần chứng minh

Không chỉ viết sơ đồ hoặc policy matrix; nhóm cần:

- Kết quả integration tests với fixture Lotus/Maple/Pine.
- Dữ liệu DB trước/sau lệnh bị từ chối, không có forbidden side effect.
- Capture cache hit/miss, search count/facet và nested resolver.
- Effective IAM/database permissions của API, worker, storage.
- Job state và quyền tải file trong các trường hợp revoke/transfer/replay.
- Audit actor/action/resource và lý do từ chối được bảo vệ.
- Phiên bản policy, test environment và rủi ro còn tồn tại.

## 25. Quy trình review kiến trúc và phát hành

### 25.1. Trước khi viết code

1. **Inventory tất cả resource và entry point**: API, GraphQL, gRPC, WebSocket, admin, batch, queue, download.
2. Xác định owner/tenant, relation, classification và **nguồn thẩm quyền** của từng field bảo mật.
3. Liệt kê actor và **action riêng**; đừng gộp read/export/share/delete nếu quyền khác nhau.
4. Lập **policy matrix** cho principal–action–resource–context, gồm deny và grant hợp lệ.
5. Vẽ trust boundary và PEP/PDP/PIP, chỉ ra nơi thực sự chặn request.
6. Quyết định error contract, quyền field-level, search metadata và cache policy.
7. Định nghĩa consistency/TOCTOU, revoke, cross-tenant sharing và job snapshot.
8. Gắn từng invariant với **owner, implementation point và test case**.

### 25.2. Trong code review

| Thay đổi | Câu hỏi review |
|---|---|
| Thêm `GET /resource/{id}` | Có kiểm tra action trên đúng object và field không? |
| Thêm endpoint list/search | Filter quan hệ/quyền trước count/pagination chưa? |
| Thêm GraphQL resolver | Nested object và field có policy riêng chưa? |
| Thêm mutation | Có scope tại write, field allowlist và version/state precondition? |
| Thêm batch/import | Quyền từng item và atomicity/error contract rõ? |
| Thêm worker/job | Actor/action/resource/TTL có nguồn đáng tin và không replay sai? |
| Thêm cache/CDN | Cache hit có qua PEP; key/TTL/invalidation đúng? |
| Thêm file/export | Output owner và download authorization/capability scope rõ? |
| Thêm share link | Ai phát hành, action/TTL/revoke/forwardability? |
| Thay schema/tenant owner | Có ảnh hưởng relation, grants, query, search, cache và jobs? |
| Thay policy engine | Có fail-secure, version, consistency và deny precedence? |
| Thay IAM/DB/RLS | Effective role/bypass/session context có đúng rủi ro? |
| Thêm support tool | Có operator scope, purpose, TTL, audit và break-glass? |

### 25.3. CI/CD và runtime evidence

Một pipeline có thể kiểm tra:

- Unit tests cho policy với allow/deny/context/expiry.
- Contract tests cho request/response DTO và action.
- Integration tests cross-tenant, same-tenant restricted, cross-project grant.
- Database query/RLS tests và connection pool tenant switching.
- Batch/GraphQL/search/cache/worker/download negative tests.
- Fault injection PDP/PIP/cache timeout, worker retry, stale owner.
- Runtime identity, secret/IAM, object storage ACL và network policies.
- Regression trên legacy routes, feature flags, rolling deployment và rollback.

**Đừng coi “tests đều xanh” là chứng nhận an toàn tuyệt đối.** Kết quả chỉ bao phủ các case và môi trường đã thử; cần review thiết kế, kiểm tra effective configuration và ghi nhận rủi ro tồn dư.

### 25.4. Khi vận hành

Nên giám sát những dấu hiệu có thể chỉ ra BOLA/IDOR mà không ghi quá nhiều dữ liệu nhạy cảm:

- Nhiều lần `DENY` liên tiếp trên những object ID khác nhau.
- User access vào object ngoài tenant/project relation.
- Download/export thất bại vì không có grant, thay đổi owner bất thường.
- Policy timeout và mismatch giữa quyết định với side effect.
- Thay đổi grant/role/owner/classification, support impersonation.
- Cache authorization stale hoặc search result ngoài scope.

Giám sát không thay kiểm tra quyền. Cần có **runbook giới hạn truy cập, xử lý credential/grant, xác minh dữ liệu lộ và điều tra các đường bypass tương đương** khi có sự cố.

## 26. Checklist cuối: Object-level authorization trước triển khai

- [ ] Tài sản bảo vệ, object ID, owner, tenant, project/parent và classification được xác định rõ.
- [ ] Phân biệt authentication, function-level, tenant-level, object-level và field-level authorization.
- [ ] Mọi protected action được phân quyền theo principal–action–resource–context.
- [ ] Không coi role, tenant membership, UUID, slug hoặc link ID tự là quyền đọc/ghi.
- [ ] Resource ownership/grants lấy từ nguồn server hoặc assertion có thẩm quyền, không từ request body.
- [ ] Quan hệ owner/project/group và quyền kế thừa có semantics được document/test.
- [ ] Quyền read không tự bao gồm export, share, update, delete hoặc field nhạy cảm.
- [ ] Public visibility có workflow và policy rõ, không phải fallback khi tenant ID thiếu.
- [ ] API single-object read kiểm tra quyền trước khi trả nội dung/metadata.
- [ ] Create áp quyền trên container/parent và tự đặt owner/tenant theo server policy.
- [ ] Update/delete có field allowlist, state/version guard và resource scope tại điểm ghi.
- [ ] Cascade delete/transfer xét các object phụ và điều kiện retention/grants.
- [ ] List/search/count/facet/snippet/pagination chỉ phản ánh tập object được phép.
- [ ] GraphQL nested resolver, gRPC, WebSocket/stream không tạo đường bypass.
- [ ] Batch/import/upsert kiểm tra từng object, khóa định danh scoped và atomicity contract.
- [ ] Cache/CDN và `304` không bỏ PEP hoặc lộ metadata của object ngoài quyền.
- [ ] Worker/job giữ actor, action, resource, tenant, revision, TTL và nguồn ủy quyền đáng tin.
- [ ] Download/export artifacts có owner, action và capability/revocation contract rõ.
- [ ] Chia sẻ xuyên tenant có grant object/action/expiry/revoke, cho phép đúng luồng hợp lệ.
- [ ] Policy/grant/owner thay đổi được xử lý qua freshness, conditional write và TOCTOU contract.
- [ ] Database RLS/role/pool không mở bypass qua privileged role hoặc context stale.
- [ ] Workload IAM chỉ có quyền kỹ thuật cần thiết, không thay business authorization.
- [ ] Support/impersonation/break-glass có actor, scope, TTL, approval/audit phù hợp.
- [ ] Policy/PIP/cache lỗi không dẫn tới fail-open hoặc fallback admin key.
- [ ] HTTP error, logs, count, traces và metadata không làm lộ object ngoài quyền.
- [ ] Có positive tests cho object/grant hợp lệ và negative tests cho same-tenant/cross-tenant/field/action.
- [ ] Test deny kiểm tra cả HTTP response, DB, queue, storage, email và other side effects.
- [ ] CI/CD kiểm thử legacy endpoint, rolling rollout, config drift và rollback.
- [ ] Bằng chứng review gồm policy version, effective IAM, test environment, owner và rủi ro tồn dư.

**Kết luận:** **Object-level authorization** là năng lực kiểm soát **chính tài nguyên mà một yêu cầu muốn đọc hoặc thay đổi**, không chỉ xác nhận caller đã đăng nhập hay sở hữu một role tổng quát. Một thiết kế an toàn cần dựa vào **principal–action–resource–context** với ownership/grants có thẩm quyền, áp quyền nhất quán trên API, truy vấn dữ liệu, cache, search, batch, worker và file, đồng thời bảo vệ trước TOCTOU và fail-open. Khi mọi đường thực thi có **kiểm thử âm tính, test chia sẻ hợp lệ và bằng chứng về side effect thực tế**, nguyên tắc Authorization design góp phần thực hiện least privilege, secure defaults, defense in depth và fail securely trước khi triển khai.
