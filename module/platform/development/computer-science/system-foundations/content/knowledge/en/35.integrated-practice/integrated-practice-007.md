# Lần theo truy cập web qua DNS, kết nối, TLS và HTTP

## Mục tiêu: giải thích một lần mở trang web từ đầu đến cuối

Khi nhập `https://www.example.com/catalog?id=42` vào thanh địa chỉ, trình duyệt không đơn giản gửi ngay một HTTP request đến một máy chủ. Nó phải phân tích URL, xác định đích mạng, tìm địa chỉ IP, chọn đường đi, thiết lập kết nối, xác thực máy chủ, thương lượng giao thức ứng dụng rồi mới trao đổi HTTP. Sau đó trình duyệt còn xử lý response, tải các tài nguyên phụ và dựng giao diện.

Bài thực hành này lần theo một yêu cầu web theo đúng thứ tự thời gian, đồng thời chỉ ra vai trò của từng lớp:

- **Ứng dụng:** URL, cache, cookie, HTTP, JavaScript và quá trình dựng trang.
- **Phân giải tên:** DNS chuyển hostname thành địa chỉ IP.
- **Vận chuyển:** TCP cung cấp luồng byte tin cậy; QUIC cung cấp vận chuyển dựa trên UDP và tích hợp TLS cho HTTP/3.
- **Bảo mật:** TLS xác thực endpoint và bảo vệ dữ liệu trên đường truyền.
- **Mạng:** định tuyến IP, gateway, Ethernet/Wi-Fi, ARP/NDP và NAT giúp gói tin đến đúng mạng.
- **Hệ điều hành:** resolver, socket, bảng định tuyến, bộ đệm và tiến trình phối hợp để truyền nhận dữ liệu.

Mục tiêu không phải học thuộc từng gói tin, mà là biết đặt câu hỏi đúng ở từng tầng khi trang web tải chậm, không kết nối được, chứng chỉ lỗi hoặc trả về nội dung không mong đợi.

## Bức tranh tổng thể

Một luồng truy cập HTTPS điển hình dùng HTTP/1.1 hoặc HTTP/2 trên TCP và TLS; HTTP/3 dùng QUIC trên UDP, trong đó TLS 1.3 được tích hợp vào quá trình bắt tay QUIC.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant O as OS / Stub Resolver
    participant D as Recursive DNS
    participant S as Web Server / CDN
    B->>B: Phân tích URL, kiểm tra cache và chính sách
    B->>O: Yêu cầu phân giải hostname
    O->>D: DNS query (nếu cache chưa có)
    D-->>O: A / AAAA / CNAME và TTL
    O-->>B: Địa chỉ IP
    Note over B,S: Chọn đường đi và thiết lập transport
    alt HTTP/1.1 hoặc HTTP/2
        B->>S: TCP SYN
        S-->>B: TCP SYN-ACK
        B->>S: TCP ACK
        B->>S: TLS ClientHello
        S-->>B: TLS handshake, certificate và Finished
        B->>S: TLS Finished
    else HTTP/3
        B->>S: QUIC Initial chứa TLS ClientHello
        S-->>B: QUIC Initial/Handshake và TLS response
        B->>S: QUIC Handshake hoàn tất
    end
    B->>S: HTTP request
    S-->>B: HTTP response
    B->>B: Parse HTML, tải CSS/JS/image và render
~~~

Sơ đồ mô tả một đường đi phổ biến, không phải mọi lần truy cập đều phải thực hiện tất cả bước. DNS có thể đã nằm trong cache; kết nối TCP/TLS có thể được tái sử dụng; Service Worker hoặc cache HTTP có thể trả nội dung mà không cần request mạng; HTTP/3 có thể dùng connection đã tồn tại hoặc 0-RTT trong điều kiện phù hợp.

## Bước 1 — Phân tích URL và chọn nguồn nội dung

URL ví dụ:

~~~text
https://www.example.com/catalog?id=42
~~~

| Thành phần | Giá trị | Ý nghĩa |
|---|---|---|
| Scheme | `https` | Dùng HTTP được bảo vệ bằng TLS |
| Hostname | `www.example.com` | Tên máy chủ cần phân giải |
| Port | Mặc định 443 | Cổng dịch vụ HTTPS |
| Path | `/catalog` | Tài nguyên được yêu cầu |
| Query | `id=42` | Tham số của request |

Trình duyệt trước hết phân tích cú pháp URL và chuẩn hóa những phần cần thiết. Scheme và port quyết định kiểu kết nối; hostname được dùng trong DNS và trong TLS SNI; path và query sẽ xuất hiện trong request target theo phiên bản HTTP.

### Trình duyệt có thể không cần đi ra mạng

Trước khi gửi request, trình duyệt có thể kiểm tra:

1. **HSTS:** nếu hostname có chính sách HTTP Strict Transport Security, trình duyệt có thể tự nâng cấp URL HTTP thành HTTPS.
2. **Service Worker:** nếu trang đã đăng ký Service Worker, handler `fetch` có thể trả response từ cache hoặc tạo response mà không đi tới server.
3. **HTTP cache:** response còn hạn theo `Cache-Control`, `Expires` hoặc quy tắc validator có thể được dùng lại.
4. **Kết nối sẵn có:** trình duyệt có thể dùng lại connection đã mở tới cùng origin hoặc connection được phép chia sẻ.
5. **DNS cache:** địa chỉ của hostname có thể đã được lưu trong cache của trình duyệt hoặc hệ điều hành.

Vì vậy, quan sát thấy trang hiển thị không có nghĩa là vừa xảy ra một DNS lookup, TCP handshake hay TLS handshake mới. Muốn biết request thực sự đi qua đâu, hãy xem Network panel trong Developer Tools và đối chiếu trạng thái cache, connection reuse và timing.

### Origin và authority

Origin trong mô hình web thường được xác định bởi bộ ba scheme, host và port. Hai URL cùng hostname nhưng khác scheme hoặc port có thể là origin khác nhau. HTTP/1.1 biểu diễn đích trong header `Host`; HTTP/2 và HTTP/3 dùng pseudo-header `:authority`.

Không nên nhầm hostname với địa chỉ IP. Hostname là tên logic dùng trong URL và xác thực danh tính dịch vụ; IP là địa chỉ để định tuyến gói tin. Một hostname có thể trả về nhiều IP, và nhiều hostname có thể cùng trỏ đến một IP của reverse proxy hoặc CDN.

## Bước 2 — DNS tìm địa chỉ IP

DNS (Domain Name System) là hệ thống phân tán ánh xạ tên miền sang dữ liệu tài nguyên. Với truy cập web, trình duyệt thường cần bản ghi địa chỉ IPv4 (`A`) hoặc IPv6 (`AAAA`) cho hostname. DNS còn có các loại bản ghi như `CNAME`, `NS`, `SOA`, `MX`, `TXT` và `HTTPS`/`SVCB`, phục vụ các mục đích khác nhau.

### Ai thực hiện truy vấn?

Luồng phổ biến:

