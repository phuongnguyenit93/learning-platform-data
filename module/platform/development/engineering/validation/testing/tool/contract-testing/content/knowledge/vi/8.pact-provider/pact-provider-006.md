# Chạy provider thật với cổng động trong kiểm thử

Trong **Pact provider verification**, consumer đã công bố kỳ vọng về HTTP request và response. Nhiệm vụ của provider là chứng minh **mã API đang được kiểm thử thực sự đáp ứng những tương tác đó**. Với một dịch vụ Java/Spring, cách kiểm tra có giá trị cao là khởi động ứng dụng Spring Boot bằng máy chủ HTTP thật, để hệ điều hành cấp **cổng động**, rồi yêu cầu Pact gửi request tới đúng cổng mà ứng dụng vừa mở.

Cách làm này quan trọng trong CI/CD: nhiều job có thể chạy trên cùng máy hoặc nhiều tiến trình test có thể khởi động song song. Cố định cổng `8080` khiến chúng dễ đụng nhau; đoán trước một cổng “còn trống” cũng có nguy cơ bị tiến trình khác chiếm trước lúc máy chủ bind. `@SpringBootTest(webEnvironment = RANDOM_PORT)` cùng `@LocalServerPort` giải quyết vấn đề chọn cổng và kết nối Pact verifier với **server thật của bản build hiện tại**.

Bài học tập trung vào việc cấu hình target đúng, cô lập provider state và phân biệt kiểm thử HTTP thực với mô phỏng MVC. Đây là một phần của quy trình contract testing dùng **Pact JVM, Pact Broker và Spring Cloud Contract**: consumer viết tương tác, provider xác minh, artifact và kết quả được gắn phiên bản để phát hiện thay đổi làm hỏng tích hợp trước khi triển khai.

## 1. Provider verification đang kiểm tra điều gì?

Giả sử `checkout-service` (consumer) gọi `order-service` (provider):

```http
GET /v1/orders/ORD-42
Accept: application/json
```

Pact được sinh từ consumer test mô tả một trường hợp:

```text
Given: "order ORD-42 is paid"
Request: GET /v1/orders/ORD-42
Response:
  status = 200
  Content-Type = application/json
  body.orderId: string
  body.status: exact "PAID"
  body.totalCents: integer
  body.currency: exact "VND"
```

Khi provider verification chạy, Pact cần:

1. Có một phiên bản provider đang lắng nghe HTTP.
2. Chuẩn bị trạng thái “order ORD-42 is paid”.
3. Gửi chính request từ pact vào server đó.
4. So sánh status, header và response body thực với matcher trong pact.
5. Báo kết quả cho build và, nếu được cấu hình, công bố kết quả gắn **phiên bản provider** lên Pact Broker.

Sơ đồ đường đi:

```mermaid
flowchart LR
  B["Pact Broker<br/>hợp đồng từ consumer"] --> V["Pact verifier<br/>JUnit 5"]
  V -->|"HTTP request tới localhost:cổng động"| S["Spring Boot server thật"]
  S --> C["Controller → Service → Serialization"]
  C -->|"HTTP response"| V
  F["Provider state / test fixture"] -->|"chuẩn bị dữ liệu"| S
  V --> R["Kết quả xác minh<br/>phiên bản provider"]
```

Ở đây, *provider thật* nghĩa là code ứng dụng và HTTP server thật của provider được khởi chạy trong **môi trường test**. Nó không đồng nghĩa gọi production, không bắt buộc dùng database production, và không tự bảo đảm mọi dependency bên ngoài đều là bản thật. Có thể thay thế các dịch vụ phụ bằng test double có kiểm soát nếu không làm vô hiệu hành vi API cần xác minh.

## 2. Vì sao chọn cổng động thay cho 8080?

Hãy so sánh ba cách chọn cổng:

| Cách chạy | Đặc điểm | Rủi ro |
|---|---|---|
| `server.port=8080` cố định | Dễ thử thủ công trên laptop | Đụng cổng khi CI chạy song song hoặc khi ứng dụng khác đang chạy |
| Tự tìm “cổng trống” rồi cấu hình app dùng cổng đó | Có vẻ linh hoạt | Khoảng thời gian giữa kiểm tra và bind có thể khiến cổng bị chiếm |
| `RANDOM_PORT` hoặc cấu hình `server.port=0` cho server test | Hệ điều hành cấp cổng khi server bind | Cần **lấy lại cổng thực tế** sau khi server khởi động |

