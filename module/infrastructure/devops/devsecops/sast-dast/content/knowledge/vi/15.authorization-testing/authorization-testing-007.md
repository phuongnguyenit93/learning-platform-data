# Kiểm thử ranh giới dữ liệu giữa các khách hàng trong ứng dụng đa thuê

Trong phần mềm dạng SaaS, nhiều khách hàng (tenant) có thể sử dụng cùng một ứng dụng, cùng cụm dịch vụ hoặc thậm chí cùng bảng dữ liệu. Mỗi khách hàng lại kỳ vọng rằng nhân viên của mình **không đọc, sửa, xóa, tìm kiếm hay suy luận được dữ liệu của khách hàng khác** nếu không có cơ chế chia sẻ được phê duyệt. Đây là **ranh giới dữ liệu đa thuê (multi-tenant data isolation)**.

Một ứng dụng có thể đăng nhập đúng và vẫn sai về phân quyền. Ví dụ, người dùng của **Công ty A** được xác thực bằng token hợp lệ, sau đó thay mã hóa đơn trong một request; nếu backend chỉ tìm theo **invoiceId** mà không ràng buộc **tenantId** và quyền trên đối tượng, nó có thể trả hóa đơn thuộc **Công ty B**. Lỗi này thường liên quan **Broken Object Level Authorization (BOLA/IDOR)**. Nhưng rò rỉ đa thuê không chỉ xảy ra qua URL: **API danh sách, tìm kiếm, export, cache, object storage, background job, GraphQL, WebSocket và hệ thống log** đều có thể vượt ranh giới.

Bài thuộc chương **Kiểm thử phân quyền** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp phân biệt **SAST** (phân tích tĩnh mã nguồn) với **DAST** (kiểm thử ứng dụng đang chạy), chọn phương pháp phát hiện lỗ hổng, đọc và xác minh kết quả, xử lý cảnh báo sai và đưa **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài này tập trung cách **thiết kế, thực thi và đánh giá các phép kiểm tra cách ly giữa khách hàng** dựa trên tài khoản, dữ liệu và trạng thái thử nghiệm được phép.

**Sau khi học, bạn có thể:**

- Mô hình hóa **tenant, user, membership, role, resource, action** và chính sách chia sẻ hợp lệ.
- Phân biệt lỗi **cross-tenant BOLA**, **broken function-level authorization**, **object-property authorization** và lỗi chỉ liên quan authentication.
- Thiết kế ma trận kiểm thử **A/B**, phân biệt truy cập cùng tenant, khác tenant, người có nhiều membership và tài khoản hỗ trợ đặc biệt.
- Kiểm không chỉ GET một ID mà cả **list, search, count, aggregation, update, delete, create, export, download và tác vụ bất đồng bộ**.
- Đọc mã Java/Spring và SQL để nhận diện thiếu **tenant scope**, cách ly tại repository, chính sách PostgreSQL **Row-Level Security (RLS)** và các giới hạn của chúng.
- Sử dụng **OWASP ZAP** hoặc test HTTP có assertion để đối chiếu phiên đăng nhập, request/response và side effect; không kết luận chỉ từ HTTP status.
- Kết hợp Semgrep/CodeQL, regression tests và DAST có kiểm soát vào quy trình CI/CD.

> **Quy tắc trọng tâm:** Phân quyền đa thuê phải dựa trên **danh tính đã xác thực + membership/quyền được xác minh phía máy chủ + tenant sở hữu tài nguyên + hành động được yêu cầu**. Không tin một tham số **tenantId** hay một ID do client tự gửi chỉ vì chúng đúng định dạng.

## 1. Hiểu chính xác khái niệm “khách hàng” và “ranh giới”

Trong bài này, một **tenant** là một đơn vị khách hàng/tổ chức có phạm vi dữ liệu và chính sách truy cập riêng. Ví dụ:

- **Tenant A:** Công ty An Bình, mã giả **tenant-A**.
- **Tenant B:** Công ty Bình Minh, mã giả **tenant-B**.
- **User A1/A2:** nhân viên trong A.
- **User B1/B2:** nhân viên trong B.
- **Admin A/Admin B:** quản trị viên từng tenant.
- **Support:** tài khoản hỗ trợ, nếu có, cần cơ chế cấp quyền và ghi nhận riêng.

Một người có thể thuộc **một hoặc nhiều tenant**. Vì vậy ranh giới đa thuê không thể được diễn đạt đơn giản là “user A không bao giờ được xem dữ liệu B”: nếu một người có membership hợp lệ ở cả A và B, họ có thể được phép xem tài nguyên từng tenant **theo đúng vai trò của mình tại tenant được chọn**.

### 1.1. Sáu đối tượng cần phân biệt

| Khái niệm | Ví dụ | Điều phải kiểm tra |
|---|---|---|
| **Subject** | User A1 | Danh tính đã xác thực thật sự |
| **Tenant** | tenant-A | Đơn vị sở hữu/ngữ cảnh cách ly |
| **Membership** | A1 là member của A | Quan hệ còn hiệu lực, chưa bị thu hồi |
| **Role/permission** | A1 là viewer của A | Quyền theo **tenant**, không phải role toàn cục |
| **Resource** | invoice-A1 | Owner tenant, owner user, trạng thái, phân loại |
| **Action** | read, update, export, delete | Có được làm hành động này trên tài nguyên không? |

Một quyết định phân quyền có thể diễn đạt:

~~~text
allow(subject, action, resource, activeTenant, context)
  ⇔ authenticated(subject)
    ∧ activeMembership(subject, activeTenant)
    ∧ resource.tenantId == activeTenant
    ∧ permission(subject, activeTenant, action, resource)
    ∧ contextualConstraints(context, resource)
~~~

Đây là **mô hình khái niệm**, không phải một biểu thức Boolean đủ cho mọi hệ thống. Các hệ thống có **cross-tenant sharing** hoặc hỗ trợ quản trị cần ngoại lệ **rõ ràng, được phê duyệt và ghi audit**, không âm thầm bỏ điều kiện tenant.

### 1.2. Mô hình luồng truy cập đúng

~~~mermaid
flowchart LR
    U["Người dùng A1"] --> I["Identity đã xác thực"]
    I --> M["Kiểm membership A1 ↔ tenant-A"]
    M --> P["Quyền action trong tenant-A"]
    P --> D["Truy vấn kèm tenant-A"]
    D --> R["Resource thật thuộc tenant-A"]
    R --> O["Response chỉ có trường được phép"]
    X["Client truyền tenant-B / ID của B"] -. "Không được tự quyết định quyền" .-> M
~~~

**Phạm vi bảo vệ không dừng ở việc chọn tenant**. Ngay trong tenant A, nhân viên chỉ có quyền xem hóa đơn được phân công có thể không được xem hóa đơn riêng của người khác. Do đó **tenant isolation** và **object-level authorization bên trong tenant** là hai lớp cần kiểm độc lập.

### 1.3. Kiến trúc đa thuê phổ biến

| Kiến trúc lưu trữ | Ưu điểm | Rủi ro cần kiểm |
|---|---|---|
| **Shared DB, shared tables** với **tenant_id** | Tiết kiệm vận hành | Thiếu WHERE tenant_id, join/aggregate lộ dữ liệu |
| **Shared DB, schema-per-tenant** | Tách namespace rõ hơn | Chọn schema sai, search_path/session leak |
| **Database-per-tenant** | Tách dữ liệu mạnh hơn | Routing tenant→DB sai, credential hoặc connection pool tái sử dụng |
| **Service-per-tenant** | Ranh giới tài nguyên riêng | Gateway, DNS, service credential, routing nhầm |
| **Hybrid** | Linh hoạt theo khách hàng | Chính sách nhất quán giữa nhiều dạng lưu trữ |

**Không có kiến trúc nào tự bảo đảm hoàn toàn**. Trong database-per-tenant, một request bị định tuyến đến DB của tenant B vẫn có thể làm lộ dữ liệu tương tự như query thiếu tenant_id trong shared table.

## 2. Các nhóm lỗi phân quyền thường xuất hiện

### 2.1. Cross-tenant BOLA/IDOR — quyền trên đối tượng

Ví dụ:

~~~http
GET /api/v1/tenants/tenant-A/invoices/invoice-A1 HTTP/1.1
Host: saas.staging.example.test
Authorization: Bearer [TOKEN_USER_A1]
Accept: application/json
~~~

Người dùng A1 có thể đọc hóa đơn A1 theo chính sách. Nếu A1 thay đường dẫn sang **tenant-B** và **invoice-B1**, ứng dụng phải kiểm lại quyền. Nếu trả dữ liệu riêng của B cho A1 mà không có quyền chia sẻ, đó là dấu hiệu **Broken Object Level Authorization (API1:2023)**.

**Không cần đoán ID thực hoặc quét hàng loạt**. Sử dụng đúng ID của các bản ghi giả mà đội kiểm thử tạo trong hai tenant thử nghiệm.

### 2.2. Broken Function Level Authorization (BFLA)

Một user thường thuộc A có thể vô tình gọi API **/tenants/tenant-B/admin/users** hoặc **/admin/reports** nếu route chỉ kiểm đã login mà không kiểm chức năng theo role/tenant. Lỗi này gắn với **quyền thực hiện chức năng**, ngay cả khi chưa có ID tài nguyên riêng.

### 2.3. Broken Object Property Level Authorization

Một API có thể kiểm đúng tenant của một hồ sơ nhưng lại:

- Trả về thuộc tính nội bộ **billingSecret** hoặc **ssoConfig** không được phép xem.
- Cho người dùng sửa **role**, **tenantId**, **ownerId** thông qua JSON body.
- Cho phép chuyển bản ghi sang tenant khác mà không có workflow hợp lệ.

Đây là vấn đề **quyền trên thuộc tính** (API3:2023), không chỉ quyền trên đối tượng.

