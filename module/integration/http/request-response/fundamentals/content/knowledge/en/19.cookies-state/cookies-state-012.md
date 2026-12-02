# Ảnh hưởng của cookie đến quyền riêng tư, bộ nhớ đệm và yêu cầu liên nguồn

Trong hành trình HTTP request–response, cookie giúp server nhận ra những yêu cầu có liên quan đến cùng một phiên đăng nhập hoặc một lựa chọn của người dùng. Nhưng mỗi khi trình duyệt lưu và gửi cookie, ba câu hỏi mới xuất hiện:

1. **Quyền riêng tư:** Cookie chứa định danh gì, được gửi đến ai và có thể dùng để theo dõi người dùng đến mức nào?
2. **Bộ nhớ đệm (cache):** Phản hồi có phụ thuộc vào cookie không, và có nguy cơ trả dữ liệu của người A cho người B không?
3. **Yêu cầu liên nguồn (cross-origin):** Khi trang web gọi API ở nguồn khác, trình duyệt có gửi cookie, chấp nhận `Set-Cookie` và cho JavaScript đọc phản hồi không?

Ba câu hỏi có liên quan nhưng được điều khiển bởi những cơ chế khác nhau: thuộc tính cookie và chính sách trình duyệt; `Cache-Control`/`Vary` và cách cấu hình cache; cuối cùng là Fetch, CORS và các quy tắc bảo vệ chống CSRF.

## 1. Cookie nằm ở đâu trong vòng đời request–response?

HTTP tự nó không yêu cầu server phải nhớ các request trước. Ứng dụng tạo trạng thái phiên bằng cách gửi một giá trị nhận diện qua header `Set-Cookie` trong response, rồi nhận lại giá trị ấy trong header `Cookie` của các request phù hợp.

Ví dụ, khi đăng nhập thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-session=s_7fK9opaque; Path=/; Secure; HttpOnly; SameSite=Lax

{"message":"Đăng nhập thành công"}
```

Sau khi lưu cookie, trình duyệt có thể gửi:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-session=s_7fK9opaque
Accept: application/json
```

Server tra mã phiên `s_7fK9opaque` trong kho phiên để xác định người dùng. Giá trị minh họa ở đây là **mã phiên không đoán được**, không phải mật khẩu hoặc thông tin cá nhân ở dạng rõ. Một response có thể chứa nhiều header `Set-Cookie` riêng biệt; request thường gom các cặp `tên=giá trị` vào một header `Cookie`.

Trình duyệt chỉ gửi cookie khi request thỏa **phạm vi host/domain, đường dẫn, HTTPS khi có `Secure`, thời hạn, `SameSite`, chính sách cookie và (nếu có) phân vùng cookie**. Server không thể giả định rằng mọi cookie từng cấp đều sẽ quay lại.

| Thuộc tính | Tác dụng khi xử lý cookie | Điều cần nhớ |
|---|---|---|
| Không có `Domain` | Cookie chỉ thuộc host đã cấp (host-only). | Cookie từ `api.example.com` không tự gửi đến `app.example.com`. |
| `Domain=example.com` | Có thể gửi tới `example.com` và các subdomain phù hợp. | Mở rộng phạm vi, cần cân nhắc khi nhiều subdomain có mức tin cậy khác nhau. |
| `Path=/account` | Giới hạn các URL path được gửi cookie. | `Path` không phải ranh giới bảo mật giữa các ứng dụng trên cùng origin. |
| `Max-Age`, `Expires` | Quy định thời hạn; `Max-Age` được ưu tiên khi cả hai cùng tồn tại. | Cookie phiên không có thời hạn cố định có thể được khôi phục qua tính năng restore session của trình duyệt. |
| `Secure` | Chỉ gửi qua kết nối bảo mật phù hợp, thông thường HTTPS. | Không thay thế việc phục vụ toàn bộ ứng dụng qua HTTPS. |
| `HttpOnly` | Ngăn JavaScript đọc cookie qua `document.cookie`. | Cookie vẫn có thể được gửi kèm request do JavaScript kích hoạt. |
| `SameSite=Strict/Lax/None` | Điều chỉnh khi nào cookie được gửi trong ngữ cảnh khác site. | Khác với CORS: `SameSite` chi phối gửi cookie, CORS chi phối việc JavaScript đọc phản hồi. |
| `Partitioned` | Yêu cầu lưu cookie theo phân vùng gắn với top-level site ở các trình duyệt hỗ trợ. | Phù hợp một số thành phần nhúng liên site; vẫn chịu chính sách riêng tư của trình duyệt. |

