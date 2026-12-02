# Spring Session và chia sẻ phiên giữa nhiều ứng dụng

## Mục tiêu và phạm vi

Trong chương **Spring Data Redis**, bài này trình bày cách dùng Redis làm nơi lưu phiên HTTP với Spring Session, sau đó đánh giá những điều kiện cần để phiên được sử dụng qua nhiều instance hoặc nhiều ứng dụng Java.

Sau bài học, bạn có thể:

- Mô tả đường đi từ cookie trình duyệt tới session repository trong Redis.
- Cấu hình một ứng dụng Servlet để các instance đọc chung phiên.
- Phân biệt chia sẻ kho session, chia sẻ cookie và chia sẻ đăng nhập.
- Thiết kế namespace, hợp đồng attribute và serializer tương thích.
- Giải thích timeout, TTL, save mode, flush mode và race giữa các request.
- Kiểm chứng logout, triển khai cuốn chiếu và lỗi Redis bằng một kế hoạch thử cụ thể.

Ví dụ lấy **Spring Boot 3.5.x, Spring Session 3.5.x, Spring Data Redis 3.5.x và Java 17 trở lên** làm mốc API. Đây là phạm vi minh họa, không phải khẳng định về phiên bản mới nhất. Phần code dùng ứng dụng Servlet với `HttpSession`; ứng dụng WebFlux dùng `WebSession` và repository reactive tương ứng, không sao chép nguyên cấu hình Servlet sang đó.

## 1. Session không còn gắn với bộ nhớ một JVM

### 1.1. Vấn đề khi lưu phiên cục bộ

Giả sử người dùng đi qua load balancer tới hai instance A và B:

```text
request 1 -> A: tạo session, lưu theme=dark trong RAM A
request 2 -> B: có cookie nhưng RAM B không có phiên đó
```

Sticky session có thể giảm việc đổi instance trong điều kiện bình thường. Nó không tự sao chép dữ liệu sang B khi A dừng, cũng không giải quyết việc chuyển traffic trong triển khai hoặc lỗi node.

