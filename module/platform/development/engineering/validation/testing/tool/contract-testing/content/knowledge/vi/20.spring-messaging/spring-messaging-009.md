# Kích hoạt thông điệp bằng label qua Stub Runner

Trong hệ thống hướng sự kiện, consumer thường cần kiểm tra cách xử lý một message mà không phải khởi động provider thật hoặc chờ một nghiệp vụ hoàn chỉnh chạy qua nhiều service. Spring Cloud Contract Stub Runner hỗ trợ tình huống này bằng cách chạy message stubs được sinh từ contract. Consumer test có thể yêu cầu stub phát một message đã mô tả trong contract thông qua một **label**.

Label là tên định danh mà test dùng để chọn message cần kích hoạt. Thay vì publish payload tự dựng trong test, consumer gọi trigger tương ứng với label; Stub Runner tìm stub message mang label đó và chuyển message qua hạ tầng messaging test đã cấu hình. Consumer sau đó kiểm tra listener, handler hoặc luồng xử lý nhận message như thế nào.

**Kích hoạt bằng label kiểm tra consumer với một message contract có định danh ổn định.** Nó không chạy business logic của provider và không chứng minh provider thật đã phát message đó. Muốn có bằng chứng provider thực sự publish đúng event, cần chạy provider-side contract verification trên implementation provider.

Bài học thuộc chương **Thông điệp với Spring**, trong phạm vi tự động hóa contract testing bằng Java/Spring, Spring Cloud Contract, Stub Runner, Pact và CI/CD. Trọng tâm là label, StubTrigger, message destination, payload/header matching, asynchronous assertions, test isolation và ranh giới giữa message stub với provider verification.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao consumer test cần kích hoạt message stub bằng label.
2. Phân biệt label, message destination, event type và payload.
3. Mô tả cách contract messaging định nghĩa một message có thể được trigger.
4. Sử dụng API Stub Runner như StubTrigger để kích hoạt message theo label.
5. Kiểm tra message được phát qua adapter messaging và đến đúng consumer.
6. Viết assertion cho payload, headers, content type và correlation metadata.
7. Xử lý tính bất đồng bộ bằng cơ chế chờ có giới hạn thay vì sleep tùy tiện.
8. Cô lập destination, consumer group, queue, fixture và message state giữa các test.
9. Chẩn đoán lỗi label không tồn tại, trigger không phát message hoặc listener không nhận được.
10. Phân biệt consumer stub test với provider message verification.
11. Quản lý version của stub artifact và kết quả test trong CI/CD.
12. Tránh dùng label để che một contract thiếu message semantics hoặc một provider chưa được verify.

## 2. Label giải quyết vấn đề gì?

Giả sử order-service cần xử lý event OrderConfirmed từ order-provider. Consumer có một listener cập nhật trạng thái đơn hàng, gửi thông báo và ghi nhận lịch sử. Test cần tạo message đầu vào đúng contract.

Nếu test tự tạo một JSON tùy ý rồi publish trực tiếp vào Kafka, test có thể kiểm tra listener nhưng không còn dùng message contract artifact mà provider và consumer đã thống nhất. Payload tự dựng có thể lệch tên field, header, schema version hoặc destination.

Spring Cloud Contract cho phép mô tả message interaction và tạo stub. Consumer test có thể trigger message theo label để tái sử dụng chính contract đó.

~~~mermaid
flowchart TD
    A["Messaging contract"]
    B["Generated stub artifact"]
    C["Stub Runner"]
    D["Label trigger"]
    E["Message adapter / broker test"]
    F["Consumer listener"]
    G["Assertions"]

    A --> B --> C
    D --> C
    C --> E --> F --> G
~~~

Luồng này có hai lợi ích:
- Consumer test dùng message đã được mô tả và version hóa trong contract.
- Test không cần tự tạo payload riêng có nguy cơ drift khỏi contract.

Nhưng test này vẫn đang dùng **stub message**. Nó không chứng minh producer/provider code đã tạo event đúng lúc, đúng nghiệp vụ hoặc đúng transaction boundary.

## 3. Label, destination, event type và payload là bốn khái niệm khác nhau

Một message contract thường có nhiều thành phần:

~~~text
label: order-confirmed
destination: orders.confirmed
headers:
  contentType: application/json
  eventVersion: "1"
body:
  orderId: O-901
  status: CONFIRMED
~~~

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Label | order-confirmed | Tên để test yêu cầu Stub Runner kích hoạt message |
| Destination | orders.confirmed | Topic, queue, channel hoặc destination theo adapter |
| Event type | OrderConfirmed | Loại nghiệp vụ của event |
| Payload/body | orderId, status | Dữ liệu message |
| Headers | contentType, eventVersion | Metadata truyền cùng message |
| Correlation ID | trace/request ID | Liên kết message với workflow hoặc request |

Label không nhất thiết bằng destination hoặc event type. Nhóm có thể có nhiều contract labels cùng phát tới một destination, ví dụ:
- order-confirmed: event xác nhận đơn.
- order-cancelled: event hủy đơn.
- order-refunded: event hoàn tiền.

