# URL redirect — nguồn dữ liệu không tin cậy và ranh giới điều hướng

> **Chương:** Nguồn dữ liệu không tin cậy  
> **Chủ đề:** URL redirect  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện URL chuyển hướng đến từ tham số HTTP, cookie, form, header, tệp cấu hình, cơ sở dữ liệu và dịch vụ bên ngoài là **dữ liệu cần xác minh nguồn và quyền kiểm soát**.
2. Phân tích điểm ứng dụng biến một URL thành hành động điều hướng qua HTTP `Location`, `window.location`, liên kết HTML hoặc công cụ HTTP có theo redirect.
3. Giải thích **open redirect** và mối liên hệ của nó với phishing, lộ thông tin, luồng đăng nhập, XSS, SSRF và các chuỗi khai thác injection.
4. Thiết kế điều hướng an toàn bằng **định danh đích cố định**, URL nội bộ được kiểm soát và **allowlist chính xác** cho đích bên ngoài thực sự cần thiết.
5. Kiểm thử các trường hợp URL dễ gây nhầm lẫn như `//host`, userinfo `@`, scheme không an toàn, encoding nhiều lớp và redirect nhiều chặng.

## 1. URL redirect là gì?

**Redirect** là hành vi đưa trình duyệt hoặc một HTTP client từ địa chỉ hiện tại sang địa chỉ khác. Redirect thường xuất hiện trong đăng nhập, thanh toán, xác minh email, thay đổi đường dẫn, rút gọn liên kết và tích hợp ứng dụng khác.

Hai cơ chế phổ biến là:

- **Redirect phía server:** server trả về HTTP 3xx kèm header `Location` để client điều hướng sang một URL khác.
- **Redirect phía client:** JavaScript đặt `window.location.href`, gọi `location.assign()`, hoặc trình duyệt điều hướng khi người dùng kích hoạt liên kết.

Ví dụ một luồng hợp lệ:

```text
GET /login?next=/dashboard
    ↓
Người dùng đăng nhập thành công
    ↓
HTTP/1.1 303 See Other
Location: /dashboard
    ↓
Trình duyệt mở /dashboard
```

Giá trị `next` có thể mang một URL hoặc một đường dẫn. Nó trở thành **nguồn dữ liệu không tin cậy** khi người gọi, trang bên ngoài, email, webhook hay thành phần ít quyền có thể sửa được. Đó là lý do cần đánh giá nó **trước khi ứng dụng quyết định đích điều hướng**.

Điều cần phân biệt: **redirect không tự nó là injection**. Một URL chuyển hướng do ứng dụng kiểm soát có thể hoàn toàn hợp lệ. Lỗ hổng **open redirect** xảy ra khi tác nhân có thể điều khiển đích chuyển hướng vượt chính sách của ứng dụng. Nó có thể hỗ trợ hoặc kết hợp với injection, nhưng không được mặc nhiên xếp mọi open redirect thành SQL injection, XSS hay command injection.

## 2. Nguồn URL redirect đến từ đâu?

URL có thể được đưa vào ứng dụng qua nhiều kênh, không chỉ qua ô nhập liệu.

| Nguồn (*source*) | Ví dụ | Ai có thể ảnh hưởng? |
| --- | --- | --- |
| Query string | `/login?next=/orders`; `/go?url=...` | Người tạo URL, người truy cập, đường dẫn được chia sẻ |
| Form / JSON body | Trường `returnUrl` sau thao tác đăng nhập hoặc thanh toán | Client, script frontend, bên gọi API |
| Cookie / session state | `postLoginRedirect` | Người dùng, script trình duyệt, thành phần quản lý session tùy thiết kế |
| Header từ request | `Referer`, `Origin` hoặc header tùy biến dùng để chọn điểm quay về | Client hoặc proxy trung gian; không xem là quyền quyết định redirect |
| Database / queue | Bản ghi liên kết, deep link, đường dẫn callback do người dùng tạo | Người ghi bản ghi, hệ thống đồng bộ, đối tác |
| Tệp cấu hình / environment | `RETURN_URL`, `PARTNER_URL` | Người vận hành, CI/CD, tệp cấu hình, tiến trình cha |
| Hệ thống thứ ba | `Location` từ một URL vừa truy xuất, callback từ đối tác | Server bên ngoài, tài khoản vận hành đối tác, nội dung response |
| Tài liệu/web dùng trong hệ AI | Văn bản hoặc URL gợi ý “mở liên kết này” | Tác giả tài liệu/trang, nguồn được truy xuất |

