# Từ URL đến phân giải DNS và lựa chọn điểm kết nối

Khi người dùng nhập một URL hoặc ứng dụng gọi API, client chưa thể gửi HTTP request chỉ bằng tên miền trong URL. Client phải xác định **đang yêu cầu tài nguyên nào**, **cần liên lạc với host nào**, **qua cổng và giao thức truyền tải nào**, rồi mới có thể tạo hoặc tái sử dụng kết nối để trao đổi thông điệp HTTP.

Bài này đi theo phần đầu của **hành trình yêu cầu (request lifecycle)**: **URL → xác định đích logic → phân giải tên (khi cần) → chọn địa chỉ/điểm kết nối → thiết lập hoặc tái sử dụng kết nối**. Đây là nền tảng để hiểu đúng cách client và server giao tiếp qua HTTP, cũng như phân biệt lỗi DNS, lỗi kết nối, lỗi TLS và lỗi HTTP.

## 1. URL chỉ ra tài nguyên và origin, không nhất thiết chỉ ra một máy chủ cụ thể

Xét URL giả định:

```text
https://api.example.com:8443/v1/orders?limit=10#results
\____/   \_____________/ \__/ \________/ \______/ \_____/
scheme       hostname     port    path      query   fragment
```

| Thành phần | Giá trị | Ý nghĩa ở bước đầu |
| --- | --- | --- |
| Scheme | `https` | Xác định cách truy cập, mặc định yêu cầu kết nối bảo mật cho HTTPS. |
| Hostname | `api.example.com` | Tên đích logic; có thể cần tra DNS để tìm địa chỉ mạng. |
| Port | `8443` | Cổng dịch vụ mà client sẽ hướng tới, trừ khi cơ chế chọn dịch vụ hợp lệ quyết định khác. |
| Path | `/v1/orders` | Đường dẫn tài nguyên ở phía dịch vụ HTTP; **không** tham gia truy vấn DNS. |
| Query | `limit=10` | Tham số truy vấn của tài nguyên; **không** tham gia truy vấn DNS. |
| Fragment | `results` | Phần dùng ở phía client, **không được gửi trong HTTP request**. |

Khi không ghi cổng, client dùng cổng mặc định theo scheme: **80 cho `http`**, **443 cho `https`**. Nếu ghi rõ `:8443`, cổng này có ý nghĩa dù hostname không đổi. Đổi `https` thành `http` làm thay đổi yêu cầu bảo mật ngay cả khi vẫn ghi cổng `443`: số cổng **không tự bật TLS**.

**Origin** thường được xác định bởi bộ ba **scheme + host + port** (với cổng mặc định được chuẩn hóa). Ví dụ `https://api.example.com` và `https://api.example.com:8443` thuộc hai origin khác nhau, dù tra cùng một hostname. Origin giúp client quyết định chính sách bảo mật và khả năng tái sử dụng kết nối; nó không phải là địa chỉ IP.

Một vài trường hợp cần phân biệt:

- URL tương đối như `/v1/orders` phải được ghép với base URL trước khi biết host/scheme.
- URL có IP trực tiếp, như `https://192.0.2.10:8443/` hoặc `https://[2001:db8::10]/`, đã có địa chỉ đích nên **không cần phân giải DNS cho host đó**. Dấu `[ ]` là bắt buộc để bao IPv6 literal trong URL.
- Hostname quốc tế có thể được chuẩn hóa sang dạng DNS ASCII (IDNA) khi tra cứu. Việc hiển thị tên Unicode và tên dùng trong DNS có thể khác nhau.
- Một URL được phân tích cú pháp đúng chưa chắc kết nối được: host có thể không tồn tại, mạng không tới được, hoặc server không lắng nghe cổng đã chỉ định.

> **Phân biệt:** DNS xử lý tên host; TCP/QUIC xử lý kết nối tới địa chỉ mạng và cổng; HTTP xử lý request với method, path, header, body và response. Ba tầng này liên quan nhau nhưng có kiểu lỗi khác nhau.

