# Kiểm tra mã được sinh mà không chỉnh sửa trực tiếp

Trong Spring Cloud Contract, một file hợp đồng HTTP có thể được biến thành mã kiểm thử Java chạy với JUnit, Spring Test và HTTP adapter. Mã kiểm thử này được gọi là **generated provider test**: nó là sản phẩm của quá trình sinh mã, không phải nơi nhóm phát triển trực tiếp bảo trì logic. Khi generated test thất bại, phản xạ thường gặp là mở file Java được sinh rồi thay URL, sửa body matcher, thêm annotation hoặc tạm bỏ assertion để build xanh. Cách này nguy hiểm vì lần sinh mã tiếp theo có thể ghi đè toàn bộ thay đổi.

Đối với ứng dụng Java/Spring, hướng xử lý đáng tin cậy là **đọc mã được sinh để hiểu công cụ thực sự kiểm tra điều gì; sửa nguồn tạo ra mã đó hoặc sửa provider implementation; rồi sinh lại và xác minh kết quả**. Nguồn cần sửa có thể là contract Groovy/YAML DSL, plugin configuration, provider test base class, test fixture, dependency version hoặc controller/service của provider.

Bài học thuộc chương **Sinh kiểm thử provider**, trong phạm vi tự động hóa contract testing với Spring Cloud Contract, Pact JVM, Pact Broker và CI/CD. Trọng tâm là kỹ thuật **kiểm tra generated code mà không sửa trực tiếp**: xem đường đi từ hợp đồng đến test, xác định từng lớp lỗi, dùng diff và kiểm soát build reproducibility. Ví dụ dùng `catalog-service` làm provider và `order-service` làm consumer.

> **Nguyên tắc:** Generated test là bằng chứng có thể xem xét, không phải source of truth để chỉnh bằng tay. Mọi sửa đổi muốn sống qua lần build tiếp theo phải nằm ở nguồn thích hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt contract source, generated provider test, provider test base class, implementation và stub artifact.
2. Giải thích vì sao sửa generated test trực tiếp có thể tạo false confidence.
3. Tìm và đọc các generated tests trong Maven/Gradle mà không dựa vào một path hard-code cho mọi phiên bản.
4. Đối chiếu request method, URL, query, header, body và response expectation trong DSL với mã sinh.
5. Kiểm tra JUnit framework, HTTP test mode, inheritance, imports và dependency của generated code.
6. Chẩn đoán lỗi từ contract discovery, code generation, compilation, test execution đến assertion mismatch.
7. Biết khi nào sửa contract DSL, cấu hình plugin, base class, provider fixture hay ứng dụng thật.
8. Thiết kế quy trình regenerate/readback/diff không chạm tay vào generated directory.
9. Dùng test report và số lượng generated tests để phát hiện test bị bỏ sót.
10. Đặt guardrail cho CI/CD để build xanh thực sự có bằng chứng provider verification.

## 2. Generated provider test là gì?

Giả sử `order-service` cần `catalog-service` đáp ứng:

```http
GET /api/products/KB-42
Accept: application/json
```

Response mong đợi:

```json
{
  "id": "KB-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Nhóm mô tả interaction trong Spring Cloud Contract DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Fetch an available product"

    request {
        method GET()
        url("/api/products/KB-42")
        headers {
            header("Accept", "application/json")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "KB-42",
            name: "Mechanical Keyboard",
            available: true
        )
    }
}
```

Khi plugin Spring Cloud Contract xử lý contract này, nó có thể sinh một test Java mang ý nghĩa:

1. Chuẩn bị test environment thông qua base class.
2. Gửi HTTP GET đến `/api/products/KB-42`.
3. Gửi header `Accept: application/json`.
4. Nhận response của provider thật trong test context.
5. Xác minh HTTP status 200.
6. Xác minh Content-Type và JSON body theo contract.
7. Báo thất bại nếu implementation không đáp ứng.

Một đoạn **pseudocode** mô tả hành vi, không phải byte-for-byte source được plugin luôn tạo:

```java
@Test
void shouldFetchAvailableProduct() {
    given()
        .header("Accept", "application/json")
    .when()
        .get("/api/products/KB-42")
    .then()
        .statusCode(200)
        .body("id", equalTo("KB-42"))
        .body("name", equalTo("Mechanical Keyboard"))
        .body("available", equalTo(true));
}
```

Tên class, method, annotation, imports và API assertions thực tế có thể khác theo **Spring Cloud Contract version, test framework, test mode và template**. Ta dùng generated source để thấy plugin đã diễn dịch DSL thế nào, không dựa vào một template tưởng tượng.

### Những gì generated test có thể chứng minh

Khi provider test thực sự được compile và chạy trên implementation đúng, kết quả PASS chứng minh **interaction đã được chọn** được đáp ứng trong test environment đã cấu hình. Nó không tự chứng minh:
- Mọi endpoint của provider đều được kiểm thử.
- Consumer chưa mô tả interaction cũng tương thích.
- Production đang deploy đúng artifact vừa verify.
- Business invariant, performance, security và idempotency đều đúng.
- Một test bị skipped/ignored/in-progress đã được verify.

Vì thế, đọc generated code phải đi kèm đọc **test count và execution report**, không chỉ nhìn file Java tồn tại.

## 3. Nguồn và sản phẩm: phân biệt ownership

```mermaid
flowchart TD
    C["Contract DSL: Groovy hoặc YAML"]
    P["SCC Gradle/Maven plugin + configuration"]
    G["Generated Java provider tests"]
    B["Base class / provider state / test fixtures"]
    A["Spring provider implementation"]
    R["JUnit / Spring Test runtime"]
    O["Test report PASS/FAIL/SKIPPED"]
    S["Stub artifact cho consumer"]

    C --> P
    P --> G
    P --> S
    G --> R
    B --> R
    A --> R
    R --> O
```

Mỗi phần có owner khác nhau:

| Thành phần | Có nên sửa trực tiếp? | Khi nào sửa? |
|---|---|---|
| Contract `*.groovy` hoặc `*.yml` | **Có**, qua review | Request/response expectation hoặc matcher chưa đúng |
| Gradle/Maven plugin configuration | **Có**, qua review | Base class, package, test mode, generation task, contract location |
| Provider test base class | **Có**, qua review | Spring context, HTTP target, setup và provider state |
| Test fixtures/test configuration | **Có**, qua review | Dữ liệu sai, không ổn định hoặc không độc lập |
| Provider controller/service/serializer | **Có**, qua review | Implementation không đáp ứng contract đúng |
| Generated Java test | **Không** | Chỉ đọc/quan sát/diff, không sửa tay |
| Generated stub mapping/artifact | **Không** | Sửa contract source hoặc generation config rồi sinh lại |
| Test report | **Không** | Đọc để xác định test nào đã chạy và kết quả thực |

Đừng lẫn `generated test` với `provider test base class`. Base class là **source code do developer sở hữu**, thường nằm trong `src/test/java`. Generated test **kế thừa hoặc gọi** base class đó, còn bản thân generated file nằm trong thư mục build output do plugin quản lý.

## 4. Vì sao không chỉnh sửa generated code trực tiếp?

Có ít nhất bảy rủi ro.

### 4.1. Mất thay đổi trong lần generate kế tiếp

