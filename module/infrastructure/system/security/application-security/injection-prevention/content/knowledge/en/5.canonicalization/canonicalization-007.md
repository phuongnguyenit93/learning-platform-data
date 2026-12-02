# Canonical host: chuẩn hóa tên máy chủ để giữ đúng ranh giới tin cậy

> **Chương:** Canonicalization  
> **Bài học:** Canonical host  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **host**, **authority**, **origin**, **DNS name**, địa chỉ IP và cổng mạng trong URL/HTTP.
2. Giải thích mục đích của **canonical host** và xác định các biểu diễn host cần chuẩn hóa hoặc từ chối theo hợp đồng.
3. Nhận diện rủi ro khi ứng dụng tin tưởng trực tiếp `Host`, `:authority`, `Forwarded` hoặc `X-Forwarded-Host` do bên ngoài kiểm soát.
4. Thiết kế quy trình parse → canonicalize → validate → authorize → sử dụng an toàn, thống nhất giữa proxy và ứng dụng.
5. Kiểm thử host header injection, sai khác IDNA/IPv4/IPv6, default port, redirect, cache, SSRF và các sink có thể biến dữ liệu host thành cú pháp/chỉ thị.

## 1. Canonical host là gì?

**Host** trong URL xác định tên máy hoặc địa chỉ mạng của đích. **Canonical host** là biểu diễn chuẩn mà hệ thống chọn để **so sánh và áp chính sách nhất quán**, chẳng hạn chuẩn hóa chữ hoa/thường của DNS name, chuyển tên miền quốc tế hóa sang dạng ASCII tương thích IDNA và có quy tắc cụ thể về dấu chấm cuối tên miền.

Ví dụ, hệ thống có thể quy định những biểu diễn sau cùng nhận dạng một DNS host sau khi xử lý theo chính sách:

```text
APP.Example.COM
app.example.com
app.example.com.
        |
        v
app.example.com     <- dạng chuẩn dùng để so sánh trong ứng dụng này
```

Đây là **ví dụ chính sách do ứng dụng lựa chọn**. Dấu chấm cuối có ý nghĩa đặc biệt trong DNS (tên tuyệt đối); không nên mặc nhiên coi việc thêm/bỏ dấu chấm là vô hại đối với mọi lớp, ví dụ chính sách origin, cookie, cache hoặc phân quyền có thể không xem hai URL là tương đương. Nếu hệ thống không chứng minh được tính nhất quán, có thể chọn **từ chối** biểu diễn không hỗ trợ.

Canonicalization không phải là một cơ chế chống injection độc lập. Nó giúp đưa dữ liệu về một biểu diễn có thể kiểm tra; **validation** quyết định host nào được phép; **authorization** quyết định người gọi/đích có quyền gì; **sink protection** ngăn chuỗi host trở thành lệnh, truy vấn hay markup.

## 2. Phân biệt host, authority, URL và origin

Xét URL:

```text
https://api.example.com:8443/v1/items?sort=name#top
|----|  |-------------| |--| |-------| |-------| |--|
scheme       host      port   path      query    fragment
```

- **Scheme:** `https` cho biết giao thức và quy tắc mặc định của một số thành phần.
- **Host:** `api.example.com` là DNS name trong ví dụ; URL khác có thể sử dụng IPv4 hoặc IPv6 literal.
- **Port:** `8443` là cổng tường minh, không phải một phần của DNS name.
- **Authority:** phần sau `//` và trước path, thường là `host[:port]`; cú pháp URL tổng quát còn cho phép thành phần `userinfo@`, nhưng không nên chấp nhận userinfo trong một HTTP Host header.
- **Origin:** bộ ba **scheme, host, port** theo mô hình origin của web; không thể quyết định same-origin chỉ từ DNS host.
- **Path/query/fragment:** các phần khác của URL; không được gộp vào host khi so sánh với allowlist.

Ví dụ:

| URL | Host sau khi parse | Port logic cho kết nối HTTPS | Ghi chú |
|---|---|---|---|
| `https://api.example.com/a` | `api.example.com` | Mặc định 443 | Không có cổng tường minh |
| `https://API.EXAMPLE.COM:443/a` | `api.example.com` theo DNS name | 443 | Có cổng tường minh bằng cổng mặc định |
| `https://api.example.com:8443/a` | `api.example.com` | 8443 | **Khác origin** với port 443 |
| `http://api.example.com/a` | `api.example.com` | Không áp dụng (HTTP mặc định 80) | Khác scheme và khác origin |
| `https://[2001:db8::1]:443/a` | `2001:db8::1` | 443 | IPv6 literal cần ngoặc vuông trong authority |
| `https://api.example.com.evil.test/a` | `api.example.com.evil.test` | 443 | Không thuộc domain `example.com` chỉ vì chứa chuỗi đó |

Tùy API, `url.hostname` có thể trả về tên đã lower-case, địa chỉ IPv6 không có ngoặc vuông hoặc dạng Unicode theo quy tắc parser. Không áp dụng phép cắt chuỗi thủ công mà không hiểu hợp đồng của parser.

**Một nguyên tắc quan trọng:** nếu chính sách là “chỉ truy cập HTTPS origin `https://api.example.com:443`”, điều kiện phải bao gồm **scheme, canonical host và effective port**. Kiểm tra mỗi hostname rồi cho phép giao thức hoặc port tùy ý sẽ mở rộng phạm vi ngoài dự kiến.

## 3. Host trong HTTP request có đáng tin không?

Một request HTTP/1.1 có thể gửi:

```http
GET /account HTTP/1.1
Host: app.example.com
```

Giá trị `Host` phần lớn được quyết định bởi client. HTTP/2 và HTTP/3 dùng pseudo-header `:authority` để truyền authority của request; gateway có thể chuyển đổi giữa chúng. `Forwarded` (tham số `host=`) và `X-Forwarded-Host` có thể xuất hiện khi có reverse proxy. Đây là các nguồn dữ liệu có **ranh giới tin cậy khác nhau**, cần chính sách rõ ràng.

