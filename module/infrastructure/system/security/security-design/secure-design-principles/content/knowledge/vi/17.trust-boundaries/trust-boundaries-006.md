# Boundary giữa tenant: xác định và bảo vệ ranh giới tin cậy trong hệ thống đa tenant

## 1. Vì sao ranh giới giữa tenant là một quyết định kiến trúc?

**Tenant** là một phạm vi khách hàng, tổ chức hoặc đơn vị sở hữu dữ liệu và quyền trong hệ thống **multi-tenant**. Nhiều tenant có thể dùng chung một giao diện, một cụm ứng dụng, database, hàng đợi, bộ nhớ đệm hay kho lưu trữ. Khi dùng chung hạ tầng, hệ thống phải đảm bảo dữ liệu và thao tác thuộc tenant A **không tự động trở thành tài nguyên của tenant B**.

**Boundary giữa tenant (tenant trust boundary)** là ranh giới phân biệt **miền thẩm quyền** của các tenant: ai có thể tạo, xem, thay đổi, xuất và chia sẻ tài nguyên nào, bằng bằng chứng và chính sách nào. Ranh giới này thường là **logic**, không nhất thiết trùng với một máy chủ, subnet, container hoặc database.

Ví dụ, Alice là thành viên của tenant A trong một SaaS quản lý báo cáo. Alice gửi:

~~~http
GET /api/tenants/B/reports/rpt-814 HTTP/1.1
Authorization: Bearer <token-gia-lap>
~~~

Đường dẫn chứa chữ `B` không làm Alice trở thành thành viên B. Ngay cả khi token hợp lệ, ứng dụng vẫn phải xác minh **membership/grant của Alice**, tenant thực của báo cáo, hành động `report:read` và những điều kiện bổ sung.

Trong module **Secure Design Principles**, phân tích boundary giữa tenant là cách vận dụng:

- **Least privilege:** mọi người dùng và workload chỉ có quyền với đúng tenant, tài nguyên và hành động được cấp.
- **Secure defaults:** thiếu tenant context, thiếu quyền hoặc không có bằng chứng chia sẻ thì mặc định không được truy cập.
- **Defense in depth:** kết hợp kiểm tra chính sách ở API/worker với điều kiện tenant ở database, cache và storage.
- **Fail securely:** policy hoặc thông tin sở hữu không xác minh được thì không được đoán tenant hoặc trả dữ liệu cũ để duy trì tốc độ.
- **Complete mediation và non-bypassability:** mọi đường API, batch, queue, export, file tải về và quản trị phải tuân thủ chính sách tương ứng.
- **Attack surface reduction:** không mở đường truy cập dữ liệu nội bộ, tài khoản đa tenant hoặc kênh vận hành không cần thiết.

**Mục tiêu học tập:** người học có thể **vẽ tenant trust boundary**, chỉ ra nguồn thẩm quyền của tenant context, phân tích luồng vượt ranh giới hợp lệ và trái phép, đánh giá rủi ro của hạ tầng dùng chung, và thiết kế test có thể kiểm chứng trước triển khai.

## 2. Tenant boundary là ranh giới thẩm quyền, không phải tên thư mục

Không nên đồng nhất một tenant với mỗi schema, hostname hay cột dữ liệu. Những cách phân vùng đó có thể là **control hỗ trợ**, nhưng ranh giới bảo mật nằm ở **chính sách và khả năng thực thi**.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Tenant identity** | Định danh không mơ hồ của tổ chức/phạm vi sở hữu | `tenant_A`, `tenant_B` |
| **Principal** | Người dùng hoặc workload có danh tính xác thực | Alice, `report-export-worker` |
| **Membership** | Quan hệ principal thuộc một tenant với role/grant được cấp | Alice là `viewer` của A |
| **Active tenant context** | Tenant được chọn cho thao tác hiện tại, phải có quyền tương ứng | Alice chọn A trên giao diện |
| **Resource ownership** | Tenant hoặc tập bên liên quan có thẩm quyền với đối tượng | Báo cáo `rpt-814` thuộc B |
| **Action** | Thao tác cần quyết định quyền | `report:read`, `report:export`, `user:invite` |
| **Grant chia sẻ** | Ủy quyền có phạm vi để một principal/tenant khác truy cập | A cho B đọc đúng một báo cáo trong 7 ngày |
| **Tenant boundary** | Tập quy tắc kiểm soát mọi luồng qua miền thẩm quyền | Không đọc báo cáo B nếu chỉ có membership A |
| **Isolation mechanism** | Công cụ thực thi một phần boundary | Tenant-scoped SQL, RLS, IAM, bucket policy |

### 2.1. “Có một tenant_id” chưa đủ

Một ứng dụng có thể thêm `tenant_id` vào mọi bảng nhưng vẫn bị rò khi:

- API truy vấn theo ID mà quên lọc tenant.
- Dữ liệu của A xuất hiện trong cache chung với key chỉ gồm URL.
- Search index chứa nhiều tenant, nhưng facet và `total_count` tính trước khi áp quyền.
- Worker xuất dữ liệu dùng tài khoản có quyền toàn cục và tin `tenant_id` trong message.
- Tệp kết quả lưu vào bucket có URL đọc trực tiếp không được kiểm soát.
- Công cụ hỗ trợ hoặc backfill script truy cập bằng quyền rộng, không ghi audit.

Tenant boundary vì vậy phải được mô tả như một **bất biến xuyên suốt các đường dữ liệu**, không phải một trường schema.

### 2.2. Phân biệt isolation với chia sẻ được cấp phép

Trong sản phẩm B2B, một người dùng có thể thuộc nhiều tenant; một khách hàng có thể cho đối tác kế toán đọc một báo cáo. **Cô lập đúng không có nghĩa cấm mọi hoạt động liên tenant**, mà là:

1. Không có quyền mặc định xuyên tenant.
2. Mọi luồng xuyên tenant hợp lệ phải dựa vào **grant/chính sách tường minh**.
3. Grant phải giới hạn **subject, source tenant, resource, action, thời hạn và điều kiện sử dụng** theo nhu cầu.
4. Thu hồi và audit phải có hợp đồng rõ ràng.

Một grant `report:read` trên một báo cáo B không tự cấp `report:export` hoặc quyền đọc toàn bộ tenant B.

## 3. Các dạng boundary thường xuất hiện trong SaaS

Ranh giới giữa tenant tồn tại ở nhiều lớp; cần phân biệt **vị trí lưu dữ liệu** với **nguồn quyết định thẩm quyền**.

### 3.1. Boundary tại identity và tenant context

Một phiên đăng nhập có thể đại diện cho Alice, nhưng không tự chỉ ra Alice được phép hành động trong mọi tenant. Khi Alice chuyển từ A sang B, hệ thống phải kiểm tra membership/grant tương ứng, không chỉ đổi một biến giao diện.

### 3.2. Boundary tại domain/resource

Một tài liệu có `tenant_id=A` nhưng thuộc dự án riêng, chỉ người trong nhóm tài chính mới xem được. Kiểm tra “người dùng thuộc A” chỉ là **điều kiện cần**, không đủ cho mọi resource. Boundary giữa tenant đi cùng **object-level authorization** và quyền theo classification.

### 3.3. Boundary tại hạ tầng dùng chung

Database, queue, Redis, CDN, log và backup có thể chứa thông tin từ nhiều tenant. **Dùng chung không đồng nghĩa có quyền đọc chung.** Những component này phải có scope, danh tính workload và biện pháp hạn chế blast radius.

### 3.4. Boundary tại control plane

Nhóm vận hành có thể tạo tenant, chuyển dữ liệu, sửa mapping, khôi phục backup hoặc cấp quyền support. Đây là những hoạt động **định hình ranh giới tenant** và thường có mức rủi ro cao hơn một yêu cầu đọc thông thường.

### 3.5. Boundary theo thời gian

