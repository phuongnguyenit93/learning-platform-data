# Tên miền, địa chỉ IP và vai trò của DNS

Khi một HTTP client gọi **https://api.example.com/v1/books/42**, URL chứa tên **api.example.com** chứ thường không chứa địa chỉ IP của máy chủ. Vậy client biết phải kết nối tới đâu? **DNS (Domain Name System)** thường đóng vai trò tìm thông tin địa chỉ mạng từ tên mà con người và ứng dụng sử dụng. Tuy nhiên, DNS chỉ là một phần của hành trình: client còn phải chọn cổng, thiết lập kết nối, thực hiện TLS nếu dùng HTTPS và gửi HTTP request đến đúng dịch vụ.

Bài học thuộc chương **Địa chỉ và URL** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, tập trung vào cách tên miền, IP và DNS phối hợp để tạo nên hành trình HTTP request-response. Hiểu các lớp này giúp phân biệt lỗi phân giải tên với lỗi kết nối, TLS, định tuyến HTTP, cache, redirect và content negotiation.

Sau bài học, bạn có thể:

- Phân biệt **domain name**, **hostname**, **địa chỉ IPv4/IPv6**, **port** và **URL**.
- Giải thích vai trò của các bản ghi DNS thường gặp như **A**, **AAAA**, **CNAME**, **NS** và **TXT**.
- Mô tả quy trình phân giải DNS, caching và ý nghĩa của **TTL**.
- Phân tích chính xác DNS liên quan gì đến **HTTP Host**, **HTTPS/TLS**, origin và virtual hosting.
- Nhận biết trường hợp lỗi DNS, lỗi kết nối và lỗi HTTP response.
- Dùng các lệnh tra cứu và Java để kiểm chứng giả thuyết khi debug API.

## 1. Bắt đầu từ một URL: tên miền, IP và cổng là ba khái niệm khác nhau

Xét URL:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi#overview
  |           |           |        |             |       |
scheme      host         port     path          query   fragment
~~~

Trong URL này:

| Thành phần | Giá trị | Vai trò |
|---|---|---|
| Scheme | **https** | Chọn cơ chế HTTP qua kết nối bảo mật |
| Host | **api.example.com** | Định danh máy chủ/dịch vụ cần liên hệ |
| Port | **8443** | Chỉ định cổng truy cập |
| Path | **/v1/books/42** | Mục tiêu yêu cầu ở không gian địa chỉ của server |
| Query | **lang=vi** | Thông tin bổ sung cho mục tiêu HTTP |
| Fragment | **overview** | Được client xử lý; không gửi trong HTTP request target |

**Host trong URL không đồng nghĩa với IP.** Host có thể là tên miền cần được phân giải thành IP, hoặc là địa chỉ IP được ghi trực tiếp. **Port không phải một phần của tên miền**: **api.example.com:8443** là authority gồm host và port, không phải một tên DNS duy nhất.

Ví dụ khi URL sử dụng địa chỉ IP trực tiếp:

~~~text
http://192.0.2.20:8080/health
https://[2001:db8::20]:8443/health
~~~

Đây là các địa chỉ dành cho minh họa, không phải endpoint thực tế. Địa chỉ IPv6 trong URL phải đặt trong dấu **[ ]** để phân biệt dấu hai chấm bên trong IPv6 với dấu hai chấm phân cách port.

**Ghi nhớ:** DNS có thể giúp tìm IP của host dạng tên, nhưng DNS không tự quyết định URL có dùng HTTP hay HTTPS, method là GET hay POST, hay HTTP response có status code nào.

## 2. Tên miền (domain name) và hostname

Tên miền là tên trong không gian phân cấp do DNS quản lý. Một tên điển hình:

~~~text
api.example.com
|     |    |
api example com
~~~

Các thành phần phân cấp ngăn nhau bằng dấu chấm:

- **com** là top-level domain (TLD) trong ví dụ.
- **example.com** là tên miền thuộc nhánh **com**; **example.com** được dành cho tài liệu minh họa.
- **api.example.com** là một tên bên dưới **example.com**, thường được gọi là subdomain.

Độ sâu có thể lớn hơn, ví dụ **internal.api.example.com**. Các nhãn tên miền được phân tách bởi dấu chấm, còn chức năng thực tế của từng tên do quản trị DNS và hệ thống triển khai quyết định.

### Domain name và hostname có hoàn toàn giống nhau không?

Trong trao đổi về HTTP, **hostname** thường là tên mà client sử dụng để liên hệ endpoint, chẳng hạn **api.example.com**. **Domain name** là khái niệm DNS rộng hơn; không phải mọi tên DNS đều trực tiếp đại diện cho một host chạy HTTP. Một tên có thể chỉ được dùng để phân quyền DNS, lưu TXT record hoặc cung cấp thông tin dịch vụ.

Trong thực tế:

~~~text
www.example.com       -> có thể là hostname cho website
api.example.com       -> có thể là hostname cho API
example.com           -> cũng có thể dùng trực tiếp làm host của URL
_acme-challenge...    -> có thể là tên phục vụ TXT record
~~~

Tên DNS về cơ bản không phân biệt chữ hoa/chữ thường khi so khớp tên. Ví dụ **API.EXAMPLE.COM** và **api.example.com** được phân giải như cùng tên DNS, dù ứng dụng thường chuẩn hóa chữ thường cho dễ quản lý.

### FQDN và dấu chấm cuối

