# Giới hạn dấu * khi dùng thông tin xác thực và lựa chọn origin phản hồi

Một frontend đăng nhập ở `https://app.example.test` gọi API tại `https://api.example.test` bằng cookie session. Server muốn “cho phép CORS” nên trả:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Thoạt nhìn, `*` nghĩa là “mọi origin”, còn `true` nghĩa là “đồng ý cho credentials”: có vẻ đầy đủ. Nhưng khi request dùng **Fetch credentials mode `include`**, **đây là một cấu hình CORS không hợp lệ**. Browser từ chối cho JavaScript đọc response, ngay cả khi API thật sự đã xử lý yêu cầu.

Cách phù hợp hơn cho origin đã được server tin cậy:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Vấn đề không chỉ là thay `*` bằng một hostname cố định. Server cần **xác định chính xác origin của request, so khớp allowlist, chỉ phản hồi origin được phép, đặt CORS headers đúng ở preflight lẫn actual response, xử lý cache và không thay xác thực/phân quyền bằng CORS**.

Bài thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Chúng ta sẽ đọc một request từ URL, method, header, body qua CORS preflight, status/response headers, cache, redirect, HTTP versions và kết nối để hiểu **dấu `*` có ý nghĩa gì ở từng trường, tại sao credentials thay đổi kết quả và chọn origin phản hồi an toàn thế nào**.

> **Nguyên tắc chính:** Với `credentials: 'include'`, **`Access-Control-Allow-Origin: *` không thể cho phép JavaScript đọc credentialed CORS response**. Server cần trả **một serialized origin cụ thể khớp origin khởi tạo**, cùng `Access-Control-Allow-Credentials: true` khi cần. **Không phản chiếu mọi `Origin` vô điều kiện**.

## 1. Phân biệt origin, site và URL đầy đủ

Với URL HTTP(S), **origin** là bộ ba:

> **Origin = (scheme, host, port hiệu dụng)**.

| Trang khởi tạo | API đích | Same-origin? | Giải thích |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | Có | Path khác không tạo origin khác |
| `https://app.example.test` | `https://app.example.test:443/api` | Có | Cổng mặc định HTTPS là 443 |
| `http://app.example.test` | `http://app.example.test:80/api` | Có | Cổng mặc định HTTP là 80 |
| `https://app.example.test` | `http://app.example.test/api` | **Không** | Khác scheme |
| `https://app.example.test` | `https://api.example.test/api` | **Không** | Khác host |
| `https://app.example.test` | `https://app.example.test:8443/api` | **Không** | Khác port |
| `http://localhost:5173` | `http://localhost:8080/api` | **Không** | Hai cổng phát triển khác nhau |
| `http://localhost:8080` | `http://127.0.0.1:8080/api` | **Không** | Host khác, dù là loopback |

**Same-site không đồng nghĩa same-origin.** Hai subdomain có thể thuộc cùng *schemeful site* nhưng là hai origin khác nhau. Cookie `SameSite` và Fetch SOP/CORS dùng những ranh giới khác nhau.

### ACAO không phải một URL chứa path

Với frontend `https://app.example.test/dashboard?tab=1`, serialized origin là `https://app.example.test`:

```http
# Đúng: serialized origin cụ thể.
Access-Control-Allow-Origin: https://app.example.test
```

```http
# Sai: path không thuộc origin.
Access-Control-Allow-Origin: https://app.example.test/dashboard
```

Query, fragment và path không nằm trong ACAO. Server vẫn có thể định nghĩa CORS **theo từng API route**, nhưng giá trị ACAO dành cho một route được phép phải là origin, không phải URL trang đầy đủ.

## 2. Một bản đồ ngắn các response headers CORS

| Header | Câu hỏi nó giải quyết | `*` có được dùng không? |
|---|---|---|
| **`Access-Control-Allow-Origin`** (ACAO) | Origin nào được browser cho đọc response? | Có thể với non-include credentials mode; **không hợp lệ cho include** |
| **`Access-Control-Allow-Credentials`** (ACAC) | Có cho phép credentialed CORS response không? | **Không**; giá trị cho phép là `true` |
| **`Access-Control-Allow-Methods`** (ACAM) | Những methods dự kiến có được preflight cho phép? | `*` chỉ có ý nghĩa wildcard theo điều kiện Fetch, không với include |
| **`Access-Control-Allow-Headers`** (ACAH) | Những **request header names** được preflight cho phép? | `*` có giới hạn theo credentials mode; `Authorization` cần xét riêng |
| **`Access-Control-Expose-Headers`** (ACEH) | Những **response header names** JS được đọc thêm? | `*` không hoạt động như wildcard với include |
| **`Access-Control-Max-Age`** | Cache kết quả preflight được gợi ý bao lâu? | Không; dùng thời lượng giây |

Vì vậy, câu “CORS hỗ trợ wildcard” **chưa đủ**. Phải xác định **đúng header và credentials mode**.

### Bảng khái quát theo credentials mode

| Tình huống Fetch | ACAO `*` | ACAM `*` | ACAH `*` | ACEH `*` |
|---|---|---|---|---|
| `credentials: 'omit'` | Có thể hợp lệ | Có thể wildcard | Có thể wildcard, trừ ngoại lệ như `Authorization` | Có thể wildcard, trừ forbidden headers |
| `credentials: 'same-origin'` với URL **cross-origin** | Có thể hợp lệ | Có thể wildcard | Có thể wildcard, trừ ngoại lệ như `Authorization` | Có thể wildcard, trừ forbidden headers |
| `credentials: 'include'` | **Không hợp lệ** | **Không là wildcard** | **Không là wildcard** | **Không là wildcard** |

“Có thể hợp lệ” giả định các điều kiện Fetch/CORS khác đều thỏa. **CORS policy không chứng minh HTTP method được endpoint hỗ trợ, token đúng hoặc user có quyền**.

## 3. Ba credentials modes của Fetch

`fetch()` hỗ trợ:

| Mode | Ý nghĩa thông thường |
|---|---|
| **`omit`** | Không gửi browser-managed credentials; không xử lý credentials từ response theo mode này |
| **`same-origin`** | Gửi/nhận browser-managed credentials với request cùng origin; **mặc định** |
| **`include`** | Cho phép credentials ở cả cross-origin requests khi cookie/credential policy cho phép |

Ví dụ ở trang `https://app.example.test`:

```js
const url = 'https://api.example.test/account/me';

await fetch(url, { credentials: 'omit' });
await fetch(url); // credentials mặc định là 'same-origin'
await fetch(url, { credentials: 'include' });
```

`app.example.test` và `api.example.test` khác origin. Vì vậy hai lệnh đầu **không tự gửi cookie session cross-origin do browser quản lý**, còn lệnh thứ ba cho phép browser cân nhắc gửi cookie hợp lệ.

### Credentials mode không đồng nghĩa cookie chắc chắn được gửi

Browser còn xét cookie `Domain`, `Path`, `Secure`, `SameSite`, expiry, partitioning và third-party-cookie restrictions. Một request `credentials: 'include'` **vẫn có thể không có header `Cookie`**.

**Quy tắc wildcard ACAO/ACAM/ACAH/ACEH dựa trên credentials mode**, không dựa trên việc bạn có quan sát thấy cookie thực tế trong Network hay không.

### `Authorization` do JS thiết lập là việc khác

```js
await fetch('https://api.example.test/private', {
  headers: {
    Authorization: 'Bearer <access-token>'
  }
});
```

Đây là một **application-supplied request header**, thường kích hoạt preflight. Nhưng không tự suy **`credentials: 'include'`** từ việc có bearer token; vẫn phải xét Fetch mode và header behavior riêng. Backend phải xác minh token bất kể chính sách CORS.

## 4. Tại sao `Access-Control-Allow-Origin: *` thất bại với include?

Frontend:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

**HTTP status 200 không đảm bảo JavaScript đọc được response**. CORS check của browser **không chấp nhận wildcard ACAO cho credentials mode include**, vì phản hồi không xác định origin cụ thể được cấp phép.

Sửa thành:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

Browser có thể cung cấp response cho JavaScript nếu **origin đúng, ACAC đúng và các điều kiện khác đạt**. Server vẫn phải kiểm tra session và quyền.

### Thử nghiệm thought experiment: không có Cookie trên mạng

Giả sử cookie bị browser chặn bởi `SameSite` hoặc privacy policy. **`credentials: 'include'` vẫn là include**. ACAO `*` **vẫn không hợp lệ** với CORS check cho mode này, dù header `Cookie` thực tế vắng mặt.

### ACAC không sửa được ACAO wildcard

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

không phải “hai quyền bổ sung cho nhau” để tạo quyền rộng hơn. Chúng tạo một **tổ hợp không hợp lệ** cho credentialed CORS response.

## 5. `Access-Control-Allow-Credentials` chỉ chấp nhận `true` để cho phép

Giá trị được Fetch CORS check nhận diện để cho phép là:

```http
Access-Control-Allow-Credentials: true
```

Không viết:

```http
Access-Control-Allow-Credentials: True
```

hay:

```http
Access-Control-Allow-Credentials: false
```

rồi kỳ vọng browser tự hiểu là `true` hoặc “cờ được phép” hợp lệ. Nếu server **không** muốn cho credentialed CORS response, thường **bỏ header** hoặc không cấp CORS permission.

### ACAC không phải request header

Client chọn mode trong Fetch:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

**Server** mới phát `Access-Control-Allow-Credentials: true` trên response. JavaScript tự thêm header này vào request **không cấp quyền**; browser-controlled CORS decisions dựa trên response server.

## 6. Một origin cụ thể, không phải danh sách trong ACAO

Giả sử doanh nghiệp có hai frontends:

```text
https://app.example.test
https://admin.example.test
```

Không trả:

```http
# Sai: ACAO không nhận danh sách origins ngăn bởi dấu phẩy.
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

Cũng không phát **hai ACAO fields khác nhau** để hy vọng browser chọn một. Với CORS, response dành cho một request nên mang **một serialized origin cụ thể** phù hợp khi origin được chấp thuận.

| Request `Origin` | Policy | ACAO nên trả |
|---|---|---|
| `https://app.example.test` | Cho phép | `https://app.example.test` |
| `https://admin.example.test` | Cho phép | `https://admin.example.test` |
| `https://evil.example.org` | Không cho phép | **Không cấp ACAO cho origin đó** |
| `http://app.example.test` | Không cho phép | Không cấp permission nếu chỉ chấp nhận HTTPS |
| `https://app.example.test:8443` | Không cho phép | Không cấp nếu origin này không có trong allowlist |

