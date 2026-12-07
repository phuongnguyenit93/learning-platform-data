# Quản lý vòng đời client bằng bean và đóng tài nguyên

> **Chương:** Tích hợp Spring Boot  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Tạo, chia sẻ và đóng InfluxDB Java client theo vòng đời của Spring ApplicationContext. Bài tập trung vào bean singleton, dependency injection, destruction callback, xử lý writer bất đồng bộ, query stream và khác biệt đóng tài nguyên giữa Java client InfluxDB 1.x, 2.x và 3.x.

## 1. Vì sao client phải có một chủ sở hữu vòng đời?

Một ứng dụng Spring Boot thường có nhiều service cùng ghi hoặc truy vấn metrics. Nếu mỗi service tự tạo client trong constructor hoặc mỗi request tạo một client mới, ứng dụng sẽ tạo nhiều HTTP/gRPC connection pool, thread nền và buffer. Khi request kết thúc, client có thể không được đóng; khi ứng dụng dừng, dữ liệu còn trong buffer có thể chưa được gửi hết.

InfluxDB client là tài nguyên có vòng đời. Tùy phiên bản, nó có thể sở hữu:

- HTTP client, connection pool và interceptor.
- Thread nền phục vụ ghi theo batch và retry.
- Buffer chứa point đang chờ gửi.
- gRPC/Arrow Flight client cho truy vấn InfluxDB 3.
- Socket UDP và thread batch ở client Java đời cũ.
- Query stream đang đọc kết quả từ server.

Spring IoC container phù hợp để quản lý tài nguyên này: tạo client một lần, inject vào các service cần dùng, rồi gọi destruction callback khi ApplicationContext đóng.

Mục tiêu là có một chuỗi sở hữu rõ ràng:

1. Cấu hình tạo client.
2. Spring giữ client như bean singleton.
3. Service nhận client qua constructor injection.
4. Service sử dụng client nhưng không tự đóng client dùng chung.
5. Khi ứng dụng dừng, các producer ngừng gửi dữ liệu.
6. Writer bất đồng bộ flush dữ liệu đang chờ.
7. Client và các tài nguyên con được đóng đúng một lần.

## 2. Mô hình vòng đời bean trong Spring

### 2.1. Singleton là scope phù hợp cho client dùng chung

Bean khai báo bằng `@Bean` có scope mặc định là singleton: một instance trong một Spring ApplicationContext. Đây thường là cách phù hợp cho InfluxDB client vì client được thiết kế để dùng lại giữa nhiều lời gọi và có thể được chia sẻ giữa các thread theo hợp đồng thread-safe của từng thư viện.

~~~mermaid
flowchart TD
    A["SpringApplication khởi động"] --> B["Đọc cấu hình kết nối"]
    B --> C["Tạo InfluxDBClient bean"]
    C --> D["Inject vào các service"]
    D --> E["Service ghi / query"]
    E --> F["ApplicationContext đóng"]
    F --> G["Dừng producer và task nền"]
    G --> H["Flush writer đang chờ"]
    H --> I["Đóng client và transport"]
~~~

Không nên tạo client trong từng phương thức:

~~~java
// Không nên: tạo client cho mỗi lần gọi
public void writeTemperature(Point point) {
    InfluxDBClient client = InfluxDBClientFactory.create(
        url, token.toCharArray(), org, bucket);

    client.getWriteApiBlocking().writePoint(point);
    client.close();
}
~~~

Cách này tạo và đóng transport liên tục, làm tăng chi phí khởi tạo và khiến cấu hình retry/batch khó dùng hiệu quả. Hãy tạo client ở tầng cấu hình, inject vào service.

### 2.2. Spring tự suy ra phương thức close()

Với bean tạo bằng Java configuration, Spring có thể tự nhận diện phương thức public không tham số tên `close()` hoặc `shutdown()` và đăng ký destruction callback. Điều này áp dụng cho các implementation của `AutoCloseable`/`Closeable`.

Có thể khai báo rõ để người đọc thấy chủ đích:

~~~java
@Bean(destroyMethod = "close")
public InfluxDBClient influxDBClient(InfluxProperties properties) {
    return InfluxDBClientFactory.create(
        properties.url(),
        properties.token().toCharArray(),
        properties.org(),
        properties.bucket()
    );
}
~~~

Trong trường hợp này, khi ApplicationContext đóng, Spring gọi `close()` trên client bean. Khai báo `destroyMethod = "close"` không tạo ra một client mới; nó chỉ nói rõ hành động dọn dẹp khi bean bị hủy.

Nếu muốn dựa vào cơ chế suy luận mặc định, có thể viết:

