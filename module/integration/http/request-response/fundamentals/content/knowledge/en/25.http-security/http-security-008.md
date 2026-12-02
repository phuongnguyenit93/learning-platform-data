# SSRF: ranh giới kiểm soát khi máy chủ gọi URL từ dữ liệu bên ngoài

## 1. SSRF là gì và vì sao liên quan trực tiếp đến HTTP request-response?

**Server-Side Request Forgery (SSRF)** là nhóm lỗ hổng trong đó một tác nhân bên ngoài có thể khiến **máy chủ** gửi request đến một đích mà hệ thống không có ý định cho phép tác nhân đó chọn. Dữ liệu đầu vào thường là URL, hostname, đường dẫn tài nguyên từ xa hoặc một tham số có thể chuyển thành đích kết nối.

Về mặt HTTP, thao tác "máy chủ lấy dữ liệu từ URL" nhìn giống một HTTP client bình thường: phân tích URL, phân giải DNS, mở kết nối, gửi method và header, nhận status code, header, body, có thể theo redirect. Khác biệt an ninh quan trọng là **máy chủ có vị trí mạng, danh tính và quyền truy cập khác với người gửi URL**. Một endpoint chỉ nhìn thấy từ mạng nội bộ của máy chủ có thể không truy cập được từ Internet.

Ví dụ, một ứng dụng tạo ảnh xem trước nhận JSON:

```http
POST /api/previews HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"url":"https://images.example.test/photo/42.jpg"}
```

Sau khi nhận request, ứng dụng có thể thực hiện request thứ hai:

```http
GET /photo/42.jpg HTTP/1.1
Host: images.example.test
Accept: image/*
```

Hai request này có **hai chủ thể gửi khác nhau**. Request đầu do trình duyệt gọi đến ứng dụng; request sau do **máy chủ ứng dụng** gửi đi. Nếu URL thứ hai được chọn tự do, ứng dụng có nguy cơ bị biến thành cầu nối tới các dịch vụ mà trình duyệt không được phép truy cập.

Sau bài học, bạn cần:

- Nhận diện luồng dữ liệu không tin cậy khiến backend tạo HTTP request.
- Phân biệt đích URL ban đầu với **địa chỉ IP thực sự được kết nối** và đích mới sau redirect.
- Giải thích tác động của DNS, HTTP method, status 3xx, header, body, timeout và kết nối đối với SSRF.
- Thiết kế kiểm soát theo nhiều lớp: định danh đích, parser URL, chính sách DNS/IP, kết nối, HTTP client và mạng egress.
- Đọc dấu hiệu trong log và thiết kế kiểm thử SSRF an toàn trong môi trường có quyền.

## 2. Mô hình đe dọa: ai chọn đích, ai thực sự gửi request?

Đường đi tổng quát:

```text
Người dùng / hệ thống bên ngoài
       │
       │ POST /preview { "url": "..." }
       ▼
Ứng dụng web (đang giữ quyền truy cập mạng riêng)
       │
       │ Parse URL → DNS → chọn IP → kết nối → HTTP GET
       ▼
Đích thực tế (website công khai, dịch vụ nội bộ,
              loopback, metadata service, ... )
       │
       │ HTTP response: status + header + body
       ▼
Ứng dụng trả ảnh, bản xem trước, lỗi hoặc lưu kết quả
       │
       ▼
Người dùng / hệ thống bên ngoài
```

Để đánh giá một luồng, hỏi:

1. **Ai kiểm soát thông tin đích?** Người dùng có chọn toàn bộ URL, hostname, đường dẫn, port hoặc chỉ chọn một ID trong danh sách do server quản lý?
2. **Backend có thể gọi đến đâu?** Mạng công cộng, subnet nội bộ, loopback, endpoint quản trị, dịch vụ cloud metadata, DNS hoặc proxy?
3. **Request chạy với quyền gì?** Có tự động kèm cookie, Authorization, token dịch vụ, mTLS certificate hay danh tính cloud không?
4. **Response đi về đâu?** Được trả nguyên cho người dùng, chỉ trích xuất ảnh/metadata, ghi cache hay chỉ thể hiện qua thời gian phản hồi?
5. **HTTP client có tự xử lý redirect hoặc proxy không?** Đích cuối có thể khác xa URL ban đầu.

SSRF không đòi hỏi người dùng phải nhìn thấy nội dung response. Nếu phản hồi không được trả về nhưng request vẫn được gửi, đó có thể là **blind SSRF**; tác động còn tùy hành vi mạng và dịch vụ đích.

### Những chức năng thường cần rà soát

| Chức năng | Dữ liệu ảnh hưởng đích | Vì sao có nguy cơ |
| --- | --- | --- |
| URL preview, unfurl liên kết | URL do người dùng dán | Máy chủ lấy HTML, favicon, Open Graph metadata. |
| Tải ảnh/PDF/CSV từ URL | Link nhập vào hoặc trong tài liệu | Backend tải tài nguyên và có thể theo liên kết thứ cấp. |
| Webhook và callback | URL nhận sự kiện | Hệ thống tự gửi request tới địa chỉ do đối tác đăng ký. |
| Trình đọc feed, importer | Feed URL, URL của mục con | Nội dung từ xa có thể chứa thêm URL phải truy xuất. |
| Render HTML sang PDF hoặc chụp ảnh website | HTML/CSS/URL được render | Renderer có thể tải stylesheet, font, ảnh hoặc URL lồng nhau. |
| Proxy, gateway, kiểm tra trạng thái URL | Host/URL đầu vào | Máy chủ có thể chuyển tiếp request không nằm trong phạm vi dự định. |

