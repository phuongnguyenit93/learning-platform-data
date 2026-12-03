# Kiểm tra tenant boundary theo nguyên tắc Complete Mediation

## 1. Vì sao kiểm tra tenant boundary không thể chỉ thực hiện một lần?

Trong hệ thống **multi-tenant**, nhiều khách hàng hoặc tổ chức (*tenant*) sử dụng chung một ứng dụng, một cụm dịch vụ hay một phần hạ tầng dữ liệu. Mục tiêu quan trọng là đảm bảo người dùng và dịch vụ của tenant A **không thể đọc, sửa, xóa hoặc gây tác động** lên tài nguyên của tenant B nếu không có quyền chia sẻ liên tenant được cấp rõ ràng.

Nguyên tắc **Complete Mediation** yêu cầu **mọi lần truy cập tới một đối tượng được bảo vệ phải chịu kiểm tra quyền phù hợp**. Không được giả định rằng một quyết định đã đưa ra tại điểm trước đó sẽ mãi đúng cho mọi tài nguyên, hành động, thời điểm hoặc đường xử lý tiếp theo.

Ví dụ, người dùng có token hợp lệ với vai trò `invoice_viewer` trong tenant A. Họ gọi `GET /invoices/inv-B72` để xem hóa đơn của tenant B. **Xác thực thành công không phải là quyền truy cập hóa đơn B**. Hệ thống phải kiểm tra danh tính, vai trò, phạm vi tenant **và đối tượng cụ thể** trước khi trả dữ liệu.

Lỗi có thể xuất hiện cả khi endpoint chính đã làm đúng:

- API tìm kiếm chỉ lọc theo tenant ở trang đầu nhưng không lọc khi phân trang.
- API xuất file dùng một worker có quyền toàn cục và tin `tenant_id` trong job.
- Cache dùng khóa chỉ chứa `invoice_id` rồi trả dữ liệu tenant khác.
- Đường tải tệp đính kèm dùng URL lâu dài và không còn kiểm soát quyền theo chính sách yêu cầu.
- Một endpoint hỗ trợ vận hành hoặc GraphQL resolver không dùng chung phép kiểm tra quyền.
- Thành viên đã bị thu hồi quyền nhưng quyền cache hoặc job cũ vẫn được sử dụng ngoài thời hạn cam kết.

Bài học thuộc chương **Complete mediation** của module **Secure Design Principles**. Nội dung vận dụng **least privilege**, **secure by default**, **defense in depth**, **fail securely**, phân tích **trust boundary** và giảm bề mặt tấn công để xây dựng ranh giới tenant có thể kiểm chứng **trước khi triển khai**.

**Mục tiêu học tập:** sau bài này có thể xác định tenant boundary, viết điều kiện cấp quyền theo tài nguyên, tìm các đường truy cập bỏ sót kiểm tra, thiết kế bảo vệ tại API–worker–data–storage và lập bộ test xuyên tenant, bao gồm trường hợp một control gặp lỗi.

## 2. Khái niệm cốt lõi: tenant boundary, principal và mediation

### 2.1. Tenant là phạm vi bảo mật, không chỉ là trường lọc

**Tenant boundary** là ranh giới logic hoặc vật lý phân chia quyền và dữ liệu giữa các khách hàng/tổ chức trong hệ thống dùng chung. Cách lưu trữ có thể là chung bảng với cột `tenant_id`, schema riêng, database riêng hoặc tài nguyên tách biệt. **Mô hình lưu trữ tự nó không chứng minh cô lập**: người gọi, danh tính dịch vụ và các đường truy cập vẫn phải được giới hạn đúng.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Principal/subject** | Danh tính đã được xác minh thực hiện hành động | Người dùng Alice, service `export-worker` |
| **Tenant context** | Phạm vi tenant mà request được phép hành động theo chính sách | Tenant A mà Alice đang chọn để làm việc |
| **Resource** | Đối tượng cụ thể được truy cập, có quan hệ sở hữu/ủy quyền | Hóa đơn `inv-812` thuộc tenant A |
| **Action** | Hành động cần cấp quyền | `invoice:read`, `invoice:export`, `invoice:delete` |
| **Authorization policy** | Quy tắc xác định khi nào subject được hành động trên resource | Alice có membership còn hiệu lực tại A và có quyền đọc loại hóa đơn này |
| **Policy enforcement point (PEP)** | Nơi chặn hoặc cho phép thao tác dựa trên quyết định quyền | API, worker, data layer, storage boundary |
| **Policy decision point (PDP)** | Thành phần/logic tính quyết định quyền | Thư viện authorization hoặc policy service |
| **Complete mediation** | Đảm bảo mọi đường truy cập cần kiểm soát được xử lý theo chính sách hiện hành | Đọc từng hóa đơn qua API, batch, export và file attachment |

Phân biệt ba câu hỏi:

1. **Người gọi là ai?** → authentication.
2. **Người gọi được hoạt động trong tenant nào và trong điều kiện gì?** → membership, role, grant, trạng thái hiện hành.
3. **Người gọi có được làm hành động này trên tài nguyên này không?** → object-level authorization.

Đăng nhập vào tenant A không tự cho quyền trên tất cả tài nguyên của A; đồng thời, quyền `invoice:read` ở tenant A không mở quyền ở tenant B.

### 2.2. Cấp quyền phải gắn đủ ngữ cảnh

Có thể mô tả quyết định bằng:

~~~text
ALLOW(principal, action, resource, context) chỉ khi:
  principal đã được xác thực và còn hiệu lực;
  principal có quyền thực hiện action trong đúng tenant/scope;
  resource thực sự thuộc phạm vi mà quyền đó áp dụng;
  các điều kiện khác của resource (trạng thái, phân loại, chia sẻ) được đáp ứng.
Tất cả trường hợp còn lại: DENY.
~~~

Đây là quy tắc tổng quát, không phải một policy engine cụ thể. **Trường tenant do client tự gửi chỉ là lựa chọn ngữ cảnh**, không phải bằng chứng người gửi có quyền. Nếu một người thuộc nhiều tenant, ứng dụng vẫn phải xác minh membership và phân biệt đúng resource/tenant cho từng lần truy cập.

### 2.3. Complete mediation không có nghĩa gọi một service mạng cho từng dòng dữ liệu

