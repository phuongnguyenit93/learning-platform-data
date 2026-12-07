# Ghi theo lô, xử lý kết quả bất đồng bộ và lỗi khi flush

> **Chương: Java Client.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào batch writing, xử lý kết quả bất đồng bộ, retry, backpressure và lỗi xảy ra khi flush. Nội dung lấy Java client 2.x làm luồng chính, đồng thời đối chiếu API batch của 1.x và cách ghi danh sách của 3.x để tránh nhầm lẫn giữa các thế hệ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích lợi ích và trade-off của ghi theo lô.
2. Phân biệt WriteApi bất đồng bộ với WriteApiBlocking đồng bộ trong client 2.x.
3. Cấu hình batchSize, flushInterval, jitter, retry và bufferLimit.
4. Theo dõi WriteSuccessEvent, WriteRetriableErrorEvent, WriteErrorEvent và BackpressureEvent.
5. Hiểu khi nào point mới được enqueue, khi nào batch được gửi và khi nào server trả kết quả.
6. Phân loại lỗi có thể retry và lỗi cần sửa dữ liệu hoặc cấu hình.
7. Xử lý buffer overflow, point bị drop và JVM shutdown khi còn batch đang chờ.
8. Thiết kế retry an toàn và hạn chế ghi trùng.
9. Nhận biết BatchPoints/BatchOptions của client 1.x.
10. Phân biệt WriteApi 2.x với writePoints/writeRecords của Java client 3.x.

## 2. Chọn đúng Java client theo thế hệ InfluxDB

Các thư viện Java của InfluxData có package và mô hình ghi khác nhau.

| Máy chủ | Artifact | API ghi | Đặc điểm |
|---|---|---|---|
| InfluxDB 1.x | org.influxdb:influxdb-java | BatchPoints, BatchOptions, enableBatch() | Client đời đầu, hỗ trợ InfluxQL và API 1.x |
| InfluxDB 2.x | com.influxdb:influxdb-client-java | WriteApi, WriteApiBlocking, WriteOptions | Client cho bucket, organization, Flux và API v2 |
| InfluxDB 3.x | com.influxdb:influxdb3-java | writePoint(), writePoints(), writeRecord(), writeRecords() | Client v3 riêng, hỗ trợ SQL/InfluxQL và write endpoint tương thích |

Bài này dùng Java client chuẩn 2.x làm trọng tâm vì WriteApi có buffer nền, retry và event listeners.

### 2.1. Phiên bản và JDK

Ví dụ chính sử dụng Java client 2.x phiên bản 8.0.0:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
```

Dòng client 8.x yêu cầu Java 17 trở lên theo hướng dẫn build hiện hành. Dự án dùng JDK cũ cần kiểm tra version client tương thích; repository hướng dẫn dùng nhánh 6.x cho JDK cũ hơn.

Java client 3.x là artifact khác. Tài liệu hiện hành công bố influxdb3-java 1.11.0, yêu cầu Java 17 và tương thích đến Java 25. Không dùng API của client 2.x như thể đó là client 3.x.

## 3. Vì sao cần ghi theo lô?

Giả sử ứng dụng giám sát 500 máy chủ, mỗi máy gửi CPU, memory và disk mỗi 10 giây. Nếu mỗi point được gửi bằng một HTTP request riêng, ứng dụng tạo nhiều request nhỏ, tốn chi phí kết nối, header, xác thực, serialize và network round trip.

Batching gom nhiều point thành một payload Line Protocol rồi gửi trong một request. Cách này thường tăng throughput và giảm overhead, nhưng cần cân bằng:

- Batch lớn giảm số request nhưng tăng kích thước payload và lượng dữ liệu đang chờ.
- Flush interval ngắn làm dữ liệu xuất hiện sớm hơn nhưng có thể tạo nhiều batch nhỏ.
- Retry buffer lớn giúp chịu outage ngắn nhưng tăng RAM và thời gian dữ liệu chờ gửi lại.

### 3.1. Luồng xử lý của WriteApi 2.x

```mermaid
flowchart TD
    A["Ứng dụng gọi writePoint / writePoints"] --> B["WriteApi nhận point"]
    B --> C["Buffer phía client"]
    C --> D{"Đủ batchSize hoặc đến flushInterval?"}
    D -->|Chưa| C
    D -->|Rồi| E["Serialize thành Line Protocol"]
    E --> F["Gửi HTTP request"]
    F --> G{"Server response"}
    G -->|Thành công| H["WriteSuccessEvent"]
    G -->|Lỗi tạm thời| I["WriteRetriableErrorEvent"]
    I --> J["Retry theo Retry-After / backoff"]
    J --> F
    G -->|Lỗi không retry| K["WriteErrorEvent"]
    C --> L{"Buffer quá tải?"}
    L -->|Có| M["BackpressureEvent / overflow strategy"]
```

Điểm quan trọng: lời gọi writePoint() của WriteApi bất đồng bộ thường chỉ đưa point vào pipeline ghi. Hàm trả về không có nghĩa server đã nhận hoặc lưu dữ liệu thành công. Kết quả HTTP đến sau và được báo qua event listeners.

## 4. WriteApi và WriteApiBlocking trong client 2.x

Java client 2.x cung cấp hai API ghi có semantics khác nhau.

| API | Kiểu thực thi | Khi nào biết kết quả? | Phù hợp |
|---|---|---|---|
| WriteApi | Bất đồng bộ, background thread và batch buffer | Qua event khi batch được xử lý | Telemetry liên tục, throughput cao |
| WriteApiBlocking | Đồng bộ, chờ request ghi hoàn tất | Qua return hoặc exception trong lời gọi | Batch nhỏ, luồng nghiệp vụ cần xử lý lỗi tại chỗ |

### 4.1. WriteApi bất đồng bộ

Tạo WriteApi một lần cho vòng đời ứng dụng, sau đó tái sử dụng. Tài liệu API đánh dấu WriteApi là thread-safe và khuyến nghị chạy như singleton. Không tạo WriteApi mới cho mỗi point.

Ví dụ tạo client:

```java
String url = System.getenv("INFLUX_URL");
char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
String org = System.getenv("INFLUX_ORG");
String bucket = "telemetry";

InfluxDBClient client =
    InfluxDBClientFactory.create(url, token, org, bucket);

