# Tách mã consumer, mã provider và tài nguyên hợp đồng

Trong hệ thống Java/Spring có nhiều dịch vụ, **consumer** là bên sử dụng một API hoặc message, còn **provider** là bên cung cấp API hoặc phát message đó. Contract testing bảo vệ kỳ vọng tại ranh giới giao tiếp của hai bên. Để kiểm thử hợp đồng thực sự hỗ trợ triển khai độc lập, cần tách rõ ba loại tài sản:

1. **Mã consumer:** logic nghiệp vụ và HTTP/message client gọi provider; test mô tả những gì consumer cần.
2. **Mã provider:** controller, service, persistence, message producer; test xác minh provider đáp ứng các hợp đồng đã công bố.
3. **Tài nguyên hợp đồng:** mô tả các tương tác, matcher, provider state và artifact phục vụ chia sẻ/xác minh như Pact JSON, Spring Cloud Contract DSL hay stub JAR.

Tách đúng trách nhiệm giúp tránh tình trạng consumer phải biên dịch chung với provider, test chỉ chạy được khi cả hai service cùng khởi động hoặc các nhóm sửa một file hợp đồng nhưng không rõ bên nào chịu trách nhiệm. Trong module thực hành contract testing với **Pact, Pact Broker và Spring Cloud Contract**, sự phân tách này là nền tảng để cô lập dữ liệu, quản lý phiên bản hợp đồng, phát hiện thay đổi phá vỡ tích hợp và kết nối kiểm thử vào CI/CD.

## 1. Phân biệt trách nhiệm: ai sở hữu điều gì?

Giả sử `checkout-service` gọi `order-service` để đọc trạng thái đơn hàng:

```http
GET /api/orders/ORD-42
Accept: application/json
```

Consumer chỉ cần response có `orderId` là chuỗi, `status` mà nó có thể xử lý và `totalCents` là số nguyên. Provider có thể có hàng chục trường nội bộ khác nhưng consumer không cần biết. Một cách phân chia là:

| Thành phần | Nội dung sở hữu | Kiểm thử tại chỗ | Không nên phụ thuộc |
|---|---|---|---|
| `checkout-service` (consumer) | `OrderClient`, cách tạo request, cách đọc response và xử lý lỗi | Consumer contract test chạy code client thật với Pact mock server hoặc stub | Class entity, repository, database và controller nội bộ của provider |
| `order-service` (provider) | API `/api/orders/{id}`, mapping response, quy tắc nghiệp vụ, kho dữ liệu | Provider verification chạy provider thật ở môi trường test với trạng thái xác định | Implementation `OrderClient` hoặc code test riêng của consumer |
| Pact JSON / Spring Cloud Contract DSL | Kỳ vọng quan sát được ở ranh giới: request, status, header, payload, matcher | Được tạo/đọc bởi hai phía theo công cụ đã chọn | Biến thành bản sao toàn bộ mô hình nội bộ hay dữ liệu production |
| Pact Broker / kho artifact | Phiên bản, nguồn cung cấp hợp đồng, kết quả xác minh, stub đã phát hành | Pipeline công bố/truy xuất đúng phiên bản | Dữ liệu hoặc trạng thái giả trong cùng một test database |

**Tách mã** không bắt buộc tách thành ba repository. Ba nhóm tài sản có thể sống trong cùng monorepo hoặc các repository riêng. Điều cốt lõi là ranh giới sở hữu, dependency và quá trình chạy test được xác định rõ.

### Consumer và provider là vai trò tương đối

Một dịch vụ có thể đồng thời là provider ở quan hệ này và consumer ở quan hệ khác:

```mermaid
flowchart LR
    UI["checkout-service<br/>(consumer của order)"] -->|GET /orders| ORD["order-service<br/>(provider của checkout)"]
    ORD -->|POST /payments| PAY["payment-service<br/>(provider của order)"]
```

`order-service` có thể có cả provider verification với `checkout-service` lẫn consumer contract test cho `payment-service`. Do đó, thư mục nên phản ánh **vai trò theo từng tích hợp**, không gán nhãn vĩnh viễn rằng cả service chỉ là consumer hoặc provider.

