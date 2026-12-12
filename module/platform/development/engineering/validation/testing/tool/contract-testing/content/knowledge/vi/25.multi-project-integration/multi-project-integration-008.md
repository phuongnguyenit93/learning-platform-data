# Hợp đồng tại API gateway và dịch vụ chuyển tiếp

## Mục tiêu bài học

Trong kiến trúc nhiều dịch vụ, client thường không gọi trực tiếp từng backend. Request đi qua **API gateway**, nơi có thể xác thực, định tuyến, đổi path, bổ sung header, giới hạn tốc độ, chuyển đổi giao thức hoặc kết hợp dữ liệu từ nhiều dịch vụ. Gateway vì vậy là một ranh giới tích hợp có hành vi quan sát được. Một thay đổi route hoặc quy tắc chuyển tiếp có thể làm hỏng client dù các dịch vụ phía sau vẫn hoạt động bình thường.

Bài học thuộc module **Thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract**. Nội dung tập trung vào hợp đồng giữa client và gateway, hợp đồng giữa gateway với dịch vụ phía sau, và cách kiểm tra phép biến đổi request/response trong Spring Cloud Gateway.

Sau bài học, bạn có thể:

- Xác định các ranh giới contract riêng biệt trong luồng client → gateway → downstream service.
- Phân biệt gateway đóng vai trò provider với client bên ngoài và consumer với dịch vụ phía sau.
- Quyết định khi nào cần Pact riêng cho từng hop và khi nào integration test là phù hợp.
- Kiểm tra path routing, method, query, header, body, authentication và response mapping.
- Viết consumer contract và provider verification bằng Pact JVM cho gateway.
- Dùng Spring Cloud Contract để mô tả API phía dịch vụ và sinh stub phục vụ kiểm thử gateway.
- Kiểm tra timeout, downstream failure, retry, fallback và correlation ID.
- Tổ chức Pact Broker, version, CI và deployment gate cho gateway cùng các dịch vụ liên quan.

## 1. Gateway nằm ở đâu trong chuỗi contract?

Giả sử hệ thống thương mại điện tử có ba thành phần:

- **Checkout Web** là client gửi yêu cầu xem giá.
- **Edge Gateway** là API gateway công khai, chạy bằng Spring Cloud Gateway.
- **Pricing Service** là provider nội bộ, cung cấp dữ liệu giá.

Luồng request:

~~~text
Checkout Web
    |
    | GET /api/prices/sku-42
    v
Edge Gateway
    |
    | GET /prices/sku-42
    v
Pricing Service
    |
    | JSON price response
    v
Edge Gateway
    |
    | JSON response công khai
    v
Checkout Web
~~~

Gateway có thể chỉ chuyển tiếp request gần như nguyên trạng, hoặc thực hiện thêm:

- Định tuyến theo path, host, method, header hoặc query.
- Loại bỏ hoặc thêm prefix path.
- Xác thực token và chuyển tiếp identity claims.
- Bổ sung trace/correlation headers.
- Giới hạn tốc độ và từ chối request vượt quota.
- Chuyển đổi request/response hoặc chuẩn hóa lỗi.
- Gọi nhiều downstream services rồi tổng hợp response.
- Áp dụng timeout, retry, circuit breaker hoặc fallback.
- Chọn phiên bản backend hoặc route theo tenant, region hay rollout policy.

Những hành vi này nằm trên đường đi của request và có thể ảnh hưởng trực tiếp tới client. Khi client phụ thuộc vào hành vi của gateway, gateway là một **provider contract boundary**.

## 2. Một gateway có thể là provider và consumer cùng lúc

Trong cùng một luồng, Edge Gateway có hai vai trò:

1. **Provider đối với Checkout Web:** cung cấp endpoint công khai, response shape, status code và quy tắc HTTP mà client sử dụng.
2. **Consumer đối với Pricing Service:** gửi request nội bộ và phụ thuộc vào response mà Pricing cung cấp.

Có thể biểu diễn bằng hai Pact relationships:

~~~text
Pact relationship A:
  Consumer: checkout-web
  Provider: edge-gateway
  Contract: public API mà Checkout gọi

Pact relationship B:
  Consumer: edge-gateway
  Provider: pricing-service
  Contract: API nội bộ mà gateway gọi
~~~

Hai relationships không nên bị gộp thành một Pact duy nhất. Chúng có consumer, provider và kỳ vọng khác nhau.

| Ranh giới | Consumer | Provider | Điều cần bảo vệ |
| --- | --- | --- | --- |
| Public edge API | Checkout Web | Edge Gateway | Endpoint công khai và response client nhận |
| Internal pricing API | Edge Gateway | Pricing Service | Request gateway gửi và response gateway cần |
| Internal inventory API | Edge Gateway | Inventory Service | Hợp đồng tồn kho nếu gateway gọi service này |
| Gateway integration | Gateway cùng downstream test doubles | Các service test server | Routing, rewrite, headers, aggregation và error mapping |

Nếu gateway là reverse proxy thuần túy, một số dữ liệu có thể được chuyển tiếp gần như nguyên trạng. Không nhất thiết tạo Pact relationship nội bộ cho mỗi route nếu gateway không có consumer logic riêng và downstream contract đã được kiểm tra ở nơi khác. Quyết định phải dựa trên **ranh giới phụ thuộc thực tế**, không dựa trên số lượng service.

