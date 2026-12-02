# Thuộc tính thay thế và cấu hình theo môi trường

Một ứng dụng Tomcat thường chạy ở nhiều môi trường như development, test, staging và production. Mỗi môi trường có thể dùng cổng, hostname, database, thông tin xác thực, giới hạn tài nguyên và mức logging khác nhau. Nếu đóng cứng các giá trị này vào WAR hoặc sao chép rồi sửa mã nguồn cho từng môi trường, việc phát hành dễ sai lệch và khó kiểm soát.

Tomcat hỗ trợ **property replacement** trong các tệp cấu hình được xử lý bởi bộ phân tích cấu hình của container. Cú pháp `${property.name}` cho phép thay một giá trị bằng Java system property; có thể bật thêm nguồn environment variable bằng `EnvironmentPropertySource`. Ở tầng ứng dụng, framework như Spring có cơ chế externalized configuration riêng. Cần hiểu từng lớp để đặt cấu hình đúng nơi và biết giá trị cuối cùng đến từ đâu.

## 1. Vì sao cần tách cấu hình khỏi ứng dụng?

Giả sử cùng một ứng dụng `orders.war` được triển khai ở ba môi trường:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Base URL | `https://dev.example.internal` | `https://staging.example.com` | `https://api.example.com` |
| Database | DB dành cho developer | DB kiểm thử tích hợp | DB production |
| Log level | DEBUG | INFO | WARN/INFO theo nhu cầu |
| Email | Mail sandbox | Mail test | Mail gateway thật |
| Feature thử nghiệm | Có thể bật | Bật theo kịch bản | Theo phê duyệt phát hành |

Artifact nên được build một lần và chuyển qua các môi trường. Mỗi môi trường cung cấp cấu hình riêng khi triển khai hoặc khởi động. Cách làm này giúp:

- Giữ cùng một binary giữa staging và production, giảm rủi ro “build khác nhau”.
- Thay endpoint, cổng và giới hạn mà không cần sửa mã nguồn.
- Quản lý quyền truy cập và secret theo môi trường.
- Khôi phục phiên bản ứng dụng hoặc cấu hình đã biết khi phát hành lỗi.
- Kiểm tra và ghi nhận rõ cấu hình mà mỗi Tomcat instance đang sử dụng.

Không có một thứ tự ưu tiên duy nhất áp dụng cho mọi cấu hình. Tomcat XML, Java system properties, environment variables, JNDI và framework có cơ chế phân giải riêng. Cần xác định thành phần nào đọc giá trị và nguồn nào được thành phần đó ưu tiên.

## 2. Property replacement trong cấu hình Tomcat

### 2.1. Cú pháp `${...}`

Trong các tệp cấu hình Tomcat được container phân tích, có thể đặt placeholder thay cho giá trị cố định. Ví dụ, trong `conf/server.xml`:

```xml
<Server port="${tomcat.shutdown.port}" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="${tomcat.http.port}"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="${tomcat.https.port}" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost" appBase="webapps" />
        </Engine>
    </Service>
</Server>
```

Các placeholder ở đây đại diện cho cổng shutdown, HTTP và HTTPS. Tomcat phải nhận được giá trị tương ứng trước khi đọc cấu hình. Với cơ chế mặc định, Java system properties là nguồn được dùng để thay thế placeholder.

Ví dụ, khởi động Tomcat với các system properties:

```bash
CATALINA_OPTS="-Dtomcat.shutdown.port=8005 \
  -Dtomcat.http.port=8080 \
  -Dtomcat.https.port=8443"
export CATALINA_OPTS
```

Trong `setenv.sh`, nên nối thêm tùy chọn vào giá trị có sẵn thay vì vô tình xóa các JVM options đã được cấu hình ở nơi khác:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dtomcat.shutdown.port=8005 \
  -Dtomcat.http.port=8080 \
  -Dtomcat.https.port=8443"
