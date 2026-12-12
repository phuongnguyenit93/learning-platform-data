# Xác minh hàm tạo thông điệp ở phía producer

Trong hệ thống hướng sự kiện, **producer** không chờ một consumer gửi HTTP request mà chủ động tạo và phát thông điệp, chẳng hạn `PaymentCaptured` sau khi thanh toán thành công. Consumer của sự kiện thường chỉ phụ thuộc vào một tập trường cụ thể: `paymentId`, `orderId`, `amount`, `currency`, loại sự kiện và định dạng payload. Một thay đổi tưởng như nội bộ ở DTO, serializer hoặc cách xây event có thể làm consumer không đọc được message dù code publish lên Kafka/RabbitMQ vẫn chạy.

**Pact message provider verification** giải quyết phần cốt lõi của vấn đề: lấy các **message Pact** do consumer tạo, yêu cầu producer sinh **thông điệp thực từ code của mình**, rồi kiểm tra nội dung (và metadata khi đã đặc tả/hỗ trợ) với matching rules trong hợp đồng. Trong Pact JVM JUnit 5, một cách triển khai phổ biến là dùng `MessageTestTarget` và phương thức được đánh dấu `@PactVerifyProvider`.

Bài thuộc chương **Pact thông điệp** của mô-đun thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là **xác minh hàm tạo thông điệp ở phía producer**, không đánh đồng việc tạo message đúng với việc broker đã phân phối message thành công.

> **Mục tiêu học tập:** Sau bài này, bạn có thể nối `expectsToReceive(...)` ở consumer với `@PactVerifyProvider(...)` ở producer; cấu hình Pact JUnit 5 để gọi hàm tạo message thật; chuẩn bị `@State`; kiểm tra payload và metadata ở phạm vi phù hợp; phân biệt contract test với broker integration test; và tổ chức verification trong CI/CD.

## 1. Ví dụ xuyên suốt: thông điệp thanh toán thành công

Giả sử `payment-service` phát sự kiện để `notification-service` gửi email biên nhận.

Payload JSON mà consumer mong đợi:

```json
{
  "paymentId": "PAY-42",
  "orderId": "ORD-42",
  "amount": 125000,
  "currency": "VND",
  "status": "CAPTURED"
}
```

Metadata logic:

```json
{
  "contentType": "application/json",
  "eventType": "PaymentCaptured",
  "schemaVersion": "1"
}
```

Đây là **biểu diễn minh họa** của hai thành phần message, không phải cách Kafka/RabbitMQ bắt buộc lưu một envelope giống hệt như vậy. Với Kafka, payload có thể là record value, còn metadata được chuyển thành headers. Với RabbitMQ, một số giá trị là message properties. Pact message contract kiểm tra các trường được định nghĩa ở **lớp message**, nhưng cách chuyển sang giao thức broker phải được kiểm chứng riêng nếu consumer phụ thuộc nó.

`notification-service` cần biết:

- `paymentId` và `orderId` có cấu trúc mà consumer xử lý được.
- `amount` là số nguyên; không phải chuỗi JSON.
- `currency` đúng `VND` nếu consumer chỉ hiển thị VND.
- `status` là `CAPTURED` khi message này đại diện cho thanh toán hoàn tất.
- `contentType` biểu thị JSON, `eventType` giúp định tuyến và `schemaVersion` giúp deserialize theo đúng schema.

### Hai hướng kiểm thử khác nhau

**Consumer test:** consumer nhận một **message ví dụ** từ Pact test framework, chạy code giải mã/xử lý của chính mình và tạo Pact.

**Producer verification:** producer sinh **message thực từ code tạo message của mình**; Pact kiểm tra kết quả đó dựa trên hợp đồng consumer đã công bố.

Không cần Kafka broker phải chạy để kiểm tra riêng *hàm tạo message*, nếu các thành phần đó không thuộc phạm vi kiểm chứng. Tuy nhiên, kết quả ấy chưa chứng minh publish thực sự thành công.

## 2. Message provider verification hoạt động như thế nào?

```mermaid
sequenceDiagram
    participant C as Consumer message test
    participant B as Pact file / Broker
    participant V as Producer Pact verifier
    participant S as @State handler
    participant F as Message factory thật
    C->>C: Định nghĩa body, metadata và matchers
    C->>B: Tạo hoặc publish message Pact
    V->>B: Lấy Pact liên quan
    B-->>V: Interaction và provider state
    V->>S: Chuẩn bị trạng thái nếu có
    V->>F: Gọi @PactVerifyProvider
    F-->>V: Payload bytes / message theo API
    V->>V: So khớp với Pact
    V->>B: Publish kết quả theo provider version
```

Các thành phần chính:

| Thành phần | Bên sở hữu | Vai trò |
|---|---|---|
| `expectsToReceive(...)` | Consumer | Định danh interaction thông điệp consumer cần |
| `given(...)` | Consumer | Mô tả điều kiện producer cần chuẩn bị |
| Body + matching rules | Consumer | Những dữ liệu consumer phụ thuộc |
| `@Provider(...)` | Producer | Định danh pacticipant cần verify |
| `MessageTestTarget` | Producer test | Định hướng verifier đến cơ chế tạo message |
| `@State(...)` | Producer test | Thiết lập ngữ cảnh trước khi tạo message |
| `@PactVerifyProvider(...)` | Producer test | Cung cấp message thực cho interaction tương ứng |
| `context.verifyInteraction()` | Producer test | Thực hiện verification cho một invocation |
| Pact Broker | Các pipeline | Quản lý hợp đồng, phiên bản và kết quả verification |

**Đặc biệt:** `@PactVerifyProvider` đánh dấu phương thức cung cấp message; nó không đồng nghĩa với một annotation `@KafkaListener` hay listener của Spring. Trên đường verify thông thường, verifier gọi method producer **để lấy message**, thay vì yêu cầu producer publish và consumer nhận từ broker thật.

## 3. Consumer khai báo message Pact trước khi producer verify

Để hiểu phía producer, cần thấy nó đang chứng minh điều gì. Consumer có thể định nghĩa một interaction dùng `MessagePactBuilder`.

Ví dụ Pact JVM DSL minh họa:

```java
@Pact(
    consumer = "notification-service",
    provider = "payment-service"
)
MessagePact paymentCaptured(MessagePactBuilder builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("paymentId", "^PAY-[0-9]+$", "PAY-42")
        .stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
        .integerType("amount", 125000L)
        .stringValue("currency", "VND")
        .stringValue("status", "CAPTURED");

    return builder
        .given("payment PAY-42 has been captured")
        .expectsToReceive("a payment captured event")
        .withMetadata(Map.of(
            "contentType", "application/json",
            "eventType", "PaymentCaptured",
            "schemaVersion", "1"
        ))
        .withContent(body)
        .toPact();
}
```

