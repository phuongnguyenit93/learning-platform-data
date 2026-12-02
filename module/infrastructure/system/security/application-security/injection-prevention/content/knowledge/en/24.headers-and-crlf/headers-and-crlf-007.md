# Location header: chống CRLF injection và open redirect trong HTTP redirect

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích `Location` là HTTP response header dùng trong các phản hồi **3xx redirect** và **201 Created**, đồng thời phân biệt hai ngữ nghĩa này.
2. Nhận diện hai lớp lỗi độc lập khi xây `Location` từ dữ liệu không tin cậy: **CRLF/HTTP response splitting** và **open redirect**.
3. Hiểu vì sao API framework từ chối dấu xuống dòng **không tự** ngăn open redirect, và vì sao URL được parse đúng cú pháp **không tự** ngăn header injection hay sai quyền.
4. Thiết kế redirect an toàn bằng **route ID/enum → đường dẫn cố định**, hoặc URL builder có parser/allowlist theo scheme, origin, host, port và path.
5. Phân tích những trường hợp dễ nhầm: `//evil.example`, backslash, userinfo `@`, domain suffix, percent-encoding, double decoding, fragment, control characters và nguồn `Host`/`X-Forwarded-Host`.
6. Chọn đúng ngữ nghĩa `302`, `303`, `307`, `308` khi redirect sau form/login/API và xác định nguy cơ chuyển tiếp POST body ngoài ý định.
7. Viết ví dụ phòng vệ trong Node.js/Express, Python/Flask và Java/Spring, kiểm tra authentication/authorization, OAuth callback, URL redirect đến đối tác và các response headers liên quan.
8. Lập test matrix cho CRLF, open redirect, cache/proxy behavior, cross-tenant redirects và vòng lặp redirect; biết kiểm thử **header thực tế**, không chỉ kiểm tra status code.

## 1. Location là gì và khi nào trình duyệt dùng nó?

`Location` là một **response header** có giá trị là **URI reference**. Nó thường chỉ đích mà HTTP client nên chuyển tới, hoặc địa chỉ của tài nguyên vừa được tạo.

Ví dụ một redirect hợp lệ:

```http
HTTP/1.1 303 See Other
Location: /orders/ord_1001
Cache-Control: no-store

```

Một client hỗ trợ chuyển hướng có thể nhận `303`, rồi thực hiện một request mới đến `/orders/ord_1001`. Trong trường hợp truy cập website, hành vi cụ thể còn phụ thuộc trình duyệt, cấu hình fetch, method ban đầu, chính sách cookie và proxy.

Ví dụ tạo tài nguyên thành công:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord_1001
Content-Type: application/json

{"id":"ord_1001"}
```

`201 Created` dùng `Location` để **định danh tài nguyên mới tạo**; nó **không mang nghĩa browser tự động redirect như một 3xx**. Do đó không nên gộp mọi trường hợp có `Location` vào luồng “chuyển trang”.

| Status | Ý nghĩa thường gặp | Ghi nhớ |
| --- | --- | --- |
| `201 Created` | Địa chỉ tài nguyên được tạo | Không phải mã redirect |
| `301 Moved Permanently` | Chuyển địa chỉ theo nghĩa lâu dài | Có thể được cache; chuyển đổi method cần cân nhắc |
| `302 Found` | Chuyển hướng tạm thời | Một số client có hành vi lịch sử chuyển POST thành GET |
| `303 See Other` | Chỉ đích để lấy bằng GET/HEAD | Phù hợp pattern POST → redirect → GET |
| `307 Temporary Redirect` | Redirect tạm thời nhưng giữ method/body | Chú ý chuyển tiếp body nhạy cảm |
| `308 Permanent Redirect` | Redirect lâu dài và giữ method/body | Không dùng tùy tiện cho đích động |
| `300 Multiple Choices` | Nhiều lựa chọn | `Location` có thể được dùng cho lựa chọn ưu tiên |
| `304 Not Modified` | Điều kiện cache, không trả nội dung mới | Không coi như redirect thông thường |

Theo HTTP semantics, giá trị `Location` có thể là **absolute URI** hoặc **relative reference**, được client phân giải theo URI của request hiện tại. Không phải lúc nào cũng cần sinh URL tuyệt đối như `https://example.test/...`.

**Trong bài này**, ta tập trung vào chỗ ứng dụng **tạo response header `Location`** bằng input từ request, session, database, email, OAuth hoặc proxy, và các ranh giới bảo mật phát sinh.

## 2. Hai lỗ hổng khác nhau có thể cùng xuất hiện ở Location

Hãy xem code giả định:

```javascript
// KHÔNG AN TOÀN: next được lấy nguyên văn từ URL.
const next = req.query.next;
res.redirect(302, next);
```

Hai lớp rủi ro cần đánh giá riêng:

**A. Open redirect:** Nếu `next` là một URL ngoài domain ứng dụng, trình duyệt có thể bị đưa sang website khác. Điều này có thể được dùng trong các chuỗi phishing, lạm dụng một domain đáng tin để làm điểm trung chuyển, hoặc làm lộ dữ liệu theo đường chuyển hướng.

**B. CRLF/response splitting:** Nếu một server hoặc middleware xây raw HTTP header bằng chuỗi và cho ký tự xuống dòng lọt vào giá trị, input có thể bị diễn giải thành **ranh giới header mới**, thay vì chỉ một URL. Kết quả và khả năng khai thác phụ thuộc HTTP stack thực tế.

Hai vấn đề khác nhau về **ngôn ngữ bị diễn giải**:

| Vấn đề | Parser nhận input | Dữ liệu đổi vai trò thành gì? |
| --- | --- | --- |
| **CRLF injection** | HTTP header parser/serializer | Ranh giới dòng header, header mới hoặc cấu trúc response |
| **Open redirect** | URL parser + redirect-following logic của client | URL đích ngoài phạm vi tin cậy |
| **Host header injection** | Cơ chế sinh absolute URL trong ứng dụng | Authority/host của Location bị lấy từ header request không tin cậy |
| **Path/query injection** | Router/URL decoder tại redirect destination | Cấu trúc path hoặc parameter ở request kế tiếp |
| **Authorization failure** | Service/router tại đích | Truy cập tài nguyên sai chủ thể/tenant |

Một framework hiện đại có thể **từ chối CR/LF** trong header nhưng vẫn cho phép `res.redirect("https://external.example.test")` hoàn toàn hợp lệ. Như vậy **không còn response splitting** không đồng nghĩa **không còn open redirect**.

## 3. CR và LF: vì sao xuống dòng nguy hiểm trong HTTP header?

Trong HTTP/1.x, các dòng header được phân tách bằng cặp ký tự điều khiển:

- **CR** (*Carriage Return*): mã byte `0x0D`, biểu diễn trong nhiều ngôn ngữ bằng `\r`.
- **LF** (*Line Feed*): mã byte `0x0A`, biểu diễn bằng `\n`.
- **CRLF:** cặp `\r\n`, dùng kết thúc một dòng header trong cú pháp HTTP/1.x.

Một response được minh họa theo cấu trúc:

```text
HTTP/1.1 302 Found\r\n
Location: /dashboard\r\n
Cache-Control: no-store\r\n
\r\n
```

Ở đây các chuỗi `\r\n` được viết **dưới dạng ký hiệu hiển thị**, để phân biệt với ký tự xuống dòng trong tài liệu. Trong raw wire representation, đó là các byte điều khiển tương ứng.

Nếu một ứng dụng tự nối input chưa được kiểm tra vào header line:

```python
# KHÔNG AN TOÀN: mẫu minh họa raw HTTP assembly.
raw_response = (
    "HTTP/1.1 302 Found\r\n"
    "Location: " + untrusted_next + "\r\n"
    "Cache-Control: no-store\r\n\r\n"
)
```

thì `untrusted_next` không còn được bảo đảm là **một giá trị header duy nhất**. Nếu ký tự điều khiển được diễn giải là phân cách dòng, phản hồi có thể xuất hiện header phụ ngoài ý định.

Ví dụ chỉ để hiểu **cấu trúc ranh giới**, không phải để dùng trên hệ thống thật:

```text
Location: /dashboard\r\nX-Example: injected
```

