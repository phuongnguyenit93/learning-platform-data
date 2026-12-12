# Chuẩn bị dữ liệu nghiệp vụ cho kiểm thử sinh tự động

Trong Spring Cloud Contract (SCC), một file contract có thể sinh ra kiểm thử provider tự động. Nhưng **mã kiểm thử được sinh không tự tạo ra trạng thái nghiệp vụ cần thiết**. Nếu contract mô tả “SKU-42 đang được bán, số lượng hai sản phẩm có giá 250.000 VND”, provider phải có sản phẩm, bảng giá, trạng thái hiệu lực và những dữ liệu liên quan ngay khi test thực thi. Nếu dữ liệu thiếu hoặc thay đổi ngẫu nhiên, generated test có thể thất bại dù HTTP controller đúng, hoặc vượt qua một cách tình cờ nhờ dữ liệu còn sót lại.

Bài học này nằm trong chương **Sinh kiểm thử provider**, thuộc module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: thực hành kiểm thử hợp đồng trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract, từ tương tác consumer đến xác minh provider, cô lập dữ liệu, quản lý phiên bản và CI/CD. Trọng tâm là **thiết kế, tạo, cô lập và dọn trạng thái nghiệp vụ cho từng interaction do SCC sinh**, thay vì chỉ viết một file Groovy/YAML và hy vọng test tự chạy ổn định.

Sau bài học, bạn có thể giải thích dữ liệu nào thuộc request, dữ liệu nào phải được thiết lập trước trong provider, triển khai test fixture trong Spring Boot, xử lý test với database thật/giả lập, thời gian và định danh động, đánh giá những tình huống thành công/lỗi, và liên kết dữ liệu kiểm thử với bằng chứng trên pipeline.

**Nguyên tắc:** test hợp đồng phải tái hiện được cùng **điều kiện trước** và cùng **hành vi quan sát được** qua nhiều lần chạy; không phụ thuộc dữ liệu production, thứ tự thực thi test hay state còn sót từ lần chạy trước.

## 1. Generated test kiểm tra điều gì, không chuẩn bị điều gì?

Một hợp đồng HTTP thường mô tả:

- **Request**: method, path, query, headers, body.
- **Expected response**: status, headers, body, matching rules.
- **Business condition**: điều kiện khiến provider trả response như kỳ vọng.

SCC dùng contract DSL để tạo generated tests và stub mappings. Generated provider test gửi request và assert response theo contract. Nó **không mặc nhiên** biết phải chèn bao nhiêu record vào bảng `products`, giá lấy từ đâu, khách hàng có quyền gì, mã khuyến mại có hiệu lực hay clock đang là ngày nào.

Sơ đồ:

```mermaid
flowchart LR
    C[Contract source: request + response] --> G[SCC sinh provider test]
    F[Fixture / business precondition] --> S[Spring provider test context]
    G --> S
    S --> API[HTTP handler / domain logic]
    API --> DB[(Test database)]
    API --> R[Actual response]
    G --> V[Expected response]
    R --> A{Assert}
    V --> A
    A --> E[Evidence PASS / FAIL]
```

Nếu fixture sai, kết quả FAIL có thể bắt nguồn từ trạng thái kiểm thử thay vì thay đổi không tương thích trong hợp đồng. Nếu fixture quá “dễ dãi” (mock thẳng controller hoặc trả dữ liệu theo request mà bỏ qua nghiệp vụ), PASS có thể không phản ánh provider thật.

### 1.1. Ba lớp cần phân biệt

| Lớp | Ví dụ | Trách nhiệm |
|---|---|---|
| **Contract expectation** | `POST /v1/quotes` trả 201 cùng `amount` dạng number | Xác định giao tiếp consumer cần |
| **Business fixture** | `SKU-42` đang hoạt động, giá mỗi đơn vị 125.000 VND | Tạo trạng thái cho nhánh nghiệp vụ |
| **Verification harness** | Spring context, REST Assured, database test, clock, stubs | Chạy interaction với implementation và assert |

Không đưa fixture database nội bộ vào contract chỉ vì test phải tạo fixture. Consumer cần biết hành vi bên ngoài, không nhất thiết biết provider có ba bảng hay một cache.

## 2. Một ví dụ xuyên suốt: tạo báo giá

Giả sử service `pricing-service` cung cấp:

```http
POST /v1/quotes
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
```