Đọc các phần:

- `@Pact` định danh `consumer` và `provider`.
- `given(...)` đặt tên **provider state** cần chuẩn bị ở phía producer.
- `expectsToReceive("a payment captured event")` đặt **mô tả message interaction**.
- `withMetadata(...)` đưa các **giá trị metadata ví dụ** vào Pact.
- `withContent(body)` mô tả nội dung JSON và matching rules.
- `toPact()` xây dựng message Pact để consumer test sử dụng và có thể publish.

**Tên `expectsToReceive(...)` rất quan trọng:** trong cách tích hợp Pact JVM `@PactVerifyProvider` phổ biến, giá trị của annotation phía producer phải **khớp mô tả message interaction**, chứ không phải tự động khớp tên phương thức Java hoặc chuỗi trong `given(...)`.

### Sự khác biệt giữa example và matcher

`paymentId = "PAY-42"` là dữ liệu mẫu. Với matcher `^PAY-[0-9]+$`, ID khác đúng định dạng có thể được chấp nhận. `currency = "VND"` và `status = "CAPTURED"` được khai báo bằng `stringValue` nên thường là những kỳ vọng exact.

`amount` dùng `integerType`: Pact kiểm tra kiểu số nguyên theo matching rule, chứ không tự chứng minh số tiền đã tính đúng bằng dữ liệu giao dịch. Cần thêm test nghiệp vụ nếu consumer phụ thuộc vào giá trị tiền chính xác hoặc quan hệ với từng dòng sản phẩm.

## 4. Message test của consumer không phải producer verification

Ở phía consumer, mục tiêu là chạy mã nhận và xử lý thông điệp mà `notification-service` dùng thực sự.

Ví dụ về mặt ý tưởng:

```java
@Test
void consumerHandlesPaymentCapturedMessage() {
    byte[] sampleMessage = ...; // bytes do Pact consumer test cung cấp
    notificationHandler.handle(sampleMessage);

    assertThat(notificationRepository.wasSentFor("PAY-42"))
        .isTrue();
}
```

Đây chỉ là **khung minh họa**, không phải bài Pact consumer test độc lập; cách Pact JVM đưa sample message vào test tùy API/phiên bản đang dùng. Ý quan trọng: consumer chứng minh mình xử lý được **message ví dụ**.

Consumer **không điều khiển** trực tiếp producer message factory khi chạy consumer test. Message Pact sau đó mới được đưa tới provider verification.

Nếu `notification-service` tự viết một JSON mẫu tùy tiện rồi assertion pass, nhưng không xuất Pact file chứa interaction, nó chưa tham gia luồng hợp đồng consumer-driven cần có.

## 5. Producer phải xác minh cái gì?

Một message producer có thể đi qua nhiều lớp:

```text
Payment domain model
        |
        v
PaymentCaptured event factory
        |
        v
JSON serializer / message converter
        |
        v
Broker publisher adapter
        |
        v
Kafka / RabbitMQ / messaging middleware
        |
        v
Consumer
```

Bài này tập trung vào việc kiểm tra đoạn:

```text
Domain state -> message factory -> serialized message
```

Cần quyết định có bao gồm **metadata envelope** hay không. Nếu production factory chỉ trả body bytes, Pact test nhận body bytes có thể chưa bảo vệ header mà publisher adapter gắn thêm. Khi metadata là hợp đồng bắt buộc, cần một cách tạo message gồm cả body và metadata được API Pact hỗ trợ hoặc một test riêng kiểm tra adapter.

### Một số yêu cầu nên được xác minh

1. Có đủ các field mà consumer dùng.
2. JSON field names chính xác, ví dụ `paymentId` chứ không phải `payment_id` nếu không có thỏa thuận.
3. Kiểu dữ liệu đúng: `amount` là JSON number; `currency` là string.
4. Enum đúng: `status = CAPTURED`.
5. Serialization đúng, không lỡ loại bỏ trường bằng cấu hình Jackson.
6. Metadata đúng nếu Pact interaction và verifier hỗ trợ kiểm tra phần đó.
7. Có thể tạo message trong state cụ thể với dữ liệu test ổn định.

Việc broker nhận được message, route vào đúng topic, preserve key và header hay retry chính xác là những kiểm chứng khác.

## 6. Thiết kế hàm tạo thông điệp production có thể kiểm thử

Một thiết kế đơn giản là tách hàm **tạo message/serialize** khỏi thao tác publish lên broker.

Ví dụ Java/Spring:

```java
package example.payment;

public record PaymentCaptured(
    String paymentId,
    String orderId,
    long amount,
    String currency,
    String status
) {}
```

Một factory dùng `ObjectMapper` production:

```java
package example.payment;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;

@Component
public final class PaymentMessageFactory {

    private final ObjectMapper objectMapper;

    public PaymentMessageFactory(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public byte[] paymentCapturedBytes(PaymentCaptured event)
            throws JsonProcessingException {
        return objectMapper.writeValueAsBytes(event);
    }
}
```

Factory này **không chứa JSON literal** trong test và không phụ thuộc Kafka/RabbitMQ. Nó là **mã production thực**: dùng đúng DTO và serializer của ứng dụng. Kiểm thử gọi factory thật sẽ phát hiện, chẳng hạn:

- DTO đổi `amount` từ `long` sang `String`.
- Jackson naming strategy làm `paymentId` thành `payment_id`.
- Một cấu hình serializer bỏ qua field `currency`.
- Mã factory đặt sai enum `status` hoặc chọn DTO khác.

Tất nhiên, nếu event được khởi tạo thủ công với status `CAPTURED`, bài test chưa chứng minh toàn bộ business rule của payment domain xác định status đó đúng. Cần tổ chức test khác cho logic thanh toán.

### Vì sao không đặt mọi logic vào `@PactVerifyProvider`?

Đây là anti-pattern:

```java
@PactVerifyProvider("a payment captured event")
byte[] fakeMessage() {
    return """
      {"paymentId":"PAY-42","orderId":"ORD-42",
       "amount":125000,"currency":"VND","status":"CAPTURED"}
      """.getBytes(StandardCharsets.UTF_8);
}
```

Nó chỉ trả lại dữ liệu mong đợi theo Pact; test có thể pass ngay cả khi **factory production đã hỏng**. Đây không phải một verification có giá trị cao cho producer.

Thay vào đó, method được annotate phải **gọi mã sản xuất message thật**, với input được thiết lập từ fixture/test state.

## 7. Cấu hình producer provider verification với JUnit 5

Với tích hợp Pact JVM JUnit 5 hỗ trợ asynchronous messages theo mô hình `MessageTestTarget`, một khung thường gặp:

```java
import au.com.dius.pact.provider.junit5.MessageTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.PactVerifyProvider;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@Provider("payment-service")
@PactFolder("pacts")
@SpringBootTest
class PaymentProducerPactTest {

    @Autowired
    PaymentMessageFactory messageFactory;

    private PaymentCaptured preparedEvent;

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @State("payment PAY-42 has been captured")
    void paymentHasBeenCaptured() {
        preparedEvent = new PaymentCaptured(
            "PAY-42",
            "ORD-42",
            125000L,
            "VND",
            "CAPTURED"
        );
    }

    @PactVerifyProvider("a payment captured event")
    public byte[] producePaymentCaptured()
            throws JsonProcessingException {
        if (preparedEvent == null) {
            throw new IllegalStateException(
                "Provider state was not prepared"
            );
        }

        return messageFactory.paymentCapturedBytes(preparedEvent);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Phạm vi mẫu:** Đây là cấu trúc minh họa cho **Pact JVM JUnit 5 message provider verification**; các package, method return types, message target và cách cung cấp metadata có thể thay đổi giữa các phiên bản Pact JVM/specification. Ví dụ yêu cầu Spring Boot/JUnit, dependency Pact provider phù hợp, một tệp Pact hợp lệ nằm tại nguồn `@PactFolder("pacts")`, bean `PaymentMessageFactory` và imports như `JsonProcessingException`. Không coi đây là tập tin Java có thể build độc lập chỉ bằng cách chép riêng một đoạn.

**Điểm mạnh:** `producePaymentCaptured()` không dựng JSON thủ công. Nó gọi `PaymentMessageFactory` thật, nên verification kiểm tra **payload được mã production serialize**.

### Nhiệm vụ của các annotation và method

| Thành phần | Ý nghĩa |
|---|---|
| `@Provider("payment-service")` | Provider name trùng với Pact do consumer công bố |
| `@PactFolder("pacts")` | Lấy Pact local; có thể dùng Broker thay thế |
| `@SpringBootTest` | Nạp context/bean Spring để dùng factory thực |
| `MessageTestTarget` | Cấu hình verifier dành cho message interaction |
| `@State(...)` | Chuẩn bị input cho message factory |
| `@PactVerifyProvider(...)` | Cung cấp message thực theo interaction description |
| `@TestTemplate` | Kích hoạt từng invocation từ Pact |
| `context.verifyInteraction()` | Thực thi việc xác minh interaction |

Nếu dùng Pact Broker, có thể thay nguồn local bằng `@PactBroker` và cấu hình selector/token/version phù hợp. Điều đó **không** thay đổi ý nghĩa của `@PactVerifyProvider`.

## 8. Phân biệt tên interaction với tên provider state

Hai chuỗi dưới đây có mục đích khác nhau:

```java
// Phía consumer:
.given("payment PAY-42 has been captured")
.expectsToReceive("a payment captured event")
```

Phía producer:

```java
@State("payment PAY-42 has been captured")
void paymentHasBeenCaptured() { ... }

@PactVerifyProvider("a payment captured event")
public byte[] producePaymentCaptured() { ... }
```

- `given` ↔ `@State`: **cùng tên tiền điều kiện**.
- `expectsToReceive` ↔ `@PactVerifyProvider`: **cùng tên description của message interaction**.
- `provider = payment-service` ↔ `@Provider("payment-service")`: **cùng tên pacticipant provider**.

Đây là ba phép đối chiếu **khác nhau**.

Một lỗi rất phổ biến là viết:

```java
@PactVerifyProvider("payment PAY-42 has been captured")
```

trong khi description thực là `a payment captured event`. Method có thể không được chọn cho interaction; verifier báo không tìm thấy message provider method. **Không sửa bằng cách đổi `given` nếu vấn đề nằm ở description.**

### Bảng chẩn đoán tên

| Consumer | Producer | Kết quả mong đợi |
|---|---|---|
| `@Pact(provider="payment-service")` | `@Provider("payment-service")` | Xác định đúng provider |
| `given("payment PAY-42 has been captured")` | `@State("payment PAY-42 has been captured")` | Setup được thực thi |
| `expectsToReceive("a payment captured event")` | `@PactVerifyProvider("a payment captured event")` | Method tạo message được chọn |
| `expectsToReceive("payment captured")` | `@PactVerifyProvider("a payment captured event")` | Không khớp description |

Tên ổn định và có ý nghĩa nghiệp vụ giúp nhiều consumer cùng dùng hợp đồng mà không bị ràng buộc bởi tên class/method Java nội bộ.

## 9. Vì sao cần `@State` khi message method đã có dữ liệu mẫu?

`@State` diễn tả điều kiện producer có thể tạo message. Ví dụ, `payment PAY-42 has been captured` có thể đòi:

- Giao dịch `PAY-42` tồn tại.
- Trạng thái đã chuyển sang `CAPTURED`.
- Số tiền, tiền tệ và order ID phù hợp.
- Domain event có thể được tạo từ aggregate trong trạng thái đó.
- Không còn các side effects của tương tác trước làm thay đổi kết quả.

Với ví dụ đơn giản, state handler gán một record kiểm thử cho factory. Với ứng dụng thực, nó có thể **chuẩn bị repository/aggregate** rồi provider method gọi chính event-creation service sản xuất message.

```java
@State("payment PAY-42 has been captured")
void capturedState() {
    fixture.prepareCapturedPayment(
        "PAY-42", "ORD-42", 125000L, "VND"
    );
}

@PactVerifyProvider("a payment captured event")
public byte[] produce() throws JsonProcessingException {
    PaymentAggregate aggregate =
        paymentRepository.findById("PAY-42").orElseThrow();

    PaymentCaptured event =
        paymentEventFactory.fromAggregate(aggregate);

    return messageFactory.paymentCapturedBytes(event);
}
```

`fixture`, `PaymentAggregate`, `paymentRepository` và `paymentEventFactory` là API minh họa của ứng dụng, không phải class do Pact cấp. Mẫu này bảo vệ nhiều lớp producer hơn ví dụ gán record trực tiếp, nhưng phụ thuộc database/transaction, nên cần kiểm soát setup và cleanup.

**`@State` không phải assertion của contract**. Nó chỉ chuẩn bị điều kiện. Verifier vẫn phải gọi method và so output với Pact. Nếu state handler chạy thành công nhưng factory bỏ trường `currency`, verification vẫn phải báo lỗi.

## 10. Producer method nên trả loại dữ liệu nào?

Tùy phiên bản Pact JVM và API provider verification, phương thức tạo message có thể trả một dạng như:

- **`byte[]`**: payload đã serialize, rất phù hợp khi contract so body dạng bytes/JSON.
- **`String`**: payload văn bản mà runtime hỗ trợ giải thích theo loại nội dung.
- **Kiểu bọc payload + metadata** của Pact JVM, khi cần kiểm tra metadata và phiên bản cung cấp API đó.
- Một cấu trúc khác do **plugin transport/message target** hỗ trợ trong Pact V4 hoặc hệ khác.

**Không phải mọi kiểu return đều được mọi Pact JVM version chấp nhận.** Ví dụ `byte[]` là lựa chọn minh họa ở `MessageTestTarget` truyền thống; trước khi triển khai cần kiểm tra chữ ký phương thức được provider target đang dùng hỗ trợ.

### Cân nhắc giữa DTO và bytes

Nếu sản phẩm publish JSON bằng `ObjectMapper`, verification nên kiểm tra **serialized output** từ chính serializer đó. Trả một DTO rồi để test framework serialize bằng ObjectMapper khác có thể bỏ lọt lỗi:

- `paymentId` bị đổi tên do Jackson naming strategy.
- Timestamp format khác môi trường.
- Field nullable bị loại theo serializer configuration.
- Enum bị serialize bằng `toString()` thay vì tên chuẩn.
- Số tiền trở thành chuỗi.

Đây là lý do ví dụ `PaymentMessageFactory` trả `byte[]`. Nó cho Pact thấy message ở dạng gần với payload thực mà producer định gửi.

## 11. Metadata: body đúng vẫn có thể chưa đủ

Giả sử consumer dispatch message theo:

```text
contentType = application/json
eventType = PaymentCaptured
schemaVersion = 1
```

Nếu factory chỉ trả JSON bytes nhưng broker adapter lại gắn `eventType = PaymentFailed`, consumer có thể xử lý sai event hoặc bỏ qua message. Pact message metadata có thể mô tả kỳ vọng này, nhưng **phạm vi verify phụ thuộc loại message target và API phiên bản đang dùng**.

Có hai chiến lược hợp lệ:

**Chiến lược A — Producer cung cấp message envelope:** Hàm tạo thông điệp thực trả về cả payload và metadata logic; provider verification dùng kiểu wrapper/method hỗ trợ để chuyển cả hai sang Pact. Khi đó Pact có thể so metadata đã được trả theo các quy tắc tương ứng.

**Chiến lược B — Producer chỉ cung cấp payload:** Pact provider method trả `byte[]` và tập trung vào JSON/body. Một test adapter riêng kiểm tra mapping từ event sang Kafka headers/RabbitMQ properties và thông tin routing.

Không nên khai báo `withMetadata(...)` bên consumer rồi tự kết luận **provider test trả bytes sẽ kiểm tra được tất cả metadata**. Cần xem Pact provider target phiên bản dự án nhận metadata thế nào và có matching rule tương ứng hay không.

### Ví dụ envelope logic ở production

```java
public record OutgoingMessage(
    byte[] payload,
    Map<String, String> metadata
) {}

@Component
public final class PaymentMessageComposer {
    private final PaymentMessageFactory bodyFactory;

    public PaymentMessageComposer(PaymentMessageFactory bodyFactory) {
        this.bodyFactory = bodyFactory;
    }

    public OutgoingMessage compose(PaymentCaptured event)
            throws JsonProcessingException {
        return new OutgoingMessage(
            bodyFactory.paymentCapturedBytes(event),
            Map.of(
                "contentType", "application/json",
                "eventType", "PaymentCaptured",
                "schemaVersion", "1"
            )
        );
    }
}
```

`OutgoingMessage` ở đây là **kiểu do ứng dụng tự định nghĩa**. Nó **không mặc nhiên** là return type mà `@PactVerifyProvider` hiểu. Adapter provider test cần chuyển nó thành dạng message + metadata được **Pact JVM version hỗ trợ**; còn adapter Kafka/RabbitMQ cần chuyển sang dạng transport tương ứng.

Điểm then chốt: **không viết metadata test giả khác logic metadata production**. Nếu một test tự tạo Map đúng contract nhưng code publish trong ứng dụng tạo header khác, Pact có thể cho cảm giác an toàn sai.

## 12. Đánh giá matching rules trong message body

Giả sử consumer Pact dùng:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringMatcher("paymentId", "^PAY-[0-9]+$", "PAY-42")
    .stringValue("orderId", "ORD-42")
    .integerType("amount", 125000L)
    .stringValue("currency", "VND")
    .stringValue("status", "CAPTURED");
```

Khi producer factory trả JSON:

```json
{
  "paymentId": "PAY-88",
  "orderId": "ORD-42",
  "amount": 240000,
  "currency": "VND",
  "status": "CAPTURED"
}
```

Riêng `paymentId` regex và `amount` integer matcher có thể hợp lệ, nhưng còn phải xem **`orderId` exact** và các trường khác cùng thỏa. Đây là ưu điểm: producer được phép thay các giá trị động mà consumer không phụ thuộc chính xác.

Nếu factory trả:

```json
{
  "paymentId": "PAY-88",
  "orderId": "ORD-42",
  "amount": "240000",
  "currency": "USD",
  "status": "CAPTURED"
}
```

thì `amount` là chuỗi JSON chứ không phải số nguyên, và `currency` khác giá trị exact. Verification cần phát hiện các vi phạm ấy.

**Matcher không tự kiểm tra logic nghiệp vụ:** một amount âm vẫn là số nguyên. Một payment ID đúng regex vẫn có thể thuộc sai giao dịch. Khi quan hệ cụ thể giữa `orderId` và `paymentId` là yêu cầu, cần thêm rule/state/kiểm thử nghiệp vụ thích hợp.

## 13. Cô lập dữ liệu để message producer verification có thể lặp lại

State handler và message factory cần chạy ổn định trong môi trường test:

- Dùng fixture thanh toán có ID rõ ràng.
- Không phụ thuộc thanh toán vừa xuất hiện ở database staging dùng chung.
- Không lấy timestamp hiện tại nếu Pact đã khóa exact timestamp.
- Đặt clock/fixed instant vào input hoặc dùng matcher thời gian tương thích khi thích hợp.
- Không tạo UUID ngẫu nhiên không kiểm soát nếu response expectation bắt buộc exact.
- Không để handler trước thay đổi aggregate cho handler sau.
- Nếu dùng database, commit fixture ở thời điểm message factory/repository đọc được.
- Cleanup cache, file, event store hoặc tài nguyên phụ trợ khi cần.
- Không yêu cầu producer gửi thông điệp thật tới production broker trong `@State`.

### Test có thể pass một lần nhưng fail khi chạy song song

Ví dụ hai interaction đều ghi `PAY-42`:

```text
Interaction A: setup PAY-42 = CAPTURED
Interaction B: setup PAY-42 = REFUNDED
Interaction A: factory đọc PAY-42 => REFUNDED (fail)
```

Đây là **race condition của fixture**, không phải breaking change do mã producer. Có thể dùng database/schema riêng, ID riêng, state parameters hoặc điều phối không chạy song song các interaction tranh chấp dữ liệu. Không dùng static mutable field chứa event chuẩn bị chung cho nhiều class/worker.

Với test đơn giản ở mục 7, instance field `preparedEvent` chỉ thích hợp khi lifecycle đảm bảo các invocation không tranh chấp. Nếu mở parallel verification, cần chuyển sang fixture theo invocation hoặc cơ chế state isolation an toàn hơn.

## 14. Provider state parameters: tái sử dụng method tạo message

Nếu consumer cần cùng loại sự kiện cho nhiều payment ID, Pact có thể mô tả state có tham số. Ý tưởng của Pact JSON:

```json
{
  "providerStates": [
    {
      "name": "a payment has been captured",
      "params": {
        "paymentId": "PAY-42",
        "orderId": "ORD-42",
        "amount": 125000
      }
    }
  ]
}
```

Đây là một **trích đoạn minh họa**, không phải Pact file hoàn chỉnh. Phía provider có thể dùng một handler nhận map tham số:

```java
@State("a payment has been captured")
void prepareCapturedPayment(Map<String, Object> params) {
    String paymentId = (String) params.get("paymentId");
    String orderId = (String) params.get("orderId");
    long amount =
        ((Number) params.get("amount")).longValue();

    fixture.prepareCapturedPayment(paymentId, orderId, amount);
}
```

Cách chuyển kiểu và tham số method tùy Pact JVM version. Nên kiểm tra các key bắt buộc và loại dữ liệu; không ép `amount` sang `Integer` một cách vô điều kiện vì số đọc từ JSON có thể thuộc lớp `Number` khác.

**Phân biệt ba loại tên:**

1. Provider name: `payment-service`.
2. Provider state name: `a payment has been captured`.
3. Message interaction description: `a payment captured event`.

Method `@PactVerifyProvider` vẫn được chọn theo **message description**, không phải theo state parameters.

## 15. Provider state generators và giá trị động

Trong một số tình huống, producer chỉ tạo được payment ID sau khi state setup chạy. Pact hỗ trợ khái niệm **provider state generators** trong những phiên bản/spec phù hợp: state handler có thể cung cấp dữ liệu cho các vị trí tương ứng của interaction.

Ý tưởng:

```text
Consumer Pact:
  given "a payment has been captured"
  ví dụ paymentId = PAY-42

Provider setup:
  tạo payment mới và nhận id PAY-925

Provider generator:
  cung cấp id cho vị trí được cấu hình

Message factory:
  tạo payload dựa trên payment PAY-925
```

Cơ chế này **khác matcher**. Matcher kiểm tra giá trị nào được phép; generator cung cấp dữ liệu được dùng trong quá trình chạy verification theo logic và khả năng hỗ trợ của Pact runtime.

Không mặc định một method `@State` trả Map là đủ để tất cả trường trong message tự động được thay. Cần khai báo generator đúng phiên bản, đúng vị trí và xem output Pact khi xác minh. Nếu không cần ID động, sử dụng fixture có ID xác định thường đơn giản và đáng tin hơn.

## 16. Chuẩn bị input bằng factory thật, không tự dựng response mong đợi

So sánh hai bài test producer:

### Cách 1: return JSON literal trùng Pact

```java
@PactVerifyProvider("a payment captured event")
public byte[] message() {
    return "{\\"paymentId\\":\\"PAY-42\\", ...}"
        .getBytes(StandardCharsets.UTF_8);
}
```

Mẫu rút gọn này không minh họa message thật, lại dễ tạo một string thủ công không hợp lệ nếu sao chép. Dù được thay bằng JSON đầy đủ, nó **không bảo vệ factory production**.

### Cách 2: gọi production factory

```java
@PactVerifyProvider("a payment captured event")
public byte[] message() throws JsonProcessingException {
    PaymentCaptured event = preparedPayment();
    return messageFactory.paymentCapturedBytes(event);
}
```

Cách 2 có ý nghĩa hơn nếu `preparedPayment()` dựng **trạng thái hợp lệ** và `messageFactory` là thành phần production thật.

Nhưng vẫn cần thận trọng: nếu test tự dựng `PaymentCaptured` bằng đúng field, toàn bộ bước ánh xạ từ domain aggregate sang DTO có thể chưa được kiểm tra. Khi điểm dễ hỏng là mapping domain → message, method test nên gọi chính mapping service đó. Phạm vi kiểm chứng phải phù hợp rủi ro.

## 17. Cách chọn điểm cắt cho producer verification

Có ba mức phổ biến:

| Mức | Hàm `@PactVerifyProvider` gọi | Bảo vệ được | Chưa chứng minh |
|---|---|---|---|
| Serializer-only | `ObjectMapper.writeValueAsBytes(testDTO)` | JSON field/format trong DTO | Domain mapping, publish |
| Message factory | `factory.fromAggregate(...).serialize()` | Mapping domain → message và serializer | Broker adapter, routing/delivery |
| Outbox/event composition | `eventService.createOutgoingMessage(...)` | Thêm metadata/envelope và một phần nghiệp vụ | Publish thật, broker ack, consumer delivery |

**Không phải lúc nào mức rộng nhất cũng tốt nhất.** Mức rộng tăng phạm vi nhưng có thể cần database, clock, các dependency ngoài và fixture phức tạp, làm CI chậm và thiếu ổn định. Mức hẹp phù hợp nếu các lớp khác đã có test riêng và nhóm không công bố rằng Pact verification bao phủ phần chưa chạy.

Đặc biệt, `MessageTestTarget` theo mô hình message Pact **không mở một broker connection** chỉ vì tên test có “message”. Nó kiểm tra output của method đã được cấu hình.

## 18. Phân biệt xác minh message với kiểm thử publish Kafka

Một ứng dụng Spring Kafka có thể sử dụng:

```java
kafkaTemplate.send(
    "payments.captured",
    event.paymentId(),
    payload
);
```

Một `@PactVerifyProvider` method trả `payload` và verification pass vẫn **không chứng minh**:

- Topic thực được cấu hình thành `payments.captured`.
- Record key đúng `paymentId`.
- Header `eventType` được ghi với tên/charset đúng.
- Serializer Kafka giữ nguyên bytes phù hợp.
- Broker nhận bản ghi và xác nhận publish.
- Transaction/outbox bảo đảm nhất quán giữa database và event.
- Consumer group thực sự nhận, ack và xử lý message.

Đó là lý do nên kết hợp:

1. **Pact producer message verification:** kiểm tra body/metadata ở giao diện event.
2. **Adapter/component test:** kiểm tra mapping từ event envelope sang Kafka record (topic, key, headers).
3. **Broker integration test:** chạy Kafka Testcontainers hoặc môi trường kiểm thử tương đương để chứng minh publish/receive thực nếu cần.
4. **Business/outbox test:** kiểm tra atomicity, retry, idempotency và trường hợp lỗi.

Các test bổ sung có chi phí riêng; chọn theo rủi ro thực tế. Không ép Pact provider verification thành một bài end-to-end broker test thiếu mục tiêu rõ ràng.

## 19. RabbitMQ và Spring Cloud Stream cũng cần kiểm tra adapter

Với RabbitMQ, producer có thể đặt:

- Exchange và routing key.
- `contentType` property.
- `correlationId` property.
- Headers table của AMQP.
- Byte body được message converter serialize.

Với Spring Cloud Stream, binding/channel destination có thể được cấu hình ở tầng framework. Tương tự Kafka, **metadata trong Pact không tự đồng nhất với broker properties**.

Ví dụ logic:

```text
OutgoingMessage:
  payload = JSON bytes
  metadata.eventType = PaymentCaptured

Rabbit publisher:
  exchange = payments
  routingKey = payment.captured
  properties.type = PaymentCaptured
```

Nếu producer code vô tình gắn `properties.type = PaymentFailed`, một Pact verification chỉ đọc `OutgoingMessage.payload` có thể vẫn xanh. Cần kiểm tra mapping ở publisher adapter và, nếu giao thức consumer thực sự phụ thuộc, có contract/kiểm thử kiểm tra phần metadata tương ứng.

## 20. Message Pact khác HTTP Pact ở điểm nào?

| Khía cạnh | HTTP Pact provider | Asynchronous message Pact provider |
|---|---|---|
| Interaction | Request/response HTTP | Thông điệp consumer sẽ nhận |
| Cách verifier kích hoạt | Gửi HTTP request đến provider target | Gọi method tạo message/target phù hợp |
| Test target | `HttpTestTarget`, `HttpsTestTarget`, `MockMvcTestTarget` | `MessageTestTarget` hoặc message/plugin target |
| State | `@State` chuẩn bị điều kiện cho HTTP request | `@State` chuẩn bị điều kiện tạo message |
| Kết quả đối chiếu | Status, headers, response body | Message contents và metadata được hỗ trợ |
| Có cần HTTP port? | Có với HTTP target | Thường không với phương pháp message factory |
| Có cần broker thật? | Không liên quan | Không để kiểm tra riêng factory |
| Rủi ro bỏ lọt | Gateway/security/network ngoài scope | Topic, key, broker headers và delivery ngoài scope |

Không dùng `HttpTestTarget` để kiểm tra message factory chỉ vì producer là một Spring Boot app. `@PactVerifyProvider` không phải HTTP controller; nó thuộc luồng message verification.

## 21. Hỗ trợ Pact V3/V4 và plugin: đừng trộn API

Pact có nhiều phiên bản specification và các API Pact JVM đã phát triển theo thời gian. Một số hệ thống dùng **V3 message Pact**, một số dùng **V4 asynchronous messages** hoặc plugin-specific interactions. Vì vậy:

- `MessagePactBuilder`/`MessageTestTarget` là mô hình quen thuộc ở nhiều ví dụ Pact JVM.
- Kiểu message interaction V4 có thể đi kèm builder hoặc target khác.
- `@PactVerifyProvider` và return type có thể cần điều chỉnh theo artifact/version.
- Cách truyền metadata, generators hoặc non-JSON payload có thể khác.
- Một annotation import được không đồng nghĩa runtime có khả năng verify mọi message format.

**Không nên ấn định một tọa độ/phiên bản thư viện làm đúng cho mọi dự án.** Chọn Pact JVM provider JUnit 5 và Spring integration phù hợp với phiên bản Java/Spring; kiểm tra docs/API đúng nhánh của library đang có trong build. Những đoạn code trong bài nhằm giải thích luồng verify, không thay thế việc khớp package/signature với dependency thực.

### Dependency ở test scope

Maven (trích đoạn):

```xml
<dependency>
    <groupId>au.com.dius.pact.provider</groupId>
    <artifactId>junit5spring</artifactId>
    <version>REPLACE_WITH_COMPATIBLE_PACT_VERSION</version>
    <scope>test</scope>
</dependency>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:REPLACE_WITH_COMPATIBLE_PACT_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

`REPLACE_WITH_COMPATIBLE_PACT_VERSION` là placeholder, phải thay bằng phiên bản thật. Dự án Spring Boot thường cần thêm `spring-boot-starter-test` và dependency cần thiết để chạy message factory. Nếu không dùng Spring integration, xem artifact Pact provider JUnit 5 phù hợp.

## 22. Kiểm tra sự hiện diện của metadata matcher

Giả sử consumer Pact có:

```json
{
  "metadata": {
    "contentType": "application/json",
    "eventType": "PaymentCaptured",
    "correlationId": "corr-7f92a6"
  }
}
```

Nếu producer tạo correlation ID mới ở mỗi message, so exact `corr-7f92a6` là quá chặt. Tuy nhiên, **chỉ đưa một giá trị vào `withMetadata(...)` không tự chứng minh matcher regex đã được gắn**.

Hợp đồng cần có **matching rule ở đúng category metadata** theo Pact spec/version, và producer verification cần cung cấp metadata thực để so. Một biểu diễn khái niệm có thể là:

```json
{
  "matchingRules": {
    "metadata": {
      "$.correlationId": {
        "matchers": [
          {"match": "regex", "regex": "^corr-[a-z0-9-]+$"}
        ],
        "combine": "AND"
      }
    }
  }
}
```

Đây chỉ là **đoạn JSON minh họa đã lược bỏ cấu trúc Pact bắt buộc**, không phải artifact đầy đủ có thể publish. Cú pháp và API chính xác thay đổi theo phiên bản Pact.

**Một producer test chỉ trả byte[] không thể tùy tiện tuyên bố đã xác minh metadata động.** Nếu metadata là điều kiện quan trọng, hãy xác nhận method/provider target trả wrapper được hỗ trợ, kiểm tra matchingRules trong Pact file và thử cả message hợp lệ lẫn bất hợp lệ.

## 23. Các biến thể payload: JSON, Avro, Protobuf, XML và binary

**JSON:** thường dễ bắt đầu nhất với Pact body matchers. Hãy trả bytes từ serializer production để kiểm tra đúng field names/types.

**Avro:** payload là dữ liệu nhị phân theo schema. Phải kiểm tra plugin/interaction support; message factory verification cần xác minh payload theo schema và serializer mà consumer thực sự dùng. Chỉ base64 encode bytes trong Pact JSON không tự tạo một semantic Avro contract.

**Protobuf:** binary payload có field numbers, message type và khả năng thay đổi tương thích. Cần hỗ trợ plugin/công cụ tương ứng hoặc một chiến lược test bổ sung; không mặc định JSON matching rules đủ bao phủ binary protobuf.

**XML:** có thể có namespace, attribute, order/whitespace semantics; cần matcher/XML-aware test tùy công cụ. Chỉ dùng string exact dễ quá chặt hoặc quá lỏng.

**Raw binary:** có thể cần kiểm tra content type, kích thước, signature, hash hoặc schema riêng.

Điểm chung: **producer method phải tạo dữ liệu bằng code thật và đúng serialization path**. Không đưa một string JSON giả vào `@PactVerifyProvider` rồi kết luận đã xác minh format nhị phân khác.

## 24. Test âm tính: xác nhận verifier thật sự phát hiện thay đổi

Chỉ thấy provider verification xanh với một message đúng chưa đủ để biết matching rules có bảo vệ nhu cầu consumer hay không. Khi xây dựng test, hãy nghĩ đến các tình huống sau:

| Thay đổi ở producer | Kết quả mong đợi nếu Pact có bảo vệ | Nguyên nhân |
|---|---|---|
| `paymentId` khác mẫu nhưng vẫn đúng `^PAY-[0-9]+$` | Pass riêng field ID | ID được phép biến thiên |
| `paymentId` đổi thành `PAY-ABC` | Fail | Không khớp regex |
| `amount` đổi từ JSON number sang string | Fail | Sai kiểu dữ liệu |
| `currency` từ `VND` thành `USD` | Fail nếu exact | Consumer chỉ hỗ trợ VND |
| `status` từ `CAPTURED` thành `CANCELLED` | Fail nếu exact | Sai event semantics |
| `paymentId` bị bỏ khỏi payload | Fail nếu field bắt buộc | Không đủ dữ liệu cho consumer |
| `eventType` header đổi tên nhưng body giữ nguyên | Có thể không bị phát hiện nếu target chỉ kiểm tra body | Cần metadata/adapter test |
| Kafka topic cấu hình sai | Không được bảo đảm phát hiện bởi message factory Pact | Cần publisher/broker test |
| Message được publish hai lần | Không được bảo đảm bởi payload verification | Cần idempotency/delivery test |

Không sửa Pact matcher sang `stringType` hoặc regex `.*` chỉ để giữ CI xanh nếu thay đổi làm mất một phụ thuộc thật của consumer.

### Sai lệch test rất dễ gặp

Nếu `@PactVerifyProvider` trả cùng JSON literal như expectation của Pact, một thay đổi DTO production sẽ **không làm test đỏ**. Đây là một cách kiểm tra âm tính có giá trị: cố ý xem xét một thay đổi cấu trúc ở factory thật, bài Pact verification có phát hiện không? Nếu không, method đang kiểm tra sai phạm vi.

## 25. Những lỗi thường gặp khi thiết lập `@PactVerifyProvider`

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không tìm thấy provider method | Description trong `@PactVerifyProvider` khác `expectsToReceive` | Đồng bộ chính xác tên interaction |
| Không tìm thấy state handler | `given` khác `@State` | So tên state và khả năng scan method |
| Không chạy message interaction nào | Pact source/provider name/selector không khớp | Kiểm tra số invocation và Pact file |
| `context.verifyInteraction()` không được gọi | Thiếu `@TestTemplate`/JUnit 5 extension | Cấu hình đúng test runner và invocation provider |
| Không tìm thấy `MessageTestTarget` | Artifact hoặc Pact JVM version khác | Chọn đúng dependency và API message target |
| Method trả type không được hỗ trợ | Chữ ký `@PactVerifyProvider` không phù hợp | Dùng return type của Pact version |
| JSON mismatch dù DTO đúng | ObjectMapper test khác production hoặc naming strategy | Gọi serializer của production factory |
| String/number mismatch | Factory serialize amount thành string | Sửa DTO/serializer nếu consumer cần number |
| Metadata mismatch | Key/value thiếu hoặc chưa đi qua wrapper được hỗ trợ | Kiểm tra Pact metadata, target và adapter |
| Provider state tạo ID sai | Fixture không khớp request/expected message | Đồng bộ state parameters và data setup |
| Test không ổn định | Clock, UUID, dữ liệu dùng chung, parallel test | Cô lập fixture, dùng matcher/generator phù hợp |
| Broker publish vẫn lỗi dù Pact pass | Target chỉ xác minh factory | Thêm broker integration test |
| Pass sau khi mock factory | Test không thực thi code producer thật | Loại mock ở đúng thành phần cần verify |

### Phân biệt 3 loại thất bại

**Lỗi môi trường/test wiring:** Không có Pact để chạy, sai tên interaction, thiếu message target, method signature sai. Sửa cấu hình trước khi kết luận có breaking change.

**Lỗi setup:** Provider state không được tạo, dữ liệu test cũ, factory nhận input sai. Sửa fixture và vòng đời setup.

**Lỗi contract thực sự:** Hàm tạo message thật trả thiếu `currency`, đổi `amount` sang string hoặc sai event type. Đây là tín hiệu tương thích cần được xem xét giữa consumer và producer.

## 26. Gắn Pact message verification vào CI/CD

Một workflow minh họa:

```mermaid
flowchart TD
    C["Consumer viết message Pact"] --> CT["Consumer test với message ví dụ"]
    CT --> PUB["Publish Pact + consumer version"]
    PUB --> B["Pact Broker"]
    P["Build producer version"] --> PV["Provider JUnit 5 message verification"]
    B --> PV
    PV --> S["@State setup"]
    S --> F["@PactVerifyProvider gọi factory thật"]
    F --> M["Body/metadata matching"]
    M --> R["Publish verification + producer version"]
    R --> B
    B --> G["can-i-deploy / tương thích version"]
    P --> A["Test adapter Kafka/RabbitMQ"]
    A --> I["Broker integration nếu cần"]
