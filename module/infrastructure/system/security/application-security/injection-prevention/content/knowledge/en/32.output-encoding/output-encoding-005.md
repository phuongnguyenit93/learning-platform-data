# URL encoder: mã hóa đúng từng thành phần URL để bảo vệ ranh giới dữ liệu

> **Chương:** Output encoding  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề trực tiếp:** URL encoder — cách chuyển dữ liệu chưa tin cậy thành biểu diễn phù hợp với **từng thành phần URL** (query parameter, path segment, fragment, form field), tránh để ký tự dữ liệu trở thành cú pháp phân tách URL. Bài phân tích cả giới hạn: URL encoding **không thay** allowlist URL, phân quyền, phòng chống SSRF, path traversal, XSS hay SQL/command injection.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích URL encoding/percent-encoding và cách UTF-8 bytes được biểu diễn dưới dạng `%HH`; phân biệt với HTML escaping, JavaScript string escaping, Base64 và encryption.
2. Phân biệt **scheme**, **authority/host**, **path**, **path segment**, **query string**, **query parameter name/value** và **fragment**; chọn encoder chính xác cho từng vị trí.
3. Hiểu khi nào dùng `encodeURIComponent`, `encodeURI`, `URL`, `URLSearchParams`, `urllib.parse.quote`, `urlencode`, Java `URLEncoder` và Go `net/url`.
4. Tránh lỗi ghép raw input vào query/path, mã hóa cả URL thay vì component, double encoding, double decoding, dùng form encoding cho path, hoặc xem encoding như authorization.
5. Phân biệt đường dẫn URL và filesystem, percent-encoded separators, dot-segments, normalization và proxy/router decoding differences.
6. Kiểm soát **URL được người dùng cung cấp nguyên vẹn** bằng URL parsing, scheme/host/port policy, redirect validation và SSRF restrictions; không cố “sanitize” bằng `encodeURIComponent(fullURL)`.
7. Hiểu rằng một URL đã được encode vẫn có thể tạo XSS nếu gắn vào HTML attribute, JavaScript source hoặc click handler mà không áp **output encoding ở ngữ cảnh ngoài** và scheme validation.
8. Xây unit/integration tests cho Unicode, dấu `&`, `=`, `?`, `#`, `+`, `%`, `/`, `..`, query duplicates, redirects và URL transformations qua reverse proxy.
9. Review một flow thực tế và viết checklist ứng dụng URL encoder trong phòng chống injection.

## 1. URL encoder là gì?

**URL encoder** là một cơ chế biểu diễn những ký tự hoặc bytes trong URL theo quy tắc của **đúng thành phần** URL cần điền. Hình thức phổ biến nhất là **percent-encoding**: một byte được ghi dưới dạng dấu `%` và hai chữ số hexadecimal.

Ví dụ minh họa khi encode một **query parameter value**:

```text
Input text:       cà phê & trà
UTF-8 bytes:      ... C3 A0 ... C3 AA ... 26 ...
Encoded value:    c%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

Ở đây dấu `&` là dữ liệu thuộc tên sản phẩm, không còn được hiểu là dấu phân tách hai query parameters.

Một URL cuối có thể trông như:

```text
https://shop.example/search?q=c%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

Đây chỉ là domain minh họa. Encoder **không làm giá trị trở nên “đáng tin”**: nó chỉ giữ một số ký tự dữ liệu khỏi bị diễn giải như cú pháp URL tại vị trí xác định.

### 1.1. Tại sao chủ đề nằm trong Injection Prevention?

Injection thường xảy ra khi dữ liệu chưa tin cậy được đưa vào một ngôn ngữ hoặc giao thức có cú pháp riêng. URL có những ký tự cấu trúc như `?`, `&`, `=`, `#`, `/` và `:`. Nếu ghép dữ liệu vào URL mà không tách bạch **giá trị** với **cú pháp**, đầu vào có thể đổi meaning của request.

Ví dụ không an toàn:

```js
// KHÔNG NÊN: dữ liệu user thay đổi cấu trúc query string.
const url = "/search?q=" + userSearch;
```

Nếu `userSearch` là:

```text
notebook&sort=price
```

thì URL ghép ra là:

```text
/search?q=notebook&sort=price
```

Bây giờ `sort=price` đã trở thành **query parameter mới**, dù ứng dụng chỉ định nhận một giá trị tìm kiếm.

Bằng cách dùng serializer cho query parameters:

```js
const params = new URLSearchParams();
params.set("q", userSearch);

const url = "/search?" + params.toString();
```

giá trị sẽ là dữ liệu của `q`, không tự tạo một key `sort`.

### 1.2. Tác hại có thể xảy ra khi xử lý URL sai

- **Parameter pollution/query injection:** đầu vào tạo thêm, thay đổi hoặc lặp query keys.
- **Redirect manipulation:** chuỗi người dùng ảnh hưởng `Location`, route đích hoặc external URL.
- **Path traversal qua URL route:** ký tự path/dot-segment và nhiều tầng decode tác động tới đường dẫn.
- **SSRF:** backend fetch một URL trỏ tới host, IP hoặc tài nguyên ngoài policy.
- **XSS trong HTML/JS contexts:** một URL được gắn trực tiếp vào HTML attribute hoặc JavaScript mà không xử lý đúng.
- **Phân quyền sai:** backend dựa vào query parameter/URL path mà không xác thực object/tenant permissions.
- **Chữ ký URL/HMAC không khớp:** bên ký và bên xác minh canonicalize/encode khác nhau.

**Không phải rủi ro nào cũng được xử lý bằng URL encoder.** URL encoding giải quyết việc **giữ nguyên dữ liệu bên trong thành phần URL**. Những lựa chọn **đích truy cập, scheme, quyền và hành động** phải được kiểm soát bằng chính sách khác.

## 2. Phân tích cấu trúc URL trước khi chọn encoder

Một URL đầy đủ có thể được biểu diễn:

```text
https://user:pass@api.example.com:8443/orders/42?sort=price&view=full#details
^^^^^  ^^^^^^^^^ ^^^^^^^^^^^^^^^ ^^^^^^^^^^ ^^^^^^^^^^^^^^^^^ ^^^^^^^
scheme  userinfo  authority/host   path        query             fragment
```

Cách đọc rõ hơn:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Scheme | `https` | Giao thức xử lý URL |
| Userinfo | `user:pass@` | Thông tin user trong authority; nên tránh cho URL web hiện đại khi không cần |
| Host | `api.example.com` | Server/đích kết nối |
| Port | `8443` | Cổng |
| Path | `/orders/42` | Đường dẫn đến resource |
| Path segment | `42` | Một thành phần giữa các dấu slash |
| Query | `sort=price&view=full` | Chuỗi các cặp name/value theo quy ước ứng dụng |
| Parameter value | `price` | Dữ liệu của key `sort` |
| Fragment | `details` | Phần sau `#`, thông thường không gửi lên server trong HTTP request |

Một URL có thể có cấu trúc đặc thù theo scheme; không nên coi mọi URL là HTTP URL. Bài này tập trung HTTP/HTTPS web APIs và browser URL contexts.

### 2.1. Các ký tự có chức năng cấu trúc

| Ký tự | Nghĩa thường gặp trong URL | Điều có thể sai khi ghép raw |
|---|---|---|
| `?` | Mở đầu query | Giá trị trong path có thể bị coi là query |
| `&` | Phân tách query pairs theo convention | Giá trị query thành parameter mới |
| `=` | Phân tách name/value theo convention | Thay shape parameter |
| `#` | Mở đầu fragment | Phần sau không còn thuộc query/path |
| `/` | Phân tách path segments | Giá trị một segment thành nhiều segments |
| `%` | Mở đầu percent-encoded octet | Decode không mong muốn hoặc malformed sequence |
| `+` | Trong form-urlencoded thường tượng trưng space | Giá trị dấu cộng bị đổi thành space |
| `:` | Scheme/port và các cú pháp khác | Dữ liệu bị hiểu là scheme nếu chọn sai vị trí |
| `@` | Phân tách userinfo khỏi host | Host parsing confusion nếu xử lý URL thô |

Bảng chỉ minh họa các cách diễn giải phổ biến. **Ký tự nào cần encode phụ thuộc component, serializer và tiêu chuẩn được dùng**; không có “escape mọi ký tự nguy hiểm” chung cho mọi phần của URL.

### 2.2. URL đầy đủ khác một query value

Đây là **URL đầy đủ**:

```text
https://example.test/search?q=hello%20world
```

Đây là **query value** trước khi encode:

```text
hello world
```

Nếu dùng `encodeURIComponent` cho toàn bộ URL:

```js
const full = "https://example.test/search?q=hello world";
const broken = encodeURIComponent(full);
// https%3A%2F%2Fexample.test%2Fsearch%3Fq%3Dhello%20world
```

chuỗi nhận được không còn là một HTTP URL có cấu trúc như ban đầu: dấu `:`, `/`, `?` và `=` đã bị encode thành dữ liệu. **Encoder cho component không được dùng để encode nguyên URL đã được cấu trúc**.

### 2.3. Ký tự reserved và unreserved

