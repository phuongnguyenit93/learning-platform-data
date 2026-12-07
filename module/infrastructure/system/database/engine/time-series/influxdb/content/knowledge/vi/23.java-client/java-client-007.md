# Truy vấn Flux với client InfluxDB 2.x và đọc nhiều bảng

> **Chương:** Java Client. **Phạm vi:** Dùng Java Client 2.x để gửi truy vấn Flux tới InfluxDB OSS 2.x, nhận kết quả gồm nhiều Flux table, đọc group key và records, rồi chọn cách tiêu thụ đồng bộ hoặc streaming. Ví dụ dùng `com.influxdb:influxdb-client-java:8.0.0` và Java 17+. Bài tập trung vào query API và mô hình kết quả; không đi sâu vào ghi dữ liệu hoặc quản trị bucket.

## 1. Vì sao một truy vấn có thể trả về nhiều bảng?

Flux không trả về một danh sách phẳng các điểm theo mặc định. Dữ liệu Flux được tổ chức thành **stream of tables**. Mỗi table chứa các record có cùng cấu trúc cột và cùng giá trị trên các cột thuộc group key.

Ví dụ bucket `telegraf` chứa:

- Measurement `cpu`, các field như `usage_user`, `usage_system`.
- Measurement `mem`, các field như `used_percent`, `available`.
- Tag `host` phân biệt các máy chủ.

Khi truy vấn nhiều measurement và nhiều host, Flux có thể tạo một table cho mỗi tổ hợp group key. Vì vậy, một query có thể trả nhiều bảng dù chỉ đọc một bucket.

Trong Java Client:

- `List<FluxTable>` là toàn bộ tập bảng kết quả của một query đồng bộ.
- `FluxTable` là metadata của một bảng, có columns, group key và records.
- `List<FluxRecord>` là các hàng/record thuộc một bảng.
- `FluxRecord` là một hàng kết quả, thường đại diện cho một điểm sau các phép biến đổi Flux.

**Flux table không phải measurement, bucket hoặc table vật lý của database.** Đây là đơn vị phân nhóm trong kết quả truy vấn. Một measurement có thể sinh nhiều Flux table theo host, tag và field; ngược lại, `group()` có thể gộp dữ liệu từ nhiều measurement vào một Flux table nếu schema phù hợp.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Cài đúng Java Client 2.x và tạo `InfluxDBClient`.
- Viết Flux query trả nhiều nhóm dữ liệu.
- Dùng `QueryApi.query()` để nhận `List<FluxTable>`.
- Duyệt `FluxTable`, `FluxColumn`, `FluxRecord` và đọc group key.
- Phân biệt group key columns với giá trị group key trong records.
- Dùng streaming API cho kết quả lớn và xử lý callback lỗi/hoàn tất.
- Điều chỉnh `group()`, `sort()` và `pivot()` để tạo cấu trúc kết quả phù hợp.
- Xử lý token, organization, bucket, timeout và lỗi query.

## 2. Phiên bản Java Client và khả năng tương thích

### 2.1. Chọn artifact cho InfluxDB 2.x

Java Client chính thức cho InfluxDB 2.x và Flux là `influxdb-client-java`. Ví dụ trong bài dùng bản phát hành `8.0.0`:

**Maven**

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
```

**Gradle**

```kotlin
dependencies {
    implementation("com.influxdb:influxdb-client-java:8.0.0")
}
```

Java Client 7.x trở lên yêu cầu JDK 17. Nếu ứng dụng còn dùng JDK 8 hoặc 11, cần chọn nhánh client cũ tương thích và kiểm tra changelog tương ứng; không lấy ví dụ 8.0.0 rồi kỳ vọng chạy trên JDK cũ.

### 2.2. Phân biệt Java Client 2.x với Java Client 3.x

`influxdb-client-java` là client cho InfluxDB 2.x, dùng API `/api/v2/` và Flux. InfluxDB 3 có client riêng. InfluxDB 3 Core không hỗ trợ truy vấn dữ liệu bằng `/api/v2/query`, nên Java Client 2.x không phải lựa chọn để query dữ liệu Core 3.

| Máy chủ | Client phù hợp cho query |
|---|---|
| InfluxDB OSS 2.x | Java Client 2.x (`influxdb-client-java`) và Flux |
| InfluxDB 1.8 với Flux endpoint tương thích được bật | Java Client 2.x có cấu hình tương thích phù hợp |
| InfluxDB 3 Core/Enterprise | InfluxDB 3 client và giao thức/query API được hỗ trợ bởi v3 |

Đừng suy ra rằng vì InfluxDB 3 hỗ trợ một số endpoint tương thích v2 cho ghi dữ liệu nên endpoint query v2 cũng hoạt động. Tài liệu Core nêu rõ `/api/v2/query` và các công cụ v2 liên quan không query được dữ liệu lưu trong Core.

## 3. Mô hình dữ liệu Flux: stream, table, group key và record

### 3.1. Stream of tables

Một Flux query tạo ra một stream gồm không hoặc nhiều table. Mỗi table gồm:

- **Columns:** tên cột và kiểu dữ liệu.
- **Group key:** tập con các cột xác định nhóm của table.
- **Records:** các hàng có cùng bộ cột.

Tất cả record trong cùng một table có cùng giá trị cho từng cột thuộc group key. Ví dụ group key `[ _measurement, host, _field ]` có thể tạo các nhóm:

| Table | `_measurement` | `host` | `_field` |
|---:|---|---|---|
| 0 | cpu | server-01 | usage_user |
| 1 | cpu | server-02 | usage_user |
| 2 | mem | server-01 | used_percent |
| 3 | mem | server-02 | used_percent |

Mỗi nhóm ở trên là một Flux table. Mỗi table có thể chứa nhiều record theo thời gian.

### 3.2. Group key không phải chỉ là danh sách tag

Group key là tập cột do Flux data model quy định. Nó có thể gồm:

- Các tag như `host`, `region`, `sensor_id`.
- `_measurement` và `_field`.
- Các cột thời gian/ranh giới cửa sổ như `_start`, `_stop`, tùy pipeline.
- Những cột khác mà query chủ động đưa vào group key.

`FluxTable.getGroupKey()` trả về danh sách `FluxColumn` mô tả các cột group key. Nó không trả một map trực tiếp chứa giá trị group key của table. Để đọc giá trị thực tế, lấy một record trong table rồi gọi `getValueByKey(column.getLabel())`; mọi record trong table có cùng giá trị ở các cột group key.

### 3.3. FluxRecord là một hàng

`FluxRecord` cung cấp các cách đọc thường dùng:

| Java method | Giá trị |
|---|---|
| `getTime()` | Timestamp dạng `Instant` |
| `getValue()` | Giá trị của `_value` |
| `getValueByKey("_value")` | Giá trị theo tên cột |
| `getValueByKey("host")` | Giá trị tag/cột `host` |
| `getValues()` | Map toàn bộ cột và giá trị của record |
| `getMeasurement()` | Giá trị `_measurement` |
| `getField()` | Giá trị `_field` |
| `getTable()` | Chỉ số table chứa record trong kết quả Flux |

`getValue()` và `getValueByKey()` trả `Object`, không bảo đảm luôn là `Double`. Tùy kiểu field, giá trị có thể là `Double`, `Long`, `Boolean`, `String` hoặc kiểu tương ứng. Nếu cần số học, kiểm tra `instanceof Number` trước khi chuyển kiểu.

## 4. Viết Flux query trả nhiều bảng

### 4.1. Truy vấn nhiều measurement và host

Giả sử bucket `telegraf` có measurement `cpu` và `mem`, cùng tag `host`. Ta cần đọc CPU user và tỷ lệ memory đã dùng của tất cả host:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        (r._measurement == "cpu" and r._field == "usage_user") or
        (r._measurement == "mem" and r._field == "used_percent")
    )
    |> group(columns: ["_measurement", "host", "_field"])
    |> sort(columns: ["_time"])
```

`group()` đặt group key thành tổ hợp `_measurement`, `host`, `_field`. Mỗi tổ hợp có dữ liệu tạo một table. `sort()` được đặt sau `group()` vì `group()` không bảo đảm thứ tự record.

### 4.2. Truy vấn nhiều cảm biến trong một measurement

Ví dụ bucket `iot` có measurement `environment`, tag `room`, `sensor_id`, field `temp`, `hum`:

```flux
from(bucket: "iot")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r._field == "temp" or r._field == "hum")
    |> group(columns: ["room", "sensor_id", "_field"])
    |> sort(columns: ["_time"])
```

Kết quả có thể có một table cho nhiệt độ và một table cho độ ẩm của từng cảm biến. Không giả định một table tương ứng với một sensor; field cũng là thành phần của group key nên cùng sensor có thể tạo nhiều table.

### 4.3. Dự đoán số table

Với group key gồm `host`, `_measurement`, `_field`, số table thực tế tối đa bị giới hạn bởi số tổ hợp giá trị có dữ liệu:

\[
\text{table count} \leq
|\text{host}| \times |\text{measurement}| \times |\text{field}|
\]

