# Giới hạn địa chỉ lắng nghe và phân đoạn mạng

## 1. Vì sao địa chỉ lắng nghe là quyết định bảo mật?

Một Tomcat instance có thể chứa nhiều ứng dụng Java web, Connector HTTP/HTTPS, Connector AJP, các endpoint quản trị và một số thành phần giám sát. Nếu một dịch vụ chỉ dành cho reverse proxy nội bộ lại lắng nghe trên tất cả địa chỉ mạng của máy chủ, bất kỳ thiết bị nào có đường đi mạng đến cổng đó đều có thể thử kết nối.

**Giới hạn địa chỉ lắng nghe** (*bind address*) xác định địa chỉ IP cục bộ mà một socket server nhận kết nối. **Phân đoạn mạng** (*network segmentation*) xác định những nhóm nguồn, đích và luồng nào được phép trao đổi qua firewall, security group, VLAN, Kubernetes NetworkPolicy hoặc các cơ chế tương đương.

Hai biện pháp bổ sung cho nhau:

- Bind đúng địa chỉ làm giảm số interface có thể tiếp nhận kết nối.
- Firewall/ACL hạn chế nguồn nào được phép kết nối tới interface và port ấy.
- Xác thực, TLS và quyền ứng dụng bảo vệ tiếp nếu một request đã đi qua mạng.
- Quan sát mạng và log giúp nhận biết cấu hình sai, tấn công hoặc thay đổi ngoài ý muốn.

Một ví dụ: browser truy cập `https://shop.example.com` qua reverse proxy. Tomcat chạy ở cổng HTTP 8080 chỉ nên nhận kết nối từ proxy. Nếu Tomcat đồng thời công khai cổng 8080 cho Internet, người dùng có thể bỏ qua các chính sách TLS, WAF, rate limit hoặc header chuẩn hóa được đặt tại proxy.

**Nguyên tắc cốt lõi:** mỗi port phải có lý do tồn tại, một nhóm nguồn được phép truy cập và một chủ sở hữu cấu hình rõ ràng. Không có lý do vận hành thì không mở cổng.

## 2. Mô hình đe dọa của một Tomcat instance

Hãy xét hệ thống:

~~~text
                         Internet
                            |
                            | HTTPS :443
                            v
                  [Load balancer / WAF]
                            |
                            | HTTP :8080 hoặc HTTPS :8443
                            | chỉ từ nhóm proxy
                            v
                   [Tomcat application]
                            |
                +-----------+-----------+
                |                       |
          JDBC :5432               Metrics/JMX
          chỉ đến DB                 chỉ từ
                |                monitoring/admin
                v                       ^
           [Database]            [Ops network]
~~~

Các tình huống cần phòng tránh:

1. Người dùng Internet bỏ qua reverse proxy và kết nối thẳng Tomcat.
2. Cổng AJP, JMX, debug, shutdown hoặc Tomcat Manager được mở tới mạng không đáng tin cậy.
3. Một máy trong cùng mạng nội bộ bị chiếm quyền rồi truy cập ngang các Tomcat khác.
4. Container/Pod có thể kết nối tự do đến database, secret store hoặc dịch vụ không cần thiết.
5. Người vận hành chỉ thay `address` của Connector nhưng quên security group, NAT, IPv6 hoặc một listener khác.
6. Reverse proxy đưa thông tin `X-Forwarded-*` chưa được kiểm soát, dẫn đến giả mạo host/scheme/IP.

Khái niệm **mạng nội bộ** không đồng nghĩa với **mạng tin cậy**. Một mạng RFC1918 có thể chứa nhiều workload thuộc các mức độ tin cậy khác nhau. Phân đoạn nên theo chức năng và nguyên tắc đặc quyền tối thiểu, không chỉ theo “IP public” hay “IP private”.

## 3. Socket bind hoạt động như thế nào?

Một listener TCP được xác định bởi tối thiểu **địa chỉ IP cục bộ, port và giao thức** (cùng namespace mạng). Ví dụ:

| Địa chỉ bind | Ví dụ socket | Ý nghĩa thường gặp |
|---|---|---|
| IPv4 loopback | `127.0.0.1:8080` | Nhận kết nối IPv4 đi vào loopback của cùng network namespace |
| IPv6 loopback | `[::1]:8080` | Nhận kết nối IPv6 qua loopback |
| IPv4 private cụ thể | `10.20.10.5:8080` | Nhận kết nối tới địa chỉ 10.20.10.5 trên máy |
| IPv4 wildcard | `0.0.0.0:8080` | Nhận kết nối trên các địa chỉ IPv4 cục bộ phù hợp |
| IPv6 wildcard | `[::]:8080` | Nhận trên các địa chỉ IPv6; khả năng nhận IPv4 qua dual stack phụ thuộc hệ điều hành/cấu hình socket |

**Bind address không phải whitelist địa chỉ nguồn.** `address="10.20.10.5"` có nghĩa server nghe trên IP đích 10.20.10.5; nó không có nghĩa “chỉ client 10.20.10.5 được gọi”. Nếu IP đó có thể truy cập từ nhiều phân đoạn mạng, các nguồn ấy vẫn có thể thử kết nối trừ khi firewall hoặc chính sách mạng chặn lại.

Ngược lại, bind `127.0.0.1` không tạo cơ chế xác thực. Bất kỳ tiến trình có quyền truy cập mạng loopback trong **cùng network namespace** thường có thể thử kết nối tới cổng. Vì thế cần bảo vệ host, tiến trình và API bên trong nữa.

## 4. Thuộc tính address của HTTP Connector Tomcat

Tomcat cung cấp thuộc tính `address` cho Connector để chọn địa chỉ IP cục bộ nhận kết nối. Ví dụ giới hạn Connector HTTP về IPv4 loopback:

~~~xml
<Service name="Catalina">
    <Connector
        port="8080"
        address="127.0.0.1"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

