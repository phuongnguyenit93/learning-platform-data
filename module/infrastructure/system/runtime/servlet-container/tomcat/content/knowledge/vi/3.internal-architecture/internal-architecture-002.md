# Service và quan hệ giữa Connector với Engine

Trong Tomcat, `Service` là thành phần ghép một `Engine` với một hoặc nhiều `Connector`. Connector tiếp nhận kết nối mạng và xử lý giao thức như HTTP; Engine nhận request đã được chuyển vào container và định tuyến đến virtual host, web application rồi servlet tương ứng. Service giữ mối liên hệ giữa hai phía để một Engine có thể phục vụ ứng dụng qua nhiều cổng hoặc nhiều kiểu kết nối.

Quan hệ này là nền tảng để đọc và thiết kế `server.xml`. Nếu hiểu nhầm Connector là nơi chọn servlet, hoặc nghĩ mỗi Connector cần một Engine riêng, cấu hình sẽ khó mở rộng và việc tìm lỗi thường bắt đầu sai tầng. Bài học thuộc module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, nơi ta tìm hiểu kiến trúc và vận hành Tomcat từ connector, vòng đời servlet, classloader, WAR đến session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production.

## 1. Nhìn tổng thể cây thành phần

Tomcat tổ chức các thành phần chính theo cấu trúc phân cấp. Ở mức cần dùng để hiểu quan hệ Connector–Engine, cây cấu hình có dạng:

```text
Server
├── Service "Catalina"
│   ├── Connector :8080 (HTTP)
│   ├── Connector :8443 (HTTPS)
│   └── Engine "Catalina"
│       ├── Host "localhost"
│       │   ├── Context "/app-a"
│       │   │   └── Wrapper -> Servlet
│       │   └── Context "/app-b"
│       │       └── Wrapper -> Servlet
│       └── Host "shop.example.test"
│           └── Context "/"
└── Service "Internal"
    ├── Connector :9080 (HTTP nội bộ)
    └── Engine "InternalEngine"
        └── Host ...
```

Sơ đồ minh họa một cấu hình có hai Service. Service `Catalina` có hai Connector cùng đưa request đến một Engine; Service `Internal` có Connector và Engine riêng. Tên, cổng và số lượng trong sơ đồ chỉ là ví dụ thiết kế.

| Thành phần | Trách nhiệm chính | Không chịu trách nhiệm chính về |
|---|---|---|
| `Server` | Gốc của cấu hình Tomcat; quản lý các Service và vòng đời tổng thể | Phân tích HTTP hoặc chọn servlet cho từng request |
| `Service` | Ghép một Engine với các Connector thuộc Service đó | Tự phân tích URL hay thực thi servlet |
| `Connector` | Mở endpoint mạng, xử lý giao thức và chuyển request vào container | Chọn web application và servlet cuối cùng |
| `Engine` | Điểm vào cấp cao của Catalina; định tuyến request đến Host | Chấp nhận socket TCP và giải mã TLS |
| `Host` | Đại diện virtual host, chọn Context theo host và context path | Quản lý listener mạng |
| `Context` | Đại diện một web application | Lắng nghe cổng HTTP riêng |
| `Wrapper` | Đại diện một servlet trong Context | Quản lý kết nối TCP |

Trong cấu hình thông thường, một tiến trình Tomcat có một Server cấp cao và một hoặc nhiều Service. Một Service có đúng một Engine cùng một hoặc nhiều Connector. Các Connector trong cùng Service dùng chung Engine đó.

## 2. Server và Service: phạm vi quản lý

### 2.1. Server là gốc của một cấu hình Tomcat

`Server` là thành phần cấp cao nhất trong mô hình Catalina. Nó chứa các Service và quản lý vòng đời của chúng. Trong cài đặt Tomcat độc lập thông thường, cấu hình `server.xml` định nghĩa một Server cho instance đang chạy.

