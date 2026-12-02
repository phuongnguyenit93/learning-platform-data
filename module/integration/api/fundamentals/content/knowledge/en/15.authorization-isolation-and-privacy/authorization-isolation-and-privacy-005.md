# Tách biệt tenant và ranh giới dữ liệu giữa các tổ chức

Trong một nền tảng API phục vụ nhiều doanh nghiệp, **cùng một dịch vụ** có thể lưu đơn hàng, hóa đơn và khách hàng của hàng trăm tổ chức. Người dùng của tổ chức A đăng nhập hợp lệ, có quyền đọc đơn hàng, nhưng điều đó **không có nghĩa** họ được đọc đơn hàng của tổ chức B. Nếu API chỉ kiểm tra “token hợp lệ” hoặc “người gọi có quyền orders:read” mà bỏ qua **đơn hàng thuộc tổ chức nào**, một yêu cầu với ID được thay đổi có thể làm lộ dữ liệu tổ chức khác.

Bài học thuộc chương **Phân quyền, cô lập dữ liệu và quyền riêng tư** của module **INTEGRATION_API_FUNDAMENTALS**. Khi thiết kế API như hợp đồng giao tiếp giữa các hệ thống, cần xác định rõ *tenant* và ranh giới dữ liệu, kiểm tra quyền theo tài nguyên, bảo vệ danh sách và phép đếm, tránh trộn dữ liệu ở cache hoặc tác vụ nền, đồng thời công bố ngoại lệ chia sẻ liên tổ chức một cách có kiểm soát.

## 1. Tenant là gì và ranh giới tenant nằm ở đâu?

**Tenant** là một phạm vi sở hữu, quản lý hoặc cô lập dữ liệu do sản phẩm định nghĩa. Trong ứng dụng SaaS phục vụ doanh nghiệp, một tenant thường tương ứng với một tổ chức khách hàng. Tuy nhiên, **tenant không luôn đồng nghĩa với một công ty pháp lý**: một doanh nghiệp có thể có nhiều tenant cho các đơn vị độc lập; hoặc một tenant có nhiều workspace, dự án và phòng ban.

Ví dụ, nền tảng quản lý đơn hàng có:

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Tenant / organization** | org_sun, org_moon | Ranh giới cô lập dữ liệu cấp tổ chức |
| **User** | user_17 | Danh tính con người đăng nhập |
| **Service account** | svc_accounting | Danh tính ứng dụng tích hợp |
| **Membership** | user_17 thuộc org_sun với vai trò viewer | Quan hệ cho phép chủ thể thao tác trong tổ chức |
| **Resource** | ord_901 thuộc org_sun | Dữ liệu có chủ thể sở hữu hoặc phạm vi truy cập |
| **Permission** | orders:read, orders:write | Hành động được phép thực hiện trong phạm vi nhất định |

Một người dùng có thể là thành viên của nhiều tổ chức. Điều đó **không làm dữ liệu các tổ chức trở thành một tập chung**; mỗi request cần xác định ngữ cảnh tổ chức và kiểm tra quyền tương ứng. Tương tự, một service account có thể làm việc thay nhiều khách hàng nhưng cần cơ chế ủy quyền hoặc ánh xạ rõ ràng cho từng tenant.

### 1.1. Phân biệt ba câu hỏi bảo mật

1. **Authentication:** Ai đang gọi API? Token, session hoặc credential có hợp lệ không?
2. **Authorization:** Chủ thể đó có được thực hiện hành động này trên tài nguyên cụ thể không?
3. **Tenant isolation:** Hành động đó có đi qua ranh giới tổ chức mà chủ thể không được phép vượt qua không?

Một bearer token hợp lệ chỉ hỗ trợ xác thực và mang thông tin về quyền theo hợp đồng. **Token hợp lệ không tự chứng minh quyền trên mọi tenant**. Scope như **orders:read** có thể cho phép thao tác *đọc đơn hàng*, nhưng cần kết hợp với tư cách thành viên, tenant được ủy quyền và quyền trên từng tài nguyên.

### 1.2. Quy tắc bất biến

> Mọi thao tác đọc, tạo, sửa, xóa, tìm kiếm, đếm, xuất dữ liệu hoặc phát sự kiện chỉ được tác động đến tài nguyên thuộc tenant mà người gọi có quyền truy cập, trừ khi có một cơ chế chia sẻ liên tenant được định nghĩa tường minh.

Quy tắc này áp dụng cả khi tài nguyên được truy cập gián tiếp qua quan hệ, file đính kèm, cache, task nền hay webhook; không chỉ ở endpoint GET theo ID.

## 2. Luồng kiểm tra ranh giới tenant ở mỗi request

Giả sử API hỗ trợ URI:

~~~http
GET /v1/organizations/org_sun/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Trong URI trên, **org_sun là tenant được yêu cầu**, không phải bằng chứng người gọi có quyền với org_sun. Server cần lấy danh tính đáng tin từ cơ chế xác thực, kiểm tra người gọi có quyền hoạt động trong tenant đó, rồi mới quyết định được phép đọc ord_901 hay không.