Developer sửa assertion trong file `build/generated-test-sources/.../ProductTest.java`. Lần build sạch tiếp theo, plugin tái tạo file từ contract ban đầu và ghi đè sửa đổi. Local có thể xanh, CI có thể đỏ; cùng commit nhưng kết quả không tái lập.

### 4.2. Source of truth bị chia đôi

Contract yêu cầu `GET` nhưng developer sửa generated test thành `POST`. Lúc này:
- Contract source vẫn mô tả GET.
- Generated test cục bộ mô tả POST.
- Stub có thể vẫn mô tả GET.
- Consumer test và provider verification không còn dựa trên cùng một đặc tả.

Một pipeline có thể pass nhưng chứng minh điều khác với contract mà consumer sử dụng.

### 4.3. Build cache che thay đổi không được quản lý

Generated outputs thường được xem là dẫn xuất từ inputs. Sửa tay output mà không sửa inputs khiến Gradle/Maven không có cơ sở tin cậy để tái tạo và cache kết quả. Build trên máy khác không mang theo sửa đổi đó.

### 4.4. Review bỏ qua vì file không được commit

Nhiều dự án không đưa generated sources vào Git. Thay đổi file trong `build/` hoặc `target/` có thể chỉ tồn tại trên máy developer, không xuất hiện trong pull request. Reviewer tưởng contract không đổi.

### 4.5. Sửa assertion có thể che breaking change

Provider trả HTTP 200 nhưng contract yêu cầu 201. Developer đổi `statusCode(201)` trong generated test thành `statusCode(200)` để test PASS. Kết quả chỉ cho thấy **test bị nới lỏng**, không chứng minh consumer có thể xử lý status mới.

### 4.6. Sửa generated test không sửa stub

Provider verification được “chữa” bằng chỉnh mã sinh, trong khi Stub Runner vẫn sinh response từ DSL. Consumer và provider có thể cùng có test xanh nhưng kiểm tra hai behavior khác nhau.

### 4.7. Không mở rộng được khi có nhiều contracts

Một nhóm có 200 generated tests. Sửa thủ công từng test sẽ tạo nợ bảo trì, khó đồng bộ khi plugin version thay đổi và khiến generation trở thành quá trình không quyết định. Thay đổi đúng ở DSL/matcher/base class thường áp dụng nhất quán hơn.

**Đọc generated code là hoạt động phân tích; sửa generated code là thay đổi không có nguồn bảo trì.**

## 5. Nơi tìm generated tests

Đường dẫn phụ thuộc plugin, Gradle/Maven version và configuration.

Một số vị trí thường gặp **mang tính tham khảo**:

```text
Gradle:
  <project>/build/generated-test-sources/contracts/...

Maven:
  <project>/target/generated-test-sources/contracts/...
```

Tên folder và package không được xem là API ổn định tuyệt đối. Hãy dựa trên output của task/goal và configuration thực tế của dự án. Có plugin version hoặc custom build logic đổi generated directory, test naming và source set.

### Luồng tìm theo build system

Với Gradle:
1. Xác định project provider, ví dụ `:catalog-service`.
2. Xác định task generation do plugin đăng ký, thường có tên `generateContractTests`.
3. Xem cấu hình contract source và generated source directory của project.
4. Đọc generated Java thuộc contract đang điều tra.
5. Xác nhận file đó thực sự được đưa vào `test` source set/task phù hợp.

Với Maven:
1. Xác định module provider.
2. Xem plugin `spring-cloud-contract-maven-plugin` và goal `generateTests` trong lifecycle.
3. Xem build output của generation và test source registration.
4. Đọc Java được sinh tương ứng contract.
5. Xác nhận Maven compiler/Surefire hoặc test runner thật sự chạy test đó.

Các lệnh thường dùng trong dự án để tái tạo outputs được trình bày như **ví dụ hướng dẫn**, không được thực thi trong quá trình soạn bài này:

```shell
# Ví dụ Gradle, tùy project/plugin version:
./gradlew :catalog-service:generateContractTests
./gradlew :catalog-service:test

# Ví dụ Maven provider module:
mvn test
```

Nếu task/goal không tồn tại, đừng tạo tên placeholder cho xong. Cần kiểm tra chính plugin/version đang áp dụng và task graph thực tế.

## 6. Quy tắc đọc generated test theo thứ tự

Khi mở generated Java, nên kiểm tra từ ngoài vào trong:

1. **Tên package/class và source location:** Có thuộc module provider, contract cần xét không?
2. **Annotations và test framework:** JUnit Jupiter hay JUnit 4? Method có được test engine phát hiện?
3. **Inheritance:** Test extends đúng provider base class không?
4. **Lifecycle/setup:** Base class khởi động Spring context và cấu hình HTTP adapter chưa?
5. **Request:** Method, URL/path, query, headers và body có tương ứng DSL?
6. **Response assertion:** Status, headers, JSON/XML fields, matching rules có đúng dependency?
7. **Dữ liệu provider state:** Test có tiền đề để endpoint trả response yêu cầu không?
8. **Thực thi:** Có test report cho đúng test/class/build version không?

Chỉ một nguồn file Java trong generated directory chưa chứng minh bước 8 xảy ra.

### Một bảng đọc nhanh

| Điểm kiểm tra | Câu hỏi | Nguồn cần sửa nếu sai |
|---|---|---|
| Test class/package | Generated class đúng namespace không? | Plugin package/base class config |
| Parent class | Có kế thừa đúng base class không? | `baseClassForTests`/mapping |
| Test annotation | Engine JUnit có phát hiện không? | Test framework/plugin/test dependencies |
| HTTP target | Đúng Spring context hoặc random port không? | Base class, test mode |
| Request method | GET/POST/PATCH đúng không? | Contract DSL |
| Request path/query | Có đúng URL và parameters không? | Contract DSL/URL matching |
| Request headers/body | Media type và JSON types đúng không? | Contract DSL/matchers |
| Response assertions | Status, header, body rule đúng không? | Contract DSL |
| Provider state | Entity fixture có tồn tại và commit chưa? | Base class, fixture |
| Test execution | Có chạy và PASS không? | Task graph, runner, source set |
| Implementation | Provider trả khác hợp đồng đã thống nhất? | Controller/service/serializer |

## 7. Đọc method và URL của generated request

Contract source:

```groovy
Contract.make {
    request {
        method GET()
        url("/api/products/KB-42")
    }
    response {
        status OK()
    }
}
```

Generated Java có thể chứa một lời gọi tương đương:

```java
// Pseudocode minh họa, không phải exact plugin output.
get("/api/products/KB-42");
```

Nếu generated test lại gửi `/products/KB-42`, cần kiểm tra:
- DSL có định nghĩa sai `url` hoặc `urlPath` không?
- Có path prefix được cấu hình trong test target/base class không?
- Application có servlet context path hoặc proxy prefix khác không?
- Plugin/template đã đổi sau nâng version chưa?

**Không sửa string path trong generated file.** Nếu contract sai, sửa contract; nếu target/base path sai, sửa configuration; nếu provider mapping sai so với contract đúng, sửa provider.

### Trường hợp thay method

Consumer cần GET, provider implementation chỉ còn POST. Generated test GET trả 405. Đây có thể là breaking change thật. Sửa generated test sang POST để PASS sẽ giấu lỗi. Muốn tiến hóa đúng:
1. Xác định consumer versions đang dùng GET.
2. Giữ GET trong thời gian cần hỗ trợ hoặc version endpoint.
3. Viết contract mới cho POST nếu cần.
4. Verify cả hai trong giai đoạn overlap theo policy.
5. Chỉ retire GET khi consumer cũ không còn cần.