1. Trình duyệt kiểm tra cache DNS của chính nó.
2. Nếu chưa có kết quả, chương trình yêu cầu resolver của hệ điều hành phân giải hostname.
3. Stub resolver của máy gửi truy vấn đến recursive resolver đã cấu hình, thường là resolver của mạng nội bộ, ISP hoặc dịch vụ DNS công cộng.
4. Recursive resolver kiểm tra cache của nó. Nếu không có dữ liệu còn hiệu lực, nó đi hỏi các DNS server có thẩm quyền theo cây tên miền.
5. Kết quả được trả về, có thể kèm CNAME và các địa chỉ A/AAAA.
6. Trình duyệt hoặc hệ điều hành có thể cache kết quả theo TTL.

Recursive resolver làm công việc truy vấn thay client và trả kết quả cuối cùng. Nó không nhất thiết hỏi root server mỗi lần: cache còn hạn giúp tránh lặp lại các bước.

### Recursive và iterative query

Một client thường gửi recursive query tới recursive resolver: client muốn resolver trả kết quả hoặc lỗi cuối cùng. Trong quá trình phân giải, resolver có thể thực hiện iterative query:

- Hỏi root server để biết nameserver của top-level domain, chẳng hạn `.com`.
- Hỏi TLD server để biết nameserver có thẩm quyền của `example.com`.
- Hỏi authoritative server để lấy bản ghi cho `www.example.com`.

Root server thường không trả địa chỉ IP cuối cùng của website. Nó trả referral chỉ đến nameserver tiếp theo trong cây phân cấp. TLD server cũng thường trả referral đến authoritative server của domain.

~~~mermaid
flowchart TD
    C[Browser / Stub Resolver] -->|Recursive query| R[Recursive Resolver]
    R -->|Cache miss: iterative query| Root[Root DNS]
    Root -->|Referral to .com| TLD[TLD DNS]
    TLD -->|Referral to example.com| Auth[Authoritative DNS]
    Auth -->|A / AAAA / CNAME| R
    R -->|Cached answer| C
~~~

### Các bản ghi thường gặp

| Loại | Dữ liệu | Vai trò |
|---|---|---|
| `A` | IPv4 address | Ánh xạ hostname sang IPv4 |
| `AAAA` | IPv6 address | Ánh xạ hostname sang IPv6 |
| `CNAME` | Tên canonical khác | Alias tới một hostname khác |
| `NS` | Nameserver | Chỉ ra DNS server có thẩm quyền cho zone |
| `SOA` | Thông tin zone | Serial, timers và thông tin quản trị zone |
| `MX` | Mail exchanger | Chỉ ra máy chủ nhận email |
| `TXT` | Text data | SPF, xác minh domain và dữ liệu văn bản khác |
| `HTTPS` / `SVCB` | Service parameters | Có thể công bố thông tin endpoint và tham số kết nối dịch vụ |

`CNAME` tạo chuỗi alias cần được resolver theo tiếp cho đến khi tìm được dữ liệu thích hợp. DNS có thể trả nhiều địa chỉ A/AAAA; client hoặc resolver lựa chọn và thử địa chỉ theo chính sách riêng. Không được giả định một hostname luôn có một IP duy nhất.

### TTL và cache

TTL (Time To Live) của bản ghi cho biết thời gian một câu trả lời có thể được cache theo quy tắc DNS. TTL không phải thời gian sống của máy chủ hoặc của connection. Khi TTL hết, resolver cần phân giải lại trước khi có thể tin cậy dùng câu trả lời đã hết hạn.

Cache có thể tồn tại ở nhiều nơi: trình duyệt, OS resolver, recursive resolver và thiết bị trung gian. Vì vậy, sau khi đổi DNS, các client có thể nhìn thấy kết quả khác nhau trong một khoảng thời gian. Negative caching có thể lưu câu trả lời âm tính như NXDOMAIN hoặc NODATA theo TTL âm tính, nên một tên miền vừa được tạo vẫn có thể chưa phân giải được ở một số resolver.

### UDP, TCP và DNS mã hóa

DNS truyền thống thường dùng UDP port 53 cho truy vấn thông thường. TCP port 53 cũng được dùng, ví dụ khi response bị truncate, dữ liệu lớn hoặc trong một số thao tác zone transfer. EDNS(0) mở rộng khả năng trao đổi tham số và kích thước payload UDP; nó không biến DNS thành một giao thức đáng tin cậy tuyệt đối.

Một số lựa chọn hiện đại:

- **DNS over TLS (DoT):** bảo vệ kênh DNS bằng TLS, thường dùng TCP port 853.
- **DNS over HTTPS (DoH):** mang thông điệp DNS bên trong HTTPS.
- **DNSSEC:** cung cấp cơ chế xác thực tính toàn vẹn và nguồn gốc dữ liệu DNS bằng chữ ký số; DNSSEC không mã hóa truy vấn và không che giấu hostname khỏi bên quan sát mạng.

DNSSEC và DoH giải quyết hai vấn đề khác nhau. DNSSEC giúp kiểm chứng dữ liệu DNS đã ký; DoH bảo vệ và gộp truy vấn DNS trong kênh HTTPS tới resolver. Dùng DoH không tự chứng minh câu trả lời đã được DNSSEC xác thực, trừ khi resolver và client thực hiện kiểm tra phù hợp.

### Thử quan sát DNS

Trên Linux, macOS hoặc môi trường có `dig`:

~~~bash
dig www.example.com A
dig www.example.com AAAA
dig www.example.com CNAME
dig +trace www.example.com
~~~

- Truy vấn A/AAAA xem các địa chỉ được trả về.
- Truy vấn CNAME kiểm tra hostname có alias hay không.
- `+trace` quan sát chuỗi phân giải từ root đến authoritative server; nó thực hiện truy vấn trực tiếp theo chuỗi, không nhất thiết mô phỏng đúng đường đi của resolver hệ điều hành đang dùng.

Trên Windows có thể dùng:

~~~powershell
Resolve-DnsName www.example.com -Type A
Resolve-DnsName www.example.com -Type AAAA
ipconfig /displaydns
~~~

Kết quả phụ thuộc DNS server, vị trí mạng, thời điểm và cache. Khi so sánh hai máy, hãy ghi lại resolver được hỏi và thời điểm truy vấn; hai câu trả lời khác nhau chưa chắc là lỗi vì CDN, địa lý, split-horizon DNS hoặc cân bằng tải có thể chủ động trả endpoint khác nhau.

## Bước 3 — Từ địa chỉ IP đến đường đi mạng

Sau DNS, client có thể có một hoặc nhiều địa chỉ IP cho hostname. Có IP đích không có nghĩa là máy đã biết địa chỉ MAC của server, cũng không có nghĩa là kết nối đã được mở. IP xác định địa chỉ ở lớp mạng; router quyết định chuyển gói tin theo bảng định tuyến.

### Chọn route và next hop

Hệ điều hành tra bảng định tuyến để chọn interface, source address và next hop phù hợp. Quy tắc định tuyến IP thường dùng longest-prefix match: route có prefix cụ thể nhất phù hợp với địa chỉ đích được ưu tiên, cùng với metric và chính sách định tuyến của hệ thống.