Một kết nối TLS hợp lệ hoặc proxy đang hoạt động **không tự chứng minh** mọi giá trị `Host` hay forwarded host gửi tới ứng dụng đều đáng tin. Tên host dùng trong URL tuyệt đối, redirect, cache key hoặc chọn tenant phải qua cơ chế xác định nguồn và kiểm tra hợp lệ.

### Host header injection thường biểu hiện thế nào?

Ví dụ ứng dụng gửi email đặt lại mật khẩu và dùng `Host` của request làm base URL:

```javascript
// Có nguy cơ: host do client kiểm soát quyết định link trong email.
const host = req.headers.host;
const resetLink = "https://" + host + "/reset?token=" +
                  encodeURIComponent(resetToken);
```

Nếu request tới được ứng dụng với host tùy ý mà không có kiểm soát, link được tạo ra có thể trỏ tới host ngoài ý định. Hậu quả có thể gồm **password-reset poisoning**, sinh liên kết sai, open redirect hoặc cache poisoning, tùy vị trí sử dụng.

Biện pháp rõ ràng hơn là cấu hình base URL công khai bằng nguồn tin cậy:

```javascript
const PUBLIC_BASE_URL = "https://app.example.com"; // Cấu hình triển khai.
const resetLink = PUBLIC_BASE_URL + "/reset?token=" +
                  encodeURIComponent(resetToken);
```

Ứng dụng vẫn cần kiểm soát quyền và vòng đời token, ngăn rò rỉ qua log/URL không cần thiết, và có cơ chế chống lạm dụng chức năng reset. Canonical host giải quyết **đích của link**, không tự giải quyết mọi vấn đề của quy trình reset.

### Host, `:authority` và forwarded host không phải một nguồn duy nhất

Trong một stack có reverse proxy:

```text
Client
  | Host / :authority do client cung cấp
  v
CDN / Load balancer / Reverse proxy
  | Kiểm tra host, TLS, virtual host, routing
  | Có thể gửi Forwarded / X-Forwarded-Host
  v
Ứng dụng
  | Chỉ tin metadata forwarded từ proxy được ủy quyền
  v
Routing / link generation / authorization / cache
```

Proxy có thể ghi đè metadata đáng tin, hoặc chuyển tiếp metadata do client tự gửi. Ứng dụng **không được mặc định tin tất cả forwarded headers**; cần giới hạn proxy được phép, chỉ định chính xác header có thể tin và cấu hình proxy xóa/ghi đè những header client cung cấp trước khi gửi backend.

Khi gặp nhiều `Host`, `Host` và `:authority` mâu thuẫn, hoặc cú pháp authority không hợp lệ, các lớp phải có quy tắc **từ chối/chuẩn hóa nhất quán** theo chuẩn và cấu hình máy chủ. Không tự chọn “giá trị đầu” hoặc “giá trị cuối” từ nhiều trường mâu thuẫn để phục vụ phân quyền.

## 4. Các phép chuẩn hóa liên quan canonical host

### 4.1. Chữ hoa/chữ thường của DNS name

Tên DNS được so sánh không phân biệt chữ hoa/thường trong ý nghĩa DNS thông thường. Ví dụ `API.Example.COM` và `api.example.com` chỉ cùng DNS name. Sau khi parse và áp quy tắc IDNA được thống nhất, hệ thống có thể dùng chữ thường ở biểu diễn ASCII để so sánh.

Không tự chuyển toàn bộ URL thành chữ thường: **path và query có thể phân biệt chữ hoa/thường** và việc đổi chúng có thể thay đổi tài nguyên đích. Chỉ chuẩn hóa thành phần đã được parse đúng.

### 4.2. Dấu chấm cuối tên DNS

`api.example.com.` là cách thể hiện tên DNS tuyệt đối với dấu chấm kết thúc. Một ứng dụng có thể chọn bỏ đúng một dấu chấm cuối khi đối chiếu allowlist DNS, hoặc từ chối trailing dot để giữ chính sách đơn giản.

Cần xem xét:

- Redirect/cookie/origin có thể xem biểu diễn URL khác nhau.
- SNI, hostname verification, reverse proxy và chính sách nội bộ phải được kiểm thử thống nhất.
- Nhiều dấu chấm cuối hoặc dấu chấm rỗng giữa các label nên bị xử lý theo chính sách hostname rõ ràng, không tự sửa chuỗi tùy ý.

**Đừng gộp các biểu diễn khác nhau chỉ vì DNS resolver có thể phân giải chúng tới cùng địa chỉ IP.** Việc so sánh quyền hoặc origin có hợp đồng riêng, không đồng nghĩa với kết quả DNS lookup.

### 4.3. IDN, Unicode và IDNA

Tên miền quốc tế hóa có thể chứa ký tự ngoài ASCII ở dạng người dùng nhìn thấy (*U-label*). DNS thực tế sử dụng dạng ASCII tương thích (*A-label*), thường có tiền tố `xn--` cho label được mã hóa. Chẳng hạn:

```text
bücher.example
        |
       IDNA
        v
xn--bcher-kva.example
```

IDNA có quy tắc kiểm tra label; nhiều thư viện hỗ trợ **IDNA2008** và/hoặc bước ánh xạ tương thích **UTS #46**. Hai chính sách này không hoàn toàn giống nhau cho mọi ký tự, nên phải chọn và áp dụng **một chính sách cố định** giữa validation, routing và so sánh.

Không tự dùng `lower()`, Unicode normalization hay `encode("punycode")` cho toàn chuỗi rồi coi là một bộ xác thực DNS name. Punycode đơn thuần không phải toàn bộ quy tắc IDNA; còn cần kiểm tra label, ký tự được phép và độ dài.