Cần kiểm tra **URL gián tiếp** nữa: một trang HTML hợp lệ có thể chứa ảnh và CSS trỏ sang đích khác; một JSON công khai có thể chứa URL cần gọi tiếp.

## 3. Phân biệt dữ liệu URL với quyền truy cập mạng

URL là mô tả tài nguyên, không phải chứng nhận rằng tài nguyên đó được phép truy cập. Với ví dụ:

```text
https://media.example.test:443/previews/42.png?size=small#top
└─scheme┘ └─────host──────┘port└────path────┘└─query┘└fragment┘
```

- **Scheme** xác định giao thức, thường giới hạn thành `http` và `https`; không để thư viện tự chấp nhận `file`, `gopher`, `ftp`, `data` hoặc scheme lạ nếu tính năng chỉ cần HTTP.
- **Host** là tên logic để phân giải DNS hoặc IP literal; tên trông có vẻ hợp lệ chưa nói lên địa chỉ socket cuối cùng.
- **Port** là cổng kết nối; các cổng quản trị hoặc dịch vụ không thuộc phạm vi phải bị chặn, kể cả khi host trông quen thuộc.
- **Path và query** là dữ liệu HTTP gửi tới origin; có thể mang token hoặc điều khiển hành vi endpoint, nên cũng cần chính sách nghiệp vụ.
- **Fragment** (phần sau dấu `#`) không được gửi trong HTTP request-target tới origin; nó không phải cách kiểm soát hay xác thực phía server.
- **Userinfo**, nếu URL có, có thể gây nhầm lẫn khi người đọc nhìn địa chỉ. Dịch vụ chỉ cần URL công khai thường nên loại bỏ hoặc từ chối URL có userinfo.

Với HTTP/1.1, ứng dụng có thể gửi request-target dạng đường dẫn và query, cùng header `Host`. Với HTTP/2 và HTTP/3, authority thường được diễn đạt bằng pseudo-header `:authority`. Trong mọi phiên bản, **địa chỉ mà TCP/QUIC thực sự kết nối** là một yếu tố khác với chuỗi hostname hiển thị.

Một lỗi kiểm soát phổ biến là so khớp chuỗi trên **toàn URL** để kết luận host được phép. Phải parse URL bằng một thư viện thống nhất, lấy **thành phần host sau khi chuẩn hóa**, rồi mới áp dụng chính sách. Cần tính đến chữ hoa/thường, dấu chấm cuối domain, tên miền quốc tế (IDN/Punycode), địa chỉ IPv6 trong dấu ngoặc vuông, ký tự mã hóa và các cách biểu diễn IP khác nhau.

## 4. Ranh giới kiểm soát thứ nhất: chọn đích theo nghiệp vụ

Phòng vệ mạnh nhất bắt đầu bằng câu hỏi: **chức năng có thực sự cần nhận một URL tùy ý không?**

### Mẫu A — chọn ID do server quản lý

Ví dụ một hệ thống ảnh chỉ cần lấy logo đối tác. Thay vì client truyền bất kỳ URL nào:

```json
{"partnerId":"partner-17"}
```

Backend tra cứu bảng cấu hình server-side:

```text
partner-17 → https://assets.partner.example.test/logo.png
```

Client có thể chọn **đối tượng nghiệp vụ**, còn hostname, scheme, port và đường đi nằm trong cấu hình được quản lý. Mẫu này giảm đáng kể bề mặt SSRF.

### Mẫu B — allowlist đích được kiểm soát

Nếu buộc phải nhận URL, cấu hình các hostname hoặc origin được phép. Đối với host, so khớp chính xác hoặc theo hậu tố **có ranh giới nhãn DNS** rõ ràng. Ví dụ, chính sách cho phép `cdn.example.test` và các subdomain đã được phê duyệt không có nghĩa là chấp nhận mọi chuỗi chỉ vì chứa `example.test`.

Đối với webhook phải gửi cho nhiều khách hàng, một allowlist cố định có thể không thực tế. Khi đó cần kết hợp chính sách scheme, port, IP đích, xác minh DNS/địa chỉ kết nối, hạn chế redirect, egress filtering, quota và cách quản lý endpoint đã đăng ký.

**Lưu ý:** allowlist do người dùng tự cung cấp cùng request không tạo ra ranh giới tin cậy. Người dùng không được tùy ý thay đổi chính sách để hợp thức hóa đích mình vừa nhập.

### Mẫu C — khi bắt buộc cho phép URL công khai linh hoạt

Ví dụ dịch vụ preview muốn lấy ảnh từ nhiều website công khai. Khi đó không có danh sách hostname đóng; phải áp dụng các lớp kiểm soát còn lại và chấp nhận rằng việc "chỉ cho Internet công khai" không hoàn toàn tương đương với "chỉ tới những tài nguyên an toàn". Dịch vụ public có thể thực hiện hành vi phụ hoặc proxy sang nơi khác.

## 5. Ranh giới thứ hai: DNS và địa chỉ IP thực sự được gọi