**Fully Qualified Domain Name (FQDN)** là tên miền được xác định đầy đủ tới gốc không gian DNS. Trong biểu diễn DNS, có thể viết:

~~~text
api.example.com.
~~~

Dấu chấm cuối biểu thị root của không gian tên DNS. Khi nhập URL trên trình duyệt, người dùng thường viết **api.example.com** không có dấu chấm cuối. Không nên tự thêm hoặc bỏ dấu chấm trong URL lúc kiểm tra cookie, chứng chỉ hay chính sách bảo mật nếu chưa hiểu cách phần mềm xử lý.

### Tên miền quốc tế hóa

Tên hiển thị cho người dùng có thể chứa ký tự Unicode. Khi xử lý tên miền quốc tế hóa (IDN), các ứng dụng và hệ thống DNS dùng các quy tắc như **IDNA** để tạo dạng ASCII thích hợp. Việc này khác với percent-encoding dữ liệu trong path hoặc query. Cắt chuỗi URL tùy ý để suy ra host rất dễ sai ở tên Unicode, địa chỉ IPv6 hoặc URL có userinfo.

## 3. Địa chỉ IP: nơi dữ liệu được chuyển đến trên mạng

**IP (Internet Protocol)** định nghĩa cách đánh địa chỉ và vận chuyển gói tin qua mạng. DNS thường trả các địa chỉ IP mà client có thể dùng để bắt đầu giao tiếp với endpoint.

Hai họ địa chỉ phổ biến:

| Họ IP | Định dạng | Ví dụ dành cho tài liệu | Bản ghi DNS ánh xạ đến IP |
|---|---|---|---|
| **IPv4** | 32 bit; thường hiển thị bốn số thập phân | **192.0.2.20** | **A** |
| **IPv6** | 128 bit; thường viết các nhóm số hexadecimal | **2001:db8::20** | **AAAA** |

Dải **192.0.2.0/24** và **2001:db8::/32** được dành cho tài liệu, không dùng để chỉ một dịch vụ công khai có thật.

Địa chỉ IP trả lời “có thể gửi gói tin đến địa chỉ mạng nào?”, còn **port** trả lời “sử dụng điểm dịch vụ nào trên host đó?”. Kết nối TCP thường được phân biệt theo bộ thông tin gồm địa chỉ nguồn/đích và cổng nguồn/đích; HTTP/3 sử dụng QUIC trên UDP, có cơ chế kết nối riêng.

### Một tên không bắt buộc chỉ có một IP

Ví dụ DNS hoàn toàn có thể cung cấp:

~~~text
api.example.com.    A       192.0.2.20
api.example.com.    A       192.0.2.21
api.example.com.    AAAA    2001:db8::20
~~~

Từ một tên, client có thể nhận nhiều địa chỉ khả dụng và chọn địa chỉ để thử kết nối theo chính sách của resolver, thư viện mạng và hệ điều hành. **Không có quy tắc rằng bản ghi A đầu tiên luôn là server mà mọi client sẽ dùng**. Một số client có thể thử IPv6 và IPv4 theo chiến lược giảm độ trễ kết nối, chẳng hạn các biến thể của Happy Eyeballs.

### Nhiều tên cũng có thể cùng trỏ đến một IP

~~~text
api.example.com.      A    192.0.2.20
docs.example.com.     A    192.0.2.20
~~~

Hai hostname có thể cùng dùng một IP nhưng vẫn là hai dịch vụ hoặc hai **origin** khác nhau. Reverse proxy hoặc web server có thể dựa trên **Host** (HTTP/1.1) hay **:authority** (HTTP/2/3) để chọn ứng dụng phù hợp. Với HTTPS, tên host cũng có thể được dùng trong TLS SNI và khi kiểm tra chứng chỉ.

**Hệ quả:** Biết IP thôi chưa chắc đủ để gửi HTTP request tới đúng website hoặc xác minh đúng danh tính TLS.

## 4. DNS thực sự làm gì?

**DNS (Domain Name System)** là hệ thống cơ sở dữ liệu phân tán, phân cấp, cho phép truy vấn các **bản ghi tài nguyên (resource records)** gắn với tên DNS.

Nói “DNS đổi tên miền thành IP” là cách nhớ hữu ích, nhưng chưa đầy đủ: DNS còn có thể trả thông tin về máy chủ email, alias, quyền quản lý zone, tham số kết nối dịch vụ và nhiều loại bản ghi khác.

### Các loại bản ghi phổ biến

| Bản ghi | Chức năng chính | Liên hệ với HTTP |
|---|---|---|
| **A** | Tên DNS → địa chỉ IPv4 | Client có thể tìm IPv4 để kết nối |
| **AAAA** | Tên DNS → địa chỉ IPv6 | Client có thể tìm IPv6 để kết nối |
| **CNAME** | Một tên là alias của tên DNS khác | Resolver có thể phải tiếp tục tìm địa chỉ của tên đích |
| **NS** | Chỉ ra nameserver có thẩm quyền với một zone hoặc nhánh được ủy quyền | Hỗ trợ quá trình tìm nguồn trả lời có thẩm quyền |
| **SOA** | Thông tin quản lý và tham số của zone | Liên quan vận hành DNS và một số cơ chế negative caching |
| **TXT** | Lưu thông tin văn bản theo quy ước ứng dụng | Thường dùng xác thực tên miền, chính sách và metadata |
| **MX** | Xác định máy chủ tiếp nhận thư của domain | Phục vụ email, không dùng thay A/AAAA cho HTTP |

