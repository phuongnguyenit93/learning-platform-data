# HSTS và điều kiện cần kiểm tra trước khi bật includeSubDomains hoặc preload

## 1. Bài toán: HTTPS hoạt động chưa đồng nghĩa trình duyệt luôn dùng HTTPS

Trong chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**, Nginx được dùng làm web server và reverse proxy: định tuyến virtual host/`location`, phân phối qua `upstream`, cân bằng tải, chấm dứt TLS, chuyển tiếp đến backend, đồng thời hỗ trợ cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Để bảo vệ kết nối từ trình duyệt tới dịch vụ công khai, cấu hình chứng chỉ hợp lệ và chuyển hướng HTTP sang HTTPS là điều cần thiết, nhưng chưa giải quyết hoàn toàn lần truy cập HTTP đầu tiên.

Ví dụ người dùng nhập:

```text
http://shop.example.com/account
```

Nếu trình duyệt chưa biết chính sách bảo mật của tên miền, nó có thể gửi **request HTTP chưa mã hóa** tới cổng 80 trước khi nhận response chuyển hướng `301` hoặc `308` sang HTTPS. Trên một mạng không đáng tin, đối tượng ở giữa có thể chặn hoặc sửa response chuyển hướng. HSTS (*HTTP Strict Transport Security*) cho phép website ra lệnh cho **user agent có hỗ trợ** ghi nhớ chính sách: những lần truy cập sau phải dùng HTTPS cho tên miền đó trong thời gian chỉ định.

Điểm nguy hiểm xuất hiện khi bật hai tùy chọn mạnh:

- `includeSubDomains`: mở phạm vi HSTS tới **toàn bộ tên miền con** của hostname phát chính sách.
- `preload`: thể hiện mong muốn đưa domain vào **danh sách HSTS preloaded của trình duyệt**; việc thêm một token vào header **không tự động** đưa domain vào danh sách. Khi đã nằm trong danh sách phân phối kèm trình duyệt, domain có thể bị ép HTTPS **ngay cả trước lần truy cập HTTPS đầu tiên**.

Bật hai tùy chọn này quá sớm có thể khiến các subdomain HTTP-only, dịch vụ phụ thuộc của đối tác hoặc hostname cũ **không còn truy cập được bằng trình duyệt**. Đặc biệt, rút khỏi preload list không phải một thao tác rollback tức thời.

Sau bài học, người học có thể:

1. Giải thích HSTS giải quyết rủi ro nào và không giải quyết rủi ro nào.
2. Hiểu chính xác `Strict-Transport-Security`, `max-age`, `includeSubDomains` và `preload`.
3. Xác định phạm vi hostname, subdomain, các cổng và điều kiện chứng chỉ HTTPS.
4. Kiểm kê các điều kiện **bắt buộc kiểm tra trước** khi bật `includeSubDomains` hoặc gửi domain đi preload.
5. Viết cấu hình Nginx phát HSTS đúng trên HTTPS, kể cả phản hồi lỗi và redirect, tránh lỗi kế thừa `add_header`.
6. Triển khai dần theo giai đoạn, kiểm chứng bằng `curl`, trình duyệt và kiểm tra từng tên miền.
7. Lập kế hoạch khắc phục/rollback an toàn với các giới hạn thực tế của cache HSTS và preload list.

> **Phạm vi và ví dụ:** `example.com`, `shop.example.com`, `api.example.com` là tên minh họa; hãy thay bằng tên miền **do tổ chức sở hữu và kiểm soát**. Không đưa domain minh họa hay môi trường lab vào danh sách preload.

## 2. HSTS là chính sách của trình duyệt, không phải cơ chế mã hóa mới

HTTPS dùng TLS để xác thực máy chủ và bảo vệ dữ liệu truyền qua kết nối. HSTS là một **chính sách chỉ dẫn user agent** về **cách thiết lập kết nối ở lần truy cập tương lai**. Nó không thay TLS, không tạo chứng chỉ và không tự mã hóa đường truyền từ Nginx đến backend.

### 2.1. Luồng không có HSTS

```mermaid
sequenceDiagram
    participant C as Trình duyệt
    participant N as Nginx website
    C->>N: GET http://example.com/ (HTTP)
    N-->>C: 308 Location: https://example.com/
    C->>N: GET https://example.com/ (TLS)
    N-->>C: 200 trang HTTPS
```

Nếu network attacker có khả năng thay đổi HTTP response đầu tiên, trình duyệt có thể không đến được HTTPS như dự kiến. Đó là mô hình tấn công **SSL stripping / HTTPS downgrade** mà HSTS muốn giảm rủi ro đối với các hostname đã có chính sách.

### 2.2. Luồng sau khi trình duyệt học HSTS

Server trả header trên một **HTTPS response hợp lệ**:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
Content-Type: text/html
```

Trình duyệt ghi nhớ chính sách cho hostname. Lần sau nếu người dùng hoặc script yêu cầu `http://example.com/`, trình duyệt hỗ trợ HSTS sẽ xử lý yêu cầu như HTTPS **trước khi thực hiện HTTP request không bảo mật**.

```mermaid
sequenceDiagram
    participant C as Trình duyệt đã ghi HSTS
    participant N as Nginx website
    Note over C: Ghi nhớ HSTS cho example.com
    C->>C: URL http://example.com được nâng lên HTTPS
    C->>N: Kết nối TLS tới example.com
    N-->>C: 200 + Strict-Transport-Security
```

Đây không phải một HTTP `301/308` mới do server trả. Nâng cấp URL xảy ra phía user agent; một số công cụ mạng hoặc trình duyệt có thể biểu diễn việc nâng cấp nội bộ theo cách khác nhau.

### 2.3. Điều kiện để trình duyệt ghi nhận HSTS

- Header `Strict-Transport-Security` phải được nhận trên **kết nối HTTPS được xác thực hợp lệ**. Header từ HTTP thuần **không được trình duyệt tin cậy** để tạo HSTS.
- Trình duyệt phải kiểm tra TLS thành công theo mô hình tin cậy của nó. Dùng chứng chỉ hết hạn, sai hostname hoặc không tin cậy không phải cách hợp lệ để thiết lập chính sách.
- HSTS thường áp dụng theo **DNS hostname**, không nên xem địa chỉ IP literal như `https://192.0.2.10/` là tên miền có thể đặt HSTS bình thường.
- User agent cần hỗ trợ HSTS và có thể dùng bộ nhớ chính sách theo profile/trạng thái duyệt. Công cụ CLI, bot hoặc client API không phải trình duyệt có thể **không tuân thủ** HSTS.
- Chính sách có thời hạn; một HTTPS response hợp lệ mang header HSTS mới có thể làm mới thời hạn theo `max-age`.

**Giới hạn bảo mật:** HSTS bảo vệ hành vi dùng HTTPS của client hỗ trợ, không sửa lỗ hổng XSS, không thay xác thực, không đảm bảo TLS của đường Nginx → upstream và không bảo vệ tất cả giao thức như SMTP hoặc những ứng dụng không thực thi HSTS.

## 3. Cú pháp Strict-Transport-Security và ý nghĩa các thành phần

Header điển hình:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Và dạng thể hiện ý định preload:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

| Thành phần | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `Strict-Transport-Security` | Tên response header mà browser nhận trên HTTPS | Không nhầm với request header gửi upstream |
| `max-age=N` | Số **giây** trình duyệt ghi nhớ chính sách HSTS | `N=0` yêu cầu xóa chính sách học được cho hostname sau khi nhận response HTTPS hợp lệ |
| `includeSubDomains` | Chính sách từ hostname hiện tại áp xuống mọi hostname con của nó | Không áp lên parent hoặc các domain “anh em” |
| `preload` | Dấu hiệu theo quy trình đăng ký preload của trình duyệt | **Không tự đưa domain vào preload list**; phải thỏa điều kiện và đăng ký/được phân phối trong browser |

