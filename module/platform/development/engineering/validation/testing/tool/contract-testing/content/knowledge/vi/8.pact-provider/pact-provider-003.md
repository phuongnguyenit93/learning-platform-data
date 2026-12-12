# Vai trò của @Provider, @TestTemplate và PactVerificationContext

Khi xây dựng kiểm thử hợp đồng phía provider bằng **Pact JVM và JUnit 5**, ba thành phần xuất hiện cùng nhau rất thường xuyên là `@Provider`, `@TestTemplate` và `PactVerificationContext`. Tuy thường nằm trong một lớp test Java, chúng giải quyết **ba việc khác nhau**:

- `@Provider` cho Pact biết **dịch vụ provider nào** đang được xác minh.
- `@TestTemplate` cho JUnit 5 biết **phương thức test sẽ được thực thi thông qua một hoặc nhiều invocation** do extension cung cấp.
- `PactVerificationContext` giữ **ngữ cảnh xác minh tương tác Pact hiện tại**, cho phép cấu hình đích kiểm thử và yêu cầu Pact thực hiện verification.

Hiểu đúng ba vai trò này giúp xây dựng provider verification tự động trong Java/Spring, kiểm soát dữ liệu qua provider state, lấy hợp đồng từ Pact Broker, phát hiện thay đổi không tương thích với consumer và kết nối kết quả verification vào CI/CD.

## 1. Provider verification đang kiểm tra điều gì?

Giả sử hệ thống gồm:

- `order-service`: **consumer**, gọi API tồn kho trước khi nhận đơn hàng.
- `inventory-service`: **provider**, cung cấp API `GET /api/stock/{sku}`.

Consumer cần response như sau:

```http
GET /api/stock/SKU-42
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

Trong **consumer Pact test**, `order-service` gọi một Pact mock server; test xác minh request mà client thực sự gửi và tạo tệp Pact chứa kỳ vọng của consumer. Trong **provider Pact verification**, verifier đọc tệp Pact, chuẩn bị điều kiện dữ liệu, gửi request từ hợp đồng tới `inventory-service` đang chạy, rồi so response thực tế theo các kỳ vọng và matching rules.

```mermaid
flowchart TD
    C[Consumer test: order-service] --> M[Pact mock server]
    M --> A[Tệp Pact: consumer + provider + interactions]
    A --> B[Pact Broker hoặc thư mục Pact]
    B --> V[JUnit 5 provider verification]
    V --> S[Chuẩn bị provider state]
    S --> T[Gửi request tới inventory-service]
    T --> R[So khớp response thực tế với hợp đồng]
    R --> O[Kết quả verification gắn phiên bản provider]
