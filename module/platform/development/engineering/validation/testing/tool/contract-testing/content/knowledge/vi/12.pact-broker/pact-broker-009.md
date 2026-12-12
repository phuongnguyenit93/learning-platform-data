# Phân biệt nội dung hợp đồng thay đổi với phiên bản ứng dụng thay đổi

Một nhóm phát hành `checkout-service` từ commit `c10` lên `c11` sau khi sửa màn hình thanh toán, nhưng HTTP request gửi tới `pricing-service` hoàn toàn không đổi. Ở lần khác, chỉ một dòng trong mã gọi API đổi đường dẫn từ `/v1/quotes` thành `/v2/quotes`: hợp đồng thay đổi rõ ràng dù commit mới có vẻ rất nhỏ. Một lần nữa, `pricing-service` được refactor sâu, thay database và cơ chế cache, nhưng vẫn trả đúng giao diện HTTP đã cam kết.

Ba thay đổi trên đều làm **phiên bản ứng dụng** thay đổi, nhưng chỉ một số làm **nội dung hợp đồng** thay đổi. Nếu không phân biệt được hai khái niệm, nhóm dễ:

- Publish cùng một pact rồi tưởng đã kiểm tra xong provider mới.
- Đổi pact nhưng dùng lại application version cũ, làm mất khả năng truy vết.
- Xem mọi pact file khác byte là breaking change.
- Tưởng rằng số version tăng có nghĩa contract đã thay đổi.
- Kết luận an toàn triển khai chỉ vì consumer và provider đều có build xanh riêng.
- Bỏ qua consumer cũ đang chạy ở production khi provider triển khai code mới.

Bài thuộc chương **Pact Broker** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Ngữ cảnh là phát triển Java/Spring với Pact JVM, xác minh provider, quản lý pact và phiên bản trên Pact Broker, cùng CI/CD. Mục tiêu không chỉ là giải thích khái niệm mà còn thiết kế quy trình publish, verification và deploy có thể truy vết.

> **Nguyên tắc:** Version ứng dụng trả lời **“bản build/code nào?”**; nội dung pact trả lời **“consumer đang kỳ vọng điều gì từ provider?”**; verification result trả lời **“provider version nào đã chứng minh được điều đó?”**.

## 1. Ba loại định danh cần tách bạch

Trong Pact Broker, hãy phân biệt tối thiểu ba thứ:

| Khái niệm | Đại diện cho | Ví dụ | Điều không thể kết luận chỉ từ nó |
|---|---|---|---|
| **Consumer application version** | Một bản build hoặc revision của ứng dụng tiêu thụ API | `checkout-service@c11` | Pact khác bản trước hay không |
| **Provider application version** | Một bản build hoặc revision của ứng dụng cung cấp API | `pricing-service@p27` | Provider có tương thích với pact mới hay không |
| **Pact content / contract revision** | Tập interactions, expected bodies, headers và matching rules giữa hai bên | Pact có `POST /v1/quotes` và `status=201` | Bản ứng dụng nào đã publish hoặc verify nội dung đó |

Ngoài ra cần xét:

- **Consumer/provider branch:** nhánh phát triển để lựa chọn các pact/version phù hợp.
- **Deployment environment:** version nào thực sự đang chạy trong `test`, `staging`, `production`.
- **Verification result:** kết quả provider verification với một **nội dung pact** và một **provider application version** trong bối cảnh xác minh cụ thể.

Một pact file không phải application binary. Một commit SHA không phải là contract hash. Một kết quả `SUCCESS` của provider trên pact cũ không tự động trở thành bằng chứng rằng pact mới đã được xác minh.

### 1.1. Minh họa quan hệ nhiều-nhiều

```mermaid
flowchart LR
    C10["checkout@c10"] --> A["Pact content A"]
    C11["checkout@c11"] --> A
    C12["checkout@c12"] --> B["Pact content B"]
    A --> V1["Verification: pricing@p20 PASS"]
    A --> V2["Verification: pricing@p21 PASS"]
    B --> V3["Verification: pricing@p21 FAIL"]
    B --> V4["Verification: pricing@p22 PASS"]
```

Hai consumer versions `c10` và `c11` có thể tham chiếu **cùng nội dung A**. Provider version `p21` có thể **pass A** nhưng **fail B**. Điều này bình thường vì tính tương thích là một quan hệ giữa hai bên, không phải thuộc tính riêng của version number.

## 2. Nội dung hợp đồng được hiểu như thế nào?

Trong Pact HTTP, contract là tập những **interaction mà consumer khai báo** và các rules mô tả chúng. Ví dụ:

```json
{
  "description": "checkout requests a quotation",
  "providerState": "SKU-42 is available",
  "request": {
    "method": "POST",
    "path": "/v1/quotes",
    "body": {
      "sku": "SKU-42",
      "quantity": 2
    }
  },
  "response": {
    "status": 201,
    "body": {
      "quoteId": "Q-100",
      "currency": "VND"
    }
  }
}
```

Đây là **mô hình rút gọn để giải thích**, không phải file Pact đầy đủ hoặc JSON schema được copy vào công cụ. Pact thật còn có metadata, HTTP headers, matching rules, provider states và các interaction fields tùy specification version.

Nội dung pact có thể thay đổi vì:

1. Thêm, xóa hoặc sửa HTTP interaction.
2. Đổi request method, path, query, header hoặc body.
3. Đổi expected response status, header hoặc body.
4. Đổi matcher: exact `"VND"` thành `stringType`; hoặc regex ID từ `^Q-[0-9]+$` thành pattern khác.
5. Thêm hoặc đổi message interaction, payload/metadata trong asynchronous messaging.
6. Thay đổi giá trị ví dụ, metadata hoặc cách sinh pact file, ngay cả khi yêu cầu nghiệp vụ không đổi.

