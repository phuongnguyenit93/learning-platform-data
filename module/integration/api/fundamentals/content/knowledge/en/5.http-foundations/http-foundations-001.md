# Cấu trúc URI và vai trò của scheme, authority, path, query và fragment

## 1. Vì sao người thiết kế API cần hiểu URI?

Trong tích hợp hệ thống, một bên cần chỉ ra **tài nguyên hoặc đích giao tiếp** mà bên kia sẽ truy cập. URI (*Uniform Resource Identifier*, định danh tài nguyên thống nhất) cung cấp cách biểu diễn định danh đó theo cú pháp nhất quán. Với API HTTP, URI xuất hiện trong tài liệu endpoint, liên kết giữa tài nguyên, yêu cầu từ client, cơ chế định tuyến, bộ nhớ đệm, chữ ký yêu cầu và nhật ký truy cập.

Hãy xét địa chỉ minh họa:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?fields=id%2Ctotal&expand=items#payment
└─┬─┘   └──────────┬─────────┘└──────────┬───────────┘└─────────┬──────────────┘└──┬───┘
scheme           authority             path                  query                 fragment
```

| Thành phần | Giá trị trong ví dụ | Trả lời câu hỏi gì? |
| --- | --- | --- |
| **Scheme** | `https` | Sử dụng cơ chế truy cập nào? |
| **Authority** | `api.shop.example:8443` | Đích mạng nào tiếp nhận yêu cầu? |
| **Path** | `/v1/orders/ORD-1042` | Định danh tài nguyên/đường dẫn nào trên đích đó? |
| **Query** | `fields=id%2Ctotal&expand=items` | Client truyền thêm tham số nào? |
| **Fragment** | `payment` | Client tham chiếu phần nào của biểu diễn? |

`api.shop.example` và `ORD-1042` chỉ là dữ liệu minh họa. Trong một ứng dụng thực tế, **client gửi path và query đến API**, còn fragment được xử lý ở phía client và **không nằm trong HTTP request target**.

## 2. Cú pháp tổng quát: không phải URI nào cũng trông như URL web

Theo RFC 3986, dạng khái quát của một URI là:

```abnf
URI = scheme ":" hier-part [ "?" query ] [ "#" fragment ]
```

Với URI HTTP(S) thường gặp, ta có thể đọc thành:

```text
scheme://[userinfo@]host[:port]/path?query#fragment
```

Các dấu `:`, `//`, `/`, `?`, `#`, `@` ở vị trí phù hợp đóng vai trò **phân cách cú pháp**. Ví dụ trên giúp đọc URI HTTP(S), nhưng không phải khuôn bắt buộc cho mọi URI. `mailto:help@example.org` hay `urn:isbn:9780131103627` là các URI không có cụm `//host` như HTTP(S).

Phân biệt hai khái niệm thường được dùng chung trong tài liệu kỹ thuật:

- **URI**: chuỗi định danh tài nguyên theo cú pháp chung.
- **URL** (*Uniform Resource Locator*): cách gọi thông dụng cho URI cho biết cách hoặc nơi truy cập tài nguyên, chẳng hạn `https://api.example.org/v1/orders`.

Trong thiết kế API HTTP, nói “URL endpoint” thường phù hợp về giao tiếp, còn hiểu các **thành phần URI** giúp phân tích chính xác hơn. Một chuỗi như `/v1/orders?limit=10` là **URI reference tương đối**; nó cần URI cơ sở để xác định đầy đủ scheme và authority.

## 3. Scheme: xác định cách diễn giải và truy cập

Scheme là phần đứng trước dấu `:` đầu tiên. Nó quyết định quy tắc diễn giải phần còn lại của URI và thường liên quan đến phương thức truy cập.

| Ví dụ | Ý nghĩa khi tích hợp |
| --- | --- |
| `http://api.example.org/orders` | HTTP; không tự cung cấp bảo vệ TLS. |
| `https://api.example.org/orders` | HTTP qua kết nối bảo mật TLS; thường là lựa chọn chuẩn cho API qua mạng. |
| `mailto:support@example.org` | URI có scheme `mailto`, không phải endpoint HTTP. |

Với HTTP(S), cổng mặc định thường là **80** cho `http` và **443** cho `https`; có thể chỉ định cổng khác bằng `:port`. `https://api.example.org:8443/...` vẫn dùng HTTPS nhưng đến cổng 8443.

Điểm cần nhớ: `https` không mô tả endpoint trả JSON, dùng GET hay POST, hoặc yêu cầu xác thực bằng phương thức nào. Những điều đó thuộc **hợp đồng API** và HTTP request. Đồng thời, sử dụng HTTPS không thay thế kiểm soát phân quyền hoặc xác thực ứng dụng.

