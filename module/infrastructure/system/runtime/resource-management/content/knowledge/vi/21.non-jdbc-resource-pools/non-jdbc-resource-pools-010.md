# Quản lý Redis client, message broker client và session theo API

Redis client, message broker client và session đều có thể giữ socket, buffer, thread, subscription hoặc trạng thái giao thức trong thời gian dài. Tuy nhiên, mỗi thư viện định nghĩa cách chia sẻ và vòng đời khác nhau. Có object được thiết kế thread-safe để dùng chung toàn ứng dụng; có object chỉ được một thread sở hữu; có object phải được mượn từ pool rồi trả lại; có object đại diện một phiên làm việc mang trạng thái và không thể dùng đồng thời.

Vì vậy, không áp dụng một quy tắc chung như “mỗi request tạo một client” hoặc “mọi connection đều đưa vào pool”. Cần đọc concurrency contract và lifecycle contract của đúng API: object nào được chia sẻ, object nào cần owner riêng, thao tác close có đóng tài nguyên vật lý hay trả lease, và lỗi kết nối có làm object cũ mất hiệu lực hay không.

## 1. Phân biệt client, connection và session

Tên gọi giữa các thư viện không đồng nhất. Một ứng dụng có thể có nhiều lớp tài nguyên:

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| Client | Cấu hình, quản lý transport, factory và tài nguyên dùng chung | RedisClient, KafkaProducer, RabbitMQ ConnectionFactory |
| Physical connection | Socket/TCP/TLS kết nối đến server | Redis TCP connection, broker connection |
| Session/channel | Ngữ cảnh giao tiếp hoặc đơn vị thao tác có trạng thái | JMS Session, RabbitMQ Channel, Redis connection có transaction state |
| Producer/consumer | Endpoint gửi hoặc nhận message | KafkaConsumer, JMS MessageConsumer |
| Subscription | Đăng ký nhận event/message | Redis Pub/Sub subscription, broker consumer subscription |
| Lease/handle | Quyền sử dụng tạm thời một resource do pool cấp | Jedis mượn từ JedisPool, channel lease từ custom pool |

Không phải API nào cũng có đủ các lớp trên. Một Redis connection có thể trực tiếp là session giao tiếp; Kafka producer không được gọi là session; RabbitMQ Channel là đơn vị giao tiếp logic chạy trên một Connection. Hãy dùng đúng thuật ngữ trong thư viện đang dùng.

### 1.1. Bốn câu hỏi trước khi chia sẻ một object

Với mỗi object, hãy trả lời:

1. API có cam kết thread-safe không?
2. Nhiều caller có thể thực hiện operation đồng thời trên cùng instance không?
3. close/shutdown giải phóng tài nguyên vật lý, trả object về pool hay chỉ kết thúc một subscription?
4. Sau timeout, network failure hoặc protocol error, object còn dùng được không?

Nếu chưa rõ, mặc định không chia sẻ object mutable giữa các thread cho đến khi kiểm tra tài liệu và test concurrency. Một object có method thread-safe không có nghĩa mọi operation trên object đó có thể chạy song song mà không ảnh hưởng semantics.

## 2. Phân loại ownership và lifecycle

Một cách thiết kế dễ vận hành là gán owner duy nhất cho từng lớp:

| Tài nguyên | Owner thường gặp | Vòng đời |
| --- | --- | --- |
| Redis client | Application/service | Tạo khi khởi động, đóng khi application dừng |
| Redis connection thread-safe | Component hoặc client lifecycle | Reuse theo contract; đóng khi owner kết thúc |
| Jedis instance mượn từ pool | Caller đang giữ lease | Mượn trong scope ngắn, close để trả pool |
| KafkaProducer | Application/service | Chia sẻ, flush/drain rồi close khi shutdown |
| KafkaConsumer | Một consumer loop/thread | Tạo và dùng trong owner thread, dừng rồi close |
| RabbitMQ Connection | Application/service | Chia sẻ và giữ lâu dài |
| RabbitMQ Channel | Worker/consumer hoặc lease | Không dùng đồng thời tùy tiện; close khi owner kết thúc |
| JMS Connection | Application/container | Tạo lâu dài, đóng theo lifecycle |
| JMS Session | Một luồng xử lý tuần tự | Không chia sẻ đồng thời; close sau khi hoàn tất công việc |
| Subscription | Component đăng ký | Hủy khi component dừng hoặc không còn cần nhận |

