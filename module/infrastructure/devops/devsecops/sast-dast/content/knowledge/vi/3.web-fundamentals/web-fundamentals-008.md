# Khác biệt bề mặt kiểm thử của ứng dụng nhiều trang và ứng dụng SPA

Một website có thể trông giống nhau đối với người sử dụng nhưng lại bộc lộ những **bề mặt kiểm thử bảo mật** rất khác nhau. Với **ứng dụng nhiều trang (multi-page application — MPA)**, điều hướng thường yêu cầu máy chủ trả về một tài liệu HTML mới. Với **ứng dụng một trang (single-page application — SPA)**, trình duyệt thường tải một bộ khung HTML và mã JavaScript, sau đó cập nhật giao diện bằng dữ liệu từ API mà không tải lại toàn bộ trang.

Sự khác biệt này tác động trực tiếp đến cách tìm endpoint, kiểm tra xác thực và phân quyền, khám phá các trạng thái giao diện, đọc kết quả quét và đánh giá độ phủ của công cụ DAST. Một lượt quét có thể thành công về mặt kỹ thuật nhưng vẫn bỏ sót phần lớn luồng nghiệp vụ của SPA nếu scanner chỉ nhìn thấy trang HTML ban đầu.

Bài học thuộc chương **Nền tảng web** của mô-đun **DEVSECOPS_SAST_DAST**. Trong phạm vi phân biệt **SAST (phân tích bảo mật tĩnh)** và **DAST (kiểm thử bảo mật động)**, chúng ta sẽ kết hợp góc nhìn mã nguồn với hành vi HTTP thực tế để lựa chọn phép kiểm tra phù hợp, xác minh cảnh báo, hạn chế cảnh báo sai và tích hợp Semgrep, CodeQL, OWASP ZAP vào CI/CD.

**Sau bài học, bạn có thể:**

- Nhận diện luồng HTTP và luồng điều hướng thường gặp của MPA, SPA và ứng dụng lai.
- Lập bản đồ bề mặt kiểm thử: trang HTML, form, API, tài nguyên tĩnh, phiên đăng nhập, đường dẫn động và trạng thái trình duyệt.
- Giải thích vì sao crawler thông thường có thể bỏ sót tuyến client-side hoặc API chỉ xuất hiện sau tương tác JavaScript.
- Kiểm tra xác thực, phân quyền, XSS, CSRF, cache, CORS và dữ liệu nhạy cảm theo đúng kiến trúc ứng dụng.
- Tạo kế hoạch kết hợp SAST (Semgrep/CodeQL), DAST (ZAP) và test API có tài khoản trên CI/CD.

## 1. “Bề mặt kiểm thử” nghĩa là gì?

**Bề mặt kiểm thử** là tập hợp những vị trí và hành vi có thể cần kiểm chứng: đường dẫn URL, phương thức HTTP, form, tham số, API, cookie, token, mã JavaScript tải về, vai trò người dùng, trạng thái giao diện, luồng chuyển tiếp và cấu hình ứng dụng đang chạy.

Khái niệm gần với **attack surface (bề mặt tấn công)** nhưng dùng góc nhìn công việc kiểm thử: ta cần biết các điểm có thể nhận dữ liệu hoặc thay đổi hành vi để thiết kế test và đánh giá phần nào đã được kiểm tra. Không phải mọi endpoint đều có lỗ hổng, và không phải mọi lỗi đều hiện rõ từ URL.

Đối với mỗi điểm kiểm tra, nên ghi ít nhất:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Đường vào | URL, form, API operation, WebSocket event hay route phía client? |
| Đầu vào | Path parameter, query, form body, JSON, header, file upload, sự kiện? |
| Ngữ cảnh | Chưa đăng nhập, tài khoản thường, quản trị viên, tài khoản thuộc tenant nào? |
| Trạng thái | Trước/sau đăng nhập, tạo bản ghi, xác nhận, đổi tab hoặc phân quyền? |
| Đầu ra | HTML, JSON, redirect, trạng thái HTTP, cookie, DOM, cache hay side effect? |
| Kỳ vọng | Dữ liệu nào được trả, ai được quyền truy cập, hành động nào bị từ chối? |
| Bằng chứng | Request/response đã làm sạch, kết quả test, trace, vị trí code? |

**Điểm mấu chốt:** số lượng trang HTML tìm thấy không phải là thước đo đầy đủ cho bề mặt kiểm thử. Một SPA có thể chỉ trả một tài liệu HTML nhưng tương tác với hàng chục API. Ngược lại, một MPA có nhiều trang nhưng các trang dùng chung một API hoặc một dịch vụ xác thực.

## 2. Luồng hoạt động của MPA, SPA và ứng dụng lai

### 2.1. MPA: mỗi điều hướng thường tương ứng một lần tải tài liệu mới

MPA truyền thống thường dùng route của máy chủ để ánh xạ URL thành HTML. Ví dụ người dùng từ trang danh sách đơn hàng bấm xem chi tiết:

~~~http
GET /orders HTTP/1.1
Host: shop.example.test
Cookie: session=<session-test>
~~~

Máy chủ trả HTML danh sách. Sau khi người dùng bấm liên kết tới đơn hàng 42, trình duyệt gửi một request khác:

~~~http
GET /orders/42 HTTP/1.1
Host: shop.example.test
Cookie: session=<session-test>
~~~

Máy chủ kiểm tra phiên và quyền, truy vấn dữ liệu, rồi kết xuất HTML cho trang chi tiết. Trình duyệt có thể tải lại tài nguyên cần thiết; việc chuyển trang thường tạo một tài liệu mới và khởi tạo lại môi trường JavaScript của trang.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant S as Server ứng dụng
    participant D as Cơ sở dữ liệu
    U->>B: Mở /orders
    B->>S: GET /orders
    S->>D: Lấy danh sách được phép xem
    D-->>S: Dữ liệu
    S-->>B: HTML danh sách
    U->>B: Bấm /orders/42
    B->>S: GET /orders/42
    S->>D: Kiểm tra quyền và lấy đơn 42
    D-->>S: Dữ liệu được phép
    S-->>B: HTML chi tiết / lỗi quyền
~~~

Dấu hiệu thường thấy: HTML trả về chứa nội dung của trang, các liên kết **a href**, form có **action/method**, redirect HTTP (302/303/307/308), cookie phiên, các tham số đường dẫn hoặc query.

**Không nên suy ra “MPA = không có JavaScript”.** MPA vẫn có thể gọi API qua fetch/AJAX, dùng component tương tác, thậm chí tải từng phần giao diện. Cần quan sát luồng thực tế.

### 2.2. SPA: tải bộ khung, chuyển route và lấy dữ liệu khi chạy

SPA thường bắt đầu bằng yêu cầu tới **/** hoặc **/app**; máy chủ hoặc CDN trả **index.html** và các bundle JavaScript/CSS. Sau khi JavaScript chạy, client router điều khiển thay đổi giao diện và gọi API.