**IDNA không giải quyết homograph/phishing:** hai tên Unicode trông giống nhau có thể là hai host khác nhau. Nếu hệ thống cần xác thực miền đối tác, hãy so sánh với **danh sách tên miền được chấp thuận sau canonicalization**, không dựa vào sự giống nhau khi hiển thị.

### 4.4. IPv4 và IPv6

Host không nhất thiết là DNS domain:

- IPv4 dạng chuẩn thường hiển thị `192.0.2.10`.
- IPv6 literal trong URL authority cần ngoặc vuông: `https://[2001:db8::1]/`.
- Một số thư viện/stack có thể diễn giải các dạng địa chỉ IPv4 không thông dụng như số nguyên, rút gọn hoặc các dạng khác nhau; tránh tự so sánh bằng regex DNS hoặc chỉ cắt chuỗi.

Nếu chức năng chỉ hỗ trợ DNS name, **từ chối IP literal**. Nếu hỗ trợ IP, parse bằng thư viện IP chuẩn và chuẩn hóa kết quả; kiểm soát IPv4/IPv6, địa chỉ loopback, link-local, private và phạm vi mạng được phép theo chức năng. Với IPv6 zone identifier (`%zone`), cần chính sách rõ ràng; không vô tình xem chuỗi có zone là một DNS hostname.

### 4.5. Port và default port

Cổng mạng không thuộc host name. Đối với URL truy cập dịch vụ, hãy xác định **effective port** từ cổng tường minh hoặc mặc định theo scheme: HTTPS thông thường 443, HTTP thông thường 80.

Đừng coi hai URL có cùng host nhưng khác port là tương đương cho mọi mục đích: `https://api.example.com:8443` là origin khác `https://api.example.com:443`. Đối với chính sách chỉ cho HTTPS 443, cần từ chối port 8443 dù hostname hợp lệ.

### 4.6. Chuỗi phân tách, userinfo và dấu gạch chéo ngược

Một URL như:

```text
https://trusted.example@other.example/path
```

có **host thực** là `other.example` khi được parse theo cú pháp userinfo@host; phần `trusted.example` phía trước là userinfo. So sánh prefix của URL với `https://trusted.example` là sai.

Dấu `/`, `?`, `#`, `:` và `@` có nghĩa cú pháp riêng; dấu `\` cũng có thể được một số URL parser/browser xử lý khác nhau với web schemes. Không tự tách host bằng cách `split("/")` hoặc cắt mọi phần trước dấu `@`. Parse URL/authority bằng thư viện phù hợp và **từ chối dữ liệu mơ hồ** theo hợp đồng.

### 4.7. Percent encoding và giải mã lặp

Thành phần host có thể được biểu diễn hoặc xử lý khác nhau qua parser; một số parser cho phép/giải mã percent-encoded thành phần mà nơi khác lại từ chối. Với chính sách DNS host, nên quy định rõ dữ liệu đầu vào đã qua parser nào, có chấp nhận percent encoding trong authority hay không và có giải mã tiếp hay không.

Không dùng quy tắc “decode cho đến khi không còn `%`”. Kiểm tra sau khi ứng dụng có **một biểu diễn chuẩn được thống nhất**; gateway và backend phải so sánh cùng ý nghĩa host/authority.

## 5. Canonicalization khác validation, authorization và DNS resolution

| Công đoạn | Câu hỏi | Ví dụ |
|---|---|---|
| Parse | Giá trị nào thực sự là host, port, scheme? | `https://user@api.example.com:443/` có host `api.example.com` |
| Canonicalize | Biểu diễn chuẩn để so sánh là gì? | `API.Example.COM` → `api.example.com` |
| Validate | Host hoặc origin có trong chính sách cho phép? | Chỉ `app.example.com` và `api.example.com` |
| Authorize | Người dùng/tenant có quyền dùng đích này? | Tenant A không được dùng endpoint thuộc tenant B |
| Resolve/connect | Host phân giải ra địa chỉ nào, kết nối sẽ tới đâu? | DNS name có thể trả nhiều IPv4/IPv6 khác nhau |
| Sink protection | Giá trị có bị diễn giải như mã/chỉ thị không? | Host đưa vào SQL phải bind; khi hiển thị vào HTML phải encode |

Một host chuẩn hóa thành công **không có nghĩa được phép sử dụng**. `attacker.example` có thể là một DNS name hoàn toàn hợp lệ nhưng nằm ngoài allowlist. Tương tự, host nằm trong allowlist không đảm bảo server đích hoặc DNS hiện tại an toàn khi dùng trong chức năng SSRF.

DNS resolution là hoạt động phụ thuộc môi trường và thời điểm. Hai host khác nhau có thể cùng resolve tới một IP do CDN, CNAME hoặc cấu hình mạng; vì vậy **không thay so sánh hostname bằng so sánh IP sau một lần DNS lookup** nếu hợp đồng là “chỉ miền được chỉ định”.

## 6. Thiết kế chính sách canonical host tại cổng vào

Với một dịch vụ chỉ phục vụ `app.example.com` và `api.example.com`, hợp đồng nên nêu rõ:

1. Các host công khai được phép ở từng môi trường.
2. Có cho phép trailing dot, host Unicode, IP literal, port tường minh và subdomain hay không.
3. Proxy nào được tin và forwarded header nào được ghi đè, sử dụng.
4. Host được sử dụng cho điều gì: routing, tạo URL tuyệt đối, chọn tenant, kiểm soát origin hay kết nối outbound.
5. Đường phản hồi khi host sai: trả lỗi rõ ràng (thường là HTTP 400 hoặc từ chối ở gateway); không tự chọn tenant/đích mặc định ngoài ý muốn.
6. Ứng dụng và proxy có cùng quy tắc normalize hay không; logging và cache áp trên giá trị nào.

