# Preflight method, header và cache

Cross-Origin Resource Sharing (CORS) là cơ chế browser dùng để quyết định JavaScript từ một origin có được phép đọc response của request cross-origin hay không. Với một số request, browser gửi một request kiểm tra trước gọi là **preflight** bằng method `OPTIONS`. Preflight mô tả method và các request header mà request thật dự định sử dụng; server trả lời bằng các header `Access-Control-Allow-*` để cho biết policy có cho phép request đó hay không.

Preflight không phải một bước xác thực người dùng và không thay thế authorization hoặc CSRF protection. Nó là một phần của cơ chế bảo vệ same-origin policy trong browser. Nếu server cấu hình method, header, credentials hoặc cache không chính xác, browser có thể chặn request hợp lệ, hoặc policy CORS có thể mở rộng quyền đọc response ngoài dự kiến.

**Preflight method, header và cache** cần được thiết kế như một hợp đồng rõ ràng: chỉ cho phép method và request header cần thiết, xử lý credential theo origin cụ thể, trả response `OPTIONS` không redirect và đặt thời gian cache phù hợp. Các response thực tế cũng phải mang CORS headers tương ứng; preflight thành công chỉ cho browser biết có thể gửi request thật.

## 1. Khi nào browser gửi preflight?

Không phải mọi request cross-origin đều có preflight. Browser thường gửi preflight khi request không thuộc nhóm CORS-safelisted request. Những yếu tố thường khiến preflight xuất hiện gồm:

- Method không nằm trong nhóm safelisted: `PUT`, `PATCH`, `DELETE` hoặc method tùy chỉnh.
- Có request header không safelisted, ví dụ `Authorization`, `X-Request-ID`, `X-CSRF-Token` hoặc header ứng dụng tự định nghĩa.
- `Content-Type` có media type không thuộc nhóm safelisted, ví dụ `application/json`.
- Giá trị hoặc tổ hợp request header không đáp ứng các điều kiện safelist của Fetch/CORS.

Các method safelisted cơ bản là `GET`, `HEAD` và `POST`. Một request `POST` với `Content-Type: application/json` vẫn thường cần preflight vì media type này không thuộc nhóm content type safelisted. Tương tự, `POST` có `Authorization` hoặc `X-CSRF-Token` sẽ cần preflight do request header đó không safelisted.

### 1.1. Request header safelist không phải allowlist ứng dụng

Nhóm request header safelisted thường gồm `Accept`, `Accept-Language`, `Content-Language`, `Content-Type` với một số media type giới hạn và `Range` trong dạng single-range được quy định. Với `Content-Type`, các media type cơ bản là:

- `application/x-www-form-urlencoded`
- `multipart/form-data`
- `text/plain`

Các giá trị vẫn phải đáp ứng những điều kiện bổ sung của Fetch, chẳng hạn giới hạn byte và tập ký tự cho phép. Danh sách safelist là quy tắc của browser; nó không có nghĩa ứng dụng nên chấp nhận mọi header hoặc content type đó mà không validate.

### 1.2. Ví dụ một request cần preflight

Ứng dụng web tại `https://app.example.test` gửi JSON tới `https://api.example.test` bằng `PATCH` và có header `Authorization`:

```http
PATCH /v1/profile HTTP/1.1
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
X-Request-ID: 7f6c2d0a

{"displayName":"Mai"}
```

Trước request thật, browser có thể gửi preflight tương ứng:

```http
OPTIONS /v1/profile HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, x-request-id
```

Preflight cho server biết origin đang yêu cầu quyền dùng method `PATCH` và các header được liệt kê. Nó không gửi body của request thật và browser không gửi credential của request thật trong preflight.

## 2. Đọc các trường trong preflight request

Một preflight request thường có các trường sau:

| Header | Ý nghĩa | Cách xử lý |
|---|---|---|
| `Origin` | Origin của trang khởi tạo request | So sánh với allowlist origin chính xác |
| `Access-Control-Request-Method` | Method mà request thật muốn dùng | Kiểm tra method theo policy của resource/API |
| `Access-Control-Request-Headers` | Danh sách request header không safelisted mà request thật muốn gửi | Parse danh sách token và kiểm tra từng header name |
| `Access-Control-Request-Private-Network` | Có thể xuất hiện trong một số luồng truy cập private network theo policy browser | Chỉ xử lý nếu hệ thống có hỗ trợ và đánh giá riêng yêu cầu này |

