# Thiết kế truy vấn theo khoảng thời gian và giới hạn khối lượng kết quả

> **Chương:** Tích hợp Spring Boot. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này hướng dẫn thiết kế lớp truy vấn InfluxDB trong ứng dụng Spring Boot sao cho mọi request có khoảng thời gian hữu hạn, bộ lọc phù hợp và giới hạn số dòng trả về. Ví dụ chính sử dụng Java client 2.x với Flux; phần cuối so sánh InfluxQL của 1.x và SQL/InfluxQL của InfluxDB 3 để tránh dùng nhầm API và ngôn ngữ truy vấn.

Một endpoint như `/api/telemetry?from=...&to=...` có thể trở thành truy vấn tốn kém nếu người gọi được phép chọn khoảng thời gian nhiều năm, nhiều thiết bị và mọi field. Giới hạn `LIMIT 500` ở cuối query không tự làm cho phần quét dữ liệu rẻ: ứng dụng vẫn cần giới hạn thời gian, lọc measurement/tag/field sớm, chỉ chọn cột cần thiết và chọn cách trả kết quả phù hợp. Cần hiểu thêm rằng `limit()` trong Flux áp dụng trên từng input table; nếu dữ liệu được chia thành nhiều series, một giới hạn 500 có thể trả nhiều hơn 500 dòng tổng cộng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tổ chức `InfluxDBClient` và `QueryApi` thành Spring beans có vòng đời rõ ràng.
2. Nhận và kiểm tra `from`, `to`, sensor ID và `limit` từ HTTP request.
3. Viết Flux query với `range()` hữu hạn, filter sớm và chỉ giữ cột cần thiết.
4. Phân biệt giới hạn theo từng Flux table với giới hạn toàn bộ kết quả.
5. Sắp xếp trước khi limit và chọn chiến lược phân trang ổn định.
6. Dùng `aggregateWindow()` để giảm độ phân giải cho dashboard dài hạn.
7. Chọn giữa truy vấn đồng bộ có giới hạn và API streaming khi kết quả lớn.
8. Tránh ghép dữ liệu người dùng vào query theo cách tạo lỗ hổng injection.
9. Phân biệt Java client 2.x/Flux với InfluxQL 1.x và SQL/InfluxQL của InfluxDB 3.

## 2. Kiến trúc truy vấn trong Spring Boot

### 2.1. Phân chia trách nhiệm

Một luồng truy vấn điển hình:

~~~text
HTTP request
    |
    v
Controller
    |  parse from/to, sensorId, pageSize
    v
Validation
    |  check range, maximum lookback, allowed page size
    v
Query service
    |  build Flux/SQL with bounded time range
    v
QueryApi / InfluxDB 3 client
    |  execute and map rows
    v
DTO response
~~~

Controller nhận tham số và trả HTTP response. Service chịu trách nhiệm kiểm tra điều kiện nghiệp vụ và xây dựng query. Client được tạo một lần trong Spring context và tái sử dụng; không tạo một `InfluxDBClient` mới cho mỗi request. Kết quả được chuyển thành DTO để không làm lộ trực tiếp cấu trúc `FluxRecord` hoặc schema nội bộ của InfluxDB ra API.

### 2.2. Chọn client theo phiên bản server

| Server | Client Java | Query language | API truy vấn |
| --- | --- | --- | --- |
| InfluxDB 1.x | Java client v1 hoặc HTTP API | InfluxQL | Query API v1 |
| InfluxDB 2.x / Cloud TSM | `influxdb-client-java` | Flux; InfluxQL qua compatibility API | `QueryApi` |
| InfluxDB 3 Core/Enterprise | `influxdb3-java` | SQL hoặc InfluxQL | `InfluxDBClient.query()` qua Flight |

Java client `influxdb-client-java` là thư viện JVM cho InfluxDB 2.x và Flux. InfluxDB 3 dùng thư viện `influxdb3-java` riêng; endpoint `/api/v2/query` và công cụ Flux của v2 không truy vấn được InfluxDB 3 Core. Không chỉ thay URL server mà giữ nguyên `QueryApi`/Flux khi chuyển từ 2.x sang 3.x.

### 2.3. Dependency cho ví dụ 2.x

Ví dụ dùng Java client 2.x phiên bản 8.0.0:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Client 8.x yêu cầu Java 17 trở lên. Nếu dự án đang dùng JDK thấp hơn, kiểm tra nhánh client tương thích trước khi nâng dependency. Ví dụ Spring Boot bên dưới dùng Java 17 và cơ chế cấu hình bằng `@ConfigurationProperties`.

## 3. Nhận và kiểm tra khoảng thời gian từ HTTP request

### 3.1. Dùng Instant thay cho chuỗi thời gian tùy ý

API nên nhận timestamp ISO-8601 có múi giờ, ví dụ:

~~~http
GET /api/telemetry/temperature?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&sensorId=aq-17&limit=200
~~~