**Không phải mọi thay đổi nội dung pact đều phá vỡ tương thích.** Đổi ID ví dụ từ `Q-100` sang `Q-200` trong một field đã dùng regex format có thể không làm thay đổi tập response được chấp nhận. Ngược lại, đổi matching rule từ exact sang type matcher có thể thay đổi tập response được chấp nhận dù giá trị ví dụ vẫn như cũ.

### 2.1. “File thay đổi” và “ngữ nghĩa hợp đồng thay đổi” cũng khác nhau

Có ít nhất ba tầng thay đổi:

| Tầng | Ví dụ | Ý nghĩa |
|---|---|---|
| Bytes/text file pact khác | Metadata được sinh khác, thứ tự biểu diễn thay đổi | Chưa đủ để kết luận API behavior khác |
| Matching rule/interaction khác | Thêm header bắt buộc, đổi path, đổi regex | Có thể thay đổi điều kiện tương thích |
| Consumer dependency thực sự khác | Consumer bắt đầu yêu cầu thêm `discountAmount` | Có thay đổi nhu cầu giao tiếp, cần phối hợp provider |

Vì thế, khi review diff phải xem **interaction và matching rules sau khi sinh**, không chỉ tính byte count hay nhìn số version tăng.

## 3. Pact Broker liên hệ pact content với application version ra sao?

Khi consumer pipeline publish pact, Broker nhận:

- Tên consumer pacticipant, ví dụ `checkout-service`.
- Tên provider pacticipant, ví dụ `pricing-service`.
- **Consumer application version**, ví dụ commit SHA `c11`.
- Nội dung pact mà consumer test đã sinh.
- Thông tin branch hoặc metadata version khác nếu workflow hỗ trợ và được cung cấp.

Broker quản lý những mối quan hệ đó để trả lời câu hỏi: **version cụ thể của consumer này đang khai báo yêu cầu gì đối với provider?**

Ví dụ:

```text
Consumer: checkout-service
Consumer version: c11
Branch: main
Provider: pricing-service
Pact content: A
```

Commit `c12` ra đời và sinh lại **cùng nội dung A**:

```text
Consumer: checkout-service
Consumer version: c12
Branch: main
Provider: pricing-service
Pact content: A
```

Consumer application version đã thay đổi từ `c11` sang `c12`, nhưng pact content vẫn là A. Trên phương diện tương thích nội dung, consumer không đặt ra thêm kỳ vọng mới.

### 3.1. Nội dung giống nhau có thể được Broker nhận diện và tái sử dụng

Pact Broker phân biệt **pact version theo nội dung** với **application version của consumer**. Về mặt ý tưởng, những lần publish nội dung giống nhau có thể liên kết nhiều consumer versions tới một nội dung pact đã được lưu, thay vì coi mỗi commit là một yêu cầu hợp đồng mới.

Cần tránh mô tả quá mức về thuật toán lưu trữ hoặc khả năng tự động reuse verification result: chi tiết tối ưu, nhận dạng nội dung, selectors và chiến lược verification phụ thuộc phiên bản Broker/client cũng như cấu hình pipeline. Ý nghĩa đối với người dùng là: **cùng contract có thể gắn với nhiều consumer application versions**.

### 3.2. Không publish pact mới dưới application version cũ

Một application version nên định danh **duy nhất một bản build/revision có thể truy vết**. Nếu code consumer đã đổi từ `c11` sang `c12`, không publish pact mới bằng `--consumer-app-version c11` chỉ để “giữ nguyên version contract”.

Vì sao nguy hiểm?

- Broker không còn ánh xạ đáng tin từ version tới binary đã chạy.
- Khi kiểm tra production, không biết pact nào đại diện cho deployed consumer.
- Một version ứng dụng trông như đã có nhiều tập expectations không thống nhất.
- Kết quả verification và triển khai trở nên khó diễn giải.

**Version ứng dụng tăng theo code/build, không phải chỉ tăng khi pact đổi.**

## 4. Ví dụ bốn commit consumer nhưng chỉ hai nội dung pact

Giả sử `checkout-service` có lịch sử:

| Commit/version | Thay đổi trong code | Pact sinh ra | Lý do |
|---|---|---|---|
| `c100` | Dùng `POST /v1/quotes` | **A** | Baseline |
| `c101` | Refactor UI và logging, HTTP client không đổi | **A** | Không thay giao tiếp |
| `c102` | Thêm gửi header `X-Market: VN` | **B** | Request contract đổi |
| `c103` | Sửa memory leak và metrics | **B** | Không thay giao tiếp |

Biểu diễn:

```text
Application version    c100    c101    c102    c103
Pact content             A       A       B       B
                        └───same──┘      └──same──┘
```

Điểm rút ra:

- `c101` vẫn phải có **application version mới** khi build/deploy.
- `c101` không nhất thiết cần provider sửa code, vì pact A không đổi.
- `c102` cần provider verification đối với pact B để biết provider có hiểu header mới không.
- `c103` cần được publish với version `c103` nếu pipeline quản lý tương thích cho build đó, dù nội dung giống B.

**Không suy rằng Pact B chắc chắn breaking.** Nếu provider hiện tại đã hỗ trợ header mới, B vẫn verify thành công. Định nghĩa breaking phụ thuộc provider behavior và tập các consumer đang chạy.

## 5. Provider version thay đổi mà contract không đổi

Đây là tình huống hay bị bỏ sót.

`pricing-service` thay đổi:

- Từ JPA sang jOOQ.
- Tối ưu SQL và cache.
- Thêm tracing.
- Refactor controller/service.
- Nâng dependency Spring Boot.
- Sửa thuật toán giảm giá mà không đổi wire schema, nhưng có thể đổi **giá trị nghiệp vụ**.

