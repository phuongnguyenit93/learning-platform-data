# Chính sách cùng nguồn, CORS và quan hệ giữa trình duyệt với máy chủ

## 1. Vì sao cần hiểu cơ chế bảo mật của trình duyệt trước khi kiểm thử web?

Trong một ứng dụng web, mã JavaScript chạy trong **trình duyệt** tương tác với các máy chủ qua HTTP(S). Để bảo vệ dữ liệu của người dùng khi họ đồng thời mở nhiều trang web, trình duyệt áp dụng **chính sách cùng nguồn** (*Same-Origin Policy, SOP*). Khi ứng dụng cần gọi API đặt tại một nguồn khác, máy chủ API có thể dùng **CORS** (*Cross-Origin Resource Sharing*) để cho phép trình duyệt chia sẻ phản hồi trong những điều kiện được xác định rõ.

Đây là nền tảng quan trọng của chủ đề **DEVSECOPS_SAST_DAST**: người làm bảo mật phải phân biệt việc **máy chủ xử lý yêu cầu HTTP** với việc **trình duyệt cho JavaScript đọc phản hồi**. Nếu nhầm hai tầng này, một báo cáo DAST có thể bị diễn giải sai thành “không thể tấn công” hoặc “mọi origin đều lấy được dữ liệu”, trong khi hành vi thật phụ thuộc vào phương thức, cookie, xác thực, cấu hình CORS và chính sách trình duyệt.

Giả sử có hai hệ thống:

- Trang bán hàng chạy tại `https://shop.example.test`.
- API đơn hàng chạy tại `https://api.example.test`.

Người dùng đăng nhập trên trang bán hàng rồi bấm **Xem đơn hàng**. JavaScript của trang gửi `fetch()` đến API. Hai địa chỉ này **khác origin** dù dùng chung tên miền đăng ký `example.test`; vì vậy việc JavaScript đọc phản hồi chịu ràng buộc CORS. API vẫn phải **xác thực phiên và kiểm tra quyền sở hữu đơn hàng**. CORS không thay thế hai bước đó.

Sau bài này, người học có thể xác định origin/site của URL, dự đoán khi nào trình duyệt kiểm tra SOP và CORS, giải thích preflight và cookie, phân biệt CORS với CSRF/xác thực, đồng thời thiết kế phép kiểm chứng bằng **Semgrep, CodeQL, OWASP ZAP và kiểm thử thực tế trong trình duyệt**.

## 2. Nguồn (origin) là gì?

Một **origin** thường được xác định bằng bộ ba:

**`scheme` + `hostname` + `port`**.

Chỉ khi cả ba thành phần tương ứng giống nhau, hai URL HTTP(S) mới được xem là cùng origin. Đường dẫn, query string và fragment không tham gia xác định origin. Nếu không ghi port, trình duyệt dùng port mặc định của giao thức (`80` cho HTTP và `443` cho HTTPS).

Lấy `https://shop.example.test/products/12` làm URL gốc:

| URL cần so sánh | Cùng origin? | Giải thích |
|---|---|---|
| `https://shop.example.test/cart` | Có | Cùng HTTPS, hostname và port mặc định |
| `https://shop.example.test:443/cart` | Có | `:443` là port HTTPS mặc định |
| `https://shop.example.test:8443/cart` | Không | Khác port |
| `http://shop.example.test/cart` | Không | Khác scheme (`http`/`https`) |
| `https://api.example.test/orders` | Không | Khác hostname |
| `https://shop.example.test/cart?item=2` | Có | Khác path/query không làm đổi origin |

Trong JavaScript trình duyệt, `window.location.origin` trả về origin của trang hiện tại, ví dụ `https://shop.example.test`. Với các URL hoặc môi trường đặc biệt như `file:`, `data:` và tài liệu trong sandbox, nguồn có thể là **opaque origin**; không được tự suy ra quyền dựa trên quy tắc tên miền HTTP(S) thông thường.

### 2.1. Phân biệt *same-origin* và *same-site*

Hai thuật ngữ này phục vụ các cơ chế khác nhau:

- **Same-origin:** trùng scheme, hostname và port; là ranh giới quan trọng của SOP, truy cập DOM và nhiều API trình duyệt.
- **Same-site:** trong cách phân loại hiện đại, thường dựa vào **scheme** và **registrable domain** (tên miền đăng ký được, xác định theo Public Suffix List); port không quyết định site. Đây là khái niệm quan trọng khi đánh giá thuộc tính cookie `SameSite`.

Chẳng hạn, `https://shop.example.test` và `https://api.example.test` là **cross-origin nhưng same-site**. `https://shop.example.test` và `http://shop.example.test` được xem là **cross-site** theo mô hình *schemeful same-site*, dù hostname giống nhau. Hai địa chỉ `http://localhost:3000` và `http://localhost:5173` có origin khác nhau do port, song về mặt site thường được xem là cùng site nếu scheme trùng nhau.

**Hệ quả:** đặt cookie `SameSite=Lax` không tự động cho phép một lời gọi `fetch` từ origin này đọc phản hồi ở origin khác. Điều đó vẫn cần chính sách CORS hợp lệ nếu truy cập cross-origin. Ngược lại, CORS cho phép đọc phản hồi không có nghĩa cookie sẽ được gửi; cookie còn chịu ràng buộc bởi `SameSite`, `Secure`, domain/path và chính sách chặn cookie bên thứ ba.