Ví dụ người dùng vào **/app/orders/42**:

~~~http
GET /app/orders/42 HTTP/1.1
Host: shop.example.test
~~~

Server/CDN có thể trả **index.html** cho mọi route phía client, để JavaScript xác định trang cần vẽ. Sau khi tải mã, ứng dụng phát sinh thêm request:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
Cookie: session=<session-test>
Accept: application/json
~~~

Response JSON được dùng để tạo DOM. Khi người dùng chuyển sang đơn khác, SPA có thể dùng **History API** để đổi URL và gọi **/api/orders/43** mà không yêu cầu thêm một tài liệu HTML mới. SPA cũng có thể dùng hash route như **/#/orders/42**; phần sau dấu **#** không được gửi lên máy chủ trong request HTTP, nên server không thể phân quyền dựa vào hash route.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt / Router
    participant C as Web server / CDN
    participant A as API backend
    participant D as Cơ sở dữ liệu
    U->>B: Mở /app/orders/42
    B->>C: GET /app/orders/42
    C-->>B: index.html + JS/CSS
    Note over B: JavaScript khởi chạy và xác định route
    B->>A: GET /api/orders/42 + phiên
    A->>D: Kiểm tra quyền và lấy đơn 42
    D-->>A: Dữ liệu được phép
    A-->>B: JSON / lỗi quyền
    Note over B: Render giao diện từ response
    U->>B: Chuyển sang /app/orders/43
    Note over B: Router đổi URL, không tải lại HTML
    B->>A: GET /api/orders/43 + phiên
    A-->>B: JSON / lỗi quyền
~~~

Ở đây, điểm kiểm thử quan trọng thường nằm ở **API**, **mã xử lý DOM**, **cơ chế lưu và gửi thông tin xác thực**, **route guard**, **trạng thái ứng dụng** và **lưu lượng phát sinh sau tương tác**.

**Không nên suy ra “SPA = API trên một origin khác”.** SPA có thể gọi API cùng origin, khác subdomain, qua API gateway hoặc dùng GraphQL; mỗi cấu hình có ảnh hưởng khác nhau đến CORS, cookie và phạm vi scan.

### 2.3. Ứng dụng lai: phân loại theo luồng, không chỉ theo nhãn dự án

Nhiều ứng dụng hiện đại dùng **server-side rendering (SSR)**, **static site generation (SSG)**, **hydration**, tải dữ liệu từng phần hoặc chuyển route trên client. Một trang được server render trước có thể tiếp tục hoạt động giống SPA sau hydration. Mặt khác, một trang MPA có thể nhúng một widget SPA để xử lý chat hoặc thanh toán.

Vì vậy, trong kiểm thử hãy ghi **mỗi luồng được vận hành thế nào**: endpoint trả HTML nào, JavaScript nào điều hướng, API nào được gọi và kiểm soát quyền nằm ở đâu. Một hệ thống có thể vừa có bề mặt MPA vừa có bề mặt SPA.

## 3. So sánh bề mặt kiểm thử: MPA và SPA

| Khía cạnh | MPA truyền thống (thường gặp) | SPA (thường gặp) | Hệ quả đối với kiểm thử |
|---|---|---|---|
| Điều hướng | Request tài liệu HTML mới đến server | Client router đổi view/URL; gọi API bổ sung | Crawler chỉ đọc link HTML có thể thiếu route SPA |
| Vị trí dữ liệu | HTML được server render; đôi khi có JSON | Phần lớn dữ liệu qua REST/GraphQL/API, đôi khi render sẵn | Cần liệt kê cả trang HTML lẫn operation API |
| Khám phá chức năng | Link, form action, redirect, sitemap | JavaScript route, nút động, API gọi sau đăng nhập/tương tác | Dùng browser có thực thi JavaScript và quan sát Network |
| Xác thực | Thường cookie phiên server | Cookie hoặc token qua header, tùy kiến trúc | Kiểm đúng cách mang thông tin xác thực, refresh và logout |
| Phân quyền | Server phải kiểm tra route và thao tác | API/server phải kiểm tra mọi operation; route guard chỉ là UX | Không coi việc ẩn nút hoặc chặn route ở client là quyền thật |
| CSRF | Thường đáng chú ý với form và cookie | Vẫn có nếu browser tự gửi cookie đến API | Đánh giá theo cơ chế credential và hành động thay đổi trạng thái |
| XSS | Có thể xuất hiện qua template HTML và đầu ra server | Có thể xuất hiện trong DOM sink, render HTML và thư viện client | Kết hợp review template/JS với kiểm thử hành vi |
| CORS | Có thể không liên quan nếu request cùng origin | Dễ gặp hơn khi UI và API khác origin | Kiểm cấu hình origin/credential trên API thực, không coi CORS là ủy quyền |
| Cache | HTML, CDN, trang và dữ liệu có thể được cache | Bundle JS, API response, browser cache, service worker | Kiểm rò rỉ dữ liệu sau logout, sai cache key và tài nguyên cũ |
| Độ phủ ZAP/crawler | Spider truyền thống thường tìm được nhiều liên kết/form | Cần duyệt bằng trình duyệt, AJAX Spider, script và API import | So sánh endpoint đã quan sát với danh sách dự kiến |
| Báo cáo bằng chứng | URL trang, HTML, form, cookie, redirect | URL API, JSON, token/cookie, route, state, DOM | Ghi request thật và ngữ cảnh người dùng, không chỉ ảnh màn hình |
| Mã nguồn liên quan | Template, controller, middleware, validation | Client bundle/source, router, state, API handler, middleware | Semgrep/CodeQL cần quét đúng cả client lẫn backend |

Bảng mô tả xu hướng phổ biến, **không phải quy tắc tuyệt đối**. Rủi ro cụ thể phụ thuộc thiết kế, kỹ thuật xác thực, nơi lưu dữ liệu, chính sách cache và cách triển khai.

## 4. Tìm đầy đủ bề mặt kiểm thử của từng kiến trúc

### 4.1. Với MPA: bắt đầu từ tài liệu HTML, form và redirect

Khi phân tích MPA, tạo danh sách theo **route + HTTP method + ngữ cảnh quyền**. Một route **/orders** có thể có **GET** để xem danh sách và **POST** để tạo đơn; không nên gộp chúng thành “đã quét URL /orders”.

Ví dụ:

| Chức năng | Request | Thành phần cần quan sát |
|---|---|---|
| Trang đăng nhập | **GET /login**, **POST /login** | Form, cookie, redirect, lỗi xác thực, chống brute force |
| Danh sách đơn | **GET /orders** | Session, dữ liệu theo chủ sở hữu, pagination |
| Chi tiết đơn | **GET /orders/{id}** | Phân quyền đối tượng, cache, thông tin nhạy cảm |
| Thay đổi địa chỉ | **POST /profile/address** | CSRF, validation, xác thực lại nếu cần |
| Tải hóa đơn | **GET /orders/{id}/receipt** | Phân quyền file, content type, cache, download |
| Đăng xuất | **POST /logout** hoặc endpoint theo thiết kế | Vô hiệu hóa phiên và dữ liệu riêng tư lưu ở trình duyệt |