Nếu server nằm ngoài mạng cục bộ, máy thường gửi frame đến MAC của default gateway, không phải MAC của server từ xa. Router tiếp tục chuyển gói qua các hop tiếp theo cho đến mạng đích.

- Với IPv4, ARP thường được dùng để tìm MAC tương ứng với địa chỉ IPv4 của next hop trong mạng LAN.
- Với IPv6, Neighbor Discovery (NDP) dùng ICMPv6 để khám phá neighbor và router.
- ARP/NDP chỉ giải quyết địa chỉ ở link layer trên liên kết cục bộ; chúng không tìm MAC xuyên Internet.

~~~mermaid
flowchart LR
    H[Client] -->|Ethernet / Wi-Fi frame| G[Default Gateway]
    G --> R1[Router tiếp theo]
    R1 --> R2[Router trên Internet]
    R2 --> S[Server / CDN]
~~~

Các router trung gian không cần biết MAC của client ban đầu hay server ở mạng xa. Mỗi hop đóng gói gói IP vào frame phù hợp với liên kết kế tiếp; địa chỉ IP nguồn/đích thường được giữ nguyên end-to-end trừ khi có NAT hoặc proxy can thiệp, còn địa chỉ MAC thay đổi theo từng liên kết.

NAT ở mạng gia đình hoặc mạng doanh nghiệp có thể thay đổi địa chỉ IP/port nguồn khi gói đi qua gateway. NAT không phải là cơ chế định tuyến thay thế, cũng không phải tường lửa đầy đủ; thiết bị thường kết hợp NAT với state tracking và chính sách lọc.

### Quan sát route và interface

Trên Linux:

~~~bash
ip route
IP="$(dig +short www.example.com A | head -n1)"
ip route get "$IP"
ip addr
ip neigh
~~~

ip route get minh họa route mà kernel chọn cho một địa chỉ cụ thể. Thay IP ví dụ bằng địa chỉ vừa được DNS trả về khi thực hành. ip neigh cho thấy cache neighbor IPv4/IPv6 trên các interface; không kỳ vọng nó hiển thị MAC của một server ở Internet.

Trên Windows:

~~~powershell
route print
Get-NetRoute
Get-NetIPConfiguration
arp -a
~~~

tracert trên Windows hoặc traceroute trên Unix-like có thể giúp quan sát các hop trả lời probe. Một số router chặn hoặc giới hạn ICMP nên dấu * không đủ để kết luận gói TCP/HTTPS không thể đến đích.

## Bước 4 — Thiết lập transport: TCP hoặc QUIC

Khi đã chọn địa chỉ IP và route, trình duyệt mở socket tới endpoint. Với HTTPS trên TCP, port mặc định là 443. Nếu dùng HTTP/3, client thiết lập QUIC trên UDP; việc chọn HTTP/3 có thể dựa vào thông tin dịch vụ, cache/Alt-Svc hoặc chính sách của trình duyệt.

### TCP three-way handshake

TCP cung cấp luồng byte hai chiều tin cậy, có thứ tự. Trước khi trao đổi dữ liệu ứng dụng, hai phía thường thực hiện bắt tay ba bước:

1. Client gửi SYN với sequence number ban đầu.
2. Server phản hồi SYN-ACK, xác nhận SYN của client và công bố sequence number của server.
3. Client gửi ACK, xác nhận SYN của server.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq=x
    S-->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over C,S: TCP connection đã được thiết lập
~~~

Sau bắt tay, hai phía truyền byte stream. TCP phân đoạn dữ liệu thành segment, đánh số sequence, xác nhận bằng ACK và truyền lại khi phát hiện mất dữ liệu. TCP còn có:

- **Flow control:** receive window (rwnd) giúp bên nhận thông báo lượng dữ liệu nó có thể tiếp nhận, tránh tràn bộ đệm.
- **Congestion control:** congestion window (cwnd) giới hạn lượng dữ liệu đang bay trên mạng nhằm tránh gây quá tải đường truyền.
- **Retransmission:** truyền lại dữ liệu bị mất theo cơ chế timeout hoặc phát hiện mất gói.
- **In-order delivery:** ứng dụng đọc luồng byte theo thứ tự; mất một segment có thể làm dữ liệu phía sau phải chờ được ghép đủ (head-of-line blocking trong một TCP stream).

TCP không hiểu HTTP request hay URL. Nó chỉ cung cấp luồng byte cho lớp trên. Việc một TCP connection được thiết lập không chứng minh TLS thành công hoặc server sẽ trả HTTP 200.

### TCP socket, port và trạng thái

Một kết nối TCP được nhận diện bởi tổ hợp địa chỉ IP và port ở hai đầu, cùng protocol. Client thường dùng ephemeral port do hệ điều hành cấp; server lắng nghe trên port dịch vụ như 443.

Socket là giao diện hệ điều hành cung cấp cho tiến trình gửi và nhận dữ liệu. Dữ liệu đi qua kernel socket buffers, TCP/IP stack, driver và interface mạng. Các lần send() hoặc recv() không tương ứng một-một với một HTTP message hoặc một TCP segment; TCP là byte stream và có thể chia/gộp dữ liệu theo cách khác với ranh giới lời gọi ứng dụng.

Các trạng thái TCP như LISTEN, SYN-SENT, ESTABLISHED, FIN-WAIT và TIME-WAIT giúp mô tả vòng đời connection. TIME-WAIT là trạng thái bình thường trong quá trình đóng kết nối, không tự động biểu thị rò rỉ hay lỗi.

~~~bash
ss -tn
ss -tn state established
ss -lnt
~~~

Lệnh ss trên Linux quan sát socket TCP; tùy quyền và tùy chọn, có thể xem thêm tiến trình sở hữu socket. Trên Windows, Get-NetTCPConnection hoặc netstat -ano có thể hỗ trợ kiểm tra.

### HTTP/3 dùng QUIC thay cho TCP

HTTP/3 không chạy trên TCP. Nó chạy trên QUIC, một transport được xây dựng trên UDP nhưng tự cung cấp các chức năng cần cho kết nối tin cậy: stream, kiểm soát mất gói, flow control, congestion control, connection ID và mã hóa thông qua TLS 1.3 tích hợp.

| Đặc điểm | HTTP/1.1 hoặc HTTP/2 | HTTP/3 |
|---|---|---|
| Transport | TCP | QUIC trên UDP |
| Bảo mật | TLS bên dưới HTTP | TLS 1.3 tích hợp trong QUIC |
| Đơn vị ứng dụng | HTTP message hoặc HTTP/2 frame | HTTP/3 frame trên QUIC stream |
| Nhiều luồng | HTTP/2 multiplex nhiều stream trên một TCP connection | QUIC có các stream độc lập |
| Ảnh hưởng mất gói | TCP có thể chặn dữ liệu của mọi HTTP/2 stream trên cùng connection cho đến khi byte bị mất được phục hồi | Mất dữ liệu trên một QUIC stream thường không chặn việc giao dữ liệu đã sẵn sàng của stream khác |
| Di chuyển mạng | TCP connection gắn với tuple IP/port; thay đổi đường đi thường cần connection mới | Connection ID giúp QUIC có thể duy trì connection qua một số thay đổi địa chỉ mạng |

