# Luồng kiểm thử consumer và quá trình tạo pact file

## 1. Mục tiêu và bối cảnh

Trong hệ thống Java/Spring, **checkout-service** cần hỏi **inventory-service** một sản phẩm còn hàng hay không trước khi tạo đơn. Nếu mỗi bài kiểm thử checkout đều phải gọi sang môi trường inventory thật, test dễ bị ảnh hưởng bởi mạng, dữ liệu dùng chung, phiên bản triển khai và trạng thái hệ thống. Nhưng nếu checkout chỉ gọi một mock viết tùy ý, mock đó cũng có thể khác với API mà inventory-service thực sự cung cấp.

**Pact consumer testing** giúp consumer mô tả chính xác những tương tác HTTP mà mình sử dụng, chạy HTTP client thật qua **Pact mock server** rồi tạo **pact file**. Provider sẽ dùng chính pact file đó để xác minh API thật có đáp ứng những nhu cầu đã cam kết hay không. Pact file là **artifact của hợp đồng**, không phải bản ghi tất cả traffic, và sự tồn tại của file chưa chứng minh provider đã được kiểm tra.

Bài thuộc chương **Pact consumer**, trong module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module hướng đến kiểm thử hợp đồng bằng Pact JVM, Pact Broker và Spring Cloud Contract trên Java/Spring, bao gồm provider verification, quản lý phiên bản, stub, cô lập dữ liệu và CI/CD. Bài này tập trung vào **quá trình consumer tạo hợp đồng** và cách artifact được chuyển sang giai đoạn provider verification.

Sau bài học, bạn có thể:

- Diễn giải từng bước từ khai báo interaction, chạy mock server, assert hành vi consumer đến ghi pact file.
- Phân biệt Pact consumer test, Pact mock server, pact artifact, Pact Broker và provider verification.
- Viết consumer test Pact JVM/JUnit 5 sử dụng HTTP client Java/Spring thật.
- Phân biệt giá trị ví dụ với matching rules trong file được sinh.
- Điều tra trường hợp test thất bại, file không sinh, hoặc artifact cũ bị publish nhầm.
- Hiểu vai trò của version/branch trong CI/CD khi đưa pact tới provider.

## 2. Bắt đầu từ hành vi consumer thật sự sử dụng

Checkout-service gọi:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Khi SKU tồn tại, inventory-service dự kiến trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

Checkout cần biết response tương ứng SKU đã yêu cầu, cần available dưới dạng số nguyên để quyết định có đủ hàng, backorder là boolean và updatedAt có thể parse được. Những điều này là **phụ thuộc thực tế** của consumer.

| Thành phần | Cam kết cho tình huống này | Ý nghĩa |
| --- | --- | --- |
| Request method/path | GET /api/stocks/SKU-123 | Client gọi đúng endpoint. |
| Request Accept | application/json | Client yêu cầu JSON nếu API quy định như vậy. |
| Provider state | “SKU-123 có dữ liệu tồn kho” | Xác định điều kiện provider phải chuẩn bị khi verify. |
| Response status | 200 | Client bước vào nhánh đọc tồn kho thành công. |
| Content-Type | application/json | Client giải mã body là JSON. |
| sku | Bằng SKU-123 | Đúng sản phẩm đã hỏi trong interaction này. |
| available | Kiểu số nguyên | Số tồn thay đổi theo thời gian. |
| backorder | Kiểu boolean | Consumer chọn nhánh theo true/false. |
| updatedAt | String khớp định dạng timestamp thống nhất | Consumer phải parse được thời điểm. |

Nếu provider đổi available thành chuỗi "7", consumer có thể lỗi deserialize. Nếu provider đổi giá trị số nguyên 7 thành 9, consumer thường vẫn hoạt động; không nên khóa cứng mọi lượng tồn vào 7. Nếu provider thêm một field mà checkout không sử dụng và Jackson client bỏ qua được, field mới có thể không cần nằm trong hợp đồng checkout.

**Hợp đồng do consumer dẫn dắt** không có nghĩa consumer tự đặt mọi yêu cầu theo ý muốn. Đó là cách thể hiện những nhu cầu tích hợp hai phía đã thống nhất, rồi xác minh sự tương thích bằng kiểm thử tự động.

