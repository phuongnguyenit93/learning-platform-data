# Địa chỉ, cổng và bước phân giải tên trước khi kết nối

## Mục tiêu học tập

Trong chương **Mạng** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt tên máy chủ, địa chỉ IP, cổng và giao thức vận chuyển khi xác định một dịch vụ mạng.
2. Giải thích endpoint và vai trò của địa chỉ nguồn/đích trong một luồng giao tiếp.
3. Mô tả quá trình phân giải tên DNS từ tên miền tới một hoặc nhiều địa chỉ IP.
4. Hiểu cache DNS, TTL, các bản ghi A, AAAA, CNAME và những yếu tố làm kết quả phân giải thay đổi.
5. Phân biệt bind, listen và connect; hiểu cách client chọn địa chỉ và cổng nguồn.
6. Mô tả các bước thường diễn ra trước và trong khi thiết lập kết nối TCP, UDP hoặc QUIC.
7. Chẩn đoán lỗi phân giải tên, định tuyến, cổng, firewall, proxy và lựa chọn địa chỉ.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình cụ thể. Bài mô tả các khái niệm mạng phổ biến ở tầng ứng dụng, vận chuyển và IP. API và thứ tự chi tiết có thể khác theo hệ điều hành, resolver, thư viện mạng, cấu hình mạng và giao thức.

## 1. Trước khi kết nối, chương trình cần biết điều gì?

Khi một ứng dụng muốn liên lạc với dịch vụ từ xa, nó thường bắt đầu từ thông tin dễ đọc như:

~~~text
https://api.example.test:443/v1/items
~~~

Từ địa chỉ dạng URL này, chương trình cần xác định nhiều thành phần:

- **Tên máy chủ (hostname):** api.example.test.
- **Cổng (port):** 443; nếu URL không ghi cổng, ứng dụng có thể dùng cổng mặc định của scheme.
- **Giao thức ứng dụng:** HTTPS trong ví dụ.
- **Địa chỉ IP:** một hoặc nhiều địa chỉ mà hostname được phân giải thành.
- **Giao thức vận chuyển:** thường là TCP cho HTTPS truyền thống; HTTP/3 dùng QUIC trên UDP.
- **Thông tin định tuyến và chính sách:** interface, route, proxy, firewall, VPN và cấu hình khác có thể ảnh hưởng đường đi.

Tên máy chủ giúp con người và ứng dụng định danh dịch vụ. Địa chỉ IP giúp tầng mạng định tuyến gói tin. Cổng giúp tầng vận chuyển phân phối dữ liệu tới socket hoặc dịch vụ phù hợp trên máy đích.

**DNS phân giải tên thành địa chỉ; DNS không tự thiết lập kết nối.** Sau khi có địa chỉ, ứng dụng hoặc thư viện mạng vẫn phải chọn địa chỉ, tạo socket, kết nối và xử lý các bước bảo mật/giao thức tiếp theo.

## 2. Tên máy chủ và địa chỉ IP

### Tên máy chủ

Hostname là tên dùng để định danh một máy hoặc endpoint dịch vụ trong một namespace. Ví dụ:

- www.example.test
- api.internal.example.test
- database.service.local

Một hostname có thể phân giải thành nhiều địa chỉ IP. Nhiều hostname cũng có thể cùng trỏ tới một địa chỉ IP, chẳng hạn nhiều website được phục vụ bởi một reverse proxy hoặc load balancer.

Hostname không nhất thiết tương ứng một máy vật lý duy nhất. Phía sau một tên có thể là cụm máy chủ, CDN, anycast service hoặc hạ tầng thay đổi theo vị trí và thời điểm truy vấn.

### Địa chỉ IP

Địa chỉ IP là địa chỉ ở tầng Internet Protocol, được dùng để chuyển gói tin giữa các mạng. Hai phiên bản phổ biến:

| Loại | Kích thước | Ví dụ minh họa | Ghi chú |
| --- | --- | --- | --- |
| **IPv4** | 32 bit | 192.0.2.25 | Viết thành bốn nhóm số thập phân |
| **IPv6** | 128 bit | 2001:db8::25 | Viết theo các nhóm hệ thập lục phân |

Địa chỉ trong ví dụ tài liệu như 192.0.2.0/24 và 2001:db8::/32 được dành cho mục đích minh họa, không phải địa chỉ máy chủ công cộng để kết nối.

### Một số nhóm địa chỉ cần nhận biết

