# Xác minh ứng dụng nhận thông điệp và phát phản hồi

## 1. Một message flow có hai chiều cần được bảo vệ

Trong ứng dụng Java/Spring, một service có thể nhận command hoặc event từ broker, xử lý nghiệp vụ, rồi phát một message phản hồi lên một destination khác. Ví dụ dịch vụ kho nhận yêu cầu giữ hàng và phát kết quả giữ hàng thành công hoặc thất bại. Consumer gửi yêu cầu không gọi trực tiếp method Java của provider; hai ứng dụng trao đổi bằng payload, header, destination và cơ chế vận chuyển bất đồng bộ.

Một test chỉ kiểm tra handler trả về một object Java chưa chứng minh được:

- Ứng dụng nhận đúng message từ binding/queue đã công bố.
- Payload được deserialize đúng schema và content type.
- Header định tuyến hoặc tương quan được giữ nguyên.
- Logic nghiệp vụ phát đúng loại phản hồi và đúng destination.
- Message phản hồi có payload/header mà consumer tiếp theo hiểu được.
- Lỗi xử lý không tạo phản hồi sai, phát trùng hoặc mất message.

**Contract testing cho messaging phải bảo vệ cả message đầu vào mà ứng dụng tiêu thụ và message đầu ra mà ứng dụng phát ra.** Với Spring Cloud Contract (SCC), ta có thể mô tả message bằng DSL và sinh kiểm thử ở phía provider/consumer. Với Spring Cloud Stream Test Binder hoặc Spring Integration test channels, ta có thể kiểm tra luồng nhận → xử lý → phát phản hồi ngay trong application context mà không cần broker thật.

Bài này thuộc chương **Thông điệp với Spring** trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Module thực hành tự động hóa contract testing bằng Java/Spring với Pact, Pact Broker và Spring Cloud Contract; nội dung messaging tập trung vào message boundary, dữ liệu cô lập, version hợp đồng và CI/CD.

Ví dụ xuyên suốt:

- `inventory-service` nhận command `ReserveStock` để giữ số lượng hàng.
- Message vào binding `reserveStock-in-0`.
- Service kiểm tra và giữ hàng.
- Message phản hồi đi ra binding `reserveStock-out-0`.
- `checkout-service` dùng `correlationId` để nối phản hồi với yêu cầu ban đầu.

Sau bài này, bạn có thể:

1. Phân biệt command, event và message reply.
2. Thiết kế input/output message contract có payload và header rõ ràng.
3. Viết Spring Cloud Stream function nhận message và phát message phản hồi.
4. Kiểm tra luồng bằng Test Binder và phân biệt test in-process với kiểm tra broker thật.
5. Dùng SCC DSL để mô tả message input/output và sinh verification.
6. Kiểm tra correlation, idempotency, lỗi, retry và dead-letter behavior.
7. Giữ contract và kết quả verification gắn với version ứng dụng trong CI/CD.

## 2. Phân biệt command, event và reply

Ba loại message có ý nghĩa khác nhau:

| Loại | Ý nghĩa | Ví dụ | Bên nhận thường làm gì? |
|---|---|---|---|
| Command | Yêu cầu một hành động | `ReserveStock` | Thực hiện hoặc từ chối thao tác |
| Event | Thông báo điều đã xảy ra | `StockReserved` | Cập nhật projection hoặc kích hoạt workflow |
| Reply | Kết quả trả về cho một request cụ thể | `ReserveStockResult` | Ghép với request qua correlation ID và xử lý tiếp |

Một reply có thể là event được gửi lên destination riêng. Điểm phân biệt quan trọng là semantics: command yêu cầu hành động, event thông báo sự kiện đã xảy ra, reply trả kết quả của một lần yêu cầu.

Ví dụ payload command:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "quantity": 2
}
```

Phản hồi thành công:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "reserved": true,
  "reason": null
}
```

Phản hồi không đủ hàng:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "reserved": false,
  "reason": "INSUFFICIENT_STOCK"
}
```

Consumer cần biết liệu `reserved` là boolean, `reason` có thể null hay vắng mặt, và `requestId` có được phản hồi nguyên vẹn hay không. Đừng để các quy tắc này chỉ tồn tại trong comment hoặc DTO Java.

## 3. Xác định message contract ở cả hai phía

Một interaction messaging có thể được xem từ hai vai trò:

- **Consumer contract cho input:** inventory service tiêu thụ message nào, payload/header nào cần được chấp nhận.
- **Provider contract cho output:** inventory service phát message reply nào sau khi xử lý input.

Hai hợp đồng này có liên quan nhưng không nhất thiết là một file duy nhất. Cùng một service có thể vừa là consumer của command channel, vừa là producer của reply channel. Khi thay đổi schema input, cần đánh giá producer của command. Khi thay đổi schema reply, cần đánh giá consumer của reply.

| Ranh giới | Participant đang được kiểm tra | Cam kết |
|---|---|---|
| Command vào inventory | inventory-service là consumer | Destination, content type, payload, header và hành vi xử lý |
| Reply ra khỏi inventory | inventory-service là producer | Destination, payload phản hồi, header và correlation |
| Reply vào checkout | checkout-service là consumer | Có thể deserialize và xử lý kết quả thành công/thất bại |

Ví dụ header cần thống nhất:

| Header | Mục đích | Quy tắc gợi ý |
|---|---|---|
| `contentType` | Xác định cách đọc payload | `application/json` |
| `correlationId` | Liên kết reply với request | Giữ nguyên qua luồng xử lý |
| `messageId` | Định danh một message cụ thể | Duy nhất theo quy tắc producer |
| `schemaVersion` | Chọn schema/compatibility policy | Version rõ ràng, có quy tắc nâng cấp |
| `replyTo` | Destination trả lời nếu dùng dynamic reply | Chỉ chấp nhận destination được phép |
| `traceparent` | Theo dõi distributed trace | Propagate theo tracing policy |

Không phải header nào cũng cần thành contract. Hãy ràng buộc những header mà consumer, router, broker hoặc observability pipeline thực sự phụ thuộc. Không exact-match một trace ID hay timestamp động nếu consumer không cần giá trị cụ thể.

## 4. Thiết kế message envelope ổn định

Trong hệ thống thực, payload nghiệp vụ và metadata vận chuyển thường cần được phân biệt. Ví dụ message có payload `ReserveStock` và header `correlationId`. Một số hệ thống đặt metadata vào envelope JSON; một số dùng broker headers. Chọn một quy ước và ghi rõ trong contract.

Ví dụ Java record cho payload:

```java
public record ReserveStock(
        String requestId,
        String orderId,
        String productId,
        int quantity
) {}

public record ReserveStockResult(
        String requestId,
        String orderId,
        String productId,
        boolean reserved,
        String reason
) {}
```

Các bất biến đầu vào:

- `requestId` không rỗng và dùng để nhận diện lần yêu cầu.
- `orderId` và `productId` không rỗng.
- `quantity` phải lớn hơn 0.
- `correlationId` ở message header phải được truyền sang reply nếu đó là quy ước của hệ thống.

Các bất biến đầu ra:

- `requestId` tương ứng với command đã xử lý.
- `reserved` phản ánh kết quả nghiệp vụ.
- Khi `reserved=true`, `reason` có thể null hoặc không xuất hiện theo schema đã thống nhất.
- Khi `reserved=false`, `reason` chứa mã lỗi máy đọc được nếu consumer cần phân nhánh.

Không để một service dùng `reason=""`, service khác dùng `reason=null`, còn service thứ ba bỏ field mà không có quyết định schema. Missing, null và chuỗi rỗng có thể mang semantics khác nhau.

## 5. Xây dựng Spring Cloud Stream function nhận và phát message

Spring Cloud Stream cho phép khai báo một function nhận message và trả message. Framework liên kết input/output bindings với broker hoặc binder test. Ví dụ:

```java
package com.example.inventory;

import java.util.function.Function;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.util.MimeTypeUtils;

@Configuration
public class ReservationFunctions {

    @Bean
    Function<Message<ReserveStock>,
             Message<ReserveStockResult>> reserveStock(
            ReservationService service) {

        return input -> {
            ReserveStock command = input.getPayload();
            ReserveStockResult result = service.reserve(command);

            return MessageBuilder.withPayload(result)
                    .setHeader(
                            "correlationId",
                            input.getHeaders().get("correlationId"))
                    .setHeader(
                            "contentType",
                            MimeTypeUtils.APPLICATION_JSON)
                    .build();
        };
    }
}
```

Với function tên `reserveStock`, Spring Cloud Stream thường tạo binding names theo quy ước:

- `reserveStock-in-0`: message đầu vào.
- `reserveStock-out-0`: message đầu ra.

Tên binding thực tế có thể được tùy chỉnh trong cấu hình ứng dụng. Contract và test phải dùng đúng binding name đã cấu hình; đừng giả định destination broker luôn trùng với tên function.

### Service xử lý nghiệp vụ

```java
@Service
public class ReservationService {

    public ReserveStockResult reserve(ReserveStock command) {
        if (command.quantity() <= 0) {
            return new ReserveStockResult(
                    command.requestId(),
                    command.orderId(),
                    command.productId(),
                    false,
                    "INVALID_QUANTITY");
        }

        boolean available = "sku-42".equals(command.productId())
                && command.quantity() <= 5;

        return new ReserveStockResult(
                command.requestId(),
                command.orderId(),
                command.productId(),
                available,
                available ? null : "INSUFFICIENT_STOCK");
    }
}
```

Logic này dùng dữ liệu cố định cho ví dụ. Trong ứng dụng thật, service kiểm tra kho, ghi reservation và bảo đảm thao tác được bảo vệ trước xử lý lặp. Không đưa logic truy cập database, broker hoặc HTTP vào function adapter nếu có thể tách thành service.

### Cấu hình function definition

Ví dụ cấu hình:

```yaml
spring:
  cloud:
    function:
      definition: reserveStock
    stream:
      bindings:
        reserveStock-in-0:
          destination: inventory.reserve
          content-type: application/json
        reserveStock-out-0:
          destination: inventory.reservation-results
          content-type: application/json
```

Trong production, binder sẽ ánh xạ destination tới RabbitMQ, Kafka hoặc nền tảng tương ứng. Destination và binding name là hai khái niệm liên quan nhưng khác nhau: function binding là điểm nối trong ứng dụng, destination là nơi broker định tuyến message.

## 6. Kiểm tra luồng nhận → xử lý → phản hồi bằng Test Binder

Spring Cloud Stream Test Binder cho phép kiểm tra function trong application context mà không cần khởi động broker thật. Đây là cách nhanh để xác minh:

1. Message được gửi vào đúng input binding.
2. Payload được chuyển đổi thành kiểu Java mà function nhận.
3. Service xử lý và function phát message reply.
4. Reply có payload/header đúng như kỳ vọng.

Test dependency cần tương thích với Spring Cloud Stream version của dự án. Test có thể import cấu hình binder:

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.stream.binder.test.InputDestination;
import org.springframework.cloud.stream.binder.test.OutputDestination;
import org.springframework.cloud.stream.binder.test.TestChannelBinderConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageHeaders;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.util.MimeTypeUtils;

@SpringBootTest
@Import(TestChannelBinderConfiguration.class)
class ReservationFunctionTest {

    @Autowired
    InputDestination input;

    @Autowired
    OutputDestination output;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void receivesCommandAndEmitsCorrelatedReply() throws Exception {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        byte[] payload = objectMapper.writeValueAsBytes(command);
        Message<byte[]> message = MessageBuilder
                .withPayload(payload)
                .setHeader(
                        MessageHeaders.CONTENT_TYPE,
                        MimeTypeUtils.APPLICATION_JSON)
                .setHeader("correlationId", "corr-204")
                .build();

        input.send(message, "reserveStock-in-0");

        Message<byte[]> reply = output.receive(
                1000, "reserveStock-out-0");

        assertThat(reply).isNotNull();
        assertThat(reply.getHeaders().get("correlationId"))
                .isEqualTo("corr-204");

        ReserveStockResult result = objectMapper.readValue(
                reply.getPayload(), ReserveStockResult.class);

        assertThat(result.requestId()).isEqualTo("req-204");
        assertThat(result.reserved()).isTrue();
    }
}
```

Đây là ví dụ minh họa Test Binder API; import, cấu hình binding và kiểu payload cần khớp phiên bản Spring Cloud Stream đang dùng. Nếu binder test tự chuyển đổi payload thành object thay vì byte array, điều chỉnh assertion theo payload type thực tế. Điều quan trọng là test đi qua binding abstraction và kiểm tra message được phát ra, không gọi trực tiếp function method rồi assert object trả về.

### Test nhánh từ chối

Thêm test gửi quantity vượt mức hoặc product không tồn tại. Kết quả phải là reply với `reserved=false` và reason code đã công bố:

```java
assertThat(result.reserved()).isFalse();
assertThat(result.reason()).isEqualTo("INSUFFICIENT_STOCK");
```

Đừng chỉ kiểm tra "có message output". Consumer cần biết output message có ý nghĩa gì và có thể phân nhánh đúng khi reservation thất bại.

## 7. Dùng Spring Cloud Contract DSL để bảo vệ message đầu ra

Với SCC messaging contract ở phía producer, contract thường xác định một hành động kích hoạt và message được gửi ra. Ví dụ file:

```text
src/test/resources/contracts/messaging/reservation_result.groovy
```

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "A reserve command produces a correlated reservation result"
    label "reservation_result"

    input {
        triggeredBy("sendReserveStockCommand()")
    }

    outputMessage {
        sentTo("reserveStock-out-0")
        headers {
            header("contentType", applicationJson())
            header("correlationId", "corr-204")
        }
        body(
            requestId: "req-204",
            orderId: "order-42",
            productId: "sku-42",
            reserved: true,
            reason: null
        )
    }
}
```

Ý nghĩa:

- `triggeredBy` gọi một phương thức trong base class để gửi command vào ứng dụng.
- `sentTo` xác định destination/binding nơi verifier chờ reply.
- `headers` bảo vệ content type và correlation ID mà consumer cần.
- `body` mô tả payload kết quả cần phát.

Tên destination phải khớp cách binder/test verifier được cấu hình. Nếu tên logical output channel trong contract khác binding name thực tế, test có thể không nhận message dù function đã chạy.

### Base class kích hoạt message đầu vào

Ví dụ định hướng cho SCC message verification với Spring Cloud Stream Test Binder:

```java
@SpringBootTest
@Import(TestChannelBinderConfiguration.class)
@AutoConfigureMessageVerifier
public abstract class MessagingContractBase {

    @Autowired
    InputDestination input;

    @Autowired
    ObjectMapper objectMapper;

    public void sendReserveStockCommand() throws Exception {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        Message<byte[]> message = MessageBuilder
                .withPayload(objectMapper.writeValueAsBytes(command))
                .setHeader(
                        MessageHeaders.CONTENT_TYPE,
                        MimeTypeUtils.APPLICATION_JSON)
                .setHeader("correlationId", "corr-204")
                .build();

        input.send(message, "reserveStock-in-0");
    }
}
```

Đây là mẫu cấu hình để giải thích vai trò của trigger: generated test gọi `sendReserveStockCommand()`; message verifier quan sát output và so sánh với contract. Các annotation và wiring message verifier phụ thuộc phiên bản SCC, binder và test framework. Nếu project dùng Spring Integration hoặc Rabbit binder trực tiếp, base class cần cung cấp verifier tương ứng.

Không giả định `@AutoConfigureMessageVerifier` tự động cấu hình đúng mọi binder. Hãy theo đúng integration module/version trong dự án và xác nhận generated test thực sự gửi message vào binding, nhận message từ output, rồi mới coi verification là bằng chứng.

## 8. Contract cho message đầu vào của ứng dụng

Khi `inventory-service` là consumer của command, cần mô tả message mà nó phải nhận. Một SCC consumer-side messaging contract có thể biểu diễn nguồn message, payload và headers:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Inventory accepts a reserve stock command"
    label "reserve_stock_command"

    input {
        messageFrom("reserveStock-in-0")
        messageBody([
            requestId: "req-204",
            orderId: "order-42",
            productId: "sku-42",
            quantity: 2
        ])
        messageHeaders {
            header("contentType", applicationJson())
            header("correlationId", "corr-204")
        }
    }
}
```

Contract này bảo vệ input shape mà consumer chấp nhận. Trong cấu hình consumer verification, test infrastructure phải đưa message vào input destination và quan sát tác động của handler. Với ứng dụng có output reply, output contract ở phần trước bảo vệ message mà ứng dụng phát.

**Không nhầm input contract và output contract:**

| Contract | Câu hỏi được trả lời | Bên phụ thuộc |
|---|---|---|
| `reserve_stock_command` | Ứng dụng nhận loại command nào? | Producer của command và inventory consumer |
| `reservation_result` | Sau khi xử lý, ứng dụng phát reply nào? | Inventory producer và checkout consumer |

Khi consumer yêu cầu thêm field, producer của command cần phối hợp cập nhật input contract. Khi reply thay đổi, checkout consumer cần review output contract. Việc một service có cả hai vai trò không làm hai schema tự động tương thích.

### Ràng buộc kiểu và dữ liệu động

`requestId` hoặc `correlationId` trong production thường là giá trị động. Contract có thể dùng matcher để yêu cầu chúng là chuỗi theo pattern, thay vì exact-match một ID ví dụ. Tuy nhiên, test phải chứng minh reply **giữ đúng correlation ID của input**; chỉ kiểm tra "correlationId là string" chưa đủ.

Có thể kiểm tra quan hệ đó trong integration test:

```java
assertThat(reply.getHeaders().get("correlationId"))
        .isEqualTo(sentCorrelationId);
```

Đây là một invariant giữa hai message trong cùng flow. Nếu contract DSL không diễn tả trực tiếp quan hệ động đó theo cách dự án cần, giữ invariant ở một integration test rõ tên và vẫn duy trì input/output contracts riêng.

## 9. Correlation ID: ghép đúng reply với request

Message broker có thể xử lý nhiều request đồng thời. Không thể dựa vào thứ tự nhận và phát message để biết reply thuộc về command nào. `correlationId` hoặc một request ID ổn định giúp consumer ghép cặp.

Ví dụ:

```text
Command A: correlationId = corr-A
Command B: correlationId = corr-B

Reply B arrives first: correlationId = corr-B
Reply A arrives later: correlationId = corr-A
```

Consumer cần tìm đúng request pending theo correlation ID, không gán reply đầu tiên cho request đầu tiên gửi đi.

Quy tắc nên công bố:

1. Ai tạo correlation ID: upstream gateway hay service nhận command.
2. Header nào mang correlation ID: broker header, payload field hay cả hai.
3. Service trung gian có phải giữ nguyên giá trị không.
4. Reply lỗi có giữ correlation ID không.
5. Thời hạn giữ pending request và hành vi khi không nhận reply.
6. Cách xử lý reply trùng hoặc reply đến sau timeout.

Không đưa correlation ID production cố định vào contract như một giá trị bắt buộc cho mọi message. Dùng giá trị mẫu để minh họa schema, matcher để kiểm tra kiểu/pattern và integration test để xác minh quan hệ giữa input và output.

## 10. Phản hồi thành công, nghiệp vụ từ chối và lỗi kỹ thuật

Không phải mọi tình huống đều nên phát cùng một reply với field `success=false` mà không có semantics rõ ràng. Phân biệt:

| Tình huống | Ví dụ reply | Xử lý gợi ý |
|---|---|---|
| Giữ hàng thành công | `reserved=true` | Checkout tiếp tục workflow |
| Không đủ hàng | `reserved=false, reason=INSUFFICIENT_STOCK` | Dừng hoặc chọn phương án khác; thường không retry ngay |
| Dữ liệu command không hợp lệ | `reserved=false, reason=INVALID_QUANTITY` hoặc reject theo schema policy | Sửa request; không retry nguyên trạng |
| Lỗi tạm thời khi truy cập database | Có thể không phát business reply ngay; broker retry theo policy | Retry có giới hạn, giữ idempotency |
| Message không thể deserialize | Reject/quarantine/dead-letter | Điều tra schema hoặc producer lỗi |
| Xử lý đã commit nhưng ACK bị mất | Có thể nhận lại command | Deduplicate để không giữ hàng hai lần |

Một reply nghiệp vụ từ chối là kết quả hợp lệ của command. Một exception kỹ thuật không nhất thiết phải biến thành reply nghiệp vụ; nếu làm vậy, consumer có thể tưởng thao tác đã được quyết định dứt khoát trong khi service chưa xử lý xong.

Contract cần mô tả các outcome mà consumer sử dụng. Error handling của broker (retry, nack, dead-letter) cần thêm integration/operational tests vì nó phụ thuộc binder và cấu hình vận chuyển.

## 11. Retry, acknowledgement và idempotency

Message delivery thường là at-least-once trong nhiều cấu hình broker. Một consumer có thể nhận cùng command nhiều lần nếu xử lý xong nhưng ACK thất bại hoặc kết nối bị ngắt trước khi broker ghi nhận ACK.

Vì vậy, không nên viết contract chỉ có một message thành công rồi giả định service sẽ chỉ nhận một lần.

### Idempotency bằng request ID

Ví dụ service lưu kết quả theo `requestId`:

```java
public ReserveStockResult reserve(ReserveStock command) {
    return reservationRepository
            .findResult(command.requestId())
            .orElseGet(() -> reserveAndStore(command));
}
```

Đây là pseudocode: thao tác kiểm tra và ghi kết quả phải được bảo vệ transaction/unique constraint phù hợp để hai message trùng đến đồng thời không tạo hai reservation.

Test cần xác minh:

- Gửi cùng command hai lần không tạo hai lần giữ hàng.
- Reply lặp có cùng semantics hoặc được consumer deduplicate.
- Cùng request ID nhưng payload khác phải bị xử lý theo chính sách rõ ràng, không âm thầm ghi đè.
- Retry không làm mất correlation.

### Acknowledgement không phải reply

ACK là tín hiệu vận chuyển/broker rằng message đã được nhận hoặc xử lý theo semantics binder. Reply là message nghiệp vụ gửi cho consumer. Một message có thể được ACK sau khi đã commit nghiệp vụ, trong khi reply được phát tới destination khác.

Không dùng việc nhận được reply làm giả định duy nhất về ACK, hoặc ngược lại. Nếu ứng dụng phát reply rồi crash trước khi commit/ACK, consumer có thể nhận reply trong khi command được xử lý lại. Cần cân nhắc transaction/outbox/inbox pattern theo yêu cầu độ tin cậy.

## 12. Cô lập dữ liệu và test environment

Một test messaging đáng tin cần cô lập cả payload lẫn trạng thái nghiệp vụ:

- Dùng ID riêng cho mỗi test hoặc reset repository trước interaction.
- Không phụ thuộc message còn tồn từ lần chạy trước trong broker.
- Dùng Test Binder/embedded broker có lifecycle test rõ.
- Không chia sẻ queue/destination giữa pipeline chạy song song nếu có nguy cơ tiêu thụ chéo.
- Reset consumer offsets hoặc queue khi môi trường test cần điều đó.
- Dùng clock giả lập cho timestamp/expiry.
- Dùng correlation ID cố định trong fixture test nhưng không dùng làm giá trị production.
- Không dùng credentials hoặc broker production.

Nếu một test nhận nhầm reply từ test khác, assertion có thể xanh sai hoặc fail không ổn định. Hãy dùng destination riêng, test context riêng hoặc correlation ID để lọc đúng message.

### Test Binder và broker thật kiểm tra những gì?

| Loại test | Kiểm tra tốt | Không tự chứng minh |
|---|---|---|
| Unit test service | Quy tắc giữ hàng, validate và outcome | Serialization, binding, broker |
| Spring Cloud Stream Test Binder | Input/output binding trong app, conversion, function flow | Network, broker ACL, partition, consumer group thật |
| Spring Integration channel test | Routing và handler trong application context | Broker delivery/ack semantics |
| Embedded/Testcontainer broker | Serialization qua binder, routing, ack/retry, destination thực | Hành vi production cluster hoàn toàn giống |
| Contract verification | Message shape và behavior được contract mô tả | Mọi failure mode của broker và toàn bộ workflow nghiệp vụ |

Một chiến lược tốt dùng test rẻ cho feedback nhanh và một số integration tests với broker tương ứng để kiểm tra cấu hình vận chuyển có ý nghĩa. Đừng tuyên bố Test Binder đã kiểm tra RabbitMQ/Kafka khi nó chỉ mô phỏng binding trong process.

## 13. Ghép generated provider test với message verifier

Trong SCC messaging verification, provider contract có thể yêu cầu một trigger và xác minh message được phát ra. Base class cung cấp phương thức trigger; message verifier được cấu hình để nhận message từ destination được contract khai báo.

Ví dụ output contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "A successful reservation emits a reply"
    label "reservation_reply"

    input {
        triggeredBy("sendReserveStockCommand()")
    }

    outputMessage {
        sentTo("reserveStock-out-0")
        headers {
            header("contentType", applicationJson())
            header("correlationId", "corr-204")
        }
        body(
            requestId: "req-204",
            orderId: "order-42",
            productId: "sku-42",
            reserved: true,
            reason: null
        )
    }
}
```

Base class có thể được cấu hình theo mô hình:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class ReservationMessageBase {

    @Autowired
    InputDestination input;

    @Autowired
    ObjectMapper objectMapper;

    public void sendReserveStockCommand() throws Exception {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        Message<byte[]> message = MessageBuilder
                .withPayload(objectMapper.writeValueAsBytes(command))
                .setHeader(
                        MessageHeaders.CONTENT_TYPE,
                        MimeTypeUtils.APPLICATION_JSON)
                .setHeader("correlationId", "corr-204")
                .build();

        input.send(message, "reserveStock-in-0");
    }
}
```

Generated test sẽ gọi trigger method, sau đó message verifier chờ message trên destination `reserveStock-out-0` và so sánh header/body với contract. Base class chịu trách nhiệm đưa input vào ứng dụng; DSL định nghĩa output phải quan sát được.

Đây là mẫu kiến trúc; project phải có SCC messaging verifier integration tương thích với binder đang dùng. `@AutoConfigureMessageVerifier` không thay thế cấu hình binding hoặc test dependencies. Nếu test infrastructure không kết nối output destination, generated test có thể timeout hoặc không nhận message. Hãy xác minh một message thực sự được nhận trước khi diễn giải kết quả mismatch.

### Generated output test khác gì Test Binder integration test?

- Test Binder test tự gửi input, nhận output và assert trực tiếp trong mã test.
- SCC generated test lấy expectation từ DSL; test method/trigger và message verifier thực hiện verification theo contract.
- Cả hai có thể cùng dùng binder test trong process.
- Một broker integration test riêng mới kiểm tra được routing/ack/network semantics của binder thực.

Giữ test binder integration test như kiểm tra kỹ thuật của function nếu cần; tránh sao chép toàn bộ contract assertion vào test tay mà không có lý do.

## 14. Pact cho asynchronous message contract

Pact cũng hỗ trợ kiểm thử message-based interaction. Với asynchronous message contract, consumer mô tả cấu trúc message mà nó cần nhận; provider cung cấp message mẫu thông qua message provider verification. Cách này phù hợp với event/reply được phát qua broker nhưng không cần giả lập một HTTP request-response đồng bộ.

Ví dụ message mà `checkout-service` cần:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "reserved": true,
  "reason": null
}
```

Consumer Pact message test nên xác minh consumer parser/handler xử lý payload đó và header cần thiết. Provider message test phải lấy message từ logic producer thật hoặc adapter được thiết kế để tạo message; không chỉ hard-code payload trong test rồi tuyên bố service đã phát đúng.

Khi sử dụng Pact Broker:

1. Consumer publish message Pact với consumer version.
2. Provider message verification xác minh payload do provider tạo ra.
3. Provider publish verification result gắn với provider version.
4. Release pipeline chọn các consumer/provider versions liên quan.
5. Dùng compatibility policy phù hợp trước deployment.

Pact asynchronous message contract và SCC messaging DSL có thể bổ trợ nhau, nhưng artifacts và verification records của hai công cụ không tự động thay thế lẫn nhau. Một SCC generated test PASS không phải Pact Broker verification result nếu chưa có Pact verification và publish.

## 15. Correlation, ordering và nhiều message

Một command có thể tạo nhiều output: ví dụ một reply cho caller và một event thông báo kho đã thay đổi. Khi đó contract cần chỉ ra:

- Destination nào nhận reply, destination nào nhận event.
- Payload nào liên kết trực tiếp với request.
- Message nào có thể được phát trước/sau.
- Có đảm bảo thứ tự hay không.
- Consumer xử lý duplicate hoặc event đến trễ thế nào.

Ví dụ:

```text
reserveStock-in-0
      |
      v
inventory-service
      |
      +----> reserveStock-out-0
      |       ReservationResult (correlationId=corr-204)
      |
      +----> stockEvents-out-0
              StockReserved (eventId=evt-981)
```

Không giả định hai output được gửi nguyên tử chỉ vì chúng được phát trong cùng một function. Nếu reply phát thành công nhưng event thất bại, hệ thống có thể ở trạng thái không nhất quán. Với yêu cầu đảm bảo publish cùng transaction nghiệp vụ, cân nhắc transactional outbox và test tính bền vững của event.

Contract kiểm tra schema và header từng output; integration tests kiểm tra số lượng/thứ tự hoặc transaction behavior khi những yếu tố đó là cam kết thật.

### Correlation không thay thế idempotency

Correlation ID ghép reply với request. Idempotency key/request ID ngăn xử lý trùng. Một message có thể có cả hai:

| Giá trị | Vai trò |
|---|---|
| `correlationId` | Nối các message trong một workflow |
| `requestId` / idempotency key | Nhận diện một yêu cầu logic để tránh xử lý lặp |
| `messageId` | Nhận diện một lần phát message cụ thể |
| `eventId` | Nhận diện sự kiện đã xảy ra |

Không dùng cùng một ID cho mọi mục đích nếu semantics khác nhau. Nếu một command retry tạo message mới, messageId có thể đổi nhưng requestId vẫn giữ nguyên; contract và test cần phản ánh quy tắc đó.

## 16. CI/CD: kiểm tra cả input lẫn output contract

Một pipeline có thể gồm:

```text
Commit
  -> Unit tests for reservation rules
  -> Consumer/input message contract verification
  -> Provider/output message contract generation
  -> Test Binder message flow tests
  -> Broker integration tests where required
  -> Publish versioned contracts/stubs/evidence
  -> Compatibility checks for active consumer versions
  -> Deploy exact tested artifact
```

Các gate nên xác nhận:

| Gate | Bằng chứng |
|---|---|
| Input contract discovery | Command schema/headers được phát hiện |
| Output contract generation | Reply contract tạo provider test |
| Trigger execution | Generated test thật sự đưa command vào ứng dụng |
| Output verification | Reply xuất hiện trên đúng destination với body/header đúng |
| Correlation | Reply giữ đúng correlation ID theo quy tắc |
| Negative path | Từ chối nghiệp vụ có reply/error semantics đúng |
| Retry/idempotency | Duplicate không tạo side effect ngoài ý muốn |
| Broker integration | Binder, routing, ack/retry/DLQ đúng cấu hình khi cần |
| Versioning | Contract và verification gắn với application build bất biến |
| Release gate | Không triển khai nếu consumer versions đang hoạt động chưa tương thích |

Nếu dùng Pact Broker, publish consumer Pact và provider verification result theo đúng participant/version. `can-i-deploy` kiểm tra matrix version/environment; không dùng kết quả SCC/Test Binder thay thế. Nếu dùng SCC stubs, publish artifact có version rõ ràng và consumer pin version đã kiểm tra.

Không bỏ qua lỗi do thiếu output message bằng cách tăng timeout vô hạn. Timeout là bằng chứng rằng message không đến trong khoảng thời gian test chờ; hãy điều tra trigger, binding, handler, conversion và destination.

## 17. Triệu chứng thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Input được gửi nhưng không có reply | Function definition/binding name sai | Kiểm tra `spring.cloud.function.definition` và input binding |
| Test nhận message trên output cũ | Binding/destination trỏ sai | Xác nhận output binding name và destination |
| Payload bị deserialize sai | Content type hoặc converter không khớp | Kiểm tra header contentType và JSON raw |
| Reply có body đúng nhưng correlation mất | Function không propagate header | Assert correlation trên output message |
| Test pass khi gọi function trực tiếp nhưng binder test fail | Chưa kiểm tra binding/conversion | Gửi message qua InputDestination |
| Test Binder xanh nhưng Rabbit/Kafka không nhận | Test Binder không kiểm tra broker thật | Chạy integration test với binder/broker tương ứng |
| Có hai reply cho một command | Retry/duplicate hoặc side effect không idempotent | Kiểm tra delivery semantics và request ID |
| Reply không theo thứ tự gửi | Broker/partition/concurrency không đảm bảo ordering | Chỉ yêu cầu ordering khi có key/partition policy rõ |
| SCC generated test timeout | Trigger không phát input hoặc verifier nghe sai destination | Kiểm tra trigger, binding và message verifier setup |
| Contract không được phát hiện | Sai thư mục DSL hoặc cấu hình plugin | Kiểm tra contract discovery và generated test sources |
| Consumer không đọc được reply mới | Breaking schema/header change | Verify consumer contracts còn deployed/released |
| Error message bị retry vô hạn | Nhầm business rejection với lỗi kỹ thuật | Tách reply nghiệp vụ khỏi retry/nack policy |

Khi debug, ghi lại destination, message ID, correlation ID, content type, schema version và trạng thái xử lý. Không ghi access token hoặc dữ liệu cá nhân nhạy cảm vào log message.

## 18. Bài thực hành: xác minh một command và một reply

Trên hai ứng dụng `inventory-service` và `checkout-service`:

1. Tạo `ReserveStock` và `ReserveStockResult` với payload/schema như bài.
2. Tạo Spring Cloud Stream function `reserveStock` nhận `Message<ReserveStock>` và phát `Message<ReserveStockResult>`.
3. Cấu hình input/output binding và content type JSON.
4. Dùng Test Binder gửi command có `correlationId` cố định.
5. Nhận reply từ output destination và xác minh payload, content type, correlation ID.
6. Gửi command quantity hợp lệ và xác nhận `reserved=true`.
7. Gửi command không đủ hàng và xác nhận `reserved=false` cùng reason code.
8. Viết SCC consumer-side input contract cho `reserveStock-in-0`.
9. Viết SCC provider-side output contract với trigger gửi command và `sentTo` output binding.
10. Chạy generated message verification và kiểm tra test report có interaction thực thi.
11. Cố tình đổi header correlation hoặc field `reserved` để chứng minh test phát hiện mismatch.
12. Thử gửi lại cùng request ID để kiểm tra idempotency.
13. Nếu dùng RabbitMQ/Kafka, chạy thêm một integration test với binder/broker tương ứng để xác minh routing và delivery semantics.
14. Gắn contract/stub/verification với version ứng dụng trước khi publish.

### Ma trận kết quả

| Scenario | Input | Reply mong đợi | Test cần chạy |
|---|---|---|---|
| Giữ hàng thành công | sku-42, quantity 2 | reserved=true | Input/output contract + Test Binder |
| Không đủ hàng | sku-42, quantity vượt mức | reserved=false, INSUFFICIENT_STOCK | Negative-path contract |
| Quantity không hợp lệ | quantity 0 | reserved=false, INVALID_QUANTITY | Validation test |
| Correlation | corr-204 | Reply giữ corr-204 | Header propagation test |
| Duplicate | Cùng requestId gửi hai lần | Không tạo hai reservation | Idempotency integration test |
| Output binding sai | Input hợp lệ | Không có reply ở destination mong đợi | Contract verification phải FAIL/timeout |

Chỉ ghi PASS sau khi test thực sự chạy trên đúng function/binding. Việc gọi service method trực tiếp không chứng minh message listener/binding đã nhận và phát message.

## 19. Checklist và câu hỏi tự đánh giá

- [ ] Input message contract mô tả destination, payload và header cần thiết.
- [ ] Output/reply contract mô tả destination, payload và header consumer cần.
- [ ] Content type và schema version có quy ước rõ.
- [ ] Correlation ID được giữ và kiểm tra giữa request/reply.
- [ ] Test đi qua binding abstraction, không chỉ gọi function method.
- [ ] Có test success và business rejection.
- [ ] Fixture được cô lập và không phụ thuộc thứ tự.
- [ ] Retry, ACK, duplicate và idempotency được phân biệt.
- [ ] Test Binder không bị nhầm là broker integration test.
- [ ] SCC generated message tests thực sự chạy và verify đúng destination.
- [ ] Pact/SCC evidence được quản lý đúng workflow và version.
- [ ] CI/CD kiểm tra consumer versions liên quan trước khi phát hành.

Câu hỏi tự đánh giá:

1. Khác biệt giữa command, event và reply là gì?
2. Vì sao một service nhận command và phát reply cần bảo vệ hai message boundary?
3. Correlation ID có vai trò gì và khác idempotency key thế nào?
4. Test Binder xác minh được gì, và không xác minh được gì về RabbitMQ/Kafka?
5. Vì sao ACK không đồng nghĩa với reply nghiệp vụ?
6. Khi nào nên phát reply từ chối, khi nào nên retry hoặc dead-letter?
7. Làm sao giữ generated message tests gắn với SCC DSL thay vì assertion viết tay?

**Điểm cốt lõi:** một message flow chỉ được kiểm chứng khi ứng dụng nhận đúng command, xử lý nó theo trạng thái có thể tái lập và phát reply đúng destination với payload/header mà consumer cần. Kết hợp message contracts, Spring Test Binder, provider verification và integration tests cho broker giúp bảo vệ cả hai chiều giao tiếp, đồng thời giữ correlation, idempotency và versioning rõ ràng khi các service triển khai độc lập.