Trên một stack xử lý không an toàn, phần sau `\r\n` có thể bị hiểu thành **header thứ hai**. Trên các framework/HTTP servers hiện đại, API ghi header thường **từ chối** giá trị chứa CR/LF hoặc mã hóa/chuẩn hóa theo quy tắc riêng.

**Không được giả định** rằng mọi server đều có lỗi chỉ vì source code nhận string từ user. Phải xác minh **hành vi ở API/HTTP version/proxy cụ thể**, đồng thời vẫn thiết kế dữ liệu không thể trở thành header syntax.

## 4. HTTP/2 và HTTP/3 có làm CRLF injection biến mất không?

HTTP/2 và HTTP/3 không truyền header fields theo từng dòng CRLF giống HTTP/1.1 trên wire. Tuy vậy:

- Ứng dụng và framework vẫn cung cấp các API header theo dạng tên/giá trị.
- Reverse proxy có thể chuyển đổi giữa HTTP/2/3 và HTTP/1.1.
- Hệ thống có thể có gateway, legacy adapter, thư viện HTTP client hoặc custom serializer khác nhau.
- Header value chứa control character vẫn không phải là một URL hợp lệ nên được chấp nhận tùy tiện.
- **Open redirect** xảy ra ở ngữ nghĩa URL, không phụ thuộc việc header được mã hóa theo HTTP/1.1 hay HTTP/2.

Kết luận thực dụng: **không tự viết raw HTTP response**, dùng API header của framework được cập nhật, **từ chối control characters ở dữ liệu trước khi dựng redirect**, đồng thời validate đích redirect theo chính sách.

## 5. Dòng dữ liệu đi đến Location như thế nào?

```mermaid
flowchart TD
    A["Request: next / returnTo / callback / target"] --> B["Parse kiểu + giới hạn độ dài"]
    H["Session / DB / Host / Forwarded headers"] --> B
    B --> C["Authentication + quyền theo tài nguyên"]
    C --> D{"Loại redirect cần có?"}
    D -- "Route nội bộ" --> E["Route ID → path cố định"]
    D -- "Partner bên ngoài" --> F["Allowlist origin/URL + contract"]
    E --> G["Dựng URI reference an toàn"]
    F --> G
    G --> I["Framework response API"]
    I --> J["3xx Location header"]
    J --> K["Client phân giải và theo Location"]
    K --> L["Destination áp authorization của chính nó"]
```

Các **nguồn không tin cậy** thường gặp:

1. `next`, `returnTo`, `redirect` hoặc `continue` trên query string.
2. Tham số trong POST body của trang đăng nhập hoặc xác thực.
3. `Referer` do client gửi; không nên coi là bằng chứng điều hướng đáng tin.
4. `Host`, `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`.
5. URL trả về từ đối tác hoặc webhook.
6. Redirect target lưu trong database do user/tenant có quyền sửa.
7. URL được tạo từ kết quả của job, import, CSV, XML hoặc nội dung từ AI/automation.
8. Redirect đính kèm email, notification hoặc QR code.
9. OAuth/OIDC parameters như `redirect_uri`, `state`, `post_logout_redirect_uri` khi ứng dụng vận hành vai trò authorization server/client.

Ngay cả khi dữ liệu được lưu trong database hoặc session, cần truy lại **ai có quyền ghi và quá trình cấp quyền**. Dữ liệu từng do attacker kiểm soát không tự trở thành “trusted URL” chỉ vì nó đã được lưu.

## 6. Phòng vệ ưu tiên: route ID thay cho URL tùy ý

Nếu tính năng chỉ chuyển giữa vài trang trong ứng dụng, **không cần nhận URL từ client**.

Thay vì:

```http
GET /login?next=https://unknown.example.test
```

hãy nhận một **ý định điều hướng có giới hạn**:

```json
{
  "afterLogin": "dashboard"
}
```

Server ánh xạ ID → path hằng:

| Giá trị từ client | Đích do server quyết định |
| --- | --- |
| `dashboard` | `/dashboard` |
| `myOrders` | `/account/orders` |
| `profile` | `/account/profile` |

Tập hợp route do code kiểm soát làm mất khả năng client đưa `//external`, URL tùy ý hoặc ký tự CR/LF vào phần authority/path nguồn.

### Node.js/Express: lựa chọn route cố định

```javascript
const AFTER_LOGIN = Object.freeze({
  dashboard: "/dashboard",
  myOrders: "/account/orders",
  profile: "/account/profile",
});

app.post("/login", async (req, res) => {
  const principal = await authenticateUser(req.body);
  if (!principal) return res.sendStatus(401);

  const routeKey = req.body.afterLogin;

  // Kiểm tra own property; tránh inherited keys như constructor/__proto__.
  if (typeof routeKey !== "string" ||
      !Object.hasOwn(AFTER_LOGIN, routeKey)) {
    return res.status(400).send("Điểm đến không hợp lệ");
  }

  // Session được thiết lập bằng cơ chế đã được review.
  await establishSession(req, res, principal);

  res.set("Cache-Control", "no-store");
  return res.redirect(303, AFTER_LOGIN[routeKey]);
});
```

Trong ví dụ này:

- `routeKey` **không bao giờ** được đưa trực tiếp vào `Location`.
- `Object.hasOwn` bảo đảm key thực sự nằm trong mapping.
- Mỗi giá trị `Location` đều là hằng từ server.
- `303` phù hợp với POST form → GET trang kế tiếp.
- Xác thực và quản lý session là những lớp bảo mật riêng, không được “chứng minh” chỉ bằng redirect.

Một route ở đích như `/account/orders` vẫn phải kiểm tra **người dùng có quyền xem đơn hàng**, không chỉ tin rằng người dùng đã đến từ `/login`.

## 7. Đường dẫn có tham số: tạo cấu trúc rồi encode thành phần

Có thể cần redirect sang một tài nguyên cụ thể, ví dụ `/orders/:orderId` sau khi tạo đơn. Đừng nhận nguyên `nextPath` rồi nối chuỗi.

Thiết kế:

1. Chỉ nhận `orderId` theo contract định danh.
2. Xác minh principal có quyền truy cập tài nguyên đó.
3. Dùng route builder hoặc encode **mỗi path segment**, không encode cả URL một cách mù quáng.
4. Đích là một **đường dẫn nội bộ với prefix cố định**, không cho client cung cấp scheme/host.

Ví dụ Node.js:

```javascript
function orderDetailsLocation(orderId) {
  if (typeof orderId !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(orderId)) {
    throw new TypeError("orderId không hợp lệ");
  }
  return "/orders/" + encodeURIComponent(orderId);
}

app.post("/orders", async (req, res) => {
  const principal = requirePrincipal(req);
  const order = await createAuthorizedOrder(principal, req.body);

  res.set("Cache-Control", "no-store");
  return res.redirect(303, orderDetailsLocation(order.id));
});
```

`encodeURIComponent` giúp serialize một **thành phần path** khi kiểu input cần ký tự có thể mang nghĩa URL. Trong ví dụ ID đã bị giới hạn ký tự, nhưng việc xây route vẫn minh bạch. Nếu có ký tự `/` trong ID, cần xác định backend/router có xử lý encoded slash hay không; một số proxy/router decode lại có thể làm thay đổi path segments. Với ID nội bộ, **dùng alphabet không chứa dấu phân cách** là lựa chọn đơn giản hơn.

**Không dùng URL encoding để biến một URL ngoài domain thành an toàn.** Mã hóa ký tự không chứng minh source, ownership hoặc scheme/host được phép.

## 8. Open redirect: URL đúng cú pháp nhưng sai phạm vi

Open redirect thường xuất hiện khi client có thể chỉ định đích mà server dùng trong `Location`:

```javascript
// KHÔNG AN TOÀN nếu next đến từ request và được dùng trực tiếp.
app.get("/continue", (req, res) => {
  return res.redirect(302, req.query.next);
});
```

Một URL ngoài origin có thể khiến link bắt đầu bằng domain ứng dụng đáng tin nhưng kết thúc ở website không phải ứng dụng. Điều đó có thể hỗ trợ phishing, bypass một số redirect checks trong hệ thống khác hoặc gây chuyển luồng người dùng bất ngờ.