Cách khám phá thực tế:

1. Xem liên kết và form trong HTML, sitemap hoặc tài liệu route được chia sẻ.
2. Duyệt qua luồng có đăng nhập và các vai trò; ghi request khi submit form, tìm kiếm, tải file, phân trang.
3. Quan sát redirect, phương thức HTTP, cookie, header chống cache và các route chỉ lộ sau thao tác.
4. Đối chiếu với danh sách chức năng từ đội phát triển để tìm luồng crawler chưa đi qua.

**Dễ bỏ sót:** form cần đi qua nhiều bước, trang chỉ có link trong menu sau đăng nhập, endpoint file export, API được JavaScript trên trang MPA gọi ngầm và thao tác POST không có link trực tiếp.

### 4.2. Với SPA: quan sát ứng dụng sau khi JavaScript đã chạy

Với SPA, chỉ tải **index.html** thường cho rất ít thông tin về hành vi thực. Cần mở ứng dụng trong trình duyệt có thực thi JavaScript, đăng nhập bằng tài khoản kiểm thử và đi qua các trạng thái khác nhau.

Ghi lại các thành phần:

- **Client routes:** **/app/orders**, **/app/orders/:id**, **/app/settings**, route lồng nhau và route chỉ hiện theo vai trò.
- **REST/GraphQL operations:** đường dẫn, method, JSON schema, GraphQL operation, query/mutation; với GraphQL một URL **/graphql** có thể đại diện nhiều hành động.
- **WebSocket hoặc SSE:** endpoint kết nối, thông điệp mà client gửi/nhận, cơ chế xác thực và kiểm quyền theo sự kiện; không thể đánh giá hết chỉ bằng danh sách HTTP GET/POST.
- **Tải lên/tải xuống:** presigned URL, object storage, export, file preview và dữ liệu liên kết trong response.
- **Xác thực và phiên:** cookie, Authorization header, làm mới phiên, thay đổi vai trò, logout, hết hạn token, nhiều tab.
- **Đầu vào từ trình duyệt:** query, hash, localStorage, sessionStorage, dữ liệu từ postMessage, file được kéo thả, nội dung server trả về.
- **Tài nguyên phía client:** bundle JavaScript, lazy-loaded chunk, source map khi có, dynamic import và service worker.
- **Trạng thái chỉ xuất hiện sau tương tác:** wizard, modal, nút ở menu phụ, mục phụ thuộc feature flag hoặc quyền.

Một chu trình khám phá có kiểm soát:

1. Mở Developer Tools, chọn **Network**, giữ lại request trong lúc chuyển route và lọc **Fetch/XHR**, **WS**, **Doc** khi cần.
2. Khởi động từ phiên chưa đăng nhập; ghi request khởi tạo, script bundle và response API.
3. Đăng nhập bằng tài khoản thử nghiệm; đi qua từng chức năng quan trọng, theo dõi request và những thay đổi DOM.
4. Lặp với tài khoản khác vai trò/tenant; so sánh **operation và khả năng truy cập thực tế**, không chỉ menu hiển thị.
5. Lập inventory method + path/operation + tham số + credential + mức truy cập + trạng thái khởi tạo.
6. Đối chiếu inventory quan sát được với OpenAPI, GraphQL schema được cấp, tài liệu nghiệp vụ và log/test của đội phát triển (nếu có quyền).

**Ví dụ dễ nhầm:** trình duyệt chỉ gửi **GET /app/orders/42** khi tải lần đầu và server trả 200, nhưng dữ liệu thật được lấy bởi **GET /api/orders/42**. Việc scanner quét thành công **/app/orders/42** không có nghĩa scanner đã kiểm tra API lấy đơn hàng.

### 4.3. Tính độ phủ theo hoạt động, không chỉ số URL

Có thể dùng một ma trận đơn giản để xác định bề mặt đã được quét. Ví dụ SPA có **10 API operations** quan trọng, gồm một số API chỉ hiện sau đăng nhập. Công cụ đã quan sát **6/10** operation; đó là **60% operation trong phạm vi đã liệt kê**, chứ không phải 60% bảo mật hay 60% lỗ hổng đã được kiểm tra.

Với mỗi operation, cần phân biệt:

- **Đã phát hiện:** công cụ biết endpoint/operation tồn tại.
- **Đã gửi request hợp lệ:** có đủ thông tin phiên và trạng thái để nhận response nghiệp vụ.
- **Đã chạy phép kiểm tra:** có kiểm tra phù hợp như input validation, quyền đối tượng hoặc response header.
- **Đã xác minh kết quả:** đã đối chiếu với kỳ vọng, bằng chứng và xử lý cảnh báo.

Số URL càng nhiều không nhất thiết càng tốt: một SPA dùng GraphQL có thể chỉ có một URL, trong khi các query/mutation và role combinations tạo ra bề mặt lớn.

## 5. Điểm kiểm tra bảo mật quan trọng trong MPA

### 5.1. Xác thực, cookie và chuyển hướng

Kiểm tra cookie phiên ở phản hồi đăng nhập và các request kế tiếp: thuộc tính **Secure**, **HttpOnly**, **SameSite** theo nhu cầu hệ thống; mức độ hết hạn; thay phiên sau đăng nhập; hành vi logout; phân biệt các vai trò. Kiểm tra mọi redirect đưa người dùng sang trang nội bộ hoặc URL nhận từ tham số, đặc biệt nếu ứng dụng hỗ trợ **returnUrl**, **next** hoặc cơ chế tương tự.

Các yêu cầu truy cập trang riêng tư phải được kiểm tra **phía server**. Nếu người dùng chưa đăng nhập và trình duyệt bị redirect tới **/login**, cần xác nhận tài liệu HTML riêng tư không được gửi trong body trước khi redirect.

### 5.2. Form, CSRF và tính toàn vẹn thao tác

Form MPA thường đi qua request POST/PUT/PATCH/DELETE. Khi trình duyệt tự gửi cookie phiên, endpoint thay đổi trạng thái có thể cần biện pháp chống **cross-site request forgery (CSRF)**, ví dụ CSRF token và/hoặc chính sách SameSite/Origin phù hợp.

Không kết luận form an toàn chỉ vì có trường hidden. Trường hidden vẫn là dữ liệu client và có thể bị sửa. Bất kỳ thay đổi quyền, tiền, địa chỉ hoặc chủ sở hữu nào cũng cần kiểm tra ở server.

### 5.3. Render HTML, XSS và lộ thông tin