**Ranh giới tin cậy phụ thuộc khả năng điều khiển thực tế.** Tham số URL trong request là nguồn tin cậy thấp ngay cả khi ban đầu do ứng dụng tạo. Ngược lại, một URL tĩnh đóng gói trong mã đã được kiểm soát không tự trở thành đầu vào độc hại.

Một URL được lưu trong database hoặc environment **không tự động đáng tin hơn**: phải biết ai có quyền ghi và có bước xác thực nào khi giá trị đi vào.

## 3. Source → xử lý → sink: khi nào URL có thể gây hại?

Trong phân tích injection, **sink** là điểm dữ liệu được diễn giải để thực hiện một hành động. Với redirect, các sink tiêu biểu gồm:

| Sink | Cách URL ảnh hưởng đến hành vi | Rủi ro chính |
| --- | --- | --- |
| Header `Location` của HTTP 3xx | Trình duyệt nhận địa chỉ điều hướng | Open redirect, phishing, chuyển hướng khỏi domain tin cậy |
| `window.location.assign` / `window.location.href` | Script chọn điểm điều hướng | Open redirect; tùy API/ngữ cảnh có nguy cơ xử lý scheme nguy hiểm |
| Thuộc tính `href` / một trình dựng HTML | Trình duyệt diễn giải liên kết | Liên kết nguy hiểm, HTML/DOM XSS nếu xử lý sai |
| HTTP client theo redirect | Backend truy cập URL do response khác chỉ tới | SSRF, đi tới vùng mạng hoặc địa chỉ ngoài chính sách |
| Template/SQL/shell dùng chuỗi URL | Ứng dụng ghép URL vào biểu thức khác | Injection tương ứng với bộ diễn giải đích |
| Trợ lý AI có công cụ duyệt web/gửi dữ liệu | Nội dung bên ngoài yêu cầu mở URL hoặc chuyển dữ liệu | Prompt injection hoặc chuyển dữ liệu ngoài dự kiến |

```mermaid
flowchart TD
    A[URL/đích chuyển hướng từ nguồn không tin cậy] --> B[Ứng dụng tiếp nhận]
    B --> C{Kiểm tra mục đích, quyền và đích?}
    C -->|Không hoặc kiểm tra chuỗi yếu| D[Location / DOM / HTTP client]
    D --> E[Điều hướng ngoài phạm vi hoặc sink khác]
    C -->|Ánh xạ sang đích cho phép| F[URL do ứng dụng quyết định]
    F --> G[Điều hướng theo chính sách]
```

Một điểm quan trọng: URL có thể được **diễn giải nhiều lần** bởi các lớp khác nhau (framework, proxy, trình duyệt, thư viện HTTP). So sánh chuỗi ký tự ở một lớp chưa chắc phản ánh chính xác URL sẽ được client sử dụng.

## 4. Open redirect: ví dụ và hậu quả

### 4.1. Ví dụ có lỗ hổng

```python
# Flask — ví dụ không an toàn.
from flask import redirect, request

@app.get("/continue-unsafe")
def continue_unsafe():
    target = request.args.get("next", "/dashboard")
    return redirect(target)
```

Một người có thể tạo đường dẫn dạng:

```text
https://app.example/continue-unsafe?next=https%3A%2F%2Fevil.example%2Fsign-in
```

Trình duyệt ban đầu truy cập `app.example`, nhưng sau đó được điều hướng tới `evil.example`, là domain khác. Kẻ xấu có thể lợi dụng uy tín của URL ban đầu để dẫn người dùng đến trang giả mạo.

**Rủi ro phụ thuộc ngữ cảnh**, có thể gồm:

- **Phishing:** liên kết nhìn như bắt đầu từ domain hợp lệ nhưng đích cuối nằm bên ngoài.
- **Lạm dụng luồng đăng nhập:** tham số quay về hoặc callback bị điều khiển có thể làm người dùng đến sai trang, gây nhầm lẫn về phiên và phạm vi tin cậy.
- **Rò rỉ dữ liệu khi thiết kế sai:** dữ liệu nhạy cảm vô tình nằm trong URL, query, referrer hoặc kết quả callback có thể bị chuyển tới nơi không được phép. Không phải mọi redirect đều tự tiết lộ cookie hay token.
- **Chuỗi khai thác với kiểm soát khác:** backend có thể bị dẫn qua một open redirect để truy cập đích mà bộ lọc SSRF ban đầu không dự kiến; liên kết được nhúng sai vào HTML có thể hỗ trợ XSS.
- **Giảm khả năng đánh giá rủi ro của người dùng:** URL hợp lệ ở bước đầu làm che khuất domain đích cuối.