Ví dụ phần tử gốc:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Listener, GlobalNamingResources, Service ... -->
</Server>
```

Thuộc tính `port` trong ví dụ là cổng shutdown của cấu hình truyền thống, không phải cổng HTTP của ứng dụng. Nếu cổng shutdown được bật, cần bảo vệ nó khỏi truy cập mạng không tin cậy; tùy phiên bản và cách triển khai, tổ chức có thể cấu hình tắt cơ chế này. Không được nhầm cổng này với cổng `8080` của một HTTP Connector.

Server cũng là nơi đặt một số thành phần có phạm vi toàn instance, chẳng hạn Listener hoặc `GlobalNamingResources`. Vì vậy, thay đổi ở cấp Server có thể tác động đến nhiều Service trong cùng instance.

### 2.2. Service là ranh giới ghép Connector với Engine

Một Service nhóm các Connector có cùng điểm xử lý cấp container là một Engine. Service không tự tạo thêm một tầng định tuyến URL; nó xác định các đầu vào mạng nào sẽ đưa request đến Engine nào.

Có thể hình dung Service như một cụm đầu vào và bộ xử lý:

```text
             Service "Catalina"
      ┌──────────────┼──────────────┐
      │              │              │
  HTTP :8080    HTTPS :8443    HTTP/2 qua TLS
      │              │              │
      └──────────────┴──────────────┘
                     │
               Engine "Catalina"
                     │
             Host -> Context -> Servlet
```

Hai Connector có thể khác cổng, giao thức, cấu hình TLS hoặc thuộc tính kết nối nhưng vẫn phục vụ cùng một tập web application thông qua Engine chung. Đây là lý do thường không cần tạo một Engine riêng chỉ để mở thêm cổng HTTPS cho ứng dụng đang chạy HTTP.

Service cũng quản lý vòng đời của Engine và Connector mà nó sở hữu. Khi Service khởi động, các thành phần của nó được khởi tạo theo trình tự để container sẵn sàng trước khi nhận request. Khi dừng, các điểm tiếp nhận kết nối được đóng và thành phần xử lý được dừng theo vòng đời của container.

## 3. Connector làm gì trước khi request đến Engine?

Connector là cầu nối giữa mạng và Catalina. Một Connector được cấu hình với cổng lắng nghe, giao thức, cách xử lý kết nối, timeout và các giới hạn tài nguyên. Ví dụ, HTTP Connector thường dùng một protocol handler của Coyote để xử lý HTTP/1.1; cấu hình HTTP/2 có thể bổ sung hỗ trợ HTTP/2 tùy phiên bản Tomcat và điều kiện TLS.

### 3.1. Các bước xử lý ở phía Connector

Ở mức khái niệm, một request đi qua Connector theo các bước:

1. Endpoint mở socket trên địa chỉ và cổng được cấu hình, sau đó chấp nhận kết nối từ client hoặc reverse proxy.
2. Bộ xử lý giao thức đọc dữ liệu từ kết nối. Với HTTP, nó phân tích request line hoặc frame, header và phần body theo giao thức tương ứng.
3. Cấu hình TLS, nếu có, thực hiện handshake và giải mã dữ liệu trước khi xử lý HTTP ở tầng trên.
4. Connector/Coyote tạo biểu diễn request và response nội bộ.
5. Adapter nối Coyote với Catalina, chuyển request vào Engine của Service chứa Connector.

Với NIO connector, Tomcat có thể dùng Acceptor để nhận kết nối và Poller để theo dõi trạng thái I/O không chặn. Các request sau đó được xử lý bởi luồng thực thi phù hợp. Chi tiết thread và endpoint thay đổi theo protocol handler, phiên bản Tomcat và cấu hình; không nên suy ra rằng mỗi kết nối luôn chiếm một thread trong suốt thời gian tồn tại.

```mermaid
sequenceDiagram
    participant Client
    participant Endpoint as Connector Endpoint
    participant Coyote as Protocol Handler / Coyote
    participant Adapter as Coyote Adapter
    participant Engine as Catalina Engine
    Client->>Endpoint: TCP connection
    Endpoint->>Coyote: Socket / byte stream
    Coyote->>Coyote: TLS và phân tích HTTP
    Coyote->>Adapter: Request / Response nội bộ
    Adapter->>Engine: Chuyển request vào container
    Engine-->>Adapter: Kết quả xử lý
    Adapter-->>Coyote: Response
    Coyote-->>Client: HTTP response
