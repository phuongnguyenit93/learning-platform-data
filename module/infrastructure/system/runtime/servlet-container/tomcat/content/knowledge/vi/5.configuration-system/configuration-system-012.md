# Quản lý bí mật và tránh sao chép cấu hình không còn phù hợp phiên bản

Apache Tomcat cần cấu hình để mở connector, triển khai ứng dụng, kết nối database, xác thực người dùng và bảo vệ kết nối TLS. Một phần cấu hình là thông tin vận hành thông thường như cổng lắng nghe, timeout hoặc context path. Phần khác là **bí mật** (secret), chẳng hạn mật khẩu database, token, private key, mật khẩu keystore và thông tin xác thực để kết nối LDAP hoặc dịch vụ bên ngoài.

Hai nhóm thông tin cần được quản lý theo cách khác nhau. Cấu hình thông thường có thể được lưu trong file cấu hình hoặc hệ thống quản lý mã nguồn. Bí mật cần có nơi lưu trữ, quyền truy cập, cách cấp phát, luân chuyển và thu hồi riêng. Khi nâng cấp Tomcat, đội vận hành cũng cần xem lại cấu hình theo phiên bản mới để tránh mang theo các thuộc tính cũ, mặc định bảo mật đã thay đổi hoặc cấu hình không còn được hỗ trợ.

## 1. Nhận diện bí mật trong hệ thống Tomcat

### 1.1. Những loại bí mật thường gặp

Một hệ thống Tomcat có thể sử dụng nhiều loại bí mật ở các lớp khác nhau:

| Loại bí mật | Ví dụ | Nơi có thể được sử dụng |
|---|---|---|
| Tài khoản database | Username/password của PostgreSQL, MySQL hoặc Oracle | JNDI DataSource, JDBC pool, ứng dụng Java |
| Thông tin xác thực directory | Bind DN và password LDAP | `JNDIRealm`, thư viện LDAP của ứng dụng |
| Token dịch vụ | API key, OAuth client secret, token truy cập object storage | Ứng dụng, job nền, tích hợp hệ thống |
| Khóa TLS | Private key, mật khẩu keystore hoặc truststore | HTTPS Connector, reverse proxy, kết nối TLS outbound |
| Tài khoản quản trị | Tài khoản Tomcat Manager, JMX hoặc công cụ triển khai | `tomcat-users.xml`, Realm, hệ thống quản trị |
| Khóa ký và mã hóa | Khóa ký JWT, khóa mã hóa dữ liệu hoặc khóa bảo vệ cookie | Ứng dụng và dịch vụ phụ trợ |
| Bí mật CI/CD | Token tải artifact, credential triển khai hoặc tài khoản service | Pipeline build, release và deploy |

Không phải mọi giá trị trong cấu hình đều là secret. Hostname database, tên pool, context path và số cổng thường là cấu hình thông thường. Password, private key và token có khả năng cấp quyền truy cập nên phải được bảo vệ như bí mật.

### 1.2. Vì sao file cấu hình dễ làm lộ bí mật?

Tomcat sử dụng nhiều file XML và properties. Một số ví dụ:

- `conf/server.xml`: Connector, Engine, Host, Realm và GlobalNamingResources.
- `conf/context.xml` hoặc Context descriptor riêng: Resource, DataSource, Environment và cấu hình ứng dụng.
- `conf/tomcat-users.xml`: tài khoản và role cho các Realm sử dụng user database.
- `conf/catalina.properties`: system properties và cấu hình classloader.
- `bin/setenv.sh` hoặc `bin/setenv.bat`: tùy chỉnh JVM options và biến khởi động.
- File cấu hình của ứng dụng trong WAR, chẳng hạn `WEB-INF/classes/application.properties`.

Nếu ghi mật khẩu thật trực tiếp vào những file này, bí mật có thể đi theo Git commit, bản build, WAR, container image, bản backup, log hỗ trợ hoặc bản sao cấu hình giữa môi trường development, staging và production. Quyền đọc file cấu hình thường rộng hơn quyền cần thiết để sử dụng một bí mật cụ thể.

Một cấu hình có thể hợp lệ về cú pháp XML nhưng vẫn không an toàn về vận hành. Ví dụ, `server.xml` có thể chứa password database và được cấp quyền đọc cho nhiều nhóm hỗ trợ. Vì vậy, kiểm tra cấu hình phải xem cả tính đúng đắn kỹ thuật lẫn đường đi của dữ liệu nhạy cảm.

### 1.3. Phân biệt cấu hình và secret

Ví dụ một cấu hình DataSource:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal:5432/orders"
    username="orders_app"
    password="example-only-placeholder"
    maxTotal="30" />