`server.port=0` yêu cầu server socket sử dụng cổng được hệ điều hành chọn. Trong một test Spring Boot:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {
    @LocalServerPort
    int port;
}
```

`RANDOM_PORT` tạo một web environment có server nhúng chạy trên cổng khả dụng. `@LocalServerPort` nhận **số cổng đã được cấp thực tế**; nó không đại diện cho “cổng 0” và không phải một số ngẫu nhiên ta tự sinh.

Ví dụ, job A có thể được cấp `53126`, job B được cấp `53127`; con số cụ thể không quan trọng. Điều cần bảo đảm là Pact verifier dùng **đúng cổng của instance provider mà test hiện tại đã mở**.

### Không nhầm ba địa chỉ

- `localhost:8080` là cổng mặc định/cấu hình của một ứng dụng khác, không mặc nhiên là test server.
- `localhost:0` không phải địa chỉ dùng để gửi request; số `0` chỉ có ý nghĩa lúc yêu cầu hệ điều hành chọn cổng để bind.
- `localhost:<giá trị @LocalServerPort>` là địa chỉ mà Pact verifier dùng nếu verifier và Spring Boot server chạy trong cùng không gian mạng của tiến trình test.

Khi verifier chạy bên trong container khác với provider, `localhost` có thể chỉ **chính container của verifier**, không phải provider. Khi đó phải dùng host hoặc service name có thể truy cập từ verifier và ánh xạ cổng phù hợp. Cổng động không tự giải quyết bài toán định tuyến giữa các container.

## 3. Cấu trúc project Java/Spring nên tách gì?

Ví dụ sắp xếp mã ở repository `order-service`:

```text
order-service/
├── src/main/java/com/acme/orders/
│   ├── OrderServiceApplication.java
│   ├── api/OrderController.java
│   ├── application/OrderQueryService.java
│   └── persistence/OrderRepository.java
├── src/test/java/com/acme/orders/
│   ├── pact/OrderProviderPactVerificationTest.java
│   └── pact/OrderTestFixture.java
└── src/test/resources/
    └── application-test.yml  # cấu hình tài nguyên test, nếu có
