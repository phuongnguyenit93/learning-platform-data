# Cookie giới hạn theo host và cookie chia sẻ cho miền phù hợp

Một ứng dụng tại `https://app.example.com` có thể muốn giữ phiên đăng nhập chỉ trên host đó, hoặc cần chia sẻ một giá trị như `locale=vi` với `api.example.com`, `docs.example.com`. HTTP cookie phân biệt hai mô hình:

- **Host-only cookie:** response `Set-Cookie` **không có thuộc tính `Domain`**. Browser giới hạn cookie vào đúng host đã tạo response.
- **Domain-scoped cookie:** response `Set-Cookie` **có thuộc tính `Domain` hợp lệ**. Browser có thể gửi cookie tới domain đó và các subdomain thực sự của nó, nếu các điều kiện khác thỏa.

Hai cách có đánh đổi rõ ràng: host-only giúp **giảm nơi nhận cookie**; Domain cookie hữu ích khi cần **chia sẻ state giữa các host thuộc miền phù hợp**, nhưng làm tăng bề mặt lộ dữ liệu và phụ thuộc bảo mật giữa các subdomain. **Cookie được gửi đến một host không đồng nghĩa server đó được quyền thực hiện mọi thao tác**: authentication, authorization và quy tắc nghiệp vụ vẫn cần kiểm tra.

Bài thuộc chương **Cookie và trạng thái** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo phạm vi module, ta theo dõi toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, các phiên bản HTTP và kết nối; phân tích cache, redirect, content negotiation, lỗi truyền tải trong ngữ cảnh giữ trạng thái. Trọng tâm bài này là **khi nào nên giữ cookie giới hạn theo một host và khi nào mới nên khai báo Domain để chia sẻ**.

Sau bài học, bạn có thể:

1. Phân biệt host-only với Domain cookie ngay từ `Set-Cookie`, không suy từ tên cookie.
2. Tính domain-match chính xác; hiểu miền cha, subdomain, public suffix và dấu chấm đầu.
3. Giải thích vì sao `Domain=app.example.com` vẫn **khác host-only**.
4. Kết hợp host scope với `Path`, `Secure`, `SameSite`, port, site/origin, CORS và cookie partition.
5. Đánh giá rủi ro credential bị gửi tới subdomain không cần thiết, cookie tossing và session fixation.
6. Thiết kế login cho SPA/BFF/API/SSO dùng phạm vi cookie hợp lý.
7. Chẩn đoán cookie không được gửi bằng HTTP messages, browser DevTools, cURL và Java.

## 1. Quan sát hai cách Set-Cookie ngay trên đường truyền

### 1.1. Không khai báo Domain: cookie chỉ của host phát response

Server tại `https://app.example.com/login` trả:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser lưu `sid` với **host-only flag** cho `app.example.com`. Nó có thể gửi:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: sid=opaque-a

```

Nhưng không tự gửi cookie này khi request có `Host: api.example.com`, `Host: docs.example.com` hoặc `Host: example.com`.

### 1.2. Khai báo Domain: cookie có thể chia sẻ theo miền

Nếu response từ `app.example.com` trả:

```http
HTTP/1.1 200 OK
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax

```

thì browser có thể gửi `Cookie: locale=vi` cho `example.com`, `app.example.com`, `api.example.com`, `docs.example.com` và những subdomain khớp khác.

**Hai cookie vẫn có thể được dùng cùng lúc**: SID giới hạn theo app, locale chia sẻ theo miền. Chia sẻ preference không bắt buộc chia sẻ credential.

## 2. Set-Cookie ở response, Cookie ở request

| Header | Chiều truyền | Nội dung |
|---|---|---|
| **`Set-Cookie`** | Server → client | `name=value` và các attribute như Domain, Path, Secure, HttpOnly |
| **`Cookie`** | Client → server | Các cặp `name=value` đã được user agent chọn |
| **`Authorization`** | Client → server | Credential/token theo cơ chế khác cookie |
| **`Origin`** | Một số request từ browser | Ngữ cảnh origin, không phải identity user |
| **`Location`** | Response redirect/created | URI chuyển tiếp hoặc resource, không phải scope cookie |

Response có thể đặt hai cookie:

```http
Set-Cookie: __Host-sid=opaque-session; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

Request tới `app.example.com` có thể chứa:

```http
Cookie: __Host-sid=opaque-session; locale=vi
```

Request tới `docs.example.com` có thể chứa:

```http
Cookie: locale=vi
```

**Cookie request không chứa `Domain` hay `Path`**. User agent đã dùng metadata để chọn cookie; server nhận name/value nhưng không thể tự khôi phục chính xác scope ban đầu của từng cặp.

### 2.1. Không gộp nhiều Set-Cookie bằng dấu phẩy

Đúng:

```http
Set-Cookie: sid=abc; Path=/; Secure
Set-Cookie: lang=vi; Domain=example.com; Path=/
```

Không dùng:

```http
Set-Cookie: sid=abc; Path=/, lang=vi; Domain=example.com; Path=/
```

`Set-Cookie` không phải header danh sách có thể gộp tùy ý; `Expires=Wed, 09 Jun 2027 10:18:14 GMT` cũng chứa dấu phẩy.

## 3. Host-only không đồng nghĩa same-origin

Một cookie host-only `sid=...; Path=/; Secure` từ `app.example.com`:

| Request | Host khớp? | Cookie có thể gửi? |
|---|---|---|
| `https://app.example.com/account` | Có | Có, nếu các điều kiện khác thỏa |
| `https://app.example.com:8443/account` | Có | Có thể: cookie không tách theo port |
| `https://api.example.com/account` | Không | Không |
| `https://x.app.example.com/account` | Không | Không |
| `https://example.com/account` | Không | Không |
| `http://app.example.com/account` | Có | Không đối với ví dụ có `Secure` |

**Origin** gồm scheme, host và port; **cookie host-only** dùng hostname chứ không coi port là ranh giới riêng. `Secure` mới hạn chế gửi trên kết nối không an toàn theo quy tắc user agent.

Vì thế:

- Đừng dùng port `443` và `8443` trên cùng hostname để cô lập SID.
- Đừng nhầm việc cookie host-only không gửi tới subdomain với việc ứng dụng đã được bảo vệ khỏi XSS.
- Dùng `Secure`, `HttpOnly`, HTTPS và authorization bên cạnh host-only scope.

### 3.1. Host-only có lợi nhưng không là “tự động an toàn”

Host-only thu hẹp số server nhận cookie. Nhưng client tự viết có thể đặt `Cookie` tùy ý; server vẫn phải xác minh giá trị SID, hạn sử dụng, quyền và tình trạng thu hồi. Đây là biện pháp giảm tiếp xúc credential, không thay thế authentication.

## 4. Domain cookie và quy tắc domain-match

`Set-Cookie: locale=vi; Domain=example.com; Path=/` có thể được lưu khi response đến từ host nằm trong domain đó và không vi phạm các ràng buộc khác. Với request đến:

| Request host | Khớp `Domain=example.com`? | Lý do |
|---|---|---|
| `example.com` | Có | Bằng domain |
| `app.example.com` | Có | Subdomain thực sự |
| `a.b.example.com` | Có | Subdomain nhiều cấp |
| `notexample.com` | **Không** | Không có dấu chấm phân cách label |
| `otherexample.com` | **Không** | Hậu tố chuỗi không đủ |
| `example.com.attacker.net` | **Không** | Domain thực là attacker.net |
| `example.net` | Không | Khác domain |

