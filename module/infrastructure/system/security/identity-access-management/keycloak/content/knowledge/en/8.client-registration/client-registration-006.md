# Web Origins, CORS và ranh giới với xác thực

Một ứng dụng có thể đăng nhập thành công qua Keycloak nhưng JavaScript vẫn không đọc được response khi gọi token endpoint, UserInfo hoặc API. Ngược lại, một request có thể đến được server dù trình duyệt báo lỗi CORS. Hai hiện tượng này xuất phát từ việc **CORS là cơ chế kiểm soát quyền đọc response của mã chạy trong trình duyệt**, không phải cơ chế xác thực người dùng hay client.

Trong Keycloak, cấu hình Web Origins tham gia xử lý những tương tác CORS được hỗ trợ theo client và endpoint. Nó cần được cấu hình chính xác, nhưng không thay thế redirect URI, PKCE, xác minh token, phân quyền API, MFA hoặc phòng chống CSRF.

Bài này giúp người học xác định đúng origin, hiểu request thường và preflight, cấu hình Web Origins có phạm vi rõ ràng và chẩn đoán lỗi mà không vô tình mở rộng quyền truy cập.

## 1. Origin là gì?

Với các URL HTTP/HTTPS thông thường, origin được xác định bởi bộ ba:

```text
scheme + host + port hiệu lực
```

Ví dụ:

```text
https://portal.example.test
```

có scheme `https`, host `portal.example.test` và port HTTPS mặc định. Path, query và fragment không phải thành phần của origin.

| URL | Quan hệ với `https://portal.example.test` |
|---|---|
| `https://portal.example.test/home` | Cùng origin |
| `https://portal.example.test/callback?x=1` | Cùng origin |
| `https://portal.example.test:443` | Cùng origin theo port mặc định được chuẩn hóa |
| `http://portal.example.test` | Khác scheme, khác origin |
| `https://portal.example.test:8443` | Khác port, khác origin |
| `https://admin.example.test` | Khác host, khác origin |
| `https://api.example.test` | Khác host, khác origin |

Các subdomain cùng một tên miền không mặc nhiên cùng origin. Hai đường dẫn trên cùng origin cũng không trở thành hai vùng bảo mật riêng chỉ nhờ khác path.

Khi cấu hình Web Origins, giá trị thường cần là origin:

```text
https://portal.example.test
```

không phải URL callback:

```text
https://portal.example.test/oidc/callback
```

Origin có thể có quy tắc đặc biệt với URL hoặc môi trường khác. Không cho phép `null` chỉ để xử lý các nguồn opaque như một số trang `file:` hoặc iframe sandbox; nhiều ngữ cảnh không liên quan có thể cùng gửi giá trị `Origin: null`.

## 2. Same-origin policy và CORS giải quyết vấn đề nào?

Trình duyệt dùng same-origin policy để hạn chế mã của một origin đọc dữ liệu từ origin khác. Nếu không có ranh giới này, một trang độc hại có thể cố đọc dữ liệu từ các hệ thống mà người dùng đang đăng nhập.

CORS cho server một cách khai báo rằng mã từ một số origin được phép đọc response của request cross-origin theo điều kiện cụ thể.

Ví dụ:

```text
Trang frontend:
  https://portal.example.test

Keycloak:
  https://identity.example.test

API:
  https://api.example.test
```

JavaScript trên frontend đang gọi hai origin khác. Keycloak quyết định CORS cho response của Keycloak; API quyết định CORS cho response của API. Cấu hình ở một bên không tự cấu hình bên còn lại.

### Không phải mọi truy cập cross-origin đều là CORS fetch

Những hành vi sau có cơ chế khác nhau:

| Hành vi | Điểm cần hiểu |
|---|---|
| Chuyển cả trang sang màn hình đăng nhập Keycloak | Là điều hướng trình duyệt, không giống việc JavaScript fetch response đăng nhập |
| `fetch` UserInfo hoặc API từ frontend | Bị áp dụng quy tắc CORS khi cross-origin |
| Backend gọi token endpoint | Không bị trình duyệt áp dụng CORS |
| Nhúng trang vào iframe | Còn chịu chính sách frame, cookie và hạn chế trình duyệt riêng |
| Tải nội dung không an toàn từ trang HTTPS | Có thể bị chặn vì mixed content trước khi xử lý CORS |

