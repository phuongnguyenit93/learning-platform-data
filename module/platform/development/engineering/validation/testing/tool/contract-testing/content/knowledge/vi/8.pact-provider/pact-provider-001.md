# Luồng xác minh provider từ pact file

## 1. Mục tiêu bài học và bài toán tích hợp

Trong một hệ thống microservices, **checkout-service** gọi **inventory-service** để lấy tồn kho, tạo reservation và xử lý các trạng thái lỗi. Checkout có thể đã viết **Pact consumer test**, chạy HTTP client thật qua Pact mock server và tạo ra file hợp đồng. Tuy nhiên, file đó chỉ phản ánh **những tương tác checkout cần và đã kiểm thử với mock**; nó chưa chứng minh inventory-service thật đáp ứng các tương tác ấy.

**Pact provider verification** là bước đối chiếu hợp đồng với implementation thật của provider. Công cụ verifier đọc các interaction từ pact file, chuẩn bị điều kiện theo **provider state**, gửi HTTP request đến provider đang chạy trong môi trường kiểm thử và so khớp response thực với status, header, body và **matching rules** của pact. Kết quả xác minh được gắn với phiên bản provider để phục vụ quyết định triển khai.

Bài thuộc chương **Pact provider** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Phạm vi module là kiểm thử hợp đồng bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification và stub, có cô lập dữ liệu, phát hiện breaking change, quản lý phiên bản và CI/CD. Bài này tập trung vào **toàn bộ luồng xác minh provider từ pact file**, không chỉ cách chạy một assertion HTTP riêng lẻ.

Sau bài học, bạn có thể:

1. Mô tả đường đi từ pact file local hoặc Pact Broker đến provider verifier.
2. Cấu hình một ví dụ Pact JVM JUnit 5 để gọi Spring Boot provider thật.
3. Giải thích vai trò của provider state và dựng dữ liệu test tái lập được.
4. Đọc kết quả matching status, headers, JSON body và nhận diện nguyên nhân fail.
5. Phân biệt một verification thành công với khả năng triển khai an toàn của các phiên bản cụ thể.
6. Tích hợp verification vào pipeline CI/CD và tránh các cách kiểm thử xanh giả.

## 2. Phân biệt các vai trò trong quy trình

| Thành phần | Là gì? | Có làm gì trong bước provider verification? |
| --- | --- | --- |
| **Consumer** | Ứng dụng sử dụng API, ví dụ checkout-service. | Định nghĩa interaction theo nhu cầu thực tế và tạo pact file từ consumer test. |
| **Pact file** | JSON artifact chứa tên consumer/provider, request, response, provider state và matching rules. | Là nguồn điều kiện kiểm tra; verifier phải đọc đúng file và phiên bản cần xác minh. |
| **Provider** | API được consumer sử dụng, ví dụ inventory-service. | Chạy implementation thật trong môi trường test và trả HTTP response cho verifier. |
| **Pact provider verifier** | Công cụ Pact JVM thực thi các interaction trên provider. | Chuẩn bị state, gọi endpoint thật và đối chiếu response với pact. |
| **Provider state handler** | Mã chuẩn bị tiền điều kiện nghiệp vụ. | Tạo/reset fixture để mỗi interaction tái lập được. |
| **Pact Broker** | Dịch vụ quản lý pact, các pacticipant, phiên bản và kết quả verification. | Phân phối pact phù hợp, ghi nhận provider version nào đã verify pact nào. |
| **CI/CD** | Pipeline chạy test, publish artifact/result và chặn triển khai khi cần. | Bảo đảm verification diễn ra trên phiên bản mới, có version chính xác và kết quả được sử dụng. |

**Điểm phân biệt quan trọng:** Pact mock server dùng trong **consumer test** là một server giả lập. Trong **provider verification**, đối tượng nhận request phải là **inventory-service thật**. Nếu chỉ chạy verifier trước một WireMock stub mô phỏng inventory-service, bạn đang kiểm tra dữ liệu giả do mình viết, không kiểm tra implementation provider.

## 3. Sơ đồ luồng từ consumer pact đến provider verification

~~~mermaid
sequenceDiagram
    participant C as Checkout consumer CI
    participant B as Pact Broker
    participant V as Pact JVM provider verifier
    participant S as Provider state setup
    participant P as Inventory Spring Boot
    C->>C: Chạy consumer Pact test qua mock server
    C->>C: Sinh pact file từ interactions
    C->>B: Publish pact theo consumer version/branch
    V->>B: Tải các pact cần xác minh
    B-->>V: Pact + matching rules + provider states
    loop Với từng interaction
        V->>S: Thiết lập provider state
        S->>P: Chuẩn bị dữ liệu/phụ thuộc test
        V->>P: Gửi HTTP request đã mô tả
        P-->>V: Status + headers + body thật
        V->>V: So khớp theo pact
    end
    V->>B: Publish verification result + provider version
    C->>B: Hỏi can-i-deploy trước triển khai
    B-->>C: Bằng chứng tương thích theo phiên bản
~~~

Đây là **luồng qua Broker**. Trong môi trường học tập hoặc bước phát triển đầu tiên, verifier cũng có thể đọc **pact file cục bộ** thay vì tải từ Broker. Hai đường lấy file có cùng mục tiêu kiểm thử provider, nhưng chỉ luồng có quản lý và publish kết quả phiên bản mới cung cấp đủ dữ liệu để Pact Broker đánh giá các kết hợp phiên bản.

### Hai tầng bằng chứng

- **Consumer test xanh:** checkout thực hiện được interaction với Pact mock server và hiểu response ví dụ.
- **Provider verification xanh:** một phiên bản inventory-service đang được test đáp ứng những interaction được xác minh từ pact.