Ví dụ cấu hình giả lập:

~~~dns
api.example.com.          300 IN A     192.0.2.20
api.example.com.          300 IN AAAA  2001:db8::20
www.example.com.          600 IN CNAME edge.example.net.
~~~

Các con số **300** và **600** minh họa TTL tính bằng giây trong dữ liệu DNS. **IN** là lớp bản ghi Internet. Ví dụ chỉ minh họa cú pháp; không khẳng định các bản ghi trên tồn tại thật.

**CNAME không phải địa chỉ IP.** Nếu **www.example.com** trỏ CNAME tới **edge.example.net**, resolver phải xác định địa chỉ phù hợp của tên đích để kết nối (có thể qua kết quả trong cache hoặc tra cứu tiếp). CNAME cũng không có nghĩa trình duyệt sẽ đổi URL trên thanh địa chỉ thành tên đích; DNS alias không phải HTTP redirect.

Một số triển khai hiện đại dùng bản ghi **HTTPS/SVCB** để mô tả thêm các tham số dịch vụ như điểm kết nối thay thế hoặc khả năng hỗ trợ giao thức. Đây là cơ chế DNS bổ sung, không thay thế mọi quy tắc URL, TLS hay HTTP redirect.

## 5. Từ hostname đến IP: quá trình phân giải DNS

Giả sử client cần truy cập:

~~~text
https://api.example.com/v1/books
~~~

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng HTTP
    participant R as Resolver cục bộ
    participant D as Recursive DNS resolver
    participant N as Hệ thống DNS có thẩm quyền
    A->>R: Cần địa chỉ cho api.example.com
    R->>D: Hỏi A/AAAA nếu chưa có kết quả phù hợp
    D->>N: Truy vấn theo hệ phân cấp khi cần
    N-->>D: Bản ghi DNS hoặc chỉ dẫn phù hợp
    D-->>R: Kết quả và TTL
    R-->>A: Các địa chỉ IP khả dụng
    A->>A: Chọn địa chỉ và kết nối đến cổng của URL
~~~

Đây là sơ đồ khái niệm. Trong thực tế, trình duyệt, hệ điều hành, ứng dụng, DNS resolver, proxy hoặc mạng có thể có cache và cơ chế tra cứu khác nhau; không phải lần truy cập nào cũng phải liên hệ toàn bộ hệ thống DNS.

### Bước 1 — Ứng dụng biết hostname cần phân giải

HTTP client tách **api.example.com** từ URL. Client cần địa chỉ mạng để kết nối, trừ khi đã có kết nối tái sử dụng, đang dùng proxy xử lý phân giải thay, hoặc có cơ chế định tuyến thích hợp khác.

### Bước 2 — Bộ phân giải cục bộ kiểm tra thông tin có sẵn

Hệ điều hành hoặc runtime có thể dùng cache, cấu hình resolver, hoặc ánh xạ tĩnh như file **hosts**. Ví dụ một môi trường phát triển có thể cấu hình một tên nội bộ trỏ đến **127.0.0.1** mà không cần gửi truy vấn Internet.

Vì thế, câu “DNS public trả IP X” không đảm bảo máy người dùng nhất định sẽ dùng IP X nếu máy có hosts override, cache hoặc resolver riêng.

### Bước 3 — Resolver đệ quy tìm câu trả lời

Khi chưa có kết quả phù hợp trong cache, recursive resolver có thể hỏi theo chuỗi phân cấp: root nameservers, nameservers của TLD (như **com**), và authoritative nameservers của zone quản lý tên đích.

Một cách hình dung:

~~~text
Resolver -> root DNS -> DNS của .com -> authoritative DNS cho example.com
                                              |
                                              +-> Trả A/AAAA/CNAME...
~~~

Root nameserver không chứa sẵn danh sách mọi IP của mọi website; hệ thống hoạt động theo cơ chế **ủy quyền và phân cấp**. Resolver có thể bỏ qua một hoặc nhiều bước nếu đã có dữ liệu trong cache.

### Bước 4 — Ứng dụng nhận kết quả và chọn kết nối

Sau khi có các địa chỉ IP khả dụng, client có thể thử kết nối đến **IP + effective port**. Với URL **https://api.example.com** không chỉ rõ port, effective port thường là **443**. Nếu URL ghi **:8443**, client dùng cổng 8443 thay vì 443.

**DNS thường không biết và không cần biết path /v1/books**, query, fragment hoặc HTTP method của ứng dụng. Các chi tiết đó thuộc URL/request và được xử lý trong các lớp khác.

## 6. TTL, cache và vì sao đổi DNS không có hiệu lực đồng thời

Mỗi bản ghi DNS có thể mang **TTL (Time To Live)**, thể hiện thời gian mà câu trả lời có thể được giữ trong cache theo quy tắc DNS.

Ví dụ:

~~~dns
api.example.com.  300 IN A 192.0.2.20
~~~

TTL **300 giây** nghĩa là cache tuân thủ TTL có thể giữ bản ghi trong tối đa khoảng năm phút kể từ khi nhận kết quả với TTL tương ứng. Không có nghĩa mọi client đồng loạt cập nhật sau đúng năm phút:

- Các cache nhận bản ghi ở **những thời điểm khác nhau**.
- Ứng dụng hoặc runtime có thể có **chính sách cache riêng**, có khi khác TTL của bản ghi.
- Kết nối HTTP đã được thiết lập có thể tiếp tục được **tái sử dụng** mà không cần phân giải lại tên.
- Một resolver có thể trả kết quả khác do vị trí địa lý, chính sách vận hành hoặc phân phối tải.
- Câu trả lời **không tồn tại** cũng có thể được cache theo cơ chế **negative caching**.

Ví dụ cập nhật:

~~~text
Trước: api.example.com -> 192.0.2.20
Sau:   api.example.com -> 192.0.2.21
~~~

Trong khoảng chuyển đổi, một số client có thể gọi IP cũ trong khi client khác đã gọi IP mới. Vì vậy, khi thay đổi hạ tầng, nên xây dựng phương án **chuyển tiếp dịch vụ và duy trì tương thích** trong giai đoạn cập nhật, thay vì giả định mọi request ngay lập tức tới địa chỉ mới.

### DNS cache không phải HTTP cache

| Tiêu chí | DNS cache | HTTP cache |
|---|---|---|
| Cache cái gì? | Kết quả phân giải tên và thông tin DNS | HTTP response hoặc representation theo chính sách cache |
| Đơn vị quan trọng | Tên DNS, loại bản ghi, TTL, resolver | Method, target URI, headers liên quan, cache directives |
| Tác động | Chọn địa chỉ để kết nối | Có cần gửi request mới hoặc dùng lại response không |
| Cơ chế thường thấy | DNS TTL, negative caching | Cache-Control, Expires, ETag, Last-Modified, Vary |

Một HTTP response được cache hợp lệ có thể được sử dụng mà không cần kết nối mới; khi đó DNS lookup cũng có thể không diễn ra. Ngược lại, có DNS cache hợp lệ không đồng nghĩa response HTTP được cache.

## 7. DNS, TLS và HTTP Host làm việc cùng nhau thế nào?

Đây là điểm dễ nhầm nhất khi học hành trình request-response: **IP dùng cho kết nối** không thay thế **hostname dùng để xác thực và định tuyến ứng dụng**.

Giả sử:

~~~text
URL:      https://api.example.com/v1/books
DNS:      api.example.com -> 192.0.2.20
Port:     443 (mặc định HTTPS)
~~~

Client có thể thực hiện:

1. Phân giải **api.example.com** lấy địa chỉ **192.0.2.20**.
2. Tạo kết nối tới **192.0.2.20:443** (đối với HTTP/1.1/2 thường là TCP; HTTP/3 dùng QUIC/UDP).
3. Với HTTPS, thực hiện bảo mật TLS; thông thường client dùng tên **api.example.com** để xác minh danh tính server theo chứng chỉ, và có thể truyền tên này qua **SNI**.
4. Gửi HTTP request với authority phù hợp là **api.example.com**.
5. Server hoặc reverse proxy chọn virtual host/route và trả HTTP response.

Ví dụ HTTP/1.1:

~~~http
GET /v1/books HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Với HTTP/2, các pseudo-header tương ứng có thể là:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/books
accept: application/json
~~~

**DNS lookup không gửi HTTP method, path hay header Host đến DNS server**. Host/authority được sử dụng trong trao đổi HTTP, còn DNS chỉ là một nguồn thông tin để thiết lập điểm kết nối mạng.

### SNI và Host có cùng vai trò không?

Không. Trong mô hình HTTPS thông thường:

- **SNI (Server Name Indication)** giúp server biết tên host mong muốn trong quá trình **TLS handshake**, để chọn cấu hình và chứng chỉ thích hợp.
- **Host** (HTTP/1.1) hoặc **:authority** (HTTP/2/3) xác định authority của **HTTP request target**, giúp định tuyến đến ứng dụng/tài nguyên phù hợp.
- **Xác minh chứng chỉ** là việc client kiểm tra server có đáng tin và chứng chỉ khớp với tên endpoint hay không. SNI không tự chứng minh danh tính.

Các lớp này phối hợp nhưng không đồng nhất. Chỉ thay header **Host** không làm client tự đổi địa chỉ TCP đích hoặc chứng chỉ TLS đã được thỏa thuận. Với HTTP/2 hoặc HTTP/3, còn có các cơ chế tái sử dụng kết nối cho nhiều origin trong điều kiện phù hợp; không thể suy rằng cứ mỗi request tới một hostname là chắc chắn một kết nối mạng mới.

### Truy cập bằng IP trực tiếp có luôn tương đương tên miền?

Không nhất thiết:

~~~text
https://api.example.com/v1/books
https://192.0.2.20/v1/books
~~~

Ngay cả khi hostname đang phân giải ra **192.0.2.20**, hai URL có host khác nhau. Server có thể định tuyến khác; chứng chỉ có thể hợp lệ với **api.example.com** nhưng không chứa IP đó trong subject alternative name; origin cũng khác.

Khi kiểm thử kết nối qua IP, cần giữ đúng hostname trong bối cảnh SNI, chứng chỉ và Host nếu muốn đo hành vi của virtual host. Các công cụ HTTP có khả năng hỗ trợ việc này; không nên kết luận hostname “bị lỗi” chỉ vì gọi thẳng IP cho kết quả khác.

## 8. DNS không định nghĩa origin và cũng không phải redirect

Trong mô hình bảo mật web, **origin** được xác định bởi:

~~~text
(scheme, hostname, effective port)
~~~

