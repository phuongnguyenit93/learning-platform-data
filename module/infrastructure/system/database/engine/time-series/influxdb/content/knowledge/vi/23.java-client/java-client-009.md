# Ánh xạ kết quả sang DTO, xử lý NULL và bảo toàn kiểu số

> **Chương:** Java Client. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học tập trung vào tầng đọc dữ liệu: chuyển hàng InfluxDB thành DTO Java có kiểu rõ ràng, giữ đúng ý nghĩa của giá trị thiếu/NULL và tránh làm tròn hoặc tràn số khi chuyển kiểu. Ba thế hệ Java client trả kết quả theo cấu trúc khác nhau: v1 có QueryResult/Series, v2 có FluxTable/FluxRecord, v3 có Arrow Flight rows/PointValues/VectorSchemaRoot.

## 1. Mục tiêu và phạm vi

Một dashboard có thể đọc CPU, dung lượng đĩa và trạng thái thiết bị từ InfluxDB. Ứng dụng Java thường cần biến kết quả thành DTO để đưa qua service layer, REST API, message queue hoặc báo cáo. Nếu mapping thiếu quy tắc, ứng dụng dễ:

- Gộp NULL thành 0 hoặc false.
- Mất phân biệt giữa cột không tồn tại và cột có giá trị NULL.
- Ép mọi số về Double, làm mất độ chính xác của integer lớn.
- Cắt phần thập phân khi gọi Number.longValue().
- Chuyển timestamp nanosecond thành millisecond mà không nhận ra.
- Chỉ đọc Flux table đầu tiên và bỏ các nhóm tag còn lại.
- Phụ thuộc vị trí cột trong SELECT dù thứ tự projection đã thay đổi.

Sau bài này, người học có thể:

1. Mô tả cấu trúc kết quả query của ba Java client.
2. Chọn mapper có sẵn hoặc viết mapper thủ công theo hợp đồng DTO.
3. Phân biệt giá trị 0, false, chuỗi rỗng, NULL, cột không có trong schema và không có row.
4. Dùng wrapper types để bảo toàn NULL trong DTO.
5. Chuyển integer, float, decimal, unsigned integer và timestamp đúng cách.
6. Đọc kết quả lớn theo streaming/batch mà không giữ toàn bộ dữ liệu trong heap.
7. Thiết kế projection và alias ổn định để DTO không phụ thuộc SELECT *.
8. Kiểm thử mapping khi schema thay đổi hoặc một tag/field không xuất hiện ở mọi point.

**Phạm vi:** bài tập trung vào InfluxDB Java clients và DTO mapping. Không thay thế hướng dẫn chọn client, viết dữ liệu, quản lý bucket/database hoặc tối ưu query. Ví dụ dùng CPU và temperature; dependency/API cần khớp đúng version server/client trong dự án.

## 2. Hợp đồng DTO bắt đầu từ query

### 2.1. DTO là hợp đồng ở ranh giới ứng dụng

DTO nên biểu diễn ý nghĩa mà ứng dụng cần, không sao chép nguyên xi cấu trúc transport của client:

~~~java
import java.time.Instant;

public class CpuSample {
    private Instant time;
    private String host;
    private Double usageUser;
    private Long readBytes;
    private Boolean throttled;
    private String state;

    public CpuSample() {}

    public CpuSample(
        Instant time,
        String host,
        Double usageUser,
        Long readBytes,
        Boolean throttled
    ) {
        this.time = time;
        this.host = host;
        this.usageUser = usageUser;
        this.readBytes = readBytes;
        this.throttled = throttled;
    }

    public Instant getTime() { return time; }
    public void setTime(Instant time) { this.time = time; }
    public String getHost() { return host; }
    public void setHost(String host) { this.host = host; }
    public Double getUsageUser() { return usageUser; }
    public void setUsageUser(Double usageUser) { this.usageUser = usageUser; }
    public Long getReadBytes() { return readBytes; }
    public void setReadBytes(Long readBytes) { this.readBytes = readBytes; }
    public Boolean getThrottled() { return throttled; }
    public void setThrottled(Boolean throttled) { this.throttled = throttled; }
    public String getState() { return state; }
    public void setState(String state) { this.state = state; }
}
~~~

Các kiểu Double, Long, Boolean là wrapper, cho phép giữ null. Nếu dùng double, long, boolean, Java không thể biểu diễn NULL; mapper có thể báo lỗi hoặc phải gán default, làm mất ý nghĩa dữ liệu.

### 2.2. Chốt tên cột và alias trong query

Hãy chọn rõ cột mà DTO cần:

~~~sql
SELECT
  time,
  host,
  usage_user AS usage_user,
  read_bytes AS read_bytes,
  throttled AS throttled,
  state AS state
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time;
~~~

Query thực tế có thể dùng InfluxQL hoặc SQL tùy server. Điều quan trọng là tên và kiểu cột đầu ra phải ổn định. Alias giúp tách tên field trong storage khỏi tên thuộc tính Java.

Tránh SELECT * cho API công khai. Khi schema có thêm field, đổi tên cột hoặc thay kiểu, DTO và consumer có thể nhận dữ liệu ngoài dự kiến. Projection tường minh làm hợp đồng dễ kiểm tra và giảm lượng dữ liệu truyền về.

### 2.3. Đừng dùng một DTO cho mọi query shape

Một query raw point, một query aggregate và một query join có cấu trúc khác nhau. Ví dụ:

- Raw CPU: time, host, usage_user, read_bytes.
- Aggregate: _time, host, mean_usage, max_usage, sample_count.
- Join sensor: time, device_id, temperature, humidity.

Nên có DTO riêng như CpuSample, CpuWindowSummary, EnvironmentSample. Không ép một DTO chứa nhiều thuộc tính tùy chọn chỉ để nhận mọi kết quả.

## 3. Ba hình dạng kết quả Java client