Domain-match không phải phép kiểm tra Java `host.endsWith("example.com")` đơn giản. `notexample.com` cũng kết thúc bằng chuỗi đó nhưng không nằm dưới `example.com`.

### 4.1. Domain cookie dùng cho cả root domain

`Domain=example.com` có thể áp dụng cho chính `example.com` và các subdomain, chứ không phải “chỉ các subdomain”. Nếu trang root domain không đáng tin như ứng dụng chính, cookie chia sẻ có thể bị gửi tới nơi không mong muốn.

### 4.2. Dấu chấm đầu không tạo loại scope riêng

`Domain=.example.com` và `Domain=example.com` được xử lý tương đương theo quy tắc bỏ qua dấu chấm đầu của RFC 6265. Đừng coi dấu chấm đầu là dấu hiệu quyết định host-only.

## 5. Cạm bẫy: Domain bằng host vẫn không phải host-only

Response từ `app.example.com`:

```http
Set-Cookie: sid=A; Path=/; Secure
Set-Cookie: sid=B; Domain=app.example.com; Path=/; Secure
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure
```

| Cookie | Host-only? | `app.example.com` | `x.app.example.com` | `api.example.com` |
|---|---|---|---|---|
| `sid=A`, không có Domain | **Có** | Có | Không | Không |
| `sid=B; Domain=app.example.com` | **Không** | Có | Có | Không |
| `locale=vi; Domain=example.com` | **Không** | Có | Có | Có |

**Việc khai báo Domain, kể cả bằng chính hostname hiện tại, tạo domain-scoped cookie.** Nếu muốn chỉ `app.example.com`, hãy **bỏ hẳn Domain attribute** thay vì đặt `Domain=app.example.com`.

Ba dòng `Set-Cookie` trong ví dụ là **ba phương án để so sánh phạm vi**, không phải khuyến nghị đặt đồng thời hai cookie `sid` cùng tên và Path. Quy tắc lưu đè/đồng tồn tại cần xét khóa cookie và phiên bản user agent; không thiết kế dựa trên giả định cả hai `sid` luôn tồn tại cùng lúc.

### 5.1. Hai cookie cùng tên có thể gây mơ hồ

Ví dụ trên cố ý dùng hai tên `sid` để cho thấy sai lầm triển khai. Cookie cùng tên ở các scope khác nhau có thể gây shadowing hoặc hành vi chọn giá trị khác nhau ở server. Trong hệ thống thật, tránh đặt nhiều SID trùng tên như vậy.

## 6. Một subdomain có thể đặt Domain nào?

Server tại `shop.example.com` có thể yêu cầu:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/
```

nhưng không được yêu cầu một domain không liên quan:

```http
Set-Cookie: sid=x; Domain=unrelated.net; Path=/
```

Cũng không thể đặt:

```http
Set-Cookie: sid=x; Domain=api.example.com; Path=/
```

từ `shop.example.com`: host anh em `api.example.com` không phải domain cha của `shop.example.com`.

Muốn có cookie host-only **của API**, API ở `api.example.com` cần tự phát cookie (hoặc tham gia flow xác thực khiến API phát cookie). Nếu cần chia giữa hai host anh em, `Domain=example.com` là một lựa chọn có thể hợp lệ nhưng **mở rộng tới các host khác** cũng khớp domain.

### 6.1. Đừng cố gán Domain cho localhost/IP như môi trường production

Với hostname nội bộ, `localhost`, IP literal và browser/client khác nhau, cách áp dụng Domain có những giới hạn. Khi làm lab, host-only thường đơn giản hơn. Khi thiết kế triển khai thật, kiểm thử trên hostname thực tế và qua HTTPS.

## 7. Public suffix chặn việc chia cookie cho cả Internet

Một website không được dùng `Domain=com` để cookie lan sang mọi tên miền `.com`. Browser hiện đại dựa vào public suffix restrictions, với các hậu tố có thể gồm nhiều nhãn.

| Response host | Domain muốn đặt | Kết quả thường gặp |
|---|---|---|
| `shop.example.com` | `example.com` | Có thể hợp lệ |
| `shop.example.com` | `com` | Bị chặn do public suffix |
| `shop.example.co.uk` | `example.co.uk` | Có thể hợp lệ |
| `shop.example.co.uk` | `co.uk` | Bị chặn do public suffix |
| `shop.example.com` | `other.net` | Không khớp host phát |

Không tính “domain cha hợp lệ” bằng cách lấy **hai nhãn cuối**, vì `shop.example.co.uk` sẽ cho `co.uk`. Khi thật sự cần tính registrable domain/site, dùng cơ chế/thư viện phù hợp với Public Suffix List thay vì quy tắc chuỗi tự chế.

## 8. Rủi ro khi chia SID cho mọi subdomain

Một tổ chức có thể vận hành:

```text
app.example.com       ứng dụng chính
api.example.com       API
docs.example.com      trang tài liệu/CMS
status.example.com    status page
preview.example.com   môi trường thử nghiệm
```

Cookie:

```http
Set-Cookie: sid=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly
```

có thể được gửi tới **cả các server** trên, nếu các điều kiện còn lại thỏa. Hậu quả:

1. Server docs/status/preview có thể **nhận giá trị SID qua Cookie request header**, dù không cần dùng.
2. Proxy, CDN, access logs hoặc observability trên một subdomain có thể vô ý thu thập credential.
3. Subdomain bên thứ ba, staging hoặc bị chiếm có thể mở rộng rủi ro.
4. Subdomain ít tin cậy có thể cố đặt cookie `sid` với Domain cha, dẫn đến cookie tossing/shadowing.
5. Các ứng dụng có mức tin cậy khác nhau cùng giữ một secret sẽ khó cách ly, thu hồi và kiểm toán.

`HttpOnly` không giấu SID khỏi **server nhận request**; nó chỉ hạn chế JavaScript đọc cookie qua document.cookie. `Secure` không ngăn một server HTTPS được gửi cookie nhìn thấy nó.

### 8.1. Khi nào cookie chung có thể hợp lý?

Một preference ít nhạy cảm như `locale=vi` cho `app` và `docs` có thể được chia có chủ đích, nếu:

- Chủ thể vận hành kiểm soát các host dự kiến.
- Giá trị đã được validate và không cấp quyền.
- Các bên thống nhất scope, expiry, privacy policy.
- Việc đặt/xóa/migration được tài liệu hóa.
- Đã cân nhắc rằng **Domain=example.com** cũng cho các subdomain khác được nhận.

Ngược lại, SID hoặc token quan trọng nên ưu tiên phạm vi nhỏ nhất đủ dùng.

## 9. Prefix __Host- bảo vệ tính host-only cho session cookie

Ví dụ:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Các browser hỗ trợ prefix `__Host-` yêu cầu:

1. Cookie được đặt từ ngữ cảnh bảo mật phù hợp.
2. Có **`Secure`**.
3. Có **`Path=/`**.
4. **Không có `Domain`**.

Vì thế subdomain khác không thể dùng `Domain=example.com` để đặt cookie `__Host-sid` hợp lệ với phạm vi cha.

Sai:

```http
Set-Cookie: __Host-sid=x; Domain=example.com; Path=/; Secure
Set-Cookie: __Host-sid=x; Path=/admin; Secure
```

### 9.1. __Secure- không bắt buộc host-only

```http
Set-Cookie: __Secure-auth=opaque-id; Domain=example.com; Path=/; Secure
```

`__Secure-` yêu cầu Secure và ngữ cảnh bảo mật, nhưng **không cấm Domain**. Vì vậy `__Secure-` không tự hạn chế cookie vào đúng một host.

### 9.2. Prefix không tự xác thực người dùng

Client có thể tự tạo Cookie header; library phi trình duyệt có thể không thực thi hết quy tắc prefix. Server phải xác minh SID/token, kiểm tra TTL, revocation, tenant và quyền resource. Tên `__Host-sid` không thể thay một session store hoặc signature validation.

## 10. Path và những điều kiện khác vẫn cần khớp

Domain/host-only là **một** bước chọn cookie. Sau đó request path, expiry, Secure, SameSite, partition và browser policy vẫn có thể làm cookie không được gửi.

Ví dụ response ở `app.example.com`:

```http
Set-Cookie: a=1; Path=/billing; Secure
Set-Cookie: b=2; Domain=example.com; Path=/billing; Secure
```

Khi request `https://api.example.com/billing/invoices`:

- `a` không gửi vì **khác host**.
- `b` có thể gửi vì host khớp Domain và path khớp `/billing`.

Khi request `https://app.example.com/cart`, cả hai **không được chọn** bởi `Path=/billing` không khớp.

### 10.1. Path-match có ranh giới dấu slash

`Path=/billing` khớp `/billing` và `/billing/invoices` nhưng **không** khớp `/billings`. Đây không phải phép `startsWith` đơn giản.

### 10.2. Path mặc định không luôn là /

Khi response từ `/auth/login` đặt cookie **không có Path**, default-path thường là `/auth`. Cookie này không được gửi tới `/account` mặc dù hostname đúng.

Vì vậy với session cần bao trùm ứng dụng, thường đặt rõ `Path=/`; đây cũng là yêu cầu của `__Host-`.

### 10.3. Chọn cookie là phép giao nhiều điều kiện

```mermaid
flowchart TD
    A["Chuẩn bị request tới URL"] --> B{"Cookie còn hạn, không bị block?"}
    B -->|Không| X["Bỏ cookie"]
    B -->|Có| C{"Host-only: host bằng chính xác, hoặc Domain cookie domain-match?"}
    C -->|Không| X
    C -->|Có| D{"Path-match?"}
    D -->|Không| X
    D -->|Có| E{"Secure, SameSite, partition, credentials, privacy phù hợp?"}
    E -->|Không| X
    E -->|Có| F["Gửi name=value trong Cookie"]
    F --> G["Server xác minh credential và quyền"]
```

Ngay cả khi Domain/Path khớp, một browser có thể **không gửi** do SameSite/third-party blocking hoặc do `fetch` sử dụng credentials mode không phù hợp.


## 11. Same-site khác same-origin và cũng khác Domain cookie

Hai URL `https://app.example.com` và `https://api.example.com`:

- **Khác origin**: hostname khác (origin gồm scheme + host + port).
- **Có thể cùng site**: site trong browser hiện đại thường gắn với scheme và registrable domain.
- **Không có nghĩa tự chia host-only cookie**: cookie host-only đặt từ app không đi sang API.

Một cookie host-only do **api.example.com tự phát** có thể được gửi khi frontend ở app thực hiện cross-origin request tới API, nếu cookie/credentials và CORS policy phù hợp. Cookie host-only do **app.example.com phát** thì vẫn không thuộc API.

| Phép xét | Câu hỏi | Ví dụ |
|---|---|---|
| **Host-only cookie** | Request host có đúng host gốc không? | app cookie không sang api |
| **Domain cookie** | Request host có domain-match Domain không? | Domain=example.com có thể sang api |
| **Same-site** | Ngữ cảnh request có cùng site không? | app HTTPS và api HTTPS có thể same-site |
| **Same-origin** | Scheme + host + port đều bằng nhau không? | app và api khác origin |
| **CORS** | Browser script được gửi/đọc response cross-origin theo policy không? | API cần allow origin khi có credentials |

### 11.1. Schemeful same-site

`https://app.example.com` và `http://api.example.com` có scheme khác nhau; trong mô hình schemeful same-site hiện đại, không tự coi chúng same-site. Thay đổi scheme còn liên quan `Secure`.

**Dù same-site hay cross-site, Domain/host-only vẫn được kiểm tra riêng cho request host.**

### 11.2. Cookie không được phân vùng theo port như origin

Cookie trên `https://app.example.com:443` có thể đủ điều kiện gửi tới `https://app.example.com:8443` nếu host/path và các thuộc tính khác thỏa. Nếu hai ứng dụng có mức tin cậy khác nhau chạy trên cùng hostname nhưng khác port, không được dùng việc khác origin để mặc định chúng có cookie riêng.

## 12. Frontend và API khác subdomain: phương án giữ cookie host-only ở API

Xét:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Frontend gửi yêu cầu login tới `api.example.com`. API tạo session và trả:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-api_sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Vì response đến từ **api.example.com**, cookie không có Domain là **host-only của API**. Những request sau tới API từ frontend có thể mang cookie mà **không cần** `Domain=example.com`.

Fetch phía frontend:

```javascript
const result = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: { "Accept": "application/json" }
});

if (result.status === 401) {
  // Chuyển tới flow đăng nhập phù hợp.
}
```

CORS phía API cần được cấu hình đúng để frontend được đọc response có credentials:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Lưu ý:

1. `credentials: "include"` yêu cầu browser xem xét dùng cookie trong cross-origin fetch.
2. **Host cookie phải thuộc API** vì request URL tới API; cookie của app không tự theo.
3. Với hai HTTPS subdomain cùng site, `SameSite=Lax` có thể phù hợp nếu bối cảnh là same-site; không suy rằng phải đặt `SameSite=None` cho mọi cross-origin fetch.
4. Không dùng `Access-Control-Allow-Origin: *` để cho phép frontend script đọc **credentialed response** theo mô hình CORS thông thường.
5. `credentials: "include"` không vô hiệu hóa Domain/Path/Secure/SameSite/browser privacy policy.
6. CORS chỉ xử lý một phần chính sách cross-origin của browser; **server vẫn phải authentication, authorization và CSRF protection** với request dùng cookie.

### 12.1. Login response có Set-Cookie nhưng browser không lưu?

Hãy kiểm tra browser Network/Storage: response được nhận từ URL nào, có credentials mode phù hợp, Domain/Path hợp lệ, `Secure`/`SameSite` đúng và browser có thông báo cookie blocked không. Việc server in `Set-Cookie` trong log không đủ chứng minh browser đã lưu.

### 12.2. Login từ app host không đặt cookie host-only cho API

Nếu `https://app.example.com/login` trả:

```http
Set-Cookie: __Host-api_sid=opaque-id; Path=/; Secure; HttpOnly
```

thì cookie đó thực tế là host-only cho **app.example.com**, bất kể tên chứa chuỗi `api`. Tên cookie **không quyết định host scope**. Muốn API host-only, API phải là host phát cookie qua response phù hợp.

## 13. Backend for Frontend: giữ session tại app host

Một lựa chọn khác là **Backend for Frontend (BFF)**:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF app.example.com
    participant A as Backend API
    B->>F: POST /login hoặc callback auth
    F->>F: Tạo app session
    F-->>B: Set-Cookie __Host-sid host-only
    B->>F: GET /account + Cookie __Host-sid
    F->>F: Kiểm tra session/CSRF/authorization
    F->>A: Gọi API server-to-server theo trust policy
    A-->>F: Account data
    F-->>B: 200 OK + representation
