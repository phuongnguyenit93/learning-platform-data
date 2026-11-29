# Engine và lựa chọn máy chủ ảo

Apache Tomcat có thể phục vụ nhiều website hoặc ứng dụng web trên cùng một địa chỉ IP và cổng. Để làm được điều đó, Tomcat dùng **Engine** và các **Host** con để xác định request thuộc về máy chủ ảo nào. Sau khi chọn Host, Tomcat tiếp tục định tuyến theo đường dẫn URL tới Context và Servlet tương ứng.

Hiểu đúng vai trò của Engine, Host, alias và default host giúp cấu hình nhiều tên miền trên một Tomcat, xử lý lỗi request đi nhầm ứng dụng và kiểm soát ranh giới giữa các website.

## 1. Engine nằm ở đâu trong kiến trúc Tomcat?

Cây thành phần chính của Tomcat có thể biểu diễn như sau:

```text
Server
└── Service
    ├── Connector(s)
    └── Engine
        ├── Host: shop.example.com
        │   ├── Context: /
        │   │   ├── Wrapper: servlet mapping
        │   │   └── ...
        │   └── Context: /api
        │       └── ...
        └── Host: admin.example.com
            └── Context: /
                └── ...
```

Mỗi thành phần có trách nhiệm riêng:

| Thành phần | Vai trò |
|---|---|
| `Server` | Đại diện cho toàn bộ Tomcat instance, quản lý các Service và vòng đời cấp cao |
| `Service` | Kết nối một Engine với một hoặc nhiều Connector |
| `Connector` | Lắng nghe cổng mạng, tiếp nhận dữ liệu và chuyển request vào container |
| `Engine` | Container cấp cao xử lý request từ các Connector của Service và chọn Host |
| `Host` | Đại diện cho một máy chủ ảo, thường gắn với một hoặc nhiều tên miền |
| `Context` | Đại diện cho một ứng dụng web được triển khai trong Host |
| `Wrapper` | Đại diện cho một Servlet cụ thể bên trong Context |

Trong cấu hình Tomcat thông dụng, `Engine` được khai báo bên trong `Service`. Một Service có một Engine và có thể có nhiều Connector. Những Connector đó cùng đưa request vào Engine của Service. Một Server có thể chứa nhiều Service, mỗi Service có Engine riêng.

Engine là một Container trong Catalina. Cài đặt mặc định thường dùng `org.apache.catalina.core.StandardEngine`. Engine tổ chức các Host con và tham gia pipeline xử lý request ở cấp cao nhất. Nó không phải một tiến trình hay một cổng mạng riêng.

## 2. Máy chủ ảo là gì?

Máy chủ ảo (*virtual host*) cho phép một máy chủ vật lý hoặc một Tomcat instance phục vụ nhiều tên miền. Ví dụ, cùng một IP và cổng có thể phục vụ:

- `shop.example.com` cho website bán hàng.
- `admin.example.com` cho trang quản trị.
- `api.example.com` cho API của hệ thống.

DNS của các tên miền có thể cùng trỏ về một địa chỉ IP. Khi client gửi request, tên máy chủ được gửi trong thông tin HTTP giúp Tomcat biết website nào được yêu cầu.

Tomcat chủ yếu thực hiện virtual hosting theo tên (*name-based virtual hosting*). Thành phần `Host` là biểu diễn logic của từng máy chủ ảo. Nó không nhất thiết có IP, cổng TCP hay JVM riêng.

Một Host có thể chứa nhiều ứng dụng web. Ví dụ, Host `shop.example.com` có thể chứa ứng dụng ở đường dẫn `/`, `/api` và `/reports`. Một Host khác có thể triển khai một ứng dụng khác cũng ở đường dẫn `/`.

Điều này có nghĩa là cùng một context path có thể tồn tại ở nhiều Host. Request `https://shop.example.com/` và `https://admin.example.com/` có thể đi tới hai ứng dụng khác nhau dù phần đường dẫn đều là `/`.

## 3. Tomcat lựa chọn Host như thế nào?

Việc lựa chọn Host diễn ra trong quá trình định tuyến request. Có thể tách thành các bước sau:

1. **DNS:** tên miền được phân giải thành địa chỉ IP. DNS giúp client tìm máy chủ mạng, nhưng không tự chọn ứng dụng bên trong Tomcat.
2. **Kết nối:** client thiết lập TCP tới địa chỉ IP và cổng của Connector.
3. **TLS (nếu dùng HTTPS):** trong TLS handshake, client thường gửi SNI (*Server Name Indication*) để cho máy chủ biết tên máy chủ mà client muốn truy cập. Tomcat có thể dùng tên này để chọn cấu hình chứng thư TLS phù hợp.
4. **HTTP request:** sau khi thiết lập kết nối, client gửi request có trường `Host` trong HTTP/1.1. Với HTTP/2, thông tin tên máy chủ được thể hiện qua pseudo-header `:authority`.
5. **Engine và Mapper:** Tomcat dùng tên máy chủ trong request để tìm Host có tên khớp hoặc có alias tương ứng.
6. **Host và Context:** sau khi chọn Host, Tomcat dùng đường dẫn URI để tìm Context, rồi dùng quy tắc mapping để chọn Wrapper/Servlet.

Sơ đồ khái quát:

```mermaid
flowchart TD
    A[Client truy cập URL] --> B[DNS phân giải tên miền]
    B --> C[Kết nối tới IP và cổng Connector]
    C --> D{HTTPS?}
    D -- Có --> E[TLS SNI chọn cấu hình chứng thư]
    D -- Không --> F[Đọc HTTP request]
    E --> F
    F --> G[Đọc Host hoặc :authority]
    G --> H[Engine / Mapper tìm Host]
    H --> I{Có Host khớp tên hoặc alias?}
    I -- Có --> J[Chọn Host tương ứng]
    I -- Không --> K[Chọn defaultHost]
    J --> L[Ánh xạ URI tới Context]
    K --> L
    L --> M[Ánh xạ URL tới Wrapper / Servlet]
    M --> N[Filter và Servlet xử lý]
```

SNI và HTTP Host có liên quan nhưng đảm nhiệm hai thời điểm khác nhau. SNI được gửi trong TLS handshake, trước khi HTTP request được truyền. Trường HTTP Host được dùng để định tuyến request ở tầng HTTP. Cấu hình alias trong Host không tự tạo chứng thư TLS cho alias đó; chứng thư phải bao phủ tên miền cần truy cập và được cấu hình phù hợp ở Connector.

### Host name, alias và defaultHost

Ba khái niệm này cần được phân biệt:

- **Host name:** tên chính của máy chủ ảo, được khai báo bằng thuộc tính `name` của phần tử `Host`.
- **Alias:** tên miền bổ sung được chấp nhận và ánh xạ vào cùng Host. Alias không tạo ra Host mới và không tạo ứng dụng web mới.
- **defaultHost:** Host dự phòng của Engine. Khi tên máy chủ trong request không khớp Host hoặc alias đã khai báo, Engine có thể chuyển request tới Host mặc định.

Giá trị `defaultHost` của Engine phải trỏ tới tên của một Host đã được cấu hình trong Engine đó. Hãy chọn một Host mặc định có hành vi an toàn khi nhận request không mong muốn; không nên để request với Host header lạ vô tình truy cập website nhạy cảm.

## 4. Cấu hình nhiều Host trong server.xml

Ví dụ dưới đây khai báo một Service có một Connector HTTP và một Engine với hai máy chủ ảo:

```xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="HTTP/1.1"
        connectionTimeout="20000"
        redirectPort="8443" />

    <Engine name="Catalina" defaultHost="shop.example.com">
        <Host
            name="shop.example.com"
            appBase="webapps/shop"
            unpackWARs="true"
            autoDeploy="false"
            deployOnStartup="true">

            <Alias>www.shop.example.com</Alias>
            <Alias>shop.example.net</Alias>
        </Host>

        <Host
            name="admin.example.com"
            appBase="webapps/admin"
            unpackWARs="true"
            autoDeploy="false"
            deployOnStartup="true">
        </Host>
    </Engine>
</Service>
```

Ý nghĩa các cấu hình chính:

| Thuộc tính/phần tử | Ý nghĩa |
|---|---|
| `Engine name` | Tên định danh của Engine trong cấu hình |
| `defaultHost` | Tên Host được dùng khi không tìm thấy Host phù hợp |
| `Host name` | Tên chính của máy chủ ảo |
| `Alias` | Tên miền bổ sung được ánh xạ vào cùng Host |
| `appBase` | Thư mục chứa các ứng dụng web được triển khai cho Host |
| `unpackWARs` | Cho phép giải nén WAR khi triển khai |
| `deployOnStartup` | Cho phép triển khai ứng dụng khi Tomcat khởi động |
| `autoDeploy` | Cho phép Host theo dõi và triển khai ứng dụng trong lúc Tomcat đang chạy |