Tất cả có thể đi vào topic orders.events, nhưng consumer test chọn từng scenario bằng label riêng. Ngược lại, hai labels khác nhau có thể cùng mô tả payload trên một destination nếu consumer cần phân biệt behavior.

**Label là khóa điều khiển test; destination và payload mới mô tả message được phát.**

## 4. Message contract trong Spring Cloud Contract

Spring Cloud Contract hỗ trợ mô tả message producer/consumer theo DSL. Cú pháp cụ thể tùy version và loại adapter. Một contract minh họa:

~~~groovy
Contract.make {
    label 'order-confirmed'

    outputMessage {
        sentTo 'orders.confirmed'

        headers {
            header('contentType', 'application/json')
            header('eventVersion', '1')
        }

        body(
            eventId: 'EV-901',
            orderId: 'O-901',
            status: 'CONFIRMED'
        )
    }
}
~~~

Trong ví dụ:
- label là order-confirmed.
- sentTo chỉ destination mà message được gửi đến.
- headers mô tả metadata.
- body mô tả payload.

Tên helper, cách khai báo headers và body, cùng cách label được đưa vào generated stub phụ thuộc Spring Cloud Contract release. Hãy dùng đúng DSL được plugin version của dự án hỗ trợ; ví dụ ở đây diễn tả cấu trúc và ý nghĩa.

### Một contract có thể mô tả input hoặc output

Trong messaging contract, cần phân biệt:
- Message **được provider phát ra**: provider là producer, consumer nhận.
- Message **được gửi vào provider**: provider nhận input và có thể xử lý/tạo output.
- Một interaction có thể có trigger/provider state để tạo message đầu ra.

Với bài này, label trigger trong Stub Runner được dùng để **yêu cầu stub phát message output** để consumer test xử lý. Không nên nhầm hành động này với việc gọi một phương thức nghiệp vụ của provider thật.

## 5. Stub Runner và StubTrigger

Stub Runner là thành phần của Spring Cloud Contract giúp resolve stub artifacts và cung cấp cơ chế chạy stubs trong test. Với messaging, consumer test có thể sử dụng API trigger để kích hoạt một message theo label.

Một cách sử dụng phổ biến là inject interface **StubTrigger**:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:order-service:2.7.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderEventConsumerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Test
    void handlesConfirmedOrder() {
        boolean triggered = stubTrigger.trigger("order-confirmed");

        assertTrue(triggered);
        // Chờ và kiểm tra consumer xử lý message.
    }
}
~~~

Đây là ví dụ minh họa theo API Stub Runner thường dùng; imports, annotation package, test context và return type cần khớp release đang dùng. Một số phiên bản/API có overload hoặc cách expose trigger khác. Hãy kiểm tra API đúng dependency thay vì copy nguyên ví dụ từ một release khác.

Ý nghĩa:
1. Spring test context khởi động Stub Runner.
2. Stub artifact được resolve theo tọa độ và mode đã cấu hình.
3. Stub Runner tìm message stub có label được yêu cầu.
4. Message được phát thông qua messaging integration đã cấu hình.
5. Consumer listener nhận message nếu destination/binding đúng.
6. Test xác minh kết quả xử lý.

### Trigger thành công chưa đồng nghĩa listener xử lý thành công

Nếu API trả boolean, giá trị true thường cho biết trigger label đã được tìm thấy và xử lý kích hoạt theo contract của API. Nó không thay thế assertion rằng listener thực sự nhận đúng message và hoàn thành hành vi mong đợi.

Test cần hai nhóm assertion:
- Trigger selection/dispatch: label tồn tại và trigger được gọi.
- Consumer behavior: message được nhận, parse và xử lý đúng.

## 6. Cấu hình stub artifact cho messaging test

Consumer cần có Stub Runner test dependency và stub artifact chứa message mappings. Ví dụ build dependency:

~~~kotlin
dependencies {
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
~~~

Tọa độ stub artifact có thể được cấu hình trên annotation:

~~~java
@AutoConfigureStubRunner(
    ids = "com.example:order-service:2.7.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
~~~

Hoặc test properties:

~~~yaml
stubrunner:
  ids:
    - "com.example:order-service:2.7.1:stubs"
  stubs-mode: REMOTE
~~~

Các version và coordinates ở đây là ví dụ. Chọn Spring Cloud Contract release tương thích với Spring Boot/JDK/build tool. Với regression/release test, nên ghim exact stub version để cùng một consumer commit nhận cùng một contract input.

### Stub artifact phải chứa đúng messaging contract

Nếu artifact chỉ chứa HTTP mappings hoặc được publish từ một build cũ, label trigger có thể không tìm thấy. Khi điều tra:
- Xác nhận groupId/artifactId/version/classifier.
- Xác nhận stub artifact được tạo từ provider contract source cần kiểm tra.
- Xác nhận contract có label.
- Xác nhận artifact đã publish và được resolve đúng mode.
- Xem logs hoặc metadata Stub Runner để biết stub nào được tải.

Đừng chỉ xác nhận dependency Stub Runner có trong classpath rồi kết luận message stub đã được nạp.

## 7. Chọn đúng resolution mode

Stub Runner có thể lấy stub mappings từ nhiều nguồn:

| Mode | Nguồn | Khi dùng |
|---|---|---|
| CLASSPATH | Stub mappings có sẵn trong test runtime classpath | Test đóng gói stub dependency cùng ứng dụng |
| LOCAL | Local Maven repository | Developer kiểm tra artifact vừa publish local |
| REMOTE | Remote artifact repository | CI dùng artifact chia sẻ, version hóa |

Với CLASSPATH, cần chắc chắn stub artifact đúng version có trong classpath. Với LOCAL, cẩn thận stub cũ còn trong local Maven repository. Với REMOTE, repository metadata, credentials và cache ảnh hưởng việc resolve.

Một test release không nên phụ thuộc artifact local trên máy developer. Dùng remote immutable artifact với exact version và ghi lại coordinates đã resolve.

## 8. Trigger một message và xác minh consumer

Ví dụ consumer xử lý OrderConfirmed:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:order-service:2.7.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderConfirmedListenerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Autowired
    OrderProjectionRepository projectionRepository;

    @Test
    void projectsConfirmedOrder() {
        boolean triggered = stubTrigger.trigger("order-confirmed");

        assertTrue(triggered);

        // Chờ đến khi consumer listener cập nhật projection.
        // Sau đó xác minh order O-901 có trạng thái CONFIRMED.
    }
}
~~~

Test này có thể kiểm tra:
- Label order-confirmed tồn tại trong stub.
- Message được phát qua test messaging adapter.
- Listener được subscribe vào destination phù hợp.
- Payload được deserialize.
- Handler cập nhật projection hoặc gọi application service.
- Kết quả nghiệp vụ được lưu như mong đợi.

Không nên chỉ assert trigger trả true rồi kết thúc. Nếu consumer listener không chạy do binding sai, test có thể bỏ sót lỗi. Cần assertion ở phía consumer.

### Kiểm tra side effect do consumer sở hữu

Nếu listener cập nhật database, kiểm tra record qua repository/service do consumer sở hữu. Nếu listener phát một message khác, dùng output test channel/queue riêng để quan sát. Nếu listener gọi API khác, stub dependency đó và xác minh request cần thiết.

Giữ phạm vi test ở boundary consumer. Không truy cập database nội bộ của provider chỉ để xác nhận provider đã phát message; điều đó thuộc provider verification hoặc integration test khác.

## 9. Xác minh message payload

Một message contract nên bảo vệ các field consumer thực sự dùng. Ví dụ:

~~~json
{
  "eventId": "EV-901",
  "orderId": "O-901",
  "status": "CONFIRMED",
  "confirmedAt": "2026-12-01T10:15:30Z"
}
~~~

Các yếu tố cần kiểm tra:

| Field | Kiểu/semantics | Rủi ro khi thay đổi |
|---|---|---|
| eventId | string/identifier | Consumer deduplication có thể hỏng |
| orderId | string | Rename/type change làm mapping sai |
| status | enum/string | Consumer không nhận enum mới |
| confirmedAt | timestamp/ISO-8601 | Parser/timezone/precision sai |
| optionalNote | nullable/absent | Null và missing có thể khác semantics |
| items | array | Thay đổi shape hoặc thứ tự có thể ảnh hưởng logic |

Stub Runner phát message theo contract đã đóng gói. Consumer test nên xác minh consumer xử lý message với schema đó. Nếu listener nhận được payload nhưng mapping sai field, test cần fail tại consumer behavior assertion.

### Không kiểm tra mọi field một cách máy móc

Contract nên bảo vệ các field consumer phụ thuộc. Nếu consumer không dùng một metadata field có thể thay đổi độc lập, không nhất thiết khóa nó trong mọi assertion. Ngược lại, không được dùng matcher quá rộng cho field quyết định routing, authorization, tenant hoặc business state.

## 10. Message headers và content type

Message headers có thể mang:
- Content type.
- Event version.
- Correlation ID.
- Partition key.
- Tenant identifier.
- Routing metadata.
- Delivery semantics hoặc tracing context.

Ví dụ:

~~~text
contentType = application/json
eventVersion = 1
correlationId = corr-901
tenantId = tenant-17
~~~

Consumer có thể phụ thuộc vào content type để chọn deserializer, event version để chọn schema, correlation ID để liên kết workflow. Vì vậy test nên kiểm tra header mà consumer thực sự dùng.

Không hard-code credential hoặc dữ liệu nhạy cảm vào contract. Nếu message header có auth metadata, dùng fixture an toàn và test security policy chuyên biệt.

### Header khác body field

Một trường tenantId trong body không tự tương đương header tenantId. Broker routing, consumer interceptor hoặc security filter có thể đọc header trước khi deserialize body. Contract cần mô tả đúng vị trí wire của dữ liệu.

## 11. Destination và binding

Stub có thể phát message tới destination, ví dụ topic orders.confirmed. Consumer cần subscribe đúng destination qua Spring Cloud Stream binding, Spring Integration channel, Kafka listener hoặc adapter tương ứng.

Các lỗi thường gặp:
- Contract gửi vào orders.confirmed, listener subscribe order.confirmed.
- Binding được cấu hình theo profile khác.
- Test context không khởi động binder.
- Destination được đổi tên trong application properties.
- Stub Runner messaging adapter và consumer messaging stack không tương thích.
- Test dùng broker thật nhưng stub phát vào channel in-memory khác.

Destination là một phần của integration boundary nếu consumer phụ thuộc tên channel/topic/queue đó. Không được đổi nó trong test để “tìm được message” nếu production configuration vẫn khác.

### Kiểm tra destination một cách tường minh

Test cần xác nhận listener thực sự nhận message qua adapter được cấu hình. Có thể dùng test binder/channel adapter hoặc broker test container tùy kiến trúc. Không chỉ gọi method listener trực tiếp nếu mục tiêu là kiểm tra messaging binding.

Gọi thẳng listener method có ích cho unit test logic handler, nhưng không kiểm tra destination, serialization, headers hoặc broker integration.

## 12. Asynchronous assertion: chờ message đúng cách

Messaging thường bất đồng bộ. trigger() có thể trả về trước khi listener hoàn thành xử lý. Vì vậy assertion ngay lập tức có thể đọc database trước khi consumer ghi dữ liệu.

Một anti-pattern:

~~~java
stubTrigger.trigger("order-confirmed");
Thread.sleep(1000);
assertEquals("CONFIRMED", repository.findStatus("O-901"));
~~~

Sleep cố định:
- Chậm khi hệ thống xử lý nhanh.
- Không đủ khi CI hoặc broker chậm.
- Không chỉ ra điều kiện hoàn thành thực sự.
- Có thể tạo flaky tests.

Nên chờ một điều kiện có timeout rõ ràng, ví dụ với Awaitility:

~~~java
stubTrigger.trigger("order-confirmed");

await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> {
        assertEquals(
            "CONFIRMED",
            projectionRepository.findStatus("O-901")
        );
    });