`Access-Control-Request-Method` chứa một method token, ví dụ `PATCH`. `Access-Control-Request-Headers` có thể chứa nhiều tên header phân tách bằng dấu phẩy. Header name không phân biệt hoa/thường theo HTTP, vì vậy việc so sánh phải case-insensitive sau khi parse token và trim whitespace hợp lệ.

Không kiểm tra chuỗi bằng cách tìm substring như `headers.includes("auth")`. Hãy parse danh sách, chuẩn hóa tên header theo quy tắc HTTP và so sánh từng tên với allowlist cấu hình. Từ chối token không hợp lệ, danh sách quá dài hoặc số lượng header vượt giới hạn.

## 3. Trả lời preflight bằng các Access-Control-Allow headers

Khi origin, method và header được phép, server thường trả `204 No Content` hoặc một status `2xx` phù hợp cùng các CORS response headers. Ví dụ:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Các header có vai trò khác nhau:

| Response header | Chức năng |
|---|---|
| `Access-Control-Allow-Origin` | Chỉ ra origin được phép truy cập response |
| `Access-Control-Allow-Methods` | Liệt kê method được phép cho request cross-origin |
| `Access-Control-Allow-Headers` | Liệt kê request header mà request thật được phép gửi |
| `Access-Control-Allow-Credentials` | Cho phép browser thực hiện request với credentials mode `include` khi giá trị là `true` |
| `Access-Control-Max-Age` | Đề nghị browser lưu kết quả preflight trong một khoảng thời gian |
| `Vary` | Báo cho HTTP cache rằng response phụ thuộc vào các request header tương ứng |

Không nhầm `Access-Control-Allow-Methods` với HTTP `Allow`. `Allow` mô tả method mà resource hỗ trợ theo HTTP; `Access-Control-Allow-Methods` là policy CORS cho browser. Một endpoint có thể cần cả hai header với mục đích khác nhau.

### 3.1. Kiểm tra toàn bộ yêu cầu trước khi cho phép

Server chỉ nên trả các allow headers tương ứng khi origin, method và tất cả request header được yêu cầu đều được phép. Nếu một header trong danh sách không được phép, hãy từ chối preflight; không phản hồi một allowlist rộng hơn chỉ để browser tiếp tục.

Ví dụ, nếu request yêu cầu `authorization, content-type, x-admin-mode` nhưng policy chỉ cho `authorization` và `content-type`, preflight phải thất bại. Không bỏ qua header chưa biết rồi trả `Access-Control-Allow-Headers` rộng hoặc wildcard.

### 3.2. Method và header phải khớp request thật

`Access-Control-Allow-Methods` cần chứa method request thật muốn dùng. `Access-Control-Allow-Headers` cần cho phép từng header không safelisted mà browser yêu cầu. Tên header được so sánh không phân biệt hoa/thường; đừng yêu cầu client phải gửi đúng casing như một chuỗi cố định.

Không cần đưa mọi method nội bộ của server vào CORS policy. Chỉ liệt kê những method mà browser client cross-origin thực sự cần, ví dụ `GET`, `POST` và `PATCH` cho một API cụ thể.

## 4. Origin allowlist và credential rules

Origin gồm scheme, host và port nếu không phải port mặc định. Ví dụ `https://app.example.test` và `http://app.example.test` là hai origin khác nhau; `https://app.example.test:8443` cũng khác origin mặc định.

### 4.1. So sánh origin chính xác

Không dùng kiểm tra substring hoặc suffix đơn giản:

```ts
// Không an toàn: attacker.example.test có thể chứa chuỗi example.test.
if (origin.endsWith('example.test')) {
  allowOrigin(origin);
}
```

Thay vào đó, parse origin và so sánh với danh sách origin đã cấu hình:

```ts
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function isAllowedOrigin(rawOrigin: string): boolean {
  try {
    const parsed = new URL(rawOrigin);
    if (parsed.origin !== rawOrigin) return false;
    return allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}
```

Ví dụ giả định origin đã được browser serialize ở dạng chuẩn. Hệ thống thực tế cần xử lý đúng trường hợp default port, IPv6, origin `null`, duplicate Origin header và proxy normalization theo policy. Không phản chiếu một giá trị `Origin` tùy ý vào `Access-Control-Allow-Origin`.

