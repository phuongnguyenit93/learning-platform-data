# Nhận diện endpoint không xuất hiện trong điều hướng thông thường

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao một endpoint HTTP/API có thể tồn tại và hoạt động dù không có đường dẫn đến nó trong menu, liên kết HTML hoặc các màn hình người dùng thường truy cập.
- Kết hợp nhiều nguồn bằng chứng để xây dựng danh mục endpoint: **route trong mã nguồn**, đặc tả **OpenAPI**, cấu hình gateway, lưu lượng đã quan sát và kết quả khám phá DAST.
- Phân biệt **endpoint chưa được khám phá**, **endpoint đã xác nhận tồn tại**, **endpoint được phép truy cập** và **endpoint có nguy cơ bảo mật**.
- Tổ chức khám phá theo **host, đường dẫn, phương thức, môi trường, vai trò và phiên bản**, giữ giới hạn cho phép và tránh các thao tác gây thay đổi dữ liệu.
- Đối chiếu Semgrep/CodeQL với OWASP ZAP, xác minh phản hồi và báo cáo các khoảng trống bao phủ trong CI/CD.

## 1. Endpoint không hiện trong điều hướng là gì?

Trong chương **Khám phá bề mặt** của module **DEVSECOPS_SAST_DAST**, mục tiêu là xác định các giao diện ứng dụng có thể tiếp nhận đầu vào hoặc trả dữ liệu để quyết định cách kiểm thử bằng **SAST** và **DAST**. “Không xuất hiện trong điều hướng thông thường” nghĩa là endpoint không được giới thiệu qua những liên kết hoặc thao tác mà người kiểm thử/robot đã đi qua, **không đồng nghĩa endpoint bí mật, không được phép truy cập hay có lỗ hổng**.

Ví dụ một trang quản lý đơn hàng chỉ có các liên kết:

~~~text
/
├── /products
├── /cart
└── /orders
~~~

Nhưng ứng dụng còn có API và đường xử lý:

~~~text
GET    /api/products
GET    /api/orders/{orderId}
POST   /api/orders
GET    /api/reports/export
POST   /api/integrations/callback
GET    /actuator/health
~~~

Không phải endpoint nào cũng có thẻ liên kết HTML. Một số được gọi bằng JavaScript khi người dùng nhấn nút, một số chỉ dành cho quản trị, một số chạy theo webhook, lịch nền hoặc hệ thống tích hợp. Một crawler chỉ đi theo liên kết trên trang chủ có thể bỏ sót tất cả.

**Điểm cốt lõi:** “Không nhìn thấy qua menu” là một quan sát về **khả năng khám phá**. Để đánh giá bảo mật, phải xác minh thêm endpoint có được triển khai, ai có quyền gọi, trả gì với từng vai trò và có thuộc phạm vi kiểm thử được duyệt hay không.

### 1.1. Định danh endpoint đúng cách

Không nên coi một chuỗi URL đơn lẻ là danh mục đầy đủ. Với web/API, một mục tiêu kiểm thử hữu ích thường gồm:

| Thuộc tính | Ví dụ | Vì sao quan trọng? |
|---|---|---|
| Scheme, host, port | https://app-staging.example.test:443 | Phân biệt môi trường, virtual host và ranh giới được phép |
| Base path + route | /api/orders/{orderId} | Nhóm các tài nguyên động dưới một route |
| HTTP method | GET, POST, PATCH | Cùng đường dẫn nhưng quyền và tác động khác nhau |
| Vai trò hoặc danh tính | ANON, MEMBER, ADMIN | Endpoint có thể hiện ra theo phiên đăng nhập |
| Phiên bản triển khai | image digest, commit SHA | Route có thể tồn tại ở mã main nhưng chưa lên staging |
| Nguồn bằng chứng | Controller, OpenAPI, request log, ZAP | Tránh suy luận “có thật” chỉ từ một nguồn |
| Quyền tác động | Chỉ quan sát, GET an toàn, test POST có dữ liệu giả | Ngăn biến khám phá thành hoạt động gây thay đổi ngoài kế hoạch |

Ví dụ GET /api/orders/{id} với MEMBER và cùng route với ANON là **hai ca quyền khác nhau**; POST /api/orders là hành vi tạo dữ liệu, không được tự động gửi chỉ vì GET /api/orders được phép.

## 2. Những lý do thường khiến endpoint không xuất hiện trong UI

| Trường hợp | Ví dụ | Cách nhận diện đáng tin |
|---|---|---|
| API được JavaScript gọi ngầm | GET /api/profile khi màn hình hồ sơ tải | Quan sát Network của trình duyệt hoặc traffic qua ZAP |
| Route chỉ hoạt động sau khi đăng nhập | /api/orders, /api/me | Dùng tài khoản test đúng vai trò; kiểm tra session còn hợp lệ |
| Chức năng theo quyền | /api/admin/reports | Đối chiếu route, security policy và ma trận role |
| Webhook / callback | POST /api/integrations/callback | Từ hợp đồng tích hợp, controller hoặc API gateway |
| Endpoint chỉ dùng bởi mobile client | /api/mobile/sync | Đối chiếu mã client/hợp đồng API được phép kiểm tra |
| API không có liên kết HTML | /api/v2/export | Đọc đặc tả hoặc cấu hình route, tránh phụ thuộc crawler HTML |
| Route cũ còn được triển khai | /api/v1/orders | So sánh version đang chạy với cấu hình gateway và lịch sử phát hành |
| Trang lỗi/health/metrics | /health, /actuator/health | Kiểm tra cấu hình exposure và quyền, không mặc nhiên coi tất cả endpoint vận hành là public |
| Tên route được cấu hình hoặc dựng động | Routes theo feature flag, gateway rewrite | Xem bản cấu hình runtime đã áp dụng |
| Endpoint phục vụ file/API discovery | /.well-known/..., /openapi.json nếu được bật | Chỉ đọc tài nguyên được phê duyệt; đặc tả có thể khác thực tế |