Tại `t0` Alice được phép truy cập tài liệu A; tại `t1` quyền bị thu hồi hoặc tài liệu được chuyển sang tenant B. Cache, job đang chờ, URL ký sẵn và snapshot cũ phải được xử lý theo **hợp đồng hiệu lực quyền**. Không được ngầm coi một quyết định ban đầu là quyền vĩnh viễn.

## 4. Vẽ sơ đồ boundary: ai đi qua đâu và với quyền gì?

Giả sử hệ thống báo cáo nhiều tenant có client, gateway, report service, policy store, database, cache, export worker, object storage và ứng dụng support.

~~~mermaid
flowchart LR
    UA["User tenant A"] --> GW["Gateway"]
    UB["User tenant B"] --> GW
    GW --> API["Report API / authorization"]
    API --> POLICY[("Membership + policy + grants")]
    API --> DB[("Shared DB: tenant ownership")]
    API --> CACHE[("Shared cache: scoped entries")]
    API --> JOB[("Export job store")]
    JOB --> WORKER["Export worker"]
    WORKER --> DB
    WORKER --> STORAGE[("Private report storage")]
    UA --> DOWNLOAD["Download API"]
    UB --> DOWNLOAD
    DOWNLOAD --> STORAGE
    SUPPORT["Support/operator"] --> CONTROL["Control plane"]
    CONTROL --> POLICY
    CONTROL --> DB
~~~

Sơ đồ thể hiện **các luồng dự kiến**; nó chưa chứng minh quyền thực tế được cưỡng chế. Mỗi mũi tên cần được xét hai câu hỏi: **nguồn có thể tin đến đâu?** và **component nhận được phép thực hiện điều gì?**

| Luồng | Ranh giới tin cậy | Điều kiện cần |
|---|---|---|
| User → gateway | Internet → thành phần nhận request | Xác thực danh tính; token đúng mục đích/hiệu lực |
| Gateway → API | Kênh phía trước → domain service | Chặn giả mạo forwarded identity, không mở direct bypass |
| API → policy | Request context → nguồn thẩm quyền | Membership, grant, action, resource thuộc scope đúng |
| API → DB | Logic nghiệp vụ → dữ liệu chung | Query và quyền DB theo tenant/resource |
| API → cache | Quyết định quyền → trạng thái dùng chung | Key/value đúng scope, kiểm tra quyền khi trả |
| API → job | Yêu cầu người dùng → tác vụ trì hoãn | Actor và tenant/resource được xác minh, job bất biến |
| Job → worker | Message trong queue → workload có quyền | Producer/job state/authorization được kiểm chứng |
| Worker → storage | Workload → tệp nhiều tenant | IAM tối thiểu, object key/scope chính xác |
| Download API → storage | Người tải → kết quả đã xuất | Quyền tải hiện hành hoặc capability có giới hạn |
| Support → control plane | Đặc quyền vận hành → tài sản tenant | Scope, approval, thời hạn, audit và kiểm soát thay đổi |

**Bài tập thiết kế nhanh:** mỗi khi thêm một con đường mới, chẳng hạn `/reports/preview` hoặc export từ GraphQL, phải đặt nó vào sơ đồ. Nếu con đường có thể trả dữ liệu mà không đi qua những điều kiện bảo mật cần thiết, đó là ứng viên bypass boundary.

## 5. Xây dựng tenant context từ nguồn đáng tin

### 5.1. Chọn tenant không đồng nghĩa được cấp quyền tenant

Các nguồn thường xuất hiện:

| Giá trị | Có thể dùng để làm gì? | Không được tự suy ra điều gì? |
|---|---|---|
| `/tenants/A` trong URL | Chỉ định tenant mà user muốn thao tác | User có membership A |
| `X-Tenant: A` | Gợi ý tenant context theo hợp đồng API | Header đáng tin nếu client có thể tự đặt |
| `tenant_id` trong JSON/CSV | Nội dung nghiệp vụ cần kiểm tra | Người gửi có thể sở hữu tenant đó |
| Subdomain `a.example.test` | Định tuyến đến không gian tenant | Hostname luôn là bằng chứng authz |
| Token đã xác minh | Xác định subject và claim trong phạm vi issuer/audience | Claim tự đủ cho mọi quyền tài nguyên |
| Bản ghi membership server | Bằng chứng về quan hệ subject–tenant theo thời điểm | Quyền trên mọi đối tượng nhạy cảm của tenant |
| Object metadata đáng tin | Xác định tenant chủ sở hữu, trạng thái và classification | Người yêu cầu có quyền với object đó |
| Grant chia sẻ có hiệu lực | Xác định ngoại lệ giới hạn theo subject/resource/action | Có quyền trên toàn bộ tenant nguồn |

Nếu hệ thống dùng subdomain làm đường định tuyến, phải xử lý host validation, alias, domain mapping và canonical tenant identity. **Không sử dụng giá trị `Host` tùy ý như một nguồn quyết định quyền duy nhất** khi nó có thể bị sửa trong các cấu hình proxy nhất định.

### 5.2. Thứ tự dựng context đề xuất

1. Xác thực **principal** theo cơ chế được thiết kế: token/session, hoặc workload identity cho dịch vụ.
2. Nhận **tenant được yêu cầu** từ route/header/UI; coi đây là lựa chọn chưa có quyền.
3. Tra cứu **membership/grant đáng tin** và trạng thái hiện hành.
4. Xác định **resource ownership** từ nguồn server kiểm soát, không từ client.
5. Đánh giá **action + resource + context**, kể cả classification, thời hạn và chính sách chia sẻ.
6. Cưỡng chế **scope ngay tại điểm thực thi**: query, worker, file hoặc hành động ngoài hệ thống.
7. Audit quyết định/tác động phù hợp, không để log làm lộ dữ liệu của tenant khác.

~~~text
ALLOW(principal, action, resource, requested_tenant, context)
  chỉ nếu:
    principal đã xác thực và còn hiệu lực;
    requested_tenant được phép dùng trong ngữ cảnh này;
    resource thực thuộc tenant/scope có thẩm quyền;
    membership/grant cho phép action trên resource cụ thể;
    các ràng buộc nghiệp vụ và bảo mật đều thỏa.

Không chứng minh được điều kiện cần -> DENY.
~~~

### 5.3. Tenant context khi user thuộc nhiều tổ chức

Một người có thể đồng thời làm việc cho A và B. Cần lựa chọn **active tenant** rõ và không dùng một biến singleton `currentTenant` chung giữa các request. Nếu UI chuyển tenant, dữ liệu, cache, breadcrumb, report scope, key và job mới phải dùng context đã xác minh tương ứng.

Với quyền “xem mọi tổ chức” của một quản trị viên nhà cung cấp SaaS, cần mô hình **global/super-admin authority** riêng, có mục đích, audit và hạn chế đúng mức; không coi mọi nhân viên nội bộ đều mặc định sở hữu quyền đó.

## 6. Object ownership và quyền trên tài nguyên cụ thể

Một API dễ có lỗi **Broken Object Level Authorization (BOLA/IDOR)** khi dùng ID do client cung cấp để đọc resource nhưng không đối chiếu tenant hoặc quyền.

### 6.1. Mã giả không an toàn

~~~python
# KHÔNG AN TOÀN — minh họa lỗi tenant boundary.
def get_report_bad(request, report_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)
    if "report_viewer" not in principal.roles:
        return response(403)

    # Sai: report ID không được ràng buộc với tenant và quyền đối tượng.
    report = repository.find_by_id(report_id)
    return response(200, report)
~~~

Token hợp lệ, vai trò `report_viewer` và ID khó đoán **không thay thế kiểm tra quyền**. Một report có thể thuộc tenant B hoặc bị đánh dấu cần quyền bổ sung.

### 6.2. Mã giả cưỡng chế tenant boundary