Dùng `Instant` trong Java để chuẩn hóa thời điểm thành UTC. Tránh nhận chuỗi thời gian tự do rồi nối trực tiếp vào Flux hoặc SQL. Nếu client gửi `2026-12-01T07:00:00+07:00`, `Instant` chuyển nó thành cùng một thời điểm UTC là `2026-12-01T00:00:00Z`.

### 3.2. Các điều kiện validation cần có

Một endpoint đọc telemetry nên kiểm tra ít nhất:

| Tham số | Quy tắc |
| --- | --- |
| `from` | Bắt buộc, parse được thành `Instant` |
| `to` | Bắt buộc, parse được và lớn hơn `from` |
| Khoảng thời gian | Không vượt giới hạn lookback của endpoint, ví dụ 7 ngày |
| `sensorId` | Đúng định dạng ID mà hệ thống cho phép |
| `limit` | Nằm trong khoảng 1–500; không cho client yêu cầu không giới hạn |
| Field/measurement | Chọn từ danh sách cho phép trong ứng dụng, không nhận tên cột tùy ý |

Giới hạn 7 ngày và 500 dòng chỉ là chính sách minh họa. Endpoint phục vụ chart có thể cho phép khoảng dài hơn nếu truy vấn dữ liệu đã downsample; endpoint debug raw nên có lookback ngắn hơn. Chọn giới hạn theo cadence ingest, cardinality, latency mục tiêu và dung lượng response.

### 3.3. Dùng khoảng nửa mở

Nên định nghĩa time range là:

\[
[from,\ to)
\]

Tức `from` được bao gồm và `to` bị loại trừ. Flux `range()` có semantics này. Hai request liền kề `[10:00, 11:00)` và `[11:00, 12:00)` không đếm cùng một point ở mốc 11:00.

Không dùng `to` inclusive ở controller nhưng exclusive ở query hoặc ngược lại. Quy ước nhất quán giúp phân trang, export và đối chiếu dữ liệu không bị lặp/mất point ở biên.

## 4. Cấu hình InfluxDB client thành Spring beans

### 4.1. application.yml

Không ghi token thật vào file cấu hình được commit. Đưa thông tin kết nối qua environment variable hoặc secret store:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL}
    token: ${INFLUX_TOKEN}
    org: ${INFLUX_ORG}
    bucket: ${INFLUX_BUCKET}
~~~

### 4.2. Properties record

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    String url,
    String token,
    String org,
    String bucket
) {}
~~~

Với Spring Boot 3 và Java 17, record có constructor duy nhất có thể được bind từ external configuration. Trong ứng dụng thật, nên thêm validation cho URL, organization, bucket và token ở lúc khởi động để lỗi cấu hình được phát hiện sớm.

### 4.3. Khởi tạo client một lần

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }

    @Bean
    QueryApi influxQueryApi(InfluxDBClient client) {
        return client.getQueryApi();
    }
}
~~~

Spring quản lý client như singleton bean và gọi `close()` khi context dừng. `QueryApi` được lấy từ client và dùng lại trong service. Không log token, không tạo client cho từng request và không đóng client sau mỗi truy vấn.

## 5. Viết Flux query có time range hữu hạn

### 5.1. range() phải xuất hiện ngay sau from()

Flux yêu cầu time range cho truy vấn dữ liệu time-series. Ví dụ:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-02T00:00:00Z
    )
~~~

`start` được bao gồm; `stop` bị loại trừ. Có thể dùng thời gian tương đối như `start: -6h`, nhưng API báo cáo hoặc export nên thường nhận `from` và `to` rõ ràng để lần chạy có thể tái hiện.

Không dùng truy vấn `from(bucket: "telemetry")` không có `range()` cho endpoint web. Truy vấn không giới hạn có thể đọc lượng dữ liệu lớn và bị từ chối hoặc tiêu tốn tài nguyên đáng kể.

### 5.2. Filter measurement, field và tag sớm

Ví dụ chỉ lấy nhiệt độ của một cảm biến:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
~~~

Filter theo measurement, field và tag giúp thu hẹp tập dữ liệu trước các bước sort, group hoặc aggregate. Không lấy mọi measurement/field rồi mới lọc trong Java sau khi đã tải dữ liệu về ứng dụng.

### 5.3. Chỉ trả cột cần dùng

Nếu DTO chỉ cần timestamp, sensor ID và giá trị đo, dùng `keep()`:

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
~~~

Giảm số cột làm response nhẹ hơn và đơn giản hóa mapping. Tránh `keep()` trước khi dùng xong các cột cần cho filter/group/sort.

### 5.4. Tạo query có giới hạn dòng

Ví dụ lấy 200 điểm mới nhất:

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 200)
~~~

Luôn `sort()` trước `limit()` khi endpoint yêu cầu “mới nhất” hoặc “cũ nhất”. `limit()` lấy các dòng đầu tiên của thứ tự hiện tại; nếu chưa sắp xếp, không nên giả định chúng là các point mới nhất.

## 6. Hiểu đúng limit theo từng Flux table

### 6.1. Vì sao limit(200) có thể trả hơn 200 dòng?

Flux tổ chức kết quả thành nhiều table theo group key. Hàm `limit(n: 200)` trả tối đa 200 dòng từ **mỗi input table**, không phải mặc định 200 dòng cho toàn bộ stream.