## 3. Toàn bộ luồng consumer Pact test

~~~mermaid
flowchart TD
    A["Chọn hành vi consumer cần được bảo vệ"] --> B["Định nghĩa interaction trong phương thức @Pact"]
    B --> C["Pact JUnit 5 dựng mock server"]
    C --> D["Trỏ HTTP client thật đến mock server"]
    D --> E["Gửi request và assert response mà client đã xử lý"]
    E --> F{"Interaction được gọi đúng và test thành công?"}
    F -->|Không| G["Sửa request, matcher, DTO hoặc test"]
    F -->|Có| H["Pact JVM ghi/ghép file hợp đồng"]
    H --> I["CI lưu và publish artifact theo consumer version"]
    I --> J["Provider verification dùng pact trên provider thật"]
    J --> K["Ghi kết quả lên Broker và xét can-i-deploy"]
~~~

Trong luồng này có hai loại kiểm chứng:

1. **Consumer test** chứng minh checkout-service có thể gửi request và hiểu response mô phỏng cho tương tác đã định nghĩa.
2. **Provider verification** chứng minh inventory-service thật trả response khớp các điều kiện trong pact ở provider state tương ứng.

Pact file nối hai giai đoạn. Consumer test xanh không tự chứng minh provider thật tương thích. Việc publish pact, lấy pact ở provider, ghi kết quả verification và kiểm tra can-i-deploy đều là những bước **riêng** của quy trình CI/CD.

## 4. Năm thành phần cần hiểu trước khi viết test

### 4.1. Consumer, provider và tên pacticipant

Pact dùng tên định danh hai dịch vụ, ví dụ **checkout-service** và **inventory-service**. Tên trong consumer test, provider verifier và Pact Broker phải nhất quán. Một thay đổi tùy tiện của tên có thể khiến Broker coi đó là cặp dịch vụ khác.

### 4.2. Interaction

Một interaction HTTP thông thường mô tả **một request cùng response mong đợi** và bao gồm:

- Description ngắn, có nghĩa, ví dụ “GET trả tồn kho khi SKU-123 tồn tại”.
- Provider state xác định tiền điều kiện.
- Request: HTTP method, path, query, header và body liên quan.
- Response: status, header, body và matching rules.

Một test GET thành công không tự tạo hợp đồng cho nhánh GET 404 hoặc POST tạo reservation. Cần định nghĩa riêng các tình huống mà consumer sử dụng.

### 4.3. Provider state

Trong Pact DSL, **given("SKU-123 có dữ liệu tồn kho")** đặt tên cho tiền điều kiện. Ở consumer test, mock server trả response mẫu mà không cần truy vấn DB inventory-service. Khi provider verification chạy, phía provider cần handler hoặc fixture cho state đó, ví dụ tạo SKU-123 trong database test.

**Provider state không tự khởi tạo dữ liệu thật khi consumer test chạy.** Nó là hợp đồng về điều kiện trước request để quá trình xác minh provider tái lập được.

### 4.4. Matching rules và dữ liệu ví dụ

Pact dùng **example value** để mock server phát ra response cụ thể. Matching rules xác định điều kiện provider phải đáp ứng:

| Pact DSL | Nghĩa của matcher | Vai trò của ví dụ |
| --- | --- | --- |
| stringValue("sku", "SKU-123") | Giá trị phải đúng SKU-123 trong interaction. | Chính là giá trị cố định cần so khớp. |
| integerType("available", 7) | Provider trả số nguyên. | 7 giúp mock server dựng response. |
| booleanType("backorder", false) | Provider trả boolean. | false giúp test một nhánh client. |
| stringMatcher("updatedAt", regex, example) | String phải khớp pattern. | Timestamp mẫu để client parse. |

Đừng đồng nhất **body mẫu** với **giá trị provider bị bắt buộc trả mọi lúc**. Ví dụ 7 có thể được kiểm tra bằng equality trong assertion của consumer test vì mock đang trả 7, nhưng provider verification với integer matcher vẫn có thể chấp nhận 9.

### 4.5. Pact mock server

Trong Pact consumer test, mock server do Pact quản lý, nhận HTTP request của client và trả response ví dụ. Pact extension còn kiểm tra các interaction được mong đợi có được thực hiện đúng không. Nếu client gọi sai method/path/header hoặc không gửi request, test có thể thất bại.