Với Spring Session, repository là nơi giữ phiên bên ngoài JVM. Trong cấu hình Redis, filter của Spring Session thay implementation `HttpSession` mà mã ứng dụng tương tác, thay vì yêu cầu mỗi service tự viết GET/SET session. Xem [Spring Session với Spring Boot](https://docs.spring.io/spring-session/reference/3.5/guides/boot-redis.html).

```mermaid
sequenceDiagram
    participant Browser as Trình duyệt
    participant A as Instance A
    participant R as Redis session repository
    participant B as Instance B
    Browser->>A: Request chưa có session cookie
    A->>R: Lưu session và attribute
    A-->>Browser: Set-Cookie chứa định danh phiên
    Browser->>B: Request có cùng cookie
    B->>R: Tìm session theo định danh
    R-->>B: Dữ liệu phiên
    B-->>Browser: Response sử dụng cùng trạng thái phiên
```

Cookie thường mang định danh phiên, không chứa toàn bộ object Java. Base64 hoặc cách biểu diễn cookie không phải mã hóa bảo mật. Redis giữ dữ liệu phiên theo repository; việc trình duyệt gửi đúng cookie và ứng dụng đọc đúng kho là hai điều kiện riêng.

### 1.2. Spring Session không tự xác thực người dùng

Lưu `theme=dark` là lưu một preference, không chứng minh người dùng đã đăng nhập. Spring Security có cơ chế authentication và security context riêng; Spring Session có thể cung cấp nơi lưu phiên cho luồng đó.

Nếu tự viết filter/controller đăng nhập, phải tuân theo cơ chế lưu `SecurityContext` và các chiến lược session tương ứng. Chỉ ghi một attribute `userId` rồi mặc định mọi ứng dụng tin nó là một thiết kế xác thực khác, cần được đánh giá đầy đủ. Xem [Spring Security session management 6.5](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/session-management.html).

## 2. Ba phạm vi chia sẻ cần tách rõ

| Phạm vi | Đặc điểm | Độ gắn kết cần quản lý |
|---|---|---|
| Nhiều instance cùng ứng dụng | Cùng chức năng, thường cùng schema/phiên bản tương thích | Routing, kho chung, rollout và đồng thời |
| Nhiều ứng dụng cùng chia một session | Cùng đọc/ghi một tập attribute và có thể cùng tin trạng thái đăng nhập | Cookie, serializer, class, namespace, timeout và ranh giới tin cậy |
| Đăng nhập một lần giữa các ứng dụng | Người dùng xác thực qua một hệ thống danh tính chung | Giao thức xác thực, phiên riêng của từng ứng dụng, logout và quyền |

Trường hợp đầu là mục tiêu phổ biến của distributed session. Trường hợp thứ hai cần hợp đồng chặt hơn: một ứng dụng có thể thay đổi dữ liệu mà ứng dụng khác dùng để ra quyết định.

Nếu yêu cầu thực là SSO giữa các ứng dụng độc lập, có thể đánh giá cơ chế danh tính như OpenID Connect thay vì bắt chúng chia toàn bộ object session. Mỗi ứng dụng có thể duy trì phiên riêng mà người dùng vẫn đi qua một hệ thống đăng nhập chung. Đây là một hướng kiến trúc, không phải tính năng được tự bật chỉ bằng Redis; xem [Spring Security OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/login/core.html).

Không chia session qua các môi trường dev, staging và production chỉ vì chúng đều truy cập được cùng cụm Redis. Namespace và credentials cần phản ánh phạm vi dữ liệu được phép dùng chung.

## 3. Khởi đầu bằng Spring Boot

### 3.1. Dependencies

Trong dự án đã có parent/BOM Boot 3.5.x:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>
</dependencies>
```

Giữ các phiên bản theo bộ dependency của Boot. Không tự ghép các phiên bản Spring Session, Spring Data và driver từ những ví dụ thuộc các thế hệ khác nhau.

Boot có auto-configuration cho Spring Session. Trong một ứng dụng Servlet phù hợp, không cần thêm `@EnableRedisHttpSession` chỉ để lặp lại cấu hình tự động. Nếu chủ động dùng annotation cấu hình thủ công, auto-configuration tương ứng có thể lùi lại; khi đó phải hiểu nguồn cấu hình nào có hiệu lực. Xem [Spring Boot Spring Session 3.5](https://docs.spring.io/spring-boot/3.5/reference/web/spring-session.html).

### 3.2. Cấu hình local cho hai instance

```yaml
spring:
  application:
    name: session-demo
  data:
    redis:
      host: 127.0.0.1
      port: 6379
      database: 0
      connect-timeout: 500ms
      timeout: 1s
  session:
    timeout: 30m
    redis:
      namespace: learning:session-demo:v1
      repository-type: default
      flush-mode: on-save
      save-mode: on-set-attribute

server:
  port: ${APP_PORT:8080}

app:
  instance: ${APP_INSTANCE:A}
```

Hai instance dùng cùng endpoint/database, namespace và hợp đồng session; chỉ port và nhãn instance khác nhau. Các giá trị timeout kết nối/lệnh chỉ minh họa, không phải giới hạn phù hợp cho mọi môi trường.

`spring.session.timeout` là cấu hình thời gian phiên trong Boot. Nếu không đặt, cấu hình Servlet có cơ chế fallback sang `server.servlet.session.timeout` theo tài liệu. Không để mỗi ứng dụng vô tình áp dụng một policy khác nhau cho cùng phiên. Các lựa chọn repository, namespace, flush/save được liệt kê tại [Boot properties 3.5](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

Cấu hình Redis thật cần TLS, ACL, credentials và topology tương ứng. Một session store là thành phần phục vụ request, nên phải có ngân sách tài nguyên và mục tiêu phục hồi rõ ràng.

## 4. Ví dụ chia một preference giữa A và B

Ví dụ chỉ giữ một chuỗi theme. Nó không triển khai login hoặc phân quyền và không trả session ID ra response.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.Map;
import java.util.Set;

@RestController
@RequestMapping("/session-demo")
public class SessionDemoController {
    private static final String THEME = "demo.ui.theme";
    private final String instance;

    public SessionDemoController(@Value("${app.instance:A}") String instance) {
        this.instance = instance;
    }

    @PostMapping("/theme")
    public Map<String, Object> setTheme(
            HttpServletRequest request,
            @RequestParam String theme) {
        if (!Set.of("light", "dark").contains(theme)) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Unsupported theme");
        }
        HttpSession session = request.getSession(true);
        session.setAttribute(THEME, theme);
        return Map.of("instance", instance, "theme", theme);
    }

    @GetMapping
    public Map<String, Object> read(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return Map.of("instance", instance, "present", false);
        }
        Object stored = session.getAttribute(THEME);
        String theme = stored instanceof String text ? text : "light";
        return Map.of("instance", instance, "present", true, "theme", theme);
    }

    @PostMapping("/invalidate")
    public Map<String, Object> invalidate(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return Map.of("instance", instance, "invalidated", true);
    }
}
```

`getSession(false)` tránh tạo phiên mới chỉ vì một request đọc hoặc thao tác invalidate không có phiên. Tránh lấy `HttpSession` theo cách luôn tạo mới trong endpoint health/public nếu không cần, vì có thể sinh nhiều session và cookie không có ích.

Nếu ứng dụng đã dùng Spring Security, các POST cần tuân theo cấu hình xác thực và CSRF của ứng dụng. Không tắt CSRF chỉ để ví dụ chạy qua được; xem [CSRF protection 6.5](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html).

### Kiểm tra theo trình tự

1. Khởi động A trên 8080, B trên 8081 với cùng Redis/namespace và nhãn instance khác nhau.
2. Dùng một browser profile hoặc cùng cookie jar, POST theme `dark` tới A, chờ response hoàn tất.
3. Gửi GET tới B. Kỳ vọng response ghi `instance=B`, `present=true`, `theme=dark`.
4. Dừng A rồi đọc lại ở B. Kết quả vẫn có thể dùng phiên đã lưu nếu Redis còn dữ liệu và phiên còn hiệu lực.
5. Invalidate ở B, sau đó đọc ở A khi A được khởi động lại. Không có request đang bay hoặc race khác, phiên cũ không còn được sử dụng.

Các bước dùng cùng browser identity. Một cửa sổ ẩn danh mới không có cookie cũ nên không phải phép thử “B có đọc được session của A không”.

Cookie không được phân vùng theo port như server socket. Trong thử nghiệm localhost, hai ứng dụng khác port có thể cùng nhận một cookie phù hợp host/path; phải tránh vô tình xung đột các demo khác. Quy tắc cookie domain/path và giới hạn port được nêu tại [RFC 6265](https://www.rfc-editor.org/rfc/rfc6265.html).

## 5. Cookie và namespace là hai cổng độc lập

### 5.1. Ma trận thường gặp

| Cookie được gửi tới B? | B dùng cùng kho/namespace? | Kết quả có thể xảy ra |
|---|---|---|
| Không | Có | B không biết định danh phiên cũ; có thể tạo phiên mới |
| Có | Không | B nhận ID nhưng không tìm được ở kho của mình |
| Có | Có | Có cơ hội dùng chung, còn cần tương thích dữ liệu/quyền |
| Trùng cookie ngoài ý muốn | Namespace khác | Các ứng dụng có thể liên tục ghi đè cookie của nhau và làm người dùng mất phiên |

Cùng Redis instance không tự làm các ứng dụng chia session. Cùng cookie name cũng không đủ. Các lớp này phải được cấu hình nhất quán với ý định chia sẻ hoặc cách ly.

### 5.2. Tùy chỉnh cookie khi cần

Nếu hai ứng dụng nằm ở các context path khác nhau trên cùng host và có chủ đích chia phiên, có thể cần cookie path chung:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration(proxyBeanMethods = false)
public class SessionCookieConfig {
    @Bean
    public CookieSerializer cookieSerializer() {
        DefaultCookieSerializer cookie = new DefaultCookieSerializer();
        cookie.setCookieName("LEARNING_SESSION");
        cookie.setCookiePath("/");
        cookie.setUseHttpOnlyCookie(true);
        cookie.setSameSite("Lax");
        return cookie;
    }
}
```

Ví dụ không đặt Domain nên giữ phạm vi host theo hành vi tương ứng. Trên HTTPS thật, cấu hình Secure phù hợp và bảo đảm ứng dụng nhận biết scheme qua reverse proxy đáng tin cậy. Nếu thêm `CookieSerializer` bean riêng, phải kiểm tra các tùy chọn thực tế từ bean đó; đừng mặc định mọi property cookie khác vẫn tự ghi đè nó.

Spring Session hỗ trợ tùy chỉnh bằng `CookieSerializer`, với default cookie name `SESSION` và path theo context khi chưa tùy chỉnh. Xem [Custom Cookie guide](https://docs.spring.io/spring-session/reference/3.5/guides/java-custom-cookie.html) và [DefaultCookieSerializer API](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/web/http/DefaultCookieSerializer.html).

### 5.3. Chia giữa các subdomain không phải chia mọi domain

Nếu A và B ở hai subdomain cùng vùng tin cậy, có thể chọn Domain chung theo chính sách được kiểm soát. Không đặt một domain quá rộng chỉ để “dễ dùng”, vì các ứng dụng trong phạm vi cookie sẽ tham gia ranh giới bảo mật lớn hơn.

Không thể dùng một cookie Domain tùy ý để bao phủ hai domain độc lập không có quan hệ hợp lệ. CORS cũng không mở rộng phạm vi Domain của cookie. Với request cross-origin, còn phải xem quy tắc credentials, SameSite, Secure và chính sách browser; “có Redis chung” không sửa được một cookie không được gửi.

Không log hoặc hiển thị session ID đầy đủ để chẩn đoán routing. Nếu cần correlation, dùng định danh truy vết riêng hoặc giá trị đã được xử lý theo policy, không biến log thành nơi chứa credential phiên.

## 6. Namespace và hợp đồng attribute giữa các ứng dụng

### 6.1. Cách ly mặc định, chia sẻ có chủ đích

Có thể đặt namespace riêng:

```text
prod:shop:session:v1
prod:admin:session:v1
staging:shop:session:v1
```

Nếu thật sự chia một session giữa shop và portal, chúng cần cùng namespace dự kiến, cùng repository tương thích và cùng Redis logical data set. Namespace chỉ là cơ chế đặt tên, không phải ACL tự động. Cần phân quyền truy cập Redis tương ứng với dữ liệu mà mỗi ứng dụng được phép đọc/ghi.

Một ứng dụng tham gia cùng session store có thể ảnh hưởng phiên của ứng dụng khác. Không cho một ứng dụng ít tin cậy quyền ghi vào vùng authentication/session của ứng dụng có yêu cầu bảo mật cao hơn chỉ vì chúng cùng thuộc một tổ chức.

### 6.2. Quy định tên, kiểu và ownership

Một hợp đồng tối thiểu có thể là:

| Attribute | Kiểu | Ai cập nhật? | Quy tắc |
|---|---|---|---|
| `common.ui.locale` | String | Các ứng dụng được phép | Giá trị nằm trong tập locale được hỗ trợ |
| `common.ui.theme` | String | Các ứng dụng được phép | `light` hoặc `dark` |
| `shop.flow.checkoutId` | String | Shop | Chỉ giữ ID, trạng thái chính nằm ở kho nghiệp vụ |
| `portal.navigation.lastPage` | String | Portal | Không dùng làm căn cứ phân quyền |

Đây là ví dụ thiết kế, không phải các attribute Spring tự tạo. Chọn prefix giúp tránh hai ứng dụng cùng dùng `user` hoặc `state` nhưng hiểu khác nghĩa.

Giữ session nhỏ: ID, preference và trạng thái điều hướng cần thiết. Không đặt entity JPA còn quan hệ lazy, connection, request object, file lớn hoặc cả giỏ hàng như bản duy nhất của dữ liệu nghiệp vụ. Object lớn tăng chi phí serialize, truyền mạng, lưu trữ và rollout.

### 6.3. Timeout cần cùng ý nghĩa nghiệp vụ

Một phiên dùng chung có thể được truy cập từ cả A và B. Nếu hoạt động ở một ứng dụng làm mới idle timeout của cùng phiên, người dùng hoạt động ở B có thể tiếp tục giữ phiên mà A dùng.

Nếu hai ứng dụng có yêu cầu thời gian bất hoạt khác nhau, cần thống nhất policy hoặc tách session. Ngoài idle timeout, yêu cầu giới hạn thời gian tuyệt đối từ lúc đăng nhập có thể cần một cơ chế riêng. Không coi “30 phút không hoạt động” là “luôn hết hạn sau 30 phút kể từ login”.

## 7. Serialization và triển khai cuốn chiếu

### 7.1. Bộ nhớ chung trở thành hợp đồng nhị phân

Spring Session Redis mặc định dùng Java serialization cho attribute. Khi nhiều ứng dụng dùng class cùng tên nhưng khác phiên bản, hoặc một ứng dụng thiếu class, việc đọc phiên có thể thất bại. Xem [Session serialization configuration](https://docs.spring.io/spring-session/reference/3.5/configuration/redis.html).

`Serializable` không tự làm object tương thích qua mọi lần đổi schema. `serialVersionUID` cố định cũng không chứng minh các field mới/cũ có cùng ý nghĩa. Tình huống cần xét gồm:

```text
A phiên bản cũ ghi session
B phiên bản mới đọc và cập nhật
A phiên bản cũ lại đọc dữ liệu B vừa ghi
```

Phải kiểm tra cả hai chiều trong thời gian rollout chồng lấn, không chỉ “version mới đọc được session do chính nó tạo”.

### 7.2. Đổi sang JSON là một migration

Spring Session cho phép cung cấp bean `RedisSerializer<Object>` với tên chính xác `springSessionDefaultRedisSerializer`. Serializer của một `RedisTemplate` nghiệp vụ tùy ý không tự trở thành serializer session.

JSON có thể giúp quan sát và hợp đồng dữ liệu rõ hơn, nhưng vẫn cần quyết định kiểu object, version schema và cách deserialize an toàn. Không bật chấp nhận mọi subtype tùy ý từ dữ liệu không tin cậy để giải quyết nhanh lỗi polymorphism.

Nếu lưu Spring Security context hoặc principal tùy biến, cần các module/mixin và kiểu dữ liệu tương thích theo bộ phiên bản bảo mật đang dùng. Một JSON serializer cho preference String không tự đủ để đọc mọi object authentication.

### 7.3. Các lựa chọn migration

| Phương án | Điều phải đánh đổi |
|---|---|
| Giữ định dạng, chỉ thay đổi tương thích | Cần hợp đồng class/schema và test hai chiều |
| Đọc cả cũ và mới, ghi định dạng đã chốt | Phức tạp hơn, phải phân biệt chính xác định dạng và thời gian chuyển tiếp |
| Chuyển namespace/cookie có kế hoạch | Có thể buộc người dùng tạo phiên hoặc đăng nhập lại |
| Tách session giữa các ứng dụng | Giảm gắn kết object, cần giải pháp danh tính phù hợp nếu muốn SSO |

Không chỉ thay serializer trong production rồi coi các session hiện có sẽ tự chuyển đổi. Cần policy cho phiên cũ, rollback và thông báo hành vi người dùng nếu có đăng nhập lại.

## 8. Chọn repository default hay indexed

### 8.1. Hai repository phục vụ nhu cầu khác nhau

| Repository | Nhu cầu chính |
|---|---|
| `RedisSessionRepository` | Lưu và tìm phiên theo ID; không hỗ trợ publish session events theo API này |
| `RedisIndexedSessionRepository` | Thêm khả năng tìm phiên theo index/principal và các session lifecycle events tương ứng |

API tham chiếu: [RedisSessionRepository](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/data/redis/RedisSessionRepository.html) và [RedisIndexedSessionRepository](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/data/redis/RedisIndexedSessionRepository.html).

Trong Boot 3.5, có thể chọn `spring.session.redis.repository-type=indexed` khi tính năng yêu cầu repository đó. Không bật indexed chỉ vì tên nghe đầy đủ hơn: nó thêm cấu trúc và công việc quản lý.

Nếu một tính năng quản lý các phiên của principal cần index, hãy xác minh repository thật đang được tạo và cách tên principal được trích xuất. Không suy từ việc có một `HttpSession` trong Redis rằng đã có chức năng “liệt kê và đăng xuất tất cả phiên người dùng”.

### 8.2. Expiration event không phải hàng đợi nghiệp vụ bền

Indexed repository sử dụng cơ chế expiration/event tương ứng. Keyspace notifications của Redis có semantics Pub/Sub và thời điểm phát expired event không phải một đồng hồ chính xác cho job nghiệp vụ. Xem [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Không dùng “nghe session hết hạn” như bằng chứng duy nhất để hoàn tiền, hủy đơn hoặc thu hồi tài nguyên cần bảo đảm bền. Những tác vụ đó nên có nguồn trạng thái và cơ chế phục hồi nghiệp vụ riêng.

Trong môi trường managed Redis, khả năng chạy CONFIG và cấu hình notifications có thể bị giới hạn. Cần đối chiếu yêu cầu của repository với cấu hình hạ tầng; không bỏ qua lỗi khởi tạo rồi mặc định event vẫn hoạt động.

### 8.3. Cluster cần kiểm tra index/event theo phiên bản

Tài liệu Spring Session 3.5 lưu ý giới hạn khi indexed repository dùng Redis Cluster: subscription event trên một node có thể không nhận sự kiện trên node khác, dẫn tới một số index không được dọn đúng như mong muốn.

Vì vậy, cần kiểm chứng chức năng tìm phiên, cleanup và event với topology thật. Giới hạn được nêu trong [Redis repository configuration 3.5](https://docs.spring.io/spring-session/reference/3.5/configuration/redis.html).

## 9. TTL vật lý khác thời hạn hợp lệ của phiên

### 9.1. Idle timeout là một điều kiện ứng dụng

Session có creation time, last accessed time và max inactive interval. Repository dùng dữ liệu này cùng cơ chế Redis để xác định phiên còn hiệu lực.

Với indexed repository, một số key dữ liệu có thể sống lâu hơn thời hạn hợp lệ để phục vụ xử lý expiration. Thấy hash còn tồn tại trong Redis không tự chứng minh phiên vẫn được `findById` trả về là hợp lệ. Chi tiết cấu trúc/TTL phụ thuộc repository và phiên bản; xem [Spring Session API về expiration](https://docs.spring.io/spring-session/reference/3.5/api.html).

Không viết code nghiệp vụ dựa trên giả định “mọi key session phải có TTL đúng bằng 1.800 giây”. Không tự chỉnh TTL hoặc xóa một phần key nội bộ để kéo dài/rút ngắn phiên; dùng API/session policy phù hợp để repository quản lý các cấu trúc liên quan.

### 9.2. Cookie sống và session sống không phải một đồng hồ

Một cookie còn được trình duyệt giữ nhưng session server đã hết hạn thì ID đó không khôi phục lại dữ liệu cũ. Ngược lại, cookie bị xóa ở một browser không bảo đảm dữ liệu phiên server đã được xóa ngay.

Idle timeout server, cookie Max-Age và policy đăng nhập có mục tiêu riêng. Cần thiết kế chúng cùng nhau, đặc biệt khi có yêu cầu nhớ đăng nhập hoặc phiên giới hạn tuyệt đối.

### 9.3. Eviction và lỗi lưu bền

Redis thiếu bộ nhớ có thể loại key theo chính sách eviction; session mất vì eviction khác session hết hạn đúng nghiệp vụ. Với `noeviction`, thao tác ghi có thể bị từ chối khi tài nguyên không đủ. Xem [Redis eviction](https://redis.io/docs/latest/develop/reference/eviction/).

Lựa chọn lưu bền và replication quyết định điều gì xảy ra khi Redis restart hoặc failover. Một yêu cầu “người dùng không phải đăng nhập lại khi một app instance chết” khác với “không mất phiên khi toàn bộ Redis mất dữ liệu”. Phải thử theo từng mô hình lỗi được cam kết.

## 10. Flush mode, save mode và cập nhật đồng thời

### 10.1. Hai tham số trả lời hai câu khác nhau

| Tham số | Câu hỏi |
|---|---|
| Flush mode | Khi nào thay đổi được ghi xuống repository? |
| Save mode | Attribute nào được theo dõi để ghi? |

`ON_SAVE` ghi khi gọi save theo cơ chế repository/filter; `IMMEDIATE` ghi thay đổi sớm nhất theo hỗ trợ tương ứng. Đó không phải một cờ tạo transaction cho toàn request. Xem [FlushMode](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/FlushMode.html).

`ON_SET_ATTRIBUTE` theo dõi thay đổi qua các thao tác như setAttribute; `ON_GET_ATTRIBUTE` còn ghi các attribute đã đọc; `ALWAYS` ghi tất cả theo semantics save mode. Xem [SaveMode](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/SaveMode.html).

### 10.2. Object mutable cần được cập nhật rõ ràng

Cách dễ gây hiểu nhầm:

```java
Preferences preferences = session.getAttribute("common.preferences");
preferences.setTheme("dark");
// Không gọi session.setAttribute(...).
```

Với policy theo set attribute, đừng giả định mọi thay đổi sâu trong object sẽ tự được phát hiện như dirty checking của JPA. Dùng object nhỏ/immutable hoặc set lại attribute theo hợp đồng save mode:

```java
session.setAttribute("common.ui.theme", "dark");
```

Chọn ALWAYS có thể ghi nhiều hơn, nhưng không phải phương án tự động chống mọi lost update.

### 10.3. Chia session không khóa các request cùng người dùng

```text
A đọc counter trong session = 5
B đọc counter trong session = 5
A lưu counter = 6
B lưu counter = 6
```

Hai lượt tăng chỉ để lại kết quả 6. `synchronized(session)` trong một JVM không phối hợp được với JVM khác. Flush immediate cũng không biến phép đọc–tính–ghi đó thành nguyên tử.

Không đặt số dư, tồn kho, bộ đếm giao dịch hoặc bất biến quan trọng dưới dạng object session rồi kỳ vọng distributed session sẽ bảo vệ chúng. Đưa dữ liệu nghiệp vụ vào kho có kiểm tra version, thao tác nguyên tử hoặc transaction phù hợp; session chỉ giữ định danh cần thiết.

### 10.4. Logout và request đang bay

Một request có thể đã tải session trước khi request khác invalidate. Phần xử lý đã bắt đầu không tự bị hủy chỉ vì session bị xóa ở repository. Ngoài vấn đề ghi lại dữ liệu theo repository, còn có tác động ngoài Redis đã được request cũ thực hiện.

Nếu hành động nhạy cảm yêu cầu thu hồi có hiệu lực chặt, cần cơ chế kiểm tra quyền/trạng thái tại thời điểm chấp nhận tác động, chẳng hạn auth version hoặc trạng thái tài khoản từ nguồn có thẩm quyền. Không chỉ dựa vào việc xóa cookie hoặc nhận một event logout để dừng mọi request đồng thời.

## 11. Chia sẻ đăng nhập cần hợp đồng bảo mật chung

Nếu hai ứng dụng cùng khôi phục một security context, chúng cần tương thích về principal, authority, serializer và policy xác thực. Đồng thời, mỗi ứng dụng vẫn phải thực hiện phân quyền cho tài nguyên của nó.

Các quyết định cần chốt gồm:

- Ai được tạo và thay đổi thông tin authentication dùng chung?
- Đổi mật khẩu hoặc thu hồi quyền làm các phiên đang sống thay đổi thế nào?
- Session ID được đổi khi authentication thay đổi theo strategy nào?
- Logout ở một ứng dụng có ý nghĩa logout toàn phạm vi hay chỉ ứng dụng đó?
- Các ứng dụng xử lý CSRF và các attribute bảo mật chung ra sao?
- Khi một ứng dụng cũ không deserialize được session mới, policy có buộc đăng nhập lại không?

Spring Security có các chiến lược chống session fixation và quản lý security context; cần dùng đúng luồng của phiên bản đang triển khai. Không tự đặt session ID theo user ID hoặc một giá trị có thể đoán để “dễ chia sẻ”. Xem [Spring Security Session Management](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/session-management.html).

Một ứng dụng có quyền đọc session của ứng dụng khác không tự được phép tin mọi attribute tùy biến làm quyền truy cập. Chia sẻ trạng thái cũng là chia sẻ một ranh giới tin cậy; cần đánh giá kiến trúc đó trước khi triển khai.

## 12. Vận hành và kiểm chứng

### 12.1. Các tín hiệu cần quan sát

| Tín hiệu | Vấn đề có thể phát hiện |
|---|---|
| Tốc độ tạo phiên và số phiên sống | Endpoint vô tình tạo session hoặc lưu lượng bot |
| Kích thước attribute/session | Object lớn, tăng chi phí serialize và RAM |
| Latency đọc/save session | Redis/network hoặc ứng dụng quá tải |
| Lỗi deserialize | Rollout không tương thích, class thiếu hoặc dữ liệu hỏng |
| Session miss và đăng nhập lại bất thường | Cookie, namespace, expiration, eviction hoặc failover |
| Lỗi/index/event cleanup | Repository/topology/notifications không phù hợp |
| Queue và connection client | Thiếu tài nguyên hoặc phụ thuộc Redis gián đoạn |

Dùng số liệu tổng hợp, không gắn session ID đầy đủ thành label metric có cardinality cao. Một label mỗi session vừa tốn tài nguyên vừa có thể đưa định danh nhạy cảm vào hệ quan sát.

Redis không sẵn sàng cần một policy rõ. Không âm thầm chuyển mỗi instance sang session RAM cục bộ nếu ứng dụng vẫn cam kết chia phiên; điều đó tạo nhiều trạng thái không còn nhất quán. Với request cần authentication, phân biệt phụ thuộc không sẵn sàng với bằng chứng người dùng không có quyền.

### 12.2. Ma trận thử nghiệm

| Trường hợp | Điều cần xác minh |
|---|---|
| A tạo phiên, B đọc sau response | Cùng dữ liệu với đúng cookie/kho/namespace |
| B dùng namespace khác | Không vô tình nhận dữ liệu A, cookie không bị ghi đè gây vòng mất phiên |
| Cookie path/domain không phù hợp | Chẩn đoán ở browser trước khi sửa Redis |
| Dừng A | B tiếp tục dùng dữ liệu đã được lưu |
| Hai request cập nhật cùng attribute | Hành vi xung đột đúng với hợp đồng, không giả định transaction |
| Phiên hết idle timeout | API không trả phiên hết hạn chỉ vì key vật lý còn |
| Invalidate và request đồng thời | Hiểu phạm vi logout, bảo vệ tác động nhạy cảm |
| A cũ/B mới cùng hoạt động | Tương thích deserialize và ý nghĩa attribute hai chiều |
| Redis failover hoặc mất dữ liệu thử nghiệm | Hành vi phù hợp mục tiêu phục hồi và đăng nhập lại |
| Đổi serializer/namespace | Có migration và rollback được kiểm chứng |

Các thử lỗi hạ tầng chỉ thực hiện ở môi trường được phép. Không xóa key session hoặc đổi CONFIG trên Redis thật để tạo một phép thử nhanh.

### 12.3. Bài thực hành thiết kế

Dùng ví dụ A/B, sau đó lập một hợp đồng cho hai ứng dụng giả định shop và portal:

```text
Mục tiêu: chia preference, chia authentication hay SSO với phiên riêng?
Cookie: name, host/domain, path, Secure, HttpOnly, SameSite.
Redis: factory/topology, namespace, credentials và quyền.
Repository: default hay indexed, cần index/event nào?
Dữ liệu: attribute, kiểu, schema, owner và giới hạn kích thước.
Thời hạn: idle timeout, cookie lifetime và giới hạn tuyệt đối nếu có.
Concurrency: attribute nào cho phép ghi đè, dữ liệu nào phải chuyển ra kho nghiệp vụ?
Rollout: phiên bản cũ/mới và serializer tương thích thế nào?
Logout: phạm vi, request đang bay và thu hồi quyền.
Sự cố: Redis unavailable, failover, eviction và cách khôi phục.
```

Đầu ra cần chứng minh rằng request tới instance khác vẫn dùng được phiên theo đúng policy, đồng thời các ứng dụng chỉ chia sẻ phần trạng thái mà chúng có khả năng cùng quản lý. Redis cung cấp kho chung; cookie, schema, vòng đời và ranh giới tin cậy quyết định việc chia sẻ đó có hoạt động đúng hay không.