# Context path, cổng, địa chỉ bind và trang lỗi

Khi dùng **Spring Boot với Embedded Apache Tomcat**, ứng dụng có thể chạy bằng lệnh `java -jar` mà không cần triển khai WAR thủ công vào thư mục `webapps`. Sự tiện lợi này không làm biến mất các khái niệm của Tomcat: **Connector** vẫn mở socket để lắng nghe HTTP, **Context** vẫn có context path, Spring MVC `DispatcherServlet` vẫn ánh xạ request tới Controller, và lỗi vẫn đi qua nhiều lớp xử lý của servlet container, Spring MVC hoặc reverse proxy.

Bốn cấu hình dễ nhầm nhất khi vận hành là:

- **`server.port`:** Tomcat lắng nghe trên cổng TCP nào?
- **`server.address`:** Tomcat bind lên địa chỉ/interface nào?
- **`server.servlet.context-path`:** ứng dụng có URL prefix nào trong servlet container?
- **Trang lỗi/`/error`:** khi không tìm thấy URL, code ném exception hay Connector từ chối request, thành phần nào tạo HTTP status và response body?

Đây không chỉ là các tham số làm đẹp URL. Cấu hình sai có thể gây `Connection refused`, 404 hàng loạt sau reverse proxy, lộ cổng ứng dụng ra Internet, redirect HTTP thay vì HTTPS, lộ stack trace qua response lỗi hoặc để health endpoint không thể truy cập từ orchestrator.

**Phạm vi phiên bản:** phần thực hành chính sử dụng **Spring Boot 4.2.x**, Spring MVC, **Embedded Tomcat 11.x / Servlet 6.1** và Java 17+. Phần so sánh trình bày Spring Boot **3.5.x** với Tomcat 10.1/Servlet 6.0. Đặc biệt, Boot 4 dùng các thuộc tính **`spring.web.error.*`**, còn Boot 3 dùng **`server.error.*`**; không được sao chép cấu hình lỗi giữa hai nhánh mà không kiểm tra metadata/properties của phiên bản đang chạy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả đường đi **client → proxy → Tomcat Connector → Servlet Context → Spring MVC Controller**.
- Phân biệt port, bind address, context path, DispatcherServlet path và URL public sau reverse proxy.
- Cấu hình `server.port`, `server.address` và `server.servlet.context-path` bằng YAML, properties, command line và environment variables.
- Đọc đúng ý nghĩa của `server.port=0`, `server.port=-1` và trường hợp không khai báo port.
- Giải thích sự khác nhau giữa bind `127.0.0.1`, `0.0.0.0`, IP cụ thể và network namespace của Docker/Kubernetes.
- Tính đúng URL Actuator trên cùng cổng và trên management port riêng.
- Phân biệt **404 từ MVC**, **400 từ Tomcat parser**, **502/504 từ proxy**, **401/403 từ security** và **500 do exception**.
- Tùy biến HTML error page theo status và JSON error response với `@RestControllerAdvice`/`ProblemDetail`.
- Dùng đúng `spring.web.error.*` trên Boot 4 và `server.error.*` trên Boot 3.
- Hiểu `ErrorPageRegistrar` và giới hạn của error dispatch sau khi response đã commit.
- Cấu hình trust chain của `X-Forwarded-*` khi TLS kết thúc tại proxy.
- Chẩn đoán bind failure, sai URL prefix, sai HTTP scheme, lộ endpoint quản trị và lỗi trang lỗi.
- Thực hiện smoke test, kiểm thử negative cases và lập checklist deploy an toàn.

## 1. Bốn tầng quyết định một URL có hoạt động hay không

Ví dụ người dùng truy cập:

~~~text
https://shop.example.test/catalog/items/42
   |        |             |       |
   |        |             |       +-- @GetMapping("/items/{id}")
   |        |             +---------- Context path /catalog
   |        +------------------------ Public hostname (DNS/proxy)
   +-------------------------------- HTTPS do reverse proxy hoặc Tomcat phục vụ
~~~

Một topology production có thể là:

~~~text
Browser
  |
  | HTTPS :443, Host: shop.example.test
  v
Reverse proxy / Load balancer
  |
  | HTTP :8080 qua private network
  | Forwarded / X-Forwarded-* đã được proxy chuẩn hóa
  v
Embedded Tomcat Connector 10.20.0.11:8080
  |
  +-- Catalina Context path "/catalog"
        |
        +-- Spring MVC DispatcherServlet
              |
              +-- @GetMapping("/items/{id}")
                    |
                    +-- JSON response hoặc exception/error handling
~~~

Để request thành công, **tất cả** các lớp phải thống nhất: địa chỉ và cổng kết nối thật, proxy routing/rewrite, context path, servlet mapping và Spring MVC route. Đổi `server.port` không đổi context path; đổi `context-path` không tự đổi public port hoặc cấu hình Nginx; sửa `@GetMapping` cũng không mở thêm một Connector.

### 1.1. Bảng các khái niệm dễ nhầm

| Khái niệm | Ví dụ | Ai cấu hình? |
|---|---|---|
| Public scheme/host/port | `https://shop.example.test:443` | DNS, reverse proxy/LB và TLS policy |
| Backend bind address | `127.0.0.1` hoặc `0.0.0.0` | `server.address`/Tomcat Connector |
| Backend listening port | `8080` | `server.port`/Connector |
| Servlet context path | `/catalog` | `server.servlet.context-path` hoặc external container |
| DispatcherServlet mapping | `/` hoặc `/api` | Spring MVC/`spring.mvc.servlet.path` |
| Controller mapping | `/items/{id}` | `@GetMapping`/`@RequestMapping` |
| Default error handler path | `/error` | Boot error handling; thuộc tính theo version |
| Actuator base path | `/actuator` | `management.endpoints.web.base-path` |

## 2. Version matrix: Boot 4 và Boot 3 không dùng một bảng thuộc tính lỗi

| Khía cạnh | Spring Boot 3.5.x | Spring Boot 4.x |
|---|---|---|
| Runtime servlet điển hình | Tomcat 10.1, Servlet 6.0 | Tomcat 11.0, Servlet 6.1 |
| Java tối thiểu | Java 17 | Java 17 |
| Web MVC starter phổ biến | `spring-boot-starter-web` | `spring-boot-starter-webmvc` (**web** cũ deprecated) |
| Context path | `server.servlet.context-path` | Giữ nguyên |
| Port/bind | `server.port`, `server.address` | Giữ nguyên |
| Default error path | `server.error.path` | `spring.web.error.path` |
| Include error message | `server.error.include-message` | `spring.web.error.include-message` |
| Include stack trace | `server.error.include-stacktrace` | `spring.web.error.include-stacktrace` |
| Whitelabel page | `server.error.whitelabel.enabled` | `spring.web.error.whitelabel.enabled` |
| ErrorPageRegistrar Java package | `org.springframework.boot.web.server` | `org.springframework.boot.web.error` |

Điểm khác biệt **không chỉ là đổi namespace `javax.servlet` sang `jakarta.servlet`** (chuyển đổi này đã diễn ra trước Boot 3). Spring Boot 4 modular hóa nhiều module, đổi tên starter và chuyển một số packages/properties. Nếu tài liệu hoặc blog dùng `server.error.*`, hãy kiểm tra nó viết cho Boot 3 hay 4 trước khi áp dụng; property không được bind vào nơi mong đợi có thể khiến bạn nghĩ đã tắt hiển thị stack trace nhưng thực tế vẫn dùng default.

Trong các ví dụ sau, **không trộn Boot 3.5 và Boot 4 trong cùng một project**. Nếu hệ thống đang chạy Boot 3.5, giữ dependency/properties đúng nhánh và dùng bảng chuyển đổi này như hướng dẫn migration, không nâng Tomcat độc lập lên 11 khi framework chưa hỗ trợ.

## 3. Project Maven mẫu: Spring Boot + Embedded Tomcat

Trong **project thực hành riêng**, tạo cấu trúc:

~~~text
spring-boot-url-lab/
  pom.xml
  src/main/java/com/example/catalog/CatalogApplication.java
  src/main/resources/application.yml
  src/main/resources/public/error/404.html
~~~

`pom.xml` cho Spring Boot 4.2.0 (một bản cụ thể để học, không thay thế chính sách patch):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>spring-boot-url-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`spring-boot-starter-webmvc` kéo theo Spring MVC và Embedded Tomcat theo dependency management của Boot. **Không** đồng thời ép version riêng của `tomcat-embed-core` nếu chưa có lý do và compatibility test; điều đó có thể tạo mismatch Servlet API/Catalina internals. Nếu dự án đã có Spring Boot BOM, hãy để BOM điều khiển versions và cập nhật bản vá theo support matrix của tổ chức.

### 3.1. Một Controller để kiểm chứng URL và lỗi

`CatalogApplication.java`:

~~~java
package com.example.catalog;

import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @RestController
    static class CatalogController {
        // Mapping KHÔNG tự kèm /catalog: Context đã xử lý prefix đó.
        @GetMapping("/hello")
        public Map<String, String> hello() {
            return Map.of("message", "Hello from Spring Boot Tomcat");
        }

        @GetMapping("/items/{id}")
        public Map<String, Object> item(@PathVariable long id) {
            if (id != 42L) {
                throw new ItemNotFoundException();
            }
            return Map.of("id", id, "name", "Demo item");
        }
    }

    static final class ItemNotFoundException extends RuntimeException {
        private static final long serialVersionUID = 1L;
    }

    @RestControllerAdvice
    static class ApiErrorAdvice {
        @ExceptionHandler(ItemNotFoundException.class)
        public ResponseEntity<ProblemDetail> notFound(
                ItemNotFoundException ignored) {
            ProblemDetail body = ProblemDetail.forStatusAndDetail(
                    HttpStatus.NOT_FOUND, "Mặt hàng không tồn tại");
            body.setTitle("Item not found");
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(body);
        }
    }
}
~~~