```

Trong ví dụ này:

- `url`, `driverClassName` và `maxTotal` là cấu hình kết nối/pool.
- `username` là thông tin nhận diện tài khoản; tùy chính sách, có thể được coi là dữ liệu nhạy cảm.
- `password` là secret cần được cấp từ hệ thống quản lý bí mật.

Không đưa password thật vào file ví dụ, tài liệu, issue, ticket hoặc đoạn cấu hình được chia sẻ. Khi cần trao đổi, dùng tên biến hoặc giá trị giả rõ ràng như `ORDERS_DB_PASSWORD`.

## 2. Nguyên tắc quản lý bí mật

### 2.1. Lưu bí mật trong hệ thống chuyên dụng

Ưu tiên dùng secret manager hoặc cơ chế secret của nền tảng triển khai. Một hệ thống phù hợp nên hỗ trợ:

- Mã hóa dữ liệu khi lưu trữ và khi truyền.
- Phân quyền chi tiết theo ứng dụng, môi trường và từng secret.
- Ghi audit log về việc tạo, đọc, cập nhật, xoay vòng và thu hồi.
- Luân chuyển định kỳ hoặc theo sự kiện, có thể tự động hóa.
- Thu hồi nhanh khi nghi ngờ bị lộ.
- Cấp credential ngắn hạn hoặc credential động nếu hệ thống phụ trợ hỗ trợ.

Ví dụ về loại giải pháp là Vault hoặc secret manager do cloud provider cung cấp. Tomcat không bắt buộc phải phụ thuộc một nhà cung cấp cụ thể; cách tích hợp cần phù hợp với nền tảng và mô hình định danh workload của tổ chức.

### 2.2. Nguyên tắc least privilege

Mỗi ứng dụng nên dùng tài khoản và secret có quyền tối thiểu để thực hiện công việc của nó. Ví dụ, ứng dụng `orders` chỉ cần quyền đọc/ghi một số bảng nghiệp vụ thì tài khoản database của nó không nên có quyền quản trị toàn bộ database hoặc truy cập schema của ứng dụng khác.

Nên áp dụng các quy tắc sau:

- Tạo credential riêng cho từng ứng dụng và từng môi trường.
- Không dùng chung mật khẩu production với staging hoặc development.
- Không dùng tài khoản quản trị database cho kết nối runtime thông thường.
- Giới hạn ai có thể đọc, cập nhật và thu hồi từng secret.
- Dùng danh tính workload hoặc service account thay cho credential người dùng khi nền tảng hỗ trợ.
- Ghi nhận mục đích, chủ sở hữu, ứng dụng sử dụng và thời điểm cần xoay vòng.

Phân quyền nhỏ giúp giảm phạm vi ảnh hưởng nếu một ứng dụng hoặc một credential bị xâm phạm.

### 2.3. Giảm số lần bí mật xuất hiện

Một secret càng được sao chép qua nhiều file, pipeline và môi trường thì càng khó kiểm soát. Chỉ nên cấp bí mật cho thành phần thực sự cần sử dụng. Pipeline build thông thường không cần đọc password database production nếu ứng dụng chỉ cần credential lúc chạy.

Ưu tiên để workload sau khi triển khai tự xác thực với secret manager bằng identity của nền tảng, sau đó lấy secret cần thiết khi runtime. Nếu mô hình này chưa khả thi, orchestrator có thể cấp secret qua file mount hoặc cơ chế inject có kiểm soát. Hạn chế để con người sao chép password qua clipboard, chat, ticket hoặc biến môi trường được ghi lại trong log.

### 2.4. Luân chuyển, thu hồi và hết hạn

Secret có vòng đời gồm tạo, cấp phát, sử dụng, luân chuyển, thu hồi và hết hạn. Cần thiết kế trước cách thay credential để khi có sự cố không phải tìm thủ công mọi file đang chứa mật khẩu cũ.

Với credential database tĩnh, một quy trình luân chuyển an toàn thường gồm:

1. Tạo credential mới với quyền tương đương hoặc hẹp hơn credential cũ.
2. Cấp credential mới cho secret manager hoặc nguồn cấp secret của workload.
3. Cập nhật cấu hình runtime và làm mới connection pool theo quy trình phù hợp.
4. Kiểm tra kết nối mới, health check và các thao tác database quan trọng.
5. Thu hồi credential cũ sau khi xác nhận không còn client hợp lệ sử dụng nó.
6. Ghi nhận thời điểm, người hoặc workload thực hiện, kết quả và các hệ thống liên quan.

Nếu database hỗ trợ hai credential hoạt động song song, có thể dùng giai đoạn chuyển tiếp để giảm gián đoạn. Nếu không, cần lập kế hoạch thời điểm thay đổi, restart hoặc refresh pool, và chuẩn bị rollback trong giới hạn an toàn. Restart Tomcat tự nó không thu hồi credential đã bị lộ; credential cũ vẫn có thể được sử dụng cho tới khi hệ thống phụ trợ vô hiệu hóa nó.

### 2.5. Không ghi secret vào log

Không ghi password, token, private key, cookie xác thực hoặc toàn bộ connection string chứa credential vào log. Điều này áp dụng cho:

- Log startup và log ứng dụng.
- Access log và log debug của framework.
- Exception message và log khi kết nối database thất bại.
- Pipeline output, shell trace và log của container runtime.
- JMX dump, heap dump, thread dump hoặc gói hỗ trợ vận hành.

Khi cần xác nhận cấu hình đã được nạp, chỉ log tên secret, trạng thái có/không có, phiên bản hoặc fingerprint phù hợp; không log giá trị bí mật. Nếu cần fingerprint, phải dùng phương pháp không cho phép suy ra secret có entropy thấp.

## 3. Nạp secret vào cấu hình Tomcat

Tomcat hỗ trợ thay thế thuộc tính trong các file cấu hình XML bằng cú pháp `${propertyName}`. Cần hiểu nguồn thuộc tính nào được bật trong phiên bản đang chạy để tránh nhầm rằng mọi biến môi trường đều tự động được đọc.

### 3.1. Thay thế bằng JVM system properties

Trong cấu hình Tomcat, property replacement mặc định hỗ trợ system properties. Các giá trị có thể được cung cấp bằng `-D` hoặc từ những system properties mà JVM/Tomcat đã thiết lập.

Ví dụ cấu hình một thuộc tính không nhạy cảm:

```xml
<Connector
    port="${tomcat.http.port}"
    protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

