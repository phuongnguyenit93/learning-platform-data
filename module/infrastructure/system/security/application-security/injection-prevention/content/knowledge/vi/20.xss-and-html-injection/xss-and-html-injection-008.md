# URL context encoding: Mã hóa URL đúng ngữ cảnh để ngăn XSS và HTML injection

## 1. URL context encoding là gì, và vì sao không chỉ “escape HTML”?

Ứng dụng web thường đưa dữ liệu từ người dùng vào URL: từ khóa tìm kiếm, mã đơn hàng, đường dẫn ảnh, liên kết bài viết, URL chuyển hướng, truy vấn phân trang hoặc tham số theo dõi. URL đó có thể được đặt trong thuộc tính `href`, `src`, `action`, chuyển cho API DOM hoặc sử dụng để điều hướng trình duyệt.

Một ví dụ đơn giản:

```html
<a href="/search?q=ban-hoc">Xem kết quả tìm kiếm</a>
```

Nếu `ban-hoc` được thay bằng dữ liệu không đáng tin, ứng dụng phải giữ nó ở đúng vai trò **giá trị của một tham số truy vấn URL**. Nếu còn dựng cả HTML bằng chuỗi, ứng dụng phải giữ URL ở đúng vai trò **giá trị một thuộc tính HTML**. Và nếu người dùng được cung cấp **cả URL**, ứng dụng phải kiểm soát **protocol và đích truy cập**.

Ba câu hỏi khác nhau đó tương ứng với ba loại phòng vệ:

1. **URL component encoding (percent-encoding):** biến dữ liệu thành **một thành phần** URL, không cho `&`, `?`, `#` hoặc dấu phân cách khác tự thay đổi cấu trúc URL.
2. **HTML attribute encoding:** khi URL được viết vào HTML source, escape `&`, dấu nháy và các ký tự có nghĩa trong HTML để không thoát khỏi giá trị thuộc tính.
3. **URL validation và policy:** chỉ cho phép những **scheme, origin, host, path và mục đích điều hướng** được ứng dụng chấp thuận; không coi chuỗi `javascript:` là link an toàn chỉ vì dấu nháy HTML đã được escape.

**URL context encoding** là dùng đúng cách mã hóa tại **ranh giới dữ liệu → thành phần URL**, đồng thời áp dụng đúng encoder của **ngữ cảnh bao ngoài**. Một encoder đơn lẻ không xử lý mọi ngữ cảnh.

Bài thuộc chương **XSS và HTML injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các biện pháp gồm tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong chương này, URL là một ngôn ngữ con có cú pháp riêng và thường được nhúng vào **HTML, DOM, CSS hoặc JavaScript** — vì thế phải phân biệt rõ từng lớp.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

- Phân biệt **URL encoding**, **HTML attribute encoding**, **JavaScript string encoding**, **CSS encoding** và **URL validation**.
- Dùng `URL`, `URLSearchParams`, `encodeURIComponent`, `urllib.parse.urlencode` và `quote` đúng vai trò.
- Thiết kế liên kết `href`, ảnh `src`, URL nội bộ, URL ngoài và redirect mà dữ liệu chưa tin cậy không đổi cấu trúc.
- Hiểu tại sao `javascript:`, `data:`, `blob:` và URL có thông tin user/host nhập nhằng đòi **allowlist scheme và đích**, không phải chỉ percent-encoding.
- Tránh những sink nguy hiểm như ghép `innerHTML`, inline event handler, inline JavaScript, `srcdoc` và CSS URL động.
- Kiểm thử đường đi parser → serializer → HTML/DOM → trình duyệt, cùng quyền truy cập và các yếu tố vận hành khác.

## 2. Tách rõ cấu trúc URL và dữ liệu

Một URL HTTPS có thể gồm những thành phần sau:

```text
https://docs.example.com:443/articles/intro?q=hello%20world&lang=vi#section-2
  └─scheme─┘ └──host──────┘port└──path─────┘└──query───────────┘└fragment┘
```

Ý nghĩa của một số dấu phân cách:

| Ký tự/cấu trúc | Vai trò thường gặp | Nguy cơ nếu đưa dữ liệu thô vào vị trí sai |
| --- | --- | --- |
| `:` sau scheme | Tách `https` khỏi phần còn lại | Input có thể chọn một scheme khác |
| `/` | Phân cấp path | Dữ liệu path có thể đổi số đoạn hoặc điều hướng |
| `?` | Mở đầu query | Dữ liệu path có thể biến thành query |
| `&` | Phân tách tham số query | Giá trị có thể chèn tham số khác |
| `=` | Tách key và value trong query | Parser có thể hiểu khác hợp đồng |
| `#` | Bắt đầu fragment | Một phần input không còn thuộc query gửi server |
| `%HH` | Biểu diễn byte qua percent-encoding | Decode/encode nhiều lần có thể đổi nghĩa |
| `@` trong authority | Ngăn cách thông tin user với host | Dễ đọc nhầm đâu là host thật |

Ví dụ API tìm kiếm mong muốn nhận **một tham số `q`**:

```text
/search?q=<từ khóa>
```

Nếu từ khóa là văn bản:

```text
bàn học & lọc giá=thấp
```

thì việc nối trực tiếp tạo một URL có thể được parser xem là nhiều thành phần query:

```javascript
// KHÔNG NÊN: rawQuery quyết định cấu trúc query.
const href = "/search?q=" + rawQuery;
```

Khi đó `&` có thể mở đầu tham số khác, và `#` có thể khiến phần sau bị xử lý như fragment. Đây là **URL structure injection** và có thể tạo lỗi nghiệp vụ hoặc chuỗi khai thác nếu dữ liệu tiếp tục đi vào HTML/DOM không an toàn.

Cách đúng là đưa **giá trị** vào một bộ dựng URL:

```javascript
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", rawQuery);

const href = url.pathname + url.search;
// URLSearchParams quyết định encoding của query value.
```

Một chuỗi input chứa `&` hay `=` lúc này vẫn thuộc **một giá trị của key `q`**, không trở thành key mới.

**Quan trọng:** không nên hiểu ví dụ này là mọi URL tạo bằng `new URL` đều đã an toàn. Nếu đầu vào được dùng làm **toàn bộ URL hoặc scheme**, còn phải áp dụng policy được trình bày ở các mục sau.

## 3. Encoding, escaping và validation: ba mục đích riêng

| Phòng vệ | Đầu vào | Mục tiêu | Điều nó không giải quyết |
| --- | --- | --- | --- |
| **URL component encoding** | Một giá trị query/path/fragment | Không biến dữ liệu thành dấu phân cách URL | Không cấm scheme nguy hiểm nếu người dùng chọn cả URL |
| **HTML attribute encoding** | URL đã xây xong đưa vào HTML source | Không thoát dấu nháy hoặc tạo thuộc tính HTML mới | Không cấm `javascript:` hoặc URL ngoài chính sách |
| **URL policy validation** | URL hoặc đích điều hướng chưa tin cậy | Chỉ cho scheme/origin/path hợp lệ | Không thay thế HTML escaping khi nội suy vào HTML string |
| **DOM property assignment** | URL đưa qua API DOM | Tránh HTML source parsing khi tạo phần tử | Thuộc tính `href` vẫn có thể mang scheme không được phép |
| **JavaScript string encoding** | Dữ liệu trong JavaScript source | Không phá cú pháp chuỗi/chương trình | Không thay thế URL encoding hoặc URL scheme policy |
| **CSS encoding** | Giá trị đi vào CSS source | Không phá cú pháp CSS theo ngữ cảnh | Không chứng minh URL/resource được phép |
| **Authorization** | Đối tượng, action, người dùng | Kiểm soát ai được đọc/điều hướng/tải gì | Không thay thế các bước mã hóa cú pháp |

Ví dụ rất quan trọng:

```html
<!-- KHÔNG AN TOÀN nếu hrefValue được nhận tự do từ client. -->
<a href="javascript:alert(1)">Mở liên kết</a>
```

Giá trị `javascript:alert(1)` không chứa dấu nháy làm vỡ HTML attribute. Kể cả khi HTML attribute encoding được áp dụng đúng, một browser có thể xử lý **scheme này theo semantics điều hướng**, gây thực thi script khi link được kích hoạt, tùy phần tử và môi trường.

Do đó **“HTML attribute được escape đúng” không đủ nếu giá trị là URL tùy ý**. Cần policy scheme/đích.

## 4. Quy trình an toàn: phân loại ngữ cảnh, parse, kiểm tra, xây, serialize