| Client | Cấu trúc kết quả | Cách lấy cột | Điểm cần chú ý |
| --- | --- | --- | --- |
| InfluxDB 1.x — `influxdb-java` | `QueryResult` → `Result` → `Series` → `columns` và `values` | Theo tên cột hoặc mapper POJO | Một query có thể có nhiều result và nhiều series; tag nằm trong metadata series |
| InfluxDB 2.x — `influxdb-client-java` | `List<FluxTable>` → `FluxRecord` | `getValueByKey()`, `getValues()`, `getTime()` | Một Flux query có thể trả nhiều table theo group key |
| InfluxDB 3.x — `influxdb3-java` | `Stream<Object[]>`, `Stream<Map<String,Object>>`, `Stream<PointValues>` hoặc Arrow batches | Theo index, tên cột, typed getters hoặc Arrow vector | Phải đóng stream; timestamp từ API row có thể được biểu diễn bằng nanoseconds |

Không áp dụng cùng một mapper cho cả ba thế hệ. Hãy đặt một adapter nhỏ giữa client và DTO để phần còn lại của ứng dụng không phụ thuộc vào QueryResult, FluxRecord, PointValues hay Arrow vector.

## 4. InfluxDB 1.x: QueryResult, Series và POJO mapper

### 4.1. Hiểu cấu trúc QueryResult

InfluxQL response thường có các tầng:

1. QueryResult chứa danh sách Result và lỗi tổng thể nếu có.
2. Mỗi Result tương ứng một statement trong query.
3. Mỗi Result có thể có nhiều Series.
4. Series có name, tags, columns và values.
5. Mỗi row trong values là danh sách giá trị theo đúng thứ tự trong columns.

Ví dụ một measurement cpu có hai host sẽ tạo hai series khác tag set. Không giả định getSeries().get(0) là toàn bộ kết quả.

~~~text
QueryResult
  Result(statement_id=0)
    Series(name=cpu, tags={host=api-01})
      columns=[time, usage_user, read_bytes]
      values=[[2026-12-07T08:00:00Z, 12.5, 9000], ...]
    Series(name=cpu, tags={host=api-02})
      columns=[time, usage_user, read_bytes]
      values=[[2026-12-07T08:00:00Z, 18.0, 12000], ...]
~~~

columns là metadata để đọc row đúng cột. Tag set được lưu riêng trong Series.tags, vì vậy DTO cần nhận cả tag lẫn field values.

### 4.2. Ánh xạ bằng InfluxDBResultMapper

V1 client có InfluxDBResultMapper để chuyển QueryResult sang POJO. Ví dụ DTO:

~~~java
import java.time.Instant;

import org.influxdb.annotation.Column;
import org.influxdb.annotation.Measurement;
import org.influxdb.annotation.TimeColumn;

@Measurement(name = "cpu")
public class CpuRow {
    @TimeColumn
    private Instant time;

    @Column(name = "host", tag = true)
    private String host;

    @Column(name = "usage_user")
    private Double usageUser;

    @Column(name = "read_bytes")
    private Long readBytes;

    @Column(name = "throttled")
    private Boolean throttled;

    public Instant getTime() { return time; }
    public void setTime(Instant time) { this.time = time; }
    public String getHost() { return host; }
    public void setHost(String host) { this.host = host; }
    public Double getUsageUser() { return usageUser; }
    public void setUsageUser(Double usageUser) { this.usageUser = usageUser; }
    public Long getReadBytes() { return readBytes; }
    public void setReadBytes(Long readBytes) { this.readBytes = readBytes; }
    public Boolean getThrottled() { return throttled; }
    public void setThrottled(Boolean throttled) { this.throttled = throttled; }
}
~~~

Gọi mapper:

~~~java
QueryResult result = influxDB.query(
    new Query("SELECT * FROM cpu WHERE time > now() - 1h", database)
);

if (result.getError() != null) {
    throw new IllegalStateException(result.getError());
}

InfluxDBResultMapper mapper = new InfluxDBResultMapper();
List<CpuRow> rows = mapper.toPOJO(result, CpuRow.class);
~~~

TimeColumn đánh dấu timestamp; Column(tag = true) đánh dấu tag; tên cột có thể chỉ rõ bằng name. Theo tài liệu v1 client, property ánh xạ tag phải là String. Dùng wrapper cho field có thể vắng mặt hoặc NULL.

### 4.3. Giới hạn mapper cần biết

- Query có nhiều measurement hoặc nhiều SELECT clause có thể cần gọi toPOJO() riêng cho từng loại measurement.
- Nhiều SELECT clause cho cùng measurement có thể khiến mapper không phân biệt được kết quả nào thuộc DTO nào.
- Tag phải ánh xạ sang String; không khai báo tag thành Long hoặc enum trực tiếp.
- Mapper không thay thế việc kiểm tra QueryResult.getError() và Result.getError().
- Khi query dùng alias hoặc aggregate, tên cột đầu ra phải khớp annotation của DTO.

### 4.4. Ánh xạ thủ công theo tên cột

Khi query có shape động, đọc columns rồi lấy index một lần:

~~~java
for (QueryResult.Result result : queryResult.getResults()) {
    if (result.getError() != null) {
        throw new IllegalStateException(result.getError());
    }

    if (result.getSeries() == null) {
        continue;
    }

    for (QueryResult.Series series : result.getSeries()) {
        List<String> columns = series.getColumns();
        int timeIndex = columns.indexOf("time");
        int usageIndex = columns.indexOf("usage_user");

        for (List<Object> values : series.getValues()) {
            Object rawUsage = usageIndex < 0 ? null : values.get(usageIndex);
            Double usage = rawUsage == null
                ? null
                : ((Number) rawUsage).doubleValue();

            // Map series.getTags(), timestamp and usage into the DTO.
        }
    }
}
~~~

Đoạn minh họa cho thấy cách tra cột theo tên. Trong code production, kiểm tra index âm, row có đủ phần tử và kiểu runtime trước khi ép kiểu. Không gắn usageIndex cố định nếu query có thể đổi projection.

### 4.5. Khi dùng InfluxQL compatibility API của InfluxDB 2.x

V2 client có InfluxQLQueryApi cho legacy endpoint. Kết quả InfluxQL có InfluxQLQueryResult; giá trị CSV có thể được cung cấp dưới dạng chuỗi. API nhận ValueExtractor cho phép chuyển từng rawValue theo columnName sang kiểu mong muốn. Hãy xử lý riêng timestamp, integer, float, boolean và chuỗi; không parse mọi cột bằng Double.parseDouble().