Đây là fragment minh họa, không phải file `server.xml` hoàn chỉnh. Trong instance thực, chỉnh Connector hiện có ở đúng `Service` thay vì thêm một Service/Engine trùng tên.

Ý nghĩa:

- `port="8080"`: cổng TCP mà Connector muốn bind.
- `address="127.0.0.1"`: địa chỉ mạng cục bộ được chọn.
- `protocol`: triển khai HTTP/1.1 NIO của Tomcat.
- `connectionTimeout`: tham số về thời gian chờ I/O, **không phải** một chính sách mạng.
- `Engine`/`Host`: định tuyến web application ở lớp Catalina, không thay thế việc bind socket.

Khi **không cấu hình `address`**, Connector có thể lắng nghe trên các địa chỉ cục bộ sẵn có theo hành vi mặc định của Tomcat/protocol handler. Đừng giả định mặc định là localhost; hãy đo trạng thái socket thực tế của phiên bản đang chạy.

Nếu cần hỗ trợ IPv6 loopback, cần kiểm tra Connector có bind `::1` riêng hay không. Dùng địa chỉ IPv4 loopback không đồng nghĩa mọi kết nối tới IPv6 loopback đều hoạt động.

## 5. Chọn địa chỉ lắng nghe theo mô hình triển khai

| Mô hình | Địa chỉ thường phù hợp | Điều kiện bổ sung |
|---|---|---|
| Reverse proxy và Tomcat chạy trên cùng host/network namespace | `127.0.0.1` hoặc `::1` | Proxy thực sự kết nối loopback; không công khai port backend |
| Reverse proxy chạy trên host khác | IP private của interface backend | Firewall chỉ cho phép subnet/IP proxy; kiểm tra định tuyến |
| Tomcat HTTPS trực tiếp public | IP/interface phục vụ public hoặc wildcard có kiểm soát | TLS chuẩn, firewall và hardening Connector |
| Tomcat bên trong container | Thường phải bind trên interface container, có thể `0.0.0.0` | Kiểm soát host port publishing, service và network policy |
| Pod Kubernetes phía sau Service | Thường nghe trên Pod network interface / wildcard | Service, Ingress và NetworkPolicy giới hạn reachability |
| Listener chỉ cho management | Loopback hoặc mạng quản trị riêng | TLS/auth, firewall và quyền admin |

Không có một giá trị `address` đúng cho mọi môi trường. Ví dụ `127.0.0.1` rất hợp lý khi proxy và Tomcat cùng host, nhưng sẽ làm reverse proxy chạy trên máy khác **không thể** kết nối. Trong Docker, `127.0.0.1` bên trong container là loopback **của container**, không phải loopback host, nên có thể khiến port mapping thông thường không truy cập được dịch vụ.

Điều quan trọng là vẽ rõ **client đi từ namespace/interface nào đến IP:port nào** trước khi đổi cấu hình.

## 6. Loopback giảm bề mặt tấn công nhưng có giới hạn

Loopback thường được chọn cho backend chỉ dùng nội bộ máy:

~~~text
Browser -> public :443 -> Nginx on host
                              |
                              | 127.0.0.1:8080
                              v
                         Tomcat
~~~

Ví dụ:

~~~xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
~~~

Với cấu hình này, client từ máy ngoài thường không thể kết nối trực tiếp tới IP public của host ở cổng 8080 vì Tomcat không bind IP đó. Tuy nhiên, không nên coi loopback là ranh giới chống mọi kẻ tấn công:

- Tiến trình trên cùng host có thể truy cập loopback.
- Reverse proxy hoặc phần mềm bị xâm nhập trên cùng host có thể gửi request.
- SSH port forwarding hoặc cơ chế proxy/namespace có thể tạo đường truy cập do quản trị viên thiết lập.
- Container và host không luôn dùng chung loopback; cần hiểu network namespace cụ thể.

Ngoài ra, nếu Tomcat có một Connector khác bind wildcard hoặc IP private, việc hạn chế **một** Connector về loopback không có nghĩa mọi endpoint của instance đều được bảo vệ.

## 7. Bind IP private trên mạng backend

Ví dụ proxy ở `10.20.10.20`, Tomcat ở `10.20.10.5`, database ở `10.30.20.10`:

~~~text
Users
  |
  v
Proxy 10.20.10.20:443
  |
  | allow -> Tomcat 10.20.10.5:8080
  v
Tomcat 10.20.10.5:8080
  |
  | allow -> Database 10.30.20.10:5432
  v
Database 10.30.20.10:5432
~~~

Tomcat Connector:

~~~xml
<Connector port="8080"
           address="10.20.10.5"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
~~~

Cấu hình này chỉ thành công nếu **10.20.10.5 thực sự là địa chỉ được gán cho interface của host Tomcat**. Nếu gõ nhầm IP của proxy, IP chưa được gán hoặc IP của máy khác, Tomcat có thể gặp lỗi bind như `Cannot assign requested address`.

Nhưng vẫn cần firewall:

- Inbound: chỉ proxy được phép kết nối TCP 8080 tới Tomcat.
- Outbound từ Tomcat: chỉ những đích cần thiết, ví dụ DB TCP 5432 và các dịch vụ được phê duyệt.
- Database inbound: chỉ từ nhóm workload ứng dụng, không mở cho Internet.
- Quản trị/JMX: chỉ từ mạng vận hành được xác thực và có giám sát riêng.

Địa chỉ private không tự chứng minh mạng tách biệt; cloud routing, VPN hoặc peering có thể khiến IP ấy tiếp cận được từ nhiều vùng.

## 8. Bind 0.0.0.0 và :: có phải luôn sai?

**Không.** Wildcard bind là một lựa chọn kỹ thuật hợp lý trong các môi trường định tuyến linh hoạt, như container hoặc Pod có IP thay đổi. Vấn đề là **liệu network boundary có giới hạn đường đi đến listener đó hay không**.