Điểm quan trọng: `@GetMapping("/hello")` là **mapping trong web application**, trong khi `/catalog` đến từ container context path; nếu viết `@GetMapping("/catalog/hello")` nữa thì URL thực có thể thành `/catalog/catalog/hello`. `@RestControllerAdvice` xử lý **ngoại lệ của controller được chỉ định**, không phải mọi HTTP 400/404 đến từ Connector hay proxy.

### 3.2. Cấu hình application.yml theo Boot 4

~~~yaml
# application.yml - Spring Boot 4.x
server:
  port: ${HTTP_PORT:8080}
  address: ${HTTP_BIND_ADDRESS:127.0.0.1}
  servlet:
    context-path: /catalog

spring:
  web:
    error:
      include-message: never
      include-stacktrace: never
      include-exception: false
      whitelabel:
        enabled: true
~~~

Hai placeholders `${HTTP_PORT:8080}`, `${HTTP_BIND_ADDRESS:127.0.0.1}` lấy giá trị từ environment nếu có, dùng giá trị sau dấu `:` nếu không có. Trong **lab local**, `127.0.0.1` là lựa chọn hạn chế truy cập. Trong container hoặc khi LB kết nối từ host khác, giá trị bind phải được chọn theo topology (mục 7 và 20); đừng chép nguyên `127.0.0.1` vào container production rồi thắc mắc Pod Service không kết nối được.

Thử chạy:

~~~bash
# Chỉ trong project lab có pom.xml và hai source files trên.
mvn spring-boot:run

# Hoặc đóng gói rồi chạy JVM, không cần Tomcat standalone.
mvn package
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar
~~~

Ở terminal khác:

~~~bash
curl -i http://127.0.0.1:8080/catalog/hello
curl -i http://127.0.0.1:8080/catalog/items/42
curl -i http://127.0.0.1:8080/catalog/items/99
curl -i http://127.0.0.1:8080/hello
~~~

Kỳ vọng: hai đường đầu trả 200 và JSON; item 99 trả 404 cùng ProblemDetail do `ApiErrorAdvice` tạo; `/hello` thiếu context path nên thường là 404 từ phía container. Các headers, body và kiểu media type thực tế còn phụ thuộc Content Negotiation và auto-configuration.

**Không tuyên bố đoạn ví dụ đã được biên dịch/chạy trong tài liệu này**: các lệnh là hướng dẫn cho project lab riêng; cần chạy/test trên bản Spring Boot/JDK mà môi trường sử dụng.

## 4. Cổng server.port: nơi lắng nghe TCP, không phải prefix URL

Spring Boot servlet web application có default HTTP port **8080** nếu không bị override. Khi Tomcat khởi tạo Connector, giá trị `server.port` định nghĩa port cho request chính của ứng dụng.

~~~properties
server.port=8080
~~~

hoặc:

~~~yaml
server:
  port: 9090
~~~

| Cấu hình | Tác dụng | Ví dụ kiểm tra |
|---|---|---|
| Không khai báo | Thông thường HTTP `8080` | `http://localhost:8080/...` |
| `server.port=9090` | Lắng nghe `9090` | `http://localhost:9090/...` |
| `server.port=0` | OS cấp cổng còn trống khi bind | Lấy port thực sau khi server start |
| `server.port=-1` | Tắt HTTP endpoints nhưng giữ WebApplicationContext | Không có HTTP listening port chính |
| `spring.main.web-application-type=none` | Không khởi tạo web server | Dùng cho CLI/worker, khác `server.port=-1` |

### 4.1. Random port để chạy integration test

`server.port=0` nhờ hệ điều hành chọn port tại thời điểm bind, tránh xung đột khi test song song. **Không** dự đoán port sẽ là 8080 hoặc 0 sau startup; lấy từ `WebServerInitializedEvent` hoặc `WebServerApplicationContext.getWebServer().getPort()`, hoặc trong integration test qua cơ chế random port của Spring Boot.

~~~properties
# Test-only; port thực được cấp lúc khởi động.
server.port=0
~~~

Sử dụng cổng 0 trong production không thuận tiện nếu LB/service discovery không biết port thực. Với Kubernetes, thường giữ một port backend ổn định và cấu hình Service/containerPort/probes nhất quán.

### 4.2. Tắt HTTP nhưng giữ application context?

Với `server.port=-1`, Spring Boot vẫn có thể tạo **web-aware application context**, nhưng không mở Connector HTTP chính. Điều này phù hợp một số integration tests nhưng khác `spring.main.web-application-type=none`: cấu hình sau không tạo web server. Nếu cần background worker không phục vụ HTTP, chọn chế độ phù hợp thay vì dùng `-1` như cách “ẩn admin API”.

### 4.3. Đổi port trong runtime?

Đổi file `application.yml` khi process đã chạy **không đồng nghĩa** Tomcat tự rebind Connector. Trong cấu hình Boot thông thường, giá trị được bind lúc khởi động ứng dụng. Thay port cần kế hoạch restart/rolling deployment và đồng bộ Service/LB/probes, tránh hiển thị readiness xanh trước khi mạng đã route tới cổng mới.

## 5. server.address: bind vào network interface nào?

`server.address` xác định **local address mà Connector bind** khi lắng nghe. Nó không giống hostname public trong URL, không điều khiển DNS và cũng không tự tạo reverse proxy.

| Giá trị | Ý nghĩa thông thường | Lưu ý |
|---|---|---|
| `127.0.0.1` | Chỉ loopback IPv4 trong **network namespace của tiến trình** | Host khác/container khác thường không kết nối trực tiếp được |
| `0.0.0.0` | Các IPv4 interfaces hiện có theo OS | Có thể bị mở rộng exposure nếu firewall/publish port không bảo vệ |
| IP private cụ thể | Bind đúng một interface/private address | IP phải tồn tại trong namespace; pod IP có thể thay đổi |
| `::1` | Loopback IPv6 | Cần stack IPv6 và client phù hợp |
| Không khai báo | Để server/OS chọn default listen address | Không coi đây là bảo đảm “chỉ local” |

### 5.1. Đừng nhầm bind address với Host header

~~~text
Connector bind 127.0.0.1:8080
    Request Host: shop.example.test
~~~

Tomcat vẫn có thể nhận `Host: shop.example.test` từ một client kết nối **qua 127.0.0.1**, vì bind address thuộc **socket**, còn HTTP Host header thuộc **protocol request**. Giá trị header từ client không tự đáng tin. Không dùng `server.address=shop.example.test` để “xác thực host public”: nếu tên đó resolve ra IP không thuộc máy, startup có thể thất bại; nếu resolve được, nó vẫn không bảo vệ khỏi header spoofing.

### 5.2. Port khác bind address khác network policy

`server.port=8080` không cho biết ứng dụng có public hay không. `server.address=0.0.0.0` có thể cần thiết để container nhận traffic từ Docker/Kubernetes Service, nhưng **phải có** firewall/ingress network policy/TLS/auth đúng. `server.address=127.0.0.1` bảo vệ phạm vi truy cập trong một namespace; nếu có sidecar cùng namespace, sidecar vẫn có thể gọi loopback. Không xem IP bind là biện pháp authorization thay thế.

### 5.3. Xác minh socket thực

Trên Linux nơi được phép chẩn đoán:

~~~bash
# Chỉ là ví dụ, dùng ss hoặc công cụ tương đương trên OS thực tế.
ss -ltnp | grep ':8080'
~~~

Nếu thấy `127.0.0.1:8080` thì chỉ loopback IPv4; nếu thấy `0.0.0.0:8080` thì listen trên mọi IPv4 interface. Kết quả lệnh được nhìn trong **namespace đang chạy lệnh**. Bên trong container, chạy `ss` trên host không phải lúc nào hiển thị giống socket của container; tra namespace/container runtime khi cần.

## 6. Context path: tiền tố ứng dụng do Servlet container quản lý

`server.servlet.context-path=/catalog` đặt Context của ứng dụng dưới `/catalog`:

~~~yaml
server:
  servlet:
    context-path: /catalog
~~~

| Controller mapping | Context path | URL backend hoàn chỉnh |
|---|---|---|
| `@GetMapping("/hello")` | Không có/`""` | `/hello` |
| `@GetMapping("/hello")` | `/catalog` | `/catalog/hello` |
| `@GetMapping("/items/{id}")` | `/catalog` | `/catalog/items/42` |
| `@GetMapping("/")` | `/catalog` | `/catalog/` |

**Context path không phải cổng hoặc đường dẫn thư mục vật lý**. Nó là phần prefix URL của web application bên trong Tomcat; khi Servlet được gọi, `request.getContextPath()` phản ánh Context thực. Giá trị root context thường là chuỗi rỗng, **không** đặt `/` trong mọi tình huống theo thói quen khi cấu hình properties.

### 6.1. Vì sao tăng prefix hai lần gây 404?

~~~java
// Sai nếu context-path đã là /catalog mà public URL muốn là /catalog/hello:
@GetMapping("/catalog/hello")
// Kết quả có thể thành /catalog/catalog/hello.
~~~

Nếu đổi `server.servlet.context-path` sang `/v2`, các route trong application vẫn là `/hello`, nhưng URL bên ngoài trở thành `/v2/hello`. Cần đồng bộ reverse proxy, OAuth redirect URI, callback/webhook, client SDK, SPA assets, cookie paths, CORS và health probes. Không coi context path là “thay đổi nội bộ không ảnh hưởng client”.

### 6.2. Context path không phải Spring MVC DispatcherServlet path

Hai thuộc tính có mục đích khác nhau:

~~~properties
server.servlet.context-path=/catalog
spring.mvc.servlet.path=/api
~~~

