# Đối chiếu danh mục endpoint với kết quả crawler

Một crawler có thể báo đã khám phá hàng trăm URL nhưng vẫn bỏ sót một API quan trọng. Ngược lại, danh mục endpoint xuất từ OpenAPI có thể liệt kê nhiều route mà trình duyệt không bao giờ truy cập, hoặc chứa những đường dẫn đã ngừng triển khai. Vì thế, câu hỏi **“crawler đã tìm được bao nhiêu URL?”** không đủ để đánh giá bề mặt kiểm thử ứng dụng. Câu hỏi hữu ích hơn là: **những endpoint nào lẽ ra phải được kiểm tra, những endpoint nào đã thực sự xuất hiện trong lưu lượng, và phần chênh lệch phản ánh điều gì?**

Bài học thuộc chương **Khám phá bề mặt** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp phân biệt phân tích bảo mật tĩnh **SAST** với kiểm thử bảo mật động **DAST**, lựa chọn phương pháp phát hiện lỗ hổng trong mã nguồn và ứng dụng đang chạy, đọc và xác minh finding, xử lý cảnh báo sai, đồng thời đưa **Semgrep**, **CodeQL** và **OWASP ZAP** vào CI/CD. Trong bài này, ta học cách **đối chiếu danh mục endpoint (endpoint inventory)** với **kết quả crawler và lưu lượng quan sát được**, nhận diện khoảng trống khám phá và xây kế hoạch bổ sung kiểm thử có kiểm soát.

Sau bài học, bạn có thể:

- Phân biệt **endpoint inventory**, **crawler discovery**, **HTTP traffic observed**, **endpoint exercised**, **security test coverage** và **phạm vi đã được cấp phép**.
- Xây danh mục endpoint có thể đối chiếu từ OpenAPI, route/controller, API gateway, tài liệu vận hành và luồng nghiệp vụ.
- Chuẩn hóa route động, HTTP method, host, base path và phiên bản API; tránh đếm sai bởi query string, ID, redirect hoặc URL tương tự.
- Kết hợp **Traditional Spider**, **AJAX Spider/browser automation**, **API import** và **manual exploration** trong OWASP ZAP để quan sát các bề mặt khác nhau.
- Tạo bảng **inventory-only**, **observed-only**, **matched**, **ambiguous**, **out-of-scope**, **covered-but-not-validated** và phân tích nguyên nhân.
- Đánh giá độ phủ theo **method × route × role × state × assertion**, thay vì chỉ dựa trên số URL.
- Thiết lập báo cáo và quality gate CI/CD, phân biệt lỗi bảo mật đã xác minh với **coverage gap** hoặc sự không nhất quán tài liệu.

> **Nguyên tắc an toàn:** Chỉ khám phá và gửi yêu cầu đến host, path, tài khoản, phương thức và môi trường đã được cấp quyền. Một URL xuất hiện trong HTML hoặc tài liệu **không tự trao quyền** để chủ động quét URL đó. Đối chiếu inventory là thao tác phân tích, không phải lý do mở rộng phạm vi DAST ngoài phê duyệt.

## 1. Vì sao crawler không thể thay thế danh mục endpoint?

Hãy hình dung ứng dụng quản lý đơn hàng với giao diện SPA tại **shop.staging.example.test** và API tại **api.staging.example.test**. Giao diện có các nút xem danh sách, xem chi tiết, tạo đơn, sửa đơn và báo cáo quản trị. Trong một lần duyệt với tài khoản thường, crawler có thể nhìn thấy:

- Trang chủ và trang sản phẩm.
- API đọc thông tin người dùng hiện tại.
- API liệt kê đơn và đọc chi tiết một đơn giả.
- Một request đến API quản trị nhưng chỉ nhận **403**.
- Một endpoint ít được ghi chép do script frontend gọi.

Trong khi đó, danh mục từ backend ghi thêm:

- **POST /api/v1/orders** để tạo đơn.
- **PATCH /api/v1/orders/{orderId}** để cập nhật đơn.
- **GET /api/v1/reports/export** để tải báo cáo lớn, đã bị loại khỏi phép quét tự động.
- **POST /graphql** với một operation chỉ xuất hiện sau khi người dùng tương tác với màn hình đặc biệt.

Crawler không khám phá được những operation này **không có nghĩa chúng không tồn tại**; cũng không có nghĩa phải chạy thử toàn bộ ngay lập tức. Người kiểm thử cần đối chiếu với phạm vi, vai trò, luồng nghiệp vụ và mức độ tác động.

### 1.1. Sáu khái niệm không được đánh đồng

| Thuật ngữ | Câu hỏi mà nó trả lời | Điều nó chưa chứng minh |
|---|---|---|
| **Inventory** | Những endpoint nào được biết hoặc kỳ vọng tồn tại? | Endpoint đã triển khai và có thể truy cập ở build hiện tại |
| **Discovered by crawler** | Công cụ tìm thấy liên kết/địa chỉ nào? | Request đã gửi thành công hoặc kiểm bảo mật đầy đủ |
| **Observed traffic** | Request/response nào thực sự đi qua nơi giám sát? | Endpoint đã được đánh giá đúng role, state và rủi ro |
| **Exercised endpoint** | Một operation đã được gọi trong kịch bản nào? | Có assertion bảo mật hoặc kiểm hết các nhánh |
| **Security validated** | Một thuộc tính bảo mật đã được test và xác minh? | Tất cả các thuộc tính bảo mật của route đều an toàn |
| **Authorized scope** | Đội kiểm thử được phép thực hiện những hoạt động nào? | Mọi endpoint trong cùng hostname đều được active scan |

Một route có thể được **discovered** nhưng chưa **exercised**; có thể được **exercised** với phản hồi **401/403** mà chưa được kiểm bằng role hợp lệ; có thể được **exercised hợp lệ** nhưng chưa có bất kỳ phép thử authorization hoặc injection nào.

### 1.2. Sơ đồ các nguồn bằng chứng

~~~mermaid
flowchart LR
    A["OpenAPI / route code / gateway"] --> I["Endpoint inventory"]
    B["Nguồn nghiệp vụ / đội vận hành"] --> I
    C["Traditional / AJAX Spider"] --> O["Observed URLs & HTTP traffic"]
    D["Browser / API import / test"] --> O
    I --> R["Normalize + reconcile"]
    O --> R
    R --> M["Matched"]
    R --> X["Inventory-only"]
    R --> Y["Observed-only"]
    R --> Z["Ambiguous / scope issues"]
    M --> T["Test matrix: method × role × state"]
    X --> T
    Y --> V["Review contract & ownership"]
    T --> P["DAST coverage + CI/CD report"]
~~~

**Mục đích đối chiếu:** xác định **mình biết gì**, **đã quan sát gì**, **đang thiếu gì** và **nên làm gì tiếp theo**. Một phép so sánh cơ học không đủ kết luận có lỗ hổng.

## 2. Danh mục endpoint gồm những trường nào?

Không nên dùng duy nhất cột **URL**. Với REST API, một đơn vị hữu ích là **operation**, thường được xác định tối thiểu bởi **scheme + host + port + HTTP method + route template**. Để phục vụ DAST, cần bổ sung vai trò, trạng thái, dữ liệu và quyền kiểm thử.

| Trường | Ví dụ | Vì sao quan trọng? |
|---|---|---|
| **environment** | staging | Tránh trộn endpoint staging và production |
| **scheme** | https | HTTP và HTTPS có chính sách khác |
| **host** | api.staging.example.test | Tránh gộp những virtual host khác nhau |
| **port** | 443 | Host có thể mở nhiều dịch vụ |
| **basePath/version** | /api/v1 | Cùng route nhưng khác version không giống nhau |
| **method** | GET / POST / PATCH | Cùng path có thể chứa nhiều thao tác |
| **routeTemplate** | /api/v1/orders/{orderId} | Gộp đúng các ID động thuộc cùng operation |
| **operationId** | getOrder | Tên hỗ trợ liên hệ với OpenAPI/source |
| **authentication** | session/token | Phân biệt API công khai và API có login |
| **role/tenant** | reader, admin, owner | Biết cần dùng danh tính nào để thử |
| **contentType** | application/json | Phân biệt JSON, form, multipart, binary |
| **precondition/state** | Có đơn hàng draft | Endpoint có thể chỉ hoạt động khi đủ trạng thái |
| **effect/risk** | read, create, update, delete | Tránh gọi nhầm operation có side effect |
| **testPolicy** | auto, manual-only, excluded | Tôn trọng quyền được phê duyệt |
| **source/provenance** | OpenAPI commit, controller, gateway | Điều tra khác biệt và độ tin cậy metadata |
| **owner/lastVerified** | Nhóm Orders, ngày xác minh | Có người giải quyết inventory drift |

### 2.1. Route khác URL đầy đủ

Route template **/api/v1/orders/{orderId}** có thể khớp các URL thực tế:

- **/api/v1/orders/2001**
- **/api/v1/orders/2002**

Nếu mỗi ID bị đếm là một endpoint độc lập, crawler duyệt 1.000 đơn hàng sẽ tạo cảm giác độ phủ rất cao dù chỉ chạm cùng **GET /api/v1/orders/{orderId}**.