Quyền sở hữu pool khác quyền sở hữu lease. Component nhận một pool hoặc client được inject thường chỉ mượn nó; component đó không được tự ý shutdown tài nguyên dùng chung. Ngược lại, component mượn một session/channel phải trả hoặc đóng đúng theo hợp đồng của API.

## 3. Redis client: dùng chung client, chọn connection theo semantics

Redis client Java có nhiều thư viện và mỗi thư viện có contract riêng. Hai lựa chọn phổ biến là Lettuce và Jedis. Không thể áp dụng cùng một quy tắc chia sẻ connection cho cả hai.

### 3.1. Lettuce: client dùng chung, connection có thể thread-safe

Lettuce RedisClient/RedisClusterClient được thiết kế để tồn tại lâu và được dùng chung. StatefulRedisConnection trong Lettuce cũng hỗ trợ sử dụng từ nhiều thread theo contract của thư viện; nhiều command có thể được gửi bất đồng bộ qua cùng connection.

Mẫu lifecycle thường gặp:

~~~java
RedisClient client = RedisClient.create(redisUri);

try {
    StatefulRedisConnection<String, String> connection =
            client.connect();

    try {
        RedisCommands<String, String> commands = connection.sync();
        commands.set("status", "ready");
        String value = commands.get("status");
        use(value);
    } finally {
        connection.close();
    }
} finally {
    client.shutdown();
}
~~~

Đoạn mã minh họa owner tạo client và connection rồi đóng theo thứ tự ngược. Trong service chạy lâu dài, client thường được tạo một lần ở application scope; connection có thể được giữ hoặc tạo theo vai trò workload. Không tạo RedisClient mới cho từng command.

### 3.2. Một connection không phù hợp cho mọi loại Redis operation

Dù connection Lettuce hỗ trợ concurrency, một số operation thay đổi trạng thái hoặc chiếm connection trong thời gian dài:
- Pub/Sub chuyển connection sang chế độ subscription.
- Transaction MULTI/EXEC tạo state gắn với connection.
- Blocking command như BLPOP có thể giữ connection trong lúc chờ.
- Pipeline hoặc batch lớn có thể tạo backlog command/response.
- Stateful command flow có thể yêu cầu thứ tự xử lý cụ thể.

Nên dùng connection riêng cho Pub/Sub, blocking command hoặc workflow có state riêng nếu việc chia sẻ có thể làm các caller cản trở nhau. Connection dành cho command thông thường không nên bị chiếm bởi một subscription tồn tại lâu.

### 3.3. Lettuce connection lifecycle

Một client có thể quản lý nhiều connection. Đóng một connection không đồng nghĩa shutdown toàn bộ client. Khi application dừng:
1. Ngừng nhận command mới.
2. Hủy subscription và dừng consumer.
3. Hoàn tất hoặc hủy command đang chạy theo policy.
4. Đóng các connection do component sở hữu.
5. Shutdown client sau khi các connection phụ thuộc đã dừng.

Không shutdown client do một component dùng chung sở hữu. Với shared client, owner cấp application chịu trách nhiệm đóng một lần.

### 3.4. Jedis: không chia sẻ raw Jedis instance đồng thời

Jedis instance truyền thống không được thiết kế để nhiều thread cùng gọi đồng thời. Khi dùng JedisPool, caller mượn một Jedis trong thời gian ngắn rồi close để trả lại pool:

~~~java
try (Jedis jedis = jedisPool.getResource()) {
    jedis.set("status", "ready");
    String value = jedis.get("status");
    use(value);
}
~~~

Trong trường hợp Jedis được lấy từ JedisPool, close trên instance mượn thường trả resource về pool theo contract của thư viện, thay vì đóng toàn bộ pool. Không giữ raw Jedis trong field dùng chung hoặc chuyển cho nhiều thread.

JedisPooled là một API cấp cao được thiết kế để caller dùng chung mà không tự quản lý raw Jedis lease cho từng thao tác. Cần chọn đúng API theo phiên bản Jedis và đọc tài liệu concurrency/lifecycle của phiên bản đó.

### 3.5. Pool Jedis không có nghĩa pool mọi Redis object

JedisPool quản lý các Jedis resource theo semantics của Jedis. Nó không phải lý do để tạo một pool riêng của Redis client object, URI, serializer hoặc DTO. Pool nên chỉ bao quanh đúng loại resource mà thư viện yêu cầu mượn/trả.

### 3.6. Redis Pub/Sub cần lifecycle riêng

Subscriber thường giữ connection trong thời gian dài để nhận message. Hãy tách connection subscription khỏi connection command thông thường nếu thư viện yêu cầu hoặc nếu subscription có thể chiếm connection.