```

Sơ đồ tập trung vào đường đi chính. Thực tế có thể có proxy, bộ lọc mạng, xử lý bất đồng bộ, nhiều lần đọc/ghi và các tầng Pipeline bên trong Catalina.

### 3.2. Cấu hình Connector thường gặp

Ví dụ HTTP Connector:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
```

Các thuộc tính đáng chú ý:

| Thuộc tính | Ý nghĩa |
|---|---|
| `port` | Cổng mà Connector lắng nghe; có thể dùng `address` để giới hạn địa chỉ bind |
| `protocol` | Protocol handler, chẳng hạn HTTP/1.1 NIO hoặc cấu hình HTTP/2 phù hợp |
| `connectionTimeout` | Thời gian chờ kết nối/đọc request theo ngữ nghĩa của Connector và phiên bản |
| `redirectPort` | Cổng HTTPS đích được dùng khi ràng buộc bảo mật của ứng dụng yêu cầu transport guarantee |
| `maxConnections` | Giới hạn kết nối được xử lý/giữ bởi endpoint |
| `acceptCount` | Kích thước hàng đợi kết nối chờ khi giới hạn xử lý đã đạt |
| `maxThreads` | Giới hạn luồng xử lý request khi Connector dùng executor nội bộ |

`redirectPort` không có nghĩa mọi request HTTP đều tự động được chuyển sang HTTPS. Nó được dùng trong xử lý ràng buộc bảo mật yêu cầu kênh truyền an toàn. Chuyển hướng toàn bộ HTTP sang HTTPS thường được cấu hình ở reverse proxy hoặc bằng chính sách phù hợp của ứng dụng.

Các giá trị mặc định và thuộc tính được hỗ trợ có thể khác giữa các phiên bản Tomcat hoặc loại Connector. Cần kiểm tra tài liệu đúng phiên bản trước khi áp dụng cấu hình production.

## 4. Engine nhận request và định tuyến đến Host

Engine là điểm vào cao nhất của cây Container trong Catalina. Sau khi nhận request từ Connector qua Adapter, Engine dùng thông tin request để chọn Host phù hợp, thường dựa trên tên server trong HTTP `Host` header và cấu hình virtual host mặc định.

Ví dụ Engine:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps" />
    <Host name="shop.example.test" appBase="shop-apps" />
</Engine>
```

Nếu request có Host là `shop.example.test`, Engine tìm Host tương ứng. Nếu không có Host phù hợp, Engine dùng `defaultHost` theo cấu hình. Sau đó Host chọn Context dựa trên context path; Context tiếp tục chọn Wrapper/servlet dựa trên servlet mapping.

Luồng định tuyến ở tầng container có thể tóm tắt:

```text
Connector
   |
   v
Service -> Engine
             |
             v
          Host (virtual host)
             |
             v
          Context (web application)
             |
             v
          Wrapper (Servlet)
