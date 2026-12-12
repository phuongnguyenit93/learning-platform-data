# Thông điệp yêu cầu - phản hồi đồng bộ trong Pact Specification V4

## Mục tiêu bài học

Trong hệ thống phân tán, không phải mọi tương tác **yêu cầu → phản hồi** đều là HTTP/JSON. Một ứng dụng Java/Spring có thể gọi gRPC, một RPC trên hàng đợi, hoặc một cơ chế truyền thông điệp khác: bên gọi gửi **request message** và chờ một hay nhiều **response message** theo cùng một giao dịch logic. **Pact Specification V4** bổ sung loại interaction dành cho mẫu này: **synchronous messages**.

Bài học giúp bạn:

- Phân biệt ba dạng interaction quan trọng trong Pact V4: `Synchronous/HTTP`, `Asynchronous/Messages` và `Synchronous/Messages`.
- Hiểu request message, response message, metadata, matcher và vai trò của transport/plugin trong hợp đồng đồng bộ.
- Phác thảo consumer test và provider verification cho một dịch vụ Java/Spring dùng RPC (ví dụ gRPC).
- Thiết lập provider state, cố định dữ liệu test, mô tả phản hồi thành công và lỗi, tránh kiểm tra nhầm dữ liệu do mock tạo ra.
- Nhận diện những điều Pact xác minh được và những điều cần kiểm thử bổ sung: timeout, retry, correlation ID, broker, streaming, schema và tính đúng nghiệp vụ.
- Kết nối kết quả verification với Pact Broker, version của consumer/provider và cổng CI/CD.

## 1. Vì sao cần loại interaction mới trong V4?

Giả sử Checkout gọi dịch vụ Pricing để hỏi giá:

~~~text
Checkout (consumer)                         Pricing (provider)
        |                                           |
        |  GetQuote(sku="sku-42", quantity=2)       |
        |------------------------------------------>|
        |                                           | tính giá
        |  Quote(sku="sku-42", totalMinor=398000)    |
        |<------------------------------------------|
        |                                           |
~~~

Đây là một tương tác đồng bộ ở góc nhìn của ứng dụng: Checkout gửi yêu cầu và dựa vào kết quả trả về để hoàn tất thao tác. Nhưng dữ liệu có thể được truyền dưới dạng **Protobuf qua gRPC**, chứ không phải một HTTP request có path/status/body theo nghĩa REST.

**Pact trước hết mô tả hợp đồng hành vi giữa hai ứng dụng.** Để kiểm tra đúng kiểu tương tác, hợp đồng phải có chỗ biểu diễn **cả request message và response message**. Pact V4 bổ sung một dạng interaction cho trường hợp này, thay vì buộc người học mô phỏng request/reply thành hai asynchronous messages tách rời.

Vấn đề được giải quyết gồm:

1. Consumer muốn mô tả **mình gửi nội dung gì** đến provider.
2. Consumer muốn mô tả **mình chờ nhận phản hồi gì** khi request đó được xử lý.
3. Provider verification cần chứng minh implementation có thể tiếp nhận request phù hợp và tạo response phù hợp.
4. Hai phía cần giữ **ngữ cảnh ghép cặp request và response** trong cùng interaction.

**Từ “synchronous” nói về kiểu trao đổi request/reply ở tầng hợp đồng**, không phải cam kết rằng mạng luôn phản hồi ngay lập tức hay transport bên dưới nhất thiết là TCP đồng bộ. Một request/reply qua broker có thể đồng bộ đối với business flow dù broker chuyển phát message bất đồng bộ.

## 2. So sánh ba loại interaction trong Pact V4

| Thuộc tính | `Synchronous/HTTP` | `Asynchronous/Messages` | `Synchronous/Messages` |
| --- | --- | --- | --- |
| Mô hình | HTTP request và HTTP response | Một message/event được provider phát ra để consumer nhận sau | Một request message gắn với response message trong cùng tương tác |
| Bên consumer đưa ra kỳ vọng về | URL/method/header/body và HTTP status/response | Payload/metadata của message được nhận | Payload/metadata request gửi đi và reply nhận về |
| Ví dụ | GET /api/v1/prices/sku-42 | `OrderCreated` phát lên Kafka | gRPC `GetQuote(QuoteRequest) → QuoteReply` |
| Biểu diễn phản hồi | HTTP response | Không có reply đồng bộ được ghép vào interaction | Response message hoặc danh sách response message theo mô hình V4 |
| Trường đặc trưng | Method/path/status và body | Contents, metadata của event | Contents, metadata của request **và** reply |
| Vấn đề transport | Đã có ngữ nghĩa HTTP | Broker/consumer riêng | Cần cơ chế RPC/transport hoặc plugin phù hợp |
| Điều không tự bảo đảm | Mạng production, quy tắc nghiệp vụ ngoài Pact | Message chắc chắn được nhận/xử lý đúng thời điểm | Timeout, retry, correlation/streaming/flow control trong production |

**Ba lưu ý:**