QUIC vẫn chịu ảnh hưởng congestion control và mất gói; nó không làm mạng không còn độ trễ. Các stream độc lập tránh một phần head-of-line blocking ở tầng transport, nhưng nếu ứng dụng có dependency giữa tài nguyên thì việc hiển thị trang vẫn có thể phải chờ.

UDP không tự cung cấp độ tin cậy, thứ tự hay congestion control. QUIC xây các cơ chế đó ở phía trên UDP. Không nên kết luận “UDP nhanh hơn TCP” chỉ từ tên giao thức; hiệu năng thực tế phụ thuộc RTT, mất gói, đường truyền, triển khai và cách ứng dụng dùng connection.

## Bước 5 — TLS xác thực máy chủ và bảo vệ kênh

Sau TCP handshake, với HTTPS trên TCP, trình duyệt bắt đầu TLS handshake. Với HTTP/3, các thông điệp TLS được mang trong QUIC handshake; không có TCP handshake trước đó.

TLS (Transport Layer Security) cung cấp ba thuộc tính chính:

- **Bảo mật nội dung (confidentiality):** mã hóa dữ liệu để bên trung gian không đọc được nội dung.
- **Toàn vẹn (integrity):** phát hiện dữ liệu bị sửa đổi trên đường truyền.
- **Xác thực (authentication):** trong web HTTPS thông thường, client xác thực danh tính server thông qua chứng chỉ và chuỗi tin cậy.

TLS không tự xác thực người dùng cuối với website. Việc đăng nhập, token, cookie và phân quyền là cơ chế ở lớp ứng dụng.

### TLS 1.3 handshake điển hình

Một full handshake TLS 1.3 thường có các bước:

1. Client gửi ClientHello, bao gồm phiên bản hỗ trợ, cipher suites, key share, SNI (hostname) và ALPN (giao thức ứng dụng mong muốn).
2. Server trả ServerHello, chọn tham số và key share. Hai bên có thể tính ra handshake traffic keys.
3. Server gửi các thông điệp đã được bảo vệ bằng khóa handshake, thường gồm EncryptedExtensions, Certificate, CertificateVerify và Finished.
4. Client kiểm tra chứng chỉ và chữ ký, xác minh hostname, sau đó xác minh Finished.
5. Client gửi Finished; hai phía có thể bắt đầu gửi dữ liệu ứng dụng đã mã hóa.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello (SNI, ALPN, key_share)
    S-->>C: ServerHello (selected key_share)
    Note over C,S: Hai bên tạo handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: Certificate + CertificateVerify
    S-->>C: Finished
    Note over C: Xác minh chain, hostname và chữ ký
    C->>S: Finished
    Note over C,S: Application data được bảo vệ bằng TLS
~~~

Đây là luồng phổ biến khi server xác thực bằng certificate. TLS 1.3 cũng hỗ trợ session resumption bằng PSK; khi dùng PSK, một số thông điệp certificate có thể không xuất hiện. 0-RTT early data có thể giảm độ trễ khi resume nhưng có rủi ro replay, nên chỉ phù hợp với thao tác được thiết kế an toàn khi bị phát lại.

### SNI và ALPN làm gì?

- **SNI (Server Name Indication):** cho server biết hostname client muốn truy cập trong ClientHello, giúp một IP phục vụ nhiều website và chọn chứng chỉ phù hợp. Trong cấu hình TLS thông thường, SNI có thể quan sát được trên đường truyền; ECH (Encrypted ClientHello), nếu được hỗ trợ và triển khai, có thể bảo vệ một phần thông tin ClientHello.
- **ALPN (Application-Layer Protocol Negotiation):** cho hai phía thương lượng giao thức ứng dụng chạy sau TLS, ví dụ h2 cho HTTP/2 hoặc http/1.1 cho HTTP/1.1. Với HTTP/3, ALPN là h3 trong ngữ cảnh QUIC/TLS.

ALPN không phải một request HTTP. Nó chọn protocol ứng dụng trước khi gửi HTTP message.

### Kiểm tra chứng chỉ

Trình duyệt không chỉ xem chứng chỉ có tồn tại hay không. Nó cần kiểm tra chuỗi chứng chỉ dẫn tới trust anchor được tin cậy, thời hạn hiệu lực, tên hostname trong Subject Alternative Name (SAN), chữ ký, mục đích sử dụng và các ràng buộc liên quan. Cách kiểm tra thu hồi chứng chỉ và chính sách cụ thể có thể khác giữa trình duyệt, hệ điều hành và môi trường.

Một số lỗi thường gặp:

- **Hostname mismatch:** chứng chỉ không chứa hostname đang truy cập trong SAN.
- **Expired / not yet valid:** chứng chỉ nằm ngoài khoảng thời gian hiệu lực hoặc đồng hồ hệ thống sai.
- **Unknown issuer:** thiếu intermediate certificate hoặc chuỗi không dẫn tới CA được tin cậy.
- **Untrusted root:** root CA không nằm trong trust store mà client sử dụng.
- **Clock skew:** thời gian trên thiết bị sai khiến kiểm tra validity thất bại.

Một certificate hợp lệ chứng minh endpoint kiểm soát khóa tương ứng với danh tính được chứng chỉ xác nhận theo chính sách tin cậy; nó không chứng minh nội dung website là an toàn, trung thực hoặc không có mã độc.

### Quan sát TLS

~~~bash
openssl s_client -connect www.example.com:443 -servername www.example.com -alpn h2 -showcerts
~~~

Lệnh trên mở kết nối TLS trên TCP, gửi SNI và đề nghị ALPN h2, rồi hiển thị thông tin certificate chain mà server gửi. Nó là công cụ chẩn đoán; kết quả cần được diễn giải theo trust store và tùy chọn xác minh đang dùng. Lệnh không mô phỏng đầy đủ mọi chính sách xác thực của trình duyệt.

Có thể xem phiên bản TLS và cipher suite đã thương lượng trong output. Nếu kết nối thất bại, phân biệt lỗi TCP (không tới được port), lỗi TLS (handshake/certificate), và lỗi HTTP (server đã trả status code).

### TLS termination ở CDN hoặc reverse proxy

Trong triển khai thực tế, TLS thường kết thúc tại CDN, load balancer hoặc reverse proxy chứ không nhất thiết tại tiến trình ứng dụng cuối cùng. Trình duyệt xác thực endpoint TLS mà nó kết nối; proxy có thể mở một kết nối TLS thứ hai tới backend hoặc dùng một kênh nội bộ khác.

Vì vậy, “trình duyệt dùng HTTPS” không tự chứng minh mọi hop bên trong hạ tầng đều được mã hóa end-to-end đến service cuối. Kiến trúc phải xác định rõ ranh giới tin cậy, TLS giữa proxy và backend, xác thực nội bộ và quyền truy cập dữ liệu sau khi TLS termination.

## Bước 6 — HTTP trao đổi request và response

Khi transport đã sẵn sàng và TLS handshake thành công (nếu dùng HTTPS), trình duyệt mới gửi HTTP request. HTTP là giao thức ứng dụng theo mô hình request/response; nó không tự quyết định đường đi IP hay cách TCP truyền segment.