**Không trả ACAO của origin A cho request từ origin B**. Với response có `credentials: 'include'`, giá trị ACAO phải **khớp đúng** source origin browser đang kiểm tra.

### ACAO không có cú pháp `*.example.test`

```http
# Sai: không phải serialized origin hoặc wildcard token hợp lệ.
Access-Control-Allow-Origin: https://*.example.test
```

`*` là **toàn bộ giá trị đặc biệt `*`** cho ACAO, không phải biểu thức glob dùng được trong field này. Một số framework hỗ trợ **origin patterns ở cấu hình server**, nhưng chúng phải **tính ra một origin cụ thể phù hợp** trên HTTP response, không gửi literal pattern vào ACAO.

## 7. Không phản chiếu mọi origin vô điều kiện

Anti-pattern:

```js
// Sai: phản chiếu bất cứ Origin nào và cho phép credentials.
res.setHeader('Access-Control-Allow-Origin', req.headers.origin);
res.setHeader('Access-Control-Allow-Credentials', 'true');
```

Một trang không đáng tin cậy có thể gửi request từ origin của nó. Nếu server phản chiếu origin đó và trả ACAC `true`, browser có thể **cho JavaScript của website đó đọc response mang credentials** trong những điều kiện cookie/credentials khác thỏa.

### Chọn origin từ allowlist chính xác

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function corsOriginFor(requestOrigin) {
  if (typeof requestOrigin !== 'string') return null;
  return allowedOrigins.has(requestOrigin) ? requestOrigin : null;
}

// Chỉ minh họa một nhánh policy.
const chosen = corsOriginFor(req.headers.origin);
if (chosen !== null) {
  res.setHeader('Access-Control-Allow-Origin', chosen);
  res.setHeader('Access-Control-Allow-Credentials', 'true');
}
```

Ví dụ giả định server/runtime đã parse HTTP request thành header `Origin` đáng tin cho quyết định chính sách browser. Production còn cần xử lý nhiều giá trị Origin bất thường, canonicalization, cache, `Vary` và preflight.

### Những cách so khớp không an toàn

```js
// Sai: attacker có thể tạo hostname gây khớp chuỗi con.
origin.includes('example.test')

// Sai: host suffix không xét ranh giới chấm, scheme, port.
origin.endsWith('example.test')

// Sai: mọi subdomain đều trusted dù subdomain có thể bị chiếm quyền.
/^https:\/\/.*\.example\.test$/.test(origin)
```

**Đặc biệt cẩn thận với staging, user-generated subdomains, tenant domains, wildcard DNS, subdomain takeover và các môi trường thử nghiệm**. Không phải mọi hostname cùng domain cha đều thuộc cùng mức độ tin cậy.

## 8. So sánh origin chính xác và canonicalization

Nếu muốn cho phép `https://app.example.test`, server cần quản lý **scheme, hostname và port** một cách nhất quán:

| Source origin | Phản hồi ACAO của allowlist chính xác | Kết quả |
|---|---|---|
| `https://app.example.test` | `https://app.example.test` | Khớp |
| `https://app.example.test:443` | Serialized/canonical origin có thể là `https://app.example.test` | Tương đương default port theo URL |
| `https://app.example.test:8443` | `https://app.example.test` | Khác port, không khớp |
| `http://app.example.test` | `https://app.example.test` | Khác scheme, không khớp |
| `https://api.example.test` | `https://app.example.test` | Khác host, không khớp |
| `https://app.example.test.evil.org` | `https://app.example.test` | Host khác hoàn toàn |
| `https://evil-example.test` | `https://app.example.test` | Không được cho phép chỉ vì substring |

**Không khuyên viết parser Origin bằng regex tự chế** nếu framework cung cấp cách xử lý origin chuẩn. Khai báo **tập origins chuẩn hóa đã được kiểm duyệt**, rồi cho framework kiểm tra nguồn với URL semantics.

### Origin thiếu hoặc bị serialize thành `null`

```http
Origin: null
```

có thể xuất phát từ **opaque origin** như sandboxed documents. Nhiều ngữ cảnh khác nhau có thể serialize thành cùng `null`; vì vậy:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

**có thể quá rộng cho dữ liệu riêng**. Không mặc định thêm `null` vào allowlist của credentialed API.

Khi **request không có `Origin`**, cũng không tự kết luận đây chắc chắn là một browser same-origin tin cậy. `curl`/Java clients có thể gửi hoặc bỏ field này. Xử lý request theo auth, route, rate limit và chính sách dành cho client đó.

## 9. Quy trình lựa chọn ACAO trên server

Một policy an toàn có thể mô hình hóa:

```mermaid
flowchart TD
    A["HTTP request tới API"] --> B{"Có Origin?"}
    B -->|"Không"| C["Không tự phát credentialed ACAO; xử lý HTTP/auth theo policy"]
    B -->|"Có"| D{"Origin parse/serialize hợp lệ?"}
    D -->|"Không"| X["Không cấp CORS permission"]
    D -->|"Có"| E{"Exact origin thuộc allowlist?"}
    E -->|"Không"| X
    E -->|"Có"| F["Chọn một serialized origin khớp request"]
    F --> G["ACAO: origin đã chọn; Vary: Origin"]
    G --> H{"API hỗ trợ credentials cross-origin?"}
    H -->|"Có"| I["ACAC: true + chính sách cookie/CSRF"]
    H -->|"Không"| J["Không tự thêm ACAC"]
    I --> K["Tiếp tục preflight hoặc actual response"]
    J --> K
    K --> L["Auth/authorization vẫn áp dụng trên request chính"]
```

**Không cần giả định server trả HTTP `403` khi origin không được phép**. Tùy API, server có thể không phát ACAO, trả lỗi policy, hoặc xử lý request nhưng browser không cho script đọc response. Quan trọng là **không cấp quyền CORS cho origin không nằm trong policy**.

### Server phải phát header trên đúng response

Nếu frontend cần đọc response:

- **Preflight response** phải có ACAO và các trường preflight cần thiết, trong credentialed case cần ACAC `true`.
- **Actual response** cũng phải có ACAO cụ thể, ACAC `true` khi mode include.
- **Error responses** từ authentication filters/gateway có thể cần ACAO/ACAC để frontend đọc status, nhưng không được lộ dữ liệu nhạy cảm cho origin không trusted.

## 10. Trường hợp wildcard ACAO vẫn là một lựa chọn tốt

Một API chỉ cung cấp **dữ liệu công khai không cá nhân hóa**:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Cache-Control: public, max-age=300
Content-Type: application/json

{"catalog":[{"id":42,"name":"Bút mực"}]}
```

Frontend:

```js
const response = await fetch('https://api.example.test/public/catalog', {
  credentials: 'omit'
});
console.log(await response.json());
```

**`Access-Control-Allow-Origin: *` có thể đúng** trong trường hợp này. Nó không tự cho phép `DELETE`, không tạo tài khoản hoặc cấp quyền admin; backend vẫn phải kiểm soát dữ liệu và các HTTP methods.

### Phân loại theo nhu cầu

| Endpoint | Kiểu dữ liệu | Gợi ý ACAO/ACAC |
|---|---|---|
| `GET /public/catalog` | Public, không gắn người dùng | ACAO `*` có thể phù hợp; không cần ACAC |
| `GET /account/me` | Dữ liệu session | ACAO exact trusted origin + ACAC true khi include |
| `PUT /account/settings` | Thao tác ghi với cookie | ACAO exact + ACAC true, preflight/auth/CSRF |
| `GET /private/report` bearer token | Dữ liệu riêng | Xét threat model/origin policy và credentials mode; không mở wildcard máy móc |
| `POST /public/feedback` | Có side effect nhưng public | CORS policy riêng, validation/rate limit/anti-abuse |

**Public không đồng nghĩa “không cần bảo mật”**. Rate limiting, input validation, bot/abuse controls và logging vẫn cần tùy API.

## 11. Một bảng quyết định ACAO/ACAC trên actual response

Giả sử frontend `https://app.example.test` gửi request CORS, và không có điều kiện chặn khác:

| Credentials mode | ACAO | ACAC | Browser cho JS đọc? |
|---|---|---|---|
| `omit` | `*` | Không có | Có thể |
| `same-origin` khi URL cross-origin | `*` | Không có | Có thể |
| `omit` | Exact `https://app.example.test` | Không có | Có thể |
| `include` | `*` | `true` | **Không** |
| `include` | `*` | Không có | **Không** |
| `include` | Exact `https://app.example.test` | `true` | Có thể |
| `include` | Exact `https://app.example.test` | Không có | **Không** |
| `include` | Exact `https://app.example.test` | `false` | **Không** |
| `include` | Exact `https://app.example.test` | `True` | **Không** |
| `include` | `https://api.example.test` | `true` | **Không** vì sai origin |
| `include` | `https://example.test` | `true` | **Không** vì khác host |
| `include` | `http://app.example.test` | `true` | **Không** vì khác scheme |
| `include` | `https://app.example.test:8443` | `true` | **Không** vì khác port |
| `include` | Hai origins ngăn dấu phẩy | `true` | **Không**; ACAO không nhận danh sách |
| `include` | Hai fields ACAO xung đột | `true` | **Không** theo CORS check |

**“Có thể”** có nghĩa chỉ xét các điều kiện ACAO/ACAC; request vẫn có thể thất bại do preflight, cookie restrictions, authentication/authorization, CSP, TLS hoặc lỗi mạng.

## 12. Đừng đoán credentials mode từ HTTP header `Cookie`

Hai request ở cùng endpoint có thể cùng không mang Cookie nhưng có **credentials mode khác nhau**:

```js
// A: Browser-managed credentials bị yêu cầu bỏ qua.
await fetch('https://api.example.test/public/catalog', {
  credentials: 'omit'
});

// B: Browser được cho phép gửi credentials, nhưng cookie có thể không tồn tại.
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Ở trường hợp A, ACAO `*` có thể hợp lệ. Ở trường hợp B, **ACAO `*` vẫn không hợp lệ**, ngay cả khi API nhận request không có Cookie.

Một server không đọc được **trực tiếp Fetch credentials mode** chỉ từ một header trong preflight. Server nên biết **chính sách endpoint có hỗ trợ credentials hay không** và gửi ACAO/ACAC nhất quán cho những origins tin cậy, thay vì cố xác định chắc chắn browser đang ở mode nào qua presence/absence của `Cookie`.

## 13. CORS preflight và actual response: hai quyết định khác nhau

Giả sử frontend muốn `PUT` JSON dùng cookie:

```js
await fetch('https://api.example.test/account/settings', {
  method: 'PUT',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': '<csrf-token>'
  },
  body: JSON.stringify({ theme: 'dark' })
});
```

`PUT` và các request headers không safelisted khiến browser thông thường **hỏi preflight `OPTIONS`**:

```http
OPTIONS /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

Một preflight response hợp lệ cho policy tương ứng:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Sau khi preflight đạt, browser mới gửi `PUT` với body và cookie nếu cookie policy cho phép:

```http
PUT /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
X-CSRF-Token: <csrf-token>
Content-Type: application/json

{"theme":"dark"}
```

Server xử lý authentication, CSRF, authorization và validation rồi mới trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"theme":"dark"}
```

**ACAO và ACAC cần đúng cả trên preflight và actual response trong luồng này**. Preflight cho phép request chính **được gửi**, còn actual response CORS check quyết định JavaScript **có được đọc kết quả**.

```mermaid
sequenceDiagram
    participant J as JavaScript
    participant B as Browser Fetch
    participant G as API
    J->>B: PUT JSON, credentials include
    B->>G: OPTIONS + Origin + ACRM + ACRH
    G-->>B: 204 + exact ACAO + ACAC true + ACAM + ACAH
    alt Preflight hợp lệ
        B->>G: PUT + Cookie nếu hợp lệ + CSRF token + JSON
        G->>G: Auth, permission, CSRF, validation
        G-->>B: 200/401/403/409/500 + exact ACAO + ACAC true
        B-->>J: Response nếu actual CORS check đạt
    else Preflight không được chấp thuận
        B-->>J: CORS/network-like error
        Note over B,G: Không phát PUT chính trong luồng này
    end
```

### Hai kiểu sai với wildcard

**Sai từ preflight:**

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token

```

Browser không chấp nhận preflight credentialed theo policy này, nên **không phát `PUT` chính** trong luồng trên.

**Preflight đúng, actual response sai:**

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"theme":"dark"}
```

Lúc này **PUT có thể đã được server xử lý**, nhưng JavaScript **không được đọc** actual response. Nếu client tự retry sau Fetch rejection có thể gây side effect lặp.

## 14. `Access-Control-Allow-Methods: *` và credentials mode

`Access-Control-Allow-Methods` (ACAM) dùng trong preflight response để cho biết những **HTTP methods dự kiến** mà CORS policy cho phép.

Browser hỏi:

```http
Access-Control-Request-Method: DELETE
```

Server có thể trả danh sách tường minh:

```http
Access-Control-Allow-Methods: GET, POST, DELETE
```

Theo mô hình Fetch, `*` trong ACAM có thể mang nghĩa wildcard khi **credentials mode không phải `include`**. Khi credentials mode **include**, **không coi `*` là wildcard cho mọi methods**:

```http
# Không dùng làm danh sách "mọi method" cho credentialed CORS.
Access-Control-Allow-Methods: *
```

**Chính sách nên ghi các methods thực sự cần**, ví dụ:

```http
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE
```

### `OPTIONS` không tự bắt buộc có trong ACAM

Trong request:

```http
OPTIONS /account/settings HTTP/1.1
Access-Control-Request-Method: PUT
```

**Method hiện tại** là `OPTIONS`; **method dự kiến** là `PUT`. ACAM cần cho phép **PUT** theo CORS policy, không phải nhất thiết phải liệt kê OPTIONS. Dù vậy server/gateway vẫn phải **xử lý OPTIONS preflight đúng**.

### ACAM khác `Allow` trong HTTP `405`

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD

```

`Allow` mô tả methods hiện được target resource hỗ trợ theo HTTP semantics; ACAM là **chính sách CORS**. Một preflight có thể cho browser gửi `PUT` nhưng actual endpoint vẫn trả `405` hoặc `403`. Không dùng ACAM như một cơ chế authorization.

## 15. `Access-Control-Allow-Headers: *` và `Authorization`

`Access-Control-Allow-Headers` (ACAH) dùng cho **tên các request headers dự kiến** trong preflight. Browser có thể hỏi:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

Server trả:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

### Các điểm quan trọng

1. ACAH nói về **request header names**, không phải values như bearer token hoặc entity tag.
2. Tên HTTP fields **không phân biệt hoa/thường**: `authorization` và `Authorization` là cùng một tên.
3. `*` trong ACAH có wildcard semantics **chỉ theo điều kiện credentials mode và Fetch**.
4. Với **credentials mode include**, `*` không có nghĩa “mọi request headers”, nên cần liệt kê rõ những tên cần thiết.
5. **`Authorization` là một CORS non-wildcard request-header name**; khi cần cho phép nó, nên **khai báo cụ thể ngay cả khi mode không phải include**.

Không phụ thuộc:

```http
Access-Control-Allow-Headers: *
```

để kỳ vọng bearer-token requests luôn thành công.

### Ví dụ GET có Authorization, nhưng Fetch mode không include

```js
await fetch('https://api.example.test/private/profile', {
  credentials: 'omit',
  headers: { Authorization: 'Bearer <access-token>' }
});
```

`GET` là safelisted method nhưng `Authorization` không phải CORS-safelisted request header, vì thế **thông thường có preflight**:

```http
OPTIONS /private/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization

```

**Mode omit không làm header Authorization do ứng dụng chủ động gắn tự biến mất**; trong ví dụ này nó vẫn là request header mà API sẽ xác minh. Nhưng wildcard ACAH đơn thuần **không phải cách an toàn/đúng để thay việc nêu tường minh Authorization**.

## 16. `Access-Control-Expose-Headers: *` và response headers

`Access-Control-Expose-Headers` (ACEH) dành cho **tên response headers** JavaScript được đọc thêm sau khi CORS response hợp lệ.

Server trả:

```http
Access-Control-Expose-Headers: ETag, Retry-After, X-Request-ID
```

Frontend:

```js
const response = await fetch('https://api.example.test/account/activity', {
  credentials: 'include'
});

console.log(response.headers.get('ETag'));
console.log(response.headers.get('Retry-After'));
console.log(response.headers.get('X-Request-ID'));
```

### Wildcard ACEH tùy credentials mode

```http
Access-Control-Expose-Headers: *
```

Khi credentials mode **không phải include**, ký tự `*` có thể expose các response header names **không forbidden**. Với credentials mode **include**, `*` **không có wildcard semantics**, mà được coi là tên literal theo Fetch. Vì vậy hãy liệt kê tên cần đọc.

### Bảy response headers được đọc sẵn trong CORS response

| CORS-safelisted response header name | Ví dụ |
|---|---|
| `Cache-Control` | `private, no-store` |
| `Content-Language` | `vi` |
| `Content-Length` | `125` |
| `Content-Type` | `application/json` |
| `Expires` | `Wed, 02 Dec 2026 10:00:00 GMT` |
| `Last-Modified` | `Sun, 29 Nov 2026 09:00:00 GMT` |
| `Pragma` | `no-cache` |

Những headers khác như `ETag`, `Location`, `Retry-After`, `Content-Range`, `Link` hoặc `Content-Disposition` **có thể cần ACEH tường minh**.

### `Set-Cookie` không thể expose

```http
Access-Control-Expose-Headers: Set-Cookie
```

không khiến `response.headers.get('Set-Cookie')` đọc được cookie. `Set-Cookie` là **forbidden response-header name** theo Fetch; nó do browser xử lý với cookie policy. **Không dùng ACEH để đọc session IDs**.

## 17. Cookie credentials và wildcard: một ví dụ từ login đến API

Giả sử:

```text
Frontend: https://app.example.test
Login API: https://api.example.test/login
Account API: https://api.example.test/account/me
```

Đăng nhập cross-origin bằng cookie:

```js
const response = await fetch('https://api.example.test/login', {
  method: 'POST',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    username: 'learner',
    password: '<password>'
  })
});
console.log(response.status);
```

`Content-Type: application/json` không thuộc các media types CORS-safelisted nên request `POST` thông thường **cần preflight**. Server cần trả **exact ACAO, ACAC true, ACAM POST và ACAH content-type**. Sau đó actual login response có thể chứa:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"signedIn":true}
```

**`Set-Cookie` vẫn bị ẩn khỏi JavaScript**. Browser có chấp nhận cookie hay không do credential mode và cookie policy quyết định.

### Cookie `SameSite=Lax` có luôn sai cho hai subdomains?

Không. `https://app.example.test` và `https://api.example.test` có thể **same-site** theo schemeful site, dù **cross-origin**; cookie Lax/Strict có thể vẫn gửi trong request same-site khi phạm vi cookie và mode include thỏa.

Ngược lại, nếu frontend ở `https://partner.example.org` gọi API cross-site, cookie Lax/Strict thường **không đi theo subresource Fetch**. Một thiết kế `SameSite=None; Secure` có thể hỗ trợ vài tình huống cross-site nhưng vẫn chịu browser third-party-cookie/partitioning restrictions.

### Cookie scoping và quyền truy cập

| Cookie attribute | Tác động chính |
|---|---|
| `Domain` | Phạm vi host/domain; không phân biệt port giống SOP |
| `Path` | Phạm vi URL paths khi gửi cookie |
| `Secure` | Chỉ gửi qua kết nối an toàn theo quy tắc browser |
| `HttpOnly` | JS không đọc được cookie qua `document.cookie` |
| `SameSite` | Hạn chế cookie theo quan hệ site/request context |
| `Expires`/`Max-Age` | Tuổi thọ cookie |
| `Partitioned` | Cookie partitioning ở browser hỗ trợ |

**ACAO/ACAC đúng không ép cookie tồn tại, hết hạn lại có hiệu lực hay vượt các hạn chế của browser**.