Ví dụ đổi thời gian:

| `max-age` | Thời lượng |
| --- | --- |
| `300` | 5 phút |
| `3600` | 1 giờ |
| `86400` | 1 ngày |
| `604800` | 7 ngày |
| `31536000` | Xấp xỉ 1 năm (365 ngày) |
| `63072000` | Xấp xỉ 2 năm (730 ngày) |

Đơn vị là **giây**, không phải phút/ngày. Đặt `max-age=31536000` khi hạ tầng chưa sẵn sàng có nghĩa một trình duyệt đã ghi nhận chính sách có thể tiếp tục ép HTTPS trong thời gian rất dài.

### 3.1. Vì sao max-age quá ngắn hoặc quá dài đều có đánh đổi?

- `max-age` ngắn phù hợp **giai đoạn kiểm chứng**, cho phép điều chỉnh tương đối dễ. Nhưng sau khi hết thời hạn mà user agent không nhận được header mới, bảo vệ HSTS dựa trên chính sách đã học có thể mất hiệu lực.
- `max-age` dài tăng thời gian bảo vệ giữa các lần truy cập, nhưng làm sự cố TLS/định tuyến khó khắc phục cho những browser đã ghi chính sách.
- Với `includeSubDomains`, độ dài lớn còn tác động đến **tên miền con chưa từng truy cập** nếu người dùng đã học chính sách từ parent.

`max-age=0` không “tắt TLS”; nó chỉ yêu cầu user agent xóa chính sách HSTS đã học cho hostname gửi header. Nó cũng **không thể ngay lập tức xóa một mục preload đã nằm trong bản phát hành của trình duyệt**.

### 3.2. HSTS header không phải là redirect HTTP → HTTPS

Hai cấu hình có vai trò khác nhau:

```nginx
# Redirect request HTTP (client còn phải gửi HTTP tới máy chủ).
return 308 https://example.com$request_uri;

# HSTS response header của HTTPS, để browser ghi nhớ chính sách.
add_header Strict-Transport-Security "max-age=300" always;
```

Không nên đặt riêng HSTS ở cổng 80 rồi cho rằng browser đã được bảo vệ. Cần **listener HTTPS hợp lệ** phát header này; redirect HTTP vẫn hữu ích cho client chưa có HSTS, trình duyệt cũ và nhiều công cụ.

## 4. Phạm vi chính sách: hostname, subdomain và cổng

Giả sử `https://example.com` trả:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Trình duyệt đã học chính sách sẽ ép HTTPS khi truy cập:

```text
example.com
www.example.com
api.example.com
login.example.com
team.dev.example.com
legacy.http.example.com
```

Kể cả hostname con **chưa từng tự gửi HSTS**, chính sách của `example.com` vẫn có thể áp dụng cho nó. Nếu `legacy.http.example.com` chỉ phục vụ HTTP, trình duyệt có thể không truy cập được dịch vụ đó nữa.

### 4.1. Subdomain không bảo vệ parent

Nếu chỉ `app.example.com` trả:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

thì chính sách bảo vệ `app.example.com` và những tên như `v2.app.example.com`; nó **không** tự bảo vệ `example.com`, `mail.example.com` hay `api.example.com`.

```text
example.com                      (không tự được bảo vệ bởi HSTS của app)
├── app.example.com             (có HSTS tại app)
│   ├── v2.app.example.com      (được bảo vệ bởi includeSubDomains của app)
│   └── dev.app.example.com     (được bảo vệ bởi includeSubDomains của app)
├── api.example.com             (không nằm dưới app)
└── mail.example.com            (không nằm dưới app)
```

Muốn preload toàn bộ một domain tổ chức, thông thường cần xét **domain gốc và tất cả subdomain**, không thể chỉ thiết lập `includeSubDomains` trên một subdomain bất kỳ rồi cho rằng các nhánh khác đã được bảo vệ.

### 4.2. Tên miền khác không bị ảnh hưởng

`includeSubDomains` của `example.com` không bao phủ:

- `example.net` hay `example.org`.
- Tên miền dịch vụ của nhà cung cấp thứ ba nằm ngoài `example.com`.
- Một subdomain dưới một domain khác dù cùng công ty sở hữu.
- Tên miền có vẻ “giống nhau” theo giao diện nhưng không nằm trong quan hệ hậu tố DNS của host phát chính sách.

Đánh giá phạm vi theo **cấu trúc tên DNS thực tế**, không theo tên dự án hoặc nhóm đội sở hữu.

### 4.3. HSTS và port

HSTS quản lý **scheme HTTPS** của URL, không đơn giản là “bất cứ cổng nào cũng chuyển tới 443”. Khi nâng cấp URL HTTP dùng **cổng chuẩn 80**, user agent thường dùng cổng HTTPS chuẩn 443. Với URL có **cổng không chuẩn**, browser có thể giữ nguyên cổng đó nhưng thay `http` bằng `https`.

Ví dụ dịch vụ cũ:

```text
http://admin.example.com:8080/
```

Nếu `example.com` đã phát `includeSubDomains`, URL có thể bị nâng thành HTTPS **trên cổng 8080**. Nếu cổng này chỉ nói HTTP, request sẽ thất bại.

Vì vậy kiểm kê subdomain phải bao gồm **các cổng không chuẩn**, không chỉ cổng 443.

## 5. Những việc HSTS không làm

HSTS rất hữu ích nhưng cần đặt đúng trách nhiệm:

| Mong muốn | HSTS có làm thay không? | Cơ chế bổ sung |
| --- | --- | --- |
| Bảo vệ dữ liệu của kết nối HTTPS | Không trực tiếp | TLS, chứng chỉ hợp lệ, cipher/protocol an toàn |
| Bắt browser đã học policy không dùng HTTP đến host | Có, trong thời hạn áp dụng | Header HSTS đúng qua HTTPS |
| Bảo vệ lần truy cập đầu tiên chưa có chính sách | **Không** nếu domain chưa preload | Preload khi đáp ứng đầy đủ điều kiện |
| Tự cấp/renew chứng chỉ cho subdomain | Không | CA, ACME, automation, monitoring |
| Cứu ứng dụng HTTP-only khi bật includeSubDomains | Không; ngược lại có thể làm nó hỏng | Chuyển ứng dụng sang HTTPS trước |
| Tự sửa đường Nginx → backend HTTP thành HTTPS | Không | `proxy_pass https://...`, cấu hình TLS upstream |
| Thay CSP, cookie Secure/HttpOnly/SameSite | Không | Header/chính sách tương ứng |
| Xác thực/ủy quyền người dùng | Không | Authentication và authorization |
| Bảo vệ mọi HTTP client, curl, bot, SDK | Không thể mặc định | Chính sách riêng của client và gateway |
| Phòng ngừa takeover một subdomain không được quản trị | Không | DNS inventory, kiểm soát CNAME, ownership, TLS |

**Không coi HSTS là chứng chỉ bảo mật tổng thể của website.** Trên thực tế, HSTS là một thành phần trong tập chính sách HTTPS, không thể thay những kiểm soát ở backend và hạ tầng.

## 6. Điều kiện phải kiểm tra trước khi bật includeSubDomains