Không sửa Web Origins để chữa mọi lỗi đăng nhập, iframe hoặc cookie. Cần xác định đúng loại tương tác bị chặn.

## 3. Request đơn giản có thể được gửi trước khi CORS được chấp nhận

Với một số request đáp ứng điều kiện safelisted về method, header và content type, trình duyệt có thể gửi request thực tế mà không gửi preflight trước.

Sau khi nhận response, trình duyệt kiểm tra các header CORS để quyết định JavaScript có được đọc response hay không.

Ví dụ một POST dùng `application/x-www-form-urlencoded` và không có header ngoài điều kiện cho phép có thể không cần preflight. Vì vậy, không thấy OPTIONS không đồng nghĩa không có CORS.

Điểm bảo mật quan trọng:

> Response bị chặn không chứng minh request chưa đến server hoặc server chưa thực hiện tác động.

Đó là một lý do CORS không thay thế phòng chống CSRF. Một hành động thay đổi trạng thái dùng cookie vẫn cần bảo vệ phù hợp tại server, ngay cả khi trang độc hại không đọc được kết quả.

Cũng không dùng GET để thực hiện thay đổi nhạy cảm rồi trông chờ CORS bảo vệ. Semantics của endpoint và chính sách xác thực/phân quyền phải đúng trước.

## 4. Preflight hoạt động như thế nào?

Một request có method hoặc header ngoài điều kiện safelisted thường khiến trình duyệt gửi OPTIONS trước. Đây là preflight để hỏi server có cho phép kiểu request cross-origin đó không.

Ví dụ frontend muốn gọi UserInfo bằng Bearer token:

```http
OPTIONS /realms/workforce/protocol/openid-connect/userinfo
Origin: https://portal.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Response phù hợp có thể có dạng:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin
```

Đây là ví dụ giao thức đã giản lược. Status, tập header và hành vi của endpoint thực tế cần được kiểm tra theo deployment.

Sau khi preflight được chấp nhận, trình duyệt mới gửi request thực tế tương ứng:

```http
GET /realms/workforce/protocol/openid-connect/userinfo
Origin: https://portal.example.test
Authorization: Bearer <access-token>
```

Response thực tế cũng cần header CORS phù hợp để JavaScript đọc được. OPTIONS thành công không đủ nếu response của GET hoặc POST thiếu header cần thiết.

### Preflight không phải request đăng nhập

Preflight thông thường không mang Bearer token của request thực tế để chứng minh người dùng. Nếu proxy bắt mọi OPTIONS phải có Authorization như API nghiệp vụ, preflight hợp lệ có thể bị từ chối trước khi request thật được gửi.

Cho phép xử lý preflight không có nghĩa bỏ xác thực ở request nghiệp vụ. Cần tách:

```text
OPTIONS: kiểm tra điều kiện CORS
GET/POST/... thực tế: kiểm tra CORS cần thiết và toàn bộ bảo vệ endpoint
```

Một preflight được chấp nhận không chứng minh token hợp lệ, người dùng đã đăng nhập hay có role cần thiết.

## 5. Web Origins trong Keycloak kiểm soát phạm vi nào?

Web Origins nằm trong cấu hình client và được Keycloak sử dụng ở những endpoint/luồng có xử lý CORS tương ứng. Không coi đây là công tắc CORS toàn cục cho mọi tài nguyên trên cùng hostname.

Ví dụ client `portal-spa` được phép chạy tại:

```text
https://portal.example.test
```

thì origin này cần được cấu hình đúng cho những request cross-origin mà client thực hiện đến Keycloak.

Cần phân biệt:

- Token endpoint hoặc UserInfo có cách xác định client/ngữ cảnh và xử lý CORS riêng.
- Endpoint quản trị không được mở cho frontend chỉ vì một client thông thường đã có Web Origins.
- Endpoint tùy biến hoặc extension có thể cần xử lý riêng.
- API nghiệp vụ ngoài Keycloak phải có chính sách CORS của chính nó.