Theo mô hình URI phổ biến, các ký tự như chữ cái ASCII, chữ số, `-`, `.`, `_`, `~` thuộc nhóm **unreserved**; các ký tự khác có thể mang nghĩa đặc biệt trong từng component.

Nhưng **“unreserved” không đồng nghĩa an toàn trong mọi ngữ cảnh**. Ví dụ `..` gồm hai dấu chấm không cần percent-encode theo một số encoder, nhưng nó có thể là **parent path segment** sau khi URL/path được normalize.

**Bất biến:** URL encoding bảo toàn *ranh giới cú pháp của một thành phần*, còn validation/authorization phải bảo toàn *ranh giới tài nguyên và hành động*.

## 3. Percent-encoding hoạt động trên UTF-8 bytes

### 3.1. Quy trình khái niệm

Với một đoạn Unicode text cần percent-encode:

1. Biểu diễn text thành chuỗi UTF-8 bytes.
2. Đối với byte cần encode theo component policy, ghi `%HH`.
3. Giữ các ký tự được phép ở vị trí đó.
4. Ghép **các component đã encode** vào cấu trúc URL do ứng dụng xây.

Ví dụ `&` là byte hexadecimal `26` nên dạng percent-encoded là `%26`. Một ký tự Unicode có thể tạo nhiều bytes UTF-8, mỗi byte được encode riêng.

```text
Text:          Hà Nội
Query value:   H%C3%A0%20N%E1%BB%99i
```

Không phải “mỗi ký tự Unicode biến thành một %HH”: các code point ngoài ASCII thường cần **nhiều** bytes.

### 3.2. Percent-encoding không phải encryption

Bất kỳ bên nhận URL nào cũng có thể decode `%26` thành `&`. Đây là **biểu diễn**, không phải bảo mật, mã hóa bí mật, che dấu PII hay ngăn truy cập dữ liệu.

Không đặt token, mật khẩu, session IDs hoặc thông tin cá nhân vào query string rồi nghĩ URL encoding làm chúng bí mật. URL có thể xuất hiện trong log, browser history, referrer hoặc analytics.

### 3.3. Percent-encoding không phải Base64

Base64 biểu diễn binary thành một bảng ký tự khác; URL-safe Base64 thay một số ký tự để phù hợp URL. Nhưng nếu đưa chuỗi Base64 vào query/path, vẫn phải hiểu **semantics của vị trí đó**, padding `=`, normalization và parser.

Dùng Base64 hay URL-safe Base64 không tự ngăn open redirects, SSRF, authorization bypass hoặc command injection ở tầng tiếp theo.

### 3.4. Ký tự `%` và dữ liệu đã encode

Giả sử text người dùng gõ là:

```text
100% free
```

Giá trị query theo `encodeURIComponent`:

```text
100%25%20free
```

Nếu input đã là raw encoded text `%25` nhưng ứng dụng tưởng đó là plaintext và encode lại, ta có thể nhận `%2525`. Đây là **double encoding**, không nhất thiết là lỗi trong mọi pipeline, nhưng sẽ sai nếu caller và server hiểu khác nhau về “giá trị đã được encode hay chưa”.

**Quy tắc thiết kế:** API function nhận **raw component value** và làm **một lần serialization có chủ đích**. Không chuyền string “có thể đã encode” giữa các tầng mà không có contract.

## 4. Đặt encoding ở ranh giới sử dụng, không sửa dữ liệu gốc

Một dữ liệu như:

```text
Tên tìm kiếm: "sách & phim"
```

có thể đi đến:

- JSON API response.
- HTML text node.
- HTML attribute.
- URL query value.
- SQL query parameter.
- Log event field.

Mỗi đích có quy tắc riêng. Đừng lưu một bản “đã URL-encode” trong database rồi dùng nó trực tiếp vào HTML, SQL hoặc clipboard.

### 4.1. Data-first và sink-specific transformation

```mermaid
flowchart TD
    A["Dữ liệu gốc: sách & phim"] --> B["URL query serializer"]
    A --> C["HTML text/attribute encoder"]
    A --> D["SQL bound parameter"]
    A --> E["JSON serializer"]
    B --> F["Query q=s%C3%A1ch%20%26%20phim"]
    C --> G["HTML phù hợp context"]
    D --> H["DB query dùng bind"]
    E --> I["JSON response"]
```

**Không lấy đầu ra của B để thay thế tất cả C/D/E.** URL encoding chỉ là một công cụ phù hợp với URL component.

### 4.2. Chuỗi dữ liệu nào được xem là chưa tin cậy?

Không chỉ có HTTP query input. URL component có thể đến từ:

- Form field, JSON request body, route param.
- Database record có dữ liệu người dùng.
- Webhook, queue, CSV import, CMS content.
- Tên file upload, display name, search string.
- External API response hoặc AI-generated text.

**Stored data vẫn có thể không tin cậy** khi được đưa sang URL sink mới. Không coi việc một chuỗi đã nằm trong DB hoặc đã được URL-encoded bởi frontend là bằng chứng an toàn.


## 5. JavaScript: `encodeURIComponent` và `encodeURI` có mục đích khác nhau

### 5.1. `encodeURIComponent` dành cho một giá trị URL component

```js
const input = "book & film? giá=100%";

console.log(encodeURIComponent(input));
// book%20%26%20film%3F%20gi%C3%A1%3D100%25
```

Các ký tự `&`, `?`, `=` và `%` được encode để không tự thay đổi cấu trúc query khi input được đặt vào một **query parameter value**.

### 5.2. `encodeURI` giữ nhiều dấu cấu trúc

```js
const input = "https://shop.example/search?q=book & film";
console.log(encodeURI(input));
// Giữ https://, ?q= và dấu &.
```

`encodeURI` có thể phù hợp khi biểu diễn một URI đã có cấu trúc, nhưng **không phù hợp để tách dữ liệu vào query value**:

```js
// KHÔNG NÊN: dấu & của userSearch có thể tồn tại.
const url = "/search?q=" + encodeURI(userSearch);
```

| Input | `encodeURIComponent` | `encodeURI` |
|---|---|---|
| `a b` | `a%20b` | `a%20b` |
| `a&b` | `a%26b` | `a&b` |
| `a=b` | `a%3Db` | `a=b` |
| `a?b` | `a%3Fb` | `a?b` |
| `a#b` | `a%23b` | `a#b` |
| `a/b` | `a%2Fb` | `a/b` |
| `a%b` | `a%25b` | `a%25b` |
| `a+b` | `a%2Bb` | `a+b` |

**Kết luận:** encoder phải khớp thành phần URL. Một API có tên “URL encoder” không đủ chứng minh dùng đúng.

### 5.3. Khi nào cần `decodeURIComponent`?

```js
const encoded = "s%C3%A1ch%20%26%20phim";
const decoded = decodeURIComponent(encoded);
// sách & phim
```

Chỉ decode **đúng một component** theo contract. `decodeURIComponent` có thể ném `URIError` với percent sequences hoặc UTF-8 không hợp lệ. Không gọi lặp nhiều lần chỉ để “làm sạch” và không decode lại giá trị mà framework query parser đã decode sẵn.

### 5.4. Unicode string không hợp lệ

`encodeURIComponent` có thể ném `URIError` khi JavaScript string chứa **lone surrogate**. Một số APIs chuyển text thành Unicode scalar values và thay malformed input bằng replacement character; vì vậy không giả định mọi encoder có cùng behavior với Unicode không hợp lệ. Nếu cần bảo toàn byte-for-byte, hãy dùng contract bytes/encoding rõ ràng và test theo runtime thực.

## 6. JavaScript hiện đại: `URL` và `URLSearchParams`

Thay vì tự ghép `?`, `&`, `=`, hãy dùng serializer biết cấu trúc query.

### 6.1. Một query value chứa ký tự phân tách

```js
const url = new URL("https://shop.example/search");
const userInput = "sách & phim? giá=100%";

url.searchParams.set("q", userInput);
console.log(url.toString());
// https://shop.example/search?q=s%C3%A1ch+%26+phim%3F+gi%C3%A1%3D100%25
```

`URLSearchParams` áp dụng quy tắc `application/x-www-form-urlencoded`: spaces thường được biểu diễn là `+`. Trong khi đó `encodeURIComponent` encode spaces thành `%20`. Cả hai có thể phục hồi text nếu bên nhận dùng đúng parser, nhưng **không giống nhau byte-for-byte**.

### 6.2. Truyền raw value, không truyền chuỗi đã encode

```js
const params = new URLSearchParams();

params.set("q", encodeURIComponent("a&b"));
console.log(params.toString());
// q=a%2526b (double-encoded)

params.set("q", "a&b");
console.log(params.toString());
// q=a%26b
```

`URLSearchParams` tự encode. Đừng encode thủ công trước khi gọi `set`/`append`.

### 6.3. `append` và `set` với duplicate query keys

```js
const params = new URLSearchParams();
params.append("tag", "red");
params.append("tag", "blue");
console.log(params.toString());
// tag=red&tag=blue

params.set("tag", "green");
console.log(params.toString());
// tag=green
```

`append` cho phép nhiều values cùng key, còn `set` thay các values của key đó. Một API filter tags có thể cho phép duplicates; các keys nhạy cảm như `redirect_uri`, `role` hoặc `signature` thường cần quy tắc chặt hơn. **URL encoding không tự chống query parameter pollution** khi backend và gateway chọn first/last value khác nhau.