~~~mermaid
flowchart TD
    A[Request tới API kèm token và tenant được chọn] --> B{Xác thực token hợp lệ?}
    B -->|Không| X[401 theo hợp đồng xác thực]
    B -->|Có| C[Định danh chủ thể và ngữ cảnh tổ chức]
    C --> D{Được phép hoạt động trong tenant?}
    D -->|Không| Y[Từ chối theo chính sách công bố]
    D -->|Có| E{Có quyền với hành động và tài nguyên?}
    E -->|Không| Y
    E -->|Có| F[Truy vấn dữ liệu theo ranh giới tenant]
    F --> G[Kiểm tra phạm vi trường và quan hệ liên quan]
    G --> H[Trả đúng dữ liệu được phép]
~~~

**Cần kiểm tra tại server ở mỗi yêu cầu**, kể cả khi giao diện đã ẩn menu của tổ chức không được phép. Người gọi có thể tự thay đường dẫn, header, body hoặc ID bằng script mà không đi qua giao diện.

### 2.1. Tenant ID trong path, header hay token?

Có nhiều cách biểu diễn tenant được chọn:

| Vị trí | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Path** | /organizations/org_sun/orders | Chọn tài nguyên trong phạm vi tổ chức |
| **Header riêng** | X-Organization-Id: org_sun | Cung cấp ngữ cảnh yêu cầu theo hợp đồng ứng dụng |
| **Token claim** | tenant_id = org_sun | Khẳng định do bên phát hành token đưa ra, sau khi token được xác minh |
| **Session/server-side context** | Tổ chức đang được chọn trong session | Ngữ cảnh do server quản lý, vẫn cần kiểm tra quyền khi sử dụng |

Mỗi cách có thể phù hợp với kiến trúc khác nhau. Tuy nhiên:

- **Path, header và body là đầu vào do client kiểm soát**, phải được xác thực và kiểm tra quyền; không thể tin chỉ vì caller gửi đúng tên header.
- **Claim trong token chỉ đáng tin sau khi kiểm tra token** đúng issuer, audience, thời hạn và các điều kiện liên quan. Claim đó có thể cũ khi tư cách thành viên hoặc quyền đã thay đổi; chính sách cần quy định độ trễ thu hồi quyền.
- Nếu token chỉ cho phép một tenant nhưng request chọn tenant khác, server phải từ chối theo hợp đồng. Không được âm thầm áp dụng tenant từ request để mở rộng quyền.
- Nếu người dùng thuộc nhiều tenant, việc “chuyển tổ chức” là **lựa chọn ngữ cảnh làm việc**, không phải cấp thêm quyền mới.

Các dịch vụ nội bộ nhận header chứa tenant từ gateway chỉ nên tin header đó khi **nguồn gửi được xác thực, header từ client bên ngoài đã được loại bỏ và ranh giới tin cậy được xác lập**. Một header tên đẹp không tạo thành cơ chế bảo mật.

### 2.2. Bảng quyền minh họa

| Chủ thể | Tenant | Vai trò | Quyền ví dụ |
| --- | --- | --- | --- |
| user_17 | org_sun | viewer | Đọc đơn hàng mà vai trò cho phép |
| user_17 | org_moon | Không có membership | Không đọc dữ liệu tenant |
| svc_accounting | org_sun | integration_reader | Đọc tập đơn hàng được ủy quyền |
| user_23 | org_moon | admin | Quản lý tài nguyên trong org_moon |

Người quản trị org_moon **không mặc nhiên** là người quản trị org_sun. Nếu sản phẩm hỗ trợ quản trị toàn nền tảng, quyền đó cần là một chính sách và danh tính riêng, có phạm vi và kiểm toán rõ ràng.

## 3. Truy cập theo ID: phòng lỗi vượt quyền tài nguyên

Một lỗ hổng điển hình là **Broken Object Level Authorization (BOLA)**, đôi khi được gọi là **IDOR** trong bối cảnh tham chiếu đối tượng. Ví dụ server xử lý:

~~~http
GET /v1/organizations/org_sun/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
~~~

nhưng truy vấn dữ liệu chỉ dựa trên ID:

~~~sql
-- Sai: không ràng buộc tenant và phạm vi được phép.
SELECT id, tenant_id, total_amount
FROM orders
WHERE id = :order_id;
~~~

Nếu một bản ghi cùng ID hoặc ID được đoán thuộc org_moon, server có thể trả dữ liệu sai tenant.

Mô hình an toàn hơn là xác định tenant đã được **ủy quyền** rồi đặt ràng buộc đó vào truy vấn:

~~~sql
SELECT id, tenant_id, total_amount
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id;
~~~

Các tham số phải được truyền bằng cơ chế tham số hóa SQL; **authorized_tenant_id phải đến từ ngữ cảnh đã được kiểm tra quyền**, không đơn giản sao chép giá trị user nhập vào query. Sau đó server vẫn phải kiểm tra quyền thao tác trên tài nguyên nếu vai trò, dự án hoặc trạng thái của đơn hàng có hạn chế thêm.

**Dùng UUID ngẫu nhiên không thay thế kiểm tra quyền.** ID khó đoán làm việc tìm ID khó hơn nhưng một ID có thể bị lộ trong log, email, liên kết hoặc dữ liệu chia sẻ. Server phải từ chối truy cập ngoài quyền ngay cả khi caller biết ID chính xác.

