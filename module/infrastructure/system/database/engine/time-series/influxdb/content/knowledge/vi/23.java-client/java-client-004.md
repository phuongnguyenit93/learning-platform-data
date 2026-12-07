# Ánh xạ Instant, Duration và độ chính xác timestamp

> **Chương:** Java Client  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chuyển thời điểm và khoảng thời gian của Java sang timestamp InfluxDB một cách chính xác. Bài phân biệt `Instant` với `Duration`, giải thích epoch và bốn mức precision, cách dùng `WritePrecision` trong Java client InfluxDB 2.x, cách `Point.setTimestamp(Instant)` của Java client InfluxDB 3.x serialize nanosecond, và các lỗi thường gặp khi làm tròn, đổi múi giờ hoặc tạo timestamp trùng nhau.

## 1. Hai khái niệm Java không thể thay thế cho nhau

Khi ghi metric hoặc sự kiện, ứng dụng thường có hai dữ liệu thời gian khác nhau:

- **Thời điểm (Instant):** một vị trí cụ thể trên trục thời gian, ví dụ cảm biến đo lúc `2025-01-01T00:00:00.123456789Z`.
- **Khoảng thời gian (Duration):** độ dài giữa hai thời điểm, ví dụ cửa sổ tổng hợp 5 phút hoặc timeout truy vấn 30 giây.

Trong Java, hai khái niệm này được biểu diễn bằng hai kiểu khác nhau:

| Kiểu | Ý nghĩa | Ví dụ | Dùng với InfluxDB |
|---|---|---|---|
| `Instant` | Thời điểm UTC trên timeline | `Instant.now()` | Timestamp của point, mốc bắt đầu/kết thúc query |
| `Duration` | Khoảng thời gian chính xác theo giây và nano | `Duration.ofMinutes(5)` | Tính cửa sổ query, timeout client, khoảng chờ |
| `LocalDateTime` | Ngày giờ lịch không có múi giờ/offset | `2025-01-01T07:00` | Chưa đủ thông tin để xác định timestamp |
| `ZonedDateTime` | Ngày giờ gắn với vùng múi giờ | `2025-01-01T07:00+07:00[Asia/Ho_Chi_Minh]` | Chuyển sang `Instant` trước khi ghi |

Không truyền một `Duration` vào vị trí cần timestamp. Cũng không lưu một `Instant` như số mili giây rồi mặc định rằng đó là nanosecond.

## 2. InfluxDB biểu diễn thời gian như thế nào?

Timestamp của point là Unix time: số lượng đơn vị thời gian tính từ epoch `1970-01-01T00:00:00Z`. InfluxDB lưu timestamp ở độ phân giải nanosecond; precision của write cho biết **đơn vị của số nguyên timestamp đầu vào**, không thay đổi kiểu lưu trữ nội bộ.

Bốn mức precision thường dùng trong Java client:

| `WritePrecision` | Đơn vị | Hệ số quy đổi sang nanosecond |
|---|---|---:|
| `S` | Giây | 1.000.000.000 |
| `MS` | Mili giây | 1.000.000 |
| `US` | Micro giây | 1.000 |
| `NS` | Nano giây | 1 |

Ví dụ cùng một thời điểm `2025-01-01T00:00:00.123456789Z`:

| Precision | Số nguyên epoch truyền vào |
|---|---:|
| S | `1735689600` |
| MS | `1735689600123` |
| US | `1735689600123456` |
| NS | `1735689600123456789` |

Số nguyên không tự mang thông tin đơn vị. Giá trị `1735689600123` có thể được hiểu là mili giây hoặc nanosecond tùy precision được gửi kèm. Nếu gửi số mili giây nhưng khai báo `NS`, điểm dữ liệu sẽ rơi vào thời điểm rất gần năm 1970.

### 2.1. Precision là đơn vị, không phải độ chính xác của đồng hồ

Chọn `NS` không làm cảm biến hoặc đồng hồ hệ điều hành chính xác đến từng nanosecond. Nó chỉ cho phép biểu diễn timestamp với đơn vị nanosecond. Độ chính xác thực tế còn phụ thuộc:

- Đồng hồ của thiết bị và máy chủ.
- Nguồn đồng bộ thời gian như NTP/PTP.
- Độ phân giải của phần cứng và driver.
- Thời điểm ứng dụng lấy timestamp so với thời điểm phép đo xảy ra.
- Việc timestamp có bị làm tròn trước khi gửi hay không.

Nếu cảm biến chỉ lấy mẫu mỗi giây, gửi timestamp nanosecond với phần nano luôn bằng 0 không tạo thêm thông tin đo lường. Hãy chọn precision thô nhất vẫn phân biệt được các quan sát hợp lệ.

### 2.2. Timestamp quan sát và timestamp ingest

