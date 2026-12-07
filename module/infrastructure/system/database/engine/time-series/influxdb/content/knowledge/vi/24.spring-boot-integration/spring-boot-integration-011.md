# Flush khi dừng ứng dụng và theo dõi số điểm chưa được gửi

> **Chương:** Tích hợp Spring Boot  
> **Phạm vi:** Quản lý vòng đời ghi bất đồng bộ khi Spring Boot dừng: ngừng nhận dữ liệu mới, flush batch đang chờ, đóng WriteApi/client đúng thứ tự và theo dõi số điểm đã gửi, được xác nhận, đang retry hoặc bị loại bỏ. Bài dùng InfluxDB 2 Java client làm ví dụ chính vì API WriteApi cung cấp batch writer và write events.
>
> **Kết quả cần đạt:** Biết vì sao write bất đồng bộ có thể còn dữ liệu trong bộ đệm khi ứng dụng thoát; tích hợp WriteApi thành singleton Spring bean; flush trước khi đóng tài nguyên; thu thập success, retry, error và backpressure events; phân biệt pending estimate với số chưa gửi chính xác; và thiết kế shutdown an toàn cho container.

## 1. Vì sao phải xử lý shutdown riêng?

Với API ghi bất đồng bộ, lời gọi write thường chỉ đưa point vào pipeline của client. Client có thể gom nhiều point thành batch và gửi ở background thread khi đạt một trong các điều kiện:
- Batch đạt số point cấu hình.
- Đến thời điểm flush interval.
- Ứng dụng gọi flush.
- Client bắt đầu đóng tài nguyên.

Vì vậy, khi phương thức publish trả về, không có nghĩa server đã nhận và xác nhận point. Nếu JVM dừng trước khi batch được gửi hoặc trước khi retry hoàn tất, dữ liệu còn trong bộ đệm có thể chưa đến InfluxDB.

Một vòng đời ghi an toàn cần có thứ tự:

1. Ngừng nhận dữ liệu mới.
2. Chờ các producer đang ghi hoàn tất thao tác enqueue.
3. Yêu cầu client flush batch còn chờ.
4. Theo dõi success/error event và thời gian flush.
5. Đóng WriteApi để dừng background writer.
6. Đóng InfluxDBClient và các tài nguyên HTTP liên quan.
7. Cho tiến trình kết thúc trong thời hạn shutdown của nền tảng.

Không gọi close quá sớm khi producer vẫn đang enqueue. Cũng không coi flush là bằng chứng rằng mọi point đã được server xác nhận; cần theo dõi success event hoặc dùng một hàng đợi do ứng dụng kiểm soát nếu cần trạng thái chính xác.

### 1.1. Những trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
| --- | --- |
| Submitted | Ứng dụng đã gọi write và client chấp nhận thao tác enqueue |
| Buffered | Point đang chờ gom batch hoặc chờ worker gửi |
| In flight | Batch đang được gửi tới InfluxDB |
| Retrying | Request thất bại tạm thời và client đang chờ retry |
| Confirmed | Client nhận response thành công từ server |
| Dropped | Point bị loại khỏi buffer do backpressure hoặc giới hạn buffer |
| Failed | Write kết thúc bằng lỗi không được retry hoặc đã hết retry policy |

Một điểm có thể chuyển từ buffered sang in flight, retrying rồi confirmed. Nếu request đã tới server nhưng response bị mất, client có thể không biết server đã commit hay chưa. Đây là lý do retry không tự động bảo đảm exactly-once.

---

## 2. Chọn đúng Java client và Spring integration

API flush, event listener và WriteApi được mô tả trong bài này thuộc Java client InfluxDB 2.x.

| Server | Java client | Cách quản lý write |
| --- | --- | --- |
| InfluxDB 2.x | influxdb-client-java | WriteApi bất đồng bộ, flush(), close(), WriteSuccessEvent và backpressure events |
| InfluxDB 1.x | influxdb-java | enableBatch(), disableBatch(), close() và batch exception handler |
| InfluxDB 3 | influxdb3-java | Client v3 có API write trực tiếp và close(); không dùng WriteApi event model của client v2 |

Không sao chép API WriteApi của v2 sang client v3. Với client v3, nếu ứng dụng cần batch queue hoặc đếm chính xác pending points, hãy quản lý queue ở tầng ứng dụng và đóng client trong lifecycle của Spring.

### 2.1. Spring Boot integration cho InfluxDB 2.x

Spring integration cung cấp auto-configuration cho InfluxDBClient, Actuator health và tích hợp Micrometer. Ví dụ dependency:

~~~xml
<dependency>
  <groupId>com.influxdb</groupId>
  <artifactId>influxdb-spring</artifactId>
  <version>8.0.0</version>
</dependency>
~~~

Phiên bản 8.0.0 của module Spring nhắm tới Spring Boot 4.x. Nếu ứng dụng đang dùng Spring Boot 3.x hoặc cũ hơn, hãy chọn phiên bản client Spring tương thích với Spring Boot hiện tại; không ép module 8.0.0 vào một nền tảng cũ hơn.

Auto-configuration tạo InfluxDBClient từ cấu hình ứng dụng. WriteApi vẫn nên được tạo một lần và dùng như singleton; không tạo WriteApi mới cho từng point.

### 2.2. Cấu hình kết nối

Ví dụ application.yml:

~~~yaml
influx:
  url: ${INFLUX_URL}
  token: ${INFLUX_TOKEN}
  org: ${INFLUX_ORG}
  bucket: ${INFLUX_BUCKET}
~~~

