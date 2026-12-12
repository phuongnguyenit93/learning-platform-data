# Chọn Groovy DSL, YAML hoặc Java DSL theo công cụ hỗ trợ

## Mục tiêu bài học

Khi xây dựng contract testing cho các dịch vụ Java/Spring, chọn Groovy DSL, YAML hay Java DSL không chỉ là chọn một cú pháp dễ viết. Mỗi định dạng gắn với **một toolchain cụ thể**: công cụ nào đọc source, sinh test, tạo stub, publish artifact và xác minh provider. Một tài liệu YAML đúng cú pháp YAML không nhất thiết là Spring Cloud Contract hợp lệ; một Java class tạo Pact không mặc nhiên là Spring Cloud Contract Java DSL.

Bài này thuộc chương **DSL hợp đồng HTTP** trong module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**, tập trung Pact, Pact Broker, Spring Cloud Contract, Java/Spring và CI/CD. Mục tiêu sau khi học:

- Phân biệt **DSL dùng để soạn**, **artifact contract** và **công cụ thực thi**.
- Chọn Groovy DSL hoặc YAML DSL khi dùng Spring Cloud Contract.
- Nhận biết Java DSL của Pact JVM và Java DSL của các công cụ khác không đồng nhất.
- Soạn một HTTP interaction tương ứng dưới dạng Groovy, YAML và Pact JVM Java.
- Chọn exact matcher, type matcher, regex hoặc optional behavior đúng với nhu cầu consumer.
- Hiểu generated tests/stubs của Spring Cloud Contract khác Pact JSON/Broker verification.
- Đánh giá công cụ hỗ trợ theo phiên bản, Maven/Gradle plugin và cách quản lý artifact.
- Thiết kế CI để không có trạng thái xanh giả vì plugin bỏ qua contract hoặc test không chạy.

## 1. Đừng chọn đuôi file trước khi chọn workflow

Giả sử Checkout là consumer và Pricing là provider Spring Boot. Checkout gọi:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

Pricing trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

Những điều Checkout có thể phụ thuộc là đường dẫn, method, status, content type và ba/bốn field JSON. Có ít nhất hai workflow phổ biến:

**Consumer-driven Pact:** Checkout viết consumer Pact test bằng API của Pact JVM, chạy client thật với Pact mock server, sinh Pact JSON, publish vào Pact Broker; Pricing chạy provider verification với Pact tương ứng.

**Spring Cloud Contract:** Nhóm lưu contract source trong định dạng được Spring Cloud Contract hỗ trợ, dùng plugin để sinh provider-side tests và stub artifacts; consumer dùng stub theo quy trình của dự án.

Do đó, câu hỏi đúng trước tiên là: **Ai sở hữu expectation, công cụ nào tiêu thụ contract, output cuối cùng là gì?**

## 2. Ba lớp khác nhau: authoring, artifact, execution

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Authoring | Developer viết mong đợi bằng gì? | Groovy DSL, SCC YAML DSL, Pact JVM Java DSL |
| Artifact | Công cụ tạo/lưu hợp đồng bằng gì? | Pact Specification JSON, SCC source file, versioned stub JAR |
| Execution | Kiểm tra hợp đồng bằng gì? | Pact consumer mock server, Pact provider verification, SCC-generated tests |

~~~mermaid
flowchart TD
    A["Chọn workflow"] --> B{"Toolchain?"}
    B -- "Pact JVM + Broker" --> C["Java consumer Pact tests"]
    C --> D["Generated Pact JSON"]
    D --> E["Pact Broker"]
    E --> F["Provider verification"]
    B -- "Spring Cloud Contract" --> G["Groovy DSL / YAML DSL"]
    G --> H["SCC generator/plugin"]
    H --> I["Generated provider tests"]
    H --> J["Versioned stubs"]
    I --> K["Verify provider implementation"]
    J --> L["Consumer adapter tests"]
~~~

Một vài phân biệt quan trọng:

1. **Pact JSON** là artifact theo Pact Specification, không phải YAML contract của Spring Cloud Contract.
2. **Spring Cloud Contract Groovy/YAML source** là đầu vào của contract generator, không tự động trở thành Pact JSON.
3. **Stub** dùng cho consumer tests không thay thế bằng chứng provider implementation đã được xác minh.
4. **Pact Broker** lưu relationships, versions và verification results; stub repository/Maven repository quản lý artifacts theo workflow khác.
5. Cả consumer-driven và provider-owned đều cần làm rõ dữ liệu mẫu, matching rules và compatibility policy.

