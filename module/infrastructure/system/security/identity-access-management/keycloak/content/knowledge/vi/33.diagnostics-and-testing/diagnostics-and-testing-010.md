# 401 khác với 403 và cách xác định nơi từ chối

Ứng dụng dùng Keycloak không có nghĩa mọi lỗi truy cập đều do Keycloak phát sinh. Một request có thể bị từ chối ở WAF, reverse proxy, gateway, Keycloak hoặc chính API nghiệp vụ. Mã 401 hay 403 là điểm bắt đầu để điều tra; cần kết hợp endpoint, challenge, nội dung phản hồi và log trên đường đi để xác định nguyên nhân.

Trong chương **Chẩn đoán và kiểm thử** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này xây dựng quy trình phân biệt lỗi xác thực với lỗi từ chối truy cập và tìm đúng thành phần đã ra quyết định. Cách tiếp cận áp dụng cho ứng dụng OIDC/OAuth 2.0, tích hợp SAML và các API quản trị hoặc nghiệp vụ, không phụ thuộc ngôn ngữ hay framework.

## 1. Hiểu đúng ý nghĩa của 401 và 403

Theo HTTP, 401 biểu thị request thiếu thông tin xác thực hợp lệ cho tài nguyên đích. Server tạo phản hồi 401 phải gửi challenge phù hợp trong `WWW-Authenticate`. Còn 403 biểu thị server hiểu request nhưng từ chối thực hiện; lý do có thể liên quan đến quyền hoặc một chính sách khác. Xem [RFC 9110, mục 15.5.2 và 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2).

| Mã | Cách diễn giải để bắt đầu chẩn đoán | Không được suy ra chỉ từ mã |
| --- | --- | --- |
| 401 | Thành phần trả lỗi chưa chấp nhận thông tin xác thực cho tài nguyên này | User đã nhập sai mật khẩu Keycloak |
| 403 | Thành phần trả lỗi quyết định không cho thực hiện request | Token chắc chắn đã hợp lệ ở mọi lớp |
| 404 | Tài nguyên không được tìm thấy hoặc hệ thống không công bố sự tồn tại | Chắc chắn không có kiểm tra quyền liên quan |
| 302/303 | Trình duyệt đang được chuyển sang bước khác | Đăng nhập đã thành công hay thất bại hoàn toàn |

Cách nói ngắn “401 là chưa đăng nhập, 403 là đã đăng nhập nhưng thiếu quyền” hữu ích cho một API được thiết kế theo quy ước đó, nhưng không đủ để điều tra hệ thống nhiều lớp. WAF có thể trả 403 trước khi có bất kỳ kiểm tra token nào. Gateway có thể sửa mã phản hồi của upstream. Một ứng dụng cũng có thể dùng mã lỗi chưa đúng ngữ nghĩa chuẩn.

Đối với API dùng OAuth bearer token, RFC 6750 mô tả `invalid_token` thường đi với 401 và `insufficient_scope` thường đi với 403. Đây là những tín hiệu có giá trị khi thành phần triển khai tuân theo giao thức, không phải bằng chứng rằng mọi 403 đều do scope. Xem [Bearer Token Usage, Error Codes](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1).

## 2. Trước tiên, xác định request nào thất bại

Một lần nhấn “đăng nhập” hoặc “xem đơn hàng” có thể tạo nhiều request. Ghi lại **method, URL, endpoint, thời điểm và mã của đúng request lỗi**.

| Endpoint hoặc loại request | Thành phần cần nghĩ đến |
| --- | --- |
| Authorization endpoint của Keycloak | Luồng trình duyệt, redirect, session và chính sách đăng nhập |
| Token endpoint của Keycloak | Grant, xác thực client, code/refresh token và cấu hình client |
| UserInfo hoặc introspection | Token và điều kiện truy cập của endpoint đó |
| `/admin/realms/...` | Xác thực và quyền quản trị Keycloak |
| API nghiệp vụ như `/orders/42` | Gateway, bộ xác minh token và chính sách của API |
| `OPTIONS` trước một API call | CORS preflight tại proxy/gateway/API |
| Callback SAML hoặc broker | Kiểm tra phản hồi, phiên xác thực và chính sách của bên nhận |

