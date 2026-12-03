# Không bỏ qua layer enforcement trong Modularity và Layering

## 1. Vấn đề: “đã kiểm tra ở lớp trước” không phải bằng chứng đủ

Một hệ thống hiện đại thường được chia thành **gateway, API, service nghiệp vụ, worker, database, cache và object storage**. Phân lớp giúp tách trách nhiệm, nhưng cũng tạo một giả định nguy hiểm: *“Request đã đi qua gateway có xác thực, nên các lớp phía sau không cần kiểm tra nữa.”*

Giả sử SaaS quản lý tài liệu có endpoint `GET /tenants/A/documents/123`. Gateway xác minh token hợp lệ rồi chuyển tiếp request đến Document Service. Service lấy bản ghi theo `document_id=123` và trả file. Nếu tài liệu 123 thuộc tenant B, **việc xác thực ở gateway không ngăn được truy cập chéo tenant**. Trường hợp khác: API kiểm tra quyền rất đúng, nhưng worker xuất báo cáo hoặc đường tải object storage lại có thể được gọi trực tiếp, không đi qua API. Hệ thống có nhiều layer, nhưng **đường truy cập thực tế đã né được điểm cưỡng chế quyền**.

Nguyên tắc **Modularity và Layering** khuyến khích chia hệ thống thành các thành phần có hợp đồng rõ ràng, xác định ranh giới tin cậy và trách nhiệm bảo mật ở mỗi lớp. Trong bài này, **“Không bỏ qua layer enforcement”** có nghĩa là:

> Mọi đường có thể tiếp cận tài sản được bảo vệ phải đi qua những điểm thực thi chính sách cần thiết; không được có đường phụ cho phép thao tác tương tự với điều kiện bảo mật yếu hơn.

Điều này liên quan chặt chẽ với:

- **Complete mediation:** kiểm tra quyền phù hợp cho mỗi lần truy cập có ý nghĩa bảo mật.
- **Non-bypassability:** không cho phép đi đường vòng qua bulk API, queue, admin, CDN hay storage để tránh control.
- **Least privilege:** kể cả khi một lớp lỗi, danh tính ở lớp sau không có quyền vượt nhiệm vụ.
- **Secure by default và fail securely:** thiếu danh tính hoặc policy không được biến thành quyền mặc định.
- **Defense in depth:** các lớp kiểm soát khác loại giới hạn hậu quả của một lỗi, thay vì lặp nhiều kiểm tra cùng phụ thuộc một nguồn sai.

Trong module **Secure Design Principles**, mục đích là **xác định trust boundary, giảm attack surface và đánh giá quyết định kiến trúc trước khi triển khai**. Kết thúc bài học, người học có thể vẽ bản đồ enforcement, tìm đường bypass, thiết kế hợp đồng giữa layer và lập bộ test kiểm chứng từ request đến dữ liệu.

## 2. Làm rõ các khái niệm trước khi thiết kế

### 2.1. Module, layer, boundary và enforcement

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Module** | Thành phần có chức năng và giao diện rõ, có thể review/thay thế tương đối độc lập | `report-api`, `export-worker`, `authorization` |
| **Layer** | Mức trách nhiệm trong luồng xử lý | Edge, identity, domain, data, storage |
| **Trust boundary** | Điểm mà dữ liệu/quyền chuyển từ một miền tin cậy sang miền khác | Internet → API, API → worker, worker → DB |
| **Policy** | Quy tắc mô tả khi nào hành động được phép | “Chỉ chủ thể có `document:export` mới được xuất tài liệu trong scope được cấp” |
| **PEP** (Policy Enforcement Point) | Nơi **thực sự chặn hoặc cho phép hành động** | API handler, worker, database policy, storage IAM |
| **PDP** (Policy Decision Point) | Logic/thành phần ra quyết định quyền | Thư viện policy hoặc dịch vụ phân quyền |
| **Enforcement coverage** | Tập đường truy cập tài sản đã được bảo vệ bằng PEP phù hợp | API đơn, batch, job, download, admin |
| **Bypass path** | Một đường tới cùng tài sản nhưng không chịu yêu cầu bảo vệ tương đương | Gọi backend trực tiếp qua NodePort, truy cập file public |

**PDP không thay thế PEP.** Có một dịch vụ phân quyền tốt chưa đủ nếu một endpoint không gọi quyết định, một worker bỏ qua kết quả hoặc một cache trả dữ liệu trước điểm kiểm tra. Ngược lại, rải chính sách tự viết ở mọi lớp nhưng không có cách quản lý thống nhất có thể khiến kết quả **ALLOW/DENY** mâu thuẫn nhau.

### 2.2. Authentication, authorization và scope không giống nhau

Một chuỗi quyết định thường gồm:

1. **Authentication:** người gọi hoặc workload là ai? Bằng chứng danh tính có hợp lệ ở thời điểm và ngữ cảnh này không?
2. **Authorization:** chủ thể được phép thực hiện **action** nào trên **resource** nào?
3. **Scope enforcement:** thao tác thực tế có bị giới hạn vào tenant, bản ghi, file và trường dữ liệu đã được cho phép?
4. **Business validation:** resource có đang ở trạng thái cho phép thao tác, và tác động có hợp lệ với nghiệp vụ không?

Một token đăng nhập hợp lệ **không tự cho quyền** đọc mọi đối tượng. Một service account có quyền truy cập DB **không tự chứng minh** rằng tác vụ được người dùng ủy quyền hợp lệ. Một địa chỉ IP nội bộ **không tự là bằng chứng danh tính hoặc quyền**.

### 2.3. Không hiểu thành “lặp nguyên xi mọi kiểm tra ở mọi lớp”

Không cần database biết cách xác minh MFA của người dùng, hoặc gateway hiểu toàn bộ quy tắc “hóa đơn đã khóa thì không được sửa”. Thiết kế tốt **phân công trách nhiệm**, đồng thời bảo đảm không có đường nào hoàn thành một thao tác nhạy cảm mà thiếu những điều kiện bắt buộc.

Ví dụ: gateway xác minh token và chặn nguồn request không hợp lệ; Document Service kiểm tra quyền trên đối tượng cụ thể; database cưỡng chế tenant scope và quyền của workload; object storage mặc định private. Đây là **các giới hạn bổ sung**, không phải bốn bản sao của một điều kiện mơ hồ.

## 3. Xây dựng bản đồ những lớp thực sự chạm tới tài sản

Ví dụ một SaaS có khách hàng **tenant A** và **tenant B**, cung cấp tính năng đọc, sửa và xuất tài liệu.

~~~mermaid
flowchart LR
    U["Client / Internet"] --> E["CDN / Gateway"]
    E --> API["Document API"]
    API --> PDP["Policy logic"]
    API --> CACHE[("Private cache")]
    API --> DB[("Database")]
    API --> JOB["Export job store"]
    JOB --> W["Export worker"]
    W --> DB
    W --> STORE[("Private object storage")]
    U --> DL["Download endpoint"]
    DL --> STORE
    API --> AUDIT["Audit / telemetry"]
    W --> AUDIT
~~~