## 8. Đọc query parameters

Contract:

```groovy
request {
    method GET()
    urlPath("/api/products") {
        queryParameters {
            parameter("category", "keyboards")
            parameter("page", "0")
            parameter("size", "2")
            parameter("sort", "price,asc")
        }
    }
}
```

Generated request cần chuyển những tham số này tới endpoint. Một lỗi thường gặp là provider controller đổi tên parameter từ `page` sang `pageIndex`, hoặc một test adapter encode `sort=price,asc` thành một chuỗi có dấu phẩy percent-encoded.

Khi đối chiếu:
- **Tên query parameter** là dependency: `page` khác `pageIndex`.
- Giá trị wire ban đầu là text; Spring controller có thể bind sang int/boolean.
- Repeated parameters có thể khác parameter chứa dấu phẩy.
- Query absent và query rỗng có thể có semantics khác.
- Thứ tự các parameters khác tên thường không quan trọng; thứ tự repeated sort keys có thể quan trọng.
- URL encoding phải nhất quán với HTTP client thực.

Nếu generated test trông khác về raw URL encoding nhưng cùng giá trị query logic, cần xem matcher/adapter behavior thay vì đổi tay chuỗi được sinh.

### Query mặc định

Nếu DSL luôn gửi `sort=price,asc`, nó không kiểm tra behavior khi consumer **không gửi sort**. Nếu default sorting là dependency của consumer, cần contract riêng cho request vắng `sort`, không sửa generated request để bỏ parameter tạm thời.

## 9. Đọc headers và content negotiation

Contract:

```groovy
request {
    method POST()
    url("/api/reservations")
    headers {
        contentType(applicationJson())
        header("Accept", "application/json")
        header("X-Correlation-Id", "req-71a")
    }
    body(productId: "KB-42", quantity: 2)
}
```

Generated request cần gắn các header theo semantics:
- `Content-Type` cho biết format request body.
- `Accept` cho biết response format consumer mong muốn.
- `X-Correlation-Id` là metadata nếu provider contract yêu cầu.

Trường hợp provider trả 415:
- Kiểm tra generated request có Content-Type đúng không.
- Kiểm tra controller `consumes` và HttpMessageConverter.
- Kiểm tra contract đang mô tả media type mà client thật dùng không.
- Kiểm tra plugin/test adapter có thay Content-Type do body serializer không.

Đừng chữa bằng cách thêm Content-Type trực tiếp trong generated Java. Nếu contract bắt buộc JSON nhưng DSL thiếu header, sửa DSL. Nếu contract có header rồi nhưng base test adapter thiếu setup, sửa base/configuration. Nếu provider không hỗ trợ JSON như đã cam kết, sửa implementation.

### Chữ hoa/chữ thường của tên header

Theo HTTP semantics, tên header không phân biệt chữ hoa/chữ thường. Vì vậy generated code hiển thị `content-type` thay vì `Content-Type` thường không phải breaking change. Giá trị header lại có quy tắc riêng; không lower-case mọi header value một cách tùy tiện.

### Header động

Correlation ID, request ID hoặc auth token trong thực tế có thể thay đổi. Hãy dùng fixture/matcher phù hợp ở contract source. Không hard-code secret thật vào generated file, test fixture hoặc CI log.

## 10. Đọc JSON body và matcher

Contract source:

```groovy
request {
    method POST()
    url("/api/reservations")
    headers {
        contentType(applicationJson())
    }
    body(
        productId: "KB-42",
        quantity: 2,
        dryRun: false,
        labels: ["checkout", "priority"]
    )
}
```

Generated test có thể gửi JSON tương đương:

```json
{
  "productId": "KB-42",
  "quantity": 2,
  "dryRun": false,
  "labels": ["checkout", "priority"]
}
```

**JSON number, string, boolean và null là các kiểu khác nhau.** Generated source có thể chứa JSON string literal nhiều dòng; khi đọc, cần hiểu wire payload sau serialization, không chỉ cách Java escape dấu ngoặc kép.

| Field | Kiểu đúng | Lỗi thường gặp |
|---|---|---|
| `productId` | string | Rename thành `sku` không được hỗ trợ |
| `quantity` | number | Serialize thành string `"2"` |
| `dryRun` | boolean | Serialize thành string `"false"` |
| `labels` | array | Chuyển thành CSV string |
| `note` | nullable hoặc absent theo contract | Gộp null với missing field |
| `address` | nested object | Flatten làm provider binding sai |

Nếu generated test kiểm tra `quantity` theo type-only matcher, nó có thể không phát hiện quantity âm hoặc bằng 0. Điều này không nhất thiết là lỗi plugin: matcher chỉ kiểm tra những gì DSL mô tả. Hãy thêm contract cases/validation tests phù hợp.

### Matcher đúng chỗ

Spring Cloud Contract DSL có thể dùng `bodyMatchers` để mô tả cách match JSON fields:

```groovy
response {
    status OK()
    body(
        id: "KB-42",
        available: true
    )
    bodyMatchers {
        jsonPath('$.id', byRegex('[A-Z]{2}-[0-9]+'))
        jsonPath('$.available', byType())
    }
}
```

Đây là ví dụ DSL minh họa; syntax matcher và việc áp dụng với generated tests/stubs cần phù hợp SCC release đang dùng. Khi kiểm tra generated Java, hãy hỏi:
- Regex có được chuyển thành assertion dự kiến không?
- Một field có bị match quá rộng hoặc quá chặt không?
- Có mất assertion quan trọng do cấu hình ignore/traversal không?
- Contract có đang mô tả giá trị producer/consumer đúng chiều không?

**Không sửa regex trong generated Java.** Nếu regex sai, sửa matcher ở contract. Nếu producer value được sinh không hợp lệ với provider state, sửa example/fixture trong DSL hoặc test setup.

## 11. So khớp response: status, headers và body

Contract:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
    }
    body(
        reservationId: "R-900",
        status: "RESERVED"
    )
}
```

Generated test cần có assertion tương ứng cho:
1. HTTP status 201.
2. Response Content-Type application/json theo matching được cấu hình.
3. JSON field `reservationId`.
4. JSON field `status`.

Nếu provider trả HTTP 200, generated test có thể fail dù body đúng. Đó là mismatch có giá trị nếu consumer xử lý 201 khác 200. Sửa generated assertion thành 200 chỉ làm “test xanh”, không làm contract tương thích hơn.

### Response body có dynamic values

Khi provider sinh UUID mới, không nên khóa mã `R-900` tuyệt đối nếu contract chỉ yêu cầu format UUID. Hãy thay matcher/producer example ở DSL. Generated test có thể dùng regex hoặc matcher loại; cách hiển thị phụ thuộc plugin. Không cần cố ép provider trả UUID cố định chỉ để test PASS nếu nghiệp vụ yêu cầu ID động.

### Mảng và thứ tự

Response chứa mảng có thể phụ thuộc thứ tự item. Matcher type-only có thể kiểm tra cấu trúc từng phần tử nhưng không chứng minh business order. Nếu consumer cần sorted results, cần fixture làm lộ lỗi sort và assertions/integration tests phù hợp; không sửa generated test thủ công để thêm một sort assertion chỉ tồn tại trong output.

## 12. Generated test class và provider base class

Một lớp generated test có thể kế thừa base class tự viết:

```java
// Dạng cấu trúc minh họa:
public class GetProductTest extends ContractVerifierBase {