Với dữ liệu đến trễ hoặc được gửi theo batch, thời điểm đo và thời điểm server nhận dữ liệu có thể khác nhau:

- **Observation time:** thời điểm cảm biến thực sự ghi nhận giá trị.
- **Ingest time:** thời điểm ứng dụng/server nhận hoặc ghi point.

Nếu mục tiêu là phân tích chuỗi thời gian của phép đo, hãy ghi observation time. Nếu cần đo độ trễ ingest, lưu ingest time ở một field riêng hoặc một luồng dữ liệu phù hợp. Không thay timestamp đo bằng `Instant.now()` tại lúc gửi batch nếu điều đó làm sai lịch sử.

Nếu bỏ timestamp khỏi line protocol, InfluxDB dùng thời gian hiện tại của server theo UTC. Cách này phù hợp khi muốn ghi thời điểm server nhận dữ liệu, nhưng không phù hợp để bảo toàn thời điểm đo lịch sử.

## 3. Chuyển Instant sang epoch một cách an toàn

`Instant` lưu hai thành phần:

- `getEpochSecond()`: số giây nguyên từ epoch.
- `getNano()`: phần nano trong giây, từ 0 đến 999.999.999.

Có thể chuyển thành epoch nanosecond bằng phép tính:

\[
epochNanos = epochSecond \times 1{,}000{,}000{,}000 + nano
\]

Hàm Java:

~~~java
import java.time.Instant;

static long toEpochNanos(Instant instant) {
    long wholeSeconds = Math.multiplyExact(
        instant.getEpochSecond(), 1_000_000_000L);
    return Math.addExact(wholeSeconds, instant.getNano());
}
~~~

Dùng `Math.multiplyExact` và `Math.addExact` để phát hiện overflow thay vì âm thầm tràn số. Phạm vi timestamp nanosecond dạng signed 64-bit của InfluxDB có giới hạn; không phải mọi giá trị `Instant` mà Java biểu diễn được đều có thể chuyển thành một `long` nanosecond hợp lệ.

### 3.1. Chuyển sang millisecond và microsecond

Java có `Instant.toEpochMilli()`:

~~~java
long epochMillis = instant.toEpochMilli();
~~~

Phương thức này loại bỏ phần nhỏ hơn mili giây. Ví dụ `.123456789` giây trở thành `.123` giây; 456.789 nanosecond còn lại bị mất.

Để tạo epoch microsecond, cần chủ động chia phần nano cho 1.000:

~~~java
static long toEpochMicros(Instant instant) {
    long wholeSeconds = Math.multiplyExact(
        instant.getEpochSecond(), 1_000_000L);
    return Math.addExact(wholeSeconds, instant.getNano() / 1_000L);
}
~~~

Đối với millisecond, microsecond và nanosecond, hãy quyết định rõ mức làm tròn/truncation. Không chuyển đổi qua `double` vì số dấu phẩy động không biểu diễn chính xác mọi số nguyên lớn ở độ phân giải này.

### 3.2. Chuyển epoch nanosecond ngược về Instant

Java client InfluxDB 3 trả timestamp query dưới dạng số nanosecond từ Unix epoch. Có thể chuyển về `Instant` như sau:

~~~java
static Instant fromEpochNanos(long epochNanos) {
    long seconds = Math.floorDiv(epochNanos, 1_000_000_000L);
    long nanos = Math.floorMod(epochNanos, 1_000_000_000L);
    return Instant.ofEpochSecond(seconds, nanos);
}
~~~

Dùng `floorDiv` và `floorMod` để xử lý đúng timestamp trước epoch. Chia nguyên thông thường với số âm có thể tạo phần dư âm, không phù hợp với tham số nano-of-second mà `Instant.ofEpochSecond` mong đợi.

## 4. Múi giờ: chuyển về Instant trước khi ghi

InfluxDB lưu timestamp theo Unix time UTC. `Instant` không chứa múi giờ vì nó đã xác định một thời điểm duy nhất. Ngược lại, `LocalDateTime` chỉ có ngày/giờ lịch, không cho biết đó là UTC hay múi giờ địa phương.

Ví dụ:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZonedDateTime local = ZonedDateTime.of(
    2025, 1, 1, 7, 0, 0, 0,
    ZoneId.of("Asia/Ho_Chi_Minh"));

Instant observedAt = local.toInstant();
// 2025-01-01T00:00:00Z
~~~

Nếu dữ liệu đầu vào là `OffsetDateTime`, gọi `toInstant()`. Nếu đầu vào là `LocalDateTime`, phải cung cấp `ZoneId` theo nghiệp vụ:

~~~java
LocalDateTime localTime = LocalDateTime.of(2025, 1, 1, 7, 0);
Instant instant = localTime
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toInstant();
~~~

