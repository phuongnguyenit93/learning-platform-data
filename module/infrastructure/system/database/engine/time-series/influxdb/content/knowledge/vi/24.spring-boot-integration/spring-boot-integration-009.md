# Kết hợp InfluxDB với cơ sở dữ liệu nghiệp vụ và hàng đợi khi cần

> **Chương:** Tích hợp Spring Boot  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế ứng dụng Spring Boot dùng cơ sở dữ liệu quan hệ làm nơi lưu trạng thái nghiệp vụ, InfluxDB làm nơi phân tích dữ liệu theo thời gian và message broker làm lớp truyền sự kiện khi cần tách tải. Ví dụ tham chiếu dùng PostgreSQL, RabbitMQ và InfluxDB 2.x Java client; nguyên tắc giao dịch, outbox, retry và idempotency có thể áp dụng với broker hoặc hệ quản trị tương đương.

## 1. Vì sao một ứng dụng cần nhiều loại lưu trữ?

Một ứng dụng quản lý thiết bị có thể phải xử lý hai nhóm dữ liệu rất khác nhau:

- **Dữ liệu nghiệp vụ:** thiết bị thuộc khách hàng nào, đơn hàng đang ở trạng thái nào, ai được phép thay đổi cấu hình, khoản thanh toán đã được xác nhận hay chưa.
- **Dữ liệu chuỗi thời gian:** nhiệt độ của thiết bị thay đổi ra sao, CPU tăng vào lúc nào, độ trễ API trong một giờ gần đây, số lần lỗi theo từng phút.

Cơ sở dữ liệu quan hệ và InfluxDB phục vụ các kiểu truy cập khác nhau. Cố gắng đặt mọi thứ vào một nơi thường làm mô hình dữ liệu hoặc truy vấn trở nên khó quản lý.

Cơ sở dữ liệu nghiệp vụ như PostgreSQL hoặc MySQL phù hợp với transaction cập nhật nhiều bản ghi liên quan, ràng buộc khóa ngoại, unique constraint, trạng thái hiện tại, truy vấn theo quan hệ và các quy tắc cần commit/rollback cùng nhau.

InfluxDB phù hợp với metrics, sensor readings, phép đo có timestamp, truy vấn theo time range, nhóm theo tag, tổng hợp, dashboard và phân tích xu hướng.

Message broker như RabbitMQ phù hợp khi cần tách thời điểm phát sinh sự kiện khỏi thời điểm ghi InfluxDB, hấp thụ burst traffic, điều tiết consumer, retry khi dịch vụ đích tạm thời lỗi, mở rộng consumer độc lập hoặc phát một event tới nhiều hệ thống.

Không phải ứng dụng nào cũng cần cả ba thành phần. Chỉ thêm broker khi có yêu cầu về độ tin cậy, tách tải, retry, replay hoặc mở rộng mà luồng ghi trực tiếp không đáp ứng.

## 2. Phân công quyền sở hữu dữ liệu

Một nguyên tắc quan trọng là xác định hệ thống nào là **source of truth** cho từng loại dữ liệu.

| Dữ liệu | Nơi sở hữu chính | Lý do |
| --- | --- | --- |
| Đơn hàng, thanh toán, tài khoản | Cơ sở dữ liệu nghiệp vụ | Cần transaction và ràng buộc quan hệ |
| Cấu hình thiết bị và quyền truy cập | Cơ sở dữ liệu nghiệp vụ | Là trạng thái hiện tại có quy tắc cập nhật |
| Số đo nhiệt độ, áp suất, CPU | InfluxDB | Dữ liệu đo theo thời gian, truy vấn và tổng hợp theo time range |
| Event đã phát sinh từ nghiệp vụ | Database/event log hoặc outbox có retention phù hợp | Cần định danh, audit và khả năng phát lại |
| Hàng đợi truyền sự kiện | Message broker | Là cơ chế vận chuyển, không phải hồ sơ nghiệp vụ dài hạn |
| Aggregate phục vụ dashboard | InfluxDB hoặc kho phân tích phù hợp | Là projection có thể xây dựng lại từ nguồn |

Ví dụ: khi người dùng thay đổi ngưỡng cảnh báo của một cảm biến, giá trị ngưỡng mới thuộc database nghiệp vụ. Khi cảm biến gửi nhiệt độ 28,4°C, phép đo thuộc InfluxDB. Nếu thay đổi ngưỡng tạo ra sự kiện cần được nhiều hệ thống xử lý, service ghi sự kiện đó vào outbox trong cùng transaction với thay đổi cấu hình.

Không dùng kết quả query InfluxDB để quyết định một transaction nghiệp vụ cần tính nguyên tử, chẳng hạn xác nhận đã trừ tiền hoặc đơn hàng đã được thanh toán. InfluxDB là projection phân tích trong kiến trúc này; dữ liệu có thể đến trễ hoặc được xử lý bất đồng bộ.

## 3. Ba cách kết nối và trade-off

| Mẫu | Luồng | Khi phù hợp | Rủi ro chính |
| --- | --- | --- | --- |
| Ghi trực tiếp | Service → InfluxDB | Telemetry không quan trọng hoặc nguồn có thể gửi lại | Request phụ thuộc tình trạng InfluxDB |
| Ghi sau commit | DB transaction → event listener → InfluxDB | Tích hợp đơn giản, chấp nhận khoảng mất sự kiện | Process có thể dừng giữa commit và write |
| Outbox + queue | DB transaction → outbox → broker → consumer → InfluxDB | Cần độ tin cậy, retry, tách tải hoặc nhiều consumer | Tăng thành phần vận hành và độ trễ eventual consistency |

Không có mẫu nào tốt nhất cho mọi hệ thống. Hãy bắt đầu từ yêu cầu mất dữ liệu có thể chấp nhận, lưu lượng, thời gian phản hồi và khả năng phát lại.

### 3.1. Ghi trực tiếp vào InfluxDB

Với service thu thập telemetry không mang tính giao dịch, có thể ghi trực tiếp:

~~~text
Sensor Gateway
    └── InfluxDB