## 3. SOP thực sự chặn những gì?

Mục đích cốt lõi của SOP là ngăn JavaScript của một origin **đọc hoặc thao tác dữ liệu riêng tư** thuộc origin khác khi không có cơ chế cho phép rõ ràng. Nếu không có SOP, một trang không đáng tin cậy mà người dùng vô tình mở có thể thử đọc nội dung tài khoản ngân hàng đang đăng nhập trong tab khác.

Tuy nhiên, **SOP không phải một lệnh cấm mọi giao tiếp cross-origin**. Cần phân biệt các loại tương tác:

| Hành động | Hành vi điển hình | Điều cần hiểu khi kiểm thử |
|---|---|---|
| JavaScript đọc DOM của iframe khác origin | Bị hạn chế bởi SOP | Chèn iframe không đồng nghĩa đọc được nội dung iframe |
| JavaScript `fetch()` tới API khác origin | Phản hồi chỉ được đưa cho mã trang nếu vượt qua kiểm tra CORS thích hợp | Server có thể đã nhận và xử lý yêu cầu dù mã trang không đọc được phản hồi |
| Nhúng ảnh, stylesheet, script hoặc điều hướng sang trang khác origin | Nhiều trường hợp được phép, tùy loại tài nguyên và chính sách bổ sung | Tải/nhúng được tài nguyên không có nghĩa đọc tùy ý nội dung của nó bằng JS |
| Gửi biểu mẫu HTML tới origin khác | Nói chung có thể gửi request/điều hướng | SOP/CORS đơn thuần không đủ chống CSRF |
| Truy cập `localStorage` của origin khác | Không được chia sẻ trực tiếp qua origin | Đặt chung origin cho các ứng dụng không tin cậy làm tăng nguy cơ ảnh hưởng lẫn nhau |
| Gọi API từ `curl`, Postman hoặc backend khác | Không chịu cơ chế chặn CORS của trình duyệt | Máy chủ phải tự xác thực, phân quyền và kiểm soát dữ liệu |

Các chính sách khác như **Content Security Policy (CSP)**, `frame-ancestors`, `Cross-Origin-Resource-Policy`, `Cross-Origin-Opener-Policy` và `Cross-Origin-Embedder-Policy` có thể bổ sung hạn chế khi nhúng hoặc cô lập nội dung. Không nên gọi tất cả các vấn đề liên quan đến iframe, ảnh, cookie hay script là “lỗi CORS”.

### 3.1. Minh họa ranh giới trình duyệt – máy chủ

```mermaid
sequenceDiagram
    participant JS as JavaScript tại shop.example.test
    participant Browser as Trình duyệt
    participant API as API tại api.example.test
    JS->>Browser: fetch("https://api.example.test/orders")
    Browser->>API: HTTP request + Origin: https://shop.example.test
    API->>API: Xác thực và kiểm tra quyền truy cập
    API-->>Browser: HTTP response + các CORS headers
    Browser->>Browser: Kiểm tra chính sách CORS và credentials
    alt Chính sách cho phép
        Browser-->>JS: Trả response để JavaScript xử lý
    else Chính sách không cho phép
        Browser-->>JS: Báo lỗi truy cập cross-origin
    end
```

Điểm cần nhớ: trong nhánh bị chặn, **máy chủ vẫn có thể đã xử lý HTTP request**. JavaScript nhận lỗi CORS không chứng minh phía server đã từ chối hành động, càng không chứng minh dữ liệu đã được bảo vệ bởi kiểm tra quyền truy cập.

## 4. CORS là gì và ai thực thi chính sách?

**CORS** là cơ chế dựa trên các HTTP response header để máy chủ chỉ định origin nào được trình duyệt cho phép truy cập phản hồi qua những API chịu kiểm soát CORS. **Máy chủ phát biểu chính sách**, còn **trình duyệt kiểm tra và thực thi** chính sách đó đối với JavaScript.

Trong một cross-origin request từ `https://shop.example.test`, trình duyệt có thể thêm request header:

```http
Origin: https://shop.example.test
```

Nếu API cho phép origin này, phản hồi có thể chứa:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Content-Type: application/json