## 2. Client làm gì trước khi tra DNS?

Không phải mỗi HTTP request đều dẫn đến một lần tra DNS hoặc mở socket mới. Trình duyệt, HTTP client hay thư viện kết nối thường kiểm tra:

1. **URL đã được chuẩn hóa và hợp lệ chưa?** Client phân tích scheme, hostname, cổng, path, query; kiểm tra chính sách URL.
2. **Có proxy hay cấu hình mạng đặc biệt không?** Proxy có thể là điểm kết nối trực tiếp và là bên phân giải tên origin thay cho client.
3. **Có kết nối đang mở và được phép tái sử dụng không?** Connection pool có thể phục vụ request mà không cần lặp lại bước DNS/kết nối mới.
4. **Nếu cần kết nối mới, có sẵn kết quả phân giải còn hiệu lực không?** Cache/`hosts` hoặc bộ phân giải đã cấu hình có thể cung cấp địa chỉ mà không phát sinh truy vấn DNS ra Internet.

Sơ đồ dưới đây mô tả trường hợp thông thường khi client kết nối trực tiếp đến origin; nhánh proxy được giải thích riêng ở phần 6.

```mermaid
flowchart TD
    A["Nhận URL và phân tích scheme, host, port"] --> B{"Có kết nối phù hợp để tái sử dụng?"}
    B -- "Có" --> Z["Gửi HTTP request trên kết nối sẵn có"]
    B -- "Không" --> C{"Host đã là IP literal?"}
    C -- "Có" --> E["Lấy địa chỉ IP từ URL"]
    C -- "Không" --> D["Phân giải hostname qua cấu hình/cache/DNS"]
    D --> E
    E --> F["Lập danh sách địa chỉ ứng viên và chọn đường kết nối"]
    F --> G{"Transport/protocol khả dụng?"}
    G -- "TCP" --> H["TCP handshake; TLS nếu dùng HTTPS"]
    G -- "QUIC" --> I["Thiết lập QUIC + TLS cho HTTP/3"]
    H --> Z
    I --> Z
```

Sơ đồ là mô hình học tập, không phải quy trình bắt buộc của mọi client. Browser có thể xử lý DNS song song, thử IPv4/IPv6 gần đồng thời, dự đoán kết nối hoặc dùng kết quả `Alt-Svc`/bản ghi `HTTPS` đã biết.

## 3. Phân giải DNS: từ hostname sang tập địa chỉ ứng viên

**DNS (Domain Name System)** là hệ thống phân giải tên phân tán. Với hostname `api.example.com`, mục tiêu phổ biến của client là nhận các địa chỉ IP thích hợp để thử kết nối. DNS không tự gửi HTTP request và cũng không kiểm tra ứng dụng có trả về `200 OK` hay không.

### 3.1. Vai trò của bộ phân giải và cache

Quy trình điển hình khi cần phân giải:

1. Client hỏi bộ phân giải được cấu hình (qua hệ điều hành, thư viện, browser hoặc dịch vụ DNS của chính ứng dụng). Tùy môi trường, `hosts`/cache cục bộ có thể được dùng trước.
2. Nếu chưa có đáp án phù hợp, **recursive resolver** kiểm tra cache của chính nó. Khi cần, nó thực hiện các truy vấn DNS để tìm dữ liệu tên miền, có thể đi qua hệ thống root, TLD và máy chủ có thẩm quyền (**authoritative nameserver**).
3. Resolver trả lại kết quả hoặc lỗi. Client nhận **một hoặc nhiều** địa chỉ, hoặc một phản hồi DNS khác cần xử lý.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant L as Bộ phân giải cục bộ/cache
    participant R as Recursive resolver
    participant A as Authoritative DNS
    C->>L: Cần địa chỉ cho api.example.com
    alt Có kết quả phù hợp còn hạn
        L-->>C: Địa chỉ ứng viên
    else Cần truy vấn tiếp
        L->>R: Tra tên và loại bản ghi
        alt Resolver đã có cache
            R-->>L: Kết quả cache
        else Resolver cần tìm dữ liệu
            R->>A: Truy vấn DNS cần thiết
            A-->>R: Bản ghi hoặc phản hồi lỗi
            R-->>L: Phản hồi DNS
        end
        L-->>C: Kết quả phân giải
    end
