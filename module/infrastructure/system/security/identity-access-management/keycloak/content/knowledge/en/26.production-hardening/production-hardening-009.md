# SSRF qua địa chỉ client hoặc nhà cung cấp bên ngoài

Keycloak không chỉ nhận request từ người dùng và ứng dụng. Nó còn chủ động gọi ra ngoài để lấy khóa công khai, trao đổi token với identity provider, gửi thông báo backchannel hoặc tải metadata theo chức năng đang dùng. Khi một địa chỉ đích chịu ảnh hưởng của bên không đáng tin, năng lực gọi mạng của Keycloak có thể bị sử dụng để truy cập nơi ngoài dự kiến.

Đó là bối cảnh của **SSRF — Server-Side Request Forgery**: bên tấn công khiến máy chủ thực hiện một request mà chính sách hệ thống không cho phép. Trong chương **Bảo vệ sản xuất**, bài này tập trung vào nguồn URL ở client và nhà cung cấp bên ngoài, các lớp bảo vệ trong Keycloak và giới hạn egress của hạ tầng. Nội dung áp dụng cho quản lý danh tính nói chung, không yêu cầu lập trình Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện trường cấu hình hoặc metadata có thể tạo request từ Keycloak.
- Phân biệt SSRF với redirect trình duyệt, CORS và kiểm tra chữ ký JWT.
- Xây dựng danh sách đích được phép theo chức năng, realm và môi trường.
- Áp dụng client policy phù hợp mà không suy ra nó bảo vệ toàn bộ identity provider.
- Giải thích rủi ro của redirect, DNS thay đổi và kiểm tra URL chỉ bằng chuỗi.
- Kiểm chứng kiểm soát đầu vào và kiểm soát mạng bằng endpoint thử nghiệm được quản trị.

Phạm vi URL được kiểm tra, executor và hành vi HTTP client có thể thay đổi theo phiên bản Keycloak. Khi triển khai, cần dùng bản vá phù hợp và tài liệu của đúng phiên bản; không mặc định bật một policy là đã xử lý mọi đường gọi mạng.

## 2. Mô hình đe dọa: ai quyết định đích mà Keycloak gọi?

Một chuỗi SSRF có thể được mô tả như sau:

```text
Bên không được phép chọn đích mạng tùy ý
    → ghi hoặc tác động vào URL / metadata
    → một thao tác hợp lệ kích hoạt chức năng
    → Keycloak thực hiện request từ mạng của máy chủ
    → đích ngoài phạm vi bị truy cập
```

Người ảnh hưởng URL không nhất thiết là người dùng ẩn danh. Có thể là tài khoản quản trị client bị chiếm, client tự đăng ký, người vận hành của một tenant, công cụ import cấu hình hoặc nhà cung cấp metadata bị xâm phạm.

Ngay cả một realm administrator có quyền quản lý realm cũng không mặc nhiên được quyền thăm dò mọi hệ thống mà máy chủ Keycloak kết nối được. Trong nền tảng nhiều tenant, quyền điều chỉnh một cấu hình danh tính cần được tách khỏi quyền sử dụng mạng hạ tầng tùy ý.

### Tác động có thể xảy ra

| Tác động | Giải thích |
|---|---|
| Thăm dò mạng | Suy ra đích/cổng có thể đến được qua thời gian, lỗi hoặc phản hồi |
| Gọi dịch vụ nội bộ | Tiếp cận endpoint vốn không công khai nhưng tin nguồn mạng nội bộ |
| Lộ dữ liệu | Có thể lấy dữ liệu nếu chức năng trả lại nội dung hoặc gửi thông tin đến đích do bên khác kiểm soát |
| Lộ credential tích hợp | Token endpoint hoặc dịch vụ cấu hình sai có thể nhận thông tin xác thực của tích hợp |
| Gây side effect | Request đến dịch vụ nội bộ có thể thay đổi trạng thái nếu dịch vụ đó không bảo vệ đúng |
| Tiêu hao tài nguyên | Đích chậm, response lớn hoặc nhiều lần lấy khóa tạo áp lực HTTP pool và tài nguyên |

**Blind SSRF** không trả nguyên nội dung response cho bên kích hoạt, nhưng vẫn có thể tạo request và lộ tín hiệu gián tiếp. Vì vậy một lỗi “không đọc được JWKS” không chứng minh Keycloak chưa kết nối đến đích đó.