{"orders": []}
```

`Access-Control-Allow-Origin` (ACAO) cho biết origin được phép đọc phản hồi. Giá trị thông dụng là **một origin cụ thể** hoặc `*` cho các phản hồi công khai phù hợp với yêu cầu **không dùng credentials**. Không thể liệt kê nhiều origin trong một giá trị ACAO bằng dấu phẩy. Khi máy chủ lựa chọn ACAO dựa trên `Origin` đầu vào, `Vary: Origin` giúp cache phân biệt các biến thể và giảm nguy cơ phục vụ nhầm chính sách cho origin khác.

### 4.1. Những header CORS thường gặp

| Header | Bên gửi | Ý nghĩa chính |
|---|---|---|
| `Origin` | Trình duyệt → server | Origin của nơi tạo request (hoặc giá trị đặc biệt như `null` trong một số ngữ cảnh) |
| `Access-Control-Allow-Origin` | Server → trình duyệt | Origin được phép đọc phản hồi hoặc `*` trong trường hợp thích hợp |
| `Access-Control-Allow-Credentials` | Server → trình duyệt | `true` cho phép hiển thị phản hồi của credentialed CORS request khi các điều kiện khác đạt |
| `Access-Control-Allow-Methods` | Server → trình duyệt | Phương thức được chấp thuận trong phản hồi preflight |
| `Access-Control-Allow-Headers` | Server → trình duyệt | Request header được chấp thuận trong phản hồi preflight |
| `Access-Control-Expose-Headers` | Server → trình duyệt | Các response header bổ sung mà JavaScript được phép đọc |
| `Access-Control-Max-Age` | Server → trình duyệt | Gợi ý thời gian cache kết quả preflight, có thể bị giới hạn bởi browser |
| `Access-Control-Request-Method` | Trình duyệt → server | Phương thức của request thực tế được hỏi trong preflight |
| `Access-Control-Request-Headers` | Trình duyệt → server | Các request header không thuộc diện cho phép mặc định cần được chấp thuận |
| `Vary: Origin` | Server → cache/browser | Phản hồi có thể thay đổi theo request header `Origin` |

`Access-Control-Allow-Headers` và `Access-Control-Expose-Headers` giải quyết **hai hướng khác nhau**: cái đầu cho phép **gửi request header**, cái sau cho phép **JavaScript đọc response header**. Ví dụ, muốn đọc `X-Request-Id` từ phản hồi cross-origin, API có thể thêm `Access-Control-Expose-Headers: X-Request-Id`.

### 4.2. Quyền đọc phản hồi khác quyền truy cập tài nguyên

Một API có thể trả:

```http
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Credentials: true
```

Nhưng điều đó **không xác nhận người gọi là khách hàng hợp lệ**. Phía server vẫn phải kiểm tra token/session, role, tenant và quyền sở hữu theo nghiệp vụ. Người dùng hoặc chương trình ngoài trình duyệt có thể tạo request HTTP mà không bị cơ chế chặn CORS của browser áp dụng. Vì vậy, không được dùng `Origin` làm bằng chứng xác thực danh tính người dùng.

## 5. Request đơn giản và cơ chế preflight

Không phải cross-origin request nào cũng được gửi một `OPTIONS` request trước. Với các request thỏa điều kiện **CORS-safelisted** (thường gọi không chính thức là *simple request*), trình duyệt có thể gửi request thực tế luôn, rồi kiểm tra response CORS trước khi cho JavaScript đọc kết quả. Một số điều kiện điển hình là phương thức `GET`, `HEAD`, `POST` với những request header/content type nằm trong tập được cho phép mặc định; các điều kiện chi tiết do chuẩn Fetch quy định.

Với request cần kiểm tra trước, trình duyệt gửi **preflight** bằng phương thức `OPTIONS`, thông báo phương thức và các header dự định sử dụng. Chẳng hạn một `POST` gửi JSON và `Authorization` từ trang bán hàng đến API:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Một phản hồi cho phép thích hợp là:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
```

Nếu preflight đạt, browser **mới tiếp tục gửi request thực tế**. Nếu preflight không đạt, request thực tế thuộc luồng đó không được trình duyệt gửi. Ngược lại, với một request đủ điều kiện gửi trực tiếp, việc không thể đọc response **không ngăn request đã tới server**, kể cả request đó có tác dụng thay đổi trạng thái. Đây là lý do CORS không thể được xem là cơ chế chống CSRF tổng quát.

```mermaid
sequenceDiagram
    participant App as Frontend JS
    participant Browser as Browser
    participant API as Backend API
    App->>Browser: fetch POST JSON + Authorization
    Browser->>API: OPTIONS preflight (Origin, method, headers)
    API-->>Browser: 204 + CORS allow headers
    alt Preflight được cho phép
        Browser->>API: POST thực tế + xác thực
        API->>API: Kiểm tra quyền và nghiệp vụ
        API-->>Browser: Response + CORS headers
        Browser-->>App: Response nếu CORS hợp lệ
    else Preflight không đạt
        Browser-->>App: Báo lỗi CORS; không gửi POST thực tế
    end
```

**Không được dùng “có preflight” làm điều kiện bảo mật đủ.** Cấu hình sai có thể cho phép origin ngoài danh sách; client ngoài browser có thể gọi API trực tiếp; một số request không cần preflight; và preflight không xác minh người dùng có quyền tác động vào tài nguyên hay không.

## 6. Credentials, cookie, SameSite và CSRF

### 6.1. `fetch` có credentials nghĩa là gì?

Trong JavaScript, `fetch()` dùng `credentials: "same-origin"` làm giá trị mặc định. Khi gọi API **cross-origin** và cần gửi cookie hoặc dùng cơ chế phiên phù hợp, thường phải đặt `credentials: "include"`:

```js
const response = await fetch('https://api.example.test/api/orders', {
  method: 'GET',
  credentials: 'include',
});

if (!response.ok) {
  throw new Error(`HTTP ${response.status}`);
}

const orders = await response.json();
```

Để JavaScript nhận được phản hồi từ request có credentials qua CORS, server phải cho phép **origin cụ thể** và trả `Access-Control-Allow-Credentials: true`. Không dùng `Access-Control-Allow-Origin: *` cho trường hợp này: trình duyệt sẽ không cho JavaScript truy cập phản hồi credentialed request khi ACAO là wildcard. Việc `credentials: "include"` cũng **không bảo đảm cookie thực sự được gửi**; browser còn áp dụng thuộc tính cookie, chính sách chống theo dõi và quy tắc chặn cookie của bên thứ ba.

