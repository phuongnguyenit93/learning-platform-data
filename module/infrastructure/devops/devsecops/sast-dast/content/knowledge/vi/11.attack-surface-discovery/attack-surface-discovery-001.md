# Thu thập URL, endpoint và phương thức HTTP từ ứng dụng

## Mục tiêu bài học

Trước khi kiểm thử động một ứng dụng, nhóm DevSecOps cần biết **ứng dụng có những điểm vào nào** và **mỗi điểm vào chấp nhận những phương thức HTTP nào**. Nếu công cụ chỉ mở trang chủ rồi thu được vài liên kết, nhiều API, đường dẫn yêu cầu đăng nhập, luồng nghiệp vụ nhiều bước và thao tác chỉ xuất hiện khi chạy JavaScript có thể không được kiểm tra. Ngược lại, thu thập không giới hạn cũng có thể đưa scanner sang hệ thống bên thứ ba hoặc vô tình gọi hành động thay đổi dữ liệu.

Bài học này thuộc chương **Khám phá bề mặt** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là xây dựng danh mục **URL, endpoint, HTTP method và ngữ cảnh truy cập** từ một ứng dụng đang chạy để làm đầu vào cho **DAST với OWASP ZAP**. Thông tin từ mã nguồn và kết quả SAST bằng **Semgrep/CodeQL** có thể bổ sung điểm vào còn thiếu; tuy nhiên, bản ghi từ mã nguồn chưa chứng minh endpoint đã triển khai hoặc có thể truy cập được.

Sau bài học, bạn có thể:

- Phân biệt URL cụ thể, route/endpoint, HTTP method và thao tác nghiệp vụ.
- Thu thập điểm vào từ crawl HTML, trình duyệt, proxy, tài liệu OpenAPI, lưu lượng kiểm thử và inventory ứng dụng.
- Xác minh endpoint thực sự hoạt động, trạng thái xác thực và quyền theo từng vai trò.
- Chuẩn hóa, loại trùng và lưu bằng chứng mà không làm mất sự khác biệt giữa các method hay route.
- Theo dõi độ phủ, các điểm chưa quan sát được và giới hạn của công cụ khám phá.
- Xuất danh mục dùng cho ZAP/CI/CD trong phạm vi đã được phê duyệt.

## 1. Bề mặt tấn công là tập điểm vào, không chỉ danh sách trang web

Một ứng dụng thương mại điện tử có thể chứa:

- Trang chủ và trang sản phẩm truy cập bằng **GET**.
- API lấy giỏ hàng bằng **GET** và cập nhật giỏ bằng **POST/PATCH/DELETE**.
- API đăng nhập, làm mới token và đăng xuất.
- Endpoint quản trị chỉ dành cho role phù hợp.
- Callback/webhook, endpoint upload và tác vụ bất đồng bộ.
- Các operation GraphQL chia sẻ cùng một URL HTTP.

Tất cả tạo thành những con đường dữ liệu đi từ bên ngoài vào hệ thống. Khi khám phá bề mặt, cần phân biệt:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **URL cụ thể** | https://staging-shop.example.test/products/42?view=full | Một địa chỉ bao gồm scheme, host, path và có thể có query |
| **Route/endpoint** | /products/{id} | Mẫu đường dẫn ứng dụng xử lý, có thể nhận nhiều ID |
| **HTTP method** | GET, POST, PUT, PATCH, DELETE | Hành động giao thức trên tài nguyên; phải gắn với endpoint |
| **Operation** | POST /api/cart/items | Cặp method + route, đơn vị có ích để quản lý độ phủ API |
| **Tham số** | id trên path, q trong query, JSON body | Nơi ứng dụng nhận dữ liệu cần kiểm tra |
| **Vai trò/phiên** | anonymous, customer, staff | Điều kiện để quan sát hoặc gọi được operation |
| **Luồng nghiệp vụ** | đăng nhập → tạo giỏ → thêm sản phẩm | Trình tự và trạng thái cần thiết để endpoint hoạt động |
| **Host/môi trường** | staging-api.example.test | Ranh giới triển khai và quyền kiểm thử |

**GET /api/orders và POST /api/orders là hai operation khác nhau**, dù dùng cùng đường dẫn. Tương tự, hai URL /products/42 và /products/43 thường có thể thuộc cùng route /products/{id}, nhưng giá trị 42 và 43 có thể thuộc các tenant hoặc trạng thái quyền khác nhau. Muốn hiểu rủi ro, cần giữ cả **mẫu route** và **ví dụ đã quan sát**.

## 2. Định nghĩa phạm vi trước khi thu thập

Khám phá bề mặt có thể gửi request tới hệ thống đang chạy, ngay cả khi chưa bật active scan. Trước khi crawl, phải có quyền kiểm thử và giới hạn rõ ràng.