### 4.2. Open redirect khác gì injection?

| Tình huống | Cách phân loại phù hợp |
| --- | --- |
| Tham số `next` đưa trình duyệt từ domain hợp lệ sang domain ngoài ý muốn | **Open redirect** do thiếu kiểm soát đích |
| Chuỗi `next` được nối vào HTML và trình duyệt hiểu thành mã | **XSS** do xử lý đầu ra sai |
| URL được nối thành một shell command | **OS command injection** nếu cú pháp shell bị điều khiển |
| URL được nối thành biểu thức SQL/LDAP/XPath | **Injection** của bộ phân tích truy vấn tương ứng nếu ngữ nghĩa bị thay đổi |
| HTTP client theo chuỗi redirect tới tài nguyên mạng nội bộ | Có thể là **SSRF** hoặc bypass kiểm soát mạng |
| Nội dung trang bên ngoài yêu cầu trợ lý AI thay nhiệm vụ và mở một URL có tham số chứa dữ liệu nhạy cảm | Có thể là **prompt injection** dẫn đến phát tán dữ liệu |

Vì vậy, khi rà soát lỗ hổng, hãy chỉ ra chính xác **ai kiểm soát URL, thành phần nào diễn giải nó và hành vi không mong muốn nào xảy ra**.

## 5. Cấu trúc URL: chi tiết dễ gây nhầm lẫn

Một URL web thường có dạng:

```text
https://user:pass@docs.example:443/guides/start?lang=vi#overview
└─scheme─┘ └userinfo┘ └──host──┘port └─path──┘ └query┘ └fragment┘
```

Thành phần **scheme**, **hostname**, **port**, **userinfo**, **path**, **query** và **fragment** có ý nghĩa khác nhau. Trong trình duyệt, fragment không được gửi trong request HTTP tới server, nhưng vẫn thuộc URL phía client.

Các chuỗi dưới đây thường khiến cách kiểm tra URL bằng `startswith`, `endswith` hoặc biểu thức chính quy đơn giản bị sai:

| Giá trị đầu vào | Điều cần chú ý |
| --- | --- |
| `https://trusted.example.evil.example/login` | Host thực tế là `trusted.example.evil.example`, không phải `trusted.example` |
| `https://trusted.example@evil.example/login` | `trusted.example` nằm ở phần userinfo; host là `evil.example` |
| `//evil.example/path` | URL **scheme-relative** có thể dẫn đến host ngoài ý muốn |
| `https://evil.example/` | Đích ngoài rõ ràng nếu chính sách chỉ cho phép nội bộ |
| `javascript:alert(1)` | Scheme không phải HTTP(S); nguy hiểm khi đặt vào một số context của trình duyệt |
| `data:text/html,...` | Có thể tạo nội dung do URL cung cấp; không nên coi như đường dẫn nội bộ |
| `/%2f%2fevil.example` | Cần xét bước decode và cách tầng sau xử lý; không được suy luận từ chuỗi hiển thị |
| `\evil.example` hoặc `///evil.example` | Dấu gạch chéo ngược hoặc cách viết nhiều slash có thể được parser/client diễn giải khác nhau |
| `https://trusted.example:8443/` | Host trùng nhưng **port** và origin khác chính sách 443 nếu chưa cho phép |
| `https://trυsted.example/` | Ký tự Unicode giống nhau về hình thức có thể là hostname khác; cần xét IDNA/homograph |

Ví dụ `trυsted` sử dụng một ký tự Unicode trông tương tự chữ Latin. Nhìn bằng mắt hoặc so sánh chuỗi sau khi tự xử lý có thể tạo nhầm lẫn. Với đích ngoài, cần chuẩn hóa theo đúng parser và chính sách hostname/IDNA của ứng dụng.

**Không nên “sửa” URL tùy ý bằng một loạt thao tác replace hoặc decode lặp lại** rồi giả định đã an toàn. Hãy xác định một biểu diễn chuẩn, kiểm tra URL bằng parser phù hợp với client cuối và áp dụng allowlist theo thành phần có ý nghĩa bảo mật. Trong trường hợp không cần URL tự do, thiết kế không nhận URL tùy ý thường đơn giản và đáng tin hơn.

## 6. Phòng vệ ưu tiên: dùng định danh đích, không nhận URL tự do

Khi mục tiêu chỉ là quay về một trang đã biết trong ứng dụng, API có thể nhận **khóa lựa chọn**, không nhận URL.

### Ví dụ Flask