### 3.1. Tránh lộ sự tồn tại qua mã lỗi

API có thể trả **403 Forbidden** khi chủ thể đã xác thực nhưng không được phép, hoặc **404 Not Found** khi chính sách muốn không tiết lộ tài nguyên có tồn tại. Đây là quyết định thiết kế cần nhất quán.

Ví dụ chính sách **không công bố tài nguyên ngoài quyền**:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404
}
~~~

Server không nên trả thông tin như tên tổ chức sở hữu thực, email người tạo hay “đơn hàng này thuộc org_moon” trong body lỗi. **401 Unauthorized** vẫn có vai trò riêng khi yêu cầu chưa được xác thực hợp lệ; không nên dùng mọi HTTP status thay thế lẫn nhau không có chính sách.

## 4. Bảo vệ danh sách, tìm kiếm và metadata

Để cách ly dữ liệu đúng, lọc tenant phải áp dụng **trước** phân trang và các phép tính tổng hợp liên quan tới kết quả. Truy vấn một đơn hàng theo ID an toàn nhưng endpoint danh sách bị thiếu tenant filter vẫn có thể làm lộ hàng nghìn bản ghi.

Ví dụ:

~~~http
GET /v1/organizations/org_sun/orders?status=paid&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Response minh họa:

~~~json
{
  "data": [
    {"id": "ord_901", "tenant_id": "org_sun", "status": "paid"},
    {"id": "ord_902", "tenant_id": "org_sun", "status": "paid"}
  ],
  "meta": {
    "returned_count": 2,
    "pagination": {
      "has_more": true,
      "next_cursor": "cursor_sun_02"
    },
    "count": {
      "value": 142,
      "kind": "exact"
    }
  }
}
~~~

Ở đây **142** là tổng đơn hàng thỏa bộ lọc và quyền của người gọi trong org_sun theo hợp đồng; không phải tổng mọi đơn hàng trên hệ thống. Việc có công bố chính xác tổng hay không là lựa chọn hiệu năng và quyền riêng tư; **đối tượng được đếm phải cùng phạm vi được phép**.

Các điểm cần xét với tập hợp:

- **Danh sách:** chỉ trả tài nguyên thuộc tenant và trong quyền của caller.
- **Filter/search:** bộ lọc người dùng cung cấp không được làm mất điều kiện tenant, dù có toán tử OR phức tạp.
- **Sort và pagination:** sắp xếp, cursor và offset phải áp dụng trên tập đã giới hạn tenant/quyền.
- **Count, facets, aggregate:** số lượng, nhóm trạng thái và các thống kê nhỏ cũng có thể tiết lộ dữ liệu tổ chức khác.
- **Autocomplete và lookup:** gợi ý tên khách hàng/sản phẩm phải giữ ranh giới tương tự endpoint chi tiết.
- **Batch API:** mỗi ID trong yêu cầu nhiều ID phải được kiểm tra; một phần tử ngoài tenant không được vô tình lọt vào tập kết quả.

### 4.1. Lưu ý với cursor và phân trang

Cursor là token điều hướng, **không phải quyền truy cập**. Server vẫn phải xác thực, kiểm tra quyền và tenant khi client dùng cursor ở trang sau. Nếu cursor mang trạng thái như bộ lọc, thứ tự hay tenant, cần có cơ chế bảo vệ tính toàn vẹn hoặc lưu trạng thái phía server theo chính sách; không nên cho phép client sửa token để đọc tenant khác.

Nếu người gọi đổi từ org_sun sang org_moon, cursor cũ của org_sun **không được dùng để tiếp tục đọc dữ liệu của org_moon**. Một cơ chế an toàn có thể ràng buộc cursor với tenant, bộ lọc, thứ tự và ngữ cảnh quyền; thay đổi các yếu tố đó khiến cursor không còn hợp lệ.

### 4.2. Truy vấn JOIN có thể làm rò rỉ qua quan hệ

Giả sử đơn hàng có customer_id. Điều kiện orders.tenant_id = :tenant_id vẫn chưa đủ nếu phép JOIN lấy khách hàng chỉ bằng customer_id và ID không duy nhất toàn cục:

~~~sql
-- Nguy hiểm khi customer_id không duy nhất toàn hệ thống.
SELECT o.id, c.email
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
WHERE o.tenant_id = :authorized_tenant_id;
~~~

Thay bằng JOIN có cùng ranh giới:

~~~sql
SELECT o.id, c.email
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE o.tenant_id = :authorized_tenant_id;
~~~

Ngay cả khi ID toàn cục là duy nhất, **JOIN theo tenant** vẫn diễn đạt rõ ý nghĩa dữ liệu và hỗ trợ giữ bất biến khi hệ thống phát triển. Nếu có dữ liệu dùng chung toàn nền tảng, cần mô hình hóa rõ bảng nào là dữ liệu chung và quan hệ nào được phép nối tới đó.

## 5. Tách biệt tenant ở mô hình dữ liệu và database