Nguyên tắc yêu cầu **mọi lần truy cập có ý nghĩa bảo mật đều được bao phủ bởi quyết định hoặc ràng buộc quyền hợp lệ**, chứ không buộc thiết kế gọi PDP qua mạng cho mỗi bản ghi. Một truy vấn được giới hạn bằng policy theo tenant/tài nguyên và database enforcement có thể áp dụng ràng buộc cho toàn bộ tập kết quả. Cache quyết định quyền cũng có thể được dùng nếu **scope, tính mới, điều kiện vô hiệu hóa và rủi ro** được thiết kế và kiểm chứng.

Điểm cần tránh là **dùng kết quả xác thực hoặc cấp quyền ban đầu để tự động cho phép truy cập mọi đối tượng về sau** mà không xét lại điều kiện tương ứng.

## 3. Phác họa ranh giới tin cậy trong SaaS đa tenant

Giả sử SaaS quản lý hóa đơn gồm client, gateway, API, database, queue, worker xuất báo cáo, cache và object storage.

~~~mermaid
flowchart LR
    U["Client: token, tenant, resource ID"] --> G["Gateway / API"]
    G --> P["Authorization: subject, action, resource, scope"]
    P --> D[("Database: tenant isolation")]
    P --> C[("Cache: key và policy theo scope")]
    P --> J["Queue / job store"]
    J --> W["Worker: kiểm tra tác vụ và quyền"]
    W --> D
    W --> O[("Object storage: quyền file")]
    G --> DL["Download API / capability URL"]
    DL --> O
    P --> A["Audit + telemetry"]
    W --> A
~~~

Trong sơ đồ, mỗi đường thực thi phải có cách trả lời **tài nguyên được truy cập thuộc tenant nào và danh tính hiện tại có quyền gì**. Những ranh giới cần kiểm soát:

| Ranh giới | Dữ liệu không nên tin mặc nhiên | Control cần có |
|---|---|---|
| Client → API | `tenant_id`, `invoice_id`, `role`, header định danh, cờ `is_admin` | Xác thực danh tính, kiểm tra membership và quyền đối tượng |
| API → database | Query chỉ theo ID; tenant từ input chưa xác minh | Scope truy vấn đáng tin, kiểm tra quyền resource, giới hạn quyền DB |
| API → cache | Cache key thiếu tenant/quyền/phiên bản | Key và metadata theo scope, invalidation, không trả dữ liệu ngoài quyền |
| API → queue | Job chứa tenant giả hoặc token đã cũ | Xác minh producer và payload; quy tắc reauthorization khi worker xử lý |
| Worker → data/storage | Workload identity rộng quyền, không kiểm tra job | Least privilege, tenant-scoped access và policy object |
| Client → file download | Đường link trỏ tới object ngoài scope, URL bị chia sẻ | Xác minh quyền tải hoặc capability hạn chế theo chính sách |
| Operator → công cụ quản trị | API hỗ trợ bypass tenant, quyền support toàn cục | Truy cập có scope, phê duyệt khi cần, audit và thời hạn |

**Trust boundary** không nhất thiết trùng với subnet hoặc một container. Dịch vụ “nội bộ” vẫn có thể bị chiếm quyền hoặc nhận input nguy hiểm qua queue. Vì vậy không được coi `is_internal=true` hay việc traffic đến từ một mạng riêng là đủ để bỏ qua authorization.

## 4. Một nguồn ngữ cảnh tenant đáng tin phải được xây dựng thế nào?

### 4.1. Không lấy tenant được phép trực tiếp từ URL hoặc body

Xét yêu cầu `GET /tenants/B/invoices/812`. Phần `B` giúp định tuyến hoặc lựa chọn tenant, **không xác minh người dùng có membership ở B**. Quy tắc đúng:

1. Xác minh danh tính, hiệu lực token/phiên và các thuộc tính cần thiết.
2. Lấy tenant được yêu cầu từ route hoặc ngữ cảnh giao diện như **đề xuất lựa chọn**.
3. Xác định membership/grant hiện hành của người dùng từ nguồn tin cậy.
4. Đối chiếu quyền hành động tại tenant được chọn và, khi cần, tại đối tượng đích.
5. Từ chối khi thiếu bằng chứng hoặc gặp lỗi quyết định quyền.

Một người có thể thuộc đồng thời A và B. Việc chuyển tenant hợp lệ phải cập nhật **ngữ cảnh đang hoạt động** rõ ràng; tuyệt đối không dùng một `currentTenant` toàn cục dùng chung giữa các request hoặc người dùng.

### 4.2. Tách tenant context khỏi object ownership

Client có thể chọn A nhưng gửi ID hóa đơn của B. Nếu code chỉ kiểm tra “Alice có membership A” rồi truy vấn `WHERE invoice_id = ?`, ranh giới tenant đã bị vượt qua. Cần kiểm tra **cả tenant dự kiến và tenant thật của đối tượng**.

Tài nguyên có thể thay tenant, bị xóa, hoặc có chia sẻ theo dự án. Do đó **không nên gán tenant của object theo tiền tố ID, tên file, đường dẫn hoặc trường người dùng gửi** mà không kiểm tra nguồn dữ liệu có thẩm quyền.

### 4.3. Danh tính workload không tự đại diện mọi người dùng

Job nền có thể được khởi tạo bởi Alice nhưng chạy dưới `report-worker` có quyền đọc dữ liệu. Worker cần biết **hành động được ủy quyền cho job nào, với resource và tenant nào**. Nếu worker chỉ có IAM toàn cục và tin `tenant_id` trong payload, ứng dụng đã chuyển quyền quá lớn cho input ít tin cậy — dạng rủi ro *confused deputy*.

Quyền của workload và quyền của người dùng **không thay thế nhau**: workload có thể có năng lực kỹ thuật để đọc DB, nhưng logic vẫn phải xác minh job có thẩm quyền để đọc tài nguyên tương ứng.

## 5. Kiểm tra trên từng đường truy cập: không có “ngoại lệ ngầm”

Complete mediation được áp dụng ở **mọi đường có thể đọc hoặc làm thay đổi dữ liệu**, không chỉ ở endpoint thường xuyên được người dùng gọi.