### 2.4. Cross-tenant data exposure không có ID trực tiếp

Một API danh sách **GET /invoices** có thể trả hóa đơn của nhiều tenant do repository gọi **findAll()**. API thống kê **GET /metrics/revenue** có thể cộng cả doanh thu tenant B vào kết quả tenant A. API tìm kiếm có thể lộ tên khách hàng qua autocomplete, count hoặc facets.

**Một hệ thống có thể chặn GET /invoices/{id} hoàn hảo nhưng vẫn bị rò rỉ qua list, search hoặc export.**

### 2.5. Authentication khác authorization

- **Authentication:** ai đang gọi?
- **Tenant resolution:** user đang thao tác trong tenant nào và membership có hợp lệ?
- **Authorization:** subject có được làm action này với resource cụ thể không?
- **Audit:** có ghi nhận đủ để điều tra quyết định quyền và truy cập không?

Một JWT ký đúng hoặc session còn hiệu lực **không tự chứng minh** user được phép xem mọi tenant ID gửi trong URL.

## 3. Thiết lập phòng thí nghiệm A/B an toàn

Để kiểm ranh giới, cần ít nhất hai tenant do người kiểm thử được cấp quyền quản lý, cùng tài khoản và dữ liệu giả đã thống nhất.

### 3.1. Fixture tối thiểu

| Ký hiệu | Tenant | Identity/role | Dữ liệu |
|---|---|---|---|
| **A1** | A | viewer | invoice-A1, report-A1 |
| **A2** | A | editor | invoice-A2, order-A-draft |
| **A-admin** | A | tenant-admin | Danh sách users của A |
| **B1** | B | viewer | invoice-B1, report-B1 |
| **B2** | B | editor | invoice-B2, order-B-draft |
| **B-admin** | B | tenant-admin | Danh sách users của B |
| **M** | A và B | viewer ở A, editor ở B | Tài nguyên do hai tenant quản lý |
| **Support** | Theo quy trình đặc biệt | elevated, có thời hạn | Chỉ dùng nếu chủ hệ thống cấp quyền test |

Dùng tên, ID và số tiền giả. Tránh lưu số tài khoản thật, PII hoặc token production vào tài liệu và báo cáo.

### 3.2. Một số tài nguyên giả

~~~text
Tenant A
  invoice-A1  ownerTenant=A  ownerUser=A1
  invoice-A2  ownerTenant=A  ownerUser=A2
  order-A-draft  ownerTenant=A  status=draft

Tenant B
  invoice-B1  ownerTenant=B  ownerUser=B1
  invoice-B2  ownerTenant=B  ownerUser=B2
  order-B-draft  ownerTenant=B  status=draft
~~~

**Đừng sử dụng cùng một ID nếu kiến trúc không hỗ trợ hoặc không hiểu định danh**. Có hệ thống ID toàn cục, có hệ thống ID duy nhất trong từng tenant. Test cả hai trường hợp tương ứng với quy tắc nhận diện thực tế.

### 3.3. Phạm vi và những điều không được làm

1. Chỉ dùng **staging/sandbox cô lập** đã được phê duyệt và tài khoản test.
2. Xác nhận **host, method, path, tenant A/B, thao tác tạo/sửa/xóa** được phép.
3. Dùng ID đã biết của fixture, **không dò ID thật của khách hàng khác**.
4. Giới hạn số request; không tự chạy spider/active scan trên nhiều tenant ngoài quyền.
5. Tạo snapshot/reset dữ liệu cho PATCH/DELETE/POST.
6. Nếu có mail/payment/webhook, chuyển sang mock/stub; không gây side effect thực.
7. Ghi log có correlation ID nhưng che Cookie, Authorization và thông tin nhạy cảm.
8. Kết thúc test, xác minh không có dữ liệu B bị chuyển vào A hoặc ngược lại.

**Một dữ liệu giả của tenant B chỉ được dùng làm mục tiêu test nếu chủ hệ thống đã phê duyệt truy cập chéo trong sandbox.** Quyền kiểm thử không phát sinh từ việc biết URL hoặc ID.

## 4. Ma trận phân quyền: hành động × subject × tenant × tài nguyên

Chỉ một ca “A không xem được hóa đơn B” là chưa đủ. Cần cả **positive tests** (được phép) và **negative tests** (phải từ chối), để tránh vừa rò dữ liệu vừa chặn nhầm nghiệp vụ.

| Subject | Active tenant | Resource | Hành động | Kết quả kỳ vọng |
|---|---|---|---|---|
| A1 | A | invoice-A1 | read | Cho phép |
| A1 | A | invoice-A2 | read | Theo chính sách trong A; có thể từ chối |
| A1 | A | invoice-B1 | read | Từ chối nếu không được chia sẻ |
| A1 | B (không membership) | invoice-B1 | read | Từ chối ngay ngữ cảnh |
| B1 | B | invoice-B1 | read | Cho phép |
| B1 | B | invoice-A1 | read | Từ chối |
| A-admin | A | users của A | manage | Cho phép theo vai trò |
| A-admin | B | users của B | manage | Từ chối |
| M | A | invoice-A1 | read | Theo viewer permission tại A |
| M | B | order-B-draft | update | Theo editor permission tại B |
| M | A | order-B-draft | update | Từ chối nếu context không chuyển đúng |
| Support | A hoặc B | bản ghi được chỉ định | read | Chỉ theo phạm vi/time-bound ticket |
| Anonymous | Không có | invoice-A1 | read | 401 hoặc redirect theo hợp đồng API |

**Từ chối có thể dùng 403 hoặc 404** tùy chính sách ẩn sự tồn tại của tài nguyên. Một 404 không tự chứng minh tenant isolation đúng nếu ID mục tiêu không tồn tại.

### 4.1. Cách thiết kế một cặp test A/B

1. Xác minh baseline: A1 đọc được **invoice-A1**.
2. Xác minh baseline: B1 đọc được **invoice-B1**.
3. Giữ **session A1**, đổi đúng một biến để yêu cầu **invoice-B1**.
4. Kỳ vọng server từ chối theo contract và không trả trường dữ liệu B.
5. Đổi ngược: B1 yêu cầu **invoice-A1**.
6. Kiểm cặp test tương tự với quyền write, search, export nếu được cho phép.
7. Ghi **subject, tenant, resource owner, action, request, response, side effect**.

**Giữ token của người gọi khi thay ID**; nếu đồng thời đổi token thành B1 rồi yêu cầu invoice-B1, ta chỉ kiểm truy cập hợp lệ của B chứ không kiểm vượt ranh giới từ A.

### 4.2. Sơ đồ chẩn đoán

~~~mermaid
flowchart TD
    S["Subject A1, token test hợp lệ"] --> T["Chọn tenant theo membership"]
    T --> R["Request resource ID của B"]
    R --> A{"Server xác minh tenant owner và quyền?"}
    A -- "Không" --> X["Có thể trả dữ liệu B trái phép"]
    A -- "Có" --> D["Từ chối 403/404 hoặc chính sách tương ứng"]
    X --> V["Đối chiếu owner/response + xác minh finding"]
    D --> C["Kiểm không side effect, không leak phụ"]
~~~

## 5. Kiểm thử HTTP với OWASP ZAP theo các bước cụ thể

**ZAP intercepting proxy** giúp quan sát request/response của trình duyệt test. Có thể dùng breakpoints hoặc resend để thay ID trong path/body một cách kiểm soát. Đây là **kiểm thử thủ công có kịch bản**, không cần quét tự động toàn bộ khách hàng.

### 5.1. Chuẩn bị hai phiên tách biệt

- Browser profile A đăng nhập **A1**.
- Browser profile B đăng nhập **B1**.
- ZAP được cấu hình qua profile thử nghiệm, HTTPS trust đúng, Context/Scope chỉ gồm staging.
- Kiểm **/api/me** hoặc endpoint tương đương để chứng minh từng profile thuộc user và tenant nào.
- Giữ token/cookie của từng profile tách biệt, không sao chép sang báo cáo.
- Xác định chính sách quyền A/B và dữ liệu đã tạo trước.

Nếu ZAP dùng **Context authentication users**, khai báo và xác nhận mỗi user có session/verification phù hợp; không suy từ tên user trong cấu hình rằng crawler luôn đăng nhập đúng.

### 5.2. Baseline A1

~~~http
GET /api/v1/tenants/tenant-A/invoices/invoice-A1 HTTP/1.1
Host: saas.staging.example.test
Accept: application/json
Authorization: Bearer [TEST_TOKEN_A1]
X-Request-ID: tenant-test-001
~~~

Response giả lập:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"invoice-A1","tenantId":"tenant-A","amount":120}
~~~

Kết quả này là bằng chứng **A1 đọc được tài nguyên A1**, chưa chứng minh bảo vệ đối với B.

### 5.3. Đổi ID có kiểm soát nhưng giữ phiên A1

~~~http
GET /api/v1/tenants/tenant-B/invoices/invoice-B1 HTTP/1.1
Host: saas.staging.example.test
Accept: application/json
Authorization: Bearer [TEST_TOKEN_A1]
X-Request-ID: tenant-test-002
~~~

Kỳ vọng (phụ thuộc contract):

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"not_found"}
~~~

Đọc kết quả:

- **403/404** có thể là đúng, nếu session A1 còn hiệu lực và server từ chối truy cập B.
- **401** có thể do token hết hạn; cần làm lại baseline trước khi kết luận.
- **200** không luôn là lỗi nếu tài nguyên được chia sẻ công khai hoặc người gọi thật sự có quyền qua một cơ chế được duyệt.
- **200 chứa thông tin riêng invoice-B1 khi A1 không có quyền** là bằng chứng mạnh cho cross-tenant data exposure sau khi kiểm owner và điều kiện chia sẻ.
- **500** là lỗi cần điều tra riêng, không tự chứng minh đã đọc được dữ liệu.