Response mong đợi khi hợp lệ:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "quoteId": "Q-CONTRACT-42",
  "amount": 250000,
  "currency": "VND"
}
```

Để provider có thể trả kết quả này, giả định nghiệp vụ:

1. `SKU-42` tồn tại.
2. SKU có trạng thái `ACTIVE` và bán được.
3. Đơn giá hiện hành là `125000` VND.
4. `quantity=2` được chấp nhận.
5. Không có giảm giá/thuế ngoài phạm vi bài tập làm đổi tổng tiền.
6. Kết quả có định dạng JSON, status và content type đúng hợp đồng.
7. `quoteId` có thể cố định trong test nếu domain/test harness bảo đảm, hoặc được kiểm tra bằng matcher nếu thực tế sinh động.

Một fixture duy nhất chứa `SKU-42` nhưng không có giá có thể khiến service trả lỗi. Một record bảng giá `140000` khiến expected `amount=250000` fail. Đây là **sự phụ thuộc vào trạng thái nghiệp vụ**, không phải một vấn đề matcher thuần túy.

## 3. Thiết kế dữ liệu từ kịch bản, không từ cấu trúc bảng

Bắt đầu bằng danh sách interaction mà consumer thực sự dùng. Từ mỗi interaction suy ra những tiền điều kiện tối thiểu cần tạo.

| Kịch bản | Request | Trạng thái provider trước test | Expected response |
|---|---|---|---|
| SKU hợp lệ | `SKU-42`, quantity 2 | Product active, price 125000 VND | 201, amount 250000 |
| SKU không tồn tại | `SKU-404`, quantity 1 | Không có product tương ứng | 404, `SKU_NOT_FOUND` |
| SKU ngừng bán | `SKU-ARCHIVED`, quantity 1 | Product tồn tại nhưng inactive | 409 hoặc mã đã thỏa thuận |
| Quantity không hợp lệ | `SKU-42`, quantity 0 | Validation xử lý trước hoặc không cần lookup | 400, `INVALID_QUANTITY` |
| Thiếu quyền | Header/token không hợp lệ | Security policy/test principal đã biết | 401 hoặc 403 theo contract |
| Mã giảm giá hết hạn | `SKU-42` và coupon cũ | Coupon có expiration trước clock test | Lỗi/amount theo quy tắc |
| Kho không đủ | SKU có stock 1, request quantity 2 | Inventory chỉ cho phép 1 | 409/422 theo contract |

Status 409/422 trong bảng chỉ là ví dụ: **status và error code chính xác phải theo thỏa thuận API**, không tự chọn khác với implementation. Một request không hợp lệ do validation thường **không cần** seed record sai trong database; request body và trạng thái trước test là hai khái niệm khác nhau.

### 3.1. Chỉ seed dữ liệu cần cho hành vi

Một contract cho báo giá thường không cần cả database customer/order/payment production. Seed càng nhiều dữ liệu ngẫu nhiên, test càng khó hiểu và khó dọn. Chuẩn bị đúng số record cần thiết và ghi rõ:

- Dữ liệu nào phải **có mặt**.
- Dữ liệu nào phải **không tồn tại**.
- Dữ liệu nào phải **ở trạng thái cụ thể**.
- Dữ liệu nào cần clock, auth principal hoặc cấu hình cụ thể.
- Dữ liệu nào là output động và chỉ cần matching rule.

## 4. Hợp đồng SCC mẫu cho trạng thái thành công

Ví dụ Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout requests a quote for an active SKU"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            quoteId: "Q-CONTRACT-42",
            amount: 250000,
            currency: "VND"
        )
    }
}
```

Contract này nêu request và expected response. Điều kiện “SKU-42 đang được bán với giá 125000 VND” được thể hiện bằng **fixture của provider test**, không có nghĩa SCC tự suy ra từ `description`.

Đoạn Groovy là ví dụ minh họa theo DSL phổ biến; cần điều chỉnh matcher, test mode và các API plugin theo SCC version dự án đã pin. Nếu response id thực tế là UUID không cố định, không nên ép production logic phải trả `Q-CONTRACT-42`; hãy dùng response matcher phù hợp hoặc một id generator được kiểm soát trong test.

### 4.1. Vì sao không viết toàn bộ business fixture vào response?

Response chỉ chứa thông tin consumer quan sát/tiêu thụ. Nếu provider dùng dữ liệu nội bộ về kho, tax rule hoặc customer segment để tính quote, không buộc consumer phụ thuộc tên bảng, cột, hay công thức repository. Contract kiểm tra **hành vi bên ngoài**; fixture bảo đảm **đầu vào nội bộ** để tái hiện hành vi đó.

## 5. Nơi gắn bước chuẩn bị dữ liệu vào generated provider tests

Với SCC, generated tests thường kế thừa một **base test class** do provider chỉ định. Đây là nơi thích hợp để cài đặt test target, fixture setup và một số test-specific collaborators. Các cách tổ chức thường gặp:

- `@BeforeEach` trong base class chạy trước generated test theo JUnit 5.
- Một Spring bean/test fixture service chứa logic reset/seed; base class gọi bean đó.
- Spring Test `@Sql` hoặc test configuration khi phù hợp với generated test lifecycle.
- Database migrations/Testcontainers khởi tạo schema trước khi fixtures chạy.
- Base class mapping riêng cho các nhóm contract có fixture khác nhau.