```

Browser chỉ gửi cookie phiên tới `app.example.com`. BFF dùng kênh bảo vệ riêng để gọi backend. Ưu điểm:

- Không phải chia SID cho mọi `api/docs/status` subdomain.
- Browser có thể dùng same-origin request, giảm nhu cầu cấu hình credentialed cross-origin fetch cho luồng đó.
- BFF có thể tập trung kiểm soát CSRF, auth và chính sách lưu token.

Đánh đổi: BFF có trách nhiệm quản lý session, availability, proxying, caching, latency và authorization. **Không có quy tắc HTTP bắt buộc mọi web app phải dùng BFF.**

## 14. SSO đa subdomain không đồng nghĩa Domain=example.com

Một tổ chức có ba ứng dụng:

```text
app.example.com        ứng dụng A
billing.example.com    ứng dụng B
auth.example.com       identity provider
```

Cách đơn giản “cứ đặt `sid` với `Domain=example.com`” có thể khiến cả app, billing và auth **nhận cùng credential**, dù chúng có session store, policy, privilege và tenant model khác nhau.

Mô hình SSO bài bản có thể là:

1. Người dùng truy cập app A; app A cần xác thực.
2. App A redirect tới identity provider `auth.example.com`.
3. Identity provider dùng **cookie host-only của chính auth.example.com** để nhận phiên IdP, nếu có.
4. Sau flow xác thực (ví dụ Authorization Code + PKCE trong OIDC), app A xác minh kết quả, tạo **session host-only riêng**.
5. Khi truy cập billing, billing có thể khởi tạo flow tương tự; IdP nhận ra phiên ở **auth host**, rồi billing tạo **session riêng của billing host**.
6. Các ứng dụng vẫn kiểm tra authorization riêng, kể cả khi cùng identity.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as app.example.com
    participant I as auth.example.com
    participant D as billing.example.com
    B->>A: GET /account
    A-->>B: Redirect đến IdP
    B->>I: GET /authorize + IdP cookie nếu có
    I-->>B: Auth flow/callback hợp lệ
    B->>A: Callback
    A-->>B: Set-Cookie app SID host-only
    B->>D: GET /invoices
    D-->>B: Redirect đến IdP
    B->>I: GET /authorize + IdP cookie hợp lệ
    I-->>B: Auth flow/callback cho billing
    B->>D: Callback
    D-->>B: Set-Cookie billing SID host-only
```

Sơ đồ rút gọn, không mô tả đầy đủ token, `state`, `nonce`, PKCE, session binding hoặc redirect URI validation. **Cookie Domain rộng không tự thay thế các bước xác minh của SSO**.

## 15. Cookie tossing, shadowing và session fixation

### 15.1. Cookie tossing qua Domain chung

Một subdomain ít đáng tin như `preview.example.com` có thể cố đặt:

```http
Set-Cookie: sid=unexpected-value; Domain=example.com; Path=/; Secure
```

Nếu browser chấp nhận, cookie này có thể được gửi tới `app.example.com` cùng cookie session hợp lệ. Server có thể thấy:

```http
Cookie: sid=unexpected-value; sid=real-session
```

`Cookie` không gửi Domain/Path gốc. Nếu framework chọn cặp đầu/cuối một cách khó đoán, ứng dụng có thể đọc sai session. Hậu quả thực tế phụ thuộc parser, cookie store, quy tắc session và những kiểm soát khác; **không phải mọi trường hợp đều dẫn tới chiếm phiên** nhưng rủi ro là có thật.

### 15.2. Cookie shadowing theo Path

Hai cookie cùng tên có thể có Path khác nhau:

```http
Set-Cookie: sid=root-token; Path=/; Secure
Set-Cookie: sid=settings-token; Path=/settings; Secure
```

Ở `GET /settings` browser có thể gửi cả hai cặp. Không dựa vào thứ tự Cookie để xác thực. Một số user agent sắp xếp theo path length hoặc creation time, nhưng server không được xây logic security trên kỳ vọng ấy.

### 15.3. Session fixation

Nếu một attacker khiến user dùng session ID mà attacker đã biết và server **giữ nguyên ID sau login**, attacker có thể thử dùng lại phiên đã tăng quyền.

Phòng ngừa:

- Tạo SID bằng CSPRNG, đủ entropy và khó dự đoán.
- **Rotate/regenerate SID** khi login hoặc tăng quyền.
- Thu hồi SID cũ theo policy.
- Dùng host-only/`__Host-` khi kiến trúc cho phép.
- Không tin cookie do client tự khai nếu session record/signature không hợp lệ.
- Tránh trùng tên SID và chia Domain rộng với subdomain không đáng tin.

## 16. Xóa và chuyển đổi cookie: name, Domain và Path phải nhất quán

Cookie scope ảnh hưởng việc **cập nhật hoặc xóa**. Một Domain cookie cũ:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Max-Age=86400; Secure
```

Để yêu cầu xóa:

```http
Set-Cookie: locale=; Domain=example.com; Path=/; Max-Age=0; Secure
```

Nếu đổi thành `Path=/docs`, browser có thể giữ cookie cũ ở `Path=/`. Nếu bỏ Domain để chuyển sang host-only, không được mặc định mọi browser sẽ loại bỏ cookie cũ ở Domain scope; cần kiểm tra môi trường và migration thực tế.

Đối với `__Host-sid`:

```http
Set-Cookie: __Host-sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

phải tuân thủ ràng buộc prefix ngay cả khi xóa: `Secure`, `Path=/` và không có `Domain`.

### 16.1. Logout cần thu hồi session phía server

Chỉ xóa cookie tại browser không làm một SID cũ đã lộ trở nên vô hiệu. Server cần invalidate/revoke session/token theo thiết kế, kiểm tra expiry ở mỗi request và cập nhật các session trên thiết bị khác nếu chính sách yêu cầu.

### 16.2. Migration không chỉ đổi một dòng config

Khi thay `Domain=example.com` bằng host-only:

1. Kiểm kê cookie name/Domain/Path ở phiên bản cũ.
2. Chọn cookie name mới hoặc phiên bản mới nếu có nguy cơ shadowing.
3. Xóa cookie cũ bằng Set-Cookie đúng scope từ host có quyền phát.
4. Phát cookie mới với phạm vi nhỏ và thuộc tính bảo mật phù hợp.
5. Kiểm tra browser profile đã tồn tại cookie nhiều tháng, không chỉ profile sạch.
6. Xác minh server không chấp nhận credential cũ sai chính sách.
7. Test các URL đại diện trên app, API, docs và redirect.
8. Nếu có partitioned cookies, xét thêm partition key/privacy behavior theo user agent.

## 17. Host-only và Domain trong cache và logging

Một cookie có scope rộng sẽ được gửi tới nhiều server hơn, kể cả endpoint chỉ phục vụ nội dung công khai. Điều đó có thể tăng dữ liệu xuất hiện ở reverse proxy logs, CDN, APM traces và hệ thống debugging.

**Không log giá trị `Cookie` hoặc `Set-Cookie` chứa session ID thật** nếu không có nhu cầu được kiểm soát và bảo vệ. Ưu tiên request ID, correlation ID không nhạy cảm hoặc giá trị đã được xử lý theo quy định.

### 17.1. Cookie không tự làm response không cacheable

Request có `Cookie` hoặc response có `Set-Cookie` không mặc nhiên bị mọi HTTP cache cấm lưu. Cần xem method, status, `Cache-Control`, `Vary`, cache key và cấu hình CDN.

Ví dụ dữ liệu tài khoản:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