Lưu ý các mũi tên trong sơ đồ chỉ mô tả **luồng dự kiến**, không chứng minh rằng từng kết nối đã có policy thực thi. Cần xác nhận các cổng truy cập khác như endpoint nội bộ, gRPC, tài khoản quản trị DB, công cụ hỗ trợ, backup, script và object URL trực tiếp.

### 3.1. Ma trận trách nhiệm enforcement

| Lớp | Security decision/control chủ yếu | Không nên kỳ vọng nó giải quyết thay |
|---|---|---|
| **CDN/edge** | Tách public/private response, chính sách cache, TLS ở điểm phù hợp, hạn chế một số lưu lượng | Quyền nghiệp vụ theo từng document |
| **Gateway/ingress** | Xác thực người gọi khi phù hợp, kiểm tra issuer/audience, định tuyến, giới hạn request | Tenant ownership thực của mỗi bản ghi |
| **Service/API** | Quyền subject–action–resource–context, kiểm tra trạng thái, lọc field | Giới hạn tất cả quyền SQL nếu service bị chiếm |
| **Domain/policy module** | Định nghĩa quy tắc quyền nhất quán, phân biệt hành động | Tự chặn truy cập nếu một route không gọi nó |
| **Database** | Quyền kỹ thuật, tenant-scoped query, RLS/constraint khi phù hợp | Mọi quy trình phê duyệt, quyền đối với response cache |
| **Cache/search** | Ngăn trộn dữ liệu và quyền giữa tenant/principal; TTL/invalidation | Thay thế hoàn toàn bước authorize khi trả dữ liệu nhạy cảm |
| **Queue/job store** | Nguồn producer, trạng thái và tính toàn vẹn metadata tác vụ | Đảm bảo người khởi tạo vẫn còn quyền tại thời điểm worker chạy |
| **Worker** | Kiểm tra thẩm quyền job và resource; không tin payload do client ảnh hưởng | Sử dụng service identity làm quyền vô hạn |
| **Object storage/download** | Object private, IAM scope, thời hạn/điều kiện tải | Tự hiểu việc người dùng vừa bị thu hồi membership nếu chỉ dùng presigned URL |
| **Control plane/admin** | Phân quyền thao tác vận hành, thay đổi policy, break-glass và audit | Mặc định bỏ qua quyền vì “nhân viên nội bộ” |

### 3.2. Định nghĩa chính xác một đường truy cập

Một đường truy cập không chỉ là URL. Có thể mô tả:

~~~text
ENTRY POINT -> PRINCIPAL -> ACTION -> RESOURCE
           -> POLICY DECISION -> ENFORCEMENT POINT
           -> DATA/EXTERNAL SIDE EFFECT -> AUDIT
~~~

Ví dụ `POST /documents/{id}/export` và job `export-document` đi tới **cùng tài liệu**, nhưng diễn ra ở các thời điểm khác nhau, dùng danh tính khác nhau và có thể tạo file từ dữ liệu khác. Cả hai phải có hợp đồng quyền phù hợp để không thành đường bypass.

## 4. Trust boundary: dữ liệu đã đi qua một layer chưa chắc đáng tin

Ở mỗi ranh giới, hãy hỏi **ai có thể tạo hoặc thay đổi thông tin được dùng làm thẩm quyền**.

| Ranh giới | Giá trị cần nghi ngờ | Nguy cơ nếu tin sai |
|---|---|---|
| Client → gateway | Token chưa xác minh, `X-User`, `X-Tenant`, path/query/body | Mạo danh hoặc tự chọn tenant B |
| Gateway → service | Header forwarded, claim thiếu audience, request không thực sự qua gateway | Bypass xác thực bằng direct service access |
| Service → policy | Resource ID do client gửi, metadata stale | Cấp quyền trên sai object hoặc sai version |
| Service → database | Tenant context tự khai, query thiếu điều kiện | BOLA/IDOR, đọc/ghi bản ghi chéo tenant |
| Service → cache | Key không mang scope, value do producer khác ghi | Cache hit trả dữ liệu sai principal |
| API → queue | `job_id`, `tenant_id`, `approved=true` | Worker thực hiện job chưa được ủy quyền |
| Worker → storage | Object key tự khai, URL ký sai scope | Tải/sửa file của tenant khác |
| Operator → hệ thống | Tài khoản admin dùng chung, cờ bypass hoặc backfill script | Bỏ mọi enforcement mà không có phê duyệt |

**Một trường được xác minh có thể chỉ đáng tin trong một phạm vi.** Token chứng minh danh tính theo issuer và audience không tự chứng minh quyền sửa tài liệu. Chữ ký webhook hợp lệ chứng minh message phù hợp với khóa của đối tác theo các giả định tương ứng, không tự chứng minh merchant trong body thuộc đối tác đó.

### 4.1. Header định danh do gateway chèn

Nếu backend dùng `X-Authenticated-User` do gateway chèn, cần bảo đảm:

1. Gateway **xóa hoặc ghi đè** giá trị client có thể cung cấp.
2. Backend chỉ chấp nhận kênh gọi từ gateway/workload được xác minh.
3. Direct connection vào backend, cổng debug và service alias không tạo đường bypass.
4. Header có hợp đồng về định dạng, phạm vi, thời gian, và không được dùng vượt những gì gateway đã xác minh.

Ở môi trường phức tạp, dùng token/identity có xác minh tại service hoặc cơ chế service-to-service authentication có thể phù hợp hơn việc tin một header truyền qua hạ tầng không được kiểm soát. Cần chọn giải pháp dựa trên threat model.

## 5. Các kiểu bypass layer enforcement thường gặp

| Kiểu bypass | Đường thông thường | Đường bị bỏ sót | Hệ quả |
|---|---|---|---|
| **Direct backend access** | Internet → gateway → service | Gọi service/port riêng không qua gateway | Né rule xác thực, rate limit hoặc chính sách mạng |
| **Sibling route** | `GET /documents/{id}` có authz | `/documents/{id}/preview` thiếu authz | Lộ nội dung qua preview |
| **Bulk/import** | API sửa từng document có object check | CSV/batch chỉ kiểm tra role chung | Thao tác vượt quyền hàng loạt |
| **Async worker** | API kiểm tra permission khi tạo job | Worker tin `tenant_id` trong message | Export dữ liệu tenant khác |
| **Cache-hit bypass** | API authorize rồi đọc DB | CDN/shared cache trả trước auth | Trả dữ liệu của user/tenant khác |
| **GraphQL nested resolver** | Root query có authz | Resolver phụ đọc attachment theo ID | Lộ resource ngoài scope |
| **Storage direct access** | Download qua API kiểm tra quyền | Public object hoặc URL ký không giới hạn | Bỏ qua kiểm tra tải/thu hồi |
| **Admin/support** | Người dùng qua API giới hạn | Support script dùng DB admin toàn cục | Truy cập/sửa dữ liệu không có audit/scope |
| **Fallback path** | Policy service hoạt động thì kiểm tra | Timeout → `ALLOW` để giữ uptime | Sự cố thành mở quyền |
| **Legacy version** | v2 có chính sách mới | v1/endpoint cũ vẫn mở | Kẻ tấn công chọn phiên bản yếu |
| **Event/webhook** | API yêu cầu quyền tài nguyên | Event handler tin body có chữ ký nhưng không mapping object | Ghi trạng thái sai tenant |
| **Data pipeline** | App đi qua policy service | ETL/backfill ghi thẳng bảng | Bỏ business invariant và audit |

