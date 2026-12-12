# Tạo thông điệp đầu ra bằng lời gọi phương thức

## 1. Bối cảnh: kiểm tra provider chủ động phát thông điệp

Không phải mọi tương tác giữa các service đều là HTTP request/response. Một service có thể nhận lệnh nghiệp vụ, cập nhật trạng thái rồi phát event lên message broker. Ví dụ:

1. `order-service` gửi yêu cầu xác nhận đơn hàng.
2. `inventory-service` kiểm tra và giữ hàng.
3. Khi giữ hàng thành công, `inventory-service` phát event `InventoryReserved`.
4. `fulfillment-service` nhận event và chuẩn bị giao hàng.

Trong luồng này, provider `inventory-service` tạo thông điệp đầu ra như một hệ quả của hành động nghiệp vụ. Contract test cần xác minh thông điệp được phát có đúng destination, headers và payload mà consumer mong đợi hay không.

Spring Cloud Contract (SCC) hỗ trợ mô tả message interactions bằng DSL. Với một số tình huống, provider test cần **gọi một phương thức để kích hoạt hành vi tạo message**, sau đó bắt và xác minh thông điệp được gửi. Đây là vai trò của `triggeredBy('methodName()')` kết hợp với `outputMessage`.

Bài này thuộc chương **Thông điệp với Spring** trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, cô lập dữ liệu, quản lý phiên bản hợp đồng và CI/CD. Phạm vi riêng của bài là tạo output message bằng lời gọi phương thức trong provider-side contract test.

Sau bài học, bạn có thể:

- Phân biệt kiểm tra message đầu vào với kiểm tra message đầu ra.
- Dùng `input { triggeredBy('...()') }` để chỉ định test hook kích hoạt producer.
- Mô tả message được phát bằng `outputMessage`.
- Viết phương thức trigger trong provider test base class.
- Kết nối trigger với code nghiệp vụ/publisher thực của Spring.
- Kiểm tra destination, headers, payload và thời điểm phát message.
- Chẩn đoán lỗi khi trigger không chạy hoặc message không được bắt.

## 2. Ý nghĩa của triggeredBy

Trong message contract, `triggeredBy` chỉ định **phương thức test sẽ gọi để kích hoạt hành vi tạo message**. Nó hữu ích khi provider không đợi một message đầu vào mà phát message sau khi một thao tác nội bộ hoặc hành động nghiệp vụ được gọi.

Một contract dạng khái niệm:

~~~groovy
Contract.make {
    description "Publishes an inventory event after reservation"

    label "inventory_reserved"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            eventType: 'InventoryReserved',
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Ý nghĩa:

1. SCC tạo provider-side test từ contract.
2. Test gọi phương thức `publishInventoryReserved()` được cung cấp bởi test base class.
3. Phương thức đó gọi code provider để phát message.
4. Cơ chế message verification của SCC thu message tại destination được khai báo.
5. Test so sánh message thực tế với `outputMessage`: destination, headers và body.

`triggeredBy` không phải tên event, topic hay queue. Nó là tên phương thức Java mà generated test gọi. `sentTo` mới mô tả nơi message được gửi tới.

## 3. Phân biệt triggeredBy với message input

SCC có thể mô tả cả hai hướng của message boundary:

| Kiểu contract | Ý nghĩa | DSL thường gặp |
|---|---|---|
| Provider nhận message | Test đưa message vào input destination để kiểm tra provider xử lý | `input { messageFrom(...); messageBody(...); ... }` |
| Provider phát message sau hành động | Test gọi phương thức kích hoạt producer rồi kiểm tra output | `input { triggeredBy('method()') }` và `outputMessage { ... }` |
| Provider phát message từ luồng nội bộ | Test hook gọi service/job/command; output được bắt tại destination | `triggeredBy(...)` kết hợp `outputMessage` |

Ví dụ:

~~~groovy
input {
    messageFrom('inventory-commands')
    messageBody([
        command: 'RESERVE',
        sku: 'SKU-42'
    ])
}
~~~

Đoạn trên mô tả một message được gửi **vào provider**. Trong khi đó:

~~~groovy
input {
    triggeredBy('publishInventoryReserved()')
}
outputMessage {
    sentTo('inventory-events')
    body([eventType: 'InventoryReserved'])
}
~~~

Đoạn sau mô tả test gọi phương thức để provider **phát message ra ngoài**.

Không đặt `messageFrom` và `triggeredBy` vào cùng một contract chỉ vì cả hai đều nằm trong block `input`. Chọn đúng mô hình tương tác cần kiểm tra. Một workflow phức tạp có thể cần nhiều contracts hoặc test chuyên biệt.

## 4. Cấu trúc message contract với output

Một output message contract thường có các thành phần:

| Thành phần | Vai trò |
|---|---|
| `description` | Mô tả tình huống nghiệp vụ |
| `label` | Định danh interaction/message trong một số workflow |
| `input { triggeredBy(...) }` | Kích hoạt hành vi phát message bằng method hook |
| `outputMessage` | Mô tả message mà provider phải gửi |
| `sentTo(...)` | Destination/channel/topic/queue logic mà verifier quan sát |
| `body(...)` | Payload được mong đợi |
| `headers { ... }` | Metadata của message như content type, event metadata |

Ví dụ tối thiểu:

~~~groovy
Contract.make {
    description "Emits a notification after an order is accepted"

    input {
        triggeredBy('emitOrderAccepted()')
    }

    outputMessage {
        sentTo('order-events')
        body([
            eventType: 'OrderAccepted',
            orderId: 'ORD-1042'
        ])
    }
}
~~~

Đây là ví dụ Groovy DSL cho provider message verification. Cú pháp chi tiết và message backend phụ thuộc phiên bản SCC cùng cấu hình Spring Integration, Spring Cloud Stream hoặc broker adapter của dự án.

## 5. Phương thức trigger nằm ở đâu?

Phương thức được chỉ ra bởi `triggeredBy` phải có sẵn trong **provider test base class** mà generated contract tests kế thừa hoặc sử dụng theo cấu hình SCC. Phương thức đó thường là một test hook công khai, không phải endpoint HTTP.

Ví dụ:

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryMessagingBase {

    @Autowired
    private InventoryEventPublisher publisher;

    public void publishInventoryReserved() {
        InventoryReserved event = new InventoryReserved(
            "R-42",
            "SKU-42",
            2
        );

        publisher.publish(event);
    }
}
~~~

Trong contract:

~~~groovy
input {
    triggeredBy('publishInventoryReserved()')
}
~~~

Tên phương thức phải khớp với method mà base class cung cấp. Giữ method đơn giản, xác định và có thể gọi lại trong test.

### Các yêu cầu thiết kế cho trigger method

- Được generated test truy cập theo cơ chế base class của SCC version đang dùng.
- Có chữ ký phù hợp với cách SCC gọi method; ví dụ phổ biến là method không tham số.
- Kích hoạt hành vi provider thật, không tự dựng một message giả rồi gửi thẳng vào test verifier.
- Chuẩn bị state/fixture cần thiết trước khi phát message.
- Không phụ thuộc dữ liệu production hoặc trạng thái còn sót từ test trước.
- Không thực hiện side effects ngoài phạm vi test.

Không dùng method private hoặc method nằm trong một bean mà generated test không thể gọi nếu SCC đang kỳ vọng hook trên base test class. Nếu signature có tham số hoặc trả về giá trị, hãy xác minh khả năng hỗ trợ trong version cụ thể; không mặc định mọi method Java đều hợp lệ.

## 6. Kết nối trigger với publisher của Spring

Ví dụ provider dùng Spring Cloud Stream `StreamBridge` để gửi event:

~~~java
public record InventoryReserved(
    String reservationId,
    String sku,
    int quantity
) {}

@Component
class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        streamBridge.send("inventoryEvents-out-0", event);
    }
}
~~~

Binding có thể ánh xạ đến destination:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory-events
          content-type: application/json
~~~

Phương thức test hook gọi publisher:

~~~java
public void publishInventoryReserved() {
    publisher.publish(new InventoryReserved(
        "R-42",
        "SKU-42",
        2
    ));
}
~~~

Trong contract:

~~~groovy
Contract.make {
    description "Publishes an inventory reservation event"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Tên binding `inventoryEvents-out-0` là tên binding của Spring Cloud Stream; `inventory-events` là destination được cấu hình. `sentTo` cần khớp với destination mà message verifier đang quan sát. Cách ánh xạ chính xác phụ thuộc binder, test configuration và SCC messaging integration.

Đây là ví dụ kiến trúc, không phải cấu hình chạy được cho mọi binder. Dự án cần cấu hình message verifier, test binder hoặc broker test tương ứng để message được gửi và thu đúng nơi.

## 7. Phương thức trigger nên gọi logic production nào?

Có thể thiết kế trigger theo một trong hai hướng:

**Gọi application service hoặc publisher abstraction trực tiếp** khi mục tiêu contract là xác minh event được phát sau một hành động nội bộ:

~~~java
public void publishInventoryReserved() {
    reservationService.reserve("SKU-42", 2);
}
~~~

Trong đó `reservationService.reserve(...)` chạy logic nghiệp vụ và phát event qua publisher thật.

**Gọi một public command/service method** nếu đó là entry point nghiệp vụ chính mà provider muốn bảo vệ:

~~~java
public void acceptOrder() {
    orderApplicationService.accept(
        new AcceptOrderCommand("ORD-1042")
    );
}
~~~

Không nên viết trigger như sau:

~~~java
public void publishInventoryReserved() {
    messageVerifier.send(
        "inventory-events",
        new InventoryReserved("R-42", "SKU-42", 2)
    );
}
~~~

Nếu test hook tự gửi message trực tiếp qua verifier, test chỉ chứng minh test code có thể gửi một payload. Nó bỏ qua provider implementation và không xác minh producer thực tế có phát event đúng hay không.

Một trigger tốt **kích hoạt code của ứng dụng**; message verifier chỉ quan sát và xác minh output.

## 8. outputMessage: destination, payload và headers

Output message không chỉ là JSON body. Consumer có thể phụ thuộc vào destination, event type, content type hoặc metadata.

Ví dụ:

~~~groovy
outputMessage {
    sentTo('inventory-events')
    body([
        eventType: 'InventoryReserved',
        reservationId: 'R-42',
        sku: 'SKU-42',
        quantity: 2
    ])
    headers {
        header('contentType', applicationJson())
        header('event-version', '1')
    }
}
~~~

Những điểm cần thống nhất:

- Destination phải đúng tên mà consumer subscription sử dụng.
- Payload schema phải đúng với consumer behavior.
- Content type phải cho phép consumer deserialize payload.
- Event version hoặc schema version chỉ nên có nếu là metadata được công bố.
- Correlation/trace headers phải theo convention của hệ thống.

Không đưa mọi header nội bộ của broker vào contract. Chỉ mô tả những header ở integration boundary mà consumer thực sự dựa vào.

## 9. Header của message khác HTTP header

Message headers là metadata của message envelope, không phải HTTP headers. Ví dụ:

~~~text
Message:
  payload:
    reservationId: R-42
    sku: SKU-42
  headers:
    contentType: application/json
    event-version: 1
    correlationId: corr-1009
~~~

Tùy binder, một số metadata có thể được thêm tự động hoặc chuyển đổi khi serialize. Contract nên kiểm tra các header có ý nghĩa với consumer và tránh khóa vào header kỹ thuật thay đổi theo broker.

Nếu consumer cần `correlationId`, provider phải gắn giá trị đó vào message. Nếu correlation ID chỉ do test binder sinh, đừng coi nó là behavior provider đã cam kết.

## 10. Payload dạng object và payload dạng text

Với JSON event, payload thường được mô tả dưới dạng object:

~~~groovy
body([
    eventType: 'InventoryReserved',
    sku: 'SKU-42',
    quantity: 2
])
~~~

Với text payload:

~~~groovy
body('inventory-reserved:SKU-42')
~~~

Chọn representation phù hợp với content type và serializer. Nếu producer gửi object nhưng binder serialize thành JSON bytes, verifier cần deserialize theo cấu hình tương ứng trước khi match.

Không so sánh chuỗi JSON thô nếu consumer chỉ phụ thuộc cấu trúc JSON. Ngược lại, nếu payload là raw text hoặc binary mà consumer đọc chính xác byte sequence, contract phải thể hiện đúng dạng dữ liệu đó.

## 11. Cô lập state trước mỗi lần trigger

Một trigger có thể gọi service cần dữ liệu ban đầu:

~~~java
public void publishInventoryReserved() {
    reservationService.reserve("SKU-42", 2);
}
~~~

Nếu database không có SKU-42, service có thể từ chối và không phát message. Vì vậy test base class hoặc setup method phải chuẩn bị provider state:

~~~java
@BeforeEach
void resetFixture() {
    inventoryFixture.reset();
    inventoryFixture.createSku("SKU-42", 5);
}
~~~

Hoặc nếu SCC workflow gọi trigger mà không dùng lifecycle setup như dự kiến, hãy đặt fixture setup ở hook được test framework hỗ trợ và bảo đảm nó chạy trước trigger.

Nguyên tắc:

1. Tạo dữ liệu tối thiểu cho scenario.
2. Reset state trước mỗi generated test.
3. Không phụ thuộc thứ tự contract execution.
4. Không dùng chung mutable data giữa các tests song song.
5. Xác nhận trigger tạo đúng kết quả nghiệp vụ trước khi kiểm tra message.

Provider state không phải output message. State là điều kiện đầu vào của provider test; output message là behavior cần xác minh.

## 12. Thông điệp bất đồng bộ và thời gian chờ

Một publisher có thể gửi message bất đồng bộ. Trigger method có thể trả về trước khi message đến destination:

~~~text
Generated test
  -> call publishInventoryReserved()
      -> application service
          -> async publisher
              -> broker/binder
                  -> output destination
  -> verifier waits for message
  -> compare payload and headers
~~~

Nếu verifier bắt đầu chờ trước khi message được gửi, hoặc chờ quá ngắn, test có thể timeout dù provider cuối cùng vẫn phát message.

Các điểm cần kiểm tra:

- Trigger có thực sự được gọi không?
- Publisher có ném exception hay trả trạng thái thất bại không?
- Binder/test broker đã sẵn sàng chưa?
- Verifier đang lắng nghe đúng destination không?
- Polling timeout có đủ cho môi trường CI không?
- Có message cũ trong queue làm test nhận nhầm không?

Không tăng timeout vô hạn để che race condition. Trước hết hãy kiểm tra readiness, destination, fixture và cơ chế ack/consume.

## 13. Ví dụ hoàn chỉnh: reservation event

### 13.1. Event model

~~~java
public record InventoryReserved(
    String reservationId,
    String sku,
    int quantity
) {}
~~~

### 13.2. Publisher

~~~java
@Component
public class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    public InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        boolean sent = streamBridge.send(
            "inventoryEvents-out-0",
            event
        );
        if (!sent) {
            throw new IllegalStateException(
                "Could not publish InventoryReserved"
            );
        }
    }
}
~~~