Khi dừng subscriber:
- Gửi unsubscribe hoặc cancel subscription.
- Chờ callback/consumer kết thúc theo deadline.
- Đóng connection subscription.
- Giải phóng thread, executor và buffer liên quan.
- Không đóng shared client nếu subscriber không sở hữu client đó.

Nếu callback đưa message vào queue nội bộ, queue cần giới hạn. Một subscriber đọc nhanh hơn consumer xử lý vẫn có thể làm heap tăng vô hạn dù connection được quản lý đúng.

## 4. Kafka producer: một instance dùng chung

KafkaProducer được thiết kế thread-safe. Thông thường nên tạo một producer cho một cấu hình producer và chia sẻ nó giữa các thread trong application thay vì tạo producer cho từng message hoặc từng request.

~~~java
Properties properties = new Properties();
properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
properties.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());

KafkaProducer<String, String> producer =
        new KafkaProducer<>(properties);

try {
    ProducerRecord<String, String> record =
            new ProducerRecord<>("events", "key-1", "payload");
    producer.send(record, (metadata, failure) -> {
        if (failure != null) {
            recordFailure(failure);
        } else {
            recordSuccess(metadata);
        }
    });
} finally {
    producer.close(Duration.ofSeconds(10));
}
~~~

Ví dụ minh họa cách gửi bất đồng bộ và đóng producer. Trong ứng dụng thật, không đặt close trong mỗi request; producer thuộc application lifecycle và được đóng khi service shutdown.

### 4.1. Producer có buffer và background I/O

KafkaProducer buffer hóa record và gửi theo batch. Các cấu hình như:
- buffer.memory giới hạn tổng bộ nhớ buffer record theo client.
- batch.size định hướng kích thước batch.
- linger.ms cho phép chờ thêm record để tạo batch.
- max.block.ms giới hạn một số thao tác gửi phải chờ metadata hoặc buffer capacity.
- delivery.timeout.ms giới hạn thời gian giao record theo semantics của producer, bao gồm retry và các lần chờ liên quan.

Các timeout này không đồng nghĩa application deadline. Producer.send có thể trả về Future trước khi broker xác nhận; caller cần quyết định có chờ acknowledgement không và deadline tổng được quản lý ra sao.

### 4.2. Không tạo KafkaProducer cho từng message

Tạo producer mới thường phải khởi tạo network client, metadata, sender thread và buffer. Tạo một producer cho mỗi message sẽ làm tăng thread, socket, handshake, memory và connection churn.

Dùng producer dài hạn cho cùng cấu hình. Nếu cần phân vùng theo security identity hoặc cluster, tạo số producer hữu hạn theo cấu hình/tenant boundary có chủ đích, không theo từng request.

### 4.3. Flush và close

flush yêu cầu các record đã gửi vào producer buffer được đẩy đi và chờ hoàn tất theo contract của API. close sẽ đóng producer và giải phóng network/background resources; overload có timeout cho phép giới hạn thời gian đóng.

Shutdown nên:
1. Ngừng nhận message mới.
2. Chờ producer call đang chạy hoàn tất.
3. Flush nếu policy yêu cầu.
4. Close producer với deadline.
5. Ghi nhận record chưa hoàn tất hoặc lỗi delivery.

Không gọi flush/close đồng thời từ nhiều component không phối hợp. Producer owner nên điều phối lifecycle.

## 5. Kafka consumer: một thread sở hữu

KafkaConsumer không thread-safe. Một thread nên sở hữu consumer và thực hiện các thao tác poll, subscribe, assign, commit, pause/resume và close. Phương thức wakeup là ngoại lệ được thiết kế để thread khác có thể đánh thức consumer đang poll.

~~~java
KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(consumerProperties);

try {
    consumer.subscribe(List.of("events"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            process(record);
        }

        consumer.commitSync();
    }
} catch (WakeupException wakeup) {
    if (running) {
        throw wakeup;
    }
} finally {
    consumer.close(Duration.ofSeconds(10));
}
~~~

Ví dụ minh họa một consumer loop đơn giản. Biến running cần được quản lý an toàn giữa các thread; thread điều phối shutdown có thể gọi consumer.wakeup() để thoát poll, sau đó owner thread thực hiện close.

### 5.1. Không đưa KafkaConsumer vào pool để nhiều worker gọi poll