| Nhóm | Ý nghĩa | Ví dụ/ghi chú |
| --- | --- | --- |
| **Loopback** | Máy tự gửi dữ liệu cho chính nó | IPv4 thường dùng 127.0.0.1; IPv6 dùng ::1 |
| **Unspecified** | Địa chỉ chưa chỉ định một interface/đích cụ thể | IPv4 0.0.0.0; IPv6 :: |
| **Private / unique-local** | Dùng trong phạm vi mạng riêng theo quy tắc từng phiên bản | Không được định tuyến công khai như địa chỉ Internet thông thường |
| **Link-local** | Dùng trên một liên kết mạng cục bộ | IPv4 thường thuộc 169.254.0.0/16; IPv6 bắt đầu bằng fe80::/10 |
| **Multicast** | Gửi tới một nhóm người nhận | IPv4 224.0.0.0/4; IPv6 ff00::/8 |
| **Public unicast** | Địa chỉ định tuyến công khai theo chính sách Internet | Vẫn có thể bị firewall hoặc route chặn |

Địa chỉ 0.0.0.0 khi dùng trong thao tác bind thường có nghĩa lắng nghe trên mọi IPv4 interface phù hợp. Nó không phải địa chỉ đích thông thường để client kết nối tới một máy chủ. Tương tự, :: thường là wildcard IPv6 trong ngữ cảnh bind.

Loopback chỉ dùng để liên lạc trong chính máy đó. Kết nối tới 127.0.0.1 từ một máy khác không có nghĩa là kết nối tới loopback của máy chủ từ xa; mỗi máy có loopback riêng.

## 3. Cổng và giao thức vận chuyển

Địa chỉ IP cho biết gói tin hướng tới interface/host nào ở tầng mạng. **Port** giúp giao thức vận chuyển xác định socket hoặc dịch vụ nào nhận dữ liệu trên máy đó.

Port TCP và UDP có không gian số 16 bit, từ 0 đến 65535. Ý nghĩa thực tế phụ thuộc giao thức vận chuyển:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **TCP port** | Cổng trong không gian TCP |
| **UDP port** | Cổng trong không gian UDP |
| **Local port** | Cổng phía máy đang chạy socket |
| **Remote port** | Cổng phía peer |
| **Listening port** | Cổng mà socket server đang chờ kết nối/nhận dữ liệu |
| **Ephemeral port** | Cổng tạm thời thường được hệ điều hành cấp cho phía client |

TCP port 443 và UDP port 443 là hai endpoint vận chuyển khác nhau. Một dịch vụ có thể dùng cùng số cổng cho TCP và UDP nếu cấu hình cho phép; số cổng giống nhau không làm hai giao thức trở thành một.

### Các nhóm cổng

- **System/well-known ports:** nhóm cổng thấp được dành hoặc đăng ký cho các dịch vụ phổ biến theo quy ước IANA và chính sách hệ thống.
- **Registered ports:** các cổng được đăng ký cho ứng dụng/dịch vụ cụ thể.
- **Dynamic/private/ephemeral ports:** thường được dùng cho kết nối tạm thời phía client hoặc ứng dụng riêng.

Ranh giới và dải ephemeral thực tế phụ thuộc quy ước đăng ký và cấu hình hệ điều hành. Không nên hard-code một dải cổng nguồn cho mọi nền tảng.

Một số ví dụ thường gặp:

| Dịch vụ | Cổng thường dùng | Giao thức |
| --- | --- | --- |
| DNS | 53 | UDP và TCP |
| HTTP | 80 | TCP phổ biến; các biến thể/giao thức khác có thể khác |
| HTTPS truyền thống | 443 | TCP |
| QUIC / HTTP/3 | 443 thường gặp | UDP |
| SSH | 22 | TCP |

Các cổng này là quy ước phổ biến, không bảo đảm mọi máy chủ đều dùng đúng cổng mặc định.

## 4. Endpoint là gì?

Một **endpoint mạng** là một điểm giao tiếp được xác định bởi thông tin địa chỉ và giao thức cần thiết. Trong trường hợp socket IP, cách mô tả phổ biến là:

~~~text
transport protocol + IP address + port
~~~

Ví dụ:

~~~text
TCP, 203.0.113.10, port 443
UDP, 203.0.113.10, port 443
~~~

Hai endpoint trên khác nhau vì giao thức vận chuyển khác nhau.

### Một kết nối TCP được nhận diện bằng bộ thông tin nào?

Một kết nối TCP thường được phân biệt bằng bộ bốn:

~~~text
source IP
source port
destination IP
destination port
~~~

Giao thức TCP là ngữ cảnh của bộ bốn này. Vì thế, một máy client có thể mở nhiều kết nối tới cùng IP và cổng máy chủ bằng cách dùng các cổng nguồn khác nhau.

Trong thực tế, network namespace, interface, NAT, proxy và các lớp tunnel có thể làm cách nhìn về endpoint phức tạp hơn. Bộ bốn trên là mô hình cơ bản hữu ích để hiểu socket TCP.