Đội provider publish build `p200` rồi `p201`. Consumer vẫn ở `c101` với pact content A.

```text
Consumer: checkout@c101 ── requires Pact A
                           |
pricing@p200 ───────────── verify A: PASS
pricing@p201 ───────────── verify A: ? phải có bằng chứng
```

**Version provider mới phải được đánh giá**, vì có thể đã vô tình thay hành vi HTTP dù không có consumer nào đổi pact.

Nếu provider mới trả `currency="USD"` thay `"VND"` hoặc bỏ `quoteId`, cùng pact A sẽ phát hiện mismatch. Nếu nâng cấp làm serialization đổi numeric field sang string, provider verification cũng có thể fail.

Vì vậy:

> Nội dung pact không đổi **không có nghĩa** mọi provider version mới tự động tương thích.

Có thể tổ chức pipeline thông minh để tránh xác minh thừa trong những điều kiện nhất định, nhưng quyết định deploy phải dựa trên **verification evidence hợp lệ** theo Broker/workflow và chính sách của nhóm, không tự gán PASS cho version mới.

## 6. Phân biệt ba câu hỏi “có thay đổi không?”

Khi có một commit mới, phải hỏi ba câu riêng:

| Câu hỏi | Đo ở đâu? | Nếu câu trả lời là Có |
|---|---|---|
| **Application version đổi?** | Build ID, commit SHA, tag immutable | Publish và record version ứng dụng mới |
| **Pact content đổi?** | Diff interactions/matching rules do consumer test sinh | Điều tra tác động và yêu cầu verification phù hợp |
| **Compatibility outcome đổi?** | Provider verification trên các version liên quan | Có thể cần sửa provider/consumer hoặc dừng deploy |

Ba biến không bị khóa cứng với nhau.

### 6.1. Bảng tình huống

| Consumer app | Pact content | Provider app | Kết luận ban đầu |
|---|---|---|---|
| Đổi | Không đổi | Không đổi | Consumer mới dùng contract cũ; vẫn cần ánh xạ version đúng |
| Đổi | Đổi | Không đổi | Phải biết provider hiện tại có đáp ứng contract mới không |
| Không đổi | Không đổi | Đổi | Provider mới cần chứng minh tiếp tục hỗ trợ các pact có liên quan |
| Đổi | Đổi | Đổi | Phải xét compatibility của cặp version, không suy từ commit mới |
| Không đổi | Đổi | Không đổi | Dấu hiệu đáng kiểm tra: pact được sinh lại từ cùng binary/config khác hay metadata/versioning bị sai |
| Đổi | Không đổi | Đổi | Hai app thay version, nhưng kỳ vọng giao tiếp như cũ; vẫn cần kết quả tương thích đúng version |

Trong workflow đáng tin, **một deployed application version phải tương ứng với artifact thực**. Việc cùng source commit nhưng build khác cấu hình có thể cần build/version identity riêng nếu hành vi giao tiếp thay đổi. Không ép mọi artifact khác nhau cùng mang một version chỉ vì Git SHA giống nhau.

## 7. Một ví dụ Pact JVM Java/Spring: code thay đổi và contract đổi

Giả sử consumer dùng Spring `RestClient`:

```java
record QuoteRequest(
    String sku,
    int quantity
) {}

record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency
) {}

final class PricingClient {
    private final RestClient http;

    PricingClient(String baseUrl) {
        this.http = RestClient.create(baseUrl);
    }

    QuoteResponse createQuote(QuoteRequest request) {
        return http.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

Pact consumer interaction:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact createQuote(PactDslWithProvider p) {
        return p
            .given("SKU-42 is quotable")
            .uponReceiving("checkout creates a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringMatcher("quoteId", "^Q-[0-9]+$", "Q-100")
                .numberType("amount", 250000)
                .stringValue("currency", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createQuote")
    void createsQuoteUsingRealClientAdapter(MockServer server) {
        PricingClient client = new PricingClient(server.getUrl());

        QuoteResponse response = client.createQuote(
            new QuoteRequest("SKU-42", 2)
        );

        assertEquals("VND", response.currency());
    }
}
```

Đây là **ví dụ định hướng** dùng Pact JVM/JUnit 5 và Spring Framework 6.1+; các imports/dependencies được lược bỏ. Cần dùng API Pact DSL/target phù hợp với phiên bản đang ghim. `integerType("quantity", 2)` kiểm tra kiểu số nguyên, không nhất thiết khóa chính xác quantity 2; nếu nghiệp vụ bắt buộc là 2 trong interaction này, matcher exact phù hợp hơn.

### 7.1. Commit A: đổi logging, pact không đổi

```java
QuoteResponse createQuote(QuoteRequest request) {
    log.debug("Creating quote for SKU {}", request.sku());

    return http.post()
        .uri("/v1/quotes")
        // ... HTTP interaction giữ nguyên ...
        .retrieve()
        .body(QuoteResponse.class);
}
```

Mã thay đổi, artifact version thay đổi, nhưng **yêu cầu về provider không thay đổi**. Khi consumer Pact test sinh lại pact, interaction/matchers vẫn giống trước.

### 7.2. Commit B: đổi path, pact thay đổi

```java
return http.post()
    .uri("/v2/quotes")
    // ...
```

Nếu Pact interaction vẫn khai báo `/v1/quotes`, consumer test nên fail vì client gửi path khác. Khi nhóm đã quyết định API V2 và consumer thật sự cần đường dẫn mới, phải sửa Pact interaction thành `/v2/quotes`, sinh pact mới và xác minh provider.

**Không sửa pact độc lập với code consumer chỉ để “đi trước” API mới** nếu chưa có test chứng minh consumer production adapter dùng interaction đó. Pact là hợp đồng phát sinh từ hành vi mà consumer thực sự thực hiện.