## 18. CORS không phải authentication, authorization hoặc CSRF protection

Một session cookie có thể được browser gửi tự động khi policy cho phép. Điều này tạo rủi ro **cross-site request forgery (CSRF)** cho các thao tác có side effects.

Ví dụ form HTML:

```html
<form action="https://api.example.test/account/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Gửi</button>
</form>
```

Một browser có thể gửi form POST trong những điều kiện phù hợp **không có CORS preflight**. CORS có thể chặn website gửi form **đọc response**, nhưng server **có thể đã thay đổi tài khoản** nếu thiếu bảo vệ CSRF.

### Cần lớp bảo vệ độc lập

| Lớp | Câu hỏi nó giải quyết |
|---|---|
| Authentication | Session/token có hợp lệ, user là ai? |
| Authorization | User có quyền sửa/xóa resource này không? |
| CSRF token | Request có được tạo trong luồng hợp lệ cho session không? |
| `SameSite` cookies | Cookie có được gửi trong request context này không? |
| `Origin`/`Referer` validation | Nguồn request có phù hợp với thao tác nhạy cảm không? |
| `Sec-Fetch-Site`/Fetch Metadata | Tín hiệu browser về same-origin/same-site/cross-site |
| CORS ACAO/ACAC | Script từ origin khác có được đọc credentialed response không? |

**Không dùng “preflight sẽ chặn kẻ tấn công” làm biện pháp CSRF duy nhất.** Những request có thể được gửi không qua preflight, và client ngoài browser không tuân thủ SOP/CORS.

### `Origin` không phải token bí mật

Browser kiểm soát `Origin` theo Fetch, nhưng `curl`/Java client có thể tự đặt field đó. Kiểm tra Origin/Referer hữu ích cho **CSRF defense trong ngữ cảnh browser**, song **không thay authentication hoặc authorization** cho bất kỳ client nào.

## 19. Wildcard không được “ẩn” bằng `no-cors`

Một developer thấy lỗi ACAO `*` với credentials rồi thử:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  mode: 'no-cors'
});
console.log(response.type);   // Thường là 'opaque'
console.log(response.status); // 0, không phải HTTP status thực
```

**`mode: 'no-cors'` không cho JavaScript đọc JSON, actual HTTP status hoặc response headers**. Browser thường trả **opaque filtered response**; `status === 0` không phải status HTTP do server phát.

Đổi mode còn làm request subject to các giới hạn methods/headers riêng. **Cách đúng** là thiết kế CORS policy và credentials mode phù hợp, không cố bypass SOP/CORS.

## 20. `Vary: Origin` khi server chọn ACAO động

Nếu server cho phép **hai exact origins** và **trả ACAO khác nhau theo request `Origin`**, HTTP response có các biến thể:

```text
Request:
Origin: https://app.example.test
Response:
Access-Control-Allow-Origin: https://app.example.test

Request:
Origin: https://admin.example.test
Response:
Access-Control-Allow-Origin: https://admin.example.test
```

Nếu CDN/shared HTTP cache **chỉ dùng URL**, nó có thể trả bản response có ACAO của origin A cho origin B. Browser có thể chặn vì ACAO sai, gây lỗi khó hiểu; trong kiến trúc cache sai còn có nguy cơ rò dữ liệu nếu cache nội dung cá nhân hóa không đúng.

Khi response thay đổi theo `Origin`, cần xem:

```http
Vary: Origin
```

để cache xem `Origin` là một **request header lựa chọn representation variant**.

### Dòng cache minh họa

```mermaid
sequenceDiagram
    participant A as Frontend app
    participant D as CDN
    participant S as API
    participant B as Frontend admin
    A->>D: GET /catalog, Origin app
    D->>S: GET /catalog, Origin app
    S-->>D: ACAO app + Vary Origin
    D-->>A: ACAO app
    B->>D: GET /catalog, Origin admin
    Note over D: Không tái dùng biến thể app sai origin
    D->>S: GET /catalog, Origin admin
    S-->>D: ACAO admin + Vary Origin
    D-->>B: ACAO admin
```

**`Vary: Origin` là cache metadata, không thay authentication, authorization hoặc việc tách dữ liệu giữa users.** Hai tài khoản có thể cùng origin; response cá nhân hóa phải có `Cache-Control` và cache key phù hợp.

### Một response tài khoản điển hình

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":7,"displayName":"Người dùng"}
```

`Cache-Control: private, no-store` thể hiện chính sách hạn chế lưu cho dữ liệu cá nhân nhạy cảm; lựa chọn chính xác tùy yêu cầu ứng dụng. **Không cho shared cache lưu nhầm dữ liệu tài khoản chỉ vì đã có Vary Origin**.

## 21. `Vary` trên preflight và cache kết quả OPTIONS

Một CORS preflight:

```http
OPTIONS /account/settings HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

Có thể nhận:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**`Access-Control-Max-Age: 600`** gợi ý browser cache kết quả **preflight** trong 600 giây, tùy browser limits. **`Vary`** liên quan HTTP caching và các biến thể response; browser **CORS-preflight cache** là một cơ chế riêng.

| Cơ chế | Lưu hoặc kiểm soát gì? |
|---|---|
| `Access-Control-Max-Age` | Kết quả preflight theo cơ chế Fetch |
| `Cache-Control: max-age=60` | Freshness HTTP response |
| `Vary: Origin` | Variants theo request Origin |
| `Vary: Access-Control-Request-Method, Access-Control-Request-Headers` | Variants preflight nếu policy response phụ thuộc method/headers được hỏi |
| `ETag`/`If-None-Match` | Validators và conditional requests |

Một `PUT` lần trước có preflight, lần sau không hiện OPTIONS có thể do **preflight cache**; **đừng kết luận PUT được miễn preflight**.

### Cache permission không phải cache authorization

Preflight cache **không có nghĩa user giữ quyền PUT trong 600 giây**. Backend kiểm tra permission, session/token, CSRF và trạng thái resource trên **mỗi actual request**.

## 22. Khi allowlist mở rộng theo tenant

Một sản phẩm multi-tenant có thể muốn cấp CORS cho:

```text
https://tenant-a.example.test
https://tenant-b.example.test
https://custom-domain.customer.example
```

Không dùng regex mở `*.example.test` vô điều kiện. Cách thiết kế nên gồm:

1. **Đăng ký origin từ tenant đã xác minh ownership/trust**.
2. **Chuẩn hóa origin** theo scheme/host/port và từ chối input mơ hồ.
3. **Lưu allowlist theo tenant và endpoint/permission model**, không chỉ theo suffix hostname.
4. **Chỉ phát ACAO bằng đúng request Origin đã khớp** allowlist.
5. **Xác định trường hợp nào được cấp ACAC true**, vì không phải mọi API cần credentials.
6. **Thử cả denied origins, removed tenants, subdomain takeover, wildcard DNS và staging origins**.
7. **Cấu hình Vary/cache** khi ACAO thay đổi theo Origin.
8. **Không cho client tùy ý self-register origins** để nhận quyền credentialed CORS nếu chưa xác minh ownership và trust model.

### Không dựa vào `Host` để chọn source origin

`Host` (HTTP/1.1) hoặc `:authority` (HTTP/2/3) mô tả **đích request**, không phải source origin. `Origin` mới mô tả nguồn khởi tạo theo ngữ cảnh browser. Cả hai có ý nghĩa khác nhau, và client ngoài browser có thể tự đặt các HTTP fields; CORS không thay hệ thống tin cậy.

### Tránh multiple ACAO ở gateway/backend

Nếu Spring trả:

```http
Access-Control-Allow-Origin: https://app.example.test
```

nhưng gateway lại thêm:

```http
Access-Control-Allow-Origin: *
```

response có thể mang **hai giá trị ACAO xung đột** và bị browser từ chối. Xác định **một nơi chịu trách nhiệm CORS** hoặc cơ chế phối hợp rõ ràng để không phát các fields lặp mâu thuẫn.

## 23. Response lỗi cần CORS policy chính xác khi frontend được phép đọc

Một backend có thể từ chối request vì user chưa xác thực, không có quyền hoặc đạt rate limit:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Authentication required","status":401}
```

Frontend ở origin đã cho phép có thể nhận **HTTP status `401`** và xử lý luồng đăng nhập, miễn actual CORS check đạt. **CORS thành công không đồng nghĩa auth thành công**.

### Khi response `403` đến từ authorization

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Access denied","status":403}
```

`403` có thể phản ánh **authorization denial** với user đã đăng nhập. Không sửa một lỗi quyền bằng cách mở ACAO `*` hoặc thêm mọi phương thức vào ACAM.

### Lỗi gateway `502`/`504` thiếu ACAO

Nếu API gateway tạo response:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json

{"title":"Upstream failure","status":502}
```

và **không có ACAO/ACAC**, JavaScript sử dụng `credentials: 'include'` có thể **không đọc được status `502`**, dù DevTools/trace ghi nhận HTTP error. Cần thiết kế gateway error handling phát CORS headers **chỉ cho origins tin cậy**, không phát dữ liệu nội bộ/stack trace.

| Response | Nguyên nhân có thể | Chẩn đoán |
|---|---|---|
| `OPTIONS 401` | Auth filter yêu cầu session cookie ngay ở preflight | Tách xử lý CORS preflight khỏi auth actual request |
| `OPTIONS 204` với ACAO `*` và ACAC true | Wildcard credentials không hợp lệ | Exact-origin ACAO |
| `PUT 401` sau preflight pass | Authentication thất bại | Kiểm tra session/token |
| `PUT 403` sau preflight pass | Authorization denial | Kiểm tra quyền resource |
| `PUT 409`/`412` | Xung đột/trạng thái/HTTP preconditions | Kiểm tra ETag/state, không phải CORS |
| `GET 200` + ACAO `*` với include | Actual CORS check thất bại | Trả exact origin + ACAC |
| `GET 429` + Retry-After | Rate limiting | Đọc status/Retry-After nếu ACAO/ACAC/ACEH hợp lệ |
| `GET 503`/`504` do proxy | Dịch vụ quá tải/upstream timeout | Xem gateway logs và CORS trên error path |

**Không có HTTP status gọi là “CORS status”**. Browser áp dụng CORS check trên response, có thể khiến Fetch reject bằng network-like error thay vì cung cấp status cho JS.