**Lưu ý:** `HttpOnly`, `Secure`, `SameSite` và `Partitioned` được khai báo trong **`Set-Cookie` của response**, không phải là những cờ mà client gửi lại trong `Cookie`. Server phải nhớ mình đã đặt cookie với thuộc tính nào.

## 2. Quyền riêng tư: cookie có thể trở thành định danh theo dõi

Cookie có thể phục vụ mục đích cần thiết như giữ đăng nhập, lưu ngôn ngữ hoặc giỏ hàng. Tuy nhiên, một định danh ổn định được gửi qua nhiều request cũng cho phép bên nhận liên kết các lần truy cập thành lịch sử hành vi. Nguy cơ tăng lên khi giá trị tồn tại lâu, được chia sẻ giữa nhiều dịch vụ hoặc được kết hợp với dữ liệu khác.

### First-party và third-party phụ thuộc vào bối cảnh truy cập

Giả sử người dùng đang mở trang `https://news.example.com`:

- Cookie do `news.example.com` sử dụng trong ngữ cảnh trang này thường được xem là **first-party**.
- Một iframe hoặc tài nguyên từ `https://metrics.other.test` trên trang đó có thể hoạt động trong **ngữ cảnh third-party**; việc gửi/lưu cookie của nó phụ thuộc `SameSite` và chính sách chặn/phân vùng cookie của trình duyệt.
- Nếu người dùng trực tiếp mở `https://metrics.other.test` ở tab chính thì cùng host đó lại ở ngữ cảnh first-party.

Vì vậy, “cookie của bên thứ ba” mô tả **quan hệ giữa bên cung cấp cookie và top-level site đang được xem**, không phải một loại cú pháp cookie riêng. Chính sách các trình duyệt khác nhau và có thể thay đổi; không được thiết kế chức năng quan trọng dựa trên giả định cookie third-party luôn hoạt động.

### Giảm lượng dữ liệu và hạn chế quyền truy cập

Với cookie xác thực, một cấu hình mặc định thường phù hợp là:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Trong đó, tiền tố `__Host-` yêu cầu cookie có `Secure`, `Path=/` và **không có `Domain`** ở các trình duyệt hỗ trợ quy tắc tiền tố. Điều này giúp tránh vô tình mở rộng phạm vi cookie phiên sang subdomain khác.

Một thiết kế tôn trọng quyền riêng tư cần:

- Chỉ lưu dữ liệu thật sự cần; với phiên đăng nhập, ưu tiên **mã phiên ngẫu nhiên** thay vì nhét email, vai trò, địa chỉ hoặc thông tin nhạy cảm vào cookie.
- Dùng HTTPS và `Secure` để giảm rủi ro lộ cookie trên đường truyền; thêm `HttpOnly` cho cookie mà JavaScript không cần đọc.
- Đặt thời hạn tương xứng với chức năng, xoay/thu hồi mã phiên khi cần (ví dụ sau đăng nhập hoặc đăng xuất), giới hạn lưu trữ log có chứa header `Cookie` và `Set-Cookie`.
- Phân biệt cookie cần thiết với cookie đo lường/quảng cáo; thực hiện lựa chọn, minh bạch mục đích, thời hạn và cách xóa theo yêu cầu quyền riêng tư và quy định áp dụng.
- Tránh mở rộng `Domain` hoặc đặt `SameSite=None` chỉ để “chữa” lỗi tích hợp mà chưa hiểu request có thực sự cần liên site hay không.