Ví dụ:

| URL | Origin |
|---|---|
| https://api.example.com/books | (https, api.example.com, 443) |
| https://api.example.com:443/orders | (https, api.example.com, 443) |
| http://api.example.com/books | (http, api.example.com, 80) |
| https://api.example.com:8443/books | (https, api.example.com, 8443) |
| https://docs.example.com/books | (https, docs.example.com, 443) |

Hai hostname khác nhau vẫn khác origin nếu cùng trỏ đến một IP. Một hostname chuyển sang IP mới cũng không tự làm URL đổi origin, vì bộ ba scheme/host/effective port vẫn giữ nguyên.

**DNS CNAME không phải HTTP 301/302/307/308 redirect.** CNAME chỉ cung cấp ánh xạ tên DNS theo quy tắc DNS; HTTP redirect là response có status 3xx và thường dùng header **Location** chỉ URI reference mới.

Ví dụ:

~~~text
DNS CNAME:
www.example.com -> edge.example.net
Người dùng vẫn yêu cầu URL https://www.example.com/home

HTTP redirect:
GET https://www.example.com/old
<- 308 + Location: /new
Client có thể tạo request tiếp theo đến /new
~~~

Do đó, khi nhìn thấy URL trong thanh địa chỉ đổi từ **/old** sang **/new**, nguyên nhân có thể là redirect hoặc logic client; bản ghi A/CNAME thông thường không tự đổi path của URL.

## 9. DNS hỗ trợ phân phối tải và CDN như thế nào?

Hạ tầng lớn thường đặt nhiều server sau cùng một tên miền, hoặc dùng CDN và các bộ cân bằng tải:

~~~text
             api.example.com
                   |
              DNS resolver
                   |
          +--------+--------+
          |                 |
       IP vùng A         IP vùng B
          |                 |
      Edge/Proxy A       Edge/Proxy B
          |                 |
       Backend A         Backend B
~~~

Resolver có thể trả một hoặc nhiều IP dựa trên cấu hình, vị trí, chính sách hoặc sức khỏe hạ tầng; phương thức thực tế phụ thuộc nhà cung cấp DNS/CDN. Cũng có những mô hình dùng **một địa chỉ IP anycast** được quảng bá từ nhiều vị trí mạng.

Điều quan trọng là:

- **Một DNS answer không cam kết chỉ dẫn tới một máy vật lý duy nhất.**
- DNS có thể hỗ trợ điều hướng tới vùng/edge phù hợp, nhưng **tải và health check** còn có thể được xử lý ở load balancer, proxy và tầng ứng dụng.
- Các cache, TTL và kết nối tái sử dụng khiến thay đổi DNS không nhất thiết tức thời.
- Cùng URL có thể tới những backend khác nhau qua các lần kết nối mà vẫn có cùng **host/authority** và ngữ nghĩa API.

Vì vậy, không gắn trạng thái phiên làm việc vào giả định “một tên miền = một máy chủ”. Ứng dụng phân tán thường cần quản lý session, dữ liệu và routing thống nhất giữa các node.

## 10. Các lỗi thường gặp: DNS, kết nối, TLS hay HTTP?

Một lỗi API không nhất thiết bắt nguồn từ HTTP handler. Chẩn đoán chính xác bằng cách xác định **lỗi xảy ra ở tầng nào**.

| Biểu hiện | Lớp nghi vấn | Cần kiểm tra |
|---|---|---|
| **NXDOMAIN** | DNS | Tên không tồn tại theo câu trả lời DNS; tên gõ sai hoặc zone chưa cấu hình |
| Có tên nhưng không có bản ghi A/AAAA phù hợp (**NODATA** theo cách gọi thông dụng) | DNS | Loại bản ghi, IPv4/IPv6, cấu hình dịch vụ |
| **SERVFAIL** hoặc timeout truy vấn | DNS/resolver/mạng | Authoritative server, DNSSEC validation, resolver, kết nối DNS |
| **UnknownHostException** trong Java | Phân giải tên | Host sai, resolver không cung cấp địa chỉ, lỗi tên hoặc cấu hình |
| **Connection refused** | Kết nối | Có listener ở IP + port không; firewall, proxy |
| **Connect timeout** | Kết nối/mạng | Địa chỉ không tới được, mạng bị chặn, dịch vụ không trả kết nối |
| **TLS certificate mismatch** | TLS/HTTPS | URL dùng đúng hostname chưa; SAN trên chứng chỉ |
| **TLS handshake failure** | TLS | Sai scheme/port, cấu hình phiên bản TLS, chứng chỉ |
| **HTTP 404** | HTTP/application | Request đã nhận response; kiểm tra path, router, quyền hay logic |
| **HTTP 502/504** | Gateway/upstream | Proxy có thể không liên hệ được upstream hoặc chờ quá hạn |

**Không đồng nhất NXDOMAIN và 404**:

~~~text
NXDOMAIN (DNS) :
  Không phân giải được tên theo câu trả lời DNS.
  Thường chưa có HTTP response từ origin.

404 Not Found (HTTP):
  Đã có HTTP response từ một server/gateway.
  Cần xem request target và logic xử lý tài nguyên.
~~~

Một URL có thể phân giải tên thành công nhưng server không lắng nghe ở cổng được yêu cầu. Ngược lại, server có thể hoạt động bình thường ở một IP trong khi resolver của một client trả kết quả lỗi hoặc lỗi thời.