## 3. Kiểm kê đúng những địa chỉ có thể tạo request

Không phải mọi trường URL đều được Keycloak tải bằng HTTP client. Phải xác định hướng của từng kết nối.

| Địa chỉ hoặc chức năng | Bên thực hiện kết nối thường gặp | Điểm cần rà soát |
|---|---|---|
| JWKS URI của client | Keycloak tải khóa để xác minh client assertion khi cấu hình tương ứng được dùng | Ai được đặt URL; khi nào tải lại; đích được phép |
| JWKS URL của identity provider | Keycloak tải khóa công khai của IdP | Metadata, endpoint, DNS và vòng đời cache |
| Token/UserInfo endpoint của IdP | Keycloak gọi theo luồng broker tương ứng | Đích nào nhận code, token hoặc credential tích hợp |
| Backchannel logout hoặc endpoint thông báo | Keycloak gọi dịch vụ nhận thông báo khi chức năng được kích hoạt | Quyền cấu hình đích, method và dữ liệu gửi |
| Metadata URL hoặc request URI được hỗ trợ | Có thể có tải phía server theo giao thức và phiên bản | Thời điểm tải, URL thứ cấp và redirect |
| SAML artifact resolution | Có request phía server khi dùng binding/chức năng tương ứng | Endpoint và chính sách egress riêng |
| Redirect URI của ứng dụng | Thông thường trình duyệt được điều hướng đến ứng dụng | Cần kiểm soát redirect; không tự đồng nghĩa có request phía Keycloak |
| Authorization endpoint của IdP | Thường trình duyệt được chuyển đến IdP trong bước đăng nhập | Phân biệt với token endpoint được server gọi |