| Thành phần phạm vi | Ví dụ minh họa | Vì sao cần |
| --- | --- | --- |
| Hostname và cổng | staging-shop.example.test:443 | Không vô tình truy cập miền của đối tác hoặc host khác |
| Scheme | HTTPS | Bảo đảm kiểm tra đúng đường phục vụ |
| Path prefix | /, /api/v1/ | Giới hạn chức năng được khám phá |
| Phương thức cho phép | GET và các POST chỉ trên dữ liệu giả | Tránh gọi hành động có tác động ngoài dự kiến |
| Môi trường | staging cô lập | Không ảnh hưởng người dùng production |
| Tài khoản và tenant | customer-test-a, customer-test-b | Kiểm tra độ phủ theo vai trò và quyền sở hữu |
| Tốc độ và đồng thời | hạn mức do chủ dịch vụ duyệt | Tránh gây quá tải |
| Thời lượng và tổng request | kết thúc khi chạm ngưỡng | Không để spider chạy không giới hạn |
| Đường dẫn loại trừ | thanh toán thật, xóa dữ liệu | Bảo vệ trạng thái nghiệp vụ |
| Xử lý redirect | không theo sang host ngoài allowlist | Giữ đúng quyền kiểm thử |

**Một hostname trong HTML, JavaScript, DNS hoặc file cấu hình chưa chứng minh quyền quét.** Nếu ứng dụng chuyển sang cổng thanh toán, CDN, nhà cung cấp định danh hoặc API đối tác, chỉ ghi nhận như phụ thuộc. Muốn gửi kiểm thử tới đích đó, cần quyền và phạm vi riêng.

Các URL và hostname trong bài sử dụng miền **example.test** để minh họa, không phải đích quét có thật.

## 3. Các nguồn để thu thập URL, endpoint và method

Không một nguồn đơn lẻ nào bảo đảm đầy đủ. Bản kê tốt cần đối chiếu **tài liệu dự kiến**, **lưu lượng quan sát được** và **thông tin từ ứng dụng**.

| Nguồn | Thu được gì | Giới hạn cần ghi |
| --- | --- | --- |
| Crawl liên kết HTML | URL có trong anchor, form và trang được truy cập | Bỏ sót các API không được link, route cần login hoặc JavaScript |
| Trình duyệt thao tác có kiểm soát | URL điều hướng, Fetch/XHR, method và request body | Chỉ thấy luồng được thực hiện; có nguy cơ kích hoạt hành động ghi |
| ZAP proxy / HTTP history | Request/response thực sự đi qua proxy | Phụ thuộc ứng dụng/client có dùng proxy và phiên còn hợp lệ |
| OpenAPI specification | Path, method, parameter, request/response schema dự kiến | Spec có thể không đồng bộ với bản deploy và không bảo đảm request gọi thành công |
| GraphQL schema hoặc operation inventory | Query, mutation, tên operation và các kiểu dữ liệu | Nhiều operation cùng dùng một HTTP URL; có thể bị giới hạn introspection |
| API collection / test suite | Các operation và mẫu request đã kiểm thử | Chỉ phản ánh bộ test hiện tại; có thể thiếu nhánh và vai trò |
| Access log/gateway telemetry được cấp quyền | Endpoint, method, mã trả về theo lưu lượng thực tế | Dữ liệu nhạy cảm, có thể che route; không tự chứng minh được phép quét |
| Route definitions từ source | Những route được khai báo trong controller, router | Có thể chưa được deploy hoặc bị feature flag, gateway, auth chặn |
| Sitemap/robots.txt | Gợi ý đường dẫn có thể tồn tại | Không phải danh sách đầy đủ và **không phải giấy phép kiểm thử** |
| Inventory hệ thống và hợp đồng dịch vụ | Host, service owner và API được quản lý | Có thể cũ; cần đối chiếu với phiên bản runtime |

Một endpoint có trong OpenAPI nhưng không xuất hiện trong traffic có thể là **chưa được khám phá**, không hẳn đã mất. Một endpoint xuất hiện trong traffic nhưng không có trong tài liệu có thể là **chưa được tài liệu hóa** hoặc điểm vào đã lỗi thời. Hai trường hợp đều cần được ghi rõ.

## 4. Chu trình khám phá có kiểm soát

~~~mermaid
flowchart TD
    A["Chốt target, quyền và ngân sách"] --> B["Lấy inventory và API spec được duyệt"]
    B --> C["Ghi luồng trình duyệt/API với tài khoản thử"]
    C --> D["Crawl bổ sung trong allowlist"]
    D --> E["Xuất request, URL, method và phản hồi"]
    E --> F["Chuẩn hóa route, phương thức, tham số, vai trò"]
    F --> G["Đối chiếu nguồn dự kiến với quan sát"]
    G --> H{"Thiếu endpoint, role hoặc luồng quan trọng?"}
    H -->|Có| I["Bổ sung fixture/phiên/tài liệu, kiểm tra phạm vi"]
    I --> C
    H -->|Không hoặc còn giới hạn đã ghi| J["Chốt baseline bề mặt cho DAST"]
    J --> K["Quét theo policy, lưu bằng chứng và cập nhật inventory"]