Nếu nhiều thread cùng gọi poll hoặc commit trên một KafkaConsumer, state nội bộ và group coordination có thể bị lỗi. Nếu cần xử lý record song song:
- Consumer owner thread gọi poll.
- Owner chuyển record sang bounded worker queue.
- Worker xử lý record.
- Owner điều phối commit offset theo thứ tự và semantics đã chọn.
- Pause partition khi worker backlog đạt high-water.
- Resume khi backlog xuống low-water.

Không commit offset vượt qua record chưa xử lý thành công nếu cần at-least-once processing. Cần theo dõi offset hoàn tất theo partition và xử lý rebalance khi task còn in-flight.

### 5.2. wakeup không thay thế close

Thread khác có thể gọi wakeup để đánh thức poll. WakeupException được xử lý ở owner thread; owner kiểm tra cờ shutdown rồi gọi close. Không để thread khác tùy tiện đóng consumer trong khi owner vẫn đang dùng nó.

### 5.3. max.poll.interval.ms và poll progress

Kafka consumer cần tiếp tục gọi poll trong giới hạn max.poll.interval.ms theo group behavior. Nếu xử lý record quá lâu trên consumer thread, consumer có thể bị xem là không tiến triển và bị rebalance.

Có thể chuyển xử lý sang worker pool nhưng phải giới hạn queue, quản lý offset và đảm bảo pause/resume. Tăng max.poll.interval.ms chỉ kéo dài thời gian cho phép; nó không thay thế backpressure hoặc giới hạn thời gian xử lý.

## 6. RabbitMQ: Connection có thể chia sẻ, Channel cần owner rõ

Trong RabbitMQ Java client, Connection thường được chia sẻ giữa nhiều thread và giữ lâu dài. Channel là đơn vị giao tiếp logic được tạo từ connection. Channel không nên được nhiều thread dùng đồng thời vì các method và protocol frame có thể tương tác không an toàn.

Mẫu phổ biến:
- Một hoặc một số Connection dài hạn cho application.
- Channel riêng cho từng consumer hoặc worker.
- Channel được serialize access nếu có lý do phải chia sẻ.
- Không tạo connection TCP mới cho từng message.
- Không đóng shared Connection khi một worker kết thúc.

### 6.1. Tạo channel theo owner

~~~java
Connection connection = connectionFactory.newConnection();

try {
    Channel channel = connection.createChannel();
    try {
        channel.queueDeclare("jobs", true, false, false, null);
        channel.basicPublish("", "jobs", null, payload);
    } finally {
        channel.close();
    }
} finally {
    connection.close();
}
~~~

Ví dụ minh họa ownership lồng nhau, không phải mẫu tạo connection/channel cho từng message trong production. Thực tế thường giữ Connection dài hạn; channel có thể được tạo cho consumer hoặc worker và đóng khi worker dừng.

### 6.2. Không dùng một Channel đồng thời từ nhiều thread

Nếu cần publish từ nhiều thread, có thể:
- Mỗi publisher worker sở hữu một channel.
- Dùng một publisher thread/channel nhận lệnh qua bounded queue.
- Dùng abstraction/framework quản lý channel.
- Dùng pool channel nếu thư viện hoặc ứng dụng có lease contract và bảo đảm không dùng đồng thời.

Không giả định Channel thread-safe chỉ vì Connection thread-safe. Việc serialize method call bằng lock có thể tránh concurrent access, nhưng cần đánh giá throughput và thứ tự confirm/return.

### 6.3. Publisher confirms và channel lifecycle

Publisher confirms liên kết acknowledgement với channel và sequence number. Nếu channel đóng hoặc connection mất, các publish chưa được confirm cần được xem là trạng thái không chắc chắn. Ứng dụng phải xử lý retry theo message ID/idempotency hoặc deduplication.

Không tái sử dụng channel sau lỗi protocol nghiêm trọng hoặc shutdown nếu client đánh dấu nó đã đóng. Tạo channel mới từ connection còn khỏe hoặc khôi phục connection theo lifecycle.

### 6.4. Consumer callback và acknowledgement

Consumer callback có thể chạy trên dispatcher thread của client hoặc executor cấu hình. Xác định thread nào được phép thao tác channel và ack. Nếu chuyển message sang worker khác:
- Xác định ownership của delivery tag.
- Ack/nack theo API và channel owner.
- Không ack sau khi channel đã đóng hoặc delivery không còn hợp lệ.
- Giới hạn số message unacknowledged bằng prefetch/QoS.
- Dùng bounded worker queue để tránh giữ message vô hạn.

## 7. JMS: Connection, Session và producer/consumer