Ví dụ base class cho **REST Assured với HTTP target thật**:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class ContractBase {

    @LocalServerPort
    protected int port;

    @Autowired
    protected PricingContractFixtures fixtures;

    @BeforeEach
    void prepareContractEnvironment() {
        fixtures.resetBaseline();
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

Đây là skeleton: cần imports, component injection và SCC `testMode`/generator configuration tương ứng. Trong dự án dùng MockMvc, cách thiết lập target khác; không cấu hình REST Assured HTTP target rồi kỳ vọng generated tests kiểu MockMvc tự sử dụng.

REST Assured ở ví dụ thay đổi global static state; **không chạy song song các tests dùng port khác nhau khi chia sẻ static configuration**. Chọn request specification riêng hoặc giới hạn parallel execution nếu test harness chưa thread-safe.

### 5.1. Base class phải gắn đúng generated tests

Đảm bảo SCC plugin configuration chỉ tới `ContractBase`, generated tests kế thừa đúng class và test runner là JUnit version phù hợp. Không sửa file Java được sinh thủ công; lần generate sau có thể ghi đè. Nếu có nhiều provider controllers hoặc groups, dùng cơ chế base class mappings của SCC release tương ứng thay vì một base class chứa hàng chục nhánh theo tên contract.

## 6. Dùng fixture service để tạo trạng thái có thể lặp lại

Giả sử test database có ba bảng đơn giản:

```text
products(sku PK, status)
prices(sku FK, currency, unit_amount)
quotes(quote_id PK, sku FK, amount, currency)
```

Có thể tạo bean fixture chỉ kích hoạt trong `contract-test` profile:

```java
@Component
@Profile("contract-test")
public class PricingContractFixtures {

    private final JdbcTemplate jdbc;

    public PricingContractFixtures(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void resetBaseline() {
        // Xóa theo khóa dữ liệu kiểm thử đã dành riêng,
        // tôn trọng thứ tự FK: bảng con trước bảng cha.
        jdbc.update(
            "DELETE FROM quotes WHERE quote_id = ?",
            "Q-CONTRACT-42"
        );
        jdbc.update(
            "DELETE FROM prices WHERE sku IN (?, ?)",
            "SKU-42", "SKU-ARCHIVED"
        );
        jdbc.update(
            "DELETE FROM products WHERE sku IN (?, ?)",
            "SKU-42", "SKU-ARCHIVED"
        );

        jdbc.update(
            "INSERT INTO products (sku, status) VALUES (?, ?)",
            "SKU-42", "ACTIVE"
        );
        jdbc.update(
            "INSERT INTO prices (sku, currency, unit_amount) " +
                "VALUES (?, ?, ?)",
            "SKU-42", "VND", 125000L
        );
        jdbc.update(
            "INSERT INTO products (sku, status) VALUES (?, ?)",
            "SKU-ARCHIVED", "INACTIVE"
        );
    }
}
```

Code minh họa một schema giả định. Khi áp dụng, điều chỉnh SQL theo migrations thực tế, các bảng con còn lại, unique constraints và idempotency behavior. Chỉ chạy bean này với **test database được cô lập**; tuyệt đối không dùng profile này để xóa dữ liệu production.

Chú ý ba điểm:

1. **Deterministic**: seed lại cho kết quả giống nhau.
2. **Idempotent**: gọi nhiều lần không tạo duplicate records.
3. **Committed before request**: transaction của `resetBaseline()` phải hoàn tất trước khi generated test gửi HTTP request, nhất là với random-port server ở thread/transaction khác.

### 6.1. Tách baseline và scenario-specific fixture

`resetBaseline()` có thể tạo product/price phổ biến. Kịch bản riêng nên có helper:

```java
@Transactional
public void makeProductUnavailable(String sku) {
    jdbc.update(
        "UPDATE products SET status = ? WHERE sku = ?",
        "INACTIVE", sku
    );
}
```

Không nên để `@BeforeEach` ngẫu nhiên tạo mọi trạng thái mâu thuẫn (vừa ACTIVE vừa INACTIVE). Chọn chiến lược **baseline nhỏ + override theo kịch bản**, hoặc **mỗi nhóm contract có base class/fixture riêng**.

## 7. Gắn contract với đúng scenario mà không sửa generated source

Một dự án có contract `valid-sku.groovy` và `archived-sku.groovy`. Cần đảm bảo:

- `valid-sku` chạy khi `SKU-42` ACTIVE.
- `archived-sku` chạy khi `SKU-ARCHIVED` INACTIVE.
- `missing-sku` chạy khi `SKU-404` vắng mặt.
- Mọi scenario bắt đầu từ trạng thái có thể lặp lại.

Hai cách tổ chức hợp lý:

**Cách A — mỗi test dùng baseline đủ giàu.** Seed nhiều record nhưng **không mâu thuẫn**: SKU-42 ACTIVE, SKU-ARCHIVED INACTIVE, SKU-404 tuyệt đối không có. Khi đó generated tests đều có thể chạy độc lập sau `resetBaseline()`.

**Cách B — chia base class theo nhóm contract.** Contract cùng kịch bản dùng base class hoặc mapping fixture phù hợp, tránh seed quá nhiều dữ liệu cho các nhóm lớn. Cần dùng configuration hỗ trợ bởi SCC version dự án, không suy tên generated test class để reflection rồi làm logic dễ gãy.

### 7.1. Không dựa vào thứ tự generated tests

Không giả định test tạo quote phải chạy trước test đọc quote; Maven Surefire/JUnit có thể đổi thứ tự, chạy lại riêng một test hoặc chạy song song. Mỗi test phải tự thiết lập tiền điều kiện hoặc dùng fixture có isolation bảo đảm.

Một anti-pattern:

```text
Test A tạo order -> Test B dựa vào order Test A
```

Mẫu đúng:

```text
BeforeEach -> seed order cần thiết -> Test B -> cleanup/reset
```

## 8. Tạo trường hợp không tồn tại một cách chắc chắn

Với `GET /v1/products/SKU-404` hoặc request báo giá cho `SKU-404`, kỳ vọng 404 chỉ có giá trị nếu sản phẩm đó thực sự **không hiện diện** trong provider test database.

Cần kiểm soát cả:

- Bảng chính chứa entity.
- Cache hoặc search index có thể chứa dữ liệu cũ.
- Dữ liệu được khôi phục tự động từ migrations/seed scripts.
- Stubs downstream trả về product dù bảng local trống.
- Parallel test tạo lại cùng SKU.

Ví dụ precondition assertion:

```java
public void assertSkuAbsent(String sku) {
    Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM products WHERE sku = ?",
        Integer.class,
        sku
    );

    if (count == null || count != 0) {
        throw new IllegalStateException(
            "Expected test SKU absent: " + sku
        );
    }
}
```

Precondition assertion giúp phát hiện lỗi setup ngay, thay vì chỉ thấy unexpected 201/500 ở generated test.

### 8.1. Không dùng “random SKU chắc chắn chưa tồn tại” khi không cần

Một UUID ngẫu nhiên có xác suất đụng rất thấp nhưng làm log/fixture khó tái hiện. Trong một test DB cô lập, dùng SKU cố định `SKU-404` và xóa/khẳng định vắng mặt rõ ràng thường dễ debug hơn. Với parallel workers, dùng namespace riêng cho từng worker/build thay vì chia sẻ cùng SKU.

## 9. Chuẩn bị dữ liệu không hợp lệ: phân biệt request với state

Hai tình huống thường bị gộp:

**Request không hợp lệ:** `quantity=0`, thiếu `sku`, JSON sai, type sai. Đây là dữ liệu gửi qua HTTP; provider validation phải tạo 400 hoặc response đã định. Nhiều trường hợp không cần seed entity đặc biệt.

**State nghiệp vụ không cho phép:** product tồn tại nhưng INACTIVE; coupon hết hạn; quota không đủ; order đã thanh toán. Request có thể hoàn toàn đúng về JSON nhưng provider trả 409/422 theo business rule.

Ví dụ contract cho quantity bằng 0:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Reject a quote with invalid quantity"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 0
        )
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "INVALID_QUANTITY"
        )
    }
}
```

Nếu implementation gọi database trước validation, dữ liệu fixture có thể vẫn ảnh hưởng behavior. Test nên phát hiện thứ tự xử lý sai nếu đó là một phần quy tắc nghiệp vụ đã thống nhất.

### 9.1. Khi status lỗi phải được hợp đồng hóa

Đừng viết “4xx bất kỳ” nếu consumer phân nhánh dựa trên 400, 404 hay 409. Contract nên mô tả status, error code và các trường mà consumer thật sự đọc; tránh khóa chi tiết lỗi nội bộ như stack trace hoặc generated request ID không được consumer dùng.

## 10. Transaction của fixture và transaction của HTTP request

Đây là lỗi rất hay gặp trong `@SpringBootTest(RANDOM_PORT)`:

- JUnit test chạy trên một thread/transaction.
- Provider HTTP request được xử lý trong web server thread khác.
- Seed data trong test được tạo nhưng **chưa commit**.
- HTTP handler không nhìn thấy record do transaction isolation.
- Generated test bất ngờ nhận 404.

Vì vậy, không mặc định `@Transactional` trên test class sẽ làm mọi dữ liệu fixture được server nhìn thấy và rollback sạch sau test. Đặc biệt, transaction ở test thread khác transaction xử lý HTTP.

### 10.1. Mẫu an toàn hơn

- Fixture service được Spring bean gọi qua proxy transactional.
- `resetBaseline()` hoàn thành và **commit trước khi** gửi HTTP request.
- Dữ liệu nằm trong test DB riêng.
- Cleanup bằng explicit truncate/delete có kiểm soát hoặc recreate schema/container.
- Mỗi test hoặc test class có namespace riêng nếu chạy song song.

Nếu dùng MockMvc trong cùng test context, transaction semantics có thể khác, nhưng vẫn phải kiểm tra theo test mode thực tế thay vì áp dụng quy tắc của random-port HTTP một cách máy móc.

### 10.2. Không dùng rollback như cơ chế dọn duy nhất

Nếu request tạo quote bằng một transaction khác, rollback transaction của test thread không chắc xóa quote vừa được provider ghi. Cần thiết kế cleanup theo khóa test hoặc reset schema/container. Nếu không, lần chạy sau có thể va unique constraint với `Q-CONTRACT-42`.

## 11. Chọn in-memory database hay Testcontainers

| Lựa chọn | Điểm mạnh | Giới hạn | Phù hợp |
|---|---|---|---|
| In-memory DB như H2 | Nhanh, setup đơn giản | SQL dialect, constraints, isolation và extensions có thể khác production | Fixture nhỏ, logic đơn giản |
| Testcontainers với engine thật | Gần production về database behavior | Khởi động chậm hơn, cần container runtime | Query/constraint/transaction quan trọng |
| Shared integration database | Có thể gần infra thật | Dễ nhiễm state, race, khó cô lập | Hạn chế; cần namespace rất chặt |
| Mock repository | Rất nhanh, dễ điều khiển | Không kiểm chứng JPA/SQL/migrations | Contract ở controller/service boundary rõ ràng |

Nếu provider behavior phụ thuộc unique constraints, JSON column, enum type, SQL function hoặc isolation level đặc thù PostgreSQL, Testcontainers với PostgreSQL thường tạo bằng chứng có ích hơn H2.

Đừng gắn Testcontainers vào mọi unit test nếu không cần; chỉ tạo context/database cho provider contract suite. Không có lựa chọn duy nhất cho mọi dự án.

### 11.1. Schema phải được tạo như production

Nếu dùng Flyway hoặc Liquibase, áp dụng migrations trong test context. Tránh một schema SQL “rút gọn” đã khác production đến mức generated tests PASS nhờ thiếu constraint hoặc default. Fixture phải dựa trên schema thực tế mà provider sẽ chạy.

## 12. Điều khiển clock để test promotion, expiration và SLA

Ví dụ coupon `SAVE10` hợp lệ từ 08:00 đến 18:00 UTC. Nếu test dùng `Instant.now()` thật, kết quả có thể thay đổi sau giờ hết hạn, theo timezone CI agent hoặc qua thời điểm midnight.

Nên inject `java.time.Clock` vào domain service thay vì gọi thời gian hệ thống trực tiếp:

```java
@Service
public class PromotionService {
    private final Clock clock;