## 2. Mô hình phụ thuộc đúng giữa mã và hợp đồng

Tư duy chủ đạo: **consumer test tạo ra hoặc sử dụng một cách diễn đạt yêu cầu; provider test xác minh provider thực thi được yêu cầu đó**. Hai bộ test không nhất thiết cùng chạy trong một tiến trình.

```mermaid
flowchart TB
    A["Consumer source<br/>OrderClient"] --> B["Consumer contract test<br/>Pact mock server"]
    B --> C["Pact JSON theo phiên bản consumer"]
    C --> D["Pact Broker"]
    D --> E["Provider verification test"]
    F["Provider source<br/>OrderController"] --> E
    E --> G["Kết quả verification<br/>gắn phiên bản provider"]
    G --> D
    D --> H["Đối chiếu tương thích<br/>trước triển khai"]
```

Trong luồng Pact:

- Consumer test tạo pact từ tương tác thực tế của **client code** với mock server. Pact mô tả điều consumer mong chờ.
- CI của consumer công bố pact lên Pact Broker với thông tin phiên bản consumer.
- CI của provider đọc pact thích hợp từ Broker, thiết lập **provider state**, chạy interaction trên provider và công bố kết quả gắn phiên bản provider.
- Trước khi triển khai, pipeline có thể dùng thông tin môi trường và kết quả xác minh trong Broker để đánh giá tương thích, chẳng hạn bằng `can-i-deploy`.

Provider **không cần tham chiếu source code của consumer** để xác minh pact; consumer **không cần khởi động provider thật** để tạo pact. Nếu test consumer gọi một bản `OrderController` copy vào test hoặc test provider import trực tiếp DTO riêng của `checkout-service`, ranh giới đang bị làm mờ.

Spring Cloud Contract có cách lưu và sinh artifact khác: contract DSL thường nằm cùng provider hoặc trong kho hợp đồng chuyên biệt; plugin sinh test phía provider và stub cho consumer. Vì thế cần phân biệt **vị trí lưu nguồn hợp đồng** với **vị trí lưu artifact được sinh ra**.

## 3. Cách sắp xếp thư mục trong Java/Spring

### 3.1. Hai service trong hai repository độc lập

Một cấu trúc minh họa với Pact là:

```text
checkout-service/                       # repository consumer
├── build.gradle                         # hoặc pom.xml
├── src/main/java/com/acme/checkout/
│   ├── CheckoutService.java
│   └── integration/OrderClient.java     # code HTTP client thật
├── src/test/java/com/acme/checkout/
│   └── contract/OrderClientPactTest.java
└── build/pacts/                         # artifact pact sinh ra bởi test

order-service/                          # repository provider
├── build.gradle                         # hoặc pom.xml
├── src/main/java/com/acme/orders/
│   ├── api/OrderController.java
│   ├── application/OrderService.java
│   └── persistence/OrderRepository.java
└── src/test/java/com/acme/orders/
    └── contract/
        ├── OrderProviderPactVerificationTest.java
        └── OrderProviderStates.java
```

Các tên thư mục là ví dụ; Maven thường sinh kết quả dưới `target/`, Gradle thường dùng `build/`. Pact được sinh không nên được sao chép bằng tay vào thư mục mã nguồn provider rồi cập nhật thủ công, vì bản copy có thể khác phiên bản pact mà consumer đang sử dụng. Khi có Broker, **Broker là điểm chia sẻ pact đã công bố**, không phải một bản copy không rõ nguồn gốc trong repository provider.

Tài nguyên fixture dùng để chuẩn bị trạng thái cho provider nên nằm dưới test scope của provider, chẳng hạn `src/test/resources/fixtures/`. Fixture không phải hợp đồng: nó là dữ liệu hoặc cách thiết lập cho một interaction. Consumer chỉ cần biết tên state theo quy ước, không cần biết provider đã lưu đơn hàng trong bảng nào.

### 3.2. Monorepo vẫn tách module và dependencies

Nếu hai service nằm trong monorepo, có thể tổ chức:

```text
platform/
├── checkout-service/
│   ├── src/main/...
│   └── src/test/.../contract/
├── order-service/
│   ├── src/main/...
│   └── src/test/.../contract/
└── build-logic/                       # cấu hình build dùng chung nếu cần
```