Không gọi `LocalDateTime.atZone(ZoneId.systemDefault())` trong một dịch vụ chạy trên nhiều máy nếu múi giờ hệ điều hành không được cố định. Cùng một chuỗi ngày giờ có thể bị chuyển thành những thời điểm khác nhau trên các host khác múi giờ.

Để gửi timestamp dạng văn bản trong query hoặc log, dùng `DateTimeFormatter.ISO_INSTANT`:

~~~java
String rfc3339 = DateTimeFormatter.ISO_INSTANT.format(instant);
~~~

Chuỗi có `Z` biểu thị UTC. Nếu muốn hiển thị giờ địa phương cho người dùng, chuyển `Instant` sang `ZonedDateTime` ở lớp giao diện; không thay đổi giá trị instant lưu trong database.

## 5. Duration: tính cửa sổ thời gian và timeout

`Duration` biểu diễn khoảng thời gian theo giây và nano. Nó phù hợp với các khoảng cố định như 30 giây, 5 phút, 2 giờ:

~~~java
import java.time.Duration;
import java.time.Instant;

Duration window = Duration.ofMinutes(5);

Instant stop = Instant.now();
Instant start = stop.minus(window);
~~~

Với cặp `start` và `stop`, ứng dụng có thể tạo time range cho query. Nên giữ quy ước khoảng nửa mở `[start, stop)`: bao gồm mốc bắt đầu, không bao gồm mốc kết thúc. Cách này giúp hai cửa sổ liền nhau không đếm trùng điểm tại ranh giới.

Ví dụ tạo Flux query cho InfluxDB 2.x:

~~~java
String flux = "from(bucket: \"telemetry\")"
    + " |> range(start: " + DateTimeFormatter.ISO_INSTANT.format(start)
    + ", stop: " + DateTimeFormatter.ISO_INSTANT.format(stop) + ")";
~~~

Ví dụ tạo SQL query cho InfluxDB 3.x:

~~~java
String sql = "SELECT time, device, temp_c FROM sensor_readings "
    + "WHERE time >= TIMESTAMP '" + DateTimeFormatter.ISO_INSTANT.format(start)
    + "' AND time < TIMESTAMP '" + DateTimeFormatter.ISO_INSTANT.format(stop) + "'";
~~~

Khi query có tham số do người dùng cung cấp, ưu tiên query parameters/binding được client và server hỗ trợ. Không ghép chuỗi đầu vào tùy ý vào SQL hoặc Flux.

### 5.1. Duration không giống Period

`Duration.ofDays(1)` luôn là 24 giờ. `Period.ofDays(1)` biểu diễn một ngày theo lịch. Khi đi qua thời điểm đổi giờ mùa hè (DST), một ngày lịch ở một số múi giờ có thể dài 23 hoặc 25 giờ.

Với cửa sổ metric cố định, dùng `Duration`. Với lịch nghiệp vụ theo ngày/tháng địa phương, tính bằng `ZonedDateTime`/`LocalDate` rồi chuyển từng ranh giới sang `Instant`.

### 5.2. Duration không phải timestamp precision

Không viết `Duration.ofMillis(100)` vào trường timestamp và không diễn giải `WritePrecision.MS` là một khoảng thời gian. Ba đối tượng có vai trò riêng:

- `Instant`: mốc thời gian.
- `Duration`: độ dài khoảng thời gian.
- `WritePrecision`: đơn vị của số epoch timestamp khi serialize write.

Ví dụ, `Duration.ofSeconds(5)` có thể dùng để tính `stop = start.plus(duration)`, còn `WritePrecision.NS` quyết định số nguyên timestamp được hiểu là nanosecond khi ghi line protocol.

### 5.3. Duration trong cấu hình Java client InfluxDB 3

Java client InfluxDB 3 sử dụng `java.time.Duration` để đặt timeout cho REST Write API và Query API:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("http://localhost:8181")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .writeTimeout(Duration.ofSeconds(10))
    .queryTimeout(Duration.ofSeconds(30))
    .build();
~~~

- `writeTimeout` giới hạn thời gian chờ của REST Write API; mặc định được tài liệu client mô tả là 10 giây.
- `queryTimeout` dùng để tính gRPC deadline cho Query API; mặc định là `null`, nghĩa là query có thể chờ/chạy không giới hạn nếu ứng dụng không đặt timeout.
- Thuộc tính `timeout` cũ đã deprecated từ Java client 3 v1.4.0; dùng `writeTimeout` và `queryTimeout` rõ nghĩa hơn.

Timeout là giới hạn chờ của client, không phải thời gian point được lưu trong database, không phải retention và không phải precision timestamp.

## 6. InfluxDB Java client 2.x: WritePrecision đi cùng số epoch

Java client 2.x có artifact `com.influxdb:influxdb-client-java` và làm việc với InfluxDB 2.x/Flux. Ví dụ dưới đây dùng API của client 2.x v8.0.0.