### 6.4. Query keys cũng cần cấu trúc và allowlist

```js
const params = new URLSearchParams();
params.set("q", userText);
params.set("sort", allowlistedSort); 
```

Ở đây key names là constants. Nếu client được phép tự chọn query key, serializer sẽ encode đúng cú pháp nhưng vẫn có thể tạo **một key ngoài ý định nghiệp vụ**. Dùng enum/allowlist trên query keys và giá trị nhạy cảm; không giao quyền thiết kế request cho input.

### 6.5. Base URL phải thuộc chính sách

```js
const url = new URL("/search", "https://shop.example");
url.searchParams.set("q", userText);
```

`shop.example` là trusted base. Nếu user được chọn full base URL, `URLSearchParams` vẫn không chặn việc URL trỏ sang một host độc hại. **Destination selection** cần validation riêng để tránh SSRF/open redirect.

### 6.6. Signed URLs và canonicalization

Một URL đã được ký có thể ràng buộc chữ ký với encoding, thứ tự parameters và canonical query string. `URLSearchParams.sort()` hoặc set một parameter có thể làm thay đổi biểu diễn (ví dụ space thành `+`) và phá signature, dù logic dữ liệu tưởng như không đổi.

Khi xử lý signed URLs, dùng serialization/canonicalization theo đúng provider protocol; không tự parse rồi serialize lại một signed URL và giả định signature vẫn hợp lệ. Nếu ký trên dữ liệu do user kiểm soát, phải định nghĩa chính xác các bytes được ký và không để gateway/backend chuẩn hóa khác nhau.


## 7. Dấu cộng `+` và khoảng trắng trong query/form encoding

`application/x-www-form-urlencoded` có những quy tắc riêng về spaces. Ví dụ:

```text
Giá trị gốc:       a+b c
Form encoded:      a%2Bb+c
Decoded value:     a+b c
```

- Dấu `+` là **ký tự dữ liệu** được encode thành `%2B`.
- Dấu space trong dữ liệu thường được serialize thành `+`.
- Form/query parser theo quy tắc này sẽ decode `+` thành space.

### 7.1. Hai cách encode space

```js
const value = "a b+c";
console.log(encodeURIComponent(value));
// a%20b%2Bc

console.log(new URLSearchParams({ q: value }).toString());
// q=a+b%2Bc
```

Cả hai biểu diễn có thể phục hồi giá trị gốc ở bộ nhận phù hợp. Nhưng một HMAC signature dựa trên raw query string sẽ **khác nhau** nếu thay `%20` thành `+` mà không áp cùng canonicalization specification.

### 7.2. Parser khác nhau dẫn đến request confusion

Một parser có thể phân biệt hay gộp duplicate keys khác parser khác; một số thư viện xem dấu `;` như query separator còn thư viện khác không; một số decode malformed `%` lỏng hơn. Vì thế:

- Áp cùng quy tắc canonicalization giữa nơi **check quyền/chữ ký** và nơi **sử dụng dữ liệu**.
- Với query names quan trọng (ví dụ `redirect_uri`), quy định rõ zero/one/multiple occurrences.
- Không tự tin rằng URL-encoded text là “một query value duy nhất” nếu cả URL đã được parse rồi input bị decode lại.
- Nếu security check dùng raw query, business handler lại dùng parsed query, cần test parser differential.

### 7.3. Dấu `#` trong query value

```js
const text = "document#chapter-2";

const wrong = "/search?q=" + text;
// #chapter-2 trở thành fragment, không còn thuộc q.

const right = "/search?" +
  new URLSearchParams({ q: text }).toString();
// /search?q=document%23chapter-2
```

Fragment thường **không được gửi** trong HTTP request target. Một dấu `#` không encode có thể khiến server không nhận đủ giá trị tìm kiếm.

## 8. URL path segment khác query parameter

Path:

```text
/files/{folderId}/{fileId}
/users/{userId}/invoices/{invoiceId}
```

Mỗi phần trong ngoặc nhọn nên là một **path segment** có grammar rõ, không phải arbitrary relative path. Slash `/` và dot segments có ý nghĩa định tuyến riêng.

### 8.1. Encode một segment, không encode toàn bộ path

```js
const id = "user/42";
const segment = encodeURIComponent(id);
// user%2F42

const url = new URL("/users/" + segment, "https://api.example");
console.log(url.pathname);
// /users/user%2F42
```

Ở thời điểm serialize, `%2F` giữ slash như dữ liệu trong segment. Nhưng proxy/router/framework **có thể decode encoded slash trước routing** hoặc từ chối route chứa nó. Vì thế, **không nên coi encodeURIComponent đủ bảo đảm arbitrary slash vẫn thuộc một segment ở mọi backend**. Nếu ID không cần slash, tốt nhất **validate ID grammar** (UUID, opaque token, allowed characters) để từ chối slash từ đầu.

### 8.2. `..` là unreserved nhưng có ngữ nghĩa path

```js
console.log(encodeURIComponent(".."));
// ..

const url = new URL("/files/../private", "https://api.example");
console.log(url.pathname);
// /private
```

`..` gồm hai dấu chấm unreserved và có thể được giữ nguyên qua component encoding. Sau đó URL parser/path resolver có thể biến nó thành **parent navigation**. Một số URL parsers còn xử lý các dạng percent-encoded dot segments theo quy tắc riêng.

**Không dùng URL encoding để “chống path traversal”**. Nếu nghiệp vụ cần file, hãy nhận file ID và kiểm tra quyền; nếu cần relative path, validate segment, normalize/canonicalize dưới root và xử lý symlink/TOCTOU theo threat model.

### 8.3. Encoded slash không có cùng behavior trên mọi tầng

```text
User input:           a/b
URL-encoded segment:  a%2Fb
Proxy decoded once:   a/b
Router splits:        "a", "b" (tùy cấu hình)
```

Khi gateway/edge và app có quy tắc decoding khác nhau, một field đã được encode có thể trở thành **route structure** ở tầng sau. Vì vậy test đường HTTP thực tế và tránh slash trong identifiers khi không cần.

### 8.4. Không dùng `URL.pathname` làm nơi “nhét raw path”

WHATWG `URL` có quy tắc riêng cho xử lý special URLs, dot segments, Unicode, percent escapes và separators. Chỉ đặt `url.pathname = rawInput` không đồng nghĩa rawInput được validate thành một segment; pathname mô tả **toàn path**, không phải value trong một parameter.

Tốt hơn là:

1. Thiết kế fixed route structure.
2. Validate từng variable segment theo business grammar.
3. Encode từng segment theo contract.
4. Kiểm thử cách proxy/router decode.
5. Ở server, kiểm tra object ID/authorization chứ không tin route text.

### 8.5. URL path khác filesystem path

Nếu server nối raw HTTP path thành filesystem path, có thể gây **path traversal** dù URL đã được percent-encoded trước đó. Một file path nằm trong folder của tenant cũng không chứng minh user có quyền tải file ấy. Nên dùng opaque file ID → metadata → tenant/owner permission → storage key do server quản lý.

## 9. Path segment, relative path và fragment: dùng đúng ngữ cảnh

### 9.1. Một segment an toàn hơn arbitrary path

Ví dụ endpoint:

```http
GET /api/files/{fileId}
```

Nếu `fileId` là UUID do server cấp, có thể validate:

```js
const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function requireFileId(value) {
  if (typeof value !== "string" || !UUID_RE.test(value)) {
    throw new Error("INVALID_FILE_ID");
  }
  return value;
}
```

Đây là một grammar UUID tổng quát phục vụ minh họa; hệ thống thực phải dùng định dạng ID đúng contract và **vẫn kiểm tra quyền** của object. Việc ID có hình dạng UUID không làm nó thành capability authorization.

### 9.2. Nếu cần nhiều segments, tách dữ liệu trước

```js
const trustedSegments = ["reports", "2026"];
const fileId = requireFileId(inputId);

const encodedPath = "/" +
  [...trustedSegments, fileId]
    .map((part) => encodeURIComponent(part))
    .join("/");
```

Các dấu slash trong path được code ứng dụng đặt **giữa các segments**, không đến từ user input. Khi cho arbitrary segments, cần validate cả empty strings, `.`/`..`, separator, reserved names và độ sâu.

### 9.3. Fragment không có nghĩa là authorization

```js
const url = new URL("https://docs.example/article");
url.hash = "section-" + sectionId;
```

URL fragment dùng cho navigation/client-side semantics và thường không gửi đến HTTP server. Không đặt token hoặc thông tin chứng minh quyền vào fragment rồi mong backend kiểm tra nó; nếu frontend tự dùng fragment để quyết định hành động, cần validation/DOM safety riêng.

`URL.hash` là setter cho toàn fragment, không phải cơ chế phân quyền hay XSS sanitizer. Nếu thay fragment thành một selector hoặc HTML injection sink trong frontend, vẫn phải dùng DOM-safe API và kiểm tra grammar.

### 9.4. Một số thư viện xử lý fragment khác query

