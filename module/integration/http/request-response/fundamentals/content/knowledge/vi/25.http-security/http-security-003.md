# HSTS và nâng cấp truy cập sang HTTPS

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích **HTTP Strict Transport Security (HSTS)** dùng để làm gì và vì sao redirect `HTTP → HTTPS` chưa giải quyết toàn bộ nguy cơ bị hạ cấp kết nối.
2. Đọc và cấu hình header `Strict-Transport-Security` với các chỉ thị `max-age`, `includeSubDomains` và `preload` một cách chính xác.
3. Mô tả cách trình duyệt ghi nhớ một **Known HSTS Host**, tự đổi URL `http://` thành `https://` **trước khi gửi request**, và xử lý lỗi chứng chỉ.
4. Phân biệt **HSTS học được qua HTTPS** với **preload list** được tích hợp vào một số trình duyệt; giải thích rủi ro trong lần truy cập đầu tiên.
5. Phân tích phạm vi tên miền cha/con, cách HSTS xử lý port, sự khác biệt giữa DNS hostname với IP literal và ảnh hưởng tới các subdomain cũ.
6. Lập kế hoạch bật HSTS dần dần, mở rộng `includeSubDomains`, cân nhắc preload, giám sát và có chiến lược gỡ bỏ không gây gián đoạn.
7. Kết hợp HSTS với certificate verification, HTTPS redirect, cookie `Secure`, mixed content, CSP, reverse proxy/CDN, cache và ứng dụng Java.
8. Thực hành đọc HTTP response, kiểm tra cấu hình bằng `curl`, công cụ trình duyệt, Java `HttpClient`, và lập ma trận kiểm thử các tình huống bảo mật.

Bài thuộc chương **Bảo mật HTTP** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Phạm vi module là toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức, kết nối; đồng thời thực hành cache, redirect, content negotiation và lỗi truyền tải theo đúng ngữ nghĩa. Trong bài này, HSTS được xem là **một chính sách của user agent hỗ trợ**, bổ sung cho TLS và kiểm soát cách client chọn scheme khi truy cập máy chủ.

> **Ý chính:** HTTPS bảo vệ một kết nối đã được thiết lập đúng. HSTS giúp trình duyệt **không vô tình bắt đầu một kết nối HTTP không mã hóa** tới những host đã được biết phải dùng HTTPS. HSTS không tự cấp chứng chỉ, không mã hóa DNS, không thay thế TLS validation, và không phải chính sách được mọi HTTP client tự động hỗ trợ.

---

## 1. Tình huống mở đầu: người dùng gõ tên miền không có `https://`

Giả sử một người học nhập:

```text
learning.example.test
```

Trình duyệt có thể cần quyết định thử scheme nào trước, phụ thuộc hành vi của browser và cài đặt **HTTPS-First/HTTPS-Only** của nó.

Một chuỗi truy cập không được bảo vệ lúc đầu có thể là:

```http
GET / HTTP/1.1
Host: learning.example.test
```

Sau đó server trên cổng HTTP trả:

```http
HTTP/1.1 301 Moved Permanently
Location: https://learning.example.test/
```

Về chức năng, trình duyệt sẽ đi theo redirect và tải trang qua HTTPS. Tuy nhiên **request HTTP ban đầu và response redirect của nó đã đi qua đường truyền không được TLS bảo vệ**.

Nếu một attacker có khả năng can thiệp vào chặng HTTP ban đầu, attacker có thể cố chặn/sửa redirect hoặc thay nội dung trước khi user agent tới HTTPS. Đây là một nhóm rủi ro thường được gọi là **SSL stripping / HTTPS downgrade**.

### HSTS thay đổi thời điểm ra quyết định

Khi trình duyệt **đã biết** rằng `learning.example.test` là HSTS host, nó có thể đổi:

```text
http://learning.example.test/
```

thành:

```text
https://learning.example.test/
```

**ngay bên trong trình duyệt trước khi tạo HTTP request cleartext**.

Sự khác biệt không nằm ở status `301` hay `308`; khác biệt là **quyết định nâng cấp được thực hiện trước khi liên lạc qua HTTP**.

## 2. HSTS là gì và liên quan tiêu chuẩn nào?

**HTTP Strict Transport Security (HSTS)** được định nghĩa trong **RFC 6797**. Cơ chế gồm:

- Server gửi HTTP response header `Strict-Transport-Security` qua một kết nối HTTPS hợp lệ.
- User agent hỗ trợ, chủ yếu là **web browser**, ghi nhớ một chính sách yêu cầu dùng secure transport cho host đó.
- Trong thời gian hiệu lực chính sách, các URL HTTP tới host áp dụng được nâng cấp sang HTTPS trước khi tạo request.
- User agent áp dụng quy tắc chặt đối với lỗi TLS khi kết nối tới Known HSTS Host.

HSTS là **chính sách phía user agent**, không phải một chế độ mã hóa mới.

### HSTS không biến thành giao thức riêng

HTTP semantics vẫn giữ nguyên:

- `GET` tiếp tục là GET; `POST` tiếp tục là POST.
- `200`, `301`, `308`, `404`, `503` vẫn có nghĩa như trong HTTP.
- `Content-Type`, `Accept`, `Cache-Control`, `Cookie` và body vẫn được xử lý bình thường.
- TLS và certificate validation tiếp tục cung cấp cơ chế bảo vệ/kiểm tra danh tính endpoint.

HSTS chỉ bổ sung ràng buộc: **host này phải được truy cập theo scheme bảo mật phù hợp trong phạm vi thời hạn/chính sách.**

## 3. So sánh HTTPS, redirect và HSTS

| Cơ chế | Vai trò | Khi nào phát huy? | Giới hạn |
| --- | --- | --- | --- |
| **HTTPS/TLS** | Mã hóa, bảo toàn tính toàn vẹn và xác thực TLS peer khi cấu hình đúng | Khi kết nối TLS được thiết lập | Không tự ngăn client thử HTTP ở lần đầu |
| **HTTP → HTTPS redirect** | Server chỉ client chuyển URL | Sau khi server nhận request và trả response | Request HTTP ban đầu có thể bị can thiệp |
| **HSTS đã được browser ghi nhớ** | Browser nâng cấp HTTP URL sang HTTPS trước khi gửi | Với Known HSTS Host | Cần browser đã biết policy hoặc preload |
| **HSTS preload** | Danh sách HSTS được phân phối sẵn cho browser hỗ trợ | Trước khi truy cập lần đầu, với host đã có trong list | Cần được chấp nhận/phân phối; khó gỡ ngay |
| **HTTPS-Only/HTTPS-First browser mode** | Browser chủ động ưu tiên/đòi HTTPS | Theo sản phẩm/cài đặt browser | Không đồng nhất với HSTS do site công bố |

### Một câu hỏi kiểm tra nhanh

Nếu browser nhận một `301` từ HTTP để tới HTTPS, **nó đã thực hiện một chuyến HTTP cleartext**. Nếu browser đã biết HSTS và nâng cấp URL **trước khi gửi**, chuyến HTTP cleartext đó có thể không xảy ra.

Hai hành vi có thể dẫn tới cùng trang HTTPS cuối, nhưng **mức bảo vệ ở bước đầu khác nhau**.

## 4. Response header `Strict-Transport-Security`

Một server HTTPS có thể trả:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
Content-Type: text/html; charset=utf-8
Cache-Control: no-cache

<!doctype html>
<html lang="vi">
  <title>Trang học tập</title>
  <body>Xin chào</body>
</html>
```

Header `Strict-Transport-Security` là nơi server công bố chính sách HSTS.

### Cú pháp minh họa

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Một cấu hình có thêm `preload`:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

**Lưu ý:** `preload` là chỉ thị được hệ sinh thái trình duyệt/preload sử dụng, **không phải cơ chế RFC 6797 tự động đăng ký một host vào preload list**.

### Phân biệt một số header khác

| Header | Mục đích |
| --- | --- |
| `Strict-Transport-Security` | HSTS: yêu cầu browser dùng HTTPS cho host |
| `Location` | Chỉ đích redirect khi response có ngữ nghĩa chuyển hướng |
| `Content-Security-Policy` | Quy tắc bảo vệ nội dung/trình duyệt, không thay HSTS |
| `Cache-Control` | Điều khiển HTTP caching, không phải tuổi HSTS |
| `Set-Cookie: ...; Secure` | Ràng buộc gửi cookie qua secure transport |
| `Referrer-Policy` | Điều khiển thông tin referrer được gửi |
| `Alt-Svc` | Quảng bá dịch vụ/giao thức thay thế; không thay HSTS |

## 5. Điều kiện để browser chấp nhận HSTS

Không phải cứ thấy chuỗi `Strict-Transport-Security` ở bất cứ response nào là browser lập tức tin.

### Tình huống đúng

```text
Browser truy cập https://learning.example.test
    |
    v
TLS handshake + certificate validation đạt
    |
    v
Nhận HTTPS response có Strict-Transport-Security hợp lệ
    |
    v