JVM có thể được khởi chạy với một system property tương ứng:

```bash
CATALINA_OPTS="$CATALINA_OPTS -Dtomcat.http.port=8080"
export CATALINA_OPTS
```

Đây là ví dụ cho giá trị cổng, không phải hướng dẫn truyền password qua dòng lệnh. Giá trị đặt sau `-D` có thể xuất hiện trong thông tin tiến trình, công cụ chẩn đoán hoặc log khởi chạy tùy môi trường. Không nên truyền secret thật bằng command-line argument nếu có phương thức cấp secret an toàn hơn.

### 3.2. Đọc biến môi trường bằng EnvironmentPropertySource

Trong các phiên bản Tomcat có hỗ trợ `org.apache.tomcat.util.digester.EnvironmentPropertySource`, có thể cấu hình property source để lấy placeholder từ environment của tiến trình. Theo tài liệu Tomcat 11, property source này phải được thêm qua system property `org.apache.tomcat.util.digester.PROPERTY_SOURCE`; nó không nên được giả định là đã bật nếu chưa cấu hình.

Ví dụ trong `bin/setenv.sh`:

```bash
CATALINA_OPTS="$CATALINA_OPTS -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource"
export CATALINA_OPTS
```

Trên Windows, có thể cấu hình trong `bin/setenv.bat`:

```bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource"
```

Hai ví dụ trên chỉ bật nguồn đọc biến môi trường. Không ghi giá trị secret thật vào `setenv.sh`, `setenv.bat`, `server.xml` hoặc file được quản lý trong Git. Secret phải được nền tảng triển khai cấp cho môi trường runtime theo chính sách riêng.

Sau khi property source được bật, Context descriptor có thể tham chiếu tên biến:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30"
        maxWaitMillis="10000" />
</Context>
```

Orchestrator hoặc service manager cần cấp `ORDERS_DB_USER` và `ORDERS_DB_PASSWORD` cho đúng tiến trình Tomcat. Ví dụ tên biến chỉ là placeholder; không đặt giá trị thật vào file XML.

**Lưu ý về phiên bản:** kiểm tra tài liệu Configuration Reference của đúng nhánh Tomcat để xác nhận property source và cú pháp đang dùng. Không sao chép cấu hình `PROPERTY_SOURCE` từ một bản mới sang bản cũ mà chưa xác minh class đó có tồn tại và hoạt động trong phiên bản đích.

### 3.3. System properties và environment variables khác nhau

| Nguồn | Cách cung cấp | Đặc điểm và giới hạn |
|---|---|---|
| JVM system property | `-Dname=value`, JVM hoặc file `catalina.properties` | Tomcat hỗ trợ property replacement mặc định; giá trị có thể lộ qua thông tin tiến trình hoặc công cụ chẩn đoán |
| Environment variable | Môi trường của tiến trình | Cần cấu hình `EnvironmentPropertySource` cho XML Tomcat; có thể bị tiến trình khác, log hoặc system dump quan sát tùy hệ điều hành |
| Secret file mount | File được orchestrator mount vào runtime | Có thể giới hạn quyền đọc và không đưa giá trị vào command line; ứng dụng hoặc property source phù hợp phải đọc file |
| Secret manager API | Workload xác thực rồi đọc secret lúc runtime | Có thể hỗ trợ credential ngắn hạn, audit và rotation; cần tích hợp identity, mạng và xử lý lỗi |
| Custom PropertySource | Lớp Java do tổ chức triển khai | Có thể tích hợp nguồn bí mật riêng; cần quản lý dependency, classloader, lỗi, cache và lifecycle |

Environment variable thuận tiện nhưng không mặc nhiên là nơi an toàn nhất. OWASP lưu ý biến môi trường thường có thể được các process khác đọc hoặc xuất hiện trong log và system dump. Khi nền tảng hỗ trợ, file mount chỉ đọc hoặc lấy secret trực tiếp từ secret manager có thể phù hợp hơn. Không hard-code secret trong Dockerfile bằng `ENV` hoặc `ARG` vì giá trị có thể lưu trong metadata/layer của image.

### 3.4. Property replacement không phải tính năng chung cho mọi file

Tomcat đọc và thay thế thuộc tính trong các file cấu hình do Tomcat phân tích bằng cơ chế của nó. Điều này không có nghĩa mọi file `.properties`, YAML hoặc XML nằm trong WAR đều tự động hiểu `${NAME}` theo cùng một quy tắc.

Ví dụ:

- `server.xml` và Context descriptor được Tomcat phân tích theo cơ chế property replacement của container.
- `application.properties` có thể được Spring Boot hoặc thư viện khác đọc bằng cơ chế riêng.
- File cấu hình do ứng dụng tự đọc cần được ứng dụng hoặc framework hỗ trợ biến môi trường/secret file.

Không giả định rằng cấu hình trong `WEB-INF/classes` sẽ được thay thế giống `server.xml`. Hãy xác định thành phần nào đọc file và kiểm tra tài liệu của chính thành phần đó.

### 3.5. Không dùng giá trị mặc định cho secret production

Tomcat hỗ trợ cú pháp placeholder có thể kèm giá trị mặc định, tùy property source và phiên bản. Giá trị mặc định phù hợp với cấu hình không nhạy cảm như cổng development, nhưng không nên dùng để âm thầm thay thế một secret bị thiếu.

Không dùng cách như:

```xml
<!-- Không dùng fallback yếu cho môi trường production -->
<Resource password="${ORDERS_DB_PASSWORD:-changeme}" />
```

Nếu secret không được cấp, ứng dụng phải không khởi động hoặc không chuyển sang trạng thái sẵn sàng theo cách có thể quan sát được. Cần kiểm tra việc nạp secret bằng trạng thái/health check mà không in giá trị ra log. Không để password mặc định, password rỗng hoặc tài khoản dùng chung làm phương án dự phòng.

## 4. Quản lý DataSource và JNDI có chứa bí mật

### 4.1. Đặt cấu hình DataSource ở phạm vi phù hợp

Tomcat có thể cung cấp DataSource qua JNDI. Resource có thể được khai báo trong Context của ứng dụng hoặc trong `GlobalNamingResources` nếu cần chia sẻ theo phạm vi server và được liên kết tới ứng dụng bằng ResourceLink.

Với DataSource riêng cho ứng dụng, Context descriptor thường giúp giới hạn cấu hình trong đúng ứng dụng. Ví dụ:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30"
        maxIdle="10"
        maxWaitMillis="10000" />
</Context>
```