~~~

Ví dụ: gateway đọc nhiệt độ mỗi 10 giây và ghi vào InfluxDB. Nếu một lần ghi thất bại, gateway có thể giữ buffer cục bộ rồi gửi lại. Nếu mất một vài điểm đo không ảnh hưởng nghiệp vụ, queue riêng có thể không cần thiết.

Mẫu này đơn giản, ít thành phần, độ trễ thấp. Tuy nhiên, nếu request cập nhật đơn hàng vừa commit SQL vừa ghi InfluxDB, hai thao tác độc lập có thể tạo trạng thái lệch nhau.

### 3.2. Ghi InfluxDB sau khi transaction commit

Spring hỗ trợ `@TransactionalEventListener` để chạy listener ở một phase của transaction. Mặc định phase là `AFTER_COMMIT`.

Ví dụ:

~~~java
@Service
public class DeviceService {

    private final DeviceRepository deviceRepository;
    private final ApplicationEventPublisher events;

    public DeviceService(
            DeviceRepository deviceRepository,
            ApplicationEventPublisher events) {
        this.deviceRepository = deviceRepository;
        this.events = events;
    }

    @Transactional
    public void changeThreshold(UUID deviceId, double threshold) {
        Device device = deviceRepository.findById(deviceId)
            .orElseThrow();

        device.changeThreshold(threshold);
        deviceRepository.save(device);

        events.publishEvent(
            new ThresholdChanged(deviceId, threshold)
        );
    }
}
~~~

Listener:

~~~java
@Component
public class ThresholdChangedListener {

    private final InfluxProjectionService projectionService;

    public ThresholdChangedListener(
            InfluxProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @TransactionalEventListener
    public void afterCommit(ThresholdChanged event) {
        projectionService.recordThresholdChange(event);
    }
}
~~~

`AFTER_COMMIT` ngăn listener chạy khi transaction rollback. Tuy nhiên, listener trong cùng process không tạo ra một hàng đợi bền vững. Nếu database commit thành công rồi process dừng trước khi listener hoàn tất, sự kiện không được phát lại tự động. Nếu InfluxDB lỗi sau commit, transaction nghiệp vụ đã kết thúc và không thể rollback ngược lại.

Vì vậy, mẫu này phù hợp với side effect có thể mất hoặc có cơ chế phục hồi riêng. Với sự kiện quan trọng cần giao chắc chắn, dùng transactional outbox.

## 4. Dual write: lỗi thường gặp cần tránh

Dual write là khi một request thực hiện hai lần ghi độc lập:

~~~text
HTTP request
    ├── INSERT/UPDATE relational database
    └── WRITE InfluxDB
~~~

Một lời gọi Java có thể trông như một thao tác, nhưng hai hệ thống không tự chia sẻ transaction ACID.

| Thứ tự | Tình huống lỗi | Kết quả |
| --- | --- | --- |
| SQL trước, Influx sau | SQL commit, Influx write lỗi | Trạng thái nghiệp vụ đã đổi nhưng projection thiếu |
| Influx trước, SQL sau | Influx write thành công, SQL rollback | Có metric/event phản ánh thao tác nghiệp vụ chưa commit |
| Cả hai cùng thành công | Request timeout trước khi client nhận response | Client retry có thể ghi lặp |
| Influx write đang chờ nền | Service trả thành công trước khi buffer flush | Ứng dụng báo thành công khi write thật chưa được xác nhận |

Không dùng `@Transactional` của Spring để tạo cảm giác rằng SQL và InfluxDB đã được commit nguyên tử. `@Transactional` chỉ điều khiển transaction manager được chọn và tài nguyên tham gia transaction đó; InfluxDB HTTP write không tự tham gia JDBC transaction.

Nếu nghiệp vụ cần transaction SQL, hãy hoàn tất SQL trước. Phần chuyển sự kiện sang InfluxDB phải có cơ chế retry hoặc phục hồi độc lập.

## 5. Transactional outbox giải quyết khoảng trống nào?

Transactional outbox lưu bản ghi sự kiện vào **cùng database và cùng transaction** với thay đổi nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant DB as Relational DB
    participant Relay as Outbox Relay
    participant MQ as RabbitMQ
    participant Consumer as Influx Consumer
    participant TS as InfluxDB

    API->>DB: Update business row
    API->>DB: Insert outbox event
    DB-->>API: Commit both rows
    Relay->>DB: Claim pending outbox row
    Relay->>MQ: Publish event
    MQ-->>Relay: Publisher confirm
    Relay->>DB: Mark event published
    MQ->>Consumer: Deliver event
    Consumer->>TS: Write time-series point
    TS-->>Consumer: Write succeeded
    Consumer-->>MQ: Consumer acknowledgement
~~~

Điểm quan trọng:

1. Nếu transaction nghiệp vụ rollback, cả business row và outbox row đều rollback.
2. Nếu transaction commit, outbox row tồn tại bền vững trong database.
3. Relay có thể thử publish lại khi broker hoặc mạng lỗi.
4. Chỉ đánh dấu outbox đã gửi sau khi nhận publisher confirm phù hợp.
5. Consumer ghi thành công vào InfluxDB rồi mới xác nhận đã xử lý message.
6. Nếu một bước bị lặp do crash hoặc timeout, consumer phải chịu được duplicate delivery.

Outbox không tạo exactly-once delivery giữa database, broker và InfluxDB. Nó tạo cơ sở để thực hiện at-least-once delivery với retry và idempotent processing.

### 5.1. Bảng outbox tham khảo

Ví dụ schema PostgreSQL:

~~~sql
CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    locked_until TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (created_at)
    WHERE status = 'PENDING';
~~~

| Field | Ý nghĩa |
| --- | --- |
| `id` | Event ID ổn định, duy nhất |
| `aggregate_type` | Loại thực thể phát sinh sự kiện |
| `aggregate_id` | ID thiết bị/đơn hàng/tài khoản liên quan |
| `event_type` | Tên loại event có version rõ ràng |
| `schema_version` | Phiên bản cấu trúc payload |
| `payload` | Nội dung event dạng JSON |
| `status` | PENDING, PUBLISHED hoặc trạng thái lỗi theo thiết kế |
| `attempts` | Số lần thử publish |
| `created_at` | Thời điểm tạo event |
| `published_at` | Thời điểm broker xác nhận publish |
| `locked_until` | Lease để worker khác có thể tiếp quản khi relay chết |
| `last_error` | Lỗi gần nhất, cần giới hạn độ dài và tránh ghi secret |

Không giữ mọi event mãi mãi trong outbox. Có chính sách archive hoặc cleanup sau khi event đã publish và hết thời hạn audit/replay.

## 6. Ghi business row và outbox trong cùng transaction

Ví dụ service Spring Boot:

~~~java
@Service
public class SensorConfigurationService {