Đây là giới hạn trên theo tích các cardinality; không phải mọi tổ hợp đều nhất thiết tồn tại. Khi thêm tag vào group key, số table có thể tăng mạnh. Khi đọc kết quả, nên đo `tables.size()` và số record từng table thay vì suy đoán từ số measurement.

## 5. Kết nối và query đồng bộ bằng Java Client

### 5.1. Tạo client an toàn

Ví dụ dưới đây đọc cấu hình từ environment variables, tránh ghi token vào source code:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;

public final class InfluxConnection {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        String token = System.getenv("INFLUX_TOKEN");
        String org = System.getenv("INFLUX_ORG");

        if (url == null || token == null || org == null) {
            throw new IllegalStateException(
                "Set INFLUX_URL, INFLUX_TOKEN and INFLUX_ORG"
            );
        }

        try (InfluxDBClient client = InfluxDBClientFactory.create(
                url, token.toCharArray(), org)) {

            QueryApi queryApi = client.getQueryApi();
            System.out.println("InfluxDB reachable: " + client.ping());
        }
    }
}
```

`InfluxDBClient` triển khai `AutoCloseable`; dùng try-with-resources để đóng HTTP client và các tài nguyên liên quan. Một client có thể được dùng lại cho nhiều query trong suốt vòng đời ứng dụng; không tạo/đóng một client mới cho từng record.

### 5.2. QueryApi.query() trả List<FluxTable>

Ví dụ query và duyệt toàn bộ bảng:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;
import com.influxdb.query.FluxColumn;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

import java.util.List;

public final class ReadMultipleTables {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        String token = System.getenv("INFLUX_TOKEN");
        String org = System.getenv("INFLUX_ORG");

        if (url == null || token == null || org == null) {
            throw new IllegalStateException(
                "Set INFLUX_URL, INFLUX_TOKEN and INFLUX_ORG"
            );
        }

        String flux = """
            from(bucket: "telegraf")
                |> range(start: -1h)
                |> filter(fn: (r) =>
                    (r._measurement == "cpu" and r._field == "usage_user") or
                    (r._measurement == "mem" and r._field == "used_percent")
                )
                |> group(columns: ["_measurement", "host", "_field"])
                |> sort(columns: ["_time"])
            """;

        try (InfluxDBClient client = InfluxDBClientFactory.create(
                url, token.toCharArray(), org)) {

            QueryApi queryApi = client.getQueryApi();
            List<FluxTable> tables = queryApi.query(flux, org);

            System.out.println("Number of Flux tables: " + tables.size());

            for (int tableIndex = 0; tableIndex < tables.size(); tableIndex++) {
                FluxTable table = tables.get(tableIndex);
                List<FluxColumn> groupKey = table.getGroupKey();
                List<FluxRecord> records = table.getRecords();

                System.out.println("Table #" + tableIndex);
                System.out.println("Group key columns:");
                groupKey.forEach(column ->
                    System.out.println("  " + column.getLabel())
                );

                if (!records.isEmpty()) {
                    FluxRecord first = records.get(0);
                    System.out.println("Group key values:");
                    for (FluxColumn column : groupKey) {
                        String label = column.getLabel();
                        System.out.println(
                            "  " + label + " = " + first.getValueByKey(label)
                        );
                    }
                }

                for (FluxRecord record : records) {
                    Object rawValue = record.getValueByKey("_value");
                    System.out.printf(
                        "  time=%s measurement=%s host=%s field=%s value=%s%n",
                        record.getTime(),
                        record.getMeasurement(),
                        record.getValueByKey("host"),
                        record.getField(),
                        rawValue
                    );
                }
            }
        }
    }
}
```

Luồng xử lý:

1. `queryApi.query(flux, org)` gửi Flux tới InfluxDB và chờ kết quả.
2. Kết quả được ánh xạ thành `List<FluxTable>`.
3. Mỗi `FluxTable` có metadata group key và danh sách records.
4. `getGroupKey()` cho biết **tên cột** phân nhóm.
5. Record đầu tiên được dùng để đọc **giá trị group key**; các record còn lại trong table có cùng giá trị ở các cột đó.
6. `getValueByKey()` đọc cột theo tên, tránh phụ thuộc thứ tự cột trong CSV.

Nếu `tables` rỗng, query không trả table nào trong khoảng thời gian và điều kiện filter đó. Nếu table tồn tại nhưng `getRecords()` rỗng, không được giả định có thể lấy record đầu tiên; luôn kiểm tra trước khi đọc group key values.

### 5.3. Đọc toàn bộ map của record