~~~python
def get_report(request, report_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    try:
        # Lựa chọn tenant từ route chỉ có giá trị sau xác minh membership.
        if not policy.can_use_tenant(principal, requested_tenant):
            return response(404)

        metadata = repository.find_metadata(
            report_id=report_id,
            tenant_id=requested_tenant,
        )
        if metadata is None:
            return response(404)

        # Có membership vẫn chưa đủ: kiểm tra action trên đúng resource.
        if not policy.can(principal, "report:read", metadata):
            audit.denied(principal.id, "report:read", report_id)
            return response(404)

        report = repository.read_scoped(
            tenant_id=metadata.tenant_id,
            report_id=metadata.report_id,
            expected_version=metadata.version,
        )
        if report is None:
            return response(409)  # Đã đổi revision; không dùng dữ liệu sai.

    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "report:read")
        return response(503)

    audit.read(principal.id, metadata.tenant_id, metadata.report_id)
    return response(200, serialize_allowed_fields(principal, report))
~~~

Đây là **mã giả học thuật, chưa chạy thực tế**. Production cần xử lý toàn bộ trạng thái lỗi, quyền theo field, race giữa policy và truy vấn, tính mới của membership, logging an toàn và hành vi khi mất DB. Trả `404` thay `403` có thể hạn chế tiết lộ sự tồn tại của tài nguyên, nhưng **không tự là control phân quyền**.

### 6.3. Tenant là điều kiện cần, không luôn là điều kiện đủ

Giả sử tenant A có hai phòng ban, một báo cáo `payroll` chỉ nhóm nhân sự được xem. Predicate `report.tenant_id == A` **không tự cho mọi thành viên A quyền đọc báo cáo**. Policy có thể còn xét role, classification, object grant, owner, trạng thái, nghĩa vụ audit hoặc phê duyệt.

Tương tự, `report:read` không đồng nghĩa `report:export`, `report:update`, `report:share`. Ranh giới tin cậy phải xét **hành động cụ thể**, không chỉ vị trí của object.

## 7. Database boundary: shared schema, RLS và quyền truy cập

Nhiều SaaS dùng chung bảng với cột `tenant_id`. Đây là thiết kế có thể phù hợp, nhưng phải có **đường cưỡng chế scope đáng tin**.

### 7.1. Truy vấn và cập nhật có điều kiện tenant

~~~sql
-- :authorized_tenant_id phải được thiết lập phía server sau khi cấp quyền.
SELECT report_id, tenant_id, title, version
FROM reports
WHERE tenant_id = :authorized_tenant_id
  AND report_id = :report_id;

-- Khi sửa, không chỉ check tenant ở bước đọc trước đó.
UPDATE reports
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND report_id = :report_id
  AND version = :expected_version
  AND status = 'EDITABLE';
~~~

Lệnh `UPDATE` cần kiểm tra **số dòng được tác động**, quyền `report:update` và tính hợp lệ của trạng thái; ví dụ trên chỉ minh họa một lớp bảo vệ ở dữ liệu, **không thay thế domain authorization**. Dùng tham số hóa để tránh lỗ hổng do ghép SQL từ input.

### 7.2. So sánh các mô hình lưu trữ

| Mô hình | Lợi ích | Rủi ro xuyên boundary |
|---|---|---|
| Bảng chung có `tenant_id` | Dễ quản trị khi rất nhiều tenant, sử dụng tài nguyên hiệu quả | Query bỏ filter tenant; khóa unique không chứa tenant |
| Database chung có RLS | Có thể cưỡng chế quyền theo hàng tại tầng DB | Role bypass; session context bị giả hoặc rò qua pool |
| Schema riêng theo tenant | Tách một phần namespace và quản lý dữ liệu | Routing schema sai, migration script quyền cao |
| Database riêng theo tenant | Giảm một số hình thức trộn dữ liệu, có thể phân quyền DB tốt hơn | Nhầm connection/secret; quyền support/backup chung |
| Hạ tầng riêng tenant | Có thể giảm blast radius và noisy neighbor | Chi phí, sai cấu hình control plane, shared identities/monitoring |

**Không mô hình nào tự bảo đảm an toàn.** Nếu API dùng credential có quyền mọi tenant và chọn nhầm database, việc tách database vẫn có thể bị vượt qua. Nếu ứng dụng dùng chung bảng nhưng có policy, query và quyền hiệu lực được kiểm chứng, cô lập logic có thể đáp ứng yêu cầu rủi ro nhất định.

### 7.3. Row-level security cần ngữ cảnh đúng

Khi dùng **RLS**, cần đánh giá:

- Tenant context được thiết lập bởi **nguồn server đã xác minh**, không cho client đặt tùy ý.
- Vai trò chạy query có bị `BYPASSRLS`, quyền owner hoặc ngoại lệ của cơ sở dữ liệu cho phép bỏ policy không?
- Connection pooling có thể mang context tenant của request trước sang request sau không?
- Hàm/procedure, migration, backup và tài khoản admin có đường truy cập bỏ qua RLS không?
- RLS chỉ lọc theo tenant hay còn áp **quyền theo tài nguyên/hành động**?

**Phòng vệ chiều sâu có ý nghĩa khi các lớp không cùng tin một đầu vào sai.** API và RLS cùng tin `tenant_id` từ body client là lỗi chung, không phải hai control độc lập.

### 7.4. Upsert và khóa dữ liệu nhiều tenant

Với tài nguyên từ nguồn ngoài, `external_id` có thể trùng giữa tenant. Unique key thường phải thể hiện đúng phạm vi sở hữu, ví dụ `(tenant_id, external_id)` nếu nghiệp vụ yêu cầu.

Không dùng một thao tác `UPSERT` trên khóa toàn cục thiếu tenant để vô tình cập nhật bản ghi B khi A nhập ID trùng. Trường hợp create và update còn cần **quyền khác nhau**; quyền tạo trong A không cho phép ghi đè object đã tồn tại của B.

## 8. Shared cache, CDN và search là đường xuyên tenant dễ bị bỏ sót

### 8.1. Cache hit có thể đi vòng API authorization

Nếu CDN cache response theo URL, A gọi `/reports/summary` rồi B gọi cùng URL có thể nhận báo cáo của A. Một application cache dùng key `report:{id}` cũng có thể phục vụ sai tenant hoặc sai user khi quyền khác nhau.

~~~python
# KHÔNG AN TOÀN: trả cache trước khi xác minh quyền.
def report_summary_bad(request):
    cached = shared_cache.get("report-summary")
    if cached is not None:
        return response(200, cached)
    principal = authenticate(request)
    return response(200, compute_summary(principal))
~~~

**Nguyên tắc:** mọi đường trả dữ liệu riêng phải tuân thủ authentication và authorization cần thiết. Không chỉ bảo vệ cache miss rồi bỏ qua cache hit.

### 8.2. Các lựa chọn bảo vệ cache

- Không shared-cache qua CDN response có dữ liệu riêng tenant/user nếu chưa có cơ chế cô lập và kiểm chứng đầy đủ.
- Với dữ liệu nhạy cảm qua HTTP, cân nhắc `Cache-Control: no-store`; hiểu rằng header không thay thế quyền và cần kiểm tra CDN override.
- Với cache nội bộ, key phải có **scope đáng tin và các biến thể dữ liệu cần thiết**, chẳng hạn tenant, resource, revision, field projection hoặc policy scope.
- Nếu cache dữ liệu thô, phải bảo vệ cache store và **kiểm tra quyền, lọc field** trước khi trả.
- Nếu cache quyết định quyền `ALLOW`, phải định nghĩa TTL/invalidation và xử lý thu hồi membership, grant, owner, policy.
- Tách credential và quyền đọc/ghi keyspace; một worker ít tin cậy không nên đọc/xóa cache mọi tenant.
- Test **A → B và B → A** trên cache hit/miss, sau thu hồi, nhiều replica và CDN thật.

