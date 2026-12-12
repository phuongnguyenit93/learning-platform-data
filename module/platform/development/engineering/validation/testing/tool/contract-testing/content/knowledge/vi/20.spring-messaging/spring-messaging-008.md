# Kiểm tra hỗ trợ Spring AMQP hoặc JMS theo phiên bản

## Mục tiêu bài học

Kiểm thử hợp đồng cho message-driven services cần xác minh payload, headers, destination, routing và hành vi gửi/nhận thông điệp. Trong Java/Spring, hai lựa chọn phổ biến là **Spring AMQP** (thường dùng với RabbitMQ) và **JMS** (Java Message Service, có thể chạy trên ActiveMQ Artemis hoặc broker JMS khác). Tuy nhiên, không phải mọi phiên bản Spring Boot, Spring Cloud Contract, Spring AMQP, JMS API và broker client đều tương thích với nhau.

Bài học này hướng dẫn cách **kiểm tra khả năng hỗ trợ Spring AMQP hoặc JMS theo đúng phiên bản toolchain**, xác định adapter messaging mà contract test thực sự sử dụng và thiết kế kiểm thử không phụ thuộc vào giả định rằng mọi broker đều được hỗ trợ giống nhau.

Bài học thuộc module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**: thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu, quản lý version và CI/CD.

Sau bài học, bạn có thể:

- Phân biệt message contract với HTTP request/response contract.
- Phân biệt Spring AMQP, JMS API, Spring Cloud Stream binder và Spring Integration.
- Đọc compatibility baseline của Spring Boot, Spring Framework, Spring Cloud release train, Spring Cloud Contract và broker client.
- Kiểm tra namespace javax.jms và jakarta.jms khi nâng cấp stack.
- Xác định message verifier/adapter nào đang được dùng và nó hỗ trợ transport nào.
- Phân biệt kiểm thử qua test binder, mock message channel và broker thật.
- Thiết kế provider state, message fixtures, acknowledgement, retry và cleanup.
- Đưa message contract tests vào Maven/Gradle lifecycle và CI.
- Chẩn đoán lỗi do dependency mismatch, thiếu adapter, sai destination, serialization hoặc broker topology.

## 1. Message contract khác HTTP contract ở đâu?

HTTP contract thường mô tả một request và một response gắn với endpoint. Message contract mô tả một hoặc nhiều thông điệp được gửi qua destination, exchange, queue, topic hoặc channel.

Ví dụ Checkout phát sự kiện đặt hàng:

~~~text
Producer: checkout-service
Destination: orders.created
Message:
  eventId: evt-42
  orderId: order-42
  customerId: customer-17
  totalMinor: 398000
  currency: VND
  occurredAt: 2026-12-12T10:15:00Z
~~~

Inventory Service tiêu thụ message và cập nhật tồn kho. Hợp đồng ở đây không chỉ là JSON body. Consumer có thể phụ thuộc vào:

- Tên destination, routing key hoặc logical channel.
- Message payload và kiểu dữ liệu của từng field.
- Content type, encoding và schema version.
- Message headers, correlation ID, tenant ID hoặc trace context.
- Key/partition key nếu hệ thống có thứ tự hoặc partitioning.
- Semantics delivery: at-most-once, at-least-once hoặc xử lý trùng.
- Acknowledgement, retry, dead-letter và ordering nếu chúng là behavior được consumer phụ thuộc.
- Quy tắc tương thích khi thêm, bỏ hoặc đổi field.

Một contract test không nhất thiết phải chạy broker thật để kiểm tra mọi nội dung trên. Nhưng test phải nói rõ **đang xác minh message boundary nào và bằng chứng nào còn nằm ngoài phạm vi**.

## 2. Phân biệt Spring AMQP, JMS, Spring Cloud Stream và Spring Integration

Các công nghệ này liên quan nhưng không thể thay thế tên cho nhau.

| Công nghệ | Vai trò | Ví dụ API/khái niệm | Điều cần xác nhận |
| --- | --- | --- | --- |
| Spring AMQP | Abstraction và integration cho AMQP brokers, thường là RabbitMQ | RabbitTemplate, @RabbitListener, Message, Exchange, Queue, Binding | Spring AMQP version, Rabbit client, broker compatibility |
| JMS | Messaging API chuẩn Java/Jakarta | JmsTemplate, @JmsListener, ConnectionFactory, javax.jms hoặc jakarta.jms | JMS API namespace, provider client và broker version |
| Spring Cloud Stream | Abstraction theo functional/binder model | Supplier, Function, Consumer, bindings, binder | Spring Cloud release train, binder implementation và test binder |
| Spring Integration | Messaging framework và adapter | MessageChannel, Gateway, channel adapter, endpoint | Integration version và adapter cụ thể |

### 2.1. Spring AMQP không phải JMS

Spring AMQP thường dùng RabbitMQ và mô hình AMQP: exchange, queue, binding, routing key. Ứng dụng có thể publish qua RabbitTemplate hoặc consume bằng @RabbitListener.

JMS là API messaging độc lập với giao thức broker. Ứng dụng làm việc với ConnectionFactory, JmsTemplate, MessageProducer, MessageConsumer hoặc listener container. JMS provider có thể là ActiveMQ Artemis hoặc sản phẩm khác hỗ trợ JMS.

Một ứng dụng Spring có thể dùng cả hai, nhưng dependency và test adapter khác nhau. Không thêm dependency JMS rồi kỳ vọng nó cung cấp RabbitTemplate, và cũng không dùng Spring AMQP test setup để xác minh JMS destination.

### 2.2. Spring Cloud Stream binder không đồng nghĩa raw Spring AMQP

Spring Cloud Stream cung cấp abstraction message-driven qua bindings và binder. Rabbit binder có thể dùng Spring AMQP ở phía dưới, nhưng test ứng dụng qua Stream test binder không chứng minh toàn bộ Rabbit topology hoặc cấu hình raw RabbitTemplate hoạt động đúng.

Tương tự, một hàm Consumer<Message<OrderCreated>> được test qua test binder không tự xác minh JMS JmsTemplate hay @JmsListener.

