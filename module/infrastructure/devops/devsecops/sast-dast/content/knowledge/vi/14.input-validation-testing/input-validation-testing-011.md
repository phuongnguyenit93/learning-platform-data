# Giới hạn của quét injection khi thiếu dữ liệu hoặc ngữ cảnh hợp lệ

Một lượt DAST trả về **“0 injection alerts”** không tự chứng minh ứng dụng không có injection. Nếu scanner gửi request thiếu trường bắt buộc, dùng ID tài nguyên không tồn tại, chưa đăng nhập, sai vai trò, sai `Content-Type` hoặc sai trạng thái nghiệp vụ, ứng dụng có thể trả `400`, `401`, `403`, `404` hoặc `422` **trước khi dữ liệu được đưa tới truy vấn SQL, template HTML, trình thông dịch lệnh hoặc sink nhạy cảm khác**. Công cụ đã gửi request nhưng nhánh mã cần kiểm tra có thể chưa từng chạy.

Ngược lại, có phản hồi `200 OK` cũng chưa đủ: scanner có thể nhận trang đăng nhập sau redirect, HTML của SPA shell, kết quả từ cache hoặc phản hồi mock. Muốn kết luận từ phép thử injection, cần biết **request đã vượt qua những cổng xử lý hợp lệ, đã đến đúng thành phần và thực sự kích hoạt ngữ cảnh input đang được đánh giá**.

Bài thuộc chương **Kiểm thử đầu vào** của module **DEVSECOPS_SAST_DAST**. Chúng ta sẽ xây dựng dữ liệu giả hợp lệ, phân tích giới hạn của việc quét injection bằng **OWASP ZAP**, đọc bằng chứng mã nguồn từ **Semgrep/CodeQL**, xử lý cảnh báo sai và thiếu bao phủ, rồi đưa điều kiện kiểm soát vào **CI/CD**. Các ví dụ chỉ dành cho lab/staging đã được cấp quyền; không dùng chúng để né tránh biện pháp bảo vệ hoặc kiểm thử những hệ thống ngoài phạm vi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **request được gửi**, **request hợp lệ**, **route thực thi**, **sink đã được chạm tới** và **injection được xác nhận**.
2. Giải thích ảnh hưởng của authentication, authorization, schema, content type, CSRF, ID tài nguyên, quan hệ dữ liệu, feature flag và workflow state đến độ bao phủ của DAST.
3. Nhận diện dấu hiệu quét sai ngữ cảnh qua `302→200 login`, `400/401/403/404/409/422/429`, response schema, log và telemetry được phép.
4. Chuẩn bị **fixture hợp lệ tối thiểu** và cặp phép thử đối chứng trước khi gửi biến thể input injection.
5. Chọn ngữ cảnh đánh giá cho **SQL, HTML/JavaScript, command, path, template expression** và các sink khác.
6. Phân biệt **false positive**, **false negative**, **not tested**, **not reachable trong điều kiện thử** và **analysis incomplete**.
7. Kết hợp ZAP với Semgrep/CodeQL, ghi bằng chứng và thiết kế quality gate hợp lý trong CI/CD.

## 2. Vì sao scanner không phát hiện dù mã có điểm yếu?

Một đường xử lý HTTP thường có nhiều cổng trước khi đến điểm thực thi:

```mermaid
flowchart TD
    A[ZAP gửi HTTP request] --> B{Đúng host, method, media type?}
    B -->|Không| X1[404/405/415 hoặc routing chặn]
    B -->|Có| C{Phiên / role / tenant hợp lệ?}
    C -->|Không| X2[302 login, 401, 403]
    C -->|Có| D{Parse và schema validation đạt?}
    D -->|Không| X3[400/422]
    D -->|Có| E{Dữ liệu, trạng thái và nghiệp vụ cho phép?}
    E -->|Không| X4[404/409/422 hoặc lỗi nghiệp vụ]
    E -->|Có| F[Controller / service xử lý]
    F --> G{Dữ liệu đã tới sink cần thử?}
    G -->|Không| X5[Nhánh khác, cache, mock, early return]
    G -->|Có| H[SQL / HTML / command / file / interpreter]
    H --> I[Quan sát output, hành vi và kiểm soát tại sink]
```

**Chỉ khi request đã đi tới nhánh H mới có cơ sở kiểm tra hành vi của sink ấy.** Đến được H cũng chưa chứng minh có lỗ hổng: sink có thể dùng SQL binding, HTML escaping, DOM text API, lệnh không qua shell hoặc biện pháp an toàn khác.

### 2.1. Ba câu hỏi không thể gộp

| Câu hỏi | Bằng chứng cần có | Không được suy ra |
| --- | --- | --- |
| Scanner đã **gửi** biến thể input chưa? | ZAP History/request record và test ID | Backend chắc chắn đã xử lý nó |
| Ứng dụng **chấp nhận và thực thi đúng nhánh** chưa? | Response schema, fixture, identity, trace nếu được phép | Sink đã bị khai thác |
| **Sink bảo mật** có an toàn không? | Phân tích code/API, data flow, test đối chứng và hành vi runtime | Một status 200 hay 400 tự nó là đủ |

**“Không thấy injection” có thể phản ánh một biện pháp có hiệu lực, hoặc chỉ phản ánh lỗ hổng trong chính kế hoạch kiểm thử.** Muốn phân biệt phải ghi nhận ngữ cảnh.

### 2.2. Hai tình huống trái ngược

**Tình huống A — Biện pháp có hiệu lực:** request hợp lệ tới controller/service; driver nhận SQL cố định với placeholder và dữ liệu được bind như giá trị. Bằng chứng mã và kiểm thử có thể bác bỏ giả thuyết **nối dữ liệu thành SQL text ở vị trí đó**.

**Tình huống B — Thiếu điều kiện:** scanner dùng `reportId` không tồn tại nên service trả 404 trước khi xây SQL. Không xuất hiện lỗi injection **không kiểm tra được** mức an toàn của SQL trong nhánh phía sau. Kết luận đúng là **sink not reached / coverage incomplete**, không phải “SQL injection đã được loại trừ”.

## 3. Các lớp đầu vào phải vượt qua trước khi kiểm thử injection

### 3.1. Định tuyến, phương thức và kiểu nội dung

Một API có thể chỉ xử lý `POST /api/reports/preview` với `application/json`. Nếu scanner thử `GET`, gửi form-urlencoded thay JSON hoặc gửi JSON lỗi cú pháp, framework có thể từ chối trước khi chạy business logic.

| Sai khác | Response có thể gặp | Điều cần xác minh |
| --- | --- | --- |
| Sai path/host | `404` hoặc phản hồi gateway | URL, version API, context và hostname |
| Sai HTTP method | `405 Method Not Allowed` | Mapping route, method được phép |
| Sai `Content-Type` | `415 Unsupported Media Type` | JSON, form, multipart hay GraphQL đúng hợp đồng |
| Body không parse được | `400 Bad Request` | JSON hợp lệ, encoding, giới hạn kích thước |
| Thiếu header theo contract | `400`/`406` hoặc xử lý khác | `Accept`, API version hoặc header nghiệp vụ |
| Dữ liệu sai vị trí | Không được bind tới field muốn thử | Phân biệt path/query/body/nested field |

