# Quản lý stream, kết nối, bộ nhớ Arrow và đóng tài nguyên

> **Chương:** Java Client  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Quản lý vòng đời Java client và tài nguyên mạng; tái sử dụng kết nối; đóng query stream; giải phóng bộ nhớ Arrow/Flight; flush và đóng background writer; hủy query; shutdown an toàn và chẩn đoán rò rỉ tài nguyên. Các ví dụ phân biệt InfluxDB 1.x, 2.x và 3.x vì mỗi client có mô hình tài nguyên khác nhau.

## 1. Vì sao vòng đời tài nguyên quan trọng?

Java client không chỉ là một hàm gửi HTTP. Một client sống lâu có thể quản lý nhiều tài nguyên:

- HTTP connection pool, socket, TLS session và bộ đệm request/response.
- Thread nền cho batch writer, retry và callback.
- Query stream, gRPC channel và Arrow Flight stream.
- Arrow allocator, vector buffer và direct/off-heap memory.
- Buffer chứa point đang chờ gửi hoặc retry.

Nếu ứng dụng tạo client mới cho từng request, không đóng stream hoặc dừng JVM khi writer còn buffer, tài nguyên có thể tăng dần hoặc dữ liệu đang chờ gửi bị mất. Triệu chứng thường xuất hiện sau một thời gian chạy: số socket/thread tăng, direct memory tăng, query timeout, lỗi too many open files hoặc dữ liệu cuối phiên không xuất hiện trên server.

Mục tiêu của bài là gắn mỗi tài nguyên với một chủ sở hữu và một thời điểm đóng rõ ràng: application sở hữu client; query call sở hữu stream; client sở hữu writer/channel; shutdown hook hoặc framework chịu trách nhiệm flush và close theo thứ tự.

## 2. Mô hình tài nguyên theo thế hệ InfluxDB

| Thế hệ | Client/API | Tài nguyên cần quản lý |
| --- | --- | --- |
| InfluxDB 1.x | influxdb-java, interface InfluxDB | HTTP client/pool; batch writer và UDP socket nếu dùng; QueryResult hoặc chunked query |
| InfluxDB 2.x | influxdb-client-java, InfluxDBClient | HTTP client; WriteApi background thread/buffer; QueryApi synchronous list hoặc callback stream |
| InfluxDB 3.x | influxdb3-java, com.influxdb.v3.client.InfluxDBClient | HTTP write client; Arrow Flight/gRPC client; Stream kết quả query; Arrow buffers |

Các client đều có cơ chế đóng tài nguyên, nhưng API và thứ tự đóng khác nhau. Không dùng quy tắc đóng của một thế hệ cho thế hệ khác.

### 2.1. InfluxDB 1.x

Client legacy InfluxDB là AutoCloseable và được thiết kế để tái sử dụng. Tài liệu client khuyến nghị một instance cho mỗi ứng dụng khi có thể; mỗi instance quản lý các cấu trúc và pool HTTP cho read/write. Nếu bật batch, client tạo background worker; close dừng worker và UDP socket nếu có.

### 2.2. InfluxDB 2.x

InfluxDBClient quản lý HTTP API. WriteApi là API bất đồng bộ, dùng background thread và buffer, được thiết kế như singleton cho mỗi client. WriteApi có flush() và close(); close dừng thread ghi nền. QueryApi có thể trả danh sách FluxTable đồng bộ hoặc stream FluxRecord qua callback.

### 2.3. InfluxDB 3.x

InfluxDBClient của influxdb3-java kết hợp write qua HTTP và query qua Arrow Flight/gRPC. Query trả về Stream<Object[]> hoặc Stream<PointValues>; ứng dụng phải đóng stream. Client v3 1.7.0 có các sửa lỗi về Arrow memory khi đóng FlightStream thất bại do interrupt và việc release VectorSchemaRoot; các cải tiến trong thư viện không thay thế trách nhiệm đóng stream ở phía ứng dụng.

## 3. Tái sử dụng client và connection pool

### 3.1. Tạo client theo application lifecycle

Trong web service, worker hoặc ứng dụng chạy liên tục, tạo client một lần khi khởi động và tái sử dụng. Không tạo client cho từng HTTP request hoặc từng point. Việc tạo client lặp lại có thể tạo nhiều HTTP pool, gRPC channel, thread và TLS handshake.