## 3. Ma trận chọn DSL theo công cụ

| Tiêu chí | Spring Cloud Contract Groovy DSL | Spring Cloud Contract YAML DSL | Pact JVM Java DSL |
| --- | --- | --- | --- |
| Toolchain chính | Spring Cloud Contract | Spring Cloud Contract | Pact JVM |
| Authoring | Groovy closures/method DSL | YAML khai báo | Java builders và annotations |
| Nguồn thường lưu | Contract sources | Contract sources | Consumer JUnit test |
| Artifact sinh ra | Provider tests, stub artifact | Provider tests, stub artifact | Pact JSON |
| Kiểm tra provider | Generated tests | Generated tests | Pact verifier với Pact JSON |
| Registry phổ biến | Maven/stub artifacts | Maven/stub artifacts | Pact Broker |
| Ưu điểm | Diễn đạt matcher/values linh hoạt | Dễ đọc/review khi syntax được hỗ trợ | Gắn liền với consumer code thật |
| Rủi ro | DSL phụ thuộc version và helper quá phức tạp | Sai schema/indentation/matcher | Nhầm Java source với contract artifact |

**Spring Cloud Contract Java DSL** là trường hợp khác và phải được kiểm tra riêng với phiên bản/framework cụ thể. Không nên thấy từ Java rồi mặc định API Pact JVM sẽ được Spring Cloud Contract plugin nhận diện.

### 3.1. Một quy tắc lựa chọn thực tế

- Đã chọn **Pact Broker và consumer-driven workflow**: ưu tiên Pact JVM Java DSL trong Java consumer tests.
- Đã chọn **Spring Cloud Contract sinh tests/stubs**: chọn Groovy DSL hoặc YAML DSL mà plugin hiện tại hỗ trợ.
- Muốn dùng **Java DSL** cho một hệ công cụ: xác nhận chính xác thư viện, builder API, vị trí source, version và producer của artifact.
- Cần chia sẻ contract cho team không sử dụng JVM: YAML có thể dễ review hơn, nhưng công cụ phải hỗ trợ đủ các semantics cần có.

## 4. Viết HTTP contract bằng Spring Cloud Contract Groovy DSL

Ví dụ Pricing trả giá một SKU. Contract source Groovy có thể được mô tả:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description("Trả giá hiện hành cho SKU hợp lệ")

    request {
        method GET()
        urlPath("/api/v1/prices/sku-42")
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
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND",
            available: true
        )
    }
}
~~~

Đây là ví dụ minh họa; kiểm tra cú pháp/DSL APIs theo phiên bản Spring Cloud Contract mà dự án đã chọn. Các khái niệm:

- **request**: method, path, header và request body nếu có.
- **response**: status, headers và body.
- **description**: ý định tương tác để review.
- Plugin dùng contract source để tạo generated tests và stubs.

### 4.1. Matcher bằng Groovy DSL

Nếu Checkout chỉ quan tâm giá là số thay vì luôn đúng 199000, có thể thêm body matcher:

~~~groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        sku: "sku-42",
        priceMinor: 199000,
        currency: "VND"
    )
    bodyMatchers {
        jsonPath('$.priceMinor', byType())
    }
}
~~~

Ở ví dụ trên, **body example** là một số cụ thể nhưng **matching rule** cho phép các giá trị phù hợp kiểu. Đừng giả định matcher kiểu tự kiểm tra giá trị dương hoặc tính toán giá thực tế. Những quy tắc đó cần business/integration tests hoặc expectation cụ thể.

### 4.2. Khi nào nên dùng Groovy DSL?

Groovy có lợi khi:

- Provider đang dùng Spring Cloud Contract và đội ngũ quen DSL.
- Contract có matcher/generator hoặc consumer-producer values được DSL hỗ trợ thuận tiện.
- Generated provider tests và stubs đã được tích hợp với Maven/Gradle.
- Reviewer hiểu cách đọc DSL, có quy trình kiểm tra contract changes.

Hạn chế: Groovy cho phép code và helper, nhưng contract không nên trở thành implementation logic thứ hai. Một contract dễ đọc, ổn định, mô tả behavior sẽ dễ review hơn một closure thực hiện nhiều công việc ẩn.

## 5. Viết cùng tương tác bằng Spring Cloud Contract YAML DSL

