# Xác minh qua HTTP thật trong ứng dụng Spring Boot

Trong kiểm thử hợp đồng (*contract testing*) với Pact, provider verification phải xác minh rằng **implementation thật của provider** có thể trả về HTTP response phù hợp với những tương tác mà consumer đã công bố. Với ứng dụng Spring Boot, một cách thực hiện gần với đường đi của request ở môi trường chạy là khởi động **embedded HTTP server** trên cổng ngẫu nhiên và để Pact verifier gửi request đến server đó bằng HTTP.

Điểm quan trọng là: **“HTTP thật” nói về ranh giới giao tiếp đang được kiểm tra**. Test đi qua TCP/HTTP trên loopback, HTTP server của Spring Boot, chuỗi servlet filter (nếu ứng dụng dùng Servlet stack), định tuyến, controller và serialization. Nó **không tự chứng minh** mọi dependency như PostgreSQL, Kafka, TLS termination, load balancer hoặc network policy ở production đều hoạt động.

Bài thuộc nhóm **Pact với Spring**, tập trung vào cấu hình provider verification trong Java/Spring, xử lý dữ liệu bằng provider state, kiểm tra response của server thật, liên kết kết quả với Pact Broker và đưa verification vào CI/CD.

## 1. “HTTP thật” nghĩa là gì?

Giả sử `order-service` là consumer gọi `inventory-service` để kiểm tra tồn kho trước khi tạo đơn:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Với provider verification qua HTTP thật:

1. JUnit 5 khởi tạo test context và Spring Boot khởi động ứng dụng `inventory-service` bằng web environment thích hợp.
2. Embedded server (thường Tomcat, Jetty hoặc Undertow tùy ứng dụng) lắng nghe một **cổng TCP thực**.
3. Pact tải các interaction của provider cần xác minh từ file hoặc Pact Broker.
4. Provider state đưa ứng dụng vào trạng thái tương ứng với từng interaction.
5. Pact gửi **HTTP request thật** đến `http://localhost:<port>`.
6. Server nhận request, chạy các lớp xử lý HTTP và trả response thực tế.
7. Pact đối chiếu status, header và body của response theo hợp đồng và matching rules.

```mermaid
sequenceDiagram
    participant J as JUnit 5
    participant X as Pact verifier
    participant S as Embedded Spring Boot server
    participant A as Controller / Service
    J->>S: Start RANDOM_PORT
    S-->>J: Local server port
    J->>X: setTarget(localhost, port)
    X->>J: Kích hoạt provider state
    J->>A: Chuẩn bị fixture
    X->>S: HTTP request theo Pact
    S->>A: Filter → routing → controller
    A-->>S: Kết quả ứng dụng
    S-->>X: HTTP response thực tế
    X->>X: So khớp với Pact
```

Đây là thứ tự **logic của các trách nhiệm**, không nhằm mô tả chi tiết thứ tự mọi callback nội bộ của từng phiên bản Pact JVM.

### Vì sao cách này có giá trị?

Một test gọi thẳng phương thức controller có thể bỏ qua routing và serialization. Một test dùng `MockMvc` có thể kiểm tra phần lớn MVC stack nhưng mặc định không cần một socket HTTP đang lắng nghe. Provider verification qua HTTP thật kiểm tra thêm một ranh giới quan trọng: **Pact verifier đóng vai một HTTP client đi qua cổng đang chạy của ứng dụng**, giống cách một dịch vụ khác kết nối vào endpoint đó trong cùng môi trường kiểm thử.

## 2. Điều được chứng minh và giới hạn của bằng chứng

| Phạm vi | Khi dùng `@SpringBootTest(RANDOM_PORT)` và `HttpTestTarget` |
|---|---|
| Cổng và HTTP server | Có server lắng nghe trên cổng thực; verifier phải kết nối được |
| Routing | URL và HTTP method đi qua cơ chế route mapping của Spring |
| Filter/interceptor/security | Các filter và interceptor đang được cấu hình trong test context có thể tham gia |
| Request/response conversion | HTTP header, Jackson serialization/deserialization và exception handling thực tế của ứng dụng được sử dụng |
| Controller/service | Code ứng dụng thật được gọi, trừ các dependency bị thay bằng fake/mock trong test context |
| Contract compatibility | Response thực tế được so với status/header/body và matcher trong Pact |
| Database/broker thật | **Chỉ được chứng minh nếu test thực sự kết nối các dependency đó** |
| TLS, ingress, gateway, service mesh | **Không mặc nhiên được kiểm tra** khi gọi trực tiếp `localhost` |
| Nghiệp vụ đầy đủ, tải, hiệu năng | **Không được bảo đảm** chỉ bởi provider verification |
| Consumer thực sự gửi request đúng | Đây là trách nhiệm của consumer contract test, không phải chỉ riêng provider verification |