## 4. Authority: xác định đích giao tiếp

Với dạng URI có `//`, authority là phần nằm sau `//` và trước `/`, `?` hoặc `#` tiếp theo. Dạng tổng quát:

```text
[userinfo@]host[:port]
```

Trong các API HTTP(S), thường dùng **host** và có thể có **port**:

| Ví dụ authority | Host | Port |
| --- | --- | --- |
| `api.example.org` | `api.example.org` | Mặc định theo scheme |
| `api.example.org:8443` | `api.example.org` | `8443` |
| `[2001:db8::10]:8080` | `2001:db8::10` (IPv6) | `8080` |

Dấu ngoặc vuông bao IPv6 nhằm phân biệt dấu `:` trong địa chỉ IPv6 với dấu `:` trước port. Host có thể là tên miền, địa chỉ IP, hoặc dạng tên được biểu diễn theo các quy tắc URI/URL tương ứng. Host của HTTP thường không phân biệt chữ hoa chữ thường; **path không được tự động xem là không phân biệt hoa thường**.

`userinfo@` tồn tại trong cú pháp URI tổng quát, nhưng **không nên nhúng tên đăng nhập, mật khẩu hoặc token vào URL HTTP(S)**. Ngoài rủi ro lộ bí mật, cách viết này còn dễ gây nhầm lẫn về host thực:

```text
https://trusted.example@evil.example/v1/orders
        └─ userinfo ─┘└─ host ──┘
```

Ở đây host là `evil.example`, không phải `trusted.example`. Khi API nhận URL từ bên ngoài (ví dụ URL callback hay URL cần tải dữ liệu), phải phân tích URL bằng thư viện chuẩn rồi kiểm tra scheme, host, port và chính sách đích đến, thay vì dò chuỗi bằng `contains` hoặc `startsWith`.

**Thiết kế API:** authority thường xác định môi trường và dịch vụ (`api.example.org`, `sandbox-api.example.org`); không nên khiến client phải tự ghép host từ dữ liệu thiếu kiểm soát.

## 5. Path: định danh tài nguyên và cấu trúc phân cấp

Path biểu diễn vị trí theo quy ước của dịch vụ. Ví dụ:

```text
/v1/orders                 # tập đơn hàng
/v1/orders/ORD-1042        # một đơn hàng
/v1/orders/ORD-1042/items  # các dòng hàng của đơn hàng
```

Trong API REST hoặc API hướng tài nguyên, path thường dùng **danh từ số nhiều** cho collection và mã định danh cho phần tử. Tuy nhiên RFC về URI không quy định `/orders` phải là collection hay `/orders/42` phải là một bản ghi: đó là lựa chọn của hợp đồng API.

Một vài chi tiết có thể ảnh hưởng đến hoạt động thực tế:

- `/v1/orders` và `/v1/orders/` là hai path khác nhau về mặt cú pháp; máy chủ có thể xử lý giống nhau, chuyển hướng, hoặc định tuyến khác nhau.
- `/Orders/42` và `/orders/42` không được mặc định là tương đương. Thiết kế một quy ước thống nhất để tránh lỗi ở client, proxy và cache.
- Một path segment có dữ liệu động (mã đơn, tên tệp, ID bên ngoài) cần được **mã hóa như một segment**. Nếu ID chứa dấu `/`, việc ghép thẳng ID vào path có thể tạo thêm cấp đường dẫn ngoài ý muốn.
- `.` và `..` có ý nghĩa khi chuẩn hóa đường dẫn phân cấp. Gateway, ứng dụng và proxy cần thống nhất cách xử lý để tránh định tuyến sai hoặc vượt thư mục.

**Path không xác định HTTP method.** Cùng URI `/v1/orders/ORD-1042` có thể nhận `GET` để đọc, `PATCH` để cập nhật, `DELETE` để xóa nếu hợp đồng API hỗ trợ và phân quyền cho phép.

## 6. Query: tham số bổ sung cho yêu cầu

Query bắt đầu sau dấu `?` đầu tiên trong URI và kết thúc trước `#` (nếu có). Với API HTTP, thường dùng nó để **lọc, phân trang, sắp xếp, chọn trường hoặc mở rộng dữ liệu liên quan**.

```http
GET /v1/orders?status=paid&limit=20&sort=-createdAt HTTP/1.1
Host: api.shop.example
```