### Địa chỉ trong IPv6 và URL

Khi viết địa chỉ IPv6 kèm port trong cú pháp endpoint hoặc URL, địa chỉ thường được đặt trong dấu ngoặc vuông để phân biệt dấu hai chấm của IPv6 với dấu phân cách port.

~~~text
https://[2001:db8::25]:443/
~~~

Nếu bỏ ngoặc, parser có thể không xác định được phần nào là địa chỉ và phần nào là cổng.

## 5. Phân giải tên là gì?

**Name resolution** là quá trình chuyển một tên mà ứng dụng sử dụng thành thông tin địa chỉ hoặc định danh mà hệ thống có thể dùng để tiếp tục giao tiếp.

Với hostname Internet, DNS là cơ chế phổ biến. Nhưng name resolution của hệ điều hành có thể kết hợp nhiều nguồn:

- Cache của ứng dụng hoặc thư viện.
- File hosts cục bộ.
- Cấu hình resolver và search domain.
- DNS resolver của mạng hoặc tổ chức.
- Cơ chế phân giải cục bộ như mDNS trong một số mạng.
- Cơ chế service discovery riêng của nền tảng.

Do đó, một lời gọi tra cứu tên ở cấp hệ điều hành không nhất thiết gửi truy vấn DNS ra mạng trong mọi trường hợp.

### Phân giải tên không phải kết nối

~~~mermaid
flowchart TD
    A["Ứng dụng có hostname"] --> B["Name resolution"]
    B --> C["Một hoặc nhiều IP"]
    C --> D["Chọn địa chỉ và route"]
    D --> E["Tạo socket và connect"]
    E --> F["Thiết lập transport"]
    F --> G["TLS / giao thức ứng dụng nếu cần"]
~~~

DNS có thể trả về địa chỉ hợp lệ nhưng kết nối vẫn thất bại do route, firewall, server down, port đóng, proxy hoặc lỗi TLS.

## 6. DNS hoạt động ở mức khái niệm

DNS là hệ thống tên miền phân cấp và phân tán. Một resolver có thể tìm câu trả lời bằng cache hoặc truy vấn các máy chủ DNS theo cấu trúc phân cấp.

Các vai trò thường gặp:

- **Stub resolver:** thành phần trên máy người dùng/ứng dụng gửi yêu cầu phân giải tới resolver được cấu hình.
- **Recursive resolver:** nhận yêu cầu thay mặt client và tìm câu trả lời, thường tận dụng cache.
- **Root name server:** chỉ ra máy chủ quản lý vùng tên cấp cao tiếp theo.
- **TLD name server:** chỉ ra máy chủ có thẩm quyền cho domain cụ thể.
- **Authoritative name server:** cung cấp dữ liệu DNS có thẩm quyền cho zone của nó.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng / stub resolver
    participant R as Recursive resolver
    participant Root as Root DNS
    participant TLD as TLD DNS
    participant Auth as Authoritative DNS
    A->>R: Tra cứu api.example.test
    R->>Root: Hỏi máy chủ quản lý .test
    Root-->>R: Referral tới TLD server
    R->>TLD: Hỏi máy chủ example.test
    TLD-->>R: Referral tới authoritative server
    R->>Auth: Hỏi bản ghi của api.example.test
    Auth-->>R: Trả lời A/AAAA hoặc CNAME
    R-->>A: Trả kết quả và TTL
~~~

Sơ đồ minh họa một lần recursive lookup khi cache chưa có dữ liệu. Trong thực tế, root/TLD/authoritative có thể đã được cache; DNS có thể dùng delegation, CNAME chain, DNSSEC và nhiều tối ưu khác. Client thường chỉ hỏi recursive resolver chứ không tự lần lượt liên hệ từng tầng.

## 7. Những bản ghi DNS thường gặp

| Record | Chức năng | Ví dụ ý nghĩa |
| --- | --- | --- |
| **A** | Ánh xạ hostname tới địa chỉ IPv4 | api.example.test → 192.0.2.25 |
| **AAAA** | Ánh xạ hostname tới địa chỉ IPv6 | api.example.test → 2001:db8::25 |
| **CNAME** | Bí danh trỏ tới một tên canonical khác | www.example.test → edge.example.test |
| **NS** | Chỉ ra name server có thẩm quyền cho zone | Zone được phục vụ bởi các NS được khai báo |
| **MX** | Chỉ ra máy chủ nhận email cho domain | Mail exchanger |
| **TXT** | Chứa dữ liệu văn bản theo mục đích của ứng dụng/chính sách | SPF, xác minh domain hoặc metadata |
| **SRV** | Công bố host/port cho một dịch vụ theo tên dịch vụ và transport | Service discovery trong các hệ thống hỗ trợ |
| **PTR** | Tra cứu ngược từ địa chỉ sang tên theo reverse DNS | IP → hostname được khai báo |