    private final SensorRepository sensorRepository;
    private final OutboxRepository outboxRepository;
    private final ObjectMapper objectMapper;

    public SensorConfigurationService(
            SensorRepository sensorRepository,
            OutboxRepository outboxRepository,
            ObjectMapper objectMapper) {
        this.sensorRepository = sensorRepository;
        this.outboxRepository = outboxRepository;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void updateSamplingInterval(
            UUID sensorId,
            int intervalSeconds) {

        Sensor sensor = sensorRepository.findById(sensorId)
            .orElseThrow();

        sensor.changeSamplingInterval(intervalSeconds);
        sensorRepository.save(sensor);

        SamplingIntervalChanged event =
            new SamplingIntervalChanged(
                UUID.randomUUID(),
                sensorId,
                intervalSeconds,
                Instant.now(),
                1
            );

        outboxRepository.save(
            OutboxEvent.pending(
                event.eventId(),
                "Sensor",
                sensorId.toString(),
                "SamplingIntervalChanged",
                event.schemaVersion(),
                toJson(event)
            )
        );
    }

    private String toJson(Object event) {
        try {
            return objectMapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", ex
            );
        }
    }
}
~~~

`SensorConfigurationService` chỉ cần transaction manager của relational database. Nếu serialize event thất bại hoặc insert outbox thất bại, exception làm transaction rollback theo cấu hình mặc định của Spring đối với unchecked exception.

Các lưu ý:

- Dùng cùng datasource/transaction manager cho business row và outbox row.
- Không gọi RabbitMQ hoặc InfluxDB trong transaction này.
- Event payload nên chứa dữ liệu cần cho consumer, tránh consumer phải query ngược một trạng thái đã thay đổi sau đó.
- Không đưa token, password hoặc dữ liệu cá nhân không cần thiết vào payload.
- Tạo event ID trước khi persist và giữ ID đó qua mọi lần retry.

Nếu hệ thống dùng nhiều database nghiệp vụ độc lập, mỗi database cần outbox thuộc transaction của chính nó hoặc một thiết kế CDC tương ứng. Không thể insert outbox vào database thứ hai rồi mặc định hai database commit cùng nhau.

## 7. Relay chuyển outbox sang RabbitMQ

Relay là tiến trình đọc các outbox row chưa publish và gửi chúng tới broker. Relay có thể chạy trong cùng Spring Boot application hoặc là một service riêng.

Một chu kỳ relay điển hình:

1. Mở transaction ngắn và claim một batch row PENDING.
2. Gán lease hoặc trạng thái PROCESSING có thời hạn.
3. Commit transaction claim.
4. Publish message ra broker bên ngoài transaction.
5. Chờ publisher confirm và kiểm tra message có được route hay không.
6. Nếu thành công, đánh dấu PUBLISHED trong transaction mới.
7. Nếu lỗi, tăng attempts, lưu last_error và lên lịch retry.

Không giữ transaction SQL mở trong khi chờ mạng hoặc publisher confirm. Transaction dài làm giữ row lock, connection pool và gây cạnh tranh với luồng nghiệp vụ.

### 7.1. Claim nhiều worker an toàn

Với PostgreSQL, `FOR UPDATE SKIP LOCKED` là một kỹ thuật để nhiều relay lấy các nhóm row khác nhau mà không chờ cùng một lock:

~~~sql
SELECT id, payload, event_type, schema_version
FROM outbox_event
WHERE status = 'PENDING'
  AND (locked_until IS NULL OR locked_until < now())
ORDER BY created_at
LIMIT 100
FOR UPDATE SKIP LOCKED;
~~~

Trong transaction đó, cập nhật `locked_until` cho các row đã claim rồi commit. SQL trên chỉ minh họa phần chọn row; triển khai thực tế cần cập nhật lease, xử lý hết hạn lease, attempts và trạng thái lỗi.

Nếu relay dừng giữa lúc claim và publish, lease hết hạn cho phép worker khác tiếp quản. Nếu relay publish thành công nhưng chết trước khi đánh dấu PUBLISHED, event có thể được publish lại. Đây là duplicate có chủ đích trong mô hình at-least-once; consumer phải xử lý được.

### 7.2. Publisher confirms

Bật correlated publisher confirms trong Spring Boot:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Publisher confirm cho biết broker đã nhận trách nhiệm với message trên chặng publish. Với `mandatory` và publisher returns, ứng dụng còn có thể phát hiện message không route tới queue phù hợp.

Ví dụ gửi message có correlation ID:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation =
    new CorrelationData(event.eventId().toString());

rabbitTemplate.convertAndSend(
    "telemetry.exchange",
    "sensor.reading",
    event,
    correlation
);

var confirm = correlation.getFuture().get(10, TimeUnit.SECONDS);
if (!confirm.isAck()) {
    throw new IllegalStateException("RabbitMQ did not confirm the event");
}
if (correlation.getReturn() != null) {
    throw new IllegalStateException("Event was not routed to a queue");
}
~~~

Relay cần chờ kết quả confirm của `correlation`, kiểm tra nack/timeout và returned message trước khi đánh dấu outbox là PUBLISHED. `CorrelationData.getReturn()` có trong Spring AMQP 3.2 trở lên; với phiên bản cũ hơn, dùng `RabbitTemplate.ReturnsCallback` để phát hiện message không được route. API lấy confirm là bất đồng bộ; không coi việc `convertAndSend()` trả về bình thường là bằng chứng broker đã nhận message.

Publisher confirm không có nghĩa consumer đã xử lý event. Đây là hai xác nhận độc lập: publisher confirm bảo vệ chặng producer → broker; consumer acknowledgement bảo vệ chặng broker → consumer.

## 8. Thiết kế event contract ổn định

Message nên là một hợp đồng dữ liệu độc lập với class nội bộ của một service. Không serialize Java object theo tên class và phụ thuộc chặt vào package/class version giữa producer và consumer.

Ví dụ JSON event:

~~~json
{
  "eventId": "b8e2f40a-8c73-4f47-8d5d-0f2d5dbde002",
  "eventType": "SensorReadingRecorded",
  "schemaVersion": 1,
  "sensorId": "sensor-17",
  "site": "plant-a",
  "occurredAt": "2026-12-07T08:15:30.125Z",
  "temperatureC": 28.4,
  "sequence": 18342
}
~~~

Một event contract tốt nên có:

- `eventId`: định danh duy nhất, giữ nguyên khi retry.
- `eventType`: tên loại sự kiện ổn định.
- `schemaVersion`: phiên bản payload.
- `occurredAt`: thời điểm nghiệp vụ/thiết bị xảy ra sự kiện, có timezone rõ ràng.
- `aggregateId` hoặc `sensorId`: thực thể liên quan.
- Các trường dữ liệu cần cho projection.
- `sequence` nếu cần phát hiện thứ tự hoặc khoảng mất sự kiện.

Không dùng thời điểm consumer nhận message làm timestamp đo nếu payload đã có thời điểm sự kiện thực. Khi queue bị backlog, thời gian xử lý có thể chậm hơn nhiều so với thời điểm cảm biến đo.

### 8.1. Schema evolution

Khi thêm hoặc đổi field:

- Thêm field tùy chọn với default an toàn nếu consumer cũ có thể bỏ qua.
- Tăng `schemaVersion` khi thay đổi cấu trúc hoặc semantics không tương thích.
- Consumer phải từ chối hoặc route riêng payload version chưa hỗ trợ.
- Không tái sử dụng tên field với ý nghĩa khác.
- Giữ event cũ đủ lâu để consumer chậm vẫn đọc được.

Nếu cần chuyển đổi nhiều version, đặt logic mapping vào lớp adapter trước khi tạo Influx point. Không để logic tương thích schema rải trong các listener.

## 9. Consumer chuyển event thành time-series point

Consumer nhận event, xác thực payload, chuyển thành `Point` và ghi InfluxDB. Ví dụ dưới đây dùng InfluxDB 2.x Java client.

Dependency tham khảo:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Tạo service chuyển đổi:

~~~java
@Service
public class SensorReadingWriter {