## 24. Redirect: origin cuối và credentials có thể khác

Giả sử frontend gọi:

```text
https://api.example.test/account/me
    ↓ 307 Temporary Redirect
https://api-v2.example.test/account/me
```

Origin của `api.example.test` và `api-v2.example.test` khác nhau. Fetch redirect rules, CORS, cookie scope và quy tắc đối với các request headers nhạy cảm ảnh hưởng kết quả.

### HTTP response minh họa

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/account/me
Content-Length: 0

```

**`307`/`308` bảo toàn method khi client tự theo redirect**; với `POST`/`PUT` có body nhạy cảm, cần chú ý đích redirect và không chuyển body tới host chưa được xác minh.

### Điều cần kiểm tra

- Origin đích sau redirect có được phép trong policy phù hợp không?
- Cookie host-only ở `api.example.test` có thể không được gửi tới `api-v2.example.test`.
- Header `Authorization` do app gửi có thể chịu quy tắc loại bỏ khi redirect khác origin; không giả định luôn được giữ.
- Actual response cuối cùng có ACAO/ACAC phù hợp với **origin của trang frontend** không?
- Preflight có thể phải được thực hiện theo quy tắc Fetch đối với request sau redirect.
- Browser hỗ trợ/điều kiện redirect của preflight có những điểm tương thích triển khai cần kiểm thử; không dựa vào chuỗi redirect preflight phức tạp.

### Từ chối redirect ngay nếu cần

```js
await fetch('https://api.example.test/private/export', {
  credentials: 'include',
  redirect: 'error'
});
```

`redirect: 'error'` yêu cầu Fetch từ chối redirect thay vì tự theo. Điều này hữu ích khi policy yêu cầu không phát request tiếp đến một đích chuyển hướng không dự kiến; đừng chỉ kiểm tra `response.redirected` sau khi redirect đã xảy ra.

## 25. HTTP/1.1, HTTP/2 và HTTP/3: không đổi semantics của `*`

Trong HTTP/1.1, request có:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>

```

Response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"id":7}
```

Trong HTTP/2 hoặc HTTP/3, mô tả logic các fields:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /account/me
origin: https://app.example.test
cookie: sid=<session-cookie>
```

Response logic:

```text
:status: 200
access-control-allow-origin: https://app.example.test
access-control-allow-credentials: true
content-type: application/json
```

Đây là **biểu diễn khái niệm**, không phải raw HTTP/2/HTTP/3 frames. HTTP fields case-insensitive; HTTP/2 và HTTP/3 truyền field names dạng lowercase. **CORS wildcard và credentials mode không đổi theo phiên bản HTTP**.

**TLS handshake failure, TCP reset, QUIC connection failure hay HTTP/2 stream reset** có thể khiến Fetch reject không có HTTP response; không tự kết luận status `403`/`504` chỉ từ một lỗi mạng.

## 26. Spring Web MVC: cấu hình exact origins và ACAC

Với ứng dụng Java dùng Spring Web MVC, ví dụ frontend:

```text
https://app.example.test
https://admin.example.test
```

và API:

```text
https://api.example.test
```

Cấu hình CORS tập trung:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class BrowserCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins(
                "https://app.example.test",
                "https://admin.example.test"
            )
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders(
                "Content-Type", "Authorization",
                "If-Match", "X-CSRF-Token"
            )
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

### Lý do dùng `allowedOrigins` cụ thể

Với `allowCredentials(true)`, không sử dụng `allowedOrigins("*")` như một cấu hình quyền truy cập credentialed hợp lệ. Khai báo origins được tin cậy. Spring sẽ xử lý phù hợp cho source origin được cho phép, thay vì yêu cầu developer tự phản chiếu header tùy ý.

| Spring config | Response header liên quan |
|---|---|
| `allowedOrigins(...)` | `Access-Control-Allow-Origin` |
| `allowCredentials(true)` | `Access-Control-Allow-Credentials: true` |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` |
| `exposedHeaders(...)` | `Access-Control-Expose-Headers` |
| `maxAge(600)` | `Access-Control-Max-Age` |

**`allowedOrigins` không tạo session cookie, không xác minh token, không bật CSRF protection và không sửa lỗi phân quyền**. Những việc đó thuộc lớp security và nghiệp vụ.

### `allowedOriginPatterns` có dùng được với credentials?

Một số phiên bản Spring hỗ trợ **`allowedOriginPatterns`** để cấu hình cách khớp origin. Framework có thể phản hồi **origin cụ thể đã khớp pattern** thay vì literal pattern. Nhưng việc hỗ trợ ở framework **không có nghĩa an toàn khi chấp nhận mọi `*.example.test`**.

Với credentialed APIs:

- Ưu tiên **danh sách exact origins** nếu có thể.
- Nếu dùng patterns vì multi-tenant, giới hạn scheme, port và tập domains đã xác minh ownership.
- Tránh patterns cho những subdomains mà user có thể tự tạo nội dung/website không tin cậy.
- Kiểm thử origin không hợp lệ, tenant bị xóa, subdomain takeover và staging origins.
- Kiểm tra **header ACAO thực tế** phải là một serialized origin hợp lệ, không phải `https://*.example.test`.

## 27. Spring Security: xác định một nguồn CORS policy

Trong ứng dụng có Spring Security, `OPTIONS` thường **không mang cookie/credentials**, do đó security filters không nên đòi session ở preflight rồi trả `401` trước khi bộ xử lý CORS thực hiện policy.