### Trường hợp đặc biệt: DNS hoạt động nhưng truy cập vẫn thất bại

1. **IP đúng, port sai:** DNS trả A/AAAA hợp lệ, nhưng ứng dụng gọi nhầm **:8081** trong khi dịch vụ mở **:8080**.
2. **IP đúng, scheme sai:** gọi **https://** đến một listener chỉ hiểu HTTP thường có thể gây lỗi TLS.
3. **DNS có IPv6 nhưng mạng không truy cập được:** client có thể thử địa chỉ IPv4 khác hoặc thất bại tùy cấu hình và thuật toán chọn kết nối.
4. **CNAME trỏ tên đúng nhưng chứng chỉ không hợp lệ với hostname gốc:** TLS có thể bị từ chối dù đã tìm được IP.
5. **Resolver thay IP nhưng client vẫn dùng kết nối cũ:** cần kiểm tra connection pool, DNS cache và thời điểm tạo kết nối.

Nếu đã nhận **HTTP 401/403**, đó là phản hồi ở tầng HTTP; đừng kết luận DNS không hoạt động chỉ từ việc API trả từ chối truy cập.

## 11. Công cụ thực hành kiểm tra DNS và HTTP

Các lệnh dưới đây là ví dụ để bạn chạy tại môi trường phát triển nếu cần. Tên miền **example.com** được dành cho ví dụ, nên kết quả không phải dữ liệu của một API nghiệp vụ cụ thể.

### 11.1. Tra cứu bản ghi DNS

Trên nhiều hệ điều hành có **nslookup**:

~~~bash
nslookup example.com
nslookup -type=A example.com
nslookup -type=AAAA example.com
nslookup -type=CNAME www.example.com
~~~

Nếu môi trường có **dig**:

~~~bash
dig example.com A
dig example.com AAAA
dig www.example.com CNAME
~~~

Kết quả phụ thuộc thời điểm, resolver, mạng và dữ liệu DNS thực tế. Không nên giả định một hostname luôn có cả A và AAAA hoặc phải có CNAME.

### 11.2. Kiểm tra HTTP response tách biệt DNS

~~~bash
curl -v https://example.com/
~~~

Chế độ **-v** giúp quan sát những thông tin kết nối và HTTP response mà curl có thể hiển thị. Nếu công cụ bị lỗi trước lúc có HTTP response, hãy xem thông báo phân giải tên, kết nối hoặc TLS thay vì chỉ nhìn status.

Một phép kiểm thử hữu ích khi cần kiểm soát IP kết nối mà vẫn giữ hostname trong URL là tùy chọn **--resolve**:

~~~bash
curl --resolve example.com:443:192.0.2.20 -v https://example.com/
~~~

Lệnh minh họa này gắn **example.com:443** với IP tài liệu **192.0.2.20** trong lần chạy curl; nó không được kỳ vọng kết nối thành công. Điểm cần hiểu là **URL vẫn dùng example.com**, nên curl có thể giữ ngữ cảnh hostname cho Host, SNI và xác minh chứng chỉ. Tùy chọn này phục vụ kiểm thử đích mạng, không chứng minh bản ghi DNS công khai đang trỏ tới IP chỉ định.

**Không dùng tùy chọn bỏ qua xác minh chứng chỉ** để làm cho kết quả HTTPS “thành công” giả. Nếu cần xác minh chứng chỉ của endpoint, phải kiểm tra đúng hostname và chuỗi tin cậy.

### 11.3. Câu hỏi cần tự kiểm tra khi phân tích kết quả

- Host lấy từ URL là gì, và resolver nào trả lời?
- Có bản ghi A/AAAA phù hợp không; client chọn IP nào?
- URL chọn scheme và effective port nào?
- Có proxy, file hosts, container network hay DNS riêng của VPN ảnh hưởng không?
- TLS có dùng đúng hostname và chứng chỉ phù hợp không?
- Nếu đã có HTTP response, status và header **Location**, **Content-Type**, **Cache-Control** cho biết điều gì?

**Ping không phải phép thử HTTP**: ICMP có thể bị chặn trong khi HTTPS vẫn hoạt động. Cũng không dùng thành công của DNS lookup làm bằng chứng API endpoint đã trả response đúng.

## 12. Phân giải hostname và gọi API bằng Java

Java cung cấp **java.net.InetAddress** để làm việc với địa chỉ IP và phân giải tên, cùng **java.net.URI** và **java.net.http.HttpClient** để biểu diễn URL và gửi HTTP request.

### 12.1. Tách hostname khỏi URL trước khi lookup

~~~java
import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;

public class DnsLookupDemo {
    public static void main(String[] args) {
        URI uri = URI.create("https://example.com/docs?lang=vi");
        String host = uri.getHost();

        System.out.println("Scheme: " + uri.getScheme());
        System.out.println("Host: " + host);
        System.out.println("Explicit port: " + uri.getPort()); // -1

        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            for (InetAddress address : addresses) {
                System.out.println(address.getHostAddress());
            }
        } catch (UnknownHostException e) {
            System.out.println("Khong phan giai duoc host: " + host);
        }
    }
}
~~~

**Giải thích:**

