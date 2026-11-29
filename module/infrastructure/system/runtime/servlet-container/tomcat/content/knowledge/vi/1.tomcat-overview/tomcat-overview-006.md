# Tomcat độc lập và Tomcat nhúng

Apache Tomcat có thể được vận hành như một máy chủ Servlet riêng hoặc được đóng gói cùng ứng dụng Java. Hai cách dùng này dựa trên cùng nền tảng Tomcat, nhưng tạo ra khác biệt rõ rệt về cách khởi động, triển khai, cấu hình, nâng cấp và mở rộng hệ thống.

Tomcat độc lập thường nhận ứng dụng đã đóng gói thành WAR từ một máy chủ Tomcat được cài đặt và quản lý riêng. Tomcat nhúng đưa các thư viện Tomcat vào dependency của ứng dụng; ứng dụng khởi động máy chủ trong chính tiến trình JVM của nó. Spring Boot sử dụng Tomcat nhúng làm lựa chọn mặc định khi tạo ứng dụng web theo cấu hình thông thường.

## 1. Tomcat độc lập là gì?

Tomcat độc lập (standalone Tomcat) là bản phân phối Apache Tomcat được cài đặt và chạy như một máy chủ riêng. Quản trị viên hoặc hệ thống triển khai khởi động Tomcat bằng script, service của hệ điều hành hoặc cơ chế quản lý tiến trình. Tomcat tạo JVM, mở các connector để nhận kết nối và quản lý vòng đời của những ứng dụng web được triển khai lên nó.

Một bản cài đặt Tomcat thường có hai khái niệm thư mục quan trọng:

- `CATALINA_HOME` chứa bộ cài Tomcat: chương trình khởi động, thư viện lõi và các file mặc định.
- `CATALINA_BASE` chứa cấu hình và dữ liệu của một instance: `conf`, `logs`, `webapps`, `work`, `temp` và các thư mục liên quan.

`CATALINA_HOME` và `CATALINA_BASE` có thể trỏ đến cùng một thư mục trong cấu hình đơn giản. Khi cần chạy nhiều instance từ cùng một bộ cài, mỗi instance có thể dùng một `CATALINA_BASE` riêng, với cổng, cấu hình, log và thư mục triển khai độc lập. Mỗi instance như vậy thường là một tiến trình JVM riêng.

Ứng dụng được triển khai dưới dạng WAR hoặc thư mục đã giải nén. Ví dụ, khi đặt `orders.war` vào `webapps`, Tomcat có thể triển khai ứng dụng với context path `/orders` theo quy tắc đặt tên mặc định. Quản trị viên cũng có thể cấu hình context path và vị trí ứng dụng bằng cơ chế triển khai của Tomcat.

```text
CATALINA_BASE/
├── conf/       # server.xml, context.xml và cấu hình instance
├── logs/       # log của Tomcat và access log nếu được bật
├── webapps/    # các ứng dụng WAR hoặc thư mục ứng dụng
├── work/       # dữ liệu làm việc được sinh trong quá trình chạy
└── temp/       # file tạm
```

Tomcat độc lập phù hợp với môi trường có đội vận hành quản lý tập trung máy chủ ứng dụng, có nhiều ứng dụng WAR cần dùng chung một nền tảng Tomcat, hoặc có quy trình triển khai và cấu hình server đã được chuẩn hóa.

## 2. Tomcat nhúng là gì?

Tomcat nhúng (embedded Tomcat) là Tomcat được sử dụng như một thư viện trong ứng dụng Java. Dependency của ứng dụng chứa các thành phần Tomcat cần thiết; mã khởi động ứng dụng tạo và khởi chạy web server. Web server và mã ứng dụng thường chạy trong cùng một JVM, cùng vòng đời tiến trình.

Với Spring Boot, dependency `spring-boot-starter-web` thường đưa Tomcat nhúng vào ứng dụng. Khi gọi `SpringApplication.run(...)`, Spring Boot tạo application context, cấu hình embedded web server và khởi động connector. Người triển khai có thể chạy ứng dụng bằng `java -jar` mà không cần cài một Tomcat bên ngoài.