Nên thiết kế theo một luồng xác định:

```mermaid
flowchart TD
    A["Input từ HTTP, DB, CMS, webhook hoặc bên thứ ba"] --> B["Kiểm tra kiểu/độ dài/ý nghĩa"]
    B --> C{"Input là gì?"}
    C -->|"Một thành phần URL"| D["Gắn vào path/query qua API cấu trúc"]
    C -->|"Cả URL"| E["Parse bằng URL parser"]
    E --> F{"Scheme/origin/host/path được phép?"}
    F -->|"Không"| G["Từ chối hoặc dùng fallback cố định"]
    F -->|"Có"| H["URL đã được kiểm tra"]
    D --> H
    H --> I{"Đích sử dụng"}
    I -->|"HTML source"| J["HTML attribute encoding hoặc template autoescape"]
    I -->|"DOM property"| K["Gán href/src qua DOM API"]
    I -->|"JS/CSS/khác"| L["Dùng serializer và policy riêng cho ngữ cảnh"]
    J --> M["Trình duyệt nhận và parse"]
    K --> M
    L --> M
```

Các invariant:

1. Input không được tự chọn **syntax URL** khi hợp đồng chỉ cần một giá trị.
2. URL trọn vẹn từ nguồn ngoài phải được **parse và xét policy**, không chỉ escape.
3. Khi nhúng vào **HTML source**, phải dùng HTML escaping của template/encoder tại vị trí thuộc tính.
4. Khi tạo DOM, ưu tiên `createElement`, `textContent` và property assignment thay vì nối `innerHTML`.
5. Không decode lại một chuỗi sau validation rồi đưa bản đã đổi nghĩa vào sink.
6. Không dùng URL trông hợp lệ để thay thế kiểm tra **authorization** với tài nguyên.

## 5. Percent-encoding cho thành phần URL

**Percent-encoding** biểu diễn byte đặc biệt dưới dạng `%HH`. Ví dụ dấu cách có thể xuất hiện dưới dạng `%20`; trong query theo quy tắc form encoding, dấu cách thường được serialize thành dấu `+`.

Đây là cơ chế **cấu trúc URL**, không phải HTML escaping. Ví dụ ký tự `&` trong một giá trị query nên được mã hóa thành `%26` để không bị xem là dấu phân tách tham số.

### 5.1. JavaScript: `encodeURIComponent` cho thành phần đơn

```javascript
const keyword = "bàn học & ghế";
const href = "/search?q=" + encodeURIComponent(keyword);
// /search?q=b%C3%A0n%20h%E1%BB%8Dc%20%26%20gh%E1%BA%BF
```

`encodeURIComponent` phù hợp khi một **giá trị** được dùng làm thành phần URL. Nó mã hóa nhiều dấu phân cách URL như `&`, `=`, `?`, `#`, `/`; đừng xem kết quả là cách làm sạch một URL **trọn vẹn**.

Sự khác nhau thường bị nhầm:

```javascript
const data = "red&blue?x=1";

encodeURI(data);          // Giữ lại một số ký tự phân cách URL.
encodeURIComponent(data); // Mã hóa dấu phân cách trong một component.
```

`encodeURI` được thiết kế cho **những chuỗi mang cấu trúc URL**, nên cố ý không mã hóa một số ký tự có nghĩa của URL. Dùng nó cho một giá trị query có thể làm `&` hoặc `?` thay đổi cách parser diễn giải.

**Với code mới, ưu tiên `URL`/`URLSearchParams` thay vì tự nối `encodeURIComponent`** vì API cấu trúc dễ kiểm tra vị trí, key và encoding hơn.

### 5.2. JavaScript: `URLSearchParams` cho query values

```javascript
function buildSearchPath(rawKeyword) {
  if (typeof rawKeyword !== "string" || rawKeyword.length > 120) {
    throw new TypeError("Invalid keyword");
  }

  const url = new URL("/search", "https://app.example.com");
  url.searchParams.set("q", rawKeyword);
  url.searchParams.set("lang", "vi");

  return url.pathname + url.search;
}
```

Cách này giúp:
- `q` và `lang` là **key do ứng dụng xác định**.
- Dữ liệu người dùng không được thêm một key mới bằng `&role=admin`.
- Trình dựng URL tự serialize phần query.
- `set` thay giá trị cùng key trong đối tượng URL thay vì nối mù vào chuỗi.

`URLSearchParams` dùng quy tắc serialize query gần với `application/x-www-form-urlencoded`, nên **space có thể thành `+` thay vì `%20`**. Hai cách biểu diễn có thể tương đương sau khi parser query phù hợp decode, nhưng không nên làm chữ ký/canonicalization hoặc so sánh raw URL theo giả định chúng luôn giống từng byte.

Khi ứng dụng ký URL, hãy định nghĩa **đúng thuật toán canonicalization và serialization** trước khi ký, tránh encode theo một quy tắc nhưng verify theo quy tắc khác.

### 5.3. Fragment (`#...`)

Fragment không được gửi tới server trong request HTTP thông thường, nhưng vẫn có thể được JavaScript client đọc qua `location.hash` để điều khiển SPA/router.

```javascript
const u = new URL("/manual", location.origin);
u.hash = "section 2";
const path = u.pathname + u.hash;
```

Không được kết luận fragment là vô hại chỉ vì server không nhận nó. Nếu frontend lấy nội dung fragment rồi gán vào `innerHTML` hoặc dùng làm selector/HTML source, nguy cơ injection xuất hiện tại **sink phía client**.

## 6. Path segment encoding: tên file, ID và đường dẫn

Nếu URL có một đoạn path động:

```text
/products/<productId>
```

thì product ID phải được xem như **một segment**, không phải cả path. Với JavaScript:

```javascript
function productPath(productId) {
  if (typeof productId !== "string" || !/^[A-Za-z0-9_-]{1,40}$/.test(productId)) {
    throw new TypeError("Invalid product ID");
  }
  return "/products/" + encodeURIComponent(productId);
}
```

Regex allowlist ở đây thể hiện **schema ID nghiệp vụ**. Nó không phải một bộ lọc XSS vạn năng; với tên hiển thị Unicode có thể phải có quy tắc riêng, và thường nên dùng **ID được server cấp** thay vì biến toàn bộ filename/user text thành đoạn đường dẫn.

### 6.1. Không nhầm `encodeURI` với mã hóa segment

```javascript
const itemId = "x/y?mode=full";

// KHÔNG PHÙ HỢP nếu itemId phải là một segment:
const wrong = "/products/" + encodeURI(itemId);

// MÃ HÓA thành phần thay vì giữ cú pháp slash/query:
const encoded = "/products/" + encodeURIComponent(itemId);
```

Tuy nhiên, **percent-encoding không tự giải quyết path traversal**. Những segment `.` và `..` có ngữ nghĩa điều hướng đặc biệt; URL parser/server/router có thể chuẩn hóa các biến thể dot-segments hoặc decode encoded slash ở những thời điểm khác nhau.

Đặc biệt, `encodeURIComponent("..")` vẫn trả về `..` — nó không biến một segment có nghĩa đường dẫn đặc biệt thành ID an toàn. Vì vậy:
- ID phải có schema cho phép và cấm giá trị đặc biệt khi cần.
- Không nhận raw path để đọc file hệ thống từ client.
- Không xây quyền truy cập bằng “URL nằm dưới prefix `/products/`” rồi tin mọi phần sau là vô hại.
- Kiểm tra quyền thực sự theo **product ID trong repository**, không theo hình dạng path.
- Test cả path normalization và decode ở proxy, router, backend, khi chúng có thể khác nhau.

### 6.2. Python: `quote` cho path segment

```python
from urllib.parse import quote

product_id = "A/B 10"
segment = quote(product_id, safe="")
path = "/products/" + segment
# /products/A%2FB%2010
```

`safe=""` giúp mã hóa dấu `/` khi dữ liệu cần nằm trong một segment. Nhưng `quote` không được dùng như phép kiểm tra quyền/path traversal; và một số ký tự không cần percent-encoding như dấu chấm vẫn giữ nguyên. Route/server có thể decode `%2F` theo quy tắc riêng; ứng dụng cần test đường đi thực tế.

Nếu mục đích là mã sản phẩm chỉ có chữ/số/dấu nối, **validate ID và route theo schema** trước khi dựng URL thường rõ ràng hơn cho phép mọi chuỗi thành path.

## 7. Nhúng URL vào HTML attribute: thêm một lớp HTML escaping