### 6.1. Ghi Point với millisecond

~~~java
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import java.time.Instant;

Instant observedAt = Instant.parse("2025-01-01T00:00:00.123456789Z");

Point point = Point.measurement("temperature")
    .addTag("device", "s07")
    .addField("temp_c", 28.4)
    .time(observedAt.toEpochMilli(), WritePrecision.MS);

WriteApiBlocking writeApi = client.getWriteApiBlocking();
writeApi.writePoint(point);
~~~

Ở đây `toEpochMilli()` đã loại bỏ phần microsecond và nanosecond. `WritePrecision.MS` nói với server rằng số nguyên được truyền vào là millisecond.

### 6.2. Ghi Point giữ nanosecond

~~~java
long epochNanos = toEpochNanos(observedAt);

Point point = Point.measurement("temperature")
    .addTag("device", "s07")
    .addField("temp_c", 28.4)
    .time(epochNanos, WritePrecision.NS);

writeApi.writePoint(point);
~~~

Không dùng `observedAt.toEpochMilli()` rồi gắn `WritePrecision.NS`. Hai lựa chọn đúng là:

- Số millisecond + `WritePrecision.MS`.
- Số nanosecond + `WritePrecision.NS`.

### 6.3. Ghi POJO có Instant timestamp

Client 2.x hỗ trợ ánh xạ timestamp từ field POJO được đánh dấu `@Column(timestamp = true)`:

~~~java
@Measurement(name = "temperature")
public class Temperature {
    @Column(tag = true)
    public String device;

    @Column
    public Double tempC;

    @Column(timestamp = true)
    public Instant time;
}
~~~

Khi ghi measurement, chọn precision phù hợp với dữ liệu được ánh xạ:

~~~java
Temperature value = new Temperature();
value.device = "s07";
value.tempC = 28.4;
value.time = observedAt;

writeApi.writeMeasurement(WritePrecision.NS, value);
~~~

Đặt precision rõ ràng ở lệnh ghi giúp người đọc code biết đơn vị timestamp đang được gửi. Nếu ứng dụng có nhiều producer dùng các precision khác nhau, ghi rõ ở từng call thay vì phụ thuộc vào một default ẩn.

### 6.4. Ghi Line Protocol

Với `writeRecord`, precision được truyền trực tiếp:

~~~java
writeApi.writeRecord(
    WritePrecision.NS,
    "temperature,device=s07 temp_c=28.4 1735689600123456789");
~~~

Nếu line protocol không có timestamp, server dùng thời điểm hiện tại. Nếu có timestamp dạng số, đơn vị phải khớp `WritePrecision`.

## 7. InfluxDB Java client 3.x: Instant và precision của Point

Java client 3.x là artifact riêng `com.influxdb:influxdb3-java`, package `com.influxdb.v3.client`. Không dùng import `com.influxdb.client.*` của client 2.x cho API này.

Theo tài liệu client 3 v1.11.0, ví dụ Point sử dụng `java.time.Instant` trực tiếp:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;
import java.time.Instant;

Instant observedAt = Instant.parse("2025-01-01T00:00:00.123456789Z");

Point point = Point.measurement("temperature")
    .setTag("device", "s07")
    .setField("temp_c", 28.4)
    .setTimestamp(observedAt);

client.writePoint(point);
~~~

### 7.1. Point luôn được gửi với nanosecond precision

Với Java client 3.x:

- `Point.setTimestamp(Instant)` nhận thời điểm Java và chuyển thành nanosecond epoch.
- `client.writePoint(point)` serialize Point với precision nanosecond.
- `ClientConfig.Builder.writePrecision(...)` không thay đổi precision khi ghi đối tượng `Point`; cấu hình này áp dụng cho write API dùng line protocol record.
- Release notes Java client 3 v1.10.0 ghi rõ thay đổi bảo đảm precision là nanosecond khi ghi Point.

Do đó, không cố đặt `writePrecision(MS)` để làm tròn một `Point` đã có `Instant`. Nếu cần chủ động làm tròn, hãy làm tròn `Instant` trước khi gán vào Point; hoặc dùng line protocol với precision được chọn rõ ràng.

### 7.2. Ghi raw Line Protocol với precision cấu hình

`ClientConfig.Builder.writePrecision` có tác dụng với line protocol record:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.config.ClientConfig;
import com.influxdb.v3.client.write.WritePrecision;

ClientConfig config = new ClientConfig.Builder()
    .host("http://localhost:8181")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .writePrecision(WritePrecision.MS)
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    client.writeRecord(
        "temperature,device=s07 temp_c=28.4 1735689600123");
}
~~~

Ở đây `writePrecision(MS)` nói rằng số `1735689600123` trong line protocol là millisecond. Nếu ghi một `Point`, client vẫn gửi timestamp nanosecond.

### 7.3. Enum precision của hai client