    @Test
    void validate_getProduct() {
        // HTTP request và assertions do plugin sinh.
    }
}
```

`ContractVerifierBase` là nơi developer quản lý chung:
- Khởi động application context.
- Cấu hình adapter gửi request.
- Thiết lập provider states và test fixtures.
- Stub dependency ngoài boundary.
- Cấu hình serialization, profiles hoặc security context test.
- Dọn dữ liệu có owner rõ.

Ví dụ base class JUnit Jupiter với Spring Boot MockMvc mode:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
public abstract class ContractVerifierBase {

    @Autowired
    WebApplicationContext webApplicationContext;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.webAppContextSetup(webApplicationContext);
    }
}
```

Code này minh họa một tổ hợp framework/test mode cụ thể, không phải template bắt buộc. Generated Java cần được đọc để xác định chính xác adapter và lifecycle. Nếu plugin generate test cho HTTP random port mode, setup MockMvc trên sẽ không phải target phù hợp.

### Đừng sửa base class khi lỗi thuộc contract

Nếu DSL yêu cầu `GET /api/products/KB-42` nhưng developer muốn đổi thành `GET /v2/products/KB-42`, không nên thêm rewrite trong base class chỉ để pass. Contract source và provider implementation phải phản ánh thay đổi API. Base class phục vụ **hạ tầng test**, không phải tầng che giấu breaking change.

## 13. JUnit Jupiter, JUnit 4 và phát hiện test

Generated Java có thể sử dụng:
- JUnit Jupiter annotations như `@Test` và `@BeforeEach`.
- JUnit 4 annotations/lifecycle ở dự án cũ.
- Template/imports tương ứng RestAssured, Spring Test hoặc adapter khác.

Khi generated source compile nhưng JUnit report không có test, kiểm tra:
1. Plugin có sinh test theo framework mà project đang chạy không?
2. Test engine có trong test runtime không?
3. Gradle `useJUnitPlatform()` có được bật khi cần không?
4. Generated source directory có được thêm vào test source set không?
5. Test task có lọc bỏ package/class không?
6. Naming convention/test includes có loại generated tests không?

Không thêm `@Test` vào generated file để “chữa nhanh”. Cần sửa cấu hình test generation hoặc runner để tất cả các lần build đều nhận diện test.

### Tránh JUnit version mismatch

Một base class dùng `org.junit.jupiter.api.BeforeEach` nhưng generated tests theo JUnit 4 có thể không áp dụng lifecycle như nhóm kỳ vọng. Kết quả là HTTP target chưa được setup, test fail ở runtime. Sửa generator/test framework setting hoặc base class theo combination hỗ trợ; không sửa annotations trong generated output.

## 14. HTTP test mode: MockMvc, WebTestClient hay server thật?

Spring Cloud Contract có nhiều chế độ hỗ trợ HTTP testing tùy version, như MockMvc, WebTestClient hoặc explicit HTTP target. Mỗi mode đi qua một tầng khác nhau.

| Mode/adapter | Đường request | Điều cần xác minh |
|---|---|---|
| RestAssured MockMvc | Spring MVC mock web context | Controller, converters, filters được test mode nạp |
| WebTestClient | Reactive/mock hoặc HTTP theo setup | WebFlux bindings và response |
| Explicit HTTP target | Server có port và hostname thực | Target đúng, server startup, network path |
| Custom adapter/template | Tùy project | Generated assertions và lifecycle còn hiệu lực |

Một test chạy qua MockMvc không nhất thiết kiểm tra mọi thành phần của embedded HTTP server hoặc reverse proxy. Một test chạy qua random port cần fixture được commit để server thread nhìn thấy.

Nếu generated test gọi API mà base class setup sai adapter, sửa test mode/base class. **Không thay lời gọi trong generated method** vì nó sẽ bị tái tạo.

### Cổng động

Để chạy song song, server test thường dùng random port. Khi dùng Pact provider verification hoặc HTTP target khác, target phải lấy port thực của server test. Đừng hard-code `localhost:8080` trong generated code. Nếu build có nhiều JVM forks, cổng cố định còn có nguy cơ gọi nhầm server của test khác.

## 15. Kiểm tra provider state và fixture, không sửa generated test

Contract GET cần `KB-42` tồn tại. Generated test chỉ gửi GET và assert response; nó không tự tạo database record trừ khi base/test setup đã cung cấp.

Ví dụ fixture:

```java
@BeforeEach
void prepareProduct() {
    fixtures.ensureProduct(
        "KB-42",
        "Mechanical Keyboard",
        true
    );
}
```

Nếu provider trả 404, những nguyên nhân có thể là:
- Product fixture chưa được tạo.
- Fixture tạo nhưng transaction chưa commit.
- Test target trỏ nhầm database/tenant.
- Provider state setup không được gọi.
- Fixture của test khác đã xóa record.
- Controller mapping sai.
- Contract ID khác fixture ID.

Không nên sửa generated test để assert 404. Trước hết xem contract request và response có đúng nghiệp vụ không, rồi chuẩn bị state tương ứng.

### Tránh xóa toàn database khi chạy song song

`repository.deleteAll()` trong test setup có thể xóa dữ liệu của test khác. Cần namespace/test-run ID, schema riêng hoặc khóa tài nguyên khi buộc phải chia sẻ. Generated test không phải nơi quản lý cleanup; sửa fixture/base class.

### Transaction boundary

Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP request thường chạy ở thread và transaction khác test thread. Một fixture chỉ tồn tại trong transaction chưa commit có thể không hiển thị cho application. Sửa transaction setup/commit/cleanup, không thay assertion được sinh.

## 16. Phân biệt các tầng lỗi: từ discover đến verify

```mermaid
flowchart TD
    A["Contract DSL"]
    B{"Plugin tìm thấy contract?"}
    C{"Generate thành công?"}
    D{"Generated Java compile?"}
    E{"JUnit phát hiện test?"}
    F{"Spring context và target chạy?"}
    G{"HTTP response khớp contract?"}
    H["Verified PASS"]
    X["Sửa nguồn thích hợp"]

    A --> B
    B -->|"Không"| X
    B -->|"Có"| C
    C -->|"Không"| X
    C -->|"Có"| D
    D -->|"Không"| X
    D -->|"Có"| E
    E -->|"Không"| X
    E -->|"Có"| F
    F -->|"Không"| X
    F -->|"Có"| G
    G -->|"Không"| X
    G -->|"Có"| H
```

Mỗi lỗi cần sửa ở tầng khác nhau. Đừng áp dụng một giải pháp duy nhất “chỉnh generated Java”.

| Giai đoạn | Triệu chứng | Vùng cần điều tra |
|---|---|---|
| Contract discovery | Không có generated test | Source path, file pattern, included/excluded contract |
| DSL parsing | Syntax error, unknown method | DSL syntax, plugin version |
| Generation | Không tạo đúng class/method | Plugin config, template, naming |
| Test compilation | Missing symbol/import | Verifier dependency, test framework, classpath |
| Test discovery | Compile PASS nhưng 0 test | JUnit engine, task/source set, filter |
| Spring context | Failed to load ApplicationContext | Test profile, base class, bean/dependency |
| HTTP target | Connection refused, wrong server | Port, host, adapter, base class |
| Provider state | 404/missing record | Fixture, transaction, tenant |
| Request binding | 400/405/415 | Method, path, query, header, body |
| Assertion | Response status/header/body mismatch | Contract vs implementation |
| CI publication | Test PASS nhưng result/stub thiếu | Publish task, version, credentials, artifact path |