~~~

Ví dụ cần dependency/import Awaitility tương ứng. Timeout phải dựa trên SLA test hợp lý, không kéo dài vô hạn. Nếu listener có thể retry, assertion nên xác định trạng thái cuối mong đợi và tránh race khi test đọc record giữa các lần cập nhật.

### Trigger result và processing result

Có ba thời điểm khác nhau:
1. Stub Runner tìm label.
2. Adapter phát message.
3. Consumer nhận và hoàn tất xử lý.

Một boolean từ trigger không nhất thiết chứng minh cả ba thời điểm đã xảy ra. Hãy dùng assertion quan sát được ở phía consumer và correlation ID nếu cần xác định message cụ thể.

## 13. Tránh nhận nhầm message từ test khác

Nếu nhiều tests cùng dùng destination orders.confirmed, một listener test có thể nhận message từ test khác. Khi chạy song song, vấn đề càng rõ.

Các cách cô lập:
- Destination/topic riêng theo test hoặc class khi adapter hỗ trợ.
- Consumer group riêng.
- Correlation ID duy nhất.
- Payload identifier riêng cho từng test.
- Queue/channel test context riêng.
- Cleanup message journal/offset đúng phạm vi.
- Resource lock nếu test buộc phải dùng một destination global.

Không chỉ reset listener mock ở BeforeEach rồi cho rằng broker state cũng sạch. Broker offsets, queue backlog và in-memory channels có lifecycle riêng.

### Consumer group và Kafka

Trong Kafka, consumer cùng group có thể chia partition và message. Nếu nhiều test dùng chung group ID, một test có thể consume message mà test kia đang chờ. Dùng group riêng hoặc topic namespace phù hợp. Nếu test sử dụng topic cố định, phải quản lý offsets và cleanup rõ.

### RabbitMQ

Queue durable có thể giữ message qua lần chạy test. Test mới có thể nhận message cũ. Dùng queue riêng hoặc xóa queue đúng ownership sau khi test kết thúc. Không purge queue dùng chung trong khi test khác đang chạy.

## 14. Trigger label có thể thất bại vì những lý do nào?

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| trigger trả false | Label không tồn tại hoặc stub không được nạp | Kiểm tra label và resolved stub artifact |
| Không tìm thấy StubTrigger bean | Stub Runner auto-configuration/test setup thiếu | Kiểm tra dependency, annotation và context |
| Trigger thành công nhưng không có message | Messaging adapter/binder không được cấu hình hoặc destination sai | Xem adapter, channel và binding |
| Listener không nhận message | Consumer subscribe sai destination/group | Kiểm tra binding, topic/queue và group |
| Listener nhận nhưng parse fail | Content type/header/schema không phù hợp | Kiểm tra message headers và body |
| Consumer xử lý hai lần | Retry/redelivery hoặc test trigger lặp | Kiểm tra delivery semantics và idempotency |
| Test lúc pass lúc fail | Async race hoặc shared destination | Dùng Awaitility và cô lập test resources |
| Local pass, CI fail | Khác stub version, profile hoặc binder | Ghi resolved coordinates và cấu hình active |
| Message cũ được xử lý | Queue/offset/backlog từ lần trước | Cleanup/namespace theo test |
| Payload đúng nhưng side effect sai | Handler/business logic lỗi | Kiểm tra consumer service và transaction |

### Trình tự debug