`HttpOnly` ngăn script đọc **giá trị cookie**, nhưng một script độc hại chạy trong trang vẫn có thể gọi API bằng phiên hiện có. Do đó cần kiểm soát XSS, phân quyền phía server và các cơ chế chống CSRF phù hợp; không có một thuộc tính cookie nào giải quyết mọi rủi ro.

## 3. Cookie làm thay đổi cách nghĩ về bộ nhớ đệm HTTP

Một cache có thể nằm trong trình duyệt (private cache) hoặc tại proxy, gateway, CDN (shared cache). Request thường trông giống nhau ở URL và method, nhưng cookie có thể làm response khác nhau:

```text
GET /dashboard + Cookie: session=alice  -> nội dung của Alice
GET /dashboard + Cookie: session=bob    -> nội dung của Bob
```

Nếu shared cache lưu response cho Alice rồi trả lại cho Bob chỉ vì cả hai cùng yêu cầu `GET /dashboard`, dữ liệu riêng tư sẽ bị lộ.

**Hai suy luận dễ sai:**

1. Request có header `Cookie` **không tự động** làm response trở thành “không thể cache” theo ngữ nghĩa HTTP. Cache vẫn xử lý theo quy tắc caching, header response và cấu hình thực tế.
2. Response có `Set-Cookie` **không tự động** cấm cache lưu phản hồi. Phải đặt chỉ dẫn cache chính xác cho dữ liệu có trạng thái hoặc cá nhân hóa.

### Các chỉ dẫn cache thường gặp

| Header của response | Ý nghĩa chính | Khi nên dùng |
|---|---|---|
| `Cache-Control: no-store` | Yêu cầu cache tuân thủ chuẩn không lưu request/response để tái sử dụng. | Dữ liệu tài khoản, thông tin nhạy cảm, phản hồi đăng nhập. |
| `Cache-Control: private` | Shared cache không được lưu response; private cache có thể lưu nếu không bị cấm bởi chỉ dẫn khác. | Nội dung cá nhân hóa được phép lưu ở phía trình duyệt. |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải xác thực lại với origin trước khi sử dụng. | Khi cần kiểm tra tính mới; **không đồng nghĩa `no-store`**. |
| `Cache-Control: public, max-age=3600` | Cho phép cache phản hồi phù hợp trong thời hạn khai báo, kể cả shared cache. | Tài nguyên thật sự dùng chung, không chứa dữ liệu riêng theo cookie. |
| `Vary: Cookie` | Yêu cầu cache phân biệt response theo giá trị header `Cookie` của request. | Chỉ khi có chiến lược cache theo cookie rõ ràng; dễ sinh rất nhiều biến thể. |

Ví dụ response của endpoint tài khoản:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Origin

{"displayName":"Người dùng hiện tại"}
```

Với tài nguyên công khai như CSS có tên phiên bản, có thể dùng:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=3600

/* CSS công khai, không phụ thuộc cookie */
```

`Vary: Cookie` có thể giúp giữ các biến thể đúng về mặt giao thức, nhưng không phải biện pháp thay thế cho `private` hoặc `no-store` trên dữ liệu nhạy cảm. Cookie thường chứa nhiều giá trị thay đổi liên tục, khiến khóa cache trở nên phân mảnh và tỷ lệ cache hit thấp. Một số CDN còn có quy tắc tùy chỉnh về bỏ qua cookie, chọn cookie tham gia cache key hoặc bỏ qua `Vary`; do đó phải kiểm tra cấu hình triển khai thực tế.

Đặc biệt chú ý endpoint trả trang HTML cá nhân hóa sau đăng nhập, endpoint đổi phiên, redirect có `Set-Cookie` và phản hồi lỗi tiết lộ thông tin cá nhân. Không chỉ các response `200 OK` mới cần xem xét caching. Với dữ liệu công khai lẫn dữ liệu riêng trên cùng URL, nên tách route/tài nguyên hoặc định nghĩa rõ điều kiện cache và đảm bảo không có nhầm lẫn người dùng.

### Cache và CORS có thể tác động lẫn nhau