- HTTP cũng có cơ chế request/reply đồng bộ, nhưng nếu giao diện là HTTP API thông thường thì chọn `Synchronous/HTTP`. Không đổi sang `Synchronous/Messages` chỉ vì “HTTP cũng đồng bộ”.
- Một sự kiện `OrderCreated` được phát lên topic rồi xử lý sau không phải synchronous reply. Loại thích hợp thường là `Asynchronous/Messages`.
- Một **request/reply qua message transport** có thể phù hợp với `Synchronous/Messages`, nhưng chỉ khi phiên bản framework, transport và plugin hỗ trợ đúng cách tạo mock và xác minh. Specification biểu diễn ý định; **không tự triển khai transport**.

## 3. Cấu trúc khái niệm của synchronous message interaction

Một interaction đồng bộ trong V4 gồm các phần logic:

- **Type**: phân loại interaction là `Synchronous/Messages`.
- **Description**: mô tả tình huống nghiệp vụ, ví dụ “checkout requests a quote for two products”.
- **Provider state**: điều kiện để provider tạo ra kết quả, ví dụ SKU có giá 199000 VND.
- **Request message**: nội dung và metadata mà consumer sẽ gửi.
- **Response message(s)**: nội dung và metadata mà consumer mong nhận.
- **Matching rules và generators**: quy định những trường nào phải khớp chính xác, trường nào khớp theo kiểu/định dạng và giá trị nào được tạo động.
- **Thông tin transport/plugin (khi cần)**: cách biểu diễn byte, encode/decode, gọi RPC và lấy response.

### 3.1. Phác họa mô hình, không phải Pact file hoàn chỉnh

Đoạn dưới đây **minh họa hình dạng khái niệm** của tương tác V4. Không dùng nguyên khối này làm Pact JSON import được: Pact file thực tế còn phụ thuộc schema, cách mã hóa nội dung, matching rules, metadata và plugin được chọn.

~~~json
{
  "type": "Synchronous/Messages",
  "description": "checkout asks for a quote",
  "providerStates": [
    { "name": "sku-42 has a price of 199000 VND" }
  ],
  "request": {
    "contents": {
      "sku": "sku-42",
      "quantity": 2
    },
    "metadata": {
      "contentType": "application/json"
    }
  },
  "response": [
    {
      "contents": {
        "sku": "sku-42",
        "unitPriceMinor": 199000,
        "totalMinor": 398000,
        "currency": "VND"
      },
      "metadata": {
        "contentType": "application/json"
      }
    }
  ]
}
~~~

**Điểm cần học ở đây là quan hệ request → response trong một interaction.** Với gRPC/Protobuf, `contents` có thể biểu diễn nội dung nhị phân được mã hóa và metadata do plugin quản lý, chứ **không nhất thiết là JSON object như ví dụ khái niệm**. Không chỉnh tay Pact JSON được sinh để “biến JSON thành gRPC”; hãy khai báo tương tác bằng DSL/plugin tương thích rồi sinh hiện vật.

### 3.2. Vì sao response là danh sách?

Mô hình synchronous messages của V4 có thể biểu diễn **một hoặc nhiều response message** liên quan đến request. Điều này tạo không gian mô tả các kiểu reply tương ứng với transport, trong đó có trường hợp streaming được plugin hỗ trợ.

Tuy nhiên:

- **Unary RPC** thường có một request và một response: danh sách mong đợi có một phản hồi.
- Với **streaming RPC**, cần kiểm tra chính xác mức hỗ trợ của plugin cho kiểu streaming, số lượng response, thứ tự và metadata.
- Việc specification có khả năng biểu diễn nhiều response **không có nghĩa** mọi Pact JVM DSL, plugin và verifier đều hỗ trợ mọi kiểu gRPC streaming.
- Hợp đồng payload không tự xác minh **backpressure**, flow control, thời gian đến, kết nối bị ngắt giữa luồng hoặc số lần retry.

Không tùy tiện tạo hai asynchronous interactions — “request event” và “reply event” — rồi xem chúng là một synchronous interaction. Khi tách rời như vậy, hợp đồng mất quan hệ ghép cặp cụ thể giữa input và output.

## 4. Ví dụ nghiệp vụ: Pricing Quote qua RPC

Chọn ví dụ đồng nhất cho cả bài:

- **Consumer:** Checkout.
- **Provider:** Pricing.
- **Operation:** `GetQuote`.
- **Request:** SKU và số lượng muốn mua.
- **Response:** đơn giá, tổng tiền và tiền tệ.
- **Provider state:** SKU `sku-42` tồn tại, đơn giá là 199000 VND.
- **Quy tắc giá trong ví dụ:** `totalMinor = unitPriceMinor × quantity`.

~~~text
Request:
  sku = "sku-42"
  quantity = 2

Provider state:
  sku-42 exists
  unitPriceMinor = 199000
  currency = "VND"

Response:
  sku = "sku-42"
  unitPriceMinor = 199000
  totalMinor = 398000
  currency = "VND"
~~~

