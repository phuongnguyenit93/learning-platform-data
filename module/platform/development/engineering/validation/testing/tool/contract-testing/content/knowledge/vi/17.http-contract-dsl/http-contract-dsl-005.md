# Giá trị phía consumer và phía producer trong cùng hợp đồng

Một hợp đồng HTTP không chỉ mô tả cấu trúc request và response. Trong Spring Cloud Contract (SCC), cùng một field còn có thể cần **hai cách biểu diễn khác nhau**: một cách dành cho consumer khi sử dụng stub và một cách dành cho producer (provider) khi chạy test xác minh implementation. Đây là lý do DSL có các biểu thức `consumer(...)` và `producer(...)` bên trong `$(...)`.

Ví dụ, một consumer được phép gửi mã khách hàng bất kỳ theo định dạng `cust-123`, nhưng generated provider test cần **một mã cụ thể** đã được chuẩn bị trong cơ sở dữ liệu. Ngược lại, provider có thể trả mã đơn hàng mới được sinh và chỉ cần đáp ứng một pattern, còn stub phải trả **một mã mẫu cố định** để consumer test dễ tái lập. Hai hướng này dùng cùng một contract nhưng chọn giá trị theo vai trò khác nhau.

Bài thuộc chương **DSL hợp đồng HTTP** của module kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Ta sẽ học cách đọc cặp giá trị consumer/producer, hiểu sự **đảo chiều giữa request và response**, viết hợp đồng Groovy có ví dụ chạy được về mặt thiết kế, nhận biết generated tests và stub mappings sử dụng giá trị nào, rồi chẩn đoán các lỗi thường gặp khi hai phía không nhất quán.

## 1. Vấn đề: một field, hai nhu cầu kiểm thử

Giả sử `orders-api` cung cấp endpoint:

```http
POST /v1/orders
Content-Type: application/json

{
  "customerId": "cust-123",
  "amountMinor": 12500
}
```

Provider phản hồi:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ord-4821",
  "status": "CREATED"
}
```

Với `customerId`, hai phía có nhu cầu khác nhau:

- **Consumer test với stub:** client có thể gửi các mã hợp lệ như `cust-101`, `cust-123` hoặc `cust-999`. Stub cần chấp nhận những giá trị phù hợp contract, thay vì khóa một ID duy nhất.
- **Producer verification test:** test được sinh phải gửi một request xác định, ví dụ `cust-123`, để provider state/fixture có thể chuẩn bị đúng customer trước khi test chạy.

Với `orderId` thì ngược lại:

- **Consumer test với stub:** stub nên trả ví dụ ổn định `ord-1001` để consumer dễ assert parse response, lưu ID hoặc chuyển bước tiếp theo.
- **Producer verification test:** implementation thật có thể trả `ord-4821`, `ord-5739` hay một ID khác; generated test chỉ nên yêu cầu format hợp lệ, chẳng hạn `ord-` theo sau bởi bốn chữ số.

Nếu chỉ dùng một giá trị exact cho cả hai hướng, test có thể trở nên quá chặt. Nếu chỉ dùng matcher bất kỳ, test có thể quá lỏng. DSL hai phía cho phép tách **giá trị làm dữ liệu test** khỏi **quy tắc matching**.

## 2. Consumer và producer là ai?

Trong Spring Cloud Contract, các thuật ngữ thường mang nghĩa:

| Vai trò | Tên tương đương | Công việc |
|---|---|---|
| Consumer | Client, bên sử dụng API | Gửi HTTP request, nhận response và dựa vào contract |
| Producer | Provider, bên cung cấp API | Nhận request, chạy implementation và tạo response |

Ví dụ, `checkout-service` gọi `orders-api`. Checkout là consumer, Orders là producer. Dù hợp đồng DSL được lưu trong repository producer, hai từ `consumer` và `producer` vẫn chỉ **vai trò ở hai đầu tương tác**; chúng không có nghĩa là “người viết file DSL”.

Trong Pact, thuật ngữ phổ biến hơn là **consumer** và **provider**. Với bài này, `producer` trong SCC tương ứng về vai trò với `provider` trong Pact, nhưng **cú pháp và artifacts của hai công cụ không giống nhau**.

### 2.1. Hai loại artifact sinh từ một contract SCC

SCC có thể dùng cùng contract để tạo:

1. **Provider verification tests:** chạy trên ứng dụng producer và kiểm tra response implementation thật.
2. **Stub mappings / stub JAR:** mô phỏng producer cho consumer test, thường thông qua Spring Cloud Contract Stub Runner hoặc WireMock-compatible mappings.

Một phía cần **input cố định để chạy test thật**; phía kia cần **matcher để chấp nhận request hợp lệ**. Với response, phía producer cần **matcher cho dữ liệu thật biến động**; phía consumer cần **response mẫu để stub trả về**.

## 3. Quy tắc cốt lõi: chiều request và response đảo nhau

Bảng này là chìa khóa của bài học:

| Phần hợp đồng | `consumer(...)` | `producer(...)` |
|---|---|---|
| **Request** | Điều kiện **stub dùng để match** request consumer gửi | Giá trị cụ thể mà **generated provider test gửi** |
| **Response** | Giá trị cụ thể mà **stub trả về** cho consumer | Điều kiện **generated provider test dùng để match** response thật |

Có thể ghi nhớ bằng hai câu:

**Request đi từ consumer sang producer:** consumer-side mô tả những request được phép; producer-side cung cấp một request mẫu có thể chạy trên implementation.

**Response đi từ producer sang consumer:** producer-side mô tả response thật được phép; consumer-side cung cấp một response mẫu ổn định.

```mermaid
flowchart TD
    A["Một SCC HTTP contract"] --> R["Request"]
    A --> S["Response"]
    R --> RC["consumer: matcher cho stub"]
    R --> RP["producer: request mẫu cho verifier"]
    S --> SP["producer: matcher cho verifier"]
    S --> SC["consumer: response mẫu từ stub"]
    RC --> ST["Consumer test dùng stub"]
    SC --> ST
    RP --> PV["Generated provider test"]
    SP --> PV