~~~java
@Bean
public InfluxDBClient influxDBClient(InfluxProperties properties) {
    return InfluxDBClientFactory.create(
        properties.url(),
        properties.token().toCharArray(),
        properties.org(),
        properties.bucket()
    );
}
~~~

Cả hai cách đều hợp lệ khi bean trả về một client có public `close()`.

### 2.3. @PreDestroy dành cho công việc dọn dẹp tùy chỉnh

Khi cần thực hiện công việc trước khi client đóng, dùng `@PreDestroy` trên một bean sở hữu công việc đó:

~~~java
public final class InfluxShutdownHook {

    @PreDestroy
    public void beforeClose() {
        // Dừng producer hoặc flush dữ liệu theo chính sách ứng dụng.
    }
}
~~~

Spring khuyến nghị `@PreDestroy` hoặc `destroyMethod` thay cho việc buộc class nghiệp vụ implement `DisposableBean`. Cách này giữ code ít phụ thuộc vào API vòng đời riêng của Spring.

Tránh cấu hình cùng một thao tác đóng ở nhiều nơi. Ví dụ, nếu `@Bean(destroyMethod = "close")` đã đóng client, không gọi thêm `client.close()` trong `@PreDestroy` của từng service.

Với Spring Boot 3 và Spring Framework 6+, import `jakarta.annotation.PreDestroy`. Dự án Spring Boot 2 cũ có thể dùng `javax.annotation.PreDestroy` tùy phiên bản JDK và dependency.

### 2.4. Bean prototype không tự được quản lý destruction như singleton

Spring quản lý đầy đủ destruction callback cho singleton bean. Với prototype bean, container tạo và bàn giao instance nhưng không theo dõi toàn bộ vòng đời sau khi bàn giao; client prototype có thể không được đóng tự động.

Không dùng `@Scope("prototype")` để tạo một InfluxDB client mới cho mỗi service hoặc mỗi request. Nếu thật sự cần nhiều client động, hãy xây dựng registry/factory có chính sách sở hữu rõ ràng, giới hạn số lượng, đóng client khi evict và đóng toàn bộ client khi ứng dụng dừng.

## 3. Lưu cấu hình kết nối ngoài source code

Thông tin kết nối nên được bind từ cấu hình ứng dụng và secret của môi trường triển khai. Không ghi token thật vào Java source, Git hoặc log.

Ví dụ `application.yml`:

~~~yaml
influx:
  url: `ENV`{INFLUX_URL:http://localhost:8086}
  token: `ENV`{INFLUX_TOKEN}
  org: `ENV`{INFLUX_ORG}
  bucket: `ENV`{INFLUX_BUCKET}
~~~

Record cấu hình cho Spring Boot 3:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "influx")
public record InfluxProperties(
    String url,
    String token,
    String org,
    String bucket
) {}
~~~

Đăng ký properties:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {
    // Khai báo bean client tại đây.
}
~~~

Trong production, `INFLUX_TOKEN` nên được cấp qua secret manager, Kubernetes Secret hoặc cơ chế quản lý secret của nền tảng. Tránh in toàn bộ `InfluxProperties` ra log vì object có chứa token.

## 4. InfluxDB 2.x: tạo client bean và dùng WriteApiBlocking

Java client 2.x dùng artifact `com.influxdb:influxdb-client-java`; ví dụ dưới đây dựa trên API 8.0.0 (Java 17+). Client chính là `com.influxdb.client.InfluxDBClient`, tạo bằng `InfluxDBClientFactory`.

### 4.1. Khai báo client singleton

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxV2Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }
}
~~~

`InfluxDBClient` 2.x triển khai `AutoCloseable` và được thiết kế thread-safe. Một client bean có thể được inject vào nhiều service.

### 4.2. Dùng API ghi đồng bộ

`WriteApiBlocking` gửi request đồng bộ: thread gọi phương thức chờ thao tác ghi hoàn tất và nhận exception nếu write thất bại. API này phù hợp khi ứng dụng muốn xử lý lỗi ngay tại luồng gọi và không cần background batch writer.

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.write.Point;
import org.springframework.stereotype.Service;

@Service
public class TemperatureWriter {

    private final WriteApiBlocking writeApi;

    public TemperatureWriter(InfluxDBClient client) {
        this.writeApi = client.getWriteApiBlocking();
    }

    public void write(Point point) {
        writeApi.writePoint(point);
    }
}
~~~

`WriteApiBlocking` không phải writer bất đồng bộ có buffer/thread nền. Service không cần tự đóng API này; client bean sở hữu transport dùng chung và Spring sẽ gọi `InfluxDBClient.close()` khi context đóng.

Có thể khai báo `WriteApiBlocking` thành bean riêng nếu nhiều service dùng chung:

~~~java
@Bean
public WriteApiBlocking influxWriteApiBlocking(InfluxDBClient client) {
    return client.getWriteApiBlocking();
}
~~~

Không gắn một destruction callback `close()` vào `WriteApiBlocking` nếu kiểu API đang dùng không có hợp đồng close. Đóng tài nguyên gốc ở `InfluxDBClient`.

## 5. InfluxDB 2.x: quản lý WriteApi bất đồng bộ

### 5.1. Vì sao WriteApi phải là singleton?

`WriteApi` là API ghi không chặn, sử dụng thread nền và buffer để gom point thành batch. Tài liệu client yêu cầu dùng nó như singleton và không tạo instance cho mỗi lần ghi.

Tạo một `WriteApi` trong mỗi request sẽ tạo nhiều writer/buffer/thread, làm mất lợi ích batching và tăng nguy cơ dữ liệu còn nằm trong buffer khi request kết thúc.

Khai báo writer bean:

~~~java
@Bean(destroyMethod = "")
public WriteApi influxAsyncWriteApi(InfluxDBClient client) {
    return client.makeWriteApi();
}
~~~

Ở client 2.x hiện hành, `makeWriteApi()` là API được khuyến nghị thay cho `getWriteApi()` đã deprecated. `WriteApi` triển khai `AutoCloseable`; `flush()` buộc gửi các write đang chờ, còn `close()` đóng các thread ghi bất đồng bộ.

### 5.2. Flush trước khi client đóng

`close()` của `WriteApi` được tài liệu API mô tả là đóng các thread ghi batch. Phương thức `flush()` được mô tả riêng để gửi tất cả write đang nằm trong buffer. Nếu ứng dụng cần chủ động đẩy dữ liệu còn chờ trước khi tắt, hãy gọi `flush()` trong destruction callback trước khi client đóng.

Ví dụ bean điều phối flush:

~~~java
import com.influxdb.client.WriteApi;
import jakarta.annotation.PreDestroy;

public final class InfluxWriteFlushOnShutdown {

    private final WriteApi writeApi;

    public InfluxWriteFlushOnShutdown(WriteApi writeApi) {
        this.writeApi = writeApi;
    }

    @PreDestroy
    public void flushPendingWrites() {
        writeApi.flush();
    }
}
~~~

Đăng ký bean:

~~~java
@Bean
public InfluxWriteFlushOnShutdown influxWriteFlushOnShutdown(
        WriteApi influxAsyncWriteApi) {
    return new InfluxWriteFlushOnShutdown(influxAsyncWriteApi);
}
~~~

Thứ tự phụ thuộc có ý nghĩa:

1. `InfluxWriteFlushOnShutdown` phụ thuộc vào `WriteApi`, vì nó nhận writer qua constructor.
2. Spring hủy bean phụ thuộc trước bean mà nó phụ thuộc.
3. `@PreDestroy` của flush helper chạy trước khi `WriteApi` bị đóng.
4. Bean `WriteApi` không tự đóng lần nữa qua Spring vì đã khai báo `destroyMethod = ""`.
5. `InfluxDBClient` là bean cha và được đóng sau cùng.

Java client 2.x có cơ chế quản lý các tài nguyên con được tạo bởi client và `close()` của client đóng các tài nguyên đã đăng ký. Cách dùng `destroyMethod = ""` ở bean `WriteApi` trong ví dụ này tránh để Spring và client cùng đăng ký hai đường đóng cho cùng một writer. Nếu dùng một bản client tùy biến không quản lý writer con, hãy tạo một owner bean duy nhất và chịu trách nhiệm flush/close writer trước khi đóng client.

### 5.3. Lắng nghe lỗi ghi bất đồng bộ

Lời gọi `writeApi.writePoint(point)` không đồng nghĩa server đã xác nhận ghi xong. Writer có thể giữ point trong buffer và gửi ở batch sau. Nếu cần listener, dùng factory method dưới đây thay cho method `influxAsyncWriteApi` ở mục 5.1; không khai báo cả hai method cùng bean name trong một ApplicationContext.

Đăng ký listener để nhận các sự kiện ghi:

~~~java
import com.influxdb.client.WriteApi;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import org.springframework.context.annotation.Bean;

@Bean(destroyMethod = "")
public WriteApi influxAsyncWriteApi(
        InfluxDBClient client,
        InfluxWriteEventLogger eventLogger) {

    WriteApi writeApi = client.makeWriteApi();

    writeApi.listenEvents(WriteErrorEvent.class, eventLogger::onWriteError);
    writeApi.listenEvents(
        WriteRetriableErrorEvent.class,
        eventLogger::onRetriableError
    );

    return writeApi;
}
~~~