```

Trên Windows, có thể đặt các system properties trong `setenv.bat`:

```bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Dtomcat.shutdown.port=8005 -Dtomcat.http.port=8080 -Dtomcat.https.port=8443"
```

Các giá trị trong ví dụ là minh họa. Cổng thực tế phải phù hợp với reverse proxy, firewall và các Connector đang bật. Sau khi thay đổi `setenv`, cần restart Tomcat để JVM mới nhận system properties.

### 2.2. Dùng system property làm nguồn cấu hình

Java system property có dạng `-Dname=value`. Với Tomcat, các tham số này thường được truyền qua `CATALINA_OPTS` trong script `setenv`, hoặc qua cấu hình service manager.

Ví dụ cấu hình `Context`:

```xml
<Context>
    <Parameter
        name="orders.publicUrl"
        value="${orders.public.url}"
        override="false" />
</Context>
```

Trong `setenv.sh`:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorders.public.url=https://orders.example.com"
```

Ứng dụng có thể đọc context parameter qua `ServletContext.getInitParameter("orders.publicUrl")`. Placeholder được thay trong lúc Tomcat đọc cấu hình Context; `ServletContext` nhận giá trị đã được cấu hình.

System properties cũng có thể được đọc trực tiếp trong mã Java qua `System.getProperty("orders.public.url")`. Tuy nhiên, không nên phân tán tên property và giá trị mặc định khắp mã nguồn. Hãy gom việc đọc và kiểm tra cấu hình vào một lớp cấu hình hoặc cơ chế externalized configuration của framework.

### 2.3. Bật thay thế từ environment variables

Tomcat cung cấp `EnvironmentPropertySource` để dùng environment variables làm nguồn property replacement. Cần khai báo property source này cho Digester trước khi Tomcat phân tích các tệp cấu hình:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource"
```

Khi đó có thể tham chiếu biến môi trường trong cấu hình Tomcat, ví dụ:

```xml
<Connector
    port="${TOMCAT_HTTP_PORT}"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
```

Môi trường chạy service cần có `TOMCAT_HTTP_PORT` trước khi khởi động Tomcat. Ví dụ trên Linux:

```bash
export TOMCAT_HTTP_PORT=8080
```

Với systemd, nên khai báo biến trong unit/drop-in hoặc `EnvironmentFile` dành cho service, vì service không nhất thiết kế thừa môi trường của terminal người vận hành. Trên Windows, đặt biến trong môi trường của service hoặc qua cơ chế quản lý service phù hợp.

Ví dụ file `/etc/tomcat/orders.env`:

```text
TOMCAT_HTTP_PORT=8080
ORDERS_DB_PASSWORD=secret-value-injected-by-the-platform
```

Unit file có thể nạp file này:

```ini
[Service]
EnvironmentFile=/etc/tomcat/orders.env
```

Trong production, file chứa secret cần được cấp bởi hệ thống quản lý secret, giới hạn quyền đọc cho tài khoản Tomcat và không commit vào repository. Chuỗi `secret-value-injected-by-the-platform` chỉ là placeholder minh họa, không phải mật khẩu dùng thật.

`EnvironmentPropertySource` là property source của Tomcat Digester. Việc bật nó không tự động biến mọi biến môi trường thành thuộc tính cấu hình của Spring, Jakarta EE hoặc mã Java. Ứng dụng muốn đọc environment variable trực tiếp vẫn phải dùng API hoặc framework tương ứng, ví dụ `System.getenv("ORDERS_PUBLIC_URL")`.

### 2.4. Phân biệt ba kiểu tham chiếu

| Cú pháp | Nơi phân giải | Ví dụ |
|---|---|---|
| `${tomcat.http.port}` trong `server.xml` | Property replacement của Tomcat; mặc định có Java system properties | `-Dtomcat.http.port=8080` |
| `${TOMCAT_HTTP_PORT}` trong Tomcat XML khi bật `EnvironmentPropertySource` | Environment variable được property source cung cấp | `TOMCAT_HTTP_PORT=8080` |
| `${orders.public.url}` trong Spring configuration | Spring Environment/placeholder resolver của ứng dụng | `application.yml`, system property hoặc environment theo quy tắc Spring |

Cùng có dạng `${...}` nhưng không có nghĩa chúng dùng cùng một bộ phân giải. Placeholder trong `server.xml` được Tomcat xử lý khi khởi động container; placeholder trong `application.yml` thường do Spring xử lý khi ứng dụng khởi tạo. Bật property source của Tomcat không thay thế cấu hình externalized của framework.

## 3. Tổ chức cấu hình theo môi trường

### 3.1. Giữ một artifact, thay cấu hình triển khai

Một cách tổ chức phổ biến là giữ WAR giống nhau và cấp cấu hình theo môi trường qua system properties, environment variables, JNDI hoặc file cấu hình được mount bên ngoài artifact.

```mermaid
flowchart TD
    A[Build orders.war một lần] --> B[Artifact repository]
    B --> D[Development Tomcat]
    B --> E[Staging Tomcat]
    B --> F[Production Tomcat]
    G[Dev properties / test DB] --> D
    H[Staging properties / staging DB] --> E
    I[Production properties / production DB / secrets] --> F