### 6.2. Cookie phải được kiểm tra tách biệt

Ví dụ cookie phiên từ một dịch vụ HTTPS:

```http
Set-Cookie: sid=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

- **`Secure`**: giới hạn việc gửi cookie qua kết nối an toàn trong các điều kiện áp dụng; đây là cấu hình cần thiết cho cookie phiên production trên HTTPS.
- **`HttpOnly`**: không cho JavaScript thông thường đọc giá trị cookie qua `document.cookie`, nhưng không vô hiệu hóa tác động của mọi XSS.
- **`SameSite`**: giúp điều chỉnh khi nào cookie được gửi theo bối cảnh site của request. `Lax`/`Strict` thường hạn chế gửi trong một số ngữ cảnh cross-site, trong khi `SameSite=None` cần đi cùng `Secure` để hoạt động theo chính sách hiện đại.
- **`Domain` và `Path`**: giới hạn phạm vi cookie được gửi; không tự trở thành cơ chế phân quyền.

Vì `https://shop.example.test` và `https://api.example.test` là **same-site nhưng cross-origin**, cookie `SameSite=Lax` vẫn có thể được gửi tới API nếu phạm vi cookie và các điều kiện khác phù hợp. Nếu frontend và API thực sự **cross-site**, cookie bên thứ ba có thể bị hạn chế hoặc chặn, kể cả khi CORS cho phép. Kiểm thử cần dùng trình duyệt và cấu hình thực tế dự kiến, không chỉ xem HTTP header ở server.

### 6.3. CORS không thay thế phòng chống CSRF

**CSRF** (*Cross-Site Request Forgery*) là tình huống trang ngoài ý muốn khiến trình duyệt của người đã đăng nhập gửi một hành động tới dịch vụ tin cậy; trình duyệt có thể tự đính kèm cookie phù hợp. Dù trang tấn công **không đọc được phản hồi** do SOP/CORS, hành động thay đổi dữ liệu vẫn có khả năng được máy chủ xử lý.

Biện pháp phòng ngừa thường kết hợp, tùy kiến trúc:

- Dùng **CSRF token** đủ mạnh và kiểm tra phía server cho thao tác thay đổi trạng thái nếu xác thực dựa trên cookie.
- Chọn `SameSite` theo luồng sử dụng thực tế và hiểu rõ giới hạn của nó; đừng xem đây là lớp bảo vệ duy nhất cho mọi trường hợp.
- Kiểm tra `Origin`/`Referer` cho các thao tác nhạy cảm như lớp phòng vệ bổ sung, đồng thời quy định cách xử lý request thiếu những header này.
- Không dùng `GET` để thay đổi trạng thái quan trọng; dùng kiểm tra xác thực/phân quyền phía server cho mọi phương thức.
- Có giới hạn và xác nhận riêng cho thao tác nhạy cảm như thay đổi email, chuyển tiền, quản lý phương thức thanh toán.

Nếu ứng dụng dùng `Authorization: Bearer ...` do code frontend chủ động gắn thay cho cookie tự gửi, bề mặt CSRF có thể khác, nhưng hệ thống vẫn phải đánh giá **XSS, lưu token, CORS, phân quyền và cách gửi credentials thực tế**. Không đánh đồng mọi kiến trúc xác thực.

## 7. Cấu hình CORS đúng cách ở backend

Đội backend thường cần lựa chọn giữa **một origin cố định** và **allowlist nhiều origin tin cậy**. Với API dùng cookie hoặc thông tin nhạy cảm, nên chỉ cho phép những origin đã xác định bằng cấu hình, so sánh đầy đủ scheme/hostname/port thay vì dùng kiểm tra chuỗi lỏng lẻo.

Ví dụ middleware Express minh họa cách chỉ cấp CORS cho `https://shop.example.test` (giả sử dự án đã cài `express`):

```js
import express from 'express';

const app = express();
const trustedOrigins = new Set(['https://shop.example.test']);

app.use((req, res, next) => {
  // Phản hồi có thể thay đổi theo Origin; cache cần phân biệt.
  res.vary('Origin');

  const origin = req.get('Origin');
  if (!origin || !trustedOrigins.has(origin)) {
    return next(); // Không cấp quyền đọc qua CORS cho origin khác.
  }

  res.set('Access-Control-Allow-Origin', origin);
  res.set('Access-Control-Allow-Credentials', 'true');

  if (req.method === 'OPTIONS' &&
      req.get('Access-Control-Request-Method')) {
    res.set('Access-Control-Allow-Methods', 'GET, POST');
    res.set('Access-Control-Allow-Headers',
      'Authorization, Content-Type, X-CSRF-Token');
    res.set('Access-Control-Max-Age', '600');
    return res.sendStatus(204);
  }

  return next();
});

// Các route thật phải xác thực, phân quyền và xử lý CSRF theo thiết kế.
app.get('/api/orders', authenticate, authorizeOrders, listOrders);
```

Đây là **đoạn minh họa middleware CORS**, không phải server chạy được độc lập: `authenticate`, `authorizeOrders`, `listOrders` cần được triển khai trong ứng dụng. Trong hệ thống thật, hãy giới hạn preflight theo route/method/header được dùng, quản lý allowlist theo từng môi trường và kiểm tra toàn bộ middleware, reverse proxy, CDN cũng như cache. Việc “không trả ACAO” **không làm backend tự động từ chối request**; endpoint vẫn cần xác thực, phân quyền và kiểm soát trạng thái như bình thường.