**Không tùy tiện thay method hoặc thêm header cho đến khi “được 200”.** Cần xem hợp đồng API và luồng UI/test được phép, rồi kiểm tra đúng hành vi ứng dụng.

### 3.2. Authentication và session

Nếu request cần session nhưng scanner không có cookie/token phù hợp:

```text
POST /api/reports/preview
  → 302 /login → 200 HTML login
  hoặc → 401 JSON {"error":"UNAUTHENTICATED"}
```

Trong cả hai trường hợp, request chưa tới nhánh tạo báo cáo. Scanner exit code 0 chỉ cho biết tiến trình hoàn tất; **không được coi là quét injection thành công ở API bảo vệ**.

Để kiểm tra phiên, dùng canary được server bảo vệ (ví dụ `GET /api/me` trả đúng test subject/role/tenant), cùng request đọc dữ liệu giả từ endpoint mục tiêu. Một lời chào trong UI hoặc sự xuất hiện cookie ở DevTools không tự chứng minh backend đã chấp nhận phiên.

### 3.3. Authorization và ranh giới tenant

Người dùng A có thể được đọc báo cáo A nhưng không được xem báo cáo B. Nếu scanner dùng session A với ID B và nhận 403, đây có thể là **kiểm soát quyền hoạt động đúng**; tuy nhiên **chưa thử được injection ở nhánh chỉ chạy khi có quyền**.

Không dùng tài khoản admin hoặc vô hiệu hóa authorization để ép request đi sâu, trừ khi có thiết kế test và phê duyệt riêng. Nên tạo **fixture do chính tài khoản test được phép thao tác**, và chạy test phân quyền A/B độc lập với mục tiêu injection.

### 3.4. Schema, kiểu dữ liệu và business validation

Schema có thể ràng buộc số nguyên dương, enum, chiều dài, ngày, object lồng nhau, quan hệ giữa các trường hoặc giá trị từ allowlist. Nếu scanner thay chuỗi `filter.keyword` thành một object tùy ý hoặc bỏ `reportId`, parser/validator có thể từ chối trước service.

Phải phân biệt:

- **Kiểu/hình dạng**: JSON parse, string, integer, array;
- **Miền nghiệp vụ**: enum, khoảng số, độ dài, ID;
- **Quan hệ dữ liệu**: bản ghi có thật, đúng tenant, đúng owner;
- **Trạng thái workflow**: report active, đơn chưa đóng, job đã chuẩn bị;
- **Bảo vệ tại sink**: SQL parameterization, output encoding, API tránh shell, kiểm soát filesystem.

Một request vượt qua validation vẫn chứa **dữ liệu không tin cậy đối với sink**. Ngược lại, request bị schema từ chối là bằng chứng về nhánh validation đó, **không phải bằng chứng an toàn của mọi sink sau nó**.

### 3.5. Dữ liệu liên kết và bước phụ thuộc

Có chức năng chỉ chạy khi `reportId/orderId/productId` tồn tại đúng tenant, bước trước đã tạo draft, feature flag bật, CSRF token còn hợp lệ, job nền hoàn thành, hoặc `startDate ≤ endDate`. **Thiếu fixture là nguyên nhân thường gặp của độ bao phủ DAST thấp**: scanner thử nhiều biến thể nhưng tất cả bị dừng ở cùng một điều kiện sớm.

## 4. Ví dụ: API báo cáo chỉ nhận request có ngữ cảnh hợp lệ

Giả định ứng dụng Spring Boot có endpoint nội bộ:

```http
POST /api/reports/preview
Content-Type: application/json
Cookie: <session của customer-a, nếu ứng dụng dùng cookie>
X-CSRF-TOKEN: <test-token, nếu ứng dụng yêu cầu CSRF>

{
  "reportId": "REPORT-A",
  "filter": {
    "keyword": "hàng mẫu",
    "startDate": "2026-01-01",
    "endDate": "2026-12-31"
  }
}
```

Đây là **hợp đồng minh họa**, không phải đặc tả API có thật. Giả sử `REPORT-A` thuộc Alice, trạng thái ACTIVE, và filter chỉ tìm trong dữ liệu catalog giả.

### 4.1. Nhánh xử lý cần được kích hoạt

```mermaid
flowchart LR
    A[POST JSON] --> B[Spring parse / validation]
    B --> C[Session customer-a]
    C --> D[Report-A có thật, đúng owner]
    D --> E[Ngày hợp lệ, report ACTIVE]
    E --> F[ReportService tạo truy vấn]
    F --> G[DB driver thực thi SQL]
    G --> H[Preview JSON]
```

Ví dụ **mã chưa an toàn** tại service, rút gọn để chỉ ra sink:

```java
// Các gate được giả định đã kiểm tra trong controller/service phía trước.
public List<Map<String, Object>> preview(
        long tenantId, String keyword) {
    String sql =
        "SELECT id, name FROM catalog WHERE tenant_id = " + tenantId +
        " AND name LIKE '%" + keyword + "%'";
    return jdbcTemplate.queryForList(sql);
}
```

Đoạn này đưa `keyword` vào **SQL text bằng phép nối**, không dùng bind parameter. Nếu scanner luôn gửi `REPORT-UNKNOWN`, `preview(...)` có thể chưa từng được gọi: kết quả “không alert” không giúp đánh giá đoạn SQL.

Ví dụ **sửa theo API Spring JDBC tham số hóa**:

```java
public List<Map<String, Object>> preview(
        long tenantId, String keyword) {
    String sql =
        "SELECT id, name FROM catalog " +
        "WHERE tenant_id = ? AND name LIKE ?";
    return jdbcTemplate.queryForList(
        sql, tenantId, "%" + keyword + "%");
}
```

Ở ví dụ sửa, `keyword` là **giá trị bind**, không còn được nối thành cấu trúc SQL. Ký tự wildcard `%` và `_` vẫn có ngữ nghĩa tìm kiếm; nếu sản phẩm yêu cầu tìm literal, cần chính sách escape wildcard phù hợp database. Parameterization bảo vệ **SQL sink cụ thể**, không thay authentication, authorization hoặc validation.

### 4.2. Ba request cho ba câu hỏi khác nhau

| Request | Điều kiện | Kết quả có thể gặp | Điều có thể kết luận |
| --- | --- | --- | --- |
| **A — Positive control** | Session A, REPORT-A, JSON hợp lệ, keyword bình thường | 200 JSON preview có dữ liệu giả | Đi qua gate và tới nhánh xử lý trong điều kiện thử |
| **B — Negative control** | Session A nhưng REPORT-UNKNOWN không có thật | 404/422 trước query | Kiểm tra chặn tài nguyên không tồn tại; **chưa test sink** |
| **C — Đánh giá keyword** | Giữ session/report/ngày/Content-Type/state như A; chỉ đổi keyword trong miền hợp lệ | Response và evidence từ service/DB | Có thể kiểm tra đúng field và đúng sink |