Lưu/update HSTS policy cho host tương ứng
```

### Tình huống không được tin

```http
HTTP/1.1 301 Moved Permanently
Strict-Transport-Security: max-age=31536000
Location: https://learning.example.test/
```

Nếu response này thực sự được nhận **qua HTTP cleartext**, user agent tuân thủ HSTS **không được lấy header đó làm HSTS policy đáng tin**. Attacker trên đường HTTP có thể thêm hoặc xóa bất kỳ header nào.

### Chứng chỉ TLS có lỗi

Nếu HTTPS handshake không xác thực hợp lệ peer, trình duyệt không được coi response chưa an toàn là một cơ sở đáng tin để ghi policy.

**Nâng cấp sang HTTPS và xác thực chứng chỉ là hai bước bổ sung, không phải lựa chọn thay thế nhau.**

## 6. `max-age`: thời gian ghi nhớ chính sách

Giá trị `max-age` là số nguyên thập phân **không âm** biểu thị **số giây** browser cần duy trì HSTS policy tính từ lúc policy được xử lý theo quy tắc áp dụng.

```http
Strict-Transport-Security: max-age=300
```

Nghĩa là thời gian ghi nhớ **300 giây** (5 phút), không phải 300 mili-giây.

| Giá trị | Ý nghĩa khái niệm |
| --- | --- |
| `max-age=0` | Yêu cầu loại bỏ policy động lưu cho **host hiện tại** |
| `max-age=300` | 5 phút |
| `max-age=86400` | 1 ngày |
| `max-age=604800` | 7 ngày |
| `max-age=31536000` | Khoảng 1 năm (365 ngày) |
| `max-age=-1` | Không hợp lệ theo quy tắc số giây không âm |
| `max-age=1.5` | Không hợp lệ theo cú pháp số nguyên |
| `max-age=soon` | Không hợp lệ |
| Thiếu `max-age` | Không phải policy HSTS hợp lệ |

### Vì sao cần kiểm tra số học?

Một header có giá trị số rất lớn có thể gây overflow trong code tự parse. Browser/HTTP client đúng phải xử lý phòng thủ, không tự hiểu overflow thành số âm hay “hết hạn ngay”.

### HSTS còn thời hạn không đồng nghĩa certificate còn thời hạn

- `max-age`: tuổi **chính sách của browser**.
- `notAfter`: ngày certificate TLS **hết hạn**.
- Session cookie `Max-Age`: tuổi **cookie**.
- `Cache-Control: max-age`: tuổi **freshness của response cache**.

Bốn giá trị **không điều khiển cùng một trạng thái**.

## 7. Chính sách HSTS được làm mới khi nhận response hợp lệ

Giả sử browser nhận:

```http
Strict-Transport-Security: max-age=86400
```

Nó ghi nhớ host trong khoảng 24 giờ theo cơ chế HSTS. Nếu hôm sau, khi policy vẫn được áp dụng hoặc sau một lần truy cập an toàn, browser tiếp tục nhận header hợp lệ:

```http
Strict-Transport-Security: max-age=86400
```

thời hạn có thể được **làm mới từ thời điểm xử lý response mới**. Không có nghĩa policy chỉ tồn tại 24 giờ kể từ lần truy cập đầu tiên rồi tự chấm dứt bất kể các response sau đó.

### Điểm vận hành

Nếu một site HTTPS được truy cập thường xuyên và luôn trả HSTS với `max-age` dài, nhiều browser sẽ tiếp tục giữ policy lâu.

Khi muốn tắt HSTS, **chỉ xóa header** không bảo đảm các browser đã ghi nhớ lập tức quên policy. Cần xử lý thời gian tồn tại, `max-age=0` qua HTTPS hợp lệ và khả năng preload.

## 8. `includeSubDomains`: mở phạm vi tới các host con

Một site ở:

```text
https://example.test
```

trả:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Một browser đã ghi policy cho `example.test` sẽ áp dụng HSTS cả với những host con phù hợp, ví dụ:

```text
app.example.test
api.example.test
legacy.example.test
files.media.example.test
```

### Không yêu cầu từng subdomain tự gửi header

Một parent HSTS policy có `includeSubDomains` vẫn có thể bảo vệ subdomain **ngay cả khi subdomain không tự trả HSTS**.

### Không mở ra những domain không liên quan

Chính sách của `example.test` không tự áp vào:

```text
notexample.test
example.test.attacker.test
other.test
```

Việc match phải theo **ranh giới DNS label**, không phải chuỗi con tùy ý.

### Không có `includeSubDomains`

```http
Strict-Transport-Security: max-age=31536000
```

Policy được công bố cho chính host đó; không tự áp cho mọi host con nếu không có một policy tổ tiên khác đã được ghi nhớ.

## 9. Host con không được đặt HSTS cho host cha

Giả sử:

```text
https://app.example.test
```

trả:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Nó bảo vệ:

```text
app.example.test
media.app.example.test
```

nhưng **không** tự bảo vệ:

```text
example.test
api.example.test
```

### Vì sao?

HSTS là chính sách được ghi cho **host đã cung cấp nó** và có thể mở phạm vi xuống các subdomain. Một subdomain không thể đơn phương nâng quyền để đặt chính sách cho tất cả sibling và parent.

### Một câu hỏi quan trọng khi rollout

Server nào đang phát HSTS: `example.test`, `www.example.test` hay `app.example.test`? Chỉ nhìn thấy header trên `www` **không** chứng minh root domain và `api` cũng đã nằm dưới cùng policy.

## 10. Parent policy và child policy có thể chồng nhau

Ví dụ browser đã lưu:

```text
example.test:
    max-age=31536000
    includeSubDomains=true

api.example.test:
    max-age=86400
```

Nếu `api.example.test` trả:

```http
Strict-Transport-Security: max-age=0
```

điều này có thể xóa policy **riêng của api.example.test** đã lưu động. Nhưng **parent example.test vẫn có includeSubDomains**, nên `api.example.test` vẫn được HSTS bảo vệ.

### Vì sao child không thể “opt out” khỏi parent?

Nếu một site cấp trên đã yêu cầu mọi subdomain chỉ dùng HTTPS, cho phép một host con tự tắt policy ấy sẽ làm giảm ý nghĩa bảo vệ toàn miền.

### Khi cần rollback

Nếu bạn bật `includeSubDomains` ở root quá sớm, rồi phát hiện `legacy.example.test` không hỗ trợ TLS, chỉ cấu hình:

```http
Strict-Transport-Security: max-age=0
```

trên `legacy` **không thể ghi đè** parent policy. Cần giải quyết ở parent/khả năng HTTPS hoặc kế hoạch gỡ policy hợp lệ.

## 11. HSTS áp cho hostname, không áp theo path

Hai URI:

```text
https://app.example.test/login
https://app.example.test/public/images/logo.png
```

thuộc cùng một hostname `app.example.test`.

Nếu host đó đã có HSTS, policy không chỉ áp cho `/login` mà áp cho cả các URL HTTP tương ứng trên host này.

### HSTS không có khái niệm `Path=`

Không thể dùng header:

```http
Strict-Transport-Security: max-age=31536000; Path=/login
```

để giới hạn chuẩn HSTS cho riêng đường dẫn `/login`. `Path` là một khái niệm xuất hiện trong cookie, không phải chỉ thị HSTS theo RFC 6797.

### Hệ quả thiết kế

Trước khi bật HSTS, phải kiểm tra **toàn bộ host** có phục vụ qua HTTPS đúng cách, không chỉ một endpoint đăng nhập.

## 12. HSTS và port: quy tắc dễ hiểu sai

HSTS xác định host theo **tên DNS**, không theo từng path hay từng port. Khi browser định truy cập HTTP tới Known HSTS Host, nó nâng scheme sang HTTPS và xử lý port theo quy tắc HSTS.

Ví dụ minh họa:

| URL được yêu cầu ban đầu | URL sau nâng cấp HSTS |
| --- | --- |
| `http://app.example.test/` | `https://app.example.test/` |
| `http://app.example.test:80/a` | `https://app.example.test:443/a` |
| `http://app.example.test:8080/a` | `https://app.example.test:8080/a` |
| `http://app.example.test:8443/a` | `https://app.example.test:8443/a` |

### Vì sao port tùy biến là rủi ro?

Nếu `app.example.test:8080` chỉ hỗ trợ HTTP cleartext, HSTS có thể làm browser thử **HTTPS tại port 8080**, rồi thất bại vì service không nói TLS.

HSTS không tự chuyển mọi port tùy biến thành 443.

### Lưu ý

Bảng mô tả quy tắc của HSTS-capable user agent theo tiêu chuẩn; browser có thể có chính sách HTTPS-first/proxy/bảo mật bổ sung. Khi test, cần xác nhận **port thực tế trong Network panel hoặc log server**.

## 13. HSTS và địa chỉ IP literal

Theo mô hình HSTS của RFC 6797, việc nhận diện Known HSTS Hosts dựa trên tên host miền; user agent **không ghi nhớ HSTS policy đối với một địa chỉ IP literal** như với DNS hostname.

Ví dụ:

```text
https://192.0.2.10
```

không tương đương việc dùng:

```text
https://app.example.test
```

với HSTS.

### Đừng nghĩ certificate hợp lệ cho IP làm HSTS tự hoạt động như domain

TLS có thể xác thực endpoint ở IP literal bằng certificate có `iPAddress SAN` phù hợp, nhưng **HSTS host policy không vì vậy tự có cùng khả năng áp dụng theo IP**.

### Cách làm tốt hơn trong production

Sử dụng hostname ổn định, certificate SAN phù hợp, HTTPS URL rõ ràng và cơ chế quản trị DNS; không dựa vào HSTS để sửa toàn bộ các API clients dùng IP trực tiếp.

## 14. Browser nhận biết Known HSTS Host ra sao?

Một mô hình đơn giản:

```mermaid
flowchart TD
    A[Người dùng hoặc trang yêu cầu URL] --> B{Scheme là HTTP?}
    B -- Không --> X[Tiếp tục theo scheme và chính sách bảo mật khác]
    B -- Có --> C{Tên DNS có chính sách HSTS hiệu lực?}
    C -- Không --> D[Không có nâng cấp do HSTS]
    C -- Có --> E[Đổi scheme sang HTTPS, xử lý port]
    E --> F[Tạo kết nối TLS]
    F --> G{Chứng chỉ/TLS xác thực đạt?}
    G -- Không --> H[Dừng, không fallback HTTP]
    G -- Có --> I[Gửi HTTP request đã được TLS bảo vệ]
```

Để xác định host có HSTS hay không, user agent có thể xét:

1. Policy đã ghi trực tiếp cho hostname đó.
2. Policy từ parent/superdomain phù hợp có `includeSubDomains`.
3. Dữ liệu preload tích hợp nếu browser hỗ trợ.
4. Thời hạn `max-age` còn hiệu lực.

### Không dùng string prefix tùy ý

`foo.example.test` là subdomain của `example.test`, còn `badexample.test` thì không. Thuật toán match phải tôn trọng **DNS label boundaries** và normalization phù hợp.

## 15. HSTS chỉ có tác dụng khi browser đã biết policy

Đây là **vấn đề lần đầu truy cập** (*first-use problem*).

### Tình huống A: browser chưa biết HSTS

```text
User nhập http://app.example.test
  -> Request HTTP có thể được gửi
  -> Server trả 301 sang HTTPS
  -> HTTPS response trả HSTS
  -> Browser mới ghi nhớ cho lần tiếp theo
```

Attacker có vị trí trên đường truyền **có thể nhằm vào hop HTTP đầu tiên**.

### Tình huống B: browser đã ghi HSTS

```text
User nhập http://app.example.test
  -> Browser nâng cấp nội bộ thành HTTPS
  -> Không cần request HTTP đầu tiên
```

### Tình huống C: tên miền có trong preload list

Một browser hỗ trợ và có bản preload tương ứng có thể coi domain là HSTS **ngay từ trước khi user truy cập lần đầu**.

### Quan trọng

Không phải tất cả browser đều bắt đầu bằng HTTP trong mọi hoàn cảnh: nhiều sản phẩm có hành vi HTTPS-First/HTTPS-Only riêng. Nhưng **khả năng tự nâng cấp của một browser không nên bị nhầm với HSTS policy đã được site truyền thành công**.

## 16. HSTS preload là gì?

**HSTS preload** là cơ chế một số browser/hệ sinh thái phân phối **danh sách domain phải dùng HTTPS** như một phần phần mềm/dữ liệu của user agent.

Khi tên miền được chấp nhận và có trong list mà browser sử dụng:

- Browser biết host phải dùng HTTPS ngay cả trên thiết bị chưa từng vào site.
- Có thể giảm rủi ro downgrade ở lần truy cập đầu tiên.
- Phạm vi subdomain phụ thuộc policy preload cụ thể.

### `preload` trong header không tự hoàn tất đăng ký

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

Đây là một cấu hình thường thấy ở những site muốn đủ điều kiện preload, nhưng chỉ thêm token `preload` **không đồng nghĩa domain ngay lập tức xuất hiện trong browser preload list**.

Quá trình còn cần:

- Đáp ứng tiêu chí của chương trình preload đang áp dụng.
- Chủ quản domain chủ động yêu cầu/được chấp nhận.
- Danh sách được phân phối qua các phiên bản cập nhật của user agent.

### Tiêu chí có thể thay đổi

Các chương trình preload thường yêu cầu HTTPS đúng trên root/subdomains, chuyển hướng HTTP hợp lệ, thời gian `max-age` đủ dài và `includeSubDomains`. **Không coi một con số duy nhất là điều kiện bất biến cho mọi browser qua mọi thời kỳ**; kiểm tra tài liệu chương trình khi triển khai thực tế.

## 17. Cân nhắc kỹ trước khi preload toàn miền

Preload có ưu điểm bảo vệ từ lần truy cập đầu, nhưng đánh đổi là **cam kết vận hành lâu dài**.

Ví dụ một tổ chức sở hữu:

```text
example.test
app.example.test
api.example.test
legacy.example.test
printer.example.test
internal.example.test
```

Nếu root được preload với hiệu lực subdomain, mọi host con phù hợp đều phải có kế hoạch HTTPS khi browser truy cập.

### Các host dễ bị bỏ sót

- Trang cũ chỉ có HTTP.
- Dịch vụ tại port 8080 không hỗ trợ TLS.
- Subdomain dành cho môi trường phát triển/staging.
- Thiết bị nhúng không có TLS/certificate hợp lệ.
- Host phục vụ tài nguyên từ vendor/CDN không cấu hình custom-domain certificate.
- Các dịch vụ được truy cập qua browser từ mạng nội bộ nhưng chưa có DNS/TLS hoàn chỉnh.
- Subdomain do đội khác quản trị không nằm trong quy trình kiểm kê.

### Hệ quả

Một policy bảo mật đúng ở tầng browser có thể làm **một dịch vụ nội bộ không truy cập được** nếu hạ tầng chưa sẵn sàng. Vì vậy quyết định preload phải có **owner DNS và các subdomain** tham gia, không chỉ người quản lý một web frontend.

## 18. Gỡ HSTS: `max-age=0` và giới hạn rollback

Với một **policy động** đã được ghi cho chính host:

```http
Strict-Transport-Security: max-age=0
```

được gửi **qua HTTPS xác thực hợp lệ** có ý nghĩa yêu cầu browser xóa policy HSTS động của host đó.

### Những giới hạn quan trọng

1. Browser phải **nhận được response HTTPS hợp lệ** chứa header đó.
2. Nếu certificate đã hỏng và browser không thể thiết lập HTTPS, việc gửi `max-age=0` trở nên khó khăn.
3. Nếu parent vẫn có `includeSubDomains`, child vẫn được policy parent bảo vệ.
4. Nếu domain vẫn nằm trong **preload list**, việc gửi `max-age=0` có thể không loại bỏ chính sách preload tích hợp.
5. Không thể ép mọi browser đang offline xóa trạng thái ngay lập tức.

### Vì vậy rollback phải được thiết kế từ đầu

Giữ HTTPS hoạt động trong quá trình giảm `max-age`; có thể cần chờ chính sách cũ hết hạn trên nhiều user agents. Với preload, cần quy trình gỡ khỏi danh sách và chờ các browser cập nhật, thời gian không nhất thiết tức thì.

**Không nên bật `max-age` nhiều năm và `includeSubDomains` trên root khi chưa có kế hoạch vận hành đồng bộ.**

## 19. HSTS và lỗi certificate: “không cho bấm bỏ qua”

Một mục tiêu an toàn của HSTS là tránh user agent tiếp tục bằng đường không tin cậy khi host bắt buộc HTTPS.

Nếu kết nối tới Known HSTS Host gặp lỗi xác thực TLS/certificate, user agent tuân thủ quy tắc HSTS phải **không cho phép người dùng tùy tiện bỏ qua lỗi rồi tiếp tục theo cách phá ràng buộc bảo mật**.

### Các ví dụ gây lỗi

- Chứng chỉ hết hạn.
- Hostname trong URL không khớp SAN.
- CA không tin cậy.
- Chuỗi chứng chỉ không hợp lệ.
- TLS endpoint bị cấu hình sai.

### Đừng “sửa” bằng cách HTTP fallback

```text
HSTS yêu cầu HTTPS
  -> TLS certificate failed
  -> fallback http://
```

là điều HSTS được thiết kế để chống lại.

### Lưu ý triển khai

Giao diện thông báo lỗi, hành vi enterprise policy và cách browser quản lý HSTS có thể khác nhau. Không viết test phụ thuộc vào một câu chữ cụ thể trên màn hình lỗi; hãy kiểm tra **không có request cleartext và không có bypass không an toàn** theo policy.

## 20. Redirect HTTP → HTTPS vẫn nên được cấu hình

Một HSTS deployment tốt thường vẫn có listener HTTP phục vụ **một redirect an toàn** cho các client chưa có HSTS hoặc không hỗ trợ HSTS:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/articles/42
Content-Length: 0
```

Sau khi tới HTTPS:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=86400
Content-Type: text/html; charset=utf-8

...
```

### Vì sao cần cả hai?

- Redirect phục vụ URL HTTP được truy cập từ client chưa biết HSTS.
- HSTS làm giảm việc gửi HTTP ở **những lần tiếp theo** hoặc ngay lần đầu nếu đã preload.
- Certificate validation bảo đảm endpoint HTTPS thực sự đúng host.
- Browser security policy và application authorization tiếp tục bảo vệ các lớp khác.

### Không đặt HSTS chỉ trên HTTP 301

Header `Strict-Transport-Security` trên response cleartext **không phải cách học HSTS hợp lệ**. Hãy bảo đảm header xuất hiện trên **HTTPS response**.

## 21. Chọn `301`, `302`, `307` hay `308` không thể tùy tiện

Các redirect status có ngữ nghĩa method/body khác nhau:

| Status | Ý nghĩa tổng quát | Điểm liên quan đến request body |
| --- | --- | --- |
| `301 Moved Permanently` | Redirect lâu dài | User agent có thể chuyển POST sang GET theo quy tắc tương thích |
| `302 Found` | Redirect tạm thời | Có thể chuyển POST sang GET theo lịch sử triển khai |
| `303 See Other` | Đi tới resource khác | Thường dùng GET/HEAD để theo đích |
| `307 Temporary Redirect` | Redirect tạm giữ method | Không được đổi method khi follow |
| `308 Permanent Redirect` | Redirect lâu dài giữ method | Không được đổi method khi follow |

### Với một GET thông thường

`301` hoặc `308` tới HTTPS đều có thể hợp lý tùy chiến lược canonicalization/cache.

### Với POST có body nhạy cảm

Không dựa vào redirect để bảo vệ body đã gửi ban đầu qua HTTP. Hãy:

- Đảm bảo client bắt đầu với `https://`.
- Không cho gửi token/credential qua HTTP.
- Kiểm soát HTTP client khi follow redirect.
- Không tự gửi lại body không replayable hoặc operation không lũy đẳng.

**HSTS áp dụng cho bước nâng scheme ở user agent; redirect là response HTTP do server gửi.** Hai hoạt động không có ngữ nghĩa hoàn toàn giống nhau.

## 22. Không gửi credential trước khi redirect xảy ra

Một request HTTP sai cách:

```http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"username":"demo","password":"sensitive-example"}
```