Pact mock server **khác** WireMock stub server. Cả hai mô phỏng HTTP nhưng Pact consumer testing sinh ra pact artifact chứa tương tác và matcher, phục vụ quá trình provider verification tiếp theo.

## 5. Chuẩn bị môi trường Java/Spring

Ví dụ dùng Java 17+, JUnit 5, Pact JVM consumer JUnit 5 và Spring Framework 6.1+ với **RestClient**. Chọn các phiên bản thư viện tương thích với project; chi tiết annotation và file output có thể khác giữa các phiên bản Pact JVM.

Một khai báo dependency Gradle Kotlin DSL có thể có dạng:

~~~kotlin
dependencies {
    // Dùng phiên bản Pact JVM tương thích với bộ dependency của dự án.
    testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")
}
~~~

Đây là ví dụ cấu hình để người học hiểu nguồn thư viện, không phải hướng dẫn chạy build trong bài này. Ngoài Pact, project cần JUnit Jupiter và các thư viện Spring/Jackson phù hợp với HTTP client ứng dụng.

**Điều kiện quan trọng của một consumer test:** base URL của client phải có thể thay được trong test. Nếu HTTP client tự đóng cứng URL production, rất dễ gọi nhầm dịch vụ thật hoặc không thể cho test đi qua Pact mock server.

## 6. Viết HTTP client thật mà checkout-service sử dụng

DTO nhận kết quả:

~~~java
import java.time.OffsetDateTime;

public record StockResponse(
    String sku,
    int available,
    boolean backorder,
    OffsetDateTime updatedAt
) {}
~~~

HTTP client dùng Spring RestClient:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryClient {
    private final RestClient http;

    public InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public StockResponse getStock(String sku) {
        return http.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(StockResponse.class);
    }
}
~~~

Trong sản phẩm thật, baseUrl thường do Spring configuration, service discovery hoặc gateway cung cấp. Trong consumer Pact test, truyền URL của mock server vào constructor. Nhờ vậy, test vẫn dùng **cùng cách đóng gói request và xử lý response** với ứng dụng, thay vì viết một request bằng thư viện test khác không đi qua InventoryClient.

Để deserialize OffsetDateTime, Jackson trong ứng dụng cần hỗ trợ Java Time (thường qua module JavaTimeModule được Spring Boot cấu hình phù hợp). Nếu test fail ở parse timestamp, đó có thể là lỗi mapping client dù mock server đã trả response đúng Pact.

## 7. Tạo interaction và JUnit 5 consumer test