```

Trong cách tổ chức này:

- `OrderController` và các bean Spring trong `src/main` là **mã provider thực tế** cần kiểm tra.
- `OrderProviderPactVerificationTest` khởi tạo server thật, cấu hình Pact target và định nghĩa phương thức xác minh.
- `OrderTestFixture` chỉ phục vụ **provider state**, không phải public API, cũng không phải mã client của consumer.
- Pact JSON được tạo bởi consumer test và lấy qua Pact Broker hoặc nguồn pact được cấu hình; provider không tự sửa pact để khớp implementation.
- Cấu hình database, cổng và credential cho test nằm trong phạm vi test/CI, không cố định trong hợp đồng.

Consumer có thể đặt Pact JSON trong artifact của build riêng. Provider verification chỉ cần đọc các interaction phù hợp để chạy trên provider. Đây là sự tách biệt quan trọng cho việc triển khai độc lập.

## 4. Ví dụ hoàn chỉnh về mặt cấu trúc: JUnit 5 + Spring Boot + Pact JVM

Mẫu sau thể hiện lõi của một lớp kiểm thử provider HTTP. Nó dùng Pact JVM với JUnit 5, Spring Boot và một fixture thuộc code kiểm thử của provider. **Phiên bản cụ thể của annotation/import và cấu hình kết nối Broker cần được đối chiếu với thư viện mà dự án đang dùng.**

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
    OrderTestFixture fixture;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        // Target được thiết lập sau khi Spring Boot cấp cổng.
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void orderIsPaid() {
        // Fixture phía provider; dữ liệu phải thấy được từ request HTTP.
        fixture.ensurePaidOrder("ORD-42", 125000L, "VND");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Để dùng mẫu trong dự án thật, cần có dependency Pact provider JUnit 5 và Spring Boot Test tương thích với phiên bản runtime, cùng một `OrderTestFixture` do dự án tự định nghĩa. `@PactBroker` yêu cầu cấu hình nguồn pact, authentication và lựa chọn pact thông qua cơ chế được phiên bản thư viện hỗ trợ; không nên đưa token bí mật trực tiếp vào mã.

Ở một số dòng Spring Boot cũ hơn, package của `@LocalServerPort` khác với import trên. Import `org.springframework.boot.test.web.server.LocalServerPort` minh họa cách thường dùng với Spring Boot 3.x; cần kiểm tra đúng phiên bản Spring Boot đã khóa trước khi copy code.

### 4.1. Giải thích vai trò từng annotation

| Annotation/thành phần | Vai trò |
|---|---|
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Khởi động Spring ApplicationContext cùng embedded HTTP server trên cổng được cấp động |
| `@LocalServerPort` | Inject cổng HTTP thực tế của server sau khi đã khởi tạo |
| `@Provider("order-service")` | Xác định danh tính provider khớp tên trong pact |
| `@PactBroker` | Yêu cầu Pact verifier lấy hợp đồng từ Broker theo cấu hình liên quan |
| `@BeforeEach` | Thiết lập target mới cho mỗi invocation; dùng cổng thật mà server đã bind |
| `new HttpTestTarget("localhost", port)` | Chỉ cho verifier gửi HTTP request đến ứng dụng test đang chạy |
| `@State(...)` | Định nghĩa cách đưa provider vào điều kiện mà pact yêu cầu |
| `@TestTemplate` + extension | Cho phép chạy từng interaction từ các pact được tải |
| `context.verifyInteraction()` | Thực thi request/response verification đối với interaction hiện tại |

**Điểm mấu chốt là `setTarget` nằm trong giai đoạn test khi Spring context đã sẵn sàng và cổng đã được inject.** Không nên đặt `new HttpTestTarget("localhost", 8080)` trong một cấu hình tĩnh rồi mong nó tự nhận cổng ngẫu nhiên.

### 4.2. Vì sao `@TestTemplate` thay vì chỉ `@Test`?

Pact provider verification thường cần chạy **nhiều interaction** được đọc từ pact. Extension của Pact tạo invocation tương ứng cho từng interaction, rồi `context.verifyInteraction()` gửi request và đối chiếu kết quả. `@TestTemplate` phối hợp với `PactVerificationInvocationContextProvider` để thực hiện cơ chế đó.

Một `@Test` thông thường tự gọi `GET` và assert `200` có thể là integration test tốt, nhưng không tự động xác minh tất cả interaction của consumer. Tương tự, việc test class khởi động Spring thành công không chứng minh pact nào đã được tải và xác minh.

### 4.3. Fixture là ví dụ, không phải API của Pact

`OrderTestFixture` không phải class Pact cung cấp. Đó là mã của provider, có trách nhiệm chuẩn bị dữ liệu đủ để interaction được kiểm tra. Ví dụ về ý tưởng:

```java
// Pseudocode: interface fixture thuộc test của provider.
interface OrderTestFixture {
    void ensurePaidOrder(String id, long totalCents, String currency);
}
```

Implementation có thể ghi vào test database, dùng repository của provider hoặc cấu hình mock dependency của provider trong một môi trường kiểm thử được kiểm soát. Dù dùng cách nào, khi Pact gửi HTTP request, controller phải **đọc được đúng trạng thái đã chuẩn bị**.

## 5. Provider state và luồng HTTP thật có thể chạy ở những thread khác nhau

Đây là một lỗi khó thấy khi chuyển từ MockMvc sang `RANDOM_PORT`.

Với server HTTP thật, test code gọi `@State` và request do Pact gửi có thể chạy trong **hai thread khác nhau**; nếu có transaction bao quanh test method, dữ liệu chưa commit trong thread test thường không tự động xuất hiện trong transaction của request xử lý tại server.

Ví dụ lỗi:

```text
Thread test:
  @State tạo đơn ORD-42 trong transaction chưa commit
  Pact gửi GET /v1/orders/ORD-42

Thread HTTP server:
  controller đọc database
  không nhìn thấy ORD-42
  trả 404 thay vì 200