Ngay cả khi server lập tức trả `308` tới HTTPS, **body đã có thể đi qua kênh HTTP không mã hóa**.

### Cách thiết kế an toàn

- Form action và API URL phải là HTTPS ngay từ nguồn.
- Fetch/AJAX endpoint dùng HTTPS.
- Mobile/Java backend client kiểm tra URI scheme trước khi gửi token/body.
- Session cookies gắn `Secure` phù hợp.
- Không để HTTP listener xử lý request nhạy cảm thay vì chỉ redirect/từ chối.
- HSTS bổ sung bảo vệ cho browser đã biết policy.

### Không tuyệt đối hóa browser HSTS

Một Java client không có cơ chế HSTS tự động vẫn có thể gửi `http://` nếu code cho phép. Server-side redirect không thể mã hóa hồi tố request đã đi cleartext.

## 23. HSTS không tự bật `Secure` cho cookie

Server có thể gửi:

```http
Set-Cookie: session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Ba thuộc tính:

- `Secure`: giới hạn cookie theo secure transport.
- `HttpOnly`: hạn chế JavaScript truy cập cookie qua API như `document.cookie`.
- `SameSite`: điều chỉnh phạm vi gửi cookie ở ngữ cảnh site/cross-site.

HSTS hoạt động trên **scheme của URL khi truy cập host**. Nó không thay thế các thuộc tính cookie trên.

### Vì sao vẫn cần `Secure`?

- Cookie policy có ngữ nghĩa riêng.
- HSTS có thể chưa được ghi trên browser mới.
- Một số clients không hỗ trợ HSTS.
- Cấu hình site có thể thay đổi hoặc subdomain có policy khác.
- Defense in depth giúp giảm rủi ro lộ session qua transport không mong muốn.

### HSTS không chữa XSS hoặc CSRF

Một trang HTTPS với HSTS vẫn có thể có XSS, CSRF hoặc authorization bug. `HttpOnly` cũng không ngăn toàn bộ tác dụng của XSS; chống CSRF cần chiến lược riêng.

## 24. HSTS, mixed content và CSP

Một trang an toàn:

```text
https://app.example.test/dashboard
```

có thể chứa tài nguyên HTTP:

```html
<script src="http://cdn.example.test/widget.js"></script>
```

Đây là vấn đề **mixed content**: một tài nguyên được yêu cầu qua scheme không bảo mật từ một ngữ cảnh bảo mật.

### HSTS giúp trong một số trường hợp

Nếu `cdn.example.test` cũng đã nằm trong HSTS policy phù hợp, user agent có thể tự nâng cấp URL HTTP của tài nguyên đó trước khi gửi request.

### Nhưng HSTS không đủ cho mọi nguồn

Nếu script đến từ **third-party domain** không có HSTS hoặc browser không thể nâng cấp an toàn, mixed content vẫn là vấn đề. Browser hiện đại còn có chính sách mixed-content blocking/upgrading tùy loại nội dung.

### CSP `upgrade-insecure-requests`

Một response có thể dùng:

```http
Content-Security-Policy: upgrade-insecure-requests
```

Đây là chính sách **nội dung/browser** để nâng cấp một số URL insecure trong ngữ cảnh trang, khác với HSTS:

| Cơ chế | Phạm vi chính |
| --- | --- |
| HSTS | Gắn yêu cầu HTTPS với một DNS host/subdomain trong thời hạn |
| CSP `upgrade-insecure-requests` | Điều chỉnh URL tài nguyên/điều hướng trong ngữ cảnh document theo CSP |
| Mixed content policy | Browser chặn/nâng cấp những insecure subresources nhất định |
| HTTP redirect | Server chỉ đích chuyển sau khi nhận request |

Không dùng CSP thay cho HSTS hoặc bỏ sửa các URL `http://` hardcode trong ứng dụng.

## 25. HSTS và DNS/SNI/IP metadata

HSTS không mã hóa DNS query hay mọi metadata mạng. Nó chỉ hướng user agent dùng HTTPS cho host áp dụng.

Khi một request đi qua HTTPS, thông thường:

- HTTP method, path, query, headers và body được bảo vệ trên chặng TLS.
- IP đích/port và kích thước/timing traffic vẫn có thể quan sát.
- DNS có thể không được mã hóa nếu dùng DNS truyền thống.
- Tên host trong SNI có thể lộ nếu không dùng cơ chế phù hợp như ECH.
- TLS endpoint hợp lệ vẫn đọc được plaintext sau giải mã.

### Phân biệt hai câu hỏi

**HSTS:** “Có gửi request qua HTTP cleartext đến host này không?”

**DNS privacy/ECH:** “Tôi có lộ những metadata nào khi tìm đường hoặc tạo kết nối?”

HSTS **không tự** giải quyết câu hỏi thứ hai.

## 26. HSTS không chứng minh website đáng tin hoặc user được phép

Một trang phishing có thể có:

```text
https://login-brand-fake.example.test
```

với chứng chỉ TLS hợp lệ cho **đúng tên miền giả** và có HSTS. Điều này không chứng minh đó là website của thương hiệu thật.

### HSTS không thay thế

- Authentication và authorization của ứng dụng.
- Kiểm tra quyền truy cập tài nguyên theo tenant/user.
- Validation và chống SQL injection.
- Output encoding/CSP chống XSS.
- CSRF defenses.
- Rate limiting.
- Secret management và log redaction.
- Bảo vệ dữ liệu lưu trữ.
- Idempotency của các thao tác ghi sau timeout.

**HTTPS + HSTS là hai lớp bảo vệ đường truyền/định hướng kết nối**, không phải chứng nhận tính an toàn tổng thể của ứng dụng.

## 27. TLS termination tại CDN hoặc reverse proxy

Một kiến trúc thực tế:

```mermaid
flowchart LR
    B[Browser] -- "HTTPS / HSTS áp cho tên công khai" --> C[CDN hoặc Edge]
    C -- "TLS riêng hoặc HTTP nội bộ" --> G[Gateway]
    G -- "TLS/mTLS hoặc hop nội bộ" --> A[Application]
```

### HSTS được nhìn từ browser

Browser nhận response qua **kết nối HTTPS phía public edge**. Header `Strict-Transport-Security` có thể do application tạo rồi được proxy chuyển tiếp, hoặc edge tự thêm.

Điều quan trọng là **response cuối tới browser qua kết nối bảo mật hợp lệ và có header đúng cho host public**.

### HSTS không mã hóa hop tiếp theo

Nếu edge gọi origin bằng HTTP cleartext:

```text
Browser --HTTPS--> CDN --HTTP--> Origin
```

HSTS không tự biến chặng CDN → origin thành HTTPS. Muốn bảo vệ hop đó phải cấu hình TLS/mTLS và xác thực origin riêng theo threat model.

### Những lỗi triển khai thường gặp

- Edge thêm HSTS ở một route nhưng không ở error responses.
- Origin chỉ thêm HSTS khi trực tiếp nhận HTTPS; khi sau proxy nhận HTTP thì vô tình bỏ header.
- Proxy thay đổi `Host` hoặc URL scheme không đúng.
- Edge trả certificate không bao phủ custom domain.
- Một số CDN POP dùng config cũ.
- HTTP → HTTPS redirect thành vòng lặp do ứng dụng tin sai proxy headers.

## 28. `X-Forwarded-Proto` và nhận biết scheme sau proxy

Ứng dụng đằng sau reverse proxy có thể nhận HTTP nội bộ trong khi user đã kết nối HTTPS với edge.

Proxy có thể thêm:

```http
Forwarded: proto=https;host=app.example.test
X-Forwarded-Proto: https
```

Các header này giúp server suy ra scheme **tại ranh giới public**, nhưng chỉ được tin khi đến từ **proxy tin cậy có chính sách lọc/ghi đè**.

### Kịch bản redirect loop

```text
Browser: HTTPS -> Edge
Edge: HTTP -> Application
Application thấy HTTP -> redirect sang HTTPS
Browser: HTTPS -> Edge -> HTTP -> Application
Application lại redirect ...
```

### Khắc phục

1. Quy định **một nơi sở hữu** HTTP → HTTPS redirect ở public edge.
2. Nếu application phải biết scheme bên ngoài, chỉ tin forwarded headers từ proxy được cấu hình.
3. Strip/overwrite những forwarded headers do client ngoài Internet tự gửi.
4. Không dùng giá trị `X-Forwarded-Proto: https` của client làm bằng chứng rằng kết nối đã được TLS xác thực.
5. Test redirect, HSTS và absolute URL generation theo đường đi thực tế.

## 29. Header HSTS cần xuất hiện ở những response nào?

Một browser học HSTS qua HTTPS response hợp lệ; không nhất thiết phải là `200 OK` duy nhất.

Ví dụ các response HTTPS có thể phát HSTS:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=86400
```

```http
HTTP/1.1 404 Not Found
Strict-Transport-Security: max-age=86400
```

```http
HTTP/1.1 503 Service Unavailable
Strict-Transport-Security: max-age=86400
```

### Lợi ích của cấu hình nhất quán

- Trang/endpoint nào user truy cập qua HTTPS cũng có thể giúp ghi/làm mới policy.
- Một response lỗi không vô tình thiếu policy trong quá trình học HSTS.
- Security headers dễ được kiểm tra tập trung.

### Nhưng không có nghĩa tất cả response phải có body

Ví dụ `204 No Content` hoặc `HEAD` có thể có headers mà không có response body. HSTS là **response header**, không phụ thuộc body JSON/HTML cụ thể.

### Phạm vi

Mỗi host phát header phải có policy riêng phù hợp; không thể dùng HSTS từ một host để đặt chính sách trực tiếp cho các sibling domain.

## 30. Nhiều HSTS headers hoặc header sai cú pháp

Các response có thể bị cấu hình trùng:

```http
Strict-Transport-Security: max-age=300
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Điều này gây **mơ hồ và phụ thuộc quy tắc xử lý của user agent**; không nên chủ ý gửi nhiều chính sách xung đột.