WriteApi writeApi = client.makeWriteApi();
```

Trong ứng dụng thực tế, đặt client và WriteApi trong component dùng chung, ví dụ Spring singleton bean hoặc service có lifecycle rõ ràng. Việc tạo client liên tục làm tăng connection pool, thread và overhead.

### 4.2. WriteApiBlocking

Nếu cần bắt lỗi ngay trong luồng hiện tại:

```java
WriteApiBlocking writeApi = client.getWriteApiBlocking();

try {
    writeApi.writePoint(point);
    writeApi.writePoints(points);
} catch (Exception e) {
    // Ghi log, đưa batch vào hàng đợi xử lý lỗi hoặc trả lỗi cho caller.
    throw e;
}
```

API blocking không dùng cơ chế batch background giống WriteApi. Một lệnh writePoints(List<Point>) vẫn có thể gửi nhiều point trong một request, nhưng caller chờ kết quả request và nhận exception tại chỗ.

Không chuyển toàn bộ telemetry throughput cao sang blocking API chỉ để dễ bắt lỗi; điều đó có thể làm chậm luồng thu thập. Có thể dùng WriteApi cho luồng ingest chính và WriteApiBlocking cho thao tác nhỏ cần phản hồi đồng bộ.

## 5. Cấu hình WriteOptions

WriteOptions điều khiển kích thước batch, lịch flush, retry, buffer và backpressure.

### 5.1. Giá trị mặc định của client 2.x

Theo API reference hiện hành của Java client 2.x, cấu hình mặc định gồm:

| Tùy chọn | Mặc định | Ý nghĩa |
|---|---:|---|
| batchSize | 1.000 point | Số point tối đa gom trong một batch |
| flushInterval | 1.000 ms | Thời gian chờ tối đa trước khi flush batch |
| retryInterval | 5.000 ms | Khoảng chờ retry nếu server không gửi Retry-After |
| jitterInterval | 0 ms | Độ lệch ngẫu nhiên thêm vào flush interval |
| bufferLimit | 10.000 point | Giới hạn point trong retry buffer |
| concatMapPrefetch | 2 | Số item upstream được prefetch |
| captureBackpressureData | false | Có lưu danh sách Line Protocol bị ảnh hưởng trong backpressure event hay không |
| backpressure strategy | DROP_OLDEST | Khi overflow, loại item cũ nhất theo chiến lược mặc định |

Đây là mặc định của client, không phải cấu hình tối ưu cho mọi tải ghi. Cần đo throughput, kích thước payload, độ trễ và tỷ lệ lỗi trước khi điều chỉnh.

### 5.2. Cấu hình ví dụ

```java
WriteOptions options = WriteOptions.builder()
    .batchSize(1000)
    .flushInterval(1000)
    .jitterInterval(250)
    .bufferLimit(20000)
    .retryInterval(5000)
    .maxRetries(5)
    .maxRetryDelay(60000)
    .maxRetryTime(180000)
    .captureBackpressureData(true)
    .build();

WriteApi writeApi = client.makeWriteApi(options);
```

Giải thích:

- batchSize(1000): flush khi batch đủ 1.000 point.
- flushInterval(1000): nếu chưa đủ batch, flush khi đã chờ tối đa khoảng 1 giây.
- jitterInterval(250): thêm độ lệch ngẫu nhiên để nhiều client không flush đồng thời.
- bufferLimit(20000): cho phép retry buffer chứa tối đa 20.000 point.
- retryInterval(5000): dùng làm khoảng chờ cơ sở khi response không có Retry-After.
- maxRetries(5): giới hạn số lần retry.
- maxRetryDelay(60000): giới hạn thời gian chờ giữa các lần retry.
- maxRetryTime(180000): giới hạn tổng thời gian dành cho retry.
- captureBackpressureData(true): cho phép event cung cấp thêm Line Protocol liên quan đến overflow.

Các tham số thời gian của WriteOptions dùng milliseconds. Không truyền 5 với ý định 5 giây; giá trị đó chỉ là 5 milliseconds.

### 5.3. Batch size và flush interval phối hợp

Batch có thể được gửi khi đạt một trong hai điều kiện:

- Số point đạt batchSize.
- Thời gian chờ đạt flushInterval.

Ví dụ batchSize là 1.000 và flushInterval là 1.000 ms:

| Tình huống | Kết quả |
|---|---|
| 1.000 point đến trong 200 ms | Batch được gửi khi đủ 1.000 point |
| 100 point đến trong 1 giây | Batch nhỏ được flush do hết thời gian |
| Không có point mới | Không tạo batch mới |
| 1.000 point đến liên tục | Nhiều batch có thể được gửi nối tiếp |

Nếu giảm flushInterval xuống 100 ms, độ trễ ingest giảm nhưng số request có thể tăng. Nếu tăng batchSize lên 10.000, throughput có thể tốt hơn với tải lớn nhưng payload lớn hơn và thời gian chờ point đầu tiên lâu hơn.

### 5.4. Jitter tránh flush đồng thời

Giả sử 1.000 service instance cùng khởi động lúc 08:00 và đều flush sau mỗi giây. Các request có thể dồn thành từng đợt, tạo spike trên server.

Jitter thêm một khoảng ngẫu nhiên vào flush interval. Ví dụ flushInterval 1.000 ms và jitterInterval 250 ms khiến các client không nhất thiết flush cùng một thời điểm.

Jitter không thay thế retry backoff. Jitter của flush giúp phân tán batch bình thường; retry backoff giúp phân tán các lần gửi lại sau lỗi.

## 6. Ví dụ ghi batch hoàn chỉnh với WriteApi

Ví dụ dưới đây tạo nhiều point CPU và đưa chúng vào WriteApi. WriteApi tự gom point theo batch size và flush interval.

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.WriteApi;
import com.influxdb.client.WriteOptions;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public class CpuBatchWriter {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String org = System.getenv("INFLUX_ORG");
        String bucket = "telemetry";

        WriteOptions options = WriteOptions.builder()
            .batchSize(500)
            .flushInterval(1000)
            .jitterInterval(200)
            .bufferLimit(10000)
            .retryInterval(5000)
            .maxRetries(5)
            .maxRetryDelay(60000)
            .maxRetryTime(180000)
            .build();

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket);
             WriteApi writeApi = client.makeWriteApi(options)) {

            List<Point> points = new ArrayList<>();

            for (int i = 0; i < 1200; i++) {
                Point point = Point.measurement("cpu")
                    .addTag("host", "edge-01")
                    .addTag("region", "south")
                    .addField("usage_user", 12.5 + (i % 10))
                    .addField("usage_system", 4.2)
                    .time(Instant.now().toEpochMilli(), WritePrecision.MS);

                points.add(point);
            }

            writeApi.writePoints(points);

            // Yêu cầu gửi ngay các point còn đang chờ trong buffer.
            writeApi.flush();
        }
    }
}
```