## 5. InfluxDB 2.x: FluxTable, FluxRecord và POJO mapping

### 5.1. Một Flux query có thể trả nhiều table

Flux trả stream các table. Mỗi FluxTable có:

- getColumns(): mô tả các cột.
- getGroupKey(): các cột xác định nhóm; mọi record trong table có cùng giá trị group key.
- getRecords(): các record thuộc table đó.

Nếu query giữ host, mỗi host có thể là một table riêng. Luôn duyệt tất cả table:

~~~java
List<FluxTable> tables = queryApi.query(flux);

for (FluxTable table : tables) {
    for (FluxRecord record : table.getRecords()) {
        String host = (String) record.getValueByKey("host");
        Instant time = record.getTime();
        Object raw = record.getValueByKey("_value");

        Double usage = raw instanceof Number
            ? ((Number) raw).doubleValue()
            : null;

        // Create CpuSample or send it to the next layer.
    }
}
~~~

getValueByKey() trả Object nullable; getTime() trả Instant nullable. Tránh ép trực tiếp (Double) record.getValueByKey("_value") vì aggregate có thể đổi kiểu hoặc cột có thể là NULL.

### 5.2. Dùng getValues() để ánh xạ theo tên

FluxRecord.getValues() trả map tên cột sang giá trị. Có thể đọc theo key:

~~~java
Map<String, Object> values = record.getValues();
Object rawUsage = values.get("_value");
boolean hasUsageColumn = values.containsKey("_value");

if (!hasUsageColumn) {
    // The query result schema does not contain this column.
} else if (rawUsage == null) {
    // The column exists, but this row has no value.
} else {
    // Convert the non-null value after checking its runtime type.
}
~~~

Map.get() trả null cho cả key không tồn tại và key có giá trị null; dùng containsKey() nếu nghiệp vụ cần phân biệt hai trạng thái.

### 5.3. Pivot trước khi map DTO dạng wide

Flux query thường trả dạng long với _field và _value. Nếu DTO có nhiều field, dùng pivot() để đưa mỗi field thành cột riêng:

~~~flux
from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_user" or r._field == "read_bytes")
    )
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> keep(columns: ["_time", "host", "usage_user", "read_bytes"])
~~~

DTO có thể ánh xạ theo cột sau pivot:

~~~java
import java.time.Instant;
import com.influxdb.annotations.Column;
import com.influxdb.annotations.Measurement;

@Measurement(name = "cpu")
public class CpuFluxDto {
    @Column(timestamp = true)
    private Instant time;

    @Column(tag = true)
    private String host;

    @Column(name = "usage_user")
    private Double usageUser;

    @Column(name = "read_bytes")
    private Long readBytes;

    // getters and setters
}
~~~

Query API có thể map Flux response trực tiếp:

~~~java
List<CpuFluxDto> rows = queryApi.query(flux, CpuFluxDto.class);
~~~

Phương thức trả toàn bộ kết quả trong List, vì vậy không dùng cho query rất lớn. Với dữ liệu lớn, dùng overload streaming có onNext, onError và onComplete, hoặc xử lý từng FluxRecord.

### 5.4. Kiểu dữ liệu trong Flux CSV

Flux annotated CSV mô tả datatype, group key và default value bằng annotation rows. Các kiểu Flux cơ bản gồm:

| Flux type | Ý nghĩa | Java DTO thường dùng |
| --- | --- | --- |
| bool | Boolean | Boolean |
| int | Signed 64-bit integer | Long |
| uint | Unsigned 64-bit integer | BigInteger hoặc chuỗi số nếu vượt miền Long |
| float | IEEE-754 64-bit float | Double |
| string | UTF-8 text | String |
| time | Instant có nanosecond precision | Instant |
| duration | Thời lượng nanosecond | Long hoặc kiểu duration riêng theo hợp đồng |
| bytes | Dữ liệu nhị phân | byte[] hoặc biểu diễn base64 |

FluxRecord cung cấp giá trị dưới dạng Object; dùng datatype annotation và kiểu runtime để chọn converter. Đừng giả định mọi số là Double.

### 5.5. NULL trong Flux CSV

Nếu CSV không có annotation #null, giá trị rỗng trong cột được hiểu là NULL. Chuỗi rỗng khác NULL khi dialect định nghĩa marker null riêng. Do đó:

- Chuỗi rỗng có thể là giá trị hợp lệ.
- NULL biểu thị không có giá trị cho row/cột.
- Không tự chuyển chuỗi rỗng thành 0 hoặc chuỗi "null".
- Nếu tự parse queryRaw(), phải tuân thủ #datatype, #group, #default và #null, không chỉ đọc dòng header đầu tiên.

## 6. InfluxDB 3.x: Map rows, PointValues và Arrow batches

### 6.1. Chọn API theo nhu cầu mapping

| API | Kiểu trả về | Khi nào dùng |
| --- | --- | --- |
| query() | Stream<Object[]> | Query đơn giản, projection cố định và muốn đọc theo vị trí |
| queryRows() | Stream<Map<String,Object>> | DTO mapping theo tên cột/alias; dễ xử lý schema |
| queryPoints() | Stream<PointValues> | Đọc measurement, tag, field và timestamp theo cấu trúc point |
| queryBatches() | Stream<VectorSchemaRoot> | Xử lý dữ liệu columnar lớn, cần kiểm soát Arrow vector và batch |

Tất cả stream phải được đóng. Dùng try-with-resources ngay tại nơi tiêu thụ dữ liệu để giải phóng Flight/Arrow resources.

### 6.2. queryRows(): lựa chọn thuận tiện cho DTO theo tên cột

~~~java
String sql =
    "SELECT time, host, usage_user, read_bytes " +
    "FROM cpu " +
    "WHERE time >= now() - INTERVAL '1 hour' " +
    "ORDER BY time";

try (Stream<Map<String, Object>> rows = client.queryRows(sql)) {
    rows.map(CpuRowMapper::fromSqlRow)
        .forEach(cpuRepository::save);
}
~~~

