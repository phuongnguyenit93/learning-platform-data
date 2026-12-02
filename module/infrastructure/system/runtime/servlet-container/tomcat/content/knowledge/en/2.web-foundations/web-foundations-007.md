# Địa chỉ bind, cổng lắng nghe và tên máy chủ

Khi một ứng dụng Java web chạy trên Apache Tomcat, người vận hành thường phải trả lời ba câu hỏi: Tomcat nhận kết nối trên địa chỉ IP nào, nhận kết nối ở cổng nào, và người dùng truy cập ứng dụng bằng tên máy chủ nào? Ba thông tin này liên quan với nhau nhưng đại diện cho các lớp khác nhau của mạng.

**Địa chỉ bind** xác định địa chỉ mạng cục bộ mà một socket của Tomcat gắn vào. **Cổng lắng nghe** xác định điểm tiếp nhận kết nối của giao thức vận chuyển trên địa chỉ đó. **Tên máy chủ** thường là tên DNS mà client dùng để tìm địa chỉ đích và gửi yêu cầu đến đúng website. Hiểu đúng ba khái niệm giúp cấu hình Tomcat an toàn, thiết kế reverse proxy và xử lý các lỗi kiểu “truy cập được trên máy chủ nhưng máy khác không truy cập được”.

## 1. Ba khái niệm ở ba lớp khác nhau

### 1.1. Địa chỉ IP và địa chỉ bind

Địa chỉ IP xác định một điểm cuối ở lớp mạng. Một máy chủ có thể có nhiều địa chỉ IP: địa chỉ loopback, địa chỉ của card mạng nội bộ, địa chỉ của card mạng quản trị, địa chỉ IPv6 hoặc nhiều địa chỉ được gán cho cùng một giao diện.

Khi một tiến trình mở socket ở chế độ lắng nghe, hệ điều hành cần biết socket đó nhận kết nối đến địa chỉ cục bộ nào. Địa chỉ mà tiến trình gắn socket vào được gọi là **địa chỉ bind**. Địa chỉ này quyết định giao diện mạng nào có thể đưa kết nối tới socket, trong phạm vi các quy tắc mạng và tường lửa cho phép.

Một số địa chỉ IPv4 thường gặp:

| Địa chỉ | Ý nghĩa khi bind |
|---|---|
| `127.0.0.1` | Chỉ nhận kết nối qua giao diện loopback IPv4 của chính máy |
| `0.0.0.0` | Địa chỉ wildcard IPv4, yêu cầu lắng nghe trên các địa chỉ IPv4 cục bộ phù hợp |
| `192.168.1.20` | Chỉ gắn socket với địa chỉ IPv4 cụ thể này, nếu địa chỉ được cấu hình trên máy |
| `10.0.0.15` | Một địa chỉ IPv4 riêng khác; chỉ bind được nếu máy sở hữu địa chỉ đó |

`0.0.0.0` là địa chỉ wildcard dùng khi bind, không phải địa chỉ đích mà người dùng nên nhập vào trình duyệt. Để truy cập dịch vụ trên cùng máy, dùng `127.0.0.1` hoặc `localhost`; để truy cập từ máy khác, dùng địa chỉ mạng có thể định tuyến tới máy chủ.

Với IPv6, `::1` là loopback và `::` là địa chỉ unspecified/wildcard. Cách một socket IPv6 wildcard tiếp nhận cả kết nối IPv4 hay chỉ IPv6 phụ thuộc hệ điều hành và cấu hình socket. Không nên giả định mọi môi trường đều có hành vi dual-stack giống nhau.

### 1.2. Cổng lắng nghe

Cổng TCP hoặc UDP là số hiệu 16 bit được dùng để phân biệt các điểm cuối dịch vụ trên một địa chỉ IP. Tomcat thường mở một TCP listening socket cho HTTP Connector, ví dụ `8080`. Khi client kết nối tới địa chỉ IP và cổng đó, hệ điều hành chuyển kết nối đến socket đang lắng nghe.

Một dịch vụ web thường được biểu diễn bằng cặp **địa chỉ IP và cổng**, cùng giao thức vận chuyển. Ví dụ:

- `127.0.0.1:8080` — cổng TCP 8080 trên loopback IPv4.
- `192.168.1.20:8080` — cổng TCP 8080 trên địa chỉ mạng nội bộ.
- `[2001:db8::20]:8080` — cổng TCP 8080 trên địa chỉ IPv6; dấu ngoặc vuông giúp phân tách địa chỉ IPv6 với số cổng.

TCP và UDP có không gian cổng riêng. Một tiến trình có thể mở cùng số cổng cho TCP và UDP nếu ứng dụng và hệ điều hành cho phép, nhưng hai socket đó phục vụ hai giao thức khác nhau. Tomcat HTTP Connector thông thường dùng TCP.

Không phải mọi cổng đều dành cho server. Khi trình duyệt mở kết nối tới `app.example.com:8080`, client thường dùng một cổng nguồn tạm thời do hệ điều hành cấp và kết nối tới cổng đích 8080. Vì vậy, cần phân biệt cổng lắng nghe của Tomcat với cổng nguồn tạm thời của client.

### 1.3. Tên máy chủ và DNS

Tên máy chủ như `app.example.com` là tên dễ nhớ mà client dùng để xác định dịch vụ. DNS có thể phân giải tên đó thành một hoặc nhiều địa chỉ IP thông qua bản ghi A (IPv4), AAAA (IPv6) hoặc các bản ghi liên quan.

Tên máy chủ không tự tạo ra một địa chỉ bind. DNS giúp client tìm địa chỉ đích; địa chỉ bind quyết định socket cục bộ của Tomcat nhận kết nối trên địa chỉ nào. Một tên DNS có thể trỏ tới reverse proxy hoặc load balancer thay vì trỏ trực tiếp tới máy Tomcat.

Ví dụ, `app.example.com` có thể phân giải tới địa chỉ công khai của reverse proxy. Proxy chuyển yêu cầu qua mạng nội bộ tới `127.0.0.1:8080` hoặc `10.0.0.15:8080` của Tomcat. Người dùng chỉ biết tên miền công khai, trong khi Tomcat có thể chỉ lắng nghe trên loopback hoặc mạng riêng.

## 2. Tomcat sử dụng địa chỉ bind và cổng ở đâu?

Tomcat tiếp nhận kết nối qua các **Connector** được khai báo trong cấu hình server. HTTP Connector thường được cấu hình trong `conf/server.xml`. Hai thuộc tính cần chú ý là:

- `port`: cổng mà Connector mở để nhận kết nối.
- `address`: địa chỉ IP cục bộ mà Connector bind vào.

Ví dụ một HTTP Connector chỉ nhận kết nối IPv4 từ chính máy chủ:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

Trong ví dụ này, Tomcat mở HTTP Connector trên `127.0.0.1:8080`. Ứng dụng có thể được truy cập từ cùng máy bằng `http://127.0.0.1:8080/`, nhưng một máy khác không thể kết nối trực tiếp tới địa chỉ loopback của máy chủ đó.

Nếu cần nhận kết nối trên các địa chỉ IPv4 cục bộ, có thể cấu hình:

~~~xml
<Connector
    address="0.0.0.0"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Bind wildcard giúp kết nối đi tới bất kỳ địa chỉ IPv4 cục bộ phù hợp nào có thể đến được máy chủ. Điều đó không tự động làm dịch vụ có thể truy cập từ Internet: định tuyến, NAT, firewall của hệ điều hành, security group, network policy và các lớp kiểm soát khác vẫn quyết định đường đi.

Nếu bỏ thuộc tính `address`, Connector của Tomcat thường lắng nghe trên các địa chỉ cục bộ theo hành vi mặc định của phiên bản/runtime. Khi cần giới hạn bề mặt truy cập, nên cấu hình địa chỉ cụ thể một cách tường minh và xác minh socket thực tế sau khi khởi động.

Thay đổi `address` hoặc `port` thường cần khởi động lại Tomcat để Connector tạo socket theo cấu hình mới. Khi chỉnh `server.xml`, hãy sao lưu cấu hình, kiểm tra cú pháp XML và xem log khởi động để phát hiện lỗi bind hoặc lỗi cấu hình.

## 3. Địa chỉ bind không phải địa chỉ mà người dùng truy cập