Một cách cấu hình `CorsConfigurationSource` cho Spring Security:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SecurityCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type",
            "If-Match", "X-CSRF-Token"
        ));
        cors.setExposedHeaders(List.of(
            "ETag", "Retry-After", "X-Request-ID"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

Ví dụ một trích đoạn trong `SecurityFilterChain`:

```java
// Spring Security 6: tích hợp CORS cho filter chain.
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization và CSRF tiếp tục cấu hình riêng
// theo mô hình cookie/session, quyền và bảo vệ dữ liệu ứng dụng.
```

**Không copy cả cấu hình Spring MVC ở mục 26 và cấu hình Spring Security này cùng lúc mà không xác định cách kết hợp**. Chúng là những cách minh họa để chọn **nguồn CORS policy rõ ràng**, tránh nhiều layers thêm ACAO/ACAC mâu thuẫn.

### Thứ tự xử lý kỳ vọng

```text
Browser
  → Gateway / load balancer
  → CORS handling trong security/filter chain
  → Authentication và CSRF cho actual request
  → Authorization / controller
  → Response với ACAO/ACAC đúng cho origin được phép
```

**Không bỏ authentication cho toàn bộ API** chỉ vì preflight không có cookie. Preflight được xét theo CORS policy; actual request vẫn phải trải qua bảo mật đầy đủ.

## 28. Node/Express pseudo-code: chọn origin trước khi phản hồi

Nếu cần hiểu logic độc lập framework, dưới đây là **pseudo-code theo cú pháp JavaScript**, không phải Express middleware hoàn chỉnh:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);
const allowedMethods = new Set(['GET', 'POST', 'PUT']);
const allowedHeaders = new Set([
  'content-type', 'authorization', 'x-csrf-token'
]);

function selectCorsPolicy(origin, requestedMethod, requestedHeaders) {
  if (!allowedOrigins.has(origin)) return null;

  if (requestedMethod !== null && !allowedMethods.has(requestedMethod)) {
    return null;
  }

  for (const name of requestedHeaders) {
    if (!allowedHeaders.has(name.toLowerCase())) return null;
  }

  return {
    allowOrigin: origin,
    allowCredentials: true,
    allowMethods: ['GET', 'POST', 'PUT'],
    allowHeaders: ['Content-Type', 'Authorization', 'X-CSRF-Token']
  };
}
```

**Lưu ý production:**

- Parse và validate Origin/field names bằng HTTP framework; tránh nhận giá trị malformed/multiple headers như một origin đúng.
- Nếu không phải preflight, không có `Access-Control-Request-Method`; mã phải xử lý chính xác.
- Với actual request, header names gửi thực tế có thể khác tên ở preflight; backend vẫn phải validate mọi dữ liệu/credential.
- Không để request method/headers từ attacker làm thay đổi allowlist ngoài ý muốn.
- `Vary` phải **hợp nhất** với values sẵn có, không ghi đè tùy tiện.
- Có thể chọn cách từ chối CORS không phát ACAO, nhưng backend auth/authorization không được phụ thuộc vào việc response thiếu ACAO.
- Nên dùng thư viện/framework CORS được bảo trì thay vì tự triển khai mọi cạnh của Fetch.

## 29. JavaScript Fetch: cách đọc credentialed HTTP response đúng

Một client minh họa:

```js
async function loadAccount() {
  let response;
  try {
    response = await fetch('https://api.example.test/account/me', {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      possibleCauses: [
        'CORS ACAO/ACAC mismatch',
        'TLS/DNS/connection failure',
        'CSP connect-src or mixed content',
        'Abort or browser policy'
      ]
    };
  }

  const contentType = response.headers.get('Content-Type') || '';
  if (response.status === 401) {
    return { kind: 'authentication_required', status: 401 };
  }
  if (response.status === 403) {
    return { kind: 'access_denied', status: 403 };
  }
  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }
  if (!contentType.includes('application/json')) {
    return { kind: 'unexpected_media_type', contentType };
  }
  try {
    return {
      kind: 'success',
      status: response.status,
      body: await response.json()
    };
  } catch {
    return { kind: 'invalid_json' };
  }
}
```

### Vì sao không gán `TypeError` thành `403`?

`fetch()` **không tự reject chỉ vì server trả HTTP `401`, `403`, `404` hoặc `500`** khi actual response có thể được JS đọc. Ngược lại, CORS failure thường khiến Fetch reject như network error **không cung cấp `Response.status`**. Cần kiểm tra Network, Console và gateway logs; không tự suy status.

### Không tự retry POST/PUT sau rejection

Nếu server đã tạo đơn hoặc cập nhật dữ liệu nhưng response thiếu ACAC, JS có thể không đọc được outcome. Retry mù quáng có thể gây thao tác trùng. Thiết kế **idempotency keys, xác minh trạng thái và retry policy** khi cần.

## 30. XMLHttpRequest: `withCredentials` và exact ACAO

Với XHR:

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', 'https://api.example.test/account/me');
xhr.withCredentials = true;

xhr.onload = () => {
  console.log('HTTP status:', xhr.status);
  console.log('Content-Type:', xhr.getResponseHeader('Content-Type'));
};

xhr.onerror = () => {
  console.log('CORS hoặc network failure');
};

xhr.send();
```

`xhr.withCredentials = true` là cơ chế yêu cầu XHR cross-origin với credentials theo quy tắc browser, tương tự nhu cầu `credentials: 'include'` trong Fetch.

Response phải có:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

và cookie policies vẫn áp dụng. **XHR không vượt qua CORS chỉ vì là API cũ**, không đọc `Set-Cookie` bằng `getResponseHeader()` và không chấp nhận wildcard ACAO cho credentialed response.

## 31. `curl`: bốn kiểm thử origin và wildcard

**Lưu ý:** `example.test` là domain minh họa. Hãy thay bằng môi trường được phép; không đưa session cookies/token thật vào terminal logs chia sẻ.

### Test A — Origin được phép

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/account/me
```

Response mong muốn về CORS permission:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store

```

Ở đây `401` chỉ minh họa khi **curl không gửi session cookie hợp lệ**; CORS headers có thể vẫn được phát cho origin được phép. Không coi ACAO/ACAC là bằng chứng đăng nhập.

### Test B — Origin thứ hai trong allowlist

```bash
curl -i \
  -H 'Origin: https://admin.example.test' \
  https://api.example.test/account/me
```

Nếu origin được phép, ACAO nên là:

```http
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

### Test C — Origin không được phép

```bash
curl -i \
  -H 'Origin: https://untrusted.example.org' \
  https://api.example.test/account/me
```

Server không nên cấp credentialed CORS permission cho origin này nếu không có trong allowlist. HTTP status cụ thể do API policy quyết định; **CORS không đòi một status `403` bắt buộc**.

### Test D — Preflight credentialed PUT

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type, x-csrf-token' \
  https://api.example.test/account/settings
```

Kỳ vọng preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Curl chỉ kiểm tra HTTP response của server**. Nó không tự áp dụng Fetch credentials mode, CORS check, cookie store/blocked reasons hay preflight cache như browser. Browser DevTools là nơi xác minh actual behavior.

## 32. Java `HttpClient`: quan sát HTTP, không tự thực thi browser CORS

Java 11+ `java.net.http.HttpClient` có thể lấy status và headers bất kể ACAO/ACAC:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsOriginProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/account/me"))
            .header("Origin", "https://app.example.test")
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP: " + response.statusCode());
        System.out.println("ACAO: " +
            response.headers().firstValue("Access-Control-Allow-Origin")
                .orElse("(missing)"));
        System.out.println("ACAC: " +
            response.headers().firstValue("Access-Control-Allow-Credentials")
                .orElse("(missing)"));
    }
}
```

Code **không tự gửi cookie hay chứng minh user đã được xác thực**, nên có thể nhận `401`. Java client không tự áp dụng SOP/CORS của browser, nhưng server vẫn có thể yêu cầu TLS, authentication, authorization và các điều kiện mạng khác.

**Không dùng “Java/curl đọc được JSON” để kết luận “browser Fetch sẽ đọc được JSON”**. Browser cần đánh giá credentials mode và các response headers CORS.

## 33. DevTools: kiểm tra wildcard và origin được chọn

Mở **Network**, **Console** và **Application/Storage → Cookies** trong browser. Đừng chỉ nhìn một dòng `Access-Control-Allow-Origin`: kiểm tra **cả điều kiện tạo request, preflight, actual response và cookie policy**.

| Thứ tự | Cần kiểm tra | Câu hỏi |
|---|---|---|
| 1 | **Page origin** | `window.location.origin` thực sự là gì? |
| 2 | **Request URL** | API có cùng scheme/host/port với trang không? |
| 3 | **Fetch credentials mode** | `omit`, mặc định `same-origin` hay `include`? |
| 4 | **Request `Origin`** | Trình duyệt gửi serialized origin nào? |
| 5 | **Cookie header/cookie store** | Có cookie phù hợp? Bị block vì SameSite/privacy/expiry không? |
| 6 | **Preflight OPTIONS** | Có do PUT/DELETE/JSON/Authorization/custom headers? |
| 7 | **Preflight ACAO** | Exact origin hay `*`? |
| 8 | **Preflight ACAC** | Có `true` chính xác khi credentials include không? |
| 9 | **ACAM/ACAH** | Method và header names dự kiến đã được cho chưa? |
| 10 | **Actual request** | Có được gửi sau OPTIONS? Có side effect? |
| 11 | **Actual ACAO/ACAC** | Response cuối có exact origin + ACAC true không? |
| 12 | **Multiple CORS headers** | Gateway và backend có phát ACAO trùng/xung đột không? |
| 13 | **`Vary: Origin`** | Có cache variants khi ACAO thay đổi theo Origin không? |
| 14 | **Cache controls** | Có `Cache-Control: private/no-store` cho dữ liệu cá nhân cần thiết không? |
| 15 | **Console errors** | CORS mismatch hay CSP, TLS, mixed content, abort, network failure? |
| 16 | **Redirects** | Origin đích, cookie scopes và response cuối có khác? |
| 17 | **Error path** | `401`/`403`/`502` do filter/gateway hay controller phát? |

### Trường hợp A — Network thấy `200` nhưng Fetch reject

Kiểm tra:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Nếu Fetch dùng `credentials: 'include'`, đây là **lỗi CORS wildcard**. HTTP `200` vẫn có thể là response thật từ server. CORS check của browser có thể từ chối cho JS đọc.

### Trường hợp B — Cookie không xuất hiện dù ACAO/ACAC đúng

Kiểm tra credentials mode, cookie `Domain`/`Path`/`Secure`/`SameSite`, expiry và **blocked/excluded reasons**. ACAO/ACAC không ép gửi cookie.

### Trường hợp C — OPTIONS `204` nhưng PUT không được gửi

Xem preflight ACAO/ACAC, ACAM/ACAH và có wildcard cho include không. `204` **một mình chưa đủ**.

### Trường hợp D — OPTIONS hợp lệ, actual `401`

CORS có thể đúng, còn session/token không hợp lệ. Nếu actual response có ACAO/ACAC đúng, JS đọc được `401`; xử lý authentication thay vì mở CORS.

### Trường hợp E — OPTIONS `401` vì thiếu cookie

Preflight không mang credentials thông thường. Kiểm tra security filter/gateway; không vô hiệu hóa auth ở actual endpoint.

### Trường hợp F — Hai frontend thay phiên bị sai ACAO

`app.example.test` nhận được ACAO `admin.example.test` hoặc ngược lại. Khả năng cache/CDN bỏ qua `Vary: Origin` hoặc một middleware tự ghi đè header. Đối chiếu raw response và cache metadata.

### Trường hợp G — Response có hai ACAO fields

Gateway thêm `*` trong khi Spring thêm exact origin. Browser có thể từ chối vì ACAO không có giá trị hợp lệ duy nhất. Cần xác định một nguồn CORS policy.

### Trường hợp H — `credentials: 'include'` nhưng ACEH `*` không expose ETag

Wildcard ACEH không hoạt động với include. Liệt kê `ETag` cụ thể nếu cần đọc, và nhớ `Set-Cookie` vẫn forbidden.

### Trường hợp I — `GET` không có OPTIONS nhưng CORS lỗi

`GET` với safelisted headers và `credentials: 'include'` có thể **không preflight**. Actual response vẫn cần ACAO exact + ACAC true.

### Trường hợp J — Lần hai PUT không có OPTIONS

Có thể preflight cache còn hợp lệ. Đừng kết luận PUT đã trở thành safelisted method.

### Trường hợp K — JavaScript thấy `TypeError: Failed to fetch`

Không tự quy đổi thành HTTP `403` hoặc `504`. CORS, DNS/TLS, CSP `connect-src`, mixed content, client abort hoặc lỗi kết nối đều có thể làm Fetch reject.

## 34. Bảng 28 tình huống chọn wildcard hay exact origin

Giả định source origin là `https://app.example.test`, API `https://api.example.test`, trừ những hàng có ghi khác:

| # | Tình huống | Chính sách/kết quả mong đợi |
|---|---|---|
| 1 | GET public với mode omit | ACAO `*` có thể phù hợp |
| 2 | GET public với default same-origin, URL cross-origin | ACAO `*` có thể phù hợp |
| 3 | GET public với mode include | **Không** dùng ACAO `*` nếu muốn JS đọc |
| 4 | GET tài khoản với cookie và include | Exact ACAO + ACAC `true` |
| 5 | Include + ACAO `*` + ACAC `true` | CORS **không đạt** |
| 6 | Include + exact ACAO, thiếu ACAC | CORS **không đạt** |
| 7 | Include + exact ACAO, ACAC `True` | CORS **không đạt** |
| 8 | Include + exact ACAO, ACAC `true` | Có thể đạt CORS nếu các điều kiện khác hợp lệ |
| 9 | Include nhưng browser không gửi cookie | Wildcard ACAO **vẫn không hợp lệ** |
| 10 | Source `https://app.example.test`, ACAO `https://example.test` | Không khớp origin |
| 11 | Source HTTPS, ACAO là HTTP cùng hostname | Không khớp scheme |
| 12 | Source port 443, ACAO port 8443 | Không khớp port |
| 13 | ACAO `https://*.example.test` | **Không phải** ACAO serialized origin hợp lệ |
| 14 | ACAO chứa hai origins ngăn dấu phẩy | Không hợp lệ như danh sách ACAO |
| 15 | Hai ACAO fields xung đột | CORS có thể bị từ chối |
| 16 | Server phản chiếu mọi Origin cùng ACAC true | Rủi ro cấp quyền đọc cho website không tin cậy |
| 17 | Server so origin bằng exact allowlist | Hướng thiết kế rõ ràng và phù hợp |
| 18 | Server mở `Origin: null` mặc định với credentials | Rủi ro vì opaque origins |
| 19 | Preflight include có ACAO `*` | Browser không chấp thuận preflight |
| 20 | Preflight include có ACAM `*` cho PUT | Không được hiểu wildcard; liệt kê PUT |
| 21 | Preflight include có ACAH `*` cho X-CSRF-Token | Không được hiểu wildcard; liệt kê tên |
| 22 | Preflight non-include có ACAH `*`, cần Authorization | Authorization cần xử lý **tường minh** |
| 23 | ACEH `*` với mode omit | Có thể expose non-forbidden response headers |
| 24 | ACEH `*` với mode include | Không có wildcard semantics |
| 25 | ACEH `Set-Cookie` với mọi mode | JS không đọc được Set-Cookie |
| 26 | ACAO chọn động theo Origin và có HTTP cache | Xem `Vary: Origin` và cache policy |
| 27 | Request không có Origin | Không tự xem là browser same-origin trusted |
| 28 | Curl đặt Origin giả, đọc response | Không chứng minh browser CORS hoặc user auth |