Việc chọn số nguyên `minor units` thay vì số thực giúp giảm lỗi làm tròn khi trao đổi số tiền. Nhưng Pact vẫn chỉ biết những gì bạn khai báo: nếu dùng matcher “bất kỳ số nguyên nào” cho `totalMinor`, 198000 hay 398000 đều có thể khớp **kiểu**, dù nghiệp vụ tính tiền sai.

### 4.1. Mô tả giao diện bằng Protobuf

Ví dụ `quote.proto` (mẫu học thuật; cách đặt package và service thực tế tùy dự án):

~~~proto
syntax = "proto3";
package pricing.v1;

option java_multiple_files = true;
option java_package = "com.example.pricing.rpc";

service QuoteService {
  rpc GetQuote(QuoteRequest) returns (QuoteReply);
}

message QuoteRequest {
  string sku = 1;
  uint32 quantity = 2;
}

message QuoteReply {
  string sku = 1;
  int64 unit_price_minor = 2;
  int64 total_minor = 3;
  string currency = 4;
}
~~~

Đây là **gRPC unary method**: một request, một reply. Nếu service định nghĩa `returns (stream QuoteReply)`, đó là server-streaming và cần chiến lược contract/test tương ứng; không tự suy ra rằng ví dụ unary này kiểm tra được streaming.

Protobuf cung cấp cấu trúc wire-level như field number và type. Pact có thể thêm **kỳ vọng theo từng interaction**: giá trị nào consumer cần, điều kiện provider state nào cho response đó và matcher nào chấp nhận thay đổi. Sử dụng schema không thay thế provider verification, và provider verification cũng không thay thế quy trình quản lý tương thích của Protobuf schema.

### 4.2. Handler thực trong Java/Spring

Trong Spring Boot, một adapter gRPC có thể gọi service nghiệp vụ thực. Ví dụ rút gọn sau mô tả luồng chính; annotation đăng ký gRPC endpoint phụ thuộc starter/framework gRPC mà dự án sử dụng:

~~~java
final class QuoteGrpcEndpoint
        extends QuoteServiceGrpc.QuoteServiceImplBase {

    private final PricingService pricingService;

    QuoteGrpcEndpoint(PricingService pricingService) {
        this.pricingService = pricingService;
    }

    @Override
    public void getQuote(
            QuoteRequest request,
            StreamObserver<QuoteReply> observer) {
        try {
            Price price = pricingService.findPrice(request.getSku());

            long total = Math.multiplyExact(
                price.unitPriceMinor(),
                Integer.toUnsignedLong(request.getQuantity())
            );

            QuoteReply reply = QuoteReply.newBuilder()
                .setSku(request.getSku())
                .setUnitPriceMinor(price.unitPriceMinor())
                .setTotalMinor(total)
                .setCurrency(price.currency())
                .build();

            observer.onNext(reply);
            observer.onCompleted();
        } catch (PriceNotFoundException error) {
            observer.onError(
                Status.NOT_FOUND
                    .withDescription("SKU not found")
                    .asRuntimeException()
            );
        }
    }
}
~~~

Code giữ nguyên **lớp chuyển đổi request RPC thành logic nghiệp vụ và response RPC**. Để chạy được trong dự án thực cần các import, dependency gRPC/Protobuf, adapter registration, validation số lượng và xử lý overflow. Đây là minh họa, **không phải file Java tự biên dịch độc lập**.

Provider verification có ý nghĩa khi nó đi qua handler/serializer thật hoặc một ranh giới test thực sự tương đương. Nếu thay cả `QuoteGrpcEndpoint` bằng mock trả đúng `QuoteReply` từ test, contract sẽ xanh mà không kiểm tra Pricing.

## 5. Thiết kế consumer Pact test cho synchronous messages

### 5.1. Kỳ vọng consumer nên được viết từ client thật

Một consumer test lý tưởng kiểm tra **Checkout RPC client thực** có thể:

1. Tạo `QuoteRequest(sku="sku-42", quantity=2)` đúng như giao diện quy định.
2. Gửi request qua endpoint/mock transport do plugin Pact dựng lên.
3. Nhận reply do Pact mock cung cấp.
4. Decode `QuoteReply`, chuyển về model của Checkout và sử dụng các trường cần thiết.
5. Xuất Pact V4 lưu chính xác request/reply interaction và matching rules.

Ví dụ phần gọi client Java, đặt trong khung test đã cấu hình mock transport Pact:

~~~java
// Đoạn sử dụng client thật, KHÔNG phải DSL Pact hoàn chỉnh.
// QuoteClient bọc generated gRPC stub của Checkout.
QuoteRequest request = QuoteRequest.newBuilder()
    .setSku("sku-42")
    .setQuantity(2)
    .build();

CheckoutQuote quote = checkoutQuoteClient.getQuote(request);

assertEquals("sku-42", quote.sku());
assertEquals(398000L, quote.totalMinor());
assertEquals("VND", quote.currency());
~~~