Vì vậy, tên `HttpTestTarget` nói về **cách Pact tiếp cận provider**, không nói rằng mọi thành phần của hạ tầng đã được tích hợp.

## 3. Chọn đúng cấu hình web environment trong Spring Boot

Spring Boot hỗ trợ các kiểu khởi chạy test khác nhau; lựa chọn này quyết định có cổng thật hay không.

| Cấu hình hoặc công cụ | Có HTTP server lắng nghe socket? | Mục đích phù hợp |
|---|---|---|
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Có; cổng do hệ thống chọn | Provider verification qua HTTP thật, tránh xung đột cổng ở CI |
| `@SpringBootTest(webEnvironment = DEFINED_PORT)` | Có; cổng theo cấu hình | Test có lý do cụ thể phải giữ một cổng, nhưng dễ va chạm |
| `@SpringBootTest(webEnvironment = MOCK)` | Thường không khởi động server socket | Test Spring web context với mock servlet environment |
| `@WebMvcTest` + `MockMvc` | Không | Kiểm tra MVC slice nhanh, có thể thay service bằng mock |
| `MockMvcTestTarget` của Pact | Không dùng cổng HTTP thật | Pact verification qua MockMvc khi muốn xác minh web layer trong process |
| `@SpringBootTest(webEnvironment = NONE)` | Không | Kiểm tra thành phần không cần web server |

**Lựa chọn thông dụng để xác minh HTTP thật là `RANDOM_PORT`.** Cổng thực tế có thể là `51728` hoặc một giá trị bất kỳ, nên code test phải lấy cổng được Spring Boot cấp. Không giả định ứng dụng đang nghe ở `8080`.

Với Spring Boot 3, `@LocalServerPort` thường được import từ `org.springframework.boot.test.web.server.LocalServerPort`. Với các phiên bản Spring Boot cũ hơn, vị trí package có thể khác; cần dùng import phù hợp với phiên bản dự án.

## 4. Chuẩn bị một endpoint provider để minh họa

Ví dụ `inventory-service` có REST endpoint trả số lượng hàng khả dụng:

```java
@RestController
@RequestMapping("/api/stock")
class StockController {

    private final StockService stockService;

    StockController(StockService stockService) {
        this.stockService = stockService;
    }

    @GetMapping("/{sku}")
    ResponseEntity<StockResponse> getStock(@PathVariable String sku) {
        return stockService.findAvailable(sku)
            .map(value -> ResponseEntity.ok(
                new StockResponse(sku, value)))
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}

record StockResponse(String sku, int availableQuantity) {}
```

`StockService.findAvailable(String)` ở đây được giả định trả `Optional<Integer>`. Cần có implementation và repository tương ứng trong ứng dụng. Đoạn code chỉ minh họa endpoint; bài tập trung vào **cách xác minh endpoint bằng Pact**, không yêu cầu áp dụng đúng cấu trúc domain này.

Hai nhánh hợp đồng có thể là:

- SKU-42 tồn tại, trả `200` và body có `availableQuantity` dạng số.
- SKU-99 không tồn tại, trả `404` theo quy ước API của dịch vụ.

Một consumer Pact test có thể tạo cả hai interaction, mỗi interaction mang một tên provider state khác nhau.

## 5. Test provider qua cổng HTTP ngẫu nhiên