### 7.1. Những lỗi cấu hình dễ gây hiểu nhầm

| Cấu hình/hành vi | Vấn đề | Cách tiếp cận |
|---|---|---|
| Phản chiếu mọi `Origin` rồi trả `Access-Control-Allow-Credentials: true` | Có thể cho website không tin cậy đọc phản hồi mang thông tin phiên nếu browser gửi credentials | Chỉ cho phép allowlist tin cậy, kiểm tra quyền truy cập phía server |
| `Access-Control-Allow-Origin: *` với credentialed request | Browser không cho JavaScript đọc phản hồi vì điều kiện CORS không hợp lệ | Dùng origin cụ thể khi thực sự cần credentials; không cố “bật mọi quyền” |
| Chỉ kiểm tra `origin.endsWith('example.test')` | Có thể chấp nhận tên miền giả nếu kiểm tra ranh giới chuỗi sai | Chuẩn hóa và so khớp origin chính xác, review quy tắc subdomain |
| Tự động chấp nhận `Origin: null` | Mở quyền cho những ngữ cảnh có opaque origin như sandbox/file trong một số trường hợp | Không cho phép `null` trừ khi có yêu cầu và phân tích rủi ro riêng |
| Không xử lý `OPTIONS` hoặc thiếu allow-method/header | Preflight thất bại dù API thực tế có thể hỗ trợ phương thức | Khai báo rõ danh sách method/header cần thiết và test preflight |
| Quên `Vary: Origin` khi trả ACAO động | Cache dùng chung có thể phục vụ nhầm biến thể phản hồi | Cấu hình cache theo `Origin`; kiểm tra cả CDN/reverse proxy |
| Bật CORS rộng vì xem đây là cơ chế xác thực | Dữ liệu có nguy cơ bị đọc bởi origin không mong muốn; API vẫn có thể bị gọi trực tiếp | Tách riêng chính sách chia sẻ phản hồi và kiểm tra identity/authorization |
| CORS trên ứng dụng khác CORS ở proxy | Header trùng, xung đột hoặc bị ghi đè khó chẩn đoán | Kiểm tra HTTP response cuối cùng qua đúng đường đi thực tế |

**Không phải mọi giá trị ACAO `*` đều là lỗ hổng nghiêm trọng**: với tài nguyên công khai, không sử dụng credentials và chủ đích chia sẻ dữ liệu, wildcard có thể phù hợp. Đánh giá nguy cơ phải dựa trên **loại dữ liệu, cơ chế credentials, khả năng đọc bằng browser và bối cảnh xác thực**.

## 8. Quy trình đọc và kiểm chứng CORS với trình duyệt và HTTP client

### 8.1. Xây dựng kịch bản kiểm thử có thể tái hiện

Giả sử hợp đồng ứng dụng quy định chỉ frontend `https://shop.example.test` được đọc API `https://api.example.test/api/orders` qua trình duyệt; API yêu cầu phiên hợp lệ và từ chối truy cập đơn hàng của tài khoản khác. Đặt một **ma trận kiểm chứng**:

| ID | Người gọi, trạng thái | Oracle cần kiểm tra | Phương pháp |
|---|---|---|---|
| `CORS-01` | Browser ở `https://shop.example.test`, tài khoản hợp lệ | JavaScript đọc được phản hồi phù hợp quyền; ACAO khớp origin, ACAC đúng nếu dùng cookie | Browser automation + kiểm tra Network |
| `CORS-02` | Browser ở origin ngoài danh sách | JavaScript không đọc được dữ liệu nhạy cảm qua CORS | Browser test từ origin thử nghiệm khác |
| `CORS-03` | Preflight cho `POST` JSON + `Authorization` từ origin hợp lệ | `OPTIONS` có ACAM/ACAH cho đúng phương thức/header; request thực tế gửi được nếu có quyền | HTTP header test + browser |
| `CORS-04` | Preflight từ origin ngoài danh sách | Không có phản hồi CORS cho phép origin lạ; browser không tiếp tục request cần preflight | HTTP header test + browser |
| `AUTH-01` | Request không có token hoặc token sai | Backend từ chối theo hợp đồng API dù có/không có Origin header | API integration test, HTTP client |
| `AUTHZ-02` | Tài khoản A truy cập đơn của B | Backend từ chối và không trả dữ liệu B | API integration test với hai account |
| `CSRF-01` | Request thay đổi trạng thái với cookie, thiếu/sai CSRF token | Backend từ chối theo chính sách CSRF của ứng dụng | API/browser test có trạng thái xác định |

Mỗi ca cần ghi rõ **URL, môi trường, phiên bản build, cookie/credential mode, account và dữ liệu giả, status/header mong đợi, response thực tế**. Nếu không thể tái hiện yêu cầu trong browser hoặc không có tài khoản kiểm thử, ghi `BLOCKED`/`NEEDS_REVIEW`, không tự tính là `PASS`.

### 8.2. Kiểm tra header bằng `curl`

Một lệnh để xem chính sách CORS trả cho request thông thường từ origin được phép:

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Origin: https://shop.example.test'
```

Một lệnh mô phỏng **request preflight**:

```bash
curl -i -X OPTIONS 'https://api.example.test/api/orders' \
  -H 'Origin: https://shop.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Đối chiếu với origin ngoài allowlist:

```bash
curl -i -X OPTIONS 'https://api.example.test/api/orders' \
  -H 'Origin: https://untrusted.example.invalid' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Các tên miền và URL trên là **địa chỉ minh họa**, không phải mục tiêu quét đang hoạt động. Thay bằng endpoint staging **được phép kiểm thử** của dự án. `curl` có thể gửi `Origin` tùy ý và **không thực thi CORS như trình duyệt**; chỉ dùng nó để kiểm tra header/trạng thái server. Đặc biệt, một kết quả HTTP `200` từ `curl` không chứng minh JavaScript cross-origin sẽ đọc được response, còn `401` vì không có phiên là điều bình thường đối với endpoint yêu cầu xác thực.

### 8.3. Quan sát trong Developer Tools của trình duyệt

Trên frontend thử nghiệm hợp lệ, mở tab **Network** và xem request thực tế:

1. Xác nhận **origin của trang** và địa chỉ API, kiểm tra có thật sự cross-origin không.
2. Tìm request `OPTIONS` nếu có và đọc `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`.
3. Kiểm tra response preflight: ACAO, ACAM, ACAH, ACAC, status và trường hợp cache preflight.
4. Kiểm tra request thực tế có được gửi không; đối chiếu `Cookie`/`Authorization` trong phạm vi quyền xem hợp lệ.
5. Đọc phản hồi thực tế và thông báo Console; phân biệt **lỗi CORS**, **HTTP 401/403**, lỗi mạng/TLS và lỗi JavaScript.
6. Lặp lại với frontend origin ngoài allowlist, cookie/session khác, và tài khoản thiếu quyền.

Đừng kết luận backend chưa thực thi hành động chỉ vì `fetch()` trả `TypeError: Failed to fetch`: trình duyệt có thể chặn JavaScript nhận phản hồi, trong khi request đã đến server. Đối với thao tác thay đổi trạng thái, kiểm tra **dữ liệu trước/sau và log phía server** với tài khoản thử, tránh thực hiện trên hệ thống có dữ liệu thật.

## 9. Vai trò của SAST, DAST và kiểm thử browser trong DevSecOps

### 9.1. SAST: tìm dấu hiệu cấu hình CORS có rủi ro trong mã

**Semgrep** và **CodeQL** có thể hỗ trợ tìm những mẫu cần rà soát như:

- Middleware luôn phản chiếu `Origin` và bật `Access-Control-Allow-Credentials`.
- Cấu hình chấp nhận wildcard/regex lỏng lẻo tại endpoint dùng cookie hoặc dữ liệu riêng tư.
- Cấu hình CORS bị nhân đôi hoặc khác biệt giữa môi trường mà mã nguồn có thể quan sát được.
- Logic phân quyền hoặc validation yếu trong các endpoint mà CORS cho phép frontend truy cập.

Ví dụ chạy Semgrep trong phạm vi repository với bộ quy tắc được chọn:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

`--config auto` là ví dụ bước khởi đầu, **không bảo đảm** đã có rule phát hiện mọi lỗi CORS hay auth. Đội dự án nên dùng rule phù hợp với framework, cấu hình đã quản lý và quy tắc nội bộ khi cần. Một cảnh báo tĩnh về `Access-Control-Allow-Origin: *` cần xem **route, loại phản hồi, credentials và phạm vi dữ liệu** trước khi quyết định severity. CodeQL có thể hỗ trợ phân tích luồng hoặc mẫu mã phù hợp với ngôn ngữ và query được cấu hình; khả năng phát hiện cũng không bao phủ mọi cấu hình reverse proxy/CDN.

### 9.2. DAST: kiểm tra phản hồi HTTP thực tế trên staging

**OWASP ZAP** có thể thu thập các header HTTP và nêu cảnh báo liên quan đến cấu hình web/API. Với CORS, DAST giúp kiểm tra **phản hồi thực tế sau proxy**, hỗ trợ phát hiện trường hợp chính sách quá rộng, thiếu header hoặc bất nhất giữa endpoint. Tuy nhiên, công cụ gửi request HTTP **không tự động chứng minh mọi hành vi thực thi CORS trong browser**; cần bổ sung browser automation cho những kết luận phụ thuộc vào SOP, cookie và chính sách của trình duyệt.

Một lệnh ZAP Baseline minh họa trên Docker, chỉ dùng với staging đã được cho phép:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://api.example.test -r zap-report.html
```

Baseline Scan chủ yếu dựa vào khám phá và phân tích thụ động. Nó **không thay thế** ca kiểm thử phân quyền có hai tài khoản hoặc kiểm thử CORS trong browser từ origin hợp lệ/không hợp lệ. Nếu endpoint chỉ xuất hiện qua OpenAPI hoặc yêu cầu login, cần cấu hình context, xác thực và phạm vi; không quy kết “không có alert” là “không có rủi ro”. Quét chủ động chỉ nên chạy trong môi trường, tốc độ và phạm vi đã được chủ sở hữu cho phép.

### 9.3. Vì sao phải kết hợp phương pháp?