**Đối với link trong email, callback và thông báo bảo mật**, tốt nhất lấy base URL từ cấu hình triển khai được quản lý, không tạo URL từ host do request gửi lên. Host allowlist tại ingress là một lớp bổ sung để tránh request có Host tùy ý đi sâu vào ứng dụng.

### Mẫu với framework hỗ trợ TrustedHost

Ví dụ sử dụng Starlette/FastAPI:

```python
from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI()
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["app.example.com", "api.example.com"]
)

PUBLIC_BASE_URL = "https://app.example.com"  # Cấu hình tin cậy.
```

Middleware kiểm tra host theo quy tắc của framework, giúp giảm nguy cơ ứng dụng nhận Host tùy ý. Cần **kiểm tra thực tế** các trường hợp port, trailing dot, Unicode, proxy headers và phiên bản framework đang triển khai; danh sách allowlist không tự giải quyết khác biệt ở gateway hoặc việc ứng dụng tin nhầm `X-Forwarded-Host`.

Với framework khác, dùng chức năng trusted hosts tương đương, chẳng hạn `ALLOWED_HOSTS` của Django, thay vì viết parser HTTP Host thủ công.

## 7. Ví dụ hàm canonicalization cho DNS host thuần

Đoạn Python dưới đây minh họa **một hợp đồng hẹp**: chỉ nhận **DNS hostname**, không nhận URL đầy đủ, `host:port`, IPv4/IPv6, userinfo hoặc path. Chấp nhận tối đa một dấu chấm cuối và chuyển Unicode name sang A-label bằng thư viện `idna` bên ngoài (cần chọn và kiểm thử phiên bản).

```python
import idna

def canonical_dns_host(raw: str) -> str:
    if not isinstance(raw, str) or not raw:
        raise ValueError("Missing DNS host")

    if raw != raw.strip():
        raise ValueError("Whitespace around host is forbidden")

    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in raw):
        raise ValueError("Control character in host")

    # Chính sách cụ thể: cho phép đúng một trailing dot.
    host = raw[:-1] if raw.endswith(".") else raw
    if not host or host.startswith(".") or host.endswith("."):
        raise ValueError("Invalid dot placement")

    # Chỉ chấp nhận *hostname*, không tự tách authority hoặc URL.
    if any(char in host for char in "/\\:@?#[]%"):
        raise ValueError("Expected a DNS hostname only")

    try:
        # IDNA2008 với UTS #46 mapping theo chính sách ứng dụng.
        ascii_host = idna.encode(
            host,
            uts46=True,
            std3_rules=True
        ).decode("ascii").lower()
    except idna.IDNAError as error:
        raise ValueError("Invalid internationalized hostname") from error

    if len(ascii_host) > 253 or "." not in ascii_host:
        raise ValueError("Host outside this application's DNS policy")

    return ascii_host

ALLOWED_HOSTS = {"app.example.com", "api.example.com"}

def is_allowed_dns_host(parsed_hostname: str) -> bool:
    return canonical_dns_host(parsed_hostname) in ALLOWED_HOSTS
```

Ví dụ:

| Đầu vào cho `canonical_dns_host` | Kết quả theo chính sách ví dụ |
|---|---|
| `"API.Example.COM"` | `"api.example.com"` |
| `"api.example.com."` | `"api.example.com"` |
| `"api.example.com.."` | Từ chối |
| `"bücher.example"` | `"xn--bcher-kva.example"` |
| `"api.example.com:443"` | Từ chối: đây là authority có port, không phải hostname thuần |
| `"https://api.example.com/"` | Từ chối: đây là URL, cần parse trước |
| `"api.example.com/path"` | Từ chối |
| `"127.0.0.1"` | Có thể tạo hostname hợp lệ về mặt cú pháp nhưng **không nằm trong allowlist** ở trên |

Hàm minh họa này **không phải parser URL hay Host header hoàn chỉnh**, không tự xác nhận nguồn gốc proxy, không giải quyết mọi địa chỉ IP và không đưa ra quyết định SSRF. Các bước gọi nó cần trước hết trích xuất hostname chính xác bằng parser HTTP/URL tin cậy và xử lý scheme/port riêng.

Nếu ứng dụng cần phục vụ hostname nội bộ một label (ví dụ `localhost`) hoặc tên miền IDN khác, điều chỉnh hợp đồng có chủ đích. Không giảm ràng buộc để “vượt qua” một input lỗi mà chưa xác định ý nghĩa bảo mật.

## 8. So sánh host ở URL được người dùng cung cấp

Một ứng dụng webhook, URL preview, trình fetch tài liệu hoặc bộ kiểm tra endpoint có thể nhận URL từ bên ngoài. Ở đây **URL parser** cần tách scheme/authority trước khi canonicalize host.

Ví dụ minh họa sử dụng `urllib.parse` của Python, với yêu cầu chỉ kết nối tới một dịch vụ HTTPS đã định:

```python
from urllib.parse import urlsplit

TRUSTED_DOCS_HOST = "docs.partner.example"

def validate_docs_url(raw_url: str):
    if not isinstance(raw_url, str) or not raw_url:
        raise ValueError("Missing URL")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw_url):
        raise ValueError("Control character in URL")

    try:
        parts = urlsplit(raw_url)
        # Truy cập .port có thể raise ValueError khi port sai.
        port = parts.port
    except ValueError as error:
        raise ValueError("Malformed URL") from error

    if parts.scheme != "https" or not parts.netloc:
        raise ValueError("HTTPS URL required")
    if parts.username is not None or parts.password is not None:
        raise ValueError("URL userinfo is forbidden")
    if parts.fragment:
        raise ValueError("URL fragment is not accepted")
    if port not in (None, 443):
        raise ValueError("Unexpected HTTPS port")

    host = canonical_dns_host(parts.hostname or "")
    if host != TRUSTED_DOCS_HOST:
        raise ValueError("URL host is not allowed")

    return parts  # Chỉ là bước kiểm tra cấu trúc trước khi kết nối.
```