Trong ví dụ, 1.200 point được đưa vào WriteApi. Với batchSize 500, client có thể chia thành hai batch đầy và một batch còn lại gồm 200 point; flush() yêu cầu gửi phần đang chờ ngay.

Lưu ý:

- writePoints() của WriteApi vẫn là thao tác đưa dữ liệu vào pipeline bất đồng bộ.
- Không kết luận batch đã được server xác nhận chỉ vì writePoints() đã trả về.
- Theo dõi WriteSuccessEvent và các error events để biết kết quả.
- try-with-resources đảm bảo WriteApi và client được đóng khi khối lệnh kết thúc.
- Trong service chạy lâu dài, chỉ đóng client khi ứng dụng shutdown, không đóng sau mỗi batch.

Ví dụ dùng Instant.now() tạo timestamp khác nhau. Với dữ liệu retry cần tránh tạo bản ghi trùng, nên xác định timestamp từ sự kiện nguồn hoặc khóa nghiệp vụ ổn định.

## 7. Xử lý kết quả bất đồng bộ bằng event listeners

WriteApi phát event khi batch được gửi, retry hoặc gặp backpressure. Đây là cơ chế chính để ứng dụng quan sát kết quả của thao tác write nền.

| Event | Khi nào phát sinh | Ứng dụng nên làm gì |
|---|---|---|
| WriteSuccessEvent | Server trả response thành công | Tăng số batch thành công, cập nhật metric |
| WriteRetriableErrorEvent | Gặp lỗi được xem là có thể retry | Ghi nhận nguyên nhân và thời gian retry |
| WriteErrorEvent | Có write exception | Ghi log, phân loại lỗi và xử lý batch thất bại |
| BackpressureEvent | Pipeline áp dụng backpressure | Cảnh báo producer nhanh hơn consumer hoặc buffer đang đầy |

### 7.1. Đăng ký event listeners

```java
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;

import java.util.concurrent.atomic.AtomicLong;

AtomicLong successfulBatches = new AtomicLong();

writeApi.listenEvents(
    WriteSuccessEvent.class,
    event -> {
        successfulBatches.incrementAndGet();
        System.out.println("InfluxDB accepted a write batch");
    }
);

writeApi.listenEvents(
    WriteRetriableErrorEvent.class,
    event -> {
        System.err.println(
            "Temporary write error; retry in "
            + event.getRetryInterval()
            + " ms: "
            + event.getThrowable().getMessage()
        );
    }
);

writeApi.listenEvents(
    WriteErrorEvent.class,
    event -> {
        System.err.println(
            "Write failed: "
            + event.getThrowable().getMessage()
        );
    }
);

writeApi.listenEvents(
    BackpressureEvent.class,
    event -> {
        System.err.println(
            "Backpressure reason: " + event.getReason()
        );

        System.err.println(
            "Affected lines: " + event.getDroppedLineProtocol().size()
        );
    }
);
```

Để BackpressureEvent có dữ liệu Line Protocol phục vụ kiểm tra, bật captureBackpressureData(true) trong WriteOptions. Nếu không bật, không nên giả định danh sách dòng bị ảnh hưởng sẽ có đủ nội dung.

### 7.2. Không nhầm event retry với lỗi cuối cùng

WriteRetriableErrorEvent cho biết client gặp lỗi tạm thời và sẽ thử lại theo retry policy. Đây không nhất thiết là lỗi cuối cùng của batch.

WriteErrorEvent phản ánh một write exception. Ứng dụng cần xem Throwable và ngữ cảnh để xác định có cần sửa dữ liệu, quyền hoặc cấu hình hay không.

WriteSuccessEvent cho biết server trả response thành công. Với InfluxDB OSS 2.x, response thành công cho biết dữ liệu được ingest/queryable theo semantics đồng bộ của OSS. Với InfluxDB Cloud (TSM), response thành công có thể chỉ xác nhận dữ liệu đã được queue; dữ liệu có thể chưa queryable ngay vì Cloud xử lý bất đồng bộ.

### 7.3. Giữ callback ngắn và không chặn luồng event

Listener nên làm những việc nhẹ:

- Tăng counter.
- Ghi log có cấu trúc.
- Đẩy metadata lỗi vào một queue giám sát riêng.
- Phát cảnh báo theo ngưỡng.

Không chạy truy vấn nặng, gọi API ngoài có timeout dài hoặc xử lý hàng nghìn dòng ngay trong callback. Nếu callback bị block, khả năng quan sát và xử lý event có thể chậm theo.

Tránh ghi toàn bộ Line Protocol vào log nếu field chứa thông tin nhạy cảm. Chỉ lưu request ID, measurement, bucket, số dòng, exception type và thông điệp đã làm sạch.

## 8. Flush và close đúng vòng đời

Hai method cần phân biệt:

| Method | Vai trò |
|---|---|
| flush() | Buộc client gửi các write còn đang chờ trong buffer qua HTTP |
| close() | Đóng các thread phục vụ asynchronous batch writing |

### 8.1. Flush khi cần gửi dữ liệu ngay

Thông thường, WriteApi tự flush khi batch đạt batchSize hoặc flushInterval. Khi ứng dụng cần gửi phần dữ liệu đang chờ trước một mốc quan trọng, gọi:

```java
writeApi.flush();
```

Ví dụ: trước khi service chuyển trạng thái bảo trì, ứng dụng có thể gọi flush để yêu cầu gửi batch đang chờ.

Tuy nhiên, flush() không phải là một giao thức xác nhận nghiệp vụ riêng cho từng event. Nếu cần biết server đã chấp nhận batch nào, hãy theo dõi event thành công/lỗi và đồng bộ shutdown theo chính sách ứng dụng.

### 8.2. Close khi ứng dụng shutdown

Không để WriteApi tồn tại sau khi InfluxDBClient đã bị đóng. Thứ tự tài nguyên trong try-with-resources nên đảm bảo WriteApi đóng trước client:

```java
try (InfluxDBClient client =
         InfluxDBClientFactory.create(url, token, org, bucket);
     WriteApi writeApi = client.makeWriteApi(options)) {

    writeApi.writePoints(points);
    writeApi.flush();

} // WriteApi đóng trước, sau đó InfluxDBClient đóng.
```

Trong Spring Boot hoặc framework khác, dùng lifecycle hook phù hợp để flush và close khi application context shutdown. Kiểm tra framework có tự đóng bean hay chưa để tránh đóng hai lần hoặc đóng client trước WriteApi.

Nếu tự quản lý tài nguyên thủ công, thứ tự tối thiểu là:

```java
writeApi.flush();
writeApi.close();
client.close();
```

Trong ứng dụng production, nên đặt các lệnh này trong finally hoặc lifecycle callback để chúng vẫn được gọi khi phần xử lý chính phát sinh exception. Không gọi close client trước khi WriteApi kết thúc.

### 8.3. Shutdown hook cho ứng dụng JVM

Nếu ứng dụng Java thuần không dùng framework quản lý lifecycle, có thể đăng ký shutdown hook để đóng client. Tuy nhiên, không nên dựa vào shutdown hook để bảo đảm dữ liệu khi JVM bị kill -9, mất điện hoặc container bị dừng cưỡng bức.

Một quy trình shutdown có kiểm soát:

1. Ngừng nhận dữ liệu mới từ producer.
2. Đợi các producer hoàn tất việc enqueue batch cuối.
3. Gọi flush().
4. Theo dõi kết quả gửi theo event hoặc cơ chế xác nhận riêng.
5. Đóng WriteApi.
6. Đóng InfluxDBClient.
7. Thoát JVM.

Nếu ứng dụng cần bảo đảm không mất dữ liệu khi process crash, phải có hàng đợi bền vững bên ngoài hoặc ghi dữ liệu nguồn vào durable log trước khi enqueue vào WriteApi.

## 9. Retry và backoff

Mạng có thể chập chờn, server có thể quá tải hoặc tạm thời không nhận request. Retry giúp client thử lại các batch gặp lỗi có thể phục hồi.

### 9.1. Thứ tự ưu tiên thời gian retry

Java client 2.x hỗ trợ Retry-After từ response server. Nếu server không gửi Retry-After, client sử dụng retryInterval. Khoảng chờ có thể tăng theo exponential backoff và được giới hạn bởi maxRetryDelay/maxRetryTime.

Công thức khái niệm theo API reference:

\[
delay = retryInterval \times exponentialBase^{attempts-1} + jitter
\]

Trong đó:

- retryInterval là khoảng chờ cơ sở.
- exponentialBase là hệ số tăng theo số lần thử.
- jitter là phần ngẫu nhiên.
- maxRetryDelay giới hạn một lần chờ.
- maxRetryTime giới hạn tổng thời gian retry.

Không đặt retryInterval quá thấp trong khi server đang quá tải. Retry dồn dập có thể làm tình trạng quá tải nặng hơn.

### 9.2. Lỗi tạm thời và lỗi cần sửa dữ liệu

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Mạng tạm thời | Connection reset, timeout, DNS/network interruption | Retry có backoff; kiểm tra network |
| Server tạm thời không sẵn sàng | HTTP 503 | Tôn trọng Retry-After; retry có giới hạn |
| Server quá tải | Phản hồi throttling hoặc service unavailable | Giảm tốc độ gửi, giảm concurrency, retry |
| Cú pháp sai | Line Protocol malformed | Sửa dữ liệu; không retry nguyên batch vô hạn |
| Kiểu field xung đột | Field từng là integer nhưng gửi string | Chuẩn hóa schema và dữ liệu |
| Xác thực | HTTP 401/403 | Sửa token và quyền |
| Bucket/resource không tồn tại | HTTP 404 | Kiểm tra org và bucket |
| Payload quá lớn | HTTP 413 | Chia nhỏ batch và kiểm tra giới hạn server |

Retry không sửa được một dòng Line Protocol sai hoặc field type conflict. Các lỗi không thể tự phục hồi phải được đưa vào luồng xử lý lỗi/dead-letter hoặc báo cho hệ thống nguồn.

### 9.3. Ví dụ theo dõi lỗi retry

```java
writeApi.listenEvents(
    WriteRetriableErrorEvent.class,
    event -> {
        Throwable cause = event.getThrowable();

        System.err.printf(
            "Retryable write error; retry interval=%dms; type=%s; message=%s%n",
            event.getRetryInterval(),
            cause.getClass().getSimpleName(),
            cause.getMessage()
        );
    }
);

writeApi.listenEvents(
    WriteErrorEvent.class,
    event -> {
        Throwable cause = event.getThrowable();

        System.err.printf(
            "Write error; type=%s; message=%s%n",
            cause.getClass().getSimpleName(),
            cause.getMessage()
        );
    }
);
```

Đây là ví dụ logging cơ bản. Production nên bổ sung batch correlation ID, bucket, số point và thời gian xảy ra. Không đưa token hoặc toàn bộ payload nhạy cảm vào log.

## 10. Backpressure và retry buffer

Backpressure xuất hiện khi producer gửi point nhanh hơn tốc độ client có thể chuyển batch tới server. Một nguyên nhân phổ biến là server chậm, network gián đoạn hoặc retry đang giữ các batch cũ.

Trong client 2.x, bufferLimit giới hạn số point lưu trong retry buffer. Khi vượt giới hạn, backpressure strategy được áp dụng. Mặc định hiện hành là DROP_OLDEST.

### 10.1. Vì sao DROP_OLDEST có thể gây mất dữ liệu?

Giả sử retry buffer chứa 10.000 point. Server mất kết nối và client tiếp tục nhận thêm point. Khi buffer không còn chỗ, chiến lược DROP_OLDEST có thể loại dữ liệu cũ nhất để nhận dữ liệu mới.

Hậu quả:

- Dữ liệu cũ có thể bị mất trước khi được server chấp nhận.
- Dashboard có thể có khoảng trống lịch sử.
- Ứng dụng có thể chỉ thấy BackpressureEvent mà không nhận exception trực tiếp từ lời gọi writePoint().
- Nếu không giám sát event, hệ thống có thể tưởng dữ liệu đã được gửi đầy đủ.

### 10.2. Cách giảm backpressure