queryRows() trả map theo tên cột. Tên key chính là tên/alias của projection SQL, nên đặt alias ổn định và duy nhất. Giá trị vẫn là Object; mapper cần kiểm tra null và kiểu trước khi tạo DTO.

### 6.3. queryPoints(): typed getters cho field chuẩn

~~~java
String sql =
    "SELECT time, host, usage_user, read_bytes, throttled " +
    "FROM cpu " +
    "WHERE time >= now() - INTERVAL '1 hour'";

try (Stream<PointValues> points = client.queryPoints(sql)) {
    points.forEach(point -> {
        String host = point.getTag("host");
        Double usage = point.getFloatField("usage_user");
        Long readBytes = point.getIntegerField("read_bytes");
        Boolean throttled = point.getBooleanField("throttled");
        Number epochNanos = point.getTimestamp();

        // Map values into the application DTO.
    });
}
~~~

Typed getters của PointValues trả wrapper nullable: Double, Long, Boolean, String. Nếu field không có, getter trả null; nếu gọi getter sai kiểu, API có thể ném ClassCastException. getFieldType() và getFieldNames() giúp kiểm tra schema trước khi đọc.

Khi query bằng SQL, PointValues.getMeasurement() có thể là null. Đừng dựa vào measurement name trong trường hợp query là phép chiếu SQL tùy ý; dùng alias và queryRows() nếu cần tên cột cụ thể.

### 6.4. query(): row theo vị trí

query() trả Object[], vị trí phần tử tương ứng thứ tự cột trong SELECT. Tài liệu v3 client ghi timestamp được trả về dưới dạng số nanosecond từ Unix epoch.

~~~java
String sql = "SELECT time, host, usage_user FROM cpu ORDER BY time";

try (Stream<Object[]> rows = client.query(sql)) {
    rows.forEach(row -> {
        Number timestampNanos = (Number) row[0];
        String host = (String) row[1];
        Object rawUsage = row[2];

        Instant time = timestampNanos == null
            ? null
            : Instant.ofEpochSecond(0L, asNullableLong(timestampNanos));
        Double usage = rawUsage instanceof Number
            ? ((Number) rawUsage).doubleValue()
            : null;
    });
}
~~~

Đây là ví dụ có projection cố định. Nếu đổi thứ tự SELECT, code theo index cũng phải đổi. Với DTO dùng lâu dài, queryRows() thường an toàn hơn.

### 6.5. queryBatches(): đọc Arrow column vectors

Arrow giữ schema và dữ liệu theo cột. Dùng schema để xác định tên, kiểu và vector; kiểm tra null trước khi đọc giá trị:

~~~java
import org.apache.arrow.vector.FieldVector;
import org.apache.arrow.vector.VectorSchemaRoot;

try (Stream<VectorSchemaRoot> batches = client.queryBatches(sql)) {
    batches.forEach(batch -> {
        FieldVector usageVector = batch.getVector("usage_user");

        for (int rowIndex = 0; rowIndex < batch.getRowCount(); rowIndex++) {
            Object rawUsage = usageVector.isNull(rowIndex)
                ? null
                : usageVector.getObject(rowIndex);

            // Convert according to the Arrow field type.
        }
    });
}
~~~

Arrow vector có validity bitmap cho NULL. Không gọi getter primitive mà bỏ qua trạng thái null. Ví dụ BigIntVector biểu diễn integer 64-bit nullable; DecimalVector trả BigDecimal; timestamp vector có thể trả kiểu Java time phụ thuộc timezone/unit trong Arrow schema.

Đọc và chuyển giá trị trong vòng đời batch/stream. Không giữ reference tới vector sau khi batch/stream đã được giải phóng. queryBatches() phù hợp khi cần throughput cao hoặc muốn tự kiểm soát memory và type mapping.

## 7. Phân biệt NULL, thiếu cột và không có dữ liệu

### 7.1. Bốn trạng thái khác nhau

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Giá trị hợp lệ bằng 0 | usage_user = 0.0 | Có phép đo và kết quả bằng 0 |
| Giá trị NULL | Cột có trong schema, row không có giá trị | Có trường trong kết quả nhưng point/row không cung cấp giá trị |
| Cột không tồn tại | DTO yêu cầu voltage, query schema không có cột này | Schema nguồn hoặc projection không chứa cột |
| Không có row | Query trả danh sách rỗng | Không có bản ghi phù hợp với time range/filter |

Không chuyển tất cả các trạng thái này thành 0. Một thiết bị không gửi dữ liệu có thể khác hoàn toàn với thiết bị gửi giá trị 0.

### 7.2. Java wrapper và primitive

| Ý nghĩa | Nên dùng | Tránh nếu NULL hợp lệ |
| --- | --- | --- |
| Số nguyên 64-bit | Long | long |
| Số thực 64-bit | Double | double |
| Boolean | Boolean | boolean |
| Timestamp | Instant | Epoch primitive nếu không ghi rõ unit |
| Decimal chính xác | BigDecimal | double |

Nếu tầng nghiệp vụ bắt buộc một giá trị, hãy validate sau mapping và trả lỗi domain rõ ràng. Đừng âm thầm thay null bằng default ngay trong converter.

### 7.3. Map cần containsKey()

Map.get(key) trả null khi key không có hoặc value là null. Dùng:

~~~java
if (!row.containsKey("read_bytes")) {
    throw new IllegalStateException("Query result has no read_bytes column");
}

Object raw = row.get("read_bytes");
if (raw == null) {
    // Column exists, but this row has no value.
}
~~~

Khi API cần phân biệt schema drift với dữ liệu thiếu, có thể biểu diễn trạng thái rõ ràng:

~~~java
public enum ValueState {
    ABSENT_COLUMN,
    NULL_VALUE,
    PRESENT
}
~~~

### 7.4. InfluxDB 3 không ghi field NULL như SQL database

Với v3 Java client, field có giá trị null trong Point sẽ không được ghi vào InfluxDB. Nếu sau đó query trực tiếp một field chưa từng tồn tại trong table, server có thể báo lỗi thay vì trả một cột toàn NULL.