Trên VM nhiều interface, `0.0.0.0:8080` có thể khiến Connector nhận lưu lượng từ cả interface public lẫn private. Nếu firewall thiếu quy tắc, backend bị lộ ngoài ý muốn.

Trong Kubernetes, Pod thường cần lắng nghe trên IP của Pod hoặc `0.0.0.0` để Service khác kết nối; bind `127.0.0.1` chỉ cho các tiến trình trong cùng Pod network namespace truy cập. Mô hình này cần NetworkPolicy, Service type và cấu hình Ingress/Gateway hợp lý để đảm bảo chỉ nguồn được phép đến Pod.

Với IPv6, listener `::` có thể hoạt động dual-stack trên một số nền tảng. Không chỉ kiểm tra output IPv4; hãy xem cả IPv6 và thuộc tính hệ điều hành ảnh hưởng tới dual-stack socket.

Chính sách nên mô tả **vì sao wildcard cần thiết**, và ghi rõ các lớp firewall, security group hoặc NetworkPolicy dùng để bù cho bề mặt lắng nghe rộng hơn.

## 9. Phân biệt bind address với ACL nguồn

Hai thao tác độc lập:

~~~text
Tầng 1: Listener
  Tomcat bind 10.20.10.5:8080

Tầng 2: Network policy
  Allow source 10.20.10.20 -> destination 10.20.10.5:8080
  Deny other sources       -> destination 10.20.10.5:8080
~~~

Thuộc tính `address` **không** giới hạn nguồn client. Cơ chế chính để kiểm soát địa chỉ nguồn là firewall host, security group, subnet ACL, network policy hoặc một proxy tin cậy đứng trước service.

Có thể đặt thêm cơ chế cho phép/từ chối IP bằng Valve hoặc Filter của Tomcat ở mức HTTP; ví dụ `RemoteAddrValve` có thể dùng regex theo địa chỉ client mà Tomcat nhìn thấy. Tuy nhiên:

- Valve xử lý ở lớp container sau khi kết nối TCP đã đến tiến trình.
- Cấu hình Valve có thể bị ảnh hưởng bởi cách Tomcat xác định remote address qua proxy.
- Đây không phải thay thế cho network firewall, nhất là với các dịch vụ ngoài HTTP như JMX hoặc AJP.
- Thứ tự áp dụng proxy-aware Valve và ACL phải được hiểu rõ trước khi chọn IP làm điều kiện phân quyền.

Một kiến trúc tốt thường chặn lưu lượng không được phép **trước khi** tạo kết nối tới ứng dụng.

## 10. Phân đoạn theo vai trò: public, application, data và management

Một mô hình phổ biến phân thành các lớp:

| Vùng | Vai trò | Luồng inbound mong muốn | Luồng outbound mong muốn |
|---|---|---|---|
| Public/edge | Reverse proxy, WAF, TLS termination | Client HTTPS 443 | Đến application backend |
| Application | Tomcat và service ứng dụng | Chỉ từ edge hoặc service nội bộ được duyệt | DB, cache, IAM, DNS/telemetry cần thiết |
| Data | Database, message broker, cache | Chỉ từ application và admin service được duyệt | Tối thiểu theo kiến trúc |
| Management | Bastion, monitoring, JMX/SSH | Chỉ từ quản trị hoặc monitoring được xác thực | Đến endpoint quản lý theo phân quyền |

Một Tomcat server vừa phục vụ HTTP vừa có cổng quản trị không nên được cấu hình đơn giản kiểu “nếu HTTP 8080 cần mở từ proxy, thì JMX cũng mở từ mọi nguồn trên subnet proxy”.

Phân đoạn phù hợp cũng cần **egress controls**. Nếu một ứng dụng bị SSRF hoặc RCE, quy tắc outbound giới hạn quyền truy cập metadata endpoint, database khác, mạng quản trị và dịch vụ nhạy cảm có thể giảm mức ảnh hưởng.

Dù vậy, deny-all egress mà không kiểm kê phụ thuộc có thể làm gián đoạn DNS, OCSP/CRL, SSO, secret manager, telemetry hoặc tích hợp nghiệp vụ. Thiết kế nên dựa trên danh sách luồng thật, không đoán.

## 11. Lập ma trận kết nối trước khi cấu hình

Một ma trận minh họa:

| Nguồn | Đích | Giao thức/port | Chính sách | Lý do |
|---|---|---|---|---|
| Internet | Edge proxy | TCP 443 | Allow | Truy cập HTTPS công khai |
| Internet | Tomcat | TCP 8080 | Deny | Ngăn bypass edge |
| Edge proxy | Tomcat | TCP 8080 | Allow | Backend HTTP nội bộ |
| Tomcat | Database | TCP 5432 | Allow | JDBC PostgreSQL |
| Internet | Database | TCP 5432 | Deny | Không công khai database |
| Monitoring network | Metrics endpoint | Theo cổng riêng | Allow hạn chế | Thu thập chỉ số |
| Internet | JMX/debug/AJP | Cổng tương ứng | Deny | Giảm bề mặt tấn công |
| Admin network | SSH/Bastion | Theo policy | Allow hạn chế | Quản trị có kiểm soát |

Đây là bảng mẫu, không phải quy định mọi ứng dụng đều dùng PostgreSQL hoặc port 8080. Một hệ thống thực cần điền **CIDR nguồn/đích, owner, môi trường, ngày rà soát và cơ chế xác thực**.

Ma trận mạng còn giúp kiểm thử hồi quy: sau đổi firewall, không chỉ kiểm tra đường đi hợp lệ vẫn hoạt động mà phải kiểm tra đường đi không hợp lệ vẫn bị từ chối.

## 12. HTTPS trực tiếp và TLS termination tại proxy

Hai kiến trúc cần được phân biệt:

~~~text
A. TLS kết thúc ở Tomcat:
Browser --- HTTPS:8443 ---> Tomcat

B. TLS kết thúc ở proxy:
Browser --- HTTPS:443 ---> Proxy --- HTTP:8080 ---> Tomcat
~~~

Ở mô hình A, Tomcat phải có Connector HTTPS với keystore, certificate và chính sách TLS phù hợp. Listener có thể bind IP public hoặc private tùy topologies, nhưng vẫn cần firewall, giới hạn cổng và TLS hardening.

Ở mô hình B, **Tomcat không tự thấy TLS từ browser**. Proxy sở hữu chính sách certificate/cipher ở chặng ngoài; backend HTTP cần được phân đoạn và chặn truy cập trực tiếp. Nếu chặng proxy–Tomcat đi qua mạng không đủ tin cậy hoặc chính sách bắt buộc end-to-end encryption, sử dụng HTTPS/mTLS backend và xác minh chứng thư phù hợp.

**Không coi private HTTP mặc nhiên là an toàn.** Mức chấp nhận tùy đe dọa, hạ tầng, khả năng quan sát và yêu cầu compliance. Đồng thời phải cấu hình Tomcat nhận biết scheme/host gốc từ proxy đáng tin cậy để tránh tạo redirect hoặc cookie thiếu thuộc tính bảo mật.

## 13. Header Forwarded và ranh giới tin cậy

Proxy có thể gửi các header:

~~~http
X-Forwarded-For: 203.0.113.24
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.com
~~~

IP 203.0.113.24 là địa chỉ ví dụ thuộc dải dành cho tài liệu, không phải người dùng thực.

Những header này **do client có thể tự tạo**, trừ khi proxy có cơ chế xóa/ghi đè đầu vào và Tomcat chỉ tin các giá trị đến từ proxy đã được xác định. Nếu cấu hình sai, ứng dụng có thể tin nhầm remote IP, tự tạo redirect không an toàn hoặc ghi log không đúng nguồn.

Trong Tomcat, `RemoteIpValve` là một cơ chế hỗ trợ xử lý một số forwarded headers từ proxy được tin cậy. Ví dụ khái niệm:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10\.20\.10\.\d+"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       hostHeader="x-forwarded-host" />
~~~

`internalProxies` là **biểu thức chính quy phù hợp với địa chỉ proxy**, không phải chuỗi CIDR. Biểu thức trên chỉ minh họa phạm vi IP proxy; phải sửa theo hạ tầng thực tế và kiểm tra cú pháp/tính tương thích với phiên bản Tomcat.

Quy trình bảo vệ:

1. Firewall chỉ cho proxy đáng tin cậy gọi backend.
2. Proxy loại bỏ hoặc ghi đè forwarded headers do client gửi không hợp lệ.
3. Tomcat chỉ chấp nhận thông tin proxy từ nguồn được phép.
4. Ứng dụng dùng `request.getScheme()`, `isSecure()`, `getServerName()` phù hợp sau cấu hình.
5. Kiểm tra bằng request từ nguồn được phép và nguồn bị chặn.

Đừng thay bước 1 bằng việc chỉ có RemoteIpValve; nó không chặn socket TCP từ nguồn khác.

## 14. AJP Connector và giới hạn mạng

AJP là giao thức giao tiếp giữa proxy hỗ trợ AJP và Tomcat, thường sử dụng port 8009 theo cấu hình truyền thống. Nó **không phải giao thức web công khai cho browser**.

Nếu không dùng AJP, hãy **không cấu hình/bật AJP Connector**. Nếu có dùng, cần ít nhất:

- Bind vào loopback hoặc IP của mạng backend riêng.
- Chỉ cho phép các AJP proxy cụ thể kết nối qua firewall.
- Cấu hình secret theo cơ chế `secretRequired`/`secret` được phiên bản Tomcat hỗ trợ và quản lý secret an toàn.
- Kiểm soát các request attributes được phép truyền qua AJP theo chính sách của Connector/version.
- Theo dõi log và cập nhật Tomcat khi có bản vá bảo mật liên quan.

Ví dụ minh họa:

~~~xml
<Connector port="8009"
           address="10.20.10.5"
           protocol="AJP/1.3"
           secretRequired="true"
           secret="REPLACE_WITH_SECRET" />
~~~

**Không dùng `REPLACE_WITH_SECRET` làm giá trị thật.** Cần dùng cách đưa secret vào cấu hình được kiểm soát, bảo vệ file, hạn chế ai được đọc/ghi và kiểm tra khả năng hỗ trợ của proxy.

Bật AJP trên wildcard IP có thể khiến một client không đáng tin cậy chạm đến giao thức nội bộ, đặc biệt rủi ro nếu firewall thiếu hoặc Connector dùng cấu hình cũ. Chỉ dùng khi kiến trúc thực sự cần AJP; reverse proxy HTTP/HTTPS thường đơn giản hơn về ranh giới giao thức.

## 15. Cổng shutdown của Tomcat không phải HTTP Connector

Một số cấu hình Tomcat truyền thống có thành phần:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Services và Connectors -->
</Server>
~~~

Đây là **shutdown listener** của Server, không phải Connector HTTP/AJP. Cấu hình mặc định/khả năng bind và cơ chế dừng phụ thuộc phiên bản và file server.xml đang dùng. Không suy ra port 8005 được bảo vệ chỉ vì Connector 8080 đã bind loopback.

Nếu không cần shutdown port, có thể vô hiệu hóa theo cơ chế Tomcat hỗ trợ:

~~~xml
<Server port="-1">
    <!-- Services và Connectors -->
</Server>
~~~

Khi tắt shutdown port, các script gửi shutdown command qua cổng này có thể không hoạt động như trước. Quy trình dừng dịch vụ cần dùng tín hiệu/process manager phù hợp (systemd, Windows service, container runtime), có timeout graceful shutdown và kiểm tra kết quả.