JMS có khái niệm Connection và Session với concurrency contract riêng. Connection thường được dùng bởi nhiều thread; Session được thiết kế cho một luồng xử lý tuần tự và không nên được truy cập đồng thời từ nhiều thread. MessageProducer và MessageConsumer được tạo từ Session và gắn với lifecycle của Session đó.

Một Session có thể mang transaction state, acknowledgement mode và consumer/producer state. Không dùng một Session chung cho nhiều request đồng thời.

### 7.1. Tách Connection dùng chung và Session theo worker

Mô hình phổ biến:
- Connection được tạo lâu dài và chia sẻ theo contract của provider.
- Mỗi worker hoặc đơn vị xử lý tuần tự có Session riêng.
- Producer/consumer được tạo từ Session tương ứng.
- Session được close khi worker kết thúc.
- Connection được close khi application/container shutdown.

### 7.2. Ví dụ JMS Session

~~~java
Connection connection = connectionFactory.createConnection();

try {
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);

    try {
        Queue queue = session.createQueue("jobs");
        MessageProducer producer = session.createProducer(queue);

        try {
            TextMessage message = session.createTextMessage("payload");
            producer.send(message);
        } finally {
            producer.close();
        }
    } finally {
        session.close();
    }
} finally {
    connection.close();
}
~~~

Ví dụ minh họa thứ tự lifecycle. Trong application server hoặc framework, connection có thể được quản lý bởi container/pool; component không được tự close connection do container sở hữu nếu contract yêu cầu container quản lý. Khi dùng transaction, acknowledgement và session mode, cần đóng resource theo framework đang sử dụng.

### 7.3. Không chia sẻ Session giữa worker

Nếu nhiều thread cùng tạo message, send, receive hoặc commit trên cùng Session, behavior có thể không an toàn. Tạo Session theo worker hoặc dùng listener/container quản lý concurrency.

Với Spring JMS, JmsTemplate và listener container có thể quản lý Session/producer lifecycle và concurrency. Ưu tiên cơ chế framework thay vì tự tạo pool session song song bên ngoài nếu framework đã quản lý.

### 7.4. JMSContext và phiên bản API

JMS 2.0 bổ sung JMSContext để kết hợp Connection và Session trong API đơn giản hơn. Tuy nhiên, không suy luận rằng object này mặc nhiên thread-safe để dùng đồng thời. Kiểm tra concurrency contract của JMS specification và provider; nếu không có bảo đảm chia sẻ đồng thời, dùng một context/session theo owner tuần tự.

## 8. So sánh concurrency contract giữa các API

| API object | Chia sẻ nhiều thread? | Mô hình khuyến nghị |
| --- | --- | --- |
| Lettuce RedisClient | Có, theo contract client | Một client dài hạn theo application |
| Lettuce StatefulRedisConnection | Có hỗ trợ thread-safe, nhưng cân nhắc stateful/blocking workload | Reuse theo loại operation; tách Pub/Sub/blocking/transaction khi cần |
| Jedis raw instance | Không chia sẻ đồng thời | Mượn từ JedisPool trong scope ngắn |
| JedisPool/JedisPooled | Pool/client API được thiết kế cho reuse | Owner lifecycle rõ; caller mượn raw Jedis hoặc dùng thread-safe facade |
| KafkaProducer | Có | Một producer dài hạn cho cấu hình tương ứng |
| KafkaConsumer | Không; wakeup là ngoại lệ thread-safe | Một owner thread cho poll và state |
| RabbitMQ Connection | Có thể chia sẻ | Một hoặc ít connection dài hạn |
| RabbitMQ Channel | Không dùng đồng thời tùy tiện | Channel riêng theo worker/consumer hoặc serialize access |
| JMS Connection | Thường hỗ trợ concurrent use theo contract | Connection dài hạn, owner cấp application |
| JMS Session | Không chia sẻ đồng thời | Một session cho một luồng xử lý tuần tự |

Bảng là hướng dẫn ở mức API phổ biến; phải xác minh theo phiên bản client/provider cụ thể. Wrapper framework có thể bổ sung synchronization hoặc pooling, nhưng không tự động thay đổi mọi giới hạn của object bên dưới.

## 9. Khi nào cần pool và khi nào chỉ cần shared client?

Không phải mọi client API đều cần một pool do ứng dụng tự xây.

### 9.1. Shared client phù hợp khi API thread-safe

Ví dụ:
- KafkaProducer.
- Lettuce RedisClient.
- HTTP client thread-safe.
- RabbitMQ Connection.