**Đường dẫn bị ẩn khỏi menu không phải là kiểm soát truy cập.** Quyền phải được thực thi tại backend, gateway hoặc lớp bảo vệ thích hợp. Một người dùng có thể gọi API bằng một HTTP client khác dù nút tương ứng không xuất hiện trên giao diện.

Ở chiều ngược lại, một route tìm thấy trong mã không có nghĩa nó đã được triển khai: có thể nằm sau feature flag, thuộc profile khác, bị gateway chặn, được thay bằng phiên bản khác hoặc chỉ tồn tại trong test/development.

## 3. Hạn chế của khám phá chỉ dựa vào liên kết

Một spider truyền thống thường bắt đầu từ một hoặc nhiều URL, phân tích phản hồi có liên kết hoặc form rồi tiếp tục truy cập các URL tìm được. Cách này hữu ích nhưng phụ thuộc **điểm bắt đầu, loại nội dung, trạng thái đăng nhập và cơ chế render**.

Các khoảng trống điển hình:

1. **SPA và JavaScript:** UI tải dữ liệu bằng fetch/XHR khi có tương tác; chỉ tải HTML ban đầu có thể không kích hoạt yêu cầu đó.
2. **Điều kiện trạng thái:** nút “Xuất báo cáo” chỉ xuất hiện khi có dữ liệu, feature flag hoặc quyền phù hợp.
3. **Route không có liên kết:** webhook, task callback, endpoint chỉ dùng trong ứng dụng di động hoặc nội bộ.
4. **Phương thức khác GET:** một link tới /orders không cho biết POST, PUT, PATCH hoặc DELETE trên route liên quan.
5. **Auth và session:** khi hết phiên, crawler có thể chỉ thấy /login hoặc một SPA shell trả 200.
6. **API nhiều host:** trang web ở app.example.test có thể gọi API ở api.example.test; host API phải được khai báo rõ trong phạm vi.
7. **Hạn chế khám phá có chủ đích:** robots.txt, cấu hình crawler hoặc đường dẫn bị loại trừ có thể khiến một URL không được duyệt qua.

Điều này tạo ra hai khái niệm:

- **Observed surface:** những endpoint/phương thức đã thấy request thật trong một bối cảnh cụ thể.
- **Declared or implemented surface:** những route có trong source, đặc tả hoặc cấu hình, cần xác nhận tương ứng với bản triển khai.

Nhiệm vụ khám phá là đối chiếu hai tập này có kiểm soát, không mặc định coi tập thứ nhất đã đầy đủ.

## 4. Nguồn bằng chứng để nhận diện endpoint

### 4.1. Ma trận nguồn phát hiện

| Nguồn | Cung cấp điều gì? | Lợi ích | Giới hạn |
|---|---|---|---|
| Controller/route trong mã | Path template, method, handler | Nhìn được route không hiện UI | Có thể thuộc profile/branch chưa triển khai |
| Đặc tả OpenAPI | Paths, methods, parameters, auth schema | Dễ lập danh mục và nhập vào công cụ DAST | Có thể thiếu route hoặc mô tả sai bản chạy |
| API gateway/reverse proxy | Host, base path, rewrite, policy | Thấy đường đi từ ngoài vào dịch vụ | Không tự bảo đảm handler tồn tại hay phản hồi hợp lệ |
| Network tab / proxy traffic | URL, method, request/response thực | Xác nhận request đã được gửi ở một luồng sử dụng | Phụ thuộc hành vi được thực hiện và role |
| Log/tracing của ứng dụng | Route được gọi, status, service xử lý | Có thể thấy luồng không có trong giao diện | Phụ thuộc độ đầy đủ của log; phải bảo vệ dữ liệu nhạy cảm |
| JavaScript client code | Chuỗi URL, API client, lời gọi fetch/axios | Gợi ý route không có link HTML | Có thể là mock, dead code, biến runtime hoặc URL khác môi trường |
| Kết quả spider/ZAP | URL thực sự đã khám phá hoặc truy cập | Phản ánh góc nhìn của scanner | Thiếu role, tương tác, API không crawl được |
| Danh mục service/triển khai | Service và API theo môi trường | Đối chiếu phiên bản, chủ sở hữu | Không thay thế kiểm tra từng endpoint |

Một URL xuất hiện trong bundle JavaScript chỉ là **ứng viên**: nó có thể là URL test, feature đã bỏ, đường gọi đến bên thứ ba hoặc chỉ là hằng số không dùng. Đừng gọi nó là endpoint đang hoạt động khi chưa xác minh.

### 4.2. Kết hợp nhiều nguồn

~~~mermaid
flowchart TD
    A[Controller và route trong source] --> U[Danh mục ứng viên]
    B[OpenAPI / hợp đồng tích hợp] --> U
    C[Gateway / config triển khai] --> U
    D[Traffic UI / API client / log] --> U
    U --> V[Đối chiếu host, method, role, revision]
    V --> P{Đích trong phạm vi và được phép?}
    P -->|Có| T[Xác minh an toàn trên staging]
    P -->|Không / chưa rõ| H[Đánh dấu ngoài phạm vi hoặc blocked]
    T --> R[Danh mục endpoint và bằng chứng]
~~~