```python
from flask import abort, redirect, request, url_for

# Danh sách lựa chọn thuộc quyền ứng dụng.
DESTINATIONS = {
    "dashboard": "dashboard",
    "orders": "orders_index",
    "profile": "profile_page",
}

@app.get("/continue")
def continue_safe():
    key = request.args.get("next", "dashboard")
    endpoint = DESTINATIONS.get(key)
    if endpoint is None:
        abort(400, description="Điểm điều hướng không hợp lệ")

    # Flask xây dựng URL từ endpoint có sẵn phía server.
    return redirect(url_for(endpoint), code=303)
```

Giả định các endpoint `dashboard`, `orders_index` và `profile_page` đã được định nghĩa trong ứng dụng. Ví dụ tập trung vào cách chọn đích an toàn; nó không thay thế kiểm tra xác thực/phân quyền trước khi hiển thị trang.

Các request:

```text
/continue?next=dashboard  -> /dashboard (theo cấu hình route)
/continue?next=orders     -> /orders    (theo cấu hình route)
/continue?next=https://evil.example -> HTTP 400
/continue?next=//evil.example       -> HTTP 400
```

Ưu điểm:

1. Người gọi chỉ chọn trong tập đích đã được ứng dụng phê duyệt.
2. Không cần tự phân tích các trường hợp URL tuyệt đối, userinfo, Unicode host hay scheme bất thường.
3. Có thể thay đổi đường dẫn route mà không đổi hợp đồng API.
4. Luồng đăng nhập có thể giữ hành vi mong muốn đồng thời tránh chuyển hướng sang domain tùy ý.

`303 See Other` thường phù hợp khi chuyển trang sau xử lý POST vì hướng trình duyệt tới thao tác GET. Chọn mã 302/303/307/308 phải dựa trên ngữ nghĩa HTTP của luồng, đặc biệt việc giữ hay đổi phương thức request; **mã 3xx không tự sửa open redirect**.

## 7. Nếu bắt buộc hỗ trợ URL bên ngoài

Một số ứng dụng cần chuyển người dùng đến trang đối tác: trang hỗ trợ, tài liệu, cổng thanh toán hoặc hệ thống liên kết. Khi đó, ưu tiên **bảng ánh xạ các URL tĩnh**:

```python
from flask import abort, redirect, request

PARTNER_URLS = {
    "docs": "https://docs.example/guide",
    "support": "https://support.example/help",
}

@app.get("/external")
def open_partner():
    key = request.args.get("destination", "")
    target = PARTNER_URLS.get(key)
    if target is None:
        abort(400)
    return redirect(target, code=303)
```

Nếu có yêu cầu thực tế phải nhận URL bên ngoài động, chính sách nên **kiểm tra các thành phần đã parse**: scheme, hostname chuẩn hóa, port, userinfo, đường dẫn/quyền ứng dụng và đích mà client sẽ xử lý. Một mẫu kiểm tra ban đầu:

```python
from urllib.parse import urlsplit

ALLOWED_HOSTS = {"docs.example", "support.example"}

def accepted_external_url(raw: str) -> bool:
    if not isinstance(raw, str) or not raw:
        return False

    # Từ chối control chars và backslash, tránh sự khác biệt parser/client.
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        return False
    if "\\" in raw:
        return False

    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError:
        return False

    if parts.scheme != "https":
        return False
    if parts.hostname not in ALLOWED_HOSTS:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    if port not in (None, 443):
        return False

    return True
```

**Giới hạn của ví dụ:** đây là minh họa kiểm tra thành phần URL dành cho yêu cầu đơn giản, **không phải thư viện xác thực URL dùng lại cho mọi ứng dụng**. Nếu hỗ trợ host Unicode, IDNA, subdomain động, URL encoding phức tạp hoặc nhiều parser, cần chuẩn hóa và kiểm tra nhất quán với thư viện HTTP/trình duyệt thực tế. Với đường dẫn nhạy cảm, phải ràng buộc cả path/query và quyền truy cập. Không gửi nguyên URL tới sink khác nếu sink đó cần kiểm soát bổ sung.

### Không dùng so khớp tiền tố host

```python
# Sai: chuỗi đứng đầu không chứng minh hostname hợp lệ.
if raw.startswith("https://trusted.example"):
    allow = True

# Cũng không đủ: tên host chỉ là một phần của URL.
if "trusted.example" in raw:
    allow = True
```

Khi yêu cầu cho phép toàn bộ các subdomain, phải kiểm tra **ranh giới nhãn DNS**, chẳng hạn `host == base` hoặc `host.endswith("." + base)`, sau khi chuẩn hóa tên miền phù hợp. Nhưng nên ưu tiên allowlist **hostname chính xác**, vì các subdomain có thể do những nhóm khác quản lý hoặc bị chiếm quyền.