~~~

### Bước 1 — Chuẩn bị môi trường

Xác nhận bản deploy cần kiểm thử, URL gốc, health, chủ sở hữu và quyền truy cập. Tạo **dữ liệu tổng hợp**, các role thử nghiệm và cơ chế reset khi thao tác thay đổi trạng thái. Chặn route phá hủy và đích không được phép ở mức công cụ hoặc môi trường.

### Bước 2 — Nhập các nguồn dự kiến

Thu thập OpenAPI, route inventory và các luồng nghiệp vụ được duyệt. Ghi phiên bản spec cùng phiên bản ứng dụng để tránh so sánh tài liệu mới với bản deploy cũ.

### Bước 3 — Ghi request hợp lệ

Dùng trình duyệt hoặc client thử nghiệm thực hiện **luồng được cho phép**. Lưu method, path, trạng thái phản hồi và role dùng. Không ghi cookie, token hay dữ liệu người dùng thật vào báo cáo.

### Bước 4 — Crawl bổ sung

Cho crawler tìm thêm liên kết trong allowlist. Với ứng dụng SPA, dùng cơ chế khám phá JavaScript/trình duyệt phù hợp, nhưng phải giới hạn các thao tác làm thay đổi dữ liệu.

### Bước 5 — Chuẩn hóa và đối chiếu

Gộp nhiều URL có cùng mẫu route khi hợp lý nhưng giữ riêng method, role, query schema và phiên bản API. Đánh dấu nguồn bằng chứng: spec, observed traffic, UI flow hoặc source.

### Bước 6 — Xác minh độ phủ

Xác nhận request đã đến **đúng backend**, đúng tài khoản, không chỉ trả trang login hoặc lỗi auth. Ghi trạng thái chưa kiểm tra được thay vì giả định scanner đã phủ đủ.

## 5. Thu thập từ HTTP request và response

Một request thực tế đi qua proxy cho biết **method đã được sử dụng**, không nhất thiết là **toàn bộ method endpoint hỗ trợ**.

~~~http
GET /api/v1/products/42?currency=VND HTTP/1.1
Host: staging-shop.example.test
Accept: application/json
Authorization: Bearer REDACTED_TEST_TOKEN
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"42","name":"Sample product","currency":"VND"}
~~~

Từ hai message, có thể ghi:

- Observed URL: https://staging-shop.example.test/api/v1/products/42?currency=VND.
- Method: GET.
- Candidate route: /api/v1/products/{id}.
- Query parameter: currency.
- Role/identity: một người dùng thử có Bearer token.
- Status: 200 tại thời điểm quan sát.
- Bằng chứng: request ID hoặc liên kết đến bản ghi đã ẩn token.

**Không tự động ghi POST/PUT/DELETE là được hỗ trợ** chỉ vì đường GET trả 200. Để biết các method khác, ưu tiên tài liệu router/OpenAPI và những lời gọi hợp lệ đã quan sát; nếu cần xác minh thêm bằng request, chỉ thực hiện trong phạm vi có phê duyệt, tài khoản và dữ liệu phù hợp.

### Form HTML

Một form có thể chỉ rõ action và method:

~~~html
<form action="/search" method="get">
  <input name="q">
  <button type="submit">Search</button>
</form>
~~~

Nó gợi ý **GET /search** với tham số q. Một form khác dùng POST có thể đi qua CSRF token và tạo dữ liệu; không gửi tự động hàng loạt chỉ vì thấy action.

Trong HTML, nếu method của form không được khai báo, mặc định của form là **GET** theo hành vi HTML thông thường. Tuy nhiên, JavaScript có thể chặn submit và gửi một request khác; phải quan sát traffic thực nếu cần biết method được sử dụng ở runtime.

### Fetch/XHR trên SPA

~~~javascript
// Ví dụ frontend giả định, chỉ để nhận diện operation.
fetch("/api/v1/cart/items", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ productId: "sample-42", quantity: 1 })
});
~~~

Mã này gợi ý **POST /api/v1/cart/items** với JSON body. Cần quan sát response và kiểm tra liệu URL được giải quyết theo origin nào, request có thực sự chạy trong luồng được phê duyệt không và endpoint có yêu cầu danh tính/CSRF token không.

## 6. Phân biệt URL cụ thể và mẫu route

Trong API thực, các URL sau có thể được cùng một route xử lý:

~~~text
GET /api/v1/products/42
GET /api/v1/products/43
GET /api/v1/products/43?currency=USD
~~~

Một inventory cân bằng nên ghi:

~~~text
Host: staging-shop.example.test
Operation: GET /api/v1/products/{productId}
Path parameter: productId
Query parameter: currency
Observed examples: /42, /43, /43?currency=USD
Observed roles: anonymous, customer-test
Evidence: ZAP history + approved OpenAPI
~~~

Nhưng **không gộp bừa** các route có ý nghĩa bảo mật khác nhau:

- /api/v1/users/me và /api/v1/users/{id} có thể có phân quyền khác nhau.
- /api/v1/orders/current và /api/v1/orders/{orderId} có thể khác về loại dữ liệu.
- /api/v1/files/export và /api/v1/files/{name} có thể khác phương thức xử lý.
- /admin/users/{id} và /api/v1/users/{id} có thể thuộc dịch vụ và policy khác nhau.

Khi chưa có router spec, việc suy luận route pattern từ hai URL chỉ là **giả thuyết**, không phải khẳng định. Giữ URL gốc và nguồn thông tin để tránh mất bằng chứng.

### Thành phần của URL cần lưu ý

| Thành phần | Cách xử lý |
| --- | --- |
| Scheme | Giữ HTTPS và HTTP riêng nếu cả hai trong phạm vi; không tự động quét bản HTTP ngoài quyền |
| Hostname | Chuẩn hóa chữ thường theo quy tắc hostname, nhưng giữ ranh giới host |
| Port | Phân biệt dịch vụ theo cổng; không tự quét tất cả cổng |
| Path | Giữ path và dấu phân biệt có ý nghĩa; tránh tự tiện đổi hoa/thường |
| Query key | Ghi tên và kiểu tham số thay vì chỉ lưu giá trị hiện tại |
| Query value | Giữ ví dụ tổng hợp/redacted khi cần tái hiện; tránh lưu bí mật |
| Fragment | Phần sau # không được gửi trong HTTP request thông thường; có thể quan trọng với SPA routing phía client |
| Percent-encoding | Giải mã/canonicalize cẩn thận; tránh làm thay đổi ý nghĩa route hoặc bypass kiểm soát |

Query string có thể chứa thứ tự tham số, khóa lặp và ký tự mã hóa mang ý nghĩa đối với ứng dụng. **Đừng làm sạch quá mức rồi thay thế bằng URL mới không tương đương**. Nên lưu raw URL đã được khử bí mật bên cạnh thông tin normalized route.

## 7. Cách nhận biết phương thức HTTP

Các HTTP method được sử dụng phổ biến:

| Method | Ý nghĩa thường gặp | Lưu ý khi khám phá |
| --- | --- | --- |
| GET | Đọc tài nguyên | Theo chuẩn nên không có tác động thay đổi trạng thái nghiệp vụ, nhưng ứng dụng có thể triển khai sai |
| HEAD | Lấy metadata response tương tự GET nhưng không có body | Không giả định mọi router/middleware xử lý HEAD như GET |
| POST | Gửi dữ liệu, tạo hoặc khởi chạy thao tác | Có thể thay đổi trạng thái, phát sinh email, job nền hoặc giao dịch |
| PUT | Tạo/thay thế tài nguyên theo URI | Thường có tác động ghi; cần dữ liệu và quyền thử |
| PATCH | Cập nhật một phần | Có thể tạo trạng thái khác sau nhiều lần gọi |
| DELETE | Xóa tài nguyên | Mặc định không kích hoạt trong scan tự động khi chưa có kế hoạch |
| OPTIONS | Trao đổi thông tin khả năng hoặc preflight CORS | Allow header/CORS response không phải danh sách quyền hay method thực tế đầy đủ |

**Method có thuộc tính safe/idempotent theo HTTP không đủ để kết luận một endpoint triển khai an toàn.** GET có thể vô tình kích hoạt thao tác ghi; PUT/DELETE được xem là idempotent ở mức ngữ nghĩa chuẩn nhưng vẫn gây tác động. Không dùng tính idempotent làm lý do thử trên production.

### Có thể biết method hỗ trợ bằng cách nào?

Thứ tự bằng chứng nên ưu tiên:

1. **Route/OpenAPI chính thức cho đúng bản deploy**.
2. **Request hợp lệ đã quan sát** ở browser, test suite hoặc gateway log được phép.
3. **Kiểm tra có kiểm soát** bằng client thử trên môi trường được phê duyệt.
4. Tín hiệu phụ như phản hồi HTTP 405 và header Allow, hoặc OPTIONS/CORS; những tín hiệu này **không chắc đầy đủ** và có thể do gateway quyết định.

Ví dụ **405 Method Not Allowed** có thể cho biết method vừa gửi không được chấp nhận tại một tầng. Nó không tự động chứng minh tất cả method khác sẽ được xử lý bởi ứng dụng sau khi qua xác thực, feature flag hoặc reverse proxy. **OPTIONS** dùng cho CORS preflight thường chỉ mô tả các method/header được phép trong một ngữ cảnh cross-origin, không phải toàn bộ operation nghiệp vụ.

### Phương thức override và API đặc biệt

Một số hệ thống dùng cơ chế **method override** qua header hoặc form field. Một HTTP POST ở tầng mạng có thể được framework diễn giải thành thao tác PUT/DELETE trong ứng dụng nếu cơ chế đó được bật. Hãy ghi cả **method trên wire** và **method logic theo router** khi có khác biệt.