```

Engine không mở cổng TCP và không tự giải mã TLS. Những việc đó thuộc về Connector và các thành phần mạng liên quan. Ngược lại, Connector không lựa chọn servlet dựa trên URL; việc chọn Host, Context và Wrapper thuộc cây Container của Catalina.

### 4.1. Host header và TLS SNI là hai thời điểm khác nhau

Khi HTTPS được dùng, cần phân biệt lựa chọn chứng thư TLS và lựa chọn virtual host HTTP:

- SNI (Server Name Indication) được gửi trong TLS handshake để phía server chọn cấu hình TLS/chứng thư phù hợp với tên miền trước khi HTTP request được giải mã.
- HTTP `Host` header nằm trong request HTTP sau khi kết nối TLS được thiết lập; Engine dùng thông tin này để chọn Host trong cây Catalina.

Hai tên thường giống nhau nhưng phục vụ hai bước khác nhau. Cấu hình SSLHostConfig và cấu hình Host của Engine phải phù hợp với tên miền mà hệ thống phục vụ.

## 5. Một Service với nhiều Connector: trường hợp sử dụng

Đây là mô hình phổ biến khi một nhóm ứng dụng cần được truy cập qua nhiều cổng hoặc giao thức nhưng vẫn dùng chung một cây Engine/Host/Context.

### 5.1. HTTP và HTTPS phục vụ cùng ứng dụng

Một Service có thể có Connector HTTP ở cổng 8080 và Connector HTTPS ở cổng 8443. Cả hai cùng chuyển request đến một Engine. Ứng dụng ở Context `/portal` vì vậy có thể được truy cập qua cả hai đường vào, tùy chính sách mạng và bảo mật.

```xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000"
        redirectPort="8443" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true">
        <SSLHostConfig>
            <Certificate
                certificateKeystoreFile="${tomcat.keystore.path}"
                certificateKeystorePassword="${tomcat.keystore.password}" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Đây là ví dụ cấu trúc, không phải cấu hình hoàn chỉnh cho mọi phiên bản. Cách truyền secret trong thực tế cần dùng cơ chế quản lý secret của môi trường; không commit mật khẩu keystore vào `server.xml` hoặc repository. Cần kiểm tra cấu hình TLS, certificate chain, protocol và cipher suite theo chính sách bảo mật.

### 5.2. Connector nội bộ và Connector bên ngoài

Một ứng dụng có thể cần endpoint công khai qua reverse proxy và endpoint nội bộ dành cho kiểm tra sức khỏe hoặc traffic quản trị. Có thể cấu hình nhiều Connector trong cùng Service nếu các endpoint thực sự cần đi vào cùng Engine. Khi làm vậy:

- Dùng `address` hoặc network policy/firewall để giới hạn địa chỉ có thể kết nối.
- Không xem một cổng khác là ranh giới bảo mật nếu nó vẫn chạy trong cùng process và dùng cùng cây ứng dụng.
- Xác thực và phân quyền endpoint nội bộ ở tầng ứng dụng hoặc proxy.
- Đảm bảo health check không vô tình phơi endpoint nhạy cảm ra mạng công khai.

Nếu mục tiêu là cô lập workload hoặc quyền truy cập mạnh, nên xem xét process hoặc container riêng thay vì chỉ thêm một Connector.

## 6. Nhiều Service trong một Server

Tomcat cho phép một Server chứa nhiều Service. Mỗi Service có Engine riêng và các Connector riêng. Mô hình này hữu ích khi một instance cần nhiều nhóm đầu vào với cấu hình định tuyến hoặc tập ứng dụng khác nhau.

Ví dụ giản lược:

```xml
<Server port="-1">
    <Service name="Public">
        <Connector port="8080" protocol="HTTP/1.1" />
        <Engine name="PublicEngine" defaultHost="public.example.test">
            <Host name="public.example.test" appBase="public-apps" />
        </Engine>
    </Service>

    <Service name="Private">
        <Connector
            port="9080"
            address="127.0.0.1"
            protocol="HTTP/1.1" />
        <Engine name="PrivateEngine" defaultHost="localhost">
            <Host name="localhost" appBase="private-apps" />
        </Engine>
    </Service>
</Server>
```

Ví dụ này minh họa hai Service độc lập về liên kết Connector–Engine. Cổng `9080` được bind vào loopback để chỉ nhận kết nối nội bộ trên máy; trong production vẫn cần kiểm tra network namespace, proxy và các đường truy cập khác. `port="-1"` minh họa việc tắt cổng shutdown truyền thống ở Server; hãy kiểm tra khả năng và cách cấu hình theo phiên bản đang chạy.

