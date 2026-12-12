# Lựa chọn độ rộng của ApplicationContext trong kiểm thử

Khi triển khai Pact provider verification bằng Java/Spring, nhiều nhóm bắt đầu bằng câu hỏi “dùng `@WebMvcTest` hay `@SpringBootTest`?”. Thực tế, câu hỏi đúng hơn là: **phần hành vi nào của provider phải chạy thật để kết quả xác minh hợp đồng có ý nghĩa, và phần nào có thể thay thế bằng test double?**

Một bài test chỉ tải controller có thể nhanh và chính xác khi mục tiêu là xác minh HTTP request mapping, JSON serialization và mã trạng thái. Nhưng nếu provider contract đòi chứng minh service thật phân biệt dữ liệu tồn tại, hết hàng và không có quyền truy cập, việc mock toàn bộ service lại có thể cho kết quả xanh giả. Ở chiều ngược lại, tải cả ứng dụng cùng database, message broker, scheduler và hàng chục HTTP client trong mọi test sẽ khiến vòng phản hồi chậm, dễ phát sinh lỗi môi trường và khó biết một mismatch đến từ API hay từ hạ tầng.

Bài học thuộc chương **Pact với Spring** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Phạm vi là kiểm thử hợp đồng consumer/provider trên Java/Spring bằng Pact JVM và Pact Broker; liên hệ Spring Cloud Contract khi cần. Sau bài, bạn có thể lựa chọn độ rộng của Spring `ApplicationContext` có căn cứ, thiết kế các ví dụ provider verification ở nhiều mức, cô lập dependency, quản lý provider state và phân chia test giữa vòng phát triển nhanh và CI/CD.

## 1. ApplicationContext quyết định những gì được chạy thật

Spring `ApplicationContext` chứa bean và cấu hình tạo nên ứng dụng: controller, service, repository, serializer, filter, security, interceptor, client gọi downstream, cache, datasource và nhiều thành phần khác.

Trong một bài Pact provider verification, verifier cần gửi request mô tả trong pact đến **một target** rồi đối chiếu response. Target có thể là:

- Spring MVC `MockMvc` nhận request không qua socket HTTP thật.
- Một ứng dụng Spring Boot đang nghe tại cổng HTTP thực, ví dụ với `RANDOM_PORT`.
- Một adapter/target chuyên biệt khác theo framework và phiên bản Pact JVM.

Điều quan trọng không phải tên annotation mà là **đường đi request thực sự**.

```mermaid
flowchart LR
    P[Pact verification request] --> T[Verification target]
    T --> C[Spring HTTP controller]
    C --> V[Validation / security / exception mapping]
    V --> S[Application service]
    S --> R[Repository / database]
    S --> D[HTTP downstream / message broker]
    C --> J[JSON response]
    J --> M[Pact matching]
```

Khi chỉ dùng MVC slice, một số mắt xích như service và repository sẽ được thay bằng mock hoặc không có trong context. Khi dùng full application, nhiều mắt xích được tạo thật hơn, nhưng vẫn có thể thay những outbound dependency cần cô lập.

**Quy tắc lựa chọn:** giữ thật **tất cả thành phần tạo ra hành vi giao tiếp mà pact đang muốn bảo vệ**; chỉ thay thế thành phần nằm ngoài ranh giới đó và ghi rõ phần nào chưa được xác minh.

## 2. Bốn mức kiểm thử thường gặp

| Mức | Cách khởi tạo | Thành phần thật chính | Cần lưu ý |
|---|---|---|---|
| Không có Spring context | JUnit + Mockito, tự tạo object | Logic/DTO/mapper được gọi trực tiếp | Không tự chứng minh request mapping, HTTP status, filter hoặc serialization của MVC |
| **MVC slice** | `@WebMvcTest` + `MockMvc` | Controller, MVC infrastructure được chọn, converter và advice/filter trong slice | Service/repository thường được mock; chỉ xác minh ranh giới HTTP và hành vi controller |
| **Full context, MockMvc** | `@SpringBootTest(webEnvironment = MOCK)` + `@AutoConfigureMockMvc` | Phần lớn Spring application beans, web MVC và business layer tùy cấu hình | Không dùng TCP socket; outbound dependencies cần cô lập |
| **Full context, HTTP thật** | `@SpringBootTest(webEnvironment = RANDOM_PORT)` + `HttpTestTarget` | Ứng dụng nhận request qua HTTP port, MVC stack và các bean thật theo cấu hình | Chậm hơn, cần hạ tầng và test data ổn định; vẫn có thể thay downstream |

Mức “không có Spring context” rất hữu ích như unit test, nhưng **không nên gọi nó là provider HTTP contract verification** nếu test hoàn toàn bỏ qua HTTP/MVC layer mà consumer đang tương tác.

Không có một mức duy nhất là “chuẩn”. Với endpoint chỉ làm việc qua một controller mỏng và một service đã được test ở lớp khác, MVC slice có thể đủ cho xác minh hình thức HTTP. Với endpoint có security filter, tenant routing, serialization cấu hình tùy chỉnh hoặc dữ liệu nghiệp vụ phức tạp, full context thường cho bằng chứng đáng tin hơn.

### 2.1. Độ rộng context khác với mức độ trung thực của dependency

Một full `ApplicationContext` không tự động đồng nghĩa với test end-to-end:

- `@SpringBootTest` có thể tải đủ controller/service nhưng vẫn mock repository.
- `@WebMvcTest` có thể chạy validation và exception handler thật nếu chúng thuộc slice.
- Full context với HTTP thật nhưng thay mọi service bằng mock cũng không xác minh nghiệp vụ thật.
- MVC slice có thể dùng security filter, nhưng nếu chủ động vô hiệu hóa filter, không còn bằng chứng về xác thực/ủy quyền.

Hãy mô tả **đường đi thật và đường đi được giả lập**, không chỉ ghi “integration test” hay “unit test”.

## 3. Ma trận chọn độ rộng theo hợp đồng

Một cách ra quyết định là đối chiếu kỳ vọng trong pact với thành phần chịu trách nhiệm tạo ra nó.

| Điều consumer cần ở provider | Thành phần cần kiểm tra | Mức tối thiểu thường phù hợp |
|---|---|---|
| `GET /v1/products/SKU-42` được map đúng | Controller, MVC mappings | MVC slice |
| JSON trả `price` dạng number và `currency` dạng string | Jackson converter, controller response | MVC slice, nếu mapper/config thực tế được nạp |
| Bean Validation trả `400` khi body sai | Binding, validation, exception handler | MVC slice với validation/advice thực |
| Authorization header bị kiểm tra | Security filter chain và auth configuration | MVC slice có security thích hợp hoặc full context |
| Tenant được truyền vào query dữ liệu | Controller, service/repository và tenant filter | Full context với test DB hoặc test bổ sung bắt buộc |
| SKU hết hàng trả `409` | Business service, transaction và fixture | Full context hoặc test nghiệp vụ bổ sung tương đương |
| Response phụ thuộc HTTP downstream | Service và outbound adapter | Full context với fake downstream có quy tắc |
| Behavior phụ thuộc cache hoặc transaction | Cache, service, repository, DB | Full context + dữ liệu test đáng tin |
| Đúng network port, servlet container và real HTTP processing | Boot server/runtime | Full context + random port |
| Chỉ chuyển một DTO thành response model | Mapper/domain logic | Unit test, không cần Pact riêng nếu không có HTTP |

“**Mức tối thiểu**” không có nghĩa chỉ chạy đúng một bài test ở mức đó. Một dự án có thể dùng MVC Pact verification để phát hiện thay đổi wire format nhanh, rồi chạy thêm repository/security/integration tests để bảo vệ phần chưa nằm trong context.

## 4. Một ví dụ xuyên suốt: catalog-service

Giả sử `checkout-service` tiêu thụ endpoint của `catalog-service`:

```http
GET /v1/products/SKU-42 HTTP/1.1
X-Tenant-Id: tenant-a
Accept: application/json
```

Khi sản phẩm tồn tại:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "name": "Wireless Mouse",
  "price": 125000.00,
  "currency": "VND"
}
```

Khi không tồn tại trong tenant:

```http
HTTP/1.1 404 Not Found
```

Một controller minh họa:

```java
@RestController
@RequestMapping("/v1/products")
class ProductController {

    private final ProductQuery query;

    ProductController(ProductQuery query) {
        this.query = query;
    }

    @GetMapping("/{sku}")
    ResponseEntity<ProductDto> find(
            @PathVariable String sku,
            @RequestHeader("X-Tenant-Id") String tenantId) {

        return query.find(tenantId, sku)
            .map(product -> ResponseEntity.ok(product))
            .orElseGet(() ->
                ResponseEntity.status(HttpStatus.NOT_FOUND).build()
            );
    }
}

interface ProductQuery {
    Optional<ProductDto> find(String tenantId, String sku);
}