Không thêm origin vào một client ngẫu nhiên rồi kỳ vọng mọi request đến Keycloak đều được cho phép. Phải xác định request đang thuộc client nào, token hoặc code thuộc ngữ cảnh nào và endpoint nào trả response.

### Cấu hình cụ thể và có chủ sở hữu

Một danh sách production có thể gồm:

```text
https://portal.example.test
https://operations.example.test
```

Chỉ thêm origin thật sự cần đọc response liên quan đến client. Mỗi origin được thêm mở rộng tập mã trình duyệt có thể tương tác theo chính sách đó.

Nếu origin thuộc bên thứ ba hoặc tenant tự cung cấp, cần quy trình xác nhận quyền sở hữu và mục đích sử dụng. Không sao chép nguyên một URL người dùng gửi vào danh sách tin cậy mà không kiểm tra.

## 6. Phân biệt Web Origins, redirect URI và các URL khác

| Cấu hình | Câu hỏi nó trả lời |
|---|---|
| Valid Redirect URIs | Sau luồng đăng nhập, Keycloak được phép chuyển kết quả tới callback nào? |
| Web Origins | JavaScript từ origin nào được phép đọc response cross-origin được hỗ trợ? |
| Root URL và URL cơ sở liên quan | Cơ sở để giải quyết một số URL/cấu hình của client |
| URL đăng xuất hợp lệ | Sau các thao tác logout tương ứng, được chuyển hướng tới đâu? |
| Cấu hình frame/cookie | Trang có được nhúng, cookie có được gửi trong ngữ cảnh đó không? |

Ví dụ:

```text
Valid Redirect URI:
  https://portal.example.test/oidc/callback

Web Origin:
  https://portal.example.test
```

Đăng nhập chuyển hướng thành công không chứng minh CORS đã đúng. Ngược lại, cho phép origin không cho phép tùy ý dùng mọi callback trên origin đó.

Một lỗi thường gặp là thêm `https://portal.example.test` vào Web Origins để chữa redirect URI bị từ chối. Hai cấu hình kiểm tra hai ranh giới khác nhau nên thay đổi này có thể không sửa được lỗi và còn mở rộng bề mặt không cần thiết.

## 7. Ý nghĩa của `+` và `*`

### Giá trị `+`

Keycloak hỗ trợ giá trị đặc biệt `+` để suy ra các web origin từ Valid Redirect URIs trong cấu hình tương ứng. Cách này giảm lặp lại, nhưng tạo sự phụ thuộc giữa hai cấu hình.

Nếu thêm callback ở một origin mới, tập origin có thể được suy ra cũng thay đổi. Vì vậy cần đánh giá cả tác động CORS khi sửa redirect URI.

Với relative URL, Root URL và các cấu hình liên quan, cần kiểm tra origin được giải quyết thực tế trong deployment. Không coi `+` là một tập cố định đã được duyệt vĩnh viễn.

Chọn `+` khi quan hệ “mọi origin của callback hợp lệ đều được phép đọc response liên quan” đúng với chính sách. Nếu không, dùng danh sách origin rõ ràng.

### Giá trị `*`

Wildcard cho phép phạm vi rộng và không phù hợp như cách sửa lỗi chung cho một ứng dụng có origin đã biết. Không bật chỉ để thông báo lỗi biến mất rồi quên thu hẹp.

CORS của trình duyệt có ràng buộc riêng với request dùng credentials: response `Access-Control-Allow-Origin: *` không thay cho một origin cụ thể khi request cần chế độ credentials tương ứng.

Điều đó không có nghĩa wildcard an toàn nhờ trình duyệt tự chặn mọi trường hợp. Với dữ liệu hoặc endpoint cho phép truy cập không dùng browser-managed credentials, phạm vi đọc response có thể vẫn rộng.

Không mặc định một chuỗi như `https://*.example.test` được mọi cấu hình CORS hỗ trợ theo cách mong muốn. CORS response phải được phát hành đúng quy tắc giao thức; việc cấu hình pattern có được hỗ trợ hay không cần kiểm tra riêng, thay vì trả nguyên pattern như một origin hợp lệ.

## 8. Cookie, credentials và Bearer token là các vấn đề liên quan nhưng khác nhau

### Request dựa trên cookie

Nếu ứng dụng cần trình duyệt gửi cookie cross-origin, phải xét cả:

- Cấu hình fetch/XHR tương ứng, chẳng hạn chế độ credentials.
- `Access-Control-Allow-Origin` phù hợp.
- `Access-Control-Allow-Credentials` khi cần.
- Thuộc tính cookie như SameSite và Secure.
- Chính sách cookie bên thứ ba và các hạn chế riêng của trình duyệt.
- Bảo vệ CSRF của thao tác thay đổi trạng thái.

Ví dụ response cho một trường hợp credentialed CORS có thể cần:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
```

Các header này không tự làm trình duyệt gửi một cookie đã bị chính sách cookie chặn. Cũng không nên bật credentials ở mọi endpoint khi không có nhu cầu.

### Request dùng Bearer token

Một SPA có thể đặt access token vào header Authorization khi gọi API. Header này thường làm request cần preflight. API phải cho phép header tương ứng trong chính sách CORS và vẫn xác minh token.

Không phải cứ có Bearer token là phải bật `credentials: include`. Việc gửi token tường minh trong Authorization và việc trình duyệt tự gửi cookie cross-origin cần được thiết kế riêng theo mô hình ứng dụng.

Dù request dùng cookie hay Bearer, CORS không quyết định token có đúng issuer, audience, thời hạn hoặc role không. Đó là nhiệm vụ của bên nhận.

## 9. CORS không phải xác thực và không phải tường lửa

Header Origin do trình duyệt quản lý trong ngữ cảnh web liên quan. Một HTTP client ngoài trình duyệt có thể tự đặt hoặc bỏ header đó. Vì vậy server không được dùng:

```text
Origin nằm trong whitelist -> coi như đã xác thực
```

Một công cụ dòng lệnh có thể gửi `Origin: https://portal.example.test`; điều này không chứng minh request đến từ mã đã được tổ chức phê duyệt.

| Cơ chế | Bảo vệ chính | Không thay thế |
|---|---|---|
| CORS | Quyền đọc response của mã trình duyệt cross-origin | Xác thực, phân quyền, chặn client ngoài trình duyệt |
| PKCE | Liên kết code với bên nắm verifier trong luồng phù hợp | Client secret máy chủ hoặc policy API |
| Client authentication | Xác thực client theo phương thức cấu hình | Quyền của người dùng và role của API |
| Kiểm tra access token | Xác minh bằng chứng được gửi đến API | Điều kiện tài nguyên và nghiệp vụ |
| CSRF protection | Chống một số request bị ép thực hiện bằng credential tự động | XSS hoặc toàn bộ lỗi CORS |
| CSP và frame policy | Giới hạn tài nguyên hoặc nhúng trang theo chính sách | CORS và quyền truy cập API |

Các endpoint công khai như metadata giao thức có thể chủ động cho phép đọc rộng. Điều đó không chứng minh endpoint chứa dữ liệu người dùng nên có cùng chính sách. Chính sách phải phù hợp dữ liệu và mục đích của từng tài nguyên.

## 10. Origin được cho phép là một ranh giới tin cậy rộng

Origin không có path. Nếu `https://portal.example.test` được cho phép, mã ở các path khác trên cùng origin cũng nằm trong cùng ranh giới origin của trình duyệt.

Ví dụ:

```text
https://portal.example.test/app
https://portal.example.test/legacy
https://portal.example.test/uploads
```

Không thể dùng Web Origins để nói “chỉ tin JavaScript tại `/app`”. Nếu một khu vực cùng origin bị XSS hoặc cho chạy mã không tin cậy, mã đó có thể thực hiện những tương tác mà origin được phép, trong phạm vi các credential nó có thể sử dụng.

Điều này dẫn đến các quyết định kiến trúc:

- Tách nội dung không tin cậy sang origin khác khi cần.
- Không cho phép origin chỉ vì nó cùng tên miền tổ chức nếu mức độ quản trị khác nhau.
- Đánh giá vòng đời domain và nguy cơ origin cũ không còn thuộc quyền quản lý.
- Dọn origin đã ngừng sử dụng thay vì giữ mãi để tránh lỗi.

CORS không chữa được XSS trên chính origin được tin cậy. Xác thực mạnh của người dùng cũng không tự loại bỏ nguy cơ mã độc chạy trong phiên của họ.