Hãy phân biệt **source candidate**, **deployed candidate**, **runtime confirmed**, **in scope** và **out of scope**. Ví dụ, một webhook bên thứ ba có thể xuất hiện trong controller nhưng được cấu hình chỉ cho mạng riêng; nếu chưa được cấp quyền vào mạng đó thì trạng thái phải là **BLOCKED**, không phải “không tồn tại”.

## 5. Đọc route từ mã nguồn: ví dụ Java/Spring

Giả sử ứng dụng có controller:

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    @GetMapping
    List<ReportSummary> listReports() {
        return reportService.list();
    }

    @GetMapping("/{id}")
    ReportDto getReport(@PathVariable UUID id) {
        return reportService.get(id);
    }

    @PostMapping("/export")
    ExportJob createExport(@RequestBody ExportRequest request) {
        return reportService.requestExport(request);
    }
}
~~~

Từ code, có ít nhất ba **route template** cần kiểm tra:

| Method | Route template | Đặc điểm |
|---|---|---|
| GET | /api/reports | Lấy danh sách |
| GET | /api/reports/{id} | Đối tượng động; cần xem phân quyền theo report ID |
| POST | /api/reports/export | Có thể tạo job/file; phải kiểm soát tác động |

Nếu UI chỉ gọi GET /api/reports, một crawler chỉ theo menu sẽ không thấy POST /api/reports/export. Nhưng để xác nhận endpoint đang chạy, còn phải xét:

- Class có được Spring quét và đăng ký ở profile hiện tại không?
- Ứng dụng có context path hoặc route rewrite tại gateway không?
- Security filter yêu cầu vai trò nào? Có CSRF/token hoặc API key không?
- Phiên bản container/commit staging có chứa controller không?
- Handler có bị feature flag tắt, hoặc có đường lỗi bắt mọi request không?

**Không suy ra route công khai chỉ từ annotation.** Kiểm tra SecurityFilterChain, method security, gateway và quyền tại service/repository. Một controller không có @PreAuthorize vẫn có thể được bảo vệ ở lớp khác; một controller có annotation cũng chưa chứng minh kiểm tra quyền theo từng đối tượng.

### 5.1. Phân biệt route template với endpoint cụ thể

Route /api/reports/{id} đại diện cho nhiều URL với ID khác nhau. Việc crawler quan sát /api/reports/111 chỉ xác nhận request tới **một đối tượng**. Kiểm thử BOLA/IDOR cần dữ liệu và tài khoản thử nghiệm có quan hệ sở hữu rõ ràng, ví dụ MEMBER_A đọc report A và MEMBER_B bị từ chối report A.

Đừng liệt kê mỗi ID thành một loại API khác nhau khi đo **bao phủ route**; nhưng khi đo **bao phủ phân quyền**, cần giữ đối tượng, role và kỳ vọng riêng.

### 5.2. Route ở framework khác

Ý tưởng tương tự áp dụng cho nhiều framework:

~~~javascript
// Express minh họa
app.get("/api/reports", listReports);
app.post("/api/reports/export", createExport);
~~~

~~~python
# Flask minh họa
@app.get("/api/reports")
def list_reports():
    return list_reports_for_user()
~~~