```

Ba thành phần cần học ở đây thuộc **bước provider verification**. Chúng không thay thế consumer test và cũng không tự chứng minh mọi quy tắc nghiệp vụ hoặc hạ tầng production đều hoạt động.

## 2. Nhìn nhanh: mỗi thành phần làm gì?

| Thành phần | Thuộc về | Vai trò chính | Nếu thiếu hoặc dùng sai |
|---|---|---|---|
| `@Provider("inventory-service")` | Pact JVM | Chỉ định tên participant ở phía provider, liên hệ test với hợp đồng dành cho provider đó | Có thể không tìm đúng hợp đồng, không nhận diện đúng participant hoặc xác minh sai đối tượng |
| `@TestTemplate` | JUnit Jupiter | Đánh dấu phương thức được gọi theo các test invocation do extension tạo | JUnit không chạy phương thức như một test template |
| `@ExtendWith(PactVerificationInvocationContextProvider.class)` | JUnit 5 + Pact | Cung cấp các invocation và hỗ trợ injection ngữ cảnh Pact cho test template | Không có cơ chế Pact tạo các invocation tương ứng với tương tác; chỉ có `@TestTemplate` là chưa đủ |
| `PactVerificationContext` | Pact JVM | Ngữ cảnh của lượt verification: target, tương tác và thao tác `verifyInteraction()` | Không có điểm điều phối để chạy verification cho tương tác đang xét |
| `@State("...")` | Pact JVM | Chuẩn bị provider vào trạng thái tương ứng với tiền điều kiện trong hợp đồng | Provider có thể trả dữ liệu sai hoặc không tìm thấy fixture, khiến verification thất bại |
| `@PactBroker` / `@PactFolder` | Pact JVM | Chỉ định nguồn hợp đồng cần xác minh | Không có hợp đồng được nạp đúng nguồn hoặc đúng phiên bản |

Ba mục đầu của bài là trọng tâm; các annotation còn lại hỗ trợ để một verification thực sự có dữ liệu, hợp đồng và đích HTTP phù hợp.

## 3. @Provider: xác định danh tính provider cần xác minh

`@Provider` là annotation của **Pact provider JUnit support**, không phải `@Component`, `@Service` hay `@RestController` của Spring. Nó chỉ cho cơ chế Pact **participant provider** mà lớp test đang đại diện.

Ví dụ:

```java
@Provider("inventory-service")
class InventoryProviderPactTest {
    // Các thành phần xác minh sẽ đặt ở đây.
}
```

Tên `inventory-service` phải tương ứng với trường provider trong Pact mà consumer đã công bố:

```json
{
  "consumer": {
    "name": "order-service"
  },
  "provider": {
    "name": "inventory-service"
  }
}
```

Đây là một đoạn trích danh tính từ Pact, không phải toàn bộ tệp hợp đồng.

### Điều @Provider làm

- Gán định danh provider cho cấu hình verification ở lớp test.
- Giúp Pact liên hệ các tương tác/hợp đồng được nạp với provider phù hợp.
- Tạo cơ sở để quy trình công bố kết quả verification nhận diện đúng participant trong Pact Broker khi cấu hình xuất bản được bật.

### Điều @Provider không làm

- Không tự khởi động ứng dụng Spring Boot.
- Không chọn cổng HTTP, địa chỉ host hoặc base path của server.
- Không tự truy cập Pact Broker nếu chưa cấu hình nguồn hợp đồng và kết nối.
- Không chuẩn bị dữ liệu provider state.
- Không thay thế việc gọi `context.verifyInteraction()`.

Một lỗi cấu hình phổ biến là consumer tạo Pact cho `"inventory-service"` nhưng provider test dùng `@Provider("inventory")`. Hai tên không nhất quán dẫn đến việc chọn hợp đồng sai hoặc không tìm thấy đúng hợp đồng; tên provider nên được thống nhất giữa các nhóm và giữ ổn định qua vòng đời triển khai.

**Quy ước hữu ích:** đặt tên participant theo danh tính logic của dịch vụ, không gắn cổng HTTP hoặc tên pod vào đó. `inventory-service` có thể chạy ở những host và cổng khác nhau trong local, CI và staging nhưng vẫn là cùng một provider theo hợp đồng.

## 4. @TestTemplate: cơ chế JUnit 5 chạy một phương thức nhiều lần

`@TestTemplate` là annotation của **JUnit Jupiter**. Khác với một `@Test` thông thường, test template được thực thi dựa trên những **invocation contexts** mà extension cung cấp.

Trong Pact, mỗi invocation thường tương ứng với **một tương tác hợp đồng** cần verify. Nếu hợp đồng mô tả:

1. Lấy tồn kho khi SKU tồn tại.
2. Lấy tồn kho khi SKU không tồn tại.
3. Giữ hàng khi số lượng tồn đủ.
4. Từ chối giữ hàng khi hết hàng.

thì Pact extension có thể tạo các lượt verification tương ứng. Thông thường, mỗi lượt được JUnit báo cáo với tên tương tác giúp xác định tình huống lỗi.

Cấu hình tiêu biểu:

```java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
```

**Ý nghĩa từng dòng:**

- `@TestTemplate`: phương thức này là mẫu cho các test invocation.
- `@ExtendWith(PactVerificationInvocationContextProvider.class)`: đăng ký extension của Pact để tạo invocation cho tương tác được nạp và hỗ trợ cung cấp `PactVerificationContext`.
- `PactVerificationContext context`: nhận ngữ cảnh của lượt verification đang thực thi.
- `context.verifyInteraction()`: thực hiện verification cho tương tác hiện hành; lỗi so khớp hoặc lỗi chạy sẽ khiến invocation thất bại.

### Vì sao không dùng @Test thay cho @TestTemplate?

Một phương thức `@Test` tiêu chuẩn chỉ đại diện cho một lượt chạy theo cơ chế thông thường của JUnit 5. Nó không tự tạo test invocation riêng cho từng interaction trong Pact. Đổi `@TestTemplate` thành `@Test` mà không thiết kế lại tích hợp sẽ làm mất cơ chế mà Pact JUnit 5 dùng để lập lịch các interaction.

Ngược lại, chỉ viết `@TestTemplate` **không đủ**: JUnit cần ít nhất một `TestTemplateInvocationContextProvider` phù hợp. `PactVerificationInvocationContextProvider` đảm nhiệm vai trò đó trong ví dụ chuẩn.

### @TestTemplate không quyết định nội dung hợp đồng

Annotation này không tự đặt kỳ vọng HTTP status, body hay header. Những kỳ vọng đến từ tệp Pact. Nó cũng không xác nhận rằng số interaction được nạp là đúng theo mong đợi nếu cấu hình lọc hay nguồn hợp đồng bị sai. Khi pipeline có kết quả xanh nhưng không thấy invocation cần thiết, phải kiểm tra việc nạp Pact và báo cáo số lượng interaction được verify.

## 5. PactVerificationContext: ngữ cảnh và thao tác xác minh

`PactVerificationContext` là đối tượng do tích hợp Pact/JUnit 5 cung cấp cho một invocation đang chạy. Nó giúp **kết nối môi trường test hiện tại với interaction của Pact**.

Hai thao tác cơ bản thường thấy:

```java
@BeforeEach
void setUp(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", 8080));
}