Khi server phản hồi `Access-Control-Allow-Origin` bằng cách chọn từ danh sách origin hợp lệ, giá trị header này phụ thuộc header `Origin` của request. Nếu response được cache, cần bảo đảm các biến thể được tách đúng; `Vary: Origin` là chỉ dẫn thường cần trong trường hợp phản hồi thay đổi theo `Origin`.

`Vary: Origin` giải quyết biến thể chính sách CORS, **không** tự xử lý nội dung riêng theo cookie. Hai vấn đề phải được xem xét độc lập.

## 4. “Same-origin” và “same-site” là hai khái niệm khác nhau

**Origin** gồm bộ ba **scheme + host + port**. Chỉ cần một thành phần khác là cross-origin. **Site** trong cách xác định `SameSite` hiện đại thường là **scheme + registrable domain** (miền đăng ký được, có xét public suffix); port không làm đổi site.

| Trang đang mở | Đích request | So sánh |
|---|---|---|
| `https://app.example.com` | `https://api.example.com` | **Cross-origin, same-site**: khác host, cùng scheme và site. |
| `https://app.example.com` | `https://login.other.test` | **Cross-origin, cross-site**: khác site. |
| `https://app.example.com` | `http://app.example.com` | **Cross-origin, cross-site** theo cách xét site có scheme. |
| `https://app.example.com` | `https://app.example.com:8443` | **Cross-origin, same-site**: khác port nhưng cùng site. |

Điều này rất quan trọng khi ứng dụng frontend ở `app.example.com` gọi API `api.example.com`: đó vẫn là **cross-origin nên chịu CORS**, nhưng cookie `SameSite=Lax` có thể được gửi vì request **same-site**, nếu các điều kiện cookie khác thỏa mãn.

### `SameSite` quyết định gửi cookie trong ngữ cảnh nào

| Giá trị | Ý nghĩa thực hành |
|---|---|
| `Strict` | Không gửi cookie trên request cross-site; phù hợp thao tác cần ràng buộc chặt với site. |
| `Lax` | Gửi trên request same-site và một số điều hướng top-level cross-site bằng method an toàn (điển hình `GET`). Không gửi trong phần lớn `fetch`/iframe cross-site hoặc cross-site `POST`. |
| `None` | Cho phép gửi trong cả ngữ cảnh cross-site nếu đáp ứng các điều kiện khác; phải đi cùng `Secure` trên trình duyệt hiện đại. |

Khi không ghi `SameSite`, nhiều trình duyệt áp dụng mặc định gần với `Lax`, nhưng các chi tiết và ngoại lệ có thể khác nhau; hãy ghi rõ giá trị mong muốn. Không dùng `GET` để thay đổi trạng thái chỉ vì `Lax` cho phép cookie đi cùng một số điều hướng cross-site bằng `GET`.

**`SameSite` giúp giảm CSRF nhưng không thay thế token CSRF, kiểm tra `Origin`/`Referer` khi phù hợp và thiết kế endpoint đúng method.** CORS cũng không phải cơ chế chống CSRF hoàn chỉnh.

## 5. Cookie trong `fetch` liên nguồn: phải qua nhiều “cửa”

Xét trang chạy tại `https://app.example.com` gọi `https://api.example.com/profile`. Hai host là cross-origin nhưng same-site.

### Cửa 1: Cấu hình credentials của Fetch

```javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Không tải được hồ sơ");
}
const profile = await response.json();
```

Các giá trị `credentials` thường gặp:

- `same-origin`: giá trị mặc định của `fetch`; cookie chỉ được gửi/tiếp nhận trong request same-origin, **không đủ** cho `app.example.com` gọi `api.example.com`.
- `include`: cho phép gửi cookie phù hợp và xử lý `Set-Cookie` trong tương tác cross-origin, nhưng vẫn chịu `SameSite`, `Secure`, chính sách cookie và quy tắc trình duyệt.
- `omit`: bỏ credentials; không dùng cookie cho request và không nhận cookie từ response theo cơ chế Fetch.

Thuộc tính `credentials: "include"` **không biến cookie bị chặn thành cookie hợp lệ**. Cookie host-only cấp bởi `api.example.com` chỉ được gửi đến host phù hợp; cookie có `SameSite=Strict/Lax` sẽ không được gửi cho những request cross-site mà giá trị ấy cấm.

### Cửa 2: Server cho phép JavaScript đọc response bằng CORS

Với request credentialed cross-origin, API cần trả những header tương ứng, ví dụ:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Content-Type: application/json

{"id":"u123","displayName":"An"}
```

- `Access-Control-Allow-Origin` phải là một origin cụ thể được cho phép, **không thể dùng `*` cho response credentialed để JavaScript đọc được**.
- `Access-Control-Allow-Credentials` phải có giá trị `true` khi cho phép truy cập credentials.
- Nếu origin được lựa chọn động, phải kiểm tra allowlist chính xác và xử lý cache theo `Origin` (thường có `Vary: Origin`).
- JavaScript không thể đọc header `Set-Cookie` trực tiếp bằng `response.headers.get("set-cookie")`; đây là response header bị chặn khỏi giao diện JavaScript. Thêm `Access-Control-Expose-Headers` cũng không cho phép đọc nó.

CORS điều khiển **quyền đọc kết quả từ JavaScript**, không phải danh sách tất cả request được phép rời trình duyệt. Một số cross-origin request đơn giản có thể đã được gửi đến server dù response bị CORS chặn khi JavaScript cố đọc. Vì vậy endpoint thay đổi trạng thái vẫn phải tự kiểm tra xác thực, phân quyền và CSRF.

### Cửa 3: Cross-site cần chính sách cookie phù hợp

Nếu frontend `https://portal.other.test` gọi API `https://api.example.com` và thực sự cần cookie trên request cross-site, cookie thường phải được khai báo:

```http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=None
```

Ngay cả khi `credentials: "include"`, `SameSite=None; Secure` và CORS đều đúng, trình duyệt **vẫn có thể chặn hoặc phân vùng cookie third-party** do cài đặt bảo vệ quyền riêng tư. Đây là quyết định lưu/gửi cookie, khác với việc server cho phép CORS. Nếu chức năng quan trọng, cân nhắc thiết kế luồng xác thực first-party hoặc kiến trúc giảm phụ thuộc vào cookie third-party.

Với một widget cần giữ trạng thái riêng khi được nhúng trên nhiều top-level site, ở môi trường trình duyệt hỗ trợ cookie phân vùng có thể dùng:

```http
Set-Cookie: __Host-widget=opaque; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

Cookie `Partitioned` không mang một danh tính chung đi qua tất cả top-level site: bản lưu được tách theo site cấp trên. Hỗ trợ và giới hạn thực tế khác nhau giữa trình duyệt; cần kiểm tra đúng môi trường sản phẩm.

### Cửa 4: Preflight của CORS đối với request không đơn giản

Một `POST` gửi JSON là ví dụ thường kích hoạt preflight:

```javascript
await fetch("https://api.example.com/preferences", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ language: "vi" })
});
```

Trình duyệt gửi request thăm dò (thường **không kèm cookie**) trước:

```http
OPTIONS /preferences HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

Server có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

Khi preflight được chấp nhận, trình duyệt mới gửi request `POST` thực. Nếu server yêu cầu cookie xác thực **ngay ở preflight** thì dễ gây lỗi, vì preflight CORS thông thường không mang credentials. Đồng thời response của request thực vẫn cần header CORS hợp lệ; cho phép OPTIONS không tự động cho phép JavaScript đọc response POST.

## 6. Redirect: mỗi chặng tự áp dụng phạm vi cookie

Xét luồng:

```text
GET https://app.example.com/account
  -> 302 Location: https://login.other.test/start
GET https://login.other.test/start
  -> 200 trang đăng nhập
```

Cookie của `app.example.com` không được “mang hộ” sang `login.other.test`. Trình duyệt xét cookie riêng cho **mỗi URL đích** dựa trên domain, path, scheme, `SameSite` và bối cảnh điều hướng. Cookie cấp bởi server ở chặng redirect cũng phải tuân các quy tắc tiếp nhận cookie.

Khi debug, cần phân biệt **điều hướng top-level** đến trang đăng nhập với **`fetch` cross-origin** theo redirect: chúng có ngữ nghĩa credentials và CORS khác nhau. Nếu một request `POST` nhận redirect, loại status (ví dụ `302` hay `307/308`) còn ảnh hưởng đến việc method/body có được giữ ở chặng sau hay không; vì thế không nên suy luận về việc cookie “mất” nếu chưa xem toàn bộ chuỗi request.

## 7. Đọc trace và chẩn đoán lỗi trong trình duyệt

Mở Developer Tools → **Network**, chọn request/response cụ thể; nếu cần kiểm tra lưu trữ cookie thì mở **Application/Storage → Cookies**. Tìm theo đúng URL, host, scheme, redirect chain và từng request trong chuỗi.

| Hiện tượng | Giả thuyết cần kiểm tra | Dấu hiệu hữu ích |
|---|---|---|
| API cross-origin trả `401` dù người dùng đã đăng nhập | `fetch` đang dùng `credentials: "same-origin"`; cookie sai domain/path, hết hạn hoặc bị `SameSite`/third-party policy chặn. | Xem Request Headers → `Cookie` và lý do cookie bị loại trong DevTools. |
| Có `Set-Cookie` trong Network nhưng cookie không được lưu | `SameSite=None` thiếu `Secure`, `Domain` không hợp lệ, HTTPS không phù hợp, prefix sai hoặc bị chính sách trình duyệt chặn. | Xem mục Cookies/Issues của response và trạng thái cookie bị từ chối. |
| Server log cho thấy HTTP `200` nhưng frontend báo lỗi CORS | Thiếu `Access-Control-Allow-Origin`, origin không khớp, dùng `*` với credentials, thiếu `Access-Control-Allow-Credentials`, hoặc preflight thất bại. | Xem Console và request `OPTIONS` nếu có; đối chiếu cả response thực. |
| Người dùng thấy dữ liệu cũ hoặc dữ liệu người khác | Cache đã tái sử dụng response phụ thuộc cookie, cache key thiếu chiều trạng thái hoặc dùng sai `Cache-Control`. | Xem `Age`, `Cache-Control`, `Vary`, header CDN và cấu hình shared cache. |
| Cookie xuất hiện ở nhiều subdomain ngoài dự kiến | Cookie được đặt `Domain` quá rộng. | So sánh cookie host-only với cookie có `Domain`; kiểm tra prefix `__Host-`. |
| Đăng nhập chạy được khi mở trực tiếp nhưng hỏng trong iframe bên thứ ba | Khác bối cảnh first-party/third-party; `SameSite` hoặc chính sách chặn/phân vùng cookie. | So sánh top-level site, cookie bị loại và các lựa chọn kiến trúc xác thực. |

Có thể dùng `curl` để xem header HTTP:

```bash
curl -i https://api.example.com/profile
curl -i -H "Origin: https://app.example.com" https://api.example.com/profile
```

Tuy nhiên `curl` **không tái hiện chính sách CORS, `SameSite`, chặn third-party cookie hoặc Fetch credentials của trình duyệt**. Một lệnh `curl` nhận được `200` không chứng minh rằng JavaScript trên trang web sẽ được đọc response hay cookie sẽ được gửi.

Đặc biệt, `document.cookie` không hiển thị cookie `HttpOnly`. Không thấy cookie bằng JavaScript **không đủ** để kết luận trình duyệt chưa lưu cookie đó.

## 8. Ba tình huống ghép cơ chế

### Tình huống A — Frontend và API khác subdomain

Frontend `https://app.example.com` gửi `GET` đến `https://api.example.com/me`. Cookie phiên được host API cấp với `Secure; HttpOnly; SameSite=Lax`, không có `Domain`.

- Hai origin khác nhau nên frontend cần `credentials: "include"` và API cần CORS credentialed hợp lệ.
- Hai địa chỉ cùng site nên `SameSite=Lax` không tự chặn request vì lý do cross-site.
- Cookie host-only thuộc `api.example.com` vẫn có thể gửi tới API mà không cần chia sẻ cookie cho `app.example.com`.
- Response `/me` mang thông tin người dùng: dùng `Cache-Control: no-store` (hoặc một chiến lược private cache được kiểm soát chặt) để tránh rò dữ liệu qua shared cache.