| Câu hỏi bảo mật | Kỹ thuật phù hợp | Giới hạn nếu dùng riêng |
|---|---|---|
| Middleware có phản chiếu bất kỳ `Origin` nào không? | SAST + review cấu hình | Không thấy hết header có thể bị proxy ghi đè |
| API staging trả CORS header nào? | DAST/HTTP test | Chưa biết browser có chấp nhận credentialed response không |
| Website lạ có đọc được dữ liệu nhạy cảm khi người dùng đăng nhập không? | Browser test có kiểm soát, DAST hỗ trợ | Cần phiên, cookie và chính sách trình duyệt đúng thực tế |
| Backend có từ chối tài khoản thiếu quyền không? | API integration test, review authz | CORS không kiểm tra quyền sở hữu |
| Biểu mẫu cross-site có thể gây thay đổi trạng thái không? | CSRF browser/API test | SOP chặn đọc phản hồi không ngăn toàn bộ request |
| Lỗ hổng có nằm trong mã hay trong proxy/CDN? | SAST + DAST + review triển khai | Cần đối chiếu commit, artifact, config và environment |

## 10. Đưa các phép kiểm CORS và SOP vào CI/CD

Trong pipeline DevSecOps, nên tập trung vào **tiêu chí kiểm chứng được**, không chỉ số lượng cảnh báo:

| Giai đoạn | Phép kiểm | Điều kiện để đánh giá |
|---|---|---|
| Pull request | SAST cho middleware CORS, xác thực, phân quyền; code review thay đổi allowlist | Phát hiện mới có mức ưu tiên theo chính sách được triage |
| Build / integration | Unit test cấu hình allowlist; API test với và không có token | Các tiêu chí xác thực/phân quyền bắt buộc có kết quả hợp lệ |
| Sau deploy staging | HTTP test kiểm tra ACAO/ACAC/OPTIONS/Vary ở các endpoint trong danh sách | Header phản ánh chính sách cho origin được phép và bị từ chối |
| End-to-end staging | Browser automation từ origin tin cậy và không tin cậy; thử cookie/session | JavaScript chỉ đọc dữ liệu được cấp phép, stateful action tuân auth/CSRF |
| Theo lịch | ZAP, kiểm tra proxy/CDN, rà soát endpoint mới | Có báo cáo gắn bản build và xử lý phát hiện theo mức rủi ro |

Ví dụ một tập **acceptance criteria** cho ứng dụng minh họa:

- `CORS-ALLOW-01`: endpoint riêng tư chỉ trả ACAO khớp các origin được phê duyệt trong staging; không phản chiếu origin ngoài danh sách.
- `CORS-CRED-02`: với luồng cookie được cho phép, phản hồi có ACAO cụ thể và `Access-Control-Allow-Credentials: true`; không trả wildcard cùng chính sách credentialed.
- `CORS-PREFLIGHT-03`: `OPTIONS` với method/header thuộc hợp đồng API từ origin hợp lệ có phản hồi cho phép phù hợp; origin bị từ chối không được browser gửi request thực tế cần preflight.
- `AUTHZ-04`: khách hàng A không thể đọc hoặc sửa đơn hàng B qua HTTP client **dù** có tự đặt `Origin: https://shop.example.test`.
- `CSRF-05`: nếu dịch vụ dùng session cookie và có hành động thay đổi trạng thái, các ca thiếu/sai CSRF token bị từ chối theo chính sách và không thay đổi dữ liệu.
- `CACHE-06`: với ACAO động, phản hồi qua CDN/proxy có `Vary: Origin` hoặc cơ chế cache tương đương đã được kiểm chứng, không phục vụ nhầm biến thể cho origin khác.

Mỗi kết quả cần lưu **criterion ID, commit SHA, URL staging, cấu hình origin, loại browser/version khi liên quan, phương thức, trạng thái phiên, request/response được che secret và link artifact**. Nếu thiếu môi trường thử, thiếu tài khoản hoặc không chạy được browser test, hãy ghi `BLOCKED` và đưa vào quyết định phát hành, thay vì gọi là `PASS`.

### 10.1. Phân loại kết quả và xử lý cảnh báo sai

Một kết quả CORS nên được xếp theo **bằng chứng và tác động thực tế**:

1. **Đã xác nhận (FAIL):** origin ngoài allowlist có thể đọc phản hồi nhạy cảm của phiên trong browser thử nghiệm, hoặc server có thể bị thao tác vượt quyền theo ca kiểm thử.
2. **Có cấu hình đáng rà soát (NEEDS_REVIEW):** DAST thấy ACAO rộng hoặc phản chiếu origin, nhưng chưa xác định dữ liệu có nhạy cảm, credentials có đi kèm và browser thực sự truy cập được hay không.
3. **Cảnh báo sai (FALSE_POSITIVE):** rule/alert giả định endpoint có dữ liệu riêng tư, trong khi endpoint chỉ phục vụ tài nguyên công khai theo thiết kế và bằng chứng xác nhận không có tác động đã nêu.
4. **Không chạy được (BLOCKED):** môi trường preview lỗi TLS, cookie thử không hoạt động hoặc không có role phù hợp; phải sửa điều kiện test rồi chạy lại.
5. **Đã khắc phục (FIXED/RETESTED):** có commit/config thay đổi, retest trên bản build tương ứng, cùng regression test để tránh tái phát.