Dùng `private` để hạn chế shared cache, `no-store` để yêu cầu không lưu theo HTTP. Chúng không tự xóa dữ liệu nhạy cảm đã ghi ngoài hệ thống HTTP cache, nên logs/telemetry vẫn cần bảo vệ.

### 17.2. Vary: Cookie không phải giải pháp tổng quát

Nếu response phụ thuộc vào locale cookie:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Trợ giúp</body></html>
```

`Vary: Cookie` có thể tạo nhiều cache variants không cần thiết vì request mang nhiều cookie không liên quan. Với tài liệu công khai, cân nhắc URI theo ngôn ngữ (như `/vi/help`), hoặc cache policy/key chuyên biệt phù hợp. Cookie locale là preference, **không phải bằng chứng về quyền**.

## 18. Redirect sau login: cookie host-only không “đi theo” host mới

Nếu `https://auth.example.com/login` trả:

```http
HTTP/1.1 303 See Other
Location: https://app.example.com/account
Set-Cookie: sid=idp-session; Path=/; Secure; HttpOnly; SameSite=Lax

```

cookie không có Domain ở đây thuộc **auth.example.com**, không phải app host. Khi follow redirect đến app, browser **lại chọn cookie theo URL đích** và không tự gửi cookie host-only của auth.

Đây không phải bug redirect; nó là cách hoạt động đúng của cookie scope. Hệ thống cần một auth flow tạo app session hợp lệ, hoặc một kiến trúc sharing có chủ đích và threat model.

### 18.1. Các status redirect có ảnh hưởng đến method

| Status | Ý nghĩa chính |
|---|---|
| `301`/`302` | Có quy tắc tương thích lịch sử liên quan POST ở một số client |
| **`303 See Other`** | Hướng client đọc kết quả bằng GET |
| **`307 Temporary Redirect`** | Giữ method khi follow |
| **`308 Permanent Redirect`** | Giữ method khi follow, chuyển lâu dài |

Một `Set-Cookie` trên response 303 có thể được user agent xử lý theo cookie policy. Nhưng khi request mới tới URI trong `Location`, scope được **đánh giá lại**. Không chuyển token nhạy cảm sang host ngoài dự định bằng auto-follow 307/308 thiếu kiểm tra.

### 18.2. Không dùng SID trong query để “sửa” host-only

Sai:

```http
Location: https://app.example.com/account?sid=idp-session
```

Đưa SID vào URL làm tăng rủi ro xuất hiện trong history, logs, analytics và shared links. Cần dùng một authentication flow đúng (code/state/PKCE và server session) thay vì lách bằng query secret.

## 19. Cookie Partitioned: host/domain không còn là toàn bộ khóa ngữ cảnh

Một số browser hỗ trợ cookie partitioning, ví dụ CHIPS:

```http
Set-Cookie: widgetSession=opaque-id; Secure; SameSite=None; Path=/; Partitioned
```

Một partitioned cookie có thể được ràng buộc thêm với **top-level site** hoặc partition key liên quan. Cùng cookie host/domain/path/name trong hai top-level sites khác nhau có thể thành những cookie stores khác nhau.

Điều đó **không đồng nghĩa `Domain=example.com` sẽ vượt mọi phân vùng**. Domain matching vẫn cần được kiểm tra, đồng thời các rule partition/privacy cũng áp dụng. Hỗ trợ cookie extension khác nhau theo browser/client/version; cần kiểm thử thực tế, không suy từ cURL hoặc Java CookieManager.

### 19.1. Third-party cookie blocking

Ngay cả cookie `SameSite=None; Secure` cũng có thể bị browser chặn trong third-party contexts. Khi thiết kế widget nhúng, federation hoặc trang thanh toán, không hứa rằng chia cookie Domain sẽ làm cookie luôn được gửi trong mọi iframe.

## 20. Bảo mật: Domain cookie không thay authentication, CORS hay CSRF

### 20.1. CSRF

Browser có thể tự gửi cookie trong những request phù hợp; một site độc hại có thể cố gây request có credentials mà không cần đọc response. **Domain/Path không phải CSRF token.** Phòng vệ bằng:

- Giữ `GET`/`HEAD` safe, không hủy đơn hoặc chuyển tiền bằng GET.
- Dùng CSRF token hoặc các cơ chế bảo vệ tương đương phù hợp với cookie-based authentication và threat model.
- Kiểm tra Origin/Referer khi thích hợp, sử dụng SameSite chính xác.
- Kiểm tra authorization ở server cho từng resource/operation.

### 20.2. XSS

`HttpOnly` ngăn JavaScript đọc SID qua `document.cookie` nhưng không ngăn script XSS thực hiện các HTTP requests từ origin hợp lệ. Cần output encoding, CSP phù hợp, tránh DOM injection, kiểm tra quyền và bảo vệ nội dung nhạy cảm.

### 20.3. Cookie từ client là dữ liệu chưa tin cậy

`Cookie: role=admin` không chứng minh user có vai trò admin; `Cookie: sid=...` không chứng minh session chưa bị thu hồi. Dùng xác minh server-side hoặc token signature verification, cộng với kiểm tra quyền/tenant thực tế.

### 20.4. CORS không mở rộng host scope

`Access-Control-Allow-Origin` và `Access-Control-Allow-Credentials` quyết định trình duyệt có thể cho script đọc credentialed cross-origin response theo điều kiện; chúng **không chuyển một cookie host-only của app sang API host**. CORS thành công cũng không tự chứng minh user được quyền thao tác.

## 21. HTTP/1.1, HTTP/2 và HTTP/3: cookie scope vẫn giữ nguyên

| Phiên bản | Phương thức truyền | Cookie scope |
|---|---|---|
| HTTP/1.1 | Request line/headers/body, persistent TCP khi có thể | Host-only/Domain rules giữ nguyên |
| HTTP/2 | Pseudo-headers, frames và nhiều streams trên TCP | Domain/Path vẫn được cookie jar chọn |
| HTTP/3 | HTTP message trên QUIC | Không biến connection thành session user |

Diễn giải HTTP/2 request:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /account
cookie = __Host-api_sid=opaque-id
```

HTTP/2 có thể tách Cookie thành nhiều field khi truyền để hỗ trợ nén, với quy tắc ghép khi chuyển sang HTTP/1.1. **Không gộp response Set-Cookie bằng dấu phẩy**.

### 21.1. Connection reuse không phải user session

Không được lưu “user đang đăng nhập của socket này” rồi mặc định mọi request qua socket thuộc cùng user. HTTP/2 multiplex streams và proxy/connection pool có thể tái sử dụng kết nối. Request phải mang credential hợp lệ qua cơ chế ứng dụng; một user đổi Wi-Fi/TCP connection vẫn có thể giữ session nhờ cookie đúng scope.

### 21.2. Lỗi transport không tự có status HTTP

DNS/TLS/TCP/QUIC lỗi trước response nghĩa là **chưa có HTTP status để đọc**. Gateway có thể trả `502`/`504`, nhưng điều đó không chứng minh origin đã/không xử lý request. Cookie đúng scope không tự bảo đảm transaction đã commit.


## 22. Thực hành cURL: xem cookie jar và so sánh request tới các subdomain

Các host `app.example.com` và `api.example.com` ở đây **chỉ minh họa**. Ví dụ không khẳng định endpoint tồn tại. Chỉ thực hiện login trên hệ thống lab được phép, không dùng SID/password thật trong log, source code hoặc ticket.

### 22.1. Quan sát response Set-Cookie

```bash
curl -i 'https://app.example.com/login'
```

`-i` in response headers cùng body (nếu có). Đọc từng dòng `Set-Cookie` và xác định:

- Cookie nào không có Domain (host-only).
- Cookie nào có `Domain=example.com`.
- Cookie nào có `Path=/` hay Path khác.
- Có `Secure`, `HttpOnly`, `SameSite` và thời hạn không.
- Có `Location` redirect sang host khác không.

Nếu GET trang login không có cookie cũng không có gì bất thường: **không có quy tắc mọi GET phải đặt cookie**.

### 22.2. POST login và ghi cookie jar

```bash
# Chỉ là demo credential, không dùng trên môi trường thật.
curl -i \
  --cookie-jar cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"user":"linh","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường khiến cURL gửi POST; `--cookie-jar` ghi những cookie được client chấp nhận vào file sau request. **Không in cookie jar thật ra chat/Git**. Password đặt trên command line có thể bị lưu trong shell history hoặc hiện trong process list; môi trường thực tế cần secret management phù hợp.