@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
```

Ở đây:

- `setTarget(...)` cho verifier biết sẽ gửi request đến đâu. Với HTTP, `HttpTestTarget` chỉ định host và port của server provider.
- `verifyInteraction()` yêu cầu Pact sử dụng interaction đang xét, gửi request tới target và xác minh response mà provider trả về.

**Không tự tạo `new PactVerificationContext(...)` để thay thế đối tượng được extension cấp.** Ngữ cảnh này gắn với invocation do Pact tổ chức, nên phải được nhận qua cơ chế parameter injection mà thư viện cung cấp.

### Khi nào setTarget?

Một cách tổ chức thông dụng là đặt target trong `@BeforeEach`. Khi JUnit 5 thực thi các lượt test template, hook này được gọi trước mỗi lượt; target tương ứng được cấu hình trước khi `verifyInteraction()` chạy.

Với Spring Boot test chạy cổng ngẫu nhiên, không được cố định port `8080`. Phải lấy cổng server test thực tế, chẳng hạn qua `@LocalServerPort`, rồi truyền vào `HttpTestTarget`. Nếu dùng `MockMvcTestTarget` hoặc target loại khác do phiên bản Pact hỗ trợ, cấu hình sẽ khác; chọn target phù hợp với kiểu test đang chạy.

### Điều PactVerificationContext không đảm nhiệm

- Không tự đọc database hoặc tạo fixture khi thiếu provider state.
- Không tự tạo tệp Pact ở phía consumer.
- Không quyết định participant provider nếu không có cấu hình tương ứng.
- Không bảo đảm mọi interaction đều được chọn và verify khi filter/selector đang giới hạn phạm vi.
- Không thay thế logic assertion nghiệp vụ độc lập; nó xác minh **tương tác contract hiện hành**.

## 6. Ví dụ đầy đủ theo cấu trúc Spring Boot + Pact JUnit 5

Xem một provider `inventory-service` có endpoint `GET /api/stock/SKU-42`. Trong test Spring Boot, ứng dụng sẽ được chạy trên một cổng ngẫu nhiên để tránh va chạm port khi chạy local và CI.

Đoạn dưới đây minh họa cấu trúc phổ biến của Pact JUnit 5; các lớp `InventoryFixtures` và phương thức `replaceStock` là **test helper của ứng dụng**, cần cài đặt theo repository/database của dự án. Dependency, package và cấu hình Pact source phải phù hợp với phiên bản Pact JVM/Spring Boot đang sử dụng.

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
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixtures fixtures;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void skuAvailable() {
        fixtures.replaceStock("SKU-42", 5);
    }

    @State("SKU-99 does not exist")
    void skuMissing() {
        fixtures.removeStock("SKU-99");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Đọc từ trên xuống:**

1. `@Provider("inventory-service")` khai báo participant provider mà lớp test đại diện.
2. `@PactFolder("pacts")` khai báo nguồn Pact tại thư mục tương ứng, thay vì Pact Broker; đường dẫn phải đúng vị trí được thiết lập trong dự án.
3. `@SpringBootTest(RANDOM_PORT)` khởi động Spring Boot web server thật cho test và cấp một cổng động.
4. `@LocalServerPort` nhận port thực tế; `@BeforeEach` đặt target đúng port trước mỗi verification.
5. `@State` xác định cách chuẩn bị fixture cho từng tên provider state được ghi trong tương tác Pact.
6. `@TestTemplate` kết hợp `PactVerificationInvocationContextProvider` tạo các invocation; `verifyInteraction()` thực sự xác minh HTTP response.

Ví dụ này không cần lớp test tự gửi một request `RestTemplate` vào provider: verifier làm điều đó từ request đã được công bố trong Pact. Trách nhiệm test là **chọn đúng hợp đồng, đưa provider vào state phù hợp, cấu hình target và chạy verification**.

### Một tương tác Pact tương ứng

Một fragment đơn giản:

```json
{
  "description": "get stock for an existing SKU",
  "providerStates": [
    {
      "name": "SKU-42 has available stock"
    }
  ],
  "request": {
    "method": "GET",
    "path": "/api/stock/SKU-42"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "sku": "SKU-42",
      "availableQuantity": 5
    }
  }
}
```

Fragment này chỉ là **một interaction** trong tệp Pact, không phải Pact hoàn chỉnh. Tên provider state `"SKU-42 has available stock"` phải khớp với tên khai báo ở `@State`; nếu hợp đồng dùng tên khác thì callback sẽ không được tìm đúng.

Nếu provider trả `{"sku":"SKU-42","availableQuantity":"5"}` trong khi consumer yêu cầu số, verification có thể thất bại vì sai kiểu theo matcher/expectation của Pact. Nếu provider không có dữ liệu SKU-42 và trả `404`, hãy kiểm tra việc chuẩn bị provider state trước khi coi đó là lỗi API.

## 7. Thay @PactFolder bằng @PactBroker như thế nào?

`@Provider` vẫn giữ nguyên khi thay nguồn hợp đồng. Trong mô hình nhiều nhóm phát triển độc lập, Pact Broker thuận tiện hơn thư mục local vì lưu Pact của các phiên bản consumer và kết quả verification của provider.

Ví dụ lớp test dùng Broker:

```java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    // setTarget(@BeforeEach), @State và @TestTemplate như ví dụ trước.
}
```

Cần cấu hình địa chỉ Broker, quyền truy cập, cách chọn consumer versions, nhánh hoặc selector theo khả năng của phiên bản Pact đang dùng. Các thông số này có thể được cấp qua cấu hình test runner/CI. **`@PactBroker` không tự cung cấp thông tin đăng nhập hoặc chọn đúng phiên bản nếu cấu hình chưa đầy đủ.**

Một quy trình thường gặp:

- Consumer `order-service` chạy consumer Pact test, sinh Pact với provider `inventory-service`.
- Consumer công bố Pact lên Broker kèm phiên bản/nhánh hoặc metadata tương ứng.
- Provider build chạy `InventoryProviderPactTest`, tải các hợp đồng liên quan và xác minh trên implementation đang được xây dựng.
- Kết quả verification được công bố về Broker với đúng phiên bản provider.
- Pipeline trước triển khai sử dụng kết quả tương thích theo phiên bản và môi trường mục tiêu, chẳng hạn `can-i-deploy`.

**Phân biệt hai loại cấu hình:** `@Provider` xác định **ai đang được xác minh**; `@PactBroker` hoặc `@PactFolder` xác định **hợp đồng đến từ đâu**. Chúng không thay nhau và không trực tiếp cấu hình target HTTP.

## 8. Thứ tự diễn ra trong một verification

Các bước khái niệm khi JUnit/Pact đã được cấu hình đầy đủ:

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant X as Pact invocation extension
    participant T as Provider test class
    participant P as inventory-service
    J->>X: Yêu cầu invocation contexts
    X-->>J: Các interaction được chọn
    loop Với mỗi interaction
        J->>T: @BeforeEach(context)
        T->>T: context.setTarget(HttpTestTarget)
        X->>T: Chuẩn bị @State liên quan
        J->>T: @TestTemplate(context)
        T->>X: context.verifyInteraction()
        X->>P: HTTP request theo Pact
        P-->>X: HTTP response thực tế
        X-->>J: Kết quả so khớp response
    end
```