Ví dụ YAML contract tương ứng:

~~~yaml
description: Trả giá hiện hành cho SKU hợp lệ
request:
  method: GET
  url: /api/v1/prices/sku-42
  headers:
    Accept: application/json
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    sku: sku-42
    priceMinor: 199000
    currency: VND
    available: true
~~~

YAML có lợi vì request/response được trình bày như dữ liệu. Nhưng **YAML parse được** chưa chứng minh contract compiler hiểu nó: đúng keys, nesting, matcher types và source discovery mới quan trọng.

### 5.1. Matcher trong YAML

Một số phiên bản Spring Cloud Contract YAML DSL cho phép body matchers dạng:

~~~yaml
response:
  status: 200
  body:
    sku: sku-42
    priceMinor: 199000
    currency: VND
  matchers:
    body:
      - path: $.priceMinor
        type: by_type
~~~

Cấu trúc trên thể hiện ý tưởng “priceMinor so theo kiểu”, nhưng syntax chính xác và các loại matcher được hỗ trợ phụ thuộc phiên bản DSL/schema. Không thể kết luận mọi matcher Groovy có thể đổi sang YAML 1:1.

### 5.2. Kiểu dữ liệu YAML dễ bị nhầm

~~~yaml
body:
  sku: "sku-42"
  priceMinor: 199000
  available: true
  description: null
~~~

Cần phân biệt:

- `priceMinor: 199000` là số, còn `priceMinor: "199000"` là chuỗi.
- `available: true` là boolean, còn `available: "true"` là chuỗi.
- `description: null` khác với bỏ hẳn field `description`.
- Indentation sai có thể làm `matchers` bị đặt ngoài `response`.
- Chuỗi có ký tự đặc biệt hoặc ngày giờ có thể cần quote để tránh diễn giải sai.

Khi chuyển DSL, so sánh **generated test/stub behavior**, không chỉ hai văn bản trông giống nhau.

### 5.3. Khi nào YAML phù hợp?

- Đã chọn Spring Cloud Contract và plugin hỗ trợ YAML DSL.
- Contract HTTP tương đối khai báo: method, path, query, headers, status, body.
- Team muốn nhiều vai trò không cần Groovy vẫn review được contract.
- Có CI đảm bảo contract được phát hiện, compile và tạo tests/stubs.
- Các matcher quan trọng được YAML schema bản đang dùng hỗ trợ đầy đủ.

Nếu cần capability mà YAML không cung cấp, giữ Groovy cho scenario đó hoặc đổi thiết kế contract. Không nên tự phát minh keys rồi nghĩ generator sẽ hiểu.

## 6. Java DSL của Pact JVM: viết expectation từ consumer

Trong consumer-driven contract testing, Checkout viết Pact Java test để tạo interaction. Ví dụ:

~~~java
@Pact(consumer = "checkout-web", provider = "pricing-service")
RequestResponsePact readsPrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has a VND price")
        .uponReceiving("checkout requests a price")
        .path("/api/v1/prices/sku-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberType("priceMinor", 199000)
            .stringValue("currency", "VND")
            .booleanValue("available", true))
        .toPact();
}
~~~

Đây là đoạn Pact JVM Java DSL mang tính minh họa; cần imports, dependencies, JUnit runner/extension và đúng DSL overload theo phiên bản dự án.

Luồng thực tế:

1. Consumer test khởi tạo Pact mock server.
2. Checkout HTTP client thật gửi request đến mock server.
3. Mock server so request với expected interaction và cấp response.
4. Consumer test kiểm tra khả năng xử lý response.
5. Pact JVM tạo **Pact JSON**.
6. CI publish Pact JSON lên Broker với consumer version bất biến.
7. Pricing dùng Pact provider verification để kiểm tra API thật và publish result.

**Không viết file Pact JSON bằng tay để thay thế consumer test**, vì như vậy không chứng minh consumer thực sự gửi request theo hợp đồng.

### 6.1. Java DSL cho Pact không phải Java DSL cho SCC

Tên “Java DSL” không nói đủ bạn đang dùng công cụ nào.

| Tên gọi | Ý nghĩa cần xác nhận |
| --- | --- |
| Pact JVM Java DSL | Java API tạo Pact interactions trong consumer tests |
| Spring Cloud Contract Java DSL/API | Cách viết contract bằng Java nếu phiên bản/toolchain được chọn hỗ trợ |
| Java HTTP client API | Chỉ là code gửi request, không nhất thiết là công cụ contract |
| Java test assertion | Kiểm thử ứng dụng, không mặc nhiên xuất contract artifact |