Một nhầm lẫn phổ biến là lấy địa chỉ bind của Tomcat làm URL công khai. Thực tế, địa chỉ client kết nối có thể khác địa chỉ mà Tomcat bind do có reverse proxy, NAT, load balancer hoặc container network ở giữa.

~~~mermaid
flowchart LR
    C[Trình duyệt] -->|app.example.com:443| P[Reverse proxy]
    P -->|10.0.0.15:8080| T[Tomcat Connector]
    T --> A[Ứng dụng Java web]
    DNS[DNS: app.example.com] -.->|Phân giải tới IP proxy| P
~~~

Trong mô hình này:

1. DNS giúp trình duyệt tìm địa chỉ IP của reverse proxy.
2. Trình duyệt kết nối tới proxy ở cổng 443.
3. Proxy chuyển tiếp yêu cầu tới Tomcat ở địa chỉ nội bộ `10.0.0.15`, cổng 8080.
4. Tomcat xử lý yêu cầu và trả response qua proxy về trình duyệt.

URL bên ngoài là `https://app.example.com/`; URL backend mà proxy dùng có thể là `http://10.0.0.15:8080/`. Hai địa chỉ này có mục đích khác nhau. Không cần công bố cổng backend ra Internet nếu chỉ proxy được phép kết nối tới Tomcat.

## 4. Phân biệt hostname, HTTP Host header và virtual host của Tomcat

Tên máy chủ xuất hiện ở nhiều bước của một kết nối web, nhưng mỗi bước có vai trò riêng.

### 4.1. DNS name

DNS name được client phân giải để tìm địa chỉ IP đích. Việc phân giải có thể dựa vào DNS công cộng, DNS nội bộ, file hosts hoặc cơ chế phân giải tên của môi trường chạy. DNS không quyết định Tomcat sẽ chọn ứng dụng nào sau khi nhận request.

### 4.2. HTTP Host header

Với HTTP/1.1, request thường chứa header `Host`, ví dụ:

~~~http
GET /orders HTTP/1.1
Host: app.example.com
~~~

Header `Host` cho máy chủ HTTP biết tên authority mà client muốn truy cập. Nhiều website có thể dùng chung một địa chỉ IP và cổng; máy chủ dựa vào hostname trong request để chọn website phù hợp.

Với HTTP/2 và HTTP/3, thông tin authority được biểu diễn trong pseudo-header `:authority`; proxy và server có thể chuyển đổi hoặc ánh xạ thông tin này sang mô hình xử lý tương ứng. Khi phân tích traffic, cần nhận biết giao thức HTTP đang dùng.

### 4.3. TLS SNI

Với HTTPS, TLS handshake diễn ra trước khi server nhận được HTTP request đã giải mã. Client thường gửi tên máy chủ mong muốn trong phần mở rộng **Server Name Indication (SNI)** của TLS ClientHello. Server có thể dùng SNI để chọn cấu hình TLS hoặc chứng chỉ phù hợp với hostname.

SNI và HTTP Host có liên quan nhưng không phải cùng một trường:

- SNI được gửi trong TLS handshake để hỗ trợ chọn cấu hình TLS/chứng chỉ.
- Host hoặc `:authority` xuất hiện ở lớp HTTP sau khi kênh TLS được thiết lập.

Nếu SNI, Host header, chứng chỉ và cấu hình virtual host không nhất quán, người dùng có thể gặp cảnh báo chứng chỉ, nhận nhầm website hoặc bị định tuyến sai.

### 4.4. Virtual host trong Tomcat

Trong Tomcat, phần tử `<Host>` bên trong `<Engine>` đại diện cho một virtual host ở tầng ứng dụng. Nó giúp Tomcat chọn web application phù hợp với tên máy chủ của request. Cấu hình virtual host này không phải là thao tác bind socket của hệ điều hành.

Có thể hình dung các trách nhiệm như sau:

| Thành phần | Câu hỏi được trả lời |
|---|---|
| DNS | Tên miền phân giải tới địa chỉ IP nào? |
| Connector `address` | Tomcat nhận kết nối trên địa chỉ IP cục bộ nào? |
| Connector `port` | Tomcat nhận kết nối ở cổng nào? |
| TLS SNI | Client muốn thiết lập TLS cho tên máy chủ nào? |
| HTTP `Host` / `:authority` | Request đang nhắm tới website nào? |
| Tomcat `<Host>` | Tomcat chọn virtual host và nhóm ứng dụng web nào? |
| Context path | Ứng dụng web nào trong virtual host sẽ xử lý đường dẫn? |