- Tăng batchSize nếu server xử lý tốt batch lớn.
- Điều chỉnh flushInterval để giảm request quá nhỏ.
- Giảm tốc độ producer hoặc giới hạn concurrency.
- Kiểm tra retry buffer và tốc độ phục hồi sau outage.
- Bật captureBackpressureData nếu cần điều tra các dòng bị ảnh hưởng.
- Chọn backpressure strategy phù hợp với yêu cầu chấp nhận mất dữ liệu.
- Dùng durable queue/disk spool nếu dữ liệu không được phép mất.

Không tăng bufferLimit vô hạn. Buffer lớn hơn chỉ trì hoãn thời điểm overflow và tiêu thụ thêm RAM; nó không sửa được việc producer liên tục nhanh hơn server.

### 10.3. Đo tốc độ producer và consumer

Theo dõi các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| points_enqueued_total | Tổng point đã đưa vào WriteApi |
| write_success_batches_total | Số batch nhận response thành công |
| write_error_batches_total | Số batch gặp lỗi |
| write_retry_events_total | Số lần phát sinh retry event |
| write_backpressure_events_total | Số lần pipeline áp dụng backpressure |
| write_flush_duration | Thời gian từ lúc batch được gửi tới khi có kết quả |
| retry_buffer_usage | Mức sử dụng retry buffer |
| producer_queue_depth | Số point còn đợi ở phía ứng dụng |

Tên metric là quy ước của ứng dụng, không phải tên metric built-in bắt buộc của InfluxDB client. Hãy gắn thêm bucket, environment và service để xác định nơi phát sinh áp lực.

## 11. Bảo đảm dữ liệu khi ứng dụng gặp sự cố

WriteApi buffer và retry buffer nằm trong tiến trình client. Không coi chúng là durable queue.

Nếu JVM bị kill đột ngột, container bị xóa hoặc host mất điện, point chưa gửi hoặc chưa được server xác nhận có thể mất. flush() và close() giúp shutdown có kiểm soát, nhưng không bảo vệ được mọi dạng crash.

### 11.1. Khi nào cần durable spool?

Nếu telemetry có thể thu thập lại, retry buffer trong RAM có thể đủ cho một outage ngắn. Nếu dữ liệu là sự kiện kiểm toán, giao dịch, billing hoặc dữ liệu cảm biến không thể tái tạo, cần một nguồn bền vững:

- Kafka hoặc message broker có retention.
- Disk-backed queue.
- Transactional outbox trong database nghiệp vụ.
- File spool có checkpoint và cơ chế replay.
- Hệ thống ingest upstream có thể phát lại theo offset.

Luồng có durable spool:

```mermaid
flowchart LR
    A["Producer"] --> B["Durable queue / outbox"]
    B --> C["Java batch worker"]
    C --> D["WriteApi"]
    D --> E["InfluxDB"]
    E --> F["Write success event"]
    F --> G["Commit source offset"]
    D --> H["Retry / error"]
    H --> B
```

Chỉ commit hoặc xóa bản ghi trong durable queue sau khi có xác nhận theo semantics mà ứng dụng yêu cầu. Nếu xóa trước khi server xác nhận, một lỗi mạng có thể làm mất dữ liệu.

### 11.2. At-least-once và ghi trùng

Retry có thể khiến cùng một batch được gửi lại nếu client không biết request trước đã được server xử lý hay chưa, ví dụ kết nối bị ngắt sau khi server nhận request nhưng trước khi client nhận response.

Để giảm tác động ghi trùng:

- Dùng timestamp của sự kiện nguồn thay vì timestamp tạo mới khi retry.
- Giữ measurement và tag set ổn định.
- Dùng cùng field keys và giá trị khi gửi lại cùng point.
- Không sinh event ID mới cho cùng một sự kiện chỉ vì retry.
- Nếu cần dedup nghiệp vụ, lưu event ID ở nguồn hoặc pipeline trước InfluxDB.

Trong InfluxDB, point được xác định bởi measurement, tag set và timestamp; các lần ghi cùng identity có thể hợp nhất field set hoặc ghi đè giá trị field trùng tên. Đây là đặc tính hữu ích cho retry có identity ổn định, nhưng không thay thế cơ chế exactly-once ở tầng ứng dụng.

## 12. Flush và lỗi khi server nhận batch

Khi flush, client serialize các point thành Line Protocol và gửi tới write endpoint. Server kiểm tra cú pháp, quyền, bucket/database, timestamp precision và schema.

### 12.1. Một số response thường gặp

Với InfluxDB OSS 2.x, các mã HTTP phổ biến gồm:

| HTTP status | Ý nghĩa thường gặp | Hành động |
|---|---|---|
| 204 | Request được ghi thành công | Ghi nhận batch thành công |
| 400 | Line Protocol hoặc request không hợp lệ | Kiểm tra response body, sửa dữ liệu |
| 401 | Token thiếu hoặc không hợp lệ | Kiểm tra token |
| 404 | Organization/bucket không tồn tại | Kiểm tra resource và cấu hình |
| 413 | Payload quá lớn | Chia nhỏ batch |
| 422 | Lỗi ngữ nghĩa/schema; có thể có point bị từ chối | Đọc body để xác định dòng lỗi |
| 500 | Lỗi server | Kiểm tra server log và retry có giới hạn |
| 503 | Server tạm thời không nhận write | Tôn trọng Retry-After và retry |

Mã và nội dung response có thể khác theo server version, InfluxDB OSS, Cloud hoặc API compatibility endpoint. Luôn đọc exception/response body thay vì chỉ dựa vào mã lỗi.

### 12.2. Partial write

Một batch có thể chứa nhiều dòng hợp lệ và một số dòng lỗi. Với một số endpoint/version, server có thể nhận phần hợp lệ và từ chối phần lỗi. Vì vậy, một response lỗi không luôn đồng nghĩa toàn bộ batch không được ghi.

Khi nhận partial-write error:

1. Đọc chi tiết line number và thông điệp lỗi.
2. Xác định point bị từ chối.
3. Xác định phần dữ liệu nào đã được ingest.
4. Chỉ sửa và gửi lại phần bị từ chối.
5. Tránh retry toàn bộ batch mù quáng nếu có thể tạo duplicate hoặc ghi đè dữ liệu.

Trong InfluxDB OSS 2.x, HTTP 422 thường dùng cho point bị từ chối do lỗi ngữ nghĩa. InfluxDB Cloud (TSM) có semantics write bất đồng bộ và eventual consistency khác với OSS; một response thành công có thể chỉ xác nhận dữ liệu đã được queue.