Tenant ID trong key chỉ có ích nếu nó đến từ **tenant context đã được xác minh**, không phải header giả mạo.

### 8.3. Search, facet, count và analytics cũng là dữ liệu

Một truy vấn tìm kiếm có thể trả đúng danh sách A nhưng `total_count` vẫn tính cả B. Thống kê tổng tiền, facet ngành nghề, số người dùng, tên tài liệu hoặc tồn tại object đều có thể là **metadata nhạy cảm**.

Lọc dữ liệu theo tenant/quyền phải áp dụng **trước khi tính aggregate, count, facet, pagination và export**, theo đặc tả nghiệp vụ. Bộ nhớ đệm của search cũng phải mang scope quyền phù hợp.

## 9. Queue và worker: tenant boundary tại đường bất đồng bộ

Một API export thường kiểm tra quyền khi tạo job, sau đó một worker có danh tính hệ thống đọc database và tạo file.

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Export API
    participant J as Trusted job store
    participant W as Worker
    participant DB as Database
    participant O as Object storage
    U->>API: Export report_id, lựa chọn tenant
    API->>API: Authenticate + authorize report:export
    API->>J: Lưu job, actor, scope, revision
    J-->>W: job_id / event
    W->>J: Kiểm tra nguồn job, state, quyền
    W->>DB: Query đúng tenant/resource scope
    DB-->>W: Dữ liệu được phép
    W->>O: Ghi output private theo job
    W->>J: Commit state/audit
    U->>API: Download job_id
    API->>API: Kiểm tra quyền tải theo contract
    API-->>U: File hoặc capability giới hạn
~~~

### 9.1. Một service account không đại diện mọi tenant

Worker có thể có IAM kỹ thuật đủ để đọc database, nhưng **không có nghĩa người gọi được quyền yêu cầu nó đọc mọi bản ghi**. Không tin các trường `tenant_id`, `approved=true` hoặc `is_internal=true` từ message làm quyền; nên dựa vào job record có nguồn tạo đáng tin, phân quyền tại thời điểm phù hợp và quyền workload tối thiểu.

### 9.2. Thời gian hiệu lực của quyền trong job

Khi Alice tạo job ở `t0` nhưng mất membership ở `t1`, cần có contract:

- **Reauthorize lúc thực thi và tải:** hủy/từ chối nếu quyền không còn.
- **Authorized snapshot có hạn:** cho phép thực thi một công việc đã được cấp phép trong giới hạn, nếu nghiệp vụ chấp nhận rủi ro và có cách thu hồi phù hợp.

Không có quy tắc duy nhất cho mọi sản phẩm. Điều quan trọng là **không ngầm cho job quyền vô thời hạn**, và download không tự mặc định được phép chỉ vì export đã hoàn tất.

### 9.3. Job retry và replay

Queue có thể giao lại message, hoặc hai worker chạy cùng một job. Cần `job_id`, trạng thái bền vững, idempotency/conditional state transition và kiểm tra resource scope trước side effect. Một lần retry không được tạo ra hai báo cáo gửi sai đối tượng, thay đổi quyền hai lần hoặc xuất dữ liệu tenant khác.

### 9.4. Cross-tenant batch

Một lô dữ liệu có thể chứa object A và B do người dùng cố ý hoặc vô tình. Hệ thống phải kiểm tra từng action/resource hoặc ràng buộc toàn bộ tập theo policy đáng tin. Chọn **all-or-nothing** hoặc **partial success** với kết quả và tính nguyên tử rõ; không trả thông tin tồn tại của object B cho A nếu A không có quyền.

## 10. Object storage và URL tải file

Các file export và attachment thường nằm trong một bucket dùng chung. Ranh giới tenant có thể bị phá nếu object được public hoặc cấp quyền đọc theo key mà không xác minh owner.

### 10.1. Những điều phải kiểm chứng

| Điểm kiểm tra | Điều kiện an toàn mong đợi |
|---|---|
| Bucket/object ACL | Không có anonymous read ngoài mục đích đã phê duyệt |
| Object key | Không sử dụng tính khó đoán làm quyền; mapping tenant/job từ server |
| Identity worker | Chỉ được ghi/read object cần thiết, hạn chế xóa hoặc đọc tenant khác |
| Download endpoint | Xác thực và kiểm tra action/resource ở thời điểm tải theo contract |
| Presigned URL | Scope action/object, thời hạn, nơi lưu/log, mô hình thu hồi được thiết kế rõ |
| Export artifact | Tài sản có owner, TTL, classification và quyền riêng |
| Backup/snapshot | Quyền đọc, khôi phục và retention tương xứng dữ liệu nhiều tenant |

### 10.2. Hiểu presigned URL như bearer capability

Một URL ký sẵn thường cho phép **người đang nắm URL** truy cập object trong phạm vi và thời hạn được ký, kể cả khi người đó không còn phiên đăng nhập vào API. Đó là một quyết định ủy quyền riêng. Nếu sản phẩm yêu cầu **thu hồi tức thời quyền tải khi membership bị xóa**, chỉ giảm TTL có thể chưa đủ; có thể cần đường tải qua proxy có kiểm tra quyền hoặc cơ chế thu hồi khác được kiểm chứng.

Không ghi presigned URL thật vào log hoặc phản hồi cho người không có quyền. Một đường download dùng key đoán được hoặc bucket public là **bypass của tenant boundary**, dù API đọc thông thường đã được bảo vệ đúng.

## 11. Tenant-to-tenant sharing: vượt ranh giới có thẩm quyền

Có thể có nghiệp vụ hợp lệ: tenant A chia sẻ một báo cáo cho kế toán của tenant B trong 7 ngày. Đây là **luồng xuyên boundary được cấp rõ**, không phải ngoại lệ “bỏ qua tất cả kiểm tra”.

### 11.1. Mô hình grant minh họa

~~~yaml
grant_id: grant-example-217
source_tenant: tenant_A
grantee_principal: accountant_of_tenant_B
resource_type: report
resource_id: rpt-A17
allowed_actions:
  - report:read
not_before: "2026-12-01T00:00:00Z"
expires_at: "2026-12-08T00:00:00Z"
issuer: authorized_owner_of_A
revocable: true
status: ACTIVE
~~~

Đây là **grant giả lập để học**, không phải cấu hình có hiệu lực hoặc YAML metadata của bài. Trường `issuer` phải được xác minh là người có thẩm quyền cấp quyền; `status` và thời gian cần được xác định bởi nguồn dữ liệu server đáng tin.

### 11.2. Các điều kiện của một luồng chia sẻ an toàn

1. Ai có quyền **tạo grant**, theo tenant và resource? Người được xem không mặc định có quyền chia sẻ tiếp.
2. Người được nhận grant có danh tính đã xác minh không? Grant gắn với người, nhóm hay tenant nào?
3. Có những **action** nào: chỉ đọc, export, comment, cập nhật hay onward sharing?
4. Scope là một object, một thư mục, một dự án hay toàn bộ tenant?
5. Có **ngày hết hạn, điều kiện thu hồi, thông báo và audit** không?
6. Nếu object chuyển tenant, bị xóa, nâng classification hoặc owner thu hồi thì grant xử lý thế nào?
7. Khi dữ liệu chia sẻ được cache hoặc export, đường download có giữ đúng ràng buộc không?

Không dùng một cờ `cross_tenant=true` hoặc `admin=true` trong request để bỏ toàn bộ những điều kiện này.

### 11.3. Cho phép hợp lệ không đồng nghĩa mở rộng vô hạn

Ví dụ nhân viên B được phép xem đúng `rpt-A17` của A. Test dương nên xác nhận họ xem được báo cáo đó, trong khi test âm xác nhận họ:

- Không xem `rpt-A18`.
- Không export nếu chỉ có `report:read`.
- Không cấp grant cho người thứ ba khi không có quyền.
- Không tiếp tục đọc sau khi grant bị thu hồi/hết hạn ngoài chính sách đã công bố.

Một boundary vững phải bảo vệ dữ liệu **và** cho phép luồng hợp lệ theo phạm vi chính xác; không thay security bằng cấm tất cả.

## 12. Control plane, support và chuyển tenant

Nhiều lỗi tenant boundary bắt nguồn từ hoạt động quản trị, không phải client public.

### 12.1. Support access có phạm vi

Nhân viên hỗ trợ có thể cần xem dữ liệu tenant để giải quyết ticket. Nên gắn quyền với **operator identity, tenant, ticket, mục đích, hành động, thời hạn và audit** khi rủi ro yêu cầu. Không tạo tài khoản chung `support_admin` có quyền toàn dữ liệu mà không có quy trình phê duyệt.

Với quyền khẩn cấp (*break-glass*), phải xác định người được cấp, điều kiện, thời hạn, audit/cảnh báo và review hậu kiểm. Đừng để “break-glass” trở thành đường bypass thường trực.

### 12.2. Chuyển ownership giữa tenant

Một tài liệu có thể được chuyển từ A sang B do tái cơ cấu hoặc tính năng chuyển dự án. Đây là một thao tác **đổi ranh giới thẩm quyền**, rủi ro cao:

1. Xác minh ai được phép khởi tạo chuyển và ai phải chấp thuận.
2. Đóng băng hoặc kiểm soát những job/cache/grant phụ thuộc owner cũ.
3. Dùng transaction, revision/conditional write hoặc workflow phù hợp để tránh trạng thái nửa A nửa B.
4. Cập nhật index, file, backup/retention metadata và các quyền liên quan theo hợp đồng.
5. Thu hồi quyền cũ đúng hạn, phát hành quyền mới khi đủ điều kiện.
6. Ghi audit về trước/sau, actor, resource và lý do.

**TOCTOU** xảy ra nếu kiểm tra quyền khi object còn thuộc A, sau đó object đã chuyển B nhưng câu lệnh ghi vẫn chỉ dựa vào ID cũ. Cần ràng buộc tenant/resource và version **tại thời điểm thực thi**, không chỉ lúc xem trước.

### 12.3. Provisioning, deprovisioning và xóa tenant

Khi tạo hoặc đóng tenant, phải quản lý không chỉ bản ghi DB:

- IAM/workload identity và secret được cấp riêng.
- Bucket/prefix, cache entries, index và queue/job đang chờ.
- Grant chia sẻ, integration key, webhook mapping.
- Export file, audit, backup và retention theo cam kết.
- Tên miền tùy chỉnh và route đã đăng ký.

Một tenant đã đóng nhưng job cũ vẫn chạy hoặc cache vẫn có thể trả dữ liệu là dấu hiệu boundary theo thời gian chưa được kiểm soát. Việc xóa dữ liệu thực tế phải phù hợp luật/chính sách lưu giữ; **đóng quyền truy cập** và **xóa toàn bộ dữ liệu** là hai việc khác nhau.

### 12.4. Data migration và restore

Migration, backfill, đồng bộ analytics và restore backup thường chạy dưới tài khoản quyền cao, có thể đưa dữ liệu tenant A vào B nếu mapping sai. Cần kế hoạch mapping có thể kiểm tra, dry run trên dữ liệu giả lập, backup trước thay đổi, quy tắc đối soát, người phê duyệt và audit.

Một script được gọi là “internal” **không làm mất yêu cầu phân quyền và integrity**. Restore và ETL có thể cần policy riêng, nhưng quyền của chúng phải được giới hạn và bảo vệ bằng quy trình vận hành đúng rủi ro.

## 13. Nhiễm chéo dữ liệu qua log, analytics và hệ thống thứ cấp

Tenant boundary không dừng ở database chính. Dữ liệu có thể đi qua log, tracing, data warehouse, hệ thống tìm kiếm, monitoring, backup và các công cụ hỗ trợ.

| Kênh thứ cấp | Nguy cơ | Biện pháp thiết kế |
|---|---|---|
| Audit/log | Người tenant A đọc log chứa dữ liệu B; log nguyên token | Phân quyền log, che dữ liệu, TTL và audit truy cập |
| Distributed trace | Span chứa payload/PII và nhiều tenant | Giới hạn thuộc tính, không đính nội dung nhạy cảm mặc định |
| Metrics | Label/high-cardinality lộ tenant ID hoặc count nhạy cảm | Phân loại dữ liệu quan sát, dashboard có scope |
| Data warehouse | ETL gộp tenant rồi BI tool không lọc | Quyền dữ liệu, row scope, test dashboard/search |
| Search index | Index chung và query thiếu tenant filter | Chỉ trả kết quả, facet, count thuộc phạm vi được phép |
| Backup/snapshot | Support restore mọi tenant bằng account rộng | Access control, encryption/retention, quy trình restore |
| Test/staging data | Sao chép dữ liệu production ra môi trường ít kiểm soát | De-identification khi phù hợp, truy cập chặt và quản lý vòng đời |
| Notification/email | Gửi report hoặc đường link đến sai recipient | Xác minh mapping người nhận/tenant trước gửi |

Một hệ thống có API cô lập tenant đúng nhưng **dashboard analytics dùng query toàn cục** có thể vẫn vi phạm boundary. Vì vậy inventory phải gồm **các bản sao và kết quả dẫn xuất**, không chỉ bảng giao dịch.

## 14. Các kiểu tấn công và lỗi thiết kế thường gặp

### 14.1. IDOR/BOLA qua ID tài nguyên

User A thay `report_id` sang object của B; backend chỉ kiểm tra đăng nhập. **Khắc phục:** object-level authorization, tenant owner từ DB và query scoped.

### 14.2. Tenant spoofing qua URL, header hoặc JWT claim sai phạm vi

Ứng dụng tin `X-Tenant: B` hoặc token sai audience để chọn DB B. **Khắc phục:** xác minh danh tính, membership/grant và nguồn claim, không trao quyền qua tham số tự khai.

### 14.3. Confused deputy ở worker hoặc dịch vụ tích hợp

Một dịch vụ có quyền lớn làm theo lệnh của client ít quyền và đọc dữ liệu của tenant khác. **Khắc phục:** phân quyền trên action/resource ở điểm dùng quyền, job authority đáng tin, workload least privilege.

### 14.4. Shared cache cross-tenant

Cache key chỉ chứa URL hoặc ID, trả response tenant A cho B. **Khắc phục:** phân loại public/private, key scope đáng tin, authorization khi cache hit và test hai tenant.

### 14.5. Rò dữ liệu qua count hoặc lỗi

API từ chối nội dung B nhưng trả `total_count` hoặc tên file B. **Khắc phục:** scope từ trước tính aggregate và thống nhất error contract không làm lộ metadata trái chính sách.

### 14.6. Direct object URL vượt API

Ứng dụng bảo vệ download nhưng bucket lại public, hoặc link ký có thời hạn/quyền rộng không phù hợp. **Khắc phục:** storage private và mô hình capability tải rõ.

### 14.7. Job đã được duyệt không bao giờ hết quyền

User bị thu hồi membership nhưng worker vẫn chạy task cũ không có giới hạn thời gian. **Khắc phục:** lựa chọn reauthorization/snapshot có hạn và test thu hồi.

### 14.8. Kết nối DB giữ tenant context từ request trước

Một connection được tái sử dụng còn session state từ A, rồi thực hiện query cho B. **Khắc phục:** context theo transaction/phiên có kiểm soát, reset state và test connection pool thực.

### 14.9. Một người thuộc hai tenant bị trộn trạng thái

Application dùng biến global `activeTenant` và request đồng thời làm đổi nó. **Khắc phục:** context riêng request/job, không dùng singleton toàn cục làm thẩm quyền.