Ngược lại, **GET** và **PATCH** trên cùng route template là **hai operation khác nhau**. Đếm chỉ theo path sẽ che mất operation ghi dữ liệu chưa được test.

### 2.2. Không phải mọi chức năng là một REST route riêng

Một danh mục đầy đủ còn có:

- **GraphQL**: các operation/query/mutation có thể dùng chung **POST /graphql**.
- **WebSocket**: kết nối ban đầu qua endpoint, sau đó là các message/action riêng.
- **RPC/gRPC**: service và method thường quan trọng hơn URL HTML quan sát được.
- **Form action / callback**: method và state của form quan trọng.
- **File upload/download**: multipart, blob, content negotiation và quyền dữ liệu.
- **Scheduled/batch endpoints**: có thể không có liên kết từ trình duyệt.
- **Admin/debug/health/metrics**: có thể xuất hiện trên port/host khác, thuộc scope riêng hoặc hoàn toàn bị loại trừ.

Với GraphQL, operation-level inventory cần ít nhất **operationName, type, danh tính, quyền và tác động**; chỉ thấy một request đến **/graphql** không chứng minh đã kiểm mọi mutation. Với WebSocket, đếm một handshake cũng không đo được độ phủ message type.

## 3. Lấy inventory từ đâu và xử lý khi các nguồn mâu thuẫn

### 3.1. Các nguồn inventory thường gặp

| Nguồn | Ưu điểm | Giới hạn |
|---|---|---|
| **OpenAPI/Swagger** | Có method, path, schema, response, security requirement, operationId | Có thể lỗi thời, thiếu endpoint nội bộ hoặc feature flag |
| **Controller/router trong source** | Tìm mapping đang được khai báo trong code | Chưa biết route có được deploy/đăng ký ở runtime |
| **API gateway/ingress config** | Thể hiện host, path prefix, rewrite, chính sách inbound | Không nhìn đầy đủ endpoint sau gateway |
| **Service registry/catalog** | Liên kết owner, service, environment | Thường ở mức service hơn mức operation |
| **Postman/API collection** | Có request mẫu, auth, payload và workflow | Có thể chứa request thử cũ hoặc endpoint đã đổi |
| **Tài liệu sản phẩm/luồng nghiệp vụ** | Cho biết chức năng và trạng thái cần kiểm | Thường không liệt kê chính xác mọi route |
| **Ứng dụng đang chạy / access logs** | Bằng chứng request thực tế tại một thời điểm | Không thấy những endpoint chưa được gọi |
| **Frontend source / route config** | Phát hiện trang SPA và API URL được code sử dụng | Không thấy toàn bộ backend-only endpoint |
| **Test suite hiện có** | Nêu endpoint quan trọng và hành vi mong đợi | Test có thể bao phủ không đều hoặc đang mock |

Đối với module DevSecOps, **SAST** có thể hỗ trợ kiểm tìm route/controller, API call và các source/sink trong code; nhưng không tự đảm bảo trích được mọi endpoint vận hành thật. **DAST** hỗ trợ xác minh những route có thể gọi trên runtime. Hai cách nên được dùng bổ sung thay vì coi một nguồn là tuyệt đối.

### 3.2. Danh mục tham chiếu cần có provenance

Khi OpenAPI ghi **GET /api/v1/orders/{id}** nhưng crawler nhìn thấy **GET /api/v2/orders/2001**, đừng âm thầm đổi v2 thành v1 hoặc báo sai một bên ngay lập tức. Có thể:

- Version v1 đã ngừng deploy, nhưng spec chưa cập nhật.
- Gateway rewrite path từ /v2 sang /v1.
- Frontend đang dùng endpoint thử nghiệm mới chưa có trong spec.
- Khác host/base path do reverse proxy.
- App đang chạy một build khác với commit đã lấy OpenAPI.
- Request tới host ngoài phạm vi được phép.

Mỗi bản ghi inventory cần biết **nó đến từ tài liệu, source, gateway hay runtime**, thuộc **môi trường và build** nào, và **ai có thẩm quyền xác nhận**.

### 3.3. “Nguồn sự thật” là một tập được phê duyệt, không chỉ một file

Một cách thực tế là:

1. Lấy các route được mô tả trong OpenAPI đã version-control.
2. Bổ sung các route từ source/gateway sau khi chủ service xác minh.
3. Gắn môi trường, trạng thái deploy và chính sách kiểm thử.
4. Đánh dấu endpoint cũ, endpoint chỉ ở feature flag hoặc chỉ dành cho hệ thống nội bộ.
5. Khi có chênh lệch với runtime, tạo một mục **inventory drift** cho đội sở hữu xem xét.

**Không tự cập nhật allowlist của scanner** chỉ vì vừa tìm thấy URL mới. Inventory có thể chứa endpoint **ngoài phạm vi active testing** và cần giữ trạng thái đó.

## 4. Crawler có thể phát hiện những gì?

**Crawler** là thành phần khám phá URL, liên kết hoặc request bằng cách lần theo những điểm vào ban đầu. Tùy loại crawler và cách vận hành, nó có thể **parse HTML**, **chạy JavaScript trong browser**, **nhập API specification** hoặc **ghi lại traffic khi người kiểm thử thao tác**.

### 4.1. Phân biệt các cơ chế thường dùng trong ZAP

| Cơ chế | Nguồn đầu vào | Giỏi phát hiện | Hạn chế điển hình |
|---|---|---|---|
| **Traditional Spider** | URL đầu vào, HTML/link/form | Trang MPA, liên kết tĩnh, biểu mẫu đơn giản | Khó theo luồng SPA động và state phức tạp |
| **AJAX Spider/browser-based discovery** | Browser thực thi JavaScript | Route SPA, request sinh sau render, navigation phía client | Cần trạng thái, login; thời gian và hành vi JS ảnh hưởng kết quả |
| **Manual Explore qua ZAP proxy** | Thao tác của người kiểm thử | Workflow đặc thù, role/state cần đăng nhập | Phụ thuộc kịch bản người dùng; dễ thiếu màn hình |
| **OpenAPI import** | Tệp/URL spec được phê duyệt | Operation REST dù không có link từ UI | Chỉ có những gì spec mô tả; không đồng nghĩa đã chạy mọi method |
| **GraphQL import/introspection** | Schema/endpoint được cấp quyền | Các loại và operation có thể kiểm | Schema không diễn tả đủ authorization/business precondition |
| **Automated API/integration tests qua proxy** | Request từ test suite | Endpoint, role và state mà test thực thi | Độ phủ giới hạn bởi test suite; có thể dùng dữ liệu không đầy đủ |
| **Passive scan từ traffic** | Request/response đã quan sát | Header, cookie, thông tin lộ qua traffic | Không chủ động khám phá hay kiểm mọi operation |
| **Active scan** | Endpoint hợp lệ được chọn | Kiểm kỹ một số lớp lỗ hổng qua request thử | Có thể có tác động; chỉ thực hiện theo quyền và exclusions |

**Điểm cần nhớ:** một **API import** có thể thêm operation vào Sites tree hoặc giúp scanner biết cách gọi, nhưng **không chứng minh operation đã được thực thi hoặc đã qua kiểm thử bảo mật**. Cần phân biệt dữ liệu “được khai báo” với request/response đã quan sát.

### 4.2. MPA và SPA thường tạo khoảng trống khác nhau

Trong **ứng dụng nhiều trang (MPA)**, server trả HTML mới khi điều hướng; Traditional Spider có thể dễ thấy nhiều liên kết và form action hơn.

Trong **SPA**, server thường trả một trang HTML nền, còn JavaScript gọi **fetch/XHR**, dùng router phía client và chỉ tải một số component sau khi người dùng tương tác. Traditional Spider có thể nhìn thấy ít URL, nhưng browser/AJAX Spider hoặc test thủ công có thể thấy nhiều API.

Trong ứng dụng **hybrid SSR/hydration**, một phần link có trong HTML server, phần khác chỉ xuất hiện khi JS chạy. Không nên quyết định chỉ dùng một crawler nếu kiến trúc thực tế kết hợp nhiều mô hình.

### 4.3. Những nguyên nhân khiến crawler không tìm thấy endpoint

- Endpoint không xuất hiện trong link, form, sitemap hoặc route đã được truy cập.
- API chỉ được gọi khi **click, scroll, nhập form, đổi tab, bật feature flag**.
- Chưa đăng nhập hoặc chỉ có tài khoản role thấp; API trả **401/403**.
- CSRF token, nonce hoặc session hết hạn; crawler không tái tạo được quy trình.
- Endpoint yêu cầu state nghiệp vụ (đơn hàng draft, giỏ hàng có sản phẩm, tài khoản đã xác minh).
- Rate limiting, CAPTCHA, WAF hoặc timeout làm luồng khám phá dừng.
- Có **robot policy**, exclude/scope hoặc giới hạn depth/time của crawler.
- Crawler bỏ qua POST/PATCH/DELETE vì không an toàn để tự tạo request.
- GraphQL/WebSocket/gRPC không có URL riêng cho từng operation.
- Request được tạo từ service worker, cache, browser feature hoặc code async khó quan sát.
- API nằm trên host/port khác, proxy không thấy hoặc được phép nhưng chưa thêm vào Context.
- OpenAPI khác phiên bản triển khai; crawler khám phá tên path khác.