```

**Consumer pipeline:**

- Chạy consumer message test qua code parser/handler thực.
- Sinh Pact có body, metadata và matching rules phù hợp.
- Publish với consumer version có thể truy vết (commit/build version).
- Không đưa token, PII thật hoặc thông tin mật vào Pact sample.

**Producer pipeline:**

- Lấy Pact của các consumer versions liên quan.
- Tạo provider state theo fixture cô lập.
- Chạy `@PactVerifyProvider` trên code producer thật.
- Kiểm tra số lượng interaction đã chạy, các trạng thái và kết quả chi tiết.
- Publish verification với **producer/provider version** cụ thể.
- Chạy test adapter/broker để bao phủ những điều message factory không xác minh.

**Pact Broker** liên kết Pact và verification theo phiên bản; nó không gửi thay thông điệp qua Kafka/RabbitMQ và không tự bảo đảm việc publish. Nếu kết quả producer verification thuộc build cũ, không tự xem là bằng chứng cho build mới chưa test.

## 27. So với Spring Cloud Contract messaging

Spring Cloud Contract (SCC) cũng có cơ chế kiểm thử hợp đồng messaging và sinh provider tests/stubs phù hợp với các hệ Spring. Tuy nhiên, **DSL, dependency, cách chạy generator/verifier và fixture không giống Pact JVM**.

| Nhu cầu | Pact messaging | Spring Cloud Contract messaging |
|---|---|---|
| Consumer mô tả message cần nhận | Message Pact/interaction | SCC DSL theo quy trình nhóm |
| Producer tạo message để verify | `@PactVerifyProvider` và message target phù hợp | Generated/provider test và cơ chế messaging của SCC |
| Body/metadata matchers | Pact matching rules/spec version | SCC DSL matchers |
| Stub consumer | Pact message test framework, sample | SCC stubs/Stub Runner theo cấu hình |
| Quản lý bằng chứng theo version | Pact Broker + provider verification | Version contract/stub, CI/publish theo quy trình |
| Có tự kiểm chứng broker delivery? | Không khi chỉ verify factory | Không mặc nhiên trong mọi chế độ SCC |

Đừng dùng annotation `@PactVerifyProvider` trong SCC test và giả định SCC sẽ tự nhận ra. Cả hai công cụ đều nhấn mạnh **hợp đồng**, nhưng cơ chế thực thi và quản lý khác nhau.

## 28. Bài tập: phát hiện method producer kiểm tra sai thứ

Cho contract:

```text
Message description: "a payment captured event"
Given: "payment PAY-42 has been captured"
Required body:
  paymentId: string matching ^PAY-[0-9]+$
  orderId: "ORD-42"
  amount: integer
  currency: "VND"
  status: "CAPTURED"
```

### Mã test ban đầu

```java
@PactVerifyProvider("payment PAY-42 has been captured")
byte[] message() {
    return """
        {
          "paymentId": "PAY-42",
          "orderId": "ORD-42",
          "amount": 125000,
          "currency": "VND",
          "status": "CAPTURED"
        }
        """.getBytes(StandardCharsets.UTF_8);
}
```

**Hãy xác định hai lỗi thiết kế chính:**

1. Annotation dùng **provider state name**, trong khi phải chọn theo **message description** `a payment captured event`.
2. Method trả JSON literal thay vì gọi **factory production thật**, nên không phát hiện lỗi serializer/DTO.

### Hướng sửa

```java
@PactVerifyProvider("a payment captured event")
public byte[] message() throws JsonProcessingException {
    PaymentCaptured event = preparedPayment();
    return paymentMessageFactory.paymentCapturedBytes(event);
}
```

Và `@State("payment PAY-42 has been captured")` chuẩn bị dữ liệu cho `preparedPayment()`. Nếu event chứa metadata cần xác minh, cần mở rộng theo API message+metadata của phiên bản Pact thay vì mặc định `byte[]` chứa toàn bộ thông tin.

### Câu hỏi tự kiểm tra

1. **Vì sao consumer Pact có `expectsToReceive(...)` còn provider dùng `@PactVerifyProvider(...)`?** Một bên mô tả nhu cầu nhận message, bên kia cung cấp message thật để verifier đối chiếu.
2. **`@State` có nhất thiết dùng cùng chuỗi với `@PactVerifyProvider` không?** Không; một cái là tên tiền điều kiện, một cái là mô tả interaction.
3. **Nếu chỉ trả JSON bytes, Pact tự kiểm tra Kafka routing key không?** Không. Cần kiểm tra adapter/broker khi routing thuộc yêu cầu.
4. **Tại sao dùng ObjectMapper production quan trọng?** Vì cấu hình serialize quyết định tên trường, kiểu và định dạng JSON mà consumer thật sẽ nhận.
5. **Nếu payment ID mới vẫn khớp regex, verification có thể pass không?** Có, đối với trường đó; các expectation khác vẫn phải thỏa.
6. **Nếu Pact pass nhưng bản ghi không đến consumer, nên xem lớp nào?** Publisher adapter, broker, binding/topic, delivery/retry và consumer subscription.
7. **Có thể publish result lên Broker mà không có số interaction verify thực không?** Không nên coi đó là bằng chứng đầy đủ; cần xác nhận test thật sự đã chạy.
8. **Một `@PactVerifyProvider` method trả DTO do test tự dựng có chứng minh business mapping đúng không?** Không nếu code mapping production bị bỏ qua.

## 29. Checklist trước khi hoàn thành producer message verification

- [ ] Message Pact được tạo từ nhu cầu consumer thật, với payload và metadata được định nghĩa phù hợp.
- [ ] Tên `@Provider` khớp provider trong Pact.
- [ ] `@PactVerifyProvider` khớp **message description** từ `expectsToReceive`.
- [ ] `@State` khớp **provider state** từ `given`.
- [ ] `MessageTestTarget` hoặc message target tương ứng Pact JVM version đã được cấu hình.
- [ ] JUnit 5 `@TestTemplate` và `verifyInteraction()` được thực thi.
- [ ] Method được verify gọi **factory/serializer production thật**, không chỉ trả JSON literal giống Pact.
- [ ] Return type đúng API provider target và định dạng thực mà consumer dùng.
- [ ] JSON field names, types, enum, nullability và matching rules bảo vệ nhu cầu consumer.
- [ ] Nếu metadata là bắt buộc, verifier trả và kiểm tra đúng metadata theo Pact version; không suy từ body bytes.
- [ ] Provider state chuẩn bị dữ liệu idempotent, cô lập, có cleanup và transaction visibility hợp lý.
- [ ] Không dùng ID/clock hoặc nguồn dữ liệu bất định ngoài ý muốn.
- [ ] Có kiểm thử riêng cho topic/key/headers, serialization transport, broker routing/delivery khi các yếu tố đó quan trọng.
- [ ] Khi lỗi, phân biệt lỗi test wiring, state setup và contract mismatch.
- [ ] Kết quả verification được publish theo producer version đúng và consumer versions liên quan.
- [ ] Quy trình CI/CD đánh giá bằng chứng tương thích theo phiên bản trước khi triển khai; không chỉ dựa vào dòng “BUILD SUCCESS”.

**Ghi nhớ:** Trong Pact messaging, **producer verification phải gọi mã tạo message thật** rồi so nội dung/metadata được hỗ trợ với hợp đồng consumer. `@PactVerifyProvider` nối **message description** với hàm sinh message, còn `@State` nối **given** với việc chuẩn bị dữ liệu. Dùng `MessageTestTarget` không đồng nghĩa đã phát bản ghi lên Kafka/RabbitMQ: muốn bảo vệ toàn bộ ranh giới giao tiếp, hãy kết hợp contract test, adapter/broker integration test và kết quả verification theo phiên bản trên Pact Broker/CI/CD.