Tuy nhiên, **redirect ra ngoài không phải luôn là lỗi**. Các luồng thanh toán, OAuth/OIDC, đăng nhập doanh nghiệp và liên kết đối tác đôi khi cần redirect cross-origin. Rủi ro nằm ở việc **ai có thể chọn đích** và đích có nằm trong **tập đã được chính sách phê duyệt** hay không.

Ba mô hình:

| Use case | Đích được phép | Cách triển khai |
| --- | --- | --- |
| Navigation nội bộ | Route đã định nghĩa trong ứng dụng | Enum/route builder; ưu tiên relative path |
| Redirect đến đối tác | Tập partner URL cụ thể | Registry/allowlist theo exact origin, path và flow |
| URL hoàn toàn do user nhập | Đây là hành vi chuyển ra ngoài có chủ đích | Không dùng như trusted redirect; cân nhắc interstitial/confirm, giới hạn để không làm điểm trung chuyển |

Với trường hợp thứ ba, một trang thông báo “Bạn đang rời ứng dụng” có thể giúp người dùng nhận biết đích, nhưng **không tự biến một redirect cho phép mọi URL thành an toàn trong các protocol nhạy cảm**. Nếu OAuth/SSO hoặc danh sách URL đáng tin có thể bị lợi dụng, cần giải quyết ở **nơi cấp quyền URL**, không chỉ thêm thông báo.

## 9. URL relative, absolute và network-path reference

Giá trị `Location` có thể là:

```text
/dashboard
/orders/ord_1001?tab=details
https://app.example.test/dashboard
//external.example.test/login
../account
?view=details
#section
```

Cần phân biệt:

- **Absolute URL:** có scheme/authority, ví dụ `https://app.example.test/dashboard`.
- **Root-relative path:** bắt đầu bằng **một** dấu `/`, ví dụ `/dashboard`.
- **Network-path reference:** bắt đầu `//`. Client có thể dùng scheme hiện tại và **host mới** từ chuỗi này.
- **Path-relative reference:** `../account`, phụ thuộc base URL và có thể đi khỏi route hiện tại.
- **Query-only/fragment-only references:** được phân giải dựa trên URI đang truy cập.

Một kiểm tra kiểu `value.startsWith("/")` **không đủ** để bảo đảm internal redirect, vì `//external.example.test` cũng bắt đầu bằng `/`. Tương tự, `value.includes("app.example.test")` không chứng minh origin phù hợp.

Nếu không có lý do cần nhận relative path từ user, **route ID mapping** tránh gần như toàn bộ các lớp nhầm lẫn này.

## 10. Những dạng URL khiến validation bằng string dễ sai

| Giá trị minh họa | Vấn đề cần xem xét | Hướng phòng vệ |
| --- | --- | --- |
| `//other.example.test/path` | Network-path reference đổi host | Không chấp nhận trong internal-only flow |
| `https://app.example.test.attacker.test/` | Tên host có **suffix khác** | So sánh hostname/origin chính xác |
| `https://app.example.test@other.example.test/` | Phần trước `@` là **userinfo**, host thực ở sau | Parse URL, cấm username/password |
| `https://other.example.test/?next=app.example.test` | Domain trusted chỉ nằm trong query | Không dùng substring check |
| `\other.example.test\path` | Backslash có thể được URL parser/browser coi là dấu phân cách ở một số URL | Từ chối backslash khi không cần |
| `%2f%2fother.example.test` | Decoding tại nhiều tầng có thể làm đổi cách hiểu path | Một contract parse/decode rõ, không double decode |
| `%0d%0a` trong query/path | Sau URL decoding có thể trở thành CR/LF | Kiểm tra giá trị sau parse và trước header |
| `https:other.example.test` | Các parser có thể diễn giải không như raw string mong đợi | Dùng URL parser, scheme/origin allowlist |
| `https://APP.EXAMPLE.TEST:443/` | Case/default port có thể chuẩn hóa | Dùng parsed origin và canonical form |
| Tên miền Unicode/IDN | Phân giải punycode, homograph/confusable | Trusted registry, kiểm tra origin sau parse |
| Fragment `#...` | Không gửi trong request HTTP kế tiếp, nhưng có thể mang state ở client | Không nhúng secret vào URL |
| URL có dấu cách/CTL | Có parser tự trim/loại ký tự gây bất ngờ | Từ chối control chars và input ngoài schema **trước** parse |

Một URL hợp lệ về syntax vẫn có thể nằm **ngoài allowlist**; một URL nằm trên trusted origin vẫn có thể dẫn tới một **route trung gian tự redirect tiếp** sang origin khác. Chỉ kiểm tra điểm đến đầu tiên chưa đủ nếu chính sách muốn bảo đảm **đích cuối** của một luồng đối tác.

**Không suy luận mọi chuỗi có `%0d%0a` đều làm header splitting.** Nó chỉ nguy hiểm trong những luồng nơi URL decoding, normalization hoặc raw header assembly biến nó thành CR/LF được diễn giải tại sink. Test thực tế phải tái hiện đúng chuỗi xử lý.

## 11. Nếu buộc hỗ trợ URL ngoài: parse rồi so khớp allowlist

Ví dụ một dịch vụ được phép redirect duy nhất đến callback HTTPS của một đối tác. Mẫu Node.js dưới đây tách các bước:

```javascript
const APPROVED_CALLBACKS = new Set([
  "https://checkout.partner.example.test/complete",
  "https://checkout.partner.example.test/cancel",
]);

function approvedPartnerLocation(candidate) {
  if (typeof candidate !== "string" ||
      candidate.length < 1 || candidate.length > 2048) {
    throw new TypeError("URL sai kiểu hoặc quá dài");
  }
  if (/[\x00-\x1F\x7F]/.test(candidate)) {
    throw new TypeError("URL chứa control character");
  }
  if (candidate.includes("\\")) {
    throw new TypeError("URL chứa backslash ngoài policy");
  }

  let parsed;
  try {
    parsed = new URL(candidate);
  } catch {
    throw new TypeError("URL không hợp lệ");
  }

  if (parsed.protocol !== "https:" ||
      parsed.username || parsed.password ||
      parsed.hash) {
    throw new TypeError("URL ngoài policy");
  }

  // Nếu chỉ cho URL không có query, chặn query.
  if (parsed.search !== "") {
    throw new TypeError("URL query ngoài policy");
  }

  const canonical = parsed.origin + parsed.pathname;
  if (!APPROVED_CALLBACKS.has(canonical)) {
    throw new TypeError("URL không thuộc danh sách");
  }
  return canonical;
}
```

**Hợp đồng ví dụ:** chỉ chấp nhận hai đường callback **không query/fragment**. Việc dùng `parsed.origin` bao gồm scheme, host và port đã được URL parser chuẩn hóa; dùng `canonical` giúp tránh nhầm hostname suffix hoặc phần userinfo. Mọi đường dẫn khác đều bị từ chối.

Nếu callback nghiệp vụ cần query như `transactionId` hoặc `state`, **không nhận nguyên URL query tùy ý**; dùng URL tĩnh và `URLSearchParams` để thêm từng trường được kiểm tra kiểu và quyền. Hãy tránh đưa token nhạy cảm vào query nếu không cần; cân nhắc khả năng lưu log, browser history, referrer và redirect chain.

Lưu ý thiết kế:

- Allowlist cần được bảo vệ bởi code/config có quyền kiểm soát, không để client tự thêm partner origin.
- Nếu policy cho phép chỉ một host nhưng toàn bộ path, cần xem các route trên host có redirect mở hoặc endpoint nhạy cảm khác không. **Exact target registry** dễ kiểm soát hơn.
- Dùng HTTPS không đủ nếu endpoint không thuộc quyền tin cậy.
- URL parser có thể chuẩn hóa ký tự và dot segments; kiểm thử đầu vào raw/normalized trên runtime thực.
- Chặn CTL, backslash và input mơ hồ trước parse, vì một số parser có thể **trim** hoặc chuẩn hóa ký tự đặc biệt.

**Đây là ví dụ use case rất hẹp**, không phải một “safe URL validator” dùng chung cho email links, webhook fetch, image URL, iframe, OAuth client registration và mọi tính năng khác.

## 12. Redirect nội bộ động: không nên phát minh một safe-path regex tổng quát

Một nhóm developer có thể thử:

```javascript
// CÁCH NGHĨ KHÔNG ĐẦY ĐỦ nếu coi đây là validator tổng quát.
if (next.startsWith("/") && !next.startsWith("//")) {
  res.redirect(next);
}
```

Còn thiếu nhiều câu hỏi:

- Có `\\` hoặc URL form mà browser coi là authority không?
- Input đã URL-decode lần nào? Middleware phía sau có **decode thêm** không?
- Có path traversal, dot segments hoặc encoded slash đổi router semantics không?
- Có route nội bộ như `/logout`, `/admin`, `/redirect?to=...` không được phép làm đích?
- Có query parameter gây side effect ở GET hoặc kích hoạt redirect thứ hai không?
- Có redirect loop làm browser/client quay vòng không?
- Có phân quyền với tài nguyên path được chọn không?

Nếu nghiệp vụ cần “quay về trang trước khi đăng nhập”, có thể lưu **route key và ID tài nguyên đã xác minh** trong server-side session thay vì lưu arbitrary raw URL. Đối với URL có sẵn trong một phiên đăng nhập, phải đặt expiration, bảo vệ chống session fixation và kiểm tra lại quyền khi sử dụng.

**Tránh tạo một hàm `safeRedirect(url)` dùng ở mọi chỗ** nếu nó nhận URL tự do và cố xử lý mọi chuẩn hóa/browser. Một API hẹp như `redirectToOrder(orderId)` hoặc `redirectAfterLogin(routeKey)` thường dễ review hơn.

## 13. Host và reverse proxy: nguy cơ sinh absolute Location sai authority

Một mẫu server-side:

```python
# RỦI RO nếu request.host_url đến từ Host header chưa được xác minh.
absolute = request.host_url + "reset-password?token=" + token
return redirect(absolute)
```

HTTP `Host` có thể do client gửi. Sau reverse proxy, ứng dụng có thể nhận `Forwarded`, `X-Forwarded-Host` và `X-Forwarded-Proto`. Nếu proxy trust configuration sai, attacker có thể ảnh hưởng **scheme hoặc host** trong absolute URL.

Các hậu quả có thể gồm:

- `Location` redirect sang authority ngoài ý định.
- Link xác minh email hoặc reset mật khẩu được gửi với host do attacker chọn.
- Cache poisoning hoặc nhầm origin trong một số kiến trúc.
- Sai cookie domain/secure handling hoặc sai canonical URL generation.
- Truyền token bí mật qua link/redirect tới nơi không được phép.

Phòng vệ:

1. Có **canonical public origin** được cấu hình bởi deployment, ví dụ `https://app.example.test`.
2. Khi không cần absolute URL, dùng **relative path** được ứng dụng định nghĩa.
3. Cấu hình reverse proxy **xóa/ghi lại** các forwarded headers từ client không đáng tin và chỉ chuyển thông tin từ hop được phép.
4. Framework chỉ được tin proxy headers từ **proxy IP/hop đáng tin**, không tin mọi request đến.
5. Kiểm tra HTTP Host hợp lệ/trusted hosts theo framework trước khi sinh absolute URL.
6. Không tạo absolute URL dùng cho bảo mật (email verification/reset, OAuth callback) từ Host header chưa được kiểm chứng.
7. Test cả truy cập trực tiếp và qua proxy/CDN/gateway, HTTP/1.1 và HTTP/2 nếu có.

**Host header injection và CRLF injection có thể cùng ảnh hưởng Location**, nhưng chúng không phải cùng một lỗi. Cả hai cần chính sách riêng.

## 14. Express: res.redirect an toàn ở đâu và chưa đủ ở đâu?

Express cung cấp `res.redirect([status,] path)` để gửi redirect response. So với tự build raw HTTP bytes, API framework giảm nhiều rủi ro ở mức header serialization. Tuy nhiên:

```javascript
// KHÔNG AN TOÀN về đích, dù dùng framework:
app.get("/go", (req, res) => {
  res.redirect(req.query.to);
});
```

`res.redirect` không có nghĩa “tự kiểm tra URL này có thuộc domain được phép không”. Nếu `to` trỏ ra ngoài, browser có thể chuyển theo `Location`.

Mẫu tốt hơn:

```javascript
const NAV = Object.freeze({
  home: "/",
  settings: "/account/settings",
  orders: "/account/orders",
});

app.get("/go", (req, res) => {
  const key = req.query.to;
  if (typeof key !== "string" || !Object.hasOwn(NAV, key)) {
    return res.status(400).send("Đích không hợp lệ");
  }

  res.set("Cache-Control", "no-store");
  return res.redirect(303, NAV[key]);
});
```

Nếu route cần xác thực, sử dụng middleware/session authorization trước khi điều hướng; **đích cuối cũng phải kiểm tra quyền** khi được truy cập.

Về CRLF, server framework/Node HTTP thường từ chối ký tự không hợp lệ trong header value, nhưng chính sách và lỗi cụ thể phụ thuộc version. Đừng dựa vào message “Invalid character in header content” làm **cách validate URL chính**. Tránh catch lỗi rồi fallback sang nối raw header hoặc sửa thư viện để “chạy được input”.

## 15. Flask: url_for thay raw next URL

Với Flask, anti-pattern phổ biến:

```python
from flask import redirect, request

@app.post("/login")
def login():
    principal = authenticate(request.form)
    if not principal:
        abort(401)

    # KHÔNG AN TOÀN: next có thể là absolute external URL.
    return redirect(request.args.get("next", "/dashboard"))
```

Một phiên bản chỉ cho route key:

```python
from flask import abort, redirect, request, url_for

AFTER_LOGIN = {
    "dashboard": "dashboard",
    "orders": "account_orders",
    "profile": "account_profile",
}

@app.post("/login")
def login():
    principal = authenticate(request.form)
    if not principal:
        abort(401)

    choice = request.form.get("afterLogin")
    if choice not in AFTER_LOGIN:
        abort(400)

    establish_session(principal)

    # url_for tạo đường dẫn từ endpoint đã được code định nghĩa.
    destination = url_for(AFTER_LOGIN[choice])
    response = redirect(destination, code=303)
    response.headers["Cache-Control"] = "no-store"
    return response
```

**Quan trọng:** `url_for` với endpoint hằng giảm khả năng client điều khiển scheme/host/path structure. Nếu dùng `url_for(..., _external=True)` để tạo absolute URL, phải đảm bảo host/proxy/canonical origin đã được cấu hình và kiểm tra; đừng biến nó thành URL có authority phụ thuộc Host không tin cậy.

Nếu route tham chiếu một order/document ID, kiểm tra format và authorization trước khi tạo URL, và tiếp tục kiểm tra khi endpoint đích được gọi.

## 16. Spring MVC: không trả "redirect:" cộng raw input

Spring MVC có cú pháp trả redirect view:

```java
// KHÔNG AN TOÀN nếu next do request kiểm soát.
@GetMapping("/continue")
public String unsafe(@RequestParam String next) {
    return "redirect:" + next;
}
```