Dù URL đã được dựng hợp lệ, khi viết vào HTML source nó phải được escape cho **ngữ cảnh thuộc tính**:

```html
<a href="/search?q=b%C3%A0n+h%E1%BB%8Dc&amp;lang=vi">Tìm kiếm</a>
```

Trong HTML source, `&amp;` biểu diễn một dấu `&` thuộc URL. Browser giải mã HTML entity khi parse giá trị thuộc tính, rồi xử lý URL theo luật URL. Nếu không HTML-escape đúng cách, dấu nháy trong giá trị chưa tin cậy có thể đóng thuộc tính và mở thêm markup/attributes.

**Thứ tự khi tự tạo HTML string**:

1. Xây URL cấu trúc bằng API URL/query.
2. Validate scheme/đích nếu cần.
3. Escape **URL hoàn chỉnh đã serialize** cho HTML attribute context.
4. Nhúng vào thuộc tính HTML **có dấu nháy bao quanh**.

Không chạy một bộ URL encoder bừa bãi lên toàn bộ chuỗi HTML. Không trộn HTML encoding vào dữ liệu **trước** khi dựng URL nếu việc đó làm data bị thay đổi hoặc double-encode.

### 7.1. Ví dụ Python: query encoding trước, HTML attribute escaping sau

```python
from html import escape
from urllib.parse import urlencode

def build_search_html(raw_query: object) -> str:
    if type(raw_query) is not str or len(raw_query) > 120:
        raise ValueError("Invalid search query")

    href = "/search?" + urlencode({
        "q": raw_query,
        "lang": "vi",
    })

    # Escape cho HTML attribute context sau khi có URL.
    safe_href = escape(href, quote=True)
    return '<a href="' + safe_href + '">Xem kết quả</a>'
```

`urlencode` xây query string từ key/value; `html.escape(..., quote=True)` xử lý `&`, dấu nháy và các ký tự đặc biệt khi đặt vào HTML attribute. Hàm chỉ minh họa ranh giới encoding; trong ứng dụng thật, **ưu tiên template engine autoescape hoặc DOM API** hơn là nối HTML string thủ công.

### 7.2. Jinja2: URL do server xây, attribute được autoescape

```python
from urllib.parse import urlencode
from flask import render_template

def show_search_page(search_text: str):
    if len(search_text) > 120:
        raise ValueError("Search too long")

    search_url = "/search?" + urlencode({"q": search_text})
    return render_template("search.html", search_url=search_url)
```

```jinja2
{# search.html: HTML template source do developer kiểm soát. #}
<a href="{{ search_url }}">Xem kết quả</a>
```

Với HTML template có autoescaping phù hợp, `{{ search_url }}` được escape cho HTML source. **Điều này không có nghĩa một URL bất kỳ từ client đều an toàn**. Ở ví dụ trên, URL bắt đầu bằng path `/search` do server chọn; user chỉ điều khiển giá trị `q`.

Không dùng `|safe` hay tắt autoescape để tránh thấy `&amp;` trong HTML source. Browser sẽ hiểu `&amp;` thành dấu `&` trong giá trị attribute; đó là encoding mong muốn.

### 7.3. HTML attribute luôn cần dấu nháy

Mẫu sai:

```html
<!-- Sai nếu data chưa được escape và không có dấu nháy. -->
<a href={{ dynamic_url }}>Mở</a>
```

Một giá trị có khoảng trắng hoặc ký tự phân tách có thể làm hỏng markup. Dùng thuộc tính **được quote** và HTML escaping mặc định của framework; nhưng không cho raw URL trôi vào đó mà thiếu scheme policy.

### 7.4. Khi dùng DOM API, không cần HTML-escape thủ công

```javascript
const link = document.createElement("a");
link.textContent = "Xem kết quả";

const u = new URL("/search", location.origin);
u.searchParams.set("q", userInput);

link.href = u.pathname + u.search;
document.querySelector("#results").append(link);
```

`textContent` và property `href` tránh việc tự ghép HTML source. **Không gọi `escapeHtml` trước khi gán `link.href`**: HTML escaping là dành cho HTML source, không phải dữ liệu đi trực tiếp vào property DOM.

Tuy nhiên, nếu dùng `link.href = untrustedFullUrl` mà không validate scheme/origin thì **vẫn có rủi ro URL semantics**, kể cả khi không có HTML parsing.

## 8. URL trọn vẹn từ user: validation trước khi đưa vào `href`

Một số sản phẩm cho user lưu “trang web cá nhân”, URL bài viết hoặc liên kết tài liệu. Khi đó **toàn bộ URL** do user cung cấp, không phải chỉ một query value.

Không xử lý bằng:

```javascript
// Không đủ: chỉ encode/escape nhưng không xác định protocol/đích.
const href = rawUserUrl;
link.href = href;
```

Với chính sách chỉ cho link tài liệu thuộc một host HTTPS cụ thể, có thể dùng parser và so sánh origin chính xác:

```javascript
const APPROVED_ORIGIN = "https://docs.example.com";

function parseApprovedDocUrl(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(input); // Chỉ nhận URL tuyệt đối có thể parse.
  } catch {
    throw new TypeError("Invalid absolute URL");
  }

  if (
    url.protocol !== "https:" ||
    url.origin !== APPROVED_ORIGIN ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new TypeError("URL destination not allowed");
  }

  return url.href;
}
```

**Vì sao từng bước cần thiết?**

- `new URL(input)` đưa URL qua parser chuẩn, không dùng regex tùy biến để “tìm hostname”.
- `url.protocol` đảm bảo scheme là HTTPS, không phải `javascript:`, `data:` hoặc dạng khác.
- `url.origin` so sánh **scheme + host + port** đã chuẩn hóa; một host gần giống `docs.example.com.evil.example` không vượt qua phép so sánh.
- `username`/`password` bị từ chối để tránh URL chứa userinfo gây hiểu nhầm và hành vi không mong muốn.
- Trả `url.href` đã serialize; không validate một chuỗi rồi sử dụng lại bản raw chưa được kiểm tra.

Một chính sách chỉ cho **mọi trang HTTPS** có thể dùng allowlist `http:`/`https:` hoặc HTTPS-only theo nghiệp vụ, nhưng sẽ không hạn chế site đích ngoài hệ thống. Với điều hướng có ảnh hưởng an toàn, thường cần **origin/host allowlist** hoặc chỉ cho đường dẫn nội bộ.

**Giới hạn:** URL validation như trên không xác minh quyền truy cập tài liệu tại `docs.example.com`, không kiểm soát redirects phía đích và không thay thế CSP, SSRF policy hoặc việc encode nếu URL được đưa vào HTML source.

## 9. Những URL scheme cần chú ý

| Scheme/loại URL | Ngữ nghĩa liên quan | Chính sách tham khảo |
| --- | --- | --- |
| `https:` | HTTPS resource/navigation | Ưu tiên cho link ngoài sau host/origin policy |
| `http:` | HTTP không mã hóa đường truyền | Chỉ chấp nhận khi có lý do; ưu tiên HTTPS |
| `javascript:` | Có ngữ nghĩa thực thi mã tại một số navigation sink | Không nhận từ dữ liệu người dùng ở link/action |
| `data:` | Chứa dữ liệu nội tuyến; có thể là HTML/SVG hoặc loại khác | Không nhận tự do trong link/iframe; xem xét từng sink |
| `blob:` | Tham chiếu blob do môi trường tạo | Chỉ dùng khi ứng dụng chủ động tạo, kiểm soát vòng đời |
| `file:` | Đường dẫn tài nguyên cục bộ theo môi trường | Không nhận trong URL công khai của ứng dụng |
| `mailto:` | Kích hoạt handler email | Chỉ cho nếu nghiệp vụ cần; validate địa chỉ và tham số |
| `tel:` | Kích hoạt handler điện thoại | Chỉ cho nếu cần; validate format |
| URL tương đối | Được resolve theo base URL | Chỉ chấp nhận nếu mục tiêu cần link nội bộ |
| URL bắt đầu `//` | Network-path reference, dùng scheme của base | Không coi là path nội bộ; parse và kiểm tra origin |

Một danh sách “chỉ cấm từ `javascript`” quá yếu: URL parser có nhiều quy tắc chuẩn hóa, scheme có thể có kiểu ghi khác, và browser/engine có thể xử lý một số whitespace/control character trước khi xác định scheme. Dùng **allowlist scheme sau khi parse**, không cố tự nhận diện mọi biến thể bằng regex.

### 9.1. HTML entity escaping không vô hiệu hóa scheme nguy hiểm