## 17. Case study: 404 sau khi regenerate

### Tình huống

Contract:

```groovy
Contract.make {
    request {
        method GET()
        url("/api/products/KB-42")
    }
    response {
        status OK()
        body(id: "KB-42")
    }
}
```

Generated test gọi `GET /api/products/KB-42`. Provider trả 404.

### Cách điều tra không sửa generated file

1. Đọc generated source: request path đúng DSL.
2. Xem controller: mapping thật là `/api/products/{id}`.
3. Xem state fixture: chưa có product `KB-42`.
4. Bổ sung fixture vào provider test setup.
5. Sinh lại tests (nếu nguồn generation thay đổi) và chạy verifier.
6. Xác minh response 200 và body đúng.

### Anti-pattern

Sửa generated test thành `statusCode(404)` sẽ làm test pass nhưng phá hợp đồng. Sửa generated URL sang ID ngẫu nhiên đang tồn tại cũng không bảo vệ consumer cần `KB-42` trong state đã công bố.

### Nếu contract sai thì sao?

Nếu endpoint được thiết kế là `/v2/products/{id}` và consumer đã đồng ý chuyển, sửa contract source và consumer client/test theo migration plan. Không sửa path chỉ trong generated test.

## 18. Case study: 201 vs 200

`order-service` cần tạo đơn hàng; contract yêu cầu:

```http
POST /api/orders
Content-Type: application/json

{"customerId":"C-17"}
```

Response mong đợi: `201 Created` cùng `Location` hoặc body theo API policy.

Provider implementation trả 200. Generated assertion fail.

Đường xử lý:
- Xác minh consumer có phụ thuộc 201 hay không.
- Nếu 201 là contract đã thống nhất, sửa controller `ResponseEntity.status(HttpStatus.CREATED)` hoặc equivalent.
- Nếu provider muốn đổi sang 200, đánh giá breaking change với consumer đang deployed trước khi sửa DSL.
- Sau quyết định, sửa **contract source và/or implementation**, regenerate và verify.

Không đổi `statusCode(201)` thành `statusCode(200)` trong generated code, vì stub vẫn có thể cung cấp 201 và lần build sạch sẽ khôi phục assertion cũ.

## 19. Case study: matcher quá chặt hoặc quá rộng

Một contract response sinh ID động:

```json
{"orderId":"O-638129","status":"CREATED"}
```

Generated test khớp exact `orderId = O-638129`. Provider thật sinh ID khác mỗi lần nên test fail.

### Cách sửa

Nếu consumer chỉ cần ID có format cụ thể:
1. Sửa response matcher ở DSL để cho phép pattern hợp lệ.
2. Cung cấp example producer/consumer phù hợp.
3. Đảm bảo matcher không vô tình cho phép chuỗi rỗng hoặc null.
4. Regenerate test.
5. Đọc generated assertions để xác nhận matching rule đúng.
6. Chạy provider verification.

Mẫu ý tưởng:

```groovy
response {
    status CREATED()
    body(orderId: "O-638129", status: "CREATED")
    bodyMatchers {
        jsonPath('$.orderId', byRegex('O-[0-9]+'))
    }
}
```

Đây là ví dụ cú pháp rút gọn; cần kiểm tra release SCC đang sử dụng. Matcher `O-[0-9]+` chỉ kiểm tra format, không chứng minh ID được lưu trong database hay duy nhất.

### Matcher quá rộng

Nếu generated test chỉ kiểm tra “orderId là string”, provider có thể trả `"unknown"` mà test PASS. Khi consumer phụ thuộc prefix/formats, contract matcher phải đủ hẹp. Tăng độ chặt tại **DSL source**, không thêm assertion tạm vào generated Java.

## 20. Case study: generated test không compile

Một nhóm nâng Spring Boot hoặc Spring Cloud Contract plugin. Generation vẫn chạy, nhưng Java compiler báo:
- Cannot find symbol cho một matcher/helper.
- Package RestAssured không tồn tại.
- JUnit annotation import không đúng.
- Base class không được tìm thấy.
- `NoSuchMethodError` xuất hiện tại runtime.

Điều tra:

1. Đọc import trong generated file để biết class cần có.
2. Đọc `extends` và method calls để xác định API mà plugin đang sinh.
3. Xác định test dependency cần tương thích với plugin version.
4. Kiểm tra test scope/classpath và version alignment.
5. Sửa Gradle/Maven dependency hoặc test framework configuration.
6. Regenerate và chạy test compile.
7. Không thay import hoặc method name trong generated output.

### Plugin và verifier library có vai trò khác nhau

- Plugin là công cụ sinh test trong build.
- Verifier/test libraries là API mà generated Java cần khi compile/run.
- JUnit runner và Spring Test cung cấp môi trường thực thi.
- Base class kết nối runtime với provider.

Plugin có mặt nhưng verifier dependency thiếu vẫn có thể gây lỗi compile. Thêm thư viện test vào production `implementation` chỉ để hết compile error thường không phải giải pháp đúng; dependency nên thuộc test scope tương ứng.

## 21. Provider base class dùng sai package

Giả sử plugin config trỏ:

```text
com.example.catalog.contract.ContractVerifierBase
```

nhưng class thực nằm trong package:

```text
com.example.catalog.testing.ContractVerifierBase
```

Generated class kế thừa tên không tồn tại và compile fail. **Nguồn cần sửa là plugin config hoặc package của base class do developer sở hữu.** Không đổi `extends` trong generated Java.

Một khung Gradle Groovy DSL minh họa:

```groovy
contracts {
    baseClassForTests =
        "com.example.catalog.contract.ContractVerifierBase"
}
```

Cú pháp property, test framework và package mapping tùy SCC plugin version. Nếu các nhóm contracts cần base class khác nhau, plugin thường có cấu hình mapping theo package/path; hãy chọn cơ chế được hỗ trợ thay vì vá từng generated class.

### Nếu base class có thể dùng chung?

Chỉ dùng một base class cho nhiều contracts khi chúng chia sẻ test setup thực sự. Nếu contract endpoint yêu cầu security profile hoặc message setup khác hẳn, tách base classes theo phạm vi. Không thêm hàng loạt `if` trong generated tests.

## 22. Generated source và stub artifact có thể lệch vì sao?

Provider tests và consumer stubs đều có thể được sinh từ contract, nhưng:
- Generation tasks không cùng lifecycle.
- Có file ignored hoặc in-progress.
- Một task dùng cached output cũ.
- Stub artifact publish từ build/version khác.
- Team chỉnh trực tiếp stub mapping thay vì DSL.
- Matcher semantics dành cho consumer/stub và provider-generated test có thể khác.

Vì vậy, một lần test provider PASS chưa tự bảo đảm consumer đang chạy đúng stub artifact. Cần:
1. Xác nhận contract source phiên bản nào được dùng.
2. Xác nhận test và stub được sinh từ cùng commit/inputs theo policy.
3. Kiểm tra output artifact và publishing provenance.
4. Pin stub version cho consumer test hoặc dùng selector rõ.
5. Tránh mutable “latest” không thể tái lập.

