# Thực thi từng tương tác bằng verifyInteraction

## 1. Tại sao provider phải xác minh từng interaction?

Một consumer Pact test tạo ra hợp đồng từ request mà mã consumer thực sự gửi và response mẫu mà nó cần xử lý. Consumer có thể chạy xanh với Pact Mock Server, nhưng kết quả đó **chưa chứng minh provider thật trả response tương thích**. Để khép kín vòng kiểm thử hợp đồng, provider phải lấy từng tương tác trong pact và xác minh trên triển khai đang được kiểm tra.

Trong Pact JVM với JUnit 5, lời gọi:

~~~java
context.verifyInteraction();
~~~

thường là điểm thực thi trung tâm của **provider verification**. Ở đây `context` là một `PactVerificationContext` được Pact cung cấp cho một lần chạy của JUnit test template. Khi gọi phương thức này, verifier thực thi tương tác đã chọn trên provider target và so sánh kết quả theo hợp đồng.

Điểm quan trọng: **một phương thức Java có thể xác minh nhiều interaction**, vì JUnit 5 `@TestTemplate` được Pact mở rộng thành những lần gọi riêng. Không cần tự viết một `@Test` cho từng URL hoặc tự lập vòng lặp qua JSON của pact.

Ví dụ, `order-service` tiêu thụ API tồn kho của `inventory-service`:

- Interaction A: `GET /v1/inventory/SKU-42`, SKU còn hàng, kỳ vọng `200` và JSON có dữ liệu.
- Interaction B: `GET /v1/inventory/UNKNOWN-SKU`, SKU không tồn tại, kỳ vọng `404` và mã lỗi `SKU_NOT_FOUND`.
- Interaction C: `GET /v1/inventory/SKU-EMPTY`, SKU tồn tại nhưng hết hàng, kỳ vọng `200` và `available=false`.

Nếu pact chứa ba interaction được chọn, JUnit/Pact thường tạo **ba lượt thực thi test template**, mỗi lượt có interaction, provider state và kết quả đối chiếu tương ứng.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài này tập trung vào Java/Spring và Pact JVM provider verification; kiến thức liên quan đến Pact Broker, quản lý phiên bản hợp đồng, dữ liệu test độc lập và CI/CD sẽ được dùng để giải thích cách vận hành phép xác minh đó đáng tin cậy. Đây là một bài trong chương **Pact provider**, không phải bài viết về mọi phương thức kiểm thử tích hợp.

## 2. Vai trò của từng thành phần trong luồng xác minh

Trước khi viết code, cần hiểu các đối tượng tham gia:

| Thành phần | Vai trò trong provider verification | Ví dụ |
|---|---|---|
| **Pact file** | Tập interaction do consumer mô tả | Request/response của `order-service` với `inventory-service` |
| **Nguồn pact** | Nơi verifier lấy hợp đồng | Thư mục test hoặc Pact Broker |
| **`@Provider`** | Định danh pacticipant phía provider | `inventory-service` |
| **`@TestTemplate`** | Điểm cho phép JUnit tạo nhiều lần thực thi từ cùng một phương thức test | `verifyPactInteraction(...)` |
| **`PactVerificationInvocationContextProvider`** | JUnit extension cung cấp invocation tương ứng các interaction | Tương tác A, B, C |
| **`PactVerificationContext`** | Context của tương tác đang được xác minh; giữ target và trạng thái cần thiết | `context` của từng lượt |
| **`HttpTestTarget`** | Chỉ đích HTTP provider mà verifier cần gọi | `localhost` và cổng Spring Boot test |
| **`@State`** | Chuẩn bị điều kiện dữ liệu của interaction | SKU-42 tồn tại với quantity 5 |
| **`verifyInteraction()`** | Thực hiện phép xác minh interaction đã chọn | Gửi request, đối chiếu response |
| **Matching rules** | Quy tắc dùng để so sánh response thực tế với contract | Field `quantity` là số nguyên |
| **Kết quả verification** | Bằng chứng interaction được chấp nhận hay không | Pass hoặc chi tiết mismatch |

Sơ đồ trách nhiệm:

~~~mermaid
flowchart TD
    A["Pact file hoặc Pact Broker"] --> B["Pact JVM JUnit 5 provider extension"]
    B --> C["Chọn interaction cho một invocation"]
    C --> D["JUnit @BeforeEach: cấu hình HttpTestTarget"]
    D --> E["Provider state: tạo tiền điều kiện"]
    E --> F["context.verifyInteraction()"]
    F --> G["Gửi HTTP request tới Spring Boot provider"]
    G --> H["Nhận HTTP response thực tế"]
    H --> I["So sánh với pact matching rules"]
    I --> J{"Tương thích?"}
    J -->|Có| K["Invocation PASS"]
    J -->|Không| L["Invocation FAIL + mismatch"]
~~~

Sơ đồ trình bày thứ tự **logic**: target và trạng thái phải sẵn sàng trước request cần xác minh. Các callback và lifecycle hook cụ thể có thể được Pact/JUnit điều phối tại những thời điểm khác nhau theo phiên bản. Không nên suy rằng code test phải tự gọi từng handler `@State` trước `verifyInteraction()`.