Điều kiện quan trọng không phải tên thư mục mà là:

- Build consumer không cần compile source `OrderController`, entity JPA hoặc repository của provider.
- Consumer contract test không dùng trực tiếp bean/service nội bộ của provider.
- Provider verification khởi chạy provider của chính module provider.
- Pact/stub được nhận qua artifact hoặc cơ chế build có version rõ ràng.
- Chạy test của một module không vô tình phụ thuộc vào dữ liệu test cũ của module khác.

Có thể chia sẻ một thư viện Java nhỏ cho utility độc lập như tracing hoặc HTTP primitives nếu thật sự cần. Nhưng **chia sẻ chính DTO provider** để tránh viết contract dễ làm mất giá trị của contract testing: consumer có thể bị buộc đổi compile-time cùng lúc với provider, che giấu sự lệch nhau giữa những phiên bản được triển khai độc lập.

### 3.3. Thư mục hợp đồng trong phương án Spring Cloud Contract

Một phương án provider-owned contracts:

```text
order-service/
├── src/main/java/com/acme/orders/...
├── src/test/java/com/acme/orders/
│   └── ContractTestBase.java
└── src/test/resources/contracts/
    └── orders/
        ├── shouldReturnPaidOrder.groovy
        ├── shouldReturnNotFound.groovy
        └── shouldRejectInvalidRequest.groovy
```

Với cách này, `src/test/resources/contracts` là **nguồn contract** để Spring Cloud Contract đọc, sinh kiểm thử provider và sinh stub theo cấu hình build. `ContractTestBase` có thể cung cấp thiết lập MockMvc, dữ liệu hoặc mock dependencies cần thiết cho các test được sinh; cách cấu hình base class và test mode phụ thuộc phiên bản plugin.

Một lựa chọn khác là tách contract DSL vào một repository riêng rồi cho provider tải hợp đồng vào build theo version. Khi đó phải thống nhất nhóm nào có quyền duyệt/sửa hợp đồng và cách ánh xạ các contract với phiên bản provider. Nếu cả hai phía tự sửa hai bản DSL khác nhau thì rất dễ xuất hiện “hai nguồn sự thật”.

**Lưu ý về tên file:** Pact JSON do consumer test sinh, Spring Cloud Contract DSL là nguồn mô tả có thể được version control, còn stub JAR là artifact sinh ra từ contract. Chúng không đồng nghĩa và không nên được quản lý như cùng một loại file.

## 4. Ví dụ Pact: consumer sở hữu kỳ vọng, provider sở hữu việc xác minh

### 4.1. Consumer test đặt cạnh code client

Giả sử `checkout-service` có `OrderClient` gọi `GET /api/orders/ORD-42`, nhận `orderId`, `status` và `totalCents`. Consumer mô tả interaction bằng Pact JVM, ví dụ rút gọn:

```java
@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        PactDslJsonBody response = new PactDslJsonBody()
            .stringType("orderId", "ORD-42")
            .stringValue("status", "PAID")
            .integerType("totalCents", 125000L);

        return builder
            .given("order ORD-42 exists")
            .uponReceiving("checkout reads a paid order")
            .path("/api/orders/ORD-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .body(response)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsPaidOrder(MockServer server) {
        OrderClient client = new OrderClient(server.getUrl());

        OrderSummary order = client.getOrder("ORD-42");

        assertThat(order.status()).isEqualTo("PAID");
        assertThat(order.totalCents()).isEqualTo(125000L);
    }
}
```

Đây là đoạn minh họa cách bố trí và trách nhiệm trong một bộ test Pact JVM/JUnit 5; import, phiên bản API Pact và cách tạo HTTP client cần điều chỉnh theo dự án thực tế. Những điểm cần chú ý:

1. Consumer test **gọi `OrderClient` thực** vào Pact mock server. Nó không chỉ tự phát HTTP request trùng với JSON mẫu rồi gọi đó là consumer test.
2. Mô tả response gồm các trường consumer dùng. Pact có thể dùng matcher theo kiểu và giá trị cụ thể để tránh khóa cứng tất cả dữ liệu động.
3. Test ở consumer không gọi cơ sở dữ liệu của `order-service`, không có `OrderRepository`, và không cần một service provider chạy bên ngoài.
4. Pact JSON sinh ra là một **artifact của test**, cần gắn với version consumer khi công bố.