MPA dễ có điểm nhận input được đưa vào HTML do server render. Review cách template engine **escape theo ngữ cảnh** (HTML text, attribute, URL, JavaScript), tránh sử dụng cơ chế bỏ escape một cách tùy tiện; đối chiếu với response thật để biết dữ liệu có được encode hợp lệ hay không.

Khi trả dữ liệu riêng tư, kiểm **Cache-Control**, proxy/CDN, đường dẫn download và dữ liệu nhạy cảm trong HTML. Những điểm này cũng có thể xuất hiện trong SPA; với MPA chúng thường lộ ngay trên response tài liệu.

## 6. Điểm kiểm tra bảo mật quan trọng trong SPA

### 6.1. Client route và API: ẩn giao diện không phải phân quyền

Một SPA có thể chặn route **/app/admin** nếu tài khoản không có vai trò quản trị. Đây là tính năng giao diện hợp lý nhưng **không thay thế kiểm tra quyền tại API**.

Ví dụ code phía client:

~~~javascript
if (currentUser.role !== "admin") {
  router.navigate("/app/forbidden");
}
~~~

Đoạn này chỉ quyết định người dùng có thấy màn hình quản trị hay không. API thao tác quản trị vẫn phải xác minh quyền server-side cho **từng request**. Người dùng có thể gửi request HTTP độc lập với giao diện; không thể dựa vào việc nút không xuất hiện để kết luận đã bảo vệ chức năng.

Cần kiểm tra:

- **BFLA (Broken Function Level Authorization):** tài khoản thường có gọi được operation dành cho quản trị không?
- **BOLA/IDOR (Broken Object Level Authorization):** tài khoản A có truy xuất hoặc sửa object của B không?
- **Mass assignment/overposting:** API có cho sửa trường server không cho phép, như role, ownerId, price không?
- **Đa tenant:** mỗi request có bị ràng buộc vào tenant thích hợp hay không?
- **Truy cập lại sau logout hoặc đổi quyền:** API có từ chối session cũ hoặc credential đã hết hiệu lực không?

### 6.2. DOM-based XSS và dữ liệu từ API

Trong SPA, nhiều dữ liệu được ghép vào DOM sau khi request hoàn thành. Điểm nguy hiểm thường nằm ở việc đưa chuỗi không đáng tin vào **HTML sink** không an toàn. Ví dụ code rủi ro:

~~~javascript
const params = new URLSearchParams(window.location.search);
const displayName = params.get("name") ?? "bạn";
document.getElementById("welcome").innerHTML = displayName;
~~~

Nếu **displayName** đến từ query string chưa được kiểm soát, sử dụng **innerHTML** có thể khiến trình duyệt diễn giải nội dung thành HTML. Trong tình huống chỉ cần hiển thị văn bản, thay bằng:

~~~javascript
const params = new URLSearchParams(window.location.search);
const displayName = params.get("name") ?? "bạn";
document.getElementById("welcome").textContent = displayName;
~~~

Khi thực sự phải hỗ trợ HTML giàu định dạng, cần cơ chế xử lý nội dung phù hợp (sanitization được duy trì, giới hạn tag/attribute, chính sách CSP hỗ trợ), không tự viết bộ lọc vài ký tự. Cần xem cả **nguồn dữ liệu** (URL, API, postMessage, storage) và **điểm đưa vào DOM** (innerHTML, insertAdjacentHTML, thao tác URL hoặc DOM tương đương).

**Lưu ý:** React, Vue, Angular và template library có cơ chế escape riêng trong những ngữ cảnh thông thường, nhưng ứng dụng vẫn có thể tạo XSS khi dùng API render HTML không an toàn, cấu hình nguy hiểm hoặc thư viện bên thứ ba.

### 6.3. Token, cookie, CSRF và XSS có quan hệ thế nào?

SPA không áp đặt một cơ chế xác thực cố định.

| Cách xác thực | Cần kiểm tra | Hệ quả bảo mật |
|---|---|---|
| Cookie phiên có **HttpOnly** | Secure, SameSite, CSRF protection, session expiry, logout | JS không đọc trực tiếp cookie HttpOnly, nhưng browser có thể tự gửi cookie; CSRF vẫn phải được đánh giá |
| Access token qua **Authorization: Bearer** | Nơi lưu token, refresh, hết hạn, phạm vi quyền, lỗi 401/403 | Header không tự động được gắn vào request cross-site thông thường; XSS vẫn có thể thao tác trên quyền của phiên |
| Token trong **localStorage/sessionStorage** | Khả năng JS đọc, thời gian tồn tại, xóa sau logout, quyền domain | Script chạy cùng origin có thể đọc; XSS có thể làm lộ token |
| Token chỉ giữ trong memory | Refresh/reload, lifetime, xử lý mất phiên, hành vi khi nhiều tab | Giảm một số rủi ro lưu lâu, không thay thế biện pháp ngăn XSS |

Đừng dùng công thức **“SPA không cần CSRF”**. Nếu API dùng cookie tự động gửi, cần đánh giá CSRF cho hành động làm thay đổi trạng thái, bất kể giao diện là SPA hay MPA. Cũng đừng xem **SameSite** là biện pháp duy nhất trong mọi mô hình; chính sách phù hợp phụ thuộc luồng đăng nhập và mô hình origin/site của hệ thống.

### 6.4. CORS: kiểm quyền đọc cross-origin, không thay thế authorization

Khi frontend chạy ở **https://app.example.test** và API tại **https://api.example.test**, trình duyệt áp dụng chính sách cùng origin và CORS cho request từ JavaScript. CORS điều chỉnh **trình duyệt có cho mã từ một origin khác đọc response hay không**, không phải cơ chế xác thực hoặc kiểm tra quyền nghiệp vụ.

Cần kiểm chứng trên API thực:

- **Access-Control-Allow-Origin** có phản ánh danh sách origin được phép, hay chấp nhận origin bất kỳ không phù hợp?
- **Access-Control-Allow-Credentials** có được bật trong mô hình dùng cookie/credential đúng nhu cầu không?
- Server xử lý preflight **OPTIONS** ra sao với header và method có yêu cầu đặc biệt?
- Các response chứa dữ liệu nhạy cảm có cấu hình **Vary: Origin** và cache phù hợp khi phục vụ nhiều origin không?
- Server có kiểm tra phân quyền độc lập với **Origin** và trạng thái CORS không?

Một request HTTP có thể gửi từ công cụ bên ngoài trình duyệt, nên **CORS không chặn một người gọi API trái quyền**. Đừng đánh đồng lỗi CORS trên console với bằng chứng lỗ hổng khai thác; cần đánh giá tính nhạy cảm của dữ liệu và điều kiện credential.

### 6.5. Client cache, service worker và dữ liệu sau logout

SPA thường dùng cache cho JavaScript bundle, response API hoặc offline support qua **service worker**. Các phép kiểm tra nên bao gồm:

1. Đăng nhập và xem dữ liệu riêng tư bằng tài khoản A.
2. Đăng xuất hoặc hết phiên; điều hướng Back/Forward hoặc mở lại route đã truy cập.
3. Xác định API có trả dữ liệu cũ từ server hay không, và UI có hiển thị dữ liệu nhạy cảm từ state/cache không.
4. Chuyển sang tài khoản B trong cùng trình duyệt test; kiểm tra cache có bị dùng nhầm giữa tài khoản hay không.
5. Với ứng dụng offline, kiểm tra chính sách lưu và xóa dữ liệu cho service worker/IndexedDB nếu có.

Phân biệt **dữ liệu bị API trả trái quyền** với **dữ liệu đã lưu cục bộ còn hiển thị sau logout**. Cả hai có thể đáng xử lý nhưng nguyên nhân và cách khắc phục khác nhau.

### 6.6. API ngoài REST: GraphQL, WebSocket và sự kiện

Một SPA có thể gửi nhiều hành động qua **POST /graphql**, ví dụ query danh sách, query chi tiết và mutation cập nhật. Lập inventory phải theo **operation name/field, loại thao tác và quyền**, không chỉ endpoint chung.

Với WebSocket, kết nối ban đầu có thể thành công nhưng từng event vẫn cần kiểm tra quyền truy cập tài nguyên, kênh hoặc phòng. Một scanner HTTP truyền thống có thể quan sát handshake mà chưa đủ bao phủ event. DAST tự động và test thủ công/automation có vai trò bổ sung.

## 7. Tình huống xuyên suốt: chức năng xem hóa đơn

Giả sử ứng dụng có hai tài khoản thử nghiệm **A** và **B**. Mỗi tài khoản có hóa đơn riêng. Yêu cầu: A chỉ xem hóa đơn của A; B chỉ xem hóa đơn của B. Chúng ta kiểm tra cùng một yêu cầu nghiệp vụ qua hai cách xây dựng frontend.

### 7.1. Biểu hiện ở MPA

Người dùng A mở:

~~~http
GET /invoices/42 HTTP/1.1
Host: billing.example.test
Cookie: session=<session-A>
~~~

Server xác thực, kiểm quyền đối tượng và trả HTML chi tiết hoặc từ chối. Để kiểm tra, cần có hóa đơn **42** thuộc B trong bộ dữ liệu thử nghiệm rồi gửi yêu cầu bằng phiên A. Nếu hệ thống trả nội dung hóa đơn của B, đó là dấu hiệu lỗi **BOLA/IDOR**.

Khi lập bản đồ MPA, các điểm cần ghi gồm **GET /invoices/{id}**, đường dẫn in/tải PDF, form chỉnh sửa, nút thanh toán, action đổi trạng thái và redirect sau thao tác.

### 7.2. Biểu hiện ở SPA

Người dùng A mở route:

**/app/invoices/42**

Frontend có thể kiểm tra route ở client, sau đó gửi:

~~~http
GET /api/invoices/42 HTTP/1.1
Host: billing.example.test
Cookie: session=<session-A>
Accept: application/json
~~~

API phải xác thực A và kiểm quyền đối tượng **42** dù route phía client có bị ẩn hay khóa. Một scanner chỉ thấy HTML của **/app/invoices/42** sẽ không kiểm được BOLA nếu không quan sát hoặc gửi lại request API.

Các điểm bổ sung ở SPA có thể là **GET /api/invoices**, **POST /api/invoices/{id}/pay**, **GET /api/invoices/{id}/pdf**, mutation GraphQL hoặc WebSocket cập nhật trạng thái thanh toán.

### 7.3. Ma trận kiểm thử quyền

| Tài khoản đang dùng | Đối tượng | Kỳ vọng từ server | Mục tiêu |
|---|---|---|---|
| A | Hóa đơn thuộc A | Cho phép theo chính sách | Kiểm luồng hợp lệ |
| A | Hóa đơn thuộc B | Từ chối, không trả dữ liệu B | Phát hiện BOLA/IDOR |
| B | Hóa đơn thuộc B | Cho phép theo chính sách | Kiểm đối chứng |
| Chưa đăng nhập | Hóa đơn A hoặc B | Yêu cầu xác thực, không lộ nội dung | Kiểm authentication |
| A | ID không tồn tại | Phản hồi phù hợp, không lộ thông tin | Kiểm xử lý lỗi |
| A | Hành động dành cho quản trị | Từ chối nếu A không có quyền | Phát hiện BFLA |

Không mặc định mọi hệ thống phải trả **403**. Một số hệ thống cố tình trả **404** khi tài nguyên không thuộc quyền truy cập để hạn chế suy đoán sự tồn tại của bản ghi; điều quyết định là **không lộ dữ liệu hay cho phép hành động trái quyền**.

**Sai lầm hay gặp:** thấy SPA ẩn nút “Xem hóa đơn B” và kết luận quyền đã được thực thi. Cần gửi request trực tiếp tới API trong bộ test được phép, xác minh chủ sở hữu và kết quả thực tế.

### 7.4. Bằng chứng cần thu thập

Với cả MPA và SPA, báo cáo finding có thể gồm:

- Tên chức năng, route người dùng nhìn thấy và **request thực tế** đến server/API.
- Phiên bản app/commit, môi trường test, vai trò A/B, mối quan hệ sở hữu hóa đơn của bộ dữ liệu giả.
- HTTP method, path, status, các header liên quan và phần response chứng minh sai khác (đã ẩn token/cookie/dữ liệu nhạy cảm).
- Kết quả mong đợi, kết quả thực tế, bước tái hiện và mức độ ảnh hưởng.
- Phương án sửa tại tầng phân quyền server, test hồi quy và lần chạy xác minh sau khi sửa.

Một screenshot SPA chỉ hiển thị màn hình là bằng chứng hỗ trợ; request và quyền tương ứng mới cho thấy API có thực thi chính sách.

## 8. DAST với OWASP ZAP: thay đổi chiến lược khám phá

**DAST** tương tác với bản ứng dụng đang chạy, nên cần môi trường test/staging được cấp phép, dữ liệu giả và phạm vi endpoint rõ ràng. ZAP có thể giúp thu thập và kiểm tra lưu lượng HTTP(S), nhưng khả năng tìm ra luồng còn phụ thuộc cách ứng dụng điều hướng.

### 8.1. Với MPA: spider và form có thể là điểm bắt đầu tốt

Quy trình gợi ý:

1. Khởi động ứng dụng staging bằng URL trong phạm vi; tạo context/domain phù hợp.
2. Duyệt hoặc import các URL quan trọng; dùng spider để khám phá link và form có thể tìm được.
3. Đăng nhập bằng tài khoản test khi cần; xác nhận scanner thực sự duy trì phiên.
4. Chạy **passive scan** trên các response đã quan sát để kiểm header, cookie, lộ thông tin và một số kiểu cấu hình.
5. Đối chiếu URL/method ghi nhận với menu, form và nghiệp vụ; bổ sung test quyền bằng tài khoản khác.
6. Chỉ cân nhắc **active scan** khi có sự cho phép và biện pháp bảo vệ trạng thái/dữ liệu trên staging.