Ứng dụng thông thường khi kết nối hostname có thể cần A và AAAA. CNAME không chứa địa chỉ cuối cùng; resolver tiếp tục theo tên đích để lấy record phù hợp.

SRV không tự động được mọi API kết nối sử dụng. Ứng dụng hoặc giao thức phải biết cách tra cứu và diễn giải record này.

### Một hostname có thể có nhiều câu trả lời

Một hostname có thể trả về:

- Nhiều địa chỉ IPv4.
- Nhiều địa chỉ IPv6.
- Cả A và AAAA.
- Các địa chỉ khác nhau theo vị trí, resolver, thời điểm hoặc chính sách DNS.

Điều này hỗ trợ phân tải, dự phòng, CDN và triển khai dual-stack. Nhưng ứng dụng vẫn cần chọn địa chỉ và xử lý khi một địa chỉ không kết nối được.

## 8. DNS cache và TTL

Resolver thường cache câu trả lời DNS để giảm độ trễ và số truy vấn. **TTL (time to live)** chỉ thời gian một bản ghi có thể được cache theo giá trị do DNS công bố, trước khi cần làm mới theo chính sách resolver.

Cache có thể tồn tại ở nhiều nơi:

- Ứng dụng hoặc thư viện HTTP.
- Stub resolver hoặc dịch vụ DNS cục bộ.
- Recursive resolver của mạng.
- DNS forwarder hoặc hạ tầng trung gian.

Vì vậy, thay đổi DNS không nhất thiết được mọi client nhìn thấy ngay lập tức. Client có thể còn giữ kết quả cũ cho tới khi TTL hết hoặc cache được làm mới; một số ứng dụng còn có chính sách cache riêng.

### Negative caching

Resolver cũng có thể cache câu trả lời phủ định như tên không tồn tại (NXDOMAIN) hoặc không có dữ liệu cho loại record được hỏi (NODATA), theo TTL và quy tắc liên quan. Vì thế, sau khi vừa tạo một record, một số client vẫn có thể nhận kết quả âm đã cache trong một khoảng thời gian.

### TTL không phải thời hạn sống của máy chủ

TTL của DNS không cho biết server sẽ tồn tại trong bao lâu, cũng không bảo đảm địa chỉ vẫn hoạt động trong suốt TTL. Nó là hướng dẫn cache cho dữ liệu DNS; kết nối tới IP vẫn có thể thất bại bất cứ lúc nào.

## 9. DNS có thể thay đổi theo môi trường

Cùng một hostname có thể cho kết quả khác nhau vì:

- Split-horizon DNS: mạng nội bộ và Internet công cộng trả các địa chỉ khác nhau.
- VPN: thay đổi resolver, search domain hoặc route.
- GeoDNS/CDN: trả địa chỉ gần client hoặc theo vị trí resolver.
- Load balancing: trả một tập địa chỉ hoặc thay đổi thứ tự.
- Hosts file: ghi đè kết quả DNS theo cấu hình hệ thống.
- Search suffix: tên ngắn có thể được nối thêm domain tìm kiếm.
- Cache: kết quả cũ vẫn còn hiệu lực theo chính sách cache.

Ví dụ, api.internal.example.test có thể chỉ phân giải trong mạng công ty hoặc khi VPN đang bật. Việc tên không phân giải được ngoài mạng đó không nhất thiết là DNS công cộng bị lỗi.

### DNSSEC, DoT và DoH

Ba khái niệm này giải quyết các vấn đề khác nhau:

- **DNSSEC:** cho phép xác minh tính xác thực và toàn vẹn của dữ liệu DNS theo chuỗi tin cậy; không mã hóa nội dung truy vấn.
- **DNS over TLS (DoT):** truyền truy vấn DNS qua kết nối TLS tới resolver, giúp bảo vệ kênh giữa client và resolver.
- **DNS over HTTPS (DoH):** gửi truy vấn DNS qua HTTPS tới resolver.

DoT/DoH bảo vệ kênh truyền tới resolver nhưng không tự chứng minh câu trả lời DNS có nguồn gốc đúng theo DNSSEC. DNSSEC xác thực dữ liệu nhưng không che giấu truy vấn. Các cơ chế này có thể được dùng kết hợp.

## 10. Từ hostname tới địa chỉ: ứng dụng cần làm gì?

Một thư viện mạng thường thực hiện các bước khái niệm:

1. Phân tích URL hoặc cấu hình endpoint.
2. Xác định hostname, port, scheme và transport phù hợp.
3. Gọi name resolver để lấy một hoặc nhiều địa chỉ.
4. Lọc hoặc sắp xếp địa chỉ theo chính sách IPv4/IPv6, route và khả năng hỗ trợ.
5. Tạo socket với họ địa chỉ và giao thức vận chuyển tương ứng.
6. Bind địa chỉ/cổng nguồn nếu ứng dụng yêu cầu; nếu không, OS thường chọn cổng nguồn phù hợp khi kết nối.
7. Thực hiện connect hoặc khởi tạo giao tiếp không kết nối tùy transport.
8. Thực hiện TLS hoặc thiết lập bảo mật khác nếu giao thức yêu cầu.
9. Trao đổi dữ liệu theo giao thức ứng dụng.

Không phải mọi ứng dụng đều tự viết các bước này. Thư viện HTTP, database driver hoặc runtime networking có thể thực hiện phần lớn công việc.

## 11. Bind, listen và connect

Ba thao tác socket thường gặp:

| Thao tác | Vai trò | Bên thường dùng |
| --- | --- | --- |
| **bind** | Gắn socket với địa chỉ/cổng local cụ thể hoặc wildcard | Server; đôi khi client muốn chọn interface/cổng nguồn |
| **listen** | Đưa socket TCP đã bind vào trạng thái chờ kết nối đến | TCP server |
| **connect** | Yêu cầu thiết lập kết nối tới endpoint từ xa hoặc đặt peer mặc định cho socket datagram theo API | Client |

### Server TCP

~~~text
Tạo socket
    -> bind(local address, port)
    -> listen()
    -> accept() khi có kết nối đến
    -> đọc/ghi dữ liệu
~~~

Server thường bind một cổng cố định để client biết nơi kết nối. Bind vào wildcard address có thể cho phép nhận kết nối qua nhiều interface phù hợp; bind vào một IP cụ thể giới hạn interface/địa chỉ nhận.

### Client TCP

~~~text
Phân giải hostname
    -> chọn remote IP
    -> tạo socket
    -> bind local endpoint nếu cần
    -> connect(remote IP, remote port)
    -> trao đổi dữ liệu
~~~

Nếu ứng dụng không bind local port, hệ điều hành thường tự chọn địa chỉ nguồn và ephemeral port phù hợp với route và cấu hình mạng.

## 12. TCP: thiết lập kết nối sau khi đã có địa chỉ

Sau khi client có remote IP và port, TCP cần thiết lập kết nối. Mô hình phổ biến là three-way handshake:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: Kết nối TCP được thiết lập
~~~

Handshake xác lập trạng thái kết nối và các tham số TCP cần thiết. Nó không đồng nghĩa ứng dụng đã hoàn tất xác thực, TLS handshake hoặc trao đổi dữ liệu nghiệp vụ.

Với HTTPS truyền thống, sau TCP handshake thường có TLS handshake trước khi trao đổi HTTP được bảo vệ. HTTP/3 dùng QUIC trên UDP và tích hợp thiết lập bảo mật theo giao thức QUIC; không đi qua TCP handshake.

### Kết nối có thể thất bại ở nhiều bước

- DNS không tìm được địa chỉ.
- Không có route tới địa chỉ đích.
- Firewall hoặc security group chặn gói.
- Không có server lắng nghe trên cổng.
- Server từ chối hoặc quá tải.
- TCP handshake timeout hoặc bị reset.
- TLS certificate, hostname validation hoặc handshake thất bại.
- Giao thức ứng dụng không tương thích.

Chỉ biết “connect failed” chưa đủ để kết luận DNS sai. Cần xác định bước nào thất bại.

## 13. UDP và QUIC: không phải kết nối TCP

UDP không thiết lập kết nối bằng handshake như TCP. Ứng dụng có thể gửi datagram tới địa chỉ và port đích; việc gọi connect trên UDP socket thường chỉ đặt peer mặc định và bộ lọc địa chỉ cho thao tác gửi/nhận của socket, không thực hiện handshake UDP với server.

UDP không tự bảo đảm:

- Gói tin tới đích.
- Gói tới đúng thứ tự gửi.
- Không có gói trùng.
- Có kiểm soát tắc nghẽn hoặc truyền lại ở tầng UDP.

Ứng dụng hoặc giao thức chạy phía trên phải tự xử lý các yêu cầu đó nếu cần.

**QUIC** là giao thức vận chuyển chạy trên UDP, cung cấp các cơ chế như thiết lập kết nối, mã hóa, stream và kiểm soát tắc nghẽn ở tầng QUIC. HTTP/3 dùng QUIC. Vì vậy, port UDP 443 có thể phục vụ HTTP/3 trong khi TCP 443 phục vụ HTTPS truyền thống trên cùng hostname.

## 14. Chọn giữa IPv4 và IPv6