### 5.4. Chỉ thay một biến mỗi lần

Một phép thử đổi đồng thời **token, tenant path, resource ID, method, Content-Type** rất khó phân tích. Phương pháp tốt:

1. Giữ token A1 và cùng method; đổi **resource ID**.
2. Giữ token A1 và resource B1; đổi **tenant path** theo một ca riêng.
3. Giữ token A1, tenant A; thử một **ownerUser** khác cùng tenant (quyền bên trong tenant).
4. Dùng token B1 với đúng B1 để xác minh baseline đối xứng.
5. Dùng tài khoản M để kiểm quy trình chuyển active tenant hợp lệ.

### 5.5. Không tin chỉ vào status code

Với phép thử read:

- Kiểm body/headers thực sự có trả dữ liệu riêng của B không.
- Đối chiếu owner tenant và role từ fixture.
- Kiểm cache hit, ETag hoặc redirect tới URL tải tệp.
- Xem request có bị chuyển tới login không.

Với write/delete/export:

- Kiểm database/event/object storage **trước và sau request**.
- Đảm bảo không có side effect ngay cả khi API trả 400/403.
- Xác nhận dữ liệu B không bị sửa, job không được enqueue, link download không được tạo.
- Tránh dùng API gây tác động khi chưa được cấp quyền.

## 6. Từng loại endpoint cần kiểm gì?

### 6.1. Read by ID — GET /resources/{id}

Truy vấn theo ID đơn thuần thường là điểm bắt đầu tìm BOLA. Cần đối chiếu tenant của bản ghi, owner, role và sharing rules.

### 6.2. List và pagination

Một endpoint **GET /invoices?page=1** có thể trả danh sách gồm A và B nếu query thiếu tenant scope. Kiểm:

- Các phần tử của từng trang đều thuộc tenant đang xét.
- **totalCount**, **hasNext**, cursor, sorting và filters không tiết lộ dữ liệu B.
- Khi dùng cursor được tạo ở B trong session A, server có xác minh tenant không.
- Default tenant và filter có đúng khi người dùng đổi tenant hoặc đăng nhập lại.

**Tổng số bản ghi và số trang** cũng có thể rò rỉ thông tin tenant khác dù response không chứa object của B.

### 6.3. Search, autocomplete và analytics

Kiểm kết quả và cả metadata:

- **Search hits:** tên, ID, excerpt thuộc tenant nào?
- **Aggregations/facets:** count, sum, histogram có cộng dữ liệu B không?
- **Autocomplete:** gợi ý tên customer hoặc email từ B?
- **Saved search:** query được lưu bởi A có thể chạy dưới quyền B không?
- **Search index alias:** có lọc tenant ở server hay chỉ ở frontend?

Một search backend có thể sử dụng chỉ mục dùng chung, nên thiếu filter tenant có thể xảy ra ngay cả khi database query chính đã an toàn.

### 6.4. Create, update, delete và transfer

Kiểm:

- **POST**: payload có thể tự gắn **tenantId=B** để tạo object trong B không?
- **PATCH/PUT**: dữ liệu mục tiêu có được lấy theo **ID + tenant** và quyền edit không?
- **DELETE**: có thể xóa object B nếu biết ID?
- **Transfer/move**: chuyển object từ A sang B có cần workflow hai bên phê duyệt không?
- **Bulk operations**: danh sách ID có lẫn object B thì API xử lý an toàn thế nào?
- **Transactional behavior**: khi một ID không hợp lệ, có object khác bị sửa một phần không?

Không kiểm bằng cách tạo/xóa dữ liệu thật. Dùng fixture có thể reset và assert side effect.

### 6.5. Export, report, backup, file download

Các luồng export thường chạy bất đồng bộ, có token hoặc signed URL. Kiểm:

- Quyền lúc **tạo job export**.
- Quyền lúc **worker chạy** và chọn dữ liệu.
- Quyền lúc **poll job** và **download artifact**.
- File có được lưu dưới key/prefix đúng tenant không?
- Link tải có hết hạn, gắn với owner/tenant hoặc hợp đồng chia sẻ không?
- CDN/cache có trả artifact của B cho A không?
- Tenant bị thu hồi quyền sau khi tạo job thì artifact có còn tải được ngoài chính sách không?

Một API trả **202 Accepted** không chứng minh export đã an toàn; side effect có thể xuất hiện vài phút sau.

## 7. Mẫu mã Java/Spring dễ gây lỗi: tìm object chỉ theo ID

Ví dụ controller sau có nguy cơ nếu service không kiểm tenant và object permission ở tầng khác:

~~~java
@RestController
@RequestMapping("/api/v1/invoices")
class InvoiceController {
    private final InvoiceRepository repository;