### Một HTTP request gồm những gì?

Với HTTP/1.1, request có dạng văn bản:

~~~http
GET /catalog?id=42 HTTP/1.1
Host: www.example.com
Accept: text/html
Accept-Language: vi,en;q=0.8
User-Agent: ExampleBrowser/1.0
Cookie: session=...
~~~

Ví dụ chỉ minh họa cấu trúc; trình duyệt thật có thể gửi nhiều header hơn và không nhất thiết gửi cookie nếu chính sách cookie không cho phép.

Các thành phần:

- **Method:** hành động mong muốn, ví dụ GET, HEAD, POST, PUT, PATCH, DELETE.
- **Request target:** path và query trong origin-form thông thường.
- **Headers:** metadata như Host, Accept, Content-Type, Cookie, Authorization và cache directives.
- **Body:** dữ liệu gửi lên, thường gặp với POST hoặc PUT; GET không được thiết kế để dựa vào request body.

Method có ngữ nghĩa quan trọng. GET và HEAD được định nghĩa là safe; GET, HEAD, PUT và DELETE được định nghĩa là idempotent theo ngữ nghĩa HTTP, dù các side effect ngoài hợp đồng vẫn có thể xảy ra trong implementation sai. POST không mặc nhiên idempotent. Điều này ảnh hưởng cách client retry khi mất kết nối: không nên tự động gửi lại một thao tác tạo giao dịch nếu không có idempotency key hoặc cơ chế bảo vệ phù hợp.

### Response và status code

Một HTTP/1.1 response có dạng:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: max-age=60
Content-Length: 1250

<!doctype html>
<html lang="vi">
...
</html>
~~~

Status code thường được chia thành nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| 1xx | Thông tin / tiếp tục xử lý | 100 Continue |
| 2xx | Thành công | 200 OK, 201 Created, 204 No Content |
| 3xx | Chuyển hướng hoặc dùng cache | 301, 302, 304 Not Modified |
| 4xx | Vấn đề từ request hoặc quyền truy cập | 400, 401, 403, 404, 429 |
| 5xx | Server hoặc gateway không xử lý được | 500, 502, 503, 504 |

Không nên coi mọi status 3xx là lỗi hoặc mọi 4xx là server hỏng. Ví dụ, 401 thường yêu cầu xác thực; 403 cho biết server từ chối request; 404 biểu thị không tìm thấy tài nguyên theo cách server công bố; 429 có thể báo giới hạn tốc độ. 502 và 504 thường liên quan gateway/proxy không nhận được response hợp lệ hoặc kịp thời từ upstream.

### HTTP/1.1, HTTP/2 và HTTP/3

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Transport | TCP | TCP | QUIC trên UDP |
| Biểu diễn | Message dạng văn bản | Binary framing | Binary framing |
| Multiplexing | Thường nhiều request qua connection tuần tự; trình duyệt có thể mở nhiều connection | Nhiều stream đồng thời trên một TCP connection | Nhiều stream trên QUIC connection |
| Header compression | Không có cơ chế nén header chuyên biệt chung của giao thức | HPACK | QPACK |
| Head-of-line ở transport | TCP stream | Các stream HTTP/2 cùng chịu ảnh hưởng mất byte trên TCP connection | Stream độc lập giảm ảnh hưởng mất dữ liệu giữa các stream |
| TLS | Thường dùng HTTPS | Trên web, thường dùng TLS và ALPN h2 | TLS 1.3 là phần của QUIC; ALPN h3 |

HTTP/2 không chia thành một TCP connection cho mỗi request; nó multiplex nhiều stream trên một connection. Tuy nhiên, vì các stream vẫn nằm trên cùng một TCP byte stream, mất segment có thể khiến dữ liệu phía sau phải chờ TCP phục hồi byte bị mất. QUIC dùng stream transport độc lập nên tránh được dạng head-of-line blocking liên stream này, dù mất gói vẫn làm chậm stream chứa dữ liệu bị mất.

HTTP/2 và HTTP/3 không làm thay đổi ngữ nghĩa cơ bản của method, status code, header hay body của HTTP. Chúng thay đổi cách đóng khung và vận chuyển message.

### Cookie, cache và xác thực ở lớp HTTP

Một số header có ảnh hưởng lớn đến hành vi trình duyệt:

- Cookie gửi cookie phù hợp với domain/path và chính sách Secure, SameSite.
- Set-Cookie yêu cầu trình duyệt lưu cookie; thuộc tính HttpOnly ngăn JavaScript đọc cookie qua API document.cookie.
- Authorization mang thông tin xác thực theo scheme được hỗ trợ.
- Cache-Control quy định response có thể cache hay không và trong bao lâu.
- ETag là validator; client có thể gửi If-None-Match để hỏi tài nguyên có thay đổi không.
- Last-Modified và If-Modified-Since hỗ trợ kiểm tra thay đổi dựa trên thời gian.
- Content-Type mô tả media type; Content-Encoding mô tả cách mã hóa nội dung như gzip hoặc br.
- Location thường chỉ URL đích trong response redirect.

Ví dụ cache revalidation:

~~~http
GET /app.css HTTP/1.1
Host: www.example.com
If-None-Match: "asset-v17"
~~~

Nếu nội dung chưa đổi và validator còn phù hợp, server có thể trả 304 Not Modified không kèm representation body mới. Trình duyệt dùng bản cache đã lưu. 304 là một response hợp lệ trong cơ chế cache, không phải lỗi.

### CORS và Same-Origin Policy

Trình duyệt áp dụng Same-Origin Policy để giới hạn cách một trang script đọc tài nguyên từ origin khác. Cross-Origin Resource Sharing (CORS) là cơ chế server dùng response header để cho phép một số truy cập cross-origin.

CORS là chính sách thực thi ở phía trình duyệt, không phải bước bắt tay mạng và cũng không phải cơ chế xác thực người dùng. Một request có thể tới server, server có thể trả 200, nhưng JavaScript vẫn không được phép đọc response nếu CORS header không đáp ứng chính sách. Vì vậy, lỗi CORS trong console không đồng nghĩa DNS, TCP hoặc TLS thất bại.

## Bước 7 — Proxy, CDN, load balancer và backend

Trong kiến trúc hiện đại, địa chỉ IP mà DNS trả về thường là edge node, CDN hoặc load balancer thay vì máy chạy ứng dụng cuối cùng.

### Các thành phần trung gian

- **Forward proxy:** đại diện client đi truy cập tài nguyên bên ngoài; thường xuất hiện trong mạng doanh nghiệp.
- **Reverse proxy:** nhận request thay backend, có thể kết thúc TLS, định tuyến theo hostname/path, nén, cache hoặc áp dụng chính sách.
- **CDN (Content Delivery Network):** phân phối nội dung từ edge gần client hơn, giảm RTT và tải cho origin.
- **Load balancer:** chọn một backend trong nhóm theo health, thuật toán phân phối hoặc session affinity.
- **WAF:** kiểm tra request theo các quy tắc bảo vệ ứng dụng web.

