# Referrer-Policy và giới hạn thông tin nguồn trang được tiết lộ

## 1. Vì sao URL của trang trước có thể xuất hiện trong HTTP request?

Khi người dùng đang xem một trang web rồi nhấp liên kết, tải ảnh, chạy script, nạp stylesheet hoặc gọi một API, trình duyệt có thể tạo thêm HTTP request. Trong request mới, trình duyệt **có thể gửi thông tin về địa chỉ của tài liệu hoặc ngữ cảnh đã khởi tạo request**, thông qua header có tên lịch sử là `Referer`.

Ví dụ người dùng mở trang:

```text
https://portal.example.test/orders/42?view=detail
```

Trang này tải một ảnh tại:

```text
https://images.cdn.test/banners/sale.png
```

Request đến CDN có thể chứa:

```http
GET /banners/sale.png HTTP/1.1
Host: images.cdn.test
Referer: https://portal.example.test/
Accept: image/avif,image/webp,image/*,*/*;q=0.8
```

CDN nhìn thấy request được khởi tạo từ **origin của portal**, nhưng không thấy đường dẫn `/orders/42` hoặc query `?view=detail`. Đây là một kết quả điển hình khi nguồn trang áp dụng chính sách `strict-origin-when-cross-origin` và cả hai địa chỉ đều dùng HTTPS.

Nếu cấu hình chính sách lỏng hơn, thông tin nguồn trong `Referer` có thể chứa **đường dẫn và query string**. Chúng đôi khi mang ID tài nguyên, từ khóa tìm kiếm, thông tin người dùng hoặc mã dùng một lần. Khi request được gửi đến bên thứ ba, phần thông tin này có thể đi vào log, hệ thống phân tích lưu lượng hoặc công cụ giám sát của bên đó.

**Referrer-Policy** là cơ chế giúp ứng dụng kiểm soát **mức thông tin nguồn** được trình duyệt truyền trong các request tiếp theo.

Trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, bài học kết nối URL, method, header, status code, redirect, nội dung body, phiên bản HTTP và kết nối với câu hỏi bảo mật rất thực tế: *request mà client gửi đi sẽ tiết lộ những gì về nơi nó xuất phát?*

Sau bài học, bạn cần:

- Đọc đúng header `Referer` và hiểu vì sao tên nó khác với `Referrer-Policy`.
- Phân biệt **full URL**, **origin** và **không gửi referrer**.
- So sánh tám giá trị phổ biến của `Referrer-Policy` qua same-origin, cross-origin và HTTPS → HTTP.
- Giải thích tác động của liên kết ngoài, ảnh/script/stylesheet, `fetch()`, redirect và HTTP client.
- Chọn chính sách phù hợp theo mức nhạy cảm của URL, cân bằng quyền riêng tư với nhu cầu phân tích.
- Kiểm thử browser và đánh giá giới hạn: chính sách này không thay xác thực, phân quyền hay chống CSRF.

## 2. Phân biệt Referer, Referrer-Policy và document.referrer

Có ba thứ dễ bị lẫn:

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| `Referer` | **Request header** | URL nguồn mà user agent quyết định tiết lộ cho request hiện tại. Tên header cố ý giữ cách viết thiếu một chữ `r` vì lý do tương thích lịch sử. |
| `Referrer-Policy` | **Response header** và các cách khai báo trong HTML | Chính sách mà trình duyệt áp dụng khi quyết định có gửi `Referer` và gửi chi tiết đến mức nào. |
| `document.referrer` | API DOM/JavaScript trong tài liệu | Cung cấp thông tin về trang dẫn đến tài liệu hiện tại theo ngữ cảnh điều hướng và chính sách liên quan; không phải bản sao chắc chắn của request header trong mọi trường hợp. |

Cách viết rất quan trọng:

```http
Referer: https://portal.example.test/
Referrer-Policy: strict-origin-when-cross-origin
```

- `Referer` có **một** chữ `r` ở cuối "Refer".
- `Referrer-Policy` dùng cách viết tiếng Anh thông thường **Referrer**.
- Thuộc tính HTML dùng `referrerpolicy` viết liền, JavaScript Fetch dùng thuộc tính `referrerPolicy`.

Trong ví dụ trên, hai dòng xuất hiện để so sánh cú pháp; **thực tế `Referer` là request header còn `Referrer-Policy` thường do server trả trong response**. Chúng không cần và không thường nằm cùng một chiều thông điệp.

### Ai quyết định nội dung Referer?

Trình duyệt hoặc HTTP client **tạo request** mới là bên quyết định có gửi `Referer` hay không. Server đích chỉ nhận được thông tin đã gửi đến. Chính sách do trang nguồn khai báo ảnh hưởng đến request phát sinh **từ trang nguồn**, và những cách khai báo ở phần tử/request có thể chỉ định khác theo quy tắc của browser.

Vì vậy nếu một trang bên ngoài đã điều hướng đến `portal.example.test`, việc portal trả `Referrer-Policy: no-referrer` trong **response đích** không có nghĩa nó có thể xóa `Referer` của **request vừa đến**. Response đó chủ yếu quy định các request/điều hướng được khởi tạo sau khi tài liệu của portal được sử dụng, theo ngữ cảnh áp dụng.

## 3. Full URL, origin và những gì không được gửi

Xét URL trang nguồn:

```text
https://portal.example.test:443/orders/42?tab=details#shipping
```

Các mức thông tin cần phân biệt:

1. **Full URL dùng làm referrer:** bao gồm scheme, host, đường dẫn và query phù hợp, nhưng **không bao gồm fragment** và không bao gồm thông tin userinfo.
2. **Origin:** scheme, hostname và port tương ứng; đường dẫn và query bị loại bỏ.
3. **No referrer:** không gửi header `Referer`.

Đối với ví dụ trên, có thể quan sát:

```http
Referer: https://portal.example.test/orders/42?tab=details
```

hoặc:

```http
Referer: https://portal.example.test/
```

hoặc **không có header `Referer`**.

Port mặc định `:443` có thể được chuẩn hóa trong biểu diễn URL. Không nên so chuỗi URL như bằng chứng tuyệt đối về chính sách; cần parse và so các thành phần tương ứng.

### Fragment không thuộc Referer

Phần `#shipping` là **fragment identifier**. Nó không được gửi trong HTTP request-target và không xuất hiện trong header `Referer` theo quy tắc chuẩn. Phần userinfo nếu có trong URL nguồn cũng không được đưa vào Referer.