Các endpoint OIDC chính của Keycloak được liệt kê trong [hướng dẫn bảo vệ ứng dụng bằng OIDC](https://www.keycloak.org/securing-apps/oidc-layers). Đừng gộp lỗi `/token` và lỗi gọi API thành cùng một vấn đề chỉ vì cả hai đều xuất hiện sau đăng nhập.

Trong Browser DevTools, xem Network thay vì chỉ đọc thông báo giao diện. Một ứng dụng có thể đổi mọi lỗi thành câu “bạn không có quyền” dù response thật là 401 do token hết hạn. Khi có redirect, xem chuỗi response để biết mã đầu tiên được trả từ đâu.

Nếu chưa có response HTTP vì DNS, kết nối hoặc TLS thất bại, bạn chưa ở bài toán 401/403. Tìm đúng lớp thất bại giúp tránh thay role để xử lý một lỗi chứng thư.

## 3. Vẽ đường đi thực tế của request

Một kiến trúc thường gặp:

```mermaid
flowchart LR
    A[Trình duyệt hoặc client] --> B[WAF và reverse proxy]
    B --> C[API gateway]
    C --> D[API nghiệp vụ]
    A --> E[Keycloak để đăng nhập và lấy token]
    D -. Lấy khóa hoặc introspection khi cần .-> E
```

Với xác minh JWT tại API, mỗi request nghiệp vụ không nhất thiết gọi Keycloak. API có thể dùng khóa đã cache để kiểm tra token và tự quyết định quyền. Vì vậy, không có sự kiện mới ở Keycloak tại thời điểm `/orders/42` bị 403 là điều có thể hoàn toàn bình thường.

Mỗi thành phần trên sơ đồ có thể:

- Tự tạo phản hồi từ chối.
- Chuyển tiếp mã từ upstream.
- Thay body, header hoặc status của phản hồi.
- Chuyển sang trang đăng nhập hoặc trang lỗi khác.

Muốn xác định nơi từ chối, cần biết request đã tới lớp nào và lớp đó đã trả gì. Chỉ nhìn hostname công khai chưa đủ, vì nhiều endpoint khác nhau có thể được xuất bản qua cùng một proxy.

## 4. Đọc response theo thứ tự: status, challenge, body, dấu vết

### 4.1. Các response minh họa

Thiếu credential ở một API bearer có thể được biểu diễn như sau:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/json

{"error":"authentication_required"}
```

Token không hợp lệ theo quy tắc của API:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/json

{"error":"invalid_token"}
```

Token được chấp nhận nhưng không đủ scope theo hợp đồng:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Đây là ví dụ giả để đọc cấu trúc, không phải cam kết về body do mọi thư viện hoặc endpoint Keycloak trả về. Hệ thống cũng không nhất thiết công bố chi tiết nội bộ như tên policy hoặc điều kiện tenant cho client.

### 4.2. Giá trị của từng tín hiệu

| Tín hiệu | Có thể gợi ý | Giới hạn |
| --- | --- | --- |
| `WWW-Authenticate` | Scheme và lỗi xác thực/ủy quyền theo giao thức | Có thể bị proxy lọc hoặc thành phần triển khai thiếu |
| JSON error | Nhánh xử lý cụ thể của endpoint | Body có thể bị thay hoặc là định dạng riêng |
| HTML lỗi | Trang proxy/WAF hoặc trang đăng nhập | Không đủ xác định nguồn chỉ bằng giao diện |
| `Server`, `Via` | Một số thành phần đi qua | Header có thể ẩn, sửa hoặc không phản ánh nơi ra quyết định |
| Request/trace ID | Ghép log giữa các thành phần | Phải hiểu thành phần nào tạo, truyền và ghi ID |
| Log có lý do từ chối | Bằng chứng quyết định ở một lớp | Cần tương quan đúng request, không ghép theo thời gian gần giống |

`realm` trong challenge HTTP không nhất thiết là tên realm Keycloak. Nó là một phần của challenge do bên trả response lựa chọn. Tương tự, thiếu `WWW-Authenticate` không đủ để khẳng định phản hồi đến từ WAF; có thể ứng dụng hoặc proxy chưa giữ đúng header chuẩn.

## 5. Quy trình xác định nơi từ chối

### Bước 1: Đóng khung một lần thử

Chọn một endpoint đọc trong môi trường thử, một danh tính và một thời điểm. Ghi method, path, origin nếu là trình duyệt, và loại token được gửi. Không bắt đầu bằng việc thay nhiều policy cùng lúc.

### Bước 2: Xác định response đầu tiên

Trong một shell tương thích POSIX, có thể quan sát response của endpoint thử như sau:

```bash
curl --include --silent --show-error \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  'https://api-test.example.com/orders/42'
```

Ví dụ dùng access token lab được cung cấp qua cơ chế phù hợp; không ghi token thật vào script hoặc báo cáo. Lệnh không dùng `--location`, nên bạn quan sát response đầu tiên thay vì tự đi theo redirect. Trên Windows có thể gọi `curl.exe` với cách truyền biến phù hợp của shell.

Không dùng kết quả `HEAD` thay cho `GET` nếu lỗi thực tế nằm ở `GET`: các method có thể đi qua policy hoặc route khác nhau. Với thao tác ghi, chỉ tái hiện trên dữ liệu thử và kiểm soát việc gửi lặp.

### Bước 3: Ghép log ở điểm vào và upstream

Dùng request ID hoặc trace ID do hệ thống tin cậy quản lý, kết hợp method/path và timestamp. Kiểm tra:

1. Edge đã nhận request chưa và trả status nào?
2. Edge có chuyển request vào gateway/upstream không?
3. Gateway có chấp nhận xác thực không, có gọi API không?
4. API có nhận request và đã xác định principal nào?
5. Lớp nào ghi lý do từ chối hoặc status đầu tiên?

Nếu không thấy log ở API, hãy xác nhận logging thực sự được bật và không bị sampling trước khi kết luận request chưa tới đó. Thiếu log là tín hiệu cần kiểm tra, không phải bằng chứng tuyệt đối.

### Bước 4: So status ngoài cùng với status upstream

Ví dụ log giả:

```text
request_id=diag-072 edge.status=403 edge.upstream_status=401
request_id=diag-072 gateway.status=401 gateway.reason=missing_bearer
request_id=diag-072 gateway.api_called=false
```

Trong ví dụ này, client nhìn thấy 403 nhưng gateway đã từ chối vì thiếu bearer token; API chưa được gọi. Thay role trong Keycloak sẽ không giải quyết header bị thiếu hoặc policy mapping status ở edge.

### Bước 5: Kiểm tra đầu vào của lớp ra quyết định

Khi đã tìm được lớp từ chối, kiểm tra chính dữ liệu mà nó nhận được: có header Authorization không, principal đã được xác minh chưa, role/scope nào được đọc và tài nguyên thuộc tenant nào. Không lấy dữ liệu từ một token khác ở frontend để suy ra lớp đó nhận đúng token.

## 6. Nhánh 401 tại API: credential thiếu hoặc chưa được chấp nhận

### 6.1. Kiểm tra credential có đến nơi không

Đối chiếu request ở client và điểm xác minh token:

- Header có đúng dạng `Authorization: Bearer <access-token>` không?
- Proxy hoặc gateway có bỏ header trên route này không?
- Client có gửi nhầm ID token, refresh token hoặc token của nhà cung cấp danh tính bên ngoài không?
- Request lỗi có phải request khác, ví dụ preflight, redirect hoặc một call nền chưa gắn token không?
- Route có yêu cầu cơ chế khác như mTLS hoặc credential riêng của gateway không?

Một access token của upstream IdP dùng để đăng nhập qua broker không tự trở thành token được API tin cậy. API có thể chỉ chấp nhận issuer Keycloak đã cấu hình.

### 6.2. Nếu token đã đến, kiểm tra quy tắc xác minh

| Điểm kiểm tra | Dấu hiệu cần đối chiếu |
| --- | --- |
| Issuer | Đúng realm, hostname và môi trường mà API tin cậy |
| Audience | API đích có trong audience theo hợp đồng |
| Chữ ký và khóa | Thuật toán được cho phép, khóa xác minh đúng và cache khóa phù hợp |
| Thời hạn | `exp`, `nbf` nếu có, đồng hồ và mức lệch cho phép |
| Loại token | Access token cho tài nguyên này, không phải token dùng cho mục đích khác |
| Kiểm tra bổ sung | Introspection, trạng thái hoặc ràng buộc token theo kiến trúc |

Giải mã được payload không chứng minh chữ ký hợp lệ. Introspection báo một trạng thái cũng không thay thế mọi kiểm tra quyền và ràng buộc của API.

Nếu API trả `invalid_token` do audience sai, sửa quá trình cấp token hoặc hợp đồng audience. Không tắt kiểm tra audience chỉ để request chuyển sang 200. Nếu issuer sai do nhầm môi trường, refresh token từ cùng môi trường sai vẫn không giải quyết nguyên nhân.

### 6.3. Chú ý thời điểm và nhiều node

Token mới và token cũ có thể cùng tồn tại trong ứng dụng, cache hoặc gateway. Ghi thời điểm cấp/hết hạn và một dấu vết tương quan phù hợp để biết request nào dùng token nào, thay vì lưu toàn bộ token vào log.

Nếu lỗi chỉ xảy ra trên một instance, so cấu hình issuer/audience, nguồn khóa, đồng hồ và phiên bản policy giữa các node. Đừng kết luận Keycloak phát hành token ngẫu nhiên trước khi loại trừ khác biệt cấu hình ở các bộ xác minh.

## 7. Nhánh 403: tìm chính sách đã từ chối

### 7.1. Xác thực thành công không có nghĩa đủ quyền

Nếu log của API cho thấy token đã được chấp nhận và principal được xác định, hãy đọc kết quả đánh giá quyền:

- Endpoint yêu cầu role hoặc scope nào?
- Đó là realm role, client role hay một quyền nghiệp vụ riêng?
- API đọc đúng đường dẫn claim và đúng client ID không?
- Tài nguyên có thuộc tenant hoặc phạm vi dữ liệu của người dùng không?
- Có điều kiện sở hữu, thời gian, trạng thái tài khoản hoặc mức xác thực bổ sung không?
- Request là đọc hay ghi, và method có bị policy khác kiểm soát không?

Ví dụ, token có client role `orders-api / order-read` không đương nhiên cho phép sửa đơn hàng. User được đọc dữ liệu tenant A cũng không đương nhiên được đọc đơn hàng của tenant B.

Không giải quyết 403 bằng cách cấp role quản trị rộng nếu endpoint chỉ cần một quyền hẹp. Trước hết, chứng minh điều kiện nào chưa đạt và đó có phải kết quả đúng theo chính sách không.

### 7.2. 403 có thể xuất hiện trước bước kiểm tra token

Nếu request chưa tới bộ xác minh của API, tìm các chính sách ở phía trước: IP/network allowlist, WAF, route, origin, method hoặc giới hạn truy cập của gateway. Refresh token không thay đổi một request đang bị chặn bởi những điều kiện đó.

Với Keycloak sau reverse proxy, tài liệu nêu cấu hình proxy headers không phù hợp có thể dẫn đến 403 ở request có kiểm tra origin. Khi có dấu hiệu này, kiểm tra URL công khai, proxy mode và forwarded headers từ nguồn tin cậy. Xem [cấu hình reverse proxy cho Keycloak](https://www.keycloak.org/server/reverseproxy).

Không thêm quyền user để sửa sai origin, và không tin tùy ý forwarded headers do client bên ngoài gửi. Bản sửa phải nằm ở cấu hình proxy và ranh giới tin cậy thực tế.

## 8. Lỗi ở token endpoint và Admin API có nghĩa khác nhau

### 8.1. 401 ở token endpoint có thể là xác thực client

Trong nhiều grant, client phải xác thực với token endpoint. Do đó, 401 có thể liên quan đến client ID, client secret, phương thức xác thực client hoặc assertion; nó không tự chứng minh mật khẩu người dùng sai.

Đọc trường `error` trong response. OAuth phân biệt `invalid_client`, `invalid_grant`, `unauthorized_client` và những lỗi request khác. Nhiều lỗi grant được trả với 400, nên không áp dụng máy móc bảng 401/403 của resource server cho token endpoint. Xem [RFC 6749, Token Error Response](https://www.rfc-editor.org/rfc/rfc6749.html#section-5.2).

Khi chẩn đoán client credentials, principal của token là service account. Thêm quyền cho một user đang mở Console không sửa quyền của service account đó.

### 8.2. 403 ở Admin API là bài toán quyền quản trị

Một access token gọi API nghiệp vụ được chưa chắc có quyền gọi `/admin/realms/...`. Ngược lại, role nghiệp vụ tên `admin` không mặc nhiên là role quản trị Keycloak.

Kiểm tra realm đích, danh tính gọi API, role quản trị hoặc Fine-Grained Admin Permissions cho đúng tài nguyên và thao tác. Quyền xem, quản lý, gán role hoặc đặt lại credential có thể là những quyền khác nhau. Xem [quản lý quyền truy cập tài nguyên realm](https://www.keycloak.org/docs/26.8.1/server_admin/#_fine_grained_permissions).

Nếu token xác thực hợp lệ nhưng được phép quản lý một nhóm user cụ thể, việc gọi vào user ngoài nhóm có thể bị từ chối đúng thiết kế. Hãy kiểm chứng cả trường hợp được phép và bị cấm thay vì cấp `realm-admin` để mọi request đều thành công.

## 9. Khi trình duyệt báo CORS hoặc phiên không hợp lệ

### 9.1. Tách preflight khỏi request nghiệp vụ

Trình duyệt có thể gửi `OPTIONS` để hỏi origin, method và header nào được phép trước khi gửi request chứa Authorization. Preflight không gửi bearer token của request nghiệp vụ theo cách bạn đang kiểm tra ở `GET`/`POST`. Nếu gateway yêu cầu bearer token ngay trên preflight, trình duyệt có thể không gửi request nghiệp vụ.

Ví dụ quan sát preflight trong lab:

```bash
curl --include --silent --show-error --request OPTIONS \
  --header 'Origin: https://portal-test.example.com' \
  --header 'Access-Control-Request-Method: GET' \
  --header 'Access-Control-Request-Headers: authorization' \
  'https://api-test.example.com/orders/42'
```

Lệnh này giúp quan sát response cho một request tương tự, nhưng `curl` không thực thi chính sách CORS như trình duyệt. Vẫn cần xác nhận kết quả bằng Browser DevTools. Hành vi CORS và credential được định nghĩa trong [Fetch Standard](https://fetch.spec.whatwg.org/#cors-protocol-and-credentials).

Cho phép preflight hợp lệ không có nghĩa cho phép truy cập dữ liệu. Request nghiệp vụ sau đó vẫn phải được xác thực và phân quyền. Cấu hình cần cho phép đúng origin, method và header theo hợp đồng, không mở mọi origin để che một lỗi 401/403.

### 9.2. CORS có thể che response thật

Nếu response lỗi thiếu header CORS phù hợp, mã JavaScript có thể chỉ nhận lỗi mạng/CORS trong khi Network vẫn cho thấy response 401 hoặc 403. Hãy xác định phản hồi thực tế và lớp phát sinh trước, rồi sửa cách hệ thống trả header cho cả đường thành công lẫn đường lỗi theo chính sách.

Web Origins của client Keycloak không tự cấu hình CORS cho mọi API nghiệp vụ. API hoặc gateway phục vụ tài nguyên vẫn cần cấu hình CORS của chính nó.

### 9.3. Với luồng dùng cookie hoặc form

Request của Admin Console, Account Console hoặc luồng trình duyệt có thể phụ thuộc cookie phiên, origin và trạng thái hành động. Một 403 ở đây không nhất thiết được giải quyết bằng bearer token mới.

Kiểm tra phiên hết hạn, cookie có được gửi đúng không, URL/scheme, origin và trạng thái form theo flow. Không bỏ kiểm tra CSRF hoặc origin để làm một thao tác trình duyệt chạy được. Với SAML, cũng cần quan sát request callback và log của bên kiểm tra assertion thay vì suy từ thông báo lỗi giao diện.

## 10. Ba ca điều tra điển hình

### Ca A: 401 ở API vì token sai audience

User đăng nhập qua `portal-web`, token có chữ ký hợp lệ nhưng không dành cho `orders-api`. API ghi lý do xác minh audience thất bại và trả 401.

Cách xử lý: xác định audience theo hợp đồng, kiểm tra client scope/audience mapper và request cấp token, rồi lấy access token mới. Bằng chứng hoàn tất là token đúng được API chấp nhận, còn token dành cho API khác vẫn bị từ chối.

### Ca B: 403 ở API vì khác tenant

Token được API chấp nhận, user có quyền đọc đơn hàng, nhưng đơn hàng được yêu cầu thuộc tenant khác. Log chính sách ghi từ chối ở kiểm tra phạm vi tài nguyên.

Cách xử lý: nếu request nhầm tài nguyên, sửa lựa chọn tenant/tài nguyên ở client. Nếu chính sách/mapping sai, sửa đúng quan hệ nghiệp vụ. Không mở quyền đọc mọi tenant để làm ca thử này thành công.

### Ca C: 403 ngoài cùng nhưng nguyên nhân là origin/proxy

Sau khi đổi domain đăng nhập, một số thao tác qua proxy tới Keycloak bị 403. User có quyền đúng và token không thay đổi.

Cách xử lý: đối chiếu response, log kiểm tra origin và cấu hình hostname/proxy headers. Chứng minh URL công khai được tái dựng đúng qua proxy. Sau sửa, kiểm tra lại request từ origin hợp lệ và request từ nguồn không được phép.

Ba ca có triệu chứng gần giống nhau ở giao diện, nhưng bản sửa nằm ở ba nơi: cấp token, quyền trên tài nguyên và cấu hình proxy.

## 11. Kiểm thử để xác nhận bản sửa không mở rộng quyền

| Ca thử | Điều cần chứng minh |
| --- | --- |
| Không có token trên API được bảo vệ | Bị yêu cầu xác thực theo hợp đồng |
| Token hết hạn hoặc chữ ký sai | Không được chấp nhận |
| Token sai issuer hoặc audience | Không được dùng thay token của tài nguyên đích |
| Token hợp lệ nhưng thiếu role/scope cần thiết | Không thực hiện được nghiệp vụ bị giới hạn |
| Token hợp lệ và đủ quyền trong tenant đúng | Hoàn thành nghiệp vụ dự kiến |
| Cùng token nhưng tài nguyên tenant khác | Vẫn bị từ chối theo chính sách |
| Preflight từ origin được phép | CORS hoạt động mà không bỏ bảo vệ request thật |
| Request từ nguồn bị WAF/policy chặn | Giữ đúng giới hạn đã thiết kế |
| Gọi Admin API bằng user/service account hạn chế | Chỉ thao tác được trong phạm vi quản trị được cấp |

Kiểm chứng cả nơi phát sinh lỗi và phản hồi ngoài cùng. Một bản sửa giúp API trả challenge đúng nhưng gateway vẫn biến mọi lỗi thành 403 sẽ tiếp tục gây nhầm lẫn cho client và hệ thống quan sát.

Client cũng cần chiến lược phản ứng phù hợp. Với token hết hạn và refresh được phép, có thể refresh theo luồng đã thiết kế rồi thử lại có giới hạn. Với 403 do thiếu quyền, việc liên tục refresh cùng danh tính thường không thay đổi kết quả. Không tạo vòng lặp đăng nhập hoặc retry vô hạn, đặc biệt với thao tác có thể làm thay đổi dữ liệu.

## 12. Báo cáo nguyên nhân theo thành phần và quyết định

Một báo cáo hữu ích nên có cấu trúc:

```text
Request: GET /orders/42 tại môi trường test
Client quan sát: 401
Nơi ra quyết định: bộ xác minh token của orders-api
Bằng chứng: cùng request ID, token đã đến API, audience không khớp
Nguyên nhân: optional client scope cần thiết không được yêu cầu khi lấy token
Bản sửa: sửa request scope của portal-web và nhận token mới
Xác nhận: truy cập đúng thành công; token sai audience vẫn bị từ chối
```

Đây là mẫu báo cáo giả; chỉ ghi những dữ kiện đã được chứng minh. Nếu chưa tìm được nơi ra quyết định, ghi rõ khoảng chưa quan sát được và phép kiểm tra tiếp theo thay vì kết luận “Keycloak lỗi quyền”.

Khi gặp 401 hoặc 403, hãy lần lượt xác định request, endpoint, lớp phát sinh phản hồi, credential mà lớp đó nhận và điều kiện đã từ chối. Kết quả cần đạt là một nguyên nhân có thể kiểm chứng cùng bản sửa đúng phạm vi, giữ nguyên việc từ chối những truy cập không được phép.