Điều này khác với một row SQL có cột nullable. Trong time-series, một point có thể không mang field đó; schema của table được hình thành từ các field đã ghi. Hãy kiểm tra field tồn tại trước khi xây query động và không dùng thao tác ghi null để xóa hoặc đặt field thành NULL.

### 7.5. Empty string không phải NULL

Với field string:

- "" là một giá trị chuỗi rỗng.
- NULL biểu thị không có giá trị.
- Cột không có trong schema là tình huống khác.

Nếu business muốn chuỗi rỗng nghĩa là chưa xác định, phải chuẩn hóa quy tắc đó ở tầng domain; không dựa vào parser tự chuyển empty string thành null.

## 8. Bảo toàn kiểu số

### 8.1. Không ép mọi Number thành Double

IEEE-754 Double chỉ biểu diễn chính xác mọi số nguyên đến 2^53. Một integer 64-bit lớn hơn ngưỡng này có thể bị làm tròn nếu chuyển sang Double.

Ví dụ số nguyên:

~~~java
long exact = 9_007_199_254_740_993L;
double rounded = (double) exact;

System.out.println(exact);   // 9007199254740993
System.out.println(rounded); // 9007199254740992
~~~

Vì vậy:

- Dùng Long cho signed int64.
- Dùng BigInteger hoặc chuỗi số cho unsigned 64-bit vượt miền Long.
- Dùng Double cho field float64.
- Dùng BigDecimal khi SQL/Arrow trả decimal và cần giữ scale/precision.
- Không dùng Number.doubleValue() cho identifier, counter hoặc byte count nguyên lớn.

### 8.2. Number.longValue() có thể âm thầm cắt dữ liệu

Number.longValue() có thể cắt phần thập phân hoặc làm tràn nếu nguồn không nằm trong miền long. Với chuyển đổi cần chính xác, dùng kiểm tra kiểu và phương thức exact:

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;

static Long asNullableLong(Object value) {
    if (value == null) {
        return null;
    }
    if (value instanceof Long) {
        return (Long) value;
    }
    if (value instanceof Integer) {
        return ((Integer) value).longValue();
    }
    if (value instanceof BigInteger) {
        return ((BigInteger) value).longValueExact();
    }
    if (value instanceof BigDecimal) {
        return ((BigDecimal) value).longValueExact();
    }
    if (value instanceof Number) {
        return new BigDecimal(value.toString()).longValueExact();
    }
    if (value instanceof String) {
        return new BigInteger((String) value).longValueExact();
    }
    throw new IllegalArgumentException(
        "Expected an integer value, got " + value.getClass().getName()
    );
}
~~~

longValueExact() báo lỗi nếu có phần thập phân hoặc overflow. Với uint64 vượt Long.MAX_VALUE, không gọi converter này; giữ BigInteger hoặc chuỗi số.

Đưa hàm converter vào cùng mapper class hoặc một utility class dùng chung trước khi gọi từ DTO mapper. Các đoạn code trong bài được chia nhỏ để giải thích từng quy tắc chuyển kiểu.

### 8.3. Chuyển float có chủ đích

~~~java
static Double asNullableDouble(Object value) {
    if (value == null) {
        return null;
    }
    if (value instanceof Number) {
        return ((Number) value).doubleValue();
    }
    if (value instanceof String) {
        return Double.valueOf((String) value);
    }
    throw new IllegalArgumentException(
        "Expected a floating point value, got " + value.getClass().getName()
    );
}
~~~

Converter này chỉ phù hợp khi DTO đích thực sự là float64. Nếu SQL trả DECIMAL và ứng dụng cần chính xác thập phân, hãy dùng BigDecimal thay vì chuyển sang Double. Nếu nguồn là Double, BigDecimal.valueOf(doubleValue) chỉ biểu diễn giá trị Double hiện có, không khôi phục được độ chính xác đã mất trước đó.

### 8.4. Decimal và BigDecimal

~~~java
static BigDecimal asNullableBigDecimal(Object value) {
    if (value == null) {
        return null;
    }
    if (value instanceof BigDecimal) {
        return (BigDecimal) value;
    }
    if (value instanceof BigInteger) {
        return new BigDecimal((BigInteger) value);
    }
    if (value instanceof Byte || value instanceof Short ||
        value instanceof Integer || value instanceof Long) {
        return BigDecimal.valueOf(((Number) value).longValue());
    }
    if (value instanceof String) {
        return new BigDecimal((String) value);
    }
    throw new IllegalArgumentException(
        "Expected an exact decimal value, got " + value.getClass().getName()
    );
}
~~~

Không tạo BigDecimal bằng new BigDecimal(double) nếu muốn giữ biểu diễn thập phân dễ hiểu; constructor đó phản ánh chính xác giá trị nhị phân của double và thường tạo ra nhiều chữ số không mong muốn.

### 8.5. Unsigned 64-bit trong Flux

Flux có uint là unsigned 64-bit, trong khi Java long là signed 64-bit. Miền giá trị của chúng khác nhau:

- Java long: từ −2^63 đến 2^63−1.
- Flux uint: từ 0 đến 2^64−1.

Nếu dữ liệu có thể vượt Long.MAX_VALUE, không map vào Long. Hãy giữ dạng decimal string từ raw CSV hoặc chuyển thành BigInteger từ chuỗi số. Nếu server/client parser hiện tại không giữ đủ miền unsigned, hãy kiểm thử bằng giá trị biên trước khi triển khai.

## 9. Timestamp và độ chính xác thời gian

### 9.1. Dùng Instant làm kiểu DTO mặc định

Timestamp của time-series nên được giữ dưới dạng Instant, tránh lưu thành chuỗi format theo locale hoặc epoch number không kèm đơn vị.

| Client | Cách lấy thời gian | Kiểu cần chú ý |
| --- | --- | --- |
| V1 POJO mapper | TimeColumn | Instant |
| V1 raw QueryResult | Cột time | Thường là chuỗi timestamp ISO; parse bằng Instant.parse() |
| V2 FluxRecord | getTime() | Instant nullable |
| V3 query/queryPoints | getTimestamp() hoặc cột time | Number nanoseconds theo API PointValues/query |
| V3 Arrow batch | Timestamp vector | Đọc schema/time unit/timezone trước khi chuyển sang Instant |