```

Đừng học thuộc máy móc rằng “consumer luôn là matcher” hoặc “producer luôn là matcher”. **Vai trò matcher/value thay đổi theo chiều HTTP.**

## 4. Cú pháp cơ bản của cặp giá trị

Trong Groovy DSL, một trường có thể dùng dạng:

```groovy
$(consumer(<consumer-side expression>), producer(<producer-side expression>))
```

Đây là ký hiệu tổng quát, không phải đoạn code nguyên vẹn có thể compile với dấu ngoặc nhọn mô tả. Hai expression có thể là literal value hoặc matcher theo những helper mà phiên bản SCC hỗ trợ.

Ví dụ request:

```groovy
customerId: $(consumer(regex('cust-[0-9]{3}')), producer('cust-123'))
```

Cách đọc:

- Consumer-side: khi consumer test gọi stub, `customerId` có thể là một chuỗi phù hợp pattern `cust-[0-9]{3}`.
- Producer-side: generated test gửi `customerId = "cust-123"` tới provider.

Ví dụ response:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')), consumer('ord-1001'))
```

Cách đọc:

- Producer-side: khi generated test xác minh provider, `orderId` từ ứng dụng thật phải khớp `ord-[0-9]{4}`.
- Consumer-side: khi stub trả response, field `orderId` có giá trị mẫu `ord-1001`.

Một ví dụ muốn giữ giá trị exact cho cả hai hướng thì không nhất thiết phải dùng cặp:

```groovy
status: "CREATED"
```

Ở đây hai phía cùng sử dụng literal `"CREATED"`. Chỉ thêm hai-sided matcher khi có **sự khác biệt thật sự giữa example và matching rule**.

### 4.1. Cú pháp mở rộng và tên gọi

Một số tài liệu/phiên bản SCC dùng các helper hoặc alias khác nhau để mô tả giá trị phía client/server. Khi làm việc thực tế, đối chiếu đúng DSL/API của phiên bản đã ghim. Ý nghĩa về chiều request/response là quan trọng hơn một tên helper cụ thể; không tự suy diễn rằng mọi version hỗ trợ mọi matcher như nhau.

## 5. Ví dụ hợp đồng HTTP hoàn chỉnh

Hãy mô tả interaction tạo đơn hàng. Consumer là `checkout-service`, producer là `orders-api`.

File minh họa `src/test/resources/contracts/orders/createOrder.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "create an order with a valid customer ID"

    request {
        method POST()
        urlPath("/v1/orders")
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: $(consumer(regex('cust-[0-9]{3}')),
                          producer('cust-123')),
            amountMinor: 12500
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: $(producer(regex('ord-[0-9]{4}')),
                       consumer('ord-1001')),
            status: "CREATED"
        )
    }
}
```

Đây là ví dụ SCC Groovy DSL minh họa mô hình hai-sided. Với Java/Gradle/Spring Cloud Contract version cụ thể, cần chọn plugin và dependency tương thích. Phần provider verification cần base test class và fixture thật; chỉ có file DSL chưa đủ để test chạy xanh.

### 5.1. Request từ góc nhìn consumer test

Consumer gọi stub:

```http
POST /v1/orders
Content-Type: application/json

{
  "customerId": "cust-987",
  "amountMinor": 12500
}
```

- `cust-987` thỏa pattern `cust-[0-9]{3}`.
- `amountMinor` khớp literal 12500.
- Method, URL và Content-Type khớp contract.

Stub có thể match interaction và trả:

```json
{
  "orderId": "ord-1001",
  "status": "CREATED"
}
```

Consumer test dùng response mẫu này để xác minh client parse được mã đơn, trạng thái và xử lý workflow phù hợp.

### 5.2. Request từ góc nhìn generated producer test

Generated provider verification test sử dụng một request mẫu xác định:

```http
POST /v1/orders
Content-Type: application/json

{
  "customerId": "cust-123",
  "amountMinor": 12500
}
```

Provider state/fixture phải bảo đảm customer `cust-123` có sẵn hoặc endpoint có thể xử lý yêu cầu hợp lệ này. Đầu vào cố định giúp test có thể lặp lại.

### 5.3. Response từ góc nhìn generated producer test

Provider implementation thật có thể tạo ID khác:

```json
{
  "orderId": "ord-4821",
  "status": "CREATED"
}
```