Giai đoạn xác định reachability không cần dữ liệu khai thác: dùng một giá trị đánh dấu vô hại như `SENTINEL-TEST-A` trong miền schema, kết hợp request ID/trace đã được cấp quyền. Chỉ chạy các phép thử chủ động của ZAP sau khi scope, fixture, giới hạn tải và cách dừng được phê duyệt.

## 5. Xây bộ fixture hợp lệ tối thiểu

### 5.1. Thành phần của fixture

| Thành phần | Ví dụ | Lý do cần |
| --- | --- | --- |
| User A | `customer-a`, tenant A | Danh tính có quyền với đối tượng |
| User B | `customer-b`, tenant B | Đối chứng phân quyền |
| Report A | `REPORT-A`, thuộc A, ACTIVE | Tránh 404/409 trước sink |
| Catalog test | Vài bản ghi giả với tên bình thường | Preview có dữ liệu để xác minh |
| Schema đúng | `filter.keyword` string, ngày hợp lệ | Tránh parse/422 |
| CSRF/session | Flow lab được duyệt nếu cần | Vượt qua security filter đúng cách |
| Test run ID | Metadata test không chứa secret, nếu được hỗ trợ | Đối chiếu request/log |
| Cleanup | Reset report state, xóa dữ liệu giả | Có thể lặp lại test |

Trước scan, xác minh fixture đã được commit/persist, đúng tenant/owner, trạng thái cho phép và đủ dữ liệu để tạo response mong đợi. Một ID bị tạo trong tenant B nhưng runner dùng session A có thể khiến mọi request thất bại dù mã nguồn có điểm yếu ở nhánh sau.

### 5.2. Quy trình seed → assert → scan → verify → cleanup

```text
1. Seed user, tenant, dữ liệu giả đúng quyền/state
2. Đăng nhập qua luồng được cấp phép
3. Assert request baseline hợp lệ tới đúng endpoint
4. Gắn test ID/trace hoặc bằng chứng về nhánh xử lý
5. Giữ các điều kiện khác ổn định, thử field mục tiêu trong scope
6. Theo dõi health, auth, state và test oracle
7. Postflight: kiểm tra fixture, report và route chưa kiểm thử
8. Cleanup / thu hồi token; lưu evidence đã vệ sinh
```

Nếu bước 3 không đạt, **chưa chạy active injection scan**. Nếu bước 6 cho thấy phiên hết hạn hoặc report đã đổi trạng thái, những request sau thời điểm ấy phải đánh dấu **incomplete**; không gộp chúng vào số lượt test hợp lệ.

### 5.3. Hợp lệ không đồng nghĩa “đã sạch”

Một request khớp schema **vẫn là dữ liệu không tin cậy đối với sink**. Tên sản phẩm có thể hợp lệ dù chứa dấu nháy hay Unicode; code phải xử lý nó như giá trị chứ không nối tùy ý thành SQL/HTML/command. Ngược lại, **vô hiệu hóa validation để ép input đi sâu** không phản ánh điều kiện thực tế và có thể tạo lỗi không đại diện. Cần tìm **đường hợp lệ thực sự tới sink**, không tìm cách bỏ qua các kiểm soát ngoài phạm vi thử nghiệm.

## 6. Authentication, CSRF, WAF và phiên: các cổng dễ làm quét rỗng

### 6.1. Redirect tới login trả 200

```text
POST /api/reports/preview
    → 302 /login
    → 200 text/html
```

Nếu scanner chỉ nhìn status 200 cuối, nó có thể ghi “request successful” dù không có report preview. Cần kiểm tra **final URL, Content-Type/schema, identity qua server-side canary, ZAP History và dữ liệu giả được trả về**.

### 6.2. CSRF token và cookie security

Với ứng dụng dùng cookie và CSRF protection, một POST có thể cần CSRF token còn hiệu lực. Thiếu token khiến framework trả 403 **trước controller**. Đó có thể là bảo vệ hoạt động đúng nhưng cũng là bằng chứng **test injection chưa đến sink**. Sử dụng authentication/CSRF flow được thiết kế cho staging; không tắt bảo vệ trên production chỉ để scanner đi sâu.

Cookie `Domain`, `Path`, `Secure`, `SameSite`, expiration, token refresh và session rotation đều có thể khiến request rơi về guest. Không mặc định scanner dùng cùng cookie jar với browser đã đăng nhập.

### 6.3. Rate limiting, WAF, bot protections và quota

Response `429` hoặc block page của WAF có thể khiến hàng loạt request trả giống nhau. Công cụ có thể hiểu nhầm chúng là “không injection” hoặc tạo alert giả khi so sánh response.

Cần xác định tầng chặn, policy và request rate; giảm tốc theo kế hoạch, xác nhận user/host thử nghiệm được duyệt, ghi các request **chưa có bằng chứng tới backend**. Không tự tìm cách né WAF hoặc vô hiệu hóa rate limit ở môi trường thật.

### 6.4. Phiên dùng chung giữa nhiều runner

Hai worker cùng cookie jar có thể vô tình logout hoặc thay đổi identity của nhau. Hệ quả là request đầu đã chạm sink, request sau chuyển về login. Nên tách test user/session, kiểm tra canary **trước, trong và sau** scan; lưu timestamp mất phiên và chạy lại phần bị ảnh hưởng.

## 7. Media type, parser và cấu trúc dữ liệu làm đổi đường kiểm thử

### 7.1. JSON object, nested field và validator

Nếu server kỳ vọng:

```json
{
  "reportId": "REPORT-A",
  "filter": {
    "keyword": "mẫu",
    "startDate": "2026-01-01",
    "endDate": "2026-12-31"
  }
}
```

Mà scanner thay **toàn bộ body** bằng một chuỗi lạ, request không còn JSON object hợp lệ. Framework từ chối trước service. Hãy giữ object/schema, chỉ thay **đúng nested field** cần đánh giá và dùng test runner hiểu cách serialize đúng cấu trúc.

### 7.2. Form, multipart và upload

Với `multipart/form-data`, server có thể yêu cầu tên part, filename, MIME type và metadata. Thay đổi boundary sai hoặc bỏ part bắt buộc khiến parser từ chối. Cần biết dữ liệu mục tiêu đến từ filename, nội dung file hay trường form. Dùng file giả nhỏ, đúng định dạng, trong môi trường thử được cấp quyền; không tự gửi file lớn hoặc tác vụ tốn tài nguyên.

### 7.3. GraphQL