### 22.3. Cùng cookie jar, ba request với host khác nhau

```bash
curl -i --cookie cookies-lab.txt \
  'https://app.example.com/account'

curl -i --cookie cookies-lab.txt \
  'https://api.example.com/account'

curl -i --cookie cookies-lab.txt \
  'https://docs.example.com/help'
```

Nếu cookie SID được đặt **host-only bởi app**, nó không được jar tự chọn cho API/docs. Nếu cookie locale có `Domain=example.com; Path=/`, nó có thể được chọn cho cả ba request, trừ các điều kiện khác.

Đừng suy từ response `401` rằng cookie “chắc chắn không gửi”; có thể browser/client **đã gửi** nhưng server từ chối SID hoặc caller thiếu quyền.

### 22.4. Vừa đọc vừa cập nhật jar

```bash
curl -i \
  --cookie cookies-lab.txt \
  --cookie-jar cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` dùng cookies trong file; `--cookie-jar` ghi trạng thái cookie sau response. File có thể chứa session ID, cần giới hạn quyền và xóa khi kết thúc lab.

### 22.5. cURL không phải browser

cURL có cookie jar nhưng không áp dụng CORS như browser và không nhất thiết mô phỏng SameSite, Partitioned/CHIPS hay các chính sách chặn third-party cookie của một trình duyệt cụ thể. **cURL gửi cookie được không chứng minh frontend cross-origin fetch cũng gửi**.

Khi dùng Windows PowerShell 5.1, gọi `curl.exe` nếu cần cURL thật; ký tự `\` nối dòng trong ví dụ là cú pháp shell Unix.

## 23. Browser DevTools: nhận diện host-only và Domain cookie

Trong Chrome/Firefox/Safari hoặc browser tương đương, tên tab có thể khác nhau; thường dùng **Network** và **Application/Storage → Cookies**.

### 23.1. Quy trình quan sát

1. Mở trang login trên môi trường test.
2. Trong Network, chọn **response đặt cookie** và đọc `Request URL` trước, đặc biệt hostname.
3. Đọc từng `Set-Cookie` response header, xác định có/không có `Domain`.
4. Xem cookie storage: **Name, Domain, Path, Secure, HttpOnly, SameSite, expiry** và cảnh báo blocked. Giao diện có thể hiển thị domain dưới các dạng khác nhau; **phải kết hợp với Set-Cookie gốc** để phân biệt host-only nếu UI không cung cấp cờ rõ ràng.
5. Chọn request `https://app.example.com/account` và xem phần Request Headers → `Cookie`.
6. Chọn request `https://api.example.com/account` và so sánh.
7. Nếu một cookie không được gửi, kiểm tra **host-only/domain-match** trước; sau đó Path/Secure/SameSite/credentials/privacy.
8. Nếu cookie được gửi nhưng response `401`/`403`, chuyển sang kiểm tra session validation/authorization ở server.
9. Nếu có nhiều cookie cùng tên, xem những scope và thời điểm phát cookie để tìm shadowing.
10. Chỉ thu thập metadata đã làm sạch khi ghi bug report, **không sao chép SID thật**.

### 23.2. JavaScript không phải nguồn xem tất cả cookie

`document.cookie` không thể đọc HttpOnly cookies. Browser Fetch cũng lọc `Set-Cookie` khỏi response headers được frontend script thấy:

```javascript
const response = await fetch("/account", {
  credentials: "same-origin"
});
console.log(response.headers.get("Set-Cookie")); // null trong browser Fetch
```

`null` không chứng minh browser chưa lưu cookie. Ngược lại, `document.cookie` không thấy SID có thể đơn giản là `HttpOnly` được áp dụng đúng.

### 23.3. Đừng tự gắn Cookie header từ browser JavaScript

`Cookie` là request header mà browser quản lý; frontend Fetch thông thường không được tự đặt giá trị tùy ý. Để gửi cookie tới API khác origin, cần thiết kế **cookie do đúng host phát**, credentials mode, CORS, SameSite và chính sách user agent đúng, không dùng `headers: {Cookie: ...}` để lách.

## 24. Java 11+ HttpClient với CookieManager