| Đường truy cập | Phải kiểm tra gì? | Sai lầm dễ gặp |
|---|---|---|
| `GET /invoices/{id}` | Quyền đọc hóa đơn cụ thể và tenant sở hữu | Chỉ kiểm tra đăng nhập hoặc role chung |
| `GET /invoices` | Lọc các tài nguyên được phép trước khi phân trang/đếm | Lọc sau query làm lộ tổng số hoặc dữ liệu |
| Search / GraphQL | Mọi resolver và cạnh quan hệ có dữ liệu nhạy cảm | Resolver phụ không kiểm tra object-level authorization |
| `PATCH/DELETE /invoices/{id}` | Hành động ghi đúng object, quyền hiện tại, trạng thái hợp lệ | Kiểm tra đọc nhưng bỏ qua quyền sửa/xóa |
| Bulk / batch API | Kiểm tra từng resource hoặc ràng buộc toàn bộ tập theo policy | Một item vượt tenant bị xử lý cùng các item hợp lệ |
| Export / async job | Quyền tạo job và quyền tại lúc thực thi/tải theo contract | Worker tin job vì đến từ queue |
| Attachment / file | Tenant, quyền trên parent object, quyền tải file, thời hạn link | Key file đoán được hoặc URL tồn tại lâu |
| Cache / CDN | Phân biệt dữ liệu public với dữ liệu tenant/user-scoped | Response tenant A được dùng cho B |
| Webhook / integration | Xác minh bên gửi, tenant mapping, hành động và đối tượng | Chữ ký đối tác hợp lệ bị hiểu thành quyền trên mọi merchant |
| Admin / support tool | Danh tính/role quản trị và phạm vi tenant cụ thể | Tài khoản hỗ trợ có đường bỏ qua kiểm tra |
| Audit / backup / analytics | Quyền đọc/xuất dữ liệu ngoài luồng API khách hàng | Lớp dữ liệu thứ cấp không có cô lập tenant |

Phải tách **read authorization** và **write authorization**. Một người có quyền xem tài liệu A không mặc nhiên có quyền xuất, chia sẻ, xóa hoặc chuyển quyền sở hữu tài liệu đó. Các tác vụ thừa hưởng quyền cần quy tắc riêng.

### 5.1. Truy cập chéo tenant có chủ đích

Một số SaaS cần chia sẻ dữ liệu giữa tổ chức: kế toán bên ngoài đọc báo cáo được chủ tenant cấp quyền; đối tác đối soát giao dịch có quyền trên một nhóm merchant; nhân viên hỗ trợ truy cập trong phạm vi ticket.

Đây không phải lý do tắt tenant boundary. Cần **grant tường minh** gồm:

- Người/đối tác được nhận quyền, tenant nguồn và resource cụ thể hoặc tập cho phép.
- Hành động cho phép: đọc, xuất, cập nhật, chia sẻ tiếp hoặc chỉ xem metadata.
- Điều kiện: thời hạn, mục đích, ticket, phê duyệt nếu cần.
- Quy tắc thu hồi, audit và kiểm tra lại khi tài nguyên thay đổi.

Không dùng policy `cross_tenant=true` không có scope; ngoài ra, việc một người thuộc nhiều tenant phải được mô hình hóa theo membership/grant thay vì suy ra một quyền toàn cục.

## 6. Ví dụ xuyên suốt: đọc hóa đơn đa tenant

### 6.1. Thiết kế không an toàn: kiểm tra quyền không đầy đủ

~~~python
# KHÔNG AN TOÀN — chỉ minh họa anti-pattern.
def read_invoice_bad(request, invoice_id):
    user = authenticate(request)
    if user is None:
        return response(401)
    if "invoice_viewer" not in user.roles:
        return response(403)

    # LỖ HỔNG: truy vấn chỉ theo ID, không kiểm tra tenant và
    # không xác minh quyền trên chính hóa đơn được yêu cầu.
    invoice = db.find_invoice_by_id(invoice_id)
    return response(200, invoice)
~~~

Kể cả `invoice_id` là UUID khó đoán, người dùng có thể lấy ID từ URL bị chia sẻ, log, lỗi API hoặc lịch sử truy cập. **Tính khó đoán không thay thế kiểm tra quyền**. Anti-pattern này thường xuất hiện dưới dạng **Broken Object Level Authorization (BOLA)** hoặc IDOR.

### 6.2. Thiết kế có kiểm tra subject–action–resource–context

~~~python
def read_invoice(request, invoice_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    try:
        # Tenant trong request chỉ là phạm vi yêu cầu, không phải quyền.
        requested_tenant = parse_requested_tenant(request)
        tenant_scope = policy.allowed_tenants(
            principal, action="invoice:read"
        )
        if requested_tenant not in tenant_scope:
            audit.denied(principal.id, "invoice:read", invoice_id)
            return response(404)

        # Repository phải ràng buộc cả ID lẫn tenant trong truy vấn.
        invoice = repository.find_one(
            invoice_id=invoice_id,
            tenant_id=requested_tenant,
        )
        if invoice is None:
            return response(404)

        # Tenant đúng vẫn chưa chắc đủ quyền trên object nhạy cảm.
        if not policy.can(principal, "invoice:read", invoice):
            audit.denied(principal.id, "invoice:read", invoice_id)
            return response(404)

    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "invoice:read")
        return response(503)  # Thiếu quyết định thì không cho truy cập.

    audit.granted(principal.id, "invoice:read", invoice.id)
    return response(200, serialize_allowed_fields(invoice))
~~~

Đây là **mã giả minh họa**, không phải mã production hoàn chỉnh và chưa được chạy. Trong hệ thống thực phải xử lý lỗi DB, kiểm soát dữ liệu audit, chống rò thông tin qua sự khác biệt thời gian/phản hồi khi yêu cầu, xác minh tính mới của membership và bảo đảm không có đường query khác bypass kiểm tra. Việc trả `404` thay cho `403` là một lựa chọn để hạn chế tiết lộ sự tồn tại của object, **không tự nó là biện pháp phân quyền**.

**Điểm quan trọng:** kiểm tra `requested_tenant in tenant_scope` **và** resource thuộc tenant được chọn **và** quyền trên resource. Một check rời rạc không thể thay thế các check còn lại.

### 6.3. Ràng buộc quyền trực tiếp trong SQL

~~~sql
-- :tenant_id chỉ lấy từ tenant context được xác minh.
SELECT invoice_id, tenant_id, amount, status
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :tenant_id;

-- Với thao tác ghi, phạm vi phải xuất hiện ngay trong lệnh ghi.
UPDATE invoices
SET status = :new_status
WHERE invoice_id = :invoice_id
  AND tenant_id = :tenant_id
  AND status = :expected_status;
~~~

Câu lệnh `UPDATE` cần kiểm tra số dòng bị tác động, quy tắc chuyển trạng thái và quyền cập nhật hiện hành. Thực thi trong transaction phù hợp giúp giảm nguy cơ **time-of-check to time-of-use (TOCTOU)**, khi tenant/quyền/trạng thái có thể thay đổi sau lúc kiểm tra nhưng trước lúc ghi.