```

Không đóng hostname production, mật khẩu production hoặc private key vào WAR. Khi phát hành, pipeline triển khai cùng artifact nhưng truyền đúng cấu hình và secret của môi trường đích.

### 3.2. Tách `CATALINA_BASE` theo instance hoặc môi trường

`CATALINA_BASE` là nơi chứa cấu hình và dữ liệu runtime của một Tomcat instance. Có thể dùng các base riêng cho từng môi trường:

```text
/srv/tomcat/
├── dev/
│   ├── bin/setenv.sh
│   ├── conf/server.xml
│   ├── conf/Catalina/localhost/orders.xml
│   └── logs/
├── staging/
│   ├── bin/setenv.sh
│   ├── conf/server.xml
│   ├── conf/Catalina/localhost/orders.xml
│   └── logs/
└── production/
    ├── bin/setenv.sh
    ├── conf/server.xml
    ├── conf/Catalina/localhost/orders.xml
    └── logs/
```

Mỗi service trỏ đến đúng `CATALINA_BASE` và có thể dùng cổng, log path, resource và giới hạn JVM riêng. Cách này giúp tách vòng đời và quyền truy cập cấu hình. Nếu nhiều instance cùng máy, vẫn phải tách cổng, thư mục PID, log, temp, work và tài nguyên dùng chung theo đúng thiết kế.

### 3.3. Context descriptor riêng cho ứng dụng

Tomcat cho phép đặt Context descriptor bên ngoài WAR, thường dưới `conf/<Engine>/<Host>/<context>.xml`. Ví dụ `conf/Catalina/localhost/orders.xml` cấu hình Context `/orders`.

```xml
<Context>
    <Parameter
        name="orders.mode"
        value="${orders.mode}"
        override="false" />

    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="${orders.db.url}"
        username="${orders.db.username}"
        password="${ORDERS_DB_PASSWORD}"
        maxActive="40"
        maxIdle="10" />
</Context>
```

Trong ví dụ, `orders.mode`, URL database và username đến từ system properties đã được cấp cho JVM. Ứng dụng tra cứu DataSource qua JNDI theo tên `java:comp/env/jdbc/OrdersDB` nếu resource được cấu hình và liên kết đúng.

Không nên đặt password dạng rõ trong Context descriptor được commit vào Git. Có thể cấp password qua secret store, file quyền hạn chế hoặc cơ chế secret injection của nền tảng; sau đó chuyển giá trị đến Tomcat bằng nguồn property phù hợp. Nếu dùng `-Dorders.db.password=...`, cần hiểu rằng tham số có thể lộ qua process inspection, diagnostics hoặc cấu hình service. Không coi system property hay environment variable là kho bí mật tuyệt đối.

## 4. Cấu hình ứng dụng Java và framework

Tomcat quản lý container và cung cấp môi trường Servlet/JNDI. Ứng dụng chịu trách nhiệm đọc cấu hình nghiệp vụ như URL dịch vụ ngoài, feature flag, timeout, log level và các giới hạn riêng. Hai lớp cấu hình cần phối hợp nhưng không nên nhầm lẫn.

### 4.1. Đọc cấu hình qua Servlet API

Nếu khai báo `context-param` trong `web.xml`:

```xml
<context-param>
    <param-name>orders.mode</param-name>
    <param-value>standard</param-value>