Ví dụ hoàn chỉnh ở mức lớp test, minh họa Pact JVM DSL:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryConsumerPactTest {

    @Pact(consumer = "checkout-service", provider = "inventory-service")
    RequestResponsePact stockAvailablePact(PactDslWithProvider builder) {
        return builder
            .given("SKU-123 có dữ liệu tồn kho")
            .uponReceiving("GET trả tồn kho khi SKU-123 tồn tại")
            .path("/api/stocks/SKU-123")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-123")
                .integerType("available", 7)
                .booleanType("backorder", false)
                .stringMatcher(
                    "updatedAt",
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                    "2026-12-10T09:00:00Z"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void checkoutDocDuocTonKho(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockResponse stock = client.getStock("SKU-123");

        assertNotNull(stock);
        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
        assertFalse(stock.backorder());
        assertNotNull(stock.updatedAt());
    }
}
~~~

**Các import và annotation được minh họa theo cách dùng Pact JVM JUnit 5 phổ biến; phiên bản project có thể yêu cầu điều chỉnh import hoặc API tương ứng.** Ví dụ giả định hai lớp InventoryClient và StockResponse đã được khai báo như phần trước.

### Đọc theo thứ tự thực thi

1. **@ExtendWith(PactConsumerTestExt.class):** đăng ký extension để Pact chuẩn bị mock server và kiểm tra interaction trong vòng đời test.
2. **@Pact:** phương thức tạo một interaction, khai báo tên consumer, provider cùng request/response mà checkout-service dự kiến dùng.
3. **given(...):** mô tả trạng thái provider cần thiết khi xác minh về sau.
4. **uponReceiving(...):** mô tả tình huống; method/path/headers trước willRespondWith() là request, các thuộc tính sau đó là response.
5. **@PactTestFor(pactMethod = ...):** chỉ ra phương thức @Pact mà bài test JUnit đang dùng.
6. **MockServer:** extension cung cấp địa chỉ server giả lập, có thể dùng cổng test được quản lý bởi Pact.
7. **InventoryClient thật:** test truyền mockServer.getUrl() vào client, gọi getStock và thực hiện HTTP.
8. **Assertions:** chứng minh consumer nhận và giải mã được response cụ thể của interaction.
9. **Pact kiểm tra tương tác:** request phải được thực hiện theo điều kiện đã khai báo; kết quả test được xác định theo cả lời gọi và assertion.

Nếu client gửi sai path hoặc method, Pact mock server không xác nhận được interaction như mong đợi. Nếu client gọi đúng nhưng DTO parse sai, assertion hoặc HTTP client có thể làm test thất bại. Cả hai loại lỗi đều có ý nghĩa đối với chất lượng consumer.

### Vì sao available bằng 7 trong assertion?

Ở bước consumer test, mock server phát ra **giá trị ví dụ** available = 7, nên assertion bằng 7 xác minh cách client deserialize phản hồi mẫu. Nhưng interaction khai báo **integerType("available", 7)**. Khi provider verification chạy với available = 9, nó vẫn có thể khớp matcher kiểu integer. Đặt matcher quá chặt là một lỗi thiết kế khác với việc dùng dữ liệu mẫu ổn định trong test.

### Regex thời gian có giới hạn

Regex timestamp trên chỉ minh họa hình dạng **UTC đến giây**; nó không xác minh ngày lịch thực sự tồn tại. Nếu API hỗ trợ timezone offset +07:00 hoặc phần giây, cần matcher phù hợp với format đã thống nhất. Nếu consumer phụ thuộc vào parse thời gian theo chuẩn nghiêm ngặt hơn, cân nhắc kiểm tra bằng parser ở test consumer và quy tắc định dạng ở pact.

## 8. Điều gì xảy ra trước và sau khi file pact được tạo?

| Giai đoạn | Việc Pact/JUnit thực hiện | Kết quả có thể quan sát |
| --- | --- | --- |
| Viết mã nguồn test | Định nghĩa interaction với @Pact | Chưa chứng minh request được gửi; chưa cần có file mới. |
| Khởi chạy JUnit | Extension tạo mock server và nạp interaction đã chọn | Test có URL mock server để cấu hình client. |
| Gọi InventoryClient | Request đi tới mock server, response mẫu được trả | Client chạy logic HTTP và deserialize. |
| Kết thúc test | Pact kiểm tra tương tác được thực hiện; JUnit kiểm tra assertion | Test xanh hoặc đỏ với nguyên nhân cụ thể. |
| Xuất artifact | Pact JVM ghi/ghép pact file theo cấu hình output | JSON hợp đồng của cặp consumer–provider. |
| CI publish | Công việc publish lấy artifact từ lần test hợp lệ | Pact xuất hiện trên Broker cùng version consumer. |

Trong nhiều project Java, file có thể nằm ở **target/pacts**, **build/pacts** hoặc đường dẫn được chỉ định bằng cấu hình như **pact.rootDir**, tùy công cụ build và phiên bản Pact JVM. Cần xem **cấu hình của project đang chạy** để tìm đúng artifact; không khẳng định chỉ có một đường dẫn mặc định cho mọi project.

Tên file thường gắn với cặp pacticipant, chẳng hạn:

~~~text
checkout-service-inventory-service.json
~~~

Đó là **ví dụ tên file**, thường được tooling quản lý từ tên consumer/provider; không nhất thiết là file phải tạo trước bằng tay. Nhiều interaction của cùng một cặp thường được ghi/ghép vào pact artifact tương ứng. Cách merge/overwrite và các lưu ý chạy song song có thể phụ thuộc phiên bản Pact JVM và cấu hình test.

**Không dùng sự tồn tại của JSON làm tiêu chí duy nhất để đánh giá test hiện tại.** File có thể còn từ build cũ hoặc không thuộc commit đang kiểm thử. Chỉ publish artifact khi consumer test chạy thành công và output được xác định rõ là của lần chạy hiện tại.

## 9. Pact file chứa những thông tin gì?

Pact file là JSON có tên consumer, provider, danh sách interactions, request/response, matching rules và metadata định dạng. Ví dụ dưới đây **rút gọn để minh họa khái niệm**, không phải cam kết về cấu trúc chính xác được sinh bởi mọi Pact Specification hoặc phiên bản Pact JVM:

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
      "description": "GET trả tồn kho khi SKU-123 tồn tại",
      "providerStates": [
        {"name": "SKU-123 có dữ liệu tồn kho"}
      ],
      "request": {
        "method": "GET",
        "path": "/api/stocks/SKU-123",
        "headers": {"Accept": "application/json"}
      },
      "response": {
        "status": 200,
        "headers": {"Content-Type": "application/json"},
        "body": {
          "sku": "SKU-123",
          "available": 7,
          "backorder": false,
          "updatedAt": "2026-12-10T09:00:00Z"
        },
        "matchingRules": {
          "body": {
            "$.available": {
              "matchers": [{"match": "integer"}]
            },
            "$.backorder": {
              "matchers": [{"match": "type"}]
            },
            "$.updatedAt": {
              "matchers": [{
                "match": "regex",
                "regex": "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
              }]
            }
          }
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {"version": "3.0.0"}
  }
}
~~~

Ví dụ này không bao gồm mọi phần tử/metadata của file sinh thực tế. Đặc biệt Pact Specification có các phiên bản khác nhau, có thể biểu diễn matcher và provider state theo hình thức khác. Học cách **đọc ý nghĩa** của JSON thay vì phụ thuộc vào bố cục cụ thể của một ví dụ.

| Phần JSON | Ý nghĩa trong hợp đồng |
| --- | --- |
| consumer.name / provider.name | Cặp dịch vụ tạo và nhận cam kết. |
| interactions | Các tình huống consumer sử dụng API. |
| description | Tên interaction cho báo cáo kết quả. |
| providerStates | Điều kiện provider cần dựng khi chạy verification. |
| request | HTTP request consumer đã kiểm thử. |
| response.status / headers / body | Phản hồi mẫu và cấu trúc mà consumer cần. |
| matchingRules | Điều kiện giá trị/kiểu/định dạng áp dụng khi verify. |
| metadata | Định dạng pact và metadata do tooling cung cấp. |

**Ví dụ body không quyết định toàn bộ điều kiện matching.** Có trường dùng giá trị cố định, có trường dùng matcher kiểu hoặc regex. Với những field không có matcher riêng, phải hiểu hành vi so khớp mặc định của Pact specification và phiên bản công cụ; không tự suy rằng tất cả field đều có thể thay đổi tùy ý.

Không sửa tay file pact để tạo hợp đồng mới lâu dài. Hãy sửa phương thức **@Pact** và consumer test rồi sinh lại file; như vậy artifact vẫn có nguồn gốc từ hành vi consumer được kiểm tra.

## 10. Nhiều interaction trong cùng một cặp consumer–provider

Một checkout-service có thể dùng nhiều tình huống:

| Tình huống | Provider state | Request | Response |
| --- | --- | --- | --- |
| Đọc sản phẩm còn hàng | SKU-123 có tồn kho | GET /api/stocks/SKU-123 | 200 + JSON tồn kho. |
| Đọc SKU không tồn tại | SKU-MISSING không tồn tại | GET /api/stocks/SKU-MISSING | 404 + JSON lỗi. |
| Tạo reservation thành công | SKU-123 có đủ 2 đơn vị | POST /api/reservations | 201 + ID và Location khi API cam kết. |
| Không thể giữ hàng | SKU-123 thiếu hàng | POST /api/reservations | 409 hoặc mã lỗi được API thống nhất. |

Mỗi interaction cần một bài test consumer thực sự đi qua client và kiểm tra hành vi xử lý tương ứng. Không nên tạo những interaction có request không phân biệt được nhưng response hoàn toàn khác nhau mà không chỉ rõ điều kiện request hoặc state.

Ví dụ interaction lỗi 404:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockMissingPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING không tồn tại")
        .uponReceiving("GET trả 404 khi SKU không tồn tại")
        .path("/api/stocks/SKU-MISSING")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "STOCK_NOT_FOUND")
            .stringType("message", "Không tìm thấy sản phẩm"))
        .toPact();
}
~~~