### 7.3. Commit C: đổi matching rule mà không đổi runtime request

Nếu đổi:

```java
.stringValue("currency", "VND")
```

thành:

```java
.stringType("currency", "VND")
```

runtime request của consumer có thể không đổi, nhưng **contract expectation đối với provider đã nới lỏng**: provider có thể trả một string khác `VND` và vẫn pass rule kiểu. Việc sửa test DSL cũng có thể làm nội dung pact đổi, thậm chí khi code client không đổi.

Quyết định nới matcher phải dựa trên consumer có thật sự xử lý được các loại tiền tệ khác hay không. Nếu consumer chỉ xử lý VND, đây có thể là thay đổi **làm yếu contract**, không phải cải tiến.

## 8. Kiểm chứng pact thực sự sinh ra thay vì đoán từ source code

Một build consumer điển hình:

```text
Checkout source commit c102
    |
    v
Pact consumer tests gọi HTTP client production
    |
    v
Pact JSON artifact được sinh
    |
    v
Publish Pact + consumer application version c102 + branch main
```

Để đánh giá thay đổi nội dung, so sánh **artifact pact được sinh ra** và phần interactions/matching rules, không chỉ kiểm tra diff Java.

Các lý do:

- Một sửa đổi code có thể không đi qua interaction nào đang test.
- Pact DSL có thể đổi nhưng client production không đổi.
- Values được sinh ngẫu nhiên khiến pact thay đổi vô ích.
- Metadata/specification thay đổi do nâng Pact JVM có thể làm file khác dù API semantics gần như giữ nguyên.
- Hai cách biểu diễn JSON có thể khác bytes nhưng cùng tập giá trị được chấp nhận.

### 8.1. Cẩn thận với dữ liệu ngẫu nhiên trong pact

Không nên tạo giá trị ví dụ không ổn định mỗi lần chạy:

```java
String quoteId = "Q-" + System.nanoTime();

new PactDslJsonBody()
    .stringMatcher("quoteId", "^Q-[0-9]+$", quoteId);
```

Mặc dù regex vẫn là `^Q-[0-9]+$`, **example value thay đổi** và có thể khiến nội dung pact được sinh khác giữa các build không có thay đổi hành vi. Hãy dùng ví dụ xác định:

```java
new PactDslJsonBody()
    .stringMatcher("quoteId", "^Q-[0-9]+$", "Q-100");
```

Tương tự, tránh hardcode `Instant.now()` trong pact example; dùng timestamp cố định, matcher phù hợp hoặc provider state generators khi cần.

Mục tiêu là giảm **contract churn không có ý nghĩa**, để diff pact phản ánh thay đổi đáng review.

## 9. Pact Broker và nhận diện nội dung: không tự đặt “version hợp đồng” thay cho application version

Một số nhóm đặt tên:

```text
checkout-v1-contract.json
checkout-v2-contract.json
```

rồi nghĩ rằng đây là đủ để Broker hiểu quan hệ triển khai. Thực tế cần phân biệt:

- File name không phải consumer application version.
- Một cặp consumer/provider có thể có nhiều revisions của pact.
- Consumer ứng dụng thường được phát hành nhiều lần mà cùng nội dung pact.
- Pact Broker quản lý pact content associations và kết quả verification dựa trên metadata publish/verify, không chỉ dựa tên file.

Khi nói “pact content version”, hãy xem đó là **danh tính/nội dung một revision của pact** trong Broker, không phải application semantic version do nhóm tự gắn nhãn nếu không có quy ước rõ.

### 9.1. Content identity không thay thế compatibility

Ngay cả khi hai consumer versions `c101` và `c102` cùng pact A:

- `pricing@p20` verify A thành công là một bằng chứng cho A trên provider đó.
- `pricing@p21` có thể khác behavior và cần được đánh giá.
- Nếu pact B đã thay đổi, cần kết quả của B, không lấy kết quả A làm bằng chứng cho B.

Một số Broker/client workflows có khả năng tránh verify trùng hoặc nhận diện kết quả tương đương khi nội dung không đổi, nhưng **đừng suy ra quy tắc tái sử dụng chung cho mọi phiên bản/cấu hình**. Đường ra quyết định vẫn phải là kết quả tương thích mà hệ thống ghi nhận cho cặp application versions được chọn.

## 10. Version bất biến: commit SHA, build ID và semantic version

Application version nên hỗ trợ truy vết tới artifact có thể deploy.

| Cách định danh | Ví dụ | Ưu điểm | Điều cần tránh |
|---|---|---|---|
| Git commit SHA | `c102abcd...` | Dễ truy về source revision | Cùng commit nhưng build khác config có thể cần phân biệt |
| CI build ID | `checkout-20261212.58` | Gắn chính xác build artifact | Phải giữ mapping tới commit |
| Semantic version | `2.13.0` | Dễ hiểu cho release | Không dùng lại tag đã phát hành |
| Image digest | `sha256:...` | Gắn với image bytes | Cần quy ước ánh xạ tới version dùng với Broker |

Có thể dùng một chuỗi version kết hợp thông tin commit/build, miễn là:

1. Không tái sử dụng identifier cho các artifact giao tiếp khác nhau.
2. Consumer publish pact từ **chính build/version** sẽ được triển khai.
3. Provider publish verification result từ **chính provider build/version** được kiểm tra.
4. Deployment recording dùng đúng version đó.

### 10.1. Không sử dụng tên branch như application version

`main` hoặc `release/2.x` thường là **branch**, không phải immutable application version. Nhiều commits đi qua một branch; nếu mọi build đều publish dưới `--consumer-app-version main`, mất lịch sử và khả năng xác định deployed artifact.

Branch metadata bổ trợ cho **selector policy**; không thay application version.

## 11. Publish pact đúng version và branch trong CI