### Ghi nhớ về in-progress và ignored

Contract `inProgress()` trong Spring Cloud Contract có thể sinh stub nhưng không sinh provider test tương ứng. Contract `ignored()` làm giảm/bỏ verification theo cơ chế plugin; behavior chi tiết của generated/skipped tests và stub cần kiểm tra theo version. **Stub hiện diện không phải bằng chứng provider verified.**

Đừng lấy số generated Java files làm mẫu số duy nhất nếu có ignored/in-progress/excluded contracts.

## 23. Cách đọc diff generated code đúng mục đích

Khi chỉnh DSL hoặc nâng plugin version, việc so sánh generated code trước và sau có ích:

```text
Before:
  GET /api/products/KB-42
  response.status = 200
  assertion: $.available is boolean

After:
  GET /api/products/KB-42
  response.status = 200
  assertion: $.available matches true
```

Câu hỏi cần hỏi:
- Diff xuất hiện vì DSL source đã đổi hay vì plugin version/template đổi?
- Assertion mới mạnh hơn/yếu hơn theo nhu cầu consumer?
- Có mất kiểm tra Content-Type hoặc field bắt buộc không?
- Có thay JUnit imports, test mode hoặc base class không?
- Có số test method tăng/giảm bất thường không?
- Có contract nào bị bỏ qua sau thay đổi selector/filter không?

Một diff chỉ có giá trị **để review tác động của inputs**. Không commit sửa tay vào generated directory rồi coi diff đó là contract source update.

### Git và generated files

Nhiều dự án đưa `build/` và `target/` vào ignore rules. Điều này phù hợp nếu artifacts được tái tạo đáng tin cậy. Trong các hệ thống phải commit generated code vì lý do đặc thù, vẫn phải bảo đảm:
- Chỉ generator chính thức được cập nhật output.
- Người review xác nhận output khớp input.
- CI kiểm tra regeneration không tạo diff ngoài dự kiến.
- Không cho sửa generated file không có thay đổi nguồn tương ứng.

Quy tắc “không chỉnh sửa trực tiếp” vẫn đúng, ngay cả khi generated files được version control.

## 24. Không sửa file được sinh kể cả khi cần thêm assertion

Giả sử generated test chỉ assert JSON field `status` nhưng team muốn kiểm tra sort order hoặc số phần tử mảng.

Không nên viết thêm assertion vào generated method. Các hướng đúng:
1. Sửa response matcher DSL nếu diễn đạt được dependency.
2. Thêm contract interaction cụ thể cho behavior đó.
3. Dùng provider fixture có dữ liệu đủ phân biệt.
4. Viết một integration test **do developer sở hữu** dưới `src/test/java` cho invariant liên quan nhiều requests.
5. Nếu cần thay đổi framework behavior, dùng template/extension được plugin hỗ trợ và quản lý nó như source.
6. Để CI chạy cả generated provider tests lẫn integration tests bổ sung.

Một test thủ công bổ sung có thể hoàn toàn hợp lý; điều không hợp lý là sửa output generated vì không có nguồn bảo trì.

### Ví dụ invariant nhiều request

Nếu consumer cần phân trang ổn định:
- Contract cho page 0 và page 1 xác minh cấu trúc response.
- Một integration test riêng tải cả hai trang và so sánh ID để tránh duplicate/skip.
- Provider fixture tạo các sort keys trùng nhau để lỗi tie-breaker lộ ra.

Generated contract tests không nên bị biến thành nơi chứa toàn bộ test logic ngoài phạm vi contract.

## 25. Kiểm tra code được sinh với một “traceability matrix”

Một ma trận giúp xác định mỗi yêu cầu đã có bằng chứng.

| Nhu cầu consumer | DSL nguồn | Generated check | Runtime evidence | Action nếu thiếu |
|---|---|---|---|---|
| GET đúng path | method/url | Request invocation | Test executed | Sửa DSL/target mapping |
| Gửi header Accept | request.headers | Request header | HTTP call/interaction | Sửa DSL/client |
| Nhận JSON 200 | response.status/headers | Status/media matcher | Test PASS | Sửa contract/provider |
| ID product string | response.body/matcher | JSON assertion | Test PASS | Sửa matcher |
| Product tồn tại | Provider state/fixture | Setup của base class | Request 200 | Sửa fixture |
| Không lộ field secret | Response matcher/test security | Assertion hoặc test bổ sung | Report PASS | Thêm test |
| Consumer client serialize đúng | Consumer Pact/Stub Runner test | Không nằm trong provider generated source | Consumer test report | Sửa consumer test |
| Version deploy tương thích | Broker/stub workflow | Không nằm trong test method | Release gate result | Sửa CI/selectors |

Mục tiêu không phải có một generated assertion cho mọi tiêu chí. Mục tiêu là **mỗi dependency quan trọng có nơi kiểm tra và một loại evidence thích hợp**.

## 26. Vai trò của Pact JVM trong việc đối chiếu

Pact JVM không dùng cùng cơ chế “generate provider Java tests từ SCC Groovy DSL”. Trong Pact:
- Consumer test dùng Pact mock server để tạo Pact artifact.
- Provider verifier đọc Pact và kiểm tra implementation với interactions.
- Provider state handlers chuẩn bị dữ liệu.
- Pact Broker quản lý Pact/verification results theo version.

Tuy nhiên nguyên tắc **không sửa output dẫn xuất** vẫn áp dụng:
- Không sửa Pact JSON do consumer test sinh để che request mismatch.
- Sửa consumer contract test nếu consumer expectation sai.
- Sửa provider state/implementation nếu verification fail.
- Không tự chỉnh verification report để đổi FAIL thành PASS.
- Publish version và branch metadata đúng.

### Hai luồng song song

| Spring Cloud Contract | Pact |
|---|---|
| Groovy/YAML DSL là contract source | Consumer test là nguồn tạo Pact |
| Plugin sinh provider test Java | Pact verifier chạy interactions của Pact |
| Plugin có thể sinh stubs | Consumer mock server trong test ghi Pact |
| Base class/fixtures thiết lập provider | Provider state handlers thiết lập provider |
| Generated test report | Provider verification result |
| Stub artifact/version | Pact Broker/verification matrix |

Nếu một tổ chức dùng cả hai công cụ, đừng lấy Pact verification PASS để tuyên bố mọi SCC contract đã được chạy. Mỗi bằng chứng gắn với tập interactions và build riêng.

## 27. CI/CD: cơ chế phòng sai lệch giữa source và generated output

Một pipeline provider có thể tổ chức:

```mermaid
flowchart TD
    A["Checkout contract + provider source"]
    B["Resolve plugin/test dependencies"]
    C["Generate provider tests"]
    D["Compile generated sources"]
    E["Execute with provider state"]
    F["Collect test reports"]
    G{"Expected tests executed and PASS?"}
    H["Publish stub/evidence theo policy"]
    X["Fail pipeline + investigation"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| X
```

Các guardrail quan trọng:

**1. Generation đúng input.** Task/goal cần chạy trên contract files của commit đang build. Không dùng artifact của commit khác.

**2. Không skip provider verification.** Không dùng `-DskipTests` hoặc Gradle task exclusions trong job được quảng cáo là provider contract verification.

**3. Kiểm tra test count.** Nếu contract cần verify là 8 mà generated/executed chỉ 2, build xanh không đủ. Cần phân biệt ignored, in-progress, excluded hoặc lỗi discovery.