Nhiều operation cùng đi qua `POST /graphql`. Đếm URL không phân biệt query, mutation hay resolver. Một response HTTP 200 vẫn có thể chứa trường `errors` và **không chạy resolver mục tiêu**. Coverage phải gắn **operation name/type, variables hợp lệ, role/state và assertion**, không chỉ path/status.

### 7.4. URL encoding, Unicode và canonicalization

Dữ liệu có thể đi qua reverse proxy, URL parser, decoder và service. Nếu tầng đầu kiểm tra dạng chưa normalize nhưng tầng sau diễn giải khác, chính sách có thể không bao phủ đúng giá trị cuối. Cần biết **thành phần nào decode và cách framework canonicalize**; so dạng thực sự tới sink trong lab. Không tự tạo nhiều lớp encoding để né bảo vệ ngoài scope kiểm thử.

## 8. Phân biệt ngữ cảnh injection của từng sink

| Sink | Điều kiện để test có ý nghĩa | Kiểm soát ưu tiên | Vì sao thiếu ngữ cảnh gây ngộ nhận |
| --- | --- | --- | --- |
| **SQL value** | Query thực được gọi với dữ liệu hợp lệ | Parameterized query/bind parameter | Report/ID sai khiến query không chạy |
| **SQL identifier** | Field sort/table được hỗ trợ theo nghiệp vụ | Allowlist/ánh xạ định danh | Giá trị ngoài enum bị chặn trước build query |
| **HTML/XSS** | Nội dung tới template/DOM sink thực và browser render | Autoescape, `textContent`, sanitizer HTML phù hợp | JSON 200 nhưng UI không render, hoặc login page 200 |
| **Command execution** | Workflow thật gọi chương trình với dữ liệu parse đúng | API đối số không qua shell, allowlist | Role/state sai khiến job không chạy |
| **Filesystem/path** | Có file/ID test thật và quyền trong scope | Mapping ID, canonicalization, filesystem policy | 404 vì file không tồn tại trước bước mở file |
| **Template/expression injection** | Input thực sự tới evaluator có cú pháp | Tránh đánh giá chuỗi không tin cậy như biểu thức | Dữ liệu chỉ in như text hoặc nhánh không chạy |
| **NoSQL/search query** | Resolver/query nhận đúng kiểu field | API có cấu trúc, hạn chế operators | Object sai schema bị loại trước query |

### 8.1. Validation có vai trò thật nhưng không bảo vệ mọi sink

Một allowlist nghiêm ngặt cho `sortBy` có thể ngăn client chọn identifier SQL ngoài tập cho phép. Nhưng trường `keyword` được nhập tự do vẫn cần parameter binding. Một hàm `validate(...)` không phải sanitizer tổng quát nếu chưa biết **nó ràng buộc gì, sink diễn giải ra sao**.

### 8.2. SQL LIKE và kết quả tìm kiếm khác nhau

Với SQL `LIKE ?`, ký tự `%` hoặc `_` là wildcard trong **ngữ nghĩa tìm kiếm**, không phải bằng chứng SQL injection khi dữ liệu đã được bind. Nếu nghiệp vụ yêu cầu literal matching, cần escape wildcard đúng database. Phải phân biệt lỗi search semantics với lỗi input thay đổi cú pháp SQL.

### 8.3. Chọn test oracle đúng với giả thuyết

| Giả thuyết | Oracle đáng tin hơn | Oracle yếu/dễ sai |
| --- | --- | --- |
| SQL text bị input điều khiển | Rà query, vị trí bind, trace DB trong lab, đối chứng | HTTP 200 hoặc chậm một lần |
| Nội dung có thể tạo XSS | Browser DOM/output context và đường HTML | Chỉ thấy chuỗi trong JSON |
| Command injection | Rà API gọi process, argv, branch thật chạy | Chỉ thấy chuỗi lạ trong request |
| Path traversal | Resource cuối, scope filesystem và policy | 404 với file không tồn tại |
| Validation | Schema lỗi, status, không side effect | Kết luận sink an toàn chỉ từ 400 |

**Test oracle phải liên hệ tới sink và có baseline thành công của cùng chức năng**, thay vì suy ra từ một response bất thường riêng lẻ.

## 9. Đọc status HTTP: 4xx không đồng nghĩa “an toàn trước injection”

| Status/hiện tượng | Khả năng cần xét | Cần làm gì trước khi kết luận? |
| --- | --- | --- |
| `200` HTML login | Redirect hoặc SPA shell | Final URL, identity, Content-Type, protected marker |
| `200` JSON có `errors` | GraphQL/business error trước resolver | Đọc response schema và trace |
| `201/202` | Request accepted hoặc queued | Kiểm tra trạng thái job cuối, không nhầm accepted với sink executed |
| `302/303` | Login hoặc workflow redirect | Redirect chain/session |
| `400` | Parser/kiểu/validation từ chối | Body, media type và field cần thử |
| `401` | Thiếu/hết hạn auth | Canary và session test |
| `403` | Quyền, CSRF hoặc WAF | Xác định tầng trả response, role và policy |
| `404` | Route/record không tồn tại hoặc che giấu theo quyền | Fixture, mapping và owner |
| `405/415` | Sai method/media type | Sửa request theo contract, không tắt kiểm soát |
| `409` | Conflict/workflow state | Seed state đúng, kiểm soát tác động |
| `422` | Validation nghiệp vụ | Field nào, nhánh nào bị dừng? |
| `429` | Rate limit/quota | Giảm tải, kiểm tra coverage |
| `500` | Lỗi runtime hoặc môi trường | Đối chứng/trace/health, không tự coi exploitable |

### 9.1. “Mọi response đều giống nhau”

Nếu nhiều biến thể đều trả cùng content length và trang login, có thể scanner bị chặn trước route. Nhưng response giống nhau cũng có thể là error handling nhất quán hoặc cache. Cần kiểm tra **body/schema, final URL, identity, trace và fixture**, không gắn nhãn từ status/content length đơn lẻ.

### 9.2. Khi response 500 xuất hiện

Một 500 có thể do validation, dữ liệu hỏng, dependency, tải hoặc injection đáng điều tra. Hãy xác minh baseline, giữ request ID/trace đã che secret, xem tầng lỗi và chỉ tái hiện trong lab theo quyền/stop policy. Không tiếp tục tăng tải để “thu bằng chứng” khi ứng dụng đã mất sức khỏe.

## 10. Cấu hình ZAP: tìm được đường request hợp lệ trước active scan

OWASP ZAP hỗ trợ HTTP proxy, browser-assisted exploration, API import và các hình thức quét khác. **Mục tiêu ban đầu** là xác minh request chức năng **có ngữ cảnh hợp lệ** đã tới backend đúng scope.

### 10.1. Quy trình thiết lập có thể kiểm chứng

