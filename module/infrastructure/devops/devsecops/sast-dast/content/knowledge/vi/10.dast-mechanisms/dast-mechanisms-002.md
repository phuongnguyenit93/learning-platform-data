# Các bước khám phá, thu thập, phân tích thụ động và quét chủ động

## 1. DAST hoạt động như thế nào khi ứng dụng đã chạy?

Trong một dự án web, nhóm phát triển có mã nguồn của API, cấu hình CI/CD và môi trường staging đang chạy. Khi kiểm tra bằng **SAST**, Semgrep hoặc CodeQL có thể phân tích cách lập trình viên xử lý dữ liệu trong source code. Nhưng các công cụ này không tự chứng minh được phản hồi mà một người dùng thật nhận từ URL công khai, cấu hình cookie đang áp dụng hoặc hành vi của WAF/API gateway.

**DAST (Dynamic Application Security Testing)** tiếp cận theo hướng khác: **tương tác với một ứng dụng đang chạy**, quan sát các trao đổi HTTP và thực hiện những kiểm tra phù hợp để tìm dấu hiệu bất thường. Điểm mạnh là đánh giá hành vi tại đường truy cập được kiểm thử; điểm hạn chế là công cụ chỉ có thể quan sát những endpoint, trạng thái và luồng mà nó thực sự đi tới.

Bài học thuộc chương **Cơ chế DAST** của module **DEVSECOPS_SAST_DAST**, vốn hướng dẫn phân biệt SAST với DAST, chọn kỹ thuật phát hiện lỗ hổng trong mã nguồn và ứng dụng đang chạy, đọc/xác minh kết quả, xử lý false positive và đưa Semgrep, CodeQL, OWASP ZAP vào CI/CD.

Một quy trình DAST thường có các giai đoạn:

1. **Chuẩn bị phạm vi và trạng thái an toàn** để không kiểm thử nhầm hệ thống hoặc gây tác dụng phụ ngoài ý muốn.
2. **Khám phá (discovery)** các trang, API, đường dẫn, tham số và luồng nghiệp vụ có thể truy cập.
3. **Thu thập (collection)** request/response cùng ngữ cảnh phiên, vai trò, redirect và thông tin định tuyến.
4. **Phân tích thụ động (passive analysis)** trên lưu lượng đã quan sát, không chủ động đưa payload kiểm tra tấn công vào ứng dụng.
5. **Quét chủ động (active scanning)** gửi request thử nghiệm do scanner tạo/biến đổi để kiểm tra một số loại lỗ hổng trong phạm vi được phê duyệt.
6. **Xác minh, triage, sửa và kiểm tra lại** trước khi kết luận hoặc áp dụng release gate.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích sự khác nhau giữa **khám phá**, **thu thập lưu lượng**, **passive scan** và **active scan**.
- Phân biệt **số URL tìm được** với **độ bao phủ phương thức, tham số, vai trò và trạng thái nghiệp vụ**.
- Tạo kế hoạch kiểm thử staging với tài khoản thử nghiệm, ranh giới scope và điều kiện dừng an toàn.
- Hiểu cách **OWASP ZAP** quan sát traffic và tổ chức spider, passive scan, active scan; chọn phương thức phù hợp với API.
- Đọc cảnh báo có kèm bằng chứng request/response, đối chiếu WAF/gateway và xác minh false positive.
- Thiết kế pipeline kết hợp **SAST ở source** và **DAST ở môi trường đã triển khai** mà không đánh đồng “scanner chạy xong” với “đã kiểm tra đầy đủ”.

## 2. Sơ đồ tổng thể chu trình DAST

```mermaid
flowchart TD
    A["Phê duyệt scope, tài khoản và guardrails"] --> B["Khám phá: URL, API, route, workflow"]
    B --> C["Thu thập: request, response, context, session"]
    C --> D["Phân tích thụ động trên thông điệp"]
    D --> E{"Có được phép active scan?"}
    E -- "Chưa" --> F["Báo cáo passive + khoảng trống coverage"]
    E -- "Có" --> G["Quét chủ động có giới hạn và giám sát"]
    G --> H["Xác minh findings + đối chiếu log"]
    F --> H
    H --> I["Sửa lỗi, kiểm thử hồi quy, scan lại"]
    I --> J["Ghi phạm vi và kết luận"]
```

Sơ đồ là **quy trình kiểm thử có trách nhiệm**, không phải tuyên bố rằng mỗi công cụ sẽ tự thực hiện tuần tự tất cả các bước này. Ví dụ, ZAP có thể thực hiện passive analysis song song khi thu thập traffic; một API scan dựa trên OpenAPI có thể có cách khám phá khác spider một website HTML.

### 2.1. Bốn giai đoạn chính không đồng nghĩa nhau

| Giai đoạn | Đầu vào | Công cụ/hành động điển hình | Kết quả chính | Rủi ro vận hành |
|---|---|---|---|---|
**Khám phá** | Base URL, link, sitemap, OpenAPI, browser session | Traditional Spider, AJAX Spider, import API definition, duyệt thủ công | Danh sách endpoint/route và tham số có thể thử | Crawl có thể gửi HTTP request, kích hoạt nhánh ứng dụng. |
**Thu thập** | Lưu lượng do người dùng hoặc công cụ tạo | Intercepting proxy, HTTP history, browser/API client | Request/response và ngữ cảnh có bằng chứng | Có thể lưu cookie, token, PII trong lịch sử/báo cáo. |
**Phân tích thụ động** | Thông điệp HTTP đã đi qua công cụ | Passive scanning rules của ZAP | Alert từ header, cookie, nội dung phản hồi hoặc dấu hiệu khác | Rule thụ động không tự gửi payload tấn công, nhưng lưu lượng **tạo bởi giai đoạn khác** vẫn có tác động. |
**Quét chủ động** | URL, method, tham số, session, scope đã chọn | ZAP Active Scan và kiểm thử API có kiểm soát | Bằng chứng phản ứng với các input thử nghiệm | Có thể thay đổi dữ liệu, gây tải, lock, email/SMS, lỗi hoặc gián đoạn. |

**Lưu ý quan trọng:** “Passive scan không tạo request tấn công mới” **không có nghĩa** “toàn bộ quy trình baseline/spider không gửi request”. Hoạt động khám phá vẫn truy cập ứng dụng; endpoint được thiết kế kém có thể tạo tác dụng phụ ngay cả khi được gọi bằng GET.