Một request có thể đi qua nhiều lớp: Browser -> DNS/CDN edge -> WAF -> reverse proxy -> load balancer -> application service. Mỗi lớp có thể tạo log, timeout và mã lỗi riêng.

### Header khi đi qua proxy

Proxy có thể bổ sung Forwarded hoặc X-Forwarded-For để truyền thông tin địa chỉ client gốc; X-Forwarded-Proto thường biểu thị scheme mà client dùng. Backend chỉ nên tin các header này khi request đến từ proxy tin cậy đã cấu hình. Nếu chấp nhận header do client tự gửi, thông tin IP/scheme có thể bị giả mạo và dẫn tới lỗi audit hoặc chính sách bảo mật.

### Cache ở CDN và cache trình duyệt

Cache có thể tồn tại ở browser, reverse proxy, CDN và ứng dụng. Một response được cache ở edge có thể không chạm origin trong lần truy cập sau. Cache key thường dựa trên URL và có thể bị ảnh hưởng bởi header được khai báo trong Vary, cookie hoặc chính sách riêng.

Cấu hình cache sai có thể làm lộ dữ liệu cá nhân hoặc trả nội dung của người dùng này cho người dùng khác. Nội dung cá nhân hóa cần chính sách Cache-Control và cache key rõ ràng; không nên giả định mọi response đều an toàn để cache công khai.

## Bước 8 — Trình duyệt xử lý response và dựng trang

Khi nhận response HTML, trình duyệt có thể parse dữ liệu theo luồng và bắt đầu tải các tài nguyên tham chiếu:

1. Parser tạo DOM từ HTML.
2. Trình duyệt phát hiện CSS, JavaScript, image, font và các tài nguyên khác.
3. CSS được parse thành CSSOM; JavaScript có thể thực thi và thay đổi DOM/CSSOM.
4. Trình duyệt tính style, layout, paint và compositing để đưa nội dung lên màn hình.
5. Các request phụ có thể cần DNS, connection và TLS riêng nếu đi tới origin khác; connection pool và HTTP/2/HTTP/3 có thể tái sử dụng kết nối.

Không phải mọi tài nguyên đều chặn render như nhau. Script thường, script async/defer, stylesheet, font và preload có quy tắc tải khác nhau. Một trang có thể trả HTML 200 rất nhanh nhưng vẫn hiển thị chậm do JavaScript nặng, CSS chặn render, API phụ chậm hoặc ảnh lớn.

### Phân biệt các loại cache trong browser

| Nơi cache | Dữ liệu có thể lưu | Cách quan sát |
|---|---|---|
| DNS cache | Hostname và bản ghi DNS | DNS timing, resolver tools |
| HTTP memory/disk cache | Response theo cache policy | DevTools Network, Size/Transferred |
| Service Worker Cache Storage | Response do ứng dụng quản lý | Application panel, Service Worker |
| Connection pool | TCP/TLS hoặc QUIC connection còn dùng được | DevTools timing, connection reuse |
| CDN/reverse proxy cache | Response được edge hoặc proxy giữ | Header cache status nếu hệ thống cung cấp, server/CDN logs |

Xóa HTTP cache không nhất thiết xóa DNS cache hoặc Service Worker storage. Ngược lại, flush DNS không xóa response đã được lưu trong HTTP cache. Khi debug, cần xác định đang kiểm tra loại cache nào.

## Một trace thực hành: từ URL đến response

Giả sử cần kiểm tra URL https://www.example.com/catalog?id=42. Dùng hostname ví dụ để minh họa; thay bằng domain bạn được phép kiểm tra trong môi trường thực tế.

### 1. Ghi nhận DNS

~~~bash
dig +noall +answer www.example.com A
dig +noall +answer www.example.com AAAA
~~~

Ghi lại CNAME (nếu có), địa chỉ A/AAAA và TTL. Nếu không có câu trả lời, thử xác định resolver và hỏi recursive resolver cụ thể. Đừng vội quy kết website hỏng khi chỉ một resolver trả NXDOMAIN hoặc timeout.

### 2. Xác định route tới một IP đã phân giải

~~~bash
IP="$(dig +short www.example.com A | head -n1)"
ip route get "$IP"
~~~

Lệnh lấy một địa chỉ IPv4 hiện được DNS trả về rồi yêu cầu kernel chọn route cho địa chỉ đó. Nếu DNS chỉ trả IPv6, dùng địa chỉ AAAA và công cụ route phù hợp với IPv6. Kiểm tra interface, source address và gateway mà kernel chọn.

### 3. Quan sát kết nối và thương lượng HTTP

~~~bash
curl -v --http1.1 "https://www.example.com/catalog?id=42"
curl -v --http2 "https://www.example.com/catalog?id=42"
~~~

curl -v hiển thị nhiều thông tin về DNS, kết nối, TLS và HTTP. --http2 yêu cầu HTTP/2 nếu bản curl được build với hỗ trợ cần thiết và server thương lượng thành công; nếu không, kiểm tra capability của curl trước khi kết luận về server.

Nếu curl hỗ trợ HTTP/3:

~~~bash
curl -v --http3-only "https://www.example.com/catalog?id=42"
~~~

Không phải mọi bản curl đều hỗ trợ HTTP/3; mạng hoặc server cũng có thể không bật QUIC. HTTP/3 không dùng TCP, nên không thấy TCP SYN tới port 443 không có nghĩa là không có kết nối nếu client đang dùng QUIC/UDP.

### 4. Tách DNS khỏi phần kết nối

Trên Bash, có thể lấy một địa chỉ IPv4 rồi ép curl dùng địa chỉ đó nhưng vẫn giữ hostname cho Host/SNI:

~~~bash
IP="$(dig +short www.example.com A | head -n1)"
curl -v --resolve "www.example.com:443:$IP" \
  "https://www.example.com/catalog?id=42"
~~~

--resolve hữu ích để kiểm tra một IP cụ thể mà không thay URL hostname. Nó giúp so sánh các edge IP, nhưng cần nhớ IP có thể thay đổi theo DNS, vùng địa lý và thời điểm. Nếu ép một IP không phục vụ hostname đó, server có thể trả certificate hoặc nội dung khác.

### 5. Đo các mốc thời gian bằng curl

~~~bash
curl -sS -o /dev/null -w \
'http=%{http_version}
remote_ip=%{remote_ip}
dns=%{time_namelookup}
connect=%{time_connect}
tls=%{time_appconnect}
first_byte=%{time_starttransfer}
total=%{time_total}
' "https://www.example.com/catalog?id=42"
~~~

Các mốc trên là thời gian tích lũy tính từ lúc curl bắt đầu. time_connect thường phản ánh thời gian đến khi kết nối transport được thiết lập; time_appconnect phản ánh mốc hoàn tất handshake ứng dụng bảo mật như TLS khi có; time_starttransfer là thời điểm nhận byte đầu tiên của response. Chênh lệch giữa các mốc giúp định hướng tầng cần kiểm tra, nhưng không phải phép đo RTT thuần túy và còn phụ thuộc connection reuse, proxy, DNS cache, giao thức và cách curl được build.