Listener nên ghi nhận measurement/batch metadata và nguyên nhân lỗi theo mức log phù hợp. Không log token hoặc payload chứa dữ liệu nhạy cảm. Nếu ứng dụng cần xác nhận nghiệp vụ sau khi server ghi thành công, hãy theo dõi cả `WriteSuccessEvent`, lỗi cuối cùng và số liệu đầu ra; không chỉ dựa vào việc phương thức write đã return.

### 5.4. Flush không thay thế retry/error handling

`flush()` đẩy dữ liệu đang chờ ra khỏi buffer, nhưng không biến một write bị từ chối thành write thành công. Nếu flush phát sinh lỗi hoặc listener ghi nhận lỗi không thể retry, cần xử lý theo chính sách ứng dụng: cảnh báo, ghi dead-letter, lưu lại batch để xử lý sau hoặc kết thúc shutdown với trạng thái lỗi rõ ràng.

Không âm thầm bỏ qua lỗi trong `@PreDestroy`. Nếu flush thất bại, ghi log kèm nguyên nhân và số batch còn rủi ro; đồng thời để client hoàn tất quá trình đóng theo lifecycle của nó.

## 6. InfluxDB 3.x: client bean và query stream

Java client InfluxDB 3 dùng artifact `com.influxdb:influxdb3-java`; ví dụ dưới đây dựa trên client 1.11.0 (Java 17+), package `com.influxdb.v3.client`. Client hiện hành là `com.influxdb.v3.client.InfluxDBClient`, triển khai `AutoCloseable`.

### 6.1. Tạo client bean

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxV3Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDB3Client(Influx3Properties properties) {
        return InfluxDBClient.getInstance(
            properties.host(),
            properties.token().toCharArray(),
            properties.database()
        );
    }
}
~~~

Java client 3.x dùng `InfluxDBClient.getInstance(...)` để tạo client. Khi Spring đóng context, destruction callback gọi `close()` để giải phóng tài nguyên client/transport. Không tạo một client Flight SQL mới cho từng query.

### 6.2. Đóng Stream kết quả query sau khi dùng

Khác với việc chỉ inject một client singleton, mỗi lần query của Java client 3.x có thể trả về một `Stream`. Tài liệu API yêu cầu đóng stream sau khi xử lý xong; dùng try-with-resources để bảo đảm đóng cả khi code xử lý ném exception.

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

@Repository
public class TemperatureRepository {

    private final InfluxDBClient client;

    public TemperatureRepository(InfluxDBClient client) {
        this.client = client;
    }

    public List<Map<String, Object>> latestReadings() {
        String sql = """
            SELECT time, device, temp_c
            FROM temperature
            ORDER BY time DESC
            LIMIT 100
            """;

        try (Stream<Map<String, Object>> rows = client.queryRows(sql)) {
            return rows.toList();
        }
    }
}
~~~

Không trả một `Stream` còn mở từ repository/controller nếu không có hợp đồng đóng rõ ràng ở tầng gọi. Khi stream được materialize thành `List`, tài nguyên query được đóng trước khi phương thức trả về.

Nếu cần xử lý dữ liệu theo luồng lớn, có thể tiêu thụ toàn bộ stream trong phạm vi try-with-resources thay vì giữ stream mở qua nhiều tầng ứng dụng.

### 6.3. Phân biệt vòng đời client và query stream

| Tài nguyên | Phạm vi sống | Cách đóng |
|---|---|---|
| InfluxDB 3 `InfluxDBClient` | Toàn ApplicationContext | Spring `@Bean(destroyMethod = "close")` |
| `Stream<Object[]>` từ `query()` | Một lần query | try-with-resources |
| `Stream<Map<String,Object>>` từ `queryRows()` | Một lần query | try-with-resources |
| `Stream<PointValues>` từ `queryPoints()` | Một lần query | try-with-resources |

Đóng client khi context dừng không phải lý do để bỏ qua việc đóng stream sau từng query. Mỗi stream cần được giải phóng ngay khi công việc đọc hoàn tất.

## 7. InfluxDB 1.x: client Java đời cũ

Java client `org.influxdb:influxdb-java` dành cho InfluxDB 1.x và API tương thích. Client cũ cũng có phương thức `close()` để đóng thread ghi batch bất đồng bộ và UDP socket. Nếu bật batching, có thể gọi `flush()` để gửi các point đang chờ trước khi đóng.

Ví dụ bean:

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxV1Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDB influxDB(InfluxV1Properties properties) {
        return InfluxDBFactory.connect(
            properties.url(),
            properties.username(),
            properties.password()
        );
    }
}
~~~

Nếu client được cấu hình batching, tạo một bean phụ thuộc vào client để flush trước khi client bị hủy:

~~~java
import jakarta.annotation.PreDestroy;
import org.influxdb.InfluxDB;

public final class InfluxV1FlushOnShutdown {

    private final InfluxDB influxDB;

    public InfluxV1FlushOnShutdown(InfluxDB influxDB) {
        this.influxDB = influxDB;
    }

    @PreDestroy
    public void flush() {
        influxDB.flush();
    }
}
~~~

Đăng ký helper thành bean để Spring gọi `@PreDestroy`; vì helper phụ thuộc vào `InfluxDB`, Spring sẽ chạy flush trước khi hủy client:

~~~java
@Bean
public InfluxV1FlushOnShutdown influxV1FlushOnShutdown(InfluxDB influxDB) {
    return new InfluxV1FlushOnShutdown(influxDB);
}
~~~

Chỉ cần helper flush nếu batching đã bật và ứng dụng muốn chủ động đẩy các point đang chờ. Với ghi đồng bộ không bật batching, không cần tạo thêm cơ chế flush giả định.

Không dùng client 1.x cho InfluxDB 3 chỉ vì cả hai đều có tên `InfluxDB`. Hãy chọn artifact, package và API theo thế hệ server.

## 8. Thứ tự shutdown của ứng dụng có writer nền

Đóng client đúng lúc vẫn chưa đủ nếu ứng dụng còn producer đang tiếp tục gửi point. Khi shutdown, nên dừng nguồn phát dữ liệu trước, sau đó flush writer, rồi mới đóng client.

Ví dụ một ứng dụng có:

- REST controller nhận telemetry.
- `@Scheduled` job tạo aggregate.
- Consumer đọc message từ Kafka.
- InfluxDB `WriteApi` ghi theo batch.

Trình tự shutdown nên là:

1. Ngừng nhận công việc mới hoặc đưa web server vào graceful shutdown.
2. Dừng scheduler/consumer để không còn producer mới.
3. Chờ các tác vụ đang xử lý kết thúc trong giới hạn thời gian.
4. Flush batch đang chờ.
5. Đóng writer và client.
6. Kết thúc ApplicationContext.

Nếu các producer được quản lý bằng `SmartLifecycle`, có thể dùng phase để yêu cầu producer dừng trước khi destruction callback của client chạy. Spring gọi `stop()` theo lifecycle phase trước khi hủy singleton beans. Với tác vụ nền tự quản lý thread, cần cung cấp cơ chế stop/join rõ ràng; không để thread tiếp tục dùng client sau khi client đã đóng.

Đối với Spring Boot chạy trong container, cấu hình thời gian chờ shutdown của ứng dụng và thời gian termination grace period của nền tảng phải đủ cho producer dừng và writer flush. Nếu process bị kill cưỡng bức trước khi callback hoàn tất, không có bảo đảm rằng batch còn trong bộ nhớ sẽ được gửi.

## 9. Nhiều InfluxDB client trong một ApplicationContext

Một ứng dụng có thể kết nối nhiều cluster, chẳng hạn telemetry production và database thử nghiệm. Mỗi client phải có tên bean riêng và service phải inject đúng bean qua `@Qualifier`.

~~~java
@Bean(name = "productionInfluxClient", destroyMethod = "close")
InfluxDBClient productionInfluxClient(ProductionInfluxProperties p) {
    return InfluxDBClientFactory.create(
        p.url(), p.token().toCharArray(), p.org(), p.bucket());
}

@Bean(name = "stagingInfluxClient", destroyMethod = "close")
InfluxDBClient stagingInfluxClient(StagingInfluxProperties p) {
    return InfluxDBClientFactory.create(
        p.url(), p.token().toCharArray(), p.org(), p.bucket());
}
~~~

Service chọn đúng client:

~~~java
@Service
public class ProductionMetricsWriter {

    private final WriteApiBlocking writeApi;

    public ProductionMetricsWriter(
            @Qualifier("productionInfluxClient") InfluxDBClient client) {
        this.writeApi = client.getWriteApiBlocking();
    }
}
~~~

Không dùng một static client chung cho nhiều context hoặc nhiều môi trường. Mỗi bean thuộc một ApplicationContext và được đóng theo vòng đời của context sở hữu nó.

Nếu số cluster/tenant thay đổi động theo request, không tạo client vô hạn rồi lưu trong `Map` mà không có eviction. Cần registry có giới hạn, đồng bộ truy cập, chính sách hết hạn và thao tác close khi loại bỏ client.