Ví dụ dùng thuộc tính pool minh họa; hãy xác minh đúng resource factory và phiên bản pool đang sử dụng. Tomcat JDBC Pool và Apache Commons DBCP có tên thuộc tính cũng như hành vi khác nhau giữa các phiên bản. Không lấy nguyên một Resource definition cũ mà không kiểm tra migration guide.

### 4.2. Ứng dụng tra cứu DataSource

Ứng dụng khai báo tham chiếu resource trong `WEB-INF/web.xml`:

```xml
<resource-ref>
    <description>Orders database</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

Mã ứng dụng tra cứu qua JNDI:

```java
import java.sql.Connection;
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup(
        "java:comp/env/jdbc/OrdersDB");

try (Connection connection = dataSource.getConnection()) {
    // Thực hiện thao tác database
}
```

`javax.sql.DataSource` và `javax.naming.InitialContext` là API Java SE nên vẫn dùng namespace `javax` kể cả khi ứng dụng chuyển sang Jakarta Servlet API. JNDI giúp ứng dụng chỉ biết tên resource, còn thông tin kết nối và credential do container/environment quản lý.

### 4.3. Phân biệt password DataSource và password của Realm

Tomcat có `CredentialHandler` để Realm so sánh credential người dùng cung cấp với credential được lưu trong nguồn dữ liệu xác thực của Realm. Cơ chế này có thể lưu password người dùng dưới dạng digest/hash phù hợp.

CredentialHandler không phải công cụ mã hóa password database trong thuộc tính `password` của DataSource. Password database cần được sử dụng để xác thực với database, vì vậy không thể thay bằng một digest một chiều. Không dùng `digest.sh` hoặc `CredentialHandler` để tạo giá trị rồi đưa vào thuộc tính password của JDBC Resource với kỳ vọng Tomcat tự giải mã.

Nếu cần bảo vệ password người dùng cho Realm, cấu hình CredentialHandler theo tài liệu Realm. Nếu cần bảo vệ database credential, dùng secret manager, quyền file, property source hoặc tích hợp bí mật phù hợp với runtime.

## 5. Bảo vệ TLS keystore và private key

### 5.1. Phân biệt chứng thư và private key

Chứng thư TLS có thể được phân phối công khai, nhưng private key phải được bảo vệ. Keystore thường chứa private key và certificate chain; truststore chứa các CA/chứng thư được tin cậy. Mật khẩu keystore/truststore cũng là secret nếu nó bảo vệ quyền truy cập khóa.

Các nguyên tắc vận hành:

- Không commit file keystore chứa private key vào repository.
- Không đóng gói private key hoặc mật khẩu keystore vào WAR/container image dùng chung.
- Giới hạn quyền đọc file theo tài khoản chạy Tomcat.
- Lưu bản backup khóa theo quy trình bảo vệ và phục hồi được kiểm soát.
- Ghi nhận chủ sở hữu, mục đích, hostname, ngày hết hạn và quy trình gia hạn chứng thư.
- Luân chuyển private key và chứng thư theo chính sách PKI của tổ chức.

### 5.2. Tham chiếu đường dẫn và mật khẩu từ cấu hình runtime

Ví dụ Connector HTTPS sử dụng đường dẫn keystore và placeholder cho mật khẩu:

```xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="${TOMCAT_TLS_KEYSTORE}"
            certificateKeystorePassword="${TOMCAT_TLS_KEYSTORE_PASSWORD}"
            certificateKeystoreType="PKCS12" />
    </SSLHostConfig>