## 35. Các ngộ nhận thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “`*` ở CORS luôn là mọi thứ.” | Ý nghĩa `*` phụ thuộc **từng header và credentials mode**. |
| “ACAO `*` + ACAC true cho phép mọi cookie.” | Không hợp lệ với credentials mode include. |
| “ACAC true có thể chữa wildcard ACAO.” | Không; cần ACAO origin cụ thể khớp. |
| “Có ACAO exact thì không cần ACAC.” | Với include, cần ACAC `true`. |
| “`Access-Control-Allow-Credentials: false` là cách chuẩn để từ chối.” | Token có ý nghĩa cho phép là `true`; thường bỏ header khi không cho. |
| “`True` và `true` như nhau.” | ACAC cần giá trị chính xác `true`. |
| “Cookie không gửi nên ACAO `*` sẽ hợp lệ với mode include.” | Fetch CORS check dựa trên credentials mode, không dựa vào Cookie trên mạng. |
| “Gắn Authorization đồng nghĩa Fetch include.” | App-supplied Authorization và browser credentials mode là hai cơ chế khác. |
| “Dùng ACAO cho hai origins bằng dấu phẩy.” | ACAO không nhận danh sách kiểu đó. |
| “Phát hai ACAO khác nhau giúp browser tự chọn.” | Multiple/conflicting ACAO có thể khiến CORS failure. |
| “`Access-Control-Allow-Origin: https://*.example.test` hợp lệ.” | Không; ACAO là `*` nguyên token hoặc serialized origin. |
| “Chỉ cần endsWith domain cha là an toàn.” | Không; cần origin trust/ownership, scheme, host, port. |
| “Mọi subdomain cùng công ty đều được coi trusted.” | Subdomain/tenant/staging có thể có mức tin cậy khác. |
| “`Origin: null` chắc là localhost.” | Null có thể là opaque origin không đáng tin. |
| “Thiếu Origin chứng minh browser cùng origin.” | Không; loại client/request có thể khác. |
| “Origin là credential không thể giả.” | HTTP clients ngoài browser có thể tự gắn Origin. |
| “Wildcard ACAM luôn dùng được với include.” | `*` không có wildcard semantics cho include. |
| “ACAM phải chứa OPTIONS vì preflight dùng OPTIONS.” | Quan trọng là method request chính dự kiến. |
| “ACAM cho phép user xóa dữ liệu.” | Authorization vẫn cần kiểm tra user/resource. |
| “Wildcard ACAH cho phép bearer Authorization.” | `Authorization` là non-wildcard request-header name, cần tường minh. |
| “ACAH liệt kê response headers script đọc.” | ACAH cho request headers; ACEH cho response headers. |
| “ACEH `*` mở mọi header với include.” | Không wildcard khi include. |
| “ACEH Set-Cookie giúp đọc session.” | Set-Cookie là forbidden response-header name. |
| “Fetch include buộc cookie phải được gửi.” | Cookie policy/expiry/partitioning vẫn quyết định. |
| “Same-site đồng nghĩa same-origin.” | SOP/CORS xét scheme/host/port; SameSite xét site relation. |
| “SameSite Strict chống mọi CSRF.” | Sibling subdomain và threat model cần đánh giá riêng. |
| “Không có ACAO nghĩa request chưa chạy.” | Request có thể có side effect trước khi browser chặn đọc. |
| “Preflight là một lần gọi thử PUT có body.” | OPTIONS chỉ hỏi policy, không mang body nghiệp vụ. |
| “OPTIONS pass nghĩa user đã đăng nhập.” | Preflight không thay authentication actual request. |
| “`Vary: Origin` tự chia cache theo user.” | Origin không phải user; cần cache controls cho dữ liệu riêng. |
| “Access-Control-Max-Age là TTL cookie.” | Đó là cache kết quả preflight. |
| “GET credentialed luôn gửi OPTIONS.” | Credentials mode một mình không bắt buộc preflight. |
| “Curl thành công nghĩa browser CORS thành công.” | Curl không áp dụng SOP/CORS như browser. |
| “`no-cors` là cách bỏ qua lỗi CORS để đọc JSON.” | Opaque response không cho đọc body/status thật. |
| “HTTP/3 làm thay đổi dấu `*` CORS.” | Framing khác, CORS semantics không đổi. |
| “Fetch reject nghĩa server không ghi dữ liệu.” | Có thể request đã được xử lý trước khi response lỗi/CORS chặn. |

## 36. Bài tập tình huống và đáp án

**Tình huống 1 — ACAO wildcard.** Frontend dùng `credentials: 'include'` gọi `GET /account/me`. Server trả ACAO `*` và ACAC `true`. JavaScript đọc được JSON không?

**Đáp án:** **Không**, vì wildcard ACAO không hợp lệ với mode include. Cần exact origin + ACAC true khi các điều kiện khác phù hợp.

**Tình huống 2 — Không có cookie.** Cùng request trên nhưng cookie đã hết hạn, browser không gửi Cookie. ACAO `*` trở thành hợp lệ?

**Đáp án:** **Không**. CORS check vẫn dựa vào mode include, không phải việc Cookie có xuất hiện.

**Tình huống 3 — Public endpoint.** GET dữ liệu catalog công khai, Fetch mode omit. Có thể dùng ACAO `*`?

**Đáp án:** **Có thể**, nếu API thật sự muốn công bố response cho mọi origins và những điều kiện CORS khác thỏa.

**Tình huống 4 — Exact origin.** Request `Origin: https://app.example.test` và response ACAO `https://app.example.test`, ACAC `true`. Đã chứng minh user có quyền chưa?

**Đáp án:** **Chưa**. Chỉ là CORS permission; backend còn phải xác thực/ủy quyền user.

**Tình huống 5 — Thiếu ACAC.** Browser mode include, ACAO exact nhưng thiếu ACAC. Kết quả?

**Đáp án:** **CORS check thất bại** đối với credentialed response.

**Tình huống 6 — Viết hoa ACAC.** Server trả `Access-Control-Allow-Credentials: True`. Browser coi như `true`?

**Đáp án:** **Không**. Giá trị có ý nghĩa cho phép là `true` chính xác.

**Tình huống 7 — Nhiều origins.** API muốn cho `app` và `admin`, trả ACAO `https://app.example.test, https://admin.example.test`. Đúng chưa?

**Đáp án:** **Sai**. Chọn **một** origin đã khớp allowlist cho mỗi response.

**Tình huống 8 — Wildcard subdomain.** ACAO có `https://*.example.test`. Browser có hiểu như glob không?

**Đáp án:** **Không**. HTTP ACAO không hỗ trợ glob pattern; framework có thể hỗ trợ pattern ở cấu hình nhưng phải trả serialized origin cụ thể.

**Tình huống 9 — Origin con khác.** Request từ `https://app.example.test`, response ACAO `https://example.test`. Có đủ vì cùng registrable domain?

**Đáp án:** **Không**. Exact origin khác host.

**Tình huống 10 — Default port.** Trang `https://app.example.test:443` so với `https://app.example.test`. Có cùng origin không?

**Đáp án:** **Có** sau chuẩn hóa default HTTPS port, nhưng các port phi mặc định là khác origin.

**Tình huống 11 — Http vs Https.** ACAO `http://app.example.test` cho request từ `https://app.example.test`. Hợp lệ?

**Đáp án:** **Không**, scheme khác nhau.

**Tình huống 12 — Origin null.** Một sandboxed frame tạo `Origin: null`. API có nên mặc định trả ACAO null + ACAC true?

**Đáp án:** **Không**, vì nhiều opaque origins có thể serialize `null`. Chỉ cân nhắc với policy rất cụ thể sau đánh giá rủi ro.

**Tình huống 13 — Missing Origin.** API nhận request không có Origin. Có thể coi là “browser same-origin đáng tin”?

**Đáp án:** **Không**. Không suy nguồn/trust chỉ từ việc thiếu header.

**Tình huống 14 — Phản chiếu mọi Origin.** Server đặt ACAO bằng mọi request Origin và ACAC true. Vấn đề?

**Đáp án:** Có thể cho website không tin cậy đọc credentialed response. Cần exact-origin allowlist.

**Tình huống 15 — Suffix matching.** Policy dùng `origin.endsWith('example.test')`. Có đủ không?

**Đáp án:** **Không**. Có rủi ro hostname giả, không kiểm tra scheme/port và subdomain ownership.

**Tình huống 16 — Tenant tùy ý.** Một tenant tự thêm origin của mình vào danh sách được truy cập dữ liệu session của tenant khác. Có an toàn?

**Đáp án:** **Không**. Cần xác minh ownership, ranh giới tenant và quyền tài nguyên riêng.

**Tình huống 17 — Preflight wildcard ACAO.** Browser cần preflight trước PUT include, OPTIONS trả ACAO `*`. PUT thực tế có được gửi?

**Đáp án:** **Không** trong luồng preflight không đạt. Browser từ chối trước khi gửi PUT chính.

**Tình huống 18 — Actual wildcard sau preflight pass.** OPTIONS đúng, PUT được gửi và server trả 200 với ACAO `*`. Thao tác đã cập nhật dữ liệu chưa?

**Đáp án:** **Có thể đã cập nhật**. JS vẫn bị CORS chặn đọc 200, nhưng side effect đã xảy ra.

**Tình huống 19 — ACAM `*`.** Preflight credentialed PUT nhận `Access-Control-Allow-Methods: *`. Đủ chưa?

**Đáp án:** **Không được coi `*` là wildcard** khi mode include; liệt kê PUT tường minh.