## 3. Bước 0 — Thiết lập điều kiện quét an toàn

Trước khi khám phá hoặc gửi bất kỳ request thử nghiệm nào, cần có một **scan plan**. Chỉ quét hệ thống/môi trường đã được chủ sở hữu cho phép; môi trường ví dụ trong tài liệu là staging riêng với dữ liệu giả.

### 3.1. Những thông tin phải xác định

| Thông tin | Ví dụ minh họa | Lý do |
|---|---|---|
`environment` | `staging` | Tránh gửi scan đến production do lỗi DNS/config. |
`base_url` | `https://staging.example.test` | Giới hạn điểm vào được phê duyệt. |
`scope` | `/app/**`, `/api/v1/**` | Tránh spider theo link sang bên thứ ba hay admin site. |
`excluded_actions` | Gửi email thật, tạo thanh toán, xóa tài nguyên | Tránh thay đổi trạng thái nguy hiểm. |
`scan_mode` | Passive/baseline, authenticated API scan, active có chọn lọc | Xác định mức tải và quyền thử nghiệm. |
`test_accounts` | Viewer, Editor, Admin thử nghiệm | Đánh giá luồng theo vai trò; không dùng tài khoản thật. |
`max_load` | Request budget, concurrency, timeout được phê duyệt | Bảo vệ năng lực target và dịch vụ phụ thuộc. |
`monitoring` | Log WAF/gateway/app, p95, 5xx, queue | Phát hiện quét gây tác động ngoài ý muốn. |
`kill_switch` | Hủy job scanner, chặn riêng nguồn scan khi cần | Dừng nhanh nếu phát sinh sự cố. |
`build_id` | Commit, image tag, phiên bản deploy | Đối chiếu finding với source đã phân tích SAST. |

Các ngưỡng phải dựa trên khả năng của hệ thống và baseline, **không có con số request/s an toàn cho mọi ứng dụng**.

### 3.2. Dữ liệu và dịch vụ phụ thuộc

Với active scan, nên có:

- Cơ sở dữ liệu staging có fixture có thể phục hồi, không chứa dữ liệu người dùng thật.
- Hệ thống email, SMS, thanh toán, webhook được thay bằng **sandbox/mock** khi phù hợp.
- Các endpoint có thể xóa dữ liệu, gửi lệnh thật, thực hiện thanh toán hoặc thay đổi phân quyền được **loại trừ khỏi scan tổng quát** và thay bằng bài kiểm thử chuyên biệt có kiểm soát.
- Tài khoản test với đúng role, hạn dùng token phù hợp và người sở hữu có thể thu hồi.
- Điều kiện dừng khi tăng 5xx, latency, hàng đợi, tác dụng phụ hoặc vượt thời gian/tải được duyệt.

**Không tự ý vô hiệu hóa WAF, rate limit, auth hoặc đi đường mạng nội bộ để “quét sâu hơn”.** Nếu cần so sánh với/không có một lớp kiểm soát, bộ phận vận hành phải bố trí một môi trường kiểm thử riêng và ghi rõ khác biệt giữa các kết quả.

## 4. Bước 1 — Khám phá bề mặt ứng dụng

**Khám phá (discovery)** là tìm nơi scanner có thể gửi request: trang HTML, endpoint REST, form, đường dẫn động, method HTTP, tham số query/body và các route chỉ tồn tại sau khi đăng nhập.

Một ứng dụng có thể cung cấp rất nhiều bề mặt khác nhau:

- Website nhiều trang với HTML link, form và redirect.
- Single-Page Application (SPA) có JavaScript gọi API sau khi load.
- REST API có tài liệu **OpenAPI** và endpoint không được liên kết từ HTML.
- GraphQL với schema, operation và field-level authorization.
- Các route theo phiên bản `/api/v1`, `/api/v2`, miền phụ hoặc cổng khác.
- Luồng phụ thuộc trạng thái: tạo giỏ hàng → xác nhận → thanh toán thử → xem đơn.

### 4.1. Khám phá bằng đường dẫn và liên kết HTML

**Traditional Spider** thường bắt đầu từ URL và lần theo những liên kết/cấu trúc mà nó nhận diện. Nó có thể tìm:

```text
https://staging.example.test/
  /login
  /products
  /products/42
  /account
  /api/v1/items?category=books
```

Nhưng spider không đảm bảo khám phá được các trang chỉ xuất hiện sau tương tác JavaScript, những form cần token đúng, luồng có nhiều bước hoặc URL chỉ tồn tại trong API spec.

**Trang được khám phá** không đồng nghĩa trang đã được kiểm tra **trong phiên người dùng có quyền**. Nếu spider bị redirect tới `/login`, nó có thể lặp lại trang đăng nhập mà chưa đi vào chức năng nghiệp vụ.

### 4.2. Khám phá ứng dụng nhiều JavaScript

Với SPA, nhiều route/endpoint chỉ được gọi khi người dùng nhấn nút, chọn tab hoặc mở một component. Một **AJAX Spider/browser-based exploration** có thể thực thi JavaScript và ghi lại lưu lượng phát sinh trong trình duyệt, tùy công cụ/phiên bản.

Nhược điểm:

- Tốn tài nguyên và thời gian hơn so với crawl HTML thông thường.
- Có thể bị chặn bởi captcha, bot protection, navigation phức tạp.
- Có nguy cơ kích hoạt thao tác thật (gửi form, tạo đơn thử) nếu không giới hạn.
- Vẫn có thể bỏ sót trạng thái cần tài khoản có role khác, dữ liệu đặc biệt hoặc nhiều bước.

Vì vậy nên kết hợp **duyệt luồng nghiệp vụ có chủ đích** với import API definition, thay vì hy vọng một spider tự tìm toàn bộ.

### 4.3. Khám phá bằng OpenAPI

Một API có đặc tả OpenAPI có thể mô tả các endpoint và method ví dụ:

```yaml
# Ví dụ trích từ một mô tả OpenAPI rút gọn.
paths:
  /api/v1/orders:
    get:
      summary: List orders
    post:
      summary: Create a test order
  /api/v1/orders/{orderId}:
    get:
      summary: Get one order
```