Ví dụ pipeline minh họa với Pact Broker CLI; các biến phải do CI inject:

```bash
export PACT_BROKER_BASE_URL="https://pact-broker.example.test"
export PACT_BROKER_TOKEN="<CI_SECRET>"
export CONSUMER_VERSION="$GIT_COMMIT_SHA"
export CONSUMER_BRANCH="$CI_COMMIT_BRANCH"

pact-broker publish ./pacts \
  --consumer-app-version "$CONSUMER_VERSION" \
  --branch "$CONSUMER_BRANCH"
```

Đoạn lệnh minh họa cho shell Linux; thứ tự option/khả năng tự đọc biến môi trường phụ thuộc phiên bản Pact Broker CLI. Không copy literal `<CI_SECRET>` vào repo; dùng secret manager của CI, tránh in token trong logs.

**Ý nghĩa từng trường:**

- `./pacts`: kết quả **consumer Pact test** vừa sinh, không phải một pact file cũ copy tay.
- `--consumer-app-version`: revision của **ứng dụng** đang test.
- `--branch`: nhánh phát triển dùng cho branch-aware selectors/compatibility workflow.
- Broker URL/token: nơi publish và authentication, **không phải version metadata**.

Nếu build `c102` sinh pact giống `c101`, vẫn publish với `CONSUMER_VERSION=c102`. Nhờ đó hệ thống biết version `c102` dùng contract nào, thay vì giả định nó giống `c101` vì commit chỉ sửa UI.

### 11.1. Thứ tự pipeline nên bảo đảm tính đúng

```mermaid
flowchart TD
    A[Checkout commit c102] --> B[Build & Pact consumer tests]
    B --> C{Consumer tests pass?}
    C -->|Không| X[Fail: không publish pact như đã xác minh]
    C -->|Có| D[Publish Pact + version c102]
    D --> E[Provider verification với pact phù hợp]
    E --> F[Publish provider result + version p21]
    F --> G[can-i-deploy theo target environment]
```

Không nên publish một pact thành công giả từ test run thất bại, và không dùng pact của build trước cho một build mới nếu giao tiếp được sửa.

### 11.2. CI rerun cùng version thì sao?

Một build retry với **cùng source/artifact/version** thường sinh cùng pact content. Điều kiện phải kiểm tra là test data và pact example deterministic. Nếu rerun của cùng version sinh pact khác do dữ liệu ngẫu nhiên, workflow publish có thể mâu thuẫn hoặc gây churn; cần sửa nguồn nondeterminism thay vì tiếp tục publish như bình thường.

## 12. Provider verification phải công bố version của provider

Provider version không lấy từ pact của consumer. Nó đến từ build provider thật:

```text
Consumer pact:
  consumer: checkout-service
  consumerVersion: c102
  content: B

Provider verification:
  provider: pricing-service
  providerVersion: p21
  verifies: pact B
  result: PASS / FAIL
```

Một cấu hình ý tưởng của Pact JVM khi dùng Pact Broker có thể bao gồm:

```java
@Provider("pricing-service")
@PactBroker(
    url = "https://pact-broker.example.test"
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 is quotable")
    void quotableSku() {
        fixtures.prepareQuotableSku("SKU-42");
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là skeleton định hướng (lược imports/fixture). Trong dự án thực, phải cung cấp test authentication, pact selectors/branch chính xác và cấu hình **publish verification results** với provider application version tương ứng. Các annotations/property names tùy Pact JVM version.

**Cảnh báo:** chạy local verification PASS nhưng không publish result, hoặc publish với tên/provider version sai, có thể khiến Broker **không có bằng chứng tương thích** cho deployment check. Không sửa pact để chữa thiếu metadata publish.

### 12.1. Provider state phải độc lập và xác định

Dữ liệu test như `SKU-42 is quotable` nên được chuẩn bị trước mỗi interaction, dùng test database/fake outbound adapter thích hợp. Nếu provider v21 trả `404` do fixture chưa tạo SKU, đó là **lỗi setup**, không phải bằng chứng pact B không tương thích về nghiệp vụ.

Cần đọc mismatch, sửa fixture và chạy lại; không đổi expected `201` thành `404` để có result xanh.

## 13. Ma trận tương thích: cặp version mới là đơn vị quyết định

Pact Broker hỗ trợ mô hình compatibility matrix giữa consumer application versions và provider application versions. Hình dung bảng:

| Consumer version | Pact content | Provider `p20` | Provider `p21` | Provider `p22` |
|---|---|---|---|---|
| `c100` | A | PASS | PASS | PASS |
| `c101` | A | PASS | PASS | PASS |
| `c102` | B | Chưa verify | FAIL | PASS |
| `c103` | B | Chưa verify | FAIL | PASS |

Đây là **bảng minh họa**. Trong hệ thống thật, kết quả phải đến từ provider verification được công bố và selection/deployment metadata phù hợp. Không tự tạo PASS cho `c101` hoặc `c103` nếu Broker không có bằng chứng hợp lệ theo workflow sử dụng.

### 13.1. Vì sao cùng pact A nhưng nhiều cột provider?

`pricing@p20` và `pricing@p21` là hai build provider khác nhau. Cả hai có thể pass A vì API behavior không đổi. Nhưng nếu p21 có bug serialization, p21 có thể fail dù p20 pass.

### 13.2. Vì sao pact B fail ở p21 nhưng pass p22?

Giả sử B bắt đầu yêu cầu header `X-Market: VN` và response field `taxAmount`. Provider `p21` chưa hỗ trợ field mới, còn `p22` đã hỗ trợ. Cùng consumer version c102 có outcome khác nhau khi đi với các provider versions.

### 13.3. Matrix không dự đoán tương lai

Nếu chưa có result cho một cặp version, không thể kết luận tương thích chỉ dựa vào:

- version number cao hơn;
- code changes nhỏ;
- unit tests của hai bên đều xanh;
- Pact content giống một version khác mà chưa áp dụng reuse evidence hợp lệ;
- provider runtime đã deploy staging và “trông có vẻ ổn”.

Phải có verification evidence được ghi nhận hoặc một quy tắc compatibility được hệ thống hỗ trợ và vận hành đúng.

## 14. `can-i-deploy` hỏi về environment, không hỏi “pact file mới không?”

Một lệnh triển khai thường cần biết: **nếu đưa ứng dụng version X vào production, liệu nó tương thích với những ứng dụng đang chạy ở đó không?**

Ví dụ dùng Pact Broker CLI khi môi trường `production` được ghi nhận:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Để trả lời có căn cứ, Broker cần metadata về các application versions đang triển khai ở `production` và verification results giữa những phiên bản cần so sánh. Phải có workflow record deployment/release tương ứng, nếu không câu hỏi thiếu dữ liệu.

Sau deploy thành công, workflow có thể ghi nhận:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production
```