## 13. Tối ưu batch cho workload thực tế

Không có một batchSize tối ưu cho mọi ứng dụng. Hãy thử nghiệm theo workload, kích thước point và khả năng của server.

### 13.1. Quy trình tuning

1. Bắt đầu từ batchSize 1.000 và flushInterval 1 giây.
2. Ghi nhận throughput, request rate và p95 write latency.
3. Tăng batchSize theo từng bước khi server còn khả năng xử lý.
4. Theo dõi payload size, HTTP errors và server memory.
5. Điều chỉnh flushInterval theo độ trễ chấp nhận được.
6. Bật jitter nếu có nhiều client instance cùng flush.
7. Kiểm tra bufferLimit và backpressure trong một đợt outage mô phỏng.
8. Chọn cấu hình sau khi đo cả trạng thái bình thường lẫn trạng thái lỗi.

### 13.2. Tình huống và lựa chọn

| Workload | Hướng cấu hình để thử | Lý do |
|---|---|---|
| Sensor gửi ít point, yêu cầu dashboard gần realtime | Batch nhỏ hơn, flush interval ngắn | Giảm độ trễ dữ liệu |
| Hàng nghìn host gửi liên tục | Batch 1.000 hoặc lớn hơn, jitter | Giảm request overhead và flush spike |
| Backfill lịch sử | Batch lớn hơn, kiểm soát concurrency | Tăng throughput nhưng cần giới hạn tải server |
| Dữ liệu quan trọng, không được mất | Durable spool, retry có giới hạn, giám sát drop | RAM buffer không phải kho bền vững |
| Server thường xuyên trả 503 | Giảm tốc producer, retry backoff | Tránh tạo thêm áp lực khi server chưa phục hồi |

### 13.3. Không dùng quá nhiều WriteApi

Mỗi WriteApi có background resources và buffer riêng. Tạo một WriteApi cho từng request hoặc từng point sẽ làm tăng thread, memory và connection overhead.

Thiết kế thường dùng:

- Một InfluxDBClient được tái sử dụng.
- Một WriteApi cho mỗi cấu hình ghi/bucket hoặc lifecycle phù hợp.
- Một hàng đợi ứng dụng có giới hạn nếu producer cần tách khỏi tốc độ network.
- Một nhóm event listeners để quan sát toàn bộ pipeline.
- Đóng tài nguyên khi application shutdown.

Nếu cần nhiều bucket, có thể dùng WriteParameters hoặc nhiều WriteApi được quản lý rõ ràng. Tránh tạo client mới liên tục chỉ để thay đổi destination.

## 14. Java client 1.x: BatchPoints và BatchOptions

Thư viện org.influxdb:influxdb-java là client đời đầu cho InfluxDB 1.x. Nó hỗ trợ ghi theo lô bằng BatchPoints và enableBatch().

Ví dụ:

```java
InfluxDB influxDB = InfluxDBFactory.connect(
    "http://localhost:8086",
    "username",
    "password"
);

BatchOptions options = BatchOptions.DEFAULTS
    .actions(1000)
    .flushDuration(1000)
    .jitterDuration(250)
    .bufferLimit(10000)
    .exceptionHandler((failedPoints, throwable) -> {
        System.err.println("Batch flush failed: " + throwable.getMessage());
    });

influxDB.enableBatch(options);

// Các lần gọi write() được gom vào batch.
influxDB.write(point1);
influxDB.write(point2);

// Đóng client khi ứng dụng kết thúc.
influxDB.close();
```

Tên method và cấu hình trong ví dụ thuộc API của influxdb-java; không thay bằng WriteOptions của client 2.x.

### 14.1. Hành vi queue khi đầy

BatchOptions của thư viện 1.x có các cấu hình như actions, flushDuration, jitterDuration, bufferLimit và dropActionsOnQueueExhaustion.

- Mặc định, khi action queue hết chỗ, lời gọi write có thể bị block cho tới khi có chỗ.
- Nếu bật dropActionsOnQueueExhaustion(true), write mới có thể bị drop và droppedActionHandler được gọi.
- Retry-on-error mặc định có thể giữ batch lỗi để thử lại nếu bufferLimit lớn hơn batch actions.
- Khi retry buffer đạt giới hạn, các point cũ nhất trong retry queue có thể bị loại.

### 14.2. Bắt lỗi khi flush

Lỗi xảy ra trong background batch flush không nhất thiết được ném về caller của write(). Dùng exceptionHandler để nhận failedPoints và Throwable.

Không chỉ kiểm tra exception từ lời gọi write() vì lời gọi đó có thể chỉ enqueue point. Hãy giám sát exception handler và log flush.

### 14.3. Đóng client

Thư viện 1.x yêu cầu gọi influxDB.close() để flush dữ liệu đang chờ và giải phóng tài nguyên. Có thể đăng ký shutdown hook, nhưng vẫn cần xử lý các tình huống process bị dừng cưỡng bức.

Thư viện influxdb-java phù hợp cho InfluxDB 1.x và một số API tương thích của 2.x. Nếu cần đầy đủ tính năng bucket, organization và API v2, dùng influxdb-client-java.

## 15. Java client 3.x: ghi danh sách và partial write

InfluxDB 3 có client riêng: com.influxdb:influxdb3-java. API này không dùng WriteApi background batching giống client 2.x.

Ví dụ dependency phiên bản 1.11.0:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
```

Client 3.x yêu cầu Java 17 trở lên. Ví dụ ghi một danh sách Line Protocol:

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import com.influxdb.v3.client.write.WriteOptions;

import java.util.List;

try (InfluxDBClient client =
         InfluxDBClient.getInstance(host, token, database)) {

    List<String> records = List.of(
        "temperature,site=hcm,device=s01 value=28.5",
        "temperature,site=hcm,device=s02 value=29.1"
    );

    WriteOptions options = new WriteOptions.Builder()
        .useV2Api(false)
        .acceptPartial(true)
        .build();

    try {
        client.writeRecords(records, options);
    } catch (InfluxDBPartialWriteException e) {
        e.lineErrors().forEach(line ->
            System.err.printf(
                "line=%s message=%s record=%s%n",
                line.lineNumber(),
                line.errorMessage(),
                line.originalLine()
            )
        );
    }
}
```

Giải thích:

- writeRecords(List<String>) gửi danh sách Line Protocol trong một thao tác ghi.
- useV2Api(false) chọn V3 write endpoint.
- acceptPartial(true) cho phép server nhận các dòng hợp lệ và báo các dòng lỗi theo cấu trúc partial-write.
- InfluxDBPartialWriteException cung cấp lineErrors() để xác định dòng bị từ chối.

Từ influxdb3-java 1.10.0, client mặc định route write qua V2 API endpoint để tương thích với InfluxDB Clustered và Cloud Dedicated/Serverless. acceptPartial chỉ áp dụng cho V3 API endpoint và bị bỏ qua khi dùng V2 API endpoint.

### 15.1. noSync không phải WriteApi bất đồng bộ

Client v3 có write option noSync. Khi noSync=true trên V3 endpoint của InfluxDB 3 Core/Enterprise, server có thể trả response trước khi WAL persistence hoàn tất. Điều này làm response nhanh hơn nhưng giảm bảo đảm durability tại thời điểm xác nhận.

Cần phân biệt:

| Cơ chế | Ý nghĩa |
|---|---|
| WriteApi 2.x | Client gom batch trong background thread và gửi bất đồng bộ |
| writeRecords(List) của client 3.x | Gửi danh sách qua một write call và xử lý kết quả theo API call |
| noSync=true của client 3.x | Server xác nhận trước WAL persistence; thay đổi durability semantics |

noSync không tự tạo background queue hay event listener như WriteApi 2.x. Với InfluxDB 3 Core/Enterprise, noSync yêu cầu V3 endpoint; không dùng noSync khi client route qua V2 API endpoint.

## 16. Chẩn đoán lỗi theo từng lớp

Khi dữ liệu không xuất hiện trong bucket, kiểm tra theo thứ tự:

1. Producer có thực sự gọi writePoint/writePoints không?
2. WriteApi có nhận point và buffer có đang tăng không?
3. Batch có được flush theo batchSize hoặc flushInterval không?
4. Có WriteRetriableErrorEvent, WriteErrorEvent hoặc BackpressureEvent không?
5. Token có quyền ghi vào bucket/database không?
6. Bucket, organization hoặc database có đúng không?
7. Line Protocol có hợp lệ và field type có nhất quán không?
8. Timestamp precision có khớp với giá trị timestamp không?
9. Server trả 204, 400, 422, 503 hay response nào khác?
10. Nếu dùng Cloud, dữ liệu đã được xử lý xong và queryable chưa?
11. Nếu ứng dụng restart, còn batch nào chỉ nằm trong RAM không?
12. Có durable spool hoặc source replay để khôi phục dữ liệu chưa gửi không?

### 16.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân có thể | Việc cần kiểm tra |
|---|---|---|
| writePoint trả về nhưng query chưa thấy dữ liệu | WriteApi chỉ enqueue; batch chưa flush hoặc server chưa phản hồi | WriteSuccessEvent, flush interval, log |
| Batch flush thất bại nhưng caller không nhận exception | Lỗi phát sinh trong background thread | WriteErrorEvent/WriteRetriableErrorEvent |
| Dữ liệu cũ biến mất khi server chậm | DROP_OLDEST hoặc buffer overflow | BackpressureEvent, bufferLimit, producer rate |
| Retry lặp nhiều lần | Server/network không ổn định | Retry-After, retryInterval, maxRetryTime |
| HTTP 400 hoặc 422 | Line Protocol/schema conflict | Response body và line errors |
| HTTP 401 | Token không đủ quyền | Token và quyền bucket |
| HTTP 404 | Bucket hoặc organization sai | Destination configuration |
| HTTP 413 | Batch payload quá lớn | Giảm batchSize, chia payload |
| HTTP 503 | Server tạm thời không sẵn sàng | Retry-After, server health |
| JVM thoát không sạch | Background thread chưa được đóng | WriteApi.close(), client.close() |
| Mất batch khi container bị kill | Buffer chỉ ở RAM | Durable spool và shutdown lifecycle |
| Ghi trùng sau retry | Retry gửi lại cùng event với timestamp mới hoặc identity thay đổi | Stable timestamp, measurement, tags và event ID |

## 17. Bài tập thực hành có lời giải

### Bài tập 1 — Chọn API phù hợp

Ứng dụng thu thập 50.000 point mỗi phút, cần throughput cao và chấp nhận độ trễ khoảng một giây. Chọn API nào trong InfluxDB 2.x?

**Đáp án:** WriteApi bất đồng bộ, dùng batchSize và flushInterval phù hợp. Theo dõi event thành công/lỗi và backpressure. Không tạo WriteApi cho từng point.

### Bài tập 2 — Vì sao writePoint trả về nhưng dữ liệu chưa query thấy?

**Đáp án:** WriteApi có thể chỉ enqueue point vào buffer. Batch chưa đạt batchSize hoặc flushInterval, hoặc HTTP request chưa hoàn tất. Kiểm tra WriteSuccessEvent và flush behavior.

### Bài tập 3 — Batch size 1.000, flush interval 1 giây

Trong 1 giây chỉ có 250 point đến. Điều gì xảy ra?

**Đáp án:** Batch có thể được flush khi hết flushInterval dù chưa đủ 1.000 point.

### Bài tập 4 — Server trả lỗi tạm thời

Một batch gặp lỗi mạng và phát WriteRetriableErrorEvent. Ứng dụng nên làm gì?

**Đáp án:** Ghi nhận exception và retry interval, để retry policy thực hiện retry; giám sát retry count và thời gian. Không tạo thêm vòng retry vô hạn ở tầng ứng dụng nếu client đã quản lý retry.

### Bài tập 5 — BackpressureEvent xuất hiện liên tục

**Đáp án:** Producer đang gửi nhanh hơn khả năng xử lý. Kiểm tra batch size, flush interval, server health, network, retry buffer và tốc độ producer. Đánh giá DROP_OLDEST có phù hợp với yêu cầu dữ liệu hay không.

### Bài tập 6 — 400 hoặc 422 khi flush

**Đáp án:** Đọc response body và xác định dòng lỗi. Kiểm tra Line Protocol, field type, timestamp và schema. Không retry vô hạn cùng payload chưa sửa.

### Bài tập 7 — Ứng dụng shutdown

Ứng dụng còn 120 point trong buffer. Nên làm gì?

**Đáp án:** Ngừng producer, gọi flush(), theo dõi kết quả, đóng WriteApi rồi đóng client. Nếu cần chịu được crash cưỡng bức, phải dùng durable queue ngoài RAM.