1. Xác nhận stub artifact và version.
2. Xác nhận label có trong contract được publish.
3. Xác nhận Stub Runner resolve đúng artifact/mode.
4. Xác nhận trigger API được inject.
5. Xác nhận adapter messaging đang hoạt động.
6. Xác nhận destination và consumer binding trùng nhau.
7. Quan sát message headers/body.
8. Xác nhận listener có nhận message.
9. Chờ side effect với timeout rõ.
10. Kiểm tra duplicate, retry, offset và cleanup.

Đừng sửa payload trong generated stub artifact bằng tay. Sửa contract source, regenerate và publish version mới.

## 15. Provider-side message verification khác consumer trigger test

Đây là ranh giới quan trọng.

**Consumer trigger test:**
- Stub Runner phát message từ stub.
- Consumer listener nhận message.
- Test kiểm tra consumer parse và xử lý đúng.
- Không chạy producer implementation của provider.

**Provider message verification:**
- Provider implementation thật được khởi động trong test.
- Provider state hoặc trigger method tạo điều kiện phát message.
- Test xác minh provider phát message phù hợp contract.
- Có thể kiểm tra destination, headers và payload của message thật.

Trong Spring Cloud Contract, provider-side message contract có thể dùng trigger method thông qua triggeredBy(...) hoặc cơ chế phù hợp DSL/version. Ví dụ khái niệm:

~~~groovy
Contract.make {
    label 'order-confirmed'

    input {
        triggeredBy('confirmOrder()')
    }

    outputMessage {
        sentTo 'orders.confirmed'
        body(
            orderId: 'O-901',
            status: 'CONFIRMED'
        )
    }
}
~~~

Đây là ví dụ minh họa cho ý tưởng provider test gọi trigger method rồi xác minh output message; cú pháp/adapter cụ thể phải khớp Spring Cloud Contract version. Trigger method trong provider verification là phương thức test hook do provider sở hữu. Nó không giống consumer gọi StubTrigger.trigger(label) để yêu cầu stub phát message.

| Đặc điểm | Consumer Stub Runner trigger | Provider message verification |
|---|---|---|
| Message source | Stub artifact | Provider implementation |
| API/trigger | StubTrigger theo label | Provider trigger method/state theo contract |
| Mục tiêu | Kiểm tra consumer xử lý message | Kiểm tra provider phát message |
| Business logic producer | Không chạy | Có thể chạy qua trigger method/implementation |
| Bằng chứng | Consumer compatibility với stub | Provider behavior trong test environment |
| Thay thế cho nhau? | Không | Không |

Một pipeline đáng tin cậy cần cả hai nếu tổ chức muốn chứng minh cả producer và consumer sides.

## 16. Không nhầm label với provider state

Provider state mô tả điều kiện dữ liệu cần có trước interaction, ví dụ:
- Order O-901 đã được thanh toán.
- Customer C-17 tồn tại.
- Inventory của KB-42 đủ hai đơn vị.

Label là định danh để consumer test yêu cầu stub phát một message. Provider state thường được dùng trong provider verification để chuẩn bị implementation thật. Một label không tự tạo database fixture hoặc chạy provider business logic.

Nếu consumer trigger label order-confirmed, Stub Runner không tự biết order O-901 có thực trong database provider hay không. Payload đã được mô tả trong stub. Điều này có lợi cho consumer isolation nhưng không phải bằng chứng producer có thể tạo event từ dữ liệu thực.

## 17. Versioning message contract và stub artifact

Message label được lưu trong contract source và stub artifact. Khi thay payload hoặc destination, cần publish stub artifact version mới theo quy trình.

Ví dụ:

| Provider stub version | Label | Destination | Payload |
|---|---|---|---|
| 2.7.0 | order-confirmed | orders.confirmed | orderId, status |
| 2.8.0 | order-confirmed | orders.confirmed | thêm confirmedAt |
| 3.0.0 | order-confirmed | order.events.v2 | schema v2 |

Consumer regression nên pin exact stub version để cùng commit nhận cùng message contract. Dùng dynamic latest có thể khiến listener test đổi đầu vào giữa hai lần chạy.

Nếu destination hoặc field bắt buộc thay đổi, xem xét compatibility và migration:
- Thêm field optional trước khi consumer cần.
- Duy trì event version cũ trong thời gian rollout.
- Cho phép consumer hỗ trợ cả hai schema khi cần.
- Không xóa label cũ khi consumer version đang deployed vẫn dùng.
- Ghi rõ provider build đã verify contract version nào.

## 18. Labels cần ổn định và có ý nghĩa

Label là tên test-facing identifier. Nên:
- Ngắn gọn và mô tả event/scenario.
- Duy nhất trong phạm vi stub artifact nếu API yêu cầu lookup không mơ hồ.
- Không gắn vào tên method nội bộ của provider.
- Không chứa secret hoặc dữ liệu môi trường.
- Không thay đổi tùy từng test run.
- Có quy ước đặt tên nhất quán.

Ví dụ:
- order-confirmed
- order-cancelled
- payment-authorized
- payment-declined
- inventory-reserved