### Một số trường hợp sai

```http
Strict-Transport-Security: includeSubDomains
```

thiếu `max-age`.

```http
Strict-Transport-Security: max-age=-1
```

giá trị âm không hợp lệ.

```http
Strict-Transport-Security: max-age=tomorrow
```

không phải số giây.

### Nguyên tắc vận hành

- Phát **một** policy nhất quán trên public HTTPS response.
- Để một tầng được giao trách nhiệm phát/ghi đè policy.
- Kiểm tra header có bị proxy/CDN nhân đôi hoặc gộp sai không.
- Không kỳ vọng browser đoán đúng ý định khi header không hợp lệ.
- Kiểm tra response ở nhiều route, status và POP.

## 31. HSTS khác HTTP `301` được cache

Một redirect lâu dài có thể được cache theo HTTP caching rules:

```http
HTTP/1.1 301 Moved Permanently
Location: https://app.example.test/
Cache-Control: max-age=86400
```

HSTS cũng có thời hạn `max-age`, nhưng **không dùng cùng cơ chế freshness của HTTP cache**.

| Thuộc tính | Cache của 301 | HSTS |
| --- | --- | --- |
| Dữ liệu được nhớ | Redirect response/đích Location | Yêu cầu dùng HTTPS cho host |
| Phạm vi | URI/cache key theo quy tắc HTTP | Host và subdomains theo policy |
| Thời hạn | `Cache-Control`/HTTP cache semantics | `Strict-Transport-Security: max-age` |
| Gắn với một path | Có thể | Không |
| Chống HTTP request trước khi tới server | Có thể giúp với URI đã cache nhưng không tạo host-wide HSTS guarantee | Nâng cấp theo Known HSTS Host |
| Chặn bỏ qua lỗi certificate | Không phải mục tiêu của 301 cache | Là một phần bảo vệ HSTS |

### Xóa browser cache không nhất thiết xóa HSTS state

HSTS có thể được browser lưu như một loại security state riêng. Cách xóa/quan sát phụ thuộc sản phẩm/browser version; không dựa vào “clear cache” để bảo đảm mọi HSTS policy đã biến mất.

## 32. HSTS, browser profiles và privacy

HSTS state thuộc **user agent/profile**, và việc lưu trữ/đồng bộ/xóa có thể khác nhau giữa browser, chế độ riêng tư và cấu hình.

### Điều nên biết khi test

- Test với một profile mới và một profile đã từng vào site có thể cho kết quả khác.
- Một browser có preload list tích hợp có thể nâng cấp URL dù profile mới.
- Browser có HTTPS-Only mode có thể nâng cấp request ngay cả khi **không có HSTS**.
- Developer tools có thể hiển thị một redirect “nội bộ” do HSTS hoặc tính năng browser, không phải redirect response server.
- Xóa cookies không nhất thiết reset mọi chính sách security được browser lưu.

### Phân biệt “được browser tự nâng cấp” và “server trả 301”

Kiểm tra Network panel, URL ban đầu, request thực sự tới HTTP endpoint và server access log. Đừng kết luận HSTS đã hoạt động chỉ vì address bar cuối cùng có `https://`.

## 33. HSTS với Java `HttpClient` và các client không phải browser

Một **Java `HttpClient`** thông thường không tự có chính sách lưu HSTS như web browser. Việc một HTTPS response gửi header:

```http
Strict-Transport-Security: max-age=31536000
```

không làm một Java client bất kỳ tự động nâng tất cả URI `http://` ở lần sau.

### Nguyên tắc cho API client

- Cấu hình URL endpoint bắt đầu bằng `https://`.
- Từ chối URL `http://` khi gửi token, credential hoặc dữ liệu nhạy cảm.
- Không trông cậy server redirect để “sửa” request ban đầu.
- Không tắt certificate/hostname verification.
- Kiểm soát redirect tới hostname/scheme khác.
- Nếu muốn HSTS semantics cho client tùy biến, phải triển khai đúng cơ chế policy storage, matching và expiry, nhưng thường **HTTPS-only endpoint policy** đơn giản hơn cho API client.

### Không nhầm hai chức năng

**TLS validation mặc định của Java** giúp xác thực server khi đã dùng HTTPS. Nó **không tương đương tự lưu HSTS** từ `Strict-Transport-Security`.

## 34. Java: chặn URI HTTP trước khi gửi request

Ví dụ Java 11+ sau minh họa một API client chỉ cho phép HTTPS.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;

public class HttpsOnlyApiClient {
    private static final Set<String> ALLOWED_HOSTS = Set.of(
        "api.learning.example.test"
    );

    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public HttpResponse<String> getLesson(URI uri)
            throws IOException, InterruptedException {
        validateTarget(uri);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        // Nếu API trả redirect, caller cần đánh giá Location riêng.
        // Không chuyển token/body tự động sang host khác.
        return response;
    }

    static void validateTarget(URI uri) {
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                "Only HTTPS URLs are allowed");
        }
        if (uri.getHost() == null ||
                !ALLOWED_HOSTS.contains(
                    uri.getHost().toLowerCase(java.util.Locale.ROOT))) {
            throw new IllegalArgumentException(
                "Destination host is not allowed");
        }
        if (uri.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Credentials must not be embedded in URL");
        }
    }

    public static void main(String[] args) throws Exception {
        HttpsOnlyApiClient client = new HttpsOnlyApiClient();

        // URI sau chỉ là hostname minh họa,
        // không được giả định là endpoint thực.
        URI uri = URI.create(
            "https://api.learning.example.test/lessons/42");

        HttpResponse<String> response = client.getLesson(uri);
        System.out.println("Status: " + response.statusCode());
    }
}
```

### Điểm cần đọc đúng

1. `validateTarget` chặn `http://` **trước khi mở kết nối**, tương tự mục tiêu tránh gửi cleartext nhưng **không phải HSTS cache implementation**.
2. Host allowlist là **chính sách ứng dụng**, không thay certificate validation.
3. `HttpClient` không bật `trustAll` hoặc tắt hostname verification.
4. `Redirect.NEVER` để code không âm thầm chuyển sang host/scheme ngoài phạm vi.
5. Trong production, nếu có credentials, vẫn cần auth lifecycle, log redaction, timeout/retry budget.
6. URI ví dụ dùng `.test` và không nhằm chạy tới một server cụ thể.

### Không tự biến redirect thành retry POST

Với một `POST` thanh toán, response `307`/`308` giữ method/body khi follow; client vẫn phải kiểm tra khả năng replay, idempotency và danh tính đích. HSTS không cung cấp chống lặp nghiệp vụ.

## 35. Ví dụ cấu hình reverse proxy: HTTP redirect và HTTPS HSTS

Mẫu **NGINX minh họa** (không phải cấu hình đã được kiểm thử cho một hệ thống thật):

```nginx
# Listener HTTP chỉ chuyển về HTTPS.
server {
    listen 80;
    server_name app.example.test;

    # Canonical host cố định để tránh dựa vào Host không tin cậy.
    return 308 https://app.example.test$request_uri;
}

# Listener HTTPS: chứng chỉ và private key cần được quản lý thật.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /secure/certs/app-fullchain.pem;
    ssl_certificate_key /secure/keys/app-privkey.pem;

    # Bắt đầu thử nghiệm với thời hạn ngắn.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

### Giải thích

- Redirect `308` chỉ có tác dụng khi client vẫn gửi HTTP.
- HSTS được thêm trên **HTTPS response**, không phải chỉ trên response từ listener 80.
- `always` ở ví dụ giúp header được thêm rộng hơn trên các status, tùy logic cấu hình NGINX hiện hành.
- `max-age=300` phù hợp cho giai đoạn thử nghiệm ban đầu.
- `proxy_pass http://127.0.0.1:8080` chỉ là ví dụ loopback; với network hop thực phải đánh giá TLS/mTLS cho upstream theo threat model.
- `server_name`/canonical redirect cần được thiết kế để tránh các host không mong muốn.
- Cấu hình cần được kiểm tra cùng các `location`, `add_header` khác, vì cơ chế inheritance có thể làm header không xuất hiện ở route cụ thể.

### Đừng copy nguyên lên production

Bạn cần kiểm tra certificate chain, DNS, port, redirect, security headers, proxy trust, deployment topology và syntax theo phiên bản NGINX của môi trường.

## 36. Quy trình rollout HSTS theo giai đoạn

Một cách thận trọng:

### Giai đoạn 0 — Sẵn sàng HTTPS

- Toàn bộ host mục tiêu có HTTPS với certificate hợp lệ.
- HTTP → HTTPS redirect hoạt động.
- Không còn form/API gửi credential qua HTTP.
- Mixed content chính yếu đã được sửa.
- Certificate renewal/monitoring đã sẵn sàng.
- CDN và origin đã được đánh giá trust boundary.

### Giai đoạn 1 — `max-age` ngắn trên một host

```http
Strict-Transport-Security: max-age=300
```

Kiểm tra trên nhiều browser/OS/mạng/proxy, kể cả phản hồi lỗi.

### Giai đoạn 2 — Tăng thời hạn

Ví dụ quy trình nội bộ:

```text
5 phút -> 1 ngày -> 1 tuần -> một thời hạn dài
```

Đây là **lộ trình minh họa**, không phải yêu cầu cứng từ RFC. Chọn theo độ tin cậy vận hành, mức độ rủi ro và nhu cầu bảo mật.

### Giai đoạn 3 — Xem xét `includeSubDomains`

Chỉ bật khi đã kiểm kê **mọi subdomain liên quan** và xác nhận chúng có đường HTTPS đúng trong mọi tình huống.

### Giai đoạn 4 — Cân nhắc preload

Đánh giá:

- Lợi ích bảo vệ lần truy cập đầu tiên.
- Toàn bộ subdomain và owner.
- Năng lực rotation certificate.
- Khả năng phục hồi khi có lỗi.
- Quy trình đăng ký và gỡ preload.
- Rủi ro browser update chậm.

**Không bật preload theo thói quen chỉ vì nhìn thấy một mẫu cấu hình trên mạng.**

## 37. Kịch bản rollout sai: một subdomain cũ bị khóa

Giả sử:

```text
example.test             HTTPS OK
app.example.test         HTTPS OK
api.example.test         HTTPS OK
legacy.example.test      HTTP only
```

Một kỹ sư bật tại root:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Browser đã nhận policy này sẽ cố dùng HTTPS với `legacy.example.test`. Nếu legacy host không hỗ trợ TLS/certificate hợp lệ, user không thể truy cập như trước.

### Không thể sửa hoàn toàn chỉ trên legacy

Đặt `max-age=0` tại legacy không ghi đè parent policy còn hiệu lực. Nếu legacy chỉ HTTP, browser còn không thể tin một HSTS response cleartext từ nó.

### Phương án đúng

- Tốt nhất: cung cấp HTTPS hợp lệ cho legacy host.
- Nếu chưa sẵn sàng: **không bật `includeSubDomains` ở root**.
- Với policy đã ghi: giảm/gỡ policy của parent qua HTTPS hợp lệ và xét thời hạn/thiết bị có preload.
- Có kế hoạch truyền thông và xử lý các browser đã ghi chính sách dài hạn.

## 38. Các dấu hiệu cấu hình HSTS đang có vấn đề

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Browser tự vào HTTPS dù server port 80 không thấy request | HSTS, preload hoặc HTTPS-only browser mode | Xem browser security state và server logs |
| Browser báo certificate lỗi, không có tùy chọn bỏ qua | Known HSTS Host | Sửa chain/SAN/expiry/trust |
| `curl` vào HTTP nhưng browser vào HTTPS | curl không áp policy HSTS giống browser | Kiểm tra `curl --hsts`/browser state |
| Header chỉ xuất hiện ở `200` | Reverse proxy thiếu `always` hoặc override | Kiểm tra `404`/`503` |
| Root HTTPS được nhưng subdomain hỏng | `includeSubDomains` quá rộng hoặc certificate không đủ | Kiểm tra từng subdomain |
| Gỡ header mà browser vẫn cưỡng bức HTTPS | Policy đã ghi chưa hết hạn hoặc preload | Kiểm tra `max-age` và preload |
| Browser mới cũng tự nâng cấp domain | Có thể preload hoặc HTTPS-first mode | Phân biệt nguồn nâng cấp |
| Client Java vẫn gọi HTTP | Java không tự áp HSTS browser | Ép HTTPS trong code/config |
| HTTPS redirect loop qua proxy | App nhận sai scheme bên ngoài | Kiểm tra trusted forwarded headers |
| Một vùng CDN không có HSTS header | Config chưa đồng bộ, cache/edge behavior | Test theo POP/region |
| Nâng cấp `:8080` sang HTTPS thất bại | Port tùy biến không hỗ trợ TLS | Kiểm tra quy tắc HSTS port |
| HSTS trên response HTTP không có tác dụng | Header cleartext bị bỏ qua | Phát từ HTTPS response |

Không kết luận nguyên nhân chỉ từ thanh địa chỉ hiển thị `https://`. Cần phân biệt **HSTS, preload, browser feature, redirect và canonicalization**.

## 39. Thực hành `curl`: kiểm tra header và redirect

Các lệnh dùng `app.example.test` làm **placeholder**. Cần thay bằng endpoint được phép thử nghiệm với certificate hợp lệ.

### 39.1. Xem header HTTPS

```bash
curl -I \
  https://app.example.test/
```

Quan sát:

```http
Strict-Transport-Security: max-age=300
```

Dùng `-I` gửi HEAD; một số backend có chính sách method khác GET. Để xem response GET đầy đủ header, dùng:

```bash
curl -i \
  https://app.example.test/
```

### 39.2. Xem HTTP redirect mà không gửi credential

```bash
curl -I \
  http://app.example.test/
```

Dự kiến:

```http
HTTP/1.1 301 Moved Permanently
Location: https://app.example.test/
```

hoặc status redirect phù hợp khác đã được cấu hình.

**Không gửi bearer token, cookie hoặc body nhạy cảm qua lệnh HTTP này.**

### 39.3. Kiểm tra HTTPS và redirect cùng scheme

```bash
curl -v \
  --location \
  --proto '=https' \
  --proto-redir '=https' \
  --max-redirs 3 \
  https://app.example.test/
```

Lệnh chỉ cho HTTPS trong tập protocol được phép; nó không tự kiểm tra host allowlist cho toàn bộ redirect.

### 39.4. Thử chế độ HSTS của curl khi có hỗ trợ

Một số phiên bản/build curl hỗ trợ:

```bash
curl -v \
  --hsts /path/to/test-hsts-cache.txt \
  https://app.example.test/
```

Sau khi được tiếp xúc với một HTTPS response có HSTS hợp lệ, bạn có thể dùng cùng HSTS cache file ở lần gọi sau để quan sát cách curl xử lý host policy, **nếu phiên bản/build đang dùng hỗ trợ chức năng ấy**.

### Giới hạn thử nghiệm với curl

- Không mặc định `curl` ghi nhớ HSTS như browser giữa mọi lần chạy.
- Tùy phiên bản, hỗ trợ `--hsts` và cách lưu trạng thái có thể khác.
- Không dùng `--insecure` để tạo “HSTS thành công” trên certificate giả.
- Việc có header không chứng minh HSTS đã được mọi browser ghi nhớ.
- Test với hostname/port thật và data test, không suy hoạt động chỉ từ placeholder.

## 40. Kiểm thử trong browser: phân biệt nâng cấp nội bộ và redirect thật

Một cách kiểm thử:

1. Dùng endpoint HTTPS test có HSTS `max-age` ngắn, certificate hợp lệ.
2. Mở trang HTTPS để browser có cơ hội ghi policy.
3. Dùng Network panel/DevTools kiểm tra response HTTPS thực sự có header.
4. Sau đó điều hướng tới `http://app.example.test/path`.
5. Quan sát browser có gửi HTTP request tới port 80 hay tự nâng cấp trước network.
6. So sánh với server access log của HTTP listener.
7. Dùng profile mới hoặc một hostname khác được kiểm soát để đối chứng.
8. Kiểm tra browser có **HTTPS-Only/HTTPS-First** hoặc preload policy riêng không.

### Đừng phụ thuộc vào một giao diện cụ thể

Tên menu để xem HSTS state và cách DevTools thể hiện “internal redirect” thay đổi theo browser/version. Đừng diễn giải một screenshot là bằng chứng duy nhất.

### Quan trọng khi đánh giá SSL-stripping risk

Nếu bạn chỉ kiểm tra **sau khi browser đã học HSTS**, bạn không kiểm tra được first-use problem. Để đánh giá lần đầu, cần xem **preload status và hành vi browser/profile chưa có policy**, trong môi trường thử nghiệm hợp pháp.

## 41. HSTS preload và quyền quản trị tên miền

Một đơn vị có thể dùng nhiều nhóm quản trị DNS:

```text
example.test
├── www.example.test       (Web team)
├── api.example.test       (API team)
├── internal.example.test  (Infra team)
├── old.example.test       (Legacy team)
└── vendor.example.test    (External vendor)
```

Nếu root được preload với toàn subdomain, quyết định ảnh hưởng tới **tất cả nhóm**.

### Một checklist quản trị

- Ai có quyền thay đổi HSTS tại root?
- Ai sở hữu mỗi subdomain?
- Có host nào trả HTTP vì nhu cầu tương thích cũ không?
- Có thiết bị/agent không thể cập nhật certificate không?
- Có subdomain trỏ tới vendor CDN với certificate cần cấp riêng không?
- Có private network name dùng chung domain public không?
- Có quy trình backup, certificate rotation và cảnh báo trước hạn không?
- Có chính sách domain lifecycle để tránh hostname bị bỏ quên/tái sử dụng không?
- Có kế hoạch rollback và truyền thông nếu preload gây gián đoạn không?

**Bật preload toàn miền là quyết định về khả năng vận hành của domain**, không chỉ là một dòng header.

## 42. Không nhầm HSTS với các HTTP status, header và chức năng khác

| Tình huống | HSTS có liên quan thế nào? |
| --- | --- |
| `404 Not Found` qua HTTPS | Vẫn có thể gửi HSTS để duy trì policy |
| `401 Unauthorized` | Đây là auth ứng dụng, không phải lỗi HSTS |
| `403 Forbidden` | Đây là authorization, không phải lỗi TLS |
| `429 Too Many Requests` | Rate limiting, không được HSTS giải quyết |
| `503 Service Unavailable` | Server overload/bảo trì, có thể vẫn phát HSTS |
| `Retry-After` | Định thời điểm retry, không phải thời hạn HSTS |
| `ETag` / `If-None-Match` | Cache validation, không phải chính sách HTTPS |
| `Vary` | Ảnh hưởng cache key, không quyết định HSTS host policy |
| `Set-Cookie` | Session/auth data, có chính sách Secure riêng |
| `Location` | Đích redirect khi status hỗ trợ |
| `Content-Type` / `Accept` | Media type/negotiation, độc lập transport |
| `Alt-Svc` | Alternative service/giao thức, không tự cưỡng bức HTTPS |
| HTTP/2 hoặc HTTP/3 | Framing/transport khác; phải có security policy phù hợp |

### Một ví dụ

```http
HTTP/1.1 503 Service Unavailable
Strict-Transport-Security: max-age=86400
Retry-After: 30
Content-Type: application/problem+json

{"title":"Service Unavailable","status":503}
```