Tuy nhiên, **đừng kết luận fragment là nơi lưu bí mật an toàn**: JavaScript của trang có thể đọc fragment và có thể vô tình gửi dữ liệu ấy qua API hoặc URL khác. Referrer-Policy chỉ giải quyết một kênh tiết lộ cụ thể.

### Query string đặc biệt đáng lưu ý

`?tab=details` nhìn vô hại, nhưng ứng dụng thực tế có thể dùng:

- `?search=...` chứa từ khóa riêng tư.
- `?invoiceId=...`, `?customerId=...` gợi ý thông tin tài khoản.
- `?code=...`, `?ticket=...` hoặc mã dùng một lần của một luồng xác thực.
- `?email=...` hoặc dữ liệu nhận dạng người dùng.

Nếu một chính sách cho phép gửi full URL sang bên ngoài, bên nhận có thể lưu các giá trị này trong access log. **Biện pháp nền tảng** vẫn là không đặt bí mật dài hạn hoặc dữ liệu cá nhân không cần thiết trong URL; Referrer-Policy là lớp giảm tiết lộ bổ sung.

## 4. Same-origin, cross-origin và thay đổi mức bảo mật

Để hiểu các chính sách, phải phân biệt **origin** và **mức bảo mật của đích**.

Origin của URL thường là bộ ba:

```text
scheme + hostname + port
```

Ví dụ:

| Trang nguồn | Request đích | Quan hệ |
| --- | --- | --- |
| `https://portal.example.test/a` | `https://portal.example.test/b` | Same-origin |
| `https://portal.example.test/a` | `https://api.example.test/b` | Cross-origin vì khác hostname |
| `https://portal.example.test/a` | `https://portal.example.test:8443/b` | Cross-origin vì khác port |
| `https://portal.example.test/a` | `http://portal.example.test/b` | Cross-origin và chuyển từ HTTPS sang HTTP |
| `https://portal.example.test/a` | `https://images.cdn.test/b` | Cross-origin nhưng vẫn là HTTPS |

**Same-site** (thường liên quan scheme và registrable domain) không phải điều kiện chính để phân loại same-origin trong bảng Referrer-Policy. Ví dụ hai subdomain có thể same-site nhưng **cross-origin**; với `strict-origin-when-cross-origin`, request giữa chúng thường chỉ mang origin của trang nguồn.

### HTTPS → HTTP là trường hợp đặc biệt

Một số chính sách có chữ **strict** không gửi thông tin referrer khi từ HTTPS sang HTTP vì đây là tình huống hạ cấp mức bảo mật. Trong bài, ta gọi trường hợp này là **downgrade**.

Đừng hiểu "cross-origin" đồng nghĩa "downgrade": từ một HTTPS origin sang HTTPS origin khác là cross-origin nhưng **không** downgrade. Ngược lại, cùng hostname mà đổi `https` thành `http` cũng đổi origin và tạo tình huống downgrade.

## 5. Tám giá trị Referrer-Policy thường gặp

Server khai báo response header:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Các giá trị chính:

| Giá trị | Hành vi khái quát |
| --- | --- |
| `no-referrer` | Không gửi `Referer` đến bất kỳ đích nào. |
| `no-referrer-when-downgrade` | Gửi full URL khi không downgrade; không gửi khi HTTPS → HTTP. |
| `origin` | Chỉ gửi origin, kể cả khi request cross-origin hoặc downgrade. |
| `origin-when-cross-origin` | Gửi full URL cho same-origin; chỉ origin cho cross-origin, kể cả downgrade. |
| `same-origin` | Gửi full URL cho same-origin; không gửi cho cross-origin. |
| `strict-origin` | Chỉ gửi origin khi không downgrade; không gửi khi HTTPS → HTTP. |
| `strict-origin-when-cross-origin` | Full URL cho same-origin; chỉ origin cho cross-origin không downgrade; không gửi khi downgrade. |
| `unsafe-url` | Gửi full URL bất kể same/cross-origin hoặc downgrade; có nguy cơ lộ thông tin URL. |

**Tên gọi có thể dễ gây nhầm:** `origin-when-cross-origin` không có chữ `strict` nên **vẫn có thể tiết lộ origin khi HTTPS → HTTP**. `unsafe-url` không có nghĩa trình duyệt gửi fragment/userinfo; nó vẫn áp dụng các quy tắc loại bỏ thành phần không được phép của referrer URL.

### Bảng so sánh đầy đủ

Giả sử URL nguồn là:

```text
https://portal.example.test/account?view=private
```

Ta xét ba tình huống:

- **A — Same-origin HTTPS:** đến `https://portal.example.test/static/site.css`.
- **B — Cross-origin HTTPS → HTTPS:** đến `https://cdn.example-cdn.test/lib.js`.
- **C — Cross-origin HTTPS → HTTP (downgrade):** đến `http://legacy.example-cdn.test/pixel`.

Ký hiệu:

- **Full** = `https://portal.example.test/account?view=private`.
- **Origin** = `https://portal.example.test/`.
- **Không** = không gửi header `Referer`.

| Referrer-Policy | A: same-origin | B: HTTPS → HTTPS khác origin | C: HTTPS → HTTP |
| --- | --- | --- | --- |
| `no-referrer` | Không | Không | Không |
| `no-referrer-when-downgrade` | Full | Full | Không |
| `origin` | Origin | Origin | Origin |
| `origin-when-cross-origin` | Full | Origin | Origin |
| `same-origin` | Full | Không | Không |
| `strict-origin` | Origin | Origin | Không |
| `strict-origin-when-cross-origin` | Full | Origin | Không |
| `unsafe-url` | Full | Full | Full |

Đây là bảng nền tảng để đọc và suy luận. Browser và client có thể áp thêm chính sách quyền riêng tư, rút gọn thông tin hoặc không gửi Referer vì lý do khác. Bảng mô tả mức thông tin **được phép theo từng policy** trong những trường hợp chuẩn, không bảo đảm mọi request quan sát sẽ có header đúng y hệt.

### Chính sách mặc định

Nhiều trình duyệt hiện đại mặc định sử dụng **`strict-origin-when-cross-origin`** khi không có chính sách rõ ràng. Nhưng không nên dựa hoàn toàn vào hành vi mặc định của mọi browser, WebView hoặc HTTP client. Ứng dụng nên **khai báo Referrer-Policy rõ ràng** để hành vi có thể dự đoán và kiểm thử.

## 6. So sánh ba chính sách hữu ích trong thực tế