- **URI.getHost()** lấy hostname từ URL; không truyền cả chuỗi **https://example.com/docs?lang=vi** vào API cần hostname.
- **URI.getPort()** trả **-1** khi URL không ghi port tường minh; HTTPS sẽ dùng effective port 443 nếu client chọn mặc định.
- **InetAddress.getAllByName()** lấy các địa chỉ khả dụng theo cơ chế phân giải của môi trường chạy Java. Kết quả có thể là IPv4, IPv6 hoặc khác nhau ở những lần chạy.
- Phân giải tên có thể sử dụng cache và cấu hình hệ điều hành/runtime; không nên coi đó là bằng chứng rằng Java vừa gửi truy vấn trực tiếp đến một authoritative DNS server.
- **UnknownHostException** là lỗi phân giải tên; nó không phải một HTTP status code.

Ví dụ có thể thực hiện truy vấn DNS khi chạy; không yêu cầu một API thật tồn tại tại đường dẫn **/docs**.

### 12.2. Gọi HTTP sau khi client tự quản lý việc kết nối

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpViaHostnameDemo {
    public static void main(String[] args) throws Exception {
        URI target = URI.create("https://example.com/");

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
    }
}
~~~

Trong ví dụ, chương trình truyền **URI chứa hostname** cho **HttpClient**. Thư viện và môi trường mạng xử lý phân giải tên, chọn địa chỉ, tạo/tái sử dụng kết nối, TLS và gửi HTTP request. Bạn không cần bắt buộc gọi **getAllByName()** trước mọi HTTP request.

**HttpResponse.statusCode()** chỉ có giá trị nếu đã nhận HTTP response hợp lệ. Khi DNS, kết nối hoặc TLS thất bại, lệnh **send()** có thể ném ngoại lệ thay vì trả status HTTP. Thực tế cũng có thể đi qua proxy tùy môi trường, nên thông tin kết nối vật lý không nhất thiết giống một sơ đồ truy cập trực tiếp đơn giản.

### 12.3. Không dùng IP đã tra cứu để thay hostname một cách máy móc

Đoạn xử lý kiểu “tra cứu IP của api.example.com rồi thay URL bằng https://IP” có thể gây thay đổi **authority, origin, SNI và chứng chỉ mong đợi**. Nếu ứng dụng cần ép IP đích vì mục đích kiểm thử hoặc điều phối, hãy dùng cơ chế client/network phù hợp mà vẫn giữ đúng hostname và xác thực TLS theo chính sách; đừng tự hạ mức kiểm tra bảo mật.

## 13. Những vấn đề bảo mật cần nắm ở mức nền tảng

### DNS thường không mã hóa toàn bộ truy vấn

DNS truyền thống thường dùng UDP hoặc TCP trên cổng **53** mà không có mã hóa bảo mật như HTTPS. Các cơ chế như **DNS over TLS (DoT)** và **DNS over HTTPS (DoH)** có thể mã hóa kênh trao đổi giữa DNS client và resolver hỗ trợ.

Điều này khác với bảo mật của request HTTPS:

- **TLS cho HTTPS** bảo vệ trao đổi HTTP giữa các endpoint liên quan.
- **DoT/DoH** bảo vệ một chặng trao đổi truy vấn DNS theo cơ chế tương ứng.
- **DNSSEC** giúp xác thực nguồn gốc và tính toàn vẹn của dữ liệu DNS được ký khi có chuỗi xác thực hợp lệ; DNSSEC **không mã hóa** dữ liệu DNS.

Không nên nhầm “DNS có trả IP” với “IP đó chắc chắn là server đáng tin”. Với HTTPS, việc **kiểm tra chứng chỉ khớp hostname** vẫn là phần thiết yếu khi xác thực endpoint.

### Cẩn thận khi server nhận URL tùy ý từ người dùng

Ứng dụng backend có tính năng “tải nội dung từ URL người dùng nhập” có thể bị dẫn đến các địa chỉ nội bộ hoặc endpoint không được phép. Kiểm tra đơn giản trên chuỗi hostname là chưa đủ: DNS có thể trả IP thay đổi theo thời gian, nhiều địa chỉ hoặc IP vùng nội bộ; redirect cũng có thể dẫn sang đích mới.

Khi thiết kế loại tính năng này, cần áp dụng chính sách rõ ràng về scheme, host, port, IP kết nối và redirect, cũng như kiểm tra ở thời điểm thực hiện kết nối. Đây là nguyên tắc phòng tránh rủi ro **server-side request forgery (SSRF)**, không phải một thao tác sửa DNS đơn thuần.

## 14. Bài tập thực hành

### Bài 1 — DNS nhận gì từ URL?

Cho URL:

~~~text
https://api.example.com:9443/v2/orders?state=paid#recent
~~~

Hỏi: DNS cần tên nào để tra cứu địa chỉ? DNS có cần biết **/v2/orders**, **state=paid** hoặc **recent** không?

**Đáp án:** Host cần phân giải là **api.example.com**. Với truy vấn địa chỉ thông thường, DNS tra tên/loại bản ghi (chẳng hạn A, AAAA), không cần path, query hay fragment. Port **9443** do URL/client dùng khi kết nối; fragment không gửi trong HTTP request target.

### Bài 2 — A, AAAA và CNAME

Cho:

~~~dns
api.example.com.   A      192.0.2.20
api.example.com.   AAAA   2001:db8::20
www.example.com.   CNAME  api.example.com.
~~~

Hỏi: A và AAAA khác nhau ở đâu? CNAME có thay thế một địa chỉ IP không?

