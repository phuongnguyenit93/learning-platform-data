# Tích hợp Spring Integration theo nhu cầu ứng dụng

## 1. Spring Integration giải quyết loại bài toán nào?

Một ứng dụng Spring có thể phải nhận dữ liệu từ HTTP, file, message broker hoặc một hệ thống cũ; sau đó kiểm tra, chuyển đổi, định tuyến, gọi nghiệp vụ và phát kết quả sang một nơi khác. Nếu toàn bộ luồng được viết thành một method lớn, code thường gắn chặt với giao thức đầu vào, logic xử lý và cách gửi đầu ra. Khi thêm một nguồn dữ liệu hoặc một bước xử lý, nhóm phải sửa nhiều thành phần cùng lúc.

**Spring Integration** là framework tích hợp của hệ sinh thái Spring, cung cấp các thành phần và Enterprise Integration Patterns (EIP) để xây dựng luồng message theo từng bước. Message có payload và headers; các channel nối các endpoint; adapter kết nối hệ thống bên ngoài; gateway biểu diễn lời gọi request/reply; router, filter, transformer, splitter và aggregator giúp tách trách nhiệm trong flow.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, trọng tâm vẫn là kiểm thử hợp đồng cho ứng dụng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Spring Integration bổ sung một bối cảnh messaging thường gặp: contract ở ranh giới message có thể đi qua nhiều bước nội bộ trước khi service phát reply hoặc event. Kiểm thử cần xác định đúng ranh giới bên ngoài và không nhầm một test channel nội bộ với bằng chứng tương thích broker/consumer.

Ví dụ xuyên suốt:

- `checkout-service` nhận command `ReserveStock`.
- Luồng kiểm tra dữ liệu, chuyển đổi thành lệnh nội bộ và gọi `ReservationService`.
- Kết quả được chuyển thành `ReserveStockResult`.
- Reply được phát ra channel kết quả; trong môi trường thực, adapter/gateway có thể gửi reply đến broker hoặc hệ thống gọi.

Sau bài này, bạn có thể:

1. Nhận biết khi nào Spring Integration có ích và khi nào một function/service đơn giản là đủ.
2. Phân biệt Message, MessageChannel, endpoint, adapter và gateway.
3. Chọn EIP phù hợp: filter, transformer, router, splitter, aggregator, service activator.
4. Xây flow bằng Java DSL và kết nối với Spring application.
5. Kiểm tra luồng bằng channel test mà không phụ thuộc broker thật.
6. Xác định contract cần bảo vệ ở input/output boundary và liên kết với SCC/Pact.
7. Cô lập state, xử lý lỗi, retry, idempotency và theo dõi flow trong CI/CD.

## 2. Chọn đúng công cụ: Spring Messaging, Spring Integration hay Spring Cloud Stream?

Ba thành phần thường xuất hiện cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Vai trò chính | Khi nào dùng? |
|---|---|---|
| Spring Messaging | Abstraction cơ bản cho Message, headers, MessageChannel và handler | Khi ứng dụng cần biểu diễn và chuyển message |
| Spring Integration | Framework EIP với channels, endpoints, adapters, gateways và DSL | Khi cần ghép nhiều bước, giao thức hoặc hệ thống vào một flow |
| Spring Cloud Stream | Abstraction cho ứng dụng event-driven kết nối broker qua binder | Khi service cần publish/consume message với Kafka, RabbitMQ hoặc binder khác |

Spring Integration có thể kết nối với broker thông qua channel adapters và cũng có thể phối hợp với Spring Cloud Stream. Không cần thêm cả hai chỉ vì ứng dụng có message.

Một quy tắc chọn thực tế:

- Một handler đơn giản nhận message, gọi service và trả reply: có thể dùng Spring Cloud Stream function hoặc listener trực tiếp.
- Một luồng cần chuyển đổi payload, lọc, định tuyến, kết hợp nhiều nguồn và gọi nhiều adapter: Spring Integration thường phù hợp.
- Một service chỉ cần publish event đơn giản qua binder: Spring Cloud Stream có thể đủ.
- Một ứng dụng tích hợp nhiều giao thức như file, HTTP, mail, broker và hệ thống legacy: Spring Integration giúp tổ chức các adapter/flow.

**Không chọn framework theo số lượng tính năng.** Chọn theo số ranh giới tích hợp, độ phức tạp của routing/transformation, khả năng quan sát và yêu cầu vận hành mà ứng dụng thực sự có.

## 3. Message gồm payload và headers

Trong Spring Messaging, message là một đơn vị dữ liệu có payload và metadata:

```java
Message<ReserveStock> message = MessageBuilder
        .withPayload(new ReserveStock(
                "req-204", "order-42", "sku-42", 2))
        .setHeader("correlationId", "corr-204")
        .setHeader("schemaVersion", "1")
        .build();
```