Ví dụ ứng dụng Spring Boot sử dụng Tomcat nhúng:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Dependency web thông thường trong Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

Khi đóng gói thành executable JAR, ứng dụng và các thư viện runtime, bao gồm Tomcat nhúng, được phân phối cùng nhau. Khi khởi động JAR, ứng dụng khởi động luôn cả Tomcat.

“Nhúng” mô tả cách ứng dụng sử dụng và quản lý Tomcat; nó không có nghĩa Tomcat biến mất hoặc không còn là một web server. Các thành phần như connector, engine, host, context, servlet và filter vẫn tham gia xử lý request. Tomcat nhúng cũng không bắt buộc phải chạy trong Docker hay Kubernetes; đó chỉ là cách triển khai thường gặp.

## 3. Hai mô hình trong kiến trúc triển khai

Ở mô hình độc lập, hệ điều hành hoặc service manager quản lý tiến trình Tomcat. Tomcat nhận request, chọn ứng dụng theo host và context rồi chuyển request đến thành phần web tương ứng.

```mermaid
flowchart TB
    OS[Hệ điều hành / Service Manager] --> JVM[JVM của Tomcat]
    JVM --> BOOT[Tomcat Bootstrap và Catalina]
    BOOT --> SERVER[Server / Service]
    SERVER --> CONNECTOR[Coyote Connector]
    CONNECTOR --> ENGINE[Engine / Host / Context]
    ENGINE --> WAR[Ứng dụng WAR]
    WAR --> SERVLET[Servlet, Filter và mã ứng dụng]
```

Ở mô hình nhúng, tiến trình ứng dụng là điểm khởi đầu. Framework hoặc mã khởi động tạo Tomcat, sau đó Tomcat tiếp nhận request và gọi các thành phần web của ứng dụng.

```mermaid
flowchart TB
    OS[Hệ điều hành / Runtime container] --> JVM[JVM của ứng dụng]
    JVM --> MAIN[Application main()]
    MAIN --> FRAMEWORK[Spring Boot hoặc mã bootstrap]
    FRAMEWORK --> EMBEDDED[Embedded Tomcat]
    EMBEDDED --> CONNECTOR[Coyote Connector]
    CONNECTOR --> CONTEXT[Engine / Host / Context]
    CONTEXT --> APP[Servlet và mã ứng dụng]
```

Điểm khác biệt cốt lõi nằm ở chủ thể sở hữu vòng đời server. Với Tomcat độc lập, đội vận hành quản lý tiến trình Tomcat và triển khai các ứng dụng vào đó. Với Tomcat nhúng, tiến trình ứng dụng quản lý cả web server; khởi động hoặc dừng ứng dụng cũng làm Tomcat khởi động hoặc dừng theo.

## 4. So sánh hai cách triển khai

| Tiêu chí | Tomcat độc lập | Tomcat nhúng |
|---|---|---|
| Tiến trình | Tomcat thường chạy trong JVM riêng, được quản lý như service | Tomcat chạy trong JVM của ứng dụng |
| Đơn vị triển khai phổ biến | WAR được triển khai lên instance Tomcat | Executable JAR chứa ứng dụng và thư viện Tomcat |
| Khởi động | Khởi động Tomcat, sau đó Tomcat triển khai hoặc nạp ứng dụng | Khởi động ứng dụng, ứng dụng tạo và khởi động Tomcat |
| Cấu hình server | Chủ yếu qua `CATALINA_BASE/conf`, `server.xml` và cấu hình context | Chủ yếu qua cấu hình ứng dụng, biến môi trường và API tùy biến server |
| Quản lý phiên bản Tomcat | Nâng cấp bộ cài hoặc instance Tomcat | Nâng cấp dependency Tomcat do ứng dụng hoặc framework quản lý |
| Nhiều ứng dụng | Một instance có thể phục vụ nhiều web application | Thông thường mỗi tiến trình phục vụ một ứng dụng; có thể cấu hình nhiều context nếu có nhu cầu đặc biệt |
| Mở rộng | Có thể thêm instance Tomcat và phân phối request qua load balancer | Thường nhân bản tiến trình, container hoặc pod của ứng dụng |
| Cấu hình dùng chung | Có thể chia sẻ một số cấu hình và thư viện ở cấp server | Mỗi ứng dụng thường mang cấu hình và dependency runtime riêng |
| Vận hành | Tập trung vào vòng đời server và các ứng dụng được triển khai | Tập trung vào vòng đời, cấu hình và sức khỏe của từng ứng dụng |