Ví dụ dữ liệu được chia thành 20 table theo `host` hoặc tag set. Nếu mỗi table trả 200 dòng, tổng kết quả có thể lên đến 4.000 dòng. Đây là lỗi thường gặp khi ứng dụng Spring Boot đưa trực tiếp `limit(n: pageSize)` vào query rồi cho rằng đó là hard cap của HTTP response.

### 6.2. Giới hạn theo từng series/table

Nếu endpoint trả dữ liệu riêng cho từng sensor và yêu cầu tối đa 100 điểm mỗi sensor, giữ group key theo sensor rồi dùng limit:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: ["sensor_id"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 100)
~~~

Kết quả tối đa 100 dòng trong mỗi table `sensor_id`. Nếu có 50 sensor, tổng có thể lên tới 5.000 dòng. Vì vậy, endpoint cần giới hạn cả số sensor được chọn hoặc số table được phép trả về.

### 6.3. Giới hạn toàn bộ stream

Nếu endpoint yêu cầu tối đa 200 dòng trên toàn bộ sensor, có thể gộp table trước, sắp xếp lại rồi limit:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
    |> group()
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 200)
~~~

`group()` không có danh sách cột sẽ gộp các table thành một table; `sort()` phải chạy sau `group()` vì group không đảm bảo thứ tự. Sau đó `limit(n: 200)` áp dụng trên table hợp nhất và tạo hard cap theo dòng cho kết quả query này.

Đổi lại, gộp và sort toàn bộ các series có thể tốn bộ nhớ và CPU. Chỉ dùng khi thật sự cần thứ tự toàn cục. Nếu người dùng chỉ xem một sensor, filter sensor đó và giữ truy vấn hẹp thường hiệu quả hơn.

### 6.4. Offset của limit cũng áp dụng theo table

Flux hỗ trợ:

~~~flux
|> limit(n: 100, offset: 200)
~~~

`offset` bỏ qua 200 dòng trước khi lấy 100 dòng trong từng input table. Nếu có nhiều table, đây không phải offset toàn cục. Với kết quả lớn, tránh phân trang sâu bằng offset vì dữ liệu mới có thể xuất hiện giữa các lần gọi, khiến trang sau lặp hoặc bỏ sót điểm.

## 7. Phân trang ổn định cho API

### 7.1. Dùng cursor theo timestamp khi truy vấn một series

Với endpoint đã filter về một `sensor_id` và một field, có thể dùng cursor là timestamp cuối trang trước. Trang đầu truy vấn `[from, to)`; nếu điểm cuối trang có thời điểm `2026-12-01T10:15:00Z`, trang sau dùng `stop` bằng timestamp đó:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-01T10:15:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 100)
~~~

Vì `stop` là exclusive, point tại timestamp cursor không xuất hiện lại. Trang kế tiếp tiếp tục lùi về quá khứ trong cùng khoảng `from` ban đầu. Cách này phù hợp khi mỗi series có tối đa một point cho field tại một timestamp.

### 7.2. Khi có nhiều series cùng timestamp

Nếu truy vấn nhiều sensor, nhiều host hoặc nhiều field, timestamp đơn lẻ có thể không đủ làm cursor vì nhiều point có thể cùng `_time`. Cursor cần thêm các dimension ổn định để xác định thứ tự duy nhất, ví dụ `(time, sensor_id)` hoặc một khóa nghiệp vụ khác.

Không tạo cursor chỉ từ `_time` rồi dùng cho một kết quả toàn cục có nhiều series trùng timestamp; trang sau có thể bỏ sót các point có cùng thời gian với điểm cuối trang trước. Trong trường hợp khó tạo cursor ổn định, giới hạn endpoint theo một series, hoặc dùng SQL/keyset query có điều kiện so sánh tuple phù hợp.

### 7.3. Offset pagination và dữ liệu đang tăng

Giả sử trang đầu lấy 100 dòng mới nhất. Trước khi gọi trang thứ hai bằng offset 100, có thêm 10 point mới được ingest. Thứ tự kết quả thay đổi, nên offset 100 có thể trả một phần point đã có ở trang đầu. Cursor theo mốc thời gian và giữ nguyên `from`/`to` của phiên truy vấn giúp hạn chế hiện tượng này.

Với export dài, tạo một khoảng snapshot cố định ở lần bắt đầu và lưu `from`, `to`, filter, cursor cùng trạng thái export. Không để mỗi trang tự thay `to = now()` vì tập dữ liệu sẽ trôi trong khi người dùng đang tải.

## 8. Giảm số dòng bằng aggregateWindow()

### 8.1. Raw points hay dữ liệu tổng hợp?

Dashboard một ngày với dữ liệu mỗi giây có thể cần 86.400 điểm cho một sensor. Nếu mục tiêu chỉ là xem xu hướng, trả 1 điểm mỗi phút (1.440 dòng) hoặc mỗi 5 phút (288 dòng) thường phù hợp hơn.

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 300)
~~~