### 9.2. Chuyển nanoseconds thành Instant

V3 PointValues.getTimestamp() và query() timestamp trả nanoseconds từ Unix epoch. Dùng:

~~~java
static Instant fromEpochNanos(Number value) {
    if (value == null) {
        return null;
    }
    long nanos = asNullableLong(value);
    return Instant.ofEpochSecond(0L, nanos);
}
~~~

Instant.ofEpochSecond(0, nanos) chuẩn hóa phần nano thành giây và nano-of-second. Không chia cho 1.000.000 rồi gọi Instant.ofEpochMilli() nếu cần giữ độ chính xác nanosecond.

Nếu nguồn là LocalDateTime không có timezone, không tự giả định UTC. Hãy kiểm tra Arrow schema hoặc ép kiểu SQL sang timestamp có timezone/ISO string theo hợp đồng đã chọn.

### 9.3. Kiểm tra timestamp bị lệch đơn vị

Các lỗi thường gặp:

- Nanoseconds bị hiểu thành milliseconds.
- Timestamp query được trả về theo nanoseconds nhưng DTO lưu seconds.
- Dùng System.currentTimeMillis() cho một point có độ chính xác nano rồi gắn nhãn như nguồn nano.
- Chuyển LocalDateTime sang Instant mà không xác định timezone.

Test bằng một timestamp đã biết, gồm cả phần nano khác 0, và xác minh round-trip sau mapping.

## 10. Mapper thủ công cho InfluxDB 3 queryRows

### 10.1. DTO mapper theo alias

Giả sử SQL trả cột time, host, usage_user, read_bytes, throttled:

~~~java
import java.time.Instant;
import java.util.Map;

public final class CpuRowMapper {
    private CpuRowMapper() {}

    public static CpuSample fromSqlRow(Map<String, Object> row) {
        requireColumn(row, "time");
        requireColumn(row, "host");

        return new CpuSample(
            asInstant(row.get("time")),
            asNullableString(row.get("host")),
            asNullableDouble(row.get("usage_user")),
            asNullableLong(row.get("read_bytes")),
            asNullableBoolean(row.get("throttled"))
        );
    }

    private static void requireColumn(Map<String, Object> row, String name) {
        if (!row.containsKey(name)) {
            throw new IllegalStateException(
                "Query result is missing required column: " + name
            );
        }
    }

    private static String asNullableString(Object value) {
        if (value == null || value instanceof String) {
            return (String) value;
        }
        throw new IllegalArgumentException("Expected String");
    }

    private static Boolean asNullableBoolean(Object value) {
        if (value == null || value instanceof Boolean) {
            return (Boolean) value;
        }
        throw new IllegalArgumentException("Expected Boolean");
    }

    private static Instant asInstant(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Instant) {
            return (Instant) value;
        }
        if (value instanceof Number) {
            return Instant.ofEpochSecond(0L, asNullableLong(value));
        }
        if (value instanceof String) {
            return Instant.parse((String) value);
        }
        throw new IllegalArgumentException(
            "Unsupported time representation: " + value.getClass().getName()
        );
    }
}
~~~

Đây là khung mapping minh họa. Nếu driver trả timestamp kiểu OffsetDateTime, LocalDateTime hoặc Arrow-specific temporal object, bổ sung converter riêng dựa trên schema và timezone đã biết; không chuyển kiểu mù.

### 10.2. DTO có thể giữ trạng thái schema

Nếu ứng dụng phải phân biệt cột không tồn tại với cột có NULL, map trạng thái riêng thay vì chỉ lưu Double:

~~~java
public final class ColumnValue<T> {
    private final boolean columnPresent;
    private final T value;

    public ColumnValue(boolean columnPresent, T value) {
        this.columnPresent = columnPresent;
        this.value = value;
    }

    public boolean isColumnPresent() { return columnPresent; }
    public T getValue() { return value; }
}

public final class ColumnValueMapper {
    private ColumnValueMapper() {}

    public static ColumnValue<Double> readUsage(Map<String, Object> row) {
        if (!row.containsKey("usage_user")) {
            return new ColumnValue<>(false, null);
        }
        Object raw = row.get("usage_user");
        if (raw != null && !(raw instanceof Number)) {
            throw new IllegalArgumentException("Expected numeric usage_user");
        }
        Double value = raw == null
            ? null
            : ((Number) raw).doubleValue();
        return new ColumnValue<>(true, value);
    }
}
~~~

Điều này hữu ích cho API tương thích schema, nơi một phiên bản server chưa có field mới nhưng phiên bản khác đã có.

## 11. Thiết kế query để mapping ổn định

### 11.1. Alias rõ ràng và duy nhất

Đặt alias theo hợp đồng DTO:

~~~sql
SELECT
  time AS time,
  host AS host,
  usage_user AS usage_user,
  read_bytes AS read_bytes
FROM cpu
WHERE time >= now() - INTERVAL '1 hour';
~~~

Tránh hai cột cùng tên sau join hoặc phép tính. Nếu cần, dùng cpu_host, disk_host hoặc tên domain rõ nghĩa.

### 11.2. Giữ tag cần thiết

Nếu bỏ host khỏi projection hoặc Flux keep()/drop(), DTO không thể khôi phục tag đó sau query. Nếu query aggregate theo host, giữ tag trong GROUP BY/group key để mỗi host vẫn là một nhóm riêng.

### 11.3. Pivot hay giữ long format?

| Dạng kết quả | Phù hợp |
| --- | --- |
| Long: _field, _value | Xử lý generic nhiều field, pipeline linh hoạt |
| Wide: mỗi field thành một cột | DTO cố định, REST response và báo cáo |

Long format có thể cần DTO chứa fieldName và Object value; wide format cho phép DTO typed nhưng cần pivot và quản lý cột khi schema thêm field.

### 11.4. Không giả định mọi series có cùng tag set

Một host có thể thiếu tag region; một sensor có thể chưa gửi field humidity. Mapper phải chấp nhận tag nullable hoặc định nghĩa quy tắc domain rõ ràng. Không tạo chuỗi rỗng hoặc số 0 để lấp chỗ trống nếu không có yêu cầu.

## 12. Schema evolution và versioning DTO