Định nghĩa trên cần đi kèm một **JUnit test khác** gọi InventoryClient qua Pact mock server, rồi assert cách ứng dụng xử lý 404. Với RestClient, lỗi 4xx thường được biểu diễn thành exception theo cấu hình mặc định; test cần kiểm tra exception hoặc nhánh xử lý đã thiết kế. Chỉ khai báo interaction trong mã mà không test hành vi client thì không chứng minh consumer xử lý được nhánh lỗi.

## 11. Khi test fail: đọc đúng tầng gây lỗi

### Client gọi sai method hoặc path

Pact mong GET /api/stocks/SKU-123 nhưng client gọi GET /api/stock/SKU-123 (thiếu chữ s). Mock server không khớp interaction; test có thể nhận response lỗi và Pact báo request không đúng. **Sửa client hoặc thống nhất lại contract** nếu API thực sự thay đổi.

### Header hoặc query sai

Pact mong Accept application/json, nhưng client bỏ header hoặc gửi media type khác. Nếu đó là một phần request matching, test phải phát hiện. Đừng đóng cứng mọi header do thư viện HTTP sinh ra nếu provider không phụ thuộc chúng, vì contract sẽ quá chặt.

### Client không gọi interaction

Test chỉ assert một object tự khởi tạo hoặc mock phương thức InventoryClient bằng Mockito nên không có HTTP request tới Pact mock server. Pact extension có thể báo interaction chưa được thực hiện. **Cần gọi client HTTP thật** để kiểm tra đường đi integration.