### 4.2. `Access-Control-Allow-Origin: *` và credentials

Nếu request dùng credentials mode `include`, response không được dùng `Access-Control-Allow-Origin: *`. Server phải trả origin cụ thể đã được cho phép và `Access-Control-Allow-Credentials: true` với đúng giá trị chữ thường `true`.

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

Không trả `Access-Control-Allow-Credentials: True`, `yes` hoặc `1`; giá trị hợp lệ là literal `true`. Nếu không cần cookie, HTTP authentication hoặc client certificate trong cross-origin request, không bật credentials một cách mặc định.

### 4.3. Wildcard trong methods và headers có giới hạn

Wildcard `*` trong `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers` và một số expose-header policy có semantics đặc biệt khi request không dùng credentials. Với credentials mode `include`, wildcard không hoạt động như một allow-all; nó có thể được hiểu như tên literal `*`. Header `Authorization` cần được liệt kê tường minh và không được mở bằng wildcard.

Vì vậy, policy rõ ràng nên liệt kê method và header thực sự cần thiết, đặc biệt với API có credentials. Đừng dùng `*` để né việc thiết kế allowlist.

### 4.4. Origin `null`

Một số context như sandboxed document, file URL hoặc opaque origin có thể gửi `Origin: null`. Không cho phép `null` một cách tổng quát. Chỉ chấp nhận nếu sản phẩm có use case cụ thể, hiểu rõ các context có thể tạo opaque origin và đã đánh giá rủi ro. Nếu không, từ chối origin này.

## 5. Preflight không mang credentials, request thật vẫn cần authentication

Browser không gửi credentials của request thật trong preflight. Server không nên yêu cầu cookie session hoặc bearer token của người dùng để trả lời `OPTIONS` preflight. Preflight chỉ kiểm tra CORS policy: origin, method và request header có nằm trong phạm vi cho phép hay không.

Điều đó không có nghĩa endpoint nghiệp vụ được truy cập ẩn danh. Sau khi preflight thành công, browser mới gửi request thật; request thật vẫn phải qua authentication, authorization, CSRF protection khi phù hợp và business validation.

### 5.1. Không bảo vệ OPTIONS bằng middleware authentication theo cách chặn preflight

Nếu middleware yêu cầu session trước khi xử lý mọi request, preflight có thể bị trả `401` vì nó không mang cookie. Cấu hình route/middleware để xử lý `OPTIONS` preflight theo CORS policy trước bước authentication của request nghiệp vụ. Phạm vi xử lý này chỉ trả thông tin policy cần thiết; không trả dữ liệu tài nguyên hoặc thực hiện action.

Không biến `OPTIONS` thành một lối đi bỏ qua authorization cho request thật. `PATCH`, `POST` hoặc `DELETE` sau preflight vẫn phải được xác thực và kiểm tra quyền bình thường.

### 5.2. CORS không phải CSRF protection

CORS chủ yếu quyết định browser có cho JavaScript đọc response cross-origin hay không. Một số request đơn giản có thể được gửi mà không cần preflight; nếu CORS response không cho phép, browser có thể chặn script đọc response nhưng request đã tới server.

Do đó, CORS không thay thế CSRF token, kiểm tra `Origin`/`Referer` theo threat model, cookie `SameSite`, hoặc các biện pháp chống request giả mạo. Endpoint thay đổi trạng thái phải có kiểm soát CSRF phù hợp khi sử dụng cookie-based authentication.

## 6. Caching preflight

`Access-Control-Max-Age` cho browser biết có thể lưu kết quả preflight trong bao lâu. Ví dụ `600` yêu cầu cache kết quả trong 600 giây. Nếu không có header này, thời gian mặc định ngắn theo Fetch; browser cũng có thể áp dụng giới hạn tối đa riêng, nên giá trị thực tế có thể thấp hơn server đề nghị.

Preflight cache là cache riêng của browser cho kết quả kiểm tra CORS; không nên nhầm nó với HTTP cache thông thường của response API. Thời gian cache dài giúp giảm số lần `OPTIONS` và độ trễ, nhưng làm thay đổi policy mất thời gian hơn để có hiệu lực với browser đã cache kết quả.

### 6.1. Chọn `Access-Control-Max-Age`

