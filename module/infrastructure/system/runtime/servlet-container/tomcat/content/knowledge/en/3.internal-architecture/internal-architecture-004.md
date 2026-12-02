# Host và tập ứng dụng thuộc một máy chủ ảo

## 1. Host trong kiến trúc Tomcat là gì?

Trong Apache Tomcat, `Host` là một máy chủ ảo ở tầng ứng dụng. Một `Host` đại diện cho một tên máy chủ hoặc một nhóm tên miền mà Tomcat phục vụ. Mỗi Host có thể chứa nhiều ứng dụng web (`Context`), mỗi ứng dụng có context path, cấu hình và vòng đời triển khai riêng.

Ví dụ, cùng một Tomcat có thể phục vụ hai tên miền:

- `shop.example.com` chứa website bán hàng và ứng dụng quản trị cửa hàng.
- `api.example.com` chứa các API dành cho ứng dụng di động.

Hai tên miền có thể cùng trỏ về một địa chỉ IP và cùng đi vào một Connector của Tomcat. Tomcat dùng thông tin tên host trong request để chọn `Host` tương ứng, sau đó chọn ứng dụng bên trong Host đó.

`Host` trong Tomcat không phải tên máy tính của hệ điều hành, không phải DNS server và cũng không phải một tiến trình Tomcat riêng. Nó là một thành phần trong cây container của Catalina. Vì vậy, nhiều Host có thể cùng chạy trong một JVM, dùng chung Connector, bộ nhớ heap, garbage collector và một phần tài nguyên vận hành.

## 2. Vị trí của Host trong cây container

Một phần quan trọng trong cấu trúc Tomcat có dạng:

```text
Server
└── Service
    ├── Connector (HTTP/1.1, HTTPS, ...)
    └── Engine
        ├── Host: shop.example.com
        │   ├── Context: /             (ứng dụng ROOT)
        │   ├── Context: /catalog
        │   └── Context: /admin
        └── Host: api.example.com
            ├── Context: /             (API ROOT)
            └── Context: /v1
                └── Wrapper (Servlet)
```

Các thành phần có vai trò khác nhau:

| Thành phần | Vai trò |
|---|---|
| `Server` | Đại diện cho Tomcat Server trong một tiến trình; quản lý các Service và vòng đời cấp cao. |
| `Service` | Kết nối một Engine với một hoặc nhiều Connector. |
| `Connector` | Nhận kết nối mạng, giải mã giao thức HTTP và tạo request để chuyển vào Catalina. |
| `Engine` | Nhận request từ Connector và chọn Host phù hợp. |
| `Host` | Đại diện cho một virtual host; quản lý các ứng dụng web thuộc tên host đó. |
| `Context` | Đại diện cho một ứng dụng web, có context path, cấu hình và classloader riêng. |
| `Wrapper` | Đại diện cho một servlet cụ thể trong ứng dụng. |

Một Engine có thể chứa nhiều Host. Một Host có thể chứa nhiều Context. Một Context có thể chứa nhiều Wrapper tương ứng với các servlet được khai báo hoặc đăng ký trong ứng dụng. Cùng một context path, chẳng hạn `/`, có thể tồn tại trên hai Host khác nhau vì tên miền đã phân biệt hai không gian ứng dụng.

## 3. Tomcat chọn Host và ứng dụng như thế nào?

Với HTTP/1.1, trình duyệt gửi tên miền trong header `Host`. Ví dụ:

```http
GET /catalog/products?id=42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Tomcat xử lý request theo thứ tự khái quát sau:

1. Connector nhận kết nối TCP và phân tích request HTTP.
2. Engine lấy tên máy chủ từ request và tìm Host có `name` hoặc `Alias` khớp.
3. Host tìm Context phù hợp với phần đường dẫn của request. Ví dụ `/catalog/products` thuộc Context `/catalog` nếu Context đó được triển khai.
4. Context dùng cấu hình servlet mapping để chọn Wrapper xử lý đường dẫn còn lại, rồi gọi servlet tương ứng.

Sơ đồ định tuyến:

```text
Request: Host=shop.example.com, Path=/catalog/products
                         |
                         v
                    Connector
                         |
                         v
                       Engine
                         |
              Host shop.example.com
                         |
                Context /catalog
                         |
                Servlet mapping
                         |
                  ProductServlet