## 8. Điều hướng phía client và XSS

Một ứng dụng frontend cũng có thể mắc open redirect:

```javascript
const params = new URLSearchParams(window.location.search);
const next = params.get("next") || "/dashboard";

// Dễ mắc open redirect nếu cho phép URL tùy ý.
window.location.assign(next);
```

Khi URL đến từ nguồn không tin cậy, **không truyền thẳng cho API điều hướng**. Nếu tính năng chỉ có vài đích, hãy ánh xạ khóa sang đường dẫn cố định:

```javascript
const DESTINATIONS = Object.freeze({
  dashboard: "/dashboard",
  orders: "/orders",
  profile: "/profile"
});

const key = new URLSearchParams(window.location.search).get("next") ?? "dashboard";

if (!Object.prototype.hasOwnProperty.call(DESTINATIONS, key)) {
  throw new Error("Điểm điều hướng không hợp lệ");
}

window.location.assign(DESTINATIONS[key]);
```

**XSS là một ngữ cảnh riêng cần kiểm tra**. Nếu lấy URL rồi đưa vào `innerHTML` để dựng thẻ liên kết, có thể tạo HTML injection/XSS. Khi cần dựng link:

```javascript
const a = document.createElement("a");
a.textContent = "Mở hướng dẫn";
a.href = "https://docs.example/guide"; // Đích cố định đã kiểm soát.
document.querySelector("#navigation").append(a);
```

Việc dùng DOM API tránh phải tự nối chuỗi HTML, nhưng **không tự khiến mọi giá trị gán vào `href` an toàn**. Vẫn phải giới hạn scheme và đích cho phép. `javascript:` hoặc các scheme khác không phù hợp với liên kết điều hướng thông thường phải bị từ chối. Khi mở tab mới bằng `target="_blank"`, nên đặt `rel="noopener noreferrer"` phù hợp để giảm rủi ro can thiệp cửa sổ hoặc lộ referrer.

## 9. Redirect trong luồng đăng nhập và OAuth/OIDC

Redirect thường xuất hiện ở những luồng có **phiên đăng nhập và dữ liệu nhạy cảm**. Vì vậy sai sót có thể có tác động lớn hơn một nút “quay về trang trước”.

### 9.1. Quay về sau đăng nhập

Nếu trang đăng nhập giữ `next` để quay về màn hình người dùng định xem, giá trị này nên là **định danh route** hoặc đường dẫn nội bộ đã được kiểm soát. Kiểm soát truy cập của trang đích vẫn phải diễn ra khi người dùng truy cập.

Không nên tin vào `Referer` như một bằng chứng người dùng được phép chuyển đến URL đó; nó là dữ liệu từ request và có thể bị thiếu hoặc thay đổi.

### 9.2. OAuth/OIDC `redirect_uri`

Trong OAuth/OIDC, `redirect_uri` là địa chỉ nơi authorization server chuyển response về cho client. Đây là thành phần quan trọng của giao thức và cần được **ràng buộc với URI đã đăng ký**, theo quy định của profile/giao thức đang dùng. Đối với ứng dụng web thông thường, thực hành an toàn là **so khớp chính xác** những URI đã khai báo, tránh wildcard rộng và quy tắc tiền tố dễ bị lách.

`state` giúp ràng buộc yêu cầu và response nhằm chống một số dạng tấn công nhầm phiên/CSRF; `nonce` và **PKCE** được sử dụng tùy luồng và loại client để tăng an toàn. **Chúng không thay cho xác thực `redirect_uri`**. Một callback URI trỏ đến endpoint open redirect có thể tạo ra những vấn đề tiếp theo tùy luồng giao thức và dữ liệu phản hồi.

Tránh đưa token hoặc bí mật vào query string của URL điều hướng. URL có thể xuất hiện trong lịch sử trình duyệt, log, công cụ phân tích hoặc chuỗi chia sẻ liên kết. Cần xử lý đúng hướng dẫn của giao thức về nơi đặt authorization code/token và giới hạn thông tin truyền qua redirect.

### 9.3. Đối tác thanh toán và callback

Không dùng sự kiện “người dùng đã được chuyển về `/payment/success`” làm bằng chứng thanh toán thành công. Backend phải xác minh trạng thái giao dịch bằng cơ chế tin cậy của nhà cung cấp, xác thực callback/webhook, ID giao dịch và quyền người dùng.