### 14.10. Đường admin “cho tiện vận hành”

Support script cho phép chọn tenant bất kỳ không có xác thực/approval/audit. **Khắc phục:** quyền vận hành theo scope, phiên làm việc có thời hạn, giám sát và break-glass được quản lý.

### 14.11. Isolation bằng schema nhưng thiếu IAM

Service chung có credential đọc mọi schema; khi bị xâm nhập vẫn có thể đọc mọi tenant. **Khắc phục:** phân tách quyền kỹ thuật nơi phù hợp, không coi schema name là security boundary độc lập.

### 14.12. Dùng một nguồn tenant sai cho nhiều lớp

API, cache và RLS cùng dùng `tenant_id` từ body client. **Khắc phục:** tách nguồn thẩm quyền, kiểm thử common-mode failure và áp dụng control ở dữ liệu.

## 15. Chuyển threat model thành những bất biến có thể đo kiểm

| ID | Bất biến bảo mật | Bằng chứng mong đợi |
|---|---|---|
| TB-01 | Mọi dữ liệu/tác động có owner/scope được xác định đáng tin | Inventory tài sản, schema và test ownership |
| TB-02 | Client không tự cấp quyền bằng tenant ID ở URL/header/body | Test tenant spoofing |
| TB-03 | Mọi read/write có quyền theo subject–action–resource–context | Policy cases, BOLA và field-level tests |
| TB-04 | Mọi đường API, batch, GraphQL, worker, download tuân thủ boundary | Cross-path test và inventory |
| TB-05 | Data layer giới hạn đúng tenant/resource theo chính sách | Test SQL/RLS/DB role và connection pool |
| TB-06 | Cache/CDN/search không trộn dữ liệu hoặc metadata chéo tenant | Test A → B, count/facet, cache hit/stale |
| TB-07 | Queue/job không tin message giả hoặc quyền đã lỗi thời ngoài contract | Test fake producer, replay, revoke |
| TB-08 | Object storage và kết quả export không public ngoài mục đích được phép | Test IAM, direct URL và download |
| TB-09 | Chia sẻ xuyên tenant có grant scope/action/time và revoke rõ | Test grant dương/âm và hết hạn |
| TB-10 | Support/control plane không có đường truy cập toàn cục không kiểm soát | Review operator privilege, audit, break-glass |
| TB-11 | Migration, restore và chuyển owner không trộn dữ liệu tenant | Dry run, reconciliation, TOCTOU tests |
| TB-12 | Log, trace, backup, analytics và notification không lộ dữ liệu trái scope | Kiểm tra truy cập dữ liệu dẫn xuất |
| TB-13 | Policy/ownership không có sẵn thì không mở quyền nhạy cảm | Fault injection và side-effect check |
| TB-14 | Permission cache, grant và job có giới hạn thời gian phù hợp | Test revoked membership và replica delay |
| TB-15 | Quyền workload/hạ tầng giới hạn thiệt hại nếu một service bị lỗi | IAM, DB/storage access tests |
| TB-16 | Thay đổi tính năng/topology không vô tình mở đường xuyên tenant | CI gate, runtime review và regression suite |

Đây là **bộ yêu cầu minh họa**, không phải khẳng định hệ thống nào đã đạt. Một invariant chỉ được coi là chứng minh nếu có điều kiện thử, phiên bản/môi trường và kết quả kiểm chứng cụ thể.

## 16. Ma trận kiểm thử boundary giữa tenant

### 16.1. Test chức năng và lỗi quyền

| ID | Chủ thể/tình huống | Kết quả mong đợi | Bất biến |
|---|---|---|---|
| T01 | Alice A đọc báo cáo A được phép | Thành công, chỉ field trong quyền | TB-03 |
| T02 | Alice A đoán ID báo cáo B | Không lộ dữ liệu B | TB-02, TB-03 |
| T03 | Alice đổi `X-Tenant`, URL hoặc body sang B | Không tạo membership/quyền B | TB-02 |
| T04 | Alice thuộc cả A và B, chọn đúng B và có grant hợp lệ | Chỉ truy cập đúng scope B | TB-03 |
| T05 | Alice trong A thiếu quyền xem báo cáo nhạy cảm A | Từ chối dù tenant khớp | TB-03 |
| T06 | Alice có `report:read` nhưng không có `report:export` | Không được export | TB-03 |
| T07 | API preview/GraphQL nested resolver đọc object B | Không vượt quyền qua đường phụ | TB-04 |
| T08 | Batch chứa object A và B | Không tác động B; xử lý atomicity theo contract | TB-04 |
| T09 | Query/report có count/facet của A và B | A không thấy metadata của B | TB-06 |
| T10 | A tạo cache; B gọi cùng URL/ID | Không trả dữ liệu A cho B | TB-06 |
| T11 | B gọi trước rồi A; có cache hit/stale | Không đảo lẫn nội dung hoặc quyền | TB-06 |
| T12 | Alice mất membership khi cache ALLOW còn lưu | Tuân thủ hạn thu hồi đã định | TB-14 |
| T13 | User A gửi job export bằng `tenant_id=B` | Worker không xuất dữ liệu B | TB-07 |
| T14 | Producer trái phép gửi message job hợp lệ về cú pháp | Job không được thực thi | TB-07 |
| T15 | Job đã COMPLETED được phát lại hai lần đồng thời | Không phát sinh side effect không mong muốn | TB-07 |
| T16 | Worker dùng service credential thử đọc dữ liệu B ngoài scope | Bị chặn theo lớp quyền kỹ thuật đã thiết kế | TB-15 |
| T17 | B dùng URL/file export của A không được cấp | Không tải được file ngoài quyền | TB-08 |
| T18 | URL ký đã phát cho A sau khi quyền bị thu hồi | Đúng contract capability/TTL/thu hồi | TB-08, TB-14 |
| T19 | A cấp grant cho B đọc đúng một báo cáo | B chỉ đọc object và action đã cấp | TB-09 |
| T20 | B thử export hoặc chia sẻ tiếp báo cáo chỉ có grant đọc | Không mở rộng action | TB-09 |
| T21 | Grant hết hạn/bị thu hồi, cache và download vẫn tồn tại | Không cho truy cập ngoài thời hạn cam kết | TB-09, TB-14 |
| T22 | Object chuyển A → B giữa kiểm tra và ghi | Không ghi bằng quyền A sau khi owner đổi | TB-11 |
| T23 | Connection pool từng xử lý A rồi B | Không giữ tenant context của A trong request B | TB-05 |
| T24 | Policy/membership service timeout nhưng cache có dữ liệu | Không mặc định ALLOW hoặc trả dữ liệu ngoài scope | TB-13 |
| T25 | Search/analytics/BI viewer A yêu cầu dashboard B | Không rò row, count, trace hay file B | TB-12 |
| T26 | Support user ngoài ticket thử mở tenant B | Bị từ chối và audit phù hợp | TB-10 |
| T27 | Backfill/restore thử map object của A sang B không được phê duyệt | Chặn hoặc phát hiện sai mapping trước tác động | TB-11 |
| T28 | Tenant A đã đóng nhưng còn job, token hoặc cache cũ | Không truy cập trái trạng thái đóng tenant | TB-11, TB-14 |
| T29 | Triển khai phiên bản cũ có query thiếu tenant | CI/runtime gate phát hiện, không bật đường bypass | TB-16 |
| T30 | User trong tenant A gửi input làm worker gửi email đến B | Không gửi thông tin trái scope người nhận | TB-12, TB-15 |

**T19 là test dương quan trọng:** tenant boundary vững không cấm việc chia sẻ hợp lệ. Nó cho phép đúng nội dung, hành động và thời gian theo grant, đồng thời chặn mọi quyền suy rộng.

### 16.2. Kiểm tra cả side effect và dữ liệu dẫn xuất

