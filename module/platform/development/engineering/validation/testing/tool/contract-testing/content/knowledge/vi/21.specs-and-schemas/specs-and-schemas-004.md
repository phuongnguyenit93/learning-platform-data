# Giới hạn của việc chỉ sinh client hoặc server từ OpenAPI

**OpenAPI code generation giúp giảm công sức viết mã HTTP, nhưng tự nó không chứng minh client và provider đang tích hợp đúng với nhau.** Sinh client từ OpenAPI chỉ tạo ra client dựa trên mô tả API tại thời điểm generate; sinh server chỉ tạo ra bộ khung hoặc adapter theo mô tả ấy. Nếu một phía thay đổi, generator bỏ sót semantics hoặc implementation thực tế lệch khỏi specification, mã được sinh vẫn có thể compile và unit test vẫn xanh trong khi tích hợp thật thất bại.

Trong Java/Spring, OpenAPI thường mô tả path, method, parameter, request/response schema, status, headers và security schemes. Công cụ như OpenAPI Generator có thể tạo Java client, Spring server interface, model classes, serialization code và tài liệu. Đây là nền tảng hữu ích cho API-first development. Tuy nhiên, code generation giải quyết bài toán tạo mã từ specification; **contract testing giải quyết bài toán kiểm chứng tương tác giữa các phiên bản ứng dụng đang được phát triển và triển khai**.

Bài học thuộc chương **Đặc tả và lược đồ** trong module thực hành contract testing Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Bài tập trung vào giới hạn của cách chỉ generate một phía, những loại sai lệch mà codegen không phát hiện, cách bổ sung consumer/provider contract tests và cách đưa bằng chứng tương thích vào CI/CD.

Sau bài này, bạn có thể:

- Phân biệt OpenAPI specification, generated client/server code và contract test.
- Giải thích vì sao generate client không xác minh provider, và generate server không xác minh consumer.
- Nhận diện spec drift, generator gaps, runtime differences và behavior không được mô tả.
- Thiết kế kiểm thử cho generated client và generated server theo đúng boundary.
- Kết hợp OpenAPI với Pact hoặc Spring Cloud Contract để xác minh hai phía.
- Quản lý version, compatibility và pipeline khi specification thay đổi.

## 1. OpenAPI là mô tả API, code generation là phép biến đổi

OpenAPI document mô tả một HTTP API theo cấu trúc máy đọc được. Ví dụ rút gọn:

~~~yaml
openapi: 3.0.3
info:
  title: Order API
  version: 1.4.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404':
          description: Order not found
components:
  schemas:
    Order:
      type: object
      required:
        - orderId
        - status
        - totalCents
      properties:
        orderId:
          type: string
        status:
          type: string
          enum: [CREATED, PAID, CANCELLED]
        totalCents:
          type: integer
          format: int64
~~~

Generator đọc document và tạo mã theo lựa chọn như language, library, framework, package name, serialization library và template. Với Java/Spring, output có thể là API interfaces hoặc controller scaffolding, DTO/model classes, client API classes, HTTP transport adapter, JSON serializer/deserializer configuration, annotation validation và documentation.

Nhưng specification chỉ có thể diễn đạt những gì được mô hình hóa trong document và những gì công cụ hiểu. Mã được sinh là **một cách hiện thực hóa specification**, không phải bằng chứng rằng provider đang chạy đã tuân thủ nó.

### 1.1. Ba lớp cần phân biệt

| Lớp | Ví dụ | Câu hỏi |
|---|---|---|
| Specification | OpenAPI YAML/JSON | API được mô tả như thế nào? |
| Generated code | Java client, Spring interface, DTO | Generator đã tạo mã gì từ mô tả? |
| Runtime implementation | Provider đang chạy, client được deploy | Hai ứng dụng có giao tiếp đúng trong thực tế không? |

Một pipeline chỉ generate và compile code mới kiểm tra được một phần quan hệ giữa specification và generated code. Nó chưa kiểm tra runtime implementation của phía còn lại.

## 2. Hai hướng code generation không thay thế kiểm thử tích hợp

Có hai mô hình thường gặp:

~~~mermaid
flowchart TD
  O["OpenAPI specification"] --> GC["Generate client"]
  GC --> C["Generated Java client"]
  C --> P["Provider đang chạy"]
  O --> GS["Generate server"]
  GS --> S["Generated Spring API/interface"]
  S --> I["Provider implementation"]
  I --> P
  P --> R["Runtime HTTP behavior"]
  R --> V["Contract verification"]
  C --> V
~~~

**Generate client:** consumer team nhận Java client được tạo từ OpenAPI và dùng nó gọi provider. Nếu provider không triển khai đúng specification, client vẫn compile vì compile không gửi request tới provider.

**Generate server:** provider team nhận interface/controller scaffolding từ OpenAPI rồi triển khai business logic. Nếu consumer đang dùng client cũ hoặc tự viết theo kỳ vọng khác, server vẫn có thể compile và server unit tests vẫn pass.