Đừng áp quy tắc `URLSearchParams` cho fragment tùy tiện nếu sản phẩm dùng fragment theo grammar khác (ví dụ SPA hash router). Hash route có thể là một **ngôn ngữ route riêng** với delimiters `?`/`/`/&`/`=`; cần parser/serializer riêng và kiểm thử code frontend.

## 10. Python: `urllib.parse` và `requests`

Python có nhiều APIs cho percent-encoding, mỗi API có semantics riêng.

### 10.1. `quote` cho path segment

```python
from urllib.parse import quote

raw = "báo cáo & giá/2026.pdf"

print(quote(raw, safe=""))
# b%C3%A1o%20c%C3%A1o%20%26%20gi%C3%A1%2F2026.pdf
```

**Điểm quan trọng:** `urllib.parse.quote` mặc định có `safe="/"`, phù hợp khi muốn giữ path separators trong một path string, **không phù hợp khi cần cô lập một segment có slash**.

```python
from urllib.parse import quote

assert quote("a/b") == "a/b"        # Default giữ slash.
assert quote("a/b", safe="") == "a%2Fb"
```

Để encode một giá trị path segment, dùng `safe=""` và vẫn validate rằng giá trị không phải `.`/`..`, không chứa separators nếu business ID không cho phép.

### 10.2. `urlencode` cho query parameters

```python
from urllib.parse import urlencode

params = {
    "q": "sách & phim",
    "sort": "relevance",
}
query = urlencode(params)

print(query)
# q=s%C3%A1ch+%26+phim&sort=relevance
```

`urlencode` mặc định dùng `quote_plus` cho form encoding, nên space → `+`. Khi cần lặp key như tag filters:

```python
from urllib.parse import urlencode

pairs = [("tag", "red"), ("tag", "blue")]
print(urlencode(pairs))
# tag=red&tag=blue

params = {"tag": ["red", "blue"]}
print(urlencode(params, doseq=True))
# tag=red&tag=blue
```

Đừng truyền query string đã URL-encoded vào `urlencode` như một **value gốc**; nếu làm vậy có thể double-encode percent signs.

### 10.3. `quote_plus` khác `quote`

```python
from urllib.parse import quote, quote_plus

value = "a b+c"
print(quote(value, safe=""))
# a%20b%2Bc
print(quote_plus(value))
# a+b%2Bc
```

Chọn đúng hàm theo contract: URL path segment thường không dùng form-space `+`, còn query values theo HTML form encoding có thể dùng `quote_plus`.

### 10.4. `requests`: dùng tham số `params`

```python
import requests

# Chỉ dùng host/URL đã qua chính sách tin cậy.
response = requests.get(
    "https://api.example/search",
    params={"q": "sách & phim", "page": 2},
    timeout=5,
)
```

`requests` tự xây query string từ `params` thay vì ghép raw values. Nhưng nếu user được phép điều khiển **base URL**, `params` không chặn SSRF. Nếu app gửi requests đến đối tác, cần kiểm tra redirect, DNS/IP/host policy và quyền truy cập network.

### 10.5. `urljoin` không dùng để kiểm soát untrusted relative targets

```python
from urllib.parse import urljoin

base = "https://trusted.example/app/"
assert urljoin(base, "profile") == \
       "https://trusted.example/app/profile"

# Một user-controlled absolute URL có thể thay toàn bộ target.
print(urljoin(base, "https://other.example/path"))
# https://other.example/path
```

`urljoin` làm URL resolution, không phải allowlist origin. Nếu phần thứ hai chưa tin cậy, **đừng giả định kết quả vẫn thuộc base host**. Cần validate grammar của relative target, từ chối absolute/scheme-relative URL nếu policy không cho, và kiểm tra parsed origin của kết quả.


## 11. Java: `URLEncoder` là form encoder, không phải path encoder

`java.net.URLEncoder` sử dụng quy tắc `application/x-www-form-urlencoded`, không phải một bộ encode tổng quát cho mọi vị trí URL.

### 11.1. Query value với UTF-8

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String value = "sách & phim";
String encoded = URLEncoder.encode(
    value, StandardCharsets.UTF_8
);
// s%C3%A1ch+%26+phim
String url = "https://shop.example/search?q=" + encoded;
```

Space được biểu diễn thành `+` như form encoding. **Không encode cả full URL** bằng `URLEncoder` rồi mong scheme, host, path và query separators được bảo toàn.

### 11.2. Tại sao không dùng trực tiếp cho path segment?

```java
String encoded = URLEncoder.encode(
    "my report.pdf", StandardCharsets.UTF_8
);
// my+report.pdf
```

Trong path, dấu `+` thường là literal plus; server/router không bắt buộc decode `+` thành space như form query parser. Do đó đây là **representation sai ngữ cảnh** nếu bạn cần path segment chứa space.

Ưu tiên URI builder của framework có API encode riêng cho path segment. Không tự thay `+` bằng `%20` bằng một regex đơn giản và nghĩ đã xử lý mọi edge cases về percent escapes, dot segments hoặc encoded slashes.

### 11.3. Spring `UriComponentsBuilder`

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

String userId = "user-1001"; // Validated ID grammar.

URI uri = UriComponentsBuilder
    .fromUriString("https://api.example")
    .path("/users/{id}")
    .encode()
    .buildAndExpand(userId)
    .toUri();
```

`UriComponentsBuilder` hỗ trợ xây URL theo components, nhưng behavior với template expansion, reserved characters, `encode()`, `build()`, `buildAndExpand()` có thể khác theo version và cách gọi. **Test `/`, `?`, `#`, `%`, Unicode và `..` trên thư viện triển khai thật**; đừng đưa một value đã encoded vào builder rồi lại encode.

### 11.4. `java.net.URI` parse thành công không đồng nghĩa an toàn

Một `URI` object có thể cho biết `getScheme()`, `getHost()`, `getPath()` và `getRawQuery()`. Nhưng parse thành công **không chứng minh URL thuộc host được phép** hoặc không dẫn tới private IP, redirect, SSRF. Full destination URL cần chính sách riêng; URI builder là công cụ serialization chứ không phải access-control layer.

## 12. Go: `url.QueryEscape` và `url.PathEscape`

Go standard library `net/url` phân biệt query và path encoding.

### 12.1. `url.Values.Encode` cho query parameters

```go
package main

import (
    "fmt"
    "net/url"
)

func main() {
    q := url.Values{}
    q.Set("search", "sách & phim")
    q.Set("page", "2")

    fmt.Println(q.Encode())
    // page=2&search=s%C3%A1ch+%26+phim
}
```

`Values.Encode` serialize query keys/values theo quy tắc của Go. Nếu URL được ký, thứ tự keys/cách encode phải phù hợp protocol chữ ký; không tự đổi query string đã ký mà không verify canonicalization.

### 12.2. Query và path khác nhau

```go
package main

import (
    "fmt"
    "net/url"
)

func main() {
    fmt.Println(url.QueryEscape("a b+c"))
    // a+b%2Bc

    fmt.Println(url.PathEscape("a b/c"))
    // a%20b%2Fc
}
```

`PathEscape` encode một segment khác `QueryEscape`. Nhưng server/proxy có thể xử lý encoded slash khác nhau, và `..` vẫn cần validation. API encode không thay authorization hoặc chống SSRF.

## 13. HTML attribute chứa URL: hai ngữ cảnh cần bảo vệ

### 13.1. Query URL được nhúng trong `href`

Một link:

```html
<a href="/search?q=...">Tìm kiếm</a>
```

có hai lớp cú pháp:

1. `q` là một URL query value, cần URL component serialization.
2. URL được đặt trong **HTML attribute**, cần HTML attribute encoding hoặc DOM/template API có thể render attribute an toàn.

Không ghép raw user text vào HTML source và nghĩ `encodeURIComponent` là đủ cho cả HTML, đặc biệt khi người dùng được chọn **full URL**.

### 13.2. Ưu tiên DOM-safe APIs

```js
const link = document.createElement("a");

const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userText);

link.href = url.toString();
link.textContent = "Tìm kiếm";
container.append(link);
```

Ở đây base origin/path được app chọn; `URLSearchParams` giữ query value là data, còn `textContent` đặt label dạng text. **Gán property `href` không tự loại bỏ scheme `javascript:` nếu input là một full URL do user gửi**; ví dụ trên an toàn hơn vì full destination không nằm trong quyền lựa chọn của user.

### 13.3. Template autoescaping và URI builders

```jinja2
<a href="{{ search_url }}">Tìm kiếm</a>
```

`search_url` phải được server tạo bằng URL builder/query serializer; template autoescape chịu trách nhiệm **HTML attribute context**. Không đánh dấu raw user URL là `safe` chỉ để bỏ HTML escaping.

Một URL được HTML-escaped đúng vẫn có thể có scheme hoặc host nguy hiểm. **Output encoding của attribute và URL destination validation là hai lớp độc lập**.

### 13.4. URL trong JavaScript hoặc CSS là ngữ cảnh khác

```html
<script>
  const url = "USER_INPUT";
</script>
```

Đưa text vào JavaScript source cần **JavaScript string/JSON serialization** và phòng ngừa HTML script embedding context, không chỉ URL encoding. Đặt URL trong CSS `url(...)` lại có grammar/quoting và scheme policy riêng.