Một nguyên tắc triển khai đơn giản:

1. Đọc endpoint, token và database/bucket từ cấu hình runtime.
2. Tạo client ở application startup.
3. Inject client vào repository/service.
4. Dùng client cho nhiều thao tác ghi và query.
5. Dừng producer, flush writer, đóng stream đang hoạt động rồi đóng client khi shutdown.

### 3.2. Ví dụ khởi tạo client v3

Client v3 tạo cả write client và Flight query client từ cấu hình:
 
```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.config.ClientConfig;
import java.time.Duration;

ClientConfig config = new ClientConfig.Builder()
    .host(System.getenv("INFLUX_HOST"))
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database(System.getenv("INFLUX_DATABASE"))
    .writeTimeout(Duration.ofSeconds(15))
    .queryTimeout(Duration.ofSeconds(30))
    .build();

InfluxDBClient client = InfluxDBClient.getInstance(config);
```

Không tạo cấu hình hoặc client mới mỗi lần query. Khi endpoint hoặc token được rotate, cập nhật cấu hình theo quy trình có kiểm soát, tạo client thay thế, chuyển traffic và đóng client cũ sau khi các thao tác đang chạy hoàn tất.

### 3.3. Ví dụ khởi tạo client v2

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;

InfluxDBClient client = InfluxDBClientFactory.create(
    System.getenv("INFLUX_URL"),
    System.getenv("INFLUX_TOKEN").toCharArray(),
    System.getenv("INFLUX_ORG"),
    System.getenv("INFLUX_BUCKET")
);
```

Client v2 nên được chia sẻ trong application scope. WriteApi bất đồng bộ có vòng đời riêng nhưng phụ thuộc client; hãy tạo một writer dùng chung và đóng writer trước client.

## 4. Hiểu hai đường truyền của client v3

Client v3 dùng hai loại kết nối:

- HTTP Write API để gửi line protocol hoặc Point.
- Arrow Flight/gRPC để query SQL hoặc InfluxQL và nhận kết quả dạng Arrow.

Do đó, write có thể hoạt động trong khi query lỗi nếu proxy/firewall chỉ cho HTTP mà không cho Flight/gRPC. Khi kiểm tra connection pool và mạng, đừng chỉ kiểm tra endpoint write. Xác minh TLS, DNS, port, proxy và gRPC routing cho cả hai đường.

ClientConfig tách writeTimeout và queryTimeout. writeTimeout áp dụng cho HTTP write; queryTimeout được dùng để tính deadline cho query Flight/gRPC. Đặt timeout theo SLA thay vì để query do người dùng kích hoạt chạy vô hạn.

## 5. Đóng query stream của InfluxDB 3

### 5.1. Luôn dùng try-with-resources

Query API v3 trả Stream. Stream giữ tài nguyên đọc kết quả; phải đóng ngay sau khi tiêu thụ hoặc hủy:
 
```java
String sql = """
    SELECT time, site, temperature_c
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '1 hour'
    ORDER BY time DESC
    LIMIT 500
    """;