**Một endpoint bị thiếu thường là tín hiệu điều tra coverage, không tự chứng minh có lỗ hổng.**

## 5. Ranh giới an toàn trước khi đối chiếu

Các công cụ khám phá có thể phát sinh nhiều request. Do đó, dù mục tiêu chính của bài là phân tích dữ liệu, phải định nghĩa **scope** trước khi chạy crawler hoặc chủ động mở rộng khám phá.

Ví dụ môi trường giả lập:

- **Cho phép:** HTTPS tới **shop.staging.example.test** và **api.staging.example.test** theo những path đã được phê duyệt.
- **Không cho phép:** production **shop.example.test**, domain IdP **login.vendor.test** chưa được cấp quyền quét, dịch vụ thanh toán thật và host ngoài danh sách.
- **Không tự động thực thi:** thanh toán, gửi email, xóa tài khoản, xóa dữ liệu hàng loạt, export dữ liệu lớn.
- **Chỉ dùng:** tài khoản và dữ liệu thử nghiệm, giới hạn tốc độ/thời gian, mô hình hồi phục dữ liệu.

Tất cả host **.test** trong bài là tên ví dụ dành cho mô phỏng, không phải đích có thật để thực hiện quét.

### 5.1. Context, Scope và Protected Mode

Trong **OWASP ZAP**:

1. Tạo **Context** cho ứng dụng staging, liệt kê URL include.
2. Thêm exclude cho endpoint hoặc hoạt động bị cấm.
3. Đưa Context vào **Scope**; tạo Context riêng chưa có nghĩa đã nằm in scope.
4. Sử dụng **Protected Mode** để giới hạn những hành động có thể nguy hiểm của ZAP vào Scope.
5. Kiểm từng redirect và request mới; không mở rộng sang domain ngoài quyền.
6. Kết hợp **egress policy** ở môi trường chạy khi yêu cầu chặn traffic ngoài phạm vi là nghiêm ngặt.

**Có URL trong History/Sites không có nghĩa URL đó được phép quét.** Browser có thể tải CDN hoặc IdP qua proxy dù những host này không nằm trong Context. Đừng tự thêm chúng vào allowlist.

### 5.2. Chú ý method và tác động

Trong inventory có thể tồn tại **POST /api/v1/orders**, **PATCH /api/v1/orders/{id}** và **DELETE** endpoint. Nhưng nhiệm vụ crawler ban đầu có thể chỉ được phép **GET/HEAD khám phá**. Tự động cố gắng gọi mọi operation sẽ tạo side effect hoặc thay dữ liệu.

Đánh dấu từng operation bằng **auto-discovery**, **manual-test**, **requires-reset** hoặc **excluded**. Đừng dùng tỉ lệ coverage để ép scanner thực hiện một hành động chưa được cấp quyền.

## 6. Chuẩn hóa endpoint trước khi so khớp

Nếu so sánh danh mục **GET /api/v1/orders/{id}** với History **GET /api/v1/orders/2001?page=2**, việc so sánh chuỗi nguyên văn sẽ báo “không khớp”. Ngược lại, nếu chỉ so substring **orders**, có thể gộp nhầm **/api/v1/orders/search**, **/api/v1/orders/{id}** và **/api/v2/orders/{id}**.

Phải xây một **khóa operation có cấu trúc**, thông thường:

~~~text
(environment, scheme, host, effective_port, method, route_template)
~~~

Sau khi match route, lưu riêng:

~~~text
role / auth_context / tenant / state / status_code / content_type / observed_at
~~~

### 6.1. Các quy tắc chuẩn hóa nên áp dụng

| Thành phần | Cách xử lý | Không được làm |
|---|---|---|
| **Scheme** | Giữ http/https tách biệt | Gộp HTTP và HTTPS nếu quyền không cho |
| **Hostname** | Parse URL và so host chính xác; chuẩn hóa chữ hoa/thường theo DNS | Tìm chuỗi con như “example.test” |
| **Port** | Quy đổi port mặc định theo scheme khi cần | Gộp port lạ vào 443 |
| **Method** | Chuyển thành dạng chuẩn GET/POST/... | Gộp GET với POST, PATCH, DELETE |
| **Path** | So với route template có ranh giới segment | Dùng regex quá rộng hoặc xóa mọi số |
| **Query** | Bỏ qua khi định danh route REST nếu phù hợp, **nhưng giữ để phân tích biến thể đầu vào** | Xóa query rồi kết luận mọi behavior đã được kiểm |
| **Fragment** | Không được gửi trong HTTP request tới server; SPA router có thể dùng | Coi mọi fragment là REST endpoint |
| **Trailing slash** | Giữ tách biệt trừ khi có bằng chứng router coi tương đương | Tự động hợp nhất và che redirect/404 |
| **Case path** | Mặc định giữ nguyên | Tự lowercase path nếu backend phân biệt |
| **Percent-encoding** | Giữ raw và decoded view; quyết định theo parser/router thực tế | Decode nhiều lần rồi match nhầm route |
| **Version/base path** | Giữ riêng /v1, /v2 và prefix gateway | Loại version để tăng giả tạo coverage |

**Không biến quá trình chuẩn hóa thành bypass phạm vi.** Một URL giả gần giống hoặc một host chứa userinfo phải bị loại bởi URL parser trước khi đối chiếu, thay vì được ghép vào route tương tự.

### 6.2. Match route template theo segment

Một route **/api/v1/orders/{orderId}** có thể khớp:

- **/api/v1/orders/2001**
- **/api/v1/orders/ABC-42**

Nhưng không nên tự khớp:

- **/api/v1/orders** (thiếu ID).
- **/api/v1/orders/2001/items** (thừa segment).
- **/api/v2/orders/2001** (khác version).
- **/api/v1/orders/search** nếu thực tế backend có route tĩnh **/api/v1/orders/search** và static route được ưu tiên.

Trường hợp nhiều template cùng match một path, ví dụ **/orders/{id}** và **/orders/search**, cần **ưu tiên route cụ thể theo router** hoặc đánh dấu **AMBIGUOUS** cho chủ service xác minh. Đừng mặc định mọi chuỗi không có dấu gạch chéo đều là ID động.

### 6.3. Phân biệt route, operation và chức năng nghiệp vụ

Một endpoint kỹ thuật có thể phục vụ nhiều hành vi:

- **GET /orders/{id}** trả dữ liệu khác theo role và owner.
- **POST /graphql** có hàng chục operation với quyền khác nhau.
- **PATCH /orders/{id}** cập nhật field khác nhau tùy payload và state.
- **GET /reports** có thể có các mode/format từ query parameter.

**So khớp route là bước đầu**, không đồng nghĩa kiểm mọi vai trò, input và nhánh nghiệp vụ.

## 7. Ví dụ xuyên suốt: đối chiếu mười operation

Giả sử nhóm đã xác nhận inventory như bảng sau. Tất cả dữ liệu được giả lập cho staging; không chạy bất kỳ request bên ngoài môi trường được phê duyệt.

### 7.1. Danh mục tham chiếu

| ID | Method | Host | Route/operation | Role/state cần có | Policy |
|---|---|---|---|---|---|
| I01 | GET | shop.staging.example.test | / | Anonymous | Auto-discovery |
| I02 | GET | shop.staging.example.test | /products | Anonymous | Auto-discovery |
| I03 | GET | api.staging.example.test | /api/v1/me | Reader | Auto-discovery |
| I04 | GET | api.staging.example.test | /api/v1/orders | Reader | Auto-discovery |
| I05 | GET | api.staging.example.test | /api/v1/orders/{orderId} | Owner | Auto-discovery với data test |
| I06 | POST | api.staging.example.test | /api/v1/orders | Reader, giỏ hợp lệ | Manual/integration test |
| I07 | PATCH | api.staging.example.test | /api/v1/orders/{orderId} | Owner, đơn draft | Manual/integration test |
| I08 | GET | api.staging.example.test | /api/v1/admin/reports | Admin | Auto-discovery theo role |
| I09 | GET | api.staging.example.test | /api/v1/reports/export | Admin | **Excluded** khỏi scan tự động |
| I10 | POST | api.staging.example.test | /graphql, operation GetStock | Reader | API/GraphQL test có kiểm soát |

**Lưu ý I09:** operation nằm trong inventory nhưng được chủ hệ thống **loại trừ khỏi quét tự động**. Không nên tính I09 vào mẫu số “operation được phép tự động kiểm” rồi yêu cầu crawler phải truy cập nó.

**Lưu ý I06/I07:** có thể được tính vào phạm vi **kiểm thử tích hợp đã phê duyệt** sau khi chuẩn bị dữ liệu có thể reset; nhưng không nên coi việc Traditional Spider không tự gửi POST/PATCH là lỗi của crawler.