Các giá trị được lấy từ environment hoặc secret manager. Không commit token thật vào source control.

Khi Spring integration đã cung cấp InfluxDBClient bean, các bean ghi dữ liệu có thể inject client đó. Nếu tự cấu hình client thay vì dùng auto-configuration, khai báo bean có destroy method close để Spring đóng client khi context dừng.

---

## 3. WriteApi là singleton và phải được đóng

### 3.1. Dùng makeWriteApi()

WriteApi là API bất đồng bộ, không blocking, dùng background thread để gửi dữ liệu. Tài liệu client khuyến nghị dùng một instance lâu dài cho ứng dụng.

Dùng:

~~~java
WriteApi writeApi = influxDBClient.makeWriteApi();
~~~

Nếu cần cấu hình batch/retry:

~~~java
WriteApi writeApi = influxDBClient.makeWriteApi(writeOptions);
~~~

Không tạo WriteApi trong mỗi lần gọi service:

~~~java
// Không nên: tạo writer mới cho mỗi point.
public void publish(Point point) {
    WriteApi api = influxDBClient.makeWriteApi();
    api.writePoint(point);
}
~~~

Việc tạo writer liên tục làm tăng số background thread, buffer và tài nguyên HTTP; đồng thời khiến shutdown khó xác định writer nào còn point chưa gửi.

### 3.2. Phân biệt flush và close

| Method | Vai trò |
| --- | --- |
| flush() | Buộc client gửi các write đang chờ trong batch buffer mà không đợi batchSize hoặc flushInterval |
| close() | Đóng các thread phục vụ asynchronous batch writing |
| InfluxDBClient.close() | Đóng client và tài nguyên kết nối của nó |

Thứ tự thông thường là gọi flush trước, sau đó close WriteApi, cuối cùng close InfluxDBClient. Trong Spring, khai báo destroy method để container quản lý việc đóng tài nguyên; không để nhiều bean cùng sở hữu và đóng một client hai lần.

### 3.3. Cấu hình WriteOptions

Ví dụ cấu hình batch và retry:

~~~java
WriteOptions writeOptions = WriteOptions.builder()
    .batchSize(1000)
    .flushInterval(1000)
    .retryInterval(5000)
    .maxRetries(5)
    .maxRetryDelay(125000)
    .maxRetryTime(180000)
    .exponentialBase(2)
    .bufferLimit(10000)
    .captureBackpressureData(true)
    .backpressureStrategy(BackpressureOverflowStrategy.DROP_OLDEST)
    .build();
~~~

Ý nghĩa:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| batchSize | Số point gom vào một batch |
| flushInterval | Thời gian tối đa trước khi batch được flush, tính bằng millisecond |
| retryInterval | Thời gian chờ retry khi server không cung cấp Retry-After |
| maxRetries | Số lần retry tối đa |
| maxRetryDelay | Trần thời gian chờ giữa các lần retry |
| maxRetryTime | Tổng thời gian retry tối đa |
| exponentialBase | Hệ số tăng thời gian retry |
| bufferLimit | Số point tối đa trong retry buffer |
| captureBackpressureData | Thu thập Line Protocol bị ảnh hưởng để đưa vào BackpressureEvent |
| backpressureStrategy | Cách xử lý khi buffer chịu backpressure |

Các giá trị trên chỉ là ví dụ. Hãy chọn batchSize, flushInterval và retry budget theo tốc độ ingest, SLA và khả năng chịu tải của server.

Lưu ý:
- retryInterval, flushInterval, maxRetryDelay và maxRetryTime dùng millisecond.
- Retry policy có thể dùng Retry-After từ server.
- bufferLimit là giới hạn retry buffer; khi buffer đầy, point cũ nhất có thể bị loại bỏ.
- captureBackpressureData mặc định là false; bật nó làm client giữ thêm dữ liệu Line Protocol cho event, có chi phí bộ nhớ và CPU.
- BackpressureStrategy mặc định là DROP_OLDEST.

---

## 4. Đưa WriteApi vào Spring bean lifecycle

### 4.1. Khai báo WriteApi bean

Ví dụ dùng InfluxDBClient bean đã được Spring auto-configure:

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApi;
import com.influxdb.client.WriteOptions;
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;
import io.reactivex.rxjava3.core.BackpressureOverflowStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InfluxWriteConfiguration {

    @Bean(destroyMethod = "close")
    public WriteApi influxWriteApi(
            InfluxDBClient influxDBClient,
            InfluxWriteMonitor monitor) {

        WriteOptions options = WriteOptions.builder()
            .batchSize(1000)
            .flushInterval(1000)
            .retryInterval(5000)
            .maxRetries(5)
            .maxRetryDelay(125000)
            .maxRetryTime(180000)
            .bufferLimit(10000)
            .captureBackpressureData(true)
            .backpressureStrategy(BackpressureOverflowStrategy.DROP_OLDEST)
            .build();

        WriteApi writeApi = influxDBClient.makeWriteApi(options);

        writeApi.listenEvents(
            WriteSuccessEvent.class,
            event -> monitor.onSuccess(event)
        );

        writeApi.listenEvents(
            BackpressureEvent.class,
            event -> monitor.onBackpressure(event)
        );

        writeApi.listenEvents(
            WriteRetriableErrorEvent.class,
            event -> monitor.onRetriableError(event)
        );

        writeApi.listenEvents(
            WriteErrorEvent.class,
            event -> monitor.onWriteError(event)
        );

        return writeApi;
    }
}
~~~