Import OpenAPI giúp scanner biết các method/path và một phần schema tham số, kể cả khi website không dẫn tới URL tương ứng. Nhưng **spec không phải bằng chứng runtime**: có route mới chưa cập nhật spec, route cũ đã tắt, security scheme không được cấu hình trong scanner hoặc tham số không có dữ liệu mẫu hợp lệ.

Các trường hợp có side effect, như `POST /api/v1/orders`, phải được kiểm soát riêng; không mặc định mọi endpoint trong OpenAPI đều thích hợp để active scan.

### 4.4. Khám phá dựa trên vai trò và trạng thái

Giả sử một ứng dụng có ba vai trò:

| Vai trò | Có thể truy cập hợp lệ | Bề mặt khó thấy nếu thiếu role |
|---|---|---|
Guest | Đăng nhập, xem catalog công khai | Quản lý hồ sơ và đơn cá nhân. |
Customer | Giỏ hàng, lịch sử đơn, sửa thông tin cá nhân | Báo cáo và chức năng quản trị. |
Admin thử nghiệm | Quản lý danh mục, báo cáo nội bộ | Các endpoint chỉ mở với admin. |

Quét bằng một tài khoản Guest sẽ không bao phủ các chức năng chỉ dành cho Customer/Admin. Ngay cả một tài khoản Admin cũng **không thay thế** việc kiểm tra quyền giữa hai tài khoản Customer hoặc giữa hai tenant.

### 4.5. Độ bao phủ không chỉ là số URL

Có thể biểu diễn đơn vị kiểm thử bằng bộ:

`(environment, host, path, method, parameter, role, application_state)`

Ví dụ cùng một URL `/api/v1/orders/42` nhưng:

- Customer A có quyền xem đơn của mình.
- Customer B không được xem đơn đó.
- Admin có thể xem tùy chính sách.
- Đơn ở trạng thái `PAID` không được sửa như đơn `DRAFT`.

Scanner tìm thấy URL **không chứng minh** các điều kiện phân quyền, vai trò và trạng thái đã được kiểm tra.

## 5. Bước 2 — Thu thập request/response và ngữ cảnh

Sau khi biết các điểm vào, scanner cần **bằng chứng HTTP thực tế**. Với công cụ proxy như ZAP, có thể cho browser/API client đi qua proxy để quan sát request và response; công cụ cũng ghi lịch sử những request do chính nó gửi khi spider/active scan.

```mermaid
flowchart LR
    U["Trình duyệt/API client"] --> Z["ZAP proxy / HTTP history"]
    Z --> E["HTTPS staging entry point"]
    E --> G["WAF / gateway / reverse proxy"]
    G --> A["Ứng dụng + service"]
    Z -. "Bản ghi request-response" .-> P["Passive rules + bằng chứng"]
```

### 5.1. Cần thu thập những gì?

| Dữ liệu | Ý nghĩa |
|---|---|
HTTP method, scheme, host, path, query | Xác định endpoint được gọi thực tế. |
Request body, Content-Type, tham số | Biết input nào có thể phân tích/thử nghiệm. |
Status code và response body | Phản hồi của điểm vào mà scanner quan sát. |
Response headers, Set-Cookie, redirect chain | Gợi ý cấu hình HTTP, session và chính sách bảo vệ. |
Vai trò, phiên và authentication context | Phân biệt request chưa đăng nhập và request trong phiên hợp lệ. |
Thời điểm, độ trễ, request/trace ID | Tương quan với log proxy/gateway/service. |
Build/version, environment, scan ID | Liên kết dữ liệu runtime với bản deploy và báo cáo SAST. |
Nguồn gốc request | Do duyệt thủ công, spider, imported API hay active scan tạo. |

Một request/response minh họa, **đã thay mọi thông tin thật bằng giá trị giả**:

```http
GET /api/v1/profile HTTP/1.1
Host: staging.example.test
Accept: application/json
Authorization: Bearer <redacted-test-token>
X-Request-ID: stg-req-104

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"test-user-17","displayName":"Demo User"}
```

Một bản ghi như vậy có thể giúp xác minh endpoint trả JSON, nhưng chưa kiểm tra được lỗi phân quyền tài nguyên khác hay những hành vi xảy ra khi gửi input bất thường.

### 5.2. Phiên xác thực và CSRF

DAST dễ bỏ sót phần lớn ứng dụng nếu dùng sai phiên hoặc token:

1. Scanner cần cơ chế đăng nhập phù hợp với app: cookie/session, Bearer token, OAuth2/OIDC hoặc flow khác.
2. Phải biết **khi nào session hết hạn**, token refresh ở đâu và dấu hiệu login thành công/thất bại.
3. Form state-changing có thể yêu cầu CSRF token hợp lệ; scan không tái tạo đúng token có thể chỉ nhận `403`.
4. Không để scanner vô tình quét link logout hoặc các action thay đổi mật khẩu rồi làm mất session.
5. Dùng các tài khoản test khác nhau để đánh giá phạm vi vai trò, không chia sẻ cùng một token và gọi đó là test phân quyền.

Một phản hồi `401` hoặc redirect tới trang login chỉ cho biết **request cụ thể chưa vào đúng phần chức năng sau xác thực**, không đủ để kết luận endpoint phía trong an toàn.

### 5.3. Bảo vệ dữ liệu được thu thập

Lịch sử HTTP của DAST có thể chứa cookie, token, dữ liệu người dùng, PII và payload kiểm thử. Khi lưu file session, HTML/JSON/SARIF hoặc log:

- Dùng **tài khoản và dữ liệu giả** trên staging.
- Giới hạn quyền truy cập và thời hạn lưu; mã hóa dữ liệu khi cần.
- Xóa/ẩn `Authorization`, `Cookie`, secret, số định danh và body nhạy cảm khỏi báo cáo chia sẻ.
- Không đưa token thật vào repository, tham số dòng lệnh hoặc CI artifact công khai.
- Giữ một kho bằng chứng nội bộ có quyền hạn phù hợp nếu cần phân tích sâu; bản đưa vào ticket phải được làm sạch.

Không nên bật log toàn bộ request body trên production chỉ để hỗ trợ scan.

## 6. Bước 3 — Phân tích thụ động (passive analysis)

**Passive scanning** xem xét những thông điệp HTTP đã thu thập để nhận ra các dấu hiệu bảo mật. Quy tắc thụ động trong ZAP thường không **tạo thêm request mang payload tấn công** chỉ để xác minh một giả thuyết. Đây là khác biệt quan trọng với active scanning.