Cả hai Java client có các giá trị thường gặp `S`, `MS`, `US`, `NS`, nhưng package khác nhau:

| Client | Import |
|---|---|
| InfluxDB 2.x | `com.influxdb.client.domain.WritePrecision` |
| InfluxDB 3.x | `com.influxdb.v3.client.write.WritePrecision` |

Không import nhầm enum chỉ vì tên lớp giống nhau. Kiểm tra dependency và package trước khi copy ví dụ từ tài liệu khác thế hệ.

## 8. Timestamp trong kết quả query Java

### 8.1. InfluxDB 2.x Flux result

Java client 2.x trả kết quả Flux qua `FluxTable`/`FluxRecord`. `FluxRecord.getTime()` trả thời điểm dạng `Instant`:

~~~java
for (FluxTable table : queryApi.query(flux)) {
    for (FluxRecord record : table.getRecords()) {
        Instant time = record.getTime();
        System.out.println(DateTimeFormatter.ISO_INSTANT.format(time));
    }
}
~~~

Giữ `Instant` xuyên suốt tầng nghiệp vụ. Chỉ chuyển sang `long` khi cần tích hợp API hoặc định dạng yêu cầu epoch cụ thể.

### 8.2. InfluxDB 3.x Flight SQL result

Java client 3.x Query API dùng Arrow Flight SQL. Tài liệu API chỉ rõ timestamp trong `Stream<Object[]>` được trả về dưới dạng số nanosecond từ Unix epoch.

~~~java
String sql = "SELECT time, temp_c FROM temperature ORDER BY time DESC LIMIT 10";

try (Stream<Object[]> rows = client.query(sql)) {
    rows.forEach(row -> {
        long epochNanos = ((Number) row[0]).longValue();
        Instant time = fromEpochNanos(epochNanos);
        double temperature = ((Number) row[1]).doubleValue();

        System.out.println(time + " => " + temperature);
    });
}
~~~

Không gọi `Instant.ofEpochMilli(epochNanos)`: giá trị query là nanosecond. Dùng `fromEpochNanos` để đổi đúng đơn vị.

Khi xử lý Arrow vector hoặc `queryBatches`, kiểu vật lý của cột phụ thuộc schema/result vector; hãy kiểm tra schema thay vì ép mọi cột thời gian thành `String`.

## 9. Chọn precision phù hợp cho từng nguồn dữ liệu

| Nguồn dữ liệu | Precision thường đủ | Điều cần xác minh |
|---|---|---|
| Nhiệt độ phòng mỗi 10 giây | S hoặc MS | Hai mẫu cùng thiết bị không rơi vào cùng giây |
| CPU metric mỗi 1 giây | S | Một series không phát nhiều mẫu trong cùng giây |
| Gateway gửi event mili giây | MS | Nguồn có thực sự phân biệt mili giây |
| Thiết bị đo microsecond | US | Driver/clock có bảo toàn microsecond |
| Giao dịch hoặc event cần nanosecond | NS | Nguồn thực sự cung cấp độ phân giải này và không làm tròn trước |

Khuyến nghị của InfluxDB là dùng precision thô nhất đáp ứng nhu cầu. Precision càng chi tiết thì payload timestamp dài hơn và chi phí ingest có thể tăng; precision quá thô có thể khiến nhiều mẫu cùng series bị trùng timestamp.

Không dùng `NS` chỉ vì đây là default. Ngược lại, không ép mọi dữ liệu xuống `S` chỉ để giảm số chữ số.

## 10. Timestamp trùng và hành vi ghi đè

InfluxDB nhận diện point bằng table/measurement, tag set và timestamp. Nếu hai write có cùng identity, chúng được xem là duplicate point.

### 10.1. Hậu quả khi làm tròn quá thô

Giả sử một thiết bị gửi hai phép đo trong cùng mili giây:

~~~text
temperature,device=s07 temp_c=28.4 1735689600123456000
temperature,device=s07 temp_c=28.6 1735689600123456500
~~~

Nếu ứng dụng chuyển cả hai timestamp về cùng millisecond, hai point có thể có cùng measurement/table, tag set và timestamp. Khi đó không còn hai quan sát độc lập như mong muốn.

Trước khi hạ precision, hãy kiểm tra tần suất tối đa của mỗi series và khả năng hai event xuất hiện trong cùng đơn vị thời gian.

### 10.2. Hành vi duplicate khác giữa InfluxDB 2.x và 3 Core

- **InfluxDB 2.x:** các field set của point trùng identity được hợp nhất; nếu cùng field key bị ghi lại, giá trị mới ghi đè giá trị cũ.
- **InfluxDB 3 Core:** các write trùng identity cũng được hợp nhất, nhưng nếu cùng field key xung đột thì giá trị được giữ lại không được bảo đảm xác định. Không dựa vào việc gửi lại cùng timestamp để cập nhật “last value”.