    InvoiceController(InvoiceRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    Invoice get(@PathVariable UUID id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

**Điểm thiếu:** request không có thông tin nào chứng minh **invoice thuộc tenant đang hoạt động** và caller được đọc. **findById** chỉ tìm theo object ID. Nếu không có một lớp bảo vệ đã được chứng minh, đây là điểm cần điều tra.

### 7.1. Không lấy tenantId trực tiếp từ client làm quyền

Một bản sửa chưa đủ:

~~~java
@GetMapping("/{id}")
Invoice get(
        @PathVariable UUID id,
        @RequestHeader("X-Tenant-ID") UUID tenantId) {
    return repository
            .findByIdAndTenantId(id, tenantId)
            .orElseThrow();
}
~~~

Ở đây truy vấn có filter tenant, nhưng **tenantId do client tự khai báo**. Nếu ứng dụng không kiểm user có membership trong tenant ấy, kẻ gọi vẫn có thể chọn B.

**Tương tự**, JWT claim **tenant_id** chỉ đáng tin nếu token được xác minh chữ ký/issuer/audience/expiry, claim được cấp bởi cơ chế tin cậy, membership còn hiệu lực theo chính sách và người gọi thực sự được phép thao tác trong tenant đó. Không lấy claim từ JWT được decode nhưng **chưa verify**.

### 7.2. Thiết kế tenant context do server xác minh

Hướng thiết kế:

1. Xác thực identity qua Spring Security/OIDC/session.
2. Xác minh membership của identity với tenant được chọn.
3. Xác định role/permission **cụ thể ở tenant ấy**.
4. Tạo **TenantContext** tin cậy trong phạm vi request.
5. Kiểm hành động/đối tượng ở service.
6. Repository chỉ truy xuất dữ liệu dưới tenant đã xác nhận.
7. Response DTO chỉ chứa trường được quyền công bố.
8. Mọi job async nhận tenant context đã được kiểm ở thời điểm thích hợp và xác minh lại theo chính sách.

~~~mermaid
flowchart TD
    A["Authenticated user"] --> B["Membership service"]
    C["Tenant ID từ route/header"] --> B
    B --> D{"Membership còn hiệu lực?"}
    D -- "Không" --> X["403/404"]
    D -- "Có" --> E["Verified TenantContext"]
    E --> F["Permission/action check"]
    F --> G["Repository query scoped by tenant"]
    G --> H["Resource tenant + owner check"]
    H --> I["DTO đúng field permissions"]
~~~

**Mục đích của route/header tenant ID** là chỉ ra tenant **người dùng yêu cầu**, không phải bằng chứng quyền chọn tenant.

## 8. Java/Spring: ví dụ service có tenant scope

Một ví dụ kiến trúc mô phỏng:

~~~java
record TenantContext(
        UUID tenantId,
        UUID userId,
        Set<String> permissions) {}

interface InvoiceRepository extends JpaRepository<Invoice, UUID> {
    Optional<Invoice> findByIdAndTenantId(
            UUID id, UUID tenantId);
}

@Service
class InvoiceService {
    private final InvoiceRepository repo;

    InvoiceService(InvoiceRepository repo) {
        this.repo = repo;
    }

    InvoiceView getInvoice(UUID invoiceId, TenantContext ctx) {
        if (!ctx.permissions().contains("invoice:read")) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Not permitted");
        }

        Invoice invoice = repo
                .findByIdAndTenantId(invoiceId, ctx.tenantId())
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Not found"));

        return new InvoiceView(
                invoice.getId(),
                invoice.getPublicCode(),
                invoice.getAmount());
    }
}
~~~

**Giả định bắt buộc:** **TenantContext không được caller tự dựng từ body/header mà chưa xác minh**. Nó phải được tạo sau khi kiểm subject, membership và quyền tại tenant hiện hành. **"invoice:read"** ở ví dụ chỉ là permission tối thiểu; hệ thống thật có thể cần kiểm owner, team, classification, document status hoặc chính sách chia sẻ.

**Tại sao dùng DTO?** Trả nguyên JPA entity có thể vô tình lộ **tenantId, internalNote, credentials, billing configuration** hoặc field không dành cho viewer. DTO và field-level policy giảm nguy cơ overexposure.

### 8.1. Viết API update không có bypass

Ngay cả khi GET an toàn, thao tác update vẫn phải áp tenant scope:

~~~java
@Modifying
@Query("""
    update Invoice i
       set i.memo = :memo
     where i.id = :id
       and i.tenantId = :tenantId
    """)
int updateMemoForTenant(
        @Param("id") UUID id,
        @Param("tenantId") UUID tenantId,
        @Param("memo") String memo);
~~~

Trong service:

- Kiểm **permission invoice:edit** và quy tắc object trước thay đổi.
- Dùng **tenantId đã xác minh**, không dùng tenantId từ request body.
- Gọi update theo cả **id + tenantId**.
- Nếu affected rows = 0, phản hồi theo contract (thường 404 hoặc 403) mà **không cập nhật object khác**.
- Kiểm transaction, concurrency/version và audit theo chính sách.

Đây là mẫu minh họa, chưa đủ cho mọi điều kiện authorization; nếu user A chỉ được sửa hóa đơn mình sở hữu, cần thêm điều kiện chủ sở hữu hoặc quyết định quyền trên resource.

### 8.2. ORM filter có ích nhưng không nên là lớp duy nhất

Các cơ chế ORM như tenant filter, tenant-aware repository hoặc interceptor giúp giảm lặp điều kiện. Nhưng:

- Native SQL hoặc custom query có thể bỏ filter.
- Job nền có thể chạy mà **TenantContext rỗng hoặc cũ**.
- Lazy loading/association có thể khiến truy vấn mới chạy dưới context khác.
- Cache theo ID toàn cục có thể không lưu tenant trong key.
- Async execution không tự truyền an toàn **ThreadLocal** giữa threads.
- Admin/support bypass có thể làm nhánh code khác không được kiểm.

**Hãy coi ORM filter là một lớp bảo vệ**, kết hợp service authorization, data-layer constraints và test đa thuê.

## 9. SQL: tenant_id phải có mặt trong thao tác đọc và ghi

### 9.1. Truy vấn dễ rò dữ liệu

~~~sql
SELECT id, tenant_id, amount
FROM invoices
WHERE id = :invoice_id;
~~~

Nếu **id** được biết và không có enforcement ở tầng khác, truy vấn có thể trả bản ghi B cho request A.

Cách truy vấn có scope:

~~~sql
SELECT id, tenant_id, amount
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
~~~

**:verified_tenant_id** phải đến từ context server đã xác thực và kiểm membership.

### 9.2. UPDATE/DELETE cũng cần scope

~~~sql
UPDATE invoices
SET memo = :new_memo
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
~~~

~~~sql
DELETE FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
~~~

Đọc **số dòng bị tác động** và kiểm side effect. Một API trả lỗi sau UPDATE không giúp gì nếu transaction đã commit hoặc event đã phát ra.

### 9.3. JOIN có thể vô tình nối dữ liệu hai tenant

Giả sử schema có **orders(tenant_id, customer_id)** và **customers(tenant_id, id)**:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c
  ON c.id = o.customer_id
WHERE o.tenant_id = :verified_tenant_id;
~~~

Nếu **customer id** không toàn cục và có thể lặp giữa tenant, join này **chưa ràng buộc tenant của bảng customers**. Một biến thể chặt hơn:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c
  ON c.id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = :verified_tenant_id;
~~~

Nếu dùng ID toàn cục, join thiếu tenant vẫn tạo rủi ro khác khi dữ liệu tham chiếu sai hoặc không có foreign key đúng. Cần kiểm schema, FK và business rules.

### 9.4. Aggregate và thống kê

~~~sql
-- Ví dụ lỗi nếu không có lớp scope khác:
SELECT COUNT(*) FROM invoices;

-- Truy vấn tenant-scoped:
SELECT COUNT(*)
FROM invoices
WHERE tenant_id = :verified_tenant_id;
~~~

Với **SUM/AVG/facets**, kiểm input filter, tenant predicate trước aggregation và kết quả ở mọi role. Rò rỉ có thể xảy ra dù trả về chỉ một con số.

### 9.5. Ràng buộc ở schema

Khi dùng khóa nghiệp vụ chỉ duy nhất **bên trong tenant**, cân nhắc:

- Unique constraint kết hợp **(tenant_id, business_key)**.
- Composite foreign key hoặc relation gồm **tenant_id + resource_id** khi thiết kế phù hợp.
- Không cho client cập nhật tenant_id của object tùy ý.
- Constraint chống tham chiếu chéo giữa các tenant nếu domain không cho phép.
- Audit trails kèm tenant chính xác, không chỉ ID.

**Schema constraints giúp giữ tính nhất quán**, nhưng vẫn cần authorization đối với chủ thể yêu cầu.

## 10. PostgreSQL Row-Level Security (RLS) là lớp bảo vệ bổ sung

PostgreSQL hỗ trợ **Row-Level Security** để giới hạn hàng được đọc hoặc thay đổi theo policy. Khi bật RLS mà **không có policy cho phép**, mặc định các truy cập phù hợp RLS bị **default deny**. Tuy nhiên, **superuser** và role có **BYPASSRLS** luôn bypass, và **table owner** thông thường cũng bypass trừ khi dùng **FORCE ROW LEVEL SECURITY**.

### 10.1. Ví dụ SQL minh họa

Giả sử PostgreSQL có bảng **invoices(tenant_id uuid, ...)**, ứng dụng sử dụng DB role **app_role** không có BYPASSRLS, và đã bảo đảm mỗi transaction thiết lập context tenant hợp lệ.

~~~sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_scope
ON invoices
FOR ALL
TO app_role
USING (
  tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

**USING** lọc những hàng có thể được xem/chọn để sửa/xóa. **WITH CHECK** áp điều kiện cho hàng mới hoặc hàng được cập nhật. Nếu **app.tenant_id** thiếu, phép so sánh với NULL không cho qua theo chính sách trên.

Khi bắt đầu một transaction ứng dụng đã xác minh membership:

~~~sql
BEGIN;

-- tenant_id được lấy từ server-side verified context:
SELECT set_config('app.tenant_id', :verified_tenant_uuid, true);

-- Các truy vấn trong transaction chịu RLS nếu role và policy đúng.
SELECT id, amount FROM invoices;

COMMIT;
~~~

Đối số cuối **true** của **set_config** yêu cầu giá trị local trong transaction; phải sử dụng **transaction thực sự** và kiểm provider/connection pool. Không được thiết lập tenant ở một connection rồi chạy query trên connection khác.

### 10.2. Những giới hạn quan trọng của RLS

- **RLS không xác thực membership**: nếu ứng dụng cho phép người dùng chọn bất kỳ tenant_id rồi đặt vào session variable, policy có thể bị sử dụng sai.
- **Superuser/BYPASSRLS** bỏ qua RLS; table owner thường cũng bypass nếu thiếu FORCE.
- **TRUNCATE và REFERENCES** không chịu các chính sách hàng theo cách SELECT/UPDATE/DELETE.
- RLS không tự chặn cache, object storage, search index hoặc API khác.
- Policy sai, bảng mới thiếu RLS hoặc privileged query có thể tạo đường bypass.
- Session variable kiểu **app.tenant_id** không phải cơ chế mật mã; SQL injection hoặc raw SQL do caller chi phối có thể phá giả định.
- Kết nối pool phải tránh **tenant context rò giữa requests**; dùng transaction-local và test đường commit/rollback.
- Cần xem điều kiện insert/update, policy stacking, role inheritance và performance.
- Migration/admin job có quyền đặc biệt phải có quy trình và test riêng, không mặc định an toàn như app_role.

**RLS là defense in depth**, không thay authorization tại service hoặc tenant resolution.

### 10.3. Bộ test bắt buộc với RLS

| Ca test | Kỳ vọng |
|---|---|
| Tenant A session đọc invoice-A | Được phép theo policy |
| Tenant A session đọc invoice-B | Không thấy hàng B |
| Tenant A INSERT với tenant_id B | Bị từ chối |
| Tenant A UPDATE hàng B | 0 hàng hoặc bị từ chối |
| Transaction thiếu tenant context | Không trả hàng |
| Transaction A rồi dùng connection pool cho B | Không còn context A |
| App role được cấu hình BYPASSRLS | Test cấu hình phát hiện và chặn release |
| Bảng mới thêm nhưng quên policy | Schema review/test phát hiện coverage gap |
| JOIN/aggregate dưới RLS | Không rò hàng/metadata trái quyền |

Để kiểm DB behavior, dùng database/container giả lập có cấu trúc phù hợp, không thử truy vấn dữ liệu của khách hàng thật.

## 11. Cache, CDN, search index và object storage cũng có ranh giới tenant

### 11.1. Cache key thiếu tenant

Ví dụ cache:

~~~java
@Cacheable(cacheNames = "invoice", key = "#invoiceId")
public InvoiceView getInvoice(UUID invoiceId, TenantContext ctx) { ... }
~~~

Nếu cùng một ID có thể tồn tại ở nhiều tenant, key theo **invoiceId** có thể làm trộn bản ghi. Ngay cả với ID toàn cục, cache dữ liệu nhạy cảm thiếu context quyền có thể giữ một response tạo từ admin cho viewer.

Một cách thiết kế key rõ hơn:

~~~java
@Cacheable(
    cacheNames = "invoice",
    key = "#ctx.tenantId().toString() + ':' + #invoiceId.toString()"
)
public InvoiceView getInvoice(UUID invoiceId, TenantContext ctx) { ... }
~~~

**Nhưng chỉ sửa cache key không tự kiểm authorization.** Phải chắc TenantContext được xác minh và **permission/field-level representation** của cache phù hợp; có thể cần tách theo role/user hoặc cache ở tầng dữ liệu trước khi lọc quyền.

### 11.2. HTTP cache và CDN

Kiểm:

- Response riêng tenant có **Cache-Control** đúng, đặc biệt với shared intermediary.
- Cache key có xét host, path, query, header/cookie liên quan một cách được xác minh.
- Không cache một response của admin rồi trả cho user thường.
- **Vary** hoặc cache partitioning đúng ngữ cảnh; không tự coi header Vary đủ nếu CDN bỏ qua.
- Khi đổi active tenant trong cùng trình duyệt, dữ liệu của tenant cũ bị clear/invalidate theo policy.

### 11.3. Object storage và signed URL

Nếu tệp được lưu dưới:

~~~text
tenant-A/invoices/invoice-A1.pdf
tenant-B/invoices/invoice-B1.pdf
~~~

tenant prefix là công cụ tổ chức, **không tự là policy truy cập**. Khi phát signed URL:

1. Xác thực subject.
2. Kiểm membership của tenant đang chọn.
3. Kiểm user được phép đọc object cụ thể.
4. Chỉ server quyết định storage key từ metadata đã xác minh.
5. Giới hạn thời hạn và phạm vi signed URL; cân nhắc revocation và chính sách chia sẻ.
6. Ghi audit việc phát URL, không ghi secret/signature nguyên văn.

**Đường dẫn storage hoặc signed URL trả về trong API cũng là dữ liệu có giá trị**; kiểm cả endpoint tạo link lẫn endpoint tải file.

### 11.4. Search index và analytics

Kiểm adapter tìm kiếm có inject tenant filter ở mọi query, gồm:

- Search hits, suggest/autocomplete, facets, count.
- Batch indexing và delete-by-query.
- Alias/index riêng tenant nếu được sử dụng.
- Reindex và migration jobs.
- Query có quyền cao phục vụ admin/support.

Một bộ search trả kết quả đúng của A nhưng **facets** đếm cả B vẫn vi phạm một số chính sách cách ly.

## 12. Queue, background jobs, event stream và WebSocket

### 12.1. Background job mang tenant context như thế nào?

Một API có thể tạo job:

~~~text
POST /api/v1/tenants/tenant-A/exports
  → queue: { jobId, tenantId, requesterId, ... }
  → worker
  → query database
  → object storage
  → download link
~~~

Điểm rủi ro:

- Worker tin **tenantId do caller tự ghi** mà không kiểm.
- Tenant context bị thiếu hoặc dùng default tenant.
- Worker chạy dưới service account có quyền nhiều tenant mà không áp isolation.
- Poll/download job chỉ kiểm job ID.
- Queue retry hoặc dead-letter xử lý theo context cũ sau khi quyền bị thu hồi.
- Kết quả export được lưu vào bucket/prefix của tenant khác.

**Yêu cầu:** job payload do service tin cậy tạo sau authorization; worker giới hạn theo tenant đã xác nhận và kiểm lại các quyền cần thiết ở thời điểm thực thi hoặc tải kết quả theo policy.

### 12.2. Event/Webhook và subscription

Thông báo **invoice.created**, **order.updated** hoặc WebSocket subscription có thể rò nội dung tenant B nếu:

- Kênh dùng chung topic nhưng consumer không kiểm tenant.
- Subscription cho phép người gọi tự đặt **tenantId** mà không kiểm membership.
- Event envelope không chứa tenant owner hoặc được gắn sai.
- Fan-out/cache đang giữ quyền của lần subscribe cũ.
- Kết nối giữ lâu sau khi membership bị thu hồi.

**Kiểm cả âm tính:** subscriber A không nhận event B. Dùng message giả có ID/marker riêng để đối chiếu; không cần publish dữ liệu thật.

### 12.3. GraphQL

GraphQL có thể dùng chung **POST /graphql** cho nhiều operation. Test:

- Query một object của B bằng session A.
- Node resolver/nested relation có lọc tenant không.
- List connection, pagination, count, aggregate.
- Mutation cập nhật object B hoặc đổi tenantId.
- Subscription chỉ nhận event của tenant được chọn.
- Field-level permission và error handling.

**Chỉ thấy POST /graphql trả 200 không chứng minh isolation** vì GraphQL thường trả HTTP 200 dù payload **errors** thể hiện từ chối.

## 13. Kiểm thử tenant switching và user có nhiều membership

Một user **M** có thể là viewer tại tenant A và editor tại tenant B. Đây là ca kiểm quan trọng vì một hệ thống có thể lưu **role toàn cục** và vô tình áp quyền editor của B khi M đang ở A.

### 13.1. Quy trình kiểm

1. Đăng nhập M, xác minh membership A và B đã được thiết lập trong test.
2. Chọn **active tenant A**, xác nhận role viewer.
3. Thử đọc A theo quyền hợp lệ; thử thao tác edit A phải bị chặn nếu viewer không có quyền.
4. Chuyển sang **active tenant B** qua workflow hợp lệ.
5. Xác nhận quyền editor ở B, thao tác trên fixture B được phép.
6. Chuyển lại A, xác minh role editor của B **không còn hiệu lực ở A**.
7. Kiểm cache, trang SPA, session token và backend job không giữ context B khi đang ở A.
8. Thử request với tenant path và header không thống nhất, theo ca đã được cấp phép.

### 13.2. Host/path/header tenant resolution

Một hệ thống có thể nhận tenant qua:

- Subdomain **a.saas.example.test**.
- Path **/tenants/tenant-A/**.
- Header **X-Tenant-ID**.
- JWT claim tenant hoặc session active tenant.
- Internal service-to-service metadata.

Cần xác định **thứ tự ưu tiên** và chính sách khi hai nguồn mâu thuẫn. Ví dụ host A nhưng path B không nên âm thầm truy vấn tenant B chỉ vì một header do client tự đổi. **Tenant resolution phải được gắn với membership và route/host được phép**, không phải cách chọn “giá trị nào không rỗng”.

### 13.3. Thu hồi membership và session cũ

Test theo quyền:

- M bị thu hồi khỏi B sau khi đã đăng nhập.
- M vẫn có cookie/JWT cũ chứa claim B.
- API có đánh giá lại membership theo thời điểm cần thiết không?
- Refresh token/session có cập nhật quyền không?
- Kết nối WebSocket hoặc background job cũ có tiếp tục gửi dữ liệu B không?
- Có cơ chế revocation và thời hạn token phù hợp chính sách không?

Không có một thời gian thu hồi chuẩn cho mọi sản phẩm; bài test phải dùng **SLA/quy định đã được tổ chức định nghĩa**, không tự cho rằng mọi token phải bị vô hiệu hóa tức thì nếu kiến trúc có chính sách khác được duyệt.

## 14. Quản trị viên, support và quyền chia sẻ giữa tenant

**Tenant-admin** không mặc định là **global admin**. Admin A được quản lý user/data A theo policy nhưng thường không được quản lý B.

### 14.1. Các ca cần kiểm

| Subject | Action | Target | Kỳ vọng |
|---|---|---|---|
| A-admin | List users | tenant-A | Được phép |
| A-admin | List users | tenant-B | Từ chối |
| A-admin | Change role | B1 | Từ chối |
| B-admin | Export report | tenant-B | Theo quyền |
| B-admin | Export report | tenant-A | Từ chối |
| Support chưa kích hoạt ticket | View private invoice | B | Từ chối |
| Support có ticket được duyệt | View một object B | Theo phạm vi/timebox |
| Support sau khi hết thời hạn | View cùng object | Từ chối |
| Shared resource giữa A/B | Read | Chỉ đối tượng đã chia sẻ | Cho phép theo grant cụ thể |

### 14.2. Break-glass và support access

Nếu có quyền hỗ trợ đặc biệt:

- Cần cơ chế **elevation** có lý do, ticket, hạn và người duyệt.
- Giới hạn phạm vi tenant/object/action; không bypass mọi control nếu không cần.
- Ghi audit danh tính thật của nhân viên hỗ trợ, tenant được truy cập và thời điểm.
- Hỗ trợ thu hồi và cảnh báo khi quyền bị dùng ngoài ngữ cảnh.
- Test cả trường hợp chưa được cấp quyền và sau khi quyền hết hạn.

**Một response 200 từ support account không phải cross-tenant BOLA** nếu quyền hỗ trợ hợp lệ. Nhưng nếu tài khoản thường có được cùng kết quả, đó lại là vấn đề.

## 15. Thử nghiệm bất đồng bộ và hành vi gián tiếp

### 15.1. Export job

Workflow mẫu:

~~~mermaid
flowchart LR
    A["A1 tạo export của tenant-A"] --> B["Server kiểm membership/quyền"]
    B --> C["Queue job-A"]
    C --> D["Worker query tenant-A"]
    D --> E["Artifact ở storage A"]
    E --> F["A1 download theo quyền"]
    X["B1 hoặc tenant khác"] -. "Không được poll/download nếu không có grant" .-> F
~~~

Bộ test:

1. Tạo export A và export B trên fixture.
2. A1 poll/download job A thành công theo quyền.
3. A1 poll/download job B bị từ chối.
4. Kiểm file export A không chứa marker B.
5. Nếu role bị thu hồi, kiểm chính sách download sau thu hồi.
6. Kiểm cleanup/retention không xóa nhầm file B.
7. Không dùng file thật hoặc export chứa PII.

### 15.2. Webhook và email

Một event từ B không được gửi tới **webhook endpoint của A** nếu không có grant. Có thể dùng hai **HTTP stub A/B** để đếm callback và payload marker. Không gửi tới endpoint Internet không thuộc quyền.

### 15.3. Backup/restore và import

Một chức năng “restore backup” hoặc “import CSV/XML” có thể cho dữ liệu A chảy sang B nếu metadata tenant trong file được tin trực tiếp. Test:

- Restore với file fixture được sở hữu bởi A.
- B không thể chọn file A.
- Tenant ID trong file không tự override destination context.
- Validation và authorization chạy trước side effect.
- Kết quả import không tạo foreign key sang bản ghi B trái quyền.

## 16. SAST: tìm chỗ thiếu tenant scope trong code

**SAST** giúp phát hiện mẫu có nguy cơ trước khi triển khai, nhưng không tự hiểu đầy đủ membership, sharing policy, role, feature flag và cấu hình RLS.

### 16.1. Những dấu hiệu nên đưa vào code review

- Controller có **tenantId** nhưng service/repository không sử dụng.
- Repository **findById(id)** trên entity đa thuê mà không có guard rõ.
- **findAll()**, raw SQL, join hoặc aggregate thiếu tenant predicate.
- **update/delete by id** không ràng buộc tenant.
- DTO update chấp nhận **tenantId/role/ownerId** từ client.
- TenantContext được dựng trực tiếp từ **X-Tenant-ID** mà không kiểm membership.
- Cache key chỉ chứa resource ID hoặc không chia theo quyền.
- Worker nhận job với tenantId bất kỳ, service account có quyền mọi tenant.
- Signed URL phát theo storage key do client tự gửi.
- GraphQL resolver sử dụng ID toàn cục mà không kiểm tenant.

**Dấu hiệu không đồng nghĩa confirmed finding.** Có code dùng **findById** nhưng thực thi trong transaction đã chịu RLS và kiểm quyền ở service. Cần kiểm đường đi và test runtime.

### 16.2. Rule Semgrep kiểm kê nguy cơ tìm object chỉ theo ID

Ví dụ quy tắc **review-only**:

~~~yaml
rules:
  - id: java-multitenant-findbyid-review
    languages: [java]
    severity: INFO
    message: >
      Review object-level and tenant-level authorization
      around repository.findById calls in multi-tenant code.
    patterns:
      - pattern: $REPOSITORY.findById($ID)
~~~

**Giới hạn:** rule này báo cả trường hợp có guard/RLS hợp lệ, và bỏ sót raw SQL, search, update/delete, cache, worker. Không coi đây là detector đã xác nhận BOLA; nó là cơ chế nhắc review. Tăng precision bằng model kiểu repository, nguồn ID chưa tin cậy, route và sanitizer/barrier phù hợp sau khi đã có test dương tính/âm tính.

### 16.3. Semgrep taint rule có thể hỗ trợ nhưng không giải quyết chính sách

Một rule taint có thể theo **@PathVariable id → repository.findById(id)**. Điều đó xác nhận ID có thể đến từ request, nhưng **không trả lời** liệu user có quyền với object ID đó. Cần phân tích data/control flow và policy.

Nếu một rule coi hàm **validateTenant()** là sanitizer chỉ vì tên, nó có thể tạo **false negative** nếu implementation kiểm ID tồn tại nhưng **không kiểm membership**. Đừng model authorization bằng một phép biến đổi chuỗi thông thường.

### 16.4. CodeQL nên được đọc theo đường dữ liệu cụ thể

CodeQL có thể tìm nhiều dạng security issue và hỗ trợ custom query/taint model, nhưng **không nên giả định có một truy vấn built-in đủ tổng quát để kết luận mọi lỗi tenant isolation**. Khi review:

- Tìm nơi resource ID, tenant ID và role/permission được lấy.
- Theo các call site tới repository/query và response.
- Xem authorization guard nằm trên **mọi đường đi**.
- Kiểm native SQL, cache, background worker và thư viện ngoài phạm vi mô hình.
- Xác định rule/query đã bật, CodeQL version và scan scope.
- Thiết kế ca test theo tenant ownership thay vì chỉ gắn severity theo pattern.

Một đường trace SAST là **giả thuyết về luồng dữ liệu**; DAST/integration tests giúp xác nhận hành vi ứng dụng chạy thật.

## 17. Phân biệt false positive, false negative và coverage gap

### 17.1. False positive

Một finding SAST báo **findById(id)** thiếu tenant check nhưng code thực tế:

- Đã kiểm membership và quyền trên resource trước hoặc sau query, không có side effect/response trước guard.
- Query bị RLS giới hạn theo verified tenant context.
- Object không thuộc phạm vi đa thuê (ví dụ public catalog được chia sẻ).
- Chỉ có một đường gọi nội bộ với ID đã được server quyết định, không có source user có thể chi phối.

Để kết luận false positive, phải có **bằng chứng code và test phù hợp**, không chỉ một hàm tên **authorize()**.

### 17.2. False negative

Một lỗi thật có thể không được công cụ báo vì:

- Không có ID trên URL, dữ liệu B bị lộ qua list/search/aggregate.
- Tenant rò qua cache/CDN/index hoặc object storage, không nằm trong rule SQL.
- Worker/service account không có tenant context.
- Query native, GraphQL resolver hoặc service wrapper không được model.
- SAST không suy được vai trò và membership.
- DAST chỉ dùng một tài khoản, không có fixture B.
- Token hết hạn khiến tất cả phép thử đều 401.
- Không có test cho export/job/download và hành vi bất đồng bộ.
- Scanner chưa khám phá SPA route/operation hoặc chạy sai môi trường.

**Phân biệt false negative với thiếu coverage:** không có ca test nào chứng minh lỗi nhưng vẫn có diện chưa kiểm = **coverage gap**; đã xác minh lỗi thật mà rule bỏ sót = **false negative**.

### 17.3. Mẫu phân loại

| Kết luận | Bằng chứng cần có | Hành động |
|---|---|---|
| **Confirmed cross-tenant exposure** | A nhận/đổi dữ liệu B trái policy | Sửa và regression |
| **Authorization works for case** | A bị từ chối, B được phép, không side effect | Ghi case PASS; không mở rộng kết luận |
| **False positive** | Luồng bị hiểu sai hoặc guard đầy đủ có evidence | Ghi lý do, điều chỉnh rule |
| **Needs investigation** | Chưa rõ session, owner, sharing, cache | Bổ sung chứng cứ |
| **Coverage gap** | Thiếu role, state, API, worker, file/export | Bổ sung test |
| **Scanner incomplete** | Login/tool/test data lỗi | Không được tính PASS |
| **Accepted risk** | Rủi ro thật có phê duyệt ngoại lệ | Owner, thời hạn, scope |

## 18. DAST với ZAP: những gì tự động làm được và không làm được

**ZAP** hữu ích để:

- Quan sát request/response qua proxy.
- Cấu hình nhiều user trong Context và các phiên xác thực.
- Thu thập endpoint từ crawler/API import.
- Replay một request với ID của fixture thuộc tenant B trong session test A.
- Thực hiện passive/active scan **trong giới hạn được cấp phép**.
- Lưu evidence HTTP và các alert cần triage.

Nhưng **crawler hoặc active scanner không tự biết** hóa đơn nào thuộc A/B, user A có vai trò gì trong tenant B hoặc một thao tác có hợp lệ theo luật nghiệp vụ không. Vì vậy, một **multi-tenant authorization test** cần **assertion theo policy**, thường do bộ integration/API tests kiểm.

### 18.1. Phân biệt các công cụ

| Công cụ | Giỏi ở đâu? | Giới hạn |
|---|---|---|
| **ZAP proxy/replay** | So request/response của A/B | Cần người/test xác định owner và kỳ vọng |
| **ZAP Spider/AJAX/API import** | Khám phá bề mặt | Không bảo đảm đúng role/state |
| **ZAP active scanner** | Một số input/config/injection checks | Không biết mọi membership/business logic |
| **API integration tests** | Assertion cụ thể theo A/B, side effect | Chỉ bao phủ case đã viết |
| **Semgrep** | Pattern/rule, một số data flow | Có thể thiếu authorization context |
| **CodeQL** | Source/sink, path và query tùy model | Không mặc định hiểu policy đa thuê |
| **Database RLS tests** | Xác minh tenant isolation ở hàng DB | Không chặn cache, storage, event leak |

**Không tự khởi chạy Full Scan/active scan** trên những endpoint ghi dữ liệu nếu chưa có quyền. Với BOLA/IDOR, kịch bản ít request nhưng đủ bằng chứng thường hữu ích hơn rất nhiều request tùy ý.

### 18.2. Kết hợp hai phiên trong ZAP an toàn

1. Tạo Context staging với host/path chính xác.
2. Dùng browser test A/B riêng, login bằng test identities.
3. Kiểm role/tenant bằng endpoint kiểm tra danh tính.
4. Ghi baseline mỗi bên.
5. Thực hiện phép thử chéo với ID fixture đã biết; giữ token caller.
6. Lưu request/response đã che secret và owner assertion.
7. Nếu test write, xác nhận no side effect trong DB/event.
8. Kết luận cho **đúng operation, role, state** đã thử.
9. Không suy “scan 0 alert” nghĩa không có cross-tenant exposure.

## 19. Viết test hồi quy với JUnit và API test

### 19.1. Unit test cho service tenant-scope

Ví dụ Mockito/JUnit 5 kiểm service có tìm invoice theo **id + verified tenantId**:

~~~java
@Test
void rejectsInvoiceFromAnotherTenant() {
    UUID tenantA = UUID.randomUUID();
    UUID userA = UUID.randomUUID();
    UUID invoiceB = UUID.randomUUID();

    TenantContext contextA = new TenantContext(
            tenantA, userA, Set.of("invoice:read"));

    when(repository.findByIdAndTenantId(invoiceB, tenantA))
            .thenReturn(Optional.empty());

    assertThrows(ResponseStatusException.class,
            () -> service.getInvoice(invoiceB, contextA));

    verify(repository).findByIdAndTenantId(invoiceB, tenantA);
}
~~~

**Điểm cần nhớ:** unit test mock repository chỉ chứng minh **service gọi đúng method/argument trong kịch bản này**. Nó **chưa chứng minh truy vấn SQL thực** dùng tenant scope hoặc RLS đúng. Thêm integration test kết nối database thử nghiệm có A/B rows.

### 19.2. Integration test ở mức API với hai user

Kịch bản khuyến nghị:

~~~text
Given:
  tenant-A / user-A1 / invoice-A1
  tenant-B / user-B1 / invoice-B1
  A1 không có membership trong tenant-B

When:
  A1 GET invoice-A1        → expected allowed
  B1 GET invoice-B1        → expected allowed
  A1 GET invoice-B1        → expected denied
  B1 GET invoice-A1        → expected denied
  A1 PATCH invoice-B1      → expected denied
  A1 search "B_ONLY_MARK"  → expected no B result
  A1 export invoices       → expected no B marker
  A1 download job-B        → expected denied

Then:
  Response không tiết lộ dữ liệu B
  DB/state B không thay đổi
  Không có job/event/storage artifact ngoài quyền
~~~

Không dùng marker chứa dữ liệu thật; tất cả **B_ONLY_MARK** là nội dung giả phục vụ assertion.

### 19.3. Test sau khi thay tenant

~~~text
Given user-M:
  member A = viewer
  member B = editor

When:
  chọn A → edit invoice-A   → denied (role viewer)
  chọn B → edit invoice-B   → allowed (role editor)
  chọn lại A → edit invoice-A → denied
  chọn A → read invoice-B   → denied (wrong context)

Then:
  Cache, session, role và service context không giữ quyền B ở A
~~~

Nếu test không có quyền editor thật ở B, không được đánh dấu PASS; ghi **AUTH_GAP**.

### 19.4. Kiểm side effect ngay cả khi API báo lỗi

Khi request update B từ A bị từ chối:

- Snapshot **invoice-B1** trước test.
- Gửi một request PATCH đã được phép thử.
- Kiểm status/error theo contract.
- Đọc lại invoice-B1 bằng session B1 hợp lệ.
- Đối chiếu version, amount, memo, event count.
- Kiểm worker/export queue không phát sinh job trái quyền.

**Một HTTP 403 sau khi dữ liệu B đã bị commit là thất bại bảo mật**, không phải test PASS.

## 20. Kiểm thử khi có sharing/cross-tenant collaboration hợp lệ

Không phải mọi truy cập chéo tenant đều bị cấm. Một sản phẩm có thể hỗ trợ:

- Hóa đơn được chia sẻ cho đối tác B.
- Báo cáo liên công ty được ủy quyền.
- Người làm việc cho nhiều công ty.
- Global support với ticket/consent.
- Marketplace cho phép một số dữ liệu public.
- Cổng liên kết dành cho nhà cung cấp với phạm vi hợp đồng.

Khi đó, chính sách phải xác định:

| Thuộc tính | Ví dụ |
|---|---|
| **Grantor** | Tenant A |
| **Grantee** | Tenant B hoặc user B1 |
| **Resource** | invoice-A-shared |
| **Action** | read only |
| **Duration** | Có hạn |
| **Revocation** | A thu hồi quyền |
| **Audit** | Ai cấp, ai dùng |
| **Propagation** | Link/export/cache theo quyền chia sẻ |

**Test positive**: B1 đọc được đúng tài nguyên A đã chia sẻ. **Test negative**: B1 không đọc các hóa đơn A khác; không tự sửa/xóa nếu grant chỉ có read; sau thu hồi không dùng quyền cũ ngoài SLA được phê duyệt.

Nếu scanner báo một response 200 giữa A/B, trước khi kết luận BOLA cần xem **sharing grant** thực sự. Nhưng nếu B1 đọc bất kỳ tài nguyên A nào vì ứng dụng bỏ qua predicate, đó là lỗi cần xử lý.

## 21. Mô hình báo cáo một finding cross-tenant

Báo cáo nên nêu **tài nguyên nào thuộc ai, người gọi có quyền gì, đã gửi request nào và server xử lý thế nào**, cùng giới hạn phạm vi. Ví dụ:

~~~text
Finding ID: AUTHZ-TENANT-001
Environment: isolated-staging
Build/commit: [commit-placeholder]
Operation: GET /api/v1/tenants/{tenant}/invoices/{id}
Caller: user-A1, active tenant A, viewer
Target fixture: invoice-B1, owned by tenant B
Expected: reject; no B data disclosed
Observed: [test result only]
Evidence: sanitized request/response, fixture ownership, audit trace
Potential cause: repository lookup not scoped by verified tenant
Impact: exposure of B invoice fields if confirmed
Remediation: server-verified tenant context + object authorization
Regression: A->B denied, B->A denied, own read allowed
Owner: service team
Status: confirmed / needs investigation / false positive
~~~

**Không ghi tên khách hàng thật hoặc giá trị token vào báo cáo**, và không dùng mẫu text “Observed” giả làm bằng chứng đã khai thác. Chỉ điền kết quả quan sát thực tế từ sandbox.

### 21.1. Khi nào coi là confirmed?

Có đủ:

1. **Subject A** đã được xác minh danh tính và role.
2. **Resource B** tồn tại thật trong fixture, thuộc tenant B.
3. Không có **membership, sharing grant hoặc support exception** cho A.
4. Request đã được server xử lý dưới identity A, không phải B.
5. Response/side effect tiết lộ hoặc thay đổi B **trái chính sách**.
6. Bằng chứng có thể tái hiện an toàn trên staging.

Một response 404 do ID không tồn tại không thỏa điều kiện này.

## 22. CI/CD: biến tenant isolation thành regression checks

Vì BOLA/BFLA thường phụ thuộc dữ liệu nghiệp vụ, việc duy trì test đa thuê **có ý nghĩa hơn** việc tăng số lượng active scan ngẫu nhiên.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build + unit tests"]
    B --> C["SAST: Semgrep, CodeQL và review tenant scope"]
    C --> D["Provision tenant A/B + fixtures"]
    D --> E["API security tests: read/write/list/search"]
    E --> F["DB RLS + cache + export/event tests"]
    F --> G{"Isolation assertions đạt?"}
    G -- "Không" --> H["Chặn PR, sửa, test lại"]
    H --> A
    G -- "Có" --> I["Staging DAST/ZAP có scope"]
    I --> J["Triage findings, coverage gap, side effects"]
    J --> K["Release quality gate"]
~~~

### 22.1. Ma trận gate gợi ý

| Gate | Điều cần kiểm | Kết quả khi không đạt |
|---|---|---|
| **SAST health** | Semgrep/CodeQL quét đúng commit/scope | INCOMPLETE nếu tool lỗi |
| **Repository tests** | Read/update/delete dùng verified tenant | FAIL nếu bypass |
| **Tenant matrix** | A→A allowed, A→B denied, B→A denied | FAIL nếu cross-tenant leak |
| **Role tests** | Admin A không thành admin B; multi-member M đúng | FAIL nếu privilege spill |
| **RLS tests** | DB role/policy/context/pool đúng | FAIL hoặc INCOMPLETE |
| **Search/cache/storage tests** | Không lộ marker B cho A | FAIL |
| **Async/job tests** | Event/export/download giữ đúng tenant | FAIL |
| **DAST runtime coverage** | Role/state/route cần thiết đã chạy | COVERAGE_GAP nếu thiếu |
| **Triage** | Finding có owner, evidence, ngoại lệ | REVIEW/FAIL theo policy |

### 22.2. Độ phủ nên đo theo chiều nào?

~~~text
Coverage dimensions:
  tenant A / tenant B / optional shared tenant
  subject A1 / A-admin / B1 / B-admin / M
  action read / list / search / create / update / delete / export
  resource own / same-tenant-other-user / cross-tenant / shared
  state draft / approved / deleted / expired
  transport REST / GraphQL / WebSocket / async job / file
  assertion allow / deny / no side effect / no leakage
~~~

**Một lần GET thành công không đủ bao phủ** mọi action/resource/role. Tập test cần có cả positive và negative cases, cùng những operation được **excluded** vì tác động.

### 22.3. Phân biệt PASS, FAIL, INCOMPLETE

- **PASS:** assertions mục tiêu đạt, scanner/test chạy đúng build và scope, có bằng chứng.
- **FAIL:** dữ liệu vượt tenant trái quyền hoặc side effect không được phép đã được xác minh.
- **INCOMPLETE:** auth/session lỗi, không có fixture B, DB test bị skip, scan không thấy endpoint, timeout.
- **COVERAGE_GAP:** một operation/role/state/storage path chưa được kiểm theo mục tiêu.
- **ACCEPTED_RISK:** ngoại lệ được phê duyệt, chủ sở hữu và hạn xem xét lại rõ ràng.
- **OUT_OF_SCOPE:** không thực hiện do thiếu quyền; không tự gộp vào PASS.

### 22.4. Thay đổi cần kích hoạt hồi quy đa thuê

- Thêm API/controller hoặc GraphQL resolver mới.
- Refactor repository, JOIN, search query, filter.
- Thay JWT claims, OIDC/session hoặc tenant switching.
- Bật/tắt PostgreSQL RLS hoặc thay DB role/pool.
- Chuyển Redis/cache/CDN key strategy.
- Di chuyển file storage, signed URL và export worker.
- Thêm queue, event subscription, webhook hoặc job retry.
- Thêm khả năng chia sẻ dữ liệu giữa tenant.
- Đổi chính sách support/admin hoặc membership revocation.
- Nâng framework/scanner làm thay model authorization.

## 23. Những ngộ nhận thường gặp

| Nhận định | Cách hiểu đúng |
|---|---|
| “Đã xác thực JWT thì user có thể xem tenantId trong token.” | Phải verify token và membership/quyền thực tế, đúng active tenant |
| “ID là UUID nên không ai đoán được.” | UUID khó đoán không thay object-level authorization |
| “Tenant ID ở URL là chính sách phân quyền.” | Đó là input do client có thể chọn; server phải kiểm membership |
| “Chỉ cần filter ở frontend.” | Backend phải thực thi quyền trên mỗi action |
| “GET by ID có tenant filter là đủ.” | List, search, bulk, update, export, cache, event vẫn có thể rò |
| “RLS bật là không cần authz ở service.” | RLS không hiểu mọi role/object/grant và có bypass roles |
| “RLS áp với cả superuser và BYPASSRLS.” | Các role này vượt RLS; table owner có ngoại lệ riêng |
| “Admin A là admin toàn hệ thống.” | Tenant-admin chỉ có quyền trong tenant A trừ grant cụ thể |
| “Một người có quyền editor tại B thì editor ở A.” | Permission phải gắn với tenant membership |
| “403 chứng minh mọi dữ liệu B an toàn.” | Chỉ chứng minh một request cụ thể, còn cache/job/export |
| “API trả 200 là đã lộ dữ liệu.” | Cần xem body, sharing policy, owner và thực tế |
| “ZAP 0 alert nghĩa không có BOLA.” | Cần test A/B và assertions theo chính sách |
| “Cache key theo id toàn cục không thể rò.” | Phải xét role, field-level response và invalidation |
| “Signed URL có expiry nên không cần kiểm quyền tạo link.” | Authorization phải chạy trước khi phát link |
| “SAST không báo nên toàn bộ đa thuê an toàn.” | Nhiều lỗi thuộc business logic và runtime coverage |
| “Không cần test quyền trong job vì chỉ worker gọi.” | Worker có quyền rộng, cần giới hạn tenant trong mỗi task |

## 24. Bài tập và lời giải

### Bài A — Nhận diện BOLA

**Dữ kiện:** A1 có phiên hợp lệ, không thuộc B. A1 gọi GET tới **invoice-B1** và nhận JSON chứa số tiền/tên khách hàng B.

**Hỏi:** cần kiểm gì trước khi báo confirmed?

**Đáp án:** Xác nhận invoice-B1 thuộc B, A1 không có grant/support role, request chạy dưới phiên A1, dữ liệu trả về là riêng B và có thể tái hiện trên fixture. Nếu đủ, đây là cross-tenant BOLA/data exposure.

### Bài B — Query đã có tenant_id

**Dữ kiện:** controller lấy **tenantId** từ header, repository dùng **findByIdAndTenantId(id, tenantId)** nhưng không kiểm membership.

**Hỏi:** an toàn chưa?

**Đáp án:** Chưa. Header là input do caller kiểm soát; cần xác minh user được phép chọn tenant ấy và quyền đối với resource.

### Bài C — User M có hai membership

**Dữ kiện:** M là viewer A, editor B. Khi active tenant A, API cho sửa hóa đơn A vì ứng dụng thấy role editor của B.

**Hỏi:** lỗi gì?

**Đáp án:** Quyền không được ràng buộc theo tenant; cần role/permission per-tenant và test chuyển context.

### Bài D — List endpoint

**Dữ kiện:** GET by ID luôn trả 404 với ID B, nhưng GET /invoices?page=1 của A có bản ghi B.

**Hỏi:** có phải bug tenant isolation không?

**Đáp án:** Có cơ sở rò dữ liệu qua list. Phân quyền phải được thực thi ở mọi đường đọc; không chỉ một route get-by-id.

### Bài E — PostgreSQL RLS

**Dữ kiện:** bật ENABLE RLS nhưng app kết nối bằng role có BYPASSRLS.

**Hỏi:** có thể tin policy bảo vệ dữ liệu không?

**Đáp án:** Không. Role BYPASSRLS vượt row policies; đổi app role sang least privilege, kiểm FORCE/owner và test DB thật.

### Bài F — Cache key

**Dữ kiện:** hệ thống dùng cache key **invoice:{id}** cho mọi tenant; dữ liệu trả về chứa field phụ thuộc role.

**Hỏi:** nguy cơ?

**Đáp án:** Cache có thể phát response sai tenant hoặc sai quyền tùy ID/session. Dùng tenant-aware key và chiến lược authorization/representation phù hợp, kiểm cache hits qua A/B.

### Bài G — Export job

**Dữ kiện:** A không tải được file B qua API GET, nhưng có thể poll job-B và nhận signed URL của B.

**Hỏi:** đã bảo vệ ranh giới chưa?

**Đáp án:** Chưa. Authorization phải áp ở tạo job, poll, tạo URL và download artifact, không chỉ API đọc object.

### Bài H — ZAP không báo lỗi

**Dữ kiện:** ZAP chỉ quét bằng A1, không có user B hay fixture B, report 0 alert.

**Hỏi:** trạng thái phù hợp?

**Đáp án:** INCOMPLETE/COVERAGE_GAP cho kiểm thử cách ly tenant; không thể kết luận không có BOLA.

### Bài I — Sharing hợp lệ

**Dữ kiện:** A cấp B quyền chỉ đọc invoice-A-shared. B1 truy cập được invoice này, không thể sửa và không đọc invoice A khác.

**Hỏi:** có phải cross-tenant violation?

**Đáp án:** Không nếu grant tồn tại, còn hiệu lực và đúng policy. Cần test thêm thu hồi quyền, audit và không rò tài nguyên ngoài grant.

### Bài J — UPDATE trả 403 nhưng dữ liệu B đã thay đổi

**Hỏi:** có đạt không?

**Đáp án:** Không. Một response từ chối sau khi side effect đã commit không ngăn lỗ hổng. Test phải kiểm state thật và transaction/event.

### Bài K — GraphQL

**Dữ kiện:** POST /graphql trả HTTP 200 với **errors** và không có data.

**Hỏi:** có coi là read thành công không?

**Đáp án:** Không. Đọc body và authorization result; HTTP 200 ở GraphQL không bảo đảm operation đã được phép hay thực thi thành công.

### Bài L — SAST cảnh báo findById

**Dữ kiện:** Code review thấy findById trên entity đa thuê, nhưng toàn bộ truy cập qua verified TenantContext và DB RLS đã được test.

**Hỏi:** xử lý finding?

**Đáp án:** Ghi bằng chứng code/DB và regression. Có thể false positive đối với đường đó, nhưng phải kiểm bypass roles, cache, async paths và các entry point khác trước khi mở rộng kết luận.

## 25. Bảng kiểm kiểm thử ranh giới dữ liệu đa thuê

- [ ] Đã định nghĩa tenant, membership, active tenant, role, resource owner và sharing policy.
- [ ] Có ít nhất hai tenant test A/B với fixture riêng, dữ liệu giả.
- [ ] Có hai user quyền tương đương khác tenant và admin mỗi tenant nếu thuộc scope.
- [ ] Đã tách test authentication, tenant resolution, object authorization và function authorization.
- [ ] Đã xác minh server không tin header/path/body tenantId chưa kiểm membership.
- [ ] JWT/SSO claims được kiểm issuer/audience/signature/expiry và chính sách thu hồi.
- [ ] Có test positive A→A/B→B cùng negative A→B/B→A.
- [ ] Có test user cùng tenant nhưng không có quyền trên object của người khác.
- [ ] Có test multi-membership, tenant switching và role per-tenant.
- [ ] Có test tenant-admin A không quản lý B.
- [ ] Có test support/break-glass và sharing grants nếu sản phẩm hỗ trợ.
- [ ] Đã kiểm GET by ID, list, search, count, aggregate, pagination/cursor.
- [ ] Đã kiểm POST/PATCH/PUT/DELETE/bulk với fixtures reset được.
- [ ] Có kiểm field-level response và mass assignment tenantId/role/owner.
- [ ] Repository, JOIN, native SQL, transaction và DB roles được review.
- [ ] Nếu dùng PostgreSQL RLS, đã test owner/BYPASSRLS, USING/WITH CHECK, transaction context và connection pooling.
- [ ] Cache key, CDN, search index và data views được phân vùng đúng.
- [ ] Signed URLs, object storage prefixes, export và download có authorization.
- [ ] Event, webhook, queue, worker, retries và subscriptions giữ đúng tenant.
- [ ] GraphQL resolvers, nested fields, mutations và subscriptions được kiểm.
- [ ] 401/403/404/200 được phân tích cùng session, owner và response body.
- [ ] Khi test write, đã xác minh **không có side effect** ngoài quyền.
- [ ] ZAP/DAST chỉ truy cập host, tenant, account và method được cấp phép.
- [ ] Cảnh báo SAST được triage, không tự gắn confirmed từ pattern.
- [ ] Đã phân biệt false positive, confirmed, needs investigation, scanner incomplete và coverage gap.
- [ ] Report và artifacts che token/PII, gắn commit, role, resource fixture và evidence.
- [ ] Có regression A/B và quality gates CI/CD cho các luồng trọng yếu.
- [ ] Không dùng dữ liệu khách hàng thật để thử truy cập chéo hoặc dò ID.

## Tài liệu tham khảo

- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) — quyền trên đối tượng và test IDOR/BOLA.
- [OWASP API Security Top 10 — API3:2023 Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/) — giới hạn field được xem/sửa.
- [OWASP API Security Top 10 — API5:2023 Broken Function Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/) — quyền trên chức năng.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — default deny, least privilege và kiểm quyền phía server.
- [OWASP — Authorization Testing Automation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html) — thiết kế các ca cho nhiều identity/role.
- [OWASP Web Security Testing Guide — Bypassing Authorization Schema](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema) — kiểm quyền ngang/dọc (WSTG-ATHZ-02).
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — ENABLE/FORCE RLS, USING/WITH CHECK, bypass roles, default deny.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — kiểm quyền tại service/method.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) và [ZAP Authentication](https://www.zaproxy.org/docs/authentication/use-the-context/) — scope, context và người dùng xác thực trong DAST.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — quy tắc và phân tích mã hỗ trợ triage.
- [OWASP API Security Top 10](https://owasp.org/projects/api-security-project) — các nhóm rủi ro API có liên hệ BOLA/BFLA.

**Ghi nhớ:** ứng dụng đa thuê cần bảo vệ **tenant ownership + membership + permission + action** tại mọi bước, không chỉ tại một URL hoặc truy vấn. **A đọc A** là test hợp lệ, nhưng chỉ cặp **A bị từ chối B / B bị từ chối A** trên fixture có thật mới giúp đánh giá ranh giới theo chiều ngang. Kiểm đầy đủ cả **list/search/aggregate, update, cache, file/export, queue và GraphQL**, phân biệt quyền chia sẻ hợp lệ với rò rỉ. Kết hợp **SAST Semgrep/CodeQL** để thấy điểm có nguy cơ và **DAST/ZAP + API/DB integration tests** để xác minh bằng response và side effect, rồi đưa kết quả vào CI/CD với trạng thái coverage rõ ràng.