SAST có thể tìm những mẫu khai báo này, nhưng không nên chỉ **grep chuỗi /api/** rồi coi đã có đầy đủ danh mục. Route có thể được ghép từ router cấp cha, prefix, decorator, biến cấu hình hoặc module chưa nạp. Khi nguồn tĩnh không xác định được giá trị cuối, hãy lưu “route template chưa rõ” và đối chiếu tại runtime.

## 6. Đặc tả OpenAPI và hợp đồng API

OpenAPI thường ghi rõ **đường dẫn, phương thức, schema, tham số và security scheme**, giúp nhận diện endpoint không có liên kết HTML. Ví dụ đặc tả rút gọn:

~~~yaml
openapi: 3.0.3
info:
  title: Report API
  version: 1.0.0
paths:
  /api/reports:
    get:
      summary: List reports
      responses:
        "200":
          description: OK
  /api/reports/{id}:
    get:
      summary: Read a report
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: OK
  /api/reports/export:
    post:
      summary: Request an export job
      responses:
        "202":
          description: Accepted
~~~

Tệp này cung cấp **danh sách ứng viên** ngay cả khi UI không có nút Export. Tuy vậy:

- Spec có thể mô tả API tương lai nhưng chưa triển khai.
- Spec có thể đã cũ và thiếu route runtime.
- Phần security scheme không tự bảo đảm backend kiểm tra quyền đúng.
- Server/base URL trong spec có thể là môi trường sản xuất hoặc hệ thống ngoài phạm vi.
- Tham số path, query và body chỉ là mô tả; cần thêm dữ liệu thử phù hợp để gửi request hợp lệ.

**Cách dùng an toàn:** kiểm tra spec thuộc version nào, thay thế server URL bằng **đích staging đã được phê duyệt**, chọn phương thức được phép thử và dùng tài khoản test riêng. OWASP ZAP có khả năng nhập đặc tả API thông qua các thành phần hỗ trợ phù hợp; trước khi tự động hóa, kiểm tra phiên bản ZAP/add-on và cấu hình nhập spec mà nhóm đang dùng. Nhập spec giúp danh sách mục tiêu đầy đủ hơn, **không có nghĩa đã kiểm thử tất cả endpoint trong spec**.

### 6.1. So sánh declared với observed

Giả sử OpenAPI ghi GET /api/reports, GET /api/reports/{id} và POST /api/reports/export, nhưng History của ZAP chỉ có GET /api/reports. Có thể kết luận:

> GET /api/reports đã được quan sát trong phiên kiểm thử; hai route còn lại chưa có bằng chứng được truy cập.

Không thể kết luận “hai endpoint không tồn tại”, “hai endpoint có lỗ hổng” hoặc “đã kiểm thử ba endpoint” chỉ từ dữ liệu đó.

## 7. Tìm manh mối từ trình duyệt và mã client

### 7.1. Network traffic phản ánh hành vi thực

Khi dùng một trình duyệt test đã được cấu hình qua ZAP hoặc công cụ developer của trình duyệt:

1. Đăng nhập bằng **vai trò test** phù hợp.
2. Thực hiện các thao tác giao diện được phép, ví dụ xem danh sách, mở một bản ghi giả, áp bộ lọc.
3. Quan sát request fetch/XHR: method, host, URL, query, body và status.
4. Ghi lại route template, vai trò và chức năng kích hoạt.
5. Phân biệt request tới backend của mình với CDN, analytics, IdP hoặc nhà cung cấp bên thứ ba.

Một màn hình HTML có thể gọi nhiều API, một route API có thể được gọi từ nhiều màn hình, và một request có thể bị cache hoặc service worker xử lý. Cần biết **điểm quan sát** để không nhầm request đã gửi với dữ liệu chỉ được trả từ cache client.

### 7.2. Mã JavaScript và bundle

Có thể thấy trong source client:

~~~javascript
const API_BASE = "/api";

export async function loadOrders() {
  return fetch(API_BASE + "/orders");
}

export async function requestExport() {
  return fetch(API_BASE + "/reports/export", { method: "POST" });
}
~~~

Nếu UI không hiển thị nút Export cho MEMBER, function requestExport vẫn có thể nằm trong bundle. Đây là **manh mối** để đối chiếu route và policy, không phải bằng chứng MEMBER có thể gọi thành công. Một API bảo vệ đúng phải từ chối request không có quyền dù client biết URL.

Đối với bundle/minified code, tên biến có thể thay đổi, đường dẫn được dựng bằng template hoặc nhận từ cấu hình runtime; việc tìm chuỗi API không bảo đảm bao phủ. Không tự phát sinh request tới mọi URL xuất hiện trong bundle, nhất là endpoint gọi hệ thống đối tác hoặc chứa thao tác thay đổi trạng thái.

## 8. Khám phá qua gateway, log và thông tin triển khai

### 8.1. Gateway có thể làm khác route trong source

Ví dụ:

~~~text
Public route:  https://app-staging.example.test/service/reports/123
Gateway:       /service/reports/** -> report-service
Backend route: GET /api/reports/{id}
Rewrite:       /service/reports/123 -> /api/reports/123
~~~

Một rule SAST thấy /api/reports/{id}, nhưng DAST lại phải gửi request đến /service/reports/{id} trên host staging. Nếu chỉ so sánh chuỗi đường dẫn, sẽ tạo hai mục trông như khác nhau hoặc cho rằng endpoint chưa được triển khai. Cần giữ **ánh xạ từ route công khai tới route backend** cùng version.

### 8.2. Logs và tracing hỗ trợ xác minh

Log đã được kiểm soát truy cập có thể cung cấp route template, HTTP method, status, service ID, trace ID và thời điểm xử lý. Nếu log cho thấy POST /api/reports/export từng được gọi, đây là bằng chứng runtime **ở môi trường và giai đoạn log tương ứng**. Nó không chứng minh endpoint hiện còn hoạt động hoặc DAST đã kiểm thử nó.

Không dùng log production chứa cookie, token, PII hoặc body nhạy cảm làm danh sách chia sẻ công khai. Nên ưu tiên **route template đã chuẩn hóa và thống kê tổng hợp** khi lập inventory. Nếu thiếu quyền truy cập log, ghi rõ khoảng trống; không tự yêu cầu truy cập ngoài phạm vi.

## 9. Lập hồ sơ endpoint và xác minh trạng thái

Một quy trình hữu ích là quản lý từng route như một bản ghi có bằng chứng:

~~~yaml
asset_id: REPORT-SERVICE
environment: staging
deployment_revision: "<COMMIT_SHA>"
public_origin: "https://app-staging.example.test"
route_template: "/api/reports/export"
method: POST
sources:
  - "ReportController.createExport"
  - "OpenAPI v1"
observed_in_ui_navigation: false
observed_in_traffic: false
expected_roles:
  - ADMIN
required_test_data: "Synthetic export request"
allowed_operations:
  - "Review source/spec"
  - "Run isolated integration test with test data"
status: CANDIDATE
owner: team-reports
notes: "Do not invoke through an unrestricted spider"
~~~

Đây là **schema minh họa**, không phải cấu hình ZAP sẵn chạy. Mục sources cần ghi bằng chứng thật khi dùng trên dự án. Trường observed_in_traffic: false chỉ nói **chưa thấy trong dữ liệu thu được**, không khẳng định route chưa từng được gọi.

### 9.1. Bốn trạng thái cần phân biệt

| Trạng thái | Điều kiện | Hành động phù hợp |
|---|---|---|
| CANDIDATE | Xuất hiện trong source, spec hoặc config nhưng chưa xác minh runtime | Đối chiếu deployment, route và phạm vi |
| CONFIRMED | Có bằng chứng route tiếp nhận request ở môi trường/role ghi nhận | Ghi status/body và policy liên quan, chưa mặc định an toàn |
| BLOCKED | Thiếu quyền, session, môi trường hoặc dữ liệu test để xác minh | Giao owner xử lý; không khai báo đã kiểm thử |
| OUT_OF_SCOPE | Được loại trừ có chủ đích, có lý do và người phê duyệt | Không gửi request; giữ trong danh mục ranh giới khi cần |

Một phản hồi **401/403 riêng lẻ chưa chứng minh route cụ thể tồn tại**: gateway hoặc bộ lọc xác thực có thể từ chối request trước khi khớp route. Chỉ đánh dấu **CONFIRMED** khi có bằng chứng route thực sự được triển khai hoặc xử lý request (ví dụ route registry, handler log, hoặc response hợp lệ từ một tài khoản test có quyền). Cần lưu kết quả kiểm tra quyền **tách khỏi** trạng thái khám phá.

### 9.2. Các tín hiệu HTTP không đủ để kết luận một mình

| Quan sát | Có thể là gì? | Cần kiểm tra thêm |
|---|---|---|
| 200 OK | Nội dung API thật hoặc trang login/SPA shell | Content-Type, body, session, redirect chain |
| 301/302/307/308 | Redirect hợp lệ, login hoặc gateway rewrite | Location, phương thức sau redirect, host đích |
| 401 Unauthorized | Cần chứng thực hoặc token không hợp lệ | Tài khoản test, challenge, phiên đăng nhập |
| 403 Forbidden | Thiếu quyền hoặc WAF/proxy chặn | Chính sách role và nguồn response |
| 404 Not Found | Không có route, sai bản deploy hoặc chủ động che tài nguyên | Đối chiếu controller, route template, version và quyền |
| 405 Method Not Allowed | Route có thể không hỗ trợ method đang gọi | Xem Allow và thực tế của backend/proxy |
| 429 Too Many Requests | Bị giới hạn tần suất | Tham số quét, quota và thời điểm; tránh tăng tốc |
| 5xx | Lỗi server hoặc thành phần trung gian | Log đã kiểm soát, điều kiện tải, request đã được phép |

**Không coi 405 là lời mời thử tất cả method.** Một số method có thể tạo giao dịch, sửa hoặc xóa dữ liệu. Chỉ thử phương thức được nêu trong kế hoạch và có dữ liệu an toàn.

## 10. Quy trình khám phá endpoint theo nhiều nguồn

### Bước 1 — Cố định phạm vi kiểm thử

Xác nhận hostname, port, base path, môi trường, thời gian, quyền tác động, danh sách đích cấm và người phê duyệt. Nếu web frontend gọi API ở host khác, cần quyền riêng cho host API. Đối với endpoint có thể thay đổi dữ liệu, chưa có quyền **thử hành vi** thì trước tiên chỉ đọc đặc tả/mã hoặc thiết lập test tích hợp cô lập.

### Bước 2 — Thu thập route được khai báo

Lấy route từ mã source tại commit tương ứng bản triển khai, OpenAPI, gateway và tài liệu tích hợp. Ghi method, path template, source location, service owner, yêu cầu authentication/authorization dự kiến. Nếu chưa biết path cuối vì rewrite hoặc profile, đánh dấu cần xác minh.

### Bước 3 — Thu thập bề mặt đã quan sát

Dùng phiên test **anonymous** và các role được cấp để duyệt giao diện hợp lệ. Ghi các request/response thực từ ZAP/Network, bao gồm host, method, path, role, status, redirect và thời điểm. Nhập API spec vào ZAP khi phù hợp với cấu hình đã duyệt; cần kiểm tra công cụ có thực sự gửi request tới từng endpoint hay mới chỉ nhập mô tả.

### Bước 4 — Chuẩn hóa và loại bản ghi trùng

Chuẩn hóa route theo **method + public origin + base path + route template + deployment revision**. Không gộp GET và POST; không gộp API ở hai host; không đánh đồng /orders/123 với /orders/{id} khi chưa xác nhận mapping. Giữ kết quả riêng cho từng vai trò khi phân tích quyền.

### Bước 5 — Lập danh sách sai khác

| Nhóm | Điều tra tiếp |
|---|---|
| Có trong source/spec, chưa thấy trong traffic | Có thể là route ẩn UI, role hạn chế, feature flag, callback hoặc chưa triển khai |
| Có trong traffic, không thấy trong spec | Spec lỗi thời, route nội bộ, gateway rewrite hoặc host khác |
| Có trong UI, nhưng không thuộc source revision đang xem | Kiểm tra cache, bundle, deployment và API service khác |
| Có trong gateway, không thấy handler trong source | Rewrite tới module khác, route đã vô hiệu, fallback hoặc code thiếu phạm vi |
| Có trong source nhưng bị 404 runtime | Sai host/profile, chưa deploy, route bị disable hoặc 404 theo policy |

Danh sách sai khác là **công việc xác minh**, không phải danh sách lỗ hổng đã được xác nhận.

### Bước 6 — Xác minh những mục được phép

Với GET/HEAD đã được duyệt, chọn dữ liệu test an toàn và kiểm tra phản hồi. Với POST/PATCH/DELETE, ưu tiên xem hợp đồng, unit/integration test hoặc thử trên môi trường cô lập có kiểm soát tác động. Nếu cần authentication, xác minh role qua endpoint định danh, ví dụ GET /api/me, trước và trong đợt quét.

### Bước 7 — Đánh giá rủi ro và khoảng trống

Xếp ưu tiên cho route xử lý dữ liệu nhạy cảm, tác vụ quản trị, callback hoặc thay đổi trạng thái; xét quyền và tác động. Gắn các vấn đề **thiếu xác thực, thiếu phân quyền, lộ dữ liệu hoặc input nguy hiểm** với bằng chứng cụ thể. Tách endpoint **chưa thể kiểm tra** khỏi endpoint đã kiểm tra và không thấy lỗi.

## 11. Kết hợp Semgrep, CodeQL và ZAP

### 11.1. SAST giúp tìm dấu vết route

Semgrep có thể tạo **quy tắc so khớp cấu trúc** để xác định nơi khai báo controller hoặc API route. Ví dụ minh họa một rule Java tìm handler dùng @GetMapping:

~~~yaml
rules:
  - id: java-getmapping-inventory-review
    languages: [java]
    severity: INFO
    message: "Rà soát endpoint GET được khai báo tại controller này."
    pattern: |
      @GetMapping(...)
      $RET $METHOD(...) {
        ...
      }
~~~

**Giới hạn của ví dụ:** rule chỉ diễn tả một dạng cú pháp method. Nó có thể bỏ sót @RequestMapping(method=...), annotation kết hợp, class-level prefix, interface mapping, overload, route tạo động hoặc framework khác. Mục tiêu rule là **gợi ý vị trí source cần rà soát**, không phải xuất ra manifest đã hoàn chỉnh hoặc kết luận route có thể truy cập. Cần dùng fixture và kiểm tra hiệu lực cú pháp rule trên phiên bản Semgrep/ngôn ngữ thật.

CodeQL có thể truy vấn đặc tính AST, annotation, lời gọi và quan hệ liên hàm tùy mô hình Java/framework có sẵn. Cả hai công cụ có thể giúp điều tra **mã xử lý một endpoint**, ví dụ controller gọi service, lấy dữ liệu theo ID hay sử dụng query/command/file API nhạy cảm.

### 11.2. DAST xác minh hành vi của bản đang chạy

ZAP có thể thu thập traffic proxy, spider hoặc kiểm thử endpoint theo context và quyền được cấp. Với API, nhập OpenAPI và request mẫu có thể cải thiện phạm vi so với chỉ dò link HTML. Tuy nhiên:

- Spider không tự biết mọi role, đối tượng test, trạng thái nghiệp vụ và điều kiện gọi.
- Import spec không chứng minh request đã đến backend.
- Active scan có thể tác động tới dữ liệu; cần giới hạn phương thức và chức năng.
- Request trong ZAP History có thể là trang login sau khi session hết hạn hoặc request được gateway trả về.
- Không nên bật tìm kiếm đường dẫn hàng loạt/dò từ điển không giới hạn khi chưa có phạm vi và quyền cụ thể.

**Kết hợp hiệu quả:** SAST gợi ý những route/đường xử lý có khả năng tồn tại; OpenAPI/gateway xác định hợp đồng và đường công khai; ZAP giúp xác minh một số route trên bản chạy; review và test phân quyền cung cấp bằng chứng mức ảnh hưởng.

### 11.3. Ví dụ xác minh GET thuộc phạm vi

Ví dụ dưới đây chỉ dùng domain giả định để minh họa quan sát phản hồi một URL **đã được phê duyệt**:

~~~bash
curl --silent --show-error --include \
  "https://app-staging.example.test/api/reports"
~~~

Không mặc định tự theo redirect sang host khác. Khi endpoint yêu cầu xác thực, dùng cơ chế cấp credential test an toàn và che token/cookie trong mọi log. Không dùng mã 200 đơn lẻ để đánh dấu “đã kiểm thử thành công”.

## 12. Phát hiện endpoint không đồng nghĩa phát hiện lỗ hổng

### 12.1. Các tình huống cần phân loại cẩn thận

| Quan sát | Kết luận sơ bộ hợp lý | Không nên kết luận |
|---|---|---|
| /api/admin/export không có nút trên UI MEMBER | Route có thể được thiết kế chỉ cho admin | “Có backdoor” |
| Endpoint trả 401 khi anonymous | Có một rào chắn chứng thực ở trường hợp kiểm tra | “Tất cả phân quyền đã đúng” |
| Endpoint trả 200 cho MEMBER đã đăng nhập | Có phản hồi thành công trong context đó | “Mọi MEMBER đều được phép xem mọi dữ liệu” |
| Route controller có trong commit mới nhưng staging trả 404 | Chưa chứng minh route triển khai đúng | “Endpoint không tồn tại ở mọi môi trường” |
| Response là HTML login sau redirect | Session/crawler có thể đã mất auth | “API trả đúng dữ liệu 200” |
| /actuator/health có thể gọi | Có endpoint health được công bố ở phạm vi đã thấy | “Đã lộ thông tin nguy hiểm” nếu chỉ thấy trạng thái tối thiểu |
| POST /api/reports/export có trong spec | Có hợp đồng về thao tác tạo export | “Được phép gửi POST tự động lên production” |

Nếu một endpoint thực sự trả dữ liệu tài khoản khác khi user không có quyền, đó có thể là **BOLA/IDOR**. Cần chứng minh quan hệ sở hữu, đúng tài khoản test, response thực và policy. Nếu chỉ phát hiện URL không có trong menu, chưa có finding bảo mật để xác nhận.

### 12.2. Ưu tiên rủi ro dựa vào gì?

Ưu tiên xác minh thường cao hơn với:

- Route quản trị, cấu hình, export hoặc dữ liệu cá nhân.
- API có phương thức ghi/xóa hoặc tác động tài chính.
- Webhook nhận dữ liệu từ ngoài hoặc endpoint upload/deserialize.
- Route phiên bản cũ nhưng vẫn có lưu lượng, vì có thể bị thiếu kiểm soát tương đương bản mới.
- Giao diện yêu cầu xác thực/phân quyền phức tạp hoặc nhiều tenant.

Tuy nhiên, **tên đường dẫn không quyết định severity**. Một endpoint /admin không chắc khai thác được; một endpoint tên /data có thể chứa tài liệu nhạy cảm. Chỉ gắn mức độ dựa trên tác động và bằng chứng.

## 13. Đo mức bao phủ và đưa khám phá vào CI/CD

### 13.1. Đừng đo bằng số URL crawler đếm được

Với danh sách route được phê duyệt, có thể theo dõi:

~~~text
Route discovery coverage =
  Số route + method trong phạm vi có bằng chứng runtime
  / Tổng số route + method đã xác nhận thuộc bản triển khai và phạm vi

Authorization coverage =
  Số ca endpoint + method + role + test object đã thực hiện có bằng chứng
  / Tổng số ca phân quyền được phê duyệt
~~~

Phải công khai **cách xác định mẫu số**. Nếu danh mục route chưa đầy đủ, chỉ số coverage cũng chưa đầy đủ. Nhiều URL động của cùng một route không đồng nghĩa nhiều endpoint khác nhau; ngược lại, cùng URL với GET/POST hoặc vai trò khác nhau không được gộp thành một ca phân quyền.

Ví dụ có 12 cặp route/method trong phạm vi, ZAP và test API có bằng chứng runtime cho 8 cặp, hai cặp còn thiếu role ADMIN và hai cặp chưa triển khai trên staging:

- Không nên báo “12/12 đã kiểm thử”.
- Cần xác nhận **10 hay 12** là mẫu số hợp lệ của **bản triển khai hiện tại**, và giải thích hai route chưa triển khai.
- Với hai route bị thiếu role, ghi **BLOCKED** cùng owner để bổ sung tài khoản/điều kiện kiểm tra.
- Trong tám cặp có bằng chứng, phân biệt request đã chạy và **kiểm tra bảo mật đã thực hiện**.

### 13.2. Quy trình CI/CD minh họa

~~~mermaid
flowchart TD
    A[Pull request / release] --> B[Thu danh mục route từ source và spec]
    B --> C[Đối chiếu route và gateway với bản triển khai]
    C --> D[So sánh route mới, thay đổi, bị bỏ]
    D --> E[Deploy staging và fixture]
    E --> F[DAST và API test theo allowlist/role]
    F --> G[Đối chiếu actual traffic và expected routes]
    G --> H[Triage: confirmed, blocked, out of scope]
    H --> I[Báo coverage và review rủi ro]
~~~

Một pipeline hữu ích có thể:

1. Thu danh sách route tại đúng commit/release và lưu manifest có phiên bản.
2. So sánh với manifest lần trước để nhận ra **route mới hoặc thay đổi method/policy**.
3. Rà soát route mới trước khi đưa vào allowlist DAST, đặc biệt với hành vi thay đổi dữ liệu.
4. Chạy kiểm tra anonymous và authenticated với tài khoản staging đã cấp, xác minh session còn hiệu lực.
5. Lưu actual request coverage theo method, path template, role và status.
6. Báo sai khác giữa spec/source và runtime; route thiếu dữ liệu hoặc thiếu quyền phải có trạng thái blocked.
7. Chỉ áp ngưỡng chặn release theo **chính sách đã thống nhất**, không xem mọi route không có trong UI là lỗi.

### 13.3. Gợi ý cấu trúc hồ sơ theo phiên bản

~~~yaml
inventory_id: attack-surface-checkout-staging
revision: "<COMMIT_SHA>"
environment: staging
origin: "https://app-staging.example.test"
routes:
  - method: GET
    path: "/api/reports"
    source: "source+openapi"
    discovered_by: "proxy-history"
    verification: CONFIRMED
    roles_tested: [MEMBER]
  - method: POST
    path: "/api/reports/export"
    source: "source+openapi"
    discovered_by: "source-review"
    verification: BLOCKED
    reason: "Requires isolated test job and admin test identity"
    owner: team-reports
  - method: GET
    path: "/api/reports/{id}"
    source: "openapi"
    verification: CANDIDATE
    reason: "Requires synthetic report object"
~~~

Đây là ví dụ về **inventory**, không phải tệp cấu hình ZAP trực tiếp. Các nhãn trong báo cáo phải có ý nghĩa được nhóm định nghĩa rõ ràng; đừng biến việc crawler ghi một URL thành khẳng định “an toàn”.

## 14. Bài thực hành: khám phá endpoint ngoài menu

**Bối cảnh:** Nhóm quản lý hệ thống báo cáo trên staging. UI của MEMBER chỉ có trang /reports và nút xem chi tiết; vai trò ADMIN có chức năng xuất báo cáo. Nhóm có source code, một bản OpenAPI rút gọn, tài khoản test MEMBER/ADMIN, và quyền kiểm thử GET an toàn trong phạm vi. POST chỉ được thử qua integration test với dữ liệu giả.

### Dữ liệu ban đầu

**Các request quan sát từ UI với MEMBER:**

~~~text
GET /reports                -> 200 HTML
GET /api/reports            -> 200 JSON
GET /api/reports/REPORT-A   -> 200 JSON
~~~

**Khai báo trong controller:**

~~~java
@RequestMapping("/api/reports")
class ReportController {
    @GetMapping
    Object list() { return service.list(); }

    @GetMapping("/{id}")
    Object detail(@PathVariable String id) { return service.detail(id); }

    @PostMapping("/export")
    Object export() { return service.scheduleExport(); }
}
~~~

**OpenAPI còn ghi thêm:**

~~~text
GET  /api/reports
GET  /api/reports/{id}
POST /api/reports/export
GET  /api/v1/reports/archive
~~~

**Cấu hình gateway được nhóm cung cấp:** /api/v1/reports/** chỉ được bật trên một profile cũ, nhưng chưa xác nhận có bật ở staging hiện tại.

### Nhiệm vụ

1. Lập bảng tổng hợp **method + route**, nguồn bằng chứng và trạng thái khám phá. Endpoint nào không xuất hiện trong điều hướng MEMBER?
2. Phân biệt điều gì **đã quan sát**, điều gì **chỉ có trong source/spec** và điều gì **cần đối chiếu cấu hình phiên bản**.
3. Với POST /api/reports/export, thiết kế phép xác minh an toàn đúng ràng buộc đã cấp; không gửi POST từ crawler tự do.
4. Dùng tài khoản ADMIN test để xác minh theo kế hoạch những chức năng dành cho admin. Nêu cách nhận biết session bị hết hạn trước khi đọc kết quả.
5. Nêu ít nhất hai tình huống **false positive trong kết luận khám phá** và hai khoảng trống mà spider có thể bỏ sót.
6. Đề xuất những trường inventory cần lưu cùng CI để sau này biết route mới được thêm, thay đổi hoặc đã gỡ.

### Gợi ý đáp án

| Method + route | Bằng chứng | Trạng thái ban đầu hợp lý |
|---|---|---|
| GET /api/reports | UI traffic, controller, OpenAPI | CONFIRMED với MEMBER trong bản staging đã xem |
| GET /api/reports/{id} | UI traffic một ID, controller, OpenAPI | CONFIRMED với REPORT-A; quyền ID khác cần test riêng |
| POST /api/reports/export | Controller, OpenAPI; chưa thấy trong traffic MEMBER | CANDIDATE; cần integration test có phê duyệt và role phù hợp |
| GET /api/v1/reports/archive | OpenAPI, ghi chú profile cũ | CANDIDATE; cần xác minh profile trước khi khẳng định đã triển khai |

Hai mục không được quan sát qua UI MEMBER là **POST /api/reports/export** và **GET /api/v1/reports/archive**. Chúng không tự trở thành lỗ hổng. Ví dụ false positive: coi 200 HTML của trang login là response API hoặc coi route ghi trong OpenAPI cũ là đang hoạt động ở staging. Ví dụ khoảng trống: thiếu POST do crawler chỉ theo link GET, và thiếu route dành cho ADMIN do session MEMBER không đủ quyền.

Với POST export, ưu tiên **integration test có dữ liệu giả và điều kiện quan sát job**. Trước bất kỳ phép thử có xác thực nào, xác minh /api/me hoặc một dấu hiệu danh tính tin cậy; sau khi mất session, đánh dấu các request tiếp theo là **chưa kiểm tra với role dự kiến**.

### Tiêu chí hoàn thành

- Có danh mục theo route template, method, host/môi trường, role và nguồn bằng chứng.
- Phân biệt **CANDIDATE / CONFIRMED / BLOCKED / OUT_OF_SCOPE** và có lý do cho trạng thái.
- Không suy từ “không có link” thành “không được bảo vệ”.
- Có ít nhất một ca kiểm tra xác thực và một ca phân quyền theo đối tượng bằng dữ liệu giả.
- Báo phần thiếu bao phủ và cách đưa route mới vào kiểm thử CI/CD.

## 15. Checklist khi hoàn thành khám phá bề mặt

- [ ] Đã ghi ranh giới hostname, environment, phương thức và quyền tác động được cho phép.
- [ ] Đã đối chiếu route từ source, OpenAPI và cấu hình gateway theo đúng revision.
- [ ] Đã thu traffic từ UI trong các vai trò test phù hợp, có kiểm tra trạng thái login.
- [ ] Đã tách URL công khai của ứng dụng khỏi IdP, CDN, analytics và hệ thống bên thứ ba.
- [ ] Đã chuẩn hóa route động thành template mà không làm mất thông tin method và role.
- [ ] Đã xem các route chỉ gọi từ JavaScript, mobile, webhook, tác vụ nền hoặc profile riêng.
- [ ] Đã xác minh candidate được triển khai trước khi gọi runtime confirmed.
- [ ] Đã đọc chuỗi redirect, body và nguồn response, không suy chỉ từ status 200/404/405.
- [ ] Đã lên kế hoạch riêng cho POST/PATCH/DELETE có tác động và dữ liệu giả.
- [ ] Đã kiểm tra phân quyền theo user/tenant/object khi cần.
- [ ] Đã lưu route còn thiếu role, dữ liệu, môi trường hoặc quyền dưới trạng thái blocked.
- [ ] Đã liên kết endpoint với owner, commit/image version và rule SAST/DAST liên quan.
- [ ] Đã lưu mức bao phủ, kết quả và bằng chứng có che secret để dùng trong CI/CD.

## Tổng kết

Một endpoint không xuất hiện trong điều hướng có thể là API JavaScript, chức năng theo vai trò, webhook, route vận hành, phiên bản cũ hoặc đường xử lý không có liên kết HTML. Để khám phá bề mặt đúng cách, hãy **đối chiếu route trong source, OpenAPI, gateway, lưu lượng thực và bằng chứng triển khai**, rồi xác minh trong phạm vi được phép. Phát hiện được route chỉ là bước đầu: bảo mật còn phụ thuộc **xác thực, phân quyền theo tài nguyên, đầu vào, phương thức và tác động**. Semgrep/CodeQL giúp tìm cấu trúc và luồng mã; OWASP ZAP giúp quan sát ứng dụng chạy; inventory có phiên bản và coverage theo vai trò/method giúp đưa cả hai vào CI/CD mà không nhầm “crawler không thấy” với “endpoint không tồn tại” hay “không có lỗ hổng”.