</Connector>
```

Đây là ví dụ cho connector TLS trực tiếp trên Tomcat. Property source cần được cấu hình nếu các placeholder lấy từ environment variables. File keystore nên được mount hoặc cấp từ kho khóa với quyền truy cập tối thiểu; placeholder chỉ thay giá trị cấu hình tại thời điểm Tomcat đọc XML.

Nếu TLS kết thúc tại reverse proxy, private key công khai có thể nằm ở proxy thay vì Tomcat. Khi đó vẫn cần đánh giá bảo vệ khóa ở proxy và bảo vệ chặng proxy–Tomcat theo yêu cầu mạng nội bộ.

### 5.3. Lập kế hoạch gia hạn và thay khóa

Không chờ tới ngày chứng thư hết hạn mới xử lý. Theo dõi thời hạn và tạo cảnh báo trước ngày hết hạn đủ lâu để có thể cấp chứng thư mới, triển khai, xác minh hostname/chain và rollback nếu cần.

Khi thay private key hoặc keystore:

1. Xác định các connector/virtual host đang dùng keystore đó.
2. Tạo hoặc nhận keystore mới từ quy trình PKI đã được phê duyệt.
3. Cấp file và mật khẩu theo kênh secret an toàn.
4. Cập nhật đường dẫn/secret reference cho đúng instance.
5. Reload hoặc restart theo cơ chế được hỗ trợ ở phiên bản Tomcat đang dùng.
6. Kiểm tra chứng thư thực tế được client nhận, chain, hostname và giao thức TLS.
7. Thu hồi hoặc lưu trữ khóa cũ theo chính sách PKI và yêu cầu khôi phục.

Không ghi private key, nội dung keystore hoặc mật khẩu vào log khi kiểm tra TLS. Có thể kiểm tra fingerprint, subject, SAN và thời hạn mà không cần hiển thị private key.

## 6. Tránh sao chép cấu hình không còn phù hợp phiên bản

### 6.1. Vì sao không nên chép nguyên `conf` từ phiên bản cũ?

Tomcat thay đổi cấu hình mặc định, thuộc tính, implementation và yêu cầu bảo mật theo từng nhánh. Một file cấu hình cũ có thể chứa:

- Thuộc tính đã deprecated hoặc bị loại bỏ.
- Giá trị mặc định cũ làm vô hiệu cải tiến bảo mật của bản mới.
- Cấu hình Connector hoặc TLS không còn phù hợp với Java runtime.
- Thuộc tính pool không tương thích với phiên bản DBCP/JDBC pool mới.
- Realm, Valve hoặc module tùy biến dùng API cũ.
- Namespace hoặc version của descriptor không tương thích Servlet/Jakarta EE.
- Đường dẫn tuyệt đối, tên biến môi trường hoặc secret reference của môi trường cũ.

Việc copy nguyên thư mục `conf` có thể làm mất các mặc định an toàn mới hoặc khiến Tomcat không khởi động. Tương tự, copy toàn bộ `webapps` mặc định cũ có thể mang theo ứng dụng mẫu, tài khoản hoặc nội dung không còn cần thiết.

### 6.2. Bắt đầu từ cấu hình stock của phiên bản đích

Khi nâng cấp major version, hướng dẫn Apache khuyến nghị bắt đầu từ một bản cài đặt Tomcat mới (stock installation), sau đó điều chỉnh cấu hình mới theo nhu cầu môi trường và triển khai ứng dụng. `server.xml` là file quan trọng cần rà soát.

Quy trình so sánh:

1. Giữ bản cấu hình hiện tại và distribution stock của phiên bản đang chạy.
2. Tạo distribution stock của phiên bản đích.
3. So sánh file cấu hình tùy chỉnh với file stock cùng phiên bản nguồn để xác định delta do tổ chức tạo ra.
4. Đọc migration guide và changelog của phiên bản đích.
5. So sánh delta cũ với file stock của phiên bản đích.
6. Chuyển từng thay đổi còn cần thiết sang file mới, đồng thời cập nhật cú pháp/thuộc tính theo tài liệu phiên bản đích.
7. Kiểm thử trên staging, xem log startup và xác minh chức năng trước khi triển khai production.

Ví dụ dùng `diff` trên Linux:

```bash
diff -u /opt/tomcat-old-stock/conf/server.xml \
        /srv/tomcat-old/conf/server.xml
```

Ví dụ so sánh file trên Windows PowerShell:

```powershell
Compare-Object `
  (Get-Content 'C:\tomcat-old-stock\conf\server.xml') `
  (Get-Content 'C:\tomcat-old\conf\server.xml')
```

Các lệnh trên giúp tìm khác biệt giữa file stock và file đã tùy chỉnh ở phiên bản cũ. Tiếp theo, người vận hành phải đánh giá từng khác biệt và áp dụng có chọn lọc vào cấu hình stock của phiên bản mới. Không lấy output diff rồi dán toàn bộ sang file mới mà chưa đọc migration guide.

### 6.3. Những file thường cần rà soát

Khi nâng cấp, kiểm tra các file sau nếu tổ chức đã tùy chỉnh chúng:

| File | Nội dung cần xem lại |
|---|---|
| `conf/server.xml` | Connector, Engine, Host, Realm, Valve, GlobalNamingResources, TLS và các thuộc tính đã đổi |
| `conf/web.xml` | Default servlet, MIME mapping, session cookie, security constraint và cấu hình mặc định cho ứng dụng |
| `conf/context.xml` | Cấu hình Context mặc định, Resource và watched resources |
| `conf/tomcat-users.xml` | User, role, Realm và quyền truy cập Manager/Host Manager |
| `conf/logging.properties` | Handler, logger, đường dẫn và mức log |
| `conf/catalina.properties` | Classloader, package access và system properties |
| `conf/catalina.policy` | Chính sách quyền nếu môi trường có sử dụng SecurityManager/cơ chế liên quan |
| `conf/jaspic-providers.xml` | Provider xác thực nếu còn được dùng ở phiên bản đích |
| `bin/setenv.sh` / `bin/setenv.bat` | JVM options, heap, system properties và property source |
| Context descriptor riêng | JNDI Resource, docBase, Realm, Valve và placeholder secret |

Không phải mọi file đều tồn tại hoặc cần tùy chỉnh trong mọi cài đặt. Chỉ chuyển những thay đổi có chủ đích và vẫn cần thiết.

### 6.4. Tách `CATALINA_HOME` và `CATALINA_BASE`

Tomcat hỗ trợ dùng `CATALINA_HOME` cho distribution cài đặt và `CATALINA_BASE` cho một instance với cấu hình, log, ứng dụng và dữ liệu runtime riêng. Tách hai thư mục giúp quản lý nhiều instance và nâng cấp distribution thuận tiện hơn.

Ví dụ bố cục:

```text
/opt/tomcat/
└── bin/                  # CATALINA_HOME: script và binary