Trong Java, `HttpClient` có thể dùng `CookieManager` để lưu cookie từ response và chọn gửi theo URI. Ví dụ dùng host và credentials giả định:

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CookieHostScopeExample {

    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager cookies = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(cookies)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Giả định endpoint ở app.example.com đặt session cookie host-only.
        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"user\":\"linh\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        int status = loginResponse.statusCode();
        System.out.println("Login status: " + status);
        // KHÔNG log response Set-Cookie hoặc giá trị session ID.

        if (status != 200 && status != 204 && status != 303) {
            return;
        }

        // Cùng host app.example.com, cookie jar có thể gửi SID hợp lệ.
        HttpRequest appRequest = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> appResponse = client.send(
                appRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("App status: " + appResponse.statusCode());

        // Khác host: không mặc định nhận cookie host-only của app.
        HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/account"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> apiResponse = client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("API status: " + apiResponse.statusCode());

        // Hai status trên KHÔNG đủ để chứng minh cookie scope:
        // cần kiểm tra Set-Cookie gốc, cookie jar và auth middleware.
    }
}
```

**Ý nghĩa:**

- `CookieManager` là cơ chế lưu/chọn cookie của Java client; không cần tự xây header `Cookie`.
- Hai requests ở hai hostname kiểm tra tình huống Domain/host-only thực tế.
- `Redirect.NEVER` để khi phân tích có thể thấy response 303 riêng, không tự theo sang host khác.
- `200`/`401`/`403` phải được đọc theo API contract, không quy tất cả lỗi thành Domain.
- **Java CookieManager không phải browser**: không giả định nó triển khai đầy đủ SameSite, third-party blocking, cookie prefix và partitioned cookies như Chrome/Firefox/Safari.
- Đoạn code **không phải chương trình thực thi được với example.com**, chỉ minh họa thư viện, thiếu production security/CSRF/secret management.

### 24.1. Không tự suy host-only từ chỉ một field trong Java

Các HTTP cookie libraries có thể biểu diễn metadata Domain khác nhau; việc xem một `HttpCookie.getDomain()` **không phải lúc nào cũng đủ để khôi phục host-only flag như browser**. Khi cần kiểm định host-only đúng chuẩn, xem response Set-Cookie **có hay không có Domain attribute**, cùng hành vi chọn cookie trong môi trường đích.

## 25. Java Servlet: đặt preference chung hay session host-only

Đối với Jakarta Servlet, ví dụ đặt **preference locale** dùng chung trong miền phù hợp:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class LanguageCookie {

    public static void setLocale(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setDomain("example.com"); // Chỉ nếu cần chia sẻ.
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(2592000);
        // Jakarta Servlet 6.0+ có setAttribute cho thuộc tính mở rộng.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

Nếu chỉ cần preference ở chính host, **bỏ `cookie.setDomain(...)`**; như vậy browser có thể tạo host-only cookie khi response được gửi từ host đó.

### 25.1. Session cookie và __Host-

Đối với session login, thường nên để servlet container/framework quản lý session ID, `JSESSIONID` hoặc cookie cấu hình riêng. Kiểm soát Secure, HttpOnly, SameSite, Path và **Domain bỏ trống khi cần host-only**, cùng rotation khi login và timeout/revocation.

Nếu có thể dùng tên `__Host-sid`, phải cấu hình **`Secure`, `Path=/` và không có Domain**, được phát trên secure origin. Nhưng đừng tùy tiện đổi tên session cookie mặc định của container mà không kiểm thử toàn bộ auth flow.

### 25.2. Phân biệt ứng dụng tại app và API tại api

Nếu một Servlet ở `app.example.com` gọi:

```java
Cookie cookie = new Cookie("sid", "opaque-demo");
cookie.setDomain("api.example.com");
response.addCookie(cookie);
```

browser sẽ không chấp nhận Domain không khớp host phát cookie. **Không dùng Java API để vượt giới hạn browser**. Thay vào đó để API phát cookie host-only của API trong một flow hợp lệ, hoặc thiết kế SSO/BFF.

### 25.3. Request Servlet không chứa Domain của từng cookie

`request.getCookies()` chỉ cung cấp các cookie-pairs mà client đã gửi, không cho biết chính xác mỗi cookie ban đầu có Domain/Path nào. Ứng dụng không thể dựa vào cặp được gửi để khôi phục metadata browser store một cách chắc chắn. Với duplicate names, tránh dùng một cách chọn cặp mơ hồ để quyết định session.

## 26. Bảng chẩn đoán host-only vs Domain cookie

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Đăng nhập app thành công, API vẫn `401` | Cookie SID host-only của app không đi tới API | Để API phát cookie host-only riêng, BFF hoặc auth flow phù hợp |
| `Domain=app.example.com` vẫn gửi tới `dev.app.example.com` | Đây là Domain cookie, không host-only | Bỏ attribute Domain khi muốn host-only |
| `Domain=example.com` gửi tới docs/status | Cookie chung quá rộng | Thu hẹp scope, tách cookie preference và SID |
| `Domain=unrelated.net` bị browser bỏ | Domain không khớp host phát | Chỉ dùng Domain hợp lệ |
| `Domain=com` bị chặn | Public suffix | Dùng registrable domain phù hợp hoặc host-only |
| `Domain=.example.com` không hoạt động khác `Domain=example.com` | Dấu chấm đầu bị bỏ qua | Đừng suy scope từ dấu chấm đầu |
| Cookie từ `/auth/login` không gửi ở `/account` | Default `Path=/auth` | Đặt `Path=/` nếu toàn app cần |
| Host trùng nhưng request HTTP không gửi SID | Cookie có `Secure` | Dùng HTTPS, không tắt Secure production |
| Cookie xuất hiện ở port khác cùng host | Cookie không tách theo port | Không dùng port làm ranh giới bảo mật |
| `__Host-sid` bị từ chối | Có Domain, thiếu Secure, Path khác / | Sửa prefix constraints |
| Có hai `sid` trong Cookie header | Cookie trùng tên/scope chồng lấn | Migration, tên mới, host-only, xử lý duplicate |
| Logout xong cookie cũ vẫn còn | Sai Domain/Path của cookie xóa | Xóa đúng name/scope và revoke session |
| Domain/Path đúng mà frontend fetch không có cookie | Credentials mode, SameSite, privacy | DevTools Network/Storage/CORS |
| CORS thành công nhưng API trả `403` | Thiếu quyền tài nguyên | Kiểm tra authorization, không mở Domain để “chữa” |
| CDN gửi dữ liệu user A cho B | Cache shared sai policy/key | `private`/`no-store`, authz, CDN config |
| `431 Request Header Fields Too Large` | Quá nhiều cookie hoặc quá lớn | Giảm cookie, hạn chế scope và kích thước |
| `502/504` sau POST và client thử lại gây trùng | Retry unsafe request không được kiểm soát | Đối soát operation, idempotency key theo API |
| cURL gửi được cookie nhưng browser iframe không | Browser third-party/partition policy | Kiểm thử browser và site context |
| HTTP/2 sang HTTP/1.1 mất cookie | Proxy chuyển header sai | Kiểm tra Cookie/Set-Cookie forwarding, không gộp Set-Cookie |

### 26.1. Quy trình kiểm tra theo đúng lớp

1. **Response tạo cookie từ URL nào?** Xác định scheme, hostname, port và path.
2. **Set-Cookie có Domain hay không?** Không có là host-only; có hợp lệ là domain-scoped.
3. **Domain-match thế nào?** So sánh request hostname, không dùng `endsWith` sai.
4. **Public suffix có chặn Domain không?** Kiểm tra domain được phép và registrable domain.
5. **Path có khớp không?** Tính default-path nếu response bỏ Path.
6. **Secure, SameSite, expiry và privacy policy?** Cookie còn sống, URL HTTPS, ngữ cảnh site thích hợp?
7. **Nếu cross-origin:** fetch credentials mode, CORS/Origin, preflight và browser restrictions?
8. **Nếu có redirect:** request mới đến host nào và cookie có được chọn lại không?
9. **Nếu có trùng tên:** server parser nhận bao nhiêu cặp, có cookie cũ ở scope khác không?
10. **Nếu gửi Cookie nhưng `401`:** kiểm tra session validation, TTL và revocation.
11. **Nếu `403`:** kiểm tra quyền tài nguyên/tenant; Domain không cấp quyền.
12. **Nếu dữ liệu stale/lộ:** cache key, Cache-Control, Vary và shared CDN.
13. **Nếu lỗi truyền tải:** đã có HTTP status chưa, hay chỉ DNS/TLS/timeout?
14. **Giữ kín credential:** bug report chỉ chứa metadata scope, request ID đã làm sạch.

## 27. Câu hỏi tự kiểm tra

**Câu 1.** Response từ `app.example.com` đặt `Set-Cookie: sid=A; Path=/`. Đây là cookie loại nào?

*Đáp án:* Host-only. Không khai báo Domain nên chỉ khớp host `app.example.com`.

**Câu 2.** Cookie host-only của `app.example.com` có tự gửi sang `api.example.com` vì cả hai same-site không?

*Đáp án:* Không. Same-site không thay host-only host matching.

**Câu 3.** Response từ `app.example.com` có `Domain=example.com`. Cookie có thể đi tới `docs.example.com` không?

*Đáp án:* Có, nếu các điều kiện Path, Secure, SameSite, expiry, privacy policy v.v. cho phép.

**Câu 4.** `Domain=example.com` có gửi tới chính `example.com` không?

*Đáp án:* Có. Domain cookie áp dụng cả domain khai báo và các subdomain phù hợp.

**Câu 5.** `Domain=example.com` có khớp `notexample.com` không?

*Đáp án:* Không, vì thiếu ranh giới dấu chấm trước domain.

**Câu 6.** `Domain=app.example.com` từ app có phải host-only không?

*Đáp án:* Không. Có Domain attribute thì là domain-scoped; còn có thể khớp `x.app.example.com`.

**Câu 7.** `Domain=.example.com` và `Domain=example.com` có khác nhau vì dấu chấm đầu không?

*Đáp án:* Không theo quy tắc xử lý RFC 6265; dấu chấm đầu bị bỏ qua.

**Câu 8.** Server tại `shop.example.com` có được đặt `Domain=api.example.com` không?

*Đáp án:* Không. Sibling host đó không domain-match host phát cookie.

**Câu 9.** Vì sao `Domain=co.uk` thường bị browser từ chối khi site ở `example.co.uk`?

*Đáp án:* `co.uk` là public suffix, không phải miền có thể chia cookie cho toàn bộ các site khác nhau.

**Câu 10.** Cookie host-only có tách biệt hai port trên cùng host không?

*Đáp án:* Không. Cookie selection không dùng port như origin, cần tổ chức trust boundary khác.

**Câu 11.** Host-only tự bảo đảm cookie không gửi qua HTTP chưa mã hóa không?

*Đáp án:* Không. Cần `Secure` và HTTPS; host-only chỉ giới hạn hostname.

**Câu 12.** Cookie `__Secure-auth` có bảo đảm không có Domain không?

*Đáp án:* Không. Prefix `__Secure-` yêu cầu Secure/secure origin nhưng vẫn cho Domain hợp lệ.

**Câu 13.** Cookie `__Host-sid` có được đặt với `Domain=example.com` không?

*Đáp án:* Không với user agent hỗ trợ prefix; __Host- bắt buộc không có Domain, có Secure và Path=/.

**Câu 14.** Cookie `Domain=example.com; Path=/billing` có gửi tới `api.example.com/cart` không?

*Đáp án:* Không. Domain có thể khớp nhưng Path không khớp.

**Câu 15.** Response từ `/auth/login` không có Path thường tạo default-path nào?

*Đáp án:* `/auth`, vì default-path dựa trên request path tạo cookie.

**Câu 16.** Một server có thể biết cookie nhận qua `Cookie: sid=A` từng có Domain nào không?

*Đáp án:* Không từ riêng Cookie header; Domain/Path đã được user agent xử lý khi chọn cookie.

**Câu 17.** Có `Cookie: role=admin` thì server có được cấp quyền admin ngay không?

*Đáp án:* Không. Cookie value do client kiểm soát; cần identity đã xác thực và authorization.

**Câu 18.** Frontend gọi API cross-origin và API có cookie host-only riêng. Có bắt buộc dùng Domain chung không?

*Đáp án:* Không. Host-only do API phát có thể được gửi đến chính API nếu credentials mode và cookie policies phù hợp.

**Câu 19.** `credentials: "include"` có buộc browser gửi cookie dù Domain sai không?

*Đáp án:* Không. Credentials mode không vượt Domain/Path/SameSite/Secure/expiry/privacy rules.

**Câu 20.** CORS thành công có chứng minh user có quyền đọc hóa đơn không?

*Đáp án:* Không. CORS kiểm soát browser cross-origin, còn authorization là việc server xác minh quyền tài nguyên.

**Câu 21.** Có thể dùng một `Domain=example.com` SID thay toàn bộ flow SSO đa ứng dụng không?

*Đáp án:* Không mặc định. SSO cần xác thực và quản lý phiên/quyền giữa các ứng dụng theo giao thức/hợp đồng riêng.

**Câu 22.** Cookie Domain chung có thể làm server docs nhận SID mặc dù không cần không?

*Đáp án:* Có. Đó là lý do cần cân nhắc least exposure của credential.

**Câu 23.** Một subdomain có thể cố đặt cookie cùng tên với app session bằng Domain cha không?

*Đáp án:* Có thể nếu Domain hợp lệ; rủi ro cookie tossing/shadowing cần được giảm bằng scope chặt, prefix và xác minh phiên.

**Câu 24.** Xóa cookie bằng `Max-Age=0` nhưng Path/Domain khác cookie cũ có chắc xóa được không?

*Đáp án:* Không. Cần phù hợp name/scope của cookie cần xóa và browser policy.

**Câu 25.** Khi logout xóa cookie browser, session cũ đã tự hết hiệu lực ở mọi thiết bị chưa?

*Đáp án:* Không. Cần invalidate/revoke session hoặc chính sách thu hồi tương ứng ở server.

**Câu 26.** cURL gửi cookie thành công có chứng minh một browser third-party iframe cũng gửi không?

*Đáp án:* Không. Browser có SameSite/third-party cookie restrictions/partitioning khác cURL.

**Câu 27.** Hai request đến app và API trên cùng HTTP/2 connection có tự nhận cùng cookie/session không?

*Đáp án:* Không. Cookie được chọn theo từng request URL/scope; connection không phải user session.

**Câu 28.** POST bị timeout sau khi server tạo đơn. Cùng cookie retry có chắc không trùng không?

*Đáp án:* Không. Cookie là context caller; cần idempotency key hoặc đối soát theo hợp đồng API.

## 28. Ghi nhớ để áp dụng

**Host-only cookie = không có Domain attribute** trong `Set-Cookie`, chỉ được chọn cho đúng hostname phát cookie. **Domain-scoped cookie = có Domain hợp lệ**, có thể gửi tới domain khai báo và các subdomain thực sự khớp. `Domain=app.example.com` **vẫn không phải host-only**, còn dấu chấm đầu của `Domain=.example.com` không tạo loại phạm vi riêng. Không đặt cookie cho sibling domain không liên quan hoặc public suffix.

**Chia cookie làm tăng phạm vi nhận dữ liệu.** Dùng Domain cookie có chủ đích cho preference chung khi hợp lý, nhưng cân nhắc kỹ nếu đó là SID hoặc token: server docs/status/preview và các subdomain không cần thiết có thể nhận credential. Với phiên quan trọng, ưu tiên phạm vi nhỏ nhất, `Secure`, `HttpOnly`, `SameSite`, `__Host-` khi phù hợp, vòng đời/rotation/revocation và authorization.

**Host-only không đồng nghĩa same-origin**, cũng không tự chặn HTTP hoặc chia theo port. CORS, SameSite, cookie Domain/Path và credentials mode là những phép kiểm tra khác nhau. Frontend và API ở hai subdomain có thể dùng **API host-only session cookie** do API phát; BFF có thể giữ app host-only cookie; SSO có thể cấp session riêng cho mỗi app qua auth flow. **Không buộc phải chia `Domain=example.com`** chỉ vì frontend gọi API.

Để chẩn đoán, xem **response Set-Cookie → cookie jar → request Cookie** theo đúng request URL, kết hợp method/status, redirect, cache, content negotiation và lỗi DNS/TLS/transport. HTTP/1.1–HTTP/3 khác cách truyền nhưng không thay host-only/domain-match của cookie.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cơ chế lưu cookie và thuật toán domain-match.
- [RFC 6265 — mục 5.1.3 Domain Matching](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.3): domain và subdomain matching.
- [RFC 6265 — mục 5.2.3 Domain Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.3): cách xử lý Domain.
- [RFC 6265 — mục 5.1.4 Paths and Path-Match](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.4): Path/default-path.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request, method, headers và redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): private/no-store và cache validation.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Domain, Path, prefixes, Secure, SameSite.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie jar, expiry và privacy restrictions.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS và cross-origin requests.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, host-only cookies và SID lifecycle.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF protection với cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): phiên bản truyền có chung ngữ nghĩa cookie HTTP.