Tenant isolation không chỉ là “thêm cột tenant_id”. Cần tổ chức khóa, quan hệ, truy vấn và quyền truy cập của ứng dụng sao cho sai sót ở một lớp khó dẫn tới đọc/ghi chéo tổ chức.

### 5.1. Các mô hình lưu trữ thông dụng

| Mô hình | Lợi ích | Trách nhiệm cần chú ý |
| --- | --- | --- |
| **Shared database, shared schema** với tenant_id | Dễ vận hành và dùng chung hạ tầng | Mọi truy vấn, relation, index, policy, cache phải cô lập tenant đúng |
| **Shared database, schema riêng theo tenant** | Phân tách cấu trúc dữ liệu nhất định | Kiểm soát search path, quyền schema, migration và luồng truy cập chéo |
| **Database riêng cho tenant** | Ranh giới vận hành và quyền database có thể rõ hơn | Routing kết nối, cấu hình, backup, migration, quyền vận hành và chi phí |
| **Hạ tầng riêng theo tenant** | Mức cô lập cao ở nhiều lớp khi có yêu cầu | Độ phức tạp triển khai, giám sát, nâng cấp và quản trị tăng |

Không mô hình nào tự bảo đảm quyền trên tài nguyên. Ví dụ một API điều hướng nhầm connection sang database tenant khác vẫn có thể gây lộ dữ liệu, dù database được tách. Khi chọn mô hình, cân nhắc yêu cầu riêng tư, quy mô tenant, khả năng vận hành, ngân sách và mức độ cô lập mà tổ chức cần.

### 5.2. Khóa và ràng buộc quan hệ nên mang ngữ cảnh tenant

Ví dụ thiết kế cơ sở dữ liệu quan hệ (cú pháp minh họa theo PostgreSQL):

~~~sql
CREATE TABLE customers (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  display_name TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE orders (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  customer_id TEXT NOT NULL,
  total_amount BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id)
    REFERENCES customers (tenant_id, id)
);
~~~

Khóa chính **(tenant_id, id)** cho phép hai tenant có cùng ID cục bộ mà không xung đột. Khóa ngoại tổng hợp **(tenant_id, customer_id)** ngăn một đơn hàng thuộc org_sun tham chiếu khách hàng thuộc org_moon trong mô hình này. Nếu dùng ID duy nhất toàn cục, vẫn cần các ràng buộc quan hệ và phân quyền phù hợp; tính duy nhất không thay thế quyền sở hữu.

Các ràng buộc này không tự giải quyết mọi nghiệp vụ: một tổ chức có thể có workspace, chi nhánh hoặc dự án với quyền nhỏ hơn tenant. Cần kiểm tra thêm các phạm vi đó khi hợp đồng yêu cầu.

### 5.3. Row-Level Security như một lớp bảo vệ bổ sung

Một số database hỗ trợ **Row-Level Security (RLS)** để ràng buộc thao tác trên các dòng dữ liệu. Ví dụ PostgreSQL:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_by_tenant
ON orders
FOR ALL
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Trong ví dụ, ứng dụng phải thiết lập **app.tenant_id từ ngữ cảnh đã được xác thực và kiểm tra quyền** trước khi truy vấn, với vòng đời kết nối/transaction được quản lý đúng. Nếu không có thiết lập, so sánh với giá trị NULL sẽ không cho phép dòng nào thỏa điều kiện; lỗi thiết lập ngữ cảnh cần được xử lý rõ ràng.

**RLS là phòng tuyến bổ sung, không phải toàn bộ hệ thống phân quyền.** Cần chú ý:

- Vai trò database được dùng bởi ứng dụng không có quyền **BYPASSRLS**; superuser và các vai trò đặc biệt có thể vượt RLS theo cơ chế của PostgreSQL.
- Quyền của chủ sở hữu bảng và tùy chọn **FORCE ROW LEVEL SECURITY** phải được hiểu và cấu hình đúng; migration, background job và tài khoản quản trị cần chính sách riêng.
- Không để client tùy ý chọn app.tenant_id rồi được xem là đáng tin. Việc xác thực/ủy quyền ngữ cảnh phải diễn ra trước khi dùng RLS.
- Với connection pool, cần thiết lập lại ngữ cảnh đúng **mỗi transaction/request** để tránh rò rỉ tenant trước đó trên kết nối tái sử dụng.
- Bảng dữ liệu liên quan và các đường truy cập ngoài database (cache, search, object storage, export) vẫn cần kiểm soát riêng.

Với thao tác ghi, **USING** giới hạn dòng có thể được nhìn thấy/cập nhật/xóa theo policy, còn **WITH CHECK** giới hạn dòng mới hoặc trạng thái sau cập nhật được phép ghi. Không nên chỉ kiểm tra tenant_id ở API rồi cho phép payload tùy ý đổi tenant_id của bản ghi.

## 6. Những đường đi gián tiếp dễ phá vỡ ranh giới tenant

Một API có thể bảo vệ endpoint chi tiết nhưng vẫn làm lộ dữ liệu qua tầng khác. Hãy xem **toàn bộ đường đi của dữ liệu** từ lúc đọc đến khi gửi đi.