### 6.1. strict-origin-when-cross-origin: lựa chọn cân bằng

Response HTML:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin
```

Từ một trang:

```text
https://portal.example.test/orders/42?tab=details
```

Các request phát sinh có thể là:

**Tài nguyên cùng origin:**

```http
GET /assets/app.css HTTP/1.1
Host: portal.example.test
Referer: https://portal.example.test/orders/42?tab=details
```

**Tài nguyên khác origin, vẫn HTTPS:**

```http
GET /logo.png HTTP/1.1
Host: images.cdn.test
Referer: https://portal.example.test/
```

**Đích HTTP từ trang HTTPS:** không có `Referer`, nếu request được browser cho phép tạo và không bị chặn bởi các chính sách khác.

Ưu điểm: giữ thông tin đường dẫn/query cho request cùng origin, giảm tiết lộ sang site khác và bảo vệ tình huống downgrade. Đây thường là điểm khởi đầu phù hợp khi ứng dụng không có yêu cầu riêng nghiêm ngặt hơn.

### 6.2. no-referrer: giảm tối đa kênh tiết lộ này

```http
Referrer-Policy: no-referrer
```

Trình duyệt không gửi `Referer` cho request chịu chính sách này, kể cả tài nguyên cùng origin. Phù hợp với một số trang đặc biệt nhạy cảm như trang xử lý tài liệu cá nhân hoặc workflow có URL chứa dữ liệu riêng tư.

Đổi lại, ứng dụng hoặc công cụ phân tích lưu lượng có thể mất khả năng xác định trang nguồn qua Referer. Nếu cần phân tích đường đi trong ứng dụng, hãy dùng **trace ID, telemetry được thiết kế có chủ đích** thay vì dựa vào URL đầy đủ của người dùng.

### 6.3. origin: chỉ tiết lộ origin, kể cả khi downgrade

```http
Referrer-Policy: origin
```

Giảm lộ path/query nhưng vẫn có thể gửi origin khi đi từ HTTPS sang HTTP. Nếu yêu cầu bảo mật đặt nặng việc **không truyền thông tin nguồn khi downgrade**, nên chọn `strict-origin` hoặc `strict-origin-when-cross-origin` thay vì `origin`.

## 7. Chính sách áp dụng cho những request nào?

Referrer có thể xuất hiện trên nhiều kiểu request do browser tạo:

- **Điều hướng:** người dùng nhấp liên kết hoặc form dẫn đến một tài liệu khác.
- **Tài nguyên nhúng:** ảnh, stylesheet, script, iframe, font hoặc tài nguyên phụ khác.
- **JavaScript network:** `fetch()` hoặc những API request khác khi chính sách/referrer mode cho phép.
- **Redirect:** HTTP client đi theo `Location` sang URL tiếp theo.
- **Một số tác vụ do trình duyệt thực hiện:** tùy cơ chế tải, service worker và chính sách client.

Không phải mọi request đều có Referer. Ví dụ khi người dùng nhập trực tiếp URL vào thanh địa chỉ, mở bookmark hoặc trong một số ngữ cảnh riêng tư, có thể **không tồn tại một trang nguồn thích hợp** để gửi. Header cũng có thể bị lược vì chính sách, cấu hình user agent, extension hoặc công cụ bảo mật.

### Liên kết ngoài

```html
<a href="https://docs.partner.test/guide">Đọc hướng dẫn</a>
```

Khi click, browser có thể gửi `Referer` tới `docs.partner.test` theo chính sách của tài liệu nguồn.

### Ảnh và tài nguyên bên thứ ba

```html
<img src="https://images.cdn.test/banner.png" alt="Banner">
<script src="https://static.cdn.test/app.js"></script>
<link rel="stylesheet" href="https://styles.cdn.test/site.css">
```

Mỗi request có thể mang thông tin về trang nguồn. Đây là lý do một chính sách Referrer-Policy là quyết định **quyền riêng tư và dữ liệu chia sẻ**: việc nhúng tài nguyên do bên thứ ba phục vụ cũng tạo đường gửi metadata về trang hiện tại.

### JavaScript fetch

```js
await fetch('/api/catalog', {
  method: 'GET',
  referrerPolicy: 'strict-origin-when-cross-origin'
});
```

`referrerPolicy` là lựa chọn ở **request do script tạo**, không phải header `Referrer-Policy` trong HTTP request. Khi gọi cùng origin, browser có thể gửi URL nguồn đầy đủ theo chính sách đã chọn.

Nếu muốn tránh tiết lộ nguồn riêng với request này:

```js
await fetch('https://metrics.partner.test/collect', {
  method: 'POST',
  mode: 'cors',
  referrerPolicy: 'no-referrer',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ event: 'page-view' })
});
```

Ví dụ minh họa lựa chọn referrer, **không khẳng định request sẽ thành công**: CORS, network policy, authentication hoặc phía server có thể từ chối; đoạn code cũng chỉ nên dùng với endpoint có quyền và dữ liệu telemetry đã được phê duyệt. `referrerPolicy: 'no-referrer'` không ngăn body tự nó chứa dữ liệu nhạy cảm.

## 8. Khai báo chính sách ở đâu?

### 8.1. HTTP response header: lựa chọn chính cho toàn tài liệu

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin
```

Cấu hình ở ứng dụng, middleware, reverse proxy hoặc CDN, rồi xác minh **response thực tế trình duyệt nhận**. Với tài liệu nhạy cảm, có thể dùng chính sách riêng:

```http
Referrer-Policy: no-referrer
```

Ưu điểm của response header: được thiết lập sớm và có thể quản lý tập trung trước khi parser HTML khởi tạo nhiều tài nguyên phụ.

### 8.2. Meta tag trong HTML

```html
<head>
  <meta name="referrer" content="no-referrer">
</head>
```

Meta tag có thể khai báo policy cho tài liệu theo quy tắc browser. Tuy nhiên, các tài nguyên được tải **trước khi meta được parser xử lý** có thể không chịu policy mới. Vì vậy đối với ứng dụng cần bảo đảm nhất quán, header HTTP ở response là cơ chế dễ kiểm soát hơn.

### 8.3. Chính sách riêng cho liên kết

```html
<a href="https://partner.example.test/portal"
   referrerpolicy="no-referrer">
  Mở cổng đối tác
</a>
```

Hoặc:

```html
<a href="https://partner.example.test/portal" rel="noreferrer">
  Mở cổng đối tác
</a>
```