Trước khi chọn test mode, xác định ứng dụng đang gọi API nào:

- Raw Spring AMQP.
- JMS API thông qua Spring JMS.
- Spring Cloud Stream.
- Spring Integration adapter.
- Một lớp abstraction nội bộ bao bọc các API trên.

Contract verifier cần kiểm tra đúng integration boundary mà service thực sự dùng.

## 3. Compatibility baseline phải được xác định trước

Ghi lại các thành phần tối thiểu:

~~~text
Java runtime:
Spring Boot:
Spring Framework:
Spring Cloud release train:
Spring Cloud Contract:
Spring AMQP:
Spring JMS:
JMS API namespace:
Broker client:
Broker server:
Test framework:
Build tool:
~~~

Không điền version dựa vào ví dụ trên mạng hoặc chỉ pin riêng Spring Cloud Contract. Dùng dependency management của project và compatibility matrix tương ứng.

### 3.1. Spring Boot và Spring Cloud phải tương thích

Spring Cloud components thường được quản lý theo release train tương thích với một dải Spring Boot. Nếu nâng Boot mà giữ nguyên Spring Cloud Contract plugin/starter cũ, project có thể gặp lỗi ở compile, generated test, auto-configuration hoặc runtime.

Nguyên tắc:

1. Chọn Spring Boot version theo nền tảng Java và Spring Framework mà dự án hỗ trợ.
2. Chọn Spring Cloud release train tương thích với Boot version đó.
3. Dùng Spring Cloud BOM/release train để quản lý các Spring Cloud dependencies.
4. Chọn Spring Cloud Contract version thuộc bộ Spring Cloud tương ứng.
5. Kiểm tra Spring AMQP hoặc Spring JMS version được Boot dependency management quản lý.
6. Chỉ override dependency version khi có lý do, compatibility evidence và kiểm tra regression.

Không nâng riêng spring-cloud-contract-verifier hoặc plugin Maven lên một version tùy ý mà bỏ qua dependency management.

### 3.2. JMS namespace: javax.jms và jakarta.jms

Đây là điểm nâng cấp thường gây lỗi compile hoặc runtime.

- Các stack Spring Boot 2/Spring Framework 5 thường thuộc thế hệ javax.
- Spring Boot 3/Spring Framework 6 chuyển sang Jakarta EE namespace, trong đó JMS API là jakarta.jms.
- Broker client, Spring JMS integration và code application phải cùng namespace.

Một project không thể chỉ đổi import javax.jms thành jakarta.jms mà chắc chắn mọi thư viện tương thích. Broker client cũ có thể vẫn tham chiếu namespace cũ.

Ví dụ import thuộc hai thế hệ:

~~~java
// Legacy namespace
import javax.jms.ConnectionFactory;

// Jakarta namespace
import jakarta.jms.ConnectionFactory;
~~~

Hai kiểu ConnectionFactory trên là hai type khác nhau ở mức Java binary. Nếu một dependency được biên dịch với namespace cũ còn ứng dụng dùng namespace mới, có thể xảy ra ClassNotFoundException, NoClassDefFoundError, NoSuchMethodError hoặc lỗi wiring.

### 3.3. Spring AMQP cũng cần được kiểm tra theo Boot BOM

Spring AMQP không dùng JMS namespace để giao tiếp RabbitMQ. Tuy nhiên Spring AMQP, Spring Rabbit client và Spring Boot auto-configuration vẫn phải tương thích với nhau.

Không lấy một version Spring AMQP mới nhất rồi đặt đè vào project đang dùng Boot cũ nếu chưa kiểm tra compatibility. Hãy xem dependency tree và BOM thực tế thay vì chỉ xem version ghi trong một file POM.

## 4. Cách kiểm tra dependency và phiên bản được resolve

Khi project build thành công không có nghĩa mọi adapter messaging đều được đưa vào classpath. Cần kiểm tra dependency graph.

Với Maven, có thể dùng các lệnh chẩn đoán:

~~~bash
mvn help:effective-pom
mvn dependency:tree
~~~

Tập trung tìm:

- spring-cloud-contract-verifier và plugin tương ứng.
- spring-cloud-contract-stub-runner nếu consumer dùng Stub Runner.
- spring-rabbit/Spring AMQP và Rabbit Java client nếu dùng AMQP.
- spring-jms, JMS API và provider client nếu dùng JMS.
- Spring Cloud Stream binder nếu application dùng Stream.
- Test libraries và adapters liên quan.

Không suy luận rằng spring-boot-starter-amqp tự kéo theo một SCC AMQP verifier adapter. Cần xác định chính xác adapter mà Spring Cloud Contract version đang dùng cung cấp hoặc project tự triển khai.

### 4.1. Kiểm tra dependency tree có nhiều version

Ví dụ một project có thể vô tình resolve:

~~~text
spring-boot-starter-amqp
  -> spring-rabbit: version A
some-messaging-library
  -> spring-rabbit: version B
test-support
  -> spring-cloud-contract-verifier: version C
~~~

Nếu Maven mediation chọn version không tương thích, lỗi có thể chỉ xuất hiện lúc test context khởi động hoặc lúc listener được tạo.

Cách xử lý:

- Dùng BOM/dependency management để căn chỉnh version.
- Loại transitive dependency xung đột chỉ khi hiểu rõ nguồn kéo vào.
- Không dùng exclusion để che một lỗi thiếu adapter.
- Ghi lại resolved versions trong CI build report.
- Chạy test ở cả compile/test phase lẫn integration phase cần thiết.

## 5. Spring Cloud Contract hỗ trợ messaging qua adapter như thế nào?

Spring Cloud Contract tách mô tả contract khỏi cách gửi/nhận message. Generated provider tests và consumer stubs cần một cơ chế kết nối tới messaging technology thực tế.

Ở mức kiến trúc, cần xác minh các thành phần:

1. **Contract DSL:** mô tả message được nhận hoặc phát ra.
2. **Contract generator:** sinh provider-side test hoặc stub mapping.
3. **Message verifier/adapter:** gửi message vào provider hoặc lấy message output từ provider.
4. **Application wiring:** kết nối verifier tới channel, listener, template hoặc destination.
5. **Test infrastructure:** broker, in-memory binder, test channel hoặc test double.
6. **Provider state:** chuẩn bị dữ liệu và trạng thái để message được xử lý đúng.

Không phải mọi SCC release đều có cùng adapter, dependency và cách cấu hình cho Spring AMQP, JMS, Stream hay Integration. Cần kiểm tra tài liệu đúng version và test khả năng tích hợp thực tế.

### 5.1. Phân biệt adapter có sẵn với adapter tự triển khai

Nếu version toolchain có adapter phù hợp cho messaging technology của project, dùng đúng module/dependency và cấu hình theo tài liệu của version đó.

Nếu không có adapter trực tiếp:

- Có thể dùng Spring Integration hoặc một abstraction được hỗ trợ nếu nó đúng với đường đi của message trong ứng dụng.
- Có thể triển khai bridge theo MessageVerifier/API extension mà phiên bản Spring Cloud Contract cung cấp, nếu extension point đó được hỗ trợ.
- Có thể viết test adapter riêng cho message boundary, nhưng phải giữ rõ đây là custom integration.
- Không giả định việc project compile với Spring AMQP/JMS đồng nghĩa SCC generator đã biết cách publish/consume message.

Custom adapter cần kiểm tra serialization, destination mapping, headers, timeout, acknowledgement và cleanup; không chỉ gửi một chuỗi JSON.

### 5.2. Câu hỏi cần trả lời trước khi tuyên bố “được hỗ trợ”

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| SCC version có nhận message contract không? | Plugin/generator docs và generated source |
| Có adapter cho API đang dùng không? | Dependency/module hoặc custom verifier implementation |
| Adapter có hỗ trợ đúng AMQP/JMS namespace không? | Compile/runtime compatibility với dependency graph |
| Có publish được message theo destination cần thiết không? | Test message gửi vào endpoint/provider |
| Có nhận/consume được output message không? | Test output channel/destination |
| Headers và payload có được kiểm tra không? | Assertions/generated verifier behavior |
| Provider state có chạy trước interaction không? | Generated test lifecycle và state setup |
| Test có dùng broker thật hay test binder? | Test target/configuration rõ ràng |
| CI có thực sự chạy generated tests không? | Test report và failure behavior |

Một tuyên bố hỗ trợ chỉ dựa trên dependency đã thêm vào POM là chưa đủ.

## 6. Mô tả message contract: payload, headers và destination

Ví dụ event OrderCreated:

~~~json
{
  "eventId": "evt-42",
  "orderId": "order-42",
  "customerId": "customer-17",
  "totalMinor": 398000,
  "currency": "VND"
}
~~~

Các headers có thể gồm:

~~~text
contentType: application/json
eventType: OrderCreated
schemaVersion: 2
correlationId: corr-42
tenantId: tenant-demo
~~~

Một contract đầy đủ nên xem xét:

- **Destination:** queue/topic/channel hoặc logical name.
- **Payload:** field names, types, required/optional/null.
- **Headers:** content type, event type, schema version, correlation metadata.
- **Serialization:** JSON, Avro hoặc format thực tế.
- **Routing:** exchange/routing key, JMS destination, topic subscription hoặc binder binding.
- **Delivery behavior:** acknowledgement, redelivery, ordering và duplicate handling khi thuộc boundary.
- **Failure behavior:** reject, retry, dead-letter hoặc error channel theo policy.

### 6.1. Không nhầm destination logic và physical destination

Consumer có thể chỉ phụ thuộc logical destination như orders.created. Trong deployment, logical destination có thể được map tới exchange/queue cụ thể.

Contract cần mô tả đúng mức abstraction mà consumer sở hữu. Nếu consumer thực sự cấu hình routing key hoặc queue name, chúng có thể là một phần contract. Nếu topology vật lý do platform quản lý và được ẩn sau binder, không nhất thiết khóa tên queue nội bộ vào contract.

### 6.2. Payload đúng nhưng header sai vẫn có thể phá consumer

Ví dụ payload hợp lệ nhưng contentType bị đổi sang text/plain, consumer converter có thể không deserialize JSON. Tương tự, eventType hoặc schema version sai có thể khiến consumer chọn sai handler.

Do đó, đừng chỉ assert JSON body. Test cần kiểm tra các headers mà consumer/provider thực sự dựa vào.

## 7. Kiểm tra Spring AMQP theo phiên bản

Spring AMQP thường dùng RabbitMQ. Ứng dụng có thể publish bằng RabbitTemplate và consume bằng @RabbitListener.

Ví dụ publisher:

~~~java
@Service
class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publish(OrderCreated event) {
        rabbitTemplate.convertAndSend(
            "orders.exchange",
            "orders.created",
            event
        );
    }
}
~~~

Ví dụ listener:

~~~java
@Component
class InventoryOrderListener {

    @RabbitListener(queues = "inventory.orders")
    void onOrderCreated(OrderCreated event) {
        // Process event and update inventory
    }
}
~~~

Đây là ví dụ Spring AMQP; cấu hình exchange, queue, binding, converter và error handling phụ thuộc ứng dụng. Một message contract test nên xác minh đúng publisher/listener boundary, không chỉ gọi method Java trực tiếp.

### 7.1. Kiểm tra version stack AMQP

Xác nhận:

- Spring Boot version và dependency management.
- Spring AMQP/Spring Rabbit version được resolve.
- Rabbit Java client version.
- RabbitMQ server version hoặc image version trong Testcontainers.
- Spring Cloud Contract verifier/plugin version.
- Adapter messaging mà generated tests sử dụng.
- Jackson/converter configuration và message payload type.

Nếu project dùng Spring Cloud Stream Rabbit binder, thêm version binder và binder test support vào baseline. Đừng nhầm test binder của Stream với việc test RabbitTemplate trực tiếp.

### 7.2. Test với broker thật bằng Testcontainers