| Thành phần | Rủi ro điển hình | Cách bảo vệ cần công bố/kiểm tra |
| --- | --- | --- |
| **Application cache** | Key chỉ là order:ord_901, tenant khác nhận nhầm dữ liệu đã cache | Key và phạm vi cache chứa tenant, quyền hoặc ngữ cảnh dữ liệu liên quan |
| **CDN / HTTP cache** | Response có dữ liệu riêng bị dùng chung không đúng | Cấu hình Cache-Control/Vary và phân vùng theo xác thực một cách có kiểm chứng |
| **Search index** | Index chung không lọc tenant trước khi trả kết quả/facets | Ràng buộc tenant trong truy vấn tìm kiếm và kiểm soát chỉ mục |
| **Object storage** | Đường dẫn file đoán được hoặc signed URL phát sai quyền | Kiểm tra quyền trước khi ký; policy, thời hạn, phạm vi tải phù hợp |
| **Export/report** | Worker xuất dữ liệu toàn công ty hoặc ghép file nhầm tenant | Tenant/identity context gắn với job, kiểm tra dữ liệu khi tạo và nhận file |
| **Background jobs** | Job dùng kết nối/context từ request trước | Mỗi job có tenant context đã được kiểm tra và môi trường cô lập |
| **Message queue/events** | Consumer không xác minh tenant, route sai sang đích | Metadata tenant đáng tin, kiểm soát subscriber và quyền của consumer |
| **Webhook** | Gửi sự kiện tổ chức A tới URL cấu hình của B | Đăng ký endpoint theo tenant, xác minh điểm nhận, ký payload và audit |
| **Logs/traces/metrics** | Log chứa thông tin tenant khác, được cấp quyền đọc quá rộng | Giảm dữ liệu nhạy cảm, phân quyền công cụ quan sát và chính sách lưu |
| **Backup/restore** | Phục hồi hoặc sao chép dữ liệu nhầm tenant | Quy trình xuất/nhập, xác minh tenant và kiểm soát quyền vận hành |

### 6.1. Cache key cần phản ánh phạm vi dữ liệu

Ví dụ cache sai:

~~~text
order:ord_901 -> dữ liệu đơn hàng của org_sun
~~~

Nếu tenant org_moon cũng có ID cục bộ ord_901, một cache dùng riêng ID có thể trả sai dữ liệu dù query database đã có tenant filter. Một khóa an toàn hơn về mặt cô lập cơ bản:

~~~text
order:org_sun:ord_901
order:org_moon:ord_901
~~~

Tuy nhiên, **tenant_id chưa chắc đủ** nếu trong cùng tenant người gọi khác nhau được xem các trường khác nhau. Cần cân nhắc key theo quyền, lưu **bản dữ liệu trung tính** rồi áp dụng kiểm tra quyền và che trường trước khi trả, hoặc tách cache theo cấp truy cập. Cơ chế vô hiệu hóa cache phải giữ cùng các ranh giới đó.

### 6.2. File, export và signed URL

Một hóa đơn PDF thuộc org_sun có thể được lưu trong object storage. Endpoint cấp đường dẫn tải cần kiểm tra **người gọi được xem hóa đơn đó không** trước khi tạo signed URL. Signed URL thường hoạt động như một capability tạm thời: **ai có URL còn hiệu lực có thể sử dụng quyền được URL trao**, tùy cơ chế lưu trữ.

Vì thế, cần giới hạn thời hạn, tài nguyên, thao tác và cách chia sẻ URL. Không đưa signed URL sống lâu vào log hoặc gửi nhầm cho tenant khác. Nếu đã cấp URL mà sau đó quyền bị thu hồi, phải hiểu rõ khả năng vô hiệu hóa tức thời của cơ chế lưu trữ; thời hạn URL và policy truy cập cần phù hợp yêu cầu.

### 6.3. Background job không có người dùng đang đăng nhập mặc định

Một job xuất báo cáo có thể chạy sau khi request HTTP kết thúc. Nó cần mang thông tin tenant, phạm vi công việc và chủ thể hoặc ủy quyền tương ứng. Ví dụ metadata công việc:

~~~json
{
  "job_id": "job_771",
  "tenant_id": "org_sun",
  "requested_by": "user_17",
  "operation": "export_orders",
  "filter": {
    "status": "paid"
  }
}
~~~

Đây là **ngữ cảnh điều phối nội bộ**, không phải quyền tự cấp do client gửi. Worker cần xác minh job được tạo bởi thành phần đáng tin, áp dụng chính sách quyền phù hợp tại thời điểm xử lý và xác định cách ứng xử nếu quyền người yêu cầu bị thu hồi trước khi job hoàn tất.

Đặc biệt, **Idempotency-Key** và khóa chống trùng của job nên được xác định theo **tenant và thao tác** phù hợp; không để request của tenant này chặn hoặc nhận lại kết quả tenant khác vì trùng khóa do client chọn.

## 7. Chia sẻ dữ liệu liên tổ chức là một ngoại lệ có hợp đồng

Trong thực tế, **cô lập tenant không có nghĩa tuyệt đối cấm mọi trao đổi liên tổ chức**. Nền tảng logistics có thể cho tổ chức bán hàng chia sẻ một đơn vận chuyển với đối tác giao nhận; hệ thống kế toán có thể được ủy quyền đọc một số hóa đơn khách hàng.