Khi chưa biết đầy đủ schema hoặc cần debug:

```java
for (FluxTable table : tables) {
    for (FluxRecord record : table.getRecords()) {
        System.out.println(record.getValues());
    }
}
```

Map thường chứa các cột như `_start`, `_stop`, `_time`, `_measurement`, `_field`, `_value` và tag. Tập cột cụ thể phụ thuộc Flux pipeline. Không hard-code vị trí cột trong `getRow()` hoặc `getValueByIndex()` nếu query có thể thay đổi schema; ưu tiên `getValueByKey()`.

## 6. Hiểu group key khi đọc nhiều bảng

### 6.1. Liệt kê tên cột group key

`FluxTable.getGroupKey()` trả `List<FluxColumn>`. Mỗi `FluxColumn` mô tả một cột, có `getLabel()`, `getDataType()`, `getIndex()` và `isGroup()`.

Ví dụ:

```java
for (FluxColumn column : table.getGroupKey()) {
    System.out.printf(
        "label=%s, type=%s, index=%d, isGroup=%s%n",
        column.getLabel(),
        column.getDataType(),
        column.getIndex(),
        column.isGroup()
    );
}
```

Không nhầm `FluxColumn.getDefaultValue()` với giá trị group key của một table. Giá trị group key thực tế phải đọc từ record thuộc table đó.

### 6.2. Dùng record đầu tiên để lấy group key values

Vì mọi record trong một table có cùng giá trị group key, chỉ cần đọc record đầu tiên:

```java
FluxRecord first = table.getRecords().get(0);

for (FluxColumn keyColumn : table.getGroupKey()) {
    String keyName = keyColumn.getLabel();
    Object keyValue = first.getValueByKey(keyName);
    System.out.println(keyName + " = " + keyValue);
}
```

Đây là cách lấy metadata của từng nhóm trước khi xử lý record. Hãy kiểm tra `getRecords().isEmpty()` trước đoạn code trên.

### 6.3. Không coi table index là ID bền vững

`FluxRecord.getTable()` trả chỉ số table chứa record trong kết quả query hiện tại. Có thể dùng để debug hoặc phân biệt nhóm trong một lần streaming query. Không dùng chỉ số này làm khóa nghiệp vụ hoặc lưu lâu dài: thứ tự và số lượng table có thể đổi khi dữ liệu, filter hoặc group key thay đổi.

## 7. Đọc nhiều bảng bằng streaming API

### 7.1. Khi nào nên streaming?

`QueryApi.query(String, String)` ánh xạ toàn bộ response vào `List<FluxTable>`. Javadoc chính thức lưu ý cách đồng bộ này không dành cho kết quả lớn; với kết quả lớn nên dùng overload streaming:

```java
queryApi.query(
    flux,
    org,
    (cancellable, record) -> {
        // Called for each FluxRecord.
    },
    error -> {
        // Called when the query fails.
    },
    () -> {
        // Called after successful completion.
    }
);
```

Streaming giúp ứng dụng xử lý từng record khi response đến, thay vì giữ toàn bộ `List<FluxTable>` trong bộ nhớ. Trong callback, record vẫn có các method như `getTable()`, `getTime()`, `getMeasurement()`, `getField()`, `getValue()` và `getValues()`.

### 7.2. Ví dụ streaming có chờ hoàn tất