Trong cấu hình phù hợp, mapping controller `/items/42` có thể được phục vụ dưới `/catalog/api/items/42`. `/catalog` do container quản lý, `/api` là mapping prefix của `DispatcherServlet`. Tuy nhiên, Spring Boot/Spring MVC mặc định dùng `PathPatternParser`, có hạn chế khi kết hợp với non-root servlet path; tài liệu khuyến cáo kiểm tra chiến lược `spring.mvc.pathmatch.matching-strategy` hoặc tránh phối hợp không cần thiết.

Nếu yêu cầu chỉ là public URL prefix, thường nên dùng **một** context path hoặc prefix MVC đã chọn, không cấu hình cả hai rồi dựa vào may mắn để có endpoint đúng. `spring.webflux.base-path` thuộc **WebFlux**, không phải cách thay thế trực tiếp `server.servlet.context-path` cho Spring MVC/Tomcat.

## 7. Externalized config, environment variables và độ ưu tiên

Boot hỗ trợ externalized configuration từ `application.properties`, `application.yml`, profile-specific files, environment, Java system properties và command-line args. Một số ví dụ:

~~~bash
# Kế thừa application.yml; command-line option có ưu tiên theo chuẩn Boot.
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar \
  --server.port=9090 \
  --server.servlet.context-path=/inventory
~~~

~~~bash
# Linux shell; biến môi trường dùng relaxed binding.
export SERVER_PORT=9090
export SERVER_ADDRESS=127.0.0.1
export SERVER_SERVLET_CONTEXT_PATH=/inventory
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar
~~~

Trên Windows PowerShell, cách set biến khác:

~~~powershell
$env:SERVER_PORT = "9090"
$env:SERVER_SERVLET_CONTEXT_PATH = "/inventory"
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar
~~~

**Chú ý thứ tự:** nếu `application.yml` dùng placeholder `${HTTP_PORT:8080}` thì biến `HTTP_PORT` ảnh hưởng giá trị tại chỗ; nếu đồng thời có `SERVER_PORT` hoặc `--server.port=...`, kết quả theo **precedence** của Spring Environment. Đừng khẳng định giá trị cuối dựa trên một file khi triển khai dùng Helm/ConfigMap/secrets/CLI/profile; phải xác minh startup config trên instance thật qua **đường an toàn**, tránh mở `/actuator/env` công khai vì có thể chứa cấu hình nhạy cảm.

### 7.1. Profile dev/prod

~~~yaml
# application-dev.yml - CHỈ DEV
server:
  port: 8080
  address: 127.0.0.1
  servlet:
    context-path: /catalog
~~~

~~~yaml
# application-prod.yml - triển khai qua private mạng/container
server:
  port: 8080
  address: 0.0.0.0
  servlet:
    context-path: /catalog
~~~

Hai file trên là **ví dụ trong project lab**, không phải file cần viết trong repo bài học. Chỉ kích hoạt đúng profile qua pipeline, ví dụ `SPRING_PROFILES_ACTIVE=prod`. Binding ra mọi IPv4 interfaces trong container **phải** đi cùng network policy, TLS/proxy và không public trực tiếp.

## 8. Ma trận URL: thay đổi một lớp không tự đổi ba lớp khác

Giả sử Controller luôn có:

~~~java
@GetMapping("/hello")
public String hello() { return "hello"; }
~~~

Những URL backend hợp lệ phụ thuộc đồng thời vào cấu hình:

| `server.address` | `server.port` | `context-path` | URL gọi từ **cùng namespace/máy** |
|---|---:|---|---|
| `127.0.0.1` | 8080 | `""` | `http://127.0.0.1:8080/hello` |
| `127.0.0.1` | 8080 | `/catalog` | `http://127.0.0.1:8080/catalog/hello` |
| `127.0.0.1` | 9090 | `/catalog` | `http://127.0.0.1:9090/catalog/hello` |
| `0.0.0.0` | 8080 | `/catalog` | Client gọi **IP/hostname thực**, không gọi `0.0.0.0` như địa chỉ đích |
| IP private được bind | 8080 | `/catalog` | `http://<IP-private>:8080/catalog/hello` từ mạng được phép |

`0.0.0.0` là **địa chỉ bind wildcard**, không phải DNS host cho client. Khi một test từ host chạy được nhưng từ pod khác lại thất bại, cần kiểm tra **interface, network namespace, firewall, Service targetPort và ingress**, không chỉ Spring Controller.

## 9. Actuator: endpoint quản trị có thể có đường dẫn khác ứng dụng

Khi thêm Spring Boot Actuator dependency và bật endpoint cần thiết, URL mặc định là `/actuator/{id}`, chẳng hạn `/actuator/health`. Nhưng URL hoàn chỉnh phụ thuộc vào cổng quản trị riêng hay dùng chung với ứng dụng.

### 9.1. Management dùng cùng cổng với ứng dụng

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /catalog

management:
  endpoints:
    web:
      base-path: /actuator
~~~

Nếu management dùng **cùng cổng**, URL thường là:

~~~text
Ứng dụng: http://127.0.0.1:8080/catalog/hello
Actuator: http://127.0.0.1:8080/catalog/actuator/health
~~~

`management.endpoints.web.base-path` khi đó tương đối với `server.servlet.context-path` trên servlet stack. Đừng sửa health probe thành `/actuator/health` mà quên prefix `/catalog` nếu probe đi vào cùng cổng.

### 9.2. Management dùng cổng riêng

~~~yaml
server:
  port: 8080
  address: 0.0.0.0
  servlet:
    context-path: /catalog

management:
  server:
    port: 9001
    address: 127.0.0.1
  endpoints:
    web:
      base-path: /actuator
~~~

Trong mô hình này:

~~~text
Ứng dụng:   http://<backend-ip>:8080/catalog/hello
Management: http://127.0.0.1:9001/actuator/health
~~~

Khi có `management.server.port` riêng, management base path tương đối với `management.server.base-path`, **không phải** `server.servlet.context-path` của main server. Thuộc tính `management.server.address` chỉ có thể dùng để bind địa chỉ khác khi **management port cũng khác** main port, theo tài liệu Actuator.

**Bảo mật:** `management.server.address=127.0.0.1` có thể thích hợp cho sidecar/local scrape, nhưng nếu Kubernetes readiness probe đi từ node tới **Pod IP**, probe có thể không kết nối được port chỉ nghe loopback. Không public management endpoint chỉ để health checker dễ gọi; hãy thiết kế mạng và endpoint exposure/authorization theo topology thật.

### 9.3. Đừng lẫn `server.port=-1` với `management.server.port=-1`

- `server.port=-1`: không mở HTTP Connector chính; không tự bảo đảm không có management connector khác.
- `management.server.port=-1`: vô hiệu hóa HTTP management endpoints theo tài liệu Actuator, không đồng nghĩa tắt main application port.
- `management.endpoints.web.exposure.*`: kiểm soát **endpoint management nào được expose**, không phải cổng ứng dụng `/catalog`.

Thực hành an toàn thường chỉ expose các endpoint thật sự cần, ưu tiên health/readiness và metrics qua mạng quản trị được bảo vệ; tránh công khai `env`, `configprops`, `heapdump`, `loggers` hoặc operations có thể tiết lộ secret/điều chỉnh runtime.

## 10. Reverse proxy và context path: giữ prefix hay bỏ prefix?

Giả sử người dùng yêu cầu:

~~~text
Public URL:  https://shop.example.test/catalog/hello
Backend URL: http://127.0.0.1:8080/catalog/hello
~~~

Nếu Backend Tomcat **đã** có `server.servlet.context-path=/catalog`, reverse proxy phải giữ `/catalog` trong URL gửi vào backend. Ví dụ Nginx **minh họa**, chưa bao gồm TLS/server block/các security headers cần thiết:

~~~nginx
location /catalog/ {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host $host;
}
~~~

Với `proxy_pass` **không có URI suffix** như ví dụ, Nginx chuyển nguyên URI phù hợp tới upstream theo semantics rewrite của nó; `/catalog/hello` thường được giữ. Cần kiểm tra Nginx config thật và cả `location /catalog` (không có slash cuối) khi thiết kế redirect canonical path.

Mô hình thứ hai:

~~~text
Public URL:  /catalog/hello
Proxy loại /catalog trước khi gửi tới backend
Backend URL: /hello
Backend context path: "" (root)
~~~

Ở đây, nếu Boot vẫn cấu hình `server.servlet.context-path=/catalog`, backend sẽ nhìn `/hello`, **không khớp Context** và thường trả 404. Hai mô hình đều có thể đúng, nhưng không được **vừa strip prefix ở proxy vừa đòi Tomcat có prefix đó**.

### 10.1. URL public không nhất thiết là URL backend

Ví dụ có SSL termination:

~~~text
Browser --> HTTPS shop.example.test:443 /catalog/hello
Proxy   --> HTTP 10.20.0.11:8080 /catalog/hello
~~~

`server.port=8080` là **backend port**, không phải public port 443. Cấu hình `server.servlet.context-path=/catalog` là **backend Context**, không phải quy tắc Nginx tự động biết. Nếu application sinh absolute redirect sang `http://10.20.0.11:8080` hoặc bỏ `/catalog`, hãy kiểm tra **forwarded headers/trust**, host/scheme/port reconstruction và cách code tạo URL, không đổi `server.port` thành 443 tùy tiện.

### 10.2. X-Forwarded-Prefix là metadata, không phải phép rewrite mặc định

`X-Forwarded-Prefix` có thể giúp application hiểu public prefix trong một số cách xử lý forwarded headers, nhưng nó **không buộc proxy tự strip URI** và không thay đổi Catalina Context path một cách thần kỳ. Nếu proxy và ứng dụng cùng thêm prefix, redirect có thể thành `/catalog/catalog/login`. Chỉ dùng header từ một proxy đã xác thực, kiểm thử với client cố tình gửi header giả mạo và xem redirect thực tế.

## 11. Trang lỗi: lỗi có thể phát sinh ở nhiều tầng