### Bài tập 8 — InfluxDB Cloud trả 2xx

Có thể kết luận dữ liệu đã queryable ngay không?

**Đáp án:** không. InfluxDB Cloud (TSM) có thể xác nhận khi write được queue; xử lý dữ liệu diễn ra bất đồng bộ và eventual consistency.

### Bài tập 9 — Retry làm ghi trùng

**Đáp án:** Giữ timestamp và point identity ổn định qua retry; không tạo timestamp mới cho cùng event. Dùng event ID và dedup ở tầng ứng dụng khi cần.

### Bài tập 10 — Chọn client cho InfluxDB 3

Có thể dùng WriteApi 2.x để thay thế toàn bộ Java client 3.x không?

**Đáp án:** không nên. Dùng influxdb3-java với writePoints/writeRecords và WriteOptions riêng. API v3 có partial write và noSync semantics riêng, không dùng nguyên xi event lifecycle của WriteApi 2.x.

## 18. Checklist triển khai production

- [ ] Đã xác định đúng thế hệ server và Java client.
- [ ] Đã khóa version dependency và JDK tương thích.
- [ ] Dùng một InfluxDBClient tái sử dụng theo application lifecycle.
- [ ] Dùng một WriteApi 2.x cho luồng ghi bất đồng bộ phù hợp.
- [ ] Đã cấu hình batchSize và flushInterval theo tải thực tế.
- [ ] Đã cân nhắc jitter khi triển khai nhiều client.
- [ ] Đã giới hạn buffer và hiểu backpressure strategy.
- [ ] Đã bật event listeners cho success, retriable error, permanent error và backpressure.
- [ ] Callback không block hoặc làm việc nặng.
- [ ] Đã cấu hình retry interval, max retries, max delay và max retry time.
- [ ] Đã đọc response body cho lỗi 400/422.
- [ ] Đã xử lý 401/404 bằng sửa quyền và resource.
- [ ] Đã xử lý 413 bằng chia batch.
- [ ] Đã tôn trọng Retry-After khi server yêu cầu.
- [ ] Đã gọi flush và close trong shutdown lifecycle.
- [ ] Đã kiểm thử restart khi còn point trong buffer.
- [ ] Đã xác định dữ liệu có cần durable spool hay không.
- [ ] Đã thiết kế retry idempotent với timestamp ổn định.
- [ ] Đã giám sát retry, backpressure, flush duration và queue depth.
- [ ] Đã phân biệt OSS synchronous writes với Cloud asynchronous writes.
- [ ] Với client 3.x, đã kiểm tra useV2Api, acceptPartial và noSync đúng endpoint.

## 19. Phạm vi phiên bản và lưu ý tương thích

| Thành phần | Phiên bản/đặc điểm | Lưu ý |
|---|---|---|
| influxdb-java | Client đời đầu | Dùng BatchPoints/BatchOptions cho 1.x và API tương thích |
| influxdb-client-java 8.0.0 | Java client 2.x | WriteApi, WriteApiBlocking, WriteOptions, event listeners; yêu cầu JDK 17+ |
| influxdb3-java 1.11.0 | Java client 3.x | writePoints/writeRecords, WriteOptions riêng; yêu cầu JDK 17+ |
| InfluxDB OSS 2.x | API v2 | Write API đồng bộ theo semantics OSS; phản hồi cho biết kết quả write |
| InfluxDB Cloud (TSM) | API v2 | Write được queue và xử lý bất đồng bộ; eventual consistency |
| InfluxDB 3 Core/Enterprise | API v3 và API tương thích v2 | Partial write và noSync phụ thuộc endpoint được chọn |

Các API, default values và semantics có thể thay đổi theo version. Kiểm tra Javadoc đúng version artifact đang dùng, release notes và tài liệu write endpoint của server trước khi nâng cấp.

## 20. Kết luận

Batch writing giúp Java application giảm số HTTP request và tăng hiệu quả ingest. Trong InfluxDB 2.x, WriteApi là API bất đồng bộ với background thread, buffer, retry và event listeners. Lời gọi writePoint/writePoints chỉ đưa dữ liệu vào pipeline; ứng dụng cần theo dõi WriteSuccessEvent, WriteRetriableErrorEvent, WriteErrorEvent và BackpressureEvent để biết batch đã được xử lý như thế nào.

Cấu hình batchSize, flushInterval, jitter, retry và bufferLimit phải dựa trên throughput, độ trễ và yêu cầu không mất dữ liệu. flush() giúp gửi phần đang chờ; close() giải phóng background threads. Vì buffer nằm trong RAM, hệ thống cần durable spool nếu dữ liệu phải sống qua process crash.

Java client 1.x dùng BatchPoints/BatchOptions; client 3.x dùng writePoints/writeRecords và WriteOptions riêng. Phân biệt đúng API theo thế hệ InfluxDB giúp tránh nhầm giữa client-side asynchronous batching, server-side asynchronous acknowledgement và noSync durability semantics.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 2 Java client — WriteApi, asynchronous batch writing, flush, close và event listeners: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html
2. InfluxDB 2 Java client — WriteOptions, default batch size, flush interval, retry, buffer limit và backpressure: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.html
3. InfluxDB 2 Java client — WriteOptions.Builder, các tùy chọn cấu hình batch và retry: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html
4. InfluxDB 2 Java client — WriteSuccessEvent: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteSuccessEvent.html
5. InfluxDB 2 Java client — WriteRetriableErrorEvent và WriteErrorEvent: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteRetriableErrorEvent.html và https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteErrorEvent.html
6. InfluxDB 2 Java client — BackpressureEvent: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/BackpressureEvent.html
7. InfluxDB 2 Java client — Repository, version 8.0.0, JDK requirements và cách dùng WriteApiBlocking: https://github.com/influxdata/influxdb-client-java
8. InfluxDB 1 Java client — BatchOptions, retry, queue exhaustion, exception handler và close: https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md
9. InfluxDB 3 Core — Java client library, writePoints/writeRecords và cấu hình write: https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/
10. InfluxDB 3 Core — influxdb3-java release notes, v1.10+ V2 endpoint default, acceptPartial và noSync: https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/
11. InfluxDB OSS 2.x — Write API và semantics response: https://docs.influxdata.com/influxdb/v2/api/write/
12. InfluxDB 3 Core — Troubleshoot write issues, response codes và partial writes: https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/