## 3. Phân biệt consumer Pact test và provider Pact test

Consumer test thường dùng Pact Mock Server:

~~~text
order-service HTTP client
          |
          v
   Pact Mock Server
          |
          +-- So khớp request consumer gửi
          +-- Trả response mẫu
          +-- Tạo pact file
~~~

Provider verification hoạt động theo chiều ngược lại:

~~~text
Pact file / Pact Broker
          |
          v
  Pact JVM verifier
          |
          +-- Chọn interaction
          +-- Chuẩn bị provider state
          +-- Gửi HTTP request theo example
          v
  inventory-service thật
          |
          v
  Response thực tế được so khớp với pact
~~~

| Tiêu chí | Consumer test | Provider verification |
|---|---|---|
| Đối tượng chạy thật | Mã client của consumer | Ứng dụng provider |
| Thành phần giả lập chính | Provider bằng Pact Mock Server | Không giả lập response provider |
| Nguồn mô tả tương tác | Pact DSL do consumer tạo | Pact đã được sinh và chia sẻ |
| Mục tiêu | Client gửi request/đọc response đúng | Provider đáp ứng những interaction consumer cần |
| Vai trò `verifyInteraction()` | Không dùng trong consumer test thông thường | Thực thi xác minh interaction phía provider |
| Bằng chứng tạo ra | Consumer test pass và pact artifact | Kết quả provider verification cho từng interaction |

Một lỗi phương pháp phổ biến là thấy consumer test xanh rồi tuyên bố đã “verify provider”. Chỉ khi gọi phép xác minh trên **một phiên bản provider cụ thể**, nhóm mới có bằng chứng rằng response thực tế thỏa pact.

## 4. Hình dung một Pact có nhiều interaction

Một pact giữa `order-service` và `inventory-service` có thể chứa những tương tác tách biệt:

~~~json
{
  "consumer": {"name": "order-service"},
  "provider": {"name": "inventory-service"},
  "interactions": [
    {
      "description": "inventory is available",
      "providerStates": [
        {"name": "SKU-42 exists with five units"}
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/SKU-42"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "SKU-42",
          "available": true,
          "quantity": 5
        }
      }
    },
    {
      "description": "inventory SKU is not found",
      "providerStates": [
        {"name": "UNKNOWN-SKU does not exist"}
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/UNKNOWN-SKU"
      },
      "response": {
        "status": 404,
        "body": {
          "code": "SKU_NOT_FOUND"
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {"version": "3.0.0"}
  }
}
~~~

Đây là **ví dụ JSON giản lược** để đọc cấu trúc, không phải hợp đồng sinh ra từ dự án thực. Artifact Pact thật có thể chứa headers, matching rules, generators và metadata khác tùy phiên bản specification. Không nên sửa JSON Pact bằng tay để “điều chỉnh” kết quả xác minh; consumer test là nơi định nghĩa những kỳ vọng mà consumer đang sử dụng.

Với hai interaction trên, verifier phải:

1. Chuẩn bị `SKU-42` với số lượng phù hợp rồi thực hiện interaction “inventory is available”.
2. Bảo đảm `UNKNOWN-SKU` không tồn tại rồi thực hiện interaction “inventory SKU is not found”.
3. Báo kết quả riêng cho mỗi interaction.

Nếu tương tác đầu thành công mà tương tác thứ hai trả `200` thay vì `404`, toàn bộ đợt provider verification vẫn có lỗi, dù một interaction đã PASS.

## 5. Khung JUnit 5: gọi `verifyInteraction()` đúng chỗ

Ví dụ Spring Boot với Pact JVM/JUnit 5, dùng pact file cục bộ để minh họa cấu trúc:

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryTestFixture fixture;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.resetInventory();
        fixture.putSku("SKU-42", 5);
    }

    @State("UNKNOWN-SKU does not exist")
    void missingSku() {
        fixture.resetInventory();
        fixture.deleteSku("UNKNOWN-SKU");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đoạn trên là **khung minh họa**. Khi triển khai, cần bổ sung import và dependencies phù hợp với phiên bản Pact JVM, JUnit 5, Spring Boot. `InventoryTestFixture` và các phương thức của nó là thành phần mà dự án phải tự cài đặt; đây không phải class do Pact cung cấp. Nếu bài test dùng `@PactFolder("pacts")`, cần đặt pact file ở đúng thư mục test-resource theo cách cấu hình của thư viện.

**Giải thích từng khối:**

- `@Provider("inventory-service")`: tên provider phải khớp tên trong pact; không phải tên class Spring controller.
- `@PactFolder("pacts")`: nguồn Pact cục bộ cho ví dụ; nếu dùng Broker, cấu hình nguồn Pact Broker thay thế, tránh cấu hình mâu thuẫn.
- `@SpringBootTest(...RANDOM_PORT)`: tạo một HTTP server Spring Boot thực trong quá trình test, tránh phụ thuộc cổng cố định.
- `@LocalServerPort`: nhận cổng thực do Spring Boot chọn.
- `@BeforeEach`: cấu hình HTTP target cho context của invocation.
- `@State(...)`: chuẩn bị fixture theo tên provider state đã được consumer công bố.
- `@TestTemplate` và `PactVerificationInvocationContextProvider`: để Pact/JUnit cung cấp những invocation cho các interaction được chọn.
- `context.verifyInteraction()`: ra lệnh cho verifier thực hiện một interaction đang gắn với context.

Điểm cốt lõi không phải độ dài class test, mà là **đúng sự phối hợp giữa test template, context, provider target và provider state**.

### Vì sao `@TestTemplate` không giống `@Test`?

JUnit `@Test` thông thường đại diện cho một lượt kiểm thử theo định nghĩa của phương thức. Ngược lại, `@TestTemplate` cho phép một extension đăng ký nhiều *invocation contexts*. Pact JVM sử dụng cơ chế này để tạo lượt gọi dành cho các interaction trong nguồn Pact đã chọn.

Ví dụ, cùng một phương thức Java:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

có thể xuất hiện trong báo cáo test nhiều lần, mỗi lần gắn với một mô tả interaction khác nhau. **Không cần nhân bản phương thức test** thành `verifyAvailableInventory()`, `verifyMissingSku()`... chỉ vì có thêm provider state.

Nếu vô tình thay `@TestTemplate` bằng `@Test`, Pact không còn cơ chế cung cấp invocation theo từng interaction như thiết kế ở trên; có thể dẫn đến không có context phù hợp hoặc không chạy đúng bộ hợp đồng.

## 6. `PactVerificationContext` giữ gì và làm gì?

`PactVerificationContext` là đối tượng của Pact hỗ trợ thực thi một interaction cụ thể trong JUnit 5. Có thể hình dung nó liên kết:

- Tương tác hiện tại đã được extension chọn từ nguồn Pact.
- Provider target sẽ nhận request.
- Các thông tin và callback cần cho quá trình xác minh, bao gồm provider state.
- Lời gọi để bắt đầu đối chiếu response: `verifyInteraction()`.

Người viết test thường **không cần tự new `PactVerificationContext`**. Context được truyền vào phương thức bởi cơ chế extension/parameter resolution tương ứng.

### Vì sao cấu hình target trong `@BeforeEach`?

Provider test dùng cổng HTTP ngẫu nhiên. Trong một lượt JUnit, ta cần chuyển cổng đó thành target:

~~~java
@BeforeEach
void beforeEach(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
~~~

Nếu không thiết lập HTTP target đúng, verifier có thể kết nối sai host/cổng, gọi nhầm một dịch vụ cũ đang chạy hoặc báo không tìm thấy đích. Một phép so sánh response có ý nghĩa chỉ khi nó đến từ **đúng bản dựng provider** đang được kiểm tra.

Trong các dự án test có những phương thức JUnit khác không sử dụng Pact template, cần xem xét lifecycle và cách truyền context để không giả định mọi test đều có `PactVerificationContext`. Một số mẫu triển khai bảo vệ trường hợp context null hoặc tách class Pact verification riêng. Hãy theo đúng hướng dẫn của phiên bản Pact JVM đang dùng thay vì lạm dụng `@BeforeEach` trên cả test suite không liên quan.

### `verifyInteraction()` có cần `assertEquals` bao quanh không?

Thông thường **không**. Verifier kiểm tra interaction theo quy tắc trong pact và báo lỗi khi không khớp. Phương thức test nên để lỗi đó truyền lên JUnit:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Không cần:

~~~java
// Phản ví dụ: làm mờ lỗi xác minh, không nên làm.
try {
    context.verifyInteraction();
} catch (Exception ignored) {
    // Không làm gì: JUnit có thể báo PASS sai.
}
~~~

Nếu bắt exception để thêm log, cần **ném lại lỗi** sau khi bổ sung ngữ cảnh. Không tự sửa kết quả theo ý muốn hoặc biến một mismatch thành warning khi mục tiêu là kiểm tra tính tương thích.

## 7. Một invocation của `verifyInteraction()` diễn ra như thế nào?

Xét interaction “inventory is available”. Về mặt chức năng, một invocation cần đảm bảo:

| Bước | Hành động | Minh chứng nên quan sát |
|---|---|---|
| 1. Chọn interaction | Extension liên kết JUnit invocation với interaction hiện tại | Tên consumer/provider/interaction trong báo cáo |
| 2. Định vị provider | `HttpTestTarget` chứa host và cổng của Spring Boot đang kiểm tra | URL thực mà request được gửi tới |
| 3. Chuẩn bị trạng thái | Pact gọi handler có tên `@State` phù hợp | Fixture có SKU-42 với quantity 5 |
| 4. Tạo request | Verifier dùng request ví dụ và thông tin hợp đồng | `GET /v1/inventory/SKU-42` |
| 5. Gửi request | HTTP request đi vào controller/filter/provider thật | Request được ứng dụng xử lý |
| 6. Nhận response | Provider trả status, header và body | `200`, JSON tồn kho |
| 7. So khớp | Verifier áp dụng expectation và matching rules | Đúng status, cấu trúc/kiểu/giá trị đã thỏa thuận |
| 8. Báo kết quả | JUnit nhận pass/fail; khi dùng Broker có thể xuất bản kết quả | Interaction PASS hoặc mismatch cụ thể |

Các bước trên mô tả quá trình logic; implementation có thể tổ chức callback nội bộ khác nhau. Điều người viết test phải bảo đảm là **nguồn pact đúng, target đúng, state sẵn sàng và phương thức `verifyInteraction()` thực sự được gọi**.

### Khi có thêm một interaction mới

Giả sử `order-service` tạo pact mới có trường hợp hết hàng. Provider không cần viết thêm một phương thức `@TestTemplate` khác. Thay vào đó:

1. Consumer test công bố interaction mới theo hành vi consumer.
2. Provider nhận pact mới từ nguồn đã cấu hình.
3. Nếu interaction yêu cầu provider state mới, nhóm provider cài `@State` handler tương ứng.
4. Cùng phương thức `verifyPactInteraction()` được mở rộng thêm một lượt invocation cho interaction đó.
5. JUnit/Pact báo kết quả ở mức từng lượt.

Không cần code Java của verifier chứa một danh sách hard-code tên của tất cả interaction; cách đó khiến việc cập nhật pact tách rời khỏi việc xác minh.

## 8. Provider state: dữ liệu thật phải khớp với request ví dụ

Một interaction có thể yêu cầu:

~~~json
{
  "providerStates": [
    { "name": "SKU-42 exists with five units" }
  ],
  "request": {
    "method": "GET",
    "path": "/v1/inventory/SKU-42"
  }
}
~~~

Lúc thực thi, Pact tìm handler tương ứng phía provider:

~~~java
@State("SKU-42 exists with five units")
void availableSku() {
    fixture.resetInventory();
    fixture.putSku("SKU-42", 5);
}
~~~

`@State` không phải HTTP endpoint, không nằm trong request consumer và **không tự tạo dữ liệu**. Nó chỉ đánh dấu mã chuẩn bị trạng thái do nhóm provider triển khai.

### Tách những trạng thái dễ gây nhầm

| State | Fixture tối thiểu | Response theo tương tác minh họa |
|---|---|---|
| `SKU-42 exists with five units` | SKU-42 tồn tại; quantity 5 | `200`, `available=true` |
| `SKU-EMPTY exists with zero units` | SKU-EMPTY tồn tại; quantity 0 | `200`, `available=false` |
| `UNKNOWN-SKU does not exist` | Không có bản ghi UNKNOWN-SKU | `404`, `code=SKU_NOT_FOUND` |

Trạng thái “SKU không tồn tại” khác “SKU tồn tại nhưng hết hàng”. Nếu fixture bỏ sót distinction này, provider test có thể báo lỗi dù controller vẫn đúng với logic nghiệp vụ.

### Đừng phụ thuộc dữ liệu dùng chung

Provider verification có thể chạy:

- Một interaction riêng lẻ khi developer cần điều tra.
- Nhiều interaction từ một hoặc nhiều consumer.
- Lặp lại trên CI ở các build khác nhau.
- Song song tùy cấu hình runner.

Do đó, fixture cần **tái lập và cô lập**. Có thể dùng database test riêng, transaction setup phù hợp, repository fixtures hoặc Testcontainers. Mỗi provider state nên tạo đúng dữ liệu mình cần, không dựa vào một test trước đã chèn SKU-42.

Một cạm bẫy với `@SpringBootTest(webEnvironment = RANDOM_PORT)` là request HTTP tới server có thể được xử lý ở **thread/transaction khác** với code setup của test. Nếu fixture tạo dữ liệu trong transaction chưa commit, endpoint thật có thể không nhìn thấy dữ liệu đó. Cần tổ chức seed/commit/reset sao cho request HTTP truy cập được trạng thái cần xác minh; không mặc định `@Transactional` trên test class tự giải quyết mọi trường hợp.

### Tên state phải khớp

Nếu pact yêu cầu `SKU-42 exists with five units` nhưng provider chỉ khai báo:

~~~java
@State("SKU exists")
void genericSkuState() {
    // ...
}
~~~

verifier có thể không tìm thấy handler cho state được yêu cầu. Tên state là hợp đồng **giữa pact và cấu hình test của provider**. Hãy đặt tên có nghĩa, ổn định và kiểm tra log mismatch khi handler không được kích hoạt.

## 9. Source Pact: file cục bộ và Pact Broker

`verifyInteraction()` không biết bằng cách nào pact file đã được nhóm chia sẻ; nguồn được cấu hình ở lớp test hoặc ở runner.

### Cách A: đọc pact file cục bộ

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
class InventoryProviderContractTest {
    // @TestTemplate + @ExtendWith + verifyInteraction(...)
}
~~~

Cách này tiện cho vòng thí điểm: consumer tạo pact file, provider đưa artifact vào nguồn test đã thỏa thuận để thử verification. Tuy nhiên, phải cẩn thận không dùng nhầm file đã cũ khi consumer thay đổi.

### Cách B: lấy pact từ Pact Broker

~~~java
@Provider("inventory-service")
@PactBroker
class InventoryProviderContractTest {
    // Cấu hình Broker URL, credentials, consumer selectors và version
    // theo API/annotation của phiên bản Pact JVM đang dùng.
    // @TestTemplate + verifyInteraction(...) giữ cùng nguyên tắc.
}
~~~

`@PactBroker` là cách thể hiện nguồn Pact Broker trong các cấu hình Pact JVM/JUnit tương ứng; các thuộc tính chính xác, cách chọn consumer version và cơ chế xác thực tùy phiên bản. Không gắn cả hai nguồn vào một class rồi suy rằng verifier sẽ tự chọn hợp đồng “mới nhất” đúng với nhu cầu triển khai.

Trong hệ thống nhiều consumer, việc lựa chọn pact từ Broker là quyết định có ý nghĩa. Provider nên xác minh những hợp đồng **có liên quan đến các phiên bản consumer đang sử dụng hoặc chuẩn bị triển khai**, thay vì một hợp đồng ngẫu nhiên. Pact Broker lưu bản hợp đồng và kết quả verification theo version/branch, nhưng phải được cấu hình phù hợp và được cấp dữ liệu deployment đáng tin cậy nếu muốn hỗ trợ compatibility gate.

### Khi đổi nguồn Pact có cần đổi `verifyInteraction()`?

Thông thường **không**: cùng một method JUnit template sẽ gọi `context.verifyInteraction()`. Điều thay đổi nằm ở cấu hình nguồn pact và lựa chọn interaction; mục tiêu vẫn là xác minh response của provider thật.

## 10. So khớp response: `verifyInteraction()` kiểm tra những gì?

Verifier đối chiếu response theo **nội dung hợp đồng**, không tự quyết định toàn bộ nghiệp vụ là đúng. Ví dụ:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Các loại expectation có thể có:

| Thành phần | Điều verifier có thể kiểm tra | Ví dụ lỗi |
|---|---|---|
| Status | Status phải đúng như pact | Provider trả `404` thay vì `200` |
| Header | Những header được hợp đồng yêu cầu | Thiếu `Content-Type` hoặc giá trị không khớp |
| JSON field | Field/giá trị/matcher được mô tả | Thiếu `available` |
| JSON type | Kiểu dữ liệu đúng | `quantity: "5"` thay vì `quantity: 5` |
| Exact value | Giá trị cố định khi contract yêu cầu | `error.code` bị đổi từ `SKU_NOT_FOUND` sang `NOT_FOUND` |
| Regex/format | Chuỗi đáp ứng định dạng đã thỏa thuận | SKU sai mẫu |
| Array/object structure | Cấu trúc và số lượng theo matching rules | Dữ liệu ở vị trí khác, không đủ phần tử theo rule |

**Ví dụ quan trọng:** Pact DSL `integerType("quantity", 5)` thường tạo một matcher kiểm tra `quantity` là số nguyên với example `5`. Nếu provider trả `quantity=4`, phép verification có thể vẫn PASS khi hợp đồng chỉ yêu cầu kiểu, không đòi giá trị chính xác. Test consumer `assertEquals(5, result.quantity())` chỉ chứng minh client đọc đúng **response mẫu của mock**; nó không tự thay thế matcher provider.

Nếu consumer cần bảo đảm với provider state này `quantity` chính xác là 5, phải biểu diễn yêu cầu đó bằng matching rule/expectation phù hợp, hoặc bổ sung provider/component test cho invariant nghiệp vụ. Mục tiêu là bảo vệ đúng điều consumer phụ thuộc, không biến mọi trường động thành literal cứng.

### Có được provider trả thêm field không?

Thông thường, một thay đổi chỉ **thêm trường JSON mà consumer không dùng** là tương thích và pact không nên khóa cứng toàn bộ response vào cùng một cấu trúc byte-for-byte. Nhưng tính chấp nhận phụ thuộc matching rules, cấu trúc và phiên bản Pact/specification cụ thể. Không suy rằng mọi loại body đều tự cho phép thêm thuộc tính hoặc mọi array đều bỏ qua số lượng phần tử.

## 11. Kết quả của từng interaction trong báo cáo JUnit

Với ba interaction, báo cáo có thể trông theo cách minh họa:

~~~text
InventoryProviderContractTest
  PASS  inventory is available
  PASS  inventory SKU is not found
  FAIL  inventory is out of stock

Mismatch for "inventory is out of stock":
  Expected response body at $.available: false
  Actual response body at $.available: true
~~~

Đây là **ví dụ định dạng báo cáo**, không phải output cam kết nguyên văn từ Pact JVM. Tên test, cách trình bày diff và thông tin lỗi thay đổi theo bản Pact/JUnit và reporter.

Một đợt verification báo FAIL dù hai lượt khác PASS. Hãy chú ý **interaction cụ thể, trạng thái, request, response và rule sai** để điều tra.

### Các lớp lỗi khác nhau

| Hiện tượng | Nguồn có thể | Câu hỏi đầu tiên |
|---|---|---|
| Không có invocation nào | Nguồn pact/selector sai; JUnit extension không được áp dụng | Pact file/Broker có cung cấp interaction hợp lệ không? |
| `PactVerificationContext` không có target | `@BeforeEach` không thiết lập target đúng | Host/port và lifecycle hook đã đúng chưa? |
| Connection refused | Spring Boot chưa sẵn sàng hoặc sai cổng | Verifier gửi request tới đâu? |
| Không tìm thấy provider state | Tên `@State` không khớp pact | Pact yêu cầu state tên gì? |
| Response `404` cho trường hợp có hàng | Sai route hoặc fixture không có SKU | Target đúng không? State đã commit chưa? |
| Response `500` | Lỗi ứng dụng, DB hoặc setup | Log server nói gì? |
| Sai status/body | Provider không còn đáp ứng contract hoặc fixture sai | Sai khác nào quan sát được ở response? |
| Header không khớp | Header thiếu hoặc format thay đổi | Consumer có thực sự phụ thuộc header đó không? |
| Kết quả không được Broker ghi nhận | Publish verification/version/credentials chưa cấu hình | Test local pass có được publish không? |

Không sửa pact vội khi thấy test đỏ. Nếu provider trả sai response so với kỳ vọng hợp lệ của consumer, thay đổi code provider hoặc triển khai kế hoạch migration. Nếu dữ liệu fixture sai, sửa test setup. Nếu pact thực sự không còn phản ánh nhu cầu consumer, cập nhật consumer test rồi sinh pact mới theo quy trình version, **không chỉnh tay pact để làm CI xanh**.

## 12. Nhiều consumer, nhiều pact và khả năng triển khai

Một provider có thể được sử dụng bởi cả `order-service` lẫn `mobile-api`. Mỗi consumer có thể công bố những interaction khác nhau.

| Consumer | Nhu cầu | Nguy cơ thay đổi provider |
|---|---|---|
| `order-service` | `GET /v1/inventory/{sku}`, cần `available` và `quantity` | Provider bỏ `available` |
| `mobile-api` | `GET /v1/inventory/{sku}`, cần `displayLabel` | Provider đổi kiểu `displayLabel` |

Verifier chạy các interaction được chọn từ các hợp đồng liên quan. **Cùng một Java method `verifyInteraction()` vẫn có thể phục vụ từng interaction**. Tuy nhiên, nó chỉ chạy trên **tập pact mà cấu hình nguồn và selector thực sự trả về**.

Điều này dẫn tới hai nguyên tắc:

1. **Verification PASS không đồng nghĩa mọi consumer đều đã được xác minh.** Cần kiểm tra danh sách pact/interaction được chọn.
2. **Provider version phải gắn với kết quả thật.** Broker cần biết bản dựng provider nào đã kiểm tra pact nào; nếu không, compatibility gate có thể thiếu thông tin.

### Liên kết với `can-i-deploy`

Trong workflow Pact Broker, nhóm có thể:

1. Consumer publish pact kèm version/branch.
2. Provider chạy verification và publish result kèm provider version/branch.
3. Trước triển khai, pipeline hỏi Broker về khả năng tương thích với những version liên quan tới môi trường đích.
4. Sau khi triển khai, ghi nhận version thực để quyết định sau có dữ liệu.

Lệnh `can-i-deploy` không tự thực hiện `verifyInteraction()`, không chạy provider và không tạo fixture. Nó trả lời một câu hỏi dựa trên những bản hợp đồng, kết quả verification và dữ liệu deployment đã được ghi nhận. Một bài test local pass nhưng chưa publish không bảo đảm Broker có đủ dữ liệu để trả lời.

## 13. Tại sao không tự viết vòng lặp qua interaction?

Một cách làm sai định hướng:

~~~java
@Test
void manuallyVerifyAllInteractions() {
    for (var interaction : loadPactInteractions()) {
        // Tự dựng HTTP request và assert response thủ công.
    }
}
~~~

Ví dụ này chỉ minh họa phản-pattern; `loadPactInteractions()` là tên giả định. Việc lặp thủ công bỏ qua nhiều giá trị mà Pact JVM đã cung cấp:

- JUnit test template tạo invocation riêng và báo lỗi theo interaction.
- Verifier hiểu matching rules/generators trong Pact specification.
- Provider state handlers được liên kết theo tên và parameters.
- Các tập hợp pact/consumer/version có thể được chọn và vận hành từ Broker.
- Kết quả verification có thể được xuất bản theo đúng phiên bản.

Nếu mục tiêu là kiểm thử logic HTTP khác ngoài pact, một integration test tự viết vẫn có giá trị. Nhưng để **provider verification theo Pact**, nên giữ `@TestTemplate` + extension + `context.verifyInteraction()` thay vì xây lại một verifier riêng không tương thích với Pact specification.

### Không gọi `verifyInteraction()` nhiều lần trong một invocation

Thông thường một invocation đã đại diện cho **một tương tác**. Không cần:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
    context.verifyInteraction(); // Không cần gọi lần thứ hai.
}
~~~

Việc gọi lặp không làm tăng độ bao phủ hợp đồng; nó có thể tạo request trùng và làm hỏng test với endpoint có side effect. Khi cần kiểm tra retry/idempotency hoặc chuỗi nhiều request, sử dụng các bài kiểm thử phù hợp với thuộc tính cần xác minh, không nhân đôi lời gọi verifier tùy ý.

## 14. Các yêu cầu HTTP phát sinh khi verifier gọi provider thật

Provider verification không chỉ so JSON trên giấy. Một request HTTP phải đi qua stack thực tế: route, filters, authentication, serialization và các dependency phù hợp.

### Authentication

Nếu endpoint yêu cầu bearer token, request example trong pact phải chứa header theo giao ước. Với môi trường provider test, cần cơ chế token thử nghiệm hoặc cấu hình authentication thích hợp. Đừng hard-code token production trong Pact file. Nếu verification thất bại `401`, kiểm tra xem pact mô tả header nào và verifier có gửi đúng không trước khi kết luận controller sai.

### Base path, port và gateway

Giả sử client ngoài hệ thống gọi `/api/v1/inventory/...` qua gateway, còn ứng dụng Spring nội bộ phục vụ `/v1/inventory/...`. Nếu verifier gọi thẳng ứng dụng mà pact lại mô tả path bên ngoài gateway, cần thống nhất ranh giới nào đang được bảo vệ. Không tùy tiện bỏ prefix trong pact khi consumer thật đang gửi nó. Có thể chọn provider target đi qua gateway hoặc bổ sung test cho rewrite rule tùy trách nhiệm hệ thống.

### Side effects và test data

Với `GET`, việc verify thường không làm thay đổi dữ liệu nghiệp vụ. Với `POST`, `PUT` hoặc `DELETE`, một interaction có thể tạo/sửa/xóa bản ghi. Cần fixture và cleanup phù hợp, ID độc lập, tránh gọi endpoint production. Nếu mỗi test được chạy lại hoặc theo thứ tự khác, kết quả vẫn phải ổn định.

### Timeout và môi trường

Lỗi timeout hoặc connection refused chứng minh không có phản hồi HTTP để so khớp trong thời gian đó; không tự quy nó thành breaking change schema. Cần tách vấn đề sẵn sàng của ứng dụng/DB khỏi kết quả hợp đồng. Cài đặt timeout/retry thích hợp cho môi trường thử nghiệm nhưng không nên dùng retry để che lỗi provider state không nhất quán.

## 15. Một luồng CI/CD hoàn chỉnh với `verifyInteraction()`

~~~mermaid
flowchart TD
    A["Consumer chạy Pact test với mock"] --> B["Publish pact kèm consumer version"]
    B --> C["Provider CI lấy pact liên quan"]
    C --> D["Khởi chạy Spring provider + test dependencies"]
    D --> E["JUnit 5 tạo invocation cho từng interaction"]
    E --> F["Cấu hình HttpTestTarget và provider state"]
    F --> G["context.verifyInteraction()"]
    G --> H{"Interaction khớp?"}
    H -->|Không| I["JUnit/CI FAIL; điều tra mismatch"]
    H -->|Có| J["Ghi nhận kết quả của interaction"]
    J --> K["Publish verification gắn provider version"]
    K --> L["Kiểm tra khả năng deploy theo dữ liệu Broker"]
~~~

Tùy cách cấu hình, pipeline có thể chạy những interaction khác nhau trong một số công việc song song; điều quan trọng là **tập tương tác được xác minh đủ và kết quả gắn với đúng phiên bản provider**.

Các điều kiện trước khi coi một build provider đáng tin cậy:

- Ứng dụng provider thật được chạy trong môi trường test với đúng bản dựng của pipeline.
- Pact được chọn từ nguồn tin cậy và đúng consumer/branch/version liên quan.
- Provider state sẵn sàng, không phụ thuộc môi trường chia sẻ.
- `@TestTemplate` thực sự tạo invocation cho các interaction cần kiểm tra.
- `verifyInteraction()` được gọi và mọi mismatch cần thiết làm test FAIL.
- Kết quả được xuất bản đúng version nếu sử dụng Pact Broker.
- Pipeline không bỏ qua việc đánh giá tương thích với consumer đang triển khai.

Nếu CI chỉ chạy Maven/Gradle unit test mà filter bỏ qua lớp Pact provider verification, hoặc không có pact nào được chọn, một build xanh không phải bằng chứng provider tương thích. Hãy quan sát số interaction được xác minh chứ không chỉ trạng thái process exit.

## 16. Những lỗi thường gặp khi sử dụng `verifyInteraction()`

**1. Quên `@TestTemplate` hoặc extension.** Phương thức Java không được Pact chạy như các interaction riêng biệt; có thể không có invocation hoặc context.

**2. Không cấu hình `HttpTestTarget`.** Verifier không biết gửi HTTP request tới đâu hoặc trỏ nhầm một dịch vụ khác.

**3. Provider name không khớp pact.** Không chọn được đúng hợp đồng; tên pacticipant phải thống nhất.

**4. Để `@State` rỗng nhưng response phụ thuộc DB.** Provider test chập chờn hoặc trả giá trị sai vì dữ liệu không được chuẩn bị.

**5. Dữ liệu state chưa commit.** HTTP request chạy ở transaction khác không nhìn thấy fixture vừa ghi.

**6. Bắt và nuốt lỗi `verifyInteraction()`.** JUnit báo xanh dù có mismatch, làm mất giá trị kiểm thử hợp đồng.

**7. Tự gọi verifier nhiều lần.** Có thể gây request trùng hoặc side effects không mong muốn.

**8. Tưởng example value là exact matcher.** Test có thể chấp nhận giá trị khác nếu hợp đồng chỉ yêu cầu kiểu/regex.

**9. Chỉ xác minh pact mới nhất của một consumer.** Có thể bỏ qua các consumer/version đang triển khai nếu selector không đúng.

**10. Thấy provider verification xanh rồi nghĩ mọi integration đều an toàn.** Pact không chứng minh toàn bộ database/network/authorization/performance hay các tình huống không được consumer mô tả.

## 17. Bài tập: ba interaction, một phương thức verifier

Hệ thống có `checkout-service` (consumer) và `promotion-service` (provider). API provider:

~~~http
GET /v1/promotions/{code} HTTP/1.1
Accept: application/json
~~~

Consumer cần ba tình huống:

| Interaction | Provider state | Response cần được bảo vệ |
|---|---|---|
| Mã đang hoạt động | `SAVE10 is active` | `200`, `code="SAVE10"`, `discountPercent=10` |
| Mã không tồn tại | `UNKNOWN does not exist` | `404`, `error.code="PROMOTION_NOT_FOUND"` |
| Mã đã hết hạn | `OLD10 has expired` | `200`, `active=false` (nếu đây là giao ước đã thống nhất) |

Yêu cầu thực hành:

1. Viết Pact consumer interactions theo ba nhánh mà checkout thật sự sử dụng.
2. Viết một lớp Spring provider verification có `@Provider("promotion-service")`, một nguồn Pact, `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort` và `HttpTestTarget`.
3. Khai báo ba `@State` handler tương ứng, chuẩn bị fixture độc lập, không dùng dữ liệu production.
4. Viết **duy nhất một** phương thức JUnit `@TestTemplate` có extension Pact và `context.verifyInteraction()`.
5. Giải thích vì sao phương thức đó tạo nhiều lượt verification và báo lỗi theo từng tương tác.
6. Cố ý đổi provider trả `404` cho trạng thái `SAVE10 is active`; mô tả khác biệt nào verifier sẽ báo.
7. Xem xét `discountPercent`: nếu pact chỉ có integer type matcher với example 10, liệu provider trả 15 có thất bại không? Nếu 10 là điều kiện bắt buộc, cần bổ sung ràng buộc nào?
8. Mô tả cách chuyển nguồn hợp đồng từ file local sang Pact Broker và ghi nhận version/verification để đánh giá triển khai.

Gợi ý phương thức verifier:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Tiêu chí hoàn thành bài tập là **đọc được kết quả cho từng interaction**, biết cách gỡ lỗi ở đúng lớp (Pact source, target, fixture, HTTP response hoặc matcher) và chứng minh provider thật đáp ứng những yêu cầu mà consumer đang sử dụng.

## 18. Checklist kết thúc

- [ ] Tên provider trong `@Provider` trùng với tên provider của pact.
- [ ] Nguồn pact được chỉ định rõ: file cục bộ hoặc Pact Broker, cùng selector phù hợp.
- [ ] Spring provider được chạy thật trong test và có target HTTP đúng.
- [ ] `@LocalServerPort` được đưa vào `HttpTestTarget` khi dùng cổng ngẫu nhiên.
- [ ] Có `@TestTemplate` và `PactVerificationInvocationContextProvider`.
- [ ] Có tham số `PactVerificationContext` được Pact/JUnit cung cấp đúng.
- [ ] `context.verifyInteraction()` được gọi một lần cho mỗi invocation.
- [ ] Các provider state cần thiết có handler và fixture tạo dữ liệu tái lập.
- [ ] Không nuốt lỗi verification hoặc tự biến mismatch thành PASS.
- [ ] Đọc báo cáo theo interaction, request/response và matching rule.
- [ ] Không lầm consumer mock test xanh với provider verification xanh.
- [ ] Khi dùng Broker, kết quả verification được gắn đúng provider version.
- [ ] CI thực sự chạy lớp test này và không bỏ qua interaction do selector sai.

**Ghi nhớ:** `verifyInteraction()` là lời gọi thực thi phép đối chiếu của **một Pact interaction đang được JUnit extension cung cấp**. `@TestTemplate` giúp cùng một phương thức Java được gọi cho nhiều interaction; `PactVerificationContext` giữ thông tin cho lượt hiện tại; `HttpTestTarget` xác định provider thật cần gọi; `@State` làm dữ liệu khớp với request ví dụ. Khi các thành phần đó phối hợp đúng, kết quả test cho biết chính xác provider đáp ứng — hoặc phá vỡ — từng hợp đồng mà consumer phụ thuộc, và có thể đưa vào Pact Broker/CI/CD để hỗ trợ phát hành độc lập.