Cú pháp CLI và phân biệt record release/deployment cần đối chiếu **phiên bản CLI/Broker và mô hình vận hành môi trường** được dự án chọn.

### 14.1. Hai sai lầm với can-i-deploy

**Sai lầm 1:** “Pact B đã verify trên `pricing@p22`, vậy checkout@c102 deploy được vào production.”

Chỉ đúng khi production (và các dependency liên quan) đã ở những version tương thích, ví dụ `pricing@p22`, hoặc workflow compatibility cho phép. Nếu production vẫn chạy `pricing@p21` và B fail ở p21, kết quả PASS p22 chưa chứng minh c102 deploy an toàn.

**Sai lầm 2:** “Contract content A không đổi, nên provider@p30 deploy được không cần xét consumer.”

Provider p30 vẫn có thể phá behavior A. Cần kiểm tra p30 với các pact version mà các consumer đang chạy yêu cầu, hoặc bảo đảm Broker có evidence hợp lệ theo cấu hình.

## 15. Branch, tags, selectors và version: khác chức năng

Pact Broker có nhiều cơ chế để **chọn pact cần provider verify**, tùy phiên bản và cách quản lý branch/environment.

| Khái niệm | Ví dụ | Dùng để |
|---|---|---|
| Application version | `c102` | Định danh artifact/build cụ thể |
| Branch | `feature/new-discount` | Gắn lịch sử phát triển, chọn pact có liên quan |
| Tag (legacy/một số workflows) | `prod`, `test` | Gắn nhãn version trong workflow cũ |
| Environment | `production` | Mô tả deployed/released application versions |
| Selector | Latest main, deployed/released, matching branch | Chọn tập pact mà provider nên verify |
| Pact content identity | A, B | Nhận biết requirements của contract |

Đừng dùng tag `prod` như ứng dụng version. Đừng suy rằng “latest pact on main” là pact đang chạy production. Một hotfix từ branch release có thể vẫn ở production khi main đã có contract mới chưa triển khai.

### 15.1. Provider nên verify những pact nào?

Với provider CI, thường muốn kết hợp những nguồn như:

- Pact của **consumer versions hiện đang deployed/released** ở các environments cần hỗ trợ.
- Pact **latest trên main** của consumer khi phát triển tích hợp tiếp.
- Pact trên **matching branch** hoặc các branch mới cần kiểm tra theo chính sách.
- Pact **WIP** nếu workflow hỗ trợ và nhóm bật cơ chế đó.

Đây là **chính sách lựa chọn**, không phải điều một đoạn annotation `@PactBroker` tự động làm đúng cho mọi dự án. Selectors cụ thể và cách pending/WIP hoạt động cần được cấu hình và kiểm thử theo phiên bản Broker/provider verifier.

### 15.2. Pending pact không có nghĩa tương thích

Một số workflows dùng pending pacts để **không biến một pact mới chưa được provider hỗ trợ thành lỗi build provider ngay lập tức**. Tuy nhiên, verification result **FAIL vẫn là FAIL**, và không được coi như bằng chứng để `can-i-deploy` cho phép triển khai cặp không tương thích.

Cần phân biệt “provider build không bị chặn bởi pact mới đang trong quá trình phối hợp” với “provider đã đáp ứng pact đó”.

## 16. Xét breaking change trong quan hệ consumer-provider

Cùng một thay đổi pact có thể có ý nghĩa khác nhau:

| Pact diff | Có luôn breaking? | Điều cần xác nhận |
|---|---|---|
| Thêm expected response field `taxAmount` | Có thể breaking | Provider đang deploy có trả field đó không? |
| Thêm request header `X-Market` | Tùy | Provider có hiểu và xử lý giá trị header không? |
| Đổi expected status `200` → `201` | Có thể breaking | Provider status thực và consumer handling |
| Đổi `amount` number → string | Thường có rủi ro lớn | Consumer parser/DTO và provider serializer |
| Thay exact ID bằng regex hợp lệ | Có thể là nới hợp lý | Consumer có thực sự coi ID là biến động không? |
| Thêm response field mà consumer không đọc | Không nhất thiết | Consumer deserializer có chịu extra fields không? |
| Đổi tên provider state trong Pact | Có thể chỉ là thay đổi setup | State handler có được cập nhật? |
| Thêm interaction cho nhánh lỗi mà consumer đã xử lý | Contract content đổi | Provider có hỗ trợ tình huống đó không? |

**Pact diff không tự gán nhãn breaking hay non-breaking.** Provider verification và nhu cầu của consumer mới giúp quyết định compatibility.

### 16.1. “Code không đổi mà pact đổi” vẫn có thể đáng quan tâm

