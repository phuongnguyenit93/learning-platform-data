# 301, 302, 303, 307 và 308: các kiểu chuyển hướng cần phân biệt

Trong hành trình HTTP request–response, server đôi khi không trả ngay nội dung ở URL client đang truy cập mà hướng client đến **một URI khác**. Cơ chế này được gọi là **HTTP redirect (chuyển hướng)**. Năm mã trạng thái **`301 Moved Permanently`**, **`302 Found`**, **`303 See Other`**, **`307 Temporary Redirect`** và **`308 Permanent Redirect`** đều thường đi cùng header `Location`, nhưng chúng **khác nhau về tính lâu dài và cách xử lý HTTP method/body khi client tiếp tục request**.

Hiểu sai các mã này có thể khiến form `POST` trở thành `GET` ngoài ý muốn, upload body bị bỏ, client gửi lặp lại thao tác tạo dữ liệu, hoặc cache ghi nhớ một URL đã thay đổi quá lâu. Để phân tích đúng, cần đọc cả **URL, method, status code, request headers, response headers, body, phiên bản HTTP, cache và kết nối**.

> **Quy tắc quan trọng:** Cùng có `Location` không có nghĩa các redirect tương đương. Hãy xác định **vĩnh viễn hay tạm thời**, **client có được đổi method sang `GET` hay bắt buộc giữ nguyên**, và **request ban đầu có body/tác dụng phụ hay không**.

## 1. Redirect diễn ra như thế nào?

Một redirect thông thường bao gồm **ít nhất hai HTTP request/response riêng biệt**:

1. Client gửi request đến URL ban đầu.
2. Server trả mã `3xx` và thường kèm `Location` để chỉ URI đích.
3. Client quyết định có tự đi theo redirect hay không. Nếu đi theo, nó tạo **request mới** đến URI đích với method và body theo ngữ nghĩa mã redirect và chính sách của client.
4. Server tại đích trả response cuối, chẳng hạn `200 OK`, `201 Created` hoặc một mã lỗi.

Ví dụ chuyển một trang tài liệu cũ sang URL mới:

```http
GET /docs/v1/introduction HTTP/1.1
Host: learn.example.test

```

```http
HTTP/1.1 301 Moved Permanently
Location: /docs/introduction
Content-Length: 0

```

Sau đó client **có thể** tự gửi:

```http
GET /docs/introduction HTTP/1.1
Host: learn.example.test

```

Và nhận:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html lang="vi"><body>Tài liệu mới</body></html>
```

Hai response `301` và `200` thuộc **hai lượt trao đổi**. Server ở request ban đầu không tự “đổi URL trên dây” thành URL mới; **client** là bên quyết định tạo request tiếp theo, trừ khi một HTTP client/thư viện đã tự động thực hiện thay ứng dụng.

### Đọc đúng `Location`

`Location` là **response header** chứa URI reference của đích được server chỉ ra. URI đích có thể là:

- Đường dẫn tương đối theo origin, ví dụ `Location: /docs/introduction`.
- URI tương đối với đường dẫn hiện tại, ví dụ `Location: ../new-guide`.
- URI tuyệt đối, ví dụ `Location: https://docs.example.test/guide`.

Client phân giải URI tương đối dựa trên URI đích của request ban đầu theo quy tắc URI. Header `Location` là một **chỉ dẫn**, không phải cam kết đích luôn tồn tại, luôn an toàn hay luôn trả `200`; server đích vẫn có thể trả thêm redirect hoặc một mã khác.

`Location` cũng xuất hiện với **`201 Created`**, nhưng khi đó nó xác định tài nguyên đã tạo, **không mang ngữ nghĩa tự động chuyển hướng của `3xx`**. Vì vậy đừng quyết định redirect chỉ bằng sự hiện diện của header này.

## 2. Bảng phân biệt năm mã quan trọng