Một request có thể đi qua nhiều bước: kết nối tới socket của Connector, hoàn thành TLS nếu có, được phân tích thành HTTP request, được chọn virtual host, rồi được ánh xạ tới context và servlet. Địa chỉ bind và cổng lắng nghe chỉ giải quyết bước tiếp nhận kết nối.

## 5. Địa chỉ bind, cổng và hostname trong các môi trường triển khai

### 5.1. Tomcat chạy trực tiếp trên máy chủ

Nếu Tomcat và reverse proxy chạy trên cùng máy, có thể để Connector bind vào `127.0.0.1:8080`. Proxy kết nối qua loopback, còn client bên ngoài chỉ truy cập proxy ở cổng công khai.

Nếu máy khác trong mạng nội bộ cần gọi trực tiếp Tomcat, hãy bind vào địa chỉ mạng nội bộ thích hợp, ví dụ `10.0.0.15:8080`, sau đó chỉ cho phép các nguồn mạng cần thiết truy cập cổng này.

### 5.2. Tomcat chạy trong container

Container có network namespace riêng. Địa chỉ `127.0.0.1` bên trong container là loopback của container, không phải loopback của máy host. Nếu Connector chỉ bind vào loopback bên trong container, cơ chế publish port từ host thường không thể chuyển kết nối tới địa chỉ loopback đó như mong đợi.

Một cấu hình phổ biến là để Tomcat trong container bind vào địa chỉ phù hợp bên trong container (thường là wildcard của giao diện container), sau đó publish cổng có kiểm soát từ host. Ví dụ với Docker:

~~~bash
docker run --name tomcat-app -p 127.0.0.1:8080:8080 tomcat
~~~

Trong ví dụ minh họa này, host chỉ publish cổng 8080 trên loopback của host. Proxy trên host có thể kết nối tới `127.0.0.1:8080`, trong khi máy khác không thể kết nối trực tiếp tới cổng publish đó qua giao diện mạng bên ngoài. Cấu hình thực tế còn phụ thuộc image, network driver và cách khởi chạy container.

Không nhầm địa chỉ bind trong container với địa chỉ publish trên host. Đây là hai lớp cấu hình khác nhau; cần kiểm tra cả socket bên trong container và mapping cổng của runtime container.

### 5.3. Tomcat sau NAT hoặc load balancer

Khi Tomcat nằm sau NAT hoặc load balancer, địa chỉ IP mà client nhìn thấy có thể không tồn tại trên máy Tomcat. Client kết nối tới địa chỉ công khai; thiết bị trung gian chuyển tiếp tới địa chỉ riêng của backend.

Vì vậy, không nên cố bind Tomcat vào một địa chỉ public mà máy backend không sở hữu. Tomcat phải bind vào địa chỉ cục bộ thực sự có trên máy hoặc giao diện mạng của container. Địa chỉ public được xử lý ở lớp NAT, load balancer hoặc proxy.

### 5.4. Môi trường nhiều giao diện mạng

Máy chủ có thể có một giao diện cho mạng ứng dụng và một giao diện cho quản trị. Nếu Tomcat bind wildcard, Connector có thể tiếp nhận kết nối đi tới nhiều giao diện. Nếu chỉ bind vào địa chỉ ứng dụng, các kết nối đi tới địa chỉ quản trị sẽ không được socket đó nhận.

Hãy xác định rõ giao diện nào được phép nhận lưu lượng ứng dụng. Không nên dùng wildcard chỉ vì cấu hình nhanh hơn nếu máy chủ có nhiều mạng với mức độ tin cậy khác nhau.

## 6. Cách chọn địa chỉ bind và cổng

### 6.1. Chọn địa chỉ theo luồng truy cập