Generated test không bắt buộc `orderId` bằng `ord-1001`; nó xác minh giá trị thật phù hợp pattern `ord-[0-9]{4}`, còn `status` đúng literal `CREATED`.

### 5.4. Nếu provider trả giá trị sai

Provider trả:

```json
{
  "orderId": "4821",
  "status": "CREATED"
}
```

Test provider phải phát hiện `orderId` không khớp pattern, dù kiểu JSON vẫn là string. Đây chính là giá trị của producer-side matcher khi provider tạo dữ liệu động.

## 6. Ma trận bốn giá trị trong ví dụ

| Trường/chiều | Dữ liệu ở consumer test | Dữ liệu ở provider verification | Ý nghĩa |
|---|---|---|---|
| Request `customerId` | `cust-987` hợp regex | `cust-123` cố định | Stub cho phép ID hợp lệ; provider test cần fixture xác định |
| Request `amountMinor` | `12500` exact | `12500` exact | Hai phía dùng chung số tiền |
| Response `orderId` | `ord-1001` từ stub | `ord-4821` hợp regex | Stub trả mẫu; provider có thể sinh ID |
| Response `status` | `CREATED` | `CREATED` | Hai phía giữ chung trạng thái |
| HTTP method | POST | POST | Cùng method |
| Path | /v1/orders | /v1/orders | Cùng endpoint |
| Response status | 201 | 201 | Cùng semantics HTTP |

Một contract không nhất thiết phải có matcher ở mọi field. Những field cố định, nhất là status code, discriminator, enum có ý nghĩa nghiệp vụ hoặc identifier cố định của scenario, nên giữ exact value khi consumer phụ thuộc.

## 7. Từ DSL đến hai quy trình chạy test

### 7.1. Luồng producer verification

Trong Gradle project dùng Spring Cloud Contract plugin:

```text
src/test/resources/contracts/orders/createOrder.groovy
  |
  v
generateContractTests
  |
  v
Generated JUnit test
  |
  +-- Send POST /v1/orders with customerId=cust-123
  |
  +-- Assert HTTP 201 and status=CREATED
  |
  +-- Match real orderId with ord-[0-9]{4}
  |
  v
PASS / FAIL against provider implementation
```

Generated tests thường cần một base class xác định Spring Test target và dữ liệu fixture. Cấu hình ví dụ:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests =
        'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Cần cấu hình JUnit Platform, dependency SCC verifier và Spring test phù hợp. Lệnh tham khảo để người học sử dụng trong dự án của mình:

```bash
./gradlew generateContractTests
./gradlew test
```

Generated test source là build output. Khi test không đúng ý nghĩa, sửa DSL hoặc base class, không sửa source generated bằng tay.

### 7.2. Luồng consumer test với stub

```text
createOrder.groovy
  |
  v
SCC stub generation / verifierStubsJar
  |
  v
Stub mapping:
  POST /v1/orders
  customerId matches cust-[0-9]{3}
  amountMinor = 12500
  |
  v
Fixed stub response:
  HTTP 201
  orderId = ord-1001
  status = CREATED
  |
  v
Consumer integration test
```

Consumer có thể dùng Stub Runner để tải stub JAR, gọi endpoint giả lập và kiểm tra adapter/client. Stub **không chạy implementation thật** của orders-api. Vì vậy consumer test PASS không tự chứng minh provider implementation trả ID đúng.

### 7.3. Vì sao phải xác minh cả hai?

Nếu chỉ chạy consumer stub tests, provider có thể đổi response làm hợp đồng bị vi phạm mà consumer test vẫn xanh vì stub giữ giá trị mẫu cũ.

Nếu chỉ chạy provider tests, checkout client có thể sai cách gửi request hoặc parse JSON mà provider test không phát hiện.

Cần cả hai hướng:
- Consumer test kiểm tra client làm việc với contract.
- Provider verification kiểm tra implementation đáp ứng contract.

## 8. Quy tắc request: phía consumer match, phía producer tạo dữ liệu

Trong HTTP request, producer cần một **giá trị đầu vào cụ thể** để generated test gọi ứng dụng. Nếu consumer được phép gửi nhiều giá trị cùng định dạng, consumer side có thể dùng matcher.

Ví dụ request body chứa mã coupon:

```groovy
body(
    couponCode: $(consumer(regex('SAVE-[0-9]{2}')),
                  producer('SAVE-10'))
)
```

Stub chấp nhận `SAVE-20` nếu regex khớp; provider test gửi `SAVE-10`.

### 8.1. Đảm bảo giá trị mẫu hợp lệ theo matcher

Cặp sau sai về ý nghĩa:

```groovy
body(
    couponCode: $(consumer(regex('SAVE-[0-9]{2}')),
                  producer('WELCOME'))
)
```

`WELCOME` không khớp `SAVE-[0-9]{2}`. Consumer stub và provider verification sẽ kiểm tra hai miền khác nhau; việc chúng độc lập PASS không bảo đảm contract nhất quán. Giá trị producer mẫu cần nằm trong miền request mà stub/consumer contract chấp nhận.

### 8.2. Tránh dùng matcher quá rộng

Ví dụ:

```groovy
customerId: $(consumer(regex('.*')), producer('cust-123'))
```

Regex này có thể cho phép empty string, ký tự lạ và nhiều giá trị không hợp lệ. Nếu API yêu cầu `cust-` và ba chữ số, hãy mô tả đúng format. Nếu consumer dùng UUID, lựa chọn matcher UUID phù hợp version sẽ rõ nghĩa hơn pattern bất kỳ.

### 8.3. Nếu đầu vào phải exact

Không cần cặp giá trị:

```groovy
body(
    operation: "CREATE",
    currency: "VND",
    amountMinor: 12500
)
```

Nếu consumer phải gửi đúng literal để kích hoạt behavior, dùng exact value bảo vệ business semantics tốt hơn một type matcher.

## 9. Quy tắc response: phía producer match, phía consumer có mẫu

Response thật thường chứa dữ liệu động như:

- Order ID được sinh sau insert.
- Tracking code.
- Request correlation ID.
- Timestamp.
- Transaction reference.
- Danh sách resource có ID nội bộ.

Ví dụ:

```groovy
body(
    orderId: $(producer(regex('ord-[0-9]{4}')),
               consumer('ord-1001')),
    status: "CREATED"
)
```

### 9.1. Vì sao không khóa response bằng exact value?

Nếu provider sinh `ord-4821` và test chỉ chấp nhận `ord-1001`, verification có thể fail dù API hoạt động đúng. Có thể khắc phục bằng cách seed deterministic ID generator, nhưng điều đó có thể khiến test quá phụ thuộc implementation.

Producer-side matcher giúp kiểm tra **điều consumer thực sự cần**, chẳng hạn định dạng mã đơn, thay vì một giá trị ngẫu nhiên.

### 9.2. Vì sao stub vẫn phải có literal response?

Consumer test thường cần một payload cụ thể để assert:

```java
OrderCreated response = client.createOrder(
    "cust-987",
    12500
);

assertEquals("ord-1001", response.orderId());
assertEquals("CREATED", response.status());
```

Nếu stub trả ID ngẫu nhiên mỗi lần, test có thể khó tái lập. Literal consumer-side response ổn định giúp test client mapping, lưu trạng thái và xử lý sự kiện tiếp theo.

### 9.3. Giá trị ví dụ cần thỏa matcher