Nếu cần lưu cả hai event, hãy đảm bảo timestamp/tag set phân biệt được chúng hoặc thiết kế identity phù hợp. Nếu cần trạng thái mới nhất trong InfluxDB 3, cân nhắc mô hình append-only và query giá trị mới nhất thay vì dựa vào overwrite không xác định.

### 10.3. Thêm field không làm point trở nên duy nhất

Hai point có cùng table, tag set và timestamp vẫn là cùng một identity dù field set khác nhau. Thêm field `version=2` không tạo point mới. Muốn giữ hai event độc lập, cần phân biệt identity bằng timestamp hoặc tag có ý nghĩa nghiệp vụ; không thêm tag ngẫu nhiên nếu điều đó làm cardinality tăng không kiểm soát.

## 11. Những lỗi chuyển đổi thời gian thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `System.currentTimeMillis()` với `WritePrecision.NS` | Timestamp sai đơn vị, rơi gần epoch | Dùng `MS` hoặc chuyển đổi thật sang ns |
| Dùng `Instant.toEpochMilli()` nhưng yêu cầu nano | Mất phần dưới mili giây | Dùng `toEpochNanos()` |
| Dùng `Instant.getEpochSecond()` với `MS` | Timestamp ngắn hơn 1.000 lần | Nhân/chuyển đổi đúng đơn vị |
| Gửi số ns nhưng precision `MS` | Timestamp lệch rất xa trong tương lai | Đồng bộ giá trị số với precision |
| Dùng `LocalDateTime` không có ZoneId | Không xác định được instant duy nhất | Gắn múi giờ/offset rồi gọi `toInstant()` |
| Dùng múi giờ mặc định của host | Timestamp lệch giữa môi trường | Chỉ định ZoneId rõ ràng |
| Dùng `Duration` như timestamp | Không có epoch origin | Tính từ một `Instant` gốc |
| Dùng `Duration.ofDays(1)` cho ngày lịch qua DST | Cửa sổ lệch giờ địa phương | Tính bằng ZonedDateTime/Period |
| Dùng precision quá thô | Nhiều điểm cùng series trùng timestamp | Chọn precision nhỏ hơn hoặc thiết kế identity |
| Nghĩ Point v3 tuân theo `writePrecision(MS)` | Point vẫn được gửi nanosecond | Làm tròn Instant trước hoặc dùng line protocol |
| Dùng enum WritePrecision sai package | Lỗi compile hoặc nhầm client | Import enum đúng theo client 2.x/3.x |
| Parse timestamp query v3 như millisecond | Ngày giờ sai lệch | Chuyển epoch nanosecond bằng `fromEpochNanos()` |

## 12. Bài thực hành: ghi một phép đo với thời điểm và cửa sổ query

### 12.1. Kịch bản

Một gateway gửi nhiệt độ của cảm biến `s07`. Gateway cung cấp thời điểm đo là `2025-01-01T00:00:00.123456789Z`. Ứng dụng cần:

1. Giữ nguyên thời điểm quan sát.
2. Ghi bằng Java client 2.x với nanosecond precision.
3. Ghi bằng Java client 3.x dùng `Instant`.
4. Truy vấn lại dữ liệu trong cửa sổ 5 phút.
5. So sánh timestamp trả về với thời điểm ban đầu.

### 12.2. Chuẩn hóa thời điểm nguồn

~~~java
Instant observedAt =
    Instant.parse("2025-01-01T00:00:00.123456789Z");

long epochNanos = toEpochNanos(observedAt);

if (!fromEpochNanos(epochNanos).equals(observedAt)) {
    throw new IllegalStateException("Timestamp conversion lost precision");
}
~~~

Round-trip kiểm tra này giúp phát hiện lỗi chuyển đổi trước khi gửi dữ liệu.

### 12.3. Ghi bằng Java client 2.x

~~~java
Point point = Point.measurement("temperature")
    .addTag("device", "s07")
    .addField("temp_c", 28.4)
    .time(epochNanos, WritePrecision.NS);

writeApi.writePoint(point);
~~~

### 12.4. Ghi bằng Java client 3.x

~~~java
com.influxdb.v3.client.Point point3 =
    com.influxdb.v3.client.Point.measurement("temperature")
        .setTag("device", "s07")
        .setField("temp_c", 28.4)
        .setTimestamp(observedAt);

client3.writePoint(point3);
~~~

Point 3.x serialize timestamp ở nanosecond. Không cần gọi `toEpochMilli()` trước khi set timestamp.

### 12.5. Tạo cửa sổ 5 phút

~~~java
Instant stop = observedAt.plus(Duration.ofMinutes(5));
Instant start = observedAt;

String startText = DateTimeFormatter.ISO_INSTANT.format(start);
String stopText = DateTimeFormatter.ISO_INSTANT.format(stop);
~~~