**Tình huống 20 — ACAH `*`.** Preflight credentialed có `X-CSRF-Token`; server chỉ trả ACAH `*`. Có nên dựa vào?

**Đáp án:** **Không** với mode include. Liệt kê `X-CSRF-Token` và các header names cần thiết.

**Tình huống 21 — Authorization non-wildcard.** Fetch mode omit nhưng có `Authorization: Bearer ...`; server chỉ ACAH `*`. Có đảm bảo đủ?

**Đáp án:** **Không**. `Authorization` là non-wildcard request-header name; cần khai báo explicit.

**Tình huống 22 — ACEH `*`.** Credentialed GET có ACEH `*`, cần đọc ETag. Có mở tất cả response headers không?

**Đáp án:** **Không** khi mode include; liệt kê `ETag` trong ACEH.

**Tình huống 23 — Set-Cookie.** ACEH có `Set-Cookie`. JS đọc cookie response bằng `headers.get('Set-Cookie')` được không?

**Đáp án:** **Không**. Set-Cookie là forbidden response-header name.

**Tình huống 24 — Cross-origin same-site.** `https://app.example.test` gọi `https://api.example.test`. Cookie SameSite=Lax có thể gửi không?

**Đáp án:** **Có thể** do request same-site, nếu cookie scope và mode include phù hợp. CORS vẫn cần vì khác origin.

**Tình huống 25 — Third-party cookie.** ACAO/ACAC đều đúng nhưng browser chặn third-party cookies. ACAC có buộc cookie gửi không?

**Đáp án:** **Không**. Cookie policies độc lập.

**Tình huống 26 — OPTIONS 401.** Preflight không có cookie nên authentication filter trả 401. Sửa thế nào?

**Đáp án:** Cho CORS processor xử lý preflight đúng policy trước auth bắt buộc; giữ authentication và CSRF protection trên request chính.

**Tình huống 27 — Preflight pass rồi 403.** PUT actual trả `403` dù ACAO/ACAC đúng. Có phải CORS sai?

**Đáp án:** **Không nhất thiết**. Có thể user không được phép thao tác; xem authorization.

**Tình huống 28 — Vary.** Hai origins được phép, CDN trả ACAO của origin A cho origin B. Cần gì?

**Đáp án:** Kiểm tra `Vary: Origin`, cache key, edge config và nguồn phát ACAO; không dùng Vary thay kiểm soát dữ liệu riêng.

**Tình huống 29 — Dữ liệu user trong cache.** API có `Vary: Origin` nhưng shared cache dùng chung cho user A/B cùng origin. Đã an toàn?

**Đáp án:** **Chưa**. User khác nhau vẫn cùng Origin; cần cache controls riêng như `private`/`no-store`, cache key và authorization.

**Tình huống 30 — Lỗi gateway.** API gateway trả 502 không ACAO/ACAC, frontend chỉ thấy Fetch reject. Controller có nhất thiết đã chạy?

**Đáp án:** **Không**. Gateway có thể phát response trước controller; cần chẩn đoán log đúng tầng.

**Tình huống 31 — CORS và CSRF.** Form POST có thể gửi mà không preflight, dù không được đọc response. CORS có đủ chống CSRF?

**Đáp án:** **Không**. Server cần CSRF controls, auth/authorization và cookie policy phù hợp.

**Tình huống 32 — CORS và HTTP versions.** Chuyển API từ HTTP/1.1 sang HTTP/2 có cho dùng ACAO `*` với include không?

**Đáp án:** **Không**. CORS wildcard semantics không thay đổi theo HTTP version.

**Tình huống 33 — Curl.** Curl tự gắn `Origin: https://app.example.test` và đọc response. Có chứng minh browser CORS sẽ đạt không?

**Đáp án:** **Không**. Curl không áp dụng SOP/CORS/credentials mode như browser.

**Tình huống 34 — Opaque response.** Developer dùng `mode: 'no-cors'` rồi thấy `status === 0`. Có phải API trả HTTP status 0?

**Đáp án:** **Không**. Đây thường là opaque filtered response, không phải status HTTP thật.

**Tình huống 35 — Post retry.** POST đã tạo đơn nhưng actual response bị CORS chặn. Nên retry ngay?

**Đáp án:** **Không**. Cần xác minh outcome, idempotency key và retry policy trước khi gửi lại.

## 37. Checklist cấu hình, kiểm thử và triển khai

1. **Xác định source origin** đầy đủ: scheme, hostname, port hiệu dụng.
2. **Phân biệt same-site và same-origin**; sibling subdomains vẫn có thể cross-origin.
3. **Xác định credentials mode thật**: `omit`, `same-origin`, `include`.
4. **Đừng suy credentials mode chỉ từ Cookie hiện diện hay không**.
5. **Với mode include, không dùng ACAO `*`** nếu muốn browser cho JS đọc response.
6. **Dùng ACAO exact serialized origin** sau khi kiểm tra allowlist.
7. **Trả ACAC giá trị chính xác `true`** khi credentialed CORS được thiết kế cho request.
8. **Không gửi ACAO chứa nhiều origins phân tách dấu phẩy**.
9. **Không phát multiple ACAO fields xung đột** giữa proxy và backend.
10. **Không dùng literal `https://*.example.test` làm ACAO**.
11. **Không phản chiếu Origin tùy ý với ACAC true**.
12. **Tránh substring/suffix regex thiếu kiểm soát**; quản lý exact origins và tenant ownership.
13. **Không mặc định cho `Origin: null` hoặc missing Origin** như nguồn tin cậy.
14. **Cho preflight response ACAO/ACAC phù hợp với credentialed request**, cùng ACAM/ACAH cần thiết.
15. **Nhớ preflight thường không có credentials**, không yêu cầu session cookie trên OPTIONS.
16. **Liệt kê methods thực sự cho phép trong ACAM**, tránh dựa vào `*` khi include.
17. **Liệt kê request header names trong ACAH**, đặc biệt `Authorization` và `X-CSRF-Token`.
18. **Nếu cần JS đọc response headers ngoài safelist**, liệt kê ACEH; wildcard ACEH không là wildcard với include.
19. **Không kỳ vọng `Set-Cookie` được expose**, ngay cả khi ACEH chứa tên đó.
20. **Actual response cũng phải có ACAO/ACAC phù hợp**, không chỉ OPTIONS.
21. **Kiểm tra error responses từ security filter/gateway**, không chỉ controller success.
22. **Giữ auth/authorization/CSRF validation trên actual requests**.
23. **Kiểm tra Cookie Domain/Path/Secure/HttpOnly/SameSite/expiry**.
24. **Xem third-party-cookie/partitioning restrictions** khi cookie thiếu.
25. **Thử cả origins bị từ chối và Origin null**, không chỉ happy path.
26. **Nếu chọn ACAO động, dùng `Vary: Origin` phù hợp** và kiểm tra CDN.
27. **Phân biệt preflight cache `Access-Control-Max-Age` và HTTP Cache-Control/Vary**.
28. **Bảo vệ dữ liệu tài khoản khỏi shared caching** bằng chính sách thích hợp.
29. **Kiểm tra redirect chain**, cookie scopes, Authorization và origin cuối.
30. **Không dùng `no-cors` để đọc JSON hoặc vượt ACAO rules**.
31. **Dùng browser DevTools để kiểm tra CORS**, curl/Java chỉ để đối chiếu HTTP.
32. **Không gán HTTP status cho Fetch rejection nếu không có Response đọc được**.
33. **Không retry POST/PUT mù quáng sau lỗi CORS/network** nếu side effect có thể đã xảy ra.
34. **Xác định một tầng trách nhiệm CORS rõ ràng** trong Spring, security filter và gateway.
35. **Kiểm tra qua HTTP/1.1, HTTP/2 và HTTP/3 theo nhu cầu**, nhưng không giả định framing đổi CORS semantics.

**Kết luận:** Dấu `*` trong CORS **không có ý nghĩa giống nhau ở mọi header**. Với **Fetch credentials mode `include`**, ACAO `*` **không hợp lệ**, còn `*` trong ACAM, ACAH và ACEH **không hoạt động như wildcard** theo các quy tắc tương ứng; `Authorization` còn cần được cho phép tường minh ở request headers. Một credentialed API nên **chọn đúng một origin cụ thể từ allowlist đã xác minh**, phản hồi **ACAO exact + ACAC `true`** cho request phù hợp, xử lý `Vary: Origin` và bảo vệ cache. Bất kể CORS policy, **cookie attributes, browser privacy controls, authentication, authorization, CSRF protection và HTTP semantics** vẫn phải được kiểm tra độc lập. Hiểu những ranh giới này giúp frontend và Java API giao tiếp đúng, tránh lỗi wildcard khó chẩn đoán và không mở rộng quyền truy cập dữ liệu ngoài ý muốn.

### Tài liệu tham khảo

- [WHATWG Fetch — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): ACAO/ACAC, phương thức kiểm tra CORS và wildcard với credentials.
- [WHATWG Fetch — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): OPTIONS, allowed methods và allowed request headers.
- [WHATWG Fetch — CORS non-wildcard request-header name](https://fetch.spec.whatwg.org/#cors-non-wildcard-request-header-name): ngoại lệ `Authorization`.
- [WHATWG Fetch — CORS-exposed header-name list](https://fetch.spec.whatwg.org/#cors-exposed-header-name-list): wildcard ACEH và response headers được đọc.
- [WHATWG Fetch — CORS-preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): cache kết quả tiền kiểm.
- [WHATWG Fetch — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): `Set-Cookie` không được JavaScript đọc.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): serialized origin scheme/host/port.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, redirect, status, request/response headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, `Cache-Control`, shared/private cache.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): exact origin và wildcard.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials): giá trị `true`, credentialed requests.
- [MDN — Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers): wildcard request headers và `Authorization`.
- [MDN — Access-Control-Allow-Methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Methods): methods dự kiến trong preflight.
- [MDN — Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers): wildcard theo credentials mode.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): giải thích allowlists, preflight và credentials.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): `omit`, `same-origin`, `include`.
- [Spring Security — CORS integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): Spring Security filter chain và CORS handling.
- [Spring Framework — CORS configuration](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): origins, origin patterns, credentials và Web MVC policy.