1. **Phê duyệt scope:** host/path, mode (passive, spider, active), loại request và user test; loại các route có khả năng phá hủy dữ liệu hoặc dịch vụ ngoài phạm vi.
2. **Khởi tạo staging:** triển khai đúng commit/build, seed fixture, kiểm tra readiness, auth canary và dữ liệu liên kết.
3. **Tạo request chuẩn qua UI/API test:** đăng nhập đúng, thực hiện thao tác nghiệp vụ thật trong lab và xác minh response.
4. **Quan sát ZAP History:** request đúng host/method/media type, phiên và vai trò; phân biệt HTTP 200 thật với trang login.
5. **Bổ sung mô tả API khi phù hợp:** browser journeys, contract tests, OpenAPI/GraphQL schema; **import schema không tự tạo session, fixture hay workflow hợp lệ**.
6. **Chứng minh baseline chạm đúng branch:** response schema, test assertion, trace hoặc bằng chứng từ code cho thấy thành phần được gọi.
7. **Chạy test injection được phê duyệt:** giữ các field khác hợp lệ, chỉ thử vị trí đích, giới hạn rate/concurrency/time và số thao tác có thể đổi trạng thái.
8. **Theo dõi health và auth:** tránh sự cố làm phần lớn response trở thành lỗi môi trường.
9. **Postflight:** kiểm tra state/fixture, cleanup, report và những route chưa được chạm tới.

### 10.2. Vì sao chỉ import OpenAPI chưa đủ?

OpenAPI có thể chỉ ra path, method, schema và tham số, nhưng **không bảo đảm** scanner biết:

- cookie/token/CSRF token hợp lệ;
- ID tài nguyên nào có thật và thuộc user/tenant nào;
- quan hệ giữa các field hoặc các bước workflow;
- role/feature flags cần để truy cập;
- trạng thái async job hoặc giới hạn rate mà staging chịu được.

Import có giá trị **khám phá route**. Nó không tự chứng minh những operation đã có **request baseline hợp lệ** hoặc **đã chạm tới sink**. Cần gắn dữ liệu giả, identity và phép thử đối chứng riêng.

### 10.3. Authentication Context và user trong ZAP

Khi quét khu vực cần đăng nhập, cấu hình Context, user, authentication method, session handling và verification theo khả năng **phiên bản ZAP đang dùng**. Cookie nhập thủ công có thể hết hạn; API có thể cần Bearer, CSRF hoặc OIDC.

Canary được server bảo vệ, có **guest negative check** và kết quả đúng **subject/role/tenant**, nên được kiểm tra trước, trong và sau scan dài. Nếu mất phiên, các request bị ảnh hưởng **không có authenticated coverage**, dù ZAP vẫn trả `0 alerts`.

### 10.4. Passive và active scan có ý nghĩa khác nhau

**Passive scan** phân tích traffic mà browser/test đã tạo; không tự gửi đủ biến thể input để đánh giá injection. **Active scan** tạo request mới, có thể đổi trạng thái/tăng tải; cần phê duyệt, giới hạn và phương án dừng riêng.

```text
Browser/API tests → traffic thật, đúng tài khoản/fixture
          ↓
ZAP passive analysis → nhận diện vấn đề từ response
          ↓
Coverage assessment → endpoint/field/state nào đã được kiểm chứng?
          ↓
Active tests trong lab được phép → chỉ đích đã phê duyệt
          ↓
Triage với bằng chứng code và hành vi runtime
```

Không nên gọi một trang JSON 200 đã được ZAP quan sát là “đã quét injection” nếu chưa có phép kiểm tra mục tiêu.

## 11. Kiểm tra ngữ cảnh bằng HTTP client và test tự động

Không cần active scanning để phát hiện phần lớn lỗi **request contract** hoặc **session**. Những ví dụ dưới đây dùng endpoint chỉ đọc hoặc preview trong lab giả định; cần điều chỉnh route, fixture, schema và status theo API thật.

### 11.1. Quan sát redirect mà không đưa token vào log

```bash
# Chỉ kiểm tra response guest của endpoint lab được phép.
curl --silent --show-error --output /dev/null \
  --max-redirs 0 \
  --write-out 'status=%{http_code}\n' \
  https://staging.example.test/api/reports/REPORT-A
```

Theo mặc định cURL không tự follow redirect nếu không có `--location`. Status `302` hoặc `401` cho guest có thể là **cơ chế xác thực đúng**; đó không thay thế phép thử **authenticated positive**. Nếu phản hồi chứa URL redirect có mã nhạy cảm, không in nguyên `Location` ra log CI công khai.

### 11.2. Test response gồm status, media type, schema và fixture

Ví dụ Playwright API test, với auth test state đã chuẩn bị hợp lệ trong project lab:

```typescript
import { test, expect } from '@playwright/test';

test('preview baseline hợp lệ trước DAST', async ({ request }) => {
  // request fixture phải mang session/token test hợp lệ theo setup;
  // nếu thiếu session, test setup thất bại thay vì chuyển sang quét.
  const res = await request.post('/api/reports/preview', {
    maxRedirects: 0,
    data: {
      reportId: 'REPORT-A',
      filter: {
        keyword: 'hàng mẫu',
        startDate: '2026-01-01',
        endDate: '2026-12-31',
      },
    },
  });

  expect(res.status()).toBe(200);
  expect(res.headers()['content-type']).toContain('application/json');
  const body = await res.json();
  expect(body.reportId).toBe('REPORT-A');
  expect(Array.isArray(body.items)).toBe(true);
  // Nên assert ID dữ liệu giả hoặc thuộc tính đặc trưng để phân biệt
  // response thật với mock/cache/login page.
});
```

**Tiền điều kiện:** Playwright được cấu hình `baseURL`, session test và contract giống mô tả; nếu API yêu cầu CSRF, client phải lấy token qua luồng test hợp lệ. Script là **mẫu minh họa**, không phải bằng chứng đã chạy trên một repository. Không hardcode credential trong code hoặc report.

### 11.3. Negative control không thay positive control

```typescript
test('report ID không tồn tại được từ chối', async ({ request }) => {
  // Dùng cùng một identity hợp lệ như baseline.
  const res = await request.post('/api/reports/preview', {
    maxRedirects: 0,
    data: {
      reportId: 'REPORT-UNKNOWN',
      filter: {
        keyword: 'hàng mẫu',
        startDate: '2026-01-01',
        endDate: '2026-12-31',
      },
    },
  });

  // 404 là status giả định theo hợp đồng của lab.
  expect(res.status()).toBe(404);
});
```

Nếu cả **positive control** và **negative control** đều trả 404, có thể fixture sai, session thiếu quyền hoặc route không đúng. **Không thể dùng phản hồi âm tính một mình để kết luận sink có injection hay không**.

### 11.4. Dùng sentinel và trace vừa đủ

Trong lab, có thể gửi giá trị vô hại như `SENTINEL-TEST-A` đến một field được phép nhập và ghi **request ID, tên bước xử lý, branch hoặc test-double assertion** để xác minh service đã dùng field ấy.