`aggregateWindow()` gom các mẫu theo cửa sổ 5 phút trước khi trả dữ liệu. Với biểu đồ, `mean`, `min`, `max`, `last` hoặc `count` đáp ứng các câu hỏi khác nhau; chọn hàm theo ý nghĩa metric, không mặc định mọi dữ liệu đều dùng mean.

### 8.2. Chọn khoảng tổng hợp theo độ rộng truy vấn

| Khoảng truy vấn | Độ phân giải gợi ý | Mục tiêu |
| --- | --- | --- |
| 15 phút | Raw hoặc 10–30 giây | Xem spike và debug |
| 6 giờ | 1 phút | Theo dõi vận hành trong ca |
| 24 giờ | 5 phút | Dashboard ngày |
| 7 ngày | 15 phút hoặc 1 giờ | Xu hướng tuần |
| 30–90 ngày | 1 giờ hoặc 1 ngày | Báo cáo và phân tích xu hướng |

Đây là ví dụ thiết kế, không phải quy tắc cố định. Cần xét cadence nguồn, tần suất spike, yêu cầu alert và độ phân giải cần hiển thị. Nếu downsample quá mạnh, spike ngắn có thể biến mất; có thể giữ thêm `max`/`min` bên cạnh `mean`.

### 8.3. Cửa sổ rỗng và missing data

`createEmpty: false` bỏ các cửa sổ không có point. Điều đó có nghĩa “không có mẫu” chứ không có nghĩa giá trị bằng 0. Nếu dashboard cần phân biệt sensor ngừng gửi với sensor đo giá trị 0, hãy trả `count` hoặc freshness metadata và xử lý missing-data riêng.

## 9. Tích hợp QueryApi vào service Spring Boot

### 9.1. DTO kết quả

~~~java
import java.time.Instant;

public record TemperatureSample(
    Instant time,
    String sensorId,
    double value
) {}
~~~

DTO chỉ chứa những trường mà API cần. Không trả toàn bộ map metadata hoặc các field không dùng từ `FluxRecord`.

### 9.2. Service với hard cap và time range

Ví dụ sau:
- Chỉ cho phép truy vấn tối đa 7 ngày.
- Giới hạn page size từ 1 đến 500.
- Chỉ cho phép sensor ID theo định dạng đã định.
- Dùng `range()` với `start` và `stop` rõ ràng.
- Gộp table và sort để bảo đảm giới hạn toàn bộ kết quả.

~~~java
import com.influxdb.client.QueryApi;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

@Service
public class TemperatureQueryService {

    private static final Duration MAX_RANGE = Duration.ofDays(7);
    private static final int MAX_LIMIT = 500;
    private static final Pattern SENSOR_ID =
        Pattern.compile("[A-Za-z0-9._:-]{1,64}");

    private final QueryApi queryApi;
    private final InfluxProperties properties;

    public TemperatureQueryService(
        QueryApi queryApi,
        InfluxProperties properties
    ) {
        this.queryApi = queryApi;
        this.properties = properties;
    }

    public List<TemperatureSample> find(
        Instant from,
        Instant to,
        String sensorId,
        int limit
    ) {
        validate(from, to, sensorId, limit);

        String flux = """
            from(bucket: %s)
                |> range(
                    start: time(v: %s),
                    stop: time(v: %s)
                )
                |> filter(fn: (r) =>
                    r._measurement == "temperature" and
                    r._field == "value" and
                    r.sensor_id == %s
                )
                |> keep(columns: ["_time", "_value", "sensor_id"])
                |> group()
                |> sort(columns: ["_time"], desc: true)
                |> limit(n: %d)
            """.formatted(
                fluxString(properties.bucket()),
                fluxString(DateTimeFormatter.ISO_INSTANT.format(from)),
                fluxString(DateTimeFormatter.ISO_INSTANT.format(to)),
                fluxString(sensorId),
                limit
            );

        List<FluxTable> tables = queryApi.query(flux, properties.org());
        List<TemperatureSample> result = new ArrayList<>();

        for (FluxTable table : tables) {
            for (FluxRecord record : table.getRecords()) {
                Object rawValue = record.getValueByKey("_value");
                Object rawSensor = record.getValueByKey("sensor_id");
                Instant time = record.getTime();

                if (time != null &&
                    rawValue instanceof Number number &&
                    rawSensor instanceof String id) {
                    result.add(new TemperatureSample(
                        time,
                        id,
                        number.doubleValue()
                    ));
                }
            }
        }

        return List.copyOf(result);
    }

    private static void validate(
        Instant from,
        Instant to,
        String sensorId,
        int limit
    ) {
        if (from == null || to == null || !from.isBefore(to)) {
            throw new IllegalArgumentException(
                "from phải nhỏ hơn to"
            );
        }

        if (Duration.between(from, to).compareTo(MAX_RANGE) > 0) {
            throw new IllegalArgumentException(
                "Khoảng truy vấn vượt quá 7 ngày"
            );
        }

        if (sensorId == null || !SENSOR_ID.matcher(sensorId).matches()) {
            throw new IllegalArgumentException("sensorId không hợp lệ");
        }

        if (limit < 1 || limit > MAX_LIMIT) {
            throw new IllegalArgumentException(
                "limit phải nằm trong khoảng 1..500"
            );
        }
    }