`rel="noreferrer"` có thể được dùng để yêu cầu không gửi referrer cho **liên kết cụ thể**. Cần tách nhu cầu này với `rel="noopener"`: noopener liên quan quyền truy cập từ tab/cửa sổ mở mới qua `window.opener`; hai vấn đề khác nhau dù có quan hệ trong hành vi browser.

### 8.4. Chính sách riêng cho phần tử nhúng

```html
<img src="https://images.cdn.test/banner.png"
     referrerpolicy="no-referrer"
     alt="Banner">
```

Các phần tử hỗ trợ thuộc tính `referrerpolicy` có thể điều chỉnh referrer của request do phần tử đó khởi tạo. Không phải mọi phần tử HTML đều có cùng tập thuộc tính/hành vi; hãy kiểm tra tài liệu browser cho phần tử cụ thể.

### 8.5. Chính sách riêng của Fetch API

```js
const response = await fetch('https://api.partner.test/summary', {
  referrerPolicy: 'origin'
});
```

Script có thể cấu hình chính sách cho một request cụ thể. Nhưng ứng dụng không nên dựa vào mọi developer nhớ đặt `referrerPolicy` trên từng `fetch()`; chính sách mặc định ở response/tài liệu giúp giảm khả năng bỏ sót.

**Nguyên tắc triển khai:** chọn một chính sách mặc định ở tầng phục vụ tài liệu; chỉ override theo từng route hoặc phần tử khi có yêu cầu rõ ràng và có kiểm thử.

## 9. Response nào quyết định policy: trang nguồn hay trang đích?

Đây là lỗi hiểu phổ biến khi debug.

Giả sử browser đang ở trang A:

```text
A = https://portal.example.test/account
B = https://docs.partner.test/guide
```

A trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Referrer-Policy: no-referrer
```

A chứa link đến B. Khi browser đi từ A sang B, request đến B có thể **không có Referer** vì A đã yêu cầu không gửi. Nếu **B** trả header `Referrer-Policy: unsafe-url` trong response của B, header ấy **không thể quay ngược thời gian** để thay đổi request đã gửi đến B; nó chủ yếu ảnh hưởng các request phát sinh trong ngữ cảnh B theo quy tắc áp dụng.

Sơ đồ:

```text
Browser mở A
    |
    | GET /account
    v
Server A trả HTML + Referrer-Policy: no-referrer
    |
    | Người dùng nhấp link tới B
    v
Browser tạo GET https://docs.partner.test/guide
    |  quyết định Referer dựa trên ngữ cảnh A
    v
Server B nhận request
    |
    | B trả response và policy riêng
    v
Các request tiếp theo trong B chịu ngữ cảnh B
```

Do đó khi người dùng báo "server B không nhận Referer", không nên chỉ nhìn cấu hình `Referrer-Policy` của **B**. Phải kiểm tra trang hoặc client **khởi tạo** request.

## 10. Redirect HTTP và chuỗi đích nhiều hop

Redirect có thể thay đổi cả hostname, scheme và mức bảo mật trong quá trình điều hướng:

```text
Trang nguồn:
https://portal.example.test/account?tab=history
       |
       | click link
       v
https://go.partner.test/start
       |
       | HTTP 302 Location: https://docs.partner.test/final
       v