### Mock trả đúng nhưng consumer giải mã sai

Body JSON đúng Pact nhưng StockResponse hoặc Jackson configuration sai, thiếu hỗ trợ OffsetDateTime hay khác tên field. Test có thể fail ở deserialize hoặc assertion. Đây là một lỗi consumer có ích, không nên nới matcher cho qua nếu giao kèo đã đúng.

### Không tìm thấy file pact hoặc file không phải bản mới

Có thể do test chưa được chạy, output được cấu hình vào thư mục khác, tên pacticipant khác dự kiến, hoặc file còn lại từ lần build trước. Kiểm tra **kết quả test**, **đúng directory ghi file** và **output từ job hiện tại**. Không publish artifact cũ với version consumer mới.

### Xung đột khi chạy song song

Nhiều test job có thể cùng ghi một cặp pact file. Tùy cấu hình và phiên bản, thao tác ghi/ghép có thể đụng nhau hoặc làm mất interaction. Tách output theo job rồi hợp nhất theo cơ chế được toolchain hỗ trợ, hoặc tổ chức bước xuất pact theo cách kiểm soát được trước khi publish.

## 12. Vai trò của provider state và cô lập dữ liệu

Consumer test với mock server không cần inventory-service thật. Nhưng provider verification phải gọi **provider thật**, thường trong môi trường test riêng, và phải dựng state tương ứng:

~~~text
Consumer test:
checkout-service --> Pact mock server --> response mẫu
                          |
                          v
                   sinh pact file

Provider verification:
Pact verifier --> inventory-service thật
        |              ^
        |              |
        +---- provider state setup
               (fixture database test)
~~~

Khi provider verifier thấy state “SKU-123 có dữ liệu tồn kho”, nó cần một cơ chế chuẩn bị dữ liệu thử nghiệm để inventory-service có thể trả phản hồi phù hợp. Có thể dùng database dành riêng cho test, transaction, fixture hoặc container database. Tránh phụ thuộc dữ liệu shared environment và tránh để interaction này làm bẩn dữ liệu của interaction khác.

**Không nhầm state với một response luôn cố định.** State chuẩn bị điều kiện nghiệp vụ, còn matching rules xác định response nào vẫn tương thích. Nếu available là integerType, verifier có thể chấp nhận nhiều số lượng hợp lệ trong cùng một trạng thái tùy nghĩa nghiệp vụ của state.

## 13. Đưa pact file vào CI/CD và Pact Broker