Ví dụ người viết test phát hiện consumer thật sự dựa vào `currency="VND"` nhưng Pact cũ dùng `stringType` quá rộng. Họ sửa thành `stringValue("currency","VND")`, trong khi runtime consumer không đổi.

Pact content đã đổi để **phản ánh đúng một yêu cầu vốn có**. Provider trước đó có thể pass pact cũ nhưng fail pact mới. Đây không phải lỗi của Broker; lỗi nằm ở **hợp đồng ban đầu quá lỏng**, giờ được sửa. Phải đánh giá provider dựa trên ràng buộc thực của consumer và lập kế hoạch sửa theo version đang chạy.

## 17. Những tình huống dễ nhầm và cách phân tích

### 17.1. Version tăng, Pact content không tăng

**Tình huống:** checkout `c50` → `c51` chỉ sửa logging; cả hai publish cùng Pact A.

**Không nên kết luận:** publish c51 là vô ích hoặc Broker phải sinh nội dung contract mới.

**Cách hiểu đúng:** c51 là application version cần truy vết/deploy; Pact A vẫn mô tả nhu cầu giao tiếp của c51.

### 17.2. Provider refactor, Pact content không đổi

**Tình huống:** pricing `p10` → `p11` thay mapper Jackson, pact A do checkout tạo không đổi.

**Không nên kết luận:** pact A đã từng pass p10 thì tự động pass p11.

**Cách hiểu đúng:** kết quả verification phải tương ứng với p11 (hoặc bằng chứng reuse hợp lệ do workflow quản lý), vì p11 có thể serialize khác.

### 17.3. Pact content đổi vì generated example

**Tình huống:** consumer test dùng thời điểm hiện tại làm `occurredAt` example; mỗi build tạo file khác.

**Không nên kết luận:** consumer có yêu cầu mới mỗi ngày.

**Cách hiểu đúng:** trước tiên ổn định test example/matcher; phân biệt semantic contract diff với biến động dữ liệu test.

### 17.4. Pact đổi vì consumer chỉ thêm interaction

**Tình huống:** checkout thêm một nhánh `GET /v1/promotions`, provider pricing chưa có endpoint.

**Không nên kết luận:** provider đang deploy đã phá vỡ contract cũ. 

**Cách hiểu đúng:** consumer mới yêu cầu thêm behavior; cần verify và phối hợp provider release. Pact cũ vẫn có thể pass.

### 17.5. Publish cùng một app version với Pact khác

**Tình huống:** hai CI jobs dùng `--consumer-app-version main` nhưng source commits khác nhau, tạo pact A và B.

**Không nên kết luận:** Broker tự hiểu “main” là latest application version.

**Cách hiểu đúng:** version identity sai. Dùng immutable build/commit version; branch metadata tách biệt.

### 17.6. Can-i-deploy báo thiếu verification nhưng test local pass

**Tình huống:** provider chạy Pact JVM PASS tại máy dev, Broker không thấy result cho `pricing@p42`.

**Không nên kết luận:** contract sai hay matcher quá chặt.

**Cách hiểu đúng:** kiểm tra publish verification result, provider version, Broker URL/auth, selectors và environment/deployment records.

### 17.7. Một Pact có thể được nhiều provider versions verify

**Tình huống:** checkout giữ pact A; pricing triển khai p10/p11/p12.

**Cách hiểu đúng:** một nội dung A có thể có các kết quả verification với từng provider version. Không ép consumer tạo pact mới chỉ vì provider có release.

### 17.8. Nhiều consumer versions có thể cùng pact

**Tình huống:** checkout c100/c101/c102 đều dùng A.

**Cách hiểu đúng:** Broker vẫn phải biết những version ứng dụng nào đang ở môi trường nào. Một pact content identity chung không thay cho deployment history.

## 18. Tích hợp Java/Spring, Pact Broker và Spring Cloud Contract

Pact Broker phát huy giá trị khi consumer/provider có thể publish và đối chiếu các **application versions** độc lập. Đó là lý do đội Java/Spring nên:

1. Chạy Pact consumer tests bằng adapter production (`RestClient`/`WebClient`/Feign) để pact phản ánh HTTP request thật.
2. Sinh pact artifact deterministic, không đưa dữ liệu ngẫu nhiên vào example khi không cần.
3. Publish pact cùng consumer build version và branch.
4. Verify provider thật qua Spring MVC/HTTP target và provider states độc lập.
5. Publish verification result cùng provider build version.
6. Dùng compatibility checks với môi trường triển khai thực sự.
7. Record deployment/release để Broker có dữ liệu trả lời chính xác.

**Spring Cloud Contract** lại có mô hình hợp đồng và artifact/stub riêng tùy workflow. Generated stubs có thể được version theo Maven coordinates (group/artifact/version), còn generated provider tests chứng minh phần provider code đáp ứng contract. Không được suy rằng version của **stub JAR** bằng identity của **Pact content**, hoặc mọi SCC workflow tự có Pact Broker compatibility matrix.

Khi so sánh hai cách tiếp cận, câu hỏi chung là: **artifact nào biểu diễn contract, application version nào đã test artifact đó, và kết quả tương thích được gắn với build nào?** Đừng chỉ so một file JSON Pact với một file Groovy/YAML SCC rồi coi hệ thống quản lý version của hai bên là tương đương.

## 19. Bài thực hành: sáu changesets trên ba nhánh

Một công ty có consumer `checkout-service` và provider `pricing-service`.

Thông tin phát triển:

- `checkout@c31` trên `main` sinh Pact A.
- `checkout@c32` sửa CSS, sinh Pact A.
- `checkout@c33` thêm request header `X-Market: VN`, sinh Pact B.
- `checkout@c34` chỉ sửa log, vẫn sinh Pact B.
- `pricing@p70` verify Pact A PASS nhưng Pact B FAIL.
- `pricing@p71` sửa code đọc `X-Market`, verify A PASS và B PASS.
- Production hiện chạy `checkout@c31` và `pricing@p70`.
- Main branch đã có c34/p71, nhưng hai build này **chưa triển khai**.