Đây là bước quan trọng nhất trước mọi thay đổi phạm vi. Hãy trả lời **có bằng chứng** từng câu hỏi thay vì chỉ chạy `nginx -t`.

### 6.1. Kiểm kê toàn bộ namespace DNS

Kiểm kê các nhánh dưới hostname định áp chính sách:

- Trang chính: `www.example.com`, `app.example.com`, `login.example.com`.
- API và dịch vụ phụ: `api.example.com`, `files.example.com`, `status.example.com`.
- Môi trường cũ: `legacy.example.com`, `old-admin.example.com`.
- Môi trường phát triển/thử nghiệm: `dev.example.com`, `staging.example.com`, `qa.example.com`.
- Tên do tổ chức khác vận hành theo CNAME: `help.example.com`, `blog.example.com`, `support.example.com`.
- Những nhánh sâu hơn: `a.dev.example.com`, `tenant.region.example.com`.
- Wildcard DNS `*.example.com`, wildcard route và những tên tạo động.

Không có một lệnh `dig example.com` nào liệt kê đầy đủ tất cả subdomain. Phải kết hợp **zone inventory**, Infrastructure as Code, cấu hình DNS provider, chứng chỉ được phát hành, record CNAME, hệ thống service discovery và trao đổi với chủ sở hữu dịch vụ.

**Điều kiện quan trọng:** với mọi hostname có thể được browser truy cập dưới phạm vi HSTS, HTTPS phải thực sự hoạt động hoặc dịch vụ phải được di dời/ngừng theo kế hoạch trước khi áp chính sách từ parent.

### 6.2. Mỗi subdomain cần HTTPS thực sự sẵn sàng

Với từng hostname và cổng được dùng:

1. Có listener HTTPS và route mạng hoạt động (IPv4/IPv6 nếu quảng bá).
2. Certificate hợp lệ, còn hạn, tên trong SAN phù hợp và chuỗi CA tin cậy với client.
3. TLS handshake thành công với **SNI đúng hostname**.
4. Application/vhost trả đúng nội dung, không chỉ có một proxy trả 200 trên đường dẫn khác.
5. Redirect HTTP → HTTPS đúng đích, không tạo vòng lặp hoặc chuyển ngược sang HTTP.
6. Backend và dependency không tạo absolute URL HTTP trong script, HTML, redirect hay API response.
7. WebSocket thực sự dùng WSS hoặc có migration tương thích, nếu browser sử dụng.
8. Chứng chỉ có cơ chế gia hạn tự động và cảnh báo trước khi hết hạn.

**Đặc biệt:** wildcard certificate `*.example.com` thường chỉ bao phủ **một cấp** như `api.example.com`, không tự bao phủ `example.com` hoặc `v1.api.example.com`. Không dùng sự có mặt của một wildcard cert làm bằng chứng mọi cấp subdomain đã sẵn sàng.

### 6.3. Kiểm tra các subdomain HTTP-only ít được chú ý

Một tổ chức có thể có portal nội bộ `printer.example.com` hoặc `legacy.example.com:8080` chỉ nghe HTTP; người dùng chỉ truy cập từ VPN. Nếu browser trước đó đã học HSTS từ `example.com` kèm `includeSubDomains`, việc dùng VPN **không tạo ngoại lệ**: browser vẫn có thể ép HTTPS vào các hostname này.

Tương tự, tên dành cho SSO, captive portal, thiết bị mạng, giao diện quản trị, webmail, URL callback của đối tác hoặc endpoint truy cập qua port không chuẩn cần được kiểm tra riêng.

Nếu không thể chuyển toàn bộ sang HTTPS, các lựa chọn có thể là:

- Chưa bật `includeSubDomains` ở parent.
- Chuyển dịch vụ HTTP-only sang một domain khác **không nằm trong phạm vi HSTS của parent**.
- Hoàn thành migration HTTPS trước, kể cả chứng chỉ và redirect.
- Chọn bảo vệ riêng các hostname đã sẵn sàng thay vì áp một chính sách bao trùm.

Không có một ngoại lệ tùy chọn trong header như “`includeSubDomains` trừ `legacy.example.com`”.

### 6.4. Kiểm tra chứng chỉ, DNS và quyền kiểm soát bên thứ ba

Đừng bỏ qua các subdomain CNAME tới SaaS/CDN hoặc website do đối tác vận hành. Tổ chức phải xác nhận:

- Nhà cung cấp cho phép HTTPS với custom domain và đã cấp chứng chỉ đúng.
- CNAME không trỏ tới tài nguyên đã bị hủy, tránh subdomain takeover.
- Trong thời gian rotate certificate hoặc chuyển nhà cung cấp, HTTPS không bị gián đoạn.
- DNS A và AAAA dẫn tới các endpoint đều có TLS phù hợp; không chỉ IPv4.
- Chủ sở hữu hệ thống chấp thuận thay đổi có thể kéo dài rất lâu.

### 6.5. Kiểm tra các service không dùng HTTP

HSTS không phải chính sách TLS cho mọi giao thức; bản ghi MX/SMTP/IMAP/SSH không tự chuyển sang HTTPS. Tuy nhiên, **web interface** dùng hostname như `mail.example.com`, `autodiscover.example.com` hoặc `webmail.example.com` có thể bị tác động nếu truy cập từ browser. Kiểm tra theo **giao thức và URL thực sự**, không suy rằng tên “mail” sẽ không liên quan tới web.

## 7. Preload là cam kết lâu dài, không phải công tắc cấu hình

### 7.1. Tại sao preload cần thiết?

HSTS được học từ HTTPS response hợp lệ. Nếu người dùng chưa từng truy cập domain, họ chưa có chính sách HSTS lưu cục bộ; cú nhấp đầu tiên vào `http://...` vẫn có thể bắt đầu bằng HTTP.

**Preload list** là danh sách các tên miền được đưa sẵn trong các bản phát hành trình duyệt có áp dụng cơ chế này. Nếu domain đã được preload trong bản browser đang dùng, trình duyệt biết phải dùng HTTPS **trước khi liên hệ với server lần đầu**.

Sự khác nhau:

| Trạng thái | Lần đầu truy cập HTTP | Sau khi browser nhận HSTS trên HTTPS |
| --- | --- | --- |
| Không HSTS | Gửi HTTP rồi phụ thuộc redirect | Vẫn có thể gửi HTTP ở lần sau |
| HSTS thông thường, chưa có trong cache browser | Có thể gửi HTTP lần đầu | Browser đã học chính sách sẽ nâng URL lên HTTPS |
| HSTS + `preload` token nhưng **chưa được thêm vào list** | Vẫn như HSTS thường | Browser áp chính sách đã học |
| Có mặt trong preload list của browser | Browser có thể nâng HTTPS trước request đầu | Tiếp tục áp chính sách preloaded/đã học |

Viết `preload` trong header **không tự tạo mục trong trình duyệt**. Cần đăng ký theo quy trình của dự án preload, đáp ứng kiểm tra điều kiện và chờ các bản phát hành trình duyệt phân phối danh sách.

### 7.2. Các điều kiện điển hình khi chuẩn bị gửi domain để preload

Yêu cầu của từng chương trình preload và trình duyệt **có thể thay đổi**. Trước thời điểm gửi phải kiểm tra trực tiếp điều kiện hiện hành của chương trình (ví dụ công cụ đăng ký tại `https://hstspreload.org/`). Những điều kiện phổ biến cần chuẩn bị bao gồm:

1. **HTTPS hợp lệ:** certificate đúng tên miền gốc, trust chain hợp lệ, TLS phục vụ ổn định.
2. **HTTP chuyển về HTTPS:** website công khai có redirect từ HTTP sang HTTPS theo quy tắc, đặc biệt giữ **cùng hostname** ở bước nâng giao thức ban đầu nếu chương trình yêu cầu.
3. **HSTS được phát trên tên miền gốc:** response HTTPS của base domain phải mang header thích hợp, **kể cả response redirect sang `www`**.
4. **`max-age` đủ dài:** thông thường yêu cầu ít nhất `31536000` giây (một năm) đối với nhiều chương trình preload; phải kiểm tra điều kiện hiện hành.
5. **`includeSubDomains` có mặt:** mọi nhánh nằm dưới base domain phải có phương án HTTPS hoạt động, kể cả tên không chạy web chính.
6. **`preload` có mặt** trong header HSTS được dùng để đăng ký.
7. **Tất cả subdomain phải hỗ trợ HTTPS phù hợp** với phạm vi cam kết, không còn những trang HTTP-only được browser cần truy cập.
8. Tổ chức có **quyền quản trị domain** và đồng thuận với việc domain có thể bị trình duyệt ép HTTPS trong thời gian dài.

Ví dụ header **chỉ dành cho môi trường đã đáp ứng đầy đủ điều kiện preload**:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

Đừng phát header này cho parent chỉ vì một server `www` đã có certificate; đó không phải bằng chứng các API/portal/cổng phụ đều sẵn sàng.

### 7.3. Cần HTTPS trên base domain dù website chạy ở www

Một cấu hình thường gặp:

```text
http://example.com/   → https://www.example.com/
https://example.com/  → https://www.example.com/
```

Nếu muốn preload `example.com`, bản thân `https://example.com/` phải có chứng chỉ hợp lệ, phản hồi và header HSTS phù hợp; không thể chỉ chăm sóc `https://www.example.com/`.

Khi thiết kế redirect HTTP → HTTPS cho yêu cầu preload, nên kiểm tra tuyến:

```text
http://example.com/
    -> https://example.com/
    -> https://www.example.com/
```

thay vì nhảy thẳng HTTP trên base domain sang HTTPS của một hostname khác mà không thỏa điều kiện của danh sách preload. Hơn nữa, response `https://example.com/` chuyển hướng `301/308` vẫn phải mang HSTS của **example.com**.

### 7.4. Tại sao rollback preload khó?

Khi domain đã có trong preload list, một user agent có thể cưỡng chế HTTPS **ngay cả khi server ngừng phát `Strict-Transport-Security`**. Việc gửi `max-age=0` tới browser qua HTTPS có thể giúp xóa **chính sách học động** của hostname, nhưng **không xóa ngay mục preloaded** trong bản browser đã phân phối.

Gỡ khỏi danh sách (nếu được chấp thuận) còn phụ thuộc quy trình quản trị và vòng phát hành phần mềm của browser, cũng như tốc độ cập nhật của người dùng. **Không có SLA rollback trong vài phút** mà tổ chức có thể bảo đảm chỉ bằng sửa cấu hình Nginx.

Vì vậy: nếu không thể duy trì HTTPS cho toàn bộ phạm vi domain trong dài hạn, **không đăng ký preload**.

## 8. Cấu hình HSTS ở Nginx theo từng giai đoạn

### 8.1. Giai đoạn đầu: chỉ hostname đã kiểm thử, max-age ngắn

Ví dụ public service đang phục vụ `https://shop.example.com` bằng Nginx, chưa cam kết toàn bộ `example.com`.

```nginx
# Khối server cho HTTP: redirect tới cùng hostname được kiểm soát.
server {
    listen 80;
    server_name shop.example.com;

    return 308 https://shop.example.com$request_uri;
}

# Khối server HTTPS: có chứng chỉ tin cậy cho shop.example.com.
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

    # HSTS ở HTTPS, thời hạn 5 phút khi mới thử.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Các đường dẫn chứng chỉ là ví dụ; phải thay bằng file hợp lệ đã được cấp cho hostname được dùng. Code trên là **khối server** đặt trong `http` của cấu hình hiện có, không phải cấu hình Nginx đầy đủ có thể chạy nếu thiếu những context khác.

Điều quan trọng:

- Listener `80` trả redirect, **không cần** gắn header HSTS ở HTTP vì browser không tin HSTS qua kết nối không bảo mật.
- Listener `443 ssl` có certificate hợp lệ và phát header HSTS trên HTTPS.
- `always` giúp Nginx thêm header cho cả những response có status không nằm trong danh sách mặc định của `add_header`, bao gồm nhiều lỗi/redirect khi directive **có hiệu lực ở context xử lý response**.
- Chưa dùng `includeSubDomains` hoặc `preload`; đây là chính sách thử nghiệm cho **một hostname**.
- `proxy_pass http://127.0.0.1:9000;` là kết nối **HTTP nội bộ tới backend**; HSTS ở browser không tự mã hóa chặng này.

### 8.2. Giai đoạn tăng max-age

Sau khi chứng minh tính ổn định của HTTPS:

```nginx
# Ví dụ chuyển từ 5 phút thành một ngày.
add_header Strict-Transport-Security "max-age=86400" always;
```

Sau các đợt giám sát và thử lỗi chứng chỉ, có thể tăng lên một tuần rồi một năm. Ví dụ lịch triển khai có thể là:

| Giai đoạn | Header | Điều kiện chuyển tiếp |
| --- | --- | --- |
| Thử nghiệm | `max-age=300` | HTTPS/chứng chỉ/redirect hoạt động ổn định |
| Giới hạn nhỏ | `max-age=3600` | Không có lỗi SSL/redirect/asset HTTP |
| Mở rộng | `max-age=86400` | Mọi route quan trọng, login và lỗi đã được thử |
| Dài hạn cho hostname | `max-age=604800` rồi `31536000` | Đã có giám sát certificate và rollback |
| Bao phủ nhánh | Thêm `includeSubDomains` | Kiểm kê & chuyển toàn bộ subdomain liên quan sang HTTPS |
| Đề nghị preload | `max-age` đủ dài, `includeSubDomains; preload` | Đáp ứng toàn bộ yêu cầu đăng ký và cam kết dài hạn |

Đây là **lộ trình minh họa**, không phải quy chuẩn bắt buộc về thời gian giữa các giai đoạn. Quan trọng là kiểm tra trước khi tăng phạm vi, không chạy theo lịch cố định nếu có subdomain chưa sẵn sàng.

### 8.3. Bật includeSubDomains ở domain gốc

Chỉ sau khi mọi subdomain cần browser truy cập đã được xác minh:

```nginx
server {
    listen 443 ssl;
    server_name example.com;

    ssl_certificate     /etc/nginx/tls/apex/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/apex/privkey.pem;

    add_header Strict-Transport-Security
        "max-age=31536000; includeSubDomains" always;

    location / {
        # Dù website chính ở www, response HTTPS của apex
        # vẫn có HSTS trước khi chuyển hướng.
        return 308 https://www.example.com$request_uri;
    }
}
```

**Điều kiện ngầm định không được bỏ qua:** đã có certificate hợp lệ cho `example.com`, và các subdomain như `api`, `www`, `login`, `dev`, `legacy` đều đáp ứng chính sách. Không cần tất cả subdomain phát cùng một header để chính sách từ parent tác động, nhưng **nên bảo đảm các hostname trực tiếp vẫn có HTTPS ổn định** cho những browser chưa học parent.

### 8.4. Chỉ thêm preload khi cam kết đã được phê duyệt

```nginx
# Chỉ áp dụng sau khi đạt điều kiện và đã sẵn sàng đăng ký preload.
add_header Strict-Transport-Security
    "max-age=63072000; includeSubDomains; preload" always;
```