Nếu resolver trả về cả A và AAAA, ứng dụng phải quyết định thứ tự thử địa chỉ. Một số hệ thống ưu tiên IPv6, một số dùng chính sách địa chỉ của OS hoặc thư viện.

Các yếu tố ảnh hưởng:

- Địa chỉ có route hoạt động hay không.
- Interface và cấu hình IPv4/IPv6 của máy.
- Firewall và chính sách mạng.
- Độ trễ kết nối tới từng địa chỉ.
- Thứ tự địa chỉ do resolver trả về.
- Chính sách ưu tiên và fallback của client.

### Happy Eyeballs

Happy Eyeballs là nhóm kỹ thuật giúp client dual-stack tránh chờ quá lâu khi một họ địa chỉ hoạt động kém. Ý tưởng phổ biến là thử các địa chỉ IPv6 và IPv4 theo thứ tự/độ trễ được điều phối; khi một kết nối thành công, client chọn kết nối đó và dừng các lần thử không còn cần thiết.

~~~mermaid
flowchart TD
    A["Nhận danh sách IPv6 và IPv4"] --> B["Sắp xếp theo chính sách"]
    B --> C["Thử địa chỉ ưu tiên"]
    C --> D{"Kết nối thành công?"}
    D -->|Có| E["Dùng kết nối thành công"]
    D -->|Chưa, quá ngưỡng chờ| F["Thử địa chỉ thuộc họ còn lại"]
    F --> G{"Một kết nối thành công?"}
    G -->|Có| E
    G -->|Không| H["Thử tiếp / báo lỗi theo deadline"]
~~~

Không phải mọi client đều triển khai cùng một thuật toán hoặc cùng khoảng trễ. Không nên tự viết logic race kết nối nếu thư viện/runtime đã cung cấp cơ chế được kiểm thử.

## 15. NAT, firewall, proxy và route ảnh hưởng thế nào?

DNS trả về địa chỉ đích, nhưng đường đi thực tế còn phụ thuộc mạng:

- **Routing:** bảng định tuyến quyết định gói tin được gửi qua interface/gateway nào.
- **Firewall:** chính sách có thể cho phép hoặc chặn traffic theo địa chỉ, port, protocol và trạng thái kết nối.
- **NAT:** thiết bị trung gian có thể thay đổi địa chỉ hoặc port nguồn/đích khi chuyển gói.
- **Proxy:** client có thể kết nối tới proxy; proxy mới là bên kết nối tới hostname đích.
- **VPN/tunnel:** thay đổi route và có thể thay đổi cả resolver.
- **Load balancer:** một IP/hostname có thể đại diện cho nhiều backend.

Với HTTP proxy, tùy chế độ, hostname có thể được phân giải ở client hoặc ở proxy. Nếu proxy nhận hostname trong yêu cầu CONNECT hoặc request, proxy có thể tự phân giải tên. Vì vậy, kết quả DNS trên máy client không phải lúc nào cũng là địa chỉ backend mà kết nối cuối cùng sử dụng.

## 16. Những lỗi thường gặp và cách phân biệt

| Triệu chứng | Lớp có thể gặp lỗi | Hướng kiểm tra |
| --- | --- | --- |
| Hostname không phân giải được | Hosts/resolver/DNS/search domain | Kiểm tra tên, resolver, record, VPN và cache |
| Phân giải ra IP cũ | DNS cache/TTL hoặc cache ứng dụng | So sánh resolver, TTL và cache của client |
| Tên phân giải được nhưng connect timeout | Route/firewall/server/network | Kiểm tra route, reachability, firewall và server |
| Connection refused | Đích có thể reachable nhưng không có listener hoặc bị từ chối | Kiểm tra service bind/listen, port và policy |
| IPv6 thất bại nhưng IPv4 hoạt động | Route/firewall/dual-stack selection | Kiểm tra AAAA, route IPv6 và fallback |
| Kết nối được nhưng TLS thất bại | TLS/certificate/SNI/hostname | Kiểm tra tên chứng thư, trust chain, thời gian hệ thống |
| Chỉ lỗi khi bật VPN | Resolver, route, split DNS hoặc policy VPN | So sánh cấu hình trước/sau VPN |
| Client thấy IP khác máy khác | GeoDNS, resolver khác, split-horizon hoặc cache | So sánh nguồn resolver và mạng truy cập |
| Proxy hoạt động nhưng direct connection lỗi | Chính sách mạng hoặc phân giải phía proxy | Kiểm tra proxy config và nơi thực hiện DNS lookup |

### Trình tự chẩn đoán