https://docs.partner.test/final
```

Header `Referer` trên từng request phụ thuộc policy và thuật toán redirect của user agent. Response redirect cũng có thể mang thông tin chính sách có tác dụng ở những bước tiếp theo theo quy tắc chuẩn. Vì vậy:

- **Không giả định** hop cuối luôn nhận cùng một Referer như hop đầu.
- **Không giả định** chỉ vì URL đầu an toàn thì request sau redirect cũng không tiết lộ thông tin.
- Cần quan sát **từng request thực tế** trong tab Network của browser, bao gồm response `3xx`, `Location` và request cuối.
- Nếu URL nguồn nhạy cảm, đặt policy phù hợp **ngay từ tài liệu nguồn**, không trông chờ đích sau redirect tự sửa.
- Nếu backend HTTP client tự theo redirect, phải kiểm tra **hành vi của thư viện riêng**; các header bảo mật dành cho browser không bảo đảm một client tùy biến sẽ áp dụng giống browser.

**Referrer-Policy không phải bộ chống open redirect.** Nó hạn chế thông tin URL nguồn được gửi qua Referer. Để chống điều hướng không kiểm soát, ứng dụng vẫn phải validate `Location`/đích redirect theo chính sách nghiệp vụ.

### Cẩn thận với liên kết qua dịch vụ trung gian

Một URL rút gọn, redirector, dịch vụ đo click hoặc cổng đăng nhập liên bang có thể thêm nhiều hop. Chính sách nguồn chặt có thể giảm lượng thông tin phát ra; nhưng bản thân URL được gửi đến dịch vụ trung gian, tham số trong link, query tracking hoặc body request vẫn có thể chứa dữ liệu riêng. Referrer-Policy **không xóa các tham số mà ứng dụng chủ động đặt vào URL đích**.

## 11. Kết hợp với bảo mật đường truyền và header khác

| Cơ chế | Mục tiêu | Giới hạn so với Referrer-Policy |
| --- | --- | --- |
| `Referrer-Policy` | Giới hạn URL nguồn trong `Referer`. | Không mã hóa request hoặc bảo vệ mọi metadata. |
| HTTPS/TLS | Bảo vệ dữ liệu trên đường truyền và xác thực server theo cấu hình đúng. | Server đích vẫn thấy URL/request được gửi cho nó; TLS không ngăn bên đích lưu Referer. |
| `Content-Security-Policy` | Hạn chế nguồn script, style, ảnh, frame, kết nối và hành vi tương ứng. | Không thay chính sách quyết định chi tiết Referer cho mọi request. |
| `Permissions-Policy` | Kiểm soát quyền truy cập một số tính năng browser. | Không trực tiếp thay thế Referer policy. |
| `Cache-Control` | Điều khiển cách cache lưu và sử dụng response. | Không xóa đường dẫn/query khỏi Referer. |
| `SameSite` cookie | Giới hạn cookie ở bối cảnh same-site/cross-site. | Không quyết định có gửi header Referer hay không. |
| `Origin` request header | Thể hiện origin của tác nhân khởi tạo trong những bối cảnh browser định nghĩa. | Không phải bản sao của Referer; có quy tắc xuất hiện riêng. |
| `Content-Disposition` | Gợi ý cách hiển thị/tải về representation. | Không điều khiển nguồn trang được tiết lộ trong request. |

HTTP/1.1 truyền header dưới dạng dòng văn bản; HTTP/2 và HTTP/3 có cách mã hóa header/frame khác nhau. **Tên và ý nghĩa `Referer`/`Referrer-Policy` vẫn là vấn đề ngữ nghĩa web**, không phải thứ tự byte trên một kết nối TCP hay QUIC. Đổi phiên bản HTTP không tự giải quyết việc URL nguồn bị tiết lộ.

## 12. Referrer-Policy không phải cơ chế xác thực hoặc chống CSRF độc lập

### Không dùng Referer làm bằng chứng phân quyền

Header `Referer` có thể bị thiếu, bị rút gọn hoặc bị một client tự đặt. Vì vậy server không nên dựa vào việc request có:

```http
Referer: https://portal.example.test/
```

để kết luận người gọi đã đăng nhập, có quyền xem dữ liệu hoặc thực sự đến từ trang portal.

Những bước vẫn bắt buộc:

- Xác thực credential/session hợp lệ.
- Kiểm tra authorization theo **user, action và tài nguyên**.
- Xác minh dữ liệu đầu vào, method và body.
- Thiết kế chống CSRF cho các endpoint cần bảo vệ khi browser tự gửi cookie.

### Quan hệ với CSRF

Trong phòng chống CSRF, backend có thể kiểm tra `Origin`; khi thiếu `Origin`, một số hệ thống dùng `Referer` làm tín hiệu bổ sung. Nhưng vì Referrer-Policy có thể làm mất Referer hoặc chỉ giữ origin, cần thiết kế **fallback rõ ràng**: không mặc định cho qua mọi request thiếu header và cũng không chặn nhầm request hợp lệ do chính sách riêng tư mà không có phương án xử lý.

Một token CSRF được server cấp, ràng buộc với phiên và xác minh đúng vẫn là lớp quan trọng cho nhiều ứng dụng cookie-authenticated. Referrer-Policy giải quyết **quyền riêng tư của nguồn trang**, không tự chứng minh tính hợp lệ của thao tác.

### Same-origin không tự suy ra same-user

Nếu request có Referer cùng origin, điều đó không nói lên user là ai. Một browser có thể có nhiều tab; một script chạy trong origin có thể tạo request; một client không phải browser có thể đặt header bằng tay. **Sự trùng origin không phải quyết định authorization**.

## 13. Thiết kế chính sách theo độ nhạy cảm và nhu cầu phân tích

Không phải mọi trang cần cùng mức tiết lộ. Có thể phân nhóm:

| Loại trang | Gợi ý chính sách | Lý do |
| --- | --- | --- |
| Trang nội dung công khai, không có URL nhạy cảm | `strict-origin-when-cross-origin` | Cho phép analytics biết origin nguồn nhưng không nhận path/query khi sang site khác. |
| Trang quản trị hoặc chứa dữ liệu khách hàng nhạy cảm | `no-referrer` hoặc `same-origin` tùy nhu cầu | Giảm tối đa rò rỉ URL sang ngoài origin; cân nhắc nhu cầu nội bộ. |
| Trang kết quả tìm kiếm có query riêng tư | `no-referrer` hoặc `strict-origin-when-cross-origin` tùy threat model | Tránh gửi từ khóa qua Referer đến bên thứ ba. |
| Tài liệu cần bảo vệ riêng tư nhưng vẫn cần metadata nguồn cùng origin | `same-origin` | Gửi full URL cho request cùng origin; không gửi cho origin khác. |
| Ứng dụng muốn chỉ truyền origin và không truyền ở downgrade | `strict-origin` | Không tiết lộ path/query kể cả cùng origin; không gửi trên downgrade. |
| Web tích hợp nhiều bên cần thống kê nguồn ở mức origin | `strict-origin-when-cross-origin` hoặc `strict-origin` | Giảm dữ liệu bên thứ ba nhìn thấy, vẫn có origin để phân tích. |
| Mọi URL chứa secret dùng một lần | **Thiết kế lại URL để loại bỏ secret**, rồi chọn chính sách nghiêm ngặt | Header không thay thiết kế bảo mật luồng xác thực. |

Các lựa chọn là **gợi ý theo mục tiêu**, không phải quy tắc áp dụng máy móc cho mọi hệ thống. Ví dụ trang quản trị có thể yêu cầu `no-referrer`, nhưng nếu ứng dụng nội bộ phụ thuộc Referer đầy đủ để chẩn đoán lỗi, cần thay bằng telemetry được kiểm soát.

### Data minimization

Một nguyên tắc hữu ích là: chỉ tiết lộ **phần thông tin tối thiểu** cần cho nhu cầu hợp lệ. Nếu bên thứ ba chỉ cần biết lưu lượng từ `portal.example.test`, không cần gửi đường dẫn `/users/42/private` hoặc query `?access_code=...`.

Nếu đã lỡ gửi dữ liệu cho bên ngoài, thay đổi policy sau đó **không thu hồi** thông tin đã xuất hiện trong log của họ. Khi phát hiện tiết lộ dữ liệu thực tế, cần đánh giá quy trình xử lý sự cố, hủy/đổi credential nếu thích hợp và giảm dữ liệu trong URL.

## 14. Cấu hình trong ứng dụng Java và reverse proxy

### Java Servlet Filter

Một cách đặt chính sách ở mức ứng dụng Java Servlet dùng `jakarta.servlet`:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebFilter("/*")
public class ReferrerPolicyFilter implements Filter {

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletResponse httpResponse = (HttpServletResponse) response;
        httpResponse.setHeader(
            "Referrer-Policy",
            "strict-origin-when-cross-origin"
        );

        chain.doFilter(request, response);
    }
}
```

Đoạn mã giả định ứng dụng chạy trong môi trường Servlet hỗ trợ `jakarta.servlet` và filter đã được đăng ký/scan đúng cách. Nếu ứng dụng dùng `javax.servlet` cũ hoặc framework khác, import và cấu hình có thể khác. Một lớp bảo mật của framework thường cũng hỗ trợ cấu hình header này trực tiếp.

**Lưu ý triển khai:** filter trên đặt chính sách cho response đi qua nó; nếu proxy/CDN phục vụ static file, tạo error page hoặc ghi đè header, response browser nhận có thể khác. Kiểm tra response ở **edge cuối cùng** và với từng nhóm route.

### Chọn chính sách riêng cho trang nhạy cảm

Với endpoint có dữ liệu đặc biệt nhạy cảm, có thể đặt:

```java
response.setHeader("Referrer-Policy", "no-referrer");
```