```

Nếu test sử dụng `@Transactional` để tự rollback sau mỗi phương thức, cần lưu ý rằng giao dịch của request HTTP **không tự dùng chung transaction test**. Đừng giả định “đã gọi repository.save()” đồng nghĩa server thread chắc chắn nhìn thấy dữ liệu trong mọi cấu hình transaction.

Một số phương án phù hợp:

1. **Chuẩn bị và commit dữ liệu trước khi HTTP request đến.** Fixture có thể gọi service/repository với transaction riêng được commit khi state handler kết thúc.
2. **Dùng database test riêng hoặc container test.** Mỗi test suite có tài nguyên cô lập và cách reset state xác định.
3. **Dọn dữ liệu sau interaction hoặc trước state tiếp theo.** Tránh các interaction phụ thuộc vào thứ tự chạy.
4. **Dùng fixture có tính idempotent.** Chạy lại state “order paid” vẫn tạo cùng điều kiện, không phát sinh dữ liệu trùng gây xung đột.
5. **Quản lý đồng thời rõ ràng.** Nếu job chạy song song dùng chung database, phải tách namespace/schema/database hoặc ID fixture, thay vì chỉ tách cổng HTTP.

Cổng động chỉ cô lập **socket lắng nghe**. Nó **không tự cô lập database, Redis, message broker, cache, file fixture hoặc trạng thái singleton**. Đây là hai bài toán độc lập cần xử lý.

## 6. Cách xác nhận Pact thực sự gọi đúng server

Có thể suy luận đường request theo từng bước:

```text
Spring TestContext khởi tạo
    ↓
Embedded server bind cổng thật (ví dụ 54721)
    ↓
@LocalServerPort nhận 54721
    ↓
@BeforeEach: context.setTarget(HttpTestTarget("localhost", 54721))
    ↓
@State: tạo "order ORD-42 is paid"
    ↓
Pact verifier gửi GET http://localhost:54721/v1/orders/ORD-42
    ↓
Spring Security/filter → DispatcherServlet → Controller → Service
    ↓