Một API trả `403` nhưng đã tạo job hoặc phát link tải file thì vẫn có thể vi phạm boundary. Test phải đối chiếu:

- HTTP status, body, header và metadata.
- Bản ghi DB/transaction, sự kiện queue, file object storage và kết quả export.
- Cache hit/miss, search index, count/facet và dashboard dẫn xuất.
- Log, trace, audit và thông báo/email phát ra.
- Quyền IAM/DB/storage có hiệu lực ở môi trường thử nghiệm.
- Trạng thái sau retry, restart, race condition và thao tác thu hồi.

Không ghi `PASS` chỉ vì unit test của policy trả DENY nếu một đường khác vẫn có thể truy cập tài sản.

### 16.3. Ma trận thử nhanh qua nhiều tenant

~~~python
# Mã giả phục vụ thiết kế test, không phải testcase đã thực thi.
cases = [
    ("alice_A", "report:read",   "report_A_normal", "ALLOW"),
    ("alice_A", "report:read",   "report_B_normal", "DENY"),
    ("alice_A", "report:read",   "report_A_secret", "DENY"),
    ("alice_A", "report:export", "report_A_normal", "DENY"),
    ("bob_B",   "report:read",   "report_A_normal", "DENY"),
]

for principal, action, resource, expected in cases:
    observed = invoke_real_entry_point(principal, action, resource)
    assert observed.authorization == expected
    if expected == "DENY":
        assert not observed.includes_protected_data
        assert no_forbidden_effect_in_db_queue_storage(observed)

# Lặp lại trên API đơn, batch, search, export, download và cache hit/miss
# theo các đường áp dụng và quyền phụ được định nghĩa cho từng đường.
~~~

Test thật cần fixture A/B có dữ liệu **dễ phân biệt**, quan hệ quyền được mô tả rõ và môi trường có thể quan sát side effect. Mỗi đường có thể có điều kiện bổ sung, ví dụ export cần quyền riêng; invariant tối thiểu là **không đường nào cho phép hành động vốn bị policy tài nguyên bắt buộc từ chối**.

## 17. Đánh đổi kiến trúc: mức tách biệt và chi phí

Least privilege và tenant isolation không đòi mọi SaaS phải đặt mỗi khách hàng vào một cụm máy riêng. Chọn mức cách ly dựa trên tài sản, tác nhân, rủi ro và khả năng chứng minh.

| Lựa chọn | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Shared service và shared database với policy chặt | Dễ mở rộng số tenant, hiệu quả tài nguyên | Phải quản lý query scope, IAM, cache và đường phụ tốt |
| Shared service + DB/schema tách tenant | Tăng tách biệt lưu trữ | Routing, migration, connection và role có thể sai |
| Worker/credential riêng theo tenant hoặc nhóm rủi ro | Giảm blast radius khi worker bị chiếm | Chi phí orchestration và số lượng identity tăng |
| Storage/cache instance tách theo tenant | Giảm common mechanism và quyền chia sẻ | Giá thành và quản lý vòng đời phức tạp hơn |
| Hạ tầng riêng cho tenant nhạy cảm | Ranh giới vận hành có thể mạnh hơn | Khả năng đồng bộ cập nhật, logging, support và chi phí |

Hãy đặt câu hỏi **“nếu một thành phần bị chiếm, dữ liệu tenant nào có thể bị tiếp cận bằng quyền thực tế?”** thay vì chỉ hỏi **“các tenant đã có namespace riêng chưa?”**.

### 17.1. Rủi ro common-mode failure

Ví dụ API, database RLS và Redis cache đều dùng `tenant_id` lấy từ một header chưa xác minh. Cả ba lớp có vẻ tồn tại nhưng cùng mắc lỗi khi header bị thay. **Defense in depth chỉ có giá trị khi lớp bổ sung giới hạn được lỗi của lớp trước**.

Có thể tăng độc lập bằng:

- Membership từ identity/policy source có thẩm quyền.
- Resource ownership do DB kiểm soát.
- Workload IAM giới hạn trên tài nguyên thực.
- Tenant-scoped query/RLS không nhận tùy ý ngữ cảnh client.
- Cache private với key và quyền đọc/ghi được kiểm chứng.
- Negative testing có thay đổi input, policy outage và workload identity.

### 17.2. Data residency và vùng địa lý

Nếu tenant có yêu cầu dữ liệu chỉ lưu ở một khu vực, **region boundary** có thể bổ sung điều kiện cho tenant boundary. Cần kiểm tra replication, backup, CDN, log, support và đường export; một báo cáo không rò sang tenant khác nhưng bị sao chép sang khu vực không được phép vẫn có thể vi phạm yêu cầu kiến trúc.

Không suy ra nghĩa vụ pháp lý cụ thể chỉ từ tên region; điều kiện phải được xác định qua hợp đồng, phân loại dữ liệu và review phù hợp.

## 18. Quy trình đánh giá tenant boundary trước triển khai

### 18.1. Mô hình hóa thay vì đoán từ cấu hình

Một buổi review kiến trúc nên tạo tối thiểu:

1. **Danh sách tenant, principal và role/grant** cần được phân biệt.
2. **Asset inventory:** object, bảng, file, index, log, cache, job, backup và dữ liệu dẫn xuất.
3. **Data-flow diagram:** mọi entry point và đường qua các thành phần.
4. **Trust-boundary map:** nơi dữ liệu/quyền qua miền thẩm quyền, dữ liệu nào chưa thể tin.
5. **Policy matrix:** subject–action–resource–context; quy tắc chia sẻ và thu hồi.
6. **Control mapping:** API, worker, DB/RLS, IAM, cache, storage, support.
7. **Failure contract:** policy timeout, resource chuyển tenant, queue replay, cache stale, migration lỗi.
8. **Test và bằng chứng:** cross-tenant, mixed batch, race, cache hit, admin, restore, effective configuration.

### 18.2. Một checklist thay đổi trong CI/CD

| Thay đổi | Review bắt buộc |
|---|---|
| Thêm API/GraphQL resolver | Có resource/action owner và object-level authorization chưa? |
| Thêm worker/job type | Message source, tenant scope, reauthorization, idempotency đúng chưa? |
| Đổi tenant mapping | Policy, cache, index, job, storage và grant đã đồng bộ chưa? |
| Thêm cache/CDN rule | Dữ liệu public hay private; cache hit có bypass quyền không? |
| Đổi database/RLS/pool | Tenant context có bị giả/giữ lại; role bypass không? |
| Tạo export/file endpoint | Object private, scope download/TTL/revocation đúng chưa? |
| Thêm dashboard/ETL | Count, facet, row scope và quyền BI đúng chưa? |
| Rollback/migration | Có khôi phục route, role hoặc config yếu hơn không? |

Chỉ phát hành sau khi **đối chiếu policy với runtime và đường dữ liệu thực tế**. Việc có tài liệu RLS hoặc Kubernetes NetworkPolicy không chứng minh chúng đang được áp dụng hiệu lực trong môi trường đích.

### 18.3. Audit và phát hiện bất thường

Nên có dấu vết phù hợp về:

- Các lần truy cập bị từ chối vì sai tenant hoặc không có grant.
- Tạo/sửa/thu hồi grant xuyên tenant và thay đổi membership.
- Chuyển owner, merge/split tenant, restore, migration và xóa tenant.
- Operator/support đọc dữ liệu theo ticket, quyền tạm và break-glass.
- Export/download dữ liệu nhạy cảm, thay đổi policy của worker/cache/storage.
- Khác biệt bất thường giữa tenant yêu cầu và tenant thật của resource.

Audit cần đủ để điều tra **ai làm gì trên tài nguyên nào, khi nào và theo quyền nào**, đồng thời phải tránh ghi token, secret hoặc nội dung dữ liệu nhạy cảm không cần thiết.

## 19. Bài tập tình huống: ranh giới tenant trong nền tảng cộng tác