Một cặp không nhất quán:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('id-1'))
```

Producer test cho phép `ord-4821` nhưng consumer stub trả `id-1`. Consumer test vẫn có thể xanh nếu client chỉ đọc string; tuy nhiên consumer bị dạy một response mẫu không thuộc miền hợp lệ của provider. Hãy chọn ví dụ `ord-1001` hoặc sửa matcher nếu hợp đồng thật cho phép cả hai.

## 10. Với header và query parameter thì sao?

Tư duy hai phía cũng áp dụng cho những phần HTTP mà DSL/version cho phép sử dụng matching values. Nhưng không phải mọi field dùng chung API helper; cần đối chiếu cú pháp cụ thể của SCC version đang dùng.

### 10.1. Header request

Giả sử consumer gửi `X-Request-Id` có format cố định nhưng giá trị thay đổi mỗi request. Một producer verification test cần request ID cụ thể; stub nên chấp nhận ID hợp pattern. Quy tắc tương tự request body:

- Consumer side: matcher chấp nhận request header hợp lệ.
- Producer side: literal header dùng trong generated request.

Đừng đưa Authorization token thật vào DSL/stub artifacts. Dùng test token, fake principal hoặc matcher hạn chế trong test context. Security behavior cần được xác minh bằng các tests phù hợp.

### 10.2. Query parameter

Ví dụ `?page=0&size=20`:

- Nếu consumer luôn gửi cố định, dùng exact values.
- Nếu consumer gửi nhiều giá trị hợp lệ, có thể dùng matcher cho query values theo DSL/version.
- Generated producer test vẫn cần query values cụ thể để tái lập.
- Stub phải phân biệt missing, empty và duplicate query parameters theo API semantics.

Không coi `page` dạng string bất kỳ là hợp lệ chỉ vì Spring có thể convert; phải nghĩ đến số âm, overflow và limit.

### 10.3. Path variable

Với path động như `/orders/ord-1234`, matcher phải giữ cấu trúc route, không mở quá rộng sang endpoint khác. Generated provider test cần path mẫu trỏ tới resource mà fixture đã chuẩn bị. Nếu path variable ảnh hưởng provider state, cần tạo đúng row/tenant thay vì kỳ vọng dữ liệu có sẵn từ test trước.

## 11. Sử dụng matcher cho dữ liệu kiểu số, ngày và UUID

Regex là ví dụ dễ hiểu nhưng không phải giải pháp tối ưu cho mọi kiểu dữ liệu.

| Kiểu dữ liệu | Mục tiêu | Hướng thể hiện |
|---|---|---|
| Mã định danh chuỗi | Bắt prefix và độ dài | Regex chặt hoặc helper tương ứng |
| Integer | Kiểm tra JSON number/integer | Type matcher phù hợp |
| Decimal money | Kiểm tra kiểu và quy tắc nghiệp vụ | Type matcher + semantic assertions |
| UUID | Kiểm tra định dạng UUID | UUID matcher phù hợp |
| Instant timestamp | Kiểm tra ISO format/offset | Date-time matcher + test chuyển đổi |
| Enum | Chỉ chấp nhận giá trị nghiệp vụ cho phép | Exact value hoặc tập giá trị có chủ đích |
| Boolean | Kiểm tra kiểu boolean | Boolean matcher nếu thực sự cần dynamic |

SCC có các matcher helpers cho nhiều kiểu, nhưng API chi tiết có thể thay đổi giữa major versions. Khi viết contract production, dùng helpers hỗ trợ trong version đã ghim và kiểm tra artifact được sinh.

### 11.1. Matcher format không chứng minh semantics

Ví dụ hai timestamp đều là ISO strings nhưng một phía dùng UTC instant, phía kia dùng local time/offset sai. Matcher format có thể PASS dù meaning sai.

Tương tự, field amount dạng number không chứng minh đơn vị là đồng hay minor unit. Contract nên ghi rõ unit, scale và timezone; thêm provider/consumer unit tests cho conversion. Không dùng matcher quá lỏng để che semantic breaking change.

## 12. Ví dụ request/response không đối xứng với trạng thái nghiệp vụ

Giả sử endpoint `GET /v1/customers/cust-123/summary` trả balance.

Provider verification cần một customer cố định để fixture có thể chuẩn bị dữ liệu:

```groovy
Contract.make {
    description "summary for an existing customer"

    request {
        method GET()
        urlPath("/v1/customers/cust-123/summary")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "cust-123",
            balanceMinor: 25000,
            currency: "VND"
        )
    }
}
```

Ở đây không cần cặp two-sided nếu cả hai phía đều dùng cùng giá trị và provider fixture bảo đảm response exact. Một trường hợp “có dữ liệu động” không bắt buộc phải thêm `consumer`/`producer` nếu test có thể kiểm soát giá trị theo state.

### 12.1. Khi nào dùng two-sided thay vì fixture cố định?

Cân nhắc dùng two-sided khi:
- Consumer gửi input thuộc một miền rộng, còn provider verification cần một ví dụ cụ thể.
- Provider trả output thực sự biến thiên mà consumer không phụ thuộc exact value.
- Test fixture không nên ràng buộc một ID/timestamp do implementation tạo.
- Stub cần trả payload ổn định để consumer test có thể assert.

Ưu tiên exact value khi:
- Giá trị là discriminator/enum nghiệp vụ.
- Consumer phụ thuộc chính xác vào giá trị đó.
- Contract mô tả một lỗi/edge case có response cố định.
- Provider fixture có thể xác định output mà không lộ implementation detail.

## 13. Provider state: mối nối giữa producer value và dữ liệu thực

Giá trị producer trong request không tự tạo row trong database. Nếu contract gửi `customerId="cust-123"`, provider test phải chuẩn bị state có customer đó.

Ví dụ skeleton Java/Spring:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected MockMvc mockMvc;

    @Autowired
    CustomerRepository customers;

    @BeforeEach
    void prepare() {
        customers.deleteAll();
        customers.save(new Customer("cust-123", "ACTIVE"));
    }
}
```

Đây là ví dụ minh họa setup, không phải template hoàn chỉnh cho mọi project. Nếu ứng dụng dùng database quan hệ với foreign keys, repository cleanup cần theo đúng quan hệ; nếu chạy HTTP server ở thread khác, test transaction rollback không tự bảo đảm dữ liệu visible/được dọn đúng cách.

### 13.1. Vì sao fixture mismatch dễ bị nhầm với DSL mismatch?

Contract request gửi `cust-123` nhưng database test chỉ có `cust-999`. Provider trả 404, generated test fail. Người học có thể vội sửa producer-side literal thành `cust-999` mà không hiểu vì sao.

Trước khi sửa, xác định:
- Contract muốn mô tả state nào?
- Fixture có seed đủ dữ liệu không?
- Producer request mẫu có thuộc miền matcher consumer-side không?
- HTTP target và tenant/auth context đúng chưa?
- Provider route có thực sự xử lý request đó không?

Nếu lỗi nằm ở fixture, sửa fixture; đừng sửa contract chỉ để chạy qua một database tình cờ có dữ liệu.

## 14. Kiểm tra artifacts được sinh để hiểu hai-sided DSL

Khi có một contract sử dụng giá trị consumer/producer khác nhau, quan sát **hai artifacts riêng** để hiểu DSL đã được triển khai ra sao.

### 14.1. Provider generated test

Tìm trong generated test:
- Method/path request.
- Request body có `customerId="cust-123"` hay không.
- Expected response `orderId` được match bằng regex hay exact value.
- Base class/provider state nào được sử dụng.
- Test có thực sự chạy trong JUnit task không.

### 14.2. Stub mapping

Tìm trong stub mapping:
- Request body matcher có chấp nhận `cust-987` không.
- Request amount có exact value 12500 không.
- Stub response `orderId` có trả `ord-1001` không.
- Status code, headers và body media type đúng không.

Không chỉnh sửa generated test hoặc stub mapping bằng tay để chữa DSL. Chúng phải có thể tái tạo từ contract nguồn.