**Generate cả hai từ cùng một file:** hai phía có thể cùng thống nhất về kiểu Java do generator tạo, nhưng điều đó chưa chứng minh file OpenAPI mô tả đúng nhu cầu consumer hoặc runtime behavior đúng như document. Một specification sai vẫn có thể tạo ra hai bộ mã nhất quán nhưng không dùng được.

## 3. Giới hạn khi chỉ generate client

Generated client thường đảm nhiệm việc tạo URL, serialize request, gửi HTTP, parse response và chuyển lỗi HTTP thành exception hoặc response wrapper. Các phần này giúp tránh viết boilerplate, nhưng không xác minh provider.

### 3.1. Client compile không có nghĩa provider có endpoint

Giả sử generator tạo method:

~~~java
Order getOrder(String orderId);
~~~

Code consumer gọi được method và compile thành công. Nhưng provider có thể chưa triển khai GET /v1/orders/{orderId}, chỉ expose /orders/{orderId} thiếu prefix /v1, dùng POST thay vì GET, yêu cầu một header bắt buộc mà client không gửi, trả 200 với body khác schema, trả 404 theo cấu trúc error khác hoặc chỉ hỗ trợ endpoint trên API version khác.

Không trường hợp nào trong số này nhất thiết làm generated client compile thất bại. Lỗi chỉ xuất hiện khi client thực hiện request tới server.

### 3.2. Generated client phản ánh document, không phản ánh provider runtime

Client generator không tự khám phá provider đang chạy mỗi lần gọi method. Nó dùng document hoặc client code đã generate trước đó. Nếu provider thay đổi response, client cũ không tự cập nhật.

| OpenAPI lúc generate | Provider runtime sau deploy | Hậu quả có thể |
|---|---|---|
| totalCents là integer | Provider trả string | Deserialize/coercion lỗi hoặc sai kiểu |
| status có enum PAID | Provider thêm SETTLED | Client enum không hiểu giá trị mới |
| 404 có Problem schema | Provider trả body rỗng | Error decoder không parse được |
| Header X-Request-Id optional | Provider yêu cầu header này | Request bị từ chối |
| Path /v1/orders/{id} | Provider chuyển sang /v2/orders/{id} | 404 hoặc route mismatch |

Generated client có thể phát hiện một số sai lệch khi parse response, nhưng chỉ nếu response thực tế được gửi qua client trong test và test có assertion tương ứng. Việc generate đơn thuần không chạy những tình huống đó.

### 3.3. Test client với mock không xác minh provider

Consumer có thể dùng WireMock hoặc mock HTTP server để kiểm tra client tạo request và xử lý response. Đây là kiểm thử hữu ích, nhưng mock được cấu hình từ test hoặc fixture, không phải provider thật.

Một test chỉ kiểm tra client gọi đúng path, header được gửi đúng, JSON body được serialize đúng và response mẫu được deserialize đúng. Nó chứng minh client behavior đối với mock. Nó không chứng minh provider đang chạy trả đúng response cho request ấy. Để kiểm tra tương thích hai phía, cần provider verification hoặc integration/contract verification.

## 4. Giới hạn khi chỉ generate server

Server generator có thể tạo interface, controller skeleton, model classes, delegate pattern hoặc routing code. Phần business implementation thường vẫn do nhóm provider viết.

### 4.1. Generated interface không triển khai nghiệp vụ

Ví dụ server interface:

~~~java
public interface OrdersApi {
    ResponseEntity<Order> getOrder(String orderId);
}
~~~

Một delegate/controller có thể được generate để gọi implementation:

~~~java
@RestController
public class OrdersController implements OrdersApi {

    private final OrdersDelegate delegate;

    public OrdersController(OrdersDelegate delegate) {
        this.delegate = delegate;
    }

    @Override
    public ResponseEntity<Order> getOrder(String orderId) {
        return delegate.getOrder(orderId);
    }
}
~~~

Code được sinh không tự biết order có tồn tại, người dùng có quyền xem hay tổng tiền phải tính thế nào. Delegate có thể trả DTO sai, trả status sai hoặc bỏ header. Server generator không chứng minh business behavior đáp ứng consumer expectations.

### 4.2. Annotation validation không đảm bảo request được validate như mong đợi

Generated DTO có thể chứa annotation:

~~~java
@NotNull
@Size(min = 1, max = 40)
private String customerId;
~~~

Nhưng validation chỉ chạy nếu Spring application có dependency, configuration và controller method wiring phù hợp. Nếu validation dependency thiếu, method không kích hoạt validation hoặc exception handler chuyển lỗi sai status/body, API runtime vẫn có thể vi phạm specification.

Ngay cả khi validation chạy, OpenAPI constraint và business rule cũng khác nhau. Schema có thể quy định quantity là integer dương; nghiệp vụ còn có thể yêu cầu số lượng không vượt tồn kho hoặc customer được phép mua mặt hàng đó.