### 7.2. Lưu lượng ghi từ một lần crawler/browser với tài khoản reader

| ID | Method / URL thực tế | Response | Ghi chú |
|---|---|---|---|
| O01 | GET shop.staging.example.test/ | 200 | Trang chủ |
| O02 | GET shop.staging.example.test/products?sort=recent | 200 | Query biến thể, cùng route sản phẩm |
| O03 | GET api.staging.example.test/api/v1/me | 200 | Reader đã đăng nhập |
| O04 | GET api.staging.example.test/api/v1/orders?page=1 | 200 | Trang danh sách |
| O05 | GET api.staging.example.test/api/v1/orders/2001 | 200 | Đơn giả do reader sở hữu |
| O06 | GET api.staging.example.test/api/v1/admin/reports | 403 | Reader không có quyền admin |
| O07 | GET api.staging.example.test/api/v1/debug/ping | 200 | Không có trong inventory hiện tại |

Các request O01–O07 là **lưu lượng được quan sát giả lập**, không phải kết quả từ một lần chạy ZAP thật. I06, I07, I09 và I10 không xuất hiện trong lần crawler này.

### 7.3. So khớp và phân loại

| Inventory ID | Trạng thái đối chiếu | Diễn giải |
|---|---|---|
| I01 | **MATCHED** | O01 khớp exact GET / |
| I02 | **MATCHED** | O02 khớp GET /products sau khi tách query |
| I03 | **MATCHED** | O03 khớp GET /api/v1/me với reader |
| I04 | **MATCHED** | O04 khớp GET /api/v1/orders |
| I05 | **MATCHED** | O05 khớp route động /orders/{orderId} |
| I06 | **INVENTORY-ONLY** | POST tạo đơn chưa được thực hiện; cần test đã duyệt |
| I07 | **INVENTORY-ONLY** | PATCH cần state draft và dữ liệu có thể reset |
| I08 | **MATCHED, ROLE GAP** | O06 trả 403 với reader; chưa kiểm behavior của admin |
| I09 | **EXCLUDED BY POLICY** | Có chủ ý không gọi trong lần scan này |
| I10 | **INVENTORY-ONLY, API OPERATION GAP** | GraphQL GetStock chưa được test |
| O07 | **OBSERVED-ONLY** | Endpoint debug không có trong tài liệu; cần xác nhận owner/scope |

Tổng số operation inventory là **10**. Trong đó **1 operation excluded**, còn **9 operation nằm trong phạm vi dự kiến cho chương trình kiểm thử được phê duyệt** (với phương pháp phù hợp cho mỗi operation). Có **6/9 operation được quan sát** ở mức route+method trong dữ liệu mẫu, tương đương khoảng **66,7% discovery coverage** trên tập này.

**Nhưng không được báo “6/9 operation đã được kiểm thử bảo mật”.** I08 trả 403 với role không phù hợp, và I06/I07/I10 chưa có test phù hợp. Trong 6 operation quan sát có 5 operation nhận phản hồi thuộc luồng reader/anonymous dự kiến, nhưng ngay cả năm operation ấy **chưa chắc đã có assertion bảo mật**. Phải lưu metric riêng.

### 7.4. Kết luận từ bảng đối chiếu

- **Không khớp không đồng nghĩa lỗi ứng dụng:** I06/I07 chỉ cho thấy chưa chạy phép thử tạo/sửa đơn.
- **Khớp không đồng nghĩa đạt quyền:** I08 được gọi nhưng chỉ bằng reader; cần xác minh với admin test nếu được cấp phép.
- **Endpoint mới là tín hiệu drift:** O07 có thể là route debug còn sót, spec thiếu hoặc dữ liệu xuất sai environment. Cần chủ service xác nhận trước khi phân loại là lỗ hổng.
- **Exclusion không phải coverage gap cần “khắc phục” bằng quét:** I09 bị loại vì chính sách, phải được báo tách biệt.
- **Độ phủ tốt phải gắn với yêu cầu bảo mật:** mỗi operation cần biết test nào kiểm authn, authz, validation, injection hoặc cấu hình, cùng bằng chứng.

## 8. Các loại chênh lệch và hành động phù hợp

### 8.1. Inventory-only: có trên danh mục, chưa thấy trong traffic

**Khả năng:**

- Crawler không kích hoạt trang hoặc thao tác.
- Yêu cầu login, role, tenant hoặc trạng thái khác.
- Operation không an toàn để spider tự gọi.
- API spec chưa khớp bản deploy.
- Route bị loại khỏi Context, scope hoặc bị gateway chặn.
- Endpoint đã deprecated hoặc nằm sau feature flag.

**Hành động:**

1. Xác nhận endpoint có triển khai trong staging/commit hiện hành không.
2. Xem role/state cần có.
3. Phân biệt **được phép test** hay **excluded**.
4. Nếu được phép, chọn hình thức bổ sung: manual browse, API import, browser automation, integration test với dữ liệu có thể reset.
5. Nếu không triển khai, sửa inventory và ghi lý do/version.
6. Nếu chưa đủ quyền, ghi **coverage gap**, không tự gửi request để lấp số liệu.

### 8.2. Observed-only: traffic có, danh mục không có

**Khả năng:**

- Spec thiếu route mới.
- Frontend gọi API nội bộ chưa được ghi nhận.
- Endpoint debug/health còn mở.
- Gateway rewrite làm path quan sát khác route gốc.
- Đường dẫn thuộc service khác hoặc host ngoài scope.
- Browser tải CDN/IdP/analytics, không phải endpoint ứng dụng thuộc inventory.
- Crawler đã quan sát một lỗi/redirect đến route không thuộc bề mặt đã duyệt.

**Hành động:** ghi request metadata và provenance, đối chiếu gateway/source, xác định owner và scope, rồi quyết định bổ sung inventory, điều chỉnh normalization hay giữ **out-of-scope**. **Không tự active scan** endpoint lạ chỉ vì thấy nó trả 200.

### 8.3. Matched nhưng role/state chưa đúng

Crawler có thể gọi **GET /admin/reports** bằng reader và nhận **403**. Về kỹ thuật, route đã được quan sát; về bảo mật, **behavior khi dùng admin chưa được kiểm**, và cũng chưa chắc kiểm cả hành vi từ chối sai quyền.

Cần lưu:

- **status=403** là kết quả từ đúng session hay do token hết hạn?
- Endpoint này yêu cầu role nào?
- Có test **admin hợp lệ** theo quyền không?
- Có test **reader bị từ chối** và xác nhận không lộ dữ liệu không?
- Có tenant/object-level constraints không?

**Không chuyển 403 thành “endpoint không tồn tại”, cũng không coi 403 từ một lần gọi là chứng minh toàn bộ authorization đúng.**

### 8.4. Ambiguous: nhiều route có thể khớp

Ví dụ inventory có:

- **GET /api/v1/orders/{orderId}**
- **GET /api/v1/orders/search**

History thấy **GET /api/v1/orders/search**. Nếu matcher thay mọi segment bằng placeholder, nó có thể gắn nhầm request với route **{orderId}**.

Cần ưu tiên **route tĩnh cụ thể** theo hành vi router thực tế, hoặc trả **AMBIGUOUS** và yêu cầu xác minh. Một bộ đối chiếu không tự tin không nên âm thầm chọn kết quả để làm metric đẹp hơn.

### 8.5. Out-of-scope

Một link hoặc redirect tới **shop.example.test** production không được đưa vào phép quét staging chỉ để tăng coverage. Ghi nhận **out-of-scope observed/blocked** nếu cần chứng minh ranh giới, không tính nó như endpoint thiếu trong chương trình kiểm thử đã cấp phép.

## 9. Thực hành đối chiếu offline, không gửi request mạng

Để kiểm logic ghép inventory với traffic, có thể chạy một chương trình **offline** trên dữ liệu giả hoặc artifact đã được làm sạch. Mục đích là trình bày thuật toán và kết quả phân loại, **không tự động gửi HTTP request**.

### 9.1. Nguyên tắc của bộ so khớp

Một bộ so khớp đơn giản nên:

1. Parse URL bằng thư viện chuẩn, không dựa trên substring.
2. Chỉ chấp nhận scheme/host/port đã được xác nhận trong phạm vi dữ liệu cần so.
3. Giữ method riêng; không tự chuyển POST thành GET.
4. Tách query khỏi path để nhận diện REST route, nhưng vẫn lưu query trong bằng chứng.
5. Match route template theo từng segment.
6. Nếu một request khớp **nhiều** template, báo **AMBIGUOUS** thay vì tự chọn.
7. Gắn metadata response, role, test ID, nguồn traffic và trạng thái quan sát.
8. Không coi kết quả MATCHED là security test PASS.

### 9.2. Mã Python minh họa với dữ liệu giả

~~~python
import re
from urllib.parse import urlsplit

# Bản ghi inventory giả: chỉ dữ liệu đã được phê duyệt.
inventory = [
    ("GET", "shop.staging.example.test", "/products"),
    ("GET", "api.staging.example.test", "/api/v1/orders"),
    ("GET", "api.staging.example.test", "/api/v1/orders/{orderId}"),
    ("POST", "api.staging.example.test", "/api/v1/orders"),
]

# Traffic giả, không có session/cookie/token.
observed = [
    ("GET", "https://shop.staging.example.test/products?sort=recent"),
    ("GET", "https://api.staging.example.test/api/v1/orders?page=1"),
    ("GET", "https://api.staging.example.test/api/v1/orders/2001"),
    ("GET", "https://api.staging.example.test/api/v1/debug/ping"),
]

allowed_hosts = {
    "shop.staging.example.test",
    "api.staging.example.test",
}

def template_to_regex(template):
    # Không tự biến mọi chuỗi thành một ID động.
    segments = template.split("/")
    result = []
    for segment in segments:
        if re.fullmatch(r"\{[A-Za-z][A-Za-z0-9_]*\}", segment):
            result.append(r"[^/]+")
        else:
            result.append(re.escape(segment))
    return re.compile("^" + "/".join(result) + "$")

def parse_observed(method, raw_url):
    try:
        url = urlsplit(raw_url)
        port = url.port
    except ValueError:
        return None

    # Ví dụ chỉ chấp nhận HTTPS, host test xác định và port 443.
    if (url.scheme.lower() != "https"
            or (url.hostname or "").lower() not in allowed_hosts
            or port not in (None, 443)
            or url.username is not None
            or url.password is not None):
        return None

    return (
        method.upper(),
        url.hostname.lower(),
        url.path or "/",
        url.query,
    )

found = set()

for method, raw_url in observed:
    parsed = parse_observed(method, raw_url)
    if parsed is None:
        print("OUT_OF_SCOPE_OR_INVALID:", method, raw_url)
        continue

    actual_method, host, path, query = parsed
    matches = []
    for index, (expected_method, expected_host, template) in enumerate(inventory):
        if (actual_method == expected_method
                and host == expected_host
                and template_to_regex(template).fullmatch(path)):
            matches.append(index)

    if len(matches) == 1:
        found.add(matches[0])
        print("MATCHED:", raw_url, "=>", inventory[matches[0]])
    elif len(matches) > 1:
        print("AMBIGUOUS:", raw_url, matches)
    else:
        print("OBSERVED_ONLY:", method, raw_url)

for index, endpoint in enumerate(inventory):
    if index not in found:
        print("INVENTORY_ONLY:", endpoint)
~~~

**Kết quả mong đợi:** request tới **/products**, **/orders** và **/orders/2001** match ba operation GET; **GET /api/v1/debug/ping** là OBSERVED_ONLY; **POST /api/v1/orders** là INVENTORY_ONLY.

**Giới hạn có chủ đích của script:**

- Chỉ xử lý REST route; chưa biết **GraphQL operationName**, websocket message type hoặc preconditions.
- Chưa có quy tắc ưu tiên static route, version alias, gateway rewrite hoặc trailing-slash equivalence. Những trường hợp ấy phải được bổ sung dựa trên router thật.
- Dùng hostname chính xác và không tự kiểm DNS/IP vì **không tạo request mạng**.
- Không kiểm role, authorization, content-type, side effect hay test assertion.
- Chưa xử lý URL percent-encoding phức tạp; giữ path raw để tránh tự decode gây so khớp sai.
- Một request chỉ được đếm một lần cho operation, bất kể có bao nhiêu bản ghi log.

Do đó script này có thể dùng để **học đối chiếu**, không phải policy engine chặn truy cập hoặc công cụ xác minh bảo mật toàn diện.

## 10. Cách ghi nhận kết quả crawler từ ZAP

### 10.1. Chuẩn bị bằng chứng nguồn gốc

Để so sánh đáng tin, lưu metadata cho lần khám phá:

| Thông tin | Vì sao cần |
|---|---|
| **build/commit** | Biết version nào đang được kiểm |
| **environment/host** | Tránh trộn staging và production |
| **ZAP version + add-ons** | Hành vi spider/API import có thể thay đổi |
| **Context/Scope và exclusions** | Giải thích endpoint không được phép khám phá |
| **crawler type** | Traditional Spider, AJAX Spider, manual browser, API import |
| **seed URL / API spec version** | Biết crawler bắt đầu từ đâu |
| **auth identity/role** | Giải thích 401/403 và trang admin không thấy |
| **run time/depth/duration** | Giải thích giới hạn khám phá |
| **HTTP History / request evidence** | Phân biệt URL “biết đến” với request đã gửi |
| **errors/timeouts** | Đánh giá độ tin cậy và trạng thái incomplete |
| **coverage assertions** | Có kiểm tra kết quả hay chỉ nhìn thấy traffic |

### 10.2. Quy trình thủ công có kiểm soát

1. Chuẩn bị staging, tài khoản test và danh mục endpoint đã được phê duyệt.
2. Khai báo **Context** với đúng host/path; kiểm **Scope**, mode và exclusions.
3. Truy cập URL seed bằng browser thử nghiệm qua ZAP, ghi nhận baseline.
4. Chạy **Traditional Spider** trong giới hạn đã cấp phép để thu thập liên kết HTML.
5. Với SPA/hybrid, dùng **AJAX Spider** hoặc thao tác browser có kịch bản nhằm kích hoạt API động.
6. Import **OpenAPI/GraphQL schema** được chủ hệ thống cấp nếu cần đối chiếu các operation không có link.
7. Với role test khác nhau, chạy kịch bản riêng và giữ role trong bằng chứng.
8. Thu request/response thực sự từ **History** hoặc artifact tương đương; tách nguồn “imported” khỏi nguồn “observed”.
9. Lưu bản dữ liệu làm sạch secrets để so khớp offline.
10. Phân loại chênh lệch và đưa ra kế hoạch kiểm thử bổ sung, không tự mở active scan ngoài quyền.

**Tránh dùng URL count trên Sites tree làm metric duy nhất.** Tree có thể chứa URL được khám phá qua import, redirect hoặc asset, trong khi việc thực thi và kiểm bảo mật chưa diễn ra.

### 10.3. API import giúp gì, và không giúp gì?

OpenAPI import rất hữu ích khi:

- API có nhiều operation **POST/PUT/PATCH/DELETE** mà crawler HTML không nên tự gọi.
- Backend có route không được frontend liên kết.
- Cần schema request, response và phương thức để thiết kế test.
- Muốn đối chiếu chính xác hơn giữa hợp đồng API và request thực tế.

Nhưng **không mặc định** rằng sau import, scanner đã gọi được một endpoint. API có thể yêu cầu auth, payload hợp lệ, dữ liệu tồn tại, hoặc quyền chỉ một số role mới có. Dữ liệu nhập từ spec là **inventory/discovery evidence**; để được tính là **observed/exercised**, phải có request thực sự và kết quả.

## 11. Từ discovery coverage tới security coverage

Một chỉ số đơn giản cho tập operation được cấp quyền kiểm thử:

\[
C_{\text{observed}} = \frac{|\text{eligible inventory operations có ít nhất một request khớp}|}{|\text{eligible inventory operations}|}
\]

Trong ví dụ ở mục 7, mẫu số là **9**, tử số là **6**, vì operation I09 bị loại trừ khỏi chương trình quét tự động. Kết quả **6/9 ≈ 66,7%** là chỉ số **đã quan sát ở mức operation**, **không phải mức độ an toàn 66,7%**.

Cần thêm các thước đo:

| Chỉ số | Cách hiểu | Tại sao phải tách? |
|---|---|---|
| **Route/operation discovery** | Có request hoặc URL operation match inventory | Không đo assertion |
| **Method coverage** | GET/POST/PATCH/DELETE nào đã được thực thi | Không gộp các method cùng path |
| **Authenticated coverage** | Operation có được chạy với tài khoản phù hợp? | 401/403 khác với truy cập hợp lệ |
| **Role/tenant coverage** | Các role và tenant được yêu cầu đã thử chưa? | Lỗi BOLA/BFLA có thể chỉ xuất hiện theo role |
| **State/branch coverage** | Các trạng thái nghiệp vụ đã được kích hoạt? | Nhiều endpoint cần tiền điều kiện |
| **Security assertion coverage** | Có phép kiểm quyền, validation, injection, v.v. không? | Traffic đơn thuần chưa xác minh bảo mật |
| **Out-of-scope/excluded count** | Những operation không được phép test | Không ép scanner chạm vào chức năng bị cấm |
| **Observed-only count** | Endpoint thực tế không nằm trong inventory | Tín hiệu drift cần điều tra |
| **Crawler errors/incomplete** | Timeout, auth failure, parser error | Chống báo PASS khi công cụ lỗi |

### 11.1. Ví dụ matrix có tính bảo mật

| Operation | Role | State | Quan sát? | Assertion | Kết quả |
|---|---|---|---|---|---|
| GET /api/v1/orders/{id} | Owner | Đơn thuộc A | Có | A xem đúng đơn A | PASS case này |
| GET /api/v1/orders/{id} | Reader A | Đơn thuộc B | Chưa | A không xem dữ liệu B | **GAP** |
| GET /api/v1/admin/reports | Reader | Không cần | Có, 403 | Kiểm từ chối truy cập | Có bằng chứng bước đầu |
| GET /api/v1/admin/reports | Admin | Tài khoản admin test | Chưa | Admin được xem đúng dữ liệu | **GAP** |
| PATCH /api/v1/orders/{id} | Owner | Đơn draft | Chưa | Cập nhật hợp lệ và input sai bị reject | **GAP** |
| GET /api/v1/reports/export | Admin | Chưa được cấp quyền tự động | Không | Không thực hiện | **OUT OF SCOPE** |

**“Có bằng chứng bước đầu” không tương đương “tất cả nhánh đã kiểm”.** Khi mô tả coverage, cần nói rõ **test assertion nào** đã được chạy và **những điều kiện nào** còn thiếu.

### 11.2. Trạng thái sau khi đối chiếu

Đề xuất phân biệt:

- **COVERED/VALIDATED:** operation có kịch bản phù hợp và assertion đạt.
- **DISCOVERED_ONLY:** đã thấy request/URL nhưng chưa có test cần thiết.
- **AUTH_GAP:** chỉ thấy 401/403 hoặc role không phù hợp, chưa đánh giá luồng hợp lệ.
- **STATE_GAP:** thiếu dữ liệu/tiền điều kiện.
- **INVENTORY_GAP:** operation có trong danh mục nhưng chưa thấy traffic.
- **DRIFT_OBSERVED_ONLY:** có traffic nhưng inventory không biết.
- **EXCLUDED/OUT_OF_SCOPE:** cố ý không test theo quyền; không tính như lỗi scan.
- **INCOMPLETE:** công cụ lỗi hoặc điều kiện kiểm chứng không đủ.
- **FINDING_CONFIRMED:** test thực tế chứng minh vi phạm một yêu cầu bảo mật; đây là trạng thái khác với thiếu coverage.

## 12. Đối chiếu qua nhiều role, tenant và trạng thái

### 12.1. Authenticated crawling không chỉ là “login thành công”

Một crawler có thể lưu cookie của **reader** và chỉ nhìn được giao diện reader. Những trang admin không xuất hiện trong session này là hành vi đúng theo thiết kế, không phải bằng chứng chúng không có ở backend.

Để đo độ phủ có ý nghĩa:

1. Xác định **role được phép test** và tài khoản giả tương ứng.
2. Với mỗi role, đặt một browser session và dữ liệu test độc lập.
3. Kiểm request **/api/me** hoặc endpoint tương đương để xác nhận role thật; không tin chỉ nhãn tên profile.
4. Ghi test case theo từng role và tenant.
5. Nếu cần kiểm truy cập chéo A/B, dùng tài nguyên giả được tạo trước và có phê duyệt.
6. Nếu thiếu quyền admin hoặc thiết bị xác thực, đánh dấu **AUTH_GAP**, không dùng token thật từ môi trường khác.

### 12.2. Workflow state làm thay đổi bề mặt thực tế

Một số API chỉ xuất hiện sau chuỗi hoạt động:

~~~mermaid
flowchart LR
    A["Login tài khoản test"] --> B["Tạo giỏ hàng giả"]
    B --> C["Thêm sản phẩm test"]
    C --> D["Tạo đơn draft"]
    D --> E["PATCH đơn draft"]
    E --> F["Đọc đơn đã cập nhật"]
~~~

Nếu crawler không tạo được đơn draft, nó không có ID hợp lệ cho **PATCH /orders/{id}**. Không nên điền ID ngẫu nhiên rồi coi response **404** là đã bao phủ cập nhật đơn.

Tách rõ hai lớp kiểm thử:

- **Discovery:** xác nhận operation có trong inventory hoặc đã xuất hiện.
- **Workflow execution/security:** tạo state hợp lệ, thực thi operation được phép và kiểm assertion.

Những thao tác tạo/sửa cần dữ liệu giả, giới hạn side effect, idempotency hoặc cơ chế reset; **không buộc Traditional Spider tự làm các bước nghiệp vụ ấy**.

### 12.3. Vai trò của data fixtures

Để phát hiện lỗi phân quyền hoặc input validation, danh mục nên tham chiếu **fixture**:

| Fixture | Owner | Vai trò | Dùng cho |
|---|---|---|---|
| order-A1 | test-user-A | reader/owner | A đọc tài nguyên của A |
| order-B1 | test-user-B | reader/owner | A bị từ chối đọc B |
| order-DRAFT | test-user-A | owner | PATCH trong trạng thái draft |
| report-ADMIN | test-admin | admin | GET báo cáo có quyền |
| missing-order | không có | reader | 404/không tồn tại |

Lưu ID thật trong môi trường test ở dạng có thể quản lý; không đưa thông tin khách hàng thật vào artifact.

## 13. Cách đọc 401, 403, 404, redirect và request trùng lặp

### 13.1. HTTP status là tín hiệu, không phải kết luận bảo mật

| Kết quả | Có thể có nghĩa gì? | Cần kiểm thêm |
|---|---|---|
| **200** | Endpoint xử lý thành công một request | Role/owner đúng? Body có dữ liệu không nên lộ? |
| **201/204** | Tạo hoặc xử lý thành công | Side effect thực tế và quyền đã được kiểm? |
| **301/302/307/308** | Chuyển hướng | Đích trong scope? Có follow hay đã dừng? |
| **400/422** | Request sai hoặc invalid | Do parser hay validator? Sink có side effect trước lỗi? |
| **401** | Không xác thực hoặc phiên không hợp lệ | Session hết hạn hay endpoint cần login? |
| **403** | Bị từ chối theo một điều kiện | Role đúng chưa? Có assertion quyền riêng? |
| **404** | Không tìm thấy hoặc che giấu tài nguyên | Route không tồn tại hay bị ẩn theo quyền? |
| **405** | Method không được hỗ trợ | Có route nhưng inventory method sai? |
| **429** | Rate limit | Crawler đã chạm giới hạn, cần giảm tải |
| **5xx** | Lỗi ứng dụng/hạ tầng | Không tự gọi là lỗ hổng, cần log và tái hiện có kiểm soát |

### 13.2. 404 không phải bằng chứng inventory sai tuyệt đối

Một backend có thể trả 404 khi tài nguyên của user khác để tránh tiết lộ sự tồn tại. Nếu một request tới **/orders/9999** trả 404, nguyên nhân có thể chỉ là ID không tồn tại, không chứng minh **GET /orders/{id}** chưa triển khai.

Để xác minh endpoint, dùng **ID của fixture có thật và role hợp lệ**. Với kết quả 404 trong một request vô quyền, giữ ghi chú về auth context thay vì tự xóa route khỏi inventory.

### 13.3. 405 có thể là tín hiệu lệch method

Nếu inventory ghi **POST /orders** nhưng crawler chỉ nhìn **GET /orders** và nhận 405, không nên match hai operation thành một. Cần đối chiếu route và method cụ thể, sau đó xác minh API contract đúng với runtime.

### 13.4. Trùng request không làm tăng số operation được bao phủ

Ví dụ crawler gửi **GET /products** mười lần với các query khác nhau. Có thể đó là mười trường hợp input hữu ích, nhưng với metric **operation discovery** chúng vẫn là **một operation**. Lưu các query variant riêng cho test coverage, không cộng vào số route đã phát hiện.

## 14. Đối chiếu và phát hiện chênh lệch đặc thù SPA/GraphQL/WebSocket

### 14.1. SPA: URL trình duyệt và API là hai danh mục khác nhau

Trong SPA, đường dẫn frontend như **/orders/2001** có thể chỉ là **client-side route**; server trả cùng một HTML shell, còn API thực tế là **GET /api/v1/orders/2001**. Vì vậy:

- Danh mục **UI route** ghi những màn hình và trạng thái điều hướng.
- Danh mục **API operation** ghi method/path được backend xử lý.
- Tệp đối chiếu có thể giữ **quan hệ UI action → API operations**, nhưng không gộp hai loại endpoint thành một.

Nếu AJAX Spider thấy **/orders/2001** trong browser, nó chưa chắc đã phát request API nếu SPA đang dùng cache hoặc state được preload. Đối chiếu **Network/History** để xác nhận request HTTP thực sự.

### 14.2. GraphQL: một URL không đại diện mọi operation

Giả sử inventory:

~~~text
POST /graphql
  query GetStock
  query GetOrder
  mutation CreateOrder
  mutation CancelOrder
~~~

Crawler nhìn thấy một request **POST /graphql** với **operationName=GetStock**. Nếu chỉ match method+path, báo cáo nhầm rằng cả GraphQL endpoint “đã được kiểm”. Khi đánh giá độ phủ:

- Tách theo **operationName/type** khi có.
- Với operation không đặt tên, cần nhận diện từ query document (sau parse), tránh so chuỗi thô.
- Lưu role, variable schema, state và authorization.
- Không tự thực hiện mutation có side effect chỉ để tăng coverage.

**GraphQL introspection/schema import** chỉ mô tả những operation có thể tồn tại, không đồng nghĩa các resolver đã được gọi với dữ liệu và role phù hợp.

### 14.3. WebSocket và thông điệp bất đồng bộ

Một handshake **GET /ws** hoặc kết nối tương đương có thể cho phép nhiều message:

~~~text
subscribe:orders
read:order
update:order
admin:statistics
~~~

Chỉ quan sát handshake không chứng minh đã kiểm message **update:order** hay quyền **admin:statistics**. Nếu phạm vi DAST có WebSocket, inventory phải tách **message type/action**, role/state và các phép thử độc lập. Một số crawler HTML không tự tạo/giải mã đầy đủ các frame này.

## 15. Làm thế nào xử lý chênh lệch mà không tạo false positive?

### 15.1. “Thiếu endpoint” là chẩn đoán discovery, không phải finding security

Giả sử **POST /api/v1/orders** xuất hiện trong OpenAPI nhưng không có trong History. Các kết luận có thể:

- Crawler chưa gửi vì chủ ý không thử mutation.
- Chưa có giỏ hàng hợp lệ.
- Tài khoản thiếu quyền.
- API spec đã lỗi thời.
- Route chưa triển khai.
- Scope bị cấu hình thiếu.

Cần xác định nguyên nhân trước khi gắn **security severity**. Không nên tạo alert “SQL injection” hay “Broken Access Control” chỉ vì endpoint chưa được phát hiện.

### 15.2. “Observed-only endpoint” cũng chưa tự là lỗ hổng

Một endpoint **/api/v1/debug/ping** được gọi và trả 200 có thể là:

- Chức năng health/debug hợp lệ nhưng spec chưa có.
- Endpoint chỉ trả dữ liệu vô hại trong staging.
- Route debug bị bỏ quên trong build.
- Endpoint thuộc một service khác sau gateway.
- Bằng chứng từ browser test chứ không phải scanner có chủ đích.

Để đánh giá bảo mật cần **threat model** và phản hồi thực tế. Báo cáo trước hết là **inventory drift**, chỉ thành finding security nếu xác minh có quyền truy cập không phù hợp, rò rỉ dữ liệu, cấu hình sai hoặc tác động khác.

### 15.3. Ma trận phân loại cho triage

| Quan sát | Nhãn phù hợp ban đầu | Khi nào thành finding? |
|---|---|---|
| Endpoint có trong spec nhưng crawler không thấy | INVENTORY_ONLY / COVERAGE_GAP | Chỉ khi test cụ thể phát hiện vi phạm |
| GET tới route admin trả 403 với reader | MATCHED + AUTH_GAP | Khi behavior đúng role hoặc phép kiểm từ chối trái yêu cầu |
| Route lạ trả 200 | OBSERVED_ONLY / INVENTORY_DRIFT | Khi phản hồi/quyền hoặc chức năng có vấn đề đã xác minh |
| Gọi PATCH không có fixture hợp lệ, trả 404 | STATE_GAP | Chỉ sau test với state đúng và kết quả sai |
| Route match nhiều template | AMBIGUOUS | Trước hết sửa mapping |
| Redirect ra ngoài scope | OUT_OF_SCOPE / BLOCKED | Có thể review open redirect trên host được phép mà không theo đích ngoài |
| Endpoint chưa chạy vì excluded | EXCLUDED | Không phải lỗi cần tự quét |
| Có SAST finding trên route chưa được crawler thấy | SAST_FINDING + DAST_GAP | Cần review mã và test được cấp phép, không bác bỏ SAST |

## 16. Báo cáo đối chiếu hữu ích cho đội phát triển và bảo mật

Một báo cáo tốt cần trả lời **operation nào thiếu**, **vì sao thiếu**, **ai sẽ xử lý**, **việc nào được phép làm**, thay vì chỉ đưa hai danh sách URL dài.

### 16.1. Cấu trúc báo cáo đề xuất

~~~text
reconciliation_run:
  environment: staging
  build: commit-hash-placeholder
  inventory_source: openapi + verified routes
  scanner: ZAP + manual browser
  scope: approved hosts, methods and excluded operations
  observed_operations: 6
  eligible_operations: 9
  excluded_operations: 1
  inventory_only_operations: 3
  observed_only_operations: 1
  authorization_gaps: 1
  warning: operation discovery is not security-validation coverage
~~~

Đây là báo cáo **minh họa theo bộ dữ liệu mục 7**, không phải kết quả một tool thật. Khi triển khai, gắn version cấu hình, thời gian, role, route details và evidence ID.

### 16.2. Dòng báo cáo theo operation

| Field | Ví dụ |
|---|---|
| **operation_key** | GET api.staging.example.test /api/v1/orders/{orderId} |
| **inventory_source** | OpenAPI + controller source |
| **observed_evidence** | O05 / request-ID / timestamp |
| **auth_context** | reader A, owner of order 2001 |
| **match_status** | MATCHED |
| **security_assertions** | A đọc được đơn của A |
| **missing_assertions** | A không xem được đơn của B |
| **risk_if_missing** | BOLA có thể bị bỏ sót |
| **next_action** | Thiết kế test A/B trên dữ liệu giả |
| **owner** | Orders Team |
| **policy** | Read-only test allowed |

### 16.3. Tiêu chí “xong” khi giải quyết coverage gap

Một issue thiếu endpoint chỉ nên đóng khi một trong những điều kiện được ghi rõ:

1. **Đã thực thi test được cấp phép** với auth/state/role phù hợp và lưu assertion.
2. **Đã xác minh không triển khai** endpoint trong build/môi trường cần kiểm và cập nhật inventory.
3. **Đã xác nhận out-of-scope/excluded** theo tài liệu phê duyệt.
4. **Đã gắn coverage gap được chấp nhận có thời hạn**, owner và kế hoạch bổ sung sau.
5. **Đã sửa mapping**, chứng minh request trước đó thực ra khớp operation đúng.

Đừng đóng bằng chú thích “scanner không hỗ trợ” mà không mô tả **phương án thay thế hoặc phạm vi còn thiếu**.

## 17. Đưa đối chiếu endpoint vào CI/CD

Một pipeline DevSecOps có thể dùng inventory được version-control kết hợp các artifact quan sát từ DAST để phát hiện **regression coverage** sau thay đổi.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build + unit/integration tests"]
    B --> C["SAST Semgrep / CodeQL"]
    C --> D["Deploy staging cô lập"]
    D --> E["Nạp inventory đúng build + scope"]
    E --> F["ZAP Traditional/AJAX/API import + browser tests"]
    F --> G["Thu evidence request thực tế theo role"]
    G --> H["Normalize & reconcile offline"]
    H --> I{"Có mismatch hoặc coverage gap mới?"}
    I -- "Có" --> J["Review owner, policy và nguyên nhân"]
    J --> K["Bổ sung test / sửa inventory / ghi ngoại lệ"]
    I -- "Không" --> L["Triage findings và lưu báo cáo"]
    K --> L
    L --> M["Release quality gate"]
~~~

### 17.1. Không nên dùng một con số coverage làm gate duy nhất

Một gate phù hợp hơn có thể kiểm:

- Có **inventory đúng phiên bản build** hay không.
- Crawler/DAST job có **chạy thành công** hay bị timeout/auth failure.
- Có **request chủ động ngoài scope** không.
- Những **operation trọng yếu** có test assertion theo role/state cần thiết hay không.
- Có **operation mới không được ghi nhận** hoặc route cũ bị mất bất thường không.
- Có **coverage gap mới** chưa có owner/kế hoạch không.
- Finding SAST/DAST nghiêm trọng đã được triage và giải quyết theo policy chưa.

Ví dụ **không** nên tuyên bố mọi hệ thống phải đạt 100% crawler coverage, vì nhiều operation ghi dữ liệu hoặc admin **không được phép tự khám phá** bằng spider. Đặt chỉ tiêu trên **tập đủ điều kiện theo phương pháp kiểm thử**, và tách những operation cần test thủ công.

### 17.2. Phân biệt các trạng thái pipeline

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **PASS** | Job và assertions mục tiêu đạt trong scope đã duyệt | Lưu artifact |
| **FAIL** | Test bảo mật xác minh thất bại hoặc vi phạm policy | Sửa code/cấu hình, test lại |
| **INCOMPLETE** | Scanner không chạy đủ, auth/state hỏng hoặc dữ liệu thiếu | Không coi là PASS |
| **COVERAGE_GAP** | Một số operation/role/state chưa được test | Review ưu tiên và owner |
| **INVENTORY_DRIFT** | Thực tế và contract/source khác nhau | Xác minh, cập nhật đúng nguồn |
| **EXCLUDED** | Không được phép tự động test | Giữ ngoại lệ, không chạy vượt quyền |
| **ACCEPTED_EXCEPTION** | Ngoại lệ có phê duyệt và thời hạn | Theo dõi kỳ xem xét lại |

**Lưu artifact tối thiểu:** commit, environment, inventory version, spec/source, scope, scanner version, auth context không chứa secret, loại crawler, thời gian, thống kê operation, mismatch list, evidence IDs, role/test assertions và trạng thái triage.

### 17.3. Vai trò của Semgrep và CodeQL

SAST có thể bổ sung:

- Route khai báo trong controller/router.
- Endpoint backend có source/sink injection hoặc thiếu kiểm quyền.
- HTTP client tạo request tới dịch vụ ngoài.
- Những thay đổi code tạo operation mới mà OpenAPI chưa cập nhật.
- Đường đi taint giữa input và sink cho việc thiết kế test runtime.

Tuy nhiên, Semgrep hoặc CodeQL **không tự xác nhận route đã được deploy**, và một crawler không tìm thấy route **không chứng minh finding SAST là false positive**. Khi hai nguồn khác nhau, điều tra version, host, feature flag, build, role và endpoint mapping.

## 18. Bài thực hành: đọc bảng đối chiếu và quyết định hành động

### Bài A — Route có ID động

**Dữ kiện:** inventory có **GET /orders/{id}**; History có **GET /orders/2001**, **GET /orders/2002**, **GET /orders/2003**.

**Câu hỏi:** đã khám phá ba endpoint hay một operation?

**Đáp án:** Ở mức operation REST, đó là **một GET route template** với ba instance dữ liệu. Có thể ghi ba mẫu input/state riêng, nhưng không cộng thành ba operation độc lập.

### Bài B — Cùng path, khác method

**Dữ kiện:** inventory ghi **POST /orders**, History chỉ có **GET /orders**.

**Câu hỏi:** có tính POST là đã được crawler bao phủ không?

**Đáp án:** **Không.** Method là phần của operation key. POST vẫn là INVENTORY_ONLY hoặc cần kịch bản test tạo dữ liệu được cấp phép.

### Bài C — API admin nhận 403

**Dữ kiện:** inventory có **GET /admin/reports** cho admin. Crawler reader gọi URL này và nhận 403.

**Câu hỏi:** route có được quan sát không? Có được coi admin đã được test không?

**Đáp án:** Route+method **đã được quan sát**, nhưng chưa chạy với admin hợp lệ. Ghi **MATCHED + AUTH_GAP**, và có thể thêm assertion kiểm reader bị từ chối.

### Bài D — Crawler tìm thấy endpoint không có trong spec

**Dữ kiện:** O07 ghi **GET /api/v1/debug/ping** trả 200; OpenAPI không liệt kê.

**Câu hỏi:** đây có chắc là lỗ hổng không?

**Đáp án:** **Chưa.** Ghi **OBSERVED_ONLY / INVENTORY_DRIFT**, đối chiếu owner, gateway và mục đích endpoint. Chỉ báo security finding khi có hành vi/rủi ro không phù hợp được xác minh.

### Bài E — Crawler không gửi PATCH

**Dữ kiện:** **PATCH /orders/{id}** không xuất hiện. Ứng dụng yêu cầu đơn ở trạng thái draft và chủ hệ thống không cho spider tự sửa dữ liệu.

**Câu hỏi:** có nên cho spider tự thử hàng loạt ID để tăng coverage?

**Đáp án:** **Không.** Dùng fixture draft và integration test/manual test đã cấp phép; nếu chưa đủ quyền thì ghi coverage gap hoặc excluded. Không biến thiếu discovery thành lý do quét vượt phạm vi.

### Bài F — Import OpenAPI làm Sites tree lớn hơn

**Dữ kiện:** sau import OpenAPI, ZAP hiển thị thêm 40 operation; History không có thêm request.

**Câu hỏi:** metric “operation exercised” có tăng không?

**Đáp án:** **Không.** Import làm tăng inventory/discovered definitions, không phải bằng chứng các operation đã được gửi hoặc xác minh. Phải đo bằng request/response và assertions thật.

### Bài G — SPA không hiển thị API trong Traditional Spider

**Dữ kiện:** HTML ban đầu chỉ có một div root và script bundle, nhưng browser test sau login thấy nhiều fetch tới API.

**Câu hỏi:** nên dùng thêm gì?

**Đáp án:** AJAX Spider/browser-based exploration, manual browse theo workflow hoặc API import/test; vẫn phải cấu hình auth, context, scope và đo đúng request thực tế.

### Bài H — GraphQL cùng một path

**Dữ kiện:** inventory có query GetStock, query GetOrder, mutation CancelOrder. History chỉ có POST /graphql gọi GetStock.

**Câu hỏi:** coverage là 1/1 endpoint hay 1/3 operation?

**Đáp án:** Cả hai cách đếm có mục đích khác nhau. Ở mức **HTTP path**, đã nhìn thấy một route; ở mức **GraphQL operation**, chỉ **1/3** trong danh mục đã được quan sát. Cần báo rõ metric và không tự chạy mutation chưa được phê duyệt.

### Bài I — 404 với ID không tồn tại

**Dữ kiện:** crawler gọi GET /orders/999999 và nhận 404.

**Câu hỏi:** xóa endpoint khỏi inventory vì “không tồn tại”?

**Đáp án:** **Không.** ID có thể không tồn tại hoặc bị ẩn theo quyền. Dùng fixture ID hợp lệ và role phù hợp để xác minh route triển khai.

### Bài J — Phát hiện SAST nhưng DAST không thấy route

**Dữ kiện:** CodeQL báo luồng request tới SQL query trong controller; crawler chưa phát hiện route controller đó.

**Câu hỏi:** có thể kết luận finding CodeQL sai?

**Đáp án:** **Chưa.** Kiểm build/deployment, mapping/controller, auth/state và route coverage. Thiếu DAST evidence là một khoảng trống kiểm thử, không phải bằng chứng SAST false positive.

## 19. Bảng kiểm cho buổi đối chiếu endpoint

- [ ] Inventory có nguồn gốc, version, environment, owner và tình trạng triển khai.
- [ ] Từng operation phân biệt scheme, host, port, method và route template.
- [ ] Đã liệt kê các API không có link trên UI, route SPA, GraphQL và WebSocket nếu thuộc scope.
- [ ] Đã đánh dấu operation có side effect, manual-only và excluded.
- [ ] ZAP Context/Scope và chính sách egress phù hợp phạm vi được cấp phép.
- [ ] Đã ghi loại crawler, seed URL, auth role, run duration và lỗi.
- [ ] Đã phân biệt endpoint **imported/discovered** với request **observed/exercised**.
- [ ] Đã chuẩn hóa URL bằng parser, không match substring.
- [ ] Đã match method và version/base path, không gộp URL theo tên gần giống.
- [ ] Route động được match theo segment; trường hợp ambiguous được đánh dấu.
- [ ] Query, content type, status và auth context còn trong evidence cho test coverage.
- [ ] Đã phân loại inventory-only, observed-only, excluded, ambiguous và role/state gaps.
- [ ] 401/403/404/405 được giải thích theo từng request, không tự kết luận route thiếu.
- [ ] Đã xác minh những endpoint critical bằng tài khoản và fixture có quyền.
- [ ] Đã có assertions về authn/authz/validation hoặc ghi rõ chưa kiểm.
- [ ] Crawler không tự thực thi mutation/thanh toán/xóa dữ liệu ngoài quyền.
- [ ] Mọi endpoint mới ngoài inventory được đưa qua xác nhận owner/scope trước active testing.
- [ ] Không tính excluded endpoint vào mẫu số coverage được phép kiểm tự động.
- [ ] Báo cáo có version, evidence IDs, chênh lệch, nguyên nhân, owner và next action.
- [ ] Pipeline phân biệt PASS, FAIL, INCOMPLETE, COVERAGE_GAP và INVENTORY_DRIFT.

## Tài liệu tham khảo

- [OWASP ZAP — Documentation](https://www.zaproxy.org/docs/) — tổng quan proxy, spider, API import, scope và các tính năng DAST.
- [OWASP ZAP — Traditional Spider](https://www.zaproxy.org/docs/desktop/addons/spider/) — khả năng khám phá liên kết và giới hạn thực thi.
- [OWASP ZAP — AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — khám phá qua trình duyệt và JavaScript.
- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — nhập định nghĩa API để khám phá operation.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — tổ chức job và báo cáo kiểm thử.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — lập kế hoạch khám phá và kiểm thử bề mặt web.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — phương thức, đường dẫn, schema, operationId và security requirement.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — nguy cơ quyền truy cập, authentication và các bề mặt API cần ưu tiên.
- [CodeQL Documentation](https://codeql.github.com/docs/) và [Semgrep Documentation](https://semgrep.dev/docs/) — bổ sung bằng chứng từ mã nguồn và mô hình data flow cho DAST.

**Ghi nhớ:** inventory cho biết **những operation cần hiểu và quản lý**; crawler cho biết **những gì công cụ thực sự khám phá hoặc quan sát trong một ngữ cảnh cụ thể**. So khớp cần tôn trọng **method, host, route, role, state và scope**; chênh lệch phải được phân loại thành thiếu khám phá, lệch tài liệu, thiếu quyền, loại trừ có chủ đích hoặc tình huống chưa xác minh. **Không đánh đồng số URL với độ phủ bảo mật**. Kết hợp dữ liệu từ OpenAPI, source/SAST, ZAP và test runtime, rồi quản lý coverage gaps như một phần có trách nhiệm của CI/CD.