**Thấy sentinel ở controller chưa chứng minh đã tới sink**. Để có bằng chứng mạnh hơn, có thể dùng integration test với spy/test double ở tầng repository, hoặc telemetry đã được phép về lời gọi DB/renderer. Không log nguyên request có cookie/token, không log raw SQL chứa dữ liệu nhạy cảm hoặc đưa secret lên CI.

## 12. Đối chiếu Semgrep/CodeQL với DAST thiếu dữ liệu hợp lệ

Semgrep và CodeQL đưa ra bằng chứng **mã nguồn và data flow**; ZAP cung cấp bằng chứng **hành vi HTTP của bản triển khai trong phạm vi có thể tiếp cận**. Vì thế, DAST không phát hiện có thể do sink không được thực thi, chứ không phủ định finding tĩnh.

### 12.1. Ví dụ giả thuyết tĩnh

```text
Source: @RequestBody.filter.keyword
     ↓
Controller nhận request
     ↓
ReportService.preview(reportId, keyword)
     ↓
SQL text được tạo bằng nối chuỗi keyword
     ↓
JdbcTemplate.queryForList(sql)
```

Nếu ZAP gửi `REPORT-UNKNOWN` và ứng dụng trả 404 trước service:

- **Bằng chứng SAST:** có đường code đáng nghi cần xác minh source/sink và driver.
- **Bằng chứng DAST:** request test chưa tới service/sink với fixture đã dùng.
- **Chưa có bằng chứng phủ định:** không thể nói câu SQL an toàn chỉ vì không thấy alert.
- **Bước tiếp:** sửa fixture/test flow và rà code. Nếu nguy cơ rõ, có thể sửa ngay mà không cần cố kích hoạt khai thác.

### 12.2. Khi nào false positive có căn cứ?

Nếu code thực sự dùng **SQL cố định + bind values** trong Spring JDBC:

```java
String sql =
    "SELECT id, name FROM catalog WHERE tenant_id = ? AND name LIKE ?";
return jdbcTemplate.queryForList(
    sql, tenantId, "%" + keyword + "%");
```

Sau khi kiểm tra chính xác hợp đồng API driver/wrapper, đây là bằng chứng bác bỏ **giả thuyết input bị nối thành SQL text ở lời gọi này**. Nếu rule báo injection chỉ vì `keyword` truyền tới `queryForList`, có thể là **false positive của rule cụ thể**. Không gọi toàn bộ ứng dụng an toàn; vẫn cần validation, phân quyền và các đường query khác.

Một hàm tên `sanitizeKeyword` không đủ chứng minh an toàn nếu implementation chỉ xóa vài ký tự. **Tên hàm không thể thay bằng chứng biện pháp phù hợp sink**.

### 12.3. Bảng phân loại không đánh đồng

| Tình huống | Trạng thái phù hợp | Lý do |
| --- | --- | --- |
| Scanner gửi JSON không hợp lệ, API trả 400 trước controller | **Invalid baseline / coverage incomplete** | Chưa tới sink |
| Thiếu login, response 302→200 HTML | **Authentication failure** | Không có authenticated reachability |
| ID không tồn tại, server trả 404 sớm | **Missing fixture / not reached** | Không đi vào service dự định |
| ZAP 0 alerts trong scope đã xác minh tới sink | **No matching findings in tested scope** | Không chứng minh mọi input an toàn |
| Semgrep báo SQL injection nhưng bind parameter đúng đã được xác nhận | **False positive có căn cứ** tại rule cụ thể | Giả thuyết SQL text bị input chi phối không đúng |
| CodeQL thấy raw SQL concatenation, runtime chưa có fixture | **Code-level finding; runtime not tested** | Không có DAST không xóa bằng chứng tĩnh |
| ZAP thấy 500, backend đã lỗi từ trước | **Needs review / environmental issue** | Chưa đủ bằng chứng về nguyên nhân |
| Scanner bỏ qua module/route do lỗi parser/cấu hình | **Analysis incomplete** | Không có độ bao phủ cần thiết |

**False negative** được chứng minh khi biết một điểm yếu có thật và công cụ không phát hiện trong phạm vi kỳ vọng. Quét thiếu điều kiện là **nguy cơ false negative hoặc lỗ hổng coverage**, không nên tự gắn nhãn một lỗ hổng cụ thể khi chưa xác minh.

## 13. Đo coverage theo “đã tới ngữ cảnh”, không theo số request

Một scanner có thể gửi 10.000 request nhưng tất cả trả 400 vì JSON sai. Đếm số request không nói được injection coverage. Nhóm có thể định nghĩa **đơn vị target**:

```text
Injection target =
    (method + route + role + tenant + business state
     + input field + sink/context liên quan)
```

### 13.1. Ma trận coverage

| Target | Baseline hợp lệ? | Đúng phiên? | Fixture/state đúng? | Sink đã xác minh tới? | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `POST /reports/preview`, `filter.keyword` | Có | A | REPORT-A | Có, theo trace/test | Sẵn sàng đánh giá trong scope |
| `POST /reports/preview`, `filter.keyword` | Không | A | REPORT-UNKNOWN | Không, 404 | **Chưa test sink** |
| `GET /search`, `q` | Có | Guest | Không cần | Có, response đúng | Có bằng chứng runtime cho nhánh đã chạy |
| `POST /orders/{id}/cancel`, `note` | Không | A | Đơn đã cancelled | Không, 409 | Cần fixture CREATED |
| `POST /graphql`, `PreviewReport` | Có | A | REPORT-A | Chưa rõ resolver | Cần trace/resolver assertion |
| `GET /admin/export`, filter | Không | Customer | Sai role | Không, 403 | Cần user admin test được duyệt |

### 13.2. Báo cáo mẫu

Trong scope có **12 target injection** theo route/field/role/state. Test xác nhận **7 target** có baseline hợp lệ và được chứng minh tới sink; 5 target thiếu role, fixture hoặc media type:

```text
Targets planned:                   12
Targets with valid baseline:        7 / 12
Targets with verified sink reach:   7 / 12
Targets needing fixture/auth:       5 / 12
Injection alerts in valid targets:  0 found by configured checks
Overall disposition: PARTIAL / INCOMPLETE COVERAGE
```

Tỷ lệ `7/12` **không phải 58% độ an toàn**; `0 found` chỉ áp dụng cho **những target, kiểm tra, engine và điều kiện thực hiện**. Đừng lấy “số request scanner gửi” làm mẫu số để báo cáo mọi target đều được đánh giá.

### 13.3. Ngữ cảnh có thể đổi trong scan

Ngay cả khi baseline ban đầu thành công, token có thể hết hạn, report đổi trạng thái, queue tắc, rate limit kích hoạt hoặc scanner làm mất fixture. Gắn kết quả với timestamp, run ID, user/session và state; kiểm tra canary định kỳ và đánh dấu những phần scan sau khi điều kiện mất là **incomplete**.

## 14. Thiết kế CI/CD fail-closed cho quét injection