Spider truyền thống có thể không tự gửi đủ các bước POST, xử lý CSRF token động hoặc vượt qua các màn hình phụ thuộc trạng thái. Vì vậy **MPA cũng không đảm bảo crawler tìm đủ mọi điểm**.

### 8.2. Với SPA: cần thực thi JavaScript và khám phá API

Quy trình cho SPA thường phải bổ sung:

1. Dùng trình duyệt được proxy qua ZAP hoặc browser automation được tích hợp để tải **bundle JS**, chạy router và thực hiện tương tác.
2. Duyệt các trạng thái sau đăng nhập; ghi request Fetch/XHR, JSON, GraphQL, WebSocket (nếu có) và hành động tải file.
3. Dùng **AJAX Spider** hoặc khả năng khám phá bằng trình duyệt của ZAP trong phiên bản đang sử dụng; xác nhận mức độ khám phá qua danh sách request thu được.
4. Import **OpenAPI** khi có hợp đồng API. Nếu có GraphQL, dùng phương thức/add-on phù hợp để liệt kê operation; không phụ thuộc chỉ vào URL **/graphql**.
5. Thiết lập xác thực/context và test account; kiểm tra request thực sự được gửi dưới đúng vai trò, thay vì bị redirect về trang login.
6. So sánh danh sách operation từ ZAP với inventory ứng dụng và ma trận quyền. Chạy test chuyên biệt cho chức năng, đối tượng và nghiệp vụ mà quét tự động không bao phủ.
7. Quản lý active scan trên staging được phép, giới hạn scope, tải và tác động thay đổi dữ liệu.

**AJAX Spider hữu ích nhưng không đảm bảo bao phủ hoàn toàn SPA.** Nó có thể bỏ sót hành động cần thao tác nhiều bước, trạng thái đặc biệt, feature flag, luồng chỉ xuất hiện với dữ liệu nhất định hoặc chức năng WebSocket.

### 8.3. Baseline scan để bắt đầu trên staging

Một ví dụ với image chính thức của ZAP và runner Bash/Linux đã có Docker (thay **STAGING_URL** bằng địa chỉ staging được phép):

~~~bash
docker run --rm \
  -v "$(pwd)":/zap/wrk/:rw \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t "$STAGING_URL" \
  -r zap-baseline.html -J zap-baseline.json
~~~

Baseline scan thực hiện crawl ngắn và phân tích **thụ động** theo cấu hình công cụ, thích hợp cho tín hiệu sớm như security header hoặc cấu hình phản hồi. **Không coi baseline là full active DAST** và cũng không mặc định đã duyệt qua đủ route SPA. Khả năng khám phá URL phụ thuộc cấu hình chạy, version ZAP và luồng ứng dụng. Đảm bảo **STAGING_URL** được khai báo và chỉ tới hệ thống được phép trước khi sử dụng lệnh.

Đối với SPA, thường cần thêm bước **browser-based crawl/AJAX Spider và API import** bên cạnh baseline; có thể chuyển các bước ấy sang ZAP Automation Framework hoặc các job riêng theo cách tổ chức CI hiện có. Không nên tự chạy active scan trên production hoặc trên tenant không thuộc phạm vi kiểm thử.

### 8.4. Đo độ phủ DAST có bằng chứng

Thay vì chỉ báo “ZAP completed”, nên ghi:

| Chỉ số/bằng chứng | Vì sao quan trọng |
|---|---|
| Số operation/method dự kiến và thực tế được quan sát | Phát hiện phần API hoặc form chưa vào scope |
| Tỷ lệ request trả response nghiệp vụ thay vì 401/redirect login | Xác nhận scanner có phiên hợp lệ |
| Vai trò/tài khoản được kiểm tra | Biết phần ma trận quyền nào còn thiếu |
| Trang/route chỉ hiện sau tương tác | Biết spider có thực thi hoặc đi qua luồng JS không |
| Kết quả passive vs active scan | Phân biệt độ sâu thực sự đã quét |
| Kết quả manual/API authorization tests | Bao phủ lỗi nghiệp vụ công cụ khó tự suy ra |
| Báo cáo finding được triage | Phân biệt cảnh báo và lỗ hổng đã xác minh |

Không tự suy ra “scan không có finding” nghĩa là “không có lỗ hổng”; đôi khi scanner chỉ thấy **index.html**, một trang login hoặc các response 401.

## 9. SAST bổ sung DAST ở đâu?

**SAST** phân tích mã nguồn/hiện vật tĩnh, không cần tương tác với app đang chạy để lấy response. Nó phù hợp cho kiểm tra sớm tại pull request. Ở hệ thống MPA/SPA, phạm vi mã cần quét có thể khác nhau.

| Mã hoặc rủi ro | MPA | SPA | Công cụ phù hợp |
|---|---|---|---|
| Render đầu ra và xử lý input | Template engine, controller, HTML escaping | DOM rendering, xử lý dữ liệu API, URL và storage | Semgrep, CodeQL, review theo ngữ cảnh |
| Xác thực và phân quyền | Route handler, middleware, service | API handler, middleware, service; route guard client chỉ hỗ trợ UI | SAST + test phân quyền server |
| Data flow tới sink nguy hiểm | SQL query, command execution, template output | innerHTML/DOM sinks, unsafe URL, API input về backend | Semgrep/CodeQL tùy ngôn ngữ/rule |
| Secret và cấu hình | Template/config và backend | Frontend bundle, build variables, backend | Secret scanning chuyên dụng + SAST |
| API contract và validation | Form/controller, validation backend | Type/API client và validation backend | Review + integration tests |

Với **Semgrep**, rule phù hợp có thể phát hiện code pattern nguy hiểm trong template, server handler hoặc JavaScript frontend. Với **CodeQL**, các truy vấn data flow có thể giúp tìm đường đi từ nguồn dữ liệu tới thao tác nguy hiểm ở ngôn ngữ được hỗ trợ. Nhưng kết quả phụ thuộc rule/query suite, khả năng phân tích ngôn ngữ và cấu hình build.

**Ví dụ ý tưởng khi review code SPA:** mã client dùng **innerHTML** với dữ liệu từ URL hoặc API là tín hiệu cần xem cách xử lý đầu vào và ngữ cảnh DOM. Với MPA, server dùng hàm render không escape là tín hiệu cần kiểm tra response HTML. Hai tín hiệu có thể được SAST tìm thấy, nhưng phải đối chiếu hành vi runtime và cơ chế bảo vệ thực tế để xác định rủi ro.

**Không nên tin rằng SAST phát hiện mọi lỗi BOLA.** SAST có thể chỉ ra handler đọc ID mà không qua một số mẫu kiểm tra quyền, nhưng quyền sở hữu tài nguyên và chính sách nghiệp vụ thường cần test bằng tài khoản A/B trên hệ thống đang chạy.