    private static String fluxString(String value) {
        return "\"" +
            value.replace("\\", "\\\\")
                 .replace("\"", "\\\"") +
            "\"";
    }
}
~~~

Ví dụ dùng `QueryApi.query()` đồng bộ để nhận `List<FluxTable>`. Phù hợp với endpoint có hard cap nhỏ như 500 dòng. `fluxString()` escape chuỗi Flux; `sensorId` còn được kiểm tra theo allowlist ký tự trước khi đưa vào query. Bucket lấy từ cấu hình, không lấy tên bucket tùy ý từ request.

Trong ứng dụng thật, ánh xạ lỗi validation thành HTTP 400 bằng `@ControllerAdvice`. Lỗi timeout, authorization hoặc query syntax cần được phân biệt với lỗi input; không trả token, query có bí mật hoặc stack trace nội bộ cho client HTTP.

### 9.3. Controller nhận tham số ISO-8601

~~~java
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.time.Instant;
import java.util.List;

@RestController
public class TemperatureController {

    private final TemperatureQueryService service;

    public TemperatureController(TemperatureQueryService service) {
        this.service = service;
    }

    @GetMapping("/api/telemetry/temperature")
    public List<TemperatureSample> get(
        @RequestParam
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
        Instant from,

        @RequestParam
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
        Instant to,

        @RequestParam String sensorId,

        @RequestParam(defaultValue = "200") int limit
    ) {
        return service.find(from, to, sensorId, limit);
    }
}
~~~

Endpoint không nhận `measurement`, `_field`, tên bucket hoặc biểu thức Flux từ người gọi. Nếu cần cho phép chọn metric, map một enum/ID API sang measurement và field cố định trong server.

## 10. Query parameters và chống injection

### 10.1. Không nối trực tiếp input chưa kiểm tra

Ví dụ nguy hiểm:

~~~java
String flux = "from(bucket: \"" + bucketFromRequest + "\")"
    + " |> filter(fn: (r) => r.sensor_id == \"" + sensorId + "\")";
~~~

Nếu `sensorId` chứa dấu nháy hoặc cú pháp Flux, chuỗi query có thể bị thay đổi ngoài ý muốn. Không dùng tên measurement, field, bucket hoặc đoạn query tùy ý từ request. Dùng kiểu dữ liệu đã parse, validation theo allowlist và escape theo đúng ngôn ngữ truy vấn.

### 10.2. Flux parameterized query trên InfluxDB Cloud

Java client có overload `QueryApi.query(query, org, params)` cho parameterized Flux query. Tuy nhiên, tài liệu API hiện hành ghi nhận query parameters chỉ được hỗ trợ trên InfluxDB Cloud; không mặc định áp dụng overload này cho mọi bản InfluxDB OSS 2.x.

Ví dụ về cấu trúc query có parameter:

~~~java
String flux = """
    from(bucket: params.bucket)
        |> range(
            start: time(v: params.start),
            stop: time(v: params.stop)
        )
        |> filter(fn: (r) => r.sensor_id == params.sensor)
        |> limit(n: params.maxRows)
    """;

Map<String, Object> params = Map.of(
    "bucket", properties.bucket(),
    "start", from.toString(),
    "stop", to.toString(),
    "sensor", sensorId,
    "maxRows", limit
);

List<FluxTable> tables = queryApi.query(
    flux,
    properties.org(),
    params
);
~~~

Dùng overload này khi deployment là InfluxDB Cloud có hỗ trợ parameterized Flux và các kiểu tham số được hỗ trợ (int, float và string). Với OSS 2.x, kiểm tra khả năng của phiên bản thực tế; nếu không hỗ trợ, giữ query template cố định, xác thực và escape các literal do ứng dụng tạo.

## 11. Streaming khi kết quả lớn

### 11.1. Không materialize response lớn thành List

`QueryApi.query()` đồng bộ trả toàn bộ kết quả thành `List<FluxTable>`. Javadoc của Java client nói rõ cách này không dành cho query có kết quả lớn. Với export hoặc xử lý nhiều dòng, dùng overload streaming:

~~~java
queryApi.query(
    flux,
    properties.org(),
    (cancellable, record) -> {
        // Chuyển record sang DTO và ghi vào sink/batch có giới hạn.
        // Có thể gọi cancellable.cancel() khi consumer không cần đọc tiếp.
    },
    error -> {
        // Ghi nhận lỗi và truyền lỗi tới luồng xử lý HTTP.
    },
    () -> {
        // Hoàn tất luồng khi server gửi xong kết quả.
    }
);
~~~

Callback nhận từng `FluxRecord`, có thể hủy query thông qua `Cancellable`. Trong Spring MVC, cần nối callback với cơ chế async response; trong WebFlux, nối với publisher/sink có backpressure và xử lý lỗi. Không gọi API bất đồng bộ rồi trả HTTP response ngay khi query còn đang chạy.