Một redirect view hợp lệ không tự chặn URL ngoài host. Chọn route bằng enum/key:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class NavigationController {
    private static final Map<String, String> DESTINATIONS = Map.of(
        "dashboard", "/dashboard",
        "orders", "/account/orders",
        "profile", "/account/profile"
    );

    @PostMapping("/continue")
    public ResponseEntity<Void> next(@RequestParam String destination) {
        String path = DESTINATIONS.get(destination);
        if (path == null) {
            return ResponseEntity.badRequest().build();
        }

        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .header(HttpHeaders.LOCATION, URI.create(path).toASCIIString())
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .build();
    }
}
```

Hàm trên chỉ tập trung **redirect destination selection**. Với route cần session hoặc quyền, controller phải có authentication/authorization của Spring Security hoặc lớp tương ứng trước khi trả response; `Location` trỏ vào path hợp lệ không đồng nghĩa user có quyền với tài nguyên ở path đó.

Một số framework API có thể percent-encode hoặc validate header value; **không coi việc có builder API là đủ cho open redirect prevention**. Quan trọng nhất vẫn là đích đến từ **danh sách server kiểm soát**.

## 17. URL header validation: từ chối control characters ở đúng ranh giới

Ngoài việc chọn đích hợp lệ, các lớp nhận URL có thể kiểm tra giá trị:

- Đúng **kiểu string** theo contract; reject object/array/multiple values bất thường.
- Giới hạn **byte/character length** hợp lý cho redirect target.
- Từ chối **CR, LF, NUL và những control characters** không cần cho URI reference.
- Không tự trim một input mơ hồ rồi vô tình thay nghĩa; có chính sách rõ cho whitespace.
- Parse URL theo API chuẩn phù hợp runtime, không chỉ regex bắt đầu bằng `http`.
- So scheme/host/origin/path với allowlist do server quản lý.
- Serialize URL lại từ các thành phần đã được kiểm tra.
- Truy xuất kết quả qua **framework response API**, không tự tạo raw header lines.

Ví dụ JS chỉ minh họa một lớp guard trước khi parse:

```javascript
function assertRedirectInputShape(value) {
  if (typeof value !== "string" ||
      value.length === 0 || value.length > 2048) {
    throw new TypeError("Redirect target sai kiểu/độ dài");
  }
  if (/[\x00-\x1F\x7F]/.test(value)) {
    throw new TypeError("Control character không được phép");
  }
  if (value !== value.trim()) {
    throw new TypeError("Whitespace đầu/cuối không được phép");
  }
  return value;
}
```

**Guard này không xác định URL nào là đích đáng tin.** Một chuỗi như `https://outside.example.test` có thể vượt qua các kiểm tra ký tự nhưng vẫn là external redirect ngoài policy. Phải dùng **guard + parser + allowlist hoặc route registry**.

Với Unicode và IDN, URL parser có thể chuẩn hóa host; không tự so sánh raw host string với tên domain bằng substring. Có thể chọn cách đơn giản hơn là **không nhận raw URL**.

## 18. Percent-encoding, decoding và double interpretation

HTTP query có thể chứa giá trị encoded. Một số framework sẽ **URL-decode** query parameter trước khi ứng dụng đọc `req.query` hoặc `request.args`. Nếu code tự decode thêm lần nữa, một chuỗi có thể đổi nghĩa sau khi đã được kiểm tra.

Ví dụ khái niệm:

```text
Giá trị query raw:  %252f
Sau một lần decode: %2f
Sau decode lần nữa: /
```

Nếu hệ thống có proxy, gateway, framework và ứng dụng cùng decode, cần xác định **đầu vào canonical ở mỗi lớp**. Một số nguy cơ:

- Slash được encoded có thể trở thành path separator khi đi qua router khác.
- CR/LF percent-encoded có thể trở thành control characters ở một bước sau.
- Dot segments và path normalization có thể đổi route.
- Phân biệt query với fragment có thể thay đổi khi tự ghép string.
- Một redirect đầu tiên có thể đi tới route **redirect thứ hai** và mang theo tham số đã được reinterpret.

**Quy tắc:** parse theo hợp đồng đúng số lần cần thiết; tránh “decode đến khi hết dấu %”. Validation cần áp dụng cho **biểu diễn thực sự dùng tại sink**. Dùng builder để encode **từng thành phần** của URL đầu ra, không nhận một chuỗi đã encode do client tự khẳng định “safe”.

Nếu đầu vào là route ID/enum thay vì raw URL, bề mặt double decoding nhỏ hơn nhiều.

## 19. Query string, fragment và secret trong redirect

Một redirect có thể mang query:

```text
/account/orders?tab=recent
```

Query này là một phần của URL đích. Nếu ứng dụng muốn điều chỉnh `tab`, nên dùng whitelist:

```javascript
function ordersLocation(tab) {
  const allowed = new Set(["recent", "all"]);
  if (!allowed.has(tab)) {
    throw new TypeError("Tab không hợp lệ");
  }
  const url = new URL("/account/orders", "https://app.example.test");
  url.searchParams.set("tab", tab);
  return url.pathname + url.search;
}
```

**Không** chấp nhận cả chuỗi `?next=https://...` rồi nối vào redirect target mà không hiểu route đích có hành vi gì.

Hạn chế đưa vào redirect URL:

- Session token, password, credential hoặc refresh token.
- Secrets của server, API key, signed URL có phạm vi rộng.
- Dữ liệu cá nhân nếu không cần cho điều hướng.
- Tham số trạng thái không có ràng buộc người dùng/phiên.

URL có thể xuất hiện trong browser history, logs, analytics, referrer và redirect chain. Fragment thông thường không được gửi trong HTTP request tới server nhưng vẫn được xử lý ở browser/JavaScript phía đích; không xem nó là nơi lưu bí mật tự động an toàn.

Với callback cần state, dùng cơ chế **state token ngẫu nhiên/ràng buộc session, thời hạn và kiểm tra integrity** theo protocol tương ứng, không nhét dữ liệu nhạy cảm trực tiếp vào URL query.

## 20. Login returnTo: lưu ý về session, OAuth và authorization

Một luồng đăng nhập phổ biến:

```text
User mở /orders/ord_1001
  -> chưa authenticated
  -> /login
  -> xác thực thành công
  -> redirect trở về trang đơn hàng
```

Mối nguy:

1. `returnTo` là raw absolute URL do client chọn → open redirect.
2. Trường `returnTo` được lưu trong session nhưng nguồn gốc ban đầu không được kiểm soát → **second-order open redirect**.
3. Người dùng đăng nhập thành công rồi được chuyển tới trang giả mạo, gây nhầm lẫn về nơi gửi credential.
4. Sau redirect, trang đơn hàng không kiểm tra owner và user có thể truy cập đơn của người khác → **BOLA/IDOR**.
5. Nếu response là `307` cho một request POST chứa credential, có thể xảy ra **method/body preservation** đến đích không mong muốn trong cấu hình nguy hiểm.
6. Redirect loop giữa `/login` và `/protected` do cookie/session lỗi.

Thiết kế tốt hơn:

- Tại lần đầu, route nội bộ có thể được biểu diễn bằng **route key + resource ID** sau kiểm tra syntax/scope.
- Server lưu ý định điều hướng trong **session chống fixation/CSRF phù hợp** với luồng.
- Sau login, kiểm tra quyền mới và chọn đường đích đã xác thực bằng route builder.
- Dùng `303 See Other` cho post-login form pattern khi muốn request tiếp theo là GET.
- Nếu không có đích hợp lệ, chuyển tới trang mặc định đáng tin.
- Destination endpoint luôn tự kiểm tra quyền; không dùng “đã redirect từ login” làm bằng chứng.

### OAuth/OIDC có quy tắc riêng

Trong OAuth/OIDC, `redirect_uri` là **tham số protocol nhạy cảm**, không thể thay bằng một hàm open redirect validator chung. Authorization server phải áp dụng quy tắc **client registration và exact matching** phù hợp chuẩn/profile; client phải kiểm tra `state`, PKCE/nonce khi áp dụng, và chỉ dùng callback URI được cấu hình đáng tin.

Các trường `state`, `post_logout_redirect_uri` và `returnTo` có ý nghĩa khác nhau. Không dùng một `next` raw làm đường vòng để redirect authorization response, code hoặc token tới đích do người gọi tùy ý chọn.

Một redirect chain có **open redirect ở host đã allowlist** vẫn có thể ảnh hưởng một số luồng protocol. Do đó, với OAuth callback, **không đủ chỉ so hostname**, và không dựa vào interstitial như biện pháp bảo vệ token.

## 21. Redirect sau POST: 302, 303, 307 và 308

Đây là khác biệt đặc biệt quan trọng khi Location được tạo sau form/API có dữ liệu nhạy cảm.

| Mã | Cách client thường xử lý request kế tiếp | Gợi ý |
| --- | --- | --- |
| `302` | Trình duyệt thường chuyển POST sang GET theo hành vi lịch sử | Không dùng khi cần ngữ nghĩa method chắc chắn |
| `303` | Follow-up GET/HEAD theo HTTP semantics | Hợp lý cho POST/Redirect/GET |
| `307` | Giữ method và request body | Chỉ dùng khi chắc chắn đích đáng tin và muốn giữ request |
| `308` | Như 307 nhưng redirect lâu dài | Cẩn trọng với cache và đích thay đổi |

Ví dụ checkout đã xử lý form thành công:

```http
HTTP/1.1 303 See Other
Location: /orders/ord_1001/confirmation
Cache-Control: no-store

```