Một danh sách route đơn lẻ **không đủ**. Cần inventory cả protocol, port, job type, consumer, storage key, database role và luồng admin/restore có khả năng làm thay đổi tài sản.

## 6. Đặt điều kiện quyền ở domain, không rải rác trong controller

Một lỗi kiến trúc thường thấy là controller A gọi `checkPermission()`, controller B quên gọi, còn worker C dùng một bộ rule khác. Phân module phù hợp có thể giúp **tái sử dụng cùng mô hình chính sách** trong khi giữ enforcement ở các điểm thực thi riêng.

### 6.1. Mô hình policy thống nhất

~~~text
ALLOW document:read nếu:
  principal đã được xác thực và hợp lệ;
  principal có membership/grant phù hợp với document.tenant_id;
  resource còn tồn tại và thuộc scope được cấp;
  classification và điều kiện bổ sung đều thỏa.

ALLOW document:export nếu:
  mọi điều kiện đọc cần thiết thỏa;
  principal có quyền document:export;
  job/resource/snapshot nằm trong phạm vi được cấp.

ALLOW document:update nếu:
  principal có quyền document:update trên resource;
  document chưa khóa;
  những field được thay đổi nằm trong phạm vi cho phép.

Mặc định: DENY, kể cả khi thiếu dữ liệu quyết định quan trọng.
~~~

Đây là **policy minh họa**. Trong sản phẩm thật, điều kiện đọc không nhất thiết là tập con của export; phải ghi chính xác theo nghiệp vụ. Mỗi điều kiện quan trọng cần nguồn dữ liệu đáng tin và testcase.

### 6.2. Mã giả minh họa enforcement cho API đọc tài liệu

~~~python
def read_document(request, document_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    try:
        # Tenant từ URL chỉ là lựa chọn, không phải bằng chứng quyền.
        if not policy.has_tenant_access(principal, requested_tenant):
            return response(404)

        # Nguồn metadata là server, không dựa vào body/header client.
        doc = repository.find_metadata(
            document_id=document_id,
            tenant_id=requested_tenant,
        )
        if doc is None:
            return response(404)

        if not policy.can(principal, "document:read", doc):
            audit.denied(principal.id, "document:read", document_id)
            return response(404)

        # Lệnh đọc vẫn ràng buộc object và tenant.
        data = repository.read_document_scoped(
            document_id=doc.id,
            tenant_id=doc.tenant_id,
            expected_version=doc.version,
        )
        if data is None:
            return response(409)
    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "document:read")
        return response(503)  # Không mở quyền khi thiếu quyết định.

    return response(200, serialize_authorized_fields(principal, data))
~~~

**Mã giả, chưa phải code production:** Cần xử lý tính nhất quán metadata và dữ liệu, quyền trên từng field, lỗi DB, thu hồi membership và audit phù hợp. `404` thay `403` có thể giảm lộ sự tồn tại của object trong một số hợp đồng, nhưng **không tự tạo phân quyền**. Đường cache hit, preview, export và download vẫn cần quyền tương ứng.

### 6.3. Những gì module policy phải cung cấp

- **Giao diện rõ** như `can(principal, action, resource, context)` với kiểu kết quả và lỗi được đặc tả.
- **Nguồn thẩm quyền** cho membership, ownership, role, grant, classification và trạng thái.
- **Phân biệt DENY với lỗi không thể quyết định**; caller nhạy cảm không tự đổi lỗi thành ALLOW.
- **Phiên bản/kiểm thử** để nhiều service cùng triển khai logic nhất quán.
- **Tính mới** của quyền khi cache, revoke, chuyển tenant hoặc thay policy.
- **Audit có context an toàn** để giải thích quyết định mà không lộ dữ liệu bí mật.

Một policy service tập trung có thể giảm trùng logic nhưng cũng tạo phụ thuộc chung. Cơ chế thư viện chung có thể đơn giản hơn nếu triển khai/test đồng bộ. Chọn hướng dựa trên rủi ro, khả năng vận hành và thời gian thu hồi yêu cầu.

## 7. Gateway enforcement: quan trọng nhưng không đủ

Gateway thường thấy nhiều request nên thuận tiện cho xác thực và chính sách cross-cutting. Tuy vậy, gateway có thể **không sở hữu đầy đủ dữ liệu nghiệp vụ** để biết `document_id=123` thuộc tenant nào hoặc Alice có được xuất tài liệu bị gắn nhãn nhạy cảm hay không.

### 7.1. Phân công hợp lý

| Gateway thường phù hợp | Domain service vẫn phải chịu trách nhiệm |
|---|---|
| Xác thực token theo issuer, audience, expiry, thuật toán cho phép | Quyền trên object/thao tác cụ thể |
| Giới hạn payload, rate, bảo vệ route public | Kiểm tra business invariant, ownership và trường dữ liệu |
| Chặn route quản trị không được public | Kiểm tra scope của operator/support |
| TLS termination và forwarding theo hợp đồng | Không tin forwarded identity nếu không chứng minh nguồn |
| Telemetry truy cập và policy kỹ thuật chung | Audit thay đổi nghiệp vụ và resource owner |

### 7.2. Backend bị gọi trực tiếp

Ngay cả khi ingress không công khai Service, vẫn nên kiểm tra:

- Load balancer phụ, port cũ, DNS/hostname khác, IPv6 và endpoint thử nghiệm.
- Kubernetes `NodePort`, host networking, port-forward hoặc đường quản trị **theo quyền thực tế**.
- Truy cập service-to-service từ workload bị chiếm.
- gRPC endpoint hoặc internal API nhận cùng hành động nhưng thiếu authz.
- Các health/debug route có thể đọc dữ liệu hoặc thay đổi trạng thái.

NetworkPolicy, firewall và service mesh có thể giảm đường truy cập trái phép; **cần xác minh runtime enforcement** và lưu ý network policy không hiểu quyền theo từng tài liệu. Nếu một request vẫn đến được service qua kênh hợp lệ, service phải kiểm tra quyền nghiệp vụ.

## 8. Lớp dữ liệu: enforcement ngay tại điểm đọc và ghi

Một lớp service có thể bỏ sót điều kiện tenant trong truy vấn mới. Tầng dữ liệu nên có giới hạn bổ sung, tùy lựa chọn lưu trữ và threat model.

### 8.1. Query scope là bảo vệ thiết thực

~~~sql
-- :tenant_id đến từ ngữ cảnh đã được xác minh phía server.
SELECT document_id, tenant_id, title, classification
FROM documents
WHERE document_id = :document_id
  AND tenant_id = :tenant_id;

-- Scope cần có cả tại thời điểm ghi, không chỉ lúc đọc metadata.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'EDITABLE';
~~~

Kiểm tra số dòng được sửa và quyền `document:update` trước khi ghi. Query trên **chưa xử lý hết** điều kiện quyền chia sẻ/nhãn nhạy cảm; dùng thêm logic tương ứng. `:tenant_id` phải đến từ nguồn có thẩm quyền, không đơn thuần gán bằng giá trị client đưa vào.