/srv/tomcat-orders/
├── conf/                 # Cấu hình instance
├── logs/                 # Log instance
├── webapps/              # Ứng dụng triển khai
├── work/                 # Dữ liệu làm việc sinh ra
├── temp/                 # File tạm
└── bin/setenv.sh         # JVM options của instance (nếu dùng)
```

Khi nâng cấp distribution, có thể cài `CATALINA_HOME` mới rồi trỏ instance tới nó sau khi cấu hình đã được rà soát. Tuy nhiên, không nên copy đè `CATALINA_BASE/conf` cũ vào bản mới một cách máy móc. `CATALINA_BASE` vẫn cần được đối chiếu với cấu hình stock và migration guide của phiên bản đích.

Secret nên được cấp ngoài repository và ngoài artifact distribution. Nếu file secret được mount vào instance, đặt nó ở vị trí có quyền truy cập hạn chế, không đặt trong thư mục được phục vụ như web resource và không đưa vào backup thông thường nếu chưa có cơ chế mã hóa/kiểm soát phù hợp.

### 6.5. Phân biệt cấu hình tùy chỉnh và mặc định cũ

Khi rà soát một khác biệt, hãy trả lời:

- Ai đã thêm cấu hình này và vì mục đích gì?
- Ứng dụng hoặc connector nào đang phụ thuộc vào nó?
- Phiên bản mới có còn hỗ trợ thuộc tính hoặc implementation đó không?
- Giá trị mới có trùng với mặc định stock không?
- Việc giữ giá trị cũ có vô hiệu thay đổi bảo mật hoặc cải tiến mới không?
- Có thể bỏ cấu hình tùy chỉnh và dùng mặc định mới không?

Nếu không xác định được chủ sở hữu hoặc lý do tồn tại của một thuộc tính cũ, không nên tự động mang nó sang production. Ghi nhận quyết định, người xác nhận và kết quả kiểm thử trong tài liệu thay đổi cấu hình.

## 7. Quản lý cấu hình theo môi trường

### 7.1. Tách cấu hình chung và cấu hình riêng môi trường

Thông thường, development, staging và production dùng cùng một cấu trúc ứng dụng nhưng có endpoint, tài nguyên và credential khác nhau. Nên giữ template cấu hình chung và cấp giá trị riêng từ hệ thống triển khai.

Ví dụ:

| Thông tin | Development | Staging | Production |
|---|---|---|---|
| Database host | `db-dev.internal` | `db-stg.internal` | `db-prod.internal` |
| Database name | `orders_dev` | `orders_stg` | `orders` |
| Credential | Secret riêng dev | Secret riêng staging | Secret riêng production |
| TLS certificate | Chứng thư dev/test | Chứng thư staging | Chứng thư production |
| Logging | Debug có kiểm soát | Info | Info/Warn theo chính sách |

Không sao chép secret từ production sang staging để “giống môi trường thật”. Nếu cần dữ liệu thử nghiệm, dùng tài khoản và dữ liệu đã được cấp riêng theo chính sách bảo vệ dữ liệu.

### 7.2. Template cấu hình có placeholder

Có thể quản lý template cấu hình không chứa secret trong Git:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    url="${ORDERS_DB_URL}"
    username="${ORDERS_DB_USER}"
    password="${ORDERS_DB_PASSWORD}"
    maxTotal="30" />
```

Repository chỉ lưu tên biến và cấu trúc cấu hình. Pipeline hoặc orchestrator cấp giá trị thật cho đúng instance khi triển khai. Quyền đọc template trong Git không đồng nghĩa quyền đọc secret production.

Không đưa secret vào file `.env` đã commit hoặc vào giá trị mặc định trong template. Nếu cần file `.env` cho local development, phải dùng giá trị giả hoặc secret local riêng và loại file chứa giá trị thật khỏi repository.

### 7.3. Ghi nhận metadata cho cấu hình

Mỗi cấu hình quan trọng nên có thông tin:

- Chủ sở hữu và ứng dụng sử dụng.
- Phiên bản Tomcat/Java mà cấu hình đã được xác minh.
- Môi trường áp dụng.
- Lý do tồn tại và tác động nếu thay đổi.
- Secret reference hoặc tên biến, không ghi giá trị secret.
- Ngày rà soát gần nhất và người phê duyệt.
- Quy trình triển khai, kiểm thử và rollback.