**Đáp án:** A cung cấp địa chỉ IPv4; AAAA cung cấp IPv6. CNAME tạo alias DNS từ **www.example.com** sang **api.example.com**, không trực tiếp mang IP; resolver cần có kết quả địa chỉ tương ứng của tên đích.

### Bài 3 — Một IP, hai website

**api.example.com** và **docs.example.com** cùng trả **192.0.2.20**. Có thể coi hai URL **https://api.example.com** và **https://docs.example.com** cùng origin không?

**Đáp án:** **Không.** Origin dựa trên scheme, hostname và effective port. Hai host khác nhau vẫn khác origin ngay cả khi phân giải ra cùng IP. Server có thể phục vụ các virtual host khác nhau.

### Bài 4 — DNS thành công, API vẫn lỗi

**nslookup** trả IPv4 cho **api.example.com**, nhưng gọi **https://api.example.com:8443/health** bị **connection refused**. Kết luận DNS sai có hợp lý không?

**Đáp án:** Chưa có cơ sở. DNS đã cung cấp IP; cần kiểm tra listener ở cổng **8443**, firewall, địa chỉ client thực sự dùng và cấu hình kết nối. Lỗi từ chối kết nối khác lỗi phân giải tên.

### Bài 5 — NXDOMAIN và 404

Một lời gọi trả **NXDOMAIN**, lời gọi khác trả **HTTP 404 Not Found**. Hai lỗi xảy ra ở cùng tầng không?

**Đáp án:** Không. NXDOMAIN là câu trả lời DNS báo tên không tồn tại theo truy vấn/không gian DNS liên quan. HTTP 404 là response của server/gateway HTTP sau khi yêu cầu được xử lý đến tầng HTTP.

### Bài 6 — Đổi DNS sau 30 giây

Đội vận hành đổi A record từ **192.0.2.20** sang **192.0.2.21** với TTL cấu hình 300 giây. Có thể khẳng định mọi client dùng IP mới ngay sau 30 giây?

**Đáp án:** Không. Cache có thời điểm nhận dữ liệu khác nhau, resolver/runtime có chính sách cache, kết nối cũ có thể được tái sử dụng. Chuyển đổi IP cần tính đến quá trình hội tụ và thời gian phục vụ song song.

### Bài 7 — Thay hostname bằng IP khi gọi HTTPS

Một lập trình viên thấy DNS trả **192.0.2.20** cho **api.example.com** nên thay URL **https://api.example.com/secure** thành **https://192.0.2.20/secure**. Vì sao response có thể khác?

**Đáp án:** Host của URL đã đổi, dẫn đến authority/origin khác; server có thể chọn virtual host khác và chứng chỉ TLS không nhất thiết hợp lệ cho IP. Cần giữ đúng tên host và xác minh TLS thay vì cho rằng IP và hostname luôn tương đương.

### Bài 8 — DNS cache và HTTP cache

Client có bản ghi A được cache còn hiệu lực nhưng server trả header **Cache-Control: no-store**. Có thể cache HTTP response chỉ vì DNS cache còn hiệu lực không?

**Đáp án:** Không. DNS cache chỉ lưu kết quả phân giải tên; HTTP cache phải tuân theo ngữ nghĩa HTTP và các chỉ thị cache như **no-store**. Hai loại cache phục vụ mục đích khác nhau.

## 15. Tóm tắt hành trình và nguyên tắc thực hành

~~~text
URL HTTP(S)
   |
   +-- Scheme (http/https) --------> Cơ chế kết nối và bảo mật
   |
   +-- Hostname -------------------> DNS/hosts/cache -> IP khả dụng
   |                                                       |
   +-- Port (tường minh/mặc định) --------------------------+
                                                           |
                                                Thiết lập kết nối
                                                           |
                                                   TLS nếu HTTPS
                                                           |
   +-- Path và query -----------------------------> HTTP request
                                                           |
                                                HTTP response
                                           status + headers + body
~~~

**Tên miền** là tên trong hệ thống DNS; **IP** là địa chỉ ở tầng mạng; **DNS** giúp tìm các bản ghi cần thiết để client định vị endpoint. **Port** thuộc URL và lựa chọn kết nối, không phải bản ghi A/AAAA. **Scheme** xác định HTTP hay HTTPS và cổng mặc định; **path/query** quyết định mục tiêu HTTP, **fragment** được xử lý ở client.

Khi debug, hãy hỏi lần lượt: “Phân giải hostname thành công chưa?”, “IP và cổng có kết nối được không?”, “TLS và chứng chỉ có hợp lệ không?”, “HTTP request gửi đúng authority/path/method không?”, cuối cùng mới phân tích **status, headers, body, redirect, cache** và logic ứng dụng. Trình tự này giúp xác định nguyên nhân thay vì gộp mọi lỗi thành “API không chạy”.

### Tài liệu chuẩn để tra cứu

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034): cấu trúc tên miền, phân cấp và cơ chế resolver.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): định dạng bản ghi và thông điệp DNS.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308): cache các kết quả DNS âm.
- [RFC 3986 — URI: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): host, authority và các thành phần URL/URI.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, HTTP semantics và redirect.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): thiết lập và bảo vệ kết nối TLS.
- [RFC 9460 — SVCB and HTTPS DNS Resource Records](https://www.rfc-editor.org/rfc/rfc9460): bản ghi DNS mô tả thông tin dịch vụ.
- [Java SE API — InetAddress](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/InetAddress.html): phân giải tên và biểu diễn địa chỉ mạng trong Java.