Sơ đồ trình bày các **trách nhiệm logic**, không cố định mọi callback nội bộ của từng phiên bản Pact JVM. Điều cần nhớ là provider state phải sẵn sàng trước khi request được verify, target phải được cấu hình và `verifyInteraction()` phải được gọi cho interaction hiện tại.

### Ba câu hỏi kiểm tra kết quả

- **Có đúng hợp đồng cần verify không?** Kiểm tra tên `@Provider`, nguồn Pact và các selector/filter; một lượt build xanh nhưng không chạy interaction có thể gây cảm giác an toàn sai.
- **Provider có ở đúng trạng thái không?** Kiểm tra tên `@State`, fixture và dữ liệu bị chia sẻ giữa các test.
- **Request có đến đúng implementation không?** Kiểm tra `setTarget`, port của Spring Boot, base path và môi trường server test.

## 9. Provider state: liên quan chặt với ngữ cảnh nhưng có nhiệm vụ riêng

`@State` mô tả **tiền điều kiện** cho tương tác Pact, ví dụ “SKU-42 có tồn kho bằng 5”. Nó không phải một matcher của response. Nếu test vừa verify luồng còn hàng vừa verify luồng hết hàng, có thể cần hai state:

```java
@State("SKU-42 has available stock")
void stockAvailable() {
    fixtures.replaceStock("SKU-42", 5);
}

@State("SKU-42 is out of stock")
void outOfStock() {
    fixtures.replaceStock("SKU-42", 0);
}
```