Metadata giúp phân biệt cấu hình còn cần thiết với cấu hình sót lại từ lần cài đặt cũ.

## 8. Kiểm tra và xác minh sau khi thay cấu hình

### 8.1. Kiểm tra trước khi khởi động

Trước khi triển khai cấu hình mới, xác minh:

1. Phiên bản Tomcat và Java runtime đúng với mục tiêu.
2. File XML hợp lệ, tên thuộc tính và phần tử đúng với tài liệu phiên bản đích.
3. Placeholder được hỗ trợ bởi property source đã cấu hình.
4. Secret được cấp cho đúng tiến trình và có quyền truy cập phù hợp.
5. Không có secret thật trong Git diff, WAR, image, script hoặc log pipeline.
6. Đường dẫn keystore, truststore, certificate và file mount tồn tại, quyền truy cập đúng.
7. Resource factory, JDBC driver và thuộc tính pool tương thích.
8. Có phương án rollback cấu hình và artifact.

Không kiểm tra secret bằng cách in giá trị ra terminal. Có thể kiểm tra biến có tồn tại, file có thể đọc hoặc thao tác kết nối có thành công hay không mà không hiển thị nội dung.

### 8.2. Kiểm tra log startup

Sau khi khởi động, xem log để phát hiện:

- Cảnh báo thuộc tính cấu hình không được nhận diện.
- Lỗi parse XML hoặc placeholder chưa được thay thế.
- Lỗi đọc keystore/truststore hoặc khởi tạo TLS.
- Lỗi tạo JNDI DataSource, JDBC driver hoặc connection pool.
- Lỗi khởi tạo Realm, listener hoặc ứng dụng.
- Cảnh báo về API hoặc cấu hình đã deprecated.

Không bật debug logging kéo dài nếu có nguy cơ in dữ liệu nhạy cảm. Khi cần tăng mức log để điều tra, giới hạn thời gian và kiểm tra nội dung trước khi chia sẻ.

### 8.3. Kiểm thử chức năng sau khi cấu hình

Kiểm thử theo các luồng thực tế:

- Ứng dụng khởi động và Context ở trạng thái sẵn sàng.
- DataSource JNDI lấy được connection và thực hiện được truy vấn tối thiểu.
- Realm hoặc cơ chế xác thực kết nối được tới nguồn identity.
- HTTPS trả đúng certificate chain, hostname và phiên bản TLS được phép.
- Session, cookie và proxy scheme hoạt động như thiết kế.
- Logging và monitoring vẫn ghi nhận đủ thông tin vận hành nhưng không lộ secret.
- Redeploy hoặc restart không để lại thread, resource hoặc pool cũ.

Kiểm tra cả trường hợp secret bị thiếu hoặc hết hạn. Hệ thống phải thất bại theo cách rõ ràng và không dùng credential mặc định yếu.

### 8.4. Kiểm tra secret có bị đưa vào artifact hay không

Trước khi phát hành, kiểm tra các nơi dễ bị bỏ sót:

- `git diff` và lịch sử commit của thay đổi cấu hình.
- File WAR, thư mục `WEB-INF/classes` và `META-INF`.
- Container image layer, build argument và image metadata.
- Log pipeline, output của shell và file sinh ra trong build.
- Backup cấu hình, support bundle và file tạm.
- Log Tomcat, log ứng dụng và log của proxy.

Có thể dùng secret scanning trong repository và CI/CD. Công cụ scanning giúp phát hiện mẫu có khả năng là secret nhưng không thay thế việc thu hồi credential nếu đã bị lộ.

## 9. Xử lý khi secret bị lộ

Nếu password, token hoặc private key xuất hiện trong Git, log, image hoặc ticket, hãy coi secret đó đã bị lộ. Xóa dòng cấu hình hiện tại không làm credential cũ mất hiệu lực.

Quy trình ứng phó:

1. **Khoanh vùng:** xác định secret, hệ thống phụ thuộc, thời gian và nơi nó xuất hiện.
2. **Thu hồi:** vô hiệu hóa credential cũ ở database, identity provider, secret manager hoặc CA theo loại secret.
3. **Tạo mới:** sinh credential mới có quyền tối thiểu và cập nhật secret store.
4. **Triển khai:** cấp credential mới cho workload, refresh pool/restart/reload theo quy trình và kiểm tra chức năng.
5. **Xác minh:** kiểm tra credential cũ không còn truy cập được và hệ thống sử dụng credential mới.
6. **Làm sạch bản sao:** xử lý repository, artifact, image, log, backup và support bundle theo quy trình ứng phó; bảo toàn bằng chứng cần thiết.
7. **Điều tra:** xem audit log để xác định ai hoặc workload nào đã truy cập secret và có dấu hiệu sử dụng trái phép không.
8. **Phòng ngừa tái diễn:** sửa pipeline, quyền truy cập, quy trình review và secret scanning.

Nếu secret nằm trong lịch sử Git, việc rewrite history có thể làm thay đổi commit hash và ảnh hưởng người đang dùng repository. Chỉ thực hiện theo quy trình incident response và phối hợp với các nhóm liên quan. Dù lịch sử đã được làm sạch, credential cũ vẫn phải được thu hồi.

## 10. Checklist nâng cấp cấu hình Tomcat an toàn

Khi chuyển từ một phiên bản Tomcat sang phiên bản khác, có thể dùng trình tự sau:

1. Ghi nhận chính xác phiên bản Tomcat, Java, connector, native library và cách triển khai.
2. Lấy distribution stock của phiên bản đích.
3. Đọc migration guide của từng phiên bản đi qua và changelog liên quan.
4. So sánh cấu hình stock cũ với cấu hình tùy chỉnh cũ để tìm delta.
5. Đối chiếu từng delta với file stock và tài liệu của phiên bản đích.
6. Loại bỏ cấu hình không còn cần thiết; thay thế thuộc tính deprecated/removed.
7. Chuyển secret sang secret manager, file mount hoặc property source đã được xác minh.
8. Giữ template cấu hình không chứa giá trị secret trong repository.
9. Kiểm thử trên staging: startup, connector, TLS, JNDI, Realm, session, logging và health check.
10. Triển khai từng instance/nhóm nhỏ, quan sát metric và log.
11. Xác minh phiên bản thực tế, cấu hình được nạp và secret không xuất hiện trong log/artifact.
12. Lưu lại cấu hình baseline, chủ sở hữu, quyết định giữ/bỏ và phương án rollback.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Ghi password trực tiếp trong `server.xml` hoặc Context descriptor | Secret có thể bị commit, backup hoặc chia sẻ ngoài ý muốn | Dùng secret manager hoặc nguồn cấp runtime và placeholder |
| Đặt secret trong `setenv.sh`/`setenv.bat` | Người đọc script hoặc hệ thống quản lý mã nguồn có thể thấy secret | Chỉ đặt JVM options không nhạy cảm; cấp secret riêng lúc runtime |
| Dùng `-Ddb.password=...` trong command line | Giá trị có thể lộ trong process inspection hoặc diagnostic output | Dùng secret injection phù hợp; chỉ dùng `-D` để bật property source không nhạy cảm |
| Cho rằng Tomcat tự đọc mọi environment variable | Placeholder không được thay thế như mong đợi | Cấu hình `EnvironmentPropertySource` theo tài liệu phiên bản hoặc dùng cơ chế phù hợp khác |
| Đưa secret vào Dockerfile `ENV`/`ARG` | Secret có thể nằm trong image metadata/layer | Cấp secret ở runtime bằng orchestrator/secret store |
| Dùng environment variable mà không đánh giá rủi ro | Process khác hoặc system dump có thể đọc giá trị | Ưu tiên file mount/secret manager khi nền tảng hỗ trợ và giới hạn quyền |
| Dùng `CredentialHandler` để mã hóa password JDBC | Giá trị hash không thể dùng để đăng nhập database | Phân biệt Realm password hash với secret kết nối dịch vụ |
| Copy toàn bộ `conf` từ Tomcat cũ | Có thể mang theo thuộc tính lỗi thời và ghi đè mặc định mới | Bắt đầu từ stock config mới và chuyển delta có chọn lọc |
| Giữ thuộc tính deprecated vì “vẫn chạy” | Nâng cấp sau có thể thất bại hoặc giữ hành vi không an toàn | Tìm phương án thay thế và loại bỏ theo migration guide |
| Dùng chung credential giữa nhiều ứng dụng/môi trường | Tăng phạm vi ảnh hưởng khi một secret bị lộ | Tách credential theo ứng dụng, môi trường và vai trò |
| Chỉ xóa secret khỏi Git mà không thu hồi | Credential cũ vẫn có thể được sử dụng | Thu hồi/rotate trước, sau đó xử lý các bản sao và lịch sử |
| Log nguyên nhân lỗi kèm connection string | Log có thể chứa password/token | Mask dữ liệu nhạy cảm và chỉ log mã lỗi/định danh cấu hình |

## 12. Những điểm cần nhớ

- Bí mật gồm password, token, private key, mật khẩu keystore và credential kết nối dịch vụ; không đặt chúng trong source, WAR, image hoặc log.
- Dùng secret manager hoặc cơ chế cấp phát runtime có quyền tối thiểu, audit, rotation và revocation.
- Tomcat hỗ trợ `${propertyName}` trong cấu hình XML; system properties có thể được dùng mặc định, còn environment variables cần property source phù hợp như `EnvironmentPropertySource`.
- `-D` có thể hữu ích để cấu hình Tomcat, nhưng không nên truyền secret thật qua command-line argument nếu có lựa chọn an toàn hơn.
- Environment variables tiện dụng nhưng có thể bị process khác, log hoặc system dump quan sát; cân nhắc file mount hoặc truy cập secret manager trực tiếp.
- `CredentialHandler` phục vụ password của Realm; không thay thế secret manager và không mã hóa password JDBC.
- DataSource JNDI giúp tách mã ứng dụng khỏi chi tiết kết nối; credential vẫn phải được cấp và bảo vệ ở runtime.
- Khi nâng cấp, bắt đầu từ cấu hình stock của phiên bản đích, đọc migration guide, so sánh delta cũ và chuyển từng thay đổi còn cần thiết.
- Không copy nguyên `conf` từ phiên bản cũ; kiểm tra `server.xml`, `context.xml`, `web.xml`, Realm, logging, JNDI và script khởi động.
- Khi secret bị lộ, thu hồi và xoay vòng credential; xóa khỏi file hiện tại không làm credential cũ mất hiệu lực.

## Tài liệu tham chiếu

- [Apache Tomcat 11 — Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/index.html)
- [Apache Tomcat 11 — System Properties](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat — Upgrading Apache Tomcat](https://tomcat.apache.org/upgrading.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