Ví dụ HTML entity có thể được **giải mã khi HTML được parse**. Nếu một chuỗi bị HTML-escape nhưng sau khi parse thành thuộc tính `href` nó vẫn mang scheme không được phép, browser vẫn xử lý theo ngữ nghĩa URL.

Do đó, không nên có logic kiểu:

```javascript
// Sai về tư duy: "đã escape dấu nháy nên href chắc an toàn".
const safe = htmlEscape(untrustedFullUrl);
container.innerHTML = '<a href="' + safe + '">Mở</a>';
```

Thay bằng **URL validation → build/serialize → dùng DOM hoặc HTML attribute encoding**.

### 9.2. `data:`, SVG và image policy

Một ứng dụng dùng `<img src=...>` có thể có chính sách cho ảnh từ CDN HTTPS. Không nên mặc định cho mọi `data:` hoặc SVG tùy ý để “hỗ trợ upload”:

- Content type, đường dẫn nạp, browser behavior và CSP quyết định mức rủi ro.
- Một tài nguyên có thể được tiêu thụ theo những ngữ cảnh khác nhau (ảnh, iframe, navigation, download).
- Nội dung upload cần được kiểm tra định dạng, lưu ở origin/bucket thích hợp và giới hạn quyền.
- Với ảnh, ưu tiên lưu file nội bộ và trả URL HTTPS do server quản lý, thay vì nhận bất cứ URI nào trong field `src`.

## 10. Dựng URL nội bộ, không nhận redirect path tùy ý

Một chức năng “quay lại trang trước” hoặc callback sau đăng nhập thường nhận `next`, `returnUrl` hay `redirect`. Input này có thể trở thành **open redirect** nếu ứng dụng chuyển hướng theo raw URL:

```javascript
// RỦI RO: client có thể chọn đích chuyển hướng.
res.redirect(req.query.next);
```

Đây chủ yếu là **redirect/đích điều hướng không kiểm soát**, có thể hỗ trợ phishing hoặc chuỗi tấn công; không phải mọi open redirect đều là XSS. Nhưng cùng tư duy xử lý URL áp dụng: **parse, validate origin/path, chỉ dùng kết quả đã kiểm tra**.

Ví dụ chỉ chấp nhận URL tương đối/nội bộ cùng origin:

```javascript
const APP_ORIGIN = "https://app.example.com";

function safeInternalReturnPath(input) {
  if (typeof input !== "string" || input.length > 1024) {
    throw new TypeError("Invalid return path");
  }

  let url;
  try {
    url = new URL(input, APP_ORIGIN);
  } catch {
    throw new TypeError("Invalid return path");
  }

  if (url.origin !== APP_ORIGIN) {
    throw new TypeError("Cross-origin redirect denied");
  }

  const allowedPaths = new Set([
    "/dashboard",
    "/profile",
    "/orders",
  ]);
  if (!allowedPaths.has(url.pathname)) {
    throw new TypeError("Redirect path not approved");
  }

  return url.pathname + url.search + url.hash;
}
```

`new URL(input, APP_ORIGIN)` giải quyết các trường hợp input trỏ tới origin khác, gồm cả network-path reference `//another.example`. Kiểm tra `url.origin` chặn điều hướng cross-origin, còn `allowedPaths` giảm khả năng **chuyển tới một route nội bộ không phù hợp**.

**Lưu ý:** đây là ví dụ policy rất hẹp. Nếu route đích nhận URL khác, thực hiện redirect thứ hai hoặc cần authorization, kiểm tra same-origin chưa đủ để chứng minh kết quả cuối an toàn. Cần kiểm thử chuỗi điều hướng và quyền theo ứng dụng thực tế.

### 10.1. Không so sánh URL bằng `startsWith`

```javascript
// KHÔNG NÊN: chuỗi "https://docs.example.com.evil.test"
// cũng có prefix như một URL đáng tin.
if (rawUrl.startsWith("https://docs.example.com")) {
  allow(rawUrl);
}
```

Tương tự, `endsWith("example.com")` đơn thuần có thể chấp nhận host không đúng ranh giới. Với host policy, sử dụng parser và **đối chiếu hostname/origin đúng cấu trúc**. Nếu cho phép subdomain, phải so sánh host bằng điều kiện **exact hostname hoặc dấu chấm ranh giới**, đồng thời xem xét domain nào tổ chức thực sự kiểm soát.

### 10.2. Phần userinfo và host gây hiểu nhầm

```text
https://docs.example.com@other.example/path
```

Trong URL này, phần trước `@` có thể là **username/userinfo**, còn host thực tế ở sau `@`. Người dùng đọc bằng mắt có thể nhầm `docs.example.com` là đích. Parser URL sẽ tách các trường đúng cách; vì vậy không lấy hostname bằng split chuỗi ngây thơ.

## 11. DOM XSS: API DOM đúng không sửa URL sai

Giả sử code tạo link:

```javascript
const a = document.createElement("a");
a.textContent = "Tài liệu";
a.href = userProvidedUrl;
document.body.append(a);
```

Ưu điểm: `textContent` không biến nhãn thành HTML, và property assignment không yêu cầu tự ghép markup. Nhưng **`a.href` có semantics của URL**; một scheme nguy hiểm vẫn có thể tồn tại.

Phiên bản phù hợp với policy link ngoài:

```javascript
const a = document.createElement("a");
a.textContent = "Tài liệu";
a.href = parseApprovedDocUrl(userProvidedUrl);
a.target = "_blank";
a.rel = "noopener noreferrer";
document.body.append(a);
```

`rel="noopener noreferrer"` là phòng vệ bổ sung khi mở tab mới; nó **không thay thế scheme validation**. Nhiều browser hiện đại có cơ chế implicit `noopener` ở một số trường hợp, nhưng khai báo tường minh giúp chính sách rõ ràng.

### 11.1. `setAttribute` không tự lọc scheme

```javascript
a.setAttribute("href", userProvidedUrl);
```

API này tránh ghép HTML string nhưng **không xác nhận URL được phép**. Khác nhau giữa *không bị HTML parser injection* và *không bị URL scheme injection* là điểm cần nhớ khi review DOM code.

### 11.2. Tránh `innerHTML` khi chỉ muốn tạo link

```javascript
// KHÔNG NÊN: label và URL có thể phá cú pháp HTML.
container.innerHTML =
  '<a href="' + rawUrl + '">' + rawLabel + "</a>";
```

Cách sửa nên dùng `document.createElement`, `textContent` và URL đã được validate. Nếu bắt buộc sinh HTML source trên server, dùng template có autoescaping và policy URL; đừng chỉ sửa một phần như escape `rawLabel` rồi giữ `rawUrl` thô.

## 12. React, Vue và template frameworks: autoescape khác URL policy

Các framework giao diện thường escape giá trị trong text/attribute binding, hoặc dùng DOM property setter. Điều này giúp chống **HTML source injection**, nhưng không nên suy ra chúng luôn cho phép mọi URL scheme một cách an toàn hay hành vi giống nhau giữa các phiên bản.

Ví dụ React minh họa cách đưa một URL đã kiểm tra:

```jsx
function ExternalDocsLink({ rawUrl, title }) {
  let href = null;
  try {
    href = parseApprovedDocUrl(rawUrl);
  } catch {
    return <span>{title}</span>;
  }

  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {title}
    </a>
  );
}
```

Điểm chính không phải framework tự là một URL sanitizer. **Application policy** được áp dụng trước bằng `parseApprovedDocUrl`, nhãn `title` được framework xử lý dưới dạng text, và `href` chỉ nhận kết quả cho phép.

Ở Vue hoặc framework khác, ý tưởng tương tự:

```html
<!-- safeHref do logic ứng dụng đã parse/validate. -->
<a :href="safeHref">{{ label }}</a>
```

Không dùng đường bỏ qua escaping như `dangerouslySetInnerHTML`, `v-html` hay tương đương để lắp raw URL và label khi chỉ cần link. Các API đó mở lại bề mặt HTML parsing.

## 13. Những thuộc tính URL thường gặp và khác biệt về chính sách

