# Tạo, kiểm tra và quản lý thư mục pact file

Trong kiểm thử hợp đồng bằng Pact, bước chạy consumer test không chỉ tạo kết quả **PASS/FAIL**: nó còn có thể tạo một hoặc nhiều **pact file** chứa những interaction mà consumer yêu cầu provider đáp ứng. Những file JSON này là đầu vào để provider verification và Pact Broker biết “phiên bản consumer này đang phụ thuộc vào hành vi nào”. Nếu thư mục Pact rỗng, chứa pact của build cũ, có tên participant sai hoặc bị test chạy song song ghi đè, pipeline có thể xanh nhưng thực tế **không kiểm tra đủ những quan hệ tích hợp cần bảo vệ**.

Bài thuộc chương **Pact consumer**, tập trung vào vòng đời của pact file trong Java/Spring: sinh từ consumer test, định vị thư mục đầu ra, kiểm tra nội dung và tính đầy đủ, cô lập mỗi lần build, quản lý file trong CI/CD, publish lên Pact Broker và xử lý lỗi thường gặp. Mục tiêu là phân biệt rõ **file Pact được tạo cục bộ**, **artifact được lưu sau build** và **contract/version được đăng ký trên Broker**. Spring Cloud Contract được nhắc đến ở các điểm dễ nhầm với cơ chế sinh stub.

## 1. Pact file là gì, được tạo ở bước nào?

Giả sử ứng dụng `checkout-service` gọi REST API của `catalog-api` để lấy thông tin giá sản phẩm. Trong consumer test, nhóm checkout mô tả:

- `GET /products/sku-42` là request dự kiến.
- `200 OK` cùng JSON chứa `sku`, `price.amount`, `price.currency` là phần response mà checkout cần.
- `product sku-42 has a price` là provider state phải được chuẩn bị khi verify phía provider.
- `checkout retrieves a product price` là mô tả interaction để người đọc biết nhu cầu nghiệp vụ.

Khi consumer test được tích hợp đúng với Pact mock server và hoàn thành, Pact JVM ghi contract thành một file JSON theo cặp consumer-provider. Một vị trí **thường gặp** ở dự án Maven là `target/pacts/`, còn dự án Gradle có thể dùng `build/pacts/`. Đây là ví dụ về cấu trúc build, **không phải đường dẫn cố định áp dụng cho mọi bản Pact JVM**: đường dẫn thực tế phụ thuộc phiên bản, working directory và cấu hình `pact.rootDir` hoặc cách build đã chọn.

```text
checkout-service/
├── src/
│   └── test/
│       └── java/
│           └── .../CheckoutCatalogPactTest.java
└── target/
    └── pacts/
        └── checkout-service-catalog-api.json
```

**Pact file không phải kết quả của việc lấy OpenAPI rồi đổi phần mở rộng sang JSON.** Nội dung được tạo từ các interaction đã được test và có thể chứa request, response, matching rules, generators, metadata Pact specification. Tên file thường phản ánh cặp consumer-provider nhưng không phải cơ chế duy nhất để xác định danh tính: cần xem cả `consumer.name` và `provider.name` **bên trong file**.

### 1.1. Phân biệt ba lớp artifact

| Thứ được lưu | Nơi thường gặp | Mục đích | Tính chất cần quản lý |
|---|---|---|---|
| **Pact JSON cục bộ** | Thư mục đầu ra của consumer test | Mô tả expectation của consumer đối với provider | Sinh từ test; có thể bị thay thế khi build lại |
| **CI artifact** | Kho lưu artifact của job CI | Cho phép inspect/reproduce/publish và phục vụ debug | Phải gắn với build cụ thể, có thời hạn lưu |
| **Pact trên Pact Broker** | Registry Pact Broker | Liên kết contract với consumer version, branch và provider verification | Publish theo version bất biến, tránh dùng dữ liệu cũ |

Không được coi việc thư mục có một tệp `.json` là bằng chứng rằng **consumer test vừa chạy thành công**. Tệp có thể còn lại từ build trước. Cũng không nên coi việc đẩy file lên artifact store là đã publish contract/version vào Pact Broker: hai thao tác có mục đích và metadata khác nhau.

## 2. Luồng tạo Pact file bằng Pact JVM/JUnit 5

Một luồng consumer contract test tiêu biểu:

```mermaid
flowchart TD
    A["Build bắt đầu với thư mục pact đầu ra sạch"] --> B["JUnit 5 chạy Pact consumer test"]
    B --> C["@Pact dựng interaction từ DSL"]
    C --> D["Pact mock server nhận request của client thật"]
    D --> E{"Request và assertion đạt?"}
    E -->|Không| F["Test fail: không publish contract như bằng chứng thành công"]
    E -->|Có| G["Pact JVM ghi file pact JSON"]
    G --> H["Kiểm tra thư mục và nội dung pact"]
    H --> I{"Đầy đủ, đúng consumer/provider, không stale?"}
    I -->|Không| J["CI fail: sửa cấu hình, test hoặc artifact"]
    I -->|Có| K["Lưu artifact và publish đúng consumer version lên Broker"]
```

**Tệp Pact đến sau việc mô tả và thực thi interaction**, không phải được tạo thủ công trước khi viết test. Việc ghi pact có thể được điều khiển bởi lifecycle JUnit/extension hoặc cấu hình thư viện; không nên giả định một phương thức `@Pact` chưa được test đã tạo được bằng chứng đáng tin cậy.

### 2.1. Ví dụ consumer test có thể tạo file

Đoạn mã sau minh họa JUnit 5, Pact JVM và client thật của consumer:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact productPrice(PactDslWithProvider builder) {
        return builder
            .given("product sku-42 has a price")
            .uponReceiving("checkout retrieves a product price")
                .method("GET")
                .path("/products/sku-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "USD")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "productPrice")
    void checkoutCanReadProductPrice(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        ProductPrice price = client.getPrice("sku-42");

        assertEquals("USD", price.currency());
        assertTrue(price.amount().compareTo(BigDecimal.ZERO) > 0);
    }
}
```

Các import và các lớp `CatalogClient`, `ProductPrice` được lược bỏ; đây là ví dụ tích hợp, cần dependency Pact consumer JUnit 5/JUnit Jupiter và implementation Java tương ứng. Bài test dùng URL của `MockServer`, không gọi `catalog-api` thật.

Ba điểm làm pact file có ý nghĩa:

1. **Participant name chính xác:** `checkout-service` là consumer, `catalog-api` là provider. Tên phải được dùng nhất quán với pipeline và provider verification.
2. **Interaction đã được gọi bằng mã client thật:** mock server phải thấy request mà Pact định nghĩa; nếu client không gọi mock hoặc gọi sai path, test không nên được coi là thành công.
3. **Assertions kiểm tra hành vi consumer:** không chỉ trả response mẫu mà còn xác nhận code checkout đọc được trường cần thiết.

`@PactTestFor(pactMethod = "productPrice")` trỏ đến **tên phương thức Java** mang `@Pact`. Việc đổi tên phương thức nhưng quên đổi tham chiếu có thể làm test không tìm thấy Pact. `given(...)` chỉ ghi tên provider state; nó không seed database trong consumer test. Provider state handler tương ứng được viết phía provider.

## 3. Đặt thư mục pact đầu ra cho Maven/Gradle

Thư mục đầu ra nên có ba tính chất: **dễ dự đoán**, **tách theo build/job** và **nằm trong phạm vi CI thu artifact**. Pact JVM hỗ trợ cấu hình thư mục gốc cho pact file qua JVM system property `pact.rootDir` trong các dòng phiên bản sử dụng thông dụng. Cần xác nhận giá trị này với version Pact JVM đang dùng và tránh thay đổi property giữa test run và bước publish.

### 3.1. Minh họa cấu hình trong Maven

Ví dụ cấu hình system property tại Maven Surefire:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <systemPropertyVariables>
      <pact.rootDir>target/pacts</pact.rootDir>
    </systemPropertyVariables>
  </configuration>
</plugin>
```

Đây là **một đoạn cấu hình**, không phải file `pom.xml` hoàn chỉnh. Có thể dùng đường dẫn tuyệt đối hoặc thư mục build được tính từ cấu hình dự án. Khi module được chạy từ thư mục khác, đường dẫn tương đối có thể không trỏ đến nơi pipeline dự kiến; nếu cần tính xác định, truyền property từ CI bằng đường dẫn của workspace.

Sau consumer test, cấu trúc minh họa:

```text
target/
├── surefire-reports/
└── pacts/
    ├── checkout-service-catalog-api.json
    └── checkout-service-pricing-api.json
```

Hai file phản ánh **một consumer có hai provider**. Mỗi cặp nên có danh tính chính xác bên trong artifact; số lượng file phụ thuộc tập interaction/test đã thực sự chạy và cách Pact JVM tổ chức output theo phiên bản.

### 3.2. Minh họa cấu hình trong Gradle

Với Gradle Groovy DSL:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
    systemProperty 'pact.rootDir', layout.buildDirectory.dir('pacts').get().asFile.absolutePath
}
```

Đây là một cách khai báo property cho test task, không phải yêu cầu của Pact rằng mọi dự án đều phải dùng `build/pacts`. Nếu có nhiều test tasks như `unitTest`, `contractTest` hay `integrationTest`, cần bảo đảm property được truyền vào **đúng task chạy Pact consumer tests**.

Trong multi-module project, tránh để mọi module độc lập ghi chung một file trong cùng thư mục trừ khi bạn đã thiết kế merge/serialization an toàn. Có thể tổ chức:

```text
checkout-service/build/pacts/
shipping-service/build/pacts/
billing-service/build/pacts/
```

Nếu CI cần tập hợp pact từ nhiều module, hãy thu artifact từ từng module và kiểm tra cặp participant trước khi hợp nhất. Không sao chép tất cả file có đuôi `.json` vào một folder chung rồi publish không kiểm soát.

### 3.3. Khi nào cần ghi đè thư mục mặc định?

Nên chọn đường dẫn riêng khi:

- CI tạo artifact trong một thư mục cố định có thể upload thuận tiện.
- Monorepo có nhiều consumer JVM build độc lập.
- Có nhiều biến thể test hoặc nhiều JDK/Pact version cần tách kết quả.
- Muốn tránh test song song ghi đồng thời vào cùng một file.

Không cần thay đổi default chỉ để “đẹp đường dẫn”. Quan trọng là **test tạo file ở đâu thì bước kiểm tra và publish phải đọc đúng nơi đó**.

## 4. Bên trong Pact JSON cần kiểm tra gì?

Một pact file thường là JSON object mang danh tính hai participant, mảng interactions và metadata. Ví dụ rút gọn, chỉ để giải thích cấu trúc:

```json
{
  "consumer": { "name": "checkout-service" },
  "provider": { "name": "catalog-api" },
  "interactions": [
    {
      "description": "checkout retrieves a product price",
      "providerStates": [
        { "name": "product sku-42 has a price" }
      ],
      "request": {
        "method": "GET",
        "path": "/products/sku-42"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "sku-42",
          "price": {
            "amount": 89.90,
            "currency": "USD"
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
```

**Đây không phải bản chép nguyên văn của file sẽ được Pact JVM sinh từ đoạn Java ở mục 2.** File thực có thể thêm `matchingRules`, giá trị mẫu, metadata hoặc thay đổi hình dạng field theo Pact specification/version; đặc biệt Pact V4 hỗ trợ cách biểu diễn interaction khác. Khi đánh giá file thực tế, dùng parser/validator tương thích **đúng phiên bản Pact** và không giả định tất cả field luôn giống ví dụ.

Một checklist đọc file ở mức khái niệm:

| Mục cần xem | Câu hỏi xác minh | Hậu quả nếu sai |
|---|---|---|
| `consumer.name` | Có đúng ứng dụng đang chạy test không? | Broker gắn contract vào participant sai |
| `provider.name` | Có đúng provider cần verify không? | Provider không tìm thấy Pact cần kiểm tra |
| `interactions` | Có interaction mong đợi và không rỗng không? | Thiếu yêu cầu tích hợp |
| `description` | Có nêu hành vi rõ ràng và phân biệt các case không? | Khó debug và review diff |
| `providerStates`/state | Điều kiện kiểm thử có thể thiết lập ở provider không? | Provider verification không tái tạo được dữ liệu |
| `request` | Method/path/query/headers/body có đúng request client gửi không? | Kiểm thử giao diện sai hoặc thiếu |
| `response` | Status, headers, body và matcher phản ánh nhu cầu consumer không? | Mismatch bị bỏ lọt hoặc false failure |
| `matchingRules`/`generators` | Kiểu, định dạng và dữ liệu động được mô tả đúng không? | Contract giòn hoặc quá lỏng |
| `metadata.pactSpecification` | Provider verifier/Broker có hỗ trợ specification version này không? | Lỗi tương thích công cụ |

Một tiêu chí quan trọng: **một file JSON parse được chưa đủ để xem là pact hợp lệ và có ý nghĩa**. Còn phải kiểm tra đúng schema, đúng participant, đúng interaction, nguồn gốc từ consumer test và phù hợp với mục tiêu test thực.

### 4.1. Matcher là một phần nội dung, không chỉ ví dụ response

Với `stringType("sku", "sku-42")` và `decimalType("amount", 89.90)`, file Pact có thể chứa các luật so khớp tách khỏi body ví dụ. Nếu chỉ mở JSON, nhìn thấy `amount: 89.90` rồi kết luận provider bắt buộc trả **chính xác 89.90** thì có thể hiểu sai: matcher có thể chỉ yêu cầu kiểu số.

Ngược lại, `stringValue("currency", "USD")` diễn đạt kỳ vọng cụ thể cho tiền tệ. Khi review, phải đọc cả **body ví dụ** và **matching rules**. Việc sửa giá trị trong JSON bằng tay sau khi test tạo file có thể khiến body và matcher không còn phản ánh client thực.

## 5. Kiểm tra tính đầy đủ của thư mục pact file

Một bước kiểm tra sau build nên trả lời tối thiểu bốn câu:

1. **Có artifact mới sinh hay không?** Thư mục có file Pact sau khi consumer test hoàn tất?
2. **File thuộc đúng build hay không?** Workspace và output directory đã được dọn hợp lý trước test?
3. **Đúng tập cặp tích hợp hay không?** Ví dụ checkout phải có Pact cho `catalog-api` và `pricing-api`; không chỉ “ít nhất một JSON bất kỳ”.
4. **Các interaction quan trọng có mặt không?** Một test bị skip có thể khiến pact không có tình huống `404` hoặc lỗi validation.

Không nên dùng một kiểm tra quá đơn giản như “folder tồn tại” để thay thế các câu trên. Folder có thể được Gradle/Maven tạo trước, hoặc tồn tại từ lần build trước. **Ngay cả file hợp lệ cũng có thể là artifact cũ.**

### 5.1. Kiểm tra thủ công khi gỡ lỗi

Trong một lần debug, người phát triển có thể:

- Xem test report trước: những consumer Pact tests nào đã chạy, pass/fail/skip?
- Xác nhận giá trị `pact.rootDir` tại JVM chạy test.
- Đọc danh sách tên file trong thư mục Pact output.
- Mở một pact JSON để xem `consumer.name`, `provider.name`, `interactions`, `request`, `response`, `matchingRules`, `metadata`.
- So sánh interaction list với những phương thức `@Pact` và `@Test` đang được chạy.
- Xem diff của Pact giữa hai build: path, trường bắt buộc, matcher và status nào đổi?

Ví dụ một cây thư mục **đạt yêu cầu minh họa** khi consumer gọi hai provider:

```text
build/pacts/
├── checkout-service-catalog-api.json
└── checkout-service-pricing-api.json
```

Nhưng tên file đúng vẫn chưa đủ. Nếu file `checkout-service-catalog-api.json` chứa `provider.name = inventory-api` do cấu hình lệch, cần coi là lỗi.

### 5.2. Tập interaction được kiểm tra theo nghiệp vụ

Ví dụ catalogue có ba trường hợp:

| Interaction mong muốn | Test consumer tương ứng | Bằng chứng cần thấy trong Pact |
|---|---|---|
| `checkout retrieves an available product` | `canReadAvailableProduct` | `200` và trường giá |
| `checkout requests an unknown product` | `handlesMissingProduct` | `404` và schema lỗi |
| `checkout handles unavailable product` | `handlesUnavailableProduct` | Response/trạng thái đã thỏa thuận |

Nếu Pact của build này chỉ có interaction đầu tiên trong khi cả ba test đã được yêu cầu, cần điều tra: test bị skip? `@PactTestFor(pactMethod=...)` tham chiếu sai? output bị ghi đè khi chạy song song? Test chạy trong task không được CI gọi? Những lỗi ấy khác với provider verifier báo response không khớp.

**Không có một số lượng interaction chuẩn cho mọi ứng dụng.** Chỉ nên thiết lập các kiểm tra số lượng/tên dựa trên danh sách consumer use cases thực tế, tránh hardcode số 3 vì ví dụ có ba trường hợp.

## 6. Tránh pact file cũ, ghi đè và xung đột khi test song song

Đây là phần thường bị bỏ sót trong quản lý thư mục. Consumer tests có thể chạy đúng từng test nhưng artifact cuối cùng vẫn không phản ánh trọn vẹn suite nếu output bị chia sẻ không an toàn.

### 6.1. File cũ còn lại sau lần build trước

Tình huống:

1. Build A có các interaction A1, A2 và sinh pact gồm A1+A2.
2. Developer xóa test A2.
3. Build B chạy trên workspace không được dọn sạch.
4. Một file Pact cũ hoặc cách merge/overwrite tùy thư viện khiến artifact cuối chứa interaction A2 dù B không còn kiểm tra nó.

Ngược lại, nếu build B chỉ ghi tương tác mới và bỏ mất A1 do cấu hình ghi đè, provider không còn được kiểm tra một nhu cầu vẫn tồn tại.

Để giảm rủi ro:

- Thực hiện build trong **workspace sạch** hoặc làm sạch **đúng thư mục Pact output của job** trước khi chạy consumer tests.
- Không dọn nhầm thư mục nguồn, dữ liệu người dùng hoặc Pact của job đang chạy song song.
- Sau test, kiểm tra danh sách file và interaction theo suite mong đợi.
- Upload artifact từ chính run hiện tại, không ghép tùy tiện với output tồn tại từ hôm trước.
- Không coi timestamp mới hơn hoặc file size lớn hơn là tiêu chí duy nhất về tính đầy đủ.

Trong tài liệu này các thao tác “làm sạch” là **quy tắc vận hành CI**, không phải chỉ dẫn chạy trực tiếp trên repository khi chưa xác nhận workspace và quyền sở hữu.

### 6.2. Chạy nhiều test cùng ghi một Pact file

Theo cách tổ chức thường gặp, nhiều interaction của **cùng cặp consumer-provider** được hợp nhất vào một pact file. Điều đó hữu ích nhưng dễ gặp rủi ro nếu nhiều test process/module/CI job ghi vào cùng đường dẫn và cùng tên file.

Ví dụ hai JUnit JVM độc lập cùng cố ghi:

```text
shared/pacts/checkout-service-catalog-api.json
```

Có thể xảy ra ghi đè, thiếu interaction hoặc tệp chưa được ghi xong khi job khác đọc. Khả năng và cách merge cụ thể phụ thuộc Pact JVM version/cấu hình; **không giả định mọi chế độ parallel đều merge an toàn**.

Cách tổ chức an toàn hơn:

- Dùng một nhiệm vụ consumer contract test có kiểm soát cho mỗi participant hoặc module.
- Nếu các test chạy song song, tách output directory theo process/job rồi **hợp nhất bằng công cụ/hành vi được xác nhận**, tránh chỉ copy file trùng tên và ghi đè.
- Không publish Pact cho tới khi tất cả test liên quan và bước kiểm tra artifact hoàn tất.
- Khi dùng nhiều `@Pact`, kiểm tra toàn bộ interaction đã được ghi vào file cuối.
- Đảm bảo việc dọn output của job A không xóa artifact đang được job B sử dụng.

### 6.3. Multi-module/multi-consumer trong monorepo

Một monorepo có thể chứa `checkout-service`, `billing-worker` và `mobile-bff`. Dù cùng Git repository, các ứng dụng được triển khai độc lập nên nên có consumer identity và version theo đúng đơn vị triển khai của chúng.

```text
monorepo/
├── checkout-service/
│   └── build/pacts/checkout-service-catalog-api.json
├── billing-worker/
│   └── build/pacts/billing-worker-payment-api.json
└── mobile-bff/
    └── build/pacts/mobile-bff-catalog-api.json
```

Nếu cùng một Git SHA được dùng làm version cho nhiều participant, cần bảo đảm pipeline hiểu SHA đó thuộc commit/build nào của mỗi ứng dụng. **Không đặt mọi consumer chung tên `monorepo`** nếu thực tế mỗi ứng dụng có vòng đời triển khai riêng.

## 7. Cấu hình nguồn xuất bản Pact file trong CI/CD

Giả sử consumer test đã pass và tạo thư mục `build/pacts`. Một pipeline cần thu artifact rồi publish lên Pact Broker với thông tin version.

```mermaid
sequenceDiagram
    participant T as Consumer test job
    participant A as CI artifact store
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy pipeline
    T->>T: Clean output rồi chạy Pact consumer tests
    T->>T: Kiểm tra Pact JSON / expected interactions
    T->>A: Lưu Pact artifact + build identity
    T->>B: Publish pact + consumer version + branch
    B-->>P: Pact liên quan để verify
    P->>P: Verify provider với @State và target thực
    P->>B: Publish verification + provider version
    D->>B: can-i-deploy cho môi trường
```

### 7.1. Ví dụ publish với Pact Broker CLI

Một lệnh mẫu (giả sử CLI được cài đặt và file Pact nằm đúng vị trí):

```bash
pact-broker publish build/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$BRANCH_NAME" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Các biến môi trường minh họa:

- `CONSUMER_SHA`: commit SHA hoặc build identifier **bất biến** tương ứng với mã consumer đã tạo pact.
- `BRANCH_NAME`: branch thực tế của build, dùng cho việc chọn pact và luồng phát triển.
- `PACT_BROKER_URL`: địa chỉ Broker mà pipeline có quyền truy cập.
- `PACT_BROKER_TOKEN`: thông tin xác thực lưu trong secret manager của CI, không commit vào source code, pact JSON hay log.

Tên `--consumer-app-version` mang **version của consumer**, không phải provider version. Khi provider CI verify pact, kết quả phải gắn với **provider version của build được kiểm thử**. Đừng publish nhiều nội dung hợp đồng khác nhau dưới cùng một version bất biến; điều đó khiến bằng chứng tương thích khó truy vết hoặc bị từ chối theo chính sách Broker.

Trước lệnh publish, CI cần đảm bảo:

1. Consumer tests hoàn tất thành công.
2. Thư mục Pact không rỗng và chỉ chứa pact của build hiện tại.
3. Tên consumer/provider và tương tác bắt buộc đã được kiểm tra.
4. Version/branch được lấy từ build metadata đúng.
5. Credentials và network tới Broker đã được cấu hình an toàn.

Nếu CI publish khi test fail hoặc khi artifact chưa được kiểm tra, Broker có thể nhận kỳ vọng lỗi thời, gây false green/false red cho provider.

### 7.2. Artifact store không thay thế Broker

CI artifact store hữu ích để mở tệp cục bộ của một job, tải về debug hoặc lưu bằng chứng build. Nhưng nó thường không tự biết:

- Provider version nào đã xác minh pact.
- Consumer version nào đang chạy ở production.
- Cặp consumer-provider nào có kết quả pass/fail cho môi trường cụ thể.
- Có thể triển khai provider version mới mà không phá vỡ consumer đang hoạt động hay không.

Pact Broker có mô hình participant/version/verification/deployment để trả lời những câu hỏi đó. Sau khi publish pact và provider verification, pipeline có thể dùng `can-i-deploy` để kiểm tra trước phát hành, rồi ghi nhận deployment thành công để dữ liệu môi trường không lỗi thời.

### 7.3. File pact có cần đưa vào Git không?

Một số dự án có chính sách commit pact file, nhưng với workflow consumer-driven dùng Pact Broker, cách thường dễ quản lý hơn là **sinh pact trong CI, publish theo version, giữ artifact có truy vết**, thay vì sửa/commit file sinh ra như nguồn hợp đồng thủ công.

Đánh đổi:

| Lựa chọn | Lợi ích | Rủi ro/cần kiểm soát |
|---|---|---|
| Không commit generated pact, publish từ CI | Tránh diff generated artifact gây nhiễu; nguồn là consumer test | CI phải lưu và publish đầy đủ; cần artifact retention để debug |
| Commit Pact file vào repo | Dễ review thay đổi JSON cạnh mã test, có history Git | Dễ quên sinh lại; conflict khi merge và nguy cơ file không phản ánh test |
| Lưu cả CI artifact và Pact Broker | Có thể inspect artifact build và đối chiếu compatibility | Phải thống nhất source of truth và version, tránh hai bản khác nhau |

Nếu tổ chức chọn commit file, CI vẫn nên kiểm tra file đó tương ứng với kết quả consumer tests của commit hiện tại. Không nên chỉ kiểm tra rằng Git repository đang có một file JSON.

## 8. Quản lý phiên bản Pact và phát hiện thay đổi phá vỡ

Giả sử `checkout-service` ban đầu dùng `price.amount` kiểu number. Sau đó `catalog-api` đổi `price` thành chuỗi:

```json
{
  "sku": "sku-42",
  "price": "89.90 USD"
}
```

Một consumer Pact còn yêu cầu:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "USD"
  }
}
```

Đây là **breaking change** với consumer đang đọc `price.amount` và `price.currency`. Nếu pact JSON được publish dưới đúng consumer version và provider CI chạy verifier trên build mới, mismatch cấu trúc có thể được phát hiện trước deployment.

Nhưng có hai failure mode do quản lý thư mục không tốt:

- **Publish file cũ**: checkout đã đổi kỳ vọng nhưng CI vẫn upload pact của lần trước. Provider verify một hợp đồng không phản ánh client mới.
- **Publish file thiếu interaction**: checkout vẫn dùng `GET /products/{sku}` nhưng test hoặc merge làm mất tương tác đó. Provider có thể xóa endpoint mà không thấy lỗi từ pact vừa publish.

Do đó, chất lượng Pact Broker phụ thuộc vào chất lượng artifact đầu vào. Thư mục Pact phải được xem như **đầu ra build cần kiểm tra và quản lý provenance**, không phải “thùng chứa file JSON” vô điều kiện.

### 8.1. Khi consumer thêm interaction mới

Ví dụ checkout bắt đầu gọi thêm `GET /products/sku-42/availability`:

1. Viết consumer Pact test mới cho availability.
2. Chạy test và kiểm tra interaction mới xuất hiện trong pact của `checkout-service` → `catalog-api`.
3. So sánh diff hợp đồng: request mới có path/headers đúng, response chỉ chứa phần checkout dùng.
4. Publish pact mới với **consumer version mới**, không ghi đè ý nghĩa của version cũ.
5. Provider CI verify pact mới; nếu chưa hỗ trợ, kết quả mismatch là thông tin để hai team phối hợp.
6. Chỉ triển khai consumer khi bằng chứng tương thích với provider version trong môi trường đích đạt yêu cầu.

Đây là luồng **consumer-first**: consumer định nghĩa nhu cầu mới, provider xác minh khả năng phục vụ.

### 8.2. Khi một interaction bị xóa

Xóa một interaction khỏi pact của **version consumer mới** không đồng nghĩa mọi consumer version cũ trong production đã ngừng dùng nó. Pact Broker cần dữ liệu deployment/release đúng để biết consumer version nào còn chạy. Không nên xóa tên participant, xóa mọi pact cũ hoặc ép provider chỉ verify version mới nhất rồi kết luận đã an toàn khi vẫn còn consumer cũ hoạt động.

## 9. Pact file, stub và Spring Cloud Contract: đừng nhầm artifact

Trong Java/Spring, hai luồng thường bị đánh đồng:

| Thành phần | Pact | Spring Cloud Contract |
|---|---|---|
| Định nghĩa tương tác | `@Pact` và Pact DSL trong consumer test | Groovy/YAML DSL hoặc định dạng contract hỗ trợ |
| Output cục bộ chính | Pact JSON chứa cặp consumer-provider và interactions | Provider generated tests và stub mappings/artifacts |
| Cách consumer kiểm tra | Dùng mock provider Pact phục vụ interaction trong test | Dùng Stub Runner với stub do SCC sinh |
| Cách provider xác minh | Pact verifier tải/đọc pact và thực thi interaction trên provider | Generated provider tests từ SCC DSL |
| Quản lý version | Pact Broker có contract/verification/deployment records | Git/artifact repository/CI là trọng tâm thường gặp |
| Có thể dùng trực tiếp file đầu ra như nhau? | Không mặc định | Không mặc định |

Một file `checkout-service-catalog-api.json` do Pact tạo **không đương nhiên là WireMock stub mapping**. WireMock có định dạng request mapping riêng; SCC có quy trình sinh stub từ contract DSL. Ngược lại, stub JAR của SCC không tự là Pact được publish vào Pact Broker.

Nếu một tổ chức dùng cả hai công cụ ở những ranh giới khác nhau, phải quản lý riêng **source of truth**, nơi sinh artifact, định dạng, version và loại test sử dụng chúng. Đừng chỉ đặt tất cả vào thư mục `contracts` rồi để pipeline suy đoán công cụ theo đuôi file.

## 10. Bảo mật, tính tái lập và chính sách lưu trữ

Pact file có thể chứa request headers, body examples, query strings và giá trị provider state. Tất cả đều có thể xuất hiện trong CI artifact và Broker; **không đưa token, mật khẩu, API key, dữ liệu khách hàng thật hoặc thông tin định danh nhạy cảm vào pact mẫu**.

Các nguyên tắc quan trọng:

- **Dữ liệu ví dụ là dữ liệu giả:** dùng `sku-42`, `cus-test`, token giả; không dùng truy vấn production để sinh Pact.
- **Headers xác thực:** chỉ ghi các header/format consumer thật sự phụ thuộc; tránh lưu credential sống.
- **Quyền truy cập artifact:** phân quyền CI artifact store và Pact Broker theo nhu cầu; hạn chế publish token vào stdout.
- **Provenance:** giữ liên kết giữa artifact, Git commit/build ID và kết quả consumer test.
- **Retention:** quy định thời hạn lưu CI artifact; Broker version/deployment được quản lý bằng chính sách riêng, không xóa tùy tiện dữ liệu mà release gate còn cần.
- **Tái lập:** dùng dependency và Pact specification version có kiểm soát; cùng code và fixture phải tạo pact semantically tương đương, tránh metadata hoặc giá trị ngẫu nhiên tạo diff giả.
- **Không sửa JSON bằng tay:** thay contract bằng cách thay consumer test rồi chạy lại, để artifact phản ánh hành vi mà test đã kiểm tra.

Khi review một PR, nên phân biệt “thay đổi pact thực sự” với biến động không đáng kể như giá trị ví dụ ngẫu nhiên. Dùng matcher và fixture ổn định để tránh mỗi lần chạy Pact đều tạo diff do thời gian hiện tại, UUID ngẫu nhiên hay thứ tự thực thi test.

## 11. Lỗi thường gặp khi quản lý thư mục Pact

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Thư mục `pacts` trống | Test không chạy, test fail, sai output path hoặc extension không được kích hoạt | Xem test report, `pact.rootDir` và cấu hình JUnit |
| Có Pact nhưng thiếu interaction | Test bị skip, `@PactTestFor` không liên kết, hoặc quá trình ghi/merge thiếu | Đối chiếu suite với `interactions` và task thực thi |
| File có consumer/provider name sai | Annotation hoặc tên participant thay đổi tùy môi trường | Cố định tên logic và đối chiếu metadata trong file |
| Thư mục chứa Pact của lần build trước | Workspace không sạch, output được tái sử dụng | Cô lập/clean đúng output trước run và kiểm tra artifact mới |
| Test song song làm mất interaction | Nhiều process ghi một file chung | Tách output và phối hợp bước tổng hợp/publish sau khi test xong |
| CLI báo không thấy Pact file | Đường dẫn publish khác với output thực tế | Đồng bộ cấu hình test, artifact collection và đường dẫn publish |
| Broker nhận version không đúng | Consumer version lấy từ provider job hoặc dùng `latest` | Dùng Git SHA/build ID bất biến của consumer tạo pact |
| Provider verifier không thấy hợp đồng | Pact chưa publish, sai provider name hoặc selectors | Kiểm tra publish result, participant/branch/version |
| Broker báo thiếu bằng chứng khi deploy | Verification result/deployment record chưa đầy đủ | Publish kết quả provider theo version và ghi nhận deployment |
| JSON có body khớp nhưng verify vẫn fail | Header/query/matcher/provider state khác kỳ vọng | Đọc toàn bộ interaction, matchingRules và verifier output |
| Pact file chứa thông tin nhạy cảm | Sao chép token/PII từ request thực | Thay bằng fixtures giả, xoay credential đã lộ và áp dụng secret scanning |
| Có stub JAR nhưng không có Pact JSON | Pipeline dùng SCC thay vì Pact consumer test | Phân biệt định dạng và bước sinh artifact của từng công cụ |

### 11.1. Chẩn đoán lỗi theo thứ tự đúng

Khi Pact không được publish hoặc provider không tìm thấy interaction, nên điều tra theo luồng:

```text
Consumer test có chạy và PASS không?
    |
    +-- Không -> sửa test/extension/fixture client
    |
    +-- Có -> đúng thư mục pact.rootDir không?
                     |
                     +-- Không -> sửa đường dẫn output
                     |
                     +-- Có -> file JSON đúng identity và interactions?
                                    |
                                    +-- Không -> sửa pact/test/merge
                                    |
                                    +-- Có -> CI có publish đúng version/branch?
                                                   |
                                                   +-- Không -> sửa publish step
                                                   |
                                                   +-- Có -> provider selectors/verification
                                                          và Broker deployment metadata
```

Không nhảy ngay đến việc sửa provider business code khi lỗi thực chất là CI đang đọc nhầm thư mục Pact.

## 12. Bài thực hành: đánh giá một thư mục có đủ điều kiện publish?

Giả sử pipeline consumer vừa chạy và có:

```text
build/pacts/
├── checkout-service-catalog-api.json
├── checkout-service-pricing-api.json
└── legacy-checkout-inventory-api.json
```

Yêu cầu hiện tại của ứng dụng `checkout-service` là gọi **chỉ hai provider**: `catalog-api` và `pricing-api`. Cần trả lời:

1. File `legacy-checkout-inventory-api.json` đến từ đâu? Nó có phải từ một test vẫn chạy hay là file còn sót? **Không publish vội** khi chưa xác định.
2. Mỗi file có `consumer.name = checkout-service` và `provider.name` tương ứng hay không?
3. Các interaction của `catalog-api` có đủ cả nhánh trả giá thành công và sản phẩm không tồn tại mà consumer đang dùng không?
4. Các Pact đã được tạo bởi **run hiện tại** và chỉ sau khi consumer tests pass chưa?
5. Consumer version dùng khi publish có khớp build hiện tại không?

Nếu file legacy là output cũ, hành động hợp lý là làm sạch phạm vi đầu ra của job, chạy lại đúng suite và xác nhận chỉ có hai cặp hợp đồng mong đợi. Nếu file inventory đến từ một feature mới chưa được liệt kê, cần cập nhật danh sách tích hợp và test coverage thay vì xóa tự động theo tên.

**Kết luận tình huống:** chỉ khi có nguồn gốc rõ ràng, tập interaction đúng và version chính xác, các file mới đủ điều kiện để công bố làm bằng chứng tương thích.

## 13. Checklist vận hành thư mục pact file

- [ ] Consumer Pact tests được tích hợp đúng JUnit 5 extension và dùng client thật gọi mock server.
- [ ] Mọi `@Pact` cần thiết đều có consumer test tương ứng thực sự chạy.
- [ ] Tên `consumer.name` và `provider.name` ổn định, đúng cặp tích hợp.
- [ ] Đường dẫn output Pact (mặc định hoặc `pact.rootDir`) được xác định và truyền đúng cho test task.
- [ ] Workspace/thư mục output được cô lập giữa các build hoặc làm sạch an toàn trước run.
- [ ] CI chỉ tiếp tục khi consumer test thành công và file Pact được tạo.
- [ ] Kiểm tra Pact JSON hợp lệ, metadata và Pact specification version được toolchain hỗ trợ.
- [ ] Kiểm tra đủ file/cặp provider và interaction theo nhu cầu consumer, không chỉ kiểm tra folder tồn tại.
- [ ] Không có pact cũ, trùng tên mâu thuẫn hoặc file bị ghi đè do chạy song song.
- [ ] Matcher, request và response mô tả đúng phần consumer sử dụng, không khóa các field không cần thiết.
- [ ] Pact file không chứa credential thật, PII hoặc dữ liệu nhạy cảm.
- [ ] Artifact được lưu với build ID/SHA và retention phù hợp để debug.
- [ ] Lệnh publish đọc đúng thư mục của run hiện tại và dùng consumer version bất biến cùng branch.
- [ ] Provider CI chọn pact liên quan, verify trên build thật và publish verification result đúng provider version.
- [ ] Deployment pipeline dùng `can-i-deploy` cùng dữ liệu môi trường và ghi nhận deployment sau khi thành công.
- [ ] Không đánh đồng Pact JSON với OpenAPI document hoặc stub JAR/WireMock mapping do SCC sinh.

## Kết luận

**Tạo pact file** là kết quả của một consumer test có interaction được thực thi; **kiểm tra pact file** là xác nhận artifact mới, đúng cặp participant, đủ request/response/matcher và không bị thiếu hoặc cũ; **quản lý thư mục pact file** là bảo vệ tính cô lập, tính truy vết và version xuyên suốt mỗi build. Chỉ khi các bước đó đạt yêu cầu, việc publish Pact lên Broker mới cung cấp dữ liệu đáng tin cho provider verification và `can-i-deploy`.

Pact JVM, Pact Broker và CI/CD tạo thành một chuỗi bằng chứng: **client consumer hoạt động với mock → artifact phản ánh đúng contract → provider thật xác minh contract → hệ thống quyết định triển khai dựa trên version đang hoạt động**. Một thư mục Pact được quản lý cẩn thận giúp phát hiện thay đổi phá vỡ tích hợp sớm, thay vì tạo cảm giác an toàn giả từ các file JSON tồn tại sẵn.