Để DAST trở thành một cổng chất lượng hữu ích, phải tách **điều kiện test hợp lệ** khỏi **finding security**.

### 14.1. Pipeline đề xuất

```mermaid
flowchart TD
    PR[Commit / pull request] --> SAST[Semgrep + CodeQL]
    PR --> DEPLOY[Deploy lab/staging cô lập]
    DEPLOY --> DATA[Seed user và fixture theo vai trò]
    DATA --> HEALTH[Preflight health/auth/route contract]
    HEALTH --> VALID{Baseline hợp lệ, scope đúng?}
    VALID -->|Không| FAIL[NO-GO: sửa fixture/auth/config]
    VALID -->|Có| CAPTURE[ZAP proxy + API/browser journeys]
    CAPTURE --> REACH[Kiểm tra reachability và ngữ cảnh]
    REACH --> READY{Đủ điều kiện test?}
    READY -->|Không| GAP[Coverage gap + owner + retest]
    READY -->|Có| ACTIVE[Test được duyệt, giới hạn rate/time]
    ACTIVE --> MONITOR[Giám sát health/phiên/fixture]
    MONITOR --> POST[Postflight + cleanup + report]
    POST --> TRIAGE[Triage findings, đối chiếu SAST]
    SAST --> TRIAGE
```

### 14.2. Pseudocode job, không phải YAML chạy ngay

Những script `./ci/...` là **đề xuất thành phần**, không phải file đã tồn tại; dự án cần triển khai và xác minh theo runner/ZAP phiên bản đang dùng.

```yaml
steps:
  - name: Deploy isolated test artifact
    run: ./ci/deploy-lab.sh
  - name: Seed users, tenants and valid fixtures
    run: ./ci/seed-injection-fixtures.sh
  - name: Check health, identity and route contract
    run: ./ci/check-dast-preflight.sh
  - name: Assert valid baseline per injection target
    run: ./ci/check-target-context.sh
  - name: Capture authorized traffic through ZAP
    run: ./ci/capture-valid-journeys.sh
  - name: Run approved, rate-limited security checks
    run: ./ci/run-scoped-dast.sh
  - name: Verify reachability, health, and fixture invariants
    run: ./ci/check-dast-postflight.sh
  - name: Publish sanitized coverage and findings
    run: ./ci/publish-safe-report.sh
  - name: Cleanup sessions and fixtures even after failure
    run: ./ci/cleanup-lab.sh
```

Trong workflow thật, cleanup phải dùng cơ chế **luôn chạy** (finalizer/`always()` hoặc tương đương), không chỉ đặt bước cuối. Không cho pull request không tin cậy tự đổi `DAST_BASE_URL` thành host tùy ý hoặc truy cập production secrets qua runner.

### 14.3. Tiêu chí gate

| Trạng thái | Điều kiện | Quyết định |
| --- | --- | --- |
| **PRECHECK_FAILED** | Thiếu fixture, auth sai, target unhealthy | Không active scan; sửa setup |
| **INVALID_REQUEST_BASELINE** | Request gốc sai method/schema/media type | Sửa contract/test, không suy sink an toàn |
| **COVERAGE_INCOMPLETE** | Không tới route/field/state trong scope | Ghi gap, owner, retest |
| **SCAN_INTERRUPTED** | Mất session, vượt giới hạn an toàn hoặc lỗi ZAP | Dừng; chỉ giữ bằng chứng thuộc đoạn hợp lệ |
| **SECURITY_FINDING** | Có finding cần đánh giá | Triage/sửa theo confidence, severity và policy |
| **COMPLETED_NO_MATCHING_ALERTS** | Test hợp lệ nhưng không có alert khớp rules | Không tuyên bố mọi input đều an toàn |
| **FALSE_POSITIVE_CONFIRMED** | Bằng chứng bác bỏ giả thuyết rule cụ thể | Ghi lý do/scope và cải thiện rule |

Quality gate có thể **chặn việc công bố DAST “PASS” khi baseline hoặc sink reachability không đạt** dù scanner exit code 0. Tuy nhiên, một rule cú pháp thử nghiệm có nhiều false positive nên được triage/tinh chỉnh trước khi dùng làm điều kiện chặn mọi PR.

### 14.4. Dùng SAST để ưu tiên target

Semgrep/CodeQL có thể chỉ ra những route có **SQL text nối input**, template/raw HTML sink, lời gọi shell nhận input HTTP, đường xử lý file/path, hoặc wrapper chưa được mô hình đầy đủ. Từ đó, lập **fixture/role/state** đúng để DAST kiểm chứng.

Nếu bằng chứng code đã rõ và điểm yếu nghiêm trọng, **ưu tiên sửa**; không cần cố kích hoạt khai thác trên hệ thống đang có rủi ro chỉ để một scanner khác cũng báo.

## 15. Lỗi thiết lập và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh |
| --- | --- | --- |
| Nhiều request toàn 400 | Body sai schema/media type | Baseline hợp lệ, đọc lỗi validation |
| 200 nhưng không có dữ liệu thật | HTML login/SPA shell/cache/mock | Final URL, Content-Type, server identity, protected marker |
| 404 với mọi ID | Fixture không tồn tại/sai tenant | Seed lại dữ liệu giả, kiểm tra owner |
| 403 dù đã login | Sai quyền, CSRF, WAF | Phân loại tầng từ chối qua log/test |
| 409 sau vài request | State đã đổi bởi request trước | Reset fixture, giới hạn thao tác có side effect |
| 429 tăng | Rate limit/quota | Giảm request rate, thống nhất kế hoạch với owner |
| Import OpenAPI nhưng resolver không chạy | Chưa có auth/flow/fixture | Test contract/hành trình có assertion |
| Scanner thử sai field | Nested JSON/path/form khác contract | Kiểm tra vị trí field tool sử dụng |
| CodeQL báo nhưng ZAP 0 alerts | Route chưa reachable hoặc thiếu coverage | Rà data flow, sửa fixture trước khi diễn giải runtime |
| ZAP 500 một lần | Lỗi môi trường, tải hoặc input | Baseline, trace, health, đối chứng |
| API 202 nhưng chưa thấy kết quả | Async job chưa chạy xong | Theo dõi job ID/queue và outcome cuối |
| GraphQL 200 kèm `errors` | Không chạy resolver mục tiêu | Operation, variables, errors, trace |
| Scanner 0 alerts sau logout | Session hết hạn | Auth canary và History theo timestamp |
| Quét gây đổi dữ liệu | Side effect ngoài kế hoạch | Dừng, điều tra fixture, sửa scope |

## 16. Bài tập thực hành: một lượt quét injection có hợp lệ không?

**Lab:** hệ thống báo cáo có `POST /api/reports/preview`. Alice thuộc tenant A, sở hữu `REPORT-A` trạng thái ACTIVE. Request hợp lệ tới endpoint gọi `ReportService.preview` và truy vấn dữ liệu giả. ZAP chỉ được chạy với scope/giới hạn đã phê duyệt.