Tránh label chung như message1, test, event hoặc label phụ thuộc vị trí file. Nếu nhiều contract dùng cùng label, Stub Runner có thể không phân biệt được hoặc trigger không xác định; hãy thiết kế uniqueness theo phạm vi artifact/provider và API version.

### Label không phải version

Không nên đặt label order-confirmed-v2.8.1 chỉ để encode stub version. Version đã nằm trong artifact coordinates. Label nên đại diện message scenario; version thuộc artifact/provenance. Khi schema version là field nghiệp vụ trong header, mô tả nó ở message header, không lạm dụng label.

## 19. Nhiều labels và nhiều messages

Một consumer có thể cần kiểm tra nhiều event scenario:
- Một message xác nhận đơn.
- Một message hủy đơn.
- Một message hoàn tiền.

Test có thể trigger từng label trong test riêng:

~~~java
@Test
void handlesConfirmedOrder() {
    assertTrue(stubTrigger.trigger("order-confirmed"));
    await().untilAsserted(() ->
        assertEquals("CONFIRMED", projection.status("O-901"))
    );
}

@Test
void handlesCancelledOrder() {
    assertTrue(stubTrigger.trigger("order-cancelled"));
    await().untilAsserted(() ->
        assertEquals("CANCELLED", projection.status("O-902"))
    );
}
~~~

Mỗi test cần fixture ID riêng để không ghi đè cùng order record. Nếu trigger nhiều labels trong một test để kiểm tra workflow, phải xác định rõ thứ tự và correlation. Đừng phụ thuộc vào thứ tự test runner chạy methods; thứ tự nên được thể hiện trực tiếp trong test scenario nếu nghiệp vụ yêu cầu.

### Một label phát nhiều messages?

Một contract hoặc stub configuration có thể mô tả các message/outputs liên quan, nhưng semantics trigger và số lượng message phụ thuộc DSL, stub format và adapter. Không giả định một lần trigger luôn phát đúng một message nếu contract định nghĩa nhiều outputs. Hãy xác minh số lượng và ordering bằng test phù hợp, đọc contract/generated stub metadata và test report.

## 20. Kiểm tra ordering và duplicate delivery

Message broker thường không đảm bảo exactly-once processing ở mức application như nhiều developer tưởng. Consumer có thể nhận duplicate do retry/redelivery, rebalance hoặc handler fail sau khi side effect đã commit.

Một stub trigger đơn giản thường tạo một lần phát theo stub behavior. Nó không mô phỏng đầy đủ mọi delivery semantics của broker production. Nếu consumer phụ thuộc idempotency:
- Có test riêng gửi cùng message nhiều lần.
- Kiểm tra event ID/deduplication key.
- Kiểm tra handler không tạo side effect duplicate.
- Kiểm tra transaction boundary giữa database và acknowledgement.
- Dùng broker integration tests nếu cần chứng minh semantics thực.

Nếu consumer cần ordering giữa OrderCreated và OrderConfirmed, hai trigger labels được gọi theo thứ tự trong một test có thể kiểm tra logic xử lý chuỗi, nhưng không tự chứng minh broker production giữ ordering dưới concurrency/partitioning. Test adapter và broker integration cần được chọn đúng với claim muốn bảo vệ.

## 21. Retry và asynchronous processing

Consumer listener có thể:
- Deserialize message.
- Validate schema.
- Gọi application service.
- Ghi database.
- Acknowledge message.
- Retry nếu lỗi tạm thời.
- Dead-letter message khi vượt retry policy.

Một stub trigger đơn giản không tự kiểm tra tất cả các cơ chế này. Hãy phân lớp test:
- Consumer contract test: schema/header/destination và logic consumer cần.
- Handler unit test: validation, branching và idempotency.
- Broker integration test: acknowledgement, retry, dead-letter và ordering.
- Provider verification: producer phát message theo contract.

Đừng kéo toàn bộ broker behavior vào contract stub test nếu nó không thuộc claim cần kiểm tra; cũng đừng dùng stub trigger để tuyên bố retry policy production đã được xác minh.

## 22. Test fixture và data isolation

Message body có thể chứa order ID cố định như O-901. Nếu nhiều test chạy song song và cùng dùng ID, một test có thể đọc side effect của test khác.

Các nguyên tắc:
- Mỗi test dùng entity ID hoặc namespace riêng.
- Dùng correlation ID riêng nếu consumer xử lý theo workflow.
- Cleanup chỉ xóa record do test sở hữu.
- Không reset toàn database dùng chung.
- Không dùng chung queue/topic state không kiểm soát.
- Cô lập consumer group/offset khi adapter cần.
- Chờ processing hoàn tất trước cleanup.
- Đảm bảo fixture visible với listener thread.

Nếu listener xử lý trên thread khác, transaction test chưa commit có thể khiến fixture không nhìn thấy. Dùng fixture setup phù hợp và cleanup an toàn. Không chỉ thêm sleep để xử lý race.

## 23. Observability: trace label tới message và side effect

Khi test fail, log nên cho biết:
- Stub artifact group/artifact/version.
- Label được trigger.
- Destination.
- Event ID và correlation ID test.
- Consumer group hoặc binding nếu có.
- Trigger result.
- Listener received timestamp.
- Handler result/failure.
- Side effect/assertion result.