Trong ví dụ, các đường dẫn `appBase` tương đối được hiểu theo thư mục cơ sở của Tomcat instance (`CATALINA_BASE`). Có thể dùng đường dẫn tuyệt đối nếu kiến trúc triển khai yêu cầu. Hai Host có thư mục triển khai riêng giúp quản lý WAR, cấu hình và vòng đời ứng dụng rõ ràng hơn.

Khi `autoDeploy="false"`, Host không tự theo dõi thay đổi để triển khai ứng dụng trong lúc Tomcat đang chạy. `deployOnStartup="true"` vẫn cho phép triển khai các ứng dụng hiện có khi khởi động. Cần chọn hai thuộc tính theo quy trình release của hệ thống.

Trong môi trường production, nên quản lý `server.xml` bằng cấu hình có kiểm soát phiên bản, kiểm tra cấu hình trước khi restart và theo dõi log triển khai. Không nên chỉnh sửa tùy tiện trên máy đang chạy vì lỗi XML hoặc sai tên Host có thể ảnh hưởng toàn bộ Service.

## 5. Host, Context và đường dẫn ứng dụng

Sau khi Engine chọn được Host, Tomcat còn phải chọn ứng dụng web. Đây là công việc ở cấp Context.

Ví dụ một Host có cấu trúc triển khai:

```text
webapps/shop/
├── ROOT.war
├── catalog.war
└── reports/
    ├── WEB-INF/
    └── ...
```

Trong cách triển khai thông dụng:

| Ứng dụng | Context path | URL ví dụ |
|---|---|---|
| `ROOT.war` | `/` | `https://shop.example.com/` |
| `catalog.war` | `/catalog` | `https://shop.example.com/catalog` |
| Thư mục `reports` | `/reports` | `https://shop.example.com/reports` |

Tên thư mục hoặc WAR thường được dùng để xác định context path theo quy tắc triển khai của Tomcat. Context descriptor có thể cung cấp cấu hình triển khai chi tiết hơn.

Một Host khác có thể có `ROOT.war` riêng trong `appBase` của nó. Vì vậy, hai request:

- `https://shop.example.com/`
- `https://admin.example.com/`

có thể cùng ánh xạ tới context path `/` nhưng thuộc hai Context độc lập trên hai Host khác nhau.

Sau khi chọn Context, Tomcat ánh xạ đường dẫn và HTTP method theo các quy tắc servlet mapping, rồi chuyển request tới Wrapper tương ứng. Engine không quyết định trực tiếp servlet nào sẽ chạy; nó chịu trách nhiệm định tuyến ở cấp Host.

## 6. Đặt Valve ở Engine hay Host?

Tomcat hỗ trợ Valve trong pipeline của các Container. Vị trí khai báo quyết định phạm vi áp dụng:

- **Engine Valve:** áp dụng ở cấp Engine, có thể ảnh hưởng tới request của tất cả Host con.
- **Host Valve:** áp dụng cho request thuộc một Host cụ thể.
- **Context Valve:** áp dụng trong phạm vi một ứng dụng web.

Ví dụ, AccessLogValve đặt trong Host giúp tách access log theo từng máy chủ ảo:

```xml
<Host
    name="shop.example.com"
    appBase="webapps/shop"
    unpackWARs="true"
    autoDeploy="false">

    <Alias>www.shop.example.com</Alias>

    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".log"
        pattern="%h %l %u %t &quot;%r&quot; %s %b" />
</Host>
```

Cấu hình này ghi access log trong pipeline của Host shop. Có thể đặt Valve ở Engine nếu muốn một chính sách chung cho toàn bộ Host, nhưng cần hiểu thứ tự pipeline và tránh ghi log trùng lặp ngoài ý muốn.

## 7. Virtual Host có tạo ranh giới bảo mật độc lập không?

Host giúp phân tách định tuyến và phạm vi triển khai ứng dụng. Tuy nhiên, nhiều Host trong cùng Tomcat vẫn dùng chung tiến trình JVM và các tài nguyên cấp máy chủ. Chúng có thể cùng chịu ảnh hưởng bởi:

- Cạn bộ nhớ heap hoặc lỗi JVM.
- Quá tải thread pool của Connector/Executor.
- Tắc nghẽn database hoặc dịch vụ dùng chung.
- Cấu hình TLS, logging hoặc tài nguyên toàn cục sai.
- Lỗ hổng hoặc mã độc chạy trong cùng tiến trình.

Việc mỗi Host có `appBase` riêng không đồng nghĩa với cách ly bảo mật ở mức hệ điều hành. Các ứng dụng web có ClassLoader riêng theo Context theo mô hình của Tomcat, nhưng không nên xem đó là ranh giới an ninh tương đương container hoặc máy ảo riêng.

Nếu các website thuộc các nhóm tin cậy khác nhau, cần cách ly tài nguyên mạnh, có lịch bảo trì độc lập hoặc yêu cầu giới hạn sự cố, hãy cân nhắc chạy nhiều Tomcat instance hoặc nhiều container/VM. Mỗi instance có `CATALINA_BASE`, cổng, cấu hình và tài nguyên riêng. Reverse proxy hoặc load balancer có thể đứng trước để định tuyến tên miền tới từng instance.

### Kiểm soát Host header

Tên Host trong HTTP request do client gửi lên, vì vậy ứng dụng và hạ tầng không nên mặc định mọi giá trị đều đáng tin cậy. Nếu ứng dụng dùng Host header để tạo liên kết tuyệt đối, redirect, URL đặt lại mật khẩu hoặc cache key, Host giả mạo có thể gây lỗi bảo mật như tạo URL độc hại hoặc cache poisoning.

Một số biện pháp vận hành:

- Cấu hình reverse proxy chỉ chuyển tiếp các hostname được phép.
- Bảo đảm proxy giữ hoặc đặt lại Host header theo cấu hình có chủ đích.
- Không tin các header `Forwarded` hoặc `X-Forwarded-*` từ client trực tiếp; chỉ xử lý chúng khi request đi qua proxy đáng tin cậy.
- Chọn defaultHost an toàn và không đặt ứng dụng quản trị nhạy cảm làm nơi nhận mọi hostname không xác định.
- Kiểm tra hostname ở tầng ứng dụng khi nghiệp vụ cần giới hạn domain.

## 8. Reverse proxy và virtual host

Trong production, client thường kết nối tới Nginx, Apache HTTP Server, load balancer hoặc ingress trước Tomcat. Proxy có thể kết thúc TLS rồi chuyển request HTTP tới Connector nội bộ.

Luồng có thể là:

```mermaid
flowchart LR
    C[Browser] -->|HTTPS shop.example.com| P[Reverse proxy]
    P -->|HTTP + Host shop.example.com| T[Tomcat Connector]
    T --> E[Engine]
    E --> H1[Host shop.example.com]
    E --> H2[Host admin.example.com]
```

Nếu proxy chuyển tiếp nguyên Host header, Engine có thể chọn Host theo tên miền ban đầu. Nếu proxy thay Host thành tên nội bộ như `tomcat.internal`, Tomcat có thể chọn defaultHost hoặc một Host khác. Hãy thống nhất quy tắc giữa proxy và Tomcat.

Khi TLS kết thúc ở proxy, SNI được dùng để chọn chứng thư ở proxy. Tomcat phía sau có thể chỉ nhận HTTP nội bộ; trong trường hợp đó, Tomcat không nhìn thấy TLS handshake ban đầu. Nếu ứng dụng cần biết request gốc dùng HTTPS, proxy và Tomcat phải cấu hình cơ chế truyền thông tin scheme/secure một cách đáng tin cậy, chẳng hạn qua cấu hình proxy phù hợp hoặc RemoteIpValve. Việc này khác với lựa chọn Host theo HTTP Host header.

## 9. Kiểm tra và xử lý sự cố định tuyến Host

Khi request đi vào sai website hoặc trả về trang mặc định, hãy kiểm tra theo thứ tự từ ngoài vào trong.

### Kiểm tra Host header bằng curl

Với HTTP nội bộ, có thể gửi trực tiếp Host header để kiểm tra ánh xạ:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/
curl -i -H "Host: admin.example.com" http://127.0.0.1:8080/
curl -i -H "Host: unknown.example.com" http://127.0.0.1:8080/
```

Request thứ ba giúp quan sát hành vi của defaultHost khi tên máy chủ không khớp. Thực hiện phép thử trong môi trường được phép và không dùng dữ liệu nhạy cảm.

Với HTTPS, cần kiểm tra cả SNI và Host. `curl --resolve` cho phép giữ hostname trên URL trong khi ép phân giải tới IP thử nghiệm:

```bash
curl -i --resolve shop.example.com:8443:127.0.0.1 \
  https://shop.example.com:8443/