Nhưng nếu một filter/proxy phía sau ghi đè lại `strict-origin-when-cross-origin`, override không còn hiệu lực. Cần thiết kế thứ tự middleware, routing và precedence cấu hình nhất quán, sau đó kiểm thử response cuối.

### Reverse proxy/CDN

Ví dụ cấu hình dạng khái niệm:

```text
Default policy:
    Referrer-Policy: strict-origin-when-cross-origin

Sensitive routes:
    /account/recovery/*
    /private/*
    Referrer-Policy: no-referrer
```

Đây là **mô tả chính sách**, không phải cú pháp của Nginx, Apache hay một CDN cụ thể. Khi cấu hình thực, phải xét quy tắc location/route, response lỗi, redirect, cache và trường hợp header đã có từ origin. Tránh vô tình tạo nhiều giá trị mâu thuẫn hoặc áp một chính sách lỏng hơn ở lớp cuối.

### Kiểm tra bằng HTTP client và browser

Có thể dùng `curl` hoặc công cụ kiểm thử HTTP để nhìn response header:

```http
HTTP/1.1 200 OK
Referrer-Policy: strict-origin-when-cross-origin
```

Nhưng chỉ thấy header **chưa đủ xác nhận hành vi**. Cần browser tạo request từ tài liệu nguồn và xem `Referer` thực tế trên request đích; curl không tự đóng vai trò đầy đủ của browser khi áp policy cho nhiều tài nguyên.

## 15. Kiểm thử từng policy trong browser

Thiết lập một lab với ba origin kiểm soát được:

```text
Nguồn:
  https://portal.example.test/page?view=lab#fragment

Đích A - same-origin:
  https://portal.example.test/collector

Đích B - cross-origin HTTPS:
  https://receiver.example-cdn.test/collector

Đích C - HTTP downgrade:
  http://legacy.example-cdn.test/collector
```

Tất cả chỉ nên được thực hiện trong môi trường thuộc quyền kiểm thử, với DNS/TLS và log receiver có kiểm soát. Trong nhiều browser, **mixed content policy** có thể chặn một số tài nguyên HTTP được nhúng từ trang HTTPS. Nếu request C không được gửi vì bị chặn, không thể kết luận trực tiếp về hành vi Referer của policy trong trường hợp đó; cần dùng kiểu điều hướng/test phù hợp và phân biệt nguyên nhân.

### Ma trận kiểm thử cốt lõi

| Ca | Chính sách | Kiểu request | Kỳ vọng quan sát |
| --- | --- | --- | --- |
| 1 | `no-referrer` | Link same-origin | Không có `Referer`. |
| 2 | `no-referrer` | Link cross-origin HTTPS | Không có `Referer`. |
| 3 | `same-origin` | Same-origin | Referer có URL nguồn sau khi loại fragment/userinfo. |
| 4 | `same-origin` | Cross-origin HTTPS | Không có `Referer`. |
| 5 | `origin` | Cross-origin HTTPS | Chỉ origin nguồn. |
| 6 | `origin` | HTTPS → HTTP nếu request được phép | Chỉ origin nguồn. |
| 7 | `strict-origin` | HTTPS → HTTPS khác origin | Chỉ origin nguồn. |
| 8 | `strict-origin` | HTTPS → HTTP | Không có `Referer`. |
| 9 | `strict-origin-when-cross-origin` | Same-origin | Full URL nguồn theo quy tắc. |
| 10 | `strict-origin-when-cross-origin` | Cross-origin HTTPS | Chỉ origin nguồn. |
| 11 | `strict-origin-when-cross-origin` | HTTPS → HTTP | Không có `Referer`. |
| 12 | `no-referrer-when-downgrade` | Cross-origin HTTPS → HTTPS | Full URL nguồn. |
| 13 | `origin-when-cross-origin` | HTTPS → HTTP | Chỉ origin nguồn. |
| 14 | `unsafe-url` | HTTPS → HTTP | Có thể lộ full URL nguồn; không dùng cho trang nhạy cảm. |
| 15 | Chính sách tài liệu mặc định | `img` có `referrerpolicy="no-referrer"` | Request ảnh không có `Referer` theo override. |
| 16 | `no-referrer` tại link | `rel="noreferrer"` | Request điều hướng không có `Referer`. |
| 17 | `strict-origin-when-cross-origin` | `fetch()` đặt `referrerPolicy: 'no-referrer'` | Request fetch không có Referer. |
| 18 | Chính sách nguồn chặt | Redirect qua hai origin | Kiểm tra từng hop: không dựa vào một header đo ở hop cuối. |
| 19 | Response đích đặt policy | Request đã tới đích | Policy của response đích không sửa request đã được gửi. |
| 20 | Trang có query và fragment | Same-origin full URL | Có thể có query; không có fragment. |

Với từng ca, cần ghi nhận **nguồn policy** (response header, meta tag, element attribute hoặc Fetch option) và kiểm tra request thực tế. Nếu kết quả khác dự kiến, trước tiên tìm browser extension/privacy policy, redirect chain, mixed content, service worker hoặc cấu hình server khiến policy bị thay thế.

### Các bước thao tác

1. Mở DevTools → **Network** trước khi tải trang nguồn.
2. Kiểm tra response của trang nguồn có `Referrer-Policy` đúng dự kiến.
3. Kích hoạt liên kết hoặc request phụ cần thử.
4. Mở request tới collector và xem **Request Headers → Referer**.
5. Ghi lại URL nguồn, origin đích, phương thức, scheme và redirect chain.
6. Lặp lại với `no-referrer`, `same-origin`, `strict-origin`, `strict-origin-when-cross-origin` và chính sách khác.
7. Đối chiếu với server log collector nếu lab ghi được request header (không ghi URL nhạy cảm thật).
8. Xác minh kết quả trên các browser/WebView được sản phẩm hỗ trợ.

DevTools có thể hiển thị header do browser phát sinh hoặc các thuộc tính network theo cách riêng; quan sát log server thử nghiệm giúp bổ sung. Không đặt dữ liệu bí mật thật trong URL chỉ để kiểm tra Referer.

## 16. Giám sát và xử lý sự cố

Khi người dùng báo một dịch vụ phân tích "mất nguồn truy cập" sau khi thay policy, hoặc nhóm bảo mật phát hiện URL bị lộ sang bên thứ ba, hãy đặt câu hỏi theo thứ tự:

1. Tài liệu **nguồn** nào đã khởi tạo request?
2. Response nguồn khai báo chính sách gì? Có meta tag hoặc override ở phần tử không?
3. Request thuộc same-origin hay cross-origin? Có đổi scheme/port không?
4. Có redirect 301/302/303/307/308 hoặc dịch vụ trung gian không?
5. Bên nhận quan sát được header Referer ở request **nào** trong chuỗi?
6. Browser có hạn chế riêng về privacy, mixed content hoặc extension không?
7. Thông tin bị lộ nằm trong Referer, **URL đích**, body, cookie hay hệ thống log khác?
8. Header policy được đặt tại origin app hay bị CDN/reverse proxy ghi đè?

Ví dụ log **giả lập và đã ẩn dữ liệu nhạy cảm**:

```text
trace=nav-101 source_origin=https://portal.example.test
policy=strict-origin-when-cross-origin
target_origin=https://docs.partner.test
observed_referer=https://portal.example.test/
result=EXPECTED

trace=nav-102 source_origin=https://portal.example.test
policy=no-referrer
target_origin=https://docs.partner.test
observed_referer=ABSENT
result=EXPECTED

trace=asset-103 page=/private/view
policy=unsafe-url
target_origin=https://third-party.test
observed_referer_scope=FULL_URL
result=REVIEW_REQUIRED
```

Trong thực tế, không nên log nguyên Referer ở những chặng nhận URL có query nhạy cảm, vì **chính log có thể trở thành nơi lưu bí mật**. Có thể ghi mức referrer (ABSENT/ORIGIN/FULL), origin sau chuẩn hóa, mã route hoặc chỉ số aggregate khi đủ phục vụ vận hành.

### Phân biệt "không có Referer" với request lỗi

Một request không có Referer vẫn có thể trả `200 OK` nếu được phục vụ bình thường. Ngược lại, `403 Forbidden` có thể đến từ auth/CSRF policy hoặc business rule, không phải Referrer-Policy. Nếu browser chặn request vì mixed content, CSP hoặc lỗi TLS, có thể **không có HTTP response từ server đích**. Phải xem Network và server log để xác định lớp gây lỗi.

## 17. Những hiểu lầm thường gặp

| Nhận định | Vì sao sai hoặc chưa đủ |
| --- | --- |
| "Referrer-Policy che URL nguồn khỏi mọi bên." | Chỉ kiểm soát Referer theo ngữ cảnh; URL đích/body/script/telemetry vẫn có thể tiết lộ dữ liệu. |
| "Referer và Referrer-Policy là cùng một header." | Referer là request header; Referrer-Policy thường là response policy. |
| "Tên Referer viết sai nên không hợp lệ." | Đây là tên chuẩn được giữ vì tương thích lịch sử. |
| "no-referrer làm browser không thể truy cập link ngoài." | Nó chỉ yêu cầu không gửi Referer; request vẫn có thể diễn ra nếu chính sách khác cho phép. |
| "strict-origin-when-cross-origin không bao giờ gửi path/query." | Same-origin vẫn có thể gửi full URL; chỉ rút gọn khi cross-origin không downgrade. |
| "origin ngăn Referer trên HTTPS → HTTP." | `origin` vẫn có thể gửi origin; muốn chặn downgrade chọn policy có `strict` phù hợp. |
| "same-site tương đương same-origin." | Hai subdomain thường có thể same-site nhưng cross-origin. |
| "URL fragment sẽ luôn bị lộ cùng Referer." | Fragment bị loại khỏi Referer theo quy tắc; nhưng script có thể tiết lộ nó qua kênh khác. |
| "Server đích đặt no-referrer là xóa được Referer của request vừa nhận." | Response của đích không thay đổi request đã đi trên mạng. |
| "Không có Referer chứng minh request đáng ngờ." | Request trực tiếp, bookmark, policy riêng tư hoặc client khác có thể không gửi. |
| "Có Referer cùng origin nghĩa là user đã được xác thực." | Header không cấp quyền, client ngoài browser có thể tự đặt. |
| "Referrer-Policy chống được open redirect và SSRF." | Nó giới hạn thông tin nguồn; cần kiểm tra destination và luồng kết nối riêng. |
| "Mọi HTTP client tự tuân thủ policy giống browser." | Thư viện HTTP có thể có quy tắc khác, đặc biệt trong redirect và request tự tạo. |
| "Dùng unsafe-url để analytics chính xác hơn luôn an toàn." | Nó có thể gửi full URL chứa query riêng tư sang bên thứ ba và qua downgrade. |

## 18. Bài tập tình huống

### Tình huống A — tài liệu riêng tư tải ảnh bên ngoài

Người dùng mở:

```text
https://portal.example.test/patients/42?tab=history
```

Trang tải ảnh từ `https://images.cdn.test/banner.png` và khai báo `Referrer-Policy: strict-origin-when-cross-origin`.

**Hỏi:** CDN có nhận path `/patients/42` và query `?tab=history` từ header Referer không?

**Phân tích:** Với request cross-origin HTTPS → HTTPS theo policy này, CDN thường chỉ nhận `https://portal.example.test/`. Tuy vậy tên miền portal vẫn được tiết lộ, và body/URL request tới CDN có thể chứa thông tin riêng nếu ứng dụng chủ động gửi chúng. Trang rất nhạy cảm có thể chọn `no-referrer`.

### Tình huống B — same-origin vẫn nhận full URL

Trang nguồn là `https://portal.example.test/settings?section=security`, gọi `GET /api/ping` cùng origin. Policy là `strict-origin-when-cross-origin`.

**Hỏi:** Có phải Referer chỉ là origin do policy có chữ "origin" không?

**Phân tích:** Không. **Same-origin** có thể gửi full URL nguồn (trừ fragment/userinfo). Nếu muốn không gửi path/query ngay cả cùng origin, cân nhắc `strict-origin` hoặc `no-referrer`.

### Tình huống C — chuyển từ HTTPS sang HTTP

Trang nguồn `https://portal.example.test/home` dẫn sang `http://legacy.partner.test/welcome` với policy `origin-when-cross-origin`.

**Hỏi:** Policy có bảo đảm không gửi Referer vì downgrade không?

**Phân tích:** Không. `origin-when-cross-origin` vẫn có thể gửi origin trên HTTPS → HTTP. `strict-origin-when-cross-origin` hoặc `strict-origin` sẽ không gửi referrer khi downgrade.

### Tình huống D — thiết lập policy ở trang đích

Server `docs.partner.test` trả `Referrer-Policy: no-referrer` trong response tài liệu. Trước đó browser từ `portal.example.test` đã gửi request tới docs.