</context-param>
```

Ứng dụng có thể đọc bằng:

```java
String mode = getServletContext()
        .getInitParameter("orders.mode");
```

Hoặc dùng `<Parameter>` trong Context descriptor để cấu hình theo Tomcat instance. Cần phân biệt `context-param` của web application với Java system property và environment variable; chúng là các nguồn khác nhau.

### 4.2. Externalized configuration trong Spring

Với Spring Framework hoặc Spring Boot, nên dùng cơ chế cấu hình ngoài của framework. Ví dụ một `application.yml`:

```yaml
orders:
  service-url: ${ORDERS_SERVICE_URL}
  request-timeout: ${ORDERS_REQUEST_TIMEOUT:3s}
```

Spring có thể lấy giá trị từ environment variable, Java system property, file cấu hình và các nguồn khác theo thứ tự ưu tiên của phiên bản/framework đang sử dụng. Placeholder mặc định `:3s` trong ví dụ là cú pháp của Spring; không được đem cú pháp mặc định này giả định rằng Tomcat Digester cũng hỗ trợ tương tự.

Có thể kích hoạt profile bằng `SPRING_PROFILES_ACTIVE=staging` hoặc `-Dspring.profiles.active=staging`, rồi dùng file cấu hình phù hợp như `application-staging.yml`. Cần kiểm tra chính sách profile và precedence của phiên bản Spring Boot đang chạy. Không phải mọi ứng dụng Servlet đều dùng Spring; ứng dụng Jakarta EE hoặc ứng dụng Java thuần có thể dùng JNDI, MicroProfile Config hoặc cơ chế cấu hình riêng.

### 4.3. JNDI cho tài nguyên do container quản lý

DataSource, mail session hoặc tài nguyên dùng chung có thể được khai báo ở cấp Tomcat và đưa vào namespace JNDI của ứng dụng. Ví dụ:

```java
Context context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup(
        "java:comp/env/jdbc/OrdersDB");