### 13.3. Application service

~~~java
@Service
public class ReservationService {

    private final InventoryRepository inventoryRepository;
    private final InventoryEventPublisher eventPublisher;

    public ReservationService(
            InventoryRepository inventoryRepository,
            InventoryEventPublisher eventPublisher
    ) {
        this.inventoryRepository = inventoryRepository;
        this.eventPublisher = eventPublisher;
    }

    public void reserve(String sku, int quantity) {
        Inventory item = inventoryRepository.findBySku(sku)
            .orElseThrow();

        item.reserve(quantity);
        inventoryRepository.save(item);

        eventPublisher.publish(new InventoryReserved(
            "R-42",
            sku,
            quantity
        ));
    }
}
~~~

### 13.4. Provider test base class

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryMessagingBase {

    @Autowired
    private ReservationService reservationService;

    @Autowired
    private InventoryFixture inventoryFixture;

    @BeforeEach
    void prepareInventory() {
        inventoryFixture.reset();
        inventoryFixture.createSku("SKU-42", 5);
    }

    public void publishInventoryReserved() {
        reservationService.reserve("SKU-42", 2);
    }
}
~~~

### 13.5. Contract

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Publishes InventoryReserved after reserving stock"

    label "inventory_reserved"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Các lớp trên minh họa quan hệ giữa DSL, test hook và application code. Project thực tế cần cấu hình plugin, message verifier, binder/test broker, binding destination, serialization và base class theo SCC/Spring Cloud Stream versions đang dùng.

## 14. Những gì generated provider test phải chứng minh

Một provider-side message contract test có ý nghĩa cần xác minh:

1. Method trigger tồn tại và được gọi.
2. Trigger thực sự chạy provider code cần kiểm tra.
3. Provider state cho scenario được chuẩn bị.
4. Producer gửi message đến destination đúng.
5. Message payload khớp expectation.
6. Headers quan trọng khớp expectation.
7. Message được phát trong thời gian verifier cho phép.

Một test chỉ gọi trigger mà không kiểm tra message output chưa phải contract verification đầy đủ.

Tương tự, một test chỉ gửi payload trực tiếp vào test channel không chứng minh application producer hoạt động.

## 15. label và sentTo có vai trò khác nhau