## 10. Các lỗi quản lý vòng đời thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Tạo client trong mỗi request | Tốn connection/thread và dễ rò tài nguyên | Dùng bean singleton |
| Service tự gọi `client.close()` | Service khác đang dùng chung client bị lỗi | Chỉ owner bean/context đóng client |
| Bọc client được inject trong try-with-resources | Client bị đóng sau một lần gọi | Chỉ dùng try-with-resources với tài nguyên local do phương thức tự tạo |
| Tạo nhiều `WriteApi` | Nhiều thread/buffer, batching kém hiệu quả | Một writer singleton cho mỗi cấu hình ghi |
| Chỉ đóng client 2.x mà không có kế hoạch flush | Batch cuối có thể chưa được gửi theo yêu cầu ứng dụng | Flush có chủ đích trước shutdown |
| Gọi `flush()` nhưng không đóng writer/client | Thread hoặc transport còn tồn tại | Hoàn tất toàn bộ destruction lifecycle |
| Đăng ký hai destroy callback cho cùng writer | Có thể đóng trùng hoặc flush sai thứ tự | Xác định một chủ sở hữu duy nhất |
| Trả query Stream v3 ra ngoài mà không đóng | Giữ tài nguyên Flight/Arrow lâu hơn cần thiết | try-with-resources và materialize kết quả |
| Dùng prototype client | Spring không tự quản lý đầy đủ destruction | Dùng singleton hoặc factory có explicit close |
| Dừng client trước producer | Producer tiếp tục ghi vào client đã đóng | Dừng producer trước, flush sau |
| Nuốt lỗi trong shutdown | Không biết batch cuối có được gửi không | Log lỗi flush và theo dõi kết quả |
| Đóng client trong `@PreDestroy` của mọi service | Nhiều service cùng đóng một tài nguyên | Để Spring quản lý client bean |
| Dùng client 2.x cho InfluxDB 3 | Nhầm package/protocol/query API | Chọn `influxdb3-java` cho InfluxDB 3 |

## 11. Kiểm tra vòng đời trong test

### 11.1. Spring Boot test

Trong `@SpringBootTest`, Spring Test quản lý ApplicationContext và có thể cache context giữa các test. Không gọi `close()` trên client được autowire chỉ để dọn dữ liệu của một test; việc đó có thể làm hỏng các test khác đang dùng chung context.

~~~java
@SpringBootTest
class TemperatureWriterTest {

    @Autowired
    private TemperatureWriter writer;

    @Test
    void writesTemperature() {
        // Gọi service; không tự đóng client singleton ở đây.
    }
}
~~~

Khi context thực sự bị đóng, Spring chạy destruction callback của client bean. Nếu test cần một context độc lập và đóng ngay, hãy tự quản lý context test riêng.

### 11.2. Test resource owner bằng ApplicationContext

Có thể tạo và đóng context tường minh để xác minh destruction callback:

~~~java
try (AnnotationConfigApplicationContext context =
         new AnnotationConfigApplicationContext(InfluxTestConfiguration.class)) {

    TemperatureWriter writer = context.getBean(TemperatureWriter.class);
    writer.write(testPoint);
}
// ApplicationContext.close() chạy destruction callback của singleton beans.
~~~

Không cần kiểm thử bằng cách gọi trực tiếp private close method của implementation InfluxDB. Kiểm tra hành vi qua hợp đồng `AutoCloseable` và lifecycle callback của Spring.

### 11.3. Xác minh flush trong integration test

Với writer bất đồng bộ, kiểm tra rằng:

- Điểm được ghi trước khi context đóng.
- Flush helper được gọi trước khi client bị đóng.
- Write error được ghi nhận.
- Sau khi shutdown hoàn tất, query độc lập thấy dữ liệu thử nghiệm.
- Không còn producer nền cố sử dụng client đã đóng.

Đây là kiểm tra integration; unit test chỉ mock `WriteApi.flush()` có thể xác minh thứ tự lời gọi nhưng không chứng minh server đã lưu point.

## 12. Bài thực hành: cấu hình client 2.x và đóng đúng thứ tự

### 12.1. Kịch bản

Một Spring Boot service ghi metric nhiệt độ vào InfluxDB 2.x. Nhiều controller/service cùng dùng client. Ứng dụng sử dụng `WriteApi` bất đồng bộ để gom batch và phải gửi các point đang chờ trước khi tắt.

### 12.2. Tạo client bean

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxV2Configuration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties p) {
        return InfluxDBClientFactory.create(
            p.url(), p.token().toCharArray(), p.org(), p.bucket());
    }

    @Bean(destroyMethod = "")
    WriteApi influxWriteApi(InfluxDBClient client) {
        return client.makeWriteApi();
    }

    @Bean
    InfluxWriteFlushOnShutdown influxWriteFlushOnShutdown(
            WriteApi influxWriteApi) {
        return new InfluxWriteFlushOnShutdown(influxWriteApi);
    }
}
~~~