```

Lệnh này giúp curl dùng `shop.example.com` cho TLS SNI và HTTP Host, đồng thời kết nối tới địa chỉ loopback. Chứng thư phải hợp lệ với tên miền và máy thử nghiệm phải tin cậy CA phát hành; tránh bỏ qua xác thực chứng thư trong kiểm tra production.

### Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân có thể | Nơi cần kiểm tra |
|---|---|---|
| Request vào website mặc định | Host header không khớp Host/Alias | Request qua proxy, `Host name`, `Alias`, `defaultHost` |
| Hai domain hiển thị cùng một ứng dụng | Cả hai tên là alias của một Host hoặc proxy ghi đè Host | Khai báo Host/Alias và cấu hình proxy |
| HTTPS trả sai chứng thư | SNI không khớp SSLHostConfig hoặc thiếu chứng thư cho domain | TLS Connector và cấu hình SNI ở proxy/Tomcat |
| Đúng Host nhưng trả 404 | Context path hoặc servlet mapping không tồn tại | `appBase`, WAR, Context descriptor, URL mapping |
| Một Host không triển khai ứng dụng | Sai appBase, deployOnStartup/autoDeploy hoặc lỗi deploy | Log khởi động và log triển khai |
| Truy cập bằng domain lạ vẫn thấy website | Request rơi vào defaultHost | Host mặc định và chính sách chặn hostname tại proxy |

Khi chẩn đoán, hãy kiểm tra log khởi động để xác nhận các Host và ứng dụng đã được triển khai. Sau đó kiểm tra access log ở Engine/Host, request Host thực tế và cấu hình reverse proxy. Không nên chỉ dựa vào kết quả DNS vì DNS xác định IP đích, còn lựa chọn Host bên trong Tomcat dựa trên thông tin tên máy chủ của request.

## 10. Quy trình chọn mô hình triển khai

Không phải hệ thống nào cũng cần nhiều Host trong một Tomcat. Có thể chọn theo nhu cầu:

| Nhu cầu | Cách triển khai phù hợp |
|---|---|
| Nhiều domain cùng mức độ tin cậy, tải vừa phải, cùng lịch vận hành | Nhiều Host trong một Tomcat instance |
| Nhiều ứng dụng dùng chung JVM nhưng cần tách context và đường dẫn triển khai | Nhiều Context trong một hoặc nhiều Host |
| Cần deploy, restart và giới hạn tài nguyên độc lập | Nhiều Tomcat instance |
| Cần định tuyến domain, kết thúc TLS, cân bằng tải hoặc WAF | Reverse proxy/load balancer phía trước Tomcat |
| Cần cô lập mạnh giữa tenant hoặc nhóm ứng dụng không tin cậy lẫn nhau | Instance/container/VM riêng, kết hợp chính sách mạng và hệ điều hành |

Trước khi thêm Host, hãy xác định domain nào được phép trỏ tới máy chủ, chứng thư TLS được quản lý ở đâu, proxy có giữ Host header không, ứng dụng được triển khai trong appBase nào và defaultHost sẽ xử lý request không khớp ra sao.

## 11. Ghi nhớ vai trò của Engine và Host

Engine nhận request từ các Connector thuộc Service và chọn máy chủ ảo phù hợp. Host đại diện cho một tên miền hoặc nhóm tên miền thông qua Host name và Alias. Sau khi chọn Host, Tomcat ánh xạ đường dẫn tới Context rồi tới Servlet.

Khi phân tích một request, hãy lần lượt hỏi:

1. Client đã kết nối tới Connector nào?
2. TLS SNI đã chọn cấu hình chứng thư nào?
3. HTTP Host hoặc `:authority` mang tên gì?
4. Engine có Host hoặc Alias khớp không, và defaultHost là gì?
5. Host đó có Context tương ứng với đường dẫn không?
6. Context có Servlet mapping xử lý URL đó không?

Trả lời theo thứ tự này giúp phân biệt lỗi DNS, TLS, virtual host, triển khai ứng dụng và servlet mapping. Đây là nền tảng để vận hành nhiều website trên Apache Tomcat một cách dễ kiểm soát và có thể chẩn đoán khi request đi sai đích.