```

Host được chọn bằng tên máy chủ; Context được chọn bằng context path; servlet được chọn bằng servlet mapping. Ba bước này giải quyết ba câu hỏi khác nhau. Nếu tên miền đúng nhưng context path sai, request vẫn có thể vào đúng Host nhưng trả về 404 vì không có ứng dụng hoặc tài nguyên phù hợp.

Trong ví dụ trên, request `https://shop.example.com/catalog/products` được định tuyến đến Host `shop.example.com`, Context `/catalog`, rồi đến servlet có mapping phù hợp với `/products`. Nếu một Context có context path rỗng, đó là ứng dụng ROOT và xử lý đường dẫn bắt đầu ngay từ `/`.

## 4. Tên Host, Alias và defaultHost

Một Host có tên chính được khai báo bằng thuộc tính `name`. Có thể khai báo thêm nhiều tên thay thế bằng các phần tử `Alias`:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com" appBase="webapps-shop">
        <Alias>www.shop.example.com</Alias>
        <Alias>shop.example.net</Alias>
    </Host>
</Engine>
```

Trong cấu hình này, các tên `shop.example.com`, `www.shop.example.com` và `shop.example.net` cùng được định tuyến đến một Host. Chúng có thể cùng truy cập những Context đã triển khai bên trong Host đó.

Thuộc tính `defaultHost` của Engine chỉ ra Host mặc định. Khi request không khớp với tên Host hoặc Alias đã cấu hình, Engine có thể định tuyến request đến Host mặc định. Vì vậy, `defaultHost` cần được chọn có chủ đích. Nếu Host mặc định đang chứa một website thật, request với Host header lạ có thể vô tình hiển thị website đó.

Trong môi trường production, nên dành Host mặc định cho trang từ chối hoặc ứng dụng tối thiểu, đồng thời kiểm tra danh sách tên miền hợp lệ tại reverse proxy hoặc tầng ứng dụng. Không dùng Host header tùy ý làm căn cứ duy nhất cho xác thực, phân quyền hay xác định tenant. Host header do client gửi và có thể bị giả mạo nếu hệ thống không kiểm tra.

DNS và cấu hình Host có liên quan nhưng là hai việc riêng:

- DNS cần phân giải các tên miền công khai về IP của máy chủ hoặc load balancer.
- Tomcat cần có Host `name` hoặc `Alias` khớp với tên miền mà request gửi đến.
- Nếu có reverse proxy, proxy phải chuyển tiếp hoặc viết lại Host header theo đúng mô hình định tuyến đã thiết kế.

Chỉ tạo DNS record mà không cấu hình Host tương ứng trong Tomcat có thể khiến request rơi vào `defaultHost`. Ngược lại, khai báo Host trong Tomcat không làm tên miền tự động phân giải được trên Internet.

## 5. Cấu hình nhiều Host trong server.xml

Các Host thường được khai báo bên trong phần tử `Engine` của `conf/server.xml`. Connector là phần tử cùng cấp với Engine trong Service. Ví dụ dưới đây minh họa một Tomcat phục vụ hai tên miền bằng hai thư mục triển khai riêng:

```xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000" />

    <Engine name="Catalina" defaultHost="shop.example.com">
        <Host
            name="shop.example.com"
            appBase="webapps-shop"
            unpackWARs="true"
            deployOnStartup="true"
            autoDeploy="false">
            <Alias>www.shop.example.com</Alias>
        </Host>

        <Host
            name="api.example.com"
            appBase="webapps-api"
            unpackWARs="true"
            deployOnStartup="true"
            autoDeploy="false" />
    </Engine>