**4. Không nuốt lỗi.** Tránh continue-on-error cho release gate trừ khi chính sách ngoại lệ đã được công bố và có guardrail khác.

**5. Báo cáo theo contract.** Ghi tên interaction/class, số test executed/skipped/failed, build/version, plugin version và phạm vi contract.

**6. Quản lý artifact provenance.** Stub và provider results phải gắn với đúng source/commit. Không overwrite cùng version mutable.

**7. Chọn consumer versions đúng.** Nếu dùng Pact Broker, chọn deployed/released/current branch interactions theo policy; sử dụng `can-i-deploy` trước deploy.

**8. Cô lập dữ liệu.** Provider states/fixture không được phụ thuộc thứ tự test và không xóa tài nguyên của test khác khi chạy song song.

### Build xanh không phải bằng chứng đầy đủ khi có test bị bỏ qua

Một report như sau là rủi ro:

```text
Contracts discovered:             15
Contracts marked ignored:         3
Contracts marked in-progress:     2
Generated provider tests run:    10
Tests passed:                    10
Tests failed:                     0
```

Không được thông báo “15 contracts verified”. Chỉ 10 tests đã chạy. Cần xác định những contract chưa có evidence có ảnh hưởng release không.

## 28. Phân biệt “không chạy” với “chạy nhưng fail”

Khi generated code bị lỗi, có bốn trạng thái:

1. **Không có generated test**: plugin không tìm thấy/không sinh, hoặc contract in-progress/excluded.
2. **Có generated test nhưng không chạy**: source set/test engine/filter/task config sai, hoặc ignored/skipped.
3. **Chạy và FAIL**: implementation, fixture, test adapter hoặc contract expectation chưa đáp ứng.
4. **Chạy và PASS**: interaction đã được xác minh trong môi trường test của build đó.

Một báo cáo có `0 failures` nhưng `0 executed` không thể coi là `PASS`. Tương tự, `SKIPPED` khác `PASS`. Sửa generated Java không giải quyết được bản chất trạng thái thứ nhất/thứ hai.

### Ví dụ report

```text
Contract ID: get-product
Generated source: yes
Compiled: yes
Detected by JUnit: yes
Executed: yes
Result: PASS
Provider build: catalog-3.4.2+sha123

Contract ID: reserve-product
Generated source: no
Reason: in-progress
Provider verification: NOT AVAILABLE
```

Đây là mẫu báo cáo tự thiết kế, không phải format mặc định của Spring Cloud Contract.

## 29. Những lỗi điều tra sai hướng

| Hiện tượng | Phản xạ sai | Hành động tốt hơn |
|---|---|---|
| 404 với contract GET | Đổi status assertion thành 404 | Kiểm tra mapping, fixture, contract |
| 415 với POST JSON | Thêm header vào generated method | Sửa request DSL/adapter/provider |
| ID động khác sample | Thay actual ID trong generated file | Sửa DSL matcher/producer example |
| Compile missing import | Sửa import generated source | Đồng bộ plugin/dependency versions |
| No tests found | Thêm `@Test` vào generated class | Sửa test framework/source set/engine |
| Base class không tồn tại | Sửa `extends` được sinh | Sửa plugin config/package base class |
| Random port mismatch | Hard-code localhost port | Sửa test target/base class |
| Unexpected test count | Xóa output file thừa thủ công | Xem include/exclude/generation task |
| Build chỉ xanh sau sửa output | Commit generated Java | Khôi phục output, sửa source of truth |
| Stub khác test | Sửa stub mapping bằng tay | Regenerate từ cùng contract/source |
| Provider returns wrong JSON type | Nới matcher đến any | Sửa implementation/contract theo consumer need |
| Tests pass trên local, fail CI | Đổi generated assertions để “hòa” | Xem profiles, fixtures, dependency/port isolation |

## 30. Cách quản lý thay đổi plugin version

Khi nâng Spring Cloud Contract hoặc Spring Boot:
1. Chọn tổ hợp plugin/verifier/test framework/JDK tương thích.
2. Regenerate tests bằng toolchain mới.
3. Kiểm tra số lượng class/method và test naming.
4. So sánh imports, annotations, base class và HTTP adapter.
5. So sánh request/response assertions quan trọng.
6. Cập nhật base class và configuration nếu API thay đổi.
7. Chạy test compilation và provider verification.
8. So sánh test reports giữa trước và sau nâng cấp.
9. Ghi nhận các thay đổi có chủ đích trong review.
10. Không “đóng băng” generated output từ version cũ bằng cách sửa tay.

Không chỉ nhìn checksum generated source: hai phiên bản plugin có thể sinh code khác nhau nhưng kiểm tra behavior tương đương. Đồng thời hai outputs trông tương tự vẫn có thể khác semantics matcher. Hãy tập trung **interaction requirements và bằng chứng execution**.

## 31. Cẩn thận với contract source chứa ignored/in-progress

Trước khi điều tra vì sao generated Java “biến mất”, kiểm tra tính hợp lệ của contract và flags ở nguồn đã được giao trong dự án thực tế.

Với Spring Cloud Contract:
- `inProgress()` cho phép stub-only development và không sinh provider test tương ứng.
- `ignored()` khiến contract bị bỏ qua theo cơ chế/plugin version; có thể ảnh hưởng generated/skipped tests.
- Cấu hình included/excluded patterns có thể chọn tập contract.
- `failOnInProgress` giúp chặn in-progress theo policy ở giai đoạn phát hành.

Không có generated file trong trường hợp in-progress **không nhất thiết là bug của generator**; có thể là hành vi được yêu cầu. Rủi ro nằm ở việc team dùng stub-only PASS như bằng chứng provider verified.

Khi contract được kích hoạt trở lại:
- Gỡ cờ phù hợp trong nguồn.
- Thiết lập provider state.
- Regenerate tests.
- Xác nhận số test tăng và đã chạy.
- Xác nhận provider PASS.
- Gắn evidence với build/version.

## 32. Quy trình review một generated test mà không sửa

Một pull request thay đổi provider hoặc contract có thể sử dụng trình tự:

**Bước 1 — Xác định nguồn.** Contract nào tạo ra generated class cần xem? Có method/path và description tương ứng không?

**Bước 2 — Xác định phạm vi.** Contract active hay ignored/in-progress/excluded? Có nằm trong release scope không?

**Bước 3 — Đọc output.** Nhìn generated class, inheritance, annotations, HTTP invocation và assertions. Không sửa.

**Bước 4 — Lập traceability.** Mỗi request/response requirement trọng yếu có assertion hay test bổ sung nào bảo vệ?

**Bước 5 — Xác định lỗi.** Discovery/generation/compilation/JUnit/Spring setup/fixture/mismatch?

**Bước 6 — Sửa nguồn thích hợp.** DSL, plugin configuration, test base, fixtures, provider implementation hoặc consumer expectation.

**Bước 7 — Regenerate.** Không giữ patch cục bộ trong generated output.

**Bước 8 — Readback và diff.** Generated source sau regenerate có phản ánh thay đổi mong muốn không? Có mất assertions khác không?

**Bước 9 — Execute.** Test report cho biết interaction có thật sự được thực thi và PASS không?

**Bước 10 — Review artifact và CI.** Stub/verification evidence có gắn với commit/version đúng không? Release gate đã chọn consumer versions cần hỗ trợ chưa?