### 12.1. Field mới

Khi thêm field vào measurement:

- DTO cũ có thể bỏ qua cột mới nếu mapper hỗ trợ và query projection không yêu cầu cột đó.
- DTO mới cần xử lý server cũ chưa có field.
- SQL query chọn field chưa tồn tại có thể lỗi; dùng deployment/version-aware query hoặc kiểm tra schema trước.

### 12.2. Đổi kiểu field

Không đổi một field từ integer sang string rồi mong DTO cũ tự chuyển. Cần:

1. Tạo field mới với tên/ý nghĩa rõ ràng hoặc migrate dữ liệu có kiểm soát.
2. Cập nhật query alias và converter.
3. Hỗ trợ song song trong khoảng thời gian chuyển đổi nếu cần.
4. Xóa compatibility path chỉ sau khi tất cả producer/consumer đã nâng cấp.

### 12.3. DTO không nên chứa transport details

Không đưa FluxRecord, PointValues, VectorSchemaRoot, QueryResult.Series vào domain model. Chúng là kiểu transport của client. Adapter chuyển sang DTO thuần Java để dễ test, serialize và thay client/version.

## 13. Lỗi thường gặp khi map DTO

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| NULL biến thành 0 | Dùng primitive hoặc default value vô điều kiện | Dùng wrapper và validate sau mapping |
| ClassCastException khi lấy số | Giả định Object luôn là Double/Long | Kiểm tra instanceof, schema và typed getter |
| Integer lớn sai vài đơn vị | Ép int64 sang Double | Giữ Long/BigInteger, không dùng double trung gian |
| Số nguyên có phần thập phân bị cắt | Dùng Number.longValue() | Dùng longValueExact() và xử lý overflow |
| Timestamp lệch năm hoặc lệch mili giây | Nhầm ns/ms/s | Đặt rõ precision và test bằng mốc thời gian cố định |
| Chỉ có một host trong DTO | Chỉ duyệt FluxTable đầu tiên | Duyệt toàn bộ FluxTable và group key |
| Host/region thành null | Query bỏ tag hoặc Flux keep/drop không giữ tag | Giữ tag trong projection/group key |
| Field mới làm query lỗi | SQL chọn cột chưa tồn tại | Kiểm tra schema hoặc dùng version-aware projection |
| Chuỗi rỗng bị xem là NULL | Không tuân thủ Flux CSV null annotation | Đọc #null và giữ empty string riêng |
| V3 query lỗi khi select field NULL | Field null không được ghi thành field tồn tại | Kiểm tra schema/field names; không giả định write null tạo cột |
| Query lớn gây heap cao | Dùng API trả toàn bộ List | Dùng async streaming, queryRows stream hoặc Arrow batches |
| Lỗi sau khi stream đã đóng | Giữ reference tới row/vector sau lifecycle | Chuyển DTO trong stream và đóng stream sau xử lý |

## 14. Kiểm thử mapping và dữ liệu biên

### 14.1. Bộ giá trị cần có

| Case | Giá trị mẫu | Kết quả mong đợi |
| --- | --- | --- |
| Zero float | 0.0 | Double.valueOf(0.0) |
| NULL | null | Wrapper giữ null |
| Missing column | Không có key | Schema error hoặc ABSENT_COLUMN |
| Empty string | "" | Chuỗi rỗng, không phải null |
| False | false | Boolean.FALSE, không phải null |
| Signed int64 max | 9223372036854775807 | Long chính xác |
| Số lớn hơn 2^53 | 9007199254740993 | Không đi qua Double |
| Unsigned 64-bit max | 18446744073709551615 | BigInteger/string, không Long |
| Decimal | 1234567890.123456789 | BigDecimal giữ scale/precision nếu nguồn là decimal |
| Timestamp nano | 2026-12-07T08:00:00.123456789Z | Instant giữ phần nano |
| Negative epoch | Trước 1970 | Instant vẫn đúng sau chuyển đổi |

### 14.2. Unit test converter

Kiểm tra converter với null, type không hợp lệ, overflow và decimal có phần lẻ. Ví dụ:

~~~java
assertEquals(42L, asNullableLong(42));
assertNull(asNullableLong(null));
assertThrows(
    ArithmeticException.class,
    () -> asNullableLong(new BigDecimal("42.5"))
);
assertThrows(
    ArithmeticException.class,
    () -> asNullableLong(new BigInteger("9223372036854775808"))
);
~~~

### 14.3. Integration test theo phiên bản server

- V1: kiểm tra nhiều series, tags, QueryResult.error, values có NULL và mapper annotations.
- V2: kiểm tra nhiều FluxTable/group key, getTime(), getValueByKey(), pivot() và POJO mapping.
- V3: kiểm tra queryRows, queryPoints, timestamp nanoseconds, SQL NULL, field absent và Arrow batch validity.

Đừng chỉ mock một Map. Integration test phải xác nhận server và client thực sự trả cùng kiểu/null semantics mà converter mong đợi.

## 15. Lab: ánh xạ CPU query sang DTO ở ba thế hệ

### Bước 1. Tạo hợp đồng DTO

Dùng CpuSample với Instant, String, Double, Long và Boolean. Các field có thể thiếu dùng wrapper.

### Bước 2. V1 — QueryResult mapper

1. Chạy InfluxQL SELECT time, host, usage_user, read_bytes FROM cpu.
2. Đánh dấu time/tag/field bằng annotation của v1 client.
3. Gọi InfluxDBResultMapper.toPOJO().
4. Thử một host có read_bytes thiếu và xác minh DTO giữ null.
5. Thử query trả nhiều host và xác minh mapper nhận tất cả series.

### Bước 3. V2 — FluxRecord và POJO

1. Query Flux raw với host, _time, _field, _value.
2. Duyệt tất cả FluxTable và đọc getValues().
3. Dùng pivot() để tạo cột usage_user và read_bytes.
4. Map bằng QueryApi.query(flux, CpuFluxDto.class) hoặc converter thủ công.
5. Thử NULL và chuỗi rỗng trong response CSV.

### Bước 4. V3 — queryRows và PointValues