</Service>
```

Đây là fragment minh họa đặt bên trong cấu hình Server hiện có; khi áp dụng cần giữ đúng cấu trúc XML và các Service/Connector đang được sử dụng. `appBase` là thư mục chứa các ứng dụng được triển khai cho Host đó. Đường dẫn tương đối được tính từ `CATALINA_BASE`; cũng có thể dùng đường dẫn tuyệt đối.

Với ví dụ trên, cấu trúc thư mục có thể là:

```text
$CATALINA_BASE/
├── conf/
│   └── server.xml
├── webapps-shop/
│   ├── ROOT.war
│   ├── catalog.war
│   └── admin.war
└── webapps-api/
    ├── ROOT.war
    └── v1.war
```

Hai Host dùng chung Connector ở cổng `8080`, nhưng có `appBase` riêng. `ROOT.war` trong `webapps-shop` là ứng dụng tại `/` của `shop.example.com`; `ROOT.war` trong `webapps-api` là ứng dụng tại `/` của `api.example.com`. Hai ứng dụng ROOT không xung đột vì chúng thuộc hai Host khác nhau.

## 6. Host quản lý các ứng dụng web (Context)

Mỗi ứng dụng web được Tomcat triển khai dưới dạng một Context. Host có thể quản lý nhiều Context với các context path khác nhau. Ví dụ:

| Tên artifact trong appBase | Context path thường được suy ra | URL ví dụ |
|---|---|---|
| `ROOT.war` hoặc thư mục `ROOT/` | `/` | `https://shop.example.com/` |
| `catalog.war` hoặc thư mục `catalog/` | `/catalog` | `https://shop.example.com/catalog/` |
| `admin.war` hoặc thư mục `admin/` | `/admin` | `https://shop.example.com/admin/` |
| `v1.war` trong appBase của API Host | `/v1` | `https://api.example.com/v1/` |

Tên artifact ảnh hưởng đến context path khi Host triển khai ứng dụng tự động từ `appBase`. Vì vậy, đổi tên WAR có thể làm thay đổi URL công khai của ứng dụng. Nếu cần giữ URL ổn định, hãy xem xét quy ước đặt tên artifact và cách khai báo Context trước khi triển khai.

Context path `/` là trường hợp đặc biệt, thường được triển khai bằng artifact `ROOT`. Các context path khác bắt đầu bằng dấu `/`. Một Host không nên có hai ứng dụng cùng chiếm một context path; việc triển khai trùng đường dẫn có thể gây xung đột hoặc khiến ứng dụng được nạp không như dự kiến.

Mỗi Context có cấu hình web riêng như `WEB-INF/web.xml`, filter, listener, servlet mapping, session và tài nguyên ứng dụng. Một ứng dụng có thể được triển khai từ WAR hoặc thư mục đã giải nén. Việc Host quản lý nhiều Context giúp nhóm các ứng dụng theo tên miền mà vẫn giữ ranh giới cấu hình ở cấp ứng dụng.

## 7. appBase, docBase và Context descriptor

`appBase` xác định thư mục triển khai ứng dụng của Host. Mặc định phổ biến là `webapps`. HostConfig của Tomcat sử dụng thư mục này để phát hiện WAR hoặc thư mục ứng dụng theo chính sách triển khai.

`docBase` xác định vị trí nội dung thực tế của một Context. Trong trường hợp triển khai thông thường từ `appBase`, Tomcat suy ra vị trí này từ WAR hoặc thư mục ứng dụng. Khi cần đặt ứng dụng ở một vị trí khác, có thể khai báo Context descriptor theo cấu trúc cấu hình của Host.

Với Engine tên `Catalina` và Host `shop.example.com`, thư mục Context descriptor mặc định thường là:

```text
$CATALINA_BASE/conf/Catalina/shop.example.com/
```

Ví dụ descriptor `orders.xml`:

```xml
<Context docBase="/srv/tomcat-apps/orders" />
```

Descriptor này khai báo một Context có đường dẫn tương ứng với tên `orders`, tức `/orders`, và nội dung ứng dụng nằm tại `/srv/tomcat-apps/orders`. Tên file descriptor là một phần của quy ước ánh xạ context path; với ứng dụng ROOT, tên descriptor là `ROOT.xml`.