Khi cần kiểm tra topology, exchange, queue, routing key, acknowledgement hoặc broker client behavior, dùng RabbitMQ test instance có version pin:

~~~java
@Testcontainers
@SpringBootTest
class RabbitOrderContractIT {

    @Container
    static RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:PINNED_TEST_VERSION");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }
}
~~~

PINNED_TEST_VERSION là placeholder; chọn image version tương thích với môi trường và Spring AMQP client của dự án. Không dùng tag latest trong CI nếu cần tái lập.

Test này có thể kiểm tra connection, exchange/queue declaration và message delivery qua broker. Cần thêm fixture, publisher/listener assertions, cleanup và timeout. Việc container chạy được không tự chứng minh contract body/headers đúng.

### 7.3. Khi nào dùng test channel thay broker thật?

Nếu mục tiêu là xác minh mapping logic của publisher/listener hoặc generated contract interaction mà không cần Rabbit topology, test channel/in-memory adapter có thể nhanh hơn.

Nhưng test channel không chứng minh:

- Exchange tồn tại và binding route đúng.
- Rabbit permissions cho virtual host/queue đúng.
- Broker delivery/ack/requeue behavior.
- Serialization qua Rabbit client thực.
- Connection recovery và network behavior.

Giữ ít nhất một integration suite với broker thật khi các hành vi này có ý nghĩa với hệ thống.

## 8. Kiểm tra JMS theo phiên bản

JMS cung cấp API chung để gửi/nhận message. Trong Spring, thường dùng JmsTemplate, @JmsListener và ConnectionFactory.

Ví dụ producer:

~~~java
@Service
class ShipmentEventPublisher {

    private final JmsTemplate jmsTemplate;

    ShipmentEventPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    void publish(ShipmentCreated event) {
        jmsTemplate.convertAndSend("shipments.created", event);
    }
}
~~~

Ví dụ listener:

~~~java
@Component
class ShipmentListener {

    @JmsListener(destination = "shipments.created")
    void receive(ShipmentCreated event) {
        // Handle shipment event
    }
}
~~~

Ví dụ dùng API Spring JMS; broker provider, destination type, converter và transaction mode cần cấu hình đúng.

### 8.1. Kiểm tra JMS API namespace và provider

Trước khi viết contract test, xác định:

- Ứng dụng dùng javax.jms hay jakarta.jms.
- Spring Boot/Spring Framework version nào quản lý Spring JMS.
- Broker client version nào tương thích với namespace đó.
- Broker là ActiveMQ Artemis, IBM MQ hay provider khác.
- Test dùng embedded/test broker, Testcontainers hay mock connection factory.
- SCC adapter có thể làm việc với JMS API/provider đó không.

Không chỉ kiểm tra spring-jms có trong dependency tree. JMS provider client và adapter contract test cũng phải tương thích.

### 8.2. Test JMS với broker test instance

Khi cần xác minh queue/topic, message headers, delivery mode, acknowledgement hoặc selector behavior, chạy broker test instance tương thích.

Ví dụ cấu trúc test:

~~~java
@SpringBootTest
class ShipmentJmsContractIT {

    @Autowired
    JmsTemplate jmsTemplate;

    @Test
    void publishesShipmentCreatedMessage() {
        ShipmentCreated event =
            new ShipmentCreated("ship-42", "order-42");

        jmsTemplate.convertAndSend("shipments.created", event);

        // Receive from a test destination or observe through
        // a test consumer configured for this interaction.
    }
}
~~~

Đây là khung minh họa, chưa phải test hoàn chỉnh: cần destination độc lập, timeout receive, assertions cho body/headers và cleanup. Nếu test publisher gửi vào queue dùng chung, message có thể bị consumer application nhận trước test observer. Hãy cô lập destination hoặc kiểm soát listener lifecycle.

### 8.3. JMS queue và topic có semantics khác nhau

- **Queue:** một message thường được phân phối tới một consumer trong competing consumers model.
- **Topic:** message được fan-out tới subscriptions theo subscription/durable subscription policy.

Một test dùng queue không chứng minh topic behavior. Nếu contract yêu cầu broadcast hoặc durable subscription, phải test đúng destination type và subscription setup.

### 8.4. Transaction và acknowledgement

JMS listener có thể chạy với transaction. Test cần xác định:

- Message được ACK khi handler thành công ở thời điểm nào?
- Exception có rollback và redelivery không?
- Có giới hạn redelivery hoặc dead-letter policy không?
- Message có thể bị xử lý nhiều lần không?
- Handler có idempotent không?

Contract payload test không tự xác minh các semantics vận hành này. Dùng integration tests riêng cho transaction/ack/retry khi consumer phụ thuộc.

## 9. So sánh AMQP và JMS khi chọn test adapter

| Tiêu chí | Spring AMQP | JMS/Spring JMS |
| --- | --- | --- |
| Mô hình phổ biến | Exchange, queue, binding, routing key | Queue, topic, subscription |
| API gửi | RabbitTemplate | JmsTemplate |
| API nhận | @RabbitListener | @JmsListener |
| Broker ví dụ | RabbitMQ | ActiveMQ Artemis, IBM MQ |
| Protocol/API | AMQP qua Rabbit client | JMS API qua provider client |
| Destination semantics | Exchange/queue/routing | Queue/topic/subscription |
| Namespace issue | Không phải JMS javax/jakarta | Phải đồng bộ javax.jms hoặc jakarta.jms |
| Test infrastructure | Rabbit test broker/Testcontainers | JMS provider test broker/Testcontainers |
| Những gì test binder có thể bỏ qua | Exchange/queue topology, broker permissions | Provider-specific destination, selectors, transaction behavior |

Không nên chọn AMQP hay JMS chỉ dựa trên việc một thư viện contract test có sample code. Chọn theo transport mà application dùng và xác nhận adapter có hỗ trợ version thực tế.

## 10. Contract DSL cho message trong Spring Cloud Contract

Spring Cloud Contract có thể mô tả message interactions bằng DSL. Cấu trúc chính xác phụ thuộc version, nhưng về ý nghĩa có thể phân biệt:

- Input message: message mà provider nhận và xử lý.
- Trigger: hành động/test setup kích hoạt message flow.
- Output message: message mà provider phát ra.
- Destination/channel: nơi message được gửi hoặc nhận.
- Body/headers: dữ liệu và metadata cần kiểm tra.

Ví dụ mang tính khái niệm cho provider phát event sau khi nhận command:

~~~groovy
Contract.make {
    label("order-created")

    input {
        messageFrom("orders.create")
        messageBody([
            orderId: "order-42",
            customerId: "customer-17"
        ])
        messageHeaders {
            header("contentType", "application/json")
        }
    }

    outputMessage {
        sentTo("orders.created")
        body([
            eventId: "evt-42",
            orderId: "order-42",
            status: "CREATED"
        ])
        headers {
            header("contentType", "application/json")
        }
    }
}
~~~

Đây là phác thảo ý nghĩa, không bảo đảm tên method hoặc syntax áp dụng nguyên xi cho mọi SCC release. Một số contract có thể dùng triggeredBy(...) để gọi method test setup thay vì gửi input message trực tiếp. Cần dùng DSL reference của đúng SCC version và kiểm tra generated test source.

### 10.1. HTTP DSL không tự biến thành message DSL

Không lấy một HTTP contract có request, response, urlPath rồi đổi urlPath thành queue name. Message contracts không có HTTP status code hay URL path theo cùng nghĩa.

Thay vào đó, mô tả:

- Message source/destination.
- Payload.
- Headers.
- Trigger/state.
- Expected output message hoặc side effect quan sát được.

### 10.2. Generated tests cần biết cách gửi/nhận message

Contract source chỉ mô tả interaction. Generated provider test cần một adapter để:

- Publish input message đến đúng channel/destination, nếu provider nhận input.
- Kích hoạt provider state hoặc trigger method nếu contract dùng trigger.
- Consume output message từ đúng destination.
- So khớp payload và headers.
- Chờ trong thời gian giới hạn.
- Cleanup message/broker state để interactions không ảnh hưởng nhau.

Nếu adapter không có trong dependency graph, generated code có thể không compile hoặc test context không tạo được verifier. Đây là lý do phải xác nhận hỗ trợ Spring AMQP/JMS theo phiên bản, không chỉ theo cú pháp contract.

## 11. Test binder, in-memory channel và broker thật

Ba loại hạ tầng thường bị gọi chung là “message test”, nhưng bằng chứng khác nhau.

| Hạ tầng | Kiểm tra tốt | Không tự chứng minh |
| --- | --- | --- |
| In-memory channel/test binder | Payload mapping, function logic, basic headers | Broker topology, network, provider-specific semantics |
| Mock/stub adapter | Nhánh xử lý theo message/exception đã định | Message thực sự được publish/consume qua client |
| Real broker test | Connection, destination, routing, converter, acknowledgement và một phần retry | Production cluster, network policy và mọi failure mode phân tán |

### 11.1. Dùng test binder khi application dùng Spring Cloud Stream

Test binder có thể giúp test function/binding logic nhanh. Nhưng nếu production binder là RabbitMQ, test binder không chứng minh exchange, queue, routing key, DLQ hoặc Rabbit permissions đúng.

Nếu contract yêu cầu chỉ một payload/header behavior, test binder có thể đủ ở một tầng. Nếu yêu cầu có routing/broker semantics, bổ sung test với binder/broker tương ứng.

### 11.2. Dùng broker thật có chọn lọc

Broker thật hữu ích khi thay đổi liên quan đến:

- Queue/topic/exchange declaration.
- Routing/binding hoặc selectors.
- Serialization/converter thực.
- Acknowledgement, transaction và redelivery.
- Dead-letter routing.
- Broker client upgrade.
- Connection recovery hoặc security credentials.

Không cần khởi động broker thật cho mọi unit test. Dùng nhiều tầng test để phản hồi nhanh mà vẫn có bằng chứng tích hợp cần thiết.

## 12. Provider state và cô lập message test data

Provider state cần chuẩn bị điều kiện để message handler tạo kết quả mong đợi.

Ví dụ state:

~~~text
Given:
  order-42 exists and is awaiting inventory reservation

When:
  provider receives OrderCreated for order-42

Then:
  provider emits InventoryReservationRequested
  message contains orderId=order-42
  message has schemaVersion=2
~~~

Một provider state tốt:

- Tạo fixture theo ID riêng cho interaction.
- Có thể chạy lặp lại.
- Không phụ thuộc message từ test trước.
- Không dùng queue/topic dùng chung nếu có consumer nền.
- Reset database/cache và test broker state.
- Không dùng thời gian/random values làm exact matcher nếu không kiểm soát.

### 12.1. Dọn queue trước và sau interaction

Nếu một queue đã có message từ test trước, consumer test có thể đọc nhầm response cũ và pass sai. Nếu listener application chạy song song với test observer, message có thể bị listener lấy mất.

Giải pháp:

- Dùng queue riêng cho test case hoặc unique correlation ID.
- Purge/reset destination trong setup khi an toàn và phù hợp.
- Tắt listener nền khi test chỉ muốn quan sát publisher.
- Dùng routing key/destination riêng cho từng suite.
- Cleanup message sau khi assert.
- Không purge shared queue nếu có test khác đang chạy.

### 12.2. Correlation ID và message identity

Khi message asynchronous, test không nên chỉ chờ “có một message”. Nó cần xác định đúng message thuộc interaction.

Dùng correlation ID, business key hoặc event ID phù hợp:

~~~text
correlationId: contract-test-42
eventId: evt-contract-42
orderId: order-contract-42
~~~

Matcher có thể kiểm tra correlation ID exact nếu fixture cố định, hoặc kiểm tra pattern/type nếu giá trị do hệ thống tạo. Tránh matcher quá rộng khiến message của test khác được nhận nhầm.

## 13. Serialization và schema evolution

Message payload thường được serialize trước khi publish và deserialize ở consumer. Contract cần xem xét JSON property naming, number types, enum values, date/time formats, nullability và schema version.

Ví dụ thay đổi:

~~~json
{
  "orderId": "order-42",
  "totalMinor": 398000,
  "currency": "VND"
}
~~~

Thêm field mới:

~~~json
{
  "orderId": "order-42",
  "totalMinor": 398000,
  "currency": "VND",
  "source": "mobile"
}
~~~

Thêm field có thể tương thích nếu consumer bỏ qua field không biết và schema/serializer cho phép. Nhưng không mặc định mọi consumer đều tolerant:

- Consumer dùng strict schema validation có thể từ chối field mới.
- Constructor/record mapping có thể yêu cầu đầy đủ properties.
- Enum mới có thể khiến deserialization fail.
- Đổi totalMinor từ number sang string là thay đổi kiểu phá vỡ.
- Đổi tên field hoặc timezone format có thể làm consumer hiểu sai.

### 13.1. Kiểm tra headers cũng là schema

Headers như eventType, schemaVersion, contentType và correlation metadata là một phần của message contract nếu consumer dựa vào chúng.

Không chỉ test payload JSON rồi bỏ qua content type. Một message có body hợp lệ nhưng header type sai có thể được converter xử lý khác.

### 13.2. JSON converter và custom serializer

Spring AMQP và Spring JMS có converter khác nhau tùy cấu hình. Nếu production dùng Jackson converter với naming strategy hoặc custom modules, test nên dùng cùng cấu hình hoặc một integration test chứng minh serialization thực.

Không tạo expected JSON bằng cùng một serializer implementation rồi chỉ so object nội bộ; như vậy có thể bỏ qua lỗi wire format.

## 14. Acknowledgement, retry và dead-letter

Contract payload thường không bao phủ toàn bộ delivery semantics. Nếu consumer/provider phụ thuộc behavior vận hành, cần thêm integration tests.

### 14.1. Acknowledgement

Với AMQP, listener acknowledgement mode ảnh hưởng khi nào broker coi message đã được xử lý. Với JMS, acknowledgement/session transaction cũng có semantics riêng.

Test cần xác định:

- Message handler thành công thì message được ACK/commit lúc nào?
- Handler throw exception thì message bị requeue, rollback hay reject?
- Có thể xử lý lặp không?
- Có giới hạn redelivery không?
- Duplicate event có làm side effect hai lần không?

### 14.2. Retry và dead-letter

Một message lỗi có thể được retry theo backoff rồi chuyển sang dead-letter queue/topic. Test với broker thật phù hợp để kiểm tra policy thực tế của broker/client.

Đừng đưa toàn bộ retry timing vào consumer contract nếu consumer không quan sát nó. Nhưng nếu hệ thống cam kết event không bị mất hoặc có DLQ để vận hành, cần integration/operational tests cho behavior đó.

### 14.3. Idempotency

Message delivery thường có thể lặp lại. Consumer nên xử lý duplicate event an toàn khi semantics hệ thống yêu cầu at-least-once delivery.

Một test có thể gửi cùng eventId hai lần và xác minh chỉ tạo một logical side effect. Đây thường là business/integration invariant bổ sung bên cạnh message shape contract.

## 15. Cấu hình test dependency theo phiên bản

Không có một bộ dependency duy nhất dùng chung cho mọi stack AMQP/JMS. Xây dựng test dependency set từ compatibility baseline.

### 15.1. Ví dụ nhóm dependency cho Spring AMQP

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
~~~

Đây chỉ là các thành phần nền minh họa, không khẳng định chỉ hai dependency này đã cung cấp adapter SCC cho RabbitMQ. Cần bổ sung test support/adapter đúng version hoặc custom integration đã được kiểm chứng. Spring Boot dependency management nên quản lý Spring AMQP và Rabbit client khi có thể.

### 15.2. Ví dụ nhóm dependency cho JMS

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
~~~

Dependency broker starter chỉ là ví dụ cho một JMS provider cụ thể. Nếu dùng ActiveMQ Artemis, IBM MQ hoặc provider khác, chọn starter/client phù hợp và namespace tương thích với Spring Boot generation.

Không giả định spring-cloud-contract-verifier tự động thêm JMS broker client hay adapter. Kiểm tra transitive dependencies, generated test source và runtime context.

### 15.3. Dependency management nên có một nguồn version

Một cấu trúc POM nên để BOM quản lý version tương thích thay vì khai báo độc lập mọi dependency:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-dependencies</artifactId>
      <version>PROJECT_BOOT_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>PROJECT_CLOUD_TRAIN</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Các placeholder phải được thay bằng cặp version được Spring Cloud compatibility matrix hỗ trợ. Nếu dùng parent Spring Boot POM, tránh import lại cùng BOM không cần thiết. Mục đích là có version alignment rõ ràng, không phải copy POM này vào project mà chưa đối chiếu.

## 16. Quy trình kiểm tra hỗ trợ theo version

Khi một team hỏi “SCC có hỗ trợ Spring AMQP/JMS version của chúng ta không?”, thực hiện quy trình có bằng chứng:

1. Ghi Spring Boot, Framework, Cloud train, SCC, AMQP/JMS API, broker client và broker server versions.
2. Đối chiếu Spring Cloud release train với Spring Boot.
3. Kiểm tra SCC version có message contract DSL/generator tương ứng.
4. Xác định adapter messaging thực tế được dùng hoặc extension point có thể triển khai.
5. Kiểm tra adapter dùng javax.jms hay jakarta.jms nếu là JMS.
6. Compile một contract nhỏ có input/output message.
7. Xem generated test source để xác nhận adapter/destination được gọi.
8. Chạy test với test binder/mock channel để xác minh logic nhanh.
9. Chạy ít nhất một integration test với broker tương ứng nếu topology/delivery behavior thuộc yêu cầu.
10. Cố ý làm payload/header/destination sai để chứng minh test có thể fail.
11. Xác nhận CI phát hiện test không được sinh hoặc không được chạy.
12. Ghi lại compatibility result cùng dependency versions và lý do chọn adapter.

### 16.1. Kết quả kiểm tra nên phân loại rõ