try (var rows = client.query(sql)) {
    rows.forEach(row -> {
        Object time = row[0];
        Object site = row[1];
        Object temperature = row[2];
        processRow(time, site, temperature);
    });
}
```

Nếu quên đóng stream, FlightStream và các Arrow buffer liên quan có thể tồn tại lâu hơn request. Đặc biệt nguy hiểm khi query nằm trong vòng lặp hoặc endpoint bị gọi liên tục.

### 5.2. Đóng Stream<PointValues>

Nếu dùng queryPoints(), quy tắc giống nhau:
 
```java
try (var points = client.queryPoints(
        "SELECT time, location, value FROM temperature")) {
    points.forEach(point -> {
        Instant time = point.getTimestamp();
        String location = point.getTag("location");
        Double value = point.getField("value", Double.class);
        saveToDomainObject(time, location, value);
    });
}
```

Chỉ giữ các giá trị Java thuần cần thiết sau khi stream đóng. Không lưu tham chiếu tới object/vector/buffer nội bộ của Arrow để dùng ở thread khác sau khi đóng stream.

### 5.3. Không trả stream ra khỏi scope quản lý

Tránh viết repository mở stream rồi trả nguyên stream cho controller nếu không có quy ước ai sẽ đóng nó. Tốt hơn là:

- Repository tiêu thụ stream và trả DTO/list có giới hạn.
- Hoặc repository trả một abstraction AutoCloseable có hợp đồng ownership rõ ràng.
- Nếu stream phải sống qua nhiều tầng, caller cuối cùng phải đóng trong try-with-resources.

Không dùng Stream song song tùy tiện với Arrow-backed data. Trước khi dispatch xử lý sang executor khác, chuyển dữ liệu cần thiết sang DTO độc lập và giới hạn số tác vụ đồng thời.

## 6. Bộ nhớ Arrow và Flight

### 6.1. Heap và off-heap là hai vùng khác nhau

Apache Arrow dùng buffer ngoài heap để biểu diễn cột dữ liệu. Vì vậy, heap Java chưa chạm -Xmx không có nghĩa tiến trình còn nhiều bộ nhớ. Direct memory, native allocation và RSS của process cũng có thể tăng khi query lớn hoặc stream không được đóng.

Khi quan sát production, theo dõi:

- Java heap used/committed và GC.
- Direct buffer/off-heap memory.
- Process RSS/container memory.
- Số query stream đang mở và thời gian sống của mỗi stream.
- Số Flight/gRPC channel và thread.
- Query row count, batch size và thời gian xử lý.

Không tăng heap chỉ để che direct-memory leak; trước tiên kiểm tra stream/vector lifecycle.

### 6.2. Quy tắc ownership của Arrow data

Một query stream sở hữu tài nguyên đọc các batch/vector. Tiêu thụ từng record, sao chép giá trị cần thiết sang kiểu Java thông thường rồi để stream đóng. Không giữ VectorSchemaRoot, ArrowBuf hoặc object phụ thuộc allocator sau khi query kết thúc.

Các phiên bản client v3 mới có cải tiến đóng FlightStream và release VectorSchemaRoot, nhưng code ứng dụng vẫn cần đóng Stream. Thư viện không thể tự đoán khi nào ứng dụng đã sử dụng xong một stream mà nó còn giữ tham chiếu.

### 6.3. JDK và cấu hình Arrow

Client v3 hiện hành yêu cầu JDK 17+. Tùy JDK/Arrow version, ứng dụng có thể cần mở package java.nio cho Arrow, ví dụ:
 
```bash
java --add-opens=java.base/java.nio=ALL-UNNAMED -jar app.jar
```

Với JDK 25+, kiểm tra hướng dẫn Arrow tương ứng vì có thể cần thêm cờ cho unsafe memory access. Nếu đóng gói executable JAR bằng Maven Shade Plugin, merge META-INF/services thay vì ghi đè service provider files; lỗi packaging có thể khiến Flight transport hoạt động trong IDE nhưng thất bại khi chạy JAR.

## 7. Query lớn: stream, chunk và cancellation

### 7.1. InfluxDB 2.x: tránh materialize kết quả lớn

QueryApi.query(String) trả List<FluxTable>; phù hợp với kết quả vừa phải. Với lịch sử lớn, dùng overload callback để xử lý FluxRecord theo từng record:
 
```java
QueryApi queryApi = client.getQueryApi();

queryApi.query(
    flux,
    (cancellable, record) -> {
        processRecord(record);
        if (shouldStop()) {
            cancellable.cancel();
        }
    },
    error -> logQueryFailure(error),
    () -> logQueryComplete()
);
```

Callback nhận Cancellable để hủy query khi caller không còn cần kết quả. Không giữ record vào một list vô hạn; xử lý theo chunk hoặc đẩy vào bounded queue.

### 7.2. InfluxDB 1.x: query chunked

Client legacy hỗ trợ query với chunkSize và callback:
 
```java
Query query = new Query(
    "SELECT * FROM cpu WHERE time > now() - 1d",
    "metrics"
);