Tạo một instance dài hạn giúp reuse thread, socket, metadata, TLS state và buffer nội bộ. Nếu cần giới hạn concurrency, dùng API dispatcher, semaphore hoặc admission control.

### 9.2. Pool phù hợp khi caller phải mượn resource độc quyền

Ví dụ:
- Raw Jedis instance không thread-safe.
- Một số native context mutable.
- Buffer hoặc channel có ownership độc quyền.
- Session/handle cần một caller sử dụng tại một thời điểm và có reset contract.

Pool phải quản lý lease, validation, reset, timeout và destroy. Caller close lease để trả resource theo API; không close toàn bộ pool.

### 9.3. Không pool object chỉ vì tên gọi là client/session

Một số client đã quản lý connection pool nội bộ. Bọc thêm một pool ngoài có thể tạo hai tầng queue, hai timeout và khó xác định resource nào đang bị giữ.

Trước khi thêm pool, xác định object được pool quản lý thực sự là gì: client, physical connection, channel, session hay buffer. Chỉ pool lớp có contract mượn/trả phù hợp.

## 10. Backpressure và giới hạn tài nguyên

Client thread-safe không có nghĩa capacity vô hạn. Một KafkaProducer dùng chung vẫn có buffer memory hữu hạn; Redis subscriber vẫn có thể đẩy callback nhanh hơn consumer; RabbitMQ channel có thể có nhiều unacked delivery; JMS listener có thể tạo quá nhiều session/worker.

Cần giới hạn:
- Số connection vật lý.
- Số channel/session/consumer.
- Số command hoặc message in-flight.
- Tổng byte buffer đang chờ.
- Số waiter/pending acquire.
- Số callback đang xử lý.
- Thời gian giữ resource.
- Số retry và message dead-letter.

### 10.1. Redis backpressure

Với Redis command, giới hạn concurrent command và pipeline size. Pipeline quá lớn có thể giữ nhiều command/response trong memory và làm tăng latency của connection. Với Pub/Sub, callback nên nhanh; chuyển công việc nặng sang bounded queue và có policy khi queue đầy.

Với blocking Redis command, dùng connection riêng và timeout phù hợp. Không để một BLPOP hoặc blocking stream read chiếm connection dùng cho command latency-sensitive.

### 10.2. Kafka backpressure

Producer cần buffer.memory và max.block.ms phù hợp; caller cần xử lý send failure và delivery timeout. Consumer có thể pause partition khi worker queue đầy, resume khi backlog giảm, đồng thời giữ offset/ack semantics chính xác.

Không tăng worker queue vô hạn để tránh consumer pause. Queue lớn chỉ chuyển backlog từ broker sang heap.

### 10.3. RabbitMQ backpressure

Consumer prefetch/QoS giới hạn số message chưa ack. Khi worker capacity thấp, giảm prefetch hoặc dừng nhận tạm thời. Publisher nên theo dõi confirms, return và connection/channel flow signals theo client API.

Nếu ack trước khi xử lý hoàn tất, crash có thể làm mất công việc theo semantics queue. Nếu ack quá muộn, message có thể bị redeliver; xử lý phải idempotent.

### 10.4. JMS backpressure

Listener container concurrency, session count, prefetch và acknowledgement mode ảnh hưởng số message đang được giao cho ứng dụng. Cấu hình concurrency theo khả năng downstream và bounded worker capacity. Không tăng session count chỉ để che consumer chậm.

## 11. Xử lý lỗi và reconnect

Khi network connection bị đứt, object client cấp application có thể vẫn còn hợp lệ trong khi connection/session/channel bên dưới đã bị thay thế hoặc đóng. Ngược lại, một object session/channel có thể trở thành stale và không được tái sử dụng.

Phân biệt:
- Client object còn sống.
- Physical connection đã reconnect.
- Session/channel còn hợp lệ.
- Subscription đã được khôi phục.
- Consumer group assignment đã thay đổi.
- Message đã được xác nhận hay còn trạng thái không chắc chắn.

### 11.1. Không giữ reference stale

Sau connection failure:
- Không tiếp tục dùng channel/session đã bị đóng.
- Xác minh thư viện có auto-recovery hay yêu cầu tạo lại.
- Đăng ký lại subscription/consumer nếu cần.
- Khôi phục topology/consumer state theo contract.
- Hủy resource cũ và giải phóng buffer/lease.
- Tránh tạo nhiều reconnect loop cạnh tranh.

### 11.2. Retry và duplicate delivery