Nếu một dự án dùng Spring Cloud Contract nhưng muốn viết Java authoring, cần kiểm tra:

- Phiên bản có API/builder contract Java phù hợp không?
- Plugin quét source và compile contract theo cơ chế nào?
- Có sinh provider tests và stubs đúng không?
- Body matchers, headers, dynamic values có đủ không?
- Generated output có thể phát hành theo version không?

Không đặt Java class có annotation `@Pact` trong thư mục contract SCC rồi kỳ vọng plugin tự hiểu và sinh stub JAR. Ngược lại, Pact Broker không tự hiểu Groovy/YAML SCC như Pact Specification artifact.

## 7. Matching rules quan trọng hơn cú pháp nhìn thấy

Một contract chỉ có ý nghĩa khi mức ràng buộc phản ánh điều consumer phụ thuộc.

| Nhu cầu | Mức ràng buộc có thể chọn | Lưu ý |
| --- | --- | --- |
| SKU cụ thể trong scenario | Exact value | Đổi ID có thể là lỗi |
| Giá phải là số | Number/type matcher | Không kiểm tra giá luôn dương |
| Currency VND trong scenario | Exact value | Type-only không bảo vệ currency code |
| Correlation ID động | Regex/format matcher | Không khóa vào một ID mẫu |
| Timestamp có offset | Date-time/regex matcher | Không so exact với đồng hồ hiện tại |
| Mảng đơn hàng | Element structure + size | Không chỉ nhìn một item |
| Field optional | Optional/null behavior | Omitted khác với null |
| HTTP status | Exact status | Body đúng nhưng status sai vẫn phá client |

Ví dụ:

~~~json
{
  "quantity": 2,
  "unitPriceMinor": 199000,
  "lineTotalMinor": 398000
}
~~~

Chỉ dùng type matcher cho ba field không chứng minh `lineTotalMinor = quantity × unitPriceMinor`. Quan hệ này cần test business logic hoặc expectation phù hợp.

Khi chuyển Groovy sang YAML, phải giữ đúng matcher semantics. Khi chuyển sang Pact JVM, cần **viết lại interaction bằng Pact DSL** thay vì đổi tên keys cơ học.

### 7.1. Groovy consumer/producer values khác Pact participant roles

Spring Cloud Contract cho phép phân biệt giá trị/matcher theo consumer và producer perspective trong contract. Điều này phục vụ việc sinh provider-side tests và consumer stubs có behavior phù hợp.

Pact có participants và consumer/provider relationships. Hai cách dùng từ consumer/provider liên quan nhưng ở những tầng khác nhau. Không cho rằng SCC consumer/producer values tự động tương ứng với Pact Broker participants hoặc Pact matching rules.

## 8. Chọn DSL khi contract có error và boundary cases

Một HTTP contract nghiêm túc không chỉ có status 200.

| Scenario | Request | Expected behavior |
| --- | --- | --- |
| SKU có giá | GET /api/v1/prices/sku-42 | 200 + body |
| SKU không tồn tại | GET /api/v1/prices/sku-missing | 404 + error code |
| Input sai format | GET /api/v1/prices/invalid-id | 400 + validation error |
| Thiếu authentication | GET không credential | 401 hoặc theo policy |
| Không đủ quyền | GET với credential không được phép | 403 |
| Downstream unavailable | GET khi Pricing phụ thuộc service lỗi | 5xx/fallback theo policy |

Định dạng được chọn phải biểu đạt được status, headers, body, matcher và request variations mà consumer cần.

Ví dụ error response:

~~~json
{
  "code": "PRICE_NOT_FOUND",
  "message": "Price is unavailable",
  "requestId": "req-test-42"
}
~~~

Nếu consumer xử lý theo `code`, field này cần expectation phù hợp. Nếu `requestId` được tạo động, exact matcher cho một ID mẫu có thể làm test quá chặt.

Không dùng credential production trong contract example. Artifact có thể được publish vào Broker hoặc repository và lưu lâu dài.

## 9. Artifact được sinh và nguồn sự thật

Với Spring Cloud Contract:

~~~text
pricing-service/
  src/test/resources/contracts/
    prices/
      price-found.groovy
      price-not-found.yml
  pom.xml
  src/test/java/...
  target/
    generated-test-sources/...
    stubs/...