Không nên kết luận Tomcat nhúng luôn nhanh hơn hoặc Tomcat độc lập luôn ổn định hơn. Cả hai sử dụng cùng nền tảng xử lý request của Tomcat. Hiệu năng thực tế phụ thuộc vào phiên bản, cấu hình connector, thread pool, heap, garbage collector, ứng dụng, database và hạ tầng mạng.

## 5. Đóng gói và triển khai WAR

### Triển khai lên Tomcat độc lập

Quy trình phổ biến gồm các bước:

1. Build ứng dụng thành file WAR.
2. Cấu hình context path, biến môi trường, datasource và các tài nguyên cần thiết.
3. Đưa WAR vào `webapps` hoặc vị trí triển khai đã cấu hình.
4. Để Tomcat triển khai ứng dụng, sau đó kiểm tra log, endpoint health và access log.
5. Khi phát hành phiên bản mới, thực hiện quy trình thay thế WAR hoặc triển khai có kiểm soát, rồi xác minh ứng dụng đã khởi động đúng.

Ví dụ, `orders.war` được triển khai vào một instance Tomcat có thể phục vụ tại `https://example.com/orders`, tùy cấu hình reverse proxy, connector và context path.

Với Spring Boot, nếu cần triển khai WAR lên Tomcat bên ngoài, dự án phải được cấu hình để tạo WAR và đánh dấu Tomcat runtime là dependency được cung cấp bởi container. Lớp khởi động cần hỗ trợ cơ chế khởi tạo từ Servlet container:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Ví dụ dependency với Gradle và Spring Boot plugin:

```groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '<spring-boot-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
}
```

Phiên bản Spring Boot và Tomcat bên ngoài phải tương thích với Jakarta Servlet API mà ứng dụng sử dụng. Cách cấu hình build cụ thể cần theo tài liệu của phiên bản Spring Boot trong dự án.

### Chạy ứng dụng với Tomcat nhúng

Với ứng dụng Spring Boot dùng Tomcat nhúng, quy trình phổ biến là build executable JAR rồi khởi động:

```bash
./gradlew clean bootJar
java -jar build/libs/orders.jar
```

Ứng dụng có thể cấu hình cổng và một số thuộc tính Tomcat trong `application.yml`:

```yaml
server:
  port: 8080
  shutdown: graceful
  tomcat:
    threads:
      max: 200
```

Ví dụ trên minh họa cách cấu hình của Spring Boot; tên và phạm vi thuộc tính cần được đối chiếu với phiên bản framework đang sử dụng. Khi đóng gói ứng dụng trong container, cổng lắng nghe của ứng dụng phải khớp với cấu hình expose hoặc target port của container platform.

Một executable WAR của Spring Boot cũng có thể được thiết kế để chạy bằng `java -jar` và triển khai lên Servlet container bên ngoài. Cần cấu hình đúng dependency và packaging theo hướng dẫn Spring Boot; không nên mặc định mọi file WAR đều chạy được theo cả hai cách.

## 6. Cấu hình server và cấu hình ứng dụng

### Với Tomcat độc lập

Các cấu hình cấp server thường nằm trong `CATALINA_BASE/conf`:

- `server.xml` định nghĩa server, service, connector, engine, host và một số thành phần hạ tầng.
- `context.xml` cung cấp cấu hình context mặc định hoặc cấu hình context theo phạm vi được chọn.
- `web.xml` chứa cấu hình triển khai mặc định của web application.
- `logging.properties` và các cấu hình logging liên quan điều khiển log của Tomcat.
- Tài nguyên JNDI như datasource có thể được khai báo ở phạm vi server hoặc context tùy cách quản lý.

Ví dụ một HTTP connector cơ bản trong `server.xml`:

```xml
<Connector port="8080"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           redirectPort="8443" />
```

Không nên chỉnh sửa `server.xml` theo kiểu sao chép một cấu hình từ môi trường khác mà không hiểu tác động của connector, port, TLS, proxy và thread pool. Một lỗi cấu hình cấp server có thể ảnh hưởng đến tất cả ứng dụng đang chạy trên instance đó.

### Với Tomcat nhúng

Các cấu hình thường nằm cùng cấu hình ứng dụng, ví dụ `application.yml`, `application.properties`, biến môi trường hoặc cấu hình Java. Với Spring Boot, có thể dùng thuộc tính `server.*` hoặc `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` để tùy biến embedded Tomcat.

Ví dụ bật TLS ở cấp ứng dụng:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: ${TLS_KEYSTORE}
    key-store-password: ${TLS_KEYSTORE_PASSWORD}