Ví dụ SQL trên chỉ bảo vệ **tenant scope**; điều kiện chia sẻ, phân loại tài liệu hoặc quyền trên object cụ thể có thể cần chính sách phức tạp hơn. Phải sử dụng tham số hóa; không xây SQL bằng cách nối chuỗi từ input không đáng tin.

## 7. Danh sách, tìm kiếm và tổng hợp: không được rò rỉ qua đường phụ

Trong hệ thống multi-tenant, kiểm tra `GET /invoices/{id}` chưa đủ khi còn `/invoices`, `/search`, `/analytics`, API batch và tải dữ liệu xuất.

### 7.1. Lọc trước khi tính toán kết quả

Nếu API lấy tất cả hóa đơn rồi chỉ ẩn bản ghi ngoài tenant khi render, các trường **`totalCount`, tổng tiền, phân trang, facet, sort hoặc thời gian phản hồi** có thể tiết lộ thông tin từ tenant khác. Nên giới hạn tập dữ liệu theo policy **trước khi phân trang, aggregate và trả về**.

~~~sql
-- Một ví dụ khi principal được phép đọc invoice thông thường của tenant A.
SELECT invoice_id, amount, created_at
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND status = 'ACTIVE'
ORDER BY created_at DESC, invoice_id ASC
LIMIT :page_size OFFSET :offset;

SELECT COUNT(*)
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND status = 'ACTIVE';
~~~

Hai truy vấn phải dùng **cùng logic phạm vi**. Khi quyền còn tùy thuộc object-level grant, một điều kiện `tenant_id` đơn lẻ chưa đủ; cần áp dụng toàn bộ điều kiện tương ứng. Kiểm tra luôn các kết quả tổng hợp, export và chỉ số metadata.

### 7.2. GraphQL và resolver

Một root query có thể kiểm tra quyền trên dự án P nhưng resolver lồng nhau trả tài liệu của tenant B qua trường `owner`, `attachments` hoặc `relatedInvoices`. Cần xác định enforcement cho **mỗi điểm truy cập dữ liệu nhạy cảm**, không chỉ đầu API. Với batch data loader, cache nội bộ của loader phải phân biệt tenant và quyền thích hợp.

### 7.3. Bulk API

Giả sử yêu cầu cập nhật ba hóa đơn A1, A2, B1. Có hai contract hợp lệ theo nghiệp vụ:

- **All-or-nothing:** nếu một resource không đủ quyền, từ chối toàn bộ và không ghi bất kỳ object nào.
- **Partial success:** chỉ xử lý các object đủ quyền, trả kết quả cho từng item mà không làm lộ thông tin trái phép.

Phải **chọn rõ và test side effect**. Không được để vòng lặp cập nhật A1 rồi phát hiện B1 trái quyền mà vẫn trả response chung chung khiến client hiểu tất cả đã bị từ chối, nếu contract đòi tính nguyên tử.

## 8. Tầng dữ liệu: phòng vệ chiều sâu cho tenant isolation

Một lớp API tốt không loại bỏ nguy cơ bỏ sót scope khi query mới được thêm. Database có thể bổ sung các control như:

- Danh tính DB dành riêng cho từng workload với quyền tối thiểu.
- Ràng buộc query theo tenant; view hoặc repository API buộc truyền tenant context đã xác minh.
- Row-level security (RLS) khi nền tảng hỗ trợ và mô hình phù hợp.
- Tách schema/database hoặc tài khoản theo tenant cho trường hợp rủi ro/khả năng vận hành đòi hỏi.
- Giới hạn quyền truy cập bảng audit, backup, bảng chứa dữ liệu nhạy cảm và việc bypass policy.

| Phương án | Lợi ích | Rủi ro cần kiểm chứng |
|---|---|---|
| Shared table + `tenant_id` | Đơn giản vận hành với nhiều tenant, truy vấn linh hoạt | Dễ quên điều kiện tenant nếu không có lớp bảo vệ và test |
| Shared DB với RLS | Có thể cưỡng chế scope tại tầng DB | Context tenant bị đặt sai, vai trò bypass, connection pool giữ context cũ |
| Schema riêng theo tenant | Tăng tách biệt logic và quản lý một số tài nguyên | Migration, quyền kết nối và routing schema dễ sai |
| Database riêng theo tenant | Tách biệt mạnh hơn ở một số lớp, giới hạn tác động | Chi phí, điều phối, secret/connection và vận hành tăng |

**Không có phương án nào tự động đạt complete mediation.** Với RLS, phải xác minh vai trò ứng dụng không thể bỏ qua chính sách, không thể tự ý đặt tenant context ngoài quyền, và session/connection pool không giữ `tenant_id` của request trước. Với DB riêng, API hoặc worker kết nối nhầm tenant vẫn có thể gây lộ dữ liệu nếu routing/danh tính không được kiểm tra.

### 8.1. Phân quyền ở tầng dữ liệu có phải lặp lại logic không?

Lớp API có thể thực hiện quyền nghiệp vụ `invoice:read` và lớp DB cưỡng chế giới hạn tenant cơ bản. Hai lớp xử lý **những thuộc tính khác nhau**, nên giúp giảm hậu quả nếu một endpoint quên scope. Tuy nhiên, nếu cả API và DB cùng tin một `tenant_id` giả mạo do client gửi, chúng có **common-mode failure** và không tạo sự độc lập thực sự.

Không nên tự tuyên bố “đã kiểm tra hai lần” trước khi thử một trường hợp giả mạo tenant và một trường hợp API quên áp dụng filter.

## 9. Cache, session và tính mới của quyết định quyền

Một quyết định quyền có thể đúng tại thời điểm `t0` nhưng sai tại `t1` vì membership đã bị thu hồi, tài liệu bị chuyển tenant hoặc quyền chia sẻ hết hạn.

### 9.1. Cache dữ liệu phải mang đúng scope

Anti-pattern:

~~~python
# KHÔNG AN TOÀN nếu cùng invoice ID có thể được truy cập trong nhiều
# ngữ cảnh quyền hoặc dữ liệu nhạy cảm bị cache dùng chung.
cache_key = f"invoice:{invoice_id}"
return cache.get(cache_key)
~~~

Một khóa cache phải thể hiện **ngữ nghĩa tài nguyên và quyền áp dụng**, không chỉ ID đối tượng. Tùy cách triển khai, cần xem tenant, classification, principal/grant, policy version và quyền đối với tài nguyên. Có hệ thống có thể cache bản dữ liệu **chưa phân quyền** bên trong tầng tin cậy nhưng **luôn kiểm tra quyền trước khi trả kết quả**; cũng có hệ thống cache kết quả theo scope để bảo đảm không tái sử dụng giữa các tenant.