Tuy nhiên, passive scanning không hoàn toàn không có giới hạn:

- Không thể kiểm tra một endpoint chưa được gửi request tới.
- Không biết mọi điều kiện nghiệp vụ, role hoặc trạng thái của app.
- Có thể dựa trên dấu hiệu/cấu hình chưa được xác minh, nên sinh false positive.
- Có thể bỏ sót lỗi cần tương tác hoặc input đặc biệt.
- Nếu lưu lượng thu thập do spider gửi, **spider vẫn tạo request HTTP** và có thể có tác dụng phụ.

### 6.1. Những nhóm dấu hiệu thường có thể quan sát thụ động

| Dấu hiệu | Dữ liệu quan sát | Điều cần kiểm tra |
|---|---|---|
Cookie thiếu `Secure` hoặc `HttpOnly` | Header `Set-Cookie` | Loại cookie, ngữ cảnh HTTPS và chính sách thực tế. |
Thiếu hoặc cấu hình header bảo mật chưa phù hợp | Response headers | Loại tài nguyên HTML/JSON/redirect, nơi TLS kết thúc, chính sách áp dụng. |
Thông tin phiên bản và công nghệ không cần thiết | Header hoặc nội dung trang lỗi | Có làm lộ chi tiết đáng kể không, response từ app hay proxy? |
Thông báo lỗi/stack trace | HTML/JSON response body | Có lộ path, query, class, secret hay dữ liệu người dùng không? |
Biểu mẫu thiếu cơ chế bảo vệ theo policy | HTML/form và cookie/session | Framework/flow có biện pháp khác không? |
Nội dung nhạy cảm xuất hiện trong response | Body, URL hoặc tham số | Có được phép xem hay là dữ liệu của tài khoản/tenant khác? |
Cache policy đáng ngờ | `Cache-Control`, `Pragma`, `Expires` | Response có chứa dữ liệu cá nhân/phiên không? Cache do tầng nào quản lý? |

**Không phải mọi response đều cần bộ header giống nhau.** Ví dụ CSP hữu ích chủ yếu trong các ngữ cảnh có nội dung trình duyệt diễn giải; một JSON API thuần túy có bề mặt khác. Alert về header cần xét URI, Content-Type, proxy và chính sách riêng.

### 6.2. Ví dụ: phân tích cookie

```http
HTTP/1.1 200 OK
Set-Cookie: session_id=example-value; Path=/; SameSite=Lax
Content-Type: text/html
```

Nếu đây là session cookie truyền qua HTTPS nhưng thiếu `Secure` và `HttpOnly`, scanner có thể đưa cảnh báo cấu hình cookie. Để xác minh, cần kiểm tra:

- Cookie có thực sự giữ phiên/xác thực không?
- Cookie có bị JavaScript cần đọc theo chức năng được thiết kế không, hay nên dùng `HttpOnly`?
- TLS termination và các bước redirect có đúng không?
- Response đến từ service hay tầng proxy?

Biện pháp bảo vệ có thể là cấu hình session cookie ở ứng dụng/framework hoặc proxy theo thiết kế. Không sửa theo tên cảnh báo mà chưa hiểu cookie nào được sử dụng.

### 6.3. Ví dụ: stack trace trong response

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json