Chọn thời gian theo mức độ ổn định của policy:

- Policy thay đổi thường xuyên hoặc đang rollout: dùng thời gian ngắn.
- Policy ổn định cho API nội bộ: có thể dùng thời gian dài hơn trong giới hạn browser.
- Policy có thể cần thu hồi khẩn cấp: không đặt TTL quá dài nếu không có kế hoạch xử lý cache đã tồn tại.

Ví dụ:

```http
Access-Control-Max-Age: 600
```

Giá trị `600` chỉ là ví dụ. Cần cân bằng số lần preflight với thời gian browser có thể tiếp tục dùng quyết định cũ. Khi thu hồi một origin hoặc header, browser có thể còn dùng entry đã cache tới khi hết hạn hoặc bị xóa theo hành vi của user agent.

### 6.2. HTTP cache và `Vary`

Nếu server chọn `Access-Control-Allow-Origin` động theo request `Origin`, response có thể khác nhau theo origin. Khi đó, thêm `Vary: Origin` để shared cache không dùng response của origin này cho origin khác.

Nếu nội dung preflight response thay đổi theo method hoặc danh sách request header, thêm các trường tương ứng vào `Vary`:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

`Vary` phải được gộp với các giá trị đã có, không ghi đè `Accept-Encoding` hoặc các dimension cache khác do framework/proxy thiết lập. Nếu policy luôn trả cùng một allowlist cố định cho mọi origin được chấp nhận, vẫn cần xem response có phụ thuộc `Origin` ở phần ACAO hay không.

### 6.3. Không cache CORS response theo key quá rộng

CDN hoặc reverse proxy có thể cache `OPTIONS` response nếu cấu hình cho phép. Đảm bảo cache key chứa đầy đủ các header mà response phụ thuộc. Nếu cache không thể phân biệt origin, method hoặc requested headers, hãy tắt shared caching cho preflight response hoặc cấu hình cache key chính xác.

Preflight cache của browser và HTTP cache của CDN là hai lớp khác nhau; kiểm thử cả hai. Không giả định `Access-Control-Max-Age` tự cấu hình cache key của CDN.

## 7. CORS headers trên response thật

Preflight thành công chỉ cho phép browser gửi request thật. Response của request thật vẫn phải có `Access-Control-Allow-Origin` phù hợp và `Access-Control-Allow-Credentials: true` nếu request dùng credentials. Nếu response thật thiếu CORS headers, browser có thể gửi request nhưng không cho JavaScript đọc response.

Áp dụng CORS headers cho cả response thành công và lỗi mà browser client cần đọc, ví dụ `400`, `401`, `403`, `404`, `422` hoặc `500`. Nếu middleware chỉ thêm CORS headers ở success path, client có thể thấy lỗi CORS chung thay vì đọc được error body có cấu trúc.

Không phản chiếu origin chưa kiểm tra trên response thật chỉ vì preflight đã được chấp nhận trước đó. Mỗi response cần dựa trên policy server-side và request context hiện tại.

## 8. Ví dụ xử lý preflight theo allowlist

Ví dụ TypeScript/Express dưới đây minh họa logic chính. Đây là pseudocode gần với ứng dụng thực tế; cần đặt middleware ở đúng vị trí trong stack và kiểm tra cách framework/proxy xử lý header lặp.

```ts
const corsPolicy = {
  origins: new Set([
    'https://app.example.test',
    'https://admin.example.test'
  ]),
  methods: new Set(['GET', 'POST', 'PATCH']),
  headers: new Set(['authorization', 'content-type', 'x-request-id']),
  allowCredentials: true,
  maxAgeSeconds: 600
};

function parseRequestedHeaders(value: string | undefined): string[] {
  if (!value) return [];
  return value.split(',').map(item => item.trim().toLowerCase());
}

function handlePreflight(req: Request, res: Response): void {
  const origin = req.get('Origin');
  const requestedMethod = req.get('Access-Control-Request-Method');
  const requestedHeaders = parseRequestedHeaders(
    req.get('Access-Control-Request-Headers')
  );

  if (!origin || !corsPolicy.origins.has(origin)) {
    res.sendStatus(403);
    return;
  }
  if (!requestedMethod || !corsPolicy.methods.has(requestedMethod.toUpperCase())) {
    res.sendStatus(403);
    return;
  }
  if (requestedHeaders.some(name => !corsPolicy.headers.has(name))) {
    res.sendStatus(403);
    return;
  }

  res.setHeader('Access-Control-Allow-Origin', origin);
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, PATCH');
  res.setHeader('Access-Control-Allow-Headers',
    'Authorization, Content-Type, X-Request-ID');
  res.setHeader('Access-Control-Allow-Credentials', 'true');
  res.setHeader('Access-Control-Max-Age', String(corsPolicy.maxAgeSeconds));
  res.vary('Origin');
  res.vary('Access-Control-Request-Method');
  res.vary('Access-Control-Request-Headers');
  res.status(204).end();
}
```