Ưu tiên tránh inline JavaScript, dùng dữ liệu qua DOM APIs hoặc JSON response. Khi cần nhúng JSON vào `<script>`, cần HTML-safe serialization; không coi `JSON.stringify` một mình là bảo đảm mọi HTML embedding context.

### 13.5. Chặn scheme độc hại và URL không thuộc chính sách

Trong `href`, `src`, iframe hoặc resource-loading contexts, full URL được user gửi có thể dùng `javascript:`, `data:`, `file:` hoặc các schemes khác. Nếu nghiệp vụ chỉ cho external HTTPS links, hãy parse và allowlist `https:`, kiểm tra host/port nếu cần. Với resource loads còn có CSP, sandbox và nguồn tin cậy riêng.

## 14. URL do user chọn: validate destination, không encode cả URL

Hai bài toán:

| Nhu cầu | Input | Biện pháp |
|---|---|---|
| Tìm kiếm tại domain của ứng dụng | Raw `q` | Trusted base + `URLSearchParams` |
| Profile resource path | `userId` | Validate ID grammar + path segment encoding |
| Redirect tới partner | Full URL | Parse + allowlist scheme/host/port |
| Server tải URL từ user | Full URL | SSRF controls trên DNS/IP/redirect/egress |
| File download | File ID | Authorization + server-managed storage key |
| HTML links | URL/text | Scheme validation + HTML attribute encoding |

### 14.1. Không dùng `encodeURIComponent(fullURL)` để validate host

```js
const candidate = "https://other.example/path";
const encoded = encodeURIComponent(candidate);
// Đây là một URL component, không phải validated destination.
```

Thay bằng URL parser và chính sách đích:

```js
function approvedRedirect(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const u = new URL(raw);
  if (u.protocol !== "https:" ||
      u.username || u.password || u.port !== "") {
    throw new Error("UNAPPROVED_DESTINATION");
  }

  const allowed = new Set([
    "partner.example",
    "checkout.partner.example"
  ]);

  if (!allowed.has(u.hostname.toLowerCase())) {
    throw new Error("UNAPPROVED_DESTINATION");
  }
  return u.toString();
}
```

**Phạm vi:** mẫu này dùng cho **redirect destination allowlist**; không đủ để bảo vệ **server-side fetch**. SSRF cần kiểm tra DNS/IP/redirect và network egress riêng. Với WHATWG URL, default port có thể được normalized; test policy cụ thể khi triển khai.

### 14.2. Scheme-relative URLs

```text
//other.example/path
```

Một URL bắt đầu bằng `//` có thể đổi host dù không có `https:` trong chuỗi. Nếu redirect chỉ cho **relative path nội bộ**, từ chối scheme-relative và absolute targets; sau resolution hãy kiểm tra parsed origin vẫn được phép.

### 14.3. Dấu `@` và userinfo

```text
https://trusted.example@other.example/path
```

Trong URL này, `trusted.example` có thể là userinfo còn host thực là `other.example`. Kiểm tra `startsWith("https://trusted.example")` trên raw string có thể bị đánh lừa. **So sánh parsed hostname/origin**, không raw URL prefix.

### 14.4. IDNA, Unicode domains và trailing dots

Hostname có thể được chuẩn hóa qua IDNA/punycode, chữ hoa/thường, trailing dots hoặc các URL parser rules. Dùng parser chuẩn và allowlist **exact normalized hosts** hoặc subdomain match với ranh giới dấu chấm đúng, không dùng `endsWith("partner.example")` không kèm boundary (có thể nhận `notpartner.example`).

### 14.5. Open redirect cần đánh giá theo nghiệp vụ

Một ứng dụng có thể chủ đích redirect đến một external partner. Rủi ro là **caller được chọn destination ngoài chính sách** hoặc sử dụng redirect link của domain tin cậy để đưa người nhận tới website không đáng tin. Nếu chỉ cần redirect nội bộ, ưu tiên **route names/tokens do server định nghĩa** thay vì cho client tự cung cấp full URL.


## 15. SSRF: URL encoder không giới hạn network destination

**SSRF** xảy ra khi server bị điều khiển để gửi HTTP/network requests tới đích nằm ngoài phạm vi được phép. Một URL có query values được encode đúng vẫn có thể trỏ tới loopback, private IP, metadata service hoặc một hệ thống nội bộ.

```text
User input URL
  -> parse
  -> validate scheme/host
  -> DNS resolve
  -> connect IP
  -> optional redirect(s)
  -> fetch response
```

### 15.1. Các lớp bảo vệ khi backend fetch URL

- **Ưu tiên thiết kế:** nhận provider ID/resource ID, server tự chọn trusted base URL.
- **Scheme/host/port:** allowlist theo nhu cầu; thường chỉ HTTP(S) và hosts cụ thể.
- **DNS và IP:** kiểm tra resolved addresses thuộc dải được phép; chặn loopback/private/link-local/metadata và các vùng không phù hợp.
- **Rebinding:** không để HTTP client resolve lại tới IP khác sau preflight mà không có cùng policy gần connection.
- **Redirects:** tắt auto-follow hoặc **kiểm tra lại mỗi redirect target** cùng DNS/IP policy.
- **Network egress:** áp outbound proxy/firewall/service-level network isolation, không chỉ application checks.
- **Quotas:** timeout, maximum redirects, response bytes, concurrency và rate.
- **Credentials:** không tự forward Authorization/Cookie headers sang redirected external hosts.

Không dùng URL encoder, regex raw string hoặc `startsWith("https://")` để tuyên bố chống SSRF.

### 15.2. Ví dụ tưởng an toàn nhưng sai ranh giới

```js
// KHÔNG NÊN: user chọn toàn bộ host/đích.
const url = new URL(req.body.targetUrl);
url.searchParams.set("size", "small");
const response = await fetch(url);
```

`searchParams` encode `size` đúng nhưng không xác minh destination. Một endpoint cho phép resize ảnh nên nhận **image ID** rồi tự dựng trusted provider URL, hoặc dùng SSRF-safe fetch architecture nếu phải chấp nhận URL tùy ý.

### 15.3. Signed URLs không bảo đảm SSRF-safe

Một URL có chữ ký hợp lệ theo provider không tự chứng minh host/IP được phép cho server fetch. URL signing, authorization, network destination và resource quotas là các ranh giới khác nhau.

## 16. Canonicalization, double encoding và nhiều tầng decode

```mermaid
flowchart LR
    A["Client URL"] --> B["Proxy/CDN"]
    B --> C["HTTP router"]
    C --> D["App validation"]
    D --> E["Filesystem/HTTP client"]
    E --> F["Destination"]
```

### 16.1. Double encoding

```text
Raw text:                    ../private
Encoded slash:              ..%2Fprivate
Encoded twice:              ..%252Fprivate
One decode of double:       ..%2Fprivate
Second decode:              ../private
```

Nếu bộ kiểm tra nhìn representation ở tầng C nhưng sink thực tế còn decode thêm ở tầng E, dữ liệu có thể trở thành **path structure** sau khi validation đã hoàn thành.

**Giải pháp không phải encode lặp thêm nhiều lần.** Định nghĩa rõ tầng nào decode, kiểm tra chính giá trị sẽ được sử dụng, và tránh chuyền chuỗi không rõ “raw hay encoded” qua nhiều parsers.

### 16.2. Canonicalization và authorization khác nhau

URL parser có thể normalize hostname, default port, dot segments, percent escapes và Unicode. Điều đó hỗ trợ so sánh nhưng không làm URL được phép theo nghiệp vụ. Kiểm tra **resource ID, origin, host, quyền và destination IP** sau bước normalization thích hợp.

### 16.3. Percent-escape case, dấu cộng và chữ ký

`%2f` và `%2F` decode cùng byte nhưng **khác raw string**; `+` và `%20` có thể cùng biểu diễn space trong form parser nhưng khác bytes. Nếu xây signed URL/HMAC scheme, phải dùng cùng canonicalization rules cho:

1. Percent encoding và capitalization.
2. Query ordering và duplicate keys.
3. Space/plus behavior.
4. Unicode text normalization.
5. Resource ID, expiry, permissions và issuer.
6. Không tái serialize signed URL bằng một serializer khác sau khi ký.

Nên dùng provider signing library nếu API đã định nghĩa algorithm; tự ghép raw query string có thể làm chữ ký/authorization không nhất quán.

### 16.4. Query parameter pollution

```text
/action?role=user&role=admin
```

Một tầng lấy giá trị đầu, tầng khác lấy giá trị cuối sẽ hiểu request khác nhau. URL encoding chỉ làm value không vô tình tạo thêm parameter; nếu client **đã có quyền đưa cả raw query** hoặc xây nhiều values, vẫn cần duplicate-key policy và kiểm tra quyền dựa trên **chính parsed representation** dùng để execute.

### 16.5. Header/redirect sink không được xử lý như query sink

```js
// KHÔNG NÊN: user tự chọn redirect đích đầy đủ.
res.redirect(req.query.next);
```

Phải có route ID hoặc allowed destinations, dùng response header API của framework, không tự ghép raw CR/LF vào Location header. URL encoding **không thay HTTP header safety hoặc open redirect validation**.

## 17. Phân biệt URL encoding với các injection defenses khác