| Tình huống | Cấu hình thường phù hợp | Lưu ý |
|---|---|---|
| Chỉ có proxy cùng máy truy cập Tomcat | `127.0.0.1` | Backend không nhận kết nối trực tiếp từ mạng ngoài qua IPv4 |
| Chỉ các máy trong một mạng nội bộ gọi Tomcat | Địa chỉ IP nội bộ cụ thể | Kết hợp firewall hoặc network policy |
| Container cần nhận kết nối qua giao diện container | Địa chỉ container phù hợp, thường là wildcard trong container | Giới hạn cổng publish và nguồn truy cập ở host |
| Dịch vụ cần nhận trên nhiều giao diện IPv4 | `0.0.0.0` | Chỉ dùng khi chủ đích mở trên tất cả giao diện phù hợp |
| Dịch vụ chỉ phục vụ IPv6 | Địa chỉ IPv6 cụ thể hoặc `::` theo yêu cầu | Xác minh hành vi dual-stack của hệ điều hành |

Địa chỉ wildcard tăng khả năng tiếp cận nhưng cũng tăng bề mặt mạng mà Connector có thể nhận kết nối. Hãy chọn phạm vi bind nhỏ nhất đáp ứng kiến trúc.

### 6.2. Chọn cổng

Tomcat thường dùng 8080 cho HTTP trong các cấu hình phổ biến, nhưng đây là quy ước có thể thay đổi. Cổng phải:

- Chưa bị một tiến trình khác chiếm trên cùng địa chỉ và giao thức.
- Được phép sử dụng theo chính sách của hệ điều hành và môi trường triển khai.
- Được mở trong firewall hoặc network policy nếu client cần truy cập từ xa.
- Được khai báo nhất quán trong Tomcat, proxy, load balancer, container mapping và tài liệu vận hành.

Trên một số hệ điều hành Unix-like, các cổng thấp hơn 1024 có thể yêu cầu quyền đặc biệt hoặc capability tương ứng. Cách cấp quyền cụ thể tùy hệ điều hành và cách đóng gói dịch vụ. Nhiều triển khai chọn để Tomcat chạy bằng tài khoản không đặc quyền trên cổng backend cao, sau đó để reverse proxy hoặc load balancer nhận cổng công khai.

Hai socket TCP có thể cùng dùng số cổng nếu bind vào các địa chỉ IP cục bộ khác nhau và không có xung đột với wildcard hoặc tùy chọn socket. Tuy nhiên, không nên dựa vào khả năng này để thiết kế cấu hình phức tạp khi một Connector hoặc một reverse proxy có thể đáp ứng yêu cầu rõ ràng hơn.

### 6.3. Chọn hostname

Hostname nên phản ánh tên dịch vụ mà người dùng hoặc hệ thống client cần truy cập, chẳng hạn `app.example.com` hoặc `admin.example.com`. Cần bảo đảm:

- DNS A/AAAA trỏ tới đúng địa chỉ công khai hoặc địa chỉ nội bộ theo thiết kế.
- Chứng chỉ TLS có tên phù hợp với hostname được client sử dụng.
- Reverse proxy chuyển tiếp đúng Host header hoặc `:authority` nếu backend cần thông tin này.
- Virtual host của Tomcat có hostname và alias phù hợp khi Tomcat trực tiếp xử lý nhiều website.
- URL callback, redirect, cookie domain và cấu hình ứng dụng sử dụng hostname nhất quán.

Không nên dùng địa chỉ IP làm URL lâu dài nếu hệ thống yêu cầu chứng chỉ theo tên miền, virtual hosting hoặc thay đổi địa chỉ backend. Địa chỉ IP vẫn hữu ích để kiểm tra kết nối và cô lập sự cố.