### 12.3. Ghi dữ liệu qua service

~~~java
@Service
public class TemperatureService {

    private final WriteApi writeApi;

    public TemperatureService(WriteApi writeApi) {
        this.writeApi = writeApi;
    }

    public void record(String device, double temperature) {
        Point point = Point.measurement("temperature")
            .addTag("device", device)
            .addField("temp_c", temperature);

        writeApi.writePoint(point);
    }
}
~~~

Service không tạo client mới, không đóng writer và không tự gọi flush sau mỗi point. Buffer/batch do writer singleton quản lý.

### 12.4. Đóng ứng dụng

Khi ApplicationContext dừng:

1. Các producer dừng nhận công việc mới.
2. Bean `InfluxWriteFlushOnShutdown` chạy `flush()`.
3. Bean `WriteApi` được xử lý theo ownership của client 2.x; bean đã tắt destroy inference để không đăng ký close trùng.
4. `InfluxDBClient.close()` đóng các tài nguyên con đã đăng ký và transport.
5. Context hoàn tất shutdown.

Sau khi chạy thử, query measurement `temperature` để xác minh batch cuối đã xuất hiện. Nếu flush lỗi, kiểm tra log sự kiện write và log shutdown thay vì mặc định dữ liệu đã được gửi.

## 13. Bài tập và lời giải

### Bài 1 — Có nên tạo client trong service?

Mỗi lần gọi `TemperatureService.record()` đều tạo một `InfluxDBClient` mới rồi đóng ngay. Vấn đề là gì?

**Đáp án:** Tạo transport và tài nguyên liên tục, tăng overhead và không chia sẻ client giữa các service. Hãy tạo client bean singleton và inject qua constructor.

### Bài 2 — Ai đóng client được inject?

Hai service A và B cùng inject một client bean. Service A hoàn tất một request. A có nên gọi `client.close()` không?

**Đáp án:** Không. Client thuộc ApplicationContext; Spring đóng khi context dừng. Nếu A tự đóng, B và các service khác sẽ dùng phải client đã đóng.

### Bài 3 — Spring có tự gọi close không?

Một method `@Bean` trả về implementation của `AutoCloseable` có public `close()`. Có cần luôn viết `@PreDestroy` để đóng không?

**Đáp án:** Không. Spring Java configuration mặc định có thể suy ra public `close()`/`shutdown()` làm destruction callback. Có thể khai báo `@Bean(destroyMethod = "close")` để thể hiện rõ chủ đích.

### Bài 4 — Vì sao WriteApi phải là singleton?

Một ứng dụng tạo `makeWriteApi()` cho mỗi HTTP request. Rủi ro nào xuất hiện?

**Đáp án:** Mỗi writer có thread và buffer riêng; tài nguyên tăng theo request và dữ liệu khó được gom batch hiệu quả. Tạo một writer singleton cho mỗi client/cấu hình ghi.

### Bài 5 — Flush và close khác nhau thế nào?

Trước khi shutdown InfluxDB 2.x, tại sao cần gọi `WriteApi.flush()`?

**Đáp án:** `flush()` buộc gửi write còn trong buffer. `close()` đóng thread ghi batch. Hai phương thức có mục đích riêng; flush rõ ràng trước khi đóng giúp chủ động xử lý batch cuối.

### Bài 6 — Tại sao không cho Spring đóng WriteApi hai lần?

`WriteApi` vừa là bean có destroy method close, vừa là tài nguyên con do client đóng. Có thể phát sinh vấn đề gì?

**Đáp án:** Hai chủ sở hữu cùng đóng một tài nguyên và thứ tự flush/close khó kiểm soát. Chọn một owner. Với client 2.x hiện hành có quản lý tài nguyên con, có thể để client đóng writer và chỉ dùng bean phụ thuộc để flush trước.

### Bài 7 — Query InfluxDB 3 trả về Stream

Repository trả `client.queryRows(sql)` cho controller và controller không đóng stream. Hậu quả?

**Đáp án:** Query stream có thể giữ tài nguyên Flight/Arrow sau khi logic đọc kết thúc. Dùng try-with-resources tại nơi tiêu thụ hoặc thiết kế abstraction đóng rõ ràng.

### Bài 8 — Prototype client

Một client được khai báo `@Scope("prototype")`. Có thể dựa vào Spring để tự đóng mọi instance sau khi service sử dụng không?

**Đáp án:** Không. Prototype không được container quản lý destruction đầy đủ sau khi bàn giao. Dùng singleton hoặc factory/registry có explicit close.

### Bài 9 — Producer còn chạy khi client bị đóng

`@Scheduled` job tiếp tục ghi trong khi client đã bị đóng. Cần sửa thứ tự shutdown thế nào?