Ví dụ giả định framework đã parse một giá trị duy nhất cho mỗi header và origin được so sánh theo serialization chuẩn. Trong production, cần từ chối duplicate `Origin`/preflight headers mơ hồ ở HTTP edge, parse origin bằng URL API rồi so sánh exact origin, kiểm tra token grammar và giới hạn số lượng/độ dài header. `res.vary()` là API giả định của framework; bảo đảm nó gộp các giá trị `Vary` thay vì ghi đè.

### 8.1. Middleware cho request thật

Request thật cần CORS headers tương ứng trước khi response được gửi, kể cả khi handler trả lỗi. Middleware nên:

1. Đọc origin hiện tại và kiểm tra allowlist.
2. Nếu được phép, trả `Access-Control-Allow-Origin` cụ thể.
3. Thêm `Access-Control-Allow-Credentials: true` chỉ khi policy cho phép credentials.
4. Gộp `Vary: Origin` nếu ACAO được chọn động.
5. Tiếp tục authentication, authorization, CSRF và business handler bình thường.

Không dùng preflight handler để thực thi logic nghiệp vụ hoặc cập nhật dữ liệu. Nó chỉ trả policy CORS cho browser.

## 9. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Không xử lý `OPTIONS` | Browser chặn request cần preflight | Route preflight riêng và trả 2xx khi policy cho phép |
| Yêu cầu session trên preflight | Preflight không có credentials nên bị `401` | Xử lý CORS OPTIONS trước auth middleware; auth request thật vẫn bắt buộc |
| Cho phép mọi method/header | Mở rộng bề mặt cross-origin không cần thiết | Allowlist theo API/resource |
| Dùng `*` cùng credentials | Browser từ chối CORS response hoặc policy sai | Trả origin cụ thể và ACAC literal `true` |
| Dùng substring để kiểm tra Origin | Cho phép domain giả mạo có chứa chuỗi tin cậy | Parse và so sánh exact origin |
| Wildcard headers cho `Authorization` | Browser không chấp nhận như mong đợi | Liệt kê `Authorization` rõ ràng |
| Chỉ thêm CORS headers cho success | Client không đọc được error response | Áp dụng policy cho response lỗi cần truy cập |
| `Access-Control-Max-Age` quá dài | Thu hồi policy chậm ở browser đã cache | Chọn TTL theo rủi ro và rollout |
| Thiếu `Vary: Origin` | Shared cache có thể phát response ACAO sai origin | Gộp `Vary` phù hợp với cache dimensions |
| Cache OPTIONS theo key quá rộng | Dùng nhầm allow-method/header cho request khác | Cấu hình cache key hoặc tắt shared caching |
| Xem CORS là CSRF protection | Request đơn giản vẫn có thể được gửi | Dùng CSRF controls và authorization riêng |
| Redirect preflight | Browser/client có thể xử lý redirect không nhất quán | Trả response trực tiếp trên URL OPTIONS |

## 10. Kiểm thử preflight và cache

Kiểm thử nên chạy trong browser thật hoặc automation browser vì CORS là cơ chế do browser thực thi. Một `curl` request có thể kiểm tra server headers nhưng không tự áp dụng same-origin policy.