| Lỗi từ đâu? | Ví dụ | Ai thường trả response? | Có chạy Spring `/error` không? |
|---|---|---|---|
| Proxy/LB | Không kết nối upstream, connect/read timeout, TLS handshake fail | Nginx/LB, thường 502/503/504 | **Không**, vì request không đi vào Spring Boot |
| Tomcat Connector/parser | HTTP request line sai, header quá lớn, protocol invalid | Tomcat HTTP parser/Connector | Không bảo đảm đi qua DispatcherServlet/error handling Boot |
| Spring Security | Chưa xác thực hoặc không đủ quyền | Security filters/entry point/access denied | Theo Security setup; không luôn qua Boot `/error` |
| MVC routing | Không có Controller hoặc static resource phù hợp | Spring MVC/Servlet error dispatch | Thường có thể đi vào Boot error machinery |
| MVC validation/conversion | Dữ liệu request sai, type mismatch | MVC exception resolvers hoặc app advice | Có thể được xử lý trước `/error` |
| Business exception | `ItemNotFoundException` | `@ExceptionHandler` hoặc `@ControllerAdvice` | Nếu handler trả response thì không cần `/error` |
| Unhandled exception | NullPointerException/DB failure | Error dispatch/Boot default handler nếu chưa committed | Có thể đi `/error` |
| Response đã committed | Streaming gửi một phần body rồi lỗi | Không thể thay HTTP status/headers đã gửi | Error page có thể không hiển thị được |

**Không dùng một cơ chế để giải quyết tất cả tầng lỗi.** Ví dụ thêm `error/404.html` sẽ không đổi trang 502 của reverse proxy, và `@RestControllerAdvice` không thể “bắt” request HTTP malformed bị Tomcat từ chối trước khi tạo servlet request hợp lệ.

### 11.1. Status code có ý nghĩa riêng

- **400**: request không hợp lệ ở parser/validation/client contract.
- **401**: client chưa được xác thực theo scheme phù hợp.
- **403**: đã có danh tính nhưng không được phép hoặc bị policy từ chối.
- **404**: resource hoặc route không tồn tại/không muốn công bố.
- **405**: path có thể tồn tại nhưng HTTP method không được hỗ trợ.
- **500**: lỗi nội bộ không xử lý được.
- **503**: dịch vụ tạm thời không sẵn sàng, có thể do overload/drain.
- **502/504**: thường do reverse proxy khi backend không trả response hợp lệ hoặc quá deadline.

Đừng biến exception thành `200 OK` kèm chuỗi “error” để “thân thiện”: client, retry logic và metrics sẽ hiểu thành công. Đừng biến **mọi exception** thành 400: lỗi lập trình/DB là lỗi phía server, phải giữ semantics 5xx và log internal trace ở nơi được bảo vệ.

## 12. Default error handling của Spring Boot

Với servlet application có Spring MVC và error auto-configuration, Boot đăng ký cơ chế xử lý lỗi mặc định ở **`/error`** (bên trong Context) và có thể đưa request từ Servlet error dispatch tới `BasicErrorController`. Thường:

- Client muốn **HTML** (`Accept: text/html`) có thể thấy whitelabel error page nếu chưa cấu hình trang khác.
- Client muốn **JSON** (`Accept: application/json`) nhận một response machine-readable với status/details phù hợp.
- `@ExceptionHandler`/`@ControllerAdvice` có thể xử lý exception **trước khi** cần global error page.
- Trang và JSON cụ thể phụ thuộc Boot version, content negotiation, Spring MVC/Security configuration.

~~~bash
# Boot lab server có context path /catalog.
curl -i -H 'Accept: application/json' \
  http://127.0.0.1:8080/catalog/unknown

curl -i -H 'Accept: text/html' \
  http://127.0.0.1:8080/catalog/unknown
~~~

URL handler error mặc định về mặt **public path** thường là `/catalog/error` khi Context path `/catalog`. Nhưng **người dùng không nên gọi `/error` trực tiếp như endpoint nghiệp vụ**; đó là nơi Boot xử lý error dispatch và request attributes của container. Một direct GET `/catalog/error` không mô phỏng chính xác mọi đường lỗi 404/500.

### 12.1. Content negotiation và exception resolution

Với `@RestControllerAdvice`, một lỗi domain có thể được trả `ProblemDetail` mà không tới `BasicErrorController`. Một số lỗi validation/missing resource có thể được Spring MVC resolvers xử lý, trong khi lỗi parser 400 không vào MVC. Do đó **không** giả định hai request cùng status 404 luôn có body, headers hoặc content type giống nhau.

## 13. Trang HTML tùy chỉnh theo status: /error/404.html

Muốn trang HTML thân thiện cho người dùng trình duyệt, Spring Boot hỗ trợ đặt static HTML dưới thư mục `error` trong một trong những static locations:

~~~text
src/main/resources/public/error/404.html
src/main/resources/public/error/5xx.html
~~~

Hoặc template view trong `src/main/resources/templates/error/404.html`/`5xx.html` khi có template engine phù hợp. Với tên status cụ thể, ví dụ `404.html`; với nhóm status, có thể dùng `4xx.html`/`5xx.html`.

Ví dụ **file lab** `public/error/404.html`:

~~~html
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Không tìm thấy trang</title>
</head>
<body>
    <h1>Không tìm thấy trang</h1>
    <p>Đường dẫn này không tồn tại hoặc đã thay đổi.</p>
    <a href="/catalog/">Quay lại ứng dụng</a>
</body>
</html>
~~~

Trong lab context path cố định là `/catalog`, link trên phù hợp; trong sản phẩm deploy dưới nhiều base paths, **đừng hardcode `/catalog/`** nếu path có thể thay đổi qua environment/proxy. Có thể dùng template engine, helper tạo context-relative link hoặc URL public do app config quản lý.

### 13.1. Các điều kiện để custom HTML hoạt động

1. Có MVC/error auto-configuration tương ứng trên classpath.
2. File nằm trong static resources được đóng gói đúng, ví dụ `public/error/404.html`.
3. HTTP request thực sự vào đường error handling của Boot.
4. Client chấp nhận HTML theo Content Negotiation.
5. Security không vô tình chặn error dispatch/static resource.
6. Không có một `ErrorController` tùy chỉnh khác ghi đè toàn bộ hành vi.

Trang 404.html không tự làm các endpoint 404 trả JSON đẹp cho API client; API thường cần error contract riêng. Khi tạo trang lỗi có CSS/JS, nhớ đường dẫn static assets có context path và có thể bị fail nếu chính resource service đang gặp sự cố.

## 14. JSON error contract với @RestControllerAdvice và ProblemDetail

Với REST API, trả một response ổn định thường quan trọng hơn HTML. Ví dụ trong mục 3:

~~~java
@RestControllerAdvice
static class ApiErrorAdvice {
    @ExceptionHandler(ItemNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(ItemNotFoundException ex) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Mặt hàng không tồn tại");
        body.setTitle("Item not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(body);
    }
}
~~~

Đây là **fragment nhắc lại logic trong class đầy đủ**, không phải class riêng có thể paste và biên dịch một mình. `ProblemDetail` theo RFC 9457 thường có các trường `type`, `title`, `status`, `detail` và có thể có `instance`.

Một response minh họa:

~~~json
{
  "type": "about:blank",
  "title": "Item not found",
  "status": 404,
  "detail": "Mặt hàng không tồn tại"
}
~~~

**Không trả nguyên message từ SQL/JDBC/stack trace cho client.** Error response có thể thêm một `requestId` an toàn để hỗ trợ khách hàng, nhưng không đưa JWT, session ID, SQL query, password, đường dẫn nội bộ hoặc correlation token mang đặc quyền vào body. Để nguyên nhân trong application logs/traces có quyền truy cập hạn chế.

### 14.1. Không phải mọi 404 đều chạy Advice domain

- `/catalog/items/99` ném `ItemNotFoundException` → advice có thể tạo ProblemDetail.
- `/catalog/typo` không có handler → Boot/Spring resource routing, có thể vào global error route.
- `/typo` thiếu `/catalog` → request có thể không vào Context.
- `/catalog/items/42` nhưng gửi method không phù hợp → 405 theo Spring MVC.

Nếu muốn một JSON error schema thống nhất cho **mọi loại 404**, cần thiết kế handling MVC errors, security errors, servlet error dispatch và cả proxy (khi có) theo cùng contract, không chỉ viết một exception handler.

## 15. Thuộc tính lỗi Spring Boot 4 và cách chuyển từ Boot 3

**Spring Boot 4.x:**

~~~yaml
spring:
  web:
    error:
      path: /error
      include-exception: false
      include-message: never
      include-binding-errors: never
      include-stacktrace: never
      whitelabel:
        enabled: true
~~~

**Spring Boot 3.5.x — chỉ dùng trong project Boot 3:**

~~~yaml
server:
  error:
    path: /error
    include-exception: false
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
    whitelabel:
      enabled: true
~~~

Các cấu hình trên có mục đích tương đương, **nhưng khác prefix**. Giữ mặc định `never` với message/stacktrace/binding details trong môi trường production để giảm rủi ro lộ implementation details, dữ liệu validation hoặc thông tin nhạy cảm. Nếu cần chi tiết debug, bật logging/tracing ở backend với quyền phù hợp, không gửi trực tiếp toàn bộ exception cho client.

| Thuộc tính (Boot 4) | Mặc định theo docs Boot 4 | Tác dụng |
|---|---|---|
| `spring.web.error.path` | `/error` | URI nội bộ của error controller |
| `spring.web.error.include-exception` | `false` | Có thêm tên exception trong response không |
| `spring.web.error.include-message` | `never` | Khi nào include message |
| `spring.web.error.include-binding-errors` | `never` | Khi nào include validation/binding errors |
| `spring.web.error.include-stacktrace` | `never` | Khi nào include trace |
| `spring.web.error.include-path` | `always` | Khi nào include path trong default error attributes |
| `spring.web.error.whitelabel.enabled` | `true` | Có bật view lỗi mặc định ở browser không |

Giá trị `include-message` và `include-stacktrace` có những chế độ kiểm soát có/không hoặc theo request parameter tùy phiên bản. **Không** bật `always` hoặc chế độ cho phép client yêu cầu stack trace trong production để tiện sửa lỗi. Một attacker có thể cố ý tạo hàng loạt request sai, thu message/trace và suy ra class, SQL, hệ thống file, tên service hoặc thông tin nội bộ.

### 15.1. Đổi đường dẫn error không tạo URL public mới cho mọi lỗi

~~~properties
# Spring Boot 4.x
spring.web.error.path=/failure
server.servlet.context-path=/catalog
~~~

Trong cấu hình servlet, đường nội bộ của error controller có thể là `/catalog/failure`, **không** phải `/failure` trên cùng main host. Việc thay này không làm Nginx tự đổi trang 502, không tự biến một Controller mapping bị thiếu thành handler mới và không khiến Spring Boot bắt được mọi lỗi Connector parser. Nếu app có `@GetMapping("/failure")` hoặc security rule trùng đường này, cần đánh giá xung đột.

### 15.2. Tắt whitelabel không có nghĩa tắt error handling

~~~properties
spring.web.error.whitelabel.enabled=false
~~~

Thuộc tính này tắt **HTML whitelabel view mặc định** trên Boot 4. Spring Boot vẫn có thể xử lý error dispatch/JSON; browser có thể nhìn trang lỗi của servlet container nếu không có custom view. Để có trải nghiệm tốt và kiểm soát thông tin, nên cung cấp `error/404.html`/`5xx.html` hoặc view `error` phù hợp **trước khi** tắt whitelabel trên production. Nó không giải quyết việc gửi exception detail trong JSON; cần kiểm soát các thuộc tính include tương ứng.

## 16. ErrorPageRegistrar: đăng ký trang lỗi ở tầng servlet container

Trang lỗi MVC không phải lựa chọn duy nhất. Spring Boot hỗ trợ `ErrorPageRegistrar` để đăng ký `ErrorPage` ở embedded servlet container, hữu ích khi đường xử lý không đi qua Spring MVC hoặc cần mapping lỗi container.

Ví dụ **Spring Boot 4.x**:

~~~java
package com.example.catalog;

import org.springframework.boot.web.error.ErrorPage;
import org.springframework.boot.web.error.ErrorPageRegistrar;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;

@Configuration(proxyBeanMethods = false)
public class ContainerErrorPageConfiguration {