### 14.3. Một bảng đối soát

| Điều cần xác minh | Generated provider test | Stub mapping |
|---|---|---|
| Request customerId | Exact `cust-123` | Regex `cust-[0-9]{3}` |
| Request amount | Exact 12500 | Exact 12500 |
| Response orderId | Regex `ord-[0-9]{4}` | Exact `ord-1001` |
| Response status | Exact CREATED | Exact CREATED |
| Endpoint | POST /v1/orders | POST /v1/orders |
| Verification evidence | JUnit PASS/FAIL | Consumer client can call stub |

Nếu bảng thực tế không phản ánh ý định này, kiểm tra DSL matcher syntax, phiên bản plugin và contract generator trước khi kết luận provider hoặc consumer có bug.

## 15. Các lỗi thường gặp khi đảo chiều consumer/producer

### 15.1. Đảo hai phía ở request

Sai:

```groovy
customerId: $(consumer('cust-123'),
              producer(regex('cust-[0-9]{3}')))
```

Trong request, provider generated test cần một **input mẫu**, không phải một regex mang ý nghĩa matcher cho input. Stub lại bị khóa `cust-123` thay vì cho phép các giá trị hợp lệ. Cấu hình này có thể khiến generation lỗi, hoặc tạo artifacts không đúng ý định tùy version.

Đúng về mặt thiết kế:

```groovy
customerId: $(consumer(regex('cust-[0-9]{3}')),
              producer('cust-123'))
```

### 15.2. Đảo hai phía ở response

Sai:

```groovy
orderId: $(consumer(regex('ord-[0-9]{4}')),
           producer('ord-1001'))
```

Trong response, stub cần một **giá trị phản hồi cụ thể**, còn provider test cần matcher cho ID thực sinh. Đảo chiều có thể khiến stub không có ví dụ đúng hoặc verifier yêu cầu giá trị không mong muốn.

Đúng:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('ord-1001'))
```

### 15.3. Literal không thuộc matcher

Sai:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('transaction-1'))
```

Response stub đưa một giá trị không thuộc miền giá trị provider được phép trả. Hãy dùng giá trị minh họa hợp pattern và nghiệp vụ.

### 15.4. Matcher quá lỏng

`regex('.*')` cho ID có thể chấp nhận empty string hoặc dữ liệu sai format. Đây không phải “hợp đồng linh hoạt” nếu consumer dựa vào prefix/length của ID.

### 15.5. Matcher quá chặt

Một mã order thực được thiết kế có thể dài 8 hoặc 12 chữ số, nhưng contract regex chỉ cho phép đúng 4 chữ số. Provider verification fail dù API mới vẫn tương thích với consumer. Hãy dựa vào miền giá trị được công bố thay vì một ví dụ tình cờ.

### 15.6. Giá trị deterministic nhưng data state không deterministic

Test gửi `cust-123` nhưng dataset test chưa tạo customer đó; hoặc ID producer thay đổi mỗi lần dù response DSL khóa exact. Đây là lỗi fixture/test setup, không nhất thiết là lỗi contract.

### 15.7. Dùng two-sided để che breaking change

Provider đổi `amountMinor` sang `amountMajor` nhưng DSL chỉ nới type matcher; consumer có thể parse cùng kiểu number rồi tính sai. Two-sided values không thay thế semantics, versioning hoặc migration.

## 16. Phân biệt consumer/producer trong SCC với Pact DSL

Hai hệ sinh thái đều phục vụ contract testing, nhưng cách xây artifacts khác nhau:

| Khía cạnh | Spring Cloud Contract DSL | Pact JVM |
|---|---|---|
| Contract source | Groovy/YAML DSL thường gắn với producer/repository contracts | Consumer tests sinh Pact interactions |
| Hai-sided values | Có thể khai báo `consumer(...)` và `producer(...)` trong cùng field | Examples và matching rules trong Pact, không dùng cùng cú pháp SCC |
| Provider verification | Sinh JUnit tests từ contract | Pact verifier đọc Pact và replay interactions |
| Consumer stub | Stub mappings/JAR từ DSL | Pact mock server cho consumer test |
| Distribution | Artifact repository/Stub Runner | Pact Broker lưu Pact và verification records |
| Deployment gate | Cần policy/evidence của dự án | Broker hỗ trợ `can-i-deploy` dựa vào records phù hợp |

Không chuyển nguyên cú pháp `$(consumer(...), producer(...))` vào Pact JSON hoặc Pact JVM DSL. Với Pact, consumer tạo mock server behavior và matchers khi viết Pact test, provider verifier sử dụng Pact content để kiểm tra provider.

Ngược lại, một SCC stub JAR publish lên Maven repository không tự trở thành một Pact trên Pact Broker. Nếu dự án dùng cả hai, cần quy định phần API nào dùng SCC, phần nào dùng Pact và làm rõ bằng chứng tương thích của mỗi luồng.

## 17. Chiến lược kiểm thử: hai phía chưa phải toàn bộ coverage

Two-sided values giúp thống nhất **mẫu và matcher** nhưng không tự bảo đảm mọi giá trị thuộc regex đều được provider xử lý đúng.