Từng tương tác trong Pact phải ghi tên state tương ứng. Khi verification chuẩn bị đúng state:

- Endpoint trả đúng response cho điều kiện đã thỏa thuận.
- Dữ liệu test độc lập, không phụ thuộc trạng thái còn sót từ tương tác trước.
- Failure có thể được phân biệt giữa lỗi setup state và lỗi provider không tương thích response.

Nếu có state động, Pact hỗ trợ cơ chế trao đổi tham số/generator theo phiên bản và cấu hình tương ứng. Không nên tự ý suy ra mọi trường động trong response sẽ được tạo hợp lệ chỉ nhờ `@State`; matcher, generator và fixture là ba vai trò khác nhau.

### Cô lập dữ liệu đúng cách

Ví dụ test chạy với database thật cần tạo fixture ngắn gọn và xác định. Có thể dùng repository của Spring để xóa/lưu dữ liệu kiểm thử, hoặc một test fixture service chuyên trách. Với test chạy song song, phải tránh để nhiều invocation cùng ghi vào một bản ghi dùng chung mà không có cách cô lập.

Trong môi trường dùng Testcontainers, có thể dùng PostgreSQL riêng cho suite và làm sạch dữ liệu từng invocation. Khi gọi hệ thống bên ngoài hoặc message broker, cần chú ý tác dụng phụ của mỗi interaction; rollback transaction trong test class không tự động hoàn tác request HTTP đã được server khác xử lý.

Không nên dùng các dữ liệu production hoặc token thật để chuẩn bị provider state.