Với GraphQL, nhiều truy vấn và mutation có thể đi qua cùng **POST /graphql**; đếm URL/HTTP method không phản ánh số operation. Cần kiểm kê thêm operation name, kiểu query/mutation, vai trò và các field nhạy cảm. Với WebSocket và giao thức khác, sự kiện sau khi kết nối cũng không thể biểu diễn đầy đủ chỉ bằng danh sách HTTP method.

## 8. Khám phá theo role và phiên đăng nhập

Một scanner chạy dưới vai trò anonymous thường bỏ sót chức năng sau khi đăng nhập. Độ phủ nên được đánh giá theo **operation × role × trạng thái phiên**.

| Nhóm | Ví dụ điểm vào | Điều kiện kiểm tra |
| --- | --- | --- |
| Anonymous | GET /products, POST /auth/login | Không cần phiên hoặc dùng phiên mới |
| Customer A | GET /account, GET /orders/{id} | Có quyền với dữ liệu tổng hợp của A |
| Customer B | GET /orders/{id} | Kiểm tra cách phân biệt tài nguyên thuộc B |
| Staff | GET /admin/reports | Tài khoản được phê duyệt và có quyền tương ứng |
| Session expired | GET /account sau khi token hết hạn | Xem 401/redirect và cơ chế xác thực |

**Độ phủ theo role** quan trọng đối với phát hiện lỗi phân quyền và truy cập sai đối tượng. Để đánh giá một operation, cần biết **request có được xử lý với đúng quyền không**, chứ không chỉ thấy URL trả lời một mã HTTP nào đó.

Một lỗi phổ biến: scanner mất cookie, mọi request trả về login page HTTP 200. Khi ấy báo cáo có thể ghi hàng chục URL nhưng không kiểm thử được logic phía sau xác thực.

### Chuẩn bị tài khoản và fixture

1. Tạo ít nhất một tài khoản cho mỗi vai trò cần kiểm thử và các tenant thử riêng nếu ứng dụng hỗ trợ.
2. Tạo tài nguyên giả: đơn hàng, sản phẩm, hồ sơ hoặc file thử nghiệm.
3. Xác nhận luồng đăng nhập, CSRF token và cách làm mới phiên.
4. Ghi lại request mẫu **được ủy quyền** để scanner xác định trạng thái đã đăng nhập.
5. Kiểm tra response có đúng dữ liệu của role đó, không chỉ dựa vào status 200.
6. Dọn dữ liệu sau lượt scan; không ghi secret vào source hoặc artifact.

## 9. Làm việc với ZAP để xây dựng inventory

**OWASP ZAP** có thể hoạt động như proxy ghi lưu lượng giữa trình duyệt/client thử với ứng dụng, có cơ chế spider và các addon hỗ trợ ứng dụng JavaScript, cũng như khả năng nhập API spec tùy phiên bản/cài đặt.

### 9.1. Tạo baseline bằng proxy

Quy trình gợi ý:

- Chỉ cấu hình proxy cho trình duyệt hoặc client thử trên máy/môi trường kiểm thử.
- Xác nhận target thuộc allowlist và đi qua đúng hostname staging.
- Dùng account thử đi qua các luồng nghiệp vụ đã được duyệt.
- Xem HTTP history và cây site để nhận biết URL, method, query parameter, body và response.
- Đánh dấu operation đã quan sát bằng role, session, tên luồng và thời điểm.
- Xuất báo cáo, HAR hoặc artifact phù hợp sau khi **loại bỏ cookie, token và dữ liệu cá nhân**.

Không cài CA proxy lên thiết bị người dùng thật hoặc vô hiệu hóa kiểm tra TLS cho toàn hệ thống. Nếu kiểm tra HTTPS cần trust certificate của proxy, chỉ làm ở client thử nghiệm theo hướng dẫn bảo mật của tổ chức.

### 9.2. Spider và AJAX Spider

Spider thông thường có thể theo liên kết HTML; AJAX Spider hoặc browser-driven discovery có thể khám phá thêm các request do JavaScript phát sinh. Tuy nhiên:

- Crawler không hiểu mọi trạng thái nghiệp vụ; nhấn nút có thể tạo hoặc xóa dữ liệu.
- URL ngoài phạm vi có thể xuất hiện trong script, redirect hoặc iframe.
- Trang cần xác thực có thể không được crawl nếu session hết hạn.
- Bộ công cụ và tùy chọn cụ thể thay đổi theo phiên bản ZAP.
- Passive analysis trong ZAP không tự gửi payload thử nghiệm, nhưng spider **vẫn gửi request** và tạo tải.

Với bước **thu thập bề mặt**, chưa cần bật active scan. Chạy chủ động chỉ khi có kế hoạch/giới hạn riêng và đã xác nhận endpoint nguy hiểm bị loại trừ.

### 9.3. Nhập OpenAPI và đối chiếu traffic