Nếu vẫn sử dụng shutdown port, phải giới hạn chặt địa chỉ/đường đi mạng, quyền cấu hình và quy trình quản trị. Không công khai một giao diện điều khiển tiến trình chỉ dựa vào chuỗi shutdown command như biện pháp xác thực.

## 16. JMX, remote debugging và cổng ngoài Connector

Không phải mọi socket đang lắng nghe trong JVM Tomcat đều được tạo từ `<Connector>` trong `server.xml`. Những nguồn khác có thể gồm:

- **JMX/RMI remote management** do JVM flags cấu hình.
- **JDWP remote debugging** nếu JVM chạy với option debug.
- Agent giám sát, profiler, APM hoặc exporter có listener riêng.
- Một ứng dụng tự mở ServerSocket/Netty/gRPC endpoint khác bên trong cùng JVM.
- Health/metrics service chạy ngoài Tomcat nhưng cùng host.

Ví dụ người vận hành không cấu hình AJP, đã bind HTTP về loopback nhưng vẫn bật `-agentlib:jdwp=transport=dt_socket,server=y,...` ở địa chỉ wildcard. Vậy JVM vẫn có một kênh debug tiềm ẩn rủi ro nghiêm trọng nếu bị truy cập trái phép.

JMX/RMI có thể dùng cổng registry và cổng service riêng; NAT/firewall làm cấu hình phức tạp hơn. Nếu cần JMX từ xa, sử dụng TLS/auth, binding/network controls và cơ chế truy cập quản trị an toàn. Không mở JMX hoặc JDWP công khai để tiện xử lý sự cố.

**Hardening phải kiểm kê tất cả TCP/UDP listeners của host/container**, không chỉ tìm các dòng Connector trong server.xml.

## 17. Bảo vệ Tomcat Manager và Host Manager

Các ứng dụng quản trị như `/manager` hoặc `/host-manager`, nếu được triển khai, là những bề mặt nhạy cảm vì chúng có thể hỗ trợ deploy, undeploy hoặc điều khiển tài nguyên ứng dụng.

Các lựa chọn tốt:

1. Nếu không sử dụng, gỡ hoặc không triển khai các management web application.
2. Nếu bắt buộc dùng, đặt sau đường quản trị riêng, VPN/bastion hoặc reverse proxy có xác thực.
3. Hạn chế nguồn IP bằng network ACL và có thể bổ sung Valve phù hợp cho ứng dụng quản trị.
4. Dùng tài khoản riêng, role tối thiểu, mật khẩu an toàn và MFA ở cổng quản trị khi có thể.
5. Giám sát truy cập, các thao tác deploy và lỗi đăng nhập.

Chỉ giấu URL `/manager` bằng một đường dẫn khác không phải biện pháp bảo mật đầy đủ. Nếu ứng dụng còn đó và có thể bị truy cập từ vùng không tin cậy, việc đổi tên đường dẫn không thay thế authentication, authorization và network controls.

Một điểm tinh tế: bảo vệ Manager bằng HTTP Valve trong web app không làm các port JMX/AJP/debug tự động được bảo vệ. Mỗi listener cần policy riêng.

## 18. Container và Docker port publishing

Khi Tomcat chạy trong Docker, có ít nhất ba vị trí cần xét:

~~~text
Internet/Host interface
       |
       | Docker published host port
       v
Docker network / bridge / NAT
       |
       v
Container IP + Tomcat listener
~~~

Giả sử Tomcat bên trong container bind `0.0.0.0:8080`. Có thể chỉ công khai port trên loopback của **host**:

~~~bash
docker run --rm \
  -p 127.0.0.1:8080:8080 \
  your-approved-tomcat-image
~~~

Đây là ví dụ về **host port publishing**, không phải cấu hình Connector. Nó cho phép tiến trình trên host kết nối qua host loopback theo cơ chế Docker phù hợp, trong khi không chủ đích mở cổng đó trên mọi interface của host.

Một vài cảnh báo:

- `127.0.0.1` của container khác `127.0.0.1` của host.
- Nếu Tomcat bind chỉ `127.0.0.1` **bên trong container**, một kết nối từ Docker bridge tới container IP có thể không truy cập được.
- `-p 8080:8080` thường làm host port accessible trên nhiều interface tùy Docker và cấu hình hệ thống; kiểm tra bằng thực nghiệm.
- Docker networking và firewall có nhiều chế độ; không tự giả định host firewall frontend kiểm soát mọi đường NAT giống nhau.
- Container cùng network có thể có reachability khác với client bên ngoài host.

Không đưa một image hoặc port mới vào production chỉ bằng lệnh mẫu; dùng artifact được duyệt, kiểm tra rootless mode, khả năng NAT và chính sách mạng thật.

## 19. Kubernetes: Ingress, Service và NetworkPolicy

Trong Kubernetes, một Pod Tomcat thường lắng nghe trên container port như 8080. Kết nối từ Service đến Pod đi qua Pod IP, nên bind `127.0.0.1` trong container thường không phù hợp nếu Pod khác cần truy cập.

Mô hình:

~~~text
Internet
   |
   v
Ingress / Gateway :443
   |
   v
ClusterIP Service :8080
   |
   v
Pod Tomcat :8080
   |
   v
Database Service :5432
~~~

Các thành phần khác nhau:

- **Ingress/Gateway:** điều hướng HTTP/TLS công khai hoặc nội bộ.
- **Service type:** quy định cách dịch vụ được phơi bày (ClusterIP, NodePort, LoadBalancer...).
- **NetworkPolicy:** diễn tả những luồng Pod ingress/egress được phép theo label, namespace, IPBlock và port, nếu CNI thực thi.
- **Pod security/host networking:** ảnh hưởng network namespace và bề mặt tiếp cận.