| Sink | Điều dữ liệu có thể bị diễn giải thành | Bảo vệ đúng |
|---|---|---|
| URL query value | `&`/`=` thành parameter syntax | Query serializer (`URLSearchParams`, `urlencode`) |
| URL path | Slash/dot segments, route structure | Segment grammar + encoder + server routing policy |
| HTML attribute | Quotes/markup/scriptable URL | Attribute escaping/DOM + scheme policy |
| JavaScript source | String/code syntax | JS/JSON serialization phù hợp + tránh inline code |
| SQL/NoSQL | Query structure/operators | Parameter binding/allowlist structures |
| OS command | Shell/argument syntax | Fixed executable, separate argv, option allowlist |
| LDAP/XPath | Filter/expression syntax | Context-safe binding/encoding |
| Template | Template source/expression | Template source fixed, named data binding |
| File path | Filesystem target | Opaque ID, containment, symlink/TOCTOU policy |
| Server HTTP fetch | Network destination | SSRF-safe scheme/host/IP/redirect/egress |
| CSV/Log | Spreadsheet formula/log control chars | CSV quoting + formula policy/structured logging |
| AI tool URL | Untrusted instruction/tool destination | Allowed tools/targets + authorization |

### 17.1. URL-encoded text không phải SQL-safe

```js
// KHÔNG AN TOÀN dù đã encode URI component.
const q = encodeURIComponent(userSearch);
db.query("SELECT * FROM items WHERE name = '" + q + "'");
```

Đây vẫn là SQL string concatenation. Dùng prepared statements và tenant scoping.

### 17.2. URL encoding không chống command injection

```js
// KHÔNG NÊN:
exec("curl " + encodeURIComponent(userUrl));
```

Ngoài sai representation của URL, code vẫn tạo một command string. Dùng HTTP client, SSRF policy, hoặc fixed executable/argv tách biệt nếu bắt buộc phải gọi process.

### 17.3. URL trong HTML là nested context

Quy trình tạo link an toàn: dữ liệu → URL query serializer → URL → **HTML attribute encoder/DOM property**. Nếu full URL đến từ user, cần scheme/host allowlist trước. Một URL được HTML-escaped vẫn có thể là destination không được phép.

### 17.4. URL xuất ra CSV/log/JSON có thêm bước riêng

Khi ghi CSV để mở trong spreadsheet, vẫn cần CSV quoting và formula policy. Khi log, dùng structured fields, redaction query secrets và chống forged log lines. Khi đưa vào JSON response, dùng JSON serializer, không tự concatenate percent-encoded strings.

## 18. Luồng triển khai: output encoding ở đúng ranh giới

### 18.1. Link tìm kiếm

```mermaid
flowchart TD
    A["User text"] --> B["Input type/length validation"]
    B --> C["URLSearchParams.set(q, text)"]
    C --> D["App-owned /search path"]
    D --> E["DOM-safe href/HTML attribute"]
    E --> F["Browser HTTP request"]
    F --> G["Server query parse once"]
    G --> H["Schema/authz/bound SQL"]
```

Data gốc không bị lưu trong database dưới dạng “URL-safe string”. Khi output sang URL, serializer chọn chính xác component. Khi server nhận query, vẫn cần schema/authorization và SQL binding.

### 18.2. Partner redirect

```text
Validated partner ID
  -> server-owned partner base URL
  -> add query values with URL builder
  -> verify action scope/expiry
  -> redirect through framework header API
  -> log metadata without secret-bearing URL
```

### 18.3. Server-side fetch

```text
Validated resource ID
  -> trusted provider URL template
  -> component encoder
  -> HTTP client with SSRF-safe DNS/IP/redirect/egress controls
  -> timeout/response byte/content-type quotas
  -> validate parsed response and authorization
```

**URL encoder là một bước nhỏ trong pipeline phòng vệ, không phải “bộ lọc đầu vào” thay tất cả các bước khác.**


## 19. Ma trận kiểm thử URL encoder theo thành phần

Bộ kiểm thử phải phân biệt **query value serialization**, **path segment encoding**, **full URL parsing**, **HTML embedding**, **destination validation** và **behavior của tầng HTTP thật**.

| Nhóm | Input/tình huống | Kỳ vọng |
|---|---|---|
| Query text bình thường | `hello world` | Giá trị giữ nguyên sau round-trip; space theo serializer policy. |
| Ampersand | `a&b` | Không tạo query parameter mới. |
| Equals | `a=b` | Không tự đổi name/value boundary. |
| Question mark | `a?b` | Không tạo query mới ngoài vị trí được chọn. |
| Hash | `a#b` | Không tự trở thành fragment. |
| Percent | `100%` | `%` được biểu diễn hợp lệ, không là malformed escape. |
| Plus | `a+b` | Dấu `+` literal được round-trip, không bị thành space. |
| Slash trong query | `a/b` | Không đổi route path. |
| Slash trong path ID | `a/b` | Theo grammar, thường reject hoặc encode một segment; verify routing. |
| Dot segment | `..` | Không dùng encoding thay traversal validation. |
| Unicode Việt | `cà phê & trà` | Encode UTF-8 và round-trip đúng text. |
| Emoji | `😀` | UTF-8 percent escapes/round-trip đúng. |
| Combining marks | Unicode precomposed vs decomposed | Policy normalization rõ nếu so sánh/chữ ký quan trọng. |
| Lone surrogate JS | Malformed Unicode string | Encoder behavior/error được kiểm thử. |
| Empty value | `q=` | Phân biệt empty vs missing theo contract. |
| Null/undefined | JS API input không phải string | Không tự serialize literal ngoài policy. |
| Duplicate keys | `tag=red&tag=blue` | Được phép nếu schema cho; không nhầm với sensitive keys. |
| Sensitive duplicate | `redirect_uri` xuất hiện hai lần | Reject hoặc xử lý theo quy tắc duy nhất. |
| Query already encoded | `a%26b` là raw string | Tránh double encoding tùy contract. |
| Two decode layers | `..%252Fprivate` | Không bypass path check qua second decode. |
| Malformed percent | `%ZZ` hoặc `%` | Parser error/representation rõ, không fallback mơ hồ. |
| Encoded slash | `a%2Fb` | Integration test gateway/router; không nhầm segment count. |
| Absolute URL as relative | `https://other.example` | Không override trusted base. |
| Scheme-relative URL | `//other.example` | Bị chặn khi redirect chỉ cho internal route. |
| Userinfo host confusion | `https://good.example@bad.example` | Validate parsed host, không raw prefix. |
| JavaScript scheme | `javascript:...` | Không cho vào link destination nếu policy chỉ HTTPS. |
| Data/file scheme | `data:...`, `file:...` | Bị từ chối khi không thuộc business policy. |
| Unicode/IDNA domain | Unicode hostname | Normalize/allowlist theo URL parser chuẩn. |
| Port | `https://partner.example:8443` | Theo allowed port policy. |
| Redirect chain | Partner URL redirect sang internal host | SSRF/network/redirect policy chặn. |
| DNS rebinding | Host đổi IP giữa check/connect | Egress enforcement gần connection. |
| HTML attribute | User text/URL có quotes và markup | DOM/attribute encoding, không innerHTML. |
| JavaScript embedding | URL trong inline script | JS/HTML-safe serialization hoặc tránh inline script. |
| Signed URL | Query re-serialization | Đúng canonicalization/expiry; không phá signature. |
| CSV export of URL | URL có formula-like prefix | CSV/spreadsheet policy riêng. |
| Backend query parsing | `+`, `%20`, duplicates | Cùng semantics giữa validator và handler. |
| Authorization | File ID hợp lệ nhưng tenant khác | Từ chối quyền dù URL encode đúng. |
| SQL sink | URL query value chứa SQL-like text | Parameterized query, không concat. |
| Header destination | Redirect target có control chars | Header API và destination allowlist. |

### 19.1. Test round-trip quan trọng hơn nhìn “đẹp”

Một test encoder nên xác minh cả hai chiều:

```text
raw component value
  -> serialize component
  -> parse/decode bằng bộ nhận tương ứng
  -> giá trị semantic ban đầu
```

Không nhất thiết so raw URL strings bằng equality vì `%20` và `+` hoặc thứ tự query keys có thể khác nhưng parser cho ra cùng một giá trị. **Tuy nhiên**, nếu hệ thống ký raw bytes, raw byte equality/canonicalization lại là điều kiện bắt buộc. Test phải phản ánh **hợp đồng thực**.

### 19.2. Test query không tạo key ngoài ý muốn

```js
import assert from "node:assert/strict";

const userInput = "notebook&sort=price";
const u = new URL("https://shop.example/search");

u.searchParams.set("q", userInput);

assert.equal(u.searchParams.get("q"), userInput);
assert.equal(u.searchParams.has("sort"), false);
assert.equal(u.searchParams.size, 1);
```

Mẫu này xác minh dữ liệu chỉ nằm trong một `q` value sau khi serialize/parse. Nó **không** xác minh server hiểu HTTP query giống JavaScript; cần integration test backend.

### 19.3. Test dấu `+` và space