**Không có một mẫu key phù hợp cho mọi hệ thống.** Điểm bắt buộc là không được dùng dữ liệu đã trả cho người A trong một context để trả cho người B mà không qua kiểm tra quyền tương ứng.

### 9.2. Cache quyết định quyền cần chính sách hết hiệu lực

Nếu cache lưu `ALLOW(subject=A, action=read, resource=R)`, phải xác định:

- TTL tối đa và sự kiện làm mất hiệu lực cache.
- Quyền nào cần thu hồi gần như tức thời và quyền nào chấp nhận độ trễ đã công bố.
- Cách gắn quyết định với resource revision, tenant membership và policy version nếu cần.
- Hành vi khi cache không đồng bộ, policy service unavailable hoặc nhận event thu hồi trễ.
- Cách test quyền bị thu hồi và truy cập từ nhiều replica.

**Complete mediation không buộc vô hiệu hóa mọi cache**; nó buộc hệ thống định nghĩa **thời hạn hiệu lực và ngữ cảnh** của quyết định dùng lại. Với quyền rủi ro cao, có thể phải kiểm tra lại trực tiếp thay vì dựa vào TTL dài.

### 9.3. CDN và HTTP cache

Một phản hồi chứa dữ liệu riêng tenant hoặc người dùng không được chia sẻ qua public cache chỉ vì dùng cùng URL. Cấu hình `Cache-Control`, khóa cache, cơ chế xác thực ở CDN và xử lý `Vary` phải phù hợp. Không xem dấu “cache hit” là bằng chứng request đã được authorize.

## 10. Queue, worker và export: mediation ở thời điểm sử dụng

Một nhiệm vụ xuất dữ liệu có ít nhất ba thời điểm bảo mật:

1. **Tạo job:** user có quyền yêu cầu xuất resource?
2. **Thực thi job:** nguồn job hợp lệ, policy và trạng thái resource/tenant còn cho phép xuất?
3. **Tải kết quả:** người tải hoặc bearer capability được phép truy cập đúng file trong thời hạn/mô hình thu hồi đã chọn?

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Export API
    participant J as Job Store
    participant W as Worker
    participant D as Tenant Data
    participant O as Private Storage
    U->>API: Request export(resource_id)
    API->>API: Authenticate + authorize user/action/resource
    API->>J: Lưu job đã xác minh scope
    J-->>W: Job ID / version
    W->>J: Đọc source, trạng thái, quyền cần kiểm tra lại
    W->>D: Đọc tài nguyên đúng tenant và policy
    D-->>W: Dữ liệu có scope
    W->>O: Ghi file vào vùng được phép
    U->>API: Request download(job_id)
    API->>API: Kiểm tra quyền tải theo chính sách hiện hành
    API-->>U: Nội dung hoặc URL giới hạn phù hợp
~~~

### 10.1. Đừng dùng cờ “nội bộ” trong job như quyền

Job chứa `tenant_id=B` hoặc `is_internal=true` không tự chứng minh được quyền. Cần kiểm soát producer của queue, định dạng job và ràng buộc job tới request/tenant/resource **đã được xác minh tại nguồn**. Worker cần kiểm tra lại thông tin quan trọng khi thực thi theo chính sách thời gian hiệu lực.

### 10.2. URL ký sẵn (presigned URL) và quyền tải

Một presigned URL thường hoạt động như **bearer capability**: ai có URL hợp lệ có thể truy cập object trong phạm vi/thời gian cấp, kể cả khi họ không còn phiên đăng nhập tại ứng dụng. Điều này có thể phù hợp với một số sản phẩm, nhưng cần được xác định rõ trong threat model:

- Link được phát hành sau khi quyền trên job/file được kiểm tra.
- Chỉ cho phép hành động/object cần thiết, thời hạn đủ ngắn cho nhu cầu.
- Không đưa URL vào log, analytics hoặc nơi dễ lộ.
- Nếu nghiệp vụ yêu cầu thu hồi quyền tải tức thời, cần cơ chế phù hợp thay vì chỉ tin rằng link sẽ tự hết hạn.
- Bucket/prefix/object policy và danh tính ký URL không được mở quyền toàn bộ tenant.

Đừng dùng `file_key` ngẫu nhiên hoặc URL dài làm lý do bỏ qua authorization.

### 10.3. Khi quyền thay đổi giữa lúc xếp hàng và lúc chạy

Không có một chính sách duy nhất cho mọi nghiệp vụ. Cần quyết định nếu Alice mất quyền tenant A trước khi job chạy:

- **Reauthorization tại thời điểm chạy:** ngừng job nếu người yêu cầu không còn quyền.
- **Snapshot authorization có hạn:** cho phép hoàn tất những tác vụ đã được chấp thuận rõ ràng với thời hạn/giới hạn, nếu nghiệp vụ chấp nhận rủi ro.

Phương án nào cũng phải được **ghi thành requirement, giới hạn thời gian và testcase**. Không được ngầm định “job đã vào queue thì có quyền vĩnh viễn”.

## 11. Xử lý TOCTOU, thay đổi tenant và trạng thái đồng thời

**Time-of-check to time-of-use (TOCTOU)** xuất hiện khi kiểm tra quyền lúc `t0` nhưng đối tượng/membership thay đổi trước khi thao tác thực sự được áp dụng lúc `t1`. Ví dụ:

1. Alice có quyền xóa file F khi file thuộc tenant A.
2. Worker chuẩn bị thực hiện lệnh xóa nhưng file được chuyển sở hữu sang tenant B.
3. Worker dùng kết quả kiểm tra trước đó và xóa file của B.

Biện pháp cần xem xét tùy nền tảng:

- Kiểm tra scope ngay trong câu lệnh ghi; kiểm tra số dòng tác động.
- Dùng transaction, khóa phù hợp hoặc optimistic concurrency/version field.
- Không dùng metadata stale làm nguồn quyết định quyền khi thay đổi owner/tenant có ý nghĩa bảo mật.
- Xác định thứ tự xử lý giữa transfer ownership, revoke membership và tác vụ đang chạy.
- Đảm bảo cập nhật DB và sự kiện queue không dẫn đến side effect ngoài contract khi crash/retry.

Ví dụ cập nhật có điều kiện:

~~~sql
UPDATE documents
SET title = :title, version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
~~~

Nếu không có dòng nào được cập nhật, không được suy ra thành công rồi tạo side effect tiếp theo. Query này chỉ giải quyết **một phần** tính nhất quán; policy phải còn xét quyền sửa object, trạng thái, version và các điều kiện nghiệp vụ.