**Giới hạn quan trọng:** việc URL đúng host và port không đủ để xây một HTTP fetcher chống SSRF trong mọi môi trường. Còn phải xử lý redirect, DNS resolution, dải IP nội bộ, IP của metadata service, IPv4/IPv6, proxy outbound và khả năng DNS thay đổi giữa lúc kiểm tra và lúc kết nối. Với chức năng chỉ cần một đối tác cố định, **cấu hình endpoint cố định ở server** và kiểm soát egress thường rõ ràng, dễ kiểm toán hơn nhận URL tùy ý.

Các lỗi thường gặp khi so sánh:

```python
# Nguy hiểm: kiểm tra prefix của cả URL.
if url.startswith("https://trusted.example"):
    pass  # Có thể nhận nhầm một host khác bắt đầu cùng chuỗi.

# Nguy hiểm: suffix không bảo đảm ranh giới subdomain.
if hostname.endswith("example.com"):
    pass  # Có thể nhận nhầm evil-example.com.
```

Nếu chính sách cho cả một subdomain tree, ít nhất phải kiểm tra **ranh giới nhãn**:

```python
host = canonical_dns_host(parsed_hostname)
ok = host == "example.com" or host.endswith(".example.com")
```

Ngay cả biểu thức này chỉ thích hợp nếu **mọi subdomain thuộc phạm vi thực sự được tin**. Nếu có subdomain do khách hàng hoặc bên thứ ba tự tạo, nên dùng allowlist host cụ thể và phân quyền theo chủ sở hữu thay vì mặc định tin toàn bộ cây tên miền.

## 9. Canonical host và SSRF

**Server-Side Request Forgery (SSRF)** xảy ra khi dữ liệu bên ngoài có thể làm server gửi request đến đích ngoài phạm vi được phép. Kiểm tra canonical host hữu ích nhưng chỉ là một lớp.

Rủi ro có thể xuất hiện qua:

- URL sử dụng userinfo khiến người đọc nhầm host.
- Host Unicode/IDNA hoặc biểu diễn IPv4/IPv6 được các lớp parse khác nhau.
- Redirect từ host được phép sang đích không được phép.
- DNS rebinding hoặc kết quả DNS thay đổi giữa kiểm tra và kết nối.
- Cấu hình proxy outbound hoặc DNS nội bộ cho phép kết nối tới mạng riêng dù hostname nhìn có vẻ công khai.
- Port không được giới hạn dẫn tới dịch vụ khác trên cùng máy.

Một quy trình SSRF-resistant cần kiểm tra **scheme, canonical host, port, đích thực tế được kết nối và từng redirect**, đồng thời áp chính sách mạng ở tầng egress. Có thể vô hiệu hóa redirect nếu không cần. Nếu yêu cầu cho phép redirect, kiểm tra lại URL đích mới ở mỗi bước và giới hạn số lần chuyển hướng. Chính sách IP và kết nối phải xử lý cả IPv4, IPv6 và thời điểm DNS resolve; tránh chỉ kiểm tra một lần rồi cho HTTP client tự chọn đích khác.

Phần này liên quan mục tiêu của module injection prevention vì dữ liệu không tin cậy có thể bị dùng để điều khiển **hành động mạng của server**. Tuy nhiên SSRF là một lớp lỗ hổng riêng: canonical host không tự biến nó thành SQL/OS injection.

## 10. Host header injection, cache poisoning và routing nhầm tenant

### 10.1. Cache và origin không thống nhất

Giả sử CDN tạo cache key theo một biểu diễn Host, backend lại tạo nội dung phản hồi từ `X-Forwarded-Host` do client cung cấp. Nếu hai lớp tin hai host khác nhau, phản hồi có thể bị lưu dưới khóa không tương ứng với nội dung.

Lựa chọn an toàn gồm:

- Xác minh Host ngay tại edge/gateway trước khi chuyển request vào app.
- Xóa/ghi đè forwarded headers do client gửi; chỉ tin proxy có cấu hình xác định.
- Đảm bảo cache key, routing và URL được tạo dùng cùng nguồn host đáng tin và cùng chính sách canonicalization.
- Tránh cache phản hồi chứa dữ liệu riêng tư, token hoặc nội dung phụ thuộc danh tính nếu chưa cấu hình policy chặt.

Canonical host giúp **giảm sai lệch biểu diễn**, nhưng không thay chính sách cache và kiểm soát header.

### 10.2. Phân tuyến theo tenant qua subdomain

Một hệ thống đa tenant có thể dùng `{tenant}.app.example.com`. Phân tuyến dựa trên host chỉ an toàn khi:

1. Host được parse/canonicalize bằng một quy tắc thống nhất.
2. Chỉ chấp nhận suffix chính xác `.app.example.com` theo ranh giới label.
3. Phần tenant được validate theo hợp đồng và ánh xạ tới tenant thực sự tồn tại.
4. Người dùng được kiểm tra quyền đối với tenant sau khi xác thực.
5. Không để forwarded host hoặc host tùy ý thay danh tính tenant.

Ví dụ `tenant.app.example.com.evil.test` không thuộc `app.example.com`. Một giá trị `tenant` hợp lệ cũng không tự chứng minh quyền truy cập tenant đó.

### 10.3. Redirect sang canonical host

Ứng dụng có thể muốn redirect từ `www.example.com` sang `app.example.com`. Chỉ thực hiện từ **alias được cấu hình và tin cậy**; không phản chiếu Host tùy ý trong đích redirect.

```text
Alias được phép: www.example.com  -> https://app.example.com/
Host lạ:        invalid.example  -> từ chối theo chính sách
```

Khi giữ lại path/query trong redirect, phải dùng URL builder an toàn, tránh ghép chuỗi tùy tiện khiến dữ liệu đường dẫn trở thành cấu trúc URL ngoài ý định. Kiểm tra tương tác với HSTS, cookie domain và canonical link trong trang.