Không log token, secret hoặc payload nhạy cảm đầy đủ. Với test data, ID giả lập đủ để truy nguyên.

Một report minh họa:

~~~text
stub=order-service:2.7.1:stubs
label=order-confirmed
destination=orders.confirmed
eventId=EV-901
correlationId=ct-run-184
triggered=true
consumerReceived=true
projectionStatus=CONFIRMED
result=PASS
~~~

Đây là format logging do dự án tự xây dựng, không phải output mặc định bắt buộc của Stub Runner.

## 24. CI/CD cho message stub tests

Consumer pipeline có thể:
1. Checkout consumer commit.
2. Resolve exact provider stub artifact.
3. Khởi động Stub Runner và messaging test adapter.
4. Chạy consumer tests theo labels.
5. Thu thập report, resolved stub coordinates và test results.
6. Publish kết quả consumer test.
7. Chạy compatibility/release gate theo provider version đang deployed hoặc candidate.

Provider pipeline có thể:
1. Checkout provider commit.
2. Generate provider tests và message stubs từ contract source.
3. Chạy provider-side message verification trên implementation thật.
4. Thu thập PASS/FAIL/skipped/in-progress counts.
5. Publish immutable stub artifact với provenance.
6. Ghi provider version và deployment metadata theo môi trường.

~~~mermaid
flowchart TD
    A["Provider contract + implementation"]
    B["Generate message stubs and provider tests"]
    C["Run provider message verification"]
    D["Publish versioned stub artifact"]
    E["Consumer resolves pinned stub"]
    F["Trigger label"]
    G["Consumer listener assertions"]
    H["Compatibility/release gate"]

    A --> B --> C --> D --> E --> F --> G --> H
~~~

Không publish stub artifact như thể provider đã verified nếu provider tests chưa được sinh/chạy. Contract in-progress có thể cho phép stub nhưng không sinh provider test tương ứng. Release pipeline cần biết trạng thái này.

### Không dùng latest làm release evidence duy nhất

Consumer có thể có candidate lane dùng dynamic version để nhận feedback sớm, nhưng regression/release test nên pin exact stub artifact version. Report cần ghi version thực sự được resolve.

## 25. Phân biệt Stub Runner label trigger với Pact messaging

Pact có hỗ trợ message-based contracts và provider verification cho message producers, nhưng cơ chế không giống Spring Cloud Contract Stub Runner label API.

| Tiêu chí | Spring Cloud Contract Stub Runner | Pact messaging |
|---|---|---|
| Contract source | SCC Groovy/YAML DSL | Pact consumer message test |
| Consumer message test | Trigger stub theo label | Consumer test tạo/verify message interaction theo Pact API |
| Stub artifact | Có thể đóng gói trong Maven artifact | Pact document/Broker workflow khác |
| Provider verification | SCC generated provider test | Pact provider message verifier/handler |
| Version selection | Stub artifact coordinates | Pacticipant versions và Broker selectors |
| Trigger API | StubTrigger theo label | Không dùng SCC StubTrigger |

Không dùng StubTrigger để trigger Pact Broker messages. Nếu hệ thống dùng cả hai, report phải tách rõ tool, contract source, artifact version và evidence.

## 26. Các lỗi thiết kế thường gặp

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Label trùng nhau | Trigger mơ hồ hoặc không xác định | Đặt label unique và có quy ước |
| Dùng destination làm label mà không chủ đích | Một destination có nhiều scenario không phân biệt | Label theo event/scenario |
| Chỉ assert trigger trả true | Không biết consumer listener đã xử lý chưa | Await/assert side effect |
| Gọi thẳng listener method | Bỏ qua binding, serialization, headers | Dùng test messaging adapter khi cần |
| Tự dựng payload không theo contract | Consumer test drift khỏi stub/provider | Trigger message từ versioned stub |
| Hard-code stub version latest | Test không tái lập | Exact pin cho regression/release |
| Dùng một queue/group cho mọi test | Message nhận chéo, offset race | Namespace/group riêng hoặc lock |
| Sleep cố định | Flaky và chậm | Awaitility với timeout |
| Coi stub trigger là provider test | False confidence | Provider-side verification riêng |
| Chỉnh generated stub mapping | Mất thay đổi khi regenerate | Sửa contract source và publish lại |
| Không ghi label/artifact version | Khó điều tra | Log provenance và trigger metadata |
| Coi một trigger là exactly-once | Bỏ sót duplicate/retry | Test idempotency và broker semantics riêng |

## 27. Checklist review test kích hoạt message bằng label