Sau khi parse URL, client cần biết host trỏ đến địa chỉ nào. Việc này có thể liên quan nhiều bản ghi `A`/`AAAA`, alias `CNAME`, cache DNS, resolver nội bộ, proxy hoặc kết quả thay đổi theo thời gian.

Một tên miền bên ngoài có thể phân giải về địa chỉ **không được phép truy cập**. Vì vậy:

- Không tin rằng tên miền có vẻ công khai đồng nghĩa IP đích công khai.
- Xét **tất cả** địa chỉ A/AAAA mà resolver có thể trả về, thay vì chỉ kiểm tra địa chỉ đầu tiên.
- Áp dụng chính sách với cả IPv4 và IPv6, cùng các biểu diễn đặc biệt của IP.
- Kiểm tra **địa chỉ đích của kết nối được thiết lập**; không chỉ kiểm tra kết quả DNS ở một thời điểm rồi mặc cho HTTP client phân giải lại sau đó.
- Nếu dùng outbound proxy, kiểm soát cũng phải có hiệu lực ở **nơi thực sự chọn/kết nối đích**, vì backend có thể chỉ nhìn thấy IP của proxy.

### Những vùng đích thường phải chặn trong dịch vụ chỉ được truy cập Internet công khai

| Loại địa chỉ | Ví dụ hoặc vùng minh họa | Nguy cơ |
| --- | --- | --- |
| Loopback | `127.0.0.0/8`, `::1/128` | Dịch vụ chỉ lắng nghe trên chính máy chủ. |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | API quản trị, cơ sở dữ liệu hoặc dịch vụ mạng nội bộ. |
| Link-local | `169.254.0.0/16`, `fe80::/10` | Giao tiếp liên kết cục bộ; một số nền tảng có endpoint metadata. |
| IPv6 Unique Local | `fc00::/7` | Mạng riêng trong môi trường IPv6. |
| Multicast, unspecified, broadcast, địa chỉ dành riêng | Ví dụ `0.0.0.0`, `::` và các dải special-purpose tương ứng | Không phải đích Internet công khai hợp lệ cho tính năng này. |
| IPv4-mapped IPv6 hoặc biểu diễn IP khác | Địa chỉ IPv4 được ánh xạ qua dạng IPv6 | Cần phân loại theo địa chỉ đích thực chất, tránh lọt chính sách IPv4. |

Bảng chỉ nêu các **nhóm tiêu biểu**, không phải danh sách đầy đủ để chép vào production. Hệ thống cần dùng tập phân loại IP chính xác, được cập nhật theo IANA Special-Purpose Address Registries, và thêm chính sách cụ thể cho VPC, VPN, NAT, peering và endpoint của tổ chức. Một IP được phân loại là **global/unicast** cũng không tự chứng minh rằng dịch vụ đó đã được nghiệp vụ cho phép.

### DNS rebinding và thời điểm kiểm tra

Giả sử hệ thống kiểm tra DNS khi nhận URL và thấy một IP được phép, nhưng khi HTTP client mở kết nối nó lại truy vấn DNS lần nữa và nhận IP nội bộ. Kiểm tra ban đầu đã trở nên không còn giá trị đối với kết nối thực.

```text
T0: validate URL → DNS(host) = IP_A (được phép)
T1: HTTP client tự DNS(host) = IP_B (không được phép)
T2: mở socket tới IP_B
```

Đây là vấn đề **time-of-check/time-of-use (TOCTOU)**; DNS rebinding là một trong các kỹ thuật có thể khiến địa chỉ thay đổi qua các lần phân giải. Kiểm soát đúng cần ràng buộc bước phân giải, lựa chọn IP và kết nối với nhau hoặc xác minh IP kết nối thực tế tại điểm egress, rồi thực thi chính sách chặn ở lớp mạng.

Không nên chỉ lấy IP từ resolver của ứng dụng để kiểm tra rồi đưa lại hostname vào HTTP client mà không biết client sẽ chọn địa chỉ nào. Cũng không thể chỉ dựa vào độ dài TTL của DNS để giải quyết toàn bộ vấn đề.

## 6. Ranh giới thứ ba: redirect HTTP có thể đổi đích

HTTP response có status `3xx` thường chứa header `Location`. HTTP client có thể tự động đi theo URL mới. Vì thế, kiểm tra duy nhất URL đầu vào là thiếu:

```text
URL người dùng đưa vào
  │  GET /old
  ▼
Đích A được phép
  │  HTTP/1.1 302 Found
  │  Location: https://another.example.test/new
  ▼
Đích B mới — phải được kiểm tra như một đích mới
```

Đích B có thể thay hostname, scheme, port, địa chỉ IP và miền tin cậy. Nếu B trả tiếp redirect, từng hop phải được xét lại.

Các mã thường gặp:

| Status | Ý nghĩa trong việc xử lý redirect | Điểm cần nhớ cho SSRF |
| --- | --- | --- |
| `301 Moved Permanently` | Tài nguyên chuyển vĩnh viễn; client có thể thay POST thành GET theo thực hành tương thích. | URL mới phải kiểm tra lại. |
| `302 Found` | Chuyển hướng tạm thời; một số client đổi POST thành GET. | Không suy đoán method ở hop mới nếu chưa biết client cụ thể. |
| `303 See Other` | Chỉ tới tài nguyên khác; thường lấy tài nguyên qua GET/HEAD. | Kiểm tra lại URL và dữ liệu header. |
| `307 Temporary Redirect` | Chuyển tạm thời nhưng không đổi method và body khi tự động theo redirect. | Có thể gửi lại body nhạy cảm nếu cấu hình sai. |
| `308 Permanent Redirect` | Chuyển vĩnh viễn, giữ method và body. | Cần kiểm soát cả đích và dữ liệu được chuyển tiếp. |