{"error":"Internal Server Error","detail":"java.lang.IllegalStateException at com.example.service.OrderService"}
```

Một rule passive có thể cảnh báo thông tin kỹ thuật xuất hiện trong body. Điều cần chứng minh không phải “có chuỗi `java.lang`” mà là **client không được phép đã thấy thông tin nội bộ vượt chính sách**. Cần kiểm tra có dùng trang lỗi tự tạo từ framework/gateway, nội dung có xuất hiện trong môi trường deploy dự kiến và có nguy cơ lộ dữ liệu nào khác không.

## 7. Bước 4 — Quét chủ động (active scanning)

**Active scanning** tạo hoặc biến đổi những request thử nghiệm nhằm kiểm tra phản ứng của ứng dụng đối với input, tham số, header hoặc trạng thái được chọn. Đây là giai đoạn có thể phát hiện những dấu hiệu mà quan sát thụ động không đủ.

Ví dụ, một scanner có thể kiểm tra **cách ứng dụng xử lý input không mong đợi**, đánh giá phản hồi đối với các biến thể của tham số hoặc quan sát khác biệt trong lỗi. Nhưng **không phải mọi finding active đều chứng minh có lỗ hổng**: có thể là rule nhận nhầm trang lỗi chung, WAF block hoặc hành vi của cache/gateway.

### 7.1. Rủi ro thường gặp khi active scan

- **Thay đổi dữ liệu:** POST/PUT/PATCH/DELETE hoặc cả endpoint GET thiết kế sai có thể tạo/sửa/xóa bản ghi.
- **Tạo lưu lượng tải cao:** vượt rate limit, tăng latency, 5xx hoặc cạn pool kết nối.
- **Tác dụng phụ ngoài HTTP:** gửi email/SMS, thanh toán giả, đẩy message vào queue, gọi webhook.
- **Phá vỡ phiên:** logout, khóa tài khoản do nhiều lần đăng nhập thất bại, đổi trạng thái CSRF/token.
- **Ảnh hưởng hệ thống phụ thuộc:** database transaction, cache, search service, API bên ngoài.
- **Bị WAF/gateway chặn:** khiến scanner nhìn thấy response của tầng trung gian thay vì service.

Do đó, quy trình phải **phân loại endpoint trước**, dùng dữ liệu test, giới hạn tốc độ và thời gian, có người chịu trách nhiệm và khả năng dừng khẩn cấp.

### 7.2. Phân nhóm endpoint theo mức độ tác dụng phụ

| Nhóm | Ví dụ | Chính sách thực hành |
|---|---|---|
Đọc không thay đổi trạng thái | `GET /api/catalog`, health riêng | Có thể phù hợp để quan sát/quét thử sau khi kiểm tra thực tế. |
Đọc có thông tin nhạy cảm | `GET /api/me`, `GET /api/orders/{id}` | Cần session và test account đúng; kiểm tra quyền/tính riêng tư. |
Tạo/cập nhật dữ liệu test | `POST /api/cart/items` | Chỉ ở staging có fixture/cleanup và giới hạn số lượng. |
Gửi thông báo hoặc gọi hệ thống ngoài | Invitation, email, webhook, payment sandbox | Không để active scan tổng quát tự do; dùng bài kiểm tra chuyên biệt có sandbox. |
Thao tác nguy hiểm/khó hoàn tác | Xóa dữ liệu, đổi quyền, hủy tài khoản, thanh toán thật | Mặc định loại khỏi active scan tự động và chỉ thử trong kịch bản được phê duyệt riêng. |

Phân loại này không chỉ dựa trên **HTTP method**. Một `GET` có thể làm thay đổi trạng thái nếu app viết sai; một `POST` có thể được thiết kế idempotent. Cần xác minh hành vi nghiệp vụ thực tế.

### 7.3. Ranh giới quét chủ động

Một chính sách có thể diễn đạt theo ý nghĩa vận hành:

```yaml
# Pseudoconfig để thảo luận chính sách; KHÔNG phải định dạng ZAP dùng trực tiếp.
scan_policy:
  environment: staging
  allowed_hosts: [staging.example.test]
  allowed_paths:
    - /api/v1/catalog/**
    - /api/v1/cart/**
  excluded_paths:
    - /api/v1/payments/**
    - /api/v1/notifications/**
    - /api/v1/users/delete/**
  test_roles: [guest, customer_test]
  max_duration_minutes: 20
  max_total_requests: 500
  operator: devsecops_oncall
  stop_on:
    - unexpected_real_world_side_effect
    - critical_service_unavailable
    - sustained_error_budget_exceeded
```

Đây là **mẫu mô tả yêu cầu**, không phải cú pháp cấu hình có thể đưa trực tiếp vào ZAP. Để thực thi, phải ánh xạ các trường sang scope/context, job orchestration, rate limit, monitoring và các công cụ liên quan. Các giá trị 20 phút và 500 request **chỉ minh họa**, không phải chuẩn an toàn chung.

### 7.4. Passive và active không tạo hai tập kết quả độc lập hoàn toàn

Trong một phiên active scan, scanner nhận nhiều response HTTP mới. **Passive rules có thể tiếp tục phân tích những response đó**. Vì vậy báo cáo active scan có thể chứa cả alert thụ động lẫn chủ động. Khi triage, cần xem **alert nào do rule nào tạo, request nào gây ra và nguồn dữ liệu đến từ giai đoạn nào**, không chỉ nhãn “scan type” của toàn job.

## 8. Thực hành OWASP ZAP với ba cấp độ kiểm tra

Các lệnh dưới đây sử dụng **địa chỉ giả định `staging.example.test`**, không phải mục tiêu thực tế. Chúng chỉ nên chạy trên hệ thống được chủ sở hữu cho phép, với dữ liệu test và giám sát phù hợp. Tùy phiên bản image ZAP, các tùy chọn/đường dẫn report có thể khác; nên pin phiên bản đã kiểm thử trong CI thay vì mặc định tag `stable` thay đổi theo thời gian.

### 8.1. Cấp độ 1: ZAP Baseline — khám phá giới hạn + phân tích thụ động

```bash
# Chạy từ thư mục lưu báo cáo đã được cấp quyền ghi.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -r zap-baseline.html \
  -J zap-baseline.json
```

**Diễn giải đúng:** ZAP Baseline thường thực hiện bước khám phá/crawl rồi kiểm tra **passive scanning** trên thông điệp thu được. Nó **không tự tương đương active scan toàn diện**, nhưng bước crawl có thể gửi request. Không xem một lần baseline trả 0 alert là bằng chứng ứng dụng không có SQL injection, lỗi phân quyền hoặc logic nghiệp vụ.

### 8.2. Cấp độ 2: ZAP API Scan — dựa trên đặc tả API

Với API có OpenAPI accessible trên staging, có thể minh họa:

```bash
# API spec ở đây là URL ví dụ; cần xác minh schema và target thực tế.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
  -t https://staging.example.test/openapi.json \
  -f openapi \
  -r zap-api.html
```

**Cảnh báo:** ZAP API Scan có thể thực hiện **active scanning** dựa trên endpoint từ API definition. Nếu spec chứa POST/PUT/DELETE hoặc endpoint có side effect, không chạy nguyên mẫu trên môi trường có dữ liệu thật hay hành động ngoài phạm vi. Phải thiết lập **context, exclusions, authentication và policy** thực sự trước khi dùng. Chỉ import OpenAPI để khám phá route và chạy API scan chủ động là **hai hành vi khác nhau**.

Nếu tài liệu OpenAPI không có hoặc không phản ánh đủ route đang chạy, hãy thu thập từ test API/traffic hoặc nguồn đặc tả được nhóm sở hữu; không khẳng định scanner đã bao phủ API chỉ vì import thành công một tệp schema.

### 8.3. Cấp độ 3: ZAP Full Scan — chủ động trên mục tiêu đã cho phép

```bash
# CHỈ MINH HỌA: dùng trên staging riêng đã có phê duyệt active scan.
# Không dùng lệnh này như một bước mặc định cho production.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-full-scan.py \
  -t https://staging.example.test \
  -r zap-full.html
```

Full Scan thường kết hợp khám phá với active scanning, do đó có mức rủi ro và tải cao hơn Baseline. **Lệnh rút gọn chưa thể hiện đủ scope exclusions, session, throttle, timeouts và emergency stop**, vì vậy **không coi đây là lệnh sẵn sàng đưa vào CI**. Cấu hình vận hành phải có allowlist endpoint, account test, bảo vệ side effect và người trực.

### 8.4. Chọn loại quét nào?

| Nhu cầu | Khởi đầu phù hợp | Lưu ý |
|---|---|---|
Kiểm tra nhanh trang staging công khai | Baseline và review passive alerts | Crawl vẫn phát request; có thể bỏ sót khu vực cần login. |
Quan sát một workflow cần xác thực | Browser qua ZAP proxy hoặc test API có session | Bắt traffic thực, xác nhận đúng role/state. |
Đánh giá API chỉ có OpenAPI | Import spec và xác minh route; API scan có kiểm soát nếu được phê duyệt | Spec không thay auth, dữ liệu hợp lệ hoặc test nghiệp vụ. |
Tìm lỗ hổng cần input thử nghiệm | Active Scan giới hạn trên endpoints phù hợp | Có tác dụng phụ/tải; cần staging và guardrails. |
Tìm lỗi logic nghiệp vụ hoặc BOLA | Test workflow/authorization chuyên biệt | Scanner tổng quát có thể không hiểu chủ sở hữu và bất biến nghiệp vụ. |
Kiểm tra code trước deploy | Semgrep/CodeQL | Đây là SAST; không thay thế kiểm tra runtime. |

## 9. Đánh giá một finding theo bằng chứng thực tế

DAST phát hiện dựa trên **thông điệp và phản hồi quan sát được**. Một finding thường có rule/plugin ID, URL, tham số, mức độ rủi ro, confidence, request/response hoặc bằng chứng trích xuất. Reviewer cần đọc **bằng chứng cụ thể**, không chỉ dựa vào severity.

### 9.1. Câu hỏi triage theo thứ tự

1. **Request này đến từ đâu?** Spider, browser, API spec, passive hay active scan?
2. **Scanner gửi gì?** Method, path, parameter, header, body và session; giá trị trong báo cáo đã được ẩn dữ liệu nhạy cảm chưa?
3. **Đã tới ứng dụng thật chưa?** Proxy/WAF/gateway có thể trả `403`, `429`, `404`, `502` hoặc response cache.
4. **Response chứng minh điều gì?** Có dấu hiệu cụ thể của vấn đề hay chỉ là một heuristic?
5. **Có thể tái hiện an toàn không?** Dùng request tối thiểu và dữ liệu giả trong môi trường được phép.
6. **Có cần source review/SAST?** Ví dụ injection có thể cần xem câu SQL/ORM để xác minh nguyên nhân.
7. **Tác động và quyền nào liên quan?** Endpoint này có thuộc role/tenant và trạng thái phù hợp không?
8. **Finding có bị trùng không?** Nhiều payload có thể chỉ ra một lỗi gốc ở cùng route/service.

### 9.2. Ví dụ: phản hồi 403 chưa phải bằng chứng lỗi đã được sửa

```http
GET /api/v1/search?q=demo-test-input HTTP/1.1
Host: staging.example.test
X-Request-ID: stg-scan-203

HTTP/1.1 403 Forbidden
Content-Type: text/html

<html><body>Request blocked</body></html>
```

Đây là **ví dụ mô phỏng**. Response có thể đến từ WAF, gateway hoặc ứng dụng. Phải đối chiếu request ID và log tại các tầng trước khi kết luận. Nếu WAF chặn trước backend, phép thử **chưa cho biết** code xử lý `q` có an toàn hay không. SAST với Semgrep/CodeQL có thể hỗ trợ review đường input → sink trong source, còn API test được cấp phép giúp xác minh hành vi ở môi trường thích hợp.

### 9.3. Ví dụ: mọi URL đều 200 nhưng chưa chắc tồn tại

Một SPA có thể trả cùng `index.html` và `200 OK` cho mọi đường dẫn, kể cả `/api/admin/unknown`. Scanner dựa trên status có thể hiểu nhầm “trang tồn tại”. Người review nên so:

- `Content-Type`, body hash/độ dài, HTML marker.
- Một đường dẫn chắc chắn không tồn tại làm mẫu đối chứng.
- Log gateway route và upstream xem request có tới API service không.

Khi xác minh một endpoint nhạy cảm, cần có **bằng chứng chức năng thực** chứ không chỉ thấy status `200`.

### 9.4. False positive, false negative và missing coverage

| Trạng thái | Ý nghĩa | Bước tiếp theo |
|---|---|---|
**Verified finding** | Đã xác minh có hành vi trái chính sách và có bằng chứng đúng ngữ cảnh. | Giao owner, sửa lỗi tại nguồn/cấu hình và thêm regression. |
**False positive** | Rule suy luận sai: ví dụ trang lỗi chung bị hiểu là response của sink. | Ghi nguyên nhân, xem rule/policy để giảm nhiễu. |
**False negative** | Lỗi đã được chứng minh tồn tại nhưng scanner không phát hiện theo quy tắc/phạm vi đó. | Bổ sung test case và xem giới hạn tool. |
**Not covered** | Endpoint/role/state không được gọi hoặc bị auth/WAF/rate limit chặn. | Cải thiện auth, scope, API spec và mô hình test. |
**Needs review** | Có tín hiệu nhưng thiếu bằng chứng để kết luận đúng/sai. | Thu thập log, code context, test có kiểm soát. |

**Not covered không đồng nghĩa false negative trong mọi báo cáo.** Khi không có bằng chứng lỗi tồn tại, cách nói chính xác là **chưa kiểm tra**. Nếu một lỗi thật đã được xác minh bằng phương pháp khác nhưng DAST không thấy, khi đó có thể phân tích nguyên nhân FN.

## 10. Đo độ bao phủ từng giai đoạn thay vì chỉ đếm alerts

Một lần quét có thể kết thúc thành công với ít cảnh báo vì chỉ truy cập vài trang. Do đó, phải báo cáo **coverage** độc lập với findings.

### 10.1. Các mức coverage quan trọng

| Mức | Câu hỏi | Ví dụ phép đo |
|---|---|---|
Host/scheme | Đã kiểm tra đúng staging, HTTPS, domain và base path? | Số host trong phạm vi thực sự truy cập. |
Endpoint | Bao nhiêu route quan trọng đã được gọi? | `visited_routes / expected_routes` với mẫu số từ inventory đáng tin cậy. |
HTTP method | Đã kiểm tra GET/POST/PATCH/DELETE được phép? | Method thực tế trên từng route. |
Parameter | Có test input phù hợp cho query/body/path? | Tỷ lệ tham số có request hợp lệ tương ứng. |
Authentication | Scanner đã duy trì session hợp lệ? | Số request thành công trong phiên/role dự kiến. |
Role/tenant | Có kiểm tra hành vi với nhiều quyền/chủ sở hữu? | Các cặp role–resource trong ma trận quyền. |
Workflow/state | Có đi qua luồng nhiều bước và trạng thái quan trọng? | Số workflow đã hoàn tất ở từng trạng thái. |
Rule coverage | Những passive/active rules nào thực sự chạy? | Plugin/rule version, policy và skip/error count. |
Runtime health | Scan có bị 401/403/429/5xx, timeout chi phối? | Tỷ lệ lỗi và nguồn tạo response. |

Số liệu coverage cần **mẫu số được định nghĩa**; không thể lấy tổng URL spider thấy làm tổng endpoint của cả hệ thống.

### 10.2. Ba kết quả cần phân biệt

- **PASS trong phạm vi xác định:** đã gọi đúng request/test case theo tài khoản/trạng thái chỉ định và không thấy finding ở những phép kiểm tra đó.
- **FAIL có bằng chứng:** finding được xác minh, có thể gắn với code/config và cần khắc phục.
- **NOT COVERED/SCAN ERROR:** không truy cập được, cấu hình authentication sai, scanner lỗi, scan bị dừng hoặc request bị chặn quá nhiều.

Một artifact báo cáo rỗng với status CI thành công **không tự biến NOT COVERED thành PASS**.

## 11. Kết hợp SAST và DAST theo vòng đời thay đổi

SAST và DAST bổ sung nhau vì quan sát **hai nguồn bằng chứng khác nhau**.

| Câu hỏi bảo mật | SAST (Semgrep/CodeQL) | DAST (ZAP và API tests) |
|---|---|---|
Đầu vào từ HTTP có đi đến câu SQL động? | Theo dõi source → sink trong code nếu được mô hình hóa. | Quan sát hành vi khi request tới endpoint chạy thật. |
Header bảo mật/cookie của staging có đúng? | Có thể đọc một số config/code; không chắc phản ánh edge. | Xem response thực tế tại điểm vào. |
WAF có đang chặn request thử nghiệm? | Không xác định trực tiếp từ source ứng dụng. | Thấy response, nhưng cần log WAF để gán đúng nguyên nhân. |
Endpoint có được bảo vệ theo chủ sở hữu? | Có thể thấy mẫu kiểm tra quyền, nhưng logic phức tạp khó chứng minh. | Dùng tài khoản test khác nhau với workflow/resource có chủ đích. |
Một thư viện có mẫu sử dụng API nguy hiểm? | Có thể phân tích call site trong source. | Chỉ quan sát các đường code được kích hoạt. |
Các route nào đang chạy và có thể truy cập từ bên ngoài? | Không thể suy ra trọn vẹn khi có gateway/proxy/config động. | Khám phá và đo truy cập thực tại URL được quét. |

Ví dụ, CodeQL phát hiện dùng câu SQL động. Trên staging, ZAP gặp `403` từ WAF. Kết quả hợp lệ là: **SAST chỉ ra nguy cơ tại code; DAST xác nhận lớp ngoài chặn request cụ thể; tình trạng của backend chưa được khẳng định bởi response 403**. Nhóm vẫn cần sửa parameterization nếu code thật sự không an toàn.

## 12. Đưa các giai đoạn DAST vào CI/CD

Đừng bắt đầu bằng lệnh full active scan trên mọi pull request. Nên chia theo độ rủi ro, tốc độ và độ tin cậy.

```mermaid
flowchart TD
    A["Pull request"] --> B["SAST Semgrep/CodeQL + unit tests"]
    B --> C["Build & deploy staging"]
    C --> D["Smoke: health, route, login, auth context"]
    D --> E["ZAP Baseline / passive"]
    E --> F["API/workflow discovery + coverage report"]
    F --> G{"Job active scan được phê duyệt?"}
    G -- "Không" --> H["Triage passive + gaps"]
    G -- "Có" --> I["Active scan staging có giám sát"]
    I --> J["Triage request-response + log"]
    H --> J
    J --> K["Release decision + regression"]
```

### 12.1. Gợi ý theo nhịp chạy

| Thời điểm | Hạng mục | Điều kiện tối thiểu |
|---|---|---|
Pull request | SAST và test bảo mật unit/integration, kiểm tra API spec | Code có rule/query phù hợp; lỗi analyzer phải hiển thị. |
Sau deploy staging | Smoke test auth, route và passive/baseline scan | URL thuộc scope, dữ liệu giả, log và report an toàn. |
Định kỳ hoặc trước release | Active scan có chọn lọc và API workflow tests | Phê duyệt, guardrails, người trực, kế hoạch rollback/dừng. |
Sau sửa finding | Regression test ở code và xác minh lại runtime | Dùng cùng phiên bản build/route/role hoặc ghi rõ khác biệt. |
Sau thay đổi gateway/WAF/auth | Kiểm tra phân luồng, response, session và coverage | Biết lớp nào trả response; không nhầm block với fix. |

### 12.2. Gate cho pipeline

Pipeline có thể phân biệt rõ:

```text
SAST_ERROR           : tool/query/extractor lỗi
DAST_SCAN_ERROR      : không kết nối/auth hoặc scanner hỏng
DAST_NOT_COVERED     : không đủ endpoint/role/state theo yêu cầu
DAST_ABORTED_SAFETY  : đợt quét bị dừng vì ảnh hưởng hệ thống
FINDINGS_NEED_TRIAGE : có alert nhưng chưa xác minh
VERIFIED_ISSUE       : có bằng chứng lỗi theo chính sách
TESTED_NO_FINDING    : đã chạy các test xác định, chưa tìm thấy lỗi tương ứng
```

Không nên dùng riêng exit code để kết luận bảo mật; script ZAP và pipeline có thể dùng exit status cho cả warning, error hoặc vấn đề thực thi tùy chế độ. Cần kiểm tra báo cáo, log và policy được cấu hình cụ thể.

## 13. Tình huống thực hành: tại sao báo cáo ZAP có ít cảnh báo?

**Bối cảnh giả định:** một hệ thống bán hàng ở staging có `/catalog`, `/api/v1/cart`, `/api/v1/orders` và `/api/v1/admin/reports`. Team chạy baseline khi chưa có authentication context.

Lịch sử request rút gọn:

```text
GET /catalog                   -> 200, text/html
GET /api/v1/items              -> 200, application/json
GET /api/v1/cart               -> 302, Location: /login
GET /api/v1/orders             -> 401, application/json
GET /api/v1/admin/reports      -> 403, application/json
GET /unknown-route             -> 200, text/html (SPA fallback)
GET /api/v1/items?page=1       -> 429, application/json
```

**Đây là dữ liệu mô phỏng**, không đủ để khẳng định tầng nào tạo mọi response.

### 13.1. Phân tích theo giai đoạn

| Giai đoạn | Nhận xét |
|---|---|
Khám phá | Thấy được một số route công khai và protected, nhưng chưa biết toàn bộ API method/state. |
Thu thập | Có request/response, nhưng `/cart` và `/orders` chưa nằm trong phiên authenticated. |
Thụ động | Có thể phát hiện header/cookie/config trên những response được xem; không suy ra tính an toàn của order workflow. |
Chủ động | Chưa có cơ sở để quét an toàn endpoint thay đổi trạng thái; cần xác định scope và fixture trước. |
Triage | `403` có thể do auth/gateway/WAF; `429` cho thấy giới hạn hoặc chống bot; `200` ở route lạ có thể là SPA fallback. |

### 13.2. Bài tập

1. Vì sao không thể báo “orders API không có lỗ hổng” khi endpoint chỉ trả `401`?
2. Bước nào cần thực hiện để thu thập request `/api/v1/cart` với session hợp lệ?
3. Có được kết luận `/unknown-route` thực sự tồn tại từ status `200` không? Cần so sánh bằng chứng gì?
4. Phản hồi `429` ảnh hưởng đến **độ bao phủ** và **an toàn đợt quét** theo hai cách khác nhau như thế nào?
5. Nếu OpenAPI có thêm `POST /api/v1/orders`, có nên lập tức đưa vào active scan tổng quát không? Vì sao?
6. Tại sao kiểm thử BOLA giữa Customer A và B thường cần workflow/API tests chuyên biệt thay vì chỉ crawler?
7. Khi SAST báo input HTTP được nội suy vào SQL mà DAST nhận `403`, nên ghi trạng thái finding thế nào?

### 13.3. Hướng thực hành được phép

Trên staging do team quản lý:

1. Ghi **baseline** endpoint catalog công khai và đo request/status thực tế.
2. Tạo tài khoản Customer test, cấu hình session/context đúng trong công cụ.
3. Thực hiện workflow giỏ hàng bằng **dữ liệu giả và thao tác được phép**, thu HTTP history.
4. Cho passive rules phân tích lưu lượng mới; ghi những alert chỉ xuất hiện sau khi có session.
5. Phân loại các endpoint có side effect trước khi đề xuất active scan, loại những hành động không an toàn.
6. Đối chiếu số route/method/role thực sự kiểm tra, số 401/403/429 và log gateway/service.
7. Lưu báo cáo đã ẩn token; đề xuất cách sửa hoặc kiểm tra thêm với mỗi finding.

Mục tiêu thực hành không phải tăng số alert, mà là **biết rõ từng kết luận dựa trên request nào và phạm vi nào**.

## 14. Những ngộ nhận thường gặp

**“Passive scan nghĩa là không có HTTP request nào được gửi.”** Sai. Rule passive không tự tạo payload tấn công, nhưng spider, browser hoặc API client tạo ra lưu lượng để rule phân tích.

**“Spider thấy URL là đã kiểm tra endpoint.”** Sai. Có thể chưa có session đúng, method, tham số, role hoặc trạng thái nghiệp vụ cần thiết.

**“Có OpenAPI thì công cụ biết mọi hành vi của API.”** Sai. Spec có thể thiếu, cũ, không chứa fixture hợp lệ hoặc không thể mô tả đầy đủ logic nghiệp vụ.

**“Full Scan là bước bắt buộc cho mọi CI pipeline.”** Sai. Active scan có thể gây side effect và tăng tải; nhịp chạy/phạm vi phải được thiết kế theo rủi ro và phê duyệt.

**“Đa số request 403 chứng minh ứng dụng đã chống injection.”** Sai. Có thể tầng WAF/gateway từ chối trước backend; code chưa được đánh giá.

**“0 alert nghĩa là 0 lỗ hổng.”** Sai. Kết quả chỉ phản ánh các phép kiểm tra được thực hiện thành công trên những request/response đã thu thập.

**“DAST thay thế SAST.”** Sai. DAST quan sát runtime nhưng có thể bỏ sót đường code không kích hoạt; SAST giúp đánh giá source nhưng không tự phản ánh toàn bộ cấu hình HTTP tại điểm vào.

## 15. Checklist vận hành một lượt DAST

| Trước khi chạy | Trong khi chạy | Sau khi chạy |
|---|---|---|
Xác nhận người cho phép, target, scope, loại quét. | Kiểm tra đúng host/session/role đang dùng. | Lưu tool version, build ID, scan ID, phạm vi. |
Chuẩn bị staging/test accounts/fixture và sandbox. | Theo dõi lượng request, 5xx, latency, queue, WAF/429. | Đối chiếu endpoint/role/method coverage. |
Loại trừ thao tác có side effect nguy hiểm. | Giữ log/traces tương quan cho các request cần triage. | Phân loại FP, verified issue, not covered. |
Thiết lập giới hạn tải, timeout, kill switch. | Dừng nếu phát sinh tác dụng phụ hoặc vượt guardrail. | Xác minh không còn request và tác dụng phụ tồn đọng. |
Chuẩn bị authentication context và API spec. | Nhận diện redirect/login, WAF, cache, SPA fallback. | Kiểm tra thông tin nhạy cảm đã được redacted. |
Kiểm tra khả năng truy cập log/báo cáo. | Phân biệt passive alert và active alert. | Tạo ticket, regression và quyết định scan lại. |

## 16. Tổng kết

Một quy trình DAST có căn cứ đi từ **khám phá đúng bề mặt**, **thu thập request/response đúng ngữ cảnh**, **phân tích thụ động để tìm dấu hiệu từ traffic đã quan sát** và, khi đã có phê duyệt cùng guardrails, **quét chủ động có kiểm soát**. Sau đó vẫn phải xác minh nguyên nhân, đo coverage và thử lại sau khắc phục.

Với **OWASP ZAP**, Baseline phù hợp để bắt đầu bằng khám phá và passive scanning; API Scan có thể tận dụng OpenAPI nhưng cần kiểm soát các endpoint có side effect; Full Scan có active scanning nên yêu cầu staging và kế hoạch an toàn rõ ràng. Kết hợp DAST với SAST bằng **Semgrep, CodeQL** và kiểm thử API/logic nghiệp vụ tạo được bức tranh đầy đủ hơn về lỗ hổng ở code và hành vi runtime. Quan trọng nhất: **chỉ kết luận những gì đã được quan sát, kiểm chứng và bao phủ thực sự**, không dùng số lượng cảnh báo để thay thế bằng chứng.