1. Chạy SQL với alias ổn định.
2. Đọc bằng queryRows() và map theo column name.
3. Đọc lại cùng dữ liệu bằng queryPoints() và typed getters.
4. So sánh timestamp nanoseconds và các kiểu số.
5. Đóng stream bằng try-with-resources.

### Bước 5. Thử dữ liệu biên

Chạy test cho integer lớn hơn 2^53, null, false, empty string, timestamp có nanosecond và field không có trong schema. Xác minh DTO không làm tròn số hoặc gán default sai.

### Bước 6. Tiêu chí hoàn thành

- Giải thích được cấu trúc QueryResult, FluxTable/FluxRecord và v3 row APIs.
- Map được tag, field và timestamp sang DTO.
- Phân biệt null, absent column, empty string và no rows.
- Bảo toàn Long/BigInteger/BigDecimal theo schema.
- Dùng streaming cho kết quả lớn và đóng resource đúng cách.
- Có unit test converter và integration test cho đúng server version.

## 16. Checklist trước khi đưa mapper vào production

- [ ] Query projection và alias là hợp đồng rõ ràng.
- [ ] DTO dùng wrapper cho giá trị có thể NULL.
- [ ] Mapper kiểm tra lỗi query trước khi đọc rows.
- [ ] V1 duyệt mọi Result và Series.
- [ ] V2 duyệt mọi FluxTable và hiểu group key.
- [ ] V3 chọn queryRows/queryPoints/queryBatches theo shape dữ liệu.
- [ ] Map dùng containsKey() khi cần phân biệt absent và null.
- [ ] Empty string được giữ khác NULL.
- [ ] Không ép mọi Number sang Double.
- [ ] Integer dùng Long/BigInteger; decimal dùng BigDecimal khi cần.
- [ ] Unsigned 64-bit không bị ép vào signed Long.
- [ ] Timestamp có unit/timezone rõ ràng và giữ nanosecond khi cần.
- [ ] Arrow vector kiểm tra validity/null trước khi đọc.
- [ ] Stream/Flight/Arrow resources được đóng.
- [ ] Schema evolution và field mới có chiến lược tương thích.
- [ ] Unit/integration tests có giá trị biên, NULL và nhiều series/group.

## 17. Câu hỏi tự kiểm tra

1. **V1 QueryResult có những tầng nào?** QueryResult → Result → Series → columns/values.
2. **Tag trong v1 Series nằm ở đâu?** Trong map Series.tags, tách khỏi row field values.
3. **V1 ResultMapper dùng annotation nào cho timestamp?** TimeColumn.
4. **Vì sao DTO dùng Long thay vì long?** Long biểu diễn được NULL.
5. **FluxTable khác FluxRecord thế nào?** FluxTable là nhóm bảng có group key; FluxRecord là một row/tuple trong table.
6. **FluxRecord.getValueByKey() trả kiểu gì?** Object nullable.
7. **Vì sao phải duyệt mọi FluxTable?** Các group key khác nhau có thể tạo nhiều table.
8. **Flux CSV biểu diễn NULL thế nào?** Giá trị rỗng là NULL nếu không có annotation null riêng; empty string có thể là giá trị hợp lệ.
9. **V3 queryRows() trả gì?** Stream các Map từ tên cột sang Object.
10. **V3 queryPoints() trả gì?** Stream PointValues với typed getters cho tag, field và timestamp.
11. **V3 query() timestamp có đơn vị gì?** Nanoseconds từ Unix epoch.
12. **Vì sao không chuyển int64 sang Double?** Double không biểu diễn chính xác mọi integer lớn hơn 2^53.
13. **Vì sao Number.longValue() nguy hiểm?** Có thể cắt phần thập phân hoặc tràn mà không báo lỗi.
14. **Vì sao queryRows Map cần containsKey()?** Để phân biệt cột không có với cột có giá trị null.
15. **Arrow vector kiểm tra NULL bằng gì?** Kiểm tra validity, ví dụ isNull(index), trước khi đọc giá trị.
16. **InfluxDB 3 có ghi field null như SQL NULL không?** Không; field null trong Point bị bỏ qua khi ghi.
17. **Khi nào nên dùng streaming?** Khi kết quả lớn, tránh giữ toàn bộ rows trong heap.

## 18. Tài liệu tham khảo chính thức

- [InfluxDB v1 Java client — QueryResult mapper to POJO](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md): InfluxDBResultMapper, Measurement, Column, TimeColumn và giới hạn mapping.
- [InfluxDB v1 Java client — Repository](https://github.com/influxdata/influxdb-java): cấu trúc QueryResult, synchronous/streaming query và API v1.
- [InfluxDB 2 Java client — QueryApi](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html): query Flux thành FluxTable, map POJO và async stream.
- [InfluxDB 2 Java client — FluxRecord](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxRecord.html): nullable getters, Instant time, getValues/getRow.
- [InfluxDB 2 Java client — FluxTable](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxTable.html): columns, group key và records.
- [Flux annotated CSV specification](https://github.com/influxdata/flux/blob/master/docs/SPEC.md): datatype, group/default/null annotations và kiểu Flux.
- [InfluxDB 3 Java client — InfluxDBClient API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html): query, queryRows, queryPoints, queryBatches và stream lifecycle.
- [InfluxDB 3 Java client — PointValues API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/PointValues.html): typed getters, nullable fields, timestamp nanoseconds và field type.
- [InfluxDB 3 Java client — Java guide](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): ví dụ query SQL/InfluxQL, Object[] và PointValues.
- [Apache Arrow Java vectors](https://arrow.apache.org/java/current/reference/org.apache.arrow.vector/org/apache/arrow/vector/package-summary.html): vector types, nullable values và decimal/timestamp vectors.

**Kết quả cần nhớ:** DTO phải phản ánh đúng hợp đồng query và giữ được trạng thái thiếu dữ liệu. Dùng wrapper cho NULL, đọc theo tên cột khi schema có thể đổi, giữ integer/decimal theo kiểu chính xác, chuyển timestamp theo đúng đơn vị và duyệt đầy đủ các series/table/batch. V1, v2 và v3 có result shape khác nhau; hãy viết adapter riêng cho mỗi client rồi trả về DTO thuần Java.