Trong một số SCC messaging workflows, `label` là định danh của message interaction hoặc được dùng trong consumer-side message testing; `sentTo` mô tả destination mà provider gửi message.

Ví dụ:

~~~groovy
Contract.make {
    label 'inventory_reserved'
    input {
        triggeredBy('publishInventoryReserved()')
    }
    outputMessage {
        sentTo('inventory-events')
        body([
            eventType: 'InventoryReserved',
            sku: 'SKU-42'
        ])
    }
}
~~~

Không đặt label bằng tên method rồi cho rằng verifier tự biết destination. Một giá trị có thể dùng cùng chuỗi nhưng chúng là hai khái niệm riêng.

## 16. Nhiều output messages từ một hành động

Một nghiệp vụ có thể phát nhiều event. Ví dụ reserve stock có thể phát:

- `InventoryReserved`
- `ReservationAuditRecorded`

Nếu consumer phụ thuộc cả hai message, cần mô tả từng output theo khả năng DSL/version và xác định thứ tự/chính sách nhận nếu thứ tự có ý nghĩa.

Không nên giả định một `outputMessage` tự chứng minh mọi event được phát. Nếu workflow cần nhiều message, kiểm tra cú pháp SCC cho nhiều output hoặc tách contracts/test scenarios để mỗi behavior có assertion rõ.

Khi thứ tự message không phải cam kết của API, tránh tạo contract phụ thuộc thứ tự chỉ vì broker test binder tình cờ trả message theo thứ tự gửi.

## 17. Trigger method và transaction boundary

Một phương thức service có thể gửi message trước hoặc sau khi transaction commit. Điều này ảnh hưởng tính đúng đắn:

~~~text
reserve stock
  -> update database
  -> commit transaction
  -> publish event
~~~

Hoặc:

~~~text
reserve stock
  -> publish event
  -> transaction commit
~~~

Nếu publish trước commit nhưng transaction sau đó rollback, consumer có thể nhận event cho trạng thái chưa tồn tại. Contract test chỉ kiểm tra message shape không tự chứng minh transaction/outbox semantics.

Với event quan trọng, cân nhắc outbox pattern hoặc transaction-aware publishing và viết test bổ sung cho failure/rollback. Trigger nên đi qua đúng application entry point để không bỏ qua transaction boundary của production.

## 18. Không đặt logic nghiệp vụ trong test hook

Một trigger như:

~~~java
public void publishInventoryReserved() {
    publisher.publish(new InventoryReserved("R-42", "SKU-42", 2));
}
~~~

có thể hữu ích khi contract chỉ kiểm tra publisher serialization ở ranh giới rất hẹp. Nhưng nếu mục tiêu là xác minh quy trình reservation, trigger phải gọi application service:

~~~java
public void publishInventoryReserved() {
    reservationService.reserve("SKU-42", 2);
}
~~~

Chọn entry point đúng với behavior cần bảo vệ:

| Mục tiêu | Trigger nên gọi |
|---|---|
| Kiểm tra mapping/serialization của publisher | Publisher abstraction |
| Kiểm tra event sau thao tác nghiệp vụ | Application service/use case |
| Kiểm tra event do scheduled job phát | Job method hoặc entry point có thể gọi an toàn trong test |
| Kiểm tra event sau khi nhận command | Command handler/service tương ứng |

Không sao chép business rules vào trigger. Test hook chỉ chuẩn bị scenario và gọi code cần kiểm tra.

## 19. Message headers và matching

Consumer thường không cần match mọi header. Hãy chọn header có ý nghĩa:

~~~groovy
outputMessage {
    sentTo('inventory-events')
    body([
        eventType: 'InventoryReserved',
        sku: 'SKU-42',
        quantity: 2
    ])
    headers {
        header('contentType', applicationJson())
        header('event-version', '1')
    }
}
~~~

Các header có thể bao gồm:

- Content type/serialization format.
- Event type hoặc schema version.
- Correlation ID.
- Tenant hoặc routing key nếu là phần contract công khai.

Tránh match timestamp, broker offset, delivery tag, partition hoặc metadata do broker tự cấp nếu consumer không phụ thuộc vào chúng. Các giá trị đó có thể thay đổi giữa các lần chạy và làm test không ổn định.

## 20. Provider state và method trigger phối hợp ra sao?

`triggeredBy` trả lời câu hỏi **làm thế nào kích hoạt hành động**. Provider state/fixture trả lời câu hỏi **hệ thống cần ở trạng thái nào trước hành động**.