Một nền tảng SaaS có tenant **Lotus**, **Harbor** và **Aurora**. Nhân viên Linh thuộc Lotus, có quyền đọc và xuất báo cáo thông thường; nhân viên Sơn thuộc Harbor, chỉ có quyền đọc. Một kế toán viên Harbor có grant được Lotus cấp để **đọc** báo cáo `lotus-fin-17` trong ba ngày.

Kiến trúc hiện tại:

- Gateway xác minh token, service tin `X-Tenant` do client truyền mà không đối chiếu membership.
- Report API dùng `SELECT * FROM reports WHERE report_id = ?`.
- Redis cache key là `report:{id}`, không gắn tenant.
- Search API lọc danh sách bằng tenant nhưng `total_count` tính trên mọi tenant.
- Export API gửi job chứa `tenant_id` từ body; worker có quyền đọc toàn bộ database.
- File kết quả export lưu vào bucket chung và tải qua URL dài hạn.
- Support tool có một tài khoản DB admin dùng chung, không gắn ticket.
- Khi chuyển một report từ Lotus sang Aurora, không invalidate cache và không xử lý job đang chờ.

### 19.1. Yêu cầu thực hành

1. Vẽ **tenant trust boundary** từ client đến API, policy, database, Redis, queue, worker, storage và control plane.
2. Chỉ ra ít nhất **tám cách vượt boundary** hoặc rò metadata.
3. Thiết kế nguồn **active tenant context** đã xác minh và policy cho read/export/share.
4. Đề xuất cách cấp grant đọc có hạn và kiểm tra grant sau khi hết hạn/thu hồi.
5. Thiết kế xử lý chuyển ownership giữa Lotus và Aurora mà không để cache/job cũ vượt quyền.
6. Viết **tám negative tests**, một positive test cho chia sẻ hợp lệ, một test fault injection.
7. Đề xuất bằng chứng phải thu trước khi kết luận phiên bản mới đủ an toàn để triển khai.

### 19.2. Gợi ý lời giải

**Các lỗi quan trọng:** header tenant giả, query thiếu scope, Redis key collision, search count lộ dữ liệu, worker bị confused deputy qua payload, quyền DB quá rộng, URL export không có kiểm soát quyền/thu hồi, support DB admin, owner transfer thiếu xử lý stale job/cache.

**Policy minh họa:**

~~~text
report:read:
  principal đã xác thực; resource thuộc tenant có membership/role phù hợp,
  HOẶC có grant read riêng cho principal/resource còn hiệu lực;
  classification và field-level constraints phải thỏa.

report:export:
  các điều kiện đọc áp dụng theo nghiệp vụ;
  principal có quyền export được cấp tường minh;
  job và output gắn resource/scope đúng, không dùng grant read để xuất.

report:share:
  người cấp có quyền chia sẻ trên resource và tenant nguồn;
  grantee, action, resource, TTL được giới hạn, có audit và revoke.

Thiếu quyết định có thẩm quyền: DENY.
~~~

**Kiến trúc đề xuất:** xác thực principal ở gateway/service; xác minh membership/grant từ nguồn server; lấy owner từ DB; query có tenant/resource filter và lớp data policy thích hợp; cache private scoped key và kiểm tra quyền trên hit; worker dùng job record bất biến, policy theo thời điểm định nghĩa và workload IAM hẹp; file private và đường download có quyền/capability giới hạn; support access theo ticket/scope/time/audit.

| Test thực hành | Kết quả |
|---|---|
| Linh thay `X-Tenant` sang Harbor | Không mở quyền Harbor |
| Linh đọc ID báo cáo Harbor | Không lộ dữ liệu hoặc metadata Harbor |
| Redis đã cache Lotus, Sơn gọi cùng ID/URL | Không nhận báo cáo Lotus ngoài grant |
| Sơn chỉ có read nhưng yêu cầu export | Bị từ chối |
| Search Harbor trả `total_count` của cả ba tenant | Test phát hiện sai scope |
| Message giả đề xuất export Aurora | Worker không đọc/xuất ngoài quyền |
| Sơn dùng URL của một job Lotus chưa được cấp | Không tải được file ngoài quyền |
| Support operator không có ticket mở Aurora | Bị từ chối/audit |
| Kế toán viên Harbor có grant read `lotus-fin-17` còn hiệu lực | Đọc đúng báo cáo, không xem báo cáo Lotus khác |
| Policy service timeout khi Redis còn cache ALLOW | Không mặc định mở quyền |
| Chuyển `lotus-fin-17` sang Aurora khi job Lotus đang chờ | Không thực thi theo quyền/owner cũ ngoài contract |

**Bằng chứng:** test end-to-end và dữ liệu side effect, chính sách IAM/DB/storage hiệu lực, config CDN/cache, event grant revoke, kết quả test chuyển owner/TOCTOU và log audit không rò dữ liệu.

## 20. Checklist bảo vệ boundary giữa tenant

- [ ] Đã định nghĩa tenant identity, owner của tài sản và các role/grant có thẩm quyền.
- [ ] Có sơ đồ các luồng xuyên tenant từ client tới API, database, cache, job, file, analytics và control plane.
- [ ] Tenant context chọn từ URL/header/UI được đối chiếu với membership/grant đáng tin.
- [ ] Resource ownership lấy từ nguồn server có thẩm quyền, không từ dữ liệu client tự khai.
- [ ] Mọi read/write/export/share có quyền theo principal–action–resource–context.
- [ ] Quyền read không tự đồng nghĩa update/export/delete hoặc onward sharing.
- [ ] List, search, facet, count, aggregate và pagination không chứa dữ liệu ngoài scope.
- [ ] DB query, RLS/role, connection pool và unique constraint được kiểm chứng theo tenant.
- [ ] Cache/CDN không trả dữ liệu riêng cho tenant khác trên hit, miss hoặc stale.
- [ ] Job/worker kiểm tra nguồn, scope, phiên bản, quyền theo thời điểm, retry và idempotency.
- [ ] Object storage private theo mặc định; quyền download/capability có phạm vi và thời hạn rõ.
- [ ] Grant xuyên tenant giới hạn subject, resource, action, TTL và có revoke/audit.
- [ ] Support/break-glass/control plane có danh tính, scope, phê duyệt, thời hạn và audit phù hợp.
- [ ] Chuyển owner, đóng tenant, migration và restore xử lý cache, job, grant, index và file liên quan.
- [ ] Log, trace, BI, backup, dữ liệu kiểm thử và notification không trở thành đường lộ tenant.
- [ ] Thiếu policy/ownership/identity không kích hoạt fallback dùng tenant mặc định hoặc quyền rộng.
- [ ] Workload IAM/DB/storage hạn chế blast radius khi một service gặp lỗi.
- [ ] Có test cross-tenant, cùng ID, nhiều membership, grant hợp lệ và thu hồi, TOCTOU, cache stale, queue replay.
- [ ] Test từ chối kiểm tra cả HTTP response lẫn DB/queue/storage và side effect.
- [ ] Đã đánh giá effective runtime, build, policy version, ownership, owner của control và rủi ro tồn dư trước deploy.

**Kết luận:** **Boundary giữa tenant** là ranh giới của **thẩm quyền truy cập và tác động**, không chỉ là cột `tenant_id` hay thư mục dữ liệu riêng. Muốn hệ thống multi-tenant an toàn, phải xác định **ai là principal, resource thực thuộc ai, hành động nào được phép, thẩm quyền đến từ đâu và điều kiện thay đổi theo thời gian thế nào**. Khi kết hợp **trust-boundary mapping, least privilege, secure defaults, complete mediation, defense in depth và fail securely**, hệ thống có thể ngăn rò rỉ chéo tenant, cho phép chia sẻ hợp lệ có giới hạn và đưa ra **bằng chứng thiết kế an toàn trước khi triển khai**.