Token `preload` trong header **chưa phải đăng ký**. Sau khi kiểm tra các điều kiện chính thức và được bộ phận chịu trách nhiệm domain/phát hành chấp thuận, người quản trị mới thực hiện quy trình đăng ký preload. Kết quả được kiểm chứng bằng nguồn chính thức và browser release, không suy từ `curl` chỉ thấy token.

## 9. Những bẫy Nginx quan trọng khi phát HSTS

### 9.1. add_header có quy tắc kế thừa theo context

Nginx có các context `http`, `server`, `location`. Với hành vi kế thừa **mặc định** truyền thống của `add_header`, nếu context con khai báo **bất kỳ** `add_header` nào, các `add_header` từ cấp cha có thể **không được kế thừa** như người vận hành kỳ vọng.

Ví dụ dễ sai:

```nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

    add_header Strict-Transport-Security "max-age=31536000" always;

    location /assets/ {
        root /srv/www;

        # CẢNH BÁO: add_header ở location có thể làm mất HSTS
        # đã đặt tại server trong cấu hình kế thừa mặc định.
        add_header Cache-Control "public, max-age=3600";
    }
}
```

Kết quả có thể là `/` có HSTS nhưng `/assets/app.js` **không có** HSTS. Điều này không lập tức xóa chính sách browser đã học, nhưng cho thấy chính sách phát header thiếu nhất quán và gây khó kiểm thử, đặc biệt ở hostname truy cập lần đầu.

Cách rõ ràng là khai báo đủ header cần thiết trong location:

```nginx
location /assets/ {
    root /srv/www;

    add_header Cache-Control "public, max-age=3600";
    add_header Strict-Transport-Security "max-age=31536000" always;
}
```

Hoặc quản lý snippet chung và include ở những context có cấu hình header riêng. Một số phiên bản Nginx mới có chức năng điều chỉnh kế thừa `add_header`; hãy kiểm tra phiên bản và cấu hình có hiệu lực thay vì giả định mặc định mới/cũ đều giống nhau.

### 9.2. always không sửa mọi lỗi cấu hình kế thừa

`always` mở rộng điều kiện status response mà `add_header` áp dụng; nó **không khắc phục** việc directive bị mất hiệu lực do context/location khác khai báo header riêng. Do đó phải kiểm tra HSTS trên cả response 200, 301/308, 401/403, 404, 500, 502/504 mà Nginx thực sự có thể tạo hoặc proxy.

Ví dụ một location đặc biệt:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    add_header X-Request-ID $request_id always;

    # Khai báo lại để bảo đảm HSTS không bị mất trong
    # chế độ kế thừa add_header mặc định.
    add_header Strict-Transport-Security "max-age=31536000" always;
}
```

### 9.3. HSTS từ backend và edge có thể bị phát trùng

Backend có thể tự trả:

```http
Strict-Transport-Security: max-age=300
```

Nếu Nginx edge lại thêm:

```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

client có thể thấy **nhiều field cùng tên** hoặc xử lý không như mong đợi. Nên định rõ **một nơi sở hữu HSTS cho hostname public**.

Nếu chính sách do Nginx edge quản lý, tại tuyến HTTP proxy có thể chủ động không chuyển header HSTS do backend phát:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_hide_header Strict-Transport-Security;
    add_header Strict-Transport-Security "max-age=31536000" always;
}
```

Không áp cấu hình xóa header một cách máy móc nếu backend được truy cập trực tiếp bằng tên riêng và tự cần chính sách HSTS; xét đúng **chặng phát response tới browser** và policy owner.

### 9.4. TLS termination ở CDN/load balancer

Một kiến trúc thường gặp:

```text
Browser --HTTPS--> CDN/LB --HTTP hoặc HTTPS--> Nginx --HTTP/HTTPS--> backend
```

Browser chỉ ghi nhận HSTS nếu header xuất hiện trên **response HTTPS hợp lệ nó nhận được**, bất kể header được CDN, Nginx hay backend tạo. Tuy vậy:

- CDN/LB có thể xóa, thay hoặc thêm HSTS khác với Nginx.
- Redirect tại Nginx dựa vào `$scheme` có thể tạo vòng lặp nếu TLS kết thúc ở LB và LB chuyển HTTP nội bộ.
- `X-Forwarded-Proto` từ peer bất kỳ **không phải dữ liệu tin cậy**; chỉ dùng khi LB/CDN được xác thực/kiểm soát và proxy có chính sách rõ.
- HSTS trên client **không bảo đảm** chặng từ LB tới Nginx hoặc Nginx tới backend được mã hóa.

Không chỉ `curl` trực tiếp vào backend rồi kết luận HSTS đã triển khai. Hãy kiểm tra **hostname public và đường mạng thực mà browser dùng**.

### 9.5. Hạn chế redirect dùng Host tùy ý

Ví dụ:

```nginx
# Cần cân nhắc nếu Host của request chưa qua kiểm tra allowlist.
return 308 https://$host$request_uri;
```

`$host` có thể phụ thuộc dữ liệu Host do client gửi (sau xử lý của Nginx). Nếu mục đích là chuyển một hostname được kiểm soát, nên dùng **tên cố định** hoặc một chính sách virtual host/allowlist rõ ràng:

```nginx
server {
    listen 80;
    server_name shop.example.com;

    return 308 https://shop.example.com$request_uri;
}
```

Các virtual host mặc định cần xử lý Host lạ theo chính sách riêng; HSTS không giải quyết Host-header injection hoặc open redirect.

## 10. Checklist kỹ thuật trước includeSubDomains và preload

Một ma trận duyệt triển khai có thể được tổ chức như sau:

| Nhóm kiểm tra | Câu hỏi bắt buộc | Bằng chứng chấp nhận |
| --- | --- | --- |
| Ownership | Ai sở hữu base domain và mọi nhánh dưới nó? | Danh sách DNS/các đội chịu trách nhiệm |
| DNS | Có record A, AAAA, CNAME, wildcard và tên tạo động nào? | Export DNS zone/IaC, inventory đã được review |
| HTTPS | Mọi hostname trình duyệt dùng có TLS trên port thực tế không? | Kiểm thử kết nối + URL end-to-end |
| Certificate | SAN/chain/expiry/SNI đúng từng host/peer? | Kết quả TLS handshake, giám sát gia hạn |
| HTTP legacy | Có hostname/port HTTP-only, trang thiết bị, portal nội bộ không? | Danh sách đã migrate/loại bỏ/di chuyển |
| Redirect | HTTP → HTTPS đúng host, không loop/downgrade? | Kiểm tra các hop, status, Location |
| Subdomains | `includeSubDomains` có khóa một dịch vụ còn phụ thuộc HTTP không? | Chủ sở hữu từng dịch vụ phê duyệt |
| Preload rules | Đã kiểm tra điều kiện chính thức tại thời điểm đăng ký? | Kết quả pre-check và review yêu cầu |
| Header | STS có trên HTTPS ở base, redirect, lỗi và mọi route không? | `curl -D -` và browser DevTools |
| Policy owner | CDN/LB/Nginx/backend có phát trùng hoặc ghi đè STS? | Trace header qua từng hop |
| Phát hành | Có rollout từng bước và cảnh báo TLS/chứng chỉ? | Runbook, canary, metrics, rollback |
| Rollback | Đội vận hành hiểu `max-age=0` không gỡ preload tức thì? | Phê duyệt rủi ro và phương án duy trì TLS |
| Người dùng | Các browser/client quan trọng có tương thích? | Kịch bản login, API, WSS, mobile/web |
| Tuổi thọ domain | Có kế hoạch đổi chủ sở hữu, ngừng domain hoặc subdomain? | Quy trình quản lý DNS dài hạn |

**Nguyên tắc chặn phát hành:** chỉ cần **một hostname con quan trọng còn HTTP-only**, hoặc một nhà cung cấp bên ngoài chưa thể bảo đảm HTTPS ổn định, thì **không bật `includeSubDomains` trên parent** và càng không gửi parent đi preload. Thay vào đó bảo vệ riêng các hostname đã sẵn sàng.

## 11. Kiểm thử chính sách bằng curl, OpenSSL và trình duyệt

### 11.1. Kiểm tra cú pháp Nginx trước reload

```bash
sudo nginx -t