Đây là một vòng lặp bảo trì lặp lại được; nó tránh “chỉnh test sinh đến khi xanh” mà không giải quyết hợp đồng thực tế.

## 33. Bài tập thực hành

### Bài tập A — Đổi path trong generated test

Contract yêu cầu `GET /api/products/KB-42`. Generated test gửi đúng path này, nhưng controller provider đã đổi sang `/v2/products/KB-42`. Developer sửa generated file thành `/v2/products/KB-42` và test PASS.

**Câu hỏi:** Thao tác đó có bảo đảm compatibility không?

**Gợi ý:** Không. Consumer cũ vẫn có thể gọi path cũ. Cần chính sách tiến hóa API, contract source mới hoặc endpoint alias, provider verification phù hợp. Generated file không phải nguồn sửa.

### Bài tập B — Thay matcher trong generated code

Response có `orderId` thay đổi mỗi lần. Generated assertion exact ID fail; developer thay nó bằng regex trực tiếp trong output.

**Gợi ý:** Sửa response matcher trong DSL, chọn example/producer value đúng, regenerate và kiểm tra assertion sinh lại.

### Bài tập C — Base class không được tìm thấy

Generated class kế thừa `com.example.ContractBase`, trong khi class tự viết nằm ở `com.example.catalog.ContractBase`.

**Gợi ý:** Sửa `baseClassForTests` hoặc package/mapping của base class; không sửa `extends` trong generated file.

### Bài tập D — JSON quantity thành string

Provider trả `{"quantity":"2"}` nhưng contract yêu cầu `{"quantity":2}`. Generated test fail type assertion.

**Gợi ý:** Xác định consumer cần JSON number; nếu đúng, sửa serializer/DTO implementation. Không nới matcher sang mọi string chỉ để pass.

### Bài tập E — Tests không được JUnit phát hiện

Generated Java tồn tại, compile PASS, nhưng report có zero tests.

**Gợi ý:** Kiểm tra plugin test framework, JUnit engine, test task includes/source set và naming conventions. Không thêm annotation vào generated output.

### Bài tập F — File generated biến mất sau clean

Developer sửa 20 generated tests và không sửa DSL. Sau clean build, toàn bộ patch mất.

**Gợi ý:** Đây là hành vi expected của generation. Chuyển thay đổi cần thiết về contract source, base class hoặc custom template do generator hỗ trợ.

### Bài tập G — Stub Runner PASS nhưng provider endpoint 404

Consumer test pass với stub artifact tạo từ contract in-progress. Provider chưa implement endpoint.

**Gợi ý:** Stub-only không phải provider evidence. Chặn release theo policy, hoàn thành provider implementation, gỡ in-progress và chạy generated provider tests.

### Bài tập H — CI pipeline xanh với 0 generated tests

Contract files nằm sai directory hoặc plugin task không được nối vào test phase. Unit tests PASS.

**Gợi ý:** Report contract discovery và generated/executed test count, fail release khi expected contracts không được verify; không dùng exit code xanh làm bằng chứng.

### Bài tập I — Random port sai

Generated test dùng HTTP adapter đúng, nhưng base class trỏ vào localhost:8080 trong khi Spring server chạy random port.

**Gợi ý:** Sửa base test target để lấy port thật từ test context. Không hard-code port trong generated method.

### Bài tập J — Plugin upgrade thay assertion semantics

Sau nâng SCC version, generated code không còn kiểm tra một header mà consumer phụ thuộc.

**Gợi ý:** Đối chiếu DSL và plugin behavior/matcher config, bổ sung contract hoặc test có ownership rõ; không sửa file Java được sinh. Review diff và provider test report trước khi release.

## 34. Checklist trước khi chấp nhận kết quả

- [ ] Đã xác định contract source tạo generated test.
- [ ] Đã biết plugin version, test framework và HTTP adapter.
- [ ] Generated source nằm trong build output được quản lý.
- [ ] Không có thay đổi tay vào generated files.
- [ ] Test class/package và base class mapping đúng.
- [ ] Request method, URL, query, headers, body đúng contract.
- [ ] Response status, headers, JSON structure và matcher cần thiết được kiểm tra.
- [ ] Matcher không quá chặt với dynamic values hoặc quá rộng với business constraints.
- [ ] Provider state/fixture độc lập, tái lập, phù hợp transaction boundary.
- [ ] Test chạy qua application provider thật, không chỉ mock chính controller.
- [ ] Generated tests compile với test dependencies đúng scope/version.
- [ ] JUnit/test runner thực sự phát hiện và chạy tests.
- [ ] Không nhầm skipped/in-progress/not-generated với PASS.
- [ ] Contract inventory khớp số generated/executed tests mong đợi.
- [ ] Stub artifact và verification result gắn đúng source/version.
- [ ] Các tests bổ sung cho invariants nằm trong source do developer sở hữu.
- [ ] Sửa lỗi được đặt ở DSL, plugin config, base, fixture hoặc implementation.
- [ ] Regenerate sau thay đổi nguồn và review diff.
- [ ] CI không bỏ qua contract task hoặc nuốt mismatch.
- [ ] Release gate sử dụng đúng consumer/provider versions và môi trường mục tiêu.

## 35. Bảng quyết định “sửa ở đâu?”

| Bạn quan sát thấy | Nguồn sửa ưu tiên | Không làm |
|---|---|---|
| Generated request sai path do DSL sai | Contract DSL | Sửa string path trong generated Java |
| Endpoint thực sai contract đúng | Provider controller/service | Đổi assertion để hợp thức hóa lỗi |
| Provider ID động khác exact expected | Contract response matcher | Hard-code ID hoặc sửa Java được sinh |
| Header Content-Type bị thiếu trong contract | Request DSL | Thêm header tay vào generated test |
| Spring context không nạp bean | Base class/test profile | Bọc try/catch trong generated method |
| Provider state thiếu record | Fixture/state handler | Đổi expected status thành 404 |
| Generated code không compile | Plugin/verifier/JUnit dependencies | Sửa import generated file |
| Generated tests không chạy | Test task/source set/engine | Kết luận PASS từ zero tests |
| Contract in-progress không có provider test | Gỡ cờ sau khi implementation sẵn sàng | Coi stub là evidence |
| Output được tạo khác sau clean | Inputs/plugin version/config | Giữ patch tay trong build output |
| Cần kiểm tra workflow nhiều request | Integration test do developer sở hữu | Nhồi thủ công vào generated file |

## 36. Kết luận

**Generated provider test của Spring Cloud Contract là sản phẩm để quan sát và thực thi, không phải nguồn duy trì bằng chỉnh sửa thủ công.** Khi có lỗi, hãy đọc generated Java để xác định request, assertions, inheritance và adapter thực tế; sau đó truy nguyên về contract DSL, plugin configuration, base class, provider state, test dependencies hoặc implementation.

Một quy trình đáng tin cậy luôn có đủ **nguồn sinh mã → regenerate → kiểm tra output → thực thi tests → đối chiếu test report**. Tránh sửa generated source, tránh coi stub-only hoặc zero executed tests là PASS, và gắn bằng chứng với đúng provider version/consumer contract trong CI/CD. Làm như vậy giúp contract testing phát hiện breaking changes thật, đồng thời giữ build có thể tái lập giữa máy developer và pipeline triển khai.