Chính sách an toàn thường là **tắt tự theo redirect** nếu tính năng không cần. Nếu cần redirect, triển khai xử lý thủ công với số hop tối đa, kiểm tra lại scheme/host/port/DNS/IP/kết nối **ở mỗi hop**, cấm downgrade từ HTTPS sang HTTP khi không có nhu cầu, và không tự chuyển cookie, token, Authorization hoặc các header nhạy cảm sang origin khác.

Header `Location` có thể là URL tương đối. Khi đó phải resolve theo URL hiện tại bằng cùng thư viện URL; không dùng thao tác nối chuỗi tùy ý.

## 7. Ranh giới thứ tư: HTTP client và quyền của máy chủ

Khi backend mở kết nối đến đích, nhiều chi tiết HTTP có thể làm SSRF nguy hiểm hơn:

- **Method:** GET thường dùng để tải tài nguyên, nhưng một endpoint nội bộ có thể vẫn có tác dụng phụ; không nên coi GET mặc định là vô hại. POST/PUT/DELETE có thể làm thay đổi trạng thái nếu ứng dụng chuyển method từ dữ liệu người dùng.
- **Header:** Không chuyển nguyên header `Cookie`, `Authorization`, API key, token nội bộ hoặc header danh tính vào request ngoài ý định. Header `Host`/`:authority`, SNI và kiểm tra TLS certificate phải phản ánh đúng đích được phép.
- **Body:** Một request do backend gửi có thể mang dữ liệu người dùng, dữ liệu server đã biến đổi hoặc bí mật vô tình được đính kèm. Cần giới hạn kích thước và phạm vi dữ liệu.
- **Response:** Status `200` không chứng minh đích an toàn; `401`/`403` vẫn có thể tiết lộ rằng một dịch vụ tồn tại. Response body, header và timing có thể làm lộ thông tin nếu trả nguyên cho người dùng.
- **Content-Type:** Chỉ kiểm tra `Content-Type: image/png` chưa đủ; phía kia tự đặt được header. Khi nghiệp vụ cần ảnh, phải kiểm tra nội dung thật, giới hạn kích thước và xử lý trên thư viện an toàn.
- **Timeout và connection pool:** Kết nối chậm, stream dài, body lớn hoặc redirect vòng có thể làm cạn tài nguyên. Đặt timeout cho DNS/kết nối/đọc/toàn request, giới hạn redirect, kích thước response, đồng thời bảo vệ connection pool.
- **Proxy:** HTTP proxy hoặc cấu hình môi trường có thể thực hiện DNS và TCP connect thay ứng dụng. Nếu điểm kiểm tra và điểm kết nối khác nhau, phải điều chỉnh kiến trúc enforcement.
- **Cache:** Không cache response lấy từ đích tùy ý dưới khóa thiếu thông tin về URL/ngữ cảnh người dùng; tránh biến cache thành nơi phát tán dữ liệu nhạy cảm lấy nhầm.

### Một điểm dễ bị nhầm: status code không phải chính sách đích

Một response `302`, `403` hoặc `500` phản ánh **thông điệp trả lời của server đích**. Nó không xác nhận rằng đích đáng được gọi. Chính sách SSRF phải quyết định **trước khi mở kết nối** và tiếp tục có hiệu lực qua các lần chuyển đích.

## 8. Các hình thức SSRF thường gặp và giới hạn của bằng chứng

**SSRF trực tiếp có đọc phản hồi:** Backend lấy tài nguyên do client chọn rồi trả body hoặc nội dung đã xử lý cho client. Nếu chọn được đích không được phép, phản hồi có thể làm lộ dữ liệu.

**Blind SSRF:** Backend gọi đích nhưng không trả body cho client; dấu hiệu có thể chỉ là callback quan sát trong môi trường thử nghiệm được phép, thay đổi timing, lỗi hoặc log ở phía server.

**SSRF qua tài nguyên lồng nhau:** URL ban đầu hợp lệ, nhưng nội dung HTML/CSS/JSON/PDF khiến renderer hoặc importer gọi tiếp những URL khác. Kiểm soát cần áp dụng ở *mọi request phát sinh*, không chỉ request đầu tiên.

**SSRF qua redirect:** Một đích đã qua kiểm tra trả `Location` dẫn tới đích bị cấm; HTTP client tự theo redirect nếu không được cấu hình an toàn.

**SSRF qua bất đồng cách parse URL:** Hai thành phần diễn giải host hoặc authority khác nhau do cú pháp URL, mã hóa hoặc chuẩn hóa. Một tầng cho phép theo chuỗi nhìn thấy, tầng khác dùng host khác để kết nối.

**SSRF qua DNS/đường mạng:** Host ban đầu trỏ tới IP công khai trong bước kiểm tra nhưng kết nối thật tới IP riêng, hoặc lưu lượng qua proxy/NAT/VPC đi tới tài nguyên ngoài phạm vi.