1. Xác nhận hostname, scheme và port có đúng không.
2. Kiểm tra name resolution trên đúng môi trường chạy ứng dụng.
3. Ghi nhận toàn bộ A/AAAA/CNAME và TTL mà resolver trả về.
4. Xác định ứng dụng thực sự chọn địa chỉ nào.
5. Kiểm tra route và interface được dùng.
6. Kiểm tra TCP/UDP và port đích theo giao thức.
7. Kiểm tra listener, firewall, NAT và proxy.
8. Nếu transport đã thiết lập, kiểm tra TLS và giao thức ứng dụng.
9. So sánh kết quả giữa môi trường local, container, máy chủ và mạng VPN nếu có.

Không nên chỉ chạy một lệnh DNS trên máy phát triển rồi kết luận ứng dụng trong container hoặc production nhận cùng kết quả. Resolver và network namespace có thể khác nhau.

## 17. Bảo mật và độ tin cậy khi phân giải tên

Tên miền và địa chỉ có thể thay đổi theo thời gian hoặc môi trường. Ứng dụng cần chú ý:

- **Hostname validation:** khi dùng TLS, kiểm tra tên dịch vụ theo chứng thư thay vì chỉ tin địa chỉ IP đã phân giải.
- **DNS rebinding:** không giả định hostname luôn trỏ tới cùng một nhóm địa chỉ; hệ thống nhận request từ hostname không đáng tin cần kiểm tra địa chỉ và chính sách truy cập ở thời điểm kết nối.
- **Cache lifetime:** cache quá lâu có thể giữ địa chỉ đã lỗi thời; cache quá ngắn làm tăng truy vấn và phụ thuộc resolver.
- **Redirect và retry:** mỗi lần redirect hoặc retry có thể dẫn tới hostname/địa chỉ khác; áp dụng lại chính sách an toàn.
- **Proxy trust:** biết rõ DNS được phân giải ở client hay proxy và chính sách xác thực proxy.
- **Private/internal address policy:** dịch vụ công khai cần kiểm tra địa chỉ đích sau phân giải nếu có nguy cơ bị lợi dụng để truy cập tài nguyên nội bộ.

DNSSEC, TLS và chính sách mạng giải quyết các phần khác nhau của độ tin cậy. Không cơ chế đơn lẻ nào thay thế việc xác thực danh tính dịch vụ và kiểm tra quyền truy cập.

## 18. Ví dụ tổng hợp

### Ví dụ A — Ứng dụng gọi API bằng hostname

Ứng dụng cần gọi api.example.test trên HTTPS:

1. Parse URL và xác định port mặc định 443.
2. Resolver tra A/AAAA, có thể dùng cache.
3. Client chọn một địa chỉ theo chính sách dual-stack.
4. OS chọn route và địa chỉ/cổng nguồn.
5. Client thiết lập TCP tới IP:443.
6. TLS xác thực chứng thư theo hostname api.example.test.
7. Ứng dụng gửi request HTTP.

Nếu DNS thành công nhưng TCP timeout, lỗi có thể nằm ở route/firewall/server. Nếu TCP thành công nhưng TLS báo tên không khớp, cần kiểm tra certificate và hostname validation.

### Ví dụ B — Service chỉ có trong mạng nội bộ

Hostname database.service.local chỉ phân giải khi VPN hoạt động. VPN cung cấp resolver và search domain nội bộ. Khi VPN tắt, client có thể không phân giải được tên hoặc phân giải sang kết quả khác.

Đây có thể là hành vi cấu hình dự kiến. Cần kiểm tra resolver và route của môi trường chạy ứng dụng thay vì mặc định DNS công cộng phải biết hostname này.

### Ví dụ C — Một hostname trả về nhiều địa chỉ

api.example.test trả về hai địa chỉ IPv4 và hai địa chỉ IPv6. Client có thể thử một địa chỉ trước, fallback sang địa chỉ khác hoặc dùng Happy Eyeballs. Một IP không phản hồi không nhất thiết làm toàn bộ dịch vụ không thể truy cập.

Ứng dụng nên có deadline tổng thể và giới hạn thời gian thử từng địa chỉ; nếu thử tuần tự không giới hạn, request có thể bị kéo dài bởi một địa chỉ lỗi.

### Ví dụ D — TCP 443 và UDP 443

Một hostname phục vụ HTTPS qua TCP 443 và HTTP/3 qua QUIC/UDP 443. Firewall chỉ cho phép TCP 443 nên HTTPS truyền thống hoạt động nhưng HTTP/3 không thiết lập được. Client có thể fallback sang TCP nếu triển khai hỗ trợ.

Kiểm tra “port 443 có mở không” mà không nói rõ TCP hay UDP là chưa đủ.

## 19. Nguyên tắc thực hành

