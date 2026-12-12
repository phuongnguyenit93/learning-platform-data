# Thiết lập HttpTestTarget và HttpsTestTarget

Trong **Pact provider verification**, hợp đồng do consumer xuất bản chưa đủ để kiểm tra một provider. Bộ kiểm thử phải biết **ứng dụng provider thật đang lắng nghe ở đâu** và **dùng giao thức nào** để gửi các HTTP request được mô tả trong Pact. Trong Pact JVM với JUnit 5, đối tượng **test target** giải quyết việc này: `HttpTestTarget` dành cho đích HTTP, còn `HttpsTestTarget` dành cho đích HTTPS trong những phiên bản Pact JVM cung cấp lớp đó.

Đây là bài học thuộc chương **Pact provider**, trong mô-đun kiểm thử hợp đồng Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Ta sẽ xây dựng một provider verification cho ứng dụng Spring Boot, cấp cổng động từ `@LocalServerPort`, gán target qua `PactVerificationContext`, sau đó mở rộng sang HTTPS/TLS, proxy, đường dẫn gốc, provider state và quy trình CI/CD.

**Mục tiêu:** Biết chính xác khi nào dùng HTTP hay HTTPS target, làm thế nào để verification thực sự gọi provider đang chạy, phân biệt target URL với tên provider trong Pact và tránh các cấu hình khiến test xanh nhưng không kiểm tra đúng hệ thống.

## 1. Test target giữ vai trò gì trong provider verification?

Giả sử `checkout-service` là consumer của `order-service`. Consumer đã công bố Pact cho tương tác:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

và mong đợi response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

Tại phía provider, Pact verifier cần làm các việc:

1. Lấy một hoặc nhiều Pact tương ứng với consumer cần xác minh.
2. Chuẩn bị **provider state** mà interaction khai báo, chẳng hạn “order ORD-42 is paid”.
3. Gửi request `GET /orders/ORD-42` đến **ứng dụng `order-service` đang chạy**.
4. So sánh response thực với expectation và matching rules của Pact.
5. Báo kết quả và có thể publish verification lên Pact Broker theo đúng provider version.

`HttpTestTarget` hoặc `HttpsTestTarget` cung cấp thông tin để thực hiện **bước 3**: host, port, base path và phương thức kết nối tương ứng.

```mermaid
flowchart TD
    A["Pact của checkout-service"] --> B["Provider verification JUnit 5"]
    S["Provider state: ORD-42 đã thanh toán"] --> B
    B --> C["PactVerificationContext"]
    C --> T{"Target được cấu hình?"}
    T -->|HTTP| H["HttpTestTarget"]
    T -->|HTTPS| TLS["HttpsTestTarget"]
    H --> P["Ứng dụng order-service thật"]
    TLS --> P
    P --> R["Response HTTP thực"]
    R --> V["Đối chiếu matching rules"]
    V --> O["Báo kết quả verification"]
```

**Test target không phải mock server của consumer.** Trong consumer test, `MockServer.getUrl()` giúp client thật gọi provider giả lập. Trong **provider test**, test target chỉ đường để verifier gọi **provider thật**. Nếu target vô tình trỏ về mock/stub trả sẵn dữ liệu, kiểm thử không còn chứng minh ứng dụng provider đáp ứng hợp đồng.

## 2. Phân biệt tên provider, địa chỉ test và nguồn Pact

Ba khái niệm thường bị nhầm:

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Tên pacticipant/provider | `order-service` | Định danh provider mà Pact được viết cho |
| Nguồn Pact | Pact Broker, thư mục Pact cục bộ hoặc nguồn được cấu hình | Cung cấp interactions để xác minh |
| Test target | `http://localhost:<port>` hoặc `https://localhost:<port>` | Nơi verifier thật sự gửi HTTP request |

Trong Java, `@Provider("order-service")` xác định **provider name**. Annotation `@PactBroker` hoặc một nguồn Pact khác xác định **nơi lấy hợp đồng**. Lời gọi `context.setTarget(...)` mới xác định **địa chỉ HTTP/HTTPS**.

Một test có `@Provider` đúng tên nhưng target sai host/port vẫn không đạt mục tiêu. Ngược lại, target gọi đúng Spring Boot app mà provider name lệch Pact có thể làm verifier không lấy được interaction cần chạy.

### Ví dụ một yêu cầu thực tế

- Pact ghi method `GET`, path `/orders/ORD-42`, response status `200`, trường `status = PAID`.
- Spring Boot được khởi động trên **cổng ngẫu nhiên** `49157`.
- Provider verification phải gửi đến `http://localhost:49157/orders/ORD-42`, không phải `localhost:8080` hay cổng của Pact Broker.
- Nếu ứng dụng chỉ bật HTTPS ở cổng đó, URL đích phải là `https://localhost:49157/orders/ORD-42` và kết nối TLS phải hoạt động.

## 3. Hai loại target: HTTP và HTTPS