| Mã | Chuyển hướng | Quy tắc với method khi tự đi theo | Request body | Tình huống điển hình |
|---|---|---|---|---|
| **`301 Moved Permanently`** | **Lâu dài** | Với `POST`, user agent **có thể** đổi thành `GET` để tương thích lịch sử | Nếu đổi `POST` thành `GET`, body không được gửi lại | Chuyển địa chỉ trang/tài nguyên lâu dài |
| **`302 Found`** | **Tạm thời** | Với `POST`, user agent **có thể** đổi thành `GET` | Nếu đổi sang `GET`, body không được gửi lại | Tạm đưa người dùng sang URL khác |
| **`303 See Other`** | Đến một tài nguyên khác để **xem kết quả** | Thường thực hiện request truy xuất bằng **`GET`**; với request `HEAD`, tiếp tục `HEAD` | Không phát lại body của tác vụ `POST` ban đầu dưới dạng `GET` | Mô hình **Post/Redirect/Get** |
| **`307 Temporary Redirect`** | **Tạm thời** | **Không được đổi method** khi tự động redirect | Phải bảo toàn nội dung request khi phát lại | Tạm chuyển endpoint `POST`/`PUT` sang URL khác |
| **`308 Permanent Redirect`** | **Lâu dài** | **Không được đổi method** khi tự động redirect | Phải bảo toàn nội dung request khi phát lại | Chuyển endpoint API lâu dài nhưng giữ ngữ nghĩa method |

**“Không được đổi method”** là ràng buộc đối với user agent **nếu nó quyết định tự động theo redirect**; không có nghĩa mọi client bắt buộc phải theo redirect. Một ứng dụng có thể dừng, báo lỗi hoặc yêu cầu người dùng xác nhận theo chính sách an toàn riêng.

Một cách nhớ đơn giản:

- **`301` và `308`**: nơi ở mới **lâu dài**, nhưng `308` có bảo đảm **giữ method/body**.
- **`302` và `307`**: địa điểm mới **tạm thời**, nhưng `307` có bảo đảm **giữ method/body**.
- **`303`**: xem **kết quả qua một request truy xuất**, thường là `GET` sau khi `POST` hoàn tất.

## 3. `301 Moved Permanently`: địa chỉ đã chuyển lâu dài

`301` cho biết tài nguyên có URI mới mang tính **lâu dài**. Server thường gửi `Location` và các client có hỗ trợ redirect có thể dùng URI mới cho những lần truy cập sau. Tuy nhiên, đối với `POST`, vì hành vi lịch sử của trình duyệt, user agent **được phép** đổi `POST` thành `GET` khi tự đi theo `301`. Không nên dùng `301` cho một API mà việc giữ nguyên body của `POST` là điều bắt buộc.

### Ví dụ: Đổi URL tài liệu

```http
GET /manuals/http-old HTTP/1.1
Host: docs.example.test

```

```http
HTTP/1.1 301 Moved Permanently
Location: /manuals/http
Cache-Control: public, max-age=86400
Content-Length: 0

```

Khi theo redirect, client có thể tiếp tục bằng `GET /manuals/http`. `Cache-Control: public, max-age=86400` trong ví dụ cho phép cache sử dụng độ mới được chỉ định nếu các điều kiện cache khác được thỏa mãn. Vì đây là chuyển hướng vĩnh viễn, trước khi triển khai cần bảo đảm URL mới **thật sự ổn định**.

### Lưu ý với `POST`

Giả sử client gửi `POST /api/orders` và nhận `301` trỏ đến `/api/v2/orders`. Một số user agent có thể gửi `GET /api/v2/orders`, **không còn JSON body tạo đơn hàng**. Nếu đích yêu cầu `POST` thì chuỗi này sẽ hỏng về mặt ngữ nghĩa. Khi cần **giữ nguyên `POST`** cho việc di chuyển endpoint dài hạn, `308` được thiết kế rõ ràng hơn.

## 4. `302 Found`: URL tạm thời, không bảo đảm giữ `POST`

`302` nói rằng tài nguyên có thể được tìm thấy **tạm thời** ở URI khác. Server không có ý định xác nhận URI mới là vị trí lâu dài cho các request trong tương lai. `302` phù hợp khi hướng một request truy xuất qua đích tạm thời và sự thay đổi method không gây vấn đề.

```http
GET /promotions/today HTTP/1.1
Host: shop.example.test

```

```http
HTTP/1.1 302 Found
Location: /promotions/weekend
Cache-Control: no-store
Content-Length: 0

```

Ở ví dụ này, client theo `GET` đến `/promotions/weekend` và URL ban đầu có thể được dùng lại ở thời điểm khác. `Cache-Control: no-store` chỉ là lựa chọn của ứng dụng minh họa, không phải header bắt buộc của `302`.

### Tại sao `302` dễ gây nhầm khi gửi form?

Về lịch sử, nhiều trình duyệt chuyển `POST` thành `GET` khi nhận `302`. HTTP cho phép user agent thực hiện hành vi này để tương thích; **không thể coi `302` là cam kết giữ body**. Hai trường hợp:

```text
POST /checkout + JSON body
    ↓ 302 Found, Location: /checkout-next
Client A: GET /checkout-next          (được phép với POST)
Client B: POST /checkout-next + body  (cũng có thể xảy ra)
```

Nếu muốn chủ động biến một lệnh `POST` thành request lấy trang kết quả bằng `GET`, **`303` diễn đạt ý đồ đó rõ hơn**. Nếu muốn phát lại nguyên request sang đích tạm thời, dùng **`307`**.

## 5. `303 See Other`: xem kết quả ở tài nguyên khác

`303` chỉ ra rằng client có thể tìm thấy **một tài nguyên khác hữu ích để xem phản hồi cho hành động vừa thực hiện**. Sau `POST`, client thường gửi **`GET`** đến URI trong `Location`; với request `HEAD`, tiếp tục dùng `HEAD`. Đây là mã thường dùng trong mô hình **Post/Redirect/Get (PRG)**.

### Ví dụ: Gửi form rồi mở trang xác nhận

Client gửi form:

```http
POST /orders HTTP/1.1
Host: shop.example.test
Content-Type: application/x-www-form-urlencoded

productId=42&quantity=1
```

Server tạo đơn hàng và trả:

```http
HTTP/1.1 303 See Other
Location: /orders/481/confirmation
Content-Length: 0

```

Trình duyệt đi theo bằng một **request truy xuất mới**:

```http
GET /orders/481/confirmation HTTP/1.1
Host: shop.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html><body>Đơn hàng 481 đã được tạo</body></html>
```

Trang xác nhận được tải bằng `GET`, nên việc người dùng **refresh trang kết quả** thông thường chỉ tải lại `GET`, không tự gửi lại body `POST` trước đó. PRG hữu ích với form tạo đơn, đặt lịch, gửi phản hồi, v.v.

> **Giới hạn quan trọng:** PRG giúp giảm việc gửi lại form khi **refresh trang kết quả**; nó **không tự bảo đảm chống tạo trùng** nếu người dùng gửi form hai lần hoặc nếu `POST` trước đó đã xử lý xong nhưng client bị mất response. Với thao tác có tác dụng phụ, API vẫn cần cơ chế idempotency hoặc kiểm soát trùng theo nghiệp vụ.

### `303` và `201 Created` khác nhau

- **`201 Created`** xác nhận tài nguyên **đã được tạo**; `Location` (nếu có) chỉ tài nguyên mới. Client không bắt buộc tự tạo request mới để đọc kết quả.
- **`303 See Other`** hướng client **đi lấy một tài nguyên khác** để xem kết quả; nó không phải thông báo chuẩn tự thân rằng tài nguyên đã được tạo.

Nếu làm API JSON cho máy, `201` với body và `Location` thường giúp client có kết quả ngay. Nếu làm giao diện HTML dạng form, `303` thường hợp với luồng PRG. Lựa chọn phụ thuộc hành vi mong muốn của client.

## 6. `307 Temporary Redirect`: tạm thời nhưng phải giữ method và body

`307` được dùng khi server muốn chuyển hướng **tạm thời** và yêu cầu user agent **không thay đổi HTTP method** khi tự theo redirect. Với `POST` hay `PUT`, client cần gửi lại **cùng phương thức và nội dung request** đến URI đích nếu quyết định theo redirect.

### Ví dụ: Chuyển tạm endpoint upload

Client gửi:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/json

{"filename":"notes.txt","content":"hello"}
```

Server tạm điều hướng đến handler khác:

```http
HTTP/1.1 307 Temporary Redirect
Location: /api/uploads/temporary-node
Content-Length: 0

```

Client tự theo `307` phải giữ nguyên method và body:

```http
POST /api/uploads/temporary-node HTTP/1.1
Host: files.example.test
Content-Type: application/json

{"filename":"notes.txt","content":"hello"}
```

Server đích có thể trả:

```http
HTTP/1.1 201 Created
Location: /api/uploads/950
Content-Type: application/json