| Nhóm test | Tình huống | Kết quả mong đợi |
|---|---|---|
| Origin | Origin nằm trong allowlist | ACAO khớp chính xác origin |
| Origin | Origin không được phép hoặc `null` | Không có ACAO cho origin đó; browser không cho đọc response |
| Method | `PATCH` được cho phép | Preflight thành công và method nằm trong ACAM |
| Method | Method ngoài allowlist | Preflight thất bại; request thật không được browser gửi |
| Header | `Authorization` và `Content-Type` được cho phép | Tên header xuất hiện trong ACAH |
| Header | Header tùy ý ngoài allowlist | Preflight thất bại |
| Credentials | Request dùng cookie/credentials | ACAO là origin cụ thể và ACAC là `true` |
| Credentials | ACAO wildcard với credentials | Browser không chấp nhận response |
| Actual response | Preflight pass nhưng response thật thiếu ACAO | Browser không cho JavaScript đọc response |
| Error response | API trả `401`, `403` hoặc `422` | CORS headers đúng để client đọc lỗi nếu origin được phép |
| Cache | Lặp request trong max-age | Browser có thể dùng preflight cache, giảm OPTIONS |
| Cache variation | Hai origin hoặc hai bộ requested headers khác nhau | Cache không trả nhầm policy giữa các request |
| Revocation | Xóa origin khỏi allowlist khi cache còn hiệu lực | Kiểm thử thời gian policy cũ còn được browser sử dụng |
| Middleware order | OPTIONS không có cookie | Preflight vẫn được xử lý; request thật vẫn yêu cầu auth |
| Redirect | OPTIONS endpoint gặp redirect | Không redirect; trả response preflight trực tiếp |

### 10.1. Dùng DevTools và network trace

Trong browser DevTools, kiểm tra:

- Request `OPTIONS` có `Origin`, `Access-Control-Request-Method` và `Access-Control-Request-Headers` như dự kiến.
- Response status là `2xx` khi policy cho phép.
- Các `Access-Control-Allow-*` khớp request thật.
- Request thật có được gửi sau preflight hay không.
- Response thật có ACAO/ACAC phù hợp để script đọc hay không.
- Cache có giảm preflight theo `Access-Control-Max-Age` không.

Nếu preflight thành công nhưng request thật thất bại, kiểm tra authentication, authorization, CSRF, network và application response riêng; không mặc định đó vẫn là lỗi preflight.

### 10.2. Kiểm thử qua proxy/CDN

Chạy test qua đúng đường đi production-like. Proxy có thể tự trả lời `OPTIONS`, xóa header, thêm `Vary`, cache response hoặc redirect tới URL chuẩn hóa. Kiểm tra cả response ở edge và response từ origin để bảo đảm policy không bị thay đổi giữa các hop.

## 11. Checklist triển khai

- [ ] Chỉ bật preflight policy cho origin, method và request header thực sự cần thiết.
- [ ] Parse `Origin`, method và requested headers theo grammar; so sánh origin chính xác.
- [ ] Xử lý header name case-insensitive và từ chối duplicate/malformed input mơ hồ.
- [ ] Trả response OPTIONS trực tiếp, không redirect và không yêu cầu cookie/session của request thật.
- [ ] `Access-Control-Allow-Methods` liệt kê method cần thiết; không nhầm với HTTP `Allow`.
- [ ] `Access-Control-Allow-Headers` liệt kê header cần thiết; `Authorization` được nêu tường minh.
- [ ] Khi credentials được phép, ACAO là origin cụ thể và ACAC có literal `true`.
- [ ] Không phản chiếu origin tùy ý; không cho phép `null` nếu không có use case đã đánh giá.
- [ ] Request thật vẫn qua authentication, authorization, CSRF và validation.
- [ ] CORS headers được thêm vào response thật và các error response cần được browser đọc.
- [ ] `Access-Control-Max-Age` cân bằng hiệu năng với thời gian thu hồi policy.
- [ ] `Vary` chứa các request headers mà response phụ thuộc và được gộp đúng.
- [ ] CDN/shared cache có key đúng cho origin, method và requested headers hoặc không cache preflight.
- [ ] Browser tests bao phủ origin, method, header, credentials, cache, error response và proxy chain.

Preflight là cơ chế browser kiểm tra trước quyền dùng method và request header trong một số request cross-origin. Hãy parse yêu cầu rõ ràng, so sánh origin chính xác, allowlist method/header, xử lý credentials đúng quy tắc và cache với `Access-Control-Max-Age` cùng `Vary` phù hợp. Preflight thành công chỉ cho phép browser gửi request; request thật vẫn cần authentication, authorization, CSRF protection và business validation. Thiết kế tách bạch các lớp này giúp CORS hoạt động nhất quán mà không biến nó thành một ranh giới bảo mật giả tạo.