```

Thông tin kết nối theo môi trường được đặt ở Context descriptor hoặc cấu hình resource phù hợp, còn mã ứng dụng chỉ tra cứu tên JNDI ổn định. Nhờ đó, WAR không cần biết hostname hay credential của database cụ thể. Cần kiểm tra resource được khai báo đúng phạm vi, `ResourceLink` nếu dùng GlobalNamingResources, driver JDBC có sẵn ở classloader phù hợp và pool size phù hợp với tổng số instance.

## 5. Xác định nguồn và thứ tự ưu tiên của cấu hình

Không nên áp đặt một precedence chung cho toàn hệ thống. Hãy xác định nguồn theo từng loại cấu hình:

| Thành phần đọc cấu hình | Nguồn thường gặp | Cách xác định giá trị cuối |
|---|---|---|
| Tomcat `server.xml` / Context descriptor | Java system properties; environment nếu bật property source | Kiểm tra `CATALINA_OPTS`, service environment, placeholder và log khởi động |
| Servlet context parameter | `web.xml`, Context `<Parameter>` | Kiểm tra descriptor và `ServletContext.getInitParameter()` |
| JNDI Resource | Context descriptor, `server.xml` GlobalNamingResources, ResourceLink | Kiểm tra resource được bind vào namespace của ứng dụng |
| Spring configuration | File config, profile, environment, system properties và nguồn Spring khác | Dùng Actuator/config diagnostics phù hợp, log an toàn hoặc kiểm tra Spring `Environment` |
| Mã Java đọc trực tiếp | `System.getProperty()`, `System.getenv()` hoặc file | Kiểm tra đúng API và thứ tự fallback do ứng dụng định nghĩa |

Ví dụ, nếu Connector dùng `${tomcat.http.port}` thì kiểm tra Java system property mà Tomcat Digester đọc được. Nếu Spring dùng `${ORDERS_SERVICE_URL}` thì kiểm tra Spring Environment và các nguồn cấu hình của Spring. Nếu ứng dụng lookup `java:comp/env/jdbc/OrdersDB`, kiểm tra JNDI binding; thay đổi `ORDERS_DB_URL` không có tác dụng nếu resource JNDI không tham chiếu biến đó.

Nên có một tài liệu cấu hình cho từng key quan trọng, ghi rõ:

- Tên key và ý nghĩa nghiệp vụ/kỹ thuật.
- Thành phần đọc key (Tomcat, Servlet API, Spring, JNDI hay mã Java).
- Nguồn cấp giá trị và quy tắc ưu tiên.
- Có bắt buộc hay không, kiểu dữ liệu và giá trị hợp lệ.
- Có chứa secret hay dữ liệu nhạy cảm không.
- Chủ sở hữu, môi trường áp dụng và quy trình thay đổi.

## 6. Quản lý secret và dữ liệu nhạy cảm

Database password, API token, private key và credential không nên nằm trong Git, WAR, image hoặc log. Có thể dùng secret manager của nền tảng, vault, file secret được mount với quyền truy cập hạn chế hoặc cơ chế injection được tổ chức phê duyệt.

Một số nguyên tắc thực tế:

- Chỉ cấp secret cho service và môi trường cần dùng; không dùng chung credential production với development.
- Giới hạn quyền đọc file secret cho tài khoản hệ điều hành chạy Tomcat.
- Tránh ghi secret vào command line `-D...` nếu process list hoặc diagnostics có thể đọc được.
- Không in toàn bộ system properties, environment variables hoặc DataSource URL có chứa credential vào log.
- Có quy trình xoay vòng credential và kiểm tra kết nối sau khi thay đổi.
- Tách quyền quản trị cấu hình khỏi quyền triển khai ứng dụng khi hệ thống yêu cầu kiểm soát chặt.

Environment variable thuận tiện cho cấu hình container và service manager, nhưng vẫn có thể được đọc bởi người dùng hoặc tiến trình có đủ quyền trên host. Secret file với quyền phù hợp hoặc secret manager thường cung cấp khả năng kiểm soát tốt hơn; lựa chọn cuối cùng phụ thuộc nền tảng triển khai.

## 7. Kiểm tra cấu hình trước khi khởi động

Placeholder thiếu giá trị hoặc sai kiểu có thể khiến Tomcat không phân tích được cấu hình hoặc không khởi động Connector/Resource như mong đợi. Hãy xác thực các biến bắt buộc trước khi restart.

Ví dụ `setenv.sh` kiểm tra cổng trước khi đưa vào JVM:

```bash
: "${TOMCAT_HTTP_PORT:?TOMCAT_HTTP_PORT must be set}"
case "$TOMCAT_HTTP_PORT" in
  *[!0-9]*|'')
    echo "TOMCAT_HTTP_PORT must be numeric" >&2
    exit 1
    ;;
esac