## 11. Quy trình cấu hình thực tế

### Bước 1: Vẽ đúng đường đi của request

Ghi rõ:

```text
Trang nào phát sinh JavaScript?
Origin của trang là gì?
Request đi tới Keycloak hay API khác?
Endpoint cụ thể là gì?
Đây là điều hướng hay fetch/XHR?
Request dùng cookie, Bearer hay cơ chế khác?
```

Ví dụ:

```text
origin nguồn: https://portal.example.test
client OIDC: portal-spa
đích: https://identity.example.test/.../userinfo
phương thức: GET
header: Authorization
```

### Bước 2: Cấu hình đúng client

Trong client tương ứng trên Admin Console, mở phần cấu hình Web Origins và khai báo origin cần thiết hoặc cơ chế suy ra phù hợp. Tên tab và vị trí có thể khác theo phiên bản.

Giữ Valid Redirect URIs theo callback hợp lệ. Không thay cả hai bằng wildcard để rút ngắn việc chẩn đoán.

### Bước 3: Kiểm tra lớp proxy và gateway

Xác định thành phần nào phát hành header CORS. Nếu cả proxy và Keycloak cùng thêm `Access-Control-Allow-Origin`, response có thể chứa giá trị trùng hoặc không hợp lệ.

Không trả một danh sách origin phân cách bằng dấu phẩy trong một header như thể đó là một origin hợp lệ. Với chính sách chọn origin động, response cần đúng origin được cho phép và xử lý cache phù hợp, thường liên quan tới `Vary: Origin`.

Proxy cũng không được chuyển OPTIONS sang trang đăng nhập hoặc loại bỏ các header cần thiết một cách ngoài dự kiến.

### Bước 4: Kiểm tra bằng trình duyệt thật

Dùng Network và Console để xem request thực tế, preflight nếu có và response. Công cụ HTTP ngoài trình duyệt hữu ích để xem header, nhưng không thực thi CORS như trình duyệt nên không đủ để kết luận frontend hoạt động.

### Bước 5: Kiểm tra cả trường hợp không được phép

Thử origin không có trong danh sách và token sai hoặc thiếu quyền. Mục tiêu là origin hợp lệ đọc được response đúng phạm vi, còn bảo vệ xác thực/phân quyền vẫn hoạt động độc lập.

Không coi việc request từ origin lạ đến server là tự động thất bại kiểm soát: với request không cần preflight, điều cần kiểm tra ở lớp CORS là quyền đọc response. Các tác động nghiệp vụ phải được bảo vệ bằng những lớp khác.

## 12. Chẩn đoán thông báo lỗi CORS

Thông báo trên Console thường là triệu chứng ở trình duyệt. Phải xem request và response thật để tìm nguyên nhân.

### Không có OPTIONS

Có thể request không cần preflight. Kiểm tra response thực tế và header CORS. Cũng có thể request bị chặn sớm bởi CSP, mixed content, DNS hoặc TLS.

Không tự thêm header tùy ý vào frontend chỉ để ép preflight như một cách sửa lỗi.

### OPTIONS bị 401, 403 hoặc chuyển hướng

Kiểm tra proxy, lớp xác thực chung và endpoint đích. Preflight không phải request nghiệp vụ đã mang access token. Đảm bảo request thực tế vẫn được xác thực sau khi xử lý preflight đúng.

### OPTIONS thành công nhưng request thực tế vẫn bị chặn

Kiểm tra header trên response thực tế, bao gồm response lỗi. Có thể request đã bị từ chối vì token sai nhưng đường xử lý lỗi không phát hành header CORS cần thiết, làm frontend chỉ thấy lỗi CORS chung.

Không sửa bằng cách cho phép mọi origin. Cần giải quyết cả lỗi xác thực gốc lẫn cách trả response cho origin được phép theo chính sách.

### `Access-Control-Allow-Origin` không khớp

So sánh giá trị Origin do trình duyệt gửi với cấu hình: scheme, host, port, `localhost` so với `127.0.0.1` và môi trường đang mở.

Không thêm path vào Web Origins để khớp URL trang. Path không phải phần origin.

### Header trùng hoặc cache trả sai origin