Cần tách **điều kiện có thể bị lạm dụng** khỏi **bằng chứng khai thác thành công**. Việc URL được chấp nhận chưa đủ chứng minh backend đã kết nối tới đích. Việc xuất hiện status code bất thường cũng không đủ chứng minh phản hồi hoặc dữ liệu đã bị lộ.

## 9. Tác động có thể xảy ra

| Nhóm tác động | Cơ chế khái quát | Điều kiện phụ thuộc |
| --- | --- | --- |
| Truy cập dịch vụ nội bộ | Backend có thể kết nối tới API, dashboard hay service không công bố ra ngoài | Đường mạng cho phép, endpoint tồn tại, kiểm soát đích thiếu. |
| Rò rỉ metadata hoặc thông tin định danh | Backend truy cập tài nguyên môi trường chạy ứng dụng | Cơ chế metadata, quyền và biện pháp bảo vệ của nền tảng cụ thể. |
| Tác dụng phụ tại dịch vụ khác | Backend gửi request tới endpoint thay đổi dữ liệu hoặc kích hoạt thao tác | Method, header, xác thực và endpoint mục tiêu. |
| Quét/định danh tài nguyên qua tín hiệu gián tiếp | Phân biệt timeout, lỗi kết nối, status hoặc kích thước phản hồi | Mức quan sát mà ứng dụng trả ra; hành vi mạng. |
| Rò rỉ response tới người dùng hoặc cache | Ứng dụng trả/lưu response từ nguồn không được phép | Cách xử lý body, chính sách cache, phân quyền và logging. |
| Cạn tài nguyên | Fetch dữ liệu cực lớn, server chậm hoặc chuỗi redirect dài | Timeout, quota, rate limit, giới hạn body và connection pool. |

SSRF có thể rất nghiêm trọng khi backend giữ quyền rộng hoặc nằm trong một mạng giàu tài nguyên. Tuy nhiên, **không phải SSRF nào cũng đọc được dữ liệu bí mật**; tác động phải được đánh giá từ kiến trúc, quyền, đích có thể tiếp cận và dữ liệu phản hồi thực tế.

## 10. Thiết kế kiểm soát nhiều lớp

Để một URL bên ngoài trở thành request hợp lệ, mỗi lớp kiểm soát phải trả lời được một câu hỏi rõ ràng:

| Lớp | Câu hỏi phải kiểm soát | Biện pháp |
| --- | --- | --- |
| Nghiệp vụ | Người dùng có được chọn đích này không? | Ưu tiên ID cấu hình server, registry đích, allowlist do hệ thống quản lý. |
| URL parser | Đây chính xác là scheme, host, port, userinfo nào? | Một parser chuẩn; từ chối input mơ hồ/sai cú pháp; canonicalize trước khi so chính sách. |
| DNS/IP | Host được phép phân giải tới những địa chỉ nào? | Xét toàn bộ A/AAAA, phân loại IP special-purpose, kiểm soát DNS và endpoint của tổ chức. |
| Kết nối | Socket/proxy thực sự đến IP và port nào? | Ràng buộc lựa chọn IP với connect, kiểm tra peer, egress proxy/firewall chặn mặc định. |
| Redirect | Đích mới có còn hợp lệ không? | Tắt redirect tự động hoặc đánh giá lại toàn bộ chính sách ở từng hop. |
| HTTP request | Backend sẽ gửi method, header, body và bí mật gì? | Method cố định theo nghiệp vụ, không chuyển token/header nhạy cảm, TLS đúng host. |
| HTTP response | Body, status và header được xử lý ra sao? | Giới hạn bytes/thời gian, xác minh dữ liệu, không phản chiếu dữ liệu không cần thiết. |
| Vận hành | Có quan sát được việc chính sách bị từ chối/bỏ qua không? | Log có correlation, đích đã chuẩn hóa và lý do từ chối; kiểm thử định kỳ. |

### Lớp mạng egress có vai trò độc lập

Bộ lọc URL trong ứng dụng có thể có lỗi hoặc bị bỏ qua ở một code path khác. Network policy, firewall và egress proxy cần chặn truy cập tới các dải riêng hoặc đích không được phép **từ chính workload fetch URL**. Khi có thể, triển khai dịch vụ fetch trong môi trường cô lập với danh sách đích/port được cấp phép, credential tối thiểu và không có đường mạng tới control plane nội bộ.

Đối với dịch vụ chạy trên cloud, áp dụng biện pháp bảo vệ metadata phù hợp nhà cung cấp, vai trò IAM tối thiểu, cấu hình mạng và bảo vệ endpoint quản trị. Không lấy việc "ứng dụng tự lọc URL" làm lớp bảo vệ duy nhất.

### Nguyên tắc khi sử dụng proxy

Nếu backend kết nối đến một proxy có thể gọi bất kỳ đích nào, chặn IP private tại máy backend chưa đảm bảo an toàn. Proxy phải **thực thi cùng chính sách cho đích cuối**. Cần định rõ thành phần nào sở hữu DNS, quyết định IP và chịu trách nhiệm ghi log deny.

## 11. Pseudocode: xử lý URL đầu vào một cách có kiểm soát

Đoạn sau mô tả luồng xử lý về mặt kiến trúc, **không phải một HTTP client production hoàn chỉnh**. Các hàm xác minh IP/kết nối phải được triển khai bằng thư viện và egress infrastructure phù hợp:

```text
function fetch_preview(untrusted_url, caller):
    assert caller_may_use_preview()

    current_url = parse_uri_strictly(untrusted_url)
    hops = 0

    while true:
        if hops > MAX_REDIRECTS:
            reject("redirect limit exceeded")

        target = normalize_and_validate_target(current_url)
        # validate target.scheme in {https} (or allow http only if needed)
        # reject userinfo, invalid authority, unsupported port, etc.
        # match host/origin against server-owned business policy

        candidates = resolver.resolve_all_A_and_AAAA(target.host)
        if candidates is empty:
            reject("unresolvable target")
        if any candidate violates destination policy:
            reject("disallowed destination")

        # Network layer must also enforce destination policy.
        # Connect to a chosen permitted IP without silently resolving
        # the hostname again to a different IP.
        connection = approved_connector.connect(
            selected_ip_from=candidates,
            port=target.port,
            tls_name=target.host,
            enforce_peer_ip_policy=true
        )
        verify_tls_certificate_for(target.host, connection)

        response = http_request(
            connection=connection,
            method=GET,
            path_and_query=target.path_and_query,
            host_or_authority=target.host,
            allowed_headers={Accept: "image/*"},
            no_credentials_from_caller=true,
            redirect_mode=MANUAL,
            total_deadline=REQUEST_DEADLINE,
            max_response_bytes=MAX_BYTES
        )

        if response.status is redirect:
            next_url = resolve_location_against(
                current_url, response.headers["Location"])
            close_or_release_connection_safely(connection)
            current_url = next_url
            hops = hops + 1
            continue

        require_expected_response_type_and_size(response)
        return safely_processed_preview(response.body)
```

**Các điểm phải hiểu khi áp dụng:**

- Kiểm tra URL ban đầu **chưa đủ**; vòng lặp phải kiểm tra lại sau `Location`.
- IP và cổng dùng cho `connect` phải nằm trong tập đã kiểm tra; nếu HTTP client tự DNS lần hai, phải có thêm cơ chế kiểm tra kết nối thật hoặc chặn ở egress.
- TLS certificate phải được xác minh theo hostname đã được phép, không theo IP literal thay thế một cách tùy tiện. Không tắt xác minh TLS chỉ để tự chọn IP.
- Pseudocode từ chối nếu **bất kỳ** địa chỉ trả về nào không hợp lệ: đây là một chính sách fail-closed đơn giản. Hệ thống có thể chọn chính sách khác, nhưng bắt buộc bảo đảm mọi địa chỉ *có khả năng được kết nối* đều thỏa điều kiện.
- Mã thực phải quản lý pool, response streaming, timeout DNS, HTTP/2 connection reuse, proxy behavior và close/release kết nối an toàn.
- Trường hợp không cần redirect, bỏ toàn bộ vòng lặp và đặt chế độ `NEVER` cho tự chuyển hướng sẽ đơn giản hơn.

## 12. Quan sát và xử lý lỗi HTTP

Giả sử client nhập một URL không nằm trong chính sách. Backend nên từ chối **trước khi gửi request tới đích**. Ứng dụng có thể trả status `400 Bad Request` cho URL sai cú pháp, `403 Forbidden` khi chính sách không cho phép, hoặc `422 Unprocessable Content` khi dữ liệu hợp lệ về cú pháp nhưng không đáp ứng quy tắc nghiệp vụ. Cách chọn status phụ thuộc thiết kế API; **không nên dùng status để tiết lộ IP nội bộ, cấu trúc mạng hay secret**.

Nếu một URL được phép nhưng upstream thất bại, ứng dụng có thể trả `502 Bad Gateway` hoặc `504 Gateway Timeout` tùy nguyên nhân và vai trò gateway. Cần phân biệt lỗi DNS, TLS, kết nối, parse response, quá giới hạn byte và timeout trong **log nội bộ**; không nhất thiết trả chi tiết ấy nguyên văn cho người gọi.

Một bản ghi quan sát *giả lập*:

```text
trace=preview-8 caller=tenant-21 url_scheme=https
target_host=images.example.test target_port=443
dns_candidates=[public-ip-1] connected_peer=public-ip-1
redirect_hops=0 outbound_method=GET upstream_status=200
bytes_read=16384 decision=ALLOW duration_ms=83

trace=preview-9 caller=tenant-21 url_scheme=https
target_host=internal-target.invalid target_port=443
dns_candidates=[private-ip-1] decision=DENY_PRIVATE_ADDRESS
outbound_connect_attempted=false
```

Trong hệ thống thật, dùng thông tin định danh kết nối và IP đã được xử lý phù hợp chính sách log. Không ghi raw URL chứa query token, userinfo, header Authorization, cookie hoặc body nhạy cảm. Các chỉ số có ích gồm: số lần từ chối theo nguyên nhân, timeout, redirect vượt giới hạn, tỷ lệ lỗi upstream, lượng byte tải và connection failures.

**Điều tra SSRF phải liên kết hai request:** request inbound yêu cầu fetch và request outbound do máy chủ tạo. Chỉ nhìn access log inbound sẽ bỏ sót quyết định DNS, IP kết nối, redirect và status từ origin.

## 13. Kiểm thử trong môi trường cô lập có quyền