Response thật → Pact matching engine
```

Nếu ứng dụng có context path khác mặc định, đường dẫn Pact và target phải được cấu hình nhất quán với đường dẫn HTTP có thể truy cập. Ví dụ ứng dụng phục vụ dưới `/api` nhưng pact yêu cầu `/v1/orders`; test có thể trả `404` vì đường dẫn thực là `/api/v1/orders`. Đừng sửa đường dẫn trong pact tùy tiện chỉ để test pass; cần xác định contract công khai mà consumer thực sự gọi và cấu hình server/target đúng với contract đó.

Đối với HTTPS, host, scheme, TLS và certificate trust có thể cần cấu hình riêng theo Pact JVM/HttpTestTarget đang dùng. Không được mặc định một target HTTP đơn giản đã kiểm tra cả reverse proxy, API gateway hoặc termination TLS của production.

### Kiểm tra phạm vi server được khởi động

Với `RANDOM_PORT`, ứng dụng thường chạy embedded servlet container (như Tomcat) hoặc reactive server nếu là ứng dụng WebFlux phù hợp. Request đi qua HTTP stack và các filter của Spring. Vì thế test có thể phát hiện:

- Controller sai `@RequestMapping` hoặc `@GetMapping`.
- Sai path variable, query parameter và header.
- Lỗi serialization JSON bằng message converter thật.
- Sai HTTP status hoặc `Content-Type`.
- Lỗi validation/exception handling ảnh hưởng response.
- Một số lỗi Spring Security/filter có tác động tới request pact.

Nhưng test **không tự bảo đảm** gateway, DNS, service discovery, container networking, WAF, mTLS hoặc chính sách production bên ngoài tiến trình đã hoạt động. Những phần đó cần integration/end-to-end test ở môi trường tương ứng.

## 7. So sánh với MockMvc: đều có ích, nhưng không giống nhau

Trong Spring, có thể xác minh pact bằng một target mô phỏng `MockMvc` hoặc bằng HTTP server thật. Đây là hai chiến lược khác nhau.

| Tiêu chí | HTTP thật + `RANDOM_PORT` | MockMvc target |
|---|---|---|
| Máy chủ lắng nghe socket | Có | Không bắt buộc |
| Cần cổng HTTP | Có, lấy bằng `@LocalServerPort` | Không cần |
| Pact target | `HttpTestTarget` | Target adapter dành cho MockMvc nếu integration đang dùng hỗ trợ |
| Phần đường đi được kiểm tra | HTTP transport + web stack của app | Request handling trong Spring MVC mà MockMvc mô phỏng |
| Mức chi phí test | Thường cao hơn | Thường nhanh/gọn hơn |
| Có thể kiểm tra URL và socket thật | Có | Không |
| Cần cấu hình network | Có | Không cần cổng mạng |
| Phù hợp | Muốn xác minh provider chạy như ứng dụng HTTP thật | Muốn chạy nhanh một phần web layer có kiểm soát |

`@WebMvcTest` hoặc `@SpringBootTest(webEnvironment = MOCK)` không khởi động một embedded HTTP server trên cổng động như `RANDOM_PORT`. Nếu dùng `@LocalServerPort` trong chế độ không mở server, sẽ không có cổng thực tế phù hợp để đưa vào `HttpTestTarget`.

**Không trộn hai chiến lược** bằng cách khởi động context dạng MOCK nhưng đặt `HttpTestTarget("localhost", 8080)`. Lúc đó verifier có thể kết nối một ứng dụng khác đang chạy ở cổng 8080 và báo kết quả “xanh” cho **nhầm build provider**.

Ngược lại, MockMvc target không phải “test giả” nếu bài toán là xác minh request mapping và response MVC. Nó chỉ có **phạm vi bảo đảm khác**. Hãy chọn cách chạy dựa trên ranh giới muốn kiểm tra và khả năng/test mode của Pact JVM ở phiên bản dự án.

## 8. Spring Boot context, port lifecycle và chạy song song

### 8.1. Cổng có thể thay đổi giữa các lần chạy

Nếu một test suite hôm nay dùng cổng `54721`, không được cache giá trị đó để dùng cho ngày mai. Ngay cả trong cùng build, một Spring context bị khởi động lại có thể được cấp cổng khác.

Các lỗi thường thấy:

- Lưu cổng vào một biến `static` trước khi ApplicationContext khởi động.
- Dùng cổng từ `application.yml` mặc dù test đã bật `RANDOM_PORT`.
- Lấy cổng từ log của một test trước.
- Đặt Pact target trong `@BeforeAll` nhưng tại thời điểm đó chưa có cổng đã inject.
- Dùng một port property do pipeline cung cấp và vô tình ghi đè cấu hình động.

Một nguyên tắc an toàn là **lấy cổng từ ứng dụng test tại runtime, rồi truyền ngay vào Pact target của invocation hiện tại**.

### 8.2. Context caching không có nghĩa không cần cô lập state

Spring TestContext có thể tái sử dụng ApplicationContext giữa các test class có cấu hình tương thích. Điều này giúp tiết kiệm thời gian khởi động, nhưng một số bean singleton, cache, database fixture hoặc mock configuration có thể giữ state giữa các interaction.

Dù context được dùng lại, mỗi provider state vẫn phải được chuẩn bị ổn định. Nếu state “order paid” phụ thuộc vào một test trước đó đã tạo đơn, test có thể pass khi chạy cả suite nhưng fail khi chạy đơn lẻ.

### 8.3. Cổng động không thay thế quản lý parallelism

Khi CI bật chạy test song song, mỗi server instance thường có thể được cấp một cổng riêng. Tuy nhiên:

- Hai instance vẫn có thể truy cập cùng database.
- Một broker hoặc cache bên ngoài có thể dùng cùng tên topic/key.
- Fixture có thể ghi cùng ID `ORD-42`.
- Test context có thể chia sẻ resource khác ngoài socket.
- Giới hạn tài nguyên CPU/memory có thể làm test chậm hoặc timeout.

Do đó, `RANDOM_PORT` giải quyết đụng cổng, không tự giải quyết tranh chấp tài nguyên. Với provider verification có side effects, cần tính đến isolation và cleanup trong provider state, hoặc hạn chế concurrency khi môi trường chưa đáp ứng.

## 9. Cấu hình authentication và filter khi chạy HTTP thật

Một server Spring Boot thật có thể áp dụng security filter, authentication, authorization và validation. Khi bật `RANDOM_PORT`, những cơ chế đó có thể được thực thi trong request Pact. Nếu pact của consumer dự kiến gửi `Authorization` hay một header tenant, verifier cần gửi request phù hợp với contract.

Ví dụ:

```http
GET /v1/orders/ORD-42
Authorization: Bearer <test-token>
Accept: application/json
```

Đây là trường hợp cần chọn rõ chính sách:

- Nếu **header auth là một phần giao tiếp consumer thực gửi**, pact có thể mô tả header và matcher thích hợp. Tránh khóa token thật hoặc token hết hạn vào contract.
- Nếu provider test dùng **test security configuration** hoặc token thử nghiệm, phải bảo đảm nó không thay đổi ngữ nghĩa API đang được kiểm tra.
- Nếu test nhận `401` thay vì `200`, kiểm tra security/filter và request của pact trước khi nghi ngờ matcher response.
- Đừng vô hiệu hóa toàn bộ filter chỉ để verification xanh nếu consumer thực sự phụ thuộc vào hành vi của chúng.

Một provider contract test không thay thế security test toàn diện; nhưng nó có thể phát hiện việc endpoint bị chặn, header thiếu hoặc response lỗi do cấu hình bảo mật thay đổi.

## 10. Kết nối Pact Broker mà không làm mất khả năng tái tạo

Ví dụ lớp kiểm thử dùng `@PactBroker`, tức Pact verifier phải biết nguồn pact ở đâu. Các thành phần cấu hình thường cần:

1. Broker URL hoặc cơ chế kết nối tương ứng.
2. Credential/token được CI cung cấp qua secret store.
3. Selector để chọn pact liên quan tới **các phiên bản consumer** cần hỗ trợ.
4. Provider application version của build đang được verify.
5. Cách công bố verification result từ provider CI.
6. Deployment/environment information cho quyết định tương thích khi dùng `can-i-deploy`.

Không nên nhầm **cổng server đang chạy** với **URL Pact Broker**. Đây là hai địa chỉ phục vụ hai mục đích khác nhau:

```text
Pact Broker URL:
  nơi Pact verifier tải hợp đồng và công bố kết quả