## 10. Những lỗi thường gặp khi dùng ba thành phần

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy các Pact interaction được verify | Sai tên `@Provider`, chọn sai nguồn/selector hoặc thiếu Pact | Kiểm tra tên provider trong Pact, loader và số invocation thực chạy |
| JUnit không tạo invocation cho method | Thiếu `@TestTemplate` hoặc `PactVerificationInvocationContextProvider` | Dùng đúng cặp annotation và dependency Pact JUnit 5 |
| Phương thức test chạy nhưng không có verification thực tế | Không gọi `context.verifyInteraction()` | Đảm bảo phương thức template gọi API xác minh |
| Test gọi nhầm server hoặc kết nối bị từ chối | Target host/port sai, Spring server chưa khởi động | Dùng `@SpringBootTest(RANDOM_PORT)` và `@LocalServerPort`; set target trước khi verify |
| Lỗi injection tham số `PactVerificationContext` | Extension chưa được đăng ký đúng hoặc setup khác cơ chế Pact | Kiểm tra JUnit Jupiter và annotation extension |
| Pact yêu cầu provider state nhưng không tìm được callback | Tên `@State` không khớp hợp đồng | Đồng bộ tên state và kiểm tra namespace dữ liệu |
| Provider trả `404` trong kịch bản kỳ vọng `200` | Fixture thiếu, state sai hoặc endpoint sai | Kiểm tra state và log request/response từ verifier |
| Pact mismatch kiểu field hoặc status | API provider thay đổi phá vỡ expectation | Sửa implementation hoặc phối hợp thay đổi hợp đồng có kiểm soát |
| Test trên local xanh nhưng CI không tìm thấy Pact | Đường dẫn `@PactFolder` hoặc cấu hình Broker khác | Cấu hình nguồn hợp đồng ổn định và rõ ràng theo môi trường |
| Build xanh dù chưa xác minh contract của consumer đang chạy | Chọn Pact version/filter không phù hợp | Kiểm tra selector, báo cáo interaction count và kết quả trong Broker |
| Test chập chờn theo thứ tự chạy | Fixture/state dùng chung, request gây tác dụng phụ | Cô lập dữ liệu, dọn state và xem xét giới hạn song song |

### Ví dụ lỗi dễ nhầm

**Trường hợp A: khai báo `@Provider` đúng nhưng port sai.**

`@Provider("inventory-service")` chỉ xác định danh tính participant. Nếu Spring Boot khởi động ở cổng `49231` còn `HttpTestTarget` trỏ `8080`, request verification sẽ không đến đúng instance. Giải pháp là lấy port test thực tế, không đổi tên provider.

**Trường hợp B: `@TestTemplate` chạy nhưng không gọi `verifyInteraction()`.**

`@TestTemplate` không tự phát HTTP request. Nếu phương thức rỗng hoặc chỉ assert một cờ, kết quả JUnit không chứng minh response provider đúng hợp đồng. Cần giữ lệnh `context.verifyInteraction()` trong phương thức được extension gọi.

**Trường hợp C: dùng `@State` để “sửa” response mismatch.**

Nếu API đã đổi tên `availableQuantity` thành `stock`, chuẩn bị fixture đúng vẫn không làm trường cũ xuất hiện trong JSON. Đây là thay đổi hợp đồng cần sửa provider hoặc điều phối nâng cấp consumer, không phải lỗi provider state.

**Trường hợp D: chỉ verify Pact mới nhất.**

Một consumer đã triển khai phiên bản cũ vẫn cần trường `availableQuantity`. Nếu provider chỉ verify Pact cho consumer mới đã chuyển sang `stock`, test có thể xanh nhưng phá vỡ consumer đang chạy. Hãy chọn hợp đồng và đánh giá triển khai theo **version và môi trường** trong Pact Broker.

## 11. Phối hợp với kiểm thử nghiệp vụ, hạ tầng và Spring Cloud Contract

Provider verification tập trung vào việc trả lời: *“Phiên bản hiện tại của provider có đáp ứng những tương tác mà consumer đã công bố không?”* Nó không thay thế các lớp kiểm thử khác.

Ví dụ `inventory-service` trả JSON đúng hợp đồng với `availableQuantity = 5` nhưng số lượng thực tế trong database bị tính sai do một truy vấn SQL. Contract verification có thể xanh với fixture được dựng để trả response hợp lệ, trong khi nghiệp vụ tồn kho sai. Cần thêm:

- **Unit/business test** cho quy tắc tính hàng khả dụng, giữ hàng và chống giữ vượt tồn.
- **Integration test** cho repository, transaction, serialization và migrations trên database kiểm thử thật.
- **Message contract test** nếu `inventory-service` phát sự kiện cho consumer khác; kết hợp integration test qua broker thực khi cần.
- **E2E/smoke test** cho các hành trình trọng yếu chạy qua nhiều dịch vụ và cấu hình triển khai.

Trong hệ sinh thái Spring, **Spring Cloud Contract** cũng hỗ trợ kiểm thử hợp đồng phía provider, nhưng tổ chức khác: hợp đồng DSL có thể sinh test đối với implementation và tạo stub để consumer sử dụng. `@Provider`, `@TestTemplate` và `PactVerificationContext` đang bàn là **các thành phần của Pact JVM/JUnit 5**, không phải annotation/API bắt buộc khi dùng Spring Cloud Contract.