**Phần quan trọng không hiện trong snippet** là thiết lập synchronous message Pact interaction và kết nối `checkoutQuoteClient` đến mock server/transport tương ứng. Với gRPC, thường cần một Pact plugin/driver và cấu hình proto, service/method, content type hoặc transport theo khả năng của bộ công cụ. Không được viết một consumer test chỉ tự khởi tạo `QuoteReply.newBuilder()...` rồi tuyên bố đã kiểm tra RPC client.

### 5.2. Quy trình khai báo, ở mức độc lập phiên bản DSL

Các bước dưới đây là **pseudo-workflow**, không phải tên hàm API chính thức của Pact JVM:

~~~text
Given provider state:
  "sku-42 has a price of 199000 VND"

Define synchronous message interaction:
  description: "checkout gets a quote for two units"
  request type: pricing.v1.QuoteRequest
  request payload: sku="sku-42", quantity=2
  expected response type: pricing.v1.QuoteReply
  response payload:
      sku="sku-42"
      unit_price_minor=199000
      total_minor=398000
      currency="VND"
  matching rules:
      quantity: exact value 2 when needed
      sku: exact "sku-42" or documented SKU format
      currency: "VND" when this case requires VND
      total_minor: exact 398000 for this fixture, if price
                   calculation is part of consumer expectation

Run Checkout's RPC client against Pact mock transport.
Assert Checkout handles the reply.
Generate and publish the resulting Pact V4 artifact.
~~~

Đừng đoán tên API theo ví dụ HTTP hay asynchronous-message DSL. **Pact JVM version, plugin support và Pact Specification version** phải tương thích. Nếu thư viện hiện tại không hỗ trợ synchronous messages cho transport mong muốn, cần nâng cấp hoặc chọn bộ công cụ phù hợp; đổi JSON thủ công hoặc chỉ dùng Pact V3 message tests sẽ không tạo ra cùng mức bảo vệ.

### 5.3. Matcher cần đủ chặt nhưng không khóa dữ liệu ngẫu nhiên

| Trường | Ví dụ | Gợi ý matching | Lý do |
| --- | --- | --- | --- |
| Request `sku` | `sku-42` | Exact hoặc regex hợp lệ theo hành vi client | Bảo vệ request mà Checkout thực sự gửi |
| Request `quantity` | `2` | Exact nếu đây là tình huống “hai sản phẩm” | Giữ quan hệ với tổng tiền kiểm tra |
| Reply `sku` | `sku-42` | Exact nếu consumer phụ thuộc việc echo đúng SKU | Tránh provider trả giá của SKU khác |
| Reply `unit_price_minor` | `199000` | Exact trong fixture tính tiền hoặc matcher số nếu consumer không quan tâm giá cố định | Thể hiện rõ ý nghĩa test |
| Reply `total_minor` | `398000` | Exact trong case này + business unit tests ở provider | Matcher type-only không kiểm tra phép nhân |
| Reply `currency` | `VND` | Exact hoặc tập giá trị được hỗ trợ | Client có thể phụ thuộc đơn vị tiền |

Những quy tắc như `total_minor = unit_price_minor × quantity` hoặc “currency phải được phép bán tại thị trường” thường cần **unit/business test bổ sung**. Pact matching rule không mặc nhiên so sánh các trường khác nhau bằng công thức nghiệp vụ.

## 6. Kiểm tra provider: không phải chỉ đọc một event từ hàng đợi

Đối với asynchronous-message Pact, provider verification thường kiểm tra khả năng tạo ra một message khi đặt vào state tương ứng. Với **synchronous messages**, verifier cần kiểm tra quan hệ **yêu cầu → phản hồi** theo cơ chế transport/driver được hỗ trợ.

Luồng chung:

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant V as Pact V4 verifier
    participant P as Pricing RPC server
    participant D as Test database / dependency stub
    C->>C: Chạy consumer test qua Pact mock transport
    C->>B: Publish Pact V4 + consumer version
    V->>B: Lấy synchronous message Pact
    V->>D: Thiết lập provider state
    V->>P: Gửi request message qua transport phù hợp
    P->>D: Đọc fixture và chạy PricingService
    P-->>V: Trả reply message
    V->>V: Match nội dung + metadata + response count
    V->>B: Publish verification + provider version
~~~

Trình tự thực tế phụ thuộc Pact verifier/plugin. Với một số transport, plugin có thể giao tiếp qua một verifier adapter hoặc callback thay vì gọi trực tiếp RPC server trên network. Dù cách triển khai nào, phải biết **thành phần nào thật sự nhận request và tạo reply**, không chỉ xem log PASS.

### 6.1. Provider state: tạo điều kiện, không giả lập kết quả

Ví dụ state setup phía Pricing:

~~~java
@State("sku-42 has a price of 199000 VND")
void priceAvailable() {
    priceRepository.deleteBySku("sku-42");
    priceRepository.save(
        new PriceEntity("sku-42", 199000L, "VND")
    );
}
~~~