| Thuộc tính/sink | Dữ liệu được dùng như gì? | Hướng bảo vệ |
| --- | --- | --- |
| `a[href]` | Đích điều hướng | Kiểm tra scheme/origin, dùng attribute escape hoặc DOM |
| `img[src]` | URL tải ảnh | Chỉ ảnh từ nguồn cho phép; kiểm tra định dạng/upload |
| `script[src]` | URL tải JavaScript | Không để client tự chọn; dùng asset do deployment quản lý |
| `link[href]` | CSS/stylesheet/resource | Asset allowlist; policy theo `rel` |
| `iframe[src]` | Trang nhúng | Origin policy, sandbox, quyền frame |
| `form[action]` | Đích gửi form | Route cố định hoặc allowlist; xác thực/CSRF |
| `video[src]`, `audio[src]` | Media resource | Nguồn media được phép, giới hạn kích thước |
| `source[srcset]`, `img[srcset]` | Danh sách URL + descriptor | Parser/cấu trúc riêng; không nối raw list |
| `meta[http-equiv=refresh]` | Cú pháp refresh/redirect | Tránh input tự do trong content refresh |
| SVG `href`/`xlink:href` | URL/reference trong SVG | Xem ngữ nghĩa SVG và policy riêng |
| `iframe[srcdoc]` | **HTML source**, không phải URL | Tránh input HTML thô; sanitization/isolation nếu thật sự cần |

**Không thể dùng chung một phép `encodeURIComponent` cho cả bảng.** Ví dụ `srcset` là một ngôn ngữ con chứa nhiều URL và descriptor, còn `srcdoc` là **HTML source**. Một URL hợp lệ cũng chưa chắc được phép cho `script[src]`.

### 13.1. Form action và CSRF

Đừng để một form chứa thông tin người dùng gửi đến `action` do request tự chọn. URL encoding có thể giữ cấu trúc link, nhưng **không ngăn việc chuyển dữ liệu sang site ngoài** nếu form action được đặt tới nguồn không được phép. Chính sách form action thường nên dựa trên route server và kiểm soát CSRF/authorization riêng.

### 13.2. Iframe cần nhiều lớp

Ngay cả URL HTTPS hợp lệ vẫn có thể nhúng một trang không đáng tin. Với iframe, xem xét origin, sandbox tokens, CSP `frame-src`, quyền tương tác và `postMessage`. **URL validation không tự hạn chế quyền script hoặc nội dung trong iframe**.

### 13.3. Không đưa URL của client vào `script src`

Nếu client chọn script source, đó là quyết định **mã nào trình duyệt sẽ thực thi**. Chính sách CDN/SRI/CSP và quyền deploy khác hẳn việc cho user cung cấp link bài viết. Với script và stylesheet, ưu tiên tên asset cố định do ứng dụng tạo, không cho input tùy ý làm URL resource.

## 14. CSS URL context: không áp dụng HTML escaping cho CSS source

Một mẫu giao diện có thể ghép ảnh nền:

```html
<!-- Không nên đưa raw image URL vào style string. -->
<div style="background-image: url(USER_INPUT)">...</div>
```

Ở đây có **ít nhất ba lớp parser**: HTML attribute, CSS value và URL. HTML attribute encoding không đảm bảo dữ liệu được đặt an toàn trong CSS `url(...)`. Ngược lại, percent-encoding một giá trị không chứng minh rằng mọi CSS syntax hoặc scheme đều bị giới hạn.

Hướng ưu tiên:
1. Không nhận CSS source hoặc `style` string từ user.
2. Cho người dùng chọn **asset ID hoặc theme enum**.
3. Server ánh xạ asset ID sang URL CDN HTTPS đã kiểm tra quyền và nội dung.
4. Dùng DOM style property hoặc class CSS cố định, không ghép `style="..."` từ request.
5. Nếu hệ thống thật sự xử lý CSS do user cung cấp, phải dùng **CSS sanitizer/parser phù hợp** cùng URL policy, không chỉ HTML escape.

Ví dụ lựa chọn theme:

```javascript
const BACKGROUND_CLASSES = new Map([
  ["plain", "theme-plain"],
  ["soft", "theme-soft"],
]);

function setTheme(element, inputTheme) {
  const chosenClass = BACKGROUND_CLASSES.get(inputTheme);
  if (!chosenClass) throw new Error("Unsupported theme");

  element.classList.remove("theme-plain", "theme-soft");
  element.classList.add(chosenClass);
}
```

Đây là cách **loại bỏ URL động khỏi CSS context** khi chức năng chỉ cần một số giao diện định sẵn.

## 15. JavaScript source context: không chèn URL trực tiếp vào string trong `<script>`

Một anti-pattern:

```html
<script>
  // KHÔNG NÊN: server nội suy raw URL vào JavaScript source.
  const nextUrl = "USER_INPUT";
  window.location.href = nextUrl;
</script>
```

Nếu dữ liệu chứa dấu nháy, backslash, newline hoặc chuỗi đóng thẻ HTML script, JavaScript/HTML parsers có thể hiểu khác mong đợi. `JSON.stringify` đơn lẻ **không tự giải quyết mọi rủi ro nhúng JSON trong HTML `<script>`**, bởi HTML parser có thể nhận diện chuỗi đóng `</script>` dù nó xuất hiện bên trong JavaScript string.

Ưu tiên:
- Không đưa giá trị URL không tin cậy thành **source code** JavaScript.
- Render thông tin bằng HTML attribute được escape hoặc trả JSON qua endpoint với Content-Type đúng, rồi đọc bằng DOM/API.
- Dùng property setter và URL policy trong code JavaScript cố định.

Ví dụ không cần nội suy dữ liệu vào JavaScript source:

```html
<a id="next-link" href="/dashboard">Tiếp tục</a>
```

```javascript
const anchor = document.querySelector("#next-link");
const approved = safeInternalReturnPath(nextFromApplicationData);
anchor.href = approved;
```

Nếu thật sự cần nhúng dữ liệu JSON trong HTML, dùng **JSON serializer an toàn cho HTML embedding** của framework, bảo đảm escape các ký tự nguy hiểm trong `<script>` context và cân nhắc CSP. Sau đó vẫn cần kiểm tra URL policy tại nơi sử dụng. Không xem URL encoding là JavaScript-string encoding.

## 16. `srcset`, `meta refresh` và URL nằm trong ngôn ngữ con

URL không phải lúc nào cũng là **toàn bộ giá trị attribute**.

### 16.1. `srcset`

Một `srcset` thường có dạng:

```html
<img
  src="/assets/default.jpg"
  srcset="/assets/small.jpg 1x, /assets/large.jpg 2x"
  alt="Minh họa"
/>
```

Nó có cú pháp **danh sách ứng viên URL và descriptor**, không chỉ một URL. Nếu user cung cấp raw `srcset`, họ đang có quyền điều khiển **cả một ngôn ngữ con**. Một bộ URL encoder cho cả chuỗi sẽ không tương đương parse/validate từng candidate.

Hướng an toàn: ứng dụng sở hữu danh sách asset URL và mật độ/kích thước ảnh, hoặc xử lý dữ liệu cấu trúc gồm **các asset IDs đã kiểm tra** rồi tự tạo `srcset`.

### 16.2. `meta refresh`

`meta http-equiv=refresh` có thể chứa thời gian và URL theo ngữ pháp đặc thù. Không chèn input tùy ý vào `content` rồi cho rằng HTML attribute escaping là đủ. Nếu nghiệp vụ cần redirect, ưu tiên API redirect phía server có policy hoặc `window.location` với URL đã kiểm tra và đường đi rõ ràng.

### 16.3. URL trong Markdown do người dùng soạn

Nội dung Markdown có thể chứa link và image references. Khi Markdown được chuyển thành HTML, URL của link cần **scheme policy ở renderer/sanitizer**, không chỉ HTML encoding; tương tự HTML raw trong Markdown cần bị xử lý theo chính sách. Một renderer Markdown thông thường không mặc nhiên là sanitizer toàn diện.

## 17. Canonicalization và nhiều lần decode: cùng một giá trị có thể đổi nghĩa

Một dữ liệu có thể đi qua:

```text
HTTP request
  -> URL decode tại proxy/router
  -> Framework query parser
  -> Business validation
  -> URL serializer
  -> HTML entity parsing
  -> Browser URL parsing
  -> Redirect/router hoặc consumer khác
```

Nếu tầng validation kiểm tra **biểu diễn A** nhưng tầng sử dụng lại decode thành **biểu diễn B**, một ký tự bị encode có thể trở thành dấu phân cách hoặc cú pháp ở giai đoạn sau.

### 17.1. Tránh decode tùy tiện hai lần

Ví dụ:

```text
Raw text data:     &
URL-encoded once:  %26
URL-encoded twice: %2526
```

Sau một lần decode, `%2526` thành `%26`; sau hai lần decode thành `&`. Nếu một tầng coi `%26` là dữ liệu còn tầng sau decode thêm thành dấu phân tách URL, hợp đồng dữ liệu có thể bị sai.