Đây là pattern **Post/Redirect/Get**: refresh trang xác nhận không vô tình POST lại hành động ban đầu.

Ngược lại, nếu một endpoint POST nhận dữ liệu nhạy cảm trả `307 Location: https://external...`, client tuân thủ redirect có thể gửi **cùng method/body** tới đích mới. Vì vậy, redirect status code là một phần của **threat model về dữ liệu**, không chỉ lựa chọn UX.

**Không mặc định 303 luôn đủ an toàn**: nếu Location vẫn trỏ ra domain không đúng, người dùng vẫn có thể bị chuyển hướng. Status semantics và destination validation là **hai lớp độc lập**.

## 22. Cookie, cache và response header khác khi redirect

Một HTTP redirect có thể đi kèm nhiều header:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Referrer-Policy: strict-origin-when-cross-origin

```

Các header khác có tác động riêng:

- **Cache-Control:** redirect có thể bị cache tùy status/headers. Các trang login, reset password hoặc redirect mang state cá nhân thường cần chính sách cache thận trọng, ví dụ `no-store`.
- **Set-Cookie:** session cookie được cấp theo cookie policy `Secure`, `HttpOnly`, `SameSite` phù hợp; không dùng URL redirect như kênh trao cookie.
- **Referrer-Policy:** giảm thông tin referrer gửi sang origin khác; không thay việc loại secrets khỏi URL.
- **HSTS:** giúp buộc HTTPS cho host đã cấu hình, không quyết định external redirect có được phép hay không.
- **CSP:** bổ sung phòng vệ ở trang nhưng không phải một allowlist đích chung áp dụng mọi `Location` HTTP redirect.
- **CORS:** chính sách JavaScript cross-origin; không phải cơ chế chặn mọi top-level navigation redirect.

CRLF response splitting trong một stack thực sự lỗi có thể gây ảnh hưởng tới cấu trúc header, nhưng không nên suy đoán luôn sửa được cookie/cache với mọi HTTP server. Framework và proxy thường có các biện pháp chống control characters; cần quan sát response thật để đánh giá.

## 23. Proxy/CDN/gateway và redirect chains

Không phải mọi `Location` do backend trực tiếp tạo. Một ứng dụng có thể đi qua:

```text
Browser
  -> CDN
  -> WAF / reverse proxy
  -> gateway
  -> application
  -> upstream service
```

Từng lớp có thể:

- Sinh redirect HTTP → HTTPS.
- Chuẩn hóa canonical hostname/trailing slash.
- Rewrite `Location` từ internal host sang public host.
- Chuyển đổi HTTP/2 ↔ HTTP/1.1.
- Giữ hoặc bỏ `Forwarded`/`X-Forwarded-*`.
- Cache một phản hồi redirect lâu dài.
- Tạo redirect chain hoặc loop do nhiều rewrite rules không khớp nhau.

Các kiểm tra vận hành:

1. Địa chỉ public origin có thuộc cấu hình deployment không?
2. Forwarded headers có được sanitize tại **trusted edge** không?
3. Backend có vô tình phát sinh Location với internal hostname không?
4. CDN/proxy có rewrite absolute/relative Location đúng quy tắc không?
5. Có redirect loop giữa HTTPS termination và ứng dụng không?
6. Có route cũ 301/308 tới đích không còn hợp lệ bị browser/proxy cache không?
7. Có external redirect qua nhiều hop mà bước đầu vẫn nằm trên allowlisted host không?
8. Có khác biệt behavior giữa browser và server-side HTTP client khi follow redirect không?

Đối với các client HTTP backend tự động follow redirect, còn phải đánh giá **SSRF, token forwarding và request credential scope**; đó là **một bề mặt riêng** so với browser nhận `Location`. Không gọi mọi open redirect là SSRF; SSRF chỉ xuất hiện khi **một server** thực sự gửi request tới tài nguyên ngoài quyền dựa trên input/redirect.

## 24. Tại sao không tin Referer làm đích quay lại?

Một anti-pattern:

```python
# RỦI RO: Referer có thể thiếu hoặc do client ảnh hưởng.
return redirect(request.headers.get("Referer", "/dashboard"))
```

`Referer` là một HTTP request header liên quan đến ngữ cảnh điều hướng, nhưng:

- Có thể bị bỏ bởi privacy policy, browser settings hoặc network.
- Có thể đến từ site ngoài nếu user vừa mở một link.
- Có thể được giả lập bởi non-browser clients.
- Có thể chứa URL/query riêng tư.
- Không phải bằng chứng **authorization**, cũng không phải redirect allowlist.

Nếu yêu cầu chỉ là “quay về màn hình trước”, dùng **server-side flow state** hoặc route ID đã kiểm tra. Với trải nghiệm web không nhạy cảm, navigation history phía client có thể là một lựa chọn UX, nhưng không dùng `Referer` làm trust boundary cho login/logout/OAuth callback hay tác vụ bảo mật.

## 25. Content-Location, Refresh và response body không phải Location

Không đánh đồng các cơ chế chuyển hướng/địa chỉ tài nguyên:

| Cơ chế | Tác dụng | Điều cần lưu ý |
| --- | --- | --- |
| `Location` + 3xx | HTTP redirect semantics | URL validation, header validation, method semantics |
| `Location` + 201 | Định danh tài nguyên vừa tạo | Resource ID/authorization |
| `Content-Location` | URI của representation trong ngữ nghĩa HTTP | Không thay thế 3xx Location |
| HTML meta refresh | Browser có thể điều hướng sau thời gian chờ | Không phải header redirect; HTML injection nếu source không tin cậy |
| JavaScript `window.location` | Client-side navigation | URL allowlist và DOM/script context riêng |
| `Refresh` response header (nếu dùng) | Cơ chế không giống chuẩn Location/3xx | Không lấy làm thay thế kiểm tra redirect target |
| `Link` header | Mô tả quan hệ URI resources | Có URL/serialization policy riêng |

Ví dụ thay `Location` bằng:

```html
<meta http-equiv="refresh" content="0;url=USER_INPUT">
```

không tự sửa open redirect, mà còn mở một **HTML attribute context** cần output encoding. Tương tự, `window.location = userInput` vẫn có rủi ro **untrusted navigation** nếu không kiểm tra URL.

Đích an toàn phải đến từ **quyết định ứng dụng và policy**, không phải một sự đổi sink mang tính hình thức.

## 26. Kiểm thử CRLF: quan sát header thật và đường decode

Mục tiêu kiểm thử là xác minh **client input không thể tạo header ngoài ý định**, đồng thời không có fallback sang raw HTTP assembly.

Các nhóm test:

- Raw input chứa CR `\r`, LF `\n`, CRLF `\r\n`.
- Input có NUL hoặc control characters khác.
- Input chứa biểu diễn encoded như `%0d%0a`; theo dõi middleware decode thế nào.
- Input double-encoded như `%250d%250a` qua gateway/app.
- Input có whitespace đầu/cuối và dấu phân cách bất thường.
- Header có giá trị rất dài để kiểm tra giới hạn.
- HTTP/1.1 trực tiếp và đường qua HTTP/2/HTTP/3 proxy (nếu kiến trúc hỗ trợ).
- Framework phản hồi lỗi khi giá trị không hợp lệ; không có code catch-and-retry với raw strings.

**Tiêu chí PASS mạnh hơn chỉ nhìn status 400:** Response cuối cùng **không xuất hiện header do input tự thêm**, không bị thay status/body trái ý định, và log không lộ dữ liệu ngoài quyền.

Không cần gửi các payload gây hại tới hệ thống production để chứng minh. Dùng môi trường kiểm thử đã được cấp phép và fixture header vô hại, ví dụ `X-Test-Marker`, nhằm xác nhận cơ chế reject.

## 27. Kiểm thử open redirect: parser và origin là mục tiêu

| Ca thử | Giá trị input hoặc điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Route ID hợp lệ | `dashboard` | Location nội bộ chính xác |
| Route key ngoài allowlist | `adminPanel` | Từ chối/fallback trusted theo contract |
| Key kế thừa trong JS | `constructor`, `__proto__` | Không được coi là route hợp lệ |
| Absolute URL ngoài host | `https://other.example.test/` | Bị từ chối trong internal-only flow |
| Scheme-relative | `//other.example.test/` | Không được xem là internal path |
| Domain suffix | `https://app.example.test.attacker.test/` | Không match trusted origin |
| Userinfo trick | `https://app.example.test@other.example.test/` | Host thực ngoài allowlist bị từ chối |
| Backslash | `\other.example.test\path` | Bị từ chối khi URL contract không hỗ trợ |
| Percent-encoded separator | `%2f%2fother.example.test` | Không biến thành external origin sau decode |
| Double-encoded | `%252f%252f...` | Không có đường decode lần hai sai policy |
| CR/LF | Control chars hoặc encoded representation | Không tạo thêm response header |
| Port lạ | `https://app.example.test:8443/` | Bị từ chối nếu không trong origin allowlist |
| Scheme lạ | `javascript:`, `data:`, `file:` | Bị từ chối trong HTTP navigation contract |
| Unicode/IDN hostname | Tên confusable ngoài registry | Không match origin theo raw substring |
| Whitespace | URL có prefix/suffix whitespace | Không tự sửa thành URL ngoài policy |
| Query và fragment | Parameter ngoài schema | Từ chối hoặc serialize từ typed fields |
| Redirect chain | Trusted route tiếp tục redirect ra ngoài | Theo dõi cuối chain nếu flow yêu cầu |
| OAuth callback | URI chưa được đăng ký | Không nhận, không chuyển authorization response |
| POST 307 | Redirect giữ body tới host lạ | Không xảy ra ngoài policy |
| 201 Location | Đường mới tạo do server quyết định | Không lấy raw client URL |
| Host spoofing | Host/Forwarded từ request không tin cậy | Absolute URL dùng configured origin |
| Tenant khác | User A xin redirect tới order của B | Không cấp quyền/không lộ data |
| Cache | User A/B có target khác | Redirect không bị reuse sai |
| Redirect loop | Hai route rewrite trỏ qua lại | Phát hiện/giới hạn hop |
| Browser/proxy khác nhau | HTTP/1.1, HTTP/2, proxy | Không đổi ý nghĩa đã kiểm chứng |