Lớp test sau minh họa bộ phận cốt lõi của Pact JVM + JUnit 5 + Spring Boot. `InventoryContractFixtures` là helper kiểm thử **cần được dự án cài đặt** để tạo/xóa dữ liệu tồn kho và lưu thay đổi sao cho HTTP server quan sát được.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryHttpPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryContractFixtures fixtures;

    @BeforeEach
    void configureHttpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockIsAvailable() {
        fixtures.setStock("SKU-42", 5);
    }

    @State("SKU-99 does not exist")
    void skuDoesNotExist() {
        fixtures.removeStock("SKU-99");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ví dụ sử dụng `@PactFolder("pacts")` để minh họa nguồn Pact local. Thư mục đó phải được bố trí để Pact loader tìm thấy trong cấu hình test cụ thể. Trong pipeline chia sẻ hợp đồng giữa nhiều nhóm, có thể dùng `@PactBroker` thay cho nguồn local, với URL, quyền truy cập và bộ chọn phiên bản thích hợp.

### Ý nghĩa của từng thành phần

**`@Provider("inventory-service")`:** khai báo tên provider participant, phải khớp với tên provider trong tệp Pact. Nó không thay thế cấu hình server hoặc phiên bản artifact.

**`@SpringBootTest(RANDOM_PORT)`:** khởi tạo Spring application context và embedded HTTP server trên cổng tự chọn. Nếu chỉ dùng `MOCK`, `HttpTestTarget` sẽ không có server thật để gọi.

**`@LocalServerPort`:** nhận đúng cổng đã được gán cho embedded server. Đây là cách tránh đặt cứng cổng và làm test chạy ổn định hơn khi CI chạy song song.

**`@BeforeEach` và `context.setTarget(...)`:** cấu hình target cho mỗi lượt xác minh. `HttpTestTarget` cho Pact biết host/cổng cần gửi HTTP request. Nếu ứng dụng sử dụng context path/base path riêng, target hoặc đường dẫn trong hợp đồng phải được cấu hình tương thích để request đến đúng endpoint.

**`@State`:** chuẩn bị dữ liệu cho tương tác. Nó là fixture callback, không phải matcher và không phát HTTP request để xác minh.

**`@TestTemplate` kết hợp `PactVerificationInvocationContextProvider`:** để JUnit Jupiter tạo các lượt verification dựa trên những interaction Pact đã nạp.

**`context.verifyInteraction()`:** thao tác thực sự yêu cầu Pact gửi request đến target và so response với interaction hiện tại. Chỉ khai báo các annotation mà không gọi phương thức này thì chưa có bằng chứng về HTTP response.

Lưu ý: test ví dụ cần dependency Pact JVM provider JUnit 5, JUnit Jupiter, Spring Boot Test và helper fixture đã định nghĩa trong dự án. Các package/import có thể thay đổi theo phiên bản thư viện; ví dụ được viết theo cấu trúc phổ biến của Spring Boot 3 và Pact JVM JUnit 5.

## 6. Request nào được gửi và response nào được so?

Một fragment interaction Pact minh họa:

```json
{
  "description": "get stock for an existing SKU",
  "providerStates": [
    { "name": "SKU-42 has available stock" }
  ],
  "request": {
    "method": "GET",
    "path": "/api/stock/SKU-42",
    "headers": {
      "Accept": "application/json"
    }
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "sku": "SKU-42",
      "availableQuantity": 5
    },
    "matchingRules": {
      "body": {
        "$.availableQuantity": {
          "matchers": [{ "match": "integer" }]
        }
      }
    }
  }
}
```

Đây là **fragment minh họa một interaction**, không phải tệp Pact hoàn chỉnh. Ở provider verification:

1. Pact chọn interaction nói trên.
2. Pact yêu cầu callback provider state tên `"SKU-42 has available stock"` chuẩn bị dữ liệu.
3. Pact gửi `GET /api/stock/SKU-42` đến HTTP server đã cấu hình.
4. Pact nhận response thật và kiểm tra status, header, body theo quy tắc hợp đồng.

Với matcher `integer`, `availableQuantity = 5` chỉ là giá trị mẫu; response có `6` vẫn có thể khớp matcher về kiểu số nguyên. Nếu hợp đồng cần chứng minh đúng một giá trị cụ thể, hãy chọn phép khớp chính xác thích hợp. **Pact verification không tự xác minh quy tắc tính tồn kho** trừ những kỳ vọng thật sự được biểu diễn trong hợp đồng; bất biến nghiệp vụ cần test bổ sung.

### Provider verification kiểm tra chiều nào?

Khi consumer test chạy, Pact mock server kiểm tra **request thực tế do client gửi** và trả response mẫu. Khi provider verification chạy, Pact verifier **dựng request từ hợp đồng**, gửi đến provider và kiểm tra **response thực tế của provider**. Hai quá trình bổ sung nhau.

Vì vậy, provider verification thành công không tự chứng minh rằng mọi nhánh code của `order-service` đều tạo request đúng; phần đó thuộc consumer test.

## 7. Đọc đường đi HTTP trong Spring Boot

Với server thật, request đi qua nhiều lớp của ứng dụng:

```mermaid
flowchart LR
    Pact[Pact HTTP verifier] --> Socket[Loopback TCP: RANDOM_PORT]
    Socket --> Server[Embedded web server]
    Server --> Filters[Servlet filters / Security]
    Filters --> Router[Spring MVC routing]
    Router --> Controller[REST controller]
    Controller --> Service[Business service]
    Service --> Repo[Repository / adapter]
    Repo --> Service
    Service --> Controller
    Controller --> Jackson[Message converters]
    Jackson --> Pact
```

Trong ứng dụng Spring MVC, một lỗi ở chuỗi xử lý có thể làm verification thất bại:

- **Route không đúng:** endpoint chỉ có `/api/v2/stock/{sku}` trong khi hợp đồng yêu cầu `/api/stock/{sku}`, dẫn đến `404`.
- **HTTP method không khớp:** controller chỉ nhận POST nhưng Pact gửi GET, có thể dẫn đến `405`.
- **Filter/security:** yêu cầu thiếu token hợp lệ, response `401`/`403` không đúng tình huống hợp đồng.
- **JSON serialization:** Jackson đổi tên trường từ `availableQuantity` sang `available_qty` vì naming strategy, làm consumer không còn đọc được.
- **Exception handling:** code ném exception và trả `500` hoặc lỗi có cấu trúc khác hợp đồng.
- **Data access:** dữ liệu provider state không được lưu/commit trước khi HTTP request chạy, khiến provider trả `404` thay vì `200`.

Các lỗi đó có thể không xuất hiện khi test chỉ gọi method controller trực tiếp.

Tuy nhiên, **local loopback không tương đương production network**. Bài test không tự đi qua ingress, load balancer, TLS termination, mTLS service mesh hoặc network policy của cluster. Cần smoke/integration test ở môi trường thích hợp nếu những đường đi đó là rủi ro triển khai.

## 8. Provider state và bẫy transaction khi gọi HTTP thật

Một điểm dễ bỏ sót là **provider state chuẩn bị dữ liệu trong test thread**, trong khi controller xử lý request trên **server thread** khác. Trong mô hình JDBC/JPA thông dụng, hai luồng có thể sử dụng transaction và connection khác nhau.

Ví dụ không đáng tin cậy:

```java
@Transactional
@State("SKU-42 has available stock")
void stockIsAvailable() {
    fixtures.setStock("SKU-42", 5);
}
```

Không nên giả định một transaction chưa commit trong test sẽ lập tức đọc được từ request HTTP ở luồng server. Tương tự, annotation `@Transactional` trên lớp test không nhất thiết rollback những thay đổi do server xử lý qua HTTP; transaction của server thường nằm ngoài transaction của test thread.

### Cách chuẩn bị trạng thái đáng tin cậy

- Dùng fixture helper ghi dữ liệu theo một transaction **hoàn thành/commit** trước khi verifier gửi request.
- Mỗi provider state nên xác định rõ tiền điều kiện: SKU tồn tại, không tồn tại, hết hàng hoặc bị khóa.
- Cô lập khóa dữ liệu giữa những invocation chạy song song; tránh reuse cùng `SKU-42` nếu các test có thể ghi đè trạng thái của nhau.
- Dọn dữ liệu test có kiểm soát sau invocation hoặc dùng database/schema/container riêng khi thích hợp.
- Nếu ứng dụng xử lý bất đồng bộ, đợi theo **điều kiện trạng thái với timeout**, tránh `Thread.sleep` cố định.
- Không dùng database production hoặc dữ liệu mang tính riêng tư để tạo fixture.
- Nếu dùng stub/fake cho repository trong provider test, phải nêu rõ mức bằng chứng: HTTP path thực được kiểm tra nhưng tính đúng của database adapter vẫn cần integration test riêng.

Ví dụ một helper chuẩn bị dữ liệu theo hướng có transaction độc lập có thể có ý tưởng sau:

```java
@Service
class InventoryContractFixtures {

    private final InventoryRepository repository;

    InventoryContractFixtures(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void setStock(String sku, int quantity) {
        repository.saveAndFlush(
            repository.findBySku(sku)
                .map(item -> item.withAvailableQuantity(quantity))
                .orElseGet(() -> InventoryItem.of(sku, quantity))
        );
    }

    @Transactional
    public void removeStock(String sku) {
        repository.deleteBySku(sku);
    }
}
```

Đây là **mã minh họa phụ thuộc domain**, giả định repository hỗ trợ `findBySku`, `saveAndFlush`, `deleteBySku` và entity hỗ trợ `withAvailableQuantity`, `of`. Trong dự án thực tế phải cài đặt các kiểu này, bảo đảm transaction **đã kết thúc trước request**, và tính đến việc dọn dữ liệu cho invocation tiếp theo. `saveAndFlush` tự nó chỉ flush SQL; điều kiện visibility quan trọng là transaction đã commit.

### Vì sao Testcontainers hữu ích nhưng không bắt buộc?

Nếu muốn provider verification đi qua PostgreSQL thật, Testcontainers giúp khởi tạo một database riêng cho môi trường kiểm thử. Khi đó có thêm bằng chứng về JPA mapping, migration và persistence **trong phạm vi test**. Nếu chỉ cần xác minh response contract nhanh, nhóm có thể thay một số dependency không liên quan bằng fake có kiểm soát; lựa chọn này phải nhất quán với mức bằng chứng mong muốn.

Một provider test không nên bị buộc phải kết nối mọi microservice thật. Sử dụng server HTTP thật để kiểm tra provider boundary **khác** với việc chạy end-to-end toàn hệ thống.

## 9. Xử lý security, context path và cấu hình chạy test

### Security filter

Nếu `inventory-service` dùng Spring Security, verifier có thể nhận `401 Unauthorized` dù endpoint nghiệp vụ trả đúng body. Cần xem xét điều gì thuộc hợp đồng:

- Nếu consumer gửi header xác thực, tương tác Pact phải biểu diễn request hợp lệ (tránh nhúng token production hoặc secret thật).
- Nếu mục tiêu là kiểm tra authorization của API, provider test cần một cơ chế token/test principal phù hợp với môi trường test.
- Nếu cần bỏ qua một lớp hạ tầng identity bên ngoài, dùng cấu hình test profile có phạm vi rõ ràng và kiểm thử bảo mật ở lớp riêng.

**Không nên vô hiệu hóa toàn bộ security một cách âm thầm** rồi tuyên bố test đã chứng minh API vận hành đúng ở môi trường có bảo mật thực tế.

### Context path hoặc base path

Giả sử ứng dụng cấu hình `server.servlet.context-path=/inventory`. Lúc đó endpoint thực có thể nằm tại:

```text
http://localhost:<port>/inventory/api/stock/SKU-42
```

Tùy cách contract và target được tổ chức, cần cấu hình base path thích hợp hoặc đồng bộ đường dẫn giữa Pact và ứng dụng. Không sửa bừa path trong Pact chỉ để che đi sự không tương thích: trước tiên phải quyết định **đường dẫn công khai thực sự được consumer sử dụng**.

### Dynamic port

Đừng dùng:

```java
context.setTarget(new HttpTestTarget("localhost", 8080));
```

khi Spring Boot chạy `RANDOM_PORT`. Lỗi kết nối hoặc, tệ hơn, request vô tình đi đến **một ứng dụng khác đang chạy ở cổng 8080** có thể làm kết quả sai lệch. Hãy lấy cổng từ `@LocalServerPort`.

### Profile và external dependencies

Một test profile như `contract-test` có thể thay thông tin kết nối DB, queue, secrets hoặc endpoint bên ngoài. Profile nên giữ hành vi API thực cần xác minh và chủ động cô lập phần hạ tầng ngoài phạm vi. Nếu profile thay cả logic serialize, mapping hoặc route khác với production, kết quả verification có thể không đại diện cho API dự kiến.

## 10. So sánh HTTP thật với MockMvc và các hướng test khác

| Tiêu chí | Pact `HttpTestTarget` + `RANDOM_PORT` | Pact `MockMvcTestTarget` | Consumer test với Pact mock server |
|---|---|---|---|
| Đối tượng kiểm tra | Provider implementation | Provider web layer qua MockMvc | HTTP client của consumer |
| Socket HTTP thật | Có | Không | Consumer gọi socket mock provider; provider thật không chạy |
| HTTP request phát từ | Pact verifier | Pact/MockMvc trong process | Client thật của consumer |
| Response kiểm tra | Response của server Spring Boot đang chạy | Response của MVC test infrastructure | Response mẫu từ Pact mock để consumer xử lý |
| Những lớp đi qua | Embedded server, filter đã cấu hình, route, controller, service và dependency được nối | Spring MVC stack được cấu hình cho MockMvc | Consumer adapter, HTTP serialization/deserialization và xử lý response |
| Chi phí thường gặp | Cao hơn slice test, cần khởi động server | Có thể nhẹ hơn; tùy loại Spring context | Thường tập trung và nhanh |
| Dùng khi nào | Muốn xác minh contract tại HTTP boundary gần ứng dụng chạy thực tế | Muốn xác minh nhanh web layer mà không cần server socket | Muốn chứng minh consumer thực sự tạo request hợp đồng |

`MockMvc` không vô giá trị: nó có thể bắt nhiều lỗi mapping, validation và JSON conversion. **Khác biệt** là ranh giới thực thi: `HttpTestTarget` gửi HTTP request đến một server đang nghe cổng, còn `MockMvcTestTarget` điều phối qua Spring MVC test API trong process.

Nếu mục tiêu là kiểm tra các đường dẫn, filter và serialization như client HTTP quan sát được, lựa chọn `RANDOM_PORT` thường phù hợp. Nếu mục tiêu chỉ là test controller slice có cô lập dependency, MockMvc có thể hiệu quả hơn.

## 11. Tình huống lỗi và cách tìm đúng nguyên nhân

| Hiện tượng từ provider verification | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| `Connection refused` | Server chưa chạy, sai host hoặc port | `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort`, `setTarget`, log khởi động |
| Timeout | Server chưa sẵn sàng, dependency chặn thread, timeout network/test | Thread dump/log server, DB/queue, timeout được cấu hình |
| Trả `404` thay vì `200` | Sai route/context path hoặc fixture không có SKU | Request thực tế, Spring mapping, provider state, commit dữ liệu |
| Trả `401`/`403` | Filter/authentication/CSRF không được chuẩn bị phù hợp | Header token, test security profile, Spring Security filter chain |
| Trả `415` | Content-Type của request không được controller chấp nhận | `consumes`, message converter, headers trong Pact |
| Trả `406` | Response không thỏa Accept header | `produces`, converter và request header |
| Trả `500` | Controller/service/DB lỗi | Server logs, exception, fixture và dependency trong test context |
| Status khớp nhưng thiếu field | DTO/Jackson naming thay đổi hoặc thiếu mapping | JSON thực tế và các trường consumer cần |
| Lỗi kiểu `availableQuantity` | Provider trả string thay vì integer | DTO, serializer, matching rule trong Pact |
| Test chập chờn theo thứ tự | State không cô lập, dữ liệu chưa commit, test song song | Fixture, transaction, cleanup và namespace dữ liệu |
| JUnit báo không có interaction | Sai provider name, Pact source hoặc selectors | `@Provider`, `@PactFolder`/`@PactBroker`, báo cáo số invocation |
| Build xanh nhưng Broker không có result | Chưa bật publish hoặc sai provider version/token | Kết quả test cục bộ và cấu hình công bố trên Broker |

### Ví dụ điều tra một lỗi `404`

Provider state `"SKU-42 has available stock"` chạy mà verifier vẫn nhận `404`. Hãy xác định:

1. `@State` có đúng tên so với interaction trong Pact không?
2. Fixture thực sự đã thêm dữ liệu `SKU-42` vào datasource mà server đang dùng chưa?
3. Transaction tạo fixture đã commit trước khi request HTTP được gửi chưa?
4. Target có đúng cổng của ứng dụng đang chạy không?
5. Endpoint thật có map `GET /api/stock/SKU-42` hay đang dùng context path khác?
6. Có filter nào sửa path, redirect hoặc trả `404` để che thông tin bảo mật không?

Chỉ khi biết rõ nguồn lỗi mới nên sửa provider state, route hoặc implementation. Không sửa status kỳ vọng trong hợp đồng từ `200` thành `404` chỉ để test qua khi consumer thật đang yêu cầu một response thành công.

## 12. Chọn Pact từ Broker thay vì chỉ dùng file local

Dùng `@PactFolder("pacts")` thuận tiện để phát triển và chẩn đoán. Khi nhiều nhóm phát triển độc lập, **Pact Broker** giúp kiểm soát nguồn hợp đồng và kết quả verification theo version.

Có thể thay nguồn Pact bằng:

```java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {
    // @BeforeEach, @State và @TestTemplate giữ cùng cơ chế HttpTestTarget.
}
```

Phải cấu hình URL, credentials và **consumer version selectors** phù hợp với Pact JVM đang dùng. `@PactBroker` không tự chọn đúng các phiên bản consumer được triển khai nếu thiếu chính sách chọn phiên bản. Cổng HTTP thật vẫn do `@SpringBootTest(RANDOM_PORT)` và `HttpTestTarget` tạo thành; nguồn hợp đồng local/Broker là một khía cạnh riêng.

### Phân biệt test pass với bằng chứng triển khai

- **Provider verification PASS cục bộ:** những Pact interaction đã nạp khớp với ứng dụng đang kiểm tra.
- **Verification result publish thành công:** Pact Broker ghi nhận nội dung Pact và provider version đã được xác minh.
- **`can-i-deploy` PASS theo môi trường:** Broker có đủ bằng chứng tương thích cho những participant versions liên quan trong môi trường đích.

Không được suy từ bước đầu tiên sang bước cuối cùng nếu thiếu kết quả publish hoặc dữ liệu môi trường. Khi provider thay response làm consumer cũ lỗi, việc verify Pact của consumer đang sử dụng và công bố đúng version có thể ngăn breaking change lọt vào rollout.

Trong Pact JVM, một kiểu cấu hình CI thường gặp là:

```properties
pact.verifier.publishResults=true
pact.provider.version=<immutable-provider-build-version>
pact.provider.branch=main
```

Đây là ví dụ các thuộc tính; phải truyền qua test runner theo phiên bản thư viện đang dùng và cung cấp Broker credentials phù hợp. `<immutable-provider-build-version>` là placeholder cần được thay bằng version/commit bất biến tương ứng với artifact đã verify, không nên ghi nguyên văn làm giá trị dùng chung.

## 13. Đưa HTTP provider verification vào CI/CD

Một pipeline có thể tổ chức:

```mermaid
flowchart TD
    A[Commit inventory-service] --> B[Unit + business tests]
    B --> C[Start Spring Boot RANDOM_PORT]
    C --> D[Load Pact từ Broker theo selectors]
    D --> E[Provider states tạo fixture]
    E --> F[HttpTestTarget verify interactions]
    F --> G{HTTP response khớp Pact?}
    G -->|Không| H[Report mismatch + sửa implementation/state]
    G -->|Có| I[Publish verification result với provider version]
    I --> J[can-i-deploy theo môi trường đích]
    J --> K{Đủ bằng chứng tương thích?}
    K -->|Có| L[Deploy + record deployment]
    K -->|Không| M[Bổ sung verification / xử lý breaking change]
```

Để pipeline có giá trị, cần:

1. **Nhận đúng Pact:** chọn hợp đồng của consumer versions đang cần được hỗ trợ; quan sát số Pact và interaction thực sự được chạy.
2. **Nhận đúng implementation:** chạy HTTP server từ đúng commit/artifact sẽ được đưa vào quá trình phát hành.
3. **Cô lập fixture:** provider states chuẩn bị dữ liệu độc lập; không cần database production hoặc token thật.
4. **Nhận đúng kết quả:** phân biệt lỗi HTTP connection, lỗi state setup và mismatch response.
5. **Publish đúng version:** công bố kết quả verification nếu quy trình sử dụng Broker; không dùng tag mơ hồ như `latest` để thay version bất biến.
6. **Chặn triển khai khi thiếu bằng chứng cần thiết:** `can-i-deploy` kiểm tra Matrix theo version/môi trường; không tự coi CI xanh là bằng chứng đầy đủ.
7. **Kiểm tra ngoài phạm vi contract:** integration/smoke/E2E khi cần để đánh giá database, Kafka, gateway, bảo mật và hành trình nghiệp vụ.

### Khi nào nên chạy các bài test khác?

Provider verification qua HTTP thật chứng minh **hợp đồng ở ranh giới HTTP**. Nếu giữ hàng không được trừ tồn kho hoặc transaction thất bại sau khi response đã trả, hãy thêm **business/integration tests**. Nếu response đúng nhưng route gateway production sai, hãy thêm **smoke/E2E** ở môi trường triển khai. Nếu một event Kafka bị đổi schema, hãy dùng **message contract tests** và integration tests cho luồng bất đồng bộ.

Khi nhóm dùng **Spring Cloud Contract** song song với Pact, Spring Cloud Contract có thể sinh provider-side tests và stub để consumer thử độc lập. Cả hai hướng đều cần xác định đúng HTTP boundary và quản lý phiên bản hợp đồng; annotation/API cụ thể khác nhau, nên không trộn lẫn DSL của hai công cụ vào cùng test mà thiếu chủ đích thiết kế.

## 14. Một bài thực hành theo từng bước

Giả sử bạn được giao xác minh `inventory-service` mà không khởi chạy `order-service` thật.

**Bước 1 — Xác định tương tác consumer cần.** Viết hoặc nhận Pact cho `GET /api/stock/SKU-42` với response `200` và trường `availableQuantity` kiểu số, cùng nhánh `404` cho SKU không tồn tại.

**Bước 2 — Khởi động Spring Boot qua HTTP thật.** Dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)`. Không tạo cổng cố định và không gọi trực tiếp method controller làm bằng chứng cho HTTP boundary.

**Bước 3 — Cấu hình Pact verifier.** Gắn `@Provider("inventory-service")`, khai báo nguồn Pact, nhận `@LocalServerPort` rồi dùng `context.setTarget(new HttpTestTarget("localhost", port))` trong `@BeforeEach`.

**Bước 4 — Chuẩn bị provider state.** Cài đặt `@State` cho tồn kho có sẵn và SKU không tồn tại; fixture phải ghi dữ liệu mà request HTTP có thể quan sát được.

**Bước 5 — Chạy tương tác.** Dùng `@TestTemplate`, `PactVerificationInvocationContextProvider` và `context.verifyInteraction()`. Kiểm tra có đúng số interaction được chọn, đúng trạng thái và response mismatch hợp đồng.

**Bước 6 — Thử một thay đổi phá vỡ.** Đổi trường DTO `availableQuantity` thành `stock` trong provider thử nghiệm. Verification của consumer còn phụ thuộc trường cũ phải phát hiện không tương thích theo contract được mô tả.

**Bước 7 — Phục hồi và công bố bằng chứng.** Khôi phục API tương thích hoặc phối hợp nâng phiên bản consumer, xác minh lại, rồi publish result lên Broker gắn đúng provider version nếu pipeline dùng Broker. Đánh giá khả năng triển khai theo môi trường bằng `can-i-deploy`.

**Bước 8 — Hoàn thiện lớp kiểm thử.** Thêm integration test cho repository và transaction, smoke test cho route gateway hoặc kiểm thử message nếu có Kafka. Đừng đánh đồng các bằng chứng đó với Pact verification.

## 15. Những sai lầm nên tránh

**“Dùng `@SpringBootTest` là chắc chắn có HTTP thật.”** Chưa đúng: cần web environment có server socket, chẳng hạn `RANDOM_PORT` hoặc `DEFINED_PORT`. Mặc định không bảo đảm kiểu khởi động mà `HttpTestTarget` cần.

**“Chỉ cần `@LocalServerPort` là Pact tự tìm đúng server.”** Không: vẫn phải đưa port đó vào `PactVerificationContext.setTarget(...)`.

**“`@TestTemplate` tự verify mọi interaction.”** Không: extension phải tạo các invocation và method phải gọi `context.verifyInteraction()`. Cũng phải kiểm tra selector/source nạp đúng tương tác.

**“Provider state đã lưu dữ liệu nên HTTP request chắc chắn nhìn thấy.”** Không: cần tính đến transaction, commit, datasource của server thread, cache và test chạy song song.

**“HTTP thật đồng nghĩa database/Kafka production đã được thử.”** Không: HTTP boundary thật có thể chạy cùng mock repository hoặc test container; phạm vi bằng chứng phụ thuộc những thành phần thật sự được nối.

**“Response đúng schema nghĩa là logic nghiệp vụ đúng.”** Không: matcher kiểu số không chứng minh lượng tồn kho đúng hay quyết định đặt hàng hợp lệ.

**“Test local xanh tức là đã có bằng chứng trên Pact Broker.”** Không: phải publish verification result đúng version và kiểm tra các phiên bản consumer có liên quan khi triển khai.

## 16. Checklist trước khi chấp nhận bài provider HTTP verification

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Có server HTTP thật không? | `@SpringBootTest(RANDOM_PORT)` khởi động thành công và port được cấp |
| Pact gửi đến đúng ứng dụng không? | `HttpTestTarget("localhost", port)` sử dụng `@LocalServerPort` thực tế |
| Đúng provider participant không? | `@Provider` trùng tên provider trong Pact |
| Đúng nguồn hợp đồng không? | `@PactFolder` hoặc `@PactBroker` và selectors hợp lệ |
| Interaction có thực sự được verify không? | `@TestTemplate` + extension + `verifyInteraction()`, số invocation đúng kỳ vọng |
| Tiền điều kiện đã được tạo chưa? | `@State` đúng tên và fixture commit/cô lập dữ liệu |
| Security/context path có đúng không? | Request đi qua filter và route mong muốn của test profile |
| Response có tương thích với consumer không? | Status, header, body, matcher được so theo Pact |
| Test chứng minh những dependency nào? | Nêu rõ DB/broker thật hay fake để hiểu giới hạn |
| Bằng chứng có dùng được ở CI/CD không? | Provider version bất biến, publish result và compatibility gate phù hợp |

**Ghi nhớ:** Xác minh qua HTTP thật trong Spring Boot là việc để Pact verifier **gửi request từ hợp đồng qua một cổng HTTP đang lắng nghe** của provider, rồi so **response thực tế** với kỳ vọng của consumer. Kết hợp `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort`, `HttpTestTarget`, `@State` và `PactVerificationContext.verifyInteraction()` giúp test bao phủ ranh giới HTTP có ý nghĩa. Kết quả này trở thành công cụ kiểm soát thay đổi giữa các dịch vụ khi được nối với quản lý phiên bản, kết quả verification trên Pact Broker và các cổng CI/CD phù hợp.