```js
import assert from "node:assert/strict";

const input = "a b+c";
const params = new URLSearchParams();
params.set("q", input);

assert.equal(params.toString(), "q=a+b%2Bc");

const parsed = new URLSearchParams(params.toString());
assert.equal(parsed.get("q"), input);

assert.equal(encodeURIComponent(input), "a%20b%2Bc");
```

Test này nêu rõ hai API tạo representations khác nhau nhưng có thể round-trip cùng text.

### 19.4. Test dấu percent và double encoding

```js
import assert from "node:assert/strict";

const text = "100% free";
const params = new URLSearchParams({ q: text });

assert.equal(params.get("q"), text);
assert.equal(params.toString(), "q=100%25+free");

const alreadyEncoded = "a%26b";
const twice = new URLSearchParams({ q: alreadyEncoded });

assert.equal(twice.toString(), "q=a%2526b");
assert.equal(twice.get("q"), alreadyEncoded);
```

**Không tự gọi `decodeURIComponent(twice.get("q"))` lần thứ hai** khi contract định nghĩa giá trị gốc đúng là `a%26b`. Nếu thêm decode, nó biến text literal thành `a&b`.

### 19.5. Test path ID validation không chỉ encoding

```js
import assert from "node:assert/strict";

const SAFE_ID = /^[A-Za-z0-9_-]{1,64}$/;

function requireResourceId(raw) {
  if (typeof raw !== "string" || !SAFE_ID.test(raw)) {
    throw new Error("INVALID_RESOURCE_ID");
  }
  return raw;
}

assert.equal(requireResourceId("u_1001"), "u_1001");
assert.throws(() => requireResourceId("../private"));
assert.throws(() => requireResourceId("u/1001"));
assert.throws(() => requireResourceId("u%2F1001"));
```

Ở đây schema deliberately từ chối dấu `%` và slash, giúp không phụ thuộc việc server/router có decode encoded slash thêm lần nữa. Đây là một **giới hạn business ID**, không phải quy tắc rằng mọi URL path đều phải cấm percent.

### 19.6. Test Python query builder

```python
from urllib.parse import urlencode, parse_qs, quote

data = {"q": "sách & phim", "page": "2"}
encoded = urlencode(data)

assert parse_qs(encoded, strict_parsing=True) == {
    "q": ["sách & phim"],
    "page": ["2"],
}

assert quote("a/b", safe="") == "a%2Fb"
assert quote("a/b") == "a/b"
```

`parse_qs` trả **list values** theo parameter; application cần quyết định duplicates/empty values theo contract trước khi business authorization. Một parser khác có thể có behaviors khác khi gặp malformed escapes hoặc empty values.

### 19.7. Integration test qua gateway

Cần test trên stack thật:

1. Browser/HTTP client encode một query value chứa `&`, `#`, `+`, `%` và Unicode.
2. Gateway nhận request, không rewrite unsafe path/query.
3. Router parse đúng **một** parameter key/value như schema định nghĩa.
4. Controller không decode thêm lần hai.
5. Database sử dụng bound parameters và tenant scope.
6. Response link được render vào HTML/DOM context an toàn.

Với encoded slash và dot segments, cần kiểm tra **đường đi của URL qua reverse proxy và framework**, không chỉ một hàm JS đơn lẻ.

## 20. Case study: link tìm kiếm bị query parameter injection

Ứng dụng tạo link:

```js
// Ban đầu:
const href = "/products?q=" + searchText;
```

Người dùng nhập:

```text
headphones&sort=price-desc
```

Frontend tạo:

```text
/products?q=headphones&sort=price-desc
```

Mặc dù mục đích chỉ là tìm kiếm chuỗi có dấu `&`, backend nhận thêm `sort`. Nếu `sort` điều khiển SQL `ORDER BY` mà không có allowlist, tình huống còn có thể kết hợp với **dynamic SQL structure injection**.

### 20.1. Sửa tầng URL serialization

```js
const link = document.createElement("a");

const url = new URL("/products", window.location.origin);
url.searchParams.set("q", searchText);

link.href = url.toString();
link.textContent = "Xem sản phẩm";
container.append(link);
```

Bây giờ dấu `&` trong `searchText` thành dữ liệu của `q`. Không có `sort` ngoài ý định.

### 20.2. Sửa tầng backend

```ts
// Pseudocode: request params được parse bởi framework.
const q = requireBoundedSearchText(req.query.q);

const sort = parseSortEnum(req.query.sort ?? "relevance");
const items = await repository.search({
  tenantId: context.identity.tenantId,
  query: q,
  sort,
  pageSize: 20,
});
```

`parseSortEnum` phải dùng allowlist fixed identifiers, không dùng client value làm SQL syntax. `repository.search` cần parameterization, quyền, pagination và rate limits. **URL encoding chỉ sửa tầng đưa giá trị vào query**, không tự sửa việc sử dụng `sort` ở database.

### 20.3. Nếu link được xuất vào HTML email

Link được tạo bằng URL builder, sau đó đặt vào HTML attribute bằng template autoescape. Không nối raw URL/text vào HTML source. Với email clients, cần kiểm tra output encoding và scheme; không gửi raw HTML user text chỉ vì URL đã encode.

### 20.4. Nếu hệ thống tạo signed search links

Signature/canonicalization nên được áp **sau khi URL được serialize đúng** theo protocol. Không thêm/sort parameters sau ký nếu signature gắn vào raw query. Backend xác minh signature với cùng algorithm, kiểm tra expiry/scope và authorization; không dùng chữ ký như lý do bỏ pagination/DB quotas.

## 21. Case study: redirect tham số `next`

Một login endpoint nhận:

```http
GET /login?next=/account
```

Sau login, app redirect đến `next`. Một phương án không an toàn:

```js
// KHÔNG NÊN:
res.redirect(req.query.next);
```

User có thể thay `next` thành external URL hoặc một network-path reference. **URL encoding query `next` đúng cú pháp không chặn open redirect**, vì sau decode backend vẫn nhận được một full URL do user chọn.

### 21.1. Thiết kế ưu tiên

Nếu chỉ có một số đích hợp lệ, dùng tên route do app quản lý:

```js
const routes = new Map([
  ["home", "/"],
  ["account", "/account"],
  ["orders", "/orders"],
]);

const key = typeof req.query.next === "string"
  ? req.query.next
  : "home";

const target = routes.get(key);
if (!target) {
  throw new Error("UNAPPROVED_ROUTE");
}

res.redirect(target);
```

Đây là registry static; caller chỉ chọn một **key hợp lệ**, không chọn arbitrary URL destination. Nếu ứng dụng yêu cầu deep links, cần strict relative target grammar, parsing/normalization và same-origin checking theo browser/router behavior.

### 21.2. Full URL redirects có thể cần HTTPS/host allowlist

Nếu business cho phép chuyển sang partner, dùng parsed scheme/host allowlist như mục 14, kiểm tra target sau URL normalization và scope theo actor. Đừng dùng raw prefix `https://trusted.example` làm điều kiện vì userinfo và hostname confusion.

### 21.3. Redirect không phải request signing

Một URL có `next` đã URL-encoded không có nghĩa nó được ký hoặc đã qua kiểm tra quyền. Nếu redirect sau login ảnh hưởng access tokens/authorization code/OAuth callback, cần **protocol-specific exact redirect URI matching, state/nonce/PKCE** và security controls tương ứng, không đơn giản dùng generic allowlist theo domain.


## 22. Bài tập tự đánh giá có đáp án

### Bài A — `encodeURI` có bảo vệ query value?

```js
const value = "áo&discount=100";
const url = "/search?q=" + encodeURI(value);
```

**Đáp án:** Không. `encodeURI` giữ `&` trong các trường hợp này, cho phép tạo key `discount` ngoài ý định. Dùng `URLSearchParams.set("q", value)` hoặc component encoder cho đúng query value.

### Bài B — Encode toàn URL

```js
const full = "https://shop.example/search?q=hi";
const encoded = encodeURIComponent(full);
```

**Đáp án:** Sai ngữ cảnh. Dấu `:`, `/`, `?` và `=` vốn thuộc URL structure lại biến thành dữ liệu. Dùng `URL`/`URLSearchParams` và serialize từng thành phần.

### Bài C — Dấu cộng và space

Cho `text = "red+blue shirt"`. **`URLSearchParams` sẽ biểu diễn như thế nào?**

**Đáp án:** `red%2Bblue+shirt` trong query value: literal plus thành `%2B`, space thành `+` theo form-urlencoded rules.

### Bài D — Slash và dot segment

```js
const value = "team/42";
const encoded = encodeURIComponent(value);
// team%2F42
```

**Hỏi:** backend có chắc vẫn chỉ thấy một path segment không?

**Đáp án:** Không. Proxy/router có thể decode `%2F` thành slash trước routing. Nếu ID không cần slash, validate grammar để từ chối; nếu cần, phải thiết kế route/protocol đúng và test full path.

**Hỏi tiếp:** `encodeURIComponent("..")` có chống traversal không?

**Đáp án:** Không; kết quả vẫn là `..`. Cần path/ID validation và authorization.

### Bài E — Double encoding

```js
const q = encodeURIComponent("a&b");
const params = new URLSearchParams({ q });
```

**Đáp án:** `q=a%2526b` (percent đã encode một lần bị encode lần nữa). Truyền raw value cho serializer và định nghĩa contract nhất quán.