## 10. Triage cảnh báo: phân biệt thiếu độ phủ và false positive

### 10.1. Một số trường hợp thường gặp

**Trường hợp A: ZAP “thấy” hàng trăm route SPA nhưng toàn trả index.html.** Đây có thể là hệ quả fallback routing. Hãy kiểm tra đã gọi đúng API, đã vào đúng trạng thái đăng nhập và có response nghiệp vụ hay chưa. Không tính mọi route là một API security check hoàn chỉnh.

**Trường hợp B: ZAP báo thiếu security header trên một response.** Xác định header áp dụng cho tài liệu HTML, API JSON hay resource tĩnh; kiểm tra response cụ thể và chính sách bảo mật. Không tự áp một rule cho mọi loại response mà không xét ngữ cảnh.

**Trường hợp C: DAST không thấy CSRF ở SPA.** Cần xem API dùng cookie tự động gửi, header token, SameSite, kiểm tra Origin/CSRF token và các hành động thay đổi trạng thái. Kết quả scanner im lặng không đủ kết luận.

**Trường hợp D: Semgrep/CodeQL cảnh báo DOM XSS.** Truy dấu input có do người dùng kiểm soát được không, có vào sink thực sự không, thư viện có escape/sanitize phù hợp không và trang có cho phép con đường đó hay không. Cảnh báo có thể đúng, sai hoặc cần thêm kiểm chứng.

**Trường hợp E: SPA trả 403 khi A yêu cầu hóa đơn B.** Kết quả này xác minh **request cụ thể** bị từ chối; vẫn phải xem các endpoint thao tác, export, batch API hoặc GraphQL mutation có áp dụng cùng chính sách hay không.

**Trường hợp F: ZAP AJAX Spider không thấy nút cập nhật hồ sơ.** Có thể vì nút chỉ hiện khi đủ dữ liệu, trạng thái xác thực hết hạn hoặc crawler không hoàn thành wizard. Đây là **khoảng trống độ phủ**, không phải false positive; cần bổ sung kịch bản điều hướng.

### 10.2. Quy trình xác minh và phân loại

1. **Định danh phát hiện:** rule ID, công cụ/version, commit, URL, route, API operation và thời gian quét.
2. **Đọc bằng chứng:** path/source/sink của SAST; request, response, cookie/header và confidence của DAST.
3. **Xác nhận ngữ cảnh:** đã đăng nhập chưa, vai trò nào, bản triển khai nào, có dữ liệu mẫu phù hợp không?
4. **Đánh giá điều kiện kích hoạt:** có thể tới code path/DOM sink/endpoint không, biện pháp bảo vệ nào đang hoạt động?
5. **Tái hiện trên staging:** dữ liệu thử nghiệm, test có kiểm soát, không quét hoặc thay đổi hệ thống ngoài quyền.
6. **Phân loại:** true positive, false positive, chưa đủ dữ liệu, không áp dụng hoặc rủi ro chấp nhận có quyết định.
7. **Sửa và hồi quy:** cập nhật chính sách server, encoding, cấu hình, test; chạy lại SAST/DAST và ghi bằng chứng mới.

Một **false positive** là cảnh báo không phản ánh lỗ hổng theo điều kiện thực tế; một **false negative** là lỗi thật nhưng phép kiểm tra không phát hiện. **Thiếu độ phủ** là khi đường đi/operation chưa được kiểm tra, cần báo riêng thay vì suy đoán false negative.

## 11. Tích hợp kiểm tra MPA và SPA vào CI/CD

Một pipeline hiệu quả kiểm tra mã tại PR, kiểm tra ứng dụng chạy trên staging và xác minh phân quyền qua test có ngữ cảnh.

~~~mermaid
flowchart TB
    A["Pull request: frontend + backend"] --> B["Build, unit/integration tests"]
    B --> C["SAST: Semgrep / CodeQL"]
    C --> D{"Đạt chính sách SAST?"}
    D -- "Không" --> E["Triage, sửa lỗi, chạy lại"]
    E --> A
    D -- "Có" --> F["Deploy bản ứng viên lên staging"]
    F --> G["DAST: ZAP baseline/passive"]
    G --> H["Khám phá theo kiến trúc"]
    H --> I["MPA: link/form/redirect"]
    H --> J["SPA: browser/AJAX Spider/API import"]
    I --> K["Auth + API test theo ma trận quyền"]
    J --> K
    K --> L{"Đủ độ phủ và đạt điều kiện phát hành?"}
    L -- "Chưa" --> E
    L -- "Đạt" --> M["Phê duyệt / phát hành"]
~~~

| Giai đoạn | MPA | SPA | Điều kiện kiểm tra |
|---|---|---|---|
| Pull request | Scan template/controller/server code | Scan frontend JS/TS và API backend | Quy tắc đúng ngôn ngữ; SAST chạy thành công |
| Build/test | Test render, form validation, session | Test router, API client, API authorization, DOM rendering | Test âm tính cho quyền và đầu vào |
| Deploy staging | Kiểm form, HTML, redirect, cookie | Kiểm index shell, JS load, API và route deep link | Cả hai phải kết nối backend thật của staging |
| DAST passive | Spider trang và response | Browser crawl/AJAX Spider, import API, quan sát Fetch/XHR | Phân biệt request có phản hồi hợp lệ với 401 |
| DAST có kiểm soát | Các điểm nhận input/form đã định | API operations, GraphQL, luồng theo trạng thái | Chỉ trong phạm vi được cho phép |
| Gate trước release | Finding đã xác minh và độ phủ route quan trọng | Finding đã xác minh và độ phủ operation/role | Báo riêng lỗi quét chưa chạy, finding chưa triage và khoảng trống coverage |

**Khi cấu hình CI/CD:**

- Đặt phạm vi host, API gateway, port, môi trường và tài khoản test rõ ràng; **không** cho crawler tự do đi sang dịch vụ ngoài.
- Ghi lại đường dẫn tài liệu HTML và API **riêng**, tránh việc SPA fallback tạo cảm giác đã phủ nhiều route.
- Đối với SPA cần login, chuẩn bị bộ tài khoản có vai trò phù hợp và cách khởi tạo trạng thái để quét được các API bảo vệ.
- Quản lý secret bằng secret store của CI, không ghi token/cookie vào báo cáo hoặc log công khai.
- Tách job quét thụ động có thể chạy thường xuyên khỏi active scan cần phạm vi, tải và dữ liệu thử nghiệm được kiểm soát.
- Chặn pipeline khi **test phân quyền quan trọng thất bại** hoặc finding đã xác nhận vi phạm ngưỡng chính sách; với lỗi quét, đánh dấu **incomplete/error**, không đánh dấu “đã qua kiểm tra”.
- Lưu artifact scan, commit, phiên bản rule/công cụ và số operation thực sự được kiểm tra để nhận biết thay đổi độ phủ.