**Đáp án:** Dừng scheduler/consumer trước, chờ công việc đang chạy hoàn tất, flush writer, rồi mới đóng client. Có thể dùng lifecycle phase để điều phối.

### Bài 10 — Test đóng client autowired

Một test gọi `client.close()` trong `@AfterEach` nhưng Spring Test cache context. Test tiếp theo thất bại khi dùng client. Vì sao?

**Đáp án:** Client là singleton dùng chung trong context được cache. Test đã đóng tài nguyên trước khi context bị hủy. Để Spring đóng context/client hoặc dùng context riêng cho test cần vòng đời độc lập.

### Câu hỏi tự kiểm tra

1. **Scope mặc định của `@Bean` là gì?** Singleton trong một ApplicationContext.
2. **Vì sao InfluxDB client phù hợp làm singleton?** Có thể chia sẻ giữa service và quản lý một bộ transport/tài nguyên dùng chung.
3. **Spring suy ra destroy method nào?** Public no-arg `close()` hoặc `shutdown()` trên bean phù hợp.
4. **`@PreDestroy` dùng để làm gì?** Chạy công việc dọn dẹp tùy chỉnh trước khi bean bị hủy.
5. **Prototype bean có được Spring tự quản lý destruction đầy đủ không?** Không.
6. **InfluxDB 2 `InfluxDBClient` có implement AutoCloseable không?** Có.
7. **WriteApi 2.x là đồng bộ hay bất đồng bộ?** Bất đồng bộ, có background thread và buffer.
8. **`WriteApi.flush()` làm gì?** Buộc gửi các write còn trong buffer.
9. **`WriteApi.close()` làm gì?** Đóng thread ghi batch bất đồng bộ.
10. **Vì sao WriteApi nên là singleton?** Tài liệu client yêu cầu không tạo instance mới cho mỗi lần ghi.
11. **`WriteApiBlocking` có batching nền như WriteApi không?** Không; nó gửi đồng bộ và chặn thread gọi.
12. **InfluxDB 3 `InfluxDBClient` có AutoCloseable không?** Có.
13. **Stream từ query v3 phải đóng thế nào?** Dùng try-with-resources.
14. **Service có nên đóng client được inject không?** Không; client thuộc owner bean/ApplicationContext.
15. **Vì sao flush cần chạy trước close?** Để gửi dữ liệu còn trong buffer trước khi writer/client dừng.
16. **Nên dừng producer hay client trước?** Dừng producer trước.
17. **Có nên trả Stream v3 đang mở qua nhiều tầng không?** Chỉ khi có hợp đồng đóng rõ; thông thường nên tiêu thụ và đóng trong repository.
18. **Client v1.x có flush không?** Có; khi batching được bật, flush gửi các point đang chờ.
19. **Tại sao cần Qualifier khi có nhiều client?** Để inject đúng cluster/connection và giữ ownership rõ ràng.
20. **`@Bean(destroyMethod = "")` có ý nghĩa gì?** Tắt suy luận destroy method cho bean đó; chỉ dùng khi một owner khác thực sự chịu trách nhiệm đóng tài nguyên.

## 14. Tài liệu tham khảo chính thức

- [Spring Framework — Customizing the Nature of a Bean](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html).
- [Spring Framework — Using the @Bean Annotation](https://docs.spring.io/spring/reference/7.0/core/beans/java/bean-annotation.html).
- [Spring Framework — @Bean API and destroyMethod](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/annotation/Bean.html).
- [InfluxDB 2.x Java client — InfluxDBClient API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClient.html).
- [InfluxDB 2.x Java client — WriteApi API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html).
- [InfluxDB 2.x Java client — WriteApiBlocking API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html).
- [InfluxDB 2.x Java client — Changelog](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md).
- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
- [InfluxDB 3 Java client — InfluxDBClient API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html).
- [InfluxDB 1.x Java client — Repository and manual](https://github.com/influxdata/influxdb-java).
- [InfluxDB 1.x Java client — InfluxDB interface](https://github.com/influxdata/influxdb-java/blob/master/src/main/java/org/influxdb/InfluxDB.java).

**Ghi nhớ:** Spring nên sở hữu InfluxDB client qua bean singleton. Service chỉ sử dụng client được inject; ApplicationContext chịu trách nhiệm đóng client. Với InfluxDB 2.x, writer bất đồng bộ cần được dùng như singleton và flush có chủ đích trước shutdown; với InfluxDB 3.x, đóng từng query Stream ngay sau khi tiêu thụ; với client 1.x, flush khi batching được bật rồi đóng client. Xác định một chủ sở hữu cho mỗi tài nguyên và dừng producer trước khi đóng transport.