## 3. Phân biệt hợp đồng công khai và hợp đồng nội bộ

Một lỗi thiết kế thường gặp là dùng response của Pricing Service làm contract trực tiếp cho Checkout, trong khi Checkout thực tế chỉ gọi gateway. Điều đó khiến client phụ thuộc vào cấu trúc nội bộ của Pricing và làm gateway khó thay đổi.

Ví dụ Pricing nội bộ trả:

~~~json
{
  "sku": "sku-42",
  "basePriceMinor": 219000,
  "discountMinor": 20000,
  "currencyCode": "VND",
  "pricingSource": "campaign-engine",
  "calculatedAt": "2026-12-12T02:30:00Z"
}
~~~

Gateway có thể công khai response ổn định hơn:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Checkout chỉ cần giá cuối cùng và currency. Gateway có thể đổi backend sang một hệ thống khác mà không cần thay đổi public contract.

### 3.1. Public contract mô tả điều client quan sát được

Public contract nên xác định:

- Public path và HTTP method.
- Query parameters và headers client cần gửi.
- Authentication/authorization behavior mà client nhìn thấy.
- Status code và response body.
- Error format và các trường lỗi ổn định.
- Các field optional, nullability và semantics.
- Header response có ý nghĩa với client, chẳng hạn cache control hoặc request ID.
- Các giới hạn công khai mà client cần biết, ví dụ pagination hoặc rate-limit response.

Public contract không cần mô tả tên service nội bộ, URL cluster, database table hoặc header điều khiển giữa gateway và Pricing nếu client không nhìn thấy chúng.

### 3.2. Internal contract mô tả request gateway thực sự gửi

Internal contract giữa Edge Gateway và Pricing có thể xác định:

- Internal path, method và query.
- Service authentication hoặc identity context.
- Header truyền tenant, locale hoặc correlation ID.
- Body sau khi gateway biến đổi.
- Kiểu dữ liệu và semantics response.
- Status code mà gateway xử lý.
- Error body nếu gateway dựa vào đó để quyết định mapping/fallback.

Internal contract có thể thay đổi độc lập với public contract, miễn gateway tiếp tục thực hiện đúng public behavior.

### 3.3. Gateway không nên vô tình công khai chi tiết nội bộ

Nếu gateway trả nguyên response nội bộ, client có thể bắt đầu phụ thuộc vào field vốn chỉ phục vụ service-to-service. Khi Pricing đổi tên field, bỏ metadata hoặc chuyển backend, public clients có thể bị ảnh hưởng.

Một facade có chủ đích giúp giữ public schema ổn định, chỉ phát hành dữ liệu client được phép thấy, chuẩn hóa lỗi và status code, tách tốc độ phát triển backend khỏi client, và cho phép gateway tổng hợp nhiều service mà client không cần biết topology.

Nếu passthrough là yêu cầu có chủ đích, hãy ghi rõ đó là một phần public contract và kiểm tra chính xác headers/status/body được phép đi qua.

## 4. Thiết kế route trong Spring Cloud Gateway