~~~

Vị trí, file extension và output thực tế phụ thuộc plugin configuration. Không giả định mọi phiên bản plugin tự động hỗ trợ trộn Groovy/YAML trong cùng project.

Với Pact JVM:

~~~text
checkout-client/
  src/test/java/
    .../PricingConsumerPactTest.java
  target/pacts/
    checkout-web-pricing-service.json
~~~

`target/pacts` là đường dẫn output thường gặp, có thể được cấu hình lại.

**Source of truth** cần rõ ràng:

- SCC: contract source Groovy/YAML được review; generated tests/stubs là build output.
- Pact: consumer test Java tạo interaction; Pact JSON là generated artifact.
- Không sửa generated files bằng tay rồi bỏ qua bước test.
- Không duy trì hai bộ contract viết tay cho cùng boundary nếu không có lý do và quy trình đồng bộ.

## 10. Bảo đảm toolchain thực sự hỗ trợ DSL

Đừng dừng ở câu “công cụ này có hỗ trợ YAML”. Hãy kiểm tra theo phiên bản dự án:

1. **Discovery:** plugin tìm thấy source file trong thư mục và extension nào?
2. **Parsing:** Groovy/YAML/Java source có được phân tích đúng không?
3. **Matchers:** các trường optional, regex, array, date-time, response body có đủ khả năng biểu đạt không?
4. **Generated tests:** có sinh test thực sự và chạy vào implementation không?
5. **Stubs:** có sinh artifact có thể dùng trong consumer tests không?
6. **Versioning:** artifact được gắn với build/commit đúng không?
7. **Publication:** Pact Broker hay Maven/stub repository nào nhận artifact?
8. **Verification:** test lỗi có làm CI fail không?
9. **No-test detection:** nếu plugin không tìm thấy contract nào, CI có báo lỗi khi lẽ ra phải có contract không?
10. **Upgrade:** sau nâng version plugin, semantics có thay đổi không?

Một format có trong tài liệu của phiên bản khác không nhất thiết được hỗ trợ trong build hiện tại. Tên DSL giống nhau không bảo đảm matcher options giống nhau.

## 11. CI/CD theo công cụ đã chọn

### 11.1. Workflow Pact JVM + Pact Broker

~~~text
Checkout CI
  | Run consumer Pact Java tests
  | Produce Pact JSON
  | Publish Pact after tests PASS
  v
Pact Broker
  | Select relevant Pact versions
  v
Pricing CI
  | Provider state setup
  | Verify Pricing implementation
  | Publish verification result
  v
Release gate
  | can-i-deploy for target environment
  | Deploy exact candidate
  | record-deployment after success
~~~

Lưu ý:

- Consumer version và provider version nên là immutable build/commit identifiers.
- Branch được lưu như metadata bổ sung, không thay thế version.
- Provider verification phải lấy các consumer Pact versions còn được triển khai hoặc hỗ trợ theo policy.
- `can-i-deploy` PASS không tự deploy; `record-deployment` không tự verify.

### 11.2. Workflow Spring Cloud Contract

~~~text
SCC Groovy/YAML contract source
   |
   v
SCC generator/plugin
   |
   +--> Generated provider tests
   |         |
   |         v
   |      Run against real provider
   |
   +--> Generated stubs
             |
             v
      Publish versioned stub artifact
             |
             v
      Consumer tests with Stub Runner
~~~

Nếu generated stubs pass nhưng provider-generated tests chưa chạy, vẫn thiếu bằng chứng provider thực sự đáp ứng contract.

### 11.3. Không nhầm Maven deploy với deployment ứng dụng

`mvn deploy` publish artifact Maven lên remote repository. Nó không chứng minh Pricing Spring Boot đã triển khai vào production.

Pact Broker `record-deployment` chỉ nên chạy sau khi application rollout thành công; nó không phải bước tương đương với publish stub JAR.

## 12. Chuyển Groovy ↔ YAML mà không làm lệch contract

Nếu team muốn đổi định dạng soạn từ Groovy sang YAML, lập bảng đối chiếu:

| Điểm cần giữ | Groovy example | YAML example | Điều phải tương đương |
| --- | --- | --- | --- |
| Method | GET | GET | Không thay method |
| Path | /api/v1/prices/sku-42 | Cùng path | Không mất path segment |
| Request header | Accept JSON | Cùng header | Giữ negotiation |
| Response status | OK/200 | 200 | Status chính xác |
| Content type | application/json | application/json | JSON |
| sku | sku-42 | sku-42 | Exact nếu consumer cần |
| priceMinor | Type matcher | Type matcher | Không biến thành exact |
| currency | VND | VND | Không nới matcher ngoài ý muốn |
| Generated test | Kiểm tra provider | Kiểm tra provider | Cùng behavior |
| Generated stub | Response example | Response example | Cùng behavior |

Đừng chỉ nhìn hai source có cùng giá trị example rồi tuyên bố tương đương. Nếu một bên dùng type matcher và bên kia dùng exact matcher, kết quả verification sẽ khác.

Một trường hợp phản chứng:

~~~json
{
  "sku": "sku-42",
  "priceMinor": "199000",
  "currency": "VND"
}
~~~

Nếu contract đòi hỏi priceMinor là number, một chuỗi số như trên phải bị từ chối bởi rule tương ứng. Nếu một DSL cho PASS còn DSL kia FAIL, phần matcher chưa được chuyển tương đương.

Còn nếu provider trả thiếu `currency` mà consumer yêu cầu, generated tests/provider verification phải phát hiện theo contract được chọn.

## 13. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| YAML hợp lệ nhưng không sinh test | Sai SCC DSL schema, extension hoặc source path | Kiểm tra plugin discovery |
| Groovy contract không compile | Sai DSL method/import hoặc version | So khớp plugin version |
| Java consumer Pact test pass nhưng không có file | Pact test chưa thực thi interaction hoặc output config sai | Kiểm tra Pact runner/output |
| Pact Broker không thấy contract | Publish path, credential hoặc consumer version sai | Kiểm tra artifact identity |
| Stub test pass nhưng provider thật sai | Chỉ chạy stub, bỏ generated provider test | Bổ sung provider-side verification |
| YAML đổi matcher thành exact | Migrate DSL thiếu matcher mapping | So sánh generated tests |
| Số bị parse thành string | Quote YAML sai | Kiểm tra type và body |
| Field optional bị hiểu là required | DSL semantics không được biểu đạt đúng | Định nghĩa optional/null rõ |
| Bỏ qua negative scenario | Chỉ viết GET 200 | Thêm 404/400/auth theo consumer needs |
| Build xanh vì không tìm thấy contract | Plugin chưa được bind hoặc source path sai | Kiểm soát số generated tests |
| Java DSL không được toolchain nhận | Nhầm Pact JVM với SCC Java API | Chọn đúng framework |
| Contract published nhưng provider result thiếu | Bỏ provider verification/publish | Kiểm tra Broker Matrix |
| Team cùng viết hai DSL mâu thuẫn | Không rõ source of truth | Chốt ownership và một luồng artifact |
| Secret xuất hiện trong contract | Copy payload production | Dùng fixture tổng hợp |

## 14. Quy trình quyết định DSL cho dự án

1. Vẽ consumer–provider boundary, xác định HTTP interactions cần bảo vệ.
2. Quyết định consumer-driven Pact hay provider-owned Spring Cloud Contract.
3. Chọn tooling và phiên bản cụ thể được hỗ trợ trong Maven/Gradle.
4. Liệt kê khả năng cần dùng: headers, path/query, status, body, matchers, arrays, optional fields và negative cases.
5. Xác định artifact đầu ra: Pact JSON, generated tests hoặc stub JAR.
6. Viết một happy-path contract tối thiểu.
7. Viết thêm một not-found/error interaction để thử khả năng DSL.
8. Xác nhận generated output và runner thực sự thực thi interaction.
9. Chốt path, naming, reviewer và ownership policy.
10. Tạo CI gates: test trước publication, provider verification, immutable version.
11. Định nghĩa quy trình migrate DSL hoặc đổi provider version.
12. Ghi quyết định vào hướng dẫn dự án để mọi team biết source of truth.

Ví dụ quyết định cho Pact:

~~~text
Boundary: checkout-web -> pricing-service
Workflow: Pact JVM + Pact Broker
Authoring: Java consumer Pact tests
Artifact: generated Pact JSON
Verification: Pricing provider Pact verifier
Versioning: immutable commit/build ID
Why: consumer owns the expectations it depends on
~~~

Ví dụ quyết định cho Spring Cloud Contract:

~~~text
Boundary: Pricing HTTP API
Workflow: Spring Cloud Contract
Authoring: YAML DSL
Artifact: generated provider tests and versioned stub
Verification: generated tests against Pricing implementation
Why: declarative source, supported matcher set, cross-team review
~~~

## 15. Bài tập thực hành

Bạn được giao cặp dịch vụ Checkout và Pricing, với public GET /api/v1/prices/sku-42 và response gồm sku, priceMinor, currency, available.

### Phần A — Nhận diện toolchain

1. Phân biệt authoring source và generated contract artifact.
2. Chọn Pact hoặc SCC cho dự án, nêu rõ ownership.
3. Nêu ba lý do không thể publish SCC YAML trực tiếp như Pact JSON.
4. Liệt kê năm matcher/status/headers mà consumer cần.
5. Xác định nơi provider verification hoặc generated tests chạy.

### Phần B — Soạn tương tác

6. Viết contract bằng SCC Groovy DSL cho happy path.
7. Viết contract tương ứng bằng SCC YAML DSL.
8. Viết một Pact JVM Java interaction cho consumer.
9. Dùng type matcher cho priceMinor và exact value cho currency khi phù hợp.
10. Viết 404 interaction cho SKU không tồn tại.
11. Thêm một array field hoặc optional field và xác định DSL có hỗ trợ semantics đó không.
12. So sánh generated tests/stubs, không chỉ source text.

### Phần C — Tích hợp CI/CD

13. Mô tả cách Pact consumer test tạo Pact JSON và publish lên Broker.
14. Mô tả cách Spring Cloud Contract sinh provider tests và stub JAR.
15. Chốt immutable version cho consumer/provider/stub.
16. Nêu cách phát hiện CI không tìm thấy contract hoặc không chạy generated tests.
17. Thử một response sai kiểu cho priceMinor và lý giải matcher nào phải fail.
18. Đề xuất quy trình chuyển Groovy sang YAML mà không làm lệch matching rules.

**Tiêu chí đạt:** chọn đúng DSL theo công cụ, giữ semantics HTTP và matcher, phân biệt Pact JVM Java DSL với SCC Groovy/YAML, và mô tả đúng luồng từ source đến test/verification và artifact publication.

## 16. Checklist trước khi chuẩn hóa DSL

- [ ] Đã xác định consumer, provider và contract boundary.
- [ ] Đã chọn toolchain chính, không chỉ chọn đuôi file.
- [ ] Đã phân biệt source DSL, generated artifact và execution.
- [ ] Pact JVM Java DSL không bị nhầm với SCC Java API.
- [ ] Framework/plugin version được pin theo project policy.
- [ ] DSL hỗ trợ path, headers, query, body, matchers và error cases bắt buộc.
- [ ] Exact/type/regex matchers được chọn theo nhu cầu consumer.
- [ ] Generated tests/stubs hoặc Pact JSON được tạo từ source hợp lệ.
- [ ] Consumer test gọi client adapter thật.
- [ ] Provider verification chạy implementation ở contract boundary.
- [ ] CI phát hiện khi không có contract/test được sinh theo policy.
- [ ] Publication chỉ diễn ra sau khi test liên quan PASS.
- [ ] Artifacts có immutable version và ownership rõ.
- [ ] Không chứa credential thật hoặc dữ liệu cá nhân trong examples.
- [ ] Nếu migrate Groovy ↔ YAML, matching rules và generated behavior được giữ nguyên.
- [ ] Release compatibility được kiểm tra theo consumer versions đang được triển khai/hỗ trợ.

## Tổng kết

**Chọn Groovy DSL, YAML hay Java DSL theo toolchain, ownership và khả năng sinh/xác minh hợp đồng — không theo sở thích cú pháp.** Với Spring Cloud Contract, Groovy và YAML thường là contract sources để sinh provider tests/stubs, nhưng tính năng cụ thể phụ thuộc phiên bản plugin. Với Pact JVM, Java DSL thường nằm trong consumer tests và sinh Pact JSON cho Pact Broker/provider verification. Java DSL thuộc framework khác phải được đánh giá như một API riêng; không thể thay thế Pact hoặc SCC bằng cách đổi đuôi file. Khi giữ rõ ba lớp authoring–artifact–execution và tích hợp chúng đúng trong CI/CD, nhóm có thể phát triển API Java/Spring an toàn hơn và phát hiện breaking changes sớm hơn.