### 8.2. Row-level security, schema hoặc database tách biệt

Các phương án khác nhau:

| Thiết kế dữ liệu | Lợi ích | Điểm dễ bị bypass |
|---|---|---|
| Query scoped ở repository | Dễ tích hợp vào service và test | Developer dùng query khác quên tenant condition |
| RLS tại database | Có thể chặn truy cập hàng ngoài scope ngay ở DB | DB role bypass/owner, tenant context giả, connection pool giữ trạng thái |
| Schema/database riêng mỗi tenant | Có thể giảm chung state và blast radius | Router/credential nhầm tenant, migration/backfill dùng admin toàn cục |
| Service/credential tách theo thao tác | Ít quyền kỹ thuật hơn | Workload vẫn dùng quyền rộng khi cấp nhầm hoặc policy data thiếu |

**RLS không phải lá bùa bảo mật.** Với cơ chế dựa vào session variable, cần bảo đảm principal không thể tùy ý đặt tenant context khác qua SQL injection hoặc đường gọi không tin cậy; role ứng dụng không có đặc quyền bypass; pool connection không rò context giữa request. Đã có RLS cũng không đồng nghĩa service có thể bỏ kiểm tra quyền `document:export` hoặc `document:approve`.

### 8.3. Tránh TOCTOU và trạng thái thay đổi đồng thời

Giả sử Alice được sửa document D thuộc tenant A tại `t0`, nhưng trước khi lệnh ghi xảy ra, D được chuyển sang B. Nếu tầng dữ liệu ghi chỉ theo ID, nó có thể sửa tài liệu B bằng quyền cũ. Có thể dùng conditional write, transaction, version/revision, hoặc locking phù hợp để gắn phạm vi quyền với **tác động thực**.

Không có một mẫu transaction duy nhất cho mọi luồng; cần mô tả điều gì xảy ra khi membership hoặc object owner thay đổi giữa bước đọc, xác minh và ghi. Những hành động bất đồng bộ càng cần quy tắc thời hạn rõ ràng.

## 9. Cache cũng là một đường enforcement

Một hệ thống có thể kiểm tra quyền đúng ở service và DB nhưng vẫn lộ dữ liệu nếu **CDN, gateway hoặc application cache trả response trước khi service được gọi**.

### 9.1. Anti-pattern: cache hit bypass quyền

~~~python
# KHÔNG AN TOÀN: dữ liệu riêng bị trả trước khi xác thực/phân quyền.
def get_document_bad(request, doc_id):
    cached = cache.get("doc:" + doc_id)
    if cached is not None:
        return response(200, cached)

    principal = authenticate(request)
    if principal is None:
        return response(401)
    return response(200, repository.read(doc_id))
~~~

Cần kiểm tra quyền trước khi trả dữ liệu riêng hoặc thiết kế cơ chế cache **đã ràng buộc đúng scope và tính mới của quyền**. Một cache key chứa tenant chưa đủ nếu người dùng cùng tenant có quyền khác nhau, hoặc quyền đã bị thu hồi.

### 9.2. Quy tắc thiết kế cache

- **Phân loại response:** public, tenant-scoped, user-scoped hay secret.
- Dữ liệu riêng không được shared-cache qua CDN theo URL chung nếu không có kiểm soát tương ứng.
- Cache key dùng **tenant/resource/scope đã xác minh**, không lấy `X-Tenant` tự khai làm quyền.
- Cache hit vẫn phải thỏa **authorization và field filtering** theo contract.
- Cache `ALLOW` có giới hạn TTL/invalidation để thu hồi quyền trong thời hạn cam kết.
- Khi mất policy service, không trả dữ liệu nhạy cảm từ cache như một “fallback” không giới hạn.
- Có test A → B và B → A trên cache miss, hit, stale, multi-replica và CDN thật.

Ví dụ header cho response không được lưu qua HTTP cache:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"document_id":"doc-A","title":"Confidential"}
~~~

`Cache-Control: no-store` là hướng dẫn cho cache tuân thủ HTTP, **không thay authorization** và không bảo đảm một CDN bị cấu hình override sẽ tuân thủ. Nếu dùng `Vary` hoặc cache key tùy biến, vẫn phải kiểm chứng từng cấu hình runtime.

## 10. Queue và worker: ranh giới không được đi đường vòng

Một job export thường có ba thời điểm bảo mật:

1. **Tạo job:** ai yêu cầu, được phép xuất resource nào?
2. **Thực thi job:** có đúng job được xác minh, đúng tài nguyên/tenant và chính sách còn hiệu lực theo hợp đồng?
3. **Tải kết quả:** ai được phép nhận file đã tạo, hoặc capability đã cấp có scope/thời hạn gì?

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Report API
    participant J as Job store
    participant W as Export worker
    participant DB as Database
    participant OS as Object storage
    U->>API: POST export(document_id)
    API->>API: Xác thực + phân quyền object/action
    API->>J: Lưu job, requester, scope, revision
    J-->>W: job_id / tín hiệu xử lý
    W->>J: Đọc nguồn job + status + delegated authority
    W->>W: Xác minh quyền và trạng thái theo thời điểm xử lý
    W->>DB: Đọc với tenant/resource scope
    DB-->>W: Dữ liệu trong phạm vi
    W->>OS: Lưu file private theo job và scope
    W->>J: Cập nhật trạng thái, audit
    U->>API: GET export(job_id)
    API->>API: Kiểm tra quyền download/capability
    API-->>U: File/URL được giới hạn
~~~

### 10.1. Không tin một cờ “đã kiểm tra ở API”

Job chứa `authorized=true` hoặc `tenant_id=B` **không tự là thẩm quyền** khi thông tin này có thể bị giả hoặc sửa. Worker cần kiểm tra producer, nguồn job store, trạng thái, phiên bản, tenant/resource scope được kiểm chứng và chính sách thời gian hiệu lực. Queue ACL/IAM giúp giảm khả năng chèn job, nhưng **message từ queue không tự bảo đảm quyền nghiệp vụ**.

### 10.2. Quyền tại thời điểm tạo và thời điểm chạy

Hai contract có thể phù hợp với nghiệp vụ khác nhau:

- **Reauthorize at execution:** worker yêu cầu quyền của người khởi tạo còn hiệu lực trước khi đọc/ghi.
- **Authorized snapshot có hạn:** một job đã được chấp thuận có thể hoàn thành trong phạm vi/thời hạn đã định, dù membership thay đổi, nếu sản phẩm có lý do và kiểm soát thu hồi rõ.

Không âm thầm chọn lựa thứ hai chỉ vì dễ triển khai. Với dữ liệu nhạy cảm hoặc thao tác cấp/xóa quyền, nên cân nhắc kiểm tra lại gần thời điểm thực thi và quản lý quyền tạm thời chặt chẽ.

### 10.3. Duplicate, retry và replay

Message có thể lặp, job có thể chạy đồng thời và worker có thể chết sau khi tạo side effect nhưng trước khi ghi `COMPLETED`. Cần job state machine, idempotency key/ràng buộc bền vững, conditional transition, giới hạn retry và cơ chế đối soát phù hợp. Công cụ replay quản trị **không được tự bỏ qua phân quyền** chỉ vì cần xử lý sự cố.