Ví dụ:

~~~text
Given:
  SKU-42 tồn tại, stock = 5

Trigger:
  publishInventoryReserved()

Expected output:
  InventoryReserved(SKU-42, quantity = 2)
~~~

Nếu stock chỉ còn 1, application có thể từ chối reserve và không phát message. Đó là một scenario khác:

~~~text
Given:
  SKU-42 tồn tại, stock = 1

Trigger:
  attemptReservationExceedsStock()

Expected:
  không phát InventoryReserved
  hoặc phát ReservationRejected nếu đó là behavior đã công bố
~~~

Không dùng cùng một trigger với fixture không xác định rồi kỳ vọng output ổn định. Dữ liệu đầu vào của test phải đủ để dự đoán message.

## 21. Kiểm tra không phát message khi điều kiện không đạt

Đôi khi behavior quan trọng là **không phát event** khi nghiệp vụ thất bại. Đây là negative behavior và cần test rõ.

| Provider state | Trigger | Expected behavior |
|---|---|---|
| Đủ tồn kho | Reserve 2 units | Phát `InventoryReserved` |
| Không đủ tồn kho | Reserve 5 units | Không phát `InventoryReserved` |
| SKU không tồn tại | Reserve SKU | Trả lỗi/không phát event theo policy |

Việc xác minh “không có message” phụ thuộc khả năng verifier và cách kiểm soát queue. Cần bảo đảm queue được drain/reset trước test và timeout đủ hợp lý; nếu không, message cũ có thể khiến test negative fail giả.

Không kết luận contract hỗ trợ negative message assertion chỉ từ việc có `outputMessage` cho positive case. Kiểm tra khả năng của SCC version hoặc dùng test tích hợp bổ sung.

## 22. Cấu hình test binder và message verifier

Trong môi trường test, có thể dùng binder/test infrastructure thay broker thật. Mục tiêu là bắt message từ output destination mà không phụ thuộc dịch vụ bên ngoài.

Các thành phần thường cần:

- SCC messaging test support và `@AutoConfigureMessageVerifier` khi phù hợp.
- Spring Cloud Stream test binder hoặc message channel test configuration.
- Binding name ánh xạ đến destination contract.
- Serialization/content type tương ứng.
- Queue/topic test được cô lập theo test context.

Không mặc định chỉ thêm annotation là mọi destination tự được cấu hình. Với binder khác nhau, property, binding name và cách capture message khác nhau. Đọc cấu hình build và integration test của chính ứng dụng trước khi kết luận.

### Phân biệt binding name với destination

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory-events
~~~

- `inventoryEvents-out-0`: binding name trong ứng dụng.
- `inventory-events`: destination logic trên messaging system.

Contract thường cần mô tả destination mà verifier quan sát. Nếu đặt nhầm binding name vào `sentTo`, test có thể không nhận được output dù producer đã gửi đúng destination.

## 23. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Generated test báo không tìm thấy trigger method | Tên method sai hoặc base class không được cấu hình | So `triggeredBy` với method public trong base class |
| Trigger chạy nhưng không có message | Publisher không được gọi, fixture không đạt điều kiện | Kiểm log/service flow và repository state |
| Message gửi sai destination | Binding name/destination mapping không khớp | Kiểm `sentTo` và Stream binding |
| Verifier timeout | Async publish, binder chưa sẵn sàng hoặc queue sai | Kiểm readiness, destination và timeout |
| Payload có field thừa/thiếu | DTO/serializer khác contract | Kiểm event model và JSON serialization |
| Number thành string | Content conversion hoặc serializer config | Kiểm message payload type/content type |
| Header thiếu | Publisher không set metadata | Kiểm message builder/binding headers |
| Test nhận message cũ | Queue dùng chung, không reset | Cô lập destination và drain fixture |
| Test pass khi gọi publisher trực tiếp nhưng app không phát event | Test hook bỏ qua application service | Gọi entry point production đúng scope |
| Chỉ fail trên CI | Broker/test binder readiness hoặc timing | Kiểm startup health, parallelism và logs |
| Event phát trước commit | Transaction/publishing order | Kiểm transaction boundary/outbox behavior |
| Contract không được generate | DSL/parser/plugin version hoặc source path sai | Kiểm plugin và contract discovery |

### Trình tự điều tra