1. **Tách tên, IP, port và protocol:** mỗi thành phần trả lời một câu hỏi khác nhau.
2. **Không đồng nhất DNS với kết nối:** phân giải thành công chỉ cung cấp thông tin đích.
3. **Xét nhiều địa chỉ:** hostname có thể có nhiều A/AAAA và kết quả có thể thay đổi.
4. **Hiểu cache và TTL:** kết quả trên các máy hoặc resolver có thể khác nhau.
5. **Dùng API resolver phù hợp:** để OS/runtime xử lý hosts, search domain và chính sách mạng khi cần.
6. **Phân biệt bind/listen/connect:** server và client có vai trò endpoint khác nhau.
7. **Tính đến ephemeral port:** client thường không cần tự chọn cổng nguồn cố định.
8. **Nói rõ TCP hay UDP:** cùng số port không có nghĩa cùng transport.
9. **Đặt deadline và fallback:** xử lý nhiều địa chỉ, IPv4/IPv6 và lỗi tạm thời có giới hạn.
10. **Xác thực hostname:** TLS phải kiểm tra danh tính dịch vụ theo tên dự kiến.
11. **Kiểm tra đúng môi trường:** container, VPN, proxy và production có thể dùng resolver/route khác máy phát triển.
12. **Chẩn đoán theo từng tầng:** resolver → address selection → route → transport → TLS → application protocol.

## 20. Bài tập tự kiểm tra

**Câu 1.** Hostname, IP address và port có vai trò khác nhau như thế nào?

**Gợi ý trả lời:** Hostname là tên định danh dịch vụ; IP giúp định tuyến ở tầng mạng; port xác định socket/dịch vụ ở tầng vận chuyển.

**Câu 2.** DNS trả về một địa chỉ IP có đồng nghĩa kết nối tới dịch vụ thành công không?

**Gợi ý trả lời:** Không. Route, firewall, listener, transport handshake, TLS và giao thức ứng dụng vẫn có thể thất bại.

**Câu 3.** Bản ghi A và AAAA khác nhau ở điểm nào?

**Gợi ý trả lời:** A ánh xạ tên tới địa chỉ IPv4; AAAA ánh xạ tên tới địa chỉ IPv6.

**Câu 4.** TTL của DNS có ý nghĩa gì?

**Gợi ý trả lời:** Nó chỉ khoảng thời gian dữ liệu DNS có thể được cache theo chính sách resolver; không bảo đảm server hoặc IP hoạt động trong suốt thời gian đó.

**Câu 5.** Vì sao cùng hostname có thể phân giải khác nhau trên hai máy?

**Gợi ý trả lời:** Resolver, cache, hosts file, VPN, split-horizon DNS, search domain, GeoDNS/CDN hoặc thời điểm truy vấn có thể khác nhau.

**Câu 6.** Client có cần tự chọn local port cho mỗi kết nối TCP không?

**Gợi ý trả lời:** Thường không. Nếu không bind local endpoint, hệ điều hành thường tự chọn địa chỉ nguồn và ephemeral port phù hợp.

**Câu 7.** Gọi connect trên UDP socket có thực hiện handshake UDP với server không?

**Gợi ý trả lời:** Không. Thông thường nó đặt peer mặc định/lọc địa chỉ cho socket; UDP không có handshake kết nối như TCP.

**Câu 8.** Vì sao TCP 443 hoạt động nhưng UDP 443 thất bại vẫn có thể xảy ra?

**Gợi ý trả lời:** Firewall hoặc route có thể cho phép TCP nhưng chặn UDP; hai giao thức có trạng thái và chính sách riêng.

**Câu 9.** Nếu hostname phân giải được nhưng TLS báo chứng thư không khớp tên, nên kiểm tra gì?

**Gợi ý trả lời:** Kiểm tra hostname URL, SNI, certificate SAN/trust chain, proxy hoặc load balancer và cấu hình chứng thư của dịch vụ.

## 21. Ghi nhớ

Để kết nối tới một dịch vụ, chương trình thường cần xác định **hostname, địa chỉ IP, port và transport protocol**. DNS hoặc name resolver chuyển tên thành một hay nhiều địa chỉ; kết quả có thể chịu ảnh hưởng của record, TTL, cache, hosts file, VPN, split-horizon và vị trí resolver. Một hostname không nhất thiết chỉ có một IP hoặc một máy chủ.

Sau phân giải, client còn phải chọn địa chỉ, xác định route, tạo socket và thiết lập TCP hoặc giao tiếp UDP/QUIC phù hợp; TLS và giao thức ứng dụng có thể diễn ra sau đó. **Phân giải tên thành công không chứng minh endpoint có thể kết nối**, và cùng một số port không có nghĩa TCP với UDP là cùng một dịch vụ. Khi chẩn đoán, hãy đi lần lượt qua resolver, địa chỉ được chọn, route, transport, TLS và ứng dụng.