Network timeout không chứng minh server chưa xử lý command/message. Redis command có thể đã được thực thi nhưng response bị mất; broker publish có thể đã được nhận nhưng confirm chưa đến; consumer có thể đã xử lý side effect nhưng ack bị mất.

Dùng idempotency key, message ID, deduplication hoặc transactional outbox/inbox khi nghiệp vụ cần chống trùng. Không retry vô hạn và không dùng một retry policy chung cho mọi operation.

### 11.3. Phân biệt lỗi resource với lỗi nghiệp vụ

Một command bị từ chối vì dữ liệu sai không có nghĩa connection hỏng. Một channel bị protocol exception có thể cần loại bỏ, trong khi lỗi validation của message chỉ cần reject message. Xác định mức độ lỗi theo exception, protocol state và client contract trước khi destroy resource.

## 12. Shutdown theo thứ tự phụ thuộc

Shutdown sai thứ tự có thể làm mất message, bỏ callback hoặc đóng connection khi worker vẫn đang dùng session.

Một trình tự tổng quát:
1. Ngừng nhận request/message mới.
2. Dừng producer tạo thêm công việc.
3. Pause hoặc stop consumer theo protocol.
4. Chờ callback và worker in-flight trong deadline.
5. Commit offset/ack/confirm theo semantics.
6. Hủy subscription.
7. Đóng session/channel do component sở hữu.
8. Đóng connection hoặc client do application sở hữu.
9. Shutdown executor/maintenance scheduler do owner tạo.
10. Ghi nhận operation chưa hoàn tất và trạng thái phục hồi.

Thứ tự chi tiết phụ thuộc API. Ví dụ Kafka consumer cần owner thread thoát poll rồi close; RabbitMQ consumer cần cancel consumer tag và xử lý ack; JMS listener container có lifecycle riêng; Redis Pub/Sub cần unsubscribe trước khi đóng connection subscription.

### 12.1. Close một lease khác close pool

Với JedisPool, close raw Jedis được mượn thường trả resource về pool. close pool mới dừng pool và đóng các resource do pool quản lý. Với channel/session do worker sở hữu, close kết thúc resource đó; không đồng nghĩa đóng connection/client cấp trên.

Đặt tên biến và API wrapper để phân biệt lease.close(), session.close(), client.shutdown() và pool.close().

### 12.2. Shutdown có deadline

Không chờ in-flight operation vô hạn. Đặt deadline cho drain:
- Hết thời gian thì hủy operation theo contract.
- Đóng resource còn treo nếu an toàn.
- Ghi nhận message/offset chưa xác nhận.
- Để cơ chế redelivery/recovery xử lý phần chưa commit.
- Không đánh dấu success nếu chưa có acknowledgement.

## 13. Metrics cần theo dõi

| Nhóm | Metrics |
| --- | --- |
| Client lifecycle | Client count, creation/shutdown, reconnect count |
| Connection | Active/idle, connection age, connect latency, reset/failure |
| Pool/lease | Active, idle, pending, acquire wait, timeout, lease duration |
| Session/channel | Count, age, close reason, protocol error |
| Producer | Send rate, buffer bytes, pending sends, delivery latency, retry/failure |
| Consumer | Poll/receive rate, in-flight messages, processing duration, lag, unacked |
| Subscription | Active subscriptions, callback queue depth, redelivery |
| Backpressure | Rejected, paused, pending bytes, high-water duration |
| Resource | Open FD/socket, heap/direct memory, native handles, thread count |
| Shutdown | Drain duration, in-flight at deadline, close failure |

Không chỉ đo số client object. Một KafkaProducer có thể quản lý nhiều connection tới broker; một RabbitMQ Connection có thể có nhiều Channel; một JMS Connection có thể có nhiều Session. Metrics phải phản ánh lớp resource thực sự bị giới hạn.

## 14. Ví dụ thiết kế owner cho Redis và broker

Một service có thể có một owner cấp application:

~~~java
final class MessagingResources implements AutoCloseable {
    private final RedisClient redisClient;
    private final KafkaProducer<String, String> kafkaProducer;
    private final Connection rabbitConnection;

    MessagingResources(
            RedisClient redisClient,
            KafkaProducer<String, String> kafkaProducer,
            Connection rabbitConnection) {
        this.redisClient = redisClient;
        this.kafkaProducer = kafkaProducer;
        this.rabbitConnection = rabbitConnection;
    }

    RedisClient redisClient() {
        return redisClient;
    }

    KafkaProducer<String, String> kafkaProducer() {
        return kafkaProducer;
    }

    Connection rabbitConnection() {
        return rabbitConnection;
    }