```

Máy khách **không nhất thiết tự hỏi root/TLD**; phần lớn quá trình đó do recursive resolver đảm nhiệm, và cache có thể làm nhiều bước không xảy ra. Việc phân giải có thể dùng DNS truyền thống, DNS over TLS hoặc DNS over HTTPS tùy cấu hình; đó là cách vận chuyển truy vấn DNS, **không phải giao thức của HTTP request tới API**.

### 3.2. Những bản ghi liên quan

| Loại | Cung cấp gì? | Ứng dụng trong lựa chọn đích |
| --- | --- | --- |
| `A` | Một địa chỉ IPv4. | Ứng viên để thử kết nối IPv4. |
| `AAAA` | Một địa chỉ IPv6. | Ứng viên để thử kết nối IPv6. |
| `CNAME` | Bí danh đến một tên DNS khác. | Resolver theo chuỗi tên để lấy dữ liệu đích; tên trong URL vẫn là tên logic của dịch vụ. |
| `HTTPS`/`SVCB` | Thông tin ràng buộc dịch vụ, chẳng hạn gợi ý endpoint hoặc giao thức hỗ trợ. | Một số client hiện đại có thể dùng để tối ưu cách kết nối; mức hỗ trợ phụ thuộc client. |

Ví dụ **minh họa**, không phải kết quả DNS thực tế của `api.example.com`:

```text
api.example.com.     CNAME edge.example.net.
edge.example.net.    A     192.0.2.20
edge.example.net.    AAAA  2001:db8::20
```

Các địa chỉ `192.0.2.0/24` và `2001:db8::/32` dành cho tài liệu; **không dùng chúng làm IP dịch vụ thực để thử kết nối**. Một hostname có thể có nhiều bản ghi A/AAAA, có thể chỉ có một họ địa chỉ, hoặc không có đáp án khả dụng.

**CNAME không đổi URL:** với `https://api.example.com/`, tên mà người dùng yêu cầu vẫn là `api.example.com` ngay cả khi DNS dẫn tới `edge.example.net`. Đây là điều quan trọng khi xác thực chứng chỉ TLS và khi gửi `Host` hoặc `:authority`.

### 3.3. TTL và các loại kết quả lỗi

Bản ghi DNS thường có **TTL (Time To Live)**, cho biết dữ liệu có thể được cache trong bao lâu theo quy tắc DNS và chính sách của bộ phân giải. TTL không bảo đảm client sẽ đổi IP ngay khi cấu hình DNS đổi: ứng dụng có thể có cache riêng, resolver có thể áp chính sách cache, và kết nối cũ có thể vẫn hoạt động.

Một số kết quả cần phân biệt:

- **`NXDOMAIN`:** tên DNS được hỏi không tồn tại theo phản hồi DNS.
- **`NOERROR` nhưng không có A/AAAA phù hợp:** tên có thể tồn tại mà không có bản ghi thuộc loại đang hỏi; không đồng nghĩa với `NXDOMAIN`.
- **`SERVFAIL`:** resolver không hoàn thành được việc xử lý truy vấn; không thể kết luận hostname không tồn tại.
- **Timeout DNS:** không nhận được phản hồi trong thời gian chờ; có thể do mạng, resolver hoặc chính sách truy cập.
- **Cache âm (negative caching):** một số phản hồi không tìm thấy cũng được cache, vì vậy sửa bản ghi DNS chưa chắc có hiệu lực lập tức ở mọi nơi.