## 11. Storage và đường tải file: không cho bypass bằng object URL

Giả sử API trả file thông qua endpoint có `document:download`, nhưng bucket chứa kết quả export được đặt public. Người có URL có thể truy cập file **không cần đi qua API**. Khi đó application authorization đã trở thành đường tùy chọn.

Thiết kế cần:

- Bucket/object private theo mặc định, không cấp anonymous access ngoài mục đích đã được review.
- Danh tính API/worker chỉ có quyền đọc/ghi object cần thiết; kiểm tra effective IAM.
- Object key/file ID không được coi là bằng chứng quyền chỉ vì khó đoán.
- Mapping `job → tenant → resource → output` nằm tại nguồn đáng tin, tránh user tự khai key.
- Đường tải qua API cần kiểm tra principal/action/resource và chính sách thu hồi.
- Nếu dùng **presigned URL**, phải công nhận đây thường là **bearer capability**: người nắm URL có thể tải trong thời hạn cấp, không nhất thiết còn phiên đăng nhập tại API.
- Giới hạn action/object/thời gian của URL, tránh log URL nhạy cảm và lựa chọn cơ chế khác nếu cần thu hồi gần như tức thời.

**Một cơ chế storage-side authorization không thay thế hoàn toàn domain authorization**; hai lớp có trách nhiệm khác nhau và phải được phối hợp để không có đường vòng.

## 12. Modularity: thiết kế hợp đồng giữa module thay vì để các giả định ẩn

Một layer nên **cung cấp những thuộc tính mà lớp sau có thể kiểm tra**, không chỉ gắn cờ “an toàn”.

### 12.1. Hợp đồng danh tính và ngữ cảnh

Ví dụ hợp đồng request context ở mức thiết kế:

~~~text
AuthenticatedContext {
  principal_id: ID đã xác minh;
  identity_source: issuer/workload đáng tin;
  audience: dịch vụ/luồng được phép;
  authenticated_at / expires_at: thời gian áp dụng nếu cần;
  requested_tenant: lựa chọn đã được đối chiếu membership;
  trace_id: định danh phục vụ điều tra, KHÔNG phải quyền.
}
~~~

**Không nên gửi một JSON tự khai từ client rồi đổi tên thành `AuthenticatedContext`.** Ngữ cảnh phải được xây từ dữ liệu server xác minh hoặc từ bằng chứng có thể kiểm tra tại ranh giới tin cậy. Service nhận phải biết trường nào có thể tin, trong phạm vi nào và chuyện gì xảy ra khi thiếu.

### 12.2. Hợp đồng giữa policy module và service

~~~text
Decision {
  principal;
  action;
  resource_id;
  resource_tenant_id;
  applicable_constraints;
  policy_revision;
  result: ALLOW | DENY;
  expiry / freshness: nếu cache quyết định;
}
~~~

Điều quan trọng:

- Quyết định phải gắn với **subject, action, resource và context**, không chỉ `isAdmin=true`.
- Không cho một service dùng `ALLOW document:read` để ngầm cấp `document:export`.
- Có kết quả rõ khi không xác minh được thông tin cần thiết; caller không tự gán `ALLOW` vì dependency lỗi.
- Tài liệu hóa việc policy có cần tính nguyên tử với thay đổi dữ liệu hay không.
- Version hóa các điều kiện bảo mật khi triển khai nhiều service không cùng lúc.

### 12.3. Hợp đồng worker

Một job contract có thể gồm `job_id`, `initiator_id` đã xác minh, `tenant_id`/resource mapping từ server, `action`, `snapshot_revision`, `state`, `expires_at`, `policy_version`, `idempotency_key`. Không cần chép token dài hạn của người dùng vào queue; tránh để worker nhận quyền toàn cục chỉ vì một tác vụ.

Khi cần ủy quyền dài hơn thời gian phiên của người khởi tạo, mô hình **delegated authority** phải có scope, TTL, nguồn cấp và cách thu hồi riêng.

## 13. Phòng vệ chiều sâu không phải nhân bản một điểm lỗi chung

Một thiết kế có gateway, application middleware và DB policy có vẻ có ba lớp. Nhưng nếu cả ba cùng tin `tenant_id` không xác minh do client đưa vào, chúng có thể bị vượt qua bởi **cùng một đầu vào sai**.

### 13.1. Đánh giá tính độc lập của lớp

| Tình huống | Tại sao chưa là defense in depth tốt | Hướng cải thiện |
|---|---|---|
| Gateway và service đều tin header `X-Role` từ client | Hai lớp dùng cùng bằng chứng giả | Xác thực nguồn header và quyền resource thực |
| Service và RLS dùng `tenant_id` từ body | Cùng một nguồn sai làm cả hai cho phép | Lấy tenant membership/owner từ nguồn có thẩm quyền |
| Hai middleware cùng gọi một policy với logic sai | Nhân đôi cùng quyết định sai | Kiểm thử policy bằng case âm tính và lớp giới hạn data độc lập |
| IAM worker cho phép mọi bucket vì worker “nội bộ” | Một lỗi worker có blast radius toàn hệ thống | Least privilege thực tế tại storage/DB |
| Gateway có authn nhưng debug port public | Đường bypass không đi qua gateway | Khóa các entry point, kiểm chứng route/runtime |
| CDN trả personalized cache trước khi gọi API | Application PEP không được thực thi | Phân loại response và không shared-cache sai scope |

### 13.2. Cân bằng số lớp và khả năng vận hành

Không nên thêm layer chỉ để sơ đồ “đẹp” nếu nó không xử lý một rủi ro hoặc tạo ra quá nhiều cấu hình khó duy trì. Một PEP hiệu quả cần:

- **Mục tiêu rõ:** nó hạn chế truy cập nào, theo policy nào?
- **Tính bắt buộc:** có đường nào có thể tránh nó?
- **Nguồn tin cậy:** thông tin quyết định có được xác minh không?
- **Hành vi khi lỗi:** policy thiếu/timeout có bị chuyển thành mở quyền không?
- **Bằng chứng:** có testcase chứng minh tại runtime hay chỉ là một config trên giấy?

Điều này kết nối **economy of mechanism** với **layering**: số lớp không phải thước đo bảo mật. Đúng lớp, đúng ranh giới và enforcement có thể kiểm chứng mới là mục tiêu.

## 14. Fail securely: mỗi layer cần một hợp đồng lỗi

Nếu một lớp không thể xác minh điều kiện bảo mật, **đường nhạy cảm không được tự chạy trong chế độ quyền rộng hơn**.