Không nên tùy tiện đặt cùng một ứng dụng ở nhiều vị trí triển khai hoặc để nhiều nguồn cấu hình cùng khai báo một Context. Cần xác định rõ nơi quản lý artifact, Context descriptor và `docBase` để tránh triển khai trùng, dùng nhầm phiên bản hoặc tạo ra trạng thái khó dự đoán khi Tomcat khởi động lại.

## 8. Cách Host triển khai và nạp ứng dụng

Host thường dùng thành phần triển khai `HostConfig` để phát hiện và quản lý các ứng dụng trong `appBase`, cùng các Context descriptor theo cấu hình. Một số thuộc tính quan trọng:

| Thuộc tính Host | Ý nghĩa | Tác động vận hành |
|---|---|---|
| `appBase` | Thư mục chứa WAR và thư mục ứng dụng. | Xác định phạm vi ứng dụng mà Host quản lý. |
| `unpackWARs` | Có giải nén WAR thành thư mục ứng dụng hay không. | Có thể giúp truy cập file đã giải nén thuận tiện hơn; cần tính dung lượng đĩa và quyền ghi. |
| `deployOnStartup` | Có triển khai các ứng dụng tìm thấy khi Tomcat khởi động hay không. | Quyết định việc nạp ứng dụng từ appBase trong quá trình startup. |
| `autoDeploy` | Có tự phát hiện thay đổi và triển khai ứng dụng khi Tomcat đang chạy hay không. | Thuận tiện cho môi trường phát triển; production thường cần quy trình phát hành có kiểm soát. |
| `deployXML` | Có cho phép sử dụng Context descriptor được đóng gói trong ứng dụng hay không. | Cần cân nhắc nguồn artifact và quyền cấu hình được trao cho ứng dụng. |
| `xmlBase` | Thư mục chứa Context descriptor của Host. | Cho phép tổ chức cấu hình ứng dụng theo từng virtual host. |

Trong cấu hình minh họa, `deployOnStartup="true"` cho phép nạp ứng dụng khi khởi động, còn `autoDeploy="false"` tránh việc tự động phát hiện và triển khai thay đổi trong lúc Tomcat đang chạy. Cách đặt này phù hợp với quy trình mà artifact được cập nhật theo đợt phát hành có kiểm soát; môi trường phát triển có thể chọn `autoDeploy="true"` để tiện thử nghiệm.

`unpackWARs="true"` yêu cầu Tomcat giải nén WAR khi triển khai. Nếu tắt, Tomcat có thể chạy ứng dụng trực tiếp từ WAR tùy cấu hình và phiên bản. Dù chọn cách nào, cần đảm bảo tài khoản chạy Tomcat có quyền đọc artifact và quyền ghi vào các thư mục mà quá trình triển khai thực sự cần.

Không nên chỉnh các thuộc tính triển khai mà không hiểu tác động của chúng đến vòng đời ứng dụng. Thay đổi WAR, thư mục đã giải nén hoặc Context descriptor có thể làm Context được reload hoặc redeploy, khiến request đang xử lý bị gián đoạn và session trong bộ nhớ bị ảnh hưởng.

## 9. Host, TLS và reverse proxy

Định tuyến Host ở tầng HTTP và lựa chọn chứng thư TLS diễn ra ở hai thời điểm khác nhau.

Khi client kết nối HTTPS, TLS handshake diễn ra trước khi Tomcat nhận được HTTP request hoàn chỉnh. Client thường gửi tên miền trong phần mở rộng SNI (*Server Name Indication*) để server chọn cấu hình chứng thư phù hợp. Sau khi TLS handshake hoàn tất, request HTTP mới có header `Host` để Engine chọn Host ứng dụng.

Vì vậy, khai báo `<Host name="shop.example.com">` không tự tạo chứng thư TLS cho tên miền đó. Nếu Tomcat trực tiếp kết thúc TLS, cần cấu hình chứng thư và `SSLHostConfig` phù hợp trên Connector HTTPS theo phiên bản Tomcat. Nếu TLS được kết thúc ở Nginx, Apache HTTP Server hoặc load balancer, thiết bị đó chịu trách nhiệm chọn chứng thư; Tomcat nhận request backend theo giao thức và Host header mà proxy chuyển tiếp.