Nhiều Service trong một Server vẫn dùng chung tiến trình JVM và tài nguyên cấp process như CPU, heap, garbage collector và hệ điều hành. Một lỗi nghiêm trọng trong process có thể ảnh hưởng mọi Service. Vì vậy, Service giúp tổ chức các đường vào và cây Engine; nó không thay thế ranh giới cô lập ở cấp process/container.

## 7. Phân biệt ba cấu trúc cấu hình thường bị nhầm

| Nhu cầu | Cấu trúc thường phù hợp | Lý do |
|---|---|---|
| Cùng ứng dụng nhận HTTP và HTTPS | Một Service, nhiều Connector, một Engine | Nhiều đường vào dùng chung cây Host/Context |
| Các nhóm endpoint cần cây ứng dụng/virtual host riêng | Một Server, nhiều Service; mỗi Service có Engine riêng | Tách liên kết Connector–Engine và phạm vi định tuyến |
| Cần cô lập lỗi, tài nguyên hoặc lịch triển khai | Nhiều Tomcat instance/process/container | Service trong cùng Server vẫn chung JVM |

Không cần tạo Service mới chỉ vì muốn thêm một cổng. Cũng không nên tạo Connector mới để cố tách ứng dụng nếu yêu cầu thực sự là cô lập tiến trình. Hãy bắt đầu từ câu hỏi: request cần đi vào cùng một cây ứng dụng hay một cây khác, và cần ranh giới cô lập ở cấp nào?

## 8. Trình tự lần theo request khi debug

Khi một request không đến được ứng dụng hoặc vào nhầm web application, lần theo các tầng theo đúng thứ tự giúp thu hẹp phạm vi nhanh hơn.

### Bước 1: Kiểm tra kết nối và Connector

- Địa chỉ bind và cổng có đúng không? Connector có đang được khởi tạo thành công không?
- Client kết nối trực tiếp hay qua proxy/load balancer?
- Firewall, network policy, DNS và routing có cho phép kết nối không?
- TLS handshake, chứng thư, SNI và giao thức có phù hợp không?
- Log có lỗi bind port, lỗi protocol handler hoặc giới hạn connection không?

Nếu không thiết lập được TCP, hãy bắt đầu ở mạng và Endpoint. Nếu TCP thành công nhưng TLS thất bại, tập trung vào TLS Connector và chứng thư. Nếu kết nối thành công nhưng HTTP trả lỗi trước khi vào ứng dụng, kiểm tra protocol handler, giới hạn kết nối và log của Tomcat.

### Bước 2: Xác định đúng Service và Engine

Kiểm tra Connector nằm bên trong Service nào trong `server.xml`. Connector đó chỉ chuyển request đến Engine của chính Service ấy. Không thể giả định một Connector sẽ đi đến mọi Engine trong Server.

Nếu request tới đúng cổng nhưng vào sai tập ứng dụng, kiểm tra quan hệ Service–Connector–Engine trước khi chỉnh servlet mapping.

### Bước 3: Kiểm tra Host và Context

- `Host` header có đúng tên virtual host không?
- Engine có `defaultHost` phù hợp không?
- Host tương ứng có được khai báo và có appBase đúng không?
- Context path của WAR hoặc Context có đúng không?
- Ứng dụng có được deploy thành công không?

### Bước 4: Kiểm tra servlet mapping và ứng dụng

Khi request đã vào đúng Context, kiểm tra URL mapping của servlet, filter, security constraint và logic ứng dụng. Lúc này lỗi thường nằm ở tầng Catalina thấp hơn hoặc trong ứng dụng, không phải ở Connector.

### Bước 5: Đối chiếu log và metrics