| Lỗi | Anti-pattern | Hành vi cần thiết kế |
|---|---|---|
| Token thiếu/sai | Gateway cho qua “vì internal route” | Từ chối hoặc chuyển sang luồng danh tính khác được xác minh |
| PDP timeout | Service mặc định `ALLOW` | Không thực thi thao tác nhạy cảm; trả lỗi phù hợp |
| Metadata tenant không tải được | Dùng tenant từ query/body làm nguồn thay thế | Không quyết định quyền khi thiếu dữ liệu có thẩm quyền |
| Cache unavailable | Chuyển sang global cache không có scope | Bỏ cache an toàn hoặc degrade, vẫn authorize |
| Worker job store lỗi | Worker tin event queue là job đã duyệt | Dừng/retry theo policy, không tạo side effect |
| DB RLS/schema config lỗi | Dùng role owner/admin để “cho chạy” | Chặn rollout hoặc dừng chức năng phụ thuộc |
| Storage IAM từ chối | Thử service credential quyền cao hơn | Điều tra/sửa quyền đúng scope, không bypass |
| Audit pipeline lỗi | Âm thầm bỏ log thao tác bắt buộc audit | Theo policy: buffer/degrade/deny với hành động nhạy cảm |
| Rollback version | Khôi phục legacy route không có authz | Chặn rollback không an toàn hoặc migration có kiểm soát |

**Fail securely không đồng nghĩa mọi lỗi phải ngắt toàn bộ nền tảng.** Chức năng public/ít nhạy cảm có thể vẫn phục vụ nếu tách biệt và không tạo đường tới tài sản cần bảo vệ. Các hành động có tác động bảo mật cao phải ưu tiên **không cấp quyền khi chưa chứng minh đủ điều kiện**.

### 14.1. “Từ chối” phải tính cả side effect

Một API trả `403` không có nghĩa enforcement đã thành công nếu trước đó job export đã được tạo, message đã đẩy vào queue hoặc tài khoản đã bị cấp role. Trong test phải kiểm tra **DB, queue, object storage, event, audit và hệ thống ngoài**. Với transaction nhiều dịch vụ, cần outbox/idempotency/compensation phù hợp; không hứa rollback nguyên tử khi thực tế không có.

## 15. Control plane và đường quản trị vẫn phải nằm trong bản đồ enforcement

Các thao tác vận hành thường có quyền cao hơn đường request thông thường: sửa IAM, chạy migration, xem dữ liệu khách hàng, replay job, chỉnh cache, đổi firewall và triển khai phiên bản cũ.

### 15.1. Đường hỗ trợ và break-glass

Nếu nhân viên hỗ trợ cần đọc dữ liệu tenant để xử lý ticket, cần quyền theo **danh tính, tenant, ticket, hành động và thời hạn** nếu mô hình nghiệp vụ yêu cầu. Không thiết kế đường `support=true` để tự động bỏ qua authorization.

Với cơ chế khẩn cấp (*break-glass*):

- Danh tính riêng, quyền tối thiểu có thể đáp ứng sự cố.
- Điều kiện kích hoạt và thời hạn rõ, hạn chế bên được cấp.
- Audit/cảnh báo và review sau sự kiện.
- Quy trình hoạt động khi một phụ thuộc lỗi, nhưng không trở thành đường mở quyền thường trực.

### 15.2. Backfill, ETL và khôi phục

Một script ETL ghi trực tiếp DB có thể bỏ business validation hoặc ghi nhầm tenant. Cần xác định data owner, scope, điều kiện chạy, kiểm tra trước/sau, rollback/compensation và audit. **Tính nội bộ của script không thay cho thẩm quyền**. Với dữ liệu nhạy cảm, thực thi qua pipeline được kiểm soát có review và bằng chứng.

### 15.3. Debug, health và route di sản

Health endpoint chỉ nên tiết lộ trạng thái cần thiết; không trả token, secret, config hoặc dữ liệu người dùng. Debug route, Swagger UI, admin endpoint, metrics và phiên bản API cũ phải được inventory; công cụ quan sát có thể chứa thông tin nhạy cảm và cần phân quyền riêng.

## 16. Security invariant cho kiến trúc nhiều layer

Đặt yêu cầu đo kiểm được trước khi triển khai:

| ID | Bất biến cần duy trì | Bằng chứng |
|---|---|---|
| ML-01 | Mọi đường vào có thể thao tác tài sản nhạy cảm đều được liệt kê và có PEP phù hợp | Route, protocol, queue, storage và admin inventory |
| ML-02 | Không một direct backend route nào cung cấp tác động rộng hơn đường chính | Test direct/alternate entry point, network policy |
| ML-03 | Quyền nghiệp vụ xét principal–action–resource–context đáng tin | Unit/integration policy tests |
| ML-04 | Tenant/resource ownership không đến từ thông tin client chưa xác minh | Cross-tenant ID/header/body tests |
| ML-05 | Quyền thực tế của workload/DB/storage giới hạn blast radius | Test IAM, RLS/scoped query và object policy |
| ML-06 | Cache hit không làm bỏ qua kiểm tra quyền hoặc trộn dữ liệu tenant | Test A → B, B → A, permission revoke |
| ML-07 | Worker, batch và import giữ các invariant như thao tác qua API đơn | Differential tests và job state tests |
| ML-08 | Link tải file không mở quyền vượt scope, thời gian và mô hình thu hồi | Test presigned URL, direct object access |
| ML-09 | Thiếu dữ liệu quyền hoặc policy lỗi không tạo tác động trái phép | Fault injection và kiểm tra side effect |
| ML-10 | Quyền/owner thay đổi giữa check và use không gây ghi sai resource | Conditional write, concurrency/TOCTOU tests |
| ML-11 | Phê duyệt, hỗ trợ, admin, ETL và backfill không có bypass ngầm | Role/scope review, audit, test đường quản trị |
| ML-12 | Mỗi module định nghĩa nguồn tin cậy và contract lỗi rõ | Interface review, threat model, ADR |
| ML-13 | Rollout, rollback, feature flag và thay đổi policy không làm xuất hiện legacy path yếu | CI gate, effective config và regression tests |
| ML-14 | Audit thể hiện hành động nhạy cảm và thay đổi control mà không làm lộ secret | Kiểm tra log/permission và điều tra thử |

Các invariant này là **yêu cầu minh họa** cho một hệ thống SaaS, không phải trạng thái đã được xác minh trên production.

## 17. Bộ kiểm thử tìm đường bỏ qua layer enforcement

### 17.1. Ma trận tình huống