**Không có quy tắc “decode thật nhiều lần cho chắc”.** Hãy xác định **mỗi tầng chịu trách nhiệm decode gì**, validation nên chạy trên dạng đã chuẩn hóa đúng hợp đồng, rồi sử dụng trực tiếp kết quả đã kiểm tra. Tránh validate một URL rồi sửa/normalize bằng phép nối không kiểm soát trước khi dùng.

### 17.2. URL parser có thể chuẩn hóa ký tự và host

Browser URL parser có thể:
- Chuẩn hóa cách viết scheme/hostname.
- Xử lý một số ký tự whitespace/control theo quy tắc WHATWG URL.
- Chuẩn hóa hostname quốc tế theo ASCII/Punycode.
- Diễn giải userinfo, default port, dấu gạch chéo ngược hoặc reference tương đối theo ngữ cảnh.
- Chuẩn hóa dot segments trong path.

Chính vì vậy, **không kiểm tra raw URL chỉ bằng lowercase + startsWith hoặc regex tự chế**. Parse bằng API URL đã biết, đối chiếu **những thuộc tính sau parse**, và sử dụng URL đã serialize từ chính đối tượng đó.

Với các URL dùng để fetch ở backend, việc parse bằng browser-compatible parser **không thay thế các kiểm tra DNS/IP/redirect** — đó là yêu cầu SSRF riêng.

### 17.3. Unicode và tên miền nhìn giống nhau

IDN có thể được chuyển sang Punycode và có tên miền nhìn giống tên hợp lệ. Một tên miền chỉ “trông như công ty” khi hiển thị không chứng minh nó thuộc cùng origin/owner. Đối với quyền truy cập hoặc destination policy, so sánh host/origin chuẩn hóa với allowlist chính xác thay vì dựa vào hình thức hiển thị.

### 17.4. Query parameters trùng key

```text
/search?role=user&role=admin
```

Các parser khác nhau có thể lấy giá trị đầu/cuối hoặc một array. Nếu chính sách kiểm tra một cách hiểu còn consumer dùng cách khác, kết quả không nhất quán. Với tham số đơn trị, cần **hợp đồng rõ ràng cho duplicate keys**, thường là từ chối tại boundary. URL encoding đúng không thay thế semantic validation của application.

## 18. Phân biệt URL XSS với open redirect và SSRF

Ba nhóm lỗi có thể liên quan cùng một trường URL nhưng **sink khác nhau**.

| Nhóm lỗi | Sink | Hậu quả chính | Phòng vệ bổ sung |
| --- | --- | --- | --- |
| **XSS qua URL** | Link/DOM/navigation hoặc HTML có URL | Browser có thể thực thi script hoặc markup ngoài ý định | Scheme policy, HTML/DOM sink safety, CSP |
| **Open redirect** | HTTP `Location` hoặc client navigation | Đưa user tới đích ngoài chính sách | Origin/path allowlist, redirect chain review |
| **SSRF** | Backend HTTP client/fetcher | Server gửi request tới dịch vụ/tài nguyên không được phép | Egress policy, DNS/IP/redirect checks, network isolation |
| **Path traversal** | Route/file resolver | Truy cập file/tài nguyên sai phạm vi | ID/schema/authorization, filesystem constraints |
| **BOLA/IDOR** | Handler tài nguyên | User đọc/sửa object không thuộc quyền | Subject/action/resource authorization |

Một URL được HTML-escape đúng vẫn có thể là **SSRF** nếu backend fetch URL đó và bị điều hướng tới mạng nội bộ. Ngược lại, một URL external HTTPS đã được allowlist cho link ngoài có thể không có XSS nhưng vẫn dẫn tới một trang do đối tác kiểm soát. Ranh giới phải được đánh giá theo **hành động thực sự**, không gọi mọi vấn đề URL là XSS.

## 19. Authentication và authorization không được suy từ hình dạng URL

Giả sử backend tạo link:

```text
/orders/ORD-123
```

Mã đơn đúng regex và URL được encode đúng chỉ chứng minh **định dạng**. Nó không chứng minh người đang đọc link có quyền xem `ORD-123`.

Cần:
1. Xác minh principal từ session/token server.
2. Đối chiếu tenant/owner/ACL với order thực tế.
3. Kiểm tra action: xem, sửa, tải hóa đơn hay chia sẻ.
4. Đảm bảo resource URL/ID không tiết lộ nội dung trái quyền.
5. Cân nhắc token được đưa vào query string: URL có thể đi vào lịch sử, log, referer và công cụ analytics.
6. Đặt TTL/scope cho signed URL và giới hạn người nhận theo chính sách.
7. Không truyền secret hệ thống trong URL cho client.

**URL encoding không mã hóa bảo mật và không giữ bí mật.** Một token nằm trong query dù percent-encoded vẫn có thể bị nhìn thấy/ghi log sau decode. Ưu tiên cơ chế session/authorization hoặc signed URL hẹp, khi nghiệp vụ cần.

## 20. CSP, Trusted Types và những lớp bổ sung

Một ứng dụng nên dùng output encoding và DOM API an toàn làm phòng vệ chính. Có thể bổ sung:

- **Content Security Policy (CSP):** giảm một số con đường thực thi script hoặc tải tài nguyên ngoài chính sách. Tác dụng phụ thuộc directives, nonce/hash, chế độ triển khai và browser.
- **Trusted Types:** giúp giới hạn thao tác với một số DOM injection sinks ở browser hỗ trợ, đặc biệt khi kết hợp chính sách phù hợp.
- **Referrer-Policy:** hạn chế thông tin URL bị đưa qua `Referer` trong các bối cảnh nhất định.
- **`rel="noopener noreferrer"`:** giảm tương tác nguy hiểm khi mở link ở tab mới và hạn chế referrer theo cấu hình.
- **Asset allowlist và upload isolation:** tách nội dung user-uploaded khỏi origin ứng dụng có session nhạy cảm.

Đây là **defense in depth**. Không nên dùng CSP hay Trusted Types làm lý do truyền `javascript:` tùy ý vào `href`, hoặc bỏ kiểm soát URL/HTML context tại nguồn.

## 21. Unit tests cho URL component encoding

Một bộ test cần chứng minh **ký tự đặc biệt vẫn là dữ liệu**, không trở thành tham số mới.

### 21.1. Node.js: kiểm tra query serialization

```javascript
import test from "node:test";
import assert from "node:assert/strict";

function buildSearchPath(keyword) {
  if (typeof keyword !== "string" || keyword.length > 120) {
    throw new TypeError("Invalid keyword");
  }
  const url = new URL("/search", "https://app.example.com");
  url.searchParams.set("q", keyword);
  url.searchParams.set("lang", "vi");
  return url.pathname + url.search;
}

test("query characters remain in one parameter", () => {
  const raw = "bàn học &role=admin#section";
  const path = buildSearchPath(raw);
  const url = new URL(path, "https://app.example.com");

  assert.equal(url.searchParams.get("q"), raw);
  assert.equal(url.searchParams.get("role"), null);
  assert.equal(url.searchParams.get("lang"), "vi");
  assert.equal(url.hash, "");
});

test("search query is not a nested URL grammar", () => {
  const raw = "a?x=1&y=2";
  const url = new URL(
    buildSearchPath(raw),
    "https://app.example.com"
  );

  assert.equal(url.searchParams.get("q"), raw);
  assert.equal([...url.searchParams.keys()].length, 2);
});

test("invalid input is rejected", () => {
  assert.throws(() => buildSearchPath(null), TypeError);
  assert.throws(() => buildSearchPath("x".repeat(121)), TypeError);
});
```

Các test trên kiểm tra **query encoding** và validation kiểu/độ dài. Chúng không chứng minh URL đó có quyền truy cập tài nguyên hay không có XSS khi đưa vào HTML context khác.

### 21.2. Test scheme/origin allowlist

Với hàm `parseApprovedDocUrl` ở mục 8:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("accepts only the approved HTTPS origin", () => {
  assert.equal(
    parseApprovedDocUrl("https://docs.example.com/guide?q=1"),
    "https://docs.example.com/guide?q=1"
  );
});

test("rejects disallowed schemes and origins", () => {
  const cases = [
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///etc/passwd",
    "https://docs.example.com.evil.test/page",
    "https://docs.example.com@other.example/page",
    "http://docs.example.com/page",
    "https://docs.example.com:444/page",
    "//docs.example.com/relative",
    "/relative",
  ];

  for (const url of cases) {
    assert.throws(() => parseApprovedDocUrl(url));
  }
});
```

Test nên dùng **chính URL parser và allowlist của môi trường ứng dụng**. Các chuỗi `example.com` trong bài là tên miền minh họa, không phải website đáng tin mặc định.

### 21.3. Path ID và canonicalization

Kiểm thử thêm:
- Product ID hợp lệ, giá trị rỗng, quá dài, số/ký tự ngoài schema.
- Giá trị `.` hoặc `..` khi router nhận segment từ nguồn ngoài.
- Encoded slash, encoded question mark và các chuỗi có percent dấu `%`.
- URL relative hoặc network-path reference.
- Hostname viết hoa, default port và userinfo.
- Query parameters trùng key và cách framework thực sự parse.

Không cần cố tạo một danh sách payload XSS dài vô hạn. **Test theo các ranh giới parser cụ thể** và kiểm tra thuộc tính sau parse giúp đánh giá đúng mục đích hơn.

## 22. Integration tests: từ dữ liệu tới browser thực tế

Unit test URL encoder không chứng minh toàn bộ hệ thống an toàn. Cần kiểm thử đúng **sink thực tế**.

### 22.1. HTML rendering

Với template HTML có link tìm kiếm:
1. Truyền từ khóa có `&`, dấu nháy, khoảng trắng, `<`, `>`.
2. Render template trên server.
3. Parse HTML bằng browser/HTML parser phù hợp.
4. Xác minh có **một thẻ anchor dự kiến**, không xuất hiện thuộc tính event handler do input tạo.
5. Kiểm tra `anchor.href` được resolve về URL mong đợi.
6. Parse `URL(anchor.href)` rồi kiểm tra đúng `q` và các key do ứng dụng tạo.
7. Kiểm tra nhãn bằng `textContent`, không để dữ liệu trở thành HTML mới.

### 22.2. URL do người dùng lưu

Với link do người dùng cấu hình:
1. Chỉ nhận scheme/host theo policy.
2. Từ chối `javascript:`, `data:` và URL có origin không được phép.
3. Kiểm tra host gần giống/chuỗi userinfo và URL có ký tự chuẩn hóa.
4. Kiểm tra mọi đường render: trang chính, email preview, PDF generation, CMS và mobile webview nếu có.
5. Xác minh policy khi lấy URL từ database/queue/webhook ở thời điểm sử dụng, không chỉ thời điểm lưu.
6. Kiểm tra click/navigation và `target`/`rel` của link ngoài.

### 22.3. Redirects và resource loading

Kiểm thử:
- `next` cùng origin và nằm trong path allowlist.
- `next` cross-origin, network-path, relative path chưa được phép.
- Chuỗi redirect từ route nội bộ dẫn tới external site.
- Form action/iframe/script/link CDN không nhận URL ngoài allowlist.
- Query string chứa token không rò qua `Referer`, logs hoặc analytics theo chính sách.
- Backend fetch URL thực hiện kiểm soát SSRF riêng nếu có.

### 22.4. Client-side DOM và fragments

Kiểm tra `location.search`, `location.hash`, storage, `postMessage` và dữ liệu từ backend được đưa vào những sink nào. Đặc biệt tìm:
- `innerHTML` hoặc `outerHTML`.
- `document.write` hoặc HTML string concatenation.
- `setAttribute("href", ...)` hoặc property `href` không qua URL policy.
- `window.location`/`location.assign` dựa trên URL ngoài.
- Inline event handlers, `srcdoc`, CSS string và dynamic script source.

**Mục tiêu là kiểm tra data flow**, không chỉ tìm một đoạn mã có từ khóa `encodeURIComponent` rồi kết luận an toàn.

## 23. Ma trận kiểm thử tổng hợp

| Tình huống | Ranh giới | Kỳ vọng |
| --- | --- | --- |
| `q=hello world` | Query value encoding | Dữ liệu đúng sau decode |
| `q=a&role=admin` | Query structure | Không xuất hiện tham số `role` ngoài ý định |
| `q=part#2` | Query vs fragment | Dấu `#` thuộc dữ liệu `q` |
| `q` chứa dấu nháy | HTML attribute context | Không tạo thuộc tính HTML khác |
| URL trọn vẹn `javascript:...` | Scheme policy | Từ chối |
| URL `data:text/html,...` | Scheme policy | Từ chối theo link policy |
| URL `https://docs.example.com.evil.test` | Origin allowlist | Từ chối |
| URL có `@` userinfo | Host parsing | Không đánh giá host bằng mắt/split |
| URL network-path `//evil.test` | Relative resolution | Không coi là path nội bộ |
| URL `http:` khi policy HTTPS-only | Scheme | Từ chối |
| URL đúng scheme nhưng sai port | Origin | Từ chối nếu không được phép |
| Đường dẫn `/orders/ORD-42` | Authorization | User không có quyền không đọc được |
| User upload link ảnh ngoài policy | Resource loading | Từ chối hoặc thay bằng asset ID nội bộ |
| Dynamic `script[src]` | Code loading | Không cho user chọn script source |
| Dynamic `srcset` | Nested grammar | Tạo từ asset list đã validate |
| URL trong CSS `url(...)` | CSS + URL | Không nội suy raw string |
| URL trong JavaScript source | JS + HTML context | Không nhúng raw input vào script |
| Fragment từ `location.hash` | DOM sink | Không đưa vào `innerHTML` |
| Query được encode hai lần | Canonicalization | Không đổi nghĩa do decode nhiều tầng |
| URL từ DB/queue | Second-order injection | Kiểm tra tại nơi sử dụng |
| Link ngoài mở tab mới | Tab isolation | `noopener` theo policy |
| CSP được bật | Defense in depth | Vẫn cần URL policy và output encoding |
| Redirect ngoài whitelist | Open redirect | Từ chối |
| Server fetch URL chưa tin cậy | SSRF | Có network-level destination policy riêng |
| HTML đã encode đúng nhưng URL sai scheme | URL semantics | Vẫn phải từ chối |

## 24. Những anti-patterns phổ biến và cách thay thế

| Anti-pattern | Sai ở đâu? | Cách thay thế |
| --- | --- | --- |
| Nối `"?q=" + rawValue` | Raw value có thể chèn `&`, `#` | `URLSearchParams.set("q", value)` |
| Dùng `encodeURI` cho query value | Không encode một số delimiter | `encodeURIComponent` hoặc URL builder |
| Dùng `encodeURIComponent` lên toàn bộ URL | Phá cấu trúc URL nhưng không áp policy | Parse URL, allowlist, encode riêng từng component |
| Chỉ HTML-escape raw external URL | Không cấm scheme `javascript:` | URL parser + scheme/origin policy |
| Dùng regex `startsWith` cho trusted host | Chấp nhận host giả prefix | So sánh `URL.origin`/`hostname` chuẩn |
| Ghép `innerHTML` để tạo link | Mở lại HTML parsing | `createElement` + `textContent` + validated `href` |
| Gọi `htmlEscape` trước khi gán DOM `href` | Dùng nhầm encoder | Gán URL đã kiểm tra trực tiếp cho property |
| Chèn URL vào inline `<script>` string | Kết hợp JS/HTML parsing | Dùng DOM/API/JSON serializer đúng context |
| Đưa raw URL vào CSS `url(...)` | CSS grammar độc lập | Asset ID/class allowlist |
| Dùng bộ lọc Jinja2 `safe` để bỏ escaping cho URL | Tắt HTML escaping | Giữ autoescape và URL policy |
| Cho `next` là URL tùy ý | Open redirect | Same-origin + path allowlist |
| Chỉ encode URL token/secret | Không giữ bí mật | Không đặt token đặc quyền trong URL; dùng scope/TTL |
| Kiểm tra một dạng rồi decode lại | Validation/consumer hiểu khác | Một pipeline parse/validate/serialize thống nhất |
| Chỉ dựa vào CSP | CSP có phạm vi và giới hạn | Encoding + policy + DOM safety |

## 25. Tình huống vận dụng: trang sản phẩm và chia sẻ liên kết

Một ứng dụng bán hàng có ba chức năng:

1. Người dùng tìm kiếm từ khóa, browser tạo link `/search?q=...`.
2. Người bán điền một URL tài liệu sản phẩm ngoài, hiển thị trong `href`.
3. Người dùng chia sẻ link sản phẩm chứa `productId`, được đưa vào email HTML.

### 25.1. Thiết kế có rủi ro