### 6. Kiểm tra certificate và ALPN

~~~bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -alpn h2 -showcerts \
  -verify 5 -verify_hostname www.example.com -verify_return_error
~~~

Xác minh hostname, chain, thời hạn và ALPN đã chọn. Nếu server chỉ chọn http/1.1 hoặc không có ALPN, điều đó không nhất thiết làm HTTPS thất bại; client có thể dùng HTTP/1.1.

### 7. Quan sát gói tin

~~~bash
sudo tcpdump -ni any '(port 53 or tcp port 443 or udp port 443 or tcp port 853)'
~~~

Filter quan sát DNS truyền thống, HTTPS trên TCP và QUIC trên UDP. Cần quyền phù hợp để capture. Packet capture có thể cho biết thời điểm, địa chỉ, port, cờ TCP, retransmission và một số metadata; nội dung HTTP trong TLS không đọc được nếu không có cơ chế giải mã được cấu hình hợp lệ. Hãy tránh capture hoặc chia sẻ dữ liệu có chứa thông tin nhạy cảm nếu không có quyền.

### 8. Dùng Developer Tools

Mở DevTools -> Network, bật Preserve log khi cần theo dõi redirect, rồi tải lại trang. Quan sát:

- Request URL, method, status và response headers.
- Timing: Queueing/Stalled, DNS, Initial connection, SSL, Request sent, Waiting/TTFB và Content download (tên hiển thị tùy trình duyệt).
- Protocol hoặc cột Protocol để xem h2, h3 hay http/1.1.
- Remote address, cache status, Initiator và waterfall của tài nguyên phụ.
- Request có bị Service Worker xử lý, cache hit, redirect hay blocked bởi policy không.

DevTools là góc nhìn của browser; packet capture là góc nhìn của mạng; log reverse proxy/backend là góc nhìn server. Đối chiếu timestamp và request ID giữa các nguồn giúp khoanh vùng chính xác hơn.

## Đọc thời gian: request đang chờ ở đâu?

Với một truy cập HTTPS mới dùng TCP, một mô hình độ trễ đơn giản có thể viết:

\[
T_{\text{first byte}} \approx
T_{\text{DNS}} + T_{\text{TCP}} + T_{\text{TLS}} +
T_{\text{network RTT}} + T_{\text{server}}
\]

Trong mô hình không có cache và không tái sử dụng connection:

- DNS có thể cần nhiều lần trao đổi với resolver nếu cache miss.
- TCP handshake thường tốn khoảng một RTT giữa client và server.
- Full TLS 1.3 handshake trên TCP thường thêm khoảng một RTT sau TCP handshake.
- Sau khi gửi HTTP request, client cần chờ request tới server, server xử lý và byte đầu tiên quay về.
- Tài nguyên phụ, redirect và kết nối tới origin khác có thể tạo thêm các chặng.

Trong công thức, network RTT là thời gian truyền request tới endpoint và đưa byte đầu tiên của response trở lại; T_server biểu diễn queueing và xử lý phía server/upstream. Ranh giới đo thực tế phụ thuộc vị trí đặt proxy và công cụ quan sát.

Đây là mô hình định hướng, không phải công thức dự báo chính xác. DNS có thể chạy song song với một số công việc; TCP/TLS có thể được tái sử dụng; HTTP/3 kết hợp TLS handshake trong QUIC nên không có TCP handshake riêng; 0-RTT chỉ dùng được trong điều kiện session resumption và có rủi ro replay.

**TTFB (Time To First Byte)** là khoảng thời gian từ khi client bắt đầu một request đến khi nhận byte đầu tiên của response theo cách đo của công cụ. TTFB không đồng nghĩa với thời gian xử lý thuần của server: nó còn có DNS, kết nối, TLS, mạng hai chiều, proxy và queueing tùy tình huống. Để tách các yếu tố, hãy đọc từng mốc timing thay vì chỉ nhìn total.

### Ví dụ cách suy luận từ timing

| Quan sát | Giả thuyết nên kiểm tra |
|---|---|
| DNS time cao, connect/TLS bình thường sau khi có IP | Resolver chậm, cache miss, DNS timeout/retry hoặc đường tới resolver |
| DNS nhanh nhưng connect cao | Route, RTT, packet loss, firewall, server accept queue hoặc endpoint xa |
| Connect nhanh nhưng TLS cao | TLS handshake, certificate chain, CPU tại endpoint, proxy hoặc mất gói |
| TLS nhanh nhưng first byte cao | Queueing, backend xử lý chậm, cache miss ở CDN, database hoặc upstream |
| First byte nhanh nhưng total cao | Response body lớn, băng thông thấp, packet loss, tải tài nguyên phụ hoặc client xử lý/render chậm |
| Lần đầu chậm, lần sau nhanh | DNS/HTTP cache, TCP/TLS connection reuse, CDN warm cache hoặc session resumption |

Các giả thuyết không phải kết luận. Ví dụ, TTFB cao có thể do backend nhưng cũng có thể do proxy queue hoặc network latency; cần đối chiếu log server và timing ở client.

### Ví dụ tổng hợp: DNS nhanh nhưng trang vẫn có TTFB cao

Giả sử một lần đo mới không tái sử dụng connection cho kết quả minh họa sau:

| Mốc curl | Thời gian tích lũy |
|---|---:|
| time_namelookup | 0,012 s |
| time_connect | 0,048 s |
| time_appconnect | 0,118 s |
| time_starttransfer | 0,468 s |
| time_total | 0,628 s |

Các giá trị trong bảng là số liệu giả định để thực hành suy luận, không phải kết quả đo một website thật. Chênh lệch giữa các mốc lần lượt gợi ý khoảng 12 ms cho DNS, 36 ms thêm cho TCP, 70 ms thêm cho TLS, 350 ms từ khi TLS xong đến byte đầu tiên và 160 ms để nhận phần response còn lại.

Trong ví dụ này, DNS không phải nghi phạm đầu tiên vì thời gian phân giải nhỏ. Phần chờ sau TLS trước byte đầu tiên đáng chú ý hơn; cần đối chiếu log CDN/reverse proxy, thời gian chờ upstream, queue và xử lý ứng dụng. Nếu body lớn hoặc tốc độ tải thấp, chặng từ first byte đến total cũng cần được điều tra riêng. Không thể kết luận backend chậm chỉ từ curl; cần request ID và timestamp ở server để xác định thời gian được tiêu tốn ở đâu.

## Bảng chẩn đoán lỗi theo tầng