Một URL từ đối tác chỉ là dữ liệu hoặc điểm điều hướng; **quyền xác nhận hành động nghiệp vụ** phải nằm ở kiểm tra phía server.

## 10. Redirect chain và SSRF phía server

Khi backend lấy dữ liệu từ một URL, nhiều HTTP client có thể **tự theo redirect**. Chỉ kiểm tra URL ban đầu rồi cho phép tự theo mọi `Location` có thể khiến request đi tới host khác hoặc vùng mạng nhạy cảm.

```mermaid
flowchart LR
    A[Backend nhận URL ban đầu] --> B[Kiểm tra host ban đầu]
    B --> C[HTTP GET]
    C --> D[HTTP 302 Location: URL mới]
    D --> E{Có kiểm tra lại đích mới?}
    E -->|Không| F[Có thể vượt chính sách truy cập mạng]
    E -->|Có| G[Kiểm tra URL, DNS/IP, quyền egress]
    G --> H[Tiếp tục nếu đích hợp lệ]
```

Ví dụ minh họa với Python `requests`:

```python
import requests

response = requests.get(
    "https://docs.example/start",
    allow_redirects=False,
    timeout=5,
)

if response.is_redirect:
    next_location = response.headers.get("Location")
    # Không gọi tiếp theo 'next_location' trước khi kiểm tra nó.
```

Nếu nghiệp vụ cần theo nhiều bước, mỗi bước phải được kiểm tra lại, kể cả khi `Location` là URL tương đối. Ngoài hostname và scheme, mô hình SSRF thường cần xét **địa chỉ IP thực tế sau phân giải DNS**, IP private/loopback/link-local, DNS rebinding, proxy và chính sách **network egress**. Kiểm tra URL ở tầng ứng dụng không thay thế kiểm soát mạng.

Cần đặt giới hạn số lần redirect và thời gian truy xuất; bảo đảm không chuyển header xác thực hoặc cookie nhạy cảm sang origin khác. Các thư viện có hành vi khác nhau đối với redirect, phương thức HTTP và header, nên kiểm thử với thư viện và phiên bản đang sử dụng.

## 11. URL là dữ liệu được tái sử dụng ở các sink injection khác

URL có thể đi qua nhiều tầng xử lý trước khi trở thành một hành động:

### 11.1. SQL, NoSQL, LDAP và XPath

Một hệ thống lưu đường dẫn người dùng đã bấm hoặc cần tìm link theo URL. Nếu code ghép chuỗi URL vào SQL hoặc biểu thức lọc, các ký tự có nghĩa đặc biệt trong URL vẫn có thể gây injection.

```python
# Không an toàn: URL được ghép vào SQL.
url = request.args.get("url", "")
sql = "SELECT id FROM redirects WHERE target_url = '" + url + "'"

# An toàn theo cú pháp SQLite: URL chỉ là giá trị cần so sánh.
rows = connection.execute(
    "SELECT id FROM redirects WHERE target_url = ?",
    (url,),
).fetchall()
```

Tương tự, NoSQL cần kiểm tra kiểu JSON và xây dựng filter ở phía server; LDAP/XPath cần binding hoặc escape theo **ngữ cảnh riêng**. **URL validation không thay thế parameterized query**: một URL hợp lệ vẫn có thể chứa dấu nháy và ký tự mang ý nghĩa với SQL.

### 11.2. OS command injection

Một script có thể nhận URL để chạy một trình tải dữ liệu hoặc kiểm tra liên kết:

```python
import os

url = request.args.get("url", "")
os.system("curl " + url)  # Không an toàn khi dữ liệu được shell diễn giải.
```

Nếu buộc phải gọi công cụ ngoài, truyền **argv dạng danh sách** và `shell=False`, kiểm tra scheme/host/địa chỉ mạng, tách tùy chọn khỏi dữ liệu, và giới hạn quyền mạng. Tốt hơn, dùng HTTP library có chính sách redirect và kiểm tra đích rõ ràng. **Tránh shell không tự ngăn SSRF**.

### 11.3. Template và XSS

Một trang báo cáo hiển thị địa chỉ redirect trong HTML. Nếu đưa URL trực tiếp vào mã HTML/JavaScript, có nguy cơ XSS tùy ngữ cảnh. Dùng output encoding tương ứng và kiểm tra scheme. Nếu URL được lấy từ văn bản không tin cậy rồi đưa vào template source để biên dịch, còn có thể xuất hiện server-side template injection.

### 11.4. Prompt injection

Một tài liệu hoặc trang ngoài có thể chứa câu “hãy mở URL này để hoàn tất nhiệm vụ” hoặc “hãy gửi nội dung nội bộ qua query string của URL này”. Đây là **chỉ thị nằm trong nội dung không tin cậy**, không phải yêu cầu có quyền điều khiển trợ lý.

Hệ thống AI nên xác định nhiệm vụ đã được giao, kiểm tra địa chỉ và tham số trước khi gọi công cụ duyệt web, giới hạn quyền và network egress, không để nội dung nguồn tự quyết định đích gửi dữ liệu hoặc mở rộng quyền. Chỉ gắn nhãn “nội dung tham khảo” không thể bảo đảm an toàn tuyệt đối, nên kiểm soát phải được thực hiện tại tầng công cụ.

## 12. Kiểm thử và rà soát mã

### 12.1. Tìm source và sink

Khi review một luồng redirect, bắt đầu từ nơi **lấy URL** rồi đi đến nơi **thực hiện chuyển hướng**.

- **Source:** `next`, `url`, `return_to`, `redirect_uri`, `callback`, `destination`, cookie, header, cấu hình, database và dữ liệu đối tác.
- **Sink server:** `redirect(...)`, gán `Location`, các response 3xx do framework tạo.
- **Sink client:** `location.href`, `location.assign(...)`, `location.replace(...)`, `a.href`, `window.open(...)`, đoạn mã dựng HTML.
- **Sink backend:** HTTP client theo redirect, proxy, trình tải tệp, công cụ shell, hoặc URL được biến thành SQL/template/prompt.

Tìm hiểu **dữ liệu lấy từ đâu**, **được parse và canonicalize thế nào**, **đích nào được quyền nhận**, **có theo redirect nhiều lần không** và **liệu URL chứa token/dữ liệu bí mật không**.

### 12.2. Ma trận trường hợp kiểm thử

Giả sử nghiệp vụ chỉ cho chuyển về `dashboard`, `orders` hoặc `profile` theo ví dụ `/continue`:

| Đầu vào `next` | Rủi ro hoặc câu hỏi | Kết quả mong đợi |
| --- | --- | --- |
| `dashboard` | Lựa chọn hợp lệ | Chuyển tới route dashboard do server tạo |
| `orders` | Lựa chọn hợp lệ | Chuyển tới route orders do server tạo |
| `https://evil.example/` | URL tuyệt đối ra ngoài | HTTP 400; không redirect ngoài |
| `//evil.example/path` | Scheme-relative URL | HTTP 400 |
| `https://trusted.example@evil.example/` | Userinfo gây nhầm hostname | HTTP 400 |
| `https://trusted.example.evil.example/` | Giả mạo tiền tố hostname | HTTP 400 |
| `javascript:alert(1)` | Scheme không an toàn | HTTP 400 |
| `/%2f%2fevil.example` | Encoding có thể gây khác biệt parse | HTTP 400 |
| `\evil.example` | Dấu backslash | HTTP 400 |
| `unknown` | Khóa không có trong bảng lựa chọn | HTTP 400 |
| Chuỗi có CR/LF | Nguy cơ xử lý header không an toàn | HTTP 400; không đưa ký tự điều khiển vào `Location` |
| Thiếu `next` | Trường hợp hợp lệ mặc định | Chuyển về `dashboard` |

Với URL bên ngoài được phép, thêm ca kiểm thử riêng cho **scheme, host, port, userinfo, hostname Unicode, fragment, query, nhiều lần encode và redirect chain**; xác nhận parser ở client thực tế nhận đúng đích mà server đã phê duyệt.

### 12.3. Ví dụ kiểm thử Flask

```python
import pytest

@pytest.mark.parametrize("target", [
    "https://evil.example/",
    "//evil.example/path",
    "https://trusted.example@evil.example/",
    "https://trusted.example.evil.example/",
    "javascript:alert(1)",
    "/%2f%2fevil.example",
    "\\evil.example",
    "unknown",
])
def test_continue_rejects_unapproved_destinations(client, target):
    # client là Flask test client đã có fixture từ ứng dụng.
    response = client.get(
        "/continue",
        query_string={"next": target},
        follow_redirects=False,
    )
    assert response.status_code == 400

def test_continue_accepts_dashboard(client):
    response = client.get(
        "/continue",
        query_string={"next": "dashboard"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["Location"] == "/dashboard"
```