Hai điều này bổ trợ nhau. Chúng không có nghĩa mọi hành vi nghiệp vụ, mọi dữ liệu production hoặc mọi phiên bản đang triển khai đều đã được kiểm tra. Những điều không nằm trong pact hoặc matching rules không tự được kiểm tra.

## 4. Đọc pact file trước khi cấu hình provider

Giả sử checkout-service đã tạo file **checkout-service-inventory-service.json**. Một biểu diễn pact được rút gọn để minh họa:

~~~json
{
  "consumer": {
    "name": "checkout-service"
  },
  "provider": {
    "name": "inventory-service"
  },
  "interactions": [
    {
      "description": "GET tồn kho khi SKU-123 tồn tại",
      "providerStates": [
        {
          "name": "SKU-123 tồn tại trong kho kiểm thử"
        }
      ],
      "request": {
        "method": "GET",
        "path": "/api/stocks/SKU-123",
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
          "sku": "SKU-123",
          "available": 7,
          "backorder": false
        },
        "matchingRules": {
          "body": {
            "$.available": {
              "matchers": [{"match": "integer"}]
            },
            "$.backorder": {
              "matchers": [{"match": "type"}]
            }
          }
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
~~~

Đây là **ví dụ giải thích ý nghĩa**, không phải kết quả sinh nguyên văn từ một phiên bản Pact JVM xác định. Pact Specification và cách biểu diễn matching rules có thể thay đổi theo phiên bản; file thực tế còn có thể có các trường metadata bổ sung.

Provider verifier sẽ sử dụng:

1. **provider.name:** chỉ lấy/verify pact thuộc inventory-service.
2. **description:** tên interaction hiển thị khi báo cáo thành công hoặc thất bại.
3. **providerStates:** tiền điều kiện phải chuẩn bị trước khi gửi request.
4. **request:** HTTP method, path, query, headers, body cần gửi đến provider.
5. **response.status:** giá trị status cụ thể phải đối chiếu.
6. **response.headers/body/matchingRules:** điều kiện phản hồi phải đáp ứng.

Ví dụ **available = 7** trong response mẫu không nhất thiết là equality. Nếu matching rule của **$.available** là integer, provider có thể trả **9** mà vẫn hợp lệ về kiểu. Nếu **sku** không có matcher nới lỏng và được mô tả là giá trị cố định, response SKU khác có thể không khớp. Luôn đọc cả **giá trị mẫu lẫn matching rules**, không chỉ nhìn body JSON.

### Đúng tên provider nhưng sai artifact vẫn là rủi ro

Một file cũ của checkout-service có thể không chứa interaction mới mà consumer vừa thêm. Khi provider verify file cũ và báo xanh, kết quả **không chứng minh** provider đáp ứng hợp đồng mới. Cần xác định nguồn artifact, consumer version, branch hoặc revision khi chọn pact để verify.

## 5. W1 về mặt quy trình học: chọn nguồn pact

Provider verification thường có hai nguồn pact.

### 5.1. Pact file cục bộ

Trong bước đầu học tập, team có thể lấy file pact sinh từ consumer test, lưu dưới một thư mục test đã kiểm soát, ví dụ:

~~~text
src/test/pacts/
  checkout-service-inventory-service.json
~~~

JUnit provider verifier đọc các pact này và gọi ứng dụng Spring Boot chạy trong test. Ưu điểm: dễ tái hiện, không phụ thuộc mạng hoặc quyền truy cập Broker khi học và debug. Nhược điểm: có thể kiểm tra **file lỗi thời**, không thấy tất cả consumer hiện đang dùng provider và không tự lưu được ma trận tương thích giữa các phiên bản.

### 5.2. Pact Broker

Ở CI/CD, hướng thường dùng là tải pact liên quan từ Pact Broker theo cấu hình chọn consumer version/branch/tag hoặc consumer version selector được hệ thống Pact hỗ trợ.

Điều cần thống nhất:

- **Provider name:** khớp chính xác tên trong pact.
- **Broker endpoint:** URL và phương thức xác thực từ secret của CI, không hardcode token trong repository.
- **Consumer versions/branches:** chọn đúng phạm vi các hợp đồng liên quan đến môi trường/luồng phát triển.
- **Provider version:** commit hoặc build ID của inventory-service thật được kiểm thử.
- **Publish verification results:** được bật và mang version/branch hợp lệ nếu muốn dùng ma trận tương thích.

Không nên dùng quy tắc “chỉ kiểm tra pact mới nhất” một cách mù quáng. Có thể có nhiều consumer version đang triển khai hoặc sắp triển khai; chúng có thể yêu cầu những interaction khác nhau. Phạm vi chọn pact phải phù hợp với chính sách tương thích của hệ thống.

## 6. Các bước verifier thực hiện đối với một interaction

Một interaction **GET /api/stocks/SKU-123** đi qua những bước sau:

| Bước | Hành động | Kết quả cần kiểm chứng |
| --- | --- | --- |
| 1 | Đọc pact file và tìm interaction của inventory-service | Không nhầm consumer/provider, không dùng file cũ. |
| 2 | Tìm handler của state “SKU-123 tồn tại trong kho kiểm thử” | State được nhận diện và chuẩn bị thành công. |
| 3 | Tạo hoặc reset fixture dữ liệu của inventory-service | Kho có SKU-123, điều kiện nghiệp vụ ổn định. |
| 4 | Verifier gửi GET và các header/path/query theo pact | Gọi **provider HTTP thật**, không gọi Pact mock server. |
| 5 | Inventory-service xử lý request và trả response thật | Controller/service/serialization đã chạy. |
| 6 | Verifier so khớp status, headers, body với matching rules | Chỉ fail khi vi phạm điều kiện pact thực sự bảo vệ. |
| 7 | Tạo kết quả interaction pass/fail | Có thông tin mismatch để debug. |
| 8 | Tổng hợp, publish kết quả nếu dùng Broker | Kết quả gắn đúng provider version đã test. |

Trường hợp state handler thiếu, server không khởi động, database không sẵn sàng hoặc HTTP request bị từ chối kết nối, lần verify **không thể khẳng định hợp đồng đã được đáp ứng**. Hãy phân biệt **lỗi môi trường/setup** với **mismatch thực sự giữa response và pact**.

## 7. Ví dụ Spring Boot provider thật

Giả sử inventory-service có API:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Provider trả dữ liệu trong database:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 9,
  "backorder": false
}
~~~

Ở đây available **9** thay vì **7** của pact mẫu. Nếu matching rule yêu cầu integer, khác biệt số lượng này không nhất thiết vi phạm hợp đồng.

Controller tối giản:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/stocks")
public class StockController {

    private final StockService service;

    public StockController(StockService service) {
        this.service = service;
    }

    @GetMapping("/{sku}")
    ResponseEntity<StockResponse> getStock(@PathVariable String sku) {
        return ResponseEntity.ok(service.getStock(sku));
    }
}
~~~

Với DTO:

~~~java
public record StockResponse(
    String sku,
    int available,
    boolean backorder
) {}
~~~

**StockService** là lớp ứng dụng đọc dữ liệu và xử lý khi không tìm thấy SKU; ví dụ lược bỏ phần hiện thực để tập trung vào Pact. Trong provider verification, phải khởi chạy ứng dụng/HTTP layer thật và dựng dữ liệu để StockService có thể trả SKU-123 theo yêu cầu. Không giả mạo toàn bộ StockController bằng WireMock khi mục tiêu là xác minh chính controller này.

## 8. Pact JVM JUnit 5: mẫu provider verification hoàn chỉnh

Ví dụ dưới minh họa **Pact JVM provider JUnit 5** với **Spring Boot chạy ở cổng ngẫu nhiên**. Các import, annotation và API cần đối chiếu với **phiên bản Pact JVM/Spring Boot mà dự án chọn**; tên class có thể thay đổi theo phiên bản.

Ví dụ dependency Gradle Kotlin DSL:

~~~kotlin
dependencies {
    // Chọn phiên bản Pact JVM tương thích với dự án.
    testImplementation("au.com.dius.pact.provider:junit5:<pact-version>")

    // Thường được project Spring Boot khai báo sẵn.
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

Lớp verification:

~~~java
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
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
@Provider("inventory-service")
@PactFolder("src/test/pacts")
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    StockTestFixture stockFixture;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-123 tồn tại trong kho kiểm thử")
    void skuExists() {
        stockFixture.resetStockFor("SKU-123");
        stockFixture.insertStock("SKU-123", 9, false);
    }

    @State("SKU-MISSING không tồn tại")
    void skuMissing() {
        stockFixture.deleteStockIfExists("SKU-MISSING");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

**StockTestFixture** là helper của ứng dụng kiểm thử: cần được hiện thực bằng repository/transaction hoặc cơ chế thiết lập dữ liệu test. Nó không phải class có sẵn của Pact. Trong đoạn ví dụ, phải cấu hình profile **contract-test** sử dụng database và các dependency **dành riêng cho test**, không trỏ đến production.

### Đọc lớp test theo luồng thực thi

1. **@SpringBootTest(RANDOM_PORT):** Spring Boot khởi chạy ứng dụng test với HTTP server thật trên cổng khả dụng.
2. **@Provider("inventory-service"):** khớp với tên provider trong pact file.
3. **@PactFolder("src/test/pacts"):** verifier lấy pact cục bộ của cặp consumer–provider; với Broker sẽ dùng cấu hình loader tương ứng.
4. **@LocalServerPort:** lấy cổng HTTP thực mà ứng dụng test đang nghe.
5. **@BeforeEach và HttpTestTarget:** trỏ Pact verifier vào **localhost:port** của Spring Boot; không trỏ tới một stub mô phỏng provider.
6. **@State:** liên kết tên provider state trong pact với hàm dựng fixture.
7. **@TestTemplate + PactVerificationInvocationContextProvider:** tạo invocation theo những interaction được chọn.
8. **context.verifyInteraction():** thực thi request và so khớp response thật với pact.

Pact JVM có thể yêu cầu cấu hình bổ sung khi dùng HTTPS, base path, authentication, request filter, message pact hoặc plugin. Ví dụ này là **HTTP request/response** thông thường. Khi provider nằm sau gateway hoặc yêu cầu token, cần thiết kế test target và cơ chế xác thực phù hợp mà không đưa secret vào pact.

### Vì sao không sử dụng mock bean thay cho toàn bộ service?

Đôi khi có thể mock **một phụ thuộc ngoại vi của provider** để cô lập điều kiện test, chẳng hạn mock HTTP pricing-service bằng WireMock. Nhưng nếu mock luôn StockService trả về một object có sẵn, bài verification có thể bỏ sót lỗi repository/logic xử lý của inventory-service. Mức cô lập phải được chọn minh bạch: tối thiểu cần đi qua **HTTP endpoint và code chịu trách nhiệm đáp ứng contract**.

## 9. Provider state: tiền điều kiện, không phải kết quả giả

Một interaction trong pact nói rằng:

~~~text
given: SKU-123 tồn tại trong kho kiểm thử
request: GET /api/stocks/SKU-123
response: 200 + JSON có sku, available, backorder
~~~

**Provider state handler** phải đảm bảo điều kiện trước khi verifier gửi request. Nó không được trả thẳng response thay cho provider và không nên sửa pact file chỉ để khớp dữ liệu tình cờ đang có.

### Ví dụ ma trận state

| Interaction | State cần dựng | Điều cần tránh |
| --- | --- | --- |
| GET SKU tồn tại | Tạo SKU-123 với lượng tồn hợp lệ | Dùng SKU đã có sẵn từ môi trường shared. |
| GET SKU không tồn tại | Đảm bảo SKU-MISSING không có | Xóa bản ghi production hoặc giả định database trống. |
| POST tạo reservation | SKU đủ hàng, chưa có reservation trùng | Phụ thuộc kết quả của interaction POST chạy trước. |
| POST thiếu hàng | SKU có tồn dưới số lượng yêu cầu | Dùng test khác để vô tình tiêu thụ tồn kho. |
| DELETE thành công | Reservation được tạo và có quyền hủy | Chạy DELETE hai lần trên cùng state mà không reset. |
| Trả lỗi từ dependency | Thiết lập phụ thuộc test có lỗi xác định | Gây lỗi hệ thống thật hoặc dựa vào outage ngẫu nhiên. |

### Cô lập và idempotency của state setup

Một state handler tốt nên:

- **Tái lập được:** gọi nhiều lần vẫn tạo ra tiền điều kiện dự kiến.
- **Độc lập:** không dựa vào thứ tự các interaction.
- **Có phạm vi:** chỉ sửa dữ liệu của test environment.
- **Có cleanup/reset:** không để trạng thái rò sang invocation khác.
- **Phù hợp request:** nếu pact có provider state parameters, handler cần đọc và dùng đúng những tham số đã được truyền.

Một phương thức setup chạy trong Spring test context có thể thao tác với repository hoặc transaction. Tuy nhiên, đừng giả định rollback transaction của test JUnit sẽ tự rollback request HTTP thật: **HTTP server thường xử lý request ở luồng/transaction khác**. Cần chiến lược fixture/cleanup nhất quán với môi trường chạy thực.

### Dynamic data và matcher

Nếu provider sinh reservationId bất kỳ, hãy để pact mô tả **kiểu/định dạng** mà consumer cần, thay vì buộc mọi verification trả đúng một ID mẫu. Nếu consumer cần quan hệ giữa reservationId trong body và Location, hai matcher regex độc lập chưa đủ chứng minh chúng bằng nhau; có thể cần phép kiểm tra bổ sung.

## 10. So khớp HTTP status, headers và JSON body

Verifier đọc các thuộc tính từ pact và đánh giá response của provider. Các thành phần thường được bảo vệ:

| Thành phần | Ví dụ mong đợi | Ví dụ mismatch | Ý nghĩa |
| --- | --- | --- | --- |
| Method/path request | GET /api/stocks/SKU-123 | Target trỏ sai base path | Thường dẫn tới 404/405 từ server. |
| Response status | 200 | Provider trả 404 | State, routing hoặc hành vi không đáp ứng pact. |
| Content-Type | application/json | Provider trả text/html | Consumer có thể không parse được. |
| sku | SKU-123 | SKU-999 | Sai resource hoặc sai điều kiện dữ liệu. |
| available | Integer | Chuỗi "9" | JSON type không đúng matcher. |
| backorder | Boolean | Chuỗi "false" | Đổi kiểu dữ liệu có thể phá client. |
| updatedAt (nếu có) | String khớp format | Một chuỗi không parse được | Vi phạm quy tắc định dạng consumer yêu cầu. |

Đừng đánh giá chỉ dựa trên việc provider trả **một mã thuộc nhóm 2xx**. 200, 201, 202 và 204 có những ngữ nghĩa khác nhau. Nếu consumer cần 201 Created kèm Location, response 202 Accepted có thể làm consumer hiểu sai rằng tài nguyên đã được tạo.

### Giá trị mẫu không phải lúc nào cũng là equality

Trong pact JSON, body ví dụ:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false
}
~~~

có thể đi kèm matcher yêu cầu **available là integer** và **backorder là boolean**. Khi provider trả:

~~~json
{
  "sku": "SKU-123",
  "available": 9,
  "backorder": true
}
~~~

verification có thể vẫn **PASS** theo các matcher này. Nhưng nếu provider trả:

~~~json
{
  "sku": "SKU-123",
  "available": "9",
  "backorder": "true"
}
~~~

verification phải báo mismatch khi hợp đồng yêu cầu integer và boolean. Đó là cách Pact cho phép dữ liệu nghiệp vụ thay đổi hợp lệ mà vẫn phát hiện thay đổi kiểu phá vỡ tích hợp.

### Header matching

HTTP header có thể mang tham số như charset hoặc có biến thể về chữ hoa/thường của tên header. Mức độ chặt của điều kiện so khớp phụ thuộc cách pact định nghĩa header và matching rules. Nếu consumer chỉ cần JSON, nên thỏa thuận **media type được hỗ trợ**, không khóa cứng mọi header ngẫu nhiên của server.

Ví dụ, một consumer dựa vào **Location** khi POST trả 201 sẽ cần contract cho header đó. Ngược lại, nếu consumer không dùng header Date/Server, thêm chúng vào pact có thể khiến verification thất bại không cần thiết.

## 11. Xác minh response lỗi và không có dữ liệu

Provider verification không chỉ dành cho 200 OK. Consumer có thể có các interaction khác nhau:

| Tình huống | Request | Provider state | Response mong đợi |
| --- | --- | --- | --- |
| SKU có dữ liệu | GET /api/stocks/SKU-123 | SKU tồn tại | 200 + JSON StockResponse. |
| SKU không tồn tại | GET /api/stocks/SKU-MISSING | Không có SKU này | 404 + error body theo API. |
| Danh sách kho rỗng | GET /api/stocks?warehouse=HCM-EMPTY | Kho không có SKU | 200 + JSON array rỗng hoặc envelope items rỗng. |
| Tạo reservation | POST /api/reservations | SKU đủ tồn và request hợp lệ | 201 + ID/Location theo contract. |
| Thiếu tồn | POST /api/reservations | Không đủ hàng | 409 hoặc status nghiệp vụ đã thỏa thuận. |
| Hủy thành công | DELETE /api/reservations/RSV-701 | Reservation tồn tại | 204, không có response body. |

**404** chỉ hợp lệ nếu đúng interaction được consumer mô tả. Nếu pact yêu cầu 404 kèm code STOCK_NOT_FOUND nhưng Spring Boot trả trang HTML 404 do không có route, provider verification cần phát hiện response không đáp ứng **body/header** của hợp đồng, thay vì coi cùng số 404 là pass.

**200 với []** khác **204 không có body**. Một API danh sách đang cam kết 200 với JSON array sẽ phá vỡ consumer khi đổi sang 204 chỉ vì kết quả rỗng. Với 204, đừng khai báo JSON body giả như {} hoặc null.

### Provider có cần verify mọi lỗi mạng không?

Timeout, DNS failure và connection reset không phải là HTTP response 503. Các lỗi này có thể được kiểm tra bằng resilience/integration test với công cụ như WireMock; pact HTTP response contract thông thường tập trung vào **request/response HTTP được mô tả**. Không suy rằng một provider verification cho 503 đã chứng minh cơ chế retry, backoff và timeout của consumer.

## 12. Mảng, trường nullable và biến thể cấu trúc trong verification

Các trường hợp sau mang nghĩa khác nhau:

~~~json
{"items":[]}
~~~

~~~json
{"items":null}
~~~

~~~json
{}
~~~

Nếu pact yêu cầu **items là array rỗng**, provider trả null hoặc bỏ field có thể là mismatch. Một matcher cho array có phần tử với min = 1 lại không phù hợp để xác minh case rỗng. Hãy dựng provider states **có item** và **không có item** độc lập.

**Độ dài và thứ tự mảng** cũng phải theo nhu cầu consumer:

- Nếu API không cam kết thứ tự, so khớp cứng từng SKU theo index có thể quá chặt.
- Nếu API cam kết sorting, matcher kiểu cho mọi item không tự bảo đảm kết quả đã được sort. Cần quy tắc phù hợp hoặc test provider bổ sung với dữ liệu phân biệt được thứ tự.
- Nếu item có nhiều loại với discriminator, ví dụ PHYSICAL và VIRTUAL, matcher quá rộng chỉ kiểm tra sku là string có thể bỏ qua yêu cầu field riêng của từng loại.
- Matcher type không tự chứng minh uniqueness, tổng giá trị hoặc quan hệ giữa các field.

Provider verification chỉ bảo vệ điều kiện **thực sự có trong pact**. Những bất biến nghiệp vụ phức tạp có thể cần kiểm thử tích hợp/provider bổ sung, ngay cả khi Pact verification xanh.

## 13. Từ pact local sang Pact Broker trong cùng luồng verification

Để lấy pact từ Broker, lớp provider verification có thể thay **@PactFolder** bằng loader từ Broker. Ví dụ khái niệm:

~~~java
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

@Provider("inventory-service")
@PactBroker(url = "https://pact-broker.example.test")
class InventoryProviderBrokerPactTest {
    // Cấu hình Spring Boot test target, provider states và
    // @TestTemplate giống như lớp verification ở trên.
}
~~~

Đoạn trên chỉ **minh họa cơ chế tải pact từ Broker**. Khi áp dụng thật, cần chọn đúng khả năng của phiên bản Pact JVM dùng trong project để cấu hình:

1. **URL Broker** và TLS phù hợp.
2. **Credentials/token** qua secret của CI hoặc cơ chế cung cấp credentials được Pact hỗ trợ; không ghi token vào code.
3. **Consumer version selectors** hoặc branch/tag/environment policy để chọn pact cần verify.
4. **Provider version** nhận diện build/commit hiện tại.
5. **Cờ publish results** và metadata branch khi cần ghi ma trận tương thích.

Chỉ đổi loader không có nghĩa kết quả tự được publish. Việc ghi kết quả lên Broker phải được **cấu hình rõ ràng** và xảy ra sau khi chạy provider verification.

### Tránh chỉ lấy một pact “latest”

Ví dụ:

- checkout-service **v1.8** đang chạy ở production, dùng GET /api/stocks và status 200.
- checkout-service **v1.9** sắp deploy, thêm interaction POST /api/reservations.
- Một consumer khác **warehouse-dashboard** vẫn dùng một field cũ.

Provider version mới phải cân nhắc **các consumer version có thể cùng tồn tại**. Nếu verifier chỉ kiểm tra pact mới nhất của checkout, vẫn có nguy cơ phá vỡ dashboard hoặc phiên bản checkout đang chạy. Dùng selector phù hợp với môi trường và chính sách triển khai để lấy đầy đủ hợp đồng liên quan.

## 14. Kết quả verification và cách đọc mismatch

Một báo cáo provider verification thường cho biết interaction nào pass/fail và mismatch ở đâu. Ví dụ một phiên xác minh:

~~~text
Provider: inventory-service
Consumer: checkout-service

Interaction: GET tồn kho khi SKU-123 tồn tại
State: SKU-123 tồn tại trong kho kiểm thử
Request: GET /api/stocks/SKU-123

Expected: HTTP 200
Actual:   HTTP 200

Body mismatch:
  Path: $.available
  Expected matcher: integer
  Actual: "9" (string)

Result: FAILED
~~~

Đây là **mẫu báo cáo giải thích**, không phải format output bắt buộc của Pact JVM. Kết quả cho thấy status đúng nhưng body **khác kiểu**. Sửa bằng cách xác minh xem provider đã vô tình serialize available thành string, hoặc contract đang phản ánh sai giao kèo đã thống nhất. Không nới matcher thành “string hoặc number đều được” chỉ để làm test xanh nếu checkout chỉ xử lý integer.

Một mismatch khác:

~~~text
Expected: status 200
Actual:   status 404
Provider state: SKU-123 tồn tại trong kho kiểm thử
~~~

Cần phân tích ba khả năng:

- **Fixture sai:** handler không tạo được SKU hoặc chạy trên database khác.
- **Routing/config sai:** verifier gọi nhầm base path, port, profile hoặc server chưa sẵn sàng.
- **Breaking change thật:** endpoint bị đổi, provider không còn xử lý request mà consumer cần.

Chỉ sau khi xác nhận điều kiện test đúng mới kết luận API provider không tương thích.

## 15. Ma trận chẩn đoán sự cố trong provider verification

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy pact nào để verify | Sai @Provider, nguồn pact, selector hoặc quyền Broker | Kiểm tra tên pacticipant và phạm vi pact được lấy; không coi “0 pact” là đã verify đầy đủ. |
| Thiếu handler cho provider state | Tên state không trùng hoặc cấu hình test không nhận handler | Đối chiếu tên state trong pact và @State; dựng fixture rõ ràng. |
| Connection refused | HTTP target sai port hoặc Spring Boot chưa khởi động | Xác minh RANDOM_PORT/@LocalServerPort và HttpTestTarget. |
| 404 thay vì 200 | Fixture sai, path sai, controller route đổi | Phân biệt lỗi setup với API breaking change. |
| 200 nhưng Content-Type sai | Provider trả HTML/text hoặc cấu hình content negotiation sai | Kiểm tra Accept, controller mapping, converter. |
| 200 nhưng field thiếu/đổi tên | DTO/serialization hoặc API đã đổi | Kiểm tra JSON path consumer cần và mapping provider. |
| 200 nhưng kiểu integer thành string | DTO thay kiểu hoặc Jackson serialization | Sửa representation theo contract hoặc thương lượng migration. |
| Verify local xanh, CI đỏ | Pact local cũ, provider version khác, fixture/config CI khác | Ghi rõ artifact source, commit và test environment. |
| CI xanh nhưng Broker không có kết quả | Chưa bật publish results hoặc thiếu provider version/credentials | Kiểm tra cấu hình publish và thông báo của verifier. |
| Pact mới được publish nhưng chưa có result | Provider pipeline chưa verify bản pact đó | Trigger/đợi pipeline provider theo quy trình; không mặc định tương thích. |
| Test bị flake | Database dùng chung, state không idempotent, dependency ngoại vi | Dùng dữ liệu test cô lập, reset mỗi interaction, ổn định dependency. |

**Một báo cáo không có interaction nào được thực thi không tương đương “mọi pact đều pass”.** Pipeline cần nhận biết số lượng pact/interaction thực sự đã được verify và phát hiện phạm vi lựa chọn sai.

## 16. Breaking change và tính tương thích theo phiên bản

Giả sử checkout-service đã publish pact yêu cầu:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false
}
~~~

với matching rules yêu cầu **sku cụ thể**, available integer và backorder boolean. Các thay đổi provider có thể được phân loại:

| Thay đổi | Đánh giá đối với pact này | Lý do |
| --- | --- | --- |
| available đổi 7 thành 9 | Thường tương thích | Matcher chỉ yêu cầu integer. |
| available trở thành "9" | Không tương thích | JSON type thay đổi. |
| Bỏ backorder | Không tương thích nếu field bắt buộc | Consumer cần field để phân nhánh. |
| Thêm warehouseName | Thường tương thích | Nếu matcher và consumer cho phép field bổ sung. |
| 200 thành 204 | Không tương thích | Consumer đang chờ JSON object. |
| 200 thành 202 | Không tương thích theo interaction | 202 mang ngữ nghĩa đã tiếp nhận, chưa hoàn tất. |
| Đổi /api/stocks/{sku} thành /v2/stocks/{sku} | Không tương thích với client cũ nếu không giữ route cũ | Verifier gửi path theo pact. |
| Thêm field nullable mà consumer cũ không dùng | Có thể tương thích | Phụ thuộc cấu hình client và matcher. |

Một breaking change không nhất thiết làm **mọi consumer** thất bại. Chẳng hạn dashboard sử dụng available nhưng một consumer khác chỉ cần sku. Pact từ mỗi consumer phản ánh tập phụ thuộc khác nhau; việc verify đầy đủ các pact liên quan cho thấy những version consumer nào bị ảnh hưởng.

### Khi provider cần thay đổi API

Quy trình an toàn thường là:

1. Xem những pact và consumer versions đang được sử dụng.
2. Nếu có thể, **giữ hành vi cũ đồng thời bổ sung hành vi mới** (ví dụ thêm endpoint/field thay vì xóa ngay).
3. Để consumer chuyển sang hợp đồng mới và publish pact version mới.
4. Provider verify các pact còn liên quan đến những version đang chạy hoặc sắp triển khai.
5. Chỉ loại bỏ hành vi cũ khi các consumer phụ thuộc đã được nâng cấp và dữ liệu tương thích cho môi trường đích cho phép.

Pact giúp đưa bằng chứng vào quá trình phối hợp; nó không tự quyết định chiến lược backward compatibility thay cho nhóm.

## 17. Publish verification và can-i-deploy

Trong luồng CI/CD, cần phân biệt ba hành động:

**1. Publish pact (consumer):** checkout CI gửi hợp đồng đã sinh, gắn với **consumer version** và branch/metadata liên quan.

**2. Publish verification result (provider):** inventory CI chạy verifier trên **provider version cụ thể**, sau đó gửi kết quả pass/fail hoặc trạng thái hỗ trợ theo quy trình Broker.

**3. can-i-deploy (trước triển khai):** hỏi Pact Broker về mức tương thích của **version dự định triển khai với những version liên quan trong môi trường đích**.

Ví dụ:

~~~text
checkout-service   version checkout-commit-A
inventory-service  version inventory-commit-B

Pact: A -> inventory-service
Verification: B verifies pact A = PASS
~~~

Điều này tạo bằng chứng rằng **B đã đáp ứng pact do A định nghĩa** tại thời điểm test. Nó không tự áp dụng cho inventory-commit-C nếu C chưa được kiểm tra. Nếu checkout-commit-D đã thay đổi pact, verification từ A cũng không tự chứng minh tương thích với D.

Pact Broker hỗ trợ các thông tin phiên bản, branch và môi trường để hỗ trợ đánh giá triển khai. Một số workflow còn dùng **pending/WIP pacts** để chuyển trách nhiệm rollout của hợp đồng mới mà không chặn mọi build provider đang hoạt động; tuy nhiên cơ chế này cần cấu hình đúng và **pending không có nghĩa là provider đã tương thích**. Khi thiết kế deployment gate, đừng biến một verification thất bại thành bằng chứng pass chỉ vì build được cho phép tiếp tục ở một chính sách pending.

### Đừng bỏ qua bước ghi nhận deployment

Khi Broker sử dụng dữ liệu môi trường để trả lời can-i-deploy, pipeline cần duy trì thông tin **version nào đã triển khai hoặc release** theo cơ chế Broker và chính sách nhóm. Nếu dữ liệu deployment bị cũ, câu trả lời tương thích có thể không phản ánh thực tế môi trường.

## 18. Quan hệ với Spring Cloud Contract và WireMock

Cùng mục tiêu bảo vệ tích hợp, **Pact** và **Spring Cloud Contract (SCC)** tổ chức nguồn hợp đồng và test khác nhau.

| Tiêu chí | Pact provider verification | Spring Cloud Contract |
| --- | --- | --- |
| Nguồn contract | Pact file do consumer test tạo, có thể publish lên Broker. | Contract DSL thường do provider hoặc kho dùng chung quản lý. |
| Kiểm thử consumer | Pact mock server, sinh pact artifact. | Consumer thường dùng stub sinh ra từ contract. |
| Kiểm thử provider | Verifier đọc pact và gọi provider thật. | SCC sinh provider tests từ DSL. |
| Provider state | Handler theo state được mô tả trong pact. | Fixture/test setup theo môi trường provider và contract. |
| Phân phối artifact | Pact Broker lưu pact và kết quả verification. | Thường dùng repository/artifact quản lý contract và stub có version. |
| Stub/mô phỏng | Pact mock server trong consumer test. | Stub thường dùng WireMock/Stub Runner. |

Trong provider verification với Pact, **WireMock có thể mô phỏng một dịch vụ mà inventory-service gọi ra ngoài**, ví dụ pricing-service. Tuy nhiên, không dùng WireMock để thay inventory-service khi đang cần xác minh **implementation inventory-service**.

Ví dụ luồng phụ thuộc:

~~~text
Pact verifier
     |
     v
inventory-service THẬT
     |
     v
WireMock mô phỏng pricing-service
~~~

Điều đó làm verification ổn định hơn khi pricing-service không thuộc phạm vi hợp đồng đang xét. Nhưng cần ghi rõ phụ thuộc nào được mô phỏng, vì test không chứng minh pricing-service thật đang tương thích với inventory-service.

## 19. Thực hành: xác minh ba interaction từ pact

Một checkout-service yêu cầu các interaction:

**A. Đọc tồn kho khi có SKU**

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Mong đợi **200**, JSON có sku bằng SKU-123, available integer và backorder boolean.

**B. Đọc tồn kho khi SKU không tồn tại**

~~~http
GET /api/stocks/SKU-MISSING HTTP/1.1
Accept: application/json
~~~

Mong đợi **404** cùng error code **STOCK_NOT_FOUND** theo schema lỗi đã thống nhất.

**C. Hủy reservation**

~~~http
DELETE /api/reservations/RSV-701 HTTP/1.1
~~~

Mong đợi **204 No Content**, không có body.

### Bước 1: Thiết kế provider states

| Interaction | Handler đề xuất | Fixture |
| --- | --- | --- |
| A | @State("SKU-123 tồn tại trong kho kiểm thử") | Tạo SKU-123 trong DB test. |
| B | @State("SKU-MISSING không tồn tại") | Đảm bảo SKU-MISSING không có trong DB test. |
| C | @State("RSV-701 tồn tại và có thể hủy") | Tạo reservation trước request. |

Với C, provider thật phải thực hiện DELETE và trả 204. Không nên dùng mock controller để “trả 204” mà bỏ qua toàn bộ logic quan trọng của endpoint.

### Bước 2: Chạy verifier trên implementation thật

Tạo một lớp provider JUnit 5 như ví dụ ở mục 8, trỏ **HttpTestTarget** vào Spring Boot test server. Tên state handler phải đúng với pact được giao. Chạy các interaction dưới môi trường test cô lập; kết quả mong đợi:

~~~text
Interaction A: 200 + body theo matcher         PASS
Interaction B: 404 + code STOCK_NOT_FOUND      PASS
Interaction C: 204 không có body               PASS
~~~

Đây là **kết quả mục tiêu giả định**, không phải đầu ra đã thực thi trong bài học.

### Bước 3: Thử các thay đổi phá vỡ hợp đồng

1. Provider trả **available: "9"** thay vì integer. Matcher nào sẽ phát hiện?
2. Handler của B vô tình không xóa SKU-MISSING. Provider trả 200. Đây là lỗi gì trước khi kết luận API đổi?
3. Provider trả 404 dưới dạng **HTML** thay vì JSON code STOCK_NOT_FOUND. Chỉ kiểm tra status có đủ không?
4. Provider trả 204 nhưng thêm JSON **{}**. Điều đó có hợp với semantics của 204 không?
5. Provider thay path từ /api/stocks/SKU-123 thành /v2/stocks/SKU-123 mà không giữ đường cũ. Điều gì xảy ra với pact của checkout version cũ?
6. Verifier chỉ dùng pact file từ commit cũ trong khi checkout mới đã thêm interaction POST reservation. Một báo cáo PASS lúc này chứng minh được điều gì?

**Định hướng trả lời:** (1) integer matcher. (2) Kiểm tra lỗi fixture/provider state, vì chưa chắc là breaking change. (3) Không, cần cả header/body/schema lỗi đã thỏa thuận. (4) Không; 204 không có response content. (5) Pact cũ có thể fail vì client vẫn gọi path cũ. (6) Chỉ chứng minh những interaction trong pact cũ đã verify, không chứng minh interaction mới.

### Bước 4: Đọc kết quả theo phiên bản

Giả sử checkout-commit-A có pact chứa A/B/C. inventory-commit-B verify PASS. Sau đó inventory-commit-C đổi available thành string. Hãy mô tả vì sao kết quả verification của B **không thể thay** cho một verification mới của C. Trong pipeline, chỉ publish kết quả gắn với provider version thật sự được test và kiểm tra can-i-deploy với môi trường đích theo các version đang sử dụng.

## 20. Checklist review provider verification

- [ ] Provider name trong @Provider trùng tên provider trong pact.
- [ ] Pact nguồn đúng: file local hiện hành hoặc selector Broker phù hợp.
- [ ] Pact không phải artifact cũ bị chép lại từ một build khác.
- [ ] Spring Boot provider chạy thật trên HTTP target đúng host/port/base path.
- [ ] Không dùng mock server thay toàn bộ provider đang cần verify.
- [ ] Mỗi provider state có handler hoặc cách setup tương ứng.
- [ ] Fixture độc lập, tái lập được, không dùng database production.
- [ ] Đã xét tương tác khi có dữ liệu, không có dữ liệu và lỗi mà consumer dùng.
- [ ] Status và header được đánh giá theo pact, không chỉ “bất kỳ 2xx”.
- [ ] JSON field/type/format/array được so khớp theo matching rules.
- [ ] Hiểu rõ chỗ nào là example value, chỗ nào là equality/type/regex.
- [ ] Không coi matcher type là kiểm chứng mọi bất biến nghiệp vụ.
- [ ] Mismatch do fixture/target được phân biệt với breaking change thật.
- [ ] Không chấp nhận “không có pact nào được verify” như một kết quả tương thích đầy đủ.
- [ ] Publish verification result được cấu hình rõ và gắn provider version/branch.
- [ ] CI xem xét các consumer versions có thể triển khai/đang triển khai.
- [ ] can-i-deploy dựa vào dữ liệu phiên bản và môi trường được duy trì đúng.
- [ ] Spring Cloud Contract/WireMock, nếu dùng, không bị nhầm với Pact provider verification.

## 21. Tổng kết

**Luồng xác minh provider từ pact file** có thể tóm tắt thành:

~~~text
Consumer Pact test
    -> pact file
    -> file local hoặc Pact Broker
    -> Pact JVM provider verifier
    -> dựng provider state
    -> gửi HTTP request đến provider thật
    -> so khớp status/headers/body theo matching rules
    -> publish kết quả theo provider version
    -> dùng bằng chứng cho CI/CD và can-i-deploy
~~~

Ba nguyên tắc quan trọng nhất:

1. **Chỉ provider verification mới kiểm tra implementation provider thật theo pact**; consumer mock test xanh không thay thế bước này.
2. **Provider state và fixture quyết định tính tin cậy của verification**. Một status mismatch do dữ liệu test sai không nên được “sửa” bằng cách nới contract, nhưng cũng không được bỏ qua lỗi thực sự khi môi trường đã được chuẩn bị đúng.
3. **Tính tương thích là quan hệ giữa các phiên bản cụ thể**. Một provider version verify thành công một pact version không tự chứng minh mọi kết hợp consumer–provider khác đều an toàn.

Khi duy trì đúng các bước này trong Java/Spring với Pact JVM, Pact Broker và quy trình CI/CD, đội kỹ thuật có thể phát hiện sớm thay đổi phá vỡ tích hợp, giảm phụ thuộc vào môi trường dùng chung và triển khai những phiên bản có bằng chứng tương thích rõ ràng.