influx.query(
    query,
    500,
    (cancellable, resultChunk) -> {
        processChunk(resultChunk);
        if (shouldStop()) {
            cancellable.cancel();
        }
    },
    () -> logQueryComplete(),
    error -> logQueryFailure(error)
);
```

Chunking tránh giữ toàn bộ QueryResult lớn trong heap. Chunk size quá lớn làm tăng bộ nhớ mỗi callback; quá nhỏ làm tăng overhead. Đo với kích thước dữ liệu thực tế.

### 7.3. Cancellation phải đi cùng request lifecycle

Nếu HTTP request của người dùng bị timeout hoặc client disconnect, hủy query đang chạy nếu API cung cấp Cancellable. Không để query nền tiếp tục quét dữ liệu sau khi caller đã rời đi. Đặt query timeout ở client/server và giới hạn concurrency để bảo vệ hệ thống khi nhiều query dài chạy đồng thời.

## 8. Quản lý background writer InfluxDB 2.x

### 8.1. WriteApi là singleton theo client

WriteApi là API bất đồng bộ, dùng background thread và buffer để gom point thành batch. Tài liệu Java client khuyến nghị dùng như singleton; không tạo một WriteApi cho từng lần ghi. Dùng makeWriteApi(WriteOptions) trên client v2 hiện hành. WriteApi triển khai AutoCloseable và cung cấp flush() để gửi buffer đang chờ cùng close() để dừng các thread ghi bất đồng bộ.

### 8.2. Flush rồi close

Thứ tự đóng an toàn:

1. Dừng producer để không nhận thêm point.
2. Gọi WriteApi.flush() để gửi buffer đang chờ.
3. Gọi WriteApi.close() để dừng thread ghi nền.
4. Đóng InfluxDBClient để giải phóng HTTP client và tài nguyên còn lại.

Ví dụ:
 
```java
WriteOptions options = WriteOptions.builder()
    .batchSize(500)
    .flushInterval(1_000)
    .maxRetries(5)
    .bufferLimit(20_000)
    .build();

try (InfluxDBClient client = createClient();
     WriteApi writeApi = client.makeWriteApi(options)) {

    startProducers(writeApi);

    stopProducers();
    writeApi.flush();
}
```

Java đóng tài nguyên theo thứ tự ngược với khai báo: WriteApi được đóng trước InfluxDBClient. Gọi flush() rõ ràng trước khi thoát để tránh phụ thuộc vào thời điểm shutdown ngẫu nhiên.

### 8.3. Theo dõi buffer và backpressure

WriteOptions mặc định hiện hành dùng batchSize 1.000, flushInterval 1.000 ms, retryInterval 5.000 ms, bufferLimit 10.000 và overflow strategy DROP_OLDEST. Nếu server không nhận dữ liệu trong thời gian dài, buffer có thể đầy và loại điểm cũ nhất.

Theo dõi WriteSuccessEvent, WriteErrorEvent, WriteRetriableErrorEvent và BackpressureEvent. Nếu dữ liệu không được phép mất, dùng durable queue ở phía ứng dụng hoặc cơ chế replay; buffer trong WriteApi không phải message broker bền vững.

## 9. Blocking writer và client legacy

### 9.1. WriteApiBlocking

WriteApiBlocking gửi request đồng bộ và không dùng background batch writer như WriteApi. Nó phù hợp cho tác vụ ít điểm hoặc nơi cần biết kết quả ngay tại lời gọi. Vẫn phải đóng InfluxDBClient sau khi dùng; không cần gọi flush() của WriteApi bất đồng bộ nếu không tạo writer đó.

### 9.2. InfluxDB 1.x batch writer

Client legacy hỗ trợ enableBatch(BatchOptions). Khi bật batch, write() chỉ đưa point vào buffer; background worker sẽ gửi theo batch size/flush interval. Trước khi shutdown, gọi flush() rồi close():

```java
InfluxDB influx = InfluxDBFactory.connect(url, username, password);
influx.enableBatch(BatchOptions.DEFAULTS);