**Hỏi:** Header của docs có xóa được Referer đã nhận không?

**Phân tích:** Không. Request đã gửi trước khi response docs được nhận. Cần cấu hình policy tại tài liệu nguồn của portal hoặc liên kết/Fetch khởi tạo request.

### Tình huống E — trang nguồn dùng no-referrer nhưng analytics không thấy traffic nguồn

Nhóm marketing thấy các sự kiện đến từ link chuyển trang không còn chứa Referer. Họ muốn đổi toàn site thành `unsafe-url`.

**Hỏi:** Có nên đổi như vậy không?

**Phân tích:** Cần xác định nhu cầu phân tích cụ thể. Có thể dùng `strict-origin-when-cross-origin` để chia sẻ origin mà hạn chế path/query, hoặc thiết kế UTM/tracking được phê duyệt không chứa thông tin riêng. `unsafe-url` có thể làm lộ full URL; không nên dùng đại trà chỉ để tăng dữ liệu analytics.

### Tình huống F — fragment trong URL

URL nguồn có `#access_token=...`; chính sách là `unsafe-url`.

**Hỏi:** Header Referer có gửi fragment đó không?

**Phân tích:** Fragment không xuất hiện trong Referer theo quy tắc. Nhưng lưu access token trong fragment vẫn cần đánh giá rủi ro vì JavaScript cùng origin có thể đọc nó, rồi vô tình/ác ý đưa token vào request khác.

### Tình huống G — dùng Referer để chặn CSRF

API chỉ chấp nhận request thay đổi trạng thái khi header Referer bắt đầu bằng `https://portal.example.test/`. Một số browser không gửi Referer vì `no-referrer`.

**Hỏi:** Kiểm tra này có bền vững và đủ an toàn không?

**Phân tích:** Không. Referer có thể vắng/rút gọn, cách kiểm tra chuỗi có thể sai và client không phải browser có thể tự đặt header. Cần CSRF token khi áp dụng cho session cookie, Origin validation có chính sách fallback rõ ràng và kiểm tra auth/authorization riêng.

### Tình huống H — chuỗi redirect

Trang portal dẫn đến một URL đo click, URL này trả 302 sang website cuối. Tester chỉ xem request cuối và kết luận policy portal không hoạt động.

**Hỏi:** Nên kiểm tra bổ sung điều gì?

**Phân tích:** Xem response `302`, `Location`, request header Referer tại **từng hop**, policy đang có hiệu lực, source document và chính sách browser. Một kết quả duy nhất ở hop cuối không đủ để suy luận toàn chuỗi.

## 19. Checklist thiết kế và review

Trước khi đưa tính năng điều hướng hoặc nhúng tài nguyên ra production, xác nhận:

1. Mọi tài liệu HTML có **Referrer-Policy rõ ràng** tại response cuối từ ứng dụng/CDN.
2. Đã chọn mức tiết lộ phù hợp: full URL nội bộ, chỉ origin bên ngoài hoặc không gửi.
3. Các route nhạy cảm áp chính sách chặt hơn khi cần.
4. URL không mang credential, session ID hoặc dữ liệu cá nhân không cần thiết trong path/query.
5. Các liên kết và tài nguyên bên thứ ba có nhu cầu nhận referrer rõ ràng; dùng `referrerpolicy`/`rel="noreferrer"` khi cần.
6. Đã kiểm thử same-origin, cross-origin HTTPS và HTTPS → HTTP; phân biệt lỗi mixed content.
7. Đã kiểm tra redirect chain và URL cuối sau `Location`.
8. Không dùng `Referer` làm cơ chế xác thực/phân quyền; CSRF có giải pháp riêng.
9. Log/CDN/analytics không lưu nguyên Referer chứa secret khi không có nhu cầu.
10. Đã kiểm tra sự khác biệt giữa HTML response header, meta tag, element override và Fetch API.
11. Các browser/WebView được hỗ trợ cho kết quả đúng; HTTP client phía backend được đánh giá riêng.
12. Thay đổi chính sách được kiểm thử cùng cache, static content, error response và những tuyến do proxy phục vụ.

## 20. Tổng kết và tài liệu tham khảo

`Referer` cho biết thông tin về nguồn của một HTTP request mà user agent quyết định gửi đi; `Referrer-Policy` quy định **mức thông tin URL nguồn được phép tiết lộ** trong những ngữ cảnh tương ứng.

Ba kết luận cần ghi nhớ:

- **`strict-origin-when-cross-origin`**: same-origin có thể gửi full URL; cross-origin HTTPS gửi origin; HTTPS → HTTP không gửi referrer. Đây là chính sách mặc định phù hợp với nhiều trang thông thường.
- **`no-referrer`**: không gửi Referer, phù hợp khi cần giảm tối đa kênh tiết lộ này; **`same-origin`** giữ full URL chỉ cho same-origin.
- **Referrer-Policy không thay thế thiết kế URL an toàn, xác thực/phân quyền, CSRF token, CSP hay kiểm soát redirect**. Thông tin do ứng dụng chủ động đưa vào URL đích, header khác hoặc body vẫn có thể bị tiết lộ.

Tài liệu nền nên tham khảo:

- **W3C Referrer Policy:** định nghĩa chính sách, thuật toán tính referrer và cách khai báo trong HTTP/HTML.
- **MDN — Referrer-Policy:** cú pháp header, tám directive và ví dụ.
- **MDN — Referer request header:** trường request và nội dung mà user agent có thể gửi.
- **WHATWG Fetch Standard:** hành vi referrer trong Fetch và redirect.
- **WHATWG HTML Living Standard:** liên kết, phần tử nhúng, meta referrer và điều hướng.
- **RFC 9110 — HTTP Semantics:** ý nghĩa trường `Referer` và các quy tắc HTTP liên quan đến URL/redirect.
- **OWASP CSRF Prevention Cheat Sheet:** vai trò bổ sung của Origin/Referer trong kiểm tra nguồn request và giới hạn của việc dựa vào header.

**Câu hỏi chốt bài:** Nếu ứng dụng chỉ muốn CDN biết rằng ảnh được tải từ `https://portal.example.test`, nhưng không muốn tiết lộ `/orders/42?tab=details`, nên dùng chính sách gì? **`strict-origin-when-cross-origin`** là lựa chọn phù hợp cho request CDN khác origin qua HTTPS; nếu muốn không gửi bất kỳ Referer nào, chọn **`no-referrer`**.
