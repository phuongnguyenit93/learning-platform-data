# Provider state thiếu, sai tên hoặc chuẩn bị dữ liệu không đúng

Khi xác minh provider bằng Pact, một interaction thường bắt đầu bằng điều kiện nghiệp vụ, ví dụ **“SKU-42 đang được bán”**. Điều kiện này được ghi trong pact bằng phần `given` và được provider test chuẩn bị thông qua state handler. Nếu tên state không khớp, handler không được phát hiện, dữ liệu không được commit hoặc fixture tạo sai trạng thái, provider verification có thể thất bại trước khi kiểm tra đúng hành vi HTTP cần bảo vệ.

Lỗi provider state dễ bị nhầm với lỗi contract. Provider có thể trả 404 vì fixture chưa tạo sản phẩm, dù controller và contract hoàn toàn đúng. Ngược lại, test có thể PASS nhờ dữ liệu còn sót từ lần chạy trước, dù state handler thực tế không làm đúng việc. Vì thế cần điều tra theo từng lớp: **interaction được chọn, state name, handler discovery, dữ liệu đầu vào, persistence boundary và HTTP response**.

Bài thuộc chương **Chẩn đoán sự cố** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract (SCC), từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu, quản lý phiên bản hợp đồng và CI/CD. Nội dung tập trung vào chẩn đoán provider state trong Pact, đồng thời đối chiếu cách chuẩn bị dữ liệu cho generated provider tests của SCC.

**Mục tiêu:** hiểu vòng đời provider state; xử lý lỗi thiếu hoặc sai tên state; kiểm tra handler có được discover và gọi không; xác nhận fixture đã tạo đúng business state mà provider thật nhìn thấy; xử lý tham số, transaction, cache và test song song; và phân loại chính xác lỗi setup với contract mismatch.

## 1. Provider state là tiền điều kiện của một interaction

Trong Pact, consumer mô tả một interaction gồm request, expected response và có thể có một hoặc nhiều provider states. Provider state là lời khai về **điều kiện mà provider phải có trước khi interaction được xác minh**.

Ví dụ checkout cần gọi pricing:

```text
Given: SKU-42 is available
When: POST /v1/quotes with sku=SKU-42 and quantity=2
Then: 201 Created with quoteId, amount and currency
```

Consumer test tạo pact với state name `SKU-42 is available`. Khi provider verifier chạy interaction này, test harness phải chuẩn bị dữ liệu để pricing thực sự có SKU-42 ở trạng thái ACTIVE và giá đúng.

Provider state không phải endpoint production để consumer gọi; không phải lời khẳng định dữ liệu chắc chắn tồn tại; không phải bản ghi tự động được tạo chỉ vì pact có `given`; không phải mock response thay provider implementation; và không phải transaction/database fixture mà Pact tự quản lý.

**Pact chỉ chuyển yêu cầu về trạng thái từ contract sang provider verification.** Provider test code chịu trách nhiệm tạo, kiểm tra và cô lập trạng thái đó.

## 2. Luồng thực thi từ pact đến provider response

```mermaid
flowchart TD
    A[Consumer test defines Given state] --> B[Pact file published]
    B --> C[Provider verifier selects interaction]
    C --> D[Resolve provider state name and parameters]
    D --> E{Matching state handler found?}
    E -->|No| X[State setup error]
    E -->|Yes| F[Run fixture/setup handler]
    F --> G{Expected business state exists?}
    G -->|No| Y[Fixture or persistence error]
    G -->|Yes| H[Send actual HTTP request]
    H --> I[Provider implementation]
    I --> J[Capture status, headers and body]
    J --> K[Compare with pact expectations]
```

Có hai nhóm lỗi lớn:

1. **State setup failure:** không tìm thấy handler, handler sai tên, tham số không hợp lệ, fixture không tạo đúng dữ liệu hoặc setup không hoàn tất.
2. **Interaction verification failure:** state đã được chuẩn bị nhưng provider trả status/header/body không đáp ứng pact.

Không nên sửa matcher hoặc response expectation trước khi xác nhận request thực sự được gửi sau một state setup thành công.

## 3. Tên state phải khớp chính xác

Tên state được ghi trong pact và tên truyền cho annotation `@State` phải khớp theo quy tắc so sánh của Pact verifier. Thực tế, hãy coi chúng là chuỗi chính xác, có phân biệt chữ hoa/chữ thường và khoảng trắng.

Ví dụ consumer khai báo:

```java
.given("SKU-42 is available")
```

Provider handler:

```java
@State("SKU-42 is available")
void sku42IsAvailable() {
    // Chuẩn bị SKU-42 trong test database.
}
```