    @Bean
    ErrorPageRegistrar serviceUnavailablePage() {
        return registry -> registry.addErrorPages(
                new ErrorPage(HttpStatus.SERVICE_UNAVAILABLE, "/errors/503"));
    }
}
~~~

**Ví dụ này chỉ đăng ký mapping**, không tự tạo response handler. Trong project thật, `/errors/503` cần có Servlet/Controller hoặc resource phù hợp; hãy trả đúng status 503, tránh loop chuyển qua error path khác và kiểm thử bằng tình huống thật phát sinh `sendError(503)` hoặc container error dispatch. Đừng đặt mapping tùy tiện vào `/error` nếu Boot đã quản lý chung đường đó, dễ tạo routing conflict.

Trong **Boot 3.5**, ba type `ErrorPage`, `ErrorPageRegistrar` và `ErrorPageRegistry` thuộc package `org.springframework.boot.web.server`; trên **Boot 4**, các type này thuộc `org.springframework.boot.web.error`. Cấu hình Java copy từ bài viết cũ có thể báo không tìm thấy class ngay ở bước biên dịch.

### 16.1. Error dispatch và Filter

Servlet container có các dispatcher types như `REQUEST`, `FORWARD`, `INCLUDE`, `ASYNC` và `ERROR`. Một Filter đăng ký cho `REQUEST` không nhất thiết chạy trong đường dispatch tới trang lỗi:

~~~java
// Ví dụ về một trong các dispatcher types, không phải setup Filter hoàn chỉnh.
jakarta.servlet.DispatcherType.ERROR
~~~

Khi dùng `FilterRegistrationBean` để áp dụng security/correlation/request context trong error dispatch, phải thiết lập dispatcher types có chủ đích. Đừng bật tất cả dispatcher types trên mọi Filter mà không kiểm tra recursion, duplicated audit logs hoặc security rules; cũng đừng bỏ qua `ERROR` nếu cần bảo đảm error handler được bảo vệ và có request ID.

### 16.2. Boot executable JAR so với deploy WAR bên ngoài

Khi chạy embedded Tomcat, Boot có thể đăng ký error pages trực tiếp với servlet container. Khi **deploy WAR lên Tomcat standalone**, Boot sử dụng cơ chế error-page filter/forward theo tài liệu để xử lý các giới hạn của việc đăng ký error pages trong container ngoài. Một response **đã commit** thì không thể đơn giản forward sang một trang HTML khác mà giữ nguyên semantics; error filter không phải phép hồi phục dữ liệu đã gửi.

## 17. Trang lỗi production: tránh lộ dữ liệu và sai HTTP semantics

**Một trang lỗi tốt cần:**

1. Giữ đúng HTTP status, không làm mọi lỗi thành 200.
2. Có message công khai đủ ngắn, không tiết lộ stack trace/SQL/credentials.
3. Có correlation/request ID không bí mật để tra logs.
4. Không chứa nội dung request body, cookie, Authorization header hoặc thông tin cá nhân raw.
5. Hoạt động ngay cả khi database/template engine/downstream đang lỗi; error page tĩnh thường đáng tin hơn error view phải gọi thêm DB.
6. Không tự redirect vô hạn sang trang lỗi cũng đang fail.
7. Có bản HTML hợp với browser và bản machine-readable hợp với API client.
8. Được kiểm tra qua URL public thật (HTTPS, context path, Host header) và qua backend trực tiếp khi được phép.

### 17.1. Đừng dựa vào body lỗi để đếm lỗi

Proxy có thể trả `502` trước khi đến Tomcat; Tomcat có thể trả `400` trước DispatcherServlet; application advice có thể trả `404` dạng ProblemDetail; Spring Boot có thể trả `500` qua `/error`. Một dashboard chỉ đếm số lần gọi `/error` sẽ bỏ sót nhiều lỗi. Cần kết hợp **proxy access logs, Tomcat access log/GlobalRequestProcessor metrics, Spring MVC observations và application logs** theo cùng time window.

### 17.2. Streaming và committed response

Nếu server đã gửi HTTP 200 và một phần body cho client, rồi phát sinh lỗi sau đó (SSE/streaming/large download), không thể hợp lệ đổi status thành 500 trên chính response đã commit. Dùng protocol/application-level error signaling phù hợp với loại streaming, log failure và giám sát client disconnect. Một trang `5xx.html` không có khả năng “thay” phần response đã gửi đi.

### 17.3. 404 không phải lúc nào cũng là lỗi hệ thống

Một bot có thể dò `/wp-admin` vào ứng dụng Java, tạo nhiều HTTP 404 nhưng không làm ứng dụng lỗi nghiệp vụ. Ngược lại, một route sai do đổi context path có thể tạo **404 hàng loạt cho user**. Khi phân tích phải tách:

- 404 hợp lệ do resource không tồn tại.
- 404 do client/SDK dùng base URL cũ.
- 404 do proxy path rewriting sai.
- 404 do Controller mapping hoặc WAR context path không khớp.
- 404 do security cố ý ẩn tài nguyên.

Đừng biến tất cả 404 thành 500 để “dễ thấy trên alert”: điều đó phá HTTP semantics và có thể kích hoạt retries không cần thiết.

## 18. Forwarded headers, HTTPS termination và nguy cơ spoofing

Khi proxy nhận HTTPS public và kết nối HTTP backend, Tomcat có thể nhìn:

~~~text
request.getScheme()     -> "http"
request.getServerPort() -> 8080
request.getRemoteAddr() -> proxy private IP
~~~

Nhưng browser muốn:

~~~text
https://shop.example.test/catalog/hello
~~~

Spring Boot có `server.forward-headers-strategy` để tích hợp xử lý `Forwarded` và `X-Forwarded-*`:

| Giá trị | Khái niệm | Phù hợp |
|---|---|---|
| `none` | Không dùng cơ chế tự động xử lý forwarded headers của Boot | Khi không có trusted proxy hoặc đã cấu hình thủ công hoàn toàn |
| `native` | Dùng hỗ trợ của web server, với Tomcat là cơ chế như `RemoteIpValve` | Khi muốn Tomcat xử lý IP/scheme theo trust proxies |
| `framework` | Dùng cơ chế của Spring Framework, ví dụ `ForwardedHeaderFilter` cho servlet | Khi cần hỗ trợ framework-level forwarding và đã bảo vệ trust boundary |

~~~properties
# Ví dụ Boot sau proxy tin cậy; chỉ bật khi edge sanitize forwarded headers.
server.forward-headers-strategy=native
~~~

**Quan trọng:** bật forwarded headers không tự làm header trở nên đáng tin. Nếu ứng dụng có thể bị truy cập trực tiếp từ Internet và client tự gửi `X-Forwarded-Proto: https` hoặc `X-Forwarded-Host: evil.example`, redirect/link/cookie behavior có thể bị ảnh hưởng. Cần firewall/private upstream, proxy **xóa và ghi đè** headers do client gửi, và trên Tomcat phải giới hạn trusted proxy sources.

### 18.1. Tomcat RemoteIpValve và internal proxies

Spring Boot có một số properties dưới `server.tomcat.remoteip.*` cho Tomcat khi chọn strategy phù hợp. Ví dụ:

~~~properties
server.forward-headers-strategy=native
server.tomcat.remoteip.remote-ip-header=x-forwarded-for
server.tomcat.remoteip.protocol-header=x-forwarded-proto
~~~

`server.tomcat.remoteip.internal-proxies` cấu hình **regex** cho IP của proxies tin cậy theo Boot/Tomcat integration của nhánh tương ứng. **Không** đặt rỗng chỉ để “tin mọi proxy” trong production; danh sách mặc định có thể rộng hơn topology thật. Nếu có LB nhiều hop, phải test `X-Forwarded-For` chain, client IP và `Host`/scheme/port đúng qua toàn bộ đường đi.

Không lấy giá trị `%{X-Forwarded-For}i` trong access log làm **client IP đã xác minh**; đó chỉ là chuỗi header request nếu không có trust processing. IP dùng cho audit/rate limiting/security phải tuân cùng trust chain.

### 18.2. Redirect/cookie sau proxy

Sai scheme/host thường biểu hiện bằng:

- Redirect từ `https://...` sang `http://internal-ip:8080`.
- OAuth/OIDC callback URL sai public hostname.
- Browser báo cookie `Secure` không được gửi/đăng nhập vòng lặp.
- Link đến trang lỗi hoặc assets bị thiếu `/catalog` hoặc bị lặp prefix.
- CORS/preflight failures sau khi chuyển domain/port.

Để sửa, xác định ai **terminate TLS**, ai rewrite URL, ai đặt forwarded headers, và Boot/Tomcat xử lý chúng ở đâu. Không “sửa nhanh” bằng cách hardcode public host/scheme ở mọi Controller hay bỏ kiểm tra TLS certificate.

## 19. TLS trên Tomcat và port public là hai câu chuyện

~~~text
Phương án A:
Browser HTTPS:443 -> Proxy TLS termination -> Tomcat HTTP:8080 private

Phương án B:
Browser HTTPS:8443 -> Tomcat HTTPS Connector:8443 trực tiếp
~~~

Với Tomcat nhận HTTPS thật, Spring Boot có `server.ssl.*` hoặc **SSL bundles**. Ví dụ chỉ minh họa cách tham chiếu đến bundle đã được tạo/kiểm soát riêng:

~~~yaml
server:
  port: 8443
  ssl:
    bundle: web-tls
~~~

`web-tls` phải tồn tại và trỏ đến certificate/private key đúng. Một dòng `server.ssl.bundle` không tự tạo certificate; cấu hình TLS phải được kiểm tra bằng HTTPS client xác minh hostname/CA/certificate. Khi dùng SSL bundle, không trộn với các thuộc tính keystore/PEM discrete dưới `server.ssl` theo cách không được Boot hỗ trợ.

### 19.1. Bind loopback không tự mã hóa lưu lượng

`server.address=127.0.0.1` giới hạn interface lắng nghe nhưng **không** mã hóa payload HTTP; giữa proxy và Tomcat ở khác host cần đánh giá TLS nội bộ, mTLS, private network hoặc VPN theo trust requirements. Nếu `server.port=8443` mà không bật SSL, port vẫn có thể là **HTTP plaintext** trên số 8443. Port là một con số, không phải bằng chứng TLS đã hoạt động.

## 20. Docker và Kubernetes: bind address bên trong container

Một lỗi phổ biến: ứng dụng chạy được khi gọi `curl localhost` **bên trong container**, nhưng Docker `-p` hoặc Kubernetes Service báo `Connection refused`. Nguyên nhân có thể là Spring Boot chỉ bind `127.0.0.1` **của container**, trong khi NAT/Pod networking truy cập thông qua địa chỉ interface khác.

### 20.1. Docker local lab

Ví dụ image `catalog-lab:local` đã được build hợp lệ:

~~~bash
docker run --rm \
  -p 127.0.0.1:8080:8080 \
  -e HTTP_BIND_ADDRESS=0.0.0.0 \
  -e HTTP_PORT=8080 \
  catalog-lab:local
~~~

Trong ví dụ này:

- `HTTP_BIND_ADDRESS` là tên biến do `application.yml` mẫu sử dụng; Boot bind lên mọi IPv4 interface **bên trong container**.
- `-p 127.0.0.1:8080:8080` của Docker publish **chỉ trên loopback host** (nếu runtime/network mode hỗ trợ và được cấu hình đúng).
- Hai lựa chọn có ý nghĩa **khác nhau**, không hề mâu thuẫn.
- Nếu đổi Docker publish thành `-p 8080:8080`, trên nhiều host cấu hình port có thể mở ra nhiều interfaces: phải có firewall/policy tương ứng.

Đừng khẳng định một cổng chỉ nghe localhost bên trong container sẽ được truy cập từ Docker host nhờ `-p`. Test **cả** `curl` bên trong container và từ vị trí thực của health checker/proxy/client.

### 20.2. Kubernetes Deployment/Service

Ví dụ **fragment** của container trong Deployment (không phải toàn bộ manifest):

~~~yaml
containers:
  - name: catalog
    image: registry.internal.example/catalog:1.0.0
    ports:
      - name: http
        containerPort: 8080
    env:
      - name: HTTP_BIND_ADDRESS
        value: "0.0.0.0"
      - name: HTTP_PORT
        value: "8080"
    readinessProbe:
      httpGet:
        path: /catalog/hello
        port: http
      initialDelaySeconds: 5
      periodSeconds: 10
~~~

Đây chỉ là **readiness demo** dùng `/catalog/hello`. Production cần endpoint kiểm tra readiness được thiết kế riêng, không gọi query DB nặng, không tạo session và không trả 200 khi node đang drain. `containerPort` là metadata về port container; nó **không tự đổi `server.port`** và cũng không tự cho phép Ingress/Service kết nối nếu `targetPort`, firewall hoặc bind address sai.

**Khác nhau giữa ba mạng:**

~~~text
Tomcat trong Pod:      0.0.0.0:8080  (listen trong namespace Pod)
Kubernetes Service:    ClusterIP:80 -> PodIP:8080
Ingress/LB ngoài:      HTTPS:443 -> Service
~~~

`server.port=8080` không phải port public 443. Nếu đổi container port thành 9090 mà Service vẫn trỏ `targetPort=8080`, Pod có thể báo Running nhưng request từ client lỗi. Nếu health probe gọi `/actuator/health` trong khi Actuator thực ở `/catalog/actuator/health` hoặc cổng quản trị 9001, readiness sẽ fail dù Controller vẫn chạy.

### 20.3. Multi-container Pod và loopback

Các containers trong cùng Pod chia sẻ network namespace, nên sidecar có thể gọi loopback của Pod. Nếu `management.server.address=127.0.0.1` và `management.server.port=9001`, sidecar trong Pod có thể đọc metrics/health, nhưng một probe từ node/network khác tới **PodIP:9001** có thể không kết nối được. Chọn cách đặt probe theo network semantics thật, không bỏ ràng buộc bind chỉ để làm xanh dashboard.

## 21. Deploy WAR vào Tomcat standalone khác chạy Embedded JAR

Spring Boot có thể được đóng gói thành **executable JAR** (Embedded Tomcat) hoặc **WAR** triển khai vào một Tomcat standalone tương thích. Các properties mạng/context không có cùng thẩm quyền trong hai mô hình.

| Cấu hình | Executable JAR / Embedded Tomcat | WAR trong external Tomcat |
|---|---|---|
| `server.port` | Boot cấu hình listening port của Embedded Connector | **External Tomcat `server.xml`** kiểm soát cổng thực |
| `server.address` | Boot kiểm soát bind address của Embedded Connector | External Tomcat Connector/OS config quyết định |
| `server.servlet.context-path` | Boot đặt context path của embedded app | Thường do WAR name/Context descriptor/Host deploy xác định |
| Error pages | Boot có thể đăng ký error page ở embedded server | Có thể dùng error page filter/forward, chịu giới hạn Servlet response commit |
| TLS/Connector | Boot config hoặc framework customizer | Tomcat server config, proxy và external ops |

Ví dụ một WAR tên `catalog.war` thường được deploy dưới Context `/catalog` nếu Host auto-deploy theo quy tắc thông thường; `ROOT.war` có thể là root Context. Nhưng Context có thể được định nghĩa bằng descriptor và external Tomcat có policy riêng. Không sửa `server.servlet.context-path` trong WAR rồi kỳ vọng thay được mọi Context path do external container quản lý.

**Điểm kiểm tra:** khi một app vừa chạy JAR dưới `/catalog` vừa được deploy WAR dưới `/catalog`, đừng thấy URL giống nhau mà nghĩ quyền điều khiển port/Context/error handling giống nhau. Tài liệu/hợp đồng triển khai phải ghi rõ **ai sở hữu Tomcat container** và nguồn cấu hình có hiệu lực.

## 22. Observability: biết chính xác lỗi ở port/path nào

Để điều tra nhanh, cần các trường có thể nối client → proxy → Tomcat → MVC:

- Public URL (scheme/host/path), backend node, listening port và context path thực.
- HTTP method, response status, latency, trace/request ID đã kiểm soát.
- Proxy upstream connect/read status, retry count, upstream host.
- Tomcat access log/Connector request counts và lỗi parsing/connection.
- Spring MVC Controller route hoặc exception category, không chỉ message.
- Artifact version, Spring Boot/Tomcat version, active profile và lúc khởi động.
- Số request lỗi theo status/route, không chỉ số lần `/error` được gọi.

### 22.1. Access log Tomcat trong Spring Boot

Ví dụ cho Boot 4 chạy embedded Tomcat 11:

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      pattern: "%a %t %m %U %s %B %{ms}T"
~~~

`%{ms}T` là elapsed time tính theo **mili giây** trên Tomcat 10.1/11; khác việc copy `%D` từ tài liệu Tomcat 9 (ở Tomcat 9 `%D` dùng mili giây, còn Tomcat 10.1/11 dùng micro giây). Mẫu trên cố ý không ghi query string, cookie hoặc Authorization header. Tuy nhiên `%U` vẫn có thể chứa dữ liệu nhạy cảm nếu ứng dụng đặt token/user ID trong URL path; cân nhắc masking/retention.

Tomcat AccessLogValve không tự dùng logger ứng dụng để ghi file; trong container, phải bảo đảm platform thu gom **file access log** chứ không chỉ đọc stdout. Nếu proxy chặn request trước Tomcat, nó sẽ **không có** dòng Tomcat access log tương ứng.

### 22.2. Errors trong metrics khác access logs

- `spring.mvc`/HTTP server observations có thể thống kê request đã xử lý bởi app; không chắc thấy TCP handshake failures.
- Tomcat Connector có counter riêng, ví dụ MBeans `Catalina:type=GlobalRequestProcessor,*`.
- Reverse proxy có 502/504 ngay cả khi Tomcat không trả status 502/504.
- Một exception đã được `@ControllerAdvice` xử lý có thể cần thêm instrumentation phù hợp để metric nhận diện exception như kỳ vọng.

Sau khi đổi context path, lưu cả **route template** và **public path**. Tránh gắn raw URL/user ID làm high-cardinality metric label hoặc để lộ PII trong logs.

## 23. Smoke tests: xác minh cả đường thành công và đường lỗi

Với project lab ở `127.0.0.1:8080`, Context `/catalog`:

~~~bash
# 200 + JSON từ Controller.
curl --silent --show-error --include \
  http://127.0.0.1:8080/catalog/hello

# 200 + JSON từ item 42.
curl --silent --show-error --include \
  http://127.0.0.1:8080/catalog/items/42

# 404 từ domain exception, body dạng ProblemDetail.
curl --silent --show-error --include \
  -H 'Accept: application/json' \
  http://127.0.0.1:8080/catalog/items/99

# 404 từ URL chưa đăng ký trong Context.
curl --silent --show-error --include \
  -H 'Accept: text/html' \
  http://127.0.0.1:8080/catalog/not-found

# 404 vì thiếu context path.
curl --silent --show-error --include \
  http://127.0.0.1:8080/hello

# 405 khi controller chỉ hỗ trợ GET.
curl --silent --show-error --include -X POST \
  http://127.0.0.1:8080/catalog/hello
~~~

**Kiểm thử phải xác minh status**, `Content-Type`, dữ liệu công khai an toàn và consistency, không chỉ thấy một body có chữ “error”. Với custom HTML, dùng `Accept: text/html`; với JSON, dùng `Accept: application/json`. Không kỳ vọng JSON mặc định trùng chính xác với `ProblemDetail` tự viết nếu chưa chuẩn hóa toàn bộ error contract.

### 23.1. Test port/address

1. Đổi `HTTP_PORT=0` trong **lab test**, lấy port động từ Spring Boot runtime/log và gọi đúng port đó.
2. Thử port đã bị process khác bind; xác minh startup fail với `BindException` và supervisor không báo ready.
3. Bind `127.0.0.1` rồi gọi từ network namespace khác; dự kiến không kết nối được.
4. Bind `0.0.0.0` trong container lab đã có firewall/publish giới hạn; thử từ Docker host hoặc Pod network.
5. Đổi context path thành `/inventory` và xác minh URL cũ `/catalog/hello` không còn mapping.
6. Nếu Actuator được bật, kiểm tra endpoint same port vs separate management port theo ma trận mục 9.

### 23.2. Test qua reverse proxy

1. Gọi **public HTTPS URL**, xác minh response đúng và không lộ internal host/port trong `Location`.
2. Kiểm tra proxy có giữ `/catalog` hay strip prefix, backend Context có khớp không.
3. Gửi request với forwarded headers giả mạo **chỉ trong staging được phép**, xác minh edge proxy loại/ghi đè.
4. Nếu trả 502/504, xem proxy logs trước; không mong Boot `/error` tự hiển thị trang 502 của LB.
5. Kiểm tra TLS certificate thực, cookie `Secure`/redirects và chính sách HSTS phù hợp.
6. Test route 404 và 500 trong lab, xác nhận trang lỗi không gửi stack trace/secrets.

## 24. Bảng troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/giải quyết |
|---|---|---|
| `Connection refused` vào `:8080` | Port khác, process chưa start, bind loopback, wrong namespace | Xem startup logs, `ss -ltnp`, `server.port/address` có hiệu lực |
| `BindException: Address already in use` | Cổng đang bị process khác chiếm | Chọn port khác, không kill nhầm process; dùng port 0 trong test |
| Boot log started nhưng LB báo 502 | Bind loopback trong container, Service targetPort sai, firewall | Check PodIP/backend IP và network policy |
| `/hello` trả 404 nhưng `/catalog/hello` chạy | Có context path `/catalog` | Sửa client URL/proxy path; không đổi Controller tùy tiện |
| `/catalog/catalog/hello` mới chạy | Vừa đặt context path vừa hardcode prefix trong Controller | Xóa mapping prefix bị lặp |
| Sau Nginx có 404 hàng loạt | Proxy strip `/catalog` nhưng Boot vẫn đòi context path | Chọn một mô hình rewrite rõ ràng |
| 404 chỉ xảy ra trên WAR external | Context do external Tomcat quản lý khác embedded | Kiểm tra WAR/context descriptor/Host config |
| Swagger/assets/link lỗi sau đổi prefix | Hardcode absolute asset URLs hoặc OAuth callbacks cũ | Test public URLs, link generation và base path |
| Boot 4 vẫn dùng error behavior mặc định dù đổi `server.error.*` | Sai property prefix của Boot 3 | Chuyển sang `spring.web.error.*` |
| Boot 3 không nhận `spring.web.error.*` | Dùng tài liệu Boot 4 cho Boot 3 | Dùng `server.error.*` trên Boot 3 |
| 404 HTML custom không xuất hiện | File sai static location, Accept JSON, Security/filter chặn, lỗi ở proxy | Kiểm tra `public/error/404.html` và request stage |
| Client thấy stack trace/message | Đã bật include-message/stacktrace hoặc Controller trả exception raw | Đặt `never`, thay bằng message công khai, kiểm tra logs |
| Disable whitelabel nhưng xuất hiện Tomcat HTML | Không có error view thay thế | Thêm `error/404.html`/`5xx.html` hoặc view `error` |
| 502/504 không vào `/error` | Proxy tạo response trước Spring Boot | Xử lý phía proxy/upstream, quan sát network |
| 400 không có JSON như advice | Tomcat parser từ chối trước DispatcherServlet | Kiểm tra protocol/header limits và access/error logs |
| OAuth redirect sang `http://:8080` | Chưa xử lý forwarded scheme/host/port hoặc proxy không sanitize | Cấu hình trust chain và URL public |
| `/catalog/actuator/health` 404 | Actuator chưa thêm/enabled hoặc management dùng port riêng | Kiểm tra dependency, management server port/base path |
| Actuator chỉ truy cập từ sidecar | `management.server.address=127.0.0.1` | Kiểm tra network namespace và probe location |
| Cùng URL nhận 401/403 thay vì 404 | Spring Security chặn trước MVC/error | Kiểm tra filter chain/auth policy, không vô hiệu security để sửa URL |
| Test `server.port=0` cố gọi 8080 | Đang dùng ephemeral port | Lấy actual local port sau start |
| Error response trả HTTP 200 | Advice/Controller tự trả body nhưng không đặt status | Trả đúng `ResponseEntity.status`/`@ResponseStatus` |

### 24.1. Trình tự điều tra không đoán mò

1. Ghi chính xác **public URL** (scheme, Host, port, path), status và thời điểm UTC.
2. Xác định response từ proxy hay Tomcat: response headers, proxy access/error logs, upstream status.
3. Xem Pod/VM/process đang listen địa chỉ/cổng nào, `server.port/address` đã bind thực tế.
4. Xác định `server.servlet.context-path` và `spring.mvc.servlet.path` có đang áp dụng không.
5. Tính ra URL controller thực, không tự đoán từ tên `@RestController`.
6. Nếu lỗi 404, đối chiếu no-context, wrong-prefix, no-mapping, static resource và security paths.
7. Nếu lỗi JSON/HTML, kiểm tra `Accept`, custom error resources, `@ControllerAdvice` và Boot major version.
8. Nếu qua proxy, kiểm tra URI rewrite, forwarded headers, TLS termination và cookie/redirects.
9. Nếu Actuator lỗi, tách management port/base path/exposure khỏi main server.
10. Sau sửa, test 200, 404, 405, 500 (trong lab), readiness, log/metrics và rollback path.

## 25. Bài thực hành tổng hợp: thay port, path, bind và trang lỗi

**Môi trường:** JDK 17+, Maven phù hợp, Spring Boot 4.2.x lab, không đụng production. Mỗi lần thay đổi chỉ trong project thực hành, không chỉnh các file cấu hình vận hành của đội khác.

### Pha A — xác minh đường đi cơ bản

1. Tạo project Maven và Java class ở mục 3, thêm `application.yml` đã nêu.
2. Chạy `mvn spring-boot:run`, xác minh Tomcat thực sự listen `127.0.0.1:8080`.
3. Gọi `/catalog/hello`, `/catalog/items/42` và `/catalog/items/99`.
4. Ghi lại status, `Content-Type`, JSON/body và dữ liệu không nên lộ.
5. Gọi `/hello`, giải thích vì sao không có Context ở đường này.
6. Gọi `POST /catalog/hello`, phân biệt lỗi method 405 với lỗi mapping 404.

### Pha B — thay port và context path

1. Chạy với `--server.port=9090 --server.servlet.context-path=/inventory`.
2. Kiểm tra `/inventory/hello` hoạt động, URL cũ `/catalog/hello` không còn đúng.
3. Đặt `server.port=0` trong một **lần chạy test riêng**, lấy actual port từ startup/runtime.
4. Đặt `server.address=127.0.0.1`, thử kết nối từ máy hoặc container khác để thấy giới hạn network.
5. Trong Docker lab có publish port kiểm soát, override bind thành `0.0.0.0` và xác minh từ Docker host.
6. Ghi rõ ba đầu vào khác nhau: public port, backend port và servlet context path.

### Pha C — trang lỗi và Content Negotiation

1. Tạo `src/main/resources/public/error/404.html` như mục 13.
2. Gửi request tới đường không tồn tại với `Accept: text/html` rồi `Accept: application/json`.
3. So sánh với lỗi domain `/items/99` do `@RestControllerAdvice` trả.
4. Đổi `spring.web.error.whitelabel.enabled=false` sau khi đã có custom page; quan sát sự khác biệt.
5. Thử `spring.web.error.path=/failure` trong lab, test một request thực sự gây error dispatch.
6. Kiểm tra response không chứa stack trace, SQL URL, session ID hay internal host.
7. Nếu có proxy lab, thử làm backend không sẵn sàng để tạo 502/504; xác nhận **proxy** trả error chứ không phải Spring Boot.
8. Khôi phục config gốc, giữ bảng kết quả trước/sau.

### 25.1. Bảng học viên cần điền

| Tình huống | URL gọi | HTTP status thực tế | Component tạo response | Nguyên nhân/giải thích |
|---|---|---|---|---|
| GET thành công | `/catalog/hello` | ... | MVC Controller | ... |
| Context bị thiếu | `/hello` | ... | Tomcat/Context mapping | ... |
| Item không tồn tại | `/catalog/items/99` | ... | Advice/ProblemDetail | ... |
| Không có route | `/catalog/nope` | ... | MVC/error handling | ... |
| POST vào GET-only | `/catalog/hello` | ... | Spring MVC | ... |
| Port 9090 | `:9090/inventory/hello` | ... | Connector/MVC | ... |
| Bind loopback, gọi từ pod khác | PodIP:8080 | ... | Network/TCP | ... |
| Proxy backend lỗi | Public URL | ... | Proxy/LB | ... |

Mục tiêu là **giải thích được lỗi xảy ra ở tầng nào**, không phải chỉ sửa đến khi mọi đường dẫn đều trả 200.

## 26. Checklist production

- [ ] Xác định app là **Spring MVC/Servlet trên Embedded Tomcat**, không nhầm với WebFlux/Netty hoặc external WAR.
- [ ] Ghi Spring Boot, Java, Tomcat/Servlet versions; biết Boot 4 dùng `spring.web.error.*` và starter `webmvc`.
- [ ] `server.port` khớp service discovery, containerPort, Service targetPort và LB backend config.
- [ ] `server.address` bind đúng network interface; không để cổng nội bộ public ngoài ý muốn.
- [ ] Cổng/quy tắc firewall/network policy đã được kiểm tra từ network namespace của client/probe thực tế.
- [ ] `server.servlet.context-path` khớp public URL contract, Controller mappings, assets, login redirects và OAuth callbacks.
- [ ] Không đồng thời thêm prefix trong `@RequestMapping` và context path một cách vô ý.
- [ ] Nếu dùng `spring.mvc.servlet.path`, đã kiểm thử tương thích path matching và static/error routes.
- [ ] Có thiết kế proxy **giữ hoặc strip prefix** rõ ràng; không dựa vào `X-Forwarded-Prefix` để chữa rewrite sai.
- [ ] Trust chain của `Forwarded`/`X-Forwarded-*` có nguồn tin cậy, edge sanitize headers và network ACL.
- [ ] SSL/TLS public được cấu hình thực và kiểm tra certificate/hostname; `server.port=443` không được coi là TLS.
- [ ] Actuator path/port/address được tính riêng, đúng với health probes, không expose endpoint nguy hiểm.
- [ ] Nếu management bind loopback, đã kiểm tra probe/sidecar có thể truy cập từ network namespace phù hợp.
- [ ] 404 HTML custom đặt đúng `public/error/404.html` hoặc template `error/404`, có test `Accept: text/html`.
- [ ] API errors có schema rõ, giữ đúng status và không lộ exception/stack trace/credentials.
- [ ] `spring.web.error.include-message` và `include-stacktrace` giữ nguyên `never` trừ trường hợp debug có kiểm soát.
- [ ] Không coi `spring.web.error.whitelabel.enabled=false` là thay thế cho custom error handling.
- [ ] Đã test 400 parser, 401/403 security, 404 routing, 405 method, 500 app, 502/504 proxy theo đúng tầng.
- [ ] Nếu có ErrorPageRegistrar/Filter, `ERROR` dispatcher và response-committed behavior được kiểm thử.
- [ ] Có startup/readiness/termination/drain policy khi đổi port, context path hoặc backend route.
- [ ] Access/proxy/application logs và metrics được nối bằng timestamp/request ID an toàn; không ghi raw cookie/token.
- [ ] Config cuối được xác minh trên **instance thật**; không chỉ dựa vào một `application.yml` khi có env/CLI/profiles.
- [ ] Có smoke tests cho cả localhost, network nội bộ và public HTTPS URL trước khi rollout hết fleet.
- [ ] Có canary, rollback và người chịu trách nhiệm với mọi thay đổi URL/network/error contract.

## 27. Những ngộ nhận cần tránh

- **“Đổi `server.port` là đổi public port.”** Sai nếu có reverse proxy/LB: public port thường do edge quyết định.
- **“`server.address=0.0.0.0` là địa chỉ client phải gọi.”** Sai: đó là wildcard bind, client dùng IP/hostname thực.
- **“`127.0.0.1` trong Docker nghĩa là Docker host.”** Sai: loopback thuộc network namespace của container.
- **“Context path là một phần `@GetMapping`.”** Sai: container context prefix và MVC route là hai cấp khác nhau.
- **“`spring.mvc.servlet.path` thay thế `server.servlet.context-path` hoàn toàn.”** Sai: nó điều khiển mapping của DispatcherServlet.
- **“Boot 4 dùng `server.error.include-stacktrace` như Boot 3.”** Sai: Boot 4 dùng `spring.web.error.include-stacktrace`.
- **“Tắt whitelabel là mọi lỗi hết lộ dữ liệu.”** Sai: còn error JSON, custom advice và proxy response.
- **“Đặt `error/404.html` bắt được lỗi 404 ở mọi nơi.”** Sai: proxy, Tomcat parser và các dispatcher/filter có phạm vi khác nhau.
- **“Status 404 luôn là lỗi ứng dụng.”** Sai: có thể route cũ, bot, proxy path rewrite hoặc trạng thái auth ẩn tài nguyên.
- **“Trang lỗi có thể thay response đã gửi một nửa.”** Sai: response committed không thể đổi headers/status đã phát.
- **“Đặt cổng 8443 là bật HTTPS.”** Sai: cần TLS config/certificate thật.
- **“`X-Forwarded-For` là IP người dùng đáng tin.”** Sai nếu chưa có proxy trust processing.
- **“Actuator luôn ở `/actuator/health` trên main port.”** Sai khi có context path hoặc management port riêng.
- **“`server.port=-1` đồng nghĩa không có app context.”** Sai: khác `web-application-type=none`.
- **“External WAR đọc `server.port` để đổi port Tomcat standalone.”** Sai: external Tomcat Connector quyết định.
- **“Chạy `mvn spring-boot:run` thành công là production ready.”** Sai: còn TLS, access controls, readiness, performance, audit và deploy strategy.

## 28. Tổng kết

- **`server.port`** chọn cổng lắng nghe của Embedded Tomcat; **`server.address`** chọn interface bind; **`server.servlet.context-path`** chọn tiền tố URL của web application. Chúng giải quyết **ba câu hỏi khác nhau**.
- Controller `@GetMapping("/hello")` trong Context `/catalog` thường có backend URL `/catalog/hello`; public URL có thể có scheme/host/port khác do reverse proxy quyết định.
- Với Spring MVC, cần phân biệt Context path với `spring.mvc.servlet.path` và với `management.endpoints.web.base-path` của Actuator.
- Boot 4 dùng `spring.web.error.*`; Boot 3.5 dùng `server.error.*`. Cấu hình lỗi phải đọc theo **major version**, không sao chép máy móc.
- Custom error pages theo `public/error/404.html` giúp trải nghiệm trình duyệt; `@RestControllerAdvice`/`ProblemDetail` giúp API có schema rõ, nhưng không kiểm soát mọi lỗi parser/proxy/security.
- Reverse proxy phải có mô hình rewrite prefix nhất quán, forwarded headers được sanitize và trusted proxies được hạn chế.
- Trong Docker/Kubernetes, bind loopback bên trong container khác với host publish/Service networking; test từ **điểm nhìn thực của client**.
- Chạy Boot dưới dạng executable JAR/Embedded Tomcat khác deploy WAR vào external Tomcat ở nguồn điều khiển Connector, context path và error handling.
- Giữ đúng HTTP status, không gửi stack trace/secrets ra client, test cả 200 và lỗi, và luôn xác minh tình trạng thực qua socket, logs, proxy và health metrics.

## Tài liệu tham khảo

- [Spring Boot 4 — Servlet Web Applications: Embedded Servlet Container, Error Handling, Custom Error Pages](https://docs.spring.io/spring-boot/4.0/reference/web/servlet.html)
- [Spring Boot 4 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/index.html)
- [Spring Boot 4 — Embedded Web Servers How-To](https://docs.spring.io/spring-boot/4.0/how-to/webserver.html)
- [Spring Boot — Actuator: Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot 4 — Developing Your First Application](https://docs.spring.io/spring-boot/4.0/tutorial/first-application/index.html)
- [Spring Boot 4 — System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)
- [Spring Boot 3.5 — Common Application Properties (server.error.*)](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html)
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)

Khi vận hành Spring Boot với Embedded Tomcat, **đường dẫn chính xác và ranh giới mạng chính xác là một phần của tính đúng đắn và bảo mật**. Biết phân biệt cổng, địa chỉ bind, servlet context, MVC route, proxy public URL và tầng tạo trang lỗi giúp sửa 404/502/504 dựa trên bằng chứng, không “chữa” bằng cách mở cổng, xóa context path hoặc phơi thông tin lỗi ra Internet.