### 4.3. Regenerate có thể thay đổi scaffolding ngoài ý muốn

Nâng generator hoặc template có thể thay đổi annotation, package imports, Spring Boot integration, Jackson annotations, validation, error handling và default content negotiation. Nếu code tùy chỉnh nằm trong generated files, regenerate có thể ghi đè. Nếu implementation nằm trong delegate riêng, interface có thể đổi làm compile fail; nếu thay đổi chỉ là runtime semantics, compile vẫn pass.

Cần review diff generated code và giữ implementation tách khỏi output tái tạo được.

## 5. Những thứ OpenAPI mô tả tốt và những thứ cần kiểm thử thêm

| Chủ đề | OpenAPI có thể mô tả | Phần thường cần test/runtime policy |
|---|---|---|
| Method/path | GET, POST, path template | Provider có route đúng khi deploy không |
| Parameter | Path/query/header/cookie và schema | Precedence, default, parsing behavior |
| Request/response body | Media type và schema | Serializer thực tế, custom converters |
| Status code | Các response code đã khai báo | Logic chọn status theo state/error |
| Security scheme | Bearer, OAuth2, API key ở mức API | Token validation, scopes, authorization |
| Schema | Type, required, enum, format, constraints | Business invariants và cross-field rules |
| Examples | Payload mẫu | Runtime có trả đúng payload không |
| Callbacks/webhooks | Mô tả callback operations | Delivery, retry, signing, idempotency |
| Links | Liên kết operation | Workflow thực tế và state transitions |
| Version | API document version | Deployment compatibility giữa participant versions |

OpenAPI không thay thế test về timeout, retry, cache, idempotency, transaction, ordering, eventual consistency, rate limits hoặc side effects nếu những hành vi ấy không được mô hình hóa và kiểm tra riêng.

### 5.1. Schema hợp lệ không chứng minh business rule đúng

Một schema có thể chấp nhận:

~~~json
{
  "quantity": 2,
  "unitPriceCents": 125000,
  "totalCents": 1
}
~~~

Tất cả field đều có đúng kiểu và có thể thỏa schema. Nhưng totalCents không bằng quantity nhân unitPriceCents. JSON Schema/OpenAPI constraints không tự suy ra mọi quan hệ nghiệp vụ giữa các field. Cần assertion nghiệp vụ hoặc provider tests.

## 6. Khoảng cách giữa schema và runtime types trong Java/Spring

Generator phải chuyển kiểu schema sang kiểu ngôn ngữ. Sự chuyển đổi không phải lúc nào cũng bảo toàn mọi semantics.

### 6.1. Integer, number, precision và range

OpenAPI schema có thể dùng integer/int32, integer/int64, number/float và number/double. Generator có thể map sang Integer, Long, Float hoặc Double. Nhưng một số tiền lớn hoặc decimal cần precision có thể không phù hợp với Double. Cấu hình generator, library hoặc custom type mapping có thể đổi kiểu.

Nếu consumer tính toán tiền, cần xác định rõ biểu diễn wire format, range, scale và rounding. Không cho rằng mọi Java generator đều map number thành BigDecimal hoặc mọi JSON parser giữ precision như nhau.

### 6.2. Nullable và optional

OpenAPI 3.0 và 3.1 có cách diễn đạt nullability khác nhau. Generator version cũng có thể diễn giải required/nullable khác nhau, chẳng hạn tạo field nullable, Optional hoặc annotation. Đặc biệt, **optional field không tự động đồng nghĩa với explicit null**.

Ba JSON body sau khác nhau:

~~~json
{"currency":"VND"}
~~~

~~~json
{"currency":null}
~~~

~~~json
{}
~~~

DTO Java đơn giản có thể làm mất khác biệt giữa missing và explicit null. Nếu consumer phụ thuộc presence, cần test JSON-level hoặc mô hình presence rõ ràng. Đừng chỉ nhìn generated DTO rồi kết luận wire contract đã được bảo vệ.

### 6.3. Enum và unknown values

Generated enum có thể chứa các giá trị đã biết tại thời điểm generate. Provider thêm enum value mới có thể khiến client cũ deserialize fail, map về UNKNOWN/null nếu cấu hình hỗ trợ, giữ raw string nếu generator dùng kiểu khác hoặc chấp nhận giá trị nhưng business logic không xử lý.

Tính tương thích của enum phụ thuộc generator, JSON library và code client. Nếu provider cần khả năng mở rộng enum, phải xác định unknown-value policy và kiểm tra bằng test với phiên bản client cũ.

### 6.4. Date/time, timezone và format

Một field string có format date-time có thể được map sang OffsetDateTime, Instant, LocalDateTime hoặc String tùy generator/config. Nếu timezone bị bỏ hoặc precision khác, client có thể diễn giải sai. OpenAPI format là thông tin schema; runtime serialization vẫn cần được kiểm tra với Jackson module và cấu hình thực tế.

## 7. Serialization, deserialization và HTTP behavior có thể lệch