    @Override
    public void close() throws Exception {
        // Caller phải drain consumer/worker và đóng channel/session trước.
        Exception failure = null;

        try {
            kafkaProducer.close(Duration.ofSeconds(10));
        } catch (Exception e) {
            failure = e;
        }

        try {
            rabbitConnection.close();
        } catch (Exception e) {
            if (failure == null) {
                failure = e;
            } else {
                failure.addSuppressed(e);
            }
        }

        try {
            redisClient.shutdown();
        } catch (Exception e) {
            if (failure == null) {
                failure = e;
            } else {
                failure.addSuppressed(e);
            }
        }

        if (failure != null) {
            throw failure;
        }
    }
}
~~~

Ví dụ minh họa aggregate owner, không phải thứ tự shutdown phù hợp cho mọi ứng dụng. close(Duration) của producer được dùng để giới hạn thời gian chờ hoàn tất send đang pending; không gọi flush vô hạn trước nó. Nếu component khác tạo và inject các object này, aggregate không được tự nhận ownership. Trong production, cần drain consumer/worker trước, đặt deadline chung cho toàn bộ shutdown và ghi nhận lỗi cleanup.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo Redis client cho mỗi command | Connection/thread churn | Dùng client dài hạn |
| Chia sẻ raw Jedis giữa nhiều thread | Race và protocol state corruption | JedisPool lease hoặc JedisPooled |
| Dùng Redis Pub/Sub connection cho command thường | Connection bị chiếm bởi subscription mode | Tách connection theo workload |
| Tạo KafkaProducer cho mỗi message | Tốn thread, buffer và connection | Một producer dùng chung theo config |
| Chia sẻ KafkaConsumer giữa worker | Vi phạm thread-safety contract | Một owner thread và bounded worker queue |
| Dùng RabbitMQ Channel đồng thời từ nhiều thread | Frame/order và state race | Channel riêng hoặc serialize access |
| Chia sẻ JMS Session | Race transaction/acknowledgement | Session theo owner tuần tự |
| Close client được inject | Làm hỏng component khác | Ownership ở application/container |
| Không đóng response/consumer/session | Giữ socket, cursor, buffer hoặc thread | Close theo lifecycle |
| Queue callback vô hạn | Heap tăng dù client thread-safe | Bounded queue và backpressure |
| Reconnect nhưng giữ session cũ | Dùng resource stale | Recreate session/channel theo contract |
| Retry publish/command không idempotent | Side effect hoặc message trùng | Message ID, deduplication và acknowledgement |
| Shutdown client trước consumer | Mất callback hoặc operation in-flight | Drain consumer/worker trước client |

## 16. Checklist triển khai

- [ ] Xác định đúng loại object: client, connection, session/channel, consumer hay lease.
- [ ] Đọc thread-safety contract của đúng thư viện và phiên bản.
- [ ] Có owner duy nhất cho client/pool/connection cấp application.
- [ ] Không tạo client/producer/connection mới cho mỗi message.
- [ ] Dùng shared client khi API thread-safe.
- [ ] Dùng pool lease khi raw resource cần exclusive use và có reset contract.
- [ ] Không chia sẻ KafkaConsumer hoặc JMS Session đồng thời.
- [ ] Không dùng RabbitMQ Channel đồng thời từ nhiều thread.
- [ ] Tách Redis Pub/Sub và blocking workload khỏi command path khi cần.
- [ ] Đóng lease/session/channel đúng semantics; chỉ owner đóng pool/client.
- [ ] Có timeout, bounded queue và concurrency limit.
- [ ] Xử lý reconnect, stale resource và subscription recovery.
- [ ] Thiết kế idempotency/acknowledgement cho retry.
- [ ] Drain in-flight work trước shutdown.
- [ ] Theo dõi connection, session, channel, queue, buffer và resource metrics.
- [ ] Kiểm thử concurrent use, network failure, reconnect, cancellation và shutdown.

Redis client, message broker client và session cần được quản lý theo đúng contract của từng API. Lettuce client và KafkaProducer thường được dùng chung; raw Jedis cần lease riêng hoặc facade phù hợp; KafkaConsumer cần một owner thread; RabbitMQ Connection có thể chia sẻ nhưng Channel cần được quản lý riêng; JMS Session không nên được dùng đồng thời. Khi xác định đúng ownership, thread-safety, backpressure, acknowledgement và thứ tự shutdown, ứng dụng giảm connection churn, tránh state corruption và giữ tài nguyên runtime trong giới hạn có thể kiểm soát.