API streaming là bất đồng bộ. Nếu đóng client ngay sau khi gọi `query()`, ứng dụng có thể kết thúc trước khi callback xử lý xong. Dùng `CountDownLatch` hoặc cơ chế đồng bộ tương đương khi luồng gọi cần đợi kết quả:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;
import com.influxdb.query.FluxRecord;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class StreamFluxRecords {

    public static void main(String[] args) throws InterruptedException, TimeoutException {
        String url = System.getenv("INFLUX_URL");
        String token = System.getenv("INFLUX_TOKEN");
        String org = System.getenv("INFLUX_ORG");

        if (url == null || token == null || org == null) {
            throw new IllegalStateException(
                "Set INFLUX_URL, INFLUX_TOKEN and INFLUX_ORG"
            );
        }

        String flux = """
            from(bucket: "telegraf")
                |> range(start: -24h)
                |> filter(fn: (r) => r._measurement == "cpu")
                |> filter(fn: (r) => r._field == "usage_user")
                |> group(columns: ["host", "_field"])
                |> sort(columns: ["_time"])
            """;

        CountDownLatch finished = new CountDownLatch(1);

        try (InfluxDBClient client = InfluxDBClientFactory.create(
                url, token.toCharArray(), org)) {

            QueryApi queryApi = client.getQueryApi();

            queryApi.query(
                flux,
                org,
                (cancellable, record) -> {
                    Object value = record.getValueByKey("_value");
                    System.out.printf(
                        "table=%d host=%s time=%s value=%s%n",
                        record.getTable(),
                        record.getValueByKey("host"),
                        record.getTime(),
                        value
                    );
                },
                error -> {
                    System.err.println("Flux query failed: " + error.getMessage());
                    finished.countDown();
                },
                () -> {
                    System.out.println("Flux query completed");
                    finished.countDown();
                }
            );

            if (!finished.await(2, TimeUnit.MINUTES)) {
                throw new TimeoutException("Flux query did not finish in time");
            }
        }
    }
}
```

Trong streaming callback, `record.getTable()` giúp nhận biết table index của record. Nếu cần group metadata theo từng table, có thể gom các giá trị tag/field từ `record.getValues()` theo khóa ứng dụng như `_measurement`, `host`, `_field`. Streaming callback không cung cấp trực tiếp một `FluxTable` hoàn chỉnh với `getGroupKey()` như API đồng bộ.

### 7.3. Giữ callback ngắn và có kiểm soát

Callback chạy trong luồng xử lý response. Tránh thực hiện thao tác chặn lâu như gọi HTTP bên ngoài, ghi file lớn hoặc tính toán nặng ngay trong `onNext`. Nếu cần xử lý nặng, đẩy record vào queue có giới hạn và xử lý ở worker riêng; phải có chính sách backpressure, lỗi và dừng queue để tránh tăng bộ nhớ không kiểm soát.

Nếu chỉ cần một phần kết quả, API truyền `cancellable` để ứng dụng có thể hủy query. Khi dùng khả năng hủy, hãy bảo đảm đường thoát ứng dụng và tài nguyên đồng bộ vẫn được giải phóng đúng cách.

## 8. Điều khiển số lượng Flux table bằng group() và pivot()

### 8.1. Giữ riêng từng host/measurement/field

Để ứng dụng xử lý riêng từng nhóm, giữ group key rõ ràng:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) => r._field == "usage_user" or r._field == "usage_system")
    |> group(columns: ["host", "_field"])
```

Mỗi host và field tạo nhóm riêng. Java có thể duyệt table và ghi log/tính toán theo group key tương ứng.

### 8.2. Gộp tất cả table thành một table

Nếu cần một table logic cho toàn bộ stream, dùng:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> group()
    |> sort(columns: ["_time"])
```

`group()` không truyền `columns` tương đương `group(columns: [])`; Flux gộp các table đầu vào thành một table có group key rỗng. Hãy bảo đảm các bảng có schema tương thích và cân nhắc chi phí khi gộp lượng dữ liệu lớn. Sau `group()`, thứ tự không được bảo đảm, vì vậy thêm `sort()` nếu cần thứ tự theo thời gian.

### 8.3. Pivot field thành cột

InfluxDB thường trả field theo dạng hàng với `_field` và `_value`. Nếu muốn một hàng thời gian có cột `usage_user` và `usage_system`, dùng `pivot()`:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) =>
        r._field == "usage_user" or r._field == "usage_system"
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
```

Sau pivot, mỗi record có thể có các cột field riêng. Java đọc bằng `getValueByKey("usage_user")` và `getValueByKey("usage_system")`. Giá trị thiếu ở một field có thể là null; không ép kiểu trực tiếp nếu chưa kiểm tra null.

### 8.4. Union không đồng nghĩa gộp thành một table

`union()` kết hợp các stream đầu vào, nhưng group key vẫn quyết định cách chia table. Nếu dùng `union()` để kết hợp hai measurement hoặc hai query nhánh, kết quả vẫn có thể là nhiều Flux table. Dùng `group()` sau `union()` nếu thực sự muốn đổi cấu trúc nhóm; dùng `pivot()` nếu cần chuyển field từ hàng thành cột.

## 9. Chuyển giá trị Flux sang kiểu Java

### 9.1. Xử lý kiểu số an toàn

Ví dụ:

```java
Object raw = record.getValueByKey("_value");

if (raw instanceof Number number) {
    double value = number.doubleValue();
    System.out.println("numeric value = " + value);
} else if (raw == null) {
    System.out.println("value is null");
} else {
    System.out.println("non-numeric value = " + raw);
}
```

Không giả định mọi `_value` là `Double`. Field integer có thể được ánh xạ thành `Long`; field boolean/string có kiểu tương ứng.

### 9.2. Timestamp và timezone