# Quan sát cấu hình sau khi đọc các file include.
sudo nginx -T
```

`nginx -t` chỉ xác minh cấu hình hợp lệ và các file cần thiết có thể được mở; nó **không chứng minh DNS, chứng chỉ khi truy cập công khai, header tại CDN hay mọi subdomain đã đáp ứng điều kiện**. `nginx -T` có thể chứa thông tin nhạy cảm; không đăng lên kênh công khai.

Khi `nginx -t` thành công, reload theo phương thức quản lý của hệ thống và kiểm tra error log:

```bash
sudo nginx -s reload
sudo tail -n 100 /var/log/nginx/error.log
```

Không reload production chỉ để thử một ví dụ chưa được cấu hình chứng chỉ và vhost thật.

### 11.2. Kiểm tra header trên HTTPS, không bỏ xác thực TLS

```bash
# Thay bằng hostname thực do tổ chức sở hữu.
curl -sS -D - -o /dev/null https://shop.example.com/

# Kiểm tra một endpoint lỗi nhưng kết nối vẫn dùng HTTPS.
curl -sS -D - -o /dev/null https://shop.example.com/not-found

# Kiểm tra chuỗi redirect, không chỉ response cuối.
curl -sS -L -D - -o /dev/null https://shop.example.com/
```

Trong response HTTPS hợp lệ, tìm:

```http
Strict-Transport-Security: max-age=300
```

Với domain đã bật theo phạm vi rộng, kỳ vọng header tương ứng:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Không dùng `curl -k`/`--insecure` để “chứng minh HSTS hoạt động”**. Tùy chọn đó bỏ kiểm tra chứng chỉ của curl; trình duyệt có mô hình tin cậy riêng và HSTS chỉ có ý nghĩa trên HTTPS hợp lệ. Kiểm thử phải thất bại nếu cert sai host/hết hạn/không tin cậy.

`curl` cho thấy response header nhưng **không tự chứng minh browser đã ghi nhớ hay preload chính sách**. Cần kiểm tra qua trình duyệt có hỗ trợ HSTS và quan sát request HTTP được nâng cấp/không phát ra sau khi chính sách đã được học.

### 11.3. Kiểm tra HTTP redirect riêng

```bash
curl -sS -D - -o /dev/null http://shop.example.com/
```

Kỳ vọng redirect rõ ràng như:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/
```

Khi domain chưa HSTS hoặc client không hỗ trợ, redirect là tuyến chuyển tiếp quan trọng. Với preload base domain, phải kiểm tra **đường HTTP → HTTPS trên chính base hostname**, không chỉ `www`. Nên kiểm cả các path có query và phương thức mà ứng dụng dùng.

### 11.4. Kiểm TLS và SNI trên nhiều IP

Khi một hostname có nhiều A/AAAA hoặc CDN có nhiều điểm cuối, có thể thử từng IP với hostname/SNI đúng:

```bash
# Chỉ thay bằng địa chỉ IP thuộc dịch vụ mà bạn được phép kiểm thử.
curl -sS -D - -o /dev/null \
  --resolve shop.example.com:443:192.0.2.10 \
  https://shop.example.com/

# Ví dụ IPv6, IP tài liệu:
curl -sS -D - -o /dev/null \
  --resolve 'shop.example.com:443:[2001:db8::10]' \
  https://shop.example.com/
```

IP ví dụ `192.0.2.10`/`2001:db8::10` **không phải địa chỉ backend thực**; lệnh chỉ minh họa cú pháp. Dùng IP reachable thuộc hạ tầng đã được cho phép. `--resolve` giúp vẫn dùng URL hostname trong SNI và việc kiểm tra certificate.

Có thể dùng OpenSSL để kiểm tra chuỗi và tên SNI:

```bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -verify_return_error
```

Khi cần xác nhận SAN và chuỗi chứng chỉ, đọc đầy đủ output và đối chiếu với CA tin cậy. Kết nối TCP thành công **không** chứng minh HTTPS hợp lệ cho hostname.

### 11.5. Ma trận thử nghiệm các mã phản hồi

| Request hoặc tình huống | Điều phải xác minh |
| --- | --- |
| `GET /` trả 200 | HTTPS hợp lệ, header HSTS đúng giá trị |
| `GET /not-found` trả 404 | HSTS vẫn hiện diện khi context hiệu lực |
| Không có backend và Nginx trả 502/504 | HSTS do edge phát trên response HTTPS lỗi |
| `GET /login` trả 302/308 | `Location` giữ HTTPS, response HTTPS của host có HSTS |
| API trả 401/403 | Không vô tình mất HSTS do `add_header` ở location |
| Asset `/assets/app.js` | HSTS hiện diện nếu route khai báo header riêng |
| WebSocket handshake qua WSS | TLS đúng host và route, không dùng endpoint HTTP-only |
| Trang ở subdomain khác | HTTPS/redirect/chứng chỉ độc lập đều đạt |
| IPv4 và IPv6 | Các IP được quảng bá đều phục vụ TLS đúng |
| Base domain redirect sang `www` | HTTPS base trả HSTS trước redirect, khi cần preload base |

### 11.6. Kiểm browser đã học HSTS bằng cách nào?

Dùng một profile thử nghiệm và trình duyệt được hỗ trợ:

1. Truy cập **HTTPS hợp lệ** của hostname có HSTS thời hạn ngắn.
2. Dùng DevTools/network/security để xác minh certificate và response header.
3. Gõ URL `http://hostname/...` và quan sát trình duyệt dùng HTTPS **trước khi tạo request HTTP** (công cụ có thể hiển thị một chuyển đổi nội bộ; không nhất thiết có response HTTP 301 trên mạng).
4. Thử một hostname con nếu đang đánh giá `includeSubDomains`, nhưng chỉ với subdomain đã có HTTPS hoạt động.
5. Nếu browser đã ghi chính sách HSTS từ trước hoặc có preload, dùng một môi trường kiểm thử tách biệt để phân biệt hai nguồn chính sách. Chế độ riêng tư không phải bảo đảm bỏ qua danh sách preload tích hợp.

Đừng thử việc mất quyền truy cập bằng cách cố tình xóa certificate trên domain production. Hãy dùng domain lab riêng cùng thời hạn ngắn và một kế hoạch khôi phục rõ ràng.

## 12. Rollout an toàn và kế hoạch khắc phục

### 12.1. Rollout theo phạm vi trước, thời gian sau

Một quy trình thường an toàn hơn việc bật ngay toàn domain:

```mermaid
flowchart TD
    A["Inventory DNS / hostname / certificate"] --> B{"Mọi subdomain cần HTTPS đã sẵn sàng?"}
    B -->|Chưa| C["Giữ HSTS theo từng host; migrate subdomain"]
    B -->|Có| D["HSTS max-age ngắn cho host/bản thử"]
    D --> E["Quan sát TLS, redirect và error path"]
    E --> F["Tăng max-age cho phạm vi đã kiểm chứng"]
    F --> G["Bật includeSubDomains trên parent"]
    G --> H["Audit lại, giữ ổn định lâu dài"]
    H --> I{"Thực sự cần preload, đáp ứng điều kiện?"}
    I -->|Không| J["Duy trì HSTS, chưa đăng ký preload"]
    I -->|Có| K["Phê duyệt rủi ro và đăng ký preload"]
```

Đặc biệt: đừng dùng `includeSubDomains` ở parent như công cụ “ép các đội tự nâng cấp” khi chưa có đường phục hồi; người dùng thật có thể mất kết nối tới những hệ thống họ cần.

### 12.2. Nếu lỡ bật HSTS thời hạn dài

Nếu **chưa preload**, muốn giảm/xóa chính sách học động của hostname:

```nginx
# Chỉ để xử lý sự cố theo kế hoạch:
add_header Strict-Transport-Security "max-age=0" always;
```

Khi browser có thể kết nối HTTPS hợp lệ tới hostname và nhận header này, nó có thể xóa chính sách HSTS đã học của hostname đó. Tuy nhiên:

- Browser **chưa kết nối lại HTTPS** thì chưa nhận được header mới.
- Nếu certificate/HTTPS của hostname đã hỏng, browser có thể **không vào được** để nhận lệnh xóa.
- Chính sách từ **parent có includeSubDomains** vẫn có thể tiếp tục ép HTTPS vào hostname con dù con cố xóa chính sách riêng.
- Một hostname con có chính sách HSTS riêng đã học có thể cần được xử lý độc lập theo nguồn chính sách.
- Domain đã preload vẫn có thể bị ép HTTPS cho tới khi trạng thái preload được thay đổi trong browser.

Vì thế, biện pháp khôi phục ưu tiên khi gặp sự cố là **sửa HTTPS/certificate/route càng sớm càng tốt**, không coi việc bỏ header ở server là đủ để người dùng truy cập lại HTTP.

### 12.3. Nếu đã preload nhưng cần thay đổi hạ tầng

- Giữ phục vụ HTTPS hợp lệ trên domain/subdomain đã cam kết.
- Xác định chính xác nhánh nào đang lỗi, TLS handshake hay redirect/host routing.
- Nếu cần ngừng preload, đọc điều kiện **gỡ khỏi danh sách preload** và thực hiện quy trình đăng ký gỡ; không cam kết thời gian hoàn thành như một rollback nhanh.
- Tạo đường chuyển đổi application-level (ví dụ chuyển người dùng sang hostname mới hỗ trợ HTTPS) thay vì hy vọng browser lập tức trở lại HTTP.
- Phối hợp với domain owner, đội PKI/chứng chỉ, CDN/LB, bảo mật và chủ hệ thống phụ thuộc.

**Quan trọng:** không dùng một policy HSTS dài hạn trên base domain mà sau đó dự kiến tái sử dụng cùng DNS namespace cho thiết bị HTTP-only. Cần có kế hoạch vòng đời domain trong nhiều năm, không chỉ một lần deploy.

## 13. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần xem | Cách xử lý |
| --- | --- | --- |
| `curl -I http://...` thấy HSTS nhưng browser vẫn vào HTTP lần đầu | Header đến từ HTTP, không được tin; chưa có HSTS được học | Phát header trên HTTPS hợp lệ, kiểm browser |
| `https://www.example.com` có HSTS nhưng apex không có | HSTS đang đặt trên `www`, không áp ngược lên parent | Thiết lập HTTPS/HSTS riêng cho apex nếu cần bao phủ gốc |
| Subdomain cũ chỉ chạy HTTP đột nhiên không vào được | Parent phát `includeSubDomains` | Phục vụ HTTPS cho subdomain hoặc xử lý chính sách parent qua HTTPS |
| Website có certificate wildcard nhưng nhánh sâu lỗi | Wildcard một cấp không khớp multi-level name | Cấp chứng chỉ chứa SAN phù hợp từng hostname |
| Header HSTS có ở `/` nhưng mất ở `/api` | `add_header` ở location làm thay đổi kế thừa | Rà soát context/include; khai báo HSTS đầy đủ |
| Response 200 có HSTS nhưng 404/502 không có | Thiếu `always` hoặc context không hiệu lực | Dùng `always` đúng context, test từng error path |
| Browser đã được preload vẫn ép HTTPS dù `max-age=0` | Chính sách preloaded trong browser | Sửa HTTPS, tìm quy trình delist chính thức |
| HTTP redirect lặp liên tục sau CDN | TLS termination làm Nginx hiểu sai scheme | Kiểm tra TLS tại edge, trusted forwarded proto và rule redirect |
| Header bị lặp với giá trị khác nhau | Backend, Nginx, CDN cùng phát STS | Chọn policy owner, lọc/ghi đè theo thiết kế |
| HSTS đã bật nhưng API client cũ vẫn gọi HTTP | Client không triển khai HSTS | Chính sách API/client, từ chối HTTP hoặc redirect/endpoint riêng |
| Bật HSTS ở `app.example.com` nhưng `api.example.com` không bị ảnh hưởng | Hai hostname là sibling, không cùng nhánh | Tính lại phạm vi domain policy |
| TLS lỗi chỉ trên IPv6 | AAAA tới node thiếu chứng chỉ/route | Kiểm TLS từng IP/SNI, cân bằng DNS |
| Preload submission bị từ chối | Base thiếu header/redirect/cert hoặc chưa đủ max-age/includeSubDomains/preload | Chạy pre-check chính thức và sửa theo điều kiện hiện hành |
| Rollback header không chữa được truy cập | Browser còn policy đã học hoặc HTTPS đang lỗi | Duy trì/sửa HTTPS; chính sách hết hạn/gỡ preload mất thời gian |
| Website bị mất login sau đổi HTTPS | Cookie Secure, mixed content, redirect SSO hoặc CORS chưa đúng | Test toàn bộ login/session và callback trên HTTPS |

Khi debug, đi theo thứ tự **hostname → DNS → TLS/certificate → redirect → response header → browser HSTS state → backend/application**. Chỉ nhìn Nginx config hoặc kết quả một request `curl` đơn lẻ là chưa đủ.

## 14. Bài tập thực hành

### Bài tập A — Phạm vi includeSubDomains

`https://portal.example.com` trả:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Câu hỏi:** Những hostname nào trong danh sách sau có thể bị chính sách ấy ảnh hưởng: `portal.example.com`, `admin.portal.example.com`, `api.example.com`, `example.com`, `v2.admin.portal.example.com`?

**Đáp án:** `portal.example.com`, `admin.portal.example.com` và `v2.admin.portal.example.com`. `api.example.com` là nhánh sibling, `example.com` là parent, không thuộc phạm vi HSTS do portal gửi.

### Bài tập B — Nhận diện điều kiện chặn includeSubDomains

Tổ chức có `example.com`, `www.example.com` và `api.example.com` chạy HTTPS hợp lệ, nhưng `legacy.example.com:8080` chỉ nói HTTP. Nhóm bảo mật đề nghị:

```nginx
add_header Strict-Transport-Security
    "max-age=63072000; includeSubDomains; preload" always;
```

**Câu hỏi:** Có thể áp trên HTTPS của `example.com` không?