### 11.2. Giới hạn ở cả database và ứng dụng

Một pipeline an toàn có nhiều lớp giới hạn:

1. **Time range:** giới hạn số giờ/ngày được truy vấn.
2. **Predicate:** filter measurement, field và tag.
3. **Aggregation:** giảm số dòng trước khi trả chart dài hạn.
4. **Database query limit:** `limit()` hoặc `LIMIT`.
5. **Application hard cap:** kiểm tra số dòng và dung lượng DTO tối đa.
6. **Streaming/backpressure:** tránh giữ toàn bộ kết quả lớn trong heap.
7. **HTTP response policy:** giới hạn kích thước response, timeout và số request đồng thời.

`LIMIT` chỉ là một lớp bảo vệ. Nếu query phải sort hàng triệu điểm rồi mới limit 100, chi phí đọc và sort vẫn có thể lớn. Đưa range và filter phù hợp lên đầu pipeline, giảm độ phân giải khi nghiệp vụ cho phép.

## 12. Khác biệt InfluxQL 1.x và SQL trong InfluxDB 3

### 12.1. InfluxDB 1.x: InfluxQL

Ví dụ query một sensor trong một khoảng thời gian:

~~~sql
SELECT "value", "sensor_id"
FROM "telemetry"."autogen"."temperature"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
  AND "sensor_id" = 'aq-17'
ORDER BY time DESC
LIMIT 200
~~~

`LIMIT` giới hạn số point trả về; `SLIMIT` giới hạn số series. Khi query measurement có nhiều series, đừng mặc định rằng `LIMIT 200` là hard cap tổng số dòng của HTTP response. Kiểm tra semantics theo series và dùng `SLIMIT`/filter tag để giới hạn số series.

### 12.2. InfluxDB 3 Core: SQL và Java client v3

InfluxDB 3 Core hỗ trợ SQL và InfluxQL; Flux không được hỗ trợ. SQL dùng `WHERE` để giới hạn thời gian và `LIMIT` để giới hạn tổng số row của result set:

~~~sql
SELECT time, sensor_id, value
FROM temperature
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
  AND sensor_id = 'aq-17'
ORDER BY time DESC
LIMIT 200
~~~

Java client v3 trả kết quả query dưới dạng `Stream<Object[]>`, có thể xử lý theo từng row:

~~~java
import com.influxdb.v3.client.InfluxDBClient;

import java.util.stream.Stream;

char[] token = System.getenv("INFLUX_TOKEN").toCharArray();

try (InfluxDBClient client =
         InfluxDBClient.getInstance(url, token, database);
     Stream<Object[]> rows = client.query(sql)) {

    rows.forEach(row -> {
        // Map cột theo thứ tự SELECT: time, sensor_id, value.
        // Chuyển từng row sang DTO hoặc ghi vào output stream.
    });
}
~~~

Trong ứng dụng Spring Boot, client v3 cũng nên được quản lý như singleton bean và đóng khi context dừng. Đừng dùng `influxdb-client-java`/Flux `QueryApi` để truy vấn InfluxDB 3 Core.

InfluxDB 3 Core hiện giới hạn time range truy vấn khoảng 72 giờ để bảo đảm hiệu năng. Với export lịch sử dài hơn, chia thành các khoảng nhỏ không vượt giới hạn của Core, xử lý từng batch và lưu checkpoint. Đây là giới hạn được tài liệu nêu cho Core; kiểm tra release và edition thực tế trước khi áp dụng cho Enterprise hoặc dịch vụ Cloud.

### 12.3. Bảng so sánh giới hạn

| Phiên bản | Ngôn ngữ | Giới hạn dòng | Ghi chú |
| --- | --- | --- | --- |
| 1.x | InfluxQL | `LIMIT` và `SLIMIT` | Chú ý số series và semantics per-series |
| 2.x | Flux | `limit(n:)` theo input table | Gộp table nếu cần hard cap toàn stream |
| 2.x compatibility | InfluxQL | `LIMIT`/`SLIMIT` | Query bucket qua DBRP mapping |
| 3 Core | SQL | `LIMIT N` trên result set | Query time range hiện khoảng 72 giờ |
| 3 Core | InfluxQL | `LIMIT` theo group, `SLIMIT` theo series | Không dùng Flux |

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Endpoint trả quá nhiều dòng dù có `limit(200)` | Flux có nhiều input table, limit áp dụng từng table | Filter về một series hoặc `group()` rồi sort/limit toàn cục |
| Kết quả không phải các điểm mới nhất | Limit chạy trước sort hoặc chưa sort | Sắp xếp theo `_time` giảm dần trước limit |
| Query chậm dù chỉ trả 100 dòng | Range quá rộng, filter muộn, sort tập dữ liệu lớn | Giới hạn time range và filter measurement/tag/field sớm |
| Trang 2 bị lặp hoặc mất point | Dùng offset khi dữ liệu mới liên tục ingest | Dùng time cursor và cố định khoảng truy vấn |
| Trang sau bỏ sót point trùng timestamp | Cursor chỉ dùng time nhưng có nhiều series | Dùng cursor tổng hợp time + series key hoặc giới hạn một series |
| Query Flux bị từ chối | Thiếu `range()` hoặc range quá lớn | Luôn dùng time range hữu hạn và kiểm tra giới hạn endpoint |
| Heap Spring Boot tăng cao | `query()` đồng bộ materialize kết quả lớn thành List | Giảm limit hoặc chuyển sang callback streaming |
| Query bị injection | Ghép tag/bucket/field từ request trực tiếp | Parameterized query khi được hỗ trợ; nếu không, validate và escape literal |
| Dashboard có khoảng trống | Aggregate bỏ cửa sổ rỗng | Trả count/freshness và phân biệt missing với zero |
| API trả nhiều cột thừa | Query dùng `*` và không project | Dùng `keep()` trong Flux hoặc chọn cột cụ thể trong SQL |
| Chuyển sang InfluxDB 3 nhưng Flux lỗi | InfluxDB 3 Core không hỗ trợ Flux | Dùng `influxdb3-java` với SQL/InfluxQL |
| Export lịch sử InfluxDB 3 Core lỗi hoặc quá nặng | Khoảng query vượt giới hạn Core | Chia batch theo time range khoảng 72 giờ hoặc nhỏ hơn |