Provider test target:
  http://localhost:<cổng động do Spring Boot cấp>
  nơi verifier gửi từng HTTP interaction
```

Nếu Pact Broker sẵn sàng nhưng provider target sai cổng, việc tải pact vẫn thành công, còn verification có thể lỗi kết nối hoặc gọi nhầm server. Nếu provider trả đúng response nhưng metadata phiên bản gắn sai, kết quả không đủ đáng tin cho quyết định triển khai.

### Kết quả xanh phải thuộc đúng version

Một luồng CI/CD thường là:

```text
Consumer:
  client test → sinh pact → publish theo consumer version

Provider:
  build order-service version P
  → khởi động Spring Boot RANDOM_PORT
  → lấy pact phù hợp
  → chạy HTTP provider verification
  → publish kết quả gắn provider version P

Trước deploy:
  đối chiếu bằng chứng tương thích theo môi trường/phiên bản
```

Pact Broker và `can-i-deploy` hỗ trợ đánh giá tương thích trên cơ sở hợp đồng và kết quả đã công bố. Chúng không tự biết test có gọi **nhầm một server ở 8080** hoặc fixture có đang dùng dữ liệu production hay không. Việc cấu hình `HttpTestTarget` đúng cổng ứng dụng test là một phần quan trọng của độ tin cậy bằng chứng.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý ở đúng lớp |
|---|---|---|
| `Connection refused` | Verifier gửi đến 8080/cổng cũ; server chưa chạy hoặc sai host | Dùng `@LocalServerPort`, thiết lập `HttpTestTarget` sau khi server bind |
| Test vẫn gọi `localhost:8080` | Hard-code target trong config hoặc annotation | Bỏ cổng cố định, truyền cổng do Spring Boot cấp |
| `port = 0` khi gửi request | Đọc port quá sớm hoặc cấu hình không mở server | Bảo đảm dùng `RANDOM_PORT` và inject cổng sau khi context sẵn sàng |
| HTTP `404` | Sai context path/base path, path variable hoặc resource chưa tồn tại | So khớp URL pact với public API và kiểm tra provider state |
| HTTP `401/403` | Security filter cần header/token phù hợp | Kiểm tra giao ước auth và test security setup |
| Trả `404` dù fixture vừa `save()` | Dữ liệu chưa commit hoặc request dùng database khác | Kiểm tra transaction, database URL, commit và isolation |
| Verification fail ngẫu nhiên | Shared fixture, chạy song song, external dependency không ổn định | Cô lập state/tài nguyên; cleanup có thể tái tạo |
| Chạy riêng pass, chạy cả suite fail | Context/cache/test data rò rỉ | Reset state hoặc làm fixture idempotent |
| Test báo xanh nhưng không có interaction được chạy | Pact selector rỗng hoặc cấu hình loader sai | Xem số interaction được chọn và kết quả invocation, không chỉ exit code |
| Local pass, CI fail | CI thiếu Broker credential, khác container network hoặc dependency | So sánh config runtime, nguồn pact, network và secret |
| Provider chạy đúng nhưng Broker thiếu kết quả | Chưa bật publish hoặc provider version không được truyền đúng | Kiểm tra cấu hình publish và build identifier |
| Pact dùng `GET /api/v1/orders` nhưng server phục vụ `/v1/orders` | Chênh lệch public route/context path | Làm rõ contract công khai, không tự sửa pact để che sai lệch |

### Phân biệt lỗi của provider và lỗi thiết lập test

Khi Pact báo mismatch, đặt các câu hỏi theo thứ tự:

1. Request đã đến **đúng instance provider của build hiện tại** chưa?
2. Host, cổng, scheme và base path có đúng không?
3. Pact đã tải đúng consumer/version/interaction chưa?
4. `@State` đã chuẩn bị dữ liệu mà server thread nhìn thấy chưa?
5. HTTP status, header và body có khớp với pact không?
6. Nếu sai, đó là lỗi thực của API hay kỳ vọng cần được consumer cập nhật?
7. Kết quả verification đã gắn với đúng provider version chưa?

Đừng vội nới matcher hoặc sửa pact nếu lỗi thực chất là cổng sai hoặc dữ liệu fixture chưa commit. Ngược lại, cũng không nên thay đổi fixture để che một thay đổi phá vỡ hợp đồng mà consumer đang sử dụng.

## 12. Bài thực hành có cấu trúc

Giả sử cần kiểm chứng `order-service` với ba interaction đã có từ consumer:

| Interaction | Provider state | Kỳ vọng |
|---|---|---|
| Đọc đơn đã thanh toán | `order ORD-42 is paid` | 200, `status=PAID`, tổng tiền integer |
| Đọc đơn không tồn tại | `order ORD-404 is absent` | 404 và mã lỗi phù hợp |
| Đọc đơn đang chờ | `order ORD-43 is pending` | 200, `status=PENDING` |

Thiết kế test như sau:

1. Dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)`; **không** cấu hình port 8080 cho verification target.
2. Inject `@LocalServerPort`; đặt `HttpTestTarget("localhost", port)` trong `@BeforeEach`.
3. Viết các `@State` handler độc lập: tạo paid/pending order hoặc bảo đảm ID absent, dùng fixture nằm phía provider.
4. Đảm bảo transaction ghi dữ liệu hoàn tất trước khi request HTTP tới, đặc biệt khi dùng database thật.
5. Dùng `@TestTemplate` để verifier chạy từng interaction đã được chọn.
6. Quan sát kết quả: cả ba interaction phải được chạy và mỗi mismatch gắn đúng request/state.
7. Gắn kết quả verification với provider version phù hợp khi công bố trên Pact Broker.