Không chỉ ghi “supported” hoặc “unsupported”. Dùng phân loại cụ thể:

| Kết quả | Ý nghĩa |
| --- | --- |
| Supported by tested adapter | Có adapter đúng version, generated test chạy và xác minh message boundary |
| Supported through framework abstraction | Test dùng Spring Integration/Stream abstraction, chưa xác minh raw broker API |
| Custom adapter required | SCC không có adapter trực tiếp phù hợp; team triển khai và sở hữu bridge |
| Compile-only | Dependency compile nhưng chưa chứng minh runtime test |
| Not compatible | Namespace/version/API mismatch khiến adapter không hoạt động |
| Not verified | Chưa có test evidence; không tuyên bố được hỗ trợ |

Ví dụ ghi nhận:

~~~text
Stack: Spring Boot PINNED_BOOT_VERSION, Spring Cloud PINNED_CLOUD_TRAIN
Contract tool: Spring Cloud Contract PINNED_SCC_VERSION
Messaging API: Spring AMQP
Broker: RabbitMQ PINNED_TEST_IMAGE
Adapter: ADAPTER_NAME_AND_VERSION
Transport test: broker-backed integration test
Result: Supported by tested adapter
Evidence: generated provider test + consumer message assertion
~~~

Đây là mẫu report, không phải kết quả mặc định cho mọi project.

## 17. Đưa message contract tests vào Maven lifecycle và CI

Một pipeline có thể tách test theo chi phí:

~~~text
validate / compile
    |
    v
unit tests
    |
    v
generated message contract tests
    |
    v
broker-backed integration tests
    |
    v
verify
    |
    v
publish verification/build artifacts
~~~

Ví dụ tổ chức:

- Unit tests kiểm tra mapping/handler logic nhanh.
- Generated SCC tests chạy ở phase test nếu không cần broker ngoài.
- Broker-backed integration tests dùng suffix IT và Failsafe khi cần Testcontainers hoặc broker test service.
- mvn verify đi qua integration-test và verify theo cấu hình Failsafe.
- Stub publication chỉ diễn ra sau khi provider contract tests bắt buộc PASS.

Không gắn test cần RabbitMQ/JMS broker thật vào mọi mvn test nếu điều đó khiến developer loop chậm không cần thiết. Nhưng CI release vẫn phải chạy required broker-backed checks nếu release policy cần chúng.

### 17.1. Không nhầm test pass với publish result

Nếu test đã chạy nhưng kết quả không được publish/ghi nhận đúng version, compatibility dashboard hoặc release gate có thể không có bằng chứng.

Với Pact message contracts, cần publish Pact artifact và provider verification results theo Pact workflow/version. Với Spring Cloud Contract, cần quản lý contract source, generated test reports và stub artifacts theo Maven repository workflow. Hai hệ có thể phối hợp nhưng không tự động chuyển đổi artifact cho nhau.

## 18. Troubleshooting theo lớp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| ClassNotFoundException cho javax.jms hoặc jakarta.jms | API namespace không khớp với provider client | Kiểm tra Boot generation, imports và dependency tree |
| NoSuchMethodError ở Spring AMQP | Version mismatch giữa Boot, Spring AMQP và client | Kiểm tra BOM và resolved versions |
| SCC generated test không compile | Thiếu messaging adapter hoặc API mismatch | Xem generated source và test classpath |
| Contract source parse được nhưng không có message test | Generator không nhận message contract/source location | Kiểm tra plugin discovery và generated source count |
| Test compile nhưng không có message đến consumer | Destination/binding/adapter sai hoặc broker không sẵn sàng | Kiểm tra route, queue/topic và logs |
| Message có body đúng nhưng consumer reject | Header/content type/schema version sai | Assert headers và converter config |
| Rabbit listener không nhận message | Exchange/queue/binding/routing key sai | Test topology với broker thật |
| JMS listener không nhận message | Destination type, selector hoặc subscription sai | Kiểm tra queue/topic và provider config |
| Test đọc nhầm message cũ | Queue dùng chung, cleanup thiếu | Dùng destination/correlation riêng |
| Test timeout ngẫu nhiên | Listener startup race hoặc timeout quá thấp | Chờ readiness và dùng bounded polling |
| Message bị xử lý hai lần | Redelivery/ack semantics hoặc duplicate delivery | Test idempotency và broker configuration |
| Test binder pass nhưng Rabbit production fail | Binder không mô phỏng topology/client thật | Bổ sung Rabbit broker integration test |
| JMS test pass với mock connection factory nhưng broker fail | Chỉ kiểm tra call API | Thêm test với JMS provider thật |
| Provider state không nhìn thấy dữ liệu | Transaction chưa commit hoặc async timing | Kiểm tra state setup, transaction và polling |
| CI không có verification evidence | Không publish result/version đúng | Kiểm tra report/publish step |

### 18.1. Chẩn đoán theo thứ tự

Khi test fail, kiểm tra lần lượt:

1. Dependency/version compatibility.
2. Generated test có đúng adapter không.
3. Spring application context và listener container có khởi động không.
4. Broker endpoint/credentials/destination có đúng không.
5. Serialization và headers.
6. Provider state, transaction và fixture.
7. Acknowledgement/retry/dead-letter behavior.
8. CI publication và version metadata.

Đừng sửa contract matcher lỏng hơn chỉ để test pass nếu nguyên nhân là dependency mismatch hoặc message đang đi sai destination.

## 19. Các lỗi thiết kế nên tránh

### 19.1. Gọi mọi messaging là AMQP

JMS và AMQP là các API/protocol khác nhau. Chọn adapter theo công nghệ ứng dụng thực sự dùng.

### 19.2. Dùng test binder để khẳng định broker thật tương thích

Test binder có thể xác minh function logic nhưng không chứng minh Rabbit exchange, queue, binding hoặc JMS provider behavior.

### 19.3. Chỉ kiểm tra payload

Consumer có thể cần contentType, event type, schema version hoặc correlation ID. Headers là phần contract khi behavior phụ thuộc chúng.

### 19.4. Cho rằng thêm starter là đủ