try {
    influx.write(pointA);
    influx.write(pointB);
    influx.flush();
} finally {
    influx.close();
}
```

close() dừng background batch thread và giải phóng UDP socket nếu client đã mở UDP. Không kết thúc JVM ngay sau write() nếu chưa flush/close.

### 9.3. Không nhầm đóng client với xóa dữ liệu

close() chỉ giải phóng tài nguyên phía Java client. Nó không xóa database, bucket, retention policy hay point đã ghi. Tương tự, đóng query stream chỉ kết thúc việc đọc kết quả; không ảnh hưởng dữ liệu trên server.

## 10. Tích hợp lifecycle với Spring hoặc Jakarta EE

### 10.1. Quản lý client như application-scoped bean

Trong Spring Boot, tạo client như singleton bean và cấu hình destroy method để đóng khi ApplicationContext dừng. Với client v2, writer bất đồng bộ nên được quản lý riêng hoặc gói trong service có phương thức shutdown: dừng producer, flush writer, close writer rồi close client.

Tránh tạo client trong controller hoặc trong method xử lý từng message. Nếu cần reload credential, dùng quy trình thay client có kiểm soát thay vì bỏ client cũ mà không đóng.

### 10.2. Shutdown theo thứ tự

Một shutdown hook hoặc lifecycle callback nên thực hiện:

1. Ngừng nhận request/telemetry mới.
2. Dừng scheduler/consumer phát sinh write.
3. Chờ tác vụ đang chạy kết thúc trong giới hạn thời gian.
4. Flush writer còn buffer.
5. Hủy query stream còn hoạt động nếu không thể chờ.
6. Đóng writer và client.
7. Ghi log kết quả shutdown.

Nếu shutdown timeout, ghi nhận số point còn pending và số query chưa kết thúc. Không giữ process sống vô hạn chỉ để chờ một query không giới hạn.

### 10.3. Không dùng health check nặng

Dùng ping/ready/version của client/server khi cần kiểm tra readiness. Không chạy SELECT trên toàn bộ measurement như liveness probe; health check nên ngắn, giới hạn timeout và không gây tải đáng kể.

## 11. Chẩn đoán rò rỉ và sự cố tài nguyên

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Direct memory/RSS tăng nhưng heap ổn định | Arrow buffer hoặc Flight stream chưa đóng | Kiểm tra mọi Stream, FlightStream và số query đang mở |
| Thread tăng theo thời gian | Tạo WriteApi/client lặp lại mà không close | Kiểm tra số client, writer và thread pool |
| Socket/file descriptor tăng | Tạo client liên tục hoặc kết nối không được giải phóng | Kiểm tra lifecycle, connection pool và close |
| Điểm cuối phiên bị thiếu | Async buffer chưa flush trước shutdown | Kiểm tra shutdown order, flush và WriteApi.close |
| Query tiếp tục sau khi request bị hủy | Không truyền cancellation tới Cancellable | Kiểm tra callback, timeout và cancellation |
| OOM dù heap chưa chạm Xmx | Direct/off-heap Arrow memory hoặc native buffer | Quan sát RSS, direct memory, query size và stream lifetime |
| Query v3 lỗi nhưng write vẫn chạy | HTTP thông suốt, Flight/gRPC bị chặn | Kiểm tra port, TLS, proxy và gRPC route |
| Dữ liệu bị drop khi server quá tải | WriteApi buffer overflow DROP_OLDEST | Theo dõi BackpressureEvent, bufferLimit và durable queue |

### 11.1. Các bước điều tra

1. Ghi nhận số lượng client, writer, query stream và thread tại thời điểm bắt đầu.
2. Đo heap, direct memory và process RSS theo thời gian.
3. Tìm các query path không có try-with-resources hoặc không gọi cancellation.
4. Tìm WriteApi được tạo bên trong request handler hoặc loop.
5. Kiểm tra shutdown hook có flush/close theo thứ tự.
6. Tái hiện bằng query giới hạn time range và batch nhỏ.
7. Xác nhận số tài nguyên trở về baseline sau khi request/worker kết thúc.

Không chỉ tăng Xmx hoặc MaxDirectMemorySize trước khi tìm nguyên nhân. Giới hạn bộ nhớ lớn hơn có thể trì hoãn sự cố nhưng không sửa stream/client leak.

## 12. Bài lab: kiểm tra vòng đời client và Arrow stream

Lab dùng InfluxDB 3 Core cùng influxdb3-java trong môi trường thử nghiệm. Nếu không có server 3.x, có thể chạy phần WriteApi lifecycle riêng trên InfluxDB 2.x.

### Bước 1 — Tạo client dùng chung

Khởi tạo một InfluxDBClient từ host/token/database ở application startup. Ghi lại số client và thread trước khi gửi request. Không tạo client trong vòng lặp.

### Bước 2 — Ghi dữ liệu mẫu

Ghi một batch nhỏ vào measurement temperature với timestamp xác định. Query kiểm tra dữ liệu đã được ghi. Ghi lại thời gian write và query.

### Bước 3 — Query bằng Stream và đóng

Chạy query SQL trả vài trăm dòng trong try-with-resources. Lặp lại nhiều lần và quan sát direct memory/RSS sau khi mỗi stream kết thúc. So sánh với một phiên thử nghiệm cố tình không đóng stream; chỉ thực hiện trong môi trường test có thể restart.

### Bước 4 — Hủy query dài

Chạy query có time range rộng, sau đó gọi Cancellable.cancel() khi đủ số record hoặc khi caller timeout. Xác nhận callback dừng và tài nguyên được giải phóng.

### Bước 5 — Thử query lớn

Chạy cùng một workload theo hai cách: materialize toàn bộ kết quả và stream từng record. So sánh peak heap, direct memory, RSS và thời gian xử lý. Ghi rõ giới hạn test để không tạo tải ngoài dự kiến.

### Bước 6 — Thử async WriteApi ở InfluxDB 2.x

Tạo một WriteApi dùng chung, ghi nhiều point, gọi flush(), rồi close(). Quan sát WriteSuccessEvent và BackpressureEvent. Thử shutdown trước khi flush để nhận biết nguy cơ mất buffer.

### Bước 7 — Kiểm tra thứ tự shutdown

Dừng producer, chờ tác vụ đang chạy, flush writer, đóng writer, đóng client. Kiểm tra thread/socket không tăng qua nhiều chu kỳ start/stop.

### Bước 8 — Viết biên bản

Ghi lại:

- Server version, client version và JDK.
- Số client, writer và query stream.
- Heap, direct memory và RSS trước/sau test.
- Số query đã cancel và số query đã hoàn tất.
- Số point pending trước/sau flush.
- Thứ tự shutdown và tài nguyên còn tồn tại sau close.

## 13. Checklist quản lý tài nguyên trong production

- [ ] Một client dùng chung theo application lifecycle; không tạo client cho từng request.
- [ ] Biết rõ client v1/v2/v3 đang dùng và các tài nguyên nó sở hữu.
- [ ] Mọi Stream của client v3 được đóng bằng try-with-resources.
- [ ] Query lớn dùng streaming/callback hoặc chunk thay vì materialize toàn bộ kết quả.
- [ ] Arrow-backed data không được giữ sau khi stream đóng.
- [ ] Có theo dõi heap, direct memory, RSS, thread và socket.
- [ ] WriteApi bất đồng bộ chỉ tạo một instance dùng chung cho mỗi client.
- [ ] Dừng producer trước khi flush và close writer.
- [ ] Đóng WriteApi trước InfluxDBClient.
- [ ] Client v1 batch writer được flush và close trước khi JVM kết thúc.
- [ ] Query timeout và cancellation được nối với lifecycle của request.
- [ ] HTTP write và Flight/gRPC query được kiểm tra độc lập.
- [ ] Có integration test cho stream close, cancellation, flush và shutdown.
- [ ] Có log/counter cho retry, backpressure, write error và query cancellation.

## 14. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): cấu trúc client, query Stream, PointValues, Arrow Flight và JDK.
2. [InfluxDB 3 Core — Java client release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/): các sửa lỗi FlightStream, VectorSchemaRoot và Arrow memory.
3. [InfluxData — influxdb3-java repository](https://github.com/InfluxCommunity/influxdb3-java): ClientConfig, writeTimeout, queryTimeout và ví dụ quản lý client.
4. [InfluxDB Java client — WriteApi Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html): background writer, singleton, flush và close.
5. [InfluxDB Java client — InfluxDBClient Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClient.html): tạo WriteApi và blocking writer.
6. [InfluxDB Java client — QueryApi Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html): streaming FluxRecord, callback, Cancellable và queryRaw.
7. [InfluxData — influxdb-java manual](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md): client v1 thread safety, HTTP pools, batch flush, close và chunked query.
8. [InfluxDB 3 Core — Java Flight SQL](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/java-flightsql/): Arrow Flight SQL transport và tích hợp Java.

**Ghi nhớ:** Tái sử dụng client ở cấp ứng dụng; mỗi query stream phải có người sở hữu và được đóng; Arrow dùng bộ nhớ ngoài heap nên phải quan sát direct memory/RSS; background writer cần flush rồi close; query dài cần timeout/cancellation; shutdown phải dừng producer trước khi giải phóng client. Đây là các điều kiện để Java service chạy lâu dài mà không tích lũy thread, socket, Arrow buffer hoặc làm mất dữ liệu đang chờ gửi.