## 7. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tomcat báo `Address already in use` khi khởi động | Cổng hoặc địa chỉ socket đã được tiến trình khác sử dụng | Xác định PID đang lắng nghe; kiểm tra địa chỉ bind và cổng |
| Truy cập `localhost:8080` được nhưng máy khác không truy cập được | Connector bind loopback; firewall chặn; thiếu route hoặc NAT | Kiểm tra địa chỉ bind thực tế và thử từ máy cùng mạng |
| Máy chủ truy cập được qua IP nhưng hostname không được | DNS sai, cache DNS, proxy hoặc virtual host chưa cấu hình | Phân giải DNS, kiểm tra Host header và cấu hình virtual host |
| Hostname trỏ đúng IP nhưng trình duyệt báo lỗi chứng chỉ | Chứng chỉ không bao phủ hostname; SNI/cấu hình TLS sai | Kiểm tra chứng chỉ, SNI và Connector HTTPS |
| Kết nối tới cổng đúng nhưng nhận website mặc định | Host header không khớp virtual host hoặc request rơi vào default host | Kiểm tra Host header, `<Engine defaultHost>` và các `<Host>` |
| Kết nối bị timeout | Firewall, security group, route, NAT hoặc backend không phản hồi | Kiểm tra từng chặng mạng và trạng thái socket |
| Kết nối bị từ chối ngay | Không có tiến trình lắng nghe tại địa chỉ/cổng đích hoặc firewall chủ động từ chối | Kiểm tra Connector, log khởi động và trạng thái listening |
| Chỉ IPv4 hoặc chỉ IPv6 hoạt động | DNS trả cả A và AAAA nhưng Connector hoặc mạng chỉ hỗ trợ một họ địa chỉ | Kiểm tra phân giải A/AAAA và socket IPv4/IPv6 |

Một lỗi có thể xuất hiện ở nhiều lớp. Ví dụ, DNS phân giải đúng nhưng firewall chặn cổng vẫn khiến client không kết nối được. Ngược lại, socket đang lắng nghe không chứng minh rằng hostname, chứng chỉ hoặc virtual host đã được cấu hình đúng.

## 8. Quy trình kiểm tra từ client tới Tomcat

Nên kiểm tra theo thứ tự từ tên miền tới tiến trình để xác định lớp gây lỗi.

### Bước 1: Kiểm tra phân giải tên

Trên Linux, có thể dùng:

~~~bash
getent hosts app.example.com
~~~

Hoặc:

~~~bash
nslookup app.example.com
~~~

Trên Windows:

~~~powershell
Resolve-DnsName app.example.com
~~~

So sánh địa chỉ trả về với địa chỉ của reverse proxy, load balancer hoặc máy chủ theo thiết kế. Nếu DNS trả nhiều địa chỉ, kiểm tra từng địa chỉ và cả bản ghi IPv4 lẫn IPv6.

### Bước 2: Kiểm tra socket đang lắng nghe trên máy Tomcat

Trên Linux:

~~~bash
ss -ltnp
~~~

Có thể lọc theo cổng:

~~~bash
ss -ltnp 'sport = :8080'
~~~

Trên Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen
~~~

Kết quả cần cho biết địa chỉ local, cổng và tiến trình sở hữu socket. Ví dụ `127.0.0.1:8080` khác với `0.0.0.0:8080` và khác với `10.0.0.15:8080`.

### Bước 3: Thử kết nối ngay trên máy chủ

~~~bash
curl -v http://127.0.0.1:8080/
~~~

Nếu Connector bind vào địa chỉ mạng nội bộ cụ thể, hãy thử đúng địa chỉ đó:

~~~bash
curl -v http://10.0.0.15:8080/
~~~

Kết quả HTTP 404 vẫn cho thấy kết nối TCP và trao đổi HTTP đã tới được một server; lúc đó cần kiểm tra context path hoặc routing ứng dụng. Connection refused thường chỉ ra không có socket nhận tại điểm cuối hoặc kết nối bị từ chối. Timeout thường gợi ý vấn đề đường mạng hoặc chính sách lọc.

### Bước 4: Kiểm tra từ máy client khác

~~~bash
curl -v http://10.0.0.15:8080/
~~~

Hoặc kiểm tra TCP trên Windows:

~~~powershell
Test-NetConnection 10.0.0.15 -Port 8080
~~~

Nếu truy cập local thành công nhưng truy cập từ xa thất bại, tập trung kiểm tra địa chỉ bind, firewall, route, NAT và chính sách mạng.

### Bước 5: Kiểm tra hostname và virtual host

Có thể ép curl kết nối tới một IP nhưng vẫn gửi hostname mong muốn:

~~~bash
curl -v --resolve app.example.com:8080:10.0.0.15 http://app.example.com:8080/
~~~