| Triệu chứng | Tầng có thể liên quan | Bằng chứng cần thu thập |
|---|---|---|
| NXDOMAIN | DNS | Tên truy vấn, resolver, CNAME chain, authoritative answer |
| SERVFAIL | DNS | DNSSEC validation, authoritative server, lỗi resolver hoặc zone |
| DNS timeout | DNS / mạng tới resolver | UDP/TCP 53, DoT/DoH, route và firewall |
| DNS trả IP khác giữa các mạng | DNS / CDN | TTL, resolver, split-horizon, vị trí và thời điểm |
| Không có route hoặc gateway sai | IP / routing | Route table, interface, source address, gateway |
| Neighbor resolution thất bại | Link layer | ARP/NDP, VLAN, Wi-Fi, gateway và neighbor cache |
| TCP timeout | Mạng / firewall / server | SYN có đi không, SYN-ACK có về không, route, ACL, listener |
| Connection refused | TCP endpoint | Có RST hay không, port có listener không, firewall reject |
| TLS handshake failure | TLS / endpoint | TLS version, cipher, SNI, ALPN, certificate và đồng hồ |
| Certificate hostname/issuer/expiry error | PKI / TLS | SAN, chain, trust store, thời gian hệ thống |
| HTTP 401/403/404/429 | HTTP / ứng dụng | Request headers, cookie/token, quyền, route và rate limit |
| HTTP 500/502/503/504 | Ứng dụng / proxy / upstream | Correlation ID, gateway log, upstream health và timeout |
| HTTP 200 nhưng JavaScript báo CORS | Browser policy / HTTP | Origin, preflight OPTIONS, Access-Control-Allow-* |
| HTML tải xong nhưng trang trắng | Browser runtime / frontend | Console, JS exception, CSP, asset và API phụ |
| Trang chỉ chậm ở lần đầu | Cache / connection | DNS cache, TLS resumption, connection reuse, CDN cache |
| HTTP/2 chậm khi có mất gói | TCP / HTTP/2 | TCP retransmission, RTT, packet loss và connection multiplexing |

### Phân biệt timeout và refused

- **Timeout:** client không nhận được phản hồi cần thiết trong khoảng thời gian chờ. Có thể SYN bị drop, route lỗi, server không phản hồi hoặc response bị mất.
- **Connection refused:** client nhận được từ chối kết nối, thường là TCP RST hoặc lỗi tương đương từ endpoint/firewall. Điều này thường cho thấy đường đi đã đưa được phản hồi về, nhưng port không chấp nhận connection hoặc chính sách chủ động reject.

Không thể chỉ nhìn thông báo chung của browser để biết chắc nguyên nhân. Hãy kiểm tra socket state, packet capture và log tại endpoint.

## Những tình huống tích hợp thường gây nhầm lẫn

### DNS đúng nhưng website vẫn không mở

DNS chỉ trả dữ liệu tên miền. Sau đó route có thể sai, gateway không reachable, port bị firewall chặn, TCP không hoàn tất, TLS không xác thực được hoặc server không có listener. DNS thành công chỉ xác nhận một chặng của hành trình.

### Ping thất bại nhưng HTTPS vẫn hoạt động

Ping thường dùng ICMP Echo. Firewall hoặc server có thể chặn ICMP trong khi vẫn cho phép TCP/443 hoặc UDP/443. Vì vậy, ping không phải phép thử đầy đủ cho HTTPS. Ngược lại, ping thành công cũng không chứng minh port 443 đang mở.

### TCP thành công nhưng HTTPS lỗi

TCP handshake chỉ xác nhận có thể thiết lập transport tới endpoint. TLS vẫn có thể thất bại vì SNI, phiên bản TLS, cipher, certificate chain, hostname, thời gian hệ thống hoặc proxy can thiệp.

### TLS thành công nhưng HTTP trả 403

Kênh đã được bảo vệ và server endpoint đã được xác thực, nhưng ứng dụng hoặc WAF từ chối request. Hãy kiểm tra identity, cookie, token, quyền, IP policy, CSRF và rule của WAF; không cần bắt đầu bằng việc đổi DNS.

### Server trả 200 nhưng browser không hiển thị

Có thể response là HTML shell cần JavaScript; script bị lỗi, CSP chặn, API phụ bị CORS, tài nguyên tĩnh không tải được hoặc DOM/CSS gây lỗi render. Mã 200 của document không chứng minh mọi request con đều thành công.

### IPv6 có DNS record nhưng kết nối bị treo

Một hostname có thể trả cả A và AAAA. Client có thể thử IPv6 và IPv4 theo Happy Eyeballs để tránh chờ quá lâu khi một đường không hoạt động. Nếu IPv6 route hoặc firewall lỗi, hãy kiểm tra riêng từng địa chỉ và so sánh với IPv4; đừng kết luận DNS record AAAA sai chỉ vì một mạng không có IPv6 connectivity.

## Checklist lần theo một truy cập web

Khi điều tra sự cố, đi theo thứ tự và lưu lại timestamp:

1. **URL:** scheme, hostname, port, path, redirect và origin có đúng không?
2. **Browser/cache:** có Service Worker, HTTP cache, HSTS hoặc connection reuse không?
3. **DNS:** resolver nào được dùng, A/AAAA/CNAME trả gì, TTL bao lâu, có DNSSEC/DoH/DoT không?
4. **Routing:** kernel chọn interface, source IP và gateway nào? Next hop có được phân giải ARP/NDP không?
5. **Transport:** TCP handshake hay QUIC? Port, timeout, retransmission, flow control và congestion có vấn đề không?
6. **TLS:** SNI, ALPN, phiên bản, certificate chain, SAN, validity và trust store có hợp lệ không?
7. **HTTP:** method, request headers, cookie/auth, status, redirect, cache và response headers là gì?
8. **Proxy/backend:** TLS kết thúc ở đâu? CDN cache hit hay miss? Upstream nào xử lý? Có request ID để đối chiếu log không?
9. **Browser rendering:** HTML, CSS, JavaScript, font, image và API phụ có tải/thi hành thành công không?
10. **So sánh:** thử cùng hostname từ mạng khác, IP khác hoặc giao thức HTTP khác; thay đổi từng yếu tố một để xác định nguyên nhân.

Một báo cáo điều tra tốt nên ghi URL đã ẩn thông tin nhạy cảm, thời điểm, mạng/vị trí kiểm thử, resolver, IP đích, protocol, status code, các mốc timing và request/correlation ID. Không đưa cookie, Authorization header, session token hoặc dữ liệu cá nhân vào log chia sẻ.

## Kết luận: tư duy xuyên tầng

Một lần mở trang web là kết quả phối hợp của nhiều thành phần, không phải một thao tác đơn lẻ. DNS tìm endpoint theo tên; routing và link layer đưa packet tới next hop; TCP hoặc QUIC tạo transport; TLS xác thực và bảo vệ kênh; HTTP trao đổi request/response; proxy/CDN có thể định tuyến và cache; browser cuối cùng mới parse và render nội dung.

Khi sự cố xảy ra, hãy xác định **bước cuối cùng đã thành công** và **bằng chứng đầu tiên cho thấy bước tiếp theo thất bại**. DNS trả lời được nhưng TCP timeout là câu chuyện khác với TCP kết nối được nhưng certificate sai; TLS thành công nhưng HTTP 403 lại khác với HTTP 200 nhưng JavaScript lỗi. Cách lần theo từng tầng giúp giảm phỏng đoán, thu thập đúng log và tìm đúng thành phần chịu trách nhiệm.

Đây là năng lực thực hành tích hợp của COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS: kết nối cơ chế hệ điều hành, mạng, bảo mật và giao thức ứng dụng để giải thích hành vi quan sát được của một hệ thống thực.