{"id":950}
```

`307` không có nghĩa upload **đã thành công**; kết quả thật nằm ở response cuối. Bản thân `307` cũng không yêu cầu server phải dùng cùng hostname; ví dụ chọn cùng origin để dễ quan sát chính sách xác thực.

### Nếu request body không thể phát lại?

Một số HTTP client gửi body như **stream chỉ đọc một lần**. Dù `307` quy định phải giữ nguyên method khi tự đi theo, client có thể **không có khả năng phát lại body**. Khi đó thư viện có thể từ chối redirect, ném lỗi, hoặc yêu cầu ứng dụng cung cấp lại stream. Không được hiểu `307` là bảo đảm mọi thư viện đều phát lại được một upload lớn.

Với thao tác tài chính hoặc ghi dữ liệu, việc **phát lại `POST`** vẫn có thể có tác dụng phụ. Server nên thiết kế xử lý tại URL ban đầu và đích sao cho không tạo trùng ngoài ý muốn; client cần cân nhắc idempotency và chính sách retry, nhất là nếu mất kết nối giữa các lượt request.

## 7. `308 Permanent Redirect`: vĩnh viễn và giữ nguyên method

`308` là cách thể hiện **chuyển hướng lâu dài** mà vẫn yêu cầu user agent **giữ nguyên method** khi tự đi theo. Nó hữu ích khi đổi URL của API có `POST`, `PUT` hoặc `DELETE` mà ứng dụng phải bảo toàn ngữ nghĩa request.

### Ví dụ: Di chuyển URL cập nhật cài đặt

```http
PUT /api/v1/accounts/7/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "settings-v4"

{"locale":"vi","emails":false}
```

```http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/accounts/7/settings
Content-Length: 0

```

Nếu client theo redirect, request đến đích phải vẫn là `PUT` với body ban đầu, không biến thành `GET`:

```http
PUT /api/v2/accounts/7/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "settings-v4"

{"locale":"vi","emails":false}
```

Server đích có thể trả `204 No Content` nếu cập nhật thành công và không cần body. Việc giữ các request headers như `If-Match` còn chịu các quy tắc an toàn khi chuyển origin; minh họa này dùng **cùng origin**.

### Rủi ro của chuyển hướng vĩnh viễn

`301` và `308` có thể được **cache theo cơ chế heuristic** của HTTP nếu các điều kiện cache phù hợp. Một số client còn ghi nhớ vị trí mới theo chính sách riêng. Do đó, chuyển URL trở lại sau khi đã công bố redirect vĩnh viễn có thể khó kiểm soát. Chỉ dùng `308` nếu URI đích thật sự là địa chỉ ổn định, và cân nhắc khả năng client cũ không hỗ trợ hoặc không tự theo redirect.

Không nên dùng `308` chỉ vì “mạnh hơn `307`”. Nó đưa ra một tuyên bố khác về **thời hạn của chuyển hướng**, có hệ quả với cache và cách client lưu địa chỉ mới.

## 8. Cùng một `POST`, năm mã dẫn đến điều gì?

Giả sử client gửi:

```http
POST /api/v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"book-12","quantity":1}
```

Server trả `Location: /api/v2/orders`. Khi user agent quyết định đi theo, hành vi cần xét như sau:

| Mã trả về | Hành vi của client khi theo redirect | Body của `POST` ban đầu | Có phù hợp để **di chuyển endpoint tạo đơn** mà giữ request? |
|---|---|---|---|
| `301` | Có thể biến `POST` thành `GET` | Có thể bị bỏ | **Không an toàn để giả định** |
| `302` | Có thể biến `POST` thành `GET` | Có thể bị bỏ | **Không an toàn để giả định** |
| `303` | Thực hiện request truy xuất, thường `GET` | Không chuyển body `POST` sang `GET` | **Không**, dùng để xem kết quả |
| `307` | Phải giữ `POST` | Phát lại khi tự theo | **Có**, nếu thay đổi **tạm thời** |
| `308` | Phải giữ `POST` | Phát lại khi tự theo | **Có**, nếu thay đổi **lâu dài** |

```mermaid
flowchart TD
    A["POST /api/v1/orders + JSON body"] --> B{"Server trả mã nào?"}
    B -->|"301 / 302"| C["Client có thể đổi thành GET"]
    B -->|"303"| D["Client lấy tài nguyên kết quả bằng GET"]
    B -->|"307"| E["Tạm thời: giữ POST + body"]
    B -->|"308"| F["Lâu dài: giữ POST + body"]
    C --> G["Phản hồi của URL đích"]
    D --> G
    E --> G
    F --> G