Các lỗi thường gặp:

| Tên trong pact | Tên handler | Vấn đề |
|---|---|---|
| `SKU-42 is available` | `SKU-42 is available` | Khớp |
| `SKU-42 is available` | `sku-42 is available` | Khác chữ hoa/chữ thường |
| `SKU-42 is available` | `SKU-42 available` | Thiếu từ |
| `SKU-42 is available` | `SKU-42 is available ` | Có khoảng trắng cuối |
| `SKU-42 is active` | `SKU-42 is available` | Hai state name khác nhau |

Tên method Java không nhất thiết phải giống state name. Pact liên kết theo tên trong annotation, không dựa vào method có tên `sku42IsAvailable` hay `prepareSku42`.

### 3.1. Không dùng method name làm nguồn sự thật

Một method tên `sku42IsAvailable` nhưng annotation lại là `@State("SKU-42 exists")` sẽ xử lý state `SKU-42 exists`. Khi pact yêu cầu `SKU-42 is available`, method đó không phải handler phù hợp.

Khi debug, so sánh trực tiếp ba giá trị: state string trong consumer test source; state string thực tế trong pact file mà provider verifier tải; và giá trị string trong annotation `@State`. Đừng chỉ nhìn source consumer nếu pact được publish từ một build cũ.

## 4. Pact được verify có thể không phải pact bạn vừa sửa

Một tình huống gây nhầm lẫn: developer sửa `given("SKU-42 is available")`, chạy consumer test local và thấy đúng; provider CI vẫn báo thiếu handler. Nguyên nhân có thể provider verifier đang tải pact content cũ từ Broker hoặc chọn một branch/version khác.

Kiểm tra consumer application version đã publish pact; pact content/interaction ID mà verifier thực sự tải; Broker selector (deployed, released, branch, tag hoặc version policy); provider branch/version đang verify; build log về pacticipant, pact URL/content và interaction; và consumer test có thực sự chạy rồi publish pact mới không.

**Source code mới không tự cập nhật Broker.** Nếu pact chưa publish, provider verifier không thể nhìn thấy thay đổi state name mới.

### 4.1. Phân biệt lỗi source với lỗi selection

Nếu pact được chọn vẫn chứa tên cũ, lỗi có thể nằm ở publication/selector. Nếu pact đã chứa tên mới nhưng provider test chỉ có handler tên cũ, lỗi nằm ở provider state mapping. Hai trường hợp cần sửa ở hai phía khác nhau.

## 5. Handler không được discover

Ngay cả khi annotation viết đúng tên, verifier vẫn có thể không tìm thấy handler vì method nằm ngoài phạm vi discovery hoặc test runtime thiếu extension/configuration phù hợp.

Các điểm cần kiểm tra:

- Test class có dùng đúng Pact provider verification integration không?
- Pact JUnit 5 extension và provider test dependencies có trong test runtime không?
- Method handler có nằm trong class mà verifier quét không?
- Class có thực sự được JUnit chạy như provider verification test không?
- Annotation import có đúng package/API của Pact JVM version không?
- Method có nằm trong helper class không được verifier nhận diện không?
- Test profile hoặc filter có bỏ qua provider test class không?