Đây là một callback Java/JUnit minh họa cơ chế thiết lập dữ liệu; cấu hình Pact V4 synchronous-message verifier cụ thể phụ thuộc framework/plugin. Giữ `PricingService` và `QuoteGrpcEndpoint` thật để provider tạo response. Nếu Pricing gọi một cổng tỷ giá hoặc kho dữ liệu bên ngoài, có thể stub ở đúng **ranh giới outbound**, đồng thời có test riêng cho adapter đó.

**Không mock chính handler trả `QuoteReply`** rồi dùng response đó để verify. Làm như vậy chỉ chứng minh test tạo ra đúng dữ liệu mình đã khai báo.

### 6.2. Tách biệt dữ liệu sau từng tương tác

Hai interaction có thể đặt state trái ngược:

- `sku-42 exists`: provider tìm thấy giá.
- `sku-42 does not exist`: provider phải báo lỗi tương ứng.

Nếu fixture của interaction trước còn trong database/cache, interaction sau có thể thất bại hoặc, tệ hơn, PASS nhờ dữ liệu ngẫu nhiên. Cần:

1. Test database/schema độc lập cho suite hoặc CI runner.
2. Fixture có định danh, được tạo và dọn theo tương tác.
3. Reset mock/stub scenario và cache khi state đổi.
4. Cleanup idempotent, hoạt động cả sau lỗi kiểm thử.
5. Không dựa vào transaction rollback của JUnit để xóa mọi thay đổi do RPC server commit trong thread/transaction khác.
6. Tránh chạy song song hai invocation dùng chung SKU cố định trên cùng database.

Đối với RPC server bất đồng bộ nội bộ, cần đảm bảo request trước đã hoàn tất và side effect đã được dọn theo cơ chế phù hợp trước interaction tiếp theo; không chỉ thêm một `Thread.sleep` cố định.

### 6.3. Một verification PASS bảo vệ những gì?

**Có thể chứng minh**, trong phạm vi test đã cấu hình:

- Provider tiếp nhận request có payload/metadata đúng mô tả.
- Provider tạo reply mà verifier so khớp được về nội dung và metadata.
- Matching rules và provider state cần thiết đã được áp dụng.
- Phiên bản implementation được verify có thể thực hiện interaction trong môi trường test.

**Chưa tự chứng minh**:

- Hạ tầng gRPC/Kafka/RabbitMQ production có cấu hình và kết nối đúng.
- Network timeout, retry, TLS, service discovery, authentication production hoạt động.
- Tất cả consumer version/branch đang chạy đều tương thích.
- RPC streaming hoạt động với backpressure, cancellation, ordering theo mọi trường hợp.
- Quy tắc nghiệp vụ ngoài matching rules luôn đúng.
- Các adapter được mock thật sự tương thích với downstream provider.

Các mục chưa được kiểm tra phải có test tương ứng: protocol/adapter integration, unit/business, resilience, security, message-broker integration hoặc end-to-end smoke test.

## 7. Metadata, transport, mã hóa và schema

Ở synchronous messages, **contents** và **metadata** đều quan trọng. Consumer có thể phụ thuộc vào content type, schema/message type, correlation metadata hoặc transport details mà plugin diễn giải.

### 7.1. JSON và Protobuf không thể dùng thay thế tùy tiện

Hai message có cùng ý nghĩa nghiệp vụ nhưng khác wire format:

~~~json
{
  "sku": "sku-42",
  "quantity": 2
}
~~~

So với Protobuf `QuoteRequest` được encode thành bytes theo schema. Việc cùng có SKU và quantity không đảm bảo tương thích nếu một bên thực sự gửi JSON, bên kia đang mong Protobuf.

**Khi dùng plugin Protobuf/gRPC**, chỉ định đúng proto schema, message type/service method và transport theo cấu hình được plugin hỗ trợ. Những metadata như `contentType` hoặc thông tin plugin có thể cần để giải mã contents.

Không lấy JSON ví dụ trong tài liệu rồi khẳng định nó là một Pact gRPC hợp lệ nếu chưa đi qua DSL/plugin và schema validation.

### 7.2. Protobuf tương thích wire-level chưa chắc tương thích ứng dụng

Một số thay đổi thường phải xem xét:

| Thay đổi | Rủi ro | Cách kiểm tra |
| --- | --- | --- |
| Đổi field number | Bên nhận giải mã sai hoặc bỏ qua field | Không tái sử dụng number; kiểm soát schema compatibility |
| Đổi kiểu field không tương thích | Parse lỗi hoặc dữ liệu sai ngữ nghĩa | Schema checks và Pact interactions quan trọng |
| Thêm field tùy chọn | Consumer cũ có thể bỏ qua, nhưng logic cần xem xét | Kiểm tra behavior với consumer version liên quan |
| Đổi ý nghĩa một enum value | Vẫn decode được nhưng xử lý sai | Consumer tests và contract case cho enum |
| Loại bỏ field consumer còn dùng | Client mất dữ liệu, có thể nhận default | Pact/provider verification trên consumer còn deployed |
| Thay đổi service/method | Client gọi không được RPC | Transport-level integration và contract/plugin |
| Thay đổi yêu cầu authentication | Từ chạy được thành PERMISSION_DENIED | Security integration và contract nếu consumer phụ thuộc |