### Bài F — Open redirect

```http
GET /login?next=https%3A%2F%2Fother.example%2F
```

**Đáp án:** URL-encode không ngăn redirect. Backend sẽ decode `next` thành external URL; dùng approved route ID hoặc parsed destination allowlist. Nếu là OAuth callback, cần exact redirect URI/state/nonce/PKCE và chính sách protocol.

### Bài G — Host confusion

```text
https://trusted.example@other.example/path
```

**Đáp án:** Host thực là `other.example`; `trusted.example` có thể là userinfo. Check raw prefix không đủ. Parse rồi đối chiếu hostname/origin trong allowlist.

### Bài H — URL trong HTML attribute

```html
<a href="USER_INPUT">Mở</a>
```

**Đáp án:** Cần HTML attribute escaping hoặc DOM API và scheme validation nếu USER_INPUT là full URL. URL encoding không tự chống `javascript:` hoặc HTML context injection.

### Bài I — Signed URL và space

Một signed URL có `q=a%20b` bị serializer khác đổi thành `q=a+b`. **Có chắc signature không đổi?**

**Đáp án:** Không. Hai raw strings có thể khác bytes dù form parser trả cùng value. Dùng canonicalization protocol của issuer, không mutate sau signing.

### Bài J — Python `urljoin`

```python
from urllib.parse import urljoin
url = urljoin("https://trusted.example/app/", user_supplied)
```

**Đáp án:** Nếu input là absolute hoặc scheme-relative URL, nó có thể override host. Phải kiểm tra grammar relative path và parsed origin, không coi `urljoin` là một origin allowlist.

### Bài K — URL-encoded value và SQL

Input được percent-encoded rồi backend dùng string concatenation để dựng SQL.

**Đáp án:** Vẫn có thể thành SQL injection ở tầng sau khi decode, và kể cả trước khi decode, concatenation không phải parameterization. Dùng bound SQL parameters và permission checks.

### Bài L — SSRF

Một server nhận full `targetUrl` từ user, dùng `new URL(targetUrl)` và thêm query bằng `URLSearchParams` trước `fetch`.

**Đáp án:** Chỉ serialization được cải thiện. Phải giới hạn scheme/host/port, DNS/IP/redirect/egress và resource budgets, hoặc đổi thiết kế sang trusted provider URL + validated resource ID.

### Bài M — Fragment

```js
const bad = "/search?q=" + "doc#part2";
```

**Đáp án:** Browser có thể hiểu `#part2` là fragment, không gửi phần này trong HTTP request. Query serializer phải encode `#` thành `%23` nếu là data của `q`.

## 23. Checklist code review: URL encoder

### Component và encoding

- [ ] Đã xác định vị trí dữ liệu: query name/value, path segment, fragment hay full URL.
- [ ] Dùng `URLSearchParams`/`urlencode` hoặc builder tương đương cho query, không ghép raw values.
- [ ] Không dùng `encodeURI` để cô lập untrusted query parameter values.
- [ ] Không dùng `encodeURIComponent` trên toàn URL.
- [ ] Không đưa already-encoded values vào serializer để tránh double encoding.
- [ ] Phân biệt `+`, `%20`, `%2B` theo form/query semantics.
- [ ] Với Python, phân biệt `quote(safe="")` và `quote_plus`; với Java `URLEncoder` là form encoding, không phải path; với Go `QueryEscape` khác `PathEscape`.
- [ ] Unicode/UTF-8, dấu `&`, `=`, `?`, `#`, `/`, `%`, quotes và non-ASCII đã có test round-trip.
- [ ] Query duplicates/empty/missing values có hợp đồng rõ; sensitive keys không nhận giá trị mâu thuẫn.
- [ ] Giá trị nghiệp vụ được lưu dạng data gốc, encode theo sink khi sử dụng.

### Routing, canonicalization và quyền

- [ ] Path identifiers có grammar/size allowlist, không chỉ URL-encode rồi tin là an toàn.
- [ ] Đã xử lý `.`, `..`, absolute/relative paths, encoded slashes, double decoding và percent normalization.
- [ ] Proxy/router/backend có cùng policy decoding; integration tests qua đường HTTP thật.
- [ ] Không tự decode thêm lần nữa dữ liệu mà framework đã decode.
- [ ] Security check và business action dùng cùng parsed/validated representation.
- [ ] URL path không tự trở thành arbitrary filesystem path; file access dựa ID, confinement và quyền.
- [ ] Tenant/object/action authorization độc lập với URL encoding.
- [ ] Signed URLs dùng canonicalization đúng issuer/protocol, không bị mutate sau signing.

### Full URL, redirect, SSRF

- [ ] URL user-controlled được parse và áp scheme/host/port/userinfo policy trước khi dùng.
- [ ] Không kiểm tra host bằng raw string prefix/suffix thiếu boundary.
- [ ] Open redirect có route registry/allowlist; không cho raw `next` chọn đích bất kỳ.
- [ ] Scheme-relative URLs và userinfo host confusion được test.
- [ ] Hostname IDNA, Unicode, trailing dot và normalization được xử lý bằng parser chuẩn.
- [ ] Server-side fetch có DNS/IP, redirect, rebinding, network egress policy gần connection.
- [ ] Không forward credential headers/cookies tới hosts ngoài phạm vi.
- [ ] Có timeout, redirect count, response byte và concurrency quotas.
- [ ] Signed URL không được coi là bằng chứng user có mọi quyền trên tài nguyên.

### Nested sinks và kiểm thử

- [ ] URL trong HTML `href`/`src` sử dụng DOM API hoặc attribute autoescape và scheme policy.
- [ ] URL trong JavaScript/CSS/JSON có serializer theo context riêng, không dùng URL encoding thay thế.
- [ ] Không dùng percent encoding làm SQL/NoSQL/LDAP/XPath/shell/template sanitizer.
- [ ] URL xuất CSV/log có spreadsheet/structured logging policy và redaction query secrets.
- [ ] Unit tests đo query serialization, round-trip, double encoding và unexpected key creation.
- [ ] Integration tests đo router/path, signed URL, redirect, proxy normalization và authorization.
- [ ] Test SSRF network policy trong môi trường staging/harness được cấp phép.
- [ ] Sau nâng version framework/URL parser/HTTP client, test lại encoding/canonicalization.
- [ ] Không tài liệu hóa một URL-encoded string là “đã sanitize mọi injection”.

## 24. Hướng dẫn lựa chọn encoder trong 5 bước

1. **Xác định quyền lựa chọn cấu trúc.** Scheme, host, route/query keys do ứng dụng quyết định hay user được chọn cả URL?
2. **Xác định component.** Query parameter, một path segment, fragment hay full destination?
3. **Validate nghiệp vụ.** Kiểu, độ dài, ID, enum, separators, duplicated keys; nếu là full URL thì scheme/host/port/network policy.
4. **Serialize một lần.** Truyền raw value vào serializer theo component. Không ghép raw strings và không double encoding.
5. **Bảo vệ các sink tiếp theo.** HTML/DOM escaping, browser URL scheme policy, server-side authz/parameterization, SSRF controls, signatures và end-to-end tests.

```mermaid
flowchart TD
    A["Untrusted input"] --> B{"Output location?"}
    B -->|"Query value"| C["URLSearchParams/urlencode"]
    B -->|"Path segment"| D["Validate ID + segment encoder"]
    B -->|"Full destination"| E["Parse + destination policy"]
    C --> F["Build structured URL"]
    D --> F
    E --> F
    F --> G["DOM/HTML/HTTP context"]
    G --> H["Server parsing + authorization + sink defense"]
```

## Ghi nhớ

**URL encoder giúp dữ liệu chưa tin cậy nằm đúng trong một thành phần URL.** Percent-encoding dùng biểu diễn `%HH` trên bytes; dấu `&` trong query value hoặc slash trong một path segment có thể được encode để không bị hiểu là dấu cấu trúc **tại bước serialization đó**. Tuy nhiên query/form, path, fragment và full URL có những quy tắc khác nhau — `encodeURI`, `encodeURIComponent`, `URLSearchParams`, `quote`, `URLEncoder` và `PathEscape` không phải các công cụ thay thế tự do cho nhau.

**Ưu tiên URL builders với trusted base**, truyền raw values, kiểm thử round-trip, và tránh double encoding/decoding. Một path segment đã URL-encoded **chưa** tự an toàn trước dot segments, encoded slash, symlink/path traversal hoặc authorization bypass. Một full URL đã encode **chưa** được phép redirect/fetch nếu thiếu scheme/host policy, SSRF-safe DNS/IP/redirect/egress controls.

Cuối cùng, URL nằm trong HTML/JavaScript/CSS/SQL/shell/CSV/log còn cần biện pháp theo **sink context** của chúng. URL encoding là một lớp bảo vệ cú pháp URL, không phải một bộ “sanitize input” vạn năng.

**Bất biến cần kiểm chứng:** một giá trị do người dùng cung cấp chỉ được trở thành **dữ liệu của URL component đã được định nghĩa**, không tự thay đổi URL structure, chọn destination/resource ngoài quyền hoặc trở thành cú pháp thực thi ở các sink downstream.