Ví dụ consumer stub chấp nhận `cust-001` đến `cust-999` theo pattern, trong khi generated provider test chỉ gửi `cust-123`. Provider có thể vô tình xử lý tốt `cust-123` nhưng lỗi với `cust-999` vì dữ liệu biên hoặc validation.

Vì vậy cần bổ sung:

1. **Consumer Pact/Stub Runner tests:** client gửi những values thực sự dùng trong production.
2. **Provider generated contract tests:** verify API với các representative examples và states.
3. **Provider unit/integration tests:** test validation, boundary, forbidden/unknown IDs, database constraints.
4. **Semantic tests:** unit/currency/timezone/enum meaning nếu API có dữ liệu mang semantics phức tạp.
5. **CI compatibility controls:** provider tests chạy thật; stub artifact chỉ publish sau verification theo policy.
6. **Release gate:** đánh giá đúng versions deployed theo cơ chế Broker hoặc quy trình compatibility mà tổ chức sử dụng.

Không nên sinh quá nhiều interactions chỉ để kiểm thử mọi giá trị của một regex; đó là trách nhiệm phù hợp hơn của unit/property-based tests. Contract tập trung vào các interactions consumer thực sự phụ thuộc.

## 18. Thiết kế test dữ liệu: giá trị mẫu không được gây false confidence

Một lỗi tinh vi xảy ra khi giá trị mẫu trùng với giá trị business đặc biệt:

- Amount 0 không bộc lộ lỗi major/minor currency unit.
- Customer ID mẫu luôn tồn tại, che lỗi xử lý missing customer.
- Timestamp cố định đúng lúc 00:00 không bộc lộ timezone offset.
- Response status luôn CREATED, nhưng provider có nhánh FAILED chưa được consumer kiểm tra.

Khi chọn producer input và consumer response example:
- Dùng ví dụ đại diện cho scenario được mô tả.
- Chọn giá trị phân biệt các semantics dễ nhầm.
- Có fixture riêng cho success và error interactions.
- Không dùng production PII, secrets hoặc tài khoản thật.
- Đảm bảo example thuộc matching domain.
- Nếu response dynamic, matcher cần phản ánh API invariant.
- Kiểm tra behavior ở biên bằng test bổ sung.

Ví dụ một API hỗ trợ cả CREATED và REJECTED cần hai interactions nếu consumer sử dụng cả hai outcomes, thay vì một matcher chấp nhận mọi status.

## 19. Cấu hình Gradle và quản lý stub artifacts

Một producer Java/Spring có thể dùng Spring Cloud Contract Gradle plugin để sinh tests và stubs. Cấu hình khái niệm:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<boot-version>'
    id 'io.spring.dependency-management' version '<dependency-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Version placeholders phải được thay bằng một tổ hợp Spring Boot/Gradle/SCC tương thích; quản lý Spring Cloud dependency versions theo BOM/release train phù hợp. Với project thật, có thể cần thêm `spring-boot-starter-web` và các test dependencies.

Các task thường dùng:

```bash
./gradlew generateContractTests
./gradlew test
./gradlew verifierStubsJar
```

Không coi stub JAR được tạo là bằng chứng provider đã PASS nếu test task bị skip hoặc fail. Trong CI, cần kiểm tra generated test count, result reports, đúng contract source và artifact version. Stub publication phải đi sau verification gate theo policy.

### 19.1. Versioned stub không được âm thầm thay nội dung

Nếu consumer test dùng `orders-api:1.4.0:stubs`, một người không nên overwrite JAR cùng version với matching rules khác. Version/artifact immutability giúp truy vết contract mà consumer đã dùng. Khi DSL thay đổi request/response semantics, cần cập nhật artifact version và chạy lại compatibility workflows liên quan.

## 20. Runbook xử lý lỗi giá trị hai phía

| Triệu chứng | Nguyên nhân có thể | Điều tra/sửa |
|---|---|---|
| Stub chỉ match một request ID dù muốn match nhiều | Request consumer-side đặt literal | Dùng matcher cho miền request hợp lệ |
| Generated provider test tạo request không xác định | Request producer-side dùng matcher/giá trị sai | Cung cấp literal example hợp lệ |
| Provider test fail vì ID response thay đổi | Response producer-side khóa exact value | Dùng matcher đúng semantics nếu ID dynamic |
| Consumer test nhận response không hợp format | Response consumer-side example sai | Chọn ví dụ thuộc matching domain |
| Generated test nhận 404 | Fixture không có producer request value | Seed đúng provider state |
| Stub test PASS nhưng provider test FAIL | Consumer mapping không kiểm tra implementation | Sửa provider/fixture/contract, không suy từ stub PASS |
| Provider test PASS nhưng consumer parse fail | Client không được chạy trong provider test | Chạy consumer stub test với client thật |
| Regex chấp nhận ID rỗng | Matcher quá rộng | Ràng buộc prefix/format/length |
| Money vẫn đúng kiểu nhưng sai scale | Semantics không được bảo vệ | Test unit/rounding/conversion và versioning |
| Generated test không có source | Plugin không đọc DSL hoặc DSL lỗi | Kiểm tra contractsDslDir, plugin version, DSL syntax |
| Stub JAR thiếu interaction | Generation/package sai | Xem stub mappings và task outputs |
| CI xanh với 0 generated tests | Source set/test discovery sai | Kiểm tra test reports và task graph |