## 11. Liên hệ canonical host với các kiểu injection khác

Host thường bị lạm dụng trong link, redirect, cache hoặc SSRF. Nó cũng có thể trở thành **nguồn dữ liệu cho injection** nếu ứng dụng đem giá trị host đưa vào một trình diễn giải khác.

| Sink | Mẫu sai có thể gặp | Phòng vệ đúng |
|---|---|---|
| **SQL** | Ghép `Host` hoặc tenant host vào câu `WHERE domain = '...'` | Bind parameter; lấy tenant ID sau khi validate/authorize |
| **NoSQL** | Chuyển host từ request thành object filter hoặc operator tùy ý | Server dựng cấu trúc filter; chỉ truyền canonical hostname như giá trị |
| **OS command** | Chạy `ping`, `nslookup` hoặc `curl` bằng chuỗi shell ghép từ hostname | API mạng chuyên biệt hoặc executable/argv cấu trúc; kiểm soát option và đích |
| **LDAP** | Ghép tên miền vào LDAP filter/DN | Escape đúng grammar filter hoặc DN; dùng API chuyên biệt |
| **XPath** | Ghép hostname vào XPath expression chọn cấu hình XML | Bind biến XPath; expression do ứng dụng quản lý |
| **Template** | Biến host thành tên/template source do user quyết định | Allowlist template và truyền host như dữ liệu |
| **XSS** | Chèn hostname chưa encode vào HTML, JS, attribute hoặc trang lỗi | Output encoding theo ngữ cảnh; DOM `textContent`; kiểm tra URL scheme/đích |
| **Prompt injection** | Host/tài liệu lấy từ host tùy ý khiến agent tự thay chính sách/công cụ | Coi dữ liệu ngoài là nguồn thấp tin cậy; kiểm soát tool, quyền, hành động tại server |

Ví dụ SQL:

```python
# Sai: hostname bị trộn trực tiếp vào cú pháp SQL.
sql = "SELECT tenant_id FROM domains WHERE hostname = '" + host + "'"

# Đúng: sau canonicalization/validation, hostname vẫn là dữ liệu.
row = db.execute(
    "SELECT tenant_id FROM domains WHERE hostname = ?",
    (canonical_host,)
).fetchone()
```

Cách bind không thay thế kiểm tra tenant và quyền của người gọi. Với dynamic SQL identifier (tên bảng, tên cột), placeholder không đại diện cho tên cột; cần mapping từ một lựa chọn trong allowlist sang identifier do server quản lý.

Ví dụ DOM:

```javascript
// Không diễn giải hostname từ log/metadata thành HTML.
document.getElementById("requested-host").textContent = hostValue;
```

Nếu phải đặt host vào một URL trong HTML, cần có bước dựng URL từ **base/scheme/host tin cậy** và encode đúng ngữ cảnh, thay vì chỉ gán một chuỗi bất kỳ vào `href`.

**Prompt injection:** một URL/host hợp lệ không chứng minh nội dung trang lấy từ đó đáng tin. Dữ liệu web/RAG được agent đọc phải giữ vai trò dữ liệu; quyền gọi công cụ và chính sách thực thi được xác minh độc lập ở server. Không có một hàm canonical host nào bảo vệ được toàn bộ hành vi LLM.

## 12. Sai lầm phân biệt host và đích kết nối

Cùng một host canonical có thể gắn với nhiều địa chỉ IP, qua DNS load balancing, CDN, failover; ngược lại nhiều host có thể cùng một IP. Phân biệt những mục đích sau:

**Virtual hosting:** HTTP Host và TLS SNI được dùng để xác định dịch vụ/website; chúng có thể khác nhau theo cấu hình, vì vậy phải kiểm tra theo kỳ vọng triển khai. Không coi một SNI hay IP là bằng chứng cấp quyền cho mọi Host.

**Certificate verification:** xác minh chứng chỉ TLS dùng hostname kết nối theo quy tắc thư viện TLS; không tự thay bằng so sánh chuỗi tùy ý hoặc tắt kiểm tra hostname để chấp nhận một URL lạ.

**Origin và CORS:** origin gồm scheme, host, port. So sánh CORS Origin cần xử lý theo hợp đồng origin và framework; kiểm tra mỗi host hoặc so sánh suffix chuỗi là không đủ. CORS cũng không thay phân quyền API phía server.

**Cookie domain:** host-only cookie và cookie có thuộc tính `Domain` có phạm vi khác nhau. Không lấy tùy tiện Host header để tạo `Set-Cookie Domain`; nên dùng cấu hình domain và các cờ phù hợp (`Secure`, `HttpOnly`, `SameSite`).

**URL tuyệt đối trong email/API:** tạo từ cấu hình public origin xác định, tránh yêu cầu hiện tại quyết định hostname. Với callback do khách hàng đăng ký, cần quy trình xác thực và allowlist riêng.

## 13. Quy trình xử lý host an toàn theo chức năng

Quy trình gợi ý:

1. **Xác định mục đích.** Ứng dụng đang kiểm tra inbound HTTP Host, so sánh origin, phân tuyến tenant, tạo absolute URL, hay fetch URL outbound? Mỗi mục đích có chính sách khác nhau.
2. **Chọn nguồn tin cậy.** Với link công khai, dùng base URL từ cấu hình; với inbound Host, xác định proxy đáng tin; với outbound URL, xem giá trị do ai cung cấp.
3. **Parse bằng API chuẩn.** Tách scheme, authority, hostname, port. Từ chối userinfo, cú pháp sai hoặc thành phần không được phép khi hợp đồng yêu cầu.
4. **Canonicalize có chính sách.** Thống nhất chữ thường/IDNA, trailing dot, IP literal, port, percent encoding; không tự giải mã hay sửa chuỗi không rõ nghĩa.
5. **Validate trên biểu diễn đã chuẩn hóa.** So sánh exact host/origin với allowlist; nếu cho phép subdomain, kiểm tra ranh giới label và quyền sở hữu miền.
6. **Authorize và kiểm soát tài nguyên.** Liên kết host với tenant hoặc tài nguyên đúng danh tính; với outbound SSRF kiểm soát DNS, IP/redirect và egress.
7. **Bảo vệ tại sink.** Host vẫn là dữ liệu: bind query, không ghép shell, encode HTML, kiểm soát template và tool action.
8. **Quan sát và kiểm thử.** Log host đã kiểm tra ở dạng có giới hạn, không tiết lộ bí mật; theo dõi host lạ, mâu thuẫn proxy/backend và các lỗi redirect/cache.

Đừng tự “sanitize” Host thành một tên hợp lệ rồi chấp nhận bất kỳ kết quả nào. Canonicalization cần đứng trước **quyết định cho phép hay từ chối**, không tự tạo quyền cho một miền chưa được phê duyệt.

## 14. Bảng kiểm thử canonical host

Khi kiểm thử, tách ít nhất hai nhóm: **hàm canonicalization** và **luồng HTTP thực tế** qua đúng proxy/gateway/router. Kết quả mong đợi cần được viết theo hợp đồng; những dòng “chấp nhận” trong bảng là ví dụ cho hệ thống **chọn chính sách cho phép**, không phải quy tắc bắt buộc cho mọi môi trường.

| Đầu vào/điều kiện | Kỳ vọng kiểm thử |
|---|---|
| `APP.Example.COM` | Canonical DNS host thành `app.example.com` |
| `app.example.com.` | Bỏ một dấu chấm cuối **nếu** chính sách đã định; hoặc từ chối rõ ràng |
| `app.example.com..` | Từ chối dạng không hợp lệ theo chính sách |
| `bücher.example` và `xn--bcher-kva.example` | Kết quả so sánh IDNA phù hợp một chính sách đã chọn |
| Unicode gây nhầm hình dạng domain | Không được cho qua allowlist chỉ vì “trông giống” host hợp lệ |
| `evil-example.com` | Không được nhận khi chính sách chỉ cho `example.com` và subdomain thực sự |
| `api.example.com.evil.test` | Từ chối nếu danh sách chỉ có `api.example.com` |
| `api.example.com:8443` | Không cho vào cổng 443 nếu hợp đồng chỉ HTTPS 443 |
| `https://trusted.example@other.example/` | Parser phải xác định host thực là `other.example` và policy từ chối |
| IPv4 và IPv6 literal | Chấp nhận/từ chối đúng policy; phân biệt IPv6 bracket trong authority |
| URL chứa percent encoding hoặc ký tự phân cách lạ | Proxy và ứng dụng phải có cùng quyết định hoặc từ chối |
| Host không tồn tại trong allowlist | Từ chối trước khi dùng để tạo link/tenant hoặc cache |
| `Host` và `:authority` mâu thuẫn | Xử lý theo giao thức/cấu hình, không tùy tiện tin một bên |
| Client tự gửi `X-Forwarded-Host` | Giá trị không có quyền vượt qua trusted proxy configuration |
| Nhiều Host header trong HTTP/1.1 | Request không bị diễn giải mơ hồ |
| Host hợp lệ nhưng user sai tenant | Không cho phép truy cập dữ liệu tenant khác |
| URL hợp lệ redirect ra host khác | Không tự theo redirect tới đích không được phép |
| DNS host hợp lệ resolve vào mạng bị cấm | Outbound egress policy ngăn kết nối trái phép |
| Trang lỗi phản chiếu Host | Host hiển thị như dữ liệu, không tạo HTML/JS do client kiểm soát |
| Reset link được sinh trong email | Domain luôn đến từ public base URL cấu hình |
| CDN và backend khác cách normalize Host | Không tạo cache key/content không nhất quán |

### Các nhóm test nên có

**Unit test:** canonical host từ case, trailing dot, IDNA, IP literal, port và cú pháp sai; luôn assert đầu vào và đầu ra chính xác.

**Integration test:** router/framework có trusted host middleware, validation origin/tenant, query DB bind parameter và link generation không lấy Host tùy ý.

**End-to-end test:** qua đúng cấu hình HTTP/1.1, HTTP/2, CDN/proxy; thử các header mâu thuẫn, forwarded host giả, alias, redirect và cache.

**Security regression test:** một host hợp lệ về cú pháp nhưng nằm ngoài allowlist không được sinh reset link, chọn tenant, tạo cache entry nhạy cảm, gọi shell hoặc khiến server fetch URL ngoài quyền.

Khi proxy từ chối request trước khi app nhìn thấy, vẫn cần test các API nội bộ và điểm sử dụng dữ liệu từ job/queue; những nguồn khác có thể đưa hostname tới sink mà không đi qua ingress HTTP.

## 15. Ví dụ case study: host injection tại trang đặt lại mật khẩu

**Bối cảnh.** Dịch vụ phục vụ `app.example.com`. Controller tạo link reset từ `req.headers.host`, gửi email theo tài khoản người dùng.

**Vấn đề.** Một request với Host không được xác thực có thể khiến domain trong link thay đổi. Nếu email chứa token hợp lệ, người nhận có nguy cơ truy cập sai host. Đường đi dữ liệu:

```text
HTTP Host header (client-controlled)
          |
          v
Controller tạo absolute URL
          |
          v
Email template -> reset link
          |
          v
Người nhận click vào host trong link
```

**Khắc phục theo lớp:**

