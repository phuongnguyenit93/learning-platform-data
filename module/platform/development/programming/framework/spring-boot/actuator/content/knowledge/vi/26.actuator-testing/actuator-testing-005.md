# Chọn MockMvc, WebTestClient hoặc HTTP client theo hạ tầng cần kiểm chứng

Kiểm thử Actuator không chỉ là chọn một API assertion thuận tay. Cần xác định request đang đi qua những lớp nào: endpoint trong Spring context, security filters, embedded web server, management port riêng hay proxy bên ngoài.

`MockMvc`, `WebTestClient` và HTTP client thực có thể cùng kiểm tra status và body nhưng cung cấp bằng chứng khác nhau. Một test mock chạy xanh không chứng minh cổng quản trị đang mở đúng; một test HTTP qua server thật cũng chưa chứng minh network policy của môi trường triển khai đúng.

Bài học này giúp chọn công cụ theo giả thuyết cần kiểm chứng, đồng thời giữ số test vừa đủ và có ranh giới rõ ràng. Các ví dụ dùng cách tổ chức của Spring Boot 3.5.x và JUnit 5; đối chiếu package, dependency và cấu hình nếu dự án dùng phiên bản khác.

## 1. Quyết định theo hai chiều

Có hai câu hỏi độc lập:

1. Ứng dụng dùng stack **Servlet/Spring MVC** hay **Reactive/Spring WebFlux**?
2. Test cần request **trong môi trường mock** hay **qua một kết nối HTTP thật**?

| Công cụ/cách thiết lập | Hạ tầng xử lý request | Có mở server TCP thật không? |
|---|---|---|
| `MockMvc` | Servlet/Spring MVC trong mock environment | Không |
| `WebTestClient` bind vào WebFlux context | WebFlux với request/response mock | Không |
| `WebTestClient` qua `MockMvcWebTestClient` | Spring MVC với MockMvc phía server | Không |
| `WebTestClient.bindToServer()` | Server tại URL được chỉ định | Có kết nối tới server |
| JDK `HttpClient`, `TestRestTemplate` hoặc client HTTP tương ứng | Server tại URL được chỉ định | Có kết nối tới server |

**Tên `WebTestClient` không tự chứng minh test đang chạy qua mạng hoặc server là reactive.** Cách bind client quyết định phạm vi. Spring Framework hỗ trợ cả các cách bind mock và bind tới server thật. [Các chế độ WebTestClient](https://docs.spring.io/spring-framework/reference/6.2/testing/webtestclient.html)

Ngược lại, dùng một HTTP client blocking không làm một ứng dụng WebFlux trở thành Servlet. Client và stack server là hai lựa chọn riêng.

## 2. Chọn mức nhỏ nhất đủ chứng minh yêu cầu

| Yêu cầu cần bảo vệ | Lựa chọn phù hợp để bắt đầu |
|---|---|
| JSON health group, status mapping, security trên Servlet | Spring Boot context + MockMvc |
| Health group và reactive security chain trên WebFlux | Spring Boot reactive context + WebTestClient mock |
| Muốn giữ API assertion WebTestClient cho ứng dụng MVC | Bridge MockMvcWebTestClient |
| Management port, connector, HTTP serialization thật | RANDOM_PORT + client kết nối server |
| TLS của embedded server | Server thật cấu hình TLS + client có trust phù hợp |
| Route gateway, ingress hoặc network policy | Smoke test qua URL của môi trường tương ứng |
| Số đo bên trong HealthIndicator | Unit test indicator, không nhất thiết cần HTTP |
| Graceful shutdown, reset kết nối, keep-alive | Test tiến trình/server/runtime theo lifecycle thực |

Không nâng mọi test lên mức end-to-end chỉ vì “thật hơn”. Test server thật thường chậm và có nhiều điều kiện hơn. Giữ phần lớn ma trận logic ở lớp phù hợp, rồi thêm các smoke test chứng minh những lớp mock không bao phủ.

Cũng không hạ một yêu cầu về cổng, TLS hoặc routing xuống mock rồi coi như đã hoàn tất. Một header giả hoặc giá trị port trong mock request không tương đương một connector thật đang lắng nghe.

## 3. Hiểu webEnvironment của SpringBootTest

| Giá trị | Hành vi chính | Tình huống phù hợp |
|---|---|---|
| `MOCK` | Tải context với hạ tầng web mock, không mở embedded server | Kiểm thử endpoint/filter trong tiến trình |
| `RANDOM_PORT` | Khởi động server thật trên cổng khả dụng | Integration qua socket, tránh xung đột cổng cố định |
| `DEFINED_PORT` | Khởi động server theo cổng đã cấu hình | Trường hợp cần một cổng cụ thể có kiểm soát |
| `NONE` | Không tạo web environment | Test cấu hình hoặc logic không cần HTTP |

Spring Boot mô tả rõ các chế độ này và cơ chế chọn stack từ classpath. Khi cả Spring MVC và WebFlux cùng hiện diện, cần biết ứng dụng thực tế đang được cấu hình theo stack nào. [Testing Spring Boot applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)

Không đổi sang reactive chỉ để một annotation test hoạt động nếu production chạy Servlet. Test nên giữ đúng hạ tầng mà nó được dùng để bảo vệ.

Nếu cần ép reactive trong một dự án thực sự có mục đích đó, có thể dùng `spring.main.web-application-type=reactive`. Đây là thay đổi loại ứng dụng trong test, không phải một cách chung để “bật WebTestClient”.

## 4. Một fixture health ổn định cho các ví dụ

Để tránh dependency ngoài làm test chập chờn, tạo một contributor trong test source set:

```java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class ActuatorContractFixture {
    @Bean("contractProbe")
    HealthIndicator contractProbe() {
        return () -> Health.up().build();
    }
}
```

Các test bên dưới cấu hình group `contract` chỉ gồm contributor này. Chúng giả định ứng dụng cho phép người gọi anonymous đọc status tối thiểu của `/actuator/health/contract`. Nếu hợp đồng thật yêu cầu xác thực, thêm principal hoặc credentials phù hợp; không đổi production policy sang `permitAll` chỉ để chạy ví dụ.

Fixture ổn định giúp tập trung vào đường xử lý endpoint. Nó không chứng minh indicator gọi database hoặc gateway thật hoạt động; logic đó cần test riêng ở đúng ranh giới.

Các ví dụ được đặt dưới package mà test có thể tìm thấy lớp cấu hình Spring Boot chính. Trong một repository nhiều ứng dụng, chỉ định `classes=...` để không chọn nhầm application context.

## 5. Dùng MockMvc cho Actuator trên Servlet

Ví dụ:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        properties = {
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=contractProbe",
                "management.endpoint.health.group.contract.show-details=never",
                "management.endpoint.health.group.contract.show-components=never"
        })