Ví dụ NetworkPolicy ý tưởng, cho phép Pod mang label `app=edge-proxy` trong namespace phù hợp gọi Tomcat 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-proxy-to-tomcat
spec:
  podSelector:
    matchLabels:
      app: tomcat
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: edge-proxy
      ports:
        - protocol: TCP
          port: 8080
~~~

Đây là ví dụ tối giản. `podSelector` trong `from` mặc định chọn Pod **cùng namespace** với NetworkPolicy; nếu proxy chạy namespace khác, cần dùng namespaceSelector kết hợp podSelector phù hợp. NetworkPolicy chỉ có tác dụng nếu CNI triển khai hỗ trợ và cluster có cấu hình phù hợp. Một policy chỉ có ingress không đồng nghĩa đã hạn chế egress.

Cần kiểm tra Service type và các cổng NodePort/LoadBalancer ngoài ý muốn. Một NetworkPolicy đúng nhưng Service được expose không như dự kiến vẫn có thể tạo rủi ro tùy hạ tầng và implementation.

## 20. IPv6, dual stack và những đường đi bị bỏ sót

Một lỗi hardening thường gặp là chỉ kiểm tra IPv4:

~~~text
0.0.0.0:8080  -> IPv4 wildcard
[::]:8080     -> IPv6 wildcard
127.0.0.1    -> IPv4 loopback
::1          -> IPv6 loopback
~~~

Nếu host có IPv6 public và Tomcat bind `::`, người vận hành có thể vô tình mở cổng qua IPv6 dù firewall IPv4 đã chặn. Ngược lại, việc client kết nối `localhost` có thể ưu tiên `::1` trong khi Connector chỉ bind `127.0.0.1`, tạo lỗi kết nối khó hiểu.

Một số điểm cần kiểm tra:

- Interface IPv6 có địa chỉ public hoặc ULA nào?
- Listener là IPv4-only, IPv6-only hay dual-stack?
- Host firewall có policy tương ứng cho cả IPv4 và IPv6?
- Reverse proxy/backend có dùng DNS AAAA và IPv6 routing không?
- Client health check gọi `localhost`, `127.0.0.1` hay `::1`?

Không mặc định hai wildcard `0.0.0.0` và `::` có cùng semantics trên mọi hệ điều hành. Xem socket thật bằng công cụ OS và thử kết nối từ nguồn phù hợp.

## 21. Kiểm tra listener trên Linux

Trên host Linux có quyền quan sát tiến trình, dùng lệnh đọc-only:

~~~bash
ss -ltnp
ss -ltnp '( sport = :8080 or sport = :8009 )'
~~~

Với `ss -ltnp`:

- `LISTEN` là trạng thái socket server.
- `Local Address:Port` cho biết IP/port đang được bind.
- Thông tin process có thể cần quyền quản trị để hiển thị đầy đủ.
- Không dùng một dòng listener để suy ra mọi chính sách mạng; còn firewall/NAT phía ngoài.

Có thể kiểm tra interface local và route:

~~~bash
ip -brief addr
ip route
ip -6 route
~~~

Để kiểm tra policy firewall hiện hành, dùng công cụ **chỉ đọc** phù hợp:

~~~bash
sudo nft list ruleset
sudo iptables -S
sudo ip6tables -S
~~~

Hệ thống có thể sử dụng nftables, iptables, firewalld, ufw hoặc quy tắc cloud/security group; không chắc tất cả lệnh đều hiện diện. Đừng vội chỉnh firewall từ phiên SSH từ xa: thay đổi không kiểm thử có thể khóa luôn truy cập quản trị.

Khi thấy listener `127.0.0.1:8080`, cần thử thêm từ proxy/host khác để xác nhận đường đi thiết kế. Khi thấy `0.0.0.0:8080`, cần kiểm tra policy chặn các nguồn không được phép.

## 22. Kiểm tra listener trên Windows

Tomcat cũng có thể chạy dạng Windows service. Dùng PowerShell để xem các TCP port đang lắng nghe:

~~~powershell
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -in @(8080, 8009, 8443) } |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Tra cứu process tương ứng:

~~~powershell
Get-Process -Id <PID>
~~~

Ký hiệu `<PID>` là placeholder, thay bằng process ID lấy từ `OwningProcess`. PowerShell có thể cần quyền phù hợp để xem chi tiết.

Để kiểm tra kết nối từ một máy **được phép**:

~~~powershell
Test-NetConnection -ComputerName tomcat.internal.example -Port 8080
~~~

Nếu lệnh báo không kết nối, cần phân biệt lý do: firewall deny, không có route, bind sai interface, listener chưa chạy hay DNS sai. Đừng dùng `Test-NetConnection` thành công để kết luận Connector đã bảo vệ bằng TLS hoặc API yêu cầu authentication.

Windows Defender Firewall, policy của doanh nghiệp và cloud NSG có thể cùng quyết định reachability. Cần kiểm tra toàn bộ đường đi, không chỉ LocalAddress.

## 23. Kiểm thử reachability theo nguồn và đích

Một bộ test tốt kiểm tra **đường đi phải hoạt động** và **đường đi phải bị chặn**.

| Nguồn thử | Đích | Kỳ vọng |
|---|---|---|
| Reverse proxy được phép | Tomcat private IP:8080 | Kết nối TCP và HTTP thành công theo app |
| Máy người dùng Internet | Tomcat backend:8080 | Không thể kết nối trực tiếp |
| Máy trong subnet không được duyệt | Tomcat backend:8080 | Bị chặn |
| Bastion/monitoring được phép | Endpoint quản trị được bảo vệ | Truy cập theo quyền |
| Máy Internet | AJP/JMX/JDWP/shutdown | Không thể truy cập |
| Tomcat | DB/service cần thiết | Kết nối đúng port |
| Tomcat | DB hoặc mạng khác ngoài nhiệm vụ | Bị chặn theo egress policy |

Ví dụ thử HTTP từ nguồn đã được phép:

~~~bash
curl -i --connect-timeout 3 \
  http://10.20.10.5:8080/shop/health
~~~

Nếu Host routing của Tomcat yêu cầu hostname riêng:

~~~bash
curl -i --connect-timeout 3 \
  -H 'Host: shop.example.com' \
  http://10.20.10.5:8080/shop/health
~~~

**HTTP 403/404 là dấu hiệu đã tiếp cận ít nhất một HTTP server**, không phải bằng chứng firewall đã chặn socket. Ngược lại, timeout hoặc connection refused cũng chưa chứng minh chính sách đúng: có thể service đang down hoặc route sai. Kết hợp test reachability, trạng thái listener và log firewall/Connector để chẩn đoán.

Chỉ thử nghiệm những nguồn/đích thuộc quyền vận hành hoặc được phê duyệt. Không dùng quét port đại trà bên ngoài phạm vi hệ thống.

## 24. Nhận diện lỗi khi đổi bind address

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra |
|---|---|---|
| Tomcat không khởi động, lỗi bind | Địa chỉ IP không thuộc host, port đã bị dùng hoặc quyền không đủ | Xem Catalina log, interface address, `ss`/`Get-NetTCPConnection` |
| Proxy trả 502/503 sau khi bind localhost | Proxy ở máy/container khác không truy cập loopback của Tomcat | Xác minh network namespace và địa chỉ backend |
| Truy cập IPv4 được, IPv6 lỗi | Connector/firewall chỉ cấu hình một IP family | Kiểm tra `127.0.0.1` và `::1`, IPv6 listener/routing |
| Backend public vẫn gọi được dù đã sửa address | Có Connector thứ hai, NAT forwarding hoặc sửa nhầm CATALINA_BASE | Kiểm kê mọi listener và đúng instance |
| App chạy trong Docker nhưng host port không vào được | Tomcat bind loopback trong container | Kiểm tra container listener, `docker port`, publishing và mạng |
| Pod không nhận request qua Service | Bind chỉ loopback hoặc selector/NetworkPolicy sai | Kiểm tra Pod IP, EndpointSlice, Service và CNI policy |
| JMX vẫn mở trên public IP | JMX là listener JVM khác Connector | Kiểm tra JVM flags, JMX/RMI port và firewall |
| Manager HTTP 200 từ mạng không được phép | ACL/Valve hoặc network controls thiếu | Kiểm tra nguồn thực tế, auth và proxy |
| Redirect thành HTTP sau đặt proxy | Forwarded headers/RemoteIpValve chưa được thiết lập đúng | Kiểm tra scheme, trusted proxies, Host |
| AJP kết nối lỗi sau hardening | Secret mismatch, proxy IP chưa allow hoặc address không tồn tại | Xem AJP config/secret/firewall và log |
| DB kết nối timeout sau egress deny | Chưa allow đúng DB/port, DNS hoặc route | Dò ma trận dependency và flow logs |
| Chỉ một node hoạt động | IP hardcoded của node khác hoặc security group lệch | Kiểm tra manifest, interface và cấu hình từng node |

Trình tự điều tra nên là **đúng process/instance → IP/port lắng nghe → namespace/interface → route/NAT → firewall/network policy → TLS/proxy → HTTP Host/Context → Servlet**. Làm theo lớp giúp tránh sửa nhầm code ứng dụng khi lỗi thực chất ở network.

## 25. Nguy cơ khi hardcode IP private

Một địa chỉ `10.20.10.5` có thể ổn định trên VM truyền thống nhưng thay đổi khi:

- VM được tái tạo hoặc đổi card mạng.
- Container/Pod được cấp IP mới.
- Failover chuyển service sang node khác.
- Một môi trường staging/production có subnet khác.
- Một deployment chạy nhiều replica nhưng dùng chung file cấu hình.

Nếu Connector bind IP **không có trên host**, server có thể không khởi động. Vì vậy, cần chọn chính sách theo lifecycle hạ tầng:

- VM ổn định có interface backend rõ ràng: bind IP private cụ thể, cùng firewall ACL.
- Pod/container IP động: bind interface phù hợp/wildcard trong namespace và dùng NetworkPolicy/security group/Service để giới hạn reachability.
- Reverse proxy local: loopback nếu cùng namespace, giảm nhu cầu IP động.

Đừng nhúng IP của một node vào WAR để ứng dụng tự quyết định Listener; Connector thuộc cấu hình Tomcat instance. Tách cấu hình hạ tầng khỏi artifact nghiệp vụ và quản lý bằng pipeline, template hoặc secret/config system được kiểm soát.

## 26. Kế hoạch thay đổi và rollback

Vì bind address ảnh hưởng trực tiếp đến khả năng truy cập, một thay đổi nhỏ trong `server.xml` có thể làm ngừng phục vụ hoàn toàn.

Quy trình đề xuất:

1. Kiểm kê toàn bộ listener của JVM, host và container; ghi port/IP, owner và nhu cầu mạng.
2. Vẽ sơ đồ request path và ma trận source–destination.
3. Chọn binding/ACL mục tiêu, kiểm tra địa chỉ thuộc host và các proxy có thể truy cập.
4. Sao lưu cấu hình instance và ghi commit/release tương ứng.
5. Kiểm thử trên staging cùng topology, bao gồm IPv6 và health checker.
6. Với hệ thống nhiều node, đưa một node ra khỏi load balancer và cập nhật canary.
7. Restart/redeploy theo cách Tomcat/service manager hỗ trợ; quan sát lỗi bind.
8. Test kết nối được phép **và** bị cấm; kiểm tra HTTP response và logs.
9. Đưa canary trở lại pool sau khi readiness đạt, theo dõi 4xx/5xx và latency.
10. Mở rộng rolling rollout, ghi nhận cấu hình/flow test sau khi hoàn tất.