Nếu suppress cảnh báo sai, giới hạn theo **rule, endpoint và lý do**, nêu người phê duyệt cùng thời điểm đánh giá lại. Không tắt toàn bộ cảnh báo CORS để đạt chỉ số build xanh. Ngược lại, khi HTTP client báo `200` và DAST gắn nhãn “CORS misconfiguration”, cần xác minh bằng **trình duyệt từ origin không tin cậy và phiên thử** trước khi kết luận có thể đọc dữ liệu. Đây là bước giảm cả cảnh báo sai lẫn việc bỏ sót lỗ hổng.

## 11. Tình huống thực hành: API đơn hàng và CORS trên staging

Một nhóm phát triển có hai miền `https://shop.example.test` và `https://api.example.test`. Người phát triển phản ánh frontend lỗi khi gọi `/api/orders` nhưng `curl` vẫn trả JSON. Trong tab Network, frontend gửi `POST` JSON với `Authorization`; server trả `200` cho GET không có tài khoản thử, nhưng preflight `OPTIONS` lại thiếu `Access-Control-Allow-Headers`.

**Bài toán 1 — Chẩn đoán luồng HTTP:** Hãy xác định vì sao `curl` không thể chứng minh CORS hoạt động, vì sao `POST` JSON cần kiểm tra preflight trong trường hợp này và bước nào sẽ chặn frontend tiếp tục gửi request thực tế.

**Bài toán 2 — Đặt tiêu chí:** Viết các ca kiểm thử cho origin hợp lệ, origin lạ, tài khoản chưa đăng nhập và tài khoản truy cập đơn hàng của người khác. Mỗi ca cần chỉ ra status/header và dữ liệu mong đợi. Không dùng một câu “chỉ cần CORS đúng là đủ” làm kết luận.

**Bài toán 3 — Triage:** Một bản quét ZAP đánh dấu wildcard ACAO ở endpoint `/public/catalog`, trong khi `/api/orders` chỉ cấp origin tin cậy. Hãy phân tích xem catalog có dữ liệu nhạy cảm và cần credentials hay không trước khi quyết định wildcard là lỗi hay chủ đích công khai.

**Gợi ý lời giải:**

1. Xác định **origin frontend** và API, kiểm tra `OPTIONS` với method/header thực tế; thêm cấu hình cho phép header cần thiết **chỉ với origin tin cậy**. Kiểm tra lại bằng browser, không chỉ `curl`.
2. Tách bộ tiêu chí **CORS cho phép đọc** khỏi bộ tiêu chí **backend xác thực/phân quyền**; dùng ít nhất hai tài khoản thử và hai đơn hàng riêng biệt.
3. Đánh giá wildcard theo **mức nhạy cảm, cách cache và nhu cầu đọc cross-origin của tài nguyên công khai**. Ghi rõ lý do nếu cảnh báo là false positive.
4. Đưa ca test vào pipeline staging và lưu bằng chứng gắn build; nếu proxy/CDN can thiệp header, kiểm tra phản hồi cuối cùng qua đúng hostname công khai.

## 12. Checklist ghi nhớ

- [ ] Xác định đúng `scheme`, `hostname`, `port`; phân biệt **same-origin** với **same-site**.
- [ ] Hiểu SOP chủ yếu hạn chế việc **đọc/tương tác giữa các origin**, không chặn mọi HTTP request.
- [ ] Phân biệt **request đã tới server** với **JavaScript được quyền đọc response**.
- [ ] Kiểm tra `Origin`, `Access-Control-Allow-Origin`, preflight method/header, credentials và `Vary: Origin` khi thích hợp.
- [ ] Không dùng CORS thay cho **xác thực, phân quyền, kiểm tra CSRF và validation**.
- [ ] Khi cần cookie cross-origin, xem cả `fetch.credentials`, `SameSite`, `Secure`, phạm vi cookie và chính sách browser.
- [ ] Không suy ra “browser cho phép” từ `curl`, cũng không suy ra “API an toàn” từ một lượt quét ZAP không báo lỗi.
- [ ] Dùng Semgrep/CodeQL cho mã và cấu hình có thể phân tích; dùng ZAP/HTTP test cho response thực tế; bổ sung browser test và ca phân quyền.
- [ ] Lưu bằng chứng với bản build, origin, vai trò, dữ liệu thử và tiêu chí kỳ vọng; triage cảnh báo theo tác động thật.

## 13. Tổng kết

**SOP** xác lập ranh giới bảo mật giữa các origin trong trình duyệt; **CORS** là cách máy chủ khai báo một phần quyền chia sẻ phản hồi cross-origin để trình duyệt thực thi. Cả hai cơ chế phục vụ một mục tiêu khác với **xác thực người dùng và phân quyền tài nguyên** của server. Nắm vững mối quan hệ đó giúp tránh hiểu sai cả lỗi CORS và kết quả quét bảo mật.

Trong DevSecOps, hãy gắn mỗi giả định với một phép kiểm có thể tái hiện: **SAST** tìm cấu hình hoặc đường đi mã có rủi ro, **DAST** kiểm tra phản hồi HTTP thực tế, **browser test** xác minh chính sách trình duyệt, còn **API integration test** chứng minh phía server bảo vệ dữ liệu và hành động đúng quyền. Những phép kiểm bổ sung cho nhau và tạo ra bằng chứng có ý nghĩa để xử lý cảnh báo sai, sửa nguyên nhân và đưa tiêu chí bảo mật vào CI/CD.