record ProductDto(
    String sku,
    String name,
    BigDecimal price,
    String currency
) {}
```

Ở đây có hai ranh giới cần phân biệt:

- **Wire contract:** request path/header và response status/JSON. Controller cùng MVC infrastructure có thể chứng minh điều này khi `ProductQuery` được thay bằng dữ liệu giả có chủ đích.
- **Business contract:** query thật có lọc theo tenant đúng không; sản phẩm ngừng bán/hết hàng có được phân loại chính xác không. Nếu mock `ProductQuery`, những hành vi này **chưa được kiểm tra**.

Không nên lựa chọn annotation trước khi trả lời nhóm cần bằng chứng ở ranh giới nào.

## 5. MVC slice: `@WebMvcTest` với Pact `MockMvcTestTarget`

Một MVC slice chỉ tải nhóm bean phục vụ MVC được Spring Boot chọn. Nó thường phù hợp khi mục tiêu là kiểm tra:

- Controller mapping, method và path.
- `@RequestHeader`, `@PathVariable`, `@RequestParam`, binding và validation.
- `ResponseEntity`, HTTP status và JSON converter.
- `@ControllerAdvice`/exception mapping có trong slice.
- Security filters **nếu** được cấu hình và thực thi trong bài test.

Service/repository thông thường không tự được tải đầy đủ, do đó test cần cung cấp mock hoặc bean thay thế.

### 5.1. Mẫu cấu hình MVC slice

Ví dụ theo dòng Spring có `@MockitoBean` (Spring Framework 6.2+), Pact JVM JUnit 5 và phần tích hợp Spring MVC tương thích:

```java
@Provider("catalog-service")
@PactFolder("pacts")
@WebMvcTest(ProductController.class)
class CatalogMvcPactVerificationTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    ProductQuery productQuery;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new MockMvcTestTarget(mockMvc)
        );
    }

    @State("SKU-42 exists in tenant-a")
    void productExists() {
        given(
            productQuery.find("tenant-a", "SKU-42")
        ).willReturn(Optional.of(new ProductDto(
            "SKU-42",
            "Wireless Mouse",
            new BigDecimal("125000.00"),
            "VND"
        )));
    }

    @State("SKU-MISSING is absent from tenant-a")
    void productMissing() {
        given(
            productQuery.find("tenant-a", "SKU-MISSING")
        ).willReturn(Optional.empty());
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Các imports và test dependencies được lược bỏ để làm rõ trách nhiệm. `@PactFolder("pacts")` là ví dụ nguồn pact cục bộ; dự án thực có thể dùng `@PactBroker` và selectors phù hợp. Tên class `MockMvcTestTarget` và vị trí package/target API cần đối chiếu phiên bản Pact JVM được ghim.

**Lưu ý phiên bản Spring:** `@MockitoBean` thuộc Spring Test hiện đại. Với các phiên bản Spring Boot cũ, có thể gặp `@MockBean`; annotation này đã được đánh dấu deprecated ở một số dòng mới. Không trộn ví dụ ở tài liệu “latest” với dependencies của dự án. Hãy xem version Spring Boot/Spring Framework thực tế và chọn annotation đúng.

### 5.2. Test này chứng minh được điều gì?

Đối với state “SKU-42 exists”:

1. Verifier gửi `GET /v1/products/SKU-42` với `X-Tenant-Id` đến `MockMvc`.
2. Spring MVC thực hiện request mapping, binding header/path.
3. `ProductController` gọi mock `ProductQuery`.
4. Mock trả `ProductDto` do state handler đã chuẩn bị.
5. Jackson converter của slice tạo JSON response.
6. Pact so khớp HTTP status, headers và body với pact.

Nếu controller đổi path hoặc serialize `price` thành một chuỗi không đúng hợp đồng, test có khả năng phát hiện. Nếu query production thực sự bỏ lọc tenant, test trên **không phát hiện được**, vì `ProductQuery` đã bị mock.

### 5.3. Những gì có thể thiếu trong MVC slice

Tùy cấu hình, các phần sau có thể không được tải tự động:

- Custom `ObjectMapper` bean hay Jackson module nằm trong một configuration ngoài slice.
- `@Service` thực hiện mapping/validation nghiệp vụ.
- Security chain hoặc authentication provider thuộc cấu hình rộng hơn.
- Interceptor, filter hay argument resolver nằm ngoài phạm vi scan slice.
- Cache, DB, transaction và external client.

Đừng mặc định “`@WebMvcTest` cũng chạy y hệt production trừ database”. Hãy quan sát bean thực được tạo và những customization được import. Khi một converter quan trọng bị thiếu, có thể dùng `@Import` hoặc cấu hình slice phù hợp — nhưng phải tránh tạo một cấu hình **khác production về ngữ nghĩa** chỉ để test chạy.

## 6. Full context với MockMvc: `@SpringBootTest` và `@AutoConfigureMockMvc`

Khi cần kiểm tra controller cùng application service, config Jackson, security và bean wiring, nhưng không cần mở TCP port, có thể dùng:

```java
@Provider("catalog-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@ActiveProfiles("contract-test")
class CatalogFullContextMockMvcPactTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    CatalogContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new MockMvcTestTarget(mockMvc)
        );
    }

    @State("SKU-42 exists in tenant-a")
    void productExists() {
        fixtures.upsertActiveProduct(
            "tenant-a", "SKU-42"
        );
    }

    @State("SKU-MISSING is absent from tenant-a")
    void productMissing() {
        fixtures.deleteProduct(
            "tenant-a", "SKU-MISSING"
        );
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là khung thiết kế, không phải một test hoàn chỉnh có thể copy vào mọi dự án. Cần có `CatalogContractFixtures`, database/profile test và Pact dependencies tương ứng.

Điểm khác so với MVC slice:

- Spring Boot nạp **phần lớn bean ứng dụng** theo auto-configuration và profile.
- Controller có thể gọi service và repository **thật**.
- State handler chuẩn bị dữ liệu trong test datasource để logic thật đọc được.
- MockMvc vận hành Spring MVC thông qua test infrastructure, không đi qua một server socket thật.

Nếu DB là H2 nhưng production là PostgreSQL, test có thể vẫn bỏ lọt lỗi SQL dialect. Tùy yêu cầu tương thích, dùng Testcontainers hoặc DB tương đương production cho những luồng phụ thuộc query/transaction.

### 6.1. Khi không dùng socket thật là đủ

Nếu sự khác biệt ở HTTP adapter/tầng servlet container không ảnh hưởng hợp đồng, MockMvc với full context có thể cho bằng chứng tốt mà không phải mở server port. Những vấn đề cấu hình mạng/TLS/proxy, servlet container behavior, deployment packaging và một số filter thực tế cần mức kiểm tra khác khi quan trọng.

### 6.2. Những gì vẫn có thể làm sai test

Một `@SpringBootTest` không tự bảo đảm test đáng tin nếu:

- `@ActiveProfiles("contract-test")` vô tình tắt validation hoặc filter cần kiểm tra.
- Application service bị thay bằng một mock trả DTO đúng với pact.
- Fixture không commit dữ liệu mà request cần.
- Repository bị fake nhưng hành vi query là phần consumer phụ thuộc.
- Test dùng HTTP client serialization khác ứng dụng triển khai.
- Pact đang lấy từ nhánh/consumer version khác với build cần verify.

Chỉ nhìn thấy “full context” trong annotation là chưa đủ.

## 7. Full context qua HTTP thật: `RANDOM_PORT` và `HttpTestTarget`

Khi muốn verifier dùng network stack thật, khởi động provider trên port ngẫu nhiên:

```java
@Provider("catalog-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
class CatalogHttpPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    CatalogContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 exists in tenant-a")
    void productExists() {
        fixtures.upsertActiveProduct(
            "tenant-a", "SKU-42"
        );
    }

    @State("SKU-MISSING is absent from tenant-a")
    void productMissing() {
        fixtures.deleteProduct(
            "tenant-a", "SKU-MISSING"
        );
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`HttpTestTarget` và `MockMvcTestTarget` **không tương đương**: cái thứ nhất gửi HTTP thực đến cổng của server, cái thứ hai thực hiện request bằng MockMvc test layer. Các annotation `@LocalServerPort`, `@SpringBootTest`, Pact JUnit extension và target constructor phải khớp phiên bản libraries của dự án.

### 7.1. Khi nào nên chọn real HTTP?

Ưu tiên khi hợp đồng hoặc triển khai phụ thuộc vào:

- Behavior của servlet container hoặc HTTP runtime.
- Security filters, forwarding headers, session/cookie, HTTP status hoặc content negotiation theo stack thực.
- Cấu hình server, port hoặc context path.
- Integration giữa controller, service, repository và các adapter quan trọng.
- Mong muốn verification chạy gần với cách ứng dụng sẽ được deploy.

Không cần ép **mọi** interaction qua HTTP thật nếu hàng nghìn interaction làm test tốn thời gian mà phần lớn chỉ khác JSON example. Hãy phân chia test theo mục tiêu và rủi ro.

### 7.2. Cạm bẫy transaction ở provider state

Provider state handler có thể ghi DB trong transaction của test thread, còn HTTP request thật được xử lý ở thread khác/transaction khác:

```text
@State handler
  └─ transaction chưa commit
       └─ Pact gửi HTTP đến localhost:<random-port>
            └─ server thread/query riêng
                 └─ không nhìn thấy dữ liệu chưa commit
```

Dẫn đến expected `200` nhưng actual `404` mặc dù handler đã gọi `save(...)`.

Giải pháp thường là fixture service có transaction riêng **được commit xong** trước lúc verifier gửi request; đừng dựa vào `@Transactional` ở test class để rollback và đồng thời kỳ vọng server request khác thread thấy dữ liệu chưa commit. Nếu cần rollback, phải có chiến lược reset/cleanup phù hợp sau mỗi interaction.

## 8. Khi nào cần kiểm thử không có ApplicationContext?

Một unit test không có Spring context có lợi cho các quy tắc không cần HTTP:

```java
@Test
void calculatesPriceForTwoItems() {
    PriceCalculator calculator = new PriceCalculator();

    BigDecimal total = calculator.total(
        new BigDecimal("125000"),
        2
    );

    assertEquals(
        0,
        new BigDecimal("250000")
            .compareTo(total)
    );
}
```

Test này bảo vệ phép tính và chạy rất nhanh. Nhưng không biết controller dùng `GET` hay `POST`, Jackson có serialize `price` thành number không, lỗi `404` được map thế nào.

**Không tạo một Pact provider verification “giả” bằng cách tự gọi method của controller và so một DTO với expected JSON** rồi tuyên bố đã xác minh HTTP contract. Nếu dự án có adapter kiểm thử Pact phù hợp với message-based interaction, đó là trường hợp khác và cần được mô tả đúng loại contract.

### 8.1. Phía consumer có cần Spring context không?

Pact consumer test thường có thể dựng HTTP client production adapter với base URL từ Pact mock server **mà không cần khởi động Spring context**:

```java
@Test
@PactTestFor(pactMethod = "getProduct")
void consumerCallsProvider(MockServer server) {
    RestClient restClient = RestClient.builder()
        .baseUrl(server.getUrl())
        .build();

    ProductApi api = new ProductApi(restClient);

    ProductView view = api.getProduct(
        "SKU-42", "tenant-a"
    );

    assertEquals("SKU-42", view.sku());
}
```

Đây là khung minh họa; cần định nghĩa `@Pact` interaction và các DTO/adapter. Cách làm nhanh nhưng phải giữ converter/interceptor quan trọng giống production. Nếu bean HTTP client được cấu hình phức tạp bằng Spring (auth, tenant, tracing, custom Jackson), có thể cần test context hẹp hoặc một test dùng application configuration thật để không bỏ sót request headers.

Độ rộng context cho **consumer test** và cho **provider verification** có thể khác nhau vì mục tiêu của hai phía khác nhau.

## 9. Chọn mức context theo thành phần phụ thuộc

Khi quyết định thay một collaborator trong Spring, hãy hỏi: nếu nó sai, **Pact này có phát hiện được hành vi mà consumer thực sự phụ thuộc không?**

### 9.1. HTTP inbound layer nên thường chạy thật

Với provider HTTP Pact, nên giữ:

- Controller/request mapping.
- Request parsing, validation và response serialization có liên quan.
- Exception handlers tạo status và error body consumer dựa vào.
- Security/authorization khi là một phần của contract.
- Service thật nếu nó quyết định code/field nghiệp vụ trong response.

Mock chính controller hoặc một service trung tâm đang quyết định status/body có thể biến verification thành “kiểm tra mock trả đúng những gì mock được lập trình để trả”.

### 9.2. Outbound integration có thể được cô lập

Những thành phần thường có thể thay trong provider verification:

- HTTP client gọi third-party không thuộc provider contract.
- Email/SMS gateway.
- Publish message đến hệ thống khác khi interaction chỉ kiểm tra HTTP response.
- External tax/rate provider không ổn định, nếu kết quả được fake một cách có chủ đích.
- System clock để kiểm tra thời gian hết hạn.
- Message broker khi tương tác contract hiện tại không xác minh thông điệp được publish.

Ví dụ provider `catalog-service` gọi `ExchangeRatesClient` để đổi tiền. Có thể fake client này để trả tỷ giá xác định, nhưng vẫn chạy **catalog service thật** với quy tắc tính giá và controller thật. Nếu contract còn cam kết rằng một event sẽ được publish, cần test event contract riêng; không thể chỉ assert HTTP response rồi kết luận event đúng.

### 9.3. Đừng mock phía sau quá gần ranh giới

Sai lầm:

```java
@MockitoBean
ProductQuery productQuery;

// Trong mọi @State:
given(productQuery.find(anyString(), anyString()))
    .willReturn(Optional.of(
        new ProductDto(
            "SKU-42", "Wireless Mouse",
            new BigDecimal("125000.00"), "VND"
        )
    ));
```

Mock quá rộng bằng `anyString()` làm test pass ngay cả khi provider không kiểm tra tenant. Nếu consumer phụ thuộc tenant isolation, đây là vùng mù nghiêm trọng.

Cải thiện: chỉ mock external repository khi phạm vi **chỉ là HTTP/controller contract**, dùng arguments chính xác; hoặc chạy service/query thật trên test DB để kiểm tra tenant filtering. Đừng lựa chọn mock chỉ để giảm lỗi setup mà không ghi nhận đánh đổi.

## 10. Security và filter là yếu tố quyết định độ rộng

Một endpoint có thể trả `200` trong `@WebMvcTest` nhưng `401` trong application thật vì filter chain không được nạp như production.

Các trường hợp thường gặp:

| Trường hợp | Rủi ro nếu slice thiếu cấu hình |
|---|---|
| `Authorization` bearer token | Bỏ qua authentication hoặc reject mọi request |
| `X-Tenant-Id` từ security context | Tenant nhận giá trị mặc định sai |
| Custom `OncePerRequestFilter` | Thiếu header validation/tracing |
| `@PreAuthorize` trên service | Service bị mock nên không chạy method security |
| Content-type/custom converter | JSON khác production |
| Controller advice cấu hình riêng | Error status/body khác |

### 10.1. `@AutoConfigureMockMvc(addFilters = false)` không phải cách sửa mặc định

Trong một số test, người viết đặt:

```java
@AutoConfigureMockMvc(addFilters = false)
```

để Pact verification qua khi bị `401`. Nhưng việc tắt mọi filter sẽ loại bỏ cả authentication/authorization và logic HTTP quan trọng. Nếu auth là một phần của contract, test có thể xanh giả.

Cách xử lý có căn cứ:

1. Xác định filter nào thực sự gây `401`.
2. Quyết định interaction yêu cầu auth hợp lệ hay thuộc trường hợp `401`.
3. Cung cấp test credentials/identity không nhạy cảm hoặc security test configuration phản ánh quy tắc cần xác minh.
4. Giữ các filter cần thiết, thay external identity provider nếu thích hợp.
5. Nếu cố ý bỏ filter trong slice vì phạm vi không bao gồm security, phải có test khác cho security contract và ghi nhận ranh giới.

Không đưa access token production vào pact file hay CI logs.

### 10.2. Các tầng auth cần được phân biệt

- Authentication: ai là người gọi?
- Authorization: có quyền với tài nguyên này không?
- Tenant isolation: có đang đọc đúng tenant không?

Pact với một header cố định `X-Tenant-Id` chưa chứng minh được provider kiểm tra tenant đúng nếu service bị mock. Các tương tác security chuyên biệt hoặc integration tests cần thiết khi consumer phụ thuộc hành vi này.

## 11. ObjectMapper, validation và error handler trong context

Nhiều lỗi hợp đồng xuất hiện do cách Spring MVC chuyển đổi dữ liệu, không phải business service.

### 11.1. Jackson có thể khác giữa slice và full context

Giả sử response DTO:

```java
record PriceDto(
    BigDecimal amount,
    String currency
) {}
```

Một configuration có thể định dạng `amount` thành string, đổi naming strategy thành `snake_case` hoặc bỏ null properties. Nếu slice không nạp customization đó, Pact verification có thể cho kết quả khác production.

Khi quyết định dùng `@WebMvcTest`:

- Kiểm tra ObjectMapper/HTTP message converters thực tế trong slice.
- Import configuration liên quan khi cần.
- Tránh tạo một ObjectMapper chỉ dành cho test với khác biệt nghiệp vụ.
- Nếu serialization là rủi ro lớn, dùng full context hoặc test integration cho phần này.

### 11.2. Bean Validation cần được kích hoạt đúng

Controller:

```java
@PostMapping("/v1/orders")
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    // xử lý lệnh tạo đơn
}
```

Nếu `CreateOrderRequest` có ràng buộc `@Min(1)` cho quantity, một Pact interaction gửi `quantity=0` có thể kỳ vọng `400`. `@WebMvcTest` có thể kiểm tra binding và validation nếu validation infrastructure được cấu hình đúng.

Nhưng nếu quy tắc là “sản phẩm đã hết hàng” nằm trong service/repository thật, việc mock service trả đúng error DTO sẽ không chứng minh logic phát hiện hết hàng. Cần full context hoặc service-level integration test bổ sung.

### 11.3. Error handler tạo hợp đồng dữ liệu lỗi

`@RestControllerAdvice` hoặc `@ExceptionHandler` có thể quyết định:

```json
{
  "code": "ITEM_NOT_FOUND",
  "message": "Product SKU-42 was not found"
}
```

Nếu consumer dùng `code` để chọn fallback, advice phải nằm trong ranh giới test. Đừng bắt controller mock trả sẵn JSON lỗi rồi bỏ qua exception handler thật. Với MVC slice, có thể dùng `@Import(ApiErrorHandler.class)` nếu component này không tự được include theo cấu hình dự án.

## 12. Provider state phải phù hợp với phạm vi context

Provider state là tiền điều kiện được Pact verification thiết lập trước khi gửi request. Cách chuẩn bị state phải tương ứng với thứ gì đã được thay thế.

| Mức context | Provider state chuẩn bị ở đâu? | Rủi ro |
|---|---|---|
| MVC slice với mocked service | Mockito stubbing theo tham số interaction | Không kiểm tra database/business query thật |
| Full context + fake downstream | Test fixture trong DB, fake outbound response | Bỏ lọt lỗi của downstream thật, nhưng bảo vệ service provider |
| Full context + test DB | Seed/update/delete bản ghi và quan hệ | Cần transaction/cleanup/isolation chuẩn |
| Full context + real HTTP | Fixture commit trước HTTP request | Transaction test thread khác server thread |

Ví dụ state với MVC slice:

```java
@State("SKU-42 exists in tenant-a")
void productExists() {
    given(
        productQuery.find("tenant-a", "SKU-42")
    ).willReturn(Optional.of(new ProductDto(
        "SKU-42",
        "Wireless Mouse",
        new BigDecimal("125000.00"),
        "VND"
    )));
}
```

Ví dụ state với DB test:

```java
@State("SKU-42 exists in tenant-a")
void productExists() {
    fixtures.upsertActiveProduct(
        "tenant-a", "SKU-42"
    );
}
```

Hai handler dùng **cùng tên state** nhưng khác cách setup vì độ rộng context khác. Trong provider thật, state handler không nên trả trực tiếp HTTP response; nó chỉ chuẩn bị điều kiện.

### 12.1. Khi data không tồn tại

Một state “SKU-MISSING is absent” cần chủ động đảm bảo bản ghi không có ở tenant đích; không chỉ chọn một ID có vẻ lạ và hy vọng DB chưa chứa. Với full context có cache hoặc search index, phải xử lý cả cache. Với MVC slice mock service, stubbing `Optional.empty()` chỉ xác minh controller map empty result thành `404`, **không chứng minh query thật trả empty đúng cách**.

### 12.2. Khi dữ liệu không hợp lệ

Phân biệt:

- Request invalid, ví dụ `quantity=0`: controller validation/MVC có thể đủ để tạo `400`.
- Entity có thật nhưng không cho phép thao tác, ví dụ `DISCONTINUED`: cần service/domain logic thật nếu đây là điều provider contract muốn chứng minh.
- Dữ liệu hỏng trong persistence hoặc downstream: cần test tái tạo lỗi phù hợp, không nhất thiết thuộc pact HTTP của consumer.

## 13. Vấn đề context caching và tốc độ chạy test

Spring Test có thể cache `ApplicationContext` giữa các test có cấu hình tương đương. Điều đó giúp giảm chi phí tạo bean, nhưng không bảo đảm test data và mock state được reset đúng.

Những yếu tố có thể làm nhiều context phải được khởi tạo:

- Các class dùng `@SpringBootTest` khác profile/property.
- `@WebMvcTest` chọn những controllers khác nhau.
- Bộ `@MockitoBean`/`@MockBean` khác nhau.
- `@Import`/custom test config khác nhau.
- `@DirtiesContext` buộc context bị loại khỏi cache.
- Context hierarchy và dynamic properties khác nhau.

Một suite có vài trăm tests nhưng nhiều context variants có thể rất chậm. Để kiểm soát:

1. Nhóm test theo phạm vi và profile thống nhất.
2. Không thêm mock bean tùy tiện chỉ vì một test.
3. Dùng `@DirtiesContext` khi thực sự cần reset context, không coi nó là biện pháp dọn fixture mặc định.
4. Reset dữ liệu và mock interaction bằng lifecycle phù hợp.
5. Tránh phụ thuộc vào thứ tự test hoặc shared mutable state.

### 13.1. Context cache không phải database isolation

Hai test dùng lại cùng ApplicationContext vẫn có thể chia sẻ database rows, Redis keys hoặc static state. Context cache là tối ưu khởi tạo bean; **không thay thế transaction, fixture reset và môi trường cô lập**.

Với Mockito mocks trong Spring Test, lifecycle reset tùy annotation/configuration. Dù framework có reset mocks giữa các test, provider state vẫn phải tạo stubbing của đúng interaction; đừng dựa vào kết quả còn sót.

## 14. So sánh tính trung thực và chi phí

Không cần gán số mili-giây cố định, vì thời gian phụ thuộc dự án, máy và cache. Nhưng có xu hướng:

| Tiêu chí | Unit/no context | MVC slice | Full MockMvc | Full real HTTP |
|---|---|---|---|---|
| Tốc độ phản hồi | Thường nhanh nhất | Nhanh | Chậm hơn | Thường chậm nhất |
| Độ ổn định nếu fixture đơn giản | Cao | Cao | Tùy DB/dependencies | Tùy DB/network/test setup |
| Spring MVC mapping/conversion | Không | Có | Có | Có |
| Service/business logic thật | Nếu tạo trực tiếp | Thường không | Có nếu không mock | Có nếu không mock |
| Repository/transaction thật | Không mặc định | Không mặc định | Có thể | Có thể |
| Servlet/network behavior | Không | Không socket | Không socket | Có |
| Mức độ cách ly từ bên ngoài | Cao | Cao | Cần thiết kế | Cần thiết kế |
| Bằng chứng về whole-provider behavior | Rất hạn chế | Tùy mục tiêu | Khá rộng | Rộng nhất trong các mức này |

“Rộng nhất” vẫn **không có nghĩa toàn hệ thống E2E** nếu upstream/messaging/cloud được fake. Với Pact provider verification, thường chỉ nên tạo mức rộng đủ để chứng minh contract, rồi bổ sung ít integration/E2E tests có chủ đích cho rủi ro khác.

## 15. Một chiến lược thực tế theo tầng

Một hệ thống có thể phân bố test như sau:

```mermaid
flowchart TD
    A[Unit tests: domain, validation, mapping] --> B[Fast Pact verification: MVC slice]
    B --> C[Full-context verification: critical interactions]
    C --> D[End-to-end smoke: selected workflows]
    E[Pact Broker compatibility gate] --> F[Deploy decision]
    B --> E
    C --> E
```

Tuy nhiên, lưu ý **không thể tùy tiện thay một bước provider verification bằng test riêng không publish kết quả**. Nếu dự án dùng Pact Broker để ra quyết định deploy, kết quả provider verification cần được publish từ đúng build/version và phải đáp ứng các pact liên quan. Unit/integration/E2E tests bổ sung mang lại sự tự tin nhưng không tự sinh ra verification record trên Broker.

Một bố trí có thể là:

- **Pull request nhanh:** consumer pact tests, provider MVC slice verification cho các interaction thuần HTTP, unit tests và một tập integration tests quan trọng.
- **Build provider chính thức:** verification đầy đủ cho pact selectors đang hỗ trợ; full-context tests cho business/security endpoints có rủi ro.
- **Trước deploy:** dùng `can-i-deploy` cùng metadata version/environment khi Pact Broker workflow hỗ trợ.
- **Sau deploy:** record deployment đúng version; giám sát các tương tác thật và chọn một số smoke tests.

Không lấy mô tả “slice verification pass” làm lý do bỏ toàn bộ integration test của service/domain logic.

## 16. Điều chỉnh phạm vi theo những mismatch điển hình

### Tình huống A: MVC slice xanh, production trả 401

Nguyên nhân có thể là test bỏ qua Spring Security filter hoặc identity provider. Hành động:

1. Xác định auth có thuộc giao tiếp mà consumer cần hay không.
2. Nếu có, mở rộng cấu hình slice để chạy đúng filter và test credentials, hoặc chuyển sang full context.
3. Thêm interaction cho `401`/`403` nếu consumer thực sự xử lý các nhánh đó.
4. Không đổi pact `200` thành `401` chỉ vì test profile chưa cấu hình auth.

### Tình huống B: MVC slice xanh, production trả sai currency

Một mock `ProductQuery` trả sẵn `VND` nhưng service thật đang convert sai sang `USD`. Đây là **vùng mù do mock quá sâu**. Có thể chuyển verification kịch bản currency sang full context với service thật và test rates gateway, hoặc thêm integration test service bắt buộc.

### Tình huống C: Full real HTTP trả 404 dù fixture vừa insert row

Có thể state handler ghi dữ liệu trong transaction chưa commit, HTTP server thread chưa nhìn thấy. Cần làm fixture commit trước request, đảm bảo provider trỏ đúng DB/tenant và cache đã được reset. Không sửa pact expectation thành `404`.

### Tình huống D: `@WebMvcTest` lỗi “No qualifying bean”

Controller cần `ProductQuery` nhưng slice không nạp bean này. Nếu mục đích là controller contract, cung cấp `@MockitoBean ProductQuery` hoặc test configuration thay thế phù hợp. Nếu mục đích là end-to-end business logic, dùng phạm vi rộng hơn thay vì mock toàn bộ graph bằng hàng chục bean giả.

### Tình huống E: Full context không khởi động vì thiếu Kafka/Redis

Trước khi mở rộng toàn bộ context, tự hỏi pact này có cần Kafka/Redis thật không. Nếu không, có thể dùng test profile/fake outbound bean và Testcontainers cho phần dữ liệu quan trọng; **không** vô hiệu hóa những logic trực tiếp tạo response contract.

### Tình huống F: Chỉ đổi `@WebMvcTest` thành `@SpringBootTest` nhưng vẫn xanh sai

Nếu vẫn dùng `@MockitoBean ProductQuery`, việc mở rộng context không làm query thật được kiểm tra. Hãy nhìn **đồ thị bean được mock**, không chỉ annotation ở class.

## 17. Spring Cloud Contract và độ rộng context

Spring Cloud Contract Verifier có thể sinh JUnit provider tests từ Groovy/YAML contract. Tùy cách cấu hình, generated test sử dụng base class Spring test để thiết lập môi trường; Stub Runner lại cấp HTTP stub cho consumer.

Dù công cụ khác Pact, quyết định context vẫn tương tự:

- **MVC slice:** nhanh, xác minh routing/HTTP serialization qua MockMvc khi generated test và base class hỗ trợ.
- **Full context:** xác minh service/provider behavior sâu hơn với fixture.
- **Real HTTP:** dùng khi generated test target, test environment và rủi ro cần đi qua server thực.

Không mặc định Spring Cloud Contract generated test “tự chạy full ứng dụng” hay mọi bản plugin có cùng annotation setup. Cần đọc generated tests và reference docs **theo đúng phiên bản SCC đang ghim**.

### 17.1. Phân biệt stub consumer với provider verification

Consumer test chạy với Stub Runner có thể xanh dù provider business service thực sự sai: stub phục vụ response đã sinh, không gọi provider thật. Provider verifier mới là nơi kiểm tra contract tương ứng với hành vi provider.

Tương tự, Pact consumer test dùng mock server không chứng minh provider Spring đang trả đúng response. Vì vậy độ rộng context là quyết định đặc biệt quan trọng ở **provider side**, nơi HTTP behavior thực tế phải được xác minh.

## 18. Bài thực hành: chọn context cho bốn hợp đồng

Một provider `booking-service` có:

- `GET /v1/bookings/{id}`: đọc booking và serialize JSON.
- `POST /v1/bookings`: kiểm tra body, tạo booking trong database, gửi email.
- `POST /v1/bookings/{id}/confirm`: kiểm tra trạng thái và quyền owner.
- `GET /v1/rates`: gọi rate service ngoài, trả dữ liệu đã normalize.

Consumer `trip-ui` cần:

1. `GET` trả `200` với `bookingId`, `status` và `total.amount` đúng kiểu.
2. `POST` với missing `guestName` trả `400` và `code=INVALID_GUEST`.
3. Confirm booking của user khác trả `403`, không để lộ dữ liệu.
4. `GET /v1/rates` trả `currency=VND` và rate tính đúng theo quy tắc của booking-service.

Hãy chọn mức context cho từng interaction và giải thích:

- Controller, advice, validation, security filter và service nào phải chạy thật?
- Repository cần test DB hay có thể fake?
- Email gateway có thuộc response contract hay nên thay bằng test double?
- Có nên tắt security filter trong `@WebMvcTest` để giải quyết `403`?
- Rate service có thể được fake ở tầng outbound mà vẫn kiểm tra công thức normalize thật không?
- Với HTTP real port, provider state phải commit dữ liệu lúc nào?
- Nếu MVC slice và full context cho hai kết quả khác nhau, phần dependency nào khiến khác biệt?
- Kết quả nào được publish làm provider verification trên Pact Broker, và còn cần kiểm tra loại test nào khác?

**Hướng giải quyết tham khảo:**

| Interaction | Lựa chọn có căn cứ | Phần không nên thay |
|---|---|---|
| GET booking JSON | MVC slice nếu chỉ bảo vệ HTTP shape; full context nếu query/tenant quan trọng | Converter và controller |
| Invalid guestName `400` | MVC slice + validation/advice thật | Validation/error mapping |
| Confirm khác owner `403` | Full context hoặc slice có security/authorization thật, kèm test service | Chính sách owner/tenant |
| Rates normalize | Full context + fake external rate service | Logic normalize/serialize của provider |

Ở case tạo booking, email gateway có thể được fake để tránh gửi email thật; nếu hợp đồng cũng bao gồm phát message/email, cần test tương tác outbound riêng. Không chỉ lấy tốc độ làm tiêu chí.

## 19. Checklist quyết định độ rộng ApplicationContext

- [ ] Đã ghi rõ consumer cần những điều kiện request/response nào.
- [ ] Đã phân biệt mục tiêu của consumer pact test và provider verification.
- [ ] Đã biết trong test target là MockMvc hay real HTTP port.
- [ ] Đã xác định controller, validation, converter và advice có chạy thật không.
- [ ] Đã quyết định có cần logic service, repository, transaction và tenant filtering thật không.
- [ ] Đã ghi rõ collaborator nào bị mock/fake và phần nào vì thế chưa được xác minh.
- [ ] Đã tránh mock chính hành vi đang được dùng làm bằng chứng hợp đồng.
- [ ] Đã đánh giá security filter, authentication/authorization và header nghiệp vụ.
- [ ] Đã kiểm tra ObjectMapper và custom MVC configuration giữa slice/full context.
- [ ] Đã chọn `@WebMvcTest` khi phạm vi chỉ là web boundary và có các test bổ sung cần thiết.
- [ ] Đã dùng full context khi kết quả phụ thuộc business service, dữ liệu hay cấu hình toàn ứng dụng.
- [ ] Đã chọn real HTTP khi thực sự cần kiểm tra server runtime/network behavior.
- [ ] Đã thiết kế provider states đúng với cách làm giả hoặc chạy thật các dependencies.
- [ ] Đã bảo đảm fixture được commit, cô lập và có cleanup thích hợp.
- [ ] Đã kiểm soát context caching, mock lifecycle, test profiles và rủi ro chạy song song.
- [ ] Đã đối chiếu Pact JVM/Spring Boot/SCC version khi dùng test annotations và target APIs.
- [ ] Đã chạy các test ở mức rộng phù hợp trước khi publish verification result.
- [ ] Đã kiểm tra tính tương thích theo consumer/provider application versions trong Pact Broker.

**Độ rộng ApplicationContext là quyết định về độ tin cậy của bằng chứng, không phải cuộc thi xem ai khởi động nhiều bean hơn.** Một MVC slice đủ trung thực sẽ bắt nhanh lỗi HTTP contract; một full context được cô lập đúng cách sẽ bảo vệ những quy tắc nghiệp vụ và wiring mà slice không nhìn thấy. Chọn mức nhỏ nhất **vẫn chạy thật hành vi consumer phụ thuộc**, kết hợp các lớp test bổ sung và publish verification đúng phiên bản, là cách dùng Pact với Spring hiệu quả trong CI/CD.