Kiểm tra proxy/CDN và cách cache response. Nếu response phụ thuộc Origin nhưng cache không phân biệt đúng, một request có thể nhận header dành cho origin khác.

Chọn một nơi chịu trách nhiệm rõ ràng cho CORS và bảo toàn những header cần thiết trong toàn bộ đường trả response.

### Backend gọi thành công nhưng browser thất bại

Đây là điều hoàn toàn có thể xảy ra vì backend không chịu cơ chế CORS của trình duyệt. Tiếp tục kiểm tra CORS; không suy ra phải tắt xác thực hoặc đưa client secret cho frontend.

### Đăng nhập hoặc iframe lỗi dù CORS đúng

Kiểm tra redirect URI, CSP, frame policy, SameSite, cookie bên thứ ba và cách thực hiện luồng. Một request fetch theo redirect đến trang đăng nhập cũng không tương đương với điều hướng trình duyệt đúng luồng OIDC.

## 13. Môi trường phát triển và nhiều tenant

### Localhost

Các origin sau khác nhau:

```text
http://localhost:5173
http://localhost:3000
http://127.0.0.1:5173
https://localhost:5173
```

Cấu hình đúng origin development cần dùng, tách khỏi client production khi mô hình triển khai cho phép. Không đưa mọi port hoặc origin thử nghiệm vào production để tránh phải quản lý cấu hình.

Chạy frontend bằng một local web server có origin rõ ràng phù hợp hơn việc mở file trực tiếp rồi cho phép `null`. Không yêu cầu người dùng tắt bảo vệ trình duyệt như giải pháp triển khai.

### Tenant có frontend riêng

Nếu mỗi tenant có origin riêng, cần quản trị vòng đời danh sách origin: xác minh domain, thêm khi kích hoạt và gỡ khi kết thúc. Không để tenant tự thêm origin vào client dùng chung có phạm vi dữ liệu rộng mà không đánh giá mô hình tin cậy.

Một origin được cho phép không phải bằng chứng request thuộc tenant đó. Token và API vẫn phải xác minh tenant, role và tài nguyên.

Có thể cần client riêng hoặc thiết kế quản trị khác để giảm phạm vi thay đổi. Lựa chọn phụ thuộc cách ly, số lượng tenant và yêu cầu vận hành, không chỉ phụ thuộc số dòng trong Web Origins.

## 14. Ma trận kiểm chứng

| Tình huống | Điều cần xác nhận |
|---|---|
| Origin đúng, token hợp lệ | Frontend đọc được dữ liệu theo quyền |
| Origin đúng, token sai hoặc hết hạn | Bảo vệ endpoint từ chối; frontend xử lý lỗi phù hợp |
| Origin đúng, thiếu role | Không vượt qua phân quyền chỉ nhờ CORS |
| Origin không được cho phép | Không nhận quyền đọc response cross-origin ngoài chính sách |
| Request safelisted không có preflight | Vẫn hiểu và kiểm tra CORS ở response thực tế |
| Preflight không có Bearer token | Được xử lý theo chính sách CORS, không bị nhầm với request nghiệp vụ |
| OPTIONS được chấp nhận, request thật thiếu token | Request thật vẫn bị bảo vệ |
| Backend hoặc công cụ HTTP tự đặt Origin | Không được coi là đã xác thực |
| Cookie cross-origin bị browser chặn | Không sửa bằng cách chỉ mở rộng Web Origins |
| Proxy và Keycloak cùng thêm header | Không có header trùng hoặc giá trị không hợp lệ |
| Callback hợp lệ ở origin mới khi dùng `+` | Tác động CORS được đánh giá có chủ đích |
| API nghiệp vụ ở origin khác | Có chính sách CORS riêng và xác minh token riêng |
| Frontend cùng origin có khu vực không tin cậy | Ranh giới tin cậy được đánh giá, không dựa vào path |

Web Origins là một cấu hình cần thiết để ứng dụng trình duyệt tương tác đúng với Keycloak. Nó làm đúng nhiệm vụ khi chỉ mở quyền đọc response cho những origin đã được xác định, trong khi xác thực, phân quyền, tenant và bảo vệ giao dịch vẫn được thực thi ở các lớp tương ứng.