    private final WriteApiBlocking writeApi;

    public SensorReadingWriter(InfluxDBClient client) {
        this.writeApi = client.getWriteApiBlocking();
    }

    public void write(SensorReadingRecorded event) {
        Point point = Point.measurement("sensor_readings")
            .addTag("site", event.site())
            .addTag("sensor_id", event.sensorId())
            .addField("temperature_c", event.temperatureC())
            .addField("sequence", event.sequence())
            .addField("schema_version", event.schemaVersion())
            .time(
                event.occurredAt().toEpochMilli(),
                WritePrecision.MS
            );

        writeApi.writePoint(point);
    }
}
~~~

Ví dụ này dùng timestamp millisecond. Nếu nguồn phát sinh nhiều phép đo cùng series trong một millisecond, chọn precision phù hợp hơn và bảo đảm timestamp phản ánh độ phân giải thật của nguồn. Không tự tăng timestamp ngẫu nhiên chỉ để tránh duplicate vì sẽ làm sai thời gian đo.

`WriteApiBlocking.writePoint()` trả về sau khi thao tác ghi đồng bộ hoàn tất hoặc ném lỗi. Đây là cách dễ hiểu cho ví dụ consumer cần chỉ xác nhận message sau khi InfluxDB đã nhận write thành công.

### 9.1. Chọn tag và field cho projection

| Giá trị event | Cách lưu đề xuất | Lý do |
| --- | --- | --- |
| `site` | Tag nếu số site hữu hạn | Thường dùng để filter/group |
| `sensorId` | Tag nếu cardinality được kiểm soát và thường query theo thiết bị | Cho phép lọc series theo sensor |
| `temperatureC` | Float field | Số đo thay đổi theo thời gian |
| `sequence` | Integer field | Giá trị quan sát, không phải dimension |
| `schemaVersion` | Integer field | Metadata payload |
| `occurredAt` | Timestamp của point | Trục thời gian đo |
| `eventId` | Giữ trong event/outbox; chỉ ghi field nếu cần tra cứu phụ | Field không làm point trở nên duy nhất |

Đừng biến mọi thuộc tính thành tag. Tag có giá trị duy nhất cho từng event như UUID hoặc request ID có thể làm tăng cardinality rất nhanh. Dùng tag cho dimension ổn định, được truy vấn thường xuyên; dùng field cho số đo và dữ liệu thay đổi liên tục.

## 10. Consumer acknowledgement và thời điểm xác nhận message

Một consumer chỉ nên báo xử lý thành công sau khi write InfluxDB thành công.

Với Spring AMQP, listener container có chế độ acknowledgement. Ở chế độ `AUTO` mặc định, container xác nhận message khi listener hoàn tất bình thường; nếu listener ném exception, error handling/retry policy quyết định delivery tiếp theo.

Ví dụ:

~~~java
@Component
public class SensorReadingListener {

    private final SensorReadingWriter writer;

    public SensorReadingListener(SensorReadingWriter writer) {
        this.writer = writer;
    }