export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dtomcat.http.port=${TOMCAT_HTTP_PORT}"
```

Đây là kiểm tra tối thiểu cho ví dụ cổng số. Với cấu hình thực tế, cần xác thực thêm khoảng cổng hợp lệ, hostname, URL, timeout, giới hạn pool và sự hiện diện của file keystore/secret. Tránh dùng giá trị mặc định âm thầm cho cấu hình bắt buộc trong production; thiếu biến quan trọng nên làm deployment thất bại sớm với thông báo rõ ràng.

Sau khi thay đổi, có thể kiểm tra theo trình tự:

1. Xem lại file `setenv`, systemd unit/drop-in hoặc Windows Service configuration.
2. Kiểm tra biến môi trường và system properties trong đúng tài khoản/service.
3. Kiểm tra cú pháp XML và đường dẫn file cấu hình.
4. Restart đúng Tomcat instance.
5. Đọc log startup để phát hiện placeholder chưa được thay, Connector bind lỗi hoặc JNDI resource khởi tạo thất bại.
6. Gọi health endpoint và kiểm tra ứng dụng kết nối đúng dependency của môi trường.
7. Ghi lại cấu hình đã áp dụng (không ghi secret) cùng phiên bản artifact và thời điểm triển khai.

## 8. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tomcat không khởi động sau khi thêm `${...}` | Property không tồn tại, property source chưa bật hoặc giá trị không hợp lệ | Kiểm tra JVM options, env service và log parser/configuration |
| Connector báo port không hợp lệ | Placeholder rỗng, có ký tự không phải số hoặc cổng ngoài phạm vi | Xác thực giá trị trước khi khởi động; kiểm tra `server.xml` đã được phân giải |
| `Address already in use` | Hai Connector/instance dùng cùng cổng | Kiểm tra port binding, `CATALINA_BASE` và service khác |
| Chạy ở terminal được nhưng systemd lỗi | Service không nhận biến từ shell profile | Dùng `EnvironmentFile`, unit/drop-in và kiểm tra môi trường service |
| Environment variable không thay thế trong Tomcat XML | Chưa cấu hình `EnvironmentPropertySource` hoặc tên key sai | Kiểm tra `org.apache.tomcat.util.digester.PROPERTY_SOURCE` và tên biến |
| Spring placeholder không được phân giải | Cấu hình thuộc Spring nhưng chỉ bật property source của Tomcat | Kiểm tra Spring Environment, profile và file cấu hình ứng dụng |
| JNDI lookup thất bại | Resource name, scope hoặc ResourceLink sai; resource không khởi tạo | Kiểm tra Context descriptor, GlobalNamingResources và log naming/resource |
| Ứng dụng kết nối nhầm database | Giá trị theo môi trường sai hoặc nguồn cấu hình khác đang thắng | Kiểm tra URL đã được ứng dụng sử dụng, JNDI binding và cấu hình framework |
| Secret bị lộ trong log/process list | Ghi cấu hình nhạy cảm vào command line hoặc log | Xoay vòng secret, loại bỏ logging và chuyển sang nguồn secret an toàn hơn |
| Thay file config nhưng hành vi không đổi | Chưa restart/reload đúng thành phần hoặc sửa nhầm `CATALINA_BASE` | Xác minh PID, `CATALINA_BASE`, thời gian file và log khởi động |

Khi kiểm tra cấu hình runtime, không dump toàn bộ environment hoặc system properties vào log production. Chỉ ghi tên key không nhạy cảm, nguồn và trạng thái có/không; với secret, chỉ xác nhận đã được cấp mà không hiển thị giá trị.

## 9. Quy trình triển khai theo môi trường

Một quy trình phù hợp cho ứng dụng Tomcat có thể gồm:

1. **Build:** tạo WAR bất biến, gắn version hoặc checksum để nhận diện artifact.
2. **Chuẩn bị môi trường:** tạo `CATALINA_BASE`, Context descriptor và service configuration cho dev/test/staging/production.
3. **Cấp cấu hình:** truyền system properties hoặc environment variables cho Tomcat; cấp secret bằng secret manager hoặc file bảo vệ.
4. **Kiểm tra:** xác thực key bắt buộc, kiểu dữ liệu, endpoint, port, JNDI resource và quyền file.
5. **Triển khai:** deploy cùng artifact vào môi trường đích, restart/reload theo quy trình vận hành.
6. **Smoke test:** kiểm tra health endpoint, database, message broker, email sandbox/gateway và các dịch vụ phụ thuộc.
7. **Quan sát:** theo dõi startup log, error rate, latency, pool usage và log ứng dụng.
8. **Rollback:** giữ artifact và bản cấu hình trước đó; khôi phục cả hai thành phần khi cần, đồng thời xử lý migration dữ liệu theo kế hoạch riêng.

Thay đổi cấu hình production cũng là một lần thay đổi vận hành. Nên review diff, giới hạn người có quyền sửa, lưu phiên bản cấu hình và ghi nhận ai/when/why. Với thay đổi cần restart, hãy lập kế hoạch drain request hoặc rolling restart để giảm gián đoạn.

## 10. Ví dụ tổng hợp: cùng WAR chạy ở staging và production

Giả sử ứng dụng dùng Tomcat Context descriptor để khai báo DataSource và Servlet context parameter. Cấu hình Tomcat XML dùng system properties:

```xml
<Context>
    <Parameter name="orders.mode" value="${orders.mode}" override="false" />

    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="${orders.db.url}"
        username="${orders.db.username}"
        password="${ORDERS_DB_PASSWORD}"
        maxActive="30"
        maxIdle="10" />