```javascript
// A: Query thô có thể đổi cấu trúc URL.
const searchHref = "/search?q=" + keyword;

// B: Raw URL có thể chọn scheme và origin tùy ý.
const docHref = sellerProvidedUrl;

// C: HTML string có hai vùng chưa tin cậy.
emailHtml =
  '<a href="/products/' + productId + '">' + productName + "</a>";
```

Bài toán không thể sửa bằng cách “HTML-escape mọi string” hoặc “encodeURIComponent toàn bộ HTML”. Ba trường hợp yêu cầu **ba hợp đồng dữ liệu**.

### 25.2. Thiết kế phù hợp hơn

**Chức năng A — tìm kiếm:**

```javascript
const u = new URL("/search", "https://shop.example.com");
u.searchParams.set("q", keyword);
const searchHref = u.pathname + u.search;
```

**Chức năng B — tài liệu ngoài:**

```javascript
const docHref = parseApprovedDocUrl(sellerProvidedUrl);
// Chính sách minh họa chỉ cho https://docs.example.com.
```

**Chức năng C — email HTML:**

```python
from html import escape
from urllib.parse import quote

def product_link_html(product_id: str, product_name: str) -> str:
    if not product_id.isascii() or not product_id.isalnum():
        raise ValueError("Invalid product ID")

    href = "/products/" + quote(product_id, safe="")
    return (
        '<a href="' + escape(href, quote=True) + '">'
        + escape(product_name, quote=True)
        + "</a>"
    )
```

Trong sản phẩm thật, email thường cần **absolute HTTPS URL** với origin do server cấu hình và nên tạo bằng template HTML autoescape thay vì nối chuỗi. Ví dụ trên tập trung vào việc tách **URL segment encoding**, **HTML attribute escaping** và **HTML text escaping**. `product_id` vẫn phải được kiểm tra quyền/nguồn dữ liệu; tên sản phẩm cần escaping khi đưa vào HTML.

### 25.3. Các lớp bảo vệ ngoài encoding

- Người bán có quyền sửa URL tài liệu của sản phẩm này không?
- URL tài liệu được lưu có cần kiểm tra lại tại thời điểm render không?
- Tài liệu có thể chuyển hướng sang site khác không? Policy nào áp dụng?
- Ảnh upload hoặc tài liệu từ bên ngoài có được hiển thị trên origin có session không?
- Email có gửi đúng người nhận, không lộ token hoặc dữ liệu tài chính?
- Mẫu HTML/email do developer kiểm soát hay do người bán tự chỉnh sửa?
- Cache và log có ghi URL chứa dữ liệu riêng tư không?
- SPA có đọc query/fragment rồi đặt vào `innerHTML` không?

**URL context encoding là một ranh giới quan trọng của XSS/HTML injection, nhưng không tự giải quyết toàn bộ an toàn dữ liệu và nguồn tài nguyên.**

## 26. Câu hỏi tự đánh giá

1. Vì sao `encodeURIComponent(keyword)` có thể phù hợp cho query value nhưng **không phải** phép xác minh một URL trọn vẹn?
2. Nếu template tự HTML-escape `href`, tại sao vẫn phải từ chối `javascript:`?
3. Điều gì xảy ra nếu người dùng gửi query value chứa `&role=admin` nhưng code nối trực tiếp vào URL?
4. Vì sao `URLSearchParams` có thể tạo `+` thay vì `%20` cho dấu cách, và điều đó ảnh hưởng gì tới chữ ký URL?
5. Trong `<a href="{{ url }}">`, bước nào chịu trách nhiệm URL policy, bước nào chịu trách nhiệm HTML attribute escaping?
6. Vì sao `a.href = rawUrl` tránh được một lớp HTML parsing nhưng vẫn cần validation?
7. `srcset` và `srcdoc` khác nhau thế nào về ngôn ngữ đích?
8. Với URL `https://trusted.example@outside.example`, host thực tế được xác định bằng cách nào?
9. Vì sao route `/orders/ORD-42` được encode hợp lệ không chứng minh người gọi có quyền xem hóa đơn?
10. Nếu backend fetch URL đã được HTML-escape, tại sao vẫn có thể gặp SSRF?
11. Vì sao kiểm tra raw URL bằng `startsWith` kém an toàn hơn parse rồi so sánh origin?
12. Nếu một chuỗi đã được percent-encode, việc decode thêm một lần ở middleware khác có thể gây lệch hợp đồng ra sao?
13. Khi đưa URL vào JavaScript source trong `<script>`, tại sao `JSON.stringify` đơn lẻ cần được xem xét thêm về HTML parser?
14. Vì sao output encoding không thể giữ bí mật cho một token đã được đưa vào query string?

## 27. Checklist code review

Khi review bất kỳ tính năng nào dùng URL từ nguồn không tin cậy, kiểm tra:

1. **Nguồn dữ liệu:** request, query, fragment, CMS, database, webhook, upload, LLM output?
2. **Dữ liệu là một component hay cả URL?** Có bị nhầm hai hợp đồng không?
3. **URL builder:** có dùng `URL`/`URLSearchParams`, `quote`/`urlencode` hoặc API cấu trúc tương đương?
4. **Scheme:** đã allowlist, từ chối scheme thực thi hoặc scheme ngoài nhu cầu chưa?
5. **Origin/host/port:** đã so sánh sau parse, không dùng prefix string không?
6. **Relative URL:** xử lý `//host` và resolution theo base rõ ràng chưa?
7. **Path:** validate segment, special path, router normalization và quyền tài nguyên?
8. **HTML source:** URL đặt trong thuộc tính được quote và autoescape đúng không?
9. **DOM:** tạo node bằng API an toàn thay vì `innerHTML` không?
10. **Attribute semantics:** `href`, `src`, `action`, `srcset`, `srcdoc` và resource types có policy riêng không?
11. **JS/CSS source:** có tránh nội suy raw URL vào source code và style string không?
12. **Canonicalization:** parser/serializer/consumer có cùng hiểu một URL, không decode tùy tiện nhiều lần?
13. **URLs từ storage:** có được kiểm tra tại thời điểm dùng, kể cả second-order flow?
14. **Redirect:** có origin/path allowlist và xem xét redirect chain không?
15. **Server-side fetch:** có SSRF policy riêng về DNS/IP/redirect/network egress không?
16. **Authorization:** principal có quyền với document/order/image/signed URL không?
17. **Secret hygiene:** có token hoặc dữ liệu nhạy cảm nằm trong URL/log/referer không?
18. **Output:** CSP, Trusted Types, `rel=noopener` và upload isolation được áp dụng khi phù hợp?
19. **Testing:** có unit tests query serialization, URL policy và integration tests trong browser?
20. **Phiên bản môi trường:** URL parser, framework serializer và browser target đã được test như production chưa?

Một review đạt yêu cầu phải trả lời được: **ai quyết định cấu trúc URL, ai quyết định đích URL và parser nào sẽ đọc giá trị đó tiếp theo?**

## 28. Tổng kết

**URL context encoding** giữ dữ liệu không đáng tin cậy ở đúng vị trí **path segment, query value hoặc fragment** bằng percent-encoding/URL builder. Khi URL được nhúng vào HTML source, áp dụng thêm **HTML attribute escaping**; khi dùng DOM, ưu tiên **property assignment trên giá trị URL đã validate**. Không trộn encoder của URL, HTML, JavaScript và CSS vì mỗi parser có ngữ nghĩa riêng.

**Encoding không phải validation.** Một URL có scheme `javascript:` hoặc đích nằm ngoài chính sách có thể vẫn là một chuỗi HTML attribute được escape hoàn hảo; nó vẫn không phù hợp để đưa vào một link hoặc hành động điều hướng. Dùng URL parser, **allowlist scheme/origin/path**, rồi chỉ sử dụng giá trị đã chuẩn hóa. Với ảnh, form, iframe, script, `srcset` và CSS URL, cần policy theo **sink chính xác**.

Cuối cùng, **URL encoding cũng không phải authorization hay cơ chế giữ secret**. Một link được tạo an toàn vẫn có thể dẫn đến tài nguyên của người khác nếu backend thiếu kiểm tra quyền; một token percent-encoded vẫn có thể bị lộ trong URL. Kết hợp **context-specific encoding, destination validation, dữ liệu tối thiểu, authorization và kiểm thử parser-to-sink** để phòng chống XSS và HTML injection trong thực tế.

Câu hỏi quan trọng nhất khi review: **“Giá trị này đã được xử lý đúng như *một thành phần URL*, đã được cho phép như *một đích điều hướng*, và đã được escape đúng ở *ngữ cảnh bao ngoài* hay chưa?”**