Spring gọi close() của WriteApi khi bean bị hủy. Do WriteApi được tạo từ InfluxDBClient bean, Spring quản lý quan hệ phụ thuộc và hủy bean phụ thuộc trước bean mà nó phụ thuộc vào. Vì vậy WriteApi được đóng trước client.

Nếu tự tạo InfluxDBClient bean, cũng để Spring đóng nó bằng destroy method close. Không gọi client.close() từ nhiều component khác nhau.

### 4.2. Dừng producer trước khi flush

Một service ghi dữ liệu cần ngừng nhận write mới trước khi flush. Ví dụ:

~~~java
import com.influxdb.client.WriteApi;
import com.influxdb.client.write.Point;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class MetricsPublisher {

    private final WriteApi writeApi;
    private final InfluxWriteMonitor monitor;
    private final Object lifecycleLock = new Object();
    private final Logger log = LoggerFactory.getLogger(MetricsPublisher.class);

    private boolean accepting = true;

    public MetricsPublisher(
            WriteApi writeApi,
            InfluxWriteMonitor monitor) {
        this.writeApi = writeApi;
        this.monitor = monitor;
    }

    public void publish(Point point) {
        synchronized (lifecycleLock) {
            if (!accepting) {
                throw new IllegalStateException(
                    "Application is shutting down"
                );
            }

            monitor.recordSubmitted(1);

            try {
                writeApi.writePoint(point);
            } catch (RuntimeException ex) {
                monitor.recordEnqueueRejected(1);
                throw ex;
            }
        }
    }

    @PreDestroy
    public void stopAndFlush() {
        synchronized (lifecycleLock) {
            accepting = false;

            try {
                writeApi.flush();
            } catch (RuntimeException ex) {
                // Ghi log và phát tín hiệu shutdown không flush được.
                // WriteApi vẫn được Spring đóng sau lifecycle của bean này.
                log.error("InfluxDB flush failed during shutdown", ex);
            }
        }
    }
}
~~~

Đoạn ví dụ dùng một lock chung để không có producer nào enqueue đồng thời với thời điểm flush bắt đầu. Trong ứng dụng có throughput cao, có thể thay lock bằng cơ chế admission control hoặc SmartLifecycle, nhưng vẫn phải bảo đảm:
- Dừng scheduler/consumer nhận việc mới.
- Chờ các producer đang xử lý hoàn tất.
- Sau đó mới flush.
- Để Spring đóng WriteApi và InfluxDBClient theo thứ tự.

Vì MetricsPublisher phụ thuộc WriteApi, Spring hủy MetricsPublisher trước WriteApi. @PreDestroy của publisher vì vậy có thể gọi flush khi WriteApi vẫn còn hoạt động.

Với Spring Boot 3/4, dùng jakarta.annotation.PreDestroy. Ứng dụng Spring Boot 2 cũ có thể dùng javax.annotation.PreDestroy tùy nền tảng.

### 4.3. Không flush quá sớm

Nếu producer là @Scheduled, @Async, message listener hoặc executor riêng, chỉ gọi flush trong một bean khác là chưa đủ nếu các producer vẫn có thể enqueue sau đó.

Quy trình shutdown nên:
1. Ngừng lịch tạo công việc mới.
2. Dừng nhận message/request mới.
3. Chờ tác vụ đang chạy kết thúc trong giới hạn cho phép.
4. Đóng admission gate của MetricsPublisher.
5. Flush.
6. Đóng WriteApi và client.

Nếu server web dùng graceful shutdown, điều đó chỉ điều khiển việc ngừng nhận và hoàn tất HTTP request. Nó không tự động bảo đảm WriteApi đã flush.

---

## 5. Theo dõi write events

WriteApi phát ra bốn loại event quan trọng:

| Event | Ý nghĩa | Thông tin có thể lấy |
| --- | --- | --- |
| WriteSuccessEvent | Server đã trả response thành công cho batch | Line Protocol đã ghi thành công, bucket, organization, precision |
| BackpressureEvent | Client áp dụng backpressure | Lý do và danh sách point Line Protocol bị ảnh hưởng nếu capture được bật |
| WriteRetriableErrorEvent | Write gặp lỗi có thể retry | Throwable và retry interval |
| WriteErrorEvent | Write phát sinh lỗi | Throwable |

Các event giúp phân biệt:
- Point đã được server xác nhận.
- Client đang retry.
- Buffer đã chịu backpressure.
- Có lỗi ghi cần điều tra.

### 5.1. Đếm point từ WriteSuccessEvent

WriteSuccessEvent cung cấp getLineProtocol(). Có thể đếm số record bằng cách đếm các dòng không rỗng:

~~~java
private static long countLineProtocolPoints(String lineProtocol) {
    if (lineProtocol == null || lineProtocol.isBlank()) {
        return 0;
    }

    return Arrays.stream(lineProtocol.split("\\R"))
        .filter(line -> !line.isBlank())
        .count();
}
~~~

Ví dụ event listener:

~~~java
public void onSuccess(WriteSuccessEvent event) {
    long confirmedPoints = countLineProtocolPoints(
        event.getLineProtocol()
    );

    confirmed.add(confirmedPoints);
}
~~~

Một event có thể đại diện cho nhiều point vì client gửi batch. Không đếm mỗi event là một point; phải đếm các record trong Line Protocol.

### 5.2. Theo dõi retry

~~~java
public void onRetriableError(WriteRetriableErrorEvent event) {
    retryEvents.increment();

    log.warn(
        "InfluxDB write will retry after {} ms",
        event.getRetryInterval(),
        event.getThrowable()
    );
}
~~~