Dùng `startText` và `stopText` trong Flux range hoặc SQL time predicate theo client/server đang chạy. Khoảng nửa mở `[start, stop)` giúp các cửa sổ liên tiếp không trùng điểm tại biên.

### 12.6. Xác minh

- Query lại `time` của point.
- Với InfluxDB 2.x, kiểm tra `FluxRecord.getTime()` có cùng `Instant`.
- Với InfluxDB 3.x, đọc số epoch nanosecond và chuyển bằng `fromEpochNanos()`.
- So sánh `Instant.equals()` thay vì so sánh chuỗi đã format rút gọn.
- Nếu thời điểm không trùng, kiểm tra precision ở write call, chuyển đổi trước khi write và timezone của dữ liệu nguồn.

## 13. Checklist triển khai trong ứng dụng Java

### Khi nhận thời gian từ nguồn

- [ ] Biết timestamp là observation time hay ingest time.
- [ ] Xác định dữ liệu đầu vào là UTC, offset hay local date-time.
- [ ] Chuyển `OffsetDateTime`/`ZonedDateTime` sang `Instant`.
- [ ] Không dùng `LocalDateTime` như một instant nếu chưa gắn `ZoneId`.
- [ ] Kiểm tra timestamp nằm trong phạm vi InfluxDB hỗ trợ.

### Khi ghi

- [ ] Chọn `WritePrecision` đúng đơn vị số epoch.
- [ ] Không dùng `toEpochMilli()` nếu cần giữ micro/nanosecond.
- [ ] Dùng `Point.setTimestamp(Instant)` của client 3.x khi muốn giữ nano.
- [ ] Nhớ rằng `writePrecision` của client 3.x không thay đổi precision của Point.
- [ ] Chọn precision thô nhất nhưng không tạo collision.
- [ ] Đảm bảo duplicate identity không vô tình hợp nhất hai quan sát.
- [ ] Ghi rõ package/client version để tránh import nhầm.

### Khi query và tính cửa sổ

- [ ] Dùng `Instant` cho start/stop.
- [ ] Dùng `Duration` cho độ dài cửa sổ.
- [ ] Dùng quy ước `[start, stop)` nhất quán.
- [ ] Đổi timestamp trả về đúng đơn vị trước khi tạo `Instant`.
- [ ] Đặt `queryTimeout` phù hợp nếu dùng Java client 3.x.

## 14. Bài tập và lời giải

### Bài 1 — Chọn precision

Ứng dụng có timestamp `2025-01-01T00:00:00.123456789Z`, nhưng chỉ cần mili giây. Dùng phương thức và precision nào?

**Đáp án:** `instant.toEpochMilli()` cùng `WritePrecision.MS`. Phần `.456789` micro/nano còn lại sẽ bị loại bỏ.

### Bài 2 — Giữ nguyên nanosecond trong Java client 2.x

Cần truyền timestamp nanosecond dạng số nguyên. Công thức nào đúng?

**Đáp án:** `epochSecond * 1_000_000_000L + nano`, dùng `Math.multiplyExact` và `Math.addExact`; gửi cùng `WritePrecision.NS`.

### Bài 3 — Java client 3.x Point

Bạn đặt `ClientConfig.Builder.writePrecision(WritePrecision.MS)` nhưng ghi `Point.setTimestamp(instant)`. Timestamp được serialize theo precision nào?

**Đáp án:** Nanosecond. Cấu hình `writePrecision` không áp dụng cho Point; client gửi Point với `WritePrecision.NS`.

### Bài 4 — Duration hay Instant?

Task cần query 15 phút gần nhất. Nên dùng kiểu nào để biểu diễn cửa sổ và mốc query?

**Đáp án:** `Duration.ofMinutes(15)` biểu diễn độ dài; `Instant.now()` là mốc stop và `stop.minus(duration)` là mốc start.

### Bài 5 — LocalDateTime

Một producer gửi `2025-01-01T07:00` nhưng không gửi timezone. Có thể chuyển trực tiếp sang epoch không?

**Đáp án:** Không. Cần biết múi giờ nghiệp vụ, gắn `ZoneId` rồi chuyển sang `Instant`.

### Bài 6 — Timestamp trùng sau khi làm tròn

Một thiết bị gửi hai event trong cùng millisecond. Ứng dụng chuyển timestamp xuống precision giây. Rủi ro gì?

**Đáp án:** Hai event có thể cùng table/measurement, tag set và timestamp; InfluxDB nhận chúng là duplicate point. Chọn precision phù hợp hoặc identity khác để giữ cả hai.

### Bài 7 — Parse query result InfluxDB 3

Query API trả `1735689600123456789`. Phải dùng `Instant.ofEpochMilli()` hay `fromEpochNanos()`?