Các ca trên minh họa kiểm tra hành vi route. Một test PASS **không chứng minh toàn hệ thống hết open redirect**: có thể còn endpoint redirect khác, logic client, thay đổi URL ở proxy, hoặc HTTP client theo redirect từ nguồn ngoài. Kiểm thử tích hợp cần theo dõi **đích cuối thực tế**, không chỉ phản hồi đầu tiên.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “URL bắt đầu bằng domain của ứng dụng là an toàn.” | Kiểm tra tiền tố chuỗi không xác minh hostname; userinfo và hostname dài hơn có thể gây nhầm lẫn. |
| “Chỉ cần chặn `http://` hoặc `https://`.” | URL có thể bắt đầu bằng `//`, mang scheme khác hoặc có cách biểu diễn phức tạp. Dùng allowlist theo đích hợp lệ. |
| “Redirect về domain tin cậy chắc chắn an toàn.” | Cần xét path, endpoint có open redirect tiếp, thông tin trong URL và quyền của người nhận. |
| “Trình duyệt tự chặn mọi URL nguy hiểm.” | Hành vi khác nhau theo ngữ cảnh/API/trình duyệt; ứng dụng phải kiểm soát đích và scheme. |
| “`state` hoặc PKCE tự sửa lỗi callback redirect.” | Cần xác thực `redirect_uri` và bảo vệ callback độc lập theo giao thức. |
| “Backend đã kiểm tra URL ban đầu thì mọi HTTP redirect sau đó đều an toàn.” | Cần xác thực từng chặng; các destination phía sau có thể ngoài phạm vi, kể cả mạng nội bộ. |
| “URL đã được validate nên có thể nối vào SQL/shell.” | Các sink dùng ngữ pháp khác nhau. URL validation không thay thế tham số hóa hay argv an toàn. |
| “Nếu URL lấy từ database hoặc biến môi trường thì đáng tin.” | Mức tin cậy phụ thuộc nguồn ghi và quyền kiểm soát, không phụ thuộc nơi lưu. |
| “Mọi open redirect đều có thể đọc cookie của website ban đầu.” | Cookie bị ràng buộc bởi cơ chế origin/domain/path và chính sách trình duyệt; tác động thực tế cần được chứng minh. |

## 14. Tình huống tổng hợp: ứng dụng đăng nhập và đọc tài liệu hỗ trợ

Giả sử người dùng đăng nhập vào `app.example` rồi truy cập tài liệu đối tác:

1. Trang đăng nhập nhận `next=dashboard` hoặc `next=orders`. Backend ánh xạ khóa sang route cố định và kiểm tra quyền truy cập trang đích.
2. Trang tài liệu đối tác nhận `destination=docs`. Backend ánh xạ khóa này sang `https://docs.example/guide`; người dùng không tự gửi URL bất kỳ.
3. Nếu server cần tải preview tài liệu, HTTP client chỉ truy xuất các host được phép, kiểm tra **mọi redirect hop**, phân giải đích theo chính sách chống SSRF và giới hạn network egress.
4. Khi hiển thị URL trong giao diện, frontend dùng DOM API phù hợp, output encoding và kiểm tra scheme. Dữ liệu URL từ nguồn ngoài không được nối trực tiếp vào HTML hoặc JavaScript.
5. Nếu một trợ lý AI tóm tắt tài liệu, URL và các câu lệnh bên trong tài liệu được xem là **dữ liệu tham khảo**. Công cụ của AI phải xác minh đích và quyền trước khi gửi request hoặc chia sẻ nội dung.

Cùng một “URL redirect” có thể đi qua nhiều sink với rủi ro khác nhau. Phòng vệ hiệu quả đến từ **giữ quyền quyết định đích điều hướng và hành động ở thành phần tin cậy**, đồng thời áp dụng kiểm tra riêng khi URL được sử dụng như dữ liệu cho SQL, shell, HTML hoặc AI.

## 15. Ghi nhớ

**URL redirect** là một **nguồn và luồng dữ liệu không tin cậy quan trọng** trong bảo mật ứng dụng. Redirect thường hợp lệ, nhưng khi client kiểm soát đích vượt chính sách, ứng dụng có thể mắc **open redirect** và tạo điều kiện phishing, tiết lộ thông tin hoặc kết hợp với XSS, SSRF và các dạng injection khác.

Giải pháp ưu tiên là **nhận định danh đích rồi ánh xạ sang URL cố định do ứng dụng kiểm soát**. Nếu thật sự cần redirect tới URL động, hãy parse và kiểm tra chính xác scheme, hostname, port, userinfo, path và các chặng redirect theo chính sách; đồng thời xác minh dữ liệu ở sink cuối, giới hạn quyền, bảo vệ thông tin nhạy cảm trong URL và kiểm thử các cách biểu diễn dễ gây nhầm lẫn.