- [ ] Stub artifact groupId và artifactId đúng.
- [ ] Resolution mode CLASSPATH/LOCAL/REMOTE rõ ràng.
- [ ] Stub version được pin cho regression/release.
- [ ] Contract có label và label được đặt tên ổn định.
- [ ] Label không bị nhầm với destination hoặc event type.
- [ ] Destination trùng với consumer binding.
- [ ] Message body và headers đúng schema consumer cần.
- [ ] Content type và event version được kiểm tra khi có dependency.
- [ ] StubTrigger được inject từ Stub Runner test context.
- [ ] Trigger được gọi đúng một lần theo scenario.
- [ ] Test kiểm tra trigger selection/dispatch.
- [ ] Test chờ consumer xử lý với timeout có giới hạn.
- [ ] Assertion quan sát behavior do consumer sở hữu.
- [ ] Không dùng sleep cố định để đồng bộ.
- [ ] Queue/topic/group/offset được cô lập.
- [ ] Fixture và correlation ID riêng cho test.
- [ ] Cleanup không ảnh hưởng test khác.
- [ ] Không coi consumer stub test là provider verification.
- [ ] Provider message tests chạy trên implementation thật khi cần bằng chứng producer.
- [ ] CI report ghi label, stub coordinates và kết quả.
- [ ] Không publish provisional stub như artifact đã verified.
- [ ] Pact messaging workflow không bị nhầm với SCC StubTrigger.

## 28. Bài tập tình huống

### Tình huống A — Trigger trả true nhưng consumer không đổi trạng thái

Test gọi StubTrigger trigger với label order-confirmed và nhận true, nhưng order projection vẫn là PENDING.

**Phân tích:** Label đã được tìm thấy/kích hoạt nhưng listener có thể chưa nhận message, binding sai, deserialize fail hoặc xử lý bất đồng bộ chưa hoàn tất. Kiểm tra destination, adapter, listener logs và chờ side effect với timeout.

### Tình huống B — Label không tìm thấy

Stub Runner đã khởi động nhưng trigger label payment-authorized trả false.

**Phân tích:** Có thể artifact không chứa label, version resolve sai, contract chưa được generate/publish hoặc ID lookup không đúng. Kiểm tra exact stub coordinates, label trong contract source và artifact provenance.

### Tình huống C — Consumer nhận message từ test khác

Hai test cùng dùng orders.confirmed, một test chờ O-901 nhưng nhận O-902.

**Phân tích:** Destination hoặc consumer group/shared queue đang được dùng chung. Dùng event ID/correlation ID riêng, topic/queue/group namespace hoặc serialize test truy cập resource chung.

### Tình huống D — Test pass dù provider chưa implement producer

Consumer trigger label và xử lý message thành công, nhưng provider production chưa có code phát OrderConfirmed.

**Phân tích:** Đây là consumer stub test. Nó không chạy provider producer implementation. Cần provider message verification và rollout evidence trước khi tuyên bố integration hoàn chỉnh.

### Tình huống E — Body đúng nhưng listener không deserialize

Stub gửi JSON body đúng nhưng thiếu Content-Type hoặc event version header mà listener cần.

**Phân tích:** Message contract phải mô tả header dependency. Kiểm tra adapter truyền headers, serializer/deserializer và binding configuration; không chỉ so sánh JSON body.

### Tình huống F — Message bị xử lý hai lần

Một test trigger một label nhưng projection được cập nhật hai lần hoặc side effect bị duplicate.

**Phân tích:** Kiểm tra listener retry/redelivery, adapter behavior, duplicate trigger, event ID và idempotency. Trigger test không chứng minh exactly-once delivery.

### Tình huống G — Test pass local nhưng fail CI

Local dùng stub artifact vừa publish, CI resolve version khác hoặc không có label mới.

**Phân tích:** Ghi exact resolved coordinates, repository mode, cache và provider build provenance. Pin version đã được duyệt và publish artifact chia sẻ.

### Tình huống H — Một destination có nhiều event labels

Nhóm dùng label orders.events cho OrderCreated, OrderConfirmed và OrderCancelled; test trigger nhưng nhận sai scenario.

**Phân tích:** Destination và label có mục đích khác nhau. Giữ destination chung nếu kiến trúc yêu cầu, nhưng đặt label riêng cho từng message contract.

### Tình huống I — Dùng StubTrigger trong Pact messaging test

Một developer cố inject StubTrigger trong project chỉ dùng Pact Broker.

**Phân tích:** StubTrigger thuộc Spring Cloud Contract Stub Runner. Pact messaging có consumer/provider APIs riêng. Dùng đúng tool theo contract source.

### Tình huống J — Trigger rồi sleep hai giây

Test thường pass nhưng thỉnh thoảng fail trên CI chậm.

**Phân tích:** Sleep không đồng bộ với điều kiện processing thực. Dùng Awaitility hoặc latch/future có timeout, correlation ID và assertion trên side effect.

## Kết luận

Kích hoạt message bằng label qua Spring Cloud Contract Stub Runner giúp consumer test chọn một message contract đã được version hóa, phát message qua test messaging adapter và xác minh listener xử lý đúng. Label là định danh trigger; destination xác định nơi message được gửi; headers và body mô tả dữ liệu mà consumer nhận.

**Stub trigger chỉ kiểm tra consumer với message mô phỏng, không chứng minh provider thật đã phát event.** Để có bằng chứng hai phía, kết hợp consumer Stub Runner tests với provider-side message verification trên implementation thật, quản lý version artifact rõ ràng, cô lập messaging resources và dùng assertion bất đồng bộ có timeout. Khi label, destination, payload và provenance được kiểm soát, test message có thể tái lập và cung cấp bằng chứng contract hữu ích cho CI/CD.