1. Đặt `PUBLIC_BASE_URL = https://app.example.com` trong cấu hình có kiểm soát và dùng nhất quán để tạo link.
2. Từ chối Host không thuộc tập hostname công khai ở proxy và middleware ứng dụng.
3. Cấu hình trusted proxy headers, không tin `X-Forwarded-Host` do client tự gửi.
4. Kiểm tra token hết hạn, dùng một lần, gắn đúng tài khoản và chống lạm dụng.
5. Kiểm thử Host lạ, alias, case, trailing dot, HTTP/2 authority và đường gửi email thực tế trong môi trường thử nghiệm.
6. Kiểm tra các chức năng khác cũng tạo link tuyệt đối: xác nhận tài khoản, callback, sitemap, canonical URL, invite.

Sửa riêng link reset có thể chưa đủ nếu cùng cách dựng Host xuất hiện trong redirect, cache hoặc multi-tenant routing. Nên đưa **nguồn public base URL** về một thành phần cấu hình chung để các tính năng dùng cùng chính sách.

## 16. Các sai lầm thường gặp

### “Lowercase host là an toàn”

Lowercase chỉ chuẩn hóa chữ hoa/thường của DNS name. Host lạ được lowercase vẫn là host lạ. Cần parse đúng, chọn chính sách IDNA/IP/port và so sánh với allowlist.

### “Chỉ so sánh đuôi chuỗi là đủ”

`endsWith("example.com")` có thể nhận cả `evil-example.com`. Nếu cho phép subdomain, phải kiểm tra ranh giới label và hiểu quyền kiểm soát subdomain. Chính sách exact host thường dễ kiểm soát hơn.

### “Kết nối HTTPS đã xác minh Host header”

TLS xác thực đích theo tên được sử dụng trong quá trình kết nối và chính sách TLS, nhưng không tự chứng thực rằng mọi Host hoặc forwarded host ứng dụng đọc đều có quyền điều khiển base URL, tenant hay callback.

### “Trước khi so sánh, cứ tự cắt port bằng dấu hai chấm”

IPv6 có dấu hai chấm trong literal, port có vị trí riêng sau ngoặc vuông. Hãy dùng parser authority đúng quy tắc; đừng tự split một chuỗi đa nghĩa.

### “Mọi host resolve tới cùng IP là tương đương”

Cùng IP không có nghĩa cùng website, origin, tenant hoặc quyền; virtual hosting và CDN phục vụ nhiều host trên một IP. So sánh theo policy của hostname/origin, kết hợp DNS/IP policy riêng nếu có outbound request.

### “Dùng Host request để tạo absolute URL cho tiện”

Host do client kiểm soát có thể ảnh hưởng reset link, callback, canonical URL, redirect hoặc cache. Dùng base URL từ cấu hình hoặc xác thực host trước khi dùng theo phạm vi rõ ràng.

### “Chỉ cần hostname allowlist để chống SSRF”

Redirect, DNS resolution, cổng, IP/private network, proxy và thay đổi DNS giữa các bước còn tác động. Cần kiểm soát mạng và kết nối thực tế, không chỉ chuỗi hostname.

### “Đã canonicalize rồi thì không cần bảo vệ SQL/HTML/shell”

Canonicalization không phải prepared statement, output encoding hay API tiến trình an toàn. Khi hostname đi vào những sink này, vẫn phải giữ dữ liệu tách khỏi cú pháp.

## 17. Checklist triển khai và review

- [ ] Xác định host được sử dụng để routing, tạo URL, chọn tenant, kiểm tra origin hay fetch outbound.
- [ ] Parse chính xác scheme, authority, hostname, port; không tự cắt chuỗi URL hoặc Host bằng mẹo dấu phân cách.
- [ ] Có chính sách cụ thể về DNS case, trailing dot, IDNA/UTS #46, IPv4/IPv6 và port.
- [ ] Host sau canonicalization được kiểm tra với danh sách cho phép, ưu tiên exact host.
- [ ] Chỉ tin forwarded host từ proxy được cấu hình; proxy xóa/ghi đè header client tự gửi.
- [ ] Gateway, web server, framework, cache và authorization nhất quán về cách nhận dạng hostname/origin.
- [ ] Link reset, email, callback và absolute URL quan trọng dùng public base URL cấu hình.
- [ ] Nếu dùng host xác định tenant, đã kiểm tra tenant tồn tại và quyền người gọi.
- [ ] Nếu dùng host để fetch URL, có kiểm soát scheme, port, DNS/IP, redirect, egress và timeout.
- [ ] Không ghép host vào SQL/NoSQL, command, LDAP/XPath, template hoặc HTML dưới dạng cú pháp thực thi.
- [ ] Output encoding theo đúng ngữ cảnh; công cụ AI/LLM không nhận quyền từ nội dung host hoặc trang ngoài.
- [ ] Test case, IDN, trailing dot, encoded/ambiguous input, Host/:authority, forwarded headers, proxy và cache.
- [ ] Test trên môi trường tương ứng production; có logging hạn chế dữ liệu nhạy cảm và quan sát host lạ.

## 18. Kết luận

**Canonical host** là biểu diễn chuẩn được hệ thống lựa chọn để đưa việc **so sánh hostname về một quy tắc nhất quán**. Tên miền có thể khác nhau về chữ hoa, IDNA hoặc dấu chấm cuối; authority còn có port, IPv6 literal và nhiều trường cú pháp. Việc canonicalize phải được thiết kế theo mục đích sử dụng và thống nhất giữa các lớp parse, proxy, routing và backend.

Trong phòng chống injection, chuẩn hóa host là **bước trước kiểm tra tin cậy**, chưa phải phép cấp quyền. Sau khi parse/canonicalize, hệ thống cần validate host/origin theo allowlist, xác minh quyền tài nguyên, dùng base URL đáng tin cho các liên kết, kiểm soát đích kết nối với SSRF, và bảo vệ mọi nơi host được đưa vào SQL, shell, HTML, template hoặc công cụ AI. Hành vi tại **sink và đích thực sự** mới quyết định mức độ an toàn.