Nếu nhóm có OpenAPI cho staging, có thể dùng nó để bổ sung operation mà crawler không thấy, nhưng phải:

- Đối chiếu server/base path trong spec với host được phép.
- Kiểm tra method, security scheme, path variable và body schema.
- Dùng dữ liệu thử cho endpoint yêu cầu ID tồn tại.
- Không gửi tự động những operation ghi/xóa nếu chưa có kế hoạch.
- Ghi trạng thái: có trong spec, đã quan sát được, đã thử hợp lệ hoặc chưa đủ quyền.

**Một operation có trong spec không có nghĩa ZAP đã kiểm thử operation đó.** Nếu request liên tục trả 401/403, tài khoản hoặc token có thể chưa đúng; nếu trả 404, có thể spec và bản deploy khác nhau.

## 10. Hợp nhất và loại trùng có kiểm soát

Khi lấy dữ liệu từ ZAP, browser, API spec, log và source, thường gặp nhiều bản ghi gần giống nhau. Thao tác chuẩn hóa cần hỗ trợ kiểm toán:

### 10.1. Khóa định danh đề xuất

Ở cấp operation, có thể dùng tổ hợp:

~~~text
environment + scheme + hostname + port + http_method + normalized_route
~~~

Nhưng khóa này chưa đủ cho tất cả tình huống:

- Cùng GET /api/orders/{id} có thể được thử với user A và user B; **role/tenant** là chiều kiểm tra bổ sung.
- Cùng POST /graphql chứa nhiều operation; cần **GraphQL operation identity**.
- Cùng URL nhưng API v1 và v2 có thể đặt version trong header, content negotiation hoặc query.
- Cùng route với request JSON và multipart có logic khác; cần ghi **content type và schema**.
- Một API hỗ trợ method override có wire method khác router method.

**Giữ bản ghi thô đã khử dữ liệu nhạy cảm**, đồng thời tạo bản normalized để phân tích. Khi có hai nguồn mâu thuẫn, ưu tiên đánh dấu cần xác minh thay vì tự chọn một và xóa bản còn lại.

### 10.2. Quy tắc tránh trùng hữu ích

| Đầu vào | Quyết định gợi ý | Lý do |
| --- | --- | --- |
| GET /products/42 và GET /products/43 | Có thể gộp cùng route | Khác giá trị ID, nếu router xác nhận |
| GET /products/42 và DELETE /products/42 | Không gộp operation | Khác method và rủi ro thao tác |
| GET /users/me và GET /users/42 | Chưa gộp khi không có bằng chứng | Khác ngữ nghĩa phân quyền có thể tồn tại |
| POST /graphql với mutation tạo đơn và query xem đơn | Không gộp kiểm thử nghiệp vụ | Cùng HTTP URL nhưng operation khác |
| URL có query tham số cùng tên nhưng giá trị khác | Gộp route, giữ schema và ví dụ | Giá trị hữu ích cho tái hiện nhưng không tạo route mới |
| Host staging-api và host partner-api | Không gộp | Khác chủ sở hữu và quyền kiểm thử |
| 401 khi không có token và 200 khi có token | Giữ hai quan sát về quyền | Không phải duplicate vô nghĩa |

## 11. Mẫu inventory đủ dùng cho DAST và CI/CD

Một danh mục cần tách **kế hoạch kiểm tra** khỏi **bằng chứng đã thực hiện**. YAML dưới đây là mẫu nội bộ minh họa, không phải cấu hình ZAP tự hiểu:

~~~yaml
attack_surface_inventory:
  application: demo-shop
  environment: isolated-staging
  revision: "approved-deployment-sha"
  owner: shop-platform
  approval_reference: "SEC-DAST-EXAMPLE"
  target:
    scheme: https
    host: staging-shop.example.test
    port: 443
  collected_from:
    - approved-openapi
    - zap-proxy-history
    - browser-test-flow

operations:
  - method: GET
    path_template: /api/v1/products/{productId}
    query_parameters: [currency]
    path_parameters: [productId]
    roles: [anonymous, customer-test]
    content_types: [application/json]
    evidence:
      - source: zap-history
        observed_url: /api/v1/products/42?currency=VND
        response_status: 200
        account_role: customer-test
        state: observed

  - method: POST
    path_template: /api/v1/cart/items
    body_fields: [productId, quantity]
    roles: [customer-test]
    content_types: [application/json]
    effects: modifies-test-cart
    evidence:
      - source: approved-openapi
        state: documented
      - source: browser-test-flow
        response_status: 201
        state: observed

  - method: DELETE
    path_template: /api/v1/orders/{orderId}
    roles: [staff-test]
    effects: destructive
    state: excluded-from-automated-crawl
    reason: "Chỉ kiểm thử có kế hoạch riêng với dữ liệu tổng hợp"

gaps:
  - operation: GET /admin/reports
    reason: staff-session-not-configured
    owner: admin-team
    follow_up: add-approved-staff-test-flow