Keycloak mô tả JWKS URI là một nguồn rủi ro SSRF ở các trường client gây request từ máy chủ. Tài liệu cũng nêu Keycloak tải public key của IdP khi bật **Use JWKS URL**. [Keycloak Server Administration — Mitigating SSRF and identity providers](https://www.keycloak.org/docs/latest/server_admin/).

Ngoài các đường HTTP, Keycloak còn có kết nối database, LDAP, SMTP hoặc tích hợp tùy chỉnh. Chúng cần kiểm soát đích phù hợp giao thức; không suy ra một bộ lọc URL client xử lý được toàn bộ các kết nối này.

## 4. Phân biệt những kiểm soát dễ bị nhầm

| Kiểm soát | Có ích cho điều gì? | Chưa chứng minh điều gì? |
|---|---|---|
| Redirect URI allowlist | Giới hạn nơi trình duyệt nhận kết quả của luồng | Không tự giới hạn JWKS URI hoặc token endpoint |
| CORS | Chính sách truy cập response của trình duyệt | Không ngăn máy chủ Keycloak mở kết nối ra ngoài |
| TLS certificate validation | Xác minh đích TLS và bảo vệ kênh | Không tự quyết định đích đó có được phép theo nghiệp vụ |
| JWT signature validation | Xác minh dữ liệu theo khóa tin cậy | Request lấy khóa đã có thể xảy ra trước khi chữ ký được kết luận |
| Inbound reverse proxy/WAF | Kiểm soát request đi vào Keycloak | Không tự chặn kết nối egress từ Keycloak |
| Client authentication | Xác định client trong luồng | Client đã xác thực vẫn không được chọn mọi đích mạng |
| Realm SSL requirement | Yêu cầu kết nối đến realm theo chế độ cấu hình | Không phải allowlist mọi đích mà realm gọi ra |

Vì vậy, HTTPS và xác thực đều cần thiết trong bối cảnh phù hợp nhưng không thay thế chính sách đích mạng. Một URL HTTPS hoàn toàn hợp lệ vẫn có thể thuộc hệ thống không được phép truy cập.

## 5. Xây dựng chính sách đích theo chức năng

Với từng đường gọi ra, cần ghi rõ tối thiểu:

```text
Nguồn cấu hình
    → người được sửa
    → chức năng kích hoạt
    → scheme, hostname, port, path được phép
    → địa chỉ mạng thực tế được phép
    → dữ liệu gửi đi
    → timeout và điều kiện tải lại
```

Ví dụ một chính sách có thể phân biệt:

| Chức năng | Đích minh họa | Quy tắc |
|---|---|---|
| Khóa client của đối tác A | `https://keys.partner-a.example.net/oidc/jwks.json` | Chỉ host, port và path đã duyệt |
| Broker đến IdP doanh nghiệp | Các endpoint do nhóm danh tính quản trị | Thay endpoint cần được xem xét theo cả bộ cấu hình |
| Backchannel logout ứng dụng nội bộ | Endpoint logout cụ thể của ứng dụng | Chỉ mạng/dịch vụ đã đăng ký |
| LDAP | Máy chủ LDAP của tổ chức | Cho phép host/port riêng, không dùng quy tắc HTTP thay thế |
| Database | Cụm database của Keycloak | Cho phép đúng đích và giao thức cần thiết |

Không chặn toàn bộ mạng private một cách máy móc nếu hệ thống cần database hoặc IdP nội bộ. Thay vào đó, tách các kết nối nội bộ hợp lệ thành ngoại lệ hẹp; đích private còn lại không được mặc định cho phép.

Với mô hình nhiều tenant, cần quyết định tenant có được tự chọn IdP/JWKS domain hay phải chọn từ catalog đã duyệt. Nếu cho phép domain động, phải có quy trình xác nhận quyền kiểm soát và chính sách mạng tương ứng.

## 6. Dùng client policies trong Keycloak đúng phạm vi

Keycloak có các executor để kiểm tra client URI. **Secure Client URIs** áp dụng các yêu cầu bảo mật cơ bản; **Secure Client URIs Pattern Executor** cho phép kiểm tra các trường URI theo danh sách pattern được phép. Tùy cấu hình, client creation/update bị từ chối nếu URI không khớp. [Keycloak Server Administration — Secure Client URIs Pattern Executor](https://www.keycloak.org/docs/latest/server_admin/#_ssrf).

Một ví dụ về quy trình thiết kế:

1. Kiểm kê field cần bảo vệ, chẳng hạn `jwksUri` hoặc `adminUrl` theo catalog của phiên bản.
2. Tạo client profile có executor phù hợp và cấu hình pattern.
3. Tạo client policy với điều kiện áp dụng đúng tập client.
4. Bật policy, kiểm tra cả tạo mới và cập nhật qua những đường quản trị được sử dụng.
5. Rà soát client đã tồn tại thay vì giả định policy đã tự sửa mọi URL cũ.

Đặt executor trong một profile nhưng không có policy thực sự áp dụng profile đó sẽ không cung cấp bảo vệ như dự định. Điều kiện quá hẹp cũng có thể bỏ qua một nhóm client hoặc một loại request.

### Pattern minh họa cho một JWKS endpoint cố định

```text
^https://keys\.partner-a\.example\.net(?::443)?/oidc/jwks\.json$
```

Pattern này chỉ minh họa một allowlist hẹp cho URI đã biết. Nó không cho phép query string, port khác, userinfo hay path khác. Cần kiểm thử cú pháp và cách escape trong đúng giao diện hoặc định dạng cấu hình đang dùng; không dùng nó như bộ phân tích URL tổng quát.

| Giá trị đầu vào | Kết quả mong đợi theo pattern minh họa |
|---|---|
| `https://keys.partner-a.example.net/oidc/jwks.json` | Cho phép |
| `https://keys.partner-a.example.net:443/oidc/jwks.json` | Cho phép |
| `http://keys.partner-a.example.net/oidc/jwks.json` | Từ chối |
| `https://keys.partner-a.example.net.untrusted.invalid/oidc/jwks.json` | Từ chối |
| `https://keys.partner-a.example.net/another-path` | Từ chối |

Không lấy “chuỗi có chứa domain được phép” làm phép kiểm tra host. Dấu chấm, neo đầu/cuối và cấu trúc URI có ý nghĩa; một hostname có hậu tố khác vẫn là một host khác.

### Giới hạn của pattern

Pattern kiểm tra giá trị cấu hình, không tự bảo đảm hostname sẽ phân giải đến địa chỉ mạng được phép ở mọi lần kết nối. Nó cũng không tự kiểm tra mọi URL thứ cấp trong metadata hoặc đích sau HTTP redirect.

Client policy áp dụng cho client URI theo phạm vi được hỗ trợ. Không mặc định cùng executor bao phủ cấu hình **Identity Providers**, SMTP, LDAP, extension hoặc mọi HTTP request của máy chủ.

## 7. Kiểm soát đăng ký client và quyền quản trị

Dynamic Client Registration là một đường đưa metadata client vào Keycloak ngoài thao tác trực tiếp trong Admin Console. Các kiểu token và registration policy quyết định ai được đăng ký và cập nhật client. Bảo vệ endpoint bằng token cần đi cùng kiểm tra nội dung client được đưa vào. [Keycloak — Client registration service](https://www.keycloak.org/securing-apps/client-registration).

Cần xác định:

- Có cần đăng ký ẩn danh hay không.
- Ai được cấp initial access token và giới hạn sử dụng tương ứng.
- Registration access token cho phép cập nhật những cấu hình nào.
- Registration policy và client policy nào áp dụng cho từng đường.
- Công cụ tự động nào có quyền tạo/sửa client hoặc identity provider.
- Thay đổi URL nào phải được xem xét trước khi kích hoạt.

Nếu phiên bản có **Trusted Hosts** registration policy, kiểm tra đầy đủ tùy chọn và phạm vi URI được kiểm tra, không chỉ tên domain của người gọi. Một cấu hình registration policy không nhất thiết có cùng điểm áp dụng với client policy trên Admin REST API.

Giới hạn quyền quản trị client và identity provider giúp giảm người có thể tạo nguồn request. Tuy nhiên, phân quyền không thay egress policy: tài khoản hợp lệ vẫn có thể bị chiếm, hoặc người được phép chỉnh một client có thể cố vượt quyền truy cập mạng.

## 8. Nhà cung cấp bên ngoài cần được kiểm tra như một tập endpoint

Với OIDC identity provider, không chỉ xem issuer hoặc authorization URL. Cần kiểm tra token endpoint, UserInfo endpoint, JWKS URL và các endpoint khác mà chức năng đang dùng gọi từ phía server.

Ví dụ một discovery document đến từ nguồn được duyệt nhưng có token endpoint trỏ đến một host ngoài phạm vi. Nếu chỉ kiểm tra URL tải discovery, hệ thống vẫn có thể gửi request tiếp theo đến đích khác.

Các câu hỏi quan trọng:

| Câu hỏi | Ý nghĩa |
|---|---|
| Ai có quyền công bố hoặc sửa metadata? | Xác định nguồn tin cậy và khả năng bị thay đổi |
| Endpoint nào được dùng ở phía server? | Xác định đường SSRF hoặc dữ liệu gửi ra |
| Hostname có thay đổi giữa các endpoint không? | Đánh giá từng host thay vì chỉ issuer |
| Credential được gửi đến endpoint nào? | Tránh gửi client secret hoặc token đến đích sai |
| Có URL tải lại định kỳ hoặc cache không? | Thay đổi có thể xảy ra sau lần cấu hình đầu |
| Có yêu cầu truy cập nội bộ không? | Cần ngoại lệ egress hẹp và được quản trị |

Không coi nhà cung cấp đã được xác thực bằng TLS là được phép chỉ định mọi đích trong mạng của Keycloak. Danh tính của nhà cung cấp và quyền chọn đích mạng là hai quyết định riêng.

Khi chuyển môi trường, kiểm tra lại các endpoint. Import một realm production vào môi trường thử có thể giữ URL nội bộ và secret, khiến bản thử nghiệm gọi sang hạ tầng thật ngoài dự kiến.

## 9. URL, DNS và redirect phải được đánh giá cùng nhau

### 9.1. Phân tích URL trước khi quyết định

Một yêu cầu bảo vệ URL cần xử lý scheme, hostname, port, userinfo và path đúng cấu trúc. Không kiểm tra chỉ bằng prefix hoặc substring. Các cách biểu diễn khác nhau có thể được proxy, thư viện URL, DNS resolver và HTTP client hiểu khác nhau.

Với tích hợp có endpoint cố định, chỉ cho phép HTTPS và host/port/path cần thiết thường dễ quản trị hơn cho phép một URL tùy ý. Cần có quy tắc rõ cho IP literal, IPv6, tên ngắn, loopback, link-local và địa chỉ mạng nội bộ.

### 9.2. DNS có thể đổi sau khi lưu cấu hình

Hostname đã được chấp nhận hôm nay có thể được phân giải khác ở lần lấy khóa sau. Cần xem xét cả bản ghi A, AAAA, CNAME và địa chỉ thực tế mà kết nối sử dụng.

Một lần kiểm tra DNS ở thời điểm lưu chưa bảo đảm lần kết nối sau vẫn cùng đích. Kiểm tra rồi phân giải lại còn có thể tạo khoảng cách giữa thời điểm kiểm tra và thời điểm sử dụng. Các lớp thực thi ở HTTP client hoặc egress gateway cần giải quyết điều này; không kỳ vọng regex trên cấu hình tự xử lý.

### 9.3. Redirect có thể đổi đích

Nếu cho HTTP client theo redirect, URL ban đầu nằm trong allowlist chưa đủ. Mỗi hop có thể đổi host, port, scheme hoặc địa chỉ mạng. Khi không cần redirect, giữ hành vi không theo redirect; nếu bắt buộc cần, phải có cơ chế kiểm tra lại từng đích và giới hạn số hop.

OWASP khuyến nghị kết hợp validation tại ứng dụng với kiểm soát mạng, đồng thời chú ý redirect và DNS khi phòng SSRF. [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

Trong tài liệu HTTP client hiện hành, Keycloak khuyến nghị không bật theo redirect vì rủi ro SSRF; tùy chọn tương thích liên quan có thể bị loại bỏ trong phiên bản sau. Cần kiểm tra hành vi của đúng HTTP client và extension đang dùng. [Keycloak — Outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp).

Không vô hiệu hóa xác minh certificate để giải quyết lỗi endpoint sau khi thêm hạn chế URL. Việc đó làm suy yếu một lớp bảo vệ khác mà không chứng minh đích truy cập đã đúng.

## 10. Giới hạn egress để giảm tác động khi một lớp lọc bị vượt qua

Một mô hình có thể là:

```text
Keycloak
    ├─ database / LDAP / SMTP đã duyệt qua rule riêng
    └─ HTTP(S) qua egress gateway có chính sách
            ├─ IdP và JWKS đã duyệt
            └─ chặn đích ngoài phạm vi
```

Các yêu cầu thiết kế nên gồm:

- Default deny cho đích không thuộc nhu cầu đã kiểm kê.
- Chặn truy cập ngoài chủ đích đến loopback, link-local, cloud metadata và dịch vụ quản trị.
- Ngoại lệ hẹp cho dịch vụ private hợp lệ.
- Kiểm soát cả IPv4 và IPv6 theo môi trường thực tế.
- Giới hạn DNS resolver và ghi nhận đích phân giải cần thiết.
- Ngăn đi trực tiếp để bỏ qua egress proxy nếu proxy là điểm thực thi chính sách.

NetworkPolicy hoặc firewall tầng mạng thường không kiểm tra được path HTTPS. Nếu chỉ cho phép toàn bộ Internet cổng `443`, lớp đó chưa hạn chế được mọi SSRF đến host ngoài phạm vi. Nếu chỉ dùng proxy HTTP CONNECT, khả năng kiểm tra path bên trong TLS cũng khác một proxy có giải mã TLS được quản trị.

### Proxy mapping không tự là một allowlist

Keycloak có cấu hình HTTP proxy cho kết nối đi ra. Cần kiểm tra thứ tự mapping, fallback và `NO_PROXY`: một host không khớp hoặc bị bỏ qua proxy có thể vẫn đi trực tiếp tùy cấu hình. Vì vậy “đã cấu hình proxy” chưa chứng minh tất cả HTTP request đều bị kiểm soát. [Keycloak — Proxy mappings for outgoing requests](https://www.keycloak.org/server/outgoinghttp#_proxy_mappings_for_outgoing_http_requests).

Một HTTP client tùy chỉnh trong extension cũng có thể có hành vi riêng. Khi kiểm kê kiểm soát, ghi rõ cơ chế nào thực sự đi qua client và gateway được quản trị.

### DNS và domain được phép vẫn cần quản trị vòng đời

Nếu domain trong allowlist thuộc đối tác đã ngừng hợp tác, hết hạn hoặc có subdomain không còn được quản lý, quyền truy cập có thể bị sử dụng sai. Gắn mỗi ngoại lệ với chủ sở hữu, mục đích, thời điểm xem xét và quy trình thu hồi.

Không mở rộng allowlist vĩnh viễn chỉ để xử lý một lỗi kết nối tạm thời. Phân biệt lỗi DNS, TLS, routing và policy để sửa đúng nguyên nhân.

## 11. Timeout và giới hạn tài nguyên giúp bảo vệ khả năng phục vụ

Ngay cả đích đã được phép cũng có thể chậm hoặc trả dữ liệu bất thường. Cần đặt giới hạn cho kết nối, chờ HTTP pool, đọc response, kích thước response và retry theo khả năng của từng đường xử lý.

Ví dụ các tùy chọn HTTP client được tài liệu hóa trong Keycloak:

```bash
bin/kc.sh start \
  --spi-connections-http-client--default--establish-connection-timeout-millis=3000 \
  --spi-connections-http-client--default--connection-request-timeout-millis=1000 \
  --spi-connections-http-client--default--socket-timeout-millis=5000
```

Đây là mảnh cấu hình minh họa, không phải giá trị mặc định hay bộ cấu hình chống SSRF đầy đủ. Socket timeout có ý nghĩa về khoảng không hoạt động của kết nối, không nhất thiết là giới hạn tổng thời gian của toàn bộ thao tác. Cần hiểu ngữ nghĩa từng timeout trước khi dùng để thiết kế ngân sách thời gian. [Keycloak — Outgoing HTTP client configuration](https://www.keycloak.org/server/outgoinghttp).

Timeout không quyết định URL được phép. Nó chỉ giới hạn một phần chi phí sau khi request đã được tạo. Cũng không retry không giới hạn khi một đích bị policy chặn; điều đó có thể biến một lỗi cấu hình thành tải lặp lại.

Với JWKS, kiểm tra hành vi cache và giới hạn tải lại khi gặp key ID chưa biết. Một cấu hình URL hợp lệ vẫn có thể gây quá nhiều request nếu mọi token lỗi đều dẫn đến tải lại khóa mà không có giới hạn.

## 12. Kiểm chứng bằng endpoint thử nghiệm được kiểm soát

Mục tiêu kiểm thử là chứng minh đường đi và lớp chặn, không thăm dò mạng thật. Dùng realm, client, credential và listener dành riêng cho lab. Không gửi request thử đến cloud metadata hoặc dịch vụ quản trị production.

Chuẩn bị:

- Một endpoint được phép, có log request và phản hồi thử phù hợp.
- Một endpoint ngoài allowlist do cùng đội kiểm thử quản lý.
- Một endpoint có thể trả redirect đến endpoint thử thứ hai.
- Log/audit tại Keycloak, DNS và egress gateway theo phạm vi cho phép.
- Khả năng reset cấu hình để tránh để lại URL thử sau bài kiểm tra.

### Ma trận kiểm thử

| Tình huống | Kết quả cần quan sát |
|---|---|
| URI hợp lệ cho client được policy áp dụng | Tạo/cập nhật hợp lệ; request cần thiết đến đúng endpoint |
| URI sai scheme, host, port hoặc path | Bị từ chối tại điểm kiểm tra tương ứng |
| Cùng URI xấu qua Admin API và registration | Không có đường ghi cấu hình ngoài phạm vi policy |
| Client đã có URL trước khi bật policy | Được kiểm kê và xử lý; không mặc định đã được chuyển đổi |
| Endpoint hợp lệ trả redirect ngoài phạm vi | Không theo redirect hoặc đích tiếp theo bị chặn theo thiết kế |
| DNS của domain lab đổi sang mạng thử bị cấm | Kết nối bị ngăn ở lớp thực thi được chỉ định |
| Provider metadata chứa endpoint thứ cấp ngoài phạm vi | Không được kích hoạt hoặc request bị chặn |
| Endpoint chậm | Timeout hữu hạn, không làm cạn HTTP pool hoặc retry kéo dài |
| Workload/instance khác | Cùng chính sách được áp dụng trên mọi node |

Một URL bị từ chối lúc lưu là bằng chứng về validation tại điểm đó. Một request bị firewall chặn là bằng chứng về kiểm soát mạng. Hai loại bằng chứng không thay thế cho nhau.

Nếu Keycloak trả lỗi parse JWKS nhưng log listener ghi nhận đã nhận request, đường gọi mạng vẫn xảy ra. Cần dựa vào log kết nối và lớp thực thi để đánh giá SSRF, không chỉ nội dung lỗi mà người gọi thấy.

## 13. Quan sát, audit và ứng phó

Các thay đổi cần chú ý gồm sửa JWKS URI, admin/backchannel URL, discovery metadata, token/UserInfo endpoint, client policy, registration policy hoặc egress exception.

Nên ghi nhận ai thay đổi, client/realm nào, loại field, thời điểm và lý do. Không ghi client secret, access token, authorization code hoặc toàn bộ URL nếu query string chứa dữ liệu nhạy cảm. Với URL có credential nhúng, cần xử lý như dữ liệu nhạy cảm và loại bỏ kiểu cấu hình đó theo chính sách.

Tín hiệu giám sát hữu ích:

| Tín hiệu | Câu hỏi điều tra |
|---|---|
| Nhiều lần URI bị từ chối | Cấu hình sai, công cụ cũ hay hành vi thử vượt policy? |
| Egress đến host chưa đăng ký | Có đường HTTP chưa nằm trong kiểm kê không? |
| DNS trả địa chỉ ngoài phạm vi | Domain thay đổi hay thiếu kiểm soát ở thời điểm kết nối? |
| Tăng timeout/pool wait | Đích chậm, cache miss tăng hay lưu lượng bất thường? |
| Thay đổi endpoint ngay trước hoạt động lỗi | Có cấu hình bị sửa hoặc metadata bị thay không? |

Khi nghi có SSRF, hạn chế nguồn cấu hình hoặc chức năng bị ảnh hưởng, chặn đích ngoài phạm vi và bảo quản bằng chứng. Xác định method, dữ liệu đã gửi, đích đã nhận và credential có thể bị lộ. Nếu request đã gửi client secret hoặc token đến đích không được phép, cần xử lý credential liên quan theo quy trình ứng phó, không chỉ đổi lại URL.

Đánh giá cả các instance và environment dùng chung cấu hình. Một lần sửa URI trong realm chưa bảo đảm cache, metadata đã tải hoặc tác vụ đang chạy ở mọi node đã được cập nhật ngay.

## 14. Những kết luận cần tránh

| Kết luận vội | Điều còn phải kiểm chứng |
|---|---|
| “Chỉ admin mới sửa được nên không có SSRF” | Phạm vi quyền admin/tenant và tác động khi tài khoản bị chiếm |
| “Đã bắt buộc HTTPS” | Đích HTTPS có thuộc phạm vi nghiệp vụ và mạng được phép không |
| “Đã bật client policy” | Field, điều kiện, đường ghi cấu hình và client hiện có có được bao phủ không |
| “URL trong allowlist nên DNS an toàn” | Địa chỉ thực tế ở thời điểm kết nối và hành vi thay đổi DNS |
| “Có WAF phía trước” | Egress của Keycloak có được giới hạn riêng không |
| “Response không trả về nên không có tác động” | Blind SSRF, side effect và dữ liệu đã gửi |
| “Proxy đã cấu hình” | Request có thể bypass qua mapping, NO_PROXY hoặc HTTP client khác không |

## 15. Tiêu chí chấp nhận thiết kế

Một thiết kế kiểm soát SSRF nên có bằng chứng rằng:

- Đã kiểm kê các địa chỉ client, IdP và chức năng gây request phía server.
- Người được sửa URL có phạm vi quyền rõ và thay đổi được audit.
- Validation kiểm tra đúng field ở đúng đường tạo/cập nhật.
- URL ban đầu, metadata thứ cấp, redirect và DNS có chính sách cụ thể.
- Egress chỉ đến các đích và giao thức cần thiết, với ngoại lệ nội bộ hẹp.
- HTTP client vẫn xác minh TLS và có giới hạn tài nguyên phù hợp.
- Kiểm thử gồm cả đường hợp lệ, đường bị từ chối và những cách đi vòng đã nhận diện.
- Chính sách được duy trì khi thêm đối tác, đổi DNS, nâng cấp Keycloak hoặc bật extension.

Phòng SSRF trong Keycloak cần kết hợp quyền cấu hình, kiểm tra URI và kiểm soát kết nối thực tế. Khi mỗi chức năng chỉ được gọi đến những đích đã có mục đích rõ ràng, một URL do client hoặc nhà cung cấp bên ngoài tác động sẽ khó biến thành quyền truy cập tùy ý vào mạng của nền tảng danh tính.