Event cho biết lỗi có thể retry và khoảng chờ dự kiến. Nó không cung cấp danh sách point trong batch. Không cộng retry event vào số point pending; đây là số lần retry, không phải số point.

### 5.3. Theo dõi lỗi ghi cuối cùng

~~~java
public void onWriteError(WriteErrorEvent event) {
    writeErrors.increment();
    log.error("InfluxDB write failed", event.getThrowable());
}
~~~

WriteErrorEvent cung cấp Throwable nhưng không mang danh sách point của batch. Vì vậy, chỉ từ event này không thể biết chính xác bao nhiêu point đã thất bại.

Khi gặp lỗi, cần ghi:
- Loại exception và HTTP status nếu có.
- Thời điểm.
- Database/bucket và pipeline phát sinh.
- Số point đang được ước lượng chưa xác nhận.
- Batch ID hoặc event ID nếu ứng dụng có outbox riêng.

Không log token hoặc toàn bộ payload nhạy cảm.

### 5.4. Theo dõi backpressure và point bị loại bỏ

Khi bật:

~~~java
.captureBackpressureData(true)
~~~

BackpressureEvent có thể chứa các dòng Line Protocol bị ảnh hưởng trong getDroppedLineProtocol().

Ví dụ:

~~~java
public void onBackpressure(BackpressureEvent event) {
    backpressureEvents.increment();

    List<String> affected = event.getDroppedLineProtocol();

    if (affected != null && !affected.isEmpty()) {
        droppedPoints.add(affected.size());
        log.error(
            "InfluxDB backpressure affected {} points, reason={}",
            affected.size(),
            event.getReason()
        );
    }
}
~~~

Ý nghĩa phụ thuộc chiến lược:
- DROP_OLDEST: các point cũ bị loại khỏi buffer.
- DROP_LATEST: các point mới vừa thêm bị loại.

Danh sách event là dữ liệu bị ảnh hưởng tại thời điểm backpressure, không phải API đọc toàn bộ queue depth hiện tại.

---

## 6. Theo dõi số point chưa được gửi

### 6.1. SDK không cung cấp queue depth chính xác

WriteApi công khai flush(), close() và event listeners; nó không cung cấp getter tổng quát để đọc số point hiện đang nằm trong batch buffer hoặc retry buffer.

Do đó, không nên viết metric tên pending_exact bằng cách suy đoán từ batchSize, bufferLimit hoặc số lần retry.

Có thể chia monitoring thành hai mức:

| Cách theo dõi | Độ chính xác | Dùng khi |
| --- | --- | --- |
| Đếm submitted và WriteSuccessEvent | Ước lượng số chưa xác nhận | Monitoring vận hành và cảnh báo backlog |
| Đếm thêm point bị loại qua BackpressureEvent | Ước lượng tốt hơn khi capture được bật | Phát hiện mất point do buffer overflow |
| Durable outbox do ứng dụng quản lý | Có trạng thái pending chính xác ở tầng ứng dụng | Cần audit, replay và không muốn phụ thuộc queue nội bộ của SDK |

### 6.2. Công thức pending estimate

Một metric ước lượng có thể tính:

~~~text
pending_estimate =
    submitted_points
    - confirmed_points
    - dropped_points
~~~

Trong đó:
- submitted_points tăng khi ứng dụng enqueue point thành công vào WriteApi.
- confirmed_points tăng theo số record trong WriteSuccessEvent.
- dropped_points tăng theo số record bị loại được BackpressureEvent báo về.

Công thức này chỉ là ước lượng:
- WriteErrorEvent không cung cấp số point của batch lỗi.
- WriteRetriableErrorEvent không cung cấp số point đang retry.
- Nếu captureBackpressureData tắt, event không có payload để đếm point bị ảnh hưởng.
- Một request có thể đã được server commit nhưng response bị mất.
- Khi ứng dụng restart, các LongAdder trong RAM bị mất.

Đặt tên metric là pending_estimate hoặc unconfirmed_points_estimate để không gây hiểu nhầm rằng đó là queue depth chính xác.

### 6.3. Ví dụ monitor dùng LongAdder và Micrometer

~~~java
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

@Component
public class InfluxWriteMonitor {

    private static final Logger log = LoggerFactory.getLogger(InfluxWriteMonitor.class);

    private final LongAdder submitted = new LongAdder();
    private final LongAdder confirmed = new LongAdder();
    private final LongAdder dropped = new LongAdder();

    private final Counter retryEvents;
    private final Counter writeErrors;
    private final Counter backpressureEvents;
    private final Counter enqueueRejected;

    public InfluxWriteMonitor(MeterRegistry registry) {
        retryEvents = Counter.builder("influx.write.retry.events")
            .register(registry);

        writeErrors = Counter.builder("influx.write.errors")
            .register(registry);

        backpressureEvents = Counter.builder("influx.write.backpressure.events")
            .register(registry);

        enqueueRejected = Counter.builder("influx.write.enqueue.rejected")
            .register(registry);

        Gauge.builder(
            "influx.write.points.pending.estimate",
            this,
            InfluxWriteMonitor::pendingEstimate
        ).register(registry);

        Gauge.builder(
            "influx.write.points.submitted",
            submitted,
            LongAdder::doubleValue
        ).register(registry);

        Gauge.builder(
            "influx.write.points.confirmed",
            confirmed,
            LongAdder::doubleValue
        ).register(registry);

        Gauge.builder(
            "influx.write.points.dropped",
            dropped,
            LongAdder::doubleValue
        ).register(registry);
    }