Nhưng chia sẻ phải là **quy tắc được công bố**, với đối tượng, phạm vi và quyền rõ ràng:

| Thành phần chia sẻ | Câu hỏi cần trả lời |
| --- | --- |
| **Chủ sở hữu dữ liệu** | Tài nguyên thuộc tenant nào? |
| **Đối tượng được chia sẻ** | Tenant, service account hoặc user nào được nhận? |
| **Dữ liệu được chia sẻ** | Toàn tài nguyên hay chỉ một tập trường (projection)? |
| **Hành động được phép** | Chỉ đọc, ghi chú, cập nhật trạng thái hay tải file? |
| **Thời hạn và thu hồi** | Khi nào hết hiệu lực; có thể thu hồi thế nào? |
| **Chứng từ/audit** | Ai cấp quyền, ai sử dụng, thời điểm và mục đích? |

Ví dụ quy tắc: org_sun cho đối tác org_carrier **đọc một phần thông tin giao hàng của đơn ord_901**, nhưng không được xem giá bán, thông tin thanh toán hoặc mọi đơn hàng khác.

Một response được giới hạn cho đối tác có thể là:

~~~json
{
  "shipment_id": "shp_51",
  "reference": "ord_901",
  "recipient_name": "Người nhận A",
  "delivery_area": "Quận 1",
  "status": "ready_for_pickup"
}
~~~

Đây là **projection dành riêng cho mục đích giao hàng**, được kiểm soát và có chính sách bảo vệ dữ liệu người nhận. Không nên chỉ bỏ điều kiện tenant khỏi toàn bộ API đơn hàng để “cho phép chia sẻ” vì như vậy có thể mở rộng quyền đọc sang trường và tài nguyên không được cấp phép.

### 7.1. Phân biệt sở hữu với quyền truy cập được ủy quyền

Một tài nguyên vẫn **thuộc org_sun** khi org_carrier được phép đọc một phần theo thỏa thuận. Trường **tenant_id** mô tả **chủ sở hữu hoặc miền dữ liệu gốc**, còn quan hệ chia sẻ mô tả **grant** được áp dụng. Không nên đổi tenant_id của tài nguyên để mô phỏng việc chia sẻ, vì hành động đó có thể làm mất lịch sử, rối quy tắc kế toán hoặc chuyển quyền ngoài ý muốn.

Khi thu hồi quyền chia sẻ, hệ thống cần chặn truy cập mới và xử lý cache, signed URL, dữ liệu đã gửi cho đối tác theo chính sách. Thu hồi quyền truy cập API **không thể tự động xóa mọi bản sao mà đối tác đã tải**; hợp đồng tích hợp và chính sách lưu trữ cần tính đến rủi ro này.

### 7.2. Quyền hỗ trợ kỹ thuật hoặc quản trị toàn nền tảng

Đội hỗ trợ có thể cần truy cập dữ liệu tenant để xử lý sự cố. Quyền này nên được cấp theo cơ chế riêng: danh tính có trách nhiệm, phạm vi và thời gian tối thiểu, lý do truy cập, khả năng phê duyệt nếu cần và audit đủ rõ. Tránh dùng tài khoản quản trị chung không truy vết được người thực hiện.

Nếu có thao tác “impersonate user” hoặc “switch tenant” phục vụ hỗ trợ, phải phân biệt **chủ thể thực hiện thực tế** với **chủ thể được đại diện**, tránh biến log thành thông tin sai về ai đã đọc hay sửa dữ liệu.

## 8. Quyền riêng tư và vòng đời dữ liệu theo tenant

Cô lập tenant còn liên quan đến việc **chỉ thu thập và trả dữ liệu cần thiết**. Một user thuộc org_sun có quyền đọc đơn hàng không có nghĩa họ được nhìn thấy toàn bộ trường cá nhân khách hàng; quyền xem email, số điện thoại, địa chỉ hoặc dữ liệu thanh toán có thể có quy tắc riêng.

Một hợp đồng API cần xét:

- **Field-level authorization:** trường nào cần che hoặc bỏ khỏi response cho từng vai trò?
- **Tối thiểu hóa dữ liệu:** endpoint có cần mọi trường, hay projection đáp ứng đúng mục đích?
- **Lưu trữ và xóa:** khi tenant chấm dứt sử dụng, dữ liệu, file, cache, bản sao và backup xử lý theo chính sách nào?
- **Giới hạn phạm vi chia sẻ:** khi gửi dữ liệu tới webhook hoặc đối tác, bên nhận được phép dùng cho mục đích gì?
- **Kiểm toán:** ghi đủ dấu vết truy cập bất thường nhưng không ghi tràn lan payload nhạy cảm.
- **Sao chép hoặc chuyển dữ liệu:** nếu có yêu cầu về nơi lưu dữ liệu hoặc phạm vi xử lý, kiến trúc và hợp đồng phải phản ánh được.