## 14. Bài lab: xây endpoint đọc nhiệt độ có hard cap

### 14.1. Yêu cầu

Xây endpoint:

~~~http
GET /api/telemetry/temperature?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&sensorId=aq-17&limit=200
~~~

Điều kiện:
- `from` và `to` bắt buộc.
- `from` nhỏ hơn `to`.
- Khoảng truy vấn không quá 7 ngày.
- Sensor ID theo allowlist.
- Limit mặc định 200, tối đa 500.
- Chỉ trả `time`, `sensorId`, `value`.
- Kết quả theo thời gian giảm dần.
- Toàn bộ response không vượt hard cap.

### 14.2. Các bước thực hiện

1. Thêm Java client 2.x dependency phù hợp JDK.
2. Tạo `InfluxProperties` và cấu hình environment variables.
3. Tạo singleton `InfluxDBClient` và bean `QueryApi`.
4. Viết `TemperatureQueryService` với validation.
5. Dùng `range()` với hai mốc tuyệt đối.
6. Filter measurement, field và `sensor_id`.
7. Dùng `keep()` để giữ ba cột.
8. Gộp table, sort theo `_time` giảm dần và limit.
9. Map `FluxRecord` thành DTO.
10. Tạo controller nhận ISO-8601 request parameters và xử lý lỗi validation.

### 14.3. Các ca kiểm thử

| Input | Kết quả mong đợi |
| --- | --- |
| `from >= to` | HTTP 400 |
| Khoảng 8 ngày | HTTP 400 theo policy lab |
| `limit=0` | HTTP 400 |
| `limit=501` | HTTP 400 |
| `sensorId` chứa ký tự ngoài allowlist | HTTP 400 |
| Khoảng hợp lệ, không có point | HTTP 200 với danh sách rỗng |
| Nhiều series cùng bucket | Tổng dòng không vượt 500 |
| Query hợp lệ có point | Dòng mới nhất xuất hiện trước |

Không kiểm thử chỉ bằng cách nhìn `limit(n:)` trong query. Hãy tạo dữ liệu của nhiều tag set/series và xác nhận tổng số DTO sau mapping không vượt giới hạn endpoint.

## 15. Bài tập tự kiểm tra

### Bài 1 — Khoảng thời gian

Vì sao endpoint nên yêu cầu cả `from` và `to` thay vì chỉ có `from`?

**Đáp án:** Có cả hai mốc giúp giới hạn rõ phạm vi quét, hỗ trợ tái hiện query và phân trang ổn định. Nếu chỉ có `from`, server phải tự đặt `stop` và cần giới hạn lookback tương ứng.

### Bài 2 — Exclusive stop

Trong Flux `range(start: A, stop: B)`, point đúng thời điểm B có được trả về không?

**Đáp án:** Không. Start inclusive, stop exclusive.

### Bài 3 — Limit theo table

Có 12 Flux table, mỗi table có 100 dòng và query dùng `limit(n: 100)`. Tổng số dòng tối đa có thể là bao nhiêu?

**Đáp án:** 1.200 dòng vì limit được áp dụng cho từng input table.

### Bài 4 — Hard cap toàn cục

Muốn tối đa 200 dòng từ mọi sensor, cần làm gì trước `limit(n: 200)`?

**Đáp án:** Gộp table bằng `group()` không có danh sách cột, sau đó `sort()` lại và `limit()`. Cân nhắc chi phí gộp/sort; filter và giới hạn thời gian trước đó.

### Bài 5 — Thứ tự sort và limit

Query `limit(n: 100) |> sort(columns: ["_time"], desc: true)` có chắc trả 100 điểm mới nhất không?

**Đáp án:** Không. Nó chỉ sort 100 dòng đã được chọn trước đó. Phải sort trước limit.

### Bài 6 — Phân trang

Vì sao offset pagination có thể lặp dòng khi sensor tiếp tục ingest dữ liệu?