`FluxRecord.getTime()` trả `java.time.Instant`. Đây là thời điểm tuyệt đối theo UTC, không phải chuỗi thời gian local của máy chạy Java. Khi hiển thị cho người dùng, chuyển sang `ZoneId` phù hợp ở tầng trình bày:

```java
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

String localTime = DateTimeFormatter.ISO_LOCAL_DATE_TIME
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .format(record.getTime());
```

Giữ `Instant` trong tầng xử lý để tránh lỗi timezone và daylight saving khi so sánh, sắp xếp hoặc tính khoảng thời gian.

### 9.3. Đọc tag và field

Các tag thường là cột như `host`, `region`, `sensor_id`; field thường xuất hiện trong `_field`/`_value`. Khi cần phân biệt dữ liệu:

- `record.getMeasurement()` đọc `_measurement`.
- `record.getField()` đọc `_field`.
- `record.getValue()` đọc `_value`.
- `record.getValueByKey("host")` đọc tag `host`.

Nếu pipeline đã `pivot()` hoặc `keep()`/`drop()` cột, cấu trúc kết quả thay đổi. Hãy đọc đúng tên cột còn lại sau các phép biến đổi, không mặc định `_field` và `_value` luôn có mặt.

## 10. Parameter, bảo mật và tính đúng đắn của query

### 10.1. Không nối dữ liệu người dùng trực tiếp vào Flux

Không tạo query bằng cách nối chuỗi tùy tiện từ HTTP request, form hoặc input người dùng:

```java
// Không làm như vậy với input chưa xác thực.
String flux = "from(bucket: \"" + userBucket + "\") |> range(start: -1h)";
```

Nếu `userBucket` chứa dấu ngoặc kép hoặc biểu thức Flux, query có thể sai hoặc bị thay đổi ngoài ý muốn. Dùng allowlist bucket/measurement/tag hợp lệ, validate kiểu và giới hạn miền giá trị trước khi tạo query.

### 10.2. Parameterized Flux trong Java Client

Java Client có overload `query(query, org, params)` cho parameterized Flux. Tuy nhiên, Javadoc hiện hành ghi rõ tham số query này hiện chỉ được hỗ trợ trên InfluxDB Cloud. Không mặc định API đó hoạt động trên mọi InfluxDB OSS 2.x version.

Nếu triển khai OSS 2.x, kiểm tra tài liệu đúng server/client version trước khi dùng. Với cấu hình động, ưu tiên các giá trị allowlist và một hàm tạo literal Flux có kiểm thử; không xem việc thay chuỗi đơn giản là parameter binding.

### 10.3. Token và quyền

Token dùng để query cần quyền read trên bucket nguồn. Không dùng token admin cho ứng dụng chỉ đọc. Khuyến nghị:

- Lưu token trong secret manager hoặc biến môi trường của runtime.
- Không commit token vào Git hoặc đưa token vào log.
- Dùng HTTPS/TLS khi kết nối qua mạng.
- Chỉ cấp quyền read cho bucket cần thiết.
- Tạo token riêng theo ứng dụng/môi trường để có thể thu hồi độc lập.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `tables.size()` lớn hơn số measurement | Group key chia thêm theo host/tag/field | Kiểm tra `getGroupKey()` và các cột trong `group()` |
| Một measurement có nhiều Flux table | Nhiều series/tag combination hoặc field group | Đọc từng `FluxTable`, không gắn một table với một measurement |
| Kết quả chỉ có một table | Query dùng `group()` hoặc group key đã bị xóa | Kiểm tra `group`, `keep`, `drop`, `pivot` |
| Không có record trong một table | Table rỗng hoặc điều kiện filter không tạo điểm | Kiểm tra `getRecords().isEmpty()` và time range |
| Record không có `host` | Query đã bỏ cột hoặc measurement không có tag đó | Kiểm tra schema/Flux pipeline trước khi đọc cột |
| `ClassCastException` khi đọc `_value` | Field không phải kiểu `Double` | Kiểm tra `instanceof Number`, Boolean hoặc String |
| Query đồng bộ dùng nhiều bộ nhớ | `query()` nạp toàn bộ `List<FluxTable>` | Chuyển sang streaming API |
| Streaming không xử lý xong | Client bị đóng hoặc chương trình kết thúc trước callback | Chờ `onComplete`/`onError` bằng latch hoặc cơ chế tương đương |
| Callback lỗi nhưng không thấy stack trace | Chưa khai báo `onError` hoặc không log lỗi | Cung cấp callback lỗi và ghi đầy đủ nguyên nhân |
| Dữ liệu hiển thị sai thứ tự | `group()` không bảo đảm sort order | Thêm `sort(columns: ["_time"])` sau `group()` |
| 401 Unauthorized | Token sai/hết hạn hoặc gửi sai | Kiểm tra secret và cấu hình token |
| 403 Forbidden | Token không có quyền read bucket | Cấp quyền read tối thiểu cho bucket nguồn |
| Flux compile error | Sai tên bucket/cột, thiếu ngoặc hoặc sai cú pháp | Chạy query trên Data Explorer/CLI trước khi nhúng vào Java |
| Query API không hoạt động với InfluxDB 3 Core | Dùng Java Client 2.x `/api/v2/query` cho Core | Dùng InfluxDB 3 client và query API v3 |