Starter chỉ đưa một phần stack vào classpath. SCC adapter, verifier integration, broker client, test support và namespace vẫn phải tương thích.

### 19.5. Không phân biệt javax.jms với jakarta.jms

Đây là binary API khác nhau. Đừng dùng dependency exclusion hoặc đổi import một cách máy móc mà không xác minh broker provider.

### 19.6. Dùng queue dùng chung cho nhiều test song song

Tests có thể nhận message của nhau, timeout hoặc pass giả. Dùng destination/correlation độc lập và cleanup rõ.

### 19.7. Đưa delivery guarantees vào body contract

At-least-once, acknowledgement, redelivery và ordering là behavior của messaging infrastructure/application. Chúng cần integration tests phù hợp, không thể chứng minh chỉ bằng JSON schema.

### 19.8. Chỉ publish stub mà bỏ qua provider verification

Stub có thể phản ánh contract source trong khi provider implementation thực tế không tuân thủ. Chạy generated provider tests trên implementation.

## 20. Bài tập thực hành

Bạn có hai dịch vụ Java/Spring:

- checkout-service phát OrderCreated.
- inventory-service nhận event và tạo yêu cầu giữ hàng.

Nhóm đang cân nhắc dùng Spring AMQP/RabbitMQ hoặc JMS.

### Phần A — Kiểm tra compatibility

1. Ghi version Spring Boot, Spring Cloud train, Spring Cloud Contract, Java và build tool.
2. Xác định application dùng raw Spring AMQP, JMS hay Spring Cloud Stream.
3. Nếu chọn JMS, xác định namespace javax.jms hoặc jakarta.jms.
4. Kiểm tra broker client và broker server versions.
5. Kiểm tra dependency tree để tìm SCC messaging adapter và version conflict.
6. Phân loại trạng thái hỗ trợ: tested adapter, framework abstraction, custom adapter, compile-only hoặc chưa verified.

### Phần B — Viết message contract

7. Mô tả destination và payload cho OrderCreated.
8. Thêm headers contentType, eventType, schemaVersion và correlationId.
9. Xác định required/optional fields và matcher.
10. Tạo provider state để order-42 ở trạng thái có thể xử lý.
11. Xác minh generated test gửi message đúng destination hoặc kích hoạt đúng provider method.
12. Xác minh output event nếu contract có quy định.

### Phần C — Test hạ tầng và CI

13. Chạy một test nhanh với in-memory channel/test binder nếu kiến trúc cho phép.
14. Chạy RabbitMQ test instance nếu dùng Spring AMQP và topology thuộc yêu cầu.
15. Chạy JMS test broker tương thích nếu dùng JMS.
16. Gửi duplicate message và kiểm tra idempotency.
17. Mô phỏng handler exception và kiểm tra retry/ack/dead-letter theo policy.
18. Cô lập destination và correlation ID để test song song không nhận nhầm message.
19. Chạy generated provider tests trong CI và fail nếu không có test được sinh.
20. Publish verification/build evidence gắn với immutable provider version.

**Tiêu chí đạt:** team xác định được toolchain/version tương thích; biết adapter nào xác minh đúng Spring AMQP hoặc JMS boundary; phân biệt test binder với broker thật; kiểm tra payload, headers, destination và delivery behavior cần thiết; đồng thời giữ provider verification và CI evidence rõ ràng.

## 21. Checklist trước khi tuyên bố AMQP/JMS được hỗ trợ

### Compatibility

- [ ] Spring Boot và Spring Cloud release train tương thích.
- [ ] Spring Cloud Contract plugin/verifier được quản lý theo release train phù hợp.
- [ ] Spring AMQP hoặc Spring JMS version được xác định từ dependency management.
- [ ] JMS API namespace phù hợp với Spring/Broker client.
- [ ] Broker client và broker test image được pin.
- [ ] Dependency tree không có xung đột API nghiêm trọng.

### Contract adapter

- [ ] Contract DSL mô tả đúng input/output message.
- [ ] Adapter/MessageVerifier thực sự hỗ trợ API mà application dùng.
- [ ] Generated test source cho thấy đúng destination/channel.
- [ ] Payload, headers, content type và schema version được kiểm tra.
- [ ] Provider state chạy đúng và dữ liệu được cô lập.
- [ ] Nếu custom adapter, team sở hữu implementation và test compatibility của nó.

### Test infrastructure

- [ ] Test binder/mock channel được phân biệt với broker thật.
- [ ] Có broker-backed integration test khi topology/delivery behavior quan trọng.
- [ ] Queue/topic/destination được cô lập.
- [ ] Correlation ID giúp xác định đúng message.
- [ ] Acknowledgement/retry/dead-letter được test riêng nếu thuộc yêu cầu.
- [ ] Cleanup và transaction boundary được xử lý.

### CI/CD

- [ ] Generated tests thực sự chạy trong Maven/Gradle lifecycle.
- [ ] CI fail khi required message tests không được sinh hoặc không được chạy.
- [ ] Version dependencies và broker image có thể tái lập.
- [ ] Provider verification result được gắn với immutable version.
- [ ] Stub/Pact artifacts được publish sau khi test bắt buộc PASS.
- [ ] Không tuyên bố hỗ trợ chỉ từ việc dependency compile thành công.

## Tổng kết

**Kiểm tra hỗ trợ Spring AMQP hoặc JMS phải dựa trên toàn bộ compatibility baseline và adapter thực sự chạy trong contract test.** Spring AMQP với RabbitMQ, JMS với provider client, Spring Cloud Stream binder và Spring Integration là các integration paths khác nhau. Spring Boot/Spring Cloud/Spring Cloud Contract version, broker client, JMS namespace và test adapter phải tương thích; dependency có mặt trong POM chưa chứng minh generated message verification hoạt động. Dùng test binder cho phản hồi nhanh, broker test instance khi cần kiểm tra topology/delivery, và provider state/fixtures được cô lập. Chỉ kết luận “được hỗ trợ” sau khi generated tests chạy được, kiểm tra đúng message boundary và CI ghi nhận bằng chứng với version có thể truy vết.