Tự đặt các câu hỏi tình huống:

- Nếu hai job CI chạy cùng máy, vì sao `RANDOM_PORT` giúp tránh đụng `8080`?
- Nếu job A và B cùng dùng một database và cùng ghi `ORD-42`, cổng động có giải quyết được không?
- Nếu provider state ghi dữ liệu trong transaction chưa commit, điều gì xảy ra khi controller ở server thread đọc database?
- Nếu test đang dùng `@WebMvcTest` mà vẫn đặt `HttpTestTarget("localhost", port)`, thiếu thành phần nào?
- Nếu provider verification pass nhưng kết quả được gắn với phiên bản provider khác, có thể đưa ra quyết định triển khai chính xác không?

Câu trả lời cần nối được **HTTP target**, **tài nguyên và trạng thái kiểm thử**, **matching của Pact** và **phiên bản artifact** thành một chuỗi kiểm chứng nhất quán.

## 13. Liên hệ với Spring Cloud Contract

Trong Spring Cloud Contract, một quy trình phổ biến là quản lý contract DSL, sinh kiểm thử phía provider và tạo stub để consumer sử dụng. Nếu generated tests chạy theo chế độ MockMvc, chúng không mặc nhiên mở cổng HTTP thật; nếu nhóm muốn kiểm tra network stack thực, cần cấu hình cách kiểm thử provider phù hợp với Spring Boot/web test mode đang dùng.