Cùng một DTO Java không đảm bảo cùng wire representation giữa các module hoặc version. Các yếu tố có thể làm output khác specification gồm Jackson naming strategy hoặc @JsonProperty, @JsonInclude làm null field biến mất, custom serializer/deserializer, Spring HttpMessageConverter, Content-Type và Accept negotiation, charset/date-time module/timezone, unknown-property/coercion policy và polymorphic type metadata.

Ví dụ provider trả:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "250000"
}
~~~

trong khi OpenAPI yêu cầu integer. DTO server có thể khai báo String nên compile và controller test mock response vẫn pass. Client generated từ OpenAPI có thể deserialize thất bại hoặc coercion chuỗi thành số tùy library. Chỉ test HTTP response thực tế mới phát hiện wire-type mismatch đáng tin cậy.

### 7.1. Content negotiation

OpenAPI có thể liệt kê application/json và application/problem+json. Nhưng nếu provider trả application/json cho lỗi 422 trong khi client error decoder chỉ đọc Problem Details, tích hợp vẫn lỗi. Test cần xác minh status, Content-Type và body cùng nhau, không chỉ schema body.

### 7.2. Error response cần được mô hình hóa và kiểm tra

Nhiều API chỉ mô tả kỹ response 200. Trong thực tế consumer phụ thuộc 400, 401, 403, 404, 409, 422 và 5xx. Generated client có thể ném exception mặc định, nhưng việc map error code, retry hay hiển thị lỗi là trách nhiệm của consumer.

Nếu provider trả một error envelope khác schema, client có thể chỉ nhận exception chung, mất code nghiệp vụ. Cần contract interactions cho error paths mà consumer thực sự sử dụng.

## 8. Security scheme trong OpenAPI không kiểm tra quyền truy cập thực

Ví dụ OpenAPI:

~~~yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
security:
  - bearerAuth: []
~~~

Generator có thể tạo cấu hình để client thêm Authorization header hoặc server scaffolding với security annotation. Điều đó không xác minh token được ký bởi issuer đúng, audience và expiry được kiểm tra, scope/role được áp dụng, user không có quyền nhận 403 thay vì 200, missing/invalid token nhận đúng status/error schema hoặc header không bị log/rò rỉ.

Security behavior cần tests với token tổng hợp và test security configuration thực. Không dùng token production trong contract fixtures. Contract có thể kiểm tra header shape hoặc status/error interaction, còn kiểm tra authorization policy cần test phù hợp ở provider.

## 9. Generated client test và provider contract test kiểm tra điều gì?

Nên phân biệt rõ các loại test:

| Test | Target | Điều chứng minh |
|---|---|---|
| Generated client unit test với mock | HTTP mock/server stub | Client tạo request và xử lý response mẫu đúng |
| Provider generated test từ SCC | Provider implementation thật trong test context | Provider đáp ứng contract được khai báo |
| Pact consumer/provider verification | Consumer interaction artifact và provider | Provider tương thích với kỳ vọng consumer đã publish |
| End-to-end/integration test | Các ứng dụng và hạ tầng tích hợp | Luồng thực tế qua nhiều boundary hoạt động trong môi trường test |

Không test nào tự thay thế mọi loại còn lại. Unit test client không chứng minh provider; provider test theo OpenAPI không chứng minh client cụ thể sử dụng đúng; end-to-end test thường rộng và chậm, không nhất thiết giải thích chính xác interaction nào bị phá vỡ.

## 10. Bổ sung consumer-driven contract testing bằng Pact

Pact hữu ích khi consumer là bên định nghĩa **những interaction mà nó thực sự cần**. Consumer test gọi HTTP client của ứng dụng qua Pact mock server; Pact artifact được publish lên Pact Broker. Provider verifier sau đó replay interaction với provider implementation.

~~~mermaid
flowchart TD
  C["Consumer test + production client"] --> M["Pact mock server"]
  M --> A["Pact artifact"]
  A --> B["Pact Broker"]
  P["Provider implementation"] --> V["Provider verification"]
  B --> V
  V --> R["Verification result"]
  R --> G["Compatibility/deploy decision"]
~~~

OpenAPI và Pact có thể bổ sung cho nhau:

- OpenAPI mô tả public API/schema ở mức API provider công bố.
- Pact mô tả các interaction consumer đang phụ thuộc.
- Pact verifier kiểm tra provider hiện tại đáp ứng những interaction đã publish.
- Broker lưu version/branch và verification results để phối hợp deploy.

Không phải mọi field trong OpenAPI đều cần trở thành Pact expectation. Pact nên tập trung vào request/response mà consumer dùng; schema governance có thể bảo vệ toàn bộ public API ở một lớp khác.

### 10.1. Ví dụ consumer test với Pact

Ví dụ khái niệm Java:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact orderIsPaid(PactDslWithProvider builder) {
    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("a request for the paid order")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000))
        .toPact();
}
~~~