@AutoConfigureMockMvc
@Import(ActuatorContractFixture.class)
class ServletActuatorContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void returnsMinimalHealthStatus() throws Exception {
        mvc.perform(get("/actuator/health/contract"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components").doesNotExist())
                .andExpect(jsonPath("$.details").doesNotExist());
    }
}
```

Test này đi qua endpoint Actuator đã được tự cấu hình trong Servlet context. Nó hữu ích để mở rộng ma trận `UP`/`DOWN`, mapping HTTP, tags/nội dung cho phép và quyền truy cập.

Giữ security filters nếu đang kiểm tra authorization. Với `spring-security-test`, có thể gắn principal giả bằng `.with(user(...))` để kiểm tra role; principal giả không chứng minh đường authentication bằng password hoặc token thật.

MockMvc không mở cổng TCP, nên không chứng minh:

- Management port đang được bind đúng.
- TLS handshake thành công.
- Giới hạn và hành vi đặc thù của servlet container ở mức thấp.
- Proxy chuyển tiếp đúng path/host/header.
- Tín hiệu dừng được runtime chuyển tới JVM.

Đặt một URL có `https` trong mock request không biến những nội dung này thành test qua mạng.

## 6. Dùng WebTestClient mock cho WebFlux

Với ứng dụng WebFlux, dùng context reactive tương ứng:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        properties = {
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=contractProbe",
                "management.endpoint.health.group.contract.show-details=never",
                "management.endpoint.health.group.contract.show-components=never"
        })
@AutoConfigureWebTestClient
@Import(ActuatorContractFixture.class)
class ReactiveActuatorContractTest {
    @Autowired
    WebTestClient client;

    @Test
    void returnsMinimalHealthStatus() {
        client.get()
                .uri("/actuator/health/contract")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status").isEqualTo("UP")
                .jsonPath("$.components").doesNotExist()
                .jsonPath("$.details").doesNotExist();
    }
}
```

Ví dụ giả định test classpath và ứng dụng đã chọn WebFlux. Chỉ chép annotation vào một ứng dụng MVC không đảm bảo sẽ có cùng reactive chain.

Một `HealthIndicator` đồng bộ nhỏ trong fixture giúp test mẫu dễ đọc. Nó không phải khuyến nghị chạy các thao tác blocking dài trên event-loop. Khi indicator thực có hoạt động bất đồng bộ, dùng implementation và test phù hợp với mô hình reactive của ứng dụng.

WebTestClient mock vẫn không kiểm tra socket hoặc Netty connector thật. Nó kiểm tra cách reactive application context xử lý request trong hạ tầng test.

## 7. Dùng WebTestClient với backend MockMvc

Nếu đội muốn một phong cách assertion thống nhất, ứng dụng Servlet vẫn có thể dùng WebTestClient qua bridge:

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.client.MockMvcWebTestClient;

WebTestClient client = MockMvcWebTestClient.bindTo(mockMvc).build();

client.get()
        .uri("/actuator/health/contract")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.status").isEqualTo("UP");
```

`mockMvc` trong đoạn trích là instance đã được cấu hình, chẳng hạn inject từ test ở phần Servlet. Nếu cần filters, bridge phải sử dụng instance có filters phù hợp.

Đường xử lý vẫn là MockMvc. Nó không thay embedded server bằng Netty, không chuyển ứng dụng sang WebFlux và không mở cổng thật. Bridge chỉ cho phép dùng API client/assertion khác trên cùng backend test. [API MockMvcWebTestClient](https://docs.spring.io/spring-framework/docs/6.0.18/javadoc-api/org/springframework/test/web/servlet/client/MockMvcWebTestClient.html)

Không bind vào một controller mới dựng chỉ để trả phản hồi giống health. Actuator có cơ chế endpoint và tự cấu hình riêng; một controller tự viết không đại diện cho các thành phần đó.

## 8. Dùng server thật khi cần kiểm tra management port

Ví dụ sau khởi động application server và management server trên cổng ngẫu nhiên, rồi dùng JDK HTTP client gọi management port thật:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "management.server.port=0",
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=contractProbe",
                "management.endpoint.health.group.contract.show-details=never",
                "management.endpoint.health.group.contract.show-components=never"
        })
@Import(ActuatorContractFixture.class)
class ManagementPortHttpTest {
    @LocalManagementPort
    int managementPort;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void managementConnectorServesHealth() throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI uri = URI.create("http://localhost:" + managementPort
                + "/actuator/health/contract");

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.headers().firstValue("content-type"))
                .hasValueSatisfying(value -> assertThat(value).contains("json"));

        JsonNode body = objectMapper.readTree(response.body());
        assertThat(body.path("status").asText()).isEqualTo("UP");
        assertThat(body.has("components")).isFalse();
        assertThat(body.has("details")).isFalse();
    }
}
```

Ví dụ dùng Jackson trên classpath của ứng dụng minh họa. `management.server.port=0` yêu cầu một management port ngẫu nhiên; không tự ghép URL bằng `8081` hoặc bằng application port mặc định.

HTTP client không tự biết các role giả trong một test khác. Nếu endpoint yêu cầu xác thực, thêm credentials/token test thực theo cơ chế mà server đang chấp nhận.

Không tự theo redirect giúp test nhìn thấy một redirect đăng nhập ngoài dự kiến, thay vì nhận trang HTML cuối cùng rồi nhầm đó là phản hồi health.

## 9. WebTestClient cũng có thể gọi server thật

Cùng một ý định kiểm tra management port có thể dùng:

```java
WebTestClient client = WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + managementPort)
        .responseTimeout(Duration.ofSeconds(5))
        .build();

client.get()
        .uri("/actuator/health/contract")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.status").isEqualTo("UP");
```

Đoạn trích cần dependencies client transport phù hợp, server đã chạy và đúng `managementPort`. Đây là một phương án thay cho JDK client trong ví dụ trước; không cần viết lại toàn bộ ma trận bằng cả hai công cụ chỉ để kiểm tra cùng một đường đi.

Có thể dùng `TestRestTemplate` trên các phiên bản Spring Boot hỗ trợ, hoặc client khác mà dự án đã chuẩn hóa. Nếu một client được auto-configure với base URL của application port, vẫn phải chuyển rõ sang management URL khi hai cổng khác nhau.

Việc lựa chọn client nên ưu tiên khả năng gửi request đúng giao thức, cấu hình timeout/trust và assertion dễ hiểu. Loại client blocking hay reactive không thay đổi điều mà server đang được kiểm chứng.

## 10. Giữ đúng chuỗi bảo mật theo cách chạy test

| Mục tiêu | Mock test | HTTP qua server thật |
|---|---|---|
| Kiểm tra authorization sau khi đã có principal | Có thể dùng user/roles test | Phải có cơ chế tạo principal ở phía server |
| Kiểm tra HTTP Basic | Gửi Basic header với user test đã cấu hình | Gửi Basic header tới server và kiểm tra phản hồi |
| Kiểm tra bearer token | Mock authentication cho logic quyền hoặc cấu hình decoder phù hợp | Dùng token được cơ chế authentication test chấp nhận |
| Kiểm tra CSRF ở thao tác ghi | Dùng hỗ trợ CSRF test theo chính sách | Gửi cơ chế CSRF thật nếu ứng dụng yêu cầu |
| Kiểm tra TLS/client certificate | Không chứng minh handshake bằng request mock | Cần connector TLS và trust/client certificate test |

Một request postprocessor hoặc `mockUser()` chỉ hoạt động theo cơ chế test tương ứng. Không dùng chúng để khẳng định một client qua TCP đã đăng nhập thật.

Giữ các test `401`, `403` và quyền xem details khi chúng là một phần hợp đồng. Với Actuator, được phép gọi endpoint và được xem nội dung chi tiết là hai lớp chính sách cần kiểm tra riêng.

Nếu một thao tác POST bị `403`, kiểm tra CSRF và authorization thay vì tắt toàn bộ filters ngay lập tức. GET health thành công không chứng minh các thao tác ghi như đổi log level đang được bảo vệ đúng.

## 11. Chọn fixture và context tương ứng với kết luận

Một test tải toàn bộ application context nhưng thay mọi security policy bằng cấu hình test mới chỉ chứng minh policy mới đó. Một fixture indicator cố định cũng không chứng minh dependency production hoạt động.

Viết rõ ranh giới:

```text
Giữ thật:
  Actuator endpoint + group configuration + security policy cần bảo vệ

Kiểm soát bằng fixture:
  Kết quả dependency không thuộc mục tiêu của test này

Không có trong phạm vi:
  Proxy, network policy và pipeline triển khai bên ngoài
```

Không override chính thuộc tính đang cần kiểm tra rồi dùng kết quả để kết luận cấu hình production đúng. Các ví dụ khai báo group `contract` để minh họa client; khi kiểm tra group thật, giữ membership và chính sách của group đó.

Một slice test nhanh có thể cần import auto-configuration bổ sung, nhưng khi các thành phần quản trị phụ thuộc nhiều cấu hình, một Boot integration context thường rõ ràng hơn việc tự dựng một tập bean gần giống production.

## 12. Những hành vi cần server hoặc tiến trình thật

Mock request không đủ cho các yêu cầu sau:

- Management server chỉ bind trên địa chỉ/cổng mong muốn.
- TLS protocol, trust chain hoặc client certificate.
- Container error dispatch và hành vi connector cụ thể.
- Giới hạn kết nối, keep-alive và một số loại streaming.
- Graceful shutdown sau tín hiệu dừng.
- Proxy thay path, forwarded headers hoặc authentication.
- Network policy cho phép scraper nhưng chặn client khác.

Ngay cả RANDOM_PORT local cũng chỉ chứng minh server trong tiến trình test. Muốn xác nhận một ingress thật, gọi URL đi qua ingress đó. Muốn xác nhận tín hiệu dừng container, chạy quy trình stop trong một môi trường lab phù hợp.

Với dữ liệu lớn hoặc stream, đặt giới hạn thời gian và hủy đọc có chủ đích. Test không kết thúc không phải là bằng chứng stream đang được xử lý đúng.

## 13. Quản lý độ ổn định của suite

### 13.1. Dùng cổng ngẫu nhiên khi không có yêu cầu cổng cố định

Tránh test tranh cổng `8080` khi chạy song song. Inject cổng thực tế, không đoán từ profile hoặc đọc một giá trị chưa được runtime thay bằng cổng đã cấp.

### 13.2. Đặt timeout có ý nghĩa

Phân biệt timeout kết nối, timeout phản hồi và deadline của toàn phép thử. Một test gọi HTTP không có timeout có thể khiến suite chờ rất lâu khi server hoặc dependency gặp lỗi.

Không chọn timeout quá sát độ trễ bình thường của CI chỉ để test trông nhanh. Với một ràng buộc hiệu năng thật, đo ở môi trường và mức tải phù hợp.

### 13.3. Không trông chờ rollback của test bao phủ server thread

Với server thật, client và server chạy trên thread khác nhau; transaction phía server không tự nằm trong transaction của test method. Cần quản lý dữ liệu thử và cleanup theo hành vi thực. [Lưu ý transaction khi dùng server thật](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)

### 13.4. Cô lập state và nguồn ngoài

Reset fixture mutable, hiểu context cache và tránh test song song cùng thay một state. Nếu cần eventual consistency, chờ bằng điều kiện có deadline thay vì sleep dài cố định mà không kiểm tra gì.

Không gọi dịch vụ production để làm một test local của health group trở nên “thực tế”. Dùng stub hoặc môi trường tích hợp đã được quản lý theo mục tiêu kiểm thử.

## 14. Dùng cùng assertion nội dung nhưng đúng phạm vi

Dù chọn client nào, một health test thường cần:

- HTTP status đúng với trạng thái và chính sách truy cập.
- Media type phù hợp, tránh nhận trang login HTML mà không phát hiện.
- JSON status đúng với group.
- Components/details chỉ có khi được phép.
- Contributor trong/ngoài group đúng phạm vi.

Với `/actuator/prometheus`, không assert JSON như endpoint metrics. Kiểm tra định dạng exposition, tên export và nhãn theo hợp đồng của đường scrape. Cùng một client có thể đọc cả JSON và text, nhưng cách assertion phải theo định dạng endpoint thực sự cung cấp.

Không cần snapshot toàn bộ phản hồi để kiểm tra một số field ổn định. Assert ngữ nghĩa giúp test chịu được thay đổi không ảnh hưởng hợp đồng và làm lỗi dễ chẩn đoán hơn.

## 15. Những lựa chọn sai thường gặp

| Lựa chọn hoặc kết luận | Vấn đề | Cách điều chỉnh |
|---|---|---|
| Dùng MockMvc để kết luận management port riêng hoạt động | Không có socket thật | Thêm smoke test HTTP tới management port |
| Dùng WebTestClient và mặc định đó là end-to-end | Có thể đang bind mock | Ghi rõ cách bind và server có được mở không |
| Ép reactive trong test của ứng dụng Servlet | Hạ tầng test khác production | Giữ đúng stack; dùng bridge nếu chỉ muốn API assertion |
| Bind một controller giả cho health | Bỏ qua Actuator auto-configuration | Tải endpoint và cấu hình thật |
| Tắt filters để tránh lỗi 401 | Bỏ mất điều kiện bảo mật cần kiểm tra | Thiết lập principal/credentials phù hợp |
| Gửi user mock qua server thật | Không tạo authentication qua TCP | Dùng cơ chế xác thực được server test hỗ trợ |
| Dùng application port thay management port | Gọi nhầm connector | Inject và ghép URL đúng cổng |
| Mọi trường hợp đều dùng server thật | Suite tốn thời gian nhưng không thêm bằng chứng tương ứng | Giữ ma trận logic ở mock và smoke test hạ tầng riêng |
| Mock test xanh nên bỏ smoke test ingress | Không bao phủ lớp ngoài tiến trình | Kiểm tra URL triển khai cho yêu cầu routing/mạng |

## 16. Bài thực hành

Chọn một endpoint Actuator và viết ba câu kết luận muốn có:

1. Nội dung và quyền truy cập đúng trong Spring context.
2. Management connector thật phục vụ đúng đường dẫn.
3. Đường mạng từ hệ thống giám sát tới môi trường triển khai hoạt động.

Với mỗi câu:

- Chọn client cùng cách bind phù hợp.
- Liệt kê những thành phần giữ thật và những thành phần dùng fixture.
- Viết assertion cho status, media type và phần body thuộc hợp đồng.
- Nêu điều mà test đó chưa chứng minh.

Chỉ cần triển khai những mức mà yêu cầu hệ thống thực sự cần. Khi chuyển một test mock sang server thật, kiểm tra lại cách xác thực, URL, timeout và dữ liệu cleanup thay vì chỉ đổi annotation.

## 17. Tiêu chí hoàn thành

Sau bài học, cần giải thích và thực hiện được:

- Phân biệt stack server với API client/assertion.
- Xác định WebTestClient đang bind mock hay server thật.
- Dùng MockMvc cho Servlet và WebTestClient mock cho WebFlux theo context phù hợp.
- Kiểm tra management port riêng qua HTTP thật với cổng ngẫu nhiên.
- Giữ đúng security chain và phân biệt principal giả với authentication qua mạng.
- Chọn smoke test ngoài tiến trình khi yêu cầu nằm ở TLS, proxy hoặc network policy.
- Tổ chức suite đủ nhanh mà vẫn có bằng chứng cho các lớp hạ tầng quan trọng.

Lựa chọn công cụ tốt bắt đầu từ lớp có thể xảy ra lỗi. Khi cách bind, stack và phạm vi kết luận đều rõ ràng, mỗi test Actuator sẽ bảo vệ được một hành vi cụ thể thay vì chỉ chứng minh một URL trả về dữ liệu trong một môi trường chưa được xác định.