Payload thường chứa dữ liệu nghiệp vụ; headers mang metadata vận chuyển hoặc điều khiển:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Payload | `ReserveStock` | Nội dung command cần xử lý |
| `contentType` | `application/json` | Hướng dẫn chuyển đổi payload |
| `correlationId` | `corr-204` | Ghép request với reply |
| `messageId` | UUID | Định danh message cụ thể |
| `schemaVersion` | `1` | Phiên bản schema nếu hệ thống quy ước |
| `replyChannel` | Channel object | Nơi gửi reply trong flow nội bộ |
| `errorChannel` | Channel object/name | Nơi nhận lỗi theo cấu hình |

Headers không phải chỗ để nhét mọi dữ liệu nghiệp vụ. Ví dụ `quantity` thuộc payload; `correlationId` thuộc metadata. Nếu consumer phụ thuộc vào một header, header đó cần được xem là một phần của message contract và được kiểm tra như payload.

### Message immutable và header propagation

Message trong Spring được thiết kế như một cấu trúc bất biến. Khi cần đổi payload hoặc header, tạo message mới qua builder/transformer. Một endpoint có thể giữ lại một số header từ message đầu vào khi phát reply, nhưng không nên giả định mọi header đều tự động được truyền qua mọi adapter hoặc protocol boundary.

Hãy quyết định rõ:

- Header nào phải được giữ nguyên như correlation ID.
- Header nào do framework sinh và không nên được consumer phụ thuộc.
- Header nào cần ánh xạ sang broker property hoặc HTTP header.
- Header nào phải loại bỏ vì chứa thông tin nội bộ/nhạy cảm.

## 4. MessageChannel: đường nối giữa các bước

Channel tách người gửi khỏi người nhận. Sender gửi message đến channel; endpoint nhận message từ channel và thực hiện công việc. Hai phía không cần biết class cụ thể của nhau.

Các channel thường dùng:

| Channel | Đặc điểm | Trường hợp phù hợp |
|---|---|---|
| DirectChannel | Gọi handler đồng bộ trong luồng gửi | Flow đơn giản cần xử lý ngay |
| QueueChannel | Lưu message trong hàng đợi nội bộ, receiver poll | Tách thời điểm gửi và nhận trong process |
| PublishSubscribeChannel | Phát message cho nhiều subscriber | Nhiều nhánh cùng cần một event |
| ExecutorChannel | Gửi xử lý qua executor | Tách thread và xử lý bất đồng bộ có kiểm soát |

Tên channel và destination broker không nhất thiết giống nhau. Channel có thể chỉ tồn tại trong application context; adapter mới nối channel đó với queue/topic/file system bên ngoài.

Ví dụ sơ đồ:

```mermaid
flowchart LR
    A[Inbound adapter] --> B[ordersIn]
    B --> C[Validate]
    C --> D[Transform]
    D --> E[Route]
    E --> F[Reservation service]
    F --> G[reservationResults]
    G --> H[Outbound adapter]
```

Khi test nội bộ, có thể thay adapter bằng channel test. Khi test contract, phải kiểm tra payload/header ở đúng boundary mà consumer hoặc hệ thống bên ngoài nhìn thấy.

## 5. Các endpoint và Enterprise Integration Patterns

Spring Integration cung cấp nhiều endpoint, mỗi loại giải quyết một phần trách nhiệm:

| Pattern/endpoint | Chức năng | Ví dụ sử dụng |
|---|---|---|
| Channel adapter | Kết nối nguồn/đích bên ngoài với message channel | Đọc file, nhận message từ broker, gửi email |
| Messaging gateway | Cung cấp interface kiểu Java cho luồng message | Gọi flow request/reply |
| Service activator | Gọi service hoặc method nghiệp vụ | Giữ hàng, tính phí |
| Transformer | Chuyển payload/format | CSV row thành command |
| Filter | Chỉ cho message thỏa điều kiện đi tiếp | Loại message thiếu ID |
| Router | Chọn channel đích dựa trên nội dung/header | Chọn nhánh hàng lạnh/hàng thường |
| Splitter | Tách một message thành nhiều message | Một order thành các line item |
| Aggregator | Gom nhiều message thành một kết quả | Gom kết quả kiểm tra nhiều mặt hàng |
| Bridge | Nối hai channel hoặc chuyển tiếp message | Tách flow thành module |
| Enricher | Bổ sung header/payload metadata | Thêm tenant hoặc correlation context |
| Resequencer | Sắp xếp message theo sequence | Xử lý các phần đến không đúng thứ tự |

Không cần đưa tất cả pattern vào một flow. Chỉ dùng pattern khi có yêu cầu rõ ràng; thêm router hoặc aggregator không cần thiết có thể làm khó theo dõi và kiểm thử.

### Ví dụ chọn pattern theo yêu cầu

- Chỉ đổi định dạng JSON sang command Java: transformer.
- Loại message thiếu `requestId`: filter hoặc validation handler.
- Chọn service xử lý theo `warehouseId`: router.
- Một order chứa nhiều item cần xử lý độc lập: splitter.
- Chỉ phát reply sau khi có đủ kết quả từ nhiều warehouse: aggregator.
- Cho code Java gọi flow và nhận kết quả đồng bộ: gateway.
- Nhận dữ liệu từ một broker/topic: inbound channel adapter hoặc binder.

## 6. Xây một IntegrationFlow bằng Java DSL

Giả sử flow nhận `ReserveStock`, gọi service và phát `ReserveStockResult`. Có thể khai báo các channel:

```java
package com.example.checkout;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;

@Configuration
public class ReservationChannels {
    @Bean
    MessageChannel reserveRequests() {
        return new DirectChannel();
    }

    @Bean
    PollableChannel reservationResults() {
        return new QueueChannel();
    }
}
```

Định nghĩa flow:

```java
package com.example.checkout;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;

@Configuration
public class ReservationFlowConfiguration {

    @Bean
    IntegrationFlow reservationFlow(ReservationService service) {
        return IntegrationFlow
                .from("reserveRequests")
                .transform(ReserveStock.class, service::reserve)
                .channel("reservationResults")
                .get();
    }
}
```

Ở đây:

1. `from("reserveRequests")` bắt đầu flow từ input channel.
2. `transform` gọi service và chuyển command thành result payload.
3. `channel("reservationResults")` gửi message đã xử lý đến output channel.
4. `get()` hoàn tất khai báo flow.

Ví dụ giả định class `ReserveStock` và `ReservationResult` có sẵn, và `ReservationService.reserve` trả về `ReservationResult`. Các overload Java DSL có thể thay đổi đôi chút theo Spring Integration version; hãy dùng API tương ứng với dependency được chọn.

### Tách logic nghiệp vụ khỏi flow

```java
@Service
public class ReservationService {

    public ReservationResult reserve(ReserveStock command) {
        if (command.quantity() <= 0) {
            return new ReservationResult(
                    command.requestId(),
                    false,
                    "INVALID_QUANTITY");
        }

        boolean available =
                "sku-42".equals(command.productId())
                && command.quantity() <= 5;

        return new ReservationResult(
                command.requestId(),
                available,
                available ? null : "INSUFFICIENT_STOCK");
    }
}
```

Flow điều phối message; service xử lý nghiệp vụ. Tách hai phần giúp unit test service độc lập và integration test flow tập trung vào mapping, channel, headers và thứ tự endpoint.

## 7. Thêm validation, filter và transformer theo nhu cầu

Không nên để message thiếu trường bắt buộc đi sâu vào business service. Một flow có thể validate trước:

```java
@Bean
IntegrationFlow validatedReservationFlow(
        ReservationService service,
        MessageChannel reservationResults) {

    return IntegrationFlow.from("reserveRequests")
            .<ReserveStock>filter(
                    command -> command.requestId() != null
                            && !command.requestId().isBlank()
                            && command.quantity() > 0)
            .transform(ReserveStock.class, service::reserve)
            .channel(reservationResults)
            .get();
}
```

Ví dụ trên minh họa filter loại message không hợp lệ; nếu chỉ filter mà không có discard channel hoặc error response, message bị loại có thể khó quan sát. Trong ứng dụng thực tế, chọn rõ một trong các hành vi:

- Reject và đưa vào error flow.
- Gửi validation failure reply.
- Gửi tới quarantine/dead-letter destination.
- Ghi metric/log có correlation ID và lý do loại.

### Transformer

Transformer chỉ chuyển biểu diễn dữ liệu, không nên chứa toàn bộ nghiệp vụ. Ví dụ chuyển message từ payload transport sang command nội bộ:

```java
public record ReserveStockMessage(
        String requestId,
        String orderId,
        String productId,
        Integer quantity) {}

public record ReserveStock(
        String requestId,
        String orderId,
        String productId,
        int quantity) {}
```

Transformer có thể kiểm tra null/format và tạo command typed. Nếu lỗi chuyển đổi xảy ra, cần quyết định nó đi vào error channel hay được chuyển thành validation reply.

## 8. Router: phân nhánh dựa trên dữ liệu hoặc header

Một ứng dụng có thể xử lý kho theo vùng hoặc loại sản phẩm:

```java
@Bean
IntegrationFlow reservationRouter() {
    return IntegrationFlow.from("reserveRequests")
            .<ReserveStock, String>route(
                    command -> command.warehouseId(),
                    mapping -> mapping
                            .channelMapping("north", "northWarehouse")
                            .channelMapping("south", "southWarehouse")
                            .defaultOutputChannel("unknownWarehouse"))
            .get();
}
```

Đây là ví dụ khái niệm về router theo warehouse. Trong flow thật, mỗi channel có handler/service tương ứng và default branch cần có semantics rõ ràng. Nếu warehouse không được nhận diện, đừng âm thầm drop message.

Contract test nên bảo vệ routing ở mức consumer nhìn thấy:

- Command có warehouse ID hợp lệ được xử lý bởi nhánh phù hợp.
- Reply giữ request/correlation ID.
- Warehouse không hợp lệ trả rejection hoặc đi vào error route đã công bố.

Không nhất thiết công bố tên channel nội bộ như `northWarehouse` ra consumer contract. Channel là chi tiết implementation nếu không phải destination công khai.

## 9. Splitter và aggregator khi một request có nhiều phần

Ví dụ order có nhiều dòng hàng, mỗi item được kiểm tra độc lập. Splitter tạo message con:

```java
@Bean
IntegrationFlow splitOrderFlow() {
    return IntegrationFlow.from("ordersToSplit")
            .split(Order.class, Order::items)
            .channel("orderItems")
            .get();
}
```

Mỗi message con cần metadata đủ để biết nó thuộc order nào và vị trí nào. Có thể dùng sequence headers do splitter hỗ trợ hoặc metadata nghiệp vụ riêng, tùy pattern triển khai.

Aggregator đợi đủ kết quả rồi tạo một response tổng hợp. Cần quyết định:

- Nhóm message theo correlation/sequence nào.
- Điều kiện nào xem là đủ message.
- Timeout khi thiếu một phần.
- Xử lý duplicate message.
- Có trả partial result khi timeout hay reject toàn bộ.
- Cách dọn group state để tránh memory leak.

Đây là những quyết định nghiệp vụ và vận hành, không chỉ là cấu hình endpoint. Contract nên mô tả kết quả tổng hợp consumer nhìn thấy; integration tests cần kiểm tra thứ tự, timeout và duplicate khi các yếu tố đó quan trọng.

## 10. Gateway: gọi flow như một API Java

Messaging gateway cho phép code Java gọi flow thông qua interface, thay vì phụ thuộc trực tiếp vào channel:

```java
@MessagingGateway
public interface ReservationGateway {
    @Gateway(
        requestChannel = "reserveRequests",
        replyChannel = "reservationResults")
    ReservationResult reserve(ReserveStock command);
}
```

Caller có thể gọi:

```java
ReservationResult result = reservationGateway.reserve(command);
```

Gateway phù hợp khi cần request/reply đồng bộ ở ranh giới code Java. Tuy nhiên, nếu xử lý thực tế bất đồng bộ qua broker, caller không nên giả định method call sẽ chờ reply vô hạn. Cần timeout, correlation, retry policy và semantics lỗi rõ.

Nếu gateway được expose cho service khác qua HTTP hoặc message broker, contract phải được đặt ở giao thức bên ngoài. Interface Java không phải wire contract.

## 11. Adapter kết nối hệ thống bên ngoài

Adapter là điểm nối giữa channel nội bộ và một hệ thống bên ngoài. Spring Integration có adapter cho nhiều giao thức và công nghệ; ứng dụng chỉ nên thêm adapter cần thiết cho yêu cầu thực tế.

| Nguồn/đích | Vai trò adapter | Ví dụ |
|---|---|---|
| File system | Inbound đọc file, outbound ghi file | Nhận file CSV từ thư mục nhập |
| HTTP | Inbound/outbound gateway hoặc adapter phù hợp | Gọi API đối tác |
| Mail | Nhận/gửi email | Nhận thông báo đơn hàng |
| Message broker | Inbound/outbound channel adapter | Đọc command từ queue, phát event |
| TCP/UDP | Kết nối giao thức socket | Tích hợp thiết bị hoặc hệ thống cũ |
| Database | Polling/adapter tùy use case | Đọc thay đổi hoặc ghi dữ liệu qua integration flow |

Ví dụ luồng file thường có các bước: inbound file adapter → filter đuôi file → đọc nội dung → transformer CSV thành command → service activator xử lý → outbound adapter lưu kết quả. Contract của file/API bên ngoài nên xác định encoding, schema, tên cột và semantics lỗi; không chỉ kiểm tra object Java sau khi parse.

### Inbound adapter và outbound adapter khác nhau thế nào?

- Inbound adapter biến dữ liệu từ hệ thống bên ngoài thành Spring Message để flow xử lý.
- Outbound adapter lấy message từ channel và gửi dữ liệu ra ngoài.
- Gateway thường có request/reply hoặc tương tác hai chiều; adapter đơn hướng không nhất thiết trả kết quả đồng bộ.

Nếu dùng adapter broker thật, contract phải xác định destination/topic/queue và payload/header mà producer/consumer trao đổi. Một test channel nội bộ không chứng minh broker binding, ACL hoặc routing key đúng.

## 12. Error channel và xử lý lỗi trong flow

Message flow có thể thất bại ở nhiều nơi:

- Deserialize payload đầu vào.
- Validation hoặc transformer.
- Service activator gọi database/API.
- Router không tìm thấy nhánh.
- Outbound adapter không gửi được message.
- Aggregator timeout vì thiếu message.

Không nên gom mọi lỗi thành một response thành công với payload null. Hãy phân biệt:

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Lỗi dữ liệu | quantity âm, field thiếu | Validation failure/reject hoặc error reply |
| Lỗi nghiệp vụ | Không đủ hàng | Reply nghiệp vụ có reason code |
| Lỗi tạm thời | Database/broker tạm mất kết nối | Retry có giới hạn và backoff |
| Lỗi không thể xử lý | Schema không tương thích | Quarantine/dead-letter và cảnh báo |
| Lỗi lập trình | Null ngoài dự kiến, invariant sai | Fail fast, log/trace và sửa code |

Spring Integration có cơ chế error channel và message error handling. Với flow đồng bộ, exception có thể truyền ngược tới caller; với flow bất đồng bộ, error message có thể được chuyển đến error channel theo cấu hình. Hành vi chính xác phụ thuộc endpoint, poller, executor và adapter.

### Ví dụ định tuyến lỗi

Một flow có thể chuyển lỗi tới channel riêng để quan sát:

```java
@Bean
MessageChannel integrationErrors() {
    return new DirectChannel();
}

@Bean
IntegrationFlow errorLoggingFlow() {
    return IntegrationFlow.from("integrationErrors")
            .handle(ErrorMessage.class, (message, headers) -> {
                Throwable cause = message.getPayload().getCause();
                // Ghi log có correlationId, không ghi secret/payload nhạy cảm.
                return null;
            })
            .get();
}
```

Đây là ví dụ minh họa một error flow; để nhận lỗi từ endpoint cụ thể, cần cấu hình error channel cho endpoint/poller/adapter đó. Chỉ khai báo bean tên `integrationErrors` không tự động khiến mọi lỗi trong application được gửi tới nó.

### Không để log thay thế error contract

Nếu consumer cần nhận reply từ chối, contract phải mô tả payload/status/header của reply đó. Log exception ở provider không phải response mà consumer có thể xử lý. Ngược lại, lỗi vận chuyển không phải lúc nào cũng nên biến thành business reply.

## 13. Poller, concurrency và back-pressure

Một số nguồn không đẩy message theo sự kiện mà cần được poll, ví dụ thư mục file hoặc database. Poller điều khiển tần suất và giới hạn xử lý:

```java
@Bean
IntegrationFlow inboundFiles() {
    return IntegrationFlow
            .from(Files.inboundAdapter(new File("data/in"))
                            .patternFilter("*.csv"),
                    endpoint -> endpoint.poller(
                            Pollers.fixedDelay(1000)
                                    .maxMessagesPerPoll(10)))
            .channel("rawCsvFiles")
            .get();
}
```

Ví dụ dùng Spring Integration file support; dependency, API và cách đánh dấu file đã xử lý phải theo version dự án. Không dùng thư mục local như cơ chế production nếu nhiều instance cùng poll một nơi mà không có khóa/claim an toàn.

Concurrency tăng throughput nhưng có thể làm thay đổi thứ tự xử lý. Nếu hai message cùng cập nhật một order, cần idempotency hoặc khóa nghiệp vụ phù hợp. Back-pressure và giới hạn poll giúp tránh đọc nhanh hơn khả năng downstream xử lý.

Những thông số vận hành cần quyết định:

- Poll interval và max messages per poll.
- Executor/thread pool size.
- Queue/channel capacity.
- Timeout cho gateway/remote call.
- Retry/backoff và số lần retry.
- Thời hạn giữ message trong aggregator.
- Hành vi khi downstream chậm hoặc ngừng hoạt động.

Các thông số này có thể ảnh hưởng thời điểm và số lần message được xử lý. Contract schema vẫn cần ổn định, nhưng integration tests/operational tests phải kiểm tra thêm semantics retry, ordering và timeout nếu consumer phụ thuộc vào chúng.

## 14. Kiểm thử Spring Integration flow qua channel

Test flow nên gửi message qua channel đầu vào và nhận message từ channel đầu ra. Cách này kiểm tra wiring, transformer/handler và header propagation trong application context.

Ví dụ:

```java
@SpringBootTest
class ReservationFlowTest {

    @Autowired
    MessageChannel reserveRequests;

    @Autowired
    PollableChannel reservationResults;

    @Test
    void transformsCommandAndPublishesResult() {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        Message<ReserveStock> input = MessageBuilder
                .withPayload(command)
                .setHeader("correlationId", "corr-204")
                .build();

        assertThat(reserveRequests.send(input)).isTrue();

        Message<?> output = reservationResults.receive(1000);

        assertThat(output).isNotNull();
        assertThat(output.getHeaders().get("correlationId"))
                .isEqualTo("corr-204");
        assertThat(output.getPayload())
                .isInstanceOf(ReservationResult.class);

        ReservationResult result =
                (ReservationResult) output.getPayload();
        assertThat(result.reserved()).isTrue();
    }
}
```

Ví dụ giả định flow và channel beans ở các phần trước, cùng dependency Spring Integration Test/AssertJ phù hợp. `DirectChannel` xử lý đồng bộ nên message thường được xử lý trong lần gửi; `QueueChannel` giữ output để test poll. Nếu dùng `ExecutorChannel` hoặc poller bất đồng bộ, test cần chờ theo timeout có giới hạn và dọn channel giữa test.

### Test negative path

Gửi quantity không hợp lệ hoặc product không có hàng:

```java
ReserveStock invalid = new ReserveStock(
        "req-invalid", "order-43", "sku-42", 0);

reserveRequests.send(MessageBuilder
        .withPayload(invalid)
        .setHeader("correlationId", "corr-invalid")
        .build());

Message<?> output = reservationResults.receive(1000);
assertThat(output).isNotNull();
```

Sau đó kiểm tra `reserved=false` và reason code cụ thể. Chỉ assert "có output" là quá yếu: output có thể là reply sai hoặc message lỗi không đúng schema.

### Dọn state giữa các test

QueueChannel có thể còn message từ test trước. Mỗi test cần nhận hết message kỳ vọng, drain/clear queue theo API được dùng, và reset service fixture. Với test song song, dùng context/channel riêng hoặc ID duy nhất để tránh test đọc nhầm message của nhau.

## 15. Phân biệt unit test, flow test, contract test và broker integration test

Một chiến lược kiểm thử tốt chia trách nhiệm:

| Loại test | Kiểm tra | Không tự chứng minh |
|---|---|---|
| Unit test service | Quy tắc nghiệp vụ thuần | Channel wiring, adapter, broker |
| Spring Integration flow test | Kết nối channel, endpoint, transformer, router và header nội bộ | Broker thật, network, ACL |
| Contract test | Payload/header/destination ở boundary đã công bố | Mọi nhánh nội bộ hoặc broker failure |
| Adapter integration test | Mapping giữa message và protocol bên ngoài | Hành vi production cluster hoàn toàn giống |
| End-to-end test | Chuỗi nhiều service và hạ tầng | Tất cả trường hợp lỗi hiếm/khả năng mở rộng |

Test flow dùng channel nội bộ có thể chạy nhanh và ổn định, nhưng đừng gọi nó là broker contract verification. Một integration test với RabbitMQ/Kafka/Testcontainers cần được thêm khi cấu hình broker, serialization, routing, acknowledgement hoặc consumer group có ý nghĩa.

## 16. Đặt contract ở đúng boundary của Spring Integration

Một flow có nhiều channel nội bộ:

```text
external queue
  -> inbound adapter
  -> rawCommands
  -> validation
  -> validCommands
  -> domain transformer
  -> reservationService
  -> reservationResults
  -> outbound adapter
  -> external reply destination
```

Consumer bên ngoài không thấy tên `rawCommands` hay `validCommands`. Họ thấy destination, payload và headers ở queue vào/ra. Vì vậy:

- Contract input bảo vệ message producer gửi tới destination mà inbound adapter nhận.
- Contract output bảo vệ message consumer tiếp theo đọc từ destination outbound adapter phát.
- Test flow nội bộ bảo vệ việc mapping/validation/routing giữa các channel.
- Test adapter/broker xác minh serialization và transport behavior.

Nếu contract được viết cho một channel nội bộ rồi bị xem như cam kết public, nhóm vô tình khóa implementation detail. Có thể đổi tên channel nội bộ mà không phá consumer; ngược lại, đổi header public mà giữ nguyên tên channel vẫn có thể phá consumer.

### Spring Cloud Contract

SCC có thể mô tả message input/output và sinh verification/stub tùy module tích hợp. Với Spring Integration, cần chọn đúng message verifier và cấu hình test target để generated test kích hoạt flow và nhận output từ đúng channel/destination. DSL, plugin, binder và integration module phải tương thích version.

Không giả định một HTTP contract test tự kiểm tra được mọi message adapter. Nếu flow sử dụng file inbound adapter, broker channel hoặc poller, test cần kích hoạt đúng adapter hoặc cô lập adapter bằng channel test phù hợp.

### Pact

Pact hỗ trợ asynchronous message contracts để consumer mô tả message mà nó cần nhận và provider xác minh message được tạo bởi logic producer. Pact Broker lưu contract và verification theo participant/version. Một test Spring Integration nội bộ không tự trở thành Pact verification; phải có Pact interaction, provider message verification và publish result đúng quy trình.

## 17. Versioning và tương thích schema message

Message có thể nằm trong broker lâu hơn một lần deploy. Consumer mới có thể đọc message cũ còn tồn trong queue; provider cũ có thể gửi message đến consumer mới. Vì vậy, compatibility cần xét theo hướng reader/writer.

| Thay đổi schema | Rủi ro thường gặp | Hướng an toàn |
|---|---|---|
| Thêm field optional | Reader cũ có thể bỏ qua hoặc từ chối field lạ | Kiểm tra unknown-field policy và consumer cũ |
| Thêm field required | Message cũ thiếu field | Có default/migration hoặc version schema |
| Đổi tên field | Reader cũ không tìm thấy key | Giữ field cũ trong giai đoạn migrate |
| Đổi kiểu number thành string | Deserializer có thể fail hoặc coercion khác nhau | Thêm field mới/contract mới |
| Xóa field | Consumer cũ mất dữ liệu | Chỉ xóa sau khi consumer retire |
| Đổi enum value | Consumer nghiêm ngặt có thể từ chối | Quy định unknown value/fallback |
| Đổi header routing | Adapter/consumer không nhận message | Version hóa destination/header hoặc migrate đồng thời |

Chiến lược Expand–Migrate–Contract:

1. Expand: producer phát thêm field/metadata mới nhưng vẫn giữ dạng cũ.
2. Migrate: consumer cập nhật dần và test với cả message cũ/mới.
3. Contract: bỏ field cũ khi không còn consumer hoặc message backlog phụ thuộc.

Schema version header có ích khi thật sự có nhiều phiên bản song song, nhưng không nên thêm header version chỉ để trang trí. Cần định nghĩa policy: consumer hỗ trợ những version nào, producer chọn version nào, và message không nhận diện được version sẽ đi đâu.

## 18. Quan sát flow và xử lý vận hành

Một flow tích hợp cần khả năng truy vết từ input tới output:

- Correlation ID hoặc trace context.
- Message ID và schema version.
- Tên flow/endpoint và destination.
- Thời gian chờ trong queue, thời gian xử lý và số lần retry.
- Số message accepted/rejected/filtered/dead-lettered.
- Error channel và trạng thái outbound send.

Log payload toàn phần có thể lộ thông tin nhạy cảm. Thường chỉ log metadata đã được cho phép, mã lỗi và correlation ID. Nếu cần debug payload, dùng redaction và môi trường test.

### Những metric hữu ích

| Metric | Câu hỏi trả lời |
|---|---|
| Messages received | Flow có nhận input không? |
| Messages processed | Handler có hoàn tất không? |
| Messages filtered/rejected | Bao nhiêu message không hợp lệ? |
| Processing duration | Bước nào đang chậm? |
| Queue depth/lag | Downstream có đang tụt lại? |
| Retry count | Có lỗi transient lặp lại? |
| Dead-letter count | Message nào không thể xử lý? |
| Reply latency | Consumer chờ reply bao lâu? |

Metric cần label có cardinality hợp lý. Không dùng request ID hoặc message ID làm metric label vì có thể tạo cardinality rất lớn; các ID đó phù hợp hơn cho log/trace.

## 19. CI/CD: kiểm tra flow và contract trước khi phát hành

Một pipeline có thể được tổ chức:

```text
Commit
  -> compile and unit tests
  -> Spring Integration flow tests (channels, routing, headers)
  -> input/output contract verification
  -> adapter/broker integration tests where required
  -> package immutable application artifact
  -> publish contract/stub/verification evidence
  -> compatibility check for active consumers
  -> deploy
```

Các gate nên bảo đảm:

| Gate | Bằng chứng |
|---|---|
| Flow wiring | Message đi đúng channel/endpoint |
| Payload conversion | JSON/schema được chuyển đúng |
| Header propagation | Correlation và metadata cần thiết được giữ |
| Error path | Validation/business/system failure được phân biệt |
| Idempotency | Duplicate không gây side effect ngoài ý muốn |
| Contract | Input/output schema và destination đáp ứng consumer |
| Adapter | Routing/ack/serialization đúng với broker/protocol khi cần |
| Version identity | Contract/test/stub gắn với application build bất biến |
| Consumer compatibility | Consumer versions đang hoạt động có verification phù hợp |

Nếu dùng Pact Broker, consumer publish Pact, provider publish verification result và release pipeline có thể chạy `can-i-deploy` cho đúng participant/version/environment. Nếu dùng SCC, generated tests/stubs phải được tạo và publish theo version. **Test Spring Integration channel xanh không tự động trở thành Pact Broker verification result.**

Không deploy một artifact được build lại từ source khác với version đã verify. Lưu artifact digest cùng application version để release gate và deployment tham chiếu đúng sản phẩm đã kiểm tra.

## 20. Lỗi thường gặp khi tích hợp Spring Integration

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Message gửi thành công nhưng không có output | Flow chưa nối channel hoặc endpoint không active | Kiểm tra bean IntegrationFlow và channel name |
| Message bị xử lý hai lần | Broker redelivery, retry hoặc handler không idempotent | Dùng request/message ID và lưu kết quả dedupe |
| Reply mất correlation ID | Transformer/adapter không propagate header | Quy định header mapping và kiểm tra output |
| Test flow xanh nhưng broker không nhận | Chỉ test channel nội bộ | Thêm adapter/broker integration test |
| Router bỏ message không rõ lý do | Không có default route/discard handling | Thêm error/default channel và metric |
| Aggregator giữ group mãi | Thiếu completion condition/timeout | Cấu hình timeout, expiry và cleanup |
| Test lúc xanh lúc đỏ | Queue/fixture dùng chung hoặc xử lý bất đồng bộ | Dùng state riêng, timeout hữu hạn và dọn channel |
| Poller đọc file lặp | File chưa được move/claim/mark | Xác định file lifecycle và cơ chế chống xử lý trùng |
| Error channel không nhận lỗi | Endpoint chưa được cấu hình error channel | Kiểm tra poller/adapter/endpoint cụ thể |
| Payload sai kiểu | Content type/converter/schema không khớp | Kiểm tra raw payload và conversion settings |
| Consumer không đọc message cũ | Breaking schema change | Version hóa và triển khai Expand–Migrate–Contract |
| Flow quá phức tạp | Quá nhiều pattern trong một pipeline | Tách flow theo boundary và chỉ giữ pattern cần thiết |

## 21. Bài thực hành: chọn pattern vừa đủ và kiểm tra message boundary

Xây một flow nhỏ cho `checkout-service`:

1. Tạo `ReserveStock` và `ReservationResult`.
2. Tạo `DirectChannel` cho input và `QueueChannel` cho output.
3. Dùng Java DSL để nhận message, gọi `ReservationService` và chuyển kết quả sang output channel.
4. Propagate `correlationId` từ input sang output.
5. Viết flow test gửi message qua input channel và nhận reply từ output channel.
6. Thêm filter cho quantity không hợp lệ; quyết định rõ reject hay phát validation reply.
7. Thêm router theo `warehouseId` nếu nghiệp vụ thực sự có nhiều kho.
8. Nếu order có nhiều item, thử splitter và aggregator với completion condition/timeout rõ.
9. Viết contract input/output ở boundary công khai; không công bố tên channel nội bộ nếu consumer không nhìn thấy.
10. Thử thay đổi field/header để chứng minh contract/flow test phát hiện mismatch.
11. Thêm integration test với broker/binder thực tế nếu routing, acknowledgement hoặc serialization là yêu cầu.
12. Gắn test report và artifact với version ứng dụng; kiểm tra consumer compatibility trước release.

### Bảng ghi kết quả

| Scenario | Kết quả mong đợi | Test phù hợp |
|---|---|---|
| Command hợp lệ | Reply reserved=true và correlation giữ nguyên | Flow test + output contract |
| Quantity không hợp lệ | Reject hoặc validation reply theo policy | Negative flow test |
| Warehouse không tồn tại | Default/error route được kích hoạt | Router test |
| Hai item cùng order | Aggregate đủ kết quả hoặc timeout có kiểm soát | Splitter/aggregator test |
| Gửi lặp request ID | Không tạo side effect hai lần | Idempotency integration test |
| Broker không truy cập | Retry/backoff/DLQ theo policy | Broker integration test |
| Field output bị đổi | Consumer contract verification fail | SCC/Pact contract test |

Không ghi PASS chỉ vì một method service trả đúng object. Hãy xác nhận message được gửi qua channel/adapter cần kiểm tra và output có payload/header đúng ở boundary.

## 22. Checklist và câu hỏi tự đánh giá

- [ ] Đã xác định rõ lý do cần Spring Integration thay vì một function đơn giản.
- [ ] Message payload và headers được phân định rõ.
- [ ] Channel nội bộ được phân biệt với destination broker công khai.
- [ ] Mỗi endpoint/pattern có trách nhiệm rõ ràng.
- [ ] Flow DSL điều phối; service giữ logic nghiệp vụ.
- [ ] Có default/error path cho message không hợp lệ.
- [ ] Correlation ID được propagate và kiểm tra.
- [ ] Retry, ACK, duplicate và idempotency có policy.
- [ ] Test channel không bị nhầm với broker integration test.
- [ ] Contract bảo vệ đúng input/output boundary consumer nhìn thấy.
- [ ] Fixture, queue và state được cô lập giữa các test.
- [ ] CI/CD giữ version contract, verification và artifact bất biến.

Câu hỏi tự đánh giá:

1. Spring Integration khác Spring Cloud Stream ở vai trò nào?
2. Khi nào chọn DirectChannel, QueueChannel và PublishSubscribeChannel?
3. Adapter khác gateway như thế nào?
4. Vì sao không nên công bố channel nội bộ thành contract nếu consumer không nhìn thấy nó?
5. Filter loại message mà không có discard/error route có rủi ro gì?
6. Correlation ID khác message ID và idempotency key thế nào?
7. Test Binder/channel test không thể chứng minh điều gì về broker thật?
8. Làm sao giữ contract và generated verification gắn với version ứng dụng?

**Điểm cốt lõi:** Spring Integration hữu ích khi ứng dụng cần tổ chức nhiều bước giao tiếp thành một message flow có cấu trúc. Hãy chọn channel, adapter, gateway và EIP theo nhu cầu thật; giữ logic nghiệp vụ tách khỏi điều phối; kiểm tra cả payload lẫn headers; và đặt contract ở ranh giới bên ngoài mà consumer thực sự nhìn thấy. Khi flow tests, contract verification và broker integration tests có trách nhiệm riêng, nhóm có thể thay đổi implementation bên trong mà vẫn giữ tương thích giữa các ứng dụng.