    @RabbitListener(queues = "${app.messaging.sensor-reading-queue}")
    public void handle(SensorReadingRecorded event) {
        writer.write(event);
    }
}
~~~

Nếu `writer.write()` ném exception, listener không hoàn tất bình thường. Cấu hình retry/requeue sẽ quyết định message có được giao lại hay bị reject/dead-letter.

Không dùng API ghi Influx bất đồng bộ theo cách enqueue rồi return ngay nếu container sẽ ack khi listener return. Với `WriteApi` chạy nền, việc đưa point vào buffer không đồng nghĩa point đã được flush và server xác nhận. Nếu dùng batch async để tăng throughput, phải thiết kế acknowledgement theo kết quả flush/callback của batch và biết chính xác những message nào thuộc batch thành công.

### 10.1. Retry có giới hạn và Dead Letter Queue

Cấu hình retry phải có giới hạn, backoff và dead-letter path. Ví dụ property retry của Spring Boot cần được đối chiếu đúng version:

Ví dụ dưới đây dùng tên property của Spring Boot 3.5:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        retry:
          enabled: true
          initial-interval: 1s
          multiplier: 2
          max-interval: 30s
          max-attempts: 5
~~~

Trong Spring Boot 4.0, property tương ứng đổi tên thành `max-retries`. Không khai báo cả hai; dùng đúng tên theo BOM đang quản lý ứng dụng.

Khi hết số lần retry, cấu hình recoverer và broker dead-letter exchange/queue quyết định message được chuyển đi đâu. Không giả định chỉ khai báo retry là đã có DLQ; phải khai báo queue, dead-letter exchange và routing phù hợp.

| Lỗi | Cách xử lý thường phù hợp |
| --- | --- |
| InfluxDB timeout hoặc unavailable | Retry có backoff |
| HTTP 429/rate limit | Tôn trọng retry-after nếu client/API hỗ trợ |
| HTTP 5xx | Retry có giới hạn |
| Payload thiếu field bắt buộc | Reject và đưa DLQ để điều tra |
| Schema version không hỗ trợ | DLQ hoặc queue tương thích riêng |
| Token bị revoke/401 | Dừng retry dày đặc, báo lỗi cấu hình và phục hồi sau khi cấp credential đúng |
| Measurement/schema conflict | DLQ hoặc quarantine, sửa mapping trước khi replay |

Không requeue vô hạn khi lỗi là vĩnh viễn. Nếu mọi consumer đều lập tức requeue một message không thể xử lý, hệ thống có thể tạo redelivery loop tiêu thụ CPU và băng thông mà không tiến triển.

## 11. Idempotency: chấp nhận message đến nhiều lần

Trong hệ thống phân tán, một event có thể được gửi hoặc giao nhiều lần:

- Publisher không nhận được confirm dù broker đã nhận message.
- Relay chết sau khi publish nhưng trước khi đánh dấu outbox.
- Consumer ghi InfluxDB thành công rồi chết trước khi ack.
- Broker giao lại message khi consumer connection bị đóng trước acknowledgement.

Vì vậy, không xây hệ thống dựa trên giả định “mỗi event chỉ chạy đúng một lần”.

### 11.1. Idempotency ở outbox

Giữ event ID ổn định từ lúc tạo outbox tới lúc publish. Không tạo UUID mới mỗi lần retry.

Relay chỉ đánh dấu PUBLISHED sau publisher confirm. Nếu không biết broker đã nhận hay chưa, retry cùng event ID; consumer có thể nhận duplicate.

### 11.2. Idempotency ở InfluxDB 2.x

Trong InfluxDB 2.x, point được nhận diện theo measurement, tag set và timestamp. Khi ghi lại point có cùng identity:

- Field set mới được hợp nhất với field set cũ.
- Field key trùng sẽ nhận giá trị mới.
- Một field `event_id` không làm point có identity mới vì field không tham gia tag set.

Do đó, projection phải tạo point deterministically: cùng event tạo cùng measurement, tag set, timestamp và field values. Retry ghi lại cùng point sẽ có kết quả ổn định khi nội dung giống nhau.

Tuy nhiên, nếu hai event khác nhau cùng measurement, tag set và timestamp, chúng có thể va chạm và hợp nhất thành một point. Ví dụ hai phép đo cùng sensor, cùng millisecond, cùng tag set có thể ghi đè field của nhau.

Giải pháp:
- Dùng timestamp có precision đủ với tốc độ đo thực tế.
- Không làm tròn timestamp nếu có thể tạo collision.
- Dùng sequence hoặc event identity trong nguồn nghiệp vụ để phát hiện sự kiện trùng.
- Nếu cần lưu từng event độc lập với identity riêng, giữ event trong relational/event store; InfluxDB có thể là projection tổng hợp.
- Chỉ thêm event ID làm tag khi thực sự cần query theo từng event và đã đánh giá chi phí cardinality.

Không coi InfluxDB là kho deduplication tổng quát thay cho event ID và trạng thái xử lý của ứng dụng.

### 11.3. Không nhầm semantics giữa InfluxDB 2 và 3

Ví dụ duplicate-point ở trên áp dụng cho InfluxDB 2.x TSM. InfluxDB 3 Core có quy tắc xử lý duplicate và overwrite khác; tài liệu InfluxDB 3 cảnh báo không dựa vào write delay để xác định thứ tự ghi đè. Nếu dùng Java client v3 hoặc InfluxDB 3, phải thiết kế append-only/identity theo tài liệu của phiên bản đó, không sao chép giả định dedup v2.

## 12. Ordering và phân vùng theo thực thể

Không phải mọi metric cần thứ tự xử lý nghiêm ngặt. Nhưng với counter, trạng thái thiết bị hoặc sự kiện chuyển trạng thái, thứ tự có thể ảnh hưởng kết quả.

Ví dụ một thiết bị phát:
1. `started`
2. `running`
3. `stopped`

Nếu consumer xử lý `stopped` trước `running`, projection trạng thái có thể sai.

Biện pháp:
- Đưa `aggregateId` hoặc `sensorId` vào event.
- Dùng `sequence` tăng dần theo thực thể nếu producer có thể cấp.
- Route cùng một key vào cùng partition/queue khi broker và topology hỗ trợ.
- Giới hạn concurrency khi cần xử lý tuần tự.
- Consumer kiểm tra sequence và phát hiện event đến muộn hoặc bị thiếu.
- Với metric gauge độc lập, có thể cho phép xử lý song song và dùng `occurredAt` để đặt timestamp.

RabbitMQ có thể giao nhiều message đồng thời cho nhiều consumer; không mặc định rằng thứ tự hoàn tất xử lý luôn giống thứ tự publish. Nếu cần ordering, phải thiết kế partition và concurrency rõ ràng, không chỉ dựa vào một queue.

## 13. Batch và backpressure

Queue giúp hấp thụ burst nhưng không làm InfluxDB có năng lực ghi vô hạn. Nếu tốc độ producer lớn hơn tốc độ consumer trong thời gian dài, queue depth sẽ tăng.

Các chỉ số cần theo dõi:
- Message publish rate và consume rate.
- Ready/unacknowledged queue count.
- Age của message cũ nhất.
- Outbox pending count và tuổi outbox cũ nhất.
- Retry rate, DLQ count và lỗi publisher confirm.
- InfluxDB write latency, error rate và HTTP 429/5xx.
- Consumer concurrency, CPU, memory và connection pool.

### 13.1. Prefetch và concurrency

Prefetch giới hạn số message chưa ack được giao cho consumer/channel. Prefetch quá lớn có thể làm tăng bộ nhớ và số message đang giữ trong consumer. Prefetch quá nhỏ có thể giảm throughput nếu xử lý từng message có latency cao.

Tăng concurrency chỉ khi InfluxDB có thể nhận thêm write, consumer không cần strict ordering cho cùng key hoặc đã partition phù hợp, connection pool đủ và retry không tạo burst mới khi dịch vụ phục hồi.

### 13.2. Batch ghi InfluxDB

Khi throughput lớn, gom nhiều point vào batch có thể giảm overhead network và request. InfluxDB 2.x Java client cung cấp API write đồng bộ và bất đồng bộ.

Quy tắc an toàn:
- Nếu consumer chỉ ack từng message sau `WriteApiBlocking`, semantics rõ nhưng có thể tốn nhiều request.
- Nếu gom batch, chỉ ack các message sau khi batch flush thành công.
- Nếu batch thất bại toàn bộ, không ack message trong batch đó.
- Nếu có partial failure, cần API/callback cung cấp kết quả theo phạm vi đủ để biết message nào được chấp nhận.
- Không ack chỉ vì `WriteApi` đã nhận point vào buffer nội bộ.
- Giới hạn batch size và flush interval để cân bằng throughput với latency.

Backpressure có thể xử lý bằng giảm consumer concurrency, giới hạn prefetch, tạm dừng consumption hoặc để queue giữ backlog trong ngưỡng dung lượng đã tính. Không giải quyết backlog bằng cách tăng vô hạn memory buffer của ứng dụng.

## 14. Queue không thay thế database và outbox

Queue là phương tiện truyền message; message có thể bị xóa sau acknowledgement hoặc hết retention. Không dùng queue làm hồ sơ nghiệp vụ duy nhất.

Nếu event phải được audit hoặc replay sau nhiều tháng:
- Giữ business state và outbox/event log theo retention phù hợp.
- Lưu payload/schema version đủ để tái phát.
- Có quy trình replay giới hạn theo khoảng thời gian hoặc event ID.
- Theo dõi version mapping khi rebuild InfluxDB projection.

Nếu dùng CDC như Debezium để đọc transaction log của database, CDC connector có thể thay thế phần polling outbox relay. Nhưng event contract, consumer idempotency, retry và DLQ vẫn cần thiết. CDC không tự làm cho write InfluxDB và transaction database trở thành một transaction nguyên tử.

## 15. Chọn kiến trúc theo yêu cầu

| Yêu cầu | Kiến trúc khuyến nghị | Lý do |
| --- | --- | --- |
| Telemetry có thể mất vài điểm | Gateway → InfluxDB trực tiếp | Đơn giản, ít thành phần |
| Service ghi metric phụ, có thể tái tạo | DB commit → best-effort listener hoặc job rebuild | Không cần queue nếu có nguồn phục hồi |
| Event nghiệp vụ không được mất | DB transaction + outbox + broker + consumer | Lưu event bền vững cùng business state |
| Burst ingest lớn | Outbox/producer → durable queue → batch consumer | Điều tiết tốc độ và hấp thụ burst |
| Nhiều downstream consumer | Outbox → exchange/topic → nhiều queue | Tách consumer theo mục đích |
| Dashboard chấp nhận trễ vài giây | Async projection | Tách latency request nghiệp vụ khỏi InfluxDB |
| Cần replay projection | Outbox/event log/CDC có retention | Có nguồn để xây dựng lại |

Đặt câu hỏi trước khi thêm RabbitMQ:
- Nguồn dữ liệu có thể gửi lại không?
- Mất một số metric có gây sai nghiệp vụ không?
- Có cần retry khi InfluxDB downtime không?
- Có cần hấp thụ burst hoặc mở rộng consumer độc lập không?
- Có cần nhiều consumer nhận cùng event không?
- Có cần replay/backfill không?

Nếu phần lớn câu trả lời là không, queue có thể chỉ làm hệ thống phức tạp hơn.

## 16. Triển khai cấu hình Spring Boot tham khảo

Với Spring Boot, có thể dùng Spring Data JDBC/JPA hoặc JDBC starter cho database nghiệp vụ, Spring AMQP/RabbitMQ starter khi dùng RabbitMQ và InfluxDB 2.x Java client để ghi projection.

Ví dụ cấu hình queue:

~~~yaml
app:
  messaging:
    sensor-reading-queue: `{RABBITMQ_SENSOR_QUEUE:telemetry.sensor.reading}

spring:
  rabbitmq:
    host: `{RABBITMQ_HOST:localhost}
    port: `{RABBITMQ_PORT:5672}
    username: `{RABBITMQ_USERNAME:guest}
    password: `{RABBITMQ_PASSWORD:}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        retry:
          enabled: true
          initial-interval: 1s
          multiplier: 2
          max-interval: 30s
          max-attempts: 5
~~~

Các giá trị ví dụ dành cho môi trường local. Production cần credential riêng, TLS nếu broker đi qua mạng không tin cậy, durable exchange/queue, persistent message delivery và dead-letter topology.

Khai báo dependency Spring Boot AMQP starter theo BOM:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Với outbox, service cần `@EnableScheduling` nếu relay chạy bằng `@Scheduled`, hoặc dùng một worker riêng. Không đặt logic publish trực tiếp trong entity callback hoặc JPA lifecycle hook; hãy giữ transaction boundary ở service layer.

## 17. Quan sát và vận hành luồng tích hợp

Một pipeline event có nhiều điểm có thể chậm hoặc lỗi. Chỉ theo dõi số lượng message trong queue là chưa đủ.

| Vùng | Metric/đầu mối cần quan sát | Dấu hiệu bất thường |
| --- | --- | --- |
| API/business DB | Transaction latency, rollback rate, connection pool | DB chậm hoặc transaction rollback tăng |
| Outbox | Pending rows, oldest pending age, attempts, lease expiry | Relay bị dừng hoặc không theo kịp |
| Publisher | Confirm latency, nack, returned/unroutable | Broker/exchange/routing sai |
| RabbitMQ | Queue depth, unacked count, consumer count, redelivery | Consumer thiếu năng lực hoặc lỗi lặp |
| Consumer | Processing latency, exception rate, batch size | Mapping hoặc InfluxDB write lỗi |
| InfluxDB | Write latency, write errors, rate limit, series cardinality | Ingest chậm hoặc schema gây tải |
| DLQ | Message count, oldest age, reason | Cần điều tra và replay |

Dùng event ID làm correlation ID xuyên qua log của API, outbox relay và consumer. Không log toàn bộ payload hoặc credential. Log cần cho phép trả lời:
- Event được tạo ở transaction nào?
- Outbox row đã được claim/publish chưa?
- Broker có confirm không?
- Consumer đã xử lý event bao nhiêu lần?
- InfluxDB write có thành công không?
- Nếu vào DLQ, nguyên nhân là gì?

## 18. Kịch bản lỗi và cách phục hồi

### 18.1. Database commit thành công, relay đang dừng

Outbox row vẫn nằm trong database ở trạng thái pending. Khi relay hoạt động lại, nó tiếp tục claim và publish. Theo dõi tuổi pending để phát hiện backlog.

### 18.2. Broker nhận message nhưng publisher confirm bị mất

Relay không thể biết chắc broker đã nhận hay chưa. Relay retry cùng event ID. Consumer có thể nhận duplicate; idempotent projection xử lý việc đó.

### 18.3. Consumer ghi InfluxDB thành công rồi chết trước ack

Broker giao lại message. Consumer ghi lại point. Với InfluxDB 2.x, nếu measurement, tag set, timestamp và field values giống nhau, thao tác ghi lại có thể hội tụ về cùng point. Nếu event khác nhau nhưng identity trùng, dữ liệu có thể bị hợp nhất/ghi đè; cần xử lý collision từ thiết kế schema.

### 18.4. InfluxDB unavailable kéo dài

Listener thất bại, retry có giới hạn. Message sau đó được đưa vào DLQ theo topology đã cấu hình. Queue giữ backlog trong thời gian outage; sau khi InfluxDB phục hồi, operator có thể replay DLQ theo batch có kiểm soát.

Không bật requeue vô hạn nếu lỗi không thể tự hết. Cần có cảnh báo khi DLQ tăng hoặc oldest message age vượt ngưỡng.

### 18.5. Event schema mới nhưng consumer cũ

Consumer kiểm tra `schemaVersion`. Nếu chưa hỗ trợ, route vào DLQ/compatibility queue thay vì ghi một phần dữ liệu sai schema. Triển khai consumer tương thích rồi replay event.

### 18.6. InfluxDB nhận write nhưng query chưa thấy ngay

Không giả định mọi query sẽ phản ánh write ngay tức thì trong mọi phiên bản/deployment. Đối chiếu write response, bucket/database, time range, retention và semantics của server. Projection bất đồng bộ vốn đã có độ trễ so với transaction nghiệp vụ.

## 19. Bài thực hành có đáp án

**Bài 1 — Chọn source of truth.** Trạng thái thanh toán và nhiệt độ cảm biến nên được lưu chính ở đâu?

**Đáp án:** Trạng thái thanh toán thuộc database nghiệp vụ; nhiệt độ theo thời gian thuộc InfluxDB. Không dùng InfluxDB làm nguồn xác nhận transaction thanh toán.

**Bài 2 — Dual write.** Vì sao `@Transactional` quanh JDBC update và Influx HTTP write không bảo đảm cả hai cùng commit?

**Đáp án:** Transaction manager của JDBC không tự enlist InfluxDB HTTP API vào cùng transaction ACID. Một bên có thể thành công trong khi bên kia thất bại.

**Bài 3 — AFTER_COMMIT.** `@TransactionalEventListener` mặc định chạy phase nào? Nó có bền vững qua process crash không?

**Đáp án:** Mặc định `AFTER_COMMIT`. Nó không tự tạo durable queue; process có thể dừng sau commit trước khi listener hoàn tất.

**Bài 4 — Outbox.** Business row và outbox row phải được ghi như thế nào?

**Đáp án:** Cùng một transaction và cùng relational database/transaction manager để commit hoặc rollback cùng nhau.

**Bài 5 — Publisher confirm.** Publisher confirm chứng minh consumer đã xử lý message chưa?

**Đáp án:** Chưa. Nó xác nhận broker đã nhận trách nhiệm trên chặng publish; consumer acknowledgement là xác nhận riêng sau xử lý.

**Bài 6 — Consumer ack.** Vì sao không ack sau khi gọi asynchronous `WriteApi` nếu point mới chỉ được enqueue vào buffer?

**Đáp án:** Vì write có thể chưa được flush hoặc server chưa xác nhận. Listener cần chờ kết quả flush/ghi thành công trước khi ack.

**Bài 7 — Event identity.** `event_id` lưu trong field có làm point InfluxDB 2.x trở nên duy nhất không?

**Đáp án:** Không. Point identity dựa trên measurement, tag set và timestamp; field không tham gia identity.

**Bài 8 — Retry.** Khi nào nên route message vào DLQ?

**Đáp án:** Khi hết retry hoặc payload/schema/lỗi cấu hình không thể tự phục hồi; DLQ cho phép điều tra và replay có kiểm soát.

**Bài 9 — Queue có bắt buộc không?** Gateway gửi metric có thể buffer và retry cục bộ. Có cần thêm RabbitMQ không?

**Đáp án:** Không nhất thiết. Nếu không cần tách tải, nhiều consumer, replay hoặc durable retry tập trung, ghi trực tiếp có thể đủ.

**Bài 10 — Ordering.** Một thiết bị phát các event chuyển trạng thái cần đúng thứ tự. Cần bổ sung gì?

**Đáp án:** Dùng key theo thiết bị, sequence tăng dần, routing/partition nhất quán và giới hạn concurrency phù hợp; không dựa vào thứ tự hoàn tất của nhiều consumer.

## 20. Checklist thiết kế trước khi triển khai

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Data ownership | DB nào là source of truth cho mỗi entity? | Không có hai nguồn chủ sở hữu trạng thái nghiệp vụ |
| Transaction | Các thay đổi nghiệp vụ nào phải commit cùng nhau? | Được gom trong relational transaction |
| Projection | InfluxDB lưu phép đo hay trạng thái nghiệp vụ? | Chủ yếu là time-series projection |
| Queue necessity | Có cần retry, burst buffering, replay hoặc fan-out? | Broker chỉ được thêm khi có lý do |
| Outbox | Business row và event có atomic không? | Cùng database transaction |
| Relay | Có lease, batch limit và recovery? | Relay crash không làm mất outbox row |
| Publisher | Có confirms và mandatory returns? | Biết broker nhận/routing message |
| Consumer | Ack sau write thành công? | Không ack sau enqueue bất đồng bộ |
| Retry | Có backoff và giới hạn? | Không có redelivery loop vô hạn |
| DLQ | Có topology và quy trình xử lý? | Poison message không chặn queue chính |
| Idempotency | Event ID có ổn định? | Retry không đổi event identity |
| Influx schema | Tag dimensions có cardinality hợp lý? | Không biến UUID/event ID thành tag vô tội vạ |
| Timestamp | Dùng event time và precision phù hợp? | Không tạo collision do làm tròn |
| Ordering | Có yêu cầu thứ tự theo aggregate? | Sequence/partition/concurrency được thiết kế |
| Backpressure | Có giới hạn prefetch, concurrency và batch? | Consumer không vượt năng lực InfluxDB |
| Replay | Có nguồn dữ liệu và version mapping? | Projection có thể xây dựng lại |
| Observability | Theo dõi outbox, queue, DLQ và Influx writes? | Phát hiện được điểm nghẽn từng chặng |
| Security | Payload và log có secret/PII? | Chỉ truyền dữ liệu cần thiết |

## 21. Phạm vi phiên bản và giới hạn kiến trúc

Ví dụ Java write trong bài dùng InfluxDB 2.x Java client và RabbitMQ qua Spring AMQP. Các nguyên tắc về source of truth, transaction boundary, outbox, publisher confirm, consumer acknowledgement, retry và idempotency không phụ thuộc hoàn toàn vào InfluxDB.

Các điểm phải kiểm tra lại khi đổi phiên bản:
- InfluxDB 2.x và 3.x có semantics duplicate-point khác nhau; không mang giả định overwrite v2 sang v3.
- Java client v2 và v3 có artifact/API khác nhau.
- Property names, retry configuration và listener behavior của Spring Boot/Spring AMQP có thể thay đổi giữa release.
- RabbitMQ queue type, delivery limit và dead-letter behavior phụ thuộc broker version và queue type.
- SQL claim query như `SKIP LOCKED` phụ thuộc hệ quản trị quan hệ; cần dùng cú pháp tương đương nếu không phải PostgreSQL.

Không có distributed transaction tự động bao phủ relational DB, RabbitMQ và InfluxDB trong mẫu này. Kiến trúc đạt độ tin cậy bằng local transaction + outbox + publisher confirms + consumer acknowledgements + retry + idempotent projection và giám sát.

## 22. Tài liệu chính thức để tra cứu

1. [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — `@TransactionalEventListener`, các phase BEFORE_COMMIT/AFTER_COMMIT/AFTER_ROLLBACK và hành vi khi không có transaction.
2. [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) — transaction manager, rollback semantics và giới hạn proxy.
3. [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) — `RabbitTemplate`, `@RabbitListener`, retry và listener container.
4. [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html) — correlated confirms, callbacks và returned messages.
5. [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/) và [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/) — tên property retry của listener theo phiên bản.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ack, publisher confirm, prefetch, nack và requeue.
7. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — at-least-once delivery, retransmission, duplicate và idempotent consumer.
8. [InfluxDB 2.x Java client](https://github.com/influxdata/influxdb-client-java) — dependency, `WriteApiBlocking`, `WriteApi` và ví dụ ghi/query.
9. [InfluxDB 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — point identity và quy tắc hợp nhất field của duplicate point.
10. [InfluxDB 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — chọn tag/field và kiểm soát cardinality.
11. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — các lưu ý duplicate/overwrite khác trong InfluxDB 3.

> **Nguyên tắc kiến trúc:** database nghiệp vụ giữ trạng thái cần transaction; InfluxDB giữ projection chuỗi thời gian; broker vận chuyển sự kiện khi cần tách tải và retry. Ghi business row cùng outbox trong một transaction, xác nhận publish ở phía producer, chỉ ack consumer sau write thành công và thiết kế projection idempotent để chịu được giao hàng lặp.