Protobuf proto3 có **default values** cho nhiều scalar field; vắng mặt và giá trị mặc định có thể khó phân biệt khi không dùng cơ chế presence phù hợp. Vì vậy thiết kế test cần biết field nào thực sự bắt buộc ở tầng nghiệp vụ, không chỉ dựa vào việc decode thành công.

## 8. Hành vi lỗi: reply message hay lỗi transport?

Với HTTP Pact, mã như 404 hoặc 503 nằm trong HTTP response. Với gRPC, lỗi như `NOT_FOUND`, `INVALID_ARGUMENT` hoặc `UNAVAILABLE` thường được báo qua **gRPC status**, không phải lúc nào cũng là một `QuoteReply` payload.

Ví dụ Pricing không tìm thấy SKU:

~~~text
GetQuote(sku="unknown", quantity=2)
  -> gRPC status: NOT_FOUND
  -> description: "SKU not found"
  -> không có QuoteReply thành công
~~~

Đừng mặc định rằng chỉ cần thêm `{"error":"NOT_FOUND"}` vào danh sách response messages thì Pact sẽ xác minh được gRPC status. **Khả năng biểu diễn và verify transport-level error phụ thuộc plugin/runner**; có thể cần tính năng cấu hình riêng hoặc bài adapter integration test.

Nếu ứng dụng chọn biểu diễn lỗi nghiệp vụ bên trong một **reply payload** (ví dụ message có trường `outcome` và `error_code`), thì response matcher có thể kiểm tra payload đó như một synchronous message. Cần phân biệt:

- **Business error payload:** một response message bình thường chứa trạng thái lỗi.
- **Transport/protocol error:** status/trailer hoặc exception do RPC framework gửi, có thể nằm ngoài message body.

### 8.1. Ma trận các tình huống nên cân nhắc

| Tình huống | Kỳ vọng consumer | Kiểm thử phù hợp |
| --- | --- | --- |
| SKU hợp lệ, quantity=2 | Reply giá hợp lệ | Synchronous-message Pact |
| SKU hợp lệ, quantity=1 | Reply tương ứng với một sản phẩm | Interaction khác nếu consumer phụ thuộc nhánh đó |
| SKU không tồn tại | Lỗi theo giao diện RPC | Pact khi plugin hỗ trợ; nếu không, RPC integration test |
| quantity=0 | Validation error | Domain/unit + RPC adapter test |
| Pricing chậm hơn deadline | Client xử lý timeout | Resilience test có deadline thực |
| Service unavailable | Retry/circuit breaker/fallback | Transport/network integration test |
| Reply JSON/Protobuf sai kiểu | Client không parse được hoặc verifier mismatch | Pact matcher + schema/codec tests |
| Request/reply không được ghép đúng | Client dùng reply của yêu cầu khác | Correlation/broker integration test, không chỉ payload matcher |

Không biến mỗi lỗi vận hành nội bộ thành Pact interaction. Chỉ đưa vào hợp đồng những gì consumer thực sự cần và những gì bộ công cụ có thể kiểm tra đáng tin, đồng thời bảo vệ phần còn lại bằng đúng lớp kiểm thử.

## 9. Trường hợp request–reply qua broker: correlation và timeout

Một ứng dụng có thể gửi command đến queue và chờ reply qua reply queue. Mô hình vẫn là request/reply ở tầng ứng dụng:

~~~mermaid
sequenceDiagram
    participant C as Checkout
    participant Q as Request topic / queue
    participant P as Pricing worker
    participant R as Reply topic / queue
    C->>Q: Command + correlationId=req-42
    Q->>P: Phát command
    P->>R: QuoteReply + correlationId=req-42
    R->>C: Phát reply tương ứng
    C->>C: Kết thúc request logic hoặc timeout
~~~

Khi thiết kế Pact synchronous message cho tình huống này, phân định hai nhóm điều kiện:

**Payload contract:** request có SKU và số lượng; reply có giá và tiền tệ; metadata tương ứng với định dạng.

**Transport/integration contract:** reply được gửi tới reply destination phù hợp, có correlation ID đúng, consumer tìm được reply, deadline hợp lý, message được ack/retry theo chính sách.

Một Pact matcher ở trường `correlationId` có thể bảo vệ **hình dạng/giá trị ví dụ** trong thông điệp, nhưng nó không tự chứng minh hệ thống queue ghép từng reply với request đúng khi nhiều yêu cầu cùng lúc. Muốn bảo đảm tương quan, hãy có test tích hợp với hai request đồng thời, reply đảo thứ tự, timeout và duplicate delivery.

Với Kafka/RabbitMQ, cần xác nhận **transport driver/plugin hỗ trợ synchronous-message interactions** cho workflow được dùng. Không suy ra rằng cứ dùng cùng topic và thêm `correlationId` là Pact JVM sẽ tự dựng cơ chế request–reply broker.

## 10. CI/CD và Pact Broker trong bài toán synchronous messages

Một workflow tiêu biểu:

~~~mermaid
flowchart TD
    A["Checkout: consumer Pact V4 test"] --> B["Generate Pact synchronous-message interaction"]
    B --> C["Publish Pact + Checkout commit/branch"]
    C --> D["Pact Broker"]
    D --> E["Pricing CI chọn Pact cần verify"]
    E --> F["Set provider state, run Pricing RPC implementation"]
    F --> G["Verify request/reply contents + metadata"]
    G --> H["Publish verification + Pricing version"]
    H --> I["Kiểm tra compatibility đối với môi trường đích"]
    I --> J{"Đủ bằng chứng cho những version liên quan?"}
    J -- "Không" --> K["Chặn deploy / bổ sung verification"]
    J -- "Có" --> L["Cho phép phát hành ứng viên"]
~~~

### 10.1. Version nào phải xuất hiện trong kết quả?

Ví dụ:

~~~text
Checkout commit C501
  -> Pact V4: Checkout(C501) / Pricing
  -> interaction: GetQuote sku-42, quantity=2

Pricing commit P703
  -> verify Pact của Checkout C501
  -> publish verification: Pricing(P703) verified Checkout(C501)

Deployment gate:
  -> đánh giá bản Pricing P703 với những Checkout version
     đang tồn tại/được dự kiến triển khai tại môi trường đích
~~~

Một kết quả PASS của Pricing P702 với Checkout C499 **không chứng minh** cặp P703/C501 tương thích. Ghi nhận chính xác provider build, consumer Pact version, branch và thông tin deploy/release của môi trường đích theo mô hình Pact Broker đang dùng.

### 10.2. Không publish kết quả sai phạm vi

Nếu verifier chỉ gọi **mock handler** do test tự dựng hoặc một callback trả reply cố định, kết quả không chứng minh Pricing implementation hoạt động. Pact Broker không tự biết bean nào đã bị mock.

Quy tắc thực hành:

- Verify trên **implementation provider cần phát hành** hoặc adapter tương ứng có phần logic tạo response thật.
- Chỉ mock các dependency **nằm phía sau provider** khi lý do cô lập rõ ràng.
- Dùng fixture riêng, reset state và không trộn dữ liệu giữa interactions.
- Chạy test adapter/transport, schema và security riêng cho phần không nằm trong Pact verification.
- Chỉ công bố verification result dùng làm deploy gate khi pipeline tuân thủ tiêu chuẩn phạm vi đã thỏa thuận.

### 10.3. Liên hệ Spring Cloud Contract

**Spring Cloud Contract** có thể giúp mô tả contract, sinh provider tests và stubs ở các workflow nó hỗ trợ, đặc biệt phổ biến cho HTTP và message contracts trong hệ Java/Spring. **Pact** cung cấp mô hình consumer-driven cùng Pact Broker và các loại interaction V4.

Dù dùng công cụ nào, phải phân biệt:

- Contract message biểu diễn **payload/metadata nào**?
- Nó có mô hình **paired request/reply** hay chỉ một asynchronous event?
- Stub được sinh ra có hỗ trợ transport thực tế không?
- Provider build nào đã xác minh contract và stub đó?
- Consumer đang test với đúng version artifact/Pact hay không?

Không có lý do để coi mọi stub sinh từ Spring Cloud Contract là một `Synchronous/Messages` Pact V4, hoặc coi message Pact bất đồng bộ là kiểm tra RPC đồng bộ chỉ vì có hai message.

## 11. Những giới hạn quan trọng cần hiểu trước khi áp dụng

| Ngộ nhận | Vì sao không chính xác | Cách làm tốt hơn |
| --- | --- | --- |
| “V4 synchronous message chính là HTTP request/response” | HTTP có interaction type riêng | Chọn loại interaction theo ranh giới thật |
| “Tạo hai async pacts là đã test request–reply” | Không giữ quan hệ request/reply trong cùng interaction | Dùng `Synchronous/Messages` nếu transport hỗ trợ |
| “Spec V4 hỗ trợ tức mọi SDK đều hỗ trợ” | Specification, DSL, plugin và verifier có vòng đời hỗ trợ khác nhau | Chốt compatibility matrix trước triển khai |
| “JSON minh họa có thể dùng như Pact gRPC” | Binary codec và plugin configuration có thể cần thiết | Sinh Pact qua DSL/plugin đúng transport |
| “Một response sample chứng minh streaming” | Không kiểm tra số message, timing, flow control tự động | Kiểm tra plugin và có streaming integration test |
| “Matcher số chứng minh tổng tiền đúng” | Type matcher không kiểm tra phép nhân | Exact expectation khi phù hợp + business tests |
| “Provider test PASS chứng minh network ổn” | Có thể verify qua callback hoặc local mock transport | Thêm network/adapter smoke và resilience tests |
| “Pact Broker biết test mock quá sâu” | Broker lưu kết quả, không kiểm tra implementation path bên trong | Quản lý phạm vi test tại CI |
| “Reply có correlation ID nghĩa là ghép request đúng” | Một field hợp lệ chưa kiểm tra routing nhiều request | Test broker với nhiều request đồng thời |
| “Lỗi gRPC NOT_FOUND là một JSON error reply” | gRPC status thường ở protocol layer | Dùng tính năng plugin hỗ trợ hoặc RPC integration test |