Spring Cloud Gateway thường khai báo route bằng properties/YAML hoặc Java DSL. Ví dụ gateway nhận path công khai /api/prices/** và chuyển tiếp tới Pricing Service với prefix /api được loại bỏ:

~~~yaml
spring:
  cloud:
    gateway:
      routes:
        - id: pricing-route
          uri: http://pricing-service:8080
          predicates:
            - Path=/api/prices/**
          filters:
            - StripPrefix=1
~~~

Request:

~~~http
GET /api/prices/sku-42 HTTP/1.1
Host: api.example.test
~~~

Sau StripPrefix=1, downstream nhận path:

~~~http
GET /prices/sku-42 HTTP/1.1
Host: pricing-service:8080
~~~

Đây là route minh họa. Cần kiểm tra path segment thực tế, context path của backend, service discovery, TLS và route order trong ứng dụng.

### 4.1. Routing là hành vi có thể quan sát và cần test

Một cấu hình route sai có thể gửi request tới nhầm service, loại quá nhiều hoặc quá ít path segments, không match trailing slash, match route rộng hơn route cụ thể, chỉ định sai HTTP method, làm mất query string, chọn nhầm backend theo host/header hoặc bỏ qua route cần authentication.

Consumer Pact ở public boundary có thể phát hiện gateway trả response sai, nhưng không phải lúc nào cũng cho biết route sai ở đâu. Gateway integration tests với downstream stubs giúp xác nhận request đã được chuyển đúng path, method, query và header.

### 4.2. Route order và specificity

Khi nhiều route có predicate chồng lấn, thứ tự và mức độ cụ thể có thể ảnh hưởng kết quả. Ví dụ:

~~~yaml
routes:
  - id: price-detail
    uri: http://pricing-service:8080
    predicates:
      - Path=/api/prices/**
      - Method=GET

  - id: generic-api
    uri: http://legacy-api:8080
    predicates:
      - Path=/api/**
~~~

Nếu route cụ thể không được chọn như dự kiến, request có thể rơi vào route tổng quát. Viết integration test cho cả route cụ thể và route fallback, đặc biệt khi cấu hình thay đổi trong quá trình refactor.

## 5. Kiểm tra phép biến đổi request

Gateway có thể thay đổi request trước khi gửi tới downstream. Các thay đổi đó phải có chủ đích và được test.

| Thành phần | Ví dụ biến đổi | Điều cần xác minh |
| --- | --- | --- |
| Path | /api/prices/sku-42 → /prices/sku-42 | Đúng path và không mất resource ID |
| Query | Giữ currency=VND, thêm page size mặc định | Không mất hoặc đổi sai query |
| Header | Thêm X-Correlation-Id | Downstream nhận được ID hợp lệ |
| Identity | Chuyển claims đã xác thực thành service context | Không tin header identity do client tự gửi |
| Body | Chuyển public DTO thành internal request | Field và semantics đúng |
| Host | Định tuyến tới host backend | Không làm lộ host nội bộ cho client |
| Method | Giữ GET/POST hoặc ánh xạ theo policy | Không đổi method ngoài hợp đồng |
| Content type | Chuẩn hóa JSON media type | Body được downstream parse đúng |

### 5.1. Không tin identity header do client tự gửi

Giả sử client gửi:

~~~http
X-User-Id: admin
~~~

Gateway không nên chuyển tiếp giá trị này như danh tính đã xác thực nếu client có thể tự đặt header. Gateway cần xác thực token/session, lấy claims đáng tin cậy rồi tạo service identity context theo policy.

Test nên chứng minh request không xác thực bị từ chối theo public contract, header identity giả từ client không được tin cậy, request đã xác thực tạo context đúng cho downstream, và secret/token không bị ghi log hoặc trả ngược về client.

Pact public contract có thể kiểm tra status/error cho trường hợp chưa xác thực. Gateway integration test cần kiểm tra header nội bộ được tạo đúng mà không tiết lộ credential.

### 5.2. Query string và encoding

Ví dụ client gọi:

~~~http
GET /api/prices/sku-42?currency=VND&region=vn-south
~~~

Gateway phải giữ hoặc biến đổi query theo contract. Các lỗi dễ xảy ra gồm mất query khi rewrite path, decode rồi encode sai ký tự, nhân đôi parameter, đổi cách mã hóa làm downstream parse khác, hoặc đưa query nội bộ ra public response/log.

Contract nên kiểm tra ý nghĩa của query và giá trị cần thiết. Integration test có thể xác minh raw request tới downstream khi encoding là một phần quan trọng của behavior.

## 6. Kiểm tra response và error mapping

Gateway có thể trả response của downstream nguyên trạng hoặc chuyển đổi nó sang public response. Cần xác định policy rõ ràng.

Ví dụ Pricing trả lỗi nội bộ:

~~~json
{
  "code": "PRICE_RECORD_MISSING",
  "internalMessage": "No active row for sku-42",
  "database": "pricing-primary"
}
~~~

Gateway chuẩn hóa thành public error:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.test/problems/price-not-found",
  "title": "Không tìm thấy giá",
  "status": 404,
  "code": "PRICE_NOT_FOUND",
  "requestId": "req-7f21"
}
~~~

Public client cần format ổn định. Chi tiết database, hostname hoặc internal exception không nên rò rỉ.

### 6.1. Mapping status code cần nhất quán

| Downstream outcome | Gateway behavior có thể chọn | Điều public contract cần nói |
| --- | --- | --- |
| Pricing 200 | Trả response thành công hoặc mapped DTO | Status và public fields |
| Pricing 400 | Chuyển lỗi validation đã chuẩn hóa | Public error code/field |
| Pricing 401/403 | Phụ thuộc trust boundary và auth policy | Client cần đăng nhập hay không có quyền |
| Pricing 404 | Trả public not found | Không tiết lộ nội bộ |
| Pricing 429 | Trả rate limit hoặc áp dụng policy gateway | Retry guidance/headers nếu có |
| Pricing 5xx | Trả lỗi upstream ổn định | Client nhận lỗi tạm thời |
| Pricing timeout | Gateway tạo response timeout/gateway error theo policy | Status và request ID |
| Pricing connection failure | Gateway trả lỗi upstream theo policy | Error envelope ổn định |

Không nên để gateway trả status tùy ý theo exception mapping ngầm. Hãy quy định mapping cần thiết cho client và test những trường hợp mà client có hành vi khác nhau.

### 6.2. Error body cũng là contract

Nếu Checkout đọc field code để hiển thị thông báo hoặc quyết định retry, code phải được kiểm tra trong Pact. Nếu client chỉ cần status và request ID, không nên khóa toàn bộ nội dung debug nội bộ.

Không dùng matcher quá rộng cho mọi lỗi nếu client cần phân biệt not found, validation, unauthorized và temporary upstream failure.

## 7. Viết Pact cho public gateway API

Checkout là consumer, Edge Gateway là provider. Consumer Pact mô tả public endpoint mà Checkout thực sự gọi.

Ví dụ Pact JVM DSL minh họa:

~~~java
@Pact(consumer = "checkout-web", provider = "edge-gateway")
RequestResponsePact readsPublicPrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has a public VND price")
        .uponReceiving("checkout requests a product price")
        .path("/api/prices/sku-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberType("priceMinor", 199000)
            .stringValue("currency", "VND"))
        .toPact();
}
~~~

Đây là ví dụ khái niệm; import, Pact DSL method và test runner cần khớp phiên bản Pact JVM của dự án.

Consumer test phải gọi **gateway client adapter** của Checkout qua mock server do Pact quản lý. Không chỉ tạo file Pact thủ công rồi coi đó là bằng chứng client gửi đúng request.

### 7.1. Chỉ mô tả điều Checkout phụ thuộc

Nếu Checkout không đọc pricingSource, calculatedAt hoặc internal debug fields, không đưa chúng vào public Pact chỉ vì Pricing trả các field đó.

Nếu Checkout cần currency chính xác để định dạng tiền, dùng expectation tương ứng. Nếu chỉ cần kiểu số cho priceMinor, matcher kiểu số có thể phù hợp. Example là giá trị minh họa; matcher quyết định mức ràng buộc thực tế.

### 7.2. Gateway provider verification

Provider verification lấy Pact của Checkout và gọi Edge Gateway thật. Gateway phải được khởi động trong test environment, còn Pricing có thể được thay bằng downstream test server nếu mục tiêu là kiểm tra public behavior và route integration.

Provider state:

~~~text
"sku-42 has a public VND price"
  -> chuẩn bị downstream response cho Pricing
  -> bật route pricing-route
  -> cấu hình test authentication nếu interaction yêu cầu
~~~

Verifier gọi public path /api/prices/sku-42. Test cần xác minh gateway tạo response đúng. Nếu dùng stub cho Pricing, hãy bảo đảm stub chỉ thay thế dependency phía sau gateway; không mock gateway controller/filter chính.

### 7.3. Khi nào cần test end-to-end với Pricing thật?

Pact provider verification cho gateway với downstream stub chứng minh gateway đáp ứng public contract trong điều kiện downstream được kiểm soát. Nó không chứng minh toàn bộ Pricing production hoạt động.

Có thể bổ sung một số integration/e2e tests chạy gateway cùng Pricing thật cho luồng quan trọng, nhưng không cần biến mọi Pact interaction thành test xuyên toàn bộ microservice landscape. Test từng boundary giúp định vị lỗi tốt hơn và giảm coupling giữa release cycles.

## 8. Viết contract riêng giữa gateway và downstream service

Gateway gọi Pricing qua internal API. Edge Gateway vì thế là consumer của Pricing.

Ví dụ internal request:

~~~http
GET /prices/sku-42?region=vn-south HTTP/1.1
X-Correlation-Id: req-7f21
X-Tenant-Id: tenant-demo
~~~

Response nội bộ:

~~~json
{
  "sku": "sku-42",
  "basePriceMinor": 219000,
  "discountMinor": 20000,
  "currencyCode": "VND"
}
~~~

Pact relationship nội bộ:

~~~text
Consumer: edge-gateway
Provider: pricing-service
Interaction: gateway retrieves internal price details
Provider state: sku-42 has an active price in vn-south
~~~

Contract này cho phép Pricing đổi implementation nhưng vẫn phải giữ API mà gateway phụ thuộc. Nó cũng cho phép gateway phát hiện trước khi triển khai rằng Pricing candidate không còn đáp ứng internal contract.

### 8.1. Không tái sử dụng public Pact làm internal Pact

Public Pact mô tả response mà Checkout cần. Internal Pact mô tả response mà gateway cần từ Pricing. Hai response có thể khác nhau về field, status, authentication và version.

Nếu dùng public Pact để verify trực tiếp Pricing, gateway facade sẽ bị bỏ qua và client có thể vô tình phụ thuộc backend.

### 8.2. Gateway consumer test phải gọi adapter thật

Nếu gateway dùng PricingClient hoặc WebClient wrapper, consumer Pact test nên gọi adapter này qua Pact mock server để kiểm tra URL/path và method, query parameters, headers/service authentication, body serialization nếu có, response deserialization và mapping lỗi.

Nếu chỉ mock PricingClient trong unit test, test không kiểm tra request HTTP mà gateway thực sự gửi tới Pricing.

## 9. Kiểm tra forwarding bằng downstream test server

Pact tests cho từng boundary rất quan trọng, nhưng gateway còn có các phép biến đổi route cần integration test riêng.

Một test server như WireMock hoặc MockWebServer có thể nhận request từ gateway và ghi lại path cuối cùng, query string, HTTP method, headers, body và số lần request do retry.

Ví dụ kịch bản:

~~~text
Given:
  pricing downstream test server đang lắng nghe
  gateway route /api/prices/** đã bật

When:
  gửi GET /api/prices/sku-42?region=vn-south vào gateway

Then:
  downstream nhận GET /prices/sku-42?region=vn-south
  header X-Correlation-Id tồn tại
  body không bị thêm field ngoài policy
  gateway trả response public đã định nghĩa
~~~

Ví dụ này kiểm tra cả hai phía của gateway trong một test, nhưng không thay thế Pact relationship giữa gateway và Pricing. Test server chỉ chứng minh gateway tạo request đúng theo expectation của test.

### 9.1. Cấu hình route test với URI động

Trong Spring Cloud Gateway, test có thể cấu hình URI của route trỏ tới WireMock server đang chạy ở port động. Dùng property override hoặc route locator test configuration để không phụ thuộc port cố định.

Không hardcode một port dùng chung nếu nhiều CI workers có thể chạy đồng thời. Đảm bảo server test được start trước khi gateway route được khởi tạo hoặc refresh route theo cách framework hỗ trợ.

### 9.2. Test đúng converter và filter đang dùng

Nếu gateway có custom filter hoặc global filter, test phải khởi động đúng cấu hình ứng dụng. Một unit test gọi trực tiếp helper rewrite path không chứng minh filter chain thật chạy theo thứ tự dự kiến.

Cần kiểm tra route predicates, filters, global filters, security chain và exception handlers cùng nhau khi chúng ảnh hưởng tới public behavior.

## 10. Header, correlation ID và observability

Gateway thường là nơi thích hợp để tạo hoặc tiếp nhận request ID, trace context và correlation metadata.

Ví dụ:

~~~http
X-Correlation-Id: req-7f21
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Các quy tắc nên xác định:

- Nếu client gửi correlation ID hợp lệ, gateway có giữ hay chuẩn hóa?
- Nếu client không gửi, gateway có tạo ID mới?
- Header nào được chuyển tiếp tới downstream?
- Header nào phải loại bỏ vì không đáng tin cậy?
- Response có trả request ID để client gửi khi báo lỗi?
- Trace context có được tiếp tục xuyên service boundary?

Không đưa giá trị trace cụ thể vào Pact exact matcher nếu consumer không phụ thuộc giá trị cố định. Có thể kiểm tra header tồn tại hoặc đúng format bằng matcher thích hợp; gateway integration test kiểm tra header được chuyển tiếp tới downstream.

Observability metadata không nên làm public contract phình to. Chỉ công khai những header mà client cần sử dụng hoặc hỗ trợ chẩn đoán.

## 11. Authentication, authorization và tenant context

Gateway có thể xác thực token rồi chuyển tiếp request tới service. Hợp đồng cần tách hai loại behavior.

**Public edge behavior:**

- Thiếu credential: response unauthorized theo policy.
- Credential không hợp lệ: bị từ chối.
- Người dùng không đủ quyền: response forbidden.
- Credential hợp lệ: request được tiếp nhận.

**Internal forwarding behavior:**

- Gateway tạo hoặc chuyển tiếp identity context đáng tin cậy.
- Downstream chỉ chấp nhận nguồn identity đã được xác thực.
- Tenant context được gắn đúng với request.
- Header giả do client gửi không ghi đè identity claims.
- Token và secret không bị ghi log hoặc phản hồi về client.

Ví dụ gateway có thể truyền:

~~~http
X-Authenticated-Subject: user-42
X-Tenant-Id: tenant-demo
X-Correlation-Id: req-7f21
~~~

Đây là header minh họa, không phải chuẩn bảo mật tự động. Trong hệ thống thật, cần bảo vệ channel gateway-service, giới hạn nguồn được phép gửi header, và cân nhắc token exchange hoặc signed internal identity assertion.

### 11.1. Không publish secret vào Pact

Pact artifact có thể được lưu lâu dài trong Broker. Dùng token giả hoặc placeholder trong contract; credential thật chỉ được cấp runtime qua secret manager.

Contract có thể kiểm tra behavior khi có/không có authorization mà không cần lưu bearer token production.

## 12. Timeout, retry, circuit breaker và fallback

Gateway thêm một network hop nên phải có policy khi downstream chậm hoặc lỗi.

### 12.1. Timeout

Nếu Pricing không phản hồi trong thời gian cho phép, gateway có thể trả public error ổn định. Contract cần xác định status/error body mà client dựa vào; integration test cần mô phỏng downstream chậm để xác nhận gateway không treo vô hạn.

Không kiểm tra thời lượng tuyệt đối quá chặt trong Pact, vì thời gian chạy phụ thuộc môi trường. Kiểm tra policy timeout bằng integration test có tolerance phù hợp.

### 12.2. Retry và idempotency

Retry có thể hữu ích với lỗi tạm thời, nhưng có thể gây tác dụng phụ nếu request không idempotent.

- GET thường có thể retry theo policy nếu service semantics cho phép.
- POST tạo đơn hàng hoặc thanh toán không được retry mù quáng.
- Nếu hỗ trợ retry POST, cần idempotency key và downstream phải thực hiện deduplication.
- Gateway không nên retry 4xx validation/auth như thể đó là lỗi tạm thời.
- Số lần retry, backoff và timeout tổng phải phù hợp deadline của client.

Integration test có thể dùng downstream stub trả 503 lần đầu rồi 200 lần sau để kiểm tra retry count. Với request tạo side effect, test cần chứng minh một logical operation không tạo hai giao dịch.

### 12.3. Circuit breaker và fallback

Khi Pricing liên tục lỗi, circuit breaker có thể mở và gateway trả fallback hoặc service unavailable. Fallback phải có semantics rõ:

- Có thể trả dữ liệu cache cũ không?
- Nếu có, response có đánh dấu stale không?
- Giá cũ có được phép dùng cho checkout hay chỉ để hiển thị?
- Client có phân biệt fallback với response trực tiếp không?
- Fallback có thể vô tình che giấu lỗi provider kéo dài không?

Không trả giá trị giả như 0 chỉ để tránh lỗi. Nếu fallback là một phần public behavior, hãy đưa nó vào contract và kiểm tra các điều kiện kích hoạt ở integration tests.

## 13. Gateway tổng hợp nhiều dịch vụ

Một BFF/API gateway có thể gọi Pricing và Inventory để tạo một response:

~~~text
Checkout
   |
   v
Edge Gateway
   |                 |
   v                 v
Pricing Service   Inventory Service
   |                 |
   +--------+--------+
            |
            v
      Public response
~~~

Public response có thể là:

~~~json
{
  "sku": "sku-42",
  "price": {
    "amountMinor": 199000,
    "currency": "VND"
  },
  "availability": {
    "available": true,
    "quantityBand": "IN_STOCK"
  }
}
~~~

Trong trường hợp này có ít nhất ba contract concerns:

1. Checkout ↔ Edge Gateway: public aggregate response.
2. Edge Gateway ↔ Pricing: price request/response.
3. Edge Gateway ↔ Inventory: stock request/response.

Gateway integration test cần xác minh aggregation logic, chẳng hạn một downstream timeout, một response thiếu dữ liệu hoặc currency không thống nhất. Pact từng hop bảo vệ cấu trúc và semantics mà gateway phụ thuộc; test aggregation bảo vệ quy tắc kết hợp.

### 13.1. Partial failure phải được định nghĩa

Nếu Pricing thành công nhưng Inventory lỗi, gateway có thể fail toàn bộ request, trả price cùng availability không xác định, trả partial response có field status, hoặc dùng cache theo policy.

Không để behavior phụ thuộc tình cờ vào thứ tự future completion hoặc exception mapping. Public contract cần thể hiện response client nhận trong từng trạng thái có ý nghĩa.

### 13.2. Không biến Pact thành test cho mọi tổ hợp downstream

Nếu có ba downstream, mỗi service có nhiều trạng thái, tổ hợp có thể tăng rất nhanh. Dùng Pact để bảo vệ từng dependency contract mà gateway thực sự tiêu thụ; dùng integration tests có chọn lọc cho quy tắc orchestration và partial failure.

## 14. Dùng Spring Cloud Contract để mô tả downstream API

Spring Cloud Contract có thể được dùng khi provider sở hữu contract DSL và sinh test/stub artifact. Ví dụ contract Groovy rút gọn cho Pricing:

~~~groovy
Contract.make {
    description "Pricing returns the active VND price for a SKU"

    request {
        method GET()
        urlPath("/prices/sku-42") {
            queryParameters {
                parameter("region", "vn-south")
            }
        }
        headers {
            header("X-Correlation-Id", $(consumer(regex('[a-zA-Z0-9-]+')),
                                               producer('req-7f21')))
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            basePriceMinor: 219000,
            discountMinor: 20000,
            currencyCode: "VND"
        )
    }
}
~~~

Đây là ví dụ minh họa cú pháp DSL; API matcher và import có thể khác theo phiên bản Spring Cloud Contract. Trong contract thật, cần dùng matcher syntax đúng với release train và project setup.

Từ contract này, provider có thể sinh test để xác minh Pricing implementation. Stub artifact có thể được publish lên Maven repository để gateway integration tests dùng.

### 14.1. Stub giúp kiểm tra gateway nhưng không chứng minh provider thật

Gateway test dùng stub Pricing có thể xác minh gateway gọi đúng path/query/header, parse response theo internal contract, map response thành public response và xử lý status/error đã được stub trả về.

Nó không chứng minh Pricing database, repository hoặc business logic tạo response đó đúng. Provider-generated tests cần chạy trong dự án Pricing để kiểm tra implementation.

### 14.2. Tránh stub drift

Stub phải được sinh từ contract version đã được review và publish. Không sửa stub thủ công để làm gateway test pass khi contract/provider chưa thay đổi.

Nếu gateway integration tests dùng stub artifact, lưu rõ version stub và contract version để truy vết. Một test pass với stub cũ không chứng minh gateway tương thích với contract mới nhất.

## 15. Tổ chức Pact Broker cho gateway

Pact Broker cần participant names và versions nhất quán.

Ví dụ:

~~~text
checkout-web
  version: C220
  branch: main

edge-gateway
  version: G310
  branch: main

pricing-service
  version: P410
  branch: main
~~~

Relationships:

~~~text
checkout-web C220 -> edge-gateway G310
edge-gateway G310 -> pricing-service P410
~~~

Gateway vừa là provider vừa là consumer, nhưng vẫn là một participant version cho một build gateway. Cùng version G310 có thể có verification results ở nhiều phía:

- Gateway provider verification với Pact do Checkout publish.
- Gateway consumer verification với Pact mà gateway publish cho Pricing.

Khi gateway thay đổi, cần xem xét cả hai tập bằng chứng. Nếu chỉ chạy public provider verification, gateway có thể trả đúng public response trong test với stub nhưng vẫn gửi internal request sai tới Pricing thật.

### 15.1. Selectors phải phản ánh các version còn được hỗ trợ

Provider verification của gateway cần lấy Pact consumer versions theo policy, chẳng hạn deployed/released versions và branch chính. Gateway consumer verification với Pricing cũng cần xét Pact/versions nội bộ liên quan.

Không chỉ xác minh Pact mới nhất nếu client cũ vẫn đang triển khai. Ngược lại, không cần giữ một consumer version đã hết hỗ trợ hợp lệ vô thời hạn nếu policy lifecycle đã kết thúc.

### 15.2. can-i-deploy cho gateway

Trước khi deploy G310 vào staging/production, pipeline có thể kiểm tra:

~~~bash
pact-broker can-i-deploy \
  --pacticipant edge-gateway \
  --version G310 \
  --to-environment production
~~~

Lệnh minh họa kiểm tra compatibility của participant version với các versions liên quan trong environment theo dữ liệu Broker và policy selectors. Cần bảo đảm consumer/provider verification results đã được publish, deployment/release records phản ánh môi trường thật và environment được cấu hình đúng.

Nếu gate thất bại vì gateway không tương thích với Checkout hoặc Pricing, không ghi deployment record để làm trạng thái Broker có vẻ hợp lệ.

## 16. CI/CD cho nhiều dự án

Một luồng CI điển hình có thể chia theo repository.

### 16.1. Checkout Web CI

~~~text
1. Chạy unit tests.
2. Chạy Checkout consumer Pact tests với mock gateway.
3. Tạo Pact artifact cho checkout-web version C220.
4. Publish Pact sau khi tests pass.
5. Trigger provider verification cho edge-gateway.
~~~

### 16.2. Edge Gateway CI

~~~text
1. Build gateway version G310.
2. Chạy unit tests cho route/filter/helper.
3. Chạy gateway consumer Pact tests với mock Pricing.
4. Publish Pact edge-gateway -> pricing-service.
5. Chạy provider verification cho edge-gateway với Pact của Checkout.
6. Chạy integration tests với downstream stubs để kiểm tra routing/rewrite/headers.
7. Publish consumer verification và provider verification results.
8. Chạy can-i-deploy cho environment đích trước deploy.
~~~

Nếu consumer Pact tests và provider verification được cấu hình trong cùng một Maven/Gradle project, tách nhóm theo lifecycle/profile để developer có thể chạy nhanh nhưng CI vẫn chạy đầy đủ.

### 16.3. Pricing Service CI

~~~text
1. Build provider version P410.
2. Chạy unit/repository tests.
3. Chạy provider verification với Pact do edge-gateway publish.
4. Chạy Spring Cloud Contract generated tests nếu project sử dụng.
5. Publish verification results gắn với P410.
6. Publish stub artifact theo policy nếu gateway cần dùng.
~~~

### 16.4. Thứ tự triển khai và versioning

Gateway có thể được deploy độc lập với Pricing, nhưng mỗi candidate phải được kiểm tra với downstream version đang dùng hoặc version dự kiến tương thích.

Một quy trình ví dụ:

1. Pricing thay đổi internal response, chạy provider tests và publish verification.
2. Edge Gateway chạy consumer verification với Pricing candidate.
3. Gateway chạy public provider verification với các Checkout Pact cần hỗ trợ.
4. Gateway candidate vượt can-i-deploy vào environment.
5. Deploy gateway artifact/configuration đúng version.
6. Xác nhận rollout thành công.
7. Ghi deployment record cho edge-gateway version.
8. Nếu Pricing cũng được deploy, ghi record riêng cho pricing-service version sau khi deployment của Pricing thành công.

Không ghi pricing-service P410 chỉ vì gateway G310 đã deploy. Mỗi participant record phải phản ánh đúng artifact và deployment của participant đó.

## 17. Version hóa route và cấu hình gateway

Route configuration có thể thay đổi độc lập với application code. Nếu cấu hình được deploy như artifact riêng, cần có cách truy vết nó.

Một số lựa chọn:

- Đóng gói route config cùng gateway artifact để gateway version bao gồm code và config.
- Gắn immutable config revision vào deployment metadata.
- Nếu config được cập nhật động, ghi audit về revision và thời điểm rollout.
- Chạy route contract/integration tests trên config candidate trước khi promote.

Không để một gateway version G310 chạy với route config thay đổi âm thầm mà không có dấu vết. Pact Broker participant version thường định danh application build; config revision có thể cần được lưu bổ sung trong deployment system để điều tra đúng hành vi đã chạy.

### 17.1. Route rollout và canary

Nếu gateway route mới được bật cho một phần traffic, hãy xác định environment/deployment model biểu diễn trạng thái này. Test route cho cả traffic đi vào backend cũ và backend mới khi hai đường cùng tồn tại.

Đừng coi route config đã merge là route đã được production sử dụng. Deployment record chỉ được ghi sau khi cấu hình/version thực sự được áp dụng theo tiêu chí rollout đã định.

## 18. Chẩn đoán lỗi contract tại gateway

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Checkout Pact fail nhưng Pricing Pact pass | Public response hoặc gateway mapping thay đổi | Kiểm tra public Pact và response transformation |
| Gateway consumer Pact fail với Pricing | Internal path/header/body/response thay đổi | Kiểm tra internal Pact và gateway client adapter |
| Public Pact pass nhưng request đi nhầm service | Test không quan sát route thực hoặc stub bị cấu hình sai | Integration test route với downstream test server |
| Downstream nhận path sai | StripPrefix/RewritePath hoặc context path sai | Assert path thực tế tại test server |
| Query bị mất sau forwarding | Filter hoặc URI builder làm mất query | Assert query tại downstream |
| Request bị 401 dù token hợp lệ | Security filter hoặc identity mapping sai | Test auth chain và token claims |
| Header giả từ client được downstream tin | Gateway không loại/ghi đè untrusted header | Security integration test |
| Response 404 nội bộ lộ raw error | Exception mapping không chuẩn hóa | Kiểm tra public error contract |
| Gateway timeout nhưng client nhận 500 không ổn định | Timeout/error mapping không nhất quán | Test timeout và status mapping |
| Retry tạo đơn hàng trùng | Retry non-idempotent không có deduplication | Kiểm tra idempotency key và số lần downstream nhận |
| Gateway trả stale cache mà không đánh dấu | Fallback semantics chưa rõ | Test cache/fallback contract và metadata |
| Stub test pass nhưng production fail | Stub artifact cũ hoặc khác provider behavior | Đối chiếu contract/stub versions và provider verification |
| Route config mới không có trong Broker | Version/config revision không được truy vết | Kiểm tra build/deployment metadata |
| can-i-deploy pass nhưng production lỗi route | Contract không bao phủ route/filter behavior | Bổ sung gateway integration tests cho route policy |

## 19. Những lỗi thiết kế nên tránh

### 19.1. Chỉ kiểm tra gateway bằng một end-to-end test

Một test xuyên client → gateway → nhiều services có thể hữu ích, nhưng khi fail rất khó xác định contract nào bị phá. Tách Pact theo boundary và giữ một số e2e tests có chọn lọc cho luồng quan trọng.

### 19.2. Mock gateway khi mục tiêu là xác minh gateway

Nếu provider verification cho Edge Gateway nhưng test thay gateway bằng mock, test không còn xác minh gateway. Mock chỉ nên thay thế downstream dependency nằm sau boundary cần kiểm tra.

### 19.3. Dùng internal response làm public contract mặc định

Điều này khiến client phụ thuộc cấu trúc nội bộ và giảm khả năng thay backend. Chỉ làm passthrough khi đó là quyết định API có chủ đích.

### 19.4. Cho rằng test từng service là đủ

Pricing Pact PASS và Checkout Pact PASS không chứng minh route /api/prices/** được map đúng. Gateway có behavior riêng cần integration tests.

### 19.5. Dùng cùng một participant version cho nhiều build

Nếu code gateway G310 được xác minh, nhưng route config candidate mới chưa được test, không nên coi hai tổ hợp là cùng một artifact. Cần định danh build/config rõ ràng.

### 19.6. Retry mọi lỗi

Retry 401, 404 hoặc validation errors thường không giúp ích. Retry POST không idempotent có thể tạo side effects trùng lặp. Policy phải dựa trên status, method, idempotency và deadline.

## 20. Bài tập thực hành

Bạn có hệ thống:

~~~text
checkout-web -> edge-gateway -> pricing-service
                            -> inventory-service
~~~

Checkout gọi public endpoint:

~~~http
GET /api/catalog/sku-42?region=vn-south
~~~

Gateway gọi hai dịch vụ phía sau và trả aggregate response.

### Phần A — Xác định contract boundaries

1. Viết tên consumer/provider cho public Pact Checkout → Gateway.
2. Viết tên consumer/provider cho internal Pact Gateway → Pricing.
3. Viết tên consumer/provider cho internal Pact Gateway → Inventory.
4. Liệt kê field public mà Checkout thực sự phụ thuộc.
5. Liệt kê internal headers/query mà gateway cần chuyển tiếp.

### Phần B — Kiểm thử forwarding

6. Cấu hình route Spring Cloud Gateway cho public path.
7. Dùng WireMock/MockWebServer làm downstream test servers.
8. Gửi request có query region và correlation ID.
9. Xác minh path, method, query và headers mà từng downstream nhận.
10. Trả Pricing 404, Inventory 200; xác minh public error/partial behavior theo policy.
11. Mô phỏng Pricing timeout và Inventory timeout; xác minh gateway trả behavior ổn định.
12. Thử request có header identity giả và xác minh gateway không tin giá trị đó.

### Phần C — Pact, Broker và CI

13. Viết Pact public cho Checkout → Gateway.
14. Viết Pact internal cho Gateway → Pricing và Gateway → Inventory.
15. Chạy provider verification cho Gateway với downstream stubs.
16. Chạy provider verification cho Pricing/Inventory với Pact từ Gateway.
17. Publish Pact và verification results với participant versions bất biến.
18. Chạy can-i-deploy cho gateway candidate vào staging.
19. Deploy gateway candidate, kiểm tra route rollout và ghi deployment record sau thành công.
20. Mô phỏng route config drift và xác định cách truy vết revision đã chạy.

**Tiêu chí đạt:** phân biệt rõ public/internal contracts; test chứng minh gateway định tuyến và biến đổi request đúng; provider verification chạy trên gateway thật ở public boundary; downstream providers được kiểm tra theo Pact nội bộ; CI ghi nhận đúng version và không dùng một test xuyên chuỗi để thay thế mọi boundary.

## Tổng kết

**API gateway là một contract boundary khi client phụ thuộc vào hành vi công khai của nó, đồng thời gateway thường là consumer của các dịch vụ phía sau.** Vì vậy, hãy tách public Pact giữa client và gateway khỏi internal Pact giữa gateway và từng downstream provider. Dùng provider verification để kiểm tra gateway ở public boundary, consumer verification để kiểm tra request gateway gửi tới backend, và integration tests với downstream test servers để bảo vệ route, path rewrite, headers, authentication, timeout, retry, fallback và aggregation. Kết hợp các bằng chứng này với Pact Broker selectors, version bất biến, can-i-deploy và deployment records giúp nhiều dự án có thể phát triển độc lập mà vẫn giữ compatibility ở từng hop.