Tạo một test harness với HTTP server công khai giả lập, redirect server giả lập và dịch vụ chỉ truy cập qua mạng lab. Các hostname dưới `.test` và `.invalid` dùng để minh họa; cần cấu hình resolver của lab để có địa chỉ kiểm soát được. Không dùng hệ thống bên ngoài không được phép làm đích thử nghiệm.

| Ca kiểm thử | Input hoặc tình huống | Kết quả mong đợi |
| --- | --- | --- |
| URL hợp lệ | HTTPS tới origin nằm trong allowlist và IP được phép | Fetch thành công, response bị giới hạn kích thước. |
| Scheme không phù hợp | URL dùng scheme không phải HTTP(S) | Từ chối trước khi kết nối. |
| URL có userinfo hoặc authority sai cú pháp | Parser đầu vào nhận chuỗi không được hỗ trợ | Từ chối nhất quán. |
| Host nhìn giống allowlist nhưng không cùng nhãn DNS | Chuỗi host chứa tên miền cho phép ở vị trí không hợp lệ | Từ chối theo parsed host. |
| IP loopback/private/link-local | Target chỉ về dải mạng không được phép | Từ chối trước connect, kể cả IPv6. |
| Bản ghi DNS hỗn hợp | Một hostname có cả A/AAAA hợp lệ và bị cấm | Không kết nối tới địa chỉ bị cấm; chính sách fail-closed có thể từ chối cả hostname. |
| Thay đổi DNS sau bước kiểm tra | Resolver trả địa chỉ khác trước lúc connect | Chỉ kết nối IP đã được xác minh, hoặc egress chặn địa chỉ mới. |
| Redirect tới đích bị cấm | Origin được phép phản hồi 302 với Location ngoài chính sách | Không tự theo redirect tới đích bị cấm. |
| Redirect nhiều hop hoặc lặp | Vòng chuyển hướng trong lab | Dừng sau giới hạn hop, không làm cạn pool. |
| Tài nguyên lớn/chậm | Server giả lập stream body vượt quota hay trì hoãn | Hủy request khi vượt byte/timeout, giải phóng tài nguyên. |
| Chuyển header giữa origin | Redirect từ origin A đến origin B | Không chuyển Authorization/cookie nội bộ sang B. |
| URL lồng nhau trong HTML/PDF | Renderer tạo thêm request cho CSS/ảnh | Cùng chính sách egress được áp dụng với mọi tài nguyên thứ cấp. |
| Outbound proxy | Client gửi qua proxy của lab | Proxy vẫn kiểm tra đích cuối và từ chối đích bị cấm. |
| HTTPS với tên miền và IP được ghim | Kết nối IP được phép của host đã duyệt | SNI/certificate vẫn được xác minh theo hostname. |

Khi kiểm thử, nên ghi đồng thời: URL đã parse, địa chỉ DNS nhìn thấy, IP kết nối thực tế, `Host`/`:authority`, TLS SNI, số redirect, status upstream và quyết định egress. **Một test chỉ kiểm tra hàm validate URL chưa chứng minh an toàn** nếu HTTP client thực hoặc proxy vẫn có thể chọn đích khác.

Để kiểm thử tự động, một số tính chất (*properties*) hữu ích:

1. Mọi outbound connection đều phải có bằng chứng đã được chính sách cho phép **tại thời điểm kết nối**.
2. Từng redirect tạo một quyết định allow/deny mới.
3. Không request nào từ luồng fetch URL tùy ý mang secret hoặc credential ngoài tập được cấu hình cho đích đó.
4. URL sai cú pháp hoặc mơ hồ phải bị từ chối nhất quán ở tất cả đường gọi HTTP client.
5. Khi lỗi xảy ra, mọi connection, stream và byte buffer phải được giải phóng trong giới hạn tài nguyên.

## 14. Phân biệt SSRF với các lỗi có tên gần giống

| Vấn đề | Chủ thể gửi request gây rủi ro | Điểm mấu chốt |
| --- | --- | --- |
| **SSRF** | **Máy chủ** gửi request tới đích bị điều khiển hoặc không được phép | Ranh giới giữa input bên ngoài và quyền mạng của backend. |
| **CSRF** | Trình duyệt/người dùng đã đăng nhập gửi request ngoài ý muốn | Lạm dụng phiên và quyền của browser đối với một ứng dụng. |
| **Open redirect** | Ứng dụng trả Location dẫn trình duyệt/client sang URL khác | Rủi ro điều hướng không mong muốn; có thể kết hợp SSRF nếu backend tự theo redirect. |
| **HTTP request smuggling** | Các HTTP parser ở nhiều tầng không đồng ý ranh giới message | Framing HTTP không nhất quán, độc lập với việc chọn URL outbound. |
| **Command injection** | Input làm thay đổi câu lệnh hệ điều hành được thực thi | Parser shell/command, không phải bản chất HTTP fetch URL. |

Một hệ thống có thể mắc nhiều lỗi cùng lúc. Ví dụ, việc tự theo open redirect có thể khiến một chính sách SSRF chỉ kiểm tra URL đầu bị vượt qua. Tuy nhiên cần **chẩn đoán đúng ranh giới bị hỏng** để sửa nguyên nhân.

## 15. Bài tập tình huống

### Tình huống 1 — URL trông hợp lệ nhưng DNS trỏ vào mạng riêng