## 12. Quy trình chẩn đoán khi verification thất bại

Khi một interaction synchronous message không PASS, xác định **lớp lỗi** trước khi nới matcher:

1. **Specification type:** pact có thực sự là `Synchronous/Messages` của V4, hay một loại khác?
2. **Toolchain:** Pact JVM, Pact verifier và plugin/transport có tương thích không? File có metadata/plugin config cần thiết không?
3. **Request content:** serialization, content type, message type, field number và metadata đã khớp chưa?
4. **Provider state:** fixture SKU đã tạo và commit đúng chưa? Cache có trả dữ liệu cũ không?
5. **Response content:** field nào sai kiểu/giá trị? Matcher đang exact, regex, type hay format?
6. **Response cardinality:** unary có trả đúng một message không? Nếu nhiều reply, verifier/plugin đang xử lý loại stream nào?
7. **Lỗi protocol:** request có đến được provider không, hay thất bại ở TLS, method registration, deadline, authorization?
8. **Phiên bản:** Pact từ Checkout commit nào, Pricing build nào? Có dùng kết quả verify cũ?
9. **Phạm vi mock:** test đang gọi Pricing implementation thật hay reply từ một test double?
10. **Transport-specific proof:** phần chưa được contract verifier chứng minh phải chuyển sang adapter/integration test nào?

Không tự động đổi exact matcher sang type matcher chỉ để làm test xanh. Nếu điều kiện nghiệp vụ hoặc giao diện đã thay đổi hợp lệ, cập nhật contract có review và xác minh tác động lên những consumer version đang dùng.

## 13. Bài tập áp dụng

Thiết kế hợp đồng giữa Checkout (consumer) và Pricing (provider) cho RPC `GetQuote` với:

~~~text
QuoteRequest:
  sku = "sku-42"
  quantity = 2

QuoteReply:
  sku = "sku-42"
  unit_price_minor = 199000
  total_minor = 398000
  currency = "VND"
~~~

### Phần A — Thiết kế interaction

1. Phân biệt vì sao đây là synchronous message chứ không phải asynchronous event hoặc HTTP interaction.
2. Phác thảo request contents, response contents, metadata, provider state và matching rules trong **một** interaction V4.
3. Chỉ ra vì sao trong unary case có một reply, và vì sao không thể suy ra plugin đã hỗ trợ streaming.
4. Giải thích field nào nên exact, field nào có thể type/regex, và vì sao `total_minor` phải có thêm business test nếu matcher chỉ kiểm tra kiểu.

### Phần B — Thực thi trong Java/Spring

5. Dùng proto định nghĩa `GetQuote`. Viết Pricing handler gọi service thật với test database hoặc fixture có thể lặp lại.
6. Trong consumer test, cấu hình mock transport tương thích với Pact JVM/plugin và gọi **Checkout RPC client thật**.
7. Tạo provider state “sku-42 has a price of 199000 VND”, không mock toàn bộ Pricing handler.
8. Cố ý đổi currency sang USD, bỏ trường cần thiết hoặc trả sai total. Xác định matcher nào phát hiện lỗi, test nghiệp vụ nào cần bổ sung.
9. Thiết kế thêm lỗi SKU không tồn tại; xác định đó là reply payload hay gRPC status và khả năng support của plugin.

### Phần C — Vận hành

10. Chạy consumer CI để publish Pact V4 với Checkout version; chạy provider CI để verify đúng Pricing candidate.
11. Bổ sung test adapter/transport cho TLS, deadline, connection error hoặc correlation ID (nếu qua broker).
12. Viết bảng “Pact PASS chứng minh gì / chưa chứng minh gì”; dùng đúng phạm vi đó khi tạo deploy gate trên Pact Broker.

**Tiêu chí hoàn thành:** một interaction request/reply có nguồn gốc rõ ràng, matcher gắn với nhu cầu consumer, provider state cô lập, provider verification chạy đường tạo reply thực, và nhận diện được phần protocol/transport cần kiểm tra ngoài Pact.

## Tổng kết

**Pact Specification V4 synchronous messages** cho phép mô tả **request message và response message(s) trong cùng một interaction** — khác với HTTP interaction và asynchronous event. Đây là nền tảng để kiểm thử hợp đồng cho RPC và workflow request–reply khi hệ sinh thái Pact JVM, verifier và plugin hỗ trợ transport tương ứng. Trong Java/Spring, hãy kiểm thử client thực ở phía consumer, giữ implementation tạo reply thực ở provider, quản lý metadata/codec và matcher theo nhu cầu, cô lập provider state, rồi gắn verification result với đúng cặp phiên bản trên Pact Broker. Đừng nhầm hợp đồng payload được xác minh với bảo đảm về timeout, mạng, streaming hoặc nghiệp vụ nằm ngoài matching rules.