Lệnh này hữu ích để tách lỗi DNS khỏi lỗi xử lý hostname ở HTTP. Với HTTPS, cần dùng URL HTTPS và kiểm tra chứng chỉ/SNI tương ứng; không nên tắt xác minh chứng chỉ như một cách khắc phục lâu dài.

### Bước 6: Đối chiếu log và cấu hình

Nếu socket không xuất hiện sau khi Tomcat khởi động, xem log khởi động để tìm lỗi bind, lỗi cổng hoặc lỗi đọc `server.xml`. Nếu socket đã tồn tại nhưng ứng dụng không được chọn đúng, kiểm tra access log, Host header, virtual host và context path. Khi có reverse proxy, đối chiếu log của proxy với log Tomcat theo thời gian, request URI và request ID nếu có.

## 9. Ví dụ cấu hình theo hai kiến trúc

### 9.1. Tomcat chỉ phục vụ backend trên cùng máy

Giả sử Apache HTTP Server tiếp nhận HTTPS ở cổng 443 và chuyển tiếp tới Tomcat. Connector backend có thể bind loopback:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Luồng truy cập:

~~~mermaid
flowchart LR
    B[Browser] -->|HTTPS :443| H[Apache HTTP Server]
    H -->|HTTP 127.0.0.1:8080| T[Tomcat]
    T --> W[Web application]
~~~

Ưu điểm là backend Tomcat không nhận kết nối trực tiếp qua các giao diện mạng bên ngoài. Cần bảo đảm proxy thực sự chạy cùng máy và được cấu hình chuyển tiếp tới đúng địa chỉ loopback.

### 9.2. Tomcat nhận kết nối từ mạng ứng dụng

Nếu reverse proxy ở một máy khác trong mạng riêng, Tomcat cần bind vào địa chỉ mạng nội bộ của máy backend:

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Luồng truy cập:

~~~mermaid
flowchart LR
    B[Browser] -->|HTTPS| P[Proxy / Load balancer]
    P -->|Private network: 10.0.0.15:8080| T[Tomcat]
    T --> W[Web application]
~~~

Firewall của backend nên chỉ cho phép các proxy hoặc workload cần thiết kết nối tới TCP 8080. Không nên mở cổng backend tới mọi nguồn nếu kiến trúc chỉ cần lưu lượng nội bộ.

## 10. Checklist trước khi đưa vào production

- Xác định rõ client kết nối trực tiếp tới Tomcat hay đi qua reverse proxy/load balancer.
- Chọn địa chỉ bind đúng giao diện mạng; dùng loopback cho backend cùng máy khi phù hợp.
- Xác nhận cổng không xung đột và được khai báo nhất quán ở Tomcat, proxy, container mapping và firewall.
- Kiểm tra DNS A/AAAA và bảo đảm hostname trỏ tới đúng điểm vào của hệ thống.
- Đồng bộ hostname giữa URL, TLS certificate, SNI, Host header và virtual host.
- Giới hạn nguồn truy cập tới cổng backend bằng firewall hoặc network policy.
- Kiểm tra cả IPv4 và IPv6 nếu DNS hoặc hạ tầng có công bố cả hai.
- Xác minh socket listening sau mỗi thay đổi cấu hình và kiểm tra log khởi động Tomcat.
- Ghi lại địa chỉ backend, cổng, hostname công khai và đường đi qua các thành phần trung gian để hỗ trợ vận hành.

## 11. Ghi nhớ

Địa chỉ bind, cổng lắng nghe và tên máy chủ là ba thông tin bổ sung cho nhau:

- **Địa chỉ bind** cho biết socket Tomcat nhận kết nối trên địa chỉ cục bộ nào.
- **Cổng lắng nghe** cho biết kết nối đi tới dịch vụ qua cổng TCP/UDP nào.
- **Hostname** giúp client tìm điểm vào của dịch vụ và giúp lớp HTTP/TLS chọn đúng website, chứng chỉ hoặc virtual host.

Khi xử lý sự cố, hãy lần theo đường đi từ DNS, địa chỉ IP đích, firewall và socket listening tới TLS, Host header, virtual host và ứng dụng. Cách phân lớp này giúp xác định chính xác điểm lỗi, đồng thời tránh mở Tomcat ra mạng rộng hơn mức cần thiết.