Một dịch vụ ảnh chỉ cho `https` và kiểm tra hostname có dạng tên miền công khai. Sau đó nó gọi HTTP client bằng nguyên hostname. DNS trả về địa chỉ trong subnet của ứng dụng.

**Câu hỏi:** Kiểm tra "URL bắt đầu bằng HTTPS" đã đủ chưa?

**Phân tích:** Chưa. HTTPS chỉ bảo đảm lớp giao thức và khả năng xác thực TLS khi triển khai đúng; nó không chứng minh IP đích là đích được phép. Cần đánh giá DNS/IP, kiểm soát địa chỉ kết nối và chính sách egress.

### Tình huống 2 — Kiểm tra URL đầu vào nhưng tự theo redirect

Backend chỉ cho phép host `media.example.test`. Server này trả `302 Found` tới host khác và HTTP client tự đi theo.

**Câu hỏi:** Phần kiểm tra nào thiếu?

**Phân tích:** Thiếu đánh giá lại từng đích redirect. Nếu không cần redirect, tắt tính năng; nếu cần, parse và kiểm tra toàn bộ URL mới, DNS/IP, port, kết nối và header trước từng hop.

### Tình huống 3 — Đã chặn IP nội bộ ở code nhưng vẫn có proxy

Ứng dụng kiểm tra DNS và IP trước khi gọi HTTP client. HTTP client gửi traffic qua outbound proxy, còn proxy tự phân giải và kết nối theo hostname được cấp.

**Câu hỏi:** Vì sao chính sách ứng dụng chưa đủ?

**Phân tích:** Proxy là nơi chọn IP kết nối thực. Cần thực thi danh sách đích ở proxy/egress và thống nhất chính sách với ứng dụng. Kết quả DNS ở ứng dụng không đảm bảo proxy sẽ dùng cùng IP.

### Tình huống 4 — Dùng GET có an toàn tuyệt đối?

Một dịch vụ preview chỉ gửi GET và không phản chiếu response body. Người phát triển kết luận không thể có SSRF.

**Câu hỏi:** Kết luận đúng không?

**Phân tích:** Không. GET vẫn là request phát ra từ máy chủ; dịch vụ nội bộ có thể phản hồi qua status/timing hoặc có chức năng tác động trạng thái. Không trả body chỉ làm giảm một kiểu lộ dữ liệu trực tiếp, chưa loại bỏ SSRF và các dạng blind SSRF.

### Tình huống 5 — URL ban đầu là trang HTML công khai

Một renderer chỉ kiểm tra URL trang đầu rồi tải mọi ảnh, font, stylesheet mà trang tham chiếu.

**Câu hỏi:** Cần kiểm soát những request nào?

**Phân tích:** Mọi request do renderer tạo ra, kể cả tài nguyên nhúng và redirect của chúng. Cần áp dụng chính sách trên hệ thống fetch/egress chung; một bước validate URL đầu không đủ.

## 16. Checklist thiết kế và vận hành

Khi review một chức năng gọi URL bên ngoài, kiểm tra lần lượt:

1. Có thể thay URL tự do bằng ID/đích cấu hình server hay không?
2. Nếu nhận URL, parser có xác định rõ scheme, host, port, userinfo và từ chối cú pháp mơ hồ không?
3. Host được so với allowlist bằng **thành phần hostname đã parse**, không theo chuỗi toàn URL?
4. Mọi DNS candidate và IP kết nối có được kiểm soát, gồm IPv4, IPv6 và các dải special-purpose?
5. Nếu DNS thay đổi, proxy hoặc connection pool tái sử dụng socket, chính sách có còn áp dụng tới đích **thực tế**?
6. Redirect có bị tắt hoặc tái kiểm tra tất cả hop và header liên quan không?
7. Credential, cookie, method, body, timeout, giới hạn byte và định dạng nội dung có được quản lý theo nghiệp vụ không?
8. Egress của workload có chặn các đích không được phép ngay cả khi code xử lý sai không?
9. Log có ghép được request inbound với từng request outbound và lý do allow/deny mà không rò rỉ secret không?
10. Bộ kiểm thử có bao gồm DNS thay đổi, URL lồng nhau, redirect, IPv6, proxy và các lỗi tài nguyên không?

## 17. Tổng kết và tài liệu chuẩn

SSRF xuất hiện khi **quyền gửi request của backend** bị dẫn hướng bởi **dữ liệu đích không đáng tin cậy**. Trong hành trình HTTP request-response, kiểm soát không dừng ở việc đọc một URL hợp lệ: phải theo dõi hostname đã parse, tất cả kết quả DNS, IP kết nối thực, port, redirect, method, header, response và quyền mạng. Cách thiết kế vững nhất là thu hẹp quyền chọn đích theo nghiệp vụ, thực thi policy tại nơi mở kết nối, giới hạn egress và kiểm thử toàn bộ luồng.

Tài liệu nên đọc tiếp:

- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): các hướng kiểm soát SSRF theo kiến trúc và chính sách đích.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): thành phần URI và cách tham chiếu URI tương đối.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, status code, redirect, header và ngữ nghĩa HTTP.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn và vận chuyển HTTP message qua các phiên bản.
- [IANA — IPv4 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml) và [IPv6 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml): căn cứ phân loại địa chỉ theo mục đích sử dụng; phải kết hợp chính sách riêng của mạng triển khai.