Nếu nhóm sử dụng cả hai công cụ, cần xác định nguồn hợp đồng, quyền sở hữu và phiên bản stub/Pact rõ ràng; tránh hai bộ hợp đồng diễn đạt những yêu cầu mâu thuẫn cho cùng endpoint.

## 12. Gắn provider verification với CI/CD và Pact Broker

Một luồng triển khai có thể tổ chức:

```mermaid
flowchart LR
    C[Consumer CI] -->|Publish Pact + consumer version| B[Pact Broker]
    P[Provider CI: JUnit 5 + Pact verification] -->|Tải Pact theo selectors| B
    B -->|Interactions| P
    P -->|Verification result + provider version| B
    B --> G[can-i-deploy theo môi trường]
    G --> D[Quyết định triển khai]
```

Trong provider pipeline, những bước có giá trị là:

1. Khởi động implementation provider cần verify cùng dependency test cần thiết.
2. Chuẩn bị fixture có thể tái lập cho các provider state.
3. Nạp Pact từ Broker theo cấu hình chọn đúng consumer versions liên quan.
4. Chạy template verification; quan sát số interaction và từng kết quả so khớp.
5. Công bố verification result cùng **provider version** nếu được cấu hình.
6. Dùng `can-i-deploy` theo participant version và môi trường đích trước khi rollout; cập nhật thông tin triển khai để quyết định sau chính xác.

**Không gắn kết quả verification với tên branch chung chung thay cho định danh phiên bản build.** Cùng một provider có thể có nhiều bản triển khai khác nhau trong các môi trường. Kết quả verification chỉ hỗ trợ quyết định khi liên kết đúng các phiên bản đã chạy hoặc sắp được triển khai.

Một provider build xanh chỉ có giá trị về contract khi **các tương tác cần thiết thực sự được chạy**. Nếu chỉ thấy 0 invocation hoặc contract loader không lấy được Pact, kiểm tra cấu hình nguồn/selector trước khi coi pipeline đủ bằng chứng tương thích.

## 13. Mẫu ghi nhớ và checklist triển khai

| Câu hỏi | Thành phần cần nhìn |
|---|---|
| “Tôi đang xác minh dịch vụ tên gì?” | `@Provider("...")` |
| “Pact lấy hợp đồng từ đâu?” | `@PactBroker` hoặc `@PactFolder` |
| “JUnit lấy các lượt kiểm thử tương tác từ đâu?” | `@TestTemplate` + `PactVerificationInvocationContextProvider` |
| “Verifier phải gọi HTTP server nào?” | `PactVerificationContext.setTarget(...)` |
| “Ai thực sự gửi request và so response?” | `PactVerificationContext.verifyInteraction()` |
| “Ai tạo dữ liệu cần có trước request?” | `@State("...")` và test fixtures |
| “Ai quyết định hai phiên bản có thể cùng triển khai?” | Kết quả provider verification được công bố và cổng tương thích Pact Broker, ví dụ `can-i-deploy` |

Trước khi chấp nhận provider contract test là hoàn tất, hãy tự kiểm tra:

- Tên `@Provider` trùng với tên provider trong những Pact mà consumer công bố.
- Nguồn Pact và các selectors thực sự nạp **đúng những tương tác phải verify**.
- `@TestTemplate` được gắn `PactVerificationInvocationContextProvider`, và method gọi `verifyInteraction()`.
- `@BeforeEach` cấu hình đúng `HttpTestTarget` tương ứng với Spring server đang chạy.
- Provider states có tên khớp, dữ liệu cô lập và có thể tái lập.
- Kết quả CI ghi nhận rõ provider version, số lượng tương tác và trạng thái verification.
- Các rủi ro nghiệp vụ/hạ tầng nằm ngoài hợp đồng được kiểm chứng bằng test phù hợp.

**Ghi nhớ:** `@Provider` trả lời **“verify ai?”**; `@TestTemplate` cùng Pact extension trả lời **“JUnit chạy các tương tác như thế nào?”**; `PactVerificationContext` trả lời **“interaction này được gửi đến đâu và được verify ra sao?”**. Ba thành phần cùng phối hợp mới biến Pact do consumer công bố thành bằng chứng xác minh provider có thể sử dụng trong quy trình Java/Spring và CI/CD.