| Điểm so sánh | `HttpTestTarget` | `HttpsTestTarget` |
|---|---|---|
| Giao thức | HTTP không dùng TLS | HTTPS dùng TLS |
| Trường hợp điển hình | Spring Boot local test với server HTTP | Provider test endpoint HTTPS hoặc server bật TLS |
| Host | `localhost`, hostname/container host phù hợp | Tương tự, nhưng cần phù hợp xác thực tên chứng chỉ |
| Port | Cổng HTTP đã khởi động | Cổng HTTPS đã khởi động |
| Base path | Prefix thích hợp cho application route | Prefix tương tự |
| Xác thực TLS | Không có handshake TLS | Có handshake TLS, certificate/trust/hostname |
| Sai lầm thường gặp | Dùng HTTP để gọi cổng chỉ nhận HTTPS | Coi HTTPS target là cách tự động bỏ qua certificate lỗi |

Tùy phiên bản **Pact JVM**, các constructor và tùy chọn cho HTTPS target có thể khác nhau. Ví dụ trong bài sử dụng cách dựng ba tham số thường gặp: **host, port, base path**. Khi tích hợp vào dự án, kiểm tra API của artifact `au.com.dius.pact.provider:junit5` hoặc `junit5spring` đã chọn. Một số phiên bản và cấu hình có lựa chọn khác về SSL hoặc target, nhưng nguyên tắc là **target phải khớp giao thức thực và policy TLS của provider**.

### Quy tắc lựa chọn

- Ứng dụng provider khởi chạy trực tiếp trên HTTP trong môi trường test → dùng `HttpTestTarget`.
- Ứng dụng provider thực sự nhận HTTPS → dùng `HttpsTestTarget` (hoặc cơ chế HTTPS target phù hợp với Pact JVM version).
- HTTPS ở phía **reverse proxy/gateway**, nhưng Spring Boot bên trong chỉ nhận HTTP → chọn target theo **điểm truy cập mà verification được yêu cầu kiểm tra**, không tự động theo URL public.
- Muốn kiểm tra cả logic provider và cấu hình TLS/gateway → có thể cần hai lớp test khác nhau: provider contract verification trực tiếp và một integration test qua đường ingress/gateway.

## 4. Cấu trúc cơ bản của Pact JUnit 5 provider test

Một provider test JUnit 5 điển hình kết hợp:

- `@Provider` để định danh provider.
- `@PactBroker` hoặc nguồn Pact khác.
- `PactVerificationContext` để chỉ định target và chạy interaction.
- `@BeforeEach` để cấu hình target khi Spring Boot đã có cổng.
- `@TestTemplate` cùng `PactVerificationInvocationContextProvider` để Pact cung cấp các lần chạy verification.
- `@State` để thiết lập dữ liệu cho mỗi interaction.

Khung kiểm thử dùng Spring Boot:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port, "/"));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.preparePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`OrderFixture` là helper **do ứng dụng tự định nghĩa**, không phải lớp có sẵn của Pact. Các import ở đây phù hợp với dòng Spring Boot 3 cho `@LocalServerPort`; dự án cũ có thể dùng package Spring Boot khác. Các annotation/provider classes cũng cần được đối chiếu với phiên bản Pact JVM, JUnit 5 và Spring Boot mà dự án đang dùng.

Trong thực tế, test còn cần cấu hình Pact Broker URL/authentication, dependency, test runtime và dữ liệu fixture. **Đoạn mã minh họa cách gắn target**, không tự cung cấp một ứng dụng hoàn chỉnh.

## 5. Tại sao phải dùng cổng động của Spring Boot?

`@SpringBootTest(webEnvironment = RANDOM_PORT)` khởi động **embedded web server** trên một cổng khả dụng. Giá trị `@LocalServerPort` chỉ được biết khi server đã bắt đầu.

```java
@LocalServerPort
int port;

@BeforeEach
void setUp(PactVerificationContext context) {
    context.setTarget(
        new HttpTestTarget("localhost", port, "/")
    );
}
```

Nhờ cách này:

1. Developer không cần chắc chắn cổng `8080` đang trống.
2. Hai module có thể test cùng lúc mà ít xung đột cổng hơn.
3. CI không phụ thuộc cấu hình port ở máy cá nhân.
4. Target trỏ tới **đúng instance Spring Boot mà test vừa khởi động**.
5. Dữ liệu test có thể được cô lập theo context/fixture của bài kiểm thử.

Không viết:

```java
// Sai nếu Spring Boot dùng RANDOM_PORT.
context.setTarget(new HttpTestTarget("localhost", 8080, "/"));
```

Mã này có thể thất bại vì `8080` không có ứng dụng, hoặc nguy hiểm hơn: **gọi một server khác đang nghe tại `8080`** và làm cho kết quả test gây hiểu nhầm.

### Phân biệt port từ `@LocalServerPort` với những port khác

| Port | Ý nghĩa | Có nên tự dùng làm target? |
|---|---|---|
| `@LocalServerPort` | Cổng embedded application server của test context | **Có**, nếu đó là provider đang test |
| `server.port` cấu hình thường lệ | Cổng đặt trong cấu hình ứng dụng | Không lấy làm đích nếu test override sang random port |
| Management/Actuator port | Cổng quản trị khi cấu hình riêng | Không, trừ khi Pact cần xác minh chính management API |
| Pact MockServer port | Cổng mock của consumer test | **Không**, vì đây không phải provider thật |
| Pact Broker port | Cổng dịch vụ lưu trữ Pact | **Không**, vì không phục vụ endpoint nghiệp vụ |

## 6. Chọn đúng thời điểm cấu hình target