Ví dụ cấu trúc phổ biến với Pact JVM JUnit 5:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderVerificationTest {

    @State("SKU-42 is available")
    void sku42IsAvailable() {
        // Gọi fixture service để tạo trạng thái.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là skeleton. Cấu hình Broker, selectors, provider version, target và dependency phải khớp Pact JVM version của dự án. Đừng copy annotation từ một version khác rồi suy ra handler discovery tự động giống nhau.

### 5.1. Handler trong superclass hoặc helper

Việc method được kế thừa hay helper class được đăng ký có được verifier discover hay không phụ thuộc integration/version và cách cấu hình. Khi handler không được tìm thấy, tạm đặt handler trên provider verification test class, chạy riêng interaction liên quan, rồi chuyển helper/refactor từng bước theo cơ chế discovery được version hỗ trợ. Không để helper method thông thường bị nhầm là handler chỉ vì tên của nó giống state.

## 6. Kiểm tra provider name và pacticipant selection

Provider state handler thuộc provider verification context. Nếu test class khai báo provider name khác với provider name trong pact, verifier có thể không chọn pact hoặc không chạy interaction bạn nghĩ đang chạy.

So sánh pact provider name, giá trị trong `@Provider`, pacticipant name trên Broker, selector/provider configuration và environment/branch được dùng khi resolve pact.

Ví dụ pact ghi provider `pricing-service` nhưng test khai báo `@Provider("price-service")`. Tùy cách tải pact, verifier có thể không tìm thấy pact phù hợp hoặc chạy tập interactions khác. Đừng xử lý lỗi selection bằng cách đổi tên state handler.

## 7. Handler được gọi nhưng tham số state không đúng

Provider state có thể mang parameters. Ví dụ consumer không muốn hardcode nhiều state names cho từng SKU:

```java
.given(
    "a product is available",
    Map.of(
        "sku", "SKU-42",
        "unitPrice", 125000
    )
)
```

Provider handler nhận tham số theo cơ chế Pact JVM hỗ trợ:

```java
@State("a product is available")
void productIsAvailable(Map<String, Object> parameters) {
    String sku = (String) parameters.get("sku");
    Number price = (Number) parameters.get("unitPrice");

    if (sku == null || price == null) {
        throw new IllegalArgumentException(
            "State requires sku and unitPrice"
        );
    }

    fixtures.createActiveProduct(sku, price.longValue());
}
```

Chữ ký handler và cách inject state parameters phụ thuộc Pact JVM version. Nếu version đang dùng không hỗ trợ chữ ký này, dùng API callback/state change tương ứng mà integration cung cấp. Không giả định method parameter tự được inject như một Spring bean.

### 7.1. Kiểu JSON không nhất thiết là kiểu Java mong muốn

Parameters trong pact là JSON values. Một giá trị số có thể được deserialize thành Integer, Long, Double hoặc BigDecimal tùy parser/runtime. Không ép thẳng một kiểu cụ thể nếu dữ liệu có thể được parse thành loại Number khác. Kiểm tra null, type và range trước khi chuyển đổi.

### 7.2. Tên parameter cũng cần nhất quán

Pact gửi key `unitPrice` nhưng handler đọc `unit_price` sẽ nhận null. So sánh key trong consumer state parameters, pact content và handler. Dùng một constant/schema convention nếu state được dùng rộng rãi; tránh tự đổi tên key trong provider mà không cập nhật consumer pact.

## 8. State name và state parameters giải quyết hai việc khác nhau

Tên state mô tả **loại điều kiện**; parameters cung cấp **giá trị cụ thể** để tạo điều kiện đó.

```text
State name: a product is available
Parameters:
  sku: SKU-42
  unitPrice: 125000
```

Một state name tốt có thể dùng lại cho nhiều sản phẩm. Không nên tạo các tên gần giống nhau như `SKU-42 available`, `SKU-43 available`, `SKU-44 available` nếu khác biệt chỉ là dữ liệu định danh. Dùng parameters giúp handler có logic thống nhất và dễ mở rộng.

Ngược lại, không gom những điều kiện nghiệp vụ khác nhau vào một state name quá chung. `a product exists` không nói sản phẩm ACTIVE, INACTIVE, hết hàng hay thuộc tenant nào. State cần đủ nghĩa để người đọc hiểu tiền điều kiện mà interaction phụ thuộc.

## 9. Handler chạy nhưng tạo sai trạng thái nghiệp vụ

Một state handler có thể được gọi thành công mà fixture vẫn không đáp ứng điều kiện interaction. Ví dụ state yêu cầu “SKU-42 đang được bán”, nhưng fixture chỉ insert product mà không insert price list. Controller kiểm tra cả product và active price, nên response vẫn là 404 hoặc 409.

Phân tích tiền điều kiện theo domain:

| Điều kiện trong state | Dữ liệu cần chuẩn bị | Kiểm tra sau setup |
|---|---|---|
| SKU tồn tại và ACTIVE | Product record, status ACTIVE | Query product theo SKU |
| Có giá hiện hành | Price list, currency, effective dates | Query giá tại clock test |
| Còn hàng | Inventory/stock record | Available quantity đủ |
| Coupon còn hiệu lực | Coupon, expiry, usage limit | Check thời điểm và số lượt dùng |
| User có quyền | User/role/tenant hoặc test principal | Security context đúng |
| Order đã thanh toán | Order và payment status | Domain state là PAID |

Đừng dùng một fixture “tạo product” rồi mặc định mọi nghiệp vụ liên quan đều sẵn sàng. Ghi rõ dependency graph mà endpoint thực sự đọc.

### 9.1. Assert tiền điều kiện ngay sau setup

Sau khi seed, có thể truy vấn repository hoặc fixture service để xác nhận:

```java
@State("SKU-42 is available")
void sku42IsAvailable() {
    fixtures.resetPricingScenario();
    fixtures.createActiveProduct("SKU-42", 125000, "VND");

    assertThat(productRepository.findBySku("SKU-42"))
        .get()
        .extracting(Product::getStatus)
        .isEqualTo(ProductStatus.ACTIVE);

    assertThat(priceRepository.findCurrentPrice("SKU-42", "VND"))
        .isPresent();
}
```

Ví dụ dùng AssertJ Optional assertions; điều chỉnh theo repository API. Nếu assertion fixture fail, interaction HTTP chưa cần chạy. Điều này giúp phân loại rõ lỗi setup và lỗi response.

## 10. Dữ liệu được seed nhưng HTTP request không nhìn thấy

Lỗi phổ biến với `@SpringBootTest(webEnvironment = RANDOM_PORT)`:

- Pact state handler chạy trong test process.
- Handler ghi dữ liệu trong transaction.
- HTTP request được xử lý ở embedded server thread.
- Transaction chưa commit hoặc connection khác không nhìn thấy.
- Provider trả 404 dù handler vừa tạo record.

Không giả định transaction của JUnit test thread tự bao phủ transaction của HTTP server thread.

### 10.1. Commit setup trước khi verify

Dùng Spring-managed fixture service với transaction kết thúc trước khi handler trả về:

```java
@Component
@Profile("contract-test")
class PricingStateFixtures {

    private final ProductRepository products;
    private final PriceRepository prices;

    PricingStateFixtures(
        ProductRepository products,
        PriceRepository prices
    ) {
        this.products = products;
        this.prices = prices;
    }

    @Transactional
    public void resetAndCreateAvailableSku() {
        prices.deleteBySku("SKU-42");
        products.deleteBySku("SKU-42");

        Product product = new Product(
            "SKU-42",
            ProductStatus.ACTIVE
        );
        products.save(product);

        prices.save(new Price(
            "SKU-42",
            "VND",
            125000L
        ));
        products.flush();
        prices.flush();
    }
}
```

Method được gọi qua Spring bean proxy; khi method trả về bình thường, transaction commit trước khi state handler kết thúc. API repository và entity trong ví dụ chỉ minh họa. Nếu handler và server dùng cùng database nhưng transaction chưa commit, provider có thể không nhìn thấy fixture.

### 10.2. Kiểm tra đúng database và schema

Log connection URL/database/schema ở mức an toàn trong test. Một handler có thể seed H2 trong khi Spring application đang kết nối PostgreSQL Testcontainers, hoặc seed schema `contract_test` trong khi datasource của provider đọc schema khác.

Kiểm tra active Spring profile, DataSource bean được inject, JDBC URL/database/schema, transaction manager, tenant/schema routing, Flyway/Liquibase migration target và read replica/cache nếu ứng dụng dùng. Không in credentials vào logs.

## 11. State bị mất do cache hoặc read model

Một số provider đọc từ cache, Elasticsearch/OpenSearch, Redis hoặc read replica thay vì database vừa được seed. Database query có record nhưng HTTP handler vẫn trả 404.

Kiểm tra đường đọc thật của endpoint:

1. Handler ghi dữ liệu vào source of truth nào?
2. Endpoint query repository/cache/read model nào?
3. Cache key có được invalidate không?
4. Projection/event consumer đã xử lý chưa?
5. Test có cần chờ asynchronous indexing không?
6. Read replica có replication lag không?

Đối với contract verification, ưu tiên fixture có thể chuẩn bị đồng bộ ở boundary cần kiểm tra. Nếu phải chạy asynchronous projection, chờ bằng condition/polling có timeout rõ ràng; không dùng sleep cố định làm cách bảo đảm.

### 11.1. Không mock nhầm dependency đang quyết định state

Nếu test mock repository trả empty list, fixture database dù đã seed cũng không có tác dụng. Kiểm tra Spring bean override, `@MockBean`/`@MockitoBean`, test profile và dependency injection graph để biết provider đang dùng implementation thật hay mock.

## 12. Dữ liệu cũ và cleanup không đầy đủ

Một test có thể PASS trên máy developer vì lần chạy trước để lại SKU-42. Khi chạy CI từ database sạch, test FAIL do handler không seed đủ dữ liệu.

Hoặc ngược lại: handler seed SKU-42 nhưng không xóa quote cũ, unique constraint gây lỗi. Cleanup sai thứ tự có thể để lại child records hoặc xóa dữ liệu của scenario khác.

Chiến lược:

- Reset đúng namespace mà interaction sở hữu.
- Xóa bảng con trước bảng cha theo foreign key.
- Seed lại mọi record cần thiết.
- Assert absent/present/status sau setup.
- Không phụ thuộc test chạy trước.
- Không truncate database dùng chung với tests khác.
- Dùng schema/database riêng cho provider suite nếu có thể.

### 12.1. Idempotent setup

Một state handler nên chạy lại được. Gọi hai lần không được tạo duplicate record, tăng counter ngoài ý muốn hoặc làm state khác đi.

Có thể dùng delete-and-insert trong test DB cô lập, upsert theo test key, hoặc recreate schema/container. Chọn cách phù hợp transaction và foreign-key behavior. Tránh catch rồi bỏ qua lỗi duplicate vì điều đó che fixture drift.

## 13. Test order và chạy song song

Provider verifier có thể chạy nhiều interactions trong cùng một suite. Test runner cũng có thể parallelize test classes hoặc CI workers. Nếu các handlers cùng dùng SKU-42 và cùng reset bảng chung, một test có thể xóa dữ liệu của test khác.

Dấu hiệu: chạy riêng interaction thì PASS; chạy cả suite thì lúc PASS lúc FAIL; log cho thấy state setup của interaction khác xen giữa; duplicate key hoặc missing row xuất hiện ngẫu nhiên.

Giải pháp:

1. Dùng identifiers/namespace riêng theo interaction hoặc worker.
2. Cô lập database/schema/container theo test worker.
3. Tránh static mutable fixtures.
4. Giới hạn parallel execution nếu fixture chưa thread-safe.
5. Cleanup chỉ xóa records thuộc scenario hiện tại.
6. Không chia sẻ queue/cache key giữa interactions nếu có side effects.

Không bật parallel chỉ để tăng tốc khi state handlers còn dùng chung mutable data. Trước hết phải chứng minh isolation.

## 14. State handler không được gọi vì interaction không được chọn

Có thể handler đúng nhưng verifier không chạy interaction tương ứng. Các nguyên nhân: Pact selectors không lấy consumer version/branch chứa interaction mới; provider verification chỉ chạy pacticipant/tag cụ thể; WIP/pending configuration làm thay đổi cách interaction được xử lý; provider name hoặc Broker URL sai; pact chưa publish; interaction bị filter/ignore trong test configuration.

Đừng kết luận handler không được discover nếu logs không cho thấy verifier đã chọn interaction có state đó.

Đọc provider verification output để tìm consumer/provider pacticipants, pact content hoặc URL, interaction description, state names được gửi vào setup, kết quả state setup và số interactions thực sự được verify. Nếu không thấy interaction trong output, điều tra selection trước khi sửa handler.

## 15. Nhiều provider states trong một interaction

Một interaction có thể cần nhiều tiền điều kiện, chẳng hạn:

```text
Given: SKU-42 is available
And: customer has an active account
And: market VND pricing is configured
```

Mỗi state phải được chuẩn bị đúng và độc lập theo cách provider verifier/framework hỗ trợ. Nếu state handlers cùng sửa một bảng hoặc cùng tạo customer, cần đảm bảo chúng không xóa dữ liệu của nhau.

Có thể cân nhắc một state có nghĩa tổng hợp như `checkout can create a quote for SKU-42` nếu các tiền điều kiện chỉ có ý nghĩa khi kết hợp. Nhưng không gom state quá rộng đến mức handler làm nhiều thao tác ẩn và khó biết phần nào hỏng.

### 15.1. Tránh state phụ thuộc thứ tự

Không thiết kế handler B giả định handler A đã được gọi trước nếu thứ tự state setup không được bảo đảm bởi contract/framework. Mỗi handler nên chuẩn bị phần state của mình hoặc dùng một fixture orchestrator idempotent để tạo toàn bộ tiền điều kiện.

## 16. State động và định danh được truyền qua parameters

Với nhiều SKU hoặc account, dùng parameters thay vì hardcode từng state:

```java
@State("an active product exists")
void activeProductExists(Map<String, Object> params) {
    String sku = String.valueOf(params.get("sku"));
    String currency = String.valueOf(params.get("currency"));
    Number amount = (Number) params.get("unitAmount");

    fixtures.createActiveProduct(
        sku,
        amount.longValue(),
        currency
    );
}
```

Kiểm tra đầu vào trước khi ghi: key bắt buộc có tồn tại không; giá trị có đúng kiểu/range không; SKU có nằm trong namespace test không; currency có hợp lệ không; parameter có null/empty không. Không nối parameters trực tiếp vào SQL string. Dùng parameterized queries/repository APIs.

## 17. State chuẩn bị dữ liệu lỗi cũng phải rõ ràng

Các scenarios lỗi cần state khác nhau:

| Interaction | Provider state | Dữ liệu cần có |
|---|---|---|
| SKU không tồn tại | `SKU-404 does not exist` | Không có product, cache cũng không có |
| SKU ngừng bán | `SKU-ARCHIVED is inactive` | Product tồn tại, status INACTIVE |
| Giá hết hiệu lực | `SKU-42 has no current price` | Product active, không có price hiệu lực tại clock test |
| Hết quota | `account has reached its limit` | Account và usage counter đúng ngưỡng |
| Tenant không có quyền | `SKU belongs to another tenant` | Product thuộc tenant B, principal là tenant A |

Không dùng một state “invalid data” chung cho tất cả. Provider có thể trả 404, 409, 422 hoặc 403 tùy tình huống. Contract cần bảo vệ response mà consumer thực sự dựa vào.

### 17.1. Missing record khác record có status invalid

Nếu endpoint trả 404 khi SKU không tồn tại nhưng 409 khi SKU INACTIVE, fixture phải phân biệt hai trạng thái. Xóa record để mô phỏng INACTIVE là sai scenario; giữ record nhưng đổi status mới đúng.

## 18. Clock, timezone và dữ liệu có hiệu lực theo thời gian

State handler có thể tạo coupon, subscription hoặc price list có hiệu lực theo thời gian. Nếu code dùng Instant.now() thật, kết quả có thể đổi theo ngày chạy hoặc timezone của CI.

Inject Clock và dùng fixed instant trong provider test. Sau đó tạo record có effectiveFrom/effectiveTo tương ứng:

```java
@Bean
@Primary
Clock providerContractClock() {
    return Clock.fixed(
        Instant.parse("2026-01-15T10:00:00Z"),
        ZoneOffset.UTC
    );
}
```

Ví dụ cấu hình clock chỉ có tác dụng nếu domain service thực sự sử dụng bean Clock đó. Nếu một thư viện hoặc static utility vẫn gọi system clock, test có thể không được kiểm soát. Kiểm tra tất cả nơi xác định expiration/effective date.

## 19. Provider state trong Pact khác setup của Spring Cloud Contract

Pact và SCC đều cần provider test có trạng thái phù hợp, nhưng cơ chế biểu đạt không giống nhau.

| Nội dung | Pact | Spring Cloud Contract |
|---|---|---|
| Khai báo tiền điều kiện | Consumer interaction có `given` | Provider test setup/base class và contract DSL hooks phù hợp |
| Gọi setup | Provider verifier gọi state handler được discover | Generated test chạy trong provider test context |
| Mã chuẩn bị dữ liệu | Handler như `@State` gọi fixture service | Base class, `@BeforeEach`, `@Sql`, fixture service hoặc contract input hook |
| Mapping tên | State name trong pact khớp annotation | Contract/test group phải gắn đúng fixture/setup |
| Ý nghĩa | Điều kiện trước interaction Pact | Điều kiện để generated provider test có expected behavior |

SCC không tự động gọi Pact `@State` chỉ vì cùng một provider test class có annotation. Có thể tái sử dụng **fixture service** giữa hai framework, nhưng mỗi test engine phải gọi nó bằng cơ chế đúng.

### 19.1. Ví dụ SCC setup

Generated provider tests thường dùng base class được cấu hình cho provider. Ví dụ minh họa:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
public abstract class ContractBase {

    @Autowired
    PricingStateFixtures fixtures;

    @BeforeEach
    void prepareScenario() {
        fixtures.resetBaseline();
    }
}
```

Đây là cách tổ chức phổ biến cho test lifecycle, không phải cú pháp duy nhất. SCC contract DSL còn có cơ chế input/trigger phù hợp để kích hoạt producer behavior trong một số loại contract. Phải kiểm tra plugin/test mode của phiên bản đang dùng. Không sửa generated test source thủ công vì lần generate sau có thể ghi đè.

## 20. Chẩn đoán theo triệu chứng

| Triệu chứng | Nhóm nguyên nhân | Kiểm tra đầu tiên |
|---|---|---|
| Không có state handler cho tên X | State name/discovery | So sánh pact string với `@State` |
| State handler không xuất hiện trong log | Interaction selection hoặc discovery | Kiểm tra pact URL/selectors/test extension |
| Handler chạy nhưng thiếu parameter | State parameter mapping | Kiểm tra keys và JSON value types |
| Handler PASS, provider trả 404 | Fixture/persistence/cache | Query dữ liệu qua cùng datasource/provider path |
| Handler seed record nhưng HTTP không thấy | Transaction chưa commit hoặc sai datasource | Kiểm tra transaction, DB/schema và profile |
| Test chạy riêng PASS, cả suite FAIL | Shared state/parallelism/order | Cô lập identifiers và cleanup |
| Local PASS, CI FAIL | Fixture không deterministic hoặc môi trường khác | So sánh profile, migration, clock, DB |
| SKU có trong DB nhưng provider trả 404 | Cache/read model/tenant filter | Theo dõi read path thực tế |
| State name mới không xuất hiện trong provider logs | Pact cũ hoặc selector sai | Xác nhận pact content được verify |
| Error response khác expected | State sai hoặc provider behavior mismatch | Assert fixture trước HTTP, rồi capture response |

Đừng đổi expected response cho đến khi xác nhận fixture đúng. Đừng sửa fixture nếu verifier chưa gọi handler. Phân loại theo thứ tự giúp tránh biến một lỗi setup thành một thay đổi contract không cần thiết.

## 21. Quy trình điều tra từng bước

Khi provider verification fail do provider state, làm theo thứ tự sau:

1. **Xác nhận interaction:** đọc provider verification output để biết consumer, provider, description và pact content thực sự được chạy.
2. **Đọc state name:** copy chính xác state string và parameters từ pact content.
3. **Tìm handler:** xác nhận `@State` được đặt trên class/method được Pact integration discover.
4. **So khớp chuỗi:** kiểm tra chữ hoa/chữ thường, khoảng trắng, dấu câu và tên parameter.
5. **Xác nhận invocation:** thêm log an toàn hoặc counter trong handler để biết handler đã chạy.
6. **Assert fixture:** query record và kiểm tra status/price/tenant/expiry ngay sau setup.
7. **Xác nhận persistence:** bảo đảm transaction commit trước HTTP request và đúng datasource/schema.
8. **Kiểm tra read path:** cache, replica, mock bean hoặc external dependency có làm provider thấy dữ liệu khác không?
9. **Capture HTTP exchange:** chỉ khi state setup PASS, so request thực và response thực với pact.
10. **Chạy lại interaction độc lập rồi cả suite:** xác nhận test không phụ thuộc thứ tự hoặc state cũ.
11. **Publish evidence đúng version:** nếu dùng Broker, bảo đảm verification result gắn provider version chính xác.

Mỗi bước cần tạo một kết luận có thể quan sát. Tránh thêm nhiều log/patched assumptions cùng lúc khiến không biết thay đổi nào giải quyết lỗi.

## 22. Ví dụ provider verification test với fixture service

Skeleton sau minh họa cách tách state handler khỏi logic seed data:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderVerificationTest {

    @Autowired
    PricingStateFixtures fixtures;

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void sku42IsAvailable() {
        fixtures.resetPricingScenario();
        fixtures.createActiveProduct("SKU-42", 125000, "VND");
        fixtures.assertProductAvailable("SKU-42", "VND");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là skeleton cho Pact JVM JUnit 5; cần cấu hình Broker URL, authentication, selectors, provider version và dependency đúng với release. State handler nên gọi fixture service đã được Spring quản lý để transaction và datasource rõ ràng. Không seed trực tiếp bằng static initializer hoặc constructor test class vì lifecycle và dependency injection có thể không đúng thời điểm.

### 22.1. Fixture service nên có trách nhiệm rõ

Tách các thao tác: `resetPricingScenario` dọn namespace dữ liệu do suite sở hữu; `createActiveProduct` tạo product và giá; `assertProductAvailable` xác nhận provider có thể đọc state; `createInactiveProduct` tạo record tồn tại nhưng ngừng bán; `assertProductAbsent` xác nhận không có record/cached entry cho negative state.

Các method này là ví dụ tên nghiệp vụ, không phải API SCC/Pact. Tổ chức theo domain giúp state handler ngắn, dễ đọc và dễ dùng lại.

## 23. Provider state có thể làm test PASS giả như thế nào?

Những dấu hiệu nguy hiểm:

- Handler không chạy nhưng data cũ còn tồn tại.
- Test dùng mock repository trả response cố định.
- Fixture tạo product nhưng endpoint đọc cache cũ.
- Test không xác nhận SKU/tenant thực tế trong request.
- Mọi interactions dùng chung một fixture rộng, bất kể state khác nhau.
- Test chỉ chạy một interaction, bỏ qua negative states.
- CI filter vô tình loại bỏ Pact provider test.
- Build xanh do pending/WIP policy nhưng verification thực tế vẫn FAIL.

Một verification result PASS chỉ đáng tin khi biết state setup thực sự được thực thi, request đi tới provider implementation cần kiểm tra và response được so sánh với đúng pact content.

### 23.1. Log có ích nhưng không thay assertion

Log “seeded SKU-42” không chứng minh record đã commit hoặc endpoint đọc được. Thêm fixture assertions và ghi test report; tránh log payload hoặc token nhạy cảm. Nếu dùng metrics/counters để biết handler được gọi, reset counter theo interaction/test context.

## 24. Bài tập: điều tra state customer has an active subscription

Pact của `billing-service` chứa interaction:

```text
Given: customer has an active subscription
When: GET /v1/subscriptions/sub-42
Then: 200 with status ACTIVE and renewalDate
```

Provider verification fail 404 ở CI nhưng local PASS.

### 24.1. Các giả thuyết

1. Provider state handler tên `customer has active subscription` thiếu từ `an`.
2. CI tải pact content cũ có state name khác.
3. Handler tạo subscription nhưng quên customer record.
4. Handler seed H2, trong khi provider đọc PostgreSQL container.
5. Transaction chưa commit trước random-port HTTP request.
6. Renewal date dùng system clock và subscription đã hết hạn.
7. Read model chưa được cập nhật hoặc cache vẫn trả miss.
8. Test suite chạy song song và interaction khác xóa sub-42.
9. Consumer selector trong CI đang chọn branch/version khác.
10. Provider test profile vô tình dùng mock repository.

### 24.2. Kế hoạch xác minh

| Bước | Bằng chứng cần thu | Kết luận có thể rút ra |
|---|---|---|
| Đọc pact thực được verify | State name và parameters | Có đúng contract mới không |
| Kiểm tra handler discovery | Log/invocation marker | Handler có được gọi không |
| Assert fixture | Customer/subscription records | Business state đã đúng chưa |
| Kiểm tra datasource | DB/schema/profile | Provider có đọc cùng dữ liệu không |
| Kiểm tra transaction | Commit trước request | HTTP thread có nhìn thấy record không |
| Kiểm tra clock/cache | Effective dates và read path | State có hợp lệ tại thời điểm verify không |
| Chạy riêng và cả suite | Kết quả repeatable | Có race/order dependency không |

Không sửa expected response 404 thành 200 để làm pipeline xanh. Trước hết xác định state setup nào đúng với nghiệp vụ và contract đã được consumer publish.

## 25. Checklist trước khi kết luận provider state đã được sửa

- [ ] Đã đọc đúng pact content/interaction mà provider verifier thực sự chọn.
- [ ] State name trong pact khớp chính xác annotation `@State`.
- [ ] Provider name và pacticipant selection khớp.
- [ ] Handler nằm trong phạm vi discovery của Pact JVM version đang dùng.
- [ ] Provider verification extension/test template thực sự chạy.
- [ ] Parameters trong pact có key và JSON types mà handler mong đợi.
- [ ] Handler kiểm tra null, type, range trước khi tạo fixture.
- [ ] Fixture thể hiện đủ business preconditions, không chỉ tạo một record bề mặt.
- [ ] State setup idempotent và độc lập với thứ tự interactions.
- [ ] Transaction commit trước khi HTTP request được gửi.
- [ ] Provider và fixture dùng cùng datasource, database và schema.
- [ ] Cache/read model/replica được xử lý theo đúng read path.
- [ ] Clock, timezone và effective dates được cố định khi có ảnh hưởng.
- [ ] Parallel tests không xóa/ghi đè state của nhau.
- [ ] Negative states phân biệt absent, inactive, expired và unauthorized.
- [ ] Không mock phần implementation đang cần provider verification bảo vệ.
- [ ] Không nhầm Pact @State với SCC generated-test setup.
- [ ] Generated provider tests của SCC có base fixture/setup riêng phù hợp.
- [ ] Có fixture assertions sau setup và HTTP assertions sau request.
- [ ] Verification result được publish với đúng provider application version.
- [ ] PASS không đến từ interaction bị skip hoặc pending policy che lỗi.
- [ ] Logs/reports không để lộ secrets hoặc dữ liệu cá nhân.
- [ ] Chạy riêng và chạy toàn suite đều cho kết quả ổn định.

**Kết luận:** lỗi provider state thường bắt đầu ở khoảng cách giữa điều kiện consumer mô tả và dữ liệu provider test thực sự chuẩn bị. Hãy xác nhận pact được chọn, khớp state name và parameters, bảo đảm handler được discover, rồi kiểm tra fixture qua cùng datasource/read path mà HTTP request sử dụng. Transaction phải commit, cache và clock phải có kiểm soát, dữ liệu phải cô lập khỏi interactions khác. Khi state setup được chứng minh độc lập trước khi so sánh response, nhóm có thể phân biệt rõ lỗi fixture với contract mismatch và dùng provider verification làm bằng chứng đáng tin cậy trong CI/CD.