- `503`: dịch vụ tạm không phục vụ.
- `Retry-After: 30`: thời gian nên đợi trước khi cân nhắc attempt mới.
- `Strict-Transport-Security`: browser ghi nhớ dùng HTTPS cho host.

Ba thông tin **không mâu thuẫn**, cũng không thay thế lẫn nhau.

## 43. HSTS và timeout/retry: kết nối bảo mật không làm operation idempotent

Một client có thể gửi:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-op-101

{"amount":100000,"currency":"VND"}
```

qua HTTPS, trong browser đã biết HSTS.

Sau đó client gặp **read timeout**.

### Những gì HSTS đã giúp

- Không cho browser gửi request này qua HTTP cleartext do URL ban đầu là HTTP trong phạm vi áp dụng.
- Buộc kết nối HTTPS và không bypass lỗi certificate theo policy.

### Những gì HSTS không bảo đảm

- Payment chưa được xử lý.
- Body đã được nhận đầy đủ hay chưa.
- Payment chỉ được tạo một lần.
- Retry `POST` sẽ an toàn.
- Response sẽ thành công lần sau.

### Cách xử lý

Nếu outcome không rõ, cần idempotency key/operation reference có hợp đồng server-side, truy vấn trạng thái và retry có giới hạn khi an toàn. **HSTS không thay thế thiết kế nghiệp vụ chống trùng.**

## 44. Ma trận kiểm thử 40 trường hợp

| Ca | Tình huống | Kết quả cần kiểm tra |
| --- | --- | --- |
| T1 | HTTPS response có `max-age=300` | Browser có thể ghi HSTS 300 giây |
| T2 | HTTP response có HSTS header | Không học HSTS từ cleartext |
| T3 | HTTPS response certificate lỗi | Không ghi policy từ kết nối không xác thực |
| T4 | Host chưa biết HSTS, browser không HTTPS-first | Có thể có first HTTP request |
| T5 | Host đã biết HSTS | Nâng cấp trước HTTP network request |
| T6 | Host có preload trong browser | HSTS có thể áp ngay lần đầu |
| T7 | Chỉ có token `preload` trên header | Không giả định đã được preload |
| T8 | `max-age=0` từ HTTPS hợp lệ | Xóa policy động của host theo quy tắc |
| T9 | `max-age=0` từ HTTP cleartext | Không được tin để gỡ HSTS |
| T10 | Parent có `includeSubDomains`, child `max-age=0` | Child vẫn chịu parent HSTS |
| T11 | `www.example.test` tự có HSTS | Root/sibling không tự có chính sách đó |
| T12 | `example.test` có `includeSubDomains` | Host con phù hợp được nâng cấp |
| T13 | Host `badexample.test` | Không bị match nhầm vì chứa chuỗi `example.test` |
| T14 | HSTS cho `/login` | Chính sách áp host, không riêng path |
| T15 | URL `http://host:80` | Đổi sang HTTPS với port 443 |
| T16 | URL `http://host:8080` | Scheme đổi; port 8080 giữ lại |
| T17 | URL dùng IP literal | Không áp HSTS host policy như DNS name |
| T18 | Certificate hết hạn trên HSTS host | Không fallback HTTP |
| T19 | Certificate SAN sai hostname | Chặn kết nối |
| T20 | Root preload nhưng legacy subdomain chỉ HTTP | Nhận diện rủi ro trước rollout |
| T21 | Gỡ `includeSubDomains` ở parent nhưng max-age dài cũ | Browser đã ghi vẫn còn policy đến khi update/expiry |
| T22 | Xóa header hoàn toàn | Không giả định browser quên ngay |
| T23 | Preloaded domain phát `max-age=0` | Không giả định preload list đã gỡ |
| T24 | `301`/`308` từ HTTP | Không coi header HSTS từ HTTP là trusted |
| T25 | HTTP POST chứa credential rồi redirect | Kiểm tra secret đã bị gửi cleartext |
| T26 | Cookie thiếu `Secure` | Không coi HSTS là thay thế cookie policy |
| T27 | Trang HTTPS có insecure script | Mixed content/CSP được xử lý riêng |
| T28 | Java HttpClient nhận HSTS | Không tự giả định Java lưu policy như browser |
| T29 | curl không bật HSTS cache | Không tự coi nó là browser |
| T30 | Edge thêm HSTS chỉ trên `200` | Test `404`/`503` cũng có policy khi dự kiến |
| T31 | CDN POP A/B khác cấu hình HSTS | Phát hiện rollout không đồng nhất |
| T32 | Proxy gửi forwarded headers sai | Không xảy ra redirect loop/scheme spoof |
| T33 | HTTP/2 hoặc HTTP/3 | HSTS dựa HTTP/TLS semantics chứ không phải framing riêng |
| T34 | Server phát trùng HSTS headers xung đột | Sửa thành một policy nhất quán |
| T35 | HSTS `max-age=-1` | Không coi là delay hợp lệ |
| T36 | `Retry-After: 30` cùng HSTS | Hai header được xử lý độc lập |
| T37 | Browser đã học HSTS, clear cache thường | Không mặc định HSTS state bị xóa |
| T38 | Browser bật HTTPS-Only mode | Phân biệt nâng cấp browser mode với HSTS |
| T39 | Route HTTPS `404` có HSTS | Có thể học/làm mới policy trên response hợp lệ |
| T40 | API client follow HTTPS → HTTP redirect | Không gửi credential/body nhạy cảm qua HTTP |

### Các assert mô tả

```text
doesNotLearnHstsFromHttpResponse()
upgradesKnownHstsHostBeforeNetwork()
doesNotDowngradeAfterCertificateFailure()
matchesSubdomainByDnsLabelBoundary()
doesNotAllowChildToDisableParentHsts()
preservesNon80ExplicitPortDuringUpgrade()
doesNotTreatIpLiteralAsHstsDnsHost()
rejectsSensitiveHttpUrlInJavaClient()
doesNotAssumePreloadOnHeaderTokenAlone()
doesNotLeakTokensBeforeHttpRedirect()
```

Đây là **giả mã mô tả hành vi**, không phải tên hàm test sẵn của Java/browser.

## 45. Checklist triển khai và rà soát HSTS

### Trước khi bật

- [ ] Scheme HTTPS đã hỗ trợ ổn định trên host mục tiêu.
- [ ] Certificate chain, SAN và hostname validation đạt.
- [ ] Có kế hoạch tự động gia hạn/rotation certificate.
- [ ] HTTP redirect không chấp nhận/xử lý credential nhạy cảm bằng cleartext.
- [ ] Tất cả URL application/form/API chính dùng HTTPS trực tiếp.
- [ ] Mixed content đã được rà soát.
- [ ] Cookie nhạy cảm có `Secure`, `HttpOnly`/`SameSite` theo nhu cầu.
- [ ] CDN/gateway/public edge rõ nơi terminate TLS.
- [ ] Header HSTS chỉ được tin khi nhận qua HTTPS hợp lệ.

### Trong giai đoạn tăng thời hạn

- [ ] `max-age` ban đầu đủ ngắn để rollback thận trọng.
- [ ] Header xuất hiện ở các status/route HTTPS thích hợp.
- [ ] Không có nhiều header HSTS xung đột.
- [ ] Browser test phân biệt HSTS với HTTPS-first và 301.
- [ ] Java/mobile clients cũng được cấu hình HTTPS-only riêng.
- [ ] Đã kiểm tra domain cha/con, path và explicit ports.
- [ ] Có log và metrics về TLS failures, redirects, HSTS header coverage.

### Trước `includeSubDomains`/preload

- [ ] Kiểm kê toàn bộ subdomain theo DNS/owner.
- [ ] Mọi subdomain cần truy cập bằng browser đều có HTTPS phù hợp.
- [ ] Đánh giá legacy/intranet/device/vendor subdomains.
- [ ] Kiểm tra certificate/SAN ở nhiều regions/CDN POPs.
- [ ] Có quyền quản trị root domain và kế hoạch gỡ.
- [ ] Hiểu preload không được kích hoạt ngay chỉ bằng header token.
- [ ] Chấp nhận thời gian gỡ preload không tức thì.

### Sau triển khai

- [ ] Monitoring certificate expiry và HSTS policy vẫn hoạt động.
- [ ] Không bỏ certificate validation khi xảy ra lỗi.
- [ ] Rollback dùng HTTPS hợp lệ và xử lý parent/preload đúng cách.
- [ ] Không tin forwarded headers giả mạo.
- [ ] Kiểm tra lại khi thêm subdomain, đổi CDN hay thay port.
- [ ] Duy trì hướng dẫn hỗ trợ người dùng khi gặp HSTS certificate errors.