</Context>
```

Trong `setenv.sh` của staging:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource \
  -Dorders.mode=staging \
  -Dorders.db.url=jdbc:postgresql://staging-db.internal:5432/orders \
  -Dorders.db.username=orders_staging"
```

Trong `setenv.sh` của production:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource \
  -Dorders.mode=production \
  -Dorders.db.url=jdbc:postgresql://orders-db.internal:5432/orders \
  -Dorders.db.username=orders_runtime"
```

`ORDERS_DB_PASSWORD` được cấp vào môi trường của service từ secret store hoặc file secret có quyền hạn chế; `EnvironmentPropertySource` đã được bật như phần trước nên Tomcat có thể thay placeholder khi đọc Context descriptor. Không commit file secret vào repository. Ví dụ này không đặt password trong WAR hay file cấu hình version control.

Hai môi trường triển khai cùng `orders.war`, nhưng mỗi Tomcat instance đọc Context descriptor và system properties của môi trường mình. Ứng dụng lấy `orders.mode` từ ServletContext và DataSource từ JNDI. Khi điều tra sự cố, có thể xác nhận mode và database host đã được chọn mà không cần in password.

## 11. Checklist thiết kế cấu hình

- [ ] Artifact giống nhau giữa các môi trường và không chứa endpoint/credential đặc thù.
- [ ] Mỗi key có tên, kiểu dữ liệu, mô tả, nguồn và chủ sở hữu rõ ràng.
- [ ] Phân biệt placeholder của Tomcat với placeholder của framework.
- [ ] Chỉ bật `EnvironmentPropertySource` khi cần dùng environment variable trong Tomcat XML.
- [ ] `CATALINA_BASE` và service environment trỏ đúng môi trường/instance.
- [ ] Không có secret trong Git, WAR, image, log hoặc command line không được bảo vệ.
- [ ] Cấu hình bắt buộc được xác thực trước khi khởi động.
- [ ] JNDI resource và connection pool phù hợp với tổng số instance.
- [ ] Có smoke test, quan sát sau triển khai và phương án rollback cấu hình.

## Kết luận

Property replacement cho phép Tomcat nhận giá trị cấu hình từ Java system properties và, khi bật `EnvironmentPropertySource`, từ environment variables. Cấu hình theo môi trường nên được cấp bên ngoài WAR, gắn với đúng `CATALINA_BASE` và service, còn ứng dụng dùng Servlet API, JNDI hoặc framework để đọc cấu hình nghiệp vụ. Khi phân biệt rõ bộ phân giải của Tomcat với bộ phân giải của framework, quản lý secret đúng cách và xác thực cấu hình trước khi khởi động, cùng một artifact có thể được triển khai nhất quán qua development, test, staging và production.