## 12. Lab: đọc nhiều Flux table từ CPU và memory

Lab giả định:

- InfluxDB OSS 2.x đang chạy tại `http://localhost:8086`.
- Organization là `operations`.
- Bucket `telegraf` có dữ liệu CPU và memory.
- Tag `host` phân biệt máy.
- Field CPU `usage_user`, field memory `used_percent`.
- Token có quyền read bucket `telegraf`.

### Bước 1 — Thiết lập biến môi trường

PowerShell:

```powershell
$env:INFLUX_URL = "http://localhost:8086"
$env:INFLUX_ORG = "operations"
$env:INFLUX_TOKEN = "<READ_TOKEN>"
```

Thay `<READ_TOKEN>` bằng token thực trong terminal cá nhân. Không lưu token này trong file Java hoặc repository.

### Bước 2 — Chạy Flux query độc lập trước

Trong Data Explorer hoặc `influx query`:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        (r._measurement == "cpu" and r._field == "usage_user") or
        (r._measurement == "mem" and r._field == "used_percent")
    )
    |> group(columns: ["_measurement", "host", "_field"])
    |> sort(columns: ["_time"])
```

Xác minh query có dữ liệu trước khi chuyển sang Java. Nếu một measurement không có trong bucket, kết quả sẽ không có nhóm tương ứng.

### Bước 3 — Tạo Java class

Lưu mã `ReadMultipleTables.java` từ mục 5.2 vào project Maven/Gradle đã thêm dependency 8.0.0.

### Bước 4 — Chạy chương trình

Chạy class từ IDE hoặc build tool. Chương trình phải:

1. Kết nối bằng URL/token/org.
2. In số lượng Flux table.
3. In tên cột group key và giá trị group key.
4. In timestamp, measurement, host, field và value của từng record.
5. Đóng client sau khi hoàn tất.

### Bước 5 — Thay đổi cách group

Thử query với:

```flux
|> group(columns: ["host"])
```

Sau đó thử:

```flux
|> group()
```

So sánh `tables.size()` và group key columns trong Java. Giải thích vì sao group key khác nhau làm thay đổi số bảng dù dữ liệu nguồn không đổi.

### Bước 6 — Thử streaming

Thay đoạn `List<FluxTable>` bằng ví dụ streaming ở mục 7.2. Quan sát record đến qua callback và xác minh chương trình chỉ đóng client sau khi callback hoàn tất.

## 13. Bài tập củng cố

### Bài 1 — Phân biệt FluxTable và measurement

Một query chỉ lọc measurement `cpu` nhưng trả 12 `FluxTable`. Điều này có nhất thiết là lỗi không?

**Đáp án:** Không. Các table có thể được chia theo host, field và tag combination trong group key. Measurement không phải đơn vị tương đương với Flux table.

### Bài 2 — Đọc group key

`table.getGroupKey()` trả các cột `host`, `_field`, `_measurement`. Muốn biết table hiện tại thuộc host nào, đọc ở đâu?

**Đáp án:** Lấy record đầu tiên của table sau khi kiểm tra danh sách không rỗng, rồi gọi `getValueByKey("host")`. Group key metadata chỉ cho biết tên cột.

### Bài 3 — Chọn query API

Query trả hàng triệu record. Nên dùng `query(flux, org)` hay overload streaming?

**Đáp án:** Dùng streaming overload với `onNext`, `onError`, `onComplete`; query đồng bộ giữ toàn bộ `List<FluxTable>` và không được thiết kế cho kết quả lớn.

### Bài 4 — Gộp table

Muốn gộp các table thành một table logic có group key rỗng, dùng hàm nào?

**Đáp án:** `group()` hoặc `group(columns: [])`. Sau khi group, thêm `sort()` nếu cần thứ tự.

### Bài 5 — Đọc số an toàn

`record.getValueByKey("_value")` trả về `Object`. Có thể cast thẳng sang `Double` không?

**Đáp án:** Không. Field có thể là `Long`, `Double`, Boolean hoặc String. Kiểm tra kiểu trước khi chuyển.

### Bài 6 — Client version

Có thể dùng Java Client 2.x để query dữ liệu InfluxDB 3 Core qua `/api/v2/query` không?

**Đáp án:** Không. Dùng client InfluxDB 3 và query API được hỗ trợ bởi v3.

### Bài 7 — Sort sau group

Vì sao query cần `sort(columns: ["_time"])` sau `group()`?

**Đáp án:** `group()` không bảo đảm thứ tự dữ liệu. Nếu ứng dụng dựa vào thứ tự thời gian, phải sort rõ ràng sau khi regroup.

### Bài 8 — Streaming table index

Có nên lưu `record.getTable()` làm ID host lâu dài không?

**Đáp án:** Không. Đây chỉ là chỉ số table trong một query response; group key/tag mới là khóa nghiệp vụ ổn định hơn.

## 14. Checklist production

- [ ] Dùng đúng Java Client 2.x cho InfluxDB 2.x.
- [ ] Dependency và JDK tương thích; ví dụ 8.0.0 dùng JDK 17+.
- [ ] URL, org và token lấy từ cấu hình an toàn.
- [ ] Token chỉ có quyền read trên bucket cần query.
- [ ] Flux query đã chạy đúng trong Data Explorer/CLI.
- [ ] Đã hiểu group key và số Flux table dự kiến.
- [ ] Dùng `getValueByKey()` thay vì phụ thuộc index cột.
- [ ] Kiểm tra table/record rỗng trước khi đọc record đầu tiên.
- [ ] Kiểm tra kiểu `Object` trước khi ép kiểu số.
- [ ] Dùng streaming API cho query lớn.
- [ ] Streaming có `onError` và `onComplete`; client chỉ đóng sau khi xử lý xong.
- [ ] Thêm `sort()` sau `group()` nếu cần thứ tự.
- [ ] Không nối input không tin cậy trực tiếp vào Flux.
- [ ] Không dùng Java Client 2.x để query InfluxDB 3 Core.
- [ ] Đóng `InfluxDBClient` bằng try-with-resources.

## 15. Ghi nhớ và tài liệu tham khảo

- InfluxDB Java Client 2.x dùng API v2 và Flux; ví dụ bài này ghim `com.influxdb:influxdb-client-java:8.0.0`, yêu cầu Java 17+.
- `QueryApi.query(flux, org)` trả `List<FluxTable>` đồng bộ; Javadoc khuyến nghị streaming cho kết quả lớn.
- `FluxTable` đại diện một table trong Flux response; `getGroupKey()` trả metadata cột group key và `getRecords()` trả record của table.
- Tất cả record trong một table có cùng giá trị trên các cột group key. Đọc giá trị từ một record, không nhầm tên cột với giá trị cột.
- `FluxRecord` có `getTime()`, `getValue()`, `getValueByKey()`, `getValues()`, `getMeasurement()`, `getField()` và `getTable()`.
- `group()` thay đổi cách phân vùng table; `group(columns: [])` gộp stream thành một table logic. `group()` không bảo đảm sort order.
- Streaming API phát từng `FluxRecord` qua callback và có callback lỗi/hoàn tất; cần giữ client sống đến khi stream kết thúc.
- Java Client 2.x không query dữ liệu InfluxDB 3 Core qua `/api/v2/query`; dùng v3 client.
- Javadoc Java Client ghi parameterized Flux `Map` API hiện chỉ hỗ trợ InfluxDB Cloud; kiểm tra đúng server/client edition trước khi sử dụng.

Tài liệu chính thức:

1. [InfluxDB Java Client — GitHub](https://github.com/influxdata/influxdb-client-java) — artifact, phiên bản, yêu cầu Java và ví dụ query.
2. [Maven Central — influxdb-client-java](https://central.sonatype.com/artifact/com.influxdb/influxdb-client-java) — tọa độ Maven và phiên bản phát hành.
3. [QueryApi Javadoc](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html) — chữ ký query đồng bộ, streaming và parameterized Flux.
4. [FluxTable Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/query/FluxTable.html) — columns, group key và records.
5. [FluxRecord Javadoc](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxRecord.html) — đọc timestamp, field, measurement, table index và giá trị.
6. [InfluxDB OSS 2 — Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/) — hướng dẫn client Java cho InfluxDB 2.x.
7. [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/) — stream, table, record, column và group key.
8. [Flux group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — regroup, gộp table và lưu ý sort order.
9. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v2/java/) — giới hạn query API v2 và client cần dùng cho InfluxDB 3 Core.