Đặc biệt, **phép đếm cũng là dữ liệu**. Một API không trả danh sách nhân sự nhưng cho phép tenant A hỏi “tenant B có bao nhiêu nhân sự đang nghỉ việc?” vẫn có thể tiết lộ thông tin nhạy cảm qua số tổng.

## 9. Các trường hợp biên cần thiết kế rõ

| Tình huống | Ứng xử cần có |
| --- | --- |
| User thuộc hai tenant và chuyển tổ chức trong UI | Mọi request chọn tenant phải được kiểm tra quyền, cursor/cache cũ không bị dùng chéo |
| ID đơn hàng trùng giữa hai tenant | Truy vấn và khóa cache gắn tenant; không dựa riêng ID |
| User gửi tenant_id khác trong JSON body khi tạo đơn | Server xác định tenant đã ủy quyền, từ chối hoặc bỏ trường theo hợp đồng; không cho tự gán tenant trái phép |
| API PATCH cho phép sửa tenant_id | Không cho phép chuyển sở hữu bằng cập nhật tùy ý; cần quy trình riêng nếu nghiệp vụ có chuyển giao |
| User có scope orders:read nhưng không thuộc tenant đích | Từ chối; scope không thay membership |
| Danh sách lọc đúng tenant nhưng total_count tính toàn hệ thống | Sai phạm vi và có nguy cơ lộ metadata; dùng cùng bộ lọc và quyền |
| Tìm kiếm hoặc JOIN qua bảng liên quan | Cả tài nguyên chính lẫn quan hệ cần tuân thủ ranh giới |
| Query nhiều ID gồm cả ID ngoài tenant | Kiểm tra từng ID; quy định rõ lỗi tổng/riêng phần tử, không trả dữ liệu ngoài quyền |
| Cache trả đối tượng đã được quyền user khác mở rộng trường | Định nghĩa cache theo cấp quyền hoặc lọc trường trước khi trả |
| Background job chạy sau khi user bị rút quyền | Chính sách phải quy định có hủy/kiểm tra lại quyền trước khi thực hiện và giao kết quả |
| File đã ký URL tải còn hiệu lực sau khi quyền đổi | Giới hạn TTL, khả năng thu hồi và cơ chế phát hành URL |
| Tenant bị xóa, đóng hoặc tạm ngưng | Ngăn truy cập theo trạng thái tenant và thực hiện chính sách lưu/xóa/khôi phục |

### 9.1. Không chỉ kiểm tra tại thời điểm tạo tài nguyên

Một đơn hàng được tạo hợp lệ trong org_sun có thể được yêu cầu từ session chuyển sang org_moon sau đó. API phải xét **tenant hiện hành** mỗi khi đọc hoặc cập nhật. Quyền người dùng và tài nguyên có thể đổi sau khi tạo, nên quyết định phân quyền được cache quá lâu sẽ có nguy cơ lỗi thời.

### 9.2. Kiểm soát đồng thời và thay đổi quyền

Nếu quyền tenant bị thu hồi trong lúc một tác vụ chạy lâu, hệ thống cần chọn ranh giới kiểm tra hợp lý theo nghiệp vụ: lúc nhận yêu cầu, ngay trước khi truy xuất dữ liệu, trước khi giao file, hoặc nhiều thời điểm. Không có quy tắc chung cho mọi tác vụ; chính sách phải xác định thời hạn hiệu lực, khả năng hủy và trách nhiệm khi quyền thay đổi giữa chừng.

Tương tự, một yêu cầu cập nhật đang chạy phải bảo đảm điều kiện tenant và quyền được kiểm tra cùng với điều kiện cập nhật ở ranh giới nhất quán phù hợp. Không nên **kiểm tra ở một transaction, rồi cập nhật dòng bất kỳ theo ID ở transaction khác** mà không mang điều kiện tenant vào thao tác ghi.

## 10. Kiểm thử cô lập tenant theo các đường truy cập

Kiểm thử chỉ một request 403 hoặc 404 là chưa đủ. Cần chuẩn bị **ít nhất hai tenant** với dữ liệu và ID có thể trùng nhau, nhiều vai trò khác nhau và các đường truy cập gián tiếp.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| User org_sun đọc order org_sun có quyền | Thành công với đúng dữ liệu và các trường được phép |
| User org_sun truy cập ID order org_moon | Bị từ chối theo chính sách; không tiết lộ dữ liệu owner |
| User org_sun thử thay path/header/body thành org_moon | Không mở rộng quyền |
| Token hợp lệ nhưng không có membership tenant | Không truy cập được dù có scope thao tác |
| Danh sách/tìm kiếm với filter phức tạp | Không có bản ghi tenant khác |
| Count/facets/aggregate | Không tính dữ liệu ngoài tenant được phép |
| Cùng ID cục bộ ở hai tenant | Trả đúng tài nguyên từng tenant; cache không trộn |
| JOIN orders/customers | Không lấy trường khách hàng tenant khác |
| Tạo/sửa/xóa qua API | Không thể gán hoặc chuyển tenant_id trái phép |
| Batch request có ID hai tenant | Không trả dữ liệu ngoài quyền trong bất kỳ phần tử nào |
| Cursor cũ dùng sau khi chuyển tenant | Bị từ chối hoặc vô hiệu hóa theo hợp đồng |
| Export/report/download | File và link chỉ được phát cho tenant/role hợp lệ |
| Event/webhook | Dữ liệu tenant A không gửi tới subscription tenant B |
| Job chạy qua pooled connection | Không kế thừa ngữ cảnh tenant job trước |
| User bị thu hồi membership | Request mới và job đang chờ tuân theo chính sách quyền cập nhật |
| Quyền xem trường khác nhau trong cùng tenant | Response không chứa trường vai trò không được xem |