scan_policy:
  active_scan: separate-approval-required
  max_requests_per_second: 2
  max_concurrent_requests: 2
  avoid_external_redirects: true
  use_synthetic_data_only: true
~~~

Trạng thái như **documented**, **observed**, **tested** và **excluded** cần được định nghĩa thống nhất. Một request observed HTTP 201 cho biết chức năng được gọi và phản hồi thành công lúc thu thập; nó **không tự động chứng minh** đã được kiểm thử bảo mật đầy đủ.

### Các trường tối thiểu cần có

| Nhóm | Trường nên lưu |
| --- | --- |
| Định danh | application/service, environment, revision, host, scheme, port |
| Operation | method, path template, query/path/body parameter, content type |
| Trạng thái | documented/observed/tested/excluded/unreachable |
| Quyền | role, tenant, loại phiên, điều kiện precondition |
| Bằng chứng | nguồn, thời điểm, response status, request reference đã khử bí mật |
| Tác động | read-only, creates-data, deletes-data, external-call, sensitive |
| Quản lý | owner, approval, giới hạn, gap và hành động tiếp theo |

## 12. Đánh giá độ phủ khám phá

Không dùng số URL thô làm thước đo duy nhất. Có thể theo dõi:

1. **Độ phủ operation dự kiến:** bao nhiêu cặp method + route trong spec/inventory đã được quan sát và gọi hợp lệ.
2. **Độ phủ role:** một operation đã được kiểm tra trong các role cần thiết hay chưa.
3. **Độ phủ luồng nghiệp vụ:** đăng nhập, tìm kiếm, thêm giỏ, báo cáo và các bước tiền điều kiện.
4. **Độ phủ input:** query/path/body/header/cookie và những schema quan trọng.
5. **Độ phủ phiên bản/môi trường:** request có đi tới đúng build đang đánh giá không?
6. **Độ phủ scan thực sự:** từ danh sách đã khám phá, operation nào đã được passive/active scan theo policy.

Một tỷ lệ đơn giản dùng để theo dõi **độ phủ discovery theo operation**:

\[
Coverage_{observed}
=
\frac{N_{operations\ observed\ valid}}{N_{operations\ approved\ in\ inventory}}
\times 100\%
\]

Ví dụ, inventory xác nhận có **40 operation được phép khám phá**, và scanner/trình duyệt quan sát được 28 operation với request hợp lệ. Độ phủ theo cách đo này là **70%**. Con số không chứng minh 70% rủi ro đã được kiểm tra; nó chỉ nói về **đơn vị operation đã quan sát** theo mẫu số vừa xác định.

Để đo mức độ đầy đủ, nên chia bảng thống kê theo role và ghi rõ các operation:

- **Unobserved:** có trong tài liệu nhưng chưa thấy request.
- **Unauthenticated/blocked:** có request nhưng chỉ nhận login/401/403.
- **Out of scope:** không được phép khám phá/kiểm thử.
- **Environment mismatch:** chỉ tồn tại ở bản khác.
- **Observed, not security-tested:** đã thấy request nhưng chưa thực hiện kiểm thử bảo mật tương ứng.
- **Scan incomplete:** bị dừng do timeout, ngân sách hoặc lỗi công cụ.

Một phép khám phá tốt cần **giải thích được những khoảng trống**, thay vì chỉ khoe tổng số URL.

## 13. Bài tập thực hành: xây dựng danh sách operation

Giả sử ứng dụng shop staging có tài liệu:

~~~text
GET    /api/v1/products
GET    /api/v1/products/{id}
POST   /api/v1/cart/items
GET    /api/v1/orders/{orderId}
DELETE /api/v1/orders/{orderId}
GET    /admin/reports
~~~

Từ một lượt ZAP proxy với tài khoản **customer-test**, nhóm quan sát:

~~~text
GET /api/v1/products                    -> 200
GET /api/v1/products/42                 -> 200
GET /api/v1/products/43                 -> 200
POST /api/v1/cart/items                 -> 201
GET /api/v1/orders/1001                 -> 200
GET /admin/reports                      -> 403
~~~

**Câu hỏi 1:** Có bao nhiêu operation **đã quan sát thành công** nếu gộp hai URL sản phẩm theo route?

**Đáp án:** Bốn operation: GET /products, GET /products/{id}, POST /cart/items và GET /orders/{orderId}. GET /admin/reports bị 403 với role customer nên không được tính là đã truy cập thành công chức năng.

**Câu hỏi 2:** Có thể kết luận DELETE /orders/{orderId} không tồn tại không?

**Đáp án:** Không. Nó có trong tài liệu nhưng **chưa được gọi**. Vì có tác động xóa, không nên tự thử khi chưa có phê duyệt và fixture có thể khôi phục.

**Câu hỏi 3:** Hai URL /products/42 và /products/43 có luôn luôn là duplicate không?

**Đáp án:** Chúng có thể dùng chung route GET /products/{id}, nhưng vẫn phải giữ ví dụ gốc và kiểm tra ranh giới quyền nếu ID thuộc hai tenant/người dùng khác nhau.