Sau khi consumer test sinh artifact, pipeline tiếp tục:

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant P as Inventory CI
    participant S as Inventory service test
    C->>C: Chạy consumer Pact test
    C->>C: Sinh pact file của consumer-provider
    C->>B: Publish pact + consumer version và branch
    P->>B: Lấy pact cần xác minh
    B-->>P: Interactions, matchers, provider states
    P->>S: Dựng state và gửi request HTTP
    S-->>P: Response từ provider thật
    P->>P: So khớp với pact
    P->>B: Publish verification + provider version
    C->>B: can-i-deploy cho version và môi trường
    B-->>C: Kết quả theo ma trận verification
~~~

**Consumer CI** nên chạy test, xác nhận kết quả và publish **pact mới** với một version truy vết được build/commit của checkout-service. Có thể gắn metadata branch theo quy trình Broker. Publish chỉ là gửi hợp đồng lên nơi quản lý, **không xác nhận provider đã tuân thủ**.

**Provider CI** lấy pact, chuẩn bị provider states, xác minh trên inventory-service thật và publish kết quả gắn với provider version. Một kết quả của provider version B không đương nhiên áp dụng cho version C. Khi consumer mới yêu cầu thêm một field, các phiên bản provider chưa đáp ứng matcher mới có thể không tương thích.

**Deployment gate** dùng **can-i-deploy** để hỏi Broker liệu tổ hợp phiên bản định triển khai có bằng chứng tương thích phù hợp với môi trường đích hay chưa. Kết quả phụ thuộc vào việc publish pact, verification và thông tin deployment/release được cập nhật đúng. Broker không tự chạy mọi test thay cho pipeline.

### Về quản lý version

- Không gắn mọi pact được publish với cùng một version chung chung như latest.
- Gắn pact với commit hoặc build ID cụ thể của consumer.
- Đảm bảo provider verification ghi đúng version provider đã kiểm thử.
- Khi consumer thay đổi request/response cần thiết, sinh pact mới bằng test tương ứng.
- Kiểm tra các version đang triển khai thực tế, không chỉ “test xanh trên branch chính”.

## 14. Pact consumer test, WireMock và Spring Cloud Contract khác nhau thế nào?

| Đặc điểm | Pact consumer test | WireMock viết tay | Spring Cloud Contract |
| --- | --- | --- | --- |
| Mô tả | Interaction từ nhu cầu consumer bằng Pact DSL. | Mapping HTTP request/response do test author cấu hình. | Contract DSL thường do provider hoặc repository dùng chung quản lý. |
| Stub/mock | Pact mock server. | WireMock server. | Stub sinh từ SCC, thường phục vụ bằng WireMock/Stub Runner. |
| Artifact | Pact file có interaction và matching rules. | Mapping hoặc stub file nếu được lưu; không tự tạo pact. | Contract, generated provider tests và versioned stub artifact. |
| Xác minh provider | Pact provider verification gọi provider thật. | Không tự có chỉ từ mapping. | Generated test gọi provider thật. |
| Quản lý phiên bản | Pact Broker theo dõi pacticipant, pact và kết quả verification. | Quy trình riêng hoặc artifact management. | Version của contract/stub và quy trình build/test. |

Không cần đồng thời dùng Pact mock server và WireMock cho cùng một consumer contract test. WireMock phù hợp khi cần mô phỏng API cho những test khác, thử timeout hay fault. Pact phù hợp để **tạo interaction do consumer định nghĩa và dùng lại cho provider verification**. SCC là một hướng quản lý contract khác có thể sinh stub phục vụ client test.

## 15. Bài tập tình huống: tạo reservation

Checkout-service gọi:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{"sku":"SKU-123","quantity":2}
~~~

Provider có thể trả:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{
  "reservationId": "RSV-701",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "CONFIRMED"
}
~~~

### Nhiệm vụ 1: Thiết kế interaction

Xác định consumer, provider, provider state, method/path, request body, status/headers và body response. Nếu API sinh reservationId mới cho mỗi lần tạo, hãy lựa chọn matcher phù hợp để ID có thể biến thiên. Nếu checkout dùng Location, hợp đồng cần thể hiện header đó và kiểm tra định dạng/khả năng truy xuất theo nhu cầu thực.

Gợi ý:

| Thành phần | Hướng mô tả |
| --- | --- |
| Provider state | “SKU-123 còn đủ 2 đơn vị để tạo reservation”. |
| Request | POST /api/reservations, body có sku và quantity đúng kiểu/giá trị trong tình huống. |
| Status | 201 khi đã tạo tài nguyên. |
| Location | Đường dẫn tới reservation được tạo nếu consumer sử dụng. |
| reservationId | Mã có định dạng đã thống nhất, không nhất thiết luôn RSV-701. |
| status | CONFIRMED trong tình huống này nếu đây là trạng thái nghiệp vụ cần thiết. |

Hai regex độc lập cho Location và reservationId **không tự chứng minh hai giá trị tham chiếu cùng một tài nguyên**. Nếu consumer phụ thuộc vào sự nhất quán đó, cần test mối quan hệ trong tầng thích hợp.

### Nhiệm vụ 2: Đánh giá các dấu mốc

1. Người viết thêm một phương thức @Pact nhưng không có JUnit test gọi client. Đã chứng minh consumer tương thích chưa?
2. Test consumer thành công và tạo file JSON. Có thể kết luận inventory-service thật trả đúng 201 chưa?
3. Pact đã publish lên Broker nhưng provider chưa verify. Có nên dựa vào file mới để triển khai ngay?
4. Consumer CI publish file cũ cùng version commit mới. Rủi ro ở đâu?
5. Provider verification xanh trên version B nhưng production đang chạy version A. Kết quả B có chứng minh A tương thích không?

Đáp án định hướng: (1) chưa, vì chưa kiểm chứng HTTP client; (2) chưa, mới kiểm tra consumer với mock; (3) cần bằng chứng verification và kiểm tra phiên bản; (4) artifact không phản ánh code đang triển khai; (5) không, kết quả verification gắn với phiên bản được kiểm thử.

## 16. Checklist của một consumer Pact test hoàn chỉnh

- [ ] Tên consumer/provider trùng với định danh trong hệ thống CI và Broker.
- [ ] Interaction mô tả request mà client thật sự gửi.
- [ ] Provider state xác định đúng điều kiện để provider có thể dựng fixture.
- [ ] Response status, headers, body và matcher phản ánh đúng nhu cầu consumer.
- [ ] Test JUnit gọi HTTP client thật tới mockServer.getUrl().
- [ ] Consumer test kiểm tra dữ liệu và hành vi lỗi nếu có.
- [ ] Interaction được Pact extension xác minh là đã thực hiện.
- [ ] Test đã chạy thành công và pact file thuộc đúng lần chạy hiện tại.
- [ ] File pact không chứa dữ liệu thật hoặc bí mật.
- [ ] Không chỉnh sửa thủ công artifact thay cho thay đổi Pact DSL.
- [ ] CI publish artifact với version/branch của consumer.
- [ ] Provider verification chạy trên provider thật và ghi kết quả theo version.
- [ ] can-i-deploy được sử dụng theo quy trình triển khai nếu nhóm dùng Pact Broker.

## 17. Ghi nhớ

Luồng consumer testing bằng Pact là: **xác định hành vi consumer cần → khai báo interaction bằng @Pact → chạy client Java/Spring thật qua Pact mock server → khẳng định hành vi và kiểm tra request → sinh pact file → publish artifact → provider verification → kiểm tra khả năng triển khai**.

Ba nguyên tắc cốt lõi:

1. **Pact file được tạo từ những interaction đã khai báo và kiểm thử**, chứ không tự bao phủ mọi endpoint hay mọi nhánh của consumer.
2. **Giá trị ví dụ phục vụ mock server**, trong khi matching rules diễn đạt điều kiện provider phải đáp ứng. Đừng nhầm dữ liệu fixture với hợp đồng giá trị cố định.
3. **Consumer test xanh mới là kiểm chứng phía consumer**. Muốn phát hiện thay đổi phá vỡ tích hợp trước triển khai, cần xác minh provider thật, quản lý phiên bản hợp đồng và sử dụng kết quả đó trong CI/CD.

Khi hai phía tuân theo luồng này, checkout-service có thể phát triển độc lập hơn mà vẫn có căn cứ cụ thể để biết một thay đổi ở inventory-service có làm hỏng những gì consumer sử dụng hay không.