```

Sơ đồ giả định client **quyết định theo redirect** và sử dụng phương thức thông dụng cho `303`. Nó không mô tả tất cả chính sách riêng của browser, thư viện hay proxy.

### Điều gì không được suy ra từ redirect?

- **Không suy ra request ở URL đích chắc chắn thành công.** Đích có thể trả `401`, `404`, `405`, `409`, `500` hoặc một redirect khác.
- **Không suy ra request đầu đã được thực hiện nghiệp vụ.** Với endpoint ghi dữ liệu, cần xác định server cũ đã xử lý gì trước khi yêu cầu client phát lại.
- **Không suy ra một `POST` bị mất response có thể retry an toàn.** Redirect và retry đều có thể làm phát sinh request khác; nghiệp vụ có tác dụng phụ nên có cơ chế chống trùng.

## 9. Redirect, cache và trạng thái URL

Hai yếu tố phải đọc độc lập là **ý định chuyển hướng** và **quyền lưu response trong cache**.

| Mã | Ý định của redirect | Khả năng cache điển hình |
|---|---|---|
| `301` | Lâu dài | Có thể cache theo heuristic freshness nếu các điều kiện cho phép; `Cache-Control`/`Expires` có thể điều chỉnh |
| `302` | Tạm thời | Không mặc định có heuristic freshness; có thể cache khi chính sách freshness tường minh cho phép |
| `303` | Xem tài nguyên khác | Có thể cache nếu có thông tin freshness tường minh phù hợp |
| `307` | Tạm thời, giữ method | Không mặc định có heuristic freshness; có thể cache khi có thông tin freshness tường minh phù hợp |
| `308` | Lâu dài, giữ method | Có thể cache theo heuristic freshness nếu các điều kiện cho phép |

**Không phải mọi redirect vĩnh viễn đều tồn tại mãi trong cache**, và không phải mọi redirect tạm thời đều không bao giờ được lưu. Method của request, các cache directives, auth, chính sách cache chia sẻ/cá nhân và cách ứng dụng sử dụng redirect đều ảnh hưởng đến kết quả thực tế.

### Ví dụ: Di chuyển tạm thời, tránh lưu redirect

```http
HTTP/1.1 307 Temporary Redirect
Location: /api/processing-node-b
Cache-Control: no-store
Content-Length: 0

```

`Cache-Control: no-store` đề nghị các cache không lưu response; hữu ích khi đích chuyển đổi thường xuyên. Ngược lại, với chuyển hướng lâu dài và có kế hoạch, server có thể công bố freshness rõ ràng để kiểm soát độ trễ cập nhật.

### `304 Not Modified` có giống các mã redirect không?

Không. `304` cũng thuộc nhóm **3xx**, nhưng nó dùng trong **kiểm tra lại cache** cho request có điều kiện: client có thể dùng representation đã lưu, **không có `Location` dẫn sang URL khác** như các redirect đang bàn. Khi phân tích một response `3xx`, phải xem **mã cụ thể**, không đơn giản kết luận “3xx = đổi URL”.

## 10. An toàn khi theo `Location`

Một client làm việc với redirect có thể được hướng từ **origin A sang origin B**. Điều này ảnh hưởng đến xác thực, cookies, bảo vệ dữ liệu và nguy cơ chuyển request sang địa chỉ ngoài dự kiến.

### Xác thực và cookie khi đổi origin

Không giả định `Authorization` hoặc mọi custom header sẽ được gửi tiếp nguyên vẹn qua redirect liên origin. **HTTP client và trình duyệt có chính sách bảo vệ credential riêng**; ví dụ trình duyệt có quy tắc hạn chế gửi thông tin xác thực khi chuyển origin. Cookies được gửi theo phạm vi domain/path, `Secure`, `SameSite`, chính sách trình duyệt và ngữ cảnh request.

Đặc biệt với `307` và `308`, nếu URI đích là một origin khác, việc giữ **method/body** có thể khiến dữ liệu nhạy cảm trong body được gửi đến nơi mới. Vì vậy ứng dụng cần kiểm soát những đích được phép, không mặc định mọi `Location` do bên ngoài trả về đều đáng tin.

### Những rủi ro cần xử lý

1. **Open redirect trên server:** Không nhận tham số `next` bất kỳ rồi phản hồi `Location` đến URI không được kiểm soát; cần validate origin, scheme và đường dẫn theo chính sách ứng dụng.
2. **SSRF trong HTTP client phía server:** Một client tự theo redirect có thể bị hướng đến địa chỉ nội bộ, loopback hoặc dịch vụ metadata. Cần áp dụng chính sách địa chỉ cho **mỗi lần chuyển hướng**, không chỉ URL ban đầu.
3. **Lộ dữ liệu khi lặp body:** Với `307`/`308`, phải kiểm tra trước khi cho phép gửi lại các body chứa token, thông tin cá nhân hoặc thao tác có tác dụng phụ.
4. **Vòng lặp redirect:** URL A → B → A, hoặc chuỗi quá dài. Cần giới hạn số lần theo redirect.
5. **Đổi từ HTTPS sang HTTP:** Cần hạn chế chuyển xuống kết nối không mã hóa, nhất là khi gửi credential hoặc dữ liệu nhạy cảm.

Những kiểm soát này thuộc **chính sách triển khai client/server**; bản thân một mã `3xx` không chứng minh URI đích an toàn.

## 11. Theo dõi redirect bằng `curl`

Các URL `example.test` bên dưới chỉ để minh họa; cần thay bằng endpoint thực tế. Mặc định, `curl` thường **không tự theo redirect**, trừ khi bật `-L`/`--location`.

```bash
# Quan sát riêng response redirect ban đầu.
curl -i https://docs.example.test/manuals/http-old