**Đáp án:** **Chưa nên.** `includeSubDomains` bao phủ cả `legacy.example.com` và có thể khiến browser cố dùng HTTPS trên cổng 8080, trong khi dịch vụ không hỗ trợ. Cần migrate/đổi domain hoặc ngừng dịch vụ legacy theo kế hoạch, xác minh toàn bộ namespace trước rồi mới cân nhắc chính sách rộng và preload.

### Bài tập C — Vì sao HTTPS ở www không đủ?

Nhóm triển khai `https://www.example.com` và redirect `http://example.com` trực tiếp sang `https://www.example.com`, nhưng không có HTTPS hợp lệ trên `example.com`.

**Yêu cầu:** giải thích vấn đề khi chuẩn bị preload `example.com`.

**Đáp án định hướng:** base domain cần HTTPS hợp lệ và có HSTS ở HTTPS response của chính `example.com`; cũng cần đáp ứng đường redirect HTTP → HTTPS theo điều kiện preload hiện hành. Chỉ có chứng chỉ/header ở `www` không đảm bảo parent được bảo vệ.

### Bài tập D — Kế thừa add_header

Xem cấu hình:

```nginx
server {
    listen 443 ssl;
    server_name shop.example.com;
    ssl_certificate /etc/nginx/tls/shop/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

    add_header Strict-Transport-Security "max-age=604800" always;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        add_header X-Request-ID $request_id always;
    }
}
```

**Câu hỏi:** Vì sao `/api` có thể thiếu HSTS dù `/` có? Đề xuất sửa.

**Đáp án:** Theo kế thừa `add_header` mặc định, khai báo một `add_header` tại location khiến các header ở server không tự được kế thừa. Khai báo lại `add_header Strict-Transport-Security "max-age=604800" always;` ở location hoặc dùng snippet chính sách phù hợp; kiểm tra với `curl` sau khi reload.

### Bài tập E — HTTPS và redirect sai sau load balancer

Browser kết nối HTTPS đến CDN. CDN chuyển HTTP nội bộ đến Nginx. Nginx có rule “nếu `$scheme = http` thì redirect HTTPS”, nên response quay lại CDN và gây redirect loop.

**Yêu cầu:** nêu hướng xử lý không hạ mức bảo mật.

**Đáp án định hướng:** xác định chính xác nơi TLS termination và nơi sở hữu redirect/HSTS; ưu tiên enforce HTTPS tại public edge, chuẩn hóa forwarded scheme chỉ từ proxy tin cậy, không tin `X-Forwarded-Proto` từ client tùy ý. Kiểm tra loop qua từng hop và đảm bảo header STS cuối cùng được browser nhận trên HTTPS hợp lệ.

### Bài tập F — Rollback preload

Một domain đã nằm trong preload list. Người vận hành bỏ dòng HSTS khỏi Nginx và cho rằng browser sẽ tự quay lại HTTP sau vài phút.

**Câu hỏi:** kết luận sai ở đâu?

**Đáp án:** Browser có thể tiếp tục ép HTTPS từ preload list được phân phối sẵn. Bỏ header không gỡ danh sách. Ngay cả `max-age=0` qua HTTPS cũng không loại ngay trạng thái preloaded. Cần giữ HTTPS hoạt động, xử lý lỗi TLS và dùng quy trình gỡ preload chính thức nếu thực sự cần.

### Bài tập G — Lập kế hoạch phát hành HSTS

Một tổ chức có 120 subdomain, nhiều nhóm vận hành và một CDN. Hãy lập kế hoạch gồm tối thiểu sáu điểm kiểm tra trước khi bật `includeSubDomains` tại apex.

**Đáp án gợi ý:** kiểm kê DNS/owner; thử HTTPS và chứng chỉ từng host/IPv4/IPv6/port; kiểm tra legacy HTTP-only và third-party CNAME; xác minh redirect và URL/callback; xác định chính sách HSTS do CDN hay Nginx sở hữu; test các status 2xx/3xx/4xx/5xx, WSS/login; giám sát cert/expiry; canary/staged rollout; rollback và phê duyệt của domain owner.

## 15. Checklist cuối cùng trước khi bật includeSubDomains/preload

- [ ] Nắm rõ rằng HSTS là chính sách browser nhận trên **HTTPS hợp lệ**, không phải header chỉ cần thêm ở cổng 80.
- [ ] Đã dùng `max-age` ngắn để kiểm thử và tăng dần theo bằng chứng; không bật một năm ở lần triển khai đầu tiên một cách mù quáng.
- [ ] Đã kiểm kê **toàn bộ subdomain** của hostname định dùng `includeSubDomains`, kể cả nhánh sâu, wildcard DNS và tên do bên thứ ba vận hành.
- [ ] Mọi subdomain/browser-facing service và cổng liên quan đã hỗ trợ HTTPS hợp lệ; không còn cổng web HTTP-only bị ảnh hưởng.
- [ ] Certificate SAN/chain/SNI, IPv4/IPv6, DNS và hệ thống tự gia hạn được xác minh.
- [ ] Các route redirect, callback/login, cookie, mixed content, WSS và API thực tế hoạt động qua HTTPS.
- [ ] Base domain có HTTPS và phát STS trên response redirect khi dự kiến đăng ký preload base.
- [ ] Đã xác định nơi sở hữu HSTS (CDN/LB/Nginx/backend), không phát duplicate/mâu thuẫn.
- [ ] `add_header ... always` có hiệu lực ở mọi location, cả response lỗi/redirect; đã kiểm tra kế thừa header thực tế.
- [ ] `curl` kiểm tra được header trên HTTPS **không bỏ TLS verification**; browser test cho thấy hành vi upgrade.
- [ ] `includeSubDomains` đã được các chủ hệ thống liên quan phê duyệt theo phạm vi DNS thực tế.
- [ ] Đối với `preload`, đã xem điều kiện chính thức hiện hành, xác minh max-age, includeSubDomains, token preload và quy trình đăng ký.
- [ ] Hiểu rằng token `preload` **chưa** đồng nghĩa browser đã preload domain; trạng thái phải xác minh sau quy trình phân phối.
- [ ] Kế hoạch rollback xét đến browser đã học HSTS, chính sách parent và thời gian gỡ preload có thể kéo dài.
- [ ] Có monitoring TLS/cert/redirect/5xx và runbook sửa HTTPS khi chính sách đã được ghi nhận.
- [ ] Chỉ triển khai trên domain có owner, quyền kiểm soát DNS và cam kết duy trì HTTPS dài hạn.

---

### Ghi nhớ

**HSTS giúp browser đã học chính sách không quay lại HTTP đối với hostname được bảo vệ.** `max-age` quyết định thời gian, `includeSubDomains` mở rộng đến mọi tên miền con, và `preload` là một phần của **quy trình đăng ký preload** — không phải phép bật ngay lập tức ở Nginx.

Trước khi bật `includeSubDomains`, phải xác nhận **toàn bộ nhánh DNS tương ứng** có thể vận hành HTTPS an toàn, bao gồm dịch vụ legacy, nội bộ, tên do bên thứ ba vận hành, IPv6, cổng không chuẩn và các luồng đăng nhập/stream. Trước khi đăng ký `preload`, cần xác minh thêm các yêu cầu của chương trình preload và chấp nhận rằng **không thể rollback ngay bằng cách xóa header**.

Hãy triển khai dần, phát header HSTS trên **HTTPS hợp lệ** bằng `add_header ... always` đúng context, kiểm tra từng route và error path, và duy trì kế hoạch cấp/gia hạn chứng chỉ đáng tin cậy. Việc ép HTTPS trên phạm vi rộng chỉ an toàn khi hạ tầng sẵn sàng và tổ chức có thể duy trì cam kết đó lâu dài.