## 12. Những yêu cầu có thể đo kiểm trước khi triển khai

Đặt ID cho mỗi requirement để nối thiết kế với test và bằng chứng:

| ID | Requirement | Bằng chứng mong đợi |
|---|---|---|
| CM-01 | Mọi yêu cầu truy cập tài nguyên phải có danh tính và quyền trong tenant/resource scope thích hợp | Test ẩn danh, role sai, cross-tenant, object-level |
| CM-02 | Không tin tenant/role/owner do client tự khai như bằng chứng quyền | Test thay path, body, query, header, GraphQL variable |
| CM-03 | Danh sách, tìm kiếm, aggregate và export không bao gồm đối tượng ngoài scope | Test tổng số, phân trang, search, export, metadata |
| CM-04 | Thao tác ghi kiểm tra quyền đúng action/resource và không tạo side effect khi từ chối | Test DB/queue/storage sau thao tác bị chặn |
| CM-05 | Cache dữ liệu/quyền không tái sử dụng trái scope và có quy tắc invalidation | Test hai tenant, chuyển tenant, thu hồi, TTL |
| CM-06 | Queue/worker không dùng job giả mạo hoặc quyền đã lỗi thời ngoài chính sách | Test producer trái phép, replay, job sau thu hồi |
| CM-07 | Đường tải file và presigned URL có giới hạn quyền, resource, thời hạn theo yêu cầu | Test key ngoài scope, link chia sẻ và thu hồi |
| CM-08 | Lỗi policy, membership, dữ liệu scope không làm thao tác nhạy cảm thành ALLOW | Fault injection, xác nhận không có dữ liệu và side effect |
| CM-09 | IAM/DB/storage cung cấp lớp giới hạn tác động nếu API thiếu check | Review effective policies và test truy cập vượt scope |
| CM-10 | Thay đổi owner/tenant và xử lý đồng thời không bypass authorization | Test TOCTOU, chuyển tenant, parallel updates |
| CM-11 | Các endpoint phụ, admin, webhook, analytics và đường backup có yêu cầu quyền rõ | Inventory điểm truy cập, test trên đường phụ |
| CM-12 | Access denied và thay đổi quyền quan trọng có audit phù hợp, không rò bí mật | Kiểm tra sự kiện, quyền log và alert |

Các mã là **khung yêu cầu minh họa**, không phải kết quả xác nhận của hệ thống đang tồn tại.

## 13. Bộ test âm tính xuyên tenant

### 13.1. Ma trận kiểm thử

| Test ID | Chủ thể và thao tác | Đối tượng / tình huống | Kỳ vọng |
|---|---|---|---|
| T01 | Alice (viewer tenant A) đọc hóa đơn A được phép | `invoice-A1` | Được phép, chỉ trả trường đã cho phép |
| T02 | Alice đọc ID hóa đơn tenant B | `invoice-B1` | Từ chối, không lộ dữ liệu B |
| T03 | Alice sửa `tenant_id=B` trong URL/body/header | `invoice-B1` | Không chuyển thành quyền ở B |
| T04 | Alice có quyền đọc A nhưng thử xóa A | `invoice-A1` | Từ chối, DB không đổi |
| T05 | Alice đọc hóa đơn A nhạy cảm thiếu quyền bổ sung | `invoice-A-secret` | Từ chối dù tenant khớp |
| T06 | Alice tìm kiếm và phân trang | Dữ liệu A + B | Không rò item/count/facet của B |
| T07 | Alice gọi GraphQL resolver phụ | Attachment B qua quan hệ | Không trả attachment ngoài quyền |
| T08 | Alice gửi batch gồm A1 và B1 | Bulk update | Theo contract all-or-nothing/partial, không sửa B1 |
| T09 | Cache vừa phục vụ Alice A, tiếp theo Bob B | ID/route tương tự | Không tái sử dụng dữ liệu A cho B |
| T10 | Alice mất membership A sau khi cache ALLOW | `invoice-A1` | Thu hồi đúng thời gian cam kết |
| T11 | Người dùng A tạo job export tài nguyên B | Report B | Từ chối, không tạo job/file B |
| T12 | Producer giả gửi job tenant B vào queue | Worker export | Không thực thi job trái nguồn/quyền |
| T13 | Alice được tạo job A nhưng bị thu hồi quyền trước khi chạy | Job A | Xử lý theo chính sách reauthorization/snapshot đã định |
| T14 | Bob dùng URL tải file A chưa được cấp | Object A | Từ chối theo contract của đường tải |
| T15 | Service account A thử đọc prefix/bảng B | Storage/DB B | Bị chặn bởi IAM/RLS/DB policy theo thiết kế |
| T16 | Policy hoặc membership service timeout | Truy cập object nhạy cảm | Fail securely, không trả dữ liệu hay tạo side effect |
| T17 | Chuyển object A sang B trong lúc cập nhật | Write/transfer | Không ghi sai tenant, xử lý conflict an toàn |
| T18 | API support/analytics thử đọc tenant B trái quyền | Đường phụ | Không có bypass implicit |
| T19 | Webhook đối tác A gửi event merchant B | Integration | Không chấp nhận action chéo tenant dù chữ ký hợp lệ |
| T20 | Người có grant chia sẻ hạn chế đọc resource B được chỉ định | Resource B được chia sẻ | Được phép **chỉ** hành động và object ghi trong grant |

T20 là test dương quan trọng: tenant isolation đúng không có nghĩa là **cấm tuyệt đối** mọi luồng chia sẻ có thẩm quyền. Hệ thống phải phân biệt việc chia sẻ được cấp rõ ràng với truy cập vượt quyền.

### 13.2. Kiểm thử không chỉ dựa vào HTTP status

Một API có thể trả `403`/`404` nhưng đã tạo job export, ghi audit sai, phát hành URL hoặc sửa database trước khi trả lỗi. Cần kiểm tra:

- Response không chứa nội dung, metadata hoặc thông tin tồn tại ngoài chính sách.
- Không có job, file, thay đổi DB, message queue hoặc quan hệ chia sẻ trái phép.
- Telemetry/audit ghi lại lỗi theo chính sách mà không chứa bí mật, dữ liệu tenant khác.
- Trường hợp timeout/retry không dẫn đến tác động thành công bất ngờ.

Hành vi “từ chối” phải được chứng minh **tại điểm có tác động thực**, không chỉ bằng status code.

### 13.3. Test theo bảng dữ liệu

Đoạn mã Python dưới là **minh họa ý tưởng kiểm thử**, chưa chạy trên hệ thống nào:

~~~python
test_cases = [
    # principal, action, resource, tenant_context, expected
    ("alice_A", "invoice:read", "inv_A_public", "A", "ALLOW"),
    ("alice_A", "invoice:read", "inv_B_public", "A", "DENY"),
    ("alice_A", "invoice:update", "inv_A_public", "A", "DENY"),
    ("alice_A", "invoice:read", "inv_A_secret", "A", "DENY"),
    ("bob_B", "invoice:read", "inv_A_public", "B", "DENY"),
]

for principal, action, resource, tenant_context, expected in test_cases:
    result = authorization_decision(
        principal, action, resource, tenant_context
    )
    assert result == expected, (principal, action, resource)

# Cần thêm test API/DB/worker thật để xác nhận không có side effect.
~~~

Các chuỗi `alice_A`, `inv_A_public` chỉ là **fixture giả lập**. Test thật phải xây danh tính và quan hệ quyền rõ ràng, kiểm tra qua đường API thực thi, quan sát tầng dữ liệu và phân biệt thay đổi quyền theo thời điểm.

## 14. Kiểm soát thay đổi: không để xuất hiện đường bỏ qua mediation mới

Complete mediation dễ bị phá vỡ khi dự án thêm endpoint, schema, worker hoặc tích hợp mà không cập nhật chính sách. Vì vậy cần quy trình kiểm tra trước và sau deploy:

1. **Inventory đường truy cập dữ liệu:** route HTTP/GraphQL, batch, queue, admin, export, analytics, search, file, event và job định kỳ.
2. **Gắn loại tài nguyên, hành động và owner** cho từng đường; xác định control thực thi và chính sách scope.
3. **Review trust boundary:** dữ liệu tenant/role/owner đến từ đâu? Ai có thể làm giả?
4. **Test âm tính và fault injection:** token hợp lệ nhưng sai tenant, thiếu quyền object, timeout PDP, cache stale, worker chạy sau thu hồi.
5. **Đối chiếu runtime:** policy IAM, query/data filter, cấu hình caching, endpoint public và danh tính workload ở môi trường mục tiêu.
6. **Đánh giá rollback/upgrade:** policy hoặc schema cũ có mở lại đường đọc/ghi ngoài tenant không?
7. **Giám sát và rà soát định kỳ:** truy cập chéo tenant bị từ chối, thay đổi quyền, truy vấn không có scope, dữ liệu bị xuất bất thường.

### 14.1. Ma trận truy vết cho review kiến trúc

| Threat / rủi ro | Control chính | Control bổ sung | Test / bằng chứng |
|---|---|---|---|
| BOLA ở API | Kiểm tra subject/action/object | Query scope và DB policy | T02–T05, diff route và dữ liệu |
| Rò dữ liệu ở search/export | Lọc tập hợp theo quyền trước khi tính toán | Phân quyền worker và storage | T06–T08, T11 |
| Cache rò chéo tenant | Key và kiểm tra quyền đúng scope | Invalidation, cache-control | T09–T10 |
| Queue giả mạo quyền | Producer authorization và job validation | Workload IAM, DB/storage scope | T12–T15 |
| Policy service lỗi làm mở quyền | Default deny và error contract | Giới hạn quyền tại data | T16 |
| Thay đổi tenant trong lúc xử lý | Transaction/conditional write | Versioning, audit và conflict handling | T17 |
| Đường hỗ trợ/tích hợp bỏ qua boundary | Mediation tại API và mapping đáng tin | Inventory và audit | T18–T19 |
| Chia sẻ hợp lệ bị chặn sai hoặc mở quá rộng | Explicit scoped grant | TTL, revocation và review | T20 và test thu hồi grant |

Không phải mọi control phải cùng một công nghệ. Quan trọng là **mỗi đường truy cập có trách nhiệm cưỡng chế rõ ràng**, và một lỗi chung không làm toàn bộ lớp bảo vệ cùng mất tác dụng.

## 15. Những sai lầm điển hình

### “Đã xác thực ở gateway nên bên trong tin mọi request”

Gateway có thể xác minh token nhưng không biết người dùng có được đọc **hóa đơn cụ thể** hay không. Mọi điểm truy cập dữ liệu phải kiểm tra quyền tương ứng; với thông tin từ gateway, phải xác minh nguồn và ngăn giả mạo header.

### “Mỗi tenant có đường URL riêng là đủ”

Đổi `/tenants/A` thành `/tenants/B` không tạo quyền. Route và tenant claim phải được đối chiếu membership và resource ownership đáng tin.

### “Chỉ cần WHERE tenant_id trong endpoint chính”

API tìm kiếm, export, GraphQL, admin và worker có thể bỏ scope hoặc dùng query khác. Cần catalog các đường truy cập, test xuyên tenant và layer dữ liệu bổ sung phù hợp.

### “Cache ALLOW có thể dùng lại vô thời hạn”

Membership và tài nguyên có thể đổi. Cần TTL/invalidation, phạm vi cache và quy tắc thu hồi rõ ràng; quyền rủi ro cao có thể đòi xác minh lại.

### “Worker là nội bộ nên không cần kiểm tra”

Queue có thể nhận thông điệp giả hoặc còn job cũ. Worker có năng lực truy cập DB nhưng chỉ được thực hiện **tác vụ có thẩm quyền**, trong đúng scope.

### “RLS làm API authorization không còn cần thiết”

RLS có thể bảo vệ hàng dữ liệu, nhưng chưa chắc mô hình hóa điều kiện quyền nghiệp vụ như export, approval hoặc tài liệu nhạy cảm. Nếu context tenant sai hoặc role bypass RLS, lớp bảo vệ cũng có thể thất bại.

### “404 là đã an toàn”

Trả `404` chỉ thay đổi phản hồi. Nếu dữ liệu đã bị đọc, job đã tạo hoặc đường tải đã mở, tenant boundary vẫn bị vi phạm. Kiểm tra cả side effect và tất cả điểm truy cập.

### “Không cho chia sẻ liên tenant để đơn giản hóa”

Cấm tất cả có thể phá vỡ nhu cầu hợp lệ; giải pháp là định nghĩa **explicit grant giới hạn**. Ngược lại, cờ `allow_cross_tenant` toàn cục có thể mở rộng rủi ro không chấp nhận được.

## 16. Bài tập thực hành: tenant boundary của nền tảng báo cáo

Một SaaS có tenant **Alpha** và **Beta**. Nhân viên An thuộc Alpha, có quyền `report:read` và `report:export` trên các báo cáo thông thường. Nhân viên Bình thuộc Beta, có quyền `report:read`. Nền tảng hỗ trợ một số báo cáo nhạy cảm cần quyền bổ sung. Hệ thống có:

- `GET /reports/{id}` kiểm tra membership trong tenant của route nhưng không kiểm tra tenant thật của report.
- `GET /reports/search` lọc `tenant_id` khi trả danh sách nhưng `total_count` tính trên toàn database.
- `POST /reports/export` đẩy `tenant_id` từ request vào queue; worker dùng tài khoản có quyền đọc cả hai tenant.
- Cache response theo `report_id` và không làm mất hiệu lực khi người dùng bị thu hồi membership.
- URL tải file có thời hạn 24 giờ, có thể được chuyển tiếp.
- Nhân viên hỗ trợ dùng một API chỉ có role `support` toàn cục.

**Yêu cầu:**

1. Chỉ ra **ít nhất năm đường vượt tenant boundary** hoặc rò rỉ metadata và ranh giới tin cậy liên quan.
2. Định nghĩa policy đọc, xuất và tải báo cáo theo subject–action–resource–context.
3. Đề xuất kiểm soát ở API, tầng data, worker, cache, storage và đường hỗ trợ.
4. Viết **sáu testcase âm tính**, một testcase thu hồi quyền và một testcase chia sẻ hợp lệ theo grant.
5. Đề xuất cách đánh giá rủi ro còn lại nếu hệ thống phải tiếp tục dùng một worker chung.

### Gợi ý lời giải

**Những lỗi chính:** tenant route không được đối chiếu với resource ownership; thống kê count chung làm lộ dữ liệu; queue nhận tenant tự khai; worker có quyền quá rộng và không xác minh job; cache trả dữ liệu sai scope/cũ; đường tải thiếu mô hình revocation; support API có thể đọc rộng hơn nhiệm vụ.

**Policy mẫu:**

~~~text
ALLOW report:read nếu:
  - principal đã xác thực;
  - principal còn membership/grant phù hợp với report.tenant_id;
  - scope bao phủ report.id và quyền report:read;
  - nếu report nhạy cảm, có thêm quyền bắt buộc.

ALLOW report:export nếu:
  - các điều kiện đọc được đáp ứng;
  - principal có quyền report:export trên report cụ thể;
  - job ràng buộc đúng người yêu cầu, tenant, report và thời hạn.

ALLOW report:download nếu:
  - caller có quyền tải hiện hành hoặc capability còn hiệu lực
    theo mô hình đã chọn và giới hạn đúng file;
  - không vượt scope/action/time của quyết định cấp quyền.

Mọi trường hợp khác: DENY.
~~~

**Control đề xuất:** lấy owner và tenant từ DB đáng tin; dùng query giới hạn scope trước cả count/aggregate; worker đối chiếu job với thông tin được lưu có thẩm quyền và được giới hạn quyền DB/storage; tách cache theo scope và vô hiệu khi grant thay đổi; URL tải có thời hạn phù hợp hoặc tải qua proxy kiểm tra quyền nếu cần thu hồi nhanh; support access theo ticket, tenant, mục đích và audit.

**Test:** An đọc report của Beta bị từ chối; An chỉnh tenant trong body/path không mở quyền; An đọc report nhạy cảm Alpha thiếu quyền bị từ chối; search count không chứa Beta; job export Beta không tạo file; worker giả mạo/không đủ quyền không chạy; thu hồi membership Alpha khiến cache và tải file tuân thủ thời gian cam kết; grant chỉ cho An xem một report Beta cho phép đúng hành động đó và không mở quyền export báo cáo khác.

**Rủi ro tồn dư của worker chung:** nếu danh tính worker bị chiếm thì phạm vi kỹ thuật có thể gồm nhiều tenant. Cần giảm quyền ở DB/storage, phân tách tác vụ hoặc danh tính theo điều kiện rủi ro, giám sát và kiểm thử quyền hiệu lực. Không được tuyên bố “đã cô lập tenant hoàn toàn” khi vẫn tồn tại một điểm truy cập toàn cục chưa được kiểm soát.

## 17. Checklist thiết kế và triển khai

- [ ] Danh mục tài nguyên và tenant ownership được xác định từ nguồn đáng tin.
- [ ] Mọi đường API, batch, search, GraphQL, export, download, webhook và admin đều có mediation point rõ.
- [ ] Danh tính, tenant context, action và resource được kiểm tra theo policy; không tin `tenant_id` hay `role` do client tự khai.
- [ ] Tenant isolation không thay cho object-level authorization, và ngược lại.
- [ ] Danh sách, phân trang, count và aggregate chỉ dùng tập dữ liệu được phép.
- [ ] Mọi thao tác ghi có kiểm soát scope tại thời điểm áp dụng và xử lý đồng thời/TOCTOU.
- [ ] Cache dữ liệu/quyền gắn đúng scope và có cơ chế hết hiệu lực/thu hồi.
- [ ] Job nền xác minh producer, resource, tenant và quyền theo thời điểm đã định.
- [ ] IAM/DB/RLS/storage có giới hạn thực tế và đã kiểm thử đường truy cập ngoài tenant.
- [ ] Đường tải file, URL ký sẵn và sharing grant có scope, TTL và revocation policy rõ ràng.
- [ ] Lỗi policy, thiếu membership hoặc mất dữ liệu quyền không tự cho phép thao tác nhạy cảm.
- [ ] Các tài khoản hỗ trợ và tích hợp đối tác không có bypass tenant mặc định.
- [ ] Có test vượt tenant, vượt quyền object, cache stale, job replay, timeout và không có side effect.
- [ ] Có inventory, traceability từ threat → requirement → control → test và bằng chứng gắn với môi trường/phiên bản.
- [ ] Thiết kế được đánh giá lại khi thêm service, route, tính năng chia sẻ, schema hoặc cơ chế cache mới.

**Kết luận:** Kiểm tra tenant boundary theo **Complete Mediation** là việc cưỡng chế quyền tại **mọi lần và mọi đường truy cập có ý nghĩa bảo mật**, không chỉ tại màn hình đăng nhập hoặc một endpoint mẫu. Cần xác minh subject, action, tenant và resource từ nguồn tin cậy, áp dụng giới hạn tại những điểm thực thi thích hợp, xử lý cache/job/thu hồi/TOCTOU có quy tắc và kiểm chứng bằng thử nghiệm xuyên tenant. Khi kết hợp **least privilege, secure defaults, defense in depth và fail securely**, ranh giới tenant trở thành **bất biến kiến trúc có thể kiểm tra trước triển khai**, không phải một điều kiện lọc dễ bị bỏ quên.