Trong mô hình reverse proxy, cần xác định rõ proxy giữ nguyên Host gốc hay thay bằng tên backend. Ví dụ, nếu proxy chuyển request của `shop.example.com` đến Tomcat nhưng thay Host header thành `localhost`, Tomcat có thể chọn `defaultHost` thay vì `shop.example.com`. Cấu hình proxy phải chuyển tiếp đúng tên miền mà Engine dự kiến dùng, hoặc hệ thống phải có một quy tắc ánh xạ khác được thiết kế rõ ràng.

Không tin cậy mù quáng các header như `X-Forwarded-Host` do client tự gửi. Chỉ nhận header chuyển tiếp từ proxy đáng tin cậy, cấu hình proxy ghi đè giá trị đầu vào và giới hạn các Host hợp lệ. Điều này giúp tránh lỗi định tuyến và các vấn đề bảo mật liên quan đến Host header injection hoặc tạo URL tuyệt đối từ Host không được kiểm soát.

## 10. Ranh giới ứng dụng, classloader và session

Một Host là nơi nhóm các Context theo tên miền; mỗi Context vẫn là một ứng dụng web độc lập ở cấp Catalina. Tomcat tạo classloader cho từng ứng dụng theo cơ chế web application class loading. Nhờ vậy, hai Context có thể dùng các phiên bản thư viện khác nhau trong `WEB-INF/lib` mà không nhất thiết xung đột trực tiếp.

Tuy nhiên, các ứng dụng trong cùng một Tomcat vẫn chia sẻ JVM và nhiều tài nguyên cấp tiến trình. Thư viện đặt trong `$CATALINA_BASE/lib` hoặc classpath chung có thể được nhiều ứng dụng nhìn thấy. Cấu hình Realm, JNDI resource, logging, thread pool và các thành phần dùng chung cũng có thể tạo liên hệ giữa các ứng dụng. Cần quản lý phiên bản thư viện và quyền truy cập tài nguyên một cách có chủ đích.

`HttpSession` thuộc về Context xử lý request. Một session của ứng dụng `/catalog` không tự trở thành session của ứng dụng `/admin`. Trình duyệt thường gửi cookie session theo domain và path; Tomcat dùng thông tin đó để tìm session tương ứng trong ứng dụng. Không nên đồng nhất session với Host hoặc TCP connection: cùng một Host có nhiều Context và mỗi Context có thể quản lý session riêng; một session cũng có thể được tiếp tục qua nhiều kết nối TCP.

Nhiều Host không tạo ra ranh giới bảo mật ở cấp hệ điều hành. Nếu một ứng dụng chạy mã không đáng tin cậy hoặc có thể bị khai thác, nó vẫn có thể ảnh hưởng đến heap, CPU, thread, file descriptor hoặc tiến trình Tomcat dùng chung. Classloader riêng không phải sandbox bảo mật. Khi cần cô lập mạnh giữa các tenant hoặc ứng dụng có mức tin cậy khác nhau, hãy dùng các Tomcat instance hoặc container/VM riêng, tài khoản hệ điều hành và giới hạn tài nguyên phù hợp.

## 11. Logging và giám sát theo Host

Khi một Tomcat phục vụ nhiều tên miền, log cần giúp xác định request thuộc Host và Context nào. Có thể cấu hình `AccessLogValve` ở cấp Host để ghi access log riêng cho từng virtual host, hoặc đặt ở cấp Engine nếu muốn một log chung. Ví dụ đặt Valve trong Host:

```xml
<Host name="shop.example.com" appBase="webapps-shop">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".log"
        pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
</Host>
```

Ví dụ trên ghi request của Host vào file có tiền tố `shop_access`. Cần kiểm tra cú pháp pattern, vị trí file và quyền ghi theo phiên bản Tomcat cũng như chính sách log rotation của hệ thống. Không để log tăng vô hạn làm đầy đĩa.

Khi giám sát nhiều Host, nên đối chiếu access log với log Catalina, metric Connector, JMX và log reverse proxy. Các chỉ số hữu ích gồm số request theo Host/Context, mã trạng thái HTTP, thời gian xử lý, throughput, lỗi triển khai, số thread bận, số kết nối mở và mức sử dụng heap. Nếu chỉ quan sát tổng metric của một Tomcat, một ứng dụng có thể gây tải cao nhưng bị che khuất bởi lưu lượng của các ứng dụng còn lại.