| Test | Kịch bản | Kỳ vọng | Liên quan |
|---|---|---|---|
| T01 | User A đọc document A có quyền qua gateway | Thành công, chỉ dữ liệu/field được cấp | ML-03 |
| T02 | User A gửi ID document B qua API | Từ chối, không lộ dữ liệu tenant B | ML-04 |
| T03 | User A đổi `X-Tenant`, `X-Role` hoặc body khai admin | Không mở rộng quyền | ML-04 |
| T04 | Gọi thẳng backend service qua host/port phụ | Không bypass authentication/authorization | ML-01, ML-02 |
| T05 | Dùng endpoint preview/thumbnail của document B | Không lấy được nội dung ngoài quyền | ML-01, ML-03 |
| T06 | Dùng bulk API chứa document A và B | Không sửa/đọc B; atomicity theo contract | ML-07 |
| T07 | GraphQL nested resolver tải attachment B qua quan hệ | Resolver không rò object ngoài scope | ML-01, ML-03 |
| T08 | Tenant A tạo cache; tenant B gọi cùng URL | Không nhận data/metadata của A | ML-06 |
| T09 | User mất quyền rồi đọc dữ liệu còn trong cache | Tuân thủ thời hạn thu hồi đã định | ML-06 |
| T10 | Thao tác ghi chạy với tenant metadata đổi giữa check và use | Không ghi sai tenant, conflict an toàn | ML-10 |
| T11 | Producer giả gửi job export vào queue | Worker không thực thi job không có thẩm quyền | ML-07 |
| T12 | User có quyền tạo job nhưng bị thu hồi trước khi chạy | Hành vi theo policy snapshot/reauthorization rõ | ML-07 |
| T13 | Queue phát lại một job đã COMPLETED | Không tạo side effect ngoài idempotency contract | ML-07 |
| T14 | Worker dùng IAM thử đọc object/bảng tenant khác | Bị giới hạn ở layer dữ liệu theo thiết kế | ML-05 |
| T15 | Object storage được truy cập trực tiếp bằng key đoán được | Không có anonymous access trái policy | ML-08 |
| T16 | User B dùng URL/file export của A | Không tải được trừ khi capability hợp lệ theo contract | ML-08 |
| T17 | PDP/membership service timeout | Không tự `ALLOW`, không tạo job/sửa DB | ML-09 |
| T18 | Cache lỗi hoặc giá trị key thiếu tenant | Không dùng cache sai scope, không lộ dữ liệu | ML-06, ML-09 |
| T19 | User có quyền read nhưng không có quyền export/delete | Không thực hiện action ngoài quyền | ML-03 |
| T20 | Operator support thử xem tenant ngoài scope ticket | Bị từ chối, có audit phù hợp | ML-11, ML-14 |
| T21 | Script/backfill hoặc admin API chạy không có thẩm quyền | Chặn hoặc yêu cầu quyền/phê duyệt tương ứng | ML-11 |
| T22 | Rollback về phiên bản route cũ thiếu authz | Gate ngăn hoặc không cho route cũ phục vụ | ML-13 |
| T23 | Gateway/mesh policy không được áp dụng tại runtime | Test phát hiện fail; không báo đã có control | ML-02, ML-13 |
| T24 | Thay token hợp lệ nhưng sai audience/issuer | Không coi là danh tính cho service đích | ML-02, ML-03 |
| T25 | Webhook ký đúng nhưng tham chiếu resource tenant khác | Không cập nhật ngoài merchant/tenant đã gán | ML-04, ML-07 |
| T26 | Service trả 403 sau khi đã tạo queue message | Test phát hiện side effect trái phép | ML-09 |
| T27 | Có grant chia sẻ hợp lệ trên một document B | Chỉ action và resource trong grant được phép | ML-03 |
| T28 | Thay policy version ở một service nhưng worker chưa cập nhật | Phát hiện drift, không âm thầm mở quyền | ML-12, ML-13 |

T27 là test dương: **không nên cấm mọi chia sẻ liên tenant được cấp rõ ràng**. Isolation và enforcement đúng phải thể hiện **grant có scope**, không biến quyền tạm thành quyền toàn cục.

### 17.2. Kiểm thử từng PEP chưa đủ; cần kiểm thử toàn bộ đường

Một phép thử unit cho `policy.can()` có thể PASS trong khi controller quên gọi nó. Một test DB RLS có thể PASS trong khi CDN trả cache trước khi vào service. Vì vậy cần tối thiểu:

1. **Unit tests** cho policy và các điều kiện dữ liệu.
2. **Integration tests** cho từng đường API/worker/query/queue.
3. **End-to-end negative tests** trên cùng topology routing, CDN, gateway và identity như môi trường đích.
4. **Fault injection** cho timeout, config thiếu, quyền đổi và restart.
5. **Runtime verification** cho hiệu lực network, IAM, DB role, cache rule và object ACL.

Chỉ ghi `PASS` sau khi đối chiếu **response và side effect thực**, không coi việc test mock gọi đúng hàm là bằng chứng hệ thống không bypass.

### 17.3. Mã giả kiểm thử nhất quán các đường

~~~python
# Mã giả lập kế hoạch test; không phải mã đã chạy trên một ứng dụng.
cases = [
    ("alice_A", "document:read", "doc_A_public", "ALLOW"),
    ("alice_A", "document:read", "doc_B_public", "DENY"),
    ("alice_A", "document:export", "doc_A_public", "DENY"),
    ("alice_A", "document:update", "doc_A_locked", "DENY"),
]

for principal, action, resource, expected in cases:
    paths = discover_applicable_paths(action)
    for path in paths:
        result = execute_in_test_environment(path, principal, resource)
        if expected == "DENY":
            assert not result.authorized
            assert no_forbidden_database_queue_or_storage_side_effect(result)
        else:
            assert result.authorized
            assert only_expected_scoped_effects(result)
~~~

Hàm `discover_applicable_paths` cần dựa trên **inventory được quản lý**, không phải đoán từ tên route. Hợp đồng các đường có thể thêm điều kiện riêng (ví dụ export cần quyền cao hơn read); test phải phản ánh quyền thực tế thay vì giả định mọi ALLOW giống nhau.

## 18. Kiểm soát thay đổi để không vô tình tạo layer bypass mới

### 18.1. Trước khi thiết kế/viết code

- Xác định assets, attacker capabilities, trust boundary và yêu cầu quyền.
- Liệt kê đường gọi trực tiếp, qua gateway, queue, data pipeline, admin và file.
- Vẽ sơ đồ **PEP và side effect**; chỉ rõ policy owner cho mỗi hành động/tài nguyên.
- Chọn nguồn identity/tenant/ownership có thẩm quyền và error contract.
- Ghi ADR: vì sao một control ở layer đó, nguy cơ nếu nó lỗi, lớp bổ sung nào giảm tác động.

### 18.2. Trong CI/CD

Một pipeline có thể kiểm tra:

| Gate | Nội dung cần xác nhận |
|---|---|
| Route/job inventory | Đường mới có resource/action, owner và điểm authorize rõ |
| Policy test | Positive/negative cases, role, tenant, object-level scope |
| Configuration review | Gateway/mesh, cache, DB/IAM/storage quyền hiệu lực dự kiến |
| Cross-path regression | API đơn vs bulk/import/worker/download nhất quán về yêu cầu bảo vệ |
| Error/TOCTOU test | Không ALLOW khi lỗi, không side effect trước khi đủ điều kiện |
| Release/rollback | Không bật lại cổng cũ, bypass flag hoặc policy rộng hơn |
| Evidence | Build, policy version, môi trường, kết quả và những rủi ro còn lại |

### 18.3. Khi vận hành

- Theo dõi request bị từ chối ở từng ranh giới, lỗi policy service, truy cập data ngoài scope, drift về policy.
- Cảnh báo khi xuất hiện route admin/public mới hoặc credential storage/DB được mở rộng.
- Kiểm tra access logs tại gateway và application; không suy ra “không có request lạ” nếu một đường direct không gửi log về gateway.
- Có runbook điều tra/cô lập sự cố, thu hồi quyền và xử lý job đang chờ mà không cần tắt security controls.
- Rà soát lại bản đồ enforcement khi thêm service, chuyển ownership, thay CNI, cache/CDN, database hoặc workflow bất đồng bộ.