### 10.1. Kiểm thử không chỉ nhìn HTTP status

Một bài kiểm thử tốt còn xác minh:

1. **Dữ liệu response** không chứa ID, trường, số tổng hoặc tên tenant khác.
2. **Database state** không bị tạo/sửa/xóa nhầm ở tenant khác.
3. **Cache và export** không chứa dữ liệu từ quyền khác.
4. **Audit, event, webhook** phản ánh đúng tenant và chủ thể, không phát lộ nội dung trái phép.
5. **Quyền thu hồi** được áp dụng trong thời hạn hệ thống cam kết.

Với hệ thống đa tầng, nên kiểm tra các đường API trực tiếp, worker, hàng đợi, truy vấn tìm kiếm, chức năng admin và các integration endpoint riêng. Một tầng bảo vệ có thể đúng trong ứng dụng chính nhưng vắng mặt trong tác vụ nền.

## 11. Quy trình thiết kế tenant isolation cho endpoint mới

Khi đề xuất endpoint **GET /v1/organizations/{organizationId}/invoices**, nhóm thiết kế có thể rà soát:

1. **Xác định tenant owner:** hóa đơn thuộc tổ chức nào? Có quan hệ với order/customer thuộc tenant nào?
2. **Xác định người gọi:** user, service account hay đối tác được ủy quyền; scope và membership tương ứng?
3. **Chọn ngữ cảnh tenant đáng tin:** lấy từ claim/session/quy trình đã xác minh và đối chiếu với tenant client chọn.
4. **Định nghĩa policy ở cấp tài nguyên và trường:** ai được xem danh sách, chi tiết, tổng số, dữ liệu cá nhân hoặc file?
5. **Bảo vệ truy vấn:** lọc tenant đúng, JOIN và khóa quan hệ đúng; bổ sung policy database nếu phù hợp.
6. **Bảo vệ mọi bản sao:** cache, search, count, export, file, event và background job gắn đúng ngữ cảnh.
7. **Định nghĩa chia sẻ hợp lệ:** nếu có đối tác, cho quyền minh bạch qua projection/grant riêng.
8. **Công bố lỗi và đặc tính bảo mật:** 401/403/404, khả năng đổi tenant, hành vi cursor, giới hạn dữ liệu và cách thu hồi quyền.
9. **Thử chéo tenant và thử tác vụ gián tiếp** bằng test case tiêu cực bên cạnh happy path.

### Tình huống vận dụng

Một nền tảng SaaS cung cấp **đơn hàng, khách hàng và hóa đơn** cho org_sun và org_moon. Cả hai tổ chức có thể tạo đơn hàng với ID cục bộ ord_100. Ứng dụng báo cáo dùng endpoint danh sách và background worker để xuất file CSV. Đội phát triển phát hiện ba hiện tượng:

- Khi đổi tổ chức trong UI, đôi khi bản ghi có cùng ID hiển thị tên khách hàng tổ chức trước.
- API danh sách chỉ trả đơn hàng đúng tenant, nhưng trường **total_count** lại lớn hơn số dữ liệu tenant được xem.
- Worker tạo file xuất bằng query theo **status**, không có điều kiện tenant vì tin rằng job chỉ đến từ user đã đăng nhập.

Hãy xác định **đường rò rỉ** từng hiện tượng, đề xuất cách sửa từ API đến query/cache/job và thiết kế tối thiểu năm ca kiểm thử chống tái diễn. Nếu một đối tác giao nhận được phép đọc một số thông tin giao hàng của org_sun, hãy mô tả cách cấp quyền mà không mở quyền đọc toàn bộ đơn hàng hoặc hóa đơn.

**Hướng giải tham khảo:** Cache cần key và phạm vi quyền phù hợp; phép đếm dùng cùng điều kiện tenant/filter/phân quyền như danh sách; worker phải nhận tenant context đã được ủy quyền và tiếp tục lọc ở tầng dữ liệu. Kiểm thử cần bao phủ ID trùng, chuyển tenant, count, export, quyền bị thu hồi và dữ liệu quan hệ. Việc chia sẻ với đối tác nên qua grant hoặc endpoint/projection riêng chỉ trả trường cần thiết cho mục đích vận chuyển.

**Điểm cần ghi nhớ:** Tách biệt tenant là **bất biến xuyên toàn bộ vòng đời dữ liệu**. Token và role hợp lệ là điều kiện cần nhưng chưa đủ; mỗi tài nguyên, truy vấn, số tổng, cache, file và tác vụ bất đồng bộ phải giữ ranh giới tổ chức. Cơ chế chia sẻ liên tổ chức chỉ được mở khi có quyền, phạm vi và hợp đồng minh bạch.