DNS trả về địa chỉ **không có nghĩa** địa chỉ đó đang reachable, cổng đang mở, chứng chỉ hợp lệ hay ứng dụng HTTP đang khỏe.

## 4. Từ tập IP đến điểm kết nối thực tế

Giả sử client đã có danh sách gồm IPv4 và IPv6. Hành động tiếp theo không đơn giản là “lấy IP đầu tiên”.

### 4.1. Lựa chọn địa chỉ ứng viên

Client và hệ điều hành có thể cân nhắc hỗ trợ IPv6/IPv4, trạng thái mạng, thứ tự địa chỉ, lịch sử kết nối và chính sách địa chỉ. Cơ chế thường gặp là **Happy Eyeballs**: thử kết nối bằng các họ địa chỉ theo cách có điều phối để tránh chờ quá lâu khi một đường IPv6 hoặc IPv4 không hoạt động. Chi tiết và thời gian thử phụ thuộc implementation.

Ví dụ minh họa:

```text
URL: https://api.example.com:8443/orders
Đáp án DNS:
  IPv6: 2001:db8::20
  IPv4: 192.0.2.20

Client chọn hoặc thử:
  TCP  [2001:db8::20]:8443   → nếu đường này thất bại/chậm
  TCP  192.0.2.20:8443        → có thể tiếp tục thử
```

Đây chỉ là mô hình cho HTTPS chạy trên TCP; thứ tự, số lần thử và kết quả thực tế không cố định. Khi HTTP/3 được dùng, client kết nối bằng **QUIC trên UDP**, không phải TCP.

### 4.2. Điểm kết nối gồm những thành phần nào?

Ở mức vận chuyển, một lần thử kết nối hướng đến **địa chỉ IP + cổng + giao thức vận chuyển**; hệ điều hành đồng thời chọn địa chỉ/cổng nguồn và đường mạng phù hợp. Với URL minh họa:

| Quyết định | Giá trị |
| --- | --- |
| Đích logic HTTP | `https://api.example.com:8443` |
| IP đích thực tế | Một địa chỉ có thể kết nối được từ tập ứng viên |
| Cổng đích | `8443`, trừ khi dùng cơ chế điều hướng endpoint hợp lệ |
| Transport | TCP cho HTTPS qua HTTP/1.1 hoặc HTTP/2; UDP/QUIC cho HTTP/3 |
| Bảo mật | TLS cho HTTPS (trong TCP hoặc tích hợp vào QUIC) |

Sau khi chọn IP, hệ điều hành dùng bảng định tuyến để tìm đường đến đích. **DNS không quyết định tuyến mạng**, và cùng một IP có thể được mạng định tuyến tới những địa điểm vật lý khác nhau (ví dụ anycast). Load balancer ở phía server còn có thể chuyển tiếp lưu lượng tới backend khác. Vì vậy, **hostname ≠ một IP cố định ≠ một máy vật lý cố định**.

Nhiều địa chỉ DNS có thể dùng để phân tải, tăng sẵn sàng hoặc hỗ trợ CDN. Client không nên giả định thứ tự bản ghi A/AAAA đại diện cho mức ưu tiên, cũng không nên ghi cứng IP lấy từ một lần truy vấn.

## 5. Kết nối mạng và việc chọn HTTP/1.1, HTTP/2, HTTP/3

Sau phân giải và lựa chọn endpoint, các bước thực tế phụ thuộc giao thức được client/server hỗ trợ:

| Kịch bản | Kết nối trước HTTP request | Điểm cần nhớ |
| --- | --- | --- |
| HTTP/1.1 qua `http://` thông thường | TCP handshake. | Không có TLS chỉ vì dùng TCP. |
| HTTPS dùng HTTP/1.1 hoặc HTTP/2 | TCP handshake → TLS handshake. | Qua **ALPN** trong TLS, các bên có thể thống nhất HTTP/2 hoặc HTTP/1.1. |
| HTTPS dùng HTTP/3 | Thiết lập **QUIC trên UDP**, có TLS 1.3 tích hợp. | Client thường cần biết khả năng HTTP/3 từ cấu hình, bản ghi `HTTPS` hoặc `Alt-Svc` đã học được. |

Không thể suy ra “`https` luôn là HTTP/2” hay “`443` luôn là TCP”. HTTP version được thương lượng hoặc chọn theo khả năng và cấu hình của các bên. Ở HTTPS qua TCP, client thường gửi **SNI** trong TLS handshake để báo tên máy chủ mong muốn; client cũng xác minh chứng chỉ phù hợp với tên trong URL. Với HTTP/2 và HTTP/3, tên authority còn được biểu diễn ở pseudo-header `:authority`; với HTTP/1.1 là header `Host`.

**IP để nối mạng và tên để định danh dịch vụ là hai thứ khác nhau.** Ví dụ client có thể kết nối đến `192.0.2.20:8443` nhưng vẫn dùng hostname `api.example.com` để xác thực chứng chỉ và định tuyến virtual host ở ứng dụng. Thay hostname trong TLS/HTTP bằng IP tùy tiện thường gây lỗi chứng chỉ hoặc chọn sai dịch vụ.

Khi kết nối đã sẵn sàng, client mới gửi HTTP request theo giao thức đã chọn. Server xử lý và trả HTTP response; các status như `200`, `301` hay `404` thuộc giai đoạn **sau** phân giải DNS và thiết lập kết nối. Redirect sang origin khác có thể kích hoạt một chuỗi lựa chọn đích mới.

## 6. Những ngoại lệ làm hành trình thay đổi

### 6.1. Proxy: ai thực sự phân giải hostname đích?

Với **HTTP proxy** cấu hình rõ, client thường kết nối tới **proxy** trước. Để truy cập HTTPS origin, client có thể gửi `CONNECT api.example.com:8443` cho proxy, tạo đường hầm rồi thực hiện TLS tới origin qua đường hầm. Khi đó **proxy có thể là bên phân giải `api.example.com` và chọn IP origin**; client chỉ cần phân giải địa chỉ proxy (nếu proxy được chỉ bằng hostname).

Tùy loại proxy, cấu hình và cách dùng SOCKS, hostname origin có thể được phân giải ở client hoặc ở proxy. Khi quan sát log DNS trên máy client, **không thấy truy vấn tên origin không có nghĩa HTTP request không chạy**.

### 6.2. Cache, pool, kết nối đã tồn tại

- **DNS cache** giúp tránh hỏi lại bản ghi; nó không phải là cache HTTP response.
- **Connection pooling/keep-alive** giúp tránh mở lại socket cho mỗi request.
- **HTTP/2 và HTTP/3 multiplexing** cho phép nhiều request chia sẻ một kết nối; không phải mỗi request có một IP lookup hay handshake riêng.
- Một số client có thể **tái sử dụng kết nối cho nhiều origin** khi thỏa những điều kiện chặt chẽ về chứng chỉ, định tuyến và chính sách; không được mặc định rằng khác hostname thì luôn có socket mới.
- Khi DNS đổi địa chỉ, **kết nối đang mở không tự đổi endpoint ngay**; ứng dụng có thể tiếp tục dùng kết nối cũ đến khi đóng hoặc cần thiết lập kết nối mới.

### 6.3. Tên riêng trong mạng nội bộ

`localhost`, tên máy nội bộ, bản ghi `hosts`, split-horizon DNS và VPN có thể tạo kết quả khác DNS công cộng. Cùng một hostname có thể nhận IP khác khi ở mạng công ty và khi ở mạng ngoài. Khi debug, luôn xác định **client đang dùng resolver, mạng và proxy nào**.