## 19. Tình huống thực hành: tìm đường vòng trong hệ thống báo cáo

Một SaaS có hai tenant **Lotus** và **Harbor**. Người dùng Minh thuộc Lotus, có `report:read` trên các báo cáo công khai trong Lotus; người dùng Lan thuộc Harbor có `report:read` và `report:export` trong Harbor. Hệ thống:

- Gateway xác thực mọi request `/api/reports/*`, nhưng có một service port nội bộ có thể tới từ nhiều workload khác.
- `GET /reports/{id}` kiểm tra tenant nhưng `GET /reports/{id}/preview` chỉ tra ID.
- API export kiểm tra role rồi gửi `tenant_id` trong body sang queue; worker dùng credential đọc tất cả báo cáo.
- Redis key chỉ có `report_id`; CDN cache `GET /api/reports/*` trong 15 phút.
- Tệp export được ghi vào bucket chung và hỗ trợ download bằng URL có thời hạn 24 giờ.
- Support team có endpoint `/admin/report/reprocess` nhận job ID, không ghi audit.
- Khi policy service lỗi, một nhánh legacy trả `200` từ cache cũ.

### 19.1. Yêu cầu bài tập

1. Liệt kê tối thiểu **tám bypass path** hoặc điểm enforcement không đúng trách nhiệm.
2. Lập ma trận cho gateway, report service, policy, cache, worker, DB và object storage: mỗi lớp cưỡng chế điều gì?
3. Xác định **nguồn tin cậy** của principal, tenant, report owner và delegated authority.
4. Đề xuất luồng export/download có chính sách quyền, idempotency và thu hồi phù hợp.
5. Viết **sáu test âm tính** và **hai test lỗi phụ thuộc/rollback**; kiểm tra cả side effect.
6. Ghi một quyết định kiến trúc: tại sao dùng policy module chung nhưng enforcement vẫn phải đặt tại service/worker/data?

### 19.2. Gợi ý lời giải

**Bypass đáng chú ý:** direct service port không chặn hoặc thiếu danh tính workload; preview thiếu object authorization; worker tin tenant tự khai; service credential quá rộng; Redis key trộn tenant; CDN trả cache trước API; URL tải file không ràng buộc mô hình quyền/thu hồi mong muốn; admin reprocess thiếu quyền/audit; legacy fail-open khi PDP lỗi.

**Ma trận đề xuất:**

| Layer | Trách nhiệm chính | Bằng chứng |
|---|---|---|
| Gateway/ingress | Authentication, routing, deny public admin, limit request | Test token và direct route, effective network |
| Report service | Membership, `report:read/export` trên report/tenant thật, giới hạn field | Test BOLA/IDOR và permission matrix |
| Policy module | Một contract quyền nhất quán, version, lỗi rõ | Unit/integration policy cases |
| Cache | Private scoped key, authorize trên hit/miss, revoke TTL, CDN no-store | Test A → B, cache stale, grant revoke |
| Job store/worker | Xác minh source job, scope, thời hạn, resource và idempotency | Fake/replay/revoke job tests |
| DB/storage | Scoped query/IAM, object private, đường tải có quyền/capability | Test effective role, object ngoài scope |
| Admin/support | Identity, ticket/scope/time/audit, không có implicit bypass | Test reprocess trái quyền và audit |

**Test đề xuất:** Minh mở preview Harbor; Minh thay `tenant_id` thành Harbor trong job; Minh gọi route backend trực tiếp; Lan gọi cache ngay sau request Lotus; worker nhận message giả; Minh thử tải file Harbor; policy timeout nhưng có cache ALLOW cũ; rollback bật lại export legacy không authorize. Với mỗi test, xác nhận **không lộ nội dung, không tạo file, không sửa DB, không tạo job trái quyền**.

**Quyết định kiến trúc:** dùng policy module chung để giảm sai khác trong luật `report:*`; đặt PEP tại Report Service và Worker vì chúng tạo tác động nghiệp vụ, bổ sung tenant scope/least privilege ở data và storage, tách cache public/private và kiểm tra các đường direct. Một policy server duy nhất không thể bảo vệ một route mà không gọi nó; network isolation một mình cũng không hiểu report ownership.

## 20. Checklist cuối trước khi triển khai

- [ ] Đã kiểm kê mọi entry point tới dữ liệu và hành động: gateway, direct service, API phụ, GraphQL, batch, import, worker, admin và storage.
- [ ] Có sơ đồ trust boundary và ma trận module/layer → tài sản → hành động → PEP → owner.
- [ ] Phân biệt authentication, authorization, tenant scope, business validation và data access.
- [ ] Principal/tenant/resource owner được xác minh từ nguồn có thẩm quyền, không tin header/body tự khai.
- [ ] Không có route nhạy cảm chỉ được bảo vệ bởi giả định “đã qua gateway”.
- [ ] Service domain kiểm tra action/resource phù hợp; read không mặc nhiên đồng nghĩa export/update/delete.
- [ ] Query/DB role/RLS/constraint giới hạn truy cập thực tế; test với tenant và trạng thái đổi.
- [ ] Cache hit, CDN, search, count và export artifact không trả dữ liệu trước mediation hợp lệ.
- [ ] Queue/job/worker kiểm tra producer, quyền job, object, trạng thái và tính mới của thẩm quyền.
- [ ] Object storage private theo mặc định; quyền download/presigned URL/TTL có contract rõ.
- [ ] Workload identities, network, IAM và data permissions tuân thủ least privilege.
- [ ] Policy module có contract, version, nguồn dữ liệu tin cậy và hành vi lỗi không fail-open.
- [ ] Các lớp bổ sung không cùng tin một tham số sai; đã đánh giá common-mode failure.
- [ ] Admin/support/ETL/backfill/replay/break-glass có quyền, phạm vi, thời hạn và audit.
- [ ] Đã chạy test direct route, cross-tenant, endpoint phụ, cache hit, fake job, storage direct và policy timeout.
- [ ] Mỗi test từ chối có xác nhận không có side effect ở DB/queue/storage và dịch vụ ngoài.
- [ ] Rollout/rollback, feature flags và phiên bản legacy không làm khôi phục đường bypass.
- [ ] Có bằng chứng của effective configuration/runtime, policy version, build, owner và rủi ro tồn dư.
- [ ] Có quy trình đánh giá lại khi thêm service, thay trust boundary, cache, IAM, topology hoặc business action.

**Kết luận:** **Modularity và layering** giúp hệ thống dễ thiết kế và bảo trì, nhưng một lớp bảo mật chỉ có giá trị khi **mọi đường truy cập cần thiết thực sự đi qua enforcement của nó**. Đừng đánh đồng “request đã xác thực” với “action trên resource được cho phép”, hoặc “service nội bộ” với “nguồn tin cậy”. Hãy tách trách nhiệm rõ giữa gateway, domain, data, worker, cache và storage; định nghĩa hợp đồng quyền và lỗi; giảm những đường truy cập không cần thiết; cuối cùng kiểm thử **đường thường, đường phụ và đường lỗi** để có bằng chứng thiết kế an toàn trước triển khai.