### Test response Location thay vì chỉ response body

Một integration test tốt đọc **status code và header Location**:

```javascript
// Ví dụ ý tưởng dùng Supertest/Express trong test project.
await request(app)
  .post("/continue")
  .send({ destination: "orders" })
  .expect(303)
  .expect("Location", "/account/orders");

await request(app)
  .post("/continue")
  .send({ destination: "constructor" })
  .expect(400);
```

Để xác nhận open redirect không tồn tại, thử cả origin ngoài và các biến thể encoding trên **đúng route/parameter thực sự được hỗ trợ**. Nếu endpoint chỉ nhận route key, raw URL phải bị từ chối như một key không hợp lệ.

**Không khẳng định bảo mật chỉ từ unit test của hàm URL parser**; cần test request parser, reverse proxy, redirect response, follow behavior và quyền ở đích.

## 28. Authorization: Location nội bộ chưa chắc hợp quyền

Giả sử user ở tenant A gửi một ID hợp lệ của đơn hàng tenant B. Backend trả:

```http
HTTP/1.1 303 See Other
Location: /orders/ord_B_010
```

Đây **không phải external open redirect**, cũng không nhất thiết có CRLF injection. Nhưng nếu endpoint đích cho user A xem đơn B, đó là **Broken Object Level Authorization (BOLA)**.

Vì vậy cần kiểm tra:

1. Principal từ authentication context đã xác minh.
2. Quyền thực hiện action (xem/sửa/tạo đơn).
3. Quyền trên **order/document cụ thể**, kể cả khi ID có format hợp lệ.
4. Tenant/owner từ database hoặc trusted metadata, không lấy từ query tự khai.
5. Trạng thái tài nguyên và quyền sau khi redirect — đặc biệt trong luồng có race hoặc quyền mới bị thu hồi.
6. Response headers/cache không làm lộ Location chứa ID/token ngoài quyền.
7. Đích cuối luôn kiểm tra authorization của chính nó; không dựa vào route trước đó là “trusted”.

Location chỉ đưa browser tới một URI; nó **không tự cấp quyền truy cập URI**.

## 29. Second-order Location injection: URL lưu trong DB hoặc session

Một chuỗi có thể được lưu bằng prepared statement an toàn:

```text
Ngày 1:
  Client gửi "returnUrl".
  Backend lưu vào database bằng SQL bind.
  => Không xảy ra SQL injection ở lúc ghi.

Ngày 2:
  Background job hoặc trang login đọc returnUrl.
  Server đưa thẳng vào Location.
  => Open redirect, hoặc CRLF nếu header serializer yếu.
```

Đây là một dạng **second-order injection**: dữ liệu ban đầu được lưu như dữ liệu, rồi bị sử dụng như **URL điều hướng hoặc header value** ở một thời điểm khác.

Các nguồn cần rà soát:

- Return URL trong session, cookie, database hoặc cache.
- `postLogoutRedirect` do tenant admin cấu hình.
- OAuth client metadata được import từ partner.
- URL trong email campaign, invoice hoặc report.
- Website “trusted” nhưng tự có open redirect ở route con.
- URL do webhook, third-party callback hoặc job tạo.
- URL do LLM/automation đề xuất.

Không coi dữ liệu “đến từ cấu hình nội bộ” là an toàn nếu user có quyền chỉnh config. Với các URL có đặc quyền như OAuth callback, cần quy trình cấp phép, lưu bản bất biến, kiểm tra quyền cập nhật và audit.

## 30. Resource limits, lỗi và logging

HTTP redirect có thể gây rủi ro vận hành khi:

- Location quá dài dẫn đến proxy/browser xử lý khác nhau hoặc log quá lớn.
- Redirect loop tạo nhiều request và tốn tài nguyên.
- Nhiều redirect hops làm lộ cookie/referrer hoặc dẫn user sang host khác.
- Mỗi request bắt redirect qua service đối tác ngoài kiểm soát, gây khó debug.
- Một URL có query mang PII/secret bị ghi nguyên văn vào access logs.
- Cache vô tình lưu redirect có token riêng của user.
- Khi URL validator lỗi, code tự **fallback sang redirect raw**.

Nên thiết lập:

| Hạng mục | Kiểm soát |
| --- | --- |
| Input size | Giới hạn độ dài và kiểu trước URL parse |
| Header value | Framework API, không chứa CTL, không raw serialization |
| Destination | Route/partner registry, không allow-any URL |
| Redirect hops | Theo dõi và giới hạn chain theo client/service |
| Cache | `no-store` khi target mang trạng thái riêng, chú ý redirect permanent |
| Logging | Ghi route key, category, status; tránh raw secret/query |
| Error handling | Từ chối/fallback tới trusted route; không fail open |
| Monitoring | Tỷ lệ redirect thất bại, external domain, invalid URL, loops |
| Tenant isolation | Quyền trên tài nguyên và scope cache |
| Partner registration | Review, version, revocation, audit trail |

Một audit event mẫu:

```json
{
  "event": "navigation.redirect",
  "routeKey": "myOrders",
  "status": 303,
  "tenantId": "tenant-a",
  "outcome": "allowed",
  "correlationId": "req-183"
}
```

Các trường như `tenantId` và `outcome` phải do server xác minh/tạo. Không ghi URL đích chứa token hay dữ liệu cá nhân vào log chung chỉ để tiện chẩn đoán.

## 31. Checklist code review cho Location header

Khi review một endpoint có redirect, hãy hỏi:

1. `Location` được tạo từ đâu: route cố định, input từ client, `Referer`, session/DB, Host hay partner metadata?
2. Có cần user chọn URL tự do không, hay có thể thay bằng route enum/ID?
3. Có xây raw HTTP response/header lines bằng nối chuỗi không?
4. Header value có thể chứa CR/LF, NUL, control character hoặc ký tự bị decode khác ở một lớp sau không?
5. Framework/server/proxy đang dùng có kiểm tra header name/value đúng phiên bản không?
6. Có dùng `startsWith("/")`, `includes(domain)`, `endsWith(domain)` hoặc regex URL không đủ ngữ nghĩa không?
7. Nếu nhận absolute URL, có parser chuẩn và so khớp **exact origin/host/path** theo policy không?
8. Có kiểm tra scheme, username/password, port, fragment, query, IDN, backslash, network-path reference không?
9. Có URL được decode nhiều lần hoặc path được router khác normalize lại không?
10. Nếu cần query/path dynamic, có tạo từ **field có kiểu** và builder thay raw string không?
11. Có dùng configured canonical origin thay Host/Forwarded untrusted không?
12. Nếu reverse proxy cấp Forwarded headers, có trusted proxy hop/IP và edge rewrite rõ ràng không?
13. Có external redirect chain qua host đã allowlist nhưng sang host không mong muốn không?
14. `201 Location` có được lấy từ tài nguyên vừa tạo, không phải raw request URL không?
15. `302/303/307/308` có phù hợp ngữ nghĩa method/body và dữ liệu nhạy cảm không?
16. Có dùng `returnTo` hoặc OAuth `redirect_uri` đúng protocol và client registration không?
17. Có kiểm tra principal/tenant/object authorization ở source và destination không?
18. Có cache/logout/login redirects mang state riêng mà không bảo vệ cache policy không?
19. Có secrets trong URL query, logs, referrer hoặc browser history không?
20. Có test response Location thật ở browser/client/proxy thay vì chỉ test helper không?
21. Có xử lý invalid URL **fail closed**, không retry bằng redirect trực tiếp không?
22. Có thống kê redirect loops và destination bất thường không?

**Điểm kiểm tra nhanh:** tìm `redirect(`, `Location`, `setHeader(`, `ResponseEntity.location`, `RedirectView`, `url_for(_external=True)`, `request.host_url`, `req.headers.host`, `X-Forwarded-Host`. Sau đó truy vết dữ liệu đến từ đâu và có thể ảnh hưởng **header syntax hay URL authority** không.

## 32. Tình huống thực hành: đăng nhập rồi quay lại trang đơn hàng

Một ứng dụng SaaS có form login:

```http
POST /login?next=//external.example.test/account
Content-Type: application/x-www-form-urlencoded

username=tester&password=example
```

Backend hiện tại:

```javascript
// KHÔNG AN TOÀN: minh họa lỗi ghép raw next và Host.
app.post("/login", async (req, res) => {
  const principal = await authenticateUser(req.body);
  if (!principal) return res.sendStatus(401);

  const next = req.query.next || "/dashboard";
  const host = req.get("host");

  await establishSession(req, res, principal);
  // URL parser sẽ hiểu //external.example.test là authority mới.
  // Base từ Host cũng không an toàn nếu Host chưa được xác minh.
  const destination = new URL(next, "https://" + host).toString();
  return res.redirect(307, destination);
});
```

Ứng dụng nằm sau reverse proxy, đôi khi backend được truy cập trực tiếp. User tenant A có thể gửi `next` trỏ tới ID đơn của B. Nhóm phát triển đề xuất chỉ chặn ký tự `\r` và `\n` để sửa lỗi.

### 32.1. Xác định các rủi ro độc lập

1. **Open redirect:** `next` cho phép network-path reference/URL mơ hồ mà không có route allowlist.
2. **Host header trust:** `host` đến từ HTTP request; nếu không được kiểm tra, absolute URL được sinh có thể mang authority sai.
3. **CRLF chưa phải toàn bộ vấn đề:** chặn CR/LF giảm một loại header injection nhưng không ngăn URL ngoài.
4. **307 giữ method/body:** redirect từ POST login có nguy cơ chuyển POST body/credential tới đích không mong muốn nếu destination bị điều khiển.
5. **Authorization chéo tenant:** `next` có thể nhắm tới tài nguyên không thuộc quyền; destination vẫn phải kiểm tra owner.
6. **Sai ngữ nghĩa login flow:** thường nên dùng `303` để chuyển POST form thành GET.
7. **Không có policy query/fragment:** `next` có thể chứa state/token hoặc route gây side effect.
8. **Proxy/cache:** reverse proxy/CDN có thể rewrite Location hoặc cache redirect sai, cần kiểm tra các hop.
9. **Second-order:** nếu `next` được lưu trong session trước login, việc đọc lại sau login không tự làm nó trusted.
10. **Resource/monitoring:** thiếu giới hạn redirect hops, input length và logging tránh lộ URL.

### 32.2. Contract sửa an toàn

Thay `next` bằng:

```json
{
  "afterLogin": "myOrders"
}
```

Nếu thật sự cần mở đơn cụ thể:

```json
{
  "afterLogin": "orderDetails",
  "orderId": "ord_1001"
}
```

Server kiểm tra `orderId` theo ID contract và **quyền trên order**; sau đó tạo `/orders/ord_1001` bằng route builder. Không cho client cung cấp absolute URL, authority, scheme hoặc query tùy ý.

### 32.3. Luồng xử lý đề xuất

```text
POST /login { credentials, afterLogin, orderId? }
  -> parse schema, giới hạn kiểu/độ dài
  -> authenticate principal
  -> rotate/create session an toàn
  -> choose afterLogin from enum
  -> nếu orderDetails: check principal có quyền với orderId
  -> build trusted relative Location from route builder
  -> return 303 See Other + Cache-Control: no-store
  -> GET destination với authorization độc lập
```

Ví dụ minh họa:

```javascript
function destinationAfterLogin(choice, orderId, principal) {
  if (choice === "dashboard") return "/dashboard";
  if (choice === "myOrders") return "/account/orders";

  if (choice === "orderDetails") {
    if (typeof orderId !== "string" ||
        !/^ord_[A-Za-z0-9_-]{1,40}$/.test(orderId)) {
      throw new TypeError("orderId không hợp lệ");
    }

    // Hàm này cần được gọi sau khi authorization thực sự hoàn tất;
    // minh họa dưới đây chỉ dựng path theo contract.
    return "/orders/" + encodeURIComponent(orderId);
  }

  throw new TypeError("afterLogin không hợp lệ");
}

// Ở controller thật: authorizeOrderRead(principal, orderId)
// trước khi gọi destinationAfterLogin cho orderDetails.
```

Nếu có external partner redirect thật sự, dùng **tính năng riêng với registry callback URL và policy riêng**, không mở rộng `afterLogin` thành arbitrary URL.

### 32.4. Ca kiểm thử tối thiểu

- `afterLogin=myOrders` trả `303 Location: /account/orders`.
- Route key không hợp lệ bị từ chối.
- `next=//external.example.test` không được chấp nhận như một route.
- URL có CR/LF/encoded CRLF không thể tạo header thứ hai.
- Host/Forwarded bị giả mạo không đổi relative Location.
- `orderDetails` với ID của tenant B không được cấp quyền cho user A.
- Request POST login không bị 307 chuyển body sang host khác.
- Redirect không mang password/session token trong URL.
- 201 Location (khi tạo đơn) do resource ID do server cấp.
- Không có redirect loop hoặc cache dùng nhầm thông tin giữa hai tenant.
- Khi có proxy/CDN, kiểm tra Location thực tế ở public endpoint.

## 33. Ghi nhớ

**Location header có hai ranh giới injection độc lập:** giá trị header không được làm hỏng **cú pháp HTTP** qua CRLF/response splitting, và URI reference không được đưa client đến **đích ngoài chính sách** qua open redirect. Framework API giúp bảo vệ cấu trúc header, nhưng **không thay URL allowlist**. Ngược lại, kiểm tra scheme/host đúng vẫn phải kết hợp cấm control characters và serialize header an toàn.

Ưu tiên **route ID/enum → relative path do server quyết định**. Khi thật sự cần URL ngoài, dùng **URL parser chuẩn + exact allowlist origin/path**, cấm userinfo, port/query/fragment ngoài policy và tránh các đường decoding mơ hồ. Không tin `Host`, `Forwarded`, `Referer`, raw `next` hoặc URL lưu trong database chỉ vì nó đã qua một bước xử lý trước đó.

Chọn status theo ngữ nghĩa, đặc biệt `303` sau POST và sự bảo toàn method/body ở `307/308`. Kiểm tra **tenant/object authorization**, quyền ở đích, OAuth callback registration, token/cookie/cache/referrer và proxy redirects. Kiểm thử cả **response header thực, redirect chain và hành vi client**, không chỉ parser/helper — để input không biến thành header syntax hoặc quyền quyết định nơi người dùng và dữ liệu được chuyển tới.