```

Đường dẫn keystore và mật khẩu nên được cấp từ cấu hình bảo mật của môi trường triển khai. Không commit private key hoặc mật khẩu thật vào source control. Trong môi trường có reverse proxy hoặc ingress, cần quyết định rõ TLS kết thúc ở proxy hay ở Tomcat và cấu hình forwarded headers một cách tin cậy.

## 7. Nhiều ứng dụng, classloader và mức độ cô lập

Một instance Tomcat độc lập có thể phục vụ nhiều web application. Mỗi ứng dụng có context riêng và classloader riêng theo cơ chế của Tomcat. Các thư viện đặt trong `WEB-INF/lib` thuộc phạm vi ứng dụng; thư viện được đặt ở cấp server có thể được chia sẻ theo cấu hình classloader.

Việc chạy nhiều ứng dụng trong cùng một instance giúp tập trung vận hành và có thể giảm số tiến trình cần quản lý. Tuy nhiên, các ứng dụng vẫn chia sẻ JVM, heap, garbage collector, CPU, thread và tài nguyên hệ điều hành. Một ứng dụng tiêu thụ quá nhiều bộ nhớ hoặc tạo quá nhiều thread có thể ảnh hưởng đến ứng dụng khác. Lỗi rò rỉ thread, timer, JDBC driver hoặc tài nguyên khi undeploy cũng có thể làm instance suy giảm sau nhiều lần triển khai.

Tomcat nhúng thường được triển khai theo mô hình một ứng dụng trên một tiến trình. Mỗi ứng dụng có thể mang phiên bản Tomcat, cấu hình và lịch phát hành riêng. Cách làm này thuận tiện khi cần mở rộng hoặc triển khai từng dịch vụ độc lập. Đổi lại, mỗi tiến trình có overhead bộ nhớ và tài nguyên riêng, đồng thời đội vận hành cần quản lý nhiều instance hơn.

Tomcat nhúng không bị giới hạn kỹ thuật ở đúng một ứng dụng; có thể cấu hình nhiều context trong một embedded server. Tuy nhiên, cách triển khai phổ biến của Spring Boot là một ứng dụng web trong một tiến trình, vì cách này làm rõ ranh giới sở hữu, phát hành và mở rộng.

Không mô hình nào tạo ra ranh giới bảo mật mạnh chỉ nhờ classloader. Nếu các ứng dụng không tin cậy lẫn nhau, cần dùng ranh giới tiến trình, tài khoản hệ điều hành, container hoặc máy ảo cùng các chính sách quyền phù hợp.

## 8. Vòng đời, mở rộng và quản lý session

Với Tomcat độc lập, service manager có thể khởi động hoặc dừng instance Tomcat. Tomcat quản lý quá trình nạp, khởi tạo, phục vụ và dừng từng web application. Khi cần nâng cấp Tomcat hoặc thay đổi cấu hình cấp server, thường phải lập kế hoạch restart instance; mọi ứng dụng trên instance đó đều chịu ảnh hưởng.

Với Tomcat nhúng, vòng đời server gắn với application context và tiến trình ứng dụng. Khi ứng dụng khởi động thành công, connector bắt đầu nhận request. Khi ứng dụng dừng, embedded server cũng dừng. Cần cấu hình graceful shutdown và readiness để load balancer ngừng gửi request mới trước khi tiến trình kết thúc, đồng thời cho request đang xử lý đủ thời gian hoàn tất.

Khi mở rộng nhiều instance, cả hai mô hình đều cần tính đến HTTP session. Session lưu trong bộ nhớ của một JVM không tự động được chia sẻ với instance khác. Có thể sử dụng sticky session ở load balancer hoặc lưu trạng thái session ở hệ thống dùng chung như Redis hay một giải pháp session store phù hợp. Nếu ứng dụng dựa vào session cục bộ, việc restart hoặc chuyển request sang instance khác có thể làm người dùng mất trạng thái đăng nhập hoặc giỏ hàng.

Trong môi trường container orchestration, Tomcat nhúng thường đi cùng mô hình mỗi replica là một tiến trình ứng dụng. Tomcat độc lập cũng có thể chạy trong container và được nhân bản thành nhiều replica. Ranh giới container không phụ thuộc vào việc Tomcat là độc lập hay nhúng.

## 9. Logging, giám sát và xử lý sự cố

Với Tomcat độc lập, cần phân biệt log của server và log của ứng dụng. Tùy hệ điều hành và cách khởi động, output của tiến trình có thể được chuyển vào `catalina.out`, system journal hoặc hệ thống thu thập log. Tomcat cũng có thể tạo access log để ghi nhận request. Cần theo dõi cả log triển khai ứng dụng lẫn log connector và JVM.

Với Tomcat nhúng, log thường đi qua logging framework của ứng dụng và được ghi ra stdout/stderr hoặc hệ thống log tập trung của nền tảng triển khai. Có thể bật access log của Tomcat nhúng khi cần điều tra request. Cần thống nhất request ID hoặc trace ID để liên kết log giữa reverse proxy, ứng dụng và dịch vụ phụ thuộc.

Các chỉ số cần quan sát ở cả hai mô hình gồm heap và garbage collection, số thread đang hoạt động, connector và connection pool, số request, độ trễ, tỷ lệ lỗi, CPU, số file descriptor và trạng thái health. Khi ứng dụng chậm, không nên chỉ tăng `maxThreads`; cần xác định request đang chờ ở connector, thread pool, database, HTTP client hay một đoạn xử lý đồng bộ nào khác.

Một số hướng kiểm tra ban đầu:

| Triệu chứng | Tomcat độc lập | Tomcat nhúng |
|---|---|---|
| Không mở được cổng | Kiểm tra connector trong `server.xml`, port đang bị chiếm và quyền bind | Kiểm tra `server.port`, cấu hình customizer và port đang bị chiếm |
| Ứng dụng không triển khai | Kiểm tra tên và vị trí WAR, context, log deploy và tính tương thích Servlet | Kiểm tra lỗi khởi động application context, dependency và log embedded server |
| Lỗi `ClassNotFoundException` hoặc `NoClassDefFoundError` | Kiểm tra `WEB-INF/lib`, thư viện cấp server và xung đột classloader | Kiểm tra dependency tree, thư viện bị thiếu hoặc phiên bản bị xung đột |
| Lỗi liên quan `javax.servlet` và `jakarta.servlet` | Kiểm tra phiên bản Tomcat và API mà WAR được biên dịch | Kiểm tra phiên bản Spring Boot, Tomcat nhúng và API của ứng dụng |
| Request timeout hoặc chậm | Theo dõi connector, thread pool, JVM và tài nguyên dùng chung của các ứng dụng | Theo dõi thread pool, JVM và tài nguyên của tiến trình ứng dụng |
| Mất session khi scale | Kiểm tra sticky session, replication hoặc session store dùng chung | Kiểm tra cùng các cơ chế session ở cấp ứng dụng và nền tảng |

Khi xử lý sự cố, hãy đối chiếu thời điểm lỗi với log khởi động, thay đổi cấu hình, lần triển khai gần nhất và chỉ số tài nguyên. Một thông báo “Tomcat started” chỉ xác nhận server đã khởi động; không chứng minh mọi endpoint, datasource hoặc luồng nghiệp vụ đều hoạt động đúng.

## 10. Nâng cấp và bảo mật

Tomcat độc lập được vá bằng cách cập nhật bộ cài hoặc instance Tomcat, kiểm tra cấu hình và thư viện tùy biến, sau đó triển khai hoặc khởi động lại theo quy trình kiểm soát thay đổi. Khi dùng chung một instance cho nhiều ứng dụng, cần kiểm tra tương thích của tất cả ứng dụng trước khi nâng cấp server.

Tomcat nhúng được nâng cấp thông qua dependency do ứng dụng hoặc framework quản lý. Với Spring Boot, nên dùng phiên bản Spring Boot được hỗ trợ và để dependency management chọn phiên bản Tomcat tương thích; chỉ override Tomcat riêng khi có lý do và đã kiểm thử. Sau khi nâng cấp cần build lại, kiểm tra dependency tree, chạy kiểm thử tích hợp và phát hành artifact mới.

Ở cả hai mô hình, cần giới hạn connector được mở ra mạng, cấu hình TLS phù hợp, cập nhật bản vá bảo mật, bảo vệ thông tin xác thực, tắt hoặc hạn chế endpoint quản trị không cần thiết và đặt ứng dụng dưới tài khoản có quyền tối thiểu. Nếu TLS kết thúc ở reverse proxy, chỉ tin forwarded headers từ proxy được kiểm soát; không nhận các header này một cách mù quáng từ client bên ngoài.

Đặc biệt chú ý sự thay đổi namespace Servlet: Tomcat 9 thuộc thế hệ Java EE với API `javax.servlet`; Tomcat 10 trở đi sử dụng Jakarta Servlet với namespace `jakarta.servlet`. Ứng dụng biên dịch cho namespace cũ thường cần được chuyển đổi hoặc giữ trên container tương thích trước khi chạy trên thế hệ Tomcat mới. Không đưa một bản Servlet API không tương thích vào `WEB-INF/lib` để cố ghi đè API do container cung cấp.

## 11. JNDI và kết nối datasource

Tomcat độc lập thường được tích hợp với tài nguyên do container quản lý, chẳng hạn datasource JNDI. Quản trị viên có thể khai báo tài nguyên ở cấp global hoặc context, cấp thông tin kết nối từ môi trường triển khai và để ứng dụng tra cứu theo tên JNDI. Cách này giúp tách cấu hình kết nối khỏi artifact WAR, nhưng cần quản lý quyền truy cập, pool, timeout và vòng đời tài nguyên ở đúng phạm vi.

Với Tomcat nhúng, ứng dụng Spring Boot thường cấu hình datasource trực tiếp qua `spring.datasource.*` hoặc tạo bean datasource từ secret và biến môi trường. Embedded Tomcat vẫn có thể được tùy biến để sử dụng JNDI, nhưng cần cấu hình rõ ràng; không nên giả định mọi tài nguyên JNDI của một Tomcat độc lập sẽ tự xuất hiện trong embedded server.

## 12. Khi nào nên chọn mô hình nào?

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Có nền tảng Tomcat tập trung và quy trình vận hành WAR ổn định | Tomcat độc lập | Tận dụng cấu hình, giám sát và quy trình vận hành hiện có |
| Một instance cần phục vụ nhiều ứng dụng web | Tomcat độc lập | Quản lý nhiều context trong cùng một server thuận tiện |
| Ứng dụng Spring Boot cần đóng gói và chạy độc lập | Tomcat nhúng | Artifact mang theo web server và tự quản lý vòng đời |
| Mỗi dịch vụ cần phát hành và mở rộng độc lập | Tomcat nhúng | Mỗi tiến trình hoặc replica có thể được triển khai riêng |
| Ứng dụng phụ thuộc nhiều vào JNDI hoặc cấu hình cấp container đã có | Tomcat độc lập thường thuận tiện hơn | Có thể tận dụng tài nguyên và cấu hình do container quản lý |
| Muốn container hóa ứng dụng theo mô hình một dịch vụ một tiến trình | Tomcat nhúng thường thuận tiện | Server được khởi động cùng ứng dụng trong cùng image hoặc artifact |

Trước khi chọn, hãy trả lời các câu hỏi sau:

1. Ai chịu trách nhiệm khởi động, dừng, vá lỗi và cấu hình Tomcat: đội nền tảng hay đội sở hữu ứng dụng?
2. Ứng dụng được phát hành dưới dạng WAR lên một server dùng chung hay artifact tự chạy?
3. Có cần nhiều ứng dụng dùng chung JVM, datasource hoặc tài nguyên JNDI không?
4. Khi nâng cấp Tomcat, có thể phát hành lại từng ứng dụng hay phải phối hợp restart một instance dùng chung?
5. Hệ thống cần cô lập tài nguyên và mở rộng theo từng ứng dụng đến mức nào?
6. Phiên bản Java, Tomcat và Jakarta Servlet API có tương thích với ứng dụng hiện tại không?

Nếu tổ chức đã có nền tảng Tomcat được quản lý tốt, dùng Tomcat độc lập có thể giảm công việc thay đổi kiến trúc. Nếu ứng dụng được thiết kế như dịch vụ tự vận hành, cần phát hành và scale độc lập, Tomcat nhúng thường đơn giản hóa đóng gói và triển khai.

## 13. Những nhầm lẫn thường gặp

- **Tomcat nhúng không phải là một web server khác.** Nó vẫn là Tomcat; khác biệt nằm ở cách đưa dependency vào ứng dụng và khởi động server.
- **Tomcat độc lập không đồng nghĩa chỉ chạy được một ứng dụng.** Một instance có thể phục vụ nhiều web application; nhiều instance cũng có thể dùng chung `CATALINA_HOME` với `CATALINA_BASE` riêng.
- **Tomcat nhúng không tự động tạo cô lập bảo mật.** Nhiều ứng dụng cùng JVM vẫn chia sẻ tài nguyên và chịu ảnh hưởng lẫn nhau.
- **Đóng gói Tomcat nhúng không loại bỏ nhu cầu vận hành.** Vẫn phải cấu hình cổng, TLS, log, giám sát, health check, graceful shutdown và bản vá.
- **Hai mô hình không tự chia sẻ HTTP session.** Session trong bộ nhớ của một JVM không tự đồng bộ sang instance khác.
- **Không thể tùy ý đổi phiên bản Tomcat mà bỏ qua Servlet API.** Đặc biệt cần kiểm tra thay đổi từ `javax.servlet` sang `jakarta.servlet`.

## 14. Kết luận

Tomcat độc lập phù hợp khi server là một nền tảng được vận hành tập trung và ứng dụng được triển khai vào đó, thường dưới dạng WAR. Tomcat nhúng phù hợp khi ứng dụng mang theo web server và tự quản lý vòng đời của nó, thường dưới dạng executable JAR hoặc executable WAR. Việc lựa chọn nên dựa trên ranh giới sở hữu vận hành, cách phát hành, nhu cầu cô lập, khả năng mở rộng và tương thích phiên bản. Cả hai mô hình đều cần cấu hình và giám sát Tomcat như một thành phần production thực sự.