Trong mẫu JUnit 5, `@BeforeEach` là nơi phổ biến để đặt target sau khi server test đã khởi động và trước khi `context.verifyInteraction()` được gọi.

Đây là lifecycle đơn giản:

```text
Spring Test: tạo ApplicationContext
    |
    v
Embedded web server khởi động trên random port
    |
    v
JUnit/Pact: tạo invocation cho Pact interaction
    |
    v
@BeforeEach: context.setTarget(...)
    |
    v
@State: chuẩn bị trạng thái tương ứng interaction
    |
    v
@TestTemplate: context.verifyInteraction()
    |
    v
Kết quả verification
```

Lược đồ mô tả **thứ tự khái niệm**. Chi tiết thứ tự callback/state handler do extension Pact JUnit 5 quyết định và có thể khác theo phiên bản. Điều bắt buộc là target đã được đăng ký **trước khi verifier cần gửi request**.

### Vì sao không tự lấy port từ một biến tĩnh ở `@BeforeAll`?

Ở giai đoạn `@BeforeAll`, server/context chưa chắc đã hoàn thành khởi động; instance property `@LocalServerPort` cũng không tự nhiên truy cập được từ phương thức static. Cách vòng qua bằng shared static port dễ gây race condition khi nhiều test class chạy song song.

Nên ưu tiên `@BeforeEach` cùng port đã được Spring inject cho test instance, hoặc một lifecycle setup khác **được chứng minh phù hợp** với phiên bản test framework.

Nếu `PactVerificationContext` là `null` trong callback setup tùy cấu hình, cần đối chiếu lifecycle/extension API của Pact đang dùng; không nên vội thay bằng một target static hoặc hardcode port.

## 7. Base path và đường dẫn request trong Pact

Constructor dạng:

```java
new HttpTestTarget("localhost", port, "/")
```

có một tham số cuối thường được dùng cho **base path** của target. Phần này rất quan trọng khi Spring app chạy dưới context path hoặc một gateway bổ sung prefix.

Giả sử Pact yêu cầu:

```text
GET /orders/ORD-42
```

và ứng dụng thử nghiệm chạy tại:

```text
http://localhost:49157/orders/ORD-42
```

Khi đó target prefix `"/"` là phù hợp. Nếu ứng dụng thực chạy dưới Spring context path `/api`, URL có thể là:

```text
http://localhost:49157/api/orders/ORD-42
```

Ta cần chọn **một cách** thống nhất để mô tả prefix:

- Pact path là `/orders/ORD-42` và target base path là `/api`, nếu cơ chế nối path của Pact version được kiểm tra là phù hợp.
- Hoặc Pact path đã ghi `/api/orders/ORD-42` và target base path là `/`, nếu đó là URL mà consumer thật sự gọi.

**Không đồng thời thêm `/api` vào cả Pact path và target base path** nếu việc ghép đường dẫn khiến request thực trở thành `/api/api/orders/ORD-42`.

### Bảng phân biệt path

| Pact request path | Target base path | Đường dẫn cần nhận được |
|---|---|---|
| `/orders/ORD-42` | `/` | `/orders/ORD-42` |
| `/orders/ORD-42` | `/api` | `/api/orders/ORD-42`, nếu phiên bản target ghép như dự kiến |
| `/api/orders/ORD-42` | `/` | `/api/orders/ORD-42` |
| `/api/orders/ORD-42` | `/api` | Có nguy cơ bị lặp `/api` |

Đừng đoán về dấu `/` cuối, URL encoding hoặc cơ chế nối `path` khi có nhiều tầng proxy. Hãy kiểm tra request mà provider nhận thật sự trong test và thống nhất đường dẫn với giao diện consumer sử dụng.

## 8. Khi nào dùng `HttpsTestTarget`?

Nếu provider chỉ phục vụ **HTTPS** tại địa chỉ mà verifier gọi, request phải đi qua TLS. Ví dụ một Spring Boot instance đã được cấu hình SSL:

```text
https://localhost:52341/orders/ORD-42
```

Cấu hình Pact JVM theo ý tưởng:

```java
import au.com.dius.pact.provider.junit5.HttpsTestTarget;

@BeforeEach
void setUp(PactVerificationContext context) {
    context.setTarget(
        new HttpsTestTarget("localhost", port, "/")
    );
}
```

`HttpsTestTarget` đóng vai trò tương tự `HttpTestTarget` nhưng dùng giao thức HTTPS khi target được thực thi. Cú pháp import/constructor **phải kiểm tra với phiên bản Pact JVM đang sử dụng**. Ví dụ trên biểu diễn cách chọn target HTTPS, không cam kết mọi bản Pact JVM đều có đúng cùng một constructor hoặc cùng cơ chế cấu hình SSL.

**Quan trọng:** Dùng `HttpsTestTarget` không có nghĩa Pact tự cấp chứng chỉ, tin cậy một self-signed certificate hoặc bỏ qua hostname validation. Những vấn đề đó thuộc cấu hình TLS của server và HTTP client của verifier.

## 9. Bật HTTPS ở Spring Boot test server

Để `HttpsTestTarget` hoạt động, ứng dụng provider phải thực sự lắng nghe HTTPS. Một môi trường Spring Boot thử nghiệm có thể cấu hình ở mức ý tưởng như sau:

```yaml
# Ví dụ cấu hình riêng cho môi trường kiểm thử, không phải file cần tạo trong bài.
server:
  port: 0
  ssl:
    enabled: true
    key-store: classpath:certs/provider-test.p12
    key-store-type: PKCS12
    key-store-password: REPLACE_WITH_TEST_SECRET
```

Trong môi trường thực:

- Test keystore phải tồn tại và chứa private key/certificate hợp lệ.
- Password lấy từ cấu hình test có kiểm soát hoặc secret store, không commit mật khẩu thật vào repository.
- `server.port: 0` yêu cầu cổng ngẫu nhiên; `@LocalServerPort` sẽ nhận port được cấp.
- Chứng chỉ phải phù hợp host mà target sử dụng (ví dụ có Subject Alternative Name cho `localhost` nếu verifier gọi `localhost`).
- Trust chain của chứng chỉ phải được verifier chấp nhận qua truststore/cấu hình TLS phù hợp.
- Nếu dùng mutual TLS, verifier cần thêm client certificate theo yêu cầu của server.

Mẫu này chỉ diễn giải điều kiện cần của HTTPS; không thể chạy chỉ với YAML nếu chưa cung cấp keystore, trust configuration và ứng dụng Spring Boot.

### Ví dụ JUnit 5 dùng HTTPS target

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class HttpsOrderProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(
            new HttpsTestTarget("localhost", port, "/")
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Lớp trên cố ý chỉ tập trung vào target; muốn chạy hoàn chỉnh vẫn cần Pact interactions, provider states tương ứng, SSL test config, import và các dependency phù hợp. **Bật SSL là trách nhiệm của Spring/server, chọn HTTPS target là trách nhiệm của Pact verifier.** Cả hai phải nhất quán.

## 10. SSL/TLS: vì sao đúng target vẫn gặp lỗi kết nối?

Với HTTP, client có thể kết nối ngay tới host/port khi server sẵn sàng. Với HTTPS, thêm giai đoạn **TLS handshake** trước khi trao đổi HTTP request/response.

Các lỗi phổ biến:

| Lỗi/triệu chứng | Ý nghĩa có thể | Hướng xử lý |
|---|---|---|
| `SSLHandshakeException` | Không tin cậy certificate chain, phiên bản TLS/cipher không phù hợp, hoặc lỗi mTLS | Kiểm tra certificate, truststore, mTLS và log handshake |
| `PKIX path building failed` | Client không tìm được chuỗi CA tin cậy | Cấu hình truststore test đúng CA/certificate |
| Hostname verification failed | Chứng chỉ không hợp lệ cho host verifier đang dùng | Dùng SAN/hostname phù hợp, không giả mạo host |
| `NotSslRecordException` hoặc lỗi tương tự | Gửi TLS vào port HTTP thường | Dùng HTTP target hoặc bật TLS đúng port |
| Server báo `plain HTTP request sent to HTTPS port` | Gửi HTTP tới cổng HTTPS | Dùng HTTPS target |
| `Connection refused` | Sai port/host hoặc server chưa lắng nghe | Lấy đúng `@LocalServerPort`, kiểm tra readiness |
| Timeout khi handshake | Network, proxy, TLS config hoặc server quá tải | Kiểm tra đường kết nối và timeout có kiểm soát |
| HTTP 404 sau TLS thành công | TLS đã hoạt động, nhưng path/prefix sai | Kiểm tra base path và Pact request path |

Đừng “sửa” lỗi TLS bằng cách **vô hiệu hóa xác minh chứng chỉ toàn cục** hoặc chấp nhận mọi certificate trong bộ HTTP client dùng lại cho ứng dụng production. Cách này có thể che giấu sai cấu hình quan trọng và tạo rủi ro bảo mật.

### Cách cấu hình an toàn hơn cho test

- Dùng chứng chỉ test có SAN phù hợp và được ký bởi một CA test do nhóm quản lý.
- Cấp CA/certificate đó cho **truststore của JVM/verifier trong môi trường test**.
- Nếu cần client certificate, cấu hình keystore dành riêng cho verifier và quyền truy cập an toàn.
- Tách cấu hình TLS kiểm thử khỏi production; không lấy secret thật để chạy contract test.
- Chỉ dùng cơ chế “insecure” nếu có nhu cầu thử nghiệm được phê duyệt, giới hạn trong test process và được chứng minh không làm rò rỉ sang runtime production.

Các system property JVM như `javax.net.ssl.trustStore` và `javax.net.ssl.trustStorePassword` là những cơ chế quen thuộc của Java TLS, nhưng việc Pact target/HTTP client áp dụng chúng thế nào còn phụ thuộc transport implementation. Khi cấu hình, phải xác minh **client đang dùng truststore mong muốn**, không chỉ thấy application test có đặt một property.

## 11. HTTPS termination ở reverse proxy: target nên đặt ở đâu?

Một hệ thống production thường có:

```text
consumer
   |
   | HTTPS
   v
ingress / API gateway / reverse proxy
   |
   | HTTP nội bộ
   v
order-service (Spring Boot)
```

Trong sơ đồ này, có **hai điểm kiểm thử hợp lệ nhưng trả lời hai câu hỏi khác nhau**.

**Provider verification trực tiếp vào Spring Boot:**

```text
HttpTestTarget("localhost", randomPort, "/")
```

Mục tiêu: chứng minh **ứng dụng provider** đáp ứng request/response theo Pact, không phụ thuộc cấu hình TLS hoặc routing của gateway.

**Kiểm thử qua ingress/gateway HTTPS:**

```text
HttpsTestTarget("test-gateway.example", 443, "/orders-api")
```

Mục tiêu: kiểm tra đường truy cập qua gateway, bao gồm routing, path rewrite, một phần header và TLS tại điểm vào, nếu môi trường test thực sự cung cấp gateway.

Kết quả của hai cách **không tương đương**:

- Test trực tiếp có thể pass khi cấu hình gateway đang lỗi.
- Test qua gateway có thể thất bại do TLS/certificate, rate-limit hoặc xác thực mà ứng dụng phía sau không sai.
- Contract verification có thể bổ sung integration test qua gateway, nhưng không tự chứng minh mọi hành vi hạ tầng nếu không đặc tả và chạy đúng tình huống.

**Quyết định target dựa trên ranh giới muốn xác minh**, không chỉ vì URL production bắt đầu bằng `https://`.

## 12. Không nhầm `HttpsTestTarget` với việc kiểm tra toàn bộ bảo mật

HTTPS cung cấp kênh mã hóa và xác thực endpoint khi được cấu hình đúng. Pact verification kiểm tra **hành vi HTTP của ứng dụng theo hợp đồng**, và việc sử dụng HTTPS target chứng tỏ verifier có thể thực hiện request qua TLS tại endpoint được kiểm tra.

Điều đó **không tự động chứng minh**:

- Server đã tắt hết phiên bản TLS/cipher yếu.
- Chứng chỉ production có vòng đời/gia hạn đúng.
- Client thật kiểm tra certificate pinning theo chính sách của nó.
- API phân quyền chính xác với mọi vai trò.
- mTLS identity và access policy của các dịch vụ khác đã hoạt động.
- Token OAuth có scope phù hợp trong mọi tình huống.
- Gateway không để lộ endpoint ngoài ý muốn.

Các trường hợp này cần **security test, TLS configuration test, integration test hoặc vận hành** phù hợp. Nếu consumer cần header `Authorization` trong HTTP contract, Pact có thể kiểm tra cách provider phản hồi theo một số kịch bản xác thực, nhưng không nên dùng token production thật hoặc biến một header có mặt thành bằng chứng phân quyền đầy đủ.

## 13. Provider state vẫn cần thiết khi target đúng

Đặt `HttpTestTarget` hay `HttpsTestTarget` chỉ giải quyết đường kết nối. Nếu Pact yêu cầu response của đơn hàng đã thanh toán nhưng database không có đơn đó, provider verification vẫn có thể trả `404` thay vì `200`.

Giả sử interaction có:

```text
given: "order ORD-42 is paid"
request: GET /orders/ORD-42
response: 200 + status PAID
```

Provider cần thiết lập state:

```java
@State("order ORD-42 is paid")
void preparePaidOrder() {
    fixture.resetOrder("ORD-42");
    fixture.insertPaidOrder("ORD-42", 125000L);
}
```

Ở đây `fixture` là helper minh họa. Nó có thể dùng repository, data builder hoặc API setup nội bộ trong môi trường test.

### Vì sao dữ liệu cần cô lập?

1. Nhiều interaction có thể dùng cùng ID nhưng yêu cầu trạng thái khác nhau.
2. Nhiều job CI chạy song song có thể cùng tạo hoặc xóa bản ghi.
3. Một provider state thất bại có thể khiến người xem nhầm thành lỗi URL/target.
4. Transaction ở thread test không mặc nhiên rollback các thay đổi được xử lý trong HTTP server thread.
5. File/object storage và queue phụ trợ có thể cần cleanup ngoài cơ sở dữ liệu.

Một target có địa chỉ đúng vẫn không giúp test ổn định nếu fixture phụ thuộc dữ liệu chung. Hãy phân biệt **connection failure**, **state setup failure** và **contract mismatch** trong log.

## 14. Không biến target thành dependency trực tiếp của business logic

`HttpTestTarget` và `HttpsTestTarget` thuộc **provider test infrastructure**. Domain/service/controller production không nên biết lớp Pact target.

Cấu trúc tổ chức hợp lý:

```text
src/main/java/
    OrderController
    OrderService
    OrderRepository

src/test/java/
    OrderProviderPactVerificationTest
    OrderFixture
```

Ứng dụng production xử lý request HTTP, xác thực, truy vấn và trả dữ liệu như bình thường. Pact test tạo Spring application context, khởi động server và định hướng verifier tới port đó.

Tương tự, consumer code không nên import `HttpTestTarget`: consumer test có `MockServer` riêng để kiểm tra client. Phân tách này giúp thư viện test không bị kéo vào production artifact và các bước test có thể thay đổi độc lập.

## 15. Maven/Gradle: những dependency cơ bản

Với dự án Spring Boot/JUnit 5, Pact provider tests thường cần artifact provider JUnit 5 phù hợp. Ví dụ **trích đoạn Maven**:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5spring</artifactId>
        <version>REPLACE_WITH_COMPATIBLE_PACT_VERSION</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Và **Gradle Kotlin DSL** trong dự án đã có plugin/BOM Spring Boot:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:REPLACE_WITH_COMPATIBLE_PACT_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

`REPLACE_WITH_COMPATIBLE_PACT_VERSION` là placeholder, không phải phiên bản được tải trực tiếp. Cần chọn phiên bản Pact JVM tương thích với JDK/JUnit/Spring và đúng API target đang dùng. Nếu test không cần tích hợp Spring, có thể sử dụng artifact `au.com.dius.pact.provider:junit5` theo cấu hình thích hợp.

Với Spring Cloud Contract, hệ sinh thái test/stub khác: SCC sinh provider tests dựa trên DSL, không dùng `HttpTestTarget`/`HttpsTestTarget` của Pact JVM như một khối cấu hình chung. Không trộn các class của hai công cụ chỉ vì cả hai đều gọi HTTP.

### Vì sao build xanh chưa đủ?

Một build chỉ thêm dependency nhưng không có `@TestTemplate` phù hợp có thể không chạy verification. Cần xem **số interaction được test**, nguồn Pact, provider state, port đích và kết quả so khớp; không chỉ nhìn dòng `BUILD SUCCESS`.

## 16. Provider verification với server khởi động bên ngoài

Không phải provider nào cũng được khởi động bằng `@SpringBootTest(RANDOM_PORT)`. Có thể chạy provider trong container, môi trường kiểm thử chia sẻ hoặc một tiến trình riêng.

Ví dụ tình huống:

```text
Provider service:
    host = order-service.test.internal
    port = 8080
    protocol = HTTP
    basePath = /api

Pact verifier:
    HttpTestTarget("order-service.test.internal", 8080, "/api")
```

Hoặc:

```text
Provider service:
    host = api.test.example
    port = 443
    protocol = HTTPS
    basePath = /orders

Pact verifier:
    HttpsTestTarget("api.test.example", 443, "/orders")
```

Với target bên ngoài:

- Đảm bảo service đã **ready** trước khi chạy Pact verification.
- Không dùng port local nếu service nằm trong Docker network mà JVM test không truy cập theo cách đó.
- Đừng giả định `localhost` trong container là host hoặc một container khác.
- Các tên host/cổng phải lấy từ cấu hình test có kiểm soát.
- Nếu môi trường shared, dữ liệu provider state và cleanup phải tránh ảnh hưởng test khác.
- Không trỏ contract verification tới môi trường production khi có tương tác có thể ghi dữ liệu, trừ khi có quy trình kiểm soát riêng và test được thiết kế an toàn.

### Chọn host cho container

Trong một CI job, `localhost` luôn chỉ **network namespace của nơi chạy verifier**, không nhất thiết là nơi provider chạy. Nếu verifier và provider ở hai container khác nhau, dùng DNS service/container và port nội bộ được truy cập từ verifier. Nếu chạy JVM test trên host và forward port container, dùng hostname/port đã được publish ra host.

Đây là nguồn phổ biến của lỗi `Connection refused` ngay cả khi provider container được ghi “healthy”.

## 17. Request headers, authentication và host header

Target quyết định đích kết nối, nhưng Pact interaction có thể cần HTTP headers:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
Authorization: Bearer <test-token>
```

Nếu API yêu cầu xác thực, môi trường test cần một chiến lược nhất quán:

- Consumer Pact mô tả header hoặc dạng giá trị mà client phải gửi.
- Provider test có thể dùng token giả được môi trường test chấp nhận hoặc cơ chế authentication test được phép.
- Không chép token thật của môi trường production vào Pact file.
- Nếu cần dynamic token, áp dụng cách tạo/tiêm header phù hợp với Pact JVM version và nguyên tắc bảo mật.
- Kiểm thử quyền truy cập thực tế nên được bổ sung theo các vai trò và trạng thái phù hợp.

### Virtual host và HTTPS

Với HTTPS, hostname có vai trò quan trọng trong **TLS certificate validation và SNI**. Nếu API chỉ phục vụ khi gọi `api.test.example`, việc đổi host thành `127.0.0.1` dù port đã đúng có thể làm handshake hoặc virtual host routing thất bại.

Tránh “sửa” bằng cách tắt hostname verification. Nếu cần kiểm tra server local qua HTTPS, hãy dùng chứng chỉ có SAN cho host thử nghiệm hoặc tổ chức DNS/host mapping và truststore tương ứng.

## 18. Đọc log: target lỗi hay hợp đồng lỗi?

Hãy chia lỗi thành ba lớp:

### Lớp 1 — Không kết nối được

Ví dụ:

```text
Connection refused: localhost/127.0.0.1:8080
```

Kiểm tra host, port, provider readiness, HTTP/HTTPS scheme, proxy, container network. Chưa cần sửa matching rules vì **verifier chưa nhận được response có thể so khớp**.

### Lớp 2 — Kết nối được nhưng API không đúng URL/điều kiện

Ví dụ response `404` vì path sai hoặc provider state không tạo dữ liệu. Kiểm tra target base path, context path, mapping của controller, fixture và request path trong Pact.

Nếu provider trả `401` hoặc `403`, kiểm tra authentication test, quyền, header và handler; không tự quy mọi lỗi status về matcher.

### Lớp 3 — Response thật vi phạm Pact

Ví dụ status `200` và body:

```json
{"id":"ORD-42","status":"PAID","amount":125000}
```

nhưng Pact yêu cầu trường `totalAmount`. Lúc này kết nối và route có thể đều đúng; vấn đề nằm ở **contract compatibility**.

Không nên đổi target khi response thực bị sai kiểu hoặc thiếu field. Nếu provider chủ động đổi API, phải phối hợp với consumer, xác minh các phiên bản liên quan và triển khai theo kế hoạch tương thích.

### Bảng chẩn đoán

| Triệu chứng | Nơi kiểm tra đầu tiên | Điều không nên làm |
|---|---|---|
| `Connection refused` | Port, host, server start, container DNS | Khóa cứng `8080` để né random port |
| Lỗi TLS handshake | HTTPS target, truststore, certificate, hostname | Tắt certificate validation toàn cục |
| `404` cho mọi interaction | Base path, context path, route mapping | Tự đổi Pact path khi chưa biết consumer gọi gì |
| `404` chỉ với một interaction | Provider state/fixture hoặc request resource ID | Đổi status expectation từ 200 thành 404 ngay |
| `401/403` | Security, test token, header, role | Dùng token production trong Pact |
| `500` | Exception/log provider, dữ liệu fixture | Nới matcher body để che lỗi |
| Body thiếu field | Provider serializer/API behavior | Kết luận do `HttpTestTarget` sai giao thức |
| Pact không có interaction | Provider name, Pact source/selector/Broker | Đánh dấu pass vì “0 tests” |
| Test pass nhưng không gọi ứng dụng thật | Target đang chỉ về stub/mock | Xem kết quả là provider verification hợp lệ |

## 19. Quan hệ giữa target và Pact Broker

Pact Broker không phải HTTP target của ứng dụng provider; nó cung cấp các Pact để verifier biết **cần kiểm tra những interaction nào**.

Một luồng rõ ràng:

```mermaid
flowchart TD
    A["Consumer test"] --> B["Publish Pact kèm consumer version"]
    B --> C["Pact Broker"]
    D["Provider build/test version"] --> E["Provider verification"]
    C --> E
    E --> F{"Chọn target"}
    F -->|HTTP| G["HttpTestTarget"]
    F -->|HTTPS| H["HttpsTestTarget"]
    G --> I["Provider đang chạy"]
    H --> I
    I --> J["So response thực với Pact"]
    J --> K["Publish verification + provider version"]
    K --> C
    C --> L["Đánh giá khả năng deploy"]
```

Ở pipeline provider:

1. Khởi động đúng ứng dụng/provider version.
2. Chuẩn bị network và HTTP/HTTPS target tương ứng.
3. Lấy những Pact liên quan qua Broker hoặc nguồn đã chọn.
4. Chạy provider verification với provider state và target.
5. Publish kết quả gắn với **provider version**.
6. Dùng kết quả để đánh giá những consumer/provider versions dự kiến cùng hoạt động.

Một verification pass trên **provider version cũ** không phải bằng chứng cho provider version mới. Cũng vậy, chuyển target sang gateway khác sau khi test pass có thể làm thay đổi ranh giới được xác minh; cần mô tả rõ environment và target đã chạy.

## 20. Kết nối với `can-i-deploy` và các thay đổi API

Khi Pact Broker hỗ trợ kiểm tra tương thích theo phiên bản, một quyết định triển khai có thể dựa vào:

- Consumer version đang hoặc sẽ chạy trong môi trường.
- Provider version sắp triển khai.
- Các Pact liên quan và verification results đúng phiên bản.
- Thông tin environment/deployment được cập nhật.

`can-i-deploy` dựa vào **bằng chứng verification** đã xuất bản. Nó không tự gửi request tới `HttpTestTarget` hay `HttpsTestTarget` tại thời điểm đánh giá. Vì vậy, nếu provider pipeline đã “pass” nhưng không publish kết quả đúng version, Broker có thể chưa có bằng chứng tương thích.

Ngược lại, nếu test chỉ gọi một server demo không tương ứng với build release, verification được publish cũng không nên dùng như bằng chứng triển khai an toàn. **Nguồn Pact, provider build và test target phải được truy vết cùng một quy trình.**

## 21. So sánh Pact target với một số công cụ khác

Trong hệ Java/Spring:

| Công cụ/cơ chế | Đích của kiểm thử | Khác `HttpTestTarget`/`HttpsTestTarget` thế nào? |
|---|---|---|
| Pact consumer `MockServer` | Server giả lập nhận request từ client thật | Không xác minh provider thực |
| Pact provider `HttpTestTarget` | Provider HTTP thật | Tạo đường đi để verifier gửi request |
| Pact provider `HttpsTestTarget` | Provider HTTPS thật | Cũng gửi tới provider nhưng cần TLS phù hợp |
| Spring `MockMvc` | MVC layer trong application context, có thể không dùng network socket | Không cần host/port HTTP thật cho cùng kiểu test |
| Spring `WebTestClient`/`TestRestTemplate` | HTTP client test ứng dụng theo cấu hình | Là công cụ gọi API, không tự thực thi Pact verification |
| Spring Cloud Contract Verifier | Test provider được sinh từ contract DSL | Hệ công cụ và cách cấu hình riêng, không dùng Pact target |
| Pact Broker | Kho Pact/version/verification | Không phải server cung cấp endpoint nghiệp vụ |

Không nên dùng một Pact `MockServer` ở vị trí target cho provider chỉ vì cả hai đều là HTTP server. Dùng `MockMvc` cũng không đồng nghĩa Pact `HttpTestTarget` tự động kết nối được; phải chọn loại target tương ứng với cách ứng dụng được chạy.

## 22. Tình huống thực hành: chọn target đúng

Có bốn môi trường kiểm thử:

**A. Spring Boot chạy với RANDOM_PORT và HTTP.**

```text
@LocalServerPort = 49157
server.ssl.enabled = false
```

**Đáp án:** `HttpTestTarget("localhost", 49157, "/")`.

**B. Spring Boot bật TLS trực tiếp trên RANDOM_PORT.**

```text
@LocalServerPort = 52341
server.ssl.enabled = true
test certificate có SAN localhost
```

**Đáp án:** `HttpsTestTarget("localhost", 52341, "/")` trong phiên bản hỗ trợ, đồng thời cấu hình truststore/SSL phù hợp.

**C. Ứng dụng HTTP chỉ nhận ở `/api/v1`.**

```text
provider HTTP port = 49157
controller route = /api/v1/orders/ORD-42
Pact path = /orders/ORD-42
```

**Đáp án:** Có thể dùng `HttpTestTarget("localhost", 49157, "/api/v1")` nếu version target ghép path đúng. Hoặc sửa cách mô tả contract/context path theo **giao diện consumer thực sự sử dụng**. Kiểm tra request cuối cùng để không lặp prefix.

**D. Ingress HTTPS kết nối tới Spring Boot qua HTTP nội bộ.**

```text
external = https://api.test.example/orders
internal = http://order-service:8080/
```

**Đáp án:** Dùng `HttpTestTarget` nếu mục tiêu chỉ là verification trực tiếp provider nội bộ. Dùng `HttpsTestTarget` nếu muốn xác minh endpoint qua ingress HTTPS. Phải bảo đảm hostname/TLS/base path phù hợp với hướng đã chọn.

### Bài tập bổ sung

Đoạn test:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", 8080, "/api")
        );
    }
}
```

Hãy xác định lỗi:

1. `RANDOM_PORT` được dùng nhưng target khóa cứng `8080`.
2. Prefix `/api` có thể đúng hoặc sai tùy Pact path và server context path.
3. Nếu app bật HTTPS, HTTP target là sai giao thức.
4. Đoạn test chưa có `@Provider`, Pact source, `@TestTemplate` và `verifyInteraction()` nên chưa phải provider verification hoàn chỉnh.

Cách sửa port cho HTTP test:

```java
@BeforeEach
void before(PactVerificationContext context) {
    context.setTarget(
        new HttpTestTarget("localhost", port, "/api")
    );
}
```

Đây chỉ là sửa **đích kết nối**. Vẫn phải hoàn thiện phần Pact verification và xác minh base path thực.

## 23. Checklist trước khi chạy provider verification

- [ ] Đã đọc Pact interaction và xác nhận provider name trùng `@Provider`.
- [ ] Đã chọn Pact source đúng với các consumer versions liên quan.
- [ ] `@SpringBootTest(RANDOM_PORT)` khởi động embedded web server nếu kiểm tra ứng dụng Spring tại local.
- [ ] Target nhận **`@LocalServerPort`**, không giả định `8080` khi random port.
- [ ] `HttpTestTarget` dùng cho HTTP thật; `HttpsTestTarget` dùng cho HTTPS thật theo phiên bản hỗ trợ.
- [ ] Với HTTPS, certificate, SAN, truststore, TLS version và mTLS (nếu có) được cấu hình đúng, không tắt xác minh bảo mật bừa bãi.
- [ ] Base path của target và request path của Pact không bị lặp/mất prefix.
- [ ] Với container/CI, `localhost`, hostname và port được hiểu theo network namespace thực.
- [ ] `PactVerificationContext.setTarget(...)` được gọi trước `verifyInteraction()`.
- [ ] `@TestTemplate` với Pact JUnit 5 extension thực sự chạy từng interaction.
- [ ] Provider state tạo dữ liệu xác định, cô lập và có cleanup khi cần.
- [ ] Target trỏ tới ứng dụng provider **thật** đúng build, không phải stub, Pact Broker hoặc mock server consumer.
- [ ] Khi fail, phân biệt lỗi kết nối/TLS, path/fixture và response vi phạm matching rules.
- [ ] Kết quả được publish với provider version đúng, giúp Pact Broker/CI/CD quyết định triển khai.
- [ ] Những yêu cầu về gateway, hiệu năng, security hoặc TLS ngoài phạm vi contract được kiểm tra ở tầng thích hợp.

**Ghi nhớ:** `HttpTestTarget` và `HttpsTestTarget` là cầu nối giữa **Pact provider verifier** và **ứng dụng provider đang chạy**. Cả hai cần đúng host, port và base path; HTTPS còn yêu cầu thiết lập TLS tin cậy. Với Spring Boot, kết hợp `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort` và `context.setTarget(...)` giúp test độc lập với cổng cố định. Một target cấu hình đúng giúp Pact thực sự phát hiện breaking change ở ranh giới HTTP; dữ liệu provider state, matching rules, Pact Broker và CI/CD mới hoàn thiện bằng chứng tương thích của các phiên bản triển khai.