# Theo redirect, giới hạn tối đa 5 bước, in chi tiết request/response.
curl -v -L --max-redirs 5 \
  https://docs.example.test/manuals/http-old

# Thử POST và quan sát method qua từng bước (chỉ dùng endpoint thử nghiệm).
curl -v -L --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data '{"sku":"book-12","quantity":1}' \
  https://api.example.test/api/v1/orders

# Quan sát headers của response cuối.
curl -sS -L -D - -o /dev/null \
  https://docs.example.test/manuals/http-old
```

**Chú ý:** `curl -I` gửi **`HEAD`**, không phải `GET`; nếu muốn kiểm tra việc `POST` có bị đổi thành `GET` hay không, **không dùng `-I`**. Tương tự, khi thử redirect của `POST` với `curl`, tránh ép `-X POST` chỉ để “bảo toàn method”: việc ép method có thể khiến cách thử không đại diện cho lựa chọn tự động bình thường của client. `curl` có các tùy chọn thay đổi hành vi redirect `POST`; chỉ bật khi hiểu rõ chính sách muốn kiểm thử.

Với request có body hoặc thông tin xác thực, hãy dùng endpoint thử nghiệm an toàn và quan sát **từng request sau redirect**, gồm URL đích, method, body và response cuối. `curl -v` hiển thị chi tiết header; một số thông tin có thể nhạy cảm nên cần tránh đưa log nguyên trạng lên nơi công khai.

## 12. Xử lý redirect trong JavaScript và Java

### Trình duyệt với `fetch()`

`fetch()` mặc định dùng `redirect: 'follow'`, nên nhiều khi code chỉ thấy **response cuối**:

```js
const response = await fetch('/docs/v1/introduction');

console.log(response.status);     // Ví dụ: 200 sau khi đã theo 301.
console.log(response.url);        // URL cuối cùng.
console.log(response.redirected); // true nếu đã có redirect.
```

**Không dùng `response.status === 301` để dựa vào redirect nếu client tự theo**, vì khi promise hoàn tất có thể chỉ còn `200` của đích. Với browser Fetch, `redirect: 'manual'` không có nghĩa script luôn đọc được mã `3xx` và header `Location`; browser có thể cung cấp **opaque redirect filtered response** (ví dụ `type: "opaqueredirect"`), không tiết lộ chi tiết redirect cho JavaScript.

Nếu muốn ngăn tự theo redirect trong browser:

```js
const response = await fetch('/api/report', {
  redirect: 'error'
});

// Khi có redirect, fetch có thể reject thay vì tự gửi request tiếp.
console.log(response.status);
```

Hành vi này phù hợp khi ứng dụng **không muốn theo redirect**. Đối với API cần kiểm soát đích trước khi truy cập, nên thiết kế lại hợp đồng server/client hoặc dùng môi trường HTTP client có khả năng **nhận response 3xx, kiểm tra URI rồi mới gửi request tiếp**; không coi `response.redirected` là rào chắn bảo mật vì lúc đọc thuộc tính này redirect đã diễn ra.

### Java `HttpClient`: đọc redirect trước khi quyết định theo

Trong Java 11+, có thể cấu hình `HttpClient` **không tự theo redirect** để ứng dụng nhìn thấy `301`/`302`/`303`/`307`/`308` và kiểm tra `Location`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class RedirectInspection {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.test/manuals/http-old"))
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        String location = response.headers()
            .firstValue("Location")
            .orElse("");

        System.out.println("HTTP status: " + status);
        System.out.println("Location: " + location);

        if (status >= 300 && status < 400 && !location.isEmpty()) {
            URI target = request.uri().resolve(location);
            System.out.println("Resolved URI: " + target);
            // Chỉ tạo request mới sau khi kiểm tra scheme/host và chính sách bảo mật.
        }
    }
}
```

Mẫu trên **chỉ quan sát**, cố ý chưa phát request tiếp: nếu tự xử lý redirect cần thêm giới hạn số lần, kiểm tra URI đích, chính sách chuyển credential, bảo toàn/chuyển method và body theo **đúng mã trạng thái**. Java `HttpClient` còn có các chính sách như `Redirect.NORMAL` và `Redirect.ALWAYS`; cấu hình có thể khác giữa các thư viện và phải kiểm tra trên client thực tế, nhất là với upload hoặc `POST`.

### Một response cuối không kể hết lịch sử

Ở tầng ứng dụng, chương trình có thể chỉ log `HTTP 200` sau redirect, trong khi reverse proxy/browser Network ghi nhận chuỗi `301 → 302 → 200`. Khi điều tra tốc độ hoặc lỗi xác thực, cần kiểm tra **toàn bộ redirect chain**, không chỉ status cuối cùng.

## 13. Các nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu chính xác |
|---|---|
| “Các mã `301`, `302`, `303`, `307` và `308` đều chuyển hướng giống nhau.” | Khác nhau về **lâu dài/tạm thời** và **method/body khi theo**. |
| “`301` hoặc `302` luôn giữ nguyên `POST`.” | User agent **có thể đổi `POST` thành `GET`**. |
| “`303` chỉ đơn giản là một tên khác của `302`.” | `303` chủ ý hướng đến **request truy xuất kết quả**, thường `GET`. |
| “`307` và `308` có nghĩa server đã xử lý xong tác vụ.” | Chúng chỉ hướng client gửi **request mới**, chưa phải kết quả cuối. |
| “`307`/`308` bắt buộc mọi client phải theo redirect.” | Client có thể không theo; nếu tự theo thì **không được đổi method**. |
| “`301` và `308` có thể dùng cho mọi chuyển hướng tạm.” | Chúng biểu thị **lâu dài** và có tác động tới cache/cách client ghi nhớ URL. |
| “Có header `Location` thì browser sẽ luôn chuyển hướng.” | Client có thể không theo do cấu hình, bảo mật, lỗi URI hoặc chính sách triển khai. |
| “`Location` trong `201` cũng giống `Location` trong `303`.” | `201` chỉ **tài nguyên mới tạo**; `303` chỉ **nơi xem kết quả**. |
| “Đã redirect `POST` là chắc chắn không tạo đơn trùng.” | Trường hợp mất response/retry vẫn cần **idempotency** theo nghiệp vụ. |
| “Mọi response `3xx` đều yêu cầu đi tới một URL mới.” | `304 Not Modified` là **xác thực cache**, không phải chuyển URL. |
| “Gửi `-L` trong curl luôn giữ nguyên body như ban đầu.” | Phụ thuộc mã redirect và cách client xử lý `POST`; cần xem log thực tế. |

## 14. Tình huống thực hành

**Tình huống 1 — Di chuyển đường dẫn tài liệu.** Trang `GET /guide-v1` đã chuyển lâu dài sang `/guide`, và server muốn client ghi nhận URL mới. Nên dùng mã nào?

**Đáp án:** `301 Moved Permanently` thường phù hợp với request truy xuất trang. Nếu có yêu cầu bảo toàn method cho nhiều loại request, cần cân nhắc `308`.

**Tình huống 2 — Di chuyển API `POST` trong 24 giờ.** Endpoint tạo đơn hàng tạm chuyển sang một path khác và client **phải tiếp tục `POST` cùng body**. Chọn `302` hay `307`?

**Đáp án:** `307 Temporary Redirect`. `302` cho phép user agent đổi `POST` thành `GET`, không đáp ứng yêu cầu giữ method.

**Tình huống 3 — Đổi endpoint `PUT` lâu dài.** URL cập nhật hồ sơ thay đổi vĩnh viễn, method và body không được sửa. Chọn `301` hay `308`?

**Đáp án:** `308 Permanent Redirect` phù hợp hơn vì biểu thị chuyển hướng lâu dài **và bảo toàn method** khi tự theo.

**Tình huống 4 — Xử lý form HTML.** Người dùng gửi `POST /checkout`, server ghi đơn hàng xong và muốn mở trang xác nhận để refresh không gửi lại form. Chọn `303` hay `307`?

**Đáp án:** `303 See Other` và `Location` trỏ tới trang xác nhận; client dùng `GET` để xem kết quả. `307` sẽ cố bảo toàn `POST`, trái với ý đồ PRG.

**Tình huống 5 — Tạm chuyển trang đích.** Một landing page tạm trỏ đến `/promo` bằng `302`. Có nên coi `/promo` là URL lâu dài để thay toàn bộ link trong ứng dụng?

**Đáp án:** Không chỉ dựa vào `302`. Nó mang nghĩa **tạm thời**, nên URL gốc có thể tiếp tục được dùng về sau.

**Tình huống 6 — Thấy `200` cuối khi dùng `fetch`.** Network ghi `301 → 200` nhưng `response.status` in ra `200`. Có mâu thuẫn không?

**Đáp án:** Không. `fetch` đã tự theo redirect nên ứng dụng thấy response cuối. Dùng Network hoặc trace để xem từng bước.

**Tình huống 7 — Chuyển redirect sang host lạ.** Server trả `307` với `Location` trỏ tới host ngoài danh sách được phép trong khi body là thông tin thanh toán. Client nên làm gì?

**Đáp án:** Không tự phát lại body đến host đó. Áp dụng chính sách kiểm tra đích và quyền gửi dữ liệu trước khi tạo request mới.

**Tình huống 8 — `POST` có body stream chỉ đọc một lần.** Server trả `308`. Mọi client có nhất thiết phát lại được stream không?

**Đáp án:** Không. `308` yêu cầu **không đổi method khi tự theo**, nhưng client có thể không phát lại được body và phải dừng/báo lỗi hoặc yêu cầu cung cấp lại dữ liệu.

## 15. Checklist đọc và thiết kế redirect

Khi gặp một trong năm mã, đi theo thứ tự:

1. **Xem request gốc:** URL nào, method gì, body có không, có thao tác ghi dữ liệu hoặc credential không?
2. **Xác định mã chính xác:** `301`/`308` lâu dài; `302`/`307` tạm thời; `303` dùng để xem kết quả qua request truy xuất.
3. **Đọc `Location`:** Phân giải URI tương đối, kiểm tra scheme/host/origin, tránh vòng lặp và chuyển hướng đến đích không đáng tin.
4. **Chọn method/body khi theo:** `307`/`308` giữ nguyên; `301`/`302` có thể đổi `POST` thành `GET`; `303` hướng tới retrieval.
5. **Xét cache:** Đọc `Cache-Control`, `Expires` và chính sách lưu redirect, đặc biệt với URL chuyển hướng lâu dài.
6. **Quan sát response cuối:** Redirect là bước trung gian; kết quả thực tế của request mới mới cho biết đã lấy được tài nguyên hay thao tác có thành công.
7. **Xử lý lỗi mạng và retry:** Khi không nhận được response, không tự suy ra request chưa xử lý; cân nhắc idempotency và chính sách kiểm soát tác dụng phụ.

Nắm được khác biệt giữa **`301`, `302`, `303`, `307` và `308`** giúp chọn đúng redirect cho trang web lẫn API, tránh thay đổi ngoài ý muốn của HTTP method và request body, đồng thời giữ hành vi client–server nhất quán qua cache, kết nối và các phiên bản giao thức.

### Tài liệu tham khảo

- [RFC 9110 — `301 Moved Permanently](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.2) và [`302 Found](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.3): chuyển hướng lâu dài/tạm thời và khả năng đổi `POST` thành `GET`.
- [RFC 9110 — `303 See Other](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.4): request truy xuất tài nguyên kết quả, phù hợp với Post/Redirect/Get.
- [RFC 9110 — `307 Temporary Redirect](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.8) và [`308 Permanent Redirect](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.9): bảo toàn HTTP method khi tự theo redirect.
- [RFC 9110 — `Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2): cú pháp và ý nghĩa header `Location` theo mã trạng thái.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): điều kiện cache, freshness và sử dụng lại redirect.
- [MDN — Redirections in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): các tình huống thường gặp và đặc điểm của redirect trên trình duyệt.