### Quy trình thực hành nhóm nhỏ

Giả sử đội phát triển có cùng nghiệp vụ xem hóa đơn trên hai frontend. Hãy thực hiện theo thứ tự:

1. **Lập inventory:** MPA: link/form HTML; SPA: route + API/GraphQL operation, WebSocket nếu có.
2. **Chuẩn bị A/B:** hai tài khoản thử nghiệm, hóa đơn tương ứng và ma trận quyền đã thống nhất.
3. **Chạy SAST:** quét mã server và frontend phù hợp; xem cảnh báo về truy vấn, xử lý HTML, hardcoded secret và code path phân quyền.
4. **Chạy DAST thụ động trên staging:** lấy bằng chứng header, cookie, endpoint và response với ZAP.
5. **Bổ sung khám phá:** MPA qua link/form/redirect; SPA qua trình duyệt có JS, AJAX Spider, OpenAPI import và thao tác có trạng thái.
6. **Kiểm test phân quyền:** gửi request hợp lệ và trái quyền cho mỗi endpoint trọng yếu, kiểm cả download và các operation sửa dữ liệu bằng bản ghi giả.
7. **So sánh độ phủ:** liệt kê operation chưa được quan sát, bị 401, thiếu role hoặc thiếu dữ liệu tiền đề.
8. **Triage và sửa:** liên kết finding với request/response, code, bản vá và test hồi quy.

**Tiêu chí hoàn thành thực hành:** chỉ rõ ít nhất một điểm kiểm thử đặc thù của mỗi kiến trúc; chứng minh đã quan sát API quan trọng trong SPA; có kiểm tra quyền A/B; phân biệt alert tự động với lỗi đã xác minh; có báo cáo phần chưa đủ độ phủ.

## 12. Những ngộ nhận cần tránh

| Nhận định | Đánh giá chính xác |
|---|---|
| “SPA chỉ có một trang nên bề mặt tấn công nhỏ hơn MPA.” | Một trang HTML có thể điều khiển nhiều API, operation và trạng thái; phải kiểm theo hành vi. |
| “Chỉ cần scan /app là đã quét SPA.” | Cần thực thi JavaScript, ghi lưu lượng API, khám phá route và kiểm tra role/operation. |
| “Ẩn route /admin ở client là bảo vệ API quản trị.” | Phân quyền phải được thực thi ở server đối với mỗi operation. |
| “MPA không có API; SPA luôn có API khác origin.” | MPA có thể dùng AJAX/API; SPA có thể gọi API cùng origin và dùng SSR/hydration. |
| “Chỉ MPA mới có CSRF vì SPA dùng JavaScript.” | CSRF liên quan cơ chế credential browser tự gửi và hành động đổi trạng thái, không phụ thuộc tên kiến trúc. |
| “CORS bảo vệ dữ liệu dù API không kiểm tra quyền.” | CORS điều khiển truy cập response trong trình duyệt; server vẫn phải xác thực/ủy quyền. |
| “ZAP không báo lỗi nghĩa là SPA an toàn.” | Cần biết đã khám phá bao nhiêu API, role, luồng có trạng thái và đã test gì. |
| “Semgrep/CodeQL đã chạy thì không cần ZAP.” | SAST xem code, DAST xem hành vi runtime; hai loại giúp xác minh những điểm mù khác nhau. |
| “Dùng framework frontend hiện đại sẽ tự tránh mọi XSS.” | Escape mặc định hữu ích nhưng các API render HTML tùy chọn, thư viện và xử lý URL/DOM vẫn cần kiểm tra. |

## 13. Câu hỏi tự đánh giá

**Câu 1.** Một SPA trả **index.html** cho **/app/profile**, **/app/orders**, **/app/admin**. Scanner báo đã truy cập cả ba URL, không có alert. Đã kiểm tra được bao nhiêu API?

**Gợi ý đáp án:** Chưa thể kết luận. Phải xem log Network và danh sách API operation đã quan sát, tình trạng phiên, request/response và test từng chức năng. Có thể crawler chỉ lấy ba lần cùng một shell HTML.

**Câu 2.** Một MPA render chi tiết đơn ở **GET /orders/42** và SPA lấy JSON ở **GET /api/orders/42**. Điểm chung bắt buộc là gì?

**Gợi ý đáp án:** Cả endpoint HTML và API đều cần xác thực, kiểm quyền đối tượng theo phiên/người dùng, kiểm soát dữ liệu trả về và hành vi cache theo chính sách. Kiểm soát ở giao diện hoặc trong client router không đủ.

**Câu 3.** SPA dùng cookie HttpOnly và JavaScript gửi **POST /api/profile**. Vì là SPA, có thể bỏ kiểm thử CSRF không?

**Gợi ý đáp án:** Không. Trình duyệt có thể tự gửi cookie trong một số request; cần kiểm CSRF theo cách server xác thực, các điều kiện cross-site, SameSite, CSRF token/Origin và hành động có tác động.

**Câu 4.** ZAP cho thấy phần lớn request SPA trả **302 /login**. Kết luận hợp lý?

**Gợi ý đáp án:** Bằng chứng quét các API cần đăng nhập **chưa đủ**; cần cấu hình tài khoản/context và kiểm tra phiên. Không coi đó là hệ thống đã được quét hoàn chỉnh.

**Câu 5.** Khi nào cần cả Semgrep/CodeQL lẫn ZAP?

**Gợi ý đáp án:** Khi có mã nguồn và bản triển khai thử nghiệm: SAST tìm rủi ro trong luồng mã và hỗ trợ sửa sớm; ZAP và test API xác minh response, cấu hình deployment và các luồng quyền runtime. Kết hợp hai góc nhìn phù hợp DevSecOps.

## Tài liệu tham khảo

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm thử xác thực, phân quyền, input validation, client-side và API.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — BOLA, BFLA và rủi ro API.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — spider, AJAX Spider, authentication, context, passive và active scan.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — escape/sanitization theo ngữ cảnh và các DOM sink.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF theo cơ chế cookie và xác thực.
- [MDN Web Docs — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy) và [CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — mô hình origin của trình duyệt.
- [Semgrep Docs](https://semgrep.dev/docs/) và [CodeQL Docs](https://codeql.github.com/docs/) — SAST, quy tắc/truy vấn và cách đọc alert.

**Ghi nhớ:** MPA thường bộc lộ chức năng qua **HTML, link, form và route server**, còn SPA thường bộc lộ thêm chức năng qua **JavaScript, API và trạng thái trình duyệt**. Đừng đo chất lượng kiểm thử bằng số trang đã crawl; hãy đối chiếu **operation, quyền, trạng thái và bằng chứng**. SAST giúp thấy nguy cơ trong mã; DAST cùng các test có ngữ cảnh giúp xác minh hệ thống thật sự xử lý request an toàn.