**Câu hỏi 4:** Có nên thử đăng nhập admin bằng tài khoản được suy đoán từ thông báo lỗi 403?

**Đáp án:** Không. Chỉ dùng tài khoản staff-test được cấp qua quy trình hợp lệ. Tình trạng hiện tại là **role coverage gap**, không phải bằng chứng có lỗi phân quyền.

**Câu hỏi 5:** Nếu từ mã nguồn phát hiện thêm POST /api/v1/refunds, có thể tự thêm vào active scan không?

**Đáp án:** Không. Trước tiên kiểm tra route có được deploy, ai sở hữu, quyền kiểm thử, tác động giao dịch và môi trường sandbox. Source chỉ là **nguồn gợi ý khám phá**, không phải bằng chứng được phép quét.

## 14. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi trang chủ là toàn bộ ứng dụng | Bỏ sót API và trang cần xác thực | Kết hợp OpenAPI, proxy, browser flow và inventory |
| Chỉ lưu URL không lưu method | Không biết các operation ghi/xóa | Lưu method + route + role + content type |
| Đếm 1.000 URL khác query là 1.000 endpoint | Thổi phồng độ phủ | Chuẩn hóa route và schema tham số, giữ raw evidence |
| Gộp /users/me với /users/{id} quá sớm | Che mất khác biệt phân quyền | Dùng router/spec làm bằng chứng, lưu ngữ nghĩa |
| Cho crawler gửi mọi POST | Tạo bản ghi/giao dịch ngoài dự kiến | Giới hạn thao tác, dùng fixture và allowlist |
| Dùng user admin cho mọi kiểm tra | Bỏ sót ranh giới giữa vai trò | Lập ma trận operation × role |
| Tin rằng 401/403 là endpoint đã kiểm tra xong | Thực tế scanner chưa tới nghiệp vụ | Sửa cấu hình phiên/role và kiểm tra response |
| Diễn giải OPTIONS/Allow là danh sách tuyệt đối | Bỏ sót method hoặc suy sai hỗ trợ | Đối chiếu spec, router và request hợp lệ |
| Theo redirect ra host đối tác | Vượt quyền, tạo tải ngoài phạm vi | Dừng ở ranh giới, xin phê duyệt riêng |
| Đưa token, cookie vào HAR hoặc ticket | Rò rỉ bí mật | Khử nhạy cảm, giới hạn truy cập và lưu chứng cứ phù hợp |
| Coi operation observed là đã security-tested | Báo cáo “đã quét” thiếu thực chất | Tách trạng thái discovery với scan coverage |

## 15. Checklist bàn giao bề mặt cho nhóm DAST

**Phạm vi và quyền**

- [ ] Có host, scheme, port, path, method, môi trường, owner và phê duyệt.
- [ ] Đã giới hạn redirect, CDN, dịch vụ bên thứ ba và endpoint không được quét.
- [ ] Có rate limit, concurrency, thời gian, tổng request, cơ chế dừng và dữ liệu test.

**Thu thập và chuẩn hóa**

- [ ] Đã đối chiếu OpenAPI/router với lưu lượng browser/proxy và URL khám phá.
- [ ] Có phương thức HTTP đúng với bằng chứng; không tự suy GET sang POST/DELETE.
- [ ] Có route template, tham số, content type, phiên bản API và ví dụ an toàn.
- [ ] Có role, tenant, trạng thái phiên và tiền điều kiện cho operation quan trọng.
- [ ] Phân biệt observed, documented, unreachable, excluded và security-tested.
- [ ] GraphQL, SPA hoặc luồng đa bước được ghi riêng khi cần.

**Bằng chứng và độ phủ**

- [ ] Đã giữ raw evidence an toàn và bản normalized cho báo cáo.
- [ ] Cookie, token, dữ liệu cá nhân đã được khử hoặc bảo vệ.
- [ ] Có thống kê độ phủ operation/role/flow và phần chưa kiểm tra được.
- [ ] Các khoảng trống có lý do, người chịu trách nhiệm và kế hoạch bổ sung.
- [ ] Kết quả gắn với đúng bản deploy, tool version và thời điểm thu thập.

## Ghi nhớ

Khám phá bề mặt tấn công là quá trình **thu thập, chuẩn hóa và xác minh điểm vào của ứng dụng**, không chỉ lấy thật nhiều URL. Hãy quản lý **method + route + tham số + vai trò + trạng thái + bằng chứng**; kết hợp OpenAPI, ZAP proxy/crawler, trình duyệt và dữ liệu từ source để nhìn thấy cả phần dự kiến lẫn phần runtime thật sự. Ghi rõ những operation chưa quan sát hoặc chưa được phép thử, bảo vệ bí mật và giữ giới hạn tài nguyên. Chỉ khi biết phạm vi và độ phủ, nhóm mới có thể diễn giải đúng kết quả DAST và kết hợp với phát hiện SAST trong CI/CD.