    public void recordSubmitted(long count) {
        submitted.add(count);
    }

    public void recordEnqueueRejected(long count) {
        submitted.add(-count);
        enqueueRejected.increment(count);
    }

    public void onSuccess(WriteSuccessEvent event) {
        confirmed.add(
            countLineProtocolPoints(event.getLineProtocol())
        );
    }

    public void onBackpressure(BackpressureEvent event) {
        backpressureEvents.increment();

        List<String> affected = event.getDroppedLineProtocol();
        if (affected != null) {
            dropped.add(affected.size());
        }
    }

    public void onRetriableError(WriteRetriableErrorEvent event) {
        retryEvents.increment();
    }

    public void onWriteError(WriteErrorEvent event) {
        writeErrors.increment();
    }

    public long pendingEstimate() {
        return Math.max(
            0,
            submitted.sum() - confirmed.sum() - dropped.sum()
        );
    }

    private static long countLineProtocolPoints(String lineProtocol) {
        if (lineProtocol == null || lineProtocol.isBlank()) {
            return 0;
        }

        return Arrays.stream(lineProtocol.split("\\R"))
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

Đây là ví dụ cho metric process-local. Nếu chạy nhiều replica Spring Boot, mỗi replica có gauge riêng. Khi muốn dashboard tổng hợp, dùng label instance/pod và aggregate tại Prometheus hoặc hệ thống metrics; không cộng nhầm gauge của các replica có cùng tên.

### 6.4. Cách đọc metric

| Metric | Cách diễn giải |
| --- | --- |
| influx.write.points.submitted | Tổng point ứng dụng đã enqueue |
| influx.write.points.confirmed | Tổng point có success response |
| influx.write.points.dropped | Point bị backpressure báo là ảnh hưởng/loại bỏ |
| influx.write.points.pending.estimate | Số point chưa được xác nhận theo công thức ước lượng |
| influx.write.retry.events | Số event retry |
| influx.write.errors | Số event write error |
| influx.write.backpressure.events | Số lần buffer chịu backpressure |
| influx.write.enqueue.rejected | Số point không enqueue được ở tầng ứng dụng |

Cảnh báo khi pending estimate tăng liên tục, retry tăng, backpressure xuất hiện hoặc confirmed rate thấp hơn submitted rate trong một khoảng thời gian.

---

## 7. Khi nào cần số pending chính xác?

Nếu hệ thống cần biết chính xác những point nào còn chưa được xác nhận, không nên phụ thuộc vào bộ đệm nội bộ của WriteApi. Hãy dùng durable outbox do ứng dụng sở hữu.

### 7.1. Mô hình outbox

Mỗi batch có thể lưu:
- batch_id.
- created_at.
- point_count.
- payload hoặc tham chiếu đến payload.
- status: PENDING, IN_FLIGHT, CONFIRMED, RETRY hoặc FAILED.
- attempt_count.
- last_error.
- next_attempt_at.

Pending count được tính từ trạng thái:

~~~sql
SELECT SUM(point_count)
FROM influx_write_outbox
WHERE status IN ('PENDING', 'IN_FLIGHT', 'RETRY');
~~~

Câu SQL trên là minh họa cho database quản lý outbox, không phải câu query chạy trên InfluxDB.

### 7.2. Worker ghi theo batch

Với outbox, worker có thể dùng WriteApiBlocking để biết request nào trả thành công trước khi cập nhật trạng thái:

~~~java
while (running) {
    OutboxBatch batch = outbox.claimNextBatch();

    if (batch == null) {
        continue;
    }

    try {
        blockingWriteApi.writeRecords(
            WritePrecision.NS,
            batch.getLineProtocolRecords()
        );

        outbox.markConfirmed(batch.getId());
    } catch (Exception ex) {
        outbox.scheduleRetry(
            batch.getId(),
            ex.getMessage()
        );
    }
}
~~~

Khi shutdown:
1. Dừng claim batch mới.
2. Chờ batch đang xử lý hoàn tất trong thời hạn cho phép.
3. Giữ các batch chưa xác nhận ở trạng thái PENDING/RETRY.
4. Đóng blocking client.
5. Khi ứng dụng khởi động lại, worker tiếp tục đọc outbox.

Synchronous write cho phép ứng dụng biết request trả thành công hay thất bại, nhưng network timeout vẫn có thể xảy ra sau khi server đã commit. Dùng timestamp và point identity ổn định để retry an toàn hơn; nếu nghiệp vụ cần exactly-once ở cấp ứng dụng, phải thiết kế deduplication và reconciliation riêng.

### 7.3. Outbox và WriteApi async có thể phối hợp

Một lựa chọn là giữ outbox làm nguồn sự thật, còn WriteApi là transport:
- Gán ID cho batch.
- Lưu payload bền vững trước khi enqueue.
- Chỉ đánh dấu CONFIRMED khi có thể đối chiếu success event với batch.
- Khi event không thể đối chiếu chắc chắn, giữ batch ở trạng thái cần reconciliation.
- Không xóa payload chỉ vì writeApi.writePoint() đã trả về.

WriteSuccessEvent chứa Line Protocol thành công nhưng không chứa batch ID do ứng dụng tự định nghĩa. Nếu cần đối chiếu chính xác, thiết kế payload/event identity hoặc dùng blocking API theo batch.

---

## 8. Buffer, retry và nguy cơ mất dữ liệu

### 8.1. Batch buffer và retry buffer

Không đồng nhất hai khái niệm:

- Batch buffer gom point trước lần gửi kế tiếp theo batchSize/flushInterval.
- Retry buffer giữ point/batch của các write thất bại để thử lại.

bufferLimit giới hạn số point trong retry buffer. Khi buffer đầy, point cũ nhất có thể bị loại bỏ. Backpressure strategy điều khiển cách xử lý khi downstream không theo kịp upstream.

### 8.2. DROP_OLDEST và DROP_LATEST

| Strategy | Hành vi | Phù hợp khi |
| --- | --- | --- |
| DROP_OLDEST | Loại point cũ để nhường chỗ cho point mới | Dữ liệu mới có giá trị vận hành cao hơn dữ liệu cũ |
| DROP_LATEST | Loại point mới đang được thêm vào | Muốn giữ backlog cũ để gửi trước |
| ERROR | Phát lỗi khi buffer overflow | Ứng dụng muốn xử lý overflow như lỗi rõ ràng |

Không chọn DROP_OLDEST chỉ vì nó là default. Với telemetry có yêu cầu lưu trữ đầy đủ, việc drop point phải tạo alert và có cơ chế replay từ nguồn bền vững.

### 8.3. Retry policy có giới hạn

Retry policy của client v2 có:
- retryInterval.
- maxRetries.
- maxRetryDelay.
- maxRetryTime.
- exponentialBase.
- Retry-After từ server.

Không tăng maxRetries vô hạn. Retry dài có thể làm backlog lớn, giữ bộ nhớ và khiến shutdown không kịp hoàn tất trong termination grace period.

### 8.4. Khi nào không nên retry

Không retry liên tục:
- Token sai hoặc thiếu quyền.
- Bucket/org không tồn tại.
- Line Protocol sai định dạng.
- Field type conflict.
- Request không hợp lệ.
- Certificate/TLS cấu hình sai.

Những lỗi này cần sửa cấu hình hoặc payload. Retry chỉ nên áp dụng cho lỗi tạm thời và phải có giới hạn.

---

## 9. Shutdown trong Spring Boot và container

### 9.1. SIGTERM và termination grace period

Trong môi trường container, nền tảng thường gửi SIGTERM trước khi buộc tiến trình kết thúc. Nếu shutdown mất quá thời hạn, tiến trình có thể nhận SIGKILL và không còn cơ hội flush.

Cần cấu hình termination grace period đủ dài cho:
- Ngừng producer.
- Flush batch.
- Hoàn thành các request đang in flight.
- Đóng WriteApi/client.

Không để flush chờ vô hạn. Nếu vượt thời hạn, ghi rõ số point chưa xác nhận và giữ lại trong durable outbox nếu có.

### 9.2. Spring graceful shutdown không thay thế WriteApi flush

Cấu hình server.shutdown=graceful giúp web server ngừng nhận request mới và hoàn tất request đang xử lý theo chính sách Spring Boot. Nó không tự động gọi WriteApi.flush() nếu ứng dụng không gắn lifecycle hook.

Vì vậy phải kiểm thử cả hai:
- Request HTTP đang tạo metrics khi shutdown.
- Background scheduler/message consumer đang gửi point.
- WriteApi đang có batch hoặc retry.
- InfluxDBClient được đóng sau WriteApi.

### 9.3. Tránh shutdown hook thủ công trùng lặp

Nếu Spring đã quản lý bean lifecycle, không đăng ký thêm Runtime.getRuntime().addShutdownHook() để đóng cùng WriteApi/client lần nữa. Đóng lặp có thể tạo lỗi khó dự đoán và che khuất thứ tự shutdown.

Ưu tiên:
- @Bean(destroyMethod = "close") cho tài nguyên AutoCloseable.
- @PreDestroy cho logic ngừng nhận dữ liệu và flush.
- SmartLifecycle khi cần điều khiển phase dừng của nhiều producer/consumer.
- Durable outbox khi cần phục hồi sau process termination.

---

## 10. Khác biệt giữa các thế hệ client

### 10.1. InfluxDB 2 Java client

Client v2 cung cấp:
- WriteApi bất đồng bộ.
- makeWriteApi() để tạo writer.
- flush() và close().
- WriteSuccessEvent, BackpressureEvent, WriteRetriableErrorEvent, WriteErrorEvent.
- WriteOptions để cấu hình batch/retry/backpressure.

Đây là API được dùng trong ví dụ Spring Boot của bài.

### 10.2. InfluxDB 1 Java client

Client v1 có batch API:

~~~java
influxDB.enableBatch(
    BatchOptions.DEFAULTS
        .actions(1000)
        .flushDuration(1000)
        .exceptionHandler((failedPoints, error) -> {
            log.error(
                "InfluxDB batch failed with {} points",
                StreamSupport.stream(failedPoints.spliterator(), false).count(),
                error
            );
        })
);

~~~

Khi dừng, gọi disableBatch() hoặc close() theo lifecycle đã chọn để dừng batch processing và đóng tài nguyên.

Tài liệu client v1 lưu ý BatchOptions.DEFAULTS tạo non-daemon thread pool; thread này có thể ngăn JVM bắt đầu shutdown và khiến shutdown hook không chạy. Hãy đọc hướng dẫn thread factory/daemon thread của đúng phiên bản client nếu dùng batch API v1. Không mặc định hành vi lifecycle của v1 giống WriteApi v2.

### 10.3. InfluxDB 3 Java client

Client v3 dùng package và API riêng, không có WriteApi event model của client v2. Client v3 hỗ trợ write trực tiếp và nên được đóng bằng try-with-resources hoặc Spring bean destroy method close.

Nếu ứng dụng v3 cần batch queue:
- Quản lý queue ở tầng ứng dụng.
- Theo dõi submitted/confirmed trong wrapper.
- Dùng outbox nếu cần pending count chính xác.
- Dừng producer, drain queue và đóng client theo lifecycle.

---

## 11. Kiểm thử flush và pending count

Một bài kiểm thử shutdown nên xác nhận kết quả trên server, không chỉ xác nhận method close đã chạy.

### 11.1. Kiểm thử batch chưa đủ batchSize

1. Cấu hình batchSize lớn hơn số point sẽ gửi.
2. Gửi một số point nhỏ.
3. Gọi flush.
4. Query InfluxDB để xác nhận point đã xuất hiện.
5. Đóng WriteApi và client.

Mục tiêu: chứng minh flush gửi batch đang chờ mà không phải đợi batchSize.

### 11.2. Kiểm thử shutdown khi producer đang chạy

1. Khởi động producer gửi point liên tục.
2. Gửi SIGTERM cho ứng dụng.
3. Xác nhận producer ngừng nhận việc mới.
4. Xác nhận flush được gọi trước close.
5. Query server để so sánh số point submitted và confirmed.
6. Kiểm tra log không còn request ghi chạy sau khi client đã đóng.

### 11.3. Kiểm thử retry và backpressure

Trong môi trường test:
- Tạm dừng server hoặc làm network không khả dụng.
- Gửi đủ point để tạo batch.
- Quan sát WriteRetriableErrorEvent.
- Khôi phục server và xác nhận WriteSuccessEvent.
- Tạo tải cao hơn khả năng xử lý để kiểm tra BackpressureEvent.
- Bật captureBackpressureData và xác nhận metric dropped tăng khi có point bị loại.
- Đặt bufferLimit thấp để kiểm tra hành vi retry buffer đầy.

Không tạo lỗi bằng cách tắt TLS validation hoặc dùng token thật trong môi trường thử nghiệm.

### 11.4. Kiểm thử process bị kill

Gửi SIGKILL hoặc kill -9 trong môi trường thử nghiệm để mô phỏng trường hợp không có shutdown hook. Kiểm tra:
- Point nào đã tới server.
- Point nào chỉ tồn tại trong RAM.
- Outbox còn batch chưa xác nhận hay không.
- Ứng dụng khởi động lại có replay được dữ liệu không.

Nếu không có durable queue, dữ liệu chỉ nằm trong RAM khi process bị kill có thể mất. Không thể dùng @PreDestroy để bảo đảm xử lý trong trường hợp SIGKILL, mất điện hoặc node crash.

---

## 12. Sự cố thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Mất một số point khi deploy | WriteApi chưa flush trước khi đóng | Ngừng producer, flush, rồi close |
| JVM không thoát | Thread pool của batch writer vẫn hoạt động | Đóng WriteApi/client; với client v1 kiểm tra non-daemon thread |
| Flush chạy nhưng pending estimate vẫn cao | Batch đang retry hoặc success event chưa tới | Kiểm tra retry/error events và thời gian chờ |
| Pending estimate tăng mãi | WriteError không có payload để đối chiếu; event success thiếu hoặc buffer bị drop | Reconcile với outbox và server |
| Backpressure xuất hiện | Producer nhanh hơn consumer hoặc server quá tải | Tăng capacity có kiểm soát, điều chỉnh batch, giảm ingest hoặc dùng durable queue |
| Dropped points tăng | Buffer overflow và drop strategy | Alert, kiểm tra bufferLimit và backpressureStrategy |
| Retry tăng liên tục | Server 429/5xx hoặc network không ổn định | Kiểm tra Retry-After, server load, network và retry budget |
| Duplicate point sau restart | Outbox replay sau khi server đã commit nhưng response bị mất | Dùng stable point identity và dedup/reconciliation |
| Client đã close nhưng producer vẫn gọi write | Producer không được dừng trước writer | Đóng admission gate và dừng executor trước flush |
| Spring Boot dừng mà không flush | Chỉ bật server.shutdown=graceful | Thêm @PreDestroy hoặc SmartLifecycle cho WriteApi |
| Hai lần close gây lỗi | Nhiều bean cùng sở hữu và đóng một client | Xác định một lifecycle owner và dùng dependency order |

---

## 13. Bài thực hành: Flush và theo dõi pending points

Giả sử ứng dụng Spring Boot 4 dùng InfluxDB 2 Java client 8.x:
- Client được Spring auto-configure.
- Dịch vụ gửi CPU metrics qua WriteApi.
- Batch size là 500 point.
- Flush interval là 1 giây.
- Retry tối đa 5 lần.
- Monitoring cần biết submitted, confirmed, retry và dropped.

### Bước 1 — Tạo singleton WriteApi

Khai báo WriteApi bean với destroyMethod close. Không tạo writer trong từng request.

### Bước 2 — Đăng ký event listeners

Theo dõi:
- WriteSuccessEvent để đếm point được server xác nhận.
- WriteRetriableErrorEvent để đếm retry.
- WriteErrorEvent để ghi nhận lỗi.
- BackpressureEvent để đếm point bị ảnh hưởng/loại bỏ.

Bật captureBackpressureData nếu cần đếm payload bị ảnh hưởng và chấp nhận chi phí bổ sung.

### Bước 3 — Tăng submitted counter

Khi producer enqueue một point thành công, tăng submitted counter. Nếu lời gọi enqueue ném exception đồng bộ, hoàn tác counter hoặc ghi rejected counter.

### Bước 4 — Tạo gauge pending estimate

Tính submitted - confirmed - dropped. Đặt tên là estimate vì SDK không cung cấp queue depth chính xác và các error events không mang số point.

### Bước 5 — Dừng producer

Khi Spring context đóng:
- Ngừng nhận request tạo point.
- Dừng scheduled producer.
- Chờ tác vụ đang chạy.
- Đóng admission gate.

### Bước 6 — Flush và close

@PreDestroy gọi flush. Sau đó Spring gọi destroyMethod close trên WriteApi; InfluxDBClient được đóng sau writer theo dependency order.

### Bước 7 — Xác minh

- So sánh submitted và confirmed.
- Kiểm tra dropped và write error.
- Query dữ liệu trong InfluxDB.
- Nếu cần pending count chính xác, chuyển sang outbox và đối chiếu batch status.

### Tiêu chí hoàn thành

- [ ] Biết WriteApi là asynchronous singleton.
- [ ] Phân biệt flush(), close() và InfluxDBClient.close().
- [ ] Khai báo WriteApi bằng Spring bean có destroy method.
- [ ] Dừng producer trước khi flush.
- [ ] Đăng ký đủ bốn write events.
- [ ] Đếm point từ Line Protocol trong WriteSuccessEvent.
- [ ] Bật captureBackpressureData khi cần biết point bị ảnh hưởng.
- [ ] Phân biệt retry buffer với batch buffer.
- [ ] Biết SDK không công bố queue depth chính xác.
- [ ] Dùng pending estimate với tên metric đúng.
- [ ] Dùng durable outbox nếu cần số chưa gửi chính xác và replay.
- [ ] Kiểm thử SIGTERM, flush và process kill.
- [ ] Đóng client đúng thứ tự.

---

## 14. Checklist production

### Spring lifecycle

- [ ] InfluxDBClient là bean dùng chung.
- [ ] WriteApi chỉ được tạo một lần.
- [ ] WriteApi có destroyMethod close.
- [ ] Producer dừng nhận việc mới trước khi flush.
- [ ] Không có component nào tiếp tục write sau khi shutdown gate đóng.
- [ ] WriteApi được đóng trước InfluxDBClient.
- [ ] Không có shutdown hook thủ công trùng lặp.
- [ ] Container termination grace period đủ dài.

### Monitoring

- [ ] Có submitted counter.
- [ ] Có confirmed counter từ WriteSuccessEvent.
- [ ] Có retry counter.
- [ ] Có write error counter.
- [ ] Có backpressure event và dropped point counter.
- [ ] Pending estimate được gắn nhãn rõ là ước lượng.
- [ ] Có alert khi backlog tăng hoặc confirmed rate thấp.
- [ ] Có log batch, bucket, error và thời điểm shutdown.

### Độ tin cậy dữ liệu

- [ ] batchSize và flushInterval phù hợp tốc độ ingest.
- [ ] Retry policy có maxRetries và maxRetryTime.
- [ ] bufferLimit được chọn theo RAM và mức backlog chấp nhận.
- [ ] Drop strategy được lựa chọn có chủ ý.
- [ ] Có durable outbox nếu dữ liệu không được phép mất.
- [ ] Có cơ chế replay và reconciliation sau restart.
- [ ] Point identity ổn định để giảm rủi ro duplicate khi retry.

**Ghi nhớ:** Spring Boot cần dừng producer, flush WriteApi, rồi đóng writer và client theo đúng thứ tự. WriteSuccessEvent xác nhận dữ liệu đã được server trả response thành công; BackpressureEvent giúp nhận diện point bị ảnh hưởng khi buffer quá tải. SDK không cung cấp số point đang nằm trong queue một cách chính xác, nên pending estimate chỉ phục vụ vận hành. Khi cần biết chính xác point nào chưa gửi và phải replay sau sự cố, hãy giữ trạng thái trong durable outbox của ứng dụng.

## Tài liệu tham khảo chính thức

1. [InfluxDB 2 Java Client — Spring integration README](https://github.com/influxdata/influxdb-client-java/blob/master/spring/README.md) — auto-configuration, InfluxDBClient bean, properties và Spring Boot compatibility.
2. [InfluxDB 2 Java Client — WriteApi API](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html) — singleton async writer, flush, close và event listeners.
3. [InfluxDB 2 Java Client — WriteOptions.Builder](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html) — batchSize, flushInterval, retry, bufferLimit và backpressure capture.
4. [InfluxDB 2 Java Client — WriteSuccessEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteSuccessEvent.html) — Line Protocol đã được server xác nhận.
5. [InfluxDB 2 Java Client — BackpressureEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/BackpressureEvent.html) — reason và danh sách Line Protocol bị ảnh hưởng.
6. [InfluxDB 2 Java Client — WriteRetriableErrorEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteRetriableErrorEvent.html) — exception và retry interval.
7. [InfluxDB 2 Java Client — WriteErrorEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteErrorEvent.html) — lỗi write và Throwable.
8. [InfluxDB 2 Java Client — InfluxDBClient interface](https://github.com/influxdata/influxdb-client-java/blob/master/client/src/main/java/com/influxdb/client/InfluxDBClient.java) — makeWriteApi(), WriteApiBlocking và close().
9. [InfluxDB 1 Java Client — Manual](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md) — batch buffer, retry, thread factory và đóng client khi JVM termination.
10. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/) — client v3 và cách write/close khác với WriteApi v2.
11. [Spring Framework — Customizing the Nature of a Bean](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html) — destroyMethod, @PreDestroy, SmartLifecycle và thứ tự hủy bean phụ thuộc.