### Bài 1. Mười request nhưng không có alert

ZAP gửi 10 biến thể keyword; tất cả trả:

```text
HTTP 404
{"error":"REPORT_NOT_FOUND"}
```

Các request lại dùng `reportId="REPORT-X"`, trong khi fixture chỉ có REPORT-A.

**Đáp án:** scanner chỉ xác minh **nhánh từ chối report không tồn tại**. Cần dùng REPORT-A đúng quyền, kiểm tra workflow/role, có baseline thành công rồi mới thử keyword. Không ghi “injection safe” dựa trên 10 phản hồi 404.

### Bài 2. Request hợp lệ và request bị 422

Với REPORT-A, keyword string bình thường trả 200 preview đúng schema. Một biến thể gửi keyword là array thay vì string và nhận 422.

**Đáp án:** 422 chứng minh validator từ chối sai kiểu trong tình huống thử; nó **không kiểm tra SQL sink với những chuỗi string hợp lệ**. Cần giữ đúng kiểu và xem biện pháp parameterization của code/driver.

### Bài 3. 200 cuối là HTML login

```text
POST /api/reports/preview → 302 /login
GET /login                → 200 text/html
```

**Đáp án:** **AUTH_FAILURE / COVERAGE_INCOMPLETE** cho route bảo vệ. Sửa flow phiên, xác minh canary đúng identity/role và API JSON, chạy lại phần chưa thử. Không dùng status 200 cuối làm bằng chứng preview thành công.

### Bài 4. CodeQL thấy SQL concatenation, ZAP chưa thấy

CodeQL báo helper nối keyword vào SQL text; ZAP 0 alerts vì mọi request bị 404 trước helper.

**Đáp án:** DAST chưa có **sink reachability**. Rà source/helper/sink và driver; nếu đã xác minh raw SQL concatenation từ input, có thể kết luận **unsafe SQL construction trong code** và sửa sớm dù chưa có runtime exploit. Không gọi finding CodeQL false positive chỉ vì ZAP không truy cập đúng branch.

### Bài 5. 500 và hệ thống bắt đầu chậm

Sau một nhóm request, backend trả 500, readiness chập chờn và queue lag tăng. Một người đề xuất tiếp tục quét để “lấy đủ bằng chứng”.

**Đáp án:** áp dụng **stop/abort policy**, không tăng tải. Giữ timestamp, request ID đã che secret và metrics trong lab; điều tra, khôi phục và chỉ chạy lại sau khi được duyệt. 500/quá tải chưa đủ chứng minh một loại injection cụ thể.

### Bài 6. Tự thiết kế ma trận test

Chọn endpoint do bạn sở hữu và điền:

```text
Route / method / Content-Type:
Role / tenant:
Schema + field muốn đánh giá:
Business fixture / workflow state:
Positive control:
Negative control:
Source -> service -> sink:
Evidence sink reached:
Authorized ZAP mode/check:
Stop condition / cleanup:
Coverage / confidence / owner:
```

Mục tiêu là **giữ những điều kiện không thuộc field đang thử ổn định và hợp lệ**, để mỗi response đều có thể diễn giải bằng một giả thuyết rõ ràng.

## 17. Checklist khi ZAP không tìm thấy injection

### Kiểm tra request baseline

- [ ] Host/method/path đã thuộc **scope được cấp quyền**?
- [ ] `Content-Type`, `Accept`, encoding và request structure đúng contract?
- [ ] Field bắt buộc, enum, ngày, các quan hệ giữa field đều hợp lệ?
- [ ] Positive control với fixture có thật, đúng owner/state đã thành công?
- [ ] Negative control trả kết quả đúng contract, không bị lẫn với baseline?

### Kiểm tra ngữ cảnh bảo mật

- [ ] Scanner dùng đúng user/role/tenant và phiên hiện còn hợp lệ?
- [ ] Auth canary và kiểm tra CSRF đã được xác minh độc lập với HTTP 200?
- [ ] Request có bị redirect login, WAF block, rate limit, cache hoặc mock xử lý?
- [ ] Đã test A/B authorization riêng thay vì dùng kết quả injection để suy quyền?
- [ ] Đã đáp ứng feature flags, workflow state, queue/async prerequisites cần thiết?

### Kiểm tra đường tới sink

- [ ] Đã theo đúng **source → parser/validation → service → sink**?
- [ ] Có bằng chứng branch/handler/sink cần đánh giá đã chạy?
- [ ] Nếu thử một field, những field còn lại được giữ trong miền hợp lệ?
- [ ] Oracle phù hợp loại sink: SQL binding, HTML DOM/context, process API, filesystem?
- [ ] Đã phân biệt 400/422/404/409 do gate với phản hồi từ sink thật?
- [ ] Có kết hợp Semgrep/CodeQL để xem data flow và barrier đúng ngữ cảnh?

### Kiểm tra kết luận và CI/CD

- [ ] ZAP History và test artifacts có commit, run ID, role, fixture và method?
- [ ] Đã ghi route/field/state **chưa được tiếp cận**, không chỉ tổng request/alert?
- [ ] Có health monitor, stop policy, postflight fixture integrity và cleanup?
- [ ] Không dùng “0 alerts” của scan thiếu ngữ cảnh làm bằng chứng false positive?
- [ ] Finding được ghi **confirmed, needs review, false positive, not tested hoặc incomplete** có lý do?
- [ ] Confidence tách khỏi severity và coverage; có owner và retest plan?
- [ ] HAR/log/cookie/token được bảo vệ, lọc theo chính sách?
- [ ] Quality gate báo **INCOMPLETE** khi baseline/sink reachability thất bại thay vì PASS?

## 18. Kết luận: kiểm tra điều kiện hợp lệ trước khi diễn giải “0 alerts”

**DAST chỉ nói được về những hành vi runtime mà nó thực sự tiếp cận và kiểm thử.** Với mục tiêu injection, request phải đúng route, media type, phiên, quyền, schema, fixture và workflow để đi tới branch/sink; sau đó cần phép thử **phù hợp ngữ cảnh** và bằng chứng để kết luận. Request bị chặn sớm có thể cho thấy validation hoặc phân quyền hoạt động đúng, nhưng **không tự chứng minh sink phía sau an toàn**.

Quy trình tin cậy là **seed fixture → positive/negative controls → xác minh sink reachability → quét DAST trong scope → theo dõi health → đối chiếu Semgrep/CodeQL → triage bằng chứng → retest**. Khi thiếu dữ liệu hoặc ngữ cảnh hợp lệ, hãy ghi **INCOMPLETE COVERAGE** và sửa kế hoạch kiểm thử thay vì biến “0 injection alerts” thành lời bảo đảm an toàn không có căn cứ. Đây là nền tảng để kiểm thử đầu vào thực sự có giá trị trong DevSecOps và CI/CD.