Access log giúp xác nhận request đã đến Connector nào nếu log format và topology được thiết kế để phân biệt. Log container cho biết lỗi khởi tạo Service, Connector, Engine, Host hoặc Context. JMX/metrics hỗ trợ kiểm tra thread, connection, trạng thái request và tài nguyên. Hãy đối chiếu timestamp giữa proxy, Tomcat và ứng dụng để nhận diện request bị dừng ở tầng nào.

## 9. Các lỗi cấu hình và hiểu nhầm phổ biến

**Tạo hai Connector và kỳ vọng chúng tự động có hai bộ ứng dụng khác nhau.** Nếu cả hai nằm trong cùng Service, chúng cùng đưa request đến một Engine. Muốn có cây Engine khác, phải thiết kế Service tương ứng.

**Tạo hai Service để có hai cổng HTTP/HTTPS cho cùng một ứng dụng.** Việc này thường không cần thiết; một Service với hai Connector là cấu trúc đơn giản hơn nếu cả hai đường vào dùng chung Engine.

**Cho rằng Connector chọn servlet dựa trên URL.** Connector xử lý kết nối và giao thức. Engine, Host, Context và Wrapper mới thực hiện định tuyến ở tầng container.

**Cho rằng `redirectPort` tự chuyển mọi HTTP request sang HTTPS.** Thuộc tính này liên quan đến transport guarantee của security constraint. Redirect toàn bộ cần được cấu hình rõ ràng ở proxy hoặc ứng dụng.

**Dùng nhiều Service như một cơ chế cách ly bảo mật.** Nhiều Service vẫn có chung JVM và tài nguyên process. Không dùng chúng thay cho container/process boundary khi cần cô lập mạnh.

**Sửa `server.xml` nhưng không kiểm tra cấu hình thực tế sau restart.** XML có thể sai cấu trúc, cổng có thể bị chiếm hoặc Connector không khởi tạo được. Luôn đọc log khởi động và thử request qua từng endpoint sau thay đổi.

## 10. Checklist thiết kế Service và Connector

Trước khi đưa cấu hình vào production, hãy xác nhận:

- [ ] Mỗi Service có đúng một Engine và các Connector thuộc Service đã được xác định rõ.
- [ ] Mỗi Connector được đặt trong đúng Service và dùng đúng protocol handler.
- [ ] Đã xác định cổng, địa chỉ bind, TLS, proxy và các header chuyển tiếp.
- [ ] `maxConnections`, `acceptCount`, thread/executor và timeout phù hợp với tải dự kiến.
- [ ] `redirectPort` được hiểu đúng theo security constraint, không dùng thay cho chính sách redirect chung.
- [ ] Engine có `defaultHost` và các Host tương ứng được cấu hình chính xác.
- [ ] Context path và servlet mapping đã được kiểm tra qua từng Connector cần phục vụ.
- [ ] Các cổng nội bộ và quản trị được giới hạn ở mạng đáng tin cậy.
- [ ] Đã đọc log khởi động, xác nhận trạng thái Connector/Engine và thử nghiệm cả HTTP lẫn HTTPS.
- [ ] Nếu cần cô lập mạnh, kiến trúc đã đánh giá nhiều process hoặc container thay vì chỉ thêm Service.

## 11. Kết luận

Quan hệ quan trọng nhất cần nhớ là: **Service ghép một Engine với một hoặc nhiều Connector**. Connector nhận kết nối và xử lý giao thức; Engine nhận request từ Connector và đưa nó vào cây Catalina để chọn Host, Context và servlet. Nhờ đó, một Service có thể mở nhiều đường vào nhưng vẫn dùng chung một cây ứng dụng.

Khi cần phân chia các cây ứng dụng, có thể dùng nhiều Service với Engine riêng trong cùng Server. Khi cần cô lập tài nguyên, lỗi hoặc vòng đời triển khai, hãy đánh giá ranh giới process/container. Hiểu đúng ba mức lựa chọn này giúp cấu hình Tomcat dễ vận hành, dễ debug và phù hợp hơn với yêu cầu production.