    public PromotionService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

Trong Spring test configuration:

```java
@TestConfiguration
public class ContractClockConfiguration {

    @Bean
    @Primary
    Clock contractClock() {
        return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

Import test configuration theo cách phù hợp context (ví dụ `@Import(ContractClockConfiguration.class)` trên base class). Nếu application có nhiều clock beans, qualifier/primary nên rõ ràng.

### 12.1. Khi nào cần nhiều thời điểm?

Có thể chia fixture/test context:

- Coupon active tại 10:00.
- Coupon expired tại 20:00.
- Quote not yet valid tại 07:00.

Mỗi scenario phải xác định clock, không để một test đổi global static clock và ảnh hưởng test khác. Nếu dùng mutable clock, reset trong `@BeforeEach` và cô lập khi chạy song song.

## 13. UUID, sequence và dữ liệu có giá trị thay đổi

Provider có thể tự tạo `quoteId`, `createdAt` hoặc trace id. Không cần luôn bắt provider trả một chuỗi cố định. Hai chiến lược:

1. **Stable generator trong test** nếu hợp đồng thực sự yêu cầu value cụ thể và generator được inject dễ kiểm soát.
2. **Matcher/regex/type assertion** nếu consumer chỉ phụ thuộc định dạng, không cần exact value.

Ví dụ hướng ý tưởng cho response field trong SCC Groovy DSL:

```groovy
body(
    quoteId: $(consumer(regex('Q-[A-Z0-9-]+')),
               producer('Q-CONTRACT-42')),
    amount: 250000,
    currency: "VND"
)
```

Đây là đoạn minh họa matching DSL; kiểm tra consumer/producer-side value semantics và cú pháp exact theo SCC version. **Không ép dynamic value vào exact assertion** khi điều đó biến contract thành bài kiểm tra implementation detail, nhưng cũng không dùng regex quá rộng che format mà consumer cần.

### 13.1. Giá trị ngẫu nhiên phải tái hiện được khi lỗi

Nếu business rule cần random data, ghi seed hoặc giữ generator deterministic trong test. Khi CI fail, developer phải biết record/request nào đã dẫn tới failure. “Chạy lại tự nhiên xanh” là dấu hiệu cần điều tra tính quyết định của fixture.

## 14. Dữ liệu tham chiếu: currency, tax, product catalog và feature flags

Báo giá thường phụ thuộc nhiều hơn product và price:

- Currency scale và round mode.
- Tax/VAT rule theo thị trường.
- Customer tier.
- Price list theo ngày.
- Promotion eligibility.
- Stock availability hoặc warehouse.
- Feature flags quyết định thuật toán báo giá.

Nếu contract expected `amount=250000`, fixture phải cố định những tham số thực sự làm ra con số đó. Một file test-only `application-contract-test.yml` hoặc test properties có thể dùng để giữ feature flags/defaults, nhưng dữ liệu nghiệp vụ nên được seed hoặc mock ở đúng boundary.

### 14.1. Tránh “ma thuật” của default

Ví dụ provider lấy currency mặc định từ locale máy chạy test. Local developer nhận VND, CI agent nhận USD. Hợp đồng có thể fail bất định. Cần request hoặc test profile xác định rõ currency/market. Không dựa vào timezone, locale, random port hoặc host environment mặc định khi chúng ảnh hưởng expected response.

## 15. Mock external dependencies nhưng đừng mock phần đang verify

Provider pricing có thể gọi `inventory-service` để biết SKU còn hàng. Trong contract test pricing, có thể dùng WireMock/fake inventory:

- Trả `available=true` cho SKU-42.
- Trả `available=false` cho SKU-ARCHIVED.
- Ghi rõ response fake là test dependency, không phải provider response.
- Dùng mock server ở port/URL test riêng.

Nhưng nếu thay toàn bộ `QuoteController` bằng mock và trả JSON cứng, generated provider test chỉ kiểm tra mock, không kiểm tra implementation mà contract định bảo vệ.

### 15.1. Tách boundary rõ

| Boundary | Có nên dùng thật? | Ghi chú |
|---|---|---|
| HTTP controller/serialization của pricing | Thường nên giữ thật | Đây là provider contract boundary |
| Pricing domain service | Tùy scope, ưu tiên thật nếu behavior ảnh hưởng response | Mock nhiều quá có thể che rule sai |
| External inventory API | Có thể stub | Test của inventory được bảo vệ bởi contract riêng |
| Payment gateway bên ngoài | Nên fake khi không phải scope | Tránh side effects |
| Pricing test database | Test DB riêng hoặc Testcontainers | Cần seed/cleanup |

Mức độ integration của provider verification phải được nêu rõ trong báo cáo, không gọi mọi setup là end-to-end.

## 16. Security, identity và multi-tenancy là trạng thái nghiệp vụ

Một contract cho tenant A có thể cần:

- Token/test principal có quyền đọc báo giá.
- Product thuộc tenant A.
- Header `X-Tenant-Id: tenant-a`.
- Không đọc được product tenant B.
- Scope/role cụ thể.

Nếu test bỏ security filter ở test profile, generated tests vẫn có thể kiểm tra response shape nhưng không bảo đảm auth behavior. Nếu consumer phụ thuộc 401/403 hoặc tenant isolation, phải có các interaction/test bổ sung bảo vệ hành vi đó.

Không dùng token production hoặc dữ liệu người dùng thật trong fixtures. Chọn test identities tổng hợp, ít quyền, hết hạn/clock kiểm soát được và lưu secret trong test environment/CI secret store nếu cần.

### 16.1. Negative tenant fixture

Tạo cùng một SKU riêng theo tenant hoặc tạo SKU chỉ tồn tại tenant B rồi gọi với token tenant A. Kỳ vọng có thể là 404 (ẩn sự tồn tại) hoặc 403 (chặn quyền) theo API contract. Dữ liệu phải giúp phân biệt lỗi isolation với một 404 do SKU thực sự không tồn tại.

## 17. Cô lập test và chạy song song

Generated tests có thể bị chạy theo thứ tự khác nhau hoặc Maven/Gradle chạy song song. Những điểm dễ va chạm:

- Cùng `SKU-42` bị test khác update status.
- Cùng `Q-CONTRACT-42` bị unique constraint khi test trước còn record.
- Một `@BeforeEach` xóa dữ liệu của test khác đang chạy.
- Global REST Assured port bị thay.
- Fixed time hoặc feature flag bị đổi trong shared Spring context.
- Kafka/RabbitMQ queue chung còn message từ test khác.

Chiến lược cô lập:

1. Test DB/container riêng theo build hoặc module.
2. Fixture namespace riêng theo test worker nếu parallel.
3. Tránh static mutable state.
4. Cleanup idempotent và chỉ xóa keys test sở hữu.
5. Tắt parallel trong suite chưa hỗ trợ isolation, không cần tắt mọi suite khác.
6. Không đọc/ghi production database.

**Quan trọng:** `resetBaseline()` ở ví dụ dùng khóa cố định. Nó phù hợp khi các generated tests có execution **tuần tự** hoặc có database isolation riêng. Nếu nhiều tests cùng DB chạy song song, cần thiết kế namespace/transaction boundaries khác.

## 18. Cô lập cho message contract và hệ thống bất đồng bộ

SCC cũng có thể sinh tests/stubs cho message interactions theo module/version và cấu hình phù hợp. Khi provider phát event sau khi xử lý quote, fixture có thể cần:

- Product/price đủ cho service phát event.
- Outbox state rỗng trước test.
- Fake messaging target hoặc test message collector.
- Clock và event id deterministic/matcher.
- Correlation id để nhận diện message đúng test.
- Timeout/polling có giới hạn thay vì `Thread.sleep` đoán chừng.

Một message contract test thường kiểm tra **payload/headers** do producer phát theo input/state. Nó không tự chứng minh Kafka topic ACL, partition ordering, RabbitMQ routing hoặc DLQ production. Cần transport integration tests riêng cho các thuộc tính đó.

### 18.1. Clean outbox và tránh message nhiễm

Nếu test A phát event và test B vẫn đọc được event A, response assertion có thể PASS nhầm. Dùng queue/topic test riêng, correlation id duy nhất, cleanup/outbox isolation, hoặc test binder được cấu hình chính xác.

## 19. Fixture data trong Pact khác SCC ở đâu?

Pact provider verification thường khai báo provider state như:

```java
@State("SKU-42 is available")
void skuAvailable() {
    fixtures.resetBaseline();
}
```

Consumer pact interaction có `given("SKU-42 is available")`; Pact verifier gọi state handler trên provider trước khi verify.

SCC generated provider tests không tự hiểu Pact `given`/`@State`. Với SCC, setup thường nằm trong provider test base class, test fixtures, `@Sql` hoặc logic được cấu hình trong test framework. Cùng một repository có thể dùng một `PricingContractFixtures` service để tái sử dụng **việc seed dữ liệu**, nhưng mỗi framework vẫn cần cơ chế gọi setup tương ứng.

**Không nhầm lẫn:** Pact provider state mô tả tiền điều kiện provider trước verification; nó không phải một endpoint domain production, không được cho consumer thao tác trực tiếp database.

## 20. Dữ liệu trong hợp đồng, dữ liệu trong fixture và dữ liệu trong stub

| Loại dữ liệu | Ví dụ | Nơi phù hợp |
|---|---|---|
| Request field consumer gửi | `sku=SKU-42, quantity=2` | SCC contract source |
| Expected status/response shape | 201, `amount` number | SCC contract source |
| Provider internal price record | `SKU-42 => 125000 VND` | Test DB fixture |
| Product state | ACTIVE/INACTIVE | Fixture / repository setup |
| Clock/security principal | Fixed clock, tenant A | Test configuration/fixture |
| HTTP stub response | JSON theo contract | Generated stub artifact |
| Consumer production adapter | `PricingClient` | Consumer app test |
| Provider implementation | Controller/service/repository | Provider app test |

Không copy toàn bộ database fixture vào stub response JSON; stub thường không cần biết business DB. Ngược lại, generated provider tests với DB thật cần fixture phù hợp để response của implementation trùng contract.

## 21. Checklist chất lượng của fixture trước khi test

Một fixture tốt đáp ứng:

- **Minimal:** chỉ dữ liệu cần cho scenario.
- **Explicit:** đặt tên, amount, trạng thái, tenant, currency và thời gian rõ.
- **Deterministic:** cùng input/state cho cùng expected response.
- **Isolated:** không cần state từ test khác hoặc database production.
- **Idempotent:** setup gọi lại không làm lỗi unique constraint.
- **Visible:** khi fail có thể biết record nào đã seed.
- **Safe:** không xóa record ngoài namespace test.
- **Representative:** đủ kiểm tra rule ở boundary cần bảo vệ.
- **Versioned:** fixture được lưu cùng source/test revision; phù hợp schema migration.
- **Fast enough:** không kéo toàn bộ production data vào mỗi interaction.

Một fixture quá lớn làm giảm khả năng xác định nguyên nhân. Một fixture quá mỏng khiến nhiều collaborator bị mock bỏ qua và test mất giá trị.

## 22. Đưa việc chuẩn bị dữ liệu vào Maven/Gradle CI

Một chuỗi provider contract CI điển hình:

```mermaid
flowchart TD
  A[Checkout provider commit] --> B[Build test schema / migrations]
  B --> C[Start isolated test dependencies]
  C --> D[Generate SCC provider tests]
  D --> E[Run base-class fixture setup]
  E --> F[Execute generated tests against provider]
  F --> G{Test result}
  G -->|Fail| X[Hold and inspect fixtures vs mismatch]
  G -->|Pass| H[Store reports + artifact identity]
  H --> I[Package/publish verified stubs]
  I --> J[Consumer Stub Runner tests]
```

Quy trình cụ thể tùy SCC Maven/Gradle plugin version và project lifecycle binding. Không giả định có generated tests chỉ vì plugin có dependency; phải xác minh tests được generate, compile và execute.

### 22.1. Metadata tối thiểu nên lưu

```text
Provider: pricing-service
Provider build: P-204
Git commit: <immutable sha>
SCC contract revision: <same or referenced commit>
Test mode: HTTP random port
Fixture profile: contract-test
Database: isolated test database, migrations applied
Generated contract test count: <non-zero>
Verification result: PASS/FAIL
Stub artifact: pricing-service:<version>:stubs
```

Đây là evidence giúp phân biệt provider test fail do fixture, generated test không được chạy, hoặc behavior thay đổi thực sự. Nếu dự án còn dùng Pact Broker, provider verification result cần gắn đúng provider application version và pact content; không coi SCC `BUILD SUCCESS` là đã tự publish verification lên Broker.

### 22.2. Không đưa fixture setup vào production migration

Migrations tạo schema/reference data được phép có trong production nên tách khỏi fixture contract test. Không thêm `SKU-42` hoặc customer token test vào production database migration chỉ để generated test có dữ liệu; dùng test profile/fixture lifecycle.

## 23. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Local PASS, CI 404 | Fixture không chạy hoặc transaction chưa commit | Xác nhận setup lifecycle, test DB/profile, commit boundary |
| Test lúc PASS lúc FAIL | State còn sót, chạy song song, clock thật | Cô lập dữ liệu, reset, fixed clock |
| 500 thay vì 400 | Request invalid được xử lý sau DB lookup | Kiểm tra validation flow, error mapping |
| 409 vì duplicate quote ID | Cleanup không xóa record HTTP request trước | Reset quote table/key hoặc điều khiển generator |
| 200 nhưng amount khác | Bảng giá/tax/discount không cố định | Seed reference data và business flags |
| Mock test PASS, provider integration FAIL | Mock che controller/domain logic | Chọn test boundary đúng |
| Fixture bị unique constraint | Setup không idempotent | Delete/upsert trong test DB có kiểm soát |
| Request không nhìn thấy record | Test transaction chưa commit qua HTTP thread | Seed qua transactional fixture bean hoàn tất trước request |
| Test fail khi sang ngày mới | Coupon/quote expiry dùng wall clock | Inject fixed Clock |
| Không có generated tests nhưng build xanh | SCC plugin/test discovery/wiring sai | Kiểm tra output/test report/count |
| Security behavior không được verify | Test profile bypass filters | Thêm security contract/integration tests |
| Stub consumer PASS, provider FAIL | Stub đúng contract nhưng implementation sai hoặc fixture lỗi | Phân tích hai suite riêng, không publish release stub sai |

**Quan trọng:** Một failure có thể do fixture/test infrastructure chứ không phải contract incompatibility. Phải ghi lại lý do đúng; nhưng cũng không được chuyển kết quả đó thành PASS nếu chưa có verification hợp lệ.

## 24. Bài tập: chuẩn bị sáu kịch bản cho báo giá

Giả sử pricing API có các quy tắc:

- Product ACTIVE và giá hợp lệ: 201.
- SKU không tồn tại: 404 `SKU_NOT_FOUND`.
- Product ngừng bán: 409 `SKU_INACTIVE`.
- Quantity không thuộc `1..100`: 400 `INVALID_QUANTITY`.
- Coupon hết hạn: 422 `COUPON_EXPIRED`.
- Tenant không có quyền xem SKU của tenant khác: 404 hoặc 403 theo hợp đồng đã chốt.

### 24.1. Yêu cầu

1. Thiết kế các file contract Groovy/YAML tương ứng.
2. Viết ma trận request, business precondition, expected response.
3. Chọn một baseline fixture có SKU active, archived và SKU absent.
4. Seed product, price và coupon bằng test database độc lập.
5. Dùng fixed Clock để coupon expired luôn ổn định.
6. Tạo principal/tenant test identity phù hợp security policy.
7. Xác nhận generated tests chạy độc lập và không phụ thuộc thứ tự.
8. Thử chạy lại một kịch bản duy nhất sau kịch bản khác.
9. Đưa test report/count vào CI gate.
10. Đối chiếu với Pact provider state nếu đội đồng thời dùng Pact.

### 24.2. Hướng thiết kế dữ liệu

| Contract | Fixture | Request | Assertion quan trọng |
|---|---|---|---|
| `create-quote` | SKU-42 ACTIVE, price 125000 VND | sku SKU-42, quantity 2 | 201, amount 250000, currency VND |
| `sku-not-found` | SKU-404 absent | sku SKU-404, quantity 1 | 404, SKU_NOT_FOUND |
| `sku-inactive` | SKU-ARCHIVED INACTIVE | sku SKU-ARCHIVED, quantity 1 | 409, SKU_INACTIVE |
| `invalid-quantity` | Có thể không cần product; tùy validation order | sku SKU-42, quantity 0 | 400, INVALID_QUANTITY |
| `coupon-expired` | Coupon expiry trước fixed clock | SKU-42, coupon SAVE10 | 422, COUPON_EXPIRED |
| `cross-tenant` | SKU thuộc tenant-B, principal tenant-A | SKU của tenant-B | 404/403 đã thỏa thuận, không rò dữ liệu |

### 24.3. Kiểm tra tính ổn định bằng tư duy

Nếu dùng đúng test DB cô lập, fixture idempotent và fixed clock, hai lần generated test cần có cùng business state lúc bắt đầu. Nếu vẫn khác nhau, điều tra connection pools, transactions, async effects, feature flags và shared static state.

Không “khắc phục” flaky bằng tăng retry count rồi coi là thành công; retry có thể che state pollution và làm mất ý nghĩa của verification.

## 25. Checklist trước khi đánh dấu provider contract verification PASS

- [ ] Contract source mô tả đúng request/response consumer cần.
- [ ] Các kịch bản cần hỗ trợ có dữ liệu tồn tại, không tồn tại và không hợp lệ.
- [ ] Đã phân biệt invalid request với invalid business state.
- [ ] Fixture seed tối thiểu, có tên/giá/tenant/time rõ ràng.
- [ ] Fixture chỉ thao tác trên test environment/database cô lập.
- [ ] Setup idempotent và cleanup tôn trọng quan hệ khóa ngoại.
- [ ] Generated tests không cần test khác chạy trước.
- [ ] SQL/migrations phản ánh schema provider cần kiểm chứng.
- [ ] Với RANDOM_PORT, fixture transaction đã commit trước HTTP request.
- [ ] Không tin test-thread rollback dọn được provider transactions khác.
- [ ] Test parallel không dùng chung static port/global state hoặc keys dễ va.
- [ ] Clock/locale/timezone/UUID được kiểm soát hoặc dùng matcher đúng.
- [ ] Reference data, price/tax/discount rules được cố định.
- [ ] External dependencies được stub ở đúng boundary, không mock bỏ provider behavior.
- [ ] Security principal và tenant isolation được kiểm tra khi consumer phụ thuộc.
- [ ] Message contract không bị nhầm với transport integration test.
- [ ] SCC base class/test mode được cấu hình đúng và không sửa generated source.
- [ ] Generated tests thực sự chạy, có test count và reports.
- [ ] Test failure do fixture được phân biệt với contract mismatch; cả hai đều không được giả PASS.
- [ ] Stub artifact chỉ được phát hành theo release policy sau verification hợp lệ.
- [ ] Provider/stub/contract revisions được version hóa và truy vết trên CI.
- [ ] Nếu dùng Pact đồng thời, state handlers và SCC fixture setup gọi đúng cùng logic nhưng qua cơ chế riêng.

**Kết luận:** SCC có thể tự sinh mã kiểm thử provider, nhưng không tự tạo được **tiền điều kiện nghiệp vụ đúng**. Người thiết kế test cần biến yêu cầu “SKU tồn tại, đang bán, giá cố định, coupon hợp lệ, tenant có quyền” thành fixture deterministic, cô lập và có thể reset. Khi kết hợp một contract rõ ràng với setup dữ liệu đúng test lifecycle, transaction boundary, fixed clock, dữ liệu tham chiếu và CI reports, generated provider tests mới trở thành bằng chứng đáng tin cậy rằng provider thực sự đáp ứng interaction đã thỏa thuận — thay vì phản ánh một trạng thái database tình cờ.