Đây là ví dụ DSL minh họa; annotation và API chính xác phụ thuộc Pact JVM/JUnit version. Consumer test phải gọi client production qua mock server để kiểm tra URL, header, serialization, deserialization và behavior ứng dụng.

Pact không tự lấy OpenAPI document để xác minh provider trong ví dụ này. Contract artifact được tạo từ consumer interaction. Có thể có tool/plugin chuyển đổi schema hoặc kiểm tra bổ sung, nhưng không được giả định hai artifact đồng nhất.

## 11. Bổ sung provider contract verification bằng Spring Cloud Contract

Spring Cloud Contract thường được dùng theo hướng provider-owned: provider lưu Groovy/YAML contracts, plugin sinh provider tests và stubs. Lớp cơ sở kết nối generated tests tới Spring MVC/WebFlux hoặc messaging target phù hợp.

Ví dụ HTTP contract:

~~~groovy
Contract.make {
    description 'Get a paid order'

    request {
        method GET()
        url '/v1/orders/ORD-42'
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
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

Generated provider test cần chạy provider implementation thật trong boundary được chọn. Nó có thể phát hiện endpoint chưa tồn tại hoặc sai path, response status/header không đúng, JSON field thiếu/sai kiểu/sai giá trị, error response khác contract, serialization/configuration lệch và provider fixture/state không được chuẩn bị đúng.

SCC contract không tự thay thế OpenAPI document. Provider có thể quản lý cả hai: OpenAPI cho public API description và SCC contracts cho generated verification/stubs theo workflow. Phải có quy tắc để hai nguồn không mâu thuẫn.

## 12. Cách dùng OpenAPI cùng contract testing mà không tạo hai nguồn sự thật mâu thuẫn

Một kiến trúc hợp lý cần trả lời: tài liệu nào là nguồn cho schema public, tài liệu nào ghi interaction consumer, và ai chịu trách nhiệm cập nhật khi API thay đổi?

| Mô hình | Nguồn chính | Contract testing bổ sung |
|---|---|---|
| Provider-first | OpenAPI do provider quản lý | Provider tests validate implementation; consumer tests kiểm tra client |
| Consumer-driven | Pact interactions từ consumer | Provider verifier xác minh interactions trên Broker |
| Spring Cloud Contract | Groovy/YAML contracts của provider | Generated provider tests và stubs JAR |

Có thể kết hợp mô hình. Ví dụ provider quản lý OpenAPI để công bố schema, consumer tạo Pact để ghi nhu cầu cụ thể, provider chạy cả OpenAPI conformance/schema checks và Pact verification. Điều cần tránh là sửa OpenAPI một nơi, sửa Pact/SCC contract nơi khác mà không có review và traceability.

### 12.1. Một thay đổi API phải cập nhật những gì?

Khi thêm field currency vào response:

1. Cập nhật OpenAPI schema/example nếu đó là public API change.
2. Cập nhật provider DTO/serializer.
3. Cập nhật Pact consumer interaction nếu consumer bắt đầu phụ thuộc currency.
4. Cập nhật SCC contract nếu provider-owned verification cần kiểm tra field.
5. Generate client/server lại theo version/template đã pin.
6. Chạy consumer client tests và provider contract verification.
7. Publish artifact mới với version/provenance rõ.
8. Kiểm tra compatibility trước khi deploy.

Không phải thay đổi nào cũng yêu cầu cập nhật tất cả artifact; chỉ cập nhật những artifact có semantics bị ảnh hưởng. Nhưng quyết định đó phải có chủ đích.

## 13. Schema validation không thay thế interaction verification

Một JSON schema validator có thể kiểm tra response có field, type, enum và required constraints đúng. Nhưng nó thường không chứng minh request/response flow hoàn chỉnh.

Ví dụ schema xác nhận response 200 có status và totalCents. Nó không chứng minh GET endpoint dùng đúng path/query parameters, request có header authentication cần thiết, status 404 được trả khi order không tồn tại, response 409 được trả khi state conflict, Location header được trả sau POST, provider chỉ cho user sở hữu order truy cập hoặc request body được xử lý theo đúng business state.

**Schema test kiểm tra shape; contract interaction test kiểm tra cách hai bên trao đổi.** Chúng bổ sung cho nhau.

### 13.1. OpenAPI response examples không phải verification result

Một example trong OpenAPI là minh họa cho người dùng và tool. Nó không chứng minh provider đã trả payload đó. Nếu example stale nhưng document vẫn hợp lệ, codegen có thể tạo model đúng theo document cũ mà runtime đã khác.

Muốn có bằng chứng, test phải gửi request tới implementation và assert response thực tế hoặc verify interaction từ consumer contract.

## 14. Generator và template có giới hạn riêng

Không có một generator duy nhất tạo cùng output cho mọi target. Output phụ thuộc generator name (java, spring, spring-cloud, webclient, resttemplate, okhttp...), library lựa chọn, generator version, OpenAPI version, schema constructs, custom templates, additional properties, type mappings và nullable/optional settings.

Một construct hợp lệ trong OpenAPI có thể được generator hỗ trợ một phần hoặc diễn giải khác. Ví dụ oneOf/anyOf/allOf, discriminator, callbacks, multipart, binary, nullable, readOnly/writeOnly và schema composition cần kiểm tra theo generator version.

### 14.1. Regenerate có thể thay đổi code không liên quan

Nâng generator có thể làm thay đổi hàng loạt imports, annotations, nullability và serialization. Một diff lớn không nhất thiết là API change, nhưng có thể làm runtime behavior thay đổi.

Quy trình an toàn:

1. Pin generator/plugin version.
2. Giữ config và custom templates trong repository.
3. Regenerate trong một change riêng dễ review.
4. Kiểm tra diff model/client/server.
5. Chạy compile và tests của generated code.
6. Chạy contract verification với provider/consumer thật.
7. Ghi version generator trong build manifest.

Không nâng generator version cùng lúc với API breaking change nếu không cần thiết; tách thay đổi giúp xác định nguyên nhân.

## 15. OpenAPI 3.0/3.1 và JSON Schema compatibility

OpenAPI 3.1 căn chỉnh schema model gần JSON Schema hơn OpenAPI 3.0, nhưng không có nghĩa mọi generator hoặc validator hỗ trợ toàn bộ vocabulary theo cùng cách. Dự án cần xác định OpenAPI version/dialect được toolchain hỗ trợ, schema keywords, $ref resolution, nullable conventions giữa 3.0 và 3.1, oneOf/anyOf/allOf generation, additionalProperties, format handling, discriminator mapping và readOnly/writeOnly semantics.

Nếu generator bỏ qua một keyword, generated DTO có thể không phản ánh đầy đủ schema. Hãy có test fixture bao gồm trường hợp biên quan trọng và schema validation trong CI.

## 16. Version drift giữa OpenAPI, generated code và runtime

Một lỗi phổ biến là các thành phần không cùng revision:

~~~text
OpenAPI revision:       commit A
Generated client:       generated from commit A
Provider deployment:    built from commit B
Consumer deployment:   built from client generated at commit A
Provider docs published: commit C
~~~

Nếu không ghi provenance, nhóm có thể debug nhầm specification hoặc artifact. Mỗi build nên lưu OpenAPI document digest/commit, generator name/version/config, generated client/server artifact version, provider source commit và image digest, Pact consumer version/Pact revision nếu dùng, SCC contract revision/stubs artifact version nếu dùng, test report và verification result.

Version string trong info.version của OpenAPI không thay thế commit SHA hoặc artifact digest. Hai document có cùng info.version vẫn có thể khác nội dung nếu không có governance.

## 17. Compatibility không chỉ là compile compatibility

Một thay đổi có thể giữ compile nhưng phá runtime:

| Thay đổi | Compile có thể pass? | Tích hợp có thể hỏng? |
|---|---:|---:|
| Provider đổi path | Có | Có |
| Provider đổi number thành string | Có | Có |
| Provider trả 200 thay vì 201 sau POST | Có | Có |
| Provider bỏ required response header | Có | Có |
| Provider đổi error body | Có | Có |
| Consumer đổi Accept header | Có | Có |
| Provider thêm enum value | Có | Có thể |
| Provider bỏ field consumer sử dụng | Có | Có |
| Provider đổi authorization policy | Có | Có |
| Provider thay đổi idempotency semantics | Có | Có |

Compile chỉ kiểm tra type compatibility trong mã đã được biên dịch. Nó không kiểm tra HTTP wire behavior của hai binary độc lập.

## 18. Ví dụ đầy đủ: client generated từ OpenAPI nhưng provider lệch schema

OpenAPI mô tả:

~~~yaml
totalCents:
  type: integer
  format: int64
~~~

Client generated có model:

~~~java
public class Order {
    private Long totalCents;
}
~~~

Provider implementation trả:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "250000"
}
~~~

Có thể xảy ra:

1. Client code compile.
2. Provider code compile.
3. Unit test provider mock repository trả DTO đúng.
4. Consumer client unit test với response fixture numeric pass.
5. Runtime provider serialize field thành string do DTO/mapper/configuration.
6. Client runtime parse fail hoặc coercion không mong muốn.

Cách khắc phục:

- Lấy raw HTTP response từ provider test environment.
- Kiểm tra token type tại $.totalCents.
- Xác định provider DTO/serializer gây ra string.
- Sửa provider để trả JSON number nếu OpenAPI/consumer yêu cầu number.
- Thêm provider contract test để bảo vệ wire response.
- Consumer test qua generated client và Pact/Stub Runner để xác minh mapping.
- Chạy lại hai phía với đúng version và lưu verification evidence.

Không sửa OpenAPI từ integer sang string chỉ để làm provider sai schema trở thành hợp lệ, trừ khi API chủ đích thay đổi representation và consumer được nâng cấp có kế hoạch.

## 19. Ví dụ đầy đủ: server generated nhưng business error không đúng

OpenAPI khai báo GET order thành công 200, order không tồn tại 404 với Problem schema, và người gọi không có quyền 403 với Problem schema. Server generator tạo controller interface và DTO. Developer triển khai:

~~~java
@Override
public ResponseEntity<Order> getOrder(String orderId) {
    return ResponseEntity.ok(orderService.getOrder(orderId));
}
~~~

Nếu getOrder không tồn tại, service có thể ném exception. Nếu không có ControllerAdvice ánh xạ exception, Spring có thể trả 500 với error body mặc định thay vì 404 Problem schema. Generated interface vẫn đúng; compile vẫn pass; một unit test mock service luôn trả order vẫn pass.

Provider contract tests cần các interaction riêng:

| Provider state | Request | Expected |
|---|---|---|
| Order exists and caller owns it | GET /v1/orders/ORD-42 | 200 + Order |
| Order does not exist | GET /v1/orders/ORD-404 | 404 + Problem |
| Order exists but caller is unauthorized | GET /v1/orders/ORD-42 | 403 + Problem |

Test phải chạy controller advice, security configuration và serializer trong boundary cần bảo vệ. Không chỉ test happy path.

## 20. Chọn chiến lược test theo rủi ro

| Rủi ro | Kiểm tra phù hợp |
|---|---|
| Client serialize sai path/header/body | Consumer client test với HTTP mock/Pact mock server |
| Provider response sai schema/status | Provider contract test/SCC generated tests |
| Client và provider không tương thích | Pact provider verification hoặc integration contract verification |
| OpenAPI document sai cú pháp/reference | OpenAPI lint/validation |
| Generated code thay đổi ngoài ý muốn | Regeneration diff + compile/tests |
| Business validation sai | Provider unit/integration tests |
| Auth/scope sai | Security tests + contract interactions |
| Timeout/retry/idempotency sai | Resilience/behavior tests chuyên biệt |
| Deploy phối hợp version sai | Pact Broker Matrix/can-i-deploy hoặc release policy tương đương |

OpenAPI validation, codegen, unit tests, contract tests và end-to-end tests tạo các loại bằng chứng khác nhau. Một pipeline tốt dùng chúng theo rủi ro, không cố biến một bước generate thành tiêu chí duy nhất.

## 21. Pipeline khuyến nghị cho Java/Spring

### 21.1. Pipeline phía provider

~~~mermaid
flowchart TD
  A["Checkout provider commit"] --> B["Validate/lint OpenAPI"]
  B --> C["Generate server code if used"]
  C --> D["Compile + unit tests"]
  D --> E["Run provider contract tests"]
  E --> F["Run security/schema/error tests"]
  F --> G["Package provider artifact"]
  G --> H["Record spec digest + generator + commit"]
  H --> I["Publish immutable artifact"]
~~~

Nếu provider dùng SCC, bước E chạy generated provider tests từ contracts đã quản lý. Nếu provider xác minh Pact, bước E chạy verifier với Pact artifacts được resolve theo policy. Nếu cả hai, lưu kết quả riêng.

### 21.2. Pipeline phía consumer

~~~mermaid
flowchart TD
  A["Checkout consumer commit"] --> B["Resolve pinned OpenAPI revision"]
  B --> C["Generate/update client"]
  C --> D["Review generated diff"]
  D --> E["Compile + unit tests"]
  E --> F["Run client tests with mock/Pact"]
  F --> G["Publish Pact if applicable"]
  G --> H["Resolve provider compatibility evidence"]
  H --> I["Deployment decision"]
~~~

Generated client cần được kiểm tra cùng client production config: base URL, TLS, authentication, timeout, error decoder, retry và serialization. Consumer tests nên gọi chính client được ứng dụng sử dụng.

### 21.3. Không generate tự động từ một document mutable mà không ghi revision

Nếu CI tải URL latest/openapi.yaml, hai lần build cùng commit có thể sinh client khác nhau. Hãy pin document artifact/version hoặc commit; nếu API document được tải từ registry, lưu digest và version. Build cần tái tạo được.

## 22. Review OpenAPI change và contract impact

Khi OpenAPI thay đổi, reviewer nên xem cả syntax diff lẫn impact tới consumer:

- Có bỏ path/method/header nào không?
- Có đổi required/optional field?
- Có đổi nullable, type, format, enum hoặc range?
- Có đổi status code hoặc response media type?
- Có đổi security requirement?
- Có đổi request/response example?
- Có thay schema reference hoặc discriminator?
- Có đổi pagination, sorting hoặc error semantics?
- Consumer nào đang dùng field/operation bị ảnh hưởng?
- Pact verification/stubs tests nào cần chạy?

Tool phân tích breaking change có thể giúp phát hiện một số schema changes, nhưng không hiểu hết business semantics hoặc consumer code. Cần kết hợp API review, consumer contracts và provider verification.

### 22.1. Thêm field không phải lúc nào cũng non-breaking

Thêm optional response field thường tương thích nếu consumer bỏ qua field lạ. Nhưng client có cấu hình strict deserialization có thể fail. Thêm enum value có thể làm generated enum cũ không parse được. Thêm required request field là breaking đối với client cũ. Compatibility cần xem cả wire format và behavior của runtime clients.

## 23. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Generated client compile nhưng gọi 404 | Provider path/version khác document | Contract interaction test và kiểm tra deployed route |
| Client parse response fail | Provider type/null/body lệch schema | Raw response, Jackson config và provider verification |
| Client test với mock pass nhưng integration fail | Mock fixture không đại diện provider | Pact/provider verification hoặc test môi trường tích hợp |
| Server generated compile nhưng trả 500 | Business logic/error mapping chưa hoàn thiện | Provider tests cho error states |
| DTO generated khác mong đợi | Generator version/options/schema constructs | Pin config, review generated diff |
| Null field biến mất | Serialization inclusion policy | Test raw JSON và nullable/optional semantics |
| Enum mới làm client cũ fail | Unknown enum policy | Compatibility policy và backward-compatible client handling |
| Date/time lệch timezone | Generator/Jackson/timezone config | Test format/offset với raw payload |
| 401/403 không đúng | Security wiring khác document hoặc policy | Provider security tests |
| Error decoder không nhận Problem Details | Content-Type/body schema khác | Contract error response |
| OpenAPI lint pass nhưng API lỗi | Lint chỉ kiểm tra document | Runtime contract verification |
| Generated server test pass nhưng consumer lỗi | Consumer expectation khác hoặc test mock quá rộng | Pact/consumer contract và client integration |
| Regenerate tạo diff lớn | Generator/template version thay đổi | Pin version, tách generator upgrade |
| Hai phía generate cùng spec nhưng vẫn lỗi | Specification sai hoặc runtime drift | Kiểm tra spec với consumer needs và provider behavior |

## 24. Checklist: chỉ generate một phía có đủ không?

### Specification và provenance
- [ ] OpenAPI document được version hóa hoặc pin bằng digest.
- [ ] Version/dialect và $ref được validate.
- [ ] Generator version, library và options được ghi.
- [ ] Required/nullable/enum/format được review.
- [ ] Error responses và security schemes được mô tả đủ.

### Generated client
- [ ] Client code được regenerate từ document đúng revision.
- [ ] Serialization/deserialization được test bằng payload thực.
- [ ] Base URL, auth, TLS, timeout và error decoder được cấu hình.
- [ ] Consumer test gọi client production qua mock/Pact server.
- [ ] Có bằng chứng provider thật đáp ứng interaction cần thiết.

### Generated server
- [ ] Generated interface/controller không bị nhầm với business implementation.
- [ ] Validation, security, exception mapping và serializer được cấu hình.
- [ ] Provider tests chạy implementation thật.
- [ ] Happy path, error path, headers và content types được kiểm tra.
- [ ] Contract test dùng fixture/state cô lập.

### Tương thích hai phía và CI
- [ ] OpenAPI change được review impact.
- [ ] Pact hoặc SCC được dùng để kiểm tra interaction phù hợp.
- [ ] Pact Broker/stubs artifact có version và provenance bất biến nếu dùng.
- [ ] Consumer/provider verification result được lưu.
- [ ] Build không dựa vào document latest hoặc generated code mutable.
- [ ] Có test cho rủi ro ngoài schema như retry/idempotency/auth nếu cần.
- [ ] Deploy gate kiểm tra đúng versions của consumer và provider.

## 25. Tài liệu tham khảo

- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [OpenAPI Generator documentation](https://openapi-generator.tech/docs/usage/)
- [OpenAPI Generator — Java generators](https://openapi-generator.tech/docs/generators/java/)
- [OpenAPI Generator — Spring generator](https://openapi-generator.tech/docs/generators/spring/)
- [Pact — Getting started and matching](https://docs.pact.io/getting_started/matching)
- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact JVM — Provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)

Các generator options, server templates, JSON Schema/OpenAPI support và framework integrations thay đổi theo release. Đối chiếu tài liệu đúng phiên bản được pin trong dự án; không giả định một keyword được OpenAPI specification cho phép thì mọi generator đều tạo cùng một Java type hoặc runtime behavior.

---

**Kết luận:** Chỉ sinh client từ OpenAPI tạo ra mã gọi API dựa trên document; chỉ sinh server tạo ra adapter/interface để provider triển khai. Cả hai đều không chứng minh hai ứng dụng độc lập đang tương thích khi chạy. OpenAPI validation bảo vệ chất lượng specification, generated-code tests bảo vệ codegen output, còn Pact/Spring Cloud Contract provider verification kiểm tra các interaction giữa consumer và provider. Kết hợp các lớp này với version pinning, fixture cô lập, test error/security paths và CI provenance sẽ giúp nhóm Java/Spring phát hiện spec drift và breaking integration trước khi deploy.