**Đáp án:** `fromEpochNanos()`, vì Java client 3 Query API trả timestamp theo nanosecond từ Unix epoch.

### Bài 8 — Timeout query

Ứng dụng dùng Java client 3.x và không cấu hình `queryTimeout`. Điều gì có thể xảy ra?

**Đáp án:** Mặc định `queryTimeout` là `null`; query có thể chờ hoặc chạy không giới hạn. Nên đặt timeout theo ngân sách thời gian của ứng dụng.

### Bài 9 — Ngày lịch và 24 giờ

Báo cáo cần dữ liệu từ 00:00 đến 00:00 ngày hôm sau theo múi giờ địa phương có DST. Có nên luôn dùng `Duration.ofDays(1)`?

**Đáp án:** Không. `Duration.ofDays(1)` luôn là 24 giờ; hãy tính hai mốc ngày lịch bằng `ZonedDateTime`/`LocalDate`, sau đó chuyển từng mốc sang `Instant`.

### Bài 10 — InfluxDB 3 duplicate write

Hai write cùng table, tag set, timestamp và field key nhưng giá trị khác nhau. Có thể dựa vào write sau cùng sẽ thắng không?

**Đáp án:** Không. InfluxDB 3 Core không bảo đảm xác định giá trị được giữ lại khi duplicate field conflict. Hãy dùng append-only hoặc identity riêng thay vì dựa vào overwrite.

### Câu hỏi tự kiểm tra

1. **Instant biểu diễn gì?** Một thời điểm trên timeline UTC.
2. **Duration biểu diễn gì?** Khoảng thời gian theo giây và nano.
3. **Epoch bắt đầu khi nào?** `1970-01-01T00:00:00Z`.
4. **InfluxDB lưu timestamp nội bộ ở precision nào?** Nanosecond.
5. **WritePrecision.S có nghĩa gì?** Số timestamp đầu vào được tính bằng giây.
6. **WritePrecision.US có nghĩa gì?** Số timestamp đầu vào được tính bằng microsecond.
7. **Instant.toEpochMilli() làm mất gì?** Phần thời gian nhỏ hơn mili giây.
8. **Vì sao dùng Math.multiplyExact?** Để phát hiện overflow khi chuyển epoch second sang nano.
9. **LocalDateTime có đủ thông tin để tạo Instant không?** Không; cần ZoneId hoặc offset.
10. **Duration.ofDays(1) dài bao lâu?** Chính xác 24 giờ, không phải luôn một ngày lịch qua DST.
11. **Java client 2.x truyền precision ở đâu?** Trong `WritePrecision` của `Point.time`, `writeRecord` hoặc `writeMeasurement`.
12. **POJO client 2.x ánh xạ timestamp bằng annotation nào?** `@Column(timestamp = true)`.
13. **Java client 3.x Point nhận Instant bằng method nào?** `Point.setTimestamp(Instant)`.
14. **Point client 3.x được serialize với precision nào?** Nanosecond.
15. **writePrecision config client 3.x có đổi precision Point không?** Không; nó áp dụng cho line protocol record.
16. **Java client 3.x query trả timestamp dạng số nào?** Nanosecond epoch.
17. **Queue timeout và timestamp precision có liên quan không?** Không; timeout là giới hạn chờ, precision là đơn vị timestamp.
18. **Vì sao precision quá thô nguy hiểm?** Nó có thể làm hai event cùng series có timestamp giống nhau.
19. **Duplicate point được nhận diện bằng gì?** Measurement/table, tag set và timestamp.
20. **InfluxDB 3 Core có bảo đảm write sau thắng duplicate không?** Không; field conflict có thể không xác định.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB 2.x — Java client library repository and examples](https://github.com/influxdata/influxdb-client-java).
- [InfluxDB 2.x — Java client API guide](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/).
- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
- [InfluxDB 3 Core — Java client release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/).
- [InfluxDB 3 Java client — ClientConfig API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/config/ClientConfig.html).
- [InfluxDB 3 Java client — ClientConfig.Builder API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/config/ClientConfig.Builder.html).
- [InfluxDB 3 Java client — Point API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/Point.html).
- [InfluxDB 3 Core — Write API timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Line protocol timestamp and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB 2.x — Optimize writes and choose timestamp precision](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
- [Java SE — Instant API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html).

**Ghi nhớ:** dùng `Instant` để biểu diễn thời điểm, `Duration` để biểu diễn khoảng thời gian và `WritePrecision` để khai báo đơn vị timestamp số. Java client 2.x yêu cầu số epoch và precision khớp nhau; Java client 3.x `Point.setTimestamp(Instant)` gửi nanosecond, còn `writePrecision` áp dụng cho line protocol. Chọn precision thô nhất vẫn phân biệt được các event, giữ UTC nhất quán và kiểm tra hành vi duplicate theo đúng thế hệ InfluxDB.