## 46. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Có HTTPS là tự động có HSTS.” | HTTPS và HSTS là hai cơ chế khác nhau |
| “Có 301 HTTP → HTTPS thì lần đầu đã an toàn tuyệt đối.” | Hop HTTP đầu có thể bị can thiệp |
| “HSTS chỉ là một dạng 301.” | HSTS nâng scheme nội bộ trước network |
| “HSTS tự làm TLS certificate hợp lệ.” | Certificate validation vẫn bắt buộc |
| “Chỉ cần trả HSTS trên HTTP port 80.” | User agent không học HSTS từ HTTP cleartext |
| “`max-age` tính bằng mili-giây.” | Đơn vị là giây |
| “HSTS max-age là HTTP cache max-age.” | Hai trạng thái khác nhau |
| “HSTS chỉ áp cho trang `/login`.” | HSTS có phạm vi host, không theo path |
| “`includeSubDomains` chỉ áp con trực tiếp.” | Áp cho các cấp con phù hợp theo DNS |
| “Policy ở `www` tự áp cho root.” | Subdomain không đặt policy lên parent |
| “Child max-age=0 vô hiệu parent includeSubDomains.” | Parent vẫn áp dụng |
| “HSTS luôn đổi mọi port sang 443.” | Port khác 80 được giữ theo quy tắc |
| “Dùng URL IP literal được HSTS như hostname.” | HSTS không dùng IP literal làm Known HSTS Host theo RFC |
| “Có token `preload` thì browser đã preload.” | Cần chương trình chấp nhận và browser phân phối |
| “Chỉ xóa HSTS header là mọi client quên ngay.” | Policy động có thể chưa hết hạn |
| “`max-age=0` gỡ được preload ở mọi browser ngay.” | Preload là dữ liệu phân phối riêng |
| “HSTS cho phép bỏ qua lỗi certificate.” | Known HSTS Host yêu cầu xử lý lỗi TLS chặt |
| “Java HttpClient mặc định nhớ HSTS từ response.” | Không có browser-style HSTS cache mặc định |
| “Cookie Secure không cần nếu đã có HSTS.” | Cookie policy độc lập |
| “HSTS tự sửa mixed content mọi third-party domain.” | Phụ thuộc host/các chính sách browser khác |
| “HSTS mã hóa DNS hoặc ẩn IP.” | Không |
| “HSTS bảo vệ mọi chặng CDN → origin.” | Chỉ là chính sách user agent với public host |
| “HSTS ngăn phishing domain có certificate hợp lệ.” | Không đánh giá danh tính thương hiệu |
| “HSTS giải quyết CSRF, XSS và authorization.” | Không |
| “HSTS ngăn POST bị tạo trùng sau timeout.” | Không |
| “Browser chuyển HTTPS là bằng chứng HSTS đã chạy.” | Có thể do redirect, HTTPS-only mode hoặc preload |
| “Đặt HSTS trong response 503 là sai.” | Có thể phát qua HTTPS response lỗi hợp lệ |
| “Bật includeSubDomains/preload không cần kiểm kê.” | Có thể gây outage cho host cũ |
| “HSTS rollback hoàn toàn tức thì.” | Browser state và preload có thể tồn tại lâu |

## 47. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** HSTS giải quyết rủi ro nào mà HTTPS redirect đơn thuần chưa giải quyết đầy đủ?

**Câu 2.** Một HTTP response trên port 80 có `Strict-Transport-Security: max-age=86400`. Browser có nên học HSTS từ nó không?

**Câu 3.** `max-age=31536000` nghĩa là bao nhiêu đơn vị thời gian?

**Câu 4.** Browser nhận HSTS qua HTTPS hợp lệ. Khi user sau đó gõ `http://app.example.test`, hoạt động nào diễn ra trước khi gửi HTTP network request?

**Câu 5.** Vì sao browser chưa từng truy cập site có thể vẫn gửi HTTP ban đầu?

**Câu 6.** Preload có thể giúp gì cho lần truy cập đầu và vì sao chỉ thêm `preload` vào header chưa đủ?

**Câu 7.** `includeSubDomains` ở `example.test` có áp tới `a.b.example.test` không?

**Câu 8.** Header HSTS của `www.example.test` có tự áp cho `api.example.test` không?

**Câu 9.** Nếu parent có `includeSubDomains`, child trả `max-age=0` thì còn phải dùng HTTPS không?

**Câu 10.** HSTS có thể được cấu hình cho riêng path `/login` không?

**Câu 11.** URL `http://app.example.test:8080` đổi ra sao khi HSTS có hiệu lực?

**Câu 12.** HSTS có dùng IP literal làm known host giống DNS hostname không?

**Câu 13.** Nếu certificate của HSTS host hết hạn, có nên fallback HTTP hoặc tắt verification để truy cập không?

**Câu 14.** Vì sao `max-age=0` phải được gửi qua HTTPS hợp lệ?

**Câu 15.** Vì sao xóa HSTS header không làm mọi browser quên chính sách ngay?

**Câu 16.** Sự khác nhau giữa `301`, `307`, `308` ảnh hưởng thế nào đến POST khi redirect?

**Câu 17.** Vì sao không nên gửi password tới `http://.../login` với hy vọng server redirect?

**Câu 18.** HSTS có tự bật `Secure` cho session cookie không?

**Câu 19.** HSTS có thể sửa được mixed content cho mọi hostname trên Internet không?

**Câu 20.** Java `HttpClient` thường có tự lưu HSTS như browser không?

**Câu 21.** Một CDN trả HTTPS/HSTS cho browser nhưng gọi origin qua HTTP. Chặng nào chưa được TLS bảo vệ?

**Câu 22.** `X-Forwarded-Proto: https` có phải bằng chứng xác thực rằng client bên ngoài đã kết nối TLS không?

**Câu 23.** Nếu browser tự nâng cấp HTTP thành HTTPS, nêu ba nguyên nhân khác nhau có thể giải thích hiện tượng.

**Câu 24.** HSTS có làm `POST` sau read timeout an toàn khi retry không?

**Câu 25.** Một công ty có `legacy.example.test` HTTP-only, nên làm gì trước khi bật `includeSubDomains` ở root?

**Câu 26.** Nêu ít nhất sáu điểm cần kiểm tra khi rollout HSTS có preload.

### Gợi ý trả lời

1. HSTS giúp browser đã biết chính sách không cần bắt đầu request HTTP cleartext; redirect HTTP đầu tiên có thể bị can thiệp.
2. Không; HSTS policy phải được học qua HTTPS kết nối được xác thực hợp lệ.
3. **Giây**, khoảng một năm 365 ngày.
4. Browser tự đổi scheme thành HTTPS (và xử lý port) trước khi phát request.
5. Vì site chưa được browser ghi nhớ HSTS và có thể không có preload; hành vi còn tùy browser HTTPS-first.
6. Preload có thể áp chính sách từ lần đầu; phải qua điều kiện/đăng ký/phân phối trong browser.
7. Có, theo phạm vi host con phù hợp và policy còn hiệu lực.
8. Không. `www` không áp lên root/sibling `api`.
9. Có, nếu parent vẫn có policy hiệu lực; child không ghi đè parent.
10. Không, HSTS là host-wide policy, không có `Path`.
11. `https://app.example.test:8080`; port tùy biến được giữ.
12. Không theo mô hình Known HSTS Host của RFC 6797.
13. Không; sửa certificate/chain/SAN/trust và giữ bảo vệ TLS.
14. Vì header cleartext có thể bị giả mạo trên đường HTTP, không đáng tin.
15. Browser đã lưu policy đến khi expiry hoặc nhận chỉ thị gỡ hợp lệ; preload là câu chuyện riêng.
16. `307`/`308` giữ method/body; `301` có thể đổi POST→GET theo quy tắc tương thích, tùy client.
17. Body/credential đã có thể đi cleartext trước khi redirect.
18. Không; cookie phải được cấu hình `Secure` riêng theo policy.
19. Không; HSTS chỉ áp cho host có policy phù hợp, còn mixed content có quy tắc riêng.
20. Không mặc định; Java cần HTTPS-only endpoint policy nếu muốn từ chối URL HTTP.
21. CDN → origin là hop HTTP cleartext trong ví dụ.
22. Không; header có thể bị client giả, cần trusted proxy strip/overwrite.
23. HSTS đã ghi, preload list, browser HTTPS-only/first mode (hoặc redirect nếu thật sự gửi HTTP).
24. Không; cần idempotency và đối soát trạng thái nghiệp vụ.
25. Trang bị HTTPS hợp lệ cho legacy hoặc chưa bật `includeSubDomains`; kiểm kê tất cả host.
26. Ví dụ: mọi subdomain HTTPS, certificate rotation, redirect đúng, header consistency, preload eligibility, rollback ownership, CDN POPs và browser behavior.

## Ghi nhớ

- **HSTS yêu cầu browser dùng HTTPS cho một host đã biết**, thay vì chỉ dựa vào redirect sau khi gửi request HTTP cleartext.
- Browser chỉ học HSTS từ **HTTPS response qua kết nối TLS được xác thực hợp lệ**. `Strict-Transport-Security` trên HTTP response không phải chính sách đáng tin.
- `max-age` tính bằng **giây**; `includeSubDomains` mở phạm vi xuống các host con; `preload` chỉ là một phần của quy trình preload, không tự đăng ký.
- **HSTS có phạm vi host, không phải path**. Port HTTP 80 đổi sang HTTPS 443 khi nâng cấp; các port tùy biến khác được giữ theo quy tắc.
- HSTS được ghi cho domain cha với `includeSubDomains` có thể tiếp tục bảo vệ host con dù host con gửi `max-age=0`.
- **First-use risk** tồn tại khi browser chưa có HSTS; preload có thể giảm rủi ro nhưng đòi cam kết vận hành và không gỡ ngay tức thì.
- Nếu certificate của Known HSTS Host không hợp lệ, **không fallback HTTP hoặc bypass xác minh**.
- **HSTS không thay cookie Secure, authorization, CSP, XSS/CSRF defense, TLS trên hop CDN→origin, mã hóa DNS hay idempotency của POST**.
- Java/mobile/API clients không nên trông chờ cơ chế HSTS như browser; hãy **cấu hình endpoint HTTPS và fail closed cho HTTP nhạy cảm**.
- Triển khai theo từng bước: HTTPS đúng → `max-age` ngắn → tăng thời hạn → kiểm kê subdomain → cân nhắc `includeSubDomains`/preload → giám sát và chuẩn bị rollback.

Khi thiết kế một HTTP API hoặc website có dữ liệu nhạy cảm, hãy hỏi: **Browser có thể gửi request cleartext trước khi redirect không? Host và các subdomain đã sẵn sàng HTTPS chưa? HSTS được phát trên đúng public HTTPS response không? Chính sách còn hiệu lực bao lâu và gỡ bằng cách nào?**. Trả lời được các câu hỏi này sẽ giúp HSTS thực sự giảm nguy cơ hạ cấp kết nối thay vì trở thành một cấu hình bảo mật gây gián đoạn dịch vụ.