## 12. Các lỗi thường gặp khi cấu hình nhiều Host

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Truy cập tên miền nhưng thấy website mặc định | Host header không khớp `name`/`Alias`, proxy viết lại Host hoặc request rơi vào `defaultHost`. | Kiểm tra request Host thực tế ở proxy và access log; đối chiếu tên Host trong Engine. |
| Đúng website nhưng URL ứng dụng trả 404 | Context chưa được triển khai hoặc context path không khớp tên artifact/descriptor. | Kiểm tra appBase, WAR/thư mục, Context descriptor và log triển khai. |
| Hai ứng dụng cùng Host bị nhầm đường dẫn | Trùng context path hoặc artifact được đặt tên không như dự kiến. | Kiểm tra tên WAR, thư mục và descriptor; bảo đảm mỗi Context path chỉ có một ứng dụng sở hữu. |
| Host mới chỉ hoạt động sau khi restart | `autoDeploy` tắt hoặc artifact được đặt sai appBase. | Kiểm tra `appBase`, `autoDeploy`, `deployOnStartup` và log HostConfig. |
| HTTPS báo chứng thư không đúng tên miền | Chứng thư/SNI trên Connector hoặc reverse proxy chưa được cấu hình cho tên miền. | Kiểm tra TLS handshake, SNI và cấu hình chứng thư ở đúng nơi kết thúc TLS. |
| Ứng dụng cũ vẫn được phục vụ sau khi cập nhật WAR | Có thư mục giải nén hoặc nguồn triển khai khác vẫn còn; quy trình cập nhật chưa redeploy đúng Context. | Kiểm tra artifact, thư mục ứng dụng, descriptor và thời điểm deploy/reload trong log. |
| Một ứng dụng làm ảnh hưởng các Host khác | Các Host dùng chung JVM và tài nguyên tiến trình. | Kiểm tra heap, CPU, thread, file descriptor và cân nhắc tách instance nếu cần cô lập. |

Khi điều tra, hãy kiểm tra theo đúng thứ tự định tuyến: DNS và proxy, Host header, Engine/Host, Context path, rồi servlet mapping. Cách này giúp xác định lỗi nằm ở tên miền, virtual host, ứng dụng hay endpoint cụ thể.

## 13. Checklist triển khai production

- Khai báo `Engine.defaultHost` rõ ràng và chọn Host mặc định an toàn cho request không khớp.
- Đối chiếu DNS, Host `name`, các `Alias` và Host header mà reverse proxy chuyển tiếp.
- Dùng `appBase` riêng khi cần tổ chức artifact theo từng virtual host; quản lý quyền đọc/ghi của tài khoản Tomcat.
- Xác nhận context path từ tên WAR, thư mục hoặc Context descriptor trước khi công bố URL.
- Chọn `deployOnStartup`, `autoDeploy` và `unpackWARs` theo quy trình phát hành.
- Cấu hình TLS/SNI ở Connector hoặc reverse proxy đang thực sự kết thúc TLS.
- Không xem Host hoặc classloader riêng là ranh giới bảo mật cho ứng dụng không đáng tin cậy.
- Tách access log theo Host hoặc ghi Host/Context trong log chung; thiết lập rotation và giám sát dung lượng.
- Kiểm tra log triển khai sau khi khởi động/redeploy và thử request cho từng tên miền, context path.
- Cân nhắc chạy nhiều Tomcat instance khi cần cô lập tài nguyên, phiên bản hoặc mức tin cậy.

Host cho phép một Engine của Tomcat phục vụ nhiều tên miền và nhóm các ứng dụng web theo từng máy chủ ảo. Việc định tuyến hoạt động chính xác khi DNS, Host header, cấu hình Engine/Host, Context path và reverse proxy nhất quán; vận hành an toàn còn cần quản lý vòng đời triển khai, TLS, log và tài nguyên dùng chung của JVM.