1. Xác nhận SCC plugin đã nhận contract.
2. Đọc generated provider test để biết trigger method được gọi ở đâu.
3. Xác nhận base test class và Spring context được khởi tạo.
4. Đặt breakpoint/log tại trigger và application service.
5. Kiểm publisher có được gọi và có lỗi không.
6. Kiểm binding name, destination và test binder.
7. Xem message thực tế cùng headers/payload.
8. So sánh với contract và xác định mismatch chính xác.

Không sửa payload expected để làm test xanh trước khi xác định message thực tế có đúng business contract không.

## 24. Tích hợp CI/CD

Provider pipeline cho message contract có thể đi theo luồng:

~~~mermaid
flowchart TD
    A["Checkout provider + message contracts"] --> B["Generate provider verification tests"]
    B --> C["Start Spring context + test binder"]
    C --> D["Prepare provider state"]
    D --> E["Invoke triggeredBy method"]
    E --> F["Capture output message"]
    F --> G["Verify destination, headers, payload"]
    G --> H{"Contract verification PASS?"}
    H -->|Không| I["Fail build và lưu report"]
    H -->|Có| J["Package/publish stub artifacts nếu workflow yêu cầu"]
    J --> K["Consumer CI dùng version artifact đã pin"]
~~~

Pipeline cần lưu:

- Provider commit/build version.
- Contract source revision.
- SCC plugin/dependency versions.
- Test binder hoặc broker configuration.
- Generated test reports.
- Destination và interaction được xác minh.
- Kết quả publish stub artifact nếu có.

Không publish stubs trước khi provider verification bắt buộc đã pass. Consumer test với stub chỉ xác nhận client tương thích với artifact mô phỏng, không chứng minh provider implementation hiện tại đã phát message đúng.

## 25. Khác biệt với Pact message verification

Pact cũng hỗ trợ message contracts và có workflow consumer/provider riêng. Nhưng cú pháp `triggeredBy` trong Spring Cloud Contract Groovy DSL không phải cú pháp Pact.

| Khía cạnh | Spring Cloud Contract | Pact |
|---|---|---|
| Mô tả provider output | `outputMessage` trong SCC DSL | Message Pact theo consumer SDK |
| Kích hoạt provider output test | `triggeredBy('method()')` có thể gọi method trên base class | Provider message verification dùng provider message handler/verification setup của Pact SDK |
| Test artifact | Generated tests và stub mappings/artifacts | Pact JSON và verification results |
| Registry/distribution | Maven/artifact repository và Stub Runner theo workflow SCC | Pact Broker |
| Provider evidence | Generated provider test reports | Provider verification result publish lên Broker |

Nếu một boundary dùng Pact, không chuyển nguyên `triggeredBy('...')` sang Pact test. Hãy dùng API message verification của Pact SDK đang cài.

## 26. Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách làm tốt hơn |
|---|---|---|
| Trigger gửi message thẳng vào verifier | Bỏ qua producer implementation | Gọi application service/publisher thật |
| Trigger method chứa business rules | Test hook trở thành implementation thứ hai | Chỉ chuẩn bị scenario và gọi production code |
| Trigger method phụ thuộc database không reset | Test phụ thuộc thứ tự | Fixture độc lập cho mỗi contract |
| `sentTo` dùng binding name khi verifier cần destination | Test nghe sai nơi | Xác nhận binding-to-destination mapping |
| Match mọi broker headers | Test dễ fail do metadata kỹ thuật | Chỉ contract hóa headers consumer cần |
| Tăng timeout quá lớn để chữa race | Che lỗi readiness hoặc async design | Kiểm binder, queue và polling |
| Không kiểm transaction boundary | Event có thể phát cho dữ liệu rollback | Test transaction/outbox behavior |
| Dùng test binder nhưng production dùng broker khác mà không có integration coverage | Bỏ sót khác biệt serializer/transport | Bổ sung broker integration test phù hợp |
| Coi consumer stub test là provider verification | Không kiểm implementation thật | Chạy generated provider tests |

## 27. Bài tập thực hành: phát OrderAccepted

**Bối cảnh:** `order-service` là Spring Boot provider. Khi một đơn hàng được chấp nhận, ứng dụng phát event `OrderAccepted` đến destination `order-events`.

Event dự kiến:

~~~json
{
  "eventType": "OrderAccepted",
  "orderId": "ORD-1042",
  "customerId": "CUS-9",
  "totalAmount": 125000,
  "currency": "VND"
}
~~~