## 7. Theo dõi một request từ đầu đến trước khi gửi HTTP

Giả sử ứng dụng gọi:

```http
GET https://api.example.com:8443/v1/orders?limit=10
```

Dòng trên dùng để **diễn tả URL + method ở mức ứng dụng**, không phải request-line HTTP/1.1 thực tế. Trong HTTP/1.1, request-target thường là path/query, ví dụ `GET /v1/orders?limit=10 HTTP/1.1`, kèm `Host: api.example.com:8443` khi gửi trực tiếp đến origin.

Hành trình điển hình nếu chưa có kết nối có thể tái sử dụng:

1. **Phân tích URL:** ghi nhận `https`, host `api.example.com`, port `8443`, path `/v1/orders` và query `limit=10`.
2. **Kiểm tra cấu hình mạng:** xác định có kết nối qua proxy hay trực tiếp, có chính sách/endpoint thay thế nào được client hỗ trợ.
3. **Tìm địa chỉ:** nếu kết nối trực tiếp và host chưa là IP, hỏi bộ phân giải để lấy A/AAAA (có thể qua CNAME/cache); nếu thất bại, HTTP request chưa đến server.
4. **Chọn đường kết nối:** lấy một hoặc nhiều IP ứng viên, thử kết nối tới cổng thích hợp; hệ điều hành định tuyến gói tin.
5. **Thiết lập giao thức:** dùng TCP và TLS cho HTTPS qua HTTP/1.1 hoặc HTTP/2, hoặc QUIC/TLS cho HTTP/3; thương lượng giao thức và xác thực hostname.
6. **Gửi request:** giữ đúng authority của URL ở tầng HTTP và gửi path/query theo phiên bản HTTP tương ứng.
7. **Nhận response:** chỉ sau đó mới có HTTP status, header và body để client xử lý.

Nếu API trả `404`, có thể URL path hoặc tài nguyên không tồn tại, nhưng điều đó cho thấy **đã có HTTP response**. Nếu DNS trả `NXDOMAIN`, client chưa có đích phù hợp để gửi request tới API. Hai tình huống xảy ra ở những tầng khác nhau.

## 8. Thực hành kiểm tra DNS và kết nối

Dùng `example.com` cho các câu lệnh minh họa; đây là domain dành cho ví dụ tài liệu. Địa chỉ DNS, thứ tự IP, HTTP version và nội dung log có thể thay đổi theo mạng và thời điểm.

**Trên Windows PowerShell:**

```powershell
Resolve-DnsName example.com -Type A
Resolve-DnsName example.com -Type AAAA
Test-NetConnection example.com -Port 443
curl.exe -v https://example.com/
```

**Trên Linux/macOS** (khi đã cài `dig` và `curl`):

```bash
dig +short A example.com
dig +short AAAA example.com
curl -v https://example.com/
```

Đọc kết quả theo thứ tự:

- Kết quả `A`/`AAAA` là **ứng viên địa chỉ**, không mặc định là địa chỉ client chắc chắn sử dụng.
- Kiểm tra TCP đến cổng 443 thành công chỉ xác nhận **khả năng thiết lập kết nối TCP** ở thời điểm đó; chưa chứng minh TLS hay HTTP thành công.
- Trong `curl -v`, tìm các dòng biểu thị đang thử địa chỉ, kết nối, TLS/ALPN và HTTP response. Cú pháp log thay đổi theo phiên bản `curl`.
- Khi chạy sau proxy, dấu vết kết nối có thể chỉ ra địa chỉ proxy thay cho IP origin.
- Đừng dùng mỗi kết quả DNS để kết luận backend API đang hoạt động.

Bảng đối chiếu sự cố thường gặp:

| Hiện tượng | Nên kiểm tra | Không nên kết luận vội |
| --- | --- | --- |
| Không phân giải được hostname | Host gõ sai, `hosts`, resolver, kết nối tới DNS, VPN và DNS nội bộ. | Server HTTP chắc chắn đã nhận request. |
| `NXDOMAIN` | Tên có tồn tại trong vùng DNS đang dùng hay không. | Mọi tên trên mạng công cộng và nội bộ đều không tồn tại. |
| Có IP nhưng kết nối timeout | Tuyến mạng, firewall, khả năng reachability, cổng và tình trạng endpoint. | DNS là nguyên nhân duy nhất. |
| `Connection refused` | Có dịch vụ lắng nghe IP:cổng, firewall trả từ chối, cấu hình port. | Đây là HTTP `4xx`/`5xx`. |
| TLS/certificate error | Hostname của URL, SNI, chứng chỉ, chuỗi tin cậy và thời gian hệ thống. | Chỉ cần đổi sang IP khác là hết lỗi. |
| Nhận HTTP `301`/`404`/`503` | Redirect, path, route, ứng dụng và upstream. | DNS chưa phân giải được. |

### Bài tập tự kiểm tra

**Tình huống 1:** URL là `https://shop.example.org:9443/cart?qty=2#items`. Hãy chỉ ra hostname cần phân giải, cổng kết nối, dữ liệu nào không đi qua DNS và phần nào không xuất hiện trong HTTP request.

<details>
<summary>Đáp án</summary>

Hostname là `shop.example.org`; cổng là `9443`. DNS chỉ quan tâm tên host và loại bản ghi cần tra, không xử lý `/cart` hay `qty=2`. Fragment `items` không được gửi trong HTTP request; path và query sẽ được gửi ở tầng HTTP.

</details>

**Tình huống 2:** DNS trả một địa chỉ A và một địa chỉ AAAA. Máy client không có đường IPv6 hoạt động nhưng IPv4 hoạt động tốt. Vì sao request vẫn có thể thành công?

<details>
<summary>Đáp án</summary>

Client có thể thử địa chỉ IPv4 sau hoặc song song có điều phối với IPv6, chẳng hạn bằng chiến lược Happy Eyeballs. Việc nhận AAAA không bắt buộc client phải dùng IPv6 thành công trước khi thử IPv4.

</details>

**Tình huống 3:** Quản trị viên đổi bản ghi A sang IP mới, nhưng một client vẫn liên lạc với IP cũ. Nêu hai nguyên nhân hợp lý.

<details>
<summary>Đáp án</summary>

Client/resolver có thể còn cache DNS (theo TTL và chính sách cache), hoặc ứng dụng đang tái sử dụng một kết nối tới IP cũ. Cũng có thể tồn tại cấu hình `hosts`, VPN/split-horizon DNS hay proxy làm thay đổi kết quả phân giải.

</details>

## 9. Các điểm cần nhớ

1. **URL nêu đích logic và tài nguyên**; scheme, host và port quyết định origin, còn path/query không dùng để tra DNS.
2. **DNS trả dữ liệu phân giải, không bảo đảm kết nối thành công**. Một hostname có thể dẫn tới nhiều địa chỉ; cache, CNAME, IPv4/IPv6 và resolver đều ảnh hưởng kết quả.
3. **Client chọn điểm kết nối theo khả năng mạng và giao thức**; DNS không quyết định toàn bộ đường đi hay máy backend thực sự.
4. **HTTPS còn cần TLS và xác thực hostname**. Địa chỉ IP dùng để nối mạng không thay thế danh tính host của URL.
5. **Một request không luôn có DNS lookup hoặc handshake mới** vì kết nối, cache và proxy có thể đã xử lý phần việc đó.

Khi phân tích một lỗi giao tiếp client–server, hãy lần theo **URL → phân giải tên → IP/cổng/transport → TLS (nếu có) → HTTP request/response**. Xác định lỗi nằm ở đoạn nào sẽ giúp debug đúng nguyên nhân, thay vì quy mọi vấn đề về “mạng” hoặc “server”.