Điểm giống Pact là: **stub hoặc mock không thay thế verification trên mã provider hiện tại**. Điểm khác là cách tạo và phân phối artifact. Đừng nhầm `@PactBroker`, `HttpTestTarget` hay JUnit 5 extension của Pact với API của Spring Cloud Contract; mỗi công cụ có cách kết nối test và sinh artifact riêng.

Cho dù dùng công cụ nào, khi quyết định kiểm tra provider HTTP thật trên cổng động, ba yêu cầu vẫn giống nhau:

- Test cần biết **cổng thực** của server sau khi khởi động.
- Dữ liệu/state phải được thiết lập **đúng cho request HTTP thật**.
- Kết quả chỉ có ý nghĩa khi gắn với **đúng bản build provider và hợp đồng đang được kiểm tra**.

## 14. Checklist trước khi đưa provider verification vào CI

- [ ] Test khởi động **server HTTP thật** bằng `@SpringBootTest(webEnvironment = RANDOM_PORT)` khi đó là phạm vi cần kiểm tra.
- [ ] `@LocalServerPort` nhận đúng cổng đã bind; Pact `HttpTestTarget` không hard-code `8080`.
- [ ] Pact verifier và provider server cùng không gian mạng, hoặc host/port được cấu hình đúng trong môi trường container.
- [ ] `@Provider` trùng tên provider trong pact; nguồn pact/selector lấy được đúng interaction.
- [ ] `@TestTemplate` và extension đã chạy số interaction mong đợi.
- [ ] `@State` chuẩn bị dữ liệu ổn định, không phụ thuộc thứ tự test; dữ liệu có thể được nhìn thấy từ request HTTP.
- [ ] Fixture và external dependencies dùng tài nguyên test riêng; chạy song song không chia sẻ dữ liệu một cách nguy hiểm.
- [ ] Context path, HTTP scheme, authorization và filter phù hợp với contract công khai.
- [ ] Các mismatch được phân loại đúng là lỗi kết nối, state, cấu hình hoặc lỗi tương thích API.
- [ ] Pact Broker credential nằm trong secret phù hợp; verification result có provider version chính xác.
- [ ] Trước triển khai, pipeline dùng bằng chứng của các phiên bản consumer/provider và môi trường liên quan thay vì chỉ dựa vào một job xanh đơn lẻ.

**Kết luận:** `RANDOM_PORT` giúp khởi động provider Java/Spring thật mà không phụ thuộc cổng cố định; `@LocalServerPort` cung cấp địa chỉ chính xác để Pact verifier gửi HTTP request vào đúng instance đang kiểm thử. Kết hợp cơ chế này với provider state cô lập, JUnit 5 verification và quản lý phiên bản qua Pact Broker sẽ tạo ra bằng chứng contract testing đáng tin cậy hơn trong môi trường CI/CD có nhiều build chạy độc lập. Nhưng cổng động chỉ giải quyết bài toán **lắng nghe HTTP**: độ tin cậy của kiểm thử vẫn cần dữ liệu đúng, target đúng và phạm vi bảo đảm được hiểu chính xác.