Ứng dụng thường diễn giải query thành các cặp `key=value` phân tách bởi `&`, nhưng **RFC 3986 không bắt buộc query phải có cấu trúc key–value**. Dịch vụ và client phải thống nhất cách phân tích và ý nghĩa tham số.

| Query | Cách hiểu *nếu hợp đồng API quy định* |
| --- | --- |
| `status=paid` | Lọc đơn hàng đã thanh toán. |
| `limit=20&offset=40` | Phân trang với kích thước 20 và vị trí bắt đầu 40. |
| `sort=-createdAt` | Sắp xếp giảm dần theo thời điểm tạo. |
| `fields=id%2Ctotal` | Chỉ chọn trường `id,total` (`%2C` là dấu phẩy được mã hóa). |
| `tag=urgent&tag=international` | Hai giá trị cho cùng khóa; cách xử lý phụ thuộc hợp đồng. |

Không được tự giả định `?tag=a&tag=b` tương đương `?tag=b&tag=a`, hoặc khóa lặp sẽ lấy giá trị đầu tiên/cuối cùng. Tương tự, thứ tự tham số đôi khi không ảnh hưởng kết quả nghiệp vụ nhưng có thể ảnh hưởng **cache key, chữ ký yêu cầu hoặc cách máy chủ diễn giải**. Hãy quy định rõ khi thiết kế API.

Đặc biệt, **đừng đặt mật khẩu, access token, khóa API nhạy cảm hoặc dữ liệu cá nhân nhạy cảm trong query**. URL có thể xuất hiện ở lịch sử trình duyệt, nhật ký máy chủ, proxy, công cụ giám sát và một số ngữ cảnh chuyển tiếp. Token truy cập thông thường nên được truyền qua cơ chế xác thực thích hợp, ví dụ header `Authorization` qua HTTPS.

## 7. Fragment: tham chiếu nội bộ của client

Fragment bắt đầu sau `#` và là phần còn lại của URI. Nó giúp client định vị một vùng của tài liệu hoặc trạng thái giao diện, ví dụ:

```text
https://docs.example.org/api/orders#authentication
https://app.example.org/orders/ORD-1042#timeline
```

Với trình duyệt, `#authentication` có thể chỉ phần nội dung có ID tương ứng; ứng dụng một trang có thể dùng fragment làm trạng thái điều hướng. **Fragment không được truyền trong request target của HTTP**. Vì vậy:

```text
https://api.shop.example/v1/orders?status=paid#page-2
```

máy chủ nhận path `/v1/orders` và query `status=paid`, **không nhận `page-2` qua URI request target**. Nếu muốn phân trang ở API, hãy thiết kế tham số do máy chủ xử lý, chẳng hạn `?page=2` hoặc một cursor theo hợp đồng API. Đừng dùng `#page=2` làm bộ lọc phía máy chủ.

## 8. Percent-encoding: giữ dữ liệu không bị hiểu thành dấu phân cách

Trong URI, một số ký tự có vai trò cú pháp. Khi một ký tự cần xuất hiện **như dữ liệu** và có thể gây nhập nhằng, ta dùng *percent-encoding*: `%` theo sau là hai chữ số thập lục phân biểu diễn **một byte**. Với văn bản Unicode, thường chuyển thành bytes UTF-8 rồi mã hóa những byte cần thiết.

| Dữ liệu | Giá trị mã hóa | Lưu ý |
| --- | --- | --- |
| Khoảng trắng | `%20` | Trong biểu mẫu `application/x-www-form-urlencoded`, khoảng trắng thường được biểu diễn bằng `+`. |
| Dấu `&` nằm trong giá trị query | `%26` | Tránh bị tách thành tham số mới. |
| Dấu `#` nằm trong giá trị query | `%23` | Tránh bắt đầu fragment. |
| Dấu `/` nằm trong một path segment | `%2F` | Máy chủ/proxy có thể có chính sách riêng về encoded slash. |
| Chữ `đ` | `%C4%91` | Hai byte UTF-8 của ký tự Unicode. |

Ví dụ, muốn tìm chuỗi `R&D #1`, một cách biểu diễn an toàn là:

```text
https://api.shop.example/v1/search?q=R%26D%20%231
```

Nếu viết `?q=R&D #1` trực tiếp, `&` có thể bị hiểu là dấu ngăn tham số, `#` bắt đầu fragment và khoảng trắng không phù hợp trong URI chuẩn.

**Không mã hóa toàn bộ URL như một giá trị duy nhất** khi ý định là giữ scheme, authority và dấu phân cách. Hãy mã hóa từng thành phần cần chứa dữ liệu; khi lập trình, dùng thư viện tạo URL và query thay vì nối chuỗi thủ công:

```javascript
const url = new URL("https://api.shop.example/v1/search");
url.searchParams.set("q", "R&D #1");
url.searchParams.set("limit", "20");

console.log(url.toString());
// https://api.shop.example/v1/search?q=R%26D+%231&limit=20
```

Kết quả dùng `+` cho khoảng trắng vì `URLSearchParams` tuần tự hóa query theo quy tắc form URL-encoded. Ở lớp ứng dụng dùng quy tắc tương ứng, `+` được giải mã thành khoảng trắng; nếu một hệ thống diễn giải query theo quy tắc khác, **`+` có thể mang nghĩa dấu cộng thực**. Ví dụ để truyền giá trị `C++` qua `URLSearchParams`, kết quả sẽ có dạng `C%2B%2B`.

Một lỗi dễ gặp là **mã hóa hoặc giải mã hai lần**: `%2F` bị biến thành `%252F`, hoặc một proxy và backend diễn giải khác nhau sau nhiều lần giải mã. Hợp đồng và gateway cần thống nhất việc decode, normalize và ký xác thực URL. Chỉ giải mã ở đúng lớp và đúng số lần cần thiết.

## 9. URI xuất hiện thế nào trong thông điệp HTTP?

Người dùng thường thấy URL đầy đủ trong trình duyệt hoặc SDK:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?expand=items#summary
```

Với kết nối trực tiếp đến origin server qua HTTP/1.1, request thường dùng **origin-form**: request target chứa path và query, còn authority được gửi qua `Host`:

```http
GET /v1/orders/ORD-1042?expand=items HTTP/1.1
Host: api.shop.example:8443
Accept: application/json
Authorization: Bearer <access-token>

```

Trong ví dụ này:

- `https` được xác định bởi URL đích và kết nối mà client thiết lập.
- `api.shop.example:8443` xuất hiện trong trường `Host`.
- `/v1/orders/ORD-1042?expand=items` là request target ở dạng thường dùng cho origin server.
- `#summary` **không có trong yêu cầu HTTP**.

Một số trường hợp HTTP/1.1 khác, chẳng hạn proxy, dùng dạng request target khác; không nên khẳng định mọi request line HTTP/1.1 đều chỉ có path và query. Với HTTP/2 và HTTP/3, thông tin tương ứng thường được biểu diễn bởi các pseudo-header `:scheme`, `:authority` và `:path` (có ngoại lệ theo phương thức và kiểu yêu cầu). Ví dụ về ý nghĩa:

```text
:method    GET
:scheme    https
:authority api.shop.example:8443
:path      /v1/orders/ORD-1042?expand=items
```

Một endpoint HTTP vì thế không chỉ là chuỗi URL: **method + URI + headers + body (nếu có)** cùng quy tắc xử lý và cấu trúc response tạo nên hợp đồng giao tiếp. URI định vị đích và tài nguyên; method, header và body truyền thêm ngữ nghĩa của thao tác.

## 10. URI tương đối và việc giải quyết theo base URI

Client hoặc tài liệu API có thể dùng URI reference tương đối. Khi đó, kết quả phụ thuộc URI cơ sở (*base URI*):

```javascript
const base = "https://api.shop.example/v1/customers/42/profile?lang=vi";

console.log(new URL("../orders?limit=10", base).href);
// https://api.shop.example/v1/customers/orders?limit=10

console.log(new URL("/health", base).href);
// https://api.shop.example/health

console.log(new URL("#contact", base).href);
// https://api.shop.example/v1/customers/42/profile?lang=vi#contact
```

Để lý giải ví dụ đầu: `/v1/customers/42/profile` là path của tài nguyên cơ sở; `..` lùi một cấp từ thư mục chứa `profile`, rồi nối `orders`. Thay đổi base có thể thay đổi tài nguyên mà cùng một URI tương đối trỏ đến. Trong tài liệu tích hợp, cần công bố `base URL` rõ ràng; khi tạo liên kết hoặc gọi SDK nên dùng cơ chế resolve URL chuẩn.

## 11. Áp dụng vào thiết kế API tích hợp

Giả sử hệ thống bán hàng cho đối tác truy vấn danh sách đơn. Một thiết kế dễ đọc là:

```http
GET /v1/orders?status=paid&createdFrom=2026-01-01&limit=50 HTTP/1.1
Host: api.shop.example
Accept: application/json
```

Trong hợp đồng API, có thể quy định:

| Thành phần | Quy ước cần công bố |
| --- | --- |
| Scheme và authority | Base URL cho production/sandbox; yêu cầu HTTPS; cổng nếu không mặc định. |
| Path | Tên collection, định danh phần tử, quy tắc chữ hoa/chữ thường, dấu `/` cuối. |
| Query | Danh sách khóa, kiểu giá trị, mặc định, giới hạn, khóa lặp, cách mã hóa. |
| Fragment | Chỉ dùng cho tài liệu hoặc giao diện client; không dùng làm tham số backend. |
| HTTP bổ sung | Method, header xác thực, mã lỗi, phân trang, cache, timeout và phiên bản API. |

Cấu trúc URI ảnh hưởng trực tiếp đến các yêu cầu phi chức năng trong tích hợp:

1. **Bảo mật:** kiểm tra scheme/host trước khi server gọi URL bên ngoài để hạn chế SSRF, không tin path/query chưa được kiểm tra và không để bí mật trong URL.
2. **Độ tin cậy:** thống nhất encode/decode giữa client, load balancer, API gateway và backend; tránh mỗi tầng hiểu một path khác nhau.
3. **Hiệu năng và cache:** xác định tham số query nào ảnh hưởng nội dung trả về, quy định query chuẩn khi dùng cache hoặc chữ ký; không giả định mọi hoán vị query tương đương.
4. **Tương thích:** giữ quy ước path/query ổn định, ghi rõ thay đổi của `/v1` hay phiên bản mới; tham số mới không nên vô tình đổi nghĩa request cũ.

Các lỗi thường gặp và cách sửa:

| Lỗi | Vì sao sai hoặc rủi ro | Cách làm phù hợp |
| --- | --- | --- |
| `/v1/orders#status=paid` để lọc đơn | Fragment không đến backend qua HTTP request target. | `/v1/orders?status=paid` nếu API hỗ trợ. |
| Ghép trực tiếp `?q=C++` | Bộ phân tích query theo form có thể biến `+` thành khoảng trắng. | Encode giá trị, ví dụ `q=C%2B%2B`. |
| So sánh `url.startsWith("https://api.example.org")` | Có thể chấp nhận host giả như `api.example.org.evil.example`. | Parse URL, kiểm tra `.protocol`, `.hostname`, `.port` và quy tắc đích. |
| Đặt `access_token=...` trong query | URL dễ bị ghi log hoặc lưu lịch sử. | Dùng cơ chế xác thực được quy định, thông thường `Authorization` qua HTTPS. |
| Tự động gộp `/orders` và `/orders/` | Hai path có thể được máy chủ định tuyến khác nhau. | Chọn path chuẩn và định nghĩa rõ chuyển hướng/tương thích. |

## 12. Tự kiểm tra

**Bài 1.** Phân tách URI sau thành năm phần và cho biết thành phần nào không được gửi trong HTTP request target:

```text
https://gateway.example.org:9443/v2/payments/P-101?include=history&lang=vi#refunds
```

**Bài 2.** Client muốn tìm chính xác chuỗi `M&A #2026` bằng tham số `q`. Hãy tạo query không làm hỏng cấu trúc URL.

**Bài 3.** Một backend chỉ cho phép tải dữ liệu từ `https://partner.example.org`. Vì sao kiểm tra URL bắt đầu bằng chuỗi đó là không đủ?

<details>
<summary>Đáp án tham khảo</summary>

1. Scheme: `https`; authority: `gateway.example.org:9443`; path: `/v2/payments/P-101`; query: `include=history&lang=vi`; fragment: `refunds`. Fragment không đi cùng HTTP request target.
2. `?q=M%26A%20%232026` là một biểu diễn hợp lệ; `URLSearchParams` có thể tạo `?q=M%26A+%232026` theo quy tắc form URL-encoded. Server và client cần thống nhất bộ giải mã.
3. Chuỗi `https://partner.example.org.evil.example` cũng bắt đầu bằng tiền tố trên nhưng host thực là `partner.example.org.evil.example`. Cần parse và xác thực host/port/scheme cùng chính sách truy cập đích.

</details>

## 13. Tài liệu chuẩn để tra cứu

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): thành phần cú pháp, URI tương đối, percent-encoding và normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa URI `http`/`https`, tài nguyên, method và trường header.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp request line và request target.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): thuật toán URL trong trình duyệt và các API như `URL`, `URLSearchParams`.

Khi thiết kế API cho các hệ thống tích hợp, hãy luôn tự hỏi: **URI này xác định đích nào, tài nguyên nào, phần nào được server nhận, và client/server có cùng cách diễn giải từng ký tự không?** Đó là cơ sở để xây dựng hợp đồng API có thể triển khai, bảo mật và duy trì tương thích.