Kế hoạch rollback phải nêu rõ cách **khôi phục địa chỉ/cổng trước đó** và đường truy cập quản trị nếu proxy không vào được backend. Khi thay firewall từ xa, chuẩn bị console/bastion độc lập hoặc cơ chế rollback theo thời gian do nền tảng hỗ trợ để tránh tự khóa hệ thống.

Không thay cùng lúc bind address, DNS, certificate, firewall, proxy và số replica nếu không có kiểm thử phân biệt nguyên nhân. Tách thay đổi giúp chẩn đoán và rollback an toàn hơn.

## 27. Giám sát khả năng phơi bày của dịch vụ

Đừng chỉ kiểm tra listener một lần khi cài đặt. Theo dõi thay đổi theo thời gian:

- Danh sách socket listening IP:port và process owner.
- Quy tắc firewall/security group/network policy có thay đổi ngoài kế hoạch không.
- Endpoint công khai từ các vùng thử nghiệm được phép.
- Truy cập HTTP backend trực tiếp bỏ qua proxy (nếu đáng lẽ phải bị chặn).
- Số lần kết nối AJP/JMX/debug không mong đợi.
- Sự kiện thay đổi cấu hình, restart và lỗi bind.
- Mức độ tương đồng giữa các node (configuration drift).
- Đường outbound bất thường từ tiến trình ứng dụng.

Một inventory hiệu quả nên gắn listener với **tên dịch vụ, mục đích, owner, môi trường, mức độ nhạy cảm và tập nguồn được phép**. Nếu phát hiện socket mới do thư viện APM, Java agent hoặc cấu hình debug, đội vận hành phải có quy trình xác nhận trước khi chấp nhận là bình thường.

## 28. Những hiểu lầm hay gặp

**“Đã bind IP private nên Internet không vào được.”** Không chắc. VPN, NAT, peering, load balancer hoặc route có thể tạo đường đến IP private. Cần kiểm tra security group/firewall thực tế.

**“Chỉ mở 8080 qua proxy nên mọi endpoint của Tomcat đều an toàn.”** Không đủ. AJP, JMX, debug, shutdown và các service ngoài Connector có thể có port riêng.

**“Bind 127.0.0.1 trong Docker nghĩa là host chỉ mở localhost.”** Sai về network namespace. Loopback container khác loopback host; host port publishing và container listener phải được xem riêng.

**“RemoteIpValve sẽ chặn client bypass proxy.”** Không. Nó xử lý thông tin forwarded client IP/protocol theo trust configuration; chặn kết nối trực tiếp là việc của network control.

**“Firewall đã chặn nên không cần authentication.”** Không. Khi một workload bên trong mạng bị chiếm quyền hoặc chính sách firewall thay đổi, authentication/authorization và TLS vẫn là lớp phòng vệ cần thiết.

**“Tắt autoDeploy hoặc thay đổi context path là hardening mạng.”** Không. Chúng là chính sách triển khai/định tuyến ứng dụng, không thay thế bind address hay ACL.

**“Test HTTP 200 từ proxy là đủ.”** Không. Cần negative test từ nguồn không được phép và kiểm tra tất cả interface, IP family, Connector và cổng quản trị.

## 29. Checklist hardening trước production

**Connector và hệ thống**

- Xác nhận đúng `CATALINA_BASE`, `server.xml`, Service/Connector và tiến trình JVM.
- Chỉ bật Connector cần thiết, với address/port phù hợp topology.
- Tránh wildcard trên host nhiều interface nếu không có network policy tương ứng.
- Kiểm tra cả IPv4 và IPv6; không bỏ sót dual-stack listener.
- Vô hiệu hóa AJP và shutdown port nếu không dùng, theo cơ chế Tomcat hỗ trợ.
- Bảo vệ JMX, JDWP/debug và metrics listener nằm ngoài cấu hình Connector.
- Giới hạn Tomcat Manager/Host Manager hoặc không triển khai nếu không cần.

**Mạng và proxy**

- Định nghĩa ma trận source–destination–port, áp dụng deny-by-default nơi thích hợp.
- Firewall/security group chỉ cho edge proxy truy cập backend HTTP/HTTPS.
- Phân đoạn data và management network; kiểm soát cả egress cần thiết.
- Nếu có TLS termination ở proxy, chặn bypass và cấu hình forwarded headers chỉ từ nguồn tin cậy.
- Trong container/Kubernetes, kiểm tra host port publishing, Service type và NetworkPolicy được CNI thực thi.
- Xác minh quyền truy cập từ nguồn hợp lệ **và** nguồn bị chặn.

**Vận hành**

- Lưu cấu hình có version, xét duyệt thay đổi firewall/bind và có rollback.
- Canaries/rolling update để giảm ảnh hưởng khi đổi listener.
- Theo dõi socket inventory, configuration drift và các truy cập bất thường.
- Kiểm tra log khi Tomcat không bind được, tránh kết luận sai là lỗi Java application.
- Định kỳ rà soát cổng và các ngoại lệ mạng không còn cần thiết.

## 30. Kết luận

Giới hạn địa chỉ lắng nghe là bước hardening cụ thể để giảm bề mặt kết nối tới Apache Tomcat. Nhưng `address` của Connector chỉ điều khiển **địa chỉ đích cục bộ mà tiến trình bind**, chứ không phải danh sách client được phép. Bảo vệ thực sự cần kết hợp bind phù hợp, firewall/ACL, phân đoạn mạng, bảo mật giao thức và xác thực ứng dụng.

Trong production, hãy xem xét cả HTTP/HTTPS, AJP, shutdown, JMX, remote debug, container/Kubernetes networking và reverse proxy. Một Tomcat instance được bảo vệ tốt là instance có **mỗi listener được kiểm kê, mỗi đường kết nối được phê duyệt, mỗi endpoint nhạy cảm có lớp bảo vệ phù hợp và mọi thay đổi đều được kiểm thử cả chiều cho phép lẫn chiều từ chối**.