### 20.1. Thứ tự debug

```text
Contract DSL có được nhận?
  |
  +-- Không -> directory / DSL syntax / plugin version
  |
  +-- Có -> generated test dùng request example đúng?
               |
               +-- Không -> request producer-side
               |
               +-- Có -> stub request matcher đúng?
                            |
                            +-- Không -> request consumer-side
                            |
                            +-- Có -> provider response matcher đúng?
                                         |
                                         +-- Không -> response producer-side
                                         |
                                         +-- Có -> stub response example đúng?
                                                      |
                                                      +-- Không -> response consumer-side
                                                      |
                                                      +-- Có -> fixture / client / provider behavior
```

Tách bốn vị trí giúp tránh sửa ngược vai trò. Nếu vấn đề chỉ là database state, không cần thay đổi consumer matcher.

## 21. Bài tập: đọc đúng consumer và producer

### Bài tập A — customer ID

```groovy
customerId: $(consumer(regex('cust-[0-9]{3}')),
              producer('cust-123'))
```

Hỏi: stub có nên nhận `cust-456` không, và generated producer test gửi gì?

**Đáp án:** nếu các điều kiện request còn lại khớp, stub nhận `cust-456` vì regex hợp lệ. Generated producer test gửi `cust-123`.

### Bài tập B — response order ID

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('ord-1001'))
```

Hỏi: provider thật trả `ord-9821` có hợp lệ không? Stub trả gì?

**Đáp án:** response provider hợp lệ theo matcher; stub trả `ord-1001` cho consumer.

### Bài tập C — cặp ví dụ không nhất quán

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('x-7'))
```

**Đáp án:** giá trị stub `x-7` không thuộc miền provider-side matcher. Sửa example hoặc làm rõ domain contract nếu format thực tế khác.

### Bài tập D — giá trị exact

```groovy
status: "CREATED"
```

**Đáp án:** cả provider verification và stub dùng semantics exact `CREATED`. Không cần two-sided expression nếu không có yêu cầu khác.

### Bài tập E — lỗi fixture

Generated test dùng `cust-123` nhưng provider database chỉ có `cust-987`.

**Đáp án:** chuẩn bị đúng fixture cho producer request value, thay vì sửa matcher consumer để che dữ liệu test thiếu.

## 22. Checklist trước khi công bố contract

- [ ] Đã xác định rõ consumer và producer trong integration.
- [ ] Contract mô tả đúng method, path, query, headers và body.
- [ ] Phân biệt request consumer-side matcher với request producer-side value.
- [ ] Phân biệt response producer-side matcher với response consumer-side value.
- [ ] Request producer example thuộc miền request consumer matcher.
- [ ] Response consumer example thuộc miền response producer matcher.
- [ ] Không dùng matcher nếu exact value mới là yêu cầu nghiệp vụ.
- [ ] Không dùng regex quá rộng cho identifier, enum hoặc dữ liệu quan trọng.
- [ ] Các values động chỉ được nới theo đúng invariants consumer cần.
- [ ] Provider fixture chuẩn bị đủ dữ liệu cho request example.
- [ ] Generated tests thực sự chạy với Spring Test target đúng.
- [ ] Stub mappings được sinh và có request/response như ý định.
- [ ] Consumer test dùng client thật chứ không chỉ tự gọi mock bằng request hardcode.
- [ ] Provider test xác minh implementation thật, không chỉ stub.
- [ ] Error interactions và semantic boundaries được bổ sung khi consumer cần.
- [ ] Không commit secrets/PII vào contract examples.
- [ ] Không sửa generated artifacts thay cho DSL nguồn.
- [ ] CI chặn stub publication khi provider verification chưa đạt theo policy.
- [ ] Stub artifacts được version và không bị overwrite âm thầm.
- [ ] Không nhầm SCC DSL với Pact JVM DSL/Pact Broker evidence.
- [ ] Nếu thay đổi semantics, đánh giá compatibility/versioning trước deploy.

## Kết luận

Trong một hợp đồng HTTP Spring Cloud Contract, `consumer(...)` và `producer(...)` cho phép diễn đạt hai nhu cầu kiểm thử của cùng một field. **Ở request**, phía consumer thường là matcher để stub chấp nhận những request hợp lệ, còn phía producer là một giá trị cụ thể cho generated provider test. **Ở response**, phía producer thường là matcher để kiểm tra output thật của implementation, còn phía consumer là một giá trị mẫu ổn định mà stub trả về.

Cặp ví dụ/matcher này phải nhất quán: request example phải thuộc miền request được phép và response stub example phải thuộc miền response provider được phép. Khi kết hợp đúng DSL, provider state, generated JUnit tests, stub mappings và consumer tests trong Java/Spring, nhóm có thể kiểm tra hợp đồng đủ linh hoạt với dữ liệu động nhưng vẫn bảo vệ những yêu cầu nghiệp vụ mà consumer thật sự phụ thuộc. SCC hai-sided values là công cụ diễn đạt contract, không thay thế kiểm thử semantic boundaries, versioning và CI/CD release gates.