Mặc dù consumer test chạy xanh, chưa thể kết luận provider đáp ứng pact. Đó là trách nhiệm của provider verification.

### 4.2. Provider test đặt cạnh code provider

Ở `order-service`, một lớp verification mang vai trò khác:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 exists")
    void orderExists() {
        orderTestData.createPaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là khung cấu trúc minh họa cho Pact JVM trên Spring Boot; cần cấu hình địa chỉ/authentication tới Pact Broker, dependency và cách thiết lập trạng thái tương thích với phiên bản dùng thật. Không hard-code access token trong test.

Ở đây provider verification:

- Lấy interaction đã được công bố từ Pact Broker theo cấu hình selector.
- Khởi tạo endpoint provider ở cổng kiểm thử.
- Thiết lập state `order ORD-42 exists` bằng helper bên trong provider.
- Gọi provider để đối chiếu response thực tế với pact.
- Trả kết quả verification cho pipeline để công bố theo phiên bản provider.

`orderTestData` trong ví dụ thuộc môi trường test provider: nó có thể tạo dữ liệu trong database cô lập hoặc cấu hình dependency test. Consumer không được import helper này để “chuẩn bị dữ liệu”, vì consumer test cần độc lập với cách provider lưu dữ liệu.

### 4.3. Provider state không phải là giao diện Java giữa hai service

Chuỗi `"order ORD-42 exists"` trong pact là tên của điều kiện kiểm thử. Consumer và provider cần thống nhất **ý nghĩa** tên này; provider quyết định cách tạo nó. Nếu consumer đòi đọc schema database hoặc chạy SQL vào database provider, sự cô lập đã bị phá vỡ.

Trong dự án nhiều interaction, helper provider có thể tổ chức:

```text
src/test/java/.../contract/
├── OrderProviderPactVerificationTest.java
├── OrderProviderStates.java
└── OrderTestFixtures.java
```

Nên đảm bảo state có thể tái tạo, không phụ thuộc thứ tự chạy; làm sạch dữ liệu hoặc dùng transaction/namespace riêng theo điều kiện test. Không nên dùng cùng bản ghi `ORD-42` đang tồn tại trong môi trường chung của nhiều nhóm và hy vọng nó giữ nguyên.

## 5. Ví dụ Spring Cloud Contract: nguồn contract và artifact stub

Trong Spring Cloud Contract, cách cộng tác phổ biến là provider quản lý DSL hoặc một nhóm quản lý kho hợp đồng riêng, sau đó công cụ sinh provider test và stub. Ví dụ contract đặt trong `order-service/src/test/resources/contracts/orders/shouldReturnPaidOrder.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Trả đơn hàng đã thanh toán"

    request {
        method GET()
        urlPath("/api/orders/ORD-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-42",
            status: "PAID",
            totalCents: 125000
        )
    }
}
```

Đây là DSL đơn giản để làm rõ **tài nguyên hợp đồng**: nó diễn tả request và response, không chứa implementation `OrderController`, `OrderRepository` hay cách consumer hiển thị UI. Khi dùng trong dự án thật, chọn matcher cho giá trị động và cấu hình base class/test mode phù hợp.

Luồng artifact điển hình:

```mermaid
flowchart LR
    SRC["Contract DSL<br/>version control"] --> PLUG["Spring Cloud Contract<br/>plugin"]
    PLUG --> PTEST["Generated provider tests"]
    PLUG --> STUB["Versioned stub artifact"]
    PTEST --> PROV["Provider source/runtime"]
    STUB --> CONS["Consumer tests<br/>Stub Runner"]
```

Điều cần tách rõ:

- **Contract DSL (nguồn):** được review, version control, quyết định nội dung tích hợp đã thỏa thuận.
- **Generated provider tests (kết quả sinh):** được chạy trong build provider để chứng minh API thực tế đáp ứng contract.
- **Stub artifact (kết quả sinh):** có thể được publish vào artifact repository với version phù hợp để consumer dùng Stub Runner hoặc một cơ chế tải stub.
- **Consumer code:** vẫn gọi HTTP client thật trong test tới stub, không nhập code provider vào dependency.

Stub chạy đúng chỉ chứng minh consumer có thể tương tác với stub. Nó không thay thế việc chạy test provider được sinh. Ngoài ra, **artifact version** và cách tìm kiếm stub cần thống nhất với phiên bản service và contract thực tế; một consumer vô tình tải stub quá cũ có thể “xanh giả”.

### Pact và Spring Cloud Contract khác nhau ở điểm giao quyền sở hữu

| Khía cạnh | Pact theo hướng consumer-driven | Spring Cloud Contract |
|---|---|---|
| Nơi thường khai báo kỳ vọng | Consumer test tạo pact | DSL version-controlled, thường cạnh provider hoặc kho contract riêng |
| Artifact chia sẻ | Pact JSON công bố lên Pact Broker | Contract source và/hoặc stub artifact theo quy trình build |
| Kiểm thử phía provider | Provider verification đọc pact và gọi provider thật | Generated tests chạy trên provider theo cấu hình build |
| Consumer thử độc lập | Pact mock server trong consumer test | Stub Runner/stub artifact trong test consumer |
| Quản lý phiên bản & khả năng triển khai | Broker ghi pact, verification result, thông tin môi trường; hỗ trợ `can-i-deploy` | Cần chính sách version contract/stub và pipeline provider/consumer tương ứng |
| Nguy cơ cấu hình sai | Pact được publish nhưng provider chưa verify; selector sai, version thiếu | Stub bị sử dụng sai version; DSL không khớp test mode hoặc base class |

Có thể áp dụng một trong hai, hoặc dùng các công cụ khác nhau tại những điểm tích hợp khác nhau có lý do rõ ràng. Không nên mặc định rằng Pact JSON có thể đưa trực tiếp vào pipeline Spring Cloud Contract như contract DSL hoặc ngược lại nếu chưa có cơ chế chuyển đổi được thiết kế và kiểm chứng.

## 6. Tổ chức dependency để build không bị kéo dính nhau

Để consumer và provider có thể thay đổi độc lập, hãy phân loại dependency theo mục đích:

| Loại dependency | Consumer | Provider |
|---|---|---|
| Runtime HTTP client, JSON parser | Có, trong mã ứng dụng nếu cần | Không cần chỉ vì consumer dùng |
| Runtime Spring Web, persistence | Chỉ những phần consumer tự sử dụng | Có, tùy implementation API |
| Pact consumer test library | Test scope consumer | Không nhất thiết |
| Pact provider verifier | Không cần | Test scope provider |
| Spring Cloud Contract Stub Runner | Test scope consumer nếu dùng stubs | Không nhất thiết |
| Spring Cloud Contract verifier/plugin | Không nhất thiết | Build/test scope provider khi dùng DSL |
| Testcontainers, fixture DB | Chỉ khi test consumer cần cho chính nó | Cho provider state/integration test |

Với Maven, dependency phục vụ test nên dùng `<scope>test</scope>` khi thích hợp. Với Gradle, dùng `testImplementation` và plugin/configuration tương ứng thay vì kéo thư viện test vào runtime. Tên dependency, plugin version và cấu hình cụ thể phải được chốt theo bộ công cụ dự án; mẫu thư mục ở đây không áp đặt một build system.

Ví dụ không nên làm:

```text
checkout-service -> compile dependency order-service.jar
                  -> import OrderEntity, OrderRepository
                  -> consumer test gọi OrderController trực tiếp
```

Cách này khiến thay đổi implementation của provider có thể buộc consumer biên dịch lại dù HTTP contract vẫn tương thích. Đồng thời, test dễ bỏ qua lỗi serialization, URL, header và status vì không còn thực sự đi qua ranh giới HTTP.

Một thư viện chung cho **schema công khai** có thể là quyết định có chủ đích trong một số hệ thống, nhưng khi hai dịch vụ triển khai độc lập vẫn cần kiểm tra khả năng tương thích giữa **các phiên bản đang chạy**; việc cùng import một JAR không bảo đảm điều đó.

## 7. Phân biệt tài nguyên hợp đồng, fixture và thông tin môi trường

Ba loại này thường bị đặt lẫn vào một thư mục `test/resources`, dẫn tới khó bảo trì.

### 7.1. Contract source / published pact

Chứa thông tin consumer/provider đã đồng ý quan sát tại giao diện. Ví dụ: HTTP GET tới đường dẫn xác định, mã trạng thái, body matcher và tên provider state. Pact thường là JSON được sinh; Spring Cloud Contract DSL thường là nguồn do người viết quản lý.

Không nên đưa password, access token thật, dữ liệu khách hàng thật hoặc cấu hình nội bộ của provider vào pact. Pact/contract có thể được chia sẻ cho nhiều pipeline và lưu lâu theo phiên bản.

### 7.2. Provider fixture và state handler

Chứa dữ liệu nhân tạo, script thiết lập hoặc helper dùng **trong test của provider** để tạo điều kiện cho interaction. Ví dụ state `"order ORD-42 exists"` có thể tạo bản ghi trong database test. Đó là phần implementation test, được giữ private trong repository provider.

Nên có cách dọn dẹp để các interaction độc lập; nếu một state tạo dữ liệu còn state tiếp theo dùng lại ngẫu nhiên, kết quả phụ thuộc thứ tự và dễ gây flakiness.

### 7.3. Cấu hình môi trường, credential và phiên bản

Địa chỉ Pact Broker, token truy cập, URL artifact repository, target test và branch/version nên được cung cấp qua cấu hình môi trường hoặc secret của CI khi thích hợp. Không ghi chúng vào pact body hoặc stub fixture.

Một mô hình minh họa:

```text
Pact Broker URL                -> CI variable/config
Pact Broker authentication     -> CI secret
Consumer version              -> commit/build identifier
Provider version              -> commit/build identifier
Deployment environment        -> deployment record
Provider state setup          -> code test của provider
Pact JSON / contract DSL      -> artifact/source có version
```

Khi mỗi phần đúng vị trí, việc đổi Broker URL hoặc database kiểm thử không làm thay đổi nội dung hợp đồng, còn một thay đổi HTTP làm hỏng consumer sẽ tạo ra một phiên bản pact/verification mới để đánh giá.

## 8. CI/CD: hai pipeline độc lập gặp nhau qua artifact

### 8.1. Pipeline consumer với Pact

```text
checkout-service CI
  1. Compile + unit tests
  2. Run OrderClientPactTest against Pact mock server
  3. Sinh pact trong output test
  4. Publish pact + consumer version/branch lên Pact Broker
  5. Build artifact consumer
  6. Trước deploy: kiểm tra tương thích phiên bản dự kiến
  7. Sau deploy: ghi nhận thông tin triển khai khi pipeline hỗ trợ
```

Bước publish phải sử dụng pact sinh từ **chính mã consumer vừa được kiểm thử**. Nếu một job dùng file Pact cũ cache lại trong workspace, pipeline có thể công bố kỳ vọng không phản ánh version đang build.

### 8.2. Pipeline provider với Pact

```text
order-service CI
  1. Compile + unit tests
  2. Khởi tạo môi trường test và provider state
  3. Lấy pact phù hợp từ Broker
  4. Chạy provider verification với provider build hiện tại
  5. Publish kết quả gắn provider version và pact đã xác minh
  6. Build artifact provider
  7. Trước deploy: kiểm tra khả năng tương thích với consumer đã ghi nhận
  8. Sau deploy: cập nhật deployment record khi phù hợp
```

Kết quả verification cần gắn với **đúng version** của provider được kiểm thử. Nếu dùng một nhãn chung như `latest` cho mọi build, khó xác định artifact nào có thể triển khai. Việc chọn pact dựa trên branch/environment cần được thiết kế sao cho bao gồm các consumer đang chạy hoặc chuẩn bị chạy có liên quan, tránh chỉ xác minh pact trên nhánh đang phát triển rồi tưởng đã an toàn cho production.

### 8.3. Pipeline Spring Cloud Contract

```text
Contract DSL trong nguồn được kiểm soát phiên bản
       |
       v
Provider build -> sinh test -> chạy test trên provider
       |
       v
Sinh stub -> publish stub artifact với version
       |
       v
Consumer test -> tải đúng stub version -> gọi HTTP client thật
```

Khi đặt DSL ở kho riêng, phải có cơ chế tải phiên bản contract phù hợp vào provider build và thống nhất đường dẫn, dependency, quy tắc review. Mục tiêu vẫn là provider test và consumer test độc lập, gặp nhau qua mô tả và artifact có version rõ ràng.

### 8.4. Xử lý thay đổi phá vỡ hợp đồng

Giả sử provider đổi `totalCents` từ `number` thành `string`. Pact của `checkout-service` đòi `integerType` sẽ khiến provider verification thất bại. Nhóm có bằng chứng rằng version provider mới chưa tương thích với consumer theo interaction đó.

Một quy trình xử lý hợp lý là giữ API cũ trong giai đoạn chuyển đổi, hoặc phối hợp phát hành các phiên bản consumer/provider và kiểm tra khả năng tương thích cho từng môi trường. Không nên chỉ sửa pact tại provider để test xanh vì pact thể hiện nhu cầu của consumer. Với Spring Cloud Contract, thay đổi DSL cũng cần quy trình review rõ ràng và test provider/consumer tương ứng để tránh hợp đồng được thay nhưng client cũ chưa theo kịp.

## 9. Những lỗi kiến trúc thường gặp khi tách test và contract

### 9.1. Dùng chung source DTO hoặc entity như “hợp đồng”

```java
// Consumer import DTO nội bộ từ module provider:
import com.acme.orders.persistence.OrderEntity;
```

Nếu consumer phụ thuộc vào entity persistence, thay đổi database có thể lan sang consumer. Mối quan hệ HTTP thực tế chỉ cần JSON contract về những trường consumer sử dụng. Hãy tách HTTP DTO công khai của provider khỏi entity nội bộ, và để consumer dùng mô hình của riêng nó (hoặc một public schema được quản lý rõ ràng). Contract test vẫn cần xác minh serialization ở HTTP boundary.

### 9.2. Consumer test gọi trực tiếp provider thật

Nếu mọi lần chạy `OrderClientPactTest` đều phải đợi một provider trong shared environment, test không còn được cô lập. Lỗi do mạng, data reset hoặc provider đang triển khai có thể làm consumer CI thất bại không liên quan thay đổi consumer. Hãy để consumer contract test gọi mock/stub từ contract; kiểm tra kết nối thực trong integration/E2E test riêng.

### 9.3. Provider tự bịa contract của consumer

Nếu provider viết cả pact giả định rằng consumer chỉ dùng `status` và không bao giờ dùng `totalCents`, provider có thể vô tình làm hỏng consumer thật. Với Pact, consumer test phải phản ánh hành vi của consumer. Với Spring Cloud Contract, contract do provider/kho riêng quản lý cần có kênh consumer review và kiểm thử bằng stub để phát hiện kỳ vọng bị thiếu.

### 9.4. Copy artifact sinh ra giữa các repository

Chép `build/pacts/order-service.json` vào `order-service/src/test/resources/` rồi không cập nhật theo từng version tạo ra nhiều bản không nhất quán. Dùng Broker hoặc kho artifact có version và selector rõ ràng. Chỉ dùng bản pact tĩnh khi đó là một quyết định có chủ ý, kiểm soát nguồn gốc và version.

### 9.5. Dùng dữ liệu thật hoặc state handler dùng chung

Consumer không nên biết credential database provider; provider verification không nên phụ thuộc vào một đơn hàng production hoặc một test DB dùng chung bị nhiều pipeline ghi đồng thời. Dùng dữ liệu nhân tạo có thể tái tạo, state handlers và môi trường cô lập. Điều này cũng giúp CI chạy song song không vô tình làm thay đổi kết quả.

### 9.6. Chỉ sinh stub rồi kết luận provider đã đúng

Một stub phù hợp có thể giúp consumer test xanh khi provider thật vẫn trả sai field hoặc status. Provider cần chạy generated tests/verification với mã đang build và kết quả phải gắn với version. Stub là một nửa của câu chuyện tích hợp.

### 9.7. Đánh đồng pact đã publish với tính tương thích triển khai

Pact đã publish không chứng minh provider đã verify; một verification cũ cũng không chứng minh một artifact mới tương thích. Pact Broker hỗ trợ kết hợp pact, verification, version và thông tin môi trường, nhưng pipeline phải ghi đúng các dữ liệu này. Không nên dùng câu “Broker xanh” nếu chưa rõ **phiên bản nào** đã được đối chiếu với **phiên bản nào**.

## 10. Lựa chọn cấu trúc theo quy mô và quyền sở hữu

| Bối cảnh | Cách tách phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| Hai đội độc lập, dùng Pact | Mỗi service tự giữ code/test; Pact Broker là điểm chia sẻ contract | Consumer phải publish pact, provider phải verify đúng selector/version |
| Một monorepo nhiều service | Module nguồn và test tách riêng; chỉ chia sẻ artifact contract khi cần | Build dependency không kéo source provider vào consumer |
| Provider chủ trì API, dùng Spring Cloud Contract | DSL cùng provider, sinh provider test và stub có version | Consumer phải review/kiểm thử stub để tránh bỏ sót nhu cầu |
| Nhiều đội cùng duy trì giao diện công khai | Kho contract chuyên biệt có người sở hữu/review; producer/consumer lấy theo version | Tránh hai nguồn hợp đồng và thay đổi không được phối hợp |
| Hệ thống có nhiều môi trường triển khai | Broker/registry, artifact versions, deployment record theo environment | Thông tin version và deployment phải nhất quán, không dùng nhãn mơ hồ |

Không có một sơ đồ thư mục bắt buộc cho mọi dự án. **Ranh giới có ý nghĩa** là: consumer có thể test các kỳ vọng của chính nó, provider có thể xác minh các kỳ vọng đó trên build của chính provider, và hợp đồng được chia sẻ qua artifact có nguồn gốc/phiên bản truy vết được.

## 11. Checklist khi thiết lập một tích hợp mới

Trước khi thêm contract testing cho một cặp dịch vụ Java/Spring, hãy xác nhận:

1. **Tên consumer/provider thống nhất:** tên pact, tên provider trong verification và đường dẫn contract thống nhất để công cụ tìm đúng interaction.
2. **Code ứng dụng tách độc lập:** consumer dùng HTTP client của nó, provider dùng controller/service của nó; test scope không kéo implementation của bên kia.
3. **Hợp đồng có một nguồn rõ ràng:** Pact tạo từ consumer test rồi publish lên Broker, hoặc Spring Cloud Contract DSL được version control theo quy trình thống nhất.
4. **Artifact có version truy vết:** pact/stub và verification gắn với commit/build tương ứng, không dựa vào file sao chép thủ công.
5. **Provider state cô lập:** fixture và helper nằm phía provider, chạy độc lập giữa các interaction và không dùng dữ liệu production.
6. **Test chạy ở đúng phía:** consumer test kiểm tra request mà code client tạo ra; provider verification kiểm tra response thực của provider; integration/E2E test xác minh cấu hình hạ tầng và luồng thật khi cần.
7. **CI kết nối hai phía:** consumer công bố kỳ vọng, provider công bố verification; cổng deploy chỉ dùng bằng chứng phù hợp với các phiên bản và môi trường liên quan.
8. **Tài nguyên nhạy cảm nằm ngoài contract:** broker token, database credential và environment config đến từ cơ chế quản lý cấu hình/secret thích hợp.

Một bài contract testing tốt không đòi hỏi consumer và provider chạy cùng lúc trong một test. Nó đòi hỏi **mỗi bên kiểm thử phần mình sở hữu** và có một đường trao đổi hợp đồng rõ ràng, có phiên bản. Khi mã consumer, mã provider và tài nguyên hợp đồng được tách như vậy, các nhóm có thể thay đổi và triển khai độc lập, trong khi Pact/Pact Broker hoặc Spring Cloud Contract vẫn cung cấp bằng chứng cụ thể để phát hiện sự thay đổi làm hỏng tích hợp.