**Đáp án:** Point mới làm dịch thứ tự result set giữa hai request. Cursor theo timestamp và giữ nguyên time range giúp trang sau tiếp tục từ mốc đã đọc.

### Bài 7 — Aggregate

Dashboard 30 ngày không cần xem từng mẫu mỗi giây. Nên giảm result volume thế nào?

**Đáp án:** Dùng `aggregateWindow()` với khoảng phù hợp như 1 giờ hoặc 1 ngày và hàm aggregate đúng mục đích, ví dụ mean/min/max/count.

### Bài 8 — Streaming

Khi query có thể trả hàng trăm nghìn dòng, nên dùng `QueryApi.query()` đồng bộ trả `List<FluxTable>` không?

**Đáp án:** Không nên. Dùng callback streaming của `QueryApi` và xử lý kết quả theo luồng có giới hạn/backpressure.

### Bài 9 — Query parameters

Overload `query(query, org, params)` của Java client 2.x có thể mặc định dùng cho mọi InfluxDB OSS 2.x không?

**Đáp án:** Không. Tài liệu API hiện hành ghi parameterized Flux queries chỉ được hỗ trợ trên InfluxDB Cloud. Kiểm tra deployment trước khi dùng.

### Bài 10 — InfluxDB 3 Core

Ứng dụng đang gửi Flux qua v2 `QueryApi` nhưng chuyển server sang InfluxDB 3 Core. Cần thay đổi gì?

**Đáp án:** Dùng `influxdb3-java` và truy vấn SQL hoặc InfluxQL. Flux và `/api/v2/query` không được hỗ trợ cho truy vấn Core.

## 16. Ghi nhớ

- Một query API cần time range hữu hạn, filter phù hợp và hard cap do ứng dụng kiểm soát.
- Dùng `Instant` để parse timestamp ISO-8601 và chuẩn hóa UTC.
- Flux `range()` bao gồm start và loại trừ stop.
- Filter measurement, field và tag sớm; chỉ `keep()` các cột cần trả.
- `limit()` của Flux áp dụng theo input table. Muốn hard cap toàn stream, cần gộp table, sort lại và limit.
- Sort phải đứng trước limit nếu cần lấy điểm mới nhất hoặc top-N.
- Dùng cursor/keyset pagination cho dữ liệu đang ingest; offset có thể làm trang bị trôi.
- Dùng `aggregateWindow()` để giảm độ phân giải khi dashboard cần xu hướng dài hạn.
- Dùng callback streaming khi kết quả lớn; API đồng bộ trả List không phù hợp cho response rất lớn.
- Java client 2.x dùng Flux `QueryApi`; InfluxDB 3 dùng client v3 và SQL/InfluxQL, không dùng Flux.
- Giới hạn 72 giờ là hành vi được tài liệu nêu cho InfluxDB 3 Core hiện hành; kiểm tra đúng edition/release trước khi lập kế hoạch export lịch sử.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v2 — Query with Flux: time range và query API](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/)
2. [Flux — range(): start inclusive và stop exclusive](https://docs.influxdata.com/flux/v0/stdlib/universe/range/)
3. [Flux — limit(): giới hạn n dòng trên mỗi input table](https://docs.influxdata.com/flux/v0/stdlib/universe/limit/)
4. [Flux — group(): gộp table khi columns rỗng và lưu ý sort lại](https://docs.influxdata.com/flux/v0/stdlib/universe/group/)
5. [Flux — sort(): sắp xếp trong từng table](https://docs.influxdata.com/flux/v0/stdlib/universe/sort/)
6. [InfluxDB Java client 2.x — QueryApi: synchronous List và streaming callback](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html)
7. [InfluxDB Java client 2.x — FluxRecord: getTime và getValueByKey](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxRecord.html)
8. [InfluxDB OSS v2 — Parameterized Flux queries: phạm vi hỗ trợ Cloud](https://docs.influxdata.com/influxdb/cloud/query-data/parameterized-queries/)
9. [InfluxDB 1.x — LIMIT và SLIMIT](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
10. [InfluxDB 3 Core — Query data: SQL/InfluxQL và giới hạn time range khoảng 72 giờ](https://docs.influxdata.com/influxdb3/core/get-started/query/)
11. [InfluxDB 3 Core — Basic SQL query: time predicates và giới hạn kết quả](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/)
12. [InfluxDB 3 Core — LIMIT clause](https://docs.influxdata.com/influxdb3/core/reference/sql/limit/)
13. [InfluxDB 3 Core — Java client library: SQL/InfluxQL và Stream query](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/)
14. [Spring Boot — Externalized Configuration và @ConfigurationProperties](https://docs.spring.io/spring-boot/reference/features/external-config.html)

*Tài liệu tập trung vào truy vấn thời gian và kiểm soát result volume. Ví dụ chính dùng InfluxDB 2.x Java client 8.0.0 với Spring Boot 3/Java 17. Các giới hạn 7 ngày và 500 dòng là policy minh họa của ứng dụng, không phải giới hạn mặc định của InfluxDB. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