### Câu hỏi

1. Có bao nhiêu consumer application versions? Bao nhiêu nội dung Pact khác nhau?
2. Khi c32 được build, có nên publish dưới version c31 vì contract vẫn là A không?
3. Nếu c33 sinh B, liệu chỉ thấy B khác A đã đủ kết luận provider p70 breaking không?
4. Nếu deploy checkout c34 trước khi pricing p71 deploy, nguy cơ gì xảy ra?
5. Nếu deploy pricing p71 trước, điều kiện nào giúp đánh giá an toàn với checkout c31 đang chạy?
6. Việc p71 verify A và B PASS có nghĩa c34 đã deploy production chưa?
7. Sau khi deploy p71, metadata gì cần record để Broker biết production đã đổi?
8. Nếu build p72 chỉ thay logging, có thể gán PASS từ p71 cho p72 bằng suy luận tay không?
9. Nếu Pact B vẫn giữ example body y hệt A nhưng thêm request header matcher, nội dung hợp đồng có thay đổi không?
10. Nếu c34 được tạo từ branch khác nhưng dùng cùng Pact B, branch metadata đóng vai trò gì?
11. Khi can-i-deploy c34 với target production, Broker phải biết các deployed versions nào?
12. Nếu một consumer khác `invoicing-service` cũng tiêu thụ pricing, chỉ verify Pact của checkout đã đủ chưa?

### Hướng phân tích

| Đối tượng | Số lượng | Ghi chú |
|---|---|---|
| Consumer application versions | 4 | c31, c32, c33, c34 |
| Consumer Pact contents | 2 | A và B |
| Provider application versions | 2 | p70 và p71 |
| Provider compatibility với A | p70 PASS, p71 PASS | Cả hai hỗ trợ consumer contract cũ |
| Provider compatibility với B | p70 FAIL, p71 PASS | c33/c34 cần provider version hỗ trợ B |
| Production hiện tại | c31 + p70 | Chưa thể suy ra đã chạy c34/p71 |

Triển khai c34 khi production vẫn ở p70 là không an toàn nếu c34 phụ thuộc B và verification B với p70 FAIL. Đưa p71 lên trước có thể tạo đường nâng cấp an toàn **khi p71 đã được xác minh tương thích với toàn bộ consumer versions đang cần hỗ trợ**, bao gồm cả các consumer khác nếu có. Sau deploy phải record version thực tế.

### Bài tập mở rộng

Thêm `invoicing-service@i10` với Pact C yêu cầu `currency=VND` và `amount` là number. Giả sử p71 pass A và B nhưng fail C do thay amount thành string. Hãy quyết định:

- p71 có deploy production được không nếu invoicing@i10 vẫn đang chạy?
- Cần sửa p71 hay có thể đợi invoicing đổi parser?
- Vì sao “p71 pass pact mới nhất của checkout” chưa chứng minh an toàn với mọi consumer?
- Nếu p72 sửa amount và pass A/B/C, còn phải kiểm tra application versions nào và record deployment nào?

Đáp án định hướng: phải xét **toàn bộ tập consumer đang phụ thuộc provider trong môi trường mục tiêu**, không chỉ một consumer và không chỉ pact mới nhất của main.

## 20. Checklist trước khi kết luận “contract đã đổi” hoặc “deploy an toàn”

- [ ] Phân biệt rõ consumer application version với provider application version.
- [ ] Không dùng branch name làm application version bất biến.
- [ ] Biết pact content là tập interactions/matching rules, không phải tên file.
- [ ] Đã so actual generated pact artifact, không đoán từ source code diff.
- [ ] Đã phân biệt thay đổi bytes, thay đổi matcher và thay đổi nhu cầu nghiệp vụ.
- [ ] Không coi mọi Pact diff là breaking change.
- [ ] Không coi mọi version tăng là hợp đồng mới.
- [ ] Pact examples deterministic; không sinh ngẫu nhiên làm churn không cần thiết.
- [ ] Consumer test thực sự gọi HTTP client production adapter.
- [ ] Publish mỗi consumer build bằng đúng application version và branch metadata.
- [ ] Provider verification chạy với provider build đang định publish/deploy.
- [ ] Provider states/fixtures cô lập để lỗi setup không bị hiểu nhầm thành mismatch.
- [ ] Verification results được publish cùng đúng provider version.
- [ ] Không gán PASS thủ công cho provider version mới chỉ vì code ít thay đổi.
- [ ] Biết selectors nào chọn pact hiện đang deployed, main, matching branch hoặc WIP.
- [ ] Không coi pending pact FAIL là compatible.
- [ ] Can-i-deploy được kiểm tra với **target environment** cụ thể.
- [ ] Record đúng deployed/released application versions sau khi triển khai.
- [ ] Đã xét những consumer versions còn chạy và mọi pacticipant liên quan.
- [ ] Giữ khả năng truy vết từ commit/build tới Pact artifact, verification result và deployment.
- [ ] Không nhầm Pact Broker versioning với artifact/version model của Spring Cloud Contract.

**Nội dung hợp đồng và phiên bản ứng dụng là hai trục thay đổi độc lập.** Một phiên bản mới có thể dùng nguyên pact cũ, một thay đổi pact có thể chỉ làm rõ ràng buộc vốn có, và một provider mới có thể phá hợp đồng mà consumer chưa hề phát hành gì mới. Pact Broker hữu ích vì liên kết **nội dung kỳ vọng**, **các phiên bản ứng dụng**, **kết quả verification** và **môi trường triển khai** thành bằng chứng tương thích có thể truy vết trong CI/CD.