### Yêu cầu

1. Viết SCC contract có `input { triggeredBy('acceptOrder()') }`.
2. Khai báo `outputMessage` gửi tới `order-events`.
3. Đặt headers `contentType` là JSON và event version theo convention của service.
4. Viết provider test base class có method `acceptOrder()`.
5. Method phải gọi application service xử lý đơn hàng, không gửi message trực tiếp bằng test verifier.
6. Chuẩn bị fixture cho đơn hàng ORD-1042 trước khi trigger.
7. Giải thích cách message verifier bắt output.
8. Nêu cách phân biệt binding name và destination.
9. Nếu generated test timeout, liệt kê các bước điều tra.
10. Nếu order validation fail, mô tả output contract riêng hoặc behavior không phát event.

### Khung contract tham khảo

~~~groovy
Contract.make {
    description "Publishes OrderAccepted after accepting an order"

    input {
        triggeredBy('acceptOrder()')
    }

    outputMessage {
        sentTo('order-events')
        body([
            eventType: 'OrderAccepted',
            orderId: 'ORD-1042',
            customerId: 'CUS-9',
            totalAmount: 125000,
            currency: 'VND'
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Đây là skeleton DSL. Cần cấu hình đúng base class, message verifier và binder theo phiên bản SCC/Spring Cloud Stream của dự án.

### Khung provider test base class

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingBase {

    @Autowired
    OrderApplicationService orderApplicationService;

    @Autowired
    OrderFixture orderFixture;

    @BeforeEach
    void prepare() {
        orderFixture.reset();
        orderFixture.createAcceptedCandidate("ORD-1042");
    }

    public void acceptOrder() {
        orderApplicationService.accept("ORD-1042");
    }
}
~~~

Đây là khung minh họa, cần bổ sung các type, imports, bean và test profile thực tế. `acceptOrder()` là hook; `orderApplicationService.accept(...)` mới là behavior provider cần xác minh.

## 28. Checklist trước khi dùng method trigger

- [ ] Contract mô tả output message của provider, không nhầm với inbound message.
- [ ] `triggeredBy('method()')` trỏ tới đúng method hook.
- [ ] Method hook nằm trong base test class được generated tests sử dụng.
- [ ] Chữ ký method phù hợp cơ chế invocation của SCC version.
- [ ] Hook gọi application service/publisher thực sự cần kiểm tra.
- [ ] Provider state/fixture được chuẩn bị trước trigger.
- [ ] Mỗi test có dữ liệu độc lập và có thể chạy lại.
- [ ] `sentTo` khớp destination verifier quan sát.
- [ ] Binding name được phân biệt với destination.
- [ ] Payload, content type và các message headers quan trọng được mô tả.
- [ ] Async publishing có readiness/polling timeout hợp lý.
- [ ] Queue/destination được cô lập, không nhận message cũ.
- [ ] Transaction boundary và outbox semantics được xem xét nếu cần.
- [ ] Generated provider tests chạy trên implementation thật.
- [ ] Consumer stub tests không bị nhầm thành provider verification.
- [ ] CI lưu report và chỉ publish stubs sau gate phù hợp.
- [ ] Không đưa credentials hoặc dữ liệu nhạy cảm vào event contract.

## 29. Tổng kết

**Tạo thông điệp đầu ra bằng lời gọi phương thức** là một cách kiểm tra provider message behavior trong Spring Cloud Contract khi output được phát sau một hành động nội bộ hoặc nghiệp vụ. Contract dùng `input { triggeredBy('methodName()') }` để chỉ định test hook cần gọi, còn `outputMessage` mô tả destination, payload và headers mà provider phải phát.

Phương thức trigger nên nằm trong provider test base class và gọi application service hoặc publisher abstraction thật. Generated provider test cần chuẩn bị fixture, gọi hook, bắt message từ destination và xác minh nội dung. Việc gửi message trực tiếp từ test hook sẽ bỏ qua behavior của provider và làm mất giá trị của contract test.

Khi triển khai với Java/Spring, hãy phân biệt binding name với destination, cô lập state, xử lý async timing, xác nhận message verifier/binder tương thích với phiên bản SCC và kiểm tra transaction boundary khi event gắn với dữ liệu đã commit. Kết hợp generated provider tests với consumer tests dùng stubs và gate CI/CD giúp event contract trở thành bằng chứng tích hợp có thể truy vết.