### Tình huống B — Widget nhúng trên website đối tác

Một iframe từ `https://widget.example.com` được nhúng trong `https://merchant.other.test` và muốn giữ phiên riêng cho widget.

- Request từ iframe đến host widget nằm trong bối cảnh cross-site so với trang cấp trên. Cookie `SameSite=Lax` thường không phù hợp cho request subresource/iframe cross-site.
- `SameSite=None; Secure` cho phép cookie được xét gửi trong bối cảnh này, nhưng chính sách cookie third-party vẫn có thể chặn.
- Nếu phù hợp, cookie `Partitioned` có thể giữ trạng thái widget tách biệt theo từng top-level site. Không giả định widget sẽ dùng chung một cookie định danh giữa các đối tác.
- Nếu iframe gọi API ở origin khác của nó, còn phải xử lý `credentials` và CORS cho lời gọi ấy.

### Tình huống C — CDN cache nhầm trang cá nhân hóa

`GET /home` trả lời chào theo tài khoản dựa trên `Cookie: session=...` nhưng cấu hình CDN cache HTML theo URL mà không tính đến người dùng.

- Người A truy cập trước; response cá nhân hóa bị lưu vào shared cache.
- Người B truy cập sau cùng URL và nhận dữ liệu của A: vấn đề nằm ở **chính sách/cache key**, không được giải quyết bằng `HttpOnly` hoặc `SameSite`.
- Cách xử lý tốt là tách nội dung công khai có thể cache khỏi phần riêng, đồng thời trả `Cache-Control: private` hoặc `no-store` cho nội dung phụ thuộc phiên. Kiểm tra lại quy tắc CDN và khả năng dữ liệu đã lưu phải được vô hiệu hóa.

## 9. Quy tắc thiết kế cho từng loại endpoint

| Loại endpoint | Cookie/credentials | Cache | Liên nguồn |
|---|---|---|---|
| `POST /login`, `POST /logout` | Cookie phiên bảo mật; thu hồi hoặc xóa đúng scope khi đăng xuất. | `no-store` cho phản hồi nhạy cảm. | Chỉ mở CORS khi thực sự cần; chống CSRF và kiểm tra origin phù hợp. |
| `GET /me`, `GET /account` | Phiên theo host đúng; `HttpOnly; Secure; SameSite` phù hợp. | Thường `no-store`; tránh shared cache. | Với frontend khác origin: `credentials: "include"` và CORS credentialed chính xác. |
| `GET /assets/app.hash.js` | Không nên phụ thuộc vào cookie. | Có thể dùng cache công khai dài hạn khi tên file mang phiên bản. | Nếu cần chia sẻ cross-origin, thường không cần credentials. |
| API công khai có CORS | Không nên yêu cầu cookie nếu tài nguyên thực sự công khai. | Có thể cache công khai theo thời hạn phù hợp. | Có thể dùng `Access-Control-Allow-Origin: *` khi không dùng credentials và dữ liệu cho phép công khai. |
| Widget/iframe liên site | Xác định rõ first-party, third-party, `SameSite=None` và khả năng `Partitioned`. | Không cache chung nội dung phiên. | Phải xử lý riêng việc nhúng iframe, quyền đọc API và chính sách cookie. |

Khi đọc một vấn đề HTTP liên quan đến cookie, hãy đặt lần lượt các câu hỏi: **Cookie có được lưu không?** → **Request hiện tại có được gửi cookie đó không?** → **Response có thể bị cache và tái sử dụng cho ai?** → **Nếu gọi cross-origin, JavaScript có được đọc response không?** → **Request thay đổi trạng thái đã được bảo vệ trước CSRF chưa?** Thứ tự này giúp xác định đúng tầng gây lỗi, thay vì đổi `SameSite`, mở CORS hoặc tắt cache một cách mò mẫm